# Độ dài token trong opaque access token

> **Chương:** Định dạng opaque token  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu học tập:** Hiểu cách lựa chọn **độ dài opaque access token** theo mức an toàn mật mã, kiểu biểu diễn và giới hạn hệ thống; phân biệt **số ký tự, số byte và entropy**; biết cách sinh token khó đoán, lưu trữ, truyền tải, xác minh qua introspection và xử lý các tình huống vận hành. Nội dung liên hệ với scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi trong OAuth 2.0.

## 1. Độ dài opaque token là gì?

**Opaque access token** trong OAuth 2.0 là một giá trị mà **Resource Server (RS)** không được dựa vào cấu trúc bên trong để tự suy ra chủ thể, quyền hạn hoặc thời điểm hết hạn. **Authorization Server (AS)** quyết định cách phát hành, lưu trạng thái và xác minh token. Một mô hình thường gặp là **reference token**: AS phát hành chuỗi ngẫu nhiên khó đoán, sau đó dùng giá trị tương ứng làm khóa tra cứu trạng thái.

Khi hỏi “opaque token dài bao nhiêu?”, cần phân biệt ba đại lượng:

1. **Độ dài chuỗi:** có bao nhiêu ký tự khi Client gửi token, chẳng hạn 43 ký tự ASCII.
2. **Độ dài dữ liệu ngẫu nhiên:** AS đã sinh bao nhiêu byte ngẫu nhiên, chẳng hạn 32 byte.
3. **Entropy:** kẻ tấn công thiếu bao nhiêu thông tin để đoán token, chẳng hạn 256 bit khi **32 byte được lấy đều và độc lập từ CSPRNG phù hợp**.

Ba đại lượng liên quan nhưng **không thể thay thế cho nhau**. Chuỗi 64 ký tự có thể rất yếu nếu được tạo từ timestamp hoặc số đếm tăng dần; ngược lại, 32 byte ngẫu nhiên mạnh được mã hóa Base64url không padding chỉ cần 43 ký tự.

Một ví dụ về opaque token:

~~~text
Authorization: Bearer A2p8mQ7vL4sN9xR3tK6yD1wH5zF0bC8eJ2uG4nY7iP3
~~~

Chuỗi trên chỉ minh họa hình dạng. **Không thể xác nhận độ ngẫu nhiên, hiệu lực, scope hay audience bằng mắt nhìn vào độ dài**. Chỉ cơ chế phát hành và nguồn xác minh tin cậy mới cung cấp cơ sở để đánh giá.

## 2. OAuth 2.0 có bắt buộc opaque token dài bao nhiêu ký tự không?

**Không có một độ dài ký tự cố định chung** áp dụng cho mọi opaque access token. OAuth 2.0 cho phép AS quyết định cấu trúc và định dạng access token; RS phải tuân thủ hợp đồng xác minh.

Tuy nhiên, điều đó **không có nghĩa độ mạnh chống đoán là tùy ý**. [RFC 6749, mục 10.10 — Credentials-Guessing Attacks](https://www.rfc-editor.org/rfc/rfc6749#section-10.10) đưa ra yêu cầu về xác suất kẻ tấn công đoán đúng token hoặc credential được sinh, với ngưỡng tương ứng **128 bit** và khuyến nghị mức mạnh hơn tương ứng **160 bit**. Với **reference token được sinh ngẫu nhiên đồng đều**, 128 bit entropy là một mốc tối thiểu quan trọng; nhiều hệ thống chọn **256 bit** để có biên dự phòng lớn.

Phân biệt:

- **Giới hạn của chuẩn:** không có yêu cầu “access token phải đúng 32 hoặc 43 ký tự”.
- **Yêu cầu độ mạnh:** giá trị cấp ra phải khó đoán theo mục tiêu bảo mật.
- **Chính sách triển khai:** nhóm phát triển có thể quy định AS sinh **32 byte CSPRNG**, biểu diễn Base64url không padding, ra **43 ký tự**, và thiết lập hạn mức xử lý tương ứng.
- **Định dạng nội bộ khác:** không phải mọi opaque token đều được tạo đơn thuần bằng cách mã hóa byte ngẫu nhiên; nếu dùng thiết kế khác, độ mạnh không thể suy bằng công thức của chuỗi random tham chiếu.

Vì thế, câu hỏi thiết kế hợp lý là: **“Cần bao nhiêu bit không thể dự đoán và sẽ biểu diễn/truyền chúng thế nào?”** trước khi quyết định số ký tự.

## 3. Độ dài, byte, bit và entropy

### 3.1. Byte và bit

Một byte chứa 8 bit. Nếu AS sinh **N byte bằng CSPRNG** với phân phối đều trên các byte độc lập, không gian token tiềm năng có kích thước:

~~~text
number_of_possible_tokens = 2 ^ (8 * N)

entropy_bits = 8 * N
~~~

Ví dụ:

| Dữ liệu ngẫu nhiên | Entropy khi sinh đều và độc lập | Số giá trị khả dĩ |
|---|---:|---:|
| 8 byte | 64 bit | 2^64 |
| 16 byte | 128 bit | 2^128 |
| 20 byte | 160 bit | 2^160 |
| 24 byte | 192 bit | 2^192 |
| 32 byte | 256 bit | 2^256 |
| 48 byte | 384 bit | 2^384 |

Bảng chỉ áp dụng khi byte được sinh đúng bằng **nguồn ngẫu nhiên mật mã**. Nếu AS luôn đặt một nửa byte bằng 0, lặp lại một seed, hoặc lấy dữ liệu từ bộ sinh có thể dự đoán, số byte trên đĩa **không bằng** entropy thực.

### 3.2. Độ dài không đồng nghĩa entropy

So sánh:

~~~text
Token A (43 ký tự, đoán được):
0000000000000000000000000000000000000000001

Token B (43 ký tự, ví dụ):
mR7L2Vn0kB4sQ8yG1zP5aX9tC6eH3jD7fW2uK0pN4qS

Token C (36 ký tự theo dạng UUIDv4):
xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx
~~~

- **A** quá dễ đoán dù dài 43 ký tự.
- **B** trông giống Base64url ngẫu nhiên, nhưng **chỉ có bằng chứng về thuật toán sinh và nguồn entropy** mới chứng minh được độ mạnh.
- **C** có 36 ký tự bao gồm dấu gạch nối. UUIDv4 chuẩn có **122 bit ngẫu nhiên** vì một số bit được dành cho version/variant; không nên tự xem 36 ký tự là 288 bit entropy hay mặc nhiên dùng UUIDv4 làm bearer access token đáp ứng ngưỡng đoán token của RFC 6749.

Tương tự, định danh có timestamp như ULID có thể có chiều dài tiện dụng nhưng một phần giá trị đã được dùng để biểu diễn thời gian. Nếu dùng trực tiếp làm bearer token, phải đánh giá **số bit thật sự không thể đoán**, không lấy tổng số bit của định dạng làm độ mạnh bảo mật.

### 3.3. Bit bảo mật và kích thước đầu ra mã hóa

Một chuỗi sau mã hóa có thể dài hơn dữ liệu gốc vì các ký tự chỉ mang một số lượng bit thông tin nhất định. **Encoding** thay đổi cách biểu diễn, không tự tạo entropy mới.

Với **N byte ngẫu nhiên**:

~~~text
raw_entropy_bits = 8 * N

hex_characters = 2 * N

base64url_without_padding_characters = ceil((8 * N) / 6)
~~~

Công thức Base64url trên đúng cho trường hợp byte được mã hóa bằng Base64url chuẩn rồi **bỏ padding**. Ký tự cuối có thể không sử dụng đầy đủ 6 bit; vì vậy không được lấy độ dài ký tự nhân 6 để tự kết luận entropy chính xác.

## 4. Chọn cách biểu diễn: Base64url, hex và định dạng khác

Cùng **32 byte ngẫu nhiên**, AS có thể biểu diễn bằng những chuỗi có độ dài khác nhau:

| Dữ liệu sinh ra | Entropy* | Hex | Base64url không padding |
|---|---:|---:|---:|
| 8 byte | 64 bit | 16 ký tự | 11 ký tự |
| 16 byte | 128 bit | 32 ký tự | 22 ký tự |
| 20 byte | 160 bit | 40 ký tự | 27 ký tự |
| 24 byte | 192 bit | 48 ký tự | 32 ký tự |
| 32 byte | 256 bit | 64 ký tự | 43 ký tự |
| 48 byte | 384 bit | 96 ký tự | 64 ký tự |
| 64 byte | 512 bit | 128 ký tự | 86 ký tự |

\*Entropy trong bảng giả định nguồn byte ngẫu nhiên mật mã đều và không thể dự đoán.

### 4.1. Hexadecimal

Mỗi byte được biểu diễn bằng **hai ký tự hex** trong tập 0–9 và a–f. Ví dụ:

~~~text
32 byte ngẫu nhiên -> 64 ký tự hex
~~~

Ưu điểm là dễ đọc, dễ xử lý, ít vấn đề khi truyền qua header. Nhược điểm là chuỗi dài hơn Base64url khi biểu diễn cùng lượng dữ liệu. **Hex không an toàn hơn Base64url** nếu cả hai mã hóa cùng một nguồn ngẫu nhiên mạnh.

### 4.2. Base64url không padding

**Base64url** biểu diễn dữ liệu bằng các ký tự A–Z, a–z, 0–9, dấu gạch ngang và gạch dưới. Khi bỏ padding, 32 byte sinh ngẫu nhiên được biểu diễn bằng **43 ký tự**.

~~~text
32 bytes * 8 bits = 256 bits
Base64url (không padding) = 43 ASCII characters
~~~

Ưu điểm: gọn, thuận tiện truyền trong header HTTP, có thể đưa vào JSON theo cách an toàn về ký tự. Dù vậy, bearer token **không nên đặt trong query string URL**, bất kể bộ ký tự có URL-safe hay không, vì URL dễ đi vào log, lịch sử trình duyệt hoặc telemetry.

Base64url chỉ là **biểu diễn**, **không phải mã hóa bảo mật (encryption)**. Bất kỳ ai cầm token đều có thể chuyển ngược thành byte gốc, nhưng không vì thế mà biết scope hoặc subject: với reference token, byte gốc thường chỉ là giá trị tra cứu.

### 4.3. Có dùng Base62 hoặc bảng chữ cái tùy chỉnh được không?

Có thể, miễn hợp đồng AS/RS và cách truyền token hỗ trợ. Tuy nhiên, việc lấy byte ngẫu nhiên rồi chia dư trực tiếp cho 62 có thể tạo **thiên lệch phân phối** nếu thuật toán không xử lý đúng. Nếu dùng bảng chữ cái không phải lũy thừa của 2, cần **rejection sampling** hoặc thư viện đã được kiểm tra để đảm bảo phân phối mong muốn.

Một chuỗi 22 ký tự Base62 có **dung lượng lý thuyết** khoảng 22 × log2(62) ≈ 131 bit **nếu từng ký tự được chọn đều và độc lập**. Nó không có nghĩa mọi chuỗi 22 ký tự Base62 đều đạt mức ấy; bộ sinh mới là yếu tố quyết định.

Trong đa số ứng dụng, **CSPRNG + Base64url không padding** đơn giản hơn và tránh phải tự viết thuật toán ánh xạ ký tự.

### 4.4. Không suy định dạng từ dấu chấm hoặc độ dài

JWT dạng JWS compact thường có ba phần phân cách bởi dấu chấm, nhưng opaque token có thể có bất cứ biểu diễn nào mà AS và RS thỏa thuận. Một opaque token dài hoặc chứa dấu chấm **không tự biến thành JWT**. Tương tự, JWT dài hơn reference token thông thường nhưng không phải tiêu chí xác minh loại token.

**Cách xác minh** phải đến từ cấu hình tin cậy của Resource Server, không từ heuristics nhìn hình dạng.

## 5. Cần bao nhiêu entropy để chống đoán token?

### 5.1. Phân biệt đoán một token và đoán bất kỳ token đang hoạt động

Kẻ tấn công có thể thử các chuỗi token ngẫu nhiên tại Resource API. Nếu mỗi token có **b bit entropy**, được sinh đều và khó đoán, xác suất đoán đúng **một token cụ thể** sau **q** lần thử độc lập khi q nhỏ hơn rất nhiều so với 2^b có thể xấp xỉ:

~~~text
P_guess_one_token ≈ q / 2^b
~~~

Nếu có **m token đang hoạt động** và mọi token đều có thể được chấp nhận tại cùng một nơi, xác suất đoán trúng **bất kỳ token nào trong tập** có thể xấp xỉ:

~~~text
P_guess_any_active_token ≈ (q * m) / 2^b
~~~

Đây là mô hình đơn giản cho token ngẫu nhiên độc lập, phân phối đều, với các trường hợp đoán trúng hiếm; không phải phép đo của một hệ thống thực tế. Token bị lộ qua log, XSS, mạng hoặc thiết bị bị chiếm quyền **không cần đoán** và nằm ngoài mô hình.

**Ví dụ minh họa:** b = 128 bit, m = 1.000.000 token đang hoạt động, q = 1.000.000.000 lượt thử:

~~~text
P ≈ (10^9 × 10^6) / 2^128
  ≈ 2,9 × 10^-24
~~~

Xác suất rất nhỏ nếu các giả định đúng. **Rate limiting**, phát hiện dò token và phân tách audience tiếp tục giảm khả năng thử nhiều token. Việc chọn 256 bit giúp mở rộng biên an toàn khi quy mô hoặc yêu cầu bảo mật thay đổi.

Không nên dựa vào xác suất nhỏ để bỏ qua kiểm soát truy cập: token có thể bị đánh cắp trực tiếp, bị phát hành sai quyền hoặc bị chấp nhận ở audience không phù hợp.

### 5.2. Xác suất hai token ngẫu nhiên trùng nhau

Một vấn đề khác là **collision** khi AS vô tình tạo hai token có cùng giá trị. Với **n token** sinh độc lập trong không gian có 2^b khả năng, xác suất có ít nhất một cặp trùng khi n nhỏ hơn nhiều so với 2^(b/2) có thể xấp xỉ:

~~~text
P_collision ≈ n * (n - 1) / (2 * 2^b)
~~~

Nếu n = 1.000.000.000 token và b = 128 bit:

~~~text
P_collision ≈ 1,5 × 10^-21
~~~

Đây cũng là xác suất rất nhỏ nhưng **không phải lý do bỏ unique constraint**. Token lookup key phải có cơ chế phát hiện collision và sinh lại an toàn, thay vì ghi đè trạng thái token đã cấp cho Client khác.

**Entropy bảo vệ chống đoán; unique constraint bảo vệ tính nhất quán khi xảy ra trùng hoặc lỗi triển khai.** Hai cơ chế cùng cần thiết.

### 5.3. 128, 160 hay 256 bit?

| Mức | Cách hiểu thực tế với reference token ngẫu nhiên | Lưu ý |
|---|---|---|
| **64 bit** | Quá nhỏ cho access token nhạy cảm hiện đại ở quy mô lớn | Không dùng làm lựa chọn mặc định |
| **122 bit thực** | Trường hợp UUIDv4 chuẩn | Không tự cho là đạt ngưỡng 128 bit |
| **128 bit** | Mốc độ khó đoán rất lớn nếu CSPRNG đúng | Cần xét yêu cầu chuẩn và rủi ro hệ thống |
| **160 bit** | Biên cao hơn, gắn với mức khuyến nghị trong RFC 6749 §10.10 | Base64url chỉ 27 ký tự |
| **256 bit** | Lựa chọn phổ biến cho reference token cần biên bảo mật rộng | Base64url 43 ký tự, vẫn rất gọn |
| **384/512 bit** | Không thường cần thiết chỉ để chống đoán bearer token | Tăng kích thước và chi phí truyền/lưu, không sửa lỗi thiết kế khác |

Không có một con số phù hợp mọi hệ thống. **32 byte ngẫu nhiên (256 bit), mã hóa Base64url 43 ký tự** là một mặc định thực dụng cho nhiều kiến trúc opaque reference token: độ mạnh rất cao mà chuỗi vẫn đủ ngắn để truyền trong HTTP header.

## 6. Cách sinh opaque token có độ dài xác định

### 6.1. Ví dụ Python dùng CSPRNG

Trong Python, mô-đun **secrets** dành cho việc tạo các giá trị ngẫu nhiên mật mã. Ví dụ:

~~~python
import base64
import secrets

def issue_random_opaque_reference() -> str:
    # Sinh 32 byte từ CSPRNG: 256 bit không thể dự đoán nếu nguồn đủ mạnh.
    raw = secrets.token_bytes(32)

    # Biểu diễn Base64url, bỏ padding; 32 byte -> 43 ký tự ASCII.
    token = base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")
    assert len(token) == 43
    return token

opaque_access_token = issue_random_opaque_reference()
~~~

Có thể dùng hàm tiện ích **secrets.token_urlsafe(32)** để sinh dạng Base64url an toàn. Đối số **32** là **số byte ngẫu nhiên**, **không phải số ký tự đầu ra**. Hàm với 32 byte thường tạo chuỗi **43 ký tự**.

Lưu ý trong mã:

- Không dùng **random.random**, timestamp, số thứ tự hoặc UUIDv4 theo giả định rằng số ký tự dài tự động đủ bảo mật.
- Sinh token trên **server đáng tin cậy**; Client không tự tạo access token để AS/RS chấp nhận.
- Không log **opaque_access_token** dù chỉ để debug.
- Không sử dụng assert làm kiểm tra an toàn đầu vào trong production; ở ví dụ này assert chỉ minh họa tính chất cố định của encoding đã chọn.
- Chỉ trả token cho Client **sau khi** AS đã xử lý chính sách phát hành và lưu trạng thái thành công.

### 6.2. Lưu token an toàn để introspection

Một AS quản lý reference token có thể lưu **giá trị dẫn xuất** để tra cứu mà không cần giữ nguyên bearer token thô:

~~~python
import hashlib
import hmac

def token_lookup_digest(opaque_token: str, server_hmac_key: bytes) -> bytes:
    # Khóa HMAC lấy từ kho bí mật; không hardcode trong mã hoặc log.
    return hmac.new(
        server_hmac_key,
        opaque_token.encode("ascii"),
        hashlib.sha256,
    ).digest()
~~~

Khi phát hành, AS có thể tính digest rồi lưu cùng metadata. Khi introspection, AS tính digest của token nhận được và tìm bản ghi phù hợp. Ví dụ mô hình trạng thái:

~~~yaml
token_record:
  lookup_key: "<HMAC-of-access-token>"
  issuer: "https://auth.example.vn"
  client_id: "order-web"
  subject: "user-42"
  audiences: ["orders-api"]
  scopes: ["orders:read"]
  expires_at: "2030-01-01T09:15:00Z"
  status: "active"
~~~

Đây là **schema minh họa**, không phải định dạng chuẩn của OAuth 2.0. AS phải có chiến lược bảo vệ/luân chuyển khóa HMAC, chỉ mục tra cứu duy nhất, quản lý đồng thời và cập nhật trạng thái token. Với token ngẫu nhiên entropy rất cao, một digest mật mã phù hợp cũng có thể được cân nhắc; HMAC thêm lớp bảo vệ khi giá trị trong kho bị lộ.

**Độ dài chuỗi access token** và **độ dài khóa tra cứu lưu trong cơ sở dữ liệu** là hai chuyện khác nhau. AS có thể phát hành 43 ký tự Base64url nhưng lưu digest HMAC-SHA-256 dài 32 byte. RS vẫn gửi token gốc để introspection; nó không tự dùng digest nội bộ làm access token.

### 6.3. Tránh lỗi khi biến đổi token

- Không **cắt bớt** chuỗi ngẫu nhiên sau khi sinh nếu chưa tính lại số bit entropy còn lại.
- Không chuyển token thành **chữ thường** hoặc **chữ hoa**. Base64url phân biệt hoa/thường; biến đổi có thể gây trùng hoặc làm token không hợp lệ.
- Không tự thêm/bỏ ký tự một cách không thống nhất giữa AS và RS.
- Không đưa token đi qua chuyển đổi Unicode bất định nếu hợp đồng yêu cầu ASCII.
- Không lưu token trong cột dữ liệu bị **truncate** hoặc collation không phân biệt chữ hoa/chữ thường.
- Không đổi định dạng phát hành mà bỏ qua khả năng tương thích của Client, Gateway, introspection và dữ liệu đã cấp.

## 7. Độ dài ảnh hưởng thế nào đến HTTP và các hệ thống trung gian?

### 7.1. Bearer token đi qua nhiều tầng

Một access token thường được gửi trong HTTP Authorization header:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer <opaque-access-token>
~~~

Đường đi có thể gồm:

~~~mermaid
flowchart LR
    C["Client"] --> P["Reverse proxy / WAF"]
    P --> G["API Gateway"]
    G --> R["Resource API"]
    R --> A["Introspection tại AS"]
    A --> S[("Token state store")]
~~~

Mỗi tầng có thể áp **giới hạn kích thước header**, giới hạn request line, timeout và quy tắc xử lý ký tự riêng. Nếu AS bất ngờ tăng độ dài token, một tầng cũ có thể từ chối request trước khi nó đến Resource API.

**Không có một giới hạn kích thước HTTP Authorization header cố định phổ quát** cho mọi server, proxy và framework. Cần kiểm tra cấu hình thực tế của toàn tuyến. Chuỗi 43 ký tự hiếm khi là yếu tố chính làm đầy header, nhưng token vài kilobyte hoặc nhiều header/cookie cộng lại có thể vượt giới hạn ở một số hệ thống.

### 7.2. Ký tự được phép khi dùng Bearer

[RFC 6750, mục 2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1) mô tả cú pháp **b64token** cho giá trị Bearer, gồm chữ cái, chữ số và một số dấu câu hợp lệ. **Base64url không padding** dùng bộ ký tự nằm trong phạm vi đó và thuận tiện để truyền.

Không nên chỉ kiểm tra token theo regex tổng quát nếu AS cho phép nhiều định dạng; nhưng nếu **hợp đồng duy nhất** quy định token là 32 byte Base64url không padding thì RS hoặc Gateway có thể áp **độ dài tối đa/định dạng đầu vào** để chống lạm dụng, trước khi gọi introspection.

**Vừa đủ chặt để bảo vệ tài nguyên xử lý, vừa không tự suy token hợp lệ từ regex** là nguyên tắc cần giữ.

### 7.3. Không đặt token trong URL

Dù token dài chỉ 22 hoặc 43 ký tự, gửi qua query string như sau có rủi ro lộ thông tin:

~~~text
GET /orders?access_token=<token>
~~~

URL có thể xuất hiện trong browser history, proxy log, referrer và công cụ quan sát. Nên dùng **Authorization header** cho Bearer token theo thiết kế API phù hợp. Độ dài nhỏ không làm query string an toàn.

## 8. Giới hạn chiều dài đầu vào có giúp chống DoS không?

Có. Một Resource API có thể nhận request chứa:

~~~text
Authorization: Bearer AAAAAAAAAA... (hàng triệu ký tự)
~~~

Nếu middleware vô điều kiện ghi chuỗi vào log, tạo khóa cache, tính hash hoặc gửi introspection, attacker có thể gây tốn CPU, bộ nhớ, băng thông và tăng tải AS. Những biện pháp hợp lý:

1. **Giới hạn tổng kích thước request/header** tại proxy và API server.
2. **Giới hạn độ dài token theo hợp đồng** với AS, kèm một biên tương thích được quản lý rõ ràng.
3. **Từ chối đầu vào không đúng kiểu/cú pháp** trước khi gọi introspection mà không cố giải mã metadata từ chuỗi opaque.
4. **Rate limit** các request không xác thực và giới hạn introspection QPS.
5. **Không dùng raw token làm nhãn metric**, khóa log hoặc key cache dễ đọc.
6. **Phân biệt lỗi đầu vào với lỗi AS** để không tạo vòng retry vô ích.

Ví dụ nếu hệ thống **chỉ phát hành** opaque reference token Base64url từ 32 byte, 43 ký tự là độ dài chuẩn của token mới. Có thể định nghĩa bộ phân tích đầu vào tương thích với những token cũ có định dạng khác trong giai đoạn chuyển đổi và giới hạn tối đa, chẳng hạn 256 ký tự, cho lớp HTTP. Con số **256** là ví dụ chính sách nội bộ, **không phải yêu cầu OAuth**.

### 8.1. Không nên kiểm tra length thay cho introspection

Một token dài đúng 43 ký tự có thể hoàn toàn giả. Một token 43 ký tự hợp lệ vẫn có thể đã hết hạn, bị thu hồi hoặc sai audience. Do đó:

~~~text
length == 43   → chỉ có thể qua bước kiểm tra định dạng đã cấu hình
active == true → phải đến từ nguồn introspection tin cậy
aud/scope/exp  → tiếp tục kiểm tra theo chính sách
quyền dữ liệu  → kiểm tra ở Resource API
~~~

Không trả kết quả “được phép truy cập” chỉ vì token đủ dài hoặc khớp regex. Không tự cố Base64url-decode opaque token để tạo claims.

## 9. Độ dài token và cơ sở dữ liệu

### 9.1. Cần lưu metadata, không chỉ token

Một hệ thống reference token cần quản lý những thông tin như:

| Trường quản lý | Mục đích |
|---|---|
| **lookup_key** | Tra bản ghi bằng giá trị dẫn xuất từ token |
| **client_id / subject** | Client/chủ thể gắn với token |
| **issuer** | AS cấp token |
| **audience** | RS/token recipient được cho phép |
| **scope** | Quyền OAuth đã cấp |
| **issued_at / expires_at** | Mốc thời gian hiệu lực |
| **status / revoked_at** | Phản ánh vô hiệu hóa trước hạn |
| **grant_reference** | Liên kết với grant/refresh token nếu cần |
| **sender_constraint** | Dữ liệu ràng buộc người gửi, nếu có |

Một token dài hơn không làm những metadata này “tự xuất hiện” trong chuỗi opaque. AS vẫn phải có hợp đồng quản lý trạng thái và introspection.

### 9.2. Chọn kiểu dữ liệu và chỉ mục đúng

Các lỗi thường gặp:

- Cột chỉ cho **32 ký tự** nhưng AS cấp token **43 ký tự**, dẫn tới truncate hoặc lỗi ghi.
- Cột dùng collation **case-insensitive**, làm hai token Base64url khác hoa/thường bị coi là bằng nhau.
- Chỉ mục trên token thô khiến token xuất hiện trong bản dump, truy vấn, logs hoặc công cụ quản trị không được bảo vệ.
- Khóa tra cứu không có unique constraint, làm dữ liệu token bị ghi đè khi xảy ra va chạm hoặc lỗi lập trình.
- Hệ thống đổi từ Base64url sang JWT/opaque khác nhưng chưa cập nhật giới hạn dữ liệu ở Gateway, kho lưu trữ hoặc Client.

Nếu lưu digest nhị phân 32 byte, có thể chọn cột nhị phân có độ dài phù hợp và unique index, thay vì dùng VARCHAR token thô. **Kiểu lưu trữ đúng** phụ thuộc cách sinh và tra cứu cụ thể; không có schema database chung được OAuth bắt buộc.

### 9.3. Tác động đến hiệu năng và chi phí

Cùng mức entropy, Base64url ngắn hơn hex nên có thể giảm dung lượng header hoặc log vô tình chứa token. Tuy nhiên, hệ thống không nên chọn độ dài chỉ dựa trên vài chục byte tiết kiệm được:

- **Introspection latency** và số lần cache miss thường có tác động lớn hơn vài ký tự token.
- **Thời hạn và thu hồi** ảnh hưởng rủi ro và tải hệ thống nhiều hơn việc token dài 43 hay 64 ký tự.
- **Rò rỉ token trong log** là vấn đề nghiêm trọng dù chuỗi dài hay ngắn.
- **Scope/audience** và quyền nghiệp vụ mới quyết định token được phép làm gì.

Tối ưu độ dài phải giữ nguyên độ khó đoán và khả năng tương thích, không làm giảm các kiểm soát cốt lõi.

## 10. Độ dài token tác động gì đến introspection và cache?

### 10.1. Resource Server không diễn giải token

Với opaque token, Resource Server chỉ mang token tới AS hoặc tra cứu một nguồn tin cậy tương đương:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as Resource Server
    participant K as Cache introspection
    participant A as Authorization Server

    C->>R: API request + opaque access token
    R->>R: Kiểm tra giới hạn kích thước đầu vào
    R->>K: Tra metadata theo token và ngữ cảnh
    alt Cache còn hiệu lực
        K-->>R: Metadata đã xác minh
    else Cache miss
        R->>A: POST /introspect (RS xác thực)
        A-->>R: active và metadata nếu có
        R->>K: Lưu cache với TTL có giới hạn
    end
    R->>R: Kiểm tra active, exp, audience, scope
    R->>R: Kiểm tra quyền trên tài nguyên
    R-->>C: Cho phép hoặc từ chối
~~~

Độ dài đầu vào có thể là kiểm tra ban đầu để ngăn dữ liệu bất thường, nhưng **chỉ AS và dữ liệu xác minh tin cậy mới cho biết token đang hoạt động**.

Phản hồi introspection minh họa:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "client_id": "order-web",
  "sub": "user-42",
  "exp": 1893456000
}
~~~

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), **active** là trường bắt buộc trong phản hồi introspection; các metadata như **scope**, **aud** và **exp** có thể vắng mặt tùy AS. Nếu policy của RS cần audience, scope hay thời hạn, RS phải nhận dữ liệu tin cậy tương ứng hoặc một ràng buộc thay thế được thỏa thuận; không mặc nhiên bỏ qua vì token có độ dài hợp lệ.

### 10.2. Cache key không nên chứa raw bearer token

Khi cache introspection, một lựa chọn là tính khóa định danh bằng HMAC của token gốc với secret của hệ thống, gắn thêm ngữ cảnh:

~~~text
cache_key = HMAC(cache_key_secret, raw_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

HMAC chỉ là minh họa cho phép dẫn xuất khóa; mã hóa và cách ghép chính xác phải tránh nhập nhằng giữa các trường. Với hệ thống có nhiều AS, không được sử dụng kết quả introspection của issuer này cho issuer khác dù chuỗi token trùng.

Không dùng **vài ký tự đầu** token làm cache key. Tiền tố rút ngắn có nguy cơ va chạm, làm trả metadata sai token và rò rỉ một phần credential.

### 10.3. TTL cache hoàn toàn khác độ dài token

Một token ngẫu nhiên 256 bit không sống lâu hơn token 128 bit chỉ vì nó dài hơn. **Độ mạnh chống đoán** và **thời hạn** là hai thuộc tính khác nhau.

Nếu introspection trả **exp**, TTL của cache tích cực nên được giới hạn:

~~~text
positive_cache_TTL <= min(
    maximum_policy_TTL,
    remaining_lifetime_until_exp
)
~~~

Cần xét biên lệch đồng hồ; RS cũng nên kiểm tra exp khi đưa ra quyết định. Khi AS thu hồi token trước hạn, cache **active = true** có thể còn cũ cho đến khi hết TTL hoặc nhận sự kiện xóa cache. Không thể khắc phục độ trễ thu hồi chỉ bằng cách tăng độ dài token.

### 10.4. AS hoặc mạng lỗi

Nếu introspection timeout mà không có metadata đã xác minh còn hợp lệ, Resource Server phải **fail closed** và từ chối quyền truy cập, có thể trả lỗi hạ tầng tạm thời thích hợp. Không được coi “token đủ dài, trông ngẫu nhiên” là lý do cho phép truy cập khi AS không sẵn sàng.

**Tăng entropy** giảm rủi ro đoán token; **thiết kế chịu lỗi** giải quyết phụ thuộc introspection; **TTL/invalidation** giải quyết cửa sổ thu hồi; **scope/audience** giới hạn quyền. Mỗi cơ chế xử lý một rủi ro khác nhau.

## 11. Vì sao không nên chọn token cực dài hoặc cực ngắn?

| Phương án | Lợi ích | Rủi ro/chi phí |
|---|---|---|
| Token quá ngắn hoặc entropy thấp | Ít byte | Dễ đoán hơn, nguy cơ collision và không đạt yêu cầu bảo mật |
| 16 byte ngẫu nhiên / 22 Base64url ký tự | 128 bit, gọn | Cần đánh giá mức bảo đảm, quy mô và khuyến nghị độ mạnh cao hơn |
| 20 byte ngẫu nhiên / 27 ký tự | 160 bit | Biên chống đoán cao hơn với chi phí rất nhỏ |
| **32 byte ngẫu nhiên / 43 ký tự** | **256 bit, gọn và biên an toàn rộng** | Cần CSPRNG, storage và AS introspection đúng |
| 64 byte ngẫu nhiên / 86 ký tự | 512 bit | Thường không giải quyết thêm rủi ro thực tế ngoài lựa chọn 256 bit |
| Vài KB token ngẫu nhiên | Lượng dữ liệu lớn | Tăng chi phí header/storage; có thể gặp giới hạn hệ thống trung gian |

**Lựa chọn mặc định hợp lý trong nhiều hệ thống:** 32 byte CSPRNG và mã hóa Base64url không padding. Nhưng việc dùng 256 bit **không bù đắp** cho token bị log ra ngoài, cấp scope quá rộng, không kiểm tra audience, hoặc cho phép request khi AS gặp lỗi.

Độ dài tối ưu là **đủ mạnh để chống đoán, đơn giản để xử lý và phù hợp hợp đồng hệ thống**.

## 12. Thay đổi độ dài token mà không làm hỏng hệ thống

Giả sử phiên bản AS cũ cấp token **20 byte Base64url, 27 ký tự** và phiên bản mới muốn cấp **32 byte, 43 ký tự**. Khi chuyển đổi, cần kiểm tra:

1. **Client:** có lưu token vào biến/cột giới hạn 27 ký tự không? Có thư viện nào tự kiểm tra chiều dài cũ không?
2. **API Gateway/RS:** middleware có regex chỉ cho 27 ký tự không? Có hệ thống nào cắt token khi đi qua header không?
3. **AS/token store:** lookup key, chỉ mục, chiều dài cột và cách dẫn xuất digest có còn tương thích không?
4. **Introspection:** có xác minh được cả token cũ còn hiệu lực và token mới mà không nhầm định dạng không?
5. **Cache:** cache key có phân biệt token đầy đủ và issuer/audience không?
6. **Telemetry:** có thống kê mã lỗi do sai định dạng để theo dõi rollout mà không ghi raw token không?
7. **Vòng đời:** token cũ hết hạn hoặc bị thu hồi theo chính sách; không vô tình vô hiệu hóa hết phiên nếu không có chủ đích.
8. **Khả năng quay về phiên bản cũ:** nếu AS rollback, node cũ có hiểu token mới đã cấp hay không? Cần kế hoạch tương thích hoặc giới hạn rollout rõ ràng.

Một rollout an toàn thường cho hệ thống **chấp nhận và introspect đúng token cũ còn hiệu lực** trong thời gian chuyển đổi, đồng thời phát hành token theo định dạng mới, sau đó loại bỏ quy tắc cũ khi toàn bộ token cũ đã hết hạn hoặc bị thu hồi. Không thay đổi ngầm giao diện phát hành token mà không kiểm thử.

## 13. Kiểm thử độ dài và tính an toàn

### 13.1. Kiểm thử phía Authorization Server

| Kịch bản | Kết quả cần đạt |
|---|---|
| Sinh 32 byte CSPRNG, mã hóa Base64url không padding | Token mới có 43 ký tự ASCII |
| Sinh 20 byte CSPRNG | Token có 27 ký tự Base64url |
| Sinh nhiều token liên tiếp | Không có trùng trong mẫu kiểm thử; kho lưu có unique constraint |
| Bộ sinh CSPRNG lỗi | Không phát hành token bằng random không an toàn |
| Token lookup key trùng | Không ghi đè bản ghi; xử lý va chạm an toàn |
| Không lưu được metadata token | Không trả access token như đã cấp thành công |
| Lộ database chỉ có lookup digest | Không có raw bearer token lưu tùy tiện |
| Token bị thu hồi | Introspection mới phản ánh token inactive theo hợp đồng |
| Token hết hạn | AS không tiếp tục công nhận token active |
| Token cấp cho orders-api | Không được chấp nhận tại payments-api nếu sai audience |

**Lưu ý:** Sinh thử 10.000 token không trùng **không chứng minh entropy 256 bit**. Cần kiểm tra rằng mã sử dụng CSPRNG đúng API, seed và cách vận hành an toàn; thống kê mẫu nhỏ không thể chứng minh mức bảo mật mật mã.

### 13.2. Kiểm thử phía Resource Server và đường truyền

| Đầu vào | Kỳ vọng |
|---|---|
| Token đúng chiều dài nhưng giá trị hoàn toàn giả | Từ chối sau xác minh; length không quyết định hiệu lực |
| Token hợp lệ nhưng ngắn hơn định dạng mới | Hỗ trợ hoặc từ chối theo chính sách tương thích đã công bố |
| Token dài quá hạn mức hệ thống | Từ chối sớm, không đưa chuỗi cực lớn tới introspection |
| Token có ký tự không thuộc bộ ký tự được phép | Từ chối đúng cú pháp theo hợp đồng |
| Token bị biến thành chữ thường | Không được nhận như token ban đầu |
| Cache key chỉ chứa tiền tố | Phải phát hiện lỗi thiết kế và sửa trước production |
| Cache active nhưng exp đã qua | Từ chối dù entry cache còn tồn tại |
| AS timeout và không có cache hợp lệ | Fail closed; không dựa vào độ dài token |
| Token active, sai audience | Từ chối |
| Token active, thiếu scope | Từ chối thao tác không được cấp |
| Token đúng audience/scope nhưng sai quyền đối tượng | Từ chối theo chính sách dữ liệu |
| Proxy có giới hạn header thấp | Xác nhận chiều dài token thực tế vẫn được truyền nguyên vẹn |
| Thay token 27 → 43 ký tự | Kiểm tra tương thích Client, Gateway, RS, AS và storage |

### 13.3. Không dùng thử nghiệm ngẫu nhiên làm bằng chứng duy nhất

Kiểm thử phân phối ký tự có thể giúp phát hiện lỗi rất thô như luôn tạo token giống nhau, nhưng không thay thế **review cơ chế sinh số ngẫu nhiên**. Một bộ sinh yếu có thể trông phân phối đều trong hàng nghìn mẫu mà vẫn dự đoán được khi biết seed hoặc trạng thái.

Nên kiểm thử theo **hợp đồng định dạng**, kiểm tra nguồn CSPRNG và triển khai bảo vệ trạng thái; không cố “chứng minh token ngẫu nhiên” chỉ bằng một biểu đồ tần suất ký tự.

## 14. Tình huống tổng hợp: chuỗi dài nhưng hệ thống vẫn không an toàn

Một đội phát triển phát hành token bằng cách ghép:

~~~text
"token_" + user_id + "_" + current_timestamp_millis
~~~

Chuỗi có thể dài 40–60 ký tự; nhóm cho rằng “dài hơn JWT id nên an toàn”. Họ đặt TTL 24 giờ, cho phép API sử dụng bất kỳ token nào có tiền tố **token_**, không kiểm tra audience và chỉ kiểm tra trạng thái khi token được dùng lần đầu. Sau đó, một token bị lộ trong log.

**Có nhiều lỗi độc lập:**

1. **Token đoán được:** user_id và timestamp không phải 256 bit entropy dù chuỗi dài.
2. **Token lộ trong log:** ngay cả token ngẫu nhiên mạnh cũng có thể bị phát lại nếu là bearer.
3. **Audience không được kiểm tra:** token được dùng sai API.
4. **Thời hạn dài:** tăng thời gian kẻ tấn công có thể sử dụng token bị lộ.
5. **Cache không giới hạn:** RS có thể chấp nhận token bị thu hồi hoặc hết hạn.
6. **Dựa vào tiền tố:** tiền tố chỉ phản ánh định dạng, không chứng minh hiệu lực.

**Thiết kế lại:**

- AS sinh **32 byte bằng CSPRNG**, biểu diễn Base64url thành **43 ký tự**.
- Token lookup key duy nhất, metadata được lưu an toàn: Client, subject, scope, audience, exp, status.
- AS chỉ cấp quyền được chứng minh theo grant và chính sách.
- RS gọi introspection hoặc dùng cache metadata đã xác minh còn hiệu lực.
- RS kiểm tra audience, scope, thời hạn và quyền đối tượng.
- Cache TTL giới hạn bởi exp và mục tiêu thu hồi; khi AS lỗi, RS fail closed.
- Token, refresh token và Client secret được loại khỏi log/telemetry.

**Bài học:** độ dài là một **thuộc tính của định dạng và độ mạnh chống đoán**, không phải bằng chứng tổng quát rằng hệ thống token an toàn.

## 15. Checklist lựa chọn độ dài opaque token

- [ ] Xác định loại token đang thiết kế: opaque reference token ngẫu nhiên hay cấu trúc nội bộ khác.
- [ ] Đặt mục tiêu **entropy** trước khi chọn số ký tự.
- [ ] Đối chiếu yêu cầu chống đoán trong RFC 6749 §10.10 và threat model thực tế.
- [ ] Dùng **CSPRNG** và nguồn entropy đáng tin cậy; không dùng timestamp, ID tuần tự hoặc bộ sinh random thông thường.
- [ ] Cân nhắc **32 byte ngẫu nhiên / 43 ký tự Base64url** làm mặc định thực dụng.
- [ ] Hiểu encoding chỉ đổi độ dài biểu diễn, không tạo thêm entropy.
- [ ] Không suy độ an toàn từ độ dài chuỗi, dấu chấm, hoặc vẻ ngoài ngẫu nhiên.
- [ ] Có cơ chế tránh collision và unique constraint cho token lookup key.
- [ ] Bảo vệ token như bearer credential; không lưu/log raw token ở nơi không cần thiết.
- [ ] Kiểm tra cột DB, chỉ mục, collation, HTTP header limit và Gateway khi thay đổi độ dài.
- [ ] Đặt giới hạn đầu vào tránh DoS nhưng vẫn phù hợp hợp đồng và token cũ còn hiệu lực.
- [ ] Resource Server vẫn xác minh **active, audience, scope, thời hạn và quyền dữ liệu** bằng nguồn tin cậy.
- [ ] Cache introspection không vượt thời hạn token; có quy tắc thu hồi và fail closed.
- [ ] Kiểm thử đổi phiên bản format, tính nhất quán AS–RS và proxy truyền token nguyên vẹn.
- [ ] Không dùng độ dài token để thay thế rate limiting, quản lý session/refresh token và phát hiện lộ credential.

## 16. Câu hỏi tự kiểm tra

1. Một opaque token có 43 ký tự Base64url có chắc chắn mang 256 bit entropy không? Điều kiện nào phải đúng?
2. Vì sao 32 byte ngẫu nhiên có thể được biểu diễn thành 43 ký tự Base64url hoặc 64 ký tự hex?
3. 128 bit entropy khác với 128 ký tự như thế nào?
4. Vì sao UUIDv4 36 ký tự không tương đương 288 bit ngẫu nhiên?
5. Base64url có che nội dung bí mật như encryption không?
6. Vì sao token rất dài vẫn có thể bị đoán nếu sinh bằng timestamp và user ID?
7. Xác suất collision khác xác suất kẻ tấn công đoán trúng một token đang hoạt động ở chỗ nào?
8. Khi đổi token từ 27 sang 43 ký tự, những lớp hệ thống nào có thể bị lỗi?
9. Vì sao RS chỉ kiểm tra độ dài token là chưa đủ để cấp quyền truy cập API?
10. TTL cache introspection có liên hệ gì với độ dài token không?
11. Nếu AS mất kết nối, RS có được cho phép token vì nó có đúng 43 ký tự không?
12. Một access token đủ mạnh nhưng bị ghi trong access log có còn bảo vệ được khỏi replay không?

**Ghi nhớ:** Độ dài an toàn của **opaque access token** phải bắt đầu từ **số bit không thể dự đoán**, sau đó mới đến **số ký tự do encoding tạo ra**. Với reference token ngẫu nhiên, **32 byte CSPRNG → 256 bit entropy → 43 ký tự Base64url không padding** là một lựa chọn thực dụng. Dù token dài bao nhiêu, **Resource Server vẫn phải xác minh qua introspection hoặc nguồn tin cậy, kiểm tra scope/audience/thời hạn/quyền và xử lý thu hồi, caching, sự cố an toàn**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework, §10.10](https://www.rfc-editor.org/rfc/rfc6749#section-10.10): yêu cầu chống đoán token và credential được sinh.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage, §2.1](https://www.rfc-editor.org/rfc/rfc6750#section-2.1): cú pháp trình Bearer token qua HTTP Authorization header.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS xác minh opaque token qua active và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc token với tài nguyên/audience dự kiến.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): hướng dẫn hiện đại về bảo vệ access token và Client.
- [Python secrets — Generate secure random numbers for managing secrets](https://docs.python.org/3/library/secrets.html): ví dụ về CSPRNG và token_urlsafe cho mục đích bảo mật.
