# Token bị vô hiệu trong vòng đời OAuth 2.0

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Giải thích **token bị vô hiệu** nghĩa là gì và phân biệt các trạng thái **hết hạn**, **bị thu hồi**, **chưa có hiệu lực**, **không được nhận diện** và **không phù hợp ngữ cảnh sử dụng**.
- Mô tả cách **Authorization Server (AS)** quản lý trạng thái của **opaque access token**, còn **Resource Server (RS)** kiểm tra qua **introspection** theo RFC 7662.
- Phân biệt token **không hoạt động** với token **đang hoạt động nhưng thiếu scope**, **sai audience** hoặc không đủ quyền đối với đối tượng dữ liệu.
- Giải thích vì sao thu hồi token ở AS có thể chưa làm mọi RS từ chối token ngay, đặc biệt khi có **cache**, nhiều vùng và mạng gặp sự cố.
- Thiết kế phản hồi của RS và cách Client xử lý các tình huống **401**, **403**, **503**, làm mới hoặc xin cấp lại token một cách an toàn.
- Phân biệt ảnh hưởng của việc vô hiệu hóa **access token**, **refresh token**, **phiên đăng nhập** và **JWT được xác minh cục bộ**.

## 1. “Token bị vô hiệu” là gì?

Trong OAuth 2.0, **access token** là thông tin ủy quyền mà **Client** trình cho Resource Server để truy cập tài nguyên được bảo vệ. Một token được coi là **không còn được chấp nhận** khi các điều kiện sử dụng token không còn thỏa mãn.

Với **opaque access token**, Client và RS không được tự suy ra thời hạn, chủ thể hoặc trạng thái từ chuỗi token. Authorization Server là nguồn quản lý token; RS thường xác minh trạng thái thông qua **OAuth 2.0 Token Introspection**. Một kết quả hợp lệ có thể là:

~~~json
{"active": false}
~~~

Trường `active: false` nói rằng AS không coi token đang hoạt động **trong ngữ cảnh introspection đó**. Kết quả này **không cho biết chính xác vì sao** token không hoạt động; AS có thể chủ động không tiết lộ thông tin chi tiết.

Cụm từ **“token bị vô hiệu”** trong giao tiếp kỹ thuật có thể được dùng theo hai nghĩa cần tách bạch:

1. **Token không hoạt động (inactive):** trạng thái do AS trả về, ví dụ đã hết hạn, bị thu hồi hoặc không nhận diện được.
2. **Token không được RS chấp nhận cho request hiện tại:** ngoài việc token inactive, còn có thể do token dành cho **API khác**, **thiếu scope**, hoặc chủ thể không có quyền với tài nguyên cụ thể.

Ở nghĩa thứ hai, **token có thể vẫn còn hoạt động**: chỉ request cụ thể bị từ chối. Việc phân biệt này quan trọng khi điều tra sự cố và quyết định liệu Client cần xin token mới, xin thêm quyền hay thông báo không được phép.

## 2. Những nguyên nhân khiến token không còn được chấp nhận

| Nguyên nhân hoặc tình huống | Ví dụ | Cách hiểu chính xác |
|---|---|---|
| **Hết hạn (expired)** | Access token có thời hạn 10 phút, request đến sau mốc đó. | Token không còn hiệu lực do hết thời gian được phép sử dụng. |
| **Bị thu hồi (revoked)** | Người dùng báo mất thiết bị, AS hủy token trước thời hạn. | Token đã bị quản trị/AS cố ý chấm dứt hiệu lực; RS cần biết trạng thái mới. |
| **Chưa đến thời điểm có hiệu lực** | Token có `nbf` ở tương lai, hoặc AS chưa kích hoạt quyền sử dụng. | Token không được dùng tại thời điểm hiện tại. |
| **Không tồn tại/không được nhận diện** | Chuỗi token ngẫu nhiên, token bị sửa một ký tự. | AS không công nhận token; không coi đây là token có thể tiếp tục kiểm tra quyền. |
| **Không được công bố cho RS đang hỏi** | RS không được phép introspect token của tài nguyên khác. | AS có thể trả `active: false` để tránh lộ thông tin token. |
| **Sai audience** | Token dành cho `billing-api` được gửi đến `orders-api`. | RS phải từ chối request; không nhất thiết token bị thu hồi hoặc inactive tại AS. |
| **Thiếu scope** | API yêu cầu `orders:write` nhưng token chỉ có `orders:read`. | Token có thể active nhưng không đủ quyền thao tác. |
| **Không có quyền nghiệp vụ** | `user-42` muốn sửa đơn hàng thuộc `user-99`. | Token có thể active, đúng scope/audience, nhưng chủ thể không được phép sửa đơn. |
| **Không xác minh được do sự cố** | Endpoint introspection timeout hoặc RS xác thực sai với AS. | **Trạng thái chưa xác định**; RS phải xử lý lỗi an toàn, không tự suy ra token inactive hay active. |

Không nên gom mọi trường hợp này thành một nguyên nhân “token đã bị thu hồi”. Chúng có cách xử lý khác nhau: yêu cầu token mới có thể giải quyết token hết hạn, nhưng **không** tự tạo quyền truy cập dữ liệu của người khác.

### Vòng đời điển hình

~~~mermaid
stateDiagram-v2
    [*] --> Issued: AS phát hành
    Issued --> Active: Đến thời điểm được phép sử dụng
    Issued --> Inactive: Bị thu hồi trước khi có hiệu lực
    Active --> Expired: Đến thời hạn hết hiệu lực
    Active --> Revoked: AS thu hồi trước hạn
    Expired --> Inactive
    Revoked --> Inactive
    Inactive --> [*]
~~~

Sơ đồ minh họa **các mốc vòng đời phổ biến**, không phải sơ đồ trạng thái bắt buộc của RFC. Một số hệ thống phát hành token đã có hiệu lực ngay. Một token bị mất quyền truy cập một API vì **sai audience/thiếu scope** không nhất thiết chuyển từ `Active` sang `Inactive`; RS chỉ từ chối request đó.

## 3. Ai nhận biết token bị vô hiệu?

Các bên trong OAuth 2.0 có góc nhìn khác nhau:

| Thành phần | Thông tin thường biết | Nhiệm vụ khi token mất hiệu lực |
|---|---|---|
| **Authorization Server** | Bản ghi token/phiên, quyền cấp, trạng thái thu hồi, thời hạn và chính sách. | Ngừng công nhận token theo quy tắc; phản ánh trạng thái cho introspection. |
| **Resource Server** | Token được trình cho API, kết quả introspection hoặc bằng chứng xác minh tin cậy khác. | Từ chối token không hoạt động; tiếp tục kiểm tra scope, audience và quyền dữ liệu. |
| **Client** | Token đang giữ, thời hạn được thông báo và phản hồi từ AS/RS. | Ngừng dùng token bị từ chối; làm mới hoặc xin cấp lại theo luồng được phép. |
| **Resource Owner** | Có thể đăng xuất, yêu cầu thu hồi phiên hay thay đổi chấp thuận. | Khởi phát hành động quản lý quyền khi hệ thống hỗ trợ. |

Đặc biệt, **Client không thể khẳng định một opaque token còn active chỉ vì chuỗi vẫn tồn tại trong local storage**. Tương tự, **RS không được tin một JSON `{"active":true}` do Client tự gửi**: kết quả trạng thái phải đến từ AS hoặc từ cơ chế tin cậy được hệ thống thiết kế.

## 4. Phát hiện token vô hiệu bằng introspection

Theo **[RFC 7662](https://www.rfc-editor.org/rfc/rfc7662)**, RS có thể gửi token tới endpoint introspection do AS cung cấp. Endpoint này cần được bảo vệ để bên hỏi được xác thực/ủy quyền theo chính sách AS.

Ví dụ request minh họa (token và credentials đều là giá trị giả):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-cua-rs>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_7eL9q2R5pT4c8N1d&token_type_hint=access_token
~~~

- **`token`** là tham số bắt buộc; giá trị thực phải được mã hóa đúng chuẩn **form URL encoding**.
- **`token_type_hint`** là tham số tùy chọn, không phải kết quả xác minh.
- Thông tin xác thực introspection được RS/backend giữ kín và truyền qua **HTTPS/TLS**. Không cấp credential của RS cho SPA hoặc ứng dụng mobile công khai.
- AS nên kiểm soát metadata được tiết lộ theo bên hỏi, tránh biến introspection thành công cụ dò danh tính/token.

### Trước khi token bị vô hiệu

AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "user-42",
  "client_id": "orders-web",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

**Chỉ `active` là trường bắt buộc** của cấu trúc introspection; các trường `sub`, `scope`, `aud`, `exp` và `client_id` có thể có hoặc không tùy loại token và hợp đồng AS/RS. Giá trị thời gian `exp` dùng **Unix timestamp tính theo giây**. `active: true` không đồng nghĩa Client được làm mọi thao tác.

### Sau khi token bị vô hiệu

Nếu AS đã thu hồi token, token hết hạn, không tồn tại hoặc không thể được bên hỏi kiểm tra, phản hồi có thể là:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

**HTTP 200 ở đây chỉ nói rằng request introspection được xử lý**, không nói token còn sử dụng được. RS bắt buộc kiểm tra `active === true`; nếu `active: false`, phải từ chối token.

RFC 7662 cho phép AS tránh tiết lộ chi tiết của token không hoạt động. Vì thế:

- Không trông đợi phản hồi sẽ ghi rõ `revoked`, `expired` hay `unknown token`.
- Không hiển thị nguyên nhân nội bộ suy đoán cho Client.
- Nếu cần chẩn đoán, sử dụng nhật ký sự kiện ở AS và dữ liệu quan sát được **không chứa token thô**, phân biệt phần “AS thu hồi” và “RS đã từ chối”.

### Trường hợp introspection bị lỗi

Các trường hợp **AS trả 401/403 do credential RS sai**, **AS trả 5xx**, **mạng timeout** hoặc **body không có `active` đúng kiểu Boolean** đều có nghĩa **RS chưa có kết quả xác minh tin cậy**. Không được coi những lỗi này là phản hồi `active: false` hợp lệ, càng không được tự chuyển thành `active: true`.

## 5. Thu hồi token tại Authorization Server

**Token revocation** là thao tác yêu cầu AS làm token không còn hiệu lực trước khi hết hạn. Chuẩn **[RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)** mô tả một endpoint cho Client yêu cầu thu hồi token khi phù hợp.

Ví dụ:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded

token=opq_7eL9q2R5pT4c8N1d&token_type_hint=access_token
~~~

**Lưu ý:** Ví dụ giả định Client được AS cho phép dùng phương thức xác thực phù hợp; không phải public client nào cũng có client secret. `token_type_hint` là gợi ý cho AS, không phải mệnh lệnh tùy ý cho phép thu hồi mọi token.

AS có thể đánh dấu bản ghi token không còn hoạt động, vô hiệu hóa phiên liên quan hoặc xử lý tập token có liên hệ theo chính sách. Một điểm dễ hiểu sai: **RFC 7009 dùng phản hồi thành công HTTP 200 cả khi token gửi đến không hợp lệ**. Vì vậy Client không thể dùng HTTP 200 để chứng minh token vừa được thu hồi trước đó thực sự tồn tại, hoặc rằng mọi RS đã ngừng chấp nhận ngay tức thì.

### Những câu hỏi phải làm rõ khi thiết kế thu hồi

1. Thu hồi **một access token**, **một refresh token**, **cả phiên**, hay **toàn bộ phiên của người dùng**?
2. Nếu thu hồi refresh token, các access token đã cấp trước đó có bị thu hồi theo không?
3. Trạng thái thu hồi được cập nhật ở đâu và mất bao lâu để các AS replica hoặc vùng khác thấy?
4. RS kiểm tra lại trạng thái sau bao lâu và cache còn hiệu lực tối đa bao nhiêu giây?
5. Những request đã được RS cho phép trước thời điểm thu hồi được xử lý theo chính sách nào?

Những câu hỏi này là **quyết định kiến trúc**. Không thể suy ra toàn bộ chỉ từ việc token mang định dạng opaque.

### Hết hạn và thu hồi khác nhau thế nào?

Token sống 10 phút sẽ tự hết hạn theo chính sách đã cấp ngay cả khi không có lệnh thu hồi. Thu hồi cho phép vô hiệu hóa token **sớm hơn**, ví dụ khi mất thiết bị, lộ thông tin xác thực, ngừng quyền truy cập hoặc kết thúc phiên đáng ngờ.

Thu hồi một **refresh token** ngăn việc dùng token đó để xin access token mới. Tuy nhiên, **không được giả định** thao tác này tự làm mọi access token cũ mất hiệu lực tức thì. AS có thể có cơ chế liên kết/thu hồi dây chuyền, nhưng hệ thống phải kiểm tra hành vi cụ thể của AS và cách RS nhận biết nó.

## 6. Resource Server xử lý request dùng token vô hiệu

Một RS an toàn cần quyết định theo các lớp:

~~~mermaid
flowchart TD
    A["Request có Bearer token"] --> B{"Token hiện diện?"}
    B -->|"Không"| C["401 Unauthorized"]
    B -->|"Có"| D["Đọc introspection cache còn hạn<br/>hoặc hỏi AS tin cậy"]
    D --> E{"Có kết quả xác minh tin cậy?"}
    E -->|"Không, lỗi phụ thuộc"| F["503 hoặc lỗi phù hợp; không cấp quyền"]
    E -->|"Có"| G{"active là Boolean true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| I{"Đúng thời hạn và audience?"}
    I -->|"Không"| H
    I -->|"Có"| J{"Đủ scope cần thiết?"}
    J -->|"Không"| K["403 insufficient_scope"]
    J -->|"Có"| L{"Có quyền với dữ liệu cụ thể?"}
    L -->|"Không"| M["403 hoặc 404 theo chính sách"]
    L -->|"Có"| N["Thực thi request"]
~~~

Một kết quả `active: true` chỉ đưa request tới bước kiểm tra tiếp theo. RS vẫn phải kiểm tra:

- **Audience:** token được cấp cho đúng API; ví dụ `orders-api`, không phải `payments-api`.
- **Scope:** token có `orders:read` để đọc đơn hàng nhưng chưa chắc có `orders:write` để sửa.
- **Thời hạn:** nếu AS cung cấp `exp` hoặc `nbf`, thực thi chính sách về thời gian; không cho cache kéo token quá hạn.
- **Danh tính/chủ thể:** ánh xạ metadata tin cậy từ AS.
- **Phân quyền dữ liệu:** `user-42` không mặc nhiên được xem đơn hàng của `user-99`.

Nếu AS không trả một metadata cần thiết, RS phải dùng ràng buộc tin cậy được cấu hình trước hoặc từ chối request. **Không coi audience/scope không có trong phản hồi là “không giới hạn”.**

### Mã giả minh họa

~~~text
authorizeOrderRead(request):
    token = readBearerHeader(request)
    if token is missing:
        return 401 Unauthorized

    try:
        data = getApprovedLiveCacheEntry(token, currentRSContext)
        if data is missing:
            data = introspectWithTrustedAS(token)
            validateIntrospectionSchema(data)
            cacheAccordingToRevocationPolicy(token, currentRSContext, data)
    catch network_error or invalid_response or as_unavailable:
        return 503 Service Unavailable

    if data.active is not exactly true:
        return 401 InvalidToken

    if data.exp exists and now >= data.exp:
        return 401 InvalidToken

    if not trustedAudienceMatches(data, "orders-api"):
        return 401 InvalidToken

    if "orders:read" not in parseScope(data.scope):
        return 403 InsufficientScope

    if not canReadOrder(data.sub, request.orderId):
        return 403 Forbidden

    return processRequest()
~~~

Đây là **mã giả** để thể hiện các bước quyết định. Trong hệ thống thật cần triển khai chuẩn lỗi Bearer, xử lý clock skew, an toàn đồng thời, ngữ cảnh nhiều AS/tenant và kiểm tra quyền nghiệp vụ.

### Mã phản hồi HTTP cần phân biệt

Theo **[RFC 6750](https://www.rfc-editor.org/rfc/rfc6750)**:

| Tình huống | Phản hồi thường phù hợp | Ý nghĩa cho Client |
|---|---|---|
| Thiếu Bearer token ở tài nguyên cần xác thực | **401 Unauthorized** với `WWW-Authenticate: Bearer` phù hợp. | Cần có access token hợp lệ. |
| Token không còn được chấp nhận | **401**, thường kèm `error="invalid_token"` khi thích hợp. | Ngừng dùng token đó; có thể tiến hành xin token khác. |
| Token active nhưng thiếu scope | **403**, có thể kèm `error="insufficient_scope"`. | Cần quyền phù hợp; lặp lại với cùng token không giải quyết được. |
| Đã xác thực nhưng không có quyền đối với đối tượng | **403** hoặc **404** theo chính sách che giấu tài nguyên. | Không được tự động thử lại để vượt phân quyền. |
| RS không liên lạc được AS/introspection lỗi | Có thể **503 Service Unavailable**. | Lỗi dịch vụ phụ thuộc; không khẳng định token đã bị thu hồi. |

Ví dụ phản hồi cho một token không còn hiệu lực:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Không đưa chuỗi access token hoặc thông tin nội bộ nhạy cảm vào `error_description`, log hoặc thông điệp trả về.

## 7. Client nên làm gì khi token bị từ chối?

Từ góc nhìn Client, một lỗi 401 chưa chứng minh token “bị thu hồi” cụ thể; có thể là token hết hạn, sai hoặc một trạng thái không hợp lệ khác. Client phải xử lý theo ngữ nghĩa của lỗi và quy trình OAuth mà ứng dụng được phép dùng.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Resource Server
    participant AS as Authorization Server
    C->>RS: GET /orders/123 (token cũ)
    RS-->>C: 401 invalid_token
    alt Có refresh token hợp lệ và chính sách cho phép
        C->>AS: Xin access token mới theo grant refresh_token
        AS-->>C: Token mới hoặc lỗi từ chối refresh
        opt Xin token mới thành công
            C->>RS: Thử lại request an toàn bằng token mới
            RS-->>C: 200 hoặc lỗi phân quyền thích hợp
        end
    else Không thể refresh
        C->>C: Xóa trạng thái token đã mất hiệu lực
        C->>C: Yêu cầu đăng nhập/ủy quyền lại khi cần
    end
~~~

Quy tắc xử lý:

1. **Dừng tái sử dụng token bị từ chối** sau khi đã xác nhận request đang gửi đúng API và cơ chế Bearer.
2. **Chỉ refresh nếu được phép** và đang có refresh token hợp lệ; không phải mọi Client hoặc OAuth grant đều có refresh token.
3. Khi nhận token mới, lưu và bảo vệ theo thiết kế ứng dụng; nếu AS dùng **refresh token rotation**, thay refresh token cũ bằng giá trị mới.
4. **Giới hạn retry** để tránh vòng lặp 401 → refresh → 401 hoặc nhiều request đồng thời làm refresh lặp không kiểm soát.
5. Nếu refresh thất bại hoặc phiên bị vô hiệu hóa, yêu cầu người dùng ủy quyền lại theo cách phù hợp hoặc thông báo không còn quyền.
6. Với **403 insufficient_scope**, không tự giả định làm mới sẽ tạo quyền cao hơn; phải có quy trình xin quyền bổ sung được phép.
7. Với **503/timeout**, phân biệt lỗi phụ thuộc với lỗi credential; retry có backoff và tránh phát lại thao tác ghi có tác dụng phụ nếu không có bảo đảm idempotency.

**Đăng xuất trên Client** nên xóa trạng thái/token local và thực hiện thu hồi/đăng xuất tại AS theo thiết kế. Xóa cookie hoặc xóa local storage **không thể xóa những bản sao token đã bị lộ**; cần vô hiệu hóa từ phía AS và để RS thực thi trạng thái đó.

## 8. Vì sao token bị thu hồi vẫn có thể dùng được một thời gian?

Một ưu điểm của opaque token cùng introspection là AS có thể thay đổi trạng thái tập trung và phản hồi `active: false` khi RS tra cứu lại. Tuy nhiên **thu hồi tại AS** và **RS nhận biết thu hồi** là hai mốc khác nhau.

### Ví dụ có cache

Giả sử access token còn hạn đến **10:10:00**:

| Thời điểm | Diễn biến | Điều RS có thể thấy |
|---|---|---|
| 10:02:00 | RS introspect; AS trả `active: true`. RS cache trong 30 giây. | Token active theo kết quả còn hạn. |
| 10:02:03 | AS thu hồi token do mất thiết bị. | AS biết token không còn hoạt động. |
| 10:02:05 | Client/kẻ giữ token gọi lại RS. | RS **có thể** vẫn dùng cache `active: true`. |
| 10:02:30 | Cache ở RS hết hạn; RS introspect lại. | Nhận `active: false` nếu AS đã đồng bộ trạng thái. |
| Sau 10:02:30 | Request tiếp theo tới RS đó. | RS từ chối token. |

Trong trường hợp trên, token có thể được chấp nhận thêm **gần 27 giây** sau khi thu hồi, dù AS đã thay đổi trạng thái đúng lúc. Nhiều RS instance có thể có các thời điểm cache khác nhau, nên cần xét trường hợp chậm nhất.

### Quy tắc giới hạn cache

Khi AS trả thời điểm hết hạn `exp` tin cậy:

~~~text
remaining = max(0, exp - now)
cacheTTL = min(maxCacheTTLByPolicy, remaining)
~~~

- `exp` và `now` phải cùng đơn vị (thường là giây Unix timestamp).
- **Không cache `active: true` qua thời điểm token hết hạn**.
- Nếu không có `exp`, dùng TTL hữu hạn theo hợp đồng tin cậy với AS; không mặc định token còn hiệu lực vô hạn.
- Chọn TTL theo **thời hạn nhận biết thu hồi mà nghiệp vụ chấp nhận**, không chỉ theo mục tiêu giảm tải.
- Chỉ cache kết quả khi đúng ngữ cảnh AS, Resource Server, tenant và quyền introspection; kết quả trả về có thể khác nhau giữa các bên hỏi.
- Không để giá trị token thô xuất hiện trong log, metrics hay khóa cache có thể bị quan sát công khai.

Ví dụ, nếu nghiệp vụ yêu cầu “khóa token bị đánh cắp ở tất cả API trong tối đa 10 giây”, cache `active: true` trong 60 giây **không phù hợp**. Nhưng đặt cache 5 giây cũng **chưa bảo đảm** đạt mục tiêu nếu AS có độ trễ đồng bộ nhiều vùng 8 giây, hoặc RS tự phục vụ kết quả cache quá hạn khi mạng lỗi.

### Tình huống AS không khả dụng

Introspection làm RS phụ thuộc vào AS hoặc mạng kết nối. Khi không thể kiểm tra token:

- **Không suy đoán `active: true`** vì token có hình thức quen thuộc hoặc đã từng được chấp nhận.
- Áp dụng **fail closed** khi không có kết quả còn hạn/tin cậy; có thể trả lỗi phụ thuộc như 503.
- Dùng timeout hữu hạn, giới hạn retry, backoff, connection pooling, circuit breaker và giám sát.
- Nếu nghiệp vụ chọn dùng cache quá hạn khi AS lỗi, phải đánh giá rõ **rủi ro chấp nhận token đã thu hồi**, giới hạn thời gian và phạm vi áp dụng; không coi đây là mặc định an toàn.
- Khi nhiều vùng và gateway có cache riêng, cần đo **độ trễ nhận biết thu hồi trên toàn bộ đường đi request**.

## 9. Opaque token và JWT khác nhau khi bị vô hiệu

| Tiêu chí | Opaque token + introspection | JWT có chữ ký + xác minh cục bộ |
|---|---|---|
| RS biết token bị thu hồi qua đâu? | Kết quả `active: false` từ AS khi truy vấn lại. | Không biết chỉ từ chữ ký và claim đã ký; cần cơ chế trạng thái bổ sung. |
| Hết hạn tự nhiên | AS/RS dựa trên chính sách thời hạn; RS không dùng cache quá `exp` nếu có. | RS kiểm tra claim `exp` và chính sách thời gian. |
| Thu hồi nhanh | Có thể phản ánh sớm nếu AS cập nhật và RS tra cứu kịp. | Cần denylist, session state/version, introspection, sự kiện thu hồi hoặc access token sống ngắn. |
| Phụ thuộc dịch vụ online | Thường có nếu RS introspect mỗi request; cache giảm tần suất. | Có thể xác minh ngoại tuyến với khóa/cấu hình tin cậy còn hợp lệ. |
| Rủi ro cache | Cache `active: true` có thể kéo dài cửa sổ sử dụng sau thu hồi. | Cache denylist, phiên hoặc JWKS cũng có thể tạo độ trễ cập nhật. |

**JWT không phải “không thể thu hồi”**. RS có thể kiểm tra denylist theo `jti`, phiên đang hoạt động, phiên bản quyền hoặc dùng introspection cho JWT nếu AS hỗ trợ. Bù lại, mỗi lần cần trạng thái mới, hệ thống phải giải quyết độ trễ, khả năng chịu lỗi và đồng bộ tương tự opaque token.

Ngược lại, **opaque token không đảm bảo thu hồi tức thời** nếu RS đã cache kết quả cũ. Vì vậy chỉ nên đánh giá khả năng vô hiệu hóa dựa trên **thời gian từ khi AS ra quyết định tới khi mọi RS từ chối**, chứ không chỉ dựa trên định dạng token.

## 10. Sự cố thực tế: vô hiệu hóa token khi người dùng mất thiết bị

Giả sử người dùng **user-42** làm mất điện thoại. Ứng dụng trên điện thoại có opaque access token `orders:read` dành cho `orders-api` và một refresh token.

**Yêu cầu:** Sau khi người dùng báo mất máy, hệ thống phải chặn việc xin access token mới, đồng thời dừng chấp nhận access token cũ trong giới hạn thời gian được công bố.

Các bước xử lý tham khảo:

1. **Nhận diện phiên:** Hệ thống xác định phiên của thiết bị theo cơ chế tài khoản/AS, tránh thu hồi nhầm phiên khác nếu người dùng chỉ muốn chặn một thiết bị.
2. **Ngăn cấp mới:** AS thu hồi refresh token gắn với phiên. Nếu cơ chế refresh token rotation đang áp dụng, xử lý cả chuỗi/token liên quan theo chính sách AS.
3. **Vô hiệu hóa access token đã cấp:** AS đánh dấu token hoặc toàn bộ phiên không hoạt động theo chính sách; xác định cách introspection phản ánh thay đổi.
4. **Đồng bộ trạng thái:** Kiểm tra các AS replica, gateway và RS; làm rõ TTL cache, sự kiện thu hồi và đường đi request qua nhiều vùng.
5. **RS từ chối đúng:** API nhận token cũ qua Bearer, introspect lại khi cache hết hạn, nhận `active: false` và trả 401; không cho qua nếu AS lỗi và không có kết quả còn hạn.
6. **Theo dõi:** Đo từ mốc chấp nhận yêu cầu thu hồi đến mốc mọi RS ngừng chấp nhận token. Kiểm thử trên các node và thời điểm cache khác nhau.
7. **Bảo vệ lâu dài:** Giảm thời gian sống token, giới hạn audience/scope, không ghi token vào log, cân nhắc sender-constrained token như DPoP/mTLS nếu phù hợp với kiến trúc.

### Một số tình huống cần kiểm thử

| Kiểm thử | Hành vi kỳ vọng |
|---|---|
| Token chưa bị thu hồi, đúng audience/scope và quyền dữ liệu | RS cho phép. |
| Token vừa bị AS thu hồi, RS không có cache | RS introspect và từ chối. |
| Token vừa bị thu hồi nhưng RS đang có cache `active: true` | Hành vi nằm trong cửa sổ TTL đã công bố; sau khi hết hạn cache phải từ chối. |
| Token hết hạn trước khi TTL cache kết thúc | RS từ chối, không dùng cache kéo dài token. |
| AS trả `active: false` với HTTP 200 | RS trả lỗi token không hợp lệ, không coi HTTP 200 là quyền truy cập. |
| AS trả lỗi 401 vì credentials RS sai | RS báo lỗi xác minh/phụ thuộc; cảnh báo cấu hình; không cho qua. |
| AS timeout và cache đã hết hạn | RS từ chối xử lý request được bảo vệ theo chính sách lỗi. |
| Token active nhưng sai audience | RS từ chối request; không tự gán nguyên nhân “đã thu hồi”. |
| Token active, thiếu scope hoặc không có quyền trên đơn hàng | RS trả lỗi phân quyền phù hợp, không tự sửa quyền. |
| Thu hồi refresh token nhưng access token đã phát hành còn active | Xác nhận đây là chính sách AS hiện tại hay lỗi thiết kế theo yêu cầu sản phẩm. |
| Hai RS instance có thời điểm cache khác nhau | Độ trễ thu hồi toàn hệ thống phải đo ở instance chậm nhất. |

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hiểu đúng |
|---|---|
| “`active: false` luôn nghĩa là token bị thu hồi.” | Có thể do hết hạn, không tồn tại, không được phép introspect hoặc nguyên nhân khác. |
| “`active: true` là request chắc chắn được phép.” | RS còn kiểm tra audience, scope, thời hạn và quyền nghiệp vụ. |
| “HTTP 200 từ introspection là token hợp lệ.” | Phải đọc Boolean `active`; `active: false` thường đi cùng HTTP 200. |
| “HTTP 200 từ revocation nghĩa là mọi RS đã chặn token.” | Còn phụ thuộc cập nhật trạng thái, phân tán hệ thống và cache. |
| “Xóa token khỏi Client là đã vô hiệu hóa ở AS.” | Xóa local không làm bản sao bị đánh cắp tự mất hiệu lực. |
| “Thu hồi refresh token làm access token cũ chết ngay.” | Chỉ đúng nếu AS và RS có cơ chế tương ứng; không mặc định. |
| “JWT không thể thu hồi trước hạn.” | Có thể bổ sung trạng thái thu hồi hoặc dùng thời hạn ngắn. |
| “AS gặp lỗi thì cho token cũ qua để tránh downtime.” | Không có xác minh tin cậy thì mặc định xử lý fail closed; ngoại lệ cache phải được đánh giá rủi ro riêng. |
| “Sai scope tức là token bị thu hồi.” | Token có thể active nhưng request thiếu quyền; lỗi phân quyền khác lỗi hiệu lực. |

## 12. Câu hỏi tự kiểm tra

1. Hãy phân biệt token **hết hạn**, token **bị thu hồi** và token **thiếu scope** bằng một ví dụ cho mỗi trường hợp.
2. AS trả `HTTP 200` với body `{"active":false}`. Resource Server có được gọi API tiếp không? Vì sao?
3. AS trả `active: true`, audience `orders-api`, scope `orders:read`. Người dùng gọi `DELETE /orders/123`. RS cần kiểm tra điều gì?
4. Một RS cache kết quả `active: true` lúc 10:00:00 trong 45 giây. AS thu hồi token lúc 10:00:10. Trong điều kiện lý tưởng, RS này có thể chấp nhận token cũ thêm tối đa bao lâu?
5. Vì sao một Client nhận HTTP 401 không nên chạy vòng lặp làm mới token không giới hạn?
6. Một hệ thống chỉ thu hồi refresh token khi người dùng mất thiết bị. Nếu access token cũ sống 20 phút, rủi ro nào vẫn tồn tại?
7. Khi introspection endpoint timeout, tại sao nên phân biệt **không xác minh được** với **token đã hết hiệu lực**?
8. JWT được RS xác minh chữ ký cục bộ còn hạn 8 phút. AS vừa đánh dấu phiên bị thu hồi. RS cần thêm cơ chế gì để từ chối JWT trước `exp`?
9. Muốn cam kết “token bị thu hồi được chặn trên mọi API trong vòng 5 giây”, cần đo và giới hạn những nguồn độ trễ nào?

**Ghi nhớ:** “Token bị vô hiệu” cần được hiểu theo **trạng thái hiệu lực do AS quản lý** và **quyết định cấp quyền của RS**. Với opaque access token, introspection giúp RS biết token còn hoạt động hay không; **`active: false` phải dẫn tới từ chối**. Để vô hiệu hóa token đáng tin cậy trên toàn hệ thống, cần đồng thời kiểm soát **thu hồi ở AS, cache tại RS, thời hạn token, đồng bộ trạng thái, scope/audience, quyền nghiệp vụ và hành vi khi introspection lỗi**.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
