# Luồng giữa các thành phần trong hệ thống opaque access token

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Vẽ và giải thích luồng trao đổi giữa **Resource Owner**, **Client**, **Authorization Server (AS)** và **Resource Server (RS)** trong OAuth 2.0.
- Phân biệt **luồng cấp quyền/cấp token**, **luồng gọi API**, **luồng introspection** và **luồng thu hồi token**; chỉ ra thành phần khởi tạo từng thao tác.
- Mô tả cách Client sử dụng **opaque access token** mà không cần giải mã, còn RS hỏi AS về trạng thái token theo RFC 7662.
- Chỉ rõ bước kiểm tra **active**, **scope**, **audience**, **thời hạn** và **phân quyền nghiệp vụ**, cũng như trách nhiệm của từng thành phần.
- Xác định các ranh giới tin cậy, điểm đặt thông tin xác thực, dữ liệu không được tiết lộ và tác động của **cache**, **thu hồi** và **lỗi kết nối**.
- Áp dụng luồng đầy đủ vào một API thực tế, bao gồm trường hợp được phép, bị từ chối và AS tạm thời không khả dụng.

## 1. Toàn cảnh kiến trúc

Trong OAuth 2.0, **Client** là ứng dụng cần quyền sử dụng tài nguyên. **Authorization Server** xác thực và cấp quyền theo luồng phù hợp, phát hành access token. **Resource Server** là API sở hữu tài nguyên được bảo vệ, nhận access token từ Client và quyết định có phục vụ request hay không.

**Resource Owner** thường là người dùng có thẩm quyền đối với tài nguyên; vai trò này xuất hiện rõ trong các luồng có ủy quyền người dùng. Với một số grant như **client credentials**, có thể không có người dùng tương tác ở thời điểm cấp token.

| Thành phần | Ví dụ | Trách nhiệm chính | Không nên làm |
|---|---|---|---|
| **Resource Owner** | Người dùng mua hàng | Cho phép Client truy cập tài nguyên khi luồng và chính sách yêu cầu. | Gửi mật khẩu trực tiếp cho ứng dụng bên thứ ba để thay thế luồng OAuth. |
| **Client** | Ứng dụng web hoặc mobile | Xin token, giữ token, gửi token tới API đúng đích, xử lý hết hạn và lỗi. | Tự suy đoán quyền, chủ thể hoặc thời hạn từ chuỗi opaque token. |
| **Authorization Server (AS)** | auth.example.test | Cấp token, quản lý trạng thái và chính sách, cung cấp introspection khi triển khai. | Công khai introspection endpoint cho mọi bên mà không kiểm soát quyền truy cập. |
| **Resource Server (RS)** | orders-api | Xác minh token qua nguồn tin cậy, thực thi scope, audience và phân quyền tài nguyên. | Tin Client tự tuyên bố token hợp lệ; chỉ kiểm tra token rồi bỏ qua quyền nghiệp vụ. |

**Opaque access token** là token mà bên nhận phải coi là giá trị không thể diễn giải trực tiếp. Một AS có thể phát hành chuỗi ngẫu nhiên và giữ metadata ở phía máy chủ; RS tra cứu qua **token introspection**. Đây là mô hình phổ biến, nhưng định nghĩa opaque không bắt buộc token phải có định dạng chuỗi cụ thể.

~~~mermaid
flowchart LR
    U["Resource Owner<br/>Người dùng"] -->|"Tương tác cấp quyền khi cần"| C["Client<br/>shopping-web"]
    C -->|"Authorization / token request"| AS["Authorization Server<br/>auth.example.test"]
    AS -->|"Access token"| C
    C -->|"API request + Bearer token"| RS["Resource Server<br/>orders-api"]
    RS -->|"Token introspection"| AS
    AS -->|"Trạng thái và metadata"| RS
    RS -->|"API response hoặc từ chối"| C
~~~

Có **hai ranh giới** cần nhìn riêng:

1. **Client ↔ AS và Client ↔ RS:** Client xin quyền và sử dụng token; đây không phải kênh để Client tự quyết token có được phép hay không.
2. **RS ↔ AS:** Các thành phần backend tin cậy kiểm tra token. RS xác thực với introspection endpoint và kiểm soát response trước khi dùng để cấp quyền.

Một hệ thống có thể đóng **nhiều vai trò** trong các tương tác khác nhau: backend của ứng dụng vừa là Client khi gọi orders-api, vừa là RS khi phục vụ một API khác. Vai trò được xác định theo **từng yêu cầu**, không phải cố định theo tên máy chủ.

## 2. Bốn luồng cần phân biệt

| Luồng | Bên khởi tạo | Bên nhận | Kết quả |
|---|---|---|---|
| **Ủy quyền và cấp token** | Client và người dùng khi áp dụng | AS | Client nhận access token cùng metadata như thời hạn và scope được cấp. |
| **Sử dụng token** | Client | RS | Request API có Bearer token được gửi tới tài nguyên được bảo vệ. |
| **Introspection** | RS | AS | RS nhận kết quả trạng thái **active** và metadata được phép. |
| **Thu hồi token** | Client/thành phần được phép | AS | AS xử lý yêu cầu chấm dứt hiệu lực token theo chính sách. |

**Introspection không phải cấp token, và thu hồi không phải introspection.** AS có thể trả **active: true** khi token vẫn hoạt động; request vẫn bị RS từ chối nếu token thiếu scope, sai audience hoặc chủ thể không có quyền đối với dữ liệu được yêu cầu.

## 3. Luồng đầy đủ: người dùng truy cập đơn hàng

Giả sử hệ thống có:

- **shopping-web:** Client muốn đọc đơn hàng của người dùng;
- **auth.example.test:** Authorization Server;
- **orders-api:** Resource Server tại api.example.test;
- **orders:read:** Scope cần thiết cho thao tác đọc;
- **orders-api:** Audience mong đợi của token;
- **user-42:** Chủ thể được cấp quyền;
- **Đơn hàng 123:** Tài nguyên cần được kiểm tra quyền sở hữu.

Trong ví dụ này, Client dùng **Authorization Code Flow kết hợp PKCE**. Luồng thích hợp với ứng dụng có người dùng tương tác. Với Client chạy trên máy chủ, AS còn có thể yêu cầu xác thực Client tại token endpoint. Sơ đồ không trình bày tất cả các bước của phiên đăng nhập hay consent vì chúng phụ thuộc chính sách AS.

~~~mermaid
sequenceDiagram
    autonumber
    actor U as Resource Owner
    participant C as Client
    participant B as Trình duyệt
    participant AS as Authorization Server
    participant RS as Resource Server

    U->>C: Yêu cầu xem đơn hàng 123
    C->>C: Sinh state, code_verifier và code_challenge
    C->>B: Chuyển đến authorization endpoint
    B->>AS: client_id, redirect_uri, scope, PKCE challenge, state
    AS->>U: Xác thực và yêu cầu chấp thuận nếu cần
    AS-->>B: Redirect với authorization code + state
    B-->>C: Chuyển code về redirect_uri
    C->>C: Kiểm tra state và ngữ cảnh giao dịch
    C->>AS: Đổi code + code_verifier lấy token
    AS-->>C: Opaque access token + token_type + expires_in
    C->>RS: GET /orders/123 + Authorization: Bearer token
    RS->>AS: POST /introspect (token, RS authentication)
    AS-->>RS: active: true, scope, aud, sub, exp...
    RS->>RS: Kiểm tra token, scope, audience và quyền trên đơn 123
    RS-->>C: 200 OK với dữ liệu nếu được phép
    C-->>U: Hiển thị đơn hàng
~~~

### Bước 1 — Client bắt đầu yêu cầu cấp quyền

Client đưa trình duyệt tới **authorization endpoint** của AS, trong đó có **client_id**, **redirect_uri**, **response_type=code**, **scope**, **state** và **PKCE code_challenge**.

~~~http
GET /authorize?response_type=code&client_id=shopping-web&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&scope=orders%3Aread&state=STATE_RANDOM&code_challenge=CHALLENGE&code_challenge_method=S256 HTTP/1.1
Host: auth.example.test
~~~

Giá trị STATE_RANDOM và CHALLENGE ở đây chỉ là placeholder; Client thật phải tạo ngẫu nhiên an toàn và dùng **S256** để tính challenge từ code_verifier.

AS nhận diện Client, xác thực người dùng và áp dụng chính sách cấp quyền. AS có thể yêu cầu người dùng chấp thuận tùy tình huống. **Resource Server chưa tham gia bước này.**

Nếu AS hỗ trợ **Resource Indicators (RFC 8707)**, Client có thể yêu cầu token cho một tài nguyên cụ thể bằng tham số **resource**. Một số AS có tham số audience riêng; không mặc định tham số này là chuẩn chung cho mọi AS.

### Bước 2 — AS trả authorization code và Client đổi code lấy token

AS chuyển trình duyệt về **redirect_uri đã được đăng ký**, kèm code và state. Client kiểm tra **state** tương ứng với yêu cầu đã khởi tạo, sau đó đổi code ở **token endpoint** cùng **code_verifier**.

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=CODE_RECEIVED&redirect_uri=https%3A%2F%2Fshop.example.test%2Fcallback&client_id=shopping-web&code_verifier=ORIGINAL_VERIFIER
~~~

Ví dụ chỉ biểu diễn body của một **public client**. Với **confidential client**, token endpoint có thể yêu cầu xác thực Client bằng cơ chế đã đăng ký như client_secret_basic hoặc private_key_jwt, ngoài PKCE. Các giá trị truyền trong HTTP thực tế phải được form-encode đúng chuẩn và gửi qua **TLS**.

AS xác minh authorization code, ràng buộc PKCE, redirect URI và các điều kiện cấp quyền, sau đó có thể trả:

~~~json
{
  "access_token": "opq_k7V2mN9xQ4rP1sT8",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

Phản hồi trên **không phải introspection**. AS đang **cấp access token** cho Client. Trường **expires_in** là thời gian sống tính theo giây theo phản hồi cấp token; Client không được tự giải mã opaque token để tìm claim **exp**. Phản hồi có thể có refresh token tùy grant và chính sách, nhưng **không phải lúc nào cũng có**.

### Bước 3 — Client trình access token cho Resource Server

Client gọi API đích:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer opq_k7V2mN9xQ4rP1sT8
Accept: application/json
~~~

Bearer token phải được bảo vệ vì bất kỳ ai sở hữu bản sao hợp lệ đều có thể thử sử dụng nó. Trong ví dụ này, **Client chỉ gửi token cho orders-api**; không gửi cùng token sang billing-api hoặc một máy chủ tùy ý.

Client **không tự gửi kết quả active=true**; Client cũng không quyết định thay Resource Server rằng có quyền xem đơn hàng 123.

### Bước 4 — Resource Server gọi introspection tại Authorization Server

RS nhận Bearer token và kiểm tra theo thiết kế đã cấu hình. Với opaque token, một cơ chế thường dùng là **RFC 7662 OAuth 2.0 Token Introspection**:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_k7V2mN9xQ4rP1sT8&token_type_hint=access_token
~~~

- **token** là tham số bắt buộc, chứa giá trị cần kiểm tra;
- **token_type_hint** là gợi ý tùy chọn, không phải bằng chứng token hợp lệ;
- phương thức xác thực RS với introspection endpoint phải theo cấu hình AS, không nhất thiết là Basic;
- kết nối phải sử dụng **HTTPS/TLS** và RS phải xác minh máy chủ AS;
- RS không lấy URL introspection từ dữ liệu do Client cung cấp.

AS kiểm tra token, trạng thái phiên và các chính sách liên quan. Nếu token đang hoạt động, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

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

Đây là JSON **minh họa**. Theo RFC 7662, **active** là trường bắt buộc; các trường metadata khác có thể vắng mặt tùy AS, loại token và quyền của bên introspect. Thời gian **exp**, nếu trả về, là NumericDate theo giây Unix timestamp.

Nếu token không hoạt động, ví dụ hết hạn, bị thu hồi hoặc không tồn tại, AS thường chỉ trả:

~~~json
{"active": false}
~~~

AS có thể trả **active: false** khi bên hỏi không được biết về token, để tránh tiết lộ chi tiết. **HTTP 200 của introspection chỉ có nghĩa endpoint xử lý được yêu cầu**; RS cần kiểm tra giá trị Boolean của trường **active** để quyết định token có hoạt động hay không.

### Bước 5 — RS tự đánh giá các điều kiện truy cập

Một introspection response **active: true** chỉ cho biết AS xem token đang hoạt động trong ngữ cảnh tra cứu. RS còn phải kiểm tra:

1. **Token còn hiệu lực:** active phải là Boolean **true**, các ràng buộc thời hạn liên quan được thỏa.
2. **Đúng audience:** token thực sự dành cho **orders-api**, không phải API khác.
3. **Đủ scope:** token có **orders:read** để truy cập endpoint đọc.
4. **Danh tính/chủ thể:** xác định chủ thể đáng tin cậy từ AS, khi chính sách yêu cầu.
5. **Phân quyền dữ liệu:** user-42 có thực sự được xem **đơn hàng 123** không?

~~~mermaid
flowchart TD
    A["RS nhận Bearer token"] --> B["Introspect hoặc dùng cache hợp lệ"]
    B --> C{"Có kết quả tin cậy?"}
    C -->|"Không"| D["Không cấp quyền<br/>Xử lý lỗi phụ thuộc"]
    C -->|"Có"| E{"active là true?"}
    E -->|"Không"| F["401 invalid_token"]
    E -->|"Có"| G{"audience, thời hạn hợp lệ?"}
    G -->|"Không"| F
    G -->|"Có"| H{"Có scope cần thiết?"}
    H -->|"Không"| I["403 insufficient_scope"]
    H -->|"Có"| J{"Được phép xem tài nguyên?"}
    J -->|"Không"| K["403/404 theo chính sách"]
    J -->|"Có"| L["Cho phép xử lý API"]
~~~

AS có thể không trả một số trường RS cần. Khi đó, RS **không được tự cho phép** vì thiếu thông tin; chỉ dùng một ràng buộc tin cậy đã thiết kế và cấu hình trước, hoặc từ chối request.

Đặc biệt, scope **orders:read** không đồng nghĩa với quyền đọc **mọi** đơn hàng. Quyền sở hữu và các chính sách theo đối tượng phải được chính **orders-api** thực thi.

### Bước 6 — RS trả kết quả, Client hiển thị

Khi tất cả điều kiện đạt, RS trả dữ liệu; Client hiển thị cho người dùng.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": 123,
  "ownerId": "user-42",
  "status": "delivered"
}
~~~

Dữ liệu chỉ là ví dụ. Nếu bất kỳ điều kiện bắt buộc nào không đạt, RS trả lỗi tương ứng, không tiết lộ token hoặc thông tin nội bộ nhạy cảm trong body/log.

## 4. Luồng khác: Client Credentials giữa hai dịch vụ

Không phải luồng OAuth nào cũng có Resource Owner đang tương tác. Ví dụ dịch vụ **inventory-sync** chạy theo lịch muốn lấy dữ liệu từ **catalog-api** và có thể xác thực an toàn tại token endpoint.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client backend (inventory-sync)
    participant AS as Authorization Server
    participant RS as Resource Server (catalog-api)
    C->>AS: POST /token grant_type=client_credentials<br/>+ xác thực Client
    AS-->>C: Opaque access token
    C->>RS: GET /products + Bearer token
    RS->>AS: Introspection + xác thực RS
    AS-->>RS: active, scope, aud, client_id...
    RS->>RS: Kiểm tra quyền của dịch vụ
    RS-->>C: Trả dữ liệu hoặc từ chối
~~~

Không có bước redirect qua trình duyệt, không có authorization code/PKCE và **không nên diễn giải Client Credentials token là token đại diện cho một người dùng đã đăng nhập**. Token vẫn có thể là opaque; RS vẫn cần kiểm tra trạng thái, scope, audience và chính sách đối với ứng dụng gọi.

Mọi ví dụ về Client Credentials ở đây giả định backend là **confidential client** có thể bảo vệ thông tin xác thực. **SPA và ứng dụng mobile công khai không được coi là confidential chỉ vì có client_secret nhúng trong mã.**

## 5. Luồng khi token hết hạn hoặc bị thu hồi

**Hết hạn** nghĩa là token không còn hợp lệ sau thời gian do AS quy định. **Thu hồi** nghĩa là AS vô hiệu hóa token sớm hơn thời hạn theo chính sách. **Đăng xuất khỏi Client** có thể chỉ xóa phiên local nếu hệ thống không kết hợp thu hồi tại AS.

Ví dụ người dùng báo mất điện thoại. AS cần vô hiệu hóa token hoặc phiên; nếu RS tiếp tục dùng kết quả introspection cũ quá lâu, access token có thể vẫn được chấp nhận tạm thời.

~~~mermaid
sequenceDiagram
    autonumber
    participant RO as Người dùng / hệ thống quản trị
    participant AS as Authorization Server
    participant C as Client giữ token
    participant RS as Resource Server
    RO->>AS: Yêu cầu thu hồi quyền/phiên
    AS->>AS: Ghi nhận trạng thái thu hồi
    C->>RS: Gọi API bằng token cũ
    RS->>AS: Introspection sau khi cache hết hạn
    AS-->>RS: active: false
    RS-->>C: 401 Unauthorized / invalid_token
    C->>C: Ngừng dùng token cũ
    opt Có luồng cấp lại hợp lệ
        C->>AS: Thử làm mới token / ủy quyền lại
        AS-->>C: Token mới hoặc từ chối
    end
~~~

Nếu Client được phép gọi **Token Revocation Endpoint theo RFC 7009**, Client có thể gửi yêu cầu thu hồi tới AS bằng cơ chế xác thực/ủy quyền phù hợp. **RFC 7009 là thao tác thay đổi trạng thái; RFC 7662 là thao tác hỏi trạng thái**. Phản hồi HTTP 200 từ revocation endpoint không tự chứng minh rằng toàn bộ RS đã cập nhật và từ chối token ngay.

### Phân biệt token/phiên bị vô hiệu ở các thành phần

| Nơi xảy ra hành động | Tác động ngay tại nơi đó | Điều cần thêm để mọi RS nhận biết |
|---|---|---|
| **Client xóa access token** | Client không còn chủ động dùng token. | Nếu cần vô hiệu hóa bản sao bị lộ, AS phải quản lý trạng thái hoặc cơ chế thu hồi khác. |
| **AS thu hồi access token** | Trạng thái token ở AS chuyển thành không hoạt động theo chính sách. | RS phải introspect lại hoặc nhận trạng thái thu hồi qua kênh tin cậy. |
| **AS thu hồi refresh token** | Không thể tiếp tục dùng refresh token đó để xin access token mới. | Các access token đã cấp chỉ mất hiệu lực ngay nếu AS/RS có cơ chế liên kết và thực thi tương ứng. |
| **RS nhận active: false** | RS từ chối token trong request đang xử lý. | Các RS khác cần có cơ chế cập nhật trạng thái riêng nếu dùng cache phân tán. |
| **RS cache active: true** | RS có thể tiếp tục tin kết quả cũ đến khi hết TTL cho phép. | TTL hữu hạn, không kéo dài qua hạn token; có thể cần invalidation/sự kiện thu hồi. |

**Không thể đánh giá thời gian thu hồi thực tế chỉ bằng thời gian AS cập nhật một bản ghi.** Phải xét AS replica, cache ở gateway/RS, các vùng triển khai và request đang chạy.

## 6. Caching nằm ở đâu trong luồng?

Một hệ thống có thể có **hai loại cache khác mục tiêu**:

- **Client cache access token** để tái sử dụng token còn hạn, giảm số lần xin token mới.
- **RS cache kết quả introspection** để tránh gọi AS cho mọi request, giảm độ trễ và tải AS.

Đừng nhầm hai loại cache: Client **không có quyền tự biến token vô hiệu thành hợp lệ**; RS **không được tái sử dụng phản hồi introspection vô thời hạn**.

### Ví dụ dòng thời gian thu hồi

Giả sử token còn hiệu lực đến 10:10:00. RS lưu kết quả **active: true** lúc **10:02:00** với TTL cache **30 giây**:

| Thời điểm | Sự kiện | Hành vi RS có thể xảy ra |
|---|---|---|
| 10:02:00 | RS introspect; AS trả active: true. | Cache kết quả tới 10:02:30. |
| 10:02:03 | AS thu hồi token. | AS biết token không còn hoạt động. |
| 10:02:05 | Có request mới đến RS. | RS có thể chấp nhận dựa trên cache còn hạn nếu chính sách cho phép. |
| 10:02:30 | Cache hết hạn; RS phải hỏi lại. | Nhận active: false nếu AS đã cập nhật/đồng bộ. |
| 10:02:31 | Request tiếp theo đến RS. | RS từ chối token. |

Khoảng trễ thu hồi ở ví dụ có thể gần **27 giây** từ khi AS thu hồi tới khi cache hết hạn, cộng thêm độ trễ đồng bộ nếu có. Do đó, TTL phải được chọn theo **mục tiêu thời gian chặn token đã thu hồi**, không chỉ theo hiệu suất.

Khi AS trả **exp** tin cậy, TTL cache phải bị chặn không vượt quá thời gian token còn hợp lệ:

~~~text
remaining = max(0, exp - now)
cacheTTL = min(configuredMaxTTL, remaining)
~~~

Nếu **exp** không được trả, áp dụng TTL hữu hạn theo hợp đồng AS/RS; không được mặc định token còn hiệu lực vô hạn. Kết quả cache cần được phân tách theo AS, RS, tenant và ngữ cảnh truy vấn khi metadata khác nhau giữa các bên hỏi.

### Luồng khi AS lỗi và RS có hoặc không có cache

~~~mermaid
flowchart TD
    A["Request đến RS"] --> B{"Cache introspection<br/>còn hạn, phù hợp ngữ cảnh?"}
    B -->|"Có"| C["Dùng metadata đã được xác minh<br/>trong thời hạn chính sách"]
    B -->|"Không"| D["Gọi AS qua TLS với timeout"]
    D --> E{"AS trả kết quả hợp lệ?"}
    E -->|"Có"| F["Cập nhật cache hữu hạn"]
    E -->|"Không"| G["Không cấp quyền<br/>Trả lỗi phụ thuộc, ví dụ 503"]
    C --> H["Kiểm tra active, aud, scope,<br/>thời hạn và phân quyền"]
    F --> H
    H --> I["Cho phép hoặc từ chối"]
~~~

Nếu AS mất kết nối, RS không được tự coi token là hợp lệ. Cách xử lý an toàn phổ biến là **fail closed** khi không có kết quả còn hạn và tin cậy. RS có thể trả **503 Service Unavailable** khi lỗi phụ thuộc, để Client phân biệt với lỗi token bị thu hồi. Nếu hệ thống dùng dữ liệu cache **quá hạn** trong sự cố, đó là ngoại lệ phải được phê duyệt và giới hạn vì có thể cho token đã thu hồi tiếp tục hoạt động.

## 7. Luồng lỗi: ai trả lỗi, ai xử lý?

Một hệ thống an toàn phân biệt **token sai/hết hạn**, **thiếu quyền**, **không đủ quyền trên tài nguyên** và **không thể xác minh do sự cố**.

| Tình huống | AS/RS nhận biết | Phản hồi RS thường phù hợp | Client nên xử lý |
|---|---|---|---|
| Không có Bearer token | RS thấy thiếu token | **401** với Bearer challenge thích hợp | Bắt đầu hoặc tiếp tục luồng lấy token hợp lệ. |
| AS trả **active: false** | RS nhận introspection hợp lệ | **401 invalid_token** | Ngừng dùng token cũ; xin token khác nếu được phép. |
| Token **active: true** nhưng thiếu scope | RS kiểm tra scope | **403 insufficient_scope** | Xin quyền bổ sung theo quy trình; không refresh vô hạn. |
| Token active nhưng sai audience | RS kiểm tra ràng buộc tài nguyên đích | Thường **401 invalid_token** | Xin token dành cho API đúng; không gửi token sang API khác. |
| Chủ thể không có quyền trên đối tượng | RS kiểm tra phân quyền nghiệp vụ | **403** hoặc **404** theo chính sách | Thông báo không đủ quyền; không cố tự sửa scope trên Client. |
| Introspection timeout, 5xx hoặc body sai | RS chưa có kết quả xác minh tin cậy | Có thể **503** hoặc lỗi phụ thuộc phù hợp | Retry có giới hạn/backoff khi an toàn; không giả định đã bị thu hồi. |
| RS không xác thực được với AS | AS từ chối quyền introspection | RS không thể xác minh; báo lỗi hệ thống phù hợp | Không nên lặp xin token vô hạn; vận hành cần sửa cấu hình/credential. |

Theo **RFC 6750**, lỗi Bearer như **invalid_token** và **insufficient_scope** có định nghĩa rõ trong cơ chế WWW-Authenticate; mã phản hồi thực tế cần phù hợp middleware và chính sách API.

Ví dụ, RS từ chối token đã bị AS đánh dấu inactive:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ RS không thể xác minh vì AS bị gián đoạn:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Nội dung JSON 503 ở đây là **quy ước ví dụ của API**, không phải lỗi phản hồi introspection bắt buộc của RFC 7662.

### Khuyến nghị phối hợp giữa Client và RS

- Client chỉ làm mới token khi có refresh token/luồng cấp quyền phù hợp và theo chính sách AS.
- Giới hạn retry để tránh vòng lặp 401 → refresh → 401; phối hợp nhiều request đồng thời nhằm tránh nhiều lần refresh trùng nhau.
- Với 503, dùng timeout, backoff và không tự phát lại yêu cầu ghi có tác dụng phụ nếu không có bảo đảm idempotency.
- RS cần timeout hữu hạn, giới hạn retry, connection pooling, circuit breaker và đo tỷ lệ lỗi introspection.
- Cả hai bên không đưa access token, refresh token, client secret hoặc credentials introspection vào log, trace, query string và thông báo lỗi.

## 8. Ranh giới tin cậy giữa các thành phần

Sơ đồ tương tác dễ khiến người học nhầm rằng “ai cũng có thể trao đổi thông tin với nhau”. Trong thực tế, **không phải kết nối nào cũng có cùng mức tin cậy**.

| Kết nối | Dữ liệu nhạy cảm | Yêu cầu bảo vệ |
|---|---|---|
| **Client → AS** | Authorization code, code_verifier, Client credential (nếu có), access/refresh token. | TLS, đúng endpoint, PKCE, state, redirect URI chính xác, xác thực Client khi cần. |
| **Client → RS** | Bearer access token và dữ liệu nghiệp vụ. | TLS, token đúng audience, không ghi token vào URL/log, giới hạn scope. |
| **RS → AS** | Access token đưa đi introspect, credential RS và metadata trả về. | TLS, xác thực/ủy quyền RS, hạn chế thông tin tiết lộ, endpoint AS cố định. |
| **AS ↔ kho trạng thái token** | Token/phiên, trạng thái thu hồi, quyền đã cấp. | Kiểm soát truy cập, dữ liệu nhất quán, bảo vệ bí mật và khả năng kiểm toán. |
| **RS ↔ cache trạng thái** | Metadata/token identifier, kết quả active, scope, audience. | TTL hữu hạn, tách biệt ngữ cảnh, hạn chế quyền đọc, tránh lộ token thô. |

**Một số quy tắc bắt buộc:**

1. **Không cho Client chỉ định introspection URL** qua request; có thể dẫn tới SSRF và truy vấn hệ thống không tin cậy.
2. **Không dùng kết quả introspection do Client tự khai báo** thay cho phản hồi AS đáng tin.
3. **Không để lộ credentials introspection của RS** trong JavaScript trình duyệt, ứng dụng mobile hoặc tài liệu công khai.
4. **Không coi client_id là bí mật**; nó là định danh, không phải bằng chứng xác thực.
5. **Không cho phép thiếu scope/audience một cách mặc định** khi chính sách RS yêu cầu các ràng buộc đó.
6. **Không nhầm access token, refresh token và ID token**; các loại token phục vụ mục đích khác nhau.
7. **Không tin rằng gọi nội bộ là an toàn sẵn**; bảo vệ token bằng TLS, xác thực, giới hạn quyền và quan sát vận hành có kiểm soát.

### Kiểm soát truy cập sau introspection

Một thiết kế tốt chia quyết định thành **ba lớp**:

~~~text
Lớp 1 — Token validity:
    AS xác nhận token đang hoạt động trong ngữ cảnh kiểm tra?

Lớp 2 — API authorization:
    Token có đúng audience và scope yêu cầu?

Lớp 3 — Business authorization:
    Chủ thể được phép thực hiện hành động với tài nguyên cụ thể?
~~~

Một lỗi điển hình là RS chỉ kiểm tra **active: true** rồi cho phép mọi thao tác. Điều này không an toàn vì một token hoạt động cho **payments-api** hoặc chỉ có **orders:read** không được phép trở thành quyền **orders:write** trên **orders-api**.

## 9. So sánh luồng opaque token với JWT

JWT access token có chữ ký có thể được RS **xác minh cục bộ**, bằng cách kiểm tra chữ ký, thuật toán tin cậy, issuer, audience, exp và claim. Với opaque token, RS thường lấy trạng thái từ AS qua introspection.

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer access token"| RS["Resource Server"]
    RS -->|"Opaque: introspection"| AS["Authorization Server"]
    AS -->|"active + metadata"| RS
    RS -->|"JWT ký số: kiểm tra chữ ký/claim tại chỗ"| LOCAL["Trusted keys và chính sách"]
~~~

| Thuộc tính luồng | Opaque + introspection | JWT có chữ ký + xác minh cục bộ |
|---|---|---|
| Xác minh mỗi request | RS có thể phải gọi AS hoặc dùng cache còn hạn. | RS có thể tự kiểm tra chữ ký và claim bằng khóa tin cậy. |
| Thu hồi trước hạn | AS thay đổi trạng thái; RS thấy khi introspect lại. | RS không tự biết sự kiện thu hồi nếu chỉ kiểm tra JWT cục bộ; cần bổ sung cơ chế. |
| Độ trễ/phụ thuộc | Có thể tăng độ trễ mạng và tải AS. | Giảm yêu cầu kết nối AS khi xử lý API. |
| Metadata | AS trả metadata theo hợp đồng introspection và quyền RS. | JWT chứa claim đã ký; payload thông thường đọc được, không phải bí mật mã hóa. |
| Scope/audience/quyền nghiệp vụ | RS vẫn phải kiểm tra. | RS vẫn phải kiểm tra. |

**JWT cũng có thể được introspect** nếu AS triển khai và yêu cầu trạng thái thu hồi sớm. **Opaque token cũng có thể được xác minh bằng một kho tin cậy khác** thay vì gọi HTTP introspection ở mọi request. Định dạng token không tự quyết định kiến trúc mạng hay mức độ thu hồi.

## 10. Tình huống triển khai thực tế và cách kiểm chứng

Xét hệ thống **shopping-web → orders-api → auth.example.test** có yêu cầu:

- Client chỉ xin quyền **orders:read** cho **orders-api**;
- access token được AS phát hành có thời hạn ngắn;
- khi người dùng thu hồi phiên, mọi RS phải ngừng chấp nhận token cũ trong **tối đa 15 giây** theo cam kết sản phẩm;
- nếu AS tạm lỗi, RS không được cấp quyền khi thiếu kết quả xác minh còn hạn.

**Một triển khai tham khảo** có thể cho RS cache **active: true** tối đa 5 giây và không quá exp, AS đồng bộ trạng thái thu hồi trong giới hạn xác định, RS xác thực qua TLS và introspection, còn mọi API kiểm tra scope/audience/quyền dữ liệu. **TTL 5 giây chưa đủ để tự chứng minh yêu cầu 15 giây**: vẫn phải đo tổng trễ đồng bộ AS, sự phân tán của RS, cache ở gateway và thời gian request chạy.

### Bảng kịch bản kiểm thử

| Kịch bản | Kết quả cần xác nhận |
|---|---|
| Token active, đúng audience/scope, đúng chủ đơn hàng | RS phục vụ request. |
| Token active nhưng audience là billing-api | RS từ chối request. |
| Token active nhưng thiếu orders:read | RS từ chối do thiếu scope. |
| Token active, đúng scope nhưng đơn thuộc người khác | RS từ chối theo phân quyền nghiệp vụ. |
| Introspection trả HTTP 200 với active: false | RS từ chối token; không coi HTTP 200 là thành công của xác thực. |
| Token hết hạn trong khi bản ghi cache còn TTL | RS không cho dùng qua exp. |
| Token bị thu hồi khi một RS đang có cache active: true | Độ trễ từ chối nằm trong giới hạn đã công bố. |
| Nhiều RS ở nhiều vùng có thời điểm cache khác nhau | Tất cả đều đáp ứng thời gian thu hồi theo nút chậm nhất. |
| Introspection endpoint timeout và cache đã hết hạn | RS không cấp quyền; có lỗi phụ thuộc rõ ràng. |
| RS gửi sai credential introspection | AS từ chối, RS không bỏ qua kiểm tra và phát cảnh báo cấu hình. |
| Client nhận 401 và refresh token đã bị thu hồi | Client dừng vòng lặp xin token, yêu cầu ủy quyền lại khi thích hợp. |
| Client nhận 403 insufficient_scope | Client không giả định refresh cùng quyền sẽ giải quyết được. |

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Client gửi token trực tiếp tới AS để AS cho phép API request.” | Trong luồng thông thường, Client gửi access token cho **RS**; RS quyết định và có thể hỏi AS qua introspection. |
| “Introspection là bước Client bắt buộc thực hiện.” | Đây thường là trao đổi **RS ↔ AS**; endpoint được bảo vệ và phân quyền. |
| “RS có thể tin chuỗi opaque vì nó trông ngẫu nhiên.” | Hình thức chuỗi không chứng minh token hợp lệ; phải có nguồn xác minh tin cậy. |
| “HTTP 200 từ introspection nghĩa là được phép.” | RS phải kiểm tra **active**, scope, audience và quyền dữ liệu. |
| “Thu hồi token ở AS lập tức chặn mọi request.” | Còn phụ thuộc cache, đồng bộ trạng thái và kiểm tra tại RS. |
| “AS timeout nghĩa là token bị thu hồi.” | Đây là lỗi **không xác minh được**, cần xử lý lỗi phụ thuộc và fail closed. |
| “Client Credentials là đăng nhập người dùng.” | Đây là grant cho Client phù hợp dùng quyền của chính ứng dụng. |
| “JWT không bao giờ cần AS sau khi cấp token.” | JWT có thể cần cập nhật khóa, kiểm tra trạng thái phiên/thu hồi hoặc introspection tùy thiết kế. |

## 12. Câu hỏi tự kiểm tra

1. Trong hệ thống shopping-web, orders-api và auth.example.test, thành phần nào **cấp token**, thành phần nào **nhận Bearer token** và thành phần nào **gọi introspection**?
2. Vì sao kết quả **active: true** không đủ để RS trả dữ liệu đơn hàng 123?
3. Hãy vẽ lại luồng Authorization Code + PKCE từ lúc người dùng bấm “Xem đơn hàng” đến lúc RS trả dữ liệu, ghi rõ nơi sử dụng **state**, **code_verifier** và **opaque access token**.
4. Khi AS trả HTTP 200 kèm **active: false**, RS phải trả gì và Client nên xử lý thế nào?
5. Nếu RS có cache introspection còn hạn 30 giây, token bị thu hồi ngay sau lần cache thành công, chuyện gì có thể xảy ra khi Client gọi lại API?
6. Tại sao việc Client tự thêm scope vào request API không tạo ra quyền mới?
7. Luồng Client Credentials khác luồng Authorization Code + PKCE ở những thành phần và bước nào?
8. Introspection endpoint bị timeout nhưng client vẫn có token chưa đến thời gian expires_in: RS có được phép cho qua không? Vì sao?
9. Những loại thông tin nào cần giữ kín ở kết nối **Client ↔ AS**, **Client ↔ RS** và **RS ↔ AS**?
10. Nếu thay opaque token bằng JWT tự xác minh, đoạn nào trong luồng RS ↔ AS có thể thay đổi và ảnh hưởng đến thu hồi token ra sao?

**Ghi nhớ:** Luồng OAuth 2.0 với opaque access token liên kết **Client xin và sử dụng token**, **AS cấp và quản lý token**, còn **RS bảo vệ API và quyết định quyền truy cập**. Introspection là kênh tin cậy để RS biết trạng thái token, nhưng quyền truy cập thực tế còn phụ thuộc **scope, audience và phân quyền nghiệp vụ**. Độ an toàn của luồng được quyết định thêm bởi cách bảo vệ kết nối, giới hạn cache, xử lý thu hồi và phản ứng khi AS gặp lỗi.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
