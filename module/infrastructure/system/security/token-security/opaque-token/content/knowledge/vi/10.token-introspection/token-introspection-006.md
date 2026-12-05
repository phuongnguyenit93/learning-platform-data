# Token active hay inactive trong OAuth 2.0 Token Introspection

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích ý nghĩa **`active: true`** và **`active: false`** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), không nhầm **HTTP 200** với một token hợp lệ.
- Xác định các trường hợp **hết hạn**, **bị thu hồi**, **không tồn tại**, **chưa được phép sử dụng** hoặc **bên hỏi không được biết về token** có thể dẫn đến kết quả inactive.
- Phân biệt **trạng thái hiệu lực token** với việc token có **scope**, **audience** hay **quyền trên tài nguyên cụ thể** hay không.
- Xử lý chính xác phản hồi introspection **không hợp lệ**, **không thể nhận** hoặc **bị từ chối vì thông tin xác thực của Resource Server**, thay vì gán sai `active: false`.
- Phân tích ảnh hưởng của **cache**, **thời hạn**, **thu hồi** và **độ trễ đồng bộ** tới thời điểm Resource Server ngừng chấp nhận opaque access token.
- Thiết kế luồng phân quyền, lỗi HTTP và kiểm thử cho API có yêu cầu bảo mật và khả năng chịu lỗi rõ ràng.

## 1. Trạng thái active/inactive trả lời câu hỏi gì?

Trong OAuth 2.0, **Client** nhận **access token** do **Authorization Server (AS)** cấp và dùng token gọi **Resource Server (RS)**. Đối với **opaque access token**, RS không thể dựa vào cấu trúc chuỗi token để biết nó có tồn tại, còn hạn hay đã bị thu hồi. RS thường sử dụng **OAuth 2.0 Token Introspection**, được chuẩn hóa bởi **RFC 7662**, để hỏi AS.

Một câu hỏi trung tâm của introspection là:

> **“Token được trình có đang hoạt động tại thời điểm AS đánh giá và trong ngữ cảnh bên hỏi này không?”**

AS trả lời bằng trường **`active`**, là **giá trị Boolean bắt buộc** trong một phản hồi introspection thành công:

~~~json
{"active": true}
~~~

hoặc:

~~~json
{"active": false}
~~~

**`active: true` không đồng nghĩa “request được phép truy cập API”.** Nó chỉ là điều kiện đầu tiên. RS còn phải đối chiếu audience, scope, thời hạn, ràng buộc khác và quyền đối với đối tượng nghiệp vụ.

**`active: false` không nhất thiết đồng nghĩa “token vừa bị thu hồi”.** Nó có thể phản ánh nhiều tình huống và thường không cho biết nguyên nhân chính xác.

### Các vai trò trong luồng

| Thành phần | Chức năng | Có được tự quyết token active hay không? |
|---|---|---|
| **Client** | Xin và sử dụng access token qua API. | Không. Client chỉ biết token response, trạng thái local và lỗi RS/AS. |
| **Authorization Server** | Cấp, quản lý trạng thái và áp dụng chính sách token. | Có thẩm quyền đánh giá và trả lời qua introspection. |
| **Resource Server** | Nhận token, kiểm tra hiệu lực, thực thi quyền ở API. | Dựa vào kết quả AS hoặc cơ chế xác minh tin cậy đã thiết kế; tự quyết **cho phép hay từ chối request**. |
| **Resource Owner** | Chủ thể có thẩm quyền đối với dữ liệu khi luồng có người dùng. | Có thể yêu cầu thu hồi/đăng xuất; không trực tiếp gửi kết quả introspection. |

## 2. Đọc yêu cầu và phản hồi introspection

Giả sử **shopping-web** gọi **orders-api** bằng opaque token. Resource Server được cấu hình tin cậy để gọi **auth.example.test**.

### Bước 1 — Client gửi Bearer token tới Resource Server

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_7Xr9vQ2mL5pB8nT4
Accept: application/json
~~~

Chuỗi `opq_7Xr9vQ2mL5pB8nT4` là **giá trị minh họa**, không phải token có hiệu lực thật. Phần tiền tố `opq_` không phải quy định bắt buộc trong OAuth và không có giá trị chứng minh hiệu lực.

### Bước 2 — RS truy vấn Authorization Server

Theo RFC 7662, introspection endpoint hỗ trợ **HTTP POST** với body dạng **application/x-www-form-urlencoded**.

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_7Xr9vQ2mL5pB8nT4&token_type_hint=access_token
~~~

- **`token`** là tham số bắt buộc; trong triển khai thực tế phải **form URL-encode** giá trị token.
- **`token_type_hint`** là gợi ý tùy chọn để hỗ trợ AS tra cứu, **không phải bằng chứng** token thuộc loại được chỉ định.
- **Credential của RS** dùng để AS xác thực/ủy quyền bên hỏi; ví dụ dùng Basic, nhưng phương thức thực tế phụ thuộc hệ thống.
- Kết nối **RS → AS** phải được bảo vệ bằng **TLS** và xác minh máy chủ AS.
- Địa chỉ endpoint introspection phải lấy từ **cấu hình tin cậy**, không từ URL/token do Client tự chỉ định.

### Bước 3 — AS trả trạng thái

Một phản hồi khi token đang hoạt động có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

Ví dụ chỉ thể hiện **những trường AS có thể cung cấp**, không phải schema bắt buộc với mọi token. RFC 7662 chỉ bắt buộc **`active`**; các trường như **scope, aud, sub, client_id, iss, exp, nbf** là tùy chọn, có thể bị giới hạn bởi quyền của RS đang hỏi.

Một phản hồi khi token không hoạt động thường là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP status 200 có thể đi kèm cả hai kết quả.** Nó thông báo endpoint đã xử lý truy vấn thành công, **không phải quyền truy cập tài nguyên của Client đã được chấp thuận**.

## 3. Khi nào token được xem là active?

Theo ý nghĩa của RFC 7662, `active: true` có nghĩa token **đang có hiệu lực** theo đánh giá của AS tại thời điểm introspection, bao gồm các điều kiện về việc AS đã phát hành/công nhận token, token chưa hết hạn và chưa bị thu hồi, cùng những kiểm tra bổ sung mà AS áp dụng.

Ví dụ một bản ghi token ở AS:

~~~text
token_handle:   opq_7Xr9vQ2mL5pB8nT4
client_id:      shopping-web
subject:        user-42
scope:          orders:read
audience:       orders-api
issued_at:      10:00:00
expires_at:     10:10:00
revoked:        false
~~~

Nếu RS introspect lúc **10:03:00** và các điều kiện AS áp dụng đều đạt, AS có thể trả **`active: true`**. Tuy nhiên, đây **không phải phán quyết cuối cùng** cho request API vì:

1. Token có thể đang hoạt động nhưng được cấp cho **API khác**.
2. Token có thể không có **scope cần thiết** của endpoint.
3. Chủ thể có thể không có quyền với **đơn hàng 123**.
4. Nếu token bị ràng buộc với bên gửi, RS còn phải xác minh **bằng chứng ràng buộc** theo giao thức được cấu hình.
5. Phản hồi của AS có thể bị cache: thông tin active ở lần kiểm tra trước đó không chắc còn đúng tại thời điểm request hiện tại.

### Từ `active: true` đến một request được phép

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspection hoặc cache còn hạn"]
    B --> C{"Có phản hồi tin cậy?"}
    C -->|"Không"| X["Không cấp quyền<br/>Xử lý lỗi phụ thuộc"]
    C -->|"Có"| D{"active === true?"}
    D -->|"Không"| I["401 invalid_token"]
    D -->|"Có"| E{"Audience và thời hạn hợp lệ?"}
    E -->|"Không"| I
    E -->|"Có"| F{"Đủ scope cần thiết?"}
    F -->|"Không"| S["403 insufficient_scope"]
    F -->|"Có"| G{"Đủ quyền dữ liệu và ràng buộc khác?"}
    G -->|"Không"| R["403/404 theo chính sách"]
    G -->|"Có"| H["Xử lý API"]
~~~

Ví dụ, token có `active: true`, `aud: ["orders-api"]`, `scope: "orders:read"`, `sub: "user-42"`. Request **GET /orders/123** chỉ được phép nếu **user-42** sở hữu đơn hàng đó hoặc được cấp quyền đọc theo quy tắc nghiệp vụ.

Nếu AS không cung cấp một trường mà RS **bắt buộc** cần để đánh giá, RS phải có **ràng buộc tin cậy được thiết kế từ trước** hoặc **từ chối**. Không diễn giải sự vắng mặt của **scope** hoặc **audience** là quyền không giới hạn.

## 4. Khi nào token được xem là inactive?

Khi nhận được `active: false` từ một endpoint introspection hợp lệ và đáng tin cậy, RS phải coi token **không hoạt động** và từ chối việc sử dụng nó trong request đang xét.

Những nguyên nhân thường gặp bao gồm:

| Tình huống | Ví dụ | RS nên hiểu |
|---|---|---|
| **Token đã hết hạn** | Token sống 10 phút, RS hỏi sau khi hết hạn. | Không còn hiệu lực; không chấp nhận. |
| **Token bị thu hồi trước hạn** | Người dùng báo mất thiết bị, AS thu hồi phiên/token. | Không còn hiệu lực dù thời gian sống dự kiến chưa kết thúc. |
| **Token không tồn tại** | Client gửi chuỗi tự tạo, sai một ký tự hoặc token của hệ thống không được nhận diện. | AS không công nhận token trong ngữ cảnh tra cứu. |
| **Token chưa được phép sử dụng** | Token có ràng buộc thời điểm bắt đầu hiệu lực hoặc chưa đáp ứng chính sách kích hoạt. | AS có thể coi token không hoạt động tại thời điểm truy vấn. |
| **Bên hỏi không được biết về token** | RS không được phép tra cứu token thuộc phạm vi bảo vệ khác. | AS có thể trả inactive để tránh tiết lộ thông tin. |
| **Chính sách AS chấm dứt hiệu lực** | Phiên, tài khoản hoặc quyền cấp token bị vô hiệu hóa theo chính sách của AS. | Kết quả tùy logic AS; khi inactive, RS từ chối token. |

**RFC 7662 không đòi AS tiết lộ lý do của `active: false`**. Đối với token không hoạt động, AS thường chỉ trả `{"active":false}`, tránh làm lộ sự tồn tại, chủ sở hữu hoặc metadata của token.

Do đó, **không nên xây dựng Client hoặc RS dựa vào một trường như `revoked_reason` luôn hiện diện**. Nếu doanh nghiệp muốn phân tích nguyên nhân, nên dựa vào hệ thống audit nội bộ của AS với quyền truy cập phù hợp, thay vì công bố chi tiết nhạy cảm qua introspection.

### Token inactive không đồng nghĩa “chắc chắn bị thu hồi”

Giả sử hai request cùng có lỗi HTTP 401 từ orders-api:

- Request A mang token **hết hạn tự nhiên**.
- Request B mang token **bị thu hồi do mất thiết bị**.

Trong cả hai trường hợp, introspection có thể trả **`active: false`**. RS có thể trả **`invalid_token`** trong Bearer challenge, nhưng không có cơ sở chỉ từ phản hồi này để thông báo cho Client “token bị thu hồi do sự cố bảo mật”.

### Token active nhưng request bị từ chối vẫn là một nhánh riêng

Ngược lại, ba trường hợp dưới đây **không nhất thiết làm token inactive**:

| Kịch bản | Token có thể active? | Tại sao request bị từ chối? |
|---|---|---|
| Token dành cho `payments-api` gửi tới `orders-api` | Có, trong hệ thống quản lý token. | **Sai audience** cho RS hiện tại. |
| Token chỉ có `orders:read`, Client gọi `POST /orders` | Có. | **Thiếu scope** `orders:write`. |
| Token đúng audience và scope, nhưng Client xem đơn hàng của người khác | Có. | **Không đủ quyền nghiệp vụ** với đối tượng tài nguyên. |

AS **có thể** trả inactive khi kiểm tra theo ngữ cảnh bên hỏi hoặc ràng buộc audience, nhưng RS **không được giả định** điều này thay cho việc thực thi chính sách riêng của API. Phân biệt rõ **token validity** và **authorization** giúp xử lý lỗi và audit chính xác.

## 5. Sự khác biệt giữa inactive và không xác minh được

Một trong những lỗi thiết kế nguy hiểm là gom **tất cả phản hồi không thành công** thành `active: false`, hoặc ngược lại, tự cho phép request khi AS không sẵn sàng.

| Kết quả gọi introspection | Ý nghĩa | Hành vi an toàn tại RS |
|---|---|---|
| HTTP 200 + JSON `{"active":true}` | AS xác nhận token đang hoạt động. | Tiếp tục kiểm tra scope, audience, thời hạn và quyền nghiệp vụ. |
| HTTP 200 + JSON `{"active":false}` | AS xác nhận token không hoạt động. | Từ chối token, thường HTTP 401. |
| HTTP 200 nhưng thiếu `active` | Phản hồi không đúng schema bắt buộc. | **Không cấp quyền**; xử lý như lỗi xác minh/protocol. |
| HTTP 200 + `{"active":"true"}` | Sai kiểu: chuỗi thay vì Boolean. | **Không ép kiểu thành true**; xử lý lỗi schema. |
| HTTP 401 từ introspection endpoint | RS có thể chưa xác thực đúng với AS. | Không kết luận token bị thu hồi; khắc phục credential/cấu hình RS. |
| HTTP 403 từ introspection endpoint | RS có thể không có quyền truy vấn. | Không coi là kết quả inactive hợp lệ. |
| HTTP 429 hoặc 5xx | Dịch vụ quá tải hoặc gặp lỗi. | Không cấp quyền nếu thiếu kết quả còn hạn/tin cậy; retry có giới hạn. |
| Timeout, TLS lỗi, kết nối bị ngắt | Không có bằng chứng trạng thái. | **Fail closed**; báo lỗi phụ thuộc nếu phù hợp. |

**Bốn trạng thái vận hành cần phân biệt trong code:**

~~~text
INTROSPECTION_ACTIVE    -> Có kết quả tin cậy, active === true
INTROSPECTION_INACTIVE  -> Có kết quả tin cậy, active === false
INTROSPECTION_ERROR     -> Không có kết quả tin cậy do timeout/5xx/auth/schema
NO_TOKEN               -> Request chưa trình credential Bearer
~~~

Việc phân biệt giúp RS trả lỗi có ý nghĩa và giám sát được nguyên nhân sự cố.

### Tại sao kiểm tra kiểu dữ liệu quan trọng?

Ví dụ một implementation sai:

~~~text
if response.active:
    allow()
~~~

Trong một số ngôn ngữ, chuỗi `"false"` hoặc `"true"` đều được coi là “truthy”, dẫn đến **cấp quyền sai**. Cần kiểm tra **giá trị Boolean `true` đúng kiểu**:

~~~text
if response.active === true:
    continueAuthorization()
else if response.active === false:
    rejectInvalidToken()
else:
    rejectMalformedIntrospectionResponse()
~~~

Nếu response rỗng, JSON bị lỗi hoặc thiếu active, **không được tự gán token là active**. Để đảm bảo độ tin cậy, còn cần kiểm tra content type theo hợp đồng, giới hạn kích thước response và xử lý đúng nguồn AS tin cậy.

## 6. Mã HTTP trả cho Client từ Resource Server

Theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750), Resource Server sử dụng Bearer challenge khi xử lý thiếu hoặc không hợp lệ access token.

| Điều kiện ở RS | HTTP thường phù hợp | Thông điệp |
|---|---|---|
| Không có access token trên tài nguyên bắt buộc xác thực | **401 Unauthorized** | Challenge Bearer; thường không kèm chi tiết lỗi cho request chưa xác thực. |
| Introspection tin cậy trả `active: false` | **401 Unauthorized** | Có thể dùng `error="invalid_token"`. |
| Token active nhưng **scope** không đáp ứng yêu cầu endpoint | **403 Forbidden** | Có thể dùng `error="insufficient_scope"`. |
| Token active nhưng không có quyền trên một đối tượng cụ thể | **403** hoặc **404** theo chính sách | Từ chối vì quyền nghiệp vụ, không nhất thiết token inactive. |
| AS/introspection không khả dụng hoặc phản hồi hỏng | Thường có thể **503 Service Unavailable** | Lỗi không thể xác minh; tránh tự kết luận token sai. |

Ví dụ token inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ token active nhưng thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

Ví dụ RS không thể xác minh vì introspection timeout:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"temporarily_unavailable"}
~~~

Body JSON 503 ở trên là **quy ước minh họa của API**, không phải một response bắt buộc của RFC 7662. Không đưa nguyên văn access token, refresh token, client secret, credential RS hoặc chi tiết nhạy cảm từ AS vào thông điệp lỗi.

## 7. Khi một token chuyển từ active sang inactive

Trong vòng đời bình thường, token có thể chuyển sang inactive khi hết hạn hoặc bị thu hồi trước hạn.

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành token
    Issued --> Active: Cho phép sử dụng khi đạt chính sách
    Issued --> Inactive: Không được kích hoạt / bị thu hồi
    Active --> Expired: Tới thời hạn
    Active --> Revoked: Thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]
~~~

Sơ đồ là **mô hình minh họa**, không phải state machine bắt buộc của chuẩn OAuth. Một token có thể được phát hành active ngay; một số trạng thái thực tế được suy từ chính sách phiên/ủy quyền thay vì một cột trạng thái riêng.

### 7.1. Hết hạn (expiration)

Access token có thời hạn được AS quy định. Ví dụ token được cấp lúc **10:00** với `expires_in = 600` giây, nên đến **10:10** nó không còn được dùng nếu không có chính sách thời gian đặc biệt.

Client có thể theo dõi thời hạn từ token response, còn RS vẫn phải kiểm tra hiệu lực theo nguồn tin cậy. Nếu introspection trả `exp`, RS có thể dùng thời điểm đó để giới hạn cache; giá trị `exp` là **giây Unix timestamp**, không phải mili giây.

### 7.2. Thu hồi (revocation)

Người dùng báo mất thiết bị lúc **10:03**; AS thu hồi token hoặc phiên. Trong một hệ thống introspection lý tưởng không dùng cache, RS hỏi lại sau khi trạng thái AS đã cập nhật và nhận **`active: false`**.

**RFC 7009** định nghĩa Token Revocation Endpoint để Client được phép yêu cầu AS thu hồi token. Đây là hành động **thay đổi trạng thái**; introspection theo RFC 7662 là hành động **hỏi trạng thái**. Hai endpoint phục vụ hai nhiệm vụ khác nhau.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: API request với token
    RS->>AS: Introspection
    AS-->>RS: active: true
    RS-->>C: Dữ liệu nếu đủ quyền
    Note over AS: Token hoặc phiên bị thu hồi
    C->>RS: API request với token cũ
    RS->>AS: Introspection mới (sau khi cache hết hạn)
    AS-->>RS: active: false
    RS-->>C: 401 invalid_token
~~~

**Thu hồi refresh token** thường ngăn việc xin access token mới bằng refresh token đó, nhưng **không mặc nhiên vô hiệu tất cả access token đã cấp**. Điều này phụ thuộc cách AS quản lý token, trạng thái phiên và cách RS xác minh.

### 7.3. Một phiên bị vô hiệu nhưng token ở nhiều hệ thống

Nếu phiên bị khóa, chính sách AS có thể làm mọi token liên quan không hoạt động khi introspect. Tuy nhiên, các RS khác nhau có thể giữ cache với TTL khác nhau; AS cũng có thể có các replica và vùng dữ liệu đồng bộ chậm.

Vì vậy, cần phân biệt **thời điểm AS ra quyết định thu hồi** với **thời điểm mọi RS ngừng chấp nhận**. Khi hệ thống cam kết “thu hồi trong tối đa N giây”, phải đo cả hai.

## 8. Caching: khi AS đã inactive nhưng RS vẫn nhìn thấy active

Để giảm tải introspection, RS có thể cache phản hồi **`active: true`** một thời gian ngắn. Đánh đổi là: token bị thu hồi **có thể vẫn được RS chấp nhận** trong thời gian cache còn hạn.

### Ví dụ theo dòng thời gian

Giả sử token hết hạn lúc **10:10:00**, cache introspection có TTL **30 giây**:

| Thời điểm | AS | RS |
|---|---|---|
| **10:02:00** | Token active. | Hỏi introspection, nhận `active: true` và cache tới 10:02:30. |
| **10:02:05** | AS thu hồi token, chuyển sang inactive. | Chưa nhận được sự kiện thu hồi. |
| **10:02:06** | Token đã inactive tại AS. | Có thể vẫn chấp nhận bằng cache active:true còn hạn. |
| **10:02:30** | AS trả inactive. | Cache hết hạn; introspect lại và từ chối. |

Nếu các điều kiện khác đều đạt, RS có thể chấp nhận token cũ thêm **gần 25 giây** sau khi AS thu hồi, dù AS hoạt động đúng. Có nhiều RS hoặc gateway cache thì mốc chậm nhất có thể khác.

### Giới hạn TTL theo thời gian sống

Nếu introspection trả `exp`:

~~~text
remainingTokenLifetime = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remainingTokenLifetime)
~~~

Yêu cầu:

- Không cache `active: true` **qua thời điểm token hết hạn**.
- Dùng đơn vị thời gian đúng và xét sai lệch đồng hồ theo chính sách.
- Cache theo đúng **issuer/AS, RS, tenant và ngữ cảnh introspection** khi có thể làm thay đổi metadata.
- Không cho sự cố mạng tự động kéo dài TTL của một kết quả đã hết hạn.
- Nếu AS **không cung cấp `exp`**, phải áp dụng TTL hữu hạn theo hợp đồng AS/RS; không mặc định active vô thời hạn.
- Chọn TTL theo yêu cầu thu hồi, không chỉ theo số lượng request/giây.

**Cache kết quả `active: false`** có thể giảm truy vấn lặp vô ích nhưng cũng cần TTL ngắn, ngữ cảnh phù hợp và chính sách rõ ràng. Không nên cache lỗi HTTP 5xx, 401 từ endpoint hay JSON hỏng dưới nhãn `inactive`; đó là **lỗi xác minh**, không phải phản hồi token không hoạt động.

### Tình huống nhiều vùng

~~~mermaid
flowchart LR
    AS["AS: token đã bị thu hồi"] --> A["RS-A<br/>cache hết hạn"]
    AS --> B["RS-B<br/>cache còn hạn"]
    A --> X["Từ chối token"]
    B --> Y["Có thể tạm chấp nhận token"]
~~~

Khi thiết kế hệ thống đa vùng, **nút chậm nhất** quyết định cam kết thời gian nhận biết thu hồi. Cần tính tới cache tại API gateway, RS, phân vùng dữ liệu AS, đồng bộ sự kiện và request đã được cho phép trước khi thu hồi.

## 9. Xử lý sự cố AS/introspection: không mặc định active hay inactive

Token introspection đưa ra một phụ thuộc online giữa RS và AS. Khi AS tạm thời lỗi, RS phải bảo đảm **không cấp quyền cho request chưa được xác minh**.

Một mô hình quyết định an toàn:

~~~text
request -> lấy Bearer token
  |
  +-- Không có token ----------> 401
  |
  +-- Có token
        |
        +-- Cache còn hạn và tin cậy ----> tiếp tục kiểm tra quyền
        |
        +-- Cần introspection
              |
              +-- HTTP 200, active:true ---> kiểm tra quyền
              +-- HTTP 200, active:false --> 401 invalid_token
              +-- Timeout/401-AS/5xx/schema hỏng
                    |
                    +--> không có kết quả tin cậy
                    +--> không cấp quyền, lỗi phụ thuộc phù hợp (ví dụ 503)
~~~

**Fail closed** ở đây nghĩa là không tự cho phép truy cập khi không có bằng chứng xác thực còn hiệu lực. Đây không nhất thiết có nghĩa phản hồi cuối cùng cho Client luôn là HTTP 401: lỗi phụ thuộc như 503 thường diễn đạt chính xác hơn khi **không thể kiểm tra**.

Các biện pháp vận hành:

1. Đặt **timeout hữu hạn** cho kết nối và chờ phản hồi AS.
2. Dùng **retry có giới hạn và backoff**; không để bão retry làm AS quá tải thêm.
3. Dùng connection pooling, giới hạn concurrency và circuit breaker theo mục tiêu vận hành.
4. Theo dõi tỷ lệ **active:true/false**, **cache hit/miss**, lỗi timeout, TLS, credential RS, lỗi schema và độ trễ thu hồi.
5. Không ghi token thô hoặc thông tin xác thực RS vào log/tracing.
6. Kiểm thử trường hợp mất kết nối một chiều, AS replica chậm và cache hết hạn giữa request.

Một số hệ thống vì yêu cầu duy trì dịch vụ có thể chọn **dùng cache đã quá TTL khi AS lỗi**. Đây là **ngoại lệ bảo mật** cần phê duyệt, đặt giới hạn thời gian/phạm vi cụ thể và đánh giá nguy cơ chấp nhận token đã thu hồi; **không được xem là mặc định an toàn** cho giao dịch nhạy cảm.

## 10. So sánh active/inactive của opaque token và JWT

Opaque access token thường là **handle** tới trạng thái mà AS quản lý. JWT access token có chữ ký có thể chứa các claim như `iss`, `aud`, `exp`, `scope` và được RS xác minh cục bộ.

| Tiêu chí | Opaque token + introspection | JWT + xác minh cục bộ |
|---|---|---|
| Tín hiệu hiệu lực thường dùng | Kết quả **`active`** do AS trả. | Chữ ký và các claim đã được xác minh, nhất là thời hạn và ràng buộc issuer/audience. |
| Nhận biết token bị thu hồi trước hạn | Thấy `active: false` khi RS tra cứu lại trạng thái mới. | Không tự nhận biết chỉ từ chữ ký/`exp`; cần thêm denylist, trạng thái phiên, sự kiện hoặc introspection. |
| Phụ thuộc AS lúc request chạy | Có thể có; cache giảm tần suất gọi. | Có thể không cần gọi AS mỗi request nếu đã có khóa/cấu hình tin cậy. |
| Cache tạo rủi ro gì? | Cache `active: true` làm chậm nhận biết thu hồi. | Cache denylist/trạng thái phiên hoặc thời gian sống token làm chậm thu hồi. |
| Scope, audience và quyền dữ liệu | RS vẫn phải kiểm tra độc lập. | RS vẫn phải kiểm tra độc lập. |

**JWT không phải “không thể thu hồi”**: một RS có thể tra cứu trạng thái hoặc introspect JWT nếu AS hỗ trợ. **Opaque token cũng không mặc nhiên thu hồi tức thì**: nếu RS giữ cache active cũ, quyết định tại RS có thể chưa phản ánh AS.

Do đó, hiệu lực nhìn thấy tại RS là kết quả của **cơ chế kiểm tra + thời gian sống + cache + độ trễ trạng thái + chính sách khi lỗi**, không chỉ là định dạng chuỗi token.

## 11. Thiết kế API minh họa: orders-api

Hệ thống mẫu:

- **Client:** shopping-web.
- **Authorization Server:** auth.example.test.
- **Resource Server:** orders-api.
- **Quyền cần cho GET /orders/{id}:** `orders:read`.
- **Audience mong đợi:** `orders-api`.
- **Quyền dữ liệu:** user chỉ đọc đơn hàng của mình hoặc đơn hàng được chia sẻ hợp lệ.

### Mã giả phân biệt bốn nhánh

~~~text
authorizeReadOrder(request):
    token = extractExactlyOneBearerToken(request)
    if token is missing:
        return 401 with Bearer challenge
    if token syntax invalid:
        return 400 invalid_request

    try:
        result = getValidIntrospectionCache(token, trustedRSContext)
        if result is absent:
            result = introspectTrustedAS(token)
            validateSchema(result)
            storeApprovedTTL(result)
    catch timeout, AS_auth_error, invalid_JSON, dependency_error:
        recordOperationalFailureWithoutToken()
        return 503 Service Unavailable

    if result.active === false:
        return 401 invalid_token

    if result.active !== true:
        return 503 Service Unavailable  // sai schema, không có xác minh tin cậy

    if result.exp exists and now >= result.exp:
        return 401 invalid_token

    if not validAudience(result, "orders-api"):
        return 401 invalid_token

    if not hasScope(result.scope, "orders:read"):
        return 403 insufficient_scope

    if not userCanReadOrder(result.sub, request.orderId):
        return 403 Forbidden

    return processOrderRequest()
~~~

Mã trên là **mã giả mô tả chính sách**, chưa phải middleware production. Khi áp dụng cần xử lý nbf nếu có, ràng buộc bên gửi nếu token yêu cầu, cookie/CSRF tùy kiến trúc, cơ chế bearer challenge và ngữ cảnh nhiều AS. Quan trọng nhất: **lỗi introspection không được biến thành “active”**, và **active không được biến thành “đủ quyền mọi tài nguyên”**.

### Ma trận kiểm thử hành vi

| Đầu vào và phản hồi AS | Trạng thái logic | Kỳ vọng |
|---|---|---|
| Không có Bearer token | NO_TOKEN | RS yêu cầu xác thực, thường 401. |
| Token ngẫu nhiên không tồn tại, AS trả `active: false` | INACTIVE | 401 invalid_token. |
| Token hết hạn, AS trả `active: false` | INACTIVE | 401 invalid_token. |
| Token bị thu hồi, AS trả `active: false` | INACTIVE | 401 invalid_token. |
| AS trả HTTP 200 với `active: true`, đúng audience/scope, đúng quyền dữ liệu | ACTIVE + AUTHORIZED | Cho phép request. |
| AS trả `active: true`, sai audience | ACTIVE nhưng không đúng RS | Từ chối. |
| AS trả `active: true`, thiếu scope | ACTIVE nhưng không đủ quyền endpoint | 403 insufficient_scope. |
| AS trả `active: true`, scope đúng nhưng không có quyền trên đơn hàng | ACTIVE nhưng không đủ quyền dữ liệu | 403/404 theo chính sách. |
| AS trả `active: "false"` (chuỗi) | ERROR: schema sai | Không cấp quyền, báo lỗi phụ thuộc/protocol. |
| AS trả HTTP 200 nhưng thiếu `active` | ERROR: schema sai | Không cấp quyền. |
| AS trả HTTP 401 do credentials RS sai | ERROR: RS-AS authentication | Không coi token inactive; báo lỗi vận hành. |
| AS timeout, cache đã hết hạn | ERROR: dependency unavailable | Fail closed; có thể 503. |
| Token vừa thu hồi nhưng cache active còn TTL | Trạng thái nhìn thấy tại RS có thể cũ | Kiểm chứng cửa sổ chấp nhận phù hợp cam kết. |
| Token chưa hết hạn nhưng AS trả inactive do chính sách phiên | INACTIVE | Không chấp nhận chỉ vì `expires_in` chưa hết. |

### Thực hành đánh giá mục tiêu thu hồi

Giả sử sản phẩm yêu cầu: **“Mọi RS phải từ chối token bị thu hồi trong tối đa 10 giây sau khi AS ghi nhận thu hồi.”**

Chỉ đặt introspection cache **5 giây** chưa bảo đảm yêu cầu nếu AS có độ trễ đồng bộ giữa các vùng hoặc các gateway cũng cache. Nhóm kỹ thuật phải làm rõ:

- Thời điểm bắt đầu tính **10 giây** và cách xử lý request đã được cho phép trước mốc thu hồi.
- Độ trễ AS cập nhật kho trạng thái và các replica.
- TTL cache tại từng gateway/RS; thời gian được phép giữ metadata active.
- Cơ chế cập nhật/invalidating cache và cách xử lý sự kiện thu hồi bị mất.
- Chính sách fail closed khi AS lỗi và cách đo độ trễ ở instance chậm nhất.

Một yêu cầu có thể kiểm thử bằng số liệu cụ thể có giá trị hơn câu “opaque token hỗ trợ thu hồi ngay”.

## 12. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “HTTP 200 từ introspection nghĩa là token active.” | **`active`** mới là tín hiệu hiệu lực; HTTP 200 cũng đi cùng `active: false`. |
| “`active: false` chắc chắn do revoke.” | Có thể hết hạn, không tồn tại hoặc AS không cho phép bên hỏi biết token. |
| “AS trả HTTP 401 nghĩa là token invalid.” | Có thể **RS xác thực sai khi gọi introspection**; không có kết quả token tin cậy. |
| “`active: "true"` cũng như `active: true`.” | Không: trường phải là **Boolean**, không được ép kiểu cho phép. |
| “Token active thì có thể dùng ở mọi API.” | Còn phải kiểm tra **audience**, scope và chính sách dữ liệu. |
| “Thiếu scope sẽ tự làm token inactive.” | Token có thể active nhưng request thiếu quyền; thường xử lý 403. |
| “Client lưu token thì nó vẫn active.” | AS có thể thu hồi token dù Client chưa xóa local token. |
| “Thu hồi ở AS tức thì được mọi RS nhận biết.” | Còn phụ thuộc cache, truyền trạng thái và kiến trúc nhiều node. |
| “AS timeout thì dùng kết quả cache cũ vô hạn.” | Cache quá hạn có rủi ro; mặc định không cấp quyền nếu thiếu xác minh tin cậy. |
| “JWT không thể bị coi là inactive.” | JWT cũng có thể được introspect hoặc kiểm tra trạng thái bổ sung nếu AS/RS triển khai. |

## 13. Câu hỏi tự kiểm tra

1. Theo RFC 7662, **trường bắt buộc** trong phản hồi introspection thành công là gì và có kiểu dữ liệu nào?
2. AS trả **HTTP 200** kèm `{"active":false}`. RS có được cho phép đọc API không? Vì sao?
3. Tại sao `active: false` không đủ để kết luận token vừa bị thu hồi?
4. Một token `active: true` có audience **payments-api**, được gửi tới **orders-api**. RS cần xử lý ra sao?
5. Token active và đúng audience, nhưng chỉ có `orders:read`. Client gọi endpoint yêu cầu `orders:write`. Đây là lỗi hiệu lực hay lỗi phân quyền?
6. Resource Server gọi introspection nhưng nhận HTTP 401 do credential RS sai. Có nên trả `invalid_token` cho Client với lý do token bị thu hồi không?
7. Vì sao kiểm tra `if (response.active)` có thể nguy hiểm nếu JSON chứa `"active":"false"`?
8. RS cache `active:true` 60 giây; AS thu hồi token ngay sau lần cache thành công. Cửa sổ token có thể vẫn được chấp nhận lớn đến đâu?
9. Một token có `expires_in=600` nhưng AS đã thu hồi sau 1 phút. Tại sao Client vẫn có thể giữ chuỗi token còn RS phải từ chối?
10. Những trường hợp nào nên dẫn tới HTTP 401, 403 và 503 ở phía RS?
11. Nếu AS không trả `aud` trong khi orders-api cần giới hạn audience, RS có được mặc định chấp nhận không?
12. Muốn cam kết thu hồi trong 5 giây trên mọi RS, ngoài cache TTL cần giới hạn và kiểm tra những thành phần nào?

**Ghi nhớ:** **`active: true`** cho biết AS xem token đang hoạt động trong ngữ cảnh kiểm tra, **`active: false`** cho biết không hoạt động. **Không thể suy nguyên nhân từ inactive** và **không thể suy quyền truy cập từ active**. Resource Server phải dựa vào phản hồi introspection **tin cậy và đúng schema**, kiểm tra **audience, scope, thời hạn và quyền nghiệp vụ**, đồng thời xử lý **cache, thu hồi và lỗi kết nối AS** một cách nhất quán.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
