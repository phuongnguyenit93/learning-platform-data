# Xác thực nguồn webhook bằng chữ ký và kiểm tra chống phát lại

## 1. Webhook đi vào hệ thống: một thông báo HTTP không tự trở thành sự thật

Một nền tảng bán hàng tích hợp với hãng vận chuyển. Khi giao một kiện thành công, hãng vận chuyển gọi webhook để báo:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json

{
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

Nếu server chỉ nhận JSON đúng cấu trúc rồi đổi trạng thái `SHP-9027` thành `DELIVERED`, bất kỳ ai biết URL này đều có thể thử **giả webhook**. Và kể cả thông điệp là thật, server vẫn có thể nhận **cùng một thông điệp nhiều lần** khi phía gửi retry do mất HTTP response.

Hai câu hỏi bảo mật khác nhau xuất hiện:

1. **Nguồn và tính toàn vẹn:** Thông điệp có thực sự được ký bởi một bên gửi mà hệ thống tin cậy, và những byte quan trọng có bị thay đổi không?
2. **Chống phát lại:** Đây có phải thông điệp mới trong giới hạn thời gian cho phép, hay một thông điệp cũ/hợp lệ được gửi lại để gây tác dụng phụ lần nữa?

Bài học **“Xác thực nguồn webhook bằng chữ ký và kiểm tra chống phát lại”** thuộc chương **Tác vụ dài, bất đồng bộ và webhook** của mô-đun `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu là thiết kế **hợp đồng giao tiếp giữa các hệ thống**: quy định chính xác cách bên gửi ký, bên nhận xác minh, giới hạn replay, công bố HTTP acknowledge và xử lý trường hợp event được giao lặp. Từ đó kết hợp bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

> **Nguyên tắc nền:** Chữ ký đúng chỉ chứng minh thông điệp hợp lệ theo **khóa và phạm vi tin cậy đã cấu hình**. Nó **không tự chứng minh** event chưa từng được xử lý, không bảo đảm event mới nhất, cũng không tự cấp quyền thay đổi mọi tài nguyên được nhắc tới.

## 2. Mô hình đe dọa: webhook có thể bị lợi dụng như thế nào?

### 2.1. Một webhook có nhiều thành phần do bên ngoài tác động

Webhook inbound đi từ một hệ thống đối tác, qua Internet, CDN/API gateway và tới service nội bộ:

```mermaid
flowchart LR
    P["Carrier webhook sender"] -->|"HTTPS POST"| G["Gateway / ingress"]
    A["Tác nhân gửi request giả"] -->|"HTTPS POST"| G
    G --> W["Webhook receiver"]
    W --> V["Signature + freshness verification"]
    V --> I[("Inbox / event dedup")]
    I --> Q[("Queue / outbox")]
    Q --> C["Business consumer"]
    C --> DB[("Shipment DB")]
```

Các ranh giới cần đánh giá:

- **Internet → ingress:** URL webhook có thể bị biết, scan hoặc gửi request từ nơi không mong đợi.
- **Ingress → ứng dụng:** body, header, proxy metadata và byte dữ liệu có thể bị chuẩn hóa khác nhau.
- **Credential → principal:** khóa/chứng thư dùng để ký phải ánh xạ tới **đúng bên gửi** theo cấu hình tin cậy.
- **Verified event → nghiệp vụ:** thông điệp có chữ ký đúng vẫn chứa ID, trạng thái và hành động cần **kiểm tra quyền nghiệp vụ**.
- **Đồng bộ → bất đồng bộ:** server có thể nhận event bền vững rồi trả `2xx` trước khi xử lý; queue có thể phát lại.
- **Consumer → database/dịch vụ khác:** xử lý lặp hoặc sai thứ tự có thể tạo tác dụng phụ trùng.

### 2.2. Những kiểu tấn công hoặc lỗi thường gặp

| Tình huống | Cách xảy ra | Kiểm soát chính |
| --- | --- | --- |
| **Giả nguồn** | Kẻ khác gọi đúng endpoint với body tự tạo | Xác thực chữ ký hoặc cơ chế sender authentication theo hợp đồng |
| **Sửa nội dung** | `shipmentId`/`status` bị đổi trên đường truyền hoặc trong chuỗi xử lý không đáng tin | Chữ ký bao phủ nội dung đã quy ước; TLS; xác minh trước xử lý |
| **Replay ngoài cửa sổ** | Gửi lại request đã ký từ ngày trước | Timestamp được ký và kiểm tra độ lệch |
| **Replay trong cửa sổ** | Gửi lại ngay một event hợp lệ khi timestamp còn mới | Dedup bằng event ID/message ID trong phạm vi tin cậy |
| **Delivery lặp hợp lệ** | Provider retry vì không nhận `2xx` | Idempotent consumer và durable inbox |
| **Event sai thứ tự** | `delivered` tới trước `in_transit` | Quy tắc version/sequence và state transition |
| **Giả tenant hoặc đối tượng** | Carrier A ký event tham chiếu shipment của carrier B | Object-level authorization và xác minh assignment |
| **Lộ secret** | Secret HMAC xuất hiện trong repository, log, environment leak | Secret manager, quyền tối thiểu và rotation |
| **DoS qua body** | Request cực lớn, JSON lồng sâu, signature invalid hàng loạt | Body/header limits, concurrency/rate limit, reject sớm |
| **Nhầm cách diễn giải** | Bên ký bytes khác với bên nhận dùng để verify | Hợp đồng signing input/canonicalization chính xác |

**Tấn công và giao lại hợp lệ cần được phân biệt.** Một bản tin lặp có thể do hệ thống gửi bình thường theo cơ chế *at-least-once delivery*, không nhất thiết do kẻ tấn công. Nhưng bên nhận vẫn phải ngăn **tác dụng phụ trùng** trong cả hai trường hợp.

## 3. HTTPS, IP allowlist, API key và chữ ký giải quyết những gì?

### 3.1. HTTPS không tự xác thực người gửi webhook ở cấp nghiệp vụ

HTTPS bảo vệ dữ liệu **trên chặng TLS** và thông thường giúp HTTP client xác minh server đích. Đối với webhook inbound, phía gửi kết nối tới server của bạn; việc server có certificate HTTPS hợp lệ **không chứng minh người gửi là hãng vận chuyển**.

Một request giả vẫn có thể sử dụng HTTPS:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json

{"eventId":"evt-fake","eventType":"shipment.delivered","shipmentId":"SHP-9027"}
```

Request có thể tới đúng máy chủ qua TLS mà **không được chấp nhận** vì thiếu chứng cứ bên gửi.

### 3.2. IP allowlist là lớp bổ sung, không phải bằng chứng mật mã hoàn chỉnh

Giới hạn dải IP nguồn do provider công bố có thể giảm bề mặt tấn công. Tuy nhiên:

- Provider có thể thay đổi dải IP hoặc gửi qua hạ tầng dùng chung.
- Reverse proxy có thể chuyển request làm IP tại backend không còn là IP gốc.
- `X-Forwarded-For` do Internet client tự gán **không đáng tin** nếu gateway không chuẩn hóa.
- Nhiều tác nhân có thể dùng cùng một mạng/proxy.

Do đó, IP allowlist có thể **bổ trợ** chữ ký, nhưng không tự thay thế xác minh rằng **nội dung cụ thể** do một bên có quyền ký phát ra.

### 3.3. API key trong header khác chữ ký message

Nếu webhook gửi `X-API-Key: <secret>`, bên nhận có thể xác thực credential theo một cơ chế bearer: ai giữ key có thể gửi yêu cầu. Nhưng key không trực tiếp ràng buộc **byte body, timestamp và ID event** theo một thông điệp ký. Nếu có yêu cầu message authenticity/integrity mạnh, một chữ ký HMAC hoặc chữ ký bất đối xứng được thiết kế đúng thường phù hợp hơn.

Điều đó **không có nghĩa API key luôn vô dụng**; một hợp đồng có thể kết hợp mTLS, API key, chữ ký và policy để đạt mức bảo vệ cần thiết. Cần biết **mỗi thành phần chứng minh điều gì**.

### 3.4. mTLS và message signature khác nhau

**mTLS** có thể xác thực danh tính workload ở **kênh kết nối** bằng certificate và private key của client. **Message signature** gắn tính xác thực/toàn vẹn với dữ liệu event theo signing input đã quy định.

Nếu gateway kết thúc mTLS rồi đẩy event tới queue, backend có thể không tự thấy client certificate ban đầu; cần truyền ngữ cảnh đã xác minh qua ranh giới tin cậy. Một chữ ký message có thể được xác minh lại bởi thành phần nhận event nếu hợp đồng/khóa phù hợp. Không mặc định TLS hoặc một chữ ký có thể **thay thế mọi lớp**.

## 4. Chữ ký HMAC: cách đơn giản và phổ biến khi hai bên chia sẻ secret

### 4.1. HMAC hoạt động ở mức khái niệm

**HMAC** là mã xác thực thông điệp dùng **khóa bí mật chung** với hàm băm như SHA-256. Bên gửi và bên nhận có cùng secret:

```text
signingInput = timestamp + "." + rawBodyBytes
signature = HMAC-SHA256(sharedSecret, signingInput)
```

`rawBodyBytes` là **dãy byte chính xác** theo hợp đồng; `timestamp` trong ví dụ được mã hóa ASCII dưới dạng giây từ Unix epoch. Dấu `"."` là byte ASCII 0x2e. Thứ tự, dấu phân cách, encoding và những field được ký **phải được xác định chính xác**, không có một công thức chung cho mọi webhook provider.

Ví dụ minh họa header:

```http
POST /v1/webhooks/carrier-events HTTP/1.1
Host: commerce.example.test
Content-Type: application/json
X-Webhook-Timestamp: 1795766400
X-Webhook-Id: evt-carrier-0192
X-Webhook-Key-Id: carrier17-key-2026-11
X-Webhook-Signature: v1=<hex-hmac-sha256>

{"eventId":"evt-carrier-0192","eventType":"shipment.delivered","shipmentId":"SHP-9027"}
```

Ở ví dụ này, `v1=<hex-hmac-sha256>` là **placeholder**, không phải chữ ký có thể dùng thật. Giá trị header và tên trường là **hợp đồng giả định của bài học**; khi tích hợp với provider thật phải theo đúng định dạng của provider, không tự đổi header hoặc signing string.

### 4.2. Khi nào HMAC bảo vệ được nội dung?

Nếu kẻ tấn công **không biết shared secret**, việc sửa một byte trong phần được ký sẽ khiến HMAC dự kiến đổi, và request sửa đổi sẽ bị từ chối khi bên nhận verify đúng.

Tuy nhiên:

- Nếu **secret bị lộ**, người khác có thể tạo HMAC hợp lệ; cần rotation và xử lý sự cố.
- Bên nhận biết secret cũng có thể **tạo chữ ký**, nên HMAC **không tạo tính chống chối bỏ** giữa hai bên cùng chia sẻ secret.
- Nếu signing input **không bao phủ timestamp, ID hoặc những trường có ảnh hưởng nghiệp vụ**, kẻ khác có thể thay phần không ký mà không làm chữ ký sai.
- HMAC **không mã hóa** payload. Nội dung vẫn có thể đọc được bởi bên có quyền nhìn request; cần TLS và data handling phù hợp để bảo mật trên đường truyền.

### 4.3. Một webhook contract HMAC cần ghi chi tiết gì?

| Mục | Quy định cần có | Ví dụ minh họa |
| --- | --- | --- |
| Thuật toán | Hàm MAC, version cố định; không để client tự chọn thuật toán tùy ý | HMAC-SHA256, `v1` |
| Key | Ai cấp, lưu, thu hồi và định danh phiên bản key | `X-Webhook-Key-Id` ánh xạ từ cấu hình provider |
| Input được ký | Những byte cụ thể, thứ tự và delimiter | ASCII timestamp + `"."` + raw UTF-8 body bytes |
| Timestamp | Đơn vị và dạng biểu diễn | Unix seconds, không dùng ms |
| Header chữ ký | Encoding, chữ hoa/thường, prefix | `v1=<lowercase-hex>` |
| Tái thử | Có ký lại mỗi lần delivery không? | Chính sách phải nêu |
| Replay window | Thời gian chấp nhận chênh lệch với đồng hồ server | Ví dụ ±5 phút |
| Event ID | Trường nào định danh logical event? | `eventId` trong signed JSON body |
| Phạm vi tenant/provider | Secret nào áp dụng cho sender nào? | Key của `carrier-17` không dùng cho carrier khác |
| Rotation | Thời gian hai khóa hợp lệ, cách ngừng tin khóa cũ | Hai phiên bản key có thời gian chồng lấp giới hạn |
| Lỗi | Cách trả HTTP khi chữ ký sai, event cũ, event trùng | Status/code theo contract |

**±5 phút chỉ là giá trị học tập.** Cửa sổ thực tế phải xét clock skew, độ trễ delivery, retry policy và mức rủi ro; càng rộng càng tăng thời gian bản tin bị đánh cắp có thể bị replay, trừ khi có dedup bền vững.

## 5. Chữ ký bất đối xứng: sender giữ private key, receiver giữ public key

Một số webhook provider dùng chữ ký số bất đối xứng (ví dụ cơ chế dựa trên Ed25519 hoặc RSA-PSS theo contract), thay vì secret HMAC dùng chung.

```mermaid
flowchart LR
    S["Sender: private signing key"] -->|"Ký signing input"| E["Webhook event + signature"]
    E --> R["Receiver"]
    K["Trusted public key / JWKS theo cấu hình"] -->|"Xác minh"| R
    R --> D{"Chữ ký + policy hợp lệ?"}
    D -->|Có| P["Tiếp tục freshness, dedup, authorization"]
    D -->|Không| X["Từ chối"]
```

### 5.1. Khác biệt với HMAC

| Tiêu chí | HMAC với shared secret | Chữ ký bất đối xứng |
| --- | --- | --- |
| Bên ký | Mọi bên có shared secret | Bên giữ private key |
| Bên kiểm tra | Cần shared secret | Cần public key được tin cậy |
| Có phải giữ bí mật khóa tại receiver? | **Có** | Public key thường **không** bí mật |
| Lộ khóa kiểm tra ở receiver | Có thể tạo chữ ký giả nếu HMAC secret lộ | Lộ public key không tự cho phép ký |
| Quản lý vòng đời | Secret rotation và phân phối an toàn tới hai phía | Public key distribution/trust, private key protection, rotation |
| Nguy cơ sai | Nhầm byte ký/secret, replay, timing, key sharing | Nhầm thuật toán/public key, chain trust, replay |

Chữ ký bất đối xứng **không tự chống replay**; một chữ ký hợp lệ trên bản tin cũ vẫn là chữ ký hợp lệ. Cần timestamp, event ID, state transition và dedupe theo contract.

### 5.2. Không để request tự quyết định khóa nào đáng tin

Một request có thể mang `keyId` để hỗ trợ rotation. Nhưng `keyId` là dữ liệu do bên ngoài cung cấp cho đến khi chữ ký được xác minh; chỉ dùng nó để **chọn từ tập khóa đã tin cậy cho provider/tenant đã cấu hình**, không biến một URL tùy ý trong header thành nguồn tải public key được tin cậy.

Nếu hệ thống dùng JWKS hoặc một endpoint công bố public key, cần lấy từ **issuer/URL cố định được cấu hình**, có giới hạn cache, TTL, network policy và rotation phù hợp; không tải khóa từ bất cứ đường dẫn nào mà request chỉ tới. Đây cũng là ranh giới chống SSRF và giả mạo chuỗi tin cậy.

### 5.3. Chữ ký message không thay thế authorization

Ngay cả khi chữ ký được kiểm bằng public key của `carrier-17`, event có `shipmentId` thuộc `carrier-18` vẫn phải bị từ chối ở tầng nghiệp vụ. Chữ ký chứng minh **nguồn event theo khóa**, không có nghĩa sender được sửa trạng thái của mọi shipment.

## 6. Ranh giới byte: ký trên raw body hay JSON đã parse?

### 6.1. JSON tương đương về dữ liệu có thể khác về bytes

Hai body sau có thể cho cùng object sau khi parse:

```json
{"eventId":"evt-0192","status":"DELIVERED"}
```

```json
{
  "status": "DELIVERED",
  "eventId": "evt-0192"
}
```

Nhưng thứ tự field, khoảng trắng, newline và biểu diễn Unicode khác nhau làm **dãy byte khác nhau**. Nếu provider ký **raw body bytes**, receiver không được:

```text
body = JSON.parse(httpRequest.body)
canonical = JSON.stringify(body)
verifyHmac(timestamp + "." + canonical) // Có thể khác bytes gốc
```

JSON parse rồi serialize lại có thể khiến chữ ký của request hợp lệ **không khớp** dù object mang cùng ý nghĩa. Ngược lại, tự chọn một cách chuẩn hóa không thống nhất có thể tạo những trường không được ràng buộc đúng với dữ liệu cuối.

### 6.2. Luồng xác minh đúng theo contract ký raw body

```mermaid
sequenceDiagram
    participant P as Provider
    participant G as Gateway
    participant R as Webhook Receiver
    participant Q as Durable Inbox
    P->>P: Tạo body bytes và HMAC(timestamp + "." + body)
    P->>G: HTTPS POST + timestamp + signature
    G->>R: Chuyển raw body theo hợp đồng, không sửa bytes đã ký
    R->>R: Giới hạn kích thước và kiểm tra metadata
    R->>R: Xác minh HMAC trên raw bytes nhận được
    R->>R: Chỉ sau verify: parse JSON, validate schema/policy
    R->>Q: Ghi event đã xác minh + dedup
    Q-->>R: Commit
    R-->>P: 2xx acknowledgment
```

Nếu gateway giải nén/chuyển encoding, thay newline hoặc tự sửa JSON **trước khi ứng dụng có raw bytes cần verify**, phải thiết kế lại điểm xác minh hoặc có một quy tắc signing canonicalization rõ ràng phù hợp với hạ tầng. **Không chỉ ghi “verify payload” trong tài liệu**; phải biết payload byte nào được ký và byte nào được kiểm.

### 6.3. Content-Encoding, charset và duplicate JSON keys

Những chi tiết có thể gây khác biệt giữa sender và receiver:

- Request có `Content-Encoding: gzip`: chữ ký bao phủ dữ liệu nén hay dữ liệu sau giải nén?
- Body UTF-8 có ký tự tiếng Việt, escape sequence hoặc Unicode normalization khác nhau.
- JSON có field trùng khóa, ví dụ hai `eventId`; parser và canonicalizer có thể chọn giá trị khác nhau.
- Header có nhiều giá trị signature/timestamp, giá trị bị nối hoặc ghi đè bởi proxy.
- Form data và multipart có boundary khác dù dữ liệu logic giống nhau.
- Giới hạn body, số header và JSON depth không nhất quán giữa gateway và service.

**Hợp đồng phải có quy tắc dứt khoát**; implementation nên từ chối biểu diễn mơ hồ thay vì để gateway verify một dữ liệu còn backend xử lý dữ liệu khác. Nếu provider dùng **canonical JSON hoặc ký trường**, cả hai bên phải theo đúng thuật toán canonicalization; không tự thay thành raw body signing.

### 6.4. Raw body vẫn phải bị giới hạn kích thước

Giữ raw bytes để verify **không có nghĩa đọc không giới hạn**. Một attacker có thể gửi body nhiều gigabyte với chữ ký sai. Server cần giới hạn Content-Length/body size, thời gian đọc, số connection/concurrency và cân nhắc streaming HMAC theo hợp đồng, thay vì buffer toàn bộ request không kiểm soát.

## 7. Timestamp được ký: chống replay ngoài cửa sổ thời gian

### 7.1. Vì sao timestamp phải nằm trong phần được ký?

Giả sử chỉ body được ký, còn header timestamp không được đưa vào HMAC. Kẻ có bản tin cũ và chữ ký hợp lệ có thể tự đổi timestamp thành hiện tại rồi vượt qua kiểm tra thời gian. Vì vậy, trong thiết kế HMAC ví dụ, chữ ký phải gắn **timestamp cùng raw body**:

```text
signedBytes = ASCII(timestamp) || ASCII(".") || rawBodyBytes
expectedSignature = HMAC-SHA256(secret, signedBytes)
```

Trong một số provider thực tế, timestamp nằm trong header chữ ký với cấu trúc riêng hoặc signing string khác; điều kiện quan trọng là **giá trị dùng để kiểm tra freshness phải được bảo vệ toàn vẹn**.

### 7.2. Kiểm tra cửa sổ thời gian

Giả sử server nhận `timestampSeconds` và đồng hồ `nowSeconds`, cùng đơn vị Unix seconds. Một chính sách minh họa:

```text
allowedPastAgeSeconds = 300
allowedFutureSkewSeconds = 60

if timestampSeconds < nowSeconds - allowedPastAgeSeconds:
    reject("EVENT_TOO_OLD")

if timestampSeconds > nowSeconds + allowedFutureSkewSeconds:
    reject("EVENT_FROM_FUTURE")
```

Lý do:

- **Quá cũ:** một request có chữ ký hợp lệ bị lấy cắp không thể được tái phát tùy ý sau nhiều giờ/ngày.
- **Quá xa tương lai:** tránh đồng hồ gửi bị sai hoặc người tấn công tạo timestamp vượt quá dự kiến.
- **Clock synchronization:** hệ thống gửi/nhận cần đồng hồ được đồng bộ (ví dụ NTP với cấu hình phù hợp); nếu lệch quá lớn, event hợp lệ có thể bị loại.

Các ngưỡng **300s và 60s chỉ là ví dụ**. Chính sách có thể đối xứng hoặc bất đối xứng theo SLA, đường truyền và mức rủi ro. Nếu sender có thể hợp lệ gửi event trễ nhiều giờ, **đừng chỉ mở cửa sổ vô hạn**; cần phân biệt **thời điểm event xảy ra** với **thời điểm webhook delivery được ký**.

### 7.3. `occurredAt` khác timestamp ký của lần delivery

Trong JSON có thể có `occurredAt` thể hiện nghiệp vụ: kiện được giao lúc 09:00. Provider có thể gửi thông báo lúc 09:05 hoặc retry lúc 10:00. Vì vậy:

| Trường thời gian | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| `occurredAt` | Sự kiện nghiệp vụ xảy ra lúc nào | Audit, state transition và ordering theo domain |
| `X-Webhook-Timestamp` | Thời điểm tạo chữ ký/lần delivery theo contract | Freshness của HTTP message |
| `receivedAt` | Bên nhận ghi nhận arrival lúc nào | Theo dõi delay và vận hành |
| `processedAt` | Business consumer xử lý xong lúc nào | Độ trễ queue, auditing |

Nếu bên gửi **giữ nguyên signature và timestamp của lần đầu** cho mọi lần retry, retry hợp lệ sau cửa sổ có thể bị từ chối. Hợp đồng phải nêu provider **ký lại mỗi delivery** hay yêu cầu cơ chế retry khác; phía nhận không nên vô hiệu hóa freshness chỉ để né một cấu hình chưa thống nhất.

### 7.4. Một request hợp lệ vẫn có thể bị replay ngay lập tức

Nếu timestamp vừa được ký và chưa quá 5 phút, attacker giữ **nguyên request bytes, timestamp và signature** có thể gửi lại ngay, không cần biết secret. Signature verification **vẫn PASS** vì dữ liệu chưa bị sửa và còn trong cửa sổ.

Đây là lý do **timestamp không đủ**. Cần một **định danh event / delivery** và cơ chế dedup, cũng như xử lý nghiệp vụ lũy đẳng.

## 8. Event ID, delivery ID và replay protection thực sự

### 8.1. Ba loại định danh khác nhau

| Định danh | Đại diện cho | Khi provider retry |
| --- | --- | --- |
| **Event ID** | Một **sự kiện logic** do provider tạo | Thường giữ nguyên nếu là cùng event |
| **Delivery ID** | Một lần gửi HTTP cụ thể | Có thể thay đổi ở mỗi attempt |
| **Business resource ID** | Tài nguyên được nói tới, như `SHP-9027` | Nhiều event khác nhau có thể cùng resource |

Đừng dùng `shipmentId` làm khóa dedup cho mọi webhook: một shipment hợp lệ có thể phát các event `created`, `picked_up`, `in_transit` và `delivered`. Nếu “đã xử lý shipment này” thì các cập nhật tiếp theo bị bỏ qua.

Tương tự, chỉ dedup theo **delivery ID** có thể không chặn việc cùng **event logic** được gửi bằng nhiều delivery ID. Hợp đồng với provider cần xác định **định danh nào ổn định qua các lần retry**.

### 8.2. Event ID phải nằm trong dữ liệu được xác thực

Nếu `eventId` nằm trong **body đã ký**, hoặc trong metadata **được đưa vào signing input**, receiver có thể tin rằng giá trị đó thuộc thông điệp đã xác minh.

Nếu `X-Webhook-Id` là header **không được ký** còn body chỉ chứa status, một bên trung gian có thể thay header ID mà không ảnh hưởng chữ ký. Vì vậy, receiver **không thể dùng header ID chưa xác thực** như khóa chống replay đáng tin cậy.

Trong API mẫu của bài, `eventId` nằm trong JSON body đã ký. `X-Webhook-Id` có thể là bản sao hữu ích cho logging, nhưng sau verify phải **đối chiếu** hai giá trị hoặc chọn duy nhất body là nguồn sự thật. Đừng tin bản header vì nó “trông giống UUID”.

### 8.3. Chọn phạm vi dedup: provider + event ID

Ví dụ:

```text
dedupScope = verifiedProviderId + ":" + signedEventId
```

Nếu `carrier-17` và `carrier-18` đều tình cờ dùng `eventId=evt-0192`, chúng không phải cùng sự kiện. Ngược lại, trong cùng provider, một event logic được retry phải ánh xạ tới **cùng dedup key**.

Một hệ thống có thể cần thêm product/account namespace theo contract của provider. Quy tắc không được suy bừa từ một trường `tenantId` do request tự khai; **provider identity phải được xác minh bằng key/certificate/policy trước**.

### 8.4. TTL replay window và TTL dedup là hai chính sách

- **Signature timestamp window** giới hạn **tuổi của một delivery được ký**.
- **Dedup retention** quyết định **bao lâu bên nhận nhớ rằng một event logic đã được tiếp nhận/xử lý**.

Nếu mỗi lần retry được provider ký lại với timestamp mới, một event logic cũ có thể có **signature tươi**. Vì vậy retention dedup thường cần đủ dài theo **thời gian retry/delivery mà provider cam kết**, không tự đặt bằng 5 phút của cửa sổ chữ ký.

Nếu provider cho phép replay lịch sử thủ công sau nhiều ngày, cần cơ chế event identity và reconciliation bền vững hơn; không thể hứa “chống mọi replay mãi mãi” chỉ với một cache TTL ngắn.

## 9. Luồng kiểm tra nhiều lớp cho webhook inbound

Một trình tự phòng vệ hợp lý cho HMAC theo raw-body contract:

```mermaid
flowchart TD
    A["Nhận HTTP POST"] --> B{"Method/route, TLS, size và header hợp lệ?"}
    B -->|Không| X["Từ chối + metric tối thiểu"]
    B -->|Có| C["Lấy raw body bytes trong giới hạn"]
    C --> D{"Key ID thuộc tập provider đã cấu hình?"}
    D -->|Không| X
    D -->|Có| E["Xác minh HMAC/ chữ ký đúng thuật toán"]
    E -->|Sai| X
    E -->|Đúng| F{"Timestamp đã ký còn trong window?"}
    F -->|Không| Y["Từ chối replay cũ / clock skew"]
    F -->|Có| G["Parse và validate event schema"]
    G --> H{"Sender có quyền với resource và action?"}
    H -->|Không| Z["Từ chối business authorization"]
    H -->|Có| I{"Event ID đã tồn tại trong durable inbox?"}
    I -->|Trùng| J["Không xử lý lại; ACK theo contract"]
    I -->|Chưa| K["Ghi nhận bền vững, atomic dedup"]
    K --> L["ACK 2xx khi đã đạt cam kết nhận"]
    L --> M["Worker xử lý event idempotently"]
```

**Có thể điều chỉnh thứ tự cho hiệu năng và bảo mật**, nhưng một số bất biến cần giữ:

- Không thực thi nghiệp vụ trước khi **xác minh nguồn và quyền**.
- Không tin `eventId`/`tenantId` từ body chưa ký để đưa ra quyết định quyền.
- Không parse thành object rồi **serialize lại** khi contract yêu cầu HMAC trên raw bytes.
- Không trả ACK thành công khi **chưa đạt điều kiện tiếp nhận mà hợp đồng cam kết**.
- Không xử lý cùng event logic hai lần do check dedup không nguyên tử.

Với request quá lớn hoặc metadata không hợp lệ, có thể từ chối sớm trước crypto để bảo vệ tài nguyên. Những kiểm tra sơ bộ đó **không có nghĩa đã xác minh danh tính**.

## 10. Mã giả xác minh HMAC đúng phạm vi

### 10.1. Pseudocode nhận và xác minh

```text
function verifyWebhook(httpRequest):
    require POST on configured webhook route
    require TLS at trusted ingress and bounded request size

    timestampText = parseExactlyOneHeader("X-Webhook-Timestamp")
    signatureText = parseExactlyOneHeader("X-Webhook-Signature")
    keyId = parseExactlyOneHeader("X-Webhook-Key-Id")
    rawBody = readRawBodyBytes(maxBytes = configuredBodyLimit)

    reject ambiguous, malformed or unsupported header format
    reject non-integer timestamp or unexpected time unit
    reject unexpected signature version or invalid hex length/encoding

    verifiedProviderConfig = lookupTrustedProviderKey(keyId)
    if no configured key:
        reject with generic authentication failure

    signingInput = ASCII(timestampText) || ASCII(".") || rawBody
    expectedMac = HMAC_SHA256(
        verifiedProviderConfig.sharedSecret,
        signingInput
    )

    suppliedMac = strictHexDecode(signatureText after "v1=")
    if length(suppliedMac) != length(expectedMac):
        reject authentication

    if not constantTimeEqual(expectedMac, suppliedMac):
        reject authentication

    timestampSeconds = parseUnixSeconds(timestampText)
    if outsideConfiguredPastAndFutureWindow(timestampSeconds, nowUTC()):
        reject stale_or_future_delivery

    event = parseJsonStrictly(rawBody)
    validateEventSchema(event)
    verifySenderResourceAuthorization(
        verifiedProviderConfig.providerId, event
    )
    return VerifiedWebhook(verifiedProviderConfig.providerId, event, rawBody)
```

Đây là **mã giả khái niệm**, không phải code copy-paste. Trong hệ thống thật:

- Dùng thư viện mật mã chuẩn; **không tự viết HMAC** hoặc phép so sánh byte bằng một vòng lặp dừng ngay khi gặp byte khác.
- **Constant-time comparison** giúp giảm nguy cơ suy đoán signature qua thời gian; kiểm tra encoding và độ dài trước khi so sánh, tránh các lỗi API khi hai buffer có độ dài khác nhau.
- Chọn **khóa từ cấu hình đáng tin**; không chấp nhận request truyền secret hoặc URL lấy secret.
- Kiểm soát số phiên bản key thử verify và số request sai để tránh dùng crypto thành nguồn DoS.
- Không log secret, MAC nguyên văn hoặc body chứa dữ liệu cá nhân để debug.

### 10.2. Vì sao không so sánh chữ ký bằng `===` trên chuỗi?

```text
if receivedSignature == expectedSignature:
    accept()
```

So sánh thông thường có thể **dừng sớm tại vị trí khác đầu tiên** hoặc có hành vi thời gian khó dự đoán theo runtime. Với dữ liệu nhạy cảm như MAC/signature, nên dùng hàm so sánh **constant-time** do nền tảng cung cấp khi phù hợp. Điều đó không bảo đảm toàn bộ ứng dụng “constant-time tuyệt đối”, nhưng là một biện pháp cần thiết cùng kiểm soát lỗi và logging.

### 10.3. Tránh “algorithm confusion”

Không triển khai:

```text
algorithm = request.headers["X-Algorithm"]
verifyWithAnyAlgorithm(algorithm, request.signature)
```

vì request chưa được xác thực có thể chọn một thuật toán yếu hoặc kích hoạt nhánh xác minh không dự kiến. Bên nhận cần **allowlist phiên bản chữ ký và thuật toán được cấu hình cho provider**; nâng cấp thuật toán phải có chính sách và kiểm thử tương thích.

### 10.4. Không tự gán ý nghĩa cho signature header của provider thật

Có provider ký toàn bộ raw body, có provider ký timestamp + body, có provider ký request target hoặc dùng header với **nhiều chữ ký đồng thời** để phục vụ rotation. Một số provider dùng định dạng `t=...,v1=...`, số khác dùng prefix hoặc base64. Không lấy pseudocode trong bài làm tiêu chuẩn thay thế hướng dẫn của provider. **Chính hợp đồng ký của đối tác mới là nguồn sự thật**.

## 11. Chống xử lý trùng bằng durable inbox và kiểm soát đồng thời

### 11.1. Lỗi “SELECT rồi INSERT” khi hai delivery cùng đến

Nếu hai instance webhook receiver cùng nhận `evt-carrier-0192` trong một thời điểm:

```text
Receiver A: SELECT eventId -> chưa tồn tại
Receiver B: SELECT eventId -> chưa tồn tại
Receiver A: cập nhật shipment = DELIVERED
Receiver B: cập nhật shipment = DELIVERED
Receiver A: đánh dấu event đã xử lý
Receiver B: đánh dấu event đã xử lý
```

Khi cập nhật chỉ đặt cùng giá trị, dữ liệu shipment có thể trông đúng; nhưng nếu logic đồng thời gửi email, trừ phí, thưởng điểm hoặc tạo invoice, **tác dụng phụ có thể chạy hai lần**. **Kiểm tra trùng ở bộ nhớ mỗi instance** cũng không đủ vì instance khác không chia sẻ trạng thái.

Cần một cơ chế có tính nguyên tử/nhất quán theo phạm vi được bảo vệ. Một ví dụ là **durable inbox** với unique constraint theo `(provider_id, event_id)`:

```sql
CREATE TABLE webhook_inbox (
  provider_id      VARCHAR(100) NOT NULL,
  event_id         VARCHAR(200) NOT NULL,
  payload_digest   VARCHAR(128) NOT NULL,
  received_at      TIMESTAMP NOT NULL,
  processing_state VARCHAR(30) NOT NULL,
  PRIMARY KEY (provider_id, event_id)
);
```

Schema trên chỉ để minh họa; lựa chọn kiểu dữ liệu, độ dài, timezone, transaction và index tùy DBMS. `payload_digest` có thể giúp phát hiện **cùng event ID nhưng body khác**; digest không tự là authentication và không thay thế HMAC/signature của webhook.

### 11.2. Giữ hành vi atomic ở điểm tiếp nhận

Một quy trình minh họa:

```text
function receiveWebhook(request):
    verified = verifyWebhook(request)       // nguồn, bytes, timestamp, policy
    event = verified.event
    dedupKey = (verified.providerId, event.eventId)

    begin transaction
        inserted = insertInboxIfAbsent(
            dedupKey,
            payloadDigest = digestOfLogicalEvent(event),
            state = "RECEIVED"
        )

        if not inserted:
            existing = loadInbox(dedupKey)
            if not sameLogicalEvent(existing, event):
                recordSecurityConflictWithoutReprocessing()
                return conflictOrQuarantineAccordingToContract()
            return acknowledgedDuplicateAccordingToContract()

        writeOutboxWorkItem(dedupKey)
    commit transaction

    return durableAcceptedResponse()
```

**Ý tưởng chính:** bản ghi inbox và ý định xử lý bất đồng bộ cần **cùng đạt trạng thái bền vững** trước ACK. Nếu ghi inbox thành công nhưng mất job vì hai thao tác không nhất quán, provider nhận `2xx` trong khi event không bao giờ được xử lý. Một transactional outbox hoặc cơ chế queue transaction/bảo đảm tương đương có thể giúp khắc phục.

Pseudocode cần được triển khai với **unique constraint/locking hoặc công cụ có bảo đảm tương đương**, không đơn thuần dựa vào một `SELECT` trước khi `INSERT`. Khi phát hiện bản ghi đã tồn tại, việc kết thúc transaction và trả ACK phải theo semantics của framework/DB; không giả định có thể thoát giữa transaction mà không đóng hoặc rollback đúng.

### 11.3. Đã ACK không nghĩa đã áp dụng nghiệp vụ

Receiver có thể trả `200`, `202` hoặc `204` khi đã **tiếp nhận theo mức cam kết** và đặt event vào đường xử lý tin cậy. Nếu nghiệp vụ kéo dài, `202 Accepted` có thể phù hợp sau khi đã lưu bền vững nhưng chưa cập nhật shipment.

```mermaid
sequenceDiagram
    participant P as Carrier Provider
    participant R as Webhook Receiver
    participant I as Durable Inbox
    participant Q as Worker Queue
    participant B as Business Service
    P->>R: Event E + chữ ký
    R->>R: Verify signature, timestamp, sender rights
    R->>I: Atomic insert (provider,E) và outbox
    I-->>R: Commit
    R-->>P: 202 Accepted / 2xx theo hợp đồng
    I->>Q: Event E được phát từ outbox
    Q->>B: Process E (có thể giao lặp)
    B->>B: Idempotent business transition
    B-->>Q: Kết quả / ACK nội bộ
```

Thông thường **`2xx` thông báo cho sender rằng delivery đã được chấp nhận** theo hợp đồng provider–receiver. Nó **không nhất thiết** chứng minh event đã tạo mọi side effect downstream. Nếu bên gửi yêu cầu ACK chỉ sau xử lý nghiệp vụ hoàn tất, hai bên phải mô tả chính sách khác và cân nhắc timeout/delivery retry.

### 11.4. Record trùng nhưng nội dung khác

Nếu hai webhook đều có `eventId=evt-0192` trong cùng provider nhưng một thông báo `DELIVERED`, thông báo kia `CANCELLED`, receiver không nên:

- Bỏ qua sự khác biệt như trùng hoàn toàn nếu không có bảo đảm event ID là bất biến.
- Tự chọn thông điệp mới nhất theo thời gian nhận mà không kiểm tra sự thật nghiệp vụ.
- Thực thi cả hai như hai event độc lập với cùng ID.

Nên đánh dấu **conflict/quarantine**, lưu chứng cứ kỹ thuật tối thiểu, kiểm tra contract với provider và đối soát nếu cần. **Nếu provider ký lại một event logic với timestamp delivery khác**, raw bytes của hai delivery có thể khác nhưng **event payload logic giống nhau**; không dùng hash nguyên HTTP body để kết luận “khác event” khi contract chỉ bảo đảm ID logic bất biến.

### 11.5. Thời hạn lưu dedup và quá trình dọn dẹp

Một hệ thống phải cân đối:

- **Retention của provider:** provider retry tối đa bao lâu?
- **Khả năng replay thủ công:** provider có API gửi lại event cũ theo yêu cầu không?
- **Tính bất biến nghiệp vụ:** sự kiện có thể kích hoạt thanh toán, tạo nhãn, gửi thông báo hay chỉ cập nhật snapshot?
- **Dung lượng:** hàng triệu event ID cần chính sách partition/archival phù hợp.

Không xóa bản ghi `RECEIVED` đang chờ xử lý chỉ vì đến hạn TTL, khiến một delivery mới được coi là chưa gặp và kích hoạt tác dụng phụ song song. Cần phân biệt **chính sách lưu bằng chứng dedup** với **vòng đời công việc đang xử lý**.

## 12. Chống replay không thay thế idempotency nghiệp vụ

### 12.1. Sự kiện hợp lệ có thể được gửi nhiều lần với ID khác nhau

Ví dụ provider phát hai event logic khác nhau:

```json
{
  "eventId": "evt-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

và:

```json
{
  "eventId": "evt-0193",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

Nếu provider thực sự gửi hai event khác ID nhưng cùng phản ánh **một lần giao hàng**, dedup chỉ theo event ID **không bảo đảm** tránh hai lần cộng thưởng cho khách. Cần xác định **business idempotency key** hoặc trạng thái chuyển đổi đơn hướng cho side effect có thể lặp.

### 12.2. Xử lý chuyển trạng thái lũy đẳng

Một quy tắc nghiệp vụ minh họa:

```text
shipment = loadShipmentInAuthorizedScope(event.shipmentId, sender)

if shipment.status == "DELIVERED":
    acknowledgeNoChangeIfSameConfirmedDelivery(event)
else if allowedTransition(shipment.status, "DELIVERED", sender):
    atomicallySetDeliveredAndRecordBusinessEvent(event)
else:
    rejectOrQuarantineBusinessConflict(event)
```

Nhưng **kiểm tra rồi cập nhật không nguyên tử** vẫn có race. Nếu việc chuyển sang `DELIVERED` kích hoạt một phần thưởng hoặc hóa đơn, cần bảo vệ “chỉ tạo tác dụng phụ một lần” bằng transaction, unique constraint hoặc cơ chế idempotent phù hợp với nghiệp vụ.

Ví dụ:

```sql
-- Mô hình minh họa, cần thêm các điều kiện quyền và trạng thái.
UPDATE shipments
SET status = 'DELIVERED',
    version = version + 1
WHERE id = :shipment_id
  AND assigned_carrier_id = :verified_carrier_id
  AND status = 'IN_TRANSIT';
```

Kiểm tra số hàng cập nhật giúp xác định có chuyển trạng thái hay không. Tuy nhiên nếu các trạng thái khác cũng cho phép chuyển, phải dùng **state machine thực của API**, không chỉ một điều kiện cố định. Với phần thưởng hoặc outbox, cần ghi hiệu ứng đó **nhất quán cùng quyết định chuyển trạng thái**.

### 12.3. Event được ký đúng vẫn có thể lỗi thời

Giả sử shipment đã `DELIVERED`, nhưng hệ thống nhận webhook `IN_TRANSIT` đến muộn. Chữ ký hoàn toàn hợp lệ; nó không chứng minh trạng thái này vẫn là mới nhất.

Nếu provider cung cấp sequence/version **đáng tin cho một stream**, receiver có thể so phiên bản tại điểm ghi. Nếu provider chỉ có `occurredAt`, cần cân nhắc clock skew, quy tắc chuyển trạng thái và đối soát với nguồn có thẩm quyền. **Thời điểm nhận HTTP không phải thứ tự nghiệp vụ chắc chắn.**

Một mô hình sequence minh họa:

```text
if event.sequence <= stored.providerSequence:
    acknowledgeOldOrDuplicateWithoutApplying()
else if event.sequence == stored.providerSequence + 1:
    applyTransitionAtomically()
else:
    queueForReconciliationIfGapsMatter()
```

Chỉ dùng thuật toán này nếu **sequence liên tục và có phạm vi rõ** theo contract. Không giả mọi provider dùng version liên tục; có provider cố tình bỏ event trung gian hoặc gửi snapshot độc lập.

### 12.4. Side effect ngoài database cần bảo vệ riêng

Receiver có thể:

1. Ghi trạng thái shipment.
2. Phát event cho Orders Service.
3. Gửi SMS cho khách.
4. Tạo hóa đơn vận chuyển.

Một transaction ở database Shipment **không tự rollback** SMS đã gửi hay hóa đơn ở API bên ngoài. Phải dùng **transactional outbox, consumer inbox, idempotency keys và đối soát** tại các ranh giới có tác dụng phụ. Tránh tuyên bố “exactly-once end-to-end” chỉ vì đã có bảng `webhook_inbox`.

## 13. Xác thực nguồn trước rồi phân quyền tác động lên tài nguyên

### 13.1. Sender identity phải ánh xạ từ khóa đã xác minh

Nếu key `carrier17-key-2026-11` thuộc `CAR-17`, sau khi HMAC hợp lệ hệ thống có thể có identity:

```text
VerifiedSender {
  providerId = "carrier-platform-A"
  carrierId = "CAR-17"
  allowedWebhookTypes = ["shipment.picked_up", "shipment.delivered"]
}
```

Thông tin này đến từ cấu hình server sau verify, **không được lấy từ trường `carrierId` do body tự khai** rồi coi là identity.

### 13.2. Quyền trên từng shipment

Giả sử event:

```json
{
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "carrierId": "CAR-91",
  "occurredAt": "2026-11-27T09:00:00Z"
}
```

Nhưng key đã được xác minh thuộc `CAR-17`. Hệ thống phải kiểm tra quan hệ của shipment và chính sách xem `CAR-17` có được cập nhật `SHP-9027` không. Một chữ ký của carrier 17 **không cấp quyền cho carrier 91** và không cho phép tự đổi carrier trong body.

### 13.3. Event type cũng là một quyền

Một sender có thể được phép báo `shipment.picked_up` và `shipment.delivered` nhưng không được phép phát `payment.refunded`, `order.cancelled` hoặc `admin.role_granted`. **Không dùng một webhook endpoint đa dụng** nhận bất kỳ `eventType` rồi dispatch sang handler quyền cao chỉ vì chữ ký hợp lệ của một đối tác bất kỳ.

Nên dùng allowlist event types theo sender và schema/handler rõ, từ chối loại không hỗ trợ. Các hành động ảnh hưởng tiền, quyền hoặc thông tin cá nhân cần kiểm tra policy riêng ở nghiệp vụ.

### 13.4. Không dùng webhook như kênh cấp quyền ngầm

Nếu body có:

```json
{
  "eventId": "evt-0199",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "tenantId": "TENANT-B",
  "ownerId": "USR-200"
}
```

server không được đổi `tenantId`/`ownerId` dựa trên input ngoài phạm vi. Những field có quyền cao phải do hệ thống sở hữu dữ liệu/ủy quyền quyết định. **Signature authentication, business authorization, schema validation và field-level protection là bốn lớp độc lập**.

## 14. Vòng đời secret và rotation không làm gián đoạn webhook

### 14.1. Shared secret phải được quản lý như credential

Với HMAC, shared secret cho phép **tạo chữ ký hợp lệ**, nên phải:

- Sinh secret đủ entropy bằng bộ sinh số ngẫu nhiên mật mã phù hợp.
- Lưu trong secret manager/KMS hoặc kho bí mật của hạ tầng, không trong source code, ảnh container hay frontend.
- Cấp quyền đọc secret tối thiểu cho receiver/service cần verify.
- Tách secret giữa production/test và giữa những provider/account khi có thể.
- Không đưa nguyên secret vào dashboard, trace, error response, email hoặc log.
- Có thủ tục báo lộ, vô hiệu hóa, phát hành secret mới và xác minh hiệu lực.

Nếu secret bị lộ, attacker có thể tạo webhook được ký đúng; **timestamp và event ID không chữa được việc kẻ khác đã có khả năng ký**. Phải đổi khóa và đánh giá những event đã nhận trong thời gian nghi vấn.

### 14.2. Luân chuyển khóa có thời gian chồng lấp

Một quy trình minh họa:

```mermaid
flowchart LR
    A["Cấp key mới"] --> B["Receiver tin key cũ + key mới có giới hạn"]
    B --> C["Provider chuyển sang ký bằng key mới"]
    C --> D["Quan sát request ký bằng key mới thành công"]
    D --> E["Hết cửa sổ delivery hợp lệ của key cũ"]
    E --> F["Thu hồi key cũ, kiểm tra bị từ chối"]
```

**Không bắt buộc thử tất cả secret** nếu đã có `keyId` định tuyến; có thể dùng keyId chọn từ tập khóa đã cấu hình rồi verify. Nếu provider gửi nhiều chữ ký trong rotation, phải áp dụng đúng cơ chế của provider. Giới hạn số khóa/thuật toán thử để không biến mỗi request thành tải crypto lớn.

Với event gửi lại sau rotation, cần biết provider có **ký lại bằng key đang hoạt động** hay giữ chữ ký cũ. Giữ key cũ quá lâu làm tăng rủi ro; thu hồi quá sớm có thể làm event hợp lệ bị từ chối. **Đây là phần của webhook contract và quy trình vận hành**, không chỉ thao tác thay một biến môi trường.

### 14.3. Sự cố lộ khóa

Một quy trình phản ứng có thể gồm:

1. Vô hiệu hóa khóa bị lộ theo mức khẩn cấp và điều phối với provider.
2. Phát hành khóa mới và cập nhật receiver qua kênh bảo vệ.
3. Kiểm tra log/metrics event bất thường theo provider, resource, event type và thời gian.
4. Đối soát các trạng thái/tác dụng phụ có khả năng bị giả mạo.
5. Giới hạn hoặc tạm dừng sự kiện nhạy cảm nếu chưa xác minh được an toàn.
6. Bảo đảm các tài khoản khác không dùng chung secret bị lộ.

Không xem việc đổi secret là hoàn tất xử lý sự cố nếu event giả **đã được nhận và áp dụng** trước đó.

## 15. HTTP acknowledgment, timeout và retry của sender

### 15.1. Bên gửi thường cần một câu trả lời nhanh

Một webhook sender thường đặt timeout ngắn cho request HTTP. Nếu receiver xử lý đồng bộ một chuỗi tác vụ lâu, sender có thể không nhận `2xx` và **retry cùng event** trong khi receiver đầu tiên vẫn đang chạy.

Mô hình phù hợp khi xử lý dài:

1. Kiểm tra header/body trong giới hạn.
2. Verify signature, freshness, schema và quyền sender.
3. Ghi nhận **bền vững** event và khóa dedup.
4. ACK sớm theo contract.
5. Worker xử lý nghiệp vụ độc lập, có retry/idempotency và giám sát.

**ACK là cam kết tiếp nhận**, không nhất thiết là cam kết xử lý xong. Provider và consumer phải thống nhất semantic này để tránh bên gửi chờ một kết quả mà receiver không thể trả ngay.

### 15.2. Ví dụ response khi đã tiếp nhận

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "eventId": "evt-carrier-0192",
  "receiptStatus": "ACCEPTED"
}
```

Trong ví dụ, receiver đã **commit durable inbox/outbox** trước khi trả `202`; worker có thể chưa cập nhật shipment. Một provider khác có thể yêu cầu bất cứ `2xx` nào, hoặc chỉ chấp nhận `200`/`204`. **Không suy đoán chính sách retry của provider từ HTTP status chung**; phải đọc hợp đồng delivery của chính provider.

### 15.3. Ví dụ response cho event trùng

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "eventId": "evt-carrier-0192",
  "receiptStatus": "ALREADY_ACCEPTED"
}
```

Nếu event logic **đã được xác minh và nhận bền vững**, trả `2xx` cho delivery trùng thường hữu ích: provider biết không cần tiếp tục retry, còn receiver không chạy lại tác dụng phụ. Không có nghĩa đã bỏ kiểm tra signature: **mỗi delivery vẫn phải được xác minh** theo hợp đồng trước khi quyết định ACK an toàn.

### 15.4. Khi nào trả 4xx hay 5xx?

| Tình huống | Phản hồi có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Body không đúng schema hoặc event type không hỗ trợ | `400 Bad Request` hoặc `422 Unprocessable Content` theo contract | Không xử lý event |
| Chữ ký sai, không xác minh được sender | `400`/`403` hoặc mã xác thực phù hợp theo cơ chế đã định nghĩa | Với `401` HTTP cần challenge `WWW-Authenticate` thích hợp |
| Timestamp quá cũ hoặc quá xa tương lai | Mã 4xx có code rõ theo contract | Có thể là replay hoặc lệch đồng hồ |
| Sender xác thực đúng nhưng không có quyền với shipment | `403` hoặc cách từ chối an toàn theo policy | Không lộ tenant/tài nguyên nhạy cảm |
| Event đã tiếp nhận bền vững, delivery trùng | `2xx` theo contract | Không chạy lại nghiệp vụ |
| Inbox/queue không thể ghi bền vững | `503 Service Unavailable` hoặc lỗi tạm phù hợp | **Không ACK thành công** khi chưa đạt cam kết |
| Hệ thống vượt quota receiver/provider | `429 Too Many Requests` nếu chính sách quota phù hợp | Provider retry theo contract và `Retry-After` nếu hỗ trợ |
| Body quá lớn | `413 Content Too Large` | Bảo vệ parsing và memory |
| Nội bộ xảy ra lỗi không dự đoán được | `500` hoặc `503` tùy nguyên nhân | Không tiết lộ bí mật và stack trace |

`401` và `403` có semantics HTTP riêng; **không phải mọi chữ ký sai đều bắt buộc nhận `401`** khi API không định nghĩa HTTP authentication scheme/challenge tương ứng. Mục đích của contract là giúp sender biết request **không hợp lệ vĩnh viễn** hay **cần retry sau**.

### 15.5. Không coi mọi 4xx là dừng mãi hoặc mọi 5xx là retry mãi

Provider có thể áp dụng chính sách cố định cho delivery:

- Retry tất cả non-2xx trong một khoảng thời gian.
- Chỉ retry 5xx/429, không retry 4xx.
- Retry với exponential backoff, giới hạn ngày và dead-letter delivery.
- Cho operator phát lại event thủ công.

Receiver cần công bố và kiểm thử **kết quả quan sát được**, đồng thời biết giới hạn provider thực tế. Nếu provider retry `403` vô hạn khi key đã bị thu hồi, cần phối hợp xử lý hoặc tạm tắt subscription chứ không hy vọng thay mã HTTP sẽ tự điều phối đúng mọi trường hợp.

### 15.6. Timeout sender không rollback receiver

Nếu receiver đã ghi inbox nhưng sender không nhận `202` vì mất mạng, sender sẽ retry. Receiver phải tìm được event cũ và trả ACK mà **không tạo job thứ hai** cho cùng event logic.

```mermaid
sequenceDiagram
    autonumber
    participant P as Provider
    participant R as Receiver
    participant I as Durable Inbox
    P->>R: POST event E, signature hợp lệ
    R->>I: INSERT event E và outbox
    I-->>R: COMMIT
    R--xP: 202 response mất
    Note over P,R: Provider chưa biết E đã được nhận
    P->>R: Retry E (có thể ký lại)
    R->>R: Verify lại signature/freshness
    R->>I: Check atomic dedup (provider,E)
    I-->>R: Đã tiếp nhận
    R-->>P: 200 ALREADY_ACCEPTED
```

Chữ ký mới ở lần retry **không đồng nghĩa event logic mới**. Và nếu sender giữ nguyên chữ ký/timestamp nhưng đã quá cửa sổ, cần cơ chế retry được thống nhất thay vì tắt freshness check.

## 16. Bảo vệ receiver trước lưu lượng hoặc payload không tin cậy

### 16.1. Bảo vệ trước khi dùng crypto nặng hoặc parse dữ liệu

Một endpoint webhook public thường có thể bị gọi liên tục bởi nguồn không liên quan. Dù chữ ký sai, server vẫn tiêu thụ CPU/memory nếu:

- Đọc request body quá lớn vào RAM.
- Thử hàng trăm khóa cho mỗi request.
- Parse JSON sâu hoặc giải nén payload có kích thước nở cực lớn.
- Ghi toàn bộ body và header vào log.
- Mở kết nối DB để tra cứu event trước khi xác minh nguồn.

Những kiểm soát cần có:

| Điểm bảo vệ | Ví dụ |
| --- | --- |
| Gateway/ingress | TLS, giới hạn body/header, connection timeout, route allowlist |
| Chọn khóa | Giới hạn định dạng key ID, lookup trong tập key đã cấu hình |
| Signature verification | Thư viện chuẩn, thuật toán cho phép, so sánh an toàn |
| Parser | Chỉ hỗ trợ content type và schema được công bố, giới hạn depth/array |
| Inbox/DB | Unique constraint, transaction ngắn, index theo provider/event |
| Queue | Bounded backlog, retry budget, DLQ và quan sát |
| Business worker | Concurrency limit và idempotent side effects |
| Logging | Redact credential/signature, giới hạn PII và kích thước log |

### 16.2. Rate limit không tự thay chữ ký

Giới hạn 100 request/giây có thể giảm DoS, nhưng **một request giả duy nhất** đủ gây sai trạng thái shipment nếu backend không xác minh. Ngược lại, verify HMAC đúng cho 10.000 request/giây không có nghĩa receiver đủ công suất nhận và xử lý tất cả.

**Authentication và availability** là hai mục tiêu khác nhau. Cần cả signature verification, authorization và capacity protection phù hợp.

### 16.3. Không dùng Origin/CORS để xác thực webhook

Webhook thường là **server-to-server HTTP**, không phải browser request có chính sách same-origin. `Origin` có thể vắng mặt hoặc bị gửi giả; CORS không phải bảo vệ cho webhook public. Nếu endpoint dùng firewall/mTLS, đó là lớp mạng/kết nối riêng và vẫn cần chính sách event.

### 16.4. Chú ý response time và dead-letter queue

Nếu event sau khi verify bị lỗi nghiệp vụ kéo dài (ví dụ shipment chưa tồn tại do thứ tự đồng bộ), không nên giữ HTTP connection chờ hàng chục phút. Có thể nhận event bền vững, lưu trạng thái `PENDING_RECONCILIATION`, đưa vào queue có giới hạn và ACK theo contract. **Chỉ ACK khi thật sự có khả năng phục hồi/đối soát và quyền xử lý**, không dùng queue như nơi quên event.

DLQ không làm event an toàn hay đúng nghiệp vụ; nó là công cụ lưu trường hợp không xử lý được để operator hoặc quy trình tự động điều tra trong chính sách retention và bảo mật dữ liệu.

## 17. Quan sát, audit và đối soát một webhook từ đầu tới cuối

### 17.1. Một HTTP request không nhất thiết là một business event

Các định danh phục vụ những mục tiêu khác nhau:

| Trường | Phạm vi | Ví dụ mục đích |
| --- | --- | --- |
| `requestId` | Một lượt HTTP delivery tới receiver | Truy dấu request trong gateway và logs |
| `deliveryId` | Một lần provider cố gửi HTTP | Đối chiếu số lần provider retry |
| `eventId` | Một event logic của provider | Dedup request giao lại |
| `providerId` | Danh tính sender đã xác minh | Chọn namespace ID và quyền sender |
| `shipmentId` | Đối tượng nghiệp vụ | Kiểm tra quyền, trạng thái và quan hệ |
| `businessOperationId` | Một tác dụng phụ cụ thể | Chống tạo invoice/SMS/nhãn trùng khi worker retry |

**Request ID** có thể khác ở mỗi lần retry; **event ID** có thể giữ nguyên. Không dùng `X-Request-Id` do ingress tạo mới làm dedup key cho event logic, và không dùng `shipmentId` để bỏ qua toàn bộ event về shipment.

### 17.2. Những metrics nên tách riêng

| Tín hiệu | Điều có thể phát hiện |
| --- | --- |
| `webhook_received_total` theo provider và event type | Tổng delivery đến, phân loại tải |
| `webhook_signature_invalid_total` | Chữ ký sai, cấu hình key lệch hoặc request giả |
| `webhook_timestamp_rejected_total` | Replay ngoài cửa sổ hoặc clock skew |
| `webhook_unknown_key_total` | Key rotation sai hoặc keyId giả |
| `webhook_deduplicated_total` | Delivery trùng hợp lệ |
| `webhook_event_id_conflict_total` | Cùng event ID nhưng payload logic khác |
| `webhook_business_denied_total` | Sender hợp lệ nhưng không có quyền trên resource/event type |
| `webhook_inbox_commit_failed_total` | Không thể ACK an toàn |
| `webhook_processing_lag_seconds` | Từ receivedAt tới business processedAt |
| `webhook_queue_depth` và DLQ depth | Backlog, worker không theo kịp hoặc event bị kẹt |
| `webhook_business_replay_skipped_total` | Side effect trùng được ngăn ở consumer |
| `webhook_last_verified_at` theo provider | Phát hiện provider ngừng gửi hoặc chữ ký hỏng đồng loạt |

Các tên metric là minh họa. Không đặt **raw event ID, phone, địa chỉ, token, signature hoặc body** làm label metric vì có thể gây cardinality lớn và rò rỉ dữ liệu. Nên dùng nhãn có tập giá trị giới hạn: provider đã cấu hình, nhóm event type, kết quả xác minh và nhóm lỗi.

### 17.3. Log gì để điều tra mà vẫn bảo vệ bí mật?

Có thể ghi:

```json
{
  "requestId": "req-7731",
  "providerId": "carrier-platform-A",
  "eventId": "evt-carrier-0192",
  "eventType": "shipment.delivered",
  "verificationResult": "VERIFIED",
  "acceptanceResult": "DURABLY_ACCEPTED",
  "dedupResult": "FIRST_SEEN"
}
```

Chỉ dùng các thông tin này khi phù hợp với quy tắc phân quyền log của tổ chức. **Không ghi shared HMAC secret, private key, bearer token hay request body chứa dữ liệu cá nhân**. Với sự cố chữ ký sai, có thể ghi mã nguyên nhân cấp cao thay vì đưa toàn bộ signature và raw body vào log; việc giữ forensic evidence cần nơi lưu có kiểm soát riêng.

### 17.4. Có đường đối soát khi event bị bỏ lỡ

Chữ ký và dedup chỉ bảo vệ **những delivery đã tới và được xử lý theo contract**. Hệ thống vẫn có thể thiếu event vì provider không gửi, subscription bị tắt, inbox hỏng trước khi lưu hoặc quá thời gian retry.

Nếu trạng thái nghiệp vụ quan trọng, nên có:

- API tra cứu trạng thái tài nguyên từ **nguồn có thẩm quyền**.
- Cơ chế đối soát theo lịch hoặc theo sự kiện nghi ngờ thiếu.
- Alert khi không có delivery từ provider trong khoảng thời gian bất thường.
- Khả năng replay có kiểm soát theo event ID/operation ID từ provider nếu được hỗ trợ.
- Quy tắc cập nhật trạng thái từ snapshot khi thiếu event và chống ghi đè version mới.

**Webhook không tự là cơ chế đồng bộ đáng tin cậy tuyệt đối.** Nó là thông báo được giao theo những bảo đảm có giới hạn; nếu cần chính xác dài hạn, phải có giải pháp đối chiếu với hệ thống nguồn.

## 18. Ma trận kiểm thử chữ ký, replay và nghiệp vụ

Các test dưới đây giả định hợp đồng mẫu: HMAC-SHA256, signing input là `ASCII(timestamp) + "." + rawBodyBytes`, body giới hạn, timestamp có cửa sổ, event ID nằm trong signed JSON, namespace dedup là `(verifiedProviderId, eventId)`. **Thay các giả định này theo hợp đồng provider thực**.

| Mã test | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| A01 | Webhook ký bằng secret của provider đúng, raw body không đổi | Xác minh nguồn thành công và đi tới validation/policy |
| A02 | Request không có signature | Bị từ chối, không ghi nghiệp vụ |
| A03 | Signature sai một byte | Bị từ chối, không ghi inbox như event đã xác thực |
| A04 | Body bị đổi `shipmentId` sau khi ký | Signature không khớp |
| A05 | Body bị đổi `eventType` sau khi ký | Signature không khớp |
| A06 | Timestamp header bị đổi nhưng signature cũ giữ nguyên | Signature không khớp nếu timestamp nằm trong signing input |
| A07 | Provider dùng key/thuật toán không nằm trong allowlist | Không xác minh thành công |
| A08 | Request tự chỉ URL khóa mới ngoài cấu hình | Không tải khóa tùy ý, không có SSRF |
| A09 | Cùng JSON object nhưng đổi whitespace hoặc thứ tự key sau khi ký raw body | Không khớp signature; không serialize lại để “sửa” |
| A10 | Body hợp lệ có Unicode tiếng Việt | Verify đúng **raw UTF-8 bytes** theo contract |
| A11 | Header signature có định dạng hex lỗi/độ dài sai | Từ chối có kiểm soát, không crash |
| A12 | Có hai header timestamp mâu thuẫn | Từ chối hoặc xử lý đúng quy tắc duy nhất của contract |
| A13 | JSON có duplicate keys mà các parser hiểu khác | Không tạo hai cách diễn giải authority; từ chối biểu diễn mơ hồ |
| A14 | Signature hợp lệ nhưng JSON không đúng schema | Không thực thi business handler |
| A15 | IP nằm trong allowlist nhưng signature sai | Vẫn bị từ chối |
| A16 | HTTPS request hợp lệ nhưng không có credential sender | Vẫn bị từ chối |
| R01 | Timestamp nằm trong cửa sổ đã ký, signature hợp lệ | Tiếp tục đến dedup, không mặc nhiên coi event mới |
| R02 | Timestamp quá cũ | Bị từ chối theo freshness policy |
| R03 | Timestamp ở tương lai quá giới hạn | Bị từ chối; có metric clock skew |
| R04 | Timestamp sai đơn vị milliseconds thay vì seconds | Không được chấp nhận nhầm như Unix seconds |
| R05 | Replay nguyên HTTP body + signature trong cửa sổ | Không chạy lại tác dụng phụ nhờ dedup |
| R06 | Sender ký lại delivery có timestamp mới nhưng cùng event ID | Coi là cùng event logic, không xử lý lặp |
| R07 | Sender dùng cùng event ID cho body logic khác | Conflict/quarantine theo policy, không âm thầm đổi nội dung |
| R08 | Hai provider khác nhau có cùng event ID | Không va namespace dedup |
| R09 | Cùng một shipment nhận hai event ID với hai trạng thái hợp lệ | Không loại sai chỉ vì cùng shipment ID |
| R10 | Dedup TTL hết nhưng provider replay event rất cũ | Hành vi theo retention/reconciliation; không tạo side effect trái bảo đảm |
| R11 | Receiver restart sau khi ACK event | Inbox/outbox và kết quả vẫn tồn tại bền vững |
| R12 | Hai delivery cùng key tới hai instance song song | Unique/transaction ngăn hai lần tiếp nhận như hai event độc lập |
| R13 | Worker xử lý một event rồi crash trước ACK queue | Giao lại không tạo tác dụng phụ nghiệp vụ trùng |
| B01 | Carrier A ký event cho shipment chỉ carrier B được giao | Object-level authorization từ chối |
| B02 | Event type ngoài quyền của sender | Không gọi handler có quyền cao |
| B03 | Body tự khai `tenantId`/`ownerId` khác cấu hình server | Không đổi quyền hoặc chủ sở hữu từ input |
| B04 | Event `IN_TRANSIT` tới sau `DELIVERED` | Không làm lùi trạng thái trái state machine |
| B05 | Event version 12 tới sau version 13 | Không ghi đè trạng thái mới nếu version có semantics đã công bố |
| B06 | Hai event ID khác nhau cùng phản ánh một lần thưởng điểm | Business dedup/unique bảo vệ không cộng hai lần |
| B07 | Event thuộc shipment bị xóa hoặc phân công đã thu hồi | Xử lý theo policy hiện tại; không mặc định cho qua |
| O01 | Inbox/DB không thể commit | Không ACK `2xx` giả |
| O02 | Receiver commit inbox/outbox nhưng HTTP ACK bị mất | Provider retry và receiver ACK duplicate an toàn |
| O03 | Key cũ và mới cùng hợp lệ trong khoảng rotation | Chữ ký hợp lệ theo policy, không nhầm identity |
| O04 | Key cũ đã thu hồi | Bị từ chối dù timestamp còn mới |
| O05 | Provider bị lộ secret đã được thay khóa | Không tiếp tục chấp nhận chữ ký từ khóa bị lộ |
| O06 | Body vượt giới hạn | Chặn sớm, không cấp RAM vô hạn |
| O07 | Nhiều request signature sai | Rate/concurrency protection vẫn bảo vệ receiver |
| O08 | Worker xử lý chậm trong khi sender timeout ngắn | ACK sau durable accept, không đợi side effect hoàn tất nếu contract async |
| O09 | Queue full/đến giới hạn | Có backpressure và phản hồi phù hợp, không nhận rồi làm mất event |
| O10 | Provider phát lại sau nhiều giờ | Xử lý theo hợp đồng timestamp được ký lại và dedup retention |
| O11 | Chuyển từ HMAC sang cơ chế chữ ký mới | Chỉ chấp nhận thuật toán/version/keys đã cấu hình |
| O12 | Event không được gửi do subscription lỗi | Cơ chế reconciliation phát hiện lệch trạng thái |

### 18.1. Tạo test signature đúng cách

Nên dùng **fixture body bytes cố định**, timestamp ở dạng test clock có thể điều khiển và secret **giả chỉ dùng trong môi trường kiểm thử**. Trong test, tính MAC bằng thư viện mật mã thực đúng quy ước ký; không hard-code một chữ ký nhìn có vẻ hợp lệ nhưng không tương ứng với input.

Ví dụ dữ liệu đầu vào kiểm thử:

```text
providerId = "carrier-test"
secret = test-only-secret-loaded-from-fixture
timestamp = fixedFakeClockNowInUnixSeconds()
rawBody = UTF8('{"eventId":"evt-0192","eventType":"shipment.delivered","shipmentId":"SHP-9027"}')
signedBytes = ASCII(timestamp) || "." || rawBody
signature = Hex(HMAC_SHA256(secret, signedBytes))

assert verify(timestamp, rawBody, signature) == VERIFIED
assert verify(timestamp, rawBody + ASCII(" "), signature) == REJECTED
assert verify(timestamp + 1, rawBody, signature) == REJECTED
```

Trong test replay, **đừng chỉ kiểm tra status response**. Sau hai lần delivery cần xác minh số lần thay đổi trạng thái, số event outbox, số SMS, hóa đơn hoặc nhãn đã tạo bằng **một** theo hợp đồng. Với lỗi DB, cần xem response nhận/không nhận và khả năng provider retry thành công.

### 18.2. Negative testing phải bám đúng ranh giới

Nên thử:

- Request chưa verify **không được tạo inbox record** được đánh dấu VERIFIED.
- Event đã verify nhưng thiếu quyền **không được cập nhật tài nguyên**.
- Event hợp lệ nhưng đến muộn **không được ghi đè phiên bản mới hơn**.
- Event được ACK sau durable commit nhưng worker crash **vẫn được xử lý lại an toàn**.
- Sender ký lại delivery **không biến event logic cũ thành event mới**.
- Một event bị replay với ID header giả nhưng body signed ID không đổi **không vượt dedup**.

Những test này tách **tính xác thực thông điệp**, **chống phát lại** và **tính đúng đắn nghiệp vụ** thành các tiêu chí độc lập.

## 19. Kịch bản Gherkin: webhook thật, webhook giả và retry sau mất ACK

```gherkin
Feature: Xác thực nguồn và chống phát lại webhook hãng vận chuyển

  Scenario: Webhook ký đúng cập nhật shipment có quyền
    Given carrier CAR-17 có signing secret đang hoạt động
    And shipment SHP-9027 đang được giao cho CAR-17
    And event evt-0192 được ký trên timestamp và raw body
    When receiver nhận HTTP POST trong cửa sổ thời gian
    Then receiver xác minh chữ ký thành công
    And receiver xác minh quyền carrier với shipment
    And event được ghi nhận bền vững trước khi ACK

  Scenario: Payload bị sửa nhưng giữ chữ ký
    Given provider đã ký event evt-0192 cho SHP-9027
    When body bị đổi shipmentId thành SHP-OTHER
    And signature không được ký lại
    Then receiver từ chối chữ ký
    And không có cập nhật shipment nào

  Scenario: Replay trong cửa sổ timestamp
    Given event evt-0192 đã được tiếp nhận và xử lý
    And chữ ký và timestamp vẫn còn trong cửa sổ
    When cùng event được gửi lại
    Then receiver xác minh chữ ký delivery đó
    And nhận biết eventId đã có trong inbox của provider
    And không thực hiện lại tác dụng phụ nghiệp vụ
    And ACK duplicate theo hợp đồng

  Scenario: Server nhận event nhưng phản hồi bị mất
    Given receiver đã commit durable inbox và outbox cho evt-0192
    And response 202 không tới provider
    When provider retry cùng event bằng một delivery hợp lệ
    Then receiver không tạo job nghiệp vụ thứ hai
    And provider nhận 2xx đã tiếp nhận theo hợp đồng

  Scenario: Webhook do carrier khác ký
    Given key đã xác minh thuộc CAR-91
    And shipment SHP-9027 chỉ được giao cho CAR-17
    When CAR-91 gửi sự kiện shipment.delivered cho SHP-9027
    Then chữ ký có thể hợp lệ cho danh tính CAR-91
    But receiver từ chối vì sender không có quyền trên shipment
    And shipment không bị thay trạng thái

  Scenario: Signature còn đúng nhưng timestamp quá cũ
    Given một delivery cũ có raw body và signature hợp lệ
    When request được gửi lại sau cửa sổ được phép
    Then receiver từ chối theo chính sách freshness
    And không thực thi handler nghiệp vụ
```

## 20. Tình huống thực hành: sự kiện giao hàng bị gửi lại bốn lần

Một sàn bán hàng kết nối hãng vận chuyển `CAR-17`. Hợp đồng giả định:

- Carrier dùng **HMAC-SHA256** với secret riêng từng merchant account.
- Sender ký **ASCII Unix timestamp + dấu chấm + raw UTF-8 JSON body**.
- Receiver chấp nhận delivery được ký không quá **300 giây** trước thời điểm nhận, và không quá **60 giây** ở tương lai.
- Logical event ID nằm trong body đã ký, giữ nguyên khi provider retry.
- Event được giao lại theo cơ chế **at-least-once** trong tối đa **48 giờ**, có thể ký lại mỗi lần delivery.
- Receiver ACK `2xx` sau khi lưu bền vững và xử lý bất đồng bộ.

Giả sử event:

```json
{
  "eventId": "evt-DELIVERED-731",
  "eventType": "shipment.delivered",
  "shipmentId": "SHP-9027",
  "carrierId": "CAR-17",
  "occurredAt": "2026-11-27T09:00:00Z",
  "sequence": 12
}
```

Dòng thời gian minh họa:

| Lượt gửi | Điều xảy ra | Điều receiver quan sát |
| --- | --- | --- |
| **1** | Event ký đúng được gửi lúc 09:01 | Receiver đã ghi inbox/outbox, nhưng ACK bị mất |
| **2** | Provider ký lại lúc 09:02 | Chữ ký mới hợp lệ, event ID **không đổi** |
| **3** | Một bản HTTP delivery cũ bị phát lại lúc 10:30 | Timestamp gốc 09:01 đã quá cửa sổ |
| **4** | Provider retry hợp lệ lúc 10:31, ký lại thời điểm mới | Timestamp hợp lệ, nhưng event ID đã tồn tại |

### 20.1. Câu hỏi tự phân tích

1. Lượt 1 có nên được coi là đã nhận event nếu durable inbox đã commit nhưng client/provider không thấy ACK?
2. Vì sao lượt 2 phải kiểm tra signature **lại**, dù event ID trùng?
3. Nếu lượt 2 có raw HTTP body giống nhưng timestamp/signature khác, dedup theo **hash toàn request** có phù hợp không?
4. Lượt 3 có thể bị từ chối nhờ kiểm tra nào? Nếu attacker phát lại ngay trong 30 giây thì cần thêm gì?
5. Với lượt 4, vì sao timestamp tươi vẫn không có nghĩa phải gửi SMS lần thứ hai?
6. Nếu receiver chỉ lưu event ID trong cache 5 phút nhưng provider retry 48 giờ, rủi ro gì xảy ra?
7. Nếu carrier khác ký event cho `SHP-9027`, chữ ký đúng có được phép thay trạng thái không?
8. Nếu `sequence=11` tới sau khi `sequence=12` đã được áp dụng, dùng policy nào để tránh trạng thái đi lùi?
9. Vì sao `occurredAt` lúc 09:00 không phải căn cứ duy nhất để kiểm tra freshness của delivery 10:31?
10. Nếu job đã ghi nhưng outbox không được phát vì worker crash, làm sao recovery mà không nhận event lần hai như mới?
11. Nếu log vô tình chứa HMAC secret của merchant, cần làm gì ngoài thay password của người dùng?
12. Nếu event `DELIVERED` kích hoạt thanh toán COD hoặc gửi email, điều kiện nào bảo vệ side effect không bị nhân đôi?
13. Nếu một event ID được ký hợp lệ nhưng body khác nhau ở hai lần retry, server nên xử lý khác gì so với trường hợp chỉ timestamp/signature đổi?
14. Nếu backend trả `503` vì inbox không commit, provider nên hiểu đây là tình huống cần retry hay một event đã được tiếp nhận chắc chắn?
15. Nếu gateway tự parse/serialize lại JSON trước khi service verify HMAC, có nguy cơ gì?

### 20.2. Gợi ý lời giải

**Câu 1–3:** Inbound đã được tiếp nhận nếu receiver có bằng chứng **durable commit**. Lần retry cần được verify như mọi request; event ID nằm trong signed payload giúp dedup. Hash toàn request không đúng nếu provider ký lại delivery trong khi event logic giữ nguyên.

**Câu 4–6:** Timestamp được ký chặn những delivery ngoài cửa sổ; replay trong cửa sổ cần event dedup. Retention phải phù hợp **thời gian provider có thể gửi lại**, hoặc có cơ chế lưu/đối soát bền vững hơn. Một secret bị lộ có thể ký lại bất cứ lúc nào nên cần rotation và audit.

**Câu 7–9:** Chữ ký xác thực provider, còn **authorization** xác định carrier được sửa shipment nào. Sequence/version và state machine bảo vệ thứ tự nghiệp vụ; `occurredAt` không phải thời điểm ký delivery, nên không tự chứng minh request còn mới.

**Câu 10–12:** Durable inbox/outbox với worker có recovery; downstream consumer cần idempotency/unique business operation. Không dùng HMAC secret bị lộ nữa; thu hồi, cấp mới, đối chiếu các event có thể đã bị giả.

**Câu 13–15:** Cùng ID nhưng event logic khác cần quarantine/conflict thay vì bỏ qua hoặc áp dụng ngầm; `503` khi chưa commit không đồng nghĩa receiver đã nhận, cần retry theo contract. Raw body bị gateway sửa khiến signing bytes không khớp hoặc dẫn tới hai cách diễn giải không nhất quán.

## 21. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Webhook URL là bí mật nên không cần xác thực.” | URL có thể bị lộ; cần xác minh nguồn theo hợp đồng |
| “Dùng HTTPS là biết webhook do carrier gửi.” | TLS thường xác thực server đích; không tự xác thực sender nghiệp vụ |
| “IP allowlist chứng minh payload do provider ký.” | IP chỉ là lớp mạng; signature mới ràng buộc nội dung được ký |
| “Signature đúng chứng minh event chưa từng xuất hiện.” | Một thông điệp hợp lệ có thể bị phát lại |
| “Timestamp được ký nên không cần dedup.” | Replay trong cửa sổ vẫn qua freshness; cần event identity |
| “Chỉ cần event ID là chống được mọi replay.” | ID phải được xác thực, dedup phải atomic và giữ đủ lâu |
| “Event ID trùng thì không cần verify signature nữa.” | Mỗi delivery từ bên ngoài vẫn cần xác minh |
| “Thay whitespace trong JSON không ảnh hưởng HMAC.” | Nếu ký raw bytes, một byte khác có thể khiến signature khác |
| “Parse rồi stringify body trước khi verify luôn an toàn.” | Có thể làm khác byte đã ký hoặc gây mơ hồ parser |
| “HMAC secret chỉ là ID công khai.” | Secret có thể tạo chữ ký, phải bảo vệ và rotate |
| “Public key và private key đều cần giấu.” | Public key xác minh thường công khai; private key phải bí mật |
| “Key ID từ request muốn tải ở URL nào cũng được.” | Chỉ chọn từ bộ khóa/nguồn tin cậy đã cấu hình |
| “Signature đúng nghĩa carrier có quyền sửa mọi shipment.” | Cần object-level authorization và policy action |
| “Đã có inbox unique là toàn hệ thống exactly once.” | Side effect ngoài transaction cần idempotency/đối soát riêng |
| “`2xx` luôn nghĩa SMS và DB đã cập nhật xong.” | ACK có thể chỉ xác nhận đã tiếp nhận bền vững |
| “`202` dùng được kể cả khi queue chưa lưu job.” | Không ACK thành công khi chưa đạt cam kết tiếp nhận |
| “Mã `403` khiến mọi provider tự dừng retry.” | Retry policy là hợp đồng riêng của sender |
| “Một shipment chỉ nên xử lý một event.” | Một tài nguyên có thể có nhiều event hợp lệ khác nhau |
| “Event tới sau chắc chắn mới hơn.” | Delivery có thể trễ/sai thứ tự; cần version/state machine |
| “Đổi HMAC secret đủ để đảo ngược mọi event giả.” | Cần đối soát và xử lý những tác dụng phụ đã xảy ra |

## 22. Checklist thiết kế và bàn giao hợp đồng webhook

**Bên cung cấp webhook:**

1. Công bố endpoint delivery và **kiểu xác thực** được hỗ trợ: HMAC, chữ ký bất đối xứng, mTLS hoặc cơ chế kết hợp.
2. Định nghĩa **signing input chính xác theo bytes**, charset, canonicalization, algorithm, signature encoding và header.
3. Bảo đảm timestamp freshness có đơn vị rõ và nằm trong phần được ký.
4. Cung cấp **event ID logic ổn định** qua retry; phân biệt nếu có delivery ID riêng.
5. Công bố retry policy, timeout, thứ tự/sự kiện trùng, thời gian tối đa và khả năng replay thủ công.
6. Công bố schema/version và quyền các loại event; quy tắc thay đổi không làm consumer hiểu sai.
7. Có quy trình cấp/rotate/revoke signing secret hoặc key, không làm gián đoạn delivery hợp lệ ngoài kế hoạch.
8. Có API đối soát hoặc truy vấn trạng thái nguồn cho những trường hợp event bị bỏ lỡ khi phù hợp.

**Bên nhận webhook:**

1. Chỉ nhận các method, route, content type, body/header size và thuật toán đã công bố.
2. Verify **raw bytes hoặc canonical form đúng contract**; không parse/serialize tùy tiện trước verify khi ký raw body.
3. Lấy secret/public key từ **nguồn tin cậy**; không tin key URL/algorithm do request tự đặt.
4. So sánh MAC bằng cơ chế an toàn, xử lý signature sai format và version lạ có kiểm soát.
5. Kiểm tra timestamp đã được ký, clock skew và cửa sổ thời gian; phân biệt thời điểm event với thời điểm delivery.
6. Chỉ dùng event ID/header ID **đã được bảo vệ toàn vẹn** để chống replay.
7. Dedup **atomic, durable** theo provider và logical event ID; có chính sách retention phù hợp retries.
8. Phát hiện cùng event ID nhưng nội dung logic mâu thuẫn, không âm thầm chọn một bản.
9. Xác thực sender **không thay** phân quyền trên resource, tenant, field và event type.
10. Xử lý event idempotently và có chính sách version/ordering để không ghi trạng thái cũ lên trạng thái mới.
11. Dùng inbox/outbox/queue đáng tin khi ACK trước xử lý; chỉ trả `2xx`/`202` sau mức tiếp nhận đã cam kết.
12. Không xem response bị mất là bằng chứng webhook chưa được ghi; nhận retry và trả ACK trùng an toàn.
13. Giới hạn concurrency, rate, body size, depth, thời gian xử lý, retry budget và DLQ.
14. Không log secret/private key/signature nguyên văn và payload chứa dữ liệu cá nhân ngoài chính sách.
15. Kiểm thử giả chữ ký, đổi byte, timestamp cũ/tương lai, replay trong cửa sổ, concurrency và rotation.
16. Kiểm thử side effect ngoài database như email, invoice, notification và payment không bị lặp.
17. Có metrics cho verified/invalid/replayed/failed/inbox commit và độ trễ xử lý thực.
18. Có playbook lộ secret, mất event, provider ngừng gửi, key rotation hỏng và đối soát nguồn.
19. Quản lý tương thích khi đổi schema, signing version hoặc event ID semantics; không cập nhật một bên mà không thử hai bên.

## 23. Tổng kết

**Xác thực nguồn webhook** bắt đầu bằng một hợp đồng chữ ký rõ ràng: khóa nào được tin, những byte nào được ký, thuật toán nào được chấp nhận và cách receiver xác minh đúng raw body hoặc canonical form. **HMAC** dùng shared secret, còn chữ ký bất đối xứng dùng private key của sender và public key đáng tin của receiver; cả hai cần bảo vệ vòng đời khóa, TLS và policy phù hợp.

**Chống phát lại** cần nhiều lớp: timestamp được bảo vệ trong signing input để giới hạn tuổi delivery, event ID logic được xác thực để nhận biết replay trong cửa sổ hoặc retry có timestamp mới, durable inbox với uniqueness/transaction để ngăn race, và xử lý nghiệp vụ lũy đẳng để giảm tác dụng phụ khi queue/worker giao event lặp. Chữ ký hợp lệ vẫn phải qua **phân quyền sender trên từng tài nguyên** và kiểm tra state machine/version.

Cuối cùng, việc trả HTTP `2xx` phải phản ánh **đúng mức tiếp nhận mà API cam kết**, không hứa business processing đã hoàn tất khi chưa có bằng chứng. Khi sender và receiver cùng công bố signing contract, replay window, retry/ACK semantics và khả năng đối soát, webhook trở thành một kênh tích hợp bất đồng bộ **có thể kiểm chứng, phục hồi và mở rộng mà không đánh đổi tính đúng đắn dữ liệu**.
