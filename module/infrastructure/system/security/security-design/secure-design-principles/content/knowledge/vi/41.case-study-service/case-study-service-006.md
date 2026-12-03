# Message integrity và idempotency

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **message integrity**, **authenticity**, **authorization**, **anti-replay**, **idempotency** và **ordering** trong hệ thống dịch vụ phân tán.
2. Nhận diện ranh giới tin cậy khi một business event đi qua API, database, outbox, message broker, consumer và kho dữ liệu đích.
3. Xây dựng message envelope có định danh event, danh tính nguồn, schema, tenant, aggregate revision và bằng chứng chống sửa đổi phù hợp.
4. Giải thích khả năng và giới hạn của TLS/mTLS, ACL của broker, checksum, HMAC, chữ ký số, timestamp, nonce và key rotation.
5. Kết hợp **transactional outbox**, **inbox**, **unique constraint**, **business ledger**, state machine và idempotency key để ngăn side effect lặp.
6. Đề xuất hành vi fail-safe khi message giả mạo, thiếu chữ ký, sai tenant, đến trễ, bị replay, xử lý đồng thời hoặc crash trước/sau commit.
7. Kiểm chứng bằng negative tests, fault injection, audit và các điều kiện nghiệm thu phản ánh đặc quyền tối thiểu, mặc định an toàn và phòng vệ chiều sâu.

## 1. Case study: một sự kiện thanh toán làm mở quyền khóa học

Một nền tảng học tập nhiều tổ chức (tenant) bán quyền truy cập khóa học theo gói. Sau khi xác nhận thanh toán, **Billing Service** gửi `billing.payment_settled` cho **Entitlement Service** để cấp quyền học. **Notification Service** nhận sự kiện liên quan để gửi email.

Hệ thống gặp hai hiện tượng: một subscription được cộng thêm hai chu kỳ quyền học khi broker giao lại cùng event; một message khác mang `plan_ref="enterprise"` trong khi đơn hàng gốc chỉ mua gói tiêu chuẩn. Tất cả kết nối đều dùng TLS và broker không báo lỗi.

Hai rủi ro này khác nhau:

- **Message integrity / authenticity:** ai được phép nói rằng tiền đã thanh toán, và nội dung event có bị sửa hoặc giả nguồn hay không?
- **Idempotency / consistency:** một event hợp lệ bị gửi lặp hoặc tới sai thứ tự có làm tăng quyền hoặc khôi phục quyền đã bị thu hồi hay không?

**Message có chữ ký hợp lệ vẫn có thể tạo hiệu lực trùng** nếu consumer không có idempotency. Ngược lại, một consumer chỉ cấp quyền một lần vẫn có thể cấp **sai quyền một lần** nếu tin vào message giả hoặc sai phạm vi.

Trong chương *Case study service* thuộc module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, mục tiêu là bảo vệ các bất biến khi dịch vụ kết hợp: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, nhận diện ranh giới tin cậy và giảm bề mặt tấn công**.

### 1.1. Vai trò các thành phần

| Thành phần | Nhiệm vụ hợp lệ | Hậu quả nếu bị lạm dụng |
| --- | --- | --- |
| Checkout API | Tạo ý định mua hàng sau xác thực và phân quyền | Tạo đơn hàng sai tenant hoặc giá/gói |
| Billing Service | Xác minh settlement và ghi trạng thái thanh toán | Phát tuyên bố đã thanh toán giả |
| Billing database | Lưu payment và transaction reference | Nhân đôi hoặc sai quan hệ payment–subscription |
| Message broker | Giao message giữa producer và consumer có quyền | Giao lặp, bị chèn nguồn khác hoặc replay |
| Entitlement Service | Cấp/thu hồi quyền theo subscription hợp lệ | Cấp gói cao hơn, cấp xuyên tenant, cấp trùng |
| Notification Service | Gửi thông báo từ sự kiện đã xác nhận | Gửi nhiều lần hoặc lộ thông tin |
| Audit/telemetry | Ghi quyết định và cảnh báo bất thường | Không phát hiện sai lệch hoặc tiết lộ dữ liệu |

Các tên và sự kiện chỉ là tình huống giả định, không mô tả hệ thống có thật.

### 1.2. Security invariants bắt buộc

1. Chỉ danh tính Billing được phê duyệt mới có thể phát event mang ngữ nghĩa `billing.payment_settled` trong topic/môi trường được phép.
2. Trường quyết định gồm **event type, tenant, subscription, kỳ thanh toán, phiên bản và hiệu lực** phải được bảo vệ tính toàn vẹn hoặc được xác minh bằng nguồn có thẩm quyền.
3. Mỗi `(tenant_id, subscription_id, billing_cycle_id, effect_type)` hợp lệ có **tối đa một hiệu lực cấp quyền** trong ledger.
4. Quyền được cấp phải đúng **tenant, sản phẩm, kỳ thanh toán và trạng thái** đã được nguồn Billing xác nhận.
5. Event cũ, đến trễ hoặc replay không được làm **hồi sinh quyền bị thu hồi** trái state machine.
6. Khi không xác minh được nguồn, chữ ký, policy hoặc trạng thái subscription, consumer **không mặc định ALLOW**.
7. Retry, crash, concurrency và redelivery không gây mất bằng chứng hoặc side effect không nhất quán.
8. Mọi thay đổi quyền đã commit có audit gắn với operation, producer và revision mà không chứa secret.

Các invariant cần được kiểm thử trên **artifact và cấu hình thực tế**, không chỉ dựa vào sơ đồ hoặc lời khẳng định “broker đáng tin”.

## 2. Sơ đồ kiến trúc và trust boundaries

### 2.1. Luồng từ thanh toán đến quyền học

```mermaid
flowchart LR
    U["Client"] --> C["Checkout API"]
    C --> B["Billing Service"]
    B --> BD[("Billing DB")]
    B --> O[("Transactional outbox")]
    O --> R["Relay / publisher"]
    R --> Q[("Broker: billing events")]
    Q --> E["Entitlement consumer"]
    Q --> N["Notification consumer"]
    E --> ED[("Entitlement DB + ledger + inbox")]
    E --> AU["Audit / monitoring"]
    E -. "Verify / reconcile state" .-> B
    N --> AU
```

Cần kiểm soát từng cạnh, không chỉ đường HTTP đầu vào:

- **Client → Checkout:** danh tính, giá, sản phẩm và tenant phải được xác minh, không tin body là nguồn sự thật.
- **Provider → Billing:** webhook có thể giả mạo hoặc gửi lặp, phải xác minh nguồn và giao dịch có thẩm quyền.
- **Billing DB → outbox:** event phát ra phải tương ứng với business state đã commit.
- **Relay → broker:** identity của producer, topic ACL, transport encryption, quyền ký message.
- **Broker → Entitlement:** integrity, producer identity, message type, schema, scope, replay và ordering.
- **Entitlement → DB:** authorization theo tenant, unique business effects và atomic transaction.
- **Consumer → audit:** nguồn sự kiện, nội dung tối thiểu, protection chống sửa/xóa trái phép.
- **DLQ/replay:** người vận hành không được bypass verification chỉ vì xử lý sự cố.

### 2.2. Một số đường vào bị bỏ sót

| Đường vào | Nguy cơ | Câu hỏi review |
| --- | --- | --- |
| HTTP gateway | User có thể tự khai tenant hoặc gói cao | Ai quyết định giá/plan và quyền mua? |
| Admin/ops tool | Có thể phát event thủ công | Quyền nào cho phép, có audit và phê duyệt không? |
| Batch settlement job | Phát event không đi qua Checkout | Nó dùng cùng trust policy và business key không? |
| Broker DLQ | Replay event rất cũ | Có kiểm tra revision, thời gian, business state không? |
| Failover vùng dự phòng | Consumer cũ và mới cùng chạy | Có business dedup trong DB chung/có thẩm quyền không? |
| Dynamic schema version | Parser bỏ qua trường bảo mật | Consumer từ chối phiên bản không hiểu hay ngầm ALLOW? |
| Shared service account | Nhiều service được publish vào cùng topic | Có phân biệt producer thật và mức quyền không? |

**Thực tế một message đi qua broker không chứng minh nó do đúng service phát.** Nếu ACL publish quá rộng hoặc header danh tính không được broker xác thực, một producer khác có thể tạo message trông giống Billing.

### 2.3. Tài sản và phạm vi tin cậy

Tài sản quan trọng gồm khóa ký, credential producer, subscription ledger, quan hệ tenant–owner, trạng thái thanh toán, quyền học hiện hành và audit. Cần biết **ai đọc/ghi** từng tài sản và cái gì xảy ra nếu một thành phần bị chiếm.

Một thư viện xử lý JSON lỗi, consumer có quyền cập nhật mọi subscription và network egress rộng tạo blast radius khác xa consumer cô lập, chỉ ghi tài nguyên thuộc scope đã xác minh. Vì vậy **ít đặc quyền** tiếp tục quan trọng ngay cả khi cryptographic verification đang hoạt động.

## 3. Sáu thuộc tính không được gộp thành một chữ “trusted”

### 3.1. Bảng phân biệt

| Thuộc tính | Câu hỏi trả lời | Điều không tự chứng minh |
| --- | --- | --- |
| **Integrity** | Byte/trường được bảo vệ có bị sửa không? | Nội dung đúng về mặt nghiệp vụ |
| **Authenticity** | Nguồn hoặc khóa ký thuộc identity kỳ vọng không? | Nguồn có quyền với mọi tenant |
| **Authorization** | Identity đó có được thực hiện action với resource này không? | Thao tác chỉ chạy một lần |
| **Freshness / anti-replay** | Event có còn phù hợp thời điểm/phiên bản không? | Side effect trước đó chưa xảy ra |
| **Idempotency** | Lặp cùng thao tác logic có giữ nguyên hiệu lực? | Event không bị giả mạo |
| **Ordering/consistency** | Event cũ có ghi đè state mới không? | Chữ ký đúng hoặc event đã dedup |

Checksum thuần có thể phát hiện khác biệt giữa byte và digest **kỳ vọng**. Nếu attacker thay được cả payload và digest gửi kèm, checksum không xác thực nguồn.

### 3.2. TLS/mTLS bảo vệ từng hop

```text
Billing --TLS/mTLS--> Broker --TLS/mTLS--> Entitlement
```

TLS/mTLS bảo vệ **kết nối** và có thể xác thực hai đầu kết nối. Nhưng broker là điểm kết thúc kết nối trung gian: một actor có quyền trên broker hoặc một producer được publish không đúng scope vẫn có thể tác động dữ liệu mà consumer nhận.

Nếu threat model yêu cầu **end-to-end message integrity** từ Billing tới Entitlement qua broker không được tin hoàn toàn, cần một chứng cứ do producer tạo mà consumer kiểm tra, cùng policy để xác nhận producer được quyền phát event đó.

Không phải mọi hệ thống đều bắt buộc ký từng message: kiến trúc nội bộ với identity, ACL, isolation và kiểm soát broker mạnh có thể chọn phương án khác, miễn **ranh giới, giới hạn và bằng chứng** được đánh giá rõ. Dùng nhiều crypto không tự thay thế authorization và state machine.

### 3.3. Chữ ký hợp lệ chưa đủ để cấp quyền

Một message `payment_settled` có chữ ký hợp lệ vẫn có thể chứa subscription đã hủy, tenant không khớp hoặc revision đã lỗi thời. Consumer phải xác minh thêm:

- Loại event có thuộc danh sách mà producer được phát?
- Subscription, tenant, billing cycle có đúng quan hệ trong nguồn dữ liệu có thẩm quyền?
- Payment đã thực sự settled theo ledger/trạng thái có thẩm quyền?
- Plan và quyền được cấp có khớp giao dịch đã được phê duyệt?
- Revision có cho phép transition hiện tại?
- Business effect đã tồn tại trong ledger chưa?

Tính toàn vẹn chứng minh dữ liệu **không đổi so với thứ được xác nhận**; nó không chứng minh người tạo dữ liệu không mắc lỗi hoặc không bị chiếm quyền.

## 4. Message envelope để kiểm chứng

### 4.1. Cấu trúc minh họa

```json
{
  "schema_version": "billing.payment_settled.v2",
  "event_id": "evt_demo_827d",
  "event_type": "billing.payment_settled",
  "producer_id": "billing-prod",
  "environment": "production",
  "tenant_id": "tenant_demo_17",
  "aggregate_type": "subscription",
  "aggregate_id": "sub_demo_405",
  "aggregate_revision": 27,
  "business_operation_id": "payment_demo_912",
  "billing_cycle_id": "cycle_demo_2026_12",
  "occurred_at": "2026-12-03T03:24:11Z",
  "payload": {
    "payment_state": "settled",
    "plan_ref": "plan_standard",
    "currency": "VND",
    "amount_minor": 850000
  },
  "integrity": {
    "scheme": "approved-envelope-signature-v1",
    "key_id": "billing-signing-key-demo",
    "signature": "<illustrative-signature-value>"
  }
}
```

Giá trị chỉ là **dữ liệu giả**. `signature` không phải chuỗi ký hợp lệ và `scheme` không phải một tiêu chuẩn triển khai cụ thể; hệ thống thật phải chọn định dạng, thuật toán và verifier được thiết kế/kiểm chứng phù hợp.

### 4.2. Event ID khác business operation ID

| Trường | Ý nghĩa | Không nên nhầm với |
| --- | --- | --- |
| `event_id` | Nhận diện một sự kiện; giữ nguyên qua redelivery | Tất cả event của một ý định nghiệp vụ |
| `business_operation_id` | Giao dịch/ý định đã được xử lý | Token xác thực hoặc quyền |
| `billing_cycle_id` | Kỳ có quyền hiệu lực cụ thể | Chỉ số tiền hoặc tên gói |
| `aggregate_revision` | Thứ tự một subscription theo nguồn có thẩm quyền | Thứ tự toàn cục của mọi event |
| `tenant_id` | Phạm vi tài nguyên được tuyên bố | Bằng chứng tenant nếu chưa đối chiếu |
| `producer_id` | Nguồn được khai báo | Identity đáng tin khi chưa ràng buộc signer/kết nối |
| `key_id` | Chỉ chọn khóa từ trust policy | URL/key bất kỳ do người gửi chỉ định |
| `schema_version` | Quy tắc parse và validation | Lý do bỏ qua trường không hiểu |

Hai event ID khác nhau vẫn có thể yêu cầu **cùng một kỳ thanh toán**. Và hai lần thanh toán hợp lệ có thể có cùng số tiền/gói. Vì thế, không dedup mọi khoản 850.000 đồng của một user.

### 4.3. Trường quan trọng phải được ràng buộc

Chỉ ký `payload` nhưng để `event_type`, `tenant_id`, `environment`, `aggregate_id`, `revision` ngoài phạm vi xác minh có thể cho phép thay đổi **ngữ cảnh bảo mật** mà chữ ký vẫn PASS.

Nên bảo vệ hoặc lấy lại từ nguồn có thẩm quyền mọi trường dùng để quyết định action và resource: type, schema, producer, tenant, aggregate, operation, revision, timestamp/freshness và nội dung nghiệp vụ. Topic/broker metadata phải được xác thực riêng hoặc ràng buộc vào chính sách.

### 4.4. Canonicalization và byte để ký

JSON có thể được serialize khác nhau theo khoảng trắng, thứ tự khóa, kiểu số, Unicode và escape. Ký một biểu diễn rồi parse/serialize lại bằng thư viện khác có thể cho kết quả không như kỳ vọng.

Hai hướng là:

1. **Ký chuỗi byte đã được chuẩn hóa theo chuẩn serialization được đặc tả và hỗ trợ.**
2. **Ký chính xác raw bytes được truyền** với một cấu trúc envelope có ranh giới byte và version rõ ràng.

Không tự viết cơ chế “sort JSON keys rồi hash” và mặc định mọi parser đồng ý về duplicate keys, nested values hoặc Unicode normalization. Sử dụng library/chuẩn được kiểm chứng, strict parsing, giới hạn kích thước/độ sâu và negative tests giữa các ngôn ngữ nếu producer/consumer khác stack.

## 5. Kiểm tra cryptographic integrity và trust policy

### 5.1. Checksum, HMAC, chữ ký số và TLS

| Cơ chế | Giá trị | Giới hạn quan trọng |
| --- | --- | --- |
| Digest/checksum | So byte với digest kỳ vọng | Không biết ai cung cấp digest |
| HMAC khóa chung | Kiểm chứng bên giữ secret và nội dung | Mọi bên giữ secret có thể tạo MAC giống producer |
| Chữ ký bất đối xứng | Consumer kiểm bằng public key, producer giữ private key | Signer/khóa vẫn có thể bị compromise |
| TLS/mTLS | Identity/kênh tin cậy theo từng hop | Không tự bảo vệ payload khi broker xử lý trung gian |
| ACL của broker | Giới hạn producer/consumer trên topic | Không bảo đảm payload đúng business state |
| Attestation/provenance của build | Gắn artifact với builder/signer được duyệt | Không chứng minh business message tự động đúng |

HMAC phù hợp trong một số mô hình nhỏ với các bên chia sẻ cùng bí mật theo scope. Nhưng nếu Notification và Entitlement đều giữ HMAC secret của Billing, **cả hai có khả năng tạo MAC như Billing**. Khi muốn consumer chỉ được phép verify, nên dùng mô hình tách khả năng ký hoặc phân quyền/key riêng phù hợp.

### 5.2. Pseudocode xác minh tại consumer

```text
verify_envelope(raw_bytes, transport_context):
    reject_if_oversized_or_invalid_frame(raw_bytes)
    envelope = strict_parse_with_supported_schema(raw_bytes)

    require_allowed_event_type_and_environment(envelope)
    require_allowed_signature_algorithm(envelope.integrity.scheme)

    trusted_key = trust_policy.lookup(
        expected_producer="billing-prod",
        event_type="billing.payment_settled",
        environment="production",
        key_id=envelope.integrity.key_id
    )

    require(trusted_key.is_authorized_and_usable)
    require(verify_signature_on_specified_bytes(raw_bytes, trusted_key))
    require(message_scope_matches_transport_policy(transport_context))
    require(valid_aggregate_and_operation_identifiers(envelope))

    return VERIFIED_MESSAGE
```

Đây là pseudocode, không phải API ký có thể dùng trực tiếp. Phần parser/validation tối thiểu có thể chạy trước khi verify để đọc framing và key ID một cách an toàn; **không dùng trường chưa verify để tạo side effect hoặc trao quyền**.

Không được tự động tin `alg=none`, thuật toán không nằm trong allowlist hay URL tải khóa từ message. Key phải được chọn từ một trust store/policy **độc lập với input**.

### 5.3. Khóa ký và key rotation

Quy trình nên có:

1. Khóa mới được tạo và phân phối qua identity/key management đã phê duyệt.
2. Producer chuyển sang khóa mới; consumer biết tập khóa được phép trong **cửa sổ chuyển đổi giới hạn**.
3. Event có `key_id` nhưng vẫn phải kiểm tra identity, scope và hiệu lực khóa.
4. Khóa cũ hết hạn/thu hồi theo chính sách; tồn tại cơ chế xử lý event đến trễ.
5. Giám sát dùng khóa cũ, signature failures và thay đổi trust roots.
6. Khi nghi khóa bị lộ, cô lập producer, thu hồi/rotate key, đối soát side effect và điều tra lịch sử.

Timestamp tự khai trong một message đã bị attacker tạo sau khi khóa lộ **không đủ** để chứng minh event thực sự được phát trước thời điểm thu hồi. Cần điều kiện tin cậy bổ sung nếu chấp nhận dữ liệu lịch sử.

## 6. Replay/freshness và message sai thứ tự

### 6.1. Message cũ vẫn có chữ ký đúng

Khi broker redeliver một event đã ký, chữ ký còn hợp lệ vì nội dung không đổi. Việc phát lại có thể xảy ra do:

- Consumer crash trước khi ack.
- Relay timeout rồi gửi lại.
- Queue partition failover.
- Người vận hành replay DLQ.
- Event tồn đọng nhiều ngày được xử lý sau sự cố.
- Kẻ tấn công có quyền publish lại một event hợp lệ đã quan sát.

**Chống replay bằng timestamp hoặc nonce không thay idempotency của business effect.** Cửa sổ quá ngắn có thể loại event hợp lệ bị trễ; cửa sổ quá dài với cache chỉ trong RAM có thể không đủ chặn replay.

### 6.2. Revision và state machine cho việc thu hồi quyền

```text
rev=27: payment_settled       -> subscription ACTIVE
rev=28: subscription_revoked  -> subscription REVOKED
rev=29: subscription_reactivated_by_authorized_new_operation -> ACTIVE
```

Nếu `rev=27` đến sau `rev=28`, consumer không được áp lại event cũ để bật quyền. Cần revision từ **nguồn có thẩm quyền** và state machine có transition được phép.

Thứ tự trong một partition broker, nếu có, không chứng minh mọi event ở các partition, topic hoặc vùng đều đồng bộ thứ tự. Nên partition theo aggregate khi phù hợp và **vẫn kiểm tra revision**.

### 6.3. Điều kiện gap và event đến trễ

| Tình huống | Hướng xử lý phù hợp |
| --- | --- |
| Nhận revision cũ hơn đã áp | Bỏ hiệu lực cũ/dedup có audit; không ghi đè state mới |
| Nhận revision cách quãng | Giữ pending hoặc tra snapshot có thẩm quyền để reconcile |
| Event signature đúng nhưng cycle đã refund | Kiểm tra state; không tự kích hoạt lại |
| Nonce cache mất sau restart | Business ledger và revision vẫn chặn side effect |
| DLQ replay lâu sau | Áp lại toàn bộ verification, authorization và state transition |
| Timestamp nằm ngoài cửa sổ | Quarantine/reconcile khi có thể là event hợp lệ đến trễ |
| Cùng event ID, digest khác | Báo xung đột integrity, không xem là duplicate vô hại |

Một event cũ có thể vẫn cần ghi **ledger lịch sử**, nhưng không được tự quyết định **quyền hiện hành** nếu state mới đã thay đổi. Phân biệt projection quyền hiện tại và ledger hiệu lực theo từng kỳ.

## 7. Idempotency ở business operation thay vì event ID

### 7.1. Ba lớp định danh

```text
event_id                  -> một bản ghi event, dùng cho inbox dedup
business_operation_id     -> một ý định thanh toán, dùng qua retry
entitlement_effect_key    -> một hiệu lực cấp/thu quyền cụ thể
```

Ví dụ, nếu Billing phát hai event ID khác nhau cùng `business_operation_id`, consumer chỉ dedup theo event ID sẽ vẫn xử lý hai lần. Cần **business unique key** như:

```text
UNIQUE (tenant_id, subscription_id, billing_cycle_id, effect_type)
```

`effect_type` giúp tách `activate` khỏi `revoke` và những hiệu lực khác; quy tắc cụ thể phụ thuộc business domain. Một người có thể mua hai kỳ hợp lệ cùng số tiền, vì vậy không dùng `user_id + amount` làm key chung.

### 7.2. Đừng cộng ngày mù quáng

Nếu consumer thực thi `remaining_days += 30` mỗi lần nhận `payment_settled`, việc retry hợp lệ sẽ nhân đôi hiệu lực. Có thể thiết kế bảng entitlement theo chu kỳ với identity ổn định, trạng thái, thời hạn và revision, thay vì chỉ tăng một counter.

Một giao dịch hoàn tiền cần thu hồi **đúng kỳ** được hoàn; không được xóa mọi entitlement của user nếu họ còn kỳ khác. Business effect cũng phải có policy về event mới và logic bù trừ.

### 7.3. Idempotency key không phải credential

Event ID và operation ID không chứng minh quyền phát event hay truy cập dữ liệu. Chúng có thể xuất hiện trong trace hoặc ticket. Consumer vẫn phải xác minh identity/nguồn, tenant, ownership, trạng thái thanh toán và policy.

Cần giới hạn số event/operation mới và kích thước key để chống lạm dụng lưu trữ hoặc tấn công tạo nhiều operation khác ID nhằm bypass dedup.


## 8. Transactional outbox: nhất quán từ Billing DB đến broker

### 8.1. Vì sao cập nhật DB rồi publish trực tiếp có lỗ hổng?

Nếu Billing làm theo thứ tự:

```text
UPDATE payment SET state = SETTLED
COMMIT
PUBLISH billing.payment_settled
```

thì process có thể crash **sau commit nhưng trước publish**: thanh toán đã hoàn tất mà Entitlement chưa được cấp quyền. Nếu publish trước rồi transaction rollback, consumer lại có thể cấp quyền cho một settlement không tồn tại.

**Transactional outbox** ghi **payment state và event intent trong cùng DB transaction**. Một relay sau đó chuyển event sang broker. Cơ chế này bảo vệ sự nhất quán giữa *state cục bộ* và *ý định công bố sự kiện*, không bảo đảm broker chỉ giao một lần.

### 8.2. Sơ đồ crash window

```mermaid
sequenceDiagram
    participant V as Verified provider event
    participant B as Billing Service
    participant D as Billing DB + outbox
    participant R as Outbox relay
    participant Q as Broker
    V->>B: Settlement confirmed
    B->>D: BEGIN; payment state + outbox event
    D-->>B: COMMIT
    B-->>V: Response according to contract
    R->>D: Fetch pending outbox
    R->>Q: Publish stable event_id
    Q-->>R: ACK
    R->>D: Mark delivered
    Note over R,Q: Crash trước mark delivered có thể gửi lại
```

Nếu relay publish xong nhưng chưa kịp đánh dấu đã giao, nó có thể publish **cùng event ID** lần nữa. Đây là tình huống cần **inbox và business idempotency** ở Entitlement, không phải lỗi kiến trúc outbox.

### 8.3. Producer cũng phải xác minh settlement

Outbox giúp ghi event một cách bền vững, nhưng event vẫn có thể **sai sự thật** nếu Billing tin callback giả. Producer cần:

1. Xác minh webhook/transaction reference của payment provider theo hợp đồng tin cậy.
2. Đối chiếu subscription, order, tenant, số tiền, loại tiền, trạng thái và operation ở database có thẩm quyền.
3. Với kết quả provider timeout, dùng **reference/idempotency key ổn định** và trạng thái `UNKNOWN` để đối soát, không tự khẳng định thất bại.
4. Chỉ ghi `payment_settled` khi trạng thái đã xác minh và thay đổi được commit.
5. Không để client thường tự publish `billing.payment_settled` hoặc tạo settlement bằng thông tin tự khai.

### 8.4. Quyền của relay và khóa ký

Relay chỉ cần **đọc outbox đã commit và publish đúng topic**, không cần quyền sửa business ledger hoặc đọc secret provider.

Nếu relay là nơi ký message, chính relay trở thành **bên được ủy quyền tạo bằng chứng nguồn**. Cần bảo đảm nó chỉ ký event đúng nguồn/scope từ outbox, không mở API “ký payload bất kỳ”. Khóa ký cần bảo vệ, phân quyền tối thiểu, rotation và audit. Không dùng chữ ký như lý do miễn kiểm tra tenant/authorization ở consumer.

## 9. Consumer inbox và transaction: không nhân đôi side effect

### 9.1. Thứ tự xử lý hợp lý

Một consumer nên:

1. Xác minh **integrity, nguồn, schema, event type và scope** trước khi dùng nội dung.
2. Đối chiếu subscription, tenant, payment cycle và trạng thái authoritative.
3. Mở transaction trên data store có thẩm quyền của Entitlement.
4. Kiểm tra inbox và chặn race bằng **unique constraint**.
5. Ghi business ledger/quyền, inbox và notification outbox liên quan trong cùng transaction.
6. **Commit trước khi ack** message; nếu crash trước ack, broker có thể giao lại an toàn.

### 9.2. Pseudocode của consumer

```text
consume_payment_settled(raw_message):
    event = verify_integrity_identity_schema_and_scope(raw_message)
    require(event.event_type == "billing.payment_settled")

    authoritative = load_authoritative_subscription(event.aggregate_id)
    require(authoritative.tenant_id == event.tenant_id)
    require(authoritative.cycle_is_settled(event.billing_cycle_id))
    require_event_matches_business_intent(authoritative, event)

    begin_transaction()

    # Trong triển khai thật phải ngăn race giữa check và commit:
    # dùng lock/CAS/transaction isolation phù hợp với source state.
    current = lock_or_load_local_subscription_for_update(event.aggregate_id)
    require_transition_is_safe(current, authoritative, event.aggregate_revision)

    previous = find_inbox(event.producer_id, event.event_id)
    if previous:
        if previous.payload_digest != digest_of_verified_payload(event):
            abort_and_security_alert("EVENT_ID_PAYLOAD_CONFLICT")
        commit_transaction()
        acknowledge()
        return ALREADY_PROCESSED

    effect_inserted = insert_entitlement_effect_if_absent(
        tenant=authoritative.tenant_id,
        subscription=authoritative.id,
        billing_cycle=event.billing_cycle_id,
        effect_type="activate"
    )

    if effect_inserted:
        update_entitlement_state_with_revision_check(current, authoritative)
        create_notification_outbox_intent(event.business_operation_id)

    insert_inbox_event(
        producer=event.producer_id,
        event_id=event.event_id,
        payload_digest=digest_of_verified_payload(event)
    )
    commit_transaction()
    acknowledge()
```

Pseudocode là mô hình logic, không phải cú pháp có thể chạy ngay. Việc đọc state từ Billing trước transaction Entitlement **không atomically khóa được hai database khác nhau**. Nếu state có thể đổi giữa lúc xác minh và commit, cần thiết kế revision/version check, snapshot/trạng thái được ký hoặc đối soát ở cổng phù hợp; có thể tạm hoãn grant nhạy cảm nếu không xác định được state cuối.

### 9.3. Ràng buộc bền vững thay vì check-then-insert

Một mẫu dễ lỗi:

```text
if event_id not in memory_cache:
    grant_30_more_days()
    cache.add(event_id)
```

Nó thất bại nếu cache bị xóa khi restart, TTL hết hoặc hai replica cùng kiểm tra. Thay thế bằng **ràng buộc duy nhất trong nguồn có thẩm quyền**:

```text
UNIQUE (producer_id, event_id)
UNIQUE (tenant_id, subscription_id, billing_cycle_id, effect_type)
```

Ràng buộc thứ nhất giúp xử lý redelivery của **cùng một event**; ràng buộc thứ hai bảo vệ **business effect** ngay cả khi hai event ID khác nhau trỏ đến cùng settlement.

Khi một event ID có payload digest khác record đã lưu, phải coi là **xung đột integrity/source**, không âm thầm ACK như duplicate bình thường. Một lần gửi lại thật sự hợp lệ phải tương ứng với nội dung/scope đã được xác minh trước đó.

### 9.4. Thời điểm ACK và các lỗi thường gặp

| Vị trí xảy ra lỗi | Hệ quả | Bất biến cần giữ |
| --- | --- | --- |
| Trước mở transaction | Broker sẽ retry | Không có effect cục bộ |
| Sau ghi nhưng trước commit | Transaction rollback | Retry thực thi lại hợp lệ |
| Sau commit nhưng trước ack | Message được giao lại | Inbox và ledger chặn effect trùng |
| Ack trước commit | Có thể mất message khi DB lỗi | **Không làm vậy** |
| Consumer đồng thời | Hai worker cùng xem là “mới” | Unique constraint/CAS phân xử |
| Schema hoặc signature không hợp lệ | Poison message | Quarantine và alert, không effect |
| Dependency lỗi tạm | Redelivery/backoff | Không tạo vòng lặp retry quá tải |
| Revision gap/tenant mismatch | Không rõ hoặc sai ngữ cảnh | Hold/reconcile thay vì cấp quyền |

## 10. Sự kiện đến sai thứ tự, lease và state consistency

### 10.1. Nhiều worker cùng claim một subscription

Distributed lock có TTL không tự bảo đảm một worker duy nhất. Worker A có thể vẫn chạy sau khi lease hết hạn; worker B đã giành quyền. **Fencing token** chỉ giúp nếu nơi nhận side effect thực sự **kiểm tra token**; một provider email không có hỗ trợ fencing sẽ không tự chặn lần gọi cũ.

Sử dụng tổng hợp:

- Claim với compare-and-swap hoặc khóa transaction theo aggregate.
- Revision tăng đơn điệu; deny chuyển trạng thái không hợp lệ.
- Business ledger unique, inbox dedup bền.
- Idempotency key ở các hệ thống ngoài khi chúng hỗ trợ.
- Giám sát nhiều attempt trên cùng operation và đối soát khi xảy ra tranh chấp.

### 10.2. Khi revocation đến trước settlement

Giả sử Entitlement có trạng thái `REVOKED` revision 28 và nhận event `payment_settled` revision 27. Việc cập nhật dựa trên nội dung cũ có thể **khôi phục quyền trái policy**.

Một kế hoạch đúng:

1. Giữ lịch sử settlement trong ledger nếu cần, nhưng không sử dụng event cũ để ghi đè quyền hiện tại.
2. Xác minh revision ở nguồn Subscription/Billing có thẩm quyền.
3. Chỉ thực hiện state transition đã được định nghĩa rõ, ví dụ reactivation phải có **business operation mới** và ủy quyền riêng.
4. Với event có gap, tạm giữ hoặc đồng bộ snapshot authoritative, không tự “tua qua” chỉ để xử lý nhanh.
5. Audit lý do skip/reconcile, tránh mất dấu những thanh toán thực sự đã xảy ra.

### 10.3. Trường hợp event mới nhưng không đúng business effect

Ngay cả revision mới cũng không đủ: `payment_settled` của subscription thuộc tenant B không được cấp quyền cho user tenant A. Cần so quan hệ owner/tenant, order/payment reference, plan và kỳ từ DB có thẩm quyền.

**Đặc quyền tối thiểu** đòi hỏi service chỉ được ghi vào tài nguyên theo phạm vi thực thi, không dùng root/admin credential toàn hệ thống vì “broker đã kiểm tra signature”.

## 11. External side effects: notification và refund

### 11.1. Thông báo cũng phải có idempotency riêng

Nếu Entitlement đã commit grant nhưng worker gửi email rồi crash trước khi ACK, retry có thể gửi email lần nữa dù grant không trùng. Để giảm việc này:

1. Ghi `notification_outbox_intent` **cùng transaction** với business effect.
2. Dùng key `(operation_id, notification_type, recipient_scope)`.
3. Nếu provider hỗ trợ idempotency, dùng cùng provider operation key qua retry.
4. Khi timeout và không xác minh được outcome, giữ `UNKNOWN` hoặc quy trình đối soát.
5. Không hứa “chỉ nhận đúng một email” khi provider không cung cấp bảo đảm tương ứng.

Một mã `202 Accepted` của email provider có thể chỉ cho biết yêu cầu được nhận, **không chứng minh email đã được gửi/nhận**.

### 11.2. Refund và compensation

Khi payment được hoàn, event `refund_settled` phải được kiểm chứng như settlement, gắn với **đúng payment operation và billing cycle**.

Không thu hồi mọi quyền của user chỉ vì một kỳ bị hoàn tiền: user có thể sở hữu subscription khác. Việc refund là **một business operation riêng** với dedup key và audit; nó không phải rollback nguyên tử cho mọi tác động đã xảy ra trước đó.

## 12. Phòng vệ chiều sâu cho broker, khóa và dữ liệu

### 12.1. Quyền tối thiểu theo vai trò

| Principal | Quyền cần thiết | Không nên tự có |
| --- | --- | --- |
| Billing producer | Publish topic billing, ký event trong scope | Publish mọi topic quản trị |
| Outbox relay | Đọc outbox đã commit, publish event đúng topic | Sửa payment ledger |
| Entitlement consumer | Consume topic phù hợp, ghi ledger theo phạm vi | Ký event Billing hoặc sửa provider transaction |
| Notification consumer | Xử lý thông báo đủ điều kiện | Cấp/thu quyền khóa học |
| Broker administrator | Quản trị hạ tầng theo quy trình có audit | Đọc mọi secret ứng dụng |
| Security investigator | Đọc sự kiện/audit theo phạm vi điều tra | Sửa business ledger tùy ý |
| DLQ replay operator | Replay giới hạn theo ticket/phê duyệt | Vô hiệu integrity/authorization |

Tránh một shared service account cho nhiều service để “đỡ quản lý IAM”; khi một service bị chiếm, kẻ tấn công có thể giả nguồn hoặc tiếp cận dữ liệu vượt vai trò.

### 12.2. Confidentiality khác integrity

Chữ ký không mã hóa payload. Message có thể đúng nguồn nhưng chứa PII bị lộ cho nhân sự có quyền đọc broker hoặc DLQ. Ngược lại, mã hóa không thay thế authorization và anti-replay.

Bảo vệ thông tin bằng:

- Hạn chế dữ liệu trong event: dùng business reference thay vì toàn bộ hồ sơ.
- TLS/mTLS trên kênh phù hợp, encryption at rest và end-to-end khi threat model yêu cầu.
- Broker ACL/consumer group permissions, quota và quyền đọc DLQ.
- Bảo vệ khóa ký/private key/HMAC secret; không đưa vào source, log hoặc image.
- Log chỉ lưu event/operation ID an toàn, type, revision, reason code và kết quả xác minh.
- Retention/cleanup đúng chính sách; không xóa business ledger quá sớm khiến replay tạo effect mới.

### 12.3. Ma trận fail-safe

| Lỗi hoặc đầu vào bất thường | Hướng xử lý an toàn |
| --- | --- |
| Chữ ký không hợp lệ | Reject/quarantine, alert, **không** tạo grant |
| Key không thuộc trust policy | UNKNOWN/REJECT, không tải key tùy ý do message đề xuất |
| Schema không hỗ trợ | Quarantine/compatibility route đã review; không default quyền rộng |
| Event ID trùng nhưng payload digest khác | Báo xung đột và điều tra, không im lặng bỏ qua |
| Tenant/aggregate không khớp DB | Không xử lý business effect, audit mismatch |
| Payment state không xác minh được | Tạm hoãn hoặc reconcile, không tự cấp quyền |
| Consumer DB/inbox không khả dụng | Không ghi quyền vào cache rồi ACK |
| Policy service timeout | Fail-safe theo phạm vi, không `allow all` |
| Queue backlog lớn | Backpressure, rate limit và alert; không tắt verification |
| Event revision cũ | Không ghi đè state mới, quyết định theo state machine |
| DLQ được replay | Áp cùng integrity, scope, dedup và revision checks |

**Fail closed** cần theo phạm vi. Việc Entitlement không cấp được quyền **mới** không có nghĩa mọi chức năng không liên quan của nền tảng phải ngừng chạy.

## 13. Kiểm thử integrity, replay, concurrency và crash

### 13.1. Negative tests về nguồn và byte

| Test | Input | Kết quả mong đợi |
| --- | --- | --- |
| Payload bị thay một byte sau ký | Sai MAC/chữ ký | Reject; không có effect |
| Đổi `tenant_id`/`event_type` | Ngữ cảnh khác | Signature/scope check từ chối |
| Chữ ký đúng nhưng signer không có quyền | Khóa ngoài allowlist producer | Reject theo trust policy |
| Thuật toán không hỗ trợ | Scheme lạ hoặc `none` | Reject |
| `key_id` trỏ URL của attacker | Key do message tự chỉ | Không tải hoặc tin theo URL đó |
| Event quá lớn | Payload cực dài hoặc nested sâu | Reject có giới hạn, không cạn tài nguyên |
| JSON duplicate keys | Parser có thể hiểu khác nhau | Strict schema/canonicalization từ chối |
| Chữ ký đúng nhưng subscription tenant khác | Business scope sai | Không grant, audit |
| Producer topic A publish event topic B | Vượt phạm vi ACL | Broker và consumer chặn |
| Chữ ký khóa cũ sau revoke | Không còn trust hợp lệ | Reject/quarantine theo policy |

### 13.2. Negative tests về dedup và quyền

| Test | Input | Kết quả mong đợi |
| --- | --- | --- |
| Cùng event ID giao 20 lần | Redelivery bình thường | Một logical business effect |
| Hai event ID cho cùng cycle | Producer phát trùng logic | Unique business key chặn nhân đôi |
| Cùng event ID nhưng payload khác | Integrity conflict | Alert, không coi là duplicate vô hại |
| Hai replica nhận cùng event | Race ở inbox/ledger | Atomic uniqueness giữ invariant |
| Rev 28 revoke đến trước rev 27 settle | Out-of-order | Không hồi sinh quyền |
| Revision có gap | Thiếu event trước | Hold/reconcile |
| DLQ replay sau nhiều ngày | Event lịch sử | Verify và state check lại |
| Inbox TTL đã hết | Replay muộn | Business ledger vẫn chặn effect |
| Hai kỳ có cùng giá trị tiền | Hai business operations hợp lệ | Không gộp nhầm hai kỳ |
| Message tenant A nhưng resource tenant B | Scope mismatch | Không đọc/ghi xuyên tenant |
| Notification provider timeout | Outcome chưa rõ | Retry/reconcile theo provider contract |
| Admin replay event thủ công không có quyền | Đường vận hành | Chặn và audit |

### 13.3. Fault injection đúng điểm mất nhất quán

```text
A. Billing crash trước DB commit
B. Billing crash sau commit payment + outbox, trước response
C. Relay publish xong nhưng crash trước mark delivered
D. Consumer verify xong nhưng crash trước transaction
E. Consumer ghi ledger nhưng crash trước commit
F. Consumer commit inbox + ledger + notification outbox, crash trước ACK
G. Hai consumer xử lý đồng thời cùng business operation
H. Region failover làm redelivery event cũ
I. Subscription bị thu hồi giữa verify và grant commit
J. Key rotation hoặc policy service không khả dụng
K. Provider thanh toán đã nhận request nhưng response timeout
```

Thu bằng chứng từ database, ledger, inbox, outbox, nguồn provider giả lập và audit. Mục tiêu là chứng minh **số lần thử có thể nhiều, nhưng hiệu lực được phép vẫn đúng và không tạo grant trái phạm vi**.

### 13.4. Property-based invariant tests

```text
for any valid_or_invalid_event_sequence:
    inject_duplicates_delays_reordering_and_crashes()

    assert no_unverified_message_creates_entitlement()
    assert no_cross_tenant_effect_is_committed()
    assert at_most_one_activation_per_approved_cycle()
    assert old_revision_never_overrides_revocation()
    assert every_committed_effect_has_authoritative_operation_reference()
```

Đây là mô hình kiểm thử, không phải bảo đảm toán học tuyệt đối. Test corpus phải bổ sung các đường vận hành thực tế: worker cũ, canary, job batch, DLQ, failover và credential rotation.

## 14. Observability, audit và runbook

### 14.1. Chỉ số phải phân biệt event với business effect

| Metric hoặc alert | Mục đích | Lưu ý |
| --- | --- | --- |
| `message_signature_failures_total` | Phát hiện signer/byte sai, key rotation lỗi | Không dùng raw event ID làm label |
| `message_source_denied_total` | Thấy producer/topic ngoài scope | Không ghi secret hoặc message thô |
| `message_schema_rejects_total` | Phát hiện version/mapping lỗi | Có alert khi tăng bất thường |
| `consumer_duplicate_event_total` | Thấy broker giao lại | Duplicate không mặc nhiên là tấn công |
| `business_duplicate_prevented_total` | Thấy business ledger chặn effect trùng | Theo business scope, không chỉ event ID |
| `aggregate_revision_gap_total` | Thấy event sai thứ tự | Kích hoạt reconcile |
| `outbox_pending_age_seconds` | Phát hiện Billing phát trễ | So với business commits |
| `entitlement_unexpected_grant_total` | Phát hiện cấp quyền sai baseline | Cần điều tra nhanh |
| `verification_unknown_total` | Ghi tình trạng chưa đủ bằng chứng | UNKNOWN không phải PASS |
| `audit_freshness_lag_seconds` | Tìm mất telemetry | “Không có log” không chứng minh sạch |

### 14.2. Audit record không chứa secret

```json
{
  "audit_type": "entitlement.effect.committed",
  "audit_id": "audit_demo_181",
  "event_id": "evt_demo_827d",
  "operation_id": "payment_demo_912",
  "producer_identity_verified": "billing-prod",
  "consumer_identity": "entitlement-prod",
  "tenant_ref": "tenant_demo_17",
  "subscription_ref": "sub_demo_405",
  "billing_cycle_ref": "cycle_demo_2026_12",
  "aggregate_revision": 27,
  "integrity_decision": "verified",
  "business_decision": "allowed",
  "effect": "activate",
  "result": "committed",
  "policy_revision": "entitlement-policy-demo-v4"
}
```

Các giá trị trên chỉ là tham khảo. Trường `integrity_decision` phải xuất phát từ **verifier đã được kiểm tra**, không từ `verified=true` do message gửi. Quyền đọc audit cần theo vai trò và mục đích; audit query/export cũng nên có dấu vết.

### 14.3. Runbook khi phát hiện message giả hoặc grant trùng

1. **Cô lập đúng phạm vi:** tạm dừng producer, consumer hoặc event type bị ảnh hưởng; không tắt vô cớ các luồng độc lập.
2. **Giữ bằng chứng:** event/operation ID, digest, ký hiệu khóa, producer identity, policy revision, business ledger và timestamp.
3. **Kiểm tra nguồn:** broker ACL, workload identity, khóa ký, key rotation, outbox và provider settlement.
4. **Đối soát:** xác nhận subscription/cycle nào đã thanh toán và quyền nào được cấp thực sự.
5. **Giới hạn hậu quả:** thu hồi credential bị chiếm, khóa luồng replay, thu hồi grant trái phép bằng operation có audit.
6. **Rà soát downstream:** notification, chứng chỉ, coupon, điểm thưởng hoặc hệ thống khác nhận cùng event.
7. **Sửa và kiểm chứng:** cập nhật trust policy, parser, state machine, unique ledger, negative/fault tests.
8. **Theo dõi phục hồi:** alert về signature fail, unexpected grant và outbox/inbox lag trong giai đoạn rollout.
9. **Cập nhật threat model:** thêm đường đi bị bỏ sót và trigger mở lại review khi trust boundary đổi.

Một signature failure có thể là lỗi rotation hoặc schema, không tự chứng minh có attacker. Dù nguyên nhân nào, **không thực thi business effect** trước khi có bằng chứng hợp lệ.

## 15. Bài tập thực hành: signed event vẫn cấp sai quyền

### 15.1. Bối cảnh

Một nhóm đang chạy:

- `billing-service` tạo event `payment_settled` có `event_id` ngẫu nhiên.
- `entitlement-worker` kiểm HMAC trên **payload JSON**, rồi chạy `subscription.remaining_days += 30`.
- Broker dùng at-least-once delivery và cho phép replay DLQ.
- Billing, Entitlement và Notification dùng **một HMAC secret chung**.
- Consumer chỉ kiểm tra subscription ID tồn tại, không so tenant/cycle với DB có thẩm quyền.
- Worker gọi Notification API trước khi commit DB, không có inbox hoặc unique ledger.
- Policy service timeout thì `allow=true`.
- Event rev 12 đến sau `subscription_revoked` rev 13.

Đội kỹ thuật kết luận: “TLS và HMAC đã giải quyết cả giả mạo lẫn message lặp.”

### 15.2. Nhiệm vụ

1. Tìm ít nhất **tám thiếu hụt hoặc giả định nguy hiểm**.
2. Viết hai invariant về identity/integrity và ba invariant về idempotency/authorization.
3. Thiết kế envelope ràng buộc type, tenant, aggregate, operation, cycle và revision.
4. Đề xuất thay HMAC chung để consumer chỉ verify theo threat model.
5. Viết flow consumer có inbox, ledger unique và ACK sau commit.
6. Xử lý rev 12 đến sau revocation 13 mà không hồi sinh quyền.
7. Đưa ra các test crash/race/tenant/signature và bằng chứng nghiệm thu.
8. Nêu rủi ro còn lại ngay cả khi integrity và ledger PASS.

### 15.3. Hướng phân tích

**Các lỗi trọng tâm:** HMAC chung cho phép mọi bên giữ secret tạo MAC; envelope không được ký toàn phần; broker ACL/producer permission chưa được chứng minh; consumer tin tenant; phép cộng ngày không idempotent; thiếu business unique và atomic transaction; notification ngoài transaction không có key riêng; fail-open khi policy timeout; event cũ hồi sinh quyền; DLQ replay không có state check.

**Bất biến:** chỉ Billing được ủy quyền phát settlement đã xác minh; message không rõ nguồn không gây side effect; mỗi cycle có tối đa một activation; grant luôn đúng tenant/plan/payment; event cũ không ghi đè revocation.

**Hướng sửa:** xác minh producer bằng trust policy và cơ chế ký phù hợp, ràng buộc security-relevant fields; kiểm tra Billing source of truth. Ledger có unique business key, inbox dedup, state machine/revision, notification outbox và ACK sau commit. Mỗi bước bất định phải hold/reconcile chứ không tự ALLOW.

**Bằng chứng:** kiểm thử hai consumer cạnh tranh, crash sau commit trước ACK, chữ ký sai, event cùng ID khác digest, đổi tenant, replay cũ, failover và key rotation. Kiểm tra ledger, trạng thái quyền và audit, không chỉ HTTP response.

**Rủi ro còn lại:** signer có thể bị chiếm, Billing có thể dùng trạng thái provider sai, token/workload có thể có quyền thừa hoặc schema mới làm thay đổi ngữ nghĩa; vẫn cần least privilege, monitoring, sự cố và review.

### 15.4. Câu hỏi tự đánh giá

**Một event signature PASS được gửi 100 lần có an toàn không?** Chưa đủ. Cần durable idempotency theo event và business scope, kiểm tra revision và authorization.

**Inbox đã có event ID nhưng payload digest khác, có thể ACK như duplicate không?** Không. Đây là xung đột cần từ chối/quarantine và cảnh báo.

**Broker đảm bảo thứ tự trong một partition, có được bỏ revision check không?** Không nên. DLQ, nhiều partition, failover và state từ nguồn khác vẫn cần kiểm tra phiên bản/thứ tự nghiệp vụ.

**Khi event không được verify do key store timeout, có nên chấp nhận để giảm queue không?** Không đối với thao tác cấp quyền nhạy cảm. Tạm hoãn và báo thiếu bảo đảm, không tự cấp quyền.

## 16. Sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| TLS đồng nghĩa integrity từ đầu đến cuối | Broker/producer khác vẫn can thiệp payload | Trust boundary, ACL và bảo vệ message theo policy |
| Checksum kèm message đủ chống giả | Attacker sửa cả digest | MAC/signature hoặc integrity từ nguồn tin cậy |
| Chữ ký đúng đồng nghĩa có quyền | Có thể sai tenant, payment, plan | Authorization và authoritative state |
| Chỉ ký `payload` | Header type/tenant/topic bị hoán đổi | Bảo vệ hoặc kiểm tra độc lập ngữ cảnh |
| Tin thuật toán/key URL trong message | Attacker chọn trust root | Allowlist và trust store độc lập |
| HMAC chung cho mọi consumer | Consumer có thể ký như Billing | Tách khả năng ký/verify hoặc phân quyền key |
| Dedup chỉ theo event ID | Hai event ID tạo cùng effect | Business unique key |
| Check-then-insert không khóa | Race giữa replica | Unique constraint/transaction |
| ACK trước commit | Có thể mất event | ACK sau durable commit |
| Gửi email trước commit | Side effect khó rollback | Notification outbox/idempotency riêng |
| Timestamp mới là đủ | Event giả/cũ vẫn có thể gây effect | Revision, replay policy, source state |
| Revocation bị event cũ ghi đè | Hồi sinh quyền | State machine/aggregate revision |
| Policy timeout thì allow | Mở quyền lúc thiếu bảo đảm | Fail-safe và backpressure |
| DLQ replay bỏ validation | Đưa message cũ/giả vào luồng nhạy cảm | Cùng verification và dedup |
| TTL inbox quá ngắn | Replay muộn tạo effect mới | Durable business ledger |
| Log toàn message | Rò rỉ dữ liệu và secret | Structured safe metadata, RBAC, retention |
| “Exactly once” của broker đủ mọi tầng | External side effect và DB khác scope | Outbox/inbox/ledger và đối soát |

## 17. Checklist review trước release

### A. Tính toàn vẹn và nguồn tin cậy

- [ ] Có threat model cho producer, broker, consumer, DLQ và failover.
- [ ] Producer có quyền publish đúng topic/event type/môi trường, không dùng credential chung rộng.
- [ ] Envelope có schema, event ID, operation, tenant, aggregate, revision và payload phù hợp.
- [ ] Các trường ảnh hưởng quyền được ký/xác minh hoặc lấy lại từ nguồn có thẩm quyền.
- [ ] Key/signature policy có allowlist, identity, scope, rotation và revocation.
- [ ] Parser từ chối nội dung mơ hồ, vượt size limit hoặc schema không hỗ trợ.
- [ ] TLS/mTLS, ACL, source validation và integrity có phạm vi rõ, không đánh đồng với authorization.

### B. Idempotency và state

- [ ] Phân biệt `event_id`, `business_operation_id` và business effect key.
- [ ] Có inbox/dedup bền và xử lý cùng event ID nhưng khác digest.
- [ ] Có business unique constraint chống hai event ID cho một hiệu lực.
- [ ] Grant/inbox/outbox được commit atomically hoặc có mô hình nhất quán kiểm chứng được.
- [ ] ACK sau commit; crash/retry/race đã kiểm thử.
- [ ] Event đến trễ không ghi đè revocation hoặc state mới.
- [ ] Revision gap và unknown state được hold/reconcile; không ALLOW mặc định.
- [ ] DLQ replay vẫn phải xác minh identity, integrity, authorization và state.
- [ ] External effects có idempotency/reference và quy trình đối soát.
- [ ] TTL/retention không cho phép replay muộn nhân đôi business effect.

### C. Vận hành, bằng chứng và bảo mật

- [ ] Producer, relay, consumer, replay operator và admin có quyền tối thiểu.
- [ ] Không đưa secrets, token hoặc dữ liệu thanh toán nhạy cảm vào broker/DLQ/log.
- [ ] Có alert cho signature fail, schema reject, unknown, duplicate, gap, unexpected grant và outbox lag.
- [ ] Có audit nối event, operation, source identity, state transition và policy revision.
- [ ] Đã thử tamper, spoofing, replay, key rotation, crash, concurrency, cross-tenant và rollback.
- [ ] Có bằng chứng gắn artifact, config/trust policy revision, môi trường và release gate.
- [ ] Có runbook cô lập producer, thu hồi khóa và đối soát/quyết định sửa grant trái phép.
- [ ] Đã ghi residual risks, owner và trigger mở lại review khi thay trust boundary hoặc schema.

## Kết luận

**Message integrity và idempotency** là hai lớp bảo vệ bổ sung cho nhau trong một hệ thống service phân tán. Integrity/authenticity giúp consumer biết **nguồn được xác minh và dữ liệu/ngữ cảnh không bị sửa ngoài chính sách**; authorization và nguồn business có thẩm quyền giúp xác nhận **message có được phép gây tác động cụ thể**; inbox, business ledger, unique constraint, transactional outbox và state machine giúp bảo đảm **retry, replay, crash và out-of-order không nhân đôi hoặc đảo ngược quyền**. Không một chữ ký, một broker “exactly once” hoặc một cache dedup đơn lẻ đủ giải quyết toàn bộ bài toán. Khi kết hợp kiểm tra đúng ranh giới, đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi fail-safe và kiểm thử sự cố, các dịch vụ có thể phối hợp an toàn mà vẫn giữ được bất biến bảo mật và nghiệp vụ.
