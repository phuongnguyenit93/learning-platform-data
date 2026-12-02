# Thiết kế xử lý lặp an toàn cho tác vụ có tác dụng phụ

> **Phạm vi bài học:** Hàng đợi và tác vụ nền (Queues & Background Jobs) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn thiết kế worker có thể nhận lại cùng một message hoặc job nhiều lần mà không tạo thêm giao dịch, cập nhật dữ liệu, email, webhook hay side effect ngoài dự kiến. Trọng tâm là idempotency, deduplication, transaction boundary, retry, outbox/inbox, xử lý đồng thời và khả năng vận hành an toàn khi rollout hoặc rollback worker trên Kubernetes/cloud.

## 1. Vì sao một tác vụ có thể được chạy nhiều lần?

Trong hệ thống hàng đợi, việc một message được giao nhiều lần là tình huống bình thường. Broker, worker hoặc mạng có thể gặp lỗi ở nhiều thời điểm khác nhau:

- Worker nhận message nhưng process bị kill trước khi acknowledge.
- Worker đã commit database nhưng mất kết nối trước khi gửi ACK.
- Broker không nhận được ACK và giao lại message sau visibility timeout.
- Consumer timeout khi gọi dịch vụ ngoài, nhưng dịch vụ ngoài đã thực hiện giao dịch.
- Worker restart trong lúc xử lý batch.
- Operator replay message từ dead-letter queue (DLQ).
- Job scheduler khởi chạy lại một lần chạy bị đánh dấu thất bại.
- Hai worker cùng nhận một công việc do lease hết hạn hoặc consumer rebalance.
- Producer retry publish vì không nhận được xác nhận từ broker.

Ví dụ worker xử lý thanh toán:

~~~text
Queue
  |
  v
Worker nhận message payment-100
  |
  v
Gọi Payment Provider -> Capture thành công
  |
  v
Worker bị crash trước khi ACK
  |
  v
Broker giao lại payment-100
  |
  v
Worker mới gọi Capture lần nữa
~~~

Nếu lần giao lại tạo một lần capture thứ hai, khách hàng có thể bị trừ tiền hai lần dù producer chỉ gửi một yêu cầu hợp lệ.

Vấn đề không nằm ở việc broker giao message nhiều lần; vấn đề nằm ở việc handler không chịu được lần thực thi lặp. Hệ thống cần giả định rằng cùng một logical operation có thể được thực hiện lại sau timeout, retry, restart hoặc replay.

**Idempotency** là thuộc tính giúp việc thực hiện cùng một thao tác nhiều lần tạo ra cùng một trạng thái nghiệp vụ như thực hiện một lần, trong phạm vi và thời hạn được định nghĩa.

Không phải mọi side effect đều tự nhiên có tính idempotent. Gửi email, cộng tiền, tạo shipment, phát hành voucher và gọi webhook thường có thể tạo kết quả mới mỗi lần gọi. Worker phải bổ sung cơ chế bảo vệ trước khi thực hiện chúng.

## 2. Phân biệt delivery, execution và business operation

Một lỗi thiết kế phổ biến là dùng message delivery làm định danh cho hành động nghiệp vụ. Ba khái niệm này khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Delivery attempt** | Một lần broker giao message cho consumer | Message được giao lần thứ 1, 2 hoặc 3 |
| **Execution attempt** | Một lần process bắt đầu chạy handler | Worker restart và chạy lại handler |
| **Logical operation** | Hành động nghiệp vụ cần xảy ra một lần theo quy tắc | Capture khoản thanh toán cho order O-100 |
| **Message ID** | Định danh message trong broker/event envelope | evt-abc |
| **Idempotency key** | Khóa ổn định cho logical operation | capture:order-O-100 |
| **Business key** | Khóa định danh đối tượng nghiệp vụ | orderId, invoiceId, shipmentId |

Một logical operation có thể có nhiều message hoặc delivery attempt. Ví dụ producer gửi lại cùng lệnh capture sau khi publish timeout; hai message có thể có Message ID khác nhau nhưng vẫn đại diện cho cùng một khoản capture. Nếu chỉ deduplicate theo Message ID, hệ thống vẫn có thể capture hai lần.

Ngược lại, một event có thể được xử lý bởi nhiều handler độc lập. Không nên dùng một khóa toàn cục khiến handler gửi email bị chặn vì handler cập nhật analytics đã xử lý cùng event.

Cần xác định idempotency key theo **phạm vi tác động nghiệp vụ**: tenant, loại thao tác, đối tượng và logical operation. Ví dụ:

~~~text
tenant-42:payment-capture:order-100
tenant-42:invoice-issue:invoice-100
tenant-42:shipment-create:order-100
~~~

Khóa phải ổn định qua retry, restart, queue redelivery và DLQ replay. Không sinh UUID mới mỗi lần worker bắt đầu xử lý; như vậy mỗi lần thử sẽ bị coi là một thao tác khác.

## 3. Idempotency khác với deduplication như thế nào?

Hai cơ chế thường được dùng cùng nhau nhưng không hoàn toàn giống nhau.

**Deduplication** nhận diện và bỏ qua một message hoặc request đã được thấy trước đó. Nó thường dựa trên message ID, event ID hoặc idempotency key đã lưu.

**Idempotency** bảo đảm trạng thái nghiệp vụ sau nhiều lần thực hiện cùng logical operation tương đương với trạng thái sau một lần thực hiện. Cách đạt được có thể là deduplicate, dùng unique constraint, cập nhật trạng thái có điều kiện, transaction hoặc idempotency ở dịch vụ ngoài.

Ví dụ:

- Deduplicate message ID ngăn broker delivery cùng message hai lần.
- Unique constraint trên order_id + operation_type ngăn tạo hai capture record cho cùng đơn.
- Conditional update chỉ chuyển shipment từ CREATED sang DISPATCHED một lần.
- Payment provider nhận cùng idempotency key và trả lại kết quả capture trước đó thay vì capture mới.

Deduplication chỉ ở memory của worker không đủ bền vững. Nếu process restart hoặc chạy trên Pod khác, thông tin đã xử lý biến mất. Cần lưu dấu vết ở một kho bền vững và có ràng buộc đồng thời.

## 4. Xác định idempotency key đúng phạm vi

### 4.1. Khóa phải đại diện cho ý định nghiệp vụ

Ví dụ với thao tác capture:

- Không dùng delivery count.
- Không dùng timestamp hiện tại.
- Không dùng random UUID sinh trong handler.
- Không dùng message ID nếu producer có thể tạo message mới cho cùng ý định.
- Dùng order ID + loại capture + installment/attempt nghiệp vụ nếu một đơn có nhiều lần capture hợp lệ.

Ví dụ:

~~~text
capture:{tenantId}:{orderId}:{captureSequence}
~~~

Nếu một đơn chỉ được capture toàn bộ một lần, captureSequence có thể là giá trị cố định. Nếu hỗ trợ capture nhiều đợt, cần sequence hoặc business operation ID riêng cho từng đợt.

### 4.2. Phạm vi tenant và operation

Khóa cần được scope để tránh đụng nhau giữa khách hàng hoặc loại thao tác:

| Key | Rủi ro |
| --- | --- |
| order-100 | Có thể trùng giữa tenant hoặc giữa loại operation |
| payment:order-100 | Tốt hơn nhưng vẫn cần tenant nếu ID không global |
| tenant-42:payment-capture:order-100 | Scope rõ cho capture của tenant |
| tenant-42:payment-refund:order-100:refund-1 | Phân biệt refund hợp lệ với capture |

Nếu một API có thể thực hiện nhiều hành động trên cùng đối tượng, mỗi logical operation cần key riêng. Refund không được dùng chung key với capture; hai thao tác có ý nghĩa khác nhau.

### 4.3. Kiểm tra payload khi key bị dùng lại

Nếu cùng idempotency key được gửi với payload khác nhau, không được âm thầm trả kết quả cũ hoặc thực hiện payload mới. Lưu request hash hoặc các trường nghiệp vụ quan trọng để phát hiện key reuse sai.

Ví dụ:

- Lần đầu key K yêu cầu capture 100.000 VND.
- Lần sau key K yêu cầu capture 150.000 VND.
- Hệ thống phải trả conflict hoặc lỗi idempotency-key-reused, kèm reference của operation cũ.

Điều này ngăn lỗi client dùng lại key cho một giao dịch khác và giúp điều tra.

### 4.4. Thời hạn giữ khóa

Không xóa idempotency record quá sớm. Retention cần bao phủ:

- Thời hạn broker có thể redeliver.
- Retry window của producer/client.
- DLQ retention và thời gian operator có thể replay.
- Thời gian xử lý batch hoặc job có thể chạy lại.
- Thời hạn provider ngoài lưu idempotency key.
- Quy định audit và tranh chấp nghiệp vụ.

Với giao dịch tài chính, record nghiệp vụ và unique constraint thường cần giữ lâu hơn cache dedup tạm thời. TTL vài phút có thể phù hợp với request API ngắn hạn nhưng không đủ cho message có thể replay sau nhiều ngày.

## 5. Thiết kế trạng thái xử lý bền vững

Một worker không nên chỉ lưu cờ boolean processed=true nếu nghiệp vụ có nhiều giai đoạn. Cần mô hình trạng thái có thể phân biệt đang xử lý, thành công, thất bại có thể retry và kết quả chưa rõ.

Ví dụ bảng idempotency operation:

~~~sql
CREATE TABLE processed_operations (
  tenant_id        VARCHAR(80) NOT NULL,
  operation_type   VARCHAR(80) NOT NULL,
  idempotency_key  VARCHAR(200) NOT NULL,
  request_hash     VARCHAR(128) NOT NULL,
  status           VARCHAR(24) NOT NULL,
  result_reference VARCHAR(200),
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at     TIMESTAMPTZ,
  PRIMARY KEY (tenant_id, operation_type, idempotency_key)
);
~~~

Các trạng thái có thể gồm:

| Trạng thái | Ý nghĩa | Xử lý khi nhận lại |
| --- | --- | --- |
| **RECEIVED** | Đã ghi nhận logical operation | Tiếp tục claim/điều phối theo state machine |
| **IN_PROGRESS** | Một worker đang xử lý | Chờ, kiểm tra lease hoặc trả trạng thái đang xử lý |
| **SUCCEEDED** | Side effect và kết quả đã xác nhận | Trả kết quả đã lưu, không thực hiện lại |
| **FAILED_RETRYABLE** | Lỗi tạm thời, được phép thử lại | Retry theo policy |
| **FAILED_FINAL** | Lỗi nghiệp vụ/permanent | Không retry tự động; đưa vào xử lý |
| **UNKNOWN** | Không xác định side effect đã xảy ra hay chưa | Đối soát với hệ thống đích trước khi thử lại |
| **COMPENSATION_REQUIRED** | Cần thao tác bù | Chuyển sang workflow bù trừ có kiểm soát |

Không chuyển một operation từ SUCCEEDED về RECEIVED chỉ vì message được giao lại. Nếu kết quả đã hoàn tất, worker phải trả hoặc tái sử dụng kết quả cũ.

### 5.1. Claim operation bằng unique constraint

Không dùng quy trình “SELECT xem có chưa, nếu chưa thì INSERT” mà không có ràng buộc database. Hai worker có thể cùng SELECT thấy chưa tồn tại rồi cùng INSERT hoặc cùng thực hiện side effect.

Dùng primary key/unique constraint để database phân xử:

~~~sql
INSERT INTO processed_operations (
  tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (
  :tenant_id, :operation_type, :key, :request_hash, 'IN_PROGRESS'
)
ON CONFLICT DO NOTHING;
~~~

Sau đó đọc record đã tồn tại và quyết định theo trạng thái. Nếu insert không tạo row, worker phải kiểm tra request_hash, status và lease/owner. Không được mặc định conflict nghĩa là thành công.

### 5.2. Transaction boundary

Nếu side effect nằm trong cùng database, có thể đặt idempotency record, cập nhật business state và lưu kết quả trong một transaction:

~~~sql
BEGIN;

INSERT INTO processed_operations (
  tenant_id, operation_type, idempotency_key, request_hash, status
)
VALUES (:tenant, 'mark-order-paid', :key, :hash, 'IN_PROGRESS')
ON CONFLICT DO NOTHING;

-- Ứng dụng kiểm tra row có được claim và payload hash có khớp.

UPDATE orders
SET payment_status = 'PAID',
    updated_at = now()
WHERE tenant_id = :tenant
  AND order_id = :order_id
  AND payment_status = 'PENDING';

UPDATE processed_operations
SET status = 'SUCCEEDED',
    result_reference = :order_id,
    completed_at = now(),
    updated_at = now()
WHERE tenant_id = :tenant
  AND operation_type = 'mark-order-paid'
  AND idempotency_key = :key;

COMMIT;
~~~

Đây là pseudo-SQL minh họa; triển khai thực tế cần kiểm tra row count, xử lý conflict và bảo đảm transaction chỉ đánh dấu SUCCEEDED khi business update hợp lệ. Nếu transaction rollback, cả business update và idempotency state phải rollback cùng nhau.

Không đặt trạng thái SUCCEEDED trước khi side effect tương ứng đã được commit hoặc xác nhận.

## 6. Idempotency cho cập nhật database

### 6.1. Ưu tiên desired state thay vì increment lặp

Một lệnh đặt trạng thái thường dễ làm idempotent hơn lệnh tăng/giảm:

- Dễ kiểm soát: đặt shipment_status = DISPATCHED nếu hiện tại là READY.
- Nguy hiểm nếu retry: tăng inventory_reserved thêm 1 mỗi lần.
- Dễ kiểm soát: đặt invoice status = ISSUED với invoice_id duy nhất.
- Nguy hiểm nếu retry: cộng thêm 100.000 vào balance mà không có ledger reference.

Thay đổi state nên dùng điều kiện và business key:

~~~sql
UPDATE shipments
SET status = 'DISPATCHED',
    dispatched_at = COALESCE(dispatched_at, now())
WHERE shipment_id = :shipment_id
  AND status = 'READY';
~~~

Nếu update ảnh hưởng 0 row, cần đọc trạng thái hiện tại để phân biệt đã DISPATCHED trước đó, trạng thái không hợp lệ hoặc shipment không tồn tại. Không coi mọi trường hợp 0 row là success.

### 6.2. Ledger cho thao tác cộng/trừ

Với balance hoặc inventory, lưu từng movement có operation ID duy nhất thay vì chỉ cập nhật số dư không có lịch sử:

~~~sql
CREATE TABLE inventory_movements (
  operation_id VARCHAR(200) PRIMARY KEY,
  sku          VARCHAR(100) NOT NULL,
  quantity     INTEGER NOT NULL,
  movement_type VARCHAR(24) NOT NULL,
  created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

Worker insert movement theo operation_id. Nếu retry cùng operation, unique constraint ngăn tạo movement thứ hai. Cập nhật balance và insert ledger cần nằm trong cùng transaction hoặc dùng mô hình ledger làm nguồn sự thật và tính balance từ ledger.

### 6.3. Unique constraint là lớp bảo vệ cuối

Application check giúp tạo thông điệp lỗi rõ ràng, nhưng unique constraint/transaction là lớp phân xử cuối khi có race giữa nhiều worker. Không dựa vào một mutex trong process vì nhiều Pod có thể chạy cùng lúc.

## 7. Side effect bên ngoài và timeout không rõ kết quả

Database transaction không thể bao trùm một payment provider, email service hoặc webhook endpoint bên ngoài theo cách thông thường. Đây là điểm khó nhất của idempotency.

### 7.1. Timeout không chứng minh request thất bại

Ví dụ worker gửi yêu cầu capture:

1. Provider nhận request và capture thành công.
2. Response bị mất trên mạng.
3. Worker timeout.
4. Worker không biết provider đã capture hay chưa.

Nếu worker gửi request mới với key khác, có thể capture lần hai. Nếu không retry, giao dịch có thể bị bỏ sót nếu provider thực sự chưa xử lý.

Đây là trạng thái **UNKNOWN**. Cần đối soát bằng provider reference, idempotency key hoặc truy vấn trạng thái trước khi quyết định thử lại.

### 7.2. Dùng idempotency key của provider

Nếu dịch vụ ngoài hỗ trợ idempotency key, truyền cùng một key cho mọi lần retry của cùng logical operation:

~~~text
Local operation key:
  tenant-42:payment-capture:order-100

Provider request:
  Idempotency-Key: tenant-42:payment-capture:order-100
  amount: 125000
  currency: VND
~~~

Provider cần cam kết semantics và thời hạn lưu key. Một số provider chỉ giữ key trong một khoảng thời gian; retry sau khi hết TTL có thể tạo giao dịch mới. Phải căn chỉnh retention ở worker với retention của provider và có quy trình query/reconciliation sau thời hạn đó.

### 7.3. Nếu provider không hỗ trợ idempotency

Có thể giảm rủi ro bằng:

- Gửi merchant reference duy nhất và tra cứu trước khi retry.
- Dùng adapter/gateway nội bộ lưu operation state.
- Đối soát theo transaction reference và amount.
- Chuyển trạng thái timeout thành UNKNOWN và yêu cầu reconcile.
- Chặn retry tự động khi không thể xác minh.
- Dùng compensation/refund nếu phát hiện giao dịch trùng.

Tuy nhiên, nếu provider không hỗ trợ idempotency hoặc tra cứu đáng tin cậy, không thể bảo đảm tuyệt đối không có duplicate side effect chỉ bằng transaction local. Phải công khai giới hạn này trong thiết kế và quy trình vận hành.

### 7.4. Email, SMS và webhook

Các side effect này cũng cần key hoặc cơ chế dedup riêng:

- Email receipt: key theo order + loại email + recipient/version.
- SMS OTP: key theo challenge ID; không dùng cùng key cho lần phát hành OTP mới hợp lệ.
- Webhook: event ID ổn định và receiver deduplicate.
- Shipment create: key theo order + shipment sequence.
- Provisioning: resource request ID ổn định.

Không dùng một key chung cho mọi notification của cùng user; người dùng có thể cần nhận nhiều thông báo khác nhau.

## 8. Transactional Outbox và Inbox Pattern

### 8.1. Vấn đề dual-write giữa database và broker

Giả sử worker cập nhật order thành PAID rồi publish event OrderPaid:

~~~text
DB commit thành công
       |
       v
Process crash trước publish
       |
       v
Order đã PAID nhưng không có event
~~~

Nếu publish trước rồi DB rollback, consumer có thể nhận event cho một thay đổi chưa commit. Hai thao tác ở hai hệ thống không tự atomic với nhau.

### 8.2. Transactional Outbox

Ghi business state và outbox record trong cùng transaction database:

~~~sql
BEGIN;

UPDATE orders
SET payment_status = 'PAID'
WHERE order_id = :order_id
  AND payment_status = 'PENDING';

INSERT INTO outbox_events (
  event_id, aggregate_id, event_type, payload, created_at
)
VALUES (
  :event_id, :order_id, 'OrderPaid', :payload, now()
)
ON CONFLICT (event_id) DO NOTHING;

COMMIT;
~~~

Publisher nền đọc outbox và gửi event tới broker. Sau khi broker xác nhận, publisher đánh dấu record đã publish. Nếu publisher crash sau publish nhưng trước khi đánh dấu, nó có thể publish lại; vì vậy event_id phải ổn định và consumer cần idempotent.

Outbox giải quyết tính nhất quán giữa business transaction và ý định phát event. Nó không tự bảo đảm broker chỉ nhận một bản duy nhất.

### 8.3. Inbox ở consumer

Consumer lưu event ID đã xử lý trong cùng transaction với business update:

~~~sql
BEGIN;

INSERT INTO inbox_events (consumer_name, event_id, received_at)
VALUES ('billing-worker', :event_id, now())
ON CONFLICT DO NOTHING;

-- Chỉ tiếp tục business update nếu inbox row mới được tạo.
-- Nếu event đã có, bỏ qua side effect và trả kết quả đã xử lý.

COMMIT;
~~~

Inbox key cần gồm consumer identity vì nhiều consumer độc lập có thể cùng xử lý một event cho các mục đích khác nhau. Nếu chỉ dùng event_id toàn cục trong một bảng shared, consumer đầu tiên có thể vô tình chặn consumer khác.

### 8.4. Kết hợp Outbox + Inbox

~~~text
Producer transaction:
  Business state + Outbox row
              |
              v
        Outbox publisher
              |
              v
            Broker
              |
              v
          Consumer
              |
              v
  Inbox claim + Business update
       trong cùng transaction
              |
              v
             ACK
~~~

Mô hình này tạo nền tảng cho xử lý at-least-once an toàn. Cần thêm ordering, retry, retention và monitoring phù hợp với nghiệp vụ.

## 9. Thứ tự ACK, commit và retry

### 9.1. Commit trước ACK

Một thứ tự thường dùng:

1. Nhận message.
2. Validate schema và business precondition.
3. Claim idempotency key.
4. Thực hiện side effect hoặc ghi outbox.
5. Commit kết quả bền vững.
6. ACK message.

Nếu ACK trước commit, process có thể crash sau ACK nhưng trước khi lưu kết quả; broker không giao lại và tác vụ bị mất.

Nếu commit xong nhưng crash trước ACK, broker giao lại; idempotency phải nhận diện operation đã hoàn tất và bỏ qua side effect lặp.

### 9.2. Ack sau khi external side effect được xác nhận

Với payment provider, không ACK chỉ vì request đã gửi. Cần lưu trạng thái operation và provider reference. Nếu response timeout, ghi UNKNOWN và đưa vào reconciliation thay vì đánh dấu thất bại chắc chắn.

### 9.3. Retry theo loại lỗi

| Loại lỗi | Ví dụ | Chính sách |
| --- | --- | --- |
| Transient | Network reset, 429, 503, DB deadlock | Retry có backoff/jitter và giới hạn |
| Permanent | Payload sai schema, thiếu field bắt buộc | Không retry tự động; DLQ/quarantine |
| Business rejection | Insufficient funds, order cancelled | Ghi kết quả nghiệp vụ; không retry như lỗi hạ tầng |
| Unknown outcome | Provider timeout sau khi gửi request | Query/reconcile bằng operation key trước retry |
| Dependency unavailable | DB/identity/provider outage | Pause hoặc retry có kiểm soát, bảo vệ dependency |
| Duplicate | Operation đã SUCCEEDED | Trả kết quả cũ và ACK |

Không retry lỗi validation hoặc lỗi nghiệp vụ vĩnh viễn theo cùng lịch với lỗi mạng. Retry không có giới hạn có thể làm tăng tải và kéo dài poison message.

### 9.4. Exponential backoff và jitter

Một lịch retry có thể tăng khoảng chờ theo cấp số nhân và thêm jitter:

~~~text
delay = min(maxDelay, baseDelay * 2^attempt) + randomJitter
~~~

Ví dụ baseDelay 1 giây, maxDelay 5 phút, tối đa 8 lần thử. Giá trị thực tế cần theo timeout, SLA, rate limit và khả năng phục hồi của dependency.

Jitter tránh việc hàng nghìn worker retry cùng thời điểm sau một outage. Cần giới hạn tổng thời gian retry và có circuit breaker/rate limit để bảo vệ downstream.

## 10. Xử lý đồng thời và lease hết hạn

Idempotency phải an toàn khi hai worker xử lý cùng logical operation cùng lúc.

### 10.1. Unique constraint và row lock

- Dùng unique key ở database để chỉ một worker claim được operation.
- Dùng row lock hoặc conditional update khi chuyển trạng thái.
- Transaction phải kiểm tra số row bị ảnh hưởng.
- Worker thua race đọc trạng thái đã lưu và không thực hiện side effect.
- Không dựa vào in-memory lock giữa các Pod.

### 10.2. Lease và fencing token

Với job dài, có thể dùng lease để worker sở hữu operation trong một khoảng thời gian. Nếu worker chết, lease hết hạn để worker khác tiếp tục.

Nhưng lease hết hạn không chứng minh worker cũ đã dừng. Worker cũ có thể bị pause lâu rồi thức dậy và tiếp tục side effect. Dùng fencing token tăng dần hoặc version để storage/provider từ chối thao tác từ owner cũ.

Ví dụ:

~~~text
Worker A claim operation, fencing token = 41
Worker A bị pause, lease hết hạn
Worker B claim lại, fencing token = 42
Worker B hoàn tất
Worker A thức dậy và gửi write với token 41
Storage từ chối token cũ
~~~

Nếu downstream không hỗ trợ fencing, phải bảo vệ ở database bằng conditional update/version và idempotency key của logical operation.

### 10.3. Concurrency limit và partitioning

Với cùng một aggregate/order, có thể partition message theo business key để giảm xử lý đồng thời. Nhưng partitioning không thay thế unique constraint vì rebalancing, retry hoặc nhiều producer vẫn có thể tạo race.

Đặt concurrency limit theo dependency để worker không làm cạn connection pool hoặc quota khi backlog tăng.

## 11. DLQ, replay và retention

DLQ là nơi lưu message không thể xử lý sau chính sách retry hoặc cần điều tra. DLQ không phải nơi để xóa lỗi khỏi tầm nhìn.

Khi replay:

- Giữ nguyên logical operation key và event ID nếu replay cùng một ý định.
- Ghi replay batch ID và người thực hiện.
- Kiểm tra business state hiện tại trước khi chạy lại.
- Xác định message đã tạo side effect hay chưa.
- Không reset idempotency record một cách mù quáng.
- Chỉ reset/reprocess khi có quy trình repair được phê duyệt.
- Theo dõi duplicate suppression và kết quả replay.

Nếu operator tạo message mới cho cùng một operation nhưng đổi idempotency key, hệ thống có thể thực hiện side effect lần nữa. Nếu muốn thực hiện một hành động nghiệp vụ mới hợp lệ, tạo operation ID mới có chủ đích.

Retention của inbox/idempotency record phải dài ít nhất bằng khả năng replay tối đa. Nếu event được lưu 30 ngày và có thể replay trong 30 ngày, dedup record không nên hết hạn sau 24 giờ trừ khi có một nguồn ledger bền vững khác ngăn duplicate.

## 12. Kết hợp idempotency với rollout và rollback worker

Trong Rolling Update, Pod worker cũ và mới có thể cùng consume queue. Trong Canary, chỉ một tỷ lệ worker mới nhận một phần partition/message. Trong Blue-Green, hai pool worker có thể cùng tồn tại hoặc pool cũ được giữ để rollback.

Cần kiểm tra:

- Message schema v1/v2 tương thích trong mixed-version window.
- Idempotency key format ổn định giữa worker v1 và v2.
- Hai phiên bản dùng chung operation ledger hoặc dedup store.
- State machine không bị diễn giải khác giữa các phiên bản.
- Worker mới không tạo side effect mà worker cũ không thể đối soát.
- Consumer group/queue ownership không khiến hai pool cùng xử lý ngoài thiết kế.
- Retry/DLQ policy được version hóa và tương thích.

Ví dụ v2 đổi key từ orderId sang orderId + paymentAttempt. Nếu v1 và v2 cùng chạy, cùng một khoản capture có thể được xem là hai operation khác nhau. Thay đổi key format là một thay đổi contract; cần migration hoặc alias mapping trước khi rollout.

### 12.1. Rollback worker

Nếu worker v2 lỗi:

1. Dừng tăng tỷ lệ worker v2 hoặc ngừng nhận message mới.
2. Để worker v1 tiếp tục xử lý nếu payload/state tương thích.
3. Giữ operation ledger và inbox record; không xóa để “làm sạch”.
4. Kiểm tra message v2 đã phát hoặc đã xử lý.
5. Đối soát side effect và trạng thái UNKNOWN.
6. Rollback image hoặc forward fix theo compatibility matrix.
7. Chỉ replay message sau khi xác định logical operation chưa hoàn tất.

Rollback binary không hoàn tác email, payment, webhook hoặc record đã commit.

### 12.2. Queue migration

Khi đổi queue/topic hoặc consumer group:

- Xác định message đang nằm ở queue cũ.
- Chọn drain, dual-consume có dedup hoặc bridge/re-publish.
- Giữ event ID và idempotency key.
- Tránh hai consumer group cùng thực hiện side effect.
- Theo dõi offset, lag và DLQ.
- Chỉ xóa queue cũ sau khi drain và retention đã qua gate.

## 13. Ví dụ Kubernetes cho worker idempotent

### 13.1. Deployment worker

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-worker
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: payment-worker
  template:
    metadata:
      labels:
        app: payment-worker
        version: v2
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: worker
          image: registry.example.com/payment-worker:v2
          env:
            - name: MAX_CONCURRENCY
              value: "8"
            - name: ACK_AFTER_COMMIT
              value: "true"
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 1Gi
~~~

Các biến môi trường chỉ là minh họa cho ứng dụng. Worker phải thực sự triển khai ACK-after-commit, xử lý SIGTERM, dừng nhận message mới và hoàn tất/nhả lease cho công việc đang chạy. Kubernetes không tự làm handler idempotent.

### 13.2. Graceful shutdown

Khi Pod nhận SIGTERM:

1. Ngừng poll message mới.
2. Tiếp tục hoàn tất message đang xử lý trong giới hạn grace period.
3. Commit kết quả và ACK nếu thành công.
4. Nếu không thể hoàn tất, không ACK; để broker giao lại sau khi visibility/lease hết hạn.
5. Đóng connection và giải phóng lock/lease.
6. Không đánh dấu SUCCEEDED nếu external side effect chưa được xác nhận.

Nếu thời gian xử lý tối đa lớn hơn terminationGracePeriodSeconds, cần có checkpoint hoặc cơ chế gia hạn visibility/lease. Nếu không, Pod mới có thể nhận lại message trong khi Pod cũ vẫn đang xử lý.

### 13.3. Job chạy một lần

Với Kubernetes Job, completions=1 không tự bảo đảm code chỉ chạy một lần trong mọi failure scenario. Pod có thể được tạo lại sau lỗi, node mất kết nối hoặc trạng thái hoàn tất chưa được ghi nhận như dự kiến. Job xử lý dữ liệu có side effect vẫn cần idempotency key, checkpoint và unique constraint.

## 14. Quan sát và vận hành idempotency

Một hệ thống không thể kiểm chứng idempotency chỉ bằng việc nhìn worker đang Running. Cần telemetry theo logical operation và side effect.

| Metric/log | Ý nghĩa | Tín hiệu cần điều tra |
| --- | --- | --- |
| delivery_attempt_count | Số lần message được giao | Tăng bất thường |
| duplicate_suppressed_total | Số lần nhận lại đã được chặn | Tăng đột biến hoặc bằng 0 bất thường |
| idempotency_conflict_total | Key đã tồn tại hoặc payload hash mismatch | Key reuse sai hoặc producer bug |
| operation_unknown_total | Side effect chưa xác định kết quả | Cần reconciliation |
| operation_in_progress_age | Thời gian operation mắc ở IN_PROGRESS | Worker chết, lease hoặc lock lỗi |
| provider_duplicate_reference | Provider trả reference đã tồn tại | Retry đã được deduplicate ở downstream |
| retry_count / retry_delay | Hành vi retry | Retry storm hoặc dependency outage |
| dlq_depth | Message cần xử lý thủ công | Poison message hoặc schema mismatch |
| outbox_pending_age | Event chưa publish | Publisher lag hoặc broker outage |
| inbox_dedup_rate | Event đã xử lý trước đó | Redelivery/replay |
| business reconciliation mismatch | Dữ liệu nghiệp vụ lệch | Side effect hoặc transaction bị lặp/mất |

Log cần có operation key đã mask nếu chứa thông tin nhạy cảm, event ID, message ID, attempt, worker version, state transition và provider reference. Không ghi full payment token hoặc secret.

### 14.1. Alert theo business invariant

Không chỉ cảnh báo queue lag. Ví dụ:

- Một order có nhiều hơn một capture thành công.
- Một shipment có nhiều hơn một lệnh tạo.
- Một invoice có nhiều số hóa đơn cho cùng logical operation.
- Một event ID có nhiều business update trong cùng consumer.
- Operation ở IN_PROGRESS quá lâu.
- Tỷ lệ UNKNOWN tăng sau khi provider timeout.
- Idempotency key reuse với request hash khác.

Đây là các alert có thể phát hiện duplicate side effect trước khi người dùng báo lỗi.

### 14.2. Reconciliation định kỳ

Với side effect quan trọng, chạy job đối soát:

- Local operation ledger so với provider transaction.
- Order state so với payment capture/refund.
- Outbox event so với broker/consumer state.
- Shipment record so với carrier reference.
- Email/webhook delivery reference so với intent record.

Reconciliation cần idempotent và có audit; không tự động sửa mọi mismatch khi chưa phân biệt duplicate, pending và unknown.

## 15. Runbook khi nghi ngờ tác vụ bị lặp

### Bước 1 — Containment

- Tạm dừng producer hoặc consumer liên quan nếu duplicate còn tiếp diễn.
- Giảm concurrency hoặc pause queue theo runbook.
- Không xóa idempotency/inbox record.
- Giữ message, log và provider reference để điều tra.
- Nếu cần, chặn side effect mới nhưng vẫn cho phép reconciliation.

### Bước 2 — Xác định logical operation

- Lấy event ID, message ID và idempotency key.
- Xác định tenant, operation type và business entity.
- Kiểm tra các delivery/execution attempt.
- Xác định worker version, region và consumer group.

### Bước 3 — Đối soát trạng thái

- Đọc operation ledger và business record.
- Tra cứu provider theo idempotency key/reference.
- Kiểm tra outbox/inbox và queue/DLQ.
- Phân biệt SUCCEEDED, FAILED_FINAL, RETRYABLE và UNKNOWN.
- Kiểm tra payload hash có bị dùng lại sai không.

### Bước 4 — Chọn hành động

| Trạng thái | Hành động |
| --- | --- |
| Đã SUCCEEDED | Trả kết quả cũ, ACK duplicate |
| Chưa bắt đầu | Retry theo policy sau khi dependency khỏe |
| IN_PROGRESS còn lease hợp lệ | Không chạy song song; chờ hoặc theo dõi owner |
| IN_PROGRESS nhưng lease hết hạn | Claim lại có fencing/conditional update |
| UNKNOWN ở provider | Query/reconcile trước khi retry |
| FAILED_FINAL | DLQ/quarantine và xử lý nghiệp vụ |
| Duplicate side effect đã xảy ra | Dừng phát sinh, compensation/refund theo owner |

### Bước 5 — Khôi phục và xác minh

- Sửa key generation hoặc transaction boundary.
- Chạy test redelivery, crash-after-commit và concurrent delivery.
- Replay có kiểm soát với key gốc.
- Đối soát business invariant.
- Mở lại consumer/producer từng bước.
- Theo dõi duplicate suppression, UNKNOWN, retry và DLQ.
- Lưu incident timeline và quyết định.

## 16. Bài thực hành: worker thanh toán chịu được redelivery

### Mục tiêu

- Tạo worker có thể nhận cùng message nhiều lần.
- Ngăn capture trùng bằng idempotency key và unique constraint.
- Mô phỏng crash sau commit nhưng trước ACK.
- Mô phỏng timeout không rõ kết quả ở provider.
- Kiểm tra hai worker xử lý đồng thời.
- Xử lý DLQ replay mà không tạo side effect mới.

### Điều kiện lab

- Kubernetes cluster hoặc local queue sandbox.
- Message broker hỗ trợ redelivery/visibility timeout.
- PostgreSQL sandbox có orders, processed_operations và outbox/inbox.
- Payment provider giả lập có hỗ trợ idempotency key hoặc API tra cứu reference.
- Worker v1/v2 và dashboard/log theo operation key.
- Không gửi payment thật hoặc dùng dữ liệu thẻ thật.

### Thực hành A — Duplicate delivery

1. Publish một message capture với operation key cố định.
2. Worker claim key, gọi provider sandbox và lưu provider reference.
3. Cố ý không ACK message để broker giao lại.
4. Worker nhận lại cùng message và kiểm tra operation state.
5. Xác nhận provider không tạo capture thứ hai và worker trả kết quả đã lưu.
6. Ghi delivery attempt và duplicate_suppressed_total.

### Thực hành B — Crash sau commit, trước ACK

1. Cho worker cập nhật business state và processed_operations trong transaction.
2. Dừng process ngay sau COMMIT nhưng trước ACK.
3. Đợi broker redeliver.
4. Xác nhận worker mới đọc trạng thái SUCCEEDED và không lặp side effect.
5. Kiểm tra order/payment ledger chỉ có một operation thành công.

### Thực hành C — Hai worker cạnh tranh

1. Gửi hai bản sao cùng logical operation gần như đồng thời.
2. Cho hai worker cùng cố claim idempotency key.
3. Xác nhận unique constraint chỉ cho một worker sở hữu operation.
4. Kiểm tra worker còn lại không gọi provider lần nữa.
5. Thử dùng cùng key với amount khác và xác nhận payload hash mismatch bị từ chối.

### Thực hành D — Provider timeout và UNKNOWN

1. Cấu hình provider sandbox thực hiện capture nhưng làm mất response.
2. Worker ghi trạng thái UNKNOWN hoặc pending reconciliation.
3. Xác nhận worker không retry với key mới.
4. Query provider bằng key/reference.
5. Cập nhật operation thành SUCCEEDED nếu provider xác nhận đã capture.
6. Nếu provider xác nhận chưa xử lý, retry bằng cùng key theo policy.

### Thực hành E — DLQ replay

1. Gửi message có schema không hợp lệ để đưa vào DLQ.
2. Sửa nguyên nhân và tạo replay batch có audit.
3. Giữ logical operation key/event ID ban đầu nếu đây là cùng một operation.
4. Replay message đã SUCCEEDED và xác nhận dedup.
5. Replay message chưa xử lý và xác nhận side effect chỉ xảy ra một lần.

### Nhật ký lab

| Tình huống | Delivery | Operation state | Provider calls | Business effects | Kết quả |
| --- | ---: | --- | ---: | ---: | --- |
| First delivery | 1 | SUCCEEDED | 1 | 1 | PASS |
| Redelivery | 2 | SUCCEEDED | 0 thêm | 0 thêm | Duplicate suppressed |
| Crash after commit | 2+ | SUCCEEDED | 0 thêm | 0 thêm | PASS |
| Concurrent workers | 2 | Một owner | 1 | 1 | PASS |
| Timeout ambiguous | 1 | UNKNOWN | Chưa retry mù | Chưa kết luận | Reconcile |
| Provider confirms success | Retry/reconcile | SUCCEEDED | Không capture mới | 1 | PASS |
| DLQ replay | Theo batch | Theo ledger | Không lặp | Không lặp | PASS |

Số lần gọi và kết quả là mục tiêu lab giả định. Khi thực hành, ghi operation key, event ID, provider reference, timestamp, worker version và trạng thái trước/sau.

## 17. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Sinh idempotency key mới ở mỗi retry | Mỗi lần thử bị xem là operation mới | Tạo key ở producer hoặc từ business operation ổn định |
| Chỉ deduplicate theo message ID | Producer gửi message mới cho cùng ý định vẫn tạo side effect trùng | Dùng logical operation key và business constraint |
| Chỉ lưu processed flag trong memory | Restart/scale-out làm mất dấu vết | Lưu bền vững trong database/ledger |
| ACK trước commit | Crash có thể làm mất tác vụ | Commit bền vững trước ACK |
| Commit rồi không xử lý redelivery | Side effect có thể bị lặp | Đọc operation state và trả kết quả cũ |
| Retry timeout provider bằng key mới | Có thể capture/gửi lệnh hai lần | Giữ key và query trạng thái UNKNOWN |
| SELECT rồi INSERT không có unique constraint | Hai worker cùng claim | Unique constraint và transaction |
| TTL dedup quá ngắn | Replay muộn tạo side effect lần nữa | Retention theo queue/DLQ/provider window |
| Lease hết hạn nhưng worker cũ vẫn chạy | Hai owner cùng thực hiện | Fencing token hoặc conditional write |
| Dùng một key cho nhiều loại operation | Refund/capture hoặc notification hợp lệ bị chặn nhầm | Scope theo tenant, operation và business key |
| Đánh dấu SUCCEEDED trước side effect | Message retry bị bỏ qua dù tác vụ chưa xong | State machine và transaction boundary đúng |
| Coi DLQ là nơi xóa lỗi | Message không được sửa và replay có thể gây duplicate | Quarantine, audit, repair và replay có kiểm soát |
| Không version hóa message contract | Worker cũ/mới xử lý payload khác nhau | Schema compatibility và mixed-version tests |
| Tin rằng Job completions=1 nghĩa là exactly-once | Pod retry vẫn có thể chạy lại side effect | Idempotency ở business layer |

## 18. Tự kiểm tra kiến thức

1. Vì sao broker redelivery là tình huống bình thường trong mô hình at-least-once?
2. Phân biệt message ID, delivery attempt và idempotency key.
3. Vì sao cùng idempotency key nhưng payload khác phải bị từ chối?
4. Nếu worker commit database rồi crash trước ACK, điều gì xảy ra khi message được giao lại?
5. Vì sao SELECT trước rồi INSERT không đủ để bảo vệ hai worker chạy đồng thời?
6. Vì sao timeout khi gọi payment provider phải được xem là UNKNOWN trong một số trường hợp?
7. Transactional Outbox giải quyết vấn đề nào và không giải quyết vấn đề nào?
8. Vì sao consumer cần Inbox record trong cùng transaction với business update?
9. Khi nào cần fencing token ngoài lease?
10. Retention của idempotency record phải dựa trên những cửa sổ nào?
11. Vì sao rollback worker v2 không hoàn tác email/payment đã gửi?
12. Cần kiểm tra gì trước khi replay một message từ DLQ?

**Gợi ý đối chiếu:** (1) ACK có thể mất sau khi xử lý hoặc worker crash nên broker giao lại; (2) message ID định danh envelope, delivery attempt là lần giao, idempotency key định danh logical operation; (3) tránh tái sử dụng key cho hành động khác hoặc amount khác; (4) broker giao lại, worker đọc SUCCEEDED và không lặp side effect; (5) hai transaction có thể cùng thấy chưa tồn tại, unique constraint mới phân xử race; (6) provider có thể đã thực hiện side effect nhưng response bị mất; (7) Outbox atomically lưu business state và ý định publish, nhưng publisher vẫn có thể publish trùng; (8) để dedup và business update commit cùng nhau; (9) khi worker cũ có thể thức dậy sau khi lease hết hạn và tiếp tục ghi; (10) broker redelivery, producer retry, DLQ replay, batch/job retry, provider key TTL và audit policy; (11) side effect bên ngoài có vòng đời riêng, cần compensation nếu phù hợp; (12) logical operation state, provider reference, key, payload, side effect đã xảy ra, schema và owner phê duyệt.

---

**Nguyên tắc vận hành:** thiết kế worker với giả định cùng logical operation có thể được giao và thực thi nhiều lần. Dùng idempotency key ổn định, lưu trạng thái bền vững, bảo vệ bằng unique constraint/transaction, giữ cùng key khi retry và đối soát trạng thái UNKNOWN trước khi gọi lại dịch vụ ngoài. ACK sau khi kết quả đã được lưu chắc chắn; giữ dedup record đủ lâu cho redelivery và replay; kiểm thử crash, concurrency và rollback trước khi đưa worker vào production.
