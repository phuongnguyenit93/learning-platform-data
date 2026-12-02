# Cơ chế phát lại, truy vấn đối soát và phục hồi khi bỏ lỡ thông báo

Webhook giúp hệ thống nhận biết khi đơn hàng được thanh toán, tác vụ hoàn tất hoặc dữ liệu của đối tác thay đổi. Nhưng HTTP không tự bảo đảm callback sẽ đến **đúng một lần, đúng thứ tự và đúng thời điểm**. Đích nhận có thể bảo trì, DNS lỗi, gateway trả `503`, kết nối đứt sau khi receiver đã commit, hoặc quá trình phát event crash ngay khi giao dịch đã thành công.

Nếu hệ thống nhận chỉ dựa vào webhook, **một thông báo bị bỏ lỡ có thể để lại dữ liệu sai lệch lâu dài**: ERP vẫn ghi đơn chưa thanh toán, giao diện không biết báo cáo đã tạo, hoặc một event cũ khiến đơn quay lại trạng thái trước đó. Chỉ tăng số lần retry chưa đủ để phục hồi khi event đã bị mất, hết hạn lưu hoặc side effect đã được áp dụng một phần.

Bài học **“Cơ chế phát lại, truy vấn đối soát và phục hồi khi bỏ lỡ thông báo”** thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của module `INTEGRATION_API_FUNDAMENTALS`. Nội dung đặt cơ chế phục hồi vào **hợp đồng giao tiếp giữa các hệ thống**: API tài nguyên, HTTP request–response và mã lỗi, version dữ liệu, bảo mật, khả năng tương thích, độ tin cậy và hiệu năng phải được thiết kế nhất quán.

Nguyên tắc cốt lõi:

> **Webhook là tín hiệu có thay đổi. Replay gửi lại tín hiệu đã lưu. Reconciliation hỏi nguồn dữ liệu có thẩm quyền để kiểm tra và sửa sai lệch thực tế.** Ba khả năng này bổ trợ nhau, không thay thế hoàn toàn cho nhau.

Ví dụ xuyên suốt: `Orders Service` phát `order.paid` và `order.cancelled` tới `Partner ERP`. Mỗi đối tác sử dụng subscription và phạm vi tenant riêng. URI, thời hạn và status bên dưới là **ví dụ thiết kế**, không phải chuẩn bắt buộc của mọi hệ thống.

Sau bài học, bạn có thể:

1. Phân biệt sự kiện nghiệp vụ, notification, delivery attempt, replay và truy vấn đối soát.
2. Thiết kế webhook có at-least-once delivery và khả năng chống xử lý trùng.
3. Xác định event ID, subscription, resource version, sequence, cursor và checkpoint.
4. Phục hồi bằng event replay, change feed, snapshot và API trạng thái nguồn.
5. Thiết kế retry, dead-letter, an toàn chữ ký và hạn lưu trữ event.
6. Phát hiện event mất thứ tự, lỗ hổng dữ liệu hoặc cập nhật muộn sau resync.
7. Kiểm thử cả mất thông báo trước khi phát, sau khi gửi và sau khi nhận thành công.

## 1. Webhook giải quyết bài toán nào và không giải quyết bài toán nào?

Webhook là một HTTP request do **provider** gửi đến callback của **consumer** khi có sự kiện. Ví dụ:

~~~http
POST /integrations/orders/webhook HTTP/1.1
Host: partner.example
Content-Type: application/json
X-Webhook-Timestamp: 2026-11-27T09:00:00Z
X-Webhook-Signature: <signature>

{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "tenantId": "org_a",
  "resource": {"type": "order", "id": "ord_517"},
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

Webhook có thể giảm nhu cầu polling liên tục, nhưng việc gửi HTTP không tự cung cấp:

- Exactly-once delivery end-to-end.
- Thứ tự tuyệt đối giữa các event và khu vực mạng.
- Đảm bảo receiver đã commit nghiệp vụ khi nhận `2xx`.
- Lưu toàn bộ event vĩnh viễn.
- Tự phát hiện dữ liệu đã lệch khi một thông báo thiếu.
- Quyền đọc event lịch sử của tenant khác.
- Cơ chế replay/reconcile chuẩn cho mọi provider.

**Guarantee phải được định nghĩa trong hợp đồng**, kèm phạm vi và giới hạn đo được.

## 2. Phân biệt event, notification, delivery attempt và kết quả

| Thành phần | Ý nghĩa | Định danh thường cần |
| --- | --- | --- |
| **Domain event** | Biến cố nghiệp vụ thực sự xảy ra | `eventId` |
| **Notification envelope** | Bản biểu diễn gửi cho bên ngoài | Schema version, subject, resource |
| **Delivery attempt** | Một lần HTTP POST tới một endpoint | `deliveryId`/attempt number |
| **Redelivery/replay** | Một lần gửi lại event đã tồn tại | Event ID gốc, attempt mới |
| **Reconciliation** | Đối chiếu dữ liệu local với nguồn có thẩm quyền | Resource ID, version, checkpoint |
| **Business effect** | Thay đổi cuối thực hiện tại receiver | ID giao dịch/tài nguyên riêng |

Ví dụ:

~~~text
eventId = evt_00121
  attempt #1: deliveryId=del_071 → network timeout
  attempt #2: deliveryId=del_072 → HTTP 503
  attempt #3: deliveryId=del_073 → HTTP 204
~~~

**Ba HTTP requests trên có thể chỉ đại diện cho một event nghiệp vụ.** Consumer không được lấy `deliveryId` làm khóa chống trùng vì nó có thể thay đổi qua mỗi lần gửi. Identity event gốc hoặc khóa nghiệp vụ ổn định phải nằm trong hợp đồng.

Nếu provider phát lại dưới dạng notification với ID mới, cần cung cấp correlation tới event gốc hoặc version giao dịch để xử lý lặp an toàn.

## 3. Kiến trúc phục hồi có ba con đường

~~~mermaid
flowchart LR
    O["Orders DB"] --> X["Outbox"]
    X --> E["Durable Event Store"]
    E --> W["Webhook Dispatcher"]
    W --> I["Partner Inbox"]
    I --> P["Partner ERP"]
    E --> R["Replay API"]
    R --> W
    O --> Q["Authoritative State API"]
    Q --> C["Reconciliation Worker"]
    C --> P
~~~

Các đường đi:

1. **Normal delivery:** event được ghi bền vững và gửi thông báo lần đầu.
2. **Redelivery/replay:** gửi lại event đã có khi receiver lỗi hoặc yêu cầu phục hồi.
3. **State reconciliation:** truy vấn nguồn trạng thái/change feed để phát hiện và sửa chênh lệch.

Replay chỉ áp dụng được với event **thực sự đã được ghi và còn trong retention window**. Truy vấn đối soát cần có khả năng phục hồi cả khi event không còn hoặc một phần dữ liệu đã lệch qua nhiều bước.

### Không nhầm ba loại thành công

- **Sự kiện đã phát:** provider có một event sẵn để giao.
- **Thông báo đã được ack:** receiver xác nhận HTTP theo nghĩa đã công bố.
- **Nghiệp vụ đã hội tụ:** dữ liệu/side effect receiver thực sự khớp với nguồn.

Ba trạng thái có thể khác nhau và cần quan sát độc lập.

## 4. HTTP acknowledgment không nhất thiết là business commit

Receiver nhận:

~~~http
POST /webhooks/orders HTTP/1.1
Content-Type: application/json

{"eventId":"evt_00121","eventType":"order.paid"}
~~~

Trả:

~~~http
HTTP/1.1 204 No Content
~~~

`204` không tự chứng minh ERP đã đổi trạng thái đơn. Một mô hình hiệu quả:

~~~text
Verify signature + scope
→ Validate envelope
→ INSERT vào durable inbox theo event identity
→ COMMIT
→ Trả 2xx
→ Background worker áp nghiệp vụ idempotently
~~~

Trong mô hình này, **2xx xác nhận tiếp nhận bền vững**, không phải hoàn tất mọi business side effect. Sender và receiver cần thống nhất định nghĩa.

### Vì sao phải commit inbox trước khi ack?

Nếu receiver trả `204` rồi mới ghi queue/inbox, process có thể crash trong khoảng giữa. Provider nhận 2xx và không retry, nhưng event chưa được lưu: **mất sự kiện thực sự**.

Nếu đã commit inbox nhưng `204` bị mất trên mạng, provider có thể gửi lại. Khi đó cơ chế chống trùng nhận ra `eventId` cũ, trả thành công mà không nhân đôi xử lý.

## 5. Bản đồ các cửa sổ lỗi

~~~mermaid
sequenceDiagram
    participant B as Orders Backend
    participant D as Orders DB
    participant E as Event Publisher
    participant S as Webhook Sender
    participant R as Receiver
    B->>D: COMMIT order paid
    Note over B,E: Có thể crash trước publish
    B->>E: Publish event
    E->>S: Schedule delivery
    S->>R: HTTP POST
    R->>R: Commit inbox
    Note over S,R: Có thể mất response 2xx
    R-->>S: HTTP 204
~~~

| Cửa sổ lỗi | Hậu quả có thể | Thiết kế khắc phục |
| --- | --- | --- |
| Sau DB commit, trước publish | Nghiệp vụ đổi nhưng không có event | Transactional outbox/CDC |
| Sau publish, trước HTTP POST | Chưa có delivery | Durable queue và retry |
| Trong lúc gửi HTTP | Không biết receiver nhận chưa | Retry với event ID ổn định |
| Receiver commit, response mất | Provider gửi lặp | Inbox idempotency |
| Receiver ack, worker xử lý lỗi | Bên gửi tưởng đã giao, ERP chưa đổi | Local retry/DLQ/reconcile |
| Event bị xóa sau retention | Không replay được event cũ | Snapshot/change feed đối soát |

Đừng chỉ kiểm tra webhook response status. Cần kiểm tra **đường đi trước và sau HTTP**.

## 6. Transactional outbox tránh mất event sau commit

Mẫu dễ hỏng:

~~~python
# Mã giả: thiếu tính nguyên tử giữa DB và publish.
update_order_status(order_id, "paid")
message_broker.publish("order.paid", order_id)
~~~

Process crash sau dòng đầu sẽ khiến order đã paid nhưng không có thông báo. Một mô hình outbox:

~~~sql
BEGIN;

UPDATE orders
SET status = 'paid',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND status = 'pending';

-- Chỉ ghi event nếu UPDATE thật sự thực hiện state transition.
INSERT INTO outbox_events (
    event_id, tenant_id, aggregate_id,
    aggregate_version, event_type, payload, created_at
)
VALUES (
    :event_id, :tenant_id, :order_id,
    :new_version, 'order.paid', :payload, :now
);

COMMIT;
~~~

**Code production phải kiểm tra affected rows** của UPDATE và chỉ insert event khi transition thực sự hợp lệ. Outbox ghi cùng transaction; publisher có thể đọc ra sau.

Nếu publisher gửi thành công nhưng crash trước khi đánh dấu outbox đã phát, nó sẽ publish lại. Vì thế outbox thường giúp tránh mất event nhưng vẫn cần **idempotent consumer**.

## 7. Durable inbox và cơ chế chống xử lý trùng

Receiver lưu những sự kiện đã xác minh:

~~~sql
CREATE TABLE inbox_events (
    tenant_id VARCHAR(80) NOT NULL,
    provider_id VARCHAR(80) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    payload_json TEXT NOT NULL,
    received_at TIMESTAMP NOT NULL,
    processing_state VARCHAR(32) NOT NULL,
    PRIMARY KEY (tenant_id, provider_id, event_id)
);
~~~

Một insert idempotent:

~~~sql
INSERT INTO inbox_events (
    tenant_id, provider_id, event_id, payload_json,
    received_at, processing_state
)
VALUES (
    :tenant_id, :provider_id, :event_id, :payload_json,
    :now, 'pending'
)
ON CONFLICT (tenant_id, provider_id, event_id)
DO NOTHING;
~~~

`ON CONFLICT` là cú pháp minh họa cho những DB hỗ trợ. Ràng buộc unique/transaction là phần cốt lõi; `SELECT` trước rồi `INSERT` không có khóa có thể race.

Worker xử lý inbox cũng cần idempotency. Một record chuyển từ `pending` sang `processing` rồi `applied` phải có quy tắc claim/lease, tránh hai worker áp cùng side effect.

### Bản ghi dedup cũng có retention

Nếu dedup record bị xóa quá sớm nhưng provider vẫn replay event cũ, receiver có thể xử lý lại. Cần thống nhất **retention của inbox/dedup** với khoảng phát lại và lịch sử side effect, hoặc có unique business reference bền hơn.

## 8. At-least-once trong một cửa sổ được công bố

Nhiều webhook provider theo mô hình **at-least-once trong retry window**:

- Event có thể đến nhiều lần.
- Có thể đến không đúng thứ tự.
- Khi hết attempts/time window, delivery có thể chuyển failed/dead-letter.
- `2xx` được hiểu theo acknowledgment contract, không tự bảo đảm business effect.
- Một event thiếu **trước khi được ghi bền vững** không thể tự phục hồi bằng HTTP retry.

### “Exactly once” cần được hiểu chính xác

Qua HTTP, queue, hai database và dịch vụ ngoài, việc gửi **đúng một lần trên toàn chuỗi** thường không thể suy ra từ một flag. Thay vào đó kết hợp:

1. Event identity ổn định.
2. Durable outbox và inbox.
3. Delivery có thể lặp.
4. Consumer xử lý lặp an toàn.
5. Side effect có unique business key.
6. Đối soát trạng thái định kỳ.

Có thể đạt **một business effect hợp lệ** trong phạm vi chính sách đã định nghĩa, dù nhận nhiều notification.

## 9. Retry webhook: một chính sách đầy đủ

| Yếu tố | Cần xác định |
| --- | --- |
| Connect/response timeout | Giới hạn cho mỗi attempt |
| Retryable errors | Những status/lỗi mạng nào được retry |
| Max attempts | Tổng số lần thử trước khi dừng |
| Retry deadline | Giới hạn thời gian toàn bộ |
| Backoff | Exponential/capped, có jitter |
| Retry-After | Có tôn trọng không và cách tính |
| Subscription isolation | Một endpoint lỗi có chặn đối tác khác không |
| Dead-letter | Lưu điều kiện thất bại và đường can thiệp |
| Payload/identity | Event ID có giữ nguyên giữa attempts không |
| Rate/concurrency | Không tạo retry storm khi endpoint trở lại |

Một lịch **minh họa**:

~~~text
Attempt 1: ngay
Attempt 2: sau 10 s + jitter
Attempt 3: sau 30 s + jitter
Attempt 4: sau 2 phút + jitter
Sau max attempts/deadline: failed_delivery, xử lý DLQ/replay
~~~

Không áp những con số này như chuẩn chung. Một số lỗi như `400`, `401`, `403` hoặc callback URL `404` có thể đòi sửa cấu hình trước khi thử tiếp. `429` và `503` có thể là lỗi tạm thời nhưng vẫn cần giới hạn retry. Network timeout **không cho biết** receiver đã commit hay chưa.

## 10. Idempotency của webhook không phải Idempotency-Key khi tạo đơn

Có hai lớp:

- Client `POST /orders` dùng `Idempotency-Key` để tránh tạo trùng một ý định.
- Webhook consumer dùng `eventId` hoặc `paymentId` bền vững để tránh áp dụng lại cùng thông báo.

Ví dụ sai:

~~~text
Mỗi khi nhận order.paid:
    received_total += paid_amount
~~~

Nếu webhook được phát lại, tổng tiền bị cộng nhiều lần.

Cách tốt hơn là ghi một transaction receipt theo **business reference duy nhất**:

~~~sql
INSERT INTO payment_receipts (
    tenant_id, provider, source_payment_id,
    amount_minor, currency
)
VALUES (
    :tenant_id, :provider, :source_payment_id,
    :amount_minor, :currency
)
ON CONFLICT (tenant_id, provider, source_payment_id)
DO NOTHING;
~~~

Nếu cập nhật balance và ghi receipt là một nghiệp vụ nguyên tử, phải đặt trong transaction hoặc workflow đáng tin tương ứng. Một insert unique **không tự bảo đảm** tất cả bước ngoài database đã đúng.
## 11. Event đến sai thứ tự: ưu tiên version hơn thời điểm nhận

Ở nguồn, đơn hàng chuyển trạng thái:

~~~text
v11: order.created
v12: order.paid
v13: order.cancelled
~~~

Nhưng network/queue có thể giao:

~~~text
1. order.cancelled (v13)
2. order.created (v11)
3. order.paid (v12)
~~~

Nếu consumer gán trạng thái theo **thông báo nhận gần nhất**, đơn cuối có thể bị đổi ngược từ `cancelled` thành `paid`.

Một cơ chế phù hợp:

~~~sql
UPDATE partner_orders
SET status = :status,
    source_version = :incoming_version
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND source_version < :incoming_version;
~~~

Đây là SQL minh họa: cần xử lý record chưa tồn tại, ràng buộc nghiệp vụ và transaction, không chỉ một UPDATE. Khi nhận event version cũ hơn đã áp dụng, receiver có thể ghi nhận đã bỏ qua và trả acknowledgment thành công.

### Thứ tự có phạm vi

Provider có thể bảo đảm thứ tự **theo từng aggregate**, **partition** hoặc **subscription**, không phải toàn hệ thống. Phải định nghĩa:

- Version có liên tục hay chỉ tăng?
- Hai event có thể cùng version không?
- Sequence được cấp theo tenant/partition nào?
- Event thuộc những resource khác nhau có trật tự quan trọng không?
- Có event correction hoặc retraction không?

`occurredAt` không tự là thứ tự toàn cục: clock skew, concurrent writes và precision khác nhau làm timestamp không đủ an toàn.

## 12. Phát hiện gap khi nguồn có sequence liên tục

Giả sử provider công bố sequence **liên tục trong phạm vi subscription `sub_17`**. Receiver đã xử lý tới 412 nhưng event tiếp theo nhận là 415:

~~~text
lastApplied = 412
incomingSequence = 415
expectedNext = 413
gap suspected: 413, 414
~~~

Có thể:

1. Tạm giữ 415 trong hàng chờ có giới hạn.
2. Gọi change feed/replay từ checkpoint 412.
3. Đợi missing events trong một khoảng ngắn theo policy.
4. Tra trạng thái resource nếu cần hội tụ nhanh.
5. Nếu replay window không còn, dùng snapshot/full resync.
6. Sau khi khắc phục, cập nhật checkpoint có bằng chứng.

**Không phát hiện gap bằng cách trừ số ID tùy ý**. ULID, UUID, Snowflake, sequence toàn cục bị filter hay cursor opaque đều có thể tạo khoảng trống không đồng nghĩa mất event.

### Không biết payload chỉ từ sequence

Thấy thiếu 413/414 **không cho biết** sự kiện nào đã xảy ra. Chỉ một nguồn event/snapshot có thẩm quyền mới phục hồi được nội dung đúng. Nếu sự kiện thanh toán có side effect tài chính, cần thêm cơ chế tra payment ID và ledger, không tự tạo event giả để lấp chỗ trống.

## 13. Checkpoint, cursor và watermark không có cùng ý nghĩa

| Khái niệm | Mục đích | Do ai thường quản lý? |
| --- | --- | --- |
| **Cursor** | Token tiếp tục trang/feed | Provider phát, client giữ |
| **Checkpoint** | Mốc local đã áp bền vững | Consumer lưu |
| **Watermark** | Mốc nguồn tuyên bố có thể coi là đầy đủ theo semantics | Provider công bố |
| **Resource version** | Thứ tự cập nhật một tài nguyên | Resource owner |
| **Delivery attempt offset** | Vị trí/attempt của queue gửi | Delivery subsystem |

Ví dụ một trang feed:

~~~json
{
  "scope": "subscription:sub_17",
  "events": [
    {"eventId":"evt_00121","sequence":1201},
    {"eventId":"evt_00122","sequence":1202}
  ],
  "nextCursor": "opaque_cur_1202",
  "watermark": {
    "sequence": 1202,
    "scope": "subscription:sub_17"
  }
}
~~~

Các field là quy ước **minh họa**. Một watermark chỉ có giá trị phát hiện khoảng trống nếu provider có **bảo đảm hoàn chỉnh/tính liên tục tương ứng**. Với feed đã lọc, không được mặc định mỗi số sequence đều phải xuất hiện.

### Không cập nhật checkpoint trước khi commit nghiệp vụ

Một consumer đọc trang có 100 sự kiện, ghi checkpoint mới rồi crash trước khi xử lý event thứ 90 sẽ **bỏ mất 11 event** khi tiếp tục. Quy tắc:

- Xử lý và commit effect/inbox bền vững.
- Chỉ sau đó nâng checkpoint theo phạm vi đã hoàn tất.
- Nếu checkpoint và effect ở hai store, có cơ chế re-delivery/dedup để tránh gap.
- Không nhảy checkpoint qua event chưa xử lý chỉ vì đã nhận từ network.

## 14. Truy vấn đối soát theo tài nguyên hiện tại

Khi webhook thông báo “đơn đổi trạng thái”, receiver có thể đọc **source of truth**:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <partner-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "order-ord_517-v13"

{
  "id": "ord_517",
  "status": "cancelled",
  "version": 13,
  "updatedAt": "2026-11-27T09:02:00Z"
}
~~~

Nếu ERP lưu `paid v12`, có cơ sở cập nhật lên `cancelled v13` theo business rules. Vì response không cần tái hiện toàn bộ event lịch sử, cách này phù hợp **đồng bộ trạng thái hiện tại**.

Nhưng snapshot trạng thái không tự thay thế event trong mọi use case:

- Các lần ghi sổ tiền/hoàn tiền cần transaction ID và quy tắc exactly-once effect.
- Lịch sử trạng thái có thể quan trọng cho audit, dù trạng thái cuối giống nhau.
- Một resource đã bị xóa cần tombstone hoặc cách xác định deletion.
- Một aggregate có thể chưa bao gồm dữ liệu từ nhiều owner khác.

Phải phân biệt **convergence of state** và **replaying every business action**.

## 15. Change feed: lấy tất cả thay đổi từ mốc đã xử lý

Endpoint minh họa:

~~~http
GET /v1/order-changes?cursor=opaque_cur_1202&limit=100 HTTP/1.1
Authorization: Bearer <partner-access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "scope": "subscription:sub_17",
  "events": [
    {
      "eventId": "evt_00123",
      "eventType": "order.cancelled",
      "resourceId": "ord_517",
      "resourceVersion": 13
    }
  ],
  "nextCursor": "opaque_cur_1203",
  "hasMore": false
}
~~~

Contract cần nêu:

1. Cursor gắn với tenant, subscription, filter và schema version nào?
2. Thứ tự giữa trang và các event trong trang có ổn định không?
3. Sự kiện có thể lặp khi phân trang/catch-up không?
4. Retention và cách báo cursor hết hạn?
5. Feed có deletion/tombstone và data correction không?
6. Cần authn/authz tại mỗi lần GET như thế nào?
7. `hasMore=false` có nghĩa hiện chưa có sự kiện hay feed đã đóng?
8. Server có trả watermark xác nhận đã theo kịp không?
9. Nếu một event quá lớn, có cách chỉ trả resource reference không?

### Offset pagination không lý tưởng cho change stream

Ví dụ `?offset=100` trên một danh sách đang có thêm hoặc xóa record có thể đọc lặp/bỏ sót phần tử. Opaque cursor gắn với thứ tự thay đổi thường thích hợp hơn, nhưng vẫn phải có **semantics nhất quán và hạn sử dụng**.

## 16. Đối soát full snapshot sau một outage dài

Nếu mất kết nối lâu hơn retention của event feed, phải có cách resync từ trạng thái hiện tại:

~~~mermaid
flowchart TD
    A["Bắt đầu resync"] --> B["Lấy snapshot marker S + delta cursor C"]
    B --> D["Tải snapshot tại S"]
    D --> E["Đối chiếu local state trong staging"]
    E --> F["Áp change feed sau C"]
    F --> G["Theo kịp watermark"]
    G --> H["Kiểm tra consistency"]
    H --> I["Chuyển sang live updates"]
~~~

Các bước:

1. Xác minh scope/tenant được phép truy vấn.
2. Nhận một **snapshot marker/cursor** tương ứng do provider hỗ trợ.
3. Tải resource pages theo snapshot đó; không dùng offset bất ổn nếu thiếu guarantee.
4. Lưu vào staging, so sánh additions/updates/deletions.
5. Tiếp tục change feed từ cursor khớp mốc snapshot.
6. Đến watermark mục tiêu, thực hiện kiểm tra consistency.
7. Ghi checkpoint bền vững và bật live processing.
8. Bắt các event mới đến trong quá trình resync mà không tạo gap.

**Không lấy cursor sau khi đã quét snapshot tùy ý**, vì thay đổi giữa hai thời điểm có thể không xuất hiện ở đâu. Nếu API không hỗ trợ snapshot consistency, phải dùng overlap/double-scan và mô tả giới hạn bảo đảm.

## 17. Phát lại khác hoàn toàn tạo lại giao dịch

Ba thao tác thường bị nhầm:

| Thao tác | Làm gì? | Rủi ro |
| --- | --- | --- |
| **Redelivery** | Gửi lại event cũ tới webhook receiver | Duplicate notification |
| **Reprocessing** | Chạy lại handler từ inbox record cũ | Duplicate business side effect |
| **Reconciliation** | Đọc trạng thái nguồn và đồng bộ local | Ghi đè state không đúng nếu snapshot cũ |

Một event gốc:

~~~json
{
  "eventId": "evt_00121",
  "eventType": "order.paid",
  "resourceId": "ord_517",
  "resourceVersion": 12,
  "occurredAt": "2026-11-27T08:59:58Z"
}
~~~

Khi replay, provider **không thanh toán lại** hay “tạo thêm một order.paid”. Chỉ tạo delivery attempt mới cho event cũ. Event ID/version giữ nguyên nếu đó là contract của provider; delivery ID, sent-at và signature có thể mới.

Receiver phải tránh tái áp số tiền thanh toán chỉ vì callback xuất hiện lần nữa. Đừng đặt tên endpoint `/retry-payment` nếu tác vụ thật chỉ là `redeliver-event`.

## 18. API yêu cầu replay theo subscription và phạm vi

Một API replay dành cho partner admin:

~~~http
POST /v1/webhook-subscriptions/sub_17/replay-requests HTTP/1.1
Authorization: Bearer <partner-admin-token>
Content-Type: application/json
Idempotency-Key: replay-20261127-1

{
  "fromCursor": "opaque_cur_1202",
  "toCursor": "opaque_cur_1300",
  "reasonCode": "RECEIVER_OUTAGE_RECOVERY"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/webhook-subscriptions/sub_17/replay-requests/rpl_201
Content-Type: application/json

{
  "id": "rpl_201",
  "status": "queued",
  "acceptedAt": "2026-11-27T10:00:00Z"
}
~~~

`202` chỉ xác nhận **replay job được nhận**, chưa chứng minh mọi event đã giao xong.

Đọc tiến độ replay:

~~~http
GET /v1/webhook-subscriptions/sub_17/replay-requests/rpl_201 HTTP/1.1
Authorization: Bearer <partner-admin-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "rpl_201",
  "status": "completed",
  "eventsSelected": 99,
  "deliveriesAcknowledged": 97,
  "deliveriesFailed": 2
}
~~~

Trong **ví dụ này**, `completed` nghĩa là *quy trình phát lại đã kết thúc*, không phải mọi delivery thành công. Cần công bố các counters; một API khác có thể định nghĩa `completed` chỉ khi đủ 99 ack. **Không giấu hai lỗi dưới một nhãn mơ hồ.**

Replay cần giới hạn quyền, khoảng thời gian, số event, concurrency, audit, idempotency và thời hạn retry. Nếu receiver chưa phục hồi, ồ ạt replay có thể làm outage trầm trọng hơn.

## 19. Retention: event hết hạn không thể khôi phục chỉ bằng replay

Ví dụ provider giữ event trong **7 ngày** cho khả năng replay. Consumer bị offline 10 ngày; những event ba ngày đầu đã hết hạn. API replay có thể:

- Trả lỗi rõ rằng range/cursor không còn.
- Đưa hướng dẫn snapshot + incremental change feed nếu hỗ trợ.
- Cung cấp endpoint đối soát theo resource/period.
- Báo giới hạn phục hồi lịch sử; không tuyên bố replay đầy đủ khi không đủ event.

### Chọn HTTP status đúng ngữ nghĩa

- `410 Gone` có thể hợp lý với cursor/tài nguyên trước đây còn mà giờ không còn, **nếu server muốn công bố điều đó cho caller có quyền**.
- `400` hoặc `422` có thể hợp lý với range không hợp lệ/không thể thực hiện theo validation contract.
- `403` hoặc `404` che giấu nếu caller không có quyền đọc subscription.
- `429` nếu yêu cầu replay quá thường xuyên.
- `503` nếu replay service tạm không sẵn sàng.

Không có một status duy nhất bắt buộc cho mọi replay window. Điều quan trọng là một **error type/code ổn định, tài liệu hóa và hướng phục hồi**.

## 20. Tombstone: cách biết tài nguyên đã bị xóa

Chỉ đọc danh sách hiện còn không phải lúc nào cũng đủ để phát hiện deletion.

~~~text
ERP có ord_100
Source xóa ord_100
GET /orders trả danh sách order hiện còn
ERP không biết ord_100 bị xóa hay nằm ngoài trang/filter
~~~

Cần một trong các cơ chế:

- Change feed có `order.deleted` hoặc tombstone.
- Snapshot đầy đủ theo phạm vi với marker nhất quán.
- API tra resource với ngữ nghĩa `404`/`410` được công bố và quyền kiểm soát.
- Chính sách giữ tối thiểu dữ liệu tombstone cho reconciliation.

Ví dụ:

~~~json
{
  "eventId": "evt_00130",
  "eventType": "order.deleted",
  "resource": {"type": "order", "id": "ord_100"},
  "resourceVersion": 17,
  "deletedAt": "2026-11-27T09:10:00Z"
}
~~~

Tombstone có thể vẫn là dữ liệu liên quan đến cá nhân vì giữ identifier, nên phải có **retention/privacy policy**, không lưu vô hạn tùy tiện.
## 21. Đối soát khi dữ liệu vẫn đang thay đổi

Giả sử consumer bắt đầu resync lúc 09:00, trong khi Orders vẫn tiếp nhận đơn mới. Một cuộc đua:

~~~text
09:00:00  Snapshot page 1 được đọc
09:00:02  ord_517 chuyển từ paid sang cancelled
09:00:04  Snapshot page 2 được đọc
09:00:06  Client lấy delta cursor từ thời điểm hiện tại
~~~

Nếu snapshot không có điểm nhìn nhất quán, thay đổi lúc 09:00:02 có thể **không nằm trong snapshot mà cũng không xuất hiện trong delta sau cursor mới lấy**.

Một thiết kế đáng tin cần:

1. Nhận snapshot marker và continuation cursor **có quan hệ được provider định nghĩa**.
2. Đọc các trang snapshot theo marker đó.
3. Ghi dữ liệu vào staging/local store một cách idempotent.
4. Đọc delta từ cursor tương ứng mốc snapshot, không lấy tùy tiện sau cùng.
5. Áp resource version để tránh ghi đè trạng thái mới bằng bản cũ.
6. Bắt kịp watermark đã được provider công bố.
7. Kiểm tra đối soát trước khi cho local state làm nguồn phục vụ.

Nếu source API không cung cấp snapshot consistency, có thể cần overlap window, đọc lại nhiều vòng và dedup, nhưng **phải công bố rủi ro còn lại**. Không hứa “không bao giờ mất thay đổi” khi API nguồn không đủ guarantee.

### Khi nguồn có read replica chậm

Webhook v13 có thể đến trước khi `GET /orders/ord_517` qua replica trả v13. Consumer thấy snapshot v12 dù đã nhận event v13. Cần so version, retry GET có giới hạn hoặc dùng read consistency level cao hơn nếu API hỗ trợ; không ghi đè v13 bằng v12 chỉ vì response GET trả `200`.

## 22. Chữ ký và replay hợp pháp không giống replay attack

Một attacker có thể ghi lại HTTP webhook hợp lệ rồi gửi lại nhiều lần. Bên nhận cần **authentication của sender** và **idempotency của nghiệp vụ**.

Các kiểm soát nên có:

- HTTPS, giới hạn body, headers và timeout.
- Chữ ký HMAC/asymmetric hoặc credential theo hợp đồng provider.
- Kiểm tra key ID, secret rotation và subscription binding.
- Xác minh chữ ký từ **raw request bytes** khi thuật toán yêu cầu.
- Kiểm tra timestamp của delivery attempt với tolerance được quy định.
- Chặn event ngoài tenant/subscription hoặc schema không được cấp.
- Dedup `eventId` và unique business reference.
- Không log chữ ký, secret, token hoặc payload cá nhân đầy đủ.

### Sự kiện cũ được phát lại bằng attempt mới

Một provider có thể giữ nguyên:

~~~text
eventId: evt_00121
originalOccurredAt: 2026-11-20T08:00:00Z
~~~

nhưng mỗi lần giao lại tạo:

~~~text
deliveryId: del_07003
sentAt: 2026-11-27T10:00:00Z
signature: newly-generated-for-delivery
~~~

Nếu receiver chỉ chấp nhận event có `occurredAt` cách hiện tại tối đa 5 phút, nó sẽ từ chối mọi replay hợp lệ trong nhiều ngày. Hợp đồng nên phân biệt **thời điểm event xảy ra** với **thời điểm request hiện tại được ký/gửi**.

Đồng thời không nới rộng signature freshness vô hạn. Replay lịch sử vẫn phải được gửi trong một **HTTP attempt mới được xác thực hợp lệ**; timestamp của chữ ký và event time có ngữ nghĩa khác nhau.

## 23. Quyền của subscription và dữ liệu lịch sử

`Replay` hoặc `GET /order-changes` có thể tiết lộ event lịch sử chứa dữ liệu cá nhân; quyền truy cập không được suy từ việc biết ID subscription.

Một kiểm tra đủ chặt:

1. Credential hợp lệ cho đúng issuer/audience.
2. Caller có quyền `webhook:replay` hoặc `events:read` tương ứng.
3. Subscription thuộc tenant đang được cấp.
4. Cursor/range được ràng buộc với scope và filter đã được chấp thuận.
5. Event payload được giới hạn theo field/data category được phép.
6. Count, pagination và lỗi không làm rò dữ liệu tenant khác.
7. Quota và retention được áp trước khi chạy replay lớn.
8. Có audit về người yêu cầu, lý do, số event và kết quả.
9. Nếu quyền bị thu hồi, không tự gửi lại dữ liệu lịch sử vượt quyền hiện tại.

### Không dùng ID khó đoán thay object authorization

~~~http
POST /v1/webhook-subscriptions/sub_secret/replay-requests HTTP/1.1
Authorization: Bearer <token-of-org_a>
~~~

Dù `sub_secret` là random ID, server vẫn phải xác định nó có thuộc `org_a` không. Thông báo lỗi có thể che giấu sự tồn tại của subscription bằng `404` theo policy, không lộ tên/tenant của đối tác khác.

### Dữ liệu nhạy cảm trong DLQ và replay logs

Dead-letter payload có thể chứa thông tin đơn hàng, địa chỉ hoặc số điện thoại. Nó cần quyền truy cập, masking và retention riêng. Một trang dashboard cho support không nên mặc định hiển thị nguyên bản payload của mọi tenant.

## 24. Dead-letter queue không phải thùng rác có thể quên

Khi retries đã hết hoặc payload không thể xử lý, provider/receiver có thể chuyển event sang **dead-letter queue (DLQ)**.

Một DLQ record tối thiểu:

~~~json
{
  "eventId": "evt_00121",
  "subscriptionId": "sub_17",
  "failureStage": "webhook-delivery",
  "lastAttemptAt": "2026-11-27T10:00:00Z",
  "attemptCount": 8,
  "reasonCode": "ENDPOINT_UNAVAILABLE",
  "nextAction": "INVESTIGATE_AND_REDRIVE"
}
~~~

Không nhất thiết cần ghi nguyên payload trong record công khai; có thể giữ reference tới event store được bảo vệ.

### Redrive nên có quy trình

1. Đánh giá nguyên nhân thất bại: sai URL, thiếu quyền, schema mismatch, outage, poison message.
2. Sửa lỗi và xác minh endpoint hoạt động.
3. Xác định phạm vi event đủ điều kiện redrive.
4. Thử một tập nhỏ, không mở ồ ạt toàn bộ DLQ.
5. Giữ nguyên event identity, tạo delivery attempt mới.
6. Kiểm tra counters và acknowledgment sau redrive.
7. Đối soát state sau khi redrive, không chỉ đếm HTTP `2xx`.
8. Ghi audit và đóng incident khi có bằng chứng hội tụ.

Nếu payload không hợp lệ vĩnh viễn, retry vô hạn chỉ gây tải. Có thể cần mapping/schema migration hoặc repair job, với quy tắc phê duyệt rõ.

## 25. Runbook phục hồi khi webhook receiver bị gián đoạn

Giả sử đối tác `org_a` bị offline sáu giờ. Khi khôi phục, không nên chỉ bật endpoint và hy vọng mọi event sẽ đến lại.

Một runbook:

~~~mermaid
flowchart TD
    A["Phát hiện outage"] --> B["Chặn retry storm, xác minh receiver"]
    B --> C["Khôi phục ingress, secret và inbox"]
    C --> D["Đọc delivery failures và checkpoint"]
    D --> E{"Các event còn trong replay window?"}
    E -->|"Có"| F["Replay/backfill từ checkpoint"]
    E -->|"Không"| G["Full snapshot + delta resync"]
    F --> H["Kiểm tra gap/version/tombstone"]
    G --> H
    H --> I["Đối soát trạng thái và business effects"]
    I --> J["Bắt kịp watermark"]
    J --> K["Khôi phục live delivery + giám sát"]
~~~

### Bước 1 — phục hồi khả năng nhận

- TLS/DNS/webhook URL đúng.
- Chữ ký/secret và rotation không bị mất.
- Inbox có thể commit bền vững.
- Worker consumer đọc inbox an toàn, có concurrency limit.
- Hệ thống downstream của consumer đủ công suất.

Nếu chỉ mở endpoint nhưng worker/downstream vẫn quá tải, việc replay lớn có thể khiến sự cố kéo dài.

### Bước 2 — xác định khoảng cần đối soát

Không lấy “giờ cuối cùng dashboard còn xanh” làm checkpoint chắc chắn. Dùng **checkpoint đã commit** và dữ liệu provider về delivery/event retention. Chấp nhận overlap có dedup để không bỏ sót event ở ranh giới.

### Bước 3 — xử lý backfill và live traffic

Nêu quy tắc áp event cũ và mới cùng lúc. Có thể tạm queue live events, áp backfill rồi giải phóng; hoặc xử lý song song có version guard. Không để redelivery event cũ làm state quay ngược.

### Bước 4 — xác nhận hội tụ

So các resource version, count theo phạm vi, payment references và tombstones. Chỉ đóng sự cố khi có bằng chứng, không chỉ vì backlog bằng 0.

## 26. Race giữa backfill và live delivery

Trong lúc replay từ checkpoint cũ, webhook mới vẫn có thể đến:

~~~text
Backfill: order.paid v12
Live:     order.cancelled v13
Backfill hoàn tất trễ: order.paid v12 đến sau v13
~~~

Nếu consumer ghi trạng thái theo thứ tự HTTP arrivals, đơn quay lại `paid` sai.

Các mô hình giải quyết:

- **Version-aware apply:** chỉ nâng source version, không hạ.
- **Per-aggregate queue:** tuần tự hóa xử lý theo order ID khi cần.
- **Staging:** backfill dữ liệu vào vùng tạm rồi merge theo version.
- **Snapshot + catch-up marker:** đảm bảo không có gap tại ranh giới chuyển sang live.
- **Inbox dedup:** event trùng ở backfill và live chỉ có một business effect.
- **Atomic checkpoint:** chỉ nâng watermark khi phần trước đã được áp bền vững.

### Cần cẩn trọng với global ordering

Việc áp phiên bản theo từng order không có nghĩa có thể sắp xếp mọi event của tất cả order theo một thứ tự hợp lệ. Nếu một nghiệp vụ liên quan nhiều aggregate như thanh toán và đơn hàng, cần hợp đồng riêng về transaction/causality hoặc reconciliation ở cấp workflow.

## 27. Lỗi HTTP cần diễn đạt đúng nguồn thất bại

| Trường hợp | Status/kết quả thường cân nhắc | Hành động phù hợp |
| --- | --- | --- |
| Webhook hợp lệ đã ghi inbox | `200` hoặc `204` | Sender dừng retry event theo contract |
| Webhook sai chữ ký | `401`/`403` theo scheme | Không xử lý body; kiểm tra cấu hình/attack |
| Body không parse/không đúng contract | `400` hoặc `422` | Cần sửa payload/schema, không retry vô hạn |
| Rate limit | `429 Too Many Requests` | Chờ `Retry-After` nếu có, giảm tốc |
| Receiver quá tải | `503 Service Unavailable` | Retry có giới hạn |
| Gateway chờ receiver timeout | `504 Gateway Timeout` | Chưa biết receiver đã ghi inbox chưa |
| Replay job được tạo | `202 Accepted` | Theo dõi trạng thái job |
| Đọc replay job thành công nhưng job failed | `200 OK` + body status=failed | Xử lý kết quả workflow |
| Subscription không tồn tại/bị che giấu | `404 Not Found` | Dừng hoặc kiểm tra quyền |
| Cursor đã hết hạn | `410` hoặc lỗi contract tương ứng | Chuyển snapshot/full resync |
| Replay range mâu thuẫn | `409 Conflict`/`422` theo contract | Sửa phạm vi |
| Provider tạm không phục vụ query | `503` | Backoff, giữ deadline |
| Client không nhận HTTP response | **Không có status** | Phân loại transport timeout riêng |

### Problem Details

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/replay-cursor-expired",
  "title": "Vị trí phát lại không còn khả dụng",
  "status": 410,
  "code": "REPLAY_CURSOR_EXPIRED",
  "recovery": "FULL_RESYNC_REQUIRED"
}
~~~

`code` và `recovery` là **extension ứng dụng** trong Problem Details; không phải mọi chuẩn HTTP tự hiểu chúng. Không trả `410` cho caller không có quyền nếu thông tin đó làm lộ dữ liệu khác tenant.

### Client phải có retry budget

Không retry vô hạn `503` hoặc `429`. Cần deadline tổng, per-attempt timeout, backoff+jitter và giới hạn số lần thử; khi hết budget, ghi trạng thái pending và chuyển vận hành/reconciliation theo thiết kế.

## 28. Trạng thái delivery và replay là hai cấp khác nhau

Một provider có thể có:

~~~text
Event evt_00121: business event được tạo
Subscription sub_17:
  Delivery del_07001: timed_out
  Delivery del_07002: acknowledged
Replay job rpl_201:
  selectedEvents: 99
  deliveriesSucceeded: 97
  deliveriesFailed: 2
~~~

Không gộp các trạng thái trên thành một boolean `delivered`. Một event có thể được gửi thành công tới một subscription nhưng thất bại ở subscription khác.

Một API nội bộ có thể dùng:

~~~json
{
  "eventId": "evt_00121",
  "subscriptionId": "sub_17",
  "delivery": {
    "status": "acknowledged",
    "attempts": 2,
    "lastAcknowledgedAt": "2026-11-27T10:05:00Z"
  },
  "processing": {
    "status": "not-observed-by-provider"
  }
}
~~~

Provider **thường không thể biết chắc** consumer đã hoàn tất side effect, trừ khi có callback/status protocol rõ ràng. Trường `processing` minh họa sự khác biệt: đừng tự báo “processed” chỉ vì HTTP ack.

## 29. Phục hồi khi receiver đã ack nhưng workflow nội bộ thất bại

Một receiver lưu inbox và trả `204`, sau đó worker xử lý event bị lỗi schema hoặc DB lock. Provider sẽ **không tự retry** vì đã nhận ack.

Consumer cần:

1. Theo dõi inbox `pending`, `retrying`, `applied`, `dead_letter`.
2. Retry xử lý nội bộ với backoff, transaction và idempotency.
3. Giới hạn attempts/job deadline; không giữ pending vô hạn không ai biết.
4. Tách poison messages để không chặn cả partition.
5. Có runbook sửa dữ liệu/schema rồi reprocess inbox.
6. Kiểm tra state nguồn sau khi xử lý lại.
7. Báo các event không thể áp cho đội vận hành/partner.

Đây là lý do **at-least-once HTTP delivery không tự bảo đảm at-least-once business processing**.

### Crash giữa effect và đánh dấu applied

~~~text
Worker cập nhật ERP thành công
→ crash trước khi đánh dấu inbox applied
→ worker retry cùng event
~~~

Nếu side effect không idempotent, dữ liệu bị nhân đôi. Phải thiết kế transaction effect + status cùng DB nếu có thể, hoặc dùng business idempotency key/unique receipt và reconciliation khi khác hệ thống.

## 30. Giữ nguyên khả năng audit mà không lưu vô hạn payload

Một hệ thống phục hồi cần bằng chứng:

| Sự kiện | Dữ liệu tối thiểu hữu ích |
| --- | --- |
| Event persisted | Event ID, scope, schemaVersion, timestamp |
| Delivery attempted | Event ID, subscription, attempt ID, outcome code |
| Delivery acknowledged | HTTP status, request correlation, thời điểm |
| Replay requested | Actor, phạm vi, lý do, job ID |
| Checkpoint advanced | Consumer, old/new cursor, transaction ref |
| Gap detected | Scope, expected/observed version |
| Reconciliation applied | Resource ref, old/new version, result |
| DLQ redriven | Actor, số event, failures |
| Incident closed | Watermark và kết quả so sánh |

Nên tránh lưu toàn bộ token, chữ ký, URL chứa secret hoặc thông tin cá nhân không cần. Audit và DLQ có retention/chính sách truy cập riêng. Một event tombstone hoặc hash vẫn có thể liên kết tới cá nhân; **không mặc định mọi metadata là phi cá nhân**.

### Audit không phải chứng chỉ “không còn sai lệch”

Có 100 events đã ack không tự chứng minh 100 business effects đúng. Để chứng minh hội tụ cần kết quả **reconciliation/consistency checks** theo scope và giới hạn đã công bố.
## 31. Mã giả cho receiver: xác thực, inbox và version guard

Một mô hình receiver tách **HTTP acceptance** khỏi **business processing**:

~~~python
def webhook_handler(request, verifier, inbox):
    """Mã giả giáo dục, không dùng trực tiếp trong production."""
    raw_body = request.raw_body
    identity = verifier.verify(
        raw_body=raw_body,
        signature=request.headers.get("X-Webhook-Signature"),
        timestamp=request.headers.get("X-Webhook-Timestamp"),
    )
    if identity is None:
        return http_response(401, {"code": "INVALID_SIGNATURE"})

    event = parse_and_validate_envelope(raw_body)
    if event is None:
        return http_response(400, {"code": "INVALID_EVENT"})
    if event["tenantId"] != identity.allowed_tenant:
        return http_response(403, {"code": "TENANT_NOT_ALLOWED"})

    # Insert idempotent và COMMIT trước HTTP 2xx.
    inbox.insert_if_absent(
        tenant_id=event["tenantId"],
        provider_id=identity.provider_id,
        event_id=event["eventId"],
        payload=event,
    )
    return http_response(204, None)


def apply_order_event(event, repository):
    """Effect và inbox state cần transaction/concurrency control thật."""
    with repository.transaction() as tx:
        order = tx.load_order(event["tenantId"], event["resourceId"])
        incoming = event["resourceVersion"]
        if order is None:
            tx.schedule_authoritative_fetch(event)
        elif order.source_version >= incoming:
            tx.record_duplicate_or_stale(event)
        else:
            tx.apply_business_transition(order, event)
        tx.mark_inbox_applied(event["eventId"])
~~~

Đây là **mã giả**: `http_response`, `parse_and_validate_envelope`, repository và verifier chưa được triển khai; production cần key rotation, raw-body signing, parser limits, lease, error handling, DLQ và concurrency tests.

### Crash sau effect nhưng trước ack inbox

Nếu worker đã cập nhật ERP nhưng crash trước khi đánh dấu inbox `applied`, lần chạy lại có thể nhân side effect. Nếu effect và inbox cùng database, dùng transaction nguyên tử. Nếu ở các hệ thống khác nhau, dùng unique business reference, idempotency downstream và reconciliation, không chỉ một boolean.

## 32. Mã giả sender: retry trong deadline và không làm lại nghiệp vụ nguồn

~~~text
for delivery in durable_pending_deliveries:
    if delivery.deadline_expired:
        dead_letter(delivery)
        continue

    if subscription.disabled_or_unauthorized:
        stop_and_alert(delivery)
        continue

    attempt = sign_new_http_attempt(
        original_event_id=delivery.event_id,
        payload=delivery.payload,
        sent_at=now
    )

    response = post_with_timeout(
        subscription.url,
        attempt,
        min(per_attempt_cap, delivery.remaining_budget)
    )

    if response.acknowledged_by_contract:
        mark_delivery_acknowledged(delivery)
    elif response.retryable and delivery.has_attempt_budget:
        schedule_backoff_jitter(delivery, response.retry_after)
    else:
        dead_letter_and_alert(delivery)
~~~

Đây là **pseudocode**, không phải chương trình chạy được. Điểm quan trọng là việc replay chỉ gửi **event cũ** dưới một HTTP delivery attempt mới; nó không gọi lại API tạo thanh toán hoặc hủy đơn ở nguồn.

### Live delivery và replay nên có ngân sách riêng

Manual backfill hàng chục nghìn event có thể tạo tải lớn cho bên nhận. Nên giới hạn concurrency/rate của replay, chia tenant fairness và không để backfill chiếm toàn bộ queue của thông báo realtime.

## 33. Case study: Partner ERP mất webhook sáu giờ

**Bối cảnh:** Subscription `sub_17` thuộc tenant `org_a`. Từ 09:00 đến 15:00, endpoint trả `503`; các event `order.created`, `order.paid`, `order.cancelled` tiếp tục phát sinh.

### Cách phục hồi sai

~~~text
15:00 Mở lại endpoint
15:01 Provider tự retry một số event
15:05 Dashboard thấy tỷ lệ HTTP 2xx tăng
15:10 Đội vận hành kết luận mọi đơn đã đồng bộ
15:30 ERP vẫn giữ trạng thái paid của một đơn cancelled
~~~

Tỷ lệ `2xx` cho biết **delivery đã được ack**, không chứng minh trạng thái nghiệp vụ đã hội tụ.

### Cách phục hồi đúng

1. Xác minh TLS/DNS, webhook signature, durable inbox và worker/downstream còn hoạt động.
2. Lấy **checkpoint đã commit** cuối; không dùng timestamp từ dashboard như bằng chứng đầy đủ.
3. Đọc delivery failures/DLQ và xác định replay window.
4. Nếu cursor còn hiệu lực, replay hoặc đọc change feed từ checkpoint có overlap/dedup.
5. Nếu cursor hết hạn, thực hiện snapshot + delta catch-up với marker nhất quán do provider hỗ trợ.
6. Trong khi backfill, xử lý live traffic bằng version guard, không để event cũ ghi đè mới.
7. Đối soát trạng thái order và các giao dịch payment bằng authoritative APIs.
8. Kiểm tra gap, tombstones và watermark, sau đó ghi checkpoint mới bền vững.
9. Xác minh DLQ được xử lý/ghi ngoại lệ và đo retry storm.
10. Chỉ đóng incident khi **có bằng chứng hội tụ theo phạm vi đã công bố**.

~~~mermaid
sequenceDiagram
    participant E as Partner ERP
    participant P as Provider API
    participant W as Webhook Sender
    participant D as Source of Truth
    E->>P: GET delivery state + checkpoint
    P-->>E: Replay window / failed deliveries
    E->>P: POST replay request
    P-->>E: 202 Accepted + replay job ID
    W->>E: Redeliver original events
    E->>E: Verify + dedup + version guard
    E->>P: GET change feed from cursor
    P-->>E: Changes + nextCursor
    E->>D: GET order state if gap/mismatch
    D-->>E: Authoritative resource version
    E->>E: Reconcile effects + commit checkpoint
~~~

### Một thứ tự lỗi cụ thể

~~~text
Trước outage: ord_517 v11 = created
09:12          order.paid v12
11:05          order.cancelled v13
Khi backfill:  order.cancelled v13 đến trước order.paid v12
~~~

Nếu dùng version guard đúng, trạng thái cuối vẫn `cancelled v13`. Nếu đã có payment receipts, phải bảo đảm mỗi `paymentId` chỉ được ghi nhận một lần dù `order.paid` được giao nhiều lần.

**Tiêu chí đóng sự cố:** không còn gap chưa giải quyết trong phạm vi bảo đảm; trạng thái nguồn/local phù hợp; business effects được đối soát; DLQ đã phân loại; watermark và audit có thể kiểm chứng. Không gọi “đã phục hồi hoàn toàn” chỉ vì queue gửi webhook đã trống.
## 34. Trích đoạn OpenAPI cho change feed và replay request

OpenAPI có thể mô tả tài nguyên đọc thay đổi và yêu cầu phát lại. Trích đoạn OpenAPI 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Events Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer

  schemas:
    ChangeEvent:
      type: object
      required: [eventId, eventType, resourceId, resourceVersion]
      properties:
        eventId:
          type: string
        eventType:
          type: string
        resourceId:
          type: string
        resourceVersion:
          type: integer
        occurredAt:
          type: string
          format: date-time
    ChangePage:
      type: object
      required: [events, nextCursor]
      properties:
        events:
          type: array
          items:
            $ref: '#/components/schemas/ChangeEvent'
        nextCursor:
          type: string
        hasMore:
          type: boolean

paths:
  /v1/order-changes:
    get:
      summary: Đọc các thay đổi trong phạm vi đã được cấp
      description: >
        Cursor ràng buộc với tenant/scope và có retention.
        Checkpoint chỉ nên được nâng sau khi consumer
        xử lý phần dữ liệu tương ứng một cách bền vững.
      security:
        - bearerAuth: []
      parameters:
        - name: cursor
          in: query
          schema:
            type: string
        - name: limit
          in: query
          schema:
            type: integer
            minimum: 1
            maximum: 500
      responses:
        '200':
          description: Một trang thay đổi đã lọc theo quyền
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ChangePage'
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không được phép đọc stream
        '410':
          description: Cursor đã hết hạn theo contract
        '429':
          description: Quá tốc độ
        '503':
          description: Tạm không sẵn sàng

  /v1/webhook-subscriptions/{subscriptionId}/replay-requests:
    post:
      summary: Yêu cầu gửi lại những event còn lưu
      security:
        - bearerAuth: []
      parameters:
        - name: subscriptionId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [fromCursor]
              properties:
                fromCursor:
                  type: string
                toCursor:
                  type: string
                reasonCode:
                  type: string
      responses:
        '202':
          description: Replay job đã được chấp nhận
          headers:
            Location:
              schema:
                type: string
        '401':
          description: Chưa xác thực hợp lệ
        '403':
          description: Không có quyền với subscription
        '409':
          description: Xung đột phạm vi hoặc replay job
        '410':
          description: Vị trí replay không còn khả dụng
        '429':
          description: Vượt hạn mức replay
        '503':
          description: Replay service tạm không sẵn sàng
~~~

Đây là **trích đoạn giáo dục**, chưa có toàn bộ replay job/status schemas, Problem Details, chữ ký webhook, snapshot marker, watermark, quota, cancellation hay security scopes. API thực tế cần mô tả thêm những hành vi ngoài schema:

- Event ID có bất biến qua redelivery không?
- Sequence liên tục trong scope nào; có thể đến sai thứ tự không?
- Retry và acknowledgment có nghĩa gì?
- Retention bao lâu; khi cursor hết hạn thì resync thế nào?
- Event schema mới, event type chưa biết được xử lý ra sao?
- Snapshot + delta có bảo đảm không mất cập nhật không?
- Replay completed có nghĩa đã **gửi**, đã **ack** hay đã **đối soát**?
- Khi mất kết nối giữa các bước, client có thể tiếp tục từ checkpoint nào?

**OpenAPI mô tả interface, không tự chứng minh business correctness hoặc khả năng phục hồi khi mất event.**

## 35. Metrics cho quá trình giao, phát lại và đối soát

Một hệ thống cần theo dõi cả đường truyền thông báo và kết quả dữ liệu:

| Metric | Câu hỏi có thể trả lời |
| --- | --- |
| `outbox_unpublished_age` | Event nguồn bị kẹt trước publish không? |
| `event_retention_margin` | Checkpoint sắp hết thời gian replay không? |
| `webhook_delivery_attempts` | Một event thường phải gửi mấy lần? |
| `webhook_ack_latency` | Receiver có phản hồi trong timeout không? |
| `webhook_delivery_failures` | Subscription nào thường xuyên không nhận? |
| `dead_letter_queue_size` | Bao nhiêu event cần xử lý ngoài retry tự động? |
| `inbox_pending_age` | Receiver ack nhưng chưa áp nghiệp vụ bao lâu? |
| `inbox_duplicate_detected` | Có nhiều replay hoặc lặp do network không? |
| `sequence_gap_detected` | Có gap trong scope nguồn bảo đảm không? |
| `change_feed_checkpoint_lag` | Consumer tụt bao xa sau watermark nguồn? |
| `replay_jobs_active/failed` | Backfill có quá tải hoặc lỗi không? |
| `reconciliation_mismatches` | Bao nhiêu resource còn sai lệch? |
| `snapshot_resync_duration` | Full resync tiêu tốn bao lâu? |
| `side_effect_duplicate_prevented` | Unique keys đã chặn bao nhiêu effect lặp? |
| `signature_validation_failures` | Lỗi credential/secret hoặc tấn công? |

### Alert trước khi replay window hết

Nếu event retention là 7 ngày và checkpoint đã trễ gần 6 ngày, cần cảnh báo sớm để chạy catch-up trước khi cursor hết hạn. Đây là **con số minh họa**, không phải chính sách tiêu chuẩn.

### Đừng gộp ba trạng thái thành một dashboard xanh

- Delivery ack rate tốt không có nghĩa inbox đã xử lý.
- Inbox applied không có nghĩa state hội tụ nếu event trước đó đã mất.
- Reconciliation success rate phải dựa trên **scope, version và nguồn có thẩm quyền** đã được xác định.

Log/metrics không nên lưu bearer token, webhook secret, signed URL hay toàn bộ payload chứa PII không cần thiết. Hạn chế cardinality và quyền truy cập audit phù hợp.

## 36. Ma trận kiểm thử đầy đủ cho phục hồi

| Tình huống | Gây lỗi ở đâu | Kỳ vọng kiểm chứng |
| --- | --- | --- |
| DB commit trước publish | Crash backend | Outbox vẫn có event được phát sau |
| Publisher crash sau publish | Đánh dấu outbox chậm | Có thể phát trùng, consumer xử lý an toàn |
| Sender crash trước HTTP | Queue còn pending | Giao lại sau khi khởi động |
| Receiver ack trước lưu | Crash trước inbox commit | Không được thiết kế như vậy |
| Inbox commit nhưng 2xx mất | Network cắt response | Redelivery không tạo effect trùng |
| Worker crash sau effect | Trước đánh dấu inbox applied | Transaction/idempotency tránh nhân đôi |
| HTTP 429 | Receiver limit | Sender giảm tốc và xét Retry-After |
| HTTP 503/504 | Receiver/route không đáp ứng | Retry có hạn; outcome có thể chưa chắc |
| HTTP 400 schema sai | Poison payload | Không retry vô hạn, đưa DLQ/repair |
| Signature không đúng | Giả mạo request | Không ghi inbox hay áp event |
| Timestamp event cũ nhưng delivery ký mới | Redelivery hợp lệ | Xác thực attempt theo contract |
| Event được gửi hai lần | Cùng event ID | Consumer chỉ áp một business effect |
| Event order v13 tới trước v12 | Out-of-order | Không hạ version từ 13 về 12 |
| Gap trong sequence liên tục | Nhận 415 sau 412 | Detect và replay/catch-up |
| Sequence scope khác nhau | Hai tenants/partitions | Không đo gap sai giữa scopes |
| Change feed page lặp event | Overlap/pagination | Dedup an toàn, checkpoint đúng |
| Checkpoint ghi trước effect | Crash sau checkpoint | Test phát hiện mất event; thiết kế sửa |
| Cursor hết hạn | Tắt consumer quá retention | Lỗi contract và full resync |
| Snapshot đọc giữa lúc ghi | Dữ liệu thay đổi liên tục | Marker + delta không bỏ sót |
| Replica chậm | Webhook v13, GET v12 | Không ghi đè version mới |
| Xóa resource | Snapshot không thấy record | Tombstone/authoritative deletion handling |
| Replay event lịch sử | Original event ID giữ nguyên | Không tái thực hiện giao dịch nguồn |
| Replay quá lớn | 100.000 events | Rate/quota/fairness và job progress |
| Replay job có failures | 2/99 deliveries lỗi | Counters phản ánh thật |
| Hai replay requests cùng key | Concurrent POST | Không tạo trùng job ngoài contract |
| DLQ poison event | Payload không hợp lệ | Không chặn toàn stream; có redrive |
| Receiver offline sáu giờ | Toàn bộ callback 503 | Checkpoint + replay + reconciliation |
| Live event trong lúc backfill | v13 tới trước v12 | Version guard và convergence |
| Caller tenant A đọc tenant B | Event feed/subscription | `403/404`, không lộ metadata |
| Cursor của tenant B dùng tại A | Tráo continuation token | Bị từ chối do binding |
| Token bị thu hồi trước replay | Quyền thay đổi | Không phát dữ liệu trái quyền hiện tại |
| Webhook signature rotation | Secret cũ/mới giao thoa | Chấp nhận theo rollover policy |
| Quota polling/status | Client hỏi quá nhiều | `429` và backoff |
| API status trả lỗi HTML | Gateway/WAF tạo response | Client fallback an toàn |
| Retention xóa tombstone quá sớm | Old resource đã delete | Phát hiện gap và resync strategy |
| Event schema version mới | Consumer cũ | Backward-compatible handling hoặc DLQ |
| Incident kết thúc | Queue đã rỗng | Chỉ đóng sau reconciliation evidence |

### Test sâu nhất là “giao thành công nhưng dữ liệu vẫn sai”

Một test chỉ assert webhook `204` là chưa đủ. Cần tạo failure **sau khi ack** nhưng **trước khi consumer áp nghiệp vụ**, rồi phục hồi inbox, kiểm tra resource version, unique transaction reference và checkpoint. Hệ thống phải hội tụ dù sender không tự gửi lại nữa.

### Test replay không tái khởi tạo nghiệp vụ

Replay `order.paid` không được tạo thanh toán mới trong source. Nếu callback làm ERP ghi sổ, business reference phải bảo vệ khỏi ghi trùng.

## 37. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Webhook đến chắc chắn một lần” | Network/timeout gây lặp | At-least-once + dedup |
| “HTTP 204 nghĩa ERP đã cập nhật” | Có thể mới commit inbox | Phân biệt acceptance và effect |
| “Retry sẽ phục hồi mọi event” | Event có thể chưa ghi hoặc hết retention | Outbox + replay + reconciliation |
| “Event ID và delivery ID là một” | Mỗi attempt có thể có ID mới | Ổn định identity event |
| “Chỉ cần lưu event ID trong memory” | Restart mất dedup state | Durable inbox + TTL đúng |
| “Outbox cho exactly-once” | Publisher có thể publish lặp | Consumer idempotency |
| “Chỉ cần tăng retry attempts” | Có thể làm quá tải receiver | Backoff, cap, DLQ |
| “Mọi 4xx đều nên retry” | Có lỗi cấu hình vĩnh viễn | Phân loại lỗi theo contract |
| “Nhận sau nghĩa mới hơn” | HTTP delivery có thể đảo thứ tự | Version guard |
| “Timestamp là global sequence” | Clock skew và concurrency | Sequence/version scope rõ |
| “Thiếu số sequence chắc chắn mất event” | Stream có thể sparse/filtered | Dựa vào guarantee nguồn |
| “Cursor là số offset” | Dataset đang thay đổi | Opaque cursor + consistency |
| “Đọc snapshot xong rồi lấy cursor là đủ” | Thay đổi giữa hai bước bị lọt | Marker + delta từ mốc đúng |
| “Replay chính là tạo lại thanh toán” | Dẫn tới duplicate side effects | Chỉ redeliver event |
| “Cursor hết hạn vẫn có thể replay” | Event đã được xóa | Full resync/change feed khác |
| “Snapshot liệt kê hiện tại bao gồm deletion” | Record bị xóa biến mất | Tombstones hoặc scope-complete snapshot |
| “Webhook chữ ký cũ phải luôn còn hợp lệ” | Replay cần attempt mới | Ký lại, giữ event identity |
| “Chỉ cần biết subscription ID để replay” | BOLA và lộ dữ liệu | Object-level authorization |
| “DLQ là đã xử lý” | Event còn chờ khắc phục | Runbook và redrive |
| “Replay completed nghĩa mọi receiver đã xử lý” | Chỉ có thể biết delivery ack | Outcome counters và đối soát |
| “Queue trống nghĩa dữ liệu khớp” | Có thể thiếu event lịch sử | State reconciliation |
| “Tăng tốc replay là phục hồi nhanh hơn” | Có thể tạo retry storm | Quota/concurrency/fairness |
| “Dữ liệu lịch sử không cần phân quyền” | Có thể chứa PII/tenant khác | Retention, field-level auth |

## 38. Checklist thiết kế một API có thể phục hồi

- [ ] Source state transition có durable event creation (outbox/CDC hoặc bảo đảm tương đương).
- [ ] Event ID ổn định; delivery attempt ID tách khỏi identity event.
- [ ] Có schema version, resource ref, version và scope của event.
- [ ] Provider công bố delivery semantics, retry window, status và acknowledgment.
- [ ] HTTP callback giới hạn timeout, body, retry, backoff và jitter.
- [ ] Receiver xác thực signature theo raw bytes/secret đúng subscription.
- [ ] Replay attempt được ký lại với timestamp hợp lệ mà giữ event ID gốc.
- [ ] Receiver commit durable inbox trước 2xx nếu contract hứa đã nhận bền vững.
- [ ] Unique dedup bảo vệ concurrent redeliveries.
- [ ] Business effects có idempotency/transaction, kể cả crash sau commit.
- [ ] Consumer có retry nội bộ, DLQ, redrive và error tracking.
- [ ] Checkpoint chỉ nâng sau khi dữ liệu tương ứng đã xử lý bền vững.
- [ ] Sequence/cursor/watermark có phạm vi và mức bảo đảm rõ.
- [ ] Consumer xử lý event sai thứ tự, duplicate và version cũ.
- [ ] Có API truy vấn trạng thái authoritative theo resource/tenant.
- [ ] Có change feed/cursor hoặc con đường resync khi webhook thiếu.
- [ ] Snapshot và delta có marker nhất quán hoặc giới hạn sai lệch công bố rõ.
- [ ] Có tombstone/deletion handling khi resource bị xóa.
- [ ] Replay API có range, idempotency, job status, quota và audit.
- [ ] Khi cursor hết hạn, API cung cấp lỗi và hướng full resync.
- [ ] Live delivery và replay/backfill không làm state quay ngược.
- [ ] Subscription, cursor, event, status và result được phân quyền tenant.
- [ ] Log, DLQ và replay history có bảo vệ dữ liệu cá nhân và retention.
- [ ] Không coi HTTP 2xx là business effect nếu contract chỉ là acceptance.
- [ ] Observability tách outbox lag, delivery ack, inbox lag và reconciliation mismatch.
- [ ] Có cảnh báo trước khi checkpoint vượt retention window.
- [ ] Có contract tests cho lost response, crash, gap, out-of-order và recovery.
- [ ] Có runbook phục hồi outage dài, retry storm và DLQ poison.
- [ ] Tuyên bố hoàn tất dựa trên evidence đối soát theo phạm vi, không chỉ queue rỗng.

## 39. Tự luyện theo tình huống

**Tình huống A — Crash sau commit.** Orders đã đổi `status=paid` nhưng process chết trước khi gửi webhook. Chỉ bật HTTP retry có đủ không?

**Gợi ý:** Không. Không có delivery để retry. Cần transactional outbox, CDC đáng tin hoặc con đường phát hiện state change.

**Tình huống B — Callback trả 204 rồi chết.** Receiver ack thành công, nhưng chưa ghi event vào database. Provider không retry. Thiết kế sai ở đâu?

**Gợi ý:** Ack trước durable inbox. Nếu contract nói đã nhận bền vững, commit inbox phải xảy ra trước 2xx.

**Tình huống C — Response 204 bị mất.** Receiver đã commit inbox, sender timeout và gửi event lại. Làm sao tránh xử lý trùng?

**Gợi ý:** Unique event identity trong inbox và idempotent business handler.

**Tình huống D — Delivery ID đổi.** Cùng `evt_00121` được gửi qua `del_01` và `del_02`. Dùng delivery ID làm dedup key có đúng không?

**Gợi ý:** Không nếu delivery ID thay theo attempt; cần event identity hoặc khóa nghiệp vụ gốc.

**Tình huống E — Sai thứ tự.** Receiver thấy `order.cancelled v13` trước `order.paid v12`. Nên áp trạng thái nào cuối?

**Gợi ý:** Theo resource version và state machine, không để v12 ghi đè v13.

**Tình huống F — Gap từ 412 sang 415.** Có thể khẳng định thiếu 413/414 không?

**Gợi ý:** Chỉ nếu provider bảo đảm sequence liên tục trong đúng scope; nếu ID sparse hoặc filtered thì không đủ cơ sở.

**Tình huống G — Checkpoint quá sớm.** Consumer lưu cursor trang tiếp theo rồi crash ở event thứ 90/100. Rủi ro?

**Gợi ý:** Bỏ 11 event. Phải commit effect/inbox trước khi nâng checkpoint hoặc chấp nhận replay có dedup.

**Tình huống H — Cursor hết hạn.** Partner offline 10 ngày, replay retention 7 ngày. Có thể gọi replay endpoint để lấy đầy đủ mọi event không?

**Gợi ý:** Không. Cần snapshot/full resync và delta catch-up, với giới hạn lịch sử được công bố.

**Tình huống I — Xóa resource.** Source đã delete `ord_100`, snapshot hiện tại không có nó. Làm sao ERP biết cần loại record?

**Gợi ý:** Tombstone/change feed hoặc so snapshot scope-complete theo marker đáng tin, không suy chỉ từ một trang rỗng.

**Tình huống J — Snapshot race.** Client đọc snapshot nhiều trang, rồi mới lấy cursor hiện tại. Vì sao có thể mất cập nhật?

**Gợi ý:** Một thay đổi phát sinh giữa quá trình đọc snapshot và lúc lấy cursor có thể không thuộc cả hai; cần marker + delta tương ứng.

**Tình huống K — Signature của event cũ.** Event xảy ra tuần trước nhưng replay được ký lại hôm nay. Receiver có nên từ chối chỉ vì `occurredAt` cũ?

**Gợi ý:** Không nếu replay hợp lệ theo contract; kiểm tra freshness của delivery signature riêng với event business time.

**Tình huống L — HTTP 204 nhưng ERP vẫn sai.** Sender thấy toàn bộ callback được ack. Có thể đóng incident chưa?

**Gợi ý:** Chưa. Cần xử lý inbox pending/DLQ và đối soát business state.

**Tình huống M — Replay hàng trăm nghìn events.** Bật replay không giới hạn và sender làm receiver quá tải lần nữa. Nên sửa?

**Gợi ý:** Có rate/concurrency cap, backoff, priority tách live/backfill, theo dõi lag và retry.

**Tình huống N — Hai tenant.** Caller org_a yêu cầu replay subscription org_b bằng cách đoán ID. Endpoint cần làm gì?

**Gợi ý:** Object-level authorization theo tenant/subscription; không tiết lộ payload hoặc metadata org_b.

**Tình huống O — Poison message.** Một event không thể parse do schema version mới. Hệ thống retry vô hạn và chặn mọi event sau nó. Giải pháp?

**Gợi ý:** Phân loại lỗi, DLQ, schema migration/repair, cách skip/quarantine có audit và checkpoint policy.

**Tình huống P — Replay completed.** API báo replay job completed nhưng chỉ 97/99 webhook được ack. Có mâu thuẫn không?

**Gợi ý:** Phụ thuộc định nghĩa completed. Nếu completed nghĩa workflow gửi lại kết thúc, phải báo 2 failures rõ; không được ngầm hiểu 99 event đã xử lý thành công.

**Tình huống Q — Snapshot bị replica chậm.** Webhook cho biết order v13, GET replica trả v12. Có nên viết v12 vào ERP?

**Gợi ý:** Không hạ version; retry theo budget hoặc đọc nguồn nhất quán được hỗ trợ.

**Tình huống R — Khoản tiền ghi hai lần.** Webhook `order.paid` được retry, consumer mỗi lần cộng số tiền vào ledger. Làm sao sửa?

**Gợi ý:** Unique payment/source transaction ID, transaction/idempotency và reconciliation. Chỉ dedup HTTP attempt chưa đủ nếu side effect có thể retry sau crash.

## Ghi nhớ

**Cơ chế phát lại không phải bản sao của giao dịch nghiệp vụ.** Event có danh tính riêng với delivery attempt; replay gửi lại thông báo đã lưu, còn **reconciliation** đọc trạng thái và lịch sử thay đổi từ nguồn có thẩm quyền để phát hiện chênh lệch.

Muốn phục hồi khi bỏ lỡ webhook, cần phối hợp **transactional outbox, durable inbox, idempotent business effects, retry/backoff có giới hạn, dead-letter, resource version và checkpoint an toàn**. Khi event sai thứ tự hoặc đã hết hạn lưu, cần **change feed, tombstone, snapshot marker, delta catch-up** và đối soát theo scope/tenant thay vì tự tái tạo event bằng suy đoán.

HTTP `2xx` chỉ có nghĩa acknowledgment theo hợp đồng; `202` chỉ chấp nhận replay job; `504` hoặc mất response không chứng minh receiver chưa commit. Đừng tuyên bố phục hồi hoàn tất khi mới có queue rỗng: hãy kiểm chứng **trạng thái nghiệp vụ đã hội tụ**, biết rõ giới hạn retention và giữ bằng chứng vận hành được phân quyền. Một API tích hợp tốt không chỉ gửi thông báo nhanh, mà còn cho đối tác **khôi phục đúng khi thông báo thất lạc**.
