# Chống replay trong message

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **replay attack** đối với thông điệp đã xác thực, phân biệt nó với giả mạo chữ ký, nghe lén, gửi trùng do retry và xử lý sai thứ tự.
2. Mô tả vì sao **TLS, mTLS, HMAC, chữ ký số và mã hóa** không tự bảo đảm rằng một thông điệp chỉ được **chấp nhận và gây tác động một lần**.
3. Thiết kế cơ chế **freshness** bằng timestamp, nonce, message ID, sequence/epoch, expiration, challenge hoặc transaction ID phù hợp với từng giao thức.
4. Ràng buộc chứng cứ xác thực vào **sender, audience, tenant, hành động, endpoint, nội dung và ngữ cảnh** để ngăn chuyển một message hợp lệ sang miền khác.
5. Sử dụng **atomic anti-replay store**, durable inbox, idempotency key, transaction và outbox để tránh duplicate side effect trong hệ thống bất đồng bộ.
6. Lựa chọn failure mode an toàn khi cache/Redis, broker, policy service, đồng hồ hoặc mạng gặp lỗi; xử lý rotation key, nhiều region và retry đúng.
7. Lập ma trận kiểm thử có cả kết quả âm, side effect và bằng chứng sau restart/failover; viết ADR cho một kiến trúc message security trước triển khai.

## 1. Một message có chữ ký hợp lệ vẫn có thể là tấn công

Giả sử hệ thống thanh toán nhận webhook:

```http
POST /webhooks/payments HTTP/1.1
Host: billing.example.test
Content-Type: application/json
X-Sender-Id: payment-partner
X-Message-Id: evt-9234
X-Issued-At: 1800000000
X-Signature: <HMAC-signature>

{"invoice_id":"inv-42","event":"payment.succeeded","amount_minor":250000}
```

Đối tác thực sự phát thông điệp này và hệ thống kiểm tra HMAC thành công. Kẻ tấn công hoặc một thành phần có quyền đọc traffic/log/message queue **không cần biết secret HMAC** nếu có thể lấy bản sao hoàn chỉnh của message và gửi lại qua một đường được chấp nhận.

Nếu handler thực hiện:

```python
if verify_hmac(request):
    credit_customer_balance(request.json["amount_minor"])
```

thì **cùng thông điệp hợp lệ có thể cộng tiền nhiều lần**, dù HMAC không bị bẻ khóa. Một attacker khác có thể đưa message đã ký của tenant A vào endpoint tenant B hoặc dùng chữ ký dành cho webhook để kích hoạt operation quản trị nếu giao thức không ràng buộc rõ audience, action và resource.

**Replay attack** là việc **phát lại dữ liệu giao thức đã từng hợp lệ**, hoặc bản sao của một thông điệp đã được xác thực, ở một thời điểm/bối cảnh không được phép để lặp hoặc thay đổi tác động. Bản sao không cần bị sửa nội dung.

> **Bất biến cốt lõi:** Một message có nguồn/tính toàn vẹn hợp lệ chỉ được tạo tác động **trong đúng phạm vi và cửa sổ hợp lệ**, theo **số lần và ngữ nghĩa nghiệp vụ đã được ủy quyền**. Không coi “chữ ký đúng” đồng nghĩa “đây là lần sử dụng đầu tiên”.

Chống replay thuộc chủ đề **Secure communication** và hỗ trợ các nguyên tắc thiết kế an toàn: trust boundaries, mặc định từ chối, kiểm tra quyền ở mọi lần truy cập, đặc quyền tối thiểu, phòng vệ chiều sâu, giảm bề mặt tấn công và xử lý lỗi fail secure.

## 2. Các khái niệm phải phân biệt

| Khái niệm | Câu hỏi nó trả lời | Điều **không** tự bảo đảm |
|---|---|---|
| **Authentication** | Message đến từ chủ thể được xác minh nào? | Message chưa từng được gửi |
| **Integrity / HMAC / signature** | Nội dung được bảo vệ có bị sửa, có được ký bởi key được phép? | Freshness, đúng resource hoặc chỉ xử lý một lần |
| **TLS/mTLS** | Peer kết nối là ai, kênh truyền có được bảo vệ? | Bản sao message lấy từ log/queue sẽ không bị gửi lại ở kết nối mới |
| **Timestamp / expiration** | Message còn trong khoảng thời gian có thể chấp nhận? | Không bị replay **nhiều lần trong khoảng đó** |
| **Nonce** | Một giá trị dùng một lần để phân biệt lần gửi | Không có ích nếu verifier không nhớ đã thấy nonce |
| **Message/event ID** | Sự kiện logic hoặc bản giao nhận nào? | Không tự phân biệt hai nghiệp vụ có ID bị tạo sai hoặc bị thay |
| **Sequence number / epoch** | Message đứng ở vị trí nào trong dòng được sắp thứ tự? | An toàn cho mọi hệ thống nhiều producer, nhiều partition |
| **Replay cache / nonce ledger** | Giá trị đã được chấp nhận trong cửa sổ chưa? | Exactly-once side effect qua crash nếu chỉ lưu trạng thái tạm |
| **Idempotency** | Thực hiện lại cùng lệnh có gây tác động khác không? | Tính hợp lệ mật mã hoặc authorization của lệnh |
| **Durable inbox** | Event đã nhận/xử lý/hoàn tất với outcome nào? | Tự động kiểm tra chữ ký hoặc quyền của sender |
| **Transactional outbox** | State change và ý định phát event có cùng transaction bền vững? | Downstream không bao giờ nhận trùng |
| **AEAD nonce / IV** | Mỗi lần mã hóa với khóa/thuật toán dùng nonce thích hợp chưa? | Application message không bị xử lý lại sau giải mã |

### 2.1. Replay không giống forgery

Trong **forgery**, attacker tạo hoặc sửa thông điệp để nó có vẻ hợp lệ; HMAC/chữ ký giúp chống khi key và giao thức được dùng đúng. Trong **replay**, thông điệp **đúng nguyên bản** đã có HMAC/chữ ký hợp lệ. Vì vậy chống replay đòi hỏi **state, thời gian, thứ tự hoặc challenge** bên cạnh cryptography.

### 2.2. Replay ác ý và delivery trùng hợp pháp

Broker thường cung cấp mô hình giao nhận **at-least-once**, nên một consumer có thể nhận cùng message nhiều lần do retry, timeout hoặc mất ACK. Không phải mọi lần nhận trùng đều do attacker.

Thiết kế phải phân biệt:

- **Thông điệp sai xác thực, sai audience hoặc hết hạn:** từ chối ở security boundary.
- **Message hợp lệ đã xử lý hoàn tất:** không lặp tác động; có thể trả lại outcome trước đó hoặc ACK duplicate.
- **Message hợp lệ đang xử lý:** không chạy song song trái phép; xử lý lease/lock/processing state.
- **Message hợp lệ được retry sau crash trước commit:** cho phép khôi phục an toàn theo transaction/inbox.
- **Một request mới với business ID mới nhưng nội dung trùng:** authorization và policy nghiệp vụ quyết định; không tự đồng nhất với duplicate network.

Nếu chỉ ghi nonce vào Redis rồi chặn mọi lần tới sau, hệ thống có thể **mất tác vụ** nếu crash giữa lúc lưu nonce và lúc cập nhật DB. Chống replay và xử lý idempotent phải được thiết kế như **hai lớp liên quan nhưng khác mục tiêu**.

## 3. Threat model: replay xảy ra ở những điểm nào?

```mermaid
flowchart LR
    P["Partner đã ký message"] --> EDGE["HTTPS webhook endpoint"]
    EDGE --> Q[("Ingress / queue")]
    Q --> W["Worker"]
    W --> DB[("Billing database")]
    EDGE -. "Trace/log raw message" .-> L[("Logs / diagnostic")]
    L -. "Đọc và phát lại" .-> A["Attacker hoặc worker bị chiếm"]
    A -->|"Replay qua endpoint"| EDGE
    A -->|"Replay trực tiếp vào queue nếu có quyền"| Q
```

Các ranh giới:

1. **Partner → public endpoint:** kẻ ở mạng/đường trung gian, proxy, hệ thống log hoặc client có thể có bản sao thông điệp.
2. **Gateway → backend:** nếu backend tin header `X-Verified=true` không được bảo vệ, attacker có thể bỏ qua bước xác thực hoặc replay nội bộ.
3. **Endpoint → broker:** message queue và dead-letter queue có thể được đọc/replay trong nhiều ngày.
4. **Broker → worker:** một message có thể được giao lại hoặc thay thứ tự.
5. **Worker → DB/payment provider:** side effect có thể xảy ra dù ACK/response bị mất.
6. **Control plane → data plane:** replay một config cũ đã ký có thể bật lại route/quyền yếu.
7. **Multi-region/failover:** nonce ledger hoặc inbox bị rollback, replication chậm hoặc split-brain có thể cho message cũ qua lần nữa.

### 3.1. Những tài sản cần bảo vệ

- Số dư, hóa đơn, quyền phê duyệt thanh toán và chứng từ.
- Quyền IAM, role assignment, policy, token/certificate và phiên người dùng.
- Công việc gửi email/SMS, xuất báo cáo, kích hoạt webhook và đối tác thanh toán.
- Route/config của gateway và control-plane commands.
- Bằng chứng audit, trạng thái xử lý job, transaction/outbox, replay ledger.
- HMAC secret, public-key trust store, signer identity và cấu hình thời gian.

### 3.2. Mục tiêu của attacker

- Lặp lại một hành động có lợi: hoàn tiền, nạp tiền, cấp coupon, gửi lệnh chuyển khoản.
- Đưa một message hợp lệ ở tenant A sang tenant B (**cross-context replay**).
- Phát lại lệnh cấp quyền cũ sau khi quyền đã bị thu hồi (**rollback/replay**).
- Gửi lại một webhook cũ để làm thay đổi state machine theo hướng trái phép.
- Gây **DoS** bằng hàng loạt message giả/nonce khiến cache, log, KMS hoặc DB đầy.
- Khai thác race của hai worker cùng xử lý một event trước khi có đánh dấu duplicate.
- Khai thác outage của cache để hệ thống chuyển sang chế độ **allow-on-error**.

**Giả định:** attacker có thể sở hữu một bản sao message hợp lệ nhưng **không nhất thiết có secret ký**. Nếu secret ký bị lộ, attacker có thể tạo message mới hợp lệ về mật mã; chống replay một mình không giải quyết **key compromise**.

## 4. Tại sao TLS và HMAC không tự chống replay?

### TLS

TLS 1.2/1.3 bảo vệ record layer bằng sequence/nonce và cơ chế xác thực để tránh sửa/phát lại record theo ngữ cảnh phiên TLS. Nhưng khi attacker có **một HTTP webhook đã ký từ log**, họ có thể mở **một kết nối TLS mới hoàn toàn hợp lệ** tới server và gửi nguyên body/header cũ. TLS bảo vệ kênh mới, không biết webhook đã được xử lý hôm qua.

### mTLS

mTLS xác minh identity peer trong kết nối hiện tại. Một workload bị chiếm có client key hợp lệ có thể phát lại message của chính nó. Nếu một hệ thống chỉ dựa vào mTLS, một request đã được ký ở cấp ứng dụng nhưng được chuyển qua broker cũng có thể cần cơ chế chống trùng sau TLS termination.

### HMAC và chữ ký số

Chữ ký chứng minh nội dung được ký bằng private key/secret tương ứng với signer được tin, nếu canonicalization và key policy đúng. Nó **không có đồng hồ** và không thể tự nhớ “message này đã dùng”. Muốn thêm freshness, cần đưa timestamp/nonce/sequence vào dữ liệu ký và verifier kiểm tra các trường đó.

### Encryption và AEAD

Mã hóa có thể bảo vệ payload khỏi đọc lén. Một ciphertext AEAD xác thực hợp lệ có thể được **giải mã nhiều lần** nếu ứng dụng không kiểm tra replay. **Nonce của AEAD** dùng để bảo đảm yêu cầu mật mã mỗi lần mã hóa, không tự là bản ghi event đã xử lý.

### TLS 1.3 0-RTT

TLS 1.3 hỗ trợ **early data/0-RTT** trong một số hoàn cảnh, có rủi ro replay theo thiết kế giao thức. Không xử lý thanh toán, đổi quyền, xóa dữ liệu hay action không idempotent bằng early data khi thiếu chính sách và kiểm soát replay thích hợp. Một số hệ thống chọn **không cho phép 0-RTT** ở API có side effect.

## 5. Xác định bảo đảm nào hệ thống thật sự cần

Đừng đặt mục tiêu mơ hồ “không bao giờ thấy message trùng”; hãy định nghĩa các bất biến đo được.

| Use case | Rủi ro replay | Bảo đảm phù hợp |
|---|---|---|
| Webhook `payment.succeeded` | Ghi nhận cùng payment hai lần | Xác thực nguồn + freshness + event ID + durable idempotent ledger |
| `POST /transfer` | Tạo hai chuyển tiền từ một yêu cầu | Authorization + idempotency key theo actor/transaction + kiểm soát transaction |
| API đọc công khai | Tải lại có thể chỉ tốn tài nguyên | Rate limit, caching, timeout; chống replay nghiêm ngặt có thể không cần |
| Đổi role/IAM | Phát lại grant cũ sau revoke | Chữ ký + actor/action/target + expiry + revision/epoch + policy hiện tại |
| Config gateway ký số | Rollback về bản route/auth yếu | Verify signer/scope + monotonic version bền vững + controlled rollback |
| Worker queue | Delivery trùng, race, out-of-order | Durable inbox/lease + conditional update + outbox |
| Login challenge | Phát lại bằng chứng xác thực cũ | Challenge nonce, expiration và binding tới phiên/ngữ cảnh |
| Truyền lệnh thiết bị | Replay lệnh mở khóa hoặc bật relay | Signed counter/sequence/challenge và state chống rollback |

**Mục tiêu nên viết theo side effect:** “Một payment ID chỉ được chuyển từ PENDING sang PAID một lần và không cộng ledger trùng, kể cả khi nhận cùng webhook 100 lần, restart worker hoặc timeout sau commit.” Điều này mạnh hơn “API trả 409 ở lần gửi thứ hai”.

## 6. Một message an toàn cần ràng buộc những gì?

Một message có chữ ký hoặc HMAC nên định nghĩa **hợp đồng bảo mật** đủ cụ thể:

```json
{
  "sender": "payment-partner",
  "audience": "billing-webhook-api",
  "tenant_id": "tenant-a",
  "action": "payment.confirm",
  "method": "POST",
  "path": "/webhooks/payment",
  "event_id": "evt-9234",
  "issued_at": 1800000000,
  "nonce": "qLazO1pZo5d3S7YvIc9HCHh5",
  "body_sha256": "<SHA-256 của bytes body thực tế>"
}
```

Đây là **metadata minh họa**, không phải một chuẩn message độc lập. Khi thiết kế sản xuất, cần nêu chính xác **bytes được ký**, biểu diễn timestamp, key ID, encoding, trường được ký và cách verifier so khớp.

### 6.1. Danh mục các trường phải bảo vệ

| Trường | Bảo vệ gì? | Lỗi nếu bỏ |
|---|---|---|
| `sender/issuer` | Xác định principal và key policy | Chọn key/role không đúng nguồn |
| `audience` | Đích nhận được phép | Message của API A được dùng ở API B |
| `tenant/resource scope` | Phạm vi dữ liệu | Cross-tenant replay |
| `action`, method, path | Ngữ nghĩa của lệnh | Chữ ký của GET/read bị dùng cho write |
| `body digest` hoặc bytes body | Tính toàn vẹn payload thật | Metadata hợp lệ nhưng body bị thay |
| `issued_at` / expiry | Giới hạn cửa sổ thời gian | Event từ rất lâu vẫn còn chấp nhận |
| `nonce` | Phân biệt một lần dùng | Lặp HMAC đúng trong cửa sổ |
| `event_id` | Gắn với sự kiện nghiệp vụ | Không phát hiện xử lý duplicate logic |
| `key_id` | Chọn khóa đã được cấp | Key confusion hoặc dò root ngoài trust store |
| `protocol version` | Ngữ nghĩa ký và parser | Đổi cách diễn giải bytes ngoài ý muốn |

**Không chỉ ký body rồi tin headers không được bảo vệ.** Nếu tenant hoặc action nằm trong header không ký, attacker có thể giữ body/HMAC và thay scope. Nếu hệ thống có route/path được reverse proxy viết lại, phải định nghĩa **canonical endpoint** theo hợp đồng được hai phía thống nhất, không lấy `X-Forwarded-Host` tự khai làm audience.

### 6.2. Canonicalization

Hai bên phải cùng hiểu **chuỗi bytes chính xác** cần ký:

- JSON có thể đổi thứ tự field hoặc whitespace mà biểu diễn cùng object.
- Duplicate JSON keys có thể được hai parser hiểu khác nhau.
- Unicode normalization, URI encoding, query parameter trùng và chữ hoa/thường trong header có thể làm lệch bytes.
- Proxy có thể sửa path hoặc format header.
- Body có thể được nén/giải nén, làm bytes khác nhau giữa bên ký và bên xác minh.

Một cách đơn giản: **ký exact raw request body bytes** cùng một phần metadata chuẩn hóa được giao thức quy định rõ. Sau khi kiểm tra signature, vẫn phải validate schema và chống duplicate-field/ambiguous parse khi dữ liệu ảnh hưởng quyết định quyền.

### 6.3. Chọn khóa theo nguồn đã được đăng ký

Trường `key_id` trong message **chỉ để chọn một key có sẵn trong cấu hình tin cậy** của receiver. Nó không cho phép tải secret/public key từ URL do message tự khai rồi tin ngay. Nếu dùng nhiều sender, kho key phải ràng buộc `(sender, key_id, environment, purpose)` và policy tương ứng.

**Ký hợp lệ không chứng minh hành động được cấp quyền.** Receiver vẫn kiểm tra tài nguyên, tenant, event type, trạng thái và workflow.

## 7. Timestamp: hữu ích nhưng không đủ

Một protocol có thể chấp nhận message nếu:

```text
server_now - maximum_age <= issued_at <= server_now + future_clock_skew
```

Ví dụ minh họa:

- `maximum_age = 300 giây`: từ chối message quá 5 phút tính từ thời điểm phát.
- `future_clock_skew = 30 giây`: từ chối timestamp quá xa tương lai.
- Đồng hồ của sender/receiver cần được đồng bộ theo cơ chế vận hành tin cậy.

**Cửa sổ này cho phép message được chấp nhận nhiều lần** nếu thiếu nonce ledger hoặc idempotency.

### 7.1. Cửa sổ và độ lệch giờ

Đặt cửa sổ quá ngắn có thể làm mất message hợp lệ khi mạng chậm, broker backlog hoặc thiết bị offline. Quá dài tăng cơ hội replay và chi phí lưu nonce.

Không chọn “5 phút” như một giá trị bắt buộc. Hãy dựa trên:

- SLA giao nhận và retry của sender.
- Độ trễ/lệch giờ đo được.
- Độ nhạy của side effect.
- Mô hình online/offline và queue retention.
- Cơ chế revoke/rotation, yêu cầu chống replay state.

### 7.2. Đồng hồ có thể nhảy

NTP/đồng hồ hệ thống có thể bị lệch hoặc chỉnh. Nếu đồng hồ nhảy lùi, một message cũ có thể trông như còn mới. Cần bảo vệ time source theo threat model, monitor clock drift và không cho một workload ít quyền tùy ý sửa đồng hồ hoặc anti-replay epoch.

**Nonce ledger và durable idempotency** bổ sung cho timestamp, không phụ thuộc hoàn toàn vào đồng hồ.

### 7.3. TTL ledger phải bao phủ cửa sổ chấp nhận

Nếu receiver chấp nhận message sớm tối đa `future_skew` và muộn tối đa `maximum_age` so với `issued_at`, nonce có thể cần được nhớ **ít nhất** tới thời điểm muộn nhất còn được chấp nhận.

Ví dụ `maximum_age = 300`, `future_skew = 30`: message lần đầu có thể được chấp nhận ở `issued_at - 30` và còn được chấp nhận tới `issued_at + 300` — khoảng **330 giây**. Vì vậy TTL `60 giây` là sai. Trong ví dụ code, dùng TTL `360 giây` làm **đệm minh họa**, nhưng production phải xem sự bảo đảm của cache, clock, replication và SLA cụ thể.

## 8. Nonce và message ID: các vai trò không giống nhau

### 8.1. Nonce chống phát lại một lần gửi

**Nonce** là một giá trị dùng một lần trong scope được xác định. Sender có thể tạo bằng CSPRNG (ví dụ `secrets.token_urlsafe()`), hoặc dùng counter có quản lý nếu protocol quy định.

Receiver phải:

1. Xác minh chữ ký và quyền cơ bản.
2. Kiểm tra freshness.
3. Xác định namespace chống replay theo sender/tenant/protocol/audience.
4. Thực hiện thao tác **đặt trạng thái nếu chưa từng thấy** một cách nguyên tử.
5. Từ chối hoặc phân loại message khi giá trị đã được ghi.

Một `set` trong bộ nhớ của một worker **không dùng được** để chống replay giữa nhiều Pod hoặc sau restart.

### 8.2. Event ID chống xử lý lại một sự kiện nghiệp vụ

Đối tác có thể retry **cùng event ID** với nonce/timestamp/signature mới. Nonce ledger sẽ cho phép vì đây là request mới được ký đúng, nhưng **ledger nghiệp vụ phải nhận ra cùng event** để không cộng tiền hai lần.

Vì vậy phải phân biệt:

```text
Nonce: chống dùng lại exact authenticated delivery.
Event ID: nhận diện sự kiện logic giữa các lần giao nhận.
Payment ID / operation ID: giữ idempotency của tác động nghiệp vụ.
```

Không tự dùng `key_id` làm một phần của khóa idempotency nghiệp vụ: khi signer rotate từ key A sang key B, **cùng event ID không được biến thành một payment mới**.

### 8.3. Nonce có nhất thiết không đoán được không?

Với một request được ký đúng, **tính duy nhất** và khả năng receiver nhớ đã thấy là điều quyết định chống replay. Nonce ngẫu nhiên từ CSPRNG giúp giảm va chạm và khó đoán, hữu ích cho nhiều protocol; một counter cũng có thể phù hợp nếu có quy tắc chính xác về sender/session, lưu state bền vững và chống rollback.

Đừng nhầm message nonce với **AEAD encryption nonce**. Việc dùng lại nonce mã hóa với một số thuật toán/mode có thể gây hậu quả mật mã nghiêm trọng ngay cả khi application replay ledger không báo duplicate.

## 9. Sequence number, epoch và chống rollback

Không phải mọi ứng dụng nên dùng timestamp/nonce ngẫu nhiên. Với một luồng lệnh có thứ tự, có thể sử dụng:

- `sequence`: số tăng dần của sender trong một stream.
- `epoch`: thế hệ phiên/key/producer khi restart hoặc leader change.
- `stream_id`: namespace để không trộn sequence của hai producer.
- `last_accepted_sequence`: trạng thái được bảo vệ bền vững ở verifier.
- `window/bitmap`: cho phép một số message đến lệch thứ tự khi protocol cần.

```mermaid
flowchart TD
    M["Authenticated message: sender, stream, epoch, seq"] --> V{"Đúng identity, action, audience, signature?"}
    V -- "Không" --> X["Từ chối"]
    V -- "Có" --> S{"Epoch/sequence hợp lệ theo policy?"}
    S -- "Cũ/trùng/ngoài cửa sổ" --> X
    S -- "Hợp lệ" --> C["Commit trạng thái sequence và side effect theo hợp đồng"]
    C --> A["ACK outcome / audit"]
```

### 9.1. Khi sequence là lựa chọn tốt

- Thiết bị gửi lệnh/telemetry có một writer chính.
- Dòng cấu hình có revision tăng và yêu cầu chống downgrade.
- Giao thức điều khiển có state machine rõ.

### 9.2. Khi sequence có thể làm mất message hợp lệ

Một global sequence cho queue nhiều partition có thể khiến message `101` đến trước `100`. Nếu receiver đặt `last=101` rồi từ chối `100`, nó có thể bỏ mất thao tác hợp lệ.

Đừng dùng một counter toàn hệ thống nếu không bảo đảm thứ tự. Cân nhắc sequence per sender/partition, reorder window, processing dependency hoặc model idempotent theo event ID.

### 9.3. Restart và failover

Khi sender hoặc receiver restart:

- Counter không được reset về 0 mà vẫn dùng cùng identity/epoch theo cách cho phép replay.
- Epoch mới phải được **xác thực/ủy quyền**, không chỉ là số do attacker tự khai.
- Verifier không được phục hồi snapshot state cũ rồi tin config đã bị thu hồi.
- Multi-region phải xác định nơi nào là nguồn trạng thái có thẩm quyền.

## 10. HMAC webhook: quy trình xác minh an toàn

Với webhook dùng HMAC-SHA-256, receiver có thể triển khai pipeline:

```mermaid
sequenceDiagram
    participant P as Partner sender
    participant E as Webhook endpoint
    participant K as Key/identity registry
    participant N as Atomic replay ledger
    participant I as Durable inbox + business DB
    P->>E: Message + signature + timestamp + nonce + event ID
    E->>E: Giới hạn size, parse header an toàn
    E->>K: Lấy key cho sender/key_id từ policy
    K-->>E: Key đã được cấp cho webhook endpoint
    E->>E: HMAC + compare_digest + audience + time
    alt Invalid signature/scope/time
        E-->>P: Reject, không side effect
    else Valid authenticated delivery
        E->>N: Reserve(sender, audience, nonce) nguyên tử
        alt Already seen
            N-->>E: Duplicate
            E-->>P: Duplicate/no new execution
        else First verified delivery
            N-->>E: Reserved
            E->>I: Transactional event ID / business effect
            I-->>E: Completed, processing hoặc previous outcome
            E-->>P: ACK theo contract
        end
    end
```

**Sơ đồ tách hai mục tiêu:** ledger nonce phát hiện **same authenticated delivery**, còn durable inbox/business ledger ngăn **cùng event logic làm side effect hai lần**. Với tác vụ quan trọng, phải phối hợp giữa reserve và transaction để tránh trường hợp reserve thành công nhưng crash trước xử lý.

### 10.1. Thứ tự kiểm tra quan trọng

1. **Rate/size limit trước** để tránh attacker dùng request lớn làm cạn CPU/memory.
2. Parse metadata với schema nghiêm ngặt; không cho một header có nhiều cách diễn giải.
3. Xác định sender/key từ **allowlist đã đăng ký**; không tải HMAC secret từ URL do attacker gửi.
4. Tính signature trên bytes được quy định; dùng hàm so sánh an toàn như `hmac.compare_digest`.
5. Kiểm tra issuer, audience, action, tenant, method/path, timestamp và cấu hình key active/revoked.
6. **Chỉ sau xác thực mới ghi nonce ledger**, tránh request giả lấp đầy replay store và ngăn một message hợp lệ.
7. Gắn kết action với trạng thái nghiệp vụ, transaction/inbox và quyền resource tại điểm thực thi.
8. Không log body/credential/signature đầy đủ; dùng metadata/ID đủ cho audit.

### 10.2. Vì sao không được reserve trước signature?

Nếu hệ thống nhận `nonce=N` rồi ghi “đã dùng” **trước khi xác thực**, attacker có thể gửi một request sai chữ ký với nonce đã quan sát hoặc đoán được, làm chặn request thật. Đây là kiểu **nonce poisoning**. Việc kiểm tra signature trước ledger giảm nguy cơ này, dù vẫn cần rate limit vì HMAC verification cũng tiêu thụ tài nguyên.

### 10.3. `compare_digest` làm gì?

`hmac.compare_digest` giúp tránh một số timing leaks khi so chữ ký cùng loại. Nó **không** sửa lỗi canonicalization, sai key, key lộ, thiếu audience hoặc replay ledger. Cần đảm bảo chữ ký có format/length hợp lệ trước so sánh.

## 11. Ví dụ Python: xác minh HMAC và anti-replay tại boundary

Ví dụ dùng thư viện chuẩn Python để học các bất biến. Các bản ghi `RequestMessage` được mô hình hóa sau khi parser đã kiểm tra kích thước, encoding và không có header/JSON key trùng nghĩa. Trong sản xuất, parser cần bảo vệ cả **raw request**; không nhận một dataclass từ caller rồi coi nó là đáng tin.

### 11.1. Protocol và trạng thái an toàn

```python
from dataclasses import dataclass
from hashlib import sha256
from hmac import compare_digest, new as hmac_new
from json import dumps
from re import fullmatch
from threading import Lock
from typing import Protocol


MAX_BODY_BYTES = 262144
MAX_AGE_SECONDS = 300
MAX_FUTURE_SKEW_SECONDS = 30
# Có đệm so với 300 + 30 giây của cửa sổ chấp nhận.
REPLAY_TTL_SECONDS = 360


@dataclass(frozen=True)
class RequestMessage:
    sender: str
    key_id: str
    audience: str
    tenant_id: str
    action: str
    method: str
    path: str
    event_id: str
    nonce: str
    issued_at: int
    body: bytes
    signature_hex: str


class ReplayLedger(Protocol):
    def reserve_once(
        self, *, namespace: str, nonce: str,
        now_seconds: int, ttl_seconds: int
    ) -> bool: ...


class InMemoryLedger:
    """Chỉ dùng để minh họa hoặc unit test trong một process.

    Không bền qua restart và không đồng bộ nhiều Pod.
    """
    def __init__(self):
        self._seen: dict[tuple[str, str], int] = {}
        self._lock = Lock()

    def reserve_once(
        self, *, namespace: str, nonce: str,
        now_seconds: int, ttl_seconds: int
    ) -> bool:
        with self._lock:
            # Chỉ xóa record thật sự hết hạn.
            self._seen = {
                key: expire_at
                for key, expire_at in self._seen.items()
                if expire_at > now_seconds
            }
            key = (namespace, nonce)
            if key in self._seen:
                return False
            self._seen[key] = now_seconds + ttl_seconds
            return True


def signed_payload(message: RequestMessage) -> bytes:
    # Phần metadata có canonical form do protocol ấn định.
    # Body thật được ràng buộc qua SHA-256 của raw bytes.
    fields = {
        "protocol": "webhook-v1",
        "sender": message.sender,
        "key_id": message.key_id,
        "audience": message.audience,
        "tenant_id": message.tenant_id,
        "action": message.action,
        "method": message.method,
        "path": message.path,
        "event_id": message.event_id,
        "nonce": message.nonce,
        "issued_at": message.issued_at,
        "body_sha256": sha256(message.body).hexdigest(),
    }
    return dumps(
        fields, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True
    ).encode("ascii")


def expected_hmac(secret: bytes, message: RequestMessage) -> str:
    return hmac_new(
        secret, signed_payload(message), "sha256"
    ).hexdigest()


def verify_and_reserve(
    message: RequestMessage,
    *,
    trusted_keys: dict[tuple[str, str], bytes],
    allowed_tenants: dict[str, frozenset[str]],
    ledger: ReplayLedger,
    now_seconds: int,
    expected_audience: str,
    expected_method: str,
    expected_path: str,
    expected_action: str,
) -> bool:
    # Đây là gate bảo mật cho một delivery; chưa thực thi nghiệp vụ.
    if not isinstance(message.body, bytes):
        return False
    if len(message.body) > MAX_BODY_BYTES:
        return False
    if type(message.issued_at) is not int:
        return False
    if type(now_seconds) is not int:
        return False

    fields = (
        message.sender, message.key_id, message.audience,
        message.tenant_id, message.action, message.method,
        message.path, message.event_id, message.nonce,
        message.signature_hex,
    )
    if not all(isinstance(value, str) for value in fields):
        return False
    if any(len(value) > 256 for value in fields):
        return False
    if fullmatch(r"[A-Za-z0-9_-]{16,128}", message.nonce) is None:
        return False
    if not message.event_id or len(message.event_id) > 128:
        return False
    if fullmatch(r"[0-9a-f]{64}", message.signature_hex) is None:
        return False

    if (
        message.audience != expected_audience
        or message.method != expected_method
        or message.path != expected_path
        or message.action != expected_action
    ):
        return False
    if message.tenant_id not in allowed_tenants.get(
        message.sender, frozenset()
    ):
        return False
    if not (
        now_seconds - MAX_AGE_SECONDS <= message.issued_at
        <= now_seconds + MAX_FUTURE_SKEW_SECONDS
    ):
        return False

    # Không chấp nhận key_id từ message làm một trust anchor mới.
    secret = trusted_keys.get((message.sender, message.key_id))
    if secret is None:
        return False
    expected = expected_hmac(secret, message)
    if not compare_digest(expected, message.signature_hex):
        return False

    # Không dùng key_id trong namespace: cùng nonce gửi lại
    # sau rotation A -> B vẫn không được thành message mới.
    namespace = (
        "webhook-v1:" + message.sender + ":" + message.audience
    )
    # Production cần operation atomic/bền vững với failure handling.
    return ledger.reserve_once(
        namespace=namespace,
        nonce=message.nonce,
        now_seconds=now_seconds,
        ttl_seconds=REPLAY_TTL_SECONDS,
    )
```

### 11.2. Những điểm quan trọng trong thiết kế

**(1) Không lưu shared secret trong request.** `trusted_keys` do runtime cấu hình tin cậy nạp; `key_id` không tự tạo khóa mới. Với nhiều tenant, mapping sender–tenant và quyền issuer cần được bảo vệ.

**(2) Body được ký qua digest của raw bytes.** Caller không được tự chọn `body_sha256` trong payload mà receiver bỏ việc tính lại. Message integrity bao phủ metadata quan trọng và chính nội dung thật.

**(3) Signature được kiểm tra trước nonce ledger.** Request sai HMAC không chiếm một nonce hợp lệ. Signature hex có format và length cố định trước khi so sánh.

**(4) Nonce ledger được scope theo protocol/sender/audience.** Trong hệ thống multi-tenant, có thể dùng namespace thêm tenant nếu identity và policy bảo đảm hợp lý; không dùng key của một sender để che event của sender khác. `key_id` **không phải thành phần quyết định business identity**.

**(5) Cửa sổ chấp nhận timestamp bị giới hạn cả hai phía.** Phải dùng giờ của server và nguồn thời gian được vận hành đúng. Timestamp là dữ liệu do sender ký, không phải thẩm quyền tuyệt đối.

**(6) `InMemoryLedger` chỉ cho unit test.** Nó không chịu crash, failover, chạy nhiều replica hoặc mất bản ghi khi rollback. Không dùng để bảo đảm chống replay cho thanh toán production.

**(7) Ledger.reserve_once có thể ném lỗi.** Trong production cần bắt lỗi ở endpoint và **không tiếp tục thực thi** nếu không xác định được trạng thái anti-replay theo chính sách. Ví dụ chỉ có `bool` nhằm làm rõ điều kiện; cần typed failure/metrics ở service thật.

**(8) Hàm chỉ kiểm tra delivery.** `event_id` chưa được dùng chống duplicate business event. Durable inbox và data-store transaction phải ngăn **same event ID signed với nonce khác** tạo thêm side effect.

**(9) Audit/redaction cần thêm bên ngoài.** Không log raw HMAC secret, toàn bộ body nhạy cảm hoặc bearer. Cần lưu sender, event ID, replay decision, timestamp, policy version và correlation phù hợp.

**(10) Giới hạn body size và input type chỉ là lớp đầu.** HTTP server còn cần giới hạn header count/length, request streaming, duplicate headers, canonical path, content type và parser JSON. Nếu ký raw body rồi parser xử lý field trùng một cách mơ hồ, vẫn có thể có lỗi nghiệp vụ.

### 11.3. Unit test mô phỏng message hợp lệ và replay

```python
from dataclasses import replace


TEST_NOW = 1800000000
TEST_SECRET = b"synthetic-education-only-hmac-secret"


def fixture():
    message = RequestMessage(
        sender="payment-partner",
        key_id="partner-key-a",
        audience="billing-webhook-api",
        tenant_id="tenant-a",
        action="payment.confirm",
        method="POST",
        path="/webhooks/payment",
        event_id="evt-9234",
        nonce="testNonce_1234567890abcDEF",
        issued_at=TEST_NOW,
        body=b'{"invoice_id":"inv-42","amount_minor":250000}',
        signature_hex="",
    )
    signed = replace(
        message, signature_hex=expected_hmac(TEST_SECRET, message)
    )
    keys = {("payment-partner", "partner-key-a"): TEST_SECRET}
    tenants = {"payment-partner": frozenset({"tenant-a"})}
    return signed, keys, tenants


def check(msg, keys, tenants, ledger, now=TEST_NOW):
    return verify_and_reserve(
        msg,
        trusted_keys=keys,
        allowed_tenants=tenants,
        ledger=ledger,
        now_seconds=now,
        expected_audience="billing-webhook-api",
        expected_method="POST",
        expected_path="/webhooks/payment",
        expected_action="payment.confirm",
    )


def test_first_valid_message_then_exact_replay():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    assert check(msg, keys, tenants, ledger) is False


def test_tampered_body_does_not_consume_nonce():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    forged = replace(msg, body=b'{"amount_minor":999999999}')
    assert check(forged, keys, tenants, ledger) is False
    # Request thật tới sau không bị nonce poisoning.
    assert check(msg, keys, tenants, ledger) is True


def test_wrong_audience_action_tenant_and_time_are_rejected():
    msg, keys, tenants = fixture()
    for changed in (
        replace(msg, audience="admin-api"),
        replace(msg, action="payment.refund"),
        replace(msg, tenant_id="tenant-b"),
        replace(msg, issued_at=TEST_NOW - 301),
        replace(msg, issued_at=TEST_NOW + 31),
    ):
        assert check(changed, keys, tenants, InMemoryLedger()) is False


def test_valid_resigned_message_with_new_nonce_still_needs_inbox():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    updated = replace(
        msg, nonce="anotherNonce_12345678901234",
        signature_hex="",
    )
    resigned = replace(
        updated,
        signature_hex=expected_hmac(TEST_SECRET, updated)
    )
    # HMAC + nonce layer chấp nhận delivery mới hợp lệ.
    assert check(resigned, keys, tenants, ledger) is True
    # Vì event_id vẫn = evt-9234, durable inbox phải không tạo
    # thêm side effect. Chỉ test endpoint là chưa đủ.


def test_same_nonce_after_key_rotation_is_still_replay():
    msg, keys, tenants = fixture()
    ledger = InMemoryLedger()
    assert check(msg, keys, tenants, ledger) is True
    new_secret = b"synthetic-second-key-for-rotation"
    rotated = replace(
        msg, key_id="partner-key-b", signature_hex=""
    )
    rotated = replace(
        rotated,
        signature_hex=expected_hmac(new_secret, rotated)
    )
    keys[("payment-partner", "partner-key-b")] = new_secret
    assert check(rotated, keys, tenants, ledger) is False


def test_ledger_unavailable_must_not_become_allow():
    msg, keys, tenants = fixture()

    class FailingLedger:
        def reserve_once(self, **kwargs):
            raise OSError("replay store unavailable")

    try:
        check(msg, keys, tenants, FailingLedger())
        assert False, "Failure must not grant execution"
    except OSError:
        pass
    # Endpoint thật phải chuyển lỗi này thành fail-secure/no-effect.
```

**Lưu ý:** Các test là ví dụ đọc/điều chỉnh cho môi trường học tập, không phải báo cáo đã chạy. Một unit test thành công không chứng minh Redis atomicity, HA, ACL, clock drift, key rotation hoặc transaction nghiệp vụ.

### 11.4. Lỗ hổng ngữ nghĩa nếu chỉ có nonce ledger

Có ba tình huống cần xử lý:

1. **Duplicate exact delivery:** nonce đã có → không thực hiện lần hai.
2. **Same business event, nonce mới:** chữ ký và freshness vẫn hợp lệ → **durable inbox theo event ID** không được áp dụng nghiệp vụ lần hai.
3. **Crash sau khi reserve, trước khi commit:** nonce đã đánh dấu dùng nhưng side effect chưa hoàn tất → phải có **status/lease/transaction/recovery** giúp khôi phục mà không mở đường duplicate.

Với thanh toán, không bao giờ xem in-memory `seen` hoặc Redis-only `SETNX` là bảo đảm đầy đủ về **exactly-once business effect**.

## 12. Atomic replay store: Redis, SQL và giới hạn thực tế

### 12.1. Redis `SET ... NX EX`

Một thao tác Redis phổ biến:

```text
SET replay:webhook-v1:sender:audience:nonce "1" NX EX 360
```

Khi Redis server xử lý command thành công và trả kết quả phù hợp, `NX` chỉ đặt key nếu chưa tồn tại, `EX` đặt TTL. Trên **một Redis primary**, thao tác này nguyên tử về mặt lệnh. Điều đó khác hoàn toàn:

```text
if GET(nonce) == null:
    SET(nonce) = used
```

Cặp `GET` rồi `SET` không nguyên tử; hai worker có thể cùng nhìn thấy chưa dùng và cùng thực thi.

**Không nên lấy key Redis từ một chuỗi không kiểm tra độ dài/ký tự.** Với nonce ngoài mạng, nên xác thực format hoặc hash các thành phần sau khi xác định namespace để tránh key injection, log bẩn và phân vùng khó kiểm soát.

### 12.2. Redis replication/failover

Một lệnh được trả ACK từ primary **không tự chứng minh** state đã sao chép bền vững tới mọi replica hoặc không thể mất khi failover. Mô hình Redis, durability mode, replication consistency và failover phải phù hợp với rủi ro. Nếu state bị mất, một nonce cũ có thể được chấp nhận lại.

Với hành động tài chính, cần một **durable business inbox/ledger trong transaction** để bảo đảm tác động không lặp, ngay cả khi Redis replay cache mất state.

### 12.3. SQL unique constraint

Một nguồn dữ liệu có thể dùng uniqueness:

```sql
CREATE TABLE message_inbox (
    sender_id       TEXT NOT NULL,
    tenant_id       TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    body_digest     TEXT NOT NULL,
    status          TEXT NOT NULL,
    result_ref      TEXT,
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (sender_id, tenant_id, event_id)
);
```

**Bất biến schema:**

- Primary key phân biệt **sender/tenant/event ID**, không phân biệt `key_id` để rotation không tạo event mới.
- `body_digest` phát hiện **same event ID nhưng nội dung khác**; không coi là retry hợp lệ.
- `status` thể hiện `RECEIVED`, `PROCESSING`, `COMPLETED` hoặc trạng thái phục hồi được thiết kế.
- `result_ref` giúp trả outcome trước cho sender retry.
- Retention phải bảo đảm không xóa event ID khi event cũ vẫn có khả năng được phát lại theo giao thức/nghiệp vụ.

**Không phụ thuộc vào timestamp của message để tự đưa vào một transaction đã duyệt.** Verifier phải kiểm tra nguồn và quyền trước, còn DB unique constraint bảo vệ việc thực thi nghiệp vụ.

## 13. Durable inbox + business effect: chống double processing

Một quy trình nghiệp vụ có side effect nên cố gắng gắn **claim event** và **tác động database** trong cùng transaction, hoặc dùng state machine/lease có cách khôi phục rõ.

### 13.1. Mô hình transaction đơn giản

```sql
BEGIN;

-- 1. Ghi event đã xác thực; chỉ một transaction sở hữu event mới.
INSERT INTO message_inbox (
    sender_id, tenant_id, event_id, body_digest,
    status, created_at, updated_at
)
VALUES (
    :verified_sender, :verified_tenant, :event_id, :body_digest,
    'PROCESSING', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
)
ON CONFLICT (sender_id, tenant_id, event_id) DO NOTHING
RETURNING event_id;

-- Nếu không INSERT được:
--   Đọc trạng thái/digest cũ ở transaction phù hợp.
--   Nếu digest khác -> security conflict/audit, không thực hiện.
--   Nếu COMPLETED -> trả outcome cũ/ACK duplicate.
--   Nếu PROCESSING -> áp dụng retry/lease protocol, KHÔNG chạy song song.
--   Không tiếp tục phần bên dưới ở nhánh duplicate.

-- 2. Chỉ nhánh event mới hợp lệ đi tiếp.
UPDATE invoices
SET payment_status = 'PAID',
    version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :verified_tenant
  AND payment_status = 'PENDING'
  AND version = :expected_version
RETURNING id;

-- 3. Ghi audit và outbox trong transaction phù hợp.
INSERT INTO outbox_events (
    event_id, tenant_id, event_type, payload
)
VALUES (
    :event_id, :verified_tenant,
    'invoice.payment_recorded', :safe_event_payload
);

UPDATE message_inbox
SET status = 'COMPLETED',
    result_ref = :result_ref,
    updated_at = CURRENT_TIMESTAMP
WHERE sender_id = :verified_sender
  AND tenant_id = :verified_tenant
  AND event_id = :event_id;

COMMIT;
```

**Đây là pseudocode SQL về trình tự**: một triển khai thật phải kiểm tra số hàng cập nhật, transaction isolation, điều kiện amount/payment ID, business unique constraints, audit và xử lý conflict. Không chạy toàn bộ đoạn mẫu như một migration/test trên DB thật khi chưa điều chỉnh và review.

### 13.2. Điểm mấu chốt về rollback khi lỗi

Nếu transaction bị rollback trước commit, cả claim inbox **và business update** cùng bị rollback, cho phép retry có kiểm soát. Nếu commit xong mà response mất, inbox `COMPLETED` giúp không lặp side effect.

Đối với tác động **ngoài transaction DB** như gửi tiền tới đối tác, gửi email, lưu object hoặc gọi API khác, phải kết hợp **outbox, idempotency key phía đối tác, reconciliation và state machine**, vì không thể giả định một transaction SQL bao trùm mọi hệ thống.

### 13.3. Exactly-once có phạm vi

Một broker có thể hỗ trợ tính năng “exactly once” trong một phạm vi cụ thể như read–process–write nội bộ, nhưng **không mặc định** bảo đảm external payment/email/API side effect chỉ xảy ra một lần. Luôn xác định đúng **phạm vi guarantee**, điều kiện commit và điểm lỗi.

**Mục tiêu thực tế:** giao nhận có thể at-least-once, nhưng **business effects có idempotency/uniqueness được chứng minh**.

## 14. Khả năng khôi phục khi message bị trùng hoặc đang xử lý

Một inbox production thường cần trạng thái và lease:

```mermaid
stateDiagram-v2
    [*] --> RECEIVED: validated message / durable claim
    RECEIVED --> PROCESSING: worker claim lease
    PROCESSING --> COMPLETED: business commit + outbox
    PROCESSING --> RETRYABLE: controlled failure / lease expiry
    RETRYABLE --> PROCESSING: lease re-acquired
    PROCESSING --> REJECTED: permanent policy/schema error
    COMPLETED --> COMPLETED: duplicate event => prior outcome
    REJECTED --> REJECTED: duplicate => no side effect
```

**Ý nghĩa:**

- `RECEIVED` được tạo theo transaction có thẩm quyền, không phải chỉ trong memory.
- `PROCESSING` có lease/version giúp tránh hai worker cùng thực thi.
- `COMPLETED` trả outcome đã bền vững hoặc ACK duplicate.
- `RETRYABLE` khác `REJECTED`: transient outage khác permanent invalid message.
- `REJECTED` và audit không cho một message sai trở thành “đã cấp quyền” ở retry kế tiếp.
- Thời điểm một event được đánh dấu `COMPLETED` phải tương thích với side effect thực tế.

### 14.1. Poison messages

Một message luôn lỗi parse hoặc vi phạm policy có thể tạo retry loop vô hạn. Cần phân loại lỗi, giới hạn retry, dead-letter handling, quarantine và audit. Không biến việc vào DLQ thành **một đường chạy không cần xác minh**.

### 14.2. ACK trước hay sau commit?

Nếu consumer ACK broker **trước commit**, crash có thể mất message. Nếu ACK **sau commit**, broker có thể redeliver khi ACK bị mất; inbox phải nhận duplicate và không lặp side effect.

Đối với thao tác có tác động tài chính, ACK sau khi có bằng chứng durable phù hợp thường giúp recovery; nhưng vẫn cần định nghĩa rõ với broker/provider cụ thể.

## 15. Phát hiện cross-context replay và confused deputy

Một event có chữ ký hợp lệ không tự dùng được trong mọi context.

Ví dụ hai API cùng dùng một HMAC secret:

```text
POST /webhooks/payment-confirm  -> được cộng tiền
POST /admin/trigger-refund      -> được hoàn tiền
```

Nếu signature chỉ ký `body` và cả hai endpoint đều chấp nhận một key, attacker có thể thử dùng request của endpoint thứ nhất cho endpoint thứ hai, nếu parser/logic cùng hiểu payload.

**Bảo vệ:** ký và kiểm tra `audience`, `method`, `canonical path`, `action`, `tenant/resource` và `protocol version`. Khóa dùng cho webhook không nên có quyền như khóa ký cấu hình admin.

### 15.1. Giới hạn trust domain

- Message production không được nhận ở staging hoặc ngược lại nếu chính sách không cho.
- Tenant A không tự trở thành tenant B bằng cách đổi URL/query.
- Sender `partner-A` không có quyền phát hành event cho `partner-B`.
- Key dùng ký `payment.succeeded` không tự ký được lệnh `refund.approve`.
- Một message mTLS hợp lệ từ `report-worker` không là quyền sửa IAM.
- Authenticated user chưa chắc được thao tác trên invoice ID bất kỳ.

### 15.2. Thay key không được reset business idempotency

Nếu payment event `evt-9234` được ký lần đầu bằng key A rồi retry bằng key B trong quá trình rotation, **business inbox vẫn phải nhận cùng event**, không thêm key ID vào uniqueness của event logic. Tách key rotation khỏi business event identity.

### 15.3. Phân quyền tại điểm tác động

Ngay cả với request đã xác minh HMAC và chưa có nonce, DB/data service vẫn phải kiểm tra trạng thái invoice, tenant, payment ID, amount/currency và quyền theo nghiệp vụ. Nếu mọi kiểm tra chỉ nằm ở gateway, worker có đường direct DB có thể bypass.

## 16. Đa vùng, nhiều replica và consistency của replay state

Một hệ thống có 6 webhook Pods ở hai region phải tránh trạng thái mỗi Pod tự nhớ nonce.

### 16.1. Anti-replay store phải dùng chung trong phạm vi nhận

Một message có thể tới region A lần đầu và region B lần sau. Nếu store **eventually consistent** mà không có atomic uniqueness trên miền quyền chung, cả hai nơi có thể nhận là lần đầu.

Các lựa chọn thiết kế:

| Cách | Ưu điểm | Rủi ro / yêu cầu |
|---|---|---|
| In-memory per Pod | Nhanh, đơn giản | Không bảo vệ khi nhiều replica, restart hoặc failover |
| Redis central primary `SET NX` | Atomic cho một primary, TTL thuận tiện | Replication/failover durability, outage và scope |
| SQL unique constraint | Bền vững, có thể gắn với business transaction | Độ trễ/throughput, transaction contention |
| Partition theo sender/tenant | Giảm contention, có điểm authority | Cần định tuyến đúng, xử lý rebalancing/failover |
| Idempotency key phía đối tác | Giảm duplicate external effect | Phụ thuộc guarantee và retention của đối tác |
| Sequence/epoch per stream | Hiệu quả với luồng có thứ tự | Out-of-order, counter reset và state rollback |

### 16.2. Chọn consistency theo tài sản

Với log metrics không nhạy cảm, một duplicate có thể chấp nhận. Với chuyển tiền hoặc cấp quyền IAM, **không thể chấp nhận hai region cùng commit tác động trái chính sách**. Có thể cần single-writer/strong consistency, uniqueness trong DB nghiệp vụ hoặc một service có thẩm quyền chịu trách nhiệm.

Không quảng cáo `exactly-once` chỉ vì đặt Redis trước một database không có uniqueness.

### 16.3. Khi replay store bị mất kết nối

Nếu endpoint không thể biết nonce đã dùng:

- **Không được mặc định coi là chưa dùng** và tiếp tục action nhạy cảm.
- Có thể trả mã lỗi retry/defer phù hợp, nhưng response code phải khớp contract với sender.
- Cần giới hạn retry storm và giữ dữ liệu nhận an toàn.
- Nếu durable inbox vẫn bảo vệ business effect, phải có quyết định kiến trúc **rõ** về lớp replay cache tạm, không âm thầm bypass nó.
- Cảnh báo về degradation của anti-replay mechanism và giám sát backlog.

### 16.4. Dữ liệu chống replay cũng cần bảo vệ

Nếu attacker có quyền xóa ledger hoặc sửa `last_sequence`, họ có thể cho message cũ đi lại. Replay ledger phải có IAM/DB role tối thiểu, audit thao tác xóa, retention được phê duyệt và backup/recovery chống rollback tương xứng.

## 17. Key rotation, revocation và thời hạn chấp nhận

Một sender có thể có hai key active trong giai đoạn chuyển đổi. Receiver cần policy:

1. Key A và B được đăng ký **từ nguồn có thẩm quyền**, theo sender/environment/purpose.
2. `key_id` trong message chỉ chọn key **đã được tin**, không cho tự thêm root mới.
3. Khi revoke A, receiver không còn chấp nhận chữ ký bởi A theo thời điểm/policy.
4. Các message đã ghi inbox bằng A vẫn giữ business identity/uniqueness; retry ký lại bằng B không tạo tác động mới.
5. Nonce ledger và event ID có scope đúng, không để key rotation reset duplicate detection.
6. Thời gian cache key, revoke propagation, worker offline và replay state được kiểm thử.
7. Không dùng một shared global signing secret cho cả webhook, JWT, control config và admin command.

### 17.1. Secret bị lộ là mô hình đe dọa khác

Khi HMAC secret bị chiếm, attacker có thể tạo **thông điệp mới, nonce mới, timestamp mới** với chữ ký hợp lệ. Nonce ledger sẽ không chặn những message này. Cần thu hồi key, xoay secret, giới hạn quyền action/resource, kiểm tra audit và các tác động bất thường.

### 17.2. Key scope và key lifecycle

- Mỗi partner/issuer có key riêng khi phù hợp.
- Production/staging và loại message có trust domain riêng.
- Receiver có cách tìm key theo identity/ID với quyền đọc được giới hạn.
- Key dài hạn/secret không nằm trong logs, DLQ, source code, container images hoặc test fixtures có thật.
- Rotate không đòi tắt signature verification.
- Có runbook khôi phục root/issuer khi key bị mất, tránh tự tin key do message gửi lên.

## 18. Replay với message không có đồng hồ tin cậy

Một số thiết bị nhúng, máy offline hoặc hệ thống liên lạc gián đoạn không có đồng hồ đáng tin. Khi đó timestamp window không thể là cơ chế chính.

Các lựa chọn:

- **Server-generated challenge:** bên xác minh phát nonce mới, client ký response gắn nonce và session/action; server tiêu thụ challenge một lần.
- **Monotonic counter:** sender dùng counter không thể reset trái phép trong scope; verifier lưu high-watermark bền vững.
- **Epoch/key generation:** khi thiết bị thay key/firmware, chuyển epoch được ký và xác minh theo policy.
- **Authenticated transaction token:** server cấp một capability giới hạn dùng một lần có trạng thái tiêu thụ và TTL khi đồng hồ phía server đủ tin cậy.

### 18.1. Challenge-response

```mermaid
sequenceDiagram
    participant D as Device
    participant S as Server
    D->>S: Yêu cầu thực hiện hành động
    S->>S: Tạo challenge CSPRNG, lưu TTL và context
    S-->>D: Challenge + audience + action + deadline
    D->>D: Ký challenge + action + device identity
    D->>S: Response có chữ ký
    S->>S: Xác minh key, scope, challenge chưa dùng
    S->>S: Atomically consume challenge
    S-->>D: Outcome hoặc từ chối
```

**Challenge không được tái sử dụng** cho cùng phạm vi sau khi đã tiêu thụ. Challenge phải được gắn với đúng session, sender, action, resource khi cần. Nếu server phát challenge từ CSPRNG nhưng không lưu state hoặc không giới hạn số lần dùng, replay vẫn có thể xảy ra.

### 18.2. Sequence phải chịu mất điện

Nếu thiết bị mất điện và counter quay về 0, verifier cần từ chối sequence cũ hoặc thực hiện **rebootstrap có thẩm quyền**. Không xóa high-watermark chỉ để thiết bị tiếp tục làm việc mà không đánh giá replay risk.

## 19. Error handling, privacy và audit

Một pipeline chống replay nên phân biệt các kết quả:

| Trạng thái | Nội dung | Hành vi |
|---|---|---|
| `INVALID_SIGNATURE` | Không xác thực được nguồn/tính toàn vẹn | Từ chối, không reserve nonce |
| `WRONG_SCOPE` | Sai sender/tenant/audience/action | Từ chối, không side effect |
| `STALE` | Message quá cũ/hết hiệu lực | Từ chối theo policy |
| `FUTURE_TIMESTAMP` | Quá xa tương lai | Từ chối, cảnh báo clock drift nếu cần |
| `REPLAY_DETECTED` | Nonce/challenge/sequence đã dùng | Không thực thi lại delivery |
| `ALREADY_COMPLETED` | Event ID đã hoàn tất | Trả outcome/ACK duplicate có kiểm soát |
| `IN_PROGRESS` | Event ID đang xử lý | Không chạy song song; dùng protocol retry/lease |
| `PAYLOAD_CONFLICT` | Same event ID nhưng body khác | Từ chối và audit, không coi là retry |
| `LEDGER_UNAVAILABLE` | Không chắc nonce đã dùng | Fail secure/defer, không mặc định PERMIT |
| `BUSINESS_CONFLICT` | Trạng thái tài nguyên không cho operation | Không bỏ điều kiện transaction |

### 19.1. Response không nên tiết lộ quá nhiều

Một public endpoint có thể trả mã lỗi chung cho một số lỗi signature/identity để tránh giúp attacker dò key hoặc resource. Bên trong cần log **loại lỗi phân loại** và correlation ID, nhưng không in HMAC secret, raw bearer, toàn bộ body chứa PII hoặc private key.

### 19.2. Rate limit và resource exhaustion

Attacker có thể gửi hàng triệu message sai HMAC, nonce dài bất thường hoặc key ID thay đổi liên tục. Cần size/header caps, sender rate limit, bounded validation, timeout và capacity planning. **Chỉ dùng cache chống replay cho message đã xác minh** để tránh nonce poisoning.

### 19.3. Privacy của replay ledger

Nonce/message ID có thể liên hệ với user/tenant. Lưu tối thiểu đủ cho uniqueness và audit, theo retention và quyền truy cập phù hợp. Không cần lưu raw payload hoặc secret để chứng minh message đã thấy; một hash/tập key có cấu trúc và reference đủ cho nhiều trường hợp.

## 20. Ma trận kiểm thử chống replay R01–R30

| ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| R01 | Webhook hợp lệ lần đầu | Chữ ký, scope, time hợp lệ; xử lý đúng một lần |
| R02 | Gửi lại **exact bytes**, signature, nonce | Replay bị nhận diện; không side effect lần hai |
| R03 | Sửa body nhưng giữ HMAC cũ | Chữ ký sai; không reserve nonce hợp lệ |
| R04 | Sửa tenant/header không được phép | Sai signature hoặc scope; từ chối |
| R05 | Chữ ký cho API A gửi tới API B | Sai audience; từ chối |
| R06 | Dùng đúng body nhưng đổi HTTP method/path | Không áp dụng chữ ký ngoài endpoint đã ký |
| R07 | Timestamp cũ hơn maximum age | STALE, không side effect |
| R08 | Timestamp quá xa tương lai | FUTURE_TIMESTAMP, không side effect |
| R09 | Message đến sát boundary hợp lệ | Xử lý đúng policy thời gian và clock skew |
| R10 | Nonce trùng trong cùng sender/audience | Atomic ledger chỉ cho một lần reserve |
| R11 | Message giả sai HMAC với nonce của message thật | Không gây nonce poisoning |
| R12 | Hai worker đồng thời reserve cùng nonce | Chỉ một reserve thành công |
| R13 | Event ID như cũ, nonce/signature mới | Durable inbox không lặp business effect |
| R14 | Same event ID nhưng body digest khác | PAYLOAD_CONFLICT, audit; không coi là retry |
| R15 | Crash sau nonce reserve, trước business commit | Recovery không mất event hoặc chạy trùng theo contract |
| R16 | Crash sau DB commit, trước ACK | Redelivery trả previous outcome, không double posting |
| R17 | Broker giao lại message nhiều lần | Idempotent consumer và ACK policy đúng |
| R18 | Hai message tới sai thứ tự | Không mất lệnh hợp lệ hoặc phá state machine |
| R19 | Sender counter reset sau restart | Verifier không tự chấp nhận sequence cũ |
| R20 | Phát lại config có version cũ | Anti-rollback state từ chối |
| R21 | Replay cùng message ở region khác | Shared authority/business uniqueness ngăn side effect |
| R22 | Redis failover làm mất nonce record | Durable inbox/transaction vẫn không duplicate nghiệp vụ |
| R23 | Anti-replay store không khả dụng | Không fail open, metric và retry/defer phù hợp |
| R24 | Rotation key A→B, cùng event ID | Idempotency không reset theo key ID |
| R25 | Signer key A bị revoke | Message ký bằng key đó bị từ chối theo policy |
| R26 | Key của partner A dùng cho partner B | Mapping issuer/key/policy từ chối |
| R27 | Attacker gửi key ID và key URL giả | Không thêm key mới từ nguồn chưa tin |
| R28 | TLS 1.3 0-RTT chứa lệnh không idempotent | Không thực thi trái chính sách early-data |
| R29 | Parser nhận duplicate JSON field / header mập mờ | Từ chối hoặc chuẩn hóa an toàn trước quyết định |
| R30 | Rollback/recovery sau sự cố | Không để lại replay bypass, state rollback hoặc quyền store rộng |

### 20.1. Bằng chứng cần thu thập

- Signature/key policy và danh tính sender thật.
- Audience, method/path, tenant, action, event ID được xác minh.
- Thời gian server, cửa sổ freshness và lỗi clock drift.
- Nonce ledger: key namespace, TTL, atomic response, state sau failover.
- Durable inbox: unique constraint, digest, status, lease và previous outcome.
- DB/queue/storage/external API: **số side effect trước và sau**.
- Audit: ai gửi, worker thực hiện, policy version, replay decision, trace ID.
- Kết quả sau restart, concurrency, retry và key rotation.

Một HTTP 409/403 không đủ bằng chứng nếu DB đã cộng tiền lần hai. Ngược lại, một HTTP 200 cho duplicate có thể **đúng contract** khi receiver ACK rằng event cũ đã xử lý thành công mà không lặp tác động.

### 20.2. Mẫu ghi kết quả

```text
TEST_ID: R16
ENVIRONMENT: staging cô lập, dữ liệu giả
SENDER: payment-partner identity test
MESSAGE_ID: evt-9234; tenant-a
FAULT: giả lập mất ACK sau khi DB commit
EXPECTED: retry không tăng ledger balance lần hai
OBSERVED: <điền sau test>
SIGNATURE_AND_SCOPE: <kết quả xác minh đã lọc secret>
NONCE_STATE: <thời hạn và key namespace>
INBOX_STATE: <event ID, status, body digest, result_ref>
SIDE_EFFECT: <đối chiếu DB, outbox, external sandbox>
RESULT: <PASS/FAIL>
OWNER: <người thực hiện>
```

Không ghi `PASS` nếu chưa chạy. Dùng sandbox/identity thử nghiệm, không chạy thử cộng tiền hoặc thu hồi quyền trên production ngoài phạm vi được ủy quyền.

## 21. Tình huống thực hành: cổng nhận thanh toán nhiều tenant

Một công ty SaaS triển khai webhook cho đối tác thanh toán. Thiết kế hiện tại:

1. Public API chấp nhận message HMAC có chữ ký hợp lệ.
2. Signature chỉ bao phủ JSON body, không bao phủ tenant, audience, action, method/path.
3. Endpoint chấp nhận timestamp trong **24 giờ** và không lưu nonce.
4. Gateway ghi raw webhook vào log và dead-letter queue.
5. Một client có thể gửi cùng message từ nhiều vùng, cả hai region xử lý với cache riêng.
6. Worker queue dùng `if not seen(event_id): mark_paid(); seen(event_id)` trong Redis.
7. Khi Redis lỗi, handler mặc định `allow` để tránh mất webhook.
8. DB không có unique constraint cho payment event.
9. Khi rotate HMAC key, hệ thống thêm `key_id` vào khóa idempotency.
10. Khi timeout sau khi gọi payment provider, worker tự gọi lại không có idempotency key.
11. Một endpoint `/internal/replay-event` cho support gọi không qua policy để “chạy lại sự kiện”.
12. Không có test khôi phục sau crash/rollover và không kiểm tra side effect thật.

### 21.1. Đánh giá lỗ hổng

| Vấn đề | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ ký body | Cross-context replay vào action/tenant khác | Ký metadata scope, audience, endpoint và content |
| Timestamp quá rộng không nonce | Replay trong thời gian dài | Cửa sổ có căn cứ, nonce/challenge và ledger |
| Log/DLQ chứa raw signed event | Nhiều nơi có thể lấy replay material | Redaction, retention, quyền đọc và hạn chế payload |
| Replay cache từng region | Cùng event được xử lý đồng thời | Strong uniqueness/inbox theo miền nghiệp vụ |
| Check rồi SET không atomic | Hai worker cùng thấy event mới | Atomic reservation, DB unique/transaction |
| Redis lỗi → allow | Outage tạo quyền phát lại | Fail secure/defer, durable protection |
| DB thiếu unique event ID | Không có bảo đảm idempotent khi Redis mất | Inbox có unique constraint và outcome |
| Key ID nằm trong dedup key | Rotation tạo event “mới” | Business event ID độc lập signer key |
| Retry external payment không key | Chuyển tiền hoặc refund lặp | Partner idempotency key, reconciliation |
| Support replay endpoint ngoài policy | Backdoor vận hành | JIT approval, actor, scope, audit và invariant |
| Không test crash/restart | Mất event hoặc double commit không được phát hiện | Fault injection, concurrency và persistence tests |

### 21.2. Kiến trúc cải tiến

```mermaid
flowchart LR
    P["Partner ký event có scope/nonce/time"] --> E["Ingress: rate limit, verify HMAC"]
    E --> N[("Replay ledger nguyên tử, TTL đúng")]
    E --> I[("Durable inbox, unique event_id")]
    I --> W["Worker claim + lease"]
    W --> B["Business authorization + state check"]
    B --> T[("DB transaction + outbox")]
    T --> O["External effects qua idempotent adapter"]
    O --> A["Reconciliation + audit"]
```

Đường xử lý cần có **điểm quyết định có thẩm quyền**: ingress xác minh nguồn, inbox quyết định event nào đã nhận, DB quyết định tài nguyên có thể chuyển trạng thái, external adapter duy trì idempotency phù hợp với đối tác. Không có một Redis nonce cache duy nhất thay thế được tất cả các lớp đó.

### 21.3. Kế hoạch triển khai theo giai đoạn

1. **Inventory:** lập danh sách sender, secret/key ID, event types, tenant scope, endpoint và side effect.
2. **Hợp đồng ký:** phiên bản hóa protocol, đưa audience/action/path/tenant/event ID/timestamp/nonce vào dữ liệu được xác thực.
3. **Strict verifier:** dùng raw body bytes, key registry được tin, so signature an toàn, kiểm tra time/scope và size.
4. **Replay detection:** dùng atomic ledger với TTL đủ cho cửa sổ, quyền IAM tối thiểu, xử lý outage fail secure.
5. **Durable inbox:** unique `(sender, tenant, event_id)`, body digest, status, lease và previous result.
6. **Business idempotency:** kiểm tra payment ID, invoice state, amount/currency, version, transaction và outbox.
7. **External idempotency:** dùng idempotency key phía payment provider khi hỗ trợ; không retry mù.
8. **Audit & observability:** ghi replay rate, nonce conflicts, missing ACK, status drift, key rotation; không log secret.
9. **Testing:** chạy R01–R30, tập trung race, Redis failover, multi-region và crash sau commit.
10. **Migration:** hỗ trợ giao thức cũ có thời hạn rõ nếu bắt buộc, nhưng không tạo đường bypass vô hạn.
11. **Rollback:** giữ version mới/issuer policy phù hợp và chống replay state bền vững, không bật `skip_replay_check`.

### 21.4. Bài tập cho người học

**Bài tập 1 — Threat boundary.** Vẽ sơ đồ sender, ingress, gateway, broker, worker, DB và partner. Đánh dấu nơi raw signed message có thể bị copy và mỗi nơi kiểm tra điều gì.

**Bài tập 2 — TTL ledger.** Receiver chấp nhận message sớm tối đa 20 giây và muộn tối đa 240 giây. Nonce có thể cần được ghi nhớ ít nhất bao lâu từ **thời điểm chấp nhận sớm nhất**? Giải thích tại sao 60 giây là không đủ. *Gợi ý: thời gian cần bao phủ tối thiểu là 260 giây; cộng đệm theo vận hành.*

**Bài tập 3 — Cùng event, hai chữ ký.** Đối tác retry `evt-9` với nonce mới và key sau rotation. Hệ thống phải phản hồi gì nếu payment đã ghi thành công? Viết tiêu chí test và side effect cần kiểm tra.

**Bài tập 4 — Crash tại hai thời điểm.** So sánh crash trước DB commit và sau commit nhưng trước ACK. Mô tả inbox, outbox, broker ack và idempotency đáp ứng thế nào.

**Bài tập 5 — Sequence và out-of-order.** Hai partition giao event `seq=31` trước `seq=30`. Thiết kế policy sắp thứ tự theo sender/partition hoặc cho phép reorder window mà không cấp quyền replay cũ.

**Bài tập 6 — Fail-secure.** Redis replay cache mất kết nối trong 90 giây trong khi durable inbox và DB vẫn hoạt động. Hãy nêu quyết định fail mode được phê duyệt, rủi ro còn lại và cách chứng minh business effect không lặp.

### 21.5. Câu hỏi tự kiểm tra

**1. Chữ ký HMAC đúng có nghĩa thông điệp chỉ được gửi một lần?** Không. Signature chứng minh nguồn/tính toàn vẹn theo key; replay cần freshness, state và business idempotency.

**2. Timestamp giới hạn 5 phút là đủ chống replay?** Không. Message có thể bị gửi lại nhiều lần trong 5 phút.

**3. Redis `SET NX` có bảo đảm chuyển tiền đúng một lần không?** Không tự động. Nó có thể atomically reserve một key trên primary, nhưng crash, failover, nonce mới cho cùng event và external effect vẫn cần inbox/transaction/idempotency.

**4. Nonce có thể thay event ID không?** Không nên. Nonce nhận diện một delivery; event ID nhận diện sự kiện nghiệp vụ giữa nhiều lần gửi, bao gồm gửi lại có chữ ký mới.

**5. Có nên thêm `key_id` vào uniqueness của payment event?** Thường không. Rotation không được tạo payment mới cho cùng event.

**6. mTLS bảo vệ được message trong queue không?** Nó bảo vệ các hop kết nối được cấu hình mTLS, không tự kiểm soát bản sao trong queue/DLQ hay double processing.

**7. Nếu nonce ledger bị lỗi, có thể mặc định coi chưa dùng?** Không với tác vụ nhạy cảm. Cần fail secure hoặc một cơ chế durable khác đã được thiết kế và chứng minh.

**8. Đã dùng idempotency key thì không cần authentication?** Sai. Idempotency ngăn duplicate side effect, không chứng minh caller có quyền gửi action/resource.

**9. Tại sao HTTP 200 cho webhook lặp lại có thể đúng?** Vì có thể ACK rằng **event đã hoàn tất** và trả outcome trước đó, miễn là không tạo tác động lần hai và giao thức quy định như vậy.

**10. Không có đồng hồ tin cậy thì làm sao?** Dùng challenge-response, counter/epoch, server-side state hoặc protocol phù hợp; không tự tin timestamp của thiết bị.

## 22. Architecture Decision Record (ADR)

> **ADR-SEC-COMM-007 — Chống replay cho message đã xác thực**
>
> **Bối cảnh:** Billing nhận webhook có chữ ký HMAC qua HTTP, đẩy vào queue và worker cập nhật DB/calling partner. Sender có retry; nhiều Pod/region chạy song song; một message có thể bị sao chép từ log/DLQ.
>
> **Mục tiêu:** Chỉ chấp nhận message đúng nguồn, audience, tenant, action, nội dung và thời hạn. Một authenticated delivery không được xử lý lặp, một business event không được tạo side effect trùng qua retry, crash hoặc failover.
>
> **Phương án:** (A) Chỉ kiểm tra HMAC; (B) HMAC + timestamp/nonce + atomic replay cache; (C) Bổ sung durable inbox/unique constraints, transaction/outbox, external idempotency và recovery. 
>
> **Quyết định:** Chọn C cho payment và action nhạy cảm. B chỉ có thể là lớp perimeter, không thay business idempotency. Message có version, sender, audience, tenant, action, method/path, issued_at, nonce, event_id và body digest được xác thực.
>
> **Trust boundaries:** Secret/key lấy từ registry được tin; ingress verify trước khi ghi nonce; worker dùng identity riêng; data service/DB kiểm tra quyền và state; support replay/maintenance phải có policy riêng.
>
> **Chế độ lỗi:** Signature/scope/time sai → từ chối. Replay ledger lỗi → không fail open. Inbox duplicate COMPLETED → previous outcome/ACK có kiểm soát. Crash trước commit → retry an toàn. Crash sau commit → không double effect.
>
> **Đánh đổi:** Cần thêm state store, độ bền, retention, capacity, clock monitoring, lease/recovery và test nhiều lỗi; đổi lại giảm double processing và nguy cơ một event cũ chiếm quyền nghiệp vụ.
>
> **Bằng chứng:** Ma trận R01–R30; test concurrency, multi-region, crash trước/sau commit, Redis failover, key rotation, nonce TTL, tenant/action scope, replay từ log/DLQ và external provider sandbox.
>
> **Rủi ro còn lại:** Key lộ có thể tạo message mới; parser ambiguity, time drift, replication failover, misconfigured TTL, collision event ID, admin replay path, external API không hỗ trợ idempotency. Có owner và runbook ứng phó.

## 23. Checklist trước khi phát hành

- [ ] Có sơ đồ trust boundary từ sender qua gateway, queue, worker, DB, external API và logs/DLQ.
- [ ] Đã xác định hành động nào cần **chống cùng authenticated delivery**, **business idempotency** và/hoặc chống rollback/ordering.
- [ ] HMAC/chữ ký dùng thư viện được tin; key/issuer từ cấu hình có thẩm quyền, không lấy public key/secret từ URL trong message.
- [ ] Signature bao phủ raw body/digest và metadata quan trọng: sender, audience, tenant, action, method/path, event ID, timestamp, nonce, protocol version.
- [ ] Parser/header canonicalization được quy định chính xác; giới hạn size và chặn duplicate/mơ hồ.
- [ ] Có kiểm tra issuer/key purpose, environment và permission trên action/resource.
- [ ] Timestamp window và future skew được chọn theo SLA, độ lệch giờ, backlog và rủi ro; đồng hồ có giám sát.
- [ ] Nonce được tạo và kiểm tra phù hợp protocol; namespace có sender/audience/trust domain.
- [ ] Nonce ledger ghi nhớ đủ lâu tới hết toàn bộ acceptance window; không TTL ngắn tùy tiện.
- [ ] Signature và scope được kiểm tra **trước** thao tác reserve nonce, tránh nonce poisoning.
- [ ] Replay reserve là atomic; không dùng `GET` rồi `SET` tách rời.
- [ ] Đã đánh giá Redis durability, replication/failover, TTL expiration và khả năng mất state.
- [ ] Với tác vụ nhạy cảm, durable inbox unique `(sender, tenant, event_id)` không phụ thuộc key ID.
- [ ] Same event ID với body khác bị từ chối/audit, không coi là retry hợp lệ.
- [ ] Có transaction, state machine, lease/lock và recovery cho crash trước/sau commit.
- [ ] Side effect DB/queue/storage được bảo vệ bằng conditional update/idempotency/outbox khi cần.
- [ ] External payment/email/partner API có idempotency/reconciliation đúng phạm vi; không kỳ vọng SQL transaction bao trùm mạng ngoài.
- [ ] Queue ACK, retry, DLQ/quarantine có chính sách, không có đường bypass signature/authorization.
- [ ] Multi-region có nguồn uniqueness đủ nhất quán cho business effect, không chỉ cache per Pod.
- [ ] Key rotation không reset nonce/business identity; revoked key không được tiếp tục ký message mới theo policy.
- [ ] Đã thử lỗi anti-replay store/STS/PDP/KMS và xác nhận không fail open.
- [ ] Config/command có sequence/epoch chống rollback; state tồn tại qua restart và restore theo yêu cầu.
- [ ] Với TLS 1.3 0-RTT, action không idempotent được chặn hoặc bảo vệ replay theo thiết kế.
- [ ] Logs, traces, metrics, DLQ và backups không giữ secret hoặc raw sensitive message quá nhu cầu.
- [ ] Có rate/size limits, redaction và audit của replay/rejected/duplicate outcomes.
- [ ] Ma trận R01–R30 có test âm, concurrency, retry, crash, failover, clock drift, key rotation và cross-tenant.
- [ ] Test đo **side effect thật** ở DB, outbox, storage, external sandbox; không chỉ HTTP status.
- [ ] Có ADR, owner, retention/revocation SLA, kế hoạch rollback và runbook khi ledger hoặc key bị xâm phạm.

**Ghi nhớ:** Secure communication không dừng ở TLS và chữ ký đúng. **Replay prevention là sự kết hợp của nguồn tin cậy, dữ liệu được ký đúng scope, freshness, trạng thái dùng-một-lần và idempotency nghiệp vụ bền vững**. Timestamp chỉ giới hạn thời gian; nonce chỉ có tác dụng khi được ghi nhớ; một signature hợp lệ có thể được gửi lại. Với message gây side effect, hãy dùng transaction/inbox/outbox, quyền runtime tối thiểu và kiểm thử các tình huống crash, retry, multi-region để **một sự kiện được giao nhiều lần vẫn không biến thành nhiều tác động trái phép**.
