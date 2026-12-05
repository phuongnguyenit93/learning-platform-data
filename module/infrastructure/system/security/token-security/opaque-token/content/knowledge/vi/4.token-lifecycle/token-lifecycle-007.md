# Access token hết hạn

> **Chương:** Vòng đời token  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu học tập:** Hiểu thời điểm và điều kiện một OAuth 2.0 access token hết hiệu lực; phân biệt thời hạn token với thu hồi và lỗi xác minh; biết cách Client nhận token mới, cách Resource Server (RS) xác minh opaque token qua introspection, kiểm tra scope/audience, thiết kế cache và xử lý lỗi an toàn.

## 1. “Access token hết hạn” thực sự nghĩa là gì?

**Access token** là thông tin Client trình cho Resource Server để gọi API được bảo vệ. **Authorization Server (AS)** cấp token với thời hạn và các ràng buộc cụ thể, chẳng hạn audience, scope, Client hoặc chủ thể được phép sử dụng.

**Hết hạn (expiration)** là khi token đi tới hoặc vượt quá thời điểm cuối cùng mà token được phép sử dụng. Với một token có thời hạn hiệu lực đến mốc 14:15:00, một request được xác minh tại hoặc sau mốc đó phải bị coi là dùng token hết hạn theo chính sách thời gian. Thời điểm token hết hạn do **hệ thống phát hành và xác minh đáng tin cậy** quyết định; Client không thể kéo dài tuổi thọ của token chỉ bằng sửa dữ liệu ở phía mình.

Trong OAuth 2.0, access token hết hạn là trạng thái bình thường của vòng đời token, giúp giới hạn thời gian một token bị lộ có thể bị sử dụng. Nó khác với việc đăng xuất, thu hồi token, thay đổi quyền của người dùng và mất kết nối đến AS.

Một vòng đời điển hình:

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS cấp token
    Issued --> Active: Token đã được phép dùng
    Active --> Expired: Đến thời điểm hết hạn
    Active --> Revoked: AS thu hồi trước hạn
    Expired --> [*]
    Revoked --> [*]
    note right of Active
      RS vẫn phải kiểm tra audience,
      scope và quyền trên tài nguyên
    end note
~~~

Sơ đồ mô tả trạng thái hiệu lực logic, không có nghĩa mọi AS đều lưu token trong một bảng trạng thái như vậy. **Opaque token** thường đại diện cho thông tin được AS quản lý; RS không được tự suy ra thời hạn bằng cách đọc chuỗi token.

### 1.1. Các trạng thái không được nhầm lẫn

| Tình huống | Ý nghĩa | RS nên xử lý |
|---|---|---|
| **Token hết hạn** | Đã đến thời điểm hết hiệu lực theo AS/chính sách | Từ chối token, thông thường **401 invalid_token** |
| **Token bị thu hồi trước hạn** | AS vô hiệu hóa token trước thời điểm hết hạn dự kiến | Từ chối token, thông thường **401 invalid_token** |
| **Token đang hoạt động nhưng thiếu scope** | Token hợp lệ nhưng thiếu quyền thực hiện thao tác | **403 insufficient_scope** nếu phù hợp chính sách Bearer |
| **Token dành cho API khác** | Audience không cho phép RS hiện tại chấp nhận | Từ chối, thường **401 invalid_token** |
| **AS không phản hồi introspection** | RS chưa có bằng chứng token hợp lệ hay không | **Fail closed**, thường **503** hoặc lỗi hạ tầng phù hợp |
| **Client giữ thông tin thời hạn cũ** | Đồng hồ hoặc trạng thái Client chưa được cập nhật | RS vẫn quyết định theo nguồn tin cậy |

Một token có thể **chưa hết hạn** nhưng vẫn không hợp lệ vì bị thu hồi, sai audience hoặc do chính sách bảo mật khác. Ngược lại, **người dùng vẫn đăng nhập** không chứng minh rằng access token hiện tại còn thời hạn.

## 2. Ba loại thông tin thời gian cần hiểu rõ

### 2.1. expires_in: thời hạn tương đối trong phản hồi cấp token

AS có thể trả về **expires_in**, biểu thị số giây hiệu lực còn lại được thông báo tại thời điểm phát hành phản hồi. Ví dụ:

~~~json
{
  "access_token": "V3pM8tQ4rX9aH2sK6wC7",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read"
}
~~~

Giá trị **900** nghĩa là khoảng **15 phút**. Client có thể dùng thông tin này để dự kiến khi nào cần lấy token mới; đây **không phải** lời bảo đảm rằng token sẽ còn hợp lệ cho đủ 900 giây, vì token có thể bị thu hồi sớm hơn.

Theo [RFC 6749, mục 5.1](https://www.rfc-editor.org/rfc/rfc6749#section-5.1), **expires_in** là trường được khuyến nghị trong phản hồi thành công, không phải trường luôn bắt buộc xuất hiện trong mọi triển khai. Nếu thiếu, Client cần dựa vào hợp đồng với AS; không nên tự giả định token sống vô thời hạn.

### 2.2. exp: thời điểm hết hạn tuyệt đối

Trong nhiều cấu trúc metadata như phản hồi introspection, **exp** biểu thị **thời điểm tuyệt đối** mà token hết hạn, đo bằng số giây theo Unix epoch. Ví dụ minh họa:

~~~json
{
  "active": true,
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Số **1893456000** tương ứng với **01/01/2030 00:00:00 UTC**. Nếu thời điểm kiểm tra đã đạt đến mốc đó, token không còn hợp lệ theo thời hạn nêu trong metadata.

Cần phân biệt:

- **expires_in** là **khoảng thời gian** tính bằng giây, thường xuất hiện trong phản hồi cấp token để Client quản lý.
- **exp** là **mốc thời gian tuyệt đối**, có thể xuất hiện trong thông tin introspection để RS kiểm tra.
- **iat** nếu có là thời điểm phát hành; tự nó **không** chứng minh token chưa hết hạn.
- **nbf** nếu có là thời điểm chưa được phép sử dụng trước đó; nó **không** thay thế exp.

**Quan trọng đối với opaque token:** RS không thấy exp bằng cách phân tích chuỗi opaque. RS chỉ biết exp khi lấy được metadata từ introspection hoặc một nguồn trạng thái tin cậy tương đương.

### 2.3. active: kết luận hiệu lực do AS cung cấp

Trong [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662), **active** là trường Boolean bắt buộc trong phản hồi introspection:

- **active = true:** AS xác nhận token đang hoạt động theo ngữ cảnh và quy tắc xác minh của AS.
- **active = false:** token không hoạt động hoặc không thể được xem là hoạt động trong ngữ cảnh truy vấn. Nguyên nhân có thể là đã hết hạn, bị thu hồi, không hợp lệ hoặc một lý do khác mà AS không tiết lộ.

**active = false không bắt buộc kèm thông tin “expired”.** Ví dụ một phản hồi cho token hết hạn có thể đơn giản là:

~~~json
{
  "active": false
}
~~~

Không nên dựa vào việc AS trả chi tiết lý do hết hạn, và không được xem **active = true** là quyền truy cập tất cả API. RS vẫn phải áp chính sách **audience, scope, thời hạn nếu có, điều kiện bổ sung và quyền trên tài nguyên cụ thể**.

Theo RFC 7662, **exp** và nhiều metadata khác là **tùy chọn**. Nếu AS không cung cấp exp, RS không nên tự tính mốc hết hạn của opaque token từ ký tự token. Có thể dựa trên active theo hợp đồng tin cậy với AS và dùng TTL cache ngắn theo chính sách; hoặc từ chối nếu hệ thống bắt buộc phải nhận exp mà chưa có bảo đảm thay thế.

## 3. Dòng thời gian minh họa: từ lúc cấp đến khi hết hạn

Giả sử một AS cấp opaque access token cho Client lúc **14:00:00**, thời hạn **15 phút**. RS là **orders-api**, yêu cầu scope **orders:read** và audience **orders-api**.

| Mốc thời gian | Sự kiện | Kỳ vọng |
|---|---|---|
| **14:00:00** | AS cấp token với expires_in = 900 | Client nhận token, tính lịch lấy token mới |
| **14:05:00** | Client dùng token gọi GET /orders | RS introspect, nếu active và đủ quyền thì chấp nhận |
| **14:14:15** | Client nhận thấy token sắp hết hạn | Có thể chủ động xin token mới sớm để tránh request thất bại |
| **14:14:59** | Token vẫn trước hạn | Có thể hợp lệ nếu không bị thu hồi và đáp ứng chính sách |
| **14:15:00** | Đến hạn | Token phải bị từ chối theo thời hạn |
| **14:15:05** | Client cố dùng token cũ | RS từ chối, thông thường 401 invalid_token |
| **14:15:10** | Client đã nhận token mới hợp lệ | Client thử lại theo chính sách, RS xác minh token mới |

**Lưu ý:** Thời gian trên là ví dụ lý tưởng hóa. Thực tế có độ trễ truyền mạng, chênh lệch đồng hồ, thời gian AS xử lý và cache. Vì vậy, Client nên có **khoảng dự phòng** khi chủ động thay token; RS không được suy rằng thời gian do Client tự tính luôn chính xác.

### Tại thời điểm biên chính xác, token còn hợp lệ không?

Đối với JWT, claim **exp** theo RFC 7519 yêu cầu thời điểm hiện tại phải **nhỏ hơn exp** (có thể áp dung sai đồng hồ nhỏ theo chính sách). Với opaque token, AS quyết định thời điểm hiệu lực; nếu metadata exp được sử dụng, một chính sách chặt sẽ coi **now >= exp** là hết hạn.

Nếu policy cho phép dung sai đồng hồ, cần quy định rõ, giới hạn nhỏ và hiểu rằng dung sai có thể mở rộng cửa sổ chấp nhận token. Không nên tùy ý “gia hạn thêm 5 phút” vì Client hoặc RS đồng hồ sai.

## 4. Resource Server phát hiện opaque token hết hạn như thế nào?

### 4.1. Không thể xác minh bằng cách đọc chuỗi opaque

Client gọi API:

~~~http
GET /orders HTTP/1.1
Host: api.example.vn
Authorization: Bearer V3pM8tQ4rX9aH2sK6wC7
~~~

Từ chuỗi trên, RS không thể biết **expires_in**, **exp**, **aud**, **scope** hay trạng thái thu hồi. Trong mô hình OAuth 2.0 dùng opaque token, RS thường gửi token đến **introspection endpoint** của AS bằng một yêu cầu được xác thực:

~~~http
POST /introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=V3pM8tQ4rX9aH2sK6wC7&token_type_hint=access_token
~~~

Đây là ví dụ minh họa. Cơ chế RS xác thực với AS có thể là client authentication, mTLS hoặc phương thức mà AS hỗ trợ. **Chỉ gọi endpoint AS đã cấu hình tin cậy, truyền qua TLS, không đưa access token vào URL hoặc log**.

### 4.2. Phản hồi khi token còn hoạt động

~~~json
{
  "active": true,
  "client_id": "order-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

RS cần thực hiện ít nhất các bước thích hợp với hợp đồng bảo mật:

1. Chắc chắn phản hồi đến từ AS tin cậy, tương ứng với token và ngữ cảnh đang xác minh.
2. Kiểm tra **active** đúng là Boolean **true**.
3. Nếu có **exp**, xác nhận thời điểm hiện tại còn trước hạn. Nếu policy yêu cầu exp mà phản hồi thiếu, xử lý theo chính sách dữ liệu bắt buộc.
4. Xác minh **audience** dành cho **orders-api**, bằng claim aud hoặc ràng buộc tin cậy tương đương từ AS.
5. Kiểm tra token có **orders:read** nếu API cần quyền đó.
6. Sau xác minh token, tiếp tục xác minh quyền nghiệp vụ: **user-42** có được đọc những đơn hàng đang yêu cầu không?

Nếu phản hồi active true nhưng exp đã ở quá khứ, RS nên **từ chối theo thời hạn**, đồng thời ghi nhận sự không nhất quán để điều tra. Không được coi active true là ưu tiên tuyệt đối nếu policy yêu cầu kiểm tra exp.

### 4.3. Phản hồi khi token hết hiệu lực

~~~json
{
  "active": false
}
~~~

RS từ chối token. AS có thể không tiết lộ vì sao token inactive; do đó RS thường chỉ xác định rằng token **không còn được phép chấp nhận**, chứ không luôn phân biệt được hết hạn với thu hồi.

### 4.4. Chuỗi xác minh minh họa

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant R as orders-api
    participant K as Cache introspection
    participant A as Authorization Server

    C->>R: GET /orders với bearer token
    R->>K: Tìm metadata cho token/ngữ cảnh
    alt Cache còn hạn
        K-->>R: Metadata đã xác minh
    else Cache miss hoặc hết TTL
        R->>A: POST /introspect (RS xác thực)
        alt AS phản hồi tin cậy
            A-->>R: active, exp, aud, scope...
            R->>K: Cache với TTL giới hạn
        else AS timeout hoặc lỗi
            A--xR: Không xác minh được
            R-->>C: Lỗi tạm thời (fail closed)
        end
    end
    opt Có metadata hợp lệ
        R->>R: Kiểm tra active, exp, aud, scope và quyền dữ liệu
        alt Token và quyền hợp lệ
            R-->>C: 200
        else Token hết hạn/không hợp lệ
            R-->>C: 401 invalid_token
        else Thiếu scope
            R-->>C: 403 insufficient_scope
        end
    end
~~~

Sơ đồ nhấn mạnh rằng **cache hit không có nghĩa được bỏ qua kiểm tra exp**: RS vẫn phải đảm bảo kết quả đã xác minh còn hợp lệ cho thời điểm và ngữ cảnh request hiện tại.

## 5. Caching introspection: tránh chấp nhận token sau hạn

Introspection có thể tăng độ trễ, tải AS và phụ thuộc mạng. Cache kết quả kiểm tra giúp giảm truy vấn lặp lại cùng token, nhưng nếu TTL đặt sai, RS có thể tiếp tục chấp nhận token đã hết hạn hoặc đã bị thu hồi.

### 5.1. Nguyên tắc: TTL cache không được vượt tuổi thọ còn lại

Giả sử lúc **14:10:00**, AS trả **active = true** và exp tương ứng **14:15:00**. Chính sách cache tích cực cho phép tối đa 10 phút. RS vẫn không được cache kết quả **active = true** đến **14:20:00**. Cache chỉ có thể sống **tối đa khoảng 5 phút**, thường còn trừ biên an toàn để xử lý độ lệch đồng hồ.

Một công thức minh họa:

~~~text
ttl_policy = 30 giây
remaining = exp - now
clock_margin = 2 giây

positive_cache_ttl = max(
    0,
    min(ttl_policy, remaining - clock_margin)
)
~~~

Nếu TTL chính sách là 30 giây nhưng token chỉ còn 8 giây, với biên an toàn 2 giây, TTL không nên quá **6 giây**. Trong request kế tiếp, RS vẫn có thể kiểm tra exp trực tiếp từ metadata cache; cách đó tránh chấp nhận kết quả quá hạn ngay cả khi một tầng cache có sai lệch.

Công thức là gợi ý cho hệ thống có **exp đáng tin cậy**. Nếu introspection không trả exp, RS không thể xác định tuổi thọ còn lại chỉ từ token; TTL cần dựa vào hợp đồng AS, yêu cầu bảo mật và giới hạn chấp nhận trạng thái cũ, có thể phải xác minh trực tiếp cho thao tác nhạy cảm.

### 5.2. Cache active và inactive không giống nhau

- **Cache active = true:** giúp giảm tải xác minh. TTL càng dài, cửa sổ **không nhận biết thu hồi hoặc thay đổi trạng thái** càng rộng.
- **Cache active = false:** có thể giảm tải cho token sai lặp lại, nhưng chỉ nên cache ngắn và giới hạn số mục để tránh bị lạm dụng, làm đầy bộ nhớ; không giả định AS sẽ luôn trả cùng lý do inactive.
- **Lỗi introspection:** timeout, lỗi mạng hoặc 5xx không phải bằng chứng active false. Không được ghi thành kết quả “token đã hết hạn” chỉ vì AS tạm thời không phản hồi.

Cache key phải phân biệt **giá trị token và ngữ cảnh xác minh**: AS/issuer, tenant nếu có, Resource Server/audience và policy liên quan. Có thể dùng HMAC nội bộ của token làm một phần khóa để không lộ bearer token trong khóa cache hoặc log. Tránh chỉ dùng tiền tố vài ký tự token hoặc tái sử dụng phản hồi từ RS khác.

### 5.3. Caching không thay được kiểm soát thời hạn khi kiểm tra request

Ví dụ lỗi:

~~~text
14:10:00  RS introspect token: active = true; exp = 14:15:00.
14:10:00  Cache lưu cả kết quả trong 10 phút.
14:16:00  RS đọc cache: active = true.
14:16:00  RS cấp quyền vì chỉ kiểm tra active.
~~~

RS đã nhận thông tin quá hạn. Ngay cả khi AS hoạt động chính xác, cách sử dụng cache có thể gây lỗ hổng.

Cách xử lý đúng là **đặt TTL bị giới hạn bởi exp và kiểm tra exp khi ra quyết định**. Nếu kết quả đã quá thời hạn dùng được, cần làm mới thông tin hoặc từ chối.

### 5.4. Cẩn trọng với hai loại “độ trễ phát hiện”

Hết hạn và thu hồi là hai sự kiện khác nhau:

- **Hết hạn theo exp đã biết:** RS có thể biết chính xác khi nào token quá hạn, nên cache không được khiến RS tiếp tục chấp nhận qua mốc đó.
- **Thu hồi trước exp:** RS có thể không biết AS vừa thay trạng thái cho đến khi cache hết hạn hoặc nhận sự kiện xóa cache. TTL chính là một phần ngân sách **độ trễ thu hồi**.

Một hệ thống yêu cầu thu hồi gần tức thì cần chính sách cache, cơ chế invalidation và kiểm thử đầu cuối phù hợp. **Opaque token hỗ trợ trạng thái trung tâm nhưng không tự bảo đảm thu hồi tức thì ở mọi RS**.

## 6. Client cần làm gì khi access token sắp hoặc đã hết hạn?

Client không quyết định token có hợp lệ trước RS hay không. Tuy nhiên, Client nên dùng thời hạn AS cung cấp để **hạn chế gọi API với token đã hết hạn**, giảm 401 và cải thiện trải nghiệm.

### 6.1. Chủ động lấy token mới trước hạn

Khi nhận expires_in = 900 giây, Client có thể lưu thời điểm dự kiến hết hạn dựa vào **đồng hồ đơn điệu (monotonic clock)** cho thời gian còn lại trong một tiến trình, hoặc lưu mốc thời gian phù hợp để khôi phục sau restart. Để tránh sai số mạng và đồng hồ, Client nên **lấy token mới sớm hơn hạn thực tế một khoảng dự phòng**.

Ví dụ:

~~~text
AS cấp token lúc khoảng 14:00:00, expires_in = 900 giây.
Client đặt thời điểm thay token dự kiến: 14:14:00.
Ngân sách dự phòng: 60 giây.

14:13:30 -> dùng token cũ nếu còn hợp lệ.
14:14:00 -> bắt đầu lấy token mới theo grant hiện có.
14:15:00 -> token cũ hết hạn theo AS.
~~~

Khoảng dự phòng **60 giây** chỉ là ví dụ. Chọn theo độ trễ thực tế, phương thức lấy token, giới hạn của AS và giá trị expires_in; không áp cứng cho token chỉ sống vài chục giây. Có thể thêm độ dao động có kiểm soát (jitter) để tránh nhiều Client cùng lấy token đúng một thời điểm.

Vì token có thể bị thu hồi sớm, **chủ động thay trước hạn không thay thế việc xử lý 401 từ RS**.

### 6.2. Access token mới được lấy bằng cách nào?

Điều này phụ thuộc vào grant và thông tin xác thực Client có:

| Ngữ cảnh | Cách tiếp tục điển hình |
|---|---|
| Client có **refresh token** còn hợp lệ và được phép dùng | Gọi token endpoint với refresh token để nhận access token mới |
| Client dùng **client_credentials** | Dùng quyền xác thực Client để yêu cầu access token mới; không mặc định có refresh token |
| Ứng dụng người dùng không có refresh token hoặc refresh thất bại | Có thể cần bắt đầu lại luồng ủy quyền/đăng nhập theo chính sách |
| Refresh token đã hết hạn, bị thu hồi hoặc bị từ chối | Không tự gia hạn access token cũ; thực hiện lại quy trình được AS cho phép |
| AS/token endpoint đang lỗi | Giới hạn retry, xử lý thông báo tạm thời và bảo vệ dữ liệu Client; không tự chấp nhận token hết hạn |

**Refresh token khác với access token.** Refresh token được dùng với AS/token endpoint để xin access token mới; **không được gửi refresh token cho Resource Server như một bearer access token**. Không phải grant hoặc ứng dụng nào cũng được cấp refresh token.

Ví dụ request refresh (khi đã được cấp và Client được phép sử dụng refresh token):

~~~http
POST /oauth/token HTTP/1.1
Host: auth.example.vn
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=<refresh-token>&client_id=order-web
~~~

Ví dụ tối giản để minh họa trường dữ liệu. Phương thức xác thực Client phải tuân theo quy định của AS; một số Client phải xác thực bằng secret, private key, mTLS hoặc cơ chế được hỗ trợ. Không tự suy rằng chỉ client_id là đủ cho mọi Client.

Phản hồi thành công có thể gồm:

~~~json
{
  "access_token": "L8qV2nH6mP5zT3wR9x",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders:read",
  "refresh_token": "new-refresh-token-if-issued"
}
~~~

Nếu AS **luân chuyển refresh token (refresh token rotation)** và trả refresh token mới, Client phải lưu giá trị mới một cách an toàn và dùng theo quy tắc AS, tránh tái sử dụng token đã bị vô hiệu hóa. Với nhiều request đồng thời cùng phát hiện access token hết hạn, nên **đồng bộ việc refresh** để tránh nhiều luồng dùng chung refresh token cũ và gây lỗi/khóa phiên.

### 6.3. Nếu RS trả 401, có nên tự động thử lại?

Có thể, nhưng phải có điều kiện rõ ràng:

1. Nhận 401 và xem thông tin xác thực trả về, ví dụ **invalid_token** theo RFC 6750.
2. Xác định liệu Client có thể lấy token mới hợp lệ bằng cơ chế được cấp hay không.
3. Chỉ thử lại request sau khi thực sự nhận **access token mới**; đặt giới hạn retry để không tạo vòng lặp vô tận.
4. Với thao tác tạo/chuyển tiền/thay đổi dữ liệu, cần thiết kế **idempotency** hoặc kiểm tra trạng thái nghiệp vụ để tránh chạy lặp khi không biết request cũ có được xử lý hay chưa.
5. Nếu không có phương thức lấy token mới, chuyển về quy trình ủy quyền thích hợp; không “sửa” token hoặc tăng thời hạn tại Client.

Lưu ý: **401 không luôn có nghĩa token hết hạn**. Token có thể bị thu hồi, sai issuer, sai audience hoặc không hợp lệ theo lý do khác. Không được suy rằng chỉ refresh một lần là sẽ khắc phục mọi lỗi xác thực.

## 7. Mã trạng thái HTTP và lỗi cần phân biệt

Khi bảo vệ API bằng Bearer token, tham khảo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750):

| Trường hợp | Phản hồi thường phù hợp | Ý nghĩa |
|---|---|---|
| Không có thông tin xác thực hợp lệ | **401 Unauthorized** với WWW-Authenticate phù hợp | Cần token/ủy quyền hợp lệ |
| Access token hết hạn, bị thu hồi hoặc không hợp lệ | **401**, thường kèm **invalid_token** | Token đang dùng không được chấp nhận |
| Access token còn hợp lệ nhưng thiếu scope | **403**, thường kèm **insufficient_scope** | Có token nhưng thiếu quyền cần thiết |
| Người dùng không có quyền trên bản ghi cụ thể | **403** hoặc **404** tùy chính sách | Không nên lộ sự tồn tại tài nguyên nếu cần bảo mật |
| Introspection timeout/lỗi AS và không có cache hợp lệ | **503** hoặc lỗi hạ tầng thích hợp | Không thể xác minh token, không phải bằng chứng token hết hạn |
| Token hợp lệ và được phép truy cập | **2xx** phù hợp | Có thể xử lý yêu cầu |

Ví dụ RS trả 401 khi nhận token đã hết hạn:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Thông báo công khai nên đủ để Client xử lý mà **không tiết lộ chi tiết nhạy cảm** (ví dụ trạng thái tài khoản, nguyên nhân nội bộ hay giá trị token). Chi tiết hơn có thể được lưu trong log bảo vệ, theo chính sách riêng tư và bảo mật.

Khi introspection lỗi, RS nên tránh ánh xạ mọi timeout thành **401 invalid_token**: điều đó khiến Client refresh vô ích và có thể làm AS đang suy yếu chịu thêm tải. Phân biệt lỗi **xác minh không khả dụng** với lỗi **token bị AS xác định là không hợp lệ** giúp vận hành chính xác hơn.

## 8. Thiết kế kiểm tra thời hạn an toàn tại Resource Server

### 8.1. Chính sách mẫu

Giả sử **orders-api** yêu cầu:

- Token từ **AS đã cấu hình** và introspection được xác thực.
- Token đang hoạt động.
- Audience phải bao gồm **orders-api**.
- Scope phải chứa **orders:read** cho thao tác đọc.
- Nếu có exp thì **now < exp**; nếu không có exp, áp chính sách dữ liệu bắt buộc hoặc hợp đồng AS thay thế rõ ràng.
- Quyền trên đơn hàng được kiểm tra sau xác minh token.
- Cache tích cực tối đa **20 giây**, không vượt thời hạn còn lại; lỗi mạng không được biến thành active = true.

### 8.2. Mã giả kiểm tra một request

Đây là **mã giả Python** để diễn giải thứ tự kiểm tra, không phải thư viện sẵn có. Các hàm tương tác AS, cache, HMAC và HTTP cần được triển khai bằng thư viện tin cậy và hợp đồng cụ thể.

~~~python
def authorize_orders_read(raw_token, now_utc_seconds):
    if not raw_token:
        return reject(401, "missing_token")

    # Khóa cache phải gắn với token, issuer, audience và ngữ cảnh policy.
    # Dùng HMAC nội bộ thay vì để lộ raw bearer token trong cache key.
    key = safe_cache_key_hmac(
        raw_token,
        issuer="https://auth.example.vn",
        audience="orders-api",
        policy="orders-read-v1",
    )

    info = introspection_cache.get_valid(key, now_utc_seconds)

    if info is None:
        try:
            info = trusted_as.introspect(
                raw_token,
                authenticate_resource_server=True,
                timeout_ms=200,
            )
        except (Timeout, NetworkFailure, ServerFailure):
            # Không có bằng chứng token sai/hết hạn; từ chối vì không xác minh được.
            return reject(503, "token_validation_unavailable")

        if not is_well_formed_trusted_introspection_response(info):
            return reject(503, "invalid_introspection_response")

        if info.get("active") is True:
            expires_at = info.get("exp")
            if expires_at is not None:
                ttl = max(0, min(20, expires_at - now_utc_seconds - 2))
            else:
                # Chỉ dùng nếu hợp đồng AS cho phép không có exp.
                ttl = 5
        else:
            # Cache inactive ngắn, có giới hạn để tránh bị lạm dụng.
            ttl = 3

        if ttl > 0:
            introspection_cache.put(key, info, ttl_seconds=ttl)

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    expires_at = info.get("exp")
    if expires_at is not None and now_utc_seconds >= expires_at:
        return reject(401, "invalid_token")

    # Nếu exp bắt buộc theo policy và thiếu, phải từ chối,
    # thay vì cho rằng token không bao giờ hết hạn.
    if require_exp_by_policy() and expires_at is None:
        return reject(401, "invalid_token")

    if "orders-api" not in normalize_audience(info.get("aud")):
        return reject(401, "invalid_token")

    scopes = set(info.get("scope", "").split())
    if "orders:read" not in scopes:
        return reject(403, "insufficient_scope")

    # Còn phải xác minh quyền với từng tài nguyên nghiệp vụ.
    return continue_to_resource_authorization(info.get("sub"))
~~~

**Không sao chép nguyên mã giả để chạy production.** Các số **200 ms**, **20 giây**, **5 giây**, **3 giây** và biên **2 giây** chỉ minh họa trade-off; phải chọn theo SLO, yêu cầu thu hồi, độ lệch đồng hồ và tải AS. Code này cũng giả định API yêu cầu audience được thể hiện rõ; nếu AS có hợp đồng thay thế đáng tin, cần thể hiện bằng kiểm tra tương đương. Bảo đảm phía lưu cache không dùng nguyên token làm log hoặc khóa dễ đọc.

### 8.3. Phân biệt lỗi hết hạn và vấn đề bảo mật khác trong triển khai

Xác minh token là một chuỗi điều kiện, không phải một phép so sánh thời gian đơn lẻ:

~~~text
Token có mặt?
    ├─ Không → 401
    └─ Có
         │
         ▼
Xác minh được token qua AS/cache tin cậy?
    ├─ Không vì lỗi hạ tầng → Fail closed, 503/lỗi tương đương
    └─ Có
         │
         ▼
active = true và chưa hết hạn?
    ├─ Không → 401 invalid_token
    └─ Có
         │
         ▼
Đúng AS, audience và các ràng buộc?
    ├─ Không → Từ chối
    └─ Có
         │
         ▼
Đủ scope?
    ├─ Không → 403 insufficient_scope
    └─ Có
         │
         ▼
Có quyền trên tài nguyên?
    ├─ Không → 403/404 theo chính sách
    └─ Có → Xử lý request
~~~

## 9. Những tình huống dễ gây lỗi ở production

### 9.1. Chênh lệch đồng hồ giữa AS và RS

**Vấn đề:** AS và RS lệch nhau 40 giây; RS chỉ nhìn exp trong metadata và dùng đồng hồ của mình. Nếu đồng hồ RS chạy chậm, RS có nguy cơ nhận token đã hết hạn theo thời gian thực.

**Cách làm:** đồng bộ thời gian bằng cơ chế tin cậy, giám sát clock drift, tính TTL thận trọng, tránh mở rộng thời hạn do thiếu đồng bộ. Đối với token JWT, có thể có clock leeway nhỏ theo policy; với opaque token, ưu tiên đánh giá active/exp và mối quan hệ thời gian của AS.

### 9.2. Nhiều request cùng phát hiện token hết hạn

**Vấn đề:** 20 request từ một Client nhận 401 gần như đồng thời, mỗi request tự refresh. Nếu AS dùng refresh token rotation, các request có thể cạnh tranh dùng token cũ và gây lỗi, thậm chí khiến phiên bị vô hiệu hóa theo cơ chế phát hiện tái sử dụng.

**Cách làm:** dùng cơ chế **single-flight/lock** khi lấy token mới, cập nhật bản lưu refresh token nhất quán, gửi request sau khi có access token mới, áp giới hạn retry.

### 9.3. Job nền chạy lâu

**Vấn đề:** Một job xử lý trong 45 phút nhưng access token chỉ sống 15 phút. Job lấy token khi bắt đầu và dùng mãi, dẫn tới các lệnh gọi API ở phút 20 trả 401.

**Cách làm:** quản lý token bằng một thành phần chuyên trách, kiểm tra thời gian còn lại trước request, lấy token mới theo grant tương ứng khi cần. Không yêu cầu AS tăng TTL quá lớn chỉ để tránh viết logic refresh.

### 9.4. Client vẫn hiển thị “đã đăng nhập”

**Vấn đề:** Session của ứng dụng còn hoạt động nhưng access token gửi tới API đã hết hạn.

**Cách hiểu:** session ở giao diện, ID token (nếu dùng OpenID Connect), access token và refresh token có **vòng đời khác nhau**. Access token hết hạn không mặc nhiên có nghĩa người dùng vừa bị đăng xuất, cũng không bảo đảm luôn có thể cấp lại token mà không cần tương tác.

### 9.5. Cache nhầm active là vô thời hạn

**Vấn đề:** RS cache active true trong 30 phút nhưng token chỉ có TTL 5 phút, rồi tiếp tục chấp nhận request sau phút thứ 5.

**Cách làm:** giới hạn TTL cache theo thời hạn còn lại và luôn kiểm tra exp khi có; cần bổ sung cơ chế tránh chấp nhận dữ liệu cũ khi token bị thu hồi.

### 9.6. Nhầm AS timeout với token hết hạn

**Vấn đề:** RS nhận timeout introspection, lập tức trả 401 và Client liên tục xin token mới. Hệ thống gây tải thêm lên AS nhưng không giải quyết nguyên nhân.

**Cách làm:** phân loại lỗi hạ tầng, fail closed, áp timeout/retry giới hạn và giám sát. Chỉ trả invalid_token khi có căn cứ từ nguồn xác minh hoặc chính sách token.

## 10. Bộ tình huống kiểm thử khuyến nghị

| Tình huống | Dữ liệu mô phỏng | Kết quả kỳ vọng |
|---|---|---|
| Token chưa hết hạn, đúng audience/scope | active true; exp ở tương lai | Qua xác minh token, tiếp tục kiểm tra quyền dữ liệu |
| Đến đúng thời điểm exp | now = exp | Từ chối token theo chính sách chặt |
| Đã qua exp | now > exp, dù cache active true | Từ chối 401 invalid_token |
| AS trả active false | Không kèm exp | Từ chối; không đoán lý do |
| Token bị thu hồi trước exp | AS trả active false khi cache miss | Từ chối; kiểm tra độ trễ nhận biết khi cache còn hạn |
| AS không cung cấp exp | active true, đủ audience/scope | Áp policy metadata bắt buộc hoặc hợp đồng xác minh thay thế |
| Sai audience | active true, chưa hết hạn, aud của API khác | Từ chối |
| Thiếu scope | active true, đúng aud, scope không đủ | 403 insufficient_scope |
| Introspection timeout | Không có cache hợp lệ | Fail closed; lỗi hạ tầng thích hợp |
| Cache gần hết thời hạn token | Token chỉ còn 4 giây, TTL policy 30 giây | TTL cache không vượt thời gian token còn sống |
| Đồng hồ RS chạy chậm | exp sắp tới, clock lệch | Không chấp nhận quá thời hạn; có kiểm soát skew |
| Hai request cùng nhận 401 | Client có refresh token rotation | Chỉ một tiến trình refresh, tránh replay refresh token |
| Token mới sau refresh | Token mới có hạn và scope/audience phù hợp | RS xác minh token mới độc lập; không dùng metadata token cũ |

Với hệ thống nhiều vùng hoặc nhiều RS, nên kiểm thử cả **cache phân tán**, sai lệch đồng hồ, chậm cập nhật trạng thái ở AS và thời gian thu hồi thực tế.

## 11. Chiến lược thời hạn phù hợp rủi ro

**Access token sống ngắn** giúp giảm cửa sổ sử dụng khi token bị đánh cắp, nhưng tăng tần suất cần lấy token mới và tăng phụ thuộc của Client vào AS. **Access token sống dài** giảm tần suất cấp lại, nhưng kéo dài cửa sổ lạm dụng và có thể khiến quyền cũ tồn tại lâu hơn nếu thiếu kiểm tra trạng thái.

Khi thiết kế, nên quyết định dựa trên:

1. **Loại Client:** ứng dụng backend, trình duyệt, mobile, thiết bị kết nối, job nền có mô hình lưu trữ và lấy token mới khác nhau.
2. **Độ nhạy cảm tài nguyên:** thanh toán, đổi quyền, dữ liệu cá nhân có mức rủi ro khác tác vụ đọc thông tin ít nhạy cảm.
3. **Khả năng thu hồi:** AS có thể cập nhật trạng thái nhanh hay không; các RS đang cache introspection bao lâu?
4. **Độ tin cậy AS:** Client có thể lấy token mới khi hết hạn không, introspection có đáp ứng tải và độ trễ không?
5. **Giới hạn scope và audience:** token chỉ có quyền cần thiết cho một phạm vi API, ngay cả trong thời gian còn hạn.
6. **Bảo vệ token khỏi replay:** TLS, bảo quản token ở Client; cân nhắc sender-constrained token như mTLS hoặc DPoP khi có nhu cầu.

Không có một TTL “chuẩn duy nhất” phù hợp mọi OAuth deployment. Ngay cả khi access token có exp xa, **AS vẫn có thể thu hồi sớm**, và RS phải phát hiện qua introspection hoặc trạng thái đáng tin cậy theo chính sách.

### So sánh nhanh với JWT access token

Ở JWT ký số (JWS), **exp** thường là một claim trong payload mà RS có thể xác minh tại chỗ sau khi kiểm tra chữ ký, issuer, audience và các điều kiện khác. Với **opaque token**, RS không thể đọc exp từ chuỗi, thường cần **introspection hoặc nguồn trạng thái**. Nhờ trạng thái tập trung, AS có thể cho biết token đã bị vô hiệu hóa trước hạn; đổi lại phải quản lý kết nối, cache và khả năng chịu lỗi.

Cả hai kiểu đều phải từ chối token đã hết hạn. **Cơ chế hết hạn không miễn việc kiểm tra scope, audience và quyền dữ liệu**.

## 12. Checklist thực hành

- [ ] Quy định thời hạn access token theo độ nhạy cảm API và loại Client.
- [ ] Client đọc expires_in khi AS cung cấp; dự kiến lấy token mới trước hạn bằng khoảng dự phòng hợp lý.
- [ ] Client biết grant nào có thể dùng để lấy access token mới; không mặc định mọi Client đều có refresh token.
- [ ] Khi refresh token được luân chuyển, lưu token mới an toàn và xử lý cạnh tranh refresh.
- [ ] RS xác minh opaque token qua AS/kho tin cậy; không phân tích chuỗi opaque để lấy exp hay scope.
- [ ] RS từ chối active false và áp chính sách exp, audience, scope, quyền tài nguyên.
- [ ] Cache active bị giới hạn TTL theo thời hạn token còn lại nếu có exp; ngữ cảnh cache key chính xác.
- [ ] Chính sách xử lý trường hợp introspection thiếu exp được mô tả rõ ràng.
- [ ] Phân biệt 401 invalid_token, 403 insufficient_scope và lỗi xác minh tạm thời.
- [ ] Có timeout, retry có giới hạn, fail closed và giám sát tính sẵn sàng introspection.
- [ ] Đồng bộ đồng hồ và đo sai lệch, thử request ở thời điểm biên exp.
- [ ] Không ghi bearer token/refresh token nguyên văn vào log, URL hoặc telemetry.
- [ ] Kiểm thử hết hạn, thu hồi, cache, refresh đồng thời và AS lỗi trong môi trường gần production.

## 13. Câu hỏi ôn tập

1. **expires_in** và **exp** khác nhau ở đâu? RS nhận opaque token có thể tự đọc exp từ token hay không?
2. Tại sao **active = false** không cho biết chắc chắn nguyên nhân là hết hạn?
3. Một token đã đến exp nhưng cache còn active true: RS phải làm gì?
4. Nếu AS trả active true nhưng thiếu exp, RS cần quyết định theo chính sách nào?
5. Khi access token hết hạn, Client có luôn được cấp refresh token để lấy token mới không?
6. Vì sao 401 invalid_token và 503 do introspection timeout cần phân biệt?
7. Scope, audience và quyền trên từng đơn hàng có thể được bỏ qua khi token chưa hết hạn không?
8. Làm thế nào thiết kế TTL cache vừa giảm tải AS vừa giới hạn nguy cơ nhận token không còn hợp lệ?
9. Tại sao Client cần đồng bộ việc refresh khi dùng refresh token rotation?
10. Một job chạy 60 phút nhưng access token sống 15 phút nên được thiết kế ra sao?

**Điểm cốt lõi:** Thời hạn access token là một ranh giới bảo mật thực sự. Trong kiến trúc **opaque access token**, RS phải lấy bằng chứng hiệu lực từ **Authorization Server hoặc nguồn trạng thái đáng tin cậy**, áp dụng **active, exp nếu có, audience, scope và quyền tài nguyên**, đồng thời thiết kế **cache không kéo dài hiệu lực token**. Client lấy token mới bằng luồng được cấp phép; lỗi introspection phải được xử lý an toàn mà không nhầm thành token hết hạn.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): phản hồi cấp token, expires_in, các grant và refresh token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active, exp và metadata dành cho RS.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): thông báo lỗi invalid_token và insufficient_scope.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): phân biệt thu hồi sớm với hết hạn theo thời gian.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): claim exp và cách hiểu thời gian trong JWT để đối chiếu.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): thực hành an toàn về token, Client và refresh token.
