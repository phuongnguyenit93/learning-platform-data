# Chuỗi token ngẫu nhiên trong định dạng opaque access token

> **Chương:** Định dạng opaque token  
> **Bài học:** Chuỗi token ngẫu nhiên  
> **Bối cảnh:** OAuth 2.0 sử dụng opaque access token; Resource Server xác minh bằng Token Introspection và áp dụng scope, audience, thời hạn cùng chính sách phân quyền.  
> **Mục tiêu:** Hiểu vì sao access token dạng reference thường là chuỗi ngẫu nhiên; cách tạo bằng bộ sinh số ngẫu nhiên mật mã, biểu diễn và lưu trữ an toàn; đánh giá entropy, xác suất đoán trúng/trùng lặp, rò rỉ, thu hồi và khả năng chịu lỗi.

## 1. Chuỗi token ngẫu nhiên là gì?

Trong OAuth 2.0, **access token** là credential mà client sử dụng để truy cập tài nguyên được bảo vệ tại Resource Server (RS). Client nhận token do Authorization Server (AS) cấp rồi trình token tới API. Với **opaque access token**, client không nên giải mã hoặc suy luận quyền từ các ký tự trong token: giá trị này được đối xử như một bí mật không có cấu trúc công khai cho client.

Một cách triển khai phổ biến là **reference token**: AS tạo một chuỗi ngẫu nhiên có entropy cao, lưu metadata/trạng thái tương ứng và dùng chính chuỗi đó (hoặc một định danh tra cứu suy ra an toàn từ nó) để tìm bản ghi. Chuỗi token đóng vai trò **secret handle**; bản thân nó không cần mã hóa `sub`, `scope`, `aud` hay `exp`.

```text
Client nhận:
  access_token = "j9e3uQ...PqK6"      // chuỗi minh họa

AS quản lý trạng thái liên kết:
  client_id     = storefront-web
  subject       = customer-42
  audience      = https://api.example.com/orders
  scopes        = ["orders:read"]
  expires_at    = <thời điểm hết hạn>
  revoked_at    = null

Resource Server:
  Không tự đọc thông tin trên từ giá trị access_token;
  gọi AS /introspect để nhận trạng thái và metadata được phép.
```

Có ba ý cần tách biệt:

- **Opaque** mô tả cách token được các bên sử dụng đối xử: không phụ thuộc cấu trúc nội dung. Không phải mọi opaque token đều bắt buộc là một reference handle được lưu trong database.
- **Random reference** mô tả cách tạo và gắn định danh token với trạng thái ở AS: dùng các byte bí mật khó đoán làm handle.
- **Bearer** mô tả cách trình credential: ai có bearer token có thể thử sử dụng nó, trừ khi áp dụng ràng buộc khác. Vì vậy token ngẫu nhiên vẫn phải được giữ bí mật.

Giá trị token có thể dài, trông hỗn loạn và không có dấu chấm của JWT, nhưng **hình dáng không chứng minh token hợp lệ hoặc đủ quyền**. Quyết định của RS phải dựa trên xác minh từ nguồn tin cậy.

## 2. Những thuộc tính một chuỗi token ngẫu nhiên cần có

Một opaque bearer access token hữu ích nên đáp ứng các thuộc tính sau:

| Thuộc tính | Ý nghĩa đối với bảo mật | Cách đạt được |
| --- | --- | --- |
| **Khó dự đoán** | Kẻ tấn công không thể suy ra token tiếp theo từ những token quan sát được | Sinh byte bằng CSPRNG, đủ entropy, không dựa vào thời gian hoặc số thứ tự |
| **Xác suất trùng cực thấp** | Hai lần cấp token khác nhau gần như không nhận cùng một giá trị | Không gian ngẫu nhiên rộng, unique index khi lưu, xử lý sự kiện va chạm |
| **Không tự lộ metadata** | Nhìn chuỗi không biết chủ thể, scope, audience hoặc session | Dùng handle ngẫu nhiên độc lập với danh tính/quyền |
| **An toàn khi truyền** | Giá trị có thể mang trong HTTP Authorization mà không gây lỗi ký tự | Mã hóa byte bằng Base64URL không padding hoặc bảng chữ cái phù hợp |
| **Có vòng đời độc lập** | AS có thể hết hạn hoặc thu hồi token trước hạn | Gắn handle với metadata `exp`, `revoked_at`, grant, audience, scope |
| **Bảo vệ như credential** | Tránh việc token bị đánh cắp và bị dùng lại | TLS, giới hạn log, an toàn nơi lưu, thời hạn ngắn và ràng buộc sender khi cần |

Một token có entropy cao **không tự chống được việc bị đánh cắp**. Nếu bearer token bị lộ qua log, URL hay máy người dùng, kẻ tấn công không cần đoán: họ đã sở hữu giá trị chính xác. Vì thế phải kết hợp sinh ngẫu nhiên với các biện pháp ở mọi giai đoạn vòng đời.

## 3. Entropy: đo độ khó đoán thay vì chỉ đo độ dài

**Entropy** trong ngữ cảnh tạo token biểu thị mức độ khó dự đoán giá trị bí mật. Nếu AS chọn đều một giá trị trong không gian gồm `2^b` khả năng độc lập, token có `b` bit entropy. Xác suất đoán đúng một token cụ thể chỉ bằng **một lần đoán ngẫu nhiên** là:

\[
P(\text{đoán đúng}) = \frac{1}{2^b}.
\]

Nếu kẻ tấn công thực hiện `q` lần đoán độc lập và `q` nhỏ hơn rất nhiều so với `2^b`, xác suất thành công xấp xỉ `q/2^b` đối với một giá trị bí mật cố định. Trong hệ thống có nhiều token active, mỗi lượt đoán có thể khớp với **bất kỳ** token nào; khi ước lượng rủi ro phải tính thêm số token còn hoạt động, rate limit và phạm vi của endpoint.

Không thể lấy **độ dài chuỗi** rồi suy ra entropy nếu không biết cách tạo. Ví dụ `"customer-42-20300101"` có thể dài nhưng gần như đoán được. Tương tự, áp dụng SHA-256 lên timestamp không tạo ra 256 bit ngẫu nhiên; hàm băm không làm tăng entropy của đầu vào yếu.

### Kích thước byte và Base64URL

Giả sử AS lấy byte **ngẫu nhiên đều** từ bộ sinh số ngẫu nhiên mật mã rồi mã hóa Base64URL không padding:

| Byte ngẫu nhiên | Entropy lý thuyết | Số ký tự Base64URL không padding | Nhận xét |
| ---: | ---: | ---: | --- |
| 8 byte | 64 bit | 11 | Không phù hợp để chọn làm mặc định cho hệ thống phát hành token lớn |
| 16 byte | 128 bit | 22 | Không gian lớn nếu được sinh đúng cách; đánh giá theo threat model |
| 24 byte | 192 bit | 32 | Dư địa lớn hơn |
| **32 byte** | **256 bit** | **43** | Lựa chọn thực tế có biên an toàn rộng cho opaque reference token |
| 48 byte | 384 bit | 64 | Dài hơn, thường không cần thiết nếu không có lý do thiết kế cụ thể |

**32 byte ngẫu nhiên mật mã** là một đề xuất triển khai hữu ích, không phải yêu cầu độ dài bắt buộc của mọi access token theo OAuth 2.0. Một token 43 ký tự Base64URL được sinh từ 32 byte có 256 bit entropy, không phải `43 × 6 = 258` bit; ký tự cuối chỉ mang một phần số bit còn lại.

### Xác suất trùng (birthday bound)

Nếu phát hành `n` token, mỗi token được chọn độc lập và đều trong không gian `2^b`, xác suất có **ít nhất một cặp trùng nhau** xấp xỉ:

\[
P(\text{va chạm}) \approx \frac{n(n-1)}{2^{b+1}}
\]

khi xác suất va chạm còn rất nhỏ. Ví dụ phát hành **một tỷ** (`10^9`) token bằng cách lấy độc lập 128 bit ngẫu nhiên, ước lượng xác suất có cặp trùng khoảng `1,47 × 10^-21`. Với 64 bit, xấp xỉ tuyến tính cho ra khoảng `2,7%` và cần dùng công thức đầy đủ hơn vì xác suất đã không quá nhỏ. Đây là lý do chọn không gian ngẫu nhiên đủ lớn ngay từ đầu.

**Tính khó đoán** và **tính không trùng** là hai rủi ro liên quan nhưng khác nhau. Trong triển khai, dù xác suất rất nhỏ, kho token vẫn nên có **unique constraint** trên khóa tra cứu và phát hành lại khi gặp va chạm thay vì ghi đè bản ghi cũ.

## 4. CSPRNG khác bộ sinh số ngẫu nhiên thông thường

**CSPRNG** (*cryptographically secure pseudorandom number generator*) được thiết kế để đầu ra không thể dự đoán khả thi từ các giá trị đã quan sát, với điều kiện nguồn entropy và hệ điều hành hoạt động đúng. Ứng dụng nên dùng API mã hóa của runtime/hệ điều hành, chẳng hạn:

- Node.js: `crypto.randomBytes()` hoặc `crypto.randomFillSync()`.
- Java: `java.security.SecureRandom` được cấu hình và sử dụng đúng cách.
- Go: `crypto/rand.Reader` hoặc các API bảo mật tương đương.
- Python: `secrets.token_urlsafe()` hoặc `secrets.token_bytes()`.

Tránh dùng `Math.random()`, random generator phục vụ mô phỏng, timestamp, UUID có nguồn entropy không được kiểm chứng, hash của `userId + time`, hoặc tăng số thứ tự database để tạo bearer access token.

### Ví dụ Node.js sinh token

```javascript
import { randomBytes } from "node:crypto";

// Sinh 32 byte (256 bit) bằng CSPRNG của runtime.
// .toString("base64url") tạo chuỗi URL-safe, bỏ dấu '=' padding.
function generateOpaqueAccessToken() {
  return randomBytes(32).toString("base64url");
}

const accessToken = generateOpaqueAccessToken();
console.log({
  length: accessToken.length, // 43 ký tự với 32 byte
  opaque: true
});

// Không console.log(accessToken) trong môi trường thật.
```

Đoạn mã in **độ dài**, không in secret. Trong hệ thống production, không log `accessToken`, kể cả khi đang “debug lỗi đăng nhập”. Nên kiểm tra runtime/library hiện hành có hỗ trợ `base64url`; với môi trường không hỗ trợ, dùng codec chuẩn, được kiểm thử thay vì tự ghép các hàm biến đổi dễ lỗi.

### Ví dụ Java

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OpaqueTokenGenerator {
    private static final SecureRandom RNG = new SecureRandom();

    public static String newAccessToken() {
        byte[] random = new byte[32];   // 256 bit
        RNG.nextBytes(random);
        return Base64.getUrlEncoder()
                     .withoutPadding()
                     .encodeToString(random);
    }
}
```

Trong các ví dụ, CSPRNG được hệ điều hành/runtime khởi tạo và duy trì; không đặt seed cố định như `42` để “có thể tái hiện”. Nếu nguồn ngẫu nhiên an toàn không sẵn sàng hoặc API tạo token báo lỗi, phải **từ chối cấp token**, không tự fallback sang generator yếu.

## 5. Encoding chỉ là cách biểu diễn byte

CSPRNG sinh **byte**, còn HTTP, JSON và nhiều công cụ hạ tầng cần chuỗi có ký tự an toàn. Có thể biểu diễn token bằng:

| Cách biểu diễn | Ví dụ về cấu trúc | Ghi chú |
| --- | --- | --- |
| Base64URL không padding | `[A-Za-z0-9_-]` | Ngắn gọn, không có `+`, `/` và `=`; thường được chọn |
| Hex lowercase | `[0-9a-f]` | Dễ quan sát, nhưng 32 byte cần 64 ký tự |
| Base32 | Tập ký tự giới hạn, dạng mã hóa dài hơn | Đôi khi thuận tiện nếu cần con người nhập chuỗi, nhưng access token thường không cần nhập tay |

**Base64URL không phải mã hóa bí mật hoặc chữ ký số.** Nó chỉ chuyển byte thành chuỗi; ai nhận token có thể giải mã lại byte ban đầu. An toàn đến từ ngẫu nhiên đủ mạnh, bảo vệ token và xác minh hiệu lực, không đến từ việc token “được Base64”.

Một biến thể có **prefix công khai** có thể giúp vận hành nhận biết loại credential, ví dụ `at_`:

```text
at_<base64url-32-random-bytes>
```

Prefix chỉ là ký hiệu định tuyến hoặc hỗ trợ nhận diện, **không đóng góp entropy** và không được dùng làm bằng chứng xác thực. Cũng không nên bắt RS tự đoán loại token chỉ bằng prefix; loại token, issuer và chính sách xác thực phải đến từ cấu hình tin cậy.

### Có cần nhúng `sub`, `exp` hoặc `scope` vào chuỗi?

Với random reference token, **không cần**. AS có thể giữ metadata trong token store và cung cấp cho RS qua introspection. Đưa thông tin định danh hoặc chính sách vào chuỗi khiến token dễ bị phân tích, tăng phụ thuộc vào định dạng và có thể làm lộ dữ liệu; cách này chỉ phù hợp khi đó là **một định dạng token được thiết kế, bảo vệ và xác minh rõ ràng**. JWT có cấu trúc là một lựa chọn khác, nhưng không nên trộn nửa vời JWT claims với một handle ngẫu nhiên mà không có mục tiêu.

## 6. Tạo token và lưu trạng thái ở Authorization Server

Authorization Server chịu trách nhiệm cấp token sau khi xác minh client/grant hợp lệ, xác định scope, audience, thời hạn và các ràng buộc. Token ngẫu nhiên là **khóa tham chiếu đến bản ghi cấp quyền**, không phải toàn bộ kết quả phân quyền.

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token Store

    C->>AS: Yêu cầu token theo OAuth grant
    AS->>AS: Xác minh client, grant, scope và resource
    AS->>AS: CSPRNG sinh 32 byte, encode Base64URL
    AS->>AS: Tạo khóa tra cứu bằng HMAC(token)
    AS->>S: Lưu metadata và trạng thái với unique key
    S-->>AS: Commit thành công
    AS-->>C: access_token, token_type, expires_in, scope
```

Ví dụ metadata logic mà AS quản lý:

```json
{
  "token_lookup_key": "<HMAC-lookup-key>",
  "client_id": "storefront-web",
  "sub": "customer-42",
  "audiences": ["https://api.example.com/orders"],
  "scopes": ["orders:read"],
  "issued_at": 1893492000,
  "expires_at": 1893492900,
  "revoked_at": null,
  "grant_id": "grant-773"
}
```

Trong ví dụ, `issued_at` và `expires_at` là mốc Unix time giả định. **Token store không buộc phải có đúng những cột này**; AS có thể lưu tại database, key-value store hoặc dịch vụ trạng thái phân tán. OAuth cũng không yêu cầu tất cả opaque token phải ánh xạ 1–1 với một dòng dữ liệu.

### Vì sao nên tránh lưu bearer token thô?

Nếu database chứa toàn bộ token thô và bị đọc trái phép, kẻ tấn công có thể mang token còn hiệu lực đi sử dụng ngay. Để giảm hậu quả, AS có thể tính **HMAC** trên token và chỉ lưu giá trị HMAC làm lookup key:

```text
raw_token = Base64URL(CSPRNG(32))
lookup_key = HMAC-SHA256(secret_lookup_key, raw_token)

token_store[lookup_key] -> metadata/trạng thái
```

Khi nhận token trong introspection, AS tính lại HMAC rồi tra cứu. Khóa HMAC được giữ ngoài database trong cơ chế quản lý secret phù hợp. Cũng có thể dùng hash mật mã của token ngẫu nhiên đủ mạnh làm lookup key, nhưng HMAC bổ sung lớp bảo vệ khi key chỉ AS nắm được.

Phương pháp này không thay thế việc bảo vệ metadata, bản sao lưu và khóa bí mật. **Không bao giờ trả lookup key cho client như một access token**, cũng không coi lookup key là secret có thể tự mở rộng quyền.

### Pseudocode cấp phát có unique constraint

```javascript
import { randomBytes, createHmac } from "node:crypto";

function tokenLookupKey(rawToken, secretKey) {
  return createHmac("sha256", secretKey)
    .update("oauth2-access-token:", "utf8") // domain separation minh họa
    .update(rawToken, "utf8")
    .digest("hex");
}

async function issueAccessToken({ client, grant, scopes, audience, store, secretKey }) {
  // assume: client/grant đã được xác thực, scopes/audience được phê duyệt.
  const now = Math.floor(Date.now() / 1000);
  const lifetimeSeconds = 900; // ví dụ 15 phút

  for (let attempt = 0; attempt < 3; attempt++) {
    const rawToken = randomBytes(32).toString("base64url");
    const lookupKey = tokenLookupKey(rawToken, secretKey);

    try {
      // insertUnique phải atomic và có unique constraint trên lookupKey.
      await store.insertUnique({
        lookupKey,
        clientId: client.id,
        grantId: grant.id,
        subjectId: grant.subjectId ?? null,
        audiences: [audience],
        scopes,
        issuedAt: now,
        expiresAt: now + lifetimeSeconds,
        revokedAt: null
      });

      // Chỉ trả token sau khi lưu thành công.
      return {
        access_token: rawToken,
        token_type: "Bearer",
        expires_in: lifetimeSeconds,
        scope: scopes.join(" ")
      };
    } catch (error) {
      if (!isUniqueConstraintViolation(error)) throw error;
    }
  }

  throw new Error("Could not generate a unique access token");
}
```

`insertUnique` và `isUniqueConstraintViolation` là API giả định; đây là **mô hình luồng cấp phát**, chưa bao gồm triển khai HTTP, xử lý loại grant, transaction và xác thực client. Trong production, không bỏ qua lỗi database hay trả token trước khi commit. Nếu unique violation xảy ra dù xác suất rất nhỏ, tạo **giá trị token mới** và thử lại có kiểm soát; không ghi đè token cũ.

Với lookup HMAC, **luân chuyển khóa** cần thiết kế riêng. Nếu thay `secretKey` ngay lập tức, những token cũ còn hiệu lực có thể không tìm được. Có thể giữ các phiên bản khóa trong giai đoạn chuyển tiếp, có định danh phiên bản lookup nội bộ hoặc chuyển đổi dữ liệu có kiểm soát; không lưu khóa HMAC chung bảng token và không bỏ qua xác minh chỉ để duy trì dịch vụ.

## 7. Resource Server dùng chuỗi ngẫu nhiên ra sao?

Chuỗi token được client đưa vào `Authorization: Bearer` khi gọi API. RS không phân tích cấu trúc để lấy scope hay chủ thể, mà gửi token đến endpoint introspection đáng tin cậy của AS.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant TS as Token Store

    C->>RS: GET /orders/123 + Bearer <opaque-token>
    RS->>AS: POST /introspect (RS tự xác thực)
    AS->>TS: HMAC(token) rồi tra cứu
    TS-->>AS: Trạng thái, scope, audience, expiry
    AS-->>RS: active=true + metadata cho phép
    RS->>RS: Kiểm audience, scope, expiry, quyền đơn hàng
    RS-->>C: 200 nếu đủ quyền; nếu không 401/403/404
```

Yêu cầu HTTP tới RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
Accept: application/json
```

Yêu cầu introspection do **RS** gửi (ví dụ; endpoint cụ thể do AS công bố và RS cấu hình):

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

`token_type_hint` chỉ là **gợi ý tùy chọn**; AS phải xử lý token dựa trên trạng thái thật. RFC 7662 yêu cầu bảo vệ introspection endpoint, xác thực bên gọi, giới hạn thông tin chia sẻ và sử dụng TLS. RS không được gửi token tới một địa chỉ introspection do client cung cấp.

Khi token đang active và RS được xem metadata, AS có thể trả:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "token_type": "Bearer",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "iat": 1893492000,
  "exp": 1893492900
}
```

Khi token không hoạt động, không tồn tại hoặc RS không có quyền biết trạng thái, AS thường trả `{"active": false}` với HTTP `200` cho một yêu cầu introspection hợp lệ. **HTTP 200 của introspection không đồng nghĩa token còn hiệu lực.** `active` là trường bắt buộc; metadata khác tùy chọn trong RFC 7662, nên RS và AS phải thống nhất hợp đồng về các trường bắt buộc như `aud`, `scope`, `exp`, `iss` khi ứng dụng cần.

Một chuỗi có entropy 256 bit mà AS không tìm thấy trong token store **không có quyền truy cập**. Tính khó đoán là điều kiện để giảm nguy cơ giả mạo, không thay thế xác minh hiệu lực.

## 8. Scope, audience, expiry: quyền nằm ngoài chuỗi token

Reference token thường không mang quyền dưới dạng ký tự. AS quản lý metadata liên kết, RS đối chiếu metadata đó khi xử lý từng request:

| Thông tin | Ví dụ | Kiểm tra của RS |
| --- | --- | --- |
| **Issuer** | `https://auth.example.com` | Chỉ tin AS đã cấu hình, xác định issuer đúng hợp đồng |
| **Audience** | `https://api.example.com/orders` | Chỉ chấp nhận token dành cho API này |
| **Scope** | `orders:read` | Endpoint đọc cần scope đọc; ghi cần scope được cấp tương ứng |
| **Expiry** | `exp` Unix time | Không dùng token đã hết hạn, kể cả cache còn bản ghi cũ |
| **Client/subject** | `storefront-web`, `customer-42` | Áp dụng chính sách principal/ownership phù hợp |
| **Grant/revocation** | `revoked_at` hoặc trạng thái grant | AS trả inactive khi bị vô hiệu theo chính sách |
| **Sender binding** (nếu có) | Dữ liệu chứng chỉ mTLS/khóa DPoP | RS kiểm bằng chứng sở hữu khóa/chứng chỉ ở request hiện tại |

Ví dụ token vẫn `active: true`, có scope `orders:read`, nhưng `GET /payments/123` ở Payments API phải bị từ chối vì **sai audience**. Tương tự, `GET /orders/123` có thể bị từ chối dù đúng audience và scope nếu đơn thuộc khách hàng khác.

Đừng tạo quan hệ “token dài/ngắn hơn tương ứng quyền lớn/nhỏ hơn”, hoặc nhúng tenant ID vào suffix token rồi phân quyền bằng việc cắt chuỗi. Toàn bộ quyền phải đến từ **metadata được xác thực** và chính sách nghiệp vụ, không từ hình dạng chuỗi.

## 9. Bề mặt tấn công: đoán token, trùng token, đánh cắp token

Ba tình huống này khác nhau và cần biện pháp khác nhau.

### 9.1. Đoán một token hợp lệ

Kẻ tấn công thử nhiều chuỗi `Authorization: Bearer ...` với hy vọng trùng một token active. CSPRNG + không gian entropy đủ lớn là biện pháp chính chống dự đoán; AS/RS còn nên giới hạn request bất thường, theo dõi quét token và cấu hình phát hiện lạm dụng.

**Rate limit không thay thế entropy.** Một token được tạo từ timestamp và username vẫn có thể đoán được khi kẻ tấn công biết đầu vào. Ngược lại, một token 256 bit đủ ngẫu nhiên vẫn có thể bị lộ qua log và không cần đoán.

### 9.2. Hai token vô tình trùng nhau

Không gian 128–256 bit làm xác suất va chạm rất nhỏ, nhưng hệ thống phát hành vẫn phải **chặn trùng bằng unique constraint**. Nếu cùng lookup key được tạo cho hai lần cấp, không ghi đè metadata cũ và không trả token thứ hai khi bản ghi chưa lưu an toàn. Phát hành lại một giá trị mới sau khi phát hiện trùng hoặc thất bại theo chính sách.

### 9.3. Token bị đánh cắp

Ví dụ token xuất hiện trong:

- URL query string, access log, reverse proxy hoặc APM tracing.
- JavaScript bị XSS, extension độc hại hoặc memory dump.
- Ảnh chụp màn hình, báo cáo lỗi, lệnh `curl` lưu trong shell history.
- Kho token thô hoặc bản sao lưu bị lộ.

Khi kẻ tấn công có **toàn bộ bearer token**, entropy gần như không còn là rào cản. Vì vậy cần HTTPS, hạn chế nơi lưu, kiểm soát log, scope/audience tối thiểu, expiry hợp lý, khả năng thu hồi và cân nhắc **sender-constrained token** (mTLS hoặc DPoP) khi rủi ro phát lại cao.

### 9.4. Thời gian phản hồi và thông tin bên lề

Không để API tiết lộ token có tồn tại hay thuộc người dùng nào chỉ bằng lỗi chi tiết. Introspection thường phản hồi `active: false` cho token không hợp lệ, hết hạn, bị thu hồi hoặc không được bên hỏi biết. Hạn chế khác biệt phản hồi không cần thiết, rate limit lạm dụng, và không trả metadata khi token inactive.

Khi so sánh giá trị bí mật trực tiếp trong mã ứng dụng, có thể cần phương thức so sánh chống rò thời gian; tuy nhiên với mô hình **HMAC lookup key + truy vấn unique index**, điều quan trọng là bảo vệ kho dữ liệu, khóa lookup, endpoint introspection và các đường log. Không coi “constant-time comparison” là giải pháp thay thế thiết kế bảo mật toàn diện.

## 10. Thời hạn, thu hồi và độ mới của trạng thái

Chuỗi token đã phát hành là bất biến; trạng thái liên kết tại AS có thể đổi. Điều đó làm reference token phù hợp với chính sách **thu hồi trước khi hết hạn**, nhưng độ trễ phụ thuộc cache và mức nhất quán hạ tầng.

```text
10:00:00  AS cấp token T (exp=10:30).
10:01:00  RS introspect T -> active=true, cache 20 giây.
10:01:06  AS đánh dấu T revoked.
10:01:10  RS có thể vẫn dùng cache active=true.
10:01:20  Cache hết hạn, RS introspect -> active=false.
10:30:00  T đã quá exp bất kể giá trị chuỗi có thay đổi hay không.
```

Đây là một ví dụ về **cửa sổ thu hồi trễ**. Nếu yêu cầu sản phẩm là thu hồi trong tối đa 5 giây, cache 20 giây không có invalidation đáng tin cậy **không đáp ứng**. Khi thiết kế phải tính cả token store, các bản sao AS, cache nội bộ, RS/gateway cache và cơ chế lan truyền sự kiện.

Khi RS cache phản hồi introspection hợp lệ có `exp`, TTL có thể bị chặn bởi:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Không để TTL vượt thời gian sống còn lại của token; kiểm `exp` trên mỗi request kể cả cache hit. Không cache lỗi mạng hay HTTP `5xx` thành `active: true`; không dùng cache quá hạn để “cứu” outage nếu chính sách không cho phép.

**Chuỗi ngẫu nhiên không tự hết hạn.** Hết hạn được AS/RS xác định từ metadata và chính sách; token vẫn là cùng một chuỗi cho tới khi bị loại bỏ hoặc không còn được chấp nhận.

## 11. Khả năng chịu lỗi và điểm phụ thuộc của token ngẫu nhiên

Với mô hình reference token, RS thường cần AS/introspection hoặc cache còn hợp lệ. Nếu AS hoặc token store lỗi, không thể xác minh một token mới quan sát lần đầu. Khi đó hành vi an toàn là **fail closed**: không cấp quyền nếu không có bằng chứng tin cậy.

| Tình huống | Hành vi phù hợp | Vì sao |
| --- | --- | --- |
| Token không tồn tại hoặc AS trả `active: false` | `401 invalid_token` tại RS | Có kết quả xác minh token không hoạt động |
| Token active nhưng sai audience/expiry | RS từ chối, thường `401 invalid_token` | Token không hợp lệ để dùng tại API này |
| Token active, đúng audience nhưng thiếu scope | `403 insufficient_scope` | Token hợp lệ nhưng thiếu quyền |
| Token đúng scope nhưng sai owner/tenant | `403` hoặc `404` theo chính sách | Quyền trên tài nguyên là kiểm tra riêng |
| AS timeout / token store lỗi | Thường `503` hoặc lỗi hạ tầng phù hợp | Không biết token active hay không |
| AS trả `401` do credential introspection của RS sai | RS fail closed, báo lỗi vận hành phù hợp | Lỗi của kết nối RS–AS, không chứng minh token client sai |
| Cache còn hiệu lực và chính sách cho phép sử dụng | RS có thể dùng cache, vẫn kiểm expiry/quyền nghiệp vụ | Chỉ trong cửa sổ đã được thiết kế |

Để vận hành tốt, cần đặt timeout hữu hạn cho introspection, giới hạn retry, circuit breaker, AS/token store dự phòng, theo dõi latency p95/p99 và quan sát khoảng thời gian thực tế từ khi thu hồi tới lúc RS từ chối token. Mức độ dự phòng phải phù hợp với tải và SLA của API.

## 12. Nguyên tắc bảo vệ token trong các thành phần hệ thống

Một token ngẫu nhiên là bí mật xuyên suốt vòng đời. Kiểm soát không chỉ nằm trong AS.

| Nơi xử lý | Nguy cơ | Biện pháp |
| --- | --- | --- |
| **Authorization Server** | Cấp token dễ đoán, log token, store plaintext | CSPRNG, metadata đầy đủ, lưu lookup hash/HMAC, bảo vệ log/secret |
| **Client backend/BFF** | Rò token qua log, lỗi ứng dụng, lưu bền không an toàn | Chỉ giữ token nơi cần thiết, quản lý session phù hợp, che log |
| **SPA/mobile** | XSS, thiết bị bị chiếm, lưu token trong vùng không bảo vệ | Thiết kế lưu phù hợp môi trường, giảm phạm vi và TTL, bảo vệ ứng dụng |
| **Gateway/Resource Server** | Token lọt vào traces/header dump, sai cache key | Loại token khỏi log/metric, cache có kiểm soát, xác minh audience/scope |
| **Introspection endpoint** | Dò token và thông tin người dùng | Xác thực RS, phân quyền query, rate limit, chỉ trả dữ liệu cần thiết |
| **Observability/backup** | Bản sao credential còn tồn tại lâu sau khi token hết hạn | Redaction, encryption, retention, quyền truy cập tối thiểu |

Một quy tắc rất hiệu quả là **không hiển thị raw access token ngoài thời điểm nó phải được trao cho client hợp lệ**. Với dữ liệu theo dõi, dùng request ID ngẫu nhiên, internal token ID hoặc HMAC fingerprint không thể mang đi làm bearer credential.

Đừng đặt token trong query string, vì URL thường đi vào browser history, referrer, access log và các hệ thống phân tích. Ưu tiên truyền qua header `Authorization: Bearer` trên HTTPS theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750.html).

## 13. So sánh random opaque token với JWT

Hai loại có thể cùng là OAuth 2.0 access token, nhưng cách mang thông tin và cách xác minh khác nhau.

| Tiêu chí | Random opaque reference token | JWT access token tự xác minh |
| --- | --- | --- |
| Chuỗi client nhận | Secret handle ngẫu nhiên, không có cấu trúc claim đọc được | Cấu trúc header/payload/chữ ký hoặc dạng bảo vệ khác |
| Thông tin `sub`, `scope`, `aud`, `exp` | Thường lưu ở AS và cung cấp qua introspection | Thường nằm trong claim được AS ký |
| Kiểm hiệu lực | RS introspect hoặc cơ chế tra cứu đáng tin cậy; có thể cache | RS kiểm chữ ký và claim tại chỗ nếu có khóa tin cậy |
| Thu hồi trước hạn | AS đổi trạng thái; độ trễ theo cache và đồng bộ | Cần denylist/introspection hoặc cơ chế khác nếu không đợi `exp` |
| Metadata nhìn thấy từ chuỗi | Thường không bộc lộ danh tính/quyền | Payload JWT có chữ ký thông thường đọc được; chữ ký không phải mã hóa |
| Khả năng hoạt động khi AS outage | Phụ thuộc cache/hạ tầng xác minh | Có thể kiểm cục bộ nếu đã có khóa và không cần tra trạng thái bổ sung |
| Trọng tâm bảo vệ | Bí mật token, sinh ngẫu nhiên, tra cứu và state store | Chữ ký/thuật toán/khóa, claim, issuer/audience/time và thu hồi |

**JWT cũng có thể được introspect hoặc kiểm theo trạng thái; opaque cũng không bắt buộc phải được lưu dưới dạng một hàng database.** “Opaque = stateful, JWT = stateless” chỉ là cách nói về các mô hình triển khai thường gặp. Một chuỗi token ngẫu nhiên làm tốt vai trò handle khi hệ thống cần AS quản lý trạng thái tập trung, còn các mục tiêu độ trễ, đa vùng và khả năng thu hồi quyết định phần kiến trúc phía sau.

## 14. Ví dụ thiết kế: Orders API phát hành một tỷ token

Giả sử một nền tảng thương mại điện tử muốn dùng opaque access token cho:

```text
Issuer:             https://auth.example.com
Resource audience:  https://api.example.com/orders
Default scope:      orders:read
Token TTL:          15 phút
Token type:         Bearer
Token format:       Base64URL(CSPRNG(32 bytes))
Lookup storage:     HMAC-SHA256(token) -> metadata
```

AS thực hiện:

1. Xác thực client và grant phù hợp, quyết định scope/audience đúng chính sách.
2. Sinh 32 byte ngẫu nhiên bằng CSPRNG, mã hóa Base64URL thành chuỗi 43 ký tự; nếu có prefix công khai, tính riêng độ dài prefix.
3. Tính lookup key và **ghi atomically với unique constraint**. Không trả token cho client trước khi ghi thành công.
4. Gửi `access_token`, `token_type: "Bearer"`, `expires_in: 900` đến client qua HTTPS.
5. Khi Orders API introspect, AS tra lookup, kiểm token/grant còn active, trả metadata được phép; RS kiểm audience, scope, thời gian và owner của đơn hàng.
6. Khi token bị thu hồi, AS cập nhật trạng thái; cache được invalidation hoặc hết TTL theo giới hạn đã đặt.
7. Khi AS/token store lỗi, RS từ chối request không thể xác minh, hoặc dùng thông tin cache **còn hợp lệ** chỉ khi chính sách cho phép.

**Một tỷ token đã phát hành không có nghĩa một tỷ token đồng thời còn active.** Rủi ro đoán token thành công còn phụ thuộc số token hiện đang chấp nhận, TTL, số lần thử, và lộ credential từ các nguồn khác; còn xác suất va chạm khi sinh token phụ thuộc **tổng số token đã sinh trong không gian ngẫu nhiên được xét**. Hai bài toán này cần đánh giá riêng.

Với 32 byte ngẫu nhiên, không gian đủ rộng để xác suất va chạm và đoán trúng là cực nhỏ trong mô hình chọn đều. Dù vậy, hệ thống vẫn cần unique constraint, rate limit, giám sát, phân quyền, bảo vệ log và khả năng thu hồi: entropy cao không tự sửa lỗi vận hành hoặc lỗi cấp quyền.

## 15. Các lỗi triển khai thường gặp

### Dùng giá trị có thể đoán được

```javascript
// Sai: Math.random không phải CSPRNG phù hợp để sinh bearer token.
const token = String(Math.random());

// Sai: timestamp + số thứ tự có thể bị suy luận.
const token2 = userId + "-" + Date.now() + "-" + nextSequence;

// Sai: băm nguồn yếu không tạo entropy mới.
const token3 = sha256(userId + ":" + Date.now());
```

### Cắt ngắn token vì muốn dễ lưu

Nếu dùng `randomBytes(32)` rồi cắt Base64URL xuống 8 hoặc 12 ký tự, **entropy thực tế của phần giữ lại giảm mạnh**. Không thể nói token còn 256 bit chỉ vì ban đầu được tạo từ 32 byte. Cần lưu đầy đủ độ dài theo thiết kế và đặt giới hạn dữ liệu ở API/store tương thích.

### Tưởng rằng Base64URL che được dữ liệu bí mật

Một chuỗi Base64URL có thể được decode dễ dàng. Nếu nội dung đầu vào là `userId:scope:timestamp`, mã hóa Base64URL không biến nó thành opaque secret khó đoán. Nguồn byte phải ngẫu nhiên bằng CSPRNG.

### Dùng token trực tiếp làm khóa log hoặc metric

Log nguyên token để debug introspection khiến credential xuất hiện ở nhiều hệ thống. Khi cần tương quan, dùng internal token ID, request ID hoặc fingerprint HMAC được bảo vệ; bảo đảm chúng không thể dùng làm bearer token.

### Gắn mọi logic vào prefix token

Prefix `at_` chỉ hỗ trợ nhận diện. Nó không xác minh issuer, subject, audience, scope, hạn hay trạng thái thu hồi; không cho phép request chỉ vì token có prefix đúng.

### Thay khóa lookup mà không xử lý token cũ

Nếu chuyển sang HMAC key mới và không có kế hoạch chuyển tiếp, AS không tra được token cũ còn hạn. Cần chiến lược key version/dual-read có giới hạn, hoặc chủ động thu hồi với thông báo/tác động đã được tính toán.

### Dùng entropy cao để bỏ qua authorization

Token ngẫu nhiên có thể rất khó đoán mà vẫn bị cấp sai `aud`, `scope`, TTL quá dài hoặc được RS chấp nhận ở tenant không đúng. An toàn đòi hỏi **sinh token, quản lý trạng thái và phân quyền** cùng đúng.

## 16. Checklist triển khai random opaque access token

### Sinh chuỗi

- [ ] Token được sinh **ở AS** bằng CSPRNG đáng tin cậy, không dùng `Math.random`, timestamp hay sequence.
- [ ] Kích thước entropy được ghi rõ trong thiết kế; ví dụ 32 byte/256 bit là lựa chọn có dư địa lớn.
- [ ] Biểu diễn bằng codec an toàn cho HTTP, thường Base64URL không padding; tính đúng độ dài.
- [ ] Không cắt ngắn chuỗi hoặc thêm dữ liệu có thể đoán làm phần thay cho entropy.
- [ ] Lưu bằng unique constraint; khi va chạm không ghi đè bản ghi cũ.

### Lưu trữ, vận chuyển và tra cứu

- [ ] Chỉ phản hồi token sau khi metadata/state được lưu thành công.
- [ ] Cân nhắc lookup hash/HMAC; bảo vệ HMAC key và kế hoạch rotation.
- [ ] Không để raw access/refresh token trong log, URL, telemetry hoặc backup không cần thiết.
- [ ] Client trình token qua `Authorization: Bearer` trên HTTPS, đến đúng Resource Server.
- [ ] Introspection endpoint xác thực RS và chỉ trả metadata cần thiết.

### Quyền truy cập và vòng đời

- [ ] AS quản lý scope, audience, thời gian sống và trạng thái thu hồi độc lập với hình dạng token.
- [ ] RS kiểm `active`, issuer/audience, expiry, scope và quyền nghiệp vụ cho request.
- [ ] Cache introspection có TTL hữu hạn, không vượt expiry; đo giới hạn độ trễ thu hồi.
- [ ] Lỗi mạng/AS không trở thành quyền truy cập; chỉ dùng cache còn hiệu lực khi chính sách cho phép.
- [ ] Có giám sát dò token, rate limit, audit không ghi credential và kiểm thử các trường hợp thu hồi.

## 17. Tự kiểm tra hiểu biết

**Câu 1.** Một token dài 64 ký tự được tạo bằng `SHA256(username + timestamp)` có 256 bit entropy không?

**Trả lời:** Không. Độ dài hash không làm tăng entropy của đầu vào có thể đoán được. Cần sinh giá trị bằng CSPRNG từ nguồn entropy đủ mạnh.

**Câu 2.** Vì sao 32 byte ngẫu nhiên biểu diễn Base64URL không padding có 43 ký tự?

**Trả lời:** Base64 mã hóa 6 bit trên mỗi ký tự; 256 bit cần `ceil(256/6)=43` ký tự. Ký tự cuối chỉ dùng một phần bit, nên entropy vẫn là 256 bit.

**Câu 3.** AS đã dùng 256 bit entropy rồi, có cần unique constraint khi ghi token không?

**Trả lời:** Có. Xác suất va chạm cực nhỏ nhưng không bằng 0; unique constraint phòng ghi đè và làm rõ xử lý khi có sự kiện trùng.

**Câu 4.** Token không thể đọc nội dung và có entropy cao. Nếu nó bị in vào access log, còn an toàn không?

**Trả lời:** Không. Kẻ tấn công lấy được toàn bộ bearer token có thể thử dùng trực tiếp. Cần xóa/giới hạn log, thu hồi khi cần và bổ sung phòng chống phát lại theo threat model.

**Câu 5.** Resource Server có thể cho phép request chỉ vì token dài đúng 43 ký tự và có prefix `at_` không?

**Trả lời:** Không. Cần nguồn xác minh đáng tin cậy, `active: true`, audience, scope, thời hạn, ràng buộc sender nếu có, và quyền nghiệp vụ.

**Câu 6.** Vì sao thay HMAC lookup secret đột ngột có thể gây lỗi introspection?

**Trả lời:** AS tính lookup key khác trước nên không tìm thấy bản ghi token còn hiệu lực. Cần kế hoạch luân chuyển có hỗ trợ khóa cũ hoặc chuyển đổi dữ liệu an toàn.

**Câu 7.** Token bị AS thu hồi nhưng RS vẫn cache kết quả `active: true` 30 giây. Việc dùng chuỗi ngẫu nhiên có bảo đảm thu hồi ngay không?

**Trả lời:** Không. Độ mới trạng thái phụ thuộc cache, hạ tầng và invalidation; token ngẫu nhiên không tự truyền sự kiện thu hồi.

**Câu 8.** Một hệ thống phát hành rất nhiều token có nên chỉ dùng 8 byte ngẫu nhiên để tiết kiệm dung lượng không?

**Trả lời:** Không nên. Với 64 bit, xác suất va chạm tăng nhanh khi số lượng phát hành lớn và không gian đoán cũng nhỏ hơn. Dùng kích thước entropy được đánh giá theo tải/threat model, thường lớn hơn đáng kể.

## 18. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): access token, Authorization Server, Resource Server, scope và quản lý token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): cách sử dụng bearer token, bảo vệ credential và thông báo lỗi.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): cách RS hỏi AS về hiệu lực và metadata của token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token trước khi hết hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): giới hạn token cho tài nguyên/audience cụ thể.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): các thực hành bảo mật OAuth hiện đại.
- [RFC 4086 — Randomness Requirements for Security](https://www.rfc-editor.org/rfc/rfc4086.html): nguyên tắc entropy và ngẫu nhiên trong ứng dụng mật mã.
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final): khái niệm về bộ sinh bit ngẫu nhiên dùng trong mật mã.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): giảm rủi ro token bị đánh cắp và phát lại nhờ ràng buộc sender.

> **Ghi nhớ:** Chuỗi opaque access token ngẫu nhiên là **một bí mật khó đoán, dùng làm handle đến trạng thái cấp quyền do AS kiểm soát**. CSPRNG và đủ entropy bảo vệ khỏi đoán/trùng token; Base64URL chỉ giúp biểu diễn an toàn; lookup hash/HMAC giảm nguy cơ khi lộ token store. Khả năng sử dụng thực tế vẫn do `active`, scope, audience, expiry, thu hồi và phân quyền của Resource Server quyết định.
