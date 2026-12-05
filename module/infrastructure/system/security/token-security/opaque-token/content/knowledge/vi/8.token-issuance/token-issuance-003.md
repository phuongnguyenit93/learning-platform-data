# Client credentials grant: cấp opaque access token cho dịch vụ

## Mục tiêu bài học

Sau khi học chủ đề **Client credentials grant** thuộc chương **Token issuance**, bạn có thể:

- Giải thích vì sao OAuth 2.0 cho phép **Client** tự chứng minh danh tính để xin access token khi không có người dùng tương tác.
- Phân biệt **client credentials grant** với authorization code + PKCE, refresh token và cơ chế xác thực người dùng.
- Thực hiện luồng cấp **opaque access token** giữa confidential client và **Authorization Server (AS)**; hiểu dữ liệu cần gửi, phản hồi và các lỗi thường gặp.
- Thiết kế phạm vi **scope**, **audience**, thời gian sống và quyền của workload theo nguyên tắc ít quyền nhất.
- Mô tả việc **Resource Server (RS)** nhận Bearer token và xác minh qua **introspection**; phân biệt trạng thái token với phân quyền nghiệp vụ.
- Áp dụng bảo vệ credential, caching token, thu hồi, xoay khóa, xử lý lỗi và kiểm soát tải cho luồng máy với máy.

## 1. Client credentials grant giải quyết bài toán gì?

Giả sử một dịch vụ **inventory-sync** chạy mỗi đêm và cần đọc thông tin hàng hóa từ **catalog-api**. Đây là công việc tự động: không có người dùng mở trình duyệt, nhập mật khẩu hay xác nhận quyền tại thời điểm job chạy.

OAuth 2.0 cung cấp **client credentials grant** để một **Client có khả năng xác thực an toàn với AS** dùng chính thông tin xác thực của nó để xin access token. Grant này được định nghĩa tại [RFC 6749, mục 4.4](https://www.rfc-editor.org/rfc/rfc6749#section-4.4).

Trong trường hợp điển hình, Client truy cập tài nguyên **dưới danh tính của chính ứng dụng**, không đại diện cho một người dùng vừa đăng nhập. RFC cũng cho phép sử dụng đối với tài nguyên mà Client được ủy quyền trước theo một thỏa thuận với AS. Cách phân quyền cụ thể vẫn do AS và RS thực thi.

Ví dụ vai trò:

| Vai trò | Thành phần trong tình huống | Công việc |
|---|---|---|
| **Client** | inventory-sync, backend chạy theo lịch | Xác thực với AS, xin token rồi gọi catalog-api. |
| **Authorization Server** | auth.example.test | Xác thực Client; quyết định cấp scope/audience; phát hành token và quản lý trạng thái. |
| **Resource Server** | catalog-api | Nhận Bearer token, xác minh hiệu lực và quyền, bảo vệ dữ liệu hàng hóa. |
| **Resource Owner** | Không tương tác trong luồng này | Nếu có chủ thể ủy quyền, quyền phải được thiết lập trước theo chính sách. |

**Client credentials grant chỉ dành cho confidential client theo RFC 6749**, tức ứng dụng có khả năng bảo vệ credential hoặc dùng phương thức xác thực mạnh mà AS chấp nhận. Ứng dụng JavaScript chạy trong trình duyệt và ứng dụng mobile phân phối cho người dùng **không trở thành confidential client** chỉ nhờ nhúng client secret vào mã.

### Khi nào phù hợp?

- Job backend đồng bộ danh mục, dữ liệu cấu hình hoặc các tác vụ hệ thống đã được cấp quyền.
- Service A gọi Service B trong một hệ thống backend nội bộ hoặc giữa các tổ chức.
- Daemon hoặc worker xử lý hàng đợi cần gọi API theo quyền của workload.
- Automation của một đối tác đã đăng ký, được giới hạn quyền và API đích.

**Không dùng grant này để giả làm người dùng** khi nghiệp vụ đòi quyền hoặc danh tính của một người dùng cụ thể. Một token mang định danh ứng dụng không tự chứng minh “người dùng A đã đồng ý cho hành động B”.

## 2. Client credentials khác những luồng OAuth khác ra sao?

| Tiêu chí | Client credentials | Authorization code + PKCE | Refresh token grant |
|---|---|---|---|
| Cần trình duyệt/điều hướng người dùng? | Không. | Có luồng ủy quyền qua trình duyệt trong trường hợp phổ biến. | Không ở thời điểm refresh, vì đã có phiên/token được cấp từ trước. |
| Ai là bên được xác thực ở token endpoint? | **Client**; thường là backend. | Client khi áp dụng; PKCE ràng buộc authorization code với yêu cầu ban đầu. | Client khi áp dụng và refresh token được kiểm tra. |
| Đầu vào chính | grant_type=client_credentials, Client authentication, scope/resource nếu có. | authorization code, code_verifier, redirect_uri và Client authentication nếu cần. | grant_type=refresh_token và refresh token được cấp trước đó. |
| Access token đại diện cho | Thường là chính Client/workload. | Quyền đã được cấp trong ngữ cảnh ủy quyền của người dùng hoặc chủ thể khác. | Quyền tương ứng với grant đã cấp trước. |
| Refresh token? | Theo RFC 6749, phản hồi **SHOULD NOT** chứa refresh token. | Có thể được cấp tùy chính sách. | Có thể được xoay vòng/cấp lại theo chính sách. |
| Rủi ro chính | Lộ credential Client dẫn tới xin token mới. | Chặn code, cấu hình redirect sai, lộ token ở Client. | Lộ hoặc phát lại refresh token. |

Client credentials **không phải** một phương thức đăng nhập tương tác và **không sinh ID token theo mặc định**. Nếu cần xác thực người dùng cho giao diện, phải chọn luồng và giao thức đúng, thường có **OpenID Connect** khi cần nhận dạng người dùng.

## 3. Điều kiện trước khi cấp token

AS cần có bản đăng ký của workload hoặc cơ chế quản lý Client tương đương. Những cấu hình quan trọng:

| Thuộc tính | Ví dụ | Công dụng |
|---|---|---|
| **client_id** | inventory-sync | Định danh Client. Đây không phải thông tin bí mật. |
| **Phương thức xác thực Client** | client_secret_basic, private_key_jwt hoặc mTLS theo khả năng AS | Để AS biết request token thực sự đến từ Client đã đăng ký. |
| **Grant được phép** | client_credentials | AS chỉ cho dùng grant đã phê duyệt. |
| **Scope tối đa** | catalog:read | Giới hạn hành động Client có thể xin. |
| **Resource/audience** | https://api.example.test/catalog | Giới hạn token cho API đích; cách ánh xạ phụ thuộc AS. |
| **Thời hạn access token** | 600 giây | Giới hạn thời gian tồn tại của access token. |
| **Chính sách thu hồi/audit** | Theo workload, Client hoặc token | Cho phép giám sát và ngừng cấp/sử dụng token khi cần. |

**client_id là tên định danh, không phải bằng chứng xác thực.** Trong mô hình dùng client secret, credential chỉ có thể được bảo vệ ở backend: kho bí mật chuyên dụng, biến môi trường được kiểm soát và phân quyền chạy ứng dụng. Trong hệ thống lớn, có thể dùng **mTLS** hoặc **JWT client assertion** để giảm rủi ro secret tĩnh. Mọi phương thức phải do AS hỗ trợ và cấu hình đúng.

Nếu một service có nhiều workload hoặc môi trường khác nhau, nên đăng ký định danh/credential riêng phù hợp nhu cầu để phân biệt quyền, audit, cấp lại và thu hồi. Không dùng chung một secret rộng quyền cho mọi hệ thống nếu có thể tách biệt.

## 4. Luồng cấp opaque access token từng bước

### 4.1. Sơ đồ trình tự

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Confidential Client (inventory-sync)
    participant AS as Authorization Server
    participant RS as Resource Server (catalog-api)

    C->>AS: POST /token với client_credentials<br/>và xác thực Client
    AS->>AS: Xác thực Client, kiểm tra grant<br/>scope, resource và chính sách
    AS->>AS: Tạo opaque access token<br/>và lưu metadata/trạng thái
    AS-->>C: access_token, token_type,<br/>expires_in, scope nếu có
    C->>RS: GET /catalog/items<br/>Authorization: Bearer <token>
    RS->>AS: POST /introspect<br/>với credential riêng của RS
    AS-->>RS: active, client_id,<br/>scope, aud, exp...
    RS->>RS: Kiểm tra token + quyền API + chính sách tài nguyên
    RS-->>C: Dữ liệu catalog hoặc lỗi phù hợp
~~~

**Hai lần xác thực khác nhau:** Client xác thực **tại token endpoint để xin token**, còn RS xác thực **tại introspection endpoint để hỏi trạng thái token**. Không đưa credential introspection của RS cho Client và không đồng nhất hai loại credential.

### 4.2. Bước 1 — Client xác thực và gửi token request

Ví dụ request sử dụng **client_secret_basic** và scope **catalog:read**. Tham số **resource** minh họa [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707), chỉ dùng nếu AS hỗ trợ:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-encoded-client-id-and-secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=catalog%3Aread&resource=https%3A%2F%2Fapi.example.test%2Fcatalog
~~~

Thông tin Basic được minh họa bằng placeholder. Trong triển khai thật, **client_id và client_secret phải được mã hóa theo quy tắc form-encoding dành cho Basic client authentication trong RFC 6749**, ghép theo dấu hai chấm, rồi Base64. **Base64 không phải mã hóa bảo mật**; bắt buộc dùng TLS và bảo vệ secret tại Client.

Tham số:

- **grant_type=client_credentials:** bắt buộc cho grant này.
- **scope:** tùy chọn theo giao thức, nhưng thường nên chỉ rõ quyền tối thiểu Client cần; AS có thể áp dụng scope mặc định nếu request không chứa scope.
- **resource:** tùy chọn theo RFC 8707 để chỉ rõ tài nguyên đích. Một số sản phẩm có tham số audience riêng; không coi nó là tham số chuẩn bắt buộc trong mọi AS.
- **Authorization:** thể hiện xác thực Client. Có thể thay bằng phương thức AS hỗ trợ như **private_key_jwt** hoặc **mTLS**; khi thay, body và chi tiết xác thực tương ứng cũng thay đổi.

**Không gửi client_secret trong URL**, mã nguồn công khai, log, clipboard chia sẻ hoặc công cụ quan sát chứa dữ liệu request thô.

### 4.3. Bước 2 — Authorization Server đánh giá yêu cầu

AS không nên cấp token chỉ vì request chứa client_id hợp lệ. Các bước kiểm tra điển hình:

1. Xác thực đúng **Client** theo phương thức đăng ký; bảo đảm credential chưa hết hiệu lực, chưa bị thu hồi và thuộc Client đó.
2. Kiểm tra Client được phép dùng **client_credentials**.
3. Kiểm tra **scope yêu cầu** nằm trong quyền tối đa đã cấp cho Client. Tập quyền cuối cùng có thể ít hơn yêu cầu theo chính sách.
4. Kiểm tra **resource/audience** là API đích hợp lệ và Client được phép xin token cho API đó.
5. Áp dụng giới hạn thời hạn, chính sách chống lạm dụng, ràng buộc theo workload và ràng buộc bên gửi nếu được cấu hình.
6. Phát hành token, ghi metadata/trạng thái phục vụ xác minh, thu hồi và kiểm toán theo mô hình lưu trữ của AS.

Trong mô hình **opaque token**, AS thường tạo một **giá trị có độ ngẫu nhiên cao, khó đoán và không có ý nghĩa với Client/RS**, rồi liên kết giá trị đó với trạng thái và metadata ở phía máy chủ. Việc lưu giá trị token dạng băm để giảm rủi ro rò rỉ từ kho dữ liệu là một lựa chọn thiết kế, nhưng cần triển khai tra cứu, bảo vệ và vòng đời phù hợp.

Một bản ghi logic có thể có:

~~~text
token_handle_hash = HMAC(serverKey, accessToken)
client_id         = inventory-sync
grant_type        = client_credentials
scope             = catalog:read
audience          = https://api.example.test/catalog
issued_at         = 10:00:00
expires_at        = 10:10:00
status            = active
~~~

Đây là **mô hình dữ liệu minh họa**, không phải schema bắt buộc của OAuth hay RFC 7662. Không dùng giá trị ví dụ làm token thật và không khẳng định mọi AS lưu token theo cách này.

### 4.4. Bước 3 — AS trả access token cho Client

Phản hồi thành công thường có dạng:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_4M8vP2nR7sX1qL9hF6",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "catalog:read"
}
~~~

**access_token** là opaque token giả; **token_type** là Bearer; **expires_in** là thời gian sống tính theo giây. Scope có thể được trả nếu khác yêu cầu hoặc theo cách AS thực hiện. AS có thể có trường bổ sung theo hợp đồng sản phẩm.

Theo **RFC 6749 mục 4.4.3**, **refresh token SHOULD NOT được đưa vào phản hồi client credentials**. Khi access token hết hạn, confidential client thường **lặp lại client credentials grant để xin access token mới**. Không triển khai luồng refresh_token nếu AS không cấp refresh token.

Không nên suy ra chủ thể người dùng hoặc ngày hết hạn bằng cách giải mã chuỗi opaque token. Client theo dõi **expires_in** từ phản hồi và để RS xác minh tình trạng token khi sử dụng.

### 4.5. Bước 4 — Client sử dụng token để gọi Resource Server

~~~http
GET /catalog/items HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_4M8vP2nR7sX1qL9hF6
Accept: application/json
~~~

Token chỉ được gửi đến **API đích đáng tin cậy** qua TLS. Không gửi cùng một token sang một API khác hoặc dùng query string như **?access_token=...**. Bearer token trao quyền cho **bất cứ ai đang sở hữu** giá trị hợp lệ trong phạm vi token, nên cần chống lộ token ở mọi chặng.

Client có thể tái sử dụng access token cho nhiều request trong thời gian được phép, nhưng phải giới hạn việc tái sử dụng theo **Client, AS, audience/resource, scope và ngữ cảnh bảo mật**.

## 5. Resource Server xác minh token được cấp bằng client credentials

Khác với bước xin token, **Resource Server không cần biết client secret** để nhận Bearer token. Với opaque access token, RS thường gửi token tới **introspection endpoint** của AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_4M8vP2nR7sX1qL9hF6&token_type_hint=access_token
~~~

RS sử dụng kết nối TLS và endpoint AS được cấu hình tin cậy. Credential introspection dành cho RS **khác với credential mà Client dùng để lấy token**; cách xác thực thực tế phụ thuộc AS.

Ví dụ phản hồi **đang hoạt động**:

~~~json
{
  "active": true,
  "client_id": "inventory-sync",
  "scope": "catalog:read",
  "aud": ["https://api.example.test/catalog"],
  "iss": "https://auth.example.test",
  "exp": 1893456000,
  "token_type": "Bearer"
}
~~~

**active** là trường bắt buộc theo RFC 7662; các trường metadata khác như **client_id**, **scope**, **aud**, **iss**, **exp** là tùy chọn. Ví dụ không có **sub** để nhấn mạnh client credentials thường không gắn với một người dùng. Một số AS có thể trả **sub** là định danh Client hoặc một chủ thể kỹ thuật; RS phải hiểu theo hợp đồng AS, **không tự coi sub là user ID**.

Nếu token không hoạt động, không tồn tại, hết hạn, bị thu hồi hoặc AS không tiết lộ chi tiết cho RS, phản hồi có thể chỉ là:

~~~json
{"active": false}
~~~

Đừng nhầm **HTTP 200 từ introspection endpoint** với việc token hợp lệ. RS phải kiểm tra **active === true** và thực thi mọi chính sách còn lại.

### Scope, audience và phân quyền tài nguyên

| Ràng buộc | Ví dụ | RS cần làm gì |
|---|---|---|
| **Trạng thái token** | active=true | Chỉ tiếp tục khi AS xác nhận trạng thái hợp lệ trong ngữ cảnh tin cậy. |
| **Audience** | https://api.example.test/catalog | Chỉ chấp nhận token dành cho chính API được gọi. |
| **Scope** | catalog:read | Chỉ cho phép thao tác có scope đã cấp; không nâng quyền từ Client. |
| **Hạn token** | exp | Không chấp nhận token hết hạn và không cache quá thời hạn. |
| **Danh tính workload** | client_id=inventory-sync | Ánh xạ Client với quyền dịch vụ; không đánh đồng với người dùng. |
| **Chính sách đối tượng** | Chỉ được đọc danh mục tenant-A | Kiểm tra Client có được truy cập dữ liệu thuộc tenant đó hay không. |

**Ví dụ:** Token **active: true**, có **catalog:read** và đúng audience vẫn có thể bị từ chối ở **GET /tenant-B/catalog** nếu workload **inventory-sync** chỉ được phép đọc tenant-A.

Nếu AS không trả một metadata mà chính sách RS bắt buộc phải có, RS chỉ được dùng **ràng buộc đáng tin cậy đã thiết kế trước** hoặc phải từ chối. Không coi scope hay audience bị thiếu là “không giới hạn”.

### Mã giả xử lý tại RS

~~~text
authorizeCatalogRequest(request):
    token = extractBearerFromAuthorizationHeader(request)
    if token missing:
        return 401 with Bearer challenge

    try:
        metadata = introspectOrReadApprovedLiveCache(token, "catalog-api")
    catch AS_timeout or malformed_response or dependency_unavailable:
        return 503 Service Unavailable  // không tự cho qua

    if metadata.active is not exactly true:
        return 401 invalid_token

    if metadata.exp exists and now >= metadata.exp:
        return 401 invalid_token

    if not audienceMatchesTrustedBinding(metadata, "catalog-api"):
        return 401 invalid_token

    if not hasScope(metadata, "catalog:read"):
        return 403 insufficient_scope

    principal = resolveWorkloadIdentity(metadata.client_id, metadata)
    if not workloadMayReadTenant(principal, request.tenantId):
        return 403 Forbidden

    return processRequest()
~~~

Ví dụ sử dụng **catalog-api** làm tên logic của audience ở RS, có thể được ánh xạ tới URI **https://api.example.test/catalog** trong hợp đồng AS/RS. Việc ánh xạ này phải do cấu hình tin cậy, không phải do Client tự tuyên bố.

## 6. Quản lý vòng đời access token tại Client

Với client credentials, **xin lại access token bằng Client authentication** thường thay thế refresh token. Cần phân biệt hai loại credential:

- **Client credential:** secret, khóa riêng hoặc chứng chỉ dùng để AS xác thực Client; có thể tồn tại dài hơn và phải được lưu bảo mật, luân chuyển/thu hồi theo quy định.
- **Access token:** thông tin ủy quyền có thời gian sống ngắn hơn, được Client gửi cho RS; có thể bị thu hồi trước hạn.

**Không gửi client credential cho RS thay access token.** Cũng không gửi access token vào token endpoint để giả làm Client authentication.

### 6.1. Xin token mới trước khi hết hạn

Ví dụ AS trả **expires_in = 600 giây**. Client có thể lưu thời điểm nhận token và dùng khoảng đệm phù hợp, chẳng hạn xin token mới trước hạn 30 giây để tránh request đang chạy chạm thời điểm hết hạn. Khoảng đệm là **cấu hình vận hành**, không phải một giá trị cố định của RFC.

~~~text
10:00:00  Xin token thành công, expires_in=600
10:00:10  Gọi catalog-api bằng token còn hạn
10:09:30  Bắt đầu xin token mới bằng client_credentials
10:09:31  AS cấp opaque token mới
10:09:31  Dùng token mới cho các request tiếp theo
10:10:00  Token cũ hết hạn tự nhiên nếu chưa bị thu hồi
~~~

Nếu Client nhận token mới nhưng token cũ vẫn còn thời hạn, điều đó **không tự thu hồi** token cũ. Các token đã cấp có thể cùng còn hoạt động nếu AS không có chính sách thay thế/thu hồi.

### 6.2. Cache token ở đâu và theo khóa nào?

Một Client có lượng request lớn nên **tái sử dụng token còn hợp lệ** để tránh gửi request xin token tới AS mỗi lần gọi API. Một cache hợp lý cần:

- Chỉ cache ở **môi trường tin cậy**; bảo vệ token trong bộ nhớ hoặc kho bí mật thích hợp.
- Phân tách theo **AS, client_id, resource/audience, tập scope, chính sách xác thực và tenant** nếu có; tránh dùng token được cấp cho API A tại API B.
- Tính thời gian hết hạn bằng **expires_in** và đồng hồ thời gian trôi đáng tin, có khoảng đệm cho mạng và sai lệch đồng hồ.
- **Gộp các lần xin token đồng thời** cho cùng một khóa cache để tránh hàng trăm worker cùng gọi token endpoint khi token hết hạn.
- Không trả lại token hết hạn từ cache và không tiếp tục dùng token đã bị RS từ chối là **invalid_token**.
- Hạn chế log, metric, tracing và crash dump chứa access token hoặc Client credential.

**Cache token ở Client** là một vấn đề khác với **cache kết quả introspection tại RS**. RS cache **active: true** quá lâu có thể chấp nhận token đã bị AS thu hồi; cần giới hạn TTL theo yêu cầu bảo mật.

### 6.3. Mã giả quản lý token ở Client

~~~text
getAccessToken(resource, scopes):
    key = (trustedAS, clientIdentity, resource, canonicalScopes(scopes))

    existing = tokenCache.get(key)
    if existing exists and now < existing.renewBefore:
        return existing.token

    with singleFlightLock(key):
        existing = tokenCache.get(key)
        if existing exists and now < existing.renewBefore:
            return existing.token

        response = requestTokenFromTrustedAS(
            grant_type = "client_credentials",
            client_authentication = configuredServerSideMethod,
            resource = resource,
            scope = scopes
        )

        validateTokenResponse(response)
        tokenCache.replace(key, token = response.access_token,
                           expires = now + response.expires_in,
                           renewBefore = expires - safeMargin)
        return response.access_token
~~~

Mã giả giả định AS trả **expires_in** và dùng một đồng hồ thích hợp. Đối với Client thật cần xử lý thời điểm nhận/hoàn tất response, đồng hồ, tranh chấp khi cache chia sẻ, giới hạn thời gian chờ và lỗi cấp token. Không tự phát minh thời hạn vô hạn nếu AS không trả TTL.

## 7. Lỗi cấp token và cách xử lý

Không phải token endpoint nào cũng luôn cấp token. Lỗi ở **AS** khác với lỗi khi **RS xử lý access token**.

### 7.1. Lỗi token endpoint

| Tình huống | Lỗi/HTTP thường gặp | Cách xử lý |
|---|---|---|
| Client secret sai, khóa/chứng chỉ không hợp lệ | **invalid_client**; HTTP 401 thường được dùng khi phù hợp phương thức xác thực. | Kiểm tra cấu hình, rotate credential hoặc xử lý sự cố xác thực; không retry vô hạn bằng secret sai. |
| Client không được phép dùng grant | **unauthorized_client**; thường HTTP 400. | Cập nhật đăng ký/quyền AS, không đổi bừa grant ở Client. |
| Sai/thiếu tham số grant_type | **invalid_request** hoặc **unsupported_grant_type**; thường HTTP 400. | Sửa request theo giao thức và cấu hình AS. |
| Xin scope không hợp lệ hoặc vượt quyền | **invalid_scope**; thường HTTP 400. | Điều chỉnh scope đã được phê duyệt; không tự “nâng quyền”. |
| Tài nguyên đích không hợp lệ khi dùng RFC 8707 | **invalid_target** khi AS hỗ trợ cơ chế này. | Kiểm tra resource URI và quyền được cấp. |
| AS quá tải, 429, 5xx hoặc timeout | Lỗi phụ thuộc/transient, tùy AS. | Timeout, backoff và retry có giới hạn; quan sát sức khỏe AS. |

Ví dụ phản hồi token endpoint khi scope yêu cầu không được cấp:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_scope"}
~~~

Mã và nội dung cụ thể phụ thuộc tình huống; không nên coi mọi lỗi AS là **invalid_client** hoặc yêu cầu operator liên tục tạo secret mới.

### 7.2. Lỗi ở Resource Server

| Trường hợp RS gặp | Phản hồi thường phù hợp | Client nên làm |
|---|---|---|
| Bearer token thiếu hoặc không hợp lệ | **401 Unauthorized**, có thể kèm **invalid_token**. | Kiểm tra request; xin lại token nếu được phép, thử lại có giới hạn. |
| Token active nhưng thiếu scope | **403 Forbidden**, có thể kèm **insufficient_scope**. | Không lặp lại với token cùng quyền; cần thay đổi cấp quyền theo quy trình. |
| Token active nhưng Client không được phép truy cập tài nguyên | **403** hoặc **404** theo chính sách API. | Tôn trọng phân quyền, không tự tăng scope. |
| RS không xác minh được vì introspection timeout/AS lỗi | Có thể **503 Service Unavailable**. | Retry có backoff và đảm bảo tính an toàn của request. |

**Client credentials token đã hết hạn**: Client có thể xin access token khác bằng grant **client_credentials**, sau đó thử lại request phù hợp. Nhưng một vòng lặp **401 → xin token mới → 401** không giới hạn vừa tốn tài nguyên, vừa có thể che giấu sai audience/scope hoặc cấu hình AS.

**403 thiếu scope:** Client cần xin phép thay đổi quyền đã đăng ký hoặc sửa yêu cầu API theo quy trình. Tự xin lại bằng cùng grant và cùng scope **không khắc phục thiếu quyền**.

**503 từ RS:** đó có thể là sự cố introspection. Client không nên mặc định credential của chính mình sai, hoặc tự động chuyển sang URL AS/RS khác chưa được cấu hình tin cậy.

## 8. Thu hồi token và xoay Client credential

### 8.1. Thu hồi access token

AS có thể ngừng công nhận access token trước khi hết hạn, ví dụ khi một workload bị xâm nhập. Nếu AS hỗ trợ **OAuth 2.0 Token Revocation** ([RFC 7009](https://www.rfc-editor.org/rfc/rfc7009)), Client được phép có thể yêu cầu thu hồi token theo cơ chế đã cấu hình.

~~~http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

token=opq_4M8vP2nR7sX1qL9hF6&token_type_hint=access_token
~~~

AS xác thực Client và xử lý yêu cầu theo chính sách. **HTTP 200 từ revocation endpoint không đảm bảo mọi RS đã nhận biết thu hồi tức thời**. Nếu RS đang cache introspection **active: true**, token cũ có thể tiếp tục được chấp nhận cho đến khi cache hết hạn hoặc cache được xóa qua cơ chế tin cậy.

### 8.2. Vô hiệu hóa Client secret không tự vô hiệu hóa access token

Nếu Client secret bị lộ, AS có thể chặn việc **xin token mới** bằng credential cũ. Nhưng access token đã cấp trước đó vẫn có thể còn hiệu lực nếu chưa được thu hồi hoặc hết hạn.

Vì vậy, khi ứng phó lộ credential cần xét cả:

1. **Ngừng cấp mới:** vô hiệu credential bị lộ, cấp/luân chuyển credential an toàn và cập nhật Client.
2. **Access token đã cấp:** thu hồi token/phiên hoặc thiết lập cơ chế RS từ chối trước hạn khi cần.
3. **Quyền và audience:** kiểm tra lại scope tối đa, API mà Client có thể truy cập và các thay đổi bất thường.
4. **Đồng bộ trạng thái:** đảm bảo AS replica và RS biết trạng thái mới trong thời hạn đã cam kết.
5. **Audit:** truy dấu sự kiện cấp token và sử dụng API bằng dữ liệu an toàn, không lưu secret/token thô.

Đặc biệt, **Bearer token không chứng minh Client nào đang giữ nó**. Một bên đánh cắp Bearer access token có thể sử dụng token đến khi hết hạn hoặc bị RS từ chối. Nếu yêu cầu mạnh hơn, có thể cân nhắc **mTLS-bound access token** ([RFC 8705](https://www.rfc-editor.org/rfc/rfc8705)) hoặc **DPoP** ([RFC 9449](https://www.rfc-editor.org/rfc/rfc9449)) khi AS/RS/Client hỗ trợ và triển khai đúng, để ràng buộc token với bằng chứng sở hữu khóa.

## 9. Giới hạn cache introspection và khả năng chịu lỗi

Opaque token khiến RS thường phải dựa vào AS để biết hiệu lực. Nếu RS gọi introspection cho mọi request, tải và độ trễ có thể tăng; cache kết quả giúp giảm tải, nhưng tạo **cửa sổ chấp nhận token đã bị thu hồi**.

Giả sử RS introspect lúc **10:00:00**, được trả **active: true** và cache trong **30 giây**. AS thu hồi token lúc **10:00:05**. Trong thiết kế chỉ kiểm tra khi cache hết hạn, RS có thể tiếp tục chấp nhận token cũ đến **10:00:30**, tức gần **25 giây** sau khi thu hồi, miễn các kiểm tra khác đều đạt.

Khi AS trả **exp**, TTL cache phải hữu hạn và không vượt thời gian token còn hiệu lực:

~~~text
remaining = max(0, exp - now)
introspectionCacheTTL = min(configuredMaximumTTL, remaining)
~~~

Nếu không có exp, dùng TTL ngắn và hữu hạn theo hợp đồng AS/RS; không coi token có hiệu lực vô hạn. Cache cần tách theo AS, RS, tenant và ngữ cảnh quyền introspection khi AS có thể trả metadata khác nhau cho những bên hỏi.

**Khi AS không phản hồi và không còn kết quả introspection hợp lệ**, RS cần xử lý theo chính sách **fail closed**: không cấp quyền cho request không xác minh được; có thể trả 503. Nếu cho phép dùng cache quá hạn trong sự cố, đây là quyết định rủi ro riêng phải được giới hạn rõ ràng, đặc biệt với API nhạy cảm.

Trong khi đó, **Client** có thể tiếp tục dùng một access token của chính nó **vẫn còn thời hạn được thông báo** khi token endpoint AS tạm lỗi; nhưng RS mới là bên quyết định có chấp nhận token hay không. Nếu Client không còn token còn hiệu lực, nó không thể xin token mới cho đến khi AS phục hồi hoặc có cơ chế đã được phê duyệt.

### Vận hành dịch vụ nhiều instance

- Cache tại Client theo đúng resource/scope, dùng cơ chế **single-flight** hoặc gộp yêu cầu khi nhiều worker cùng xin token.
- Giới hạn **timeout, retry, backoff, circuit breaker** cho token endpoint và introspection.
- Bảo đảm mỗi RS áp dụng cùng chính sách audience/scope và giới hạn cache thu hồi.
- Giám sát token issuance success/error, độ trễ token endpoint, tỷ lệ 401/403/503, cache hit và thời gian nhận biết thu hồi.
- Dùng request ID, client ID và endpoint làm ngữ cảnh log; **không ghi access token, client secret hoặc Authorization header nguyên văn**.

## 10. Chọn client credentials đúng ngữ cảnh

### Tình huống A — Job đồng bộ danh mục

**inventory-sync** cần đọc catalog-api. Đăng ký một confidential client chỉ có **catalog:read** và audience catalog, AS phát opaque token sống 10 phút. Job cache token và dùng lại khi còn hạn. RS introspect, kiểm tra **active**, audience, scope và quyền tenant.

Nếu job bị xâm nhập, AS vô hiệu hóa Client credential để chặn cấp mới, đồng thời thu hồi các access token đang hoạt động nếu yêu cầu nghiệp vụ. Hệ thống đo được thời gian cho tới khi mọi RS từ chối token cũ.

### Tình huống B — Dịch vụ gửi hóa đơn

**billing-worker** cần gửi hóa đơn qua billing-api với scope **invoice:send**. Nó **không nên tái sử dụng token catalog:read** hoặc token audience catalog. Mỗi workload có định danh và quyền đã đăng ký, bảo đảm sai cấu hình ở một dịch vụ không tự cấp quyền cho dịch vụ khác.

### Tình huống C — SPA muốn gọi API thay người dùng

Một ứng dụng frontend muốn lấy dữ liệu tài khoản cá nhân. SPA là public client; nhúng secret để gọi client_credentials vừa làm lộ Client credential, vừa khiến token đại diện cho ứng dụng thay vì người dùng. Nếu nghiệp vụ cần quyền của người dùng, nên chọn **authorization code + PKCE** (và OpenID Connect nếu cần nhận dạng người dùng) hoặc kiến trúc backend phù hợp. Đây **không phải trường hợp áp dụng client credentials trực tiếp tại SPA**.

### Tình huống D — API yêu cầu quyền theo từng tenant

Workload có token audience catalog-api và scope catalog:read vẫn phải được RS kiểm tra quyền tới tenant cụ thể. Client credentials không thay thế ACL, policy engine hay kiểm soát dữ liệu. Nếu quyền tenant thay đổi, AS/RS cần thiết kế cơ chế cập nhật và thu hồi có hiệu lực trong thời gian yêu cầu.

## 11. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Client credentials là cách đăng nhập người dùng không cần mật khẩu.” | Đây là grant để **confidential client** xin token theo quyền workload, không phải đăng nhập người dùng. |
| “Có client_id là đủ để xin access token.” | AS phải **xác thực Client**, kiểm tra grant và chính sách quyền. |
| “SPA có client_secret trong mã là confidential client.” | Secret của ứng dụng công khai có thể bị trích xuất; không an toàn. |
| “Token cấp bằng client_credentials luôn có sub là user ID.” | Không có người dùng tương tác; sub nếu được trả phải theo hợp đồng AS, có thể là danh tính kỹ thuật. |
| “Client credentials luôn trả refresh token.” | RFC 6749 quy định refresh token **SHOULD NOT** được đưa vào phản hồi. |
| “Opaque token phải tự giải mã để biết hết hạn.” | Client dựa vào token response; RS dùng introspection/nguồn trạng thái tin cậy. |
| “Client secret và access token là cùng một loại bí mật.” | Client secret xác thực khi **xin token**; access token được **trình cho API**. |
| “AS trả token thì RS phải cho phép mọi API.” | RS còn kiểm tra **active, audience, scope và phân quyền tài nguyên**. |
| “Thay client secret làm token cũ mất hiệu lực ngay.” | Cần chính sách riêng đối với access token đã phát hành. |
| “HTTP 200 của introspection nghĩa là được phép.” | **active: false** cũng có thể đi kèm HTTP 200; RS phải đọc trạng thái. |
| “Client credentials dùng cùng token cho mọi service.” | Phải giới hạn và phân tách theo **audience/resource, scope và quyền đã cấp**. |
| “AS lỗi thì RS có thể bỏ qua kiểm tra.” | Khi không có kết quả còn hạn đáng tin, RS phải xử lý lỗi an toàn, không cấp quyền. |

## 12. Câu hỏi tự kiểm tra

1. Điều kiện nào khiến **client credentials** phù hợp hơn **authorization code + PKCE**? Hãy nêu một ví dụ không phù hợp.
2. Vì sao **client_id** không đủ để xác thực Client ở token endpoint? Những phương thức xác thực nào có thể thay client_secret_basic?
3. Khi xin token, **scope=catalog:read** và **resource=https://api.example.test/catalog** giải quyết hai câu hỏi bảo mật khác nhau như thế nào?
4. AS trả access token với **expires_in=600** và không trả refresh token. Client nên làm gì khi gần hết hạn?
5. Tại sao một token **active: true** nhưng có audience của API khác vẫn phải bị catalog-api từ chối?
6. Nếu token cấp bằng client_credentials không có sub, RS nên nhận diện workload bằng thông tin nào? Tránh suy luận điều gì?
7. AS thu hồi access token ngay sau khi RS cache **active: true** trong 60 giây. Thời gian chấp nhận token sau thu hồi có thể bị ảnh hưởng như thế nào?
8. Client secret bị lộ và đã được xoay vòng. Tại sao vẫn cần kiểm tra những access token đã phát hành?
9. Khi Client nhận **401 invalid_token** so với **403 insufficient_scope**, cách phản ứng nên khác nhau ra sao?
10. API cần thu hồi token trên mọi RS trong tối đa 5 giây. Những thành phần nào cần giới hạn độ trễ và kiểm thử?
11. Hãy mô tả sự khác nhau giữa **credential của Client tại token endpoint** và **credential của RS tại introspection endpoint**.
12. Tại sao **client credentials grant** không thay thế kiểm tra quyền đối với tenant hoặc tài nguyên cụ thể?

**Ghi nhớ:** Client credentials grant dành cho **confidential client** cần tự xác thực để lấy access token cho nghiệp vụ không có người dùng tương tác. Với **opaque token**, AS cấp và quản lý trạng thái, Client bảo vệ/reuse token theo thời hạn, còn RS xác minh qua introspection và thực thi **scope, audience, quyền dữ liệu**. Chất lượng thiết kế phụ thuộc thêm vào **quyền tối thiểu, bảo vệ Client credential, vòng đời/thu hồi, cache và cách xử lý lỗi**.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework, mục 4.4 Client Credentials Grant](https://www.rfc-editor.org/rfc/rfc6749#section-4.4)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
