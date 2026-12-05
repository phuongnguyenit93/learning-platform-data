# Entropy của token: độ khó đoán trong opaque access token

Trong OAuth 2.0, **opaque access token** thường là một chuỗi bí mật không tự bộc lộ claims, được **Authorization Server** phát hành cho client để gọi **Resource Server**. Resource Server có thể gửi token đến **introspection endpoint** để xác minh token còn hiệu lực và lấy metadata như `active`, `scope`, `aud`, `exp`. Vì người sở hữu *bearer access token* hợp lệ có thể dùng token để truy cập tài nguyên trong phạm vi được cấp, **khả năng kẻ tấn công đoán được token** là một vấn đề bảo mật căn bản.

Yếu tố quyết định khả năng đoán này là **entropy của phần bí mật trong token**, không chỉ là việc chuỗi trông có vẻ dài hoặc hỗn độn. Một token được tạo từ số ngẫu nhiên mật mã chất lượng cao có thể cực kỳ khó đoán; ngược lại, chuỗi dài được ghép từ thời gian, mã người dùng và bộ đếm vẫn có thể bị dự đoán.

Bài học phân biệt entropy với độ dài biểu diễn, giải thích cách chọn mức entropy, tính rủi ro đoán và va chạm, tạo token bằng **CSPRNG** (Cryptographically Secure Pseudorandom Number Generator), lưu trữ và xác minh opaque token an toàn, đồng thời chỉ ra giới hạn của entropy khi token bị đánh cắp.

## 1. Entropy là gì?

**Entropy** trong ngữ cảnh tạo token bí mật mô tả **mức độ bất định mà kẻ tấn công phải đối mặt khi đoán giá trị token**. Với một chuỗi được lấy đồng đều từ tập có `2^b` khả năng, ta nói phần ngẫu nhiên có **`b` bit entropy**.

Ví dụ:

- Một byte ngẫu nhiên đều có 256 khả năng, tương ứng **8 bit**.
- 16 byte ngẫu nhiên đều có **128 bit**.
- 24 byte ngẫu nhiên đều có **192 bit**.
- 32 byte ngẫu nhiên đều có **256 bit**.

Mỗi bit entropy tăng gấp đôi số khả năng mà kẻ tấn công cần xét khi vét cạn, với giả định các bit được tạo và giữ bí mật đúng cách. Trong OAuth 2.0, **không có một chiều dài chuỗi opaque access token cố định** được quy định áp dụng cho mọi Authorization Server. Chính sách chọn entropy cần phản ánh vai trò credential, mức bảo mật yêu cầu và cách vận hành hệ thống.

### 1.1. Entropy khác chiều dài chuỗi

Xét hai cách tạo token giả định:

```text
token_A = "user-123-2026-12-05-000001"
token_B = base64url(32 byte ngẫu nhiên tạo bằng CSPRNG)
```

`token_A` có nhiều ký tự và gồm cả chữ, số, dấu nối, nhưng các thành phần có thể đoán được: user ID, ngày và bộ đếm. Nó **không có 256 bit entropy** chỉ vì trông dài. `token_B` gồm 32 byte ngẫu nhiên mật mã; khi nguồn tạo đáng tin và các byte đồng đều, phần bí mật có **256 bit entropy**.

Một chuỗi chỉ gồm 20 ký tự nhưng được tạo ngẫu nhiên đều từ tập 64 ký tự có entropy lý thuyết `20 × log₂(64) = 120 bit`. Một chuỗi 43 ký tự Base64URL được mã hóa từ **32 byte ngẫu nhiên** có entropy **256 bit**, không phải 258 bit dù lấy `43 × 6`.

### 1.2. Shannon entropy và min-entropy

Trong lý thuyết thông tin, **Shannon entropy** của biến ngẫu nhiên `X` được định nghĩa:

```text
H(X) = - Σ p(x) · log2(p(x))
```

Tuy nhiên, với token bí mật, câu hỏi quan trọng hơn là **giá trị dễ đoán nhất có xác suất cao đến mức nào**. Chỉ số hữu ích là **min-entropy**:

```text
H_min(X) = - log2(max_x P[X = x])
```

Nếu token được chọn **đồng đều** trong `2^256` khả năng, cả Shannon entropy và min-entropy đều là 256 bit. Nếu thuật toán sinh token lệch xác suất hoặc có giá trị xuất hiện thường xuyên, **min-entropy có thể thấp hơn đáng kể** so với kỳ vọng dựa trên độ dài ký tự.

Khi đánh giá an toàn, cần quan tâm đến entropy **còn chưa biết với kẻ tấn công**, kể cả khi kẻ tấn công biết thời gian phát hành, ID client, định dạng token, mã nguồn và một số token khác. Một generator chỉ ngẫu nhiên trên lý thuyết nhưng có trạng thái dễ dự đoán có thể tạo ra token có entropy hiệu dụng thấp.

## 2. Tính entropy từ số byte và bảng chữ cái

### 2.1. Token lấy trực tiếp từ byte ngẫu nhiên

Nếu mỗi byte được sinh độc lập và đồng đều bởi CSPRNG, entropy của `n` byte là:

```text
entropy_bits = n × 8
```

| Dữ liệu bí mật | Entropy khi ngẫu nhiên đều | Base64URL không padding | Hex |
|---|---:|---:|---:|
| 12 byte | 96 bit | 16 ký tự | 24 ký tự |
| 16 byte | 128 bit | 22 ký tự | 32 ký tự |
| 24 byte | 192 bit | 32 ký tự | 48 ký tự |
| 32 byte | 256 bit | 43 ký tự | 64 ký tự |
| 48 byte | 384 bit | 64 ký tự | 96 ký tự |

Các chiều dài Base64URL ở bảng dùng encoding không có `=` padding. Độ dài encode thay đổi nhưng **encoding không tạo ra entropy mới**: Base64URL và hex chỉ biểu diễn cùng các byte đầu vào bằng bảng chữ cái khác nhau.

**Ví dụ quan trọng:** 32 ký tự hex biểu diễn đúng 16 byte, tức **128 bit dữ liệu**, nếu được sinh từ 16 byte ngẫu nhiên đều. Không được nhầm “32 ký tự” với “256 bit”.

### 2.2. Token chọn ký tự trực tiếp

Nếu chọn ngẫu nhiên **độc lập và đồng đều** `L` ký tự từ bảng chữ cái có `A` ký tự, entropy lý thuyết là:

```text
entropy_bits = L × log2(A)
```

| Bảng chữ cái ngẫu nhiên đều | Bit lý thuyết mỗi ký tự | Ví dụ 32 ký tự |
|---|---:|---:|
| Chữ số `0–9` (10 giá trị) | ≈ 3,32 | ≈ 106,3 bit |
| Hex (16 giá trị) | 4 | 128 bit |
| Chữ và số `A–Z, a–z, 0–9` (62 giá trị) | ≈ 5,95 | ≈ 190,5 bit |
| Base64URL (64 giá trị) | 6 | 192 bit |

Các số trên là **mức tối đa với cách lấy mẫu đồng đều**. Chọn ký tự bằng cách lấy một số ngẫu nhiên rồi `mod 62` một cách tùy tiện có thể tạo ra **modulo bias** nếu miền số đầu vào không chia hết cho 62. Nên dùng thư viện cung cấp uniform sampling/rejection sampling, hoặc đơn giản hơn là sinh byte bằng CSPRNG rồi mã hóa Base64URL.

### 2.3. Prefix, timestamp và public ID không được tính vào entropy

Nhiều hệ thống đặt tiền tố để phân biệt loại credential:

```text
at_<43-ky-tu-base64url-tu-32-byte-ngau-nhien>
rt_<43-ky-tu-base64url-tu-32-byte-ngau-nhien>
```

Tiền tố `at_` và `rt_` có thể hữu ích để nhận biết loại token và giảm cấu hình sai, nhưng **không làm tăng entropy**. Nếu 32 byte ngẫu nhiên phía sau vẫn là CSPRNG độc lập và bí mật, entropy của phần bí mật vẫn là 256 bit.

Ngược lại, nếu dùng `at_<timestamp>_<counter>`, prefix và bộ đếm **không tạo thành nguồn ngẫu nhiên mật mã**. Một `token_id` có thể công khai để tra cứu bản ghi; khi đó **phần secret** đi kèm `token_id` phải riêng biệt, ngẫu nhiên đủ mạnh và không suy ra từ ID.

## 3. Chọn bao nhiêu bit entropy cho opaque token?

Trong thiết kế hiện đại, một lựa chọn thực dụng là **tối thiểu khoảng 128 bit entropy không thể dự đoán cho secret có vai trò bảo mật**, và **256 bit thường là lựa chọn mặc định thuận tiện** cho opaque bearer token mới. Đây là **định hướng kỹ thuật**, không phải quy tắc OAuth 2.0 bắt buộc rằng mọi token phải dài đúng 32 byte.

| Mức entropy ngẫu nhiên đều | Khả năng đoán trực tiếp | Nhận xét thiết kế |
|---|---|---|
| 32 bit | Khoảng 4,3 tỷ khả năng | Quá thấp cho bearer token; dễ bị thử hết khi hệ thống lộ hoặc giới hạn thử yếu |
| 64 bit | Khoảng `1,84 × 10^19` khả năng | Không phù hợp làm mức mặc định dài hạn cho nhiều token có giá trị |
| 96 bit | Khoảng `7,92 × 10^28` khả năng | Mạnh hơn nhiều nhưng cần đánh giá số token, đe dọa và mục tiêu dài hạn |
| 128 bit | Khoảng `3,40 × 10^38` khả năng | Mức thực dụng mạnh cho secret ngẫu nhiên thực sự |
| 192 bit | Khoảng `6,28 × 10^57` khả năng | Biên an toàn rất rộng |
| 256 bit | Khoảng `1,16 × 10^77` khả năng | Mức phổ biến, thuận tiện nếu sinh 32 byte bằng CSPRNG |

Đừng chọn độ dài chỉ dựa vào “mỗi giây kẻ tấn công thử được bao nhiêu lần” rồi bỏ qua trường hợp có **nhiều token còn hiệu lực**, kho dữ liệu bị lộ hoặc một endpoint không giới hạn thử. Đồng thời, đừng coi entropy cao là cách thay thế TTL, thu hồi, giới hạn audience/scope hay bảo vệ client.

### Ví dụ chọn cấu hình

Một Authorization Server phát hành opaque access token cho `Orders API`:

```text
Raw secret:         32 byte lấy từ CSPRNG
Encoding:           Base64URL, không padding
Token length:       43 ký tự (chưa kể prefix tùy chọn)
Secret entropy:     256 bit nếu nguồn ngẫu nhiên đúng
Access token TTL:   ví dụ 10 phút
Storage:            HMAC/fingerprint + metadata trạng thái
Resource Server:    introspection qua kết nối được xác thực
```

`TTL` 10 phút là một ví dụ thiết kế, **không cộng thêm entropy** cho token. Nó giới hạn thời gian token tồn tại và thường giảm số token đồng thời còn hiệu lực; đây là lợi ích khác với độ khó đoán.

## 4. Xác suất đoán một opaque token đang hợp lệ

Giả sử mọi token là chuỗi bí mật độc lập được chọn đồng đều trong tập `2^b` khả năng. Nếu kẻ tấn công thử `q` giá trị khác nhau để đoán **một token mục tiêu cụ thể**, xác suất thành công xấp xỉ:

```text
P(đoán trúng 1 token mục tiêu) ≈ q / 2^b, khi q nhỏ hơn nhiều so với 2^b
```

Khi có `N` token khác nhau đồng thời còn hiệu lực và hệ thống chấp nhận **bất kỳ token nào trong số đó**, một ước lượng chặn trên kiểu union bound là:

```text
P(đoán trúng ít nhất 1 trong N token)
    ≤ min(1, q × N / 2^b)
```

**Ví dụ định lượng:** giả sử AS đang có `N = 10^6` opaque token hợp lệ. Một kẻ tấn công có thể gửi `q = 10^9` lần đoán trong cửa sổ xét (con số cực lớn, chỉ để minh họa). Với `b = 128`:

```text
P ≤ 10^9 × 10^6 / 2^128
  ≈ 2,94 × 10^(-24)
```

Nếu bí mật có 256 bit entropy, xác suất còn nhỏ hơn rất nhiều. Các công thức trên giả định **nguồn token đồng đều, không lộ một phần, các token đủ độc lập và kẻ tấn công không biết thông tin giúp giảm không gian đoán**. Chúng không áp dụng nguyên xi khi generator yếu hoặc token bị tiết lộ trong log.

### 4.1. Rate limit có giúp không?

Có. **Rate limiting**, kiểm soát tốc độ yêu cầu và phát hiện quét token làm giảm `q` trong thực tế. Hệ thống nên kết hợp:

- Giới hạn yêu cầu từ client, địa chỉ mạng và các mẫu hành vi bất thường theo chính sách.
- Không cung cấp thông tin để kẻ tấn công suy ra cấu trúc token hoặc phân biệt nhiều trạng thái nội bộ.
- Giới hạn thời hạn access token, giảm số token còn `active` đồng thời khi hợp lý.
- Giám sát lượng bearer token không hợp lệ và lượt introspection `active: false`.

Nhưng **rate limit không sửa được token có entropy yếu**. Một token được suy ra từ timestamp hay counter có thể bị đoán mà không cần thử một phần đáng kể của không gian `2^b` giả định.

### 4.2. Không đánh đồng đoán online với việc token bị lộ

Entropy 256 bit có thể khiến **vét cạn** bất khả thi, nhưng không bảo vệ bearer token nếu nó xuất hiện trong:

- Proxy/application log hoặc distributed tracing.
- URL, query string, referer hoặc công cụ analytics.
- XSS, malware, bộ nhớ client, bản sao lưu không được bảo vệ.
- HTTP không dùng TLS, kho bí mật bị cấu hình sai hoặc lộ credential.

Khi đã có đúng token, kẻ tấn công **không cần đoán bất kỳ bit nào**. Vì vậy, entropy cao là một lớp bảo vệ trước **guessing**, không phải toàn bộ cơ chế bảo mật token.

## 5. Xác suất va chạm khi Authorization Server phát hành nhiều token

**Collision (va chạm)** xảy ra khi hai lượt phát hành vô tình sinh ra **cùng một token**. Đây là bài toán khác với tấn công đoán.

Với `N` lượt phát hành độc lập và đều trên không gian `2^b`, xác suất có ít nhất một va chạm khi rủi ro còn rất nhỏ có thể xấp xỉ bằng công thức birthday bound:

```text
P(collision) ≈ N × (N - 1) / 2^(b + 1)
```

**Ví dụ:** hệ thống phát hành tổng cộng một tỷ token (`N = 10^9`) có entropy 128 bit:

```text
P(collision) ≈ 10^9 × (10^9 - 1) / 2^129
             ≈ 1,47 × 10^(-21)
```

Xác suất này cực nhỏ nếu đầu vào **thật sự ngẫu nhiên và độc lập**. Nhưng dù rủi ro toán học thấp, triển khai vẫn phải bảo vệ tính duy nhất bằng **unique constraint** trên fingerprint/token key ở kho lưu trữ và **sinh lại nếu phát hiện trùng**. Không được ghi đè phiên/token đang tồn tại vì va chạm.

Việc một hệ thống “chưa từng thấy va chạm” **không chứng minh** entropy đủ mạnh. Đặc biệt, vài nghìn token kiểm thử không thể cung cấp bằng chứng thực nghiệm đáng tin về không gian 128 hoặc 256 bit.

## 6. CSPRNG: nguồn entropy đáng tin cậy

**CSPRNG** là bộ sinh số giả ngẫu nhiên được thiết kế để bên quan sát không thể suy ra đầu ra tiếp theo từ các đầu ra đã thấy trong giới hạn an toàn của thuật toán, khi seed/trạng thái được quản lý đúng.

Các nguồn phù hợp thường đến từ **API mật mã của hệ điều hành hoặc thư viện chuẩn**:

- Java: `java.security.SecureRandom`.
- Node.js: `crypto.randomBytes` hoặc Web Crypto phù hợp với môi trường chạy.
- Python: `secrets.token_bytes` hoặc `secrets.token_urlsafe`.
- Go: `crypto/rand`.
- .NET: `System.Security.Cryptography.RandomNumberGenerator`.

Các API trên cần được dùng theo tài liệu và môi trường chạy thực tế. Với Java, **không tự đặt seed bằng timestamp** để “ổn định” kết quả. Với Node.js, không dùng `Math.random()` cho credential; với Java, không dùng `java.util.Random` để sinh token bảo mật.

### 6.1. Ví dụ Java tạo opaque token 256 bit

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenFactory {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newToken() {
        byte[] secret = new byte[32]; // 32 × 8 = 256 bit
        RNG.nextBytes(secret);
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(secret);
    }
}
```

Đây là ví dụ tập trung vào **sinh chuỗi bí mật**; nó chưa bao gồm lưu metadata, kiểm tra grant, TTL, audit hay chống replay. Với 32 byte đầu vào, kết quả Base64URL không padding thường dài **43 ký tự**. Mỗi lần gọi sinh 32 byte ngẫu nhiên mới; không ghép thêm counter để thay thế phần ngẫu nhiên.

### 6.2. Ví dụ Python với thư viện chuẩn

```python
import secrets

opaque_access_token = secrets.token_urlsafe(32)
# 32 byte ngẫu nhiên từ nguồn phù hợp, biểu diễn Base64URL.
```

Không tính độ an toàn của `opaque_access_token` bằng cách lấy số ký tự rồi nhân `log2(64)` nếu số ký tự là kết quả encoding byte. Entropy thực chất vẫn do **32 byte đầu vào** quyết định.

### 6.3. Những cách sinh token cần tránh

| Cách làm | Vấn đề |
|---|---|
| `Math.random()`, `java.util.Random` hoặc PRNG không dành cho mật mã | Có thể dự đoán trạng thái/đầu ra khi biết đủ thông tin |
| Ghép `userId + timestamp + counter` rồi Base64 | Encoding che hình thức chứ không thêm bất định |
| Hash `email + timestamp` để “tạo token bí mật” | Hàm băm không tự tạo entropy từ dữ liệu dễ đoán |
| Dùng ID tuần tự hoặc UUID chỉ để định danh làm bearer secret | Định danh không tự có mức entropy/khả năng giữ bí mật cần thiết |
| Sinh mỗi ký tự bằng phép `randomByte % alphabetLength` không xét bias | Có thể không phân phối đều trên bảng chữ cái |
| Cố định seed hoặc sao chép trạng thái PRNG giữa các môi trường | Có thể sinh cùng chuỗi/làm token dễ dự đoán |
| Rút ngắn token chỉ để giảm kích thước database hay URL | Có thể giảm không gian bí mật và khả năng chịu đoán |

**Hàm băm và mã hóa là công cụ biến đổi dữ liệu, không phải máy tạo entropy.** Ví dụ SHA-256 của bộ đếm `1, 2, 3...` tạo ra chuỗi 256 bit có vẻ hỗn độn nhưng chỉ có số khả năng bằng số bộ đếm có thể dự đoán.

## 7. Thiết kế định dạng opaque token: bí mật và metadata

Với một dạng triển khai phổ biến, opaque token đóng vai trò **lookup key**. Client chỉ thấy chuỗi bí mật; Authorization Server giữ metadata phục vụ introspection:

```text
Client                        Authorization Server
  |                                   |
  |-- Bearer: opaqueToken ----------> Resource Server
                                      |
                         POST /introspect (opaqueToken)
                                      |
                              HMAC / lookup trong store
                                      |
                 {active, client_id, sub, aud, scope, exp}
```

Trong sơ đồ, Resource Server không cần giải mã token để tìm scope; nó hỏi endpoint introspection được cấu hình, có xác thực và TLS.

### 7.1. Metadata nào nên gắn với token?

| Thuộc tính ở phía Authorization Server | Vai trò |
|---|---|
| `token_fingerprint` hoặc HMAC của token | Khóa tra cứu an toàn hơn so với lưu trực tiếp token thô |
| `client_id` | Xác định client được cấp token |
| `subject` / `sub` (nếu có) | Chủ thể của grant; có thể là user hoặc client tùy grant |
| `audience` / `resources` | Resource Server mà token dành cho |
| `scope` | Giới hạn quyền được cấp |
| `issued_at`, `expires_at` | Cửa sổ hiệu lực |
| `status` / `revoked_at` | Trạng thái thu hồi hoặc vô hiệu |
| `grant_id` / `session_id` (nếu cần) | Liên hệ token với phiên/grant để thu hồi tập trung |
| `sender_binding` (nếu áp dụng) | Ràng buộc token với khóa hoặc chứng thư sở hữu |

Đây là **gợi ý mô hình lưu trữ**, không phải schema bắt buộc của OAuth 2.0. Token vẫn **opaque** dù Authorization Server giữ đầy đủ metadata phía máy chủ.

### 7.2. Tại sao nên lưu fingerprint thay vì raw token?

Khi lưu token thô, người đọc được database có thể sử dụng luôn bearer credential còn hiệu lực. Đối với token được sinh bằng CSPRNG với entropy cao, Authorization Server có thể lưu **HMAC-SHA-256** hoặc một fingerprint/băm phù hợp làm khóa tra cứu:

```text
raw_token = CSPRNG(32 byte)
token_sent_to_client = base64url(raw_token)

lookup_key = HMAC_SHA256(server_secret_key,
                         "access-token:" || token_sent_to_client)
store(lookup_key, client_id, audience, scope, expires_at, status, ...)
```

Khi introspection nhận token, AS tính lại lookup key bằng server key đáng tin và tra cứu record tương ứng. **Server HMAC key** phải được quản lý như bí mật ở backend, không để lộ qua ứng dụng client, log hoặc mã nguồn. Chuỗi `"access-token:"` là *domain separation* để tránh nhầm mục đích giữa các nhóm credential; nó không tăng entropy của token.

Với token có entropy cao, băm mật mã không khóa cũng có thể giúp tránh lưu raw token trong nhiều thiết kế. Dùng HMAC với khóa server giúp hạn chế thêm một số tình huống quan sát/correlation và cần có chính sách luân chuyển khóa. **Không áp dụng kết luận này cho mật khẩu người dùng**: mật khẩu thường có entropy thấp, cần thiết kế password hashing riêng như Argon2id/scrypt/bcrypt tùy yêu cầu.

**Lưu ý:** lookup key chỉ là một thành phần. Trạng thái token phải được kiểm tra về `active`, TTL, audience, grant và chính sách; tìm thấy record không đồng nghĩa với cho phép sử dụng token.

### 7.3. Tránh rò rỉ token qua log và cache

- Không ghi raw access token vào request log, HTTP trace, exception, analytics hoặc URL.
- Dùng TLS và bảo vệ Authorization header tại gateway, proxy, client và Resource Server.
- Đặt quyền truy cập chặt lên token store; áp dụng encryption at rest khi có yêu cầu, nhưng hiểu rằng **mã hóa bản ghi không thay thế việc kiểm soát quyền đọc hoặc HMAC lookup**.
- Nếu cần liên kết sự kiện, dùng fingerprint/HMAC hoặc định danh không nhạy cảm, với chính sách retention và quyền đọc phù hợp.
- Cân nhắc cache introspection theo fingerprint thay vì token thô; giới hạn TTL và tránh phát tán claims nhạy cảm đến cache dùng chung.
- Không gửi nguyên token trong thông báo lỗi hoặc thông tin trả về `WWW-Authenticate`.

## 8. Entropy không thay thế scope, audience, hạn dùng và thu hồi

Một token bí mật 256 bit có thể gần như không thể đoán được nhưng vẫn **không nên được chấp nhận** nếu hết hạn, bị thu hồi, dành cho API khác hoặc không có scope yêu cầu.

Ví dụ Authorization Server cấp một opaque access token:

```text
Secret:     32 byte ngẫu nhiên (256 bit entropy)
Client:     orders-portal
Audience:   https://api.example.test/orders
Scope:      orders:read
Expires in: 600 giây
```

Resource Server gọi introspection và có thể nhận:

```json
{
  "active": true,
  "client_id": "orders-portal",
  "sub": "user-123",
  "aud": "https://api.example.test/orders",
  "scope": "orders:read",
  "exp": 1796400600
}
```

Các trường ngoài `active` tùy cấu hình và quyền của Resource Server introspect. API phải kiểm tra:

1. Introspection response đến từ Authorization Server tin cậy qua TLS và endpoint được phép.
2. `active` là boolean `true`, và các điều kiện thời hạn bắt buộc được đáp ứng.
3. `aud` phù hợp với chính API đang nhận request.
4. `scope` bao gồm quyền endpoint yêu cầu, ví dụ `orders:read`.
5. Người dùng/client có quyền truy cập **đơn hàng cụ thể** và đúng tenant không.

API thanh toán phải từ chối token với audience của Orders API, ngay cả khi token có entropy 256 bit và còn `active=true`.

### 8.1. Thu hồi và cache introspection

Giả sử token có TTL 10 phút nhưng quản trị viên thu hồi grant sau 2 phút. Khi Resource Server introspect lại, AS có thể trả:

```json
{"active": false}
```

Nếu API cache `active:true` trước đó trong 30 giây, nó **có thể tiếp tục chấp nhận token trong TTL cache còn lại**. Entropy cao không thể làm cache tự nhận biết trạng thái mới; cần TTL phù hợp, cơ chế invalidation hoặc kiểm tra trạng thái mới ở các hành động rủi ro cao.

TTL cache dương nên được giới hạn theo chính sách và thời gian còn hiệu lực của token:

```text
cache_ttl = min(policy_ttl, max(0, token_exp - now))
```

Nếu AS không cung cấp `exp`, Resource Server phải có giới hạn TTL độc lập. Lỗi kết nối đến introspection không phải `active:false`; hệ thống cần phân biệt **token không hợp lệ** với **không thể xác minh**, và **fail closed** khi không có bằng chứng còn hiệu lực theo chính sách.

### 8.2. Entropy và sender-constrained token

Opaque bearer token dù khó đoán vẫn có thể bị **replay** nếu kẻ tấn công sao chép đúng chuỗi. Sender-constrained token như mTLS-bound token hoặc DPoP-bound token bổ sung bằng chứng sở hữu khóa để giảm nguy cơ chỉ cần có chuỗi token là sử dụng được.

Cơ chế ràng buộc này cần được **Authorization Server phát hành/ghi nhận** và **Resource Server xác minh**. Nó không thay thế yêu cầu CSPRNG: một secret dễ đoán vẫn là điểm yếu của thiết kế.

## 9. Entropy của refresh token có gì khác?

**Refresh token** có chức năng khác access token: client gửi nó đến token endpoint để xin access token mới. Trong nhiều hệ thống, refresh token sống lâu hơn access token và có thể đổi lấy nhiều access token trong một phiên/grant. Vì vậy, refresh token phải được bảo vệ nghiêm ngặt tương ứng với tác động khi bị lộ.

Những quy tắc áp dụng:

- Sinh refresh token bằng **CSPRNG có entropy cao**, độc lập với access token và không suy ra từ cùng một ID/counter dễ đoán.
- Ràng buộc RT với đúng client, grant, scope/resource và thời hạn; kiểm tra tại token endpoint.
- Với **public client**, sử dụng refresh token rotation hoặc sender-constrained refresh token theo OAuth 2.0 Security BCP (RFC 9700) để giảm/phát hiện rủi ro replay.
- Khi rotation, RT cũ chuyển `CONSUMED` và RT mới được lưu nguyên tử; dùng lại RT cũ là tín hiệu replay cần xử lý.
- Thu hồi RT **ngăn cấp access token mới**, nhưng access token đã phát hành không nhất thiết tự bị thu hồi ngay nếu thiếu chính sách liên kết.

**Không thể thay thế rotation/sender constraint bằng cách tăng entropy từ 128 lên 256 bit.** Entropy bảo vệ trước việc *đoán* token; rotation và ràng buộc bên sở hữu giúp giải quyết việc *token bị sao chép và tái sử dụng*.

## 10. Entropy của opaque token so với JWT

Opaque token và JWT access token được bảo vệ theo các cơ chế khác nhau:

| Khía cạnh | Opaque access token ngẫu nhiên | JWT access token tự chứa, được ký |
|---|---|---|
| Bí mật của chuỗi | Thường là chuỗi bearer secret ngẫu nhiên đủ mạnh | Payload JWT thường có thể đọc; tính toàn vẹn đến từ chữ ký |
| Bảo đảm chính chống giả mạo | Không thể đoán token đã phát hành, kết hợp tra cứu trạng thái tại AS | Không thể tạo chữ ký hợp lệ nếu không có khóa ký hoặc lỗi xác minh |
| Metadata scope/audience | Thường ở phía AS, trả về qua introspection | Thường là claims trong payload JWT |
| Thu hồi | AS có thể đổi trạng thái token; API chịu ảnh hưởng cache | Thường cần TTL ngắn hoặc cơ chế kiểm tra trạng thái bổ sung |
| Rủi ro khi chuỗi bị sao chép | Bearer token có thể bị dùng lại nếu không sender-constrained | JWT bearer hợp lệ cũng có thể bị dùng lại đến khi hết hiệu lực |

**Không đo mức an toàn của JWT bằng số bit entropy của chuỗi ký tự JWT** giống như đo token secret ngẫu nhiên: JWT gồm header, payload có cấu trúc và chữ ký; an toàn chống giả mạo phụ thuộc vào thuật toán, độ an toàn của khóa, xác minh issuer/audience/expiry và cách quản lý khóa. Một JWT dài hàng trăm ký tự không tự có nhiều bit bí mật khó đoán; payload không bắt buộc phải bí mật.

Với **JWT được ký nhưng không mã hóa**, người có token có thể giải mã Base64URL để đọc claims. Với **opaque token**, Resource Server thường cần introspection để biết claims. Điều này giúp hạn chế tiết lộ thông tin từ chuỗi token, nhưng không khiến bearer token trở thành an toàn nếu bị lộ.

## 11. Những sai lầm khiến entropy hiệu dụng sụt giảm

### 11.1. Dùng nguồn ngẫu nhiên không phù hợp

Ứng dụng có thể sinh token “ngẫu nhiên” bằng PRNG phục vụ mô phỏng/game hoặc dùng seed do developer đặt. Khi kẻ tấn công đoán được seed hoặc suy ra trạng thái, các token kế tiếp có thể bị dự đoán. **Bộ sinh phải là CSPRNG của hệ điều hành/thư viện mật mã, không tự chế thuật toán**.

### 11.2. Thêm nhiều thao tác encoding và tưởng entropy tăng

Ví dụ:

```text
secret = "user-42-20261205"
token  = base64url(sha256(secret))
```

Chuỗi đầu ra có thể dài 43 ký tự nhưng **entropy hiệu dụng không thể vượt entropy của `secret`**. Nếu người dùng và ngày gần như đã biết, kẻ tấn công có thể thử một số nhỏ giá trị `secret`, tính SHA-256 và so sánh.

### 11.3. Chọn ký tự có bias

Nếu sinh token từ bảng 62 ký tự bằng cách lấy từng byte rồi `byte % 62`, một số giá trị xuất hiện nhiều hơn giá trị khác vì 256 không chia hết cho 62. Đối với token mới, hãy chọn thư viện lấy mẫu đồng đều hoặc sinh byte ngẫu nhiên rồi encode.

### 11.4. Cắt bỏ phần ngẫu nhiên nhưng vẫn quảng cáo entropy ban đầu

```text
random_32_bytes -> base64url -> 43 ký tự
only_first_16_characters -> token cuối cùng
```

Nếu chỉ giữ 16 ký tự Base64URL đầu, độ khó đoán tối đa của phần giữ lại sẽ không còn là 256 bit; 16 ký tự mang tối đa **96 bit** khi mỗi ký tự có 6 bit thông tin. Cắt token để dễ hiển thị hoặc lưu database có thể làm mất đáng kể mức bảo mật dự kiến.

### 11.5. Sao chép token qua môi trường

Clone database token đang `ACTIVE` từ production sang staging hoặc tái sử dụng seed/trạng thái sinh token qua nhiều hệ thống có thể gây tái sử dụng credential không mong muốn. Không sao chép raw token sản xuất sang môi trường thử nghiệm; dùng token giả và khóa, nguồn ngẫu nhiên, client cấu hình riêng.

### 11.6. Sinh token tốt nhưng chấp nhận sai loại token

Resource Server bỏ qua audience hoặc phân biệt access/refresh token không đúng vẫn có thể chấp nhận credential ngoài mục đích. Định dạng opaque không tự ngăn **token confusion**. Cần xác minh loại token, issuer đáng tin, audience và phạm vi quyền theo hợp đồng API.

## 12. Thiết kế kiểm thử và giám sát entropy

Không thể chứng minh cryptographic security của CSPRNG chỉ bằng vài nghìn mẫu và bài kiểm thử “không thấy ký tự lặp”. Kiểm thử có giá trị phải xem **cơ chế sinh token**, **các bất biến bảo mật** và **hành vi thực tế**.

### 12.1. Kiểm thử có ý nghĩa

| Nội dung cần kiểm tra | Ví dụ điều kiện đạt |
|---|---|
| API sinh token | Chỉ gọi CSPRNG được duyệt, tạo đủ byte ngẫu nhiên |
| Độ dài raw/encoding | 32 byte → 43 ký tự Base64URL không padding nếu chọn cấu hình 256 bit |
| Không chứa dữ liệu đoán được | Không nhúng user ID, timestamp hoặc thông tin nhạy cảm thay phần random |
| Không reuse | Mỗi lần phát hành tạo secret mới; token ID/fingerprint có ràng buộc unique |
| Lưu trữ | Token store không bắt buộc giữ raw bearer token; lookup dùng hash/HMAC phù hợp |
| Phát hành nhiều instance | Không dùng cùng seed định trước; không tái phát token sau restart |
| Đúng loại token | RT không được dùng như AT và ngược lại |
| Introspection | Token không tồn tại/hết hạn/bị thu hồi → `active:false` theo hợp đồng |
| Audience/scope | API từ chối token sai audience hoặc thiếu scope, dù token `active` |
| Thu hồi/cache | TTL cache được giới hạn; không kéo dài hiệu lực token khi AS không thể xác minh |

Có thể dùng thống kê độ phân bố, kiểm tra duplicate hoặc công cụ đánh giá RNG như **tín hiệu vận hành**, nhưng **đạt kiểm định thống kê không đủ chứng minh token không thể dự đoán**. Mã nguồn, API mật mã, seed management, môi trường chạy và quản lý bí mật mới là bằng chứng then chốt.

### 12.2. Metrics nên theo dõi

- Số token được cấp và số lượng token đang hoạt động theo loại client/resource.
- Lỗi sinh/ghi token, lỗi unique constraint và sự kiện collision (nếu có).
- Số lượt introspection `active:false`, tỷ lệ request bị từ chối và dấu hiệu quét token.
- Lỗi revocation, độ trễ phản ánh trạng thái và cache hit/miss.
- Việc sử dụng lại refresh token đã consumed, lượng token family bị vô hiệu.
- Sự cố lộ credential qua log, proxy, client hoặc kho lưu trữ; phải có quy trình thu hồi kịp thời.

**Không log raw token để phục vụ metrics**. Dùng fingerprint không tiết lộ token và hạn chế chi tiết có thể hỗ trợ attacker tìm kiếm credential.

## 13. Tình huống thực tế: so sánh hai cách sinh token

Một hệ thống có 1 triệu opaque access token đang `ACTIVE`. Nhóm A đề xuất dùng token dạng `<user_id>-<timestamp>-<counter>` để dễ debug. Nhóm B dùng **32 byte CSPRNG**, biểu diễn Base64URL, metadata lưu phía AS và tra cứu qua introspection.

| Tiêu chí | Nhóm A: dữ liệu có thể suy ra | Nhóm B: 32 byte CSPRNG |
|---|---|---|
| Chuỗi nhìn bên ngoài | Có thể dài và có nhiều thành phần | Opaque, không mang dữ liệu nghiệp vụ |
| Entropy của secret | Có thể rất thấp nếu phần lớn trường đoán được | 256 bit khi CSPRNG dùng đúng |
| Khả năng đoán token tiếp theo | Cao nếu quy luật bị biết | Không thực tế bằng vét cạn |
| Va chạm | Phụ thuộc logic counter/id và đồng bộ | Xác suất rất thấp; vẫn kiểm tra unique |
| Khả năng thu hồi | Phải tự quản lý trạng thái | Quản lý ở AS/token store, `active` qua introspection |
| Khả năng phân quyền | Cần metadata/quy tắc phía server | Metadata scope/audience/exp phía server |
| Rủi ro khi log token thô | Nguy hiểm, có thể lộ cả metadata | Vẫn nguy hiểm vì bearer token có thể bị dùng lại |

Với nhóm B, AS cấp token `AT1` cho `Orders API` với `scope=orders:read`, hạn 10 phút. Client gửi `AT1` qua HTTPS. Orders API gọi introspection, kiểm tra `active`, `aud`, `scope`, `exp` và quyền người dùng trên đơn hàng.

Sau 2 phút, quản trị viên thu hồi grant. AS chuyển token sang không hoạt động; API cần introspect lại hoặc nhận invalidation để biết trạng thái. Nếu API cache `active:true` trong 20 giây, việc thu hồi có thể trễ tối đa theo phần TTL còn lại. **CSPRNG giúp token khó bị đoán; introspection, TTL cache và thu hồi giúp kiểm soát token đã phát hành.**

## 14. Checklist thiết kế opaque token có entropy đủ mạnh

1. **Nguồn sinh:** dùng CSPRNG của nền tảng, không sử dụng PRNG thông thường hoặc seed dễ đoán.
2. **Mức bí mật:** xác định số byte random thực tế; với hệ thống mới có thể chọn 32 byte/256 bit làm mặc định thực dụng.
3. **Định dạng:** encode Base64URL không padding hoặc hex theo hợp đồng; không nhầm độ dài ký tự với entropy.
4. **Phân phối:** nếu chọn ngẫu nhiên trực tiếp từ alphabet, dùng uniform sampling; tránh modulo bias.
5. **Tính độc lập:** mỗi token có secret mới; không suy ra từ user ID, client ID, timestamp, token trước đó hoặc counter.
6. **Định danh công khai:** prefix/ID chỉ phục vụ phân loại/tra cứu; không tính phần đó vào entropy bí mật.
7. **Tính duy nhất:** lưu fingerprint với unique constraint; sinh lại khi trùng và ghi nhận sự cố bất thường.
8. **Kho lưu trữ:** hạn chế raw bearer token ở database; cân nhắc HMAC/băm và bảo vệ server key, metadata, sao lưu.
9. **Client và kênh truyền:** dùng TLS, không đặt token vào URL hoặc log; bảo vệ token theo loại client.
10. **Thời hạn:** phát hành TTL phù hợp; không xem entropy cao là lý do cấp token vô hạn.
11. **Scope/audience:** metadata ở AS phải đúng quyền grant; Resource Server kiểm tra audience và scope mỗi request.
12. **Introspection:** endpoint xác thực và phân quyền bên gọi, trả trạng thái/metadata cần thiết; API fail closed khi không có bằng chứng hợp lệ.
13. **Cache/thu hồi:** giới hạn TTL cache và có chính sách hủy cache cho tình huống cần thu hồi nhanh.
14. **Refresh token:** sử dụng secret mạnh, rotation hoặc sender constraint khi cần; xử lý replay và token family.
15. **Giám sát:** phát hiện guess/replay/rò rỉ nhưng không đưa token thô vào telemetry hoặc dữ liệu kiểm toán.

## 15. Những hiểu lầm cần tránh

**“Token có 64 ký tự nghĩa là có 512 bit entropy.”** Sai. Nếu token là 64 ký tự hex từ 32 byte random thì entropy là 256 bit; độ dài biểu diễn không tự quyết định số bit ngẫu nhiên.

**“Base64URL hoặc SHA-256 làm token dễ đoán thành khó đoán.”** Sai. Encoding không thêm entropy, còn hash không tạo ra ngẫu nhiên mới từ dữ liệu đầu vào dự đoán được.

**“Một UUID bất kỳ đã đủ an toàn để dùng làm bearer token.”** Không thể kết luận. UUID chủ yếu dành cho định danh; độ khó đoán phụ thuộc phiên bản, nguồn sinh và số bit ngẫu nhiên thực tế. Nên dùng CSPRNG với số byte secret được chủ động lựa chọn.

**“Không thấy trùng lặp trong thử nghiệm nghĩa là token không thể bị đoán.”** Sai. Không có collision trong vài nghìn mẫu không chứng minh generator có min-entropy đủ mạnh.

**“Entropy 256 bit khiến bearer token bị lộ cũng không sử dụng được.”** Sai. Ai có nguyên token hợp lệ có thể sử dụng như người sở hữu nếu không có sender constraint; entropy chỉ ngăn việc đoán bí mật.

**“Opaque token không cần kiểm tra audience, scope và hạn dùng.”** Sai. Resource Server vẫn phải dựa vào introspection/nguồn đáng tin để kiểm tra các điều kiện quyền.

**“Token đủ khó đoán thì có thể dùng `Math.random()` vì vẫn sinh nhiều chuỗi.”** Sai. PRNG không dành cho mật mã có thể bị dự đoán dù không gian biểu diễn lớn.

**“Khi Authorization Server không hoạt động, API nên chấp nhận mọi token dài 43 ký tự.”** Sai. Hình dạng không chứng minh token hợp lệ. Chỉ dùng kết quả xác minh còn hạn theo chính sách; không có bằng chứng thì fail closed.

## 16. Kết luận

**Entropy của token** là thước đo quan trọng cho **khả năng chống đoán** của phần bí mật trong opaque access token. Điều cốt lõi không phải token trông dài ra sao, mà là nó được tạo bởi **CSPRNG đáng tin**, có đủ số bit ngẫu nhiên **khó dự đoán đối với kẻ tấn công**, được giữ bí mật và không bị rút ngắn hoặc làm lệch phân phối khi biểu diễn.

Trong OAuth 2.0, một opaque token mạnh chỉ là **bước đầu**. Authorization Server còn phải phát hành token theo grant, scope, audience và thời hạn; lưu trạng thái an toàn và hỗ trợ thu hồi. Resource Server cần xác minh token qua introspection, kiểm tra quyền trên từng request, cache có giới hạn và xử lý sự cố theo hướng fail closed. Kết hợp **entropy đủ mạnh + quản lý vòng đời token + ủy quyền đúng + bảo vệ credential** mới đem lại một hệ thống xác thực và ủy quyền an toàn.

**Tài liệu chuẩn để tra cứu thêm:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8707 (Resource Indicators), RFC 9449 (DPoP), RFC 9700 (OAuth 2.0 Security Best Current Practice), NIST SP 800-90A (Deterministic Random Bit Generators), NIST SP 800-90B (Entropy Sources) và OWASP Session Management Cheat Sheet.
