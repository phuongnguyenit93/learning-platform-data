# Resource API trong hệ thống dùng opaque access token

> **Chương:** Thành phần hệ thống  
> **Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
> **Mục tiêu bài học:** Hiểu vai trò của **Resource API** trong kiến trúc OAuth 2.0 dùng **opaque access token**; nắm quy trình Resource Server xác minh token bằng introspection, kiểm tra scope, audience, thời hạn và quyền truy cập tài nguyên; triển khai cache, xử lý thu hồi và lỗi hạ tầng một cách an toàn.

## 1. Resource API là gì?

**Resource API** là tập hợp endpoint cung cấp hoặc thay đổi tài nguyên được bảo vệ, chẳng hạn:

- **GET /orders**: đọc danh sách đơn hàng thuộc phạm vi người dùng có quyền.
- **GET /orders/{id}**: đọc một đơn hàng cụ thể.
- **POST /orders**: tạo đơn hàng.
- **POST /payments**: thực hiện thao tác thanh toán.
- **PATCH /users/{id}/profile**: cập nhật hồ sơ người dùng theo chính sách.

Trong OAuth 2.0, thành phần vận hành các endpoint này trong vai trò **Resource Server (RS)**. RS nhận access token do **Authorization Server (AS)** cấp thông qua Client, kiểm tra rằng token được phép sử dụng tại API, rồi mới áp dụng quy tắc nghiệp vụ.

**Resource API và Resource Server liên quan nhưng không hoàn toàn đồng nghĩa:** Resource API chỉ giao diện HTTP và các tài nguyên được công bố; Resource Server là hệ thống chịu trách nhiệm bảo vệ và phục vụ những tài nguyên đó. Một RS có thể chứa nhiều Resource API. Một API có thể chạy qua API Gateway, service mesh và nhiều backend; trách nhiệm xác minh có thể được phân bổ, nhưng việc bảo vệ tài nguyên vẫn phải được duy trì ở toàn bộ ranh giới tin cậy.

Ví dụ hệ thống thương mại điện tử:

| Thành phần | Vai trò |
|---|---|
| **order-web** | OAuth Client nhận token hợp lệ và gọi API |
| **Authorization Server** | Cấp, quản lý và xác minh trạng thái token |
| **orders-api** | Resource API quản lý đơn hàng, yêu cầu scope **orders:read**, **orders:write** theo thao tác |
| **payments-api** | Resource API xử lý thanh toán, audience và scope tách biệt |
| **Introspection endpoint** | Giao diện do AS cung cấp để RS xác minh opaque token và nhận metadata tin cậy |
| **Kho đơn hàng** | Dữ liệu nghiệp vụ mà orders-api bảo vệ |

**Nguyên tắc cốt lõi:** Token hợp lệ không tự động cho phép mọi thao tác. Resource API phải kiểm tra token **dành cho chính API đó**, có **scope phù hợp** và chủ thể thực sự có **quyền trên tài nguyên cụ thể**.

## 2. Resource API nằm ở đâu trong kiến trúc OAuth 2.0?

~~~mermaid
flowchart LR
    U["Người dùng / tác nhân"] --> C["OAuth Client"]
    C -->|"Yêu cầu quyền và nhận token"| A["Authorization Server"]
    C -->|"Authorization: Bearer opaque-token"| R["Resource API (Resource Server)"]
    R -->|"Introspection khi cache miss"| A
    A -->|"active + metadata"| R
    R -->|"Đọc/ghi khi đủ quyền"| D[("Dữ liệu nghiệp vụ")]
    R -->|"HTTP response"| C
~~~

Sơ đồ thể hiện **cấp token** và **truy cập tài nguyên** là hai luồng khác nhau:

1. Client lấy access token từ AS bằng grant được phép.
2. Client gửi access token khi gọi Resource API.
3. Resource API xác minh token trước khi phục vụ request.
4. Resource API thực thi chính sách phân quyền cụ thể cho endpoint và đối tượng dữ liệu.
5. Khi được phép, Resource API đọc/ghi dữ liệu rồi phản hồi Client.

Resource API **không phải token endpoint**. Khi access token hết hạn, Client thường cần liên hệ AS để xin token mới bằng grant hoặc refresh token phù hợp; Resource API **không tự phát hành**, **không tự gia hạn** và **không chấp nhận refresh token như access token**.

Trong hệ thống nhỏ, AS và RS có thể được triển khai cùng một ứng dụng; trong hệ thống lớn, chúng thường là các dịch vụ tách biệt. Vai trò và ranh giới tin cậy vẫn giữ nguyên.

## 3. Vì sao Resource API không thể tự hiểu opaque token?

**Opaque access token** là một giá trị mà RS không được dựa vào cấu trúc bên trong để suy ra danh tính, thời hạn hoặc quyền hạn. Ví dụ:

~~~text
Authorization: Bearer t8Mf9qQ2sL7dX4kP1wN5vA6z
~~~

Từ chuỗi trên, **orders-api không biết**:

- Token do AS tin cậy nào cấp.
- Token còn hiệu lực hay đã hết hạn.
- Token đã bị thu hồi chưa.
- Token có được dùng cho **orders-api** hay chỉ dành cho **payments-api**.
- Token có scope **orders:read** hoặc **orders:write** không.
- Chủ thể nào được gắn với token, hoặc Client nào đã nhận token.

Trong mô hình phổ biến, Resource API cần liên hệ AS qua **token introspection** theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662), hoặc dùng một kho trạng thái được AS ủy quyền và bảo vệ tương đương.

Điều này khác với JWT access token ký số (JWS): RS có thể kiểm tra chữ ký và các claims ở tại chỗ nếu có khóa và cấu hình tin cậy. Với opaque token, khả năng xác minh trực tiếp bằng chuỗi là không có theo hợp đồng sử dụng.

**Opaque không có nghĩa chỉ có một định dạng byte.** Nó có thể là chuỗi ngẫu nhiên, mã tham chiếu hoặc cách biểu diễn riêng của AS. Resource API không được dùng các mẹo như đếm dấu chấm để suy token thuộc loại nào rồi lựa chọn một đường xác minh ngoài cấu hình đã được tin cậy.

## 4. Những trách nhiệm bảo mật chính của Resource API

Resource API cần thực hiện nhiều kiểm tra độc lập:

| Lớp kiểm tra | Câu hỏi API phải trả lời | Ví dụ |
|---|---|---|
| **Xác thực token** | Token được nguồn tin cậy xác nhận đang hoạt động không? | Introspection trả **active = true** |
| **Nguồn phát hành** | Token được xử lý dưới AS/issuer được cấu hình cho API không? | Chỉ tin **https://auth.example.vn** |
| **Audience** | Token có được cấp để sử dụng tại API này không? | **aud** chứa **orders-api** |
| **Thời hạn** | Token đã hết hạn hoặc chưa có hiệu lực chưa? | **exp** còn ở tương lai |
| **Scope** | Token có quyền OAuth cho thao tác này không? | **orders:read** cho GET |
| **Quyền nghiệp vụ** | Chủ thể có được truy cập đối tượng này không? | **user-42** có quyền đọc đơn hàng 123 |
| **Ranh giới tenant** | Dữ liệu có thuộc tenant mà chủ thể được phép truy cập không? | Không đọc đơn hàng của tenant khác |
| **Điều kiện bổ sung** | Thao tác có cần MFA, trạng thái đơn hàng hoặc hạn mức không? | Thanh toán vượt hạn mức bị từ chối |

**Authentication** và **authorization** không phải cùng một việc. Biết token gắn với **user-42** không chứng minh user-42 có quyền xem bất kỳ đơn hàng nào. Scope thường giới hạn loại hành động được cấp cho token; quyền trên một đối tượng dữ liệu vẫn do chính sách ứng dụng quyết định.

Một API có thể dùng nhiều lớp:

- **Middleware** xác minh token và tạo security context.
- **Endpoint policy** kiểm tra scope/audience ứng với operation.
- **Domain service** kiểm tra chủ sở hữu, tenant, trạng thái đối tượng hoặc vai trò.
- **Data-access layer** bảo đảm truy vấn luôn bị ràng buộc theo tenant hoặc principal khi phù hợp.

Thiếu kiểm tra ở bất kỳ lớp thiết yếu nào có thể dẫn đến lỗi như **Broken Object Level Authorization (BOLA)** dù token hoàn toàn hợp lệ.

## 5. Một request đi qua Resource API như thế nào?

Ví dụ **order-web** gọi:

~~~http
GET /orders/ord_123 HTTP/1.1
Host: api.example.vn
Authorization: Bearer t8Mf9qQ2sL7dX4kP1wN5vA6z
Accept: application/json
~~~

Một luồng xử lý chặt chẽ có thể là:

1. **Trích token an toàn.** RS nhận token từ header **Authorization: Bearer**; không đưa token vào log, URL hoặc thông báo lỗi.
2. **Xác định đường xác minh tin cậy.** RS dùng cấu hình của API để chọn AS và introspection endpoint; không dùng URL do Client tùy ý cung cấp.
3. **Tra cứu cache metadata.** Nếu có kết quả introspection đã xác minh, đúng token và ngữ cảnh, còn thời hạn cache và không vượt thời hạn token, RS có thể tái sử dụng.
4. **Introspect khi cần.** Với cache miss, RS gọi AS bằng kết nối TLS và thông tin xác thực Resource Server.
5. **Kiểm tra trạng thái.** Chỉ tiếp tục khi **active** thực sự là Boolean **true**; nếu có **exp** phải chưa hết hạn.
6. **Kiểm tra audience.** Token phải được cấp cho **orders-api** theo chính sách tin cậy.
7. **Kiểm tra scope.** GET yêu cầu **orders:read**; thiếu quyền thì từ chối.
8. **Kiểm tra quyền đối tượng.** Chỉ trả đơn hàng **ord_123** khi chủ thể được phép đọc nó.
9. **Thực thi nghiệp vụ.** API trả dữ liệu hoặc lỗi phù hợp, không trả metadata token nhạy cảm cho Client.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant R as orders-api
    participant K as Cache introspection
    participant A as Authorization Server
    participant D as Kho đơn hàng

    C->>R: GET /orders/ord_123 + Bearer opaque token
    R->>K: Tìm metadata đúng token và ngữ cảnh
    alt Cache hit còn hiệu lực
        K-->>R: active, aud, scope, exp...
    else Cache miss hoặc entry hết hạn
        R->>A: POST /introspect, RS được xác thực
        alt AS trả kết quả đáng tin cậy
            A-->>R: active và metadata
            R->>K: Lưu có TTL giới hạn
        else AS lỗi/timeout
            A--xR: Không thể xác minh
            R-->>C: 503 hoặc lỗi hạ tầng phù hợp
        end
    end
    opt Có metadata đã xác minh
        R->>R: active, exp, aud, scope
        alt Token không hợp lệ
            R-->>C: 401
        else Thiếu scope
            R-->>C: 403
        else Token hợp lệ và đủ scope
            R->>D: Kiểm tra tenant và quyền trên ord_123
            alt Được phép
                D-->>R: Dữ liệu đơn hàng
                R-->>C: 200 + nội dung được phép
            else Không được phép
                D-->>R: Từ chối
                R-->>C: 403/404 theo chính sách
            end
        end
    end
~~~

Sơ đồ là luồng logic; cache và việc kiểm tra quyền có thể được đặt ở những thành phần vật lý khác nhau. Dù triển khai ra sao, **không bước nào được cấp quyền chỉ vì token có hình dạng đúng hoặc tồn tại trong request**.

## 6. Tích hợp introspection giữa Resource API và Authorization Server

### 6.1. Request introspection

Một request minh họa theo RFC 7662:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.vn
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=t8Mf9qQ2sL7dX4kP1wN5vA6z&token_type_hint=access_token
~~~

Cần lưu ý:

- **POST** với form encoding phù hợp theo hợp đồng introspection.
- **token** là giá trị Client gửi cho Resource API.
- **token_type_hint** có thể giúp AS xử lý nhưng chỉ là gợi ý, không thay kiểm tra loại token.
- **Authorization: Basic** chỉ là một cơ chế xác thực RS minh họa; AS có thể dùng phương thức khác như mTLS hoặc client assertion.
- **TLS** bảo vệ kênh RS–AS; endpoint phải được cấu hình và xác thực, không tùy ý lấy từ input request.
- **Secret hoặc private key của RS** được lưu trong cơ chế quản lý bí mật, không hardcode trong source hay trả về Client.

Không nhầm thông tin xác thực RS **để gọi introspection** với access token của người dùng **để gọi Resource API**.

### 6.2. Phản hồi introspection hợp lệ

Ví dụ:

~~~json
{
  "active": true,
  "scope": "orders:read orders:write",
  "client_id": "order-web",
  "sub": "user-42",
  "aud": ["orders-api"],
  "iss": "https://auth.example.vn",
  "exp": 1893456000,
  "iat": 1893455100,
  "token_type": "Bearer"
}
~~~

**active** là trường bắt buộc trong phản hồi RFC 7662; nhiều trường còn lại, gồm **scope**, **aud**, **iss** và **exp**, có thể vắng mặt. Các giá trị minh họa ở đây không đồng nghĩa mọi AS đều có cùng schema mở rộng hoặc sử dụng cùng tên audience.

**Cần kiểm tra phản hồi như dữ liệu bảo mật:** đúng nguồn AS, đúng kiểu dữ liệu, không vượt kích thước giới hạn, không có trường mâu thuẫn và phù hợp với hợp đồng. Một phản hồi HTTP 200 không có nghĩa token hợp lệ: nếu nội dung là **{"active":false}**, RS vẫn phải từ chối.

Khi AS không trả trường audience nhưng API yêu cầu hạn chế theo audience, phải có **cơ chế ràng buộc tin cậy khác**: chẳng hạn AS chỉ trả trạng thái active cho token cấp đúng Resource Server đã xác thực. Nếu thiếu cả aud lẫn ràng buộc tương đương, RS **không được mặc nhiên chấp nhận** token cho mọi API.

### 6.3. Phản hồi khi token không hoạt động

~~~json
{
  "active": false
}
~~~

Đây có thể là token đã hết hạn, bị thu hồi, không được nhận biết hoặc không hợp lệ trong ngữ cảnh truy vấn. RS không nên tự suy ra một nguyên nhân cụ thể nếu AS không cung cấp căn cứ. Với Bearer authentication, RS có thể trả **401 invalid_token** theo [RFC 6750](https://www.rfc-editor.org/rfc/rfc6750) để Client xử lý.

### 6.4. Introspection không thay thế chính sách phân quyền

Giả sử introspection trả:

~~~json
{
  "active": true,
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893456000
}
~~~

Đối với endpoint **GET /orders/ord_123**:

- Nếu policy yêu cầu **orders:read**, token có thể thỏa scope.
- Nếu API là **orders-api**, token có thể thỏa audience.
- Nếu thời điểm hiện tại trước exp, token có thể thỏa điều kiện thời gian.
- Nhưng nếu đơn hàng **ord_123** thuộc **user-99** và không có quyền chia sẻ, API phải **từ chối**. Token active không thể bỏ qua quyền trên tài nguyên.

Resource API nên dùng cùng một security context đã xác minh cho các tầng xử lý, thay vì để từng controller tự tin dữ liệu **user_id**, **role** hoặc **tenant_id** do Client gửi ở query/body.

## 7. Scope, audience và quyền tài nguyên: ba tầng riêng biệt

### 7.1. Scope gắn với thao tác

Một bảng policy minh họa:

| Endpoint | Scope OAuth tối thiểu | Kiểm tra nghiệp vụ bổ sung |
|---|---|---|
| **GET /orders** | **orders:read** | Chỉ liệt kê đơn hàng được phép đọc |
| **GET /orders/{id}** | **orders:read** | Kiểm tra ownership/tenant/quyền chia sẻ |
| **POST /orders** | **orders:write** | Quyền tạo đơn trong tenant tương ứng |
| **PATCH /orders/{id}** | **orders:write** | Chủ thể được sửa và trạng thái đơn cho phép |
| **DELETE /orders/{id}** | **orders:delete** | Quyền xóa, trạng thái và quy tắc lưu vết |
| **POST /payments** | **payments:execute** | Kiểm tra quyền giao dịch, hạn mức và chống lặp |

Tên scope là **quy ước của hệ thống**, không phải danh sách scope bắt buộc trong OAuth 2.0. Scope có thể là một chuỗi các giá trị phân cách bằng dấu cách trong phản hồi introspection. RS cần đối chiếu **từng scope chính xác**; không kiểm tra kiểu chuỗi con dễ sai, chẳng hạn **orders:read:any** vô tình được hiểu thành **orders:read**.

Ví dụ, **orders:read** không bao hàm **orders:write** trừ khi hệ thống có quy tắc quyền được định nghĩa và triển khai rõ.

### 7.2. Audience gắn với nơi token được dùng

**Audience** giới hạn Resource Server hoặc tài nguyên đích mà token được cấp để sử dụng. Một token có:

~~~json
{
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

không thể dùng tại **payments-api** chỉ vì AS trả active true. Việc không kiểm tra audience có thể dẫn đến lỗi **token substitution/confused deputy**, trong đó token cấp cho một dịch vụ bị sử dụng ở dịch vụ khác.

Với hệ thống nhiều API, cần thống nhất cách biểu diễn audience từ lúc Client yêu cầu token, AS cấp token và RS kiểm tra token. Có thể tham khảo [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707).

### 7.3. Quyền trên dữ liệu là trách nhiệm cuối cùng của Resource API

Scope và audience không biết đơn hàng nào được phép đọc. Ví dụ policy cho **GET /orders/{id}**:

~~~text
token.active = true
AND token.aud includes "orders-api"
AND token.scope contains "orders:read"
AND order.tenant_id = principal.tenant_id
AND (
      order.owner_id = principal.sub
      OR principal has explicit delegated permission
    )
~~~

Đây là biểu thức logic minh họa. Trong thực tế, principal có thể là Client khi dùng **client_credentials**, không nhất thiết luôn có user sub. Khi đó, quy tắc được áp theo **client_id**, service identity hoặc quyền ủy quyền cụ thể. Không được giả định mọi access token luôn đại diện cho một người dùng đăng nhập.

Với tài nguyên có rủi ro lộ sự tồn tại, API có thể trả **404** cho đối tượng ngoài phạm vi quyền thay vì xác nhận đối tượng có thật. Quyết định phải nhất quán với chính sách bảo mật sản phẩm.

## 8. Thiết kế xử lý HTTP cho Resource API

[**RFC 6750 — OAuth 2.0 Bearer Token Usage**](https://www.rfc-editor.org/rfc/rfc6750) mô tả cách gửi Bearer token và phản hồi lỗi xác thực liên quan. Resource API nên phân biệt lỗi token với lỗi phân quyền và lỗi hạ tầng.

| Tình huống | HTTP thường phù hợp | Cách hiểu |
|---|---|---|
| Không có token cho tài nguyên yêu cầu xác thực | **401 Unauthorized** với Bearer challenge | Client cần cung cấp access token |
| Token sai, hết hạn, đã thu hồi hoặc sai audience | **401** kèm **invalid_token** khi thích hợp | Token không được chấp nhận tại RS |
| Token active nhưng thiếu scope thao tác | **403 Forbidden** kèm **insufficient_scope** khi thích hợp | Cần quyền OAuth khác |
| Token hợp lệ nhưng không được đọc bản ghi | **403** hoặc **404** theo policy | Quyền nghiệp vụ không cho phép |
| AS timeout/5xx và không có cache hợp lệ | **503 Service Unavailable** hoặc mã hạ tầng tương đương | Không thể xác minh token; phải fail closed |
| Xác minh và phân quyền đều thành công | **2xx**, tùy endpoint | Trả kết quả nghiệp vụ |

Ví dụ token hết hạn:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
~~~

Ví dụ thiếu scope:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders-api", error="insufficient_scope", scope="orders:write"
Cache-Control: no-store
~~~

Ví dụ không xác minh được do dịch vụ AS gián đoạn:

~~~http
HTTP/1.1 503 Service Unavailable
Cache-Control: no-store
Content-Type: application/json

{"error": "token_validation_unavailable"}
~~~

Trường lỗi và thông điệp được trả về cần tuân thủ chuẩn và tránh tiết lộ secret hoặc trạng thái nhạy cảm không cần thiết. **Không trả token gốc** hay toàn bộ metadata introspection trong lỗi. Thời điểm phản hồi và nội dung lỗi cũng nên hạn chế tạo kênh dò tình trạng tài khoản/token.

Lỗi AS timeout **không có nghĩa token sai**, vì vậy không nên vô điều kiện trả 401 cho mọi timeout. Nếu Client hiểu 401 là cần refresh, nó có thể tạo thêm tải lên AS đúng lúc dịch vụ đang suy yếu.

## 9. Cache introspection và quyền thu hồi

### 9.1. Vì sao Resource API cần cache?

Nếu mỗi request phải gọi HTTP đến AS, introspection có thể làm tăng latency, tải mạng và rủi ro gián đoạn. Khi Client dùng lại cùng access token cho nhiều request, **cache metadata đã xác minh** giúp giảm số lượt introspection.

Nhưng cache làm phát sinh đánh đổi: AS đã thu hồi token mà Resource API vẫn giữ kết quả **active = true** có thể khiến token tiếp tục được chấp nhận cho đến khi cache hết hạn.

**Không được đánh đồng “opaque token hỗ trợ thu hồi” với “thu hồi có hiệu lực tức thì trên mọi Resource API”.** Cần xác định mục tiêu độ trễ thu hồi và đo thực tế.

### 9.2. Giới hạn TTL

Một nguyên tắc quan trọng với cache kết quả **active = true**:

~~~text
positive_cache_ttl <= min(
    TTL_tối_đa_theo_chính_sách,
    exp - thời_điểm_kiểm_tra - biên_an_toàn
)
~~~

Công thức áp dụng khi metadata có **exp** đáng tin cậy. Nếu **exp** không có, Resource API cần chính sách TTL được chấp nhận theo hợp đồng AS, thường ngắn hơn khi độ nhạy cảm cao, hoặc cần introspect trực tiếp. Không được suy token sống mãi vì không có exp.

Ví dụ: lúc **10:00:00**, RS nhận kết quả active true, token hết hạn **10:00:20**, TTL policy **60 giây**. RS chỉ có thể cache trong khoảng thời gian nhỏ hơn **20 giây**, có xét biên đồng hồ, và nên **kiểm tra exp tại thời điểm quyết định** ngay cả khi dữ liệu cache vẫn tồn tại.

### 9.3. Cache key phải gắn với ngữ cảnh

Nếu nhiều API hoặc tenant dùng cùng hạ tầng cache, một kết quả introspection không được tái sử dụng sai phạm vi. Một cache key thiết kế an toàn có thể gồm:

~~~text
HMAC(server_secret, raw_token)
+ trusted_AS_id
+ audience_or_RS_id
+ tenant_id_if_applicable
+ authorization_policy_version
~~~

HMAC giúp tránh phơi bày giá trị bearer token trực tiếp trong cache key dễ bị log; không sử dụng hash thiếu kiểm soát hoặc chỉ vài ký tự đầu token. Hệ thống phải đặt TTL và giới hạn số lượng entry, đồng thời tránh cache sai trạng thái cho các ngữ cảnh khác nhau.

Tốt nhất cache **metadata đã xác minh**, rồi kiểm tra quyền trên từng đối tượng tại request hiện tại. Không nên cache kết quả “user-42 được xem đơn hàng 123” để áp cho đơn hàng 456.

### 9.4. Negative caching và lỗi mạng

- **active = false:** có thể cache ngắn để giảm số lần thử cùng token sai; kiểm soát dung lượng và chống lạm dụng.
- **AS timeout/5xx:** không lưu như **active = false**; đây là lỗi xác minh, không phải bằng chứng token không hợp lệ.
- **Cache đã hết hạn:** không được mặc nhiên dùng lại để duy trì truy cập sau khi AS lỗi, trừ khi có ngoại lệ rủi ro được định nghĩa riêng rất chặt chẽ.

Nếu cần vô hiệu hóa token nhanh, AS và RS có thể bổ sung cơ chế chủ động xóa cache. Tuy nhiên, nếu sự kiện invalidation bị thất lạc, TTL vẫn phải đóng vai trò giới hạn dự phòng.

## 10. Khả năng chịu lỗi khi AS hoặc mạng có sự cố

Resource API sử dụng opaque token thường phụ thuộc vào **introspection endpoint** hoặc nguồn trạng thái tập trung. Hệ thống cần phân biệt:

1. **AS xác nhận token không hợp lệ:** phản hồi introspection đáng tin cậy **active = false**; RS trả 401.
2. **Không gọi được AS:** timeout, lỗi TLS, DNS, mạng, 5xx hoặc credential introspection bị hỏng; RS **chưa biết token hợp lệ hay không**.

Với trường hợp 2, mặc định an toàn là **fail closed**: khi không có kết quả cache hợp lệ theo chính sách, **không cấp quyền truy cập**. Có thể trả 503 hoặc lỗi dịch vụ tạm thời phù hợp và giám sát tách biệt.

### 10.1. Các biện pháp vận hành

| Biện pháp | Mục đích |
|---|---|
| **Timeout ngắn, có ngân sách** | Không để introspection chiếm toàn bộ thời gian xử lý API |
| **Retry có giới hạn và backoff** | Chịu lỗi tạm thời mà không dồn tải vô hạn lên AS |
| **Circuit breaker** | Ngăn nhiều request tiếp tục gây áp lực vào AS đã suy yếu |
| **Connection pooling và keep-alive** | Giảm chi phí kết nối RS–AS |
| **Single-flight cho cùng cache key** | Tránh hàng chục request đồng thời introspect lại cùng token |
| **Rate limit và quota** | Chống lạm dụng Resource API và introspection |
| **AS high availability** | Giảm điểm lỗi tập trung |
| **Giám sát p95/p99 và error rate** | Biết hiệu năng và tác động của đường xác minh lên API |

Chọn timeout theo **SLO và latency budget** của API. Nếu API đặt mục tiêu phản hồi nhanh, introspection timeout phải thấp hơn tổng ngân sách thời gian dành cho request. Retry phải nằm trong giới hạn số lần và thời gian; tránh trường hợp một request API gây nhiều request introspection lúc AS quá tải.

### 10.2. Không nên fail open

Nếu AS tạm thời lỗi, kiểu xử lý “cho qua vì chưa kiểm tra được” tạo cơ hội để token giả, hết hạn hoặc bị thu hồi được sử dụng đúng lúc mất kết nối. Với endpoint thanh toán, quản trị hoặc dữ liệu nhạy cảm, yêu cầu bằng chứng xác minh hợp lệ đặc biệt quan trọng.

Nếu doanh nghiệp có ngoại lệ sử dụng kết quả cache cũ cho một số thao tác ít rủi ro, đó phải là **quyết định rủi ro có giới hạn rõ** về thao tác, thời gian, cảnh báo và giám sát; không nên mặc định triển khai cho mọi API.

## 11. Ví dụ thiết kế Resource API an toàn

### 11.1. Cấu hình minh họa

~~~yaml
orders_api:
  issuer: "https://auth.example.vn"
  audience: "orders-api"
  token_format: "opaque"

  introspection:
    url: "https://auth.example.vn/oauth2/introspect"
    authentication: "resource_server_client_auth"
    timeout_ms: 250
    # Secret/certificate lấy từ kho bí mật riêng, không ghi trong file.

  cache:
    max_positive_ttl_seconds: 20
    max_negative_ttl_seconds: 3
    require_not_after_exp: true

  operations:
    "GET /orders": ["orders:read"]
    "GET /orders/{id}": ["orders:read"]
    "POST /orders": ["orders:write"]
~~~

Đây là **cấu hình khái niệm**, không phải định dạng chuẩn của Spring Security, Envoy hay bất kỳ framework nào. Những giá trị **250 ms**, **20 giây** và **3 giây** là ví dụ; cần điều chỉnh theo tải, độ trễ và ngân sách rủi ro.

### 11.2. Mã giả middleware

Mã giả dưới đây diễn giải thứ tự xử lý, không nên sao chép nguyên bản để chạy production. Các hàm introspection, cache, HMAC, chính sách lỗi và kết nối tới AS phải dùng thư viện tin cậy và được triển khai theo hợp đồng cụ thể.

~~~python
def authenticate_opaque_token(request, now):
    token = read_single_bearer_token(request.headers)
    if not token:
        return reject(401, "missing_token")

    # Cache key không chứa token thô và phải phân biệt ngữ cảnh.
    key = hmac_cache_key(
        token=token,
        issuer="https://auth.example.vn",
        audience="orders-api",
        policy_version="orders-v2",
    )

    info = verified_introspection_cache.get_valid(key, now)

    if info is None:
        try:
            info = trusted_authorization_server.introspect(
                token,
                authenticate_resource_server=True,
                timeout_ms=250,
            )
        except (TransportError, TimeoutError, UpstreamServerError):
            # Không xác minh được, KHÔNG được đoán token hợp lệ.
            return reject(503, "token_validation_unavailable")

        if not valid_trusted_introspection_response(info):
            return reject(503, "invalid_introspection_response")

        ttl = calculate_bounded_cache_ttl(info, now)
        if ttl > 0:
            verified_introspection_cache.put(key, info, ttl=ttl)

    if info.get("active") is not True:
        return reject(401, "invalid_token")

    # Nếu AS cung cấp exp, không chấp nhận tại hoặc sau thời điểm đó.
    exp = info.get("exp")
    if exp is not None and now >= exp:
        return reject(401, "invalid_token")

    if "orders-api" not in normalized_audiences(info.get("aud")):
        # Hợp đồng mẫu yêu cầu aud hiện diện và phù hợp.
        return reject(401, "invalid_token")

    # Xác thực thành công; tạo context từ dữ liệu ĐÃ XÁC MINH.
    return Principal(
        subject=info.get("sub"),
        client_id=info.get("client_id"),
        scopes=parse_scope_set(info.get("scope", "")),
        issuer="https://auth.example.vn",
        audience="orders-api",
    )


def get_order(request, order_id, principal):
    if "orders:read" not in principal.scopes:
        return reject(403, "insufficient_scope")

    order = orders_repository.find_with_tenant_filter(
        order_id=order_id,
        principal=principal,
    )
    if order is None:
        return reject(404, "not_found")

    if not domain_policy.can_read_order(principal, order):
        return reject(403, "forbidden")

    return respond(200, serialize_allowed_order_fields(order))
~~~

**Các lưu ý quan trọng:**

- **valid_trusted_introspection_response** phải xác minh schema và độ tin cậy của phản hồi; **HTTP 200** không đủ.
- Cần áp chính sách nhất quán nếu **exp** không có; ví dụ một API yêu cầu exp bắt buộc phải từ chối thiếu exp, hoặc dựa trên bảo đảm active/TTL được định nghĩa rõ trong hợp đồng AS.
- **orders_repository.find_with_tenant_filter** phải thật sự ràng buộc tenant/principal; không lấy toàn bộ dữ liệu rồi lọc một cách thiếu an toàn.
- Không tin **subject** hoặc **scope** do Client đính kèm trong JSON request thay cho kết quả xác minh.
- Các phản hồi thực tế phải đáp ứng tiêu chuẩn Bearer HTTP, bao gồm **WWW-Authenticate** phù hợp; mã giả lược bỏ phần tạo header.
- Hỗ trợ token ràng buộc người gửi như **mTLS** hoặc **DPoP** đòi hỏi kiểm tra bằng chứng ràng buộc bổ sung; introspection đơn thuần không đủ.

### 11.3. Vì sao nên tách middleware và kiểm tra nghiệp vụ?

Middleware có thể được chia sẻ để kiểm tra token, audience, thời hạn, ngữ cảnh và scope ở mức route. Tuy nhiên, chỉ domain service biết điều kiện “đơn hàng nào được sửa” hoặc “một giao dịch có được thực hiện trong trạng thái hiện tại không”.

Tách trách nhiệm giảm tình trạng lặp logic parsing token trong nhiều controller và giúp kiểm thử các trường hợp **token hợp lệ nhưng truy cập sai tài nguyên**. Dù dùng framework tích hợp OAuth, người thiết kế vẫn phải làm rõ nơi kiểm tra **quyền trên đối tượng dữ liệu**.

## 12. Resource API đứng sau API Gateway hoặc service mesh

Trong hệ thống microservices, một API Gateway có thể thực hiện introspection thay cho backend. Ví dụ:

~~~mermaid
flowchart LR
    C["Client"] -->|"Bearer token"| G["API Gateway"]
    G -->|"Introspection"| A["Authorization Server"]
    G -->|"Identity context được xác thực và bảo vệ"| R["Resource API backend"]
    R --> D[("Dữ liệu")]
~~~

Cách này có thể giảm logic bảo mật lặp lại và cung cấp caching tập trung, nhưng cần giải quyết **ranh giới tin cậy**:

1. Backend chỉ nhận request từ Gateway/sidecar được xác thực trên đường truyền và cấp quyền phù hợp.
2. Gateway phải loại bỏ các header định danh do Client tự gửi trước khi thêm identity context của mình.
3. Identity context chuyển đến backend phải được bảo vệ khỏi giả mạo/sửa đổi, ví dụ bằng mạng nội bộ được xác thực mTLS hoặc bằng một khẳng định được ký và giới hạn mục đích.
4. Backend cần biết scope/audience/context đã được kiểm tra theo **đúng API**, không chỉ theo một Gateway chung.
5. Backend **vẫn** chịu trách nhiệm kiểm tra quyền trên đối tượng dữ liệu; Gateway không đủ thông tin về ownership và quy tắc nghiệp vụ.
6. Đường gọi nội bộ hoặc batch job không được vô tình đi vòng qua lớp xác thực mà không có chính sách khác tương đương.

Nếu Gateway chấp nhận token cho audience **gateway** rồi chuyển sang nhiều API, phải có một mô hình ủy quyền rõ ràng cho các API phía sau, chẳng hạn giới hạn các route tương ứng hoặc thực hiện token exchange khi phù hợp. Không mặc định token dành cho một API được dùng cho tất cả backend.

### Gọi từ Resource API này sang Resource API khác

Khi **orders-api** gọi **payments-api**, phải xác định danh tính và quyền của lời gọi mới:

- Dùng **token dành cho payments-api** với audience/scope phù hợp khi thiết kế cho phép.
- Hoặc dùng **service-to-service credentials** được cấp và giới hạn quyền.
- Hoặc dùng cơ chế **token exchange** được hỗ trợ, nếu cần ủy quyền thay mặt chủ thể.

Không truyền nguyên token dành cho **orders-api** sang **payments-api** rồi bỏ qua kiểm tra audience. Mỗi Resource API phải áp chính sách cho chính mình.

## 13. Các mối đe dọa Resource API cần phòng ngừa

| Rủi ro | Ví dụ | Kiểm soát cần thiết |
|---|---|---|
| **Token replay** | Kẻ khác lấy được bearer token và gửi API request | TLS, bảo vệ token, scope/audience ngắn gọn; cân nhắc sender-constrained token |
| **Sai audience** | Token orders-api bị sử dụng tại payments-api | Kiểm tra audience hoặc ràng buộc AS tương đương |
| **Thiếu scope** | Token chỉ có orders:read gọi POST /orders | Scope theo endpoint |
| **BOLA/IDOR** | user-42 đọc đơn hàng của user-99 | Kiểm tra ownership/tenant trên mọi đối tượng |
| **Cache sai ngữ cảnh** | Dùng kết quả của tenant A cho tenant B | Cache key đầy đủ, cách ly tenant/policy |
| **Revoked-but-cached** | Token bị thu hồi nhưng cache active còn hạn | TTL theo rủi ro, invalidation, đo thời gian thu hồi |
| **Fail open** | AS mất kết nối, API tự cho phép request | Fail closed và mã lỗi hạ tầng riêng |
| **Token leakage** | Access token xuất hiện trong URL hoặc log | Redaction, TLS, quản lý secret, kiểm soát telemetry |
| **Header spoofing** | Client tự gửi X-User-Id giả | Gateway loại bỏ header do Client gửi, backend chỉ tin context được xác thực |
| **Introspection abuse** | Kẻ tấn công thử lượng lớn token sai | Xác thực RS, rate limit, quota, giám sát |
| **Cross-tenant data leak** | Query không lọc tenant_id | Ràng buộc truy vấn và policy theo tenant |
| **Confused-deputy** | API sử dụng token/identity khác phạm vi được cấp | Phân biệt đúng client, user, audience, policy và mục đích |

Opaque token **không tự giải quyết những rủi ro này**. Việc token không chứa claim đọc trực tiếp chỉ ảnh hưởng cách lấy thông tin; RS vẫn phải bảo vệ API và dữ liệu theo nguyên tắc ít quyền nhất.

## 14. Giám sát và kiểm thử Resource API

### 14.1. Chỉ số quan trọng

- **Tỷ lệ 401/403** theo API, route và loại lỗi đã chuẩn hóa; tránh kết luận mọi 401 là token hết hạn.
- **Introspection QPS**, độ trễ p50/p95/p99, timeout và lỗi 5xx.
- **Cache hit/miss**, kích thước cache, TTL thực tế, số cache miss đồng thời cho cùng token/ngữ cảnh.
- **Thời gian phát hiện thu hồi** từ lúc AS vô hiệu hóa token đến lúc mọi RS từ chối.
- **Lỗi audience/scope**, truy cập sai tenant và các trường hợp authz từ chối hợp lệ.
- **SLO của Resource API** cùng các ràng buộc phụ thuộc AS, mạng và cơ sở dữ liệu.
- **Sự kiện cấu hình** như thay introspection endpoint, luân chuyển credential, đổi policy hoặc mở rộng audience.

Log có thể chứa request ID, route, kết luận xác minh, loại lỗi, issuer đáng tin cậy và metadata ít nhạy cảm cần thiết. **Không ghi nguyên access token, refresh token, thông tin xác thực RS hay toàn bộ phản hồi introspection** vào log thông thường.

### 14.2. Bảng kịch bản kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Thiếu bearer token | 401, có Bearer challenge phù hợp |
| Introspection trả **active = false** | 401 invalid_token |
| AS trả **active = true**, nhưng **exp** đã qua | Từ chối |
| Token đúng audience và scope, còn hạn | Tiếp tục kiểm tra quyền nghiệp vụ |
| Token của **payments-api** gọi **orders-api** | Từ chối vì sai audience |
| Token thiếu **orders:write** gọi POST /orders | 403 insufficient_scope |
| user-42 đọc đơn hàng user-99 | 403/404 tùy policy |
| Token thuộc tenant A truy cập dữ liệu tenant B | Không được phép |
| AS timeout, không có cache hợp lệ | Fail closed; lỗi tạm thời thích hợp |
| AS timeout, có cache hợp lệ theo policy | Chỉ sử dụng khi cache vẫn còn hiệu lực và thỏa chính sách |
| Token bị thu hồi khi cache còn active | Có thể còn được nhận tới TTL; phải nằm trong giới hạn rủi ro |
| Cache token đã vượt **exp** | Từ chối dù entry vẫn tồn tại |
| Cùng token được kiểm tra đồng thời nhiều lần | Có giới hạn tải/single-flight khi cần |
| Client giả header danh tính bên cạnh token | Header giả không được tin |
| Gateway bị bypass qua endpoint nội bộ | Backend vẫn có bảo vệ tương đương |
| Token mới sau khi refresh | Xác minh độc lập, không tái dùng metadata của token cũ |

Với kiến trúc đa vùng, cần kiểm thử cache ở từng vùng, độ trễ đồng bộ trạng thái và các tình huống một AS node suy yếu hoặc bị cô lập.

## 15. Các quyết định thiết kế khi triển khai nhiều Resource API

Một ứng dụng có thể có hàng chục API với yêu cầu khác nhau. Những quyết định nên thống nhất theo hợp đồng:

1. **Mỗi API nhận token của issuer nào?** Chỉ định AS tin cậy rõ ràng, không tự suy từ request.
2. **Audience của từng API là gì?** Token dùng một API có được phép dùng sang API khác không? Nếu có, điều kiện và rủi ro phải minh bạch.
3. **Scope nào cần cho mỗi thao tác?** Mapping cần được version hóa, kiểm thử và xem xét khi thêm endpoint.
4. **Quyền ở tầng dữ liệu được xác minh ở đâu?** Ownership/tenant/ủy quyền nghiệp vụ không thể chỉ giao cho AS.
5. **Cache bao lâu?** TTL nên thỏa yêu cầu thu hồi và exp, đồng thời cân bằng hiệu năng.
6. **Khi AS lỗi, các API phản hồi như thế nào?** Quy tắc fail closed, timeout, retry và giám sát phải thống nhất.
7. **Ai chịu trách nhiệm introspection?** Resource API trực tiếp, shared middleware, Gateway hay sidecar? Ranh giới tin cậy phải được thể hiện rõ.
8. **Lời gọi nội bộ dùng danh tính nào?** Không tái sử dụng token sai audience hoặc bỏ qua chính sách chỉ vì traffic đến từ mạng nội bộ.
9. **Có cần chống replay cao hơn bearer token không?** Cân nhắc mTLS hoặc DPoP khi tình huống đòi hỏi, với việc kiểm tra bằng chứng phía RS tương ứng.
10. **Đánh giá sự cố và thu hồi ra sao?** Có trace được đường cấp token, introspection, kiểm tra policy, cache và từ chối tài nguyên mà không làm rò rỉ credential không?

### Resource API với opaque token và JWT có khác nhau hoàn toàn không?

Không. Cấu trúc **Resource API**, endpoint, quyền nghiệp vụ, yêu cầu audience/scope và kiểm tra quyền trên tài nguyên **vẫn tương tự nhau**. Sự khác nhau chính nằm ở **cách RS xác minh tính xác thực và trạng thái token**:

- Với **opaque token**, RS thường cần **introspection hoặc kho trạng thái tin cậy**, kết hợp cache và chính sách chịu lỗi.
- Với **JWT ký số**, RS có thể kiểm tra chữ ký và claims tại chỗ bằng khóa tin cậy, nhưng việc thu hồi trước hạn có thể cần cơ chế kiểm tra trạng thái bổ sung.

Cả hai đều phải xác minh đúng issuer, audience, thời hạn và chính sách phân quyền. Không định dạng nào tự loại bỏ trách nhiệm phân quyền của Resource API.

## 16. Checklist triển khai Resource API

- [ ] API có định danh audience, issuer và loại access token được chấp nhận rõ ràng.
- [ ] RS dùng introspection endpoint tin cậy, có TLS và xác thực/phân quyền RS đúng cách.
- [ ] Không dùng chuỗi opaque để tự diễn giải scope, subject hay expiry.
- [ ] Không cấp quyền chỉ từ **active = true**; kiểm tra audience, scope và quyền tài nguyên.
- [ ] Policy theo route/HTTP method được định nghĩa và kiểm thử.
- [ ] Quyền ownership, tenant và các điều kiện nghiệp vụ được xác minh trong backend.
- [ ] Có cách xử lý phản hồi introspection thiếu metadata bắt buộc.
- [ ] Cache key bao gồm đúng token và ngữ cảnh; TTL không vượt exp khi có metadata.
- [ ] Thu hồi trước hạn có ngân sách trễ và phương án xóa cache phù hợp.
- [ ] Timeout, retry, circuit breaker và fail-closed được cấu hình.
- [ ] Phân biệt 401 invalid_token, 403 insufficient_scope và lỗi hạ tầng tạm thời.
- [ ] Không ghi token/secret nguyên văn vào URL, log hoặc thông báo lỗi.
- [ ] Gateway, sidecar và backend có ranh giới tin cậy, không bị spoof header/bypass.
- [ ] Lời gọi service-to-service được cấp token đúng audience/scope.
- [ ] Có đo introspection latency, cache hit/miss, lỗi quyền và độ trễ thu hồi.
- [ ] Có kiểm thử token inactive, hết hạn, sai audience, thiếu scope, BOLA, cross-tenant và AS outage.

## 17. Tình huống tổng hợp

**Bối cảnh:** Một doanh nghiệp có **orders-api** và **payments-api**, dùng opaque access token chung do một AS phát hành. Ứng dụng web nhận token với **orders:read** và audience **orders-api**. Một nhà phát triển vô tình chỉ kiểm tra **active = true** ở Gateway, sau đó để backend tin mọi request đã đi qua Gateway.

Hệ quả có thể xảy ra:

- Token dành cho **orders-api** bị sử dụng tại **payments-api** nếu Gateway không kiểm tra audience theo API đích.
- Request sửa đơn hàng có thể được thực hiện bằng token chỉ có **orders:read** nếu thiếu scope mapping theo method.
- Một người dùng có thể đọc đơn hàng của người khác nếu backend không kiểm tra ownership/tenant.
- Khi AS thu hồi token, cache active true còn hạn có thể giữ trạng thái cũ.
- Nếu Gateway có thể bị bypass bằng đường mạng nội bộ, kẻ gọi trực tiếp backend có thể giả identity header.

**Thiết kế cần hoàn thiện:** Gateway xác minh token và metadata từ AS, áp policy audience/scope theo route và bảo vệ identity context khi chuyển tiếp; backend kiểm tra quyền trên tài nguyên và tenant; cache có TTL theo exp và ngân sách thu hồi; đường nội bộ chỉ chấp nhận identity context từ Gateway đã xác thực hoặc tự xác minh; khi introspection mất kết nối, không cấp quyền từ dữ liệu chưa được xác minh.

Cốt lõi không nằm ở việc Resource API có “nhận được token” hay không, mà ở việc **mỗi request được kiểm tra đúng nguồn tin cậy, đúng API, đúng thao tác và đúng tài nguyên**.

## 18. Câu hỏi tự kiểm tra

1. Resource API và Resource Server khác nhau ở điểm nào? API Gateway có thể thay thế tất cả các kiểm tra của backend không?
2. Vì sao Resource API không thể biết scope hoặc exp bằng cách đọc chuỗi opaque token?
3. Phản hồi introspection **active = true** đã đủ để cho phép GET /orders/123 chưa? Còn những điều kiện nào?
4. Token có **orders:read** nhưng audience là **payments-api** có được dùng tại **orders-api** không?
5. Vì sao một token hợp lệ vẫn không cho user-42 đọc đơn hàng của user-99?
6. Khi introspection timeout và không có cache hợp lệ, RS nên trả loại lỗi gì và vì sao?
7. TTL cache cần phụ thuộc như thế nào vào **exp** và mục tiêu thu hồi?
8. Khi Resource API đứng sau Gateway, backend cần làm gì để chống giả identity header và bypass?
9. Tại sao không nên dùng access token của **orders-api** trực tiếp cho **payments-api** khi hai dịch vụ gọi nhau?
10. Khi phát hiện tăng 401 và timeout introspection đồng thời, những chỉ số nào cần kiểm tra trước?

**Ghi nhớ:** Resource API là nơi OAuth access token được chuyển thành quyết định truy cập tài nguyên thực tế. Với **opaque access token**, việc introspect và cache metadata chỉ tạo cơ sở xác minh; Resource API vẫn phải áp đầy đủ **audience, scope, thời hạn, thu hồi, quyền đối tượng và ranh giới tin cậy**. Một API an toàn luôn tách bạch **token có hợp lệ**, **token có được dùng cho API** và **chủ thể có quyền thực hiện yêu cầu**.

## Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client, Authorization Server, Resource Server và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): header Bearer và phản hồi lỗi 401/403.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): xác minh opaque token, active và metadata.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi và giới hạn phát hiện trạng thái.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn tài nguyên/audience của access token.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): cơ chế ràng buộc token với chứng thư.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): cơ chế chứng minh sở hữu khóa khi gọi API.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật OAuth 2.0.
