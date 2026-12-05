# Trường exp trong introspection response

> **Chương:** Introspection response  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu học tập:** Hiểu chính xác ý nghĩa, kiểu dữ liệu và cách sử dụng trường **exp** trong phản hồi OAuth 2.0 Token Introspection; xử lý giới hạn thời gian của **opaque access token** tại Resource Server, phân biệt **exp** với **active**, **expires_in**, **iat** và **nbf**; thiết kế caching, phát hiện thu hồi, kiểm tra scope/audience và xử lý lỗi an toàn.

## 1. Vì sao Resource Server cần trường exp?

Khi Client gửi một **opaque access token** đến Resource Server (RS), RS **không thể đọc chuỗi token để biết khi nào nó hết hạn**. Authorization Server (AS) quản lý việc phát hành và trạng thái token. RS thường gọi **introspection endpoint** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662) để lấy thông tin xác minh.

Phản hồi thành công cho một token đang hoạt động có thể có dạng:

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "iat": 1893455100,
  "exp": 1893456000
}
~~~

Trong đó, **exp** cho RS biết **mốc thời gian cuối cùng mà token được phép còn hiệu lực** theo metadata được AS cung cấp. Với giá trị trên:

- **iat = 1893455100:** 31/12/2029 lúc 23:45:00 UTC.
- **exp = 1893456000:** 01/01/2030 lúc 00:00:00 UTC.
- Khoảng cách là **900 giây = 15 phút**.
- Nếu token không bị thu hồi hoặc vô hiệu hóa sớm, RS có thể chấp nhận nó **trước**, nhưng không phải **tại hay sau**, mốc exp khi các điều kiện khác đều hợp lệ.

**exp là giới hạn thời gian, không phải toàn bộ kết luận phân quyền.** Một token còn trước exp vẫn có thể bị thu hồi, sai audience, thiếu scope, không được phép dùng ở RS hiện tại hoặc không có quyền truy cập bản ghi cụ thể.

Bài này tập trung vào **cách hiểu và sử dụng trường exp**. Các ví dụ về cache và quyền đều nhằm làm rõ vì sao việc so sánh exp phải được đặt trong toàn bộ quy trình xác minh opaque token.

## 2. Định nghĩa exp theo RFC 7662

Trong [RFC 7662, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2), **exp** là một thuộc tính **tùy chọn** trong phản hồi introspection. Nó được mô tả là **integer timestamp**, đo bằng **số giây tính từ 00:00:00 UTC ngày 01/01/1970**, chỉ thời điểm token hết hạn theo ý nghĩa tương ứng với claim **exp** của JWT trong [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4).

Các thuộc tính cốt lõi:

| Thuộc tính | Ý nghĩa |
|---|---|
| **Tên JSON** | **exp** (chữ thường, đúng tên trường) |
| **Kiểu theo RFC 7662** | Số nguyên thời gian, trong JSON là **number**, không phải chuỗi |
| **Đơn vị** | **Giây**, không phải mili giây |
| **Mốc gốc** | 00:00:00 UTC ngày 01/01/1970 (Unix epoch) |
| **Ý nghĩa** | Mốc mà sau đó token không còn được phép chấp nhận theo thời hạn |
| **Tính bắt buộc** | **Tùy chọn** trong introspection response |
| **Nguồn tin cậy** | AS cung cấp metadata sau khi RS truy vấn introspection được bảo vệ |
| **Trách nhiệm RS** | Áp chính sách thời hạn và tiếp tục kiểm tra audience, scope, quyền nghiệp vụ |

Trong OAuth introspection:

- **active** là thuộc tính Boolean **bắt buộc** của phản hồi theo RFC 7662.
- **exp** là thuộc tính **không bắt buộc**, có thể xuất hiện khi AS có và cho phép công bố thông tin thời hạn.
- Việc có **exp** không thay thế kiểm tra **active**.
- Việc thiếu **exp** cũng **không** có nghĩa token sống mãi.

### 2.1. Ví dụ đúng và sai về kiểu dữ liệu

~~~json
{
  "active": true,
  "exp": 1893456000
}
~~~

Đây là cách biểu diễn số nguyên JSON phù hợp với mô tả trong RFC 7662.

~~~json
{
  "active": true,
  "exp": "1893456000"
}
~~~

Đây là **chuỗi ký tự**, không phải số nguyên JSON. RS không nên mặc nhiên chấp nhận kiểu dữ liệu này khi hợp đồng introspection quy định số nguyên. Cần kiểm tra schema theo hợp đồng AS, tránh phép chuyển kiểu tùy tiện làm phát sinh lỗi xác minh.

~~~json
{
  "active": true,
  "exp": 1893456000000
}
~~~

Đây là ví dụ giá trị **mili giây**, lớn hơn giá trị đúng **1.000 lần**. Nếu một hệ thống diễn giải nó là giây, token có thể được xem như còn hiệu lực rất lâu. AS và RS phải dùng **cùng một đơn vị** và có kiểm tra tính hợp lý của thời gian.

Không dùng dạng thời gian như **"2030-01-01T00:00:00Z"** ở chính trường exp trừ khi một profile/extension riêng thay đổi hợp đồng; theo RFC 7662, exp là timestamp số nguyên. Có thể chuyển sang ISO 8601 cho **hiển thị, log an toàn hoặc kiểm thử**, nhưng không thay kiểu wire format chuẩn.

### 2.2. exp không phải một chuỗi bí mật cần giải mã

Trong opaque token, giá trị access token có thể như:

~~~text
c5L8qN3wP9aV2mK7xH4rT1zE6uJ0sB8dY5fG2nR4pQ
~~~

RS không thể tìm exp bằng cách cắt chuỗi, Base64-decode hoặc đếm ký tự. **exp nằm trong metadata tin cậy** mà RS nhận qua introspection hoặc một nguồn trạng thái AS được ủy quyền tương đương.

Điểm này phân biệt opaque token với JWT access token ký số: JWT thường chứa exp trong payload, nhưng RS chỉ được tin claim đó **sau khi xác minh chữ ký, issuer, audience và các kiểm tra cần thiết**. Không được đọc một JWT chưa xác minh rồi dùng exp làm cơ sở cấp quyền.

## 3. Quy tắc biên: tại exp token đã hết hạn chưa?

Quy tắc thời gian có thể biểu diễn như sau:

~~~text
Token chưa hết hạn theo exp: now < exp
Token đến hạn hoặc quá hạn: now >= exp
~~~

**now** ở đây phải là thời gian hiện tại đáng tin cậy, được biểu diễn **cùng đơn vị giây epoch** với exp. Theo [RFC 7519, mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4), thời điểm hiện tại phải **trước** exp; cách diễn đạt này được dùng làm cơ sở cho ý nghĩa exp trong introspection.

Ví dụ:

| Thời điểm xác minh (UTC) | So với exp = 00:00:00 | Trạng thái theo riêng exp |
|---|---|---|
| 31/12/2029 23:59:58 | Còn 2 giây | Chưa hết hạn |
| 31/12/2029 23:59:59 | Còn 1 giây | Chưa hết hạn |
| **01/01/2030 00:00:00** | **Đúng bằng exp** | **Đã hết hạn** |
| 01/01/2030 00:00:01 | Quá 1 giây | Đã hết hạn |
| 01/01/2030 00:05:00 | Quá 5 phút | Đã hết hạn |

Trước hạn **không đồng nghĩa chắc chắn được phép**: RS vẫn phải biết token active, đúng audience, đủ scope và quyền dữ liệu.

### 3.1. Điều kiện khuyến nghị

Một biểu thức minh họa cho RS:

~~~text
permit_request =
    trusted_introspection_response
    AND active == true
    AND (exp is absent under explicitly approved policy OR now < exp)
    AND audience_matches_resource_server
    AND required_scopes_are_present
    AND domain_authorization_allows_resource
~~~

Nếu chính sách RS **bắt buộc có exp**, nhánh “exp is absent” phải dẫn đến **từ chối**, không được tự suy ra hiệu lực không giới hạn.

Đối với dịch vụ rủi ro cao, nên lựa chọn rõ **độ tươi mới của trạng thái token**, TTL cache và khả năng thu hồi; không để mỗi microservice tự ngầm thêm một khoảng gia hạn sau exp.

### 3.2. Dung sai đồng hồ có làm exp thay đổi không?

AS và RS có thể chênh lệch đồng hồ vài giây. Một số hệ thống chấp nhận dung sai nhỏ để tránh từ chối nhầm token còn hợp lệ. Tuy nhiên, **dung sai làm thay đổi cửa sổ chấp nhận token**, nhất là khi nó cho phép tiếp tục chấp nhận sau exp.

Đối với hệ thống opaque token:

- Đồng bộ thời gian bằng cơ chế tin cậy và giám sát sai lệch (clock drift).
- Ưu tiên **giới hạn cache trước exp** và từ chối thận trọng khi đồng hồ không chắc chắn.
- Nếu policy có leeway, phải xác định biên rõ ràng, lý do bảo mật và kiểm thử tính nhất quán AS–RS.
- Không tự động cộng **30 giây, 1 phút hoặc 5 phút** chỉ vì “mạng chậm”.
- Nếu introspection trả **active = false**, không được dùng leeway để biến nó thành active true.

**Fail closed** là nền tảng: không kéo dài hiệu lực token chỉ vì RS không xác minh được tình trạng hiện tại.

## 4. So sánh exp, expires_in, iat, nbf và active

Các trường về thời gian dễ bị nhầm khi Client và RS cùng sử dụng OAuth 2.0.

| Trường | Thường xuất hiện ở đâu? | Đơn vị/kiểu | Trả lời câu hỏi nào? |
|---|---|---|---|
| **expires_in** | Phản hồi **token endpoint** | Khoảng thời gian **giây** | Client được thông báo token còn sống khoảng bao lâu? |
| **exp** | Metadata introspection hoặc JWT claim | Mốc thời gian epoch theo **giây** | Token hết hạn tại thời điểm nào? |
| **iat** | Metadata introspection hoặc JWT claim | Mốc thời gian epoch | Token được phát hành khi nào? |
| **nbf** | Một số metadata/token profile | Mốc thời gian epoch | Trước thời điểm nào token chưa được dùng? |
| **active** | Phản hồi introspection | **Boolean** | AS có xác nhận token hiện đang hoạt động trong ngữ cảnh kiểm tra không? |

Trong RFC 7662, **active** là trường bắt buộc; **exp**, **iat**, **nbf** và nhiều metadata khác là tùy chọn. AS có thể dùng nbf và exp khi xác định active, nhưng RS không nên giả định mọi AS đều công bố chúng.

### 4.1. expires_in: thời hạn tương đối dành cho Client

Ví dụ phản hồi token endpoint:

~~~json
{
  "access_token": "opaque-token-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

**expires_in = 900** nghĩa là thời hạn được thông báo ở thời điểm cấp là khoảng **900 giây**, không phải mốc Unix epoch. Client dùng nó để **chủ động xin token mới trước hạn**.

RS **không được tin một giá trị expires_in do Client tự gửi trong request API**. RS nhận opaque token và xác minh trạng thái qua AS hoặc nguồn trạng thái tin cậy.

### 4.2. exp: mốc tuyệt đối dành cho việc giới hạn chấp nhận

Ví dụ introspection:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Với metadata này, RS có thể tính thời gian còn lại:

~~~text
remaining_seconds = exp - now_epoch_seconds
~~~

Nếu kết quả **<= 0**, token đã hết hạn theo trường exp. Nếu kết quả dương, RS mới biết token **chưa hết hạn theo exp**; chưa đủ để kết luận toàn bộ quyền truy cập hợp lệ.

### 4.3. iat: thời điểm cấp, không thay thế exp

Nếu response có:

~~~json
{
  "iat": 1893455100,
  "exp": 1893456000,
  "active": true
}
~~~

Ta có thể tính thời gian dự kiến giữa hai mốc là 900 giây. Nhưng **iat một mình** không nói AS đã cấp token với TTL bao nhiêu và không chứng minh token chưa bị thu hồi.

Không tự đặt **exp = iat + 15 phút** nếu hợp đồng AS không bảo đảm TTL cố định đó.

### 4.4. nbf: chưa được chấp nhận trước mốc nào

Nếu AS cung cấp **nbf**, RS có thể áp chính sách chỉ chấp nhận token từ thời điểm đó trở đi. Điều kiện có thể là:

~~~text
nbf <= now < exp
~~~

Hai mốc phục vụ hai mục đích khác nhau: **nbf** giới hạn phía trước, còn **exp** giới hạn phía sau. Một token có nbf trong tương lai chưa được dùng dù exp còn xa. Tuy nhiên, **nbf là tùy chọn**; RS không được giả định nó luôn có.

### 4.5. active: kết luận trạng thái, không chỉ phép so sánh exp

AS có thể trả:

~~~json
{"active": false}
~~~

Nguyên nhân có thể là:

- Token đã hết hạn.
- Token bị thu hồi trước hạn.
- Token không tồn tại hoặc sai.
- Token không được coi là hoạt động trong ngữ cảnh bên gọi.
- Các điều kiện trạng thái khác do AS quy định.

**active=false không bắt buộc kèm exp hoặc lý do inactive.** Tránh suy rằng active=false chỉ tương ứng “token hết hạn”.

Ngược lại, **active=true** không có nghĩa token được dùng ở mọi RS: audience, scope và quyền nghiệp vụ vẫn phải được kiểm tra.

## 5. exp xuất hiện thế nào trong phản hồi introspection?

### 5.1. Luồng cơ bản với opaque token

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api (Resource Server)
    participant K as Introspection cache
    participant A as Authorization Server

    C->>R: GET /orders + Bearer opaque token
    R->>K: Tìm metadata token trong ngữ cảnh RS
    alt Cache hit và metadata còn hiệu lực
        K-->>R: active, exp, aud, scope...
    else Cache miss/TTL hết hạn
        R->>A: POST /introspect, RS được xác thực
        alt AS phản hồi thành công
            A-->>R: 200 + active, exp (nếu có), metadata
            R->>K: Cache theo TTL giới hạn
        else AS timeout hoặc lỗi
            A--xR: Không xác minh được
            R-->>C: Lỗi tạm thời, không cấp quyền
        end
    end
    R->>R: Kiểm tra active, exp, aud, scope
    R->>R: Kiểm tra quyền trên đơn hàng
    R-->>C: Cho phép hoặc từ chối
~~~

Trong luồng này, **exp là metadata nằm trong kết quả đã được xác minh nguồn**, không phải thuộc tính mà Client có quyền tự đặt.

### 5.2. Request introspection

Ví dụ theo RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <RESOURCE_SERVER_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-reference&token_type_hint=access_token
~~~

AS phải có cơ chế **xác thực hoặc phân quyền bên gọi introspection**, nhằm tránh endpoint trở thành nơi dò token và metadata. **Authorization: Basic** chỉ là một ví dụ; AS có thể hỗ trợ mTLS, JWT client assertion hoặc một cơ chế quyền truy cập endpoint khác.

**token** trong form body là **token đang được hỏi**. Nó không tự chứng minh rằng bên gọi có quyền introspect. Chỉ truy vấn một endpoint AS đã cấu hình và xác minh tin cậy qua TLS; không lấy URL introspection từ input Client để tránh rò rỉ token/credential.

### 5.3. Phản hồi khi token đang hoạt động

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "scope": "orders:read",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Kết luận **active=true** từ AS và mốc **exp** là **hai điều kiện** mà RS có thể kiểm tra độc lập. Phần metadata còn lại giúp RS áp scope/audience và quyền trên tài nguyên.

### 5.4. Phản hồi khi token đã hết hạn hoặc không hoạt động

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": false
}
~~~

Nếu AS xác định token hết hạn, thông thường nó sẽ không còn được coi là active. AS không bắt buộc tiết lộ exp trong phản hồi inactive, và trả **active=false** là đủ để RS từ chối token.

**Không** yêu cầu AS luôn trả lại exp của token hết hạn để RS tự diễn giải lý do. Việc chỉ trả active=false có thể là quyết định giảm tiết lộ thông tin cho bên gọi.

### 5.5. HTTP 200 không có nghĩa token còn hạn

Một response HTTP **200 OK** chỉ nói request introspection được AS xử lý thành công ở tầng giao thức. Nếu JSON chứa **active=false**, token **không được chấp nhận**. Ngược lại, 401/403 từ introspection endpoint có thể là lỗi xác thực/phân quyền của **Resource Server** khi gọi AS, không phải bằng chứng access token của Client đã hết hạn.

RS nên phân biệt:

| Tín hiệu từ AS | Ý nghĩa đối với RS |
|---|---|
| **200, active=true, exp tương lai** | Có cơ sở tiếp tục xác minh audience, scope, quyền |
| **200, active=true, exp đã qua** | Metadata mâu thuẫn về thời hạn; từ chối theo policy và cảnh báo |
| **200, active=false** | Token không được AS xác nhận là hoạt động; từ chối |
| **200, active=true, thiếu exp** | Áp chính sách riêng cho metadata thiếu; không tự suy sống mãi |
| **401/403 introspection** | Không xác minh được do credential/quyền của caller; xử lý lỗi hạ tầng/policy |
| **Timeout hoặc 5xx** | Không biết token có hợp lệ không; fail closed khi không có cache hợp lệ |

## 6. Nếu phản hồi không có exp thì sao?

**Đây là một trường hợp hợp lệ về mặt cấu trúc RFC 7662.** exp là tùy chọn, nên RS không được thiết kế parser luôn crash khi không thấy exp.

Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"]
}
~~~

AS có thể có cơ chế xác định active dựa trên kho trạng thái nhưng không công bố thời hạn tuyệt đối cho RS. Trong trường hợp đó, RS cần **một hợp đồng kiểm tra rõ ràng**.

### 6.1. Phương án A: yêu cầu exp bắt buộc theo chính sách sản phẩm

Một API rủi ro cao có thể quy định: **RS chỉ chấp nhận kết quả introspection active=true khi metadata có exp hợp lệ**.

~~~text
if exp is missing:
    reject according to the resource-server's metadata policy
~~~

Đây là chính sách nghiêm ngặt hơn yêu cầu tối thiểu của RFC 7662. Phải làm rõ với AS và Client để không bất ngờ từ chối những token đang active do không có exp.

Nếu yêu cầu exp là điều kiện bảo mật, không được tự điền một mốc giả như **now + 24 giờ** khi trường bị thiếu.

### 6.2. Phương án B: dùng active theo hợp đồng AS, hạn chế cache

Một số hệ thống chấp nhận **active=true** mà không có exp vì:

- AS bảo đảm **active** đã phản ánh chính sách hết hạn, thu hồi và các ràng buộc liên quan.
- RS được xác thực và chỉ nhận thông tin cho đúng audience/ngữ cảnh.
- Introspection được thực hiện đủ thường xuyên hoặc cache có **TTL rất ngắn theo ngân sách rủi ro**.
- RS vẫn kiểm tra **audience, scope và quyền trên tài nguyên**.

Nếu exp không được trả, RS **không biết thời hạn còn lại**. Vì vậy, không thể bảo đảm bằng công thức rằng một cache entry active=true sẽ hết trước chính thời điểm token hết hạn. Có thể cần **introspect mỗi request** cho hành động nhạy cảm hoặc yêu cầu AS bổ sung exp.

**Điều quan trọng:** RFC cho phép thiếu exp, nhưng bảo mật thực tế tùy thuộc hợp đồng xác minh và mức độ chấp nhận thông tin trạng thái cũ.

### 6.3. Không tự giải mã opaque token để đi tìm exp

Một thiết kế sai:

~~~text
Introspection không trả exp.
RS thử Base64url-decode access token.
Nếu không thấy exp, cho phép vô thời hạn.
~~~

Opaque token không có cấu trúc claim chuẩn mà RS được phép tin. Quyết định cấp quyền phải dựa trên **metadata tin cậy**, không phải phép đoán từ chuỗi.

## 7. Kiểm tra kiểu dữ liệu và tính hợp lý của exp

Một hệ thống production cần xem introspection response là **dữ liệu nhận từ một thành phần ngoài tiến trình**, dù AS thuộc cùng tổ chức. RS nên xác minh:

1. **Nguồn đáng tin cậy:** HTTPS, certificate/server identity, issuer và endpoint theo cấu hình.
2. **Schema:** active là Boolean; exp nếu có là timestamp dạng số nguyên; metadata khác đúng kiểu.
3. **Đơn vị:** exp được dùng ở **giây Unix**, không bị so sánh nhầm với mili giây.
4. **Giới hạn:** giá trị không vượt kiểu số của môi trường chạy; có giới hạn kích thước response và parser.
5. **Tính hợp lý:** exp ở quá khứ khi active=true là mâu thuẫn phải từ chối; các trường thời gian bất thường cần được ghi nhận.
6. **Ngữ cảnh:** metadata tương ứng đúng token và RS/issuer đang kiểm tra, không dùng nhầm kết quả cache khác.
7. **Trường bắt buộc theo policy:** audience/scope/exp có thể tùy chọn theo RFC nhưng bắt buộc ở hợp đồng nội bộ.

### 7.1. Những lỗi dữ liệu thường gặp

| Dữ liệu nhận được | Lỗi/rủi ro | Xử lý an toàn |
|---|---|---|
| **"exp": "1893456000"** | Kiểu chuỗi thay số | Không tự động coi là hợp lệ; kiểm tra schema/hợp đồng |
| **"exp": 1893456000000** | Có vẻ là mili giây | Không tự chuyển kiểu “cho tiện”; cảnh báo sai hợp đồng |
| **"exp": null** | Thiếu hoặc sai kiểu theo policy | Xử lý như thiếu/không hợp lệ theo chính sách |
| **"exp": -1** | Thời điểm xa trong quá khứ | Token đã hết hạn theo thời gian |
| **"exp": 0** | Mốc Unix epoch | Hết hạn từ rất lâu |
| **"exp": 2147483648** | Vượt giới hạn signed 32-bit | Dùng kiểu đủ rộng; không overflow khiến giá trị đổi dấu |
| **"exp": 1893456000.5** | Không phải số nguyên theo mô tả RFC 7662 | Từ chối hoặc xử lý theo hợp đồng mở rộng được xác minh |
| **"exp": 999999999999999999** | Bất thường và có thể mất chính xác | Kiểm tra giới hạn và policy, không mặc nhiên cấp quyền |
| **active=true, exp đã qua** | Thông tin mâu thuẫn | Từ chối, cảnh báo lỗi AS/cache/đồng hồ |
| **active=false, exp tương lai** | Có thể bị thu hồi sớm | Vẫn từ chối vì active=false |

RS không nên “sửa lỗi” của AS bằng phép tự động nhân/chia 1.000 hoặc ép mọi kiểu thành số. Điều đó làm che khuất sai lệch hợp đồng và có thể tạo **lỗ hổng gia hạn hiệu lực token**.

### 7.2. Đề phòng lỗi 2038 và độ chính xác số

Unix timestamp tính bằng giây có thể vượt phạm vi số nguyên có dấu 32 bit sau năm 2038. Hãy dùng kiểu thời gian hoặc số nguyên **đủ rộng** khi xử lý metadata. Với JavaScript, các epoch seconds hiện đại là số nguyên có thể biểu diễn chính xác trong phạm vi an toàn của Number, nhưng cần kiểm tra giới hạn khi nhận giá trị bất thường; không chuyển sang signed 32-bit bằng toán tử bitwise.

### 7.3. Nguồn thời gian RS

RS nên dùng đồng hồ hệ thống được đồng bộ để so sánh **now** với exp. Với TTL cache theo tiến trình, có thể dùng **đồng hồ đơn điệu (monotonic clock)** để đo thời lượng cache còn hiệu lực và tránh bước nhảy wall clock ảnh hưởng TTL.

Nhưng **exp là mốc UTC tuyệt đối**: không so sánh trực tiếp với monotonic clock không cùng mốc gốc. Cần chuyển đổi đúng khi tính **remaining = exp - now_epoch_seconds**.

## 8. exp là giới hạn cứng của caching introspection

Introspection giúp RS xác minh opaque token, nhưng nếu gọi AS cho mọi request thì hệ thống có thêm độ trễ và tải. RS có thể cache metadata đã xác minh, song **không được dùng cache để kéo dài hiệu lực token qua exp**.

### 8.1. TTL tối đa khi exp có mặt

Giả sử:

~~~text
Token exp: 00:00:00 UTC
Thời điểm RS kiểm tra: 23:59:40 UTC
Còn lại: 20 giây
TTL cache theo policy: 60 giây
Biên an toàn đồng hồ: 3 giây

TTL cache thực dùng = max(0, min(60, 20 - 3))
                     = 17 giây
~~~

Công thức khái niệm:

~~~text
remaining = exp - now_epoch_seconds

positive_cache_ttl = max(
    0,
    min(policy_max_ttl, remaining - safety_margin)
)
~~~

**TTL = 0** nghĩa là **không lưu thêm kết quả active=true**; nó không tự động đồng nghĩa token phải bị từ chối nếu thời điểm request vẫn trước exp và introspection vừa xác minh active=true. Quyết định chấp nhận request vẫn phụ thuộc chính sách kiểm tra active, thời hạn, audience, scope và quyền đối tượng.

### 8.2. Luôn kiểm tra exp khi sử dụng cache

Một lỗi điển hình:

~~~text
23:59:40  AS trả active=true, exp=00:00:00.
23:59:40  RS lưu cache active=true với TTL 60 giây.
00:00:05  RS đọc cache và cho phép vì chỉ kiểm tra active.
~~~

Dù AS làm đúng, RS đã tiếp tục dùng token quá hạn. Cách khắc phục:

- **Giới hạn TTL của cache theo thời gian còn lại.**
- **Tái kiểm tra exp từ metadata ngay tại thời điểm ra quyết định**, kể cả cache hit.
- Nếu token vừa hết hạn giữa lúc xử lý request, có policy rõ đối với request dài, streaming, hoặc hành động thực hiện sau thời điểm kiểm tra ban đầu.
- Theo dõi và giám sát cache entry hết hạn, sai TTL và clock drift.

### 8.3. Mô hình cache-key phù hợp

Cache key nên phân biệt đúng token và ngữ cảnh xác minh:

~~~text
cache_key = HMAC(cache_secret, raw_access_token)
          + trusted_issuer_id
          + resource_server_audience
          + tenant_or_policy_context
~~~

Trong triển khai thực tế phải mã hóa/ghép các thành phần không nhập nhằng. Không nên dùng raw bearer token làm key dễ đọc hoặc log, và không dùng vài ký tự đầu token vì có nguy cơ va chạm làm trả metadata sai.

Khi các Resource Server khác nhau dùng chung cache, phải tránh tái sử dụng kết quả introspection của **orders-api** cho **payments-api** nếu hai API có audience hoặc quyền khác nhau.

### 8.4. Thời gian sống của cache không phải thời gian sống của token

Giả sử exp còn 15 phút nhưng policy cache chỉ cho 20 giây. Sau 20 giây, **cache hết hạn**, chứ **token chưa chắc đã hết hạn**. RS phải introspect lại hoặc dùng nguồn tin cậy khác.

Ngược lại, nếu cache policy 20 phút nhưng exp chỉ còn 3 phút, token **hết hạn trước**, nên cache không được làm tăng tuổi thọ token.

| Khái niệm | Mục đích | Có được kéo dài token không? |
|---|---|---|
| **Token TTL / exp** | Giới hạn thời gian credential có thể được chấp nhận | Không |
| **Positive cache TTL** | Giảm tần suất introspection cho token đã xác minh | Không |
| **Negative cache TTL** | Giảm lặp kiểm tra token inactive/sai | Không |
| **Request timeout** | Giới hạn thời gian chờ AS | Không |
| **Client refresh threshold** | Chủ động xin token mới trước hạn | Không |

### 8.5. exp không loại bỏ độ trễ nhận biết thu hồi

Token còn 10 phút mới đến exp nhưng AS có thể **thu hồi ngay** do lộ token hoặc rút quyền. Nếu RS đã cache active=true, nó có thể không biết thu hồi cho tới khi cache hết hạn hoặc nhận sự kiện invalidation.

**exp giúp RS biết ranh giới hết hạn**, còn **TTL/invalidation giúp giới hạn độ trễ nhận biết thay đổi trạng thái trước hạn**. Hai rủi ro khác nhau, cần hai cơ chế tương ứng.

## 9. Mối quan hệ giữa exp và active trong vòng đời token

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Token được phép dùng
    Active --> Expired: now >= exp
    Active --> Revoked: Thu hồi trước exp
    Active --> Invalidated: Grant hoặc policy thay đổi
    Expired --> [*]
    Revoked --> [*]
    Invalidated --> [*]
    note right of Active
      active=true chỉ khi AS xác nhận
      trong ngữ cảnh token được kiểm tra
    end note
~~~

Sơ đồ mô tả logic, không bắt buộc AS có cùng tên trạng thái trong cơ sở dữ liệu.

### 9.1. active=false dù exp còn tương lai

Ví dụ:

~~~json
{
  "active": false
}
~~~

Một token có thể bị thu hồi khi vẫn còn nhiều phút trước exp. Vì vậy, **exp trong tương lai không thể ghi đè active=false**.

### 9.2. active=true nhưng exp đã qua

Ví dụ bất nhất:

~~~json
{
  "active": true,
  "exp": 1893456000
}
~~~

Nếu RS xác minh tại **00:00:05 UTC ngày 01/01/2030**, điều kiện thời hạn đã không đạt. RS nên **từ chối token**, đồng thời ghi nhận vấn đề để điều tra: đồng hồ AS/RS lệch, cache stale, AS tính active sai hoặc metadata không nhất quán.

Không được dùng active=true để bỏ qua exp đã quá hạn nếu chính sách yêu cầu kiểm tra exp.

### 9.3. exp đã qua trong khi RS chưa gọi AS lần nữa

Nếu RS đang giữ metadata cache có exp, nó không cần chờ một response active=false mới để biết token đã quá hạn theo thời gian. Chính phép so sánh **now >= exp** đã cung cấp căn cứ từ chối. Đây là một lợi ích vận hành quan trọng của việc AS công bố exp cho RS.

### 9.4. Chính sách thu hồi có thể dựa trên nhiều điều kiện

AS có thể đánh dấu token inactive khi:

- Token tới exp.
- Client bị khóa hoặc grant bị thu hồi.
- Người dùng rút quyền hoặc tài khoản bị vô hiệu hóa theo chính sách.
- Access token bị phát hiện lộ hoặc bị thu hồi qua revocation endpoint.
- Token không được công nhận trong ngữ cảnh Resource Server/tenant đang hỏi.

Không mặc định **đăng xuất luôn thu hồi mọi access token** trong mọi hệ thống; đó là quyết định triển khai. Dù nguyên nhân nào, **RS không được cho phép active=false chỉ vì exp chưa tới**.

## 10. Kiểm tra exp cùng scope, audience và quyền dữ liệu

Một token chưa hết hạn có thể vẫn phải bị từ chối vì được cấp cho API khác hoặc thiếu scope.

Giả sử **orders-api** yêu cầu:

~~~text
issuer expected = https://auth.example.vn
audience needed = orders-api
scope needed = orders:read
domain policy   = user có quyền xem đơn hàng cụ thể
~~~

AS trả:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["payments-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Dù thời điểm hiện tại còn trước exp, orders-api **phải từ chối** vì **audience không khớp**.

Ví dụ khác:

~~~json
{
  "active": true,
  "sub": "user-42",
  "aud": ["orders-api"],
  "scope": "orders:read",
  "exp": 1893456000
}
~~~

Token này có thể qua xác minh cấp token, nhưng nếu Client gọi **GET /orders/order-123** và user-42 không có quyền xem đơn hàng ấy, Resource API **vẫn phải từ chối theo quyền đối tượng**.

### 10.1. Scope/audience có thể tùy chọn trong RFC nhưng bắt buộc trong policy

RFC 7662 không bắt buộc mọi phản hồi có **aud** hoặc **scope**. Nếu Resource API cần chúng để ra quyết định, hãy quy định trong hợp đồng với AS:

- AS trả metadata cần thiết; hoặc
- AS bảo đảm một **ràng buộc tin cậy tương đương** theo ngữ cảnh của RS đã xác thực.

Thiếu cả metadata lẫn ràng buộc tương đương thì **không thể coi active=true là đủ**.

### 10.2. Vì sao không thể chỉ kiểm tra exp?

Một bộ lọc sai:

~~~text
if current_time < response.exp:
    allow_everything()
~~~

Kiểm tra này bỏ qua **active, issuer, audience, scope, quyền dữ liệu và thu hồi**. Một token bị rút quyền vẫn có exp tương lai, hoặc token dành cho payments-api vẫn có thể chưa tới hạn.

Một quyết định an toàn cần kết hợp đủ các điều kiện theo hợp đồng RS–AS, không dùng exp như một chữ ký hoặc một quyền truy cập độc lập.

## 11. Mã giả Resource Server xử lý exp đúng cách

Ví dụ dưới đây mô tả **logic** trong một RS dùng opaque token. Các hàm introspection, cache và xác thực bên gọi phải được hiện thực bằng thư viện tin cậy; đây **không phải thư viện production đầy đủ**.

~~~python
def verify_orders_token(raw_token, now_epoch_seconds):
    if not raw_token or not valid_bearer_length(raw_token):
        return reject(401, "invalid_token")

    # Cấu hình tin cậy: không chọn introspection endpoint từ input Client.
    context = {
        "issuer": "https://auth.example.vn",
        "audience": "orders-api",
        "policy_version": "orders-v4",
    }
    key = safe_hmac_cache_key(raw_token, context)
    info = validated_introspection_cache.get_valid(key, now_epoch_seconds)

    if info is None:
        try:
            info = trusted_as.introspect(
                raw_token,
                authenticate_resource_server=True,
                timeout_ms=300,
            )
        except (TimeoutError, UpstreamError, CallerCredentialError):
            # Không thể xác minh: không đồng nghĩa token đã hết hạn.
            return reject(503, "token_validation_unavailable")

        if not trusted_introspection_schema(info):
            return reject(503, "invalid_introspection_response")

        # Kiểm tra kiểu trước khi tính TTL; không thực hiện phép trừ
        # trên exp là chuỗi, null hoặc Boolean.
        if "exp" in info and type(info["exp"]) is not int:
            return reject(503, "invalid_introspection_response")

        if info.get("active") is True:
            exp = info.get("exp")
            if exp is not None:
                remaining = exp - now_epoch_seconds
                cache_ttl = max(0, min(20, remaining - 2))
            else:
                # Chỉ được dùng nếu policy cho phép active=true không có exp.
                cache_ttl = 0
        else:
            # Có thể cache inactive rất ngắn, có giới hạn chống lạm dụng.
            cache_ttl = 3

        if cache_ttl > 0:
            validated_introspection_cache.put(
                key, info, ttl_seconds=cache_ttl
            )

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    exp = info.get("exp")
    if exp is None:
        if require_exp_by_policy():
            return reject(401, "invalid_token")
        # Nếu policy cho phép thiếu exp, dựa vào active mới xác minh,
        # cùng ràng buộc audience/scope; không coi token sống vô thời hạn.
    else:
        if type(exp) is not int:
            return reject(503, "invalid_introspection_response")
        if now_epoch_seconds >= exp:
            return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    return continue_to_order_resource_authorization(info.get("sub"))
~~~

**Các điểm quan trọng:**

- **type(exp) is int** chỉ minh họa kiểm tra số nguyên ở Python, tránh nhầm **bool** là int do Python có quan hệ kế thừa; hệ thống thực phải có parser/schema nghiêm ngặt.
- Cần kiểm tra dữ liệu và trust của phản hồi **trước khi cache**; token metadata phải gắn đúng issuer/audience/ngữ cảnh.
- Các số **300 ms, 20 giây, 2 giây, 3 giây** là ví dụ, không phải TTL/timeout do RFC bắt buộc.
- Mã giả không diễn tả toàn bộ HTTP **WWW-Authenticate**, xác thực TLS, giới hạn payload, single-flight, circuit breaker và quyền trên đối tượng dữ liệu.
- Nếu exp không có, ví dụ chọn **không cache active=true**; policy khác có thể dùng TTL ngắn được thỏa thuận. Quyết định phải xuất phát từ hợp đồng AS–RS.
- **Không** dùng lỗi introspection để tự tạo một mốc exp mới hoặc kéo dài dữ liệu cache đã hết hạn.

### 11.1. Một hàm riêng cho TTL cache

Có thể đóng gói logic thời gian vào hàm dễ kiểm thử:

~~~python
def calculate_positive_cache_ttl(
    exp_seconds: int,
    now_seconds: int,
    policy_max_seconds: int,
    safety_margin_seconds: int,
) -> int:
    if type(exp_seconds) is not int:
        raise ValueError("exp must be integer seconds")
    if policy_max_seconds < 0 or safety_margin_seconds < 0:
        raise ValueError("TTL policy values must be nonnegative")

    remaining = exp_seconds - now_seconds
    return max(
        0,
        min(policy_max_seconds, remaining - safety_margin_seconds),
    )
~~~

Ví dụ:

~~~text
exp = 1893456000
now = 1893455980
policy_max = 60
safety_margin = 3

result = 17 seconds
~~~

Đây chỉ là phép tính TTL dành cho metadata cache đã xác minh. **Nó không chứng minh token có quyền truy cập**.

## 12. Client có cần biết exp của introspection không?

Trong mô hình OAuth thông thường:

- **Client** nhận phản hồi **token endpoint**, có thể chứa **expires_in**.
- **RS** nhận phản hồi **introspection endpoint**, có thể chứa **exp**.
- AS quản lý thời hạn thực tế và có thể thu hồi token trước hạn.

Client thường **không cần và không nên được quyền gọi introspection chỉ để lấy exp**, trừ khi AS cho phép và có lý do chính sách. Thay vào đó Client dùng expires_in để chủ động xin token mới qua grant hoặc refresh token được phép.

Ví dụ:

~~~text
14:00:00  Client nhận access token, expires_in = 900.
14:14:00  Client chủ động xin access token mới (dự phòng 60 giây).
14:15:00  Token cũ tới hạn theo AS.
14:15:10  Client không được tiếp tục dùng token cũ chỉ vì session UI còn mở.
~~~

**expires_in là thông tin tương đối để Client lên lịch.** Client không thể kéo dài exp bằng việc sửa đồng hồ cục bộ, thay expires_in trong state hoặc tự gửi một giá trị exp mới đến Resource API.

Nếu Client nhận **401 invalid_token** từ RS, một hướng xử lý là lấy token mới bằng cơ chế hợp lệ và thử lại có giới hạn. Tuy nhiên, 401 không luôn có nghĩa “hết hạn”; cũng có thể sai audience hoặc token bị thu hồi. Không tạo vòng lặp refresh vô hạn.

## 13. Giám sát và xử lý sự cố liên quan exp

### 13.1. Sự cố: AS trả active=true sau thời điểm exp

**Triệu chứng:** RS nhận metadata active=true nhưng phép so sánh now >= exp lại đúng.

**Nguyên nhân có thể:** lệch đồng hồ AS/RS, logic AS tính active sai, dữ liệu trạng thái không đồng bộ hoặc entry cache đã cũ.

**Xử lý:** từ chối token; tạo log bảo mật có request ID, issuer và loại lỗi, **không log raw token**; đo clock drift; đối chiếu thời gian response từ AS và cấu hình cache.

### 13.2. Sự cố: token bị xem là hợp lệ hàng nghìn năm

**Triệu chứng:** exp nhận được là **1893456000000** thay vì **1893456000**.

**Nguyên nhân:** AS trả mili giây nhưng RS hiểu là giây, hoặc parser tự chuyển đơn vị sai.

**Xử lý:** thống nhất epoch seconds theo hợp đồng RFC 7662, kiểm tra schema/giới hạn, từ chối dữ liệu bất thường và sửa nguồn phát hành/adapter; không cấp quyền bằng cách tự đoán đơn vị.

### 13.3. Sự cố: API từ chối dù token mới cấp

**Triệu chứng:** token mới có active=true nhưng exp dường như đã qua tại RS.

**Nguyên nhân:** đồng hồ RS đi nhanh, AS dùng múi giờ địa phương sai khi chuyển epoch, exp ghi nhầm mili giây/giây hoặc dữ liệu cấp token không nhất quán.

**Xử lý:** kiểm tra thời gian UTC ở AS và RS, đồng bộ nguồn thời gian, đối chiếu expires_in với bản ghi issued_at/expires_at, giám sát tỷ lệ metadata bất thường. Không tự thêm một leeway lớn để che lỗi.

### 13.4. Sự cố: token đã hết hạn nhưng API vẫn trả 200

**Triệu chứng:** RS cache **active=true** mà không kiểm tra exp khi cache hit.

**Xử lý:** luôn kiểm tra exp ở đường cache, giới hạn TTL bởi exp còn lại, thêm test request tại **now = exp** và **now > exp**; rà soát cache phân tán ở mọi vùng.

### 13.5. Sự cố: introspection timeout bị nhầm thành token expired

**Triệu chứng:** khi AS chậm, RS trả 401 invalid_token và Client đồng loạt refresh, làm AS tăng tải.

**Xử lý:** phân biệt rõ **token được AS xác nhận inactive** với **không thể xác minh do lỗi hạ tầng**. Nếu không có cache hợp lệ, RS fail closed với lỗi tạm thời phù hợp, không tùy ý cho phép token hoặc ép Client refresh vô hạn.

## 14. Bộ kịch bản kiểm thử trường exp

| Trường hợp | Metadata / điều kiện | Kết quả mong đợi |
|---|---|---|
| Chưa đến hạn | active=true, now < exp | Qua kiểm tra thời hạn; tiếp tục kiểm tra audience/scope/quyền |
| **Đúng thời điểm exp** | active=true, now = exp | **Từ chối theo thời hạn** |
| Đã quá hạn | active=true, now > exp | Từ chối và cảnh báo metadata không nhất quán nếu phù hợp |
| AS trả inactive | active=false, exp không có | Từ chối, không suy nguyên nhân |
| Thu hồi trước hạn | active=false dù exp về logic còn tương lai | Từ chối |
| exp thiếu và policy bắt buộc | active=true, không có exp | Từ chối theo policy |
| exp thiếu nhưng policy cho phép | active=true, không có exp | Chỉ chấp nhận theo hợp đồng AS; cache ngắn/không cache |
| exp kiểu chuỗi | "exp": "1893456000" | Không tự ép kiểu; xử lý sai schema |
| exp đơn vị mili giây | exp = 1893456000000 | Phát hiện sai hợp đồng, không coi là thời hạn hợp lệ |
| exp âm/zero | exp <= 0 | Hết hạn theo thời gian hiện đại |
| exp vượt signed 32-bit | exp = 2147483648 | Không overflow do dùng kiểu thời gian đủ rộng |
| active=true và sai audience | aud chỉ có payments-api | Từ chối ở orders-api |
| active=true, thiếu scope | Chỉ có orders:read nhưng gọi write | Từ chối thao tác |
| active=true, đúng exp/scope/aud nhưng sai quyền dữ liệu | user khác sở hữu đơn hàng | Từ chối theo domain policy |
| Cache policy 60 giây, exp còn 20 giây | safety_margin = 3 giây | Cache active tối đa 17 giây |
| Cache entry còn TTL nhưng now >= exp | Metadata active=true đã cache | Từ chối |
| AS thu hồi khi cache active còn hạn | exp chưa đến | Xác minh độ trễ thu hồi theo TTL/invalidation |
| AS timeout và không có cache hợp lệ | Không thể nhận metadata mới | Fail closed, lỗi hạ tầng phù hợp |
| AS timeout và có cache còn hiệu lực | Cache đúng ngữ cảnh, now < exp | Có thể dùng cache nếu policy cho phép |
| Đồng hồ RS lệch mạnh | AS và RS đánh giá khác nhau | Phát hiện/giám sát drift, không fail open |
| Client cố gửi exp trong API request | Request có trường tự khai | Không tin; dùng metadata AS |
| Token mới sau refresh | Token mới có exp riêng | Xác minh độc lập, không tái dùng metadata token cũ |

### 14.1. Kiểm thử thời điểm biên có ý nghĩa gì?

Các lỗi so sánh **<=** và **<** thường chỉ lộ đúng tại mốc exp. Bộ test nên có:

~~~text
now = exp - 1 → chưa hết hạn theo exp
now = exp     → hết hạn
now = exp + 1 → hết hạn
~~~

Nếu thời gian thực được biểu diễn với độ chính xác nhỏ hơn giây, phải định nghĩa rõ cách so sánh và làm tròn. Không làm tròn **now** xuống một cách tùy tiện khiến token được chấp nhận thêm gần một giây sau exp. Hãy sử dụng API thời gian phù hợp và kiểm thử với fake clock được kiểm soát.

### 14.2. Kiểm thử qua nhiều vùng

Trong hệ thống có nhiều AS/RS và cache phân tán, cần kiểm tra:

- AS cấp exp nhất quán tại các node.
- RS ở các vùng có đồng hồ được đồng bộ.
- Cache entry không sống lâu hơn exp do TTL sai hoặc đồng hồ thay đổi.
- Thu hồi trước hạn được phát hiện trong ngân sách rủi ro đã cam kết.
- Khi AS chưa khả dụng, hệ thống không tự tạo hoặc kéo dài exp.
- Bản ghi introspection của tenant/issuer/audience này không bị tái sử dụng cho tenant/issuer/audience khác.

## 15. Checklist triển khai trường exp

- [ ] Hiểu exp là **timestamp tuyệt đối tính bằng giây Unix epoch**, không phải expires_in.
- [ ] Parser nhận **số nguyên JSON** theo RFC 7662; không ép chuỗi/mili giây tùy tiện.
- [ ] Biết exp là **tùy chọn**; có chính sách rõ khi nó vắng mặt.
- [ ] Luôn phân biệt **active=false** với **lỗi truy vấn introspection**.
- [ ] Nếu exp hiện diện, RS không chấp nhận khi **now >= exp** theo chính sách chặt.
- [ ] Giám sát clock skew, dùng nguồn UTC đáng tin cậy và kiểm thử các mốc biên.
- [ ] Không nhận active=true như giấy phép bỏ qua exp, scope hoặc audience.
- [ ] Không nhận exp tương lai như giấy phép bỏ qua active=false/thu hồi.
- [ ] Chỉ tin exp từ **introspection response hoặc nguồn trạng thái AS tin cậy**, không từ Client.
- [ ] Cache kết quả active=true với TTL bị chặn bởi **remaining lifetime** khi có exp.
- [ ] Tái kiểm tra exp ở mỗi lần sử dụng metadata cache.
- [ ] Nếu exp thiếu, chọn chính sách **require-exp**, introspection trực tiếp hoặc TTL ngắn theo hợp đồng.
- [ ] Cache key có ngữ cảnh issuer, audience, tenant và chính sách; không lộ raw bearer token.
- [ ] Phân biệt hết hạn tự nhiên với thu hồi sớm và giới hạn độ trễ thu hồi.
- [ ] Khi AS lỗi mà không có metadata cache hợp lệ, RS **fail closed**.
- [ ] Đánh giá kiểu số cho mốc sau năm 2038 và giá trị bất thường.
- [ ] Kiểm tra audience, scope và quyền trên từng tài nguyên sau khi xác minh thời hạn.
- [ ] Có test active=true/false, exp thiếu, sai kiểu, now=exp, cache stale, time skew và outage.

## 16. Câu hỏi tự kiểm tra

1. Trường **exp** trong introspection response dùng đơn vị nào, là thời hạn tương đối hay tuyệt đối?
2. Theo RFC 7662, **exp** có bắt buộc không? Trường nào là bắt buộc?
3. Khi **now = exp**, token còn được phép sử dụng theo phép kiểm tra thời hạn chặt hay không?
4. **expires_in** ở token endpoint khác **exp** trong introspection như thế nào?
5. Vì sao **iat** không đủ để suy ra exp nếu không có hợp đồng TTL đáng tin cậy?
6. Một AS trả active=false nhưng exp của token còn tương lai về mặt logic. RS nên làm gì?
7. Một AS trả active=true nhưng exp đã ở quá khứ. RS nên làm gì?
8. Vì sao **exp tương lai không thay thế** kiểm tra audience, scope và quyền bản ghi?
9. Khi AS không trả exp, những lựa chọn chính sách nào RS có thể áp dụng?
10. Vì sao cache active=true phải bị chặn bởi exp còn lại, ngay cả khi TTL policy cho phép dài hơn?
11. Thời hạn cache và thời hạn token khác nhau như thế nào?
12. RS nhận exp kiểu mili giây hoặc chuỗi ký tự nên xử lý ra sao?
13. Khi introspection timeout, RS có được tự xem token còn hợp lệ vì exp trong cache đã cũ không?
14. Độ trễ nhận biết token bị thu hồi trước hạn có thể giải quyết chỉ bằng exp không?
15. Vì sao so sánh epoch milliseconds với epoch seconds có thể tạo lỗi bảo mật nghiêm trọng?

**Điểm cốt lõi:** **exp** trong introspection response là **mốc thời gian hết hạn tuyệt đối tính bằng giây Unix epoch**; nó **tùy chọn theo RFC 7662** nhưng rất hữu ích để Resource Server giới hạn thời điểm chấp nhận opaque token và TTL cache. Khi exp có mặt, RS không nên chấp nhận token tại hoặc sau mốc đó; đồng thời vẫn phải kiểm tra **active, audience, scope, thu hồi và quyền trên tài nguyên**. Khi exp thiếu hoặc introspection lỗi, quyết định phải dựa trên **hợp đồng bảo mật rõ ràng**, không tự gia hạn hay suy đoán hiệu lực.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection, mục 2.2](https://www.rfc-editor.org/rfc/rfc7662#section-2.2): thuộc tính active, exp, iat, nbf và metadata introspection.
- [RFC 7519 — JSON Web Token (JWT), mục 4.1.4](https://www.rfc-editor.org/rfc/rfc7519#section-4.1.4): ý nghĩa mốc hết hạn exp.
- [RFC 6749 — OAuth 2.0 Authorization Framework, mục 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1): expires_in trong phản hồi cấp token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): xử lý access token và lỗi invalid_token ở Resource Server.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token trước hạn.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn audience/resource cho access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành bảo vệ token, quyền và thời hạn trong OAuth 2.0.
