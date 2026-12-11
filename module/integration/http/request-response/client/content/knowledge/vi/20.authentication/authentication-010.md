# Chữ ký yêu cầu HMAC, timestamp và tính nhất quán của nội dung ký

## 1. Bài toán: xác thực yêu cầu mà không chỉ dựa vào một chuỗi API key

Trong chương **Xác thực** của module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, một HTTP client tin cậy cần tạo URI, headers, method, request body và phản hồi đúng hợp đồng; đồng thời phải bảo vệ dữ liệu khi gọi các đối tác qua mạng không ổn định, có proxy, timeout, retry và kết nối được tái sử dụng. Một số đối tác không chấp nhận chỉ gửi API key mà yêu cầu **chữ ký HMAC của từng request**.

Một hợp đồng giả định cho dịch vụ thanh toán:

~~~http
POST /v1/payments?mode=reserve HTTP/1.1
Host: payments.partner.example
Content-Type: application/json
X-Key-Id: partner-2026-a
X-Timestamp: 1796960400
X-Nonce: 5bf08efb-7d7c-4476-9d87-6817e77986e6
X-Idempotency-Key: payment-op-991
X-Content-SHA256: <base64-sha256-cua-body>
X-Signature: v1=<base64-hmac>

{"orderId":"O-17","amount":125000}
~~~

**Tất cả header, giá trị và URL trong ví dụ là giả định dùng cho mục đích học tập**, không phải tiêu chuẩn bắt buộc của mọi nhà cung cấp. `<base64-sha256-cua-body>` và `<base64-hmac>` là chỗ mô tả giá trị phải tính thực tế, không phải chuỗi được gửi nguyên văn. Timestamp chỉ có ý nghĩa khi client và server thống nhất đơn vị, timezone và cửa sổ kiểm tra.

Các lỗi có thể xảy ra:

- Client ký một chuỗi JSON nhưng thư viện gửi một chuỗi JSON khác, dù hai chuỗi tương đương về mặt dữ liệu.
- Client ký `/v1/items/A%2FB`, server kiểm tra theo `/v1/items/A/B`.
- Query parameters bị sắp xếp lại, ký tự `+` bị hiểu thành space, hoặc dấu `%` bị encode hai lần.
- Client tính chữ ký trước khi gzip, proxy rewrite path hoặc middleware thay header.
- Timestamp bị dùng đơn vị milliseconds trong khi server hiểu seconds.
- Retry sử dụng nonce đã được server đánh dấu là đã thấy, hoặc tạo idempotency key mới cho cùng thao tác.
- Logging interceptor in raw signing key, canonical string chứa PII hoặc toàn bộ request headers.

Mục tiêu là xây dựng một quy trình **tạo bytes → canonicalize nhất quán → ký → gửi đúng bytes → xác minh → chống replay**, với timeout và retry không làm thay đổi ý nghĩa của một thao tác.

### 1.1. Kết quả học tập

Sau bài này, người học có thể giải thích HMAC-SHA256, thiết kế canonical request rõ ràng, chọn chính xác những thành phần được ký, thực hiện chữ ký trong Java, xử lý timestamp/nonce/rotation, chẩn đoán lỗi `signature mismatch` mà không để lộ secret, và kiểm thử bằng golden vectors cùng HTTP test server.

## 2. HMAC là gì và bảo vệ được điều gì?

HMAC (*Hash-based Message Authentication Code*) sử dụng **khóa bí mật chia sẻ** và thông điệp đầu vào để tạo một mã kiểm chứng. Với HMAC-SHA256:

\[
\operatorname{tag}=\operatorname{HMAC}_{SHA256}(K,M)
\]

Trong đó:

- \(K\): secret key chỉ client và verifier được phép biết.
- \(M\): dãy **bytes** của nội dung ký đã được hai phía chuẩn hóa giống nhau.
- `tag`: mã xác thực, thường được đưa vào header dưới dạng Base64 hoặc hex theo hợp đồng.

Verifier sử dụng cùng secret để tính lại tag và so sánh. Nếu kẻ tấn công sửa một thành phần **được đưa vào nội dung ký**, chữ ký sẽ không còn khớp, trừ khi kẻ đó có key hoặc tìm được lỗ hổng trong protocol/implementation.

HMAC phù hợp khi hai bên tin cậy việc chia sẻ secret và muốn kiểm tra **tính toàn vẹn** cùng **nguồn tạo thông điệp đã được ủy quyền**. Tuy nhiên:

- HMAC **không mã hóa body**; người ở vị trí quan sát kết nối không được bảo vệ bởi HMAC khỏi việc đọc dữ liệu. Vẫn phải dùng HTTPS/TLS.
- HMAC dùng secret đối xứng nên **không cung cấp non-repudiation** như một cơ chế chữ ký số bất đối xứng.
- HMAC **không tự ngăn replay**: kẻ tấn công lấy được một request đã ký có thể thử gửi lại nguyên xi nếu server không kiểm tra timestamp/nonce/idempotency.
- Chỉ những thành phần có trong \(M\) mới được bảo vệ. Nếu số tiền, path hoặc host bị bỏ khỏi canonical string, chữ ký không ràng buộc những thành phần đó.
- Chữ ký đúng không thay thế **authorization**: server vẫn phải kiểm tra key đó có quyền thực hiện thao tác, tenant, quota và resource hay không.

### 2.1. Vì sao dùng HMAC thay vì SHA-256 thuần?

Sai lầm:

~~~text
signature = SHA256(secret || message)
~~~

Công thức tùy biến không tương đương HMAC, có thể tạo các vấn đề mật mã hoặc protocol khác tùy construction. Dùng primitive tiêu chuẩn:

~~~java
Mac mac = Mac.getInstance("HmacSHA256");
mac.init(new SecretKeySpec(secretBytes, "HmacSHA256"));
byte[] signature = mac.doFinal(canonicalBytes);
~~~

Không tự viết thuật toán HMAC, không dùng MD5 hay SHA-1 cho một protocol mới. Khóa cần có entropy cao và được cấp qua cơ chế quản lý bí mật; không tạo secret bằng cách ghép timestamp, username hoặc password yếu.

## 3. Hợp đồng ký phải được định nghĩa trước khi lập trình

Không tồn tại một cách sắp xếp canonical request giống nhau cho mọi đối tác. Có API ký:

- Method + request target + timestamp.
- Method + full path + query + body hash.
- Một tập HTTP headers đã chuẩn hóa.
- Toàn bộ body bytes, hoặc digest của body.
- Một chuỗi canonical theo tiêu chuẩn riêng, hoặc theo **RFC 9421 HTTP Message Signatures**.

**Luôn ưu tiên tài liệu chính thức, SDK và test vectors của upstream.** Không lấy một ví dụ HMAC của đối tác A để áp cho đối tác B.

### 3.1. Hợp đồng HMAC-SHA256-V1 minh họa trong bài

Để thực hành nhất quán, ta định nghĩa một protocol **tự chứa, giả định**:

| Trường trong canonical text | Giá trị / quy tắc |
| --- | --- |
| Version | Chính xác `HMAC-SHA256-V1` |
| Method | HTTP method uppercase, ví dụ `POST` |
| Raw target | Raw path + dấu `?` + raw query nếu có; mặc định path `/` |
| Authority | Tên host ASCII lowercase, không có port khác mặc định trong demo |
| Content-Type | Chính xác `application/json` cho request có JSON body |
| Key ID | Một ID công khai ổn định, ví dụ `partner-2026-a` |
| Timestamp | Unix epoch **seconds**, chữ số thập phân ASCII |
| Nonce | ID ngẫu nhiên mới cho từng attempt gửi |
| Idempotency key | ID của một **logical operation** có side effect |
| Body hash | Base64 của SHA-256 trên **body bytes thực gửi** |

Các trường được nối theo đúng thứ tự, phân tách bằng một ký tự LF (`\n`) và **không có LF cuối cùng**.

~~~text
HMAC-SHA256-V1
POST
/v1/payments?mode=reserve
payments.partner.example
application/json
partner-2026-a
1796960400
5bf08efb-7d7c-4476-9d87-6817e77986e6
payment-op-991
<base64-sha256-cua-body>
~~~

Chính các **UTF-8 bytes của chuỗi trên** mới là dữ liệu HMAC. Chỉ đổi một dấu cách, thay CRLF cho LF hoặc thêm newline cuối cũng tạo chữ ký khác.

### 3.2. Quy ước an toàn cho trường ký

Trong protocol demo:

- Scheme phải là HTTPS, hostname phải nằm trong allowlist.
- Chỉ demo host không có port tùy biến; production phải quy định canonical authority cho cả default port và port tường minh.
- Raw target chỉ chứa ASCII đã percent-encode đúng hợp đồng; không cho CR/LF hoặc control chars.
- Key ID và idempotency key theo mẫu ký tự được phép, không có newline.
- Nonce được tạo bằng nguồn ngẫu nhiên đủ entropy; không lấy trực tiếp từ timestamp.
- Timestamp không có dấu phẩy, milliseconds, số thập phân hoặc timezone string.
- Content-Type trong canonical và trên wire phải đồng nhất.
- Body hash luôn tính trên byte array cuối cùng được gửi, bao gồm trường hợp body rỗng.

Trong production có thể cần ký thêm `X-Tenant-ID`, `Content-Encoding`, version API hoặc một tập header đặc thù. Nếu một header quan trọng thay đổi quyền hoặc ý nghĩa nghiệp vụ, phải cân nhắc đưa nó vào tập được ký.

### 3.3. Bảng signed và unsigned headers

| Thành phần | Demo có ký? | Lý do |
| --- | --- | --- |
| Method và raw target | Có | Chống tráo thao tác/đường dẫn/query |
| Host/authority | Có | Ràng buộc chữ ký với upstream |
| Content-Type | Có | Chống thay diễn giải body |
| Key ID | Có | Tránh tráo danh tính key trong metadata |
| Timestamp, nonce | Có | Ràng buộc freshness và replay check |
| Idempotency key | Có | Ràng buộc logical operation |
| SHA-256 body digest | Có | Chống sửa body bytes |
| Accept | Không trong demo | Nếu ảnh hưởng business semantics, contract nên đưa vào |
| User-Agent | Không trong demo | Thường có thể bị runtime thêm/sửa |
| Content-Length | Không trong demo | Transport có thể dùng chunked framing |
| X-Request-ID | Không trong demo | Tracing metadata, không quyết định quyền |
| Authorization | Không sử dụng trong demo | Nếu thêm token, cần định nghĩa protocol riêng |

Việc một header không được ký không có nghĩa nó vô hại; đó là quyết định trade-off và phải được kiểm thử.

## 4. Luồng ký và xác minh request

~~~mermaid
sequenceDiagram
    participant Caller as Integration service
    participant Signer as HMAC signer
    participant Client as HTTP transport
    participant Proxy as Gateway/proxy
    participant Server as Upstream verifier
    Caller->>Caller: Encode body một lần thành bytes
    Caller->>Signer: method, target, host, headers, body bytes
    Signer->>Signer: SHA-256(body bytes)
    Signer->>Signer: timestamp, nonce, key ID
    Signer->>Signer: Tạo canonical bytes và HMAC-SHA256
    Signer-->>Caller: Signature + metadata
    Caller->>Client: Gửi đúng body bytes đã ký
    Client->>Proxy: HTTPS request
    Proxy->>Server: Forward request theo hợp đồng
    Server->>Server: Validate fields, timestamp, key
    Server->>Server: Reconstruct canonical bytes
    Server->>Server: HMAC + constant-time compare
    Server->>Server: Replay check + authorization
    Server-->>Client: Status và response
    Client-->>Caller: Kết quả hoặc lỗi
~~~

**Điểm bất biến quan trọng:** client và server phải nhìn thấy cùng dãy bytes và cùng dạng canonical của những thành phần đã ký. Nếu có gateway rewrite URL hoặc nén/giải nén body, cần ký/xác minh ở đúng vị trí trong pipeline hoặc định nghĩa canonicalization không phụ thuộc vào bước biến đổi đó.

### 4.1. Không ký hai phiên bản của cùng request

Ví dụ sai:

1. Tạo JSON string A để hash/ký.
2. Truyền DTO gốc vào `bodyValue(dto)`.
3. Framework serialize lại thành JSON string B.
4. A và B khác nhau ở whitespace/thứ tự field/number format.
5. Server kiểm tra body B nên từ chối chữ ký.

Ví dụ đúng:

1. Serialize DTO **một lần** thành `byte[] payload`.
2. Tính digest từ `payload`.
3. HMAC với digest và metadata.
4. Gửi chính `payload` làm body, không serialize DTO lại.
5. Test server ghi raw bytes và so với bytes đã hash.

## 5. Canonical method, path và query string

### 5.1. Method phải chính xác

`GET`, `POST`, `PUT`, `PATCH` và `DELETE` là các method khác nhau. Nếu canonical string ghi `POST` mà wire request là `GET`, verifier phải từ chối. Không biến tất cả method thành GET khi tính chữ ký.

### 5.2. Raw path khác decoded path

Hai request target có thể bị framework biểu diễn khác nhau:

~~~text
/v1/items/A%2FB
/v1/items/A/B
~~~

Trong ví dụ đầu, `%2F` là percent-encoding của dấu slash; trong ví dụ sau, slash là path separator. Chúng không nhất thiết chỉ tới cùng resource. Đừng decode rồi encode lại path giữa bước ký và bước gửi.

### 5.3. Query order và percent encoding

~~~text
/v1/search?q=a%20b&tag=blue&tag=red
/v1/search?tag=red&tag=blue&q=a+b
~~~

Hai chuỗi có thể được server xử lý tương đương trong một số hoàn cảnh, nhưng **raw bytes khác nhau**. Với hợp đồng demo, ký **raw query như được gửi**, không sắp xếp lại. Nếu nhà cung cấp yêu cầu sort, phải có quy tắc chính xác cho duplicate keys, empty values, percent-encoding và thứ tự UTF-8.

| Trường hợp | Cần thống nhất |
| --- | --- |
| Query order | Giữ nguyên hay sort theo key/value encoded |
| Duplicate parameter | Giữ tất cả hay combine, thứ tự nào |
| Empty value | `a=` khác `a` không |
| Space | `%20` hoặc `+` theo quy tắc |
| Percent encoding | `%2F` so với `%2f` và decode/re-encode |
| Unicode | NFC/NFD hoặc raw UTF-8 percent-encoded |
| Trailing slash | `/items` khác `/items/` hay không |
| Default path | Empty path được chuẩn hóa thành `/` |
| Fragment | Không gửi trong HTTP request target; không ký fragment |

**Không tự chuẩn hóa Unicode NFC** trừ khi hợp đồng nêu rõ. Hai phía có thể serialize chuỗi Unicode thành các byte sequence khác nhau dù hiển thị giống hệt.

### 5.4. Dùng URI đã quyết định cuối cùng

Với JDK HttpClient, có thể lấy:

~~~java
String rawPath = uri.getRawPath();
if (rawPath == null || rawPath.isEmpty()) {
    rawPath = "/";
}
String rawTarget = rawPath
        + (uri.getRawQuery() == null
                ? "" : "?" + uri.getRawQuery());
~~~

Tuy vậy, `URI.getRawPath()` không tự chứng minh transport sẽ gửi đúng request target đó trong mọi cấu hình proxy/redirect. Cần integration test capture request line hoặc HTTP/2 pseudo-headers tương ứng.

## 6. Tính digest trên body bytes, không trên ý nghĩa JSON

SHA-256 là hàm băm của **bytes**:

\[
d = SHA256(bodyBytes)
\]

Đối với JSON:

~~~json
{"orderId":"O-17","amount":125000}
~~~

khác bytes với:

~~~json
{
  "amount": 125000,
  "orderId": "O-17"
}
~~~

Dù cả hai JSON biểu diễn cùng dữ liệu theo mô hình nghiệp vụ, thứ tự trường, whitespace và newline khác nên SHA-256 và HMAC khác.

### 6.1. Dùng JSON serialization một lần

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;

byte[] payload = objectMapper.writeValueAsBytes(command);

// Ký SHA-256(payload) và HMAC canonical request.
// Gửi chính payload bằng BodyPublisher hoặc ByteArrayEncoder,
// không truyền command vào serializer thứ hai.
~~~

Nếu JSON serializer có cấu hình đổi timezone, decimal precision, escaping hoặc ordering, hãy chốt cấu hình trước khi serialize. Dùng `BigDecimal` cho tiền khi contract đòi hỏi decimal chính xác; không tự chuyển sang `double` trước khi ký.

### 6.2. Body rỗng không đồng nghĩa thiếu digest

Với body rỗng, SHA-256 vẫn có giá trị xác định, không phải chuỗi rỗng:

~~~text
SHA256(empty bytes)
= e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

Nếu header yêu cầu Base64, phải Base64 encode 32 digest bytes của SHA-256(empty), không Base64 encode text hex. Nếu ký body `null` dạng bốn byte JSON, digest khác body dài 0 byte.

### 6.3. Content-Type, charset và content coding

Với demo, gửi `Content-Type: application/json` và dùng UTF-8 bytes. Nếu wire gửi `application/json; charset=UTF-8`, canonical Content-Type phải phù hợp chính sách của server — không coi hai chuỗi header tự tương đương trong HMAC.

Nếu gzip được áp dụng **sau khi hash**, server có thể hash compressed bytes rồi nhận digest khác. Chọn rõ:

- Ký/digest **representation data trước content coding**, hoặc
- Ký/digest **payload bytes sau content coding**.

Cả hai cần định nghĩa theo protocol; với demo, **không nén body**. Chunked transfer framing và HTTP/2 frame bytes không phải application body bytes; không hash tùy tiện chunk delimiters.

## 7. Timestamp: chống request cũ bị phát lại

Timestamp thường là Unix epoch seconds theo UTC:

~~~java
long epochSeconds = java.time.Instant.now().getEpochSecond();
String value = Long.toString(epochSeconds);
~~~

Server kiểm tra timestamp nằm trong cửa sổ cho phép, ví dụ:

\[
|serverNowSeconds - requestTimestampSeconds| \le 300
\]

Con số 300 giây chỉ là **ví dụ về policy**, không phải một giới hạn chuẩn của HMAC. Hợp đồng thật có thể dùng 30 giây, 5 phút, hoặc timestamp milliseconds. Phải thống nhất đơn vị.

### 7.1. Sai đơn vị seconds/milliseconds

~~~java
long seconds = Instant.now().getEpochSecond(); // Ví dụ 1_796_960_400
long millis = Instant.now().toEpochMilli();     // Ví dụ 1_796_960_400_000
~~~

Nếu server chờ seconds mà nhận milliseconds, timestamp sẽ bị đánh giá ở một thời điểm rất xa. Không sửa bằng cách tăng cửa sổ vô hạn; sửa contract và test.

### 7.2. Sai clock skew

Nếu NTP trên máy client lệch 8 phút so với server và server chỉ cho phép ±5 phút, mọi request dù ký đúng cũng có thể bị từ chối. Cần:

- Đồng bộ thời gian qua nguồn tin cậy và đo clock drift.
- Dùng `Instant`/`Clock`, không dùng timezone local string.
- Không tin timestamp do user input ngoài quyết định.
- Ghi metrics cho lỗi `TIMESTAMP_OUT_OF_WINDOW` mà không log key.
- Đưa clock vào dependency để test fixed time và skew.

Đừng coi timestamp là nonce. Hai request trong cùng một giây có cùng timestamp, và kẻ tấn công vẫn có thể phát lại request còn trong cửa sổ cho phép.

## 8. Nonce và replay protection

**Nonce** là một giá trị mới, khó đoán, được gửi với mỗi attempt và được đưa vào nội dung ký. Server lưu các nonce đã được xác minh trong một khoảng thời gian để phát hiện request lặp.

Ví dụ Java:

~~~java
String nonce = java.util.UUID.randomUUID().toString();
~~~

Một UUID ngẫu nhiên (v4) có entropy đủ lớn cho nhiều trường hợp tích hợp; hệ thống có yêu cầu nghiêm ngặt hơn có thể tạo 128–256 random bits bằng `SecureRandom` và mã hóa Base64url. Nonce không phải secret, nhưng phải có rủi ro va chạm thấp và được ký để không bị thay thế.

### 8.1. Replay cache phải dùng thao tác atomic

Không triển khai:

~~~text
if (!cache.contains(keyId, nonce)) {
    cache.put(keyId, nonce);
    acceptRequest();
}
~~~

Hai request song song có thể cùng thấy “chưa tồn tại” và đều được chấp nhận. Thay bằng thao tác **insert-if-absent atomic** theo key như `keyId:nonce` (và tenant nếu có), với TTL phù hợp cửa sổ timestamp. Ở môi trường nhiều replica, replay cache phải có tính nhất quán đủ cho yêu cầu bảo mật; local cache trên từng pod có thể cho cùng nonce qua nhiều pods.

### 8.2. Thứ tự kiểm tra hợp lý

1. Parse và giới hạn header/body kích thước hợp lệ.
2. Xác minh version/algorithm allowlist và timestamp window.
3. Tìm secret theo key ID với scope phù hợp.
4. Tính body hash, canonical string, HMAC và so sánh constant-time.
5. Chỉ sau chữ ký đúng mới ghi nonce vào replay cache, tránh request giả đầu độc cache.
6. Kiểm tra quyền, idempotency/quota và thực hiện nghiệp vụ theo policy.

Thứ tự authorization và replay insertion có thể phụ thuộc semantics của server, nhưng **replay check phải không có race** và không được chấp nhận nonce trùng. Khi replay store lỗi, policy an toàn thường là fail closed cho thao tác nhạy cảm.

### 8.3. Nonce khác idempotency key

| Thành phần | Khi retry cùng logical operation | Vai trò |
| --- | --- | --- |
| Nonce | **Tạo mới cho mỗi signed attempt** | Chống replay cùng request chữ ký |
| Timestamp | **Tạo mới gần thời điểm gửi attempt** | Chống request quá cũ/quá tương lai |
| HMAC signature | **Tính lại cho mỗi attempt** | Bảo vệ nonce/timestamp và request |
| Idempotency key | **Giữ nguyên** nếu server hỗ trợ | Tránh thực hiện lặp side effect |
| Operation ID | Thường giữ nguyên | Tương quan một thao tác nghiệp vụ |
| Attempt ID | Mới cho mỗi lần thử | Chẩn đoán retries |

Nếu server dùng replay cache, gửi lại nguyên một signed request với cùng nonce thường phải bị từ chối, dù body không thay đổi. Tạo nonce/timestamp/signature mới **không** có nghĩa được phép tạo idempotency key mới cho POST.

## 9. Key ID, rotation và bảo vệ secret

Một hệ thống thường gửi **key ID không bí mật** để server biết nên dùng secret nào:

~~~http
X-Key-Id: partner-2026-a
~~~

Key ID không được tự cho phép chọn tùy ý secret của tenant khác. Server phải ánh xạ key ID tới đúng principal, environment, trạng thái active và scope. Bản thân key ID cũng nên được đưa vào canonical string để ràng buộc metadata của chữ ký.

### 9.1. Secret storage

Ưu tiên secret manager hoặc cơ chế secret injection có audit và quyền tối thiểu. Tránh:

- Hardcode shared secret trong Java, YAML hoặc image.
- Đưa secret vào URL/query.
- Truyền qua CLI argument dễ bị ghi trong process list.
- Log `SecretKeySpec`, canonical string chứa dữ liệu nhạy cảm, raw request headers/body.
- Dùng một secret chung cho staging/prod, Catalog/Billing hoặc nhiều tenant.

Khóa HMAC-SHA256 nên được tạo ngẫu nhiên với entropy đủ cao, ví dụ 256-bit random key theo policy. Nếu secret được provider trả ở dạng Base64, **phải Base64 decode ra bytes** trước khi dùng làm HMAC key; không dùng UTF-8 bytes của text Base64 trừ khi contract chủ động định nghĩa như vậy.

### 9.2. Key rotation với overlap

Một quy trình khi upstream cho phép nhiều key cùng hiệu lực:

1. Tạo key mới và key ID mới, lưu trong secret manager.
2. Upstream cho phép kiểm tra chữ ký của cả key mới và key cũ trong window chuyển đổi.
3. Client chuyển provider sang key mới, ký những attempt mới bằng key ID mới.
4. Theo dõi signature failures và traffic còn sử dụng version cũ.
5. Revoke secret cũ sau khi xác minh tất cả workload đã cập nhật.
6. Xóa bản sao secret cũ theo chính sách và audit.

Nếu nhà cung cấp không hỗ trợ hai key hoạt động song song, cần kế hoạch cutover có thể gián đoạn. Không cho rằng chỉ đổi key ID ở header là đủ: **HMAC phải được tính bằng secret tương ứng**.

## 10. Java 17: tạo chữ ký HMAC-SHA256 đúng cách

Java cung cấp `javax.crypto.Mac` và `SecretKeySpec` để triển khai HMAC theo primitive tiêu chuẩn.

~~~java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSha256 {
    private HmacSha256() {}

    public static String signBase64(
            byte[] secret,
            String canonicalText) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));
        byte[] tag = mac.doFinal(
                canonicalText.getBytes(StandardCharsets.UTF_8));
        return Base64.getEncoder().encodeToString(tag);
    }
}
~~~

Điểm cần lưu ý:

- `Mac` có trạng thái mutable; **không dùng chung một instance Mac giữa nhiều threads**. Tạo instance mới theo attempt hoặc quản lý pool/thread-local đúng cách sau đánh giá kỹ.
- `HmacSHA256` là tên thuật toán Java chuẩn; `SHA-256` trong `MessageDigest` dùng cho body hash.
- Base64 chuẩn có các ký tự `+`, `/`, `=`; Base64url là dạng khác. Hợp đồng phải nêu rõ dạng output.
- Secret phải là bytes thực của key; không tự nối password và salt nếu provider không định nghĩa.
- Không in canonical text hoặc chữ ký vào logs mặc định. Chữ ký đôi khi bị capture và phát lại nếu replay protection yếu.

### 10.1. Golden vector riêng cho primitive HMAC

Có thể kiểm tra primitive bằng test vector HMAC-SHA256 được công bố trong RFC 4231:

~~~java
import static java.nio.charset.StandardCharsets.UTF_8;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

@Test
void hmacSha256MatchesPublishedVector() throws Exception {
    byte[] key = new byte[20];
    Arrays.fill(key, (byte) 0x0b);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(key, "HmacSHA256"));

    String hex = HexFormat.of().formatHex(
            mac.doFinal("Hi There".getBytes(UTF_8)));

    assertEquals(
            "b0344c61d8db38535ca8afceaf0bf12b881dc200c9833da726e9376c2e32cff7",
            hex);
}
~~~

Đây là **known-answer test** cho HMAC-SHA256, không phải một full HTTP request test vector. Tiếp theo phải có golden vectors cho canonical string và signature **theo contract của đối tác**.

## 11. Java 17: tạo HTTP request từ đúng body bytes đã ký

Ví dụ dưới đây minh họa factory ký POST JSON theo **HMAC-SHA256-V1 giả định** của bài. Nó giới hạn destination về một HTTPS host không có port tùy chỉnh, dùng body byte array được copy và đọc secret qua provider.

~~~java
import java.net.URI;
import java.net.http.HttpRequest;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.time.Duration;
import java.util.Arrays;
import java.util.Base64;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedPaymentRequestFactory {
    public interface KeyProvider {
        SigningKey current();
    }

    public static final class SigningKey {
        private final String id;
        private final byte[] secret;

        public SigningKey(String id, byte[] secret) {
            if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
                throw new IllegalArgumentException("Invalid key ID");
            }
            if (secret == null || secret.length < 32) {
                throw new IllegalArgumentException(
                        "Signing key too short");
            }
            this.id = id;
            this.secret = secret.clone();
        }

        public String id() {
            return id;
        }

        public byte[] secretCopy() {
            return secret.clone();
        }

        @Override
        public String toString() {
            return "SigningKey(REDACTED)";
        }
    }

    private static final String HOST = "payments.partner.example";
    private static final String CONTENT_TYPE = "application/json";

    private final KeyProvider keys;
    private final Clock clock;

    public SignedPaymentRequestFactory(
            KeyProvider keys, Clock clock) {
        this.keys = Objects.requireNonNull(keys);
        this.clock = Objects.requireNonNull(clock);
    }

    public HttpRequest signedPostJson(
            URI uri, byte[] jsonBody, String idempotencyKey)
            throws GeneralSecurityException {

        Objects.requireNonNull(uri);
        Objects.requireNonNull(jsonBody);
        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || !HOST.equalsIgnoreCase(uri.getHost())
                || uri.getPort() != -1
                || uri.getRawUserInfo() != null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                    "Payment URI is not allowed");
        }

        if (idempotencyKey == null
                || !idempotencyKey.matches("[A-Za-z0-9_-]{1,128}")) {
            throw new IllegalArgumentException(
                    "Invalid idempotency key");
        }

        String path = uri.getRawPath();
        if (path == null || path.isEmpty()) {
            path = "/";
        }
        String target = path + (uri.getRawQuery() == null
                ? "" : "?" + uri.getRawQuery());

        // Protocol demo yêu cầu raw target đã percent-encode thành ASCII.
        for (int i = 0; i < target.length(); i++) {
            char ch = target.charAt(i);
            if (ch < 0x21 || ch > 0x7e) {
                throw new IllegalArgumentException(
                        "Request target must be encoded as ASCII");
            }
        }

        byte[] body = jsonBody.clone(); // Freeze bytes for hash and send.
        byte[] sha256 =
                MessageDigest.getInstance("SHA-256").digest(body);
        String bodyHash =
                Base64.getEncoder().encodeToString(sha256);

        SigningKey key = keys.current(); // One atomic key snapshot.
        String timestamp =
                Long.toString(clock.instant().getEpochSecond());
        String nonce = UUID.randomUUID().toString();

        String canonical = String.join("\n",
                "HMAC-SHA256-V1",
                "POST",
                target,
                HOST,
                CONTENT_TYPE,
                key.id(),
                timestamp,
                nonce,
                idempotencyKey,
                bodyHash);

        byte[] secret = key.secretCopy();
        String signature;
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secret, "HmacSHA256"));
            signature = Base64.getEncoder().encodeToString(
                    mac.doFinal(canonical.getBytes(
                            StandardCharsets.UTF_8)));
        } finally {
            Arrays.fill(secret, (byte) 0);
        }

        return HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(8))
                .header("Content-Type", CONTENT_TYPE)
                .header("X-Key-Id", key.id())
                .header("X-Timestamp", timestamp)
                .header("X-Nonce", nonce)
                .header("X-Idempotency-Key", idempotencyKey)
                .header("X-Content-SHA256", bodyHash)
                .header("X-Signature", "v1=" + signature)
                .POST(HttpRequest.BodyPublishers.ofByteArray(body))
                .build();
    }
}
~~~

### 11.1. Những ràng buộc cố ý trong ví dụ

- Chỉ nhận `https://payments.partner.example` **không có port tường minh**; phải mở rộng canonical authority có kiểm soát nếu cần `:443` hoặc port riêng.
- Không follow redirect trong transport của client có credential (xem mục sau).
- Đã có `X-Idempotency-Key` và body SHA-256 trong canonical.
- `SigningKey` không để lộ secret qua `toString`; constructor và accessor copy mảng để giảm mutable alias.
- Dùng cùng `body` cho hash và `BodyPublishers.ofByteArray`; không gọi JSON serializer lần nữa.
- `Arrays.fill(secret,0)` chỉ xóa bản copy ở method, không chứng minh các bản sao khác hoặc JCE provider memory đã bị xóa.
- Không dùng một `Mac` singleton chung giữa requests.
- Ví dụ chưa có hạn mức kích thước body, validation business, authz hoặc replay cache — đó là việc cần làm trong hệ thống hoàn chỉnh.

### 11.2. Tạo HttpClient dùng chung, tắt redirect

~~~java
import java.net.http.HttpClient;
import java.time.Duration;

HttpClient transport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

// Mỗi attempt tạo HttpRequest đã ký mới,
// còn transport dùng chung kết nối/pool theo vòng đời ứng dụng.
~~~

Với redirect hợp lệ, không tự chuyển secret/signature sang host mới. Phải kiểm tra Location và tạo signed request mới cho target được phép theo hợp đồng. Một redirect có thể đổi method (ví dụ 303) nên chữ ký cũ không còn phù hợp.

## 12. Ràng buộc chính xác body, headers và connection lifecycle

Một lỗi ký khó phát hiện là client ký ở một tầng nhưng request bị biến đổi ở tầng dưới:

| Thay đổi sau khi ký | Ảnh hưởng |
| --- | --- |
| JSON serializer chạy lại | Whitespace, field order, escapes, decimal format có thể khác |
| Compression được thêm tự động | Body bytes trên wire khác digest |
| Header Content-Type được framework bổ sung charset | Canonical header và wire header khác |
| Query builder sort parameters | Raw request target khác |
| Redirect đổi method/path/host | Canonical request không còn khớp |
| Proxy rewrite path/host | Verifier phía sau proxy nhìn target khác |
| Retry dùng body publisher một lần | Body attempt sau rỗng hoặc thiếu |
| Streaming upload chưa được buffer | Không có final digest trước khi gửi headers |

### 12.1. Lớp nào nên đặt signer?

Signer cần ở **sau khi method/URI/headers/body được quyết định** nhưng **trước khi bytes được gửi**. Với JDK `HttpRequest.BodyPublishers.ofByteArray`, có thể tự kiểm soát body bytes. Với Spring `RestClient`, interceptor có thể nhận body byte array đã qua converter; với WebClient, `ExchangeFilterFunction` chạy trước khi body encoder hoàn tất nên không bảo đảm có final bytes để hash. Với OpenFeign, `RequestInterceptor` thường làm việc trên template, cần xác minh rằng chữ ký dùng đúng body bytes sau encoder và target sau template expansion.

**Không cố khắc phục lỗi mismatch bằng cách tắt kiểm tra body hash**. Nếu body có dữ liệu nghiệp vụ quan trọng như số tiền hoặc tài khoản, bỏ body khỏi chữ ký là mất thuộc tính bảo vệ thiết yếu.

### 12.2. Request signing không thay thế connection security

HMAC không quản lý DNS, TCP, TLS, connection pool hoặc response lifecycle. Vẫn cần:

- HTTPS và hostname verification, không dùng trust-all certificate.
- Connect/read/pool acquire/overall deadline phù hợp.
- Client singleton/connection reuse theo upstream/policy.
- Response body được consume/close trong các nhánh thành công và lỗi.
- Retry theo idempotency, body replayability và budget.
- Credential tách biệt giữa origin/tenant và không gửi nhầm qua proxy.

## 13. Spring RestClient: ký khi đã có body bytes cuối cùng

`ClientHttpRequestInterceptor` trong Spring RestClient nhận `byte[] body` từ request converter trong flow hỗ trợ buffering/interception. Có thể tính digest và signature từ bytes đó rồi chuyển **chính body** cho HTTP transport.

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.web.client.RestClient;

ClientHttpRequestInterceptor signing = (request, body, execution) -> {
    String operationKey = request.getHeaders()
            .getFirst("X-Idempotency-Key");
    if (operationKey == null) {
        throw new IllegalArgumentException(
                "Missing idempotency key");
    }

    // WireSigner/SignedFields là abstraction của ứng dụng,
    // không phải các class có sẵn trong Spring.
    SignedFields sig = wireSigner.sign(
            request.getMethod().name(),
            request.getURI(),
            request.getHeaders().getContentType(),
            body,
            operationKey);

    HttpHeaders h = request.getHeaders();
    h.set("X-Key-Id", sig.keyId());
    h.set("X-Timestamp", sig.timestamp());
    h.set("X-Nonce", sig.nonce());
    h.set("X-Content-SHA256", sig.bodyHash());
    h.set("X-Signature", sig.signatureHeader());

    return execution.execute(request, body);
};

RestClient paymentClient = RestClient.builder()
        .baseUrl("https://payments.partner.example")
        .requestInterceptor(signing)
        .build();
~~~

`wireSigner` cần triển khai đúng canonical contract mục 3 và xác nhận Content-Type không null. Interceptor chạy sau signer mà tự đổi body hoặc header có thể làm chữ ký không khớp. Với streaming body không được buffer, đừng giả định interceptor luôn có toàn bộ bytes cần hash.

### 13.1. Ký đúng thời điểm

Một gateway nên thực hiện theo trình tự: (1) chọn method/target cuối cùng, (2) encode body, (3) tính digest, (4) ký, (5) gửi không biến đổi. Cấu hình gzip, redirect và retry của underlying transport có thể làm bước (5) khác message đã ký. Kiểm thử server nhận raw bytes để phát hiện.

Nếu retry bắt đầu từ tầng service, RestClient xây lại request và interceptor có thể ký lại nonce/timestamp. Nếu transport tự retry một request đã ký, nó có thể gửi lại nonce cũ; kiểm tra chính sách retry nhiều tầng. Với upload lớn, dùng streaming-signature protocol do provider hỗ trợ thay vì buffer toàn bộ file.

## 14. Spring WebClient: serialize một lần và ký trong Mono.defer

`ExchangeFilterFunction` chạy trước bước body encoder hoàn tất. Do vậy filter chỉ nhìn request metadata không nhất thiết có final body bytes. Với JSON nhỏ, serialize một lần và tạo signature từ `byte[]`, sau đó dùng chính array đó làm body.

~~~java
import java.net.URI;
import reactor.core.publisher.Mono;
import org.springframework.http.MediaType;

Mono<PaymentResponse> submit(
        PaymentCommand command,
        String idempotencyKey) {

    return Mono.defer(() -> {
        byte[] payload;
        try {
            payload = mapper.writeValueAsBytes(command);
        } catch (Exception ex) {
            return Mono.error(ex);
        }

        URI target = URI.create(
                "https://payments.partner.example/v1/payments");

        // AppSigner/SignedFields do ứng dụng triển khai
        // với canonical contract mục 3.
        SignedFields sig = signer.signPostJson(
                target, payload, idempotencyKey);

        return webClient.post()
                .uri(target)
                .contentType(MediaType.APPLICATION_JSON)
                .header("X-Key-Id", sig.keyId())
                .header("X-Timestamp", sig.timestamp())
                .header("X-Nonce", sig.nonce())
                .header("X-Idempotency-Key", idempotencyKey)
                .header("X-Content-SHA256", sig.bodyHash())
                .header("X-Signature", sig.signatureHeader())
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(PaymentResponse.class);
    });
}
~~~

`PaymentCommand`, `PaymentResponse`, `mapper`, `signer` và `SignedFields` là thành phần của ứng dụng. Cần bắt `GeneralSecurityException` thành `Mono.error` nếu abstraction signer của bạn ném checked exception. Đảm bảo codec ghi đúng byte array, không reserialize DTO hoặc tự nén sau khi ký.

Vì signer chạy trong `Mono.defer`, một lần resubscribe qua Reactor `retryWhen` có timestamp/nonce mới. **Idempotency key của logical operation vẫn giữ nguyên.** Tạo key mới mỗi retry có thể tạo side effect trùng.

### 14.1. Không buffer stream vô hạn để ký

Với `Flux<DataBuffer>` hoặc file upload lớn, không gọi `collectList()` để tính digest mà không giới hạn; nguy cơ OOM hoặc treo. Thay bằng protocol chunk-signing/trailers do upstream chấp nhận hoặc hash một nguồn replayable trước rồi mở lại để gửi đúng bytes. Body stream đã tiêu thụ một lần không tự replay được.

## 15. OkHttp và OpenFeign: chọn đúng lớp signing

### 15.1. OkHttp

OkHttp có application interceptor cho logical call và network interceptor cho từng exchange. Nếu interceptor khác nén body sau signing, chữ ký sai. Nếu redirect đổi target, signature cũ không còn phù hợp.

Với JSON nhỏ, ký payload đã serialize rồi tạo body từ đúng bytes:

~~~java
RequestBody body = RequestBody.create(
        payload, MediaType.parse("application/json"));

Request request = new Request.Builder()
        .url("https://payments.partner.example/v1/payments")
        .header("X-Key-Id", signed.keyId())
        .header("X-Timestamp", signed.timestamp())
        .header("X-Nonce", signed.nonce())
        .header("X-Idempotency-Key", idempotencyKey)
        .header("X-Content-SHA256", signed.bodyHash())
        .header("X-Signature", signed.signatureHeader())
        .post(body)
        .build();
~~~

Đây là snippet minh họa; cần import `okhttp3.*`, dùng version OkHttp phù hợp và tạo `signed` từ final URI/body. Không tự follow redirect sang origin lạ. Dùng lại OkHttpClient/connection pool và đóng Response ở mọi nhánh.

### 15.2. Spring Cloud OpenFeign

Feign `RequestInterceptor` làm việc với `RequestTemplate`, không luôn nhìn thấy body bytes cuối sau encoder và target sau expansion. Với protocol yêu cầu ký raw bytes, cân nhắc wrapper gần `feign.Client.execute(Request, Options)`, nơi `Request.body()` đã encode. Hãy test request thực sau proxy/transport, xác định redirect và retry có gửi lại chữ ký cũ không.

Chữ ký của Catalog, Billing hay Payment không nhất thiết dùng cùng canonical contract. Không đặt một HMAC interceptor toàn cục cho mọi Feign clients nếu các upstream dùng secrets, header names và policy khác nhau.

## 16. Server verifier: xác minh có giới hạn và an toàn

Một server nhận request cần thực hiện:

~~~mermaid
flowchart TD
    A["Nhận raw body + headers có giới hạn"] --> B{"Format/version hợp lệ?"}
    B -- "Không" --> X["Reject"]
    B -- "Có" --> C{"Timestamp còn hiệu lực?"}
    C -- "Không" --> X
    C -- "Có" --> D["Chọn secret theo key ID và principal"]
    D --> E["SHA-256 trên body thực nhận"]
    E --> F["Tạo canonical bytes chính xác"]
    F --> G["Tính HMAC-SHA256 expected"]
    G --> H{"Constant-time compare?"}
    H -- "Không" --> X
    H -- "Có" --> I{"Nonce chưa được sử dụng?"}
    I -- "Không" --> X
    I -- "Có" --> J["Reserve nonce atomically"]
    J --> K["Authorization, idempotency, quota"]
    K --> L["Thực thi nghiệp vụ"]
~~~

Chi tiết:

1. Đặt giới hạn cho body, header count và header length trước decode.
2. Reject duplicate headers signing hoặc định nghĩa cách xử lý duy nhất; tránh proxy và app chọn giá trị khác nhau.
3. Kiểm tra version/algorithm allowlist, key ID, Base64 hợp lệ và tag length 32 bytes.
4. Parse timestamp seconds không overflow, giới hạn độ lệch quá khứ/tương lai.
5. Chọn đúng secret theo key ID, tenant, environment, trạng thái active.
6. Hash actual body bytes tại đúng verification boundary.
7. Tạo canonical bytes theo thứ tự, UTF-8, LF và authority giống signer.
8. Tính HMAC và so tag bằng hàm time-safe.
9. Sau signature hợp lệ, reserve nonce atomic trong replay store.
10. Kiểm tra authorization, idempotency và business validation trước commit.

### 16.1. So sánh signature bằng bytes

~~~java
import java.security.MessageDigest;
import java.util.Base64;

boolean matchSignature(byte[] expectedRawTag, String b64) {
    // Đã giới hạn độ dài header trước khi vào hàm.
    byte[] submitted;
    try {
        submitted = Base64.getDecoder().decode(b64);
    } catch (IllegalArgumentException invalid) {
        return false;
    }
    return submitted.length == 32
            && MessageDigest.isEqual(expectedRawTag, submitted);
}
~~~

So sánh `String.equals` trên text Base64 không phải cách phù hợp cho security-sensitive comparison. `MessageDigest.isEqual` giảm rò rỉ timing ở bước compare, nhưng vẫn cần error handling không trở thành oracle cho việc dò key ID/secret.

Không trả expected HMAC, canonical text chứa PII, raw secret hoặc toàn body trong response khi chữ ký sai. Dùng error code và request ID an toàn.

## 17. Replay cache atomic và idempotency store

| Request | Timestamp | Nonce | Idempotency key | Kết quả |
| --- | --- | --- | --- | --- |
| Attempt đầu | T1 | N1 | OP-991 | Được xem xét theo hợp đồng |
| Phát lại nguyên request | T1 | N1 | OP-991 | Reject replay |
| Retry hợp lệ | T2 | N2 | OP-991 | Verify chữ ký mới, không tạo payment trùng |

Nonce và timestamp bảo vệ **freshness của signed request**. Idempotency key bảo vệ **side effect của logical operation**. Một request retry phải dùng nonce/timestamp mới nhưng idempotency key cũ.

### 17.1. Tránh race khi kiểm tra nonce

Đừng dùng `cache.contains` rồi `cache.put`: hai requests đồng thời có thể cùng vượt qua. Dùng atomic insert-if-absent với key `principal:keyId:nonce` và TTL. Trong cụm nhiều replicas, cache local từng pod không bảo đảm replay protection liên pod.

TTL phải bao phủ toàn thời gian nonce đó có thể xuất hiện trong một timestamp còn hợp lệ. Nếu cho phép skew ±300 giây, TTL quá ngắn có thể cho replay sau khi record nonce bị xóa.

### 17.2. Idempotency là quy tắc nghiệp vụ ở server

Idempotency store nên gắn operation key với principal, payload fingerprint và trạng thái xử lý. Khi retry tới lúc attempt đầu còn chạy, server có thể trả pending hoặc kết quả đã lưu theo contract. Nonce mới không được dùng làm lý do tạo payment thứ hai.

## 18. Retry, deadline và cancellation với signed requests

Một HTTP client có thể retry ở nhiều tầng: service, Reactor, Feign, Apache/OkHttp transport, gateway. Cần biết tầng nào tạo thêm network exchange, vì **một signed request được gửi lại nguyên xi** có thể bị replay cache reject.

| Lỗi | Có retry? | Cách ký |
| --- | --- | --- |
| GET 503 | Có thể, theo budget | Nonce/timestamp/tag mới |
| GET connect failure | Có thể | Ký khi attempt mới thực sự bắt đầu |
| POST 429 + Retry-After | Nếu contract và idempotency cho phép | Giữ operation key, ký mới |
| POST timeout sau body | Remote outcome UNKNOWN | Đối soát trước khi retry |
| Invalid signature | Không retry mù | Sửa canonicalization/key/clock |
| Key revoked | Thường không | Rotation theo quy trình |
| Body không replayable | Không | Không dùng stream đã tiêu thụ |
| Caller cancel trong backoff | Không | Không tạo attempt mới |
| Timestamp hết hạn | Không retry vô hạn | Kiểm tra clock và policy |

~~~mermaid
sequenceDiagram
    participant Caller
    participant Signer
    participant Server
    Caller->>Signer: OP-991, timestamp T1, nonce N1
    Signer-->>Caller: Signature S1
    Caller->>Server: POST attempt 1
    Server->>Server: Commit OP-991
    Server--xCaller: Response lost
    Caller->>Caller: Remote outcome UNKNOWN
    Caller->>Signer: OP-991, timestamp T2, nonce N2
    Signer-->>Caller: Signature S2
    Caller->>Server: POST attempt 2
    Server-->>Caller: Existing result/PENDING for OP-991
~~~

**Ký lại không làm retry POST tự an toàn.** Nếu không có idempotency/reconciliation, response bị mất vẫn có thể dẫn đến giao dịch trùng.

Khi caller cancel, dừng retry timer và exchange, cleanup body/connection. Không đánh dấu attempt chưa bắt đầu là đã gửi. Logical deadline phải bao gồm secret lookup, connection, request, backoff và đối soát.

## 19. Reverse proxy, HTTP/2, redirect và biến đổi request

### 19.1. Proxy rewrite target

Client ký:

~~~http
POST /public/v1/payments?mode=reserve HTTP/1.1
Host: api.example.com
~~~

Nhưng gateway forward:

~~~http
POST /internal/payments?mode=reserve HTTP/1.1
Host: payments-service.local
~~~

Nếu verifier phía sau gateway tạo canonical từ request đã rewrite, method có thể giống nhưng authority/path đã khác, nên HMAC không khớp. Giải pháp phải được thỏa thuận:

1. Xác minh chữ ký **tại gateway trước rewrite**.
2. Hoặc gateway bảo toàn original URI/authority qua metadata đáng tin cậy và verifier sử dụng đúng contract.
3. Hoặc định nghĩa canonical representation mà verifier phía sau thực sự nhìn thấy.

Không tin `X-Forwarded-Host` hoặc `X-Original-URI` do client ngoài tự gửi. Trusted gateway phải strip/overwrite các forwarded headers, và chỉ verifier tin gateway đã xác thực.

### 19.2. HTTP/2 và pseudo-headers

HTTP/2 sử dụng `:method`, `:path`, `:authority` thay vì request line/Host header theo dạng HTTP/1.1. Nếu protocol ký trực tiếp bytes của HTTP/1.1 request line, nó không tự tương thích HTTP/2. Hãy ký các semantic components chuẩn hóa theo hợp đồng, không ký TCP/TLS frames hoặc chunked transfer framing.

**RFC 9421 HTTP Message Signatures** cung cấp cách khai báo covered components, canonical signature base và trường `Signature-Input`/`Signature`. Nó **không giống** header `X-Signature` custom của demo. Nếu upstream hỗ trợ chuẩn, ưu tiên triển khai chuẩn đúng đầy đủ thay vì tự tạo canonicalization.

### 19.3. Redirect và Content-Encoding

Redirect có thể thay host, path hoặc HTTP method. Không tự copy chữ ký/key sang URL ngoài allowlist. Với target mới được phép, phải tạo request/signature mới theo redirect policy và credential scope.

Nếu body bị gzip **sau signing**, raw bytes mà verifier nhìn thấy có thể khác digest đã ký. Client và server phải thỏa thuận hash trước hay sau content coding. Với demo, không tự nén. HTTP `Content-Digest` theo RFC 9530 phân biệt rõ message content; custom `X-Content-SHA256` của bài không tự dùng cú pháp/semantics của RFC.

## 20. Chẩn đoán signature mismatch từng bước

| Triệu chứng | Nguyên nhân có thể | Kiểm tra an toàn |
| --- | --- | --- |
| Chỉ POST có body lỗi | JSON bytes/Content-Type khác | Digest raw body test fixture |
| GET cũng lỗi | Method/path/query/host/key/timestamp | Golden canonical vectors |
| URI có `%2F` lỗi | Decode/encode lại path | Capture raw request target |
| Query nhiều tham số lỗi | Order/duplicate handling | Test `a=1&b=2` vs `b=2&a=1` |
| Unicode lỗi | UTF-8/NFC/NFD | Hex bytes dữ liệu test, không dùng PII |
| Chỉ qua proxy lỗi | Rewrite host/path/coding | Tái tạo canonical ở boundary |
| Chỉ sau redirect lỗi | Thay target/method | Tắt redirect hoặc re-sign |
| Chỉ lúc retry lỗi | Reuse nonce/timestamp | Inspect attempt metadata |
| Lỗi sau thời gian dài | Cache signed request quá cũ | Ký sát thời điểm gửi |
| Lỗi một pod | Clock drift hoặc secret version cũ | Đối chiếu clock/key version |
| Lỗi ngẫu nhiên dưới tải | Dùng chung `Mac` mutable | Tạo Mac per attempt |
| Chỉ payload lớn lỗi | Streaming/buffer/compression | Byte cap và wire capture |
| HMAC đúng nhưng 401 | Replay, expiry, authorization | Phân loại lỗi sau verify |
| Rotation vừa xảy ra | Key ID và secret snapshot lệch | Atomic key snapshot |

Quy trình debug 8 bước:

1. Xác minh protocol version, thuật toán HMAC và encoding Base64/hex.
2. Xác minh key ID, environment và secret version **không in giá trị key**.
3. Kiểm tra timestamp seconds/milliseconds, UTC, skew và freshness window.
4. So method, raw path/query, authority và Content-Type bằng test fixture.
5. So SHA-256 của **bytes server nhận** với bytes mà client ký.
6. So golden canonical bytes/signature được chuẩn bị độc lập.
7. Kiểm tra mọi biến đổi do proxy, redirect, gzip, serializer và retry.
8. Nếu HMAC đã khớp, kiểm tra nonce replay, idempotency và authorization.

Không bật full wire logs với secret thật để chẩn đoán. Dùng fake credentials và request data được phép; log chỉ metadata và failure category.

## 21. Observability và bảo vệ bí mật

Một event có cấu trúc cho attempt ký request:

~~~json
{
  "dependency": "payments-provider",
  "operation": "reservePayment",
  "routeTemplate": "/v1/payments",
  "method": "POST",
  "signingVersion": "HMAC-SHA256-V1",
  "keyVersion": "partner-2026-a",
  "attempt": 2,
  "httpStatus": 503,
  "durationMillis": 214,
  "failureKind": "UPSTREAM_HTTP",
  "retryDecision": "STOP"
}
~~~

`keyVersion` chỉ được log nếu là metadata không nhạy cảm. Không ghi raw shared secret, HMAC tag, signing input/canonical chứa query PII, full body, Authorization hoặc API key. Không dùng nonce, idempotency key hay operation ID làm metric labels có cardinality cao.

### 21.1. Tách failure kinds

- `SIGNING_CONFIG_ERROR`: key/algorithm/version thiếu hoặc sai.
- `CANONICALIZATION_ERROR`: inputs của signer khác wire representation.
- `TIMESTAMP_OUT_OF_WINDOW` và `CLOCK_SKEW`.
- `REPLAY_DETECTED`.
- `SIGNATURE_INVALID`.
- `AUTHORIZATION_DENIED` sau khi signature hợp lệ.
- `UPSTREAM_HTTP_ERROR`, `TRANSPORT_ERROR`.
- `UNKNOWN_REMOTE_OUTCOME` sau POST timeout/cancel.

Một lỗi ký local trước khi gửi không có HTTP status thật. Không gán 500 giả và không retry tự động các lỗi cấu hình.

## 22. Kiểm thử từ primitive đến HTTP test server

| Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Primitive | RFC 4231 HMAC-SHA256 known-answer | Tag đúng |
| Canonical | Fixed clock/nonce/secret/body | Bytes và signature giống golden |
| Method | POST đổi PUT | Signature khác |
| Target | Đổi host/path/query | Signature khác |
| Encoding | `%2F` vs slash, `+` vs `%20` | Theo raw target contract |
| Query | Duplicate keys, đổi thứ tự params | Không bị chuẩn hóa ngoài ý muốn |
| Unicode | NFC/NFD và percent encoding | Có test xác định bytes |
| Body | JSON khác whitespace/key order | Digest khác khi bytes khác |
| Empty | Body rỗng vs JSON `null` | Digest khác |
| Header | Content-Type thêm charset | Verify theo protocol hoặc reject |
| Signature | Base64 sai, tag length sai | Reject sớm |
| Timestamp | Quá khứ/tương lai/overflow | Window check đúng |
| Nonce | Replay request nguyên xi | Reject |
| Race | Cùng nonce qua hai pods | Atomic reserve chỉ cho một |
| Rotation | Key ID mới/cũ trong overlap | Chọn secret đúng |
| Tamper | Đổi một byte body sau ký | Reject |
| Retry | 503 rồi retry | Nonce/timestamp/tag mới, idem cũ |
| Cancel | Hủy trong backoff | Không gửi attempt tiếp |
| Redirect | 302 sang origin ngoài | Không chuyển credential |
| Proxy | Rewrite target/coding | Verify đúng boundary |
| Transport | TLS/timeout/connection reuse | Không làm sai nội dung ký |
| Logs | Signature verification thất bại | Không lộ raw secret/body |

### 22.1. Golden fixture cho hợp đồng demo

~~~yaml
name: post-reserve-with-query
method: POST
requestTarget: /v1/payments?mode=reserve
authority: payments.partner.example
contentType: application/json
keyId: test-key-1
timestampSeconds: "1700000000"
nonce: 00000000-0000-4000-8000-000000000001
idempotencyKey: test-op-1
bodyUtf8: '{"orderId":"O-17","amount":125000}'
~~~

Để fixture trở thành golden vector, cần thêm expected body SHA-256 và HMAC tag được tính/đối chiếu độc lập với code đang test hoặc lấy từ provider. Không dùng signer production để tạo cả expected và actual, vì cùng một bug canonicalization có thể khiến test pass.

Inject `Clock.fixed` và nonce supplier cố định trong test. Production sử dụng clock thật và ngẫu nhiên đủ entropy.

### 22.2. Raw HTTP integration test

Với MockWebServer/WireMock hoặc server test tự dựng, capture:

1. HTTP method và raw target/path/query.
2. Authority/Host và signing headers đúng.
3. Raw request body **bytes**, không chỉ DTO deserialize.
4. Response status và error payload trong giới hạn.
5. Số network attempts, nonce mới sau retry, idempotency key giữ nguyên.

So raw body server nhận với `byte[]` đã hash phía client; test JSON object equality không chứng minh byte equality. Thêm test HTTP/2, TLS và reverse proxy rewrite khi production dùng những tầng đó.

## 23. Bài tập tổng hợp: ký request tạo payment

Payment Partner API giả định:

- `POST /v1/payments?mode=reserve` nhận JSON body và idempotency key.
- Signature HMAC-SHA256-V1 theo contract mục 3.
- Timestamp lệch tối đa ±5 phút, nonce không được dùng lại.
- Server trả 201/202, 429/503 hoặc mất response sau commit.

Bài tập:

1. Tạo key provider từ secret manager/injection, có key ID + secret cùng snapshot.
2. Serialize `PaymentCommand` thành UTF-8 bytes duy nhất cho một attempt.
3. Tạo raw target, authority, Content-Type, timestamp, nonce và body hash đúng thứ tự.
4. Ký với `Mac.getInstance("HmacSHA256")`; Base64 tag.
5. Gửi **đúng bytes đã ký** bằng JDK HttpClient hoặc WebClient.
6. Viết verifier độc lập và so bằng `MessageDigest.isEqual`.
7. Thêm timestamp window và replay cache atomic.
8. Test percent encoding, duplicate query, Unicode và JSON whitespace.
9. Test key rotation, revoked key và clock skew.
10. Test 503 retry có timestamp/nonce mới nhưng idem key cũ.
11. Test response bị mất sau server commit → reconciliation, không duplicate.
12. Test caller cancel trong backoff → không có HTTP request mới.
13. Test redirect/proxy/gzip và nguyên tắc không leak key.
14. Ghi operation/attempt telemetry không lộ secret hoặc body.

**Tiêu chí đạt:** verifier chỉ nhận nội dung được ký chính xác; replay không được chấp nhận; side effect không nhân đôi; timeout/retry và secret lifecycle có kiểm soát.

## 24. Checklist review trước production

1. Provider dùng custom HMAC hay RFC 9421? Có tài liệu và test vectors chính thức chưa?
2. HMAC algorithm, secret encoding, Base64/hex và version có thống nhất chưa?
3. Canonical fields, thứ tự, LF/CRLF và newline cuối đã rõ chưa?
4. Method, raw target, authority và business headers quan trọng có được bảo vệ không?
5. Duplicate headers, query order, percent encoding, Unicode và port có quy tắc chưa?
6. Body digest dùng bytes thực gửi, không phải DTO hoặc JSON được serialize lần khác chứ?
7. Có biến đổi gzip/redirect/proxy hoặc serializer sau ký không?
8. Timestamp đúng đơn vị UTC, clock được đồng bộ và freshness window có giới hạn không?
9. Nonce đủ entropy, mới mỗi attempt và được ký không?
10. Replay cache atomic, TTL đủ dài và phù hợp nhiều replicas không?
11. Secret được lưu an toàn, key ID và secret rotation atomically không?
12. HMAC tag được so constant-time, input malformed bị giới hạn trước decode không?
13. Authorization và idempotency vẫn được kiểm tra sau khi signature hợp lệ không?
14. Retry có ký mới và giữ idempotency key, không retry mù POST timeout không?
15. Body có thể replay; cancel không bị hiểu thành rollback server chứ?
16. HTTPS/TLS verification, origin allowlist và redirect policy đã đúng chưa?
17. Có primitive vector, golden canonical fixture và raw HTTP test không?
18. Logs/metrics/traces có redact key, signature, PII và raw query/body không?
19. Có runbook xử lý key leak, clock skew, mismatch và replay store outage không?

## 25. Tài liệu và tiêu chuẩn đối chiếu

- [RFC 2104 — HMAC](https://www.rfc-editor.org/rfc/rfc2104): HMAC primitive và key/message semantics.
- [RFC 4231 — HMAC test vectors](https://www.rfc-editor.org/rfc/rfc4231): test vectors cho HMAC-SHA256.
- [RFC 9421 — HTTP Message Signatures](https://www.rfc-editor.org/rfc/rfc9421): covered components, `Signature-Input` và `Signature`.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): `Content-Digest`, `Repr-Digest` và Structured Fields.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): method, headers, request target và redirects.
- [Java SE — Mac API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html): HMAC API.
- [Java SE — MessageDigest](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html): SHA-256 và `isEqual`.
- [JDK HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): request builders, redirects, body publishers.
- [Spring REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient và interceptors.
- [Spring WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive request/response, body encoding và cancellation.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): lưu, rotate và audit secrets.

**Cảnh báo tương thích:** header `X-Signature` và `X-Content-SHA256` của bài là protocol **tùy biến giả định**, không phải trường chuẩn RFC 9421/9530. Không chỉ đổi tên header thành `Signature-Input` hay `Content-Digest` rồi coi là triển khai RFC; phải thực hiện cú pháp và validation đầy đủ của chuẩn.

## 26. Ghi nhớ

1. **HMAC dùng shared secret để xác thực bytes của canonical message.** Nó không mã hóa dữ liệu, không tự chống replay và không thay thế authorization.
2. **Canonical request là hợp đồng byte-for-byte.** Không tùy tiện sort query, normalize Unicode hay thêm newline.
3. **Serialize body đúng một lần, ký chính xác bytes thực gửi.** JSON tương đương về dữ liệu có thể khác digest.
4. **Timestamp phải đúng đơn vị và freshness window**; nó không thay thế nonce.
5. **Nonce mới mỗi attempt và replay cache atomic** bảo vệ chống phát lại request; nonce khác idempotency key.
6. **Retry phải ký lại** timestamp/nonce/signature nhưng giữ idempotency key của cùng operation.
7. **Timeout/cancel không rollback server.** Không retry mù POST có side effect.
8. **Proxy, redirect, gzip và HTTP/2** có thể thay representation mà verifier nhìn thấy; phải chốt signing boundary.
9. **Dùng JCA HmacSHA256 và constant-time comparison**, không chia sẻ `Mac` mutable giữa threads.
10. **Kiểm thử primitive vectors, golden canonical data và raw HTTP bytes**, thêm replay, rotation, race và network failure.
11. **Ưu tiên chuẩn RFC 9421 khi phù hợp**, nhưng không nhầm một protocol HMAC custom với chuẩn HTTP Message Signatures.

Một HTTP client ký request đúng không chỉ tạo ra HMAC hợp lệ. Nó phải **ký chính xác những bytes mà verifier nhìn thấy**, kiểm soát timestamp/nonce, chống replay, giữ idempotency giữa retries và bảo vệ signing secret xuyên suốt vòng đời. Khi được kiểm thử và quan sát có giới hạn, chữ ký HMAC trở thành một phần của cơ chế tích hợp HTTP đáng tin cậy trong các tình huống mạng bất thường.



