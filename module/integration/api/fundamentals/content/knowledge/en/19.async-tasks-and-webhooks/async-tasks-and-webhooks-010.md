# Thông báo trùng, sai thứ tự và sự kiện đến muộn

Một API tích hợp có thể trả `202 Accepted` khi tiếp nhận công việc dài, sau đó gửi **webhook** để thông báo tiến độ hoặc kết quả. Cơ chế này giúp hệ thống nhận không phải giữ kết nối HTTP mở quá lâu, nhưng tạo ra một vấn đề mới: **các thông báo bất đồng bộ không nhất thiết đến đúng một lần, đúng thứ tự, hoặc ngay sau khi sự kiện phát sinh**.

Ví dụ, cổng thanh toán phát các sự kiện `payment.authorized`, `payment.captured` và `payment.refunded`. Nếu callback `refunded` đến trước `captured`, hoặc `captured` được gửi lại sau khi đã hoàn tiền, một consumer cập nhật trạng thái bằng cách “nhận gì ghi nấy” có thể hiển thị giao dịch đã thu tiền trong khi thực tế đã hoàn. Tương tự, xử lý lặp một webhook có thể gửi hai email, cấp quyền hai lần hoặc cộng số dư hai lần.

Bài thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module **INTEGRATION_API_FUNDAMENTALS**. Trong tư duy thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, ta cần thống nhất ngữ nghĩa sự kiện, mã định danh, HTTP acknowledgement, retry, trạng thái nghiệp vụ và cách đối soát khi không chắc thông báo nào là mới nhất. Những quyết định này ảnh hưởng trực tiếp đến bảo mật, độ tin cậy, hiệu năng, khả năng quan sát và tính tương thích của hệ thống.

Sau bài học, người học có thể giải thích vì sao webhook thường mang ngữ nghĩa giao lại *at least once*, thiết kế consumer chịu được sự kiện trùng và sai thứ tự, xử lý cập nhật đến muộn bằng phiên bản hoặc state machine, xây inbox/outbox an toàn, xác minh chữ ký webhook, và kiểm thử các cuộc đua dữ liệu trong thực tế.

## 1. Ba vấn đề khác nhau cần được giải quyết riêng

Xét một payment `pay_810` phát sinh ba sự kiện theo thứ tự nghiệp vụ:

```text
Provider phát:
  E101: payment.authorized    (version 1)
  E102: payment.captured      (version 2)
  E103: payment.refunded      (version 3)
```

Tại phía consumer, thứ tự **nhận** có thể khác:

```text
Thời gian xử lý ở consumer →
  E102      E101      E103      E102
    |         |         |         |
 captured  authorized refunded  captured (gửi lại)
```

| Hiện tượng | Định nghĩa | Sai sót thường gặp |
|---|---|---|
| **Thông báo trùng** (*duplicate delivery*) | Cùng một sự kiện logic được giao nhiều lần | Tăng số dư, gửi email hoặc ghi sổ nhiều lần |
| **Sai thứ tự** (*out-of-order delivery*) | Thứ tự xử lý khác thứ tự nghiệp vụ hoặc thứ tự tạo sự kiện | Trạng thái tiến rồi bị kéo lùi |
| **Sự kiện đến muộn** (*late event*) | Sự kiện có hiệu lực/được tạo trước nhưng tới sau các cập nhật mới hơn | Ghi đè kết quả mới, kích hoạt hành động không còn phù hợp |

Một hệ thống có thể gặp cả ba trong cùng một giao dịch. **Khử trùng theo `eventId` chỉ xử lý một phần của vấn đề đầu tiên**, không tự giải quyết thứ tự hoặc độ trễ, và không thay thế kiểm tra tác dụng nghiệp vụ.

### 1.1. Vì sao các hiện tượng này bình thường?

Webhook thường được gửi qua HTTP; provider có thể retry khi không nhận được `2xx`, kết nối timeout hoặc nội bộ gặp lỗi. Message broker cũng có thể phát lại sau khi consumer crash trước khi xác nhận message.

Trong một hệ thống phân tán:

- Nhiều worker xử lý cùng loại event song song.
- Hai event từ cùng một tài nguyên đi qua các partition/queue khác nhau.
- Một webhook bị lỗi và được retry sau khi webhook mới hơn đã thành công.
- Provider có sự cố tạm thời rồi gửi bù thông báo cũ.
- Đồng hồ, độ trễ mạng, batch và cơ chế backoff khác nhau làm thay đổi thứ tự quan sát.
- Một consumer hoàn tất nghiệp vụ nhưng mất kết nối **trước khi trả HTTP acknowledgement**, khiến provider gửi lại.

Vì vậy consumer không nên coi “đã nhận được một lần” là “sẽ chỉ nhận một lần” nếu hợp đồng của provider không có bảo đảm cụ thể hơn.

## 2. Phân biệt event, lần giao và tác dụng nghiệp vụ

Một webhook có thể có nhiều loại mã định danh:

| Định danh | Trả lời câu hỏi gì? | Ví dụ |
|---|---|---|
| `eventId` | Đây là sự kiện logic nào? | `evt_102` |
| `deliveryId` | Đây là lần giao HTTP nào? | `del_102_retry_2` |
| `resourceId` / `aggregateId` | Sự kiện liên quan đối tượng nào? | `pay_810` |
| `operationId` / `businessReference` | Đây là ý định/tác vụ nghiệp vụ nào? | `op_checkout_810` |
| `eventVersion` / `sequence` | Vị trí cập nhật trong một luồng có thứ tự nào? | `2` đối với `pay_810` |
| `requestId` | Một HTTP request/trace cụ thể nào? | `req_7ad` |

**Không được dùng `deliveryId` thay cho `eventId`** khi khử trùng một sự kiện được provider giao lại với delivery ID mới. Cũng không thể coi mỗi `resourceId` là một sự kiện duy nhất: cùng payment có thể có nhiều sự kiện hợp lệ khác nhau.

Một payload ví dụ do API tích hợp tự định nghĩa:

```json
{
  "eventId": "evt_102",
  "eventType": "payment.captured",
  "eventVersion": 2,
  "resourceId": "pay_810",
  "operationId": "op_checkout_810",
  "occurredAt": "2026-11-27T09:00:05Z",
  "data": {
    "paymentId": "pay_810",
    "amountMinor": 450000,
    "currency": "VND",
    "status": "captured"
  }
}
```

Các trường trên chỉ mang tính **minh họa**. Không phải mọi nhà cung cấp webhook đều có version, operation ID, delivery ID hoặc schema như vậy. Người thiết kế consumer phải đọc **hợp đồng thật của provider** và không bịa ra một thứ tự toàn cục khi provider không cam kết.

### 2.1. Khóa khử trùng phải có phạm vi

Một cách đặt khóa inbox thường gặp:

```text
deduplication_identity = (
    provider_identity,
    provider_account_or_tenant,
    event_id
)
```

Scope cần lấy từ cấu hình và thông tin webhook đã xác minh. Nếu event ID chỉ duy nhất trong phạm vi một merchant account, dùng `eventId` đơn lẻ làm khóa toàn hệ thống có thể làm hai khách hàng vô tình đè nhau.

Nếu provider không có ID ổn định cho **sự kiện logic**, có thể cần khóa nghiệp vụ gồm loại sự kiện, mã giao dịch và phiên bản hoặc định danh message do provider công bố. Không tự chọn hash của toàn body nếu metadata hoặc timestamp giao lại thay đổi khiến cùng một sự kiện có hash mới.

### 2.2. Không phải event ID nào cũng đại diện cùng một tác dụng

Provider có thể phát **hai event khác ID nhưng cùng nói về một giao dịch đã captured**, ví dụ một event mô tả thay đổi trạng thái, một event mô tả settlement. Khử trùng bằng event ID vẫn phải đi kèm ràng buộc nghiệp vụ như **mỗi charge reference chỉ được ghi sổ một lần**.

Ngược lại, hai sự kiện khác nhau cho cùng một resource không được bỏ chỉ vì đã xử lý một event trước đó. Cần phân biệt **khử trùng thông điệp** với **đảm bảo tác dụng nghiệp vụ không bị áp nhiều lần**.

## 3. At-least-once không có nghĩa exactly-once

Một cơ chế giao webhook phổ biến có ngữ nghĩa **at least once trong phạm vi retry/retention của provider**: provider có thể phát lại cùng event nếu chưa nhận được xác nhận. Đây không phải lời hứa mọi webhook luôn được giao thành công; webhook có thể bị loại sau giới hạn retry và phải được phát hiện qua đối soát.

```mermaid
sequenceDiagram
  participant P as Provider
  participant A as Webhook API
  participant D as Database
  P->>A: POST event E102
  A->>D: Ghi E102 và cập nhật trạng thái (COMMIT)
  D-->>A: Thành công
  Note over A,P: HTTP response bị mất trên mạng
  A--xP: 204 không tới được provider
  P->>A: Retry event E102 (cùng eventId)
  A->>D: Kiểm tra event E102 đã tồn tại
  D-->>A: Đã tiếp nhận/xử lý
  A-->>P: 204 No Content
```

Tại đây, provider chỉ biết chưa nhận acknowledgement, không biết consumer đã commit hay chưa. Retry là hành vi hợp lý của provider, còn consumer phải có khả năng **nhận lại mà không tạo side effect trùng**.

Nếu consumer lưu `eventId` **sau** khi phát email hoặc ghi sổ, một crash giữa hai bước có thể khiến lần retry phát email/ghi sổ thêm lần nữa. Do đó phải thiết kế **thứ tự ghi và tính nguyên tử** của các thao tác, không chỉ bổ sung một câu `if (seen(eventId)) return` trong bộ nhớ.

### 3.1. Hai chiều acknowledgement

Có thể có hai lớp xác nhận:

1. **HTTP acknowledgement tới provider:** “Webhook đã được tiếp nhận bền vững hoặc đã xử lý theo chính sách”.
2. **Business completion của consumer:** “Tác dụng nghiệp vụ liên quan đã xử lý xong”.

Nếu webhook handler chỉ ghi event vào **durable inbox/queue** rồi trả `204`, điều đó hợp lệ khi **hợp đồng nội bộ bảo đảm có worker xử lý sau**. Nó không đồng nghĩa business completion đã thành công. Cần theo dõi backlog và có đường phục hồi khi worker lỗi.

Không nên trả `2xx` trước khi lưu bền vững hoặc xử lý an toàn nếu mất tiến trình ở thời điểm đó sẽ làm mất event vĩnh viễn.

## 4. Thiết kế pipeline tiếp nhận webhook

Một pipeline có thể gồm:

```mermaid
flowchart TD
  A["POST webhook"] --> B["Kiểm tra TLS, kích thước, nguồn và chữ ký"]
  B --> C{"Hợp lệ?"}
  C -->|Không| X["Từ chối + log an toàn"]
  C -->|Có| D["Parse schema và map account/tenant"]
  D --> E["Lưu durable inbox theo unique event identity"]
  E --> F{"Commit thành công?"}
  F -->|Không| Y["Lỗi tạm thời; provider có thể giao lại"]
  F -->|Có| G["2xx acknowledgement nhanh"]
  E --> H["Worker xử lý event"]
  H --> I["Kiểm tra version, state machine và business idempotency"]
  I --> J["Transaction: cập nhật trạng thái + outbox"]
  J --> K["Gửi thông báo/đồng bộ downstream"]
```

Hệ thống có thể xử lý nghiệp vụ ngay trong HTTP handler nếu rất ngắn, nhưng nên hiểu giới hạn timeout/retry của provider và tránh giữ kết nối lâu. Với workflow lớn, **durable inbox + xử lý bất đồng bộ** thường dễ kiểm soát quá tải hơn.

Các trách nhiệm theo lớp:

| Lớp | Cần thực hiện | Không nên làm |
|---|---|---|
| Edge/gateway | TLS, giới hạn byte/header, rate limit phù hợp | Dùng whitelist IP như bằng chứng xác thực duy nhất |
| Webhook handler | Xác minh chữ ký trên raw body, parse và định danh provider | Tin event JSON chưa xác thực |
| Inbox | Unique key và ghi bền vững; nhận lại idempotent | Lưu vào bộ nhớ instance rồi ack |
| Worker | Kiểm tra thứ tự, quyền, state transition và tác dụng | Mỗi lần nhận là tăng số dư không kiểm tra |
| DB transaction | Ghi nhận event/business state/outbox nhất quán | Cập nhật nhiều bảng rời rạc rồi coi đã atomic |
| Reconciliation | Tra cứu nguồn sự thật khi thiếu event hoặc trạng thái mâu thuẫn | Gửi lại side effect chỉ vì không thấy webhook |
| Monitoring | Theo dõi trùng, lag, gap, retry, dead letter | Ghi raw secrets để debug |

## 5. Lưu sự kiện trùng bằng inbox và unique constraint

Một **inbox table** lưu event đã tiếp nhận để worker có thể khử trùng và phục hồi:

```sql
CREATE TABLE webhook_inbox (
  provider          TEXT NOT NULL,
  provider_account  TEXT NOT NULL,
  event_id          TEXT NOT NULL,
  resource_id       TEXT NOT NULL,
  event_type        TEXT NOT NULL,
  event_version     BIGINT,
  payload           JSONB NOT NULL,
  state             TEXT NOT NULL,
  received_at       TIMESTAMPTZ NOT NULL,
  processed_at      TIMESTAMPTZ,
  attempts          INTEGER NOT NULL DEFAULT 0,
  PRIMARY KEY (provider, provider_account, event_id)
);
```

Khi nhận webhook hợp lệ, thử ghi record bằng **INSERT có ràng buộc uniqueness** trong transaction:

```sql
INSERT INTO webhook_inbox (
  provider, provider_account, event_id, resource_id,
  event_type, event_version, payload, state, received_at
)
VALUES (
  :provider, :account, :event_id, :resource_id,
  :event_type, :version, :payload, 'RECEIVED', :now
)
ON CONFLICT DO NOTHING;
```

Với cùng khóa, hai request đồng thời tranh insert; uniqueness ở database quyết định một record được ghi. Nếu đã tồn tại, cần kiểm tra nó có đúng là **cùng sự kiện logic** và trạng thái xử lý, không chỉ bỏ qua mọi thứ một cách mù quáng.

Một cách đơn giản để tiếp nhận:

1. Xác minh webhook, giới hạn kích thước và parse schema.
2. Tính định danh dedup đáng tin.
3. Ghi event vào durable inbox với unique constraint.
4. Nếu conflict, xác minh metadata/các trường cốt lõi không mâu thuẫn; không tạo tác dụng mới.
5. Chỉ sau khi transaction tiếp nhận thành công, trả `200` hoặc `204` theo contract.
6. Worker xử lý record chưa chốt, bảo vệ tác dụng bằng transaction và business constraints.

### 5.1. “Đã ghi inbox” không nhất thiết là “đã xử lý xong”

Giả sử event E102 đang có `state=RECEIVED`. Một delivery trùng đến và thấy E102 đã tồn tại: handler có thể `204` nếu record bền vững và worker có cơ chế tiếp tục. Nhưng hệ thống không được đánh dấu giao dịch `captured` chỉ vì thấy event đã được tiếp nhận.

Tương tự, nếu inbox tồn tại ở `FAILED_RETRYABLE`, lần webhook trùng **không nên tạo một event row mới**, nhưng worker phải còn đường xử lý lại row đã lưu. Đừng dùng câu `if exists then return` làm mất khả năng phục hồi.

### 5.2. Hai người xử lý cùng row inbox

Nếu có nhiều worker, chỉ đọc `state=RECEIVED` ở hai tiến trình rồi cùng thực thi sẽ tạo một race khác. Cần:

- Claim công việc bằng transaction, row lock hoặc compare-and-swap phù hợp.
- Chọn một worker chủ trì và đặt timeout/lease khi tác vụ dài.
- Lưu số lần thử và thời gian hẹn xử lý tiếp theo.
- Khi lease hết hạn, xét worker cũ có thể vẫn gây side effect; cần fencing/idempotency downstream.
- Không chuyển `PROCESSED` thành `RECEIVED` chỉ vì callback trùng.

Một queue có cơ chế delivery lock cũng có thể hỗ trợ, nhưng **khóa ở queue không tự bảo vệ DB và dịch vụ ngoài** khi handler crash trước acknowledgement.

## 6. Áp tác dụng nghiệp vụ nguyên tử với event processing

Ví dụ E102 thể hiện một khoản thanh toán đã captured. Nếu handler làm:

```text
UPDATE orders SET paid = true
COMMIT
INSERT webhook_inbox(event_id = E102)
COMMIT
```

Crash sau bước đầu khiến retry gặp event chưa lưu trong inbox. Nếu business action có tác dụng cộng/trừ, kết quả có thể bị áp lại.

Với **business state trong cùng một DB**, có thể thực hiện các thay đổi trong **một transaction**:

```text
BEGIN TRANSACTION

  claim inbox row E102 bằng cơ chế khóa/điều kiện
  kiểm tra E102 chưa PROCESSED

  kiểm tra event_type và các điều kiện nghiệp vụ
  kiểm tra payment reference chưa tạo tác dụng trùng
  cập nhật payment/order state theo policy
  ghi ledger/event ứng với unique business reference
  ghi outbox notification cần phát

  UPDATE inbox SET state = PROCESSED, processed_at = now()

COMMIT
```

Ưu điểm: nếu transaction rollback, cả hiệu quả nghiệp vụ và trạng thái inbox rollback; lần sau có thể thử lại đúng row. Nếu commit thành công nhưng worker crash trước khi ack queue, lần xử lý lại thấy `PROCESSED` và không áp side effect một lần nữa.

**Giới hạn:** Transaction này chỉ bảo vệ những thao tác nằm trong **cùng phạm vi giao dịch DB**. Nếu cần gửi email hoặc gọi HTTP bên thứ ba, hãy dùng outbox/reference/idempotency tại dịch vụ đích, không gọi HTTP trong DB transaction rồi tuyên bố mọi tác dụng đã atomic.

### 6.1. Unique business reference bổ sung cho event dedup

Hai event ID khác nhau có thể cùng đại diện cho một khoản thu duy nhất. Nếu cập nhật ledger, dùng ràng buộc nghiệp vụ:

```sql
CREATE TABLE captured_payments (
  payment_id          TEXT PRIMARY KEY,
  provider_reference  TEXT NOT NULL UNIQUE,
  amount_minor        BIGINT NOT NULL,
  currency            TEXT NOT NULL,
  captured_at         TIMESTAMPTZ NOT NULL
);
```

Với cùng provider reference, hai event `captured` không được tạo hai bản ghi captured. Nhưng nếu provider cho phép nhiều lần capture cho một authorization, phải chọn **capture ID** hoặc khóa nghiệp vụ phù hợp; không gộp nhiều capture hợp lệ thành một. **Unique key phải phản ánh thực tế nghiệp vụ**, không thể dùng mã tài nguyên chung một cách máy móc.

## 7. Sự kiện sai thứ tự: cần biết “thứ tự của cái gì?”

Giả sử provider phát:

```text
Version 1: payment.authorized
Version 2: payment.captured
Version 3: payment.refunded
```

Consumer có thể nhận version `3` trước version `2`. Nhưng để xử lý đúng, cần biết **version có phạm vi và ý nghĩa gì**.

Các khả năng khác nhau:

| Metadata từ provider | Có thể suy ra | Không nên suy ra |
|---|---|---|
| Monotonic `version` **theo payment** | Version 3 mới hơn 2 trên cùng payment | Version 3 mới hơn một event của payment khác |
| Sequence **theo partition** | Thứ tự trong một partition cụ thể | Thứ tự toàn hệ thống giữa các partition |
| `occurredAt` | Thời điểm publisher ghi nhận sự kiện | Thứ tự tuyệt đối của mọi event, không có tie/clock skew |
| `deliveredAt` | Lúc provider/gateway gửi thông báo | Thứ tự thực hiện nghiệp vụ |
| `receivedAt` | Lúc consumer quan sát callback | Thứ tự tạo sự kiện ở nguồn |
| Không có sequence/version | Chỉ biết type, ID, payload và các thông tin đi kèm | Không được tự coi thứ tự nhận là thứ tự nghiệp vụ |

**Dùng timestamp thay cho version thường không đáng tin** nếu đồng hồ các thành phần khác nhau, thời gian có độ chính xác thấp, hoặc sự kiện được phát lại sau đó. `receivedAt` rất hữu ích đo độ trễ, nhưng không phải bằng chứng cập nhật nào là mới nhất.

### 7.1. Cập nhật trạng thái kiểu snapshot có version

Nếu mỗi event mang **ảnh chụp trạng thái hiện tại** sau thay đổi và provider bảo đảm version tăng theo một resource, consumer có thể chỉ áp event có version **lớn hơn** version đã ghi:

```sql
UPDATE payment_projections
SET status = :incoming_status,
    source_version = :incoming_version,
    updated_at = :now
WHERE payment_id = :payment_id
  AND source_version < :incoming_version;
```

Đây là mẫu *monotonic version update*. Nó hữu ích khi:

- `source_version` tăng nghiêm ngặt theo payment.
- Payload thực sự đủ để cập nhật projection tại version đó.
- Phiên bản được phát từ **nguồn có thẩm quyền**.
- Việc bỏ qua version cũ **không làm mất một tác dụng tăng dần bắt buộc**.

Nếu chưa có row, cần cơ chế insert/upsert nguyên tử theo version và tenant scope. Câu `UPDATE` trên chỉ minh họa cách **ngăn ghi lùi** khi row đã tồn tại.

### 7.2. Không dùng version lớn hơn để bỏ qua mọi delta event

Một sự kiện kiểu **delta** như `inventory.decremented(quantity=2)` hoặc `ledger.entry.created(amount=...)` không thể luôn áp “version cao nhất thắng”. Nếu nhận version 3 trước version 2 rồi bỏ version 2, hệ thống có thể thiếu một lần trừ tồn kho hoặc một bút toán.

Cần phân biệt:

- **State snapshot event:** chứa trạng thái đầy đủ tại version N; có thể lấy snapshot mới nhất khi hợp đồng cho phép.
- **Delta event:** chứa thay đổi tăng dần; có thể phải xử lý mọi delta chính xác một lần theo thứ tự phù hợp.
- **Fact/event không thể đảo:** như “payment đã captured”, cần ghi nhận sự kiện nghiệp vụ dù projection hiện tại đã chuyển sang refunded.

Với delta, các lựa chọn gồm buffer các version đến sau, phát hiện gap và yêu cầu replay, hoặc **đọc snapshot/ledger authoritative** rồi rebuild projection. Không giải quyết thiếu event bằng cách im lặng lấy version cao nhất nếu không có bảo đảm dữ liệu đầy đủ.

## 8. Xử lý thiếu version và khoảng trống trong luồng

Giả sử consumer đang ở version 5 và nhận version 8:

```text
Local projection: version 5
Incoming event:   version 8
Missing:          version 6, version 7 (chưa nhận hoặc đã mất)
```

Quyết định phụ thuộc loại event:

| Loại stream | Có thể làm gì? |
|---|---|
| Snapshot đầy đủ, version 8 chứa toàn trạng thái cần thiết | Có thể cập nhật thẳng 8, nhưng vẫn xét tác dụng phụ bắt buộc của các sự kiện bỏ qua |
| Delta phải áp tuần tự | Đưa 8 vào pending, tìm/replay 6 và 7, hoặc rebuild từ snapshot đáng tin |
| Event bất biến cần ledger | Ghi event vào event store, đối soát nguồn để phát hiện mọi fact bị thiếu |
| Provider không có API replay | Tra cứu trạng thái resource hiện tại, kết hợp hồ sơ nghiệp vụ và manual review nếu không thể chứng minh đầy đủ |

Không phải hệ thống nào cũng có version liên tục. Provider có thể chỉ tăng version khi một loại trường nhất định thay đổi, hoặc có các phiên bản ẩn không phát webhook. **Gap detection chỉ có ý nghĩa khi hợp đồng bảo đảm ý nghĩa sequence và khả năng nhận đầy đủ các số trung gian**.

### 8.1. Chống ghi lùi khi hai worker chạy đồng thời

Ví dụ:

```text
Worker A: event version 7, đang xử lý chậm
Worker B: event version 8, hoàn tất và ghi state=REFUNDED
Worker A: ghi state=CAPTURED từ version 7
```

Nếu không có kiểm soát đồng thời, A ghi đè B. Ngoài filter version, có thể dùng:

- Transaction và row lock với invariant nguồn.
- Optimistic concurrency bằng `version` hiện tại.
- Conditional update chỉ khi incoming version mới hơn.
- State transition check phù hợp nghiệp vụ.
- Phân vùng queue theo aggregate key để giảm race (nhưng vẫn không thay thế idempotency).

Việc xử lý sự kiện *theo thứ tự nhận* trên từng worker không đủ nếu có nhiều worker hoặc consumer có thể restart.

## 9. Sự kiện đến muộn và state machine nghiệp vụ

**Sự kiện đến muộn** khác với “trùng event”. Một event đến muộn có thể chưa từng được consumer nhìn thấy; nó có `eventId` mới, nhưng phản ánh trạng thái trong quá khứ.

Ví dụ:

```text
09:00  Payment captured (E102)
09:05  Payment refunded (E103)
09:06  Consumer nhận E103
09:10  Consumer mới nhận E102 do retry
```

Nếu mọi callback đều thực thi `payment.status = event.status`, ở 09:10 hệ thống sẽ hiển thị `captured` dù khoản tiền đã hoàn. Một policy chỉ cho phép chuyển trạng thái hợp lệ sẽ chặn việc ghi lùi.

### 9.1. Ma trận chuyển trạng thái minh họa

| Trạng thái hiện tại | Event đến | Hành vi |
|---|---|---|
| `PENDING` | `payment.authorized` | Chuyển `AUTHORIZED` nếu thông tin hợp lệ |
| `AUTHORIZED` | `payment.captured` | Chuyển `CAPTURED`, ghi nhận capture một lần |
| `CAPTURED` | `payment.refunded` | Chuyển `REFUNDED` khi refund đã xác minh |
| `REFUNDED` | `payment.captured` cũ | Không ghi lùi; có thể lưu fact/history nếu chưa có |
| `CAPTURED` | `payment.authorized` cũ | Không ghi lùi |
| `FAILED_FINAL` | `payment.captured` | Không tự ghi đè; điều tra mâu thuẫn hoặc model trạng thái sai |
| Bất kỳ trạng thái nào | Event chưa hiểu/schema không tương thích | Quarantine và cảnh báo, không cập nhật tùy tiện |

Đây là **mô hình rút gọn cho bài học**, không phải state machine chuẩn của mọi payment provider. Thực tế có partial capture, multiple refund, authorization reversal, chargeback, settlement và các chuyển tiếp phức tạp hơn. Với nhiều refund, trạng thái `REFUNDED` đơn giản có thể không đủ; nên mô hình hóa **từng refund transaction**.

### 9.2. Ghi nhận fact trước khi cập nhật projection

Một nguyên tắc tốt là phân biệt:

1. **Fact:** Provider xác nhận `capture_01` đã xảy ra.
2. **Projection:** Trạng thái hiện tại của payment là `refunded`.
3. **Action:** Có cần cấp quyền, ghi ledger, gửi thông báo hay hoàn tồn kho không?

Khi E102 `captured` đến muộn sau E103 `refunded`, consumer có thể lưu fact capture nếu chưa ghi nhưng **không tự chuyển projection về captured**, và không gửi email “thanh toán thành công” muộn nếu workflow đã xác nhận refund và chính sách không muốn thông báo đó.

Trong nhiều nghiệp vụ, **lưu fact cũ** vẫn quan trọng cho audit/ledger, ngay cả khi không áp nó như một cập nhật trạng thái cuối. Vì thế “event cũ → bỏ hết” không phải quy tắc phổ quát.

## 10. Event time, processing time và lateness window

Các thời điểm thường gặp:

```json
{
  "eventId": "evt_103",
  "resourceId": "pay_810",
  "occurredAt": "2026-11-27T09:05:00Z",
  "publishedAt": "2026-11-27T09:05:01Z",
  "receivedAt": "2026-11-27T09:10:30Z"
}
```

Ý nghĩa:

- `occurredAt`: thời điểm nghiệp vụ phát sinh tại nguồn, theo định nghĩa provider.
- `publishedAt`: thời điểm publisher đưa event vào kênh phát.
- `receivedAt`: thời điểm consumer nhận.
- `processedAt`: thời điểm consumer áp hoặc bỏ qua event theo policy.
- `effectiveAt` (nếu có): thời điểm một quy tắc/hiệu lực nghiệp vụ bắt đầu, có thể khác occurredAt.

Có thể đo **delivery lag** bằng `receivedAt - occurredAt` nếu đồng hồ và định nghĩa đủ đáng tin. Không dùng kết quả đó làm bằng chứng thứ tự tuyệt đối giữa các nguồn không đồng bộ đồng hồ.

### 10.1. Watermark và cửa sổ đến muộn

Trong xử lý stream hoặc analytics, một pipeline có thể dùng **watermark** và *allowed lateness* để quyết định khi nào đóng cửa sổ tổng hợp. Ví dụ báo cáo theo giờ chấp nhận event trễ tới 15 phút, rồi thực hiện cập nhật bù/đối soát nếu tới sau.

Nhưng **watermark phục vụ tính toán theo event time** không được tự áp dụng như chính sách xóa bỏ giao dịch tài chính đến muộn. Một callback thanh toán trễ nhiều giờ vẫn có thể là bằng chứng có giá trị. Tùy domain, cần cơ chế sửa kết quả lịch sử, phát bản cập nhật bù, hoặc đối soát thủ công.

**Cửa sổ giữ dữ liệu** và **độ trễ chấp nhận** là hai chính sách khác nhau: event dedup có TTL, analytics có watermark, còn ledger có thời gian lưu/audit riêng.

## 11. Khi không có sequence hoặc version đáng tin

Nhiều provider chỉ gửi `eventType`, `resourceId` và timestamp, không cam kết tăng version theo đối tượng. Trong trường hợp đó, **đừng giả định có thể sắp xếp đúng mọi event bằng `createdAt`**.

Một chiến lược an toàn hơn cho event kiểu “đối tượng đã thay đổi”:

1. Xác minh và lưu event vào inbox.
2. Dùng event để đánh dấu resource cần đồng bộ, không coi payload là trạng thái cuối.
3. Gọi **GET resource/status** từ provider có thẩm quyền bằng reference đáng tin.
4. Dựa trên kết quả truy vấn authoritative để cập nhật projection theo transaction/version nội bộ.
5. Nếu provider vẫn trả trạng thái chưa nhất quán hoặc không sẵn sàng, để `RECONCILING` và thử lại có giới hạn.

```mermaid
sequenceDiagram
  participant P as Provider
  participant W as Webhook receiver
  participant D as Inbox/DB
  participant R as Reconciler
  P->>W: payment.updated (không có version)
  W->>D: Lưu event id, resourceId
  W-->>P: 204
  R->>D: Lấy resourceId cần đối soát
  R->>P: GET /payments/{resourceId}
  P-->>R: Trạng thái hiện tại có thẩm quyền
  R->>D: Cập nhật projection theo state policy
```

Chiến lược này phù hợp khi nguồn cung cấp **API đọc trạng thái đủ tin cậy**. Nếu GET trạng thái cũng có eventual consistency, cần hiểu cửa sổ quan sát, retry policy và không chốt thất bại chỉ vì thấy `404` tạm thời.

### 11.1. Không phải provider nào cũng cho replay lịch sử

Nếu provider không có sequence và không có endpoint liệt kê event đã phát, consumer có thể không chứng minh được tính **đầy đủ** chỉ bằng webhook. Muốn đồng bộ chính xác ledger cần đối soát theo transaction/reference/statement hoặc một kênh thay đổi có checkpoint.

Webhook hữu ích để cập nhật nhanh, nhưng không phải lúc nào cũng là nguồn sự thật cuối cùng của trạng thái nghiệp vụ.

## 12. Mẫu xử lý inbox + projection theo phiên bản

Một pseudocode cho event **snapshot**, có `eventVersion` tăng nghiêm ngặt theo resource:

```javascript
async function handlePersistedWebhook(inboxId) {
  const event = await inbox.getForProcessing(inboxId);

  await database.transaction(async (tx) => {
    await tx.lockInboxRow(event.identity);

    if (await tx.isInboxProcessed(event.identity)) {
      return;
    }

    const resource = await tx.lockPaymentProjection(
      event.providerAccount,
      event.resourceId
    );

    if (event.eventVersion == null) {
      throw needsReconciliation("VERSION_NOT_AVAILABLE");
    }

    if (resource && event.eventVersion <= resource.sourceVersion) {
      // Event cũ: giữ lịch sử nếu cần, không ghi lùi projection.
      await tx.markInboxProcessed(event.identity, {
        result: "STALE_PROJECTION_EVENT"
      });
      return;
    }

    if (!isAllowedTransition(resource?.status, event.data.status)) {
      await tx.markInboxPendingReview(event.identity, {
        reason: "ILLEGAL_STATE_TRANSITION"
      });
      return;
    }

    await tx.upsertPaymentProjection({
      providerAccount: event.providerAccount,
      paymentId: event.resourceId,
      sourceVersion: event.eventVersion,
      status: event.data.status
    });

    await tx.insertOutboxIfAbsent({
      businessKey: event.resourceId + ":" + event.eventVersion,
      type: "payment_state_changed"
    });

    await tx.markInboxProcessed(event.identity, {
      result: "APPLIED"
    });
  });
}
```

Đây là **mã giả**, không phải thư viện chạy sẵn. Các giả định rất quan trọng:

- Event đã qua xác minh chữ ký và thuộc provider account đáng tin.
- `eventVersion` là version của **snapshot** cùng resource, không phải version ngẫu nhiên của một delivery.
- Policy nghiệp vụ biết xử lý event đến muộn và những chuyển tiếp không hợp lệ.
- `lockPaymentProjection`/`upsert` và các cập nhật thực hiện trong transaction đủ cô lập, tránh race khi row chưa tồn tại.
- Outbox dùng **business key thật**; một event version không phải lúc nào cũng tương ứng chính xác với một email hoặc một bút toán tài chính.
- Nếu event là delta hoặc fact cần xử lý đầy đủ, **không sử dụng thuật toán bỏ version cũ** này; cần per-event ledger/gap recovery.

### 12.1. Đánh dấu `PROCESSED` phải phản ánh đúng mục tiêu

Một event bị coi là **cũ cho projection** có thể được đánh dấu processed cho luồng đồng bộ trạng thái, nhưng nếu nó mang fact chưa ghi vào ledger, xử lý cần tách thành:

- Ghi nhận fact nếu chưa tồn tại theo khóa nghiệp vụ.
- Xác nhận tác dụng nghiệp vụ nào chưa được áp.
- Chỉ sau đó quyết định có cập nhật projection hiện tại hay không.

Không dùng `PROCESSED` làm bằng chứng mọi consumer hoặc downstream đã hoàn tất nếu còn outbox chưa phát hoặc job vẫn đang chờ.

## 13. Outbox phía phát: giảm thất lạc thông báo

Khả năng khử trùng ở phía nhận chưa đủ nếu phía phát bỏ mất event giữa khi commit dữ liệu nghiệp vụ và phát webhook.

Một anti-pattern:

```text
UPDATE payments SET status='CAPTURED'
COMMIT
POST webhook tới subscriber
```

Nếu process crash sau commit mà trước POST, subscriber có thể không bao giờ nhận sự kiện. **Transactional outbox** giúp ghi sự kiện cần phát cùng transaction thay đổi nghiệp vụ:

```text
BEGIN TRANSACTION

  UPDATE payments SET status='CAPTURED'
  INSERT INTO webhook_outbox(event_id, aggregate_id, payload, state='PENDING')

COMMIT

Publisher worker:
  đọc PENDING
  gửi HTTP webhook
  nếu subscriber xác nhận theo contract -> ghi DELIVERED
  nếu timeout/5xx -> lịch retry có backoff
```

Mô hình này đảm bảo **event được ghi bền vững cùng nghiệp vụ trong DB**, nhưng publisher vẫn có thể gửi một event nhiều lần nếu HTTP acknowledgement bị mất. Đó là lý do consumer cần inbox/dedup và business idempotency.

Nếu provider đã tồn tại bên ngoài hệ thống của bạn, bạn không thể ép họ dùng outbox; bạn chỉ có thể hiểu delivery guarantee của họ và thiết kế consumer/đối soát tương ứng.

## 14. HTTP acknowledgement, retry và phản hồi lỗi webhook

Một số sender quy định mọi `2xx` là thành công, một số có quy tắc riêng. API nhận webhook phải **tuân theo contract nhà cung cấp**, không áp một bảng retry chung không kiểm chứng.

Một chính sách tiêu biểu:

| Tình huống tại receiver | Phản hồi có thể dùng | Điều kiện |
|---|---|---|
| Event hợp lệ, đã ghi inbox bền vững | `200 OK` hoặc `204 No Content` | Provider coi là acknowledgement thành công |
| Event được giao lại, đã có inbox | `200`/`204` | Đã xác minh và không tạo tác dụng lặp |
| Signature sai hoặc nguồn không hợp lệ | `401`/`403` theo chính sách | Không đưa payload vào luồng nghiệp vụ |
| Payload sai định dạng không thể parse | `400 Bad Request` | Cảnh báo và lưu metadata sự cố an toàn |
| DB/inbox không khả dụng, chưa ghi bền vững | `500`/`503` | Để provider retry nếu contract cho phép |
| Receiver tạm quá tải | `429` hoặc `503` theo contract | Backpressure, giới hạn tài nguyên |
| Loại event chưa hỗ trợ nhưng vẫn hợp lệ | Có thể ack rồi quarantine | Chọn policy rõ, tránh provider retry vô hạn sự kiện không hỗ trợ |

**Không nên trả `500` chỉ vì một event đã được xử lý trước đó.** Nếu sender thấy 5xx, họ có thể tiếp tục giao lại và tạo vòng lặp không cần thiết. Trái lại, không trả `204` trước khi đảm bảo event không bị mất khi tiến trình chết.

### 14.1. Xử lý nhanh để tránh tự tạo duplicate

Nếu receiver thực hiện thanh toán, xuất báo cáo hoặc gửi email ngay trong callback HTTP, thời gian xử lý dài dễ vượt timeout của provider. Provider gửi lại cùng event trong lúc request đầu vẫn còn chạy.

**Mô hình tiếp nhận nhanh:** validate → durable inbox → `204` → worker async. Nó giảm thời gian giữ kết nối và giảm duplicate do timeout, nhưng không loại bỏ duplicate hoàn toàn; cần dedup bất kể thời gian phản hồi nhanh đến đâu.

### 14.2. Retry và dead-letter queue

Với lỗi tạm thời khi xử lý nội bộ:

- Retry **cùng record inbox** với backoff và jitter.
- Ghi mã nguyên nhân, số lần thử và thời điểm thử tiếp theo.
- Không loop nóng gây CPU/DB overload.
- Khi vượt ngân sách tự động, chuyển sang **dead-letter/quarantine** nhưng giữ payload/bằng chứng có bảo vệ để có thể xem xét.
- Cho phép redrive có phân quyền và kiểm tra đã xử lý trước đó.
- Khi redrive, phải duy trì event identity/business key; **không phát side effect mới chỉ vì thao tác redrive dùng một job ID mới**.

Dead-letter là một **trạng thái cần xử lý**, không phải bằng chứng event vô hiệu hoặc tác dụng nghiệp vụ đã thất bại.

## 15. Xác thực webhook trước khi tin dữ liệu

Webhook endpoint thường nhận request từ internet. Người gửi có thể gửi JSON giống provider, hoặc phát lại payload cũ nếu biết URL.

Một phương án phổ biến là provider ký webhook bằng **HMAC** trên chuỗi byte gốc của request với secret chung. Receiver cần:

1. Đọc **raw body bytes** theo giới hạn dung lượng, trước khi parse/serialize lại.
2. Xác định provider/account từ endpoint hoặc metadata tin cậy.
3. Xây chữ ký theo **đúng thuật toán và định dạng mà provider công bố** (có thể bao gồm timestamp).
4. Tính HMAC bằng secret được quản lý an toàn, so sánh chữ ký bằng cách tránh lộ thông tin thời gian theo khả năng thư viện.
5. Kiểm tra timestamp/cửa sổ hợp lệ khi có trong giao thức, cùng chính sách chống replay.
6. Chỉ sau khi xác minh thành công mới tin các trường event và đưa vào inbox.
7. Áp rate limit/size limit/TLS và rotation secret theo quy trình.

Ví dụ signature trong header:

```http
POST /v1/webhooks/payment-provider HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795770000
X-Webhook-Signature: sha256=<example-hmac>

{"eventId":"evt_102","eventType":"payment.captured"}
```

Header và thuật toán ở đây **chỉ là minh họa**. Provider thực tế có thể dùng signature header, cấu trúc chuỗi ký và canonicalization khác. Không tự áp `HMAC(timestamp + rawBody)` nếu provider yêu cầu một cấu trúc khác.

### 15.1. Vì sao phải xác minh raw body?

Nếu receiver parse JSON rồi serialize lại để tính chữ ký, thứ tự key, khoảng trắng hoặc định dạng số có thể thay đổi byte, làm chữ ký sai dù payload ban đầu hợp lệ. Provider ký một chuỗi byte cụ thể; receiver phải xác minh **đúng dữ liệu đã ký**.

Sau khi xác minh, vẫn phải:

- Validate schema, trường bắt buộc và giới hạn.
- Kiểm tra provider account/merchant và resource mapping thuộc tenant cho phép.
- Đối chiếu amount/currency/reference với dữ liệu nghiệp vụ khi cần.
- Không tin một event `payment.captured` do webhook tự khai nếu chữ ký/quan hệ không hợp lệ.

**IP allowlist** có thể tăng thêm lớp bảo vệ nếu provider cung cấp dải ổn định, nhưng không thay thế chữ ký/xác thực mạnh khi dữ liệu nhạy cảm. Không ghi raw signature, webhook secret hoặc thông tin tài chính nhạy cảm vào log.

## 16. Ngăn replay cũ mà không làm mất retry hợp lệ

Một timestamp/signature window có thể chặn một HTTP request bị sao chép và gửi lại quá lâu sau đó. Tuy nhiên, provider hợp lệ cũng có thể gửi **event logic cũ** sau vài giờ với một **delivery mới** và signature/timestamp mới.

Cần tách:

| Khái niệm | Cơ chế |
|---|---|
| HTTP replay dùng lại chữ ký/timestamp cũ | Kiểm tra signature, timestamp window và nonce/delivery policy của provider |
| Provider retry event logic cũ bằng delivery hợp lệ mới | Tiếp nhận có xác thực, khử trùng theo event ID và bảo vệ business side effect |
| Event cũ nhưng chưa từng được xử lý | Dùng state machine/version/reconciliation, không loại chỉ vì `occurredAt` xa |
| Duplicate vượt TTL inbox | Cần business reference/unique constraint và retention policy đủ dài |

Một lỗi nguy hiểm là **lọc mọi event có `occurredAt` cũ hơn 10 phút** để “chống replay”. Điều đó có thể làm mất các event được provider giao lại hợp lệ sau sự cố. Chính sách timestamp chỉ nên được áp theo **giao thức ký request thực tế**, còn tính cũ/mới nghiệp vụ được quyết định riêng.

### 16.1. Vòng đời dữ liệu dedup

Nếu inbox giữ event ID 7 ngày nhưng provider có thể retry sau 30 ngày, một delivery quá hạn có thể bị coi là mới. Cần:

- So khớp retention với bảo đảm delivery/replay thật của provider.
- Duy trì business uniqueness lâu hơn khi tác dụng nhạy cảm như ledger/credit/fulfillment.
- Có chính sách dọn record đã hoàn tất và record lỗi chưa xử lý khác nhau.
- Không xóa bằng chứng của operation chưa rõ chỉ vì TTL hết.
- Cân nhắc quyền riêng tư, mã hóa và thời hạn lưu tối thiểu cần thiết.

## 17. Late event có thể đến sau trạng thái cuối: giữ lịch sử, không ghi lùi

Giả sử payment hiện `REFUNDED` nhưng nhận webhook `CAPTURED` đến muộn. Có ba câu hỏi độc lập:

1. **Event thật không?** Xác minh chữ ký và tham chiếu.
2. **Fact đã được ghi chưa?** Nếu chưa, có thể cần bổ sung lịch sử capture hoặc ledger record theo business key.
3. **Projection hiện tại có cần chuyển về CAPTURED không?** Thường **không**, nếu provider xác nhận refund đã hoàn tất và captured là sự kiện cũ.

Với nghiệp vụ phức tạp, một state machine duy nhất có thể không biểu diễn đủ lịch sử:

```text
payment.captureStatus = CAPTURED
payment.refundStatus = REFUNDED
payment.currentBalanceMinor = 0
payment.history = [authorized, captured, refunded]
```

Tách các fact và trạng thái giúp tránh những cập nhật tưởng mâu thuẫn nhưng thật ra mô tả **hai phần khác nhau của giao dịch**. Không gộp partial refunds, chargebacks, voids và settlement vào một cờ boolean.

### 17.1. Sự kiện đến muộn từ một workflow đã hủy

Ví dụ job tạo báo cáo đã được người dùng hủy, nhưng worker cũ gửi `report.completed` sau đó. Consumer phải xét:

- Hủy là yêu cầu “dừng nếu chưa bắt đầu” hay bảo đảm cứng “không bao giờ công bố kết quả”?
- Worker có được quyền ghi kết quả sau mốc hủy không?
- Kết quả có cần giữ nội bộ nhưng không thông báo cho người dùng?
- Có cần bù trừ/cleanup file đã sinh không?

Không có quy tắc chung “hễ completed thì thắng cancelled” hoặc ngược lại. Cần **state transition contract** xác định điều kiện chuyển trạng thái và race giữa cancel/complete, có version hoặc fencing khi cần.

## 18. Ví dụ end-to-end: webhook hoàn tiền đến trước capture

Xét payment `pay_810`, provider phát:

```json
[
  {
    "eventId": "evt_102",
    "resourceId": "pay_810",
    "eventType": "payment.captured",
    "eventVersion": 2,
    "data": {"amountMinor": 450000, "currency": "VND"}
  },
  {
    "eventId": "evt_103",
    "resourceId": "pay_810",
    "eventType": "payment.refunded",
    "eventVersion": 3,
    "data": {"amountMinor": 450000, "currency": "VND"}
  }
]
```

Thực tế receiver nhận:

```text
T0: E103 version 3 đến trước
T1: E103 được xác minh và ghi inbox
T2: Worker thấy thiếu capture context cần cho refund
T3: Reconciliation query provider theo payment reference
T4: Provider trả current=refunded; capture/refund transaction IDs
T5: Consumer ghi fact capture/refund theo unique business IDs
T6: Consumer chốt projection REFUNDED, sourceVersion=3
T7: E102 version 2 đến muộn và được lưu inbox
T8: Worker xác minh E102 thuộc fact đã có, không hạ REFUNDED thành CAPTURED
T9: E102 bị giao lại; inbox nhận trùng và ack không có tác dụng phụ mới
```

Đây là **một chiến lược** khi provider có API tra cứu trạng thái và các transaction ID đủ tin cậy. Nếu provider không có lookup, receiver có thể giữ E103 ở `PENDING_DEPENDENCY` cho đến khi E102 đến, hoặc chuyển sang đối soát thủ công sau deadline. Không nên tự tạo capture record giả chỉ vì thấy refunded mà không có bảo đảm từ nguồn.

### 18.1. Kết quả cần kiểm chứng

| Bất biến | Kỳ vọng |
|---|---|
| Trạng thái cuối của payment | `REFUNDED` |
| Capture fact | Ghi chính xác một lần theo capture reference |
| Refund fact | Ghi chính xác một lần theo refund reference |
| Event E102/E103 | Mỗi event ID có một record dedup theo scope |
| Email/thông báo | Không gửi trùng hoặc gửi thông điệp mâu thuẫn ngoài chính sách |
| Outbox | Mỗi business event cần phát có định danh idempotency |
| Webhook retry | Nhận lại không đổi trạng thái đúng |
| Audit | Có thể giải thích vì sao E102 đến sau E103 |

**Quan trọng:** Nếu consumer chỉ so sánh version và bỏ qua toàn bộ E102 vì `2 < 3`, payment projection có thể vẫn đúng nhưng **fact capture bị thiếu**. Đây là lý do cần phân biệt mô hình projection với ledger/fact.

## 19. Webhook và polling/status endpoint bổ sung cho nhau

Webhook giúp giảm độ trễ thông báo, nhưng hệ thống vẫn nên có đường **đối soát bằng truy vấn** khi cần.

Ví dụ một job export:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: "export-request-810"
Content-Type: application/json

{"reportType":"sales","month":"2026-11"}
```

Server trả:

```http
HTTP/1.1 202 Accepted
Location: /v1/exports/jobs/job_810
Content-Type: application/json

{
  "jobId": "job_810",
  "status": "queued"
}
```

Khi hoàn tất, service có thể phát `export.completed` tới endpoint webhook của subscriber. Nếu webhook bị trễ, client vẫn gọi `GET /v1/exports/jobs/job_810` để biết trạng thái. Nếu nhận `export.completed` hai lần, client không tạo hai mục download hay gửi hai email dựa trên event ID trùng.

Một thiết kế vững thường gồm:

- **Status endpoint** để lấy trạng thái hiện tại có thẩm quyền.
- **Webhook** để cập nhật nhanh mà không polling liên tục.
- **Inbox/dedup** để chịu được giao lại.
- **Reconciliation job** để phát hiện sự kiện bị mất hoặc trạng thái chậm.
- **Lifecycle/retention contract** cho job, event và link download.

Không nên coi việc “đã được webhook báo completed” là lý do bỏ kiểm tra quyền khi người dùng tải báo cáo. Download URL/authorization vẫn phải được bảo vệ.

## 20. Bảo mật và quyền riêng tư của webhook

Webhook có thể chứa order ID, payment ID, email, tên khách hàng hoặc thông tin nghiệp vụ nhạy cảm. Tùy mục đích tích hợp:

- Chỉ đưa **tập dữ liệu tối thiểu** cần để subscriber biết có thay đổi; cho phép GET chi tiết qua API có phân quyền khi phù hợp.
- Mã hóa qua HTTPS/TLS được xác minh, không hạ cấp giao thức khi retry hoặc redirect.
- Xác minh chữ ký trước khi tin payload; bảo vệ webhook secret trong secret manager, có rotation.
- Map webhook vào account/tenant đáng tin, không chỉ dựa vào `tenantId` trong JSON.
- Không dùng event ID làm bearer token truy cập resource.
- Giới hạn payload, request rate, queue depth, memory và lưu trữ để chống lạm dụng.
- Log `eventId`/resource ID/correlation ID sau khi xem xét chính sách riêng tư; không ghi raw body/chữ ký/token không cần thiết.
- Ngăn callback request giả tạo ra hành động chuyển tiền, cấp quyền hoặc hủy tài nguyên.
- Nếu provider có nhiều endpoint/secret, không vô tình kiểm tra signature bằng secret của tenant khác.

Với receiver có nhiều merchant account, cần đặc biệt cẩn thận **xác định secret trước khi tin dữ liệu**: không dùng tenant ID chưa xác thực trong body làm bằng chứng định tuyến quyền. Có thể dựa vào endpoint/credential mapping và xác thực chữ ký theo cấu hình được kiểm soát, rồi kiểm tra các trường bên trong khớp tài khoản đã xác minh.

## 21. Khả năng tương thích của hợp đồng event

Sự kiện webhook là một **API contract**. Khi provider thêm field hoặc loại event mới, consumer không nên tự động hiểu chúng như hành động có quyền thực thi.

Các quy tắc tốt:

| Thay đổi | Điều cần kiểm tra |
|---|---|
| Thêm field tùy chọn | Consumer có bỏ qua field không cần mà vẫn validate trường bắt buộc? |
| Đổi kiểu hoặc ngữ nghĩa field | Có phá parser, fingerprint hoặc business logic? |
| Thêm event type | Có policy ignore/quarantine an toàn? |
| Đổi ý nghĩa version | Bộ xử lý order có còn đúng? |
| Bổ sung nhiều refund cho một payment | Business unique key có đang gộp nhầm những refund khác nhau? |
| Đổi signature header/algorithm | Receiver có hỗ trợ rotation và thử nghiệm tương thích? |
| Đổi retry window | Retention inbox và đối soát có còn phù hợp? |
| Đổi callback timeout | Handler có kịp commit durable inbox và ack? |
| Đổi field `occurredAt` | Cách tính lag và xử lý late event có còn đúng? |

Nên có `eventType`, `schemaVersion` hoặc cơ chế công bố phiên bản tương đương nếu tích hợp yêu cầu; version **của schema** khác với version **của trạng thái resource**. Không dùng `schemaVersion=2` để kết luận payment đã ở event sequence 2.

### 21.1. Unknown event type nên xử lý thế nào?

Tùy contract provider:

- Nếu event thuộc danh mục chưa cần xử lý, có thể **lưu metadata rồi ack** mà không áp nghiệp vụ.
- Nếu event liên quan tài chính nhưng consumer không hiểu, có thể đưa vào **quarantine/dead-letter**, báo cảnh báo và đối soát.
- Nếu event sai schema hoặc chữ ký, từ chối theo chính sách và không cập nhật business state.

Không retry vô hạn một event hợp lệ nhưng **consumer chưa có code xử lý**, vì nó chỉ làm tăng tải mà không tạo ra tính đúng đắn. Cũng không im lặng bỏ các event có thể ảnh hưởng ledger.

## 22. Quan sát và xử lý sự cố

Một luồng webhook có thể “trông khỏe” vì đa số HTTP handler trả `204`, trong khi hàng trăm event đang mắc trong queue. Cần đo **cả tiếp nhận và hoàn tất nghiệp vụ**.

| Chỉ số | Mục tiêu |
|---|---|
| Số request webhook nhận theo provider/event type | Nắm khối lượng vào |
| Tỷ lệ xác minh chữ ký thất bại | Phát hiện cấu hình sai hoặc tấn công |
| Tỷ lệ event trùng theo `eventId` | Đo delivery retry và idempotency |
| Số inbox `RECEIVED/PROCESSING/PENDING_DEPENDENCY` | Phát hiện backlog |
| Tuổi event cũ nhất chưa xử lý | Đo nguy cơ chậm nghiệp vụ |
| Delivery lag và processing lag | Phân biệt chậm gửi với chậm xử lý |
| Tỷ lệ event out-of-order và gap | Phát hiện thiếu/thứ tự sai |
| Số cập nhật bị từ chối vì stale version | Kiểm chứng cơ chế chống ghi lùi |
| Số event vào dead-letter/quarantine | Phát hiện lỗi schema/logic |
| Số lần reconcile và thời gian giải quyết | Đánh giá khả năng hồi phục |
| Số side effect trùng trong DB/downstream | Phát hiện thất bại nghiệp vụ thật |
| Event signature/schema version mismatch | Cảnh báo thay đổi hợp đồng |

**Không dùng một số đếm duplicate cao làm bằng chứng hệ thống sai**: provider retry là bình thường. Quan trọng là consumer **không tạo tác dụng trùng** và có thể xử lý event bị giao lại, sai thứ tự hoặc quá hạn.

### 22.1. Quy trình ứng phó một event muộn bất thường

Khi một payment đã refunded nhưng có callback captured tới sau nhiều giờ:

1. Xác minh authenticity, scope và reference.
2. Kiểm tra event đã thấy trước chưa; đối chiếu fact với ledger.
3. Đọc trạng thái hiện tại từ nguồn có thẩm quyền nếu cần.
4. Xác định event là thông báo cũ, sự kiện mới thực sự hay dấu hiệu mâu thuẫn.
5. Không hạ projection thành captured chỉ dựa callback đến sau.
6. Nếu có bằng chứng mâu thuẫn, chuyển manual review với audit.
7. Kiểm tra retention/retry window và event gap trước khi kết luận lỗi provider.

## 23. Bộ kiểm thử tối thiểu cho trùng, sai thứ tự và đến muộn

Bộ kiểm thử nên sử dụng fixture có **event ID**, **business ID**, **version** và trạng thái DB quan sát được; test cần kiểm tra side effect thật, không chỉ mã HTTP.

| Ca kiểm thử | Cách tạo tình huống | Kỳ vọng |
|---|---|---|
| Delivery trùng tuần tự | Gửi E102 hai lần cùng event ID | Một tác dụng; lần sau ack an toàn |
| Delivery trùng đồng thời | Hai request E102 tới hai instance | Unique inbox/claim ngăn xử lý trùng |
| Mất HTTP ack | Commit inbox rồi cắt response | Retry E102 không tạo record/side effect mới |
| Crash trước commit inbox | Dừng handler ngay trước commit | Provider retry, event được tiếp nhận sau |
| Crash sau commit inbox | Dừng trước `204` | Event còn bền vững và xử lý được |
| Crash worker trước business commit | Rollback transaction | Retry cùng inbox row không tạo trạng thái nửa vời |
| Crash worker sau business commit | Không ack job/queue | Đọc `PROCESSED`, không áp tác dụng hai lần |
| Hai worker claim một row | Cùng đọc event pending | Chỉ một owner xử lý hoặc business update có CAS |
| Captured trước authorized | Nhận version 2 rồi 1 | Không hạ trạng thái từ captured về authorized |
| Refunded trước captured | Nhận version 3 rồi 2 | Projection đúng, facts/ledger đủ |
| Gửi lại captured sau refunded | E102 xuất hiện lại | Không đổi refunded thành captured |
| Sequence gap | Nhận version 8 khi đang ở 5 | Detect gap khi hợp đồng cho phép; reconcile/buffer |
| Snapshot đến muộn | Event version cũ tới sau version mới | Không ghi lùi projection |
| Delta đến muộn | Một lần trừ tồn kho đến sau | Không bỏ mất delta bắt buộc |
| Không có version | Provider chỉ gửi `payment.updated` | Query authoritative state hoặc xử lý theo policy |
| Webhook giả | Signature sai | Từ chối, không đưa vào inbox nghiệp vụ |
| Signature đúng nhưng sai account | Reference/merchant không khớp | Không cập nhật tenant khác |
| Timestamp HTTP replay cũ | Gửi lại request signature/timestamp đã quá hạn | Từ chối theo giao thức ký |
| Event logic cũ giao lại hợp lệ | Delivery mới ký hợp lệ, occurredAt cũ | Dedup và xử lý theo trạng thái, không bỏ chỉ vì cũ |
| Event ID trùng nhưng payload mâu thuẫn | Cùng key với dữ liệu cốt lõi khác | Quarantine/alert, không âm thầm áp mới |
| Event type chưa hỗ trợ | Sender thêm loại event | Theo ignore/quarantine policy, không chạy lệnh tùy ý |
| Webhook tới trước khi DB tạo resource | Event reference chưa tìm thấy cục bộ | Pending/reconcile; không tự phát business record sai |
| Webhook sai thứ tự do partition | Hai queue/worker có lag khác nhau | Policy version/CAS vẫn đúng |
| Outbox gửi lại sau mất ack | Subscriber đã commit, sender retry | Không tạo email/ledger trùng |
| Side effect ngoài DB | Worker đã gửi email rồi crash | Message ID/idempotency downstream bảo vệ |
| Retention inbox đã hết | Retry một event cũ | Business reference/ledger vẫn chống trùng khi cần |
| Event muộn sau cancel job | Worker complete sau khi user cancel | Theo state transition, không công bố kết quả trái policy |
| Poll và webhook chạy đua | Poll thấy pending, webhook ghi completed | Poll không ghi lùi completed |
| Provider 429/503 khi đối soát | Lookup bị quá tải | Backoff/jitter và retry budget |
| Batch redrive | Admin redrive 100 event trong DLQ | Không nhân side effect; audit người thực hiện |
| Privacy | Caller khác tenant thử xem trạng thái event | Không lộ resource hoặc dữ liệu nhạy cảm |

### 23.1. Không chỉ assert một response 2xx

Sau bài test, xác minh các bất biến:

- Số payment captured/refund thực sự tại nguồn và ledger nội bộ.
- Không có hai bản ghi cùng business reference trong hệ thống yêu cầu uniqueness.
- State projection cuối phù hợp nguồn sự thật.
- Inbox lưu được đủ bằng chứng event trùng, event cũ, event đang chờ.
- Event đòi xử lý lại có đường retry/reconcile/manual review.
- Outbox/notification không phát các tác dụng lặp trái nghiệp vụ.
- Metrics và audit có thể giải thích vì sao event bị bỏ qua hoặc đưa vào review.

Một consumer có thể luôn trả `204` nhưng **vẫn hỏng dữ liệu**. Do đó cần kiểm tra trạng thái cuối và hệ thống phụ thuộc, không dừng ở HTTP response.

## 24. Các anti-pattern phổ biến

**“Webhook đã gửi tới một lần thì sẽ không tới nữa.”** Timeout hoặc mất acknowledgement khiến provider giao lại là bình thường.

**“Nhận event nào thì cập nhật status event đó.”** Sự kiện đến muộn có thể ghi lùi projection.

**“Chỉ cần nhớ event ID trong một biến `Set`.”** Nhiều instance và restart không chia sẻ bộ nhớ; cần trạng thái bền vững.

**“Đã ghi event ID nghĩa là mọi side effect đã thành công.”** Inbox tiếp nhận và business completion là hai trạng thái khác nhau.

**“Chỉ cần dùng receivedAt để sắp thứ tự.”** Thứ tự nhận phản ánh mạng/worker, không phải thứ tự nghiệp vụ.

**“Version cao nhất luôn thắng.”** Chỉ phù hợp với snapshot có bảo đảm; delta/fact có thể phải áp đủ.

**“Mọi event đến muộn đều phải bị bỏ.”** Sự kiện cũ có thể chứa một fact ledger chưa ghi hoặc cần đối soát.

**“Webhook đến từ IP provider là đủ tin.”** Cần signature/account mapping/validation theo contract.

**“Trả 2xx sớm nhất có thể kể cả chưa lưu.”** Có thể làm mất event vĩnh viễn sau crash.

**“Trả 500 cho duplicate để yêu cầu sender dừng.”** Thường khiến sender retry nhiều hơn.

**“Gửi email trực tiếp trong DB transaction để đạt exactly-once.”** HTTP call bên ngoài không rollback cùng DB; dùng outbox và ID nghiệp vụ.

**“Inbox giữ 1 ngày là đủ cho mọi provider.”** Phải xét retry window, sự kiện đến muộn và business retention.

**“Unknown event type có thể bỏ qua không cần theo dõi.”** Có thể bỏ lỡ sự kiện tài chính quan trọng khi contract tiến hóa.

**“Đã có webhook nên không cần GET status.”** Hệ thống vẫn cần đối soát khi callback thất lạc, chậm hoặc mâu thuẫn.

## 25. Bài tập thực hành

Một dịch vụ nhận webhook của công việc xuất báo cáo. Provider phát:

```json
[
  {
    "eventId": "evt_201",
    "resourceId": "job_81",
    "eventType": "export.started",
    "eventVersion": 1
  },
  {
    "eventId": "evt_202",
    "resourceId": "job_81",
    "eventType": "export.completed",
    "eventVersion": 2
  }
]
```

Thứ tự nhận:

```text
T0: Nhận evt_202 (completed), commit và ack
T1: Nhận evt_201 (started) đến muộn
T2: Provider giao lại evt_202 do mất HTTP ack
T3: Client GET trạng thái job_81
```

**Câu hỏi:**

1. Tại T0 consumer có nên chờ `started` mới xử lý `completed`?
2. Tại T1 có nên chuyển job trở về `running`?
3. Tại T2 phản hồi webhook nên thế nào?
4. Tại T3 client nên nhận trạng thái gì?
5. Nếu sự kiện completed chứa download URL hết hạn, API có nên trả link cũ chỉ vì đó là event mới nhất không?

**Hướng trả lời:**

1. Phụ thuộc contract. Với event snapshot chứa trạng thái hoàn tất và version 2 đáng tin, có thể cập nhật completed; với delta bắt buộc áp theo thứ tự, cần xử lý thiếu version 1 hoặc reconcile.
2. Không nếu version 1 cũ và state machine không cho completed → running.
3. Sau khi xác minh signature và thấy same event identity đã durable, ack `2xx` mà không phát lại tác dụng phụ.
4. GET trả trạng thái hiện tại có thẩm quyền, thường là `completed`, không phải `started` vì callback cũ.
5. Không tự trả một URL hết hạn; theo hợp đồng có thể tạo link tải mới đã phân quyền hoặc yêu cầu client lấy qua status/download endpoint an toàn.

Bài tập cho thấy **thứ tự phát event, thứ tự nhận và trạng thái cuối** không phải lúc nào cũng trùng nhau.

## 26. Checklist thiết kế consumer webhook

- [ ] Đã nắm rõ delivery guarantee, timeout, retry policy và event retention của provider.
- [ ] Phân biệt event ID, delivery ID, resource ID, business reference và request ID.
- [ ] Khóa dedup có scope provider/account/tenant đáng tin, dùng unique constraint bền vững.
- [ ] Tiếp nhận có xác minh chữ ký, raw body, TLS, kích thước và schema trước khi tin payload.
- [ ] Chỉ ack `2xx` sau khi xử lý hoặc lưu durable inbox theo contract.
- [ ] Duplicate không tạo record nghiệp vụ hoặc side effect trùng; HTTP ack không gây retry vô hạn.
- [ ] Worker có claim/CAS/transaction; crash trước/sau commit đều phục hồi được.
- [ ] Business unique key ngăn trùng tác dụng ngay cả khi hai event ID khác nhau.
- [ ] Phân biệt snapshot event, delta event và fact event trước khi chọn quy tắc bỏ version cũ.
- [ ] Ordering được xác định theo aggregate/partition và đúng bảo đảm provider.
- [ ] Không dựa vào receivedAt/occurredAt đơn thuần để kết luận thứ tự tuyệt đối.
- [ ] Có cơ chế gap detection/buffer/replay/reconcile nếu contract hỗ trợ hoặc nghiệp vụ yêu cầu.
- [ ] State machine ngăn chuyển trạng thái lùi và xử lý late events theo domain.
- [ ] Fact ledger và projection hiện tại được bảo vệ riêng; không bỏ fact chỉ vì event đến muộn.
- [ ] Outbox bảo vệ việc phát sự kiện cùng business transaction; downstream idempotency bảo vệ tác dụng ngoài DB.
- [ ] Có đường xử lý unknown event type, payload mâu thuẫn và schema version mới.
- [ ] Retry nội bộ có backoff/jitter/attempt budget, dead-letter và redrive an toàn.
- [ ] Retention dedup phù hợp retry window; unresolved records và business ledger không bị xóa thiếu căn cứ.
- [ ] Có status GET/reconciliation để phục hồi khi webhook thất lạc hoặc không đủ bằng chứng.
- [ ] Cache, log, metrics, audit, webhook payload và download link tuân thủ quyền riêng tư.
- [ ] Có kiểm thử duplicate đồng thời, reorder, late callback, crash, webhook giả và polling race.
- [ ] Tài liệu API mô tả hợp đồng sự kiện, ordering, idempotency, acknowledgement và thời điểm chốt kết quả.

**Kết luận:** Webhook và sự kiện bất đồng bộ là cơ chế **thông báo thay đổi**, không mặc nhiên là luồng thông điệp exactly-once và đúng thứ tự. Một consumer đáng tin cần **định danh sự kiện, lưu bền vững, khử trùng nguyên tử, bảo vệ tác dụng nghiệp vụ, so sánh phiên bản đúng ngữ nghĩa, kiểm soát chuyển trạng thái và đối soát với nguồn sự thật**. Khi những lớp này phối hợp, việc callback bị gửi lại, đổi thứ tự hoặc đến muộn sẽ không làm hệ thống nhân đôi tác dụng hoặc ghi lùi dữ liệu.

### Tài liệu tham khảo

- **RFC 9110 — HTTP Semantics**: ngữ nghĩa response, `2xx`, `4xx`, `5xx` và an toàn phương thức HTTP. https://www.rfc-editor.org/rfc/rfc9110
- **RFC 9457 — Problem Details for HTTP APIs**: phản hồi lỗi có cấu trúc nếu webhook/API trạng thái dùng Problem Details. https://www.rfc-editor.org/rfc/rfc9457
- **RFC 2104 — HMAC: Keyed-Hashing for Message Authentication**: nền tảng xác thực thông điệp HMAC. https://www.rfc-editor.org/rfc/rfc2104
- **OWASP REST Security Cheat Sheet**: các nguyên tắc bảo vệ REST API được áp dụng cùng với chính sách xác minh webhook chuyên biệt của provider. https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html
- **OWASP API Security Top 10 (2023)**: giới hạn tài nguyên, authorization và an toàn tích hợp. https://owasp.org/API-Security/editions/2023/en/0x00-header/
- **PostgreSQL — INSERT / ON CONFLICT**: uniqueness và xử lý conflict khi lưu inbox/outbox. https://www.postgresql.org/docs/current/sql-insert.html
- **CloudEvents Specification**: cách mô tả metadata sự kiện có cấu trúc, tách ID/type/source/time và data. https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md
