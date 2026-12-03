# Message authenticity và integrity

> **Chương:** Secure distributed composition  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Phạm vi học tập:** Áp dụng các nguyên tắc thiết kế an toàn — đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, ranh giới tin cậy, giảm bề mặt tấn công và xử lý lỗi theo hướng bảo vệ — để đảm bảo thông điệp giữa các thành phần phân tán thực sự đến từ chủ thể được phép và không bị sửa trái phép.

## 1. Vì sao xác thực thông điệp là vấn đề kiến trúc phân tán?

Một hệ thống phân tán nhận nhiều thông điệp qua REST API, webhook, message broker, event stream, RPC, service mesh và các job bất đồng bộ. Mỗi thông điệp có thể gây tác động: chuyển tiền, phát hành hàng, thay quyền người dùng, cập nhật hồ sơ, xóa dữ liệu hoặc kích hoạt một workflow mới.

Nếu chỉ kiểm tra thông điệp có **đúng cú pháp** rồi thực hiện, hệ thống có thể bị lừa bởi request giả mạo, dữ liệu bị sửa trên đường truyền, kẻ tấn công có quyền ghi vào queue, một dịch vụ nội bộ bị chiếm hoặc bản tin hợp lệ được gửi lặp lại.

Hai thuộc tính trọng tâm:

- **Message authenticity (tính xác thực nguồn thông điệp):** bên nhận có căn cứ mật mã phù hợp để xác định thông điệp do một danh tính hoặc thực thể được phép phát ra, theo ngữ cảnh dự kiến.
- **Message integrity (tính toàn vẹn thông điệp):** phần nội dung và metadata cần bảo vệ không bị thay đổi so với dữ liệu được xác thực.

Hai thuộc tính này **chưa đủ** để chứng minh thông điệp là mới, được phép thực hiện, được xử lý đúng một lần hoặc dữ liệu bên trong là đúng sự thật. Một bên gửi có danh tính hợp lệ vẫn có thể gửi yêu cầu vượt quyền hoặc thông điệp độc hại nếu bên đó bị chiếm.

**Mục tiêu học tập:** chọn đúng cơ chế MAC/chữ ký, xác định chính xác byte và ngữ cảnh được ký, ngăn giả mạo và replay, bảo vệ khóa, kiểm tra quyền ở bên nhận, xử lý lỗi an toàn và chứng minh cơ chế hoạt động qua kiểm thử.

## 2. Phân biệt các thuộc tính bảo mật

| Thuộc tính | Câu hỏi cần trả lời | Cơ chế điển hình |
|---|---|---|
| Confidentiality | Ai có thể đọc nội dung? | TLS, mã hóa nội dung, kiểm soát truy cập |
| Integrity | Nội dung có bị thay đổi ngoài ý muốn? | MAC, chữ ký số, AEAD; hash khi digest kỳ vọng đã tin cậy |
| Authenticity | Ai có khả năng tạo thông điệp được chấp nhận? | MAC với khóa chia sẻ, chữ ký với khóa gắn danh tính, kết nối mTLS |
| Authorization | Danh tính đó có được thực hiện hành động này không? | Chính sách quyền theo resource, tenant, action và ngữ cảnh |
| Freshness / anti-replay | Đây có phải thông điệp mới hoặc lần thử hợp lệ? | Timestamp, nonce, ID, cửa sổ thời gian và lưu trạng thái |
| Ordering | Thứ tự xử lý có đúng khi thay đổi trạng thái không? | Sequence, version, precondition, optimistic concurrency |
| Idempotency | Retry có làm lặp tác động nghiệp vụ không? | Idempotency key, transaction và bảng kết quả đã xử lý |
| Auditability | Có điều tra được ai yêu cầu và kết quả ra sao? | Log đã giới hạn dữ liệu nhạy cảm, trace ID, bằng chứng kiểm toán |
| Non-repudiation | Có đủ bằng chứng quy trách nhiệm theo mô hình đã chọn không? | Chữ ký số kết hợp quản lý khóa, định danh, bằng chứng thời gian và quy trình pháp lý phù hợp |

**Hash thuần túy không chứng minh authenticity.** Nếu một attacker có thể thay cả payload và digest đi cùng, hai giá trị vẫn khớp. Hash chỉ phát hiện thay đổi khi digest kỳ vọng được lấy từ một nguồn đáng tin.

**TLS không thay thế xác minh end-to-end.** TLS bảo vệ một chặng kết nối; sau khi request đi qua API gateway, broker, proxy hoặc một dịch vụ trung gian, thông điệp có thể bị thay đổi hoặc tạo lại bởi thành phần trung gian. Cần quyết định rõ có tin trung gian hay muốn bảo vệ payload đến tận consumer cuối.

## 3. Mô hình đe dọa và ranh giới tin cậy

### Các tác nhân trong một hệ thống ví dụ

Giả sử một nền tảng học trực tuyến có:

- **Payment service:** ghi nhận thanh toán.
- **Enrollment service:** mở quyền truy cập khóa học đã trả phí.
- **Notification service:** gửi thông báo hoàn tất đơn.
- **Message broker:** vận chuyển sự kiện bất đồng bộ.
- **Webhook gateway:** nhận thông báo từ nhà cung cấp thanh toán bên ngoài.

Một thông điệp `payment.succeeded` có thể mở quyền học cho một người dùng. Nếu enrollment service chỉ dựa vào việc tin một topic `payments`, bất cứ producer nào có quyền ghi topic đó đều có thể phát sinh quyền học không được thanh toán thật.

### Những ranh giới phải đặt câu hỏi

| Ranh giới | Đe dọa | Biện pháp phòng vệ |
|---|---|---|
| Internet → webhook | Giả danh nhà cung cấp; gửi lại webhook cũ | Xác minh chữ ký/MAC của provider, timestamp/ID, quyền và trạng thái giao dịch |
| Client → API gateway | Header giả, body bị sửa, ép thuật toán | TLS, xác thực client, validate schema, binding chữ ký với request |
| Gateway → microservice | Gateway bị cấu hình sai hoặc thêm header mạo danh | mTLS/identity giữa service, chỉ tin metadata được gateway xác thực rõ ràng |
| Producer → broker | Producer bị chiếm, topic ACL rộng | Danh tính service, ACL chặt, hạn chế quyền phát, xác thực thông điệp |
| Broker → consumer | Sửa/replay bản tin trong queue hoặc DLQ | Kiểm tra MAC/chữ ký tại consumer, anti-replay/idempotency |
| Tenant A → tenant B | Sự kiện hợp lệ nhưng gắn sai tenant | Ký tenant/context và kiểm tra resource authorization độc lập |
| KMS/secret store → service | Lộ khóa, service dùng chung khóa không kiểm soát | Quyền tối thiểu, khóa theo môi trường và sender, rotate, audit |
| Log/DLQ → người vận hành | Lộ thông điệp hoặc bằng chứng nhạy cảm | Giới hạn dữ liệu log, mã hóa và TTL, kiểm soát truy cập |

### Những gì attacker có thể kiểm soát

1. Toàn bộ HTTP body, header và query của request công khai.
2. Một client cũ hoặc service phụ đã bị chiếm, nhưng không có quyền ký thay service chính.
3. Các bản sao của thông điệp đã từng hợp lệ, kể cả timestamp, signature và message ID.
4. Queue chứa thông điệp lỗi, nếu quyền đọc/ghi DLQ không được thiết kế.
5. Trạng thái mạng: trì hoãn, đổi thứ tự, gửi trùng, ngắt kết nối.
6. Một proxy hoặc webhook forwarder xử lý nội dung trước consumer.

Thiết kế cần phân biệt **attacker không có khóa** với **attacker đã chiếm service giữ khóa**. MAC/chữ ký chống giả mạo của bên ngoài, nhưng nếu người giữ khóa bị chiếm thì phải có giới hạn quyền, phát hiện bất thường và thu hồi khóa.

## 4. Mô hình niềm tin: ai xác minh điều gì?

Một thiết kế xác thực thông điệp gồm bốn câu hỏi liên tiếp:

1. **Nguồn:** Khóa nào hoặc danh tính phiên nào tạo ra bằng chứng hợp lệ?
2. **Phạm vi:** Danh tính ấy có được phát loại sự kiện/hành động này cho resource và tenant này không?
3. **Dữ liệu:** Chính xác những byte nào và metadata nào được bảo vệ?
4. **Thời điểm:** Thông điệp có còn hiệu lực, chưa bị phát lại hoặc đã từng xử lý thành công không?

Ví dụ thông điệp có chữ ký hợp lệ từ `notification-service` vẫn **không được phép** tạo sự kiện `payment.succeeded` nếu policy chỉ cho `payment-service` phát loại này.

Không nên có một cấu hình dạng "mọi service trong cluster đều tin nhau". Mạng nội bộ là ranh giới triển khai, không phải bằng chứng ủy quyền. Một tiến trình ở cùng VPC không tự có quyền phát event tài chính hoặc chỉnh dữ liệu người dùng.

## 5. Chọn MAC, chữ ký số hay xác thực transport?

| Lựa chọn | Tính chất | Phù hợp | Giới hạn |
|---|---|---|---|
| **HMAC** với khóa bí mật chia sẻ | Bên biết khóa có thể tạo/kiểm tra MAC | Webhook giữa hai bên, producer-consumer có quan hệ tin cậy rõ | Người xác minh biết khóa cũng có thể tạo MAC; khó quy trách nhiệm giữa nhiều bên cùng dùng khóa |
| **Chữ ký số** (ví dụ Ed25519/ECDSA theo policy) | Private key ký; public key kiểm tra | Nhiều consumer, producer riêng biệt, bằng chứng cần phân phối rộng | Phải quản lý danh tính public key, key ID, algorithm, revocation |
| **mTLS** | Xác thực hai đầu một kết nối TLS | Service-to-service trực tiếp, service mesh | Xác thực peer của chặng kết nối; không tự bảo vệ event qua broker nhiều chặng |
| **AEAD** | Mã hóa có xác thực nội dung và associated data | Payload cần bí mật và toàn vẹn ở cấp thông điệp | Cần nonce đúng, key management, chống replay và authorization riêng |
| **JWT/JWS** | Gói dữ liệu/claims có chữ ký hoặc MAC theo cấu hình an toàn | Token có issuer, audience, subject, TTL và cấu trúc claims | Không tự giải quyết replay/idempotency; verifier phải giới hạn algorithm, issuer, audience và key |
| **Hash/digest** | So sánh byte với giá trị kỳ vọng | Kiểm tra file/artifact khi nguồn digest tin cậy | Không xác định sender khi digest không được xác thực |

Không tự thiết kế thuật toán MAC/chữ ký. Sử dụng thư viện mật mã được duy trì, cấu hình thuật toán ở phía verifier và kiểm thử đúng thuật toán đã chọn. Với HMAC, cách phổ biến là HMAC-SHA-256 cùng khóa ngẫu nhiên đủ mạnh; một hash `SHA256(key || body)` tự chế không phải thay thế an toàn đã được thẩm định.

### Cẩn trọng với shared key

Nếu mười service dùng chung một bí mật HMAC, bất kỳ service nào lộ khóa đều có thể giả danh các service còn lại. Nên phát khóa riêng theo cặp sender/receiver hoặc sử dụng chữ ký số với mỗi producer sở hữu private key riêng. Ánh xạ khóa phải tuân theo **danh tính và môi trường**, không dựa vào giá trị header `sender` do người gọi tự khai.

### Khi nào mTLS là đủ?

Với một RPC trực tiếp giữa hai service cùng miền tin cậy, mTLS cộng authorization và validation ở từng service có thể đáp ứng mục tiêu. Khi message có thể lưu trong broker, gửi qua DLQ, đi qua nhiều team hoặc được xử lý muộn, chữ ký/MAC ở cấp thông điệp giúp consumer xác minh lại danh tính và tính toàn vẹn mà không cần tin mọi chặng trung gian.

## 6. Định nghĩa "thông điệp được ký" bằng một hợp đồng rõ ràng

Sai lầm phổ biến là ký mỗi trường `body` nhưng thực thi dựa trên nhiều dữ liệu khác: HTTP method, route, tenant, subject, resource ID, timestamp, hoặc action trong header. Khi đó attacker có thể giữ body hợp lệ và đổi phần không được ký để thay đổi ngữ nghĩa.

Một **message envelope** minh họa:

```json
{
  "envelopeVersion": "1",
  "messageId": "evt_9c4a0c7f...",
  "type": "payment.succeeded",
  "producer": "payment-service",
  "tenantId": "school-42",
  "resourceId": "order-1038",
  "issuedAt": "2026-12-03T03:00:00Z",
  "expiresAt": "2026-12-03T03:05:00Z",
  "schemaVersion": "2",
  "body": {
    "orderId": "order-1038",
    "amountMinor": 129000,
    "currency": "VND"
  }
}
```

Đây là dữ liệu minh họa; message ID, thời điểm và nội dung không mặc định đã đáng tin. Nếu ký toàn bộ envelope bằng định dạng byte được thống nhất, các trường trên sẽ được bảo vệ khỏi sửa sau khi ký. Nhưng **bên nhận vẫn phải kiểm tra quyền** của `producer` để phát `type` và tính hợp lệ của `tenantId`, `resourceId`.

**Tránh hai nguồn sự thật:** nếu chữ ký bảo vệ `tenantId` trong body nhưng middleware dùng `X-Tenant-ID` chưa được xác thực làm ngữ cảnh authorization, attacker có thể đổi header để xử lý nhầm tenant. Hãy quyết định trường nào là nguồn chuẩn, ràng buộc vào chữ ký và so khớp với danh tính phiên.

### Những trường nên cân nhắc ký

- Version của định dạng ký và thuật toán được policy cho phép.
- Message ID hoặc nonce được cấp theo quy tắc đã thỏa thuận.
- Loại sự kiện, hành động, tài nguyên đích và tenant.
- Thời gian phát và hạn dùng nếu chính sách cần freshness.
- Digest của body byte gốc (nếu ký header + digest) hoặc toàn bộ body.
- HTTP method, path, query và host/audience khi chữ ký áp dụng cho HTTP request.
- Schema version và event version để chống nhầm cách diễn giải.
- Danh tính sender nếu được hệ thống ký đáng tin ràng buộc; không lấy sender tự khai làm bằng chứng.
- Context hoặc audience để tránh **cross-protocol replay** giữa webhook, nội bộ và môi trường test/prod.

Không phải mọi ứng dụng đều cần ký tất cả trường trên. Phải chọn tập tối thiểu đủ bảo vệ **quyết định được thực hiện**, rồi ghi thành hợp đồng tương thích giữa producer, gateway và consumer.

## 7. Canonicalization: thống nhất byte trước khi tính MAC/chữ ký

Hai chuỗi JSON có thể biểu diễn cùng một đối tượng nhưng có byte khác nhau:

```json
{"amount":100,"currency":"VND"}
```

và

```json
{
  "currency": "VND",
  "amount": 100
}
```

Nếu bên gửi ký raw bytes còn bên nhận parse rồi serialize lại, giá trị MAC khác dù ứng dụng thấy dữ liệu tương đương. Ngược lại, nếu canonicalization không chặt, cùng byte có thể bị diễn giải khác nhau ở hai thành phần, tạo **parser differential**.

### Ba cách thường dùng

1. **Ký raw bytes:** producer và verifier dùng chính xác byte của body nhận/gửi; thích hợp webhook. Middleware không được parse và xuất JSON lại trước khi verify.
2. **Canonical serialization đã chuẩn hóa:** hai bên thống nhất một quy tắc canonical JSON hoặc định dạng định lượng byte, kiểm tra version và reject input không hợp lệ.
3. **Ký danh sách trường có encoding xác định:** dùng cấu trúc có length-prefix/domain separation hoặc chuẩn đã được đánh giá; tránh chuỗi nối mơ hồ.

Không nên viết `signature = HMAC(key, JSON.stringify(parsedBody))` trừ khi giao thức đã định nghĩa chính xác quy tắc parse/serialize/encoding và mọi thành phần đồng nhất. Tránh những khác biệt như Unicode normalization, số `1` vs `1.0`, key trùng, whitespace, thứ tự thuộc tính, dấu xuống dòng và xử lý số lớn.

### Ký HTTP request: raw body hay request-target?

Nếu yêu cầu được chuyển qua proxy, host và path có thể thay đổi do rewrite. Chính sách phải chọn **representation ổn định** mà cả client và verifier có thể tái tạo không mơ hồ. Nếu muốn ràng buộc HTTP method/path, các bên cần thống nhất cách mã hóa percent-encoding, query parameter trùng, chữ hoa/thường và đường dẫn sau normalization.

Một phương án tốt là dùng chuẩn request-signing thích hợp với giao thức hoặc kiểm soát proxy để xác minh tại biên trước khi rewrite, rồi chuyển một **authenticated context** được bảo vệ đến backend.

## 8. Ví dụ: webhook có HMAC theo raw body

Giả sử provider và hệ thống nhận webhook thống nhất các thành phần:

- `X-Webhook-Key-Id`: ID khóa, dùng để lookup **khóa được phép** cho provider dự kiến.
- `X-Webhook-Timestamp`: thời điểm phát, dạng số giây Unix trong hợp đồng.
- `X-Webhook-Id`: định danh event/nonce khó đoán, không trùng trong khoảng bảo vệ.
- `X-Webhook-Signature`: MAC hex của chuỗi đầu vào đã định nghĩa.
- Body: byte thô đã truyền, không serialize lại.

Quy tắc signing minh họa (không phải chuẩn liên thông với mọi provider):

```text
signingInput =
    "webhook-v1\n"
    + providerId + "\n"
    + timestamp + "\n"
    + messageId + "\n"
    + SHA256_HEX(rawBody)

signature = HMAC_SHA256(sharedSecret, UTF8(signingInput))
```

**Domain separation** bằng `webhook-v1` và provider ID hạn chế việc dùng bằng chứng của giao thức này trong một giao thức khác. `providerId` phải lấy từ cấu hình endpoint/kênh đã xác minh, không được tin duy nhất trường do request tự khai. Body digest bên trong signingInput phải tính từ raw bytes.

### Pseudocode Node.js/TypeScript (minh họa)

```typescript
import {
  createHash,
  createHmac,
  timingSafeEqual,
} from "node:crypto";

type VerifyInput = {
  providerId: string;      // từ cấu hình route đã cho phép
  keyId: string;           // metadata dùng để tìm key theo provider
  timestamp: string;
  messageId: string;
  signatureHex: string;
  rawBody: Buffer;         // bytes nhận trước khi parse JSON
};

function isLowercaseHexSha256Mac(value: string): boolean {
  return /^[0-9a-f]{64}$/.test(value);
}

function constantTimeMacEqual(actual: Buffer, expected: Buffer): boolean {
  return actual.length === expected.length &&
    timingSafeEqual(actual, expected);
}

function verifyHmac(
  input: VerifyInput,
  secret: Buffer,           // đọc bằng secret manager theo key ID/owner
  nowSeconds: number,
): boolean {
  // Ràng buộc định dạng, giới hạn kích thước/tần suất phải thực hiện bên ngoài.
  if (!/^[0-9]{10,12}$/.test(input.timestamp)) return false;
  if (!/^[A-Za-z0-9_-]{10,128}$/.test(input.messageId)) return false;
  if (!isLowercaseHexSha256Mac(input.signatureHex)) return false;

  const issuedAt = Number(input.timestamp);
  if (!Number.isSafeInteger(issuedAt)) return false;
  if (Math.abs(nowSeconds - issuedAt) > 300) return false; // ví dụ: 5 phút

  const bodyDigest = createHash("sha256")
    .update(input.rawBody)
    .digest("hex");

  const canonical = [
    "webhook-v1",
    input.providerId,
    input.timestamp,
    input.messageId,
    bodyDigest,
  ].join("\n");

  const expected = createHmac("sha256", secret)
    .update(canonical, "utf8")
    .digest();
  const actual = Buffer.from(input.signatureHex, "hex");

  return constantTimeMacEqual(actual, expected);
}

// Sau khi MAC hợp lệ:
// 1. Kiểm tra keyId thuộc provider được phép và key còn hiệu lực.
// 2. Kiểm tra messageId theo cơ chế chống replay có trạng thái.
// 3. Parse schema và authorization theo event/tenant/resource.
// 4. Xử lý idempotent trong transaction; chỉ ACK khi đúng quy tắc.
```

Trong triển khai thực tế, cần đảm bảo khóa được lựa chọn bằng **allowlist theo provider** và key ID, không tự truy vấn một khóa bất kỳ dựa trên tham số không tin cậy. Đồng thời phải có giới hạn body size, header size, tốc độ, cơ chế chống replay, retry và xử lý lỗi nhất quán.

So sánh MAC phải dùng hàm so sánh chống rò rỉ thời gian phù hợp; trước đó kiểm tra chặt độ dài/encoding và từ chối dữ liệu sai định dạng. Việc từ chối sớm vì header sai là hợp lệ, nhưng đừng để phản hồi công khai tiết lộ chi tiết về ID khóa hoặc trạng thái một tài khoản.

### Vì sao không đủ nếu chỉ kiểm tra MAC?

Một webhook cũ có MAC hợp lệ vẫn có thể bị gửi lại, gây tạo nhiều hóa đơn hoặc cấp quyền hai lần. MAC chứng minh byte chưa bị thay sau khi ký, **không chứng minh chưa xử lý**. Vì vậy bắt buộc kết hợp freshness, replay protection và idempotency ở nghiệp vụ.

## 9. Replay, timestamp, nonce và idempotency

### Replay là gì?

Kẻ tấn công không cần biết khóa nếu đã chặn hoặc sao chép được một thông điệp hợp lệ. Họ chỉ cần phát lại nó. Ví dụ thông điệp `withdraw 100000` được ký chính xác, nhưng bị gọi lại ba lần. Nếu bên nhận không lưu trạng thái, cả ba request có thể bị xử lý.

**Timestamp** giúp hạn chế phạm vi thời gian. **Nonce/message ID** giúp phát hiện trùng trong một khoảng. **Idempotency** giúp retry hợp lệ không tạo tác dụng phụ lặp lại.

### Thiết kế chống phát lại

| Kiểm soát | Vai trò | Điều cần lưu ý |
|---|---|---|
| Timestamp ký kèm message | Giới hạn thời gian thông điệp còn chấp nhận | Đồng hồ lệch; giá trị phải được ký; không đủ để chặn replay trong cửa sổ |
| Nonce duy nhất | Nhận biết request/event đã thấy | Lưu có thời hạn, namespace theo sender/tenant; kiểm tra nguyên tử |
| Message ID | Khóa cho deduplication và audit | Kẻ tấn công không được đổi ID mà giữ nguyên signature |
| Transaction/idempotency key | Trả kết quả cũ hoặc bỏ qua tác động trùng | Liên kết key với payload digest và loại tác vụ |
| Sequence/version | Chặn thực thi lùi hoặc sai thứ tự | Thích hợp thay đổi trạng thái; cần kiểm tra race và out-of-order |
| TTL hợp đồng | Giới hạn thời gian hiệu lực | Không dùng TTL không hạn định cho sự kiện nhạy cảm |

Không nên chỉ dùng cache trong từng process để ghi nonce: load balancer có thể chuyển retry sang instance khác. Cần kho trạng thái dùng chung với thao tác **insert-if-absent** hoặc cơ chế tương đương có bảo đảm đồng thời.

### Replay và retry hợp lệ không giống nhau

Một webhook provider có thể cố gửi lại cùng event khi consumer bị timeout. Nếu hệ thống từ chối mọi sự kiện trùng bằng mã lỗi 500, provider sẽ retry liên tục. Hãy xác định rõ hợp đồng:

- **Chưa thấy message ID:** xác minh MAC, tạo bản ghi xử lý và thực thi.
- **Đã xử lý thành công với cùng payload digest:** trả ACK/đáp ứng idempotent, không làm lại side effect.
- **Đang xử lý:** chờ hoặc trả trạng thái retry có kiểm soát; không tạo tiến trình song song.
- **Message ID trùng nhưng payload digest khác:** từ chối, cảnh báo khả năng tấn công hoặc lỗi provider.
- **Đã quá TTL nhưng có kết quả thành công đã lưu:** có thể trả kết quả idempotent theo policy, không mở lại khả năng thực thi.
- **Không thể kiểm tra trạng thái chống replay:** lỗi an toàn cho hành động nhạy cảm; không mặc định xử lý rồi hy vọng deduplicate về sau.

### Trình tự giao dịch minh họa

```mermaid
sequenceDiagram
  participant P as Producer
  participant V as Verifier
  participant D as Dedupe store
  participant B as Business transaction
  P->>V: Event + signature + timestamp + ID
  V->>V: Verify signature, identity, TTL, schema
  V->>D: Reserve (sender, message ID, payload digest)
  alt ID mới
    D-->>V: Reserved
    V->>B: Authorize và xử lý atomic/idempotent
    B-->>V: Business result
    V->>D: Mark completed / outbox
    V-->>P: ACK
  else Đã xử lý đúng payload
    D-->>V: Completed + stored outcome
    V-->>P: ACK cũ, không chạy lại
  else Trùng ID khác payload
    D-->>V: Conflict
    V-->>P: Reject + audit
  end
```

Trong hệ thống thực, thao tác "reserve" và tác động nghiệp vụ cần có chiến lược nhất quán qua crash: cùng cơ sở dữ liệu transaction, outbox/inbox hoặc cơ chế bù có kiểm soát. Nếu consumer crash sau side effect nhưng trước khi đánh dấu complete, retry có thể lặp hành động nếu chỉ lưu marker tạm thời.

## 10. Thiết kế sự kiện với message broker

Broker cung cấp vận chuyển, lưu trữ và đôi khi xác thực ACL giữa producer và broker. Không nên coi việc message xuất hiện trong topic là chứng nhận nội dung đáng tin.

### Bốn lớp bảo vệ

1. **Producer identity:** producer xác thực với broker và chỉ có quyền ghi topic phù hợp.
2. **Message-level proof:** MAC/chữ ký gắn event với producer và nội dung nếu consumer không tin toàn bộ đường trung gian.
3. **Consumer authorization:** consumer xác minh danh tính có quyền phát event type/tenant/resource này.
4. **Idempotent processing:** consumer xử lý lặp, mất thứ tự, DLQ/retry với quy tắc rõ.

**Đặc tính at-least-once:** nhiều broker/consumer giao ít nhất một lần; có thể giao trùng. **Exactly-once** nếu nền tảng hỗ trợ thường có phạm vi và điều kiện cụ thể; không đồng nghĩa các side effect ngoài hệ thống cũng tự đúng một lần. Thiết kế giao dịch nghiệp vụ vẫn cần idempotency.

### Key và identity trong event stream

- Khóa ký riêng cho producer hoặc trust domain; hạn chế việc một producer ký thay producer khác.
- Header `kid` chỉ để chọn khóa trong **tập được phép**, không phải URL tùy ý để tải JWK/secret.
- Một sự kiện do forwarder chuyển tiếp cần quy ước **ai là người gửi gốc** và **ai là trung gian**. Có thể giữ chữ ký gốc và thêm attestation của forwarder; không tự biến forwarder thành người tạo giao dịch.
- Nếu broker thêm metadata vận chuyển (offset, partition, retry count), quyết định những trường nào được ký và những trường nào được xem là thuộc vận chuyển. Không để offset thay đổi làm mất chữ ký vốn chỉ bảo vệ nghiệp vụ.
- DLQ phải có cùng kiểm soát đọc/ghi, tái xác minh và chống replay khi phát lại.

### Message schema và kiểm soát ngữ nghĩa

Sau khi xác minh chữ ký/MAC, **parse có giới hạn** và validate schema theo version. Phải từ chối trường bất ngờ có khả năng thay đổi tác động hoặc diễn giải sai (tùy hợp đồng tương thích). Cần kiểm tra:

- `type` và `schemaVersion` có được hỗ trợ?
- `resourceId` có thuộc `tenantId` được nêu không?
- `producer` có được tạo sự kiện loại này trong tenant này không?
- Trạng thái nghiệp vụ hiện tại có cho phép chuyển trạng thái không?
- Các trường số, đơn vị tiền, múi giờ có được diễn giải nhất quán?
- Event có đến ngoài thứ tự hoặc đã bị hủy/thu hồi chưa?

Chữ ký hợp lệ không làm một bản tin `amount=-99999` trở thành dữ liệu nghiệp vụ hợp lệ.

## 11. Vòng đời khóa và trust root

Không có quản lý khóa tốt, MAC/chữ ký chỉ là một dấu tích kỹ thuật. Thiết kế phải chỉ rõ ai có quyền tạo khóa, lưu khóa, cấp quyền ký, rotate và thu hồi.

### HMAC shared secret

- Sinh khóa ngẫu nhiên đủ mạnh bằng bộ tạo số ngẫu nhiên mật mã; không lấy mật khẩu người dùng làm secret HMAC.
- Cất trong secret manager/KMS hoặc cơ chế kiểm soát tương đương; giới hạn IAM và audit người dùng/service được truy cập.
- Tách khóa giữa `dev`, `staging` và `production`; cân nhắc tách theo provider/tenant/sender khi quy mô hợp lý.
- Chuyển khóa qua kênh bảo vệ; không hardcode vào repo, container image, CI log hoặc file cấu hình công khai.
- Khi rotate, hỗ trợ nhiều `kid` được phép trong **cửa sổ có hạn**; không tiếp tục chấp nhận mã ký bằng khóa đã thu hồi vì sự cố.
- Lưu lịch sử key ID và trạng thái đủ để xác minh sự kiện theo policy; không cần lưu secret lâu hơn thời hạn nghiệp vụ.

### Chữ ký số

- Private key thuộc producer/signing service với quyền tối thiểu; public key được phân phối bằng kênh tin cậy.
- Verifier pin/trust root và identity đã phê duyệt; không tải public key từ URL do attacker điều khiển.
- Metadata thuật toán phải được xác thực theo allowlist, tránh algorithm confusion hoặc chấp nhận `none`.
- Có policy cho certificate/JWKS caching, thời gian hết hạn, thay key, compromise và invalidation.
- Nếu cần khả năng kiểm chứng dài hạn, xác định bằng chứng thời gian, vòng đời trust root và trạng thái thu hồi.

### Ma trận quyết định

| Sự cố | Tác động | Phản ứng |
|---|---|---|
| HMAC secret của một producer bị lộ | Có thể giả mạo producer đó | Thu hồi/rotate, điều tra event từ key ID, thu hẹp quyền |
| Private key của signer bị lộ | Có thể tạo chữ ký giả dưới danh tính ấy | Thu hồi signer/cert, thay khóa, re-evaluate thông điệp nhạy cảm |
| JWKS endpoint không truy cập được | Verifier khó lấy khóa mới | Dùng cache theo TTL và policy đã định hoặc từ chối message mới |
| Key ID lạ | Không có cơ sở xác minh | DENY và ghi mã lý do phù hợp |
| Khóa cũ hết hạn nhưng vẫn cần audit | Không nhất thiết cho phép xử lý event cũ | Tách xác minh chứng cứ lịch sử khỏi quyền xử lý hành động hiện tại |
| Đồng hồ lệch | Có thể từ chối message hợp lệ hoặc mở cửa replay | NTP, ngưỡng lệch hữu hạn, giám sát và alert |

## 12. Authorization tại điểm tiêu thụ: proof không phải permission

Sau khi xác minh MAC/chữ ký, consumer phải đối chiếu **danh tính đã xác minh** với **quyền trên hành động**. Quyết định thường phụ thuộc sender, event type, tenant, resource, environment và trạng thái nghiệp vụ.

Ví dụ policy minh họa:

```yaml
policyId: enrollment-events-prod-v1
trustedSenders:
  payment-service:
    eventTypes:
      - payment.succeeded
      - payment.refunded
    tenants:
      - school-42
    audience: enrollment-service
requiredProof:
  kind: asymmetric-signature
  algorithmAllowlist:
    - Ed25519
  requireKeyTrustRoot: true
  requireSubjectBinding: true
freshness:
  maxClockSkewSeconds: 300
  requireMessageId: true
  requireSharedReplayState: true
onMissingOrInvalidProof: DENY
```

Đây là cú pháp giả định dùng để diễn giải quyết định, không phải cấu hình có thể nạp trực tiếp vào một sản phẩm.

Các quy tắc cần thực hiện **phía máy chủ**:

- Nếu khóa được gắn với `payment-service`, một header tự khai `producer=admin-service` không thể đổi danh tính.
- Nếu một message gắn tenant `school-42`, quyền của người nhận và đối tượng phải thuộc cùng tenant đã xác minh.
- Thông điệp hợp lệ từ môi trường test không thể được sử dụng để ghi dữ liệu production.
- Một webhook `payment.succeeded` không tự chứng minh trạng thái đã quyết toán; ứng dụng có thể cần đối chiếu mã giao dịch/state với provider hoặc ledger tin cậy tùy mức rủi ro.
- Nếu một service bị chiếm, policy phát hành event riêng loại/tenant sẽ hạn chế phạm vi tác hại.

## 13. Phòng thủ nhiều lớp trong hệ thống phân tán

Thay vì chỉ chọn một kỹ thuật mật mã, tổ chức có thể kết hợp các lớp theo ranh giới tin cậy:

```mermaid
flowchart TD
    A["External event / internal producer"] --> B["Ingress: TLS/mTLS, rate limit, size limit"]
    B --> C["Verify message MAC/signature + allowed key"]
    C --> D{"Proof valid + fresh?"}
    D -->|No| X["Reject / quarantine / audit"]
    D -->|Yes| E["Schema + domain authorization"]
    E --> F{"Action, tenant, state allowed?"}
    F -->|No| X
    F -->|Yes| G["Atomic dedupe / replay protection"]
    G --> H["Idempotent business transaction"]
    H --> I["Outbox / ACK / security telemetry"]
```

### Layer 1 — Channel

Dùng TLS/mTLS, phân quyền broker và chính sách mạng. Bảo vệ kết nối và giảm bề mặt tiếp cận; không xem mạng nội bộ là đáng tin tuyệt đối.

### Layer 2 — Message proof

Xác minh MAC/chữ ký trên dữ liệu thật, bằng trust root và key ID được phép. Nếu message lưu qua nhiều hop, cần mức chứng cứ còn kiểm chứng được ở consumer cuối.

### Layer 3 — Semantic authorization

Kiểm tra sender đã xác thực có quyền phát loại message và tác động vào tenant/resource này. Không nhầm authentication với authorization.

### Layer 4 — State and freshness

Đảm bảo event không cũ, không phát lại trái quy định, đúng version và thứ tự trước khi thay đổi trạng thái. Cho phép retry hợp lệ qua idempotency.

### Layer 5 — Operational controls

Audit, cảnh báo bất thường, xoay khóa, kiểm tra chính sách, phân quyền người vận hành và phản ứng sự cố.

**Defense in depth** không phải thêm một bước vô nghĩa lặp lại. Mỗi lớp cần giải quyết một rủi ro độc lập hoặc giới hạn hậu quả khi lớp trước thất bại.

## 14. Các lỗi triển khai thường gặp

| Lỗi | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| Chỉ dùng `SHA256(body)` gửi kèm payload | Attacker thay cả body và digest | Dùng MAC/chữ ký và trust root; chỉ dùng hash với digest kỳ vọng đáng tin |
| So sánh chữ ký bằng so sánh chuỗi thông thường | Có thể tạo side channel thời gian trong điều kiện thích hợp | So sánh byte hợp lệ bằng hàm constant-time của thư viện |
| Verify JSON sau khi parse/serialize khác nhau | Sai lệch byte, lỗi xác thực hoặc parser differential | Verify raw bytes hoặc canonicalization chuẩn hóa, nhất quán |
| Tin `kid` như URL public key tùy ý | Kẻ tấn công cung cấp khóa của mình | Lookup key ID trong tập trust root được phép |
| Chấp nhận mọi thuật toán từ header | Algorithm confusion, downgrade | Allowlist cố định gắn với key/issuer, từ chối `none` |
| Chỉ ký body, không ký tenant/action | Có thể đổi metadata để chuyển nghĩa | Ký/đối chiếu mọi trường quyết định tác động |
| Chỉ kiểm tra signature mà bỏ TTL/nonce | Replay thông điệp hợp lệ | Anti-replay có trạng thái, idempotency |
| Tin message vì có trong queue nội bộ | Producer hoặc broker bị chiếm | ACL, proof ở consumer, quyền theo event type |
| Một khóa cho mọi producer/tenant | Một lần lộ ảnh hưởng diện rộng | Key separation và quyền tối thiểu |
| Lưu raw token, signature secret vào log | Lộ bí mật, replay nếu event còn hạn | Giới hạn telemetry, redact, quyền truy cập và TTL |
| Lỗi KMS thì bỏ qua verify | Bypass khi hệ thống gặp sự cố | Fail securely, cơ chế cache/offline được định nghĩa trước |
| Chỉ verify ở gateway, backend tin header bất kỳ | Bên khác giả `X-Verified-User` | Bảo vệ kết nối nội bộ và authenticated context |

### Trường hợp lỗi đặc biệt: parsing khác nhau

Giả sử chữ ký bảo vệ JSON có hai key trùng:

```json
{"amount":100, "amount":100000}
```

Một parser chọn giá trị đầu, parser khác chọn giá trị sau. Dù chữ ký khớp byte, các thành phần vẫn có thể **hiểu khác ý nghĩa**. Cần quy tắc parse strict, loại bỏ duplicate keys nếu hợp đồng yêu cầu, xác định rõ encoding và schema trước xử lý. Đừng để validation dùng parser A, thực thi dùng parser B khi chưa chứng minh chúng diễn giải giống nhau.

## 15. Hành vi lỗi và chính sách fail securely

Khi thiếu bằng chứng hoặc không thể xác minh, hành động mặc định cho tác vụ nhạy cảm là **không thực hiện thay đổi nghiệp vụ**. Đồng thời cần thiết kế khả năng phục hồi để không tạo từ chối dịch vụ kéo dài.

| Trường hợp | Hành vi gợi ý | Lưu ý vận hành |
|---|---|---|
| Thiếu chữ ký bắt buộc | DENY | Không "cho qua vì source IP thuộc VPC" |
| MAC/signature sai | DENY, ghi mã lý do | Không trả nội dung khóa hoặc chi tiết xác minh cho client |
| Timestamp quá hạn | DENY hoặc quy trình refresh xác minh lại | Không chấp nhận vô hạn vì lệch đồng hồ |
| Message ID đã xử lý | Trả ACK idempotent nếu payload khớp | Tránh tác động nghiệp vụ lặp lại |
| Message ID trùng nhưng body khác | DENY, cảnh báo | Có thể là replay có sửa hoặc lỗi producer |
| Key lạ/đã thu hồi | DENY | Có kịch bản rotate và xử lý giai đoạn overlap hợp lệ |
| KMS/secret store tạm thời lỗi | Dùng cơ chế cache khóa bảo vệ được phép hoặc từ chối | Không bỏ qua proof |
| Replay store mất kết nối | Tạm dừng xử lý sự kiện nhạy cảm, retry khi khôi phục | Không giả định là event mới |
| Broker phát trùng hoặc đổi thứ tự | Idempotent/version check | Không mặc định mọi message giao đúng một lần |
| Payload đã xác thực nhưng không được phép | DENY và audit | Authentication không cấp authorization |
| Bị nghi lộ private/shared key | Thu hồi, khoanh vùng, rà soát event, cấp lại | Ngăn bằng chứng giả từ khóa bị lộ |

Lỗi **không được chuyển thành quyền cao hơn**. Ví dụ nếu broker có sự cố và một admin cần phát lại DLQ, admin không được sửa sự kiện rồi giữ nguyên chữ ký cũ, cũng không được bỏ qua kiểm tra toàn vẹn chỉ vì đang xử lý khẩn cấp. Quy trình break-glass nếu cần phải có quyền, phạm vi, thời hạn và kiểm toán cụ thể.

## 16. Quan sát, kiểm toán và kiểm thử

### Ghi nhận an toàn

Một hệ thống có thể log:

- Message ID, loại event, tenant/producer đã được xác minh, key ID hoặc certificate identity (không có private key).
- Bản mã lý do từ chối như `INVALID_SIGNATURE`, `EXPIRED`, `REPLAY_CONFLICT`, `UNAUTHORIZED_EVENT`, `SCHEMA_INVALID`.
- Phiên bản policy, số lần retry, trạng thái xử lý/idempotency, trace ID và kết quả nghiệp vụ.
- Thời điểm, node/consumer group và latency xử lý để phát hiện sự cố.

Hạn chế dữ liệu cá nhân trong log; không ghi khóa HMAC, mã thông báo truy cập, raw Authorization header, cookie, secret, thông tin thanh toán nhạy cảm hay payload không cần thiết. Message ID và key ID cũng cần kiểm soát quyền truy cập theo ngữ cảnh.

### Các chỉ số cần theo dõi

| Nhóm | Chỉ số | Cách diễn giải |
|---|---|---|
| Chữ ký/MAC | Tỷ lệ verify thất bại theo producer và version | Lỗi tích hợp, khóa lộ, giả mạo, parser không đồng nhất |
| Replay | Số ID trùng, xung đột payload digest | Retry hợp lệ hoặc nỗ lực khai thác |
| Authorization | Số message hợp lệ về chữ ký nhưng bị chặn quyền | Sai policy hoặc producer vượt quyền |
| Khóa | Lưu lượng theo key ID và tuổi khóa, key ID đã thu hồi còn xuất hiện | Giám sát migration/rotation |
| Broker | Retry, DLQ, out-of-order, consumer lag | Rủi ro xử lý lặp hoặc trễ |
| Nghiệp vụ | Số tác vụ duplicate thực sự và thời gian commit | Đo hiệu lực idempotency |
| Availability | Thời gian verify, lỗi dependency, số message chưa xử lý | Phát hiện nghẽn và cấu hình fail-closed bất hợp lý |

Các chỉ số phải được kiểm tra theo quy mô mẫu và ngữ cảnh; nhiều chữ ký sai có thể do lỗi đồng bộ khóa, không tự chứng minh tất cả đều là tấn công.

### Bộ kiểm thử bắt buộc

1. Message hợp lệ với khóa, quyền, thời gian, schema và ID hợp lệ được xử lý đúng một lần.
2. Sửa một byte bất kỳ của body hoặc metadata đã ký khiến việc verify thất bại.
3. Chữ ký hợp lệ từ producer A không thể giả producer B; từ `staging` không thể ghi `production`.
4. Thay tenant/resource/action ngoài phần ký phải bị phát hiện ở ranh giới authorization; tốt nhất không cho trường quyết định quyền nằm ngoài vùng ký.
5. Timestamp sai định dạng, quá hạn hoặc xa tương lai bị từ chối đúng policy.
6. Replay trong cửa sổ, gửi đồng thời hai request cùng ID, ID trùng khác body phải xử lý nhất quán.
7. Producer retry sau timeout không làm side effect lặp lại; crash sau DB commit trước ACK được xử lý idempotent.
8. Đổi thứ tự event `payment.succeeded` và `payment.refunded` vẫn tuân state/version của đơn hàng.
9. Key ID lạ, khóa bị thu hồi, thuật toán ngoài allowlist và lỗi KMS đều không tạo bypass.
10. JSON có duplicate keys, sai UTF-8, payload cực lớn, số không hợp lệ và schema version lạ bị xử lý an toàn.
11. Gateway rewrite path/query không làm policy ký bị bỏ qua hoặc hiểu khác.
12. Event bị đưa vào DLQ và phát lại qua broker khác vẫn cần cùng cơ chế proof/authorization.
13. Log, trace và exception handler không tiết lộ secret hoặc payload nhạy cảm.
14. Consumer đã cập nhật key và consumer cache cũ đều tuân chính sách thu hồi trong thời hạn thiết kế.

Khi kiểm thử, dùng khóa thử nghiệm và dữ liệu giả; không cần công bố secret production. Ngoài unit test, nên có integration test từ producer đến consumer thật qua broker/gateway để thấy những thay đổi do proxy, encoding hoặc middleware gây ra.

## 17. Case study: webhook thanh toán mở quyền khóa học

### Bối cảnh

Một cổng thanh toán gửi webhook `payment.completed` cho ứng dụng học trực tuyến. Webhook chứa mã đơn hàng, tổng tiền và user ID. Ứng dụng dùng API gateway đưa thông điệp vào queue; enrollment worker nhận event và mở khóa học.

Một thiết kế ban đầu gặp bốn vấn đề:

- Gateway chỉ so IP nguồn của webhook, không kiểm tra MAC/chữ ký.
- Worker tin mọi message trong queue `payment-events` là hợp lệ.
- Event ID không được lưu; retry từ provider mở quyền lại và gửi email nhiều lần.
- Worker lấy tenant từ header nội bộ không được bảo vệ.

### Nhiệm vụ

1. Vẽ đường đi của event và liệt kê ranh giới tin cậy trong mỗi hop.
2. Quy định danh tính có quyền tạo `payment.completed`, các trường cần ký và thời hạn freshness.
3. Thiết kế bước verify raw body + chữ ký và xử lý header đã xác thực khi gateway chuyển vào queue.
4. Thiết kế event envelope có tenant, order ID, event ID, provider ID, timestamp và schema version; ràng buộc các trường được dùng để cấp quyền.
5. Xây transaction idempotent để không cấp khóa học hai lần dù provider retry hoặc broker redeliver.
6. Phân tích điều gì xảy ra nếu worker crash sau khi ghi quyền học nhưng trước khi ACK.
7. Đưa ra chính sách xử lý ký sai, trùng ID khác payload, replay ngoài TTL, provider đổi key hoặc gateway mất khả năng verify.

### Hướng giải tham khảo

```mermaid
flowchart LR
  P["Payment provider"] -->|Signed webhook| G["Webhook gateway"]
  G --> V["Verify signature + policy + time"]
  V -->|DENY| Q["Reject + audit"]
  V -->|Valid| M["Signed internal event / authenticated context"]
  M --> B["Broker with producer ACL"]
  B --> C["Enrollment consumer"]
  C --> E["Validate proof/context + tenant + order"]
  E --> D["Dedupe transaction + state check"]
  D --> U["Grant course access + outbox notification"]
```

Có thể chọn một trong hai kiến trúc rõ ràng:

- **End-to-end proof:** worker kiểm tra lại chữ ký của provider trên đúng raw payload được lưu cùng message; gateway không sửa payload đã ký. Nếu cần thêm metadata nội bộ, dùng envelope/bằng chứng nội bộ riêng.
- **Trusted gateway termination:** gateway xác minh provider, sau đó phát sự kiện nội bộ **mới**, được ký bởi gateway và chỉ được queue/consumer chấp nhận theo ACL + policy. Consumer phải biết bằng chứng này chứng minh điều gì, không giả định chữ ký gateway là chữ ký của provider. Gateway trở thành trust boundary đặc biệt cần bảo vệ.

Enrollment worker vẫn cần đối chiếu order ID, tenant và trạng thái thanh toán với dữ liệu nghiệp vụ đáng tin; không cấp quyền theo mỗi việc thấy event có chữ ký.

**Phân tích crash:** nếu quyền học đã được ghi nhưng ACK chưa gửi, retry phải tìm thấy sự kiện đã hoàn thành và trả ACK, không gửi lại email hay cấp lại quyền. Thường có thể dùng bảng inbox/dedupe có khóa duy nhất cùng transaction cấp quyền, kết hợp outbox cho thông báo.

### Gợi ý lưu trạng thái tối thiểu

```text
ProcessedEvent
  verified_sender_id       // danh tính đã xác minh, không lấy trực tiếp từ body
  message_id               // duy nhất trong phạm vi sender
  payload_digest           // SHA-256 của byte đã được xác thực
  tenant_id
  effect_key               // ví dụ order_id + enrollment_operation
  processing_state         // reserved, completed, rejected
  resulting_business_id
  first_seen_at
  completed_at
  retention_until
```

Unique constraint ví dụ trên `(verified_sender_id, message_id)` và ràng buộc nghiệp vụ độc lập trên `effect_key`. Cần xác định tính nguyên tử giữa trạng thái event và side effect; giữ lại thông tin chống replay phù hợp với tuổi thọ/hạn retry. Không thể xóa dedupe quá sớm nếu producer còn được phép retry cùng event sau TTL.

## 18. Checklist đánh giá kiến trúc trước khi triển khai

- [ ] Đã xác định đối tượng có thể phát message và hành động mà message kích hoạt.
- [ ] Đã vẽ ranh giới tin cậy qua client, API gateway, broker, consumer và secret store.
- [ ] Biết rõ cơ chế proof đang dùng: HMAC, chữ ký, mTLS hay kết hợp; hiểu giới hạn từng lớp.
- [ ] Ký/MAC đúng raw bytes hoặc canonical format được định nghĩa chặt; encoding nhất quán.
- [ ] Bảo vệ các trường quyết định quyền: event type, tenant, resource, audience, method/path khi cần.
- [ ] Không tin sender, key URL, algorithm hoặc tenant chỉ vì chúng nằm trong header tự khai.
- [ ] Key ID chỉ lookup trong allowlist; khóa tách theo sender/môi trường và có thể thu hồi.
- [ ] Timestamp, nonce, TTL, replay store và idempotency được thiết kế cho retry hợp lệ.
- [ ] Xử lý song song, crash, out-of-order, DLQ và redelivery không gây side effect lặp.
- [ ] Consumer kiểm tra authorization và schema sau khi xác minh danh tính.
- [ ] Lỗi verifier/KMS/replay store không tự mở đường bỏ kiểm tra.
- [ ] Có logging/telemetry vừa đủ để audit, không lộ secret hoặc payload nhạy cảm.
- [ ] Đã kiểm thử chữ ký sai, metadata bị sửa, replay, key rotation và parser differential.
- [ ] Có kế hoạch xử lý khi một sender hoặc signer bị chiếm.
- [ ] Trước production đã thử xuyên suốt từ producer đến side effect và ACK/notification.

## 19. Ghi nhớ

**Message authenticity và integrity là bảo đảm để bên nhận biết thông điệp đến từ đúng nguồn đã được xác thực, trên đúng nội dung và ngữ cảnh quan trọng.** Muốn thiết kế an toàn trong hệ thống phân tán, cần kết hợp bằng chứng mật mã với authorization, freshness, replay protection, idempotency và quản lý khóa. Khi các thành phần đi qua nhiều ranh giới tin cậy, verifier phải xác minh đúng đối tượng được thực thi, giới hạn quyền sender và xử lý lỗi theo hướng bảo vệ hệ thống. Ký đúng thông điệp là điểm khởi đầu; chỉ kiểm soát đầy đủ vòng đời xử lý mới ngăn được hành động giả mạo hoặc bị lặp ngoài ý muốn.
