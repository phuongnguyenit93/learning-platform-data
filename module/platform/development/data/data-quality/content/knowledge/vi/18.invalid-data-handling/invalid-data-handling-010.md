# Bảo đảm tính lũy đẳng và không tạo thêm bản ghi trùng

**Chương:** Xử lý dữ liệu lỗi  
**Module:** `DATA_QUALITY`

Một nguồn `ORDER_API` gửi sự kiện “đơn O-1001 đã thanh toán” vào pipeline. Hệ thống nhận và ghi dữ liệu thành công, nhưng trước khi trả xác nhận cho producer thì kết nối mạng bị ngắt. Producer **gửi lại cùng sự kiện**. Nếu pipeline chỉ làm `INSERT`, cùng một đơn có thể xuất hiện hai dòng trong bảng tổng hợp. Nguy hiểm hơn, nếu consumer lại gọi dịch vụ chuyển tiền, cùng một sự kiện có thể gây **hai tác động tài chính** dù thông điệp đều đúng định dạng.

Ngược lại, một nguồn có thể **chủ động gửi bản sửa** cho số tiền của đơn O-1001: đó là phiên bản nghiệp vụ mới, không phải “bản ghi trùng cần xóa”. Nếu hệ thống quá mạnh tay với `DISTINCT` hoặc lấy bản ghi đầu tiên, nó có thể bỏ mất correction hợp lệ và làm sai báo cáo.

Trong `DATA_QUALITY`, xử lý dữ liệu lỗi không thể dừng ở việc phát hiện hai dòng giống nhau. Cần bảo đảm:

- **Nhận lại cùng một yêu cầu không tạo thêm hiệu ứng nghiệp vụ** ngoài ý định ban đầu.
- **Ghi lại đúng các lần nhận vật lý** khi cần đối soát, nhưng chỉ dùng đúng **đơn vị sự kiện logic** ở tầng dữ liệu phục vụ.
- **Không xóa hoặc bỏ qua xung đột** khi cùng khóa idempotency mang nội dung khác nhau.
- **Bản sửa hợp lệ được chấp nhận theo version và thứ tự có căn cứ**, không bị coi là một lần gửi lại y hệt.
- Các thao tác `REJECT`, `QUARANTINE`, `REVALIDATE`, `RELEASE` và `BACKFILL` cũng không tạo thêm bản ghi hoặc side effect khi được retry.

Bài học tập trung vào tính **lũy đẳng (*idempotency*)** trong pipeline kiểm soát dữ liệu, với PostgreSQL và Java 17+. Nó liên kết trực tiếp với sáu chiều **đầy đủ, hợp lệ, chính xác, nhất quán, duy nhất và tính kịp thời**, nhưng đặc biệt nhấn mạnh chiều **duy nhất (uniqueness)** và tính đúng đắn của xử lý lỗi.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **physical delivery**, **logical event**, **business entity**, **business operation**, **source revision** và **processing attempt**.
2. Giải thích tính lũy đẳng bằng bất biến \(f(f(x))=f(x)\) trong phạm vi **kết quả quan sát được**, cùng các giới hạn của khái niệm “exactly once”.
3. Thiết kế **idempotency key** có namespace `tenant/source`, đúng grain và thời hạn hiệu lực; không chỉ dựa vào fingerprint nội dung.
4. Phân loại **exact retry**, **key–payload conflict**, **correction**, **out-of-order delivery**, **legitimate repeated activity** và **duplicate business side effect**.
5. Dùng **ràng buộc UNIQUE/PRIMARY KEY và giao dịch** chống race condition thay cho kiểu `SELECT trước, INSERT sau` không an toàn.
6. Lưu và kiểm tra **canonical fingerprint**, trạng thái xử lý, audit attempts; ngăn `ON CONFLICT DO NOTHING` che payload conflict.
7. Thiết kế **inbox/outbox, consumer idempotency, dedupe side effect** và cơ chế retry/replay/backfill an toàn.
8. Triển khai chính sách `ACCEPT / WARN / REJECT / QUARANTINE` cho các lỗi liên quan trùng, tách `CHECK_ERROR/PENDING` khỏi lỗi dữ liệu được xác nhận.
9. Đo tỷ lệ gửi lại, số conflict, duplicate business rows, trạng thái chưa hoàn tất và độ trễ xử lý trên **mẫu số đúng**.
10. Kiểm thử đồng thời, crash/retry, late correction, tenant isolation, quyền xóa dữ liệu và thay policy version mà không làm sai lịch sử.

## 1. Tính lũy đẳng là gì?

### 1.1. Định nghĩa trong xử lý dữ liệu

Một thao tác \(f\) được gọi là **lũy đẳng** khi, với một trạng thái đầu vào hợp lệ và trong cùng ngữ nghĩa thực thi:

\[
f(f(x))=f(x).
\]

Đối với một message, đây là yêu cầu: **xử lý lại cùng yêu cầu logic không làm thay đổi kết quả nghiệp vụ thêm lần nữa**. Ví dụ:

~~~text
Lần đầu:  process(event-123) -> tạo đúng 1 payment transaction
Lần hai:  process(event-123) -> trả lại kết quả cũ / không tạo transaction thứ 2
Lần ba:   process(event-123) -> không tạo transaction thứ 3
~~~

**Không có nghĩa** pipeline không được ghi log lần gửi lại hoặc tăng metric `delivery_attempt_count`. Các **tác dụng phụ quan sát được của nghiệp vụ** mới là phần cần giữ không đổi. Retry có thể cập nhật `last_seen_at` hoặc audit, miễn các thay đổi phụ này **không phá bất biến số giao dịch logic/side effect**.

### 1.2. Một thao tác có nhiều tầng kết quả

| Tầng | Có thể phát sinh khi retry? | Điều không được nhân đôi |
| --- | --- | --- |
| **Transport/receiver** | Một raw receipt mới, broker delivery attempt mới. | Không coi mọi receipt là order mới. |
| **Staging/inbox** | Audit `seen_again`, số retry, thời điểm tiếp nhận. | Không tạo nhiều **logical event identities** cho cùng một event. |
| **Curated table** | Tái kiểm tra trạng thái hoặc audit version. | Không tạo thêm business row cùng khóa logic. |
| **Quarantine** | Tăng retry count, bổ sung evidence. | Không tạo vô hạn quarantine items cho cùng event/version. |
| **Decision ledger** | Tái đọc kết quả quyết định cũ. | Không tạo hai quyết định phát hành cùng một identity/version. |
| **Outbox/bus** | Có thể gửi lại cùng outbox event. | Consumer không thực hiện business operation thêm lần nữa. |
| **External payment/notification** | Truy vấn trạng thái cũ hoặc retry an toàn. | Không chuyển tiền/gửi email không được phép thêm lần. |

**Lũy đẳng không có một lớp duy nhất.** Ghi database idempotent không tự làm HTTP call bên ngoài idempotent; ngược lại payment provider có idempotency key không chứng minh bảng báo cáo nội bộ không bị nhân đôi.

### 1.3. “Exactly once” phải được hiểu theo phạm vi

Hệ thống mạng có thể giao message theo kiểu **at least once**, nên duplicate delivery là tình huống bình thường. Cấu hình broker có thể cung cấp bảo đảm “exactly once” cho **một phạm vi cụ thể** (chẳng hạn transaction ở broker), nhưng không tự chứng minh tác động lên:

- Database khác hoặc một bảng không có unique constraint.
- HTTP API thứ ba, email, payment gateway.
- Retry sau khi service đã commit nhưng response bị mất.
- Job backfill chạy lại sau nhiều tháng.
- Consumer nhận event từ nhiều luồng/region.

Điều thực tế cần thiết kế là **effectively-once business outcome**: dù message được giao nhiều lần, **mỗi business operation hợp lệ được áp dụng đúng một lần**, và có quy trình reconciliation khi không biết external side effect đã hoàn tất hay chưa.

## 2. Sáu loại danh tính không được trộn với nhau

### 2.1. Từ message đến giao dịch thực

| Identity/grain | Ví dụ | Khi gửi lại có đổi không? | Dùng làm gì? |
| --- | --- | --- | --- |
| **Physical receipt ID** | `rcpt-551`, `rcpt-552`. | Thường **có**. | Audit số lần nhận, điều tra broker retry. |
| **Source event ID** | `event-123`. | **Không**, nếu producer giữ đúng contract. | Dedupe cùng sự kiện từ một source. |
| **Source revision** | Event `event-123` revision `1` và `2`. | **Đổi** khi có correction có version. | Cho phép bản sửa hợp lệ. |
| **Business entity ID** | `order-1001`. | Không đổi trong vòng đời order. | Upsert/current state, nối dữ liệu. |
| **Business operation key** | `payment-authorize-1001`. | Không đổi khi retry **cùng lệnh**. | Chống side effect chuyển tiền/thu tiền lặp. |
| **Processing run/decision ID** | `run-20261210-A`. | Có thể đổi khi backfill hoặc policy mới. | Audit kết quả kiểm, không làm business event trùng. |

Ví dụ một đơn có các sự kiện **CREATED**, **PAID**, **SHIPPED**. Chúng cùng `order_id` nhưng là **ba business events khác nhau**, không phải ba bản trùng. Nếu dùng `order_id` làm khóa duy nhất của **event log**, hệ thống sẽ mất lịch sử. Nếu dùng `receipt_id` làm khóa duy nhất của **payment operation**, retry sẽ bị xử lý như lệnh mới.

### 2.2. Quy tắc chọn khóa theo mục tiêu

| Mục tiêu | Khóa phù hợp | Khóa sai thường gặp |
| --- | --- | --- |
| Chặn nhận hai event logic giống nhau | `(tenant_id, source_system, source_event_id, source_revision)`. | Chỉ `received_at` hoặc auto-increment ID. |
| Lưu một trạng thái current của order theo nguồn | `(tenant_id, source_system, order_id)` + so sánh revision. | Mỗi message một row current. |
| Chống ghi nhận payment side effect lặp | `(tenant_id, operation_type, business_operation_id)`. | `receipt_id` hoặc timestamp request. |
| Chặn gửi lại outbox message | `outbox_event_id` xác định theo business decision/version. | Tạo random ID mới ở mỗi lần retry. |
| Chặn consumer áp dụng một outbox event lần hai | `(consumer_id, outbox_event_id)` hoặc khóa business effect. | Offset message chỉ trong một partition nếu replay đổi topic/offset. |
| Quarantine cùng record/revision | `(tenant, source, event_id, source_revision, policy_version)` hoặc decision version. | Random quarantine ID đơn độc không có unique nghiệp vụ. |

Tập khóa phải được **phê duyệt trong data contract**. Một số nguồn **không bảo đảm event ID ổn định** qua retry; khi đó không thể giả định dedupe bằng event ID có hiệu quả. Phải yêu cầu producer cung cấp idempotency key/identity có căn cứ, hoặc dùng chiến lược reconciliation có giới hạn và báo `KEY_UNTRUSTED`.

### 2.3. Namespace tenant và source rất quan trọng

Hai tenant có thể cùng phát `event_id='123'`. Hai hệ thống `POS` và `APP` cũng có thể dùng cùng chuỗi này cho sự kiện không liên quan. Bởi vậy:

\[
\operatorname{EventKey}
=(\text{tenant},\text{source},\text{event ID},\text{revision}).
\]

Chỉ dùng `event_id` mà không có namespace gây **false duplicate** và làm mất dữ liệu hợp lệ. Với side effect chung xuyên nguồn, lại cần **operation identity hợp nhất được xác minh** để không cho APP và POS độc lập thực thi một thanh toán hai lần. Hai vấn đề này **khác nhau**; không mở rộng khóa event theo cảm tính.

### 2.4. TTL của idempotency key không được ngắn hơn cửa sổ replay

Một cache giữ key trong 24 giờ có thể đủ cho retry gần, nhưng **job backfill sau ba tháng** sẽ không còn nhớ key. Nếu payment history bắt buộc không được thực hiện lại, cần **durable uniqueness/ledger** hoặc đối soát với external provider, không dựa vào TTL cache.

Chính sách retention phải cân đối:

- Độ dài tối đa của **producer retry và backfill**.
- Bản ghi lịch sử cần tồn tại theo yêu cầu nghiệp vụ.
- Quyền xóa/giới hạn xử lý và nguyên tắc lưu tối thiểu.
- Hạn chế của external provider đối với thời hạn idempotency token.
- Năng lực phục hồi từ snapshot/migration, tránh mất toàn bộ dedupe state sau restore.

Không có một TTL mặc định áp dụng cho mọi tài sản.

## 3. Phân biệt các tình huống “giống nhau”

### 3.1. Ma trận phân loại

| Tình huống | Quan sát | Kết luận ban đầu | Hành động an toàn |
| --- | --- | --- | --- |
| **Exact retry** | Cùng event key/revision, cùng canonical payload fingerprint. | Lặp một logical event. | Không tạo curated row hoặc side effect mới; trả kết quả cũ, ghi audit retry. |
| **Key–payload conflict** | Cùng event key/revision, **fingerprint khác**. | Hai yêu cầu mâu thuẫn cùng danh tính. | `QUARANTINE/CONFLICT_REVIEW`, không `DO NOTHING` âm thầm. |
| **Correction có version** | Cùng entity, revision tăng theo contract và có evidence. | Bản sửa hợp lệ tiềm năng. | Lưu version mới, validate, cập nhật current theo điều kiện version. |
| **Out-of-order event** | Revision 3 đến rồi revision 2 mới đến. | Dữ liệu đến trễ, không nhất thiết sai. | Giữ event lịch sử, không ghi đè current revision 3 bằng revision 2. |
| **Hai operation khác nhau** | Cùng customer/amount nhưng operation key khác và bằng chứng độc lập. | Có thể là hai giao dịch thật. | Không dedupe theo amount + ngày. |
| **Hai source cùng phản ánh một payment** | APP và POS có event ID khác nhưng map về cùng business operation. | Có thể cần đối soát. | Unique ở mức operation sau khi identity được xác nhận. |
| **Transport retry với receipt ID mới** | Hai receipts, một source event key. | Lặp transport, không phải hai order. | Audit cả hai lần nhận, chỉ một logical event. |
| **Thiếu event ID** | Không thể xác định logical identity. | `INVALID_IDENTITY/CHECK_ERROR` tùy nguồn. | Reject/quarantine theo contract, không tự ghép bằng timestamp. |
| **Source clock sai** | Event time lùi nhiều giờ nhưng key/payload giữ nguyên. | Có thể skew hoặc delayed delivery. | Không lấy thời gian đến làm event ID; điều tra time validity. |
| **Privacy suppression/erasure** | Dữ liệu đã được yêu cầu hạn chế/xóa. | Không được “phục hồi” khi replay. | Quyền sử dụng ưu tiên, kiểm tra trước release/backfill. |

**Hai record có giá trị giống nhau không tự là duplicate.** Hai khách cùng đặt vé cùng giá và cùng thời điểm có thể là hai giao dịch hợp lệ; ngược lại hai payload khác nhau có cùng operation key có thể là **xung đột nghiêm trọng**.

### 3.2. Duplicate theo nội dung và duplicate theo identity

Giả sử:

~~~text
row A: order_id=O-1001, amount=500000, event_id=E-7
row B: order_id=O-1001, amount=500000, event_id=E-7
row C: order_id=O-1002, amount=500000, event_id=E-8
row D: order_id=O-1001, amount=550000, event_id=E-7
~~~

- A/B: nếu cùng tenant/source/revision và canonical payload giống nhau → **exact retry**.
- C: giống số tiền, nhưng order và event ID khác → **không được loại chỉ vì giống amount**.
- D: nếu **cùng E-7 và cùng revision** với A nhưng amount khác → **key–payload conflict**, không chọn bản ghi mới nhất bằng timestamp.
- Nếu D là **revision 2 có hợp đồng correction hợp lệ**, đó là một version mới; cần lưu cả lịch sử và kiểm tra cách cập nhật current.

### 3.3. “Bản trùng” đôi khi che lỗi join

Một bảng orders có một row/order; bảng order_items có năm rows/order. Query:

~~~sql
SELECT o.order_id, o.total_amount
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id;
~~~

sẽ trả **năm dòng có cùng order_id** cho đơn đó. Đây là **join fanout**, không nhất thiết ingestion duplicate. Sửa đúng grain hoặc aggregate item trước join; `SELECT DISTINCT` có thể che bản chất và không sửa tổng hợp sai nếu đã tính `SUM(o.total_amount)` sau join.

## 4. Bốn bất biến cần bảo vệ

### 4.1. Một logical event identity có một nội dung hợp lệ

Trong cùng `tenant/source/event ID/revision`, chỉ được có **một canonical fingerprint** được chấp nhận. Nếu fingerprint khác, đây là conflict cần truy vết — **không tự lấy phiên bản mới nhất theo received_at**.

### 4.2. Một business current key có tối đa một trạng thái hiện hành

\[
\forall\,(\text{tenant},\text{source},\text{entity ID}),\quad
\operatorname{COUNT}(\text{current row})\le1.
\]

Revision **tăng đúng trật tự** mới được thay trạng thái current; nhận lại version cũ không làm current lùi. Với sự kiện cần thứ tự causal mạnh hơn revision, phải bổ sung sequence/valid-time logic, không chỉ `MAX(updated_at)`.

### 4.3. Một business operation có tối đa một side effect được xác nhận

Ví dụ cùng `payment_capture_id` không được capture hai lần. Đây là bất biến của **business ledger/external service**, không thể chỉ dựa vào uniqueness ở bảng event log.

**Nếu provider trả timeout sau khi thực thi**, trạng thái phải là `UNKNOWN_EFFECT/RECONCILIATION_REQUIRED`; không tạo idempotency key mới rồi gọi lại một cách mù quáng.

### 4.4. Một decision version chỉ được phát hành một lần theo ngữ nghĩa

`ACCEPT/REJECT/QUARANTINE` phải có khóa quyết định và provenance. Re-run cùng snapshot/policy được phép trả lại **quyết định cũ**; correction hoặc policy mới cần **decision version mới**. Ghi outbox/idempotency key từ định danh **ổn định**, không lấy timestamp hiện tại để sinh một event business mới ở mỗi retry.

## 5. Gắn tính lũy đẳng với sáu chiều chất lượng

| Chiều `DATA_QUALITY` | Liên hệ với xử lý trùng và retry |
| --- | --- |
| **Đầy đủ** | Loại trùng nhầm có thể làm **mất sự kiện hợp lệ**; expected source manifest giúp thấy nguồn thiếu cả batch. |
| **Hợp lệ** | Khóa event thiếu/sai cấu trúc hoặc revision không hợp lệ cần được kiểm tra trước dedupe. |
| **Chính xác** | Cùng key nhưng payload mâu thuẫn cần đối soát nguồn; chọn bản “mới nhất” không chứng minh giá trị đúng. |
| **Nhất quán** | Curated, ledger và source phải nhất quán theo business key/snapshot; outbox/inbox và reconciliation ngăn lệch trạng thái. |
| **Duy nhất** | Có nhiều **physical attempts** nhưng chỉ một **logical event**, **current row** và side effect theo contract. |
| **Kịp thời** | Retry/late correction không biến một record đến trễ thành đến đúng hạn; event time và processing time phải tách. |

Tính lũy đẳng bảo vệ uniqueness, nhưng **không bảo đảm toàn bộ dữ liệu chính xác**. Nếu producer gửi một amount sai và retry đúng cùng amount đó, xử lý lũy đẳng chỉ đảm bảo không ghi sai **hai lần**; vẫn cần kiểm accuracy riêng.

## 6. Khóa idempotency và fingerprint không phải một thứ

### 6.1. Khóa trả lời “cùng yêu cầu logic hay không?”

Ví dụ:

~~~text
event key:
  tenant=A
  source=ORDER_API
  source_event_id=E-9001
  source_revision=1

business effect key:
  tenant=A
  operation_type=CAPTURE_PAYMENT
  payment_operation_id=PAY-4001
~~~

Event key có thể khác giữa các hệ thống, nhưng cả hai cùng tham chiếu `PAY-4001` nếu có mapping danh tính được xác minh. Nếu source không cung cấp operation key ổn định, cần cải thiện hợp đồng hoặc có reconciliation chuyên biệt, không tự dùng `amount + customer + minute` vì dễ gộp hai giao dịch thật.

### 6.2. Fingerprint trả lời “nội dung có giống theo semantics hay không?”

Một `payload_fingerprint` có thể được tính trên **canonical business payload**:

~~~text
schema_mapping_version = canonical-payment-v2
event_type             = PAYMENT_CAPTURED
payment_operation_id   = PAY-4001
amount_minor_units     = 500000
currency               = VND
occurred_at_utc        = 2026-12-10T01:00:00Z
~~~

Không hash trực tiếp chuỗi JSON tùy ý rồi coi là tương đương nghiệp vụ:

~~~json
{"amount":500000,"currency":"VND"}
~~~

và

~~~json
{"currency":"VND","amount":500000}
~~~

có thể biểu diễn cùng thông tin nhưng có thứ tự field khác. Ngược lại, **500.000 VND** và **500.000 USD** không thể giống nhau chỉ vì amount bằng nhau.

Các quy tắc canonicalization cần version hóa:

- Kiểu và đơn vị: tiền theo **minor units có định nghĩa**, thời gian UTC instant, mã currency uppercase có kiểm soát.
- Unicode/whitespace/case: chuẩn hóa **chỉ khi business semantics cho phép**. Không tự bỏ dấu hoặc lower-case tên riêng, mã case-sensitive.
- Phân biệt `NULL`, `NOT_APPLICABLE`, `EXPLICITLY_CLEARED` và field vắng mặt nếu chúng có nghĩa khác.
- Trường không ảnh hưởng business identity như `transport_retry_count` thường bị loại khỏi canonical body; trường **ảnh hưởng operation** như amount, currency, destination account phải có mặt.
- Thứ tự thuộc tính được định nghĩa, sử dụng **length-prefix** hoặc encoding canonical không nhập nhằng.
- Lưu `canonicalization_version` để so cùng fingerprint policy; không so hash từ hai thuật toán/phiên bản khác nhau như thể tương đương.

### 6.3. Hash không thay dữ liệu chứng cứ

SHA-256 hoặc một digest mật mã tốt hỗ trợ kiểm tra giống nhau, nhưng:

- Collision về lý thuyết vẫn tồn tại; với rủi ro rất cao có thể yêu cầu đối chiếu canonical fields/evidence bổ sung.
- **Không dùng digest làm business ID** nếu có identity ổn định; hai giao dịch độc lập trùng payload có thể cùng hash.
- Hash các giá trị có ít khả năng khác nhau (phone, email, mã vùng) **không tự ẩn danh**; có thể bị dò dictionary. Không phát hành digest của PII ra logs công khai.
- HMAC/digest có khóa có thể hữu ích cho lookup riêng tư trong một số thiết kế, nhưng rotation, quyền truy cập và chính sách xóa phải được quản trị.
- Nếu canonicalization đổi version, cần migration/dual-read được phê duyệt; không “bỏ conflict” chỉ vì digest cũ và mới khác.

### 6.4. Tại sao timestamp không phải idempotency key

Hai lần retry có thể tới lúc 01:00 và 01:02. Nếu khóa là `received_at`, chúng trở thành hai events. Hai giao dịch hợp lệ của cùng khách có thể xảy ra trong **cùng một giây**, vì vậy `(customer_id, amount, second)` cũng không là khóa đáng tin.

Timestamp dùng để phân biệt **event time, source commit, ingest, ready**, đo timeliness và ordering **khi có hợp đồng đảm bảo**; không tự chứng minh uniqueness.

## 7. Chọn chiến lược theo từng lớp pipeline

| Lớp | Khóa và cơ chế đề xuất | Thất bại thường gặp |
| --- | --- | --- |
| **Landing/raw** | Raw receipt ID riêng, immutable ref; audit nhiều deliveries. | Loại bỏ raw retries trước khi lưu evidence khiến không thể phân tích nguồn. |
| **Inbox/dedupe** | Unique `tenant/source/event/revision` + fingerprint; transaction atomic. | `SELECT EXISTS` rồi `INSERT` bị race. |
| **Record validation** | Đánh giá một event identity/revision trong run/policy; rule outcomes được version hóa. | Retry tạo một rule-result row mới, khiến fail count tăng giả. |
| **Curated current** | Unique business entity key, upsert có điều kiện tăng revision. | Event revision cũ đến sau ghi đè bản mới. |
| **Quarantine** | Unique quarantine identity theo event/revision/policy; state transitions có audit. | Một poison message sinh hàng nghìn quarantine rows. |
| **Decision/outbox** | Decision ID và outbox ID xác định; cùng transaction. | Commit decision rồi crash trước publish; retry tạo message ID mới. |
| **Consumer/external effect** | Consumer inbox hoặc ledger unique business operation, provider idempotency nếu hỗ trợ. | Broker gửi lại gây double transfer / double notification. |
| **Backfill** | Dùng **cùng logical identity**, preserve source revision; version hóa run. | Dùng backfill run ID làm business key mới, nhân toàn bộ lịch sử. |

### 7.1. Không dùng `SELECT before INSERT` làm biện pháp chống trùng chính

Phản ví dụ:

~~~sql
-- KHÔNG AN TOÀN khi có hai worker đồng thời:
SELECT COUNT(*)
FROM curated_orders
WHERE tenant_id = 'A' AND order_id = 'O-1001';

-- Hai worker đều có thể thấy 0.
INSERT INTO curated_orders(tenant_id, order_id, ...)
VALUES ('A', 'O-1001', ...);
~~~

Nếu thiếu unique constraint, **cả hai cùng chèn**. Kể cả khi ứng dụng có lock trong process, hai pods/regions có thể vẫn race. Cần **ràng buộc duy nhất ở kho ghi cuối**, transaction và giao thức xử lý conflict.

### 7.2. `ON CONFLICT DO NOTHING` cần thêm bước phân loại

`INSERT ... ON CONFLICT DO NOTHING` hữu ích để tránh insert trùng, nhưng **không trả lời vì sao conflict**:

- Exact retry cùng fingerprint → trả kết quả cũ.
- Cùng key nhưng payload khác → `KEY_PAYLOAD_CONFLICT`, quarantine/incident.
- Revision cũ → lưu lịch sử, không ghi đè current.
- Source key thiếu/không hợp lệ → `INVALID_IDENTITY`.

**Không được coi “0 row inserted” là xử lý thành công giống nhau trong mọi trường hợp.** Cần đọc lại record đã có dưới khóa bảo đảm tính nhất quán và so hash/semantics.

## 8. Thiết kế chính sách xử lý bản ghi trùng

### 8.1. Ma trận hành động minh họa

| Kết quả đối chiếu | Rule outcome | Action/state | Đầu ra |
| --- | --- | --- | --- |
| Khóa hợp lệ, chưa từng xuất hiện | `FIRST_SEEN` | `ACCEPT_FOR_VALIDATION` | Chạy mandatory rules, chưa tự publish. |
| Cùng key/revision và fingerprint như cũ | `EXACT_RETRY` | `ACK_REPLAY / RETURN_PREVIOUS_DECISION` | Không sinh thêm logical row/outbox side effect. |
| Cùng key/revision, fingerprint khác | `KEY_PAYLOAD_CONFLICT` | `QUARANTINE_CONFLICT` | Chặn curated, lưu cả hai evidence refs. |
| Revision mới đúng contract | `NEW_REVISION` | `REVALIDATE` | Áp dụng nếu đủ rule và ordering; giữ lịch sử. |
| Revision thấp hơn current | `STALE_REVISION` | `STORE_HISTORY_NO_CURRENT_OVERWRITE` | Không làm current lùi. |
| Event ID rỗng hoặc key namespace không tin cậy | `INVALID_IDENTITY` | `REJECT/QUARANTINE` | Không tự gộp bằng fuzzy hash. |
| Event mới nhưng cùng business operation đã xử lý | `DUPLICATE_OPERATION` | `BLOCK_EFFECT/RECONCILE` | Không tạo side effect mới. |
| External side effect có trạng thái chưa rõ sau timeout | `UNKNOWN_EFFECT` | `HOLD_AND_RECONCILE` | Tra trạng thái provider, không phát lệnh mới. |
| Privacy erasure đã được duyệt | `SUPPRESSED` | `BLOCK_PROCESSING` | Không phục hồi từ replay/backfill. |
| Checker/ledger không truy cập được | `CHECK_ERROR` | `HOLD_FOR_RETRY` | Không tự suy PASS/FAIL về dữ liệu. |

Thứ tự kiểm soát **privacy/security > confirmed critical side effect > mandatory CHECK_ERROR/PENDING > key conflict > correction/revalidation > exact retry/first seen** phải được xác định thành policy. Khi nhiều trạng thái cùng tồn tại, cần **giữ tất cả reason codes** và chọn quyết định cuối theo mức nguy cơ; chẳng hạn một confirmed double-charge cùng với checker outage là **BLOCKED_WITH_GAPS** chứ không được rơi về `CHECK_ERROR` thông thường.

### 8.2. Quarantine chỉ có một item hoạt động cho một danh tính

Trong mô hình đơn giản, đặt unique quarantine key:

~~~text
(tenant_id, source_system, source_event_id,
 source_revision, quarantine_policy_version)
~~~

Một event được retry năm lần chỉ có **một quarantine case** đang hoạt động, kèm `attempt_count=5` và các evidence refs cần thiết. Nếu có **correction revision 2**, đó có thể là case mới hoặc liên kết tới case cũ, không chèn thêm bản ghi trùng revision 1.

Release phải có **revalidation trên snapshot/version mới**, reviewer nếu cần và kiểm tra suppression/consent một lần nữa trước khi phát hành.

### 8.3. Phân biệt giao tiếp producer với quyết định dữ liệu

Một API có thể **ACK việc đã nhận payload vào landing**, nhưng policy sau validation vẫn trả `QUARANTINE`. Không để producer xem HTTP 200 là bằng chứng business event đã được chấp nhận ở curated.

~~~text
transport_receipt_status = RECEIVED
event_dedupe_state       = EXACT_RETRY
data_decision_state      = QUARANTINE
curated_published        = FALSE
business_effect_applied  = FALSE
~~~

Với poison message, nếu cứ `NACK` và broker gửi lại vô hạn, pipeline bị nghẽn. Có thể ACK transport sau khi **đã lưu quarantine và producer feedback một cách bền vững**, không phải ACK “bản ghi đã đạt”.

## 9. Ví dụ số: đếm đúng physical, logical và business effects

Một lô có **1.006 physical deliveries**:

| Loại | Lần nhận vật lý | Số logical events mới | Cách xử lý |
| --- | ---: | ---: | --- |
| Event mới hợp lệ | 1.000 | 1.000 | Chạy validation, phát hành theo policy. |
| Exact retry của 4 event đã nhận | 4 | 0 | Audit retry, không thêm curated rows. |
| Cùng key/revision nhưng payload khác | 1 | 0 | Quarantine conflict, không tự thay bản cũ. |
| Một legitimate correction revision 2 | 1 | 1 version mới | Revalidate và cập nhật current khi hợp lệ. |
| **Tổng** | **1.006** | **1.001 versions độc lập** | Không suy 1.006 business entities. |

Nếu correction thuộc về một trong 1.000 order, **số business entities current vẫn có thể là 1.000**. Số events/versions khác số current rows; nếu một chương trình chỉ so `COUNT(*)` mà không ghi grain sẽ dễ báo trùng giả hoặc trùng sót.

Một vài metric:

\[
\operatorname{ExactRetryRate}
=\frac{4}{1.006}\approx0{,}398\%
\quad\text{(trên physical deliveries)};
\]

\[
\operatorname{PayloadConflictRate}
=\frac{1}{1.006}\approx0{,}099\%
\quad\text{(trên physical deliveries)}.
\]

**Không** sử dụng số này để kết luận tỷ lệ **double-charge**. Đó là một metric khác trên số business operations có side effect thực tế:

\[
\operatorname{DoubleSideEffectRate}
=\frac{\#\text{business operations bị áp dụng side effect quá một lần}}
{\#\text{business operations đủ điều kiện đối soát}}.
\]

Ngay cả khi tử số double-charge là 1 trên một triệu, hệ thống vẫn có thể có **critical gate** chặn theo hậu quả, không bù bằng tỷ lệ nhỏ.

## 10. Thiết kế bảng PostgreSQL: attempts, inbox và trạng thái hiện hành

### 10.1. Các giả định của ví dụ

Các bảng bên dưới dùng khóa định danh **đã qua kiểm tra hình thức**, một source có `source_event_id` ổn định và `source_revision` tăng hợp lệ. `business_entity_revision` cũng tăng theo **thực thể** (ví dụ order version), không bắt buộc bằng event revision.

Nếu contract không cung cấp revision tăng đơn điệu, **không được tự áp SQL upsert theo max revision**; cần quy tắc valid-time/causal ordering khác được phê duyệt.

### 10.2. Lưu lần nhận vật lý và inbox logic

~~~sql
CREATE TABLE dq_raw_delivery_attempts (
    receipt_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT,
    source_revision BIGINT,
    payload_fingerprint TEXT,
    canonicalization_version TEXT,
    raw_object_ref TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    CHECK (source_revision IS NULL OR source_revision >= 1)
);

CREATE TABLE dq_event_inbox (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL CHECK (
        source_revision >= 1
    ),
    canonicalization_version TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    business_entity_id TEXT NOT NULL,
    business_entity_revision BIGINT NOT NULL CHECK (
        business_entity_revision >= 1
    ),
    first_receipt_id TEXT NOT NULL,
    first_received_at TIMESTAMPTZ NOT NULL,
    last_received_at TIMESTAMPTZ NOT NULL,
    duplicate_receipt_count BIGINT NOT NULL DEFAULT 0
        CHECK (duplicate_receipt_count >= 0),
    processing_state TEXT NOT NULL CHECK (
        processing_state IN (
            'PENDING', 'VALIDATING', 'ACCEPTED',
            'QUARANTINED', 'REJECTED', 'CHECK_ERROR'
        )
    ),
    PRIMARY KEY (
        tenant_id, source_system,
        source_event_id, source_revision
    )
);
~~~

**Ràng buộc mấu chốt:** Primary key của `dq_event_inbox` khiến hai worker **không thể commit hai logical inbox rows cùng identity/revision** trong một PostgreSQL database có ràng buộc được thực thi. `dq_raw_delivery_attempts` vẫn lưu nhiều receipt IDs khác nhau để audit.

Một raw receipt có `source_event_id=NULL` có thể vẫn cần lưu để điều tra; **không đưa vào inbox** như event hợp lệ bằng cách tự gán ID chung `UNKNOWN`.

### 10.3. Trạng thái current tách khỏi lịch sử event

~~~sql
CREATE TABLE dq_order_current (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_entity_id TEXT NOT NULL,
    business_entity_revision BIGINT NOT NULL CHECK (
        business_entity_revision >= 1
    ),
    last_source_event_id TEXT NOT NULL,
    last_source_revision BIGINT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor >= 0),
    currency TEXT NOT NULL,
    business_status TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    changed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system, business_entity_id
    )
);
~~~

**Không xóa event history** khi upsert `current`: inbox/audit vẫn chứa các revision để đối soát, còn current chứa **một row theo entity**. Trong đa nguồn cần có hợp đồng entity matching và survivor rule riêng; không dùng chung `business_entity_id` ở hai source như thể đã chắc là một thực thể.

### 10.4. Unique constraint không thay validator

Ràng buộc cho phép xác định **có nhiều rows cùng khóa hay không**, nhưng không tự chứng minh:

- `source_event_id` là identity đáng tin của producer.
- Số tiền/currency đúng theo nguồn có thẩm quyền.
- Business entity revision được tăng đúng.
- Event được phép dùng do consent/privacy.
- Source manifest đủ dữ liệu cho ngày.

Vì vậy **dedupe thành công** không tương đương `DATA_QUALITY=PASS` ở sáu chiều.

## 11. PostgreSQL: nhận sự kiện idempotent dưới cạnh tranh đồng thời

### 11.1. Giao thức transaction hai pha: insert, lock, compare

Luồng khuyến nghị:

1. Chuẩn hóa identity, validate revision và tính canonical fingerprint **trước khi gọi** logic quyết định. Không dùng hash để bịa event ID.
2. Lưu **raw receipt** với receipt ID duy nhất; nếu chính receipt ID đã tồn tại phải so nội dung/nguồn, không bỏ qua payload conflict.
3. Thử insert **event inbox** qua unique key; nếu trùng, PostgreSQL thực thi constraint.
4. Đọc inbox row dưới **`SELECT ... FOR UPDATE`** trong cùng transaction để phân biệt **first seen**, **exact retry**, **same-key conflict** và trạng thái đang xử lý.
5. Chỉ khi confirmed same payload mới được tăng retry metadata, trả quyết định trước đó; khi conflict phải ghi quarantine/evidence và **không thay hash của logical event gốc**.
6. Việc tạo decision/outbox phải tuân theo một **unique key khác** và được commit atomically với state cần thiết.

Trong mã SQL dưới đây, các giá trị chỉ để minh họa. Chúng phải được **bind bằng tham số** trong ứng dụng thay vì ghép trực tiếp từ payload người dùng.

~~~sql
BEGIN;

-- Receipt vật lý: một receipt ID chỉ tồn tại đúng một lần.
INSERT INTO dq_raw_delivery_attempts (
    receipt_id, tenant_id, source_system,
    source_event_id, source_revision,
    payload_fingerprint, canonicalization_version,
    raw_object_ref, received_at
)
VALUES (
    'rcpt-551', 'A', 'ORDER_API',
    'E-9001', 1,
    'sha256:illustrative-canonical-digest',
    'PAYLOAD-CANON-v1',
    'secure-raw-ref:551', CURRENT_TIMESTAMP
)
ON CONFLICT (receipt_id) DO NOTHING;

-- Nếu có conflict receipt_id, PHẢI đọc lại receipt cũ
-- và so identity, hash, raw reference theo contract.
-- Không lấy rowCount=0 làm một ACK business thành công.

INSERT INTO dq_event_inbox (
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version, payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, first_received_at,
    last_received_at, processing_state
)
VALUES (
    'A', 'ORDER_API',
    'E-9001', 1,
    'PAYLOAD-CANON-v1',
    'sha256:illustrative-canonical-digest',
    'O-1001', 1,
    'rcpt-551', CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP, 'PENDING'
)
ON CONFLICT (
    tenant_id, source_system,
    source_event_id, source_revision
) DO NOTHING;

-- Đọc inbox dưới khóa row-level trong CÙNG transaction.
SELECT
    canonicalization_version,
    payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, processing_state,
    duplicate_receipt_count
FROM dq_event_inbox
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
FOR UPDATE;

-- Ứng dụng phải so với canonical payload đã validate:
-- A. inserted inbox row = 1 : FIRST_SEEN, tiếp tục validation.
-- B. inbox đã có, cùng fingerprint/version/identity :
--    EXACT_RETRY, không phát hành side effect lần hai.
-- C. inbox đã có, hash/identity khác:
--    KEY_PAYLOAD_CONFLICT, ghi case/evidence rồi quarantine.
-- D. inbox chưa xử lý xong:
--    tra state/resume có kiểm soát, không coi đã ACCEPT.

COMMIT;
~~~

**Lưu ý quan trọng về tính nguyên tử:** mã trên trình bày **khung giao dịch và bước kiểm**, không tự gọi nghiệp vụ trong SQL. Ứng dụng phải thực thi so sánh **trước khi COMMIT**, phân nhánh đúng vào record decision/quarantine và rollback nếu lỗi. Nếu một receipt ID được gửi lại khác payload, **receipt rowCount = 0** phải được kiểm tra riêng; không vì inbox insert được mà hợp pháp hóa receipt ID conflict. Bước cập nhật retry count phải chỉ thực hiện khi **receipt mới được chấp nhận và inbox row đã tồn tại với fingerprint giống nhau**.

### 11.2. Tăng retry counter mà không nhân logical event

Chỉ chạy **sau khi** đã phân loại `EXACT_RETRY` dưới khóa và xác nhận receipt mới:

~~~sql
UPDATE dq_event_inbox
SET
    duplicate_receipt_count = duplicate_receipt_count + 1,
    last_received_at = GREATEST(
        last_received_at, CURRENT_TIMESTAMP
    )
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
  AND canonicalization_version = 'PAYLOAD-CANON-v1'
  AND payload_fingerprint = 'sha256:illustrative-canonical-digest'
RETURNING
    duplicate_receipt_count, processing_state;
~~~

Nếu `UPDATE` trả **0 row**, không tự coi “đã dedupe” — có thể canonicalization version/hash khác hoặc event không tồn tại. Hệ thống phải báo `KEY_PAYLOAD_CONFLICT` hoặc `CHECK_ERROR` tùy bằng chứng. Không tăng retry count hai lần cho cùng một receipt ID khi consumer nhận lại câu trả lời không rõ ràng.

### 11.3. Tại sao cần transaction và unique constraint cả hai?

Hai worker W1 và W2 cùng nhận event `E-9001`:

~~~text
W1: INSERT inbox key E-9001/rev1 -> insert thành công
W2: INSERT inbox key E-9001/rev1 -> chờ/đụng UNIQUE
W1: kiểm và COMMIT
W2: ON CONFLICT DO NOTHING, SELECT FOR UPDATE
W2: so hash/version -> exact retry hoặc conflict
~~~

Không cần lock toàn bộ bảng nếu khóa event đúng; **unique constraint** là tuyến phòng thủ cuối cùng. Nếu ứng dụng đọc theo replica trễ thay vì primary ngay sau conflict, nó có thể chưa thấy bản ghi; cần đọc theo ràng buộc consistency phù hợp.

Nếu W1 **ROLLBACK**, W2 có thể trở thành first-seen và xử lý bình thường. Đây là lý do không dùng khóa **bộ nhớ trong một process** làm nguồn sự thật.

### 11.4. Phản ví dụ dễ xảy ra trong production

~~~sql
-- PHẢN VÍ DỤ: không an toàn với cùng key nhưng payload khác.
INSERT INTO dq_event_inbox (
    tenant_id, source_system,
    source_event_id, source_revision,
    canonicalization_version, payload_fingerprint,
    business_entity_id, business_entity_revision,
    first_receipt_id, first_received_at,
    last_received_at, processing_state
)
VALUES (
    'A', 'ORDER_API', 'E-9001', 1,
    'PAYLOAD-CANON-v1', 'sha256:DIFFERENT',
    'O-1001', 1, 'rcpt-552',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, 'PENDING'
)
ON CONFLICT DO NOTHING;

-- Một dòng ảnh hưởng = 0 KHÔNG có nghĩa dữ liệu giống nhau.
~~~

Nếu chỉ ghi metric `insert_affected_rows=0` rồi ACK, hệ thống **che xung đột về nội dung**. Tách ba metric: `exact_retry_count`, `same_key_payload_conflict_count` và `idempotency_store_error_count`.

## 12. PostgreSQL: quarantine một xung đột, không tạo nghìn case

### 12.1. Một case cho mỗi logical identity/revision đang tranh chấp

~~~sql
CREATE TABLE dq_event_conflict_cases (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL,
    first_fingerprint TEXT NOT NULL,
    last_conflicting_fingerprint TEXT NOT NULL,
    conflict_attempt_count BIGINT NOT NULL DEFAULT 1
        CHECK (conflict_attempt_count >= 1),
    first_evidence_ref TEXT NOT NULL,
    last_evidence_ref TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    quarantine_state TEXT NOT NULL CHECK (
        quarantine_state IN (
            'OPEN', 'UNDER_REVIEW', 'REVALIDATING',
            'RELEASED', 'REJECTED', 'ERASED_BY_POLICY'
        )
    ),
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_detected_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id, source_system,
        source_event_id, source_revision, policy_version
    )
);
~~~

**Không lưu nội dung payload nhạy cảm trong bảng case.** `first_evidence_ref` và `last_evidence_ref` phải là opaque references tới kho phù hợp với quyền truy cập và retention. Cần audit attempts riêng để giữ **tất cả** lần conflict, không chỉ hai refs trong bảng tổng.

### 12.2. Upsert conflict case idempotent theo receipt

Ở cấp case, `ON CONFLICT` giúp có **một case**, nhưng nếu retry chính thông điệp conflict đã ghi, **không được tăng `conflict_attempt_count` nhiều lần cho cùng receipt**. Vì vậy chỉ chạy upsert này **sau khi** lưu receipt ID mới và phân loại đây là lần nhận mới, chưa từng được audit:

~~~sql
INSERT INTO dq_event_conflict_cases (
    tenant_id, source_system,
    source_event_id, source_revision,
    first_fingerprint, last_conflicting_fingerprint,
    first_evidence_ref, last_evidence_ref,
    policy_version, quarantine_state,
    first_detected_at, last_detected_at
)
VALUES (
    'A', 'ORDER_API', 'E-9001', 1,
    'sha256:original', 'sha256:conflict',
    'secure-raw-ref:551', 'secure-raw-ref:552',
    'IH-DEDUP-v1', 'OPEN',
    CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (
    tenant_id, source_system,
    source_event_id, source_revision, policy_version
) DO UPDATE SET
    last_conflicting_fingerprint =
        EXCLUDED.last_conflicting_fingerprint,
    last_evidence_ref = EXCLUDED.last_evidence_ref,
    last_detected_at = EXCLUDED.last_detected_at,
    conflict_attempt_count =
        dq_event_conflict_cases.conflict_attempt_count + 1
RETURNING
    quarantine_state, conflict_attempt_count;
~~~

**Chưa đủ để bảo đảm đúng khi chạy độc lập.** Upsert cần nằm trong cùng transaction **chứng minh receipt mới**, hoặc dùng một `conflict_receipt_ledger` có unique receipt ID và chỉ update case từ những receipt được insert mới. Nếu không, retry application của câu `INSERT` trên sẽ tăng counter giả. Đừng gán `QUARANTINE→RELEASED` tự động chỉ vì bản thứ hai trùng hash sau lần sửa.

### 12.3. Quarantine là trạng thái có vòng đời

~~~text
OPEN
  -> UNDER_REVIEW
  -> CORRECTION_RECEIVED
  -> REVALIDATING
  -> RELEASED (chỉ khi tất cả mandatory rules/gates đạt)
  -> CLOSED / audit retained under policy

OPEN / UNDER_REVIEW
  -> REJECTED (conflict xác nhận không sửa được)
  -> ERASED_BY_POLICY (khi có quyền xóa hợp lệ)
~~~

`CORRECTION_RECEIVED` trong sơ đồ là **sự kiện vận hành**, không thuộc CHECK enum của bảng đơn giản; production có thể thêm trạng thái riêng hoặc event history. **Không mở vùng quarantine cho consumer** chỉ vì đã nhận correction; phải kiểm tra snapshot mới, side-effect ledger, quyền sử dụng, idempotency key và reconciliation.

## 13. PostgreSQL: upsert current không lùi revision

### 13.1. Thay current chỉ với version lớn hơn

Giả sử policy cho phép **revision tăng đơn điệu, không bắt buộc liền số**. Một event đã qua validation với `business_entity_revision=3` được áp dụng:

~~~sql
INSERT INTO dq_order_current (
    tenant_id, source_system, business_entity_id,
    business_entity_revision,
    last_source_event_id, last_source_revision,
    payload_fingerprint, amount_minor,
    currency, business_status,
    source_snapshot_id, changed_at
)
VALUES (
    'A', 'ORDER_API', 'O-1001',
    3, 'E-9003', 1,
    'sha256:canonical-rev3', 550000,
    'VND', 'PAID', 'DQ-SNAP-20261210',
    CURRENT_TIMESTAMP
)
ON CONFLICT (
    tenant_id, source_system, business_entity_id
) DO UPDATE SET
    business_entity_revision =
        EXCLUDED.business_entity_revision,
    last_source_event_id = EXCLUDED.last_source_event_id,
    last_source_revision = EXCLUDED.last_source_revision,
    payload_fingerprint = EXCLUDED.payload_fingerprint,
    amount_minor = EXCLUDED.amount_minor,
    currency = EXCLUDED.currency,
    business_status = EXCLUDED.business_status,
    source_snapshot_id = EXCLUDED.source_snapshot_id,
    changed_at = EXCLUDED.changed_at
WHERE dq_order_current.business_entity_revision <
      EXCLUDED.business_entity_revision
RETURNING
    business_entity_id,
    business_entity_revision,
    payload_fingerprint;
~~~

PostgreSQL sẽ serialize các update tranh chấp trên cùng PK và kiểm tra điều kiện `WHERE` trên row hiện hành. Revision thấp hơn **không được phép ghi đè** revision cao hơn.

### 13.2. Zero rows returned không tự là success

`RETURNING` trả 0 row có thể do:

- **Revision cũ** < current → `STALE_REVISION`; giữ event/audit, không overwrite.
- **Revision bằng** current, fingerprint **giống** → exact current replay/no-op.
- **Revision bằng** current, fingerprint **khác** → `ENTITY_REVISION_CONFLICT`, phải quarantine.
- Policy chưa cho phép bản ghi hoặc context snapshot sai → không được thực thi upsert ngay từ đầu.

Sau zero-row cần **đọc row current dưới lock/transaction thích hợp** để phân loại, không ACK bừa. Nếu ràng buộc yêu cầu revision **liền nhau**, còn phải phát hiện **GAP_IN_REVISION** và giữ pending khi nhận revision 3 trước revision 2.

### 13.3. Một current row không thay thế một history table

Ví dụ revision 1 là 500.000 VND, revision 2 sửa thành 550.000 VND:

~~~text
event_history:
  O-1001 rev1 = 500000 (lưu provenance)
  O-1001 rev2 = 550000 (correction có căn cứ)

order_current:
  O-1001 rev2 = 550000 (chỉ một row hiện hành)
~~~

Không áp `SELECT MAX(updated_at)` nếu nguồn có clock skew, batch replay hoặc bản ghi cần valid-time logic. `source_revision`/sequence chỉ có giá trị nếu producer **cam kết tính nhất quán của version**; event sourcing có nhiều entity streams hoặc concurrent writers phải giải quyết theo kiến trúc riêng.

## 14. PostgreSQL: decision và transactional outbox

### 14.1. Decision version có khóa riêng

~~~sql
CREATE TABLE dq_event_decisions (
    decision_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_event_id TEXT NOT NULL,
    source_revision BIGINT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    canonicalization_version TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'CHECK_ERROR', 'PENDING', 'SUPPRESSED'
        )
    ),
    decided_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id, source_system, source_event_id,
        source_revision, source_snapshot_id, policy_version
    )
);

CREATE TABLE dq_decision_outbox (
    outbox_event_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL REFERENCES
        dq_event_decisions(decision_id),
    tenant_id TEXT NOT NULL,
    business_operation_id TEXT,
    event_type TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    delivered_at TIMESTAMPTZ,
    UNIQUE (decision_id, event_type)
);
~~~

**Sự khác biệt giữa hai khóa:** `decision_id` xác định **một kết quả đánh giá trên event/revision/snapshot/policy**. `outbox_event_id` xác định **một notification/command nghiệp vụ cụ thể phát từ decision**. Nếu replay cùng decision, không được tạo outbox ID ngẫu nhiên khác.

**Quyền sử dụng luôn ưu tiên:** trước khi tạo outbox `CURATED_RECORD_READY` hoặc lệnh thanh toán, phải kiểm suppression/consent/security gates ở đúng tenant/usage. Một decision `ACCEPT` trong snapshot cũ không thể vượt lệnh erasure hiệu lực sau đó.

### 14.2. Decision và outbox phải được ghi cùng transaction

~~~sql
BEGIN;

INSERT INTO dq_event_decisions (
    decision_id, tenant_id, source_system,
    source_event_id, source_revision,
    source_snapshot_id, policy_version,
    canonicalization_version, payload_fingerprint,
    decision_state, decided_at
)
VALUES (
    'decision-A-E9001-v1-IH1',
    'A', 'ORDER_API', 'E-9001', 1,
    'DQ-SNAP-20261210', 'IH-DEDUP-v1',
    'PAYLOAD-CANON-v1',
    'sha256:illustrative-canonical-digest',
    'ACCEPT', CURRENT_TIMESTAMP
)
ON CONFLICT (decision_id) DO NOTHING;

-- BẮT BUỘC đọc lại decision để so:
-- source key/revision, snapshot, policy, fingerprint, action.
-- Nếu cùng decision ID nhưng khác dữ kiện -> CONFLICT,
-- không tiếp tục publish.

INSERT INTO dq_decision_outbox (
    outbox_event_id, decision_id, tenant_id,
    business_operation_id, event_type, created_at
)
SELECT
    'outbox-A-E9001-v1-curated',
    d.decision_id, d.tenant_id,
    NULL, 'CURATED_RECORD_READY', CURRENT_TIMESTAMP
FROM dq_event_decisions AS d
WHERE d.decision_id = 'decision-A-E9001-v1-IH1'
  AND d.decision_state IN ('ACCEPT', 'WARN')
  AND d.source_snapshot_id = 'DQ-SNAP-20261210'
  AND d.policy_version = 'IH-DEDUP-v1'
  AND d.payload_fingerprint =
      'sha256:illustrative-canonical-digest'
ON CONFLICT (outbox_event_id) DO NOTHING;

COMMIT;
~~~

Đây là **minh họa logic giao dịch**, không phải lời khẳng định query một mình đã kiểm mọi gate. Ứng dụng phải **kiểm điều kiện nguồn/identity/suppression, batch gate và conflict trong cùng transaction hoặc qua cơ chế atomic publish có version**. Nếu thấy `decision_id` đã tồn tại với fingerprint/action khác, phải rollback, ghi conflict vào workflow thích hợp và không tạo outbox.

Nếu transaction rollback, không được lưu outbox như thể decision đã thành công. Nếu commit thành công nhưng publisher crash, publisher có thể đọc lại outbox và **gửi lại cùng outbox_event_id**; consumer phải tự idempotent.

### 14.3. Outbox giúp gì và không giúp gì?

~~~text
DB transaction:
  VALIDATION_DECISION + OUTBOX_EVENT = atomic local commit

Outbox publisher:
  đọc event chưa delivered
  gửi event với SAME outbox_event_id
  ghi delivered_at hoặc retry có giới hạn

Consumer:
  kiểm consumer inbox / business effect ledger
  áp dụng nếu chưa từng xử lý
  commit cùng transaction local
~~~

Outbox khắc phục khoảng hở “đã ghi database nhưng chưa gửi message”, **không tạo exactly-once toàn hệ thống**. Khi publisher gửi thành công nhưng chưa kịp đánh dấu delivered, nó có thể gửi lại. Khi consumer dùng provider bên ngoài, idempotency phải được bảo vệ ở **business operation key/provider** và cần reconciliation.

## 15. PostgreSQL: consumer inbox và business-effect ledger

### 15.1. Chống event bị áp dụng hai lần trong cùng database

~~~sql
CREATE TABLE dq_consumer_inbox (
    consumer_name TEXT NOT NULL,
    outbox_event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (consumer_name, outbox_event_id)
);

CREATE TABLE dq_business_event_totals (
    tenant_id TEXT PRIMARY KEY,
    processed_events BIGINT NOT NULL DEFAULT 0
        CHECK (processed_events >= 0)
);
~~~

Một consumer có thể xử lý increment thống kê **chỉ khi insert được inbox key mới**, và trong **cùng transaction**:

~~~sql
BEGIN;

WITH claimed AS (
    INSERT INTO dq_consumer_inbox (
        consumer_name, outbox_event_id, processed_at
    )
    VALUES (
        'DQ-ANALYTICS', 'outbox-A-E9001-v1-curated',
        CURRENT_TIMESTAMP
    )
    ON CONFLICT (
        consumer_name, outbox_event_id
    ) DO NOTHING
    RETURNING outbox_event_id
)
INSERT INTO dq_business_event_totals (
    tenant_id, processed_events
)
SELECT 'A', 1
FROM claimed
ON CONFLICT (tenant_id) DO UPDATE
SET processed_events =
    dq_business_event_totals.processed_events
    + EXCLUDED.processed_events;

COMMIT;
~~~

Nếu outbox event được gửi lại, `claimed` không có row, nên `processed_events` **không tăng thêm**. Nếu transaction rollback, cả claim inbox và update business total đều rollback. Unique key còn phải được giữ đủ lâu theo replay policy.

**Giới hạn:** đây là ví dụ **cùng một PostgreSQL transaction**. Nếu business effect nằm ở một hệ thống khác hoặc event đã đổi identity khi replay, không thể áp dụng nguyên xi bảo đảm trên. Một business event khác nhau nhưng cùng payment operation vẫn cần ledger riêng.

### 15.2. Dedupe theo operation, không chỉ theo message

~~~sql
CREATE TABLE dq_business_effect_ledger (
    tenant_id TEXT NOT NULL,
    operation_type TEXT NOT NULL,
    business_operation_id TEXT NOT NULL,
    request_fingerprint TEXT NOT NULL,
    effect_state TEXT NOT NULL CHECK (
        effect_state IN (
            'NEW', 'IN_FLIGHT', 'UNKNOWN_EFFECT',
            'CONFIRMED', 'FAILED_FINAL', 'RECONCILE'
        )
    ),
    external_provider_ref TEXT,
    last_checked_at TIMESTAMPTZ,
    PRIMARY KEY (
        tenant_id, operation_type, business_operation_id
    )
);
~~~

Ví dụ một lệnh `CAPTURE_PAYMENT` có thể được kích hoạt từ hai outbox IDs khác nhau do upstream retry hoặc hai source. **Unique operation key** khiến chúng phải cùng đối chiếu tới **một business effect**. Nếu hai request dưới cùng operation key có **amount/currency/destination khác**, phải `OPERATION_PAYLOAD_CONFLICT` chứ không tái sử dụng outcome.

### 15.3. Khi gọi external provider bị timeout

~~~text
T0: ghi ledger operation PAY-4001 với fingerprint F
T1: gọi provider cùng idempotency token PAY-4001
T2: provider có thể đã capture; mạng timeout
T3: local ledger = UNKNOWN_EFFECT, không đánh dấu FAILED_FINAL
T4: tra provider bằng token/ref và đối soát kết quả
T5: nếu provider xác nhận đã capture -> CONFIRMED
    nếu xác nhận không áp dụng và retry được phép ->
       retry với CÙNG token theo contract provider
    nếu không rõ -> RECONCILE/ESCALATE, không tạo token mới
~~~

**Không tự gọi lại với key mới** vì nghĩ timeout đồng nghĩa provider chưa xử lý. Provider có thể không hỗ trợ giữ idempotency key đủ lâu; với giao dịch nghiêm trọng phải có reconciliation an toàn theo hợp đồng.

### 15.4. Consumer có thể crash ở nhiều điểm

| Điểm crash | Trạng thái | Cách phục hồi |
| --- | --- | --- |
| Trước khi insert consumer inbox | Chưa ghi tác động local. | Retry event như mới. |
| Sau insert inbox nhưng **trước local business update** trong transaction | Transaction rollback nếu chưa commit. | Retry, claim lại. |
| Sau local DB commit nhưng trước broker ACK | Kết quả local đã tồn tại. | Redelivery gặp unique inbox, không update nữa. |
| Sau khi external provider thực hiện nhưng trước local confirmation | `UNKNOWN_EFFECT`. | Đối soát provider, không phát lệnh mới tùy tiện. |
| Sau outbox publish nhưng trước `delivered_at` | Publisher có thể gửi lại. | Consumer idempotency key ổn định. |
| Sau restore mất dedupe store nhưng business ledger còn | Rủi ro history mismatch. | Kiểm đối soát/migration, không replay mù. |

## 16. PostgreSQL: profiling và tìm bản ghi trùng một cách đúng nghĩa

### 16.1. Lần nhận vật lý lặp so với logical event key

~~~sql
SELECT
    tenant_id, source_system,
    source_event_id, source_revision,
    COUNT(*) AS physical_receipt_count,
    COUNT(DISTINCT payload_fingerprint)
        AS distinct_payload_fingerprints,
    COUNT(*) FILTER (
        WHERE source_event_id IS NULL
           OR source_revision IS NULL
           OR payload_fingerprint IS NULL
    ) AS receipts_missing_identity_or_fingerprint,
    MIN(received_at) AS first_received_at,
    MAX(received_at) AS last_received_at
FROM dq_raw_delivery_attempts
WHERE received_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND received_at <  TIMESTAMPTZ '2026-12-11 00:00:00+07'
GROUP BY
    tenant_id, source_system,
    source_event_id, source_revision
HAVING COUNT(*) > 1
    OR COUNT(DISTINCT payload_fingerprint) > 1
    OR COUNT(*) FILTER (
        WHERE source_event_id IS NULL
           OR source_revision IS NULL
           OR payload_fingerprint IS NULL
    ) > 0
ORDER BY physical_receipt_count DESC;
~~~

**Kết quả là các nhóm receipt đáng kiểm tra**, không tự đếm “business duplicates”. Các row có `source_event_id=NULL` có thể bị gộp vào một nhóm theo NULL; **không coi chúng là cùng logical event**. Cần báo `INVALID_IDENTITY` theo từng receipt ID.

`COUNT(DISTINCT payload_fingerprint)` bỏ qua NULL, nên có cột **receipts_missing_identity_or_fingerprint** riêng. Một digest khác do **canonicalization_version khác** cũng không tự là payload business conflict; phải so ở cùng canonicalization contract hoặc re-canonicalize an toàn.

### 16.2. Kiểm tra business current uniqueness

~~~sql
-- Có ích cho kho phục vụ/warehouse không bảo vệ bằng PRIMARY KEY,
-- hoặc để kiểm tra sau migration. Bảng demo có PK nên không thể
-- có duplicate cùng khóa khi ràng buộc PostgreSQL còn hoạt động.
SELECT
    tenant_id, source_system, business_entity_id,
    COUNT(*) AS current_rows
FROM dq_order_current
GROUP BY tenant_id, source_system, business_entity_id
HAVING COUNT(*) > 1;
~~~

Khi query không trả row, chỉ biết **không có nhiều current rows cùng PK đã chọn**; vẫn có thể có **hai business entities khác ID nhưng là cùng một người/order thực**, hoặc duplicate side effect qua nguồn khác. Cần entity matching và reconciliation riêng.

### 16.3. Truy vấn tỷ lệ retry có mẫu số rõ

Nếu inbox có `duplicate_receipt_count` được cập nhật đúng theo **receipt mới duy nhất**, tính một chỉ số hoạt động:

~~~sql
SELECT
    tenant_id, source_system,
    COUNT(*) AS distinct_event_versions,
    SUM(duplicate_receipt_count)
        AS exact_retry_receipts_recorded,
    ROUND(
        100.0 * SUM(duplicate_receipt_count)
        / NULLIF(
            COUNT(*) + SUM(duplicate_receipt_count), 0
        ), 3
    ) AS exact_retry_pct_of_accepted_inbox_deliveries
FROM dq_event_inbox
GROUP BY tenant_id, source_system;
~~~

**Mẫu số trên chỉ phản ánh event versions trong inbox và exact retries đã thống kê.** Nó không bao gồm receipt invalid identity hoặc payload conflict bị đưa đi quarantine trước khi được tính vào inbox. Để đo **tỷ lệ retry trên toàn bộ transport receipts**, phải xuất phát từ `dq_raw_delivery_attempts` và phân loại mỗi receipt sau dedupe; không gọi hai tỷ lệ là một.

### 16.4. Phát hiện revision gaps và bản cập nhật đến muộn

~~~sql
WITH ordered_versions AS (
    SELECT
        tenant_id, source_system, business_entity_id,
        business_entity_revision,
        LAG(business_entity_revision) OVER (
            PARTITION BY
                tenant_id, source_system, business_entity_id
            ORDER BY business_entity_revision
        ) AS previous_revision
    FROM dq_event_inbox
)
SELECT
    tenant_id, source_system, business_entity_id,
    previous_revision, business_entity_revision
FROM ordered_versions
WHERE previous_revision IS NOT NULL
  AND business_entity_revision > previous_revision + 1;
~~~

Đây chỉ là **heuristic phát hiện khoảng nhảy số** từ các event versions đã nhận. Nó hữu ích **nếu contract quy định revision phải liền nhau**; nếu source cho phép bỏ version hoặc chỉ phát event khi field thay đổi thì gap không phải lỗi. Ngoài ra nếu nhiều event cùng một entity revision, phải điều chỉnh logic để lấy `DISTINCT` revisions trước khi dùng `LAG`.

## 17. Các quyết định fail-safe khi hệ thống kiểm tra hỏng

### 17.1. Không có kết quả không đồng nghĩa không có trùng

Một checker idempotency dùng database có thể timeout. Khi không thể biết event key đã tồn tại:

~~~text
event_identity_state = UNVERIFIED
idempotency_checker  = CHECK_ERROR
validation_result    = UNKNOWN
curated_publish      = HOLD
business_effect      = DO_NOT_EXECUTE_UNTIL_RECONCILED
~~~

Không nên:

~~~text
try lookup key
catch timeout -> assume absent -> INSERT + CAPTURE_PAYMENT
~~~

Đây là **fail-open nguy hiểm**. Với nghiệp vụ ảnh hưởng tiền, nếu không kiểm được idempotency store, hệ thống cần **hold/retry có giới hạn/escalate** chứ không thực hiện giao dịch theo giả định chưa từng thấy.

### 17.2. Phân biệt CHECK_ERROR và KEY_PAYLOAD_CONFLICT

| Trạng thái | Có bằng chứng gì? | Hành động minh họa |
| --- | --- | --- |
| `FIRST_SEEN` | Inbox key không tồn tại, insert/constraint thành công. | Chạy mandatory validation. |
| `EXACT_RETRY` | Inbox key tồn tại và canonical payload trùng. | Trả outcome cũ, không tạo business row. |
| `KEY_PAYLOAD_CONFLICT` | Key tồn tại, canonical payload mâu thuẫn. | Quarantine, evidence, báo producer. |
| `CHECK_ERROR` | Không thể đọc/ghi store hoặc verify hash. | Hold, không tự suy event absent. |
| `PENDING` | Inbox row có nhưng first attempt chưa hoàn tất kiểm tra. | Resume idempotent hoặc chờ owner/timeout policy. |
| `STALE_REVISION` | Event hợp lệ nhưng revision thấp hơn current. | Giữ lịch sử, không overwrite. |
| `SUPPRESSED` | Quyền hạn chế xử lý có căn cứ. | Không tái tạo dữ liệu khi replay/backfill. |

**Key conflict không phải checker outage.** Nếu cùng key và hash khác đã được xác minh, đó là **data contract violation** cần record-level handling. Nếu checker không truy cập được, đó là **lỗi quan sát/đo**, chưa thể khẳng định payload tốt hay xấu.

### 17.3. Không được đưa PENDING vào đếm PASS

Khi một inbox row ở `VALIDATING` quá lâu hoặc outbox publisher backlog lớn, dashboard **không** được chỉ hiển thị tỷ lệ invalid trên những event đã hoàn thành rồi gọi đó là completeness. Cần thêm:

- Số event `PENDING/VALIDATING`, tuổi lớn nhất/p95.
- Số nguồn kỳ vọng nhưng **không có manifest**, dù chưa có inbox row.
- Tỷ lệ decision/outbox coverage.
- Số external operations ở `UNKNOWN_EFFECT/RECONCILE`.

Với kỳ chưa complete, **không tự chuyển tất cả thành số 0 hoặc 100% đạt**; giữ trạng thái rõ ràng theo as-of.

## 18. Java 17+: tạo canonical fingerprint ổn định

Một event nhận từ JSON nên được **parse theo schema** rồi hash các trường có ý nghĩa nghiệp vụ, thay vì hash chuỗi raw JSON chứa thứ tự field/whitespace tùy ý.

Trong ví dụ này:

- Amount dùng **long minor units** (không dùng số thực tiền tệ).
- Thời gian là `Instant` đã parse và chuẩn hóa; không giữ local datetime thiếu zone.
- Mã tiền tệ phải được kiểm tra theo dạng chữ hoa ba ký tự; quy định loại tiền hợp lệ chi tiết vẫn thuộc rule domain riêng.
- Fingerprint có **canonicalization version** để không so nhầm hai phiên bản thuật toán.
- Các chuỗi được encode theo **độ dài byte trước nội dung**, không dùng dấu `|` có thể xuất hiện trong dữ liệu.
- Không hash `receipt_id`, `ingested_at` hay retry count vì chúng có thể thay đổi ở lần gửi lại cùng event.

### 18.1. Mã Java dùng SHA-256 trên canonical fields

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.HexFormat;

record CanonicalOrderEvent(
        String canonicalizationVersion,
        String eventType,
        String businessEntityId,
        long businessEntityRevision,
        long amountMinor,
        String currency,
        Instant occurredAt) {}

final class CanonicalPayloadHasher {
    private static void writeField(
            DataOutputStream out, String value)
            throws IOException {
        byte[] bytes = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(bytes.length);
        out.write(bytes);
    }

    static String fingerprint(CanonicalOrderEvent event) {
        if (event == null
                || event.canonicalizationVersion() == null
                || event.canonicalizationVersion().isBlank()
                || event.eventType() == null
                || event.eventType().isBlank()
                || event.businessEntityId() == null
                || event.businessEntityId().isBlank()
                || event.businessEntityRevision() < 1
                || event.amountMinor() < 0
                || event.currency() == null
                || !event.currency().matches("[A-Z]{3}")
                || event.occurredAt() == null) {
            throw new IllegalArgumentException(
                    "Invalid canonical event input");
        }

        try {
            ByteArrayOutputStream buffer =
                    new ByteArrayOutputStream();
            try (DataOutputStream out =
                    new DataOutputStream(buffer)) {
                writeField(
                    out, event.canonicalizationVersion());
                writeField(out, event.eventType());
                writeField(out, event.businessEntityId());
                out.writeLong(event.businessEntityRevision());
                out.writeLong(event.amountMinor());
                writeField(out, event.currency());
                // Instant.toString() tạo biểu diễn UTC chuẩn
                // cho cùng Instant, không chứa session timezone.
                writeField(out, event.occurredAt().toString());
                out.flush();
            }
            MessageDigest digest =
                    MessageDigest.getInstance("SHA-256");
            return "sha256:" + HexFormat.of().formatHex(
                    digest.digest(buffer.toByteArray()));
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                    "Required SHA-256 implementation missing", e);
        }
    }
}
~~~

### 18.2. Dùng cùng canonical event cho retry

~~~java
import java.time.Instant;
import java.time.OffsetDateTime;

CanonicalOrderEvent p1 = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    2,
    550_000L,
    "VND",
    Instant.parse("2026-12-10T01:00:00Z")
);

CanonicalOrderEvent p2 = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    2,
    550_000L,
    "VND",
    OffsetDateTime.parse(
        "2026-12-10T08:00:00+07:00").toInstant()
);

String h1 = CanonicalPayloadHasher.fingerprint(p1);
String h2 = CanonicalPayloadHasher.fingerprint(p2);
// h1.equals(h2) == true:
// cùng UTC instant, cùng canonical fields.

CanonicalOrderEvent correction = new CanonicalOrderEvent(
    "PAYLOAD-CANON-v1",
    "ORDER_PAID",
    "O-1001",
    3,
    600_000L,
    "VND",
    Instant.parse("2026-12-10T01:00:00Z")
);
// Fingerprint của correction khác, và revision 3 cũng khác.
~~~

**Ranh giới của ví dụ:**

1. Không cho nguồn tự chọn `canonicalizationVersion` tùy tiện; đó là phiên bản **mapper được hệ thống phê duyệt**.
2. `occurredAt` là thời điểm nghiệp vụ có trong payload nếu contract yêu cầu. Nếu producer thay timestamp giữa hai retry dù operation thực sự giống, chính sách phải quyết định có coi nó là field semantic hay không; **không tự bỏ timestamp** để giảm conflict.
3. `writeField` length-prefix trên UTF-8 tránh nhập nhằng khi field chứa dấu phân tách, nhưng không xử lý mọi quy tắc Unicode/case/nullable. Khi cần, xây dựng **canonical schema** được kiểm thử liên ngôn ngữ.
4. Việc hash **không xác minh** payment đúng, consent hợp lệ hay business ID độc nhất; cần rule riêng.
5. Không log input values/hashes chứa liên hệ tới PII mà không có chính sách truy cập/retention.
6. Với nguồn dùng `BigDecimal`, cần quy tắc minor units/rounding được chuẩn hóa theo currency; không dùng `double` để tính amount hash.

## 19. Java 17+: phân loại retry, conflict và correction

Hàm sau giữ logic phân loại **thuần**, không thay đổi database. Tầng persistence phải thực hiện giao thức khóa + giao dịch trong phần 11, rồi đưa trạng thái đã được đọc có consistency phù hợp vào hàm.

### 19.1. Định nghĩa decision có lý do

~~~java
import java.util.Objects;

record EventIdentity(
        String tenantId,
        String sourceSystem,
        String sourceEventId,
        long sourceRevision) {}

record IncomingEnvelope(
        EventIdentity key,
        String canonicalizationVersion,
        String payloadFingerprint,
        String businessEntityId,
        long businessEntityRevision) {}

record ExistingInboxEvent(
        EventIdentity key,
        String canonicalizationVersion,
        String payloadFingerprint,
        String businessEntityId,
        long businessEntityRevision,
        String processingState) {}

record CurrentEntity(
        String tenantId,
        String sourceSystem,
        String businessEntityId,
        long businessEntityRevision,
        String payloadFingerprint) {}

enum IdempotencyVerdict {
    FIRST_SEEN,
    NEW_ENTITY_REVISION,
    EXACT_RETRY,
    RETRY_IN_PROGRESS,
    KEY_PAYLOAD_CONFLICT,
    ENTITY_REVISION_CONFLICT,
    ENTITY_REVISION_REPLAY,
    STALE_REVISION,
    SUPPRESSED
}

record IdempotencyDecision(
        IdempotencyVerdict verdict,
        boolean mayContinueToValidation,
        boolean mustHold,
        String reasonCode) {}

final class EventDedupePolicy {
    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    static IdempotencyDecision classify(
            IncomingEnvelope incoming,
            ExistingInboxEvent alreadyInInbox,
            CurrentEntity currentEntity,
            boolean approvedSuppression) {

        if (incoming == null || incoming.key() == null) {
            throw new IllegalArgumentException(
                    "Event identity is required");
        }
        EventIdentity key = incoming.key();
        if (!present(key.tenantId())
                || !present(key.sourceSystem())
                || !present(key.sourceEventId())
                || key.sourceRevision() < 1
                || !present(incoming.canonicalizationVersion())
                || !present(incoming.payloadFingerprint())
                || !present(incoming.businessEntityId())
                || incoming.businessEntityRevision() < 1) {
            throw new IllegalArgumentException(
                    "Invalid identity or canonical fingerprint");
        }

        // approvedSuppression đến từ registry quyền đã xác minh,
        // không phải một Boolean từ payload producer.
        if (approvedSuppression) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.SUPPRESSED,
                    false, true, "APPROVED_SUPPRESSION");
        }

        if (alreadyInInbox != null) {
            if (!key.equals(alreadyInInbox.key())) {
                throw new IllegalArgumentException(
                        "Inbox entry belongs to another event");
            }
            boolean samePayload =
                    Objects.equals(
                        incoming.canonicalizationVersion(),
                        alreadyInInbox.canonicalizationVersion())
                    && Objects.equals(
                        incoming.payloadFingerprint(),
                        alreadyInInbox.payloadFingerprint())
                    && Objects.equals(
                        incoming.businessEntityId(),
                        alreadyInInbox.businessEntityId())
                    && incoming.businessEntityRevision()
                        == alreadyInInbox.businessEntityRevision();

            if (!samePayload) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.KEY_PAYLOAD_CONFLICT,
                        false, true, "SAME_EVENT_KEY_DIFFERENT_BODY");
            }
            String state = alreadyInInbox.processingState();
            if ("PENDING".equals(state)
                    || "VALIDATING".equals(state)
                    || "CHECK_ERROR".equals(state)) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.RETRY_IN_PROGRESS,
                        false, true, "PREVIOUS_DECISION_NOT_FINAL");
            }
            if (!"ACCEPTED".equals(state)
                    && !"QUARANTINED".equals(state)
                    && !"REJECTED".equals(state)) {
                throw new IllegalArgumentException(
                        "Invalid stored inbox state");
            }
            return new IdempotencyDecision(
                    IdempotencyVerdict.EXACT_RETRY,
                    false, "QUARANTINED".equals(state),
                    "RETURN_STORED_RESULT");
        }

        if (currentEntity == null) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.FIRST_SEEN,
                    true, false, "NO_EXISTING_INBOX_OR_ENTITY");
        }
        if (!Objects.equals(
                    key.tenantId(), currentEntity.tenantId())
                || !Objects.equals(
                    key.sourceSystem(),
                    currentEntity.sourceSystem())
                || !Objects.equals(
                    incoming.businessEntityId(),
                    currentEntity.businessEntityId())) {
            throw new IllegalArgumentException(
                    "Current entity belongs to another scope");
        }

        long version = incoming.businessEntityRevision();
        long currentVersion =
                currentEntity.businessEntityRevision();
        if (version < currentVersion) {
            return new IdempotencyDecision(
                    IdempotencyVerdict.STALE_REVISION,
                    false, false, "KEEP_HISTORY_NO_CURRENT_OVERWRITE");
        }
        if (version == currentVersion) {
            if (Objects.equals(
                    incoming.payloadFingerprint(),
                    currentEntity.payloadFingerprint())) {
                return new IdempotencyDecision(
                        IdempotencyVerdict.ENTITY_REVISION_REPLAY,
                        false, false, "CURRENT_ENTITY_ALREADY_SAME");
            }
            return new IdempotencyDecision(
                    IdempotencyVerdict.ENTITY_REVISION_CONFLICT,
                    false, true, "SAME_ENTITY_REVISION_DIFFERENT_BODY");
        }
        return new IdempotencyDecision(
                IdempotencyVerdict.NEW_ENTITY_REVISION,
                true, false, "VALIDATE_NEWER_ENTITY_REVISION");
    }
}
~~~

**Những điều hàm không tự làm:**

- `mayContinueToValidation=true` **không phải ACCEPT để publish**. Phải chạy mọi rule bắt buộc, kiểm source manifest/gates và ghi decision transactionally.
- `EXACT_RETRY` phải trả **quyết định cũ** (có thể QUARANTINED/REJECTED), không tự đổi thành ACCEPT.
- `RETRY_IN_PROGRESS` không phải “retry bị lỗi dữ liệu”; có thể resume checker một cách idempotent sau timeout policy, cần lease/fencing để tránh hai worker cùng thực thi side effect.
- Hàm chưa kiểm **business operation ledger**; event ID mới với cùng payment operation ID có thể vẫn gây duplicate financial effect nếu không có khóa operation cấp doanh nghiệp.
- `ENTITY_REVISION_REPLAY` chỉ là so fingerprint ở current. Khi các event khác nhau có cùng entity revision mà body giống, hệ thống vẫn có thể cần lưu lịch sử event riêng; không tự xóa receipt/evidence.
- `STALE_REVISION` không đồng nghĩa record sai. Event có thể đúng và chỉ đến muộn; vẫn cần time-based correction policy/retention.
- `approvedSuppression` ưu tiên trên mọi verdict. Reprocess không được khôi phục dữ liệu bị hạn chế.

### 19.2. Chạy thử các nhánh chính

~~~java
EventIdentity identity =
    new EventIdentity("A", "ORDER_API", "E-9001", 1);
IncomingEnvelope incoming = new IncomingEnvelope(
    identity, "PAYLOAD-CANON-v1", "sha256:abc",
    "O-1001", 1);

IdempotencyDecision first = EventDedupePolicy.classify(
    incoming, null, null, false);
// FIRST_SEEN, mayContinueToValidation=true.

ExistingInboxEvent same = new ExistingInboxEvent(
    identity, "PAYLOAD-CANON-v1", "sha256:abc",
    "O-1001", 1, "ACCEPTED");
IdempotencyDecision retry = EventDedupePolicy.classify(
    incoming, same, null, false);
// EXACT_RETRY: không tạo outbox hoặc side effect lần hai.

ExistingInboxEvent conflicting = new ExistingInboxEvent(
    identity, "PAYLOAD-CANON-v1", "sha256:xyz",
    "O-1001", 1, "ACCEPTED");
IdempotencyDecision conflict = EventDedupePolicy.classify(
    incoming, conflicting, null, false);
// KEY_PAYLOAD_CONFLICT: giữ lại để đối soát.

CurrentEntity newerCurrent = new CurrentEntity(
    "A", "ORDER_API", "O-1001", 3, "sha256:rev3");
IdempotencyDecision stale = EventDedupePolicy.classify(
    incoming, null, newerCurrent, false);
// STALE_REVISION: event history được giữ, current không lùi.
~~~

**Chú ý khi kiểm thử:** hàm không tạo idempotency store thật và không chống race chỉ bằng phép so sánh trong bộ nhớ. Test integration phải chạy **hai kết nối database đồng thời** để chứng minh ràng buộc UNIQUE và transaction có hiệu lực.

## 20. Thiết kế concurrency: worker leases, fencing và backoff

### 20.1. Hai worker có thể cùng thấy inbox PENDING

Sau khi tạo inbox row, W1 đang validation thì crash. W2 nhận retry, thấy `processing_state='PENDING'`. Nếu W2 lập tức thực hiện lại mọi side effect, có thể trùng với W1 vừa phục hồi.

Một cách quản lý:

~~~text
event_key                 = A/ORDER_API/E-9001/rev1
processing_state          = VALIDATING
lease_owner               = worker-17
lease_expires_at          = 2026-12-10T03:00:30Z
fencing_token             = 42
~~~

- **Lease** có hạn cho phép worker khác nhận việc sau khi owner cũ không còn sống.
- **Fencing token** tăng đơn điệu khi giành ownership; các cập nhật/publish phải kiểm token hiện hành.
- **Timeout/lease không chứng minh side effect chưa diễn ra**. Với payment, vẫn phải dựa vào business operation key/provider reconciliation.
- Không phụ thuộc **wall-clock của máy worker** để chứng minh quyền ghi nếu đồng hồ lệch; dùng server-managed timestamps và conditional updates phù hợp.
- Có giới hạn retry và backoff; poison message phải được chuyển sang quarantine/dead-letter có owner, không lặp vô hạn.

### 20.2. Rủi ro ABA và lost update

Nếu worker A đọc `PENDING`, worker B chuyển `ACCEPTED`, rồi A ghi lại `PENDING` từ snapshot cũ, state bị **lùi**. Cần:

~~~sql
-- Ví dụ update có điều kiện:
UPDATE dq_event_inbox
SET processing_state = 'ACCEPTED'
WHERE tenant_id = 'A'
  AND source_system = 'ORDER_API'
  AND source_event_id = 'E-9001'
  AND source_revision = 1
  AND processing_state = 'VALIDATING'
RETURNING processing_state;
~~~

Nếu `RETURNING` rỗng, trạng thái đã đổi hoặc context không khớp — không cố ép bằng update vô điều kiện. Production cần **fencing/version** mạnh hơn nếu nhiều worker tranh chấp, không xem một cột state là đầy đủ cho mọi chuyển trạng thái.

### 20.3. Idempotency được kiểm ở ranh giới side effect

Một job có thể an toàn với `UPSERT` ở DB nhưng vẫn **gửi email hai lần** nếu:

~~~text
upsert order success
send confirmation email
crash before marking sent
retry: upsert no-op
send confirmation email again
~~~

Cần một **notification business operation key** bền vững, outbox ổn định, consumer inbox hoặc provider idempotency, và reconciliation theo loại side effect. Không lấy “DB upsert không thêm dòng” làm bằng chứng mọi thứ đã exactly-once.

## 21. Quy trình end-to-end cho pipeline DATA_QUALITY

### 21.1. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A[Nhận raw receipt với tenant/source] --> B[Kiểm security, suppression và identity contract]
    B --> C{Được phép xử lý và key hợp lệ?}
    C -->|Privacy block| D[SUPPRESSED: không release]
    C -->|Invalid key| E[REJECT hoặc QUARANTINE identity]
    C -->|Hợp lệ| F[Lưu receipt idempotent, kiểm fingerprint]
    F --> G{Inbox store truy cập được?}
    G -->|Không| H[CHECK_ERROR: HOLD, không thực hiện effect]
    G -->|Có| I[Unique event inbox + SELECT FOR UPDATE]
    I --> J{Key/revision đã tồn tại?}
    J -->|Có, cùng fingerprint| K[EXACT_RETRY: trả outcome cũ]
    J -->|Có, khác fingerprint| L[KEY_PAYLOAD_CONFLICT: quarantine]
    J -->|Chưa| M[Kiểm entity revision và business operation]
    M --> N{Revision và operation hợp lệ?}
    N -->|Cũ| O[Giữ history, không overwrite current]
    N -->|Xung đột/unknown| P[QUARANTINE hoặc RECONCILE]
    N -->|Hợp lệ| Q[Chạy mandatory DQ rules]
    Q --> R{Kết quả rule đã đủ?}
    R -->|PENDING/CHECK_ERROR| H
    R -->|FAIL critical/conflict| P
    R -->|ACCEPT/WARN theo usage| S[Decision + Outbox cùng transaction]
    S --> T{Batch, source manifest và security gates đạt?}
    T -->|Không| U[Giữ chưa publish, giữ evidence]
    T -->|Có| V[Publish outbox ID ổn định]
    V --> W[Consumer inbox + effect ledger]
    W --> X{External effect rõ trạng thái?}
    X -->|UNKNOWN_EFFECT| Y[Đối soát provider, không tạo token mới]
    X -->|CONFIRMED| Z[Hoàn tất, audit và giám sát]
    K --> Z
    H --> AA[Retry checker có giới hạn, không fail-open]
    L --> AB[Correction/review và revalidate theo version mới]
    P --> AB
    AB --> B
~~~

Sơ đồ là **logic kiểm soát**. Một record bị `ACCEPT` ở mức rule chỉ được publish nếu **batch/product gate** cũng đạt, không có quyền chặn và outbox là quyết định mới được phép gửi. `EXACT_RETRY` trả lại kết quả cũ, **không tạo quyết định/command mới**.

### 21.2. Điểm đặt kiểm soát

| Thời điểm | Kiểm soát bắt buộc | Evidence cần lưu |
| --- | --- | --- |
| Trước ghi nhận | Authentication/tenant, quyền xử lý, syntax của key, namespace. | Producer, receipt ID, source contract version. |
| Khi nhận raw | Receipt identity không trùng, raw ref an toàn, source time/ingest time. | Receipt ledger và hash raw nếu phù hợp. |
| Trước logical inbox | Canonical mapping, event/revision key, fingerprint. | Canonicalization version và event identity. |
| Khi inbox conflict | Database UNIQUE, lock/transaction, so canonical fields. | First payload ref, conflicting ref, reason code. |
| Trước cập nhật current | Source/entity revision, mandatory DQ rules, suppression. | Rule outcomes, source snapshot, previous version. |
| Trước publish | Source expected manifest, record decision, product gates. | Run manifest, decision ID, approvals. |
| Trước external effect | Business operation ledger, provider token, quyền sử dụng. | Stable effect key, fingerprint, external reference. |
| Khi retry/backfill | Replay scope, policy version, source identity và quyền xóa. | Backfill run, old/new snapshot, audit. |

### 21.3. Retry không tự sửa chất lượng dữ liệu

Nếu raw payload `currency='??'` được gửi lại 100 lần y hệt:

~~~text
100 physical delivery attempts
1 logical event identity
1 payload fingerprint
1 validation decision REJECT / QUARANTINE
0 curated records released
0 payment side effects
~~~

Không được tăng `invalid_business_records` lên 100 nếu metric định nghĩa theo **logical event**. Có thể tăng `invalid_delivery_attempts` lên 100 để báo producer đang retry một poison message, nhưng hai metric này dùng **mẫu số khác nhau**.

Nếu producer sửa thành `currency='VND'` nhưng vẫn gửi **cùng event ID và cùng revision** trái contract, đó là **key–payload conflict**, không phải “retry đã sửa thành công”. Cần source revision mới hoặc giao thức correction được duyệt.

## 22. Nạp bù, replay và dữ liệu đến muộn

### 22.1. Ba loại chạy lại

| Loại | Ví dụ | Được thay business identity không? | Điều phải giữ |
| --- | --- | --- | --- |
| **Retry** | Broker gửi lại `E-9001/rev1` sau timeout. | **Không**. | Same event ID/revision, fingerprint, effect key. |
| **Replay/backfill** | Nạp lại tháng 10 từ raw do sửa pipeline. | **Không** đối với events cũ. | Same identity/revision, new run ID, no new side effect. |
| **Correction** | Source xác nhận amount đúng là 600.000 thay 550.000. | Entity ID giữ, **revision tăng** theo contract. | Provenance cả hai versions, revalidation và restatement. |

**Run ID không phải business event ID.** Một backfill mang `run_id='BACKFILL-DEC'` không được gắn thêm chuỗi này vào **logical_event_key** rồi coi mọi event cũ trở thành event mới.

### 22.2. Out-of-order không mặc định là duplicate

~~~text
10:01 nhận entity revision 1
10:02 nhận entity revision 3
10:04 nhận entity revision 2
~~~

Với contract “revision tăng đơn điệu nhưng có thể không liền”, current sau 10:02 là revision 3. Revision 2 đến 10:04 phải được lưu lịch sử và kiểm nguồn nhưng **không được ghi đè current**.

Với contract **revision bắt buộc liền**, revision 3 đến trước revision 2 có thể được giữ `PENDING_GAP` thay vì cập nhật ngay, tùy rủi ro. Hệ thống phải phân biệt:

- **Valid-time correction**: sửa giá trị có hiệu lực tại thời điểm nghiệp vụ khác.
- **Processing-time arrival**: chỉ cho biết lúc pipeline nhìn thấy event.
- **Source commit/sequence**: có thể giúp suy thứ tự nếu nguồn cam kết.

Không dùng `MAX(received_at)` làm mặc định cho “giá trị đúng mới nhất”, vì bản phát lại có thể đến rất muộn.

### 22.3. Giữ các lần đánh giá theo as-of

Ví dụ báo cáo ngày 09/12 đã chốt lúc 08:00. Một source gửi correction lúc 11:00:

~~~text
old_decision:
  as_of = 2026-12-10 08:00 Asia/Ho_Chi_Minh
  completeness_state = MISSING_AT_DEADLINE

new_decision:
  as_of = 2026-12-10 11:30 Asia/Ho_Chi_Minh
  completeness_state = CORRECTED_AFTER_DEADLINE
  current_entity_revision = 2
~~~

Không được sửa `MISSING_AT_DEADLINE` thành `ON_TIME` trong run cũ. Một snapshot mới có thể phản ánh **đã đầy đủ hơn** nhưng timeliness tại deadline **không thay đổi**.

### 22.4. Backfill và erasure/suppression

Một bản backup cũ có thể chứa email mà người dùng đã yêu cầu xóa hoặc hạn chế sử dụng. Khi replay/backfill:

1. Kiểm **suppression registry có hiệu lực**, kể cả sau khi restore từ backup.
2. Không tái tạo dữ liệu bị cấm vào curated, cache, search index hoặc quarantine thông thường.
3. Nếu luật/quy trình cho phép giữ tombstone, lưu **tối thiểu metadata cần thiết** để ngăn reappearance, có quyền truy cập phù hợp.
4. Không lấy “idempotency hash” như lý do để giữ PII vô hạn.
5. Log sự kiện erasure/restriction và đối soát downstream theo quy định.

**Tính lũy đẳng phải tôn trọng quyền sử dụng**: reprocess thành công về kỹ thuật không được phép phá chính sách privacy.

## 23. Có hay không nên dedupe bằng SQL DISTINCT?

### 23.1. `DISTINCT` hữu ích ở đúng scope

`SELECT DISTINCT` có thể là một công cụ profiling cho các bản sao giống nhau trong **tập dữ liệu trung gian**. Nhưng nếu dùng làm chính sách ingestion toàn cục:

~~~sql
-- PHẢN VÍ DỤ: các order hợp lệ có thể cùng amount/currency.
SELECT DISTINCT customer_id, amount_minor, currency
FROM raw_payment_events;
~~~

Hai payment hợp lệ của cùng customer với cùng số tiền sẽ bị **gộp mất**. Query cũng không giải quyết:

- Same event key nhưng amount mâu thuẫn.
- Correction revision mới.
- Business operation đã gọi provider hai lần.
- Join fanout.
- Không có source manifest.

### 23.2. Window-function dedupe chỉ khi đã có ordering rule

Ví dụ để **profiling candidates**:

~~~sql
WITH ranked AS (
    SELECT
        receipt_id, tenant_id, source_system,
        source_event_id, source_revision,
        payload_fingerprint, received_at,
        ROW_NUMBER() OVER (
            PARTITION BY
                tenant_id, source_system,
                source_event_id, source_revision
            ORDER BY received_at, receipt_id
        ) AS receipt_rank
    FROM dq_raw_delivery_attempts
    WHERE source_event_id IS NOT NULL
      AND source_revision IS NOT NULL
)
SELECT *
FROM ranked
WHERE receipt_rank > 1
ORDER BY tenant_id, source_system,
         source_event_id, source_revision, receipt_rank;
~~~

**Chỉ là danh sách receipts thứ hai trở đi trong mỗi key**, không chứng minh chúng là exact retries. Trước khi loại phải so **payload_fingerprint và canonicalization_version**, kiểm conflict và nhận diện correction. `ROW_NUMBER` trên `received_at` không chứng minh record đầu tiên đúng hơn bản thứ hai.

### 23.3. Vì sao không được dùng `MAX(updated_at)` ở mọi nơi?

Nếu producer clock chạy nhanh 10 phút, một phiên bản cũ có `source_updated_at` lớn hơn bản sửa thật. Nếu backfill mới chạy, `ingested_at` của event cũ cũng lớn hơn event mới. Chọn “last write wins” theo timestamp không được xác minh có thể **phá accuracy/consistency**.

Chỉ dùng timestamp ordering khi hợp đồng nguồn đảm bảo ý nghĩa, clock trust và xung đột được xử lý. Trong trường hợp còn nghi ngờ, **CONFLICT_REVIEW** tốt hơn tự bịa một survivor.

## 24. Giám sát sự cố trùng và lũy đẳng

### 24.1. Bảng chỉ số

| Metric | Tử số/mẫu số hoặc đơn vị | Cảnh báo điều gì? |
| --- | --- | --- |
| `physical_delivery_count` | Số receipt IDs trong kỳ. | Lưu lượng transport thật, gồm retries. |
| `distinct_logical_event_versions` | Số `tenant/source/event ID/revision` hợp lệ. | Số event versions được phân biệt. |
| `exact_retry_receipt_rate` | Exact retry receipts / physical receipts đã phân loại. | Producer/broker redelivery tăng. |
| `key_payload_conflict_count` | Số event identities có hơn một canonical payload mâu thuẫn. | Vi phạm idempotency contract. |
| `invalid_identity_count` | Receipt thiếu/sai khóa theo contract. | Producer không cung cấp identity đáng tin. |
| `duplicate_business_effect_count` | Operations có side effect thực sự >1 được xác minh. | Critical risk, không được che trong retry rate. |
| `event_inbox_check_error_count` | Lần xử lý không kiểm được inbox store. | Fail-open risk; theo dõi breaker/hold. |
| `pending_inbox_age_p95` | p95 tuổi các event `PENDING/VALIDATING`. | Worker stuck, lease, backlog. |
| `quarantine_unique_cases` | Cases đang mở theo event identity/version. | Backlog xung đột có owner. |
| `quarantine_retry_attempts` | Số lần nhận lại/quá số retry cap. | Poison message hoặc producer loop. |
| `current_row_uniqueness_violations` | Business keys có >1 current row tại kho phục vụ. | Dữ liệu phục vụ bị trùng. |
| `stale_revision_count` | Số events đến có revision thấp hơn current. | Late/out-of-order delivery; không tự là lỗi. |
| `entity_revision_conflict_count` | Cùng entity revision nhưng payload khác. | Source ordering/contract error. |
| `consumer_inbox_duplicate_count` | Outbox messages đã thấy trước ở consumer. | Redelivery hoặc publisher retry. |
| `unknown_external_effect_age` | Tuổi operations trạng thái `UNKNOWN_EFFECT`. | Rủi ro không rõ tiền đã chuyển/chưa. |
| `decision_coverage_pct` | Logical event versions có decision / logical event versions được kỳ vọng. | Không để unprocessed events biến mất. |
| `required_source_manifest_coverage` | Sources COMPLETE / sources bắt buộc theo registry. | Phát hiện cả nguồn không gửi dữ liệu. |
| `replay_side_effect_violation_count` | Số side effects phát sinh thêm khi replay, được xác nhận. | Đánh giá bất biến idempotency. |
| `timeliness_breach_count` | Events quá hạn ready theo expected deadline. | Retry/backfill không được làm đẹp SLA cũ. |

Không dùng một con số “duplicate rate” không có grain. Phải ghi rõ tỷ lệ đang đo:

- **duplicate deliveries** trên physical receipts;
- **logical duplicates/conflicts** trên event identities;
- **duplicate current rows** trên business entity keys;
- **duplicate side effects** trên business operations.

Các tỷ lệ này **không thay thế cho nhau**.

### 24.2. Ngưỡng cần có độ trọng yếu

- Một `double-charge` đã xác nhận có thể kích hoạt **critical incident ngay** dù chỉ 1 case.
- Exact retries tăng 5% có thể chỉ do broker/network, ưu tiên reliability investigation, **không tự xóa raw**.
- Same-key payload conflict tăng sau deploy có thể là source đổi schema/revision contract; cần tra deployment và evidence.
- Inbox `CHECK_ERROR` tăng cần cảnh báo khả năng đo; không xem reject giảm là chất lượng cải thiện.
- Quarantine backlog và retry attempts tăng có thể là **poison-message loop**, không coi số bản ghi đã ACCEPT cao là ổn.
- Nguồn bắt buộc không gửi được bất kỳ event nào phải xuất hiện trên expected manifest dashboard.

Ngưỡng cần **được owner phê duyệt** và hiệu chuẩn theo nguồn, độ quan trọng nghiệp vụ, thời gian quan sát, cỡ mẫu, chi phí false alarms và mức hậu quả.

### 24.3. SQL: hiển thị nguồn vắng mặt

Giả sử `ORDER_API` và `BANK_SETTLEMENT` là hai nguồn **bắt buộc** trong cửa sổ này. CTE sau chỉ minh họa expected source registry; production phải lấy từ hợp đồng lịch hoạt động đã version hóa:

~~~sql
WITH expected_sources(tenant_id, source_system) AS (
    VALUES
        ('A', 'ORDER_API'),
        ('A', 'BANK_SETTLEMENT')
),
received AS (
    SELECT
        tenant_id, source_system,
        COUNT(*) AS physical_receipts
    FROM dq_raw_delivery_attempts
    WHERE received_at >=
        TIMESTAMPTZ '2026-12-10 00:00:00+07'
      AND received_at <
        TIMESTAMPTZ '2026-12-11 00:00:00+07'
    GROUP BY tenant_id, source_system
)
SELECT
    e.tenant_id, e.source_system,
    r.physical_receipts,
    CASE
        WHEN r.source_system IS NULL
            THEN 'NO_RECEIPTS_OBSERVED'
        ELSE 'RECEIPTS_OBSERVED_NOT_NECESSARILY_COMPLETE'
    END AS preliminary_state
FROM expected_sources AS e
LEFT JOIN received AS r
  ON r.tenant_id = e.tenant_id
 AND r.source_system = e.source_system;
~~~

**Đừng gọi `NO_RECEIPTS_OBSERVED` là “0 events hợp lệ”.** Nếu source được kỳ vọng gửi nhưng chưa tới, đó có thể là `PENDING` trước deadline, `MISSING_MANIFEST` sau deadline hoặc nguồn có thể hợp lệ gửi **0 event** theo explicit empty manifest. Cần manifest/watermark/business calendar để kết luận.

### 24.4. Dedupe có thể làm điểm DQ tăng giả

Nếu producer mất 100 events nhưng gửi lại 100 events cũ, **raw receipt count vẫn đủ 1.000**. Nếu pipeline chỉ so tổng số receipts với expected_count, nó có thể kết luận completeness 100%. Nhưng **logical unique event count** bị thiếu 100.

Ngược lại, khi duplicate receipts bị loại khỏi curated, số record curated giảm **đúng về grain**, không nhất thiết là “thiếu dữ liệu”. So phải trên **expected logical IDs/manifest** chứ không trên tổng physical deliveries.

## 25. Bảo vệ khỏi các nguồn rủi ro vận hành và bảo mật

### 25.1. Idempotency key là dữ liệu do ai cấp?

Một client có thể tự gửi `Idempotency-Key` cho API. Nếu hệ thống tin bất kỳ key nào:

- Client A có thể vô tình/cố ý dùng key giống client B và khiến request B bị coi là duplicate.
- Một attacker có thể gửi hàng triệu keys khác nhau làm đầy idempotency store.
- Key có chứa PII hoặc secret có thể lộ qua log.
- Cùng key nhưng payload khác có thể bị “return previous response” mà không báo conflict.

Cần namespace theo tenant/principal, authentication, quota/rate limit, độ dài/charset của key, TTL phù hợp, payload binding/fingerprint và audit. Không tin `tenant_id` trong payload nếu nó mâu thuẫn với identity đã xác thực.

### 25.2. Dedupe state cũng phải được phục hồi có kiểm soát

Nếu backup chỉ chứa curated table mà mất inbox/outbox/operation ledger, replay có thể:

- Tạo thêm outbox event cho cùng business operation.
- Không biết payment có được gửi provider hay chưa.
- Quên quarantine case/conflict đã review.
- Ghi đè current sai version.

Disaster recovery cần kiểm tra **tính nhất quán của các state stores**, đối soát durable business ledger và thử replay trên dữ liệu mẫu đã kiểm. **Restore không có nghĩa tất cả idempotency keys vẫn được bảo toàn**.

### 25.3. Idempotency và privacy/retention có thể xung đột

Giữ fingerprint vô hạn có thể phát sinh rủi ro bảo mật hoặc quyền dữ liệu. Xóa toàn bộ key state quá sớm lại làm replay tạo bản ghi mới. Cần thiết kế **retention/tombstone tối thiểu theo quyền và nghĩa vụ**, có cơ chế ngăn khôi phục dữ liệu bị xóa và giám sát hạn hiệu lực của khóa.

Không có một quy tắc “giữ mọi hash mãi mãi” hợp lệ cho mọi hệ thống.

## 26. Bộ kiểm thử ranh giới

Đối với idempotency, **test unit không đủ**. Cần test transaction với database thật, chạy **nhiều workers đồng thời**, thử crash ở các thời điểm khác nhau và kiểm **business outcomes**, không chỉ HTTP response.

| Ca | Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **T01** | Nhận lần đầu event `E1/rev1`, key hợp lệ. | Một inbox event identity, chạy mandatory validation. |
| **T02** | `E1/rev1` được redeliver bằng receipt ID mới, cùng fingerprint. | `EXACT_RETRY`; không thêm logical row/side effect. |
| **T03** | Chính receipt ID cũ được gửi với fingerprint mới. | `RECEIPT_ID_CONFLICT`; không bỏ qua `ON CONFLICT`. |
| **T04** | Cùng `E1/rev1` nhưng amount đổi, canonical fingerprint khác. | `KEY_PAYLOAD_CONFLICT`; quarantine, giữ hai refs. |
| **T05** | Cùng order, event revision tăng hợp lệ từ 1 lên 2. | `NEW_REVISION`, revalidate; không đánh đồng retry. |
| **T06** | Entity revision 3 đã vào current, revision 2 đến sau. | `STALE_REVISION`; giữ history, current vẫn rev3. |
| **T07** | Hai event ID khác nhau cùng entity revision nhưng payload khác. | `ENTITY_REVISION_CONFLICT`, không chọn last received. |
| **T08** | Revision phải liền, rev3 đến khi rev2 chưa có. | `PENDING_GAP` theo contract, không tự bỏ rev2. |
| **T09** | Cùng order có CREATED, PAID, SHIPPED. | Ba event types hợp lệ, không dedupe cả ba bằng order ID. |
| **T10** | Cùng khách đặt hai đơn có amount giống nhau. | Hai operations hợp lệ, không `DISTINCT` theo customer/amount. |
| **T11** | Tenant A và B cùng `event_id='123'`. | Namespace độc lập; không loại mất dữ liệu tenant B. |
| **T12** | POS và APP cùng event ID '123' nhưng events khác nhau. | Namespace theo source, không false duplicate. |
| **T13** | Một nguồn gửi event ID NULL. | `INVALID_IDENTITY`; không gom mọi NULL thành một event. |
| **T14** | JSON cùng fields khác thứ tự key và khoảng trắng. | Fingerprint canonical cùng nếu semantics giống nhau. |
| **T15** | Cùng amount nhưng currency VND và USD. | Fingerprints khác, không được coi cùng business payload. |
| **T16** | Timestamp 01:00Z và 08:00+07 cùng instant. | Canonical UTC fingerprint trùng khi semantics như nhau. |
| **T17** | Field vắng mặt và field được explicitly cleared. | Phân biệt theo schema; không ép cùng fingerprint nếu nghĩa khác. |
| **T18** | Canonicalization v1 và v2 tạo digest khác. | Không kết luận conflict chỉ từ hash nếu chưa reconcile version. |
| **T19** | Hash email được đưa vào public dashboard. | Không cho phép nếu nguy cơ dò ngược/PII; áp chính sách bảo mật. |
| **T20** | Hai workers đồng thời insert một event key. | Chỉ một inbox row do UNIQUE; worker còn lại so fingerprint dưới lock. |
| **T21** | Worker đầu insert rồi rollback; worker sau đang chờ conflict. | Worker sau có thể xử lý first-seen sau rollback, không mất event. |
| **T22** | DB commit local effect xong, broker ACK thất bại. | Redelivery gặp consumer inbox unique; không tăng effect hai lần. |
| **T23** | Outbox gửi thành công rồi publisher crash trước mark delivered. | Có thể gửi lại cùng outbox ID; consumer no-op. |
| **T24** | Payment provider timeout sau lệnh capture. | `UNKNOWN_EFFECT`; đối soát, không tự kết luận chưa capture. |
| **T25** | Retry thanh toán dùng idempotency token mới. | Test phát hiện nguy cơ double-charge; policy không cho đổi token. |
| **T26** | Hai messages khác ID nhưng cùng business operation key. | Operation ledger phát hiện duplicate effect potential. |
| **T27** | Cache idempotency TTL 1 ngày, backfill 90 ngày trước. | Durable ledger/unique vẫn ngăn tạo business effect mới. |
| **T28** | Restore curated state nhưng mất consumer inbox. | Bắt buộc reconciliation trước replay; không tin trạng thái cục bộ mới. |
| **T29** | Một event được nhận 10 lần vật lý. | Receipt audit = 10; logical event = 1; exact retries = 9. |
| **T30** | Source bắt buộc không gửi message nào. | Expected registry hiển thị source missing/pending; không “0 lỗi”. |
| **T31** | Source COMPLETE gửi explicit empty manifest. | 0 event thật, không tạo phân bố/rate 0/0 giả. |
| **T32** | Poison message retry 100 lần, cùng id/revision. | Một quarantine case, nhiều attempts; không tạo 100 cases. |
| **T33** | Conflict đã được review, một payload conflict mới đến. | Reopen/new evidence có kiểm soát, không tự release. |
| **T34** | User erasure được duyệt, bản backup cũ được replay. | Suppression vẫn áp, không phục hồi PII. |
| **T35** | Correction hợp lệ có rev mới, chính sách hiện hành thay đổi. | New run/snapshot/policy decision; giữ quyết định cũ. |
| **T36** | Backfill run ID đổi nhưng source event key giữ nguyên. | Dedupe theo event key, không nhân bản logical events. |
| **T37** | Event cũ được ingest muộn với timestamp nhận mới. | Current không lùi; timeliness ghi đúng late arrival. |
| **T38** | Amount đổi do sửa currency scale, revision không đổi. | Payload conflict/contract error, không ghi đè bằng `updated_at`. |
| **T39** | Join orders × order_items tạo nhiều dòng cùng order. | Phát hiện join fanout, sửa grain; không gọi là event retry. |
| **T40** | Dùng `COUNT(DISTINCT fingerprint)` khi có fingerprint NULL. | Báo missing identity/fingerprint riêng, không xem NULL là trùng. |
| **T41** | Duplicate side effect 1/1.000.000 operations được xác nhận. | Critical gate kích hoạt theo hậu quả, không bị tỷ lệ nhỏ che. |
| **T42** | Inbox store `CHECK_ERROR`, ứng dụng định fail-open. | Chặn publish/effect; retry checker và escalated nếu cần. |
| **T43** | Ingest receipt đã có nhưng một retry gởi payload khác. | So receipt identity/fingerprint; không mặc định ACK đúng. |
| **T44** | Cùng key và hash, inbox state `VALIDATING`. | `RETRY_IN_PROGRESS`/resume có lease, không gọi side effect. |
| **T45** | Đồng hồ worker lệch 10 phút, `lease_expires_at` so theo máy. | Dùng authoritative DB time/fencing, tránh ownership sai. |
| **T46** | `ON CONFLICT DO NOTHING` với payload khác. | Query result 0 không được coi exact retry; báo conflict. |
| **T47** | Quarantine case đã tồn tại, cùng receipt được retry câu UPDATE. | Counter không tăng giả; dùng receipt ledger unique. |
| **T48** | Bảng current có PK nhưng entity matching sai, tạo hai entity IDs. | Cần kiểm business equivalence/reconciliation; PK không tự chứng minh uniqueness thật. |
| **T49** | Curated upsert no-op nhưng gửi email tiếp. | Notification operation ledger/outbox chặn gửi hai lần. |
| **T50** | Quyền suppression đến sau decision ACCEPT trước khi outbox publish. | Recheck gate quyền ở điểm publish; không gửi thông tin bị cấm. |

### 26.1. Các bài test đồng thời tối thiểu

**Test 1 — same key/same payload, two transactions**

~~~text
T1: begin, insert inbox E-9001/rev1 (chưa commit)
T2: begin, thử insert inbox E-9001/rev1
T1: commit
T2: conflict, lock/read existing, same fingerprint
EXPECTED:
  COUNT(inbox keyed E-9001/rev1) = 1
  business current row count tăng tối đa 1
  outbox command count cho decision đó = 1
~~~

**Test 2 — same key/different payload**

~~~text
T1: insert E-9001/rev1 hash F1, commit
T2: insert E-9001/rev1 hash F2, ON CONFLICT zero rows
T2: SELECT FOR UPDATE -> F1 != F2
EXPECTED:
  inbox giữ F1
  payload F2 vào evidence/quarantine conflict
  current không bị overwrite bởi F2
  no extra side effect
~~~

**Test 3 — duplicate external operation**

~~~text
Message A: event E-9001, operation PAY-4001
Message B: event E-9002, operation PAY-4001
EXPECTED:
  có thể có 2 event inbox identities
  business-effect ledger có tối đa 1 PAY-4001
  nếu request payload khác -> OPERATION_PAYLOAD_CONFLICT
  nếu provider timeout -> UNKNOWN_EFFECT rồi RECONCILE
~~~

**Test 4 — crash/restart**

~~~text
FIRST ATTEMPT: commit decision + outbox, crash trước broker ACK
RESTART: same event được đọc lại
EXPECTED:
  event inbox trả previous state
  outbox ID giữ nguyên
  consumer inbox nhận redelivery nhưng không áp dụng effect mới
~~~

**Test 5 — out-of-order and backfill**

~~~text
CURRENT rev3
REPLAY rev1 và rev2 trong backfill run mới
EXPECTED:
  history/provenance đầy đủ
  current vẫn rev3
  không tạo operation payment cũ
  SLA as-of lịch sử không bị sửa thành ON_TIME
~~~

### 26.2. Cần kiểm bằng chứng nào khi test thành công?

- **Ràng buộc dữ liệu:** số rows theo khóa PK/unique, fingerprint của bản được giữ, số case/quarantine.
- **Bảo toàn số:** \(physical\_receipts = first\_seen + exact\_retries + conflicts + invalid\_identity + \dots\), khi tất cả phân loại đã hoàn tất và các nhóm loại trừ nhau.
- **Tác dụng phụ:** số payment captures, emails hoặc business ledger entries theo operation key.
- **Quy trình:** rule outcomes/decision state, retry counter, backoff và khả năng resume.
- **Tái lập:** cùng input/policy/snapshot tạo cùng decision và outbox event IDs.
- **An toàn:** tenant isolation, suppression, ACL trên raw/quarantine, không lộ PII trong logs.

Không chỉ assert HTTP 200/201; một API có thể trả thành công trong khi gửi side effect lặp hoặc mất nguồn.

## 27. Bài tập thực hành

### Tình huống A — Đếm duplicate đúng grain

Một batch có các lần nhận:

| Nhóm | Số physical deliveries | Đặc điểm |
| --- | ---: | --- |
| A | 1.000 | 1.000 event identities mới, hợp lệ. |
| B | 4 | Gửi lại 4 identities thuộc A, fingerprint không đổi. |
| C | 1 | Cùng key/revision của một event A nhưng fingerprint khác. |
| D | 1 | Correction revision 2 hợp lệ của một order trong A. |

**Yêu cầu:**

1. Có bao nhiêu physical deliveries?
2. Có bao nhiêu **event identities/versions** nếu correction được xác nhận?
3. Nếu correction chỉ sửa một order thuộc A, có thể có bao nhiêu current business order rows?
4. Tính exact retry rate và payload conflict rate trên **physical deliveries**.
5. Có thể dùng \(\#\mathrm{physical}\) làm số đơn thanh toán để tính tổng doanh thu không?
6. Nếu business payment operation bị capture hai lần từ hai event IDs khác nhau, event inbox unique có đủ phát hiện không?
7. Nếu current row count đúng 1.000, có thể kết luận không xảy ra double-charge không?

### Tình huống B — Hai worker và same-key payload conflict

Hai workers xử lý cùng key `(A, ORDER_API, E-9001, rev1)`:

~~~text
W1 nhận hash H1; bắt đầu transaction, INSERT inbox
W2 nhận hash H2; cũng INSERT inbox
W1 COMMIT
W2 gặp UNIQUE conflict
~~~

**Yêu cầu:**

1. Nếu H1=H2, W2 phải làm gì? Có được tự INSERT vào curated lần nữa?
2. Nếu H1≠H2, phải phân loại gì? Có thể `ON CONFLICT DO UPDATE SET payload_hash=H2` không?
3. Vì sao một `SELECT EXISTS` ngoài transaction không đủ?
4. Nếu W1 ROLLBACK trước COMMIT, W2 có thể trở thành first-seen không?
5. Nếu W1 đã commit inbox nhưng chưa hoàn tất validation, W2 cần phân biệt tình huống gì?
6. Trong test integration, cần assert ít nhất năm bất biến nào?
7. Nếu một raw receipt ID đã tồn tại và payload mới khác, kiểm tra nào phải được bổ sung?

### Tình huống C — Payment provider timeout

Producer gửi một lệnh `CAPTURE_PAYMENT` cho operation `PAY-4001`, amount **500.000 VND**. Local ledger được tạo, payment provider nhận lệnh nhưng HTTP response timeout. Sau đó có hai messages mới vì retry từ các dịch vụ khác nhau; chúng có **event IDs khác** nhưng đều đại diện cho `PAY-4001`.

**Yêu cầu:**

1. Trạng thái local nên là `FAILED_FINAL` hay `UNKNOWN_EFFECT`?
2. Có được gọi provider lại ngay bằng **idempotency key mới** không?
3. Cần khóa duy nhất nào ở **business-effect ledger**?
4. Nếu hai requests cùng operation key nhưng một bên là 500.000 VND, bên kia là 600.000 VND, phải làm gì?
5. Outbox và consumer inbox giải quyết phần nào, chưa giải quyết phần nào?
6. Nếu provider không duy trì idempotency token đủ lâu, phương án phục hồi nào an toàn?
7. Khi một payment thực sự bị capture hai lần, chỉ xóa một duplicate event row có xử lý được hậu quả không?

### Tình huống D — Correction và backfill sau nhiều ngày

Một order có revisions:

~~~text
2026-12-08 09:00: nhận order O-1001 rev1 amount=500000
2026-12-09 10:00: nhận order O-1001 rev3 amount=600000
2026-12-10 11:00: nhận order O-1001 rev2 amount=550000
2026-12-20 08:00: job backfill lịch sử rev1, rev2, rev3
~~~

**Yêu cầu:**

1. Sau ngày 09/12, current nên là revision nào nếu nguồn cho phép bỏ qua gap?
2. Khi revision 2 đến ngày 10/12, được ghi đè current không?
3. Job backfill có được đổi event IDs bằng cách thêm `BACKFILL-RUN-ID` không?
4. Nếu revision 2 và 3 có `source_event_id` riêng nhưng cùng business operation payment, cần kiểm soát nào?
5. Nếu source ký hợp đồng revision bắt buộc liền nhau, khi nhận rev3 trước rev2 cần xử lý khác gì?
6. Nếu một khách đã yêu cầu xóa dữ liệu trước 20/12, replay nên làm gì?
7. Nếu event rev2 đến sau deadline, được đổi lại `ON_TIME` của snapshot cũ không?

### Tình huống E — Thiết kế giải pháp cho pipeline 24/7

Một nền tảng có 30 tenants, hơn 10 nguồn, vừa chạy streaming vừa backfill. Có retry broker, correction, nhiều replicas và một API gửi thông báo cho khách hàng. Một số nguồn không có event ID ổn định và một số giao dịch có hậu quả pháp lý cao.

**Yêu cầu:**

1. Đề xuất **khóa** cho receipt, logical event, current business row, decision, outbox và external operation; nói rõ namespace.
2. Nêu cách xử lý khi producer không cung cấp identity ổn định qua retry.
3. Chọn điểm dùng UNIQUE constraints, transaction, `FOR UPDATE` và consumer inbox.
4. Đưa ra chính sách riêng cho exact retry, same-key conflict, new revision, checker outage, provider timeout và suppression.
5. Đề xuất tám metrics có **mẫu số được định nghĩa**.
6. Thiết kế tối thiểu sáu ca chạy đồng thời/crash/replay.
7. Giải thích vì sao một inbox event được lưu một lần vẫn **không đủ** để đảm bảo email gửi một lần.
8. Nêu cách kiểm tra dữ liệu thiếu nguồn hoàn toàn dù mọi event đã nhận đều ACCEPT.
9. Nêu cách tránh nhân đôi quarantine cases khi poison message bị gửi lại vô hạn.

## 28. Gợi ý đáp án và cách đối chiếu

### Đáp án A — Phân biệt physical và logical

1. **1.006 physical deliveries**.
2. **1.001 event identities/versions**: 1.000 event mới + 1 correction revision mới. Bốn exact retries và một same-key payload conflict **không** tạo event identity được chấp nhận mới.
3. Nếu A chứa 1.000 order độc lập và D chỉ sửa một order, current có thể vẫn là **1.000 business rows**.
4. Exact retry rate \(=4/1.006\approx\mathbf{0,398\%}\). Payload conflict rate \(=1/1.006\approx\mathbf{0,099\%}\). Đây là hai tỷ lệ **trên physical deliveries**, không phải tỷ lệ sai business operations.
5. **Không.** Physical count bao gồm retries/conflicts; doanh thu phải lấy tập business entities/payments hợp lệ, không lấy raw receipts.
6. **Không đủ.** Hai event IDs khác nhau có thể vẫn là cùng business operation. Cần `(tenant, operation_type, operation_id)` ở ledger với fingerprint và reconciliation.
7. **Không.** Current uniqueness không chứng minh external provider chỉ capture một lần; cần đối soát business-effect ledger và nguồn có thẩm quyền.

### Đáp án B — Unique constraint và lock

1. Nếu H1=H2, W2 là `EXACT_RETRY`; trả outcome cũ hoặc trạng thái đang xử lý, **không tạo curated row/outbox side effect mới**.
2. Nếu H1≠H2, **KEY_PAYLOAD_CONFLICT**. Không update inbox hash để “thắng” theo lần đến sau; quarantine và giữ cả hai evidence refs.
3. Hai workers có thể cùng đọc “không tồn tại” trước khi chèn; cần UNIQUE trong database và transaction, không chỉ `SELECT EXISTS`.
4. **Có.** Nếu W1 rollback, W2 có thể trở thành first-seen theo semantics database.
5. W2 phải phân biệt `VALIDATING/PENDING/CHECK_ERROR` với `ACCEPTED/REJECTED/QUARANTINED`; không coi đã insert là đã hoàn tất mọi rule.
6. Ví dụ: một inbox row/key, một canonical fingerprint được chấp nhận, một decision/version, tối đa một curated current row/key, một outbox event/decision, không có duplicate side effect, audit đủ receipt IDs.
7. Kiểm receipt ID đã có với **identity, fingerprint và raw reference** của payload mới; cùng receipt ID nhưng dữ liệu khác là xung đột, không ACK thành công âm thầm.

### Đáp án C — Unknown external effect

1. **UNKNOWN_EFFECT** cho đến khi có evidence provider; timeout không chứng minh thất bại.
2. **Không.** Key mới có thể tạo lệnh thứ hai. Tra trạng thái provider theo operation/token và đối soát.
3. Ví dụ `PRIMARY KEY(tenant_id, operation_type, business_operation_id)`, kèm request fingerprint và external provider reference.
4. **OPERATION_PAYLOAD_CONFLICT**, hold/quarantine và điều tra nguồn; không cho hai amount khác nhau dùng cùng payment operation.
5. Outbox bảo đảm atomic **local decision + event**, consumer inbox chặn áp dụng **cùng event ID** lặp trong local transaction; cả hai **không tự** giải quyết hai event IDs cho cùng business operation và unknown effect ngoài hệ thống.
6. Đối soát có nguồn provider có thẩm quyền, kiểm capture/settlement/refund, dùng quy trình thủ công có kiểm toán khi không chắc; không tự retry bằng token mới.
7. **Không.** Nếu tiền đã thu hai lần, cần điều tra/hoàn tiền/correction theo quy trình tài chính, xử lý hậu quả downstream; xóa một row chỉ che evidence.

### Đáp án D — Correction hợp lệ và quyền dữ liệu

1. Với contract revision tăng và không bắt buộc liền, sau 09/12 current là **rev3**.
2. **Không**. Rev2 đến muộn có thể lưu lịch sử/correct time nhưng không được thay current rev3.
3. **Không.** Backfill run ID là metadata của **lần xử lý**, không đổi danh tính sự kiện gốc.
4. Business operation ledger/idempotency token theo **operation ID**, phân biệt event updates với thực thi payment thật.
5. Cần `PENDING_GAP`/reconciliation khi rev3 đến mà rev2 chưa có, rồi xử lý theo contract mới cho phép; không tự bỏ rev2.
6. Kiểm suppression/erasure registry có hiệu lực và không phục hồi PII từ raw/backups vào curated hoặc side effects; giữ tombstone hợp lệ tối thiểu nếu cần.
7. **Không.** Late correction cải thiện completeness ở snapshot mới nhưng không sửa event **đến đúng hạn** tại deadline/as-of cũ.

### Đáp án E — Thiết kế tổng thể

1. Ví dụ: receipt `receipt_id`; event `(tenant, source, event_id, revision)`; current `(tenant, source, business_entity_id)`; decision `(event identity, snapshot, policy_version)`; outbox `(decision_id, command_type)`; external operation `(tenant, operation_type, operation_id)`.
2. Yêu cầu producer bổ sung ID ổn định. Trong giai đoạn chuyển tiếp, dùng registry/source reconciliation có căn cứ và `KEY_UNTRUSTED/QUARANTINE` khi không thể nhận diện; **không fuzzy dedupe** dựa trên amount/time cho giao dịch nghiêm trọng.
3. UNIQUE/PK tại inbox, current, quarantine case, decision/outbox, consumer inbox và ledger; transaction/row lock khi so same-key payload; outbox atomically với decision; consumer effect local atomically với inbox claim.
4. Exact retry trả previous outcome; same-key conflict → quarantine; new revision → validate/upsert có version; checker outage → CHECK_ERROR/HOLD; provider timeout → UNKNOWN_EFFECT/RECONCILE; suppression → không release/reprocess trái quyền.
5. Ví dụ `physical_delivery_count`, `exact_retry_count / classified physical receipts`, `conflicting_event_identities / evaluated identities`, `invalid_identity_count`, `current_duplicate_keys`, `duplicate_side_effect_operations / verified operations`, `pending_inbox_age_p95`, `unknown_external_effect_count`, `required_source_manifest_coverage` và `decision_coverage`. Phải công bố cohort/grain/as-of.
6. Kiểm same-key two workers; same-key different payload; commit rồi broker ACK mất; outbox publisher crash; provider timeout; stale revision; replay/backfill; privacy erasure; restore state; poison-message retry loop.
7. Vì email là **side effect khác database**. Sau khi gửi, worker có thể crash trước mark sent. Cần notification operation key, outbox ổn định, consumer/provider idempotency và audit.
8. Dựng **expected sources/time windows** từ registry đã phê duyệt, LEFT JOIN manifest và readiness state. Không bắt đầu chỉ từ bảng events đã nhận.
9. Unique quarantine case theo event identity/revision/policy; mỗi receipt attempt được audit một lần; retry có cap/backoff, owner/SLA, không auto-release.

## 29. Checklist trước khi đưa pipeline vào production

### Identity và contract

- [ ] Producer có source event ID bền vững qua retry; namespace tenant/source rõ.
- [ ] Source revision và business entity revision có nghĩa và ordering contract.
- [ ] Business operation key **khác** event ID nếu một operation có nhiều event.
- [ ] Canonical payload fields, null semantics, UTC/units, version được duyệt.
- [ ] Khóa/bảng đã xét correction, replay, source mới, tenant khác và right-to-erasure.

### Persistence và concurrency

- [ ] UNIQUE/PK nằm tại storage chịu trách nhiệm cuối, không chỉ check trước insert.
- [ ] Same-key conflict được đọc lại và so fingerprint dưới transaction/lock.
- [ ] Receipt attempts và logical events được đếm tách biệt.
- [ ] State machine chống lost update, có lease/fencing nếu nhiều workers.
- [ ] Quarantine, decision và outbox có identity ổn định và audit.
- [ ] Consumer/business-effect ledger bảo vệ side effects, không dựa vào một inbox duy nhất.

### Quan sát và phục hồi

- [ ] Registry nguồn kỳ vọng phát hiện cả nguồn không có bất kỳ receipt nào.
- [ ] `PENDING/CHECK_ERROR/NO_DATA` không bị tính là PASS hoặc zero defects.
- [ ] Metrics có grain, numerator/denominator, as-of và policy version.
- [ ] Backfill dùng cùng event identities, giữ old/new snapshots.
- [ ] Provider timeout có trạng thái UNKNOWN_EFFECT và reconciliation.
- [ ] Privacy/suppression được kiểm ở điểm replay và publish.
- [ ] Đã chạy concurrency/crash/restore tests và kiểm business effects.

## Ghi nhớ

- **Tính lũy đẳng không phải “xóa dòng trùng bằng DISTINCT”.** Nó là bảo đảm **xử lý lại cùng yêu cầu logic không tạo thêm kết quả nghiệp vụ/side effect**.
- **Receipt ID, event ID/revision, entity ID, operation ID, decision ID và outbox ID là các khóa khác mục đích.** Dùng nhầm grain có thể vừa nhân đôi thanh toán vừa bỏ mất correction hợp lệ.
- **Same key + same canonical fingerprint** là exact retry; **same key + different fingerprint** là conflict phải giữ evidence. **New revision** được xét như correction có version, không tự là trùng.
- **PostgreSQL UNIQUE/PK và transaction** là tuyến kiểm soát concurrency; `SELECT trước INSERT` hoặc `ON CONFLICT DO NOTHING` không đủ để phân biệt conflict và chứng minh dữ liệu đúng.
- **Current upsert không được lùi revision**, nhưng một row current không thay thế event history hay reconciliation business identity.
- **Outbox/inbox hỗ trợ effectively-once trong phạm vi đã thiết kế**, không bảo đảm exactly-once cho external provider. Payment/email vẫn cần **business operation key, idempotency token và UNKNOWN_EFFECT reconciliation**.
- **CHECK_ERROR/PENDING không phải PASS.** Source mất hoàn toàn phải được thấy qua expected registry/manifest, không biến “không có dòng” thành “không có lỗi”.
- **Retry, replay, backfill và correction có semantics khác nhau**. Không dùng run ID hoặc ingest timestamp để tạo identity mới, không âm thầm sửa SLA/as-of cũ.
- **Quarantine phải idempotent, có owner, evidence, version và revalidation**, không sinh một case cho mỗi redelivery, không auto-release vì hết hạn.
- Trong `DATA_QUALITY`, tính duy nhất gắn với **đầy đủ, hợp lệ, chính xác, nhất quán và kịp thời**, và phải được bảo vệ bằng khóa nghiệp vụ, ràng buộc dữ liệu, quyết định có thể truy vết, các bài test nhiều worker và chính sách quyền dữ liệu.
