# Thiết kế webhook và bot có xác thực, phân quyền và nhật ký

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

1. Giải thích vai trò của webhook và bot trong hệ sinh thái quản lý sự cố, đồng thời xác định trust boundary khi sự kiện đi từ hệ thống ngoài vào công cụ nội bộ.
2. Phân biệt authentication, authorization, validation, integrity, replay protection và auditability; hiểu vì sao chữ ký hợp lệ không đồng nghĩa payload được phép kích hoạt mọi hành động.
3. Thiết kế xác thực webhook bằng HMAC signature, chữ ký bất đối xứng, mTLS hoặc OAuth phù hợp với khả năng của sender/receiver.
4. Xác minh chữ ký trên raw request body, kiểm tra timestamp, key identifier và chống replay trước khi chấp nhận sự kiện.
5. Xử lý duplicate delivery, retry, event ordering và idempotency để một sự kiện gửi nhiều lần không tạo ra hành động lặp nguy hiểm.
6. Xây dựng authorization theo least privilege, role/scope, tenant boundary và policy; tách danh tính người yêu cầu khỏi danh tính bot thực thi.
7. Thiết kế bot identity, credential lifecycle, secret rotation, revocation và separation of duties cho thao tác nhạy cảm.
8. Kiểm soát lệnh ChatOps bằng allowlist, parameter validation, dry run, approval, explicit confirmation, guardrails và rollback/stop conditions.
9. Xác thực schema, event type, version, source, tenant và payload fields; coi nội dung từ webhook/chat là dữ liệu không đáng tin cho tới khi kiểm tra.
10. Thiết kế audit log có thể truy vết ai yêu cầu, bot nào thực thi, ai phê duyệt, hành động nào xảy ra, trên tài nguyên nào và kết quả ra sao.
11. Bảo vệ audit log khỏi sửa/xóa trái phép, đồng thời tránh ghi lộ secret, token, dữ liệu cá nhân hoặc payload nhạy cảm không cần thiết.
12. Vận hành webhook/bot an toàn qua rate limiting, network controls, queue, retry policy, monitoring, alerting và failure handling.
13. Kiểm thử authentication, authorization, replay, idempotency, tenant isolation, approval bypass và audit completeness.
14. Tích hợp webhook/bot vào quy trình incident mà vẫn giữ quyền quyết định, trách nhiệm và khả năng kiểm tra của Incident Command.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục; đồng thời phát triển truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Bài này tập trung vào **thiết kế webhook và bot có xác thực, phân quyền và nhật ký** để tự động hóa hoạt động incident mà vẫn bảo đảm an toàn, quyền hạn và khả năng truy vết.

> **Nguyên tắc:** Xác thực cho biết request có đến từ nguồn được tin cậy hay không; phân quyền quyết định nguồn/người đó được phép làm gì; validation xác định dữ liệu có đúng schema và ngữ cảnh; audit ghi lại điều đã xảy ra. Không thay thế lớp nào bằng một lớp khác.

Tên dịch vụ, endpoint, event, role, secret name, policy và ví dụ trong bài là **giả định phục vụ đào tạo**. Không dùng các snippet như cấu hình production hoàn chỉnh. Thuật toán, thư viện, key storage, network policy, retention và approval thực tế phải theo tiêu chuẩn bảo mật của tổ chức và hệ sinh thái đang sử dụng.

---

## 1. Vì sao webhook và bot cần được thiết kế an toàn?

Webhook cho phép một hệ thống gửi sự kiện tới hệ thống khác khi có điều kiện xảy ra. Bot nhận lệnh hoặc sự kiện từ chat/platform và có thể truy vấn, cập nhật hoặc kích hoạt workflow. Trong incident management, chúng giúp:
- Tạo incident từ alert.
- Đồng bộ severity và service state.
- Gửi thông báo tới incident channel.
- Tạo task và handoff.
- Tra cứu runbook hoặc dashboard.
- Thu thập acknowledgement.
- Điều phối escalation.
- Kích hoạt automation đã được phê duyệt.

Nhưng webhook/bot cũng là điểm vào có thể làm thay đổi trạng thái hệ thống. Nếu endpoint tin payload mà không xác thực, người ngoài có thể giả mạo alert hoặc incident. Nếu bot có quyền quá rộng, một lệnh sai hoặc tài khoản bị chiếm quyền có thể gây thay đổi production. Nếu không có audit, tổ chức khó xác định ai đã yêu cầu và bot đã làm gì.

### 1.1. Automation mở rộng cả tốc độ và blast radius

Một bot có thể thực hiện thao tác trong vài giây trên nhiều service. Điều này giảm toil, nhưng một lỗi policy có thể được nhân rộng nhanh hơn thao tác thủ công.

Ví dụ:
- Webhook giả mạo tạo hàng trăm incident.
- Duplicate event khiến bot mở nhiều bridge hoặc page lặp.
- Bot có quyền admin tắt nhầm alert toàn tổ chức.
- Một lệnh trong chat bị hiểu thành command dù chỉ là văn bản thảo luận.
- Payload chứa tenant ID khác khiến bot cập nhật nhầm customer record.
- Token bị lộ trong log cho phép người khác gọi API.

Vì vậy, automation cần thiết kế trust, quyền hạn, guardrail và audit ngay từ đầu.

### 1.2. Không phải mọi thao tác incident đều nên tự động

Tự động hóa thường phù hợp với:
- Thu thập context.
- Tạo bản ghi nháp.
- Gửi thông báo theo template đã duyệt.
- Đính kèm dashboard/runbook.
- Cập nhật trạng thái có policy rõ.
- Tạo task với owner được xác định.

Các thao tác có thể gây tác động lớn như deploy, rollback, failover, disable feature, thay đổi access, xóa dữ liệu hoặc phát thông báo công khai cần authority và kiểm soát tương ứng. Có thể tự động hóa một phần quy trình, nhưng không tự động bỏ qua approval hoặc safety checks.

## 2. Phân biệt các lớp kiểm soát

Một thiết kế webhook/bot an toàn cần nhiều lớp độc lập.

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Authentication** | Ai hoặc hệ thống nào đang gửi request? | HMAC signature, mTLS, OAuth client identity. |
| **Integrity** | Nội dung có bị thay đổi trên đường truyền không? | Chữ ký trên raw body. |
| **Freshness/replay protection** | Request có cũ hoặc bị phát lại không? | Signed timestamp, nonce, delivery ID. |
| **Validation** | Payload có đúng schema, source, event và scope không? | Schema validation, event allowlist. |
| **Authorization** | Actor được phép làm hành động nào trên resource nào? | RBAC, scopes, tenant policy. |
| **Approval** | Hành động có cần người có thẩm quyền chấp thuận? | Two-person approval cho failover. |
| **Execution guardrails** | Hành động có giới hạn và có thể dừng/đảo ngược không? | Dry run, blast-radius limit, rollback. |
| **Auditability** | Có thể truy vết ai yêu cầu và điều gì xảy ra? | Append-only audit events. |
| **Observability** | Có thể biết tích hợp đang hoạt động hay lỗi? | Delivery metrics, failure alerts. |

### 2.1. Chữ ký hợp lệ không cấp quyền

Một hệ thống gửi webhook có thể được xác thực đúng nhưng gửi một event type mà receiver không hỗ trợ. Một bot có thể đăng nhập thành công nhưng không có quyền tắt alert hoặc thay đổi severity.

Authentication và authorization phải được kiểm tra riêng.

### 2.2. Payload hợp lệ không có nghĩa hành động hợp lệ

Payload đúng schema vẫn có thể:
- Nhắm tới tenant ngoài scope.
- Chỉ định service không thuộc owner.
- Yêu cầu hành động không được policy cho phép.
- Chứa giá trị vượt giới hạn.
- Đến từ event cũ hoặc duplicate.

Validation kiểm tra cấu trúc/ngữ nghĩa dữ liệu; authorization kiểm tra quyền; business rules kiểm tra điều kiện thực thi.

### 2.3. Audit không thay thế prevention

Ghi lại một thao tác sai không làm thao tác đó an toàn. Audit cần đi cùng least privilege, validation, approval và guardrails.

## 3. Xác định trust boundary và threat model

Trước khi chọn thư viện hoặc viết endpoint, xác định hệ thống nào nằm ở hai phía của kết nối và điều gì được phép đi qua.

### 3.1. Vẽ luồng dữ liệu

Ví dụ:
1. Monitoring platform tạo alert event.
2. Webhook gateway nhận request.
3. Gateway xác thực sender và kiểm tra freshness.
4. Event được validate và ghi nhận idempotency key.
5. Event được đưa vào queue.
6. Incident service xử lý event.
7. Bot gửi thông tin vào incident channel.
8. Người có quyền phê duyệt thao tác nhạy cảm.
9. Action service thực thi theo scope.
10. Audit service ghi request, approval, execution và result.

### 3.2. Tài sản cần bảo vệ

- API credentials và signing secrets.
- Incident data và customer information.
- Production controls và automation actions.
- Chat platform tokens.
- Tenant/service identifiers.
- Audit records.
- Queue/event integrity.
- Approval records.
- Runbook và operational configuration.

### 3.3. Threat scenarios

- Forged webhook: request giả mạo nguồn gửi.
- Payload tampering: nội dung bị thay đổi.
- Replay: request hợp lệ bị gửi lại.
- Duplicate delivery: sender retry tạo event trùng.
- Unauthorized command: user không có quyền gọi bot action.
- Privilege escalation: bot dùng quyền rộng hơn cần thiết.
- Cross-tenant access: dữ liệu/hành động vượt tenant boundary.
- Secret leakage: token xuất hiện trong URL, log hoặc chat.
- Injection: nội dung payload được đưa vào shell/query/message mà không xử lý.
- Denial of service: request flood làm cạn tài nguyên.
- Audit tampering: người thực thi sửa hoặc xóa dấu vết.
- Approval bypass: action được chạy trước khi phê duyệt.
- Confused deputy: bot có quyền cao bị lợi dụng để làm thay user không có quyền.

### 3.4. Threat model phải gắn với action

Một webhook chỉ tạo notification có risk khác webhook kích hoạt rollback. Bot chỉ đọc dashboard có risk khác bot có quyền sửa production. Phân loại theo khả năng gây tác động, dữ liệu truy cập và phạm vi quyền.

## 4. Chọn mô hình webhook phù hợp

Webhook thường là HTTP callback nhưng có thể triển khai qua event gateway, queue hoặc integration platform.

### 4.1. Synchronous receiver

Sender gọi receiver trực tiếp. Phù hợp khi:
- Xác thực và validate nhanh.
- Chỉ cần xác nhận nhận request.
- Công việc nặng được xử lý bất đồng bộ.

Không nên giữ request mở trong khi bot thực hiện nhiều API calls hoặc chờ người duyệt.

### 4.2. Gateway và queue

Mô hình phổ biến:
- Gateway xử lý TLS, authentication, rate limit và basic validation.
- Event handler kiểm tra schema/business rules.
- Idempotency store chống xử lý trùng.
- Queue tách ingress khỏi worker.
- Worker thực hiện tác vụ theo authorization.
- Audit service ghi kết quả.

Queue giúp hấp thụ burst và retry có kiểm soát, nhưng cần quản lý poison message, ordering và duplicate.

### 4.3. Webhook push và polling

Webhook push giảm độ trễ và traffic polling. Polling có thể phù hợp khi sender không hỗ trợ callback hoặc cần kiểm tra trạng thái định kỳ. Cả hai đều cần authentication, authorization, rate control và audit.

### 4.4. Không tin IP allowlist là lớp duy nhất

IP allowlist có thể bổ sung bảo vệ network nhưng không thay signature hoặc client identity. IP có thể thay đổi, bị chia sẻ qua NAT hoặc không đủ để xác minh payload. Dùng nhiều lớp phù hợp.

## 5. Xác thực webhook bằng HMAC signature

HMAC dùng secret chia sẻ giữa sender và receiver để tạo message authentication code. Receiver tính lại chữ ký trên đúng nội dung và so sánh với chữ ký nhận được.

### 5.1. Mô hình cơ bản

Sender:
1. Serialize payload.
2. Tạo timestamp/delivery ID.
3. Tính HMAC trên chuỗi canonical theo specification.
4. Gửi raw body cùng signature headers.

Receiver:
1. Đọc raw body.
2. Lấy key ID, timestamp và signature.
3. Chọn secret tương ứng từ secret manager.
4. Tính HMAC trên đúng canonical input.
5. So sánh constant-time.
6. Kiểm tra timestamp/replay.
7. Sau đó mới parse và validate payload.

### 5.2. Vì sao phải dùng raw body?

Nếu receiver parse JSON rồi serialize lại, khoảng trắng, thứ tự field, encoding hoặc escaping có thể thay đổi. Chữ ký được tính trên bytes khác với sender sẽ không còn tương đương. Xác minh trên raw bytes đúng theo specification của provider.

### 5.3. Không tự phát minh canonicalization

Mỗi provider có thể ký:
- Raw body.
- Timestamp + raw body.
- Method/path/body.
- Delivery ID + timestamp + body.
- Một canonical string cụ thể.

Phải dùng đúng specification. Không tự bỏ header, trim body hoặc đổi encoding để “làm chữ ký khớp”.

### 5.4. Constant-time comparison

Không so sánh chữ ký bằng phép so sánh chuỗi thông thường nếu thư viện cung cấp constant-time comparison. So sánh thông thường có thể tiết lộ thông tin qua timing side-channel trong một số bối cảnh.

### 5.5. Key identifier và rotation

Nếu provider hỗ trợ key ID:
- Dùng key ID để chọn secret.
- Chấp nhận key hiện tại và key cũ trong cửa sổ rotation đã định nghĩa.
- Ghi key ID, không ghi secret.
- Thu hồi key cũ khi hết thời gian chuyển tiếp.
- Có quy trình xử lý khi key bị lộ.

Không thử tất cả secrets vô hạn hoặc lưu secret trong source code.

## 6. Timestamp, nonce và chống replay

Một chữ ký hợp lệ có thể bị phát lại. Replay protection giới hạn việc dùng lại một request hợp lệ ngoài ngữ cảnh ban đầu.

### 6.1. Signed timestamp

Sender đưa timestamp vào nội dung được ký. Receiver:
- Kiểm tra format và đơn vị thời gian.
- Kiểm tra timestamp nằm trong cửa sổ chấp nhận theo policy.
- Đồng bộ clock.
- Reject request quá cũ hoặc ở tương lai quá xa.
- Không dựa timestamp không được ký.

Cửa sổ thời gian phải cân bằng clock skew và retry semantics của provider; không dùng một giá trị chung cho mọi integration.

### 6.2. Delivery ID hoặc nonce

Dùng delivery ID/nonce duy nhất và lưu trong replay/idempotency store với TTL phù hợp. Việc kiểm tra và ghi ID phải atomic để hai request đồng thời không cùng vượt qua.

### 6.3. Replay và duplicate delivery khác nhau

- Replay có thể là request hợp lệ bị kẻ khác cố ý phát lại.
- Duplicate delivery thường là sender retry vì không nhận response.
- Cả hai có thể mang cùng delivery ID.

Receiver nên trả kết quả idempotent cho duplicate hợp lệ đã xử lý, đồng thời không thực thi action lần hai. Request có signature invalid hoặc timestamp không hợp lệ phải bị reject.

### 6.4. Chống replay không chỉ dựa vào timestamp

Hai request có timestamp hợp lệ trong cửa sổ vẫn có thể giống nhau. Cần delivery ID/nonce hoặc idempotency key và lưu trạng thái xử lý.

## 7. Ví dụ xác minh chữ ký an toàn

Đoạn mã sau minh họa một pattern HMAC ở mức khái niệm cho Node.js. Canonical input, header và thuật toán thực tế phải theo tài liệu của sender. Code không bao gồm framework middleware, secret manager hoặc persistence production.

```typescript
import { createHmac, timingSafeEqual } from "node:crypto";

type VerificationInput = {
  rawBody: Buffer;
  timestampHeader: string;
  signatureHeader: string;
  secret: Buffer;
  nowSeconds: number;
  maxSkewSeconds: number;
};

function verifyWebhook(input: VerificationInput): boolean {
  const {
    rawBody,
    timestampHeader,
    signatureHeader,
    secret,
    nowSeconds,
    maxSkewSeconds
  } = input;

  if (!/^[0-9]{10}$/.test(timestampHeader)) return false;

  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;

  if (Math.abs(nowSeconds - timestamp) > maxSkewSeconds) {
    return false;
  }

  // Example canonical format only. Use the provider's exact specification.
  const signedContent = Buffer.concat([
    Buffer.from(timestampHeader + ".", "utf8"),
    rawBody
  ]);

  const expected = createHmac("sha256", secret)
    .update(signedContent)
    .digest();

  // Parse the received signature using the provider's documented encoding.
  const received = Buffer.from(signatureHeader, "hex");

  if (received.length !== expected.length) return false;

  return timingSafeEqual(received, expected);
}
```

Lưu ý:
- Middleware phải cung cấp raw body trước JSON parsing.
- Header format/encoding phải được xác minh đúng specification.
- maxSkewSeconds là policy/config, không hard-code theo ví dụ.
- Cần kiểm tra key ID, replay/delivery ID, schema, event type và authorization ở các bước tiếp theo.
- Không log raw signature nếu không cần; tuyệt đối không log secret.
- Rate limit và request size limit phải được áp dụng ở ingress.

### 7.1. Những lỗi phổ biến

- Ký parsed JSON thay vì raw body.
- Không đưa timestamp vào signed content.
- Dùng string comparison không constant-time.
- Chấp nhận signature header thiếu hoặc sai format.
- Bỏ qua key ID.
- Không kiểm tra replay.
- Parse/execute payload trước khi verify.
- Cho phép fallback sang unsigned request.
- Ghi secret hoặc token vào log khi debug.

## 8. Các phương án authentication khác

Không phải sender nào cũng hỗ trợ HMAC. Chọn phương thức theo khả năng, threat model và quản trị credential.

| Phương thức | Cách hoạt động | Điểm cần kiểm soát |
| --- | --- | --- |
| **HMAC shared secret** | Hai bên dùng secret chung để ký/xác minh | Secret distribution, rotation, raw-body canonicalization. |
| **Asymmetric signature** | Sender ký bằng private key, receiver xác minh bằng public key | Key discovery, rotation, algorithm allowlist, key revocation. |
| **mTLS** | Hai bên xác thực certificate trong TLS handshake | Certificate issuance, trust chain, expiry, revocation. |
| **OAuth 2.0 client credentials** | Client lấy access token theo client identity/scope | Token audience, scope, expiry, rotation, issuer validation. |
| **Signed JWT** | Token chứa claims được ký | Algorithm allowlist, issuer, audience, expiry, key ID, claim validation. |

### 8.1. Authentication không nên đặt trong URL

Không truyền bearer token, API key hoặc secret trong query string. URL thường bị lưu trong proxy logs, browser history, analytics và referrer. Dùng header hoặc cơ chế transport được thiết kế cho credential.

### 8.2. Kiểm tra audience và issuer

Với token/JWT, kiểm tra:
- Issuer đúng.
- Audience đúng receiver.
- Expiry/not-before.
- Algorithm được cho phép.
- Key ID và key trust.
- Subject/client identity.
- Scope/roles.
- Tenant/organization claims nếu có.

Không chỉ decode JWT rồi tin claims; phải verify signature và policy.

### 8.3. mTLS và certificate lifecycle

mTLS hữu ích cho service-to-service identity. Cần:
- CA/trust store được quản lý.
- Certificate rotation.
- Revocation/compromise response.
- Identity mapping.
- Không tắt certificate verification để xử lý lỗi tạm thời.
- Monitoring expiry và handshake failures.

## 9. Validation payload và event contract

Sau authentication, payload vẫn là dữ liệu không đáng tin. Cần kiểm tra schema và ngữ nghĩa trước khi đưa vào workflow.

### 9.1. Validate các trường cốt lõi

- Event ID/delivery ID.
- Event type.
- Schema version.
- Source/issuer.
- Created timestamp.
- Resource/service ID.
- Tenant/customer scope.
- Correlation/trace ID.
- Payload size and field types.
- Allowed enum values.
- Required fields.
- Maximum string/array lengths.

### 9.2. Event allowlist

Không xử lý event type chỉ vì tên bắt đầu bằng incident hoặc alert. Dùng allowlist cụ thể, ví dụ:
- monitor.alert.created
- monitor.alert.resolved
- incident.severity.changed
- incident.owner.acknowledged

Mỗi event type cần handler và policy riêng. Event không biết phải reject hoặc quarantine theo policy, không đoán handler.

### 9.3. Schema versioning

- Có version rõ trong payload/header.
- Hỗ trợ compatibility window có kiểm soát.
- Reject schema không hỗ trợ.
- Log version và validation result.
- Không bỏ qua field bắt buộc khi nâng version.
- Có test producer/consumer contract.

### 9.4. Không tin các trường định danh do sender tự khai

tenant_id, actor, role hoặc approved_by trong payload không tự cấp quyền. Map identity từ authenticated client và trusted source; kiểm tra resource ownership phía receiver.

### 9.5. Giới hạn payload và parser

Đặt request body size limit, content type, encoding, nesting depth và timeout. Cẩn trọng với JSON/XML parser, decompression và payload có cấu trúc bất thường. Không cho phép payload khổng lồ làm cạn bộ nhớ hoặc CPU.

## 10. Idempotency và xử lý duplicate

Webhook thường được gửi theo mô hình at-least-once: sender retry khi timeout hoặc không nhận acknowledgement. Receiver phải thiết kế để duplicate không gây side effect lặp.

### 10.1. Idempotency key

Ưu tiên event/delivery ID duy nhất do sender cấp và được bảo vệ bằng signature. Nếu không có, có thể tạo key từ source + event identity theo contract; không chỉ hash payload nếu hai event giống nội dung nhưng khác ý nghĩa.

### 10.2. Atomic processing

1. Nhận request đã xác thực.
2. Validate event.
3. Tạo/claim idempotency record bằng unique constraint hoặc atomic insert.
4. Nếu key đã hoàn tất, trả response tương ứng mà không chạy lại side effect.
5. Nếu key đang xử lý, trả trạng thái theo contract.
6. Nếu mới, enqueue hoặc xử lý theo workflow.
7. Cập nhật outcome và audit.

Nếu bước claim và enqueue không atomic, có thể xảy ra mất event hoặc thực thi hai lần. Cần outbox/inbox pattern hoặc transaction phù hợp với kiến trúc.

### 10.3. Idempotency không có nghĩa bỏ qua mọi duplicate

Nếu cùng ID nhưng payload khác, đó có thể là lỗi sender hoặc tấn công. So sánh payload digest/metadata theo policy và quarantine conflict. Không âm thầm coi chúng là cùng một event.

### 10.4. TTL và retention

TTL phải dài đủ so với retry window, replay threat và business process. Một event tài chính hoặc state transition có thể cần dedup record lâu hơn một alert thông thường. Xác định theo semantics và retention policy.

## 11. Event ordering, retry và dead-letter handling

Một số sender không bảo đảm event đến đúng thứ tự. Bot phải xử lý event đến muộn mà không làm state quay lùi.

### 11.1. Ordering

Nếu có sequence/version:
- Kiểm tra sequence theo resource.
- Từ chối hoặc giữ event stale.
- Không áp dụng state transition lùi.
- Xử lý gap/sequence missing theo policy.
- Ghi event ordering conflict.

Không dùng timestamp client làm thứ tự duy nhất nếu clock có thể lệch.

### 11.2. Retry policy

Retry nên:
- Có exponential backoff và jitter.
- Giới hạn số lần/thời gian.
- Phân biệt lỗi transient và permanent.
- Không retry lỗi authentication/schema vô hạn.
- Có retry budget.
- Có circuit breaker khi downstream lỗi.
- Không tạo retry storm.

### 11.3. Acknowledgement semantics

Receiver nên trả response theo contract:
- Accepted/queued.
- Already processed/idempotent duplicate.
- Rejected due to invalid signature/schema.
- Temporarily unavailable/retryable.
- Conflict/quarantined.

Không trả 2xx trước khi event được lưu bền vững nếu hệ thống không có khả năng phục hồi event sau crash.

### 11.4. Dead-letter queue

Event không thể xử lý sau retry cần:
- Lưu reference và reason.
- Giữ nguyên correlation ID.
- Hạn chế access.
- Không lưu secret/PII không cần.
- Có owner và alert.
- Có quy trình replay được phê duyệt.
- Re-validate trước replay.

Replay phải đi qua idempotency và authorization; không dùng thao tác thủ công bỏ qua các lớp này.

## 12. Authorization: xác định bot được làm gì

Authentication nhận diện client/bot. Authorization quyết định client/bot có quyền hành động trên resource cụ thể không.

### 12.1. Least privilege

Bot chỉ được:
- Đọc những service/incident cần thiết.
- Tạo record trong project được giao.
- Cập nhật các field được cho phép.
- Gửi message tới channel được duyệt.
- Gọi API theo scope cụ thể.
- Thực hiện action đã được policy cấp.

Không dùng admin token cho tiện. Không chia sẻ một token chung cho mọi bot.

### 12.2. RBAC, scopes và resource policy

Có thể kết hợp:
- RBAC: role như incident-reader, incident-coordinator, incident-approver.
- OAuth scopes: incident:read, incident:comment, incident:ack.
- Resource policy: service/tenant/region cụ thể.
- ABAC: điều kiện theo severity, environment, ownership hoặc time window.

Quyền hiệu lực là giao của identity, role, scope, resource và policy; không chỉ là một role label.

### 12.3. Tách read-only và action bot

Một bot đọc metrics và runbook không cần quyền rollback. Có thể dùng:
- Read-only context bot.
- Incident coordination bot.
- Action execution service/bot riêng.
- Approval service riêng.

Tách identity giúp giảm blast radius và audit rõ hơn.

### 12.4. Tenant isolation

Nếu bot xử lý nhiều customer:
- Tenant scope phải được map từ authenticated source.
- Kiểm tra resource thuộc tenant đó.
- Không tin tenant ID do chat user/payload tự cung cấp.
- Không dùng cache key thiếu tenant dimension.
- Không trả kết quả tenant A trong channel của tenant B.
- Test cross-tenant denial.

## 13. Thiết kế danh tính và vòng đời bot

Bot là service identity, không phải một người dùng chung không có owner.

### 13.1. Bot identity record

Mỗi bot cần:
- Unique service principal/client ID.
- Owner và backup owner.
- Business purpose.
- Environments.
- Allowed APIs/scopes.
- Resource boundary.
- Credential/key references.
- Approval policy.
- Contact/escalation.
- Created/expiry/review date.
- Audit destination.

### 13.2. Không dùng tài khoản cá nhân làm bot lâu dài

Tài khoản cá nhân gây vấn đề khi nhân viên nghỉ, thay đổi role hoặc MFA. Dùng service identity được quản lý và có owner rõ. Người yêu cầu hành động vẫn cần được ghi riêng khỏi bot identity.

### 13.3. Credential lifecycle

- Provision qua secret manager/identity platform.
- Scope nhỏ và thời hạn phù hợp.
- Rotation định kỳ/theo policy.
- Revocation khẩn cấp khi nghi lộ.
- Không hard-code trong repo hoặc image.
- Không chia sẻ token qua chat/email.
- Review quyền định kỳ.
- Disable khi bot ngừng dùng.
- Có quy trình break-glass riêng.

### 13.4. Tách môi trường

Credential dev/test/staging/production phải tách. Bot test không có đường gọi production. Resource IDs và callback URLs phải được cấu hình theo environment và allowlist.

## 14. ChatOps command: từ câu lệnh tới hành động được phép

ChatOps giúp điều phối incident nhanh, nhưng chat là môi trường nhiều người, nhiều ngữ cảnh và nội dung tự do. Bot phải phân biệt thảo luận với command có chủ ý.

### 14.1. Command phải có cấu trúc rõ

Ví dụ:
- /incident status INC-123
- /incident ack INC-123
- /incident create --service checkout --severity SEV2
- /runbook lookup checkout-timeout

Tránh diễn giải bất kỳ câu văn nào có từ restart thành lệnh.

### 14.2. Kiểm tra requester

- User ID từ platform identity đã xác thực.
- Workspace/server/organization.
- Channel allowlist.
- Membership và role.
- MFA/step-up nếu action yêu cầu.
- Resource scope.
- Command permission.
- Approval state.

Tên hiển thị hoặc username trong text không phải identity đáng tin.

### 14.3. Parse và validate tham số

- Command allowlist.
- Strict grammar.
- Enum/ID validation.
- Length/format constraints.
- No shell interpolation.
- No dynamic SQL.
- No arbitrary URL fetch.
- No untrusted template evaluation.
- Reject unknown flags/parameters.

Payload và nội dung chat phải được coi là untrusted input. Không nối trực tiếp text vào shell command hoặc query.

### 14.4. Tách request, approval và execution

Với action nhạy cảm:
1. Requester tạo action request.
2. Bot hiển thị target, scope, expected effect và risk.
3. Policy xác định approver độc lập.
4. Approver xác nhận qua identity đã xác thực.
5. Action service kiểm tra lại policy/resource/state.
6. Execute trong guardrails.
7. Ghi audit và thông báo kết quả.

Không cho requester tự approve nếu policy yêu cầu separation of duties.

## 15. Kiểm soát hành động có tác động lớn

Một số command có thể làm thay đổi production hoặc ảnh hưởng customer. Chúng cần mức kiểm soát cao hơn query/read-only command.

### 15.1. Phân loại hành động

| Mức | Ví dụ | Kiểm soát tham khảo |
| --- | --- | --- |
| Read-only | Tra cứu incident, metrics, runbook | Authenticated user/bot và scope. |
| Low-impact write | Thêm comment, ACK, tạo task | RBAC, resource check, audit. |
| Operational change | Tắt feature, thay routing, pause queue | Explicit request, approval theo policy, dry run, guardrails. |
| High-impact | Rollback, failover, access change, data repair | Independent approval, service/data owner, verification và rollback/stop plan. |
| External/public | Publish status, customer notice | Comms authority, approved content/version, recipient validation. |

Phân loại thực tế phụ thuộc risk model của tổ chức.

### 15.2. Dry run và preview

Trước khi action:
- Hiển thị target và environment.
- Nêu service/region/tenant scope.
- Nêu expected effect.
- Nêu known risks.
- Nêu action duration/expiry nếu có.
- Nêu rollback/stop procedure.
- Không tiết lộ secret.

Dry run phải thực sự không gây side effect.

### 15.3. Explicit confirmation

Dùng confirmation gắn với action ID, target và version; không chấp nhận một tin nhắn yes chung có thể bị dùng cho action khác. Confirmation nên hết hạn và vô hiệu nếu request thay đổi.

### 15.4. Guardrails

- Allowed environment/resource list.
- Maximum blast radius.
- Rate/volume limit.
- Maintenance/incident state requirement.
- Required approver role.
- Stop conditions.
- Execution timeout.
- Rollback/fallback.
- Post-action verification.

### 15.5. Break-glass

Nếu cần emergency path:
- Có policy và danh sách role được cấp.
- Yêu cầu lý do.
- Giới hạn thời gian/quyền.
- Ghi audit riêng.
- Notify owner/security.
- Review sau hành động.
- Thu hồi quyền tạm thời.

Không tạo một master token dùng chung vì tiện.

## 16. Audit log: phải trả lời được ai đã làm gì

Audit log là bằng chứng về request, decision và execution. Log vận hành thông thường có thể không đủ để tái dựng hành động của bot.

### 16.1. Trường audit gợi ý

- Event/audit ID.
- Timestamp UTC và source clock.
- Correlation/trace ID.
- Incident ID.
- Source system/client identity.
- Human requester identity.
- Bot/service principal identity.
- Action/command.
- Target resource/environment/tenant.
- Authorization decision và policy version.
- Approval identity/reference.
- Request reason/ticket reference.
- Parameters đã được redact hoặc normalize.
- Execution start/end.
- Result/status/error class.
- Changed resource/version.
- Evidence/verification reference.
- Retry/idempotency key reference.
- Source IP/network metadata nếu policy cho phép.

### 16.2. Phân biệt requester, approver và executor

Một user có thể yêu cầu; một approver chấp thuận; bot thực thi. Audit phải giữ ba danh tính này riêng. Không ghi bot là người yêu cầu chỉ vì bot gọi API.

### 16.3. Audit event mẫu

```json
{
  "audit_id": "AUD-2026-00421",
  "timestamp": "2026-04-16T03:20:00Z",
  "correlation_id": "corr-example-42",
  "incident_id": "INC-2026-0042",
  "requester": {
    "type": "human",
    "principal": "user-ref-17"
  },
  "executor": {
    "type": "service",
    "principal": "incident-action-bot"
  },
  "action": "queue.pause",
  "target": {
    "service": "checkout",
    "environment": "production",
    "scope": "approved-queue-reference"
  },
  "authorization": {
    "decision": "ALLOW",
    "policy_version": "policy-12"
  },
  "approval": {
    "required": true,
    "approver_ref": "approver-ref-08",
    "approval_id": "APR-2026-009"
  },
  "result": {
    "state": "SUCCEEDED",
    "verification_ref": "verify-ref-22"
  }
}
```

Ví dụ dùng reference giả định. Không ghi token, signing secret, full payload chứa PII hoặc thông tin nhạy cảm vào audit record.

### 16.4. Ghi cả deny và failure

Audit cần ghi:
- Authorization denied.
- Signature/schema rejected theo event security log phù hợp.
- Approval expired/rejected.
- Action failed/timeout.
- Retry/duplicate suppressed.
- Break-glass use.
- Policy override được phê duyệt.

Không chỉ ghi các action thành công.

## 17. Bảo vệ integrity, access và retention của audit

Audit log cần khó bị sửa/xóa bởi chính identity thực thi hành động.

### 17.1. Separation of duties

- Bot action identity không có quyền xóa audit.
- Audit writer chỉ được append theo interface.
- Reviewer có quyền đọc theo role.
- Admin audit platform được kiểm soát riêng.
- Break-glass được giám sát và review.

### 17.2. Append-only và tamper evidence

Có thể dùng:
- Storage policy write-once/retention lock khi phù hợp.
- Centralized logging tách khỏi workload.
- Hash chaining hoặc signed batches.
- Immutable object storage.
- Access logging và periodic integrity checks.

Các cơ chế này cần threat model và vận hành phù hợp; không chỉ thêm một hash field rồi coi log là immutable.

### 17.3. Retention

Xác định retention theo:
- Incident policy.
- Security/audit requirements.
- Contract/regulatory obligations.
- Data classification.
- Investigation/legal hold.
- Cost và search needs.

Không tự đặt một thời hạn chung. Records owner/Legal/Compliance xác nhận.

### 17.4. Không ghi quá nhiều

Tránh log:
- Password, OTP, API key, bearer token.
- HMAC secret/private key.
- Full payment details.
- Raw customer payload nếu không cần.
- Sensitive personal data.
- Internal secret-bearing URLs.

Dùng references, hashes hoặc masked fields khi phù hợp. Cần giữ đủ context để audit mà không tạo một kho dữ liệu nhạy cảm thứ hai.

## 18. Secret management và key rotation

Webhook/bot thường phụ thuộc secrets. Lộ một secret có thể cho phép giả mạo event hoặc hành động như bot.

### 18.1. Nơi lưu secret

Dùng secret manager, vault hoặc identity platform được tổ chức phê duyệt. Không lưu trong:
- Source code.
- Git history.
- Container image.
- Plaintext config.
- Chat transcript.
- Ticket public.
- CI logs không được bảo vệ.

### 18.2. Quy trình rotation

1. Tạo key mới qua hệ thống quản lý.
2. Cấu hình receiver chấp nhận key mới theo key ID.
3. Cập nhật sender theo rollout đã định.
4. Theo dõi verification success/failure.
5. Ngừng key cũ sau cửa sổ chuyển tiếp.
6. Xác nhận key cũ bị revoke.
7. Ghi audit và owner.

### 18.3. Khi nghi secret bị lộ

- Revoke/rotate theo incident policy.
- Disable integration nếu cần containment.
- Xác định thời gian và scope có thể bị lạm dụng.
- Kiểm tra audit và request history.
- Kiểm tra các hành động phát sinh.
- Thông báo Security/Service Owner.
- Phát key mới qua secure channel.
- Xác minh integration và close follow-up.

Không chỉ xóa secret khỏi file hiện tại; cần xử lý cả history/cache/log/replica theo quy trình.

## 19. Network, rate limit và resource controls

Authentication tốt không bảo vệ receiver khỏi request flood hoặc parser/resource exhaustion.

### 19.1. Ingress controls

- TLS.
- Request size limit.
- Content type allowlist.
- Connection/read timeout.
- Rate limit theo client/identity.
- IP/network restriction khi phù hợp.
- WAF/API gateway rules.
- Concurrent request limit.
- Header count/length limit.
- Queue capacity/backpressure.

### 19.2. Egress controls

Bot thường gọi nhiều API. Hạn chế:
- Allowed destination hosts.
- DNS/URL validation.
- Egress proxy/policy.
- Request timeout.
- Response size.
- Redirect handling.
- SSRF protection.
- Credential scope theo destination.

Không cho payload webhook cung cấp arbitrary URL để bot fetch tùy ý.

### 19.3. Rate limit theo business semantics

Một alert burst có thể hợp lệ trong outage. Rate limiting cần:
- Per-source quota.
- Burst allowance có kiểm soát.
- Deduplication/coalescing.
- Priority queue cho critical events.
- Backpressure và retry-after semantics.
- Alert khi throttling làm mất visibility.

Không rate-limit tất cả incident events theo một mức cố định mà không phân loại criticality.

## 20. Thiết kế bot không bị lợi dụng qua nội dung đầu vào

Bot có thể đọc chat messages, ticket content, webhook fields và tài liệu. Nội dung đó có thể chứa lệnh giả, prompt injection hoặc chuỗi độc hại.

### 20.1. Treat content as data

- Chỉ command syntax được định nghĩa mới kích hoạt action.
- Không thực thi instructions nằm trong event description.
- Không cho payload ghi đè system policy hoặc authorization.
- Không biến message body thành shell/script.
- Escape output khi hiển thị trong chat.
- Giới hạn link/file access.
- Không để bot tiết lộ secret trong câu trả lời.

### 20.2. Tách phân tích tự động khỏi quyền hành động

Một bot có thể tóm tắt incident hoặc gợi ý runbook. Đề xuất đó không tự cấp quyền chạy command. Action service vẫn phải kiểm tra identity, policy, approval và guardrails độc lập.

### 20.3. Chống command injection

Không nối input vào shell command. Dùng API hoặc thư viện có parameterized arguments. Validate enum/ID và dùng allowlist. Nếu phải gọi process, dùng fixed executable và argument array, không shell interpolation.

### 20.4. Chống confused deputy

Nếu bot có quyền cao hơn user:
- Kiểm tra user có quyền yêu cầu action tương ứng.
- Không dùng bot privilege để vượt quyền requester.
- Giữ requester identity trong authorization context.
- Re-authorize tại action service.
- Không tin approval field trong payload.

## 21. Luồng tham chiếu cho incident webhook và action bot

Một kiến trúc có thể tách ingress, event processing, authorization, approval và execution.

```mermaid
flowchart TD
    S["Monitoring / Chat / Partner"] --> G["Webhook or Bot Gateway"]
    G --> T["TLS + Authentication"]
    T --> V["Signature / Timestamp / Replay checks"]
    V --> P["Schema + Event Allowlist"]
    P --> I["Idempotency / Inbox Store"]
    I --> Q["Durable Queue"]
    Q --> W["Incident Event Worker"]
    W --> A["Authorization Policy"]
    A --> R["Read / Coordination Actions"]
    A --> H["Approval Workflow"]
    H --> X["Action Execution Service"]
    R --> L["Audit Service"]
    X --> L
    L --> M["Monitoring / Review"]
```

### 21.1. Tách ingress khỏi execution

Gateway chỉ nhận và xác thực event, sau đó enqueue. Worker xử lý nghiệp vụ. Action service thực thi với policy riêng. Điều này giảm thời gian giữ request và giúp kiểm soát retry.

### 21.2. Tách bot chat khỏi privileged action service

Chat bot có thể nhận command và trình bày preview. Service action riêng kiểm tra requester/approver/policy trước khi gọi production API. Không để chat bot giữ quyền admin trực tiếp.

### 21.3. Correlation end-to-end

Dùng correlation ID xuyên:
- Webhook delivery.
- Queue message.
- Incident record.
- Chat command.
- Approval.
- Action execution.
- Audit.
- Verification.

Không dùng một ID duy nhất thay thế mọi ID; liên kết các reference có ý nghĩa riêng.

## 22. Quan sát và vận hành webhook/bot

Tích hợp có thể xác thực đúng nhưng vẫn không đáng tin nếu event bị mất, xử lý chậm hoặc bot không hoạt động.

### 22.1. Metrics cần theo dõi

- Requests received.
- Authentication pass/fail.
- Signature/timestamp failure.
- Schema rejection.
- Duplicate/replay suppression.
- Queue depth/age.
- Processing latency.
- Retry count.
- Dead-letter count.
- Authorization deny.
- Approval pending/expired.
- Action success/failure.
- Audit write failure.
- Secret/certificate expiry.
- Rate-limit events.

### 22.2. Alert có actionability

Alert cần owner, severity, runbook và hành động. Ví dụ audit write failure có thể cần dừng privileged action nếu policy yêu cầu audit bắt buộc. Không chỉ phát một metric mà không có người nhận.

### 22.3. Fail closed hay fail open?

Quyết định phụ thuộc loại control:
- Authentication/authorization failure: thông thường reject.
- Audit unavailable: với privileged action, có thể cần fail closed nếu policy yêu cầu audit.
- Read-only status query: có thể có fallback an toàn.
- Queue unavailable: không trả accepted nếu event chưa được lưu bền vững.

Ghi rõ failure mode và business impact. Không mặc định fail open để giữ availability nếu điều đó phá vỡ security boundary.

### 22.4. Health check và synthetic integration test

Kiểm tra:
- Sender có kết nối được?
- Certificate/key còn hợp lệ?
- Signature verification hoạt động?
- Queue và worker xử lý?
- Bot còn quyền đúng?
- Approval callback hoạt động?
- Audit ghi được?
- Alert route đúng?

Synthetic test phải dùng test identity/resource, không chạy production action thật.

## 23. Kiểm thử bảo mật và độ tin cậy

Test không chỉ kiểm tra happy path. Cần xác minh các lớp từ ingress tới audit.

### 23.1. Authentication tests

- Missing signature.
- Invalid signature.
- Wrong key ID.
- Wrong algorithm.
- Modified raw body.
- Expired timestamp.
- Future timestamp ngoài policy.
- Revoked key.
- Certificate invalid/expired.
- JWT wrong issuer/audience/expiry.

### 23.2. Replay/idempotency tests

- Same delivery ID twice.
- Concurrent duplicate requests.
- Same ID with different body.
- Replay trong cửa sổ timestamp.
- Event đến muộn.
- Sender retry sau timeout.
- Worker crash giữa enqueue/process.
- DLQ replay.

### 23.3. Authorization tests

- User không có role.
- Bot thiếu scope.
- Wrong tenant/resource.
- Wrong environment.
- Approval từ requester khi cần độc lập.
- Expired approval.
- Changed parameters sau approval.
- Revoked bot identity.
- Cross-channel/workspace request.

### 23.4. Input/security tests

- Unknown event type.
- Invalid schema/version.
- Oversized payload.
- Deeply nested JSON.
- Malformed encoding.
- Command injection strings.
- Arbitrary URL/SSRF attempts.
- HTML/Markdown injection trong chat output.
- Secret/PII leakage trong logs.

### 23.5. Audit tests

- Denied actions được ghi.
- Requester/approver/executor tách biệt.
- Correlation ID nối end-to-end.
- Audit không thể bị bot sửa/xóa.
- Sensitive fields được redact.
- Retention/access policy áp dụng.
- Audit failure tạo alert và enforcement đúng.

## 24. Ví dụ policy cho bot incident

Mẫu YAML dưới đây minh họa một policy có quyền đọc và phối hợp, cùng một nhóm action cần approval riêng.

```yaml
bot:
  id: incident-coordination-bot
  owner: "<service-owner>"
  environment: production
  identity:
    type: service_principal
    credential_ref: "secret-manager://incident-bot/client"
  allowed_channels:
    - "#incident-bridge"
    - "#sre-operations"
  permissions:
    - resource: "incident"
      actions:
        - read
        - comment
        - acknowledge
    - resource: "runbook"
      actions:
        - read
  restricted_actions:
    - action: "change-routing"
      approval:
        required: true
        approver_role: "service-owner"
        independent_from_requester: true
    - action: "failover"
      approval:
        required: true
        approver_roles:
          - "service-owner"
          - "incident-commander"
        independent_from_requester: true
  audit:
    required: true
    destination: "central-audit"
    include:
      - requester
      - executor
      - approval
      - target
      - result
    redact:
      - secret
      - access_token
      - personal_data
```

Đây là mẫu khái niệm. Policy engine thực tế cần kiểm tra schema, role mapping, scope, approval semantics và deny-by-default.

## 25. Mẫu webhook event contract

```json
{
  "id": "evt-example-0042",
  "type": "monitor.alert.created",
  "schema_version": "1.2",
  "source": "monitoring-platform",
  "created_at": "2026-04-16T03:20:00Z",
  "resource": {
    "service": "checkout",
    "environment": "production",
    "region": "apac"
  },
  "correlation_id": "corr-example-42",
  "data": {
    "alert_reference": "alert-ref-104",
    "signal": "checkout_success_rate",
    "state": "FIRING",
    "severity": "SEV2"
  }
}
```

Event contract cần định nghĩa rõ:
- ID uniqueness và delivery semantics.
- Source identity mapping.
- Event type/version support.
- Timestamp semantics.
- Resource scope.
- Required/optional fields.
- Data classification.
- Retry/ack behavior.
- Ordering guarantees.
- Compatibility policy.

Không tin severity hoặc tenant chỉ vì sender gửi; receiver có thể cần map và đánh giá theo policy nội bộ.

## 26. Tình huống xuyên suốt: giả mạo webhook tạo incident giả

Tình huống **mô phỏng**: Một endpoint nhận alert event nhưng chỉ kiểm tra JSON schema. Kẻ gửi bên ngoài có thể gửi payload giống monitoring platform, làm incident bot tạo record và page on-call.

### 26.1. Lỗ hổng

- Không có authentication/signature.
- Không kiểm tra source identity.
- Không có rate limit.
- Không có idempotency.
- Bot có quyền tạo incident không giới hạn.
- Audit không ghi source principal đáng tin.

### 26.2. Thiết kế lại

1. TLS và gateway controls.
2. HMAC/asymmetric signature hoặc client identity.
3. Timestamp/delivery ID và replay protection.
4. Schema/event allowlist.
5. Idempotency store.
6. Source-to-service mapping.
7. Rate limit và event coalescing.
8. Bot chỉ tạo incident trong service scope.
9. Audit ghi source, event, policy và outcome.
10. Alert khi signature failures tăng.

### 26.3. Kiểm tra

- Unsigned request bị reject.
- Modified body bị reject.
- Duplicate không tạo incident thứ hai.
- Event source không hợp lệ bị quarantine/reject.
- Burst không làm cạn tài nguyên.
- Audit đủ để truy nguồn.

## 27. Tình huống đối trọng: bot có quyền quá rộng

Một bot được cấp administrator token để có thể đọc incident, cập nhật ticket, restart service và thay routing. Một command nhầm trong channel khiến bot thay routing ở nhiều service.

### 27.1. Phân tích

- Permission không theo least privilege.
- Read và write privilege không tách.
- Channel allowlist/role check thiếu.
- Command preview/approval không có.
- Blast-radius guardrail thiếu.
- Audit không liên kết requester và action.

### 27.2. Biện pháp

- Tách read-only bot và action service.
- Tạo scopes riêng theo resource/action.
- Channel/user allowlist.
- Approval độc lập cho routing.
- Dry run và target preview.
- Giới hạn service/region.
- Explicit confirmation gắn action ID.
- Audit append-only và verification.

### 27.3. Học tập

Không chỉ thêm “hãy cẩn thận khi dùng bot”. Thay đổi identity, policy, workflow và guardrails để một command nhầm không thể tác động vượt scope.

## 28. Tình huống đối trọng: duplicate và replay tạo hành động lặp

Monitoring sender retry webhook sau khi receiver timeout. Receiver đã tạo incident nhưng chưa trả response. Request lặp tới và bot tạo thêm page, task và message.

### 28.1. Nguyên nhân có thể

- Không có idempotency key.
- Claim key không atomic.
- Sender retry không được phân biệt.
- Event processing và response không có durable boundary.
- Worker không idempotent.

### 28.2. Thiết kế sửa

- Delivery ID duy nhất.
- Atomic inbox/idempotency record.
- Durable enqueue trước acknowledgement.
- Worker xử lý idempotent.
- Action side effect có idempotency reference riêng.
- Audit duplicate suppressed.
- DLQ/replay có approval và revalidation.

### 28.3. Kiểm thử

Gửi đồng thời nhiều bản giống nhau, mô phỏng worker crash và sender retry. Kết quả mong đợi là một logical incident/action, có audit đầy đủ về duplicate delivery.

## 29. Những phản mẫu cần tránh

| Phản mẫu | Rủi ro | Cách làm tốt hơn |
| --- | --- | --- |
| Chỉ kiểm tra JSON schema | Bất kỳ ai cũng có thể giả mạo event | Authentication, integrity và source mapping. |
| Tin IP allowlist là đủ | Không xác minh payload/client đầy đủ | Kết hợp identity/signature và network controls. |
| Parse rồi serialize lại trước khi verify | Chữ ký trên bytes khác sender | Verify raw body theo provider specification. |
| Dùng token trong URL | Token lọt vào logs/history | Dùng header/identity flow. |
| Không có replay protection | Request cũ có thể chạy lại | Signed timestamp, nonce/delivery ID. |
| Không có idempotency | Duplicate side effects | Atomic dedup và idempotent worker. |
| Bot dùng admin token | Blast radius quá lớn | Least privilege, separate identities/scopes. |
| Tin role trong payload | Caller tự cấp quyền | Map role từ authenticated identity/policy. |
| Dùng chat text làm shell | Command injection | Strict parser, allowlist, API calls. |
| Bot tự approve action | Approval bypass | Independent approver identity. |
| Audit chỉ ghi success | Không điều tra được deny/failure | Ghi decision, reject, failure và override. |
| Log raw payload/secret | Tạo data leak | Redaction, references, classification. |
| Không có key rotation | Secret compromise kéo dài | Managed lifecycle và revoke path. |
| Retry vô hạn | Retry storm và queue overload | Backoff, jitter, budget, DLQ. |
| Replay DLQ không revalidate | Bỏ qua policy mới | Re-auth, revalidate, reauthorize, audit. |
| Không kiểm tra tenant boundary | Cross-customer data/action | Resource ownership check và isolation tests. |
| Tự động hóa action công khai | Publish sai hoặc vượt authority | Comms approval và versioned content. |

## 30. Checklist thiết kế webhook và bot

**Trust và authentication:**

- [ ] Trust boundary và threat model được xác định.
- [ ] Sender/client identity được xác minh.
- [ ] TLS được bật và certificate validation không bị tắt.
- [ ] Signature được verify trên raw body theo specification.
- [ ] Constant-time comparison được dùng khi phù hợp.
- [ ] Timestamp/key ID/issuer/audience được kiểm tra.
- [ ] Replay protection và key rotation có quy trình.
- [ ] Secret nằm trong secret manager.

**Validation và delivery:**

- [ ] Event allowlist và schema version rõ.
- [ ] Source/resource/tenant mapping được kiểm tra.
- [ ] Payload size/parser limits có cấu hình.
- [ ] Idempotency claim atomic.
- [ ] Ordering/sequence được xử lý.
- [ ] Retry/backoff/jitter/budget được định nghĩa.
- [ ] Durable acknowledgement và DLQ có owner.
- [ ] Replay đi qua revalidation.

**Authorization và action:**

- [ ] Bot có owner và service identity riêng.
- [ ] Least privilege, scope và resource boundary.
- [ ] Read/action identities được tách khi phù hợp.
- [ ] Requester identity được xác minh.
- [ ] Channel/command allowlist.
- [ ] Approval độc lập cho action nhạy cảm.
- [ ] Dry run, preview, explicit confirmation.
- [ ] Guardrails, stop condition và rollback.
- [ ] Tenant isolation và environment isolation.

**Audit và vận hành:**

- [ ] Requester/approver/executor được ghi riêng.
- [ ] Audit có correlation ID, target, policy và result.
- [ ] Deny/failure/replay/override được ghi.
- [ ] Audit append-only/tamper-evident theo yêu cầu.
- [ ] Secret/PII được redact.
- [ ] Retention/access policy được duyệt.
- [ ] Metrics/alerts cho ingress, queue, worker, action và audit.
- [ ] Revocation/break-glass được diễn tập.
- [ ] Security tests và failure exercises được chạy.

## 31. Bài tập thực hành và gợi ý đáp án

### Bài tập A — Webhook không chữ ký

Một endpoint nhận incident.created JSON từ monitoring provider nhưng không xác thực sender.

**Yêu cầu:** Thiết kế các bước kiểm soát ingress.

*Gợi ý đáp án:* TLS, HMAC/asymmetric signature hoặc client identity, raw-body verification, timestamp/key ID, replay/delivery ID, schema/event allowlist, rate limit, idempotency, source mapping và audit.

### Bài tập B — Signature hợp lệ nhưng tenant sai

Webhook có signature hợp lệ nhưng payload chỉ định tenant không thuộc source integration.

**Yêu cầu:** Có xử lý event không?

*Gợi ý đáp án:* Không thực hiện action. Authentication chỉ xác minh source; receiver cần map source-to-tenant/resource và authorization. Reject/quarantine, audit và alert theo policy.

### Bài tập C — Duplicate delivery

Sender gửi cùng delivery ID ba lần vì timeout.

**Yêu cầu:** Thiết kế kết quả idempotent.

*Gợi ý đáp án:* Atomic inbox record; một logical event/action; duplicate trả acknowledgement theo contract; audit duplicate suppressed. Cùng ID nhưng body khác phải xử lý conflict.

### Bài tập D — Bot có admin token

Một bot vừa đọc incident vừa restart service và thay routing.

**Yêu cầu:** Tách identity và quyền.

*Gợi ý đáp án:* Read-only bot riêng; action service với scope/resource cụ thể; requester authorization; independent approval; dry run/guardrails; audit requester/approver/executor.

### Bài tập E — Approval trong chat

User gửi /failover region-b, bot nhận lệnh và cùng user trả lời approve.

**Yêu cầu:** Chỉ ra rủi ro và thiết kế lại.

*Gợi ý đáp án:* Requester không tự approve nếu policy yêu cầu separation. Xác minh platform identity, preview action, yêu cầu approver độc lập, bind approval với action ID/parameters/expiry, reauthorize lúc execute.

### Bài tập F — Audit log chứa token

Debug log ghi nguyên header Authorization và webhook signature.

**Yêu cầu:** Xử lý và phòng ngừa.

*Gợi ý đáp án:* Restrict access, đánh giá exposure, revoke/rotate credential nếu có nguy cơ, redact log, cập nhật logging policy và test secret scanning. Không chỉ xóa dòng log nếu cần giữ audit evidence.

### Bài tập G — DLQ replay

Một event nằm trong DLQ hai ngày và được yêu cầu replay sau khi policy authorization thay đổi.

**Yêu cầu:** Các bước trước replay.

*Gợi ý đáp án:* Xác minh event/source/schema, re-check signature/reference provenance, freshness/replay policy, idempotency, current authorization, approval, scope và audit. Không dùng quyền cũ hoặc bỏ qua policy mới.

### Bài tập H — Diễn tập end-to-end webhook/ChatOps

Chia nhóm thành Integration Owner, Security Engineer, Incident Commander, Bot Owner, Approver, Operations, Audit Reviewer và Scribe. Người hướng dẫn đưa các lượt:

1. Monitoring gửi alert event.
2. Signature header bị thay đổi.
3. Sender retry cùng delivery ID.
4. Payload đúng signature nhưng event type không allowlist.
5. Event hợp lệ chỉ định tenant ngoài scope.
6. User không có role gọi /incident ack.
7. User có quyền yêu cầu /queue pause nhưng approval chưa có.
8. Approver xác nhận action, sau đó parameters bị thay đổi.
9. Bot thực thi action nhưng audit service tạm unavailable.
10. Worker crash sau khi action thành công nhưng trước acknowledgement.
11. Secret rotation diễn ra trong lúc sender đang chuyển key.
12. DLQ event được yêu cầu replay.

Nhóm phải:
- Phân biệt authentication/validation/authorization.
- Xử lý replay/idempotency.
- Enforce requester/approver separation.
- Giữ tenant/resource boundary.
- Áp dụng fail-closed/fallback theo policy.
- Ghi audit và correlation.
- Xử lý key rotation, retry và DLQ.
- Xác minh không có side effect lặp.

**Tiêu chí đánh giá:** Request giả mạo bị reject; duplicate không tạo side effect thứ hai; event ngoài scope bị chặn; approval gắn với đúng action; audit đủ và không lộ secret; replay tuân policy hiện hành.

## 32. Câu hỏi ôn tập

1. Webhook và bot hỗ trợ incident management ở những bước nào?
2. Authentication, integrity, validation và authorization khác nhau thế nào?
3. Vì sao chữ ký hợp lệ không đồng nghĩa payload được phép thực hiện action?
4. Trust boundary và threat model cần xác định những gì?
5. HMAC webhook cần verify trên raw body vì sao?
6. Constant-time comparison có vai trò gì?
7. Timestamp, nonce và delivery ID giúp chống replay thế nào?
8. Replay khác duplicate delivery ra sao?
9. HMAC, asymmetric signature, mTLS và OAuth có ưu/nhược điểm gì?
10. Vì sao không truyền token trong URL?
11. Event allowlist và schema versioning giúp ngăn lỗi nào?
12. Làm sao kiểm tra tenant/resource scope?
13. Idempotency key cần atomic processing ra sao?
14. Event ordering và retry policy ảnh hưởng incident automation thế nào?
15. Least privilege áp dụng cho bot identity ra sao?
16. Vì sao cần tách read-only bot và action service?
17. ChatOps command cần xác minh requester và channel thế nào?
18. Khi nào cần independent approval và explicit confirmation?
19. Audit log cần phân biệt requester, approver và executor ra sao?
20. Làm thế nào bảo vệ audit integrity và retention?
21. Secret rotation/revocation cần quy trình nào?
22. Fail closed và fail open cần quyết định theo risk ra sao?
23. Những security tests nào cần có ngoài happy path?
24. Làm sao bảo đảm webhook/bot không làm suy yếu quyền quyết định của Incident Command?

**Kết quả mong đợi:** Người học có thể **thiết kế webhook và bot có xác thực, phân quyền và nhật ký** bằng cách xác định trust boundary, xác minh sender và integrity, chống replay/duplicate, validate event, áp dụng least privilege và approval đúng authority, thực thi với guardrails và lưu audit có thể truy vết. Webhook/bot trở thành một phần đáng tin cậy của quy trình incident: nhanh, có giới hạn, có thể kiểm tra và không làm mất quyền kiểm soát của con người đối với hành động có tác động lớn.
