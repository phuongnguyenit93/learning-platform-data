# Thu hồi token trong vòng đời OAuth 2.0

Một access token có thể **chưa hết hạn** nhưng đã không còn được phép sử dụng: người dùng rút quyền của ứng dụng, quản trị viên khóa phiên, ứng dụng bị xâm nhập hoặc hệ thống phát hiện refresh token bị dùng lại. Đó là lúc cần **thu hồi token** (*token revocation*).

Trong hệ thống sử dụng **opaque access token**, Authorization Server thường lưu trạng thái token và Resource Server có thể kiểm tra hiệu lực qua **introspection**. Với **JWT access token**, Resource Server có thể tự xác minh chữ ký và thời hạn, nhưng **chữ ký hợp lệ không chứng minh token chưa bị thu hồi**. Vì vậy, cơ chế thu hồi phải được thiết kế xuyên suốt từ Authorization Server đến điểm thực thi quyền truy cập.

Mục tiêu của bài học là hiểu **thu hồi gì, ai được phép thu hồi, token nào bị ảnh hưởng, Resource Server biết tin thu hồi bằng cách nào và sau bao lâu quyền truy cập thực sự bị chặn**.

## 1. Thu hồi token là gì?

**Token revocation** là việc làm một token vốn được phát hành hợp lệ **không còn được chấp nhận** trước khi nó hết hạn theo lịch định sẵn, hoặc làm mất khả năng tiếp tục nhận token từ một quyền ủy nhiệm đã cấp.

Phân biệt bốn tình huống dễ nhầm:

| Tình huống | Điều xảy ra | Điều không nên tự suy diễn |
| --- | --- | --- |
| **Token hết hạn** (*expiration*) | Đã đến hạn `exp` hoặc hạn do Authorization Server quản lý | Không có nghĩa quyền ủy nhiệm tổng thể đã bị thu hồi |
| **Access token bị thu hồi** | Token đang xét không còn được phép truy cập API | Không chắc refresh token hoặc các token khác cùng grant cũng bị thu hồi |
| **Refresh token / grant bị thu hồi** | Client không còn được phép đổi refresh token đó lấy access token mới | Access token đã phát hành có thể vẫn được RS chấp nhận trong một khoảng thời gian tùy cơ chế kiểm tra |
| **Đăng xuất ứng dụng** (*logout*) | Kết thúc phiên làm việc của client hoặc phiên đăng nhập theo quy trình tương ứng | Không tự bảo đảm mọi access token, refresh token, phiên ở ứng dụng khác đều mất hiệu lực |

**Không nhầm lẫn việc xóa token khỏi bộ nhớ của client với thu hồi ở Authorization Server.** Xóa bản sao cục bộ giúp client ngừng sử dụng token đó, nhưng không làm vô hiệu hóa token đã bị sao chép hoặc đánh cắp.

### 1.1. Nhìn lại các thực thể

- **Resource Owner:** chủ thể có thẩm quyền cấp hoặc rút quyền truy cập tài nguyên, chịu các giới hạn chính sách của hệ thống.
- **Client:** ứng dụng nhận và dùng access token; có thể yêu cầu thu hồi token của chính nó thông qua cơ chế hỗ trợ.
- **Authorization Server (AS):** phát hành token, quản lý trạng thái hoặc quyền ủy nhiệm, tiếp nhận yêu cầu thu hồi.
- **Resource Server (RS):** API nhận token, phải quyết định token có còn hợp lệ **và** đủ quyền cho yêu cầu hiện tại không.

Trong triển khai phân tán, **AS ghi nhận thu hồi thành công** và **RS đã ngừng chấp nhận token** là hai mốc khác nhau. Chênh lệch giữa hai mốc là yếu tố thiết kế quan trọng.

## 2. Thu hồi nằm ở đâu trong vòng đời token?

Một vòng đời điển hình:

```mermaid
flowchart TD
    A[Client được cấp quyền] --> B[AS phát hành access token]
    B --> C[RS kiểm tra token khi client gọi API]
    C --> D{Token còn hiệu lực và đủ quyền?}
    D -->|Có| E[Chấp nhận yêu cầu]
    D -->|Không| F[Từ chối yêu cầu]
    E --> G{Trạng thái thay đổi?}
    G -->|Chưa| C
    G -->|Đến hạn exp| H[Token hết hạn]
    G -->|Thu hồi token / grant| I[AS ghi nhận thu hồi]
    I --> J[RS nhận biết trạng thái mới]
    J --> F
    H --> F
```

Các sự kiện có thể kích hoạt thu hồi:

1. **Người dùng ngắt kết nối ứng dụng:** rút quyền truy cập mà client từng được cấp.
2. **Quản trị viên vô hiệu hóa tài khoản, phiên hoặc quyền ủy nhiệm:** áp dụng chính sách an ninh và quản trị.
3. **Phát hiện rò rỉ token hoặc thiết bị bị mất:** hạn chế khả năng bên thứ ba tái sử dụng credential.
4. **Client tự ngừng dùng một token:** ví dụ khi người dùng ngắt kết nối dịch vụ bên thứ ba.
5. **Refresh token rotation phát hiện dùng lại token cũ:** có thể là dấu hiệu refresh token đã bị đánh cắp.
6. **Thay đổi quyền tổ chức:** các token liên quan có thể cần mất hiệu lực sớm nếu chỉ đợi thời hạn tự nhiên là không đáp ứng yêu cầu an toàn.

Không phải thay đổi quyền nào cũng yêu cầu thu hồi mọi access token. Ví dụ người dùng mất quyền đọc một đơn hàng nhưng vẫn được đọc các đơn khác: RS có thể kiểm tra quyền **theo từng bản ghi** và từ chối đơn hàng đã bị rút quyền, ngay cả khi token còn `active: true`. Cần xác định rõ đối tượng thu hồi ở mỗi tình huống.

## 3. Thu hồi access token, refresh token và authorization grant

Trong OAuth 2.0, nên xem xét ba cấp tác động:

| Đối tượng | Tác dụng chính | Điểm cần lưu ý |
| --- | --- | --- |
| **Access token** | Cho phép gọi Resource Server theo scope/audience/thời hạn được cấp | Có thể bị thu hồi trước `exp`; RS phải có cách nhận biết |
| **Refresh token** | Cho phép client yêu cầu access token mới theo quyền còn hiệu lực | Thu hồi nó chặn khả năng tiếp tục làm mới bằng refresh token đó |
| **Authorization grant / phiên cấp quyền** | Nguồn quyền mà nhiều token có thể được phát hành dựa vào | Thu hồi grant có thể cần làm mất hiệu lực toàn bộ token và refresh-token family liên quan, tùy chính sách |

Ví dụ: một client giữ access token còn hạn 5 phút và refresh token còn hạn 30 ngày. Khi người dùng ngắt kết nối ứng dụng:

- Nếu hệ thống **chỉ thu hồi refresh token**, client không thể làm mới sau này, nhưng access token đang lưu **có thể còn dùng được trong tối đa khoảng 5 phút**, tùy cách RS kiểm tra.
- Nếu hệ thống **thu hồi cả access token và refresh token** và RS introspect trực tiếp, access token có thể bị từ chối ngay ở lần kiểm tra tiếp theo.
- Nếu RS cache kết quả introspection cũ, việc từ chối có thể bị trì hoãn đến khi cache bị xóa hoặc hết hạn.

**Phạm vi thu hồi phải được xác định trong chính sách**, không dựa vào giả định rằng thu hồi một token sẽ tự động hủy mọi token cùng người dùng.

### 3.1. Thu hồi có cần hủy tất cả thiết bị?

Không nhất thiết. Các thao tác quản trị có thể khác nhau:

- **Ngắt một ứng dụng:** hủy các quyền/token gắn với một client và một người dùng.
- **Đăng xuất một thiết bị:** chấm dứt phiên và các token gắn với thiết bị hoặc session cụ thể.
- **Đăng xuất khỏi tất cả thiết bị:** vô hiệu hóa các session, grant hoặc token family thuộc phạm vi đã thiết kế.
- **Khóa toàn bộ tài khoản:** chặn cấp token mới và xử lý token hiện hữu theo chính sách an ninh.

Để thực hiện đúng, AS cần lưu được quan hệ giữa `token_id`, `client_id`, `subject`, `session_id`, `grant_id` và `family_id` khi các khái niệm này có trong mô hình. Đây là ví dụ về dữ liệu nội bộ; chuẩn OAuth không buộc mọi triển khai phải có các cột tên như vậy.

## 4. Cơ chế chuẩn: OAuth 2.0 Token Revocation (RFC 7009)

RFC 7009 mô tả **revocation endpoint** để client thông báo rằng token không còn cần thiết hoặc cần bị thu hồi. Endpoint này khác với **token endpoint** dùng để phát hành/refresh token và **introspection endpoint** dùng để hỏi trạng thái token.

Một request minh họa:

```http
POST /oauth/revoke HTTP/1.1
Host: auth.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <base64(client-id:client-secret)>

token=rt_example_opaque_value&token_type_hint=refresh_token
```

Trong đó:

- **`token`:** tham số bắt buộc, chứa token client muốn thu hồi.
- **`token_type_hint`:** tham số tùy chọn, có thể là `refresh_token` hoặc `access_token` để giúp AS tìm nhanh trong kho token. Đây chỉ là **gợi ý**, không phải chứng cứ xác nhận loại token.
- **Client authentication:** AS xác thực client nếu loại client/cơ chế được dùng yêu cầu; với **public client**, không được giả định client có thể giữ bí mật client secret. AS vẫn phải kiểm tra ràng buộc giữa token và client để tránh một client tùy tiện thu hồi token của client khác.
- **TLS/HTTPS:** bắt buộc bảo vệ token và credential trên đường truyền. Không đưa token vào query string, log, URL analytics hoặc thông báo lỗi.

Trong ví dụ `Authorization: Basic ...` chỉ minh họa một cơ chế xác thực confidential client; triển khai có thể dùng cách khác đã thỏa thuận, như mTLS hoặc private-key JWT. **Không hard-code hoặc ghi log credential**.

### 4.1. Phản hồi thành công có nghĩa gì?

Một revocation endpoint thường trả:

```http
HTTP/1.1 200 OK
Content-Length: 0
```

Theo RFC 7009, AS cũng có thể trả **HTTP 200** khi token được gửi vào **không hợp lệ hoặc không tồn tại**. Điều đó giúp tránh tiết lộ cho caller liệu một token cụ thể đã từng tồn tại hay chưa.

Vì vậy:

- **HTTP 200 là AS đã xử lý yêu cầu thu hồi theo hợp đồng**, không phải bằng chứng rằng chuỗi token trước đó tồn tại.
- **HTTP 200 không tự chứng minh mọi Resource Server đã xóa cache** hoặc đã ngừng chấp nhận mọi token cùng grant.
- Client nên xử lý phản hồi một cách **idempotent**: gửi lại yêu cầu thu hồi token không còn hiệu lực không phải lý do để lỗi nghiệp vụ.
- Nếu AS trả lỗi xác thực client, lỗi mạng hoặc lỗi máy chủ, **không thể coi thu hồi đã được thực hiện** khi chưa có bằng chứng phù hợp.

Trường hợp AS không hỗ trợ thu hồi loại token đang gửi có thể trả `unsupported_token_type`. Theo RFC 7009, AS **phải hỗ trợ thu hồi refresh token** và **nên hỗ trợ thu hồi access token**; nếu hệ thống cần thu hồi access token tức thời, khả năng thực tế của nhà phát hành phải được xác minh khi tích hợp.

### 4.2. Thu hồi dây chuyền: policy quan trọng hơn loại token

RFC 7009 cho phép chính sách tác động tới token liên quan:

- Khi **thu hồi access token**, AS **có thể** thu hồi refresh token cùng grant.
- Khi **thu hồi refresh token**, nếu AS có hỗ trợ thu hồi access token, AS **nên** làm mất hiệu lực cả access token dựa trên cùng authorization grant.
- Khi cần vô hiệu hóa **toàn bộ phiên/grant**, ứng dụng phải dùng cơ chế và phạm vi thu hồi mà AS thực sự cung cấp, không giả định mọi token bị hủy chỉ vì một lệnh revocation.

Hai AS khác nhau có thể có chính sách thu hồi dây chuyền khác nhau nhưng đều tuân thủ các yêu cầu giao thức liên quan. Hãy ghi rõ phạm vi thực thi vào hợp đồng hệ thống và đưa vào kiểm thử.

## 5. Opaque token: AS thu hồi, RS nhận biết qua introspection

Với opaque access token, Resource Server thường không thể xác minh hiệu lực từ chuỗi token. Nó gọi **OAuth 2.0 Token Introspection (RFC 7662)** để hỏi AS.

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng / Admin
    participant C as Client
    participant AS as Authorization Server
    participant RS as Resource Server
    U->>AS: Rút quyền / yêu cầu thu hồi
    Note over C,AS: Hoặc Client gọi revocation endpoint được ủy quyền
    AS->>AS: Đánh dấu token/grant không còn hiệu lực
    AS-->>U: Ghi nhận yêu cầu thu hồi
    C->>RS: Gọi API với access token cũ
    RS->>AS: POST /introspect (xác thực RS)
    AS-->>RS: {"active": false}
    RS-->>C: 401 Unauthorized (invalid_token)
```

Khi token hợp lệ, một phản hồi introspection minh họa có thể là:

```json
{
  "active": true,
  "client_id": "reporting-client",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Sau khi token bị thu hồi, AS có thể trả:

```json
{
  "active": false
}
```

**`active` là trường bắt buộc** của phản hồi introspection thành công theo RFC 7662. Các trường còn lại là metadata tùy theo chính sách AS và ngữ cảnh RS. AS có thể không tiết lộ lý do một token không hợp lệ, nên RS **không nên suy diễn** từ `active: false` rằng token cụ thể đã hết hạn hay đã bị người dùng thu hồi.

### 5.1. RS cần kiểm tra những gì?

Khi xử lý một request có opaque access token:

1. Xác minh kết quả introspection **đến từ AS tin cậy**, qua HTTPS, với cơ chế xác thực/ủy quyền phù hợp.
2. Đảm bảo `active` **đúng bằng `true`**; nếu thiếu hoặc là `false`, từ chối token.
3. Kiểm tra **audience** phù hợp API hiện tại, bằng metadata introspection hoặc ràng buộc tương đương đáng tin.
4. Kiểm tra **scope** đủ quyền cho thao tác.
5. Kiểm tra **subject, client, tenant và quyền trên tài nguyên cụ thể**.
6. Tuân thủ thời hạn, điều kiện tài khoản, chính sách truy cập và các ràng buộc bổ sung.

**Một token còn `active: true` không cho phép tất cả yêu cầu.** Ví dụ token dành cho Billing API hoặc chỉ có `orders.read` không được sử dụng để xóa đơn hàng trong Orders API.

### 5.2. Khi AS bị lỗi, có nên tin token cũ?

Nếu introspection bị timeout hoặc AS không sẵn sàng:

- RS có thể dùng **cache introspection còn hạn và đúng ngữ cảnh** nếu chính sách bảo mật chấp nhận độ trễ thu hồi đó.
- **Không dùng cache đã hết hạn**, không tự đặt `active: true`, không tin token chỉ vì lần trước từng hợp lệ.
- Nếu thiếu bằng chứng hợp lệ, RS phải **fail closed** (không cấp quyền). HTTP status trả về có thể theo chính sách lỗi dịch vụ; không bắt buộc mọi lỗi dependency đều là `401`.
- Thiết kế timeout, retry giới hạn, circuit breaker và giám sát để sự cố AS không tạo bão truy vấn.

Không nên nghĩ “thu hồi opaque token tức thời” trong mọi kiến trúc: **thời điểm AS cập nhật trạng thái**, **thời điểm cache bị làm mất hiệu lực** và **thời điểm RS nhận request mới** quyết định hành vi thực tế.

## 6. JWT: vì sao revoke ở AS chưa đủ?

Một JWT access token dạng JWS được ký số chứa các claim như:

```json
{
  "iss": "https://auth.example",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "iat": 1893455700,
  "exp": 1893456000,
  "jti": "jwt-unique-id-example"
}
```

Resource Server có thể xác minh chữ ký bằng public key tin cậy, kiểm tra `iss`, `aud`, `exp`, `nbf` (nếu có) và các điều kiện profile, rồi tiếp tục phân quyền. **Không có trường tiêu chuẩn nào trong chữ ký chứng minh rằng grant vẫn được cho phép tại thời điểm kiểm tra**.

Ví dụ, AS thu hồi token lúc 10:01 nhưng token có `exp` lúc 10:05. Nếu RS **chỉ verify chữ ký + thời hạn offline**, token cũ có thể vẫn được chấp nhận trong khoảng bốn phút đó. Gọi revocation endpoint theo RFC 7009 **không tự đồng bộ** trạng thái tới một RS chỉ xác minh JWT offline.

### 6.1. Các chiến lược thu hồi JWT

| Chiến lược | Cách hoạt động | Đánh đổi / giới hạn |
| --- | --- | --- |
| **Access token sống ngắn** | Giới hạn khoảng thời gian JWT có thể được chấp nhận | Thu hồi trước hạn không có hiệu lực ngay; cần làm mới token thường xuyên hơn |
| **Denylist theo `jti`** | RS từ chối token ID nằm trong danh sách thu hồi | Cần lưu trạng thái, đồng bộ và kiểm tra denylist; `jti` phải được phát hành/diễn giải đáng tin |
| **Denylist theo session/grant** | RS từ chối token thuộc phiên/grant đã bị hủy | Cần metadata và hệ thống phân phối trạng thái |
| **Introspection JWT** | RS hỏi AS về trạng thái token trước khi cho phép | Phát sinh phụ thuộc mạng và bài toán cache như opaque token |
| **Event-driven revocation** | AS phát sự kiện, RS/gateway cập nhật bản sao trạng thái | Có độ trễ giao nhận, xử lý trùng lặp, thứ tự sự kiện và rủi ro mất sự kiện |
| **Phiên bản quyền / mốc thời gian thu hồi** | RS đối chiếu phiên bản hoặc `iat` với trạng thái mới nhất của chủ thể | Cần trạng thái mới nhất và quy tắc so sánh, có thể ảnh hưởng nhiều token |
| **Rút quyền ở lớp dữ liệu** | RS kiểm tra ACL/quyền tài nguyên hiện tại | Không thay thế thu hồi token nếu token dùng được cho API hoặc quyền khác |

Khi sử dụng denylist theo `jti`, khóa phải **gắn với issuer** để tránh trùng token ID giữa các nhà phát hành. Nếu lựa chọn hash token làm định danh, cần thiết kế phù hợp với cơ chế phát hành và hiệu năng; tuyệt đối tránh đưa nguyên văn token Bearer vào log. Có thể giữ bản ghi thu hồi tới khi tất cả token liên quan đã hết hạn, sau đó dọn dẹp theo chính sách.

**Không dùng việc xoay khóa ký như cơ chế thu hồi một token đơn lẻ.** Loại bỏ khóa cũ có thể vô hiệu hóa cả một nhóm JWT hợp lệ và ảnh hưởng lớn tới dịch vụ. Key rotation là cơ chế quản trị khóa; trường hợp khóa lộ cần quy trình ứng cứu riêng.

### 6.2. Token format không quyết định toàn bộ mô hình thu hồi

Một JWT có thể bị introspect, bị denylist hoặc bị ràng buộc phiên để thu hồi trước hạn. Một opaque token có thể được xác minh bằng kho trạng thái nội bộ mà không gọi HTTP introspection ở từng request. Lựa chọn thực sự là **nguồn chân lý về trạng thái token và cách RS nhận thông tin đó**.

## 7. Refresh token rotation và phát hiện reuse

Refresh token thường có thời hạn dài hơn access token. Một số hệ thống dùng **refresh token rotation**: mỗi lần client sử dụng refresh token hợp lệ, AS cấp refresh token mới và làm mất hiệu lực token cũ.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client hợp lệ
    participant A as Attacker giữ bản sao cũ
    participant AS as Authorization Server
    C->>AS: Dùng refresh token R1
    AS->>AS: Đổi R1 thành used/revoked
    AS-->>C: Access token mới + refresh token R2
    A->>AS: Dùng lại R1
    AS->>AS: Phát hiện reuse
    AS-->>A: invalid_grant
    AS->>AS: Có thể thu hồi token family / grant
    Note over AS: Chính sách xử lý phụ thuộc AS và ngữ cảnh rủi ro
```

Ở ví dụ này, AS không thể mặc nhiên biết phía nào là client hợp lệ nếu có hai bên cùng nắm token cũ. Vì vậy, với public client hoặc các trường hợp có rủi ro, **phát hiện reuse** có thể dẫn tới vô hiệu hóa refresh-token family/grant và yêu cầu người dùng xác thực/cấp quyền lại.

Cần thiết kế:

- **Thao tác refresh nguyên tử:** không để hai request đồng thời cùng đổi một refresh token thành hai token mới.
- **Ràng buộc token với client/session/family:** chỉ thu hồi đúng phạm vi và làm rõ quan hệ với access token đã phát hành.
- **Chính sách xử lý retry/race:** phân biệt trường hợp mạng lỗi, client gửi lại và tín hiệu bị đánh cắp; không bỏ qua reuse chỉ để tránh lỗi.
- **Xử lý token lộ:** khi có bằng chứng xâm nhập, hủy quyền tiếp tục làm mới và áp dụng biện pháp bổ sung cho access token còn hiệu lực.

Rotation là một biện pháp phát hiện và giới hạn rủi ro của **refresh token**, không phải bằng chứng rằng access token hiện có đã bị mọi RS từ chối.

## 8. Caching introspection: độ trễ thu hồi có thể đo được

Resource Server có thể cache kết quả introspection `active: true` để giảm độ trễ và phụ thuộc mạng. Đổi lại, khi AS thu hồi token, RS có thể dùng **kết quả cache cũ**.

Ví dụ:

| Mốc thời gian | Sự kiện | Điều có thể xảy ra |
| --- | --- | --- |
| 10:00:00 | RS introspect token, nhận `active: true`; cache 60 giây | Token được chấp nhận |
| 10:00:01 | Người dùng yêu cầu thu hồi; AS đánh dấu token inactive | Trạng thái tại AS đã thay đổi |
| 10:00:20 | Client/attacker gửi lại token đến RS | RS có thể vẫn chấp nhận nếu dùng cache cũ |
| 10:01:00 | Cache hết hạn và RS introspect lại | Nhận `active: false`, từ chối |

Trong ví dụ, mức trễ gần tối đa là **59 giây** nếu cache được tạo ngay trước khi thu hồi và không có invalidation chủ động. Con số là giả định để minh họa, không phải bảo đảm cho mọi hệ thống.

### 8.1. Quy tắc TTL

Khi có `exp`, giới hạn TTL theo thời hạn còn lại và ngưỡng bảo mật nội bộ:

```text
remaining = max(0, exp - now - clockSkewMargin)
ttl = min(configuredMaxTtl, remaining)
```

Trong đó:

- `exp` và `now` cùng đơn vị thời gian (ví dụ Unix seconds).
- `configuredMaxTtl` phản ánh độ trễ thu hồi tối đa mà API chấp nhận khi chỉ dùng cache TTL.
- `clockSkewMargin` giúp tránh kéo dài cache khi đồng hồ lệch; hệ thống cần đồng bộ thời gian.

Nếu `exp` không được AS trả về, phải dùng **TTL tối đa hữu hạn** theo hợp đồng hoặc không cache các kết quả tích cực ở đường xử lý nhạy cảm. Không cache một token quá thời hạn mà AS hoặc RS biết chắc.

### 8.2. Làm mất hiệu lực cache chủ động

Nếu cần thu hồi nhanh hơn TTL, AS có thể phát tín hiệu để các RS/gateway xóa cache tương ứng.

Các lưu ý:

1. **Đúng khóa:** invalidation theo định danh token, grant, subject hoặc session phải khớp cách cache được đánh chỉ mục.
2. **Tới mọi nút:** ứng dụng chạy nhiều pod/instance cần đảm bảo các nút liên quan đều cập nhật trạng thái.
3. **Thứ tự và lặp lại:** sự kiện thu hồi phải xử lý idempotent, chống sự kiện cũ ghi đè trạng thái mới; cân nhắc version/sequence.
4. **Khả năng mất sự kiện:** có quy trình reconcile hoặc TTL chặn việc cache cũ tồn tại vô hạn khi một nút bỏ lỡ sự kiện.
5. **Bảo mật kênh sự kiện:** không nhận tín hiệu từ nguồn không tin cậy; không truyền nguyên văn token nếu có thể dùng định danh/hash an toàn.
6. **Kết quả đo được:** theo dõi từ lúc AS commit trạng thái thu hồi đến lúc các RS liên quan từ chối token.

Nếu yêu cầu **thu hồi gần như tức thời**, chỉ dựa vào cache TTL 5 phút là không đáp ứng được. Cần chọn giới hạn TTL, cơ chế invalidation hoặc introspection trực tiếp theo mức rủi ro.

## 9. Thiết kế quy trình thu hồi end-to-end

Có thể tách quy trình ra thành bốn giai đoạn:

```mermaid
flowchart LR
    A[Nhận lệnh thu hồi] --> B[Kiểm tra caller và phạm vi]
    B --> C[AS ghi trạng thái token/grant]
    C --> D[Đồng bộ trạng thái tới RS/cache]
    D --> E[RS từ chối token ở request kế tiếp]
```

### Giai đoạn 1 — Xác thực và phân quyền yêu cầu

Nguồn yêu cầu có thể là client gọi RFC 7009, người dùng thao tác ở trang quản lý quyền, hoặc quản trị viên dùng API quản trị riêng.

Phải kiểm tra **caller có quyền thu hồi đối tượng đó**. Không cho phép một người gửi `token_id` bất kỳ để hủy quyền người dùng/client khác. Ở màn hình quản lý quyền, yêu cầu xác thực người dùng và kiểm tra đúng grant/session mà họ có thẩm quyền quản lý.

### Giai đoạn 2 — Ghi trạng thái một cách bền vững

AS cập nhật trạng thái theo giao dịch nguyên tử, tránh race giữa:

- Tiến trình cấp access token/refresh token mới.
- Lệnh thu hồi grant hoặc token family.
- Request refresh token đến đồng thời từ nhiều client.
- Sự kiện vô hiệu hóa tài khoản hoặc thay đổi chính sách.

Nếu token đã bị thu hồi, lệnh thu hồi lại phải an toàn; không “kích hoạt lại” token do retry hoặc xử lý sự kiện không đúng thứ tự. Nếu AS trả thành công trước khi thay đổi trạng thái được commit bền vững, hệ thống có thể tạo khoảng trống bảo mật; phải xác định ý nghĩa cụ thể của thành công.

### Giai đoạn 3 — Phân phối trạng thái

Tùy kiến trúc:

- **Opaque + introspection trực tiếp:** RS hỏi lại AS ở request tiếp theo.
- **Opaque + cache:** RS chờ TTL hoặc nhận invalidation.
- **JWT + denylist/sự kiện:** RS cập nhật dữ liệu trạng thái từ AS hoặc nguồn thu hồi đáng tin.
- **JWT chỉ verify offline:** không thấy trạng thái thu hồi trước `exp`, trừ khi có quy tắc kiểm tra bổ sung.

Đây là giai đoạn quyết định **thời gian thu hồi có hiệu lực thực tế**.

### Giai đoạn 4 — RS thực thi từ chối

Khi token đã không còn hợp lệ, RS từ chối yêu cầu với phản hồi theo chuẩn Bearer và chính sách API. Với access token không hợp lệ, thường dùng `401 Unauthorized` cùng thông tin `WWW-Authenticate: Bearer` phù hợp (RFC 6750). Nếu token hợp lệ nhưng thiếu scope, thường dùng `403 Forbidden` với `insufficient_scope`.

Không trả các chi tiết nhạy cảm về nguyên nhân token bị thu hồi cho client không có thẩm quyền. Đồng thời, việc token còn hợp lệ không thay thế kiểm tra **scope, audience, tenant và quyền đối với tài nguyên cụ thể**.

## 10. Khi việc thu hồi gặp lỗi

| Sự cố | Hành vi an toàn | Điều cần kiểm chứng |
| --- | --- | --- |
| Caller không có quyền thu hồi token | Từ chối thao tác theo chính sách | Không thay đổi token của người khác |
| RFC 7009 trả HTTP 200 cho token lạ | Xử lý như yêu cầu đã hoàn tất theo giao thức | Không làm lộ token có tồn tại hay không |
| Revocation endpoint timeout | Không khẳng định thành công khi chưa có bằng chứng | Retry an toàn, trạng thái cuối cùng và giám sát |
| AS cập nhật grant nhưng RS cache active còn hạn | RS có thể vẫn chấp nhận theo chính sách cache hiện tại | Thời gian thu hồi có hiệu lực, invalidation |
| AS/introspection không khả dụng | Dùng cache còn hạn nếu chính sách cho phép; nếu không fail closed | Tránh fallback cho phép toàn bộ |
| RS chưa nhận event denylist của JWT | Chỉ verify offline có thể tiếp tục chấp nhận JWT | SLA truyền sự kiện, cơ chế bù mất event |
| JWT chưa hết hạn nhưng grant đã bị thu hồi | Phải có kiểm tra trạng thái bổ sung nếu yêu cầu chặn sớm | Không dựa chỉ vào chữ ký/`exp` |
| Refresh token cũ được dùng lại sau rotation | Từ chối refresh cũ; thực hiện phản ứng theo chính sách reuse | Atomic rotation và xử lý family |
| Người dùng bị rút quyền đối với một bản ghi | RS từ chối bản ghi dù access token còn active | ACL và kiểm tra quyền tại API |

### 10.1. Đo độ trễ thu hồi như một SLO

Có thể định nghĩa:

```text
revocation_effective_latency =
    thời điểm RS bắt đầu từ chối token
    - thời điểm AS commit trạng thái thu hồi
```

Ví dụ nội bộ đặt mục tiêu “95% lệnh thu hồi có hiệu lực tại mọi RS liên quan trong 15 giây” thì cần có cơ chế thu thập dữ liệu và kiểm thử chứng minh được mức đó. Con số **15 giây chỉ là ví dụ**, không phải tiêu chuẩn OAuth bắt buộc.

Theo dõi thêm: số lệnh thu hồi theo lý do và loại token; tỷ lệ thành công/lỗi của endpoint; số token tiếp tục được RS chấp nhận sau lệnh thu hồi; cache hit và tuổi cache; lỗi introspection; backlog/sự kiện bị mất; khả năng key/denylist đồng bộ trên nhiều vùng.

Tài liệu vận hành cần phân biệt **“đã ghi nhận yêu cầu”**, **“AS đã vô hiệu hóa”** và **“tất cả RS đã thực thi”** để không cam kết nhầm với người dùng.

## 11. Tình huống tổng hợp: người dùng ngắt kết nối ứng dụng bên thứ ba

Giả sử ứng dụng `calendar-sync` từng được người dùng cho phép đọc lịch với scope `calendar.read` và audience `https://api.calendar.example`. AS đã phát hành:

- Opaque access token còn 10 phút.
- Refresh token còn 30 ngày.
- Resource Server đang cache introspection `active: true` tối đa 30 giây.

Lúc 14:00, người dùng ngắt kết nối `calendar-sync`.

**Thiết kế mong muốn**:

1. Xác nhận người dùng có quyền quản lý grant của `calendar-sync`.
2. AS thu hồi grant/refresh token, chặn refresh token tiếp tục phát hành access token mới.
3. AS làm mất hiệu lực các access token liên quan theo chính sách “ngắt kết nối” và ghi thời điểm thu hồi.
4. AS phát invalidation tới gateway/Resource Server, hoặc để RS nhận biết qua introspection sau khi cache tối đa 30 giây hết hạn.
5. Khi nhận token cũ, RS kiểm tra token **không còn active**, từ chối; dù token còn hạn 10 phút, nó không còn quyền truy cập.
6. Kiểm tra các request trước/sau thời điểm thu hồi, giữa nhiều replica và khi một nút bị mất sự kiện.
7. Nếu thời hạn phản ánh thu hồi cam kết **ngắn hơn 30 giây**, phải thay đổi chiến lược cache/invalidation hoặc introspect trực tiếp.

Nếu thay opaque token bằng **JWT ký số sống 10 phút** và RS chỉ xác minh offline, bước 4–5 **không tự xảy ra**. Cần cơ chế như denylist, introspection hoặc rút ngắn hạn token; nếu không, token có thể tiếp tục qua bước validation tới `exp`. Đây chính là sự khác nhau giữa **khả năng thu hồi ở Authorization Server** và **khả năng thực thi thu hồi ở Resource Server**.

## 12. Các lỗi thường gặp và cách phòng tránh

| Lỗi | Hậu quả | Khắc phục |
| --- | --- | --- |
| Coi logout/xóa token phía client là đã thu hồi token | Token bị đánh cắp vẫn có thể dùng | Thu hồi từ AS và xác định phạm vi tác động |
| Thu hồi refresh token nhưng quên access token còn sống | API tiếp tục chấp nhận token hiện hữu | Chính sách cascade rõ ràng; kiểm tra hành vi RS |
| Coi HTTP 200 của RFC 7009 là mọi token đều đã mất hiệu lực ở mọi RS | Hiểu sai sự nhất quán của hệ thống | Theo dõi AS commit, cache/invalidation và thời điểm RS chặn |
| Cho mọi client thu hồi token của người khác | Gây từ chối dịch vụ có chủ đích | Xác thực caller, kiểm tra binding và quyền |
| Dùng JWT verify offline nhưng quảng cáo “revoke tức thì” | Token vẫn qua xác minh chữ ký tới `exp` | Bổ sung kiểm tra trạng thái, SLA thực tế |
| Cache `active: true` quá lâu | Thu hồi có hiệu lực trễ | TTL theo hạn token và nhu cầu bảo mật |
| Khi AS lỗi thì mặc định cho phép | Token không còn hợp lệ có thể truy cập | Fail closed; cache chỉ khi hợp lệ và còn hạn |
| Event invalidation chỉ tới một replica | Quyền bị chặn không đồng nhất | Fan-out, reconcile, TTL giới hạn và đo trên tất cả replica |
| Thu hồi sai phạm vi (toàn bộ người dùng thay vì một app) | Gián đoạn truy cập hợp lệ | Ràng buộc rõ client, grant, session và token family |
| Ghi Bearer token vào log | Lộ credential có thể bị tái sử dụng | Log định danh an toàn, hash phù hợp và che thông tin nhạy cảm |

## 13. Bộ kiểm thử tối thiểu cho tính năng thu hồi

Một hệ thống token an toàn nên có các bài kiểm thử **hành vi xuyên suốt**, không chỉ kiểm thử endpoint revocation riêng lẻ:

1. Thu hồi **refresh token**, thử refresh lại: phải thất bại theo chính sách; xác định access token cũ có còn dùng được hay không.
2. Thu hồi **access token** đang active, introspect lại: phải nhận kết quả không hoạt động khi AS có hỗ trợ thu hồi loại token đó.
3. Gửi lại revocation request của token đã thu hồi: xử lý an toàn, idempotent theo RFC 7009.
4. Một client cố thu hồi token của client khác: không được phá quyền của bên khác.
5. AS timeout ngay sau khi nhận yêu cầu: client không tự khẳng định thành công; kiểm tra logic retry và trạng thái cuối cùng.
6. Token bị thu hồi ngay sau khi RS cache `active: true`: đo cửa sổ chấp nhận thực tế theo TTL và invalidation.
7. Nhiều RS instance ở nhiều vùng: xác nhận không có replica nào tiếp tục chấp nhận vượt mức cam kết.
8. JWT đã bị thu hồi ở AS, nhưng vẫn còn hạn và chữ ký đúng: xác minh cơ chế denylist/introspection/sự kiện có thực sự chặn được.
9. Refresh token bị dùng lại sau rotation: kiểm tra chính sách xử lý token family.
10. Token còn active nhưng `aud` sai, thiếu scope hoặc chủ thể không được truy cập tài nguyên: phải bị từ chối.
11. AS hoặc hệ thống event mất kết nối: không tự cấp quyền cho token chưa xác thực; quan sát khả năng chịu lỗi theo chính sách.
12. Token đã hết hạn: cache và denylist được dọn dẹp phù hợp nhưng không làm token được chấp nhận trở lại.

## 14. Nguyên tắc thiết kế cần ghi nhớ

Một chính sách thu hồi phải trả lời được **năm câu hỏi cụ thể**:

1. **Ai** được phép yêu cầu thu hồi? Người dùng, client, admin hay tác vụ tự động nào?
2. **Thu hồi cái gì?** Một access token, một refresh token, một token family, một session hay toàn bộ grant?
3. **Nguồn chân lý ở đâu?** Authorization Server, revocation store, denylist hoặc trạng thái quyền tài nguyên?
4. **Resource Server biết bằng cách nào?** Introspection, cache invalidation, sự kiện, tra cứu denylist hay TTL ngắn?
5. **Bao lâu có hiệu lực?** Giới hạn trễ thu hồi cho từng API, cách đo và cách xử lý khi hạ tầng gặp lỗi?

Đối với **opaque access token**, ưu điểm thường nằm ở khả năng AS kiểm soát tập trung và RS hỏi lại trạng thái; hiệu lực thu hồi còn phụ thuộc vào **caching và tính sẵn sàng của introspection**. Đối với **JWT access token ký số**, xác minh cục bộ giúp giảm phụ thuộc mạng nhưng **không tự quan sát trạng thái thu hồi**; phải kết hợp thời hạn, denylist, introspection hoặc phân phối sự kiện nếu cần chặn trước `exp`.

**Thu hồi được ghi nhận thành công chỉ có ý nghĩa bảo mật đầy đủ khi các Resource Server liên quan thực sự ngừng chấp nhận quyền truy cập đã bị rút.** Vì thế cần thiết kế cả quy trình AS, chính sách token/grant, kiểm tra audience/scope/quyền tài nguyên, caching, vận hành và kiểm thử end-to-end.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** mô hình vai trò, access token, refresh token và authorization grant.
- **RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage:** gửi Bearer token, lỗi `invalid_token` và `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, xác thực client, token type hint và cách xử lý phản hồi.
- **RFC 7662 — OAuth 2.0 Token Introspection:** trạng thái `active` và metadata để Resource Server xác minh token.
- **RFC 7519 — JSON Web Token (JWT):** claims như `exp`, `iat`, `jti`, `iss` và `aud`.
- **RFC 8725 — JSON Web Token Best Current Practices:** các kiểm tra bảo mật khi xác minh JWT.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** cấu trúc và validation JWT access token.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** hướng dẫn bảo mật OAuth 2.0, gồm refresh token rotation và các mối đe dọa.
