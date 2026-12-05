# Khác nhau về riêng tư

## 1. Vì sao quyền riêng tư là điểm khác biệt quan trọng?

Trong OAuth 2.0, **access token** là thông tin mà client trình cho Resource Server (RS) để gọi API được bảo vệ. Có hai cách biểu diễn thường gặp:

- **Opaque access token:** RS không thể tự đọc được các claim từ chuỗi token; với kiểu triển khai *reference token* phổ biến, chuỗi chỉ là định danh ngẫu nhiên để tra cứu trạng thái tại Authorization Server (AS).
- **JWT access token có chữ ký:** RS có thể đọc các claim trong payload và xác minh chữ ký, issuer, audience, thời hạn cùng các quy tắc khác mà không nhất thiết hỏi AS trong mỗi request.

Hai lựa chọn này tạo ra **mức độ lộ metadata khác nhau**. Người nắm một JWT đã ký, nhưng **không mã hóa**, thường có thể đọc payload chứa `sub`, `scope`, `aud` hoặc các claim tùy biến. Người nắm opaque reference token thường **không thể nhìn vào chuỗi token để đọc những thông tin đó**. Tuy vậy, **cả hai đều có thể là Bearer token**: đánh cắp chuỗi token vẫn có thể cho phép kẻ tấn công gọi API khi token còn hiệu lực.

Ví dụ: một ứng dụng bán hàng có token cấp quyền `orders.read` cho Orders API. Nếu token JWT còn chứa email, tên, nhóm khách hàng hoặc mã nhân viên, các bên giữ token có thể đọc thêm những dữ liệu không cần thiết cho việc gọi API. Nếu AS chỉ cấp opaque token ngẫu nhiên, những thông tin này không xuất hiện ngay trong chuỗi; RS chỉ nhận metadata cần thiết khi thực hiện introspection được kiểm soát.

**Kết luận ban đầu cần phân biệt:** opaque giúp **hạn chế việc tiết lộ claim qua chính chuỗi token**, nhưng không tự động bảo đảm ẩn danh, không ngăn rò rỉ Bearer token và không loại bỏ các rủi ro riêng tư tại AS, RS, gateway, cache hay hệ thống log.

## 2. Phân biệt ba khái niệm: opaque, JWT ký số và JWT mã hóa

Các từ *opaque*, *signed* và *encrypted* không mô tả cùng một thuộc tính.

| Hình thức | Người chỉ có chuỗi token đọc được claim không? | Cách bên nhận kiểm tra điển hình | Lưu ý riêng tư |
| --- | --- | --- | --- |
| **Opaque reference token** | Thường không, vì chuỗi không chứa claim có thể diễn giải | RS hỏi AS qua introspection hoặc cơ chế kiểm tra được tin cậy | Metadata có thể lộ qua phản hồi introspection, cache hoặc kho dữ liệu phía AS |
| **JWT ký số (JWS)** | **Có**, nếu token chứa payload JSON thông thường, được mã hóa Base64url và không mã hóa bí mật | RS kiểm tra chữ ký và claim theo chính sách | Chữ ký bảo vệ **tính toàn vẹn**, không bảo vệ **bí mật nội dung** |
| **JWT mã hóa (JWE)** | Bên không có khóa giải mã không đọc được payload | Bên nhận giải mã, rồi kiểm tra cấu trúc và các bảo đảm bảo mật thích hợp | Bên có khóa vẫn thấy claim; header và metadata ngoài ciphertext có thể tiết lộ thông tin |

Một JWT có thể được ký, mã hóa hoặc được lồng ghép theo những cấu trúc thích hợp. Vì thế câu “JWT luôn lộ toàn bộ payload” chỉ đúng trong ngữ cảnh **JWT có chữ ký và payload chưa mã hóa**, không phải mọi loại JWT.

Đối với OAuth 2.0, opaque cũng không đồng nghĩa với *token được mã hóa*. Một chuỗi ngẫu nhiên làm tham chiếu đến bản ghi tại AS không có payload để client giải mã. Ngược lại, một JWE có thể trông như chuỗi khó đọc đối với bên không giữ khóa, nhưng vẫn là token có cấu trúc và cơ chế xử lý mật mã khác reference token.

### Vì sao Base64url không phải mã hóa bảo mật?

JWT JWS dạng compact thường có ba phần:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Hai phần đầu là **mã hóa biểu diễn** để đưa byte vào chuỗi an toàn, không phải mã hóa giữ bí mật. Không cần biết khóa ký để giải mã Base64url và xem JSON trong payload. Khóa hoặc public key dùng để **xác minh chữ ký**; chữ ký hợp lệ chỉ cho biết token được ký bởi khóa tin cậy và nội dung chưa bị sửa theo thuật toán đã chấp nhận.

Ví dụ payload **minh họa, không phải token thật**:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "customer-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "email": "alice@example.invalid",
  "customer_tier": "premium",
  "exp": 1893456000
}
~~~

Nếu JSON này nằm trong phần payload của JWT có chữ ký nhưng chưa mã hóa, bên giữ token có thể đọc email và phân hạng khách hàng, dù không có quyền sửa token để tạo chữ ký hợp lệ. **Việc đọc được payload cũng không chứng minh nội dung đáng tin:** trước khi dựa vào claim, RS vẫn phải xác minh chữ ký, issuer, audience, thời hạn và chính sách token.

Trong nhiều API, RS chỉ cần một mã chủ thể không mang ý nghĩa trực tiếp, audience và scope. `email` hoặc `customer_tier` có thể là dữ liệu dư thừa, tăng chi phí riêng tư và độ khó kiểm soát bản sao.

## 3. Ai có thể biết những gì từ token?

Quyền riêng tư phụ thuộc vào **ai nhìn thấy token và dữ liệu liên quan**, không chỉ định dạng. Bảng sau giả định dùng **opaque reference token** hoặc **JWT JWS có chữ ký, không mã hóa**; token đều được truyền qua HTTPS.

| Bên tham gia | Khi dùng opaque reference token | Khi dùng JWT JWS |
| --- | --- | --- |
| **Authorization Server** | Biết trạng thái, chủ thể, client, scope, audience và metadata trong kho cấp phát | Biết những claim nó đã đưa vào JWT, và có thể có thêm bản ghi grant/trạng thái |
| **Client nhận access token** | Cầm chuỗi token nhưng thường không tự giải mã claim từ chuỗi | Có thể đọc claim trong payload dù client không được phép tin vào chúng để tự phân quyền |
| **Resource Server hợp lệ** | Biết metadata AS trả về qua introspection hoặc cơ chế kiểm tra được cấp quyền | Đọc claim sau khi kiểm tra mật mã và chính sách |
| **Gateway, proxy, APM hoặc log có quyền thấy header** | Có thể thấy token gốc nếu cấu hình sai; khó tự đọc claim từ chuỗi | Có thể thấy token gốc **và** giải mã payload nếu đã giữ chuỗi |
| **Bên bị lộ bản sao token** | Thường không đọc metadata trực tiếp, nhưng vẫn có thể dùng token như credential | Có thể đọc claim chưa mã hóa và có thể dùng token như credential |
| **AS theo dõi introspection** | Có thể biết RS nào kiểm tra token nào và thời điểm kiểm tra, theo từng lần gọi | Không nhất thiết biết mỗi lần RS sử dụng token nếu RS xác minh JWT offline |

AS **không mặc nhiên nhìn thấy URL, method hay toàn bộ hành vi người dùng** chỉ từ một yêu cầu introspection thông thường: RFC 7662 chủ yếu truyền token và gợi ý loại token. Tuy nhiên, AS có thể thấy *token nào được RS nào hỏi vào thời điểm nào*, qua đó suy ra một phần mẫu sử dụng nếu việc kiểm tra diễn ra thường xuyên.

Sự khác nhau giữa client, gateway và RS cũng rất quan trọng:

- **Client** phải giữ access token để trình cho API; nó không nên phụ thuộc vào các claim JWT riêng của AS như giao diện dữ liệu người dùng.
- **Gateway/proxy** có thể nhìn thấy header `Authorization` nếu tham gia kết thúc TLS hoặc xử lý request. Cấu hình che log sai làm token lọt vào trace, dashboard, ticket hỗ trợ hoặc bản sao lưu.
- **RS** được phép xem thông tin cần thiết để quyết định truy cập, nhưng không nhất thiết cần email, số điện thoại hoặc toàn bộ danh sách vai trò của chủ thể.

Với TLS được cấu hình đúng, bên nghe lén **không có khả năng đọc nội dung request trên đường truyền** chỉ vì token là JWT. Rủi ro ở đây tập trung vào những thành phần **đã có quyền tiếp cận token hoặc lưu bản sao của nó**, cũng như trường hợp TLS hoặc ứng dụng bị xâm phạm.

## 4. Luồng truy cập nào làm metadata xuất hiện?

~~~mermaid
flowchart LR
    C[Client giữ access token]
    RS[Orders API]
    AS[Authorization Server]
    D[(Token Store)]

    C -->|Bearer opaque token| RS
    RS -->|Introspection: token, xác thực RS| AS
    AS --> D
    AS -->|active, aud, scope, sub...| RS
    RS -->|Quyết định quyền trên đơn hàng| RS
~~~

Với **opaque reference token**, RS chỉ biết trạng thái sau khi hỏi AS hoặc tra cứu qua cơ chế đáng tin cậy. Metadata có thể được **lọc theo Resource Server**: Orders API chỉ nhận dữ liệu cần cho chính Orders API; dịch vụ khác không nên lấy thông tin tài khoản không thuộc phạm vi ủy quyền.

Với **JWT JWS**, AS đóng gói claim vào payload trước khi phát hành:

~~~mermaid
flowchart LR
    AS[Authorization Server]
    C[Client giữ JWT]
    RS[Orders API]
    K[Khóa xác minh đáng tin cậy]

    AS -->|JWT chứa claim đã ký| C
    C -->|Bearer JWT| RS
    K -->|Public key / thông tin khóa| RS
    RS -->|Xác minh chữ ký, claim, policy| RS
~~~

Ở luồng JWT này, RS có thể kiểm tra offline sau khi có khóa xác minh đáng tin cậy. Đổi lại, **những claim đã đặt vào token sẽ đi cùng token đến các thành phần giữ chuỗi**, kể cả thành phần không cần biết toàn bộ nội dung.

**Lưu ý:** JWT vẫn có thể được introspect nếu AS và RS thiết kế như vậy; opaque cũng có thể được kiểm tra bằng cơ chế riêng khác RFC 7662. Đây là hai mô hình phổ biến để thấy rõ ranh giới tiết lộ dữ liệu, không phải giới hạn bắt buộc của mọi hệ thống.

## 5. Rủi ro riêng tư điển hình khi chọn JWT JWS

### 5.1. Claim chứa thông tin nhận dạng trực tiếp

Các claim như `email`, tên thật, số điện thoại, địa chỉ, ngày sinh, số định danh khách hàng hoặc thông tin thanh toán có thể trở thành dữ liệu bị sao chép theo token. Nếu client, gateway, service mesh hoặc hệ thống log giữ token, dữ liệu đó cũng có thể bị truy cập bởi người có quyền đọc các bản sao.

**Không đặt dữ liệu cá nhân vào JWT chỉ để tránh một truy vấn DB.** Nếu một API cần profile người dùng, có thể tra cứu dữ liệu đó qua dịch vụ phù hợp và quyền truy cập riêng, thay vì gửi toàn bộ profile trong access token đến mọi thành phần trung gian.

### 5.2. Claim nhạy cảm dù không phải tên người

Ngay cả không chứa email, payload JWT vẫn có thể bộc lộ ngữ cảnh:

~~~json
{
  "sub": "user-42",
  "scope": "payroll.read medical-records.read",
  "tenant_id": "tenant-777",
  "department": "finance",
  "aud": "https://api.example.com/hr"
}
~~~

Ví dụ chỉ minh họa khả năng suy luận: tên scope có thể tiết lộ hệ thống hoặc loại dữ liệu mà chủ thể được cấp quyền truy cập. `tenant_id`, `department` hoặc `aud` có thể giúp suy đoán người dùng thuộc nhóm tổ chức nào. Dùng tên scope tối giản có ý nghĩa rõ cho kiểm soát quyền và tránh đưa phân loại nội bộ không cần thiết vào token.

### 5.3. Liên kết hoạt động xuyên hệ thống

Nếu cùng một giá trị `sub` ổn định xuất hiện trong JWT gửi cho nhiều API, các bên có dữ liệu đó **có thể đối chiếu hoạt động của cùng một chủ thể**. `jti`, mã thiết bị, mã tenant hoặc claim tùy biến cũng có thể trở thành chỉ dấu liên kết.

Cách giảm rủi ro là dùng audience thích hợp, hạn chế chia sẻ token giữa các API, cân nhắc **định danh giả danh theo từng audience hoặc từng Resource Server** khi AS/RS hỗ trợ, và chỉ đưa vào token những claim có mục đích rõ.

Opaque reference token cũng có thể bị liên kết: nếu **cùng chuỗi token** đi qua nhiều dịch vụ và bị ghi log, các dịch vụ vẫn có thể nhận ra nó là cùng token. Opaque chỉ che claim khỏi người đọc chuỗi; nó **không xóa dấu vết liên kết của một định danh ổn định**.

### 5.4. Thông tin đã phát hành khó thu hồi khỏi các bản sao

Nếu JWT có claim đã bị sửa tại nguồn, payload của token **đã phát hành** vẫn giữ giá trị cũ cho đến khi hết hạn hoặc được thay thế. Sửa dữ liệu hồ sơ người dùng không tự thay đổi JWT đang lưu ở client, log hoặc cache.

Với opaque reference token, AS có thể đổi metadata ở kho trung tâm và áp dụng thay đổi cho **những lần introspection mới**; các RS dùng cache vẫn có độ trễ cập nhật. Dù vậy, thông tin đã từng được tiết lộ trong **phản hồi introspection và log của RS** không biến mất chỉ vì AS sửa bản ghi.

## 6. Rủi ro riêng tư vẫn tồn tại với opaque token

Chuyển từ JWT sang opaque chỉ làm thay đổi **nơi dữ liệu được lưu và tiết lộ**. Những rủi ro sau vẫn cần được quản lý.

### 6.1. Introspection trả quá nhiều metadata

RS có thể nhận phản hồi giống:

~~~json
{
  "active": true,
  "sub": "customer-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "email": "alice@example.invalid",
  "phone_number": "+00-000-0000",
  "exp": 1893456000
}
~~~

Nếu Orders API chỉ cần `sub`, `scope` và `aud` để kiểm tra truy cập, việc trả thêm email và số điện thoại là **lộ thông tin không cần thiết**, dù chuỗi opaque ban đầu không chứa các trường đó. Những metadata bổ sung trong ví dụ là **mở rộng tùy triển khai**, không phải các trường bắt buộc của RFC 7662.

AS nên **xác thực và phân quyền bên gọi introspection**, giới hạn thông tin trả về theo mục đích của RS; với token không hoạt động hoặc RS không được phép biết trạng thái, phản hồi tối thiểu thường là:

~~~json
{"active": false}
~~~

`active` là Boolean cốt lõi của RFC 7662. Không dùng trạng thái HTTP 200 của introspection làm bằng chứng token còn hiệu lực: HTTP 200 cũng có thể chứa `active: false`.

### 6.2. Authorization Server nhìn thấy hoạt động xác minh

Nếu RS gọi introspection mỗi lần nhận request, AS có thể ghi nhận **thời điểm và RS nào xác minh một token**. Điều này hữu ích cho phát hiện bất thường và thu hồi, nhưng đồng thời tạo ra kho dữ liệu vận hành có thể tiết lộ mẫu truy cập.

Cần quy định **mục đích giám sát, quyền truy cập log, thời hạn lưu, tối thiểu hóa thông tin** và tránh thu thập thông số request không cần thiết. Cache introspection có thể làm giảm số lần AS quan sát, nhưng đánh đổi với độ tươi của quyết định thu hồi.

### 6.3. Token Store tập trung chứa dữ liệu nhạy cảm

Với reference token, AS thường lưu metadata về chủ thể, client, scope, audience, hạn dùng và trạng thái. Điều này tạo ra tập dữ liệu tập trung cần được bảo vệ:

- Giới hạn người và dịch vụ có thể đọc token metadata; tách quyền vận hành, quyền phát hành và quyền introspect.
- Mã hóa khi lưu/truyền, quản lý khóa và kiểm soát sao lưu.
- Cân nhắc lưu **digest hoặc HMAC của token** làm chỉ mục thay vì lưu nguyên bearer token có thể dùng ngay.
- Áp dụng chính sách xóa/hạn giữ dữ liệu theo mục đích và kiểm soát truy cập audit.

Mã HMAC dùng để tra cứu token cũng cần được quản lý khóa. Chỉ băm token không tự giải quyết rủi ro nếu dữ liệu hoặc khóa bị lộ qua đường khác.

### 6.4. Chuỗi opaque vẫn là thông tin xác thực nhạy cảm

Nếu kẻ tấn công lấy được opaque Bearer token, họ **không cần giải mã** chuỗi để thử gọi API. Đây là lý do opaque **không thay thế** HTTPS, lưu trữ an toàn, giới hạn scope, audience và thời hạn, cơ chế chống đánh cắp token hoặc sender-constrained token khi phù hợp.

Không ghi nguyên chuỗi opaque vào log chỉ vì chuỗi đó “không đọc được”. Nếu dùng token fingerprint để đối chiếu sự kiện, phải thiết kế sao cho không lộ token và không vô tình tạo ra định danh liên kết xuyên môi trường; có thể dùng HMAC với khóa riêng theo mục đích và giới hạn thời hạn lưu.

## 7. Bảo mật bearer token và quyền riêng tư: hai câu hỏi khác nhau

Một token có thể ít tiết lộ claim nhưng vẫn là credential nguy hiểm nếu bị mất. Ngược lại, JWT có chữ ký hợp lệ và scope rất chặt vẫn có thể chứa nhiều thông tin cá nhân ngoài nhu cầu của RS.

| Câu hỏi | Khía cạnh | Ví dụ kiểm tra |
| --- | --- | --- |
| Có ai dùng token bị đánh cắp để gọi API không? | **Bảo mật truy cập** | HTTPS, thời hạn ngắn, ràng buộc audience/sender, thu hồi |
| Người có token đọc được dữ liệu gì từ chính chuỗi? | **Bí mật nội dung token** | Opaque reference không chứa claim; JWT JWS có payload đọc được; JWE mã hóa payload |
| Có thể nối các request với cùng một chủ thể không? | **Khả năng liên kết hoạt động** | Token ổn định, `sub`, `jti`, log và dữ liệu introspection |
| Có tiết lộ nhiều dữ liệu hơn cần thiết không? | **Tối thiểu hóa dữ liệu** | Claim JWT và metadata introspection được lọc theo RS |
| Có thể dừng chấp nhận token nhanh không? | **Hiệu lực và thu hồi** | Trạng thái AS, cache introspection, token TTL, danh sách chặn nếu có |

Ví dụ XSS trong trình duyệt: nếu mã độc chạy trong cùng ngữ cảnh và truy cập được access token, kẻ tấn công có thể lấy và sử dụng **cả opaque lẫn JWT Bearer token**. JWT JWS còn có thể tiết lộ claim chưa mã hóa trong token bị lộ; opaque không làm credential vô hại.

Do đó, bảo vệ riêng tư từ **định dạng token** phải đi cùng biện pháp tại **client, mạng, RS, AS và hệ thống vận hành**.

## 8. Scope, audience và thời hạn ảnh hưởng riêng tư ra sao?

Ba thuộc tính thường được xem là kiểm soát phân quyền, nhưng chúng cũng định hình mức độ lan truyền dữ liệu và hậu quả khi token bị lộ.

### Scope: chỉ chứa quyền cần thiết

AS nên cấp **scope tối thiểu** theo client, grant và yêu cầu đã được phê duyệt. Nếu RS cần `orders.read`, không tự động cấp `orders.write`. Tên scope có thể tiết lộ chức năng được cấp trong JWT JWS; vì vậy cần tránh dùng scope như nơi chứa thuộc tính hồ sơ, ví dụ tên nhóm dữ liệu cá nhân không phục vụ quyết định quyền.

Với opaque token, scope không nhất thiết xuất hiện trong chuỗi nhưng vẫn có thể xuất hiện trong **phản hồi introspection**. RS phải nhận và kiểm tra đúng scope, không đồng nghĩa RS cần mọi quyền của chủ thể trong các dịch vụ khác.

### Audience: giới hạn bên nhận token

Audience chỉ **Resource Server mà token hướng tới**. Token cấp cho Orders API không nên được Payments API chấp nhận chỉ vì cả hai API cùng tin AS.

Ví dụ:

~~~text
scope = "orders.read"
aud   = "https://api.example.com/orders"
~~~

Đối với opaque, AS có thể giới hạn kết quả introspection theo RS đã xác thực. Đối với JWT JWS, RS kiểm tra `aud` trong claim đã xác minh. Cả hai cách đều cần **chính sách audience đúng** để tránh chuyển token sang API khác, nơi có thể xem hoặc lưu token ngoài mục đích ban đầu.

Audience không phải cơ chế mã hóa: nếu một bên đã giữ JWT JWS, bên đó vẫn có thể **đọc claim**, dù không được phép dùng token tại API của mình.

### Thời hạn: giảm khoảng thời gian rủi ro

Token có thời hạn ngắn giúp giảm cửa sổ sử dụng token bị lộ và thời gian metadata JWT tiếp tục lưu thông. Tuy nhiên, **hết hạn không xóa những bản sao payload đã ghi vào log**.

Với opaque, AS có thể thu hồi trước hạn và RS có thể cập nhật kết quả sau lần introspection mới; nếu RS đã cache `active: true`, token vẫn có thể được chấp nhận trong TTL cache hợp lệ. TTL cache cần được giới hạn bởi thời hạn token và mục tiêu độ trễ thu hồi.

## 9. Mẫu thiết kế giảm lộ dữ liệu cho từng phương án

### 9.1. Opaque reference token với introspection được giới hạn

Giả sử AS phát hành:

~~~text
access_token = "Qw8r...opaque-random-handle"
token_type   = "Bearer"
expires_in   = 900
~~~

Khi Orders API nhận token, API dùng kết nối **server-to-server qua HTTPS** với thông tin xác thực RS để introspect:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credentials-of-registered-resource-server>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS kiểm tra token, grant và quyền của RS đang truy vấn rồi chỉ trả metadata phù hợp:

~~~json
{
  "active": true,
  "sub": "order-user-42",
  "client_id": "shop-web",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893456000
}
~~~

Đây là response minh họa: ngoài `active`, các trường còn lại là tùy chọn theo RFC 7662 và được AS trả theo hợp đồng với RS. `exp` là Unix timestamp tính bằng giây. RS phải đối chiếu issuer/nguồn tin cậy, audience, scope, thời hạn khi có và **quyền đối với đơn hàng cụ thể**; `active: true` không đủ để bỏ qua phân quyền nghiệp vụ.

Một cache introspection có thể chứa metadata riêng tư. Cache phải được bảo vệ bằng quyền truy cập, TTL ngắn, không vượt `exp`, và không dùng chung kết quả khác ngữ cảnh RS. Không cache lỗi timeout hoặc HTTP 5xx như `active: false`; khi không thể xác minh và không có cache hợp lệ thì từ chối cấp quyền (*fail closed*).

### 9.2. JWT access token với claim tối thiểu

Nếu chọn JWT JWS để RS xác minh offline, AS nên giảm payload:

~~~json
{
  "iss": "https://auth.example.com",
  "sub": "order-user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders.read",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Ở ví dụ này, `sub` là mã giả danh mà Orders API hiểu, thay vì email hoặc số điện thoại. Mục tiêu là **không đưa thêm claim** khi chúng không cần cho quyết định truy cập. Dù chỉ là mã giả danh, `sub` vẫn có khả năng liên kết nếu nó giữ nguyên và xuất hiện ở nhiều dịch vụ hoặc bản log.

RS xác minh chữ ký bằng khóa đáng tin cậy, chỉ cho phép thuật toán đã cấu hình, kiểm tra `iss`, `aud`, `exp`, scope và các claim bắt buộc theo hợp đồng. Không dùng code chỉ **decode Base64url** rồi tin payload; decode không xác minh nguồn gốc.

Nếu payload bắt buộc chứa dữ liệu nhạy cảm và đã có nhu cầu giải mã tại RS, cân nhắc **JWE**, nhưng phải quản lý khóa giải mã, giới hạn RS có thể giải mã và bảo vệ plaintext sau giải mã. Trong nhiều trường hợp, **bỏ claim nhạy cảm khỏi token** vẫn đơn giản và dễ kiểm soát hơn.

### 9.3. Không ghi token vào log

Ví dụ mã giả về hai cách ghi sự kiện:

~~~text
SAI:
  log("Authorization: Bearer " + access_token)
  log("decoded_jwt=" + all_claims)
  log("introspection_response=" + full_response)

PHÙ HỢP HƠN:
  log({
    event: "access_denied",
    request_id: "req-123",
    resource_server: "orders-api",
    reason_code: "INSUFFICIENT_SCOPE",
    timestamp: now
  })
~~~

Trong điều tra sự cố, có thể cần định danh sự kiện hoặc token fingerprint được thiết kế bảo mật, nhưng chỉ thu thập những trường phục vụ mục đích cụ thể. Tránh lưu token nguyên bản, client secret, authorization code, refresh token hay toàn bộ payload cá nhân trong tracing và ticket.

## 10. Tình huống so sánh: nhiều API cùng dùng một Authorization Server

Hệ thống có `shop-web`, Orders API, Payments API và AS. Client yêu cầu xem đơn hàng và trả tiền qua các API khác nhau. Mục tiêu riêng tư là **mỗi API chỉ biết dữ liệu cần cho nhiệm vụ của nó**.

### Phương án A: JWT JWS chứa nhiều claim

AS cấp JWT cho Orders API nhưng chèn `email`, `phone_number`, `billing_address`, `customer_tier` và các scope của cả Orders/Payments. Client và các gateway có token có thể đọc metadata; nếu token được log, những thông tin này tồn tại trong log, bản sao lưu và hệ thống quan sát. Nếu Payments API vô tình chấp nhận sai audience, việc lạm dụng token còn có thể lan sang hệ thống khác.

### Phương án B: opaque reference token và introspection tối thiểu

AS cấp token ngẫu nhiên hướng đến Orders API. Khi cần, Orders API introspect và nhận trạng thái, mã chủ thể dành cho Orders, audience và scope `orders.read`. Payments API không được chấp nhận token có audience khác; AS có thể từ chối tiết lộ metadata cho RS không phù hợp.

Phương án B giảm việc **đóng gói và phát tán claim** vào chuỗi token, nhưng AS phải bảo vệ Token Store và introspection, quản lý log truy vấn, đồng thời RS phải bảo vệ kết quả được trả về.

### Phương án C: JWT JWS với claim tối thiểu và audience riêng

AS cấp JWT riêng cho từng API, mỗi JWT chỉ chứa mã chủ thể thích hợp, audience và scope cần thiết, thời hạn ngắn. Các RS xác minh chữ ký offline và bảo vệ request/log. Phương án này vẫn làm lộ **một tập claim nhỏ** cho bên có token, nhưng tránh phụ thuộc introspection theo từng lần gọi.

Không có lựa chọn nào mặc nhiên thắng tuyệt đối. Nếu yêu cầu cao nhất là **giảm dữ liệu đọc được từ token ở client và các lớp trung gian**, opaque reference token có lợi thế rõ ràng. Nếu hệ thống cần xác minh phân tán với độ trễ thấp, JWT JWS có thể phù hợp khi **giảm claim tối đa**; nếu cần bảo mật payload, xem xét JWE cùng chi phí khóa và giải mã.

## 11. Câu hỏi rà soát riêng tư trước khi đưa vào production

| Câu hỏi kiểm tra | Tiêu chí đạt |
| --- | --- |
| Token có mang email, số điện thoại, địa chỉ hoặc dữ liệu cá nhân không cần thiết không? | Loại bỏ claim dư thừa hoặc thay bằng mã giả danh phù hợp |
| Những bên nào có thể giữ, xem hoặc lưu bản sao token? | Danh sách bên nhận rõ ràng; che token tại gateway, proxy, APM và log |
| Có thể liên kết người dùng giữa nhiều API qua `sub`/`jti`/token không? | Giảm chia sẻ token; cân nhắc ID theo audience; giới hạn truy cập và lưu giữ log |
| RS có kiểm tra token đúng audience và scope không? | Token của Orders API không được dùng tại Payments API |
| AS có xác thực/ủy quyền introspection caller không? | Chỉ RS được phép nhận kết quả; metadata trả về tối thiểu |
| Cache introspection có thể lưu dữ liệu nhạy cảm bao lâu? | TTL hữu hạn, không vượt thời hạn token, quyền truy cập cache được giới hạn |
| AS có giữ dữ liệu truy vấn introspection lâu hơn cần thiết không? | Có chính sách mục đích, thời hạn lưu, kiểm soát người xem và loại bỏ dữ liệu |
| Token bị lộ có thể được sử dụng trong bao lâu? | Thời hạn, thu hồi, bảo vệ Bearer token hoặc sender-constraining phù hợp |
| Nếu chọn JWT JWS, đã xác minh chữ ký và claim chưa? | Chỉ tin claim sau khi xác minh thuật toán, khóa, issuer, audience và thời hạn |
| Nếu AS/introspection bị gián đoạn thì RS làm gì? | Không fail open; dùng cache hợp lệ theo chính sách hoặc từ chối cấp quyền |

### Các ngộ nhận cần tránh

1. **“JWT ký số là JWT được mã hóa.”** Sai: chữ ký bảo vệ tính toàn vẹn; payload JWS thông thường vẫn đọc được.
2. **“Opaque token không chứa PII nên chắc chắn bảo vệ quyền riêng tư.”** Chưa đủ: introspection, Token Store, log, cache và khả năng liên kết vẫn cần được bảo vệ.
3. **“Không đọc được token thì token bị lộ cũng vô hại.”** Sai: Bearer token bị đánh cắp vẫn có thể bị dùng để gọi API.
4. **“JWE giải quyết toàn bộ vấn đề riêng tư.”** Chưa đủ: bên giải mã vẫn thấy dữ liệu; plaintext có thể bị log, copy hoặc dùng sai mục đích.
5. **“`active: true` nghĩa là người dùng được truy cập mọi dữ liệu.”** Sai: RS còn phải kiểm tra audience, scope và quyền nghiệp vụ trên từng tài nguyên.
6. **“JWT luôn kém riêng tư hơn opaque trong mọi kiến trúc.”** Quá tuyệt đối: mức độ riêng tư thực tế phụ thuộc claim, audience, người giữ token, bảo vệ introspection, chính sách log và khả năng liên kết.

## 12. Tóm lược lựa chọn thiết kế

Khi thiết kế hệ thống **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, hãy hỏi **ai cần biết thông tin nào** trước khi chọn định dạng:

- Với **opaque reference token**, client và các lớp trung gian thường chỉ thấy một chuỗi khó đoán; AS giữ metadata và cung cấp phần cần thiết cho RS qua introspection được kiểm soát. Đổi lại, cần bảo vệ AS, dữ liệu tra cứu, quyền gọi introspection, cache và dấu vết hoạt động.
- Với **JWT access token có chữ ký**, RS có thể xác minh nội bộ, nhưng payload chưa mã hóa đi theo token. Giảm claim, dùng audience riêng, thời hạn phù hợp và tránh đưa dữ liệu cá nhân/nhạy cảm vào token.
- Với **JWT mã hóa**, payload được che khỏi bên không có khóa giải mã, song vẫn cần chính sách quản lý khóa, bên được giải mã và vòng đời plaintext.

**Quyền riêng tư tốt không chỉ là “token có đọc được hay không”.** Nó còn là việc giảm dữ liệu được phát hành, hạn chế bên nhận, chống liên kết không cần thiết, kiểm soát bản sao và bảo vệ token như một credential. Dù chọn opaque hay JWT, RS vẫn phải xác minh hiệu lực và thực thi phân quyền phù hợp với scope, audience, thời hạn, thu hồi và trạng thái hệ thống.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò của AS, RS, client và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): sử dụng và bảo vệ Bearer token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): cấu trúc, claims và cách biểu diễn JWT.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): chữ ký và tính toàn vẹn dữ liệu.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): mã hóa payload cho người nhận được cấp khóa.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): trạng thái token và quyền riêng tư của introspection.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): hồ sơ JWT access token trong OAuth 2.0.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật OAuth 2.0 hiện đại.
