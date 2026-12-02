# Request signing và chẩn đoán sai lệch thời gian trong Alibaba Cloud Java SDK/OpenAPI

## 1. Bối cảnh, phạm vi và kết quả học tập

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud: VPC, ECS, OSS, RDS/PolarDB, ACK, serverless, nhắn tin và các hệ thống quản trị. Một ứng dụng Java/Spring Boot có thể cần gọi **OpenAPI** để:
- Liệt kê tài nguyên ECS và các vùng đang hỗ trợ.
- Kiểm tra VPC, vSwitch và Security Group trong quá trình triển khai.
- Truy vấn trạng thái MSE, RDS, ApsaraMQ hoặc Function Compute qua SDK sản phẩm.
- Tự động hoá vận hành với quyền RAM role phù hợp.
- Truy cập OSS bằng **OSS SDK và cơ chế ký riêng**, không nhầm với OpenAPI V3.

Các API điều khiển tài nguyên yêu cầu xác thực. Với những API dùng Alibaba Cloud OpenAPI Signature V3, client tính **chữ ký mật mã** trên một biểu diễn chuẩn của HTTP request; gateway xác minh chữ ký và **thời điểm phát yêu cầu**. Một request có thể bị từ chối dù code Java đúng cú pháp nếu đồng hồ máy khách lệch, timestamp sai format, request bị chỉnh sửa sau khi ký, thiếu STS security token hoặc dùng sai AccessKey.

**Chủ đề trực tiếp:** **Request signing và chẩn đoán sai lệch thời gian**. Bài phân tích cơ chế, cách dùng Java SDK đúng và quy trình phân biệt clock skew với signature/auth/permission errors. Các mức chi phí, an ninh, giám sát và vận hành đều được đặt trong bối cảnh Alibaba Cloud.

### 1.1. Sau bài học, người học có thể

1. Giải thích **AccessKey ID, AccessKey Secret, STS SecurityToken**, signature, nonce, timestamp và replay protection.
2. Phân biệt **authentication**, **authorization/RAM permission** và **request validation**.
3. Nhận diện khác biệt **OpenAPI Signature V3 (ACS3-HMAC-SHA256)** với **RPC Signature V1 (HMAC-SHA1)**, **OSS signature** và một số service-specific API gateways.
4. Trình bày cấu trúc **CanonicalRequest, CanonicalQueryString, CanonicalHeaders, SignedHeaders, payload SHA-256 và Authorization**.
5. Hiểu vì sao **UTF-8, HTTP method, path, query, headers, body bytes, Content-Type** phải nhất quán giữa ký và gửi.
6. Sinh timestamp UTC đúng bằng **java.time.Instant/DateTimeFormatter**, không tự nối local giờ Việt Nam thành UTC.
7. Giải thích cửa sổ thời gian **15 phút** trong tài liệu OpenAPI V3 và lý do clock skew gây lỗi.
8. Dùng **Alibaba Cloud Java SDK V2 + Credentials provider** để SDK ký request, ưu tiên RAM role/OIDC/STS thay hard-code credentials.
9. Chẩn đoán lỗi **timestamp expired/invalid, nonce used, SignatureDoesNotMatch, InvalidAccessKeyId, InvalidSecurityToken, AccessDenied/RAM forbidden** theo service.
10. Kiểm tra nguồn thời gian trên **Linux ECS (chrony), Windows ECS (W32time), ACK/ECI containers và local dev**.
11. Viết test vector offline để so **canonicalization, SHA-256 và HMAC**, tránh gửi request thật chỉ để debug.
12. Thiết kế **NTP/clock offset metrics, logs an toàn, retry idempotent, SDK maintenance và incident runbook**.

**Giới hạn phiên bản:** Nội dung được đối chiếu theo tài liệu chính thức đến **29/11/2026**, gồm Alibaba Cloud SDK Java V2, OpenAPI Signature V3, ECS NTP và tài liệu OSS năm 2026. Không mặc định mọi Alibaba Cloud endpoint sử dụng cùng một chữ ký hoặc một bộ mã lỗi. Ví dụ có placeholder, không chứa credential thật; phần minh hoạ canonicalization không phải thư viện production thay thế SDK chính thức.

## 2. Vì sao API cần chữ ký thay vì chỉ có HTTPS?

**HTTPS/TLS** chủ yếu bảo vệ đường truyền client ↔ endpoint: encryption, endpoint identity và tính toàn vẹn trong connection. **Request signing** xác thực người gọi và gắn một request cụ thể với credential:
- **AccessKey ID:** cho server biết credential identity nào đang gọi.
- **AccessKey Secret:** khóa bí mật để tạo HMAC; **không gửi secret** trong request.
- **Signature:** HMAC được tính trên request đã canonicalize.
- **Timestamp:** đánh dấu request được tạo khi nào, giới hạn độ cũ.
- **Nonce:** giá trị duy nhất theo request, hỗ trợ phòng chống replay theo phạm vi dịch vụ.
- **SecurityToken (STS):** token đi kèm credential tạm thời, ràng buộc role/session và thời hạn.

Một attacker không có secret sẽ khó tạo chữ ký hợp lệ cho request có nội dung thay đổi. Tuy nhiên chữ ký **không tự quyết định người gọi có quyền tạo ECS/RDS hay không**: RAM policy/role vẫn phải được đánh giá ở bước authorization.

### 2.1. Quy trình yêu cầu có chữ ký

~~~mermaid
sequenceDiagram
    participant APP as Spring Boot / Java worker
    participant CRED as RAM Role / STS / Credentials Provider
    participant SIGN as OpenAPI SDK V2 signer
    participant GW as Alibaba Cloud OpenAPI Gateway
    participant RAM as AuthN / RAM AuthZ
    participant SVC as ECS / RDS / MSE control API
    APP->>CRED: Get valid AK pair + optional STS token
    CRED-->>APP: Temporary or scoped credentials
    APP->>SIGN: Method/path/query/body + fresh UTC time and nonce
    SIGN->>SIGN: CanonicalRequest -> Hash -> HMAC
    SIGN->>GW: HTTPS request + headers + Authorization
    GW->>RAM: Check time, signature, credential/token and permissions
    alt Valid and authorized
        GW->>SVC: Forward verified operation
        SVC-->>APP: Response + RequestId
    else Rejected
        GW-->>APP: Error code/message + RequestId if available
    end
~~~

Các bước thực tế có thể do service-specific gateway thực hiện theo trình tự hơi khác; biểu đồ thể hiện **ranh giới nguyên lý**, không phải log nội bộ của Alibaba Cloud.

### 2.2. Authentication khác authorization

| Câu hỏi | Cơ chế | Lỗi điển hình |
| --- | --- | --- |
| Ai ký request? | AccessKey ID / STS identity | AccessKey không tồn tại hoặc bị vô hiệu |
| Signature có đúng với request không? | HMAC trên canonical request | SignatureDoesNotMatch / InvalidSignature |
| Request được tạo lúc nào? | x-acs-date/Timestamp/Date | InvalidTimeStamp.Expired / RequestTimeTooSkewed |
| Request có bị gửi lại? | Nonce/request timestamp/replay controls | SignatureNonceUsed, khi service kiểm tra |
| Caller có quyền thao tác? | RAM permissions/resource policy | Forbidden.RAM/AccessDenied |
| Request có hợp lệ về API? | Action/version/parameters/endpoint | InvalidParameter, UnsupportedAPIVersion |
| Quota có đủ? | Product throttling/quota | Throttling, rate limit |

**Không sửa đồng hồ chỉ vì gặp HTTP 403**: cần đọc **error code**, vì cùng 403 có thể là permission, token, signature hoặc thời gian tùy product.

## 3. Bốn họ cơ chế ký cần phân biệt

| Phạm vi | Ký / timestamp | Đặc điểm | Cần dùng |
| --- | --- | --- | --- |
| **Alibaba Cloud OpenAPI Signature V3** | **ACS3-HMAC-SHA256**, **x-acs-date** (UTC ISO 8601) | Canonical HTTP request, SignedHeaders và payload hash | SDK V2 tương thích hoặc tài liệu V3 khi gọi native HTTP |
| **Legacy RPC Signature V1** | **HMAC-SHA1**, query **Timestamp**, SignatureNonce, SignatureVersion=1.0 | Percent-encode và sắp xếp query theo quy tắc RPC V1 | Chỉ với API legacy yêu cầu V1; không trộn với V3 |
| **OSS data-plane API** | **OSS V4** hoặc cơ chế OSS legacy riêng; **x-oss-date/Date**, presigned URLs | Canonical resource/headers, key derivation theo OSS | OSS SDK và tài liệu phiên bản ký của OSS |
| **Một số service-specific gateways** | Có thể có khác biệt ở auth/signature/Date | Ví dụ SLS ký request theo contract riêng | Docs chính thức của service/endpoint thực |

### 3.1. Đừng suy từ chữ “V2” sai ý nghĩa

Hai khái niệm độc lập:
- **Alibaba Cloud Java SDK V2.0**: thế hệ thư viện Java OpenAPI.
- **Signature V3**: phiên bản **giao thức ký HTTP**.

Không vì dùng “SDK V2” mà ký theo “Signature V2”; SDK mới có thể hỗ trợ/sign V3 theo product capabilities.

### 3.2. OpenAPI V3 không áp trực tiếp cho mọi OSS operation

OSS có **Signature V4 (OSS4-HMAC-SHA256)** cho data-plane theo tài liệu OSS và một số API có ngày/expiration/signature-in-URL riêng. Không dùng **x-acs-date, x-acs-action, ACS3-HMAC-SHA256** để tự ký GetObject/PutObject rồi kỳ vọng OSS chấp nhận. Với OSS, dùng **OSS SDK**, phương thức V4/presigned URL và đối chiếu tài liệu bucket/region.

### 3.3. Legacy RPC: vì sao vẫn cần biết?

Một số mã cũ hoặc tài liệu sản phẩm legacy:
- Đặt **AccessKeyId, Timestamp, SignatureNonce, SignatureMethod, SignatureVersion** trong query.
- Dùng **HMAC-SHA1** và RFC3986-style encoding.
- Timestamp format **yyyy-MM-ddTHH:mm:ssZ** theo UTC.
- Sắp xếp tham số trước khi ký.

Chuyển sang V3 phải thay **toàn bộ canonicalization/headers/signature protocol**, không chỉ đổi HMAC-SHA1 thành HMAC-SHA256.

## 4. Các trường bắt buộc của OpenAPI Signature V3

Theo tài liệu **Alibaba Cloud Request syntax and signature method V3**, common headers chủ yếu gồm:

| Header | Ý nghĩa | Ví dụ không chứa secret |
| --- | --- | --- |
| **host** | Endpoint đúng region/product | ecs.cn-shanghai.aliyuncs.com |
| **x-acs-action** | Tên OpenAPI operation | DescribeRegions |
| **x-acs-version** | API version sản phẩm | 2014-05-26 |
| **x-acs-date** | Thời điểm hiện tại UTC ISO 8601 | 2026-11-29T04:00:00Z (minh họa) |
| **x-acs-signature-nonce** | Nonce mới cho mỗi request | UUID/random |
| **x-acs-content-sha256** | Hex SHA-256 của body bytes | e3b0c4... cho body rỗng |
| **Authorization** | ACS3-HMAC-SHA256 Credential=...,SignedHeaders=...,Signature=... | Không log nguyên vẹn |
| **x-acs-security-token** | STS SecurityToken khi dùng temporary credentials | Không log token |
| **content-type** | Media type nếu body/form cần | application/json hoặc application/x-www-form-urlencoded |

**Thời điểm:** tài liệu V3 yêu cầu **x-acs-date** là thời gian trong khoảng **15 phút trước thời điểm gửi**. Timestamp format là **yyyy-MM-ddTHH:mm:ssZ**, ký tự **Z đại diện UTC**, không phải chữ cái trang trí phía sau giờ local.

**Nonce:** phải mới cho từng request. Theo tài liệu V3, cơ chế nonce chống replay được nhấn mạnh cho HTTP; với HTTPS vẫn dùng nonce mới vì protocol yêu cầu. Không kết luận rằng nonce là cơ chế idempotency nghiệp vụ.

### 4.1. Header Authorization có gì?

~~~text
Authorization: ACS3-HMAC-SHA256
  Credential=EXAMPLE_ACCESS_KEY_ID,
  SignedHeaders=host;x-acs-action;x-acs-content-sha256;x-acs-date;x-acs-signature-nonce;x-acs-version,
  Signature=EXAMPLE_LOWERCASE_HEX_SIGNATURE
~~~

Trong HTTP thật, **Authorization là một header trên một dòng**, xuống dòng trên chỉ để giải thích. Nếu dùng STS, **x-acs-security-token** cũng phải nằm trong request và được đưa vào tập header ký theo quy tắc V3.

### 4.2. Xác định endpoint/action/version trước khi ký

Phải đọc **API metadata của operation**:
- HTTP method GET/POST/PUT...?
- RPC-style hay ROA-style?
- Đường dẫn path là gì?
- Tham số đặt trong **query**, **formData** hay **body**?
- Content-Type cần là gì?
- Product endpoint thuộc region nào?
- API version nào được hỗ trợ?

Nếu một parameter phải ở body nhưng client đưa vào query, chữ ký có thể được tính đúng theo **request sai contract**, và gateway hoặc product vẫn từ chối.

## 5. Quy tắc tạo CanonicalRequest của V3

CanonicalRequest là biểu diễn nhất quán của HTTP request để hai phía tính cùng message digest.

~~~text
CanonicalRequest =
  UPPERCASE_HTTP_METHOD + "\n" +
  CanonicalURI + "\n" +
  CanonicalQueryString + "\n" +
  CanonicalHeaders + "\n" +
  SignedHeaders + "\n" +
  HashedRequestPayload
~~~

Các thành phần:
1. **HTTP method:** đúng với method thực gửi, viết hoa.
2. **CanonicalURI:** URL path encode theo RFC3986; RPC-style thường là **/**; ROA-style dùng path trong metadata.
3. **CanonicalQueryString:** query parameters encode tên/giá trị riêng, sắp xếp và nối bằng dấu **&**.
4. **CanonicalHeaders:** header names lowercase, sorted, trim values; mỗi entry có dấu **newline** cuối.
5. **SignedHeaders:** các tên đã ký, lowercase, ngăn bằng **;**.
6. **HashedRequestPayload:** SHA-256 trên **bytes body thật** rồi hex lowercase.

### 5.1. CanonicalQueryString

Theo tài liệu V3:
- Dùng UTF-8 và RFC3986 encoding.
- Sắp xếp theo **tên tham số** tăng dần.
- Nối encoded **name=value** bằng **&**.
- Nếu tham số không có value, dùng value rỗng.
- Với array/object, cần flatten theo metadata API.

Ví dụ:

~~~text
Query input: RegionId=cn-shanghai, PageNumber=1
CanonicalQueryString:
PageNumber=1&RegionId=cn-shanghai
~~~

**Không** dùng output tùy ý của HashMap iteration order để ký. Không double-encode phần trăm và không coi dấu cách **+** trong Java URLEncoder là tương đương **%20** của RFC3986.

### 5.2. CanonicalURI

- Với RPC-style OpenAPI V3, path canonical điển hình **/**.
- Với ROA-style, đường dẫn API như **/api/v1/clusters** theo metadata.
- Dấu **/** phân đoạn path khác ký tự **%2F** nằm trong dữ liệu.
- URI đã encode để ký phải **trùng bytes biểu diễn thực gửi**; proxy có thể thay đổi path/trailing slash/encoding.

### 5.3. CanonicalHeaders và SignedHeaders

Chọn những headers **host, content-type** (nếu có), và các header bắt đầu bằng **x-acs-**, ngoại trừ **Authorization**; đưa chúng về lowercase và sort.

~~~text
host:ecs.cn-shanghai.aliyuncs.com
x-acs-action:DescribeRegions
x-acs-content-sha256:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
x-acs-date:2026-11-29T04:00:00Z
x-acs-signature-nonce:EXAMPLE_NONCE
x-acs-version:2014-05-26
~~~

Mỗi dòng phải kết thúc bằng **LF**, và phần CanonicalHeaders kết thúc bằng LF trước khi nối SignedHeaders. Cần canonicalize header values như docs (trim khoảng trắng đầu/cuối); sai **một LF**, header order, dấu cách hoặc ký tự Unicode có thể khiến HMAC khác.

### 5.4. Body hash

Một body rỗng có SHA-256 hex:

~~~text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
~~~

Body là **{}** (hai bytes ký tự brace) thì SHA-256 hex là **44136fa355b3678a1146ad16f7e8649e94fb4fc21fe77e8310c060f61caaff8a**. Hai trường hợp không giống nhau. Nếu tính SHA trên bytes JSON đã serialize với spaces/key order khác rồi HTTP client serialize lại, signature mismatch.

### 5.5. Content-Type cũng thuộc signature

Nếu ký **content-type:application/json** mà HTTP transport cuối cùng gửi **application/json; charset=utf-8**, canonical headers khác. Phải biết HTTP client có tự chèn/sửa Content-Type hay không, và tính chữ ký **sau khi xác định headers cuối**.

## 6. Từ CanonicalRequest tới chữ ký HMAC V3

Gọi **C** là chuỗi CanonicalRequest, **K** là AccessKey Secret.

\[
H = \operatorname{SHA256}(C_{\mathrm{UTF8}})
\]

\[
\mathrm{StringToSign}=\text{ACS3-HMAC-SHA256}\,\Vert\,\text{LF}\,\Vert\,\operatorname{hexLower}(H)
\]

\[
\mathrm{Signature}=\operatorname{hexLower}\!\left(
\operatorname{HMAC\!-\!SHA256}(K,\mathrm{StringToSign}_{\mathrm{UTF8}})
\right)
\]

Không tạo HMAC của request body trực tiếp; HMAC dùng **StringToSign**, mà StringToSign chứa hash của **toàn CanonicalRequest**. Không hash trước AccessKey Secret bằng thuật toán khác theo thói quen của AWS SigV4: **ACS3 V3 sử dụng raw AccessKey Secret làm key HMAC-SHA256** theo tài liệu.

### 6.1. Nguyên tắc bất biến

Cùng canonical bytes + cùng key → cùng signature. Nhưng **mỗi HTTP request mới phải có timestamp/nonce mới**, nên CanonicalRequest và signature thay đổi ngay cả khi business parameters không thay đổi.

### 6.2. Không nhầm HMAC với mã hóa payload

SHA-256/HMAC đảm bảo integrity/authenticity theo mô hình chữ ký, **không che nội dung query/body**. Vì vậy:
- Dùng **HTTPS**.
- Không đưa secret vào query parameters.
- Không log full payload/tokens.
- Không coi SignedHeaders là encryption.

## 7. UTC timestamp và sai lệch đồng hồ là gì?

**Clock skew** là hiệu giữa thời gian thực tại nơi client tạo timestamp và thời gian mà phía server dùng để kiểm tra.

\[
\Delta t = t_{\mathrm{client}} - t_{\mathrm{server}}
\]

Ví dụ minh họa tại một thời điểm:
- Server UTC: **2026-11-29T04:00:00Z**.
- Client UTC: **2026-11-29T04:17:00Z**.
- Client **nhanh 17 phút**.

\[
\Delta t=17\times60=1020\ \text{giây}
\]

Theo giới hạn V3 được nêu trong tài liệu, timestamp ngoài cửa sổ **15 phút** là không hợp lệ. Cần phân biệt request **quá cũ** và request được ghi thời gian **tương lai**: behavior/messages chính xác phụ thuộc product/gateway; không giả định tất cả cùng một mã lỗi.

### 7.1. Time zone và clock skew khác nhau

Một máy ở Việt Nam có timezone **Asia/Ho_Chi_Minh (UTC+07:00)** có thể hiển thị:
- Local: **11:00 +07:00**.
- UTC: **04:00 Z**.

Đây là **cùng một instant**, không có skew. Timezone hiển thị khác UTC **không phải lỗi**. Lỗi xảy ra khi application gắn **Z** vào local 11:00 mà không đổi múi giờ, biến 11:00+07 thành 11:00Z — sai 7 giờ.

### 7.2. Thế nào là thời gian UTC đúng trong Java?

Dùng **Instant.now()** hoặc OffsetDateTime.now(ZoneOffset.UTC), format theo chuẩn API, không tự cộng/trừ 7 giờ.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class UtcTimestampDemo {
    public static void main(String[] args) {
        Clock utcClock = Clock.systemUTC();
        Instant instant = utcClock.instant();

        String acsDate = DateTimeFormatter
            .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
            .withZone(ZoneOffset.UTC)
            .format(instant);

        System.out.println("UTC instant: " + instant);
        System.out.println("x-acs-date candidate: " + acsDate);
    }
}
~~~

**Điểm quan trọng:** **Instant.now() lấy thời gian từ OS clock**. Nó tránh lỗi timezone, **không tự khắc phục đồng hồ OS nhanh/chậm 17 phút**. Dùng NTP/chrony/W32time để đồng bộ thời gian thực; không hard-code giờ cho production.

## 8. Cửa sổ 15 phút và replay protection

OpenAPI Signature V3 yêu cầu **x-acs-date** trong cửa sổ 15 phút trước khi gửi request. OSS data plane cũng mô tả các lỗi clock-skew **RequestTimeTooSkewed** khi khoảng lệch request/server vượt 15 phút, nhưng dùng **cơ chế ký/time headers OSS riêng**.

### 8.1. Cửa sổ thời gian không phải expiry của mọi token

Ba thứ khác nhau:

| Thời hạn | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Request timestamp validity** | x-acs-date trong giới hạn V3 | Request đủ mới để verify |
| **STS token expiration** | Token có Expiration từ STS | Temporary identity còn hiệu lực |
| **Business request deadline** | Checkout API timeout 2s | Người dùng chờ được bao lâu |

Một request có timestamp mới **vẫn fail** nếu STS token đã hết hạn. Một token hợp lệ **vẫn fail** nếu x-acs-date cũ hơn giới hạn. Timeout HTTP không tự gia hạn token.

### 8.2. Timestamp không thay nonce

Một request ký lúc 04:00 có thể bị kẻ khác replay **trong thời gian timestamp còn hợp lệ** nếu transport/protection không ngăn. **Nonce mới cho từng request** giúp cơ chế chống replay khi service hỗ trợ kiểm tra. Hãy dùng UUID/secure random; **không** dùng thời điểm làm nonce duy nhất khi nhiều threads/Pods có thể đồng thời tạo request.

### 8.3. Nonce không thay idempotency key

Cần phân biệt:
- **SignatureNonce:** ngăn replay ở lớp auth/protocol; **mới mỗi HTTP attempt**.
- **ClientToken / IdempotencyToken** (khi API hỗ trợ): giữ **cố định cho cùng logical operation** khi retry để tránh tạo tài nguyên hai lần.
- **RequestId:** do server trả để truy vết một API request; có thể khác mỗi retry.

**Không dùng nonce làm ClientToken**, và không tái sử dụng signature cũ khi retry tạo mới HTTP request.

## 9. Những cách khiến timestamp sai trong thực tế

1. **OS clock lệch:** NTP/chrony/W32time không chạy; instance suspend/migrate/resume.
2. **Timezone conversion sai:** local timezone được gắn hậu tố Z.
3. **Dùng LocalDateTime.now() với ký tự Z** thay vì Instant/UTC.
4. **Thời gian dùng cho signature cũ:** request được ký xong rồi nằm trong queue hoặc retry sau >15 phút.
5. **Serialize request và cache cả Authorization header:** sau retry vẫn gửi ngày/nonce/signature cũ.
6. **Clock giả trong test rò vào production:** Clock.fixed hoặc mock time không được loại bỏ.
7. **NTP bị block:** UDP/123 tới NTP servers bị firewall chặn.
8. **Host/container time drift:** container/ECI chạy trên node có clock không được đồng bộ.
9. **NTP step trong khi app chạy:** thời gian hệ thống thay đổi mạnh, gây bất thường ở signing/session/metrics.
10. **Đồng hồ laptop chạy sai sau ngủ lâu:** offline/hibernation/VM snapshot.
11. **Chênh lệch giây do queueing/network:** pre-sign request quá sớm rồi gửi chậm, đặc biệt batch jobs.
12. **Sai trường Date theo API khác:** RFC822/GMT của OSS/SLS bị nhầm với ISO8601 x-acs-date V3.

### 9.1. Không cố “chữa” bằng cách trừ cố định vài phút

Một workaround tự dùng **Instant.now().minusSeconds(600)** để tránh “future timestamp” có thể khiến request:
- Bị từ chối khi network chậm.
- Mất 10 phút cửa sổ hợp lệ.
- Che tình trạng NTP lỗi.
- Tạo rủi ro replay/đo thời gian sai.

**Sửa đồng hồ hệ điều hành** và thời điểm tạo signature, không sửa timestamp tùy tiện.

### 9.2. Kiểm tra thời điểm đóng dấu vs thời điểm gửi

Một SDK wrapper có thể tạo signed request sớm, rồi đặt vào queue:
- 04:00 create header.
- 04:18 worker mới gửi HTTP.
- x-acs-date đã cũ 18 phút.

Giải pháp: **ký tại thời điểm gửi**; khi retry cần để **SDK tự tái ký request mới** (timestamp/nonce mới), không dùng lại raw Authorization.

## 10. Chẩn đoán lỗi thời gian khác lỗi chữ ký

| Dấu hiệu | Khả năng | Hành động đầu tiên |
| --- | --- | --- |
| **InvalidTimeStamp.Expired / InvalidTimeStampExpired** | Timestamp quá xa server time (mã tùy API) | Kiểm OS UTC/NTP, x-acs-date hoặc Timestamp |
| **InvalidTimeStamp.Format / InvalidTimeStampFormat** | Sai ISO8601 hoặc trường thời gian | Kiểm định format/UTC, không nối Z bừa |
| **RequestTimeTooSkewed** | Đặc biệt OSS: lệch vượt 15 phút | Kiểm thời gian client & time header OSS |
| **RequestTimeExpired** | Ví dụ SLS timestamp hết hiệu lực | Kiểm Date header và hệ thống thời gian |
| **SignatureDoesNotMatch / SignatureNotMatch** | HMAC/canonicalization hoặc AK secret | So CanonicalRequest/headers/body với server |
| **SignatureNonceUsed** | Nonce đã sử dụng theo API | Sinh nonce mới từng attempt |
| **InvalidAccessKeyId / DisabledAccessKey** | Key sai/đã xóa/tắt | Kiểm credential source, rotation |
| **InvalidSecurityToken / ExpiredToken** | STS token sai/hết hạn/không match AK | Refresh role credentials, token header |
| **Forbidden.RAM / AccessDenied** | Chữ ký có thể đúng nhưng thiếu quyền | Kiểm RAM policy, action/resource/condition |
| **UnsupportedAPIVersion / InvalidAction** | Version/action/endpoint sai | Đọc OpenAPI metadata |
| **Throttling** | Vượt QPS/quota | Backoff/rate limit, không đổi AK/ngày |

**Không có một bộ HTTP status cố định cho tất cả dịch vụ.** Cùng mã 400/403 có thể chứa lỗi khác nhau. Đọc **Code, Message, RequestId, response Date** và docs của product thật.

### 10.1. Một ví dụ lỗi OSS

~~~xml
<!-- Định dạng minh họa, KHÔNG phải response thực đã nhận. -->
<Error>
  <Code>RequestTimeTooSkewed</Code>
  <Message>The difference between the request time and the current time is too large.</Message>
  <RequestId>EXAMPLE_REQUEST_ID</RequestId>
</Error>
~~~

Không nhầm lỗi này với OpenAPI V3 header **x-acs-date**. OSS yêu cầu giải quyết đồng hồ nhưng **signature algorithm/header** khác.

### 10.2. Lỗi signature không phải bằng chứng đồng hồ lệch

Với V3, x-acs-date nằm trong CanonicalHeaders; nếu sửa header sau ký, signature mismatch dù timestamp còn mới. Ví dụ:
- Client ký x-acs-date 04:00:00Z.
- Proxy đổi Date thành 04:00:05Z nhưng không tạo HMAC mới.
- Server tính chữ ký trên header hiện có → khác với signature client.

Kiểm tra hệ thống **cả timestamp lẫn canonicalization** trước khi kết luận.

## 11. Quy trình xử lý sự cố theo thứ tự an toàn

~~~mermaid
flowchart TD
    ERR["OpenAPI trả 400/403"] --> META["Thu Code, Message, RequestId, local UTC, endpoint"]
    META --> CL{"Code báo time expired/format/skew?"}
    CL -->|Có| CLOCK["Kiểm UTC Instant, host NTP/chrony/W32time"]
    CLOCK --> FMT["Kiểm x-acs-date/Date/Timestamp format"]
    FMT --> REGEN["Đồng bộ clock, tạo fresh request và ký lại"]
    CL -->|Không| SIG{"Signature mismatch?"}
    SIG -->|Có| CANON["So method/path/query/header/body hash; AK/token"]
    SIG -->|Không| AUTH{"Invalid credential/token/RAM?"}
    AUTH -->|Có| ROLE["Kiểm credential chain, STS expiry, IAM policy"]
    AUTH -->|Không| API["Kiểm API version, endpoint, parameters, throttling"]
    CANON --> FIX["Sửa signer/proxy/transport, test offline vector"]
    ROLE --> FIX2["Refresh creds/cấp quyền đúng, không hard-code"]
    REGEN --> VERIFY["Thử lại có giới hạn và idempotency"]
    FIX --> VERIFY
    FIX2 --> VERIFY
    API --> VERIFY
    VERIFY --> AUDIT["Quan sát kết quả, ghi incident metadata và phòng ngừa"]
~~~

### 11.1. Mười phút đầu

1. Lưu **HTTP status, Code, Message và RequestId** nếu có.
2. Ghi **UTC time của host gửi request**, không chỉ timezone display.
3. Xác định **SDK/version, service endpoint/region, action/API version**.
4. Kiểm xem sự cố ảnh hưởng **mọi calls hay một host/Pod**.
5. Đọc **x-acs-date/Timestamp** hoặc Date header (đã redacted) từ request có vấn đề.
6. So **offset clock** với một nguồn thời gian đáng tin (NTP status).
7. Phân loại **signature, expired time, invalid credential, RAM, quota**.
8. Không bật full debug có lộ AK/SecurityToken/body trên production.
9. Nếu cần sửa NTP system-wide, đi qua runbook/owner, không thao tác timestamp ngầm.
10. Retest **request ít tác động** (read/list) bằng SDK với identity được cấp quyền, theo dõi RequestId và SLO.

### 11.2. Một request thành công không kết luận NTP toàn cluster khỏe

Nếu 1/30 ACK Pods lệch 20 phút:
- Requests vào 29 Pods vẫn thành công.
- Chỉ một Pod intermittent fail.
- Khi reschedule, node lỗi có thể làm Pods khác tiếp tục gặp sự cố.

Cần kiểm tra **theo ECS node/ACK worker/ECI instance**, không chỉ theo service name.

## 12. Alibaba Cloud Java SDK V2: để SDK ký request

Tài liệu **Alibaba Cloud SDK Java V2** cung cấp SDK sản phẩm do OpenAPI Explorer/SDK Center sinh ra. Thay vì xây signer thủ công trong production, quy trình an toàn là:
1. Chọn product/operation và API version đúng.
2. Thêm Maven artifact theo SDK Center.
3. Khởi tạo **Credentials provider** một lần và dùng lại.
4. Truyền provider vào **Tea OpenAPI Config** cùng endpoint được xác minh.
5. Tạo request model theo API metadata và gọi client method.
6. Để SDK xử lý serialization, signing, STS token, HTTP client và error mapping.
7. Ứng dụng vẫn quản lý **RAM authorization, idempotency, retry budget và audit**.

### 12.1. Các lớp Java khác nhau

| Thành phần | Nhiệm vụ | Không được |
| --- | --- | --- |
| **com.aliyun.credentials.Client** | Lấy/cache/refresh credentials | In AccessKey Secret hoặc Token |
| **com.aliyun.teaopenapi.models.Config** | Endpoint, credential, proxy, timeout | Đưa secret vào URL |
| **Product SDK client** | Typed API operations và models | Tự suy action/version |
| **Signing logic nội bộ** | Canonicalization và HMAC phù hợp | Thay header sau ký |
| **Application service** | Business logic, exceptions, idempotency | Auto retry mutation vô hạn |

### 12.2. Maven dependencies: chọn phiên bản đã thử

~~~xml
<!-- POM minh họa; thay PIN_* bằng version từ SDK Center
     và pin dependency trong BOM có kiểm thử. -->
<dependencies>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>credentials-java</artifactId>
        <version>PIN_TESTED_VERSION</version>
    </dependency>
    <dependency>
        <groupId>com.aliyun</groupId>
        <artifactId>ecs20140526</artifactId>
        <version>PIN_ECS_SDK_VERSION</version>
    </dependency>
</dependencies>
~~~

Đây **không phải POM đầy đủ có thể build nguyên xi**. Java SDK sản phẩm có thể yêu cầu artifact/dependencies khác; dùng đúng mã sinh từ OpenAPI Explorer. Không fix version một thư viện mã hóa từ tutorial cũ mà không kiểm compatibility.

### 12.3. Java V2 client sử dụng default credential chain

~~~java
import com.aliyun.credentials.Client;
import com.aliyun.teaopenapi.models.Config;
import com.aliyun.ecs20140526.models.DescribeRegionsRequest;
import com.aliyun.ecs20140526.models.DescribeRegionsResponse;

public class EcsReadOnlyDemo {
    public static void main(String[] args) throws Exception {
        // Provider lấy credentials từ runtime; KHÔNG hard-code AK.
        Client credentialProvider = new Client();
        Config config = new Config()
            .setCredential(credentialProvider)
            .setEndpoint("ecs.cn-shanghai.aliyuncs.com");

        com.aliyun.ecs20140526.Client ecs =
            new com.aliyun.ecs20140526.Client(config);

        DescribeRegionsRequest request = new DescribeRegionsRequest();
        DescribeRegionsResponse response = ecs.describeRegions(request);
        System.out.println("DescribeRegions call completed");
    }
}
~~~

Đoạn Java là **mẫu cấu trúc API** theo SDK V2. Để chạy thật phải pin đúng SDK version, có RAM read permission và network được phép. Bài **không gọi API thật**, không cần AccessKey của người học.

### 12.4. Default credential chain có thể chọn nhầm identity

Theo **Manage Credentials, 06/2026**, chain có thể tìm:
- Java system properties.
- Environment variables **ALIBABA_CLOUD_ACCESS_KEY_ID / ALIBABA_CLOUD_ACCESS_KEY_SECRET**.
- **ALIBABA_CLOUD_SECURITY_TOKEN** khi dùng STS.
- OIDC RAM role provider.
- CLI/config profiles theo package.
- ECS instance RAM role qua metadata.
- Credentials URI và các providers được version hỗ trợ.

Thứ tự exact của chain **phải tra theo credentials-java version**. Một system property của test có thể được ưu tiên hơn env production, khiến app ký bằng **AK không mong muốn** và nhận AccessDenied. **Không log secret** để xác minh; dùng metadata provider/principal được cho phép và mask AccessKey ID.

### 12.5. Credentials Client nên được dùng lại

Mỗi request tạo mới Credentials Client có thể:
- Gây thừa requests tới STS/metadata.
- Làm hết quotas/throttling.
- Tạo race khi refresh temporary tokens.
- Tăng latency và connection overhead.

Theo docs 2026, ưu tiên **singleton/reuse client** để cache/refresh credentials; nếu provider không hỗ trợ self-refresh, phải quản lý expiration và reload theo SDK contract.

## 13. Credential strategy theo môi trường Alibaba Cloud

| Môi trường | Khi có hỗ trợ | Tránh |
| --- | --- | --- |
| **ECS** | RAM role của ECS, IMDSv2, Credentials provider | Root AK trong JAR |
| **ACK Pod** | OIDC/Workload Identity hoặc RAM role integration được hỗ trợ | Shared AK trong image/ConfigMap |
| **ECI/SAE/FC** | Identity/temporary credential mechanism theo product | Suy rằng có ECS IMDS trên mọi runtime |
| **Local developer** | RAM least-privilege hoặc CLI profile/STS | Dùng prod AK lưu trong Git |
| **CI/CD** | Workload federation/AssumeRole, scoped credentials | In AccessKey/STS trong logs |
| **Third-party service** | STS AssumeRole và ExternalId nếu phù hợp | Trao long-lived root credentials |

### 13.1. STS token khác request timestamp

Một temporary credential gồm:
- AccessKey ID tạm.
- AccessKey Secret tạm.
- **SecurityToken**.
- Expiration và scope role policy.

**SecurityToken phải thuộc cùng session với cặp AK đang ký.** Request có x-acs-date mới vẫn fail nếu token đã hết hạn; token còn hạn vẫn fail nếu request timestamp quá cũ.

### 13.2. Refresh không nên gây nhân đôi side effects

Nếu token hết hạn khi đang gửi request:
- Provider có thể refresh và tạo request mới.
- **Timestamp/nonce/signature phải được sinh lại**.
- Với API mutation, kết quả request cũ có thể UNKNOWN; dùng **ClientToken/idempotency parameter** theo operation hỗ trợ.
- Không retry mù quáng một Create/Modify/Delete chỉ vì network timeout.

### 13.3. RAM authorization là lớp độc lập

HMAC đúng chứng minh credential/signature hợp lệ, **không** cấp quyền mặc định. Ví dụ DescribeRegions cần quyền tương ứng; lỗi **Forbidden.RAM** cần xem:
- Action.
- Resource ARN.
- Policy conditions.
- Region/account context.
- Session policy của STS role.

Không sửa timestamp để chữa thiếu RAM permission.

## 14. Offline test vector Signature V3, không gọi mạng

Tài liệu OpenAPI V3 cung cấp test vector **cố định để kiểm toán thuật toán**:
- Method POST, path **/**.
- Host **ecs.cn-shanghai.aliyuncs.com**.
- Action **RunInstances**, API Version **2014-05-26**.
- x-acs-date **2023-10-26T10:22:32Z**.
- Nonce **3156853299f313e23d1673dc12e1703d**.
- Query ImageId/RegionId, **body rỗng**.
- **YourAccessKeyId/YourAccessKeySecret** là placeholders từ tài liệu, không phải secret thực.

**Tuyệt đối không gửi HTTP RunInstances với test vector:** đây là API có side effects và chi phí. Chỉ tạo chuỗi/hàm hash trong JVM offline.

### 14.1. Test JDK 17 cho canonical SHA-256 và HMAC

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public class V3OfflineVector {
    static String sha256(String s) throws Exception {
        byte[] h = MessageDigest.getInstance("SHA-256")
            .digest(s.getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(h);
    }

    static String hmac(String secret, String text) throws Exception {
        Mac m = Mac.getInstance("HmacSHA256");
        m.init(new SecretKeySpec(
            secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        return HexFormat.of().formatHex(
            m.doFinal(text.getBytes(StandardCharsets.UTF_8)));
    }

    public static void main(String[] args) throws Exception {
        String payloadHash = sha256(""); // Body bytes rỗng.
        String query =
            "ImageId=win2019_1809_x64_dtc_zh-cn_40G_alibase_20230811.vhd"
            + "&RegionId=cn-shanghai";

        // Headers lowercase/sorted, block kết thúc bằng LF.
        String headers = String.join("\n",
            "host:ecs.cn-shanghai.aliyuncs.com",
            "x-acs-action:RunInstances",
            "x-acs-content-sha256:" + payloadHash,
            "x-acs-date:2023-10-26T10:22:32Z",
            "x-acs-signature-nonce:3156853299f313e23d1673dc12e1703d",
            "x-acs-version:2014-05-26") + "\n";
        String signedHeaders =
            "host;x-acs-action;x-acs-content-sha256;"
            + "x-acs-date;x-acs-signature-nonce;x-acs-version";

        String canonical = String.join("\n", "POST", "/", query,
            headers, signedHeaders, payloadHash);
        String stringToSign = "ACS3-HMAC-SHA256\n" + sha256(canonical);
        String signature = hmac("YourAccessKeySecret", stringToSign);

        System.out.println("Body hash: " + payloadHash);
        System.out.println("Canonical hash: " + sha256(canonical));
        System.out.println("Test-only signature: " + signature);

        // Chính thức: so với digest công bố trên trang V3.
        String expectedCanonicalHash =
            "7ea06492da5221eba5297e897ce16e55f964061054b7695beedaac1145b1e259";
        if (!sha256(canonical).equals(expectedCanonicalHash)) {
            throw new AssertionError("Canonical mismatch");
        }
    }
}
~~~

Test chỉ dùng literal example keys trong tài liệu và **không gọi network**. Nếu SHA không khớp, cần kiểm newline, query order, headers, URI và body bytes. Nếu canonical hash đúng nhưng HMAC sai, kiểm raw secret/algorithm/UTF-8/lowercase hex.

### 14.2. Tại sao không lấy signer mẫu làm thư viện production?

Ví dụ trên:
- Không percent-encode arbitrary query/URI.
- Không flatten nested arrays/objects.
- Không xử lý STS token.
- Không bảo đảm final headers/body của HTTP client.
- Không có retry, timeout, credential refresh, security hardening.

**Dùng SDK chính thức cho production.** Offline vector chỉ giúp hiểu lỗi chữ ký và kiểm chứng implementation có sẵn.

## 15. Chẩn đoán SignatureDoesNotMatch theo ba tầng

Khi service trả error có **server CanonicalRequest/StringToSign** (nếu product hỗ trợ), so cẩn thận với dữ liệu client tạo trong **debug sandbox**.

### 15.1. Nếu CanonicalRequest khác

Kiểm:
- **HTTP method:** GET vs POST.
- **CanonicalURI:** / vs resource path, slash encoding.
- **CanonicalQueryString:** sorting, RFC3986 percent encoding, array flatten.
- **CanonicalHeaders:** lowercase, header order, LF, trim values.
- **SignedHeaders:** có đúng toàn bộ required header names không?
- **Payload bytes:** empty body vs {}, JSON whitespace, charset.
- **Content-Type:** HTTP library có chèn charset không?
- **STS SecurityToken:** có tồn tại, đúng session, có ký không?

### 15.2. Nếu CanonicalRequest giống nhưng StringToSign khác

- SHA-256 tính từ UTF-8 bytes của canonical string.
- Hex phải là lowercase.
- StringToSign phải bắt đầu bằng **ACS3-HMAC-SHA256**, LF, rồi canonical SHA.
- Không thêm newline cuối hoặc carriage return ngoài contract.

### 15.3. Nếu StringToSign giống nhưng signature khác

- AccessKey Secret sai/đã rotate.
- Trộn AK ID từ account này và Secret từ account khác.
- STS temporary pair/token không cùng session.
- HMAC key bị hash/transform sai.
- Dùng thuật toán từ signature V1/OSS thay cho V3.
- SDK/transport version mismatch.

### 15.4. Proxy có thể làm hỏng chữ ký đúng

Nếu proxy/load balancer hoặc HTTP client **thay host, Content-Type, path, query hoặc x-acs-date sau signing**, gateway tính HMAC trên bản received khác. Không chỉ nhìn log “request trước khi gửi”; cần so on-wire representation theo phương thức an toàn, **redact Authorization/token/body**.

## 16. Endpoint, action và API metadata cần đúng

| Yếu tố | Ví dụ | Nơi kiểm chứng |
| --- | --- | --- |
| Product | ECS | SDK Center |
| Endpoint/region | ecs.cn-shanghai.aliyuncs.com | Official endpoints |
| Action | DescribeRegions | OpenAPI operation metadata |
| API version | 2014-05-26 | API reference |
| HTTP method | GET/POST theo operation | API metadata |
| Parameter placement | query/formData/body | Metadata field in |
| Signature type | ACS3 V3 hoặc khác | Product authentication docs |
| RAM identity | ECS read-only role | RAM policy/STS |
| Time header | x-acs-date / khác | Protocol docs |

Khi troubleshooting, nên thử **operation read-only với RAM permission tối thiểu** trên sandbox, thay vì gọi RunInstances/CreateInstance/DeleteResource làm phát sinh chi phí.

## 17. ECS Linux: kiểm tra đồng hồ và NTP

Tài liệu **Alibaba Cloud ECS Synchronize clocks with NTP servers** cập nhật **15/05/2026** cho biết nhiều ECS public images đã có **chrony** mặc định; một số image cũ dùng ntpd. Chrony/NTP là cơ chế chính để giảm lệch đồng hồ.

### 17.1. Chạy các lệnh chỉ đọc

~~~bash
# Kiểm tra giờ UTC và timezone hiển thị.
date -u
date -R
timedatectl status

# Nếu hệ thống dùng chrony:
chronyc tracking
chronyc sources -v

# Tên service thay đổi theo distribution:
systemctl status chronyd
# hoặc
systemctl status chrony
~~~

Cần đọc:
- **date -u:** giờ UTC mà OS tin là đúng, không chứng minh chính xác.
- **date -R:** giờ local và timezone offset.
- **timedatectl:** NTP service, system clock synchronized nếu distro hỗ trợ.
- **chronyc tracking:** last offset, RMS offset, frequency, reference, leap status.
- **chronyc sources -v:** nguồn NTP được chọn, trạng thái reachable.
- **systemctl:** daemon hoạt động hay không.

### 17.2. NTP servers Alibaba Cloud

Theo tài liệu ECS 2026:
- **VPC/internal:** **ntp.cloud.aliyuncs.com**, **ntp7.cloud.aliyuncs.com**, **ntp8.cloud.aliyuncs.com**, v.v. theo danh sách hỗ trợ.
- **Internet/public:** **ntp.aliyun.com**, **ntp1.aliyun.com**, **ntp2.aliyun.com**, v.v.

Dùng nguồn **phù hợp mạng và chính sách tổ chức**, xác minh UDP/123, VPC route, security group/NACL, DNS. Tài liệu ECS mô tả NTP service Alibaba Cloud **miễn phí**, nhưng không mặc định mọi mạng bên ngoài có thể truy cập endpoint nội mạng.

### 17.3. Khi offset lớn

Không sửa giờ bằng cách đổi timezone. Một runbook:
1. Xác định host chính xác bị lỗi.
2. Ghi NTP source, offset, log và lần sync cuối.
3. Kiểm DNS/UDP 123 và daemon config.
4. Kiểm tra host image/customized network.
5. Có owner/approval trước khi thay đổi clock hệ thống.
6. Sửa nguồn NTP/daemon theo distro và lịch bảo trì.
7. Cho chrony điều chỉnh (slew/step) theo chính sách.
8. Xác minh offset nhỏ lại, request SDK mới đã hợp lệ.
9. Kiểm event timestamps, scheduled jobs, STS expiry, DB và metrics.
10. Thực hiện post-incident review.

**Không mặc định chạy date -s, timedatectl set-time hay chronyc makestep trên production.** Step clock có thể tác động cả host và workloads đang chạy.

## 18. ECS Windows: W32time chẩn đoán đúng

Theo ECS NTP docs, Windows dùng **Windows Time Service (W32time)**.

### 18.1. Các lệnh chỉ đọc

~~~powershell
w32tm /query /status
w32tm /query /configuration
w32tm /query /peers

Get-Date
(Get-Date).ToUniversalTime()
Get-TimeZone
~~~

Các thông tin nên xem:
- **Source:** NTP source đang dùng; nếu **Local CMOS Clock**, cần điều tra.
- **Last Successful Sync Time:** lần đồng bộ gần nhất.
- **Leap Indicator, Stratum, Root Delay, Root Dispersion:** tín hiệu chất lượng, không phải lúc nào cũng là số offset đo trực tiếp.
- **Get-Date/ToUniversalTime:** local và UTC theo OS, chưa tự chứng minh độ chính xác.
- **Get-TimeZone:** cách hiển thị giờ.

### 18.2. Thao tác sửa cần phê duyệt

Tài liệu ECS có lệnh **w32tm /config /manualpeerlist**, restart W32time và **w32tm /resync**, nhưng đó là **lệnh thay đổi hệ thống**. Với Windows domain join, Group Policy/time hierarchy có thể override các nguồn NTP; không áp thủ công trên production mà chưa kiểm governance.

### 18.3. Laptop Windows local

Sau sleep/hibernate, đồng hồ đôi khi không sync; kiểm W32time và automatic time settings. Nếu laptop hiển thị 11:00 giờ Việt Nam thì việc UTC là 04:00 là bình thường. **Không đặt timezone thành UTC** chỉ để “fix timestamp”, nếu thời gian thực vẫn sai.

## 19. ACK, ECI và container time

Linux containers trong ACK thường dùng **kernel clock của host node**, có thể đặt timezone hiển thị riêng. Một Pod dùng **TZ=UTC** vẫn có thể lệch 20 phút nếu node clock lệch 20 phút.

### 19.1. Quy trình kiểm tra ACK

1. Xem Pod/service nào bị API signature errors.
2. Lấy nodeName của từng Pod lỗi.
3. Trong container có công cụ, chạy **date -u**.
4. Trên node, SRE kiểm **chronyc tracking/sources**.
5. So lỗi trên các Pods của cùng node với nodes khác.
6. Kiểm node autoscaling/replacement, custom images và NTP network.
7. Nếu lỗi một node, cô lập hoặc thay node theo runbook, không tự kill toàn cluster.
8. Sau khi sửa clock, phát **request mới có signature mới**.
9. Bật monitoring offset theo **node** và credential refresh.
10. Ghi nguyên nhân: NTP daemon, DNS, UDP 123, IAM, proxy hay app cache.

### 19.2. ECI serverless runtime

Alibaba Cloud **ECI NTP service** cập nhật **01/04/2026** có tham số **NtpServer.N** khi tạo container group theo API. Không tự giả định có thể SSH vào underlying host chỉnh chrony; dùng cách sản phẩm hỗ trợ hoặc ticket vận hành. Thay timezone trong Pod không sửa NTP.

### 19.3. Ví dụ Dockerfile chỉ thay timezone hiển thị

~~~dockerfile
FROM eclipse-temurin:17-jre
ENV TZ=UTC
COPY app.jar /app.jar
ENTRYPOINT ["java", "-jar", "/app.jar"]
~~~

Bài này không xây image. Dòng TZ làm log dễ so sánh UTC, **không chạy NTP daemon** và không đồng bộ đồng hồ cho host.

### 19.4. Request lỗi chỉ từ một node

Nếu 1 trong 12 Pods tạo requests có x-acs-date sai:
- API errors xen kẽ, không phải mọi requests đều fail.
- Container restarts không nhất thiết sửa clock.
- Fix node/system NTP thường hợp lý hơn chỉnh Java time offset.
- Correlate **pod UID, nodeName, RequestId, source clock offset** để chứng minh.

## 20. Java: nhìn thấy UTC và local cùng một instant

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;

public final class TimeViews {
    public static void main(String[] args) {
        Instant now = Instant.now();
        System.out.println("UTC: " + now);
        System.out.println("Asia/Ho_Chi_Minh: " +
            now.atZone(ZoneId.of("Asia/Ho_Chi_Minh")));

        String xAcsDate = DateTimeFormatter
            .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
            .withZone(ZoneOffset.UTC)
            .format(now);
        System.out.println("x-acs-date candidate: " + xAcsDate);
    }
}
~~~

Hai dòng UTC và Việt Nam biểu diễn **một instant**. So chúng với nhau không đo được NTP offset; cần nguồn giờ tin cậy.

### 20.1. So sánh với reference time

**chronyc tracking** hoặc nguồn monitoring NTP đáng tin cho offset và trạng thái. Không dùng HTTP **Date** từ website bất kỳ làm nguồn thay đổi đồng hồ production, vì proxy/CDN/cache và độ phân giải giây có thể làm sai.

Nếu có reference time tin cậy, một công thức ước lượng tại hai thời điểm t0 khi gửi và t1 khi nhận, ts là server time ở response:

\[
\widehat{\Delta t}=\frac{t_0+t_1}{2}-t_s
\]

Đây chỉ là **ước lượng chẩn đoán**, chịu sai số network latency bất đối xứng, không thay NTP.

### 20.2. Thu thập time metrics ở application

Có thể ghi:
- Timestamp UTC của request tạo và bắt đầu gửi.
- Duration giữa create→send (monotonic timer nếu phù hợp).
- NTP offset đo từ node monitoring.
- Số requests bị lỗi time window.
- Phân bố lỗi theo node/container/region.

Không log full Authorization/secret để tính offset.

## 21. Retry và ký lại request với thời gian/nonce mới

Khi một request được ký lần đầu:
- **Attempt 1:** x-acs-date=T1, nonce=N1, signature=S1.
- **Attempt 2:** phải có T2/N2/S2 mới theo protocol, cho dù business parameters giống nhau.

### 21.1. Sai: queue raw signed HTTP request

~~~text
signedRequest = sign(body, timestamp=T1, nonce=N1)
queue(signedRequest)
wait 20 minutes
send(signedRequest)      # Request timestamp đã hết cửa sổ
~~~

### 21.2. Đúng: queue intent rồi ký ở lúc gửi

~~~text
queue(logicalOperation)
when ready:
    credentials = credentialsProvider.getFresh()
    request = sdk.serializeAndSign(logicalOperation)
    send(request)
    # Nếu retry, SDK tạo fresh signature theo supported retry flow.
~~~

Không nên can thiệp x-acs-date thủ công sau khi SDK ký. Nếu phải tự gọi HTTP (không có SDK), tạo timestamp/nonce mới cho **mỗi lần send/retry** và canonicalize final bytes.

### 21.3. Retry request có side effects

Nếu CreateInstance/ModifySecurityGroup đã được server chấp nhận nhưng client timeout, retry với signature mới **không ngăn thực hiện lại business action**. Cần:
- **ClientToken/idempotency key** do từng API operation hỗ trợ.
- Kiểm trạng thái resource/RequestId sau timeout.
- Retry bounded/backoff và policy cho UNKNOWN outcome.
- Không tự gọi mutation production để debug signer.

### 21.4. Bảng hành động

| Lỗi | Auto retry? | Hướng giải quyết |
| --- | --- | --- |
| Time expired/skewed | Không lặp vô hạn | Sửa NTP và ký fresh request |
| Invalid timestamp format | Không | Sửa UTC serialization |
| Signature mismatch | Không | So canonical/hash/credential |
| InvalidAccessKeyId | Không | Kiểm identity/rotation |
| Expired STS token | Có thể sau refresh credentials | Giữ idempotency khi mutation |
| Forbidden.RAM | Không | Sửa policy/action/resource |
| Throttling/429 | Có, bounded | Backoff, jitter, quota |
| 5xx transient | Tùy operation | Idempotency, retry budget |
| Network timeout sau mutation | Không chắc | Reconcile trước retry |
| Nonce used | Sinh nonce mới | Kiểm reuse signed object |

## 22. Debug logs và RequestId không làm lộ credentials

### 22.1. Nên ghi

- **UTC request created/sent/response timestamps**.
- Product, action/API version, endpoint/region.
- HTTP status, service error Code/Message đã redacted.
- **RequestId** trả về nếu có.
- SDK/credentials package versions.
- Credential provider **type**, không phải secret.
- Source node/pod/container, p95, retry count.
- Measured NTP offset và last successful sync.

### 22.2. Không được ghi

- AccessKey Secret.
- STS SecurityToken.
- Full Authorization.
- Cookies/JWT và credentials URL.
- Raw query/body chứa PII/secret.
- CanonicalRequest/StringToSign của production nếu có sensitive fields mà chưa redacted.

SDK Java FAQ cung cấp ví dụ server CanonicalRequest trong error, nhưng **có thể bao gồm request parameters**. Chỉ debug ở sandbox/log sink được hạn chế quyền, dùng redaction và retention ngắn.

### 22.3. Metrics đề xuất

| Metric tự xây | Ý nghĩa |
| --- | --- |
| openapi_requests_total | Tổng calls/response codes |
| openapi_auth_failures_total | Phân lỗi signature/credential/RAM |
| openapi_timestamp_errors_total | Số lỗi clock/date format |
| node_clock_offset_seconds | Offset đo bằng chrony/agent |
| ntp_source_unreachable | NTP source không reachable |
| credential_refresh_errors_total | STS/metadata provider lỗi |
| sts_token_seconds_until_expiry | Thời gian còn lại của token |
| sdk_retry_attempts_total | Retry pressure |
| openapi_client_latency_seconds | Latency p50/p95/p99 |
| openapi_request_id_missing_total | Không có RequestId để trace |

Tên metric là **đề xuất**, không mặc định là CloudMonitor/ARMS built-ins. Gắn labels có cardinality hợp lý, không đưa full RequestId vào metric label vì bùng nổ cardinality.

### 22.4. Ticket hỗ trợ đủ để đối chiếu

Gửi:
- RequestId.
- UTC timestamp và khoảng sự cố.
- Product/action/endpoint/region.
- SDK version + Java/OS.
- Error Code/Message + HTTP status.
- NTP status/offset đã lọc.
- Danh sách affected nodes/pods và steps đã thử.
- **Không** gửi root AK hoặc STS token.

## 23. Phân biệt clock skew với các lỗi an ninh khác

| Triệu chứng | Nguyên nhân khác cần loại trừ | Khác biệt |
| --- | --- | --- |
| HTTP 403 | RAM deny, role trust, resource policy | NTP đúng vẫn bị denied |
| SignatureDoesNotMatch | Sai body/method/headers, AK secret | Chỉ sửa clock không giúp |
| InvalidSecurityToken | Token expired/wrong session | Timestamp mới không giúp |
| SSL/TLS handshake failed | Root CA, expired certificate, proxy | Không nhất thiết qua signing layer |
| DNS resolve failure | VPC DNS, endpoint typo | Chưa gửi request để ký xác minh |
| RequestTimeout | Network/proxy/backend | Không phải RequestTimeTooSkewed |
| TooManyRequests/Throttling | QPS/quota | Sửa rate/backoff, không đồng hồ |
| SignatureNonceUsed | Reuse nonce | Clock đúng nhưng nonce cũ |
| 404/UnsupportedAPIVersion | Wrong action/endpoint/version | Không phải timestamp |
| OSS presigned URL 403 | Expiry, method/header mismatch, wrong region | Phải đọc OSS V4 docs riêng |

### 23.1. TLS certificate dates và clock skew

Nếu OS clock bị sai nghiêm trọng, **TLS certificate NotBefore/NotAfter validation** cũng có thể fail. Lúc này lỗi xảy ra **trước OpenAPI signature verification**. Vì vậy khi cùng host gặp TLS errors và timestamp expired, kiểm **host NTP** càng quan trọng.

### 23.2. Cảnh báo bảo mật nếu timestamp lệch hàng giờ

Sai lệch nhiều giờ có thể làm:
- Phá điều kiện hiệu lực STS/certificates.
- Làm audit/event ordering khó tin.
- Làm scheduler/signed URLs lỗi.
- Tạo lỗ hổng nếu team vô tình tắt kiểm thời gian.
- Gây delayed or duplicated retries.

**Không vô hiệu signature verification hoặc nới time window client-side** như giải pháp. Sửa nguồn giờ và code đúng.

## 24. Sự cố giả định: chỉ một ACK worker node bị lệch 21 phút

### 24.1. Bối cảnh

Một team triển khai Java/Spring Boot service trên ACK:
- 10 Pods cùng phiên bản Docker image.
- 9 Pods chạy trên ECS nodes có chrony khỏe.
- 1 Pod chạy trên node mới autoscale, NTP egress UDP 123 bị NACL chặn.
- Các Pods gọi ECS **DescribeRegions** qua Java SDK V2 với RAM role identity.
- Gateway trả lỗi về timestamp theo điều kiện signing.
- Chỉ một phần requests fail theo load balancing.

Các thông số là **giả định học tập**, không phải sự cố Alibaba Cloud thực.

### 24.2. Tín hiệu theo timeline

| Thời điểm UTC | Sự kiện | Biểu hiện |
| --- | --- | --- |
| 04:00 | Node autoscale lên | Chưa có đủ NTP reference |
| 04:05 | Worker trên node gọi OpenAPI | Một phần HTTP calls lỗi |
| 04:08 | SRE thấy auth failure alert | Error rate tăng 10% gần đúng |
| 04:10 | Check chronyc tracking | Node lỗi nhanh +21 phút |
| 04:12 | Kiểm tra VPC rules | UDP 123/NTP không reachable |
| 04:20 | Sửa network/chrony theo runbook | Offset trở về budget |
| 04:23 | SDK tạo request mới | Lỗi timestamp giảm |
| 04:30 | Reconciliation | Không có mutation vì chỉ dùng read-only call |

### 24.3. Vì sao restart Pod không giải quyết?

Pod dùng **host kernel clock**. Restart cùng node có thể tiếp tục lệch. Thay NTP/host hoặc reschedule tới node khỏe theo SOP mới xử lý gốc. Nếu team chỉ tăng HTTP retries, thậm chí có thể tạo **throttling và logs tăng**.

### 24.4. Phát hiện và phòng ngừa

- NTP health check trong ECS node bootstrap/AMI.
- CloudMonitor/agent metric **clock offset** nếu công cụ triển khai có hỗ trợ.
- Cảnh báo offset **trước** khi tới 15 phút; chọn budget nội bộ ví dụ dưới 60 giây với margin.
- Alert errors phân theo **nodeName**.
- Không đưa Node clock sửa lỗi vào application container.
- Không lưu request đã ký lâu trong queue.
- Phân biệt time-skew và Forbidden.RAM để tránh cấp quyền sai.

## 25. Sự cố giả định: Java tự nối Z vào giờ Việt Nam

### 25.1. Sai lầm trong code

~~~java
// SAI: tạo LocalDateTime theo timezone của máy rồi gắn 'Z' như UTC.
// Nếu local time là 11:00 +07, output "11:00Z" là sai 7 giờ.
String wrong = java.time.LocalDateTime.now()
    .format(java.time.format.DateTimeFormatter
        .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'"));
~~~

Mã trên chạy không throw exception và chuỗi **hợp lệ về format**, nhưng thời điểm có thể sai nặng.

### 25.2. Cách đúng

~~~java
// ĐÚNG: luôn format một instant đã biểu diễn UTC.
java.time.Instant instant = java.time.Instant.now();

String correct = java.time.format.DateTimeFormatter
    .ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'")
    .withZone(java.time.ZoneOffset.UTC)
    .format(instant);
~~~

### 25.3. Nên test cả timezone khác

Bài unit test phải chạy/so với:
- Asia/Ho_Chi_Minh.
- UTC.
- America/Los_Angeles (có DST).
- Europe/Berlin (có DST).
- Fixed Clock trong tests.

Nếu sử dụng **Instant** thì output UTC không bị ảnh hưởng bởi machine default ZoneId. Nếu sử dụng LocalDateTime, output phụ thuộc timezone mặc định và thường không hợp với x-acs-date V3.

### 25.4. Không nhầm lỗi format với skew

Timestamp **2026-11-29T11:00:00Z** có thể đúng ISO8601 nhưng sai thời điểm nếu thực sự local 11:00+07. Lỗi có thể biểu hiện “expired/future timestamp” chứ không phải InvalidTimeStamp.Format. Do đó kiểm **semantics của instant**, không chỉ regex.

## 26. Sự cố giả định: ký trước khi đưa vào hàng đợi

Một job xử lý batch theo lịch:
1. Tạo SignedRequest lúc **04:00 UTC**.
2. Đưa request raw vào queue nội bộ.
3. Downstream pool chậm khiến worker lấy job lúc **04:19 UTC**.
4. HTTP send dùng lại **Authorization và x-acs-date** cũ.
5. Gateway reject timestamp quá cũ.

### 26.1. Cách sửa kiến trúc

~~~mermaid
flowchart TD
    CREATE["Business task created"] --> Q["Durable queue: operation intent only"]
    Q --> WORK["Worker picks item"]
    WORK --> TOKEN["Credentials provider obtains valid role token"]
    TOKEN --> SERIAL["SDK serializes operation now"]
    SERIAL --> SIGN["Generate fresh x-acs-date, nonce, signature"]
    SIGN --> SEND["Send HTTPS request promptly"]
    SEND --> RESULT{"Outcome known?"}
    RESULT -->|Yes| DONE["Persist result and RequestId"]
    RESULT -->|Unknown| REC["Reconcile resource / retry with business idempotency"]
~~~

**Không queue raw Authorization hoặc STS Token**. Lưu operation metadata đã được giới hạn quyền, không lưu full credentials.

### 26.2. Retry sau network timeout

Một retry chuẩn về protocol cần signature mới. Nhưng một API mutation đã thực thi có thể trả timeout do response mất. Dùng **operation-specific ClientToken** (nếu API hỗ trợ) và tra cứu trạng thái trước khi retry.

### 26.3. Cách đo độ trễ

Metrics:
- **queued_at**.
- **dequeued_at**.
- **request_signed_at**.
- **http_send_started_at**.
- **http_completed_at**.

Nếu khoảng **signed_at→send_started_at** lớn, nguyên nhân là architecture queueing chứ không phải NTP. Không cần đổi clock để chữa.

## 27. Bài thực hành A: offline signature V3 và canonicalization

**Mục tiêu:** Nắm được canonicalization và Hash/HMAC mà **không gọi OpenAPI thật**.

### 27.1. Chuẩn bị

- JDK 17+.
- File Java test offline từ mục 14 (**không tạo file ngoài phạm vi bài này trong bước STEP4**; người học tự tạo ở môi trường lab).
- Không cần AccessKey, RAM, cloud account hoặc network.
- Official V3 test vector ở tài liệu tham khảo.

### 27.2. Các bước

1. Chép Java V3OfflineVector vào IDE/test project của người học.
2. Chạy offline.
3. Xác minh empty payload SHA256 bằng official digest.
4. Xác minh canonical request SHA256 như test vector.
5. Đổi method **POST → GET**, thấy canonical hash đổi.
6. Đổi query order, thấy hash đổi nếu chuỗi raw không canonical lại.
7. Đổi Content-Type và bổ sung đúng vào SignedHeaders, thấy hash đổi.
8. Đổi một ký tự x-acs-date, thấy hash đổi.
9. Thử body **{}** thay empty body; xác minh hash khác.
10. Khôi phục vector để test pass.
11. Giải thích vì sao secret không được log.
12. Đưa các assertions vào unit test, không gọi API thật.

### 27.3. Mẫu kết quả

| Thí nghiệm | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| Empty payload SHA256 | e3b0c4... | ... | ... |
| Canonical hash từ official vector | 7ea064... | ... | ... |
| Đổi method | Hash khác | ... | ... |
| Đổi x-acs-date | Hash khác | ... | ... |
| Đổi body empty → {} | Hash khác | ... | ... |
| Reset test vector | Hash ban đầu | ... | ... |

Không tự điền Actual nếu chưa chạy lab.

### 27.4. Bài tập nâng cao: percent-encoding

Tạo query có:
- Dấu cách.
- Ký tự tiếng Việt.
- Asterisk **\***.
- Tilde **~**.
- Slash **/** trong value.
- Empty value.

Viết function percent-encode RFC3986 cho từng name/value, sort đúng, đối chiếu docs. Kiểm **java.net.URLEncoder** khác RFC3986 (space thành **+**) và cần convert theo quy tắc OpenAPI; không double encode.

## 28. Bài thực hành B: timezone và clock skew giả lập trong Java

**Mục tiêu:** Chứng minh lỗi “gắn Z vào giờ local” và request cũ hơn 15 phút.

### 28.1. Dùng Clock.fixed để test

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

public class ClockSkewLab {
    public static void main(String[] args) {
        Instant serverNow = Instant.parse("2026-11-29T04:00:00Z");

        Clock correct = Clock.fixed(serverNow, ZoneOffset.UTC);
        Clock fast = Clock.offset(correct, Duration.ofMinutes(17));
        Clock slow = Clock.offset(correct, Duration.ofMinutes(-17));

        long correctSkew =
            Duration.between(serverNow, correct.instant()).getSeconds();
        long fastSkew =
            Duration.between(serverNow, fast.instant()).getSeconds();
        long slowSkew =
            Duration.between(serverNow, slow.instant()).getSeconds();

        System.out.println("correct=" + correctSkew);
        System.out.println("fast=" + fastSkew);
        System.out.println("slow=" + slowSkew);

        if (correctSkew != 0 || fastSkew != 1020 || slowSkew != -1020) {
            throw new AssertionError("Unexpected clock offsets");
        }
    }
}
~~~

**Giả lập này không thay OS clock**, nên an toàn hơn chạy lệnh set-time trên ECS production.

### 28.2. Kịch bản để lý giải

| Scenario | Chênh lệch | Dự kiến theo cửa sổ V3 |
| --- | ---: | --- |
| Clock đúng | 0 s | Qua kiểm tra time |
| Clock chậm 4 phút | -240 s | Trong cửa sổ 15 phút nếu những điều kiện khác đúng |
| Clock chậm 17 phút | -1020 s | Quá cũ, không hợp lệ |
| Clock nhanh 17 phút | +1020 s | Time không hợp lệ theo gateway policy |
| Timestamp đúng nhưng nonce reuse | 0 s | Có thể bị reject nonce |
| Timestamp đúng nhưng secret sai | 0 s | Signature mismatch |
| Timestamp đúng nhưng RAM thiếu | 0 s | Forbidden.RAM |

**Lưu ý:** Bảng là mô hình lý giải, không gọi gateway thật và không cam kết một mã lỗi chung cho future time. Kiểm product behavior qua docs/logs.

### 28.3. Timezone test

1. Dùng fixed Instant **2026-11-29T04:00:00Z**.
2. Format ở Asia/Ho_Chi_Minh, kết quả local **11:00+07**.
3. Format UTC, kết quả **04:00Z**.
4. Tạo LocalDateTime 11:00 rồi gắn Z, nó biểu diễn **11:00 UTC**, sai 7 giờ.
5. Giải thích vì sao chỉ đổi timezone OS sang UTC không thay clock drift.
6. Thêm unit test bắt lỗi format sai.

## 29. Bài thực hành C: đồng bộ thời gian trên ECS sandbox

**Điều kiện:** ECS Linux hoặc Windows **sandbox** được cấp phép kiểm tra; có RAM instance role/credential riêng nếu muốn thử read-only API; không sửa production NTP và không chạy mutation API.

### 29.1. Linux branch

1. Chạy **date -u**, ghi UTC.
2. Chạy **timedatectl status**.
3. Chạy **chronyc tracking**.
4. Chạy **chronyc sources -v**.
5. Kiểm selected NTP source có reachable không.
6. Đọc offset/leap status/last update.
7. Kiểm firewall policy UDP 123, chỉ nếu có lỗi.
8. Thử Java TimeViews để chứng minh UTC/local consistent.
9. Nếu cần sửa NTP trên sandbox, thực hiện theo hướng dẫn ECS với quyền quản trị và phê duyệt.
10. Test lại offset và API SDK read-only nếu có quyền.
11. Ghi RequestId/error rate before-after.
12. Cleanup credentials/temp resources.

### 29.2. Windows branch

1. Chạy **w32tm /query /status**.
2. Chạy **w32tm /query /peers**.
3. Đọc Source/Last Successful Sync Time.
4. Chạy **Get-Date**, **ToUniversalTime**, **Get-TimeZone**.
5. Kiểm W32time đang dùng nguồn được phép.
6. Nếu time sync lỗi, nhờ owner kiểm config/UDP 123/GPO; không tự reset prod.
7. Sau sửa trên sandbox, chạy lại diagnostics và Java UTC test.
8. Lưu kết quả không chứa secret.

### 29.3. Mẫu ghi log kiểm chứng

| Host | OS | UTC observed | NTP source | Offset | OpenAPI Code | RequestId |
| --- | --- | --- | --- | --- | --- | --- |
| ecs-sandbox-a | Linux | ... | ... | ... | ... | ... |
| ecs-sandbox-b | Windows | ... | ... | ... | ... | ... |

Không bịa số đo offset hoặc RequestId.

## 30. Bài thực hành D: Java SDK read-only và xử lý lỗi

**Điều kiện:** Alibaba Cloud account sandbox, **RAM read-only role**, Java SDK ECS theo SDK Center, ECS endpoint đúng region, VPC/network và credentials đã kết nối. Nếu không có tài nguyên cloud, dừng ở unit tests, không tạo AK mới chỉ để hoàn thành bài.

### 30.1. Luồng an toàn

1. Tạo project Java test với SDK V2 và **credentials-java**, pin versions.
2. Chọn **DescribeRegions** hoặc API read-only khác được cấp quyền.
3. Init Credentials provider (RAM role/OIDC/STS) theo runtime.
4. Init Tea Config endpoint sản phẩm/region được tài liệu xác nhận.
5. Gọi API và lưu **Code/RequestId/latency** nếu trả về.
6. Trên sandbox, thử **role thiếu permission** để quan sát RAM denial.
7. Thử invalid region/operation có kiểm soát (không mutation).
8. Không cố tình tạo AK sai/đăng secrets vào code.
9. Nếu cần giả lập time-skew, dùng **fake HTTP gateway/mock signer**, không chỉnh clock production.
10. So error classification theo mục 10.
11. Quan sát transient 429/5xx response bằng mock, áp bounded retry.
12. Dọn test identity và kiểm không có AccessKey trong logs.

### 30.2. Không cần tắt signature validation để test

Nhiều bài lab bỏ qua kiểm chữ ký hoặc lấy credentials quyền root để “cho đơn giản”, điều đó làm mất giá trị an ninh. Nếu thiếu quyền cloud, người học hoàn toàn có thể hoàn thành lab bằng **offline signature test vector**, local mock response và Java unit tests.

### 30.3. Bảng đánh giá

| Test | Expected | Actual | Pass? |
| --- | --- | --- | --- |
| Valid provider, read permission | Read-only request success | ... | ... |
| Valid signature, RAM denied | Permission error | ... | ... |
| Mock signature mismatch | Error được phân loại | ... | ... |
| Mock time expired | Diagnostic hướng NTP | ... | ... |
| STS expired simulated | Refresh credential logic | ... | ... |
| Timeout simulated | Reconciliation/idempotency logic | ... | ... |
| Logs | Không có secret/token | ... | ... |

## 31. Fault-injection matrix cho request signing

| Test ID | Mô phỏng | Kết quả mong đợi |
| --- | --- | --- |
| S01 | UTC clock chính xác | Timestamp hợp lệ |
| S02 | Local timezone UTC+7 | UTC serialization không đổi instant |
| S03 | Gắn Z sai vào LocalDateTime | Tạo timestamp lệch 7h, unit test phát hiện |
| S04 | Client nhanh 17 phút | Time validity fail |
| S05 | Client chậm 17 phút | Expired timestamp |
| S06 | Tái sử dụng signed request sau 20 phút | Request bị từ chối |
| S07 | Reuse nonce | Nonce uniqueness violation theo product |
| S08 | Thiếu STS token | Auth fail |
| S09 | STS token hết hạn | Refresh/new request, không đổi clock |
| S10 | AK ID/Secret không khớp | Signature fail |
| S11 | RAM deny | Forbidden; không chữa bằng signing |
| S12 | HTTP method sau signing bị đổi | Signature fail |
| S13 | Query order/percent encoding sai | Canonical mismatch |
| S14 | Proxy đổi Host/Content-Type | Canonical mismatch |
| S15 | Body empty vs {} | SHA khác |
| S16 | Java serialization body thay đổi sau signing | Mismatch |
| S17 | ECS chrony source unreachable | Clock offset alert |
| S18 | ACK Pod trên node lệch | Lỗi theo nodeName |
| S19 | Retry mutation với nonce mới | Cần business idempotency vẫn còn |
| S20 | SDK version/product signature mismatch | Cần đối chiếu SDK metadata |
| S21 | OSS V4 request được ký ACS3 | Sai giao thức, đọc OSS docs |
| S22 | SDK app log toàn Authorization | Security FAIL |
| S23 | Request time đúng, API wrong version | Metadata error |
| S24 | NTP sửa xong, retry raw signed request cũ | Vẫn có thể fail; cần ký lại |

### 31.1. Thế nào là PASS?

Không chỉ “HTTP 200”. Một test tốt phải chứng minh:
- Tạo timestamp UTC đúng theo thời gian thực.
- Cùng request bytes tạo hash/HMAC đúng.
- SDK chọn đúng credential provider và refresh token.
- Một lỗi được phân loại đúng tới time/auth/authorization/API.
- Không leak secret.
- Không tạo side effects hoặc chi phí ngoài ý muốn.
- Retries bounded và idempotent theo contract.
- Incident/tracing có RequestId.

## 32. Runbook production: lỗi timestamp và signature hàng loạt

### 32.1. Giữ an toàn trước khi khắc phục

Khi error rate 400/403 tăng sau rollout:
1. Mở incident, xác định owner/on-call và tác động.
2. **Dừng rollout** SDK/node image/proxy vừa thay nếu có tương quan.
3. Giảm retries để tránh throttling, log volume và chi phí.
4. Không tắt TLS verification, signing hoặc RAM authorization.
5. Với các API mutation đã timeout, đánh dấu kết quả **UNKNOWN** cho tới khi đối chiếu.
6. Không cấp AK root để “thử lại”.

### 32.2. Thu bằng chứng

| Bằng chứng | Cần thu |
| --- | --- |
| UTC incident window | Từ khi nào lỗi, có trùng deployment không |
| Product/Action/Version | API metadata và endpoint |
| Code/Message/HTTP status | Lỗi time, signature, credential, RAM hay quota |
| RequestId | Tương quan request và support |
| SDK/Credentials versions | Java SDK và provider runtime |
| Host/Pod/nodeName | Lỗi theo node hay mọi replicas |
| Current UTC, x-acs-date | Timestamp có sai format/expired không |
| NTP source/offset/last sync | chrony hoặc W32time |
| Credential provider type | AK, STS, RAM role/OIDC |
| STS expiry | Token còn hạn không |
| Proxy/header changes | Host/path/content-type/body bị đổi không |
| Retry attempts | Tác động hệ thống và chi phí |

### 32.3. Điều tra theo nhánh

**Clock/time:**
- So UTC hiện tại và x-acs-date thật đã gửi.
- Kiểm chronyc tracking, sources; Windows w32tm.
- Xác định lỗi timezone conversion hay lệch OS.
- Sau khi NTP được sửa theo runbook, **tạo HTTP request có chữ ký mới**.

**Signature:**
- So CanonicalRequest và StringToSign nếu error có thông tin.
- Kiểm query sorting, header inclusion, body SHA-256.
- Kiểm SDK/proxy và AccessKey Secret đúng nguồn.
- Dùng **offline vector**, không gửi thử mutation thật.

**Authorization:**
- Kiểm RAM Action/Resource/Condition.
- Kiểm role trust/STS token/session expiry.
- Kiểm endpoint/action/API version.
- Không thay clock để chữa **Forbidden.RAM**.

### 32.4. Xác minh khôi phục

- Clock offset theo host trở lại trong internal SLO.
- Các Pods từng lỗi ký lại request mới và thành công với operation read-only.
- Signature errors và STS refresh errors giảm về baseline.
- Không có duplicate cloud resources/payment effects.
- Retry backlog/throttling được kiểm soát.
- Log không chứa secret; ticket lưu RequestId, nguồn giờ và root cause.
- Có action items NTP/network/SDK/CI để tránh tái diễn.

## 33. OSS và presigned URLs: tương tự lỗi đồng hồ nhưng khác signing

Một backend Java có thể gọi **ECS OpenAPI** và đồng thời tạo **OSS presigned URL**:
- OpenAPI V3 dùng **ACS3-HMAC-SHA256**, header **x-acs-date**.
- OSS data plane dùng signature riêng, tài liệu khuyến nghị **OSS Signature V4** với **x-oss-date**, **OSS4-HMAC-SHA256**, credential scope và expiration.
- OSS có lỗi **RequestTimeTooSkewed** nếu thời gian request không phù hợp theo cơ chế OSS.

### 33.1. Các nguyên nhân OSS 403

- Máy **tạo chữ ký/URL** bị lệch clock.
- URL đã hết hạn hoặc chưa tới thời điểm có hiệu lực.
- Ký GET rồi gửi HEAD/PUT.
- Signed headers không khớp request thực.
- Bucket/region/endpoint không khớp.
- AK/STS session expired hoặc thiếu quyền.
- Các trường signing theo OSS V4 không đúng.

**Không chữa OSS SignatureDoesNotMatch bằng mã ACS3 OpenAPI V3.** Dùng OSS SDK và tài liệu OSS.

### 33.2. Browser timezone không phải luôn là yếu tố quyết định

Nếu backend tạo presigned URL bằng server clock và browser gửi URL đó, phía OSS đánh giá thời gian/thông tin **được ký trong URL** và request nó nhận, chứ không tự động lấy đồng hồ hiển thị trên browser. Cần điều tra **ai tạo timestamp**, ai gửi, lúc nào URL được dùng; không quy mọi 403 cho khách hàng có clock laptop sai.

### 33.3. Không sửa URL sau signing

URL query chứa chữ ký được tính trên các trường cụ thể. Sửa x-oss-date, expires, path hoặc encode lại tùy ý có thể làm signature invalid. Nếu URL hết hạn, tạo URL **mới** bằng SDK/credentials hợp lệ và business permission được xác minh.

## 34. Bảo mật và kiểm soát chi phí

### 34.1. Bảo vệ credential

- Ưu tiên **RAM role/STS/OIDC** nếu môi trường hỗ trợ.
- Không hard-code AccessKey Secret trong JAR, repo, Dockerfile hoặc Nacos Config.
- Cấp RAM permission tối thiểu.
- Singleton/reuse Credentials provider và auto-refresh tạm thời.
- Bảo vệ ECS instance metadata với IMDSv2 khi hỗ trợ.
- Ngăn Pod không đáng tin truy cập node role credentials.
- Dùng Secret Manager/KMS nếu cần xử lý credentials không thể lấy bằng RAM role.
- Rotate/revoke credentials theo policy; audit actions nếu nghi bị lộ.
- Không in Authorization, STS token hoặc private signing key trong logs.

### 34.2. Network, TLS và NTP

- Dùng HTTPS endpoint chính thức.
- Không tắt TLS hostname/certificate verification khi clock sai.
- Kiểm proxy không rewrite signed method/path/headers/body.
- VPC SG/NACL/DNS phải cho phép tới nguồn NTP thích hợp, thường UDP 123.
- Không dùng public NTP domain trên private network nếu có NTP nội bộ được hỗ trợ.
- Kiểm security của CI jobs có quyền tạo signed requests.

### 34.3. Chi phí do retry storm

Một ký lỗi vĩnh viễn có thể dẫn tới:
- Hàng nghìn OpenAPI retries.
- Throttling và token refresh overhead.
- Tăng SLS/ARMS logs và traces.
- Tăng CPU/connections ở ECS/ACK.
- Với mutation không idempotent, tạo tài nguyên/requests trùng.

Vì vậy: giới hạn retries, phân loại nonretryable errors, gắn budgeting/tag/alerts và không gửi raw signed requests từ delayed queues.

### 34.4. SLO minh hoạ

Nhóm vận hành có thể đặt:
- Node clock offset bình thường **dưới 30 giây**, cảnh báo trước 60 giây.
- 99,99% signed requests có timestamp trong cửa sổ cho phép.
- 0 AccessKey Secrets/STS tokens xuất hiện trong logs.
- Chưa có duplicate cloud mutations do retry.
- Alert time skew tăng trước khi đạt 15 phút.
- Thời gian phát hiện, xử lý theo incident severity.

**Đây là mục tiêu tự đặt**, không phải SLA/alert thresholds mặc định của Alibaba Cloud.

## 35. Bảng khắc phục sự cố nhanh

| Câu hỏi | Nếu chưa đúng |
| --- | --- |
| Endpoint/Action/API version đúng? | Xem SDK Center/OpenAPI metadata |
| Dùng đúng signature protocol theo product? | Không trộn OSS với OpenAPI |
| x-acs-date ISO8601 UTC? | Dùng Instant.now/UTC formatter |
| Clock OS thực sự đồng bộ? | chronyc/W32time/NTP agent |
| Request ký sát lúc gửi? | Đưa signing vào send path |
| Nonce mới từng attempt? | Không reuse raw SignedRequest |
| Query/header/body trùng lúc ký? | Kiểm serializer/proxy |
| Content-Type được ký có đúng lúc gửi? | Đo final headers |
| Body SHA tính từ final bytes? | Offline hash test |
| AccessKey ID/Secret tương ứng? | Kiểm credential provider, không log secret |
| STS SecurityToken còn hạn, đúng session? | Refresh provider |
| RAM Action/Resource cho phép? | Kiểm least privilege policy |
| Request bị 403 do auth hay RAM? | Đọc Code/Message/RequestId |
| API mutation retry có ClientToken? | Dùng API-specific idempotency |
| NTP nguồn reachable UDP123? | Network/DNS/SG checks |
| Lỗi chỉ từ một node? | So nodeName/chrony |
| Logs không leak Authorization? | Redaction/security scan |
| Có RequestId trong incident ticket? | Bật sanitized errors |
| SDK node-image upgrade có canary? | Regression tests và rollback |

### 35.1. Những ngộ nhận phải tránh

- **Timezone Việt Nam +07 không đồng nghĩa clock lệch 7 giờ.**
- **Đổi TZ=UTC trong container không sửa host clock drift.**
- **Signature V3 và Java SDK V2 là hai khái niệm phiên bản khác nhau.**
- **Signed request cũ không thể dùng lại tùy ý sau 20 phút.**
- **Nonce mới không làm mutation thành idempotent.**
- **Token còn hạn không chứng minh request timestamp hợp lệ.**
- **HMAC đúng không thay thế RAM permission.**
- **Chỉ nhìn HTTP status là không đủ; cần Code/Message.**
- **Không phải mọi Alibaba Cloud API đều dùng cùng signature.**
- **Không hash Java object trực tiếp; hash bytes thực gửi.**
- **Signature mismatch có thể do proxy rewrite hoặc wrong secret, không chỉ NTP.**
- **NTP daemon installed không chứng minh đang synchronized.**
- **Restart Pod không sửa kernel clock của node.**
- **Tăng quyền AK root hoặc tắt TLS không phải phương án debug an toàn.**

## 36. Checklist production

- [ ] Chọn OpenAPI operation/action/region/endpoint đúng.
- [ ] Có SDK product đúng version, pin dependencies và security scans.
- [ ] Dùng Credentials provider theo RAM role/STS/OIDC khi hỗ trợ.
- [ ] Credentials Client được reuse/cache/refresh.
- [ ] Không lưu AK root/STS token trong source hoặc logs.
- [ ] SDK ký tự động; chỉ tự ký nếu cần và có V3 offline test vector.
- [ ] x-acs-date là UTC ISO8601 từ OS clock được sync.
- [ ] Nonce mới cho mỗi HTTP attempt.
- [ ] STS SecurityToken đúng session/được ký theo V3.
- [ ] Method/URI/query/headers/body không mutate sau signing.
- [ ] RFC3986 query encoding, payload SHA256 và header sorting đã kiểm nếu native signing.
- [ ] ECS Linux chrony và NTP source có monitoring offset.
- [ ] ECS Windows W32time source/last sync được giám sát.
- [ ] ACK/ECI runtime clock phụ thuộc node/container provider được kiểm.
- [ ] Network tới approved NTP endpoints/UDP123 được cấu hình.
- [ ] Alert clock drift sớm hơn ngưỡng 15 phút.
- [ ] Không dùng Date/time-changing commands trên production ngoài runbook.
- [ ] Không tắt TLS/verification hay sửa request timestamp để che lỗi.
- [ ] Errors phân loại theo Code, Message và RequestId.
- [ ] Không nhầm InvalidTimeStamp với SignatureDoesNotMatch hoặc Forbidden.RAM.
- [ ] API mutation có ClientToken/reconciliation khi retry.
- [ ] Không queue raw Authorization hoặc signed HTTP object.
- [ ] Logs/traces che secrets, tránh metric high-cardinality RequestId.
- [ ] Có offline signature tests, timezone tests và clock-skew fault injection.
- [ ] Có canary rollout/rollback cho Java SDK, OS images, proxies.
- [ ] Có cost alerts, SDK retry budgets và owner/on-call runbooks.

## 37. Câu hỏi ôn tập

1. HMAC bảo vệ gì mà HTTPS/TLS không đảm nhiệm theo cùng cách?
2. Vì sao AccessKey Secret không được gửi trong header?
3. Các thành phần của CanonicalRequest V3 là gì?
4. Body rỗng và body **{}** có cùng SHA256 không?
5. Vì sao Content-Type đổi sau signing làm lỗi chữ ký?
6. Xác định khác biệt OpenAPI V3, legacy RPC V1 và OSS V4.
7. Header x-acs-date có format/time window thế nào?
8. Vì sao timezone Asia/Ho_Chi_Minh không tự gây lỗi?
9. Java Instant.now() có tự sửa đồng hồ host sai không?
10. Nêu ba nguyên nhân ngoài clock skew gây SignatureDoesNotMatch.
11. Nêu ba cách phát hiện một ACK node có NTP lỗi.
12. Chronyc tracking và sources cho biết thông tin gì?
13. Trên Windows, W32time Source có ý nghĩa gì?
14. STS Expiration khác timestamp validity thế nào?
15. Nonce và ClientToken khác nhau thế nào?
16. Vì sao không retry Create API mù khi request timeout?
17. Nếu CanonicalRequest client khác server, kiểm những gì trước?
18. Vì sao không cần log AccessKey để xác định SDK credentials chain?
19. Khi nào cần dùng OSS SDK thay Tea OpenAPI client?
20. Một incident ticket đủ bằng chứng nhưng không leak secret cần những trường gì?
21. Làm sao test clock-skew bằng Java mà không đổi host time?
22. Tại sao không dùng NTP timezone setting để chữa HTTP signature failure?
23. Vì sao SDK signing đúng vẫn cần node clock monitoring?
24. Cần gì để bảo đảm operation retry không tạo duplicate resources?
25. Hãy viết một runbook 10 bước giải quyết lỗi signing khi một ACK Pod lệch 20 phút.

## 38. Tài liệu tham khảo chính thức

Các tài liệu được đối chiếu trong năm **2026**. Xác minh lại product SDK/release/region/protocol trước khi triển khai.

### 38.1. Alibaba Cloud OpenAPI và Java SDK

1. [OpenAPI — Request syntax and signature method V3](https://www.alibabacloud.com/help/en/sdk/product-overview/v3-request-structure-and-signature) — **ACS3-HMAC-SHA256**, canonical request, x-acs-date, test vector và FAQ; cập nhật **28/08/2026**.
2. [Java SDK V2 — Manage access credentials](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-access-credentials) — default chain, STS/RAM role/OIDC và reuse providers; cập nhật **21/06/2026**.
3. [Java SDK V2 — Integrate product SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-integrated-sdk) — SDK Center, typed OpenAPI calls; cập nhật **11/09/2026**.
4. [Alibaba Cloud SDK — Java FAQ](https://www.alibabacloud.com/help/en/sdk/developer-reference/java-faq) — SignatureDoesNotMatch, Server CanonicalRequest và credentials errors.
5. [Java SDK V2 — Common dependencies and Config](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-java-sdk/) — Tea OpenAPI Config và connection parameters.
6. [OpenAPI — Get RequestId](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid) — error response/RequestId troubleshooting.
7. [Legacy RPC — Common Parameters](https://www.alibabacloud.com/help/en/user-center/developer-reference/common-parameters) — AccessKeyId, Timestamp, SignatureNonce, HMAC-SHA1.
8. [Legacy RPC — Signature](https://www.alibabacloud.com/help/en/user-center/developer-reference/signature) — canonical query và encoding của V1.

### 38.2. NTP và các lỗi sản phẩm

9. [ECS — Synchronize ECS clocks with NTP](https://www.alibabacloud.com/help/en/ecs/user-guide/alibaba-cloud-ntp-server/) — chrony/ntpd/W32time, NTP domains; cập nhật **15/05/2026**.
10. [ECI — Configure NTP service](https://www.alibabacloud.com/help/en/eci/user-guide/configure-the-ntp-service) — NtpServer.N và container time; cập nhật **01/04/2026**.
11. [OSS — Resolve RequestTimeTooSkewed](https://www.alibabacloud.com/help/en/oss/the-the-difference-between-the-request-time-and-the-current-time-is-too-large-error-message-is-returned) — giới hạn lệch thời gian 15 phút; cập nhật **21/06/2026**.
12. [OSS — HTTP 403 errors](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code) — AccessDenied, RequestTimeTooSkewed, wrong signature.
13. [OSS — POST V4 signature](https://www.alibabacloud.com/help/en/oss/developer-reference/signature-version-4-recommend) — OSS4-HMAC-SHA256 và x-oss-date.
14. [OSS — V1 Authorization header signatures](https://www.alibabacloud.com/help/en/oss/developer-reference/include-signatures-in-the-authorization-header) — Date/GMT và OSS-specific canonicalization.
15. [SLS — Common error codes](https://www.alibabacloud.com/help/en/sls/developer-reference/error-codes) — RequestTimeExpired, InvalidRequestTime.
16. [API Gateway — OpenAPI control-plane error codes](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/support/control-openapi-error-code-table) — InvalidTimeStamp.Expired, SignatureDoesNotMatch.
17. [OSS — Signed URL FAQ](https://www.alibabacloud.com/help/en/oss/issues-related-to-the-signed-url-of-an-object) — signing/expiry/method mismatch.

**Phiên bản và phạm vi:** Các error codes và cửa sổ thời gian là **đặc thù endpoint/product**. Không lấy OSS V4 hay SLS signing áp dụng cho mọi OpenAPI V3. Mã Java trong bài là code mẫu học thuật và unit tests offline, chưa được biên dịch/triển khai trong STEP 4.

## 39. Kết luận

**Request signing** là cơ chế xác thực request dựa trên nội dung HTTP đã canonicalize và credential bí mật. Với Alibaba Cloud OpenAPI V3, SDK tính **ACS3-HMAC-SHA256** từ **HTTP method, URI, query, headers, payload SHA-256**; header **x-acs-date** phải biểu diễn UTC hợp lệ và đủ mới, còn **nonce** phải riêng cho request. **STS token** phải đi cùng temporary AK pair đang còn hạn, trong khi **RAM policy** quyết định có được phép thao tác tài nguyên hay không.

Với Java/Spring Boot, nên dùng **SDK V2 và Credentials provider** thay vì tự viết signer production; dùng Java **Instant/UTC**, đồng bộ OS clock qua **NTP/chrony/W32time**, và không tái sử dụng Authorization cũ khi retry. Khi gặp lỗi, dựa vào **Code, Message, RequestId**, phân biệt time skew với canonicalization, credential, STS expiry và RAM deny. Tìm clock skew ở **ECS host/ACK node/ECI runtime**, chứ không chữa bằng đổi timezone, vô hiệu TLS/signature hay cấp quyền root.

Kết hợp **NTP monitoring, least-privilege credentials, token refresh, HTTPS, offline test vectors, idempotent retries, log redaction và chi phí/incident alerts** giúp ứng dụng Java vận hành OpenAPI Alibaba Cloud an toàn, dễ kiểm chứng và phục hồi khi gặp lỗi.
