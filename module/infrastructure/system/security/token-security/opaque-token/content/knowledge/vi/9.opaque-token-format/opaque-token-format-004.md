# Character set của opaque access token

Trong chương **Định dạng opaque token** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích **character set** (tập ký tự) của opaque access token trong OAuth 2.0: chuỗi token có thể chứa ký tự gì, vì sao nhiều hệ thống chọn **Base64url**, cách biểu diễn token nhất quán qua HTTP header, JSON và biểu mẫu URL-encoded, và những sai sót khi parser hoặc hệ thống lưu trữ tự thay đổi chuỗi token.

Bài học tập trung vào một điểm thường gây nhầm lẫn: **opaque token không có cấu trúc claims bắt buộc để client hay Resource Server tự đọc, nhưng chuỗi dùng làm bearer token vẫn phải tuân theo quy tắc cú pháp của cách truyền nó qua HTTP**. Character set, độ dài và cách mã hóa ảnh hưởng khả năng tương thích; **entropy, khả năng bảo vệ bí mật, xác minh hiệu lực và phân quyền** mới quyết định phần lớn tính an toàn.

Sau khi học, bạn có thể:

- Phân biệt “opaque” với “chuỗi ký tự tùy ý”.
- Nhận diện cú pháp `b64token` theo RFC 6750 và tập ký tự Base64url.
- Sinh token bằng CSPRNG rồi mã hóa thành ASCII an toàn, giữ nguyên entropy.
- Truyền và nhận token qua `Authorization: Bearer` hoặc introspection form mà không làm thay đổi giá trị token.
- Thiết kế kiểm thử các lỗi chữ hoa/thường, padding, URL encoding, Unicode và chuẩn hóa sai.

## 1. “Character set” nghĩa là gì trong bối cảnh opaque token?

**Character set** là tập ký tự được phép xuất hiện trong **dạng chuỗi truyền đi** của access token. Nó không đồng nhất với dữ liệu nhị phân ngẫu nhiên được dùng để tạo token.

Ví dụ, Authorization Server (AS) có thể bắt đầu từ 32 byte ngẫu nhiên mật mã. Sau đó AS mã hóa các byte thành chuỗi Base64url gồm chữ cái Latin, chữ số, dấu `-` và `_`. OAuth client nhận chuỗi, và khi gọi API thì đặt nguyên chuỗi ấy vào header Bearer.

```text
32 byte bí mật do CSPRNG sinh ra
          |
          v
Mã hóa Base64url không padding
          |
          v
Chuỗi ASCII có thể vận chuyển trong HTTP
          |
          v
OAuth client lưu và gửi nguyên giá trị
          |
          v
Resource Server chuyển token đến AS để introspect
```

Opaque chỉ ra rằng **ngữ nghĩa và cấu trúc nội bộ của token không phải hợp đồng để client hay RS tự diễn giải**. Nó không hàm ý token bắt buộc là một chuỗi nhị phân, một định dạng cố định hay một dãy ký tự có độ dài chuẩn hóa duy nhất.

Một opaque token có thể mang prefix để AS nhận diện phiên bản/kho lưu trữ, nhưng prefix đó không phải bằng chứng danh tính hoặc quyền truy cập. Phần bí mật vẫn cần được sinh ngẫu nhiên đủ mạnh.

### Bốn khái niệm khác nhau

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Entropy** | Token khó đoán đến mức nào? | 32 byte CSPRNG tương ứng 256 bit entropy |
| **Encoding** | Biến byte thành chuỗi ra sao? | Base64url, hexadecimal |
| **Character set / syntax** | Chuỗi được phép chứa ký tự nào khi truyền? | ASCII theo cú pháp Bearer |
| **Token semantics** | Token dành cho ai, scope gì, còn hiệu lực không? | AS xác minh và trả metadata qua introspection |

**Một token dài và toàn ký tự hợp lệ vẫn có thể rất yếu** nếu được tạo từ số thứ tự, timestamp hoặc bộ sinh ngẫu nhiên không bảo mật. Ngược lại, token có entropy mạnh nhưng bị ứng dụng làm sai encoding có thể bị RS từ chối hoặc tra cứu nhầm.

## 2. OAuth 2.0 có bắt buộc một alphabet duy nhất cho opaque token không?

**Không có một alphabet “opaque token” bắt buộc riêng cho mọi cách dùng.** RFC 6749 mô tả access token như credential được cấp cho client và không buộc client phải biết cấu trúc nội bộ. Tuy nhiên, khi access token được dùng theo **OAuth 2.0 Bearer Token Usage**, RFC 6750 xác định cú pháp token để dùng trong HTTP Authorization header.

Theo **RFC 6750, mục 2.1**, giá trị bearer token dùng cú pháp ABNF:

```abnf
b64token = 1*( ALPHA / DIGIT /
               "-" / "." / "_" / "~" / "+" / "/" ) *"="
credentials = "Bearer" 1*SP b64token
```

Ý nghĩa:

- `ALPHA` gồm chữ cái ASCII `A–Z` và `a–z`; `DIGIT` gồm `0–9`.
- Các ký tự bổ sung có thể xuất hiện trong phần thân là `-`, `.`, `_`, `~`, `+` và `/`.
- Nếu có các dấu `=`, chúng chỉ được xuất hiện **ở cuối** theo phần `*"="` của grammar.
- Trước token có authentication scheme `Bearer` và ít nhất một dấu cách.
- Tên scheme HTTP authentication **không phân biệt chữ hoa/thường**; **giá trị token phân biệt chữ hoa/thường** và phải được giữ nguyên.

**Tên `b64token` không có nghĩa RS phải Base64-decode nội dung token.** Nó là quy tắc *cú pháp* cho một credential trong bearer scheme. AS có thể cấp opaque token có ký tự `.` hoặc `~`, dù chuỗi ấy không phải dữ liệu Base64 chuẩn. RS không nên tự suy định dạng từ tên grammar.

Một số ví dụ **chỉ xét cú pháp**, không phải token hợp lệ đã được AS phát hành:

| Giá trị token | Phù hợp phần ký tự của `b64token`? | Ghi chú |
| --- | --- | --- |
| `aBc123_-` | Có | Chữ, số và ký tự URL-safe |
| `Ab+1/_==` | Có | `+`, `/` và dấu `=` ở cuối được phép |
| `a.b.c` | Có | Dấu chấm hợp lệ; không thể từ đó kết luận token là JWT |
| `a~b-9` | Có | Dấu `~` hợp lệ |
| `a=b` | Không | Dấu `=` nằm giữa chuỗi |
| `ab cd` | Không | Có khoảng trắng bên trong token |
| `café` | Không | Ký tự `é` không thuộc alphabet Bearer này |
| `ab%2Fcd` | Không | Dấu `%` là ký tự URL-encoding, không thuộc `b64token` |

Cú pháp hợp lệ **không chứng minh** AS đã phát hành token đó. Chỉ AS hoặc cơ chế xác minh tin cậy mới có thể xác nhận trạng thái hiệu lực.

## 3. Vì sao Base64url không padding thường được ưu tiên?

Một cách phát hành thông dụng là sinh **byte ngẫu nhiên** và mã hóa thành **Base64url không padding**. Alphabet Base64url là:

```text
ABCDEFGHIJKLMNOPQRSTUVWXYZ
abcdefghijklmnopqrstuvwxyz
0123456789-_
```

Nó dùng đúng 64 ký tự: chữ cái Latin hoa/thường, chữ số, `-` và `_`. So với Base64 truyền thống:

| Đặc điểm | Base64 truyền thống | Base64url |
| --- | --- | --- |
| Ký tự giá trị 62 | `+` | `-` |
| Ký tự giá trị 63 | `/` | `_` |
| Padding | Thường có `=` ở cuối | Có thể có, nhưng token thường bỏ padding |
| Phù hợp dạng bearer theo RFC 6750 | Có, nếu chuỗi đáp ứng grammar | Có |
| Dùng trong `application/x-www-form-urlencoded` | `+` phải được percent-encode để tránh hiểu thành dấu cách | Ít gặp ký tự cần escape hơn |
| Dùng trong URL path | `/` có thể bị hiểu là dấu phân cách đường dẫn | Ít vướng cú pháp path hơn, nhưng **không nên truyền bearer token trong URL** |

Base64url **không phải thuật toán mã hóa bảo mật hay encryption**. Bất kỳ ai có chuỗi đều có thể Base64url-decode thành byte gốc. Tính bí mật đến từ **khả năng không đoán được token**, TLS và cách bảo vệ credential.

### Ví dụ mã hóa byte thành chuỗi

```text
Dữ liệu đầu vào: 32 byte CSPRNG
Encoding:        Base64url không padding
Kết quả:         43 ký tự ASCII
Entropy:         vẫn là 256 bit nếu 32 byte ban đầu ngẫu nhiên đều
```

Ví dụ minh họa một chuỗi Base64url dài 43 ký tự:

```text
8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA
```

Đây là **chuỗi minh họa**, không dùng làm token thật. Từ 32 byte ngẫu nhiên, Base64url không padding tạo 43 ký tự; ký tự cuối chỉ mang phần bit còn lại của nhóm byte, nên không được tính máy móc `43 × 6 = 258 bit` để kết luận token có 258 bit entropy.

### So sánh cách biểu diễn 32 byte ngẫu nhiên

| Encoding | Số ký tự điển hình | Đặc điểm |
| --- | ---: | --- |
| Base64url không padding | 43 | Ngắn, alphabet thân thiện với HTTP và nhiều lớp xử lý |
| Base64 truyền thống có padding | 44 | Dùng `+`, `/` và `=`; cần escape đúng khi gửi dưới dạng form |
| Hexadecimal | 64 | Dễ quan sát, chỉ dùng ký tự `0–9a–f` nhưng dài hơn |

Cùng 32 byte ngẫu nhiên, **encoding không làm tăng hoặc giảm entropy gốc** nếu mã hóa đúng, không làm mất thông tin. Lựa chọn thường dựa vào độ dài, tương thích và khả năng tránh lỗi xử lý chuỗi.

## 4. Độ dài chuỗi và mức an toàn không phải một điều

Giả sử AS sinh token như sau:

```text
token = "user-" + client_id + "-" + current_timestamp
```

Token này có thể dài, chỉ chứa ký tự hợp lệ, nhưng người ngoài có thể **dự đoán** phần lớn hoặc toàn bộ. Đây là lựa chọn không an toàn cho bearer token.

Một AS nên dùng **cryptographically secure pseudorandom number generator (CSPRNG)** để sinh dữ liệu bí mật. Ví dụ 16 byte (128 bit) và 32 byte (256 bit) đều có thể cho ra chuỗi hợp lệ; 32 byte là một lựa chọn mạnh, dễ triển khai và thường được dùng cho token mới.

| Nguồn token | Độ dài mã hóa Base64url không padding | Entropy khi nguồn ngẫu nhiên đều |
| --- | ---: | ---: |
| 16 byte CSPRNG | 22 ký tự | 128 bit |
| 24 byte CSPRNG | 32 ký tự | 192 bit |
| 32 byte CSPRNG | 43 ký tự | 256 bit |

**Không có độ dài cố định 43 ký tự do OAuth bắt buộc.** Đó là hệ quả của cách thiết kế chọn 32 byte CSPRNG + Base64url không padding. AS khác có thể dùng độ dài khác, prefix hoặc định dạng tham chiếu riêng.

Một số lưu ý:

1. Tránh `Math.random()`, bộ sinh số giả ngẫu nhiên thông thường hoặc thuật toán dễ dự đoán.
2. Không dùng ID tuần tự, timestamp hay email/hash email làm phần bí mật chính.
3. Nếu tự chọn ký tự ngẫu nhiên từ một alphabet, tránh thao tác modulo gây **phân bố lệch** khi kích thước nguồn không chia hết cho kích thước alphabet. Sinh byte CSPRNG rồi dùng Base64url đơn giản và ít sai hơn.
4. Không cắt ngắn chuỗi sau encoding tùy tiện; việc cắt giảm số bit bảo mật hữu dụng.
5. Nếu có prefix như `ot_` hoặc `v2_`, chỉ dùng làm gợi ý định tuyến/phiên bản nội bộ; phần bí mật phía sau vẫn phải đủ entropy. RS không tin prefix là bằng chứng token hợp lệ.

## 5. Ví dụ sinh opaque token bằng CSPRNG

Ví dụ TypeScript trên Node.js, dùng thư viện crypto chuẩn để tạo token và khóa tra cứu một chiều.

```typescript
import { randomBytes, createHmac } from "node:crypto";

type IssuedSecret = {
  rawToken: string;
  lookupId: string;
};

// lookupKey là khóa bí mật lấy từ hệ thống quản lý secret.
// Việc cấp quyền, lưu DB và gửi response được thực hiện ở lớp khác.
function generateOpaqueToken(lookupKey: Buffer): IssuedSecret {
  if (lookupKey.length < 32) {
    throw new Error("HMAC lookup key không đủ độ dài");
  }

  const rawToken = randomBytes(32).toString("base64url");
  const lookupId = createHmac("sha256", lookupKey)
    .update(rawToken, "ascii")
    .digest("hex");

  return { rawToken, lookupId };
}
```

Khi triển khai đầy đủ, AS có thể:

1. Xác thực OAuth grant và client theo chính sách, xác định scope/audience/thời hạn.
2. Sinh `rawToken` bằng CSPRNG rồi tính `lookupId`.
3. Ghi `lookupId` cùng metadata như `client_id`, `scope`, `audience`, `expires_at` và trạng thái thu hồi vào token store.
4. Chỉ trả `rawToken` cho OAuth client qua token response bảo mật **sau khi bản ghi có thể xác minh** theo hợp đồng nhất quán của hệ thống.
5. Khi RS gọi introspection, AS tính lại `lookupId` từ chuỗi token đã nhận và tra cứu bản ghi.

**HMAC không phải là yêu cầu bắt buộc của OAuth**; nó là một cách hạn chế việc lưu raw bearer token trong kho. Khóa HMAC phải được bảo vệ, đồng bộ trên những instance AS cần tra cứu và có kế hoạch rotation. Việc xuất `rawToken` từ hàm **không có nghĩa** được phép ghi raw token ra console hoặc log.

### Tính ổn định của việc so sánh token

Vì token mang tính chất credential bí mật, hệ thống không được tự động:

- Chuyển token sang chữ thường hoặc chữ hoa.
- Bỏ mọi khoảng trắng bên trong token.
- Unicode-normalize token rồi dùng chuỗi đã biến đổi để tra cứu.
- Thay `+` bằng dấu cách hoặc `/` bằng `_` một cách tùy ý.
- Bỏ `=` ở cuối nếu đó là một phần token thực sự AS đã phát hành, trừ khi AS quy định rõ canonical form ngay từ đầu.

Ví dụ `AbC123` và `abc123` là **hai giá trị khác nhau**, dù authentication scheme `Bearer` của HTTP không phân biệt hoa/thường. Nếu biến đổi chuỗi trước tra cứu, hệ thống có thể từ chối nhầm hoặc tạo các giá trị tương đương không mong muốn.

## 6. Truyền token trong HTTP Authorization header

Client gửi access token đến Resource Server (RS):

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.example.test
Authorization: Bearer 8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA
Accept: application/json
```

RS cần phân biệt:

- Phần **scheme** là `Bearer`: HTTP authentication scheme có thể được viết khác hoa/thường, ví dụ `bearer`.
- Phần **credential value** là opaque token: cần giữ nguyên từng ký tự, phân biệt hoa/thường.
- Dấu cách nằm giữa scheme và credential là **cú pháp header**, không phải một phần của token.
- Bản thân token không chứa dấu cách, tab, newline hoặc ký tự điều khiển theo grammar `b64token`.

### Không thêm dấu nháy hoặc tự URL-decode token trong header

Hai trường hợp khác nhau:

```http
# Ví dụ hợp lệ về cấu trúc
Authorization: Bearer Ab+1/_==

# Ví dụ không đúng cú pháp bearer token theo RFC 6750
Authorization: Bearer "Ab+1/_=="
```

Dấu nháy kép **không thuộc tập ký tự `b64token`**. Tương tự, RS không được tự chuyển một chuỗi dạng `Ab%2B1%2F_%3D%3D` trong Authorization header thành giá trị khác. Ký tự `%` không được phép trong `b64token`; URL encoding chỉ có ý nghĩa ở một **ngữ cảnh truyền khác** có quy tắc percent decoding.

### Unicode và ký tự vô hình

Các ví dụ sau không thuộc cú pháp bearer token ở header:

```text
Bearer café               # chữ é không thuộc ALPHA ASCII
Bearer abc def            # dấu cách trong token
Bearer abc<TAB>def        # tab nằm giữa token
Bearer abc<NEWLINE>def    # newline, nguy cơ header injection
Bearer abc\u200Bdef       # zero-width space trong token
```

Dòng cuối biểu diễn chuỗi có ký tự Unicode U+200B theo cách minh họa; **đừng coi dãy sáu ký tự `\u200B` trong HTTP là một phép escape cần tự giải mã**.

Phần mềm nên **từ chối token không đúng cú pháp**, thay vì cố “sửa” token bằng cách trim tùy tiện, bỏ ký tự vô hình hoặc chuẩn hóa Unicode.

## 7. Parser Bearer: kiểm tra cú pháp mà không tự đoán nội dung

Một parser có thể kiểm tra hình thức credential trước khi đưa nó tới introspection. Ví dụ TypeScript:

```typescript
const bearerCredentialPattern =
  /^[Bb][Ee][Aa][Rr][Ee][Rr] +([A-Za-z0-9._~+\/-]+={0,})$/;

function parseBearerAuthorization(
  authorization: string | undefined
): string | null {
  if (authorization === undefined) return null;

  const match = bearerCredentialPattern.exec(authorization);
  if (!match) return null;

  // Giữ nguyên chính xác giá trị đã nhận; không lower-case,
  // Base64-decode, URL-decode hay Unicode-normalize token.
  return match[1];
}
```

Biểu thức trên kiểm tra tập ký tự tương ứng `b64token`. Phần `[Bb][Ee][Aa][Rr][Ee][Rr]` cho phép scheme `Bearer` khác chữ hoa/thường, trong khi phần token vẫn được kiểm tra theo ASCII và **không bị biến đổi**.

Đây là **ví dụ cục bộ về parser**, chưa xử lý mọi trường hợp bảo mật HTTP:

- Phải từ chối **header Authorization trùng lặp hoặc mâu thuẫn** ở lớp web server/framework trước khi chúng bị gộp thành một chuỗi khó phân biệt.
- Cần giới hạn kích thước header/token, xử lý HTTP whitespace theo hợp đồng hạ tầng và không chấp nhận nhiều phương thức truyền bearer cùng lúc.
- Việc token **đúng cú pháp** không chứng minh `active: true`. RS vẫn phải introspect với AS tin cậy.
- AS và RS nên thống nhất profile token phát hành. Nếu AS cố tình dùng tập ký tự hẹp hơn Base64url không padding, RS có thể áp dụng chính sách tương ứng khi biết chắc hợp đồng, nhưng **không được làm biến đổi token để “ép” thành dạng hẹp ấy**.

### Không dùng dấu chấm để đoán JWT

Một chuỗi `part1.part2.part3` có dấu chấm có thể phù hợp cú pháp Bearer. Dấu chấm **không đảm bảo** đây là JWT, và một opaque token có thể trông giống JWT mà không chứa claims đáng tin cậy.

RS phải áp dụng **cơ chế xác minh đã cấu hình**. Nếu AS cấp opaque token, RS introspect; không tự tách ba đoạn và đọc nội dung như một JWT. Nếu API chấp nhận JWT access token theo profile riêng, RS phải kiểm chứng chữ ký và claims theo hợp đồng, bao gồm issuer, audience, expiry và thuật toán.

## 8. Tập ký tự trong JSON token response

Khi AS cấp token qua OAuth token endpoint, response thường là JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "8dTSeWzjDHsX5p4WkcTu63naF0Fr7hGucAVBJH9mKRA",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
```

Ở đây, access token là **giá trị JSON string**. Base64url dùng ký tự ASCII không cần JSON escape đặc biệt nên giảm rủi ro lỗi khi serialize hoặc deserialize.

Client cần dùng giá trị sau khi JSON parser giải mã chuỗi **đúng một lần**, không tự can thiệp vào case hoặc biến token thành URL. Nếu AS chọn một token format hợp lệ khác trong JSON nhưng không tương thích với cách RS dự kiến nhận ở HTTP Bearer header, toàn bộ integration có thể gặp lỗi. Vì vậy **định dạng phát hành và phương thức truyền phải được thiết kế cùng nhau**.

Đừng nhầm:

- `scope` là metadata được AS cấp theo quyền; không phải một phần mà client được phép tự chèn vào opaque token.
- `expires_in` là thời gian sống token; không có ý nghĩa cú pháp trong chuỗi token.
- `token_type=Bearer` xác định cách sử dụng credential; nó không yêu cầu token phải là JWT hay chứa claims.

Nếu response có refresh token, đó là **credential khác**, có quy tắc bảo vệ và vòng đời riêng. Không tự giả định mọi refresh token sẽ có cùng character set/profile nội bộ với access token.

## 9. Truyền token qua `application/x-www-form-urlencoded` khi introspect

Khác với Authorization header, **RFC 7662 token introspection** nhận tham số `token` ở request body dạng `application/x-www-form-urlencoded`. Ở đây quy tắc **percent encoding** có ý nghĩa.

Ví dụ giả sử token gốc được phát hành là:

```text
Ab+1/_==
```

Token trên chỉ minh họa **ký tự** và có entropy rất thấp, không được dùng làm credential thật.

Khi RS gửi token tới AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token
```

Trong form body:

- Ký tự `+` phải được biểu diễn thành `%2B` nếu muốn giữ nguyên dấu cộng; nếu gửi `+` trần, parser form có thể diễn giải thành dấu cách.
- Ký tự `/` có thể được percent-encode thành `%2F`.
- Dấu `=` thuộc **giá trị token** được mã hóa thành `%3D` để tránh lỗi do xử lý delimiter trong ứng dụng.
- AS dùng form decoder chuẩn để khôi phục **chính xác** chuỗi `Ab+1/_==`, sau đó mới tra cứu token.

Ví dụ TypeScript:

```typescript
const opaqueToken = "Ab+1/_=="; // Chỉ minh họa cú pháp

const body = new URLSearchParams({
  token: opaqueToken,
  token_type_hint: "access_token",
});

const encoded = body.toString();
// "token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token"
```

**Không tự nối chuỗi `"token=" + token`** nếu token có thể chứa `+`, `&` hoặc ký tự đặc biệt khác của dữ liệu form. Hãy dùng một thư viện encode form chuẩn. Trong ví dụ RFC 6750, `&` không thuộc cú pháp bearer token, nhưng quy tắc không tự nối dữ liệu vào form vẫn có giá trị chung.

Khi AS nhận introspection request, parser form đã decode tham số. Nếu ứng dụng lại chạy `decodeURIComponent` hoặc chuyển `+` thành dấu cách lần nữa, token có thể bị thay đổi. **Chỉ decode đúng một lần theo ngữ cảnh truyền nhận.**

### Vì sao Base64url thuận tiện ở đây?

Base64url không padding chỉ gồm chữ, số, `-` và `_`, nên thường không gây nhầm dấu `+` với khoảng trắng. Tuy nhiên, **vẫn phải gửi qua form encoder chuẩn**; lựa chọn alphabet thuận tiện không thay thế việc xử lý dữ liệu theo Content-Type.

## 10. Đối chiếu “token gốc” qua nhiều lớp hệ thống

Cùng một token có thể đi qua:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant C as OAuth Client
    participant GW as API Gateway
    participant RS as Resource Server
    participant I as AS Introspection Endpoint

    AS-->>C: access_token trong JSON response
    C->>GW: Authorization: Bearer <token gốc>
    GW->>RS: Chuyển đúng credential sau kiểm tra gateway
    RS->>RS: Parse Bearer, không sửa token
    RS->>I: Form-encode token để introspect
    I->>I: Form-decode một lần, tra trạng thái token
    I-->>RS: active + metadata được phép
    RS->>RS: Kiểm tra audience, scope, quyền tài nguyên
```

Các lớp như reverse proxy, API gateway, service mesh, HTTP client và token store phải thống nhất **chính xác token được so sánh**. Những phép biến đổi vô ý thường gây lỗi khó truy tìm:

| Lớp xử lý | Lỗi thường gặp | Hậu quả |
| --- | --- | --- |
| Client | Lowercase hoặc trim token | Token không còn trùng giá trị AS phát hành |
| Reverse proxy | Gộp/trộn header Authorization | RS nhận credential mơ hồ hoặc sai |
| Framework | Bóc dấu nháy hoặc decode không đúng ngữ cảnh | Sai token, đôi khi tạo khác biệt giữa các lớp |
| Form encoder | Gửi `+` như ký tự thô | AS có thể nhận dấu cách |
| Introspection handler | Decode percent hai lần | Token bị biến đổi hoặc gây lỗi parser |
| Database | So sánh theo collation không phân biệt case | Không bảo đảm so khớp đúng credential |
| Cache | Dùng raw token làm key hiển thị | Credential có thể bị lộ trong log/metric/monitoring |
| Monitoring | Ghi toàn bộ Authorization header | Token bị sao chép và sử dụng lại |

### Lưu token trong database: so khớp theo byte

Nếu AS trực tiếp lưu chuỗi token, cần dùng phép so sánh phù hợp để giữ **exact match**, tránh collation không phân biệt chữ hoa/thường hoặc cơ chế tự trim khoảng trắng.

Một cách khác là tính **HMAC của token gốc** rồi lưu khóa tra cứu dưới dạng bytes hoặc hex, theo thiết kế có quản lý khóa. Cách này giúp kiểm soát phép so khớp và giảm nguy cơ raw token bị lộ khi truy cập kho.

RS cũng có thể dùng `HMAC(cache_secret, token)` để tạo cache key cho kết quả introspection, thay vì đặt bearer token trực tiếp vào Redis key hoặc metric. Cache key nên ràng buộc thêm issuer/AS, Resource Server và ngữ cảnh chính sách phù hợp.

## 11. Character set và an toàn bảo mật: phân biệt đúng

### 11.1. Alphabet an toàn không bảo đảm token an toàn

Hai token:

```text
A: 0000000000000000000000000000000000000000000
B: <43 ký tự Base64url từ 32 byte CSPRNG>
```

Cả hai có thể đúng cú pháp Base64url và cùng độ dài; token A có thể dự đoán ngay, token B khó đoán nếu CSPRNG và quy trình cấp phát được thực hiện đúng.

Không dùng những tiêu chí như “token dài hơn 32 ký tự”, “có ký tự đặc biệt”, “trông giống JWT” để thay thế kiểm tra entropy hoặc nguồn sinh token.

### 11.2. Base64url không giấu nội dung

Nếu AS đặt thông tin có thể đọc được vào chuỗi rồi chỉ Base64url-encode:

```text
"sub=user123;scope=admin"
          |
          v
Base64url encode
```

thì người nhận có thể decode ra nội dung. **Encoding không phải encryption, cũng không phải chữ ký**. Nếu dùng chuỗi tự chứa, cần áp dụng cơ chế bảo vệ mật mã thích hợp theo định dạng token (ví dụ JWT có chữ ký được kiểm chứng).

Một opaque token tham chiếu được sinh ngẫu nhiên thường không cần mang trực tiếp scope, subject hay audience. Các metadata ấy ở AS và được cung cấp cho RS qua cơ chế xác minh như introspection.

### 11.3. Bearer token vẫn là credential nhạy cảm

Dù token chỉ dùng những ký tự “an toàn với URL”, nó vẫn là **bearer credential**. Nếu bị lộ qua log, URL, screenshot, clipboard hoặc browser extension, kẻ tấn công có thể thử dùng token trong thời hạn hiệu lực.

Vì vậy:

- Không truyền bearer token trong query parameter chỉ vì Base64url “không cần escape”.
- Dùng HTTPS và kiểm soát trust boundary giữa client, gateway, RS và AS.
- Đặt TTL, scope và audience tối thiểu theo rủi ro.
- Bảo vệ cache/backup và hạn chế truy cập log.
- Xem xét sender-constrained token như mTLS-bound access token hoặc DPoP nếu AS, client và RS hỗ trợ nhất quán.
- Có cơ chế thu hồi và quan sát thời gian token bị vô hiệu tại RS.

**Character set giảm lỗi truyền nhận; nó không thay thế các lớp bảo mật kể trên.**

## 12. Khi nào Resource Server cần từ chối một token?

RS phải **tách kiểm tra cú pháp khỏi kiểm tra hiệu lực và quyền**.

### 12.1. Kiểm tra cú pháp

RS kiểm tra rằng request sử dụng phương thức bearer được hỗ trợ, header không mâu thuẫn, token nằm trong tập ký tự/giới hạn đầu vào theo hợp đồng và không có ký tự điều khiển.

Nếu token sai cấu trúc, RS có thể từ chối sớm mà không cần gửi request không hợp lệ tới AS. Điều này giảm tải và tránh lỗi xử lý dữ liệu. Không nên đưa token sai vào log dưới dạng raw.

### 12.2. Kiểm tra hiệu lực bằng introspection

Token đúng cú pháp nhưng chưa được AS phát hành vẫn **không hợp lệ**. RS gửi token nguyên giá trị đến AS qua introspection:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<form-encoded-opaque-token>&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
```

Hoặc với token đã bị thu hồi, hết hạn hay không tồn tại:

```json
{"active": false}
```

HTTP `200` kèm `active: false` nghĩa là introspection request được xử lý thành công **nhưng token không hoạt động**. RS không được xem kết quả này là “token hợp lệ vì nhận HTTP 200”.

Lỗi mạng, timeout, HTTP `5xx` hay RS tự xác thực sai tại introspection endpoint là **không thể xác minh**, không phải `active: true`. Khi không có kết quả cache còn hợp lệ, RS nên **fail closed** và trả lỗi tạm thời theo hợp đồng API.

### 12.3. Kiểm tra audience, scope và tài nguyên

Ngay cả khi `active: true`, RS vẫn cần kiểm tra:

1. `aud` phù hợp API đang bảo vệ.
2. `scope` chứa quyền endpoint cần, so khớp theo từng scope chứ không tìm substring.
3. Chủ thể hoặc OAuth client được phép truy cập đúng bản ghi, tenant và thao tác.
4. Các ràng buộc bổ sung như thời hạn hoặc sender constraint theo hợp đồng.

**Token có character set hoàn hảo không có quyền vượt audience/scope.** RS phải xử lý token như một credential cần xác minh, không như một “chuỗi hợp lệ là đủ”.

## 13. Caching: giữ đúng chuỗi và đúng ngữ cảnh

RS thường cache phản hồi introspection để giảm độ trễ. Trong cache, lỗi xử lý character set có thể tạo hai kiểu sự cố:

- **Nhầm khóa:** client có token phân biệt case nhưng cache hoặc database dùng so khớp không phân biệt case.
- **Lộ khóa:** raw bearer token xuất hiện trong Redis key, log cache hit/miss hoặc tracing.

Một cache key minh họa:

```text
introspection_cache_key =
    issuer_id
    + ":" + resource_server_id
    + ":" + policy_version
    + ":" + hex(HMAC_SHA256(cache_key_secret, raw_token))
```

HMAC đảm bảo khóa cache dẫn xuất ổn định từ chuỗi gốc và khó làm lộ credential khi chỉ nhìn thấy key, nếu cache secret được bảo vệ. Cache metadata vẫn cần quyền truy cập hạn chế và TTL.

Với token có `exp` trong introspection, TTL của kết quả active phải không vượt thời gian còn lại của token và giới hạn TTL cấu hình. Nếu token bị thu hồi sau khi cache active, RS **có thể tiếp tục sử dụng kết quả cũ** cho tới khi TTL hết hoặc nhận invalidation. Chọn TTL ngắn cho endpoint nhạy cảm, định nghĩa giới hạn trễ thu hồi và giám sát hành vi này.

**Không biến lỗi introspection thành cache entry active.** Cache hiệu năng không được trở thành cách cho phép truy cập khi AS mất kết nối.

## 14. Checklist kiểm thử character set xuyên suốt hệ thống

Các trường hợp dưới đây là **dữ liệu kiểm thử cú pháp**; không phải credential thật. Kiểm thử nên thực hiện từ client tới RS và từ RS tới AS, đặc biệt qua proxy, framework, form encoder và token store.

| Tình huống | Kỳ vọng |
| --- | --- |
| Token Base64url không padding, AS đã cấp | Chuỗi truyền nguyên vẹn; RS introspect và áp dụng quyền |
| Token Base64 truyền thống có `+`, `/`, `=` ở cuối | Header bearer được parse đúng; form introspection được percent-encode |
| Token có `.` hoặc `~` | Không tự suy ra JWT hoặc báo lỗi nếu hợp đồng chấp nhận Bearer syntax đó |
| Token `AbC123` so với `abc123` | Hai token khác nhau; không lowercase |
| Token có `=` giữa chuỗi | Không đạt cú pháp `b64token` |
| Token có khoảng trắng/tab/newline ở giữa | Từ chối, không “sửa” token |
| Token có ký tự Unicode ngoài ASCII | Từ chối theo Bearer syntax hiện hành |
| Header `Bearer "abc"` chứa dấu nháy | Từ chối theo cú pháp `b64token` |
| Header chứa token percent-encoded `ab%2Fcd` | Không tự URL-decode header; từ chối nếu không đúng cú pháp |
| Form gửi dấu `+` không encode | Phát hiện sai lệch: AS nhận dấu cách; sửa encoder |
| Form gửi `%2B` chuẩn | AS khôi phục đúng dấu `+` sau một lần decode |
| Parser decode percent hai lần | Kiểm thử phát hiện, loại bỏ decode lặp |
| Header Authorization bị lặp/mâu thuẫn | Từ chối trước xử lý nghiệp vụ |
| Token hợp lệ về ký tự nhưng AS không biết | Introspection `active: false`; RS từ chối |
| Token active, audience sai API | RS từ chối |
| Token active, scope đúng nhưng sai tenant | RS từ chối theo object-level policy |
| AS timeout, không có cache hợp lệ | RS không cho qua; trả lỗi tạm thời |
| Token bị thu hồi khi RS đang cache active | Tuân thủ cửa sổ TTL/invalidation đã thiết kế |
| Token 32 byte CSPRNG được mã hóa Base64url | Chuỗi có 43 ký tự, không padding và parse/tra cứu thành công |

### Ví dụ test thuộc tính cho hàm sinh token

Với một hàm phát hành token Base64url không padding từ 32 byte ngẫu nhiên, có thể kiểm tra **thuộc tính cấu trúc**:

```typescript
import { randomBytes } from "node:crypto";

function createToken(): string {
  return randomBytes(32).toString("base64url");
}

const token = createToken();

if (token.length !== 43) throw new Error("Sai độ dài");
if (!/^[A-Za-z0-9_-]+$/.test(token)) {
  throw new Error("Không đúng Base64url không padding");
}
if (Buffer.from(token, "base64url").length !== 32) {
  throw new Error("Sai dữ liệu đầu vào sau giải mã");
}
```

Đây là **kiểm tra cấu trúc và round-trip**, **không chứng minh CSPRNG đủ an toàn chỉ từ một mẫu**. Nên dùng thư viện cryptography chuẩn của nền tảng thay vì tự xây bộ sinh số ngẫu nhiên. Việc kiểm thử “một triệu token đều khác nhau” có thể giúp phát hiện bug thô nhưng không thay thế đánh giá nguồn entropy và threat model.

### Ví dụ kiểm thử đối chiếu header với introspection

```text
AS cấp raw_token = Ab+1/_==                (ví dụ cú pháp)
Client gửi header = Bearer Ab+1/_==
RS parse raw_token = Ab+1/_==
RS form-encode = token=Ab%2B1%2F_%3D%3D
AS form-decode = Ab+1/_==
AS so khớp lookup ID trên giá trị gốc, không tự đổi case/padding
```

Nếu bất kỳ bước nào trả giá trị khác, cần sửa đúng lớp mã hóa tương ứng. Không nên “sửa nhanh” bằng cách cho AS thử nhiều biến thể token, vì điều đó làm mờ ranh giới định danh của credential.

## 15. Những quyết định thiết kế nên được ghi rõ trong contract AS–RS

Một hợp đồng tích hợp tốt nên xác định:

1. **Token format phát hành:** ví dụ opaque reference token, Base64url không padding từ 32 byte ngẫu nhiên; có prefix hay không.
2. **Cách truyền:** `Authorization: Bearer` tại RS, `application/x-www-form-urlencoded` tới introspection endpoint.
3. **Case sensitivity:** token là chuỗi chính xác, không chuẩn hóa; authentication scheme có thể so sánh không phân biệt case.
4. **Giới hạn độ dài:** giới hạn hợp lý và đồng bộ giữa AS, proxy và RS; không mặc định mọi token dài 43 ký tự nếu AS có thể dùng format khác.
5. **Định nghĩa lỗi:** malformed token bị từ chối ở RS; token không hoạt động nhận `active: false`; sự cố introspection được xử lý riêng.
6. **Lưu trữ và cache:** khóa tra cứu, HMAC/secret rotation, exact matching, TTL và invalidation.
7. **Phân quyền:** audience, scope, chủ thể, tenant và object-level policy; không suy quyền từ các ký tự trong token.
8. **Quan sát:** chỉ ghi audit ID/fingerprint phù hợp, không ghi raw access token.
9. **Thay đổi phiên bản:** khi AS thay alphabet/độ dài, phối hợp kiểm tra tương thích các client, RS và gateway trước khi rollout.

Đặc biệt, **độ dài token không nên bị hardcode ở RS** nếu RS cần hỗ trợ nhiều issuer hoặc nhiều phiên bản token. Việc RS kiểm tra hình thức chỉ giúp loại request sai; AS vẫn là nguồn xác minh hiệu lực.

## 16. Tình huống thực tế: lỗi dấu cộng làm token không hoạt động

Một hệ thống có Inventory Worker làm OAuth client, Reports API làm Resource Server và AS cấp opaque access token:

```text
Token được cấp:  Ab+1/_==
Token trong API header:  Ab+1/_==
```

RS nhận token đúng. Nhưng developer tạo introspection body bằng cách nối chuỗi:

```typescript
// Sai nếu token chứa dấu cộng hoặc ký tự điều khiển cú pháp form:
const body = "token=" + rawToken + "&token_type_hint=access_token";
```

Body nhận được là:

```text
token=Ab+1/_==&token_type_hint=access_token
```

Khi AS parse `application/x-www-form-urlencoded`, dấu `+` có thể thành dấu cách. AS tra cứu sai khóa và trả `active: false`. RS cho rằng token vừa cấp đã không còn hoạt động.

**Cách sửa:** dùng URLSearchParams hoặc form encoder chuẩn:

```typescript
const body = new URLSearchParams({
  token: rawToken,
  token_type_hint: "access_token",
}).toString();
```

Kết quả:

```text
token=Ab%2B1%2F_%3D%3D&token_type_hint=access_token
```

AS giải mã một lần ra chính xác token gốc. Nếu hệ thống mới có thể quy định opaque token phát hành luôn dùng **Base64url không padding**, lỗi dấu `+` sẽ ít xuất hiện hơn, nhưng **form encoding vẫn phải đúng**.

### Rút ra từ sự cố

- Character set của **dạng phát hành** và encoding của **ngữ cảnh truyền** phải được thiết kế cùng nhau.
- Không thay đổi token khi parse, so sánh hoặc cache.
- Không dùng “token sai cú pháp” và “token đã thu hồi” làm chung một lỗi nội bộ mà bỏ qua nguyên nhân.
- Không vì introspection gặp lỗi mà cho phép request; tìm và sửa lỗi truyền/tra cứu.
- Giữ kiểm tra audience, scope và quyền tài nguyên ngay cả sau khi việc introspection hoạt động đúng.

## 17. Ghi nhớ

**Character set của opaque token** là cách biểu diễn credential để hệ thống truyền nhận nhất quán. Khi dùng bearer token trong HTTP, **RFC 6750** quy định cú pháp `b64token` với chữ cái ASCII, số và một số ký tự đặc biệt; **Base64url không padding** là lựa chọn phát hành phổ biến vì ngắn, dễ vận chuyển và tránh nhiều lỗi với dấu `+`, `/`, `=`.

**Không suy tính an toàn từ hình thức chuỗi**. Hãy sinh byte bằng CSPRNG, mã hóa không làm mất entropy, không chuẩn hóa token sau khi phát hành, percent-encode đúng khi chuyển sang form, và bảo vệ credential khỏi log/URL. Resource Server vẫn cần **introspection** để xác minh hiệu lực opaque token, rồi kiểm tra **scope, audience, thời hạn, thu hồi** và **quyền trên tài nguyên**. Cache có TTL rõ ràng và xử lý sự cố AS theo nguyên tắc không cấp quyền khi thiếu bằng chứng xác minh hợp lệ.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access token, token response và OAuth grant.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cú pháp `b64token` và cách truyền bearer token.
- [RFC 4648 — The Base16, Base32, and Base64 Data Encodings](https://www.rfc-editor.org/rfc/rfc4648): Base64, Base64url, padding và biểu diễn byte.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): gửi token trong form và xác minh metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với audience/resource.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật access token và các luồng OAuth.
