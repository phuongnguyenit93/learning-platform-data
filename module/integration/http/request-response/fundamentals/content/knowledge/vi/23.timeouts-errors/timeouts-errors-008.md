# Hết thời gian chờ nhưng máy chủ có thể đã thực hiện thao tác

Một ứng dụng gửi `POST /payments` để thanh toán đơn hàng. Sau 3 giây, client báo **timeout**, người dùng bấm **Thử lại**. Nhưng ngân hàng đã chấp nhận giao dịch từ lần gửi đầu; chỉ có **response xác nhận** bị mất trên đường về. Nếu ứng dụng phát lại request mà không có cơ chế chống trùng, người dùng có thể bị trừ tiền **hai lần**.

Đây là tình huống **kết quả không xác định đối với phía gọi** (*ambiguous outcome*). Một HTTP timeout chỉ cho biết phía gọi **không nhận được kết quả cần thiết trước hạn**; nó không chứng minh server chưa nhận request, chưa xử lý, đã rollback hay chưa commit.

Bài học thuộc chương **Thời gian và lỗi** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS**. Từ hành trình HTTP request–response qua URL, method, status code, header, body, phiên bản giao thức, kết nối, proxy và timeout, ta sẽ học cách **phân loại điều biết được**, thiết kế **idempotency**, xử lý **retry và đối soát trạng thái**, đồng thời thực hành với Java HttpClient, JavaScript Fetch và `curl`.

## 1. Timeout không phải kết quả nghiệp vụ

Hãy tách hai khái niệm:

- **Kết quả vận chuyển/giao tiếp:** client có nhận đủ HTTP response trong thời gian cho phép hay không?
- **Kết quả nghiệp vụ:** server có tạo đơn, ghi thanh toán, trừ tồn kho hoặc gửi thông báo hay không?

Hai trục này **không tương đương**.

| Quan sát ở client | Điều có thể kết luận | Điều **không** được tự kết luận |
|---|---|---|
| Connect thất bại trước khi gửi HTTP request | Client chưa có HTTP response từ origin | Mọi proxy/hop đều chưa làm việc, nếu chưa biết topology |
| Request đã gửi, chờ response quá hạn | Client không có response đúng hạn | Server chưa thực hiện, chưa commit |
| Nhận `504 Gateway Timeout` | Gateway/proxy đã trả một HTTP response 504 | Backend chắc chắn không làm việc |
| Nhận `200`/`201` nhưng body bị cắt | Headers/status đã tới, response body không hoàn chỉnh | Dữ liệu trả về đã hoàn toàn dùng được |
| Nhận `201 Created` với response body đầy đủ | Server báo thành công theo hợp đồng HTTP | Tất cả hệ thống bên ngoài chắc chắn có cùng trạng thái nếu contract không nói vậy |
| Có `operation status=SUCCEEDED` từ API tra cứu đáng tin | Theo hợp đồng, thao tác đó đã thành công | Một request retry mới sẽ luôn an toàn nếu dùng ID khác |

**Sự vắng mặt của phản hồi không phải bằng chứng phản hồi phủ định.** Khi chưa biết trạng thái server, nên ghi **`UNKNOWN`/`PENDING_CONFIRMATION`**, không mặc định `FAILED`.

### Định nghĩa một “thao tác logic”

Một thao tác logic là ý định nghiệp vụ, chẳng hạn:

- “Thanh toán đơn hàng O-42 đúng một lần”.
- “Tạo đơn với giỏ hàng hiện tại”.
- “Đặt chỗ ghế A12 cho khách C-9”.
- “Gửi email xác nhận yêu cầu R-123”.
- “Chuyển 200.000 đồng giữa hai tài khoản”.

Một thao tác logic có thể trải qua **nhiều HTTP attempts** do timeout, retry hay redirect. Idempotency cần gắn với **thao tác logic**, không tự tạo một định danh mới mỗi lần truyền qua mạng.

## 2. Dòng thời gian: server commit rồi client vẫn timeout

Ví dụ một yêu cầu thanh toán đi qua API gateway:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant P as Payment Service
    participant D as Database/PSP
    C->>G: POST /payments (operation O-42)
    G->>P: Chuyển request
    P->>D: Thực hiện/ghi giao dịch
    D-->>P: Đã commit hoặc PSP đã chấp nhận
    Note over P: Nghiệp vụ đã diễn ra
    P-->>G: 201 Created
    Note over G,C: Response bị trễ, kết nối đứt hoặc bị hủy
    Note over C: Deadline 3s hết
    C--xG: Client ngừng chờ
    Note over C: KHÔNG BIẾT giao dịch đã thành công chưa
```

Ví dụ timeline định lượng:

```text
t = 0 ms      Client gửi POST /payments, timeout = 3000 ms
t = 250 ms    Gateway chuyển request tới Payment
t = 900 ms    Payment/PSP thực hiện giao dịch
t = 1050 ms   Hệ thống ghi kết quả COMMITTED
t = 1350 ms   Payment tạo response 201
t = 1500 ms   Proxy/network cắt response trên đường về
t = 3000 ms   Client hết hạn chờ và báo timeout
```

Tại `t=3000 ms`:

- **Đúng:** client không nhận được xác nhận đầy đủ đúng hạn.
- **Sai:** giao dịch thanh toán đã thất bại.
- **Chưa biết với client:** Payment đã thực hiện hay chưa, nếu không có cơ chế tra cứu/idempotency.

**Nguy cơ:** client tự tạo `POST` mới với **mã giao dịch mới** sau timeout, khiến server coi đó là **một yêu cầu thanh toán khác**.

### Vì sao client không thể “đoán” dựa vào thời gian?

Một POST mất 3 giây có thể là:

1. Request chưa rời thiết bị vì chờ connection pool.
2. Request đã được proxy nhận nhưng chưa tới backend.
3. Backend nhận một phần body rồi kết nối đứt.
4. Backend đã xử lý nhưng chưa commit.
5. Backend đã commit nhưng response bị mất.
6. Response headers đã tới nhưng body bị cắt và decoder thất bại.

Nhiều trạng thái khác nhau tạo ra cùng một **local timeout**. Khi thông tin quan trọng bị mất, thời gian chờ **không đủ** để phân biệt chúng.

## 3. Các “cửa sổ lỗi” trên đường đi request–response

| Giai đoạn khi xảy ra lỗi | Có thể xảy ra gì? | Mức chắc chắn từ phía caller |
|---|---|---|
| **A. Trước khi gửi bất kỳ byte nào** | DNS/connect/TLS chưa hoàn tất; request chưa được gửi trên kết nối đó | Có cơ sở mạnh rằng **attempt đó** chưa tới origin, nhưng phải biết proxy/client đã retry ngầm hay chưa |
| **B. Đang gửi request** | Origin/proxy nhận một phần hoặc toàn body; có thể xử lý streaming | Không biết server đã xử lý đến đâu |
| **C. Đã gửi request, chưa nhận response** | Server queue, xử lý, commit, crash hoặc response bị mất | **Ambiguous outcome** |
| **D. Đã nhận response headers, body chưa đủ** | Đã có HTTP status, nhưng nội dung/framing thiếu | Không coi response **dữ liệu** hoàn chỉnh; trạng thái nghiệp vụ tùy contract |
| **E. Nhận đủ response và validate** | Có kết quả được server tuyên bố, phù hợp schema | Có thể dựa vào contract, nhưng phải hiểu các bước bên ngoài/async còn tồn tại hay không |

Một API có thể **trả `202 Accepted` sau khi mới nhận việc**, nên ngay cả response hoàn chỉnh `202` cũng **không có nghĩa** tác vụ đã thành công. Phải dùng endpoint theo dõi việc.

### Lỗi sau khi gửi response thành công

Một response `201 Created` đã được server ghi ra socket không đảm bảo nó **đến được client**. Khi ứng dụng server log “response sent”, log đó có thể chỉ chứng minh byte được ghi vào buffer hoặc transport API; nó không mặc định là client đã parse JSON và hiển thị kết quả.

Ngược lại, việc client thấy timeout **không tự khiến server rollback** giao dịch đã commit. Cơ chế TCP/TLS/HTTP và giao dịch database thuộc các tầng khác nhau.

## 4. Hiểu đúng các method HTTP: safe và idempotent

Theo ngữ nghĩa HTTP (RFC 9110), hai thuộc tính cần phân biệt:

- **Safe:** method được định nghĩa chủ yếu để truy xuất, không yêu cầu thay đổi trạng thái có ý nghĩa do client chủ định. `GET`, `HEAD`, `OPTIONS` và `TRACE` là các method được định nghĩa safe.
- **Idempotent:** nhiều request giống nhau có **tác dụng dự định trên server** giống như một request. Idempotent **không** có nghĩa response luôn giống hệt hoặc không có log/audit.

| Method | Safe theo semantics | Idempotent theo semantics | Khi timeout |
|---|---|---|---|
| `GET` | Có | Có | Có thể retry khi lỗi tạm và còn budget; validate cache/representation |
| `HEAD` | Có | Có | Tương tự GET, không nhận response body |
| `PUT` | Không | Có | Retry cùng **desired state/resource URI** có thể hợp lý; vẫn xét optimistic locking và contract |
| `DELETE` | Không | Có | Tác dụng mong muốn sau nhiều lần là tài nguyên không còn; response có thể khác, ví dụ 204 rồi 404 |
| `POST` | Không | **Không được bảo đảm** | Tạo resource/thanh toán có thể bị lặp; cần API hỗ trợ idempotency |
| `PATCH` | Không | **Không được bảo đảm** | Có patch idempotent và patch không idempotent; xét payload/contract |

### Idempotent không có nghĩa “không có side effect”

`DELETE /items/42` có thể ghi audit log nhiều lần, nhưng **tác dụng dự định** là item không còn tồn tại. `PUT /users/42` đặt cùng một representation nhiều lần có tác dụng dự định tương đương một lần, nhưng server có thể cập nhật thời gian, gửi event hoặc tạo phiên bản nếu implementation không bảo đảm semantics mong đợi.

`POST /counters/42/increment` thực hiện tăng bộ đếm thường **không idempotent**: gửi lại hai lần tăng hai đơn vị. `PATCH` kiểu “increment by 1” cũng khác với “set value to 5”.

**Không quyết định retry chỉ bằng tên method khi API triển khai không đúng contract.** Phải biết endpoint thực sự bảo đảm điều gì, đặc biệt với billing/financial side effects.

## 5. Ba cách tránh thao tác trùng — và giới hạn của mỗi cách

Không có một giải pháp duy nhất phù hợp mọi nghiệp vụ. Ba cơ chế thường kết hợp:

| Chiến lược | Hợp khi nào | Giới hạn |
|---|---|---|
| **Method có idempotent semantics** (ví dụ PUT tới URI ổn định) | Đặt trạng thái resource mong muốn | Điều kiện đồng thời/version, side effect ngoài resource |
| **Idempotency key / operation ID** | POST tạo resource, thanh toán, job, thông báo | Phải được **server thực thi**, có scope/retention/đồng thời đúng |
| **Tra cứu trạng thái / reconciliation** | Client không nhận response, provider bất đồng bộ | Tra cứu có thể tạm chưa có thông tin; cần trạng thái `UNKNOWN/PENDING` |

Ngoài ra còn có **conditional requests**, **database unique constraints**, **transactional outbox**, **state machine** và **deduplication ở consumer**. Chúng giải quyết những điểm lỗi khác nhau.

### “Exactly once” không tự có từ HTTP

Nếu mạng có thể mất response, client không thể đồng thời bảo đảm:

1. Luôn retry cho đến khi biết thành công;
2. Và không bao giờ làm một tác dụng phụ lặp lại;

trừ khi có **giao thức/định danh/bộ nhớ trạng thái chung** để nhận ra cùng thao tác. Đây là lý do idempotency và reconciliation quan trọng hơn việc chỉ tăng timeout.

Trong hệ thống thực tế người ta thường đạt **tác dụng nghiệp vụ có thể chống lặp hiệu quả** nhờ *at-least-once attempts + deduplication + transaction constraints*, không thể đơn giản tuyên bố mọi mạng đều cung cấp “exactly-once delivery”.

## 6. Idempotency key: nhận diện một ý định nghiệp vụ qua nhiều attempts

Một API có thể công bố hỗ trợ header kiểu `Idempotency-Key`. Ví dụ:

```http
POST /payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: pay-O42-attempt-group-1

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Chú ý **`Idempotency-Key` chỉ có hiệu lực nếu API thực sự định nghĩa và triển khai nó**. HTTP server, proxy, database và mọi thư viện **không tự bảo đảm chống trùng** vì header này tồn tại.

Hợp đồng idempotency của API phải trả lời:

1. **Phạm vi:** key có tính duy nhất trong toàn hệ thống, theo tài khoản, tenant, route hay loại thao tác?
2. **Ràng buộc payload:** server có kiểm tra cùng key **cùng ý định/parameters** không? Khác payload sẽ bị báo lỗi thế nào?
3. **Giữ key bao lâu:** 24 giờ, nhiều ngày hay suốt vòng đời nghiệp vụ? Giá trị tùy contract.
4. **Hai request cùng key đến đồng thời:** một request thực thi, request còn lại chờ, nhận pending/409 hay replay kết quả?
5. **Kết quả được lưu:** status và response body nào được replay? Cách xử lý lỗi trước/giữa/sau commit?
6. **Sự cố giữa commit và lưu kết quả:** có thể phục hồi/đối soát không?
7. **Ranh giới bảo mật:** key có bị tái sử dụng giữa hai khách hàng khác nhau không? Có chống lộ ID/đoán key không?

**Một key phải gắn với một thao tác logic, không phải một lần HTTP truyền.** Retry của cùng một thao tác phải dùng **cùng key** theo hợp đồng. Một giao dịch mới phải dùng **key mới**.

### Key cùng nhưng body khác

Lần đầu:

```http
Idempotency-Key: pay-O42-2026-11
Content-Type: application/json

{"orderId":"O-42","amountMinor":1999,"currency":"USD"}
```

Lần sau gửi cùng key nhưng `amountMinor=2999` là **một ý định khác**. Server an toàn không được lặng lẽ tạo thanh toán mới hoặc replay một cách khó hiểu. API có thể trả `409 Conflict` hoặc lỗi validation khác theo contract; **HTTP không buộc mọi API dùng cùng một status** cho trường hợp này.

Phía server cần lưu **fingerprint đã xác định rõ** (canonical payload hoặc các trường nghiệp vụ quan trọng) cùng key để chống key reuse với nội dung khác. Không tự giả định hai JSON có thứ tự field khác nhau sẽ có fingerprint giống nhau nếu server dùng raw-byte hashing.

### Idempotency key nên khó va chạm và không chứa dữ liệu bí mật

Thường tạo key ngẫu nhiên đủ độ dài, ví dụ UUID v4 bằng bộ tạo có độ ngẫu nhiên thích hợp, hoặc dùng operation ID có namespace rõ ràng. Không đặt số tài khoản/token/password vào key. Không dựa vào timestamp mili giây đơn lẻ nếu có nhiều client tạo request đồng thời.

## 7. Idempotency record phía server: cần atomicity

Một server có thể lưu bảng điều khiển thao tác:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `scope` | `tenant-7 + POST /payments` | Phân biệt key giữa khách hàng/loại thao tác |
| `key` | `d9b...` | Định danh ý định |
| `payloadFingerprint` | Hash/canonical params | Phát hiện cùng key nhưng thay payload |
| `state` | `PENDING`, `SUCCEEDED`, `FAILED` | Cho biết tiến độ/chốt kết quả |
| `resourceId` | `payment-874` | Tra cứu tác dụng phụ đã tạo |
| `httpStatus`, `responseData` | `201`/representation | Replay phản hồi theo contract |
| `createdAt`, `expiresAt` | Timestamp retention | Điều khiển thời gian giữ record |
| `lastError` | Mã lỗi đã phân loại | Vận hành/reconciliation |

**Đừng triển khai theo kiểu không nguyên tử:**

```text
1. SELECT idempotency key → chưa có
2. Gọi cổng thanh toán
3. INSERT idempotency key
```

Hai request đồng thời có thể **đều** thấy “chưa có” ở bước 1, **đều** thanh toán trước khi insert. Khi đó key có tồn tại sau cùng nhưng tiền đã bị trừ hai lần.

### Bước đầu cần ràng buộc duy nhất ở database

Một hướng triển khai là có khóa duy nhất theo scope + idempotency key:

```sql
CREATE TABLE payment_operations (
    tenant_id           VARCHAR(64) NOT NULL,
    idempotency_key     VARCHAR(128) NOT NULL,
    payload_fingerprint VARCHAR(128) NOT NULL,
    state               VARCHAR(24) NOT NULL,
    payment_id          VARCHAR(128),
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    PRIMARY KEY (tenant_id, idempotency_key)
);
```

Bản thân primary key giúp **chỉ một bản ghi key** được chèn, nhưng **chưa đủ để bảo đảm chỉ một external charge**. Phải kết hợp transaction/state transition và cơ chế điều phối worker đúng cách.

### State machine theo một operation

```mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> PENDING: Claim key + validate fingerprint
    PENDING --> SUCCEEDED: Side effect confirmed
    PENDING --> FAILED: Definitive failure
    PENDING --> UNKNOWN: Commit outcome uncertain
    UNKNOWN --> SUCCEEDED: Reconciliation confirmed
    UNKNOWN --> FAILED: Reconciliation confirmed no effect
    SUCCEEDED --> [*]
    FAILED --> [*]
```

**`UNKNOWN` không được tự chuyển thành `FAILED` chỉ vì timeout.** Khi external provider đã nhận request nhưng response mất, cần truy vấn bằng **provider idempotency/reference ID**, webhook hoặc reconcile trước khi tạo attempt mới.

### Vấn đề crash giữa external charge và lưu `SUCCEEDED`

Một lưu đồ trông đơn giản nhưng có lỗ hổng:

```text
DB: state=PENDING
↓
Gọi PSP: thanh toán thành công
↓
Server crash trước khi cập nhật DB thành SUCCEEDED
```

Sau restart, bảng vẫn `PENDING`. Nếu worker gọi PSP lần nữa bằng **một PSP request ID mới**, vẫn có thể charge trùng. Cần **idempotency tại PSP** hoặc xác minh external transaction bằng **cùng operation/reference ID**, không chỉ bảng dedup của backend.

**Hai tài nguyên giao dịch độc lập (database nội bộ và provider bên ngoài) không tự cùng commit nguyên tử.** Cần thiết kế recovery/saga/outbox theo khả năng từng hệ thống.

## 8. Mô hình triển khai server: một key, một “owner” thực hiện tác dụng phụ

Đây là **pseudocode kiến trúc**, không phải code có thể copy chạy ngay; các bước atomicity và failure recovery phải được triển khai bằng transaction, index, locks/lease và hợp đồng PSP cụ thể.

```text
POST /payments:
    authenticate caller
    validate request syntax and business permissions
    derive scope = tenant + operationType
    fingerprint = canonicalBusinessPayload(request)
    key = request.idempotencyKey

    atomically INSERT operation(scope, key, fingerprint, PENDING)
       if key already exists:
           read existing operation
           if fingerprint differs:
               reject key reuse with conflicting payload
           if SUCCEEDED:
               replay documented success / resource reference
           if FAILED with definitive outcome:
               replay documented error / state
           if PENDING or UNKNOWN:
               return pending / in-progress / conflict per API contract
           never start a duplicate side effect blindly

    only the winner that safely owns operation:
       start or enqueue business processing
       use same stable provider idempotency/reference ID
       on confirmed success: atomically record SUCCEEDED and resource ID
       on definitive failure: record FAILED
       on uncertain provider timeout: record UNKNOWN and reconcile

    return documented state/status response
```

Các nguyên tắc cốt lõi:

- **Unique key** + atomic claim ngăn hai request cùng key đồng thời chạy cùng một side effect trong một phạm vi.
- **Payload fingerprint** ngăn dùng cùng key cho ý định khác.
- **Retry cùng key** nhận lại kết quả hoặc tiến độ, không mở một giao dịch độc lập.
- **State `PENDING/UNKNOWN`** được duy trì qua crash và có worker phục hồi.
- **PSP/downstream cũng phải được idempotent hóa** hoặc có đối soát cho outcome bất định.
- **Retention** không được ngắn hơn khoảng thời gian mà client có thể retry theo contract; với giao dịch tài chính cần chính sách lâu dài có xem xét pháp lý/vận hành.

Cần phân biệt **idempotency của external side effect** với **deduplication của một HTTP response**. Lưu response đã gửi mà không liên kết trạng thái commit không thể tự bảo vệ mọi tình huống crash.

## 9. API trả `202 Accepted` và endpoint tra cứu trạng thái

Với công việc bất đồng bộ hoặc cần thời gian dài, API có thể:

1. Nhận yêu cầu cùng `operationId`/idempotency key.
2. **Bền vững hóa** intent/job theo contract.
3. Trả `202 Accepted` và URI để tra cứu.
4. Xử lý tác dụng phụ ở worker.
5. Client theo dõi trạng thái bằng `GET` có giới hạn/tần suất hợp lý.

Ví dụ response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /operations/op-874
Retry-After: 2

{
  "operationId": "op-874",
  "state": "PENDING",
  "statusUrl": "/operations/op-874"
}
```

`202` chỉ có nghĩa server **đã chấp nhận để xử lý**, không bảo đảm job đã hoàn thành hoặc chắc chắn sẽ thành công. `Location` và `Retry-After` trong ví dụ là **hợp đồng API minh họa**, không phải mọi response 202 đều buộc dùng đúng những header/format đó.

Client có thể gọi:

```http
GET /operations/op-874 HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "operationId": "op-874",
  "state": "SUCCEEDED",
  "paymentId": "pay-874"
}
```

Các trạng thái được định nghĩa rõ ràng (`PENDING`, `UNKNOWN`, `SUCCEEDED`, `FAILED`, có thể `CANCELLED`) giúp người dùng biết khi nào **không nên tự tạo thao tác mới**.

### Nếu status endpoint trả `404` ngay sau POST timeout?

Không tự kết luận payment chưa xảy ra. Có thể:

- Operation chưa được ghi bền vững hoặc request chưa tới;
- Read replica/index chưa nhất quán tức thời;
- Key/identifier dùng tra cứu khác;
- Dịch vụ status tạm chậm;
- TTL/retention khác hợp đồng.

Chỉ khi API **bảo đảm 404 có nghĩa definite “not accepted”** trong điều kiện rõ ràng, client mới có thể quyết định cách thử lại tương ứng. Nếu không, tiếp tục đánh dấu **UNKNOWN** và dùng cùng key khi phát lại an toàn theo contract.

## 10. Conditional requests và optimistic locking không thay thế idempotency key

HTTP hỗ trợ **preconditions** như `If-Match`. Chúng rất hữu ích để ngăn ghi đè thay đổi của người khác:

```http
PUT /inventory/items/SKU-42 HTTP/1.1
Host: api.example.test
If-Match: "version-7"
Content-Type: application/json

{"available":10}
```

Nếu representation hiện tại không còn khớp ETag, server có thể trả `412 Precondition Failed`. Điều này giúp tránh **lost update**, nhưng:

- `If-Match` kiểm tra **phiên bản representation**, không phải luôn nhận dạng một lần thanh toán.
- Sau khi PUT đầu thành công nhưng response mất, retry **cùng `If-Match: "version-7"`** có thể nhận `412` vì resource đã thành `"version-8"`.
- `412` khi retry **không chứng minh** PUT đầu thất bại; cần GET resource/status và so sánh desired state.

Idempotency key và conditional request giải quyết **hai bài toán khác nhau**: chống **duplicate operation** và chống **ghi đè trạng thái cạnh tranh**. Nhiều API cần cả hai.

## 11. Retry không được mặc định là “gửi y nguyên request mới”

Một chiến lược an toàn sau timeout có thể là:

```mermaid
flowchart TD
    A["Caller timeout hoặc mất response"] --> B{"Request có tác dụng phụ?"}
    B -->|Không: GET/HEAD idempotent| C["Xét retry có giới hạn, còn budget, backoff"]
    B -->|Có: POST/PATCH/PUT/DELETE| D{"Có contract idempotency/status rõ ràng?"}
    D -->|Không| E["Không retry mù; chuyển UNKNOWN và đối soát"]
    D -->|Có| F["Tra cứu operation bằng ID/key ổn định"]
    F --> G{"Trạng thái?"}
    G -->|SUCCEEDED| H["Hiển thị kết quả đã hoàn tất"]
    G -->|PENDING/UNKNOWN| I["Chờ/poll/reconcile với giới hạn"]
    G -->|FAILED chắc chắn| J["Hiển thị thất bại theo contract"]
    G -->|Không rõ| K["Chỉ retry cùng key khi API cho phép"]
    K --> L["Giới hạn deadline/attempt/quota + backoff"]
```

**Đừng nhầm “method idempotent” với “client nên retry mọi lúc”.** `DELETE` và `PUT` có semantics idempotent theo RFC, nhưng retry vẫn phải xét body có thể phát lại, precondition, rate limit, bảo mật và các side effect mà API thực sự triển khai.

### Thứ tự ưu tiên khi timeout của POST thanh toán

1. Nếu đã có **operation ID** hoặc idempotency key: **tra cứu trạng thái** theo contract.
2. Nếu trạng thái `SUCCEEDED`: hiển thị thành công, không tạo payment khác.
3. Nếu `PENDING/UNKNOWN`: tiếp tục theo dõi/đối soát; chỉ phát lại **cùng key** khi server cho phép và vẫn còn budget.
4. Nếu server xác nhận **definitive failure**: xử lý lỗi, cho người dùng thử **thao tác mới** theo nghiệp vụ.
5. Nếu không có hợp đồng để biết trạng thái: **giữ UNKNOWN**, hỗ trợ đối soát/quy trình hỗ trợ; không tự suy “failed” rồi trừ tiền lần nữa.

### Retry-After và ngân sách tổng

`Retry-After` có thể xuất hiện cùng `429` hoặc `503` và có thể là giây hoặc HTTP-date. Nếu thời gian đề nghị **vượt deadline còn lại**, không chờ rồi tự cấp deadline mới trong cùng operation.

Ví dụ:

```text
Overall budget = 3000 ms
Attempt 1 mất response sau 1600 ms
Reconciliation/status call dùng 300 ms
Backoff dự kiến 200 ms
Remaining trước retry ≈ 900 ms
```

Mọi attempt và backoff tiêu hao **cùng một ngân sách**, không được đặt lại `3s` cho mỗi lần retry. Nếu cần đối soát kéo dài nhiều phút, chuyển thành **quy trình theo dõi bất đồng bộ** với deadline/cadence riêng, không giữ request web đồng bộ vô hạn.

## 12. Phân biệt timeout cục bộ với `408`, `502`, `503` và `504`

Trong hệ thống có gateway, cùng một tình huống mạng chậm có thể xuất hiện thành **exception** hoặc **HTTP error response thật** tùy bên nào hết thời gian trước.

| Tín hiệu client nhìn thấy | Ai phát ra? | Có chứng minh thao tác chưa chạy không? |
|---|---|---|
| `HttpTimeoutException` / Fetch abort | Local HTTP client/browser/runtime | **Không** |
| `curl exit 28` | Công cụ curl hết timeout | **Không** |
| `408 Request Timeout` | Server/proxy không nhận request message hoàn chỉnh đúng hạn | **Không thể kết luận mọi side effect không xảy ra**, nhất là hệ thống xử lý streaming |
| `502 Bad Gateway` | Gateway/proxy nhận upstream response không hợp lệ hoặc ánh xạ upstream failure theo policy | **Không** |
| `503 Service Unavailable` | Thành phần HTTP không sẵn sàng, có thể quá tải/bảo trì | **Không chắc** nếu request đã đi qua nhiều hop/retry |
| `504 Gateway Timeout` | Gateway/proxy không nhận upstream response cần thiết đúng hạn | **Không** |
| `200`/`201`, sau đó body bị reset | Status đã nhận nhưng body không hoàn chỉnh | Không thể dùng body dở; tác dụng phụ có thể đã được commit |

### `408` không phải “client chờ response quá lâu”

`408 Request Timeout` thông thường có nghĩa **server chưa nhận request hoàn chỉnh trong thời gian nó sẵn sàng chờ**. Nếu client gửi request đầy đủ nhưng chờ response của backend quá lâu, client có thể hết hạn cục bộ, hoặc gateway có thể trả `504` — không tự thành `408`.

Với request body streaming, phía server **có thể đã xử lý một phần công việc** trước khi hết hạn nhận body. Vì vậy ngay cả 408 cũng không phải giấy chứng nhận “không có side effect” cho mọi ứng dụng. Tác dụng phụ trước khi nhận đủ request nên được thiết kế rất cẩn trọng.

### `504` không chứng minh upstream chưa commit

`504 Gateway Timeout` là phản hồi của **gateway/proxy chờ upstream quá hạn**. Upstream có thể:

- Chưa nhận được request;
- Đang chờ DB;
- Đã commit rồi đang tạo response;
- Đã gửi response nhưng mạng/hop upstream làm mất;
- Bị proxy hủy stream sau khi caller bỏ chờ.

Chỉ từ `504` không phân biệt được các trường hợp này. Cần **tracing gateway/upstream và operation status/idempotency record**.

### Timeout sau khi nhận `201`

Nếu client đã nhận `201 Created` nhưng body response bị cắt, trạng thái nghiệp vụ có thể được báo thành công ở headers; tuy nhiên dữ liệu client cần như `paymentId` có thể thiếu. Không vì body hỏng mà tạo lại payment; nên tra cứu theo **operation key** hoặc URI tài nguyên nếu đã biết.

## 13. Java 11+ HttpClient: một idempotency key cho một thao tác

Java `java.net.http.HttpClient` phân biệt **HTTP status đã nhận** với **exception timeout/I/O**. `HttpRequest.Builder.timeout` giới hạn một request theo semantics của Java; **không làm server rollback**.

Ví dụ sau minh họa một ý định thanh toán có **operation key ổn định** và một endpoint tra cứu theo key. Cả hai endpoint được **giả định theo hợp đồng của một API thử nghiệm**, không phải URL hay endpoint chuẩn HTTP.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpConnectTimeoutException;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.UUID;

public final class PaymentOutcomeExample {
    private static final String BASE =
        "https://api.example.test";

    static HttpRequest createPaymentRequest(String key) {
        String json =
            "{\"orderId\":\"O-42\",\"amountMinor\":1999,"
            + "\"currency\":\"USD\"}";

        return HttpRequest.newBuilder()
            .uri(URI.create(BASE + "/payments"))
            .header("Accept", "application/json")
            .header("Content-Type", "application/json")
            .header("Idempotency-Key", key)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofString(
                json, StandardCharsets.UTF_8
            ))
            .build();
    }

    static void inspectStatus(
            HttpClient client, String operationKey)
            throws InterruptedException {

        // Đường dẫn minh họa, chỉ hợp lệ nếu API công bố nó.
        HttpRequest query = HttpRequest.newBuilder()
            .uri(URI.create(
                BASE + "/operations/by-key/" + operationKey
            ))
            .header("Accept", "application/json")
            .timeout(Duration.ofSeconds(2))
            .GET()
            .build();

        try {
            HttpResponse<String> result = client.send(
                query,
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            System.out.println(
                "Status-query HTTP: " + result.statusCode()
            );
            System.out.println(
                "Status-query body: " + result.body()
            );

            // Production: parse JSON, đọc state và xác thực owner.
            // HTTP 200 cho status query KHÔNG mặc định nghĩa
            // payment SUCCEEDED; phải kiểm tra field state.
            // HTTP 404 cũng không nhất thiết chứng minh
            // request đầu chưa commit.
        } catch (IOException e) {
            System.err.println(
                "Reconciliation not available yet: " +
                e.getClass().getSimpleName()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        // Sinh 1 lần cho ý định thanh toán này.
        // Nếu app restart, cần cơ chế lưu/tra cứu key bền vững.
        String operationKey = UUID.randomUUID().toString();

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(800))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        try {
            HttpResponse<String> result = client.send(
                createPaymentRequest(operationKey),
                HttpResponse.BodyHandlers.ofString(
                    StandardCharsets.UTF_8
                )
            );

            int status = result.statusCode();
            System.out.println("POST HTTP status: " + status);

            if (status == 201 || status == 200) {
                System.out.println(
                    "Server returned a success response"
                );
            } else if (status == 202) {
                System.out.println(
                    "Accepted; check operation status"
                );
                inspectStatus(client, operationKey);
            } else if (status == 504 || status == 502) {
                System.out.println(
                    "Gateway error; outcome uncertain"
                );
                inspectStatus(client, operationKey);
            } else {
                System.out.println(
                    "Inspect API error contract: " +
                    result.body()
                );
            }
        } catch (HttpConnectTimeoutException e) {
            System.err.println("Local connect timeout");
            inspectStatus(client, operationKey);
        } catch (HttpTimeoutException e) {
            System.err.println(
                "Local request timeout; do not retry blindly"
            );
            inspectStatus(client, operationKey);
        } catch (IOException e) {
            System.err.println(
                "Network/I/O error; outcome unknown: " +
                e.getClass().getSimpleName()
            );
            inspectStatus(client, operationKey);
        }
    }
}
```

**Điểm kỹ thuật quan trọng:**

- `HttpConnectTimeoutException` là subclass của `HttpTimeoutException`, nên `catch` loại cụ thể đặt trước.
- Với status `502`/`504` thật, `send()` thông thường trả `HttpResponse`; không tự ném `HttpTimeoutException` chỉ vì HTTP status là 5xx.
- `operationKey` được sinh **một lần cho một ý định**; retry được API cho phép phải **giữ nguyên key và payload**. **Không sinh key mới cho cùng payment** sau timeout.
- Tra cứu trạng thái có **timeout riêng** theo workflow đối soát. Nó không làm POST ban đầu “thành công” và cũng không được hiểu như retry charge.
- Trong code, một `HTTP 200` của endpoint `GET /operations/...` chỉ chứng minh endpoint trả dữ liệu; phải đọc `state` nghiệp vụ để biết `PENDING`, `UNKNOWN`, `SUCCEEDED` hay `FAILED`.
- Ví dụ dùng `BodyHandlers.ofString()`; response lớn cần streaming/byte limit. Parse body theo `Content-Type` thực tế, không tin mọi gateway error là JSON.
- Nếu service không hỗ trợ `Idempotency-Key`/status lookup, **ví dụ không tự tạo các khả năng đó**. Phải dùng API contract thật.
- `inspectStatus` ném `InterruptedException` ra caller, không nuốt interrupt; hệ thống production cần xử lý hủy/cancellation đúng quy tắc.

### Tại sao chưa tự retry trong chương trình?

Vì bài tập đang làm rõ **ambiguous outcome**. Một POST tự động retry sau timeout chỉ nên xuất hiện khi server **cam kết** chống trùng bằng key, định nghĩa kết quả của attempt đồng thời, thời gian giữ key và cách query status. Thực hành an toàn là **tra cứu trước**, không gửi lần hai ngay khi exception xuất hiện.

## 14. JavaScript Fetch: giữ operation ID ổn định khi caller hủy

JavaScript `fetch()` thường **resolve `Response` cho HTTP 4xx/5xx**; nó reject khi bị abort hoặc có lỗi network/policy. Một `AbortSignal.timeout(3000)` chỉ hủy ở **phía caller**, không có nghĩa server tự rollback.

Ví dụ một ứng dụng browser:

```javascript
async function submitPaymentOnce(
  operationId,
  { orderId, amountMinor, currency }
) {
  // operationId được tạo trước khi gọi và giữ nguyên nếu
  // ứng dụng cần reconcile/retry cùng ý định.
  const signal = AbortSignal.timeout(3000);

  try {
    const response = await fetch("/api/payments", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Idempotency-Key": operationId
      },
      body: JSON.stringify({
        orderId, amountMinor, currency
      }),
      signal
    });

    if (response.status === 202) {
      return {
        state: "PENDING",
        operationId
      };
    }

    if (response.status === 502 || response.status === 504) {
      return {
        state: "UNKNOWN",
        operationId
      };
    }

    if (!response.ok) {
      return {
        state: "HTTP_ERROR",
        httpStatus: response.status,
        operationId
      };
    }

    // Body có thể lỗi sau khi headers đã tới.
    try {
      const body = await response.json();
      return {
        state: "REPORTED_SUCCESS",
        operationId,
        body
      };
    } catch (readError) {
      return {
        state: "UNKNOWN",
        operationId,
        reason: "response_body_incomplete"
      };
    }
  } catch (error) {
    // Đây có thể là timeout, CORS, DNS/TLS hoặc network.
    // Chưa có bằng chứng payment chưa được thực hiện.
    return {
      state: "UNKNOWN",
      operationId,
      reason: signal.aborted ? "caller_abort" : "network_or_policy"
    };
  }
}

async function queryPaymentOperation(operationId) {
  const response = await fetch(
    "/api/operations/" + encodeURIComponent(operationId),
    {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(3000)
    }
  );

  if (!response.ok) {
    // HTTP 404 không tự chứng minh attempt đầu chưa có side effect.
    throw new Error("Status lookup HTTP " + response.status);
  }
  return await response.json(); // Kiểm tra field state ở caller.
}

async function checkout(orderId, amountMinor) {
  // Tạo đúng một ID cho một lần người dùng yêu cầu thanh toán.
  const operationId = crypto.randomUUID();

  const initial = await submitPaymentOnce(operationId, {
    orderId,
    amountMinor,
    currency: "USD"
  });

  if (initial.state === "UNKNOWN" ||
      initial.state === "PENDING") {
    // Ví dụ thực tế cần state UI "Đang xác minh".
    // Không gửi POST mới với một ID mới.
    return {
      state: "NEEDS_RECONCILIATION",
      operationId
    };
  }

  return initial;
}
```

### Điểm quan trọng trong browser

1. **`crypto.randomUUID()` tạo ID cho một ý định, không cho mỗi attempt.** Khi trang reload hoặc app crash, biến JavaScript trong RAM mất. Với thao tác quan trọng, app cần **lưu/khôi phục operation ID một cách phù hợp và an toàn** hoặc để backend cấp/persist trước khi tạo tác dụng phụ.
2. Header tùy biến `Idempotency-Key` trong cross-origin request có thể kích hoạt **CORS preflight**. Server phải cấu hình CORS hợp lệ; không dùng `mode: "no-cors"` để né nếu ứng dụng cần đọc response.
3. `AbortSignal.timeout()` không ngăn server tiếp tục xử lý sau khi client hủy; nó cũng không cắt một phép tính JavaScript đồng bộ đã bắt đầu.
4. Trong ví dụ, `HTTP_ERROR` không tự được coi là **definitive payment failure**. Contract API có thể quy định lỗi validation chắc chắn không có side effect, nhưng 5xx/transport và nhiều lỗi khác cần phân loại riêng.
5. Với timeout khi đọc `response.json()` sau status thành công, vẫn phải **tra cứu operation**, không bỏ qua vì headers `201` đã tới.
6. Client không nên retry tự động nếu key/contract/remaining budget chưa rõ.

### Giao diện nên nói gì?

Trong trạng thái `UNKNOWN`, nên hiển thị nội dung như:

> “Chúng tôi chưa xác nhận được kết quả giao dịch. Hệ thống đang kiểm tra trạng thái; vui lòng không gửi yêu cầu thanh toán khác cho cùng đơn hàng.”

Không nên báo ngay **“Thanh toán thất bại — trả lại ngay”** nếu chưa xác minh provider. Đồng thời, cần đưa ra đường tra cứu tiến độ, nhận thông báo hoặc hỗ trợ đối soát thay vì để người dùng không biết phải làm gì.

## 15. `curl`: hai lần gửi với cùng key có phải hai giao dịch không?

Chỉ thử trên **sandbox API được phép thử** có tài liệu idempotency rõ ràng, không chạy lệnh thanh toán trên môi trường thật. Ví dụ shell Bash:

```bash
KEY='example-operation-O42-001'
URL='https://api.example.test/payments'
BODY='{"orderId":"O-42","amountMinor":1999,"currency":"USD"}'

curl --silent --show-error \
  --connect-timeout 1 \
  --max-time 3 \
  --request POST \
  --header "Idempotency-Key: $KEY" \
  --header 'Content-Type: application/json' \
  --header 'Accept: application/json' \
  --data "$BODY" \
  --write-out '\nhttp=%{http_code} curl_exit=%{exitcode} total=%{time_total}s\n' \
  "$URL"
```

Nếu lần đầu timeout, **không suy từ `curl_exit=28` rằng transaction không xảy ra**. Một API có thể cung cấp status endpoint:

```bash
curl --silent --show-error \
  --max-time 3 \
  --header 'Accept: application/json' \
  "https://api.example.test/operations/by-key/$KEY"
```

Nếu API **cam kết replay cùng key an toàn**, có thể test attempt thứ hai giữ **đúng `KEY` và `BODY`**:

```bash
curl --silent --show-error \
  --max-time 3 \
  --request POST \
  --header "Idempotency-Key: $KEY" \
  --header 'Content-Type: application/json' \
  --data "$BODY" \
  --write-out '\nhttp=%{http_code} curl_exit=%{exitcode}\n' \
  "$URL"
```

Đây **không phải hướng dẫn “cứ retry POST sau timeout”**: chỉ phát lại khi sandbox/API hợp đồng cho phép, còn ngân sách và có cách kiểm tra số giao dịch thực tế.

### Curl exit code khác HTTP status

| `curl` kết quả | Diễn giải đúng |
|---|---|
| `curl_exit=28 http=000` | Curl hết hạn trước khi có response status phù hợp; không biết server đã commit không |
| `curl_exit=0 http=201` | Nhận response HTTP 201 theo command; cần kiểm tra nội dung/API contract |
| `curl_exit=0 http=504` | Gateway đã trả response 504; chưa chứng minh payment chưa thực hiện |
| `curl_exit=22 http=504` | HTTP 504 được nhận, và công cụ được bật fail-on-status như `--fail-with-body` |
| `curl_exit=18 http=201` | Có thể status 201 đã tới nhưng body bị cắt; dữ liệu nhận chưa hoàn chỉnh |

`000` không phải HTTP status code. Curl exit code **28** liên quan timeout của công cụ, **không phải HTTP status 408**. Curl exit code **22** do chính sách fail HTTP error, không làm status 504 biến thành 22.

### Vì sao không đặt key theo timestamp của mỗi attempt?

Nếu lần đầu gửi `Idempotency-Key: pay-10001` rồi retry gửi `pay-10002`, server có thể coi đó là **hai ý định**. Key mới phá đi tính chống lặp của một thao tác. Hãy tạo một **operation ID ổn định** trước request đầu, rồi sử dụng lại khi retry đúng cùng thao tác theo contract.

## 16. Retry storm, proxy retry và timeout chồng tầng

Một hệ thống có thể có ba tầng retry:

```text
Mobile app:    tối đa 3 lần POST /orders
API gateway:   tối đa 2 upstream attempts
Orders server: tối đa 3 lần gọi Inventory
```

Trong điều kiện xấu, tổng Inventory calls có thể lên tới:

```text
3 × 2 × 3 = 18 Inventory attempts
```

Nếu mỗi tầng tự cấp **timeout 3 giây mới** và tạo **operation ID mới**, ta đồng thời tăng:

- Thời gian chờ người dùng;
- Tải lên service đang quá tải;
- Khả năng xử lý trùng;
- Độ khó đối chiếu nguyên nhân;
- Nguy cơ lock/queue giữ lâu sau khi caller ngừng chờ.

Các chính sách cần phối hợp:

- Chọn **tầng sở hữu retry** hợp lý, tránh retry không kiểm soát ở mọi hop.
- Dùng **overall deadline** chia sẻ giữa attempts, backoff và bước tra cứu trạng thái.
- Áp **bounded attempts**, exponential backoff + jitter và retry quota.
- Không replay request body không thể phát lại như upload streaming nếu client/server không hỗ trợ.
- Giữ **cùng operation/idempotency key** qua những lần phát lại thuộc cùng ý định.
- Có circuit breaker/concurrency limit và queue bounds để bảo vệ downstream.

**Không giả định proxy sẽ tự hiểu `Idempotency-Key`**. Nếu proxy có retry policy, phải cấu hình phù hợp method/body và contract của backend.

## 17. Kết nối bị đặt lại hoặc response bị cắt cũng tạo outcome bất định

Ambiguous outcome **không chỉ** xuất hiện khi đồng hồ timeout hết. Response có thể bị cắt sau khi server commit:

```text
Client ── POST /orders ──> Gateway ──> Orders
                         │
                 Orders commit order O-42
                         │
               HTTP/1.1 201 Created
               Content-Type: application/json
               Body mới gửi nửa chừng
                         │
                 Connection reset
```

Client có thể đã nhận status `201` nhưng chưa có đủ JSON chứa `orderId`. Nếu chỉ dựa vào việc không parse được body rồi gửi lại `POST`, có thể tạo thêm đơn.

### HTTP framing và Content-Encoding

- Với HTTP/1.1 `Content-Length: 1000` mà chỉ nhận 400 byte, body bị cắt.
- Với `Transfer-Encoding: chunked`, thiếu chunk kết thúc hợp lệ khiến message incomplete.
- Với HTTP/2/3, stream reset hoặc kết thúc bất thường có thể xảy ra sau response headers.
- Với `Content-Encoding: gzip`, body nén bị cắt có thể dẫn tới lỗi giải nén/CRC, ngoài lỗi HTTP framing.
- Với `204 No Content` hay `304 Not Modified`, **không có response body theo ngữ nghĩa**; đừng coi thiếu body là dấu hiệu timeout.

**Status nhận được và body hoàn chỉnh là hai trục độc lập.** Nếu server báo `201` nhưng body thiếu, ưu tiên **tra cứu theo operation ID** trước khi tạo side effect mới.

### Connection close khác kết quả nghiệp vụ

TCP FIN, TCP RST, TLS close, HTTP/2 `RST_STREAM` và QUIC `RESET_STREAM` là tín hiệu ở các lớp khác nhau. Không cái nào tự nói “payment failed”. Ngược lại, một HTTP response `504` là thông điệp do gateway gửi, cũng không chứng minh trạng thái commit ở backend.

## 18. Transactional outbox và event consumer: chống trùng sau HTTP

Ngay cả khi endpoint HTTP chống trùng thành công, tác dụng phụ có thể đi qua message broker, webhook hoặc email worker:

```text
POST /orders (Idempotency-Key: K)
    │
    ▼
Orders DB: ghi order + outbox event trong cùng transaction
    │
    ▼
Outbox publisher gửi event tới broker
    │
    ▼
Consumer gửi email / giữ hàng / ghi ledger
```

Một outbox giúp **ghi ý định phát sự kiện cùng transaction với dữ liệu nghiệp vụ**; nếu publisher crash trước khi ack broker, event có thể được gửi lại. Vì thế consumer vẫn cần **deduplication/idempotency theo event ID**.

### Một consumer xử lý event có thể nhận nhiều lần

```text
Event E-42 nhận lần 1
  → consumer thực hiện tác dụng phụ
  → crash trước khi ACK

Broker gửi lại Event E-42
  → consumer nhận lần 2
```

Nếu consumer không lưu **event ID đã xử lý** hoặc không làm thao tác idempotent, tác dụng phụ xảy ra hai lần.

Một hướng thiết kế:

- Mỗi event có **event ID ổn định**.
- Consumer có ràng buộc duy nhất `(consumerGroup, eventId)` hoặc idempotency ở tài nguyên đích.
- Dùng transaction để đồng bộ **ghi business state và dấu đã xử lý**, nếu chúng cùng database.
- Với external side effect (email/SMS/PSP), cần **provider deduplication** hoặc đối soát; transaction DB nội bộ không tự gộp với dịch vụ ngoài.
- Webhook có thể gửi lặp/đến khác thứ tự; consumer xử lý **duplicate và reorder** theo contract, không giả định mỗi sự kiện đến đúng một lần.

**Idempotency ở HTTP ingress là cần thiết nhưng chưa đủ cho end-to-end effects.** Muốn “đúng một tác dụng nghiệp vụ” phải xem cả các bước downstream sau khi request được chấp nhận.

## 19. Quan sát và đối soát: biết gì, chưa biết gì?

Một trace hữu ích nối toàn hành trình:

```text
trace_id=tr-008-1
operation_id=op-874
idempotency_key_hash=...
method=POST
route=/payments
attempt=1
caller_timeout_ms=3000
caller_elapsed_ms=3012
caller_result=timeout
http_status=none
backend_operation_state=UNKNOWN
```

Phía backend có thể có log khác:

```text
trace_id=tr-008-1
operation_id=op-874
request_received=true
provider_reference=psp-573
provider_outcome=confirmed
operation_state=SUCCEEDED
response_status_intended=201
response_delivery_to_client=unknown
```

Đây là **log schema minh họa**, không phải HTTP headers. Nhờ `operation_id`, ta biết hai log nói về **cùng thao tác** dù client không nhận `201`.

### Các trường nên theo dõi

| Trường | Câu hỏi được giải đáp |
|---|---|
| `operation_id` / idempotency key reference | Các attempts thuộc cùng ý định nào? |
| `request_id` / `trace_id` | Nối các hop client → gateway → backend |
| `attempt_index` | Có bao nhiêu lần gửi? |
| `request_received` / `request_body_complete` | Backend đã nhận đủ request chưa? |
| `business_state` | `PENDING`, `UNKNOWN`, `SUCCEEDED` hay `FAILED`? |
| `commit_id` / provider reference | Có bằng chứng commit/PSP không? |
| `http_status_received` | Client đã nhận status HTTP thật chưa? |
| `response_body_complete` | Client có đọc đủ body không? |
| `failure_stage` / exception class | DNS, connect, TLS, write, upstream, response body, parser? |
| `remaining_budget_ms` | Retry có còn thời gian không? |
| `reconciliation_age_ms` | Operation ở UNKNOWN bao lâu? |

Đừng log raw `Authorization`, token, thông tin thẻ hoặc body thanh toán. Idempotency key có thể cho phép liên kết yêu cầu hoặc tra cứu operation; hãy áp chính sách bảo vệ, tránh log công khai key nếu nó được dùng như secret/identifier nhạy cảm. Có thể ghi **hash/short reference** theo policy để correlating.

### Theo dõi những trường hợp cần xử lý thủ công

Một dashboard vận hành nên phát hiện:

- `UNKNOWN` quá thời gian dự kiến;
- Request có cùng key nhưng payload fingerprint khác;
- Cùng `orderId` có nhiều payment resource;
- PSP đã confirm nhưng DB nội bộ vẫn PENDING;
- Webhook bị gửi lặp hoặc đến muộn;
- Retry count tăng bất thường;
- Client timeout tăng nhưng backend commit rate vẫn cao.

Đây là dấu hiệu cần **đối soát**, không phải bằng chứng mọi request timeout đều thất bại.

## 20. Trải nghiệm người dùng: “Chưa xác nhận” khác “Thất bại”

Một UI sai có thể là:

```text
POST /payments timeout
→ hiện "Thanh toán thất bại"
→ nút "Thanh toán lại" sinh operation ID mới
→ có thể charge trùng
```

Một luồng UX an toàn hơn:

```mermaid
flowchart TD
    A["Người dùng xác nhận thanh toán"] --> B["Tạo operation ID ổn định"]
    B --> C["Gửi POST với idempotency key"]
    C --> D{"Nhận kết quả?"}
    D -->|201 + dữ liệu đầy đủ| E["Hiển thị thành công"]
    D -->|202| F["Hiển thị đang xử lý"]
    D -->|Timeout / 502 / 504 / response cắt| G["Hiển thị chưa xác nhận"]
    F --> H["GET status theo operation ID"]
    G --> H
    H --> I{"Trạng thái nghiệp vụ"}
    I -->|SUCCEEDED| E
    I -->|FAILED xác định| J["Hiển thị thất bại và hướng dẫn xử lý"]
    I -->|PENDING/UNKNOWN| K["Tiếp tục theo dõi/đối soát"]
    K --> H
```

Sơ đồ là mô hình logic; ứng dụng thực cần **giới hạn số lần polling và thời gian theo dõi**, có thông báo/bất đồng bộ hoặc hỗ trợ thủ công khi quá lâu. Không đặt một vòng polling vô hạn trong trình duyệt.

### Khi người dùng nhấn nút nhiều lần

Trong cùng một thao tác:

- Vô hiệu hóa nút khi đang gửi hoặc vẫn chưa xác nhận, tùy UX.
- Nếu cho phép nhấn lại để tiếp tục, **giữ operation ID** của thao tác đang chờ.
- Không tạo thêm payment độc lập cho cùng một ý định.
- Cung cấp mã tham chiếu để hỗ trợ tra cứu và đối soát.
- Cho phép hủy chỉ khi có **hợp đồng cancellation**; hủy giao diện hoặc HTTP request không đảm bảo hủy thanh toán đã commit.

**Trạng thái `UNKNOWN` là một kết quả kỹ thuật cần được thiết kế**, không phải lỗi hiếm nên bỏ qua.

## 21. Các tình huống nghiệp vụ cần chiến lược khác nhau

| Nghiệp vụ | Nếu response mất, có thể đã xảy ra gì? | Hướng xử lý |
|---|---|---|
| **Thanh toán** | Đã charge/authorize/capture | Operation ID, PSP idempotency, đối soát reference |
| **Tạo đơn** | Đơn đã được tạo nhưng client chưa biết ID | Idempotency key, `GET /operations/{id}` hoặc tìm theo client reference |
| **Giữ chỗ** | Ghế đã bị giữ, có expiry | Reservation ID, trạng thái/TTL, không giữ hai lần |
| **Trừ tồn kho** | Inventory reservation đã ghi | Idempotent reservation, release/compensation có kiểm soát |
| **Chuyển tiền** | Ledger đã ghi, response thiếu | Transaction reference, đối soát, không tự transfer lần hai |
| **Gửi email/SMS** | Provider đã gửi nhưng response timeout | Message ID, provider dedup/receipt; chấp nhận eventual state |
| **Tạo báo cáo** | Job đã được xếp hàng | `202` + job ID + trạng thái, không tạo nhiều job |
| **PUT cập nhật resource** | Desired state đã được đặt nhưng response mất | GET resource, ETag/If-Match, xem có concurrent updates |
| **DELETE resource** | Resource đã bị xóa nhưng retry thấy 404 | Idempotent intended effect, xử lý status theo contract |
| **GET lấy dữ liệu** | Server đã trả byte nhưng client không nhận | Bounded retry/cache/conditional GET; không có business mutation theo semantics |

### Compensation không phải rollback tức thời

Trong một saga, nếu charge thành công nhưng tạo đơn thất bại, hệ thống có thể cần **refund/void/compensating action**. Đây thường là **một thao tác mới với trạng thái và kết quả riêng**, không có nghĩa HTTP timeout tự đảo ngược thanh toán.

## 22. Các mẫu sai thường dẫn tới lỗi nghiêm trọng

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Timeout = payment FAILED | Người dùng thanh toán lại, có thể trả hai lần | Dùng UNKNOWN + status lookup |
| Mỗi retry sinh UUID mới | Server coi là nhiều ý định | Giữ key cho cùng logical operation |
| Chỉ đặt unique key **sau** khi gọi PSP | Hai request cùng lúc đều charge | Atomic claim trước side effect, provider idempotency |
| Coi database unique constraint là đủ với PSP | Crash giữa PSP commit và DB update vẫn khó biết | Cùng PSP reference/key và reconciliation |
| Cùng key nhưng payload thay đổi | Replay/mismatch khó xác định | Fingerprint và reject key reuse không phù hợp |
| Hết TTL key quá sớm | Retry muộn có thể tạo giao dịch mới | Retention theo contract và rủi ro nghiệp vụ |
| `GET status` trả 404 = chưa làm | Replica/index có thể trễ | Contract consistency/definitive outcome |
| HTTP `504` = chưa commit | Gateway không nhận response, không biết upstream state | Tra operation |
| Nhận `201` rồi body cắt = phải POST lại | Dễ tạo trùng | Tra cứu resource/operation |
| Client tự retry 5 lần và gateway cũng retry 5 lần | Nhân tải 25 attempts | Phối hợp retry ownership/quota |
| Retry không có deadline | Giao diện treo và tạo tải | Budget chung, backoff có jitter |
| Chỉ log `request_id` per attempt | Không nối được các attempts của một ý định | Thêm `operation_id` ổn định |
| Ghi raw idempotency key/token công khai | Lộ thông tin/tạo đường tra cứu | Log hash/reference, kiểm soát quyền |
| Outbox được gửi lại nhưng consumer không dedup | Email/credit/stock event bị thực hiện nhiều lần | Event ID và consumer idempotency |
| Có trạng thái PENDING nhưng không có worker phục hồi | Operation kẹt mãi | Lease/recovery/reconciliation |
| Cho rằng hủy request = rollback | Tác dụng phụ ngoài DB vẫn xảy ra | Cancellation best effort + state machine |

## 23. Bài tập tự kiểm tra

**Câu 1.** Client gửi `POST /payments` rồi timeout sau 3 giây. Có thể kết luận payment thất bại không?

**Đáp án:** Không. Client chỉ biết không nhận kết quả đúng hạn. Payment có thể chưa tới server, đang chạy hoặc đã commit. Cần operation status/idempotency/reconciliation.

**Câu 2.** Payment server commit rồi response `201` bị proxy làm mất. Nếu retry cùng thao tác với **key mới**, rủi ro gì?

**Đáp án:** Server có thể coi đó là một yêu cầu mới và tạo thêm thanh toán. Phải dùng cùng key theo contract hoặc tra cứu operation.

**Câu 3.** `GET /orders/42` timeout. GET có idempotent semantics không?

**Đáp án:** Có theo RFC 9110. Có thể retry giới hạn khi còn budget và endpoint tuân thủ semantics, nhưng không retry vô hạn.

**Câu 4.** `POST /counters/42/increment` timeout rồi gửi lại cùng body. Method này có bảo đảm idempotent không?

**Đáp án:** Không. Tăng bộ đếm là tác dụng phụ không idempotent nếu không có cơ chế nhận diện thao tác đã xử lý.

**Câu 5.** Hai request cùng `Idempotency-Key` và cùng payload đến đồng thời. Chỉ SELECT “chưa có key” trước khi charge có đủ không?

**Đáp án:** Không. Có race condition. Cần unique constraint/atomic claim và phối hợp side effect, provider dedup.

**Câu 6.** Hai POST cùng key nhưng số tiền khác nhau. Backend nên xử lý thế nào?

**Đáp án:** Theo contract chống trùng, phải phát hiện payload fingerprint không khớp và **không thực hiện payment mới** dưới cùng key; trả lỗi/conflict được định nghĩa rõ.

**Câu 7.** Database lưu `PENDING`, PSP charge thành công, server crash trước khi lưu `SUCCEEDED`. Có thể gọi PSP bằng ID mới sau restart không?

**Đáp án:** Không an toàn. Phải tra PSP bằng stable operation/provider reference hoặc sử dụng provider idempotency rồi cập nhật trạng thái.

**Câu 8.** Client nhận `504 Gateway Timeout`. Điều đó chứng minh backend không nhận `POST` chứ?

**Đáp án:** Không. Gateway chỉ không nhận upstream response kịp; backend có thể đã commit.

**Câu 9.** API trả `202 Accepted` cùng `Location: /operations/op-874`. Có thể hiển thị “Thanh toán thành công” ngay không?

**Đáp án:** Không. 202 chỉ chấp nhận xử lý; cần đọc trạng thái operation đến khi có definitive outcome theo contract.

**Câu 10.** Status endpoint trả `200` với JSON `{"state":"PENDING"}`. Có phải payment thành công không?

**Đáp án:** Chưa. HTTP 200 của status lookup chỉ báo truy vấn thành công; trạng thái nghiệp vụ vẫn PENDING.

**Câu 11.** Client timeout POST và status lookup ngay lập tức trả 404. Có được kết luận POST đầu không được thực hiện?

**Đáp án:** Không tự động. Cần biết API có bảo đảm consistency và ý nghĩa 404 là definitive “not accepted” hay không.

**Câu 12.** Một PUT có `If-Match: "version-7"` thành công nhưng response mất. Retry cùng If-Match nhận 412. Điều gì có thể đã xảy ra?

**Đáp án:** Lần đầu đã cập nhật representation sang phiên bản mới, khiến precondition cũ không còn khớp. Cần GET resource và kiểm tra desired state/operation thay vì kết luận lần đầu thất bại.

**Câu 13.** Vì sao `Idempotency-Key` trong header không tự chống trùng trên mọi server?

**Đáp án:** Header cần hợp đồng và logic server thực thi: scope, fingerprint, unique record, concurrency, retention và recovery. HTTP infrastructure không tự tạo những bảo đảm đó.

**Câu 14.** `curl exit 28` có phải HTTP status 408 hoặc 504 không?

**Đáp án:** Không. Exit 28 là timeout của curl. 408/504 chỉ là HTTP status khi có response thật.

**Câu 15.** Browser `fetch` nhận HTTP 503. Promise có tự reject chỉ vì status 503 không?

**Đáp án:** Thông thường không. Fetch resolve `Response` với `status=503`; code phải kiểm tra `response.ok`/status.

**Câu 16.** Nếu browser hết `AbortSignal.timeout`, server có tự rollback transaction đã commit không?

**Đáp án:** Không. Abort là tín hiệu ở phía caller; server/downstream cancellation là best effort và không đảo ngược side effect đã commit.

**Câu 17.** Client có deadline 3 giây, attempt đầu tiêu 2 giây, backoff 500 ms. Còn bao lâu để hoàn tất attempt tiếp theo trước margin?

**Đáp án:** Khoảng 500 ms, không có thêm 3 giây mới. Nếu không đủ để hoàn tất hữu ích, nên dừng retry.

**Câu 18.** Vì sao giữ `operation_id` ổn định quan trọng hơn chỉ có `request_id` mới cho mỗi attempt?

**Đáp án:** `operation_id` liên kết nhiều attempts cùng một ý định, hỗ trợ dedup/tra cứu/đối soát. `request_id` thường chỉ định danh một lần truyền.

**Câu 19.** Outbox event được gửi lại vì consumer crash trước khi ACK. Idempotency HTTP đầu vào đã đủ tránh gửi email hai lần chưa?

**Đáp án:** Chưa. Consumer cần dedup bằng event ID hoặc provider idempotency vì broker có thể redeliver sau bước HTTP.

**Câu 20.** Người dùng thấy “thanh toán đang xác minh” sau timeout. Có phải UX kém hơn báo ngay “thất bại” không?

**Đáp án:** “Chưa xác nhận” phản ánh đúng bằng chứng. Báo “thất bại” khi chưa biết có thể khiến người dùng thanh toán lại và bị trừ tiền hai lần; nên cung cấp tra cứu/đối soát rõ ràng.

## Ghi nhớ

- **Timeout là giới hạn thời gian chờ của caller, không phải bằng chứng server chưa thực hiện thao tác.** Kết quả có thể là `UNKNOWN`.
- **Một thao tác logic cần một định danh ổn định** qua các HTTP attempts. API có idempotency contract mới có thể bảo vệ chống trùng khi retry POST.
- **Method idempotent không đồng nghĩa mọi ứng dụng tự động an toàn**; cần hiểu HTTP semantics và hợp đồng business. `POST` tạo đơn/thanh toán thường cần cơ chế riêng.
- **Atomic claim + unique constraint + payload fingerprint** giúp server kiểm soát request lặp; external side effects vẫn cần provider idempotency/reconciliation.
- **`202 Accepted` không phải đã hoàn thành.** Status endpoint trả `200` cũng không phải payment thành công nếu field `state` còn `PENDING`.
- **`408`, `502`, `503`, `504`, client abort, TCP reset và body bị cắt** không tự chứng minh backend chưa commit.
- **Retry có giới hạn, deadline chung, backoff/jitter, query status và đối soát** phải kết hợp để giảm timeout mà không tạo giao dịch trùng.
- **Cancellation không phải rollback.** Từ HTTP ingress tới worker, PSP, webhook và consumer đều cần suy nghĩ về idempotency.
- Khi UI chưa biết trạng thái, **hiển thị “Chưa xác nhận/Đang kiểm tra”**, không tự thúc người dùng tạo tác dụng phụ mới.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics: safe/idempotent methods, status 408/502/503/504 và retry](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9112 — HTTP/1.1 message framing, incomplete messages](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2 stream semantics](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html)
- [RFC 9111 — HTTP caching và conditional requests](https://www.rfc-editor.org/rfc/rfc9111.html)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpRequest.Builder.timeout](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpRequest.Builder.html#timeout(java.time.Duration))
- [Java SE 17 — HttpTimeoutException](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpTimeoutException.html)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [MDN — AbortSignal.timeout()](https://developer.mozilla.org/en-US/docs/Web/API/AbortSignal/timeout_static)
- [curl — Exit codes](https://everything.curl.dev/cmdline/exitcode.html)
- [curl — manpage: --max-time, --fail-with-body, --write-out](https://curl.se/docs/manpage.html)
- [AWS Builders' Library — Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)
- [Stripe — Idempotent requests](https://docs.stripe.com/api/idempotent_requests)
- [OpenTelemetry — Distributed tracing](https://opentelemetry.io/docs/concepts/signals/traces/)
