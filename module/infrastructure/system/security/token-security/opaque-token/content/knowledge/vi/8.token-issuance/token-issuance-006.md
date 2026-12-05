# Scope do server cấp

## 1. Scope do server cấp nghĩa là gì?

Trong OAuth 2.0, **scope** biểu thị phạm vi quyền truy cập mà một access token được cấp để sử dụng tại Resource Server (RS). Ví dụ, `orders.read` cho phép yêu cầu một nhóm thao tác đọc đơn hàng, còn `orders.write` có thể được thiết kế để cho phép thao tác ghi đơn hàng. Ý nghĩa cụ thể của từng scope do hệ thống và Resource Server công bố, không được suy ra chỉ từ tên chuỗi.

**Scope do server cấp** (*granted scope*) là tập scope mà **Authorization Server (AS)** thực sự chấp thuận khi phát hành access token. Nó có thể khác **scope client yêu cầu** (*requested scope*).

Ví dụ:

~~~text
Client yêu cầu:          orders.read orders.write
Client được đăng ký:     orders.read orders.write
Người dùng chỉ đồng ý:   orders.read
Chính sách AS cho phép:  orders.read

Access token được cấp:  orders.read
~~~

Client **không thể tự quyết định scope** bằng cách thêm `orders.write` vào HTTP request. AS kiểm tra grant, client, người dùng nếu có, tài nguyên đích và chính sách rồi mới cấp token. Với **opaque access token**, scope được cấp thường nằm trong trạng thái mà AS quản lý, **không phải claim mà Resource Server có thể đọc trực tiếp từ chuỗi token**.

Điểm quan trọng của **RFC 6749 §3.3**:

- AS **có thể bỏ qua toàn bộ hoặc một phần** scope client yêu cầu theo chính sách AS hoặc chỉ dẫn của resource owner.
- Nếu scope của access token được phát hành **khác** scope đã yêu cầu, AS **phải** thông báo scope thực tế bằng tham số `scope` trong token response.
- Nếu client **không gửi `scope`**, AS phải sử dụng scope mặc định đã định nghĩa trước hoặc từ chối yêu cầu với lỗi `invalid_scope`.
- Các giá trị scope **phân biệt chữ hoa, chữ thường**; chuỗi các scope thường được phân cách bằng **dấu cách**.

Quy tắc thực tế: **client yêu cầu, Authorization Server quyết định, Resource Server thực thi**. Được cấp scope hợp lệ cũng chưa đủ để truy cập mọi bản ghi dữ liệu: RS phải kiểm tra quyền nghiệp vụ trên từng đối tượng.

Bài học thuộc chương **Token issuance** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trọng tâm là quá trình AS tính và lưu scope được cấp khi phát hành opaque token, cũng như ảnh hưởng đến introspection, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi.

## 2. Phân biệt requested scope, granted scope và required scope

Ba tập quyền xuất hiện ở những bước khác nhau:

| Khái niệm | Ai xác định? | Ý nghĩa | Ví dụ |
| --- | --- | --- | --- |
| **Requested scope** | Client | Những quyền client muốn xin trong một grant | `orders.read orders.write` |
| **Granted scope** | Authorization Server | Quyền thực sự được AS cấp cho token, sau khi áp dụng chính sách | `orders.read` |
| **Required scope** | Resource Server | Quyền một endpoint cần để thực hiện thao tác | `orders.write` cho `POST /orders` |

Giả sử AS cấp token với `scope="orders.read"`. Token này có thể vượt qua kiểm tra scope ở `GET /orders/123` nếu endpoint cần `orders.read`, nhưng **không đủ quyền** để qua kiểm tra `orders.write` ở `POST /orders`.

Hai nguyên tắc:

1. Không có chuyện **client yêu cầu là được cấp**. Danh sách scope client truyền lên là dữ liệu chưa đáng tin cậy.
2. Không có chuyện **token được cấp scope là có toàn quyền trên dữ liệu**. Scope thường mô tả khả năng chung; ví dụ người dùng A có `orders.read` vẫn không được đọc đơn hàng riêng của người dùng B nếu chính sách dữ liệu cấm.

Scope khác với các thông tin sau:

- **Audience (`aud`):** token được phát hành hướng đến RS nào. `orders.read` không làm token có quyền sử dụng tại mọi API có tên endpoint tương tự.
- **Client ID:** xác định ứng dụng; `client_id=orders-web` không chứng minh request có quyền `orders.read`.
- **Role/permission nghiệp vụ:** ví dụ `ORDER_OWNER` hoặc ACL trên đơn hàng. Vai trò có thể ảnh hưởng việc AS cấp scope, nhưng các quyền chi tiết thường vẫn được RS tính theo tài nguyên thực tế.
- **Authentication:** bằng chứng người gọi được xác thực. Scope là một thành phần phân quyền của token, không thay cho việc xác thực client/người dùng.

## 3. Authorization Server tính granted scope từ đâu?

AS cần xác định tập scope được cấp theo **chính sách đáng tin cậy**. Có thể hình dung nhiều giới hạn được áp dụng cùng lúc:

| Nguồn giới hạn | Câu hỏi AS phải giải quyết | Ví dụ |
| --- | --- | --- |
| **Scope client yêu cầu** | Client muốn xin những quyền nào? | `orders.read orders.write` |
| **Client Registry** | Client này được đăng ký sử dụng các scope/grant nào? | `orders-web` chỉ được xin quyền xem và sửa đơn |
| **Grant type** | Với grant hiện tại, những quyền nào có thể được cấp? | `client_credentials` không tự cấp quyền thay người dùng |
| **Resource owner / consent** | Người dùng có đồng ý với quyền được yêu cầu hay không, khi grant cần consent? | Chỉ đồng ý quyền xem đơn |
| **Chính sách tổ chức** | Có giới hạn theo vai trò, tenant, quy tắc an toàn, thời điểm hoặc mức tin cậy không? | Tài khoản chỉ có quyền đọc |
| **Resource/audience** | Scope có hợp lệ cho API đích này không? | `orders.read` dành cho Orders API |
| **Quyền đã cấp trước đó** | Với refresh token, quyền được xin lại có nằm trong grant ban đầu không? | Không được bổ sung `orders.write` qua refresh nếu grant chỉ có `orders.read` |

Với các scope đơn giản, có thể mô hình hóa **tập ứng viên** bằng phép giao:

~~~text
candidate_scopes =
    requested_scopes
    INTERSECT client_allowed_scopes
    INTERSECT grant_allowed_scopes
    INTERSECT owner_approved_scopes
    INTERSECT resource_allowed_scopes
    INTERSECT policy_allowed_scopes
~~~

Đây chỉ là **mô hình tư duy**, không phải thuật toán bắt buộc của OAuth 2.0. Các hệ thống thật có thể có scope phụ thuộc lẫn nhau, policy cần từ chối toàn bộ request, scope mặc định, phân cấp quyền hoặc token exchange. AS phải xây dựng quy tắc nhất quán: nếu không thể cấp một tổ hợp scope an toàn, **từ chối yêu cầu** có thể đúng hơn tự động cắt bớt.

### Ví dụ chính sách cho hai ứng dụng

Giả sử hệ thống có:

- `orders-web`: ứng dụng người dùng, dùng Authorization Code + PKCE; được phép xin `orders.read` và `orders.write`.
- `report-worker`: backend dùng Client Credentials; chỉ được xin `reports.read`.
- Orders API có audience `https://api.example.com/orders`.
- Reports API có audience `https://api.example.com/reports`.

Client `orders-web` yêu cầu `orders.read orders.write`, nhưng người dùng chỉ đồng ý đọc: AS có thể cấp `orders.read` và công bố scope thực tế trong token response. Ngược lại, nếu `report-worker` xin `orders.write`, AS không được chấp nhận chỉ vì caller xác thực client thành công; đó là quyền nằm ngoài đăng ký/grant/resource của dịch vụ.

Với resource có yêu cầu mạnh, AS có thể từ chối các yêu cầu chứa scope ngoài chính sách thay vì cấp một tập con. Quyết định **partial grant hay reject** cần được tài liệu hóa và nhất quán giữa AS, client và RS.

## 4. Luồng phát hành opaque token với scope do AS quyết định

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant R as Client Registry / Policy / Consent
    participant ST as Token Store
    participant RS as Resource Server
    C->>AS: Yêu cầu grant + requested scope + resource
    AS->>R: Kiểm tra client, grant, consent, scope và audience
    R-->>AS: Granted scope + resource hợp lệ
    AS->>AS: Sinh opaque token bằng CSPRNG
    AS->>ST: Lưu grant, client, scope, audience, exp, trạng thái
    AS-->>C: access_token + expires_in + scope thực tế nếu khác
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: Introspection token + xác thực RS
    AS->>ST: Tra trạng thái token và quyền đã cấp
    AS-->>RS: active + scope được cấp + aud + exp ...
    RS->>RS: Kiểm tra audience, required scope, quyền nghiệp vụ
    RS-->>C: Trả kết quả hoặc từ chối
~~~

Đường giao tiếp chia thành hai phần:

1. **Issuance:** AS quyết định quyền nào **được đưa vào bản ghi token** trước khi phát hành.
2. **Enforcement:** RS chỉ dựa vào **quyền đã được xác minh** qua introspection hoặc cơ chế tin cậy khác. RS không dùng scope client tự khai báo để cấp quyền.

Một token có thể sống trong thời gian ngắn, nhưng scope được cấp thường gắn với token tại thời điểm phát hành. Thay đổi quyền sau đó cần được phản ánh bằng chính sách trạng thái/thu hồi, token mới hoặc cơ chế kiểm soát động được thiết kế rõ.

## 5. Authorization Code + PKCE: requested scope xuất hiện ở đâu?

Trong Authorization Code grant, client nêu scope ở **authorization request**. Với ứng dụng public, client dùng PKCE để bảo vệ quá trình đổi code.

Ví dụ URL được ngắt dòng cho dễ đọc (HTTP thực tế dùng một URL liên tục):

~~~http
GET /oauth2/authorize?response_type=code
  &client_id=orders-web
  &redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback
  &scope=orders.read%20orders.write
  &state=<random-state>
  &code_challenge=<s256-code-challenge>
  &code_challenge_method=S256 HTTP/1.1
Host: auth.example.com
~~~

AS kiểm tra client đã đăng ký, `redirect_uri`, grant, PKCE, scope và quyền của người dùng. Nếu người dùng chỉ chấp thuận `orders.read`, AS có thể gắn grant và authorization code với quyền hẹp hơn.

Client nhận **authorization code**, sau đó đổi code:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=<one-time-authorization-code>&
client_id=orders-web&
redirect_uri=https%3A%2F%2Fshop.example.com%2Fcallback&
code_verifier=<original-code-verifier>
~~~

Phản hồi minh họa khi AS đã **giảm scope** so với yêu cầu:

~~~json
{
  "access_token": "ot_AQ7v...random-reference",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
~~~

Do scope đã cấp **khác** yêu cầu `orders.read orders.write`, RFC 6749 yêu cầu AS **trả trường `scope` để client biết quyền thực tế**. Nếu scope cấp đúng yêu cầu, `scope` trong token response có thể được bỏ qua theo quy tắc RFC 6749.

Đây là ví dụ public client, không có client secret trong token request. Với confidential client, AS còn xác thực client bằng phương thức đã đăng ký; PKCE không thay thế client authentication khi nó được yêu cầu.

**Không thêm `scope=orders.write` vào request đổi code** để nâng quyền. Scope của authorization code đã được ràng buộc ở bước ủy quyền; request đổi code phải giữ đúng ràng buộc code/client/redirect URI/PKCE.

### Trường hợp người dùng từ chối quyền

Nếu người dùng không chấp thuận các quyền cần thiết, AS có thể từ chối yêu cầu ủy quyền theo giao thức và chính sách. Khi client yêu cầu hai scope và một scope bị từ chối, AS cũng có thể **cấp tập con** nếu chính sách cho phép. Client phải xử lý cả hai kết quả; không mặc định hiển thị tính năng ghi khi chỉ được cấp quyền đọc.

## 6. Client Credentials: scope do AS cấp cho dịch vụ

Với `client_credentials`, client thường là một backend hoặc dịch vụ tự hoạt động; không có bước người dùng đồng ý trực tiếp trong mỗi request. AS xác thực **confidential client** và áp dụng giới hạn quyền được đăng ký cho dịch vụ.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <registered-confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=reports.read
~~~

AS kiểm tra:

1. Client credential hợp lệ và client đang active.
2. Client được dùng grant `client_credentials`.
3. Scope `reports.read` nằm trong những quyền client được cấp phép.
4. Resource/audience mong muốn là Reports API nếu được quy định.
5. Thời hạn và các điều kiện chính sách khác đạt yêu cầu.

Phản hồi có thể là:

~~~json
{
  "access_token": "ot_f7P2...random-reference",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "reports.read"
}
~~~

**Không suy luận `client_credentials` có chủ thể người dùng cuối.** RS có thể nhận metadata `client_id=report-worker` và ánh xạ thành service principal. Việc service đã được xác thực không cho phép AS tự cấp mọi scope.

Trường hợp client gửi `scope=reports.read orders.write` dù chỉ được phép `reports.read`: AS có thể cấp phạm vi hẹp hơn nếu chính sách cho phép và phải thông báo scope được cấp, hoặc trả lỗi `invalid_scope` nếu yêu cầu bị từ chối.

## 7. Scope trong token response, Token Store và introspection

Một lỗi triển khai thường gặp là **client nhận một scope nhưng Token Store hoặc introspection lại biểu diễn quyền khác**. AS phải bảo đảm các lớp thống nhất về tập quyền thực sự đã cấp.

### 7.1. Token response

Trong OAuth 2.0, `scope` là chuỗi các giá trị scope **phân cách bằng dấu cách**:

~~~json
{
  "access_token": "ot_example",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders.read orders.history"
}
~~~

Ví dụ này không có nghĩa API phải hỗ trợ hai scope đó. Tên scope là hợp đồng triển khai. Thứ tự trong chuỗi không nên bị dùng làm thông tin cấp quyền; so sánh theo **tập scope**, không so khớp substring. Ví dụ `orders.read` không được tính là có trong `orders.read_all`.

### 7.2. Token Store của opaque reference token

Với kiểu opaque reference token, AS có thể tạo handle ngẫu nhiên và chỉ lưu bản ghi quyền liên kết:

~~~text
raw_token   = BASE64URL(CSPRNG(32 bytes))
token_index = HMAC_SHA256(as_lookup_key, raw_token)

TokenStore[token_index] = {
    client_id: "orders-web",
    subject_id: "user-42",
    grant_id: "grant-55",
    scopes: ["orders.read"],
    audiences: ["https://api.example.com/orders"],
    issued_at: t0,
    expires_at: t0 + 900 seconds,
    revoked_at: null
}
~~~

Đây là **mô hình dữ liệu minh họa**, không phải cấu trúc chuẩn bắt buộc. HMAC của handle có thể làm chỉ mục tránh lưu plaintext Bearer token, nhưng cần bảo vệ khóa HMAC và kho trạng thái. Các scope trong bản ghi là quyền **đã được cấp**; không lưu nguyên requested scope như thể nó đã được phê duyệt.

### 7.3. Introspection response

Khi RS cần xác minh opaque token, RS thường gọi endpoint theo RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

AS xác thực và **phân quyền** caller introspection, kiểm tra token đang hoạt động rồi trả metadata phù hợp:

~~~json
{
  "active": true,
  "client_id": "orders-web",
  "sub": "user-42",
  "scope": "orders.read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893456000
}
~~~

`active` là trường Boolean trung tâm của RFC 7662; những trường khác, gồm `scope` và `aud`, **không bắt buộc trong mọi phản hồi**. Nếu RS cần scope/audience để cấp quyền, AS và RS phải thống nhất chúng là dữ liệu **bắt buộc của hợp đồng tích hợp**; RS không được suy đoán quyền khi trường cần thiết bị thiếu.

Nếu token bị thu hồi, hết hạn hoặc AS không được phép tiết lộ trạng thái cho caller, phản hồi tối thiểu có thể là:

~~~json
{"active": false}
~~~

HTTP 200 cùng `active:false` **không phải** token hợp lệ. Lỗi timeout, lỗi mạng, TLS hoặc HTTP 5xx là **thất bại xác minh**, không được biến thành `active:true`.

## 8. Scope và audience phải được quyết định cùng nhau

**Scope** trả lời “được phép làm gì?”; **audience** trả lời “token được cấp cho API nào?”. Chỉ kiểm tra scope mà bỏ qua audience có thể dẫn tới một API nhận token được phát cho API khác.

Ví dụ:

| Token | Granted scope | Audience | RS được hướng tới |
| --- | --- | --- | --- |
| A | `orders.read` | `https://api.example.com/orders` | Orders API |
| B | `billing.read` | `https://api.example.com/billing` | Billing API |
| C | `orders.read billing.read` | Cần có ràng buộc audience/resource rõ ràng với những API liên quan | Phụ thuộc chính sách AS/RS |

Ngay cả khi hai API tình cờ dùng cùng chuỗi scope `read`, token dành cho API A **không được** tự động sử dụng tại API B. RS phải kiểm tra audience/issuer theo hợp đồng token. Nếu AS cho phép token nhiều audience, cần cân nhắc mức chia sẻ dữ liệu, khả năng chuyển token và các quyền chéo trước khi cấp.

**RFC 8707 — Resource Indicators for OAuth 2.0** định nghĩa tham số `resource` để client chỉ định tài nguyên đích nếu AS hỗ trợ. Ví dụ request có thể chứa:

~~~text
resource=https://api.example.com/orders
scope=orders.read
~~~

AS xác minh client được phép dùng resource đó và cấp token gắn audience tương ứng. `resource` là một yêu cầu cần kiểm tra, không phải mệnh lệnh bắt AS cấp quyền tới một URL tùy ý.

Đối với opaque token, RS thường không đọc được audience từ chuỗi, nên introspection phải cung cấp audience hoặc có cơ chế ràng buộc được cấu hình rõ. **AS cấp token có scope đúng nhưng audience sai vẫn là lỗi bảo mật quan trọng.**

## 9. Scope mặc định, yêu cầu không hợp lệ và partial grant

AS cần công bố cách xử lý các tình huống:

| Input | Quyết định hợp lệ của AS | Client cần làm gì? |
| --- | --- | --- |
| Yêu cầu `orders.read`, được phép đúng quyền đó | Cấp `orders.read` | Dùng token cho chức năng đọc |
| Yêu cầu `orders.read orders.write`, chỉ được phép đọc | Cấp `orders.read` nếu chính sách cho partial grant, **kèm `scope` trong response** | Không mở chức năng ghi |
| Yêu cầu ngoài chính sách và AS không partial grant | Trả lỗi `invalid_scope` theo ngữ cảnh | Điều chỉnh yêu cầu hoặc xử lý thiếu quyền |
| Không gửi `scope` | Dùng **scope mặc định định nghĩa trước** hoặc lỗi `invalid_scope` | Không suy đoán mặc định là toàn quyền |
| Gửi `orders.Read` thay vì `orders.read` | Được xem là tên khác do scope phân biệt hoa/thường | Sử dụng đúng tên scope đã công bố |
| Gửi nhiều scope trùng, cách phân tách bất thường | AS chuẩn hóa theo quy tắc đầu vào hoặc từ chối; không tạo quyền tăng thêm | Sửa request để đúng cú pháp |
| Scope được cấp nhưng không dành cho audience yêu cầu | AS từ chối hoặc giới hạn theo chính sách resource | Không sử dụng token tại API khác |

Ví dụ lỗi `invalid_scope` từ token endpoint:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{"error":"invalid_scope"}
~~~

Khi lỗi scope xảy ra trong **authorization request** qua trình duyệt, phương thức trả lỗi có thể khác token endpoint và phải tuân quy tắc redirect/response của OAuth 2.0. Không tự thêm quyền chỉ vì muốn giữ trải nghiệm người dùng.

**Partial grant cần hợp đồng rõ ràng.** Nếu thao tác nghiệp vụ cần đồng thời `orders.read` và `orders.write`, client không được cố chạy thao tác đó chỉ với quyền đọc. Trải nghiệm có thể yêu cầu người dùng xin lại quyền hoặc giải thích chức năng hiện không khả dụng.

## 10. Client phải đọc granted scope, không dựa vào requested scope

Sau token response, client cần xây dựng hành vi từ **quyền thực tế đã được cấp**, áp dụng đúng quy tắc OAuth về sự hiện diện của trường `scope`.

Mã giả:

~~~text
response = exchange_grant_for_token(...)
if response is OAuth error:
    handle_token_error(response)
else:
    if "scope" in response:
        granted_scope = parse_space_delimited_scope(response.scope)
    else:
        # Khi AS tuân RFC 6749 và không trả scope vì scope không đổi:
        granted_scope = requested_scope_or_default_per_grant_contract()

    store_access_token_securely(response.access_token)
    enable_feature("view_orders") only if "orders.read" in granted_scope
    enable_feature("edit_orders") only if "orders.write" in granted_scope
~~~

Mã giả mô tả xử lý client khi **AS đã được tin cậy và hoạt động đúng RFC**. Trong hệ thống thực tế, nếu scope mặc định hoặc hợp đồng token không rõ, client nên dùng metadata hợp lệ hoặc xử lý thiếu thông tin an toàn, không mặc định quyền rộng nhất.

Một client không thể tự nâng scope bằng cách:

- Sửa giá trị `scope` đang lưu trong bộ nhớ hoặc giao diện người dùng.
- Thay header `X-Scope` khi gọi API.
- Yêu cầu RS “thử gọi trước, nếu được thì coi như có quyền”.
- Gửi một access token tới API khác rồi hy vọng scope trùng tên là đủ.

Resource Server phải xác minh scope từ token đã được chấp nhận, **không tin trạng thái tính năng hoặc nhãn scope do client tự gửi**. Việc ẩn nút trên UI là trải nghiệm người dùng, không phải cơ chế bảo vệ API.

## 11. Refresh token: granted scope có thể thay đổi thế nào?

**Refresh token** nếu được cấp cho phép client xin access token mới mà không thực hiện lại toàn bộ tương tác người dùng. Khi refresh, AS vẫn là bên quyết định scope thực tế.

Theo RFC 6749 §6:

- Tham số `scope` của refresh request là **tùy chọn**.
- Scope xin khi refresh **không được chứa quyền chưa được cấp ban đầu**; nó có thể được yêu cầu **hẹp hơn**.
- Nếu client không gửi `scope`, yêu cầu được xử lý với scope của grant ban đầu theo quy tắc RFC 6749, nhưng AS vẫn phải áp dụng trạng thái và chính sách hiện hành.

Ví dụ grant ban đầu có `orders.read orders.write`. Client có thể xin token chỉ có `orders.read` để chạy một thao tác đọc; nó **không được** xin thêm `admin.manage` qua refresh.

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&
refresh_token=<refresh-token-placeholder>&
scope=orders.read
~~~

Với public client, cơ chế xác thực/binding và bảo vệ refresh token khác confidential client; các hướng dẫn bảo mật hiện đại yêu cầu biện pháp chống refresh token replay như rotation hoặc sender-constraining phù hợp.

### Khi quyền của người dùng thay đổi

Nếu quyền `orders.write` bị thu hồi khỏi người dùng trong lúc access token cũ vẫn còn hạn, AS có thể:

1. Thu hồi những token/grant liên quan, để introspection mới phản ánh trạng thái không hoạt động.
2. Áp dụng chính sách token sống ngắn và chỉ cấp quyền mới ở lần refresh/issuance tiếp theo.
3. Tích hợp cơ chế kiểm tra quyền động vào quyết định introspection nếu cần, với chi phí truy vấn và độ sẵn sàng tương ứng.

**Không mặc định sửa một bản ghi scope ở AS sẽ thay đổi mọi bản sao kết quả introspection đã cache.** Một RS có cache `active:true` và scope cũ có thể còn dùng kết quả ấy đến khi TTL hết hạn hoặc được vô hiệu hóa chủ động.

## 12. Resource Server chuyển granted scope thành quyền thao tác

RS nhận opaque token và hỏi AS qua introspection. Sau khi xác minh `active`, issuer, audience, thời hạn và các điều kiện token, RS lấy granted scope làm **nguồn quyền được cấp** để kiểm tra endpoint.

Ví dụ:

~~~text
GET  /api/orders/{id}   requires orders.read
POST /api/orders        requires orders.write
GET  /api/billing       requires billing.read + đúng audience Billing API
~~~

Mã giả:

~~~text
verified = introspect_or_use_valid_cache(bearer_token)

if verified unavailable_or_untrusted:
    return 503
if verified.active != true:
    return 401
if issuer_audience_or_exp_invalid(verified):
    return 401

granted = parse_exact_scope_tokens(verified.scope)
if "orders.read" not in granted:
    return 403
if not owns_order(verified.subject_or_caller, order_id):
    return 403

return 200
~~~

Trong HTTP Bearer, RS thường trả **401** khi credential thiếu/không hợp lệ và **403** khi token đã được chấp nhận nhưng không đủ scope; có thể sử dụng `WWW-Authenticate: Bearer` với `invalid_token` hoặc `insufficient_scope` theo RFC 6750. Nếu AS không sẵn sàng và RS không có cache hợp lệ, đó là **lỗi hạ tầng xác minh**, thường cần fail closed và có thể trả 503.

### Ví dụ Spring Security Resource Server

Với cấu hình opaque token/introspection thích hợp, Spring Security thường ánh xạ scope thành authority có tiền tố `SCOPE_`. Ví dụ endpoint:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().authenticated())
        .oauth2ResourceServer(oauth2 ->
            oauth2.opaqueToken(Customizer.withDefaults()));
    return http.build();
}
~~~

Code trên minh họa **endpoint scope enforcement**, không chứng minh framework đã kiểm tra audience, issuer hoặc quyền sở hữu đơn hàng. Khi triển khai phải thêm validation theo **hợp đồng AS–RS**, cùng kiểm tra quyền dữ liệu trong service. Cấu hình `OpaqueTokenIntrospector`/HTTP client còn cần dùng endpoint và credential AS được tin cậy.

## 13. Thu hồi, hết hạn và cache ảnh hưởng scope được cấp ra sao?

Granted scope chỉ có ý nghĩa **khi token còn được chấp nhận**. Một token từng được cấp `orders.write` không thể dùng quyền đó khi đã hết hạn hoặc bị thu hồi, trừ khi RS đang sử dụng cache không đúng chính sách.

~~~mermaid
stateDiagram-v2
    [*] --> Active: AS cấp opaque token với granted scope
    Active --> Expired: Hết hạn
    Active --> Revoked: Bị thu hồi
    Active --> Disabled: Grant hoặc client không còn được phép
    Expired --> [*]
    Revoked --> [*]
    Disabled --> [*]
~~~

AS có thể giữ bản ghi token và đánh dấu hết hạn/thu hồi. Introspection cho token không hoạt động trả `active:false`; AS không nên tiết lộ metadata ngoài nhu cầu của RS.

Với cache tích cực, RS có thể áp dụng công thức TTL minh họa:

~~~text
maximum_positive_cache_ttl = 20 seconds
clock_margin = 2 seconds

if exp provided:
    cache_ttl = max(0, min(20, exp - now - 2))
else:
    cache_ttl = short_ttl_by_contract_or_zero
~~~

Nếu token còn 11 giây đến hạn, theo ví dụ trên cache tối đa **9 giây**. Những con số này chỉ minh họa, **không phải giới hạn do RFC 7662 yêu cầu**.

| Tình huống | Hành vi an toàn |
| --- | --- |
| AS trả `active:true`, scope và audience đúng | RS có thể dùng kết quả trong TTL chính sách và kiểm tra quyền nghiệp vụ |
| AS trả `active:false` | RS từ chối; không sử dụng scope đã từng cấp |
| AS thu hồi token nhưng RS còn cache `active:true` | Chỉ có thể chấp nhận trong giới hạn TTL và mục tiêu độ trễ thu hồi đã thống nhất |
| AS timeout nhưng RS có cache **còn hiệu lực** | Có thể dùng cache theo chính sách, không vượt `exp` |
| AS timeout, không có cache hợp lệ | **Fail closed**; không cấp quyền dựa trên requested scope hoặc quyền trước đây |
| Scope trong introspection không đủ/thiếu metadata bắt buộc | Không tự nâng quyền hoặc suy đoán scope, từ chối thao tác cần quyền |

Introspection cache cần phân biệt token theo issuer/RS và ngữ cảnh metadata nếu AS trả kết quả khác nhau cho từng caller. Không dùng cache kết quả của Orders API để tạo quyền cho Billing API.

### Tính sẵn sàng của AS là một phần quyết định cấp quyền

Với opaque token, AS và Token Store là phụ thuộc quan trọng để xác minh. Để giảm độ trễ và lỗi:

- Thiết lập timeout, retry có giới hạn, connection pooling, rate limit và giám sát latency introspection.
- Thiết kế HA và nhất quán dữ liệu giữa các vùng; token vừa phát hành ở vùng A phải có khả năng được introspect tại vùng B theo cam kết hệ thống.
- Đo độ trễ từ lúc scope/grant bị thu hồi đến lúc các RS ngừng chấp nhận quyền.
- Không ghi Bearer token, client secret, refresh token hoặc nội dung introspection nhạy cảm vào log.
- Không kéo dài cache cũ vô hạn khi AS gián đoạn.

## 14. Mẫu tính và lưu granted scope trong Authorization Server

Một thiết kế nên lưu rõ **requested scope** (để kiểm toán) và **granted scope** (để cấp token), đồng thời đảm bảo response và Token Store thống nhất.

~~~text
function issue_access_token(grant_request):
    client = authenticate_or_identify_client(grant_request)
    require client active
    require requested_grant_allowed(client, grant_request)
    require user_or_grant_proof_valid(grant_request)

    requested = parse_and_validate_requested_scopes(grant_request.scope)
    if scope_parameter_missing:
        requested = configured_default_scopes_or_invalid_scope(client)

    resource = validate_requested_resource(grant_request.resource, client)
    permitted = evaluate_policy(
        client=client,
        grant=grant_request,
        resource_owner=grant_request.resource_owner_if_any,
        requested_scopes=requested,
        audience=resource,
        consent=grant_request.consent_if_applicable
    )

    if policy_denies_request:
        return oauth_error("invalid_scope_or_other_relevant_error")

    granted = permitted.granted_scopes
    require granted is valid_for_resource_and_grant
    require no_scope_escalation(requested, granted, grant_request)

    token = generate_unpredictable_opaque_handle()
    save_token_record(
        token_digest=HMAC_SHA256(token_lookup_key, token),
        granted_scopes=granted,
        audience=resource,
        client=client,
        subject=permitted.subject_if_any,
        grant_id=permitted.grant_id,
        expires_at=permitted.expiry,
        status="active"
    )

    response = token_response(token, expires_in=permitted.ttl)
    if granted differs from requested_scope_according_to_OAuth_contract:
        response.scope = serialize_space_delimited_scope(granted)
    return response
~~~

Mã giả phục vụ **giải thích kiến trúc**, không phải đoạn mã hoàn chỉnh chạy trực tiếp. Lỗi OAuth thực tế cần dùng **mã lỗi chuẩn đúng với từng endpoint và grant**; chuỗi `invalid_scope_or_other_relevant_error` ở trên chỉ đại diện cho quyết định trả lỗi có phân loại.

**Không dùng phép giao tập hợp đơn giản làm cơ chế policy duy nhất.** Cần xem xét ràng buộc scope bắt buộc đi cùng nhau, audience, consent, tenant, resource, refresh-token binding và chính sách phân quyền. Một scope có thể được phép ở API A nhưng bị cấm tại API B.

### Bất biến quan trọng

1. **Không tăng quyền:** granted scope không vượt quá phạm vi đã được yêu cầu hoặc quyền gốc theo grant, trừ khi cơ chế/luồng giao thức có hợp đồng scope mặc định rõ ràng.
2. **Không để client tự sửa kết quả:** scope trong Token Store phải xuất phát từ policy engine của AS.
3. **Không trả kết quả mâu thuẫn:** token response, Token Store và introspection phải thống nhất về scope đã cấp cho cùng token theo trạng thái/policy.
4. **Không tách scope khỏi audience:** mỗi quyền phải hợp lệ cho resource/token đang phát hành.
5. **Không mặc định scope là quyền trên bản ghi:** RS tiếp tục kiểm tra điều kiện nghiệp vụ.
6. **Có khả năng thu hồi:** thay đổi quyền quan trọng phải có chính sách thu hồi/token TTL/cache phù hợp.

## 15. Case study: ứng dụng Orders Web và dịch vụ Reports Worker

Giả sử hệ thống gồm:

- AS: `https://auth.example.com`, phát hành opaque reference token.
- Orders API: audience `https://api.example.com/orders`, scope `orders.read`/`orders.write`.
- Reports API: audience `https://api.example.com/reports`, scope `reports.read`.
- `orders-web`: client dùng Authorization Code + PKCE cho người dùng.
- `reports-worker`: confidential client dùng Client Credentials.

### Tình huống A: Người dùng chỉ đồng ý quyền đọc

1. `orders-web` yêu cầu `orders.read orders.write`.
2. AS xác thực/ủy quyền người dùng và kiểm tra chính sách; người dùng chỉ chấp thuận `orders.read`.
3. AS cấp token `A` với `scope=orders.read` và audience Orders API, kèm `scope` trong token response vì quyền thực tế khác yêu cầu.
4. Client chỉ mở chức năng đọc. Khi gọi `GET /orders/123`, RS introspect token `A` và kiểm tra quyền sở hữu đơn hàng.
5. Nếu client gọi `POST /orders`, RS từ chối vì token không có `orders.write`, thường trả HTTP 403.

### Tình huống B: Dịch vụ xin scope vượt quyền

1. `reports-worker` xác thực thành công với AS, xin `reports.read orders.write`.
2. AS thấy `orders.write` không nằm trong chính sách của client/resource; AS từ chối `invalid_scope` hoặc chỉ cấp `reports.read` nếu hợp đồng hỗ trợ partial grant.
3. Client không thể dùng việc xác thực thành công để tự thêm scope bị từ chối.

### Tình huống C: Dùng token đúng scope nhưng sai audience

Token `A` mang `orders.read` và audience Orders API. Nếu một API khác có endpoint cũng yêu cầu chuỗi scope `orders.read`, nó vẫn **không được chấp nhận token** nếu audience không khớp. Đây là lý do kiểm tra scope và audience phải đi cùng nhau.

### Tình huống D: Thu hồi quyền ghi sau khi token đã cấp

Một token `B` đã được cấp `orders.read orders.write`. Quản trị viên hủy quyền ghi của người dùng. AS cần áp dụng chính sách để chặn token `B` trong khoảng thời gian thu hồi cam kết (ví dụ vô hiệu hóa token/grant hoặc chờ token ngắn hạn theo chính sách). RS đang cache introspection có thể chưa thấy thay đổi ngay, nên phải giới hạn TTL và theo dõi độ trễ thu hồi.

### Ma trận kiểm thử phát hành scope

| Yêu cầu / điều kiện | Kết quả mong đợi |
| --- | --- |
| Scope yêu cầu nằm trong chính sách và consent | AS cấp đúng tập scope và lưu nhất quán |
| Client xin scope vượt quyền, AS cho partial grant | AS cấp tập hẹp hơn và **trả `scope` thực tế** |
| Client xin scope vượt quyền, AS không cho partial grant | AS từ chối với mã lỗi thích hợp (thường `invalid_scope`) |
| Client không gửi `scope` | AS dùng mặc định đã định nghĩa hoặc trả `invalid_scope` |
| Client xin scope khác hoa/thường | AS phân biệt tên scope đúng chuẩn, không tự coi là tương đương |
| Client Credentials được xác thực nhưng xin quyền API khác | AS giới hạn/từ chối theo client, grant, resource |
| Authorization Code + PKCE bị dùng lại hoặc verifier sai | AS không cấp token dù requested scope hợp lệ |
| Refresh token xin scope chưa được cấp trong grant gốc | AS từ chối; không nâng quyền |
| Token opaque đúng scope nhưng sai audience tại RS | RS từ chối token |
| Token `active:true` thiếu required scope tại endpoint | RS từ chối thao tác, thường HTTP 403 |
| Token hết hạn hoặc đã bị thu hồi | Introspection trả `active:false`, RS từ chối |
| AS mất kết nối, RS không có cache hợp lệ | RS fail closed; không dựa vào requested scope |
| Token response và introspection trả scope khác nhau cho cùng một token | Cảnh báo lỗi tích hợp/trạng thái; không tự cấp quyền rộng hơn |

## 16. Checklist thiết kế khi đưa vào production

1. **Danh mục scope:** Mỗi scope có tên, ý nghĩa, API đích, thao tác được phép và người sở hữu rõ ràng chưa?
2. **Client Registry:** Có giới hạn scope và grant theo client/tenant không?
3. **Policy/consent:** AS có tính scope được cấp từ quyền người dùng và chính sách, không sao chép thẳng yêu cầu của client không?
4. **Default/partial grant:** Có quy tắc khi thiếu scope và khi chỉ chấp thuận tập con, cùng cách client nhận biết không?
5. **Định dạng:** Có xử lý scope case-sensitive, phân cách bằng dấu cách và so sánh theo tập exact match không?
6. **Resource binding:** Có ràng buộc scope với audience, issuer và resource indicator nếu hỗ trợ không?
7. **Storage/response:** Token Store, token response và introspection có biểu diễn một tập granted scope nhất quán không?
8. **Refresh:** Có cấm tăng scope vượt grant đã phê duyệt và kiểm tra refresh token binding không?
9. **Resource Server:** Có xác minh `active`, audience, thời hạn, required scope và quyền nghiệp vụ không?
10. **Thu hồi/khả dụng:** Có giới hạn cache, độ trễ thu hồi, fail closed và giám sát lỗi introspection không?
11. **Riêng tư:** Có tránh đưa dữ liệu cá nhân vào tên scope hoặc log token/introspection ngoài nhu cầu không?
12. **Kiểm thử:** Có test scope bị từ chối, partial grant, thiếu scope, wrong audience, refresh escalation, hết hạn và sự cố AS không?

Khi AS cấp opaque access token, **granted scope là quyết định cấp quyền đã được kiểm tra và lưu giữ**, không phải đề xuất của client. RS tin vào dữ liệu từ AS qua cơ chế xác minh hợp lệ, sau đó chỉ cho phép thao tác khi **token còn hiệu lực, đúng audience, đủ required scope và được phép trên tài nguyên cụ thể**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): đặc biệt §3.3 (access token scope), §4.1 (authorization code), §4.4 (client credentials) và §6 (refreshing an access token).
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): kiểm tra Bearer token, `invalid_token` và `insufficient_scope` tại RS.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): ràng buộc authorization code với PKCE.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): RS xác minh trạng thái token và nhận granted scope/metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): cách AS thu hồi token/grant theo chính sách.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): xác định tài nguyên đích của access token.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): các khuyến nghị bảo mật và chống lạm dụng OAuth 2.0.
