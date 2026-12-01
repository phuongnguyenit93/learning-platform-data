# Xác thực webhook và kiểm soát nguồn gửi hợp lệ

Webhook cho phép một hệ thống gửi sự kiện tới endpoint của hệ thống khác khi có thay đổi xảy ra. Cơ chế này thuận tiện cho tích hợp thanh toán, quản lý đơn hàng, triển khai phần mềm và thông báo vận hành. Nhưng endpoint webhook thường có thể truy cập từ Internet. Nếu hệ thống nhận không xác minh người gửi và nội dung, kẻ tấn công có thể giả mạo sự kiện, phát lại một yêu cầu hợp lệ, thay đổi payload hoặc làm ngập endpoint bằng traffic không mong muốn.

Trong **DEVOPS_ALERTING_STRATEGY**, webhook có thể nối Alertmanager, Grafana, nền tảng ticket, chat, hệ thống on-call hoặc dịch vụ nội bộ. Một thông báo giả mạo có thể tạo incident không có thật, làm đội trực mất thời gian hoặc kích hoạt hành động nguy hiểm. Vì vậy, xác thực webhook là một phần của độ tin cậy và quản trị cảnh báo.

Bài học này trình bày cách xác minh chữ ký, kiểm tra độ mới của request, chống replay, giới hạn nguồn gửi, quản lý secret và kiểm thử toàn bộ đường nhận webhook. Các ví dụ là mẫu thiết kế; luôn ưu tiên tài liệu giao thức chính thức của nhà cung cấp đang tích hợp.

## 1. Mục tiêu bảo mật của endpoint webhook

Một endpoint nhận webhook cần trả lời được năm câu hỏi:

1. **Authenticity:** request có thực sự được tạo bởi nhà cung cấp hoặc hệ thống đã đăng ký không?
2. **Integrity:** body có bị thay đổi trên đường truyền hoặc trước khi xác minh không?
3. **Freshness:** request có được tạo gần thời điểm nhận, hay là một thông điệp cũ bị phát lại?
4. **Authorization:** người gửi đã xác thực có được phép gửi loại sự kiện này tới tenant, dịch vụ hoặc hành động này không?
5. **Availability:** endpoint có chống được request quá lớn, flood, retry storm và các nguồn gửi không mong muốn không?

Một chữ ký hợp lệ chủ yếu chứng minh request được tạo bởi bên giữ khóa tương ứng và nội dung được ký không bị thay đổi. Nó không tự chứng minh sự kiện hợp lệ về nghiệp vụ, không ngăn người gửi hợp lệ gửi quá nhiều sự kiện và cũng không đảm bảo payload không chứa dữ liệu độc hại.

Do đó, xác thực phải đi cùng kiểm soát quyền, xác thực schema, giới hạn tài nguyên, chống phát lại và giám sát.

## 2. Phân biệt xác thực, toàn vẹn và cho phép hành động

Không nên gộp các bước bảo vệ thành một kiểm tra duy nhất:

| Lớp | Câu hỏi | Ví dụ kiểm soát |
|---|---|---|
| Xác thực transport | Kết nối có được mã hóa và tới đúng endpoint không? | HTTPS/TLS, chứng thư hợp lệ |
| Xác thực sender | Bên gửi có giữ credential đã đăng ký không? | HMAC signature, chữ ký bất đối xứng, mTLS hoặc token theo giao thức |
| Toàn vẹn nội dung | Body có đúng nội dung đã ký không? | Tính lại chữ ký trên raw bytes |
| Freshness và replay | Request có nằm trong thời hạn chấp nhận và chưa được xử lý không? | Timestamp, nonce hoặc delivery ID, deduplication |
| Authorization | Sender/tenant có được gửi event type này không? | Mapping endpoint, key ID, tenant và allowlist event |
| Validation | Payload có đúng schema và quy tắc nghiệp vụ không? | JSON schema, type checks, domain validation |
| Abuse protection | Request có nằm trong giới hạn tài nguyên và tần suất không? | Rate limit, body size cap, concurrency limit |

Một request đi qua TLS vẫn có thể đến từ người gửi không được phép. Một request có IP thuộc dải nhà cung cấp vẫn có thể mang payload sai. Một HMAC đúng vẫn có thể là request hợp lệ đã bị phát lại. Mỗi lớp xử lý một loại rủi ro khác nhau.

## 3. Chọn cơ chế xác thực theo giao thức nhà cung cấp

Không có một header hoặc định dạng chữ ký chung cho tất cả webhook. Nhà cung cấp có thể sử dụng:

- **HMAC:** hai bên chia sẻ secret; sender ký nội dung và receiver tính lại chữ ký.
- **Chữ ký bất đối xứng:** sender ký bằng private key; receiver xác minh bằng public key đã tin cậy.
- **mTLS:** hai bên xác thực chứng thư trong quá trình thiết lập kết nối TLS.
- **Token hoặc JWT:** receiver kiểm tra issuer, audience, thời hạn, key ID và chữ ký theo quy định.
- **Kết hợp nhiều lớp:** ví dụ HMAC signature cùng timestamp và giới hạn IP nguồn.

Trước khi triển khai, ghi lại các thuộc tính trong tài liệu webhook:

- Tên header chữ ký và phiên bản thuật toán.
- Thành phần chính xác được ký: raw body, timestamp, method, path hay chuỗi canonical.
- Cách mã hóa chữ ký: hex, Base64 hoặc định dạng khác.
- Timestamp và delivery ID được truyền ở đâu.
- Thời hạn request được chấp nhận.
- Cách nhà cung cấp xử lý retry và thay đổi timestamp giữa các lần giao.
- Cách xoay khóa và thời gian hai khóa cùng hợp lệ.
- Mã HTTP và thời điểm retry khi receiver trả lỗi.

Không tự suy ra cách ký từ tên header. Nếu nhà cung cấp ký chuỗi canonical đặc biệt, thứ tự field hoặc một phiên bản payload cụ thể, receiver phải làm đúng quy tắc đó.

## 4. HMAC: xác minh chữ ký trên raw request body

HMAC dùng một secret chung để tạo mã xác thực thông điệp. Với HMAC-SHA256, sender và receiver cùng tính:

\[
signature = HMAC_{SHA256}(secret, signed\_message)
\]

Receiver tính lại chữ ký từ dữ liệu nhận được rồi so sánh với chữ ký trong header. Nếu hai giá trị khớp, request có bằng chứng được tạo bởi bên giữ secret và phần nội dung được ký không bị thay đổi.

### Vì sao phải dùng raw body?

JSON có thể biểu diễn cùng dữ liệu bằng nhiều chuỗi byte khác nhau:

- Khoảng trắng có thể khác.
- Thứ tự field có thể khác.
- Unicode có thể được escape hoặc gửi trực tiếp.
- Số có thể có cách biểu diễn khác nhau.
- Parser có thể chuẩn hóa giá trị khi đọc rồi serialize lại.

Nếu sender ký byte gốc nhưng receiver parse JSON rồi serialize lại trước khi tính HMAC, hai bên có thể tạo chữ ký khác nhau dù dữ liệu nhìn có vẻ giống nhau. Nguy hiểm hơn, nếu receiver xác minh một cách biểu diễn rồi xử lý một cách biểu diễn khác, có thể xuất hiện lỗi xác thực.

Quy tắc an toàn: giữ raw bytes của request body, xác minh chữ ký trên đúng byte và đúng chuỗi canonical mà nhà cung cấp quy định, sau đó mới parse payload.

### Quy trình HMAC cơ bản

1. Chỉ nhận kết nối HTTPS.
2. Kiểm tra method, path và giới hạn kích thước body.
3. Đọc raw body mà không thay đổi byte.
4. Lấy đúng signature header, timestamp và key identifier theo giao thức.
5. Kiểm tra định dạng header và timestamp.
6. Tạo lại signed message theo tài liệu nhà cung cấp.
7. Tính HMAC bằng secret đang hợp lệ.
8. So sánh bằng hàm constant-time.
9. Kiểm tra delivery ID hoặc nonce để chống replay.
10. Parse JSON và validate schema sau khi xác thực thành công.
11. Kiểm tra quyền của sender đối với tenant và event type.
12. Ghi nhận an toàn, enqueue công việc và phản hồi theo hợp đồng retry.

### Ví dụ Node.js minh họa

Ví dụ dưới đây giả định giao thức đã định nghĩa chữ ký là HMAC-SHA256 của chuỗi timestamp, dấu chấm và raw body; header chứa dạng v1= theo sau là 64 ký tự hex. Đây chỉ là ví dụ để minh họa nguyên tắc. Hãy thay tên header, canonical message, encoding và timestamp window bằng đúng tài liệu nhà cung cấp.

~~~javascript
import { createHmac, timingSafeEqual } from "node:crypto";

function verifyWebhookSignature({
  rawBody,
  signatureHeader,
  timestampHeader,
  secret,
  nowSeconds = Math.floor(Date.now() / 1000),
}) {
  if (!Buffer.isBuffer(rawBody)) return false;
  if (typeof timestampHeader !== "string") return false;
  if (typeof signatureHeader !== "string") return false;
  if (!/^\d{10}$/.test(timestampHeader)) return false;

  const timestamp = Number(timestampHeader);
  if (!Number.isSafeInteger(timestamp)) return false;

  const allowedSkewSeconds = 300;
  if (Math.abs(nowSeconds - timestamp) > allowedSkewSeconds) {
    return false;
  }

  const match = /^v1=([a-f0-9]{64})$/i.exec(signatureHeader);
  if (!match) return false;

  const expected = createHmac("sha256", secret)
    .update(timestampHeader, "utf8")
    .update(".", "utf8")
    .update(rawBody)
    .digest();

  const received = Buffer.from(match[1], "hex");
  if (received.length !== expected.length) return false;

  return timingSafeEqual(received, expected);
}
~~~

Các điểm quan trọng:

- Dùng rawBody dạng Buffer; không dùng object JSON đã parse.
- Kiểm tra định dạng chữ ký trước khi chuyển sang Buffer.
- Kiểm tra timestamp theo thời hạn đã thống nhất.
- Dùng constant-time comparison như timingSafeEqual thay cho so sánh chuỗi thông thường.
- Không ghi secret, raw signature hoặc payload nhạy cảm vào log.
- Không tự thay đổi canonical message theo ý muốn; sender và receiver phải ký cùng một chuỗi byte.

Nếu nhà cung cấp gửi nhiều chữ ký hoặc nhiều phiên bản header, parser phải xử lý chính xác định dạng đó. Không lấy tùy tiện giá trị đầu tiên hoặc bỏ qua chữ ký không hiểu.

## 5. Chữ ký bất đối xứng, JWT và mTLS

HMAC phù hợp khi hai bên có thể chia sẻ và bảo vệ secret. Với nhiều receiver hoặc yêu cầu phân phối khóa, chữ ký bất đối xứng có thể giảm số nơi cần giữ private key: sender giữ private key, receiver chỉ cần public key.

Khi xác minh chữ ký bất đối xứng:

- Chọn thuật toán theo allowlist đã cấu hình; không tin thuật toán do payload tự khai báo.
- Xác minh bằng public key được phân phối qua kênh tin cậy.
- Kiểm tra key ID và thời hạn chứng thư.
- Xác minh đúng bytes hoặc canonical representation.
- Có quy trình cập nhật, thu hồi và xoay public key.

Với JWT, không chỉ decode token rồi tin claims. Phải xác minh chữ ký và kiểm tra các claim cần thiết như issuer, audience, expiration, not-before, subject và key ID. Không chấp nhận thuật toán none hoặc thuật toán ngoài policy.

mTLS xác thực client certificate tại lớp TLS. Cần kiểm tra chain, issuer, thời hạn, SAN hoặc danh tính certificate theo policy. mTLS không thay thế authorization của event type hoặc tenant; một certificate hợp lệ vẫn chỉ được thực hiện các hành động đã cấp.

## 6. Timestamp và chống replay attack

Một chữ ký hợp lệ có thể bị kẻ tấn công ghi lại rồi gửi lần nữa. Nếu endpoint chỉ kiểm tra HMAC, request cũ vẫn vượt qua xác thực.

### Timestamp freshness window

Sender thường đưa timestamp vào chuỗi được ký. Receiver chấp nhận khi thời điểm gửi nằm trong một cửa sổ cho phép:

\[
|now - timestamp| \leq allowed\_skew
\]

Ví dụ cho phép sai lệch tối đa 5 phút. Cửa sổ thực tế phụ thuộc đồng hồ, độ trễ mạng và chính sách retry của nhà cung cấp. Cửa sổ quá rộng tăng cơ hội replay; cửa sổ quá hẹp có thể từ chối request hợp lệ khi hệ thống bị trễ.

Timestamp phải được bảo vệ bởi chữ ký. Nếu timestamp nằm ngoài chữ ký, kẻ tấn công có thể sửa timestamp để kéo dài thời hạn request.

Đồng hồ của receiver cần đồng bộ bằng NTP hoặc dịch vụ thời gian tin cậy. Giám sát clock drift vì đồng hồ lệch có thể làm mọi webhook bị từ chối hoặc làm rộng cửa sổ replay ngoài dự kiến.

### Delivery ID, nonce và idempotency

Timestamp chỉ giới hạn thời gian replay; nó không ngăn cùng một request được gửi nhiều lần trong cửa sổ hợp lệ. Cần một định danh duy nhất:

- Provider delivery ID.
- Event ID.
- Nonce được sender tạo và ký.
- Khóa idempotency có phạm vi tenant và event.

Lưu định danh đã xử lý trong kho dữ liệu có unique constraint hoặc cơ chế atomic insert. Ví dụ khóa có thể là provider + endpoint/tenant + delivery ID. Khi cùng ID xuất hiện lần nữa, không thực hiện side effect lần thứ hai.

Không dùng timestamp đơn lẻ làm idempotency key vì nhiều event có thể được tạo cùng giây. Không chỉ dùng hash body nếu hai event hợp lệ có payload giống nhau nhưng mang ý nghĩa riêng.

### Ví dụ kiểm tra duplicate

~~~sql
CREATE TABLE received_webhooks (
  provider TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  delivery_id TEXT NOT NULL,
  received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  status TEXT NOT NULL,
  PRIMARY KEY (provider, tenant_id, delivery_id)
);
~~~

Khi nhận event, ứng dụng thực hiện insert có xử lý conflict một cách atomic. Nếu khóa đã tồn tại, trả phản hồi theo hợp đồng retry của nhà cung cấp và không lặp lại side effect. Cần xác định retention cho delivery ID dài hơn thời hạn replay và retry có thể xảy ra.

## 7. Kiểm soát nguồn gửi hợp lệ bằng nhiều lớp

Kiểm soát nguồn gửi có thể dùng nhiều tín hiệu:

- Secret hoặc public key riêng cho từng provider/integration.
- Key ID gắn với tenant, endpoint hoặc môi trường.
- IP allowlist dựa trên dải IP chính thức của nhà cung cấp.
- mTLS client certificate nếu hai bên hỗ trợ.
- Endpoint riêng cho từng integration hoặc tenant.
- Authorization cho event type và tài nguyên đích.
- Rate limit và giới hạn kích thước request.

### IP allowlist là lớp phòng thủ bổ sung

IP allowlist giúp giảm traffic không mong muốn và thu hẹp bề mặt tấn công. Tuy nhiên, nó không thay thế chữ ký:

- Dải IP của nhà cung cấp có thể thay đổi.
- Nhiều khách hàng có thể dùng chung hạ tầng gửi.
- Proxy, CDN hoặc NAT có thể làm source IP quan sát được khác IP gốc.
- Kẻ tấn công có thể khai thác hệ thống trung gian hoặc nguồn đã bị xâm nhập.
- Một IP hợp lệ không chứng minh body không bị thay đổi.

Chỉ lấy IP nguồn từ kết nối TCP hoặc header do reverse proxy tin cậy ghi đè. Không tin X-Forwarded-For do client tự gửi nếu request có thể bỏ qua proxy hoặc proxy không xóa giá trị cũ.

Nếu dùng IP allowlist:

1. Lấy CIDR từ tài liệu hoặc API chính thức của nhà cung cấp.
2. Xác minh chữ ký độc lập với IP.
3. Cập nhật danh sách theo quy trình có kiểm soát và cảnh báo khi thay đổi.
4. Duy trì nhiều dải trong thời gian chuyển đổi nếu nhà cung cấp yêu cầu.
5. Có phương án xử lý khi nhà cung cấp đổi IP ngoài lịch.
6. Không tự động tin một dải IP chỉ vì nó xuất hiện trong log.

### Endpoint và credential theo từng integration

Tránh dùng một secret toàn cục cho mọi provider và mọi tenant. Credential riêng giúp giới hạn phạm vi nếu một integration bị lộ.

Có thể ánh xạ key ID tới:

- Provider hoặc hệ thống gửi.
- Tenant hoặc account.
- Environment production/staging.
- Danh sách event type được phép.
- Public key/secret version.
- Trạng thái active, retiring hoặc revoked.

Không cho payload tự chọn tenant hoặc endpoint đích mà không kiểm tra mapping từ credential đã xác thực. Nếu không, một sender hợp lệ có thể cố gửi event vào tenant khác.

## 8. Quản lý secret và xoay khóa

Webhook secret là credential. Nếu bị lộ, kẻ tấn công có thể tạo chữ ký hợp lệ cho payload giả.

Quy tắc bảo vệ:

- Sinh secret ngẫu nhiên đủ entropy bằng công cụ mật mã an toàn.
- Lưu trong secret manager hoặc KMS, giới hạn người và workload được đọc.
- Không commit secret vào source code, file cấu hình, image hoặc log.
- Dùng secret khác nhau cho production, staging và từng integration.
- Không gửi secret qua ticket, chat hoặc email không được bảo vệ.
- Theo dõi quyền truy cập và sự kiện đọc secret.
- Có quy trình thu hồi khẩn cấp khi nghi ngờ lộ khóa.

### Xoay khóa có thời gian chồng lấn

Một quy trình xoay khóa không làm gián đoạn webhook có thể gồm:

1. Tạo secret mới hoặc public key mới.
2. Cấu hình receiver chấp nhận key ID mới và key cũ trong thời gian chuyển tiếp.
3. Cập nhật sender để bắt đầu ký bằng khóa mới.
4. Theo dõi tỷ lệ request theo key ID và xác nhận sender đã chuyển đổi.
5. Chờ hết thời gian retry/replay hợp lệ của nhà cung cấp.
6. Thu hồi khóa cũ.
7. Xác minh request dùng khóa cũ bị từ chối và alert vận hành hoạt động.

Nếu khóa cũ bị lộ, không nên kéo dài overlap theo quy trình thông thường. Thu hồi nhanh, chấp nhận gián đoạn có kiểm soát nếu cần và phối hợp nhà cung cấp phát hành credential mới.

## 9. Validate payload sau khi xác thực

Chữ ký hợp lệ không có nghĩa payload an toàn hoặc event được phép thực hiện. Sau khi xác minh chữ ký và chống replay, tiếp tục:

- Parse đúng content type và encoding.
- Giới hạn kích thước body trước khi parse.
- Validate schema, kiểu dữ liệu, field bắt buộc và độ dài.
- Allowlist event type và phiên bản schema.
- Kiểm tra tenant, resource ID và trạng thái nghiệp vụ.
- Không thực thi lệnh hoặc truy vấn bằng cách nối trực tiếp dữ liệu payload.
- Không tải URL tùy ý từ payload nếu không có kiểm soát SSRF.
- Không tin tên file, MIME type hoặc đường dẫn do sender cung cấp.
- Kiểm tra event có được phép gây side effect hay chỉ được ghi nhận.

Ví dụ, webhook thanh toán có thể có chữ ký hợp lệ nhưng event type là refund, trong khi endpoint chỉ được phép xử lý payment.succeeded. Receiver phải từ chối hoặc cách ly event ngoài allowlist thay vì chỉ dựa vào HMAC.

### Không dùng payload để tự chọn quyền

Các trường như role, admin, tenant_id hoặc target URL không được xem là bằng chứng quyền. Quyền phải đến từ credential đã xác thực và policy phía server. Payload chỉ cung cấp dữ liệu sự kiện trong phạm vi đã được cho phép.

## 10. Xử lý request và phản hồi HTTP an toàn

Webhook sender thường retry nếu không nhận được phản hồi thành công. Receiver cần phân biệt:

| Trường hợp | Hành vi receiver | Lưu ý |
|---|---|---|
| Chữ ký sai hoặc thiếu | Từ chối xác thực | Không thực hiện side effect; phản hồi theo contract provider |
| Timestamp quá cũ hoặc quá xa tương lai | Từ chối freshness | Ghi nhận lý do tổng quát, không tiết lộ chi tiết nhạy cảm |
| Delivery ID đã xử lý | Không xử lý lại | Có thể trả 2xx để dừng retry nếu provider contract cho phép |
| Payload sai schema | Từ chối hoặc đưa quarantine | Chọn status code theo retry policy để tránh retry vô hạn |
| Rate limit | Trả 429 nếu phù hợp | Dùng Retry-After khi provider hỗ trợ |
| Body quá lớn | Từ chối sớm | Giới hạn trước parse để bảo vệ memory/CPU |
| Hệ thống tạm thời quá tải | Trả lỗi retryable theo contract | Backoff, queue và giới hạn retry |
| Event được xác thực và lưu bền vững | Trả 2xx | Xử lý bất đồng bộ sau khi durable acceptance |

Không trả 2xx trước khi event đã được ghi bền vững hoặc đưa vào queue có bảo đảm. Nếu process chết ngay sau phản hồi nhưng trước khi lưu event, sender có thể ngừng retry và sự kiện bị mất.

Ngược lại, không giữ kết nối webhook mở để chờ toàn bộ workflow dài. Hãy xác thực, chống replay, lưu event bền vững, sau đó trả phản hồi nhanh theo hợp đồng. Worker xử lý nghiệp vụ bất đồng bộ và có retry riêng.

Status code cụ thể và việc sender retry với 4xx/5xx khác nhau theo nhà cung cấp. Phải xác minh tài liệu integration thay vì giả định mọi provider đều retry giống nhau.

## 11. Giới hạn tài nguyên và chống abuse

Ngay cả request hợp lệ cũng có thể tạo tải lớn. Bảo vệ endpoint bằng:

- Body size limit ở reverse proxy và application.
- Read timeout, connection timeout và giới hạn concurrency.
- Rate limit theo provider, credential, tenant và endpoint.
- Giới hạn số event pending trong queue.
- Giới hạn số lần retry và thời gian backoff.
- Kiểm soát decompression để tránh payload nén gây tiêu thụ tài nguyên lớn.
- Schema validation có giới hạn độ sâu, số phần tử và độ dài chuỗi.
- WAF hoặc network policy khi phù hợp.

Rate limit nên tính tới burst hợp lệ và retry storm. Nếu nhà cung cấp có quota chính thức, cấu hình giới hạn receiver thấp hơn hoặc bằng capacity thực tế và có cơ chế mở rộng được kiểm soát.

Không dùng IP làm khóa rate limit duy nhất nếu nhiều khách hàng dùng chung NAT hoặc proxy. Credential, tenant và provider identity thường cho phân đoạn tốt hơn.

## 12. Log và audit mà không làm lộ bí mật

Log đủ để điều tra nhưng không lưu credential hoặc dữ liệu nhạy cảm. Các trường hữu ích:

- Provider hoặc integration ID.
- Key ID hoặc secret version, không phải secret.
- Delivery ID hoặc event ID.
- Event type và schema version.
- Kết quả signature verification: pass/fail.
- Kết quả freshness và duplicate check.
- Tenant đã được ánh xạ từ credential.
- HTTP response class và processing status.
- Thời gian nhận, enqueue và hoàn tất.
- Lý do từ chối ở dạng mã phân loại.

Tránh ghi:

- Secret, private key, bearer token.
- Giá trị chữ ký đầy đủ nếu không cần thiết.
- Cookie hoặc authorization header.
- Payload chứa dữ liệu cá nhân, thông tin thanh toán hoặc dữ liệu nhạy cảm.
- Body thô khi không có chính sách retention và masking phù hợp.

Nếu cần correlation, ghi delivery ID hoặc hash có kiểm soát thay vì ghi credential. Bảo vệ quyền đọc log và đặt retention theo yêu cầu điều tra, quyền riêng tư và chính sách tổ chức.

## 13. Quan sát sức khỏe của chính webhook receiver

Webhook receiver cũng cần được giám sát. Nếu endpoint từ chối tất cả request do secret hết hạn, hệ thống có thể mất sự kiện mà các service khác vẫn khỏe.

Các metric hữu ích:

- webhook_requests_total với labels provider và outcome.
- webhook_signature_verifications_total với labels provider và result.
- webhook_timestamp_rejections_total với labels provider và reason.
- webhook_duplicate_deliveries_total với label provider.
- webhook_payload_rejections_total với labels provider và reason.
- webhook_queue_depth với label provider.
- webhook_oldest_pending_age_seconds với label provider.
- webhook_processing_duration_seconds histogram.
- webhook_delivery_to_processing_seconds histogram.
- webhook_secret_version_active theo provider và key ID nếu không tạo cardinality quá cao.

Labels phải có cardinality kiểm soát. Không dùng delivery ID, request ID, user ID hoặc raw URL làm metric labels. Những ID riêng lẻ nên nằm trong log hoặc trace.

### PromQL ví dụ: tỷ lệ xác thực thất bại

~~~promql
sum by (provider) (
  rate(webhook_signature_verifications_total{result="fail"}[5m])
)
/
clamp_min(
  sum by (provider) (
    rate(webhook_signature_verifications_total[5m])
  ),
  1
)
~~~

Tỷ lệ cao có thể do tấn công, secret sai sau khi xoay khóa, sender cấu hình sai hoặc bug ở receiver. Alert cần mở runbook để phân loại, không tự kết luận mọi signature failure đều là tấn công.

### PromQL ví dụ: queue cũ nhất vượt deadline

~~~promql
webhook_oldest_pending_age_seconds > 120
~~~

Ngưỡng 120 giây chỉ là ví dụ. Chọn theo cam kết thời gian xử lý và khả năng retry. Queue depth thấp nhưng oldest age cao vẫn có thể biểu thị một event bị kẹt.

## 14. Kiểm thử bảo mật webhook

Kiểm thử cần bao phủ cả request hợp lệ, request giả mạo, request cũ, request trùng và lỗi vận hành.

### Kiểm thử chữ ký

- [ ] Chữ ký hợp lệ trên raw body được chấp nhận.
- [ ] Thay đổi một byte body làm xác minh thất bại.
- [ ] Chữ ký thiếu, sai định dạng hoặc sai độ dài bị từ chối.
- [ ] Chữ ký được tính bằng secret sai bị từ chối.
- [ ] JSON có khoảng trắng hoặc thứ tự field khác không làm receiver tự canonicalize sai.
- [ ] So sánh chữ ký dùng constant-time primitive.
- [ ] Header trùng hoặc mơ hồ được xử lý theo giao thức, không chọn tùy tiện.

### Kiểm thử freshness và replay

- [ ] Timestamp nằm trong cửa sổ được chấp nhận.
- [ ] Timestamp quá cũ bị từ chối.
- [ ] Timestamp quá xa trong tương lai bị từ chối.
- [ ] Đồng hồ lệch được phát hiện và cảnh báo.
- [ ] Delivery ID đã xử lý không tạo side effect lần thứ hai.
- [ ] Hai request trùng đến đồng thời vẫn chỉ được xử lý một lần nhờ atomic deduplication.
- [ ] Retry hợp lệ của provider không bị chặn nhầm ngoài chính sách.

### Kiểm thử nguồn gửi và authorization

- [ ] Credential của provider A không thể gửi vào tenant của provider B.
- [ ] Key ID không tồn tại hoặc đã thu hồi bị từ chối.
- [ ] Event type ngoài allowlist không kích hoạt hành động.
- [ ] IP ngoài allowlist bị xử lý theo policy mạng.
- [ ] IP hợp lệ nhưng chữ ký sai vẫn bị từ chối.
- [ ] Header proxy giả mạo không thể vượt kiểm soát nguồn.
- [ ] Certificate mTLS không hợp lệ bị từ chối nếu mTLS được sử dụng.

### Kiểm thử tải và xử lý

- [ ] Body vượt giới hạn bị từ chối trước khi parse.
- [ ] Payload lồng sâu hoặc quá nhiều phần tử không làm cạn tài nguyên.
- [ ] Rate limit hoạt động với burst và retry storm.
- [ ] Queue đầy không làm mất event đã trả 2xx.
- [ ] Worker lỗi có retry và dead-letter/quarantine theo policy.
- [ ] Event đã lưu bền vững được xử lý sau khi receiver restart.
- [ ] Log không chứa secret hoặc payload nhạy cảm.

## 15. Runbook khi webhook bị từ chối hoặc có dấu hiệu giả mạo

Khi alert báo signature failure tăng, delivery không đến hoặc queue bị kẹt:

1. Xác định provider, endpoint, tenant và khoảng thời gian ảnh hưởng.
2. Kiểm tra tỷ lệ signature pass/fail, timestamp rejection và duplicate.
3. Kiểm tra key ID, secret version và lịch xoay khóa gần nhất.
4. Đối chiếu IP nguồn với dải chính thức nếu integration dùng allowlist.
5. Kiểm tra TLS, certificate, reverse proxy và header forwarding.
6. Xác minh sender có retry hoặc thay đổi định dạng header hay không.
7. Kiểm tra queue depth, oldest age, worker health và dead-letter queue.
8. Xác định event nào đã được durable acceptance và event nào bị từ chối.
9. Nếu nghi ngờ lộ secret, thu hồi khóa và phát hành khóa mới theo quy trình incident.
10. Không tắt signature verification để khôi phục nhanh.
11. Replay event đã xác thực từ kho lưu trữ an toàn nếu cần; không replay request chưa xác minh.
12. Xác nhận consumer nhận đúng event và deduplication không gây mất hoặc lặp side effect.

Nếu cần tạm ngừng integration, vô hiệu hóa credential hoặc route cụ thể và thông báo owner. Tránh tắt toàn bộ webhook receiver khi chỉ một provider bị ảnh hưởng.

## 16. Kiến trúc tiếp nhận webhook khuyến nghị

Một luồng xử lý có thể mô tả như sau:

~~~text
Provider
   |
   | HTTPS request + signature + timestamp + delivery ID
   v
Edge / WAF
   |-- TLS, size limit, network policy, rate limit
   v
Webhook receiver
   |-- identify endpoint and key ID
   |-- verify signature over raw bytes
   |-- check timestamp and replay window
   |-- atomic deduplication
   |-- validate schema, event type and tenant authorization
   v
Durable inbox / queue
   |-- persist before returning success
   v
HTTP response to provider
   |
   v
Async worker
   |-- business processing
   |-- idempotent side effects
   |-- retry / quarantine
   v
Consumer system
~~~

Edge có thể giảm traffic không mong muốn nhưng receiver vẫn phải xác minh chữ ký. Durable inbox giúp tách thời gian phản hồi webhook khỏi thời gian xử lý nghiệp vụ. Atomic deduplication và idempotent worker giúp retry không tạo side effect lặp.

## 17. Ví dụ chính sách endpoint theo integration

Một cấu hình policy có thể mô tả rõ quyền và credential:

~~~yaml
webhook_integrations:
  - id: payment-provider-prod
    provider: payment-provider
    environment: production
    tenant: commerce
    auth:
      scheme: hmac-sha256
      key_id: payment-prod-v3
      secret_ref: secret-manager/webhooks/payment-prod-v3
      timestamp_header: X-Webhook-Timestamp
      signature_header: X-Webhook-Signature
      max_clock_skew_seconds: 300
    source_policy:
      ip_allowlist_ref: provider-official-cidrs
      require_https: true
    allowed_events:
      - payment.succeeded
      - payment.failed
    limits:
      max_body_bytes: 1048576
      requests_per_second: 50
    replay:
      delivery_id_header: X-Delivery-Id
      deduplication_ttl_hours: 72
~~~

Đây là cấu trúc minh họa, không phải schema chuẩn của Grafana hoặc một nhà cung cấp cụ thể. Secret phải được tham chiếu qua secret manager, không đặt giá trị bí mật trong YAML. Tên header, thuật toán, CIDR, giới hạn và TTL cần lấy từ tài liệu provider cùng yêu cầu vận hành.

## 18. Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách sửa |
|---|---|---|
| Chỉ kiểm tra source IP | Người gửi giả mạo hoặc nguồn hợp lệ bị xâm nhập vẫn có thể gửi | Xác minh chữ ký và authorization |
| Parse JSON rồi mới tính HMAC | Byte đã thay đổi so với nội dung sender ký | Xác minh raw body |
| So sánh chữ ký bằng string equality | Có thể rò rỉ thông tin timing | Dùng constant-time comparison |
| Không ký timestamp | Request cũ có thể bị replay | Xác minh timestamp nằm trong signed message |
| Chỉ kiểm tra timestamp | Cùng request vẫn có thể lặp trong cửa sổ | Deduplicate bằng delivery ID/nonce |
| Một secret cho mọi integration | Lộ một khóa ảnh hưởng nhiều hệ thống | Secret riêng theo provider, tenant và môi trường |
| Tin X-Forwarded-For do client gửi | Có thể giả mạo IP nguồn | Chỉ tin proxy được cấu hình tin cậy |
| Trả 2xx trước khi lưu bền vững | Event có thể mất khi receiver restart | Persist vào inbox/queue trước phản hồi |
| Xử lý nghiệp vụ đồng bộ quá lâu | Timeout và retry storm | Durable acceptance và async processing |
| Không giới hạn body hoặc concurrency | DoS và cạn tài nguyên | Size cap, timeout, rate/concurrency limit |
| Tin payload đã ký là hợp lệ nghiệp vụ | Có thể kích hoạt event type hoặc tenant không được phép | Schema validation và authorization riêng |
| Ghi toàn bộ request vào log | Rò rỉ secret và dữ liệu cá nhân | Log metadata đã lọc và mã phân loại |

## 19. Checklist triển khai

### Xác thực và toàn vẹn

- [ ] Endpoint chỉ nhận HTTPS.
- [ ] Cơ chế xác thực đúng tài liệu nhà cung cấp.
- [ ] Chữ ký được tính trên raw bytes/canonical message chính xác.
- [ ] Thuật toán và encoding được allowlist.
- [ ] Chữ ký được so sánh bằng constant-time primitive.
- [ ] Credential riêng theo integration và environment.

### Freshness và nguồn gửi

- [ ] Timestamp nằm trong signed message và có freshness window.
- [ ] Clock synchronization được giám sát.
- [ ] Delivery ID/nonce được deduplicate atomic.
- [ ] IP allowlist lấy từ nguồn chính thức và có quy trình cập nhật.
- [ ] Header proxy chỉ được tin khi do proxy tin cậy ghi đè.
- [ ] Key ID được ánh xạ tới tenant, environment và event permissions.

### Xử lý và vận hành

- [ ] Payload được validate sau khi xác thực.
- [ ] Có body size, timeout, rate và concurrency limit.
- [ ] Event được lưu bền vững trước khi trả success.
- [ ] Worker xử lý idempotent và có retry/quarantine.
- [ ] Secret được lưu trong secret manager và có quy trình rotation/revocation.
- [ ] Log không chứa credential hoặc dữ liệu nhạy cảm.
- [ ] Có metric, dashboard, alert và runbook cho receiver.
- [ ] Có kiểm thử chữ ký sai, replay, duplicate, key rotation và overload.

## 20. Bài tập tự kiểm tra

Một hệ thống nhận webhook thanh toán. Request chứa raw JSON body, timestamp header, signature header và delivery ID. Receiver xác minh HMAC thành công nhưng phát hiện delivery ID đã được xử lý cách đây 30 giây. Cùng lúc, IP nguồn thuộc dải chính thức của provider.

**Câu hỏi 1:** Có nên xử lý thanh toán lần nữa vì chữ ký và IP đều hợp lệ không?

**Đáp án gợi ý:** Không. Chữ ký chứng minh request được tạo bởi bên giữ secret; IP chỉ là lớp bổ sung. Delivery ID đã xử lý phải được deduplicate để tránh side effect lặp.

**Câu hỏi 2:** Nếu JSON parse thành object rồi serialize lại trước khi xác minh HMAC, điều gì có thể xảy ra?

**Đáp án gợi ý:** Khoảng trắng, thứ tự field hoặc cách biểu diễn Unicode có thể thay đổi byte. Chữ ký cần được xác minh trên raw body hoặc canonical representation đúng theo provider.

**Câu hỏi 3:** Nếu timestamp hợp lệ nhưng request được gửi lại nhiều lần trong 5 phút thì sao?

**Đáp án gợi ý:** Timestamp window không đủ để chống duplicate trong thời hạn. Cần delivery ID hoặc nonce và lưu idempotency key bằng thao tác atomic.

**Câu hỏi 4:** Nếu provider đổi IP nhưng chữ ký vẫn hợp lệ, có nên tắt xác minh chữ ký để webhook tiếp tục chạy?

**Đáp án gợi ý:** Không. Xác minh thay đổi CIDR từ nguồn chính thức và cập nhật allowlist có kiểm soát. Không hạ cấp xác thực trong lúc điều tra.

**Câu hỏi 5:** Khi nào receiver được trả 2xx?

**Đáp án gợi ý:** Sau khi request đã được xác thực, kiểm tra replay/authorization cần thiết và event được ghi bền vững hoặc enqueue an toàn. Xử lý nghiệp vụ có thể diễn ra bất đồng bộ.

## Ghi nhớ

Webhook đáng tin cậy cần nhiều lớp bảo vệ. Xác minh chữ ký theo đúng giao thức trên raw body để chứng minh sender và integrity; kiểm tra timestamp cùng delivery ID để chống replay; dùng IP allowlist, TLS hoặc mTLS như lớp bổ sung; ánh xạ credential tới tenant và event được phép; validate payload trước khi tạo side effect. Quản lý secret trong secret manager, xoay và thu hồi khóa có kiểm soát, giới hạn tài nguyên, lưu event bền vững trước khi trả success và xử lý idempotent. Cuối cùng, giám sát tỷ lệ xác thực thất bại, duplicate, queue age và kiểm thử cả request giả mạo lẫn retry hợp lệ để bảo vệ độ tin cậy của đường cảnh báo.
