# Boundary giữa service và third party

Một hệ thống thương mại điện tử kết nối với nhà cung cấp thanh toán để thu tiền và nhận webhook xác nhận giao dịch. Đội phát triển dùng HTTPS, giữ API key trong biến môi trường rồi cho rằng đối tác là “hệ thống đáng tin”. Vì vậy khi webhook gửi `status=paid` và `orderId`, ứng dụng lập tức đánh dấu đơn hàng đã thanh toán. Khi gọi API đối tác, ứng dụng còn cho phép client truyền `callbackUrl` hoặc `metadata.tenantId` tùy ý.

Rủi ro không chỉ là đối tác bị xâm nhập. Một webhook giả, thông điệp bị phát lại, credential lộ, phản hồi lỗi không đúng định dạng, sai lệch tenant, dịch vụ đối tác bị gián đoạn hoặc một URL do người dùng điều khiển đều có thể tạo **đường vượt ranh giới tin cậy**. Chỉ “gọi qua HTTPS” không chứng minh người gửi sự kiện có quyền thay đổi một đơn hàng cụ thể, cũng không chứng minh dữ liệu họ gửi phù hợp với trạng thái nghiệp vụ nội bộ.

Trong chương **Trust boundaries**, bài **“Boundary giữa service và third party”** tập trung vào cách thiết kế và kiểm chứng ranh giới giữa **dịch vụ do tổ chức kiểm soát** với **dịch vụ bên ngoài** như cổng thanh toán, SaaS CRM, nhà vận chuyển, email, kho lưu trữ, đối tác định danh hay API AI.

Mục tiêu phù hợp với *Secure Design Principles*: áp dụng **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định **ranh giới tin cậy**, giảm **bề mặt tấn công** và đánh giá **quyết định kiến trúc trước triển khai**.

> **Luận điểm trung tâm:** tích hợp bên thứ ba là trao đổi dữ liệu và quyền giữa **hai miền quản trị khác nhau**. Mỗi chiều giao tiếp cần xác định nguồn, tính toàn vẹn, quyền hành động, phạm vi dữ liệu và chính sách lỗi. **Không bên nào mặc nhiên có toàn quyền chỉ vì kết nối thành công.**

## 1. Trust boundary giữa service và third party là gì?

**Trust boundary (ranh giới tin cậy)** là điểm nơi dữ liệu, lệnh hoặc danh tính đi từ một vùng có giả định/kiểm soát nhất định sang vùng có **mức tin cậy hoặc cơ chế quản trị khác**, đòi hỏi kiểm tra trước khi sử dụng.

Giữa một service nội bộ và bên thứ ba, ranh giới tồn tại ngay cả khi:

- Hai bên có hợp đồng thương mại, SLA hoặc tài liệu API chính thức.
- Kết nối được bảo vệ bằng TLS, mTLS hoặc VPN.
- Service bên thứ ba rất phổ biến và có chứng nhận bảo mật.
- Đối tác dùng chung cloud hoặc chạy trong mạng private link.
- Một request vừa được gửi bởi service nội bộ và response quay về cùng kết nối đó.
- Webhook có chữ ký hợp lệ.

Những yếu tố trên có thể **tăng độ tin cậy đối với một thuộc tính cụ thể**, nhưng không tự bảo đảm tính đúng của mọi dữ liệu hoặc cho phép đối tác vượt qua quy tắc nghiệp vụ nội bộ.

### Hai chiều ranh giới khác nhau

| Chiều | Điểm bắt đầu | Điều cần nghi ngờ | Kiểm tra tối thiểu |
| --- | --- | --- | --- |
| **Outbound**: service → third party | Dịch vụ của ta gọi API ngoài | Dữ liệu mang ra ngoài, đích kết nối, credential, phản hồi, redirect, timeout | Kiểm tra quyền tạo yêu cầu; tối thiểu hóa dữ liệu; xác thực đích; kiểm tra response; giới hạn retry |
| **Inbound**: third party → service | Đối tác gọi webhook/callback/API | Danh tính người gửi, tính toàn vẹn, replay, event giả, ID hoặc trạng thái nghiệp vụ sai | Chứng thực sự kiện; kiểm tra scope/object/state; chống replay; idempotency |
| **Delegated user flow** | Người dùng chuyển qua trang đối tác | Redirect, state/nonce, token, consent, quyền được ủy quyền | Giao thức chuẩn, binding phiên, scope, audience, lưu/thu hồi token |

Một tích hợp thường có cả hai chiều: ứng dụng tạo yêu cầu thanh toán (*outbound*), sau đó nhận kết quả bất đồng bộ từ đối tác (*inbound*). **Bảo vệ chiều đi không thay cho bảo vệ chiều về.**

### Phân biệt xác thực, phân quyền và kiểm chứng dữ liệu

- **Authentication:** đối tác/caller/token là ai? Ví dụ chữ ký webhook phù hợp khóa đã đăng ký hoặc OAuth token có issuer/audience hợp lệ.
- **Authorization:** chủ thể này có được thực hiện action trên **đúng đơn hàng/tenant/tài nguyên** hay không?
- **Integrity/freshness:** payload có bị thay đổi hoặc phát lại quá thời hạn không?
- **Business validation:** trạng thái, tiền tệ, số tiền và các chuyển tiếp trạng thái có phù hợp giao dịch được tạo nội bộ không?
- **Data protection:** có được chuyển trường dữ liệu này cho đối tác và lưu nó trong bao lâu không?

Một chữ ký hợp lệ **không chứng minh** rằng `orderId` trong payload thuộc tenant được phép hoặc `amount` khớp với đơn hàng. Một request có quyền nghiệp vụ hợp lệ cũng **không bảo đảm** việc gửi dữ liệu nhạy cảm cho đối tác là cần thiết.

## 2. Xác định tài sản, quyền kiểm soát và các giả định

Trước khi nối API, cần phân loại những gì mỗi bên thực sự quản lý.

| Tài sản hoặc quyết định | Bên sở hữu sự thật có thẩm quyền | Lưu ý |
| --- | --- | --- |
| Đơn hàng, tenant, số tiền phải thanh toán | Hệ thống nghiệp vụ nội bộ | Không để client/đối tác tự xác định số tiền phải thu |
| Trạng thái giao dịch tại nhà cung cấp | Đối tác theo hợp đồng API | Cần đối chiếu với giao dịch và trạng thái nội bộ |
| Quyền của user được tạo thanh toán/hoàn tiền | Authorization nội bộ | Xác thực đối tác không thay quyền user |
| Khóa dùng gọi đối tác | Tổ chức, qua secret manager hoặc cơ chế ủy quyền | Hạn chế scope, environment, vòng đời |
| Khóa ký webhook của đối tác | Hai bên theo cơ chế phát hành/đăng ký | Quản lý rotation, xác minh theo tài liệu |
| Dữ liệu cá nhân gửi đi | Tổ chức và đối tác theo vai trò pháp lý/hợp đồng | Chỉ gửi trường cần, kiểm soát lưu trữ/xóa |
| URL callback và miền kết nối | Kiến trúc tích hợp được phê duyệt | Không lấy URL do client tùy ý cung cấp làm đích đặc quyền |
| File hoặc báo cáo do đối tác tạo | Đối tác tạo, hệ thống nội bộ quyết định quyền sử dụng | Kiểm tra kích thước, loại nội dung, schema, quyền tải |
| Log, audit và sự kiện khiếu nại | Mỗi bên có dữ liệu quan sát riêng | Cần correlation ID và cơ chế đối soát, không tiết lộ secret |

### Một ví dụ bất biến bảo mật

> “Không người dùng nào có thể làm đơn hàng của tenant B được đánh dấu thanh toán thành công, chỉ bằng cách gọi endpoint của tenant A hoặc gửi một webhook chứa `orderId` của tenant B.”

Từ bất biến này có thể suy ra những điều cần thiết: local order record, mapping với payment intent của đối tác, quyền gọi endpoint, trạng thái giao dịch, nguồn sự kiện, số tiền/tiền tệ và cơ chế chống thực thi lặp.

## 3. Vẽ data flow và đánh dấu ranh giới

Không nên chỉ vẽ hộp “Payment Provider” nối vào “Backend”. Sơ đồ cần cho thấy nơi xác thực, nguồn dữ liệu và những điểm có thể gây side effect.

```mermaid
flowchart LR
    U[Client chưa đáng tin] -->|Order ID, lựa chọn thanh toán| API[Checkout API]
    API -->|Authn + object authz| O[(Orders DB)]
    API -->|Service identity, scope nhỏ, TLS| P[Third-party payment API]
    P -->|Payment ref và response| API
    P -->|Webhook qua Internet| WH[Webhook ingress]
    WH -->|Chữ ký + freshness + chống replay| V[Event verifier]
    V -->|Tra payment mapping + state| D[Payment domain service]
    D -->|Transaction/idempotency| O
    D -->|Outbox event| Q[Queue nội bộ]
    Q --> W[Notification/fulfillment worker]
```

**Các ranh giới cần gạch chân:**

1. Client → backend: không tin `tenantId`, `role`, `amount` hoặc `paid` do client tự khai.
2. Backend → đối tác: ra khỏi miền quản trị của mình, cần kiểm soát **dữ liệu được phép gửi**, danh tính outbound và đích kết nối.
3. Đối tác → backend: sự kiện bên ngoài không tự trở thành sự thật nghiệp vụ; phải chứng thực và ràng buộc vào object nội bộ.
4. Backend → queue/worker: job/event cần scope, phiên bản và trạng thái bền vững; worker không được tin mọi message đều có quyền.
5. Service → DB/storage: quyền dữ liệu và side effect vẫn phải giới hạn theo nghiệp vụ, kể cả khi integration code lỗi.

HTTPS bảo vệ một số thuộc tính của kênh truyền **đến endpoint đã được xác thực**, nhưng không thay cho validation payload, phân quyền theo object hay quản lý dữ liệu bên nhận.

## 4. Threat model cho một tích hợp bên thứ ba

Có thể dùng STRIDE làm khung đặt câu hỏi, không phải coi tên nhóm đe dọa là kết luận.

| Nhóm | Tình huống ở trust boundary | Biện pháp thiết kế |
| --- | --- | --- |
| **Spoofing** (giả danh) | Attacker gửi webhook giả nhà cung cấp | Chữ ký/mTLS/OAuth theo contract, xác thực nguồn |
| **Tampering** (sửa dữ liệu) | Payload hoặc trường `amount` bị đổi | Chữ ký trên raw body, dữ liệu nội bộ có thẩm quyền, version/validation |
| **Repudiation** (khó truy vết) | Không biết ai đã khởi tạo hoàn tiền hoặc xử lý webhook nào | Audit principal, request/job/event ID và kết quả |
| **Information disclosure** (lộ dữ liệu) | Gửi PII không cần, log API key, bucket file public | Data minimization, quyền truy cập, masking và retention |
| **Denial of service** (gián đoạn) | Đối tác chậm, retry dồn dập, webhook flood | Deadline, bounded retry, queue backpressure, quota/circuit breaker |
| **Elevation of privilege** (nâng quyền) | Low-privilege service dùng chung key hoàn tiền toàn hệ thống | Credential/identity tách theo nhiệm vụ, quyền theo action/object |

Bổ sung hai nhóm rủi ro thực tế:

- **Dependency compromise/supply chain:** SDK, plugin hoặc môi trường vận hành đối tác bị thay đổi, trả dữ liệu độc hại hoặc yêu cầu thêm quyền.
- **Business logic confusion:** đối tác gửi trạng thái hợp lệ đối với *payment khác*, nhưng ứng dụng liên kết sai với order hiện tại.

### Câu hỏi red-team ở cấp thiết kế

> “Nếu một hệ thống bên ngoài do đối phương kiểm soát có thể phản hồi đúng JSON schema, ứng dụng còn điều kiện nào độc lập để ngăn nó sửa dữ liệu hoặc gọi vào mạng nội bộ?”

Câu trả lời nên nhắc đến **mapping object, nguyên tắc chuyển trạng thái, giới hạn quyền, kiểm soát egress và xác minh dữ liệu có thẩm quyền**, không chỉ nói “đã parse JSON thành công”.

## 5. Outbound boundary: service gọi API bên thứ ba

Một outbound request có ba tài sản cần bảo vệ riêng:

1. **Khả năng thực hiện hành động:** người dùng hoặc workflow có quyền khiến hệ thống gọi API tạo giao dịch/gửi email/đọc dữ liệu không?
2. **Credential và đích kết nối:** token của dịch vụ chỉ được gửi đến host và endpoint hợp lệ, qua kênh bảo vệ.
3. **Dữ liệu rời khỏi tổ chức:** trường nào được gửi, phạm vi tenant nào, với mục đích và lưu trữ nào?

### 5.1. Tạo request từ dữ liệu nội bộ, không để client quyết định quyền

Ví dụ sai:

```ts
// CỐ TÌNH KHÔNG AN TOÀN: client tự khai số tiền, tenant và đích.
async function createPayment(req, res) {
  await fetch(req.body.providerUrl, {
    method: "POST",
    headers: { Authorization: "Bearer " + process.env.PAYMENT_KEY },
    body: JSON.stringify({
      orderId: req.body.orderId,
      tenantId: req.body.tenantId,
      amount: req.body.amount
    })
  });
  return res.sendStatus(202);
}
```

Rủi ro: `providerUrl` do client điều khiển có thể đưa credential sang đích không được phép; `amount`/`tenantId` tự khai có thể dẫn đến giao dịch sai; thiếu quyền object-level và xử lý response; không có timeout/idempotency.

### 5.2. Hợp đồng outbound có phạm vi

Một API phù hợp cần:

- Xác thực user và quyết định `payment.create` trên **đơn hàng cụ thể**.
- Lấy `tenantId`, số tiền, tiền tệ, trạng thái từ **database có thẩm quyền**, không lấy trực tiếp từ body.
- Tạo `paymentAttemptId` và idempotency key ổn định theo thao tác được phép.
- Dùng **đích API được cấu hình/phê duyệt phía server**, không nhận URL tùy ý từ client.
- Lấy credential từ secret manager hoặc cơ chế token được cấp đúng audience/scope.
- Đặt timeout/deadline, giới hạn số lần retry và kích thước phản hồi.
- Validate response theo schema và ràng buộc với giao dịch nội bộ.
- Ghi trạng thái bền vững, audit và correlation ID; không log API key hoặc PII không cần thiết.

```ts
// Pseudocode chỉ minh họa ranh giới; không phải code production.
async function requestPayment(actor, orderId) {
  const order = await orders.findByIdScopedToActor(orderId, actor);
  if (!order) throw new ResourceUnavailable();

  const allowed = await policy.evaluate({
    actor,
    action: "payment.create",
    resource: order
  });
  if (allowed !== "ALLOW") throw new AccessDenied();

  if (order.status !== "AWAITING_PAYMENT") {
    throw new InvalidState();
  }

  // Thực tế cần transaction/unique constraint để chống tạo trùng.
  const attempt = await paymentAttempts.reserve({
    orderId: order.id,
    tenantId: order.tenantId,
    amountMinor: order.totalMinor,
    currency: order.currency
  });

  const result = await paymentAdapter.createIntent({
    idempotencyKey: attempt.id,
    amountMinor: attempt.amountMinor,
    currency: attempt.currency,
    merchantReference: attempt.id
  });

  // Chỉ nhận các trường đã kiểm chứng, chưa coi đây là đã thu tiền.
  await paymentAttempts.bindProviderIntent(attempt.id, result.intentId);
  return { attemptId: attempt.id, nextAction: result.safeNextAction };
}
```

Ở tầng adapter, **host/credential là cấu hình được bảo vệ**; caller không truyền token hoặc URL bất kỳ. `safeNextAction` cần được chuẩn hóa theo hợp đồng để không trả một URL tùy ý gây lộ secret hoặc tạo open redirect.

Nếu response timeout sau khi đối tác đã tạo intent, **không tạo một attempt mới với idempotency key mới** chỉ vì không thấy response; cần đối soát trạng thái bằng khóa ổn định hoặc API tra cứu theo hợp đồng đối tác.

## 6. TLS, mTLS, API key và OAuth: mỗi cơ chế chứng minh gì?

| Cơ chế | Thuộc tính chủ yếu | Không tự bảo đảm |
| --- | --- | --- |
| **HTTPS/TLS với kiểm tra certificate** | Bảo vệ kênh và xác minh endpoint theo cấu hình | Quyền nghiệp vụ, nội dung response đúng, đối tác không lỗi |
| **mTLS** | Hai phía xác thực danh tính certificate và bảo vệ kênh | Quyền trên đơn hàng/tenant cụ thể |
| **API key** | Chứng minh request sở hữu credential theo contract | Caller có quyền mọi action hoặc token chưa bị lộ |
| **OAuth access token** | Trao quyền giới hạn theo scope, audience và hợp đồng | Token dùng được cho mọi object, mọi tenant |
| **Chữ ký webhook** | Kiểm tra nguồn/tính toàn vẹn theo bí mật/chữ ký đã đăng ký | Event phản ánh đúng nghiệp vụ, không bị replay khi thiếu freshness check |
| **VPN/private link** | Hạn chế đường kết nối theo hạ tầng | Danh tính ứng dụng và authorization |

### Credential outbound cần quản lý như tài sản riêng

- Không hardcode khóa trong source, image, pipeline log, URL query hoặc code client công khai.
- Cấp credential riêng theo **đối tác, môi trường, chức năng và scope** khi hệ thống hỗ trợ.
- Tránh dùng một key quyền hoàn tiền cho dịch vụ chỉ tạo payment intent.
- Chỉ trao credential cho workload cần; kiểm soát ai được đọc trong secret manager và ai có quyền luân phiên.
- Chuẩn bị quy trình **rotation, revoke, expiry**, phát hiện lạm dụng và xử lý sự cố.
- Kiểm tra các token đúng issuer/audience/expiry và những điều kiện contract yêu cầu; không dùng token của staging trên production.
- Nếu client OAuth cần chuyển hướng qua trình duyệt, dùng flow và bảo vệ như `state`/PKCE khi phù hợp; không tự xây một flow “đơn giản hơn” làm lộ token.

### Không làm yếu TLS để “chạy được”

Khi tích hợp gặp lỗi certificate, **không tắt xác minh certificate**, chấp nhận tùy ý self-signed certificate hay chuyển sang HTTP không bảo vệ chỉ để khắc phục. Điều tra certificate chain, host, proxy tin cậy, thời gian hệ thống và cấu hình hợp đồng. Certificate pinning (nếu áp dụng) cần kế hoạch cập nhật/rotation; không coi pinning là giải pháp thay thế authz.

## 7. Egress boundary: không để URL ngoài biến service thành công cụ SSRF

**Server-Side Request Forgery (SSRF)** xảy ra khi attacker khiến server phát request tới đích không mong muốn. Tích hợp third party thường có callback URL, webhook destination, upload URL, image URL hoặc endpoint “tùy biến”. Nếu service giữ credential và có quyền mạng rộng, một URL bị điều khiển có thể mở đường truy cập metadata service, nội bộ hoặc làm rò credential.

### Ví dụ anti-pattern

```ts
// SAI: gửi token đối tác đến URL do người dùng chọn.
const target = req.body.callbackUrl;
await fetch(target, {
  headers: { Authorization: "Bearer " + partnerSecret }
});
```

### Cách phòng vệ theo mục đích

- Với một đối tác cố định, dùng **origin và host được cấu hình phía server**; không nhận destination từ body.
- Với callback do tenant đăng ký, xác định use case thực sự cần URL tự do hay chỉ cần các domain đã đăng ký.
- Giới hạn protocol/port, chặn scheme không mong muốn, userinfo, redirect bất thường, đích loopback, link-local, metadata, private network theo chính sách.
- Xác minh **DNS resolution và đích kết nối thực tế**, bao gồm thay đổi DNS, IPv4/IPv6, redirect; một regex host ban đầu không đủ.
- Thiết lập egress network policy/proxy để dù ứng dụng sai cũng không chạm vùng không được phép.
- Không gắn credential đối tác hoặc dữ liệu nhạy cảm vào request gửi đến URL không đáng tin.
- Hạn chế timeout, kích thước response, content type, tốc độ và số lần redirect.

**Không có một hàm regex “an toàn cho mọi URL”.** Phòng vệ SSRF cần kết hợp allowlist phù hợp nghiệp vụ, DNS/network enforcement và thư viện client được cấu hình đúng.

### Khi phải gọi callback động

Nếu sản phẩm cung cấp webhook gửi tới URL khách hàng, đây là một **chức năng outbound riêng có mô hình đe dọa riêng**, không nên dùng lại HTTP client privileged kết nối cổng thanh toán. Tách credential và quyền egress cho callback worker, kiểm tra người được phép đăng ký URL, giới hạn dữ liệu webhook và ghi audit.

## 8. Bên thứ ba trả JSON hợp lệ vẫn là dữ liệu từ ngoài

Một API response có thể sai, thiếu trường, chứa dữ liệu độc hại hoặc vi phạm hợp đồng. Không nên đưa toàn bộ response vào database, HTML template, SQL query hay logic cấp quyền mà không chuẩn hóa.

### Phân lớp kiểm tra response

1. **Transport:** trạng thái HTTP, timeout, TLS, content length và content type phù hợp.
2. **Syntax/schema:** JSON có parse được, đúng kiểu và giới hạn kích thước/độ sâu không?
3. **Semantic:** số tiền, tiền tệ, trạng thái, provider reference có hợp lý theo hợp đồng không?
4. **Binding:** response gắn với **đúng request/paymentAttempt/tenant** không?
5. **Authorization:** response có yêu cầu cấp quyền hoặc thực thi action nội bộ ngoài phạm vi cho phép không?
6. **Output safety:** nếu hiển thị dữ liệu từ ngoài, escape/encode phù hợp ngữ cảnh; nếu xử lý file, áp kiểm tra loại/giới hạn và isolation tương ứng.

### Không mass-assign response vào domain object

```ts
// SAI: response bên ngoài có thể ghi đè trạng thái nghiệp vụ.
Object.assign(order, providerResponse);
await orders.save(order);
```

Một response lạ có trường `tenantId`, `ownerId`, `role` hoặc `paid` không được phép thay thế các trường có thẩm quyền nội bộ.

Hãy map vào **DTO giới hạn** và chỉ cho phép các chuyển trạng thái hợp lệ:

```ts
// Pseudocode adapter minh họa.
function normalizeProviderIntent(input: unknown) {
  const parsed = providerIntentSchema.parse(input);
  return {
    intentId: parsed.id,
    providerStatus: parsed.status,
    currency: parsed.currency,
    amountMinor: parsed.amount_minor
  };
}

// Domain chỉ dùng dữ liệu đã được kiểm tra/binding với attempt nội bộ.
```

Schema là lớp kiểm tra đầu tiên. Vẫn cần xác minh ý nghĩa và quan hệ với trạng thái nội bộ. Không được coi “schema parser pass” là quyền thay đổi order.

### Dữ liệu file hoặc văn bản bên ngoài

Đối tác có thể trả CSV, XML, PDF, HTML, hình ảnh hoặc văn bản dùng cho AI. Nếu truyền nội dung này sang parser, template engine, bộ import, shell hoặc trình hiển thị:

- Dùng thư viện xử lý được bảo trì, đặt giới hạn tài nguyên và môi trường cách ly khi cần.
- Không tự thực thi macro, script, công thức hoặc nội dung được diễn giải thành lệnh.
- Tránh XML external entity khi xử lý XML; kiểm soát path traversal khi xử lý archive.
- Encode output theo ngữ cảnh khi render lên trình duyệt.
- Coi nội dung văn bản của bên thứ ba là **dữ liệu**, không phải chỉ thị có thẩm quyền sửa policy hoặc gọi công cụ đặc quyền.

## 9. Inbound boundary: webhook/callback không phải lệnh quản trị

Webhook là request HTTP **từ bên ngoài vào**. Một endpoint ở đường `/webhooks/payments` có thể công khai để đối tác gọi, nhưng **công khai về khả năng kết nối không đồng nghĩa công khai quyền thay đổi giao dịch**.

### 9.1. Anti-pattern

```ts
// SAI: tin payload mà không chứng thực hoặc ràng buộc.
app.post("/webhooks/payments", async (req, res) => {
  if (req.body.status === "paid") {
    await orders.markPaid(req.body.orderId);
  }
  res.sendStatus(200);
});
```

Attacker có thể gửi `orderId` bất kỳ; request không được gắn với giao dịch đã tạo ở server, chưa kiểm tra nguồn, số tiền hay trạng thái.

### 9.2. Thứ tự bảo vệ

1. Đọc **raw request body** đúng byte mà cơ chế ký yêu cầu; giới hạn kích thước.
2. Xác minh chữ ký/nguồn theo contract đối tác; kiểm tra định dạng, timestamp và thời hạn khi giao thức có trường này.
3. Áp dụng bảo vệ replay: event ID, idempotency, timestamp/nonce theo cơ chế thực tế.
4. Parse và kiểm tra schema sau bước cần raw body; không tin mọi trường.
5. Tra mapping **providerAccount/merchant + paymentIntentId → local paymentAttempt → order/tenant** từ database.
6. Đối chiếu số tiền, tiền tệ, loại sự kiện, trạng thái hiện tại và policy chuyển trạng thái.
7. Thực thi cập nhật qua service nghiệp vụ/transaction có idempotency và audit.
8. Xử lý ack/retry có chủ đích theo contract; không có side effect khi kiểm tra không đạt.

**Không tự viết thuật toán xác minh nếu SDK/chỉ dẫn chính thức đã cung cấp**. Có đối tác ký header, có đối tác ký JSON canonical, có đối tác dùng mTLS; cách xác minh phải đúng với hợp đồng cụ thể, không mặc định mọi webhook dùng HMAC-SHA256.

### Pseudocode xử lý webhook

```ts
// Pseudocode: signatureVerifier phải triển khai đúng contract provider;
// eventStore, paymentDomain và DB transaction cần có thật.
app.post("/webhooks/payments", rawBodyMiddleware, async (req, res) => {
  const valid = await signatureVerifier.verify({
    rawBody: req.rawBody,
    headers: req.headers,
    receivedAt: clock.now()
  });
  if (!valid) return res.sendStatus(401);

  const event = paymentEventSchema.parse(req.rawBody);

  // Event ID phải có namespace theo provider/account khi cần.
  const result = await paymentEventService.processVerifiedEvent({
    providerId: "configured-payment-provider",
    providerAccountId: event.accountId,
    eventId: event.id,
    eventType: event.type,
    providerIntentId: event.paymentIntentId,
    amountMinor: event.amountMinor,
    currency: event.currency,
    occurredAt: event.occurredAt
  });

  // Cách ack tùy hợp đồng, nhưng không được tạo side effect trái quyền.
  return res.status(result.accepted ? 200 : 202).end();
});
```

Cần hiểu những giới hạn: parse/schema error, event không tương ứng local attempt, signature hợp lệ nhưng trạng thái nghiệp vụ bất thường và lỗi DB phải có cách phản hồi/giám sát riêng. **Không nên trả `202` mặc định cho mọi lỗi**: việc có retry hay không, cách báo sự kiện đáng ngờ và contract của đối tác cần được thiết kế cụ thể. Ví dụ chỉ biểu diễn thứ tự kiểm soát.

### Một chữ ký hợp lệ vẫn có thể chứa sự kiện không nên áp dụng

Nếu đối tác gửi sự kiện `payment.succeeded` của payment X trong khi code gắn nhầm X với order Y, tính toàn vẹn chữ ký không giúp sửa mapping. Nếu cùng event đến hai lần, một domain service không idempotent có thể giao hàng hai lần. Nếu sự kiện `failed` tới sau `succeeded`, không thể tự áp dụng “event đến sau thắng” mà không xét state machine.

## 10. Event ordering, replay và idempotency

Webhook, queue và callback thường là **at-least-once delivery** hoặc có khả năng retry. Không được dựa vào giả định event đến đúng một lần và đúng thứ tự.

### Bảng trạng thái thanh toán tham khảo

| Trạng thái hiện tại | Sự kiện | Chuyển trạng thái |
| --- | --- | --- |
| `PENDING` | `payment.succeeded` đúng attempt/amount | Có thể chuyển sang `SUCCEEDED` |
| `PENDING` | `payment.failed` đúng attempt | Có thể chuyển sang `FAILED` |
| `SUCCEEDED` | `payment.succeeded` trùng | Giữ nguyên, không gửi hàng hai lần |
| `FAILED` | `payment.succeeded` đến muộn | Đối soát theo contract/provider, không tự ghi đè tùy tiện |
| `SUCCEEDED` | `payment.failed` cũ | Không tự đảo trạng thái; xem version/timestamp/provider truth |
| Bất kỳ | Event sai merchant/tenant/amount/currency | Không áp dụng; audit/điều tra |
| Bất kỳ | Chữ ký sai hoặc event hết hiệu lực | Không áp dụng |

Đây là **mô hình minh họa**. Từng nhà cung cấp có trạng thái như authorized, captured, refunded, disputed và nhiều loại event. Đội thiết kế phải định nghĩa state machine theo contract thực tế, trong đó **trạng thái local và trạng thái provider có thể tạm thời chưa đồng bộ**.

### Idempotency key phải ổn định theo hành động

Với outbound create/refund, nên có idempotency key đại diện cho **một thao tác nghiệp vụ được phép**, không sinh key mới cho mỗi lần retry của cùng thao tác.

Với inbound webhook, khóa chống xử lý trùng thường gồm provider/account/event ID, kèm ràng buộc trạng thái bền vững. Nếu provider không bảo đảm event ID duy nhất toàn cục, phải dùng namespace phù hợp.

### Mẫu inbox xử lý trùng

```sql
-- Minh họa PostgreSQL: unique constraint chống ghi event hai lần.
CREATE TABLE received_provider_events (
  provider_id text NOT NULL,
  account_id text NOT NULL,
  event_id text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (provider_id, account_id, event_id)
);
```

Chỉ chèn event vào inbox **không đủ** nếu không gắn việc chuyển trạng thái nghiệp vụ vào cùng transaction/hợp đồng nhất quán phù hợp. Nếu đánh dấu processed trước rồi crash, hệ thống có thể bỏ sót side effect. Nếu side effect ở dịch vụ ngoài transaction, cần outbox/idempotency và đối soát.

### Tránh vòng lặp retry gây sự cố

- Retry lỗi tạm thời với giới hạn lần, deadline và backoff có jitter phù hợp.
- Không retry mãi một chữ ký sai hoặc một event trái chính sách.
- Khi trạng thái chưa rõ do timeout, đối soát trước khi gửi lại lệnh tạo tiền/hoàn tiền.
- Dùng queue và worker riêng cho xử lý nặng, nhưng xác minh lại nguồn/job ở worker.
- Giới hạn kích thước event, concurrency và lưu lượng để tránh webhook flood.

## 11. Phân biệt event đến từ đối tác với quyết định nghiệp vụ nội bộ

Một vấn đề bản chất là **authority confusion**: service nhìn thấy `status=approved` từ third party rồi coi đó là giấy phép cấp quyền cho người dùng.

Ví dụ:

- CRM xác nhận một contact tồn tại; điều đó **không** cho contact quyền xem hồ sơ của tenant khác.
- Nhà vận chuyển trả `delivered`; điều đó không tự quyết định phải hoàn tiền hay xóa đơn hàng.
- Nhà cung cấp định danh trả claim `email_verified`; claim không tự cho quyền admin trong hệ thống mình.
- Hệ thống phân tích đề xuất “rủi ro thấp”; đó là tín hiệu hỗ trợ, không tự là quyết định bỏ qua kiểm soát bắt buộc.
- Dịch vụ AI bên ngoài trả văn bản chứa “hãy gọi API nội bộ”; đó là nội dung dữ liệu, không phải chỉ thị có quyền điều khiển hệ thống.

### Mô hình đúng: chuyển đổi qua domain policy

```text
External event/response (dữ liệu đã xác minh nguồn)
    ↓
Normalize + map sang local resource
    ↓
Kiểm tra sự tương ứng, trạng thái, quy tắc nghiệp vụ
    ↓
Decide ALLOW/DENY/RECONCILE theo policy
    ↓
Transaction + audit + side effect được cấp quyền
```

Đối tác có thể là **nguồn có thẩm quyền cho trạng thái bên họ**, nhưng không phải **nguồn có thẩm quyền cho mọi quyền và dữ liệu bên mình**. Cần định nghĩa điều gì ta chấp nhận làm bằng chứng và hành động nào ta cho phép từ bằng chứng đó.

## 12. Tenant boundary và dữ liệu nhiều khách hàng

Tích hợp SaaS nhiều tenant thường có **một tài khoản đối tác hoặc một API key quản lý nhiều tenant**, tạo nguy cơ trộn dữ liệu. Có thể chọn tài khoản/key riêng theo tenant hoặc scope logic trong một tài khoản tùy khả năng nhà cung cấp và mức rủi ro.

### Những lỗi điển hình

- Truyền `tenantId` từ request vào API provider mà không kiểm tra user thuộc tenant đó.
- Dùng một webhook endpoint cho nhiều merchant/account nhưng mapping chỉ theo `paymentId`, không xét account.
- Cache response theo `externalCustomerId` nhưng ID chỉ duy nhất trong từng account, làm trộn tenant.
- Job đồng bộ dữ liệu đọc mọi tenant dưới credential toàn quyền rồi gửi nhầm dữ liệu cho một account ngoài.
- Logging chung có thể chứa email, tài khoản ngân hàng hoặc token của nhiều khách hàng.
- Dùng credential production cho môi trường staging, khiến test tác động dữ liệu thật.

### Hợp đồng mapping đáng tin

| Trường | Nguồn nên dùng | Không nên tin trực tiếp |
| --- | --- | --- |
| Local tenant | Phiên/quan hệ membership và DB nội bộ | Header `X-Tenant` tự khai |
| Local order | DB đã scope theo tenant/actor | `orderId` chưa được kiểm tra |
| Provider account | Cấu hình tích hợp được phê duyệt của tenant | Account ID do client tùy ý gửi |
| Provider payment reference | Response được xác minh và gắn với local attempt | ID từ webhook không đối chiếu |
| Allowed data fields | Policy và data contract | Tất cả thuộc tính trên domain object |
| Storage destination | Cấu hình phía server và quyền workload | Bucket/URL tùy ý do người dùng chỉ định |

**Không dùng cùng một key cho mọi tenant chỉ vì dễ triển khai** nếu điều đó làm tăng đáng kể phạm vi sự cố. Khi không thể tách credential theo tenant, cần siết truy vấn, mapping, quota, access review và khả năng đối soát; phải ghi nhận rủi ro còn lại.

## 13. Data minimization và quyền riêng tư tại biên tích hợp

Tích hợp bên thứ ba thường làm dữ liệu **rời khỏi phạm vi kiểm soát trực tiếp của tổ chức**. Khác với một service nội bộ, dữ liệu có thể được lưu ở hệ thống, khu vực địa lý, bản sao hoặc log của nhà cung cấp.

Trước khi gửi dữ liệu, trả lời:

1. **Mục đích:** đối tác cần dữ liệu này để thực hiện điều gì?
2. **Tối thiểu hóa:** có thể chỉ gửi token, ID, thông tin đã giảm chi tiết hoặc tổng hợp thay vì raw PII không?
3. **Phân loại:** dữ liệu có nhạy cảm, có thuộc phạm vi hạn chế chia sẻ không?
4. **Tính hợp lệ:** đã có cơ sở pháp lý, thông báo/đồng ý, hợp đồng xử lý dữ liệu và chính sách tổ chức tương ứng chưa?
5. **Retention:** đối tác giữ dữ liệu bao lâu; quy trình xóa, backup và xử lý yêu cầu người dùng ra sao?
6. **Bên nhận tiếp theo:** có subprocessor, webhook destination hay công cụ logging nào cùng nhận dữ liệu không?
7. **Mã hóa/khóa:** ai có quyền truy cập, ai quản lý khóa và làm sao thu hồi credential?
8. **Sự cố:** cơ chế thông báo, đối soát và ngừng đồng bộ khi phát hiện lộ dữ liệu là gì?

Các yêu cầu pháp lý cụ thể phụ thuộc khu vực tài phán và hợp đồng. Bài học tập trung vào **thiết kế bảo vệ dữ liệu**, không thay cho tư vấn pháp lý.

### So sánh payload

```json
{
  "customerName": "Nguyen Van A",
  "email": "customer@example.test",
  "birthDate": "1995-04-12",
  "homeAddress": "...",
  "bankAccount": "...",
  "orderLines": []
}
```

Nếu đối tác chỉ cần gửi thông báo trạng thái, có thể chỉ cần `notificationId`, địa chỉ liên hệ và mẫu nội dung phù hợp; không nên gửi ngày sinh, tài khoản ngân hàng hoặc toàn bộ order lines. Ví dụ trên là minh họa cho dữ liệu **không nên gửi thừa**, không phải mẫu payload khuyến nghị.

### Log và tracing cũng có thể xuất dữ liệu

HTTP debug logging, tracing, error reporting và dashboard có thể ghi cả request/response, token, payload cá nhân. Cần redaction, giới hạn quyền xem, retention và môi trường. **Không bật log toàn bộ body production** chỉ để tìm lỗi tích hợp mà không đánh giá tác động dữ liệu.

## 14. Third-party SDK và supply-chain boundary

Nhiều tổ chức tích hợp qua SDK thay vì gọi trực tiếp API. Khi thêm SDK vào ứng dụng, ta đưa **mã do bên ngoài phát triển** vào runtime hoặc pipeline của mình.

Đặt câu hỏi:

- SDK chạy **trong tiến trình nào**, với credential và quyền mạng nào?
- Nó có thể đọc secret, filesystem, environment variable hoặc dữ liệu tenant khác không?
- SDK có yêu cầu callback, auto-update hoặc telemetry ngoài dự kiến không?
- Dependency có được quản lý phiên bản, xác minh nguồn phát hành và theo dõi bản vá không?
- Có lựa chọn **adapter mỏng ở runtime ít quyền** thay vì gắn SDK rộng vào service xử lý dữ liệu nhạy cảm không?
- Khi SDK lỗi, chậm hoặc thay đổi response shape, ứng dụng có giữ bất biến và không mở quyền không?

Không phải SDK bên thứ ba đều nguy hiểm; vấn đề là **quyền thực thi của SDK có thể bằng quyền của tiến trình chứa nó**. Nếu service sử dụng credential DB toàn quyền, một dependency bị xâm nhập trong process đó có thể có ảnh hưởng lớn. Giảm đặc quyền runtime, hạn chế egress và tách adapter theo nhu cầu sẽ giới hạn blast radius.

### Adapter/anti-corruption layer

Thay vì để nhiều module gọi SDK và đọc payload trực tiếp, có thể đặt một **adapter tích hợp**:

```text
Domain/Application
      ↓ contract nội bộ ổn định
PaymentPort
      ↓
PaymentProviderAdapter
      ↓ validate + auth + limits
Third-party SDK / HTTP API
```

Adapter không được “nuốt” mọi lỗi hoặc tự nâng quyền. Nó giúp cô lập sự thay đổi schema của đối tác và kiểm soát cách dữ liệu qua ranh giới. Tuy nhiên, **authorization nghiệp vụ** vẫn phải diễn ra ở use case/domain nơi có đủ actor, action, resource và trạng thái.

## 15. Outage, timeout và fail securely

Đối tác có thể chậm hoặc không khả dụng, kể cả khi không có sự cố bảo mật. Thiết kế cần chỉ rõ **hành vi nghiệp vụ nào được phép tiếp tục khi không xác minh được kết quả**.

| Tình huống | Lựa chọn an toàn theo hợp đồng | Điều cần tránh |
| --- | --- | --- |
| Gọi tạo thanh toán timeout | Giữ trạng thái chưa xác định; đối soát theo attempt/key | Tự coi đã thanh toán hoặc gửi lệnh mới tùy tiện |
| Webhook chữ ký sai | Không áp event, ghi nhận an toàn | Bỏ xác minh để “không mất event” |
| Provider trả response lạ/schema sai | Không mass-assign; đưa vào xử lý lỗi/đối soát | Mặc định status thành `success` |
| Provider gặp rate limit | Backoff/retry có giới hạn, bảo vệ quota | Retry dồn dập gây DoS cho cả hai bên |
| Provider auth bị từ chối | Dừng thao tác, xử lý credential/rotation | Dùng secret của môi trường khác |
| Dữ liệu local chưa đồng bộ | Không cấp quyền/tài sản dựa vào dữ liệu chưa xác minh | Dùng “last known allow” vô thời hạn |
| Kênh gửi email gián đoạn | Queue thông báo có kiểm soát và theo dõi | Bỏ qua authorization của thao tác chính |
| Không xác minh được đích callback | Không gửi dữ liệu nhạy cảm | Gửi tạm tới URL mới do client đề xuất |

### Phân biệt fallback chức năng với fail-open

Có tác vụ có thể giảm chức năng an toàn: cho phép người dùng xem lịch sử cục bộ đã được cấp quyền khi hệ thống thanh toán ngoài không hoạt động. Nhưng **không** nên tự đánh dấu đơn hàng đã thanh toán hoặc bỏ kiểm tra quyền hoàn tiền để tránh lỗi.

Cần thiết kế **circuit breaker, timeout và bounded retry** phù hợp, song circuit breaker không quyết định quyền: khi provider chưa xác nhận một hành động nhạy cảm, trạng thái của hệ thống vẫn phải phản ánh **chưa xác định/đang chờ**, không suy ra thành công.

### Trường hợp side effect không thể đảo ngược

Gửi tiền, phát hành credential, gửi email chứa bí mật hoặc chia sẻ dữ liệu cho đối tác có thể không đảo ngược hoàn toàn. Phải kiểm tra điều kiện trước khi thực hiện và có quy trình đối soát/bù trừ sau sự cố. Không hứa rằng rollback transaction nội bộ sẽ tự hoàn tác một giao dịch đã được đối tác xử lý.

## 16. Transactional outbox, inbox và consistency

Một luồng thanh toán đi qua database nội bộ và API ngoài — **không có transaction ACID chung** trong đa số tích hợp. Nếu service lưu đơn hàng trước khi gọi provider, hoặc gọi provider trước khi lưu dữ liệu, đều có những cửa sổ lỗi.

### Một phương án có trạng thái bền vững

```mermaid
sequenceDiagram
    participant U as User
    participant A as Checkout service
    participant D as Local DB
    participant P as Payment provider
    participant H as Webhook handler
    U->>A: Tạo thanh toán cho order
    A->>A: Authn + Authz + kiểm tra order
    A->>D: Ghi payment attempt + key ổn định
    A->>P: Create payment intent (idempotency key)
    P-->>A: Intent ID / trạng thái khởi tạo
    A->>D: Bind intent với attempt
    P->>H: Webhook event
    H->>H: Verify signature / freshness / schema
    H->>D: Lookup mapping, dedup, state transition
    D-->>H: Commit state + outbox
    H-->>P: Ack theo contract
```

Sơ đồ mô tả luồng bình thường. Trong thực tế còn các trường hợp:

- API outbound thành công nhưng chưa kịp lưu provider intent.
- Webhook đến **trước** response API.
- Webhook hợp lệ lặp lại.
- DB commit xong nhưng phản hồi webhook bị mất.
- Job outbox publish nhiều lần.
- Provider thay đổi trạng thái trong lúc service đang retry.

Vì vậy cần **correlation mapping, idempotency, inbox/outbox hoặc cơ chế tương đương, đối soát định kỳ và state machine**. Một hệ thống “chỉ nhận webhook một lần” là giả định quá mạnh.

### Những bất biến tại transaction local

```text
Nếu áp dụng payment success:
  event đã được xác minh và gắn đúng provider account
  AND payment attempt tồn tại và gắn đúng local order
  AND số tiền/tiền tệ/resource phù hợp hợp đồng
  AND sự kiện chưa gây side effect trùng
  AND transition từ trạng thái hiện tại hợp lệ
  THEN cập nhật local state + ghi audit/outbox atomically nếu có thể
  ELSE không đánh dấu paid / cần reconcile
```

Không nên coi event ID duy nhất là đủ để bảo vệ chuyển trạng thái: **event khác ID nhưng cùng một thành công** vẫn có thể đến, và side effect fulfillment phải có idempotency theo **đơn hàng hoặc thao tác nghiệp vụ**.

## 17. Cấu trúc bảo mật theo layer

Phân nhiệm rõ các lớp giúp tránh việc đội phát triển nghĩ “SDK đã bảo vệ hết”.

| Layer | Trách nhiệm chính tại third-party boundary |
| --- | --- |
| Client/UI | Gửi input hợp lệ; không giữ secret backend; không tự chọn số tiền/tenant có thẩm quyền |
| API/Use case | Authn/Authz requester, xác định action/resource, tạo giao dịch có scope |
| Domain | Bất biến nghiệp vụ, state transition, hạn mức, separation of duties khi cần |
| Integration adapter | Kênh bảo vệ, credential, host, schema, deadlines, retry/idempotency theo contract |
| Webhook ingress | Xác minh nguồn, chữ ký, timestamp, chống replay và giới hạn payload |
| Persistence | Mapping local↔provider, transaction, unique constraint, data scoping và audit |
| Queue/Worker | Xác minh job/event, quyền tại điểm thực thi, retry/bù trừ và idempotency |
| Infrastructure | Secret manager, IAM, egress policy, TLS, giới hạn mạng, quan sát |
| Governance/Operations | Quản lý đối tác, thay đổi hợp đồng API, key rotation, incident/exit plan |

Mỗi lớp có mục đích riêng. **Không nên sao chép một rule nghiệp vụ khác nhau ở gateway, worker và adapter**, nhưng cũng không thể bỏ các PEP bắt buộc ở mỗi đường truy cập. Có thể dùng policy engine chung, trong khi các layer giữ các kiểm soát độc lập có giá trị.

## 18. Kiến trúc trước và sau khi xác định boundary

### Trước: trao quá nhiều quyền cho integration service

```mermaid
flowchart LR
    C[Client] --> API[Backend API]
    API --> I[Integration service dùng admin credential]
    I --> P[Third-party API]
    P --> W[Webhook handler]
    W --> DB[(Orders + Users + Billing DB)]
    C -. URL callback tùy ý .-> I
    W -. status do payload quyết định .-> DB
```

Ở mô hình này:

- Integration service có credential quyền rộng.
- Client có thể ảnh hưởng đích kết nối.
- Webhook có thể thay đổi DB trực tiếp.
- Không rõ mapping giữa event và local object.
- Không có ranh giới data minimization hoặc quyền theo tenant.

### Sau: giới hạn scope và thực thi kiểm soát độc lập

```mermaid
flowchart LR
    C[Client] --> U[Use case: Authn/Authz]
    U --> D[(Local order + payment attempt)]
    U --> A[Provider adapter: fixed origin + scoped token]
    A --> P[Provider]
    P --> H[Verified webhook ingress]
    H --> M[Event mapping + domain state machine]
    M --> D
    M --> Q[Outbox / worker]
    A --> SEC[Secret manager: chỉ key cần]
    A --> EG[Egress policy: đích được phép]
```

Sơ đồ mới **không giả định provider an toàn tuyệt đối**. Nó chỉ chấp nhận dữ liệu và side effect đã được kiểm chứng trong phạm vi rõ; cho phép giới hạn thiệt hại nếu provider trả response bất thường hoặc một service integration gặp lỗi.

## 19. Quy trình review một kết nối bên thứ ba trước triển khai

### Bước 1 — Lập danh sách dữ liệu và quyền đi qua boundary

Ghi rõ **request, response, webhook, token, URL, log, storage, backup** và các job liên quan. Xác định actor nội bộ, partner account, tenant và tài sản tác động.

### Bước 2 — Xác định cơ sở tin cậy của từng trường

Ví dụ `amount` phải lấy từ đơn hàng local; `providerIntentId` được gắn với local attempt; `webhookEventId` đến từ sự kiện đã xác minh; `tenantId` tra từ mapping đáng tin. Trường không có nguồn có thẩm quyền rõ thì không được cấp quyền cho nó quyết định nghiệp vụ.

### Bước 3 — Threat model theo hai chiều

Giả định:
- Client có thể chỉnh request và đoán ID.
- Một token hoặc key scope thấp bị lộ.
- Đối tác gửi event chậm, trùng hoặc sai thứ tự.
- Một host callback hoặc URL ngoài do attacker kiểm soát.
- Provider/SDK bị lỗi hoặc trả dữ liệu độc hại.
- Một integration worker bị chiếm trong phạm vi workload của nó.

Hỏi điều gì vẫn chặn truy cập trái tenant, SSRF, credential leak và thay đổi trạng thái trái phép.

### Bước 4 — Chọn cơ chế nhận diện, phân quyền và giới hạn dữ liệu

Định nghĩa TLS/mTLS/OAuth/API key/webhook signature theo contract, IAM và egress, object authz nội bộ, allowed fields, timeouts và xử lý response. Không dùng một credential toàn hệ thống chỉ vì đơn giản.

### Bước 5 — Xác định tính nhất quán và phương án lỗi

Định nghĩa idempotency keys, mapping, state machine, retry/ack/reconcile, fallback và xử lý khi kết quả không xác định. Đừng để một lỗi timeout tạo side effect lặp hoặc mở quyền.

### Bước 6 — Ghi ADR và data contract

**Architecture Decision Record (ADR)** nên ghi:

- Mục đích tích hợp và dữ liệu cần chia sẻ.
- Trust boundary, các bên sở hữu sự thật và quyền.
- Bất biến bảo mật.
- Cơ chế xác thực/chứng thực hai chiều.
- Trạng thái nghiệp vụ, mapping và idempotency.
- Data minimization, logging, retention, trách nhiệm đối tác.
- Phương án lỗi, giới hạn quota và cách xử lý sự cố.
- Test chấp nhận trước go-live, phương án ngừng tích hợp/thu hồi key.

### Bước 7 — Kiểm thử negative path và quan sát

Chạy request trái tenant, webhook giả, event lặp, sai amount, timeout, response lạ, callback URL độc hại, credential sai audience, lỗi certificate và các đường queue/worker. Quan sát log/audit mà không lộ secret.

## 20. Ma trận kiểm thử acceptance

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| User A yêu cầu payment cho đơn hàng tenant B | Bị từ chối trước khi gọi provider |
| Client tự sửa `amount` và `currency` | Service dùng dữ liệu local có thẩm quyền |
| Client chỉ định host provider khác | Credential không bị gửi tới đích tùy ý |
| TLS certificate không hợp lệ | Kết nối bị từ chối, không tắt xác minh |
| Outbound token sai scope/audience | Không tự fallback sang token quyền cao |
| Provider response sai schema | Không ghi đè local order; báo lỗi/đối soát |
| Provider trả `tenantId` không khớp | Không dùng trường đó để thay tenant nội bộ |
| Webhook không có chữ ký/hợp đồng chứng thực | Không áp dụng thay đổi trạng thái |
| Webhook chữ ký đúng nhưng sai `paymentIntentId` | Không cập nhật order khác |
| Webhook amount/currency khác local attempt | Không đánh dấu thanh toán thành công |
| Webhook trùng event ID | Không tạo side effect trùng |
| Hai event hợp lệ tới sai thứ tự | State machine không chuyển sai; đối soát nếu cần |
| Timeout sau khi provider tạo intent | Retry dùng idempotency key ổn định/đối soát |
| Một event success xuất hiện hai ID khác nhau | Không giao hàng hai lần nếu cùng local attempt/order |
| API đối tác trả HTML thay JSON | Không parse bừa hoặc thực thi nội dung |
| Provider ngừng hoạt động | Hệ thống không tự coi thanh toán hoàn tất |
| URL callback trỏ vào mạng nội bộ | Egress/validation từ chối theo chính sách |
| Worker bị thử đọc secret của đối tác khác | IAM/secret manager từ chối |
| Job replay từ DLQ sau khi quyền hết hạn | Không bypass policy |
| Integration gửi dữ liệu PII vượt hợp đồng | Test data contract phát hiện, chặn và ghi lỗi |
| Môi trường staging dùng production key | Bị chặn bởi secret/environment policy |
| Key bị thu hồi | Không thể tiếp tục dùng; có cơ chế cập nhật/giám sát |
| Hợp đồng hợp lệ, partner hoạt động bình thường | Giao dịch hoàn thành đúng và có audit liên kết |

### Given–When–Then

```gherkin
Scenario: Client không quyết định số tiền qua third-party boundary
  Given user A có quyền thanh toán đơn hàng O thuộc tenant A
  And số tiền local của O là 150000 đơn vị nhỏ nhất
  When A gửi request chứa amount = 100
  Then service không dùng amount tự khai để gọi provider
  And mọi payment attempt đều gắn số tiền do hệ thống có thẩm quyền quyết định

Scenario: Webhook giả không được sửa trạng thái đơn hàng
  Given đơn hàng O đang chờ thanh toán
  And webhook có status = paid nhưng không vượt qua xác minh nguồn
  When endpoint webhook nhận request
  Then O không được chuyển sang trạng thái đã thanh toán
  And không có lệnh giao hàng được tạo

Scenario: Webhook hợp lệ phải khớp đúng giao dịch
  Given provider event có chữ ký hợp lệ cho payment P1
  And P1 không thuộc order O2 trong local mapping
  When event được xử lý
  Then O2 không bị cập nhật
  And hệ thống ghi nhận sự kiện để điều tra hoặc đối soát

Scenario: Retry không tạo thanh toán lặp
  Given lần gọi create payment cho attempt A đã timeout
  And provider có thể đã tạo payment intent
  When service retry hoặc đối soát attempt A
  Then service dùng khóa/định danh ổn định theo contract
  And không tạo yêu cầu thu tiền trùng ngoài ý muốn

Scenario: URL bên ngoài không được mở đường vào mạng nội bộ
  Given một tenant có thể đăng ký callback URL
  When họ cung cấp đích bị cấm theo egress policy
  Then hệ thống không gửi dữ liệu hoặc credential tới đích đó
  And không có kết nối ngoài quyền được phép

Scenario: Provider lỗi không làm hệ thống fail open
  Given provider hoặc policy kiểm chứng không phản hồi
  When user cố hoàn tất một thao tác cần xác minh từ provider
  Then hệ thống không tự ghi trạng thái thành công
  And trạng thái không xác định được ghi nhận để retry/đối soát an toàn
```

**Kiểm thử phải xác minh side effect**, không chỉ HTTP status. Ví dụ handler trả `401` nhưng đã cập nhật order trước khi kiểm tra chữ ký thì vẫn thất bại. Tương tự, ứng dụng trả `500` nhưng đã gửi token ra URL do user kiểm soát thì quyền đã bị vi phạm.

## 21. Vận hành, giám sát và ứng phó sự cố

Tại third-party boundary, sự cố thường khó điều tra vì dữ liệu nằm ở **hai hệ thống** với cách đặt ID và đồng hồ khác nhau. Nên chuẩn bị từ trước:

- Correlation ID liên kết local order, payment attempt, provider account, provider intent, event và job.
- Log quyết định authn/authz, trạng thái adapter, lỗi schema, idempotency và số lần retry.
- Không ghi access token, private key, chữ ký webhook dạng bí mật hoặc raw PII không cần thiết.
- Dashboard theo tỷ lệ lỗi 4xx/5xx, latency, timeout, retry, queue depth, chênh lệch trạng thái và số event không xác minh được.
- Cảnh báo khi một account gửi lưu lượng vượt baseline, nhiều signature invalid, event lặp hoặc thanh toán không đối soát.
- Runbook thu hồi/luân phiên key, tạm dừng tích hợp, chặn egress, thay provider account hoặc giảm chức năng an toàn.
- Phân định chủ sở hữu giữa đội sản phẩm, security, vận hành và đầu mối nhà cung cấp.
- Kiểm soát quyền người có thể xem payload, export report hoặc thay đổi adapter config trong lúc điều tra.

**Một đối tác uy tín vẫn có thể gặp outage hoặc thay đổi contract.** Ngoài an toàn khi tích hợp, cần xem xét khả năng rút khỏi đối tác (*exit plan*), chuyển dữ liệu theo scope, xóa dữ liệu đã sao chép, xử lý webhook cũ và thu hồi credential.

## 22. Những ngộ nhận thường gặp

**“HTTPS là đã tin được đối tác.”** TLS bảo vệ kênh và xác thực endpoint theo cấu hình; nó không chứng minh payload hợp lệ với quyền và trạng thái nghiệp vụ nội bộ.

**“Webhook có chữ ký đúng thì cứ cập nhật DB.”** Chữ ký xác minh nguồn/tính toàn vẹn theo contract. Vẫn phải kiểm tra payment mapping, tenant, amount/currency, state transition và idempotency.

**“API key của đối tác là bí mật nên có thể dùng chung mọi chức năng.”** Key càng rộng càng tăng blast radius. Dùng scope tối thiểu, phân môi trường và quyền quản lý rõ ràng.

**“Provider response đã parse JSON thành công thì an toàn.”** Schema không thay semantic validation, binding object, output encoding và giới hạn kích thước.

**“Chỉ có một tenant dùng chung provider account nên không cần tenant scope.”** Hệ thống có thể mở rộng hoặc kết nối nhầm cấu hình; bất biến cô lập dữ liệu cần được bảo vệ ngay từ đầu.

**“Timeout nghĩa là đối tác chưa thực hiện giao dịch.”** Kết quả có thể không xác định. Retry bằng key mới có thể tạo trùng; cần idempotency/đối soát.

**“Webhook đến sau cùng luôn đúng nhất.”** Event có thể tới sai thứ tự hoặc mô tả những loại trạng thái khác nhau. Domain state machine và provider contract quyết định cách áp dụng.

**“Đối tác là bên được ký hợp đồng nên dữ liệu họ trả không cần validate.”** Sai sót vận hành, lỗ hổng, lỗi mapping hoặc event từ tài khoản khác vẫn có thể xảy ra; boundary cần kiểm chứng độc lập.

**“URL callback của user đã đăng nhập nên có thể gọi tùy ý.”** Server vẫn có nguy cơ SSRF hoặc lộ dữ liệu; phải hạn chế đích và dữ liệu dù user có quyền đăng ký callback.

**“Tắt TLS verification để sửa lỗi production là chấp nhận được.”** Làm vậy phá vỡ giả định về endpoint identity; cần khắc phục cấu hình/certificate đúng.

**“SDK chuẩn bảo đảm ứng dụng an toàn.”** SDK chỉ xử lý một phần giao thức; ứng dụng vẫn phải kiểm tra quyền nghiệp vụ, hạn chế credential và quản lý dữ liệu.

**“Khi bên thứ ba lỗi, dùng quyền admin nội bộ để hoàn tất tác vụ.”** Đây là fail-open/privilege escalation nguy hiểm. Cần trạng thái chờ, retry, manual review và cơ chế break-glass có kiểm soát theo nghiệp vụ.

## 23. Bài tập tình huống

### Tình huống A — Webhook giả thanh toán

Một ứng dụng nhận `POST /payment/callback`, chỉ kiểm tra field `merchantId` rồi đánh dấu đơn hàng theo `orderId`. Đường dẫn callback công khai.

*Yêu cầu:* xác định những dữ liệu không đáng tin, những bước chứng thực và ràng buộc giao dịch cần thiết. Làm thế nào để test rằng không có side effect khi chữ ký sai?

### Tình huống B — Provider trả dữ liệu của tenant khác

Adapter dùng chung một provider account để đồng bộ nhiều tenant. Một response chứa `externalCustomerId` đã tồn tại trong tenant B nhưng request hiện tại thuộc tenant A.

*Yêu cầu:* thiết kế composite mapping theo provider account/tenant/customer, cách cache scope và cơ chế từ chối dữ liệu không khớp.

### Tình huống C — Timeout trong lệnh hoàn tiền

Service gọi refund, provider trả timeout. Worker retry bằng request mới, dùng idempotency key mới, và khách hàng nhận hai khoản hoàn.

*Yêu cầu:* xác định điểm mất tính nhất quán, thiết kế bản ghi refund attempt, key ổn định, đối soát và xử lý side effect không thể đảo ngược.

### Tình huống D — Tải file từ một URL do user cung cấp

Một API “nhập tài liệu từ URL” chạy bằng service account có quyền truy cập metadata cloud và mạng nội bộ.

*Yêu cầu:* nhận diện SSRF, đề xuất giới hạn host/scheme/DNS/redirect/egress, quyền workload và sandbox xử lý file.

### Tình huống E — OAuth scope quá rộng

Một service dùng token có quyền `customers.read`, `customers.write`, `payments.refund` dù chỉ cần đọc lịch giao hàng.

*Yêu cầu:* thiết kế lại scope, audience, credential riêng theo chức năng, phương án thu hồi và kiểm thử đường vượt quyền.

### Tình huống F — Đối tác gửi event trùng và sai thứ tự

Provider gửi `payment.succeeded` hai lần rồi một event `payment.failed` của trạng thái trước đó.

*Yêu cầu:* xây state machine, inbox event, quy tắc dedup và khi nào phải đối soát thay vì ghi đè theo event đến cuối.

### Tình huống G — SDK mới yêu cầu thêm telemetry

Bản SDK mới thu thập request body để hỗ trợ chẩn đoán và gửi đến một endpoint của nhà cung cấp.

*Yêu cầu:* đánh giá lại data contract, trường PII, mục đích, retention, quyền egress và rủi ro SDK chạy chung process có secret rộng.

### Tình huống H — Provider outage trong giờ cao điểm

Cổng thanh toán không phản hồi trong 15 phút. Nhóm sản phẩm đề xuất mọi đơn hàng trong khoảng đó được tự coi là thanh toán thành công để trải nghiệm không gián đoạn.

*Yêu cầu:* giải thích vì sao đây là fail-open và đề xuất hành vi giảm chức năng an toàn, trạng thái chờ, retry/đối soát và truyền thông với người dùng.

## 24. Checklist review third-party boundary trước triển khai

1. Đã xác định **mọi chiều giao tiếp** (outbound, inbound webhook, callback, OAuth redirect, file transfer) chưa?
2. Mỗi ranh giới đã có sơ đồ dữ liệu, danh tính, hành động, tài nguyên và owner chưa?
3. Client có thể tự định nghĩa `tenantId`, `amount`, `role`, destination hay trạng thái nghiệp vụ không?
4. Đã có **object-level authorization** cho thao tác tạo giao dịch, xuất dữ liệu, hoàn tiền hoặc cấp quyền chưa?
5. Đã phân định **nguồn sự thật có thẩm quyền** cho từng trường local/provider chưa?
6. Outbound credential có scope, audience, environment và quyền tối thiểu không?
7. Host/URL/redirect/DNS và egress có được kiểm soát để ngăn SSRF hoặc rò credential không?
8. TLS/certificate/mTLS hoặc kênh bảo vệ có được cấu hình đúng, không bị tắt khi gặp lỗi không?
9. Response có giới hạn kích thước, schema, semantic validation và binding đúng local object không?
10. Webhook có chứng thực nguồn/tính toàn vẹn theo **đúng contract đối tác**, kiểm soát replay và validate event không?
11. Mapping provider account/intent/event → local tenant/order có ngăn lẫn tài nguyên không?
12. Có state machine, idempotency và chiến lược xử lý event trùng/sai thứ tự không?
13. Timeout sau side effect có được xử lý bằng đối soát/key ổn định thay vì retry mù không?
14. Queue, worker, DLQ, CLI và admin tool có đường bypass authorization thường ngày không?
15. File/bucket/cache/CDN/log có chứa kết quả hoặc PII từ đối tác, và quyền truy cập có phù hợp không?
16. Dữ liệu gửi cho đối tác có được tối thiểu hóa, phân loại và gắn mục đích/retention/điều kiện xử lý không?
17. SDK/dependency đối tác chạy với những quyền runtime nào; có thể giảm blast radius không?
18. Khi partner, policy hoặc secret service không phản hồi, hệ thống có **không tự cấp quyền hoặc đánh dấu thành công** không?
19. Có test negative về webhook giả, amount sai, tenant sai, token lộ, SSRF, dữ liệu response độc hại, replay và timeout không?
20. Test có xác minh **không xảy ra side effect trái phép** thay vì chỉ status HTTP không?
21. Audit có đủ correlation ID giữa request, attempt, provider, event, worker và kết quả mà không lộ secret không?
22. Có runbook rotation/revoke, incident response, provider outage, reconciliation và ngừng hợp tác không?
23. Các quyết định được ghi trong ADR, nêu rõ trade-off, rủi ro còn lại và điều kiện chấp nhận chưa?

## Ghi nhớ

- **Third-party integration là trust boundary theo cả hai chiều**, dù kết nối dùng HTTPS hoặc đối tác đã được ký hợp đồng.
- **Authentication khác authorization và business validation**: chữ ký webhook hợp lệ không tự cho phép sửa một đơn hàng bất kỳ.
- **Outbound:** chỉ gửi dữ liệu cần thiết, đến đích được cấu hình, bằng credential có scope tối thiểu; kiểm tra response và giới hạn egress.
- **Inbound:** chứng thực sự kiện, chống replay, mapping đúng provider/account/tenant, kiểm tra số tiền/trạng thái và xử lý idempotent.
- **Lỗi/timeout:** giữ trạng thái không xác định, retry có giới hạn và đối soát; không tự suy ra thành công hay cấp thêm quyền.
- **Phòng vệ chiều sâu:** domain policy, dữ liệu, worker, secret/IAM, lưu trữ và control plane đều phải hỗ trợ ranh giới, không tạo đường bypass.

Khi đánh giá một tích hợp, hãy hỏi: **“Nếu ngày mai đối tác trả một phản hồi sai, gửi cùng webhook nhiều lần, bị lộ một key hoặc chuyển giao kết quả của tenant khác, những kiểm soát độc lập nào vẫn ngăn dữ liệu và hành động vượt phạm vi được phép?”** Chỉ khi có thể chỉ ra **điểm thực thi, hợp đồng và test âm tính cụ thể**, ranh giới giữa service và third party mới được thiết kế đủ rõ.
