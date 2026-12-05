# Mô hình kết hợp opaque token và JWT trong OAuth 2.0

Trong hệ thống OAuth 2.0, **opaque access token** và **JWT access token** giải quyết cùng nhu cầu: đại diện cho quyền truy cập tài nguyên đã được cấp cho client. Khác biệt chủ yếu nằm ở **cách Resource Server xác minh token**. Với opaque token, API thường tra cứu trạng thái và metadata tại Authorization Server qua **introspection**; với JWT tự chứa, API thường kiểm tra chữ ký và các claims ngay tại chỗ.

Thực tế, nhiều nền tảng không dùng duy nhất một loại token cho mọi ứng dụng. Họ có thể dùng **opaque token ở ranh giới bên ngoài** để kiểm soát thu hồi tập trung, rồi dùng **JWT ngắn hạn có audience riêng** giữa các dịch vụ; hoặc dùng JWT cho API tải lớn và opaque token cho nghiệp vụ cần thu hồi chặt chẽ. Cách tổ chức này được gọi là **mô hình kết hợp (hybrid model)**.

Mô hình kết hợp có thể tận dụng ưu điểm của cả hai loại token, nhưng chỉ an toàn khi xác định rõ **ai phát hành**, **ai xác minh**, **token dành cho tài nguyên nào**, **quyền nào được chuyển tiếp** và **khi nào trạng thái thu hồi có hiệu lực**. Việc đổi định dạng token không tự động tạo thêm bảo mật hay hiệu năng.

## 1. Nắm vững ranh giới trước khi kết hợp

### 1.1. Hai cách biểu diễn access token

| Tiêu chí | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Hình dạng | Chuỗi tham chiếu không thể hiện trực tiếp claims | Token có cấu trúc, thường là ba phần Base64URL ngăn bởi dấu chấm nếu là JWS compact |
| Nguồn thông tin về hiệu lực | Thường là Authorization Server thông qua introspection | Chữ ký, claims và chính sách xác minh tại Resource Server |
| Thu hồi trước hạn | Có thể phản ánh từ lần tra cứu trạng thái tiếp theo; chịu ảnh hưởng cache | Thường cần thêm trạng thái trung tâm/denylist hoặc đợi token hết hạn |
| Độ trễ mỗi yêu cầu | Có thể phát sinh gọi mạng khi cache miss | Thường không phải gọi Authorization Server nếu đã có khóa xác minh |
| Metadata lộ trong chuỗi token | Thường không tiết lộ trực tiếp claims | Payload JWT được ký **không mặc nhiên được mã hóa**, có thể bị đọc |
| Phụ thuộc vận hành | Introspection, dữ liệu trạng thái và cache | Phân phối khóa ký/JWKS, kiểm tra claims, luân chuyển khóa và thu hồi |

Đây là so sánh các **cách triển khai phổ biến**, không phải giới hạn bắt buộc của định dạng. JWT cũng có thể được introspect; opaque token có thể được xác minh qua một kho tra cứu nội bộ. **“Opaque” không đồng nghĩa “được mã hóa”**, còn **“JWT” không đồng nghĩa “luôn an toàn và không cần tra cứu”**.

Access token, refresh token và ID token có chức năng khác nhau. **ID token** theo OpenID Connect biểu thị thông tin xác thực cho client và **không được dùng thay access token để gọi API**. Refresh token thuộc luồng làm mới tại token endpoint, không phải loại token API chấp nhận. Bài này tập trung vào **mô hình kết hợp của access token**.

### 1.2. Bốn câu hỏi xác minh bắt buộc

Không phụ thuộc token là opaque hay JWT, Resource Server cần trả lời:

1. **Nguồn phát hành có đáng tin không?** Với JWT, kiểm tra chữ ký từ issuer đã cấu hình; với opaque, chỉ tin phản hồi introspection từ Authorization Server hợp lệ.
2. **Token có còn hợp lệ không?** Kiểm tra `exp` và claims liên quan đối với JWT; kiểm tra `active` và giới hạn thời gian phù hợp đối với introspection. Thay đổi quyền/thu hồi có thể cần kiểm tra trạng thái bổ sung.
3. **Token có dành cho API này không?** Kiểm tra `aud`/resource indicator; token được cấp cho API A không thể mặc nhiên được chấp nhận ở API B.
4. **Token có đủ quyền cho thao tác và tài nguyên cụ thể không?** Kiểm tra `scope` và chính sách nghiệp vụ như quyền sở hữu dữ liệu, vai trò tổ chức hay điều kiện giao dịch.

Một API chỉ kiểm tra `active: true` hoặc chữ ký JWT hợp lệ nhưng bỏ qua audience/scope vẫn có thể cấp quyền sai. Đây là lỗi đặc biệt nguy hiểm khi kiến trúc có **nhiều loại token và nhiều Resource Server**.

## 2. Ba kiến trúc kết hợp thường gặp

### 2.1. Mẫu A: opaque ở biên, JWT ngắn hạn ở mạng nội bộ

Client nhận **opaque access token** từ Authorization Server. Khi client gọi API Gateway, gateway introspect token, kiểm tra quyền cơ bản rồi nhận hoặc tạo một **JWT nội bộ có thời hạn ngắn và audience giới hạn** thông qua cơ chế phát hành được ủy quyền. Downstream service xác minh JWT bằng khóa tin cậy, không phải introspect lại token bên ngoài cho mọi hop.

```mermaid
flowchart LR
    C[Client] -->|Opaque token| G[API Gateway]
    G -->|Introspection| A[Authorization Server]
    A -->|active, scope, aud, exp| G
    G -->|Đổi/cấp token đã được ủy quyền| T[Token Service]
    T -->|JWT nội bộ, hạn ngắn| G
    G -->|JWT aud=Orders| O[Orders Service]
    G -->|JWT aud=Payments| P[Payments Service]
    O -->|JWKS tin cậy| K[Khóa xác minh]
    P -->|JWKS tin cậy| K
```

Sơ đồ biểu thị các nhánh xử lý khả dĩ. Token cấp cho Orders và token cấp cho Payments phải có audience/scope phù hợp **riêng**; gateway không nên lấy một JWT rộng quyền rồi chuyển cho mọi dịch vụ.

**Ưu điểm:** client không nhìn thấy claims nội bộ; có thể thu hồi opaque token tại biên; downstream xác minh JWT cục bộ nên giảm số lần gọi introspection và giảm chi phí mạng giữa các service.

**Đổi lại:** gateway hoặc token service trở thành ranh giới tin cậy quan trọng. Nếu gateway được quyền cấp JWT mà không kiểm tra token gốc hoặc không giới hạn quyền, mọi service tin JWT có thể bị ảnh hưởng. Gateway chỉ được phát hành token khi có quyền đó, hoặc phải sử dụng một **Authorization Server/token service được tin cậy** để thực hiện token exchange.

### 2.2. Mẫu B: chọn loại access token theo Resource Server

Authorization Server hỗ trợ phát hành token theo yêu cầu và chính sách của từng API:

- **Opaque token** cho API thanh toán, quản trị hoặc xử lý dữ liệu nhạy cảm cần trạng thái thu hồi nhanh và kiểm soát tập trung.
- **JWT access token** cho API đọc dữ liệu ít nhạy cảm, lưu lượng cao hoặc hoạt động tại nhiều vùng, nơi xác minh cục bộ giúp giảm độ trễ.

```mermaid
flowchart TD
    C[Client] --> A[Authorization Server]
    A -->|Opaque token: aud=Payments| C
    A -->|JWT: aud=Catalog| C
    C -->|Opaque token| P[Payments API]
    C -->|JWT| K[Catalog API]
    P -->|Introspection| A
    K -->|Xác minh chữ ký + claims| J[JWKS được tin cậy]
```

**Ưu điểm:** đáp ứng chính xác nhu cầu bảo mật và hiệu năng từng API. API không phải gánh thêm cơ chế mà mình không cần.

**Rủi ro:** client và API phải hiểu rõ loại token nào được chấp nhận. Không thiết kế API thử mọi định dạng một cách tùy tiện, ví dụ “JWT xác minh lỗi thì chuyển qua introspection của một issuer khác”; điều này có thể tạo **token confusion** hoặc chấp nhận nhầm token của tài nguyên không liên quan.

Mỗi Resource Server nên có cấu hình tin cậy rõ ràng: issuer được phép, audience được chấp nhận, hình thức xác minh, bộ thuật toán JWT hợp lệ hoặc endpoint introspection tương ứng. Client cần yêu cầu đúng resource/audience trong phạm vi grant, thay vì dùng một access token trên mọi API.

### 2.3. Mẫu C: JWT để xác minh cục bộ, tra cứu trạng thái khi cần

Resource Server xác minh chữ ký và claims JWT cục bộ; với hành động rủi ro cao hoặc yêu cầu thu hồi nhanh, API còn tra cứu **trạng thái phiên/token** tại Authorization Server, qua introspection được hỗ trợ hoặc một cơ chế trạng thái đã định nghĩa.

Ví dụ: đọc danh mục sản phẩm chỉ xác minh JWT, nhưng chuyển tiền yêu cầu kiểm tra trạng thái đang hoạt động ngay trước giao dịch.

**Ưu điểm:** phần lớn lưu lượng vẫn có độ trễ thấp trong khi các hành động nhạy cảm được bảo vệ bằng kiểm tra trạng thái mới.

**Giới hạn:** kiểm tra chữ ký chỉ chứng minh token do một issuer tin cậy ký và claims chưa bị thay đổi; **nó không chứng minh quyền truy cập chưa bị thu hồi**. API phải quy định rõ endpoint nào bắt buộc kiểm tra trạng thái. Nếu tra cứu thất bại, hành động yêu cầu tra cứu không được tự chuyển sang chế độ “chỉ cần chữ ký” khi chưa có chính sách cho phép.

## 3. Thiết kế chi tiết mẫu opaque bên ngoài, JWT bên trong

Mẫu A thường được chọn trong microservice. Giả sử một ứng dụng thương mại điện tử có `Gateway`, `Orders Service` và `Payments Service`. Client nhận token opaque `AT-EXT` có quyền `orders:read` cho cổng API công khai. Nó không cần biết JWT nội bộ của hệ thống.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant A as Authorization Server
    participant S as Token Service / Exchange
    participant O as Orders Service
    C->>G: GET /orders + Bearer AT-EXT
    G->>A: Introspect AT-EXT (client authentication)
    A-->>G: active=true, scope=orders:read, aud=public-api, exp=...
    G->>G: Kiểm tra trạng thái, audience, scope và giới hạn phiên
    G->>S: Yêu cầu token cho Orders Service
    S->>S: Kiểm tra quyền trao đổi và giảm scope/audience
    S-->>G: JWT-ORDERS (scope=orders:read, aud=orders-api, TTL ngắn)
    G->>O: GET /orders + Bearer JWT-ORDERS
    O->>O: Xác minh chữ ký, iss, aud, exp, scope, quyền tài nguyên
    O-->>G: 200 OK
    G-->>C: 200 OK
```

Trong thiết kế này, gateway **không tự động biến chuỗi opaque thành JWT**. Việc cấp token nội bộ là thao tác cấp quyền mới trong một ranh giới tin cậy. Token Service phải xác minh gateway có quyền yêu cầu loại token đó và đảm bảo token được phát hành không có quyền vượt quá quyền đã được phê duyệt theo chính sách.

### 3.1. Các lớp bảo mật tại Gateway

Gateway cần thực hiện các bước sau trước khi chuyển request:

1. **Tiếp nhận:** chỉ lấy access token từ vị trí quy định, thường là `Authorization: Bearer`; không lấy token từ query string.
2. **Xác minh nguồn:** gọi introspection qua TLS, xác thực Gateway với Authorization Server và chỉ tin endpoint được cấu hình.
3. **Kiểm tra hiệu lực:** yêu cầu `active` có giá trị boolean `true`, kiểm tra `exp` nếu có, kiểm tra trạng thái phù hợp với chính sách thu hồi.
4. **Kiểm tra đích:** xác nhận `aud` chứa đúng tài nguyên công khai mà gateway đại diện và `scope` đáp ứng tuyến API.
5. **Giới hạn khi chuyển quyền:** chọn downstream cụ thể, scope tối thiểu và audience đích khi yêu cầu JWT nội bộ.
6. **Chống giả mạo thông tin nội bộ:** xóa các header định danh do client tự đưa vào (`X-User-Id`, `X-Internal-Role` nếu có), chỉ thiết lập thông tin danh tính sau khi xác thực.
7. **Bảo vệ kênh nội bộ:** dùng mTLS hoặc cơ chế nhận diện dịch vụ thích hợp; downstream không được mở đường nhận trực tiếp request công khai bỏ qua gateway.

Một gateway xác minh opaque token tốt nhưng chấp nhận `X-User-Id` do client tự đặt vẫn có thể gây lỗi nghiêm trọng. Header tự khai chỉ là dữ liệu không tin cậy, không thay thế JWT nội bộ do issuer hợp lệ phát hành.

### 3.2. Các lớp bảo mật tại downstream service

`Orders Service` phải tự xác minh JWT nhận được, thay vì chỉ tin rằng “request chắc chắn đi qua Gateway”:

- **Chữ ký:** dùng thuật toán được cho phép rõ ràng; khóa xác minh lấy từ issuer tin cậy. Không chấp nhận `alg: none` hoặc lấy khóa từ URL bất kỳ nằm trong header JWT.
- **Issuer (`iss`):** khớp đúng nhà phát hành nội bộ đã cấu hình.
- **Audience (`aud`):** hướng tới chính `Orders Service`, không được chỉ có `public-api` hoặc `payments-api`.
- **Thời hạn (`exp`, `nbf` nếu có):** hợp lệ với khoảng lệch đồng hồ nhỏ, có kiểm soát.
- **Claims quyền:** scope tương ứng endpoint; tiếp tục kiểm tra quyền trên bản ghi đơn hàng hoặc tenant đang truy cập.
- **Loại token:** khi dùng JWT access token profile, kiểm tra dấu hiệu loại token như `typ: at+jwt` theo hợp đồng để tránh dùng nhầm ID token hoặc JWT phục vụ mục đích khác.

Nếu JWT nội bộ hết hạn nhưng opaque token bên ngoài vẫn hợp lệ, gateway có thể xin JWT nội bộ mới **sau khi kiểm tra điều kiện**. Nếu opaque token đã bị thu hồi, gateway phải từ chối ngay khi trạng thái thu hồi đã được phản ánh theo chính sách cache.

## 4. Token exchange: chuyển quyền đúng cách

OAuth 2.0 Token Exchange (RFC 8693) cung cấp cơ chế chuẩn để một thành phần được ủy quyền yêu cầu token khác dựa trên token hiện có. Với mẫu opaque bên ngoài, JWT bên trong, gateway có thể gửi opaque access token làm **subject token** để xin access token dành riêng cho dịch vụ nội bộ.

Ví dụ request minh họa (giá trị `<...>` chỉ là placeholder):

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <gateway-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&subject_token=<opaque-access-token>&subject_token_type=urn:ietf:params:oauth:token-type:access_token&requested_token_type=urn:ietf:params:oauth:token-type:access_token&resource=https%3A%2F%2Forders.internal.example&scope=orders%3Aread
```

Ví dụ phản hồi khi hệ thống **được cấu hình trả JWT access token** cho `Orders Service`:

```json
{
  "access_token": "<signed-internal-jwt>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 120,
  "scope": "orders:read"
}
```

Giá trị `issued_token_type` mô tả **loại token OAuth được phát hành**, không tự chứng minh token có định dạng JWT. Việc phát hành JWT hay opaque token là quyết định của Authorization Server và hợp đồng với Resource Server. `expires_in=120` ở đây chỉ là ví dụ về thời hạn ngắn, không phải con số chuẩn bắt buộc.

Một JWT nội bộ có thể mang **payload minh họa** sau (đã bỏ phần ký và header để dễ đọc):

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-123",
  "aud": "https://orders.internal.example",
  "client_id": "web-client",
  "scope": "orders:read",
  "iat": 1796400000,
  "exp": 1796400120,
  "jti": "token-id-unique"
}
```

Ví dụ trên chỉ dùng để minh họa **claims kỳ vọng**, không phải JWT thực hay giá trị được phép tin trước khi xác minh chữ ký. Authorization Server phải xác định cách truyền tải thông tin chủ thể, client, và **ủy quyền thay mặt người dùng (delegation)** hoặc **đại diện (impersonation)** khi phù hợp; không nên tự ý gắn `sub` của người dùng vào mọi token máy với ngữ nghĩa nhập nhằng. Nếu sử dụng actor claim (`act`) để biểu diễn chuỗi tác nhân, phải áp dụng đúng chính sách và hợp đồng xác minh phía dịch vụ.

Các giới hạn quan trọng khi exchange:

| Ràng buộc | Minh họa | Vì sao cần |
|---|---|---|
| Client được phép exchange | Chỉ Gateway đã xác thực được xin token nội bộ | Chặn client bên ngoài tự tạo token có quyền nội bộ |
| Subject token hợp lệ | Opaque token active, do AS phù hợp cấp | Không chuyển tiếp token đã hết hạn/bị thu hồi |
| Audience rõ ràng | `orders.internal.example` | Tránh JWT bị dùng ở Payments hoặc API khác |
| Scope không vượt quyền | `orders:read`, không tự thêm `orders:write` | Không nâng quyền trong quá trình chuyển token |
| Hạn dùng có giới hạn | JWT nội bộ 1–2 phút theo chính sách ví dụ | Thu hẹp cửa sổ ảnh hưởng khi mất hiệu lực token gốc |
| Ràng buộc ngữ cảnh | Tenant, subject, client và mô hình delegation nhất quán | Tránh nhầm chủ thể hoặc truy cập chéo tenant |

Nếu access token bên ngoài bị ràng buộc với bên sở hữu bằng **DPoP hoặc mTLS**, gateway không được mặc định rằng có thể chuyển nguyên cơ chế ràng buộc đó vào token mới. Token exchange, holder-of-key/sender constraint và xác thực dịch vụ cần chính sách cụ thể; việc đổi thành JWT bearer không kiểm soát có thể làm mất thuộc tính bảo vệ của token gốc.

## 5. Tương tác scope, audience và chính sách cấp quyền

Mô hình kết hợp cần phân biệt **xác thực token** với **ủy quyền tài nguyên**. Giả sử token bên ngoài được cấp cho `public-orders-api`, có `orders:read` và chỉ truy cập dữ liệu của tenant `tenant-A`. Gateway muốn gọi `Orders Service` để đọc một đơn hàng.

| Trường/thuộc tính | Bên ngoài (opaque) | Bên trong (JWT) | Quy tắc chuyển tiếp |
|---|---|---|---|
| `iss` | Xác định qua AS introspection tin cậy | `https://auth.example.test` | Chỉ issuer được cấu hình được phát hành token nội bộ |
| `sub` | Thông tin chủ thể từ AS | Chủ thể được phép dùng cho downstream | Giữ đúng chủ thể và ngữ nghĩa delegation |
| `aud` | `public-orders-api` | `orders-service` | Thu hẹp về API nội bộ đích, không sao chép tràn lan |
| `scope` | `orders:read` | `orders:read` hoặc quyền thấp hơn | Không tự tăng scope vượt grant/chính sách |
| `tenant` | Thông tin được AS/chính sách xác thực | Chỉ đưa claim tenant đáng tin | Resource Server vẫn xác minh truy cập đơn hàng thuộc tenant |
| `exp` | Hạn access token gốc | Hạn ngắn và có kiểm soát | Không để token nội bộ sống vượt cửa sổ quyền mong muốn |

Trong ví dụ, request `GET /orders/123` chỉ thành công khi JWT hợp lệ **và** `Orders Service` xác nhận đơn hàng 123 thuộc tenant mà người dùng được phép truy cập. Nếu token nội bộ có `scope=orders:read` nhưng tenant sai, phải từ chối. **Scope không thay thế authorization theo dữ liệu cụ thể.**

Việc chọn audience khi phát hành token nội bộ phải theo một chính sách rõ ràng. Trong OAuth 2.0, tham số `resource` của RFC 8707 giúp xác định Resource Server được nhắm tới. Không nên sử dụng một JWT `aud=*` cho toàn mạng để giảm công sức cấu hình, vì như vậy tăng nguy cơ token bị chuyển sang API ngoài ý muốn.

## 6. Thu hồi token, cache và độ trễ hiệu lực

### 6.1. Hai cửa sổ thu hồi trong mẫu Gateway

Mẫu opaque bên ngoài, JWT bên trong có hai thời điểm cần quan sát:

1. **Gateway nhận biết token gốc bị thu hồi:** phụ thuộc thời điểm Authorization Server đổi trạng thái và **TTL của cache introspection**. Khi gateway còn cache `active: true`, request mới có thể vẫn qua cửa kiểm tra.
2. **JWT nội bộ đã phát hành hết hiệu lực:** JWT thường được xác minh cục bộ. Nếu không có cơ chế thu hồi riêng, một JWT đã phát hành có thể tiếp tục được chấp nhận đến `exp`, ngay cả khi token gốc vừa bị thu hồi.

Ví dụ các thông số minh họa:

```text
TTL cache introspection tại Gateway: tối đa 15 giây
Thời hạn JWT nội bộ:              tối đa 60 giây
Opaque token gốc bị thu hồi:      lúc 10:00:00
```

Sau khi AS thu hồi token gốc, request mới có thể còn vượt Gateway khi cache dương chưa hết hạn. JWT nội bộ đã phát hành cũng có thể tồn tại độc lập đến hạn. Vì vậy, **độ trễ vô hiệu hóa trên toàn hệ thống phụ thuộc cả cache và JWT đã cấp**, cùng khả năng JWT bị sử dụng lại trong thời gian còn hiệu lực. Không được diễn giải riêng TTL 15 giây của gateway thành cam kết “mọi service ngừng chấp nhận quyền trong 15 giây”.

Để đáp ứng yêu cầu thu hồi chặt chẽ hơn, có thể phối hợp:

- Giảm TTL cache introspection, đặc biệt ở endpoint nhạy cảm; TTL không được vượt thời hạn token gốc còn hiệu lực.
- Dùng JWT nội bộ **ngắn hạn**, audience hẹp và không cấp quyền mới nếu trạng thái token gốc đã hết hiệu lực.
- Cung cấp cơ chế vô hiệu hóa cache chủ động hoặc denylist/trạng thái phiên cho JWT nội bộ khi chính sách yêu cầu.
- Yêu cầu kiểm tra trạng thái mới ở bước thực hiện hành động nhạy cảm, ví dụ phê duyệt thanh toán.
- Giới hạn đường mạng và đối tượng được phép sử dụng JWT nội bộ, không để client bên ngoài tái sử dụng nó.

Chính sách cache nên giới hạn TTL theo công thức tư duy:

```text
ttl_cache_hop_le = min(ttl_chinh_sach, max(0, exp_token_goc - now))
```

Nếu introspection không trả `exp`, hệ thống cần thời hạn cache tối đa riêng đủ chặt. Cache nên khóa theo mã băm token và ngữ cảnh tin cậy như issuer/audience; không ghi token thô vào log. Lỗi timeout, `5xx` hoặc mạng không đồng nghĩa với `active: false` và không nên được lưu cache âm như một kết luận token đã thu hồi.

### 6.2. Không nhầm thu hồi refresh token với access token

Client có thể có **refresh token** để xin access token mới. Thu hồi refresh token chủ yếu ngăn việc cấp access token tiếp theo, nhưng **access token đã phát hành** có thể tiếp tục có hiệu lực đến hết hạn hoặc đến khi chính sách thu hồi access token được áp dụng. Trong hybrid model, hệ thống còn cần xử lý JWT nội bộ đã phát hành.

Vì thế, nếu sản phẩm yêu cầu “đăng xuất mọi thiết bị” hoặc khóa tài khoản có hiệu lực gần tức thời, thiết kế phải mô tả rõ chính sách đối với **grant/refresh token, access token opaque, cache introspection và JWT nội bộ**.

## 7. Xử lý lỗi và khả năng chịu lỗi theo từng tầng

Kết hợp opaque/JWT thường tăng số thành phần trong đường request. Quy tắc quan trọng là **mỗi tầng phải biết điều kiện tối thiểu để chấp nhận token** và hành xử an toàn nếu không kiểm chứng được.

| Sự cố | Rủi ro | Cách xử lý phù hợp |
|---|---|---|
| Introspection tại Gateway timeout | Không biết opaque token còn hiệu lực | Dùng cache dương còn hạn nếu được phép; không có bằng chứng thì fail closed, có thể trả `503` |
| Introspection trả `active: false` | Token gốc không được chấp nhận | Từ chối (`401` với bearer token không hợp lệ) và không exchange |
| Token Service không phát hành JWT | Không thể gọi downstream theo mô hình đang dùng | Không tự giả mạo JWT hay chuyển tiếp opaque token đến service không hỗ trợ; trả lỗi dịch vụ thích hợp |
| JWKS chưa cập nhật sau rotate key | Service không xác minh được JWT mới | Làm mới JWKS từ nguồn đáng tin theo chính sách; không bỏ qua kiểm tra chữ ký |
| JWT nội bộ hết hạn | Không còn quyền dùng token đã cấp | Từ chối JWT; gateway có thể lấy token mới sau khi xác minh lại điều kiện |
| JWT đúng chữ ký, sai `aud`/`iss` | Token thuộc nguồn/đích khác | Từ chối ngay, không thử đổi issuer tùy tiện |
| Scope thiếu | Token không có quyền thao tác | Trả `403` hoặc mã lỗi theo hợp đồng; không tự cấp thêm scope |
| Token bị replay | Credential bị sao chép hay chuyển tiếp | Áp dụng giới hạn audience, thời hạn, sender constraint nếu có và phát hiện bất thường |

### 7.1. Nguyên tắc fail closed

Giả sử gateway không gọi được Authorization Server. Nếu token opaque chưa từng được xác minh, **không thể suy ra token hợp lệ** chỉ vì nó có hình dạng đúng hoặc đã xuất hiện trong một request trước đó. Tương tự, `Orders Service` không được bỏ qua kiểm tra chữ ký khi JWKS lỗi hoặc nhận JWT có khóa lạ.

Các thành phần nên dùng timeout hợp lý, giới hạn retry, circuit breaker, cache trong thời hạn chính sách và giám sát tỷ lệ lỗi. Khả năng hoạt động khi hệ thống danh tính gián đoạn phụ thuộc vào mô hình cache/TTL đã lựa chọn; **nâng mức sẵn sàng bằng cách mặc nhiên tin credential chưa được xác minh sẽ làm mất ranh giới bảo mật**.

### 7.2. Khóa ký và luân chuyển JWKS

Nếu dùng JWT nội bộ, cần quản lý khóa ký như thành phần cốt lõi:

- Nhà phát hành quản lý private key an toàn, hạn chế quyền ký, thay khóa theo kế hoạch và khi có sự cố.
- Resource Server lấy public key/JWKS từ **địa chỉ issuer đã cấu hình**, cache có kiểm soát và hỗ trợ chuyển khóa trong thời gian phù hợp.
- `kid` trong JWT là **gợi ý chọn khóa** từ bộ khóa đã tin cậy; không dùng `kid`, `jku`, `x5u` tùy ý trong token để tải khóa từ nơi kẻ tấn công chỉ định.
- Resource Server có allowlist thuật toán phù hợp với issuer; không chấp nhận alg không mong đợi hoặc dùng chung khóa ký của issuer ngoài phạm vi tin cậy.
- Quan sát lỗi chữ ký khi rotate key để phân biệt sự cố cấu hình với dấu hiệu token giả mạo.

Việc xác minh cục bộ nhanh chỉ có ý nghĩa khi hệ thống quản lý khóa và claims được cấu hình nhất quán trên mọi dịch vụ.

## 8. Chọn mô hình theo yêu cầu thực tế

| Nhu cầu sản phẩm/kỹ thuật | Mô hình nên xem xét | Điều phải đánh đổi hoặc kiểm tra |
|---|---|---|
| Nhiều microservice, client không cần xem claims nội bộ | Opaque ở Gateway → JWT nội bộ ngắn hạn | Bảo vệ Gateway/Token Service và ranh giới trao đổi quyền |
| API thanh toán cần khóa phiên nhanh | Opaque + introspection ở API nhạy cảm hoặc JWT kèm kiểm tra trạng thái | Độ trễ mạng, TTL cache, bảo đảm hiệu lực thu hồi |
| API đọc có QPS lớn, hoạt động nhiều vùng | JWT cục bộ với TTL ngắn | Cập nhật JWKS, giới hạn audience và cơ chế thu hồi khi cần |
| Một nền tảng phục vụ nhiều loại client và API | Phát hành theo audience/Resource Server | Định nghĩa token contract và chống token confusion |
| Giảm phụ thuộc trực tiếp vào Authorization Server trong mạng nội bộ | JWT nội bộ hạn ngắn sau điểm xác minh tin cậy | JWT đã cấp có thể tiếp tục hợp lệ sau khi token gốc bị thu hồi |
| Cần kiểm toán truy cập theo giao dịch | Xác minh token + kiểm tra nghiệp vụ và audit tại API | Introspection log không phản ánh đầy đủ request khi có cache |

Không nên chọn hybrid chỉ vì nó cho phép dùng cả hai công nghệ. Mỗi lần chuyển token và mỗi chế độ xác minh mới đều làm tăng số chính sách, khóa, cache và nguồn lỗi phải vận hành. Nếu một hệ thống nhỏ chỉ có vài API và một yêu cầu thu hồi nhất quán, **opaque + introspection** có thể đủ; nếu không cần kiểm tra trạng thái tập trung mỗi request, **JWT được xác minh cục bộ** cũng có thể phù hợp.

## 9. Tình huống thực tế: Catalog API và Payments API

Một ứng dụng bán hàng cung cấp hai nhóm chức năng:

- `Catalog API`: đọc dữ liệu sản phẩm với lưu lượng cao, thay đổi quyền ít thường xuyên.
- `Payments API`: tạo lệnh thanh toán có rủi ro cao, cần xác minh trạng thái phiên và quyền hiện tại.

Nhóm thiết kế chọn **mẫu B**: Authorization Server cấp JWT có audience `catalog-api` cho quyền `catalog:read`; cấp opaque token có audience `payments-api` cho quyền `payments:create`.

| Tình huống | API xử lý | Kết quả mong đợi |
|---|---|---|
| Client gửi JWT `aud=catalog-api`, `scope=catalog:read` | Catalog API | Kiểm tra chữ ký/claims và quyền; có thể trả dữ liệu |
| Client gửi JWT Catalog đến Payments API | Payments API | Từ chối vì sai audience và/hoặc sai loại token theo contract |
| Client gửi opaque token Payments còn active | Payments API | Introspect, kiểm tra `payments:create`, audience và điều kiện giao dịch |
| Quản trị viên thu hồi quyền thanh toán | Payments API | Từ chối ở lần kiểm tra trạng thái mới; có thể trễ trong TTL cache |
| Authorization Server tạm lỗi, Catalog có JWKS hợp lệ | Catalog API | JWT còn hạn có thể tiếp tục được kiểm tra cục bộ |
| Authorization Server tạm lỗi, Payments không có cache còn hiệu lực | Payments API | Không thể xác minh opaque token; fail closed và xử lý lỗi dịch vụ |

Hai API được tối ưu khác nhau nhưng **không có API nào được bỏ qua audience hoặc scope**. Đây là điểm phân biệt giữa kiến trúc kết hợp có chủ đích và việc chấp nhận token tùy tiện.

## 10. Checklist triển khai và vận hành

### Thiết kế tin cậy

1. Định nghĩa rõ các **Resource Server** và `aud` được phép, loại token mỗi API chấp nhận, issuer hợp lệ và chủ thể được phép yêu cầu token.
2. Mọi JWT đều phải được xác minh chữ ký, issuer, audience, thời hạn, loại token, scope và quyền nghiệp vụ tương ứng.
3. Mọi opaque token phải được xác minh qua nguồn trạng thái tin cậy; dùng `active`, audience, scope, hạn dùng và quyền nghiệp vụ theo chính sách.
4. Nếu có token exchange, cho phép đúng client và đúng đích, giữ ngữ nghĩa subject/delegation, không nâng quyền và giới hạn thời hạn JWT nội bộ.
5. Ngăn khách hàng tự đưa thông tin danh tính tin cậy qua header; chặn đường gọi trực tiếp trái phép vào API nội bộ.

### Khả năng thu hồi và chịu lỗi

6. Định nghĩa mục tiêu thời gian thu hồi, tính cả introspection cache, token nội bộ đã phát hành và cơ chế xử lý phiên.
7. Dùng TTL cache có giới hạn, phân biệt token không hợp lệ với lỗi không thể xác minh và không tự kéo dài thời hạn token lúc sự cố.
8. Thiết kế timeout, retry có giới hạn, circuit breaker, rate limiting và mở rộng Authorization Server/Token Service khi cần.
9. Quản lý luân chuyển khóa JWKS với issuer cố định, thuật toán được phép và quy trình xử lý khóa bị lộ.

### Bảo vệ dữ liệu và giám sát

10. Giữ token thô khỏi URL/log/telemetry; dùng TLS trên mọi hop và bảo vệ bearer token trong client, gateway và service.
11. Theo dõi lỗi introspection, lỗi token exchange, cache hit/miss, latency, token bị từ chối, lỗi chữ ký/JWKS và độ trễ hiệu lực thu hồi.
12. Ghi audit ở endpoint nghiệp vụ, vì log tại Authorization Server không đầy đủ mọi request khi Gateway/Resource Server sử dụng cache.

## 11. Những hiểu lầm cần tránh

**“Khi chuyển opaque thành JWT, JWT mới tự động giữ nguyên cơ chế thu hồi của token gốc.”** Không đúng. JWT tự chứa thường được chấp nhận đến `exp` trừ khi có thêm kiểm tra trạng thái, denylist hoặc cơ chế ràng buộc khác. Cần mô hình hóa độ trễ thu hồi cho cả hai loại token.

**“JWT nội bộ đã đi qua Gateway thì downstream không cần xác minh.”** Không đúng. Downstream vẫn cần xác minh issuer, chữ ký, audience, thời hạn, scope và quyền truy cập; nếu không, một đường truy cập nội bộ khác có thể bỏ qua gateway.

**“Có chữ ký hợp lệ thì JWT dùng được ở mọi microservice.”** Không đúng. Audience quyết định token hướng tới tài nguyên nào, còn scope và chính sách nghiệp vụ quyết định thao tác được phép.

**“Introspection chỉ dành cho opaque token.”** Không hoàn toàn đúng. RFC 7662 định nghĩa endpoint kiểm tra trạng thái token; Authorization Server có thể hỗ trợ introspection cho JWT. Việc áp dụng phải theo hợp đồng dịch vụ.

**“Gateway có thể tự sửa payload JWT để thêm quyền rồi ký lại bằng bất kỳ khóa nào.”** Không đúng. Token nội bộ chỉ được tin nếu phát hành bởi issuer được ủy quyền và quyền của token tuân thủ chính sách. Tự tạo JWT ngoài ranh giới tin cậy có thể biến gateway thành nguồn cấp quyền trái phép.

**“Hệ thống kết hợp phải có đúng một endpoint xác minh cho mọi trường hợp.”** Không đúng. Kiến trúc có thể dùng xác minh cục bộ cho JWT, introspection cho opaque và kiểm tra trạng thái bổ sung cho thao tác nhạy cảm; điều quan trọng là hợp đồng xác minh của **từng API rõ ràng và kiểm thử được**.

## 12. Kết luận

**Mô hình kết hợp opaque token và JWT** cho phép thiết kế OAuth 2.0 cân bằng các mục tiêu: kiểm soát trạng thái tập trung và thu hồi nhanh ở những nơi cần thiết, xác minh cục bộ với độ trễ thấp ở nơi phù hợp, đồng thời hạn chế phơi bày metadata ở ranh giới bên ngoài. Ba cách triển khai tiêu biểu là **opaque tại Gateway rồi trao đổi sang JWT nội bộ**, **phát hành loại token khác nhau theo API** và **JWT cục bộ kết hợp tra cứu trạng thái cho thao tác rủi ro cao**.

Giá trị của mô hình không nằm ở việc sử dụng hai định dạng cùng lúc, mà ở khả năng xác định và thực thi đúng **ranh giới tin cậy, issuer, audience, scope, thời hạn và chính sách thu hồi**. Thiết kế cache, token exchange, khóa ký và xử lý lỗi cần được xem là một phần của cơ chế bảo mật từ đầu.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0), RFC 6750 (Bearer Token Usage), RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 8693 (OAuth 2.0 Token Exchange), RFC 8707 (Resource Indicators), RFC 9068 (JWT Profile for Access Tokens), RFC 9449 (DPoP) và RFC 9700 (OAuth 2.0 Security Best Current Practice).
