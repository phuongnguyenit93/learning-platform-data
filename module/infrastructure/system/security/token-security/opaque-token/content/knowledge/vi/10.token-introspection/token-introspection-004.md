# Xác thực request introspection

> **Chương:** Token introspection  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu:** Hiểu cách **Authorization Server (AS)** xác thực và phân quyền bên gọi **token introspection endpoint**; biết bảo vệ yêu cầu từ **Resource Server (RS)** khi cần xác minh **opaque access token** theo OAuth 2.0, phân biệt lỗi xác thực bên gọi với trạng thái token, và áp dụng các biện pháp an toàn về scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 1. Bài toán: ai được phép hỏi một token có hợp lệ không?

Trong OAuth 2.0, Client nhận access token từ AS rồi gửi token đến RS để gọi API. Với **opaque access token**, RS không thể tự đọc cấu trúc token để xác minh nó còn hiệu lực hoặc có đủ quyền. Một giải pháp phổ biến là **OAuth 2.0 Token Introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

1. RS nhận access token từ Client.
2. RS gửi token đến introspection endpoint của AS.
3. AS xác minh **bên đang gọi introspection có được phép sử dụng endpoint hay không**.
4. AS xác định trạng thái token trong ngữ cảnh phù hợp.
5. AS trả kết quả, tối thiểu có trường **active**.
6. RS kiểm tra audience, scope, thời hạn và quyền nghiệp vụ trước khi cho phép truy cập tài nguyên.

**Điểm trọng tâm của bài:** Có hai đối tượng cần xác minh, không được đánh đồng:

- **Bên gọi introspection:** thường là RS hoặc một thành phần bảo mật thay mặt RS, phải được AS xác thực/phân quyền theo chính sách.
- **Token được hỏi:** là một giá trị trong request body; AS sẽ kiểm tra token này có đang hoạt động hay không.

Nếu AS chỉ kiểm tra token mà không kiểm soát bên hỏi, kẻ tấn công có thể dùng introspection endpoint như **công cụ dò token**, thu thập metadata về chủ thể, scope hoặc Client. Vì thế, [RFC 7662, mục 2.1](https://www.rfc-editor.org/rfc/rfc7662#section-2.1) yêu cầu introspection endpoint **phải có một hình thức ủy quyền cho việc truy cập endpoint** để hạn chế tấn công dò token.

**Xác thực (authentication)** trả lời “bên gọi là ai?”. **Phân quyền (authorization)** trả lời “bên gọi đó được introspect token nào, cho Resource Server, tenant và ngữ cảnh nào?”. Một triển khai có thể sử dụng **client authentication**, mTLS, hoặc một cơ chế truy cập endpoint đã được AS cấu hình và bảo vệ. Không phải mọi triển khai introspection đều bắt buộc dùng một phương thức xác thực Client duy nhất.

## 2. Ranh giới tin cậy giữa Client, RS và AS

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as Resource Server orders-api
    participant A as Authorization Server
    participant S as Kho trạng thái token

    C->>R: GET /orders + Authorization Bearer access_token
    R->>R: Xác định issuer và introspection endpoint tin cậy
    R->>A: POST /introspect + chứng thực RS + token cần hỏi
    A->>A: Xác thực bên gọi introspection
    A->>A: Phân quyền RS theo resource, tenant và policy
    alt Bên gọi không được phép truy cập endpoint
        A-->>R: Lỗi xác thực/phân quyền HTTP
        R-->>C: Không cấp quyền truy cập (fail closed)
    else Bên gọi được phép
        A->>S: Tra trạng thái và ràng buộc của token
        S-->>A: active/revoked/expired + metadata
        A-->>R: 200 + active và metadata được phép
        R->>R: Kiểm tra active, exp, aud, scope, quyền dữ liệu
        R-->>C: 2xx hoặc lỗi API thích hợp
    end
~~~

Trong sơ đồ:

- **Access token của Client** nằm trong header khi gọi RS, rồi được RS đưa vào tham số **token** của introspection request. Nó **không tự chứng minh RS có quyền gọi introspection**.
- **Credential của RS** (chẳng hạn Client secret, khóa ký assertion, chứng thư mTLS hoặc một access token dành riêng để truy cập introspection) là **bằng chứng truy cập endpoint**. Đây là một ngữ cảnh bảo mật khác.
- **AS** phải xác định bên gọi được phép nhận thông tin nào, trước khi trả metadata.
- **RS** phải xác minh token đáp ứng chính sách API; nhận được HTTP 200 từ introspection không đồng nghĩa token hợp lệ.

### 2.1. Tại sao bảo vệ bằng mạng nội bộ chưa đủ?

Một số hệ thống đặt introspection endpoint trong mạng private và cho phép mọi service nội bộ gửi request. Cách này dễ mắc lỗi vì service bị xâm nhập, cấu hình firewall sai, SSRF hoặc tài khoản vận hành bị lộ có thể biến mạng nội bộ thành nguồn truy vấn token trái phép.

Mạng nội bộ, TLS và ACL hạ tầng là **các lớp bảo vệ bổ sung**. Chúng không thay thế yêu cầu xác định và phân quyền thực thể được phép truy cập introspection theo chính sách của AS.

### 2.2. Lợi ích của việc phân quyền chi tiết

Ví dụ một AS phục vụ **orders-api** và **payments-api**:

| Bên gọi | Token muốn introspect | Chính sách hợp lý |
|---|---|---|
| orders-api | Token có audience orders-api | Có thể trả active và metadata cần thiết |
| orders-api | Token chỉ dành cho payments-api | Không tiết lộ metadata thanh toán; áp chính sách không hoạt động/không được phép |
| payments-api | Token dành cho payments-api | Có thể trả metadata phù hợp với payments-api |
| Service không đăng ký | Bất kỳ token nào | Từ chối quyền gọi endpoint |
| Tenant A | Token chỉ thuộc tenant B | Không tiết lộ metadata của tenant B |
| Admin monitoring được cấp quyền hạn chế | Token cụ thể theo nhiệm vụ | Chỉ trả dữ liệu tối thiểu trong phạm vi đã cho phép |

AS có thể **trả active = false** cho một token không được coi là hoạt động trong ngữ cảnh của bên gọi, nhằm giảm lộ thông tin, hoặc từ chối yêu cầu theo cách đã xác định trong chính sách truy cập endpoint. Cần nhất quán và không tiết lộ metadata nhạy cảm cho bên không được phép.

## 3. Cấu trúc một request introspection đúng

Theo RFC 7662, RS gửi **HTTP POST** với body dùng **application/x-www-form-urlencoded**. Ví dụ:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_RS_CLIENT_ID_AND_SECRET>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque_token_value_here&token_type_hint=access_token
~~~

Ý nghĩa:

| Thành phần | Mục đích | Lưu ý |
|---|---|---|
| **POST /oauth2/introspect** | Gọi endpoint kiểm tra trạng thái token | URL phải được cấu hình tin cậy, không lấy từ input tùy ý |
| **Authorization: Basic ...** | Minh họa Client authentication của RS | Base64 của Basic **không phải mã hóa bí mật**; luôn dùng TLS |
| **Content-Type** | Báo body được mã hóa theo form encoding | Không tự mặc định body JSON nếu AS không quy định |
| **token** | Giá trị token cần introspect | **Bắt buộc**; không phải credential xác thực bên gọi |
| **token_type_hint** | Gợi ý loại token cho AS | **Tùy chọn**, không thay kiểm tra trạng thái và không cấp quyền |
| **Accept: application/json** | Yêu cầu nội dung JSON | Ví dụ tùy chọn, tùy cách triển khai |

Body thực tế dùng form encoding đúng quy tắc, kể cả khi giá trị token có ký tự đặc biệt. Không nên đặt token vào query URL vì có thể bị ghi trong access log hoặc lịch sử truy cập.

Đặc biệt, **Authorization** ở request này dành cho việc **xác thực bên gọi introspection** trong ví dụ. Không được đơn giản đưa **opaque access token cần kiểm tra** lên header này rồi coi đó là bằng chứng RS được phép introspect, trừ khi AS đã thiết kế cơ chế ủy quyền endpoint riêng và phân biệt rõ token dùng để xác thực endpoint với token nằm ở tham số **token**.

### 3.1. Có bắt buộc một endpoint chung cho mọi RS không?

Không. Một AS có thể cung cấp endpoint chung hoặc các endpoint/phương thức truy cập khác nhau tùy sản phẩm và chính sách. Trong mọi trường hợp, RS phải biết **issuer được tin cậy** và **introspection endpoint phù hợp** từ cấu hình hoặc metadata đáng tin cậy. Không suy URL introspection từ chuỗi opaque token hay từ trường HTTP do Client tùy ý đặt.

## 4. Các phương thức xác thực bên gọi introspection

RFC 7662 cho phép triển khai bảo vệ endpoint bằng nhiều cách; bản thân RFC không áp đặt một thuật toán hay một kiểu Client credential duy nhất. AS và RS cần thống nhất một phương thức được hỗ trợ và cấu hình an toàn.

### 4.1. HTTP Basic bằng Client ID và Client secret

Một lựa chọn quen thuộc là **client_secret_basic**: AS đăng ký RS hoặc thành phần gọi introspection như một Client confidential, cấp danh tính và secret phù hợp. Khi yêu cầu introspection, RS gửi Client credentials bằng HTTP Basic trên kết nối HTTPS.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <BASE64_OF_REGISTERED_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here
~~~

**Ưu điểm:** đơn giản, nhiều thư viện OAuth hỗ trợ, triển khai nhanh trong môi trường server-to-server.

**Rủi ro và kiểm soát:**

- Secret có thể bị lộ qua cấu hình, log hoặc môi trường chạy; phải bảo vệ trong **secret manager** và cấp quyền truy cập tối thiểu.
- Base64 chỉ là encoding; không cung cấp bí mật khi thiếu TLS.
- Không dùng một secret chung cho mọi RS nếu có thể quản lý danh tính riêng.
- Cần cơ chế **luân chuyển secret** không làm gián đoạn introspection.
- Không lưu secret vào mã nguồn, Docker image, URL, hoặc log request.
- Client authentication nên dùng cách chuẩn hóa/form-encoding được thư viện OAuth xử lý; tránh tự ghép header Basic sai quy tắc với ký tự đặc biệt.

**Không nhầm Client secret của RS với Client secret của ứng dụng order-web**: ứng dụng xin token và RS kiểm tra token là hai vai trò khác nhau; thông tin xác thực và quyền của chúng cần tách biệt.

### 4.2. Client secret trong request body

Một số AS hỗ trợ **client_secret_post**, tức gửi client_id và client_secret trong body. Đây không phải lựa chọn ưu tiên nếu hệ thống hỗ trợ Basic hoặc phương thức xác thực mạnh hơn, vì body dễ bị ghi log ở một số tầng.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here&client_id=orders-api&client_secret=<RS_SECRET>
~~~

Nếu có hỗ trợ, phải đảm bảo HTTPS, redaction body và không cho cùng một request đồng thời dùng nhiều phương thức xác thực Client trái với policy. **Không mặc định rằng chỉ truyền client_id là đủ**: danh tính tự khai không phải bằng chứng xác thực.

### 4.3. Xác thực bằng assertion ký số / private_key_jwt

Một AS có thể hỗ trợ **JWT client authentication** cho bên gọi introspection, chẳng hạn phương thức được đăng ký dưới tên **private_key_jwt** trong các hệ sinh thái OAuth/OIDC.

Thay vì chia sẻ Client secret đối xứng, RS dùng khóa riêng để ký assertion; AS xác minh bằng khóa công khai đã đăng ký của RS. Cơ chế JWT bearer client authentication liên quan [RFC 7523](https://www.rfc-editor.org/rfc/rfc7523).

Ví dụ payload assertion ở mức khái niệm:

~~~json
{
  "iss": "orders-api-introspection-client",
  "sub": "orders-api-introspection-client",
  "aud": "https://auth.example.vn/oauth2/introspect",
  "iat": 1893455100,
  "exp": 1893455160,
  "jti": "unique-request-id-8a4c"
}
~~~

**Lưu ý quan trọng về aud:** Giá trị audience của client assertion phải khớp **giá trị mà AS yêu cầu theo profile/hợp đồng**, có thể là định danh AS hoặc endpoint cụ thể; ví dụ URL introspection ở trên **không phải giá trị áp dụng cho mọi nhà cung cấp**.

Request minh họa:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here&client_id=orders-api-introspection-client&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<SIGNED_JWT_ASSERTION>
~~~

AS cần kiểm tra **signature, thuật toán được cho phép, issuer/subject, audience, thời hạn, ràng buộc khóa và chống replay** theo policy. **Không** tin những claim trên chỉ vì đã Base64url-decode; cũng không để client assertion tự chỉ định khóa tin cậy mới.

**Ưu điểm:** không cần phân phối secret đối xứng cho cả RS và AS; có thể quản lý khóa riêng và luân chuyển khóa công khai. **Chi phí:** quản lý vòng đời khóa, đồng bộ thời gian, replay store, độ phức tạp cấu hình và xử lý sự cố.

### 4.4. Mutual TLS (mTLS) Client authentication

**mTLS** yêu cầu cả hai phía TLS tham gia xác thực bằng chứng thư khi cấu hình cho Client authentication. AS có thể ánh xạ chứng thư của RS tới một Client/định danh đã đăng ký và áp chính sách cho phép introspection. Tham khảo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705).

Luồng ở mức khái niệm:

~~~text
RS orders-api
  ├─ Xác minh chứng thư TLS của AS
  ├─ Trình chứng thư Client + chứng minh sở hữu private key
  ▼
AS / reverse proxy mTLS
  ├─ Xác minh chuỗi chứng thư, thời hạn, trust anchors, ràng buộc định danh
  ├─ Ánh xạ cert với RS đã đăng ký
  └─ Áp policy được introspect token nào
~~~

Để vận hành an toàn:

- Không chỉ kiểm tra “có certificate” mà phải kiểm tra **certificate chain**, định danh được phép và chính sách vòng đời.
- Bảo vệ private key bằng cơ chế lưu khóa phù hợp, không truyền chứng thư Client tùy ý qua header không đáng tin.
- Nếu TLS kết thúc ở Gateway, AS chỉ được tin **identity context từ Gateway đã xác thực**, và Gateway phải loại bỏ header Client tự giả mạo.
- Có kế hoạch gia hạn và luân chuyển chứng thư, phát hiện certificate expired và xử lý thời gian gián đoạn.

**Phân biệt hai tình huống mTLS:**

1. **mTLS để RS xác thực với introspection endpoint**: chứng minh ai đang gọi AS.
2. **mTLS certificate-bound access token**: token được cấp cho Client và ràng buộc với chứng thư mà **Client trình khi gọi Resource API**; RS kiểm tra ràng buộc này.

Hai mục đích có thể xuất hiện trong cùng hệ thống nhưng **không phải một**, không thể lấy chứng thư RS gọi introspection để suy rằng Client gọi Resource API đã chứng minh quyền sở hữu token.

### 4.5. Bearer token dành riêng cho việc truy cập introspection

RFC 7662 cho phép introspection endpoint được bảo vệ như một tài nguyên OAuth; trong mô hình này, RS có thể dùng **một access token riêng** để gọi endpoint thay vì Client secret hoặc client assertion.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Bearer <INTROSPECTION_ENDPOINT_ACCESS_TOKEN>
Content-Type: application/x-www-form-urlencoded

token=<OPAQUE_ACCESS_TOKEN_TO_CHECK>
~~~

Hai token **khác mục đích**:

- **INTROSPECTION_ENDPOINT_ACCESS_TOKEN:** credential của RS để được phép truy cập endpoint introspection.
- **OPAQUE_ACCESS_TOKEN_TO_CHECK:** token mà Client đã trình tại Resource API và cần kiểm tra hiệu lực.

AS phải xác minh access token dùng để bảo vệ introspection **độc lập** theo cơ chế của mình, tránh thiết kế xác minh vòng lặp bất tận. Scope dành cho introspection (ví dụ **introspection:read**) và audience dành cho AS là **quy ước chính sách**, không phải scope cố định do RFC 7662 quy định.

### 4.6. So sánh các lựa chọn

| Cơ chế | Bằng chứng xác thực bên gọi | Lợi ích | Điểm cần bảo vệ |
|---|---|---|---|
| **client_secret_basic** | Secret được đăng ký với AS | Dễ tích hợp | Secret storage, TLS, rotation |
| **client_secret_post** | Secret trong form body | Hỗ trợ môi trường cũ | Rủi ro log body, lưu secret, không ưu tiên nếu có cách tốt hơn |
| **private_key_jwt** | Assertion ký bằng khóa riêng của RS | Không chia sẻ khóa bí mật đối xứng | Chữ ký, aud, exp, jti, key rotation |
| **mTLS Client authentication** | Chứng thư và private key của RS | Danh tính mạnh ở tầng kết nối | Trust chain, cert binding, termination, rotation |
| **OAuth Bearer dành cho introspection** | Access token được AS tin cậy | Policy/scope cho endpoint linh hoạt | Token lifetime, audience, an toàn khi truyền, xác minh không vòng lặp |

**Chọn phương thức theo threat model và năng lực AS**, không tự động xem một tên phương thức là đủ an toàn. Tất cả đều cần ràng buộc caller identity với **quyền introspection được phép**.

## 5. Phân quyền request sau khi xác thực bên gọi

Giả sử AS xác thực thành công RS có định danh **orders-api**. Điều đó **chưa đủ** để cho phép RS hỏi mọi token trong hệ thống.

Một policy nên xét:

1. **RS có được dùng introspection endpoint không?**
2. **RS được cấp quyền cho issuer, tenant và resource nào?**
3. **Token đang hỏi có nằm trong audience của RS không?**
4. **RS cần những metadata nào để ra quyết định?**
5. **Có giới hạn pháp lý/nội bộ nào đối với sub, username hoặc client_id không?**
6. **Nếu RS không được xem token, AS phản hồi thế nào để tránh tiết lộ?**

Một ma trận policy minh họa:

~~~yaml
introspection_policy:
  callers:
    orders-api:
      allowed_audiences: ["orders-api"]
      allowed_tenants: ["tenant-a"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "sub", "client_id"]
    payments-api:
      allowed_audiences: ["payments-api"]
      allowed_tenants: ["tenant-a", "tenant-b"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "client_id"]
~~~

Đây là mô hình minh họa, **không phải cấu hình hay schema bắt buộc của RFC 7662**. Token được cấp audience orders-api không nên làm lộ thông tin tới payments-api chỉ vì caller payments-api có Client credentials hợp lệ.

### 5.1. Metadata tối thiểu theo nguyên tắc cần biết

Introspection có thể trả:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000
}
~~~

Theo RFC 7662:

- **active** là thuộc tính bắt buộc của phản hồi.
- **scope, client_id, sub, aud, iss, exp** là những metadata có thể xuất hiện, không phải luôn bắt buộc.
- AS có thể hạn chế thông tin trả về theo quyền và mục đích của caller.

Không nên trả email, số điện thoại, token gốc, refresh token hoặc dữ liệu hồ sơ nhạy cảm chỉ vì introspection caller đã được xác thực. RS chỉ nên nhận dữ liệu **thực sự cần để bảo vệ API**.

### 5.2. Không để caller tự khai audience/tenant có thẩm quyền

Một request có thể chứa tham số mở rộng về resource hay tenant theo hợp đồng riêng. Những giá trị đó chỉ là **đầu vào được kiểm tra**; AS phải đối chiếu với **danh tính caller đã xác thực** và registry được tin cậy. Không cho RS dùng một tham số body tự khai để nhận metadata token của tenant khác hoặc audience không thuộc quyền.

Nếu AS hỗ trợ nhiều issuer/tenant, cần gắn introspection endpoint, client credentials, token store và policy với đúng phạm vi, tránh **confused deputy** và rò rỉ giữa các tenant.

## 6. Thứ tự xử lý an toàn tại Authorization Server

Một pipeline được thiết kế rõ ràng giúp tránh tình huống AS tiết lộ trạng thái token cho bên chưa có quyền.

~~~mermaid
flowchart TD
    A["Nhận HTTPS POST /introspect"] --> B{"TLS và HTTP request hợp lệ?"}
    B -->|"Không"| X["Từ chối / ghi nhận lỗi phù hợp"]
    B -->|"Có"| C["Xác thực caller bằng phương thức đăng ký"]
    C --> D{"Danh tính caller được xác minh?"}
    D -->|"Không"| E["Từ chối xác thực; không tra cứu token để tiết lộ"]
    D -->|"Có"| F["Phân quyền caller truy cập introspection"]
    F --> G{"Caller có quyền?"}
    G -->|"Không"| H["Từ chối hoặc ẩn trạng thái theo policy"]
    G -->|"Có"| I["Kiểm tra form token và token_type_hint nếu có"]
    I --> J["Tra cứu token và xác định active trong ngữ cảnh"]
    J --> K{"Token active và caller được phép xem?"}
    K -->|"Không"| L["200 + active:false khi phù hợp"]
    K -->|"Có"| M["200 + active:true và metadata tối thiểu"]
~~~

Trình tự thực tế có thể khác vì framework xử lý auth trước parse body hoặc tách các bước, nhưng nguyên tắc không đổi: **không trả metadata về token cho thực thể chưa đủ quyền**.

### 6.1. Phân biệt các loại kiểm tra

| Bước | Cái đang được xác minh | Sai thì xử lý |
|---|---|---|
| HTTP/TLS | Request có đi qua kênh và định dạng phù hợp không | Từ chối request, không chạy policy token |
| Caller authentication | RS/service có chứng minh danh tính hợp lệ không | 401 hoặc lỗi xác thực thích hợp |
| Caller authorization | Caller được phép sử dụng endpoint/phạm vi token này không | Từ chối hoặc ẩn thông tin theo policy |
| Request validation | Có tham số token bắt buộc, đúng encoding/kích thước không | 400 hoặc lỗi request thích hợp |
| Token validation | Token có tồn tại, còn hạn, chưa thu hồi và hợp ngữ cảnh không | Khi caller được phép: phản hồi active false theo RFC 7662 |
| Metadata filtering | Caller được phép biết những trường nào | Chỉ trả dữ liệu tối thiểu |

**Không nên** trả cùng một danh sách metadata cho tất cả caller. Cũng không nên dùng token_type_hint làm yếu tố quyết định quyền truy cập; nó chỉ là gợi ý để AS tra cứu tối ưu.

## 7. Phân biệt lỗi xác thực request với kết quả token inactive

Đây là phần dễ nhầm nhất khi triển khai introspection.

### 7.1. Caller hợp lệ, token không hoạt động

Một RS **được xác thực và được phép** gửi token đã hết hạn, bị thu hồi, không tồn tại hoặc không được coi là hoạt động. AS có thể trả HTTP 200 cùng nội dung:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
~~~

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), **active = false** không nhất thiết công bố nguyên nhân; RS không nên suy token chắc chắn đã hết hạn, thay vì bị thu hồi hoặc không hợp lệ vì lý do khác.

### 7.2. Caller chưa được xác thực

Một request không có credential hợp lệ để truy cập introspection:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

token=opaque_token_value_here
~~~

AS phải **từ chối truy cập endpoint**, ví dụ **401 Unauthorized** với HTTP authentication challenge phù hợp phương thức được hỗ trợ. **Không** trả metadata active hoặc subject để giúp caller phân biệt token hợp lệ.

### 7.3. Caller xác thực được nhưng không có quyền

Một service có credential hợp lệ nhưng **không được phép introspect token cụ thể**. AS có thể áp một trong các chính sách:

- Từ chối quyền với **403 Forbidden** khi cần và phù hợp thiết kế của endpoint.
- Trả phản hồi **active = false** trong ngữ cảnh mà token không được phép xem là hoạt động đối với caller, để giảm kênh dò trạng thái, nếu phù hợp hợp đồng RFC 7662 và chính sách sản phẩm.

Điều quan trọng là **không tiết lộ metadata của token cho caller không được phép**, đồng thời không khiến RS hiểu sai một lỗi hạ tầng thành kết quả xác minh hợp lệ.

### 7.4. Bảng phân biệt kết quả

| Tình huống | Phản hồi điển hình | RS hiểu thế nào |
|---|---|---|
| Credential introspection sai/hết hạn | **401** hoặc lỗi authentication thích hợp | Không xác minh được token; lỗi ở credential/phân quyền gọi AS |
| Caller không được phép dùng endpoint | **403** hoặc policy từ chối phù hợp | Không xác minh được trong ngữ cảnh này |
| Caller hợp lệ nhưng request thiếu token | **400** / invalid_request | Lỗi cấu trúc request introspection |
| Caller hợp lệ, token không còn hoạt động | **200 + {"active":false}** | Token không được chấp nhận |
| Caller hợp lệ, token active và thuộc phạm vi cho phép | **200 + {"active":true,...}** | Có cơ sở kiểm tra tiếp audience, scope, exp |
| AS timeout, 5xx hoặc network failure | **Lỗi hạ tầng** | Chưa có bằng chứng token hợp lệ/hết hạn |
| AS rate limit | **429** nếu triển khai sử dụng | Xử lý backoff, không fail open |

**Không nhầm 401 từ introspection endpoint với 401 mà Resource API trả cho Client**. 401 introspection có thể nghĩa là **secret/chứng thư/assertion của RS sai**, không phải access token của người dùng hết hạn. Nếu RS biến mọi 401 từ AS thành **invalid_token**, Client có thể liên tục refresh token mà không giải quyết sự cố.

### 7.5. Active không phải toàn bộ quyết định phân quyền tại RS

Ngay cả khi phản hồi:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000,
  "sub": "user-42"
}
~~~

RS phải kiểm tra:

1. Kết quả introspection đến từ **AS tin cậy** và đúng ngữ cảnh/token.
2. **active** là Boolean true.
3. **exp**, nếu có, chưa qua thời hạn; nếu thiếu trường bắt buộc theo policy, xử lý theo hợp đồng tin cậy.
4. **aud** cho phép **orders-api** hoặc tồn tại ràng buộc audience tương đương được AS bảo đảm.
5. **scope** chứa quyền cần cho thao tác, ví dụ orders:read.
6. **user-42** được phép đọc đơn hàng cụ thể theo domain policy.

Token có active true nhưng audience payments-api phải bị orders-api từ chối. Xác thực caller introspection thành công **không thay thế** các kiểm tra này.

## 8. Mã giả Authorization Server bảo vệ introspection

Ví dụ dưới đây minh họa các bước xác thực/phân quyền. Đây **không phải mã thư viện OAuth hoàn chỉnh**; việc triển khai cần framework tin cậy, xác thực TLS/Client đúng chuẩn, kho trạng thái nhất quán và policy được kiểm thử.

~~~python
def introspection_endpoint(request, now):
    if request.method != "POST":
        return error_response(405, "method_not_allowed")

    if not secure_transport_is_enforced(request):
        return error_response(400, "invalid_request")

    # Xác thực caller bằng phương thức đã được đăng ký:
    # Basic, private_key_jwt, mTLS hoặc token dành riêng cho endpoint.
    caller = authenticate_introspection_caller(request, now)
    if caller is None:
        return authentication_error(401)

    if not caller_is_allowed_to_introspect(caller):
        return authorization_error(403)

    form = parse_bounded_form_body(request)
    if not form.valid or not form.token:
        return oauth_error(400, "invalid_request")

    # token_type_hint chỉ là gợi ý; không cấp quyền và không thay thế validation.
    raw_token = form.token
    token_record = lookup_token_safely(raw_token, hint=form.token_type_hint)

    if token_record is None:
        return json_response(200, {"active": False}, no_store=True)

    # Không trả trạng thái/metadata nếu caller không được biết token.
    if not token_visible_to_caller(caller, token_record):
        return json_response(200, {"active": False}, no_store=True)

    active = (
        token_record.status == "active"
        and now < token_record.expires_at
        and grant_is_still_authorized(token_record)
        and token_context_is_valid(caller, token_record)
    )
    if not active:
        return json_response(200, {"active": False}, no_store=True)

    metadata = minimal_authorized_metadata(caller, token_record)
    return json_response(
        200, {"active": True, **metadata}, no_store=True
    )
~~~

**Các điểm cần triển khai bổ sung:**

- **authenticate_introspection_caller** kiểm tra chữ ký assertion, mTLS cert hoặc secret theo từng loại, không chỉ tìm client_id.
- **token_visible_to_caller** phải xét audience, tenant và quyền nhận metadata.
- **lookup_token_safely** chống token scanning, giới hạn kích thước, tránh lộ raw token vào log; có thể dùng HMAC/lookup digest trong kho trạng thái.
- **grant_is_still_authorized** phải phản ánh policy AS nếu quyền/grant thay đổi; không áp những điều kiện không có trong hợp đồng mà làm token đang hợp lệ thành inactive ngoài chủ đích.
- Không thêm chi tiết nguyên nhân inactive vào phản hồi dành cho RS không được phép biết.
- Phương thức trả lỗi và HTTP status phải theo cơ chế authorization mà AS hỗ trợ; pseudocode chỉ minh họa.

## 9. Resource Server cấu hình credential và gọi introspection

### 9.1. Cấu hình mẫu

~~~yaml
resource_server:
  name: "orders-api"
  expected_issuer: "https://auth.example.vn"
  expected_audience: "orders-api"
  access_token_format: "opaque"

  introspection:
    endpoint: "https://auth.example.vn/oauth2/introspect"
    client_id: "orders-api-introspection-client"
    client_auth_method: "client_secret_basic"
    client_secret_ref: "secret-manager://orders-api/introspection-client"
    tls_verify_server_identity: true
    timeout_ms: 300

  authorization:
    required_scope_get_orders: "orders:read"
    audience_required: true

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
~~~

Đây là **schema minh họa**, không phải cấu hình chuẩn của Spring Security hay một framework cụ thể. Secret thực phải lấy an toàn từ secret manager; tên secret path chỉ là ví dụ và không chứa credential.

### 9.2. Không để Client điều khiển endpoint

Một thiết kế nguy hiểm:

~~~text
POST /orders
Authorization: Bearer <opaque-token>
X-Introspection-URL: https://attacker.example/collect
~~~

Nếu RS đọc **X-Introspection-URL** rồi gửi token/Client credentials tới URL ấy, attacker có thể lấy cả token người dùng và credential RS. Điều này là vấn đề **SSRF và credential exfiltration**.

RS phải chọn issuer/endpoint từ **cấu hình tin cậy** hoặc metadata đã được xác thực với issuer tin cậy; không lấy địa chỉ AS từ header/body của Client không đáng tin. Nếu AS công bố metadata động, phải xác minh issuer và hạn chế redirect, DNS/rebinding và địa chỉ đích theo policy.

### 9.3. Mã giả phía Resource Server

~~~python
def validate_opaque_access_token(raw_token, now):
    if not valid_bearer_input_size(raw_token):
        return api_error(401, "invalid_token")

    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v3"
    }
    key = hmac_cache_key(raw_token, context)

    info = verified_introspection_cache.get_valid(key, now)
    if info is None:
        try:
            info = configured_as.introspect(
                token=raw_token,
                caller_auth_method="client_secret_basic",
                caller_credentials=load_secure_credentials(),
                use_tls=True,
                timeout_ms=300
            )
        except (CallerAuthenticationError, CallerAuthorizationError):
            # Credential/quyền của RS gặp vấn đề; không quy thành token user hết hạn.
            return api_error(503, "token_validation_unavailable")
        except (NetworkError, TimeoutError, UpstreamServerError):
            return api_error(503, "token_validation_unavailable")

        if not trusted_response_schema(info):
            return api_error(503, "token_validation_unavailable")

        verified_introspection_cache.put_if_safe(
            key=key,
            info=info,
            now=now,
            max_positive_ttl=20,
            max_negative_ttl=3
        )

    if info.get("active") is not True:
        return api_error(401, "invalid_token")

    exp = info.get("exp")
    if exp is not None and now >= exp:
        return api_error(401, "invalid_token")

    if "orders-api" not in normalize_audience(info.get("aud")):
        return api_error(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return api_error(403, "insufficient_scope")

    return continue_with_resource_level_authorization(info)
~~~

Trong production, việc cache phải đảm bảo **TTL không vượt exp**, phản hồi phải được xác minh đúng nguồn, các lỗi có HTTP code/WWW-Authenticate phù hợp, và policy khi metadata bắt buộc vắng mặt phải được định nghĩa. Những con số **300 ms**, **20 giây**, **3 giây** là ví dụ, không phải yêu cầu chuẩn.

**Quan trọng:** Một lỗi 401 từ AS do credential introspection sai là **lỗi xác minh của RS**, không phải bằng chứng access token của Client sai. RS fail closed và báo lỗi tạm thời thích hợp, đồng thời cảnh báo đội vận hành về credential bị hết hạn hoặc cấu hình sai.

## 10. Rate limit, chống token scanning và rò rỉ metadata

Bảo vệ endpoint không chỉ nằm ở xác thực caller. Một RS có credential hợp lệ vẫn có thể bị xâm nhập hoặc bị lợi dụng để dò hàng triệu giá trị token.

### 10.1. Các biện pháp giới hạn

- **Rate limit/quota** theo định danh caller được xác thực, tenant và resource.
- **Giới hạn kích thước tham số token** và toàn bộ form body.
- **Giới hạn concurrency** và timeout tại introspection endpoint.
- **Phát hiện tỷ lệ active=false bất thường**, nhiều token không tồn tại và hành vi quét liên tục.
- **Audit** danh tính caller, resource/tenant, kết luận xác thực/phân quyền và request ID.
- **Không tiết lộ thông tin qua phản hồi lỗi hoặc timing khác biệt quá rõ** giữa token tồn tại và không tồn tại khi caller không được phép biết.
- **Quản lý vòng đời credential RS**: cấp, luân chuyển, thu hồi ngay khi nghi bị lộ.

Một tập token ngẫu nhiên dài không thay thế các kiểm soát này; brute-force khó nhưng **metadata probing hoặc token bị lộ** vẫn là mối nguy thực tế.

### 10.2. Chính sách log

**Không ghi**:

- Giá trị access token trong tham số **token**.
- Header **Authorization** chứa Client secret hoặc bearer token truy cập introspection.
- **client_assertion** đã ký, private key, refresh token, DPoP proof nhạy cảm không cần thiết.
- Toàn bộ response metadata chứa subject hoặc scope nếu không có lý do và quyền truy cập phù hợp.

**Có thể ghi theo nguyên tắc tối thiểu**: request ID, caller ID đã xác thực, tenant/issuer đã được xác minh, loại lỗi, thời gian xử lý, trạng thái HTTP, thông tin tổng hợp và định danh token dẫn xuất an toàn (HMAC có ngữ cảnh) phục vụ đối chiếu.

### 10.3. Kiểm soát truy cập mạng và WAF là lớp bổ sung

Có thể hạn chế introspection endpoint bằng private connectivity, allowlist IP, mTLS, firewall, WAF và API gateway. Những biện pháp đó không thay thế xác thực/phân quyền ứng dụng; cần phối hợp để ngăn **bypass Gateway**, giả identity header và gửi credential tới endpoint sai.

## 11. Xoay vòng credential và xử lý sự cố introspection

### 11.1. Luân chuyển Client secret

Khi RS sử dụng Basic, cần một kế hoạch rotation:

1. AS cho phép cập nhật hoặc tạm thời duy trì hai phiên bản secret trong thời gian chuyển đổi nếu hệ thống hỗ trợ.
2. Secret mới được lưu trong secret manager; RS triển khai cấu hình mới mà không in secret ra log.
3. Kiểm thử introspection với secret mới, bảo đảm mọi RS instance và vùng đã cập nhật.
4. Thu hồi secret cũ theo kế hoạch; kiểm tra số lượng lỗi 401 từ introspection.
5. Khi phát hiện rò rỉ, thu hồi khẩn cấp và kiểm soát blast radius; mỗi RS nên có credential riêng.

Không nên deploy secret mới ở một vùng rồi chặn secret cũ ngay nếu còn node hợp lệ chưa cập nhật, trừ khi tình huống an ninh buộc phải chặn khẩn cấp.

### 11.2. Luân chuyển khóa private_key_jwt

Cần quản lý **kid**, khóa công khai đăng ký tại AS, private key phía RS, thời hạn assertion và cơ chế ngăn replay. Phải bảo đảm RS và AS chấp nhận khóa mới đúng lúc, không tự động tin JWKS hoặc key URL do request chưa xác thực cung cấp.

### 11.3. Gia hạn chứng thư mTLS

Phải theo dõi chứng thư sắp hết hạn, root/intermediate CA, tên định danh đã đăng ký, quy trình thay thế private key và nơi kết thúc TLS. Nếu TLS đi qua Gateway, phải xác minh đúng bối cảnh và chỉ tin header danh tính do Gateway được xác thực tạo ra.

### 11.4. AS outage và chính sách fail closed

Nếu AS không phản hồi hoặc caller authentication thất bại, RS không có thông tin xác minh mới. Hệ thống nên **fail closed**: không cấp quyền dựa trên token chưa được xác minh.

Có thể sử dụng **kết quả introspection đã xác minh còn hiệu lực trong cache**, đúng issuer/audience/policy và chưa vượt exp, nếu chính sách cho phép. **Không** dùng cache đã hết hạn để duy trì truy cập vô thời hạn chỉ vì AS đang lỗi.

Phân biệt rõ:

- **401 introspection:** thường lỗi credential/quyền của RS; cần cảnh báo vận hành.
- **200 active=false:** AS trả kết luận token không còn hoạt động trong ngữ cảnh.
- **Timeout/5xx:** lỗi phụ thuộc AS; không suy token hết hạn.
- **200 active=true:** chỉ là một điều kiện; RS vẫn áp audience, scope, thời hạn và quyền đối tượng.

### 11.5. Caching ảnh hưởng độ trễ thu hồi

Giả sử RS cache active true trong 30 giây. AS thu hồi opaque token sau 5 giây. RS vẫn có thể dùng metadata cũ đến khi cache hết hạn, trừ khi có invalidation.

~~~text
10:00:00  RS introspect: active=true, exp=10:10:00
10:00:00  Cache TTL 30 giây
10:00:05  AS thu hồi token
10:00:10  RS vẫn có cache active=true
10:00:30  Cache hết hạn; introspection mới trả active=false
~~~

**Độ mạnh xác thực request introspection** và **độ trễ thu hồi token** là hai vấn đề khác nhau: xác thực RS ngăn kẻ không được phép dùng endpoint; TTL quyết định lúc nào RS cập nhật trạng thái. Cần thiết kế cả hai.

## 12. Ví dụ cấu hình mô hình nhiều Resource Server

Giả sử một AS phục vụ hai API:

- **orders-api** chỉ cần scope orders:read/orders:write và token có audience orders-api.
- **payments-api** chỉ cần scope payments:execute và token có audience payments-api.

Một cấu hình quyền của AS có thể được mô tả:

~~~yaml
authorization_server:
  introspection_endpoint:
    path: "/oauth2/introspect"
    require_tls: true
    require_caller_authorization: true

  introspection_callers:
    orders-api-introspection-client:
      authentication_method: "private_key_jwt"
      allowed_audiences: ["orders-api"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "sub"]
      quota_per_minute: 6000

    payments-api-introspection-client:
      authentication_method: "mtls"
      allowed_audiences: ["payments-api"]
      allowed_metadata: ["active", "scope", "aud", "iss", "exp", "client_id"]
      quota_per_minute: 3000

  metadata_policy:
    unauthorized_token_visibility: "active_false"
    redact_sensitive_fields: true
~~~

**Cấu hình này chỉ có giá trị minh họa**, không phải cú pháp hay trường chuẩn của một AS cụ thể. Tên phương thức, cách đăng ký khóa/chứng thư, danh tính audience và chính sách phản hồi không hợp lệ phải được kiểm chứng với sản phẩm AS đang dùng.

### 12.1. Vì sao không dùng một credential chung?

Nếu cả orders-api và payments-api dùng một Client ID/secret chung, AS có thể khó biết API nào đang introspect token và khó ngăn một API đọc metadata token của API khác. Chia credential theo **RS identity hoặc security boundary** giúp:

- Giới hạn phạm vi khi một credential bị lộ.
- Định nghĩa quyền introspection riêng theo audience/tenant.
- Áp quota và audit theo dịch vụ.
- Thu hồi credential của một API mà không làm mọi API khác ngừng hoạt động.
- Luân chuyển credential theo từng nhóm triển khai.

Credential riêng không miễn quyền kiểm tra **audience tại RS**; đây vẫn là bước cần thiết để tránh sử dụng token sai API.

## 13. Bảng kiểm thử xác thực request introspection

| Kịch bản | Kết quả mong đợi |
|---|---|
| Không có credential truy cập introspection | Endpoint từ chối; không tiết lộ active/metadata token |
| Client secret sai | Lỗi xác thực caller thích hợp; không chạy như một kết quả active=false đơn thuần |
| Caller đã bị khóa | Từ chối dù credential từng hợp lệ |
| Credential hợp lệ nhưng không có quyền dùng endpoint | Từ chối theo policy, không trả metadata |
| orders-api introspect token payments-api | Không lộ metadata; áp policy active=false/từ chối thích hợp |
| Tenant A introspect token tenant B | Không tiết lộ trạng thái hay dữ liệu tenant B |
| Request thiếu tham số token | Lỗi invalid_request phù hợp |
| token_type_hint sai hoặc không có | Không trở thành bằng chứng quyền; AS xử lý theo RFC và policy |
| Caller hợp lệ, token không tồn tại | HTTP 200 với active=false theo hợp đồng RFC 7662 |
| Caller hợp lệ, token hết hạn | HTTP 200 với active=false theo hợp đồng |
| Caller hợp lệ, token đã bị thu hồi | HTTP 200 với active=false theo hợp đồng |
| Caller hợp lệ, token active, đúng audience | HTTP 200 active=true cùng metadata tối thiểu được phép |
| Response active=true thiếu metadata mà RS bắt buộc | RS từ chối hoặc áp ràng buộc tin cậy thay thế đã thiết kế |
| Basic qua HTTP không có TLS | Bị ngăn; không truyền secret ra kênh không bảo vệ |
| private_key_jwt có chữ ký sai | Từ chối caller |
| private_key_jwt có aud sai hoặc exp hết hạn | Từ chối caller |
| private_key_jwt bị replay jti | Bị phát hiện/từ chối theo policy chống replay |
| mTLS cert không được tin cậy | Không xác thực caller |
| mTLS cert không khớp định danh RS đăng ký | Từ chối hoặc không phân quyền |
| Gateway chuyển header định danh do Client giả | Header giả bị xóa, không được tin |
| RS lấy introspection URL từ Client header | Phải từ chối/không cho SSRF hoặc credential exfiltration |
| Token dài quá giới hạn an toàn | Từ chối đầu vào trước khi tốn tài nguyên quá mức |
| Caller gửi lượng lớn token giả | Quota/rate limit, audit và cảnh báo |
| AS timeout, RS không có cache còn hạn | RS fail closed, không nhầm thành token expired |
| RS credential bị rotation mà chưa cập nhật | Cảnh báo vận hành rõ ràng, không bắt Client refresh user token |
| Token active bị thu hồi khi RS đang cache | Độ trễ phát hiện nằm trong mục tiêu đã thiết kế |

Nên kiểm thử bằng **nhiều tenant, nhiều API, nhiều AS node và các lỗi gateway/secret rotation**, không chỉ unit test một hàm so sánh Client secret. Phải bảo đảm hệ thống phản hồi an toàn trong cả tình huống caller không được phép và tình huống token không hợp lệ.

## 14. Tình huống thực tế

### 14.1. Sự cố: mọi API đều trả 401 dù access token còn hoạt động

Một hệ thống dùng opaque token bất ngờ ghi nhận hàng loạt request bị từ chối. Kỹ sư thấy introspection endpoint trả **401** và cho rằng access token người dùng đã hết hạn, nên bật Client tự refresh lại token liên tục.

Thực tế: **Client secret của orders-api dùng để gọi introspection đã bị luân chuyển tại AS**, nhưng RS chưa nhận secret mới.

**Phân tích:**

- Request introspection không xác thực được **bên gọi**.
- AS chưa thể đưa ra kết luận token người dùng inactive.
- Việc Client liên tục refresh access token không sửa được credential RS và làm token endpoint quá tải.
- RS cần fail closed, trả lỗi xác minh tạm thời phù hợp và cảnh báo vận hành về sai credential introspection.

**Cách phòng tránh:** rotation có giai đoạn chuyển đổi, secret manager cập nhật đồng bộ, phân loại lỗi introspection riêng với lỗi API, metrics và alerting rõ ràng.

### 14.2. Sự cố: Resource Server A đọc được thông tin token của Resource Server B

Một AS cho mọi RS dùng cùng Client secret introspection. **orders-api** có thể hỏi trạng thái token dành cho **payments-api** và nhận sub/scope của chủ thể thanh toán.

**Lỗ hổng:** xác thực bên gọi có tồn tại nhưng **phân quyền metadata theo audience chưa được thực hiện**.

**Khắc phục:** cấp danh tính/credential theo RS, ràng buộc audience và tenant, chỉ trả metadata cần thiết, kiểm thử truy vấn chéo audience. Tại mỗi RS vẫn phải kiểm tra audience trước khi cấp quyền cho request.

### 14.3. Sự cố: Gateway cho phép Client tự khai identity

Gateway kết thúc mTLS, rồi gửi header **X-Verified-Client: orders-api** tới AS. Nhưng Gateway không xóa header do Client bên ngoài cung cấp, và backend AS tin header ấy.

**Lỗ hổng:** attacker tự gửi header để giả mạo một RS được phép introspect.

**Khắc phục:** Gateway xóa/ghi đè header không đáng tin, bảo vệ kết nối Gateway–AS, chỉ chấp nhận identity context từ hop được xác thực, và có cơ chế chống bypass Gateway.

## 15. Checklist triển khai

- [ ] Introspection endpoint chỉ chấp nhận HTTPS và được RS lấy từ cấu hình/metadata issuer tin cậy.
- [ ] Có cơ chế xác thực/ủy quyền caller introspection đúng hợp đồng AS, không mở công khai.
- [ ] Mỗi RS hoặc ranh giới bảo mật quan trọng có danh tính và quyền riêng khi phù hợp.
- [ ] Basic secret được bảo vệ và có rotation; cân nhắc private_key_jwt/mTLS theo yêu cầu.
- [ ] Nếu dùng private_key_jwt, kiểm tra signature, khóa, aud, exp, jti và chống replay.
- [ ] Nếu dùng mTLS, xác minh certificate chain, định danh RS và nguồn identity sau TLS termination.
- [ ] Nếu dùng Bearer bảo vệ introspection, token endpoint-credential phải khác mục đích với token đang được hỏi.
- [ ] AS phân quyền RS theo audience/tenant và giới hạn metadata trả về.
- [ ] Không tin resource/tenant/caller ID do Client tự khai để nới quyền.
- [ ] Request dùng POST form encoding, có tham số token và token_type_hint chỉ là gợi ý.
- [ ] Phân biệt **401/403 của caller**, **200 active=false của token**, **timeout/5xx của AS**.
- [ ] RS không cấp quyền chỉ vì introspection trả HTTP 200; kiểm tra active, exp, aud, scope và quyền tài nguyên.
- [ ] Có rate limit, quota, giới hạn request body và phát hiện token scanning.
- [ ] Không ghi token được hỏi, credential RS, client assertion hay toàn bộ metadata nhạy cảm vào log.
- [ ] Introspection cache có key đúng token/issuer/audience/tenant, TTL không vượt exp và giới hạn độ trễ thu hồi.
- [ ] Khi AS lỗi và không có metadata còn hiệu lực, RS fail closed; không dùng token “trông hợp lệ” để bỏ qua xác minh.
- [ ] Giám sát 401 của introspection riêng với 401 của Resource API để tránh vòng lặp refresh không cần thiết.
- [ ] Có kiểm thử credential rotation, multi-tenant, chéo audience, Gateway bypass, SSRF và sự cố nhiều vùng.

## 16. Câu hỏi ôn tập

1. Vì sao **token** trong form body không thể tự đóng vai trò chứng thực Resource Server được phép gọi introspection?
2. RFC 7662 yêu cầu gì về kiểm soát quyền truy cập introspection endpoint?
3. **Xác thực caller** và **xác minh trạng thái access token** là hai việc khác nhau thế nào?
4. Khi AS trả **401** cho introspection request, RS có thể khẳng định access token người dùng đã hết hạn không?
5. Khi AS trả **200 + active=false**, điều đó khác gì một lỗi TLS hoặc Client secret sai?
6. Phương thức client_secret_basic có những rủi ro nào, và Base64 có bảo mật được Client secret không?
7. private_key_jwt cần xác minh những ràng buộc nào ngoài chữ ký?
8. mTLS để RS xác thực introspection khác mTLS certificate-bound access token ở điểm nào?
9. Vì sao một RS đã xác thực thành công vẫn không được introspect token mọi audience/tenant?
10. Khi Gateway chuyển identity context cho AS, cần kiểm soát gì để chống giả header?
11. Khi lỗi introspection xảy ra, RS cần kết hợp caching và fail closed như thế nào?
12. Nếu token active và đúng scope nhưng audience không dành cho orders-api, Resource API nên làm gì?

**Ghi nhớ:** Một introspection endpoint an toàn cần thực hiện **hai tầng kiểm soát tách biệt**: (1) **xác thực và phân quyền bên gọi request introspection**, và (2) **xác minh token đang được hỏi rồi chỉ trả metadata phù hợp**. Với opaque access token, RS sử dụng kết quả ấy để kiểm tra **active, audience, scope, thời hạn, thu hồi và quyền tài nguyên**. Không nhầm **401 của credential RS** với **active=false của token**; khi không thể xác minh, áp nguyên tắc **fail closed**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): request/response, authorization của caller, active và metadata.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client authentication, endpoint access và yêu cầu bảo vệ credential.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): khi introspection endpoint được bảo vệ bằng Bearer token.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): signed JWT assertion phục vụ Client authentication.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS Client authentication và phân biệt token ràng buộc chứng thư.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): introspection endpoint metadata và cấu hình issuer.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): trạng thái token bị thu hồi trước hạn.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành an toàn khi thiết kế và vận hành OAuth 2.0.
