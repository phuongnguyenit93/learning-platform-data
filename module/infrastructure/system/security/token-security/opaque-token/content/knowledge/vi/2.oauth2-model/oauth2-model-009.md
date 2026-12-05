# Client credentials trong OAuth 2.0 và opaque access token

Trong chương **Mô hình OAuth2** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này giải thích **Client Credentials Grant**: một dịch vụ tự xác thực với Authorization Server để nhận access token và gọi API bằng quyền của chính dịch vụ. Bài học đặt grant này vào kiến trúc **opaque access token**, nơi Resource Server xác minh hiệu lực token qua **introspection**, rồi áp dụng scope, audience, thời hạn và chính sách truy cập tài nguyên.

Sau bài học, bạn có thể xác định khi nào nên dùng client credentials, mô tả đầy đủ luồng cấp và kiểm tra token, phân biệt danh tính ứng dụng với danh tính người dùng, và thiết kế việc lưu bí mật, cache, thu hồi cùng xử lý lỗi khi triển khai service-to-service.

## 1. Client credentials giải quyết bài toán nào?

Giả sử một hệ thống có:

- **Inventory Worker**: tiến trình nền tổng hợp số liệu tồn kho hằng giờ.
- **Reports API**: dịch vụ trả dữ liệu báo cáo.
- **Authorization Server (AS)**: hệ thống cấp access token và quản lý quyền của các OAuth client.

Inventory Worker cần gọi `GET /v1/reports/inventory` nhưng **không có người dùng đăng nhập tại thời điểm chạy**. Việc cho Worker mang một access token của nhân viên sẽ gắn quyền truy cập vào phiên người dùng, khó kiểm soát vòng đời và không phản ánh đúng chủ thể thực hiện tác vụ.

Với **OAuth 2.0 Client Credentials Grant**, Inventory Worker đăng ký danh tính OAuth client với AS, tự chứng minh danh tính bằng cơ chế client authentication và yêu cầu access token. AS quyết định phạm vi quyền được cấp cho client này. Worker dùng access token để gọi Reports API.

Theo **RFC 6749, mục 4.4**, grant này phù hợp khi client truy cập tài nguyên thuộc quyền kiểm soát của chính nó hoặc truy cập tài nguyên của chủ thể khác theo một thỏa thuận ủy quyền đã được thiết lập trước với AS. **Không có bước người dùng đăng nhập hay bấm đồng ý trong luồng cấp token.**

### Phân biệt bốn khái niệm

| Khái niệm | Trong ví dụ | Trách nhiệm |
| --- | --- | --- |
| OAuth Client | Inventory Worker, `inventory-worker` | Xác thực với AS, xin token, gọi API |
| Authorization Server | `auth.example.test` | Xác thực client, đánh giá chính sách, cấp/kiểm tra token |
| Resource Server | Reports API, `reports.example.test` | Bảo vệ dữ liệu, xác minh token, kiểm tra quyền |
| Resource Owner | Chủ thể kiểm soát tài nguyên hoặc chính sách truy cập | Quyền được sắp đặt trước; không tham gia tương tác trong yêu cầu client credentials |

Trong kiến trúc này, client có thể vừa là một dịch vụ nội bộ vừa là một **OAuth client**. Từ “client” chỉ **vai trò trong giao thức**, không có nghĩa nhất thiết là trình duyệt hay ứng dụng di động.

## 2. Điều kiện sử dụng và giới hạn

Client Credentials Grant chỉ dành cho **confidential client** có khả năng giữ an toàn thông tin xác thực theo phương thức AS hỗ trợ. Các lựa chọn thường thấy gồm client secret, chứng chỉ mTLS hoặc xác thực client bằng JWT đã ký.

**Nên dùng** khi:

1. Một batch job hoặc worker gọi API để xử lý công việc hệ thống.
2. Dịch vụ backend cần truy cập API của dịch vụ khác bằng quyền đã gán cho ứng dụng.
3. Một tác vụ vận hành không cần mang danh tính của người dùng cuối.

**Không nên dùng** khi:

1. Ứng dụng cần truy cập dữ liệu **nhân danh người dùng đang đăng nhập**. Khi đó thường cần Authorization Code Grant với PKCE hoặc mô hình ủy quyền/phân quyền phù hợp.
2. Ứng dụng public như mã JavaScript chạy trên trình duyệt hoặc ứng dụng di động không thể giữ kín client secret. Không nhúng client secret vào frontend hoặc gói cài đặt.
3. Cần chuyển quyền người dùng qua nhiều service. Dùng token delegation/exchange thích hợp khi chính sách hỗ trợ; không tự giả lập người dùng bằng client credentials.

Client credentials **không có nghĩa** “client biết secret thì được quyền làm mọi thứ”. AS vẫn phải cấu hình rõ client được phép dùng grant nào, xin scope nào, truy cập resource nào và trong điều kiện nào.

## 3. Chuẩn bị: đăng ký client và chính sách trước khi chạy

Trước khi xin token, AS thường phải có đăng ký client như sau:

| Cấu hình | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `client_id` | `inventory-worker` | Định danh ứng dụng/dịch vụ |
| Client authentication | `client_secret_basic` | Cách client chứng minh danh tính với token endpoint |
| Allowed grant types | `client_credentials` | Chỉ cho phép grant đã duyệt |
| Allowed scopes | `reports:read` | Quyền tối đa client được xin |
| Allowed resources/audiences | `https://reports.example.test/` | API đích mà token được dùng |
| Token lifetime | 900 giây | Thời gian sống access token theo chính sách |

Client secret được **cấp và lưu theo cơ chế quản lý bí mật**; không phải giá trị mà developer tự viết cố định trong mã nguồn. Cách đăng ký, tên trường cấu hình và giao diện quản trị tùy sản phẩm AS.

Mỗi workload hoặc môi trường nên có danh tính riêng, ví dụ `inventory-worker-prod` và `inventory-worker-staging`. Không dùng chung client credentials giữa nhiều dịch vụ nếu điều đó khiến không thể xác định, giới hạn và thu hồi riêng từng dịch vụ.

## 4. Toàn bộ luồng Client Credentials với opaque token

```mermaid
sequenceDiagram
    autonumber
    participant W as Inventory Worker (OAuth Client)
    participant AS as Authorization Server
    participant ST as Kho trạng thái token
    participant RS as Reports API (Resource Server)

    W->>AS: POST /token, grant_type=client_credentials + client authentication
    AS->>AS: Xác thực client, kiểm tra grant/scope/resource cho phép
    AS->>ST: Lưu trạng thái opaque access token
    AS-->>W: access_token, token_type=Bearer, expires_in, scope
    W->>RS: GET /v1/reports/inventory + Bearer token
    RS->>AS: POST /introspect + xác thực của RS
    AS->>ST: Kiểm tra trạng thái, expiry, revoked, chính sách
    AS-->>RS: active=true, client_id, scope, aud, exp
    RS->>RS: Kiểm tra audience, scope, quyền nghiệp vụ
    RS-->>W: 200 OK + báo cáo (hoặc lỗi phù hợp)
```

Ở đây có hai giao tiếp **khác nhau**:

- **Client → AS:** client chứng minh *danh tính ứng dụng* để xin token.
- **Client → RS:** client xuất trình *access token* để yêu cầu truy cập tài nguyên. RS có thể gọi AS để biết token còn hợp lệ không.

Tùy giải pháp, token có thể là chuỗi opaque không mang claim đọc được hoặc một loại access token khác. **Client Credentials là loại grant, còn opaque/JWT là hình thức biểu diễn và xác minh access token.** Hai khái niệm này độc lập: client credentials không bắt buộc dùng opaque token, nhưng opaque token phù hợp với kiến trúc yêu cầu kiểm tra trạng thái tập trung.

### Bước 1 — Client xin access token

Yêu cầu chuẩn dùng `POST` đến token endpoint với `Content-Type: application/x-www-form-urlencoded`. Với cách xác thực `client_secret_basic`, client gửi credential trong header HTTP Basic qua TLS:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-thong-tin-xac-thuc-client>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=reports%3Aread&resource=https%3A%2F%2Freports.example.test%2F
```

Trong ví dụ:

- `grant_type=client_credentials` yêu cầu AS áp dụng đúng grant.
- `scope=reports:read` đề nghị một tập quyền đã được đăng ký; AS không phải cấp mọi scope được yêu cầu.
- `resource=https://reports.example.test/` là **Resource Indicator** theo RFC 8707. Tham số này chỉ dùng khi AS hỗ trợ; mục đích là định rõ Resource Server đích để AS cấp token với audience phù hợp.
- Header `Authorization` đại diện cho credential của **OAuth client** để gọi AS. Trong thực tế, client id/secret được mã hóa theo quy tắc HTTP Basic của OAuth 2.0. Không đặt secret thật vào ví dụ, log hoặc URL.

Với client authentication dựa trên mTLS hoặc `private_key_jwt`, chi tiết request và ràng buộc credential sẽ khác; **không được tự chuyển sang phương thức xác thực khác khi AS chưa cấu hình cho client**.

### Bước 2 — AS xác thực và quyết định cấp quyền

Trước khi cấp access token, AS cần kiểm tra ít nhất:

1. Client xác thực thành công và chưa bị vô hiệu hóa.
2. Client được phép sử dụng `client_credentials`.
3. Scope yêu cầu nằm trong phạm vi đã đăng ký và được chính sách hiện tại cho phép.
4. Resource/audience được phép; token không thể tùy ý được cấp cho API khác.
5. Giới hạn thời hạn và các điều kiện bảo mật của client được đáp ứng.

Việc xác thực client thành công **chỉ là điều kiện cần**. Nếu client xin `reports:write` dù chỉ được duyệt `reports:read`, AS phải áp dụng chính sách từ chối hoặc giới hạn phạm vi cấp; không tự cấp quyền vượt cấu hình.

### Bước 3 — AS cấp opaque access token

Một phản hồi thành công có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-value-random-7d2a...",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

`access_token` là chuỗi mà client **không cần và không nên suy diễn nội dung**. `expires_in: 900` thông báo thời gian sống 900 giây (15 phút). AS có thể áp dụng thời hạn ngắn hơn yêu cầu.

Trong luồng client credentials, RFC 6749 nêu rằng **refresh token thông thường không nên được phát hành**. Khi access token hết hạn, confidential client có thể xác thực lại và thực hiện cùng grant để xin access token mới. Cách này tránh phải mang thêm refresh token lâu dài cho các tác vụ máy gọi máy.

### Bước 4 — Client gọi Resource Server

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer opaque-value-random-7d2a...
Accept: application/json
```

Đối với bearer token, bất cứ ai lấy được token đều có thể thử sử dụng nó trong phạm vi token cho phép. Vì vậy phải dùng HTTPS, bảo vệ log và kênh truyền, tránh chép token vào query string, exception trace, issue tracker hoặc screenshot. Nếu cần giảm rủi ro token bị đánh cắp, cân nhắc **sender-constrained token** (ví dụ mTLS-bound access token hoặc DPoP nếu AS và RS đều hỗ trợ); khi đó cách RS xác minh ràng buộc người gửi cũng là một phần của chính sách.

## 5. Resource Server introspect opaque access token

Reports API không nên đoán `scope` hoặc `client_id` bằng cách tự “decode” chuỗi opaque. Thay vào đó, nó gọi **introspection endpoint** của AS theo RFC 7662, bằng danh tính và credential **của chính Resource Server**, độc lập với credential mà Inventory Worker đã dùng để xin token.

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-credential-danh-rieng-cho-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-value-random-7d2a...&token_type_hint=access_token
```

`token_type_hint` chỉ là gợi ý để AS tra cứu hiệu quả hơn, **không phải bằng chứng** rằng token thực sự thuộc loại access token. Endpoint introspection phải được bảo vệ bằng TLS và xác thực/phân quyền caller; AS chỉ tiết lộ metadata được phép cho RS đó.

Nếu token còn hợp lệ và AS cho phép RS nhận thông tin, phản hồi có thể là:

```json
{
  "active": true,
  "client_id": "inventory-worker",
  "token_type": "Bearer",
  "scope": "reports:read",
  "aud": ["https://reports.example.test/"],
  "iat": 1893455100,
  "exp": 1893456000
}
```

Đây là phản hồi **minh họa**, không phải danh sách trường bắt buộc. Trong RFC 7662, `active` là thành phần quan trọng; các trường khác như `scope`, `client_id`, `aud`, `iat` và `exp` là metadata AS có thể cung cấp tùy chính sách. `iat` và `exp` là Unix time tính bằng giây. Cặp timestamp minh họa ở trên cách nhau 900 giây.

Nếu token không tồn tại, đã hết hạn, đã thu hồi hoặc không hoạt động theo chính sách:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

**`200 OK` ở introspection endpoint chỉ thể hiện yêu cầu introspection được xử lý thành công; không có nghĩa token hợp lệ.** Ngược lại, timeout, `5xx` hoặc `401` do RS xác thực sai khi gọi AS là **lỗi xác minh** và không được tự chuyển thành `active: true`.

### Client credentials có `sub` hay không?

Với Client Credentials Grant, **không có người dùng đăng nhập**. Do đó không được mặc định rằng `sub` trong introspection là user ID. Một AS có thể bỏ trường `sub` hoặc mô hình hóa danh tính workload/service principal theo profile riêng. RS nên dựa vào `client_id` cùng metadata đáng tin cậy để nhận diện client, đồng thời tuân theo hợp đồng danh tính mà AS công bố.

Đặc biệt, **không lấy `client_id` để giả mạo ngữ cảnh “đang đăng nhập là người dùng X”**. Nếu chính sách API cần hành động đại diện cho người dùng, phải có luồng ủy quyền phù hợp và kiểm tra danh tính người dùng rõ ràng.

## 6. RS phải tự kiểm tra scope, audience và tài nguyên

Kết quả `active: true` chỉ là điểm bắt đầu. Reports API còn phải đưa ra quyết định **authorization** dựa trên dữ liệu đã xác minh.

| Điều kiện | Ví dụ | Nếu không đạt |
| --- | --- | --- |
| Token active | `active === true` | Từ chối |
| Audience đúng API | `aud` chứa `https://reports.example.test/` | Từ chối |
| Scope đúng thao tác | `scope` chứa `reports:read` | Từ chối |
| Client được truy cập tài nguyên cụ thể | `inventory-worker` được xem báo cáo của tenant này | Từ chối |
| Thời hạn/chính sách hiện hành | Token chưa hết hạn, không bị vô hiệu hóa | Từ chối |

**Audience** giới hạn API đích, **scope** giới hạn hành động và **chính sách nghiệp vụ** giới hạn dữ liệu cụ thể. Chúng là các điều kiện riêng biệt.

Ví dụ: token có `aud=["https://reports.example.test/"]` và `scope="reports:read"`:

- Có thể dùng cho `GET /v1/reports/inventory` nếu client được phép xem báo cáo liên quan.
- Không thể dùng cho `DELETE /v1/reports/inventory` nếu API yêu cầu `reports:delete`.
- Không thể dùng cho Payments API, dù token vẫn `active`.
- Không có quyền đọc báo cáo của mọi tenant nếu chính sách chỉ cho client đọc dữ liệu của tenant được cấu hình.

### Ví dụ pseudocode tại Resource Server

```text
function authorizeReportRequest(bearerToken, reportId):
    result = introspectWithTrustedAuthorizationServer(bearerToken)

    if result.networkError or result.protocolError:
        return HTTP_503  # Chưa thể xác minh; không tự cho qua

    if result.active != true:
        return HTTP_401

    if "https://reports.example.test/" not in result.aud:
        return HTTP_403

    if "reports:read" not in splitScopes(result.scope):
        return HTTP_403

    if not policy.allowsClient(result.client_id, "read", reportId):
        return HTTP_403

    return loadReport(reportId)
```

Đoạn trên mô tả **logic kiểm tra**, không phải mã production. Khi triển khai, cần parse phản hồi an toàn, áp dụng hợp đồng introspection đã thỏa thuận, xác thực AS và xử lý audience/expiry khi metadata thiếu. Không suy ra giá trị mặc định có quyền từ trường bị thiếu; tránh so sánh chuỗi scope bằng phép tìm substring (ví dụ `reports:read` không được tự suy ra từ `reports:readonly`).

## 7. Hai loại credential và vòng đời riêng

Một lỗi vận hành thường gặp là gọi mọi thứ là “token” rồi dùng chung nơi lưu trữ và chính sách. Thực tế ít nhất có hai lớp credential:

| Thuộc tính | Client credential | Opaque access token |
| --- | --- | --- |
| Dùng ở đâu? | OAuth client → token endpoint của AS | OAuth client → RS |
| Dùng để làm gì? | Xác thực danh tính client | Chứng minh quyền truy cập API đã được AS cấp |
| Thời gian sống | Có thể tương đối dài, phải có cơ chế luân chuyển | Thường ngắn, ví dụ 15 phút |
| Cấp/đổi như thế nào? | Provision/rotate bằng quy trình quản lý danh tính và khóa | Xin lại bằng `grant_type=client_credentials` |
| Khi bị lộ | Kẻ tấn công có thể xin **nhiều** access token mới nếu không bị chặn | Kẻ tấn công có thể dùng token còn hạn trong quyền được cấp |
| Thu hồi | Vô hiệu credential/client hoặc thay khóa, ảnh hưởng lần xin token sau | Vô hiệu token/grant theo chính sách AS, ảnh hưởng introspection tiếp theo |

**Vô hiệu client secret không nhất thiết lập tức vô hiệu mọi access token đã cấp**. Phải kiểm tra cơ chế AS: khi client bị disable, AS có đánh dấu tất cả access token liên quan là inactive hay chỉ chặn việc cấp token mới? Thiết kế ứng phó sự cố nên định nghĩa cả hai bước và kiểm tra bằng thực nghiệm tích hợp.

Vì grant này thường không cần refresh token, client tự xin access token mới khi cần; **không yêu cầu người dùng cấp quyền lại trong mỗi lần gọi**.

## 8. Cache access token tại Client và cache introspection tại RS

Hai cache này phục vụ mục đích khác nhau và cần được quản lý độc lập.

### 8.1 Client cache access token đã nhận

Inventory Worker không nên xin access token mới cho mỗi API request nếu token hiện tại còn hiệu lực. Một chiến lược thông dụng:

1. Lưu token trong vùng nhớ hoặc bộ nhớ bí mật của tiến trình, bảo vệ khỏi log và core dump nếu có thể.
2. Dựa vào `expires_in` để tính hạn dùng bằng đồng hồ đơn điệu cục bộ; thêm biên an toàn trước khi hết hạn (ví dụ 30 giây, tùy chính sách).
3. Dùng lại token trong thời gian còn hiệu lực; khi gần hết hạn, chỉ một tác vụ đồng thời thực hiện yêu cầu xin mới (*single-flight*), các tác vụ khác chờ kết quả đó.
4. Khi bị trả `401 invalid_token`, đánh dấu token cache không còn phù hợp và xin token mới nếu chính sách cho phép; tránh vòng lặp xin lại không giới hạn.

Ví dụ: token sống 900 giây, ứng dụng chủ động thay token trước hạn 30 giây. Thời gian dự định sử dụng của token tại client khoảng **870 giây**, nhưng số này chỉ là chính sách phía client, không thay đổi hạn thực tế trên AS.

### 8.2 RS cache kết quả introspection

Introspection có thể tạo thêm một lần gọi mạng cho mỗi API request. RS có thể cache `active: true` trong thời gian ngắn để giảm tải AS, với các điều kiện:

- Khóa cache cần gắn với token và ngữ cảnh xác minh (AS/issuer, audience/RS, phiên bản chính sách nếu liên quan); không dùng raw bearer token làm cache key hiển thị.
- TTL không vượt quá hạn còn lại của token đã biết qua `exp`; nếu `exp` không được cung cấp, áp dụng TTL chặt chẽ theo hợp đồng với AS, không tự giả định token sống vô hạn.
- Đặt giới hạn TTL theo rủi ro và yêu cầu thu hồi; làm rõ ai chịu trách nhiệm xóa/invalidate cache sau sự kiện thu hồi.
- Không coi **timeout hoặc lỗi 5xx của AS** như một phản hồi `active: true` mới.
- Cân nhắc cache ngắn kết quả `active: false` để giảm tải khi có nhiều token không hợp lệ, tránh lỗi đồng bộ khiến token mới bị chặn quá lâu.

Ví dụ RS cache một kết quả active trong 20 giây. Nếu AS thu hồi token ngay sau khi RS cache, request tiếp theo **có thể** còn được chấp nhận trong cửa sổ đó. Muốn rút ngắn thời gian phản ánh thu hồi có thể giảm TTL, dùng push invalidation hoặc introspect lại với endpoint nhạy cảm. Mọi cơ chế đều cần xem xét độ trễ mạng và đồng bộ trạng thái thực tế.

## 9. Thu hồi và xử lý thay đổi chính sách

Với opaque token được AS quản lý trạng thái, việc thu hồi access token trước khi hết hạn có thể thực hiện bằng thay đổi bản ghi trạng thái, vô hiệu grant hoặc chính sách liên quan. RFC 7009 mô tả token revocation endpoint, nhưng **AS phải hỗ trợ và cho phép loại token/đối tượng tương ứng**; không nên giả định mọi sản phẩm đều hỗ trợ thu hồi theo cùng cách.

Các tình huống thường gặp:

- **Kết thúc một batch job:** token có thể tự hết hạn; nếu cần chấm dứt hiệu lực ngay hơn, dùng khả năng thu hồi phù hợp và xóa cache.
- **Gỡ quyền `reports:read` khỏi client:** quyết định AS có đánh dấu token đã cấp là inactive hay áp dụng policy mới khi introspect; RS không được tiếp tục dùng dữ liệu cache vượt giới hạn đã định.
- **Client secret bị rò rỉ:** khóa/rotate secret, khóa client nếu cần, thu hồi token còn hạn và kiểm tra lịch sử cấp token.
- **Thay audience hoặc chuyển API:** cấp token mới với audience mới. Không cố sử dụng token dành cho Reports API để gọi Payments API.

Kiểm soát tập trung giúp AS nhanh chóng thay đổi trạng thái, nhưng mức độ “ngay lập tức” quan sát tại RS phụ thuộc vào cache và độ trễ đồng bộ.

## 10. Xử lý lỗi, giới hạn tải và khả năng chịu lỗi

### 10.1 Từ chối cấp token tại AS

| Tình huống | Phản hồi phổ biến | Hành vi của Client |
| --- | --- | --- |
| Sai credential/client bị vô hiệu | `invalid_client`, thường HTTP `401` theo phương thức xác thực | Không retry mù quáng; kiểm tra secret/chứng chỉ và cấu hình |
| Client không được dùng grant | `unauthorized_client` | Sửa chính sách đăng ký client; không chuyển sang grant khác |
| Xin scope không hợp lệ | `invalid_scope` | Sửa quyền yêu cầu hoặc cấu hình AS |
| Request sai định dạng | `invalid_request` | Sửa request và content type |
| AS quá tải hoặc tạm ngừng | `429`/`5xx` khi được triển khai như vậy | Retry có backoff, jitter, giới hạn số lần và timeout |

OAuth token endpoint trả lỗi theo giao thức tại RFC 6749 mục 5.2. Đừng ghi credential hoặc access token vào log khi xử lý lỗi.

### 10.2 Lỗi xác thực hoặc xác minh tại RS

| Tình huống | Cách xử lý điển hình |
| --- | --- |
| Thiếu/không hợp lệ access token, introspection `active: false` | `401 Unauthorized`, có thể kèm `WWW-Authenticate: Bearer` |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden`; có thể dùng `insufficient_scope` theo RFC 6750 |
| Audience không khớp hoặc chính sách tài nguyên từ chối | Từ chối, thường `403` theo contract API |
| RS không gọi được introspection, không có cache hợp lệ | Không tự cấp quyền; có thể trả `503 Service Unavailable` |
| RS bị trả `401` từ introspection endpoint do credential RS sai | Báo lỗi cấu hình/xác thực giữa RS và AS; không coi token client là hợp lệ |

**Fail closed** là mặc định an toàn: khi RS không xác minh được token và không có kết quả cache còn hạn theo chính sách, RS không phục vụ tài nguyên được bảo vệ. Nếu thiết kế ngoại lệ sử dụng cache quá hạn trong sự cố, phải được chấp thuận rõ với thời hạn, phạm vi, giới hạn rủi ro; không phải đặc tính mặc định của OAuth.

Để hạn chế nghẽn và sự cố dây chuyền, áp dụng timeout, connection pooling, rate limiting, exponential backoff có jitter, circuit breaker và giám sát. Tránh trường hợp hàng nghìn worker cùng xin lại token ngay khi cache chung hết hạn: dùng *single-flight*, phân tán thời điểm làm mới và giới hạn retry.

### 10.3 Quan sát vận hành

Theo dõi mà không để lộ bí mật:

- Tỷ lệ cấp token thành công/thất bại theo `client_id` và mã lỗi.
- Độ trễ token endpoint và introspection endpoint theo phần trăm phân vị.
- Tỷ lệ cache hit/miss, số lần refresh token phía client (tức xin **access token mới**, không phải OAuth refresh-token grant).
- Tỷ lệ `active: false`, lỗi network/5xx, số lần scope/audience bị từ chối.
- Độ trễ từ khi AS thu hồi đến khi RS không còn chấp nhận token (đặc biệt khi có cache và replica).

Không xuất bearer token hoặc client secret dưới dạng nhãn metric/tracing hay nội dung log. Khi cần tương quan sự kiện, dùng định danh audit riêng hoặc fingerprint một chiều an toàn.

## 11. Mô hình bảo mật tối thiểu cho service-to-service

```text
Confidential client (Inventory Worker)
  |-- danh tính riêng + secret / mTLS / private_key_jwt
  |-- xin access token ngắn hạn, scope tối thiểu, audience cụ thể
  |-- bảo vệ token trong cache phía client
  v
Authorization Server
  |-- xác thực client + grant/scope/resource policy
  |-- cấp opaque token ngẫu nhiên, quản lý trạng thái/thu hồi
  |-- introspection được xác thực và phân quyền
  v
Resource Server (Reports API)
  |-- xác minh token qua introspection
  |-- kiểm tra active + audience + scope + tài nguyên cụ thể
  |-- cache ngắn, timeout và fail-closed
  v
Báo cáo được phép trả về
```

Những biện pháp thiết kế có giá trị cao:

1. **Tách danh tính workload:** mỗi dịch vụ/môi trường một OAuth client; gán quyền thấp nhất cần thiết.
2. **Bảo vệ credential lâu dài:** secret manager, quyền đọc hẹp, rotation, audit; ưu tiên cơ chế xác thực bằng khóa/chứng chỉ khi phù hợp.
3. **Giảm quyền của access token:** audience cụ thể, scope hẹp, hạn dùng ngắn; không mở rộng quyền chỉ vì client thuộc mạng nội bộ.
4. **Chỉ tin metadata đã xác minh:** RS không tự phân tích opaque token hoặc tin vào claim do request client tự gửi.
5. **Giới hạn rủi ro trong lúc cache:** TTL rõ ràng, đồng bộ/invalidation thu hồi, quan sát độ trễ và trạng thái cũ.
6. **Bảo vệ kênh truyền và API:** HTTPS, giới hạn truy cập introspection, chống lộ token, kiểm tra quyền trên tenant/resource.

### Những nhầm lẫn dễ gặp

| Nhầm lẫn | Hiểu đúng |
| --- | --- |
| “Client credentials là đăng nhập tài khoản người dùng.” | Đây là grant cấp quyền cho **client/workload**, không tự đại diện người dùng cuối. |
| “Có client secret thì có thể gọi thẳng RS.” | Secret dùng để xác thực với AS; RS cần access token và chính sách riêng. |
| “Client credentials luôn tạo JWT.” | Grant và định dạng token là hai quyết định độc lập; AS có thể cấp opaque token. |
| “Opaque token là chuỗi có thể giải mã để lấy scope.” | RS nhận metadata từ introspection hoặc cơ chế xác minh được AS thỏa thuận. |
| “`active: true` đủ để mở mọi endpoint.” | Cần thêm audience, scope và quyền của client trên đối tượng cụ thể. |
| “Đổi client secret là mọi token cũ lập tức chết.” | Phụ thuộc chính sách AS và trạng thái của những access token đã cấp. |
| “Cache introspection không ảnh hưởng thu hồi.” | Cache có thể chấp nhận trạng thái cũ trong TTL. |
| “AS lỗi mạng thì cứ coi token hợp lệ.” | Lỗi xác minh không chứng minh token active; mặc định fail closed. |

## 12. Tình huống thực hành: Inventory Worker gọi Reports API

**Yêu cầu nghiệp vụ:** Chỉ Inventory Worker tại môi trường production được đọc báo cáo tồn kho trong tenant `tenant-A`. API đích là `https://reports.example.test/`; scope là `reports:read`; không có người dùng tương tác.

**Cấu hình cấp quyền:**

```yaml
client_id: inventory-worker-prod
grant_types:
  - client_credentials
allowed_scopes:
  - reports:read
allowed_audiences:
  - https://reports.example.test/
token_ttl_seconds: 900
# Cấu hình minh họa, không phải schema chuẩn của một sản phẩm AS.
```

**Dòng thời gian kiểm tra:**

1. Worker xác thực với AS và xin token cho Reports API, scope `reports:read`.
2. AS cấp opaque token có hạn 15 phút; lưu trạng thái phù hợp.
3. Worker gọi `GET /v1/reports/inventory?tenant=tenant-A` với bearer token.
4. RS introspect, nhận `active: true`, `client_id=inventory-worker-prod`, scope và audience phù hợp.
5. RS tra chính sách nội bộ: client này có được đọc dữ liệu `tenant-A` hay không. Nếu có, trả báo cáo.
6. Nếu client thay `tenant=tenant-B`, **token vẫn có thể active** nhưng RS từ chối vì client không có quyền đọc tenant B.
7. Khi quản trị viên thu hồi token, introspection tiếp theo trả `active: false`; nếu RS còn cache phản hồi active, yêu cầu có thể tiếp tục được phép đến khi cache hết hạn hoặc bị invalidate.
8. Khi AS không sẵn sàng, RS chỉ dùng cache còn hiệu lực theo chính sách hoặc trả lỗi tạm thời; không tự bỏ qua xác thực.

**Câu hỏi tự kiểm tra:** Nếu cần trả dữ liệu theo danh tính người dùng đang xem trang, có nên tiếp tục sử dụng token client credentials của Inventory Worker hay không? **Không**, vì token này chỉ chứng minh quyền của workload. Cần thiết kế luồng ủy quyền người dùng thích hợp và chính sách phân quyền tương ứng.

## 13. Đối chiếu nhanh với Authorization Code Grant

| Tiêu chí | Client Credentials | Authorization Code với PKCE |
| --- | --- | --- |
| Đối tượng cần cấp quyền | Workload/ứng dụng, theo quyền được cấu hình | Client truy cập tài nguyên theo ủy quyền của người dùng |
| Người dùng tương tác ở luồng cấp token? | Không | Thường có đăng nhập và có thể có consent tùy bối cảnh |
| Thao tác tại authorization endpoint | Không cần | Có: thực hiện authorization request và nhận authorization code |
| Cách xin access token | Client xác thực tại token endpoint với `grant_type=client_credentials` | Đổi authorization code tại token endpoint, dùng PKCE verifier |
| Khi nào phù hợp | Backend cron, machine-to-machine, service accounts | Web/mobile app thay mặt người dùng |
| Token format | Có thể opaque hoặc định dạng khác | Cũng có thể opaque hoặc định dạng khác |

Hai grant có thể cùng dùng một AS và một RS. Khác biệt cốt lõi là **nguồn quyền được cấp và ngữ cảnh chủ thể**, không phải định dạng access token. Trong kiến trúc opaque token, RS vẫn cần introspection và kiểm tra quyền bất kể access token đến từ grant nào.

## 14. Ghi nhớ

Client Credentials Grant là cơ chế **máy gọi máy**: client tự xác thực với Authorization Server, xin access token trong quyền được cấu hình và dùng token để gọi Resource Server. Khi access token là **opaque**, RS không suy ra claim từ chuỗi token mà phải xác minh hiệu lực qua AS hoặc kết quả introspection cache còn hợp lệ.

Triển khai an toàn đòi hỏi quản lý tốt cả **client credential** và **access token**, đồng thời ràng buộc **scope, audience, thời hạn và quyền trên tài nguyên**, hỗ trợ **thu hồi**, chọn TTL cache hợp lý và **không cấp quyền khi không xác minh được token**.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), đặc biệt mục 4.4 (Client Credentials Grant), mục 5.1–5.2 (token endpoint).
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): phản hồi `active` và metadata cho Resource Server.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): cách gửi và bảo vệ bearer token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): tham số `resource` và định danh tài nguyên.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): xác thực client và token ràng buộc chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ví dụ khác về sender-constrained token.
