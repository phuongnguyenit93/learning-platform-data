# Khác nhau về cấu trúc giữa opaque token và JWT

> **Chương:** Opaque và JWT  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT và biết vì sao **cấu trúc token** ảnh hưởng đến cách Resource Server xác minh hiệu lực, kiểm tra scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 1. Cùng là access token, nhưng cách biểu diễn khác nhau

Trong OAuth 2.0, **access token** là giá trị Client gửi cho **Resource Server (RS)** khi muốn truy cập tài nguyên được bảo vệ. **Authorization Server (AS)** cấp token cho Client theo một quy trình và chính sách được xác định. OAuth 2.0 không quy định rằng mọi access token phải mang cùng một định dạng.

Hai lựa chọn thường gặp:

- **Opaque access token:** một giá trị mà RS **không được tự diễn giải cấu trúc bên trong** để suy ra danh tính, scope, audience hay thời điểm hết hạn. RS lấy trạng thái hiệu lực và metadata từ một nguồn tin cậy, điển hình là **OAuth 2.0 Token Introspection** của AS.
- **JWT access token:** token sử dụng **JSON Web Token (JWT)** để chứa một tập hợp **claims** (thông tin/khẳng định) dạng JSON. Khi JWT được ký dưới dạng **JSON Web Signature (JWS)**, RS có thể giải mã để đọc header và payload, rồi xác minh chữ ký/MAC và kiểm tra các điều kiện liên quan.

Cả opaque token và JWT đều **có thể là bearer token**: ai giữ được token hợp lệ có thể sử dụng trong phạm vi cho phép, trừ khi token còn được ràng buộc với người gửi bằng một cơ chế khác. **Bearer** mô tả phương thức sử dụng; **opaque/JWT** mô tả định dạng hoặc hợp đồng sử dụng.

Ví dụ dạng chuỗi (chỉ để minh họa hình dạng, không phải token có thể dùng thật):

~~~text
Opaque access token:
nA7k4Qp8M2r9V6t3X1w5Z0u

JWT ký dạng JWS Compact Serialization:
base64url(header).base64url(payload).base64url(signature)
~~~

Ở token opaque, RS không tự đọc được scope hay hạn sử dụng từ chuỗi. Với JWS compact, ba thành phần có cấu trúc xác định, nhưng việc **đọc được payload không đồng nghĩa payload đáng tin cậy**.

## 2. Cấu trúc opaque token: một giá trị không tự mô tả

### 2.1. “Opaque” là hợp đồng đối với RS

Một triển khai phổ biến sinh giá trị ngẫu nhiên bằng bộ sinh số ngẫu nhiên an toàn về mật mã. Chuỗi ấy đại diện cho một bản ghi hoặc trạng thái mà AS nhận biết.

Ví dụ phản hồi cấp access token:

~~~json
{
  "access_token": "R4b9pK2tJ8xQ3nV5sD7wL0mZ6hF1cY",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

Trong phản hồi này:

- **access_token** là giá trị mà Client đưa vào header Authorization khi gọi API.
- **token_type** mô tả cách sử dụng, ví dụ Bearer. Nó không xác định token phải là JWT.
- **expires_in** là thời hạn được thông báo cho Client từ lúc cấp token, không phải thông tin mà RS có thể kiểm tra chỉ bằng cách đọc opaque token.
- **scope** mô tả quyền cấp cho Client trong phản hồi. RS cần kiểm tra scope của token đang được sử dụng qua nguồn thông tin tin cậy.

**Không có một cấu trúc nội bộ chuẩn chung** cho mọi opaque access token. Nó không bắt buộc phải dài bao nhiêu ký tự, không bắt buộc là Base64url, cũng không bắt buộc là chuỗi không có dấu chấm. Trong một hệ thống, AS có thể lưu trạng thái với khóa tra cứu; trong hệ thống khác, AS có thể xử lý nội bộ theo cách riêng. “Opaque” chỉ khẳng định rằng RS **không lấy quyền từ việc tự phân tích nội dung chuỗi**.

Vì thế, không thể dựa vào độ dài, dấu phân cách hay vài ký tự đầu để chắc chắn phân loại token. RS nên biết định dạng và cơ chế xác minh từ **hợp đồng với AS**, cấu hình issuer và chính sách của API.

### 2.2. Metadata nằm tại nguồn thông tin tin cậy

Nếu dùng introspection theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), RS gửi token cho AS qua endpoint được bảo vệ. Ví dụ minh họa (thông tin xác thực là placeholder):

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=R4b9pK2tJ8xQ3nV5sD7wL0mZ6hF1cY&token_type_hint=access_token
~~~

AS có thể phản hồi:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000
}
~~~

Trong đó:

| Thuộc tính | Ý nghĩa trong ngữ cảnh RS |
|---|---|
| **active** | AS xác nhận token đang hoạt động theo logic và ngữ cảnh introspection |
| **sub** | Chủ thể gắn với token, nếu AS cung cấp |
| **client_id** | OAuth Client được gắn với token |
| **scope** | Các phạm vi được cấp, nếu AS cung cấp |
| **aud** | Resource Server hoặc audience dự kiến, nếu AS cung cấp |
| **iss** | Bên phát hành, nếu AS cung cấp |
| **exp** | Thời điểm hết hạn kiểu NumericDate, nếu AS cung cấp |

Trong RFC 7662, **active** là trường bắt buộc của phản hồi; các metadata như scope, aud, iss và exp có thể là **tùy chọn**. Nếu RS yêu cầu một thông tin mà phản hồi không có, nó phải có một ràng buộc thay thế đáng tin cậy hoặc từ chối quyền truy cập theo chính sách, không mặc nhiên cấp quyền.

RS chỉ được tin phản hồi đến từ endpoint đã cấu hình và được bảo vệ phù hợp, sau khi xác thực kết nối và chính mình được phép introspect. Từ chuỗi opaque ban đầu, RS không thể tự kết luận token còn hiệu lực, đúng audience hay đã bị thu hồi.

### 2.3. Những điều cấu trúc opaque không đảm bảo

- **Không tự chống đánh cắp:** opaque bearer token bị lộ vẫn có thể bị phát lại.
- **Không tự chứng minh độ khó đoán:** AS vẫn phải phát hành token có entropy đủ mạnh hoặc cơ chế chống giả mạo tương đương.
- **Không có nghĩa được mã hóa:** chuỗi opaque có thể chỉ là dữ liệu ngẫu nhiên; “không hiểu được” không đồng nghĩa “được mã hóa bằng thuật toán cụ thể”.
- **Không đảm bảo thu hồi tức thì tại mọi RS:** kết quả introspection có thể bị cache và chậm cập nhật.
- **Không đảm bảo chỉ có một cách lưu trữ:** AS có thể quản lý trạng thái theo nhiều cách; RS không được dựa vào giả định nội bộ đó.

## 3. Cấu trúc JWT: claims được đóng gói theo chuẩn JOSE

JWT được định nghĩa trong [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519). Nội dung chính của JWT là tập hợp **claims** dạng JSON. JWT có thể được bảo vệ theo **JWS** (ký/MAC) hoặc **JWE** (mã hóa); trong bài này, trường hợp phổ biến cần so sánh là **JWT access token dạng JWS compact**.

### 3.1. JWT dạng JWS compact thường có ba phần

~~~text
     1. Header                2. Payload                3. Signature
         │                        │                           │
         ▼                        ▼                           ▼
  base64url(header)   .   base64url(claims)   .   base64url(signature)
~~~

Các phần cách nhau bằng dấu chấm. Base64url là cách biểu diễn dữ liệu dưới dạng ký tự phù hợp để truyền tải; **Base64url không cung cấp tính bí mật**.

**Phần 1: JOSE protected header**

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "auth-key-2027-01"
}
~~~

Ý nghĩa:

- **alg**: thuật toán bảo vệ dữ liệu, chẳng hạn RS256 là RSA signature với SHA-256.
- **typ**: nhãn loại token; giá trị **at+jwt** thường gắn với JWT access token theo profile [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068).
- **kid**: gợi ý định danh khóa để RS chọn khóa trong danh sách khóa **đã được tin cậy**.

Dù header nhìn có vẻ đúng, RS **không được tin alg, kid hoặc URL lấy khóa một cách mù quáng**. Phải có tập thuật toán cho phép, cấu hình issuer và nguồn khóa tin cậy. Chỉ chấp nhận chữ ký hợp lệ bởi khóa được cấu hình cho đúng mục đích.

**Phần 2: payload chứa claims**

~~~json
{
  "iss": "https://auth.example.vn",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iat": 1893455100,
  "exp": 1893456000,
  "jti": "token-instance-71",
  "client_id": "order-web",
  "scope": "orders:read"
}
~~~

Đây là JSON minh họa *trước khi Base64url-encode*. Khi nhận chuỗi JWT dạng JWS, bất kỳ người nào sở hữu token đều có thể giải mã payload để đọc JSON này nếu token không được mã hóa.

| Claim | Chức năng | Lưu ý xác minh |
|---|---|---|
| **iss** (issuer) | Xác định bên phát hành | Phải khớp issuer RS tin cậy |
| **sub** (subject) | Chủ thể được mô tả | Không mặc định có quyền trên mọi tài nguyên |
| **aud** (audience) | Xác định bên nhận dự kiến | Phải chứa audience của API đang xử lý |
| **exp** (expiration) | Thời điểm hết hạn | Phải chưa hết hạn, có thể xét lệch đồng hồ nhỏ |
| **nbf** (not before) | Thời điểm sớm nhất token được chấp nhận | Nếu có thì phải kiểm tra |
| **iat** (issued at) | Thời điểm phát hành | Không tự thay thế kiểm tra exp |
| **jti** (JWT ID) | Định danh một token JWT | Có thể hỗ trợ chống replay, điều tra hoặc theo dõi thu hồi tùy hệ thống |
| **scope** | Quyền được cấp theo OAuth | Cần kiểm tra thao tác được yêu cầu; không phải registered claim của RFC 7519 |
| **client_id** | Client gắn với access token | Có thể được yêu cầu bởi một JWT access token profile |

**Một JWT thông thường không nhất thiết chứa tất cả các claims ở bảng.** RFC 7519 cho phép nhiều trường tùy chọn. Khi ứng dụng chọn profile access token cụ thể, ví dụ RFC 9068, hãy tuân thủ chính xác các yêu cầu của profile đó về header, claims, cách xác minh và loại token.

**Phần 3: signature hoặc MAC**

JWS compact bảo vệ dữ liệu bằng một giá trị chữ ký/MAC tính trên header và payload đã biểu diễn. Mô hình khái quát:

~~~text
signing_input =
    BASE64URL(UTF8(protected_header))
    + "."
    + BASE64URL(payload_bytes)

signature = SIGN_OR_MAC(key, signing_input)

jws_compact = signing_input + "." + BASE64URL(signature)
~~~

Bộ xác minh ở RS dùng thư viện JOSE đáng tin cậy, thuật toán được cho phép và khóa phù hợp để kiểm tra. **Đừng tự triển khai thuật toán chữ ký** chỉ bằng cách so sánh vài đoạn chuỗi hay Base64url-decode.

Việc chữ ký hợp lệ chứng minh nội dung được bảo vệ theo khóa và thuật toán được tin cậy; **chưa chứng minh JWT dành cho RS này, còn hạn, đúng loại token hay đủ quyền**. Những điều kiện đó phải kiểm tra tiếp theo.

### 3.2. Ký và mã hóa là hai mục đích khác nhau

JWT dạng **JWS** cho phép bên nhận kiểm tra tính toàn vẹn và nguồn gốc dựa trên chữ ký/MAC; header và payload thường **đọc được**. Do đó không nên đưa mật khẩu, khóa bí mật hoặc thông tin cá nhân không cần thiết vào payload JWS.

JWT có thể được **mã hóa** dưới dạng JWE theo [RFC 7516](https://www.rfc-editor.org/rfc/rfc7516). Dạng JWE compact có **năm phần**:

~~~text
BASE64URL(Protected Header)
  .
BASE64URL(Encrypted Key)
  .
BASE64URL(Initialization Vector)
  .
BASE64URL(Ciphertext)
  .
BASE64URL(Authentication Tag)
~~~

JWE bảo vệ tính bí mật nội dung dưới cơ chế mã hóa phù hợp và cần khóa giải mã, kiểm tra integrity tag cùng chính sách JOSE. Kiến trúc có thể lồng một JWT đã ký bên trong một đối tượng được mã hóa nếu cần cả bảo vệ chữ ký và tính bí mật.

**Không nên kết luận “JWT luôn có đúng ba phần”.** Ba phần là cấu trúc **JWS compact** thường gặp; năm phần là cấu trúc **JWE compact**. Một chuỗi opaque cũng có thể có dấu chấm, nên chỉ đếm dấu chấm không phải cách nhận diện đáng tin cậy.

## 4. So sánh cấu trúc trực diện

| Khía cạnh | Opaque access token | JWT access token dạng JWS thường gặp |
|---|---|---|
| Cấu trúc RS được phép đọc | Không có định dạng payload chuẩn để RS tự diễn giải | JOSE header + JSON claims payload + chữ ký/MAC |
| Hình dạng phổ biến | Một chuỗi tham chiếu hoặc ngẫu nhiên | Ba phần Base64url ngăn bằng dấu chấm |
| Nơi chứa metadata tin cậy | AS/kho trạng thái và introspection | Claims đã được bảo vệ bằng chữ ký/MAC sau khi RS xác minh |
| Cách RS xác minh | Hỏi hệ thống trạng thái tin cậy, có thể dùng cache | Kiểm tra chữ ký/MAC và claims bằng khóa tin cậy |
| Thông tin nhìn thấy từ chuỗi | Không suy ra quyền và trạng thái theo hợp đồng opaque | Có thể đọc header/payload của JWS không mã hóa |
| Quyền sửa nội dung | AS quản lý trạng thái, tùy cơ chế triển khai | Không thể thay claims mà vẫn giữ chữ ký hợp lệ nếu thiếu khóa ký |
| Scope/audience | Metadata introspection hoặc nguồn tin cậy tương đương | Có thể hiện diện ở claims, sau đó phải xác minh và áp chính sách |
| Thời hạn | RS lấy từ trạng thái/metadata tin cậy | Có thể có exp, nbf, iat; RS kiểm tra thời gian |
| Kích thước token | Thường ngắn nếu là token tham chiếu ngẫu nhiên | Thường dài hơn do header, claims, chữ ký |
| Khả năng kiểm tra offline | Hạn chế nếu chưa có trạng thái tin cậy tại chỗ | Có thể nếu đã có khóa xác minh và chính sách phù hợp |
| Thu hồi trước exp | AS đổi trạng thái; cache có thể làm chậm nhận biết | Tự xác minh thường vẫn chấp nhận tới exp, trừ khi có cơ chế trạng thái bổ sung |
| Có thể là bearer token | Có | Có |

**Giới hạn của bảng:** Đây là so sánh hai kiến trúc phổ biến để hiểu *cấu trúc*. Một RS có thể kiểm tra JWT qua introspection; một hệ thống opaque có thể có kho trạng thái cục bộ. Cấu trúc không tự quyết định toàn bộ luồng mạng hoặc mức an toàn cuối cùng.

## 5. Vì sao cấu trúc dẫn đến luồng xác minh khác nhau?

~~~mermaid
flowchart TB
    C["Client gửi access token"] --> RS["Resource Server"]
    RS --> T{"Kiểu token theo cấu hình và hợp đồng?"}
    T -->|"Opaque"| I["Lấy dữ liệu từ introspection hoặc kho trạng thái tin cậy"]
    I --> A["Nhận active và metadata đã xác minh"]
    T -->|"JWT JWS"| J["Kiểm tra chữ ký/MAC với khóa tin cậy"]
    J --> P["Kiểm tra issuer, audience, exp, scope và loại token"]
    A --> D{"Đủ điều kiện và quyền?"}
    P --> D
    D -->|"Có"| OK["Cho xử lý nghiệp vụ và quyền trên tài nguyên"]
    D -->|"Không"| NO["Từ chối request"]
~~~

### 5.1. Với opaque token

1. Client gửi **Authorization: Bearer** kèm opaque token đến **orders-api**.
2. RS kiểm tra xem có **kết quả introspection đã xác minh còn hiệu lực** trong cache không.
3. Nếu chưa có dữ liệu phù hợp, RS gọi endpoint của AS bằng thông tin xác thực của RS qua kết nối được bảo vệ.
4. RS kiểm tra **active**, thời hạn, audience, scope và những ràng buộc bắt buộc.
5. RS kiểm tra quyền trên từng tài nguyên được yêu cầu, chẳng hạn người dùng có thể đọc đơn hàng 123 hay không.

RS **không có cấu trúc chữ ký và claims chuẩn trong chuỗi opaque** để tự xác minh như với JWT JWS. Đổi lại, AS có thể duy trì và thay đổi trạng thái token tập trung.

### 5.2. Với JWT JWS

1. Client gửi **Authorization: Bearer** kèm JWT access token đến **orders-api**.
2. RS xác định issuer đáng tin và dùng cấu hình phù hợp để tìm khóa xác minh, thường qua **JWKS** đã cấu hình sẵn.
3. RS xác minh signature/MAC bằng **thuật toán được cho phép**, không đơn thuần tin giá trị alg từ header.
4. RS kiểm tra các claims và chính sách token: **iss, aud, exp, nbf, typ/profile**, cùng những yêu cầu khác.
5. RS kiểm tra scope và quyền nghiệp vụ trước khi xử lý tài nguyên.

JWT JWS **có khả năng** được RS xác minh chữ ký/claims tại chỗ khi có khóa tin cậy. Nhưng chữ ký hợp lệ **không nói được liệu AS đã thu hồi token sau khi cấp hay chưa**, nếu hệ thống không có thêm cơ chế trạng thái.

## 6. Cùng một quyền truy cập được biểu diễn ra sao?

Giả sử Client **order-web** được cấp token để **đọc đơn hàng** của **user-42**, chỉ tại **orders-api**, với thời hạn 15 phút.

**Trường hợp A — opaque token**

Client nhận từ AS:

~~~json
{
  "access_token": "nQ8s3X2a9K1w6P4r7Y0z",
  "token_type": "Bearer",
  "expires_in": 900
}
~~~

Chuỗi token **không chứa payload chuẩn mà RS đọc để biết quyền**. RS gọi introspection và nhận:

~~~json
{
  "active": true,
  "sub": "user-42",
  "client_id": "order-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

**Trường hợp B — JWT access token dạng JWS**

Một payload được AS tạo và ký có thể là:

~~~json
{
  "iss": "https://auth.example.vn",
  "sub": "user-42",
  "client_id": "order-web",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Header minh họa:

~~~json
{
  "alg": "RS256",
  "typ": "at+jwt",
  "kid": "key-1"
}
~~~

AS ký token và gửi dưới dạng JWS compact. Sau khi xác minh bảo vệ JOSE và claims, RS biết token dành cho **orders-api**, scope **orders:read** và đã đến hạn hay chưa.

Trong **cả hai** trường hợp, **POST /orders** cần scope **orders:write** phải bị từ chối. Gửi token dành cho **orders-api** sang **payments-api** cũng không được chấp nhận nếu audience không phù hợp, kể cả token đang active hoặc chữ ký hợp lệ. Với **GET /orders/777**, RS còn phải kiểm tra **user-42** có được quyền đọc đơn hàng 777 hay không.

### Hạn sử dụng được biểu diễn ở đâu?

Với opaque token, **expires_in** có thể xuất hiện trong phản hồi cấp token cho Client, còn RS phải dựa vào nguồn xác minh trạng thái tin cậy. Với JWT, **exp** có thể nằm trong payload đã ký và RS so sánh với đồng hồ sau khi xác minh. Các giá trị **exp, iat, nbf** dùng **NumericDate** (thời gian kiểu số theo RFC 7519), không phải chuỗi định dạng ngày tùy ý.

Ví dụ số 1893456000 chỉ minh họa một mốc Unix timestamp; nó không nói rằng token thật của hệ thống còn hiệu lực.

## 7. Hệ quả về hiệu năng, thu hồi và lỗi

### 7.1. Độ dài token khác với chi phí xác minh

Opaque reference token thường ngắn, có thể giảm kích thước Authorization header. Đổi lại, mỗi **cache miss** có thể đòi hỏi I/O tới introspection hoặc kho trạng thái. JWT JWS thường dài hơn vì có header, claims và chữ ký, nhưng RS có thể xác minh tại chỗ với khóa đã có.

Ví dụ hệ thống nhận 1.000 request/giây:

- Nếu opaque RS introspect **mỗi request**, hệ thống xác minh có thể phải phục vụ gần 1.000 lượt kiểm tra/giây.
- Nếu phần lớn request lặp lại cùng token và có cache TTL phù hợp, số lượt introspection có thể giảm mạnh.
- Nếu mỗi request có token mới, cache có ít lợi ích; chi phí kiểm tra tập trung vẫn lớn.
- Với JWT JWS, công việc thay bằng kiểm tra chữ ký và claims tại RS, cộng chi phí lấy/lưu khóa và kiểm tra trạng thái nếu kiến trúc yêu cầu.

Đây là ví dụ về mô hình chi phí, không phải phép đo thực tế hay so sánh tốc độ tuyệt đối. Cần kiểm chứng p95/p99 latency, tải AS, cache hit/miss, kích thước token và vòng đời khóa.

### 7.2. Thu hồi token

**Opaque:** AS có thể đánh dấu token inactive. Tuy vậy, nếu RS vừa cache **active = true** trong 60 giây, nó có thể tiếp tục dùng trạng thái cũ sau khi token bị thu hồi. Muốn chặn nhanh phải rút TTL, bảo đảm cơ chế invalidation hoặc xác minh lại trên những thao tác nhạy cảm.

**JWT JWS:** payload JWT đã ký không tự thay đổi khi người dùng mất quyền. RS tự xác minh có thể tiếp tục chấp nhận token theo claims cũ đến thời điểm **exp**, trừ khi dùng danh sách chặn, kiểm tra trạng thái hoặc kỹ thuật khác. Cơ chế đó đưa trở lại phụ thuộc trạng thái, nên cần cân nhắc ràng buộc thực tế.

Cấu trúc token không thay thế yêu cầu thiết kế **độ trễ thu hồi tối đa**, kiểm tra audience/scope và kiểm soát quyền nghiệp vụ.

### 7.3. AS không sẵn sàng thì sao?

**Opaque:** nếu không có cache đáng tin cậy còn hạn và RS không thể introspect, RS **không xác minh được** token. Chính sách an toàn là **fail closed**, từ chối quyền truy cập và thể hiện lỗi hạ tầng tạm thời phù hợp; không nên coi timeout là bằng chứng token đã sai.

**JWT JWS:** RS có thể tiếp tục xác minh tại chỗ khi đã có khóa tin cậy còn phù hợp. Nhưng nếu cần cập nhật khóa từ JWKS hoặc hỏi dịch vụ thu hồi, nó vẫn chịu rủi ro kết nối và tính nhất quán. Cần có timeout, kế hoạch luân chuyển khóa và chính sách xử lý khi mất nguồn khóa.

### 7.4. Cấu trúc và rủi ro lộ thông tin

Payload JWT JWS thường dễ đọc, nên không nên đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào claims. Ngược lại, việc RS không đọc được payload opaque **không bảo vệ bearer token khỏi bị đánh cắp**. Với cả hai, dùng TLS và không ghi nguyên access token vào log. Nếu cần trace, dùng định danh tương quan đã được bảo vệ thay vì in toàn bộ token.

## 8. Những hiểu nhầm về cấu trúc cần tránh

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Opaque token chắc chắn được mã hóa” | Opaque là hợp đồng không tự diễn giải đối với RS; không hàm ý thuật toán mã hóa. |
| “JWT đã Base64url nên người khác không đọc được” | Base64url là encoding; JWS payload thường đọc được. |
| “JWT luôn có ba phần” | JWS compact thường ba phần; JWE compact có năm phần. |
| “Dấu chấm trong chuỗi token đủ chứng minh đó là JWT” | Không. Phải biết hợp đồng định dạng, issuer, loại token và cách xác minh. |
| “Đọc được scope = admin nghĩa là có quyền admin” | Chỉ có giá trị sau xác minh chữ ký và tất cả ràng buộc; quyền admin còn phụ thuộc chính sách. |
| “Có chữ ký JWT hợp lệ là chắc chắn được truy cập mọi API” | Phải kiểm tra issuer, audience, expiry, loại token, scope và quyền tài nguyên. |
| “Opaque thu hồi là mọi RS chặn ngay lập tức” | Cache và đồng bộ trạng thái có thể làm trễ chặn. |
| “JWT xác minh offline thì không bao giờ phụ thuộc AS” | Quá trình cập nhật khóa hoặc tra cứu trạng thái có thể cần AS/dịch vụ khác. |
| “Bearer token là JWT” | Bearer mô tả cách trình token; định dạng opaque hoặc JWT đều có thể dùng Bearer. |
| “ID token cũng là JWT nên có thể dùng làm access token” | ID token của OpenID Connect và access token có mục đích khác nhau; RS phải kiểm tra đúng profile và audience. |

## 9. Quy trình xác minh đúng theo cấu trúc

### 9.1. Với JWT JWS

~~~text
Nhận access token
    │
    ▼
Biết trước issuer và profile token được cho phép?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Parse đúng định dạng, có giới hạn kích thước?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Chọn khóa tin cậy và thuật toán được cấu hình cho phép
    ├─ Không hợp lệ → Từ chối
    └─ Hợp lệ
         │
         ▼
Xác minh chữ ký/MAC bằng thư viện JOSE
    ├─ Không hợp lệ → Từ chối
    └─ Hợp lệ
         │
         ▼
Kiểm tra iss, aud, exp, nbf, typ/profile, scope
    ├─ Không phù hợp → Từ chối
    └─ Phù hợp → Kiểm tra quyền trên tài nguyên rồi mới xử lý
~~~

**Chỉ Base64url-decode không phải là xác minh JWT.** Dùng thư viện JOSE đã được kiểm thử; áp danh sách thuật toán được phép; không chấp nhận thuật toán “none” theo khai báo của token, không lấy khóa từ URL tùy ý trong header chưa được tin, không dùng nhầm khóa và profile giữa các loại JWT. Xem thêm [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725).

### 9.2. Với opaque token

~~~text
Nhận access token
    │
    ▼
Xác định AS được tin cậy từ cấu hình
    │
    ▼
Có cache metadata còn hạn cho đúng token và đúng ngữ cảnh?
    ├─ Có → Dùng metadata đã xác minh
    └─ Không → Gọi introspection được bảo vệ
                    ├─ Lỗi hạ tầng → Fail closed
                    └─ Có kết quả
                         │
                         ▼
Kiểm tra active, exp, aud, scope và các ràng buộc
    ├─ Không phù hợp → Từ chối
    └─ Phù hợp → Kiểm tra quyền trên tài nguyên rồi mới xử lý
~~~

Nếu phản hồi introspection không chứa audience hoặc thời hạn mà policy bắt buộc, RS phải từ chối hoặc có cơ chế xác minh thay thế được tin cậy; không coi việc thiếu dữ liệu là được phép. Cache cần key gắn với token **và ngữ cảnh xác minh**, TTL không vượt giới hạn an toàn, và không lưu giá trị bearer token rõ ràng ở nơi không được bảo vệ.

### 9.3. Một cấu hình minh họa

~~~yaml
resource_server:
  expected_issuer: "https://auth.example.vn"
  expected_audience: "orders-api"
  token_format: "jwt"     # Hoặc "opaque", theo hợp đồng với AS
  required_scope: "orders:read"

  jwt:
    allowed_algorithms: ["RS256"]
    trusted_jwks_uri: "https://auth.example.vn/.well-known/jwks.json"

  opaque:
    introspection_uri: "https://auth.example.vn/introspect"
    # Xác thực RS qua secret/certificate bảo vệ theo cơ chế AS.
~~~

Đây **không phải** cú pháp chuẩn của framework nào, chỉ minh họa việc RS phải được cấu hình rõ token nào được chấp nhận và cách xác minh tương ứng. Không nên tự lựa chọn nhánh xác minh bằng mẹo đếm dấu chấm trong token khi chưa xác định issuer, profile và chính sách.

## 10. Tình huống thực tế

Một công ty có **orders-api** và **payments-api**. Các API đều nhận bearer access token do một AS phát hành. AS đang chuyển một số Client từ opaque sang JWT JWS để giảm lượt introspection.

**Trước chuyển đổi, với opaque token:**

- RS tra cứu trạng thái và metadata qua AS.
- Khi tài khoản bị khóa, AS có thể làm token inactive.
- Một cache tại RS có TTL 30 giây có thể tiếp tục cho phép request trong thời gian còn lại, dù AS đã thu hồi.

**Sau chuyển đổi, với JWT JWS:**

- RS đọc và xác minh chữ ký/claims theo issuer và khóa được tin cậy.
- Không còn lượt introspection cho mỗi cache miss khi áp mô hình xác minh cục bộ.
- JWT đã ký có thể giữ claims cũ tới **exp**; muốn thu hồi sớm phải bổ sung kiểm tra trạng thái hoặc chấp nhận thời hạn ngắn hơn.
- Các API vẫn phải kiểm tra **audience**. JWT dành cho orders-api không được dùng ở payments-api chỉ vì chữ ký đúng.

Nhóm thiết kế không thể kết luận JWT “an toàn hơn” chỉ vì có chữ ký, hoặc opaque “an toàn hơn” chỉ vì không đọc được payload. Họ cần xác định mục tiêu về **thu hồi**, **thời gian phản hồi**, **khả năng hoạt động khi AS lỗi**, **bảo mật thông tin claims** và **cách phân quyền giữa các API**.

## 11. Tự kiểm tra kiến thức

1. Vì sao opaque token không có cấu trúc mà RS được quyền tự diễn giải? Điều này có giống “bắt buộc được mã hóa” không?
2. Ba thành phần của JWT **JWS compact** là gì? Phần nào có thể đọc mà không cần khóa?
3. Khi nào JWT có **năm thành phần**? Phân biệt chữ ký/MAC với mã hóa.
4. Vì sao giải mã được payload hoặc thấy alg là RS256 không chứng minh token hợp lệ?
5. Nếu token có scope đúng nhưng audience sai API, RS phải làm gì?
6. Vì sao JWT JWS có thể xác minh cục bộ còn opaque thường cần introspection hoặc kho trạng thái?
7. Cấu trúc JWT và opaque tác động ra sao tới độ trễ thu hồi token và chính sách cache?
8. Nếu AS không sẵn sàng, sự khác nhau về phụ thuộc xác minh thể hiện như thế nào?

**Điểm nhớ:** **Opaque token** mang một giá trị mà Resource Server phải đối chiếu với nguồn trạng thái tin cậy; **JWT** mang claims dưới một cấu trúc JSON được bảo vệ bởi JWS hoặc JWE. Khác biệt cấu trúc quyết định **cách RS lấy metadata và xác minh tính đáng tin**, nhưng không thay thế việc kiểm tra thời hạn, audience, scope, quyền tài nguyên và xử lý lỗi an toàn.

## Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): định nghĩa access token và vai trò trong OAuth 2.0.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): endpoint kiểm tra token và metadata.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): khái niệm JWT, claims và NumericDate.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): ba thành phần JWS compact và xác minh chữ ký/MAC.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): năm thành phần JWE compact và mã hóa nội dung.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): cấu trúc và quy tắc riêng của JWT access token.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): lưu ý bảo mật khi xác minh JWT.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token độc lập với định dạng opaque/JWT.
