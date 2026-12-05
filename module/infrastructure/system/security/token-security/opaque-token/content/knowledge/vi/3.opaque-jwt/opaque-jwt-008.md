# Khi nào chọn JWT thay cho opaque access token?

Trong **OAuth 2.0**, Authorization Server (AS) cấp **access token** để client gọi API tại Resource Server (RS). Access token có thể là **opaque token** (một chuỗi không tự mô tả) hoặc **JWT access token** (thường là JWT được ký, chứa claim có cấu trúc). Cả hai đều có thể được sử dụng theo cơ chế `Authorization: Bearer <token>`; **Bearer** nói về cách trình token, còn **opaque/JWT** nói về dạng biểu diễn và cách RS xác minh token.

**Nên chọn JWT khi Resource Server cần xác minh token cục bộ, có yêu cầu độ trễ và tính sẵn sàng cao, đồng thời hệ thống chấp nhận việc một token đã phát hành có thể tiếp tục hợp lệ đến khi hết hạn nếu không xây dựng cơ chế thu hồi bổ sung.** Ngược lại, khi cần hỏi trạng thái token tập trung, thu hồi nhanh hoặc tránh đưa metadata vào token mà client nhìn thấy, **opaque token kết hợp introspection** thường là lựa chọn thuận lợi hơn.

Đây không phải quy tắc tuyệt đối. Quyết định phụ thuộc vào mức độ nhạy cảm của API, tần suất gọi, khả năng vận hành khóa ký, yêu cầu thu hồi, phạm vi tin cậy và chính sách kiểm tra quyền trên tài nguyên.

## 1. Bản chất của JWT access token

Một JWT access token thông dụng được phát hành ở dạng **JSON Web Signature (JWS)** với ba phần mã hóa base64url, ngăn cách bằng dấu chấm:

```text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
```

Ví dụ nội dung *đã giải mã để minh họa* của header và payload; **không phải một token có chữ ký hợp lệ**:

```json
{
  "header": {
    "alg": "RS256",
    "kid": "signing-key-07",
    "typ": "at+jwt"
  },
  "payload": {
    "iss": "https://auth.example.test",
    "sub": "user-123",
    "aud": "orders-api",
    "client_id": "sales-portal",
    "scope": "orders.read",
    "iat": 1795000000,
    "exp": 1795000600,
    "jti": "token-id-example-8c2"
  }
}
```

Các giá trị thời gian và danh tính trong ví dụ chỉ để minh họa. Trong JWT access token được thiết kế theo **RFC 9068**, `typ` có thể là `at+jwt` để phân biệt với những loại JWT khác. Triển khai thực tế phải tuân theo đúng profile và hợp đồng giữa AS với RS.

- **`iss` (issuer)**: bên đã phát hành token; RS chỉ chấp nhận issuer đáng tin cậy đã cấu hình.
- **`aud` (audience)**: API/resource mà token dành cho; `orders-api` không tự nhiên có quyền chấp nhận token dành cho `billing-api`.
- **`exp`, `iat`, `nbf`**: các mốc thời gian liên quan đến hiệu lực, nếu có theo profile; RS phải dùng đồng hồ đáng tin cậy và giới hạn sai lệch hợp lý.
- **`scope`**: quyền được cấp (ví dụ `orders.read`); scope chưa thay thế kiểm tra quyền đọc từng đơn hàng.
- **`sub`, `client_id`**: thông tin chủ thể và client, cần diễn giải đúng theo grant và chính sách AS.
- **`kid`**: gợi ý chọn khóa xác minh đã được tin cậy; không phải lời mời RS tải khóa từ một URL bất kỳ do token tự khai báo.

JWT ký thường **không mã hóa bí mật**: client và bên lấy được token có thể đọc payload dù không tạo được chữ ký giả. JWT có thể được mã hóa bằng JWE trong thiết kế khác, nhưng điều này tạo thêm phức tạp và không loại bỏ yêu cầu bảo vệ token.

Một access token opaque thường chỉ có giá trị như `opq_V4Zk7...`; RS không thể tự suy ra issuer, scope, audience hay `exp` từ chuỗi đó. RS thường gọi **OAuth 2.0 Token Introspection (RFC 7662)** đến AS để nhận thông tin tin cậy về trạng thái và quyền của token.

## 2. Tiêu chí cốt lõi để ưu tiên JWT

### 2.1. Resource Server cần xác minh token mà không gọi AS trên mỗi yêu cầu

Với JWT có chữ ký hợp lệ, RS có thể xác minh bằng khóa công khai của AS (hoặc cơ chế khóa phù hợp đã cấu hình), sau đó kiểm tra claim và phân quyền cục bộ. Điều này đặc biệt hữu ích khi:

- API có lưu lượng lớn và độ trễ ở mức thấp là yêu cầu quan trọng.
- Nhiều microservice cần xác minh độc lập, không muốn cùng phụ thuộc đường mạng tới introspection endpoint.
- Hệ thống chạy đa vùng hoặc có các thành phần thỉnh thoảng mất kết nối tới AS nhưng vẫn phải xử lý yêu cầu hợp lệ.
- Các thuộc tính cần để xác minh tương đối ổn định trong thời gian sống ngắn của token.

**Giới hạn:** xác minh chữ ký ngoại tuyến cho biết token do bên giữ khóa ký phát hành và payload chưa bị sửa, **không chứng minh token chưa bị thu hồi sau thời điểm phát hành**. RS vẫn phải kiểm tra `exp`, `aud`, `iss`, scope và quyền tài nguyên.

### 2.2. Chấp nhận được khoảng trễ thu hồi token

Giả sử JWT được cấp lúc 10:00, hết hạn lúc 10:10, nhưng bị AS thu hồi lúc 10:02. Nếu RS chỉ xác minh chữ ký và các claim thì token **có thể vẫn được chấp nhận đến 10:10**. Muốn dừng ngay, hệ thống phải có cơ chế bổ sung, như danh sách `jti` bị chặn, kiểm tra phiên/quyền trực tuyến hoặc tín hiệu vô hiệu hóa được truyền tới RS.

Do đó, JWT hợp lý khi **thời gian phơi lộ tối đa bằng thời hạn token** được đánh giá là chấp nhận được, hoặc chi phí vận hành cơ chế thu hồi nhanh đã được thiết kế và chấp nhận rõ ràng.

### 2.3. Claim cần thiết không nhạy cảm và có kích thước hợp lý

JWT có thể mang issuer, audience, client, scope và các claim liên quan để RS xác minh mà không cần introspection. Nhưng payload thường đọc được; nên ưu tiên **claim tối thiểu**, không nhúng mật khẩu, khóa bí mật, địa chỉ, hồ sơ cá nhân chi tiết hoặc dữ liệu kinh doanh nhạy cảm.

Token quá dài làm tăng kích thước HTTP header ở mỗi request và có thể gặp giới hạn của proxy/gateway. JWT không nên trở thành bản sao của toàn bộ hồ sơ người dùng. Nếu quyết định truy cập phụ thuộc dữ liệu thay đổi liên tục, API vẫn cần truy vấn hoặc kiểm tra quyền mới nhất.

### 2.4. Đội vận hành kiểm soát tốt vòng đời khóa ký

Lợi thế xác minh cục bộ chỉ an toàn khi có:

- Cơ chế phát hành khóa, bảo vệ **private key** và xoay vòng khóa.
- Phân phối **public key** đáng tin cậy, thường qua JWKS của issuer đã cấu hình.
- Chính sách cache JWKS, xử lý `kid` không nhận diện, mất kết nối JWKS và khóa bị thu hồi.
- Kiểm tra thuật toán ký được cho phép, issuer, audience, thời hạn, loại token và scope ở **mọi RS**.
- Quy trình ứng cứu khi khóa ký bị lộ và kế hoạch chuyển đổi khóa cho các RS.

Nếu chưa có năng lực triển khai thống nhất những kiểm tra đó, sử dụng opaque token với một mô-đun introspection được kiểm soát tập trung có thể đơn giản hơn về mặt quản trị chính sách.

## 3. Bảng quyết định: JWT hay opaque?

| Nhu cầu hoặc điều kiện | Xu hướng chọn | Lý do và đánh đổi |
| --- | --- | --- |
| API lưu lượng lớn, rất nhạy với độ trễ | **JWT** | Xác minh chữ ký cục bộ; vẫn phải tải/cache khóa và kiểm tra quyền. |
| Nhiều RS ở các vùng mạng khác nhau | **JWT** | Hạn chế phụ thuộc mạng AS trên đường xử lý chính. |
| Cần biết trạng thái thu hồi gần thời gian thực | **Opaque** | Introspection có thể phản ánh `active: false` sớm; cache phải rất ngắn hoặc được vô hiệu hóa. |
| Token chứa metadata không muốn lộ cho client | **Opaque** | Client thấy một chuỗi vô nghĩa; metadata do AS trả riêng cho RS được cấp quyền. |
| Claim ổn định trong vòng đời token ngắn | **JWT** | RS có thể sử dụng claim tin cậy sau xác minh chữ ký. |
| Quyền của người dùng/tenant thay đổi liên tục | **Cần kiểm tra quyền động** | Cả hai loại đều không tự thay thế quyết định phân quyền tại thời điểm gọi API. |
| Không có hạ tầng quản lý/luân chuyển khóa tốt | **Nghiêng về opaque** | Giảm số thành phần cần xác minh chữ ký JWT, nhưng tăng trách nhiệm HA và bảo vệ introspection. |
| AS/introspection thường xuyên không sẵn sàng | **JWT có thể phù hợp** | Khả năng xác minh cục bộ giúp duy trì dịch vụ nếu RS đã có khóa hợp lệ; vẫn cần chính sách thu hồi và xoay khóa. |
| Quy định bắt buộc token bị thu hồi phải ngừng ngay | **Opaque hoặc kiến trúc thu hồi trực tuyến** | JWT tự xác minh không đáp ứng một mình; opaque có cache cũng không tức thời nếu không có invalidation. |
| Có nhiều API, mỗi API cần scope/audience khác nhau | **Cả hai** | Cần phát hành token đúng resource và kiểm tra audience/scope ở mọi trường hợp. |

Đây là **xu hướng thiết kế**, không phải luật cứng. Opaque token cũng có thể có hiệu năng tốt với cache hợp lý; JWT cũng có thể hỗ trợ thu hồi nhanh nếu hệ thống bổ sung kiểm tra trực tuyến, nhưng khi đó lợi ích độc lập khỏi AS giảm xuống.

## 4. Sơ đồ chọn hướng tiếp cận

```mermaid
flowchart TD
    A["Bắt đầu: access token cho API"] --> B{"Cần dừng token bị thu hồi gần như ngay lập tức?"}
    B -- "Có" --> C["Ưu tiên xác minh trạng thái trực tuyến: opaque + introspection hoặc JWT + cơ chế thu hồi"]
    B -- "Không" --> D{"RS cần xác minh cục bộ với tải cao, độ trễ thấp hoặc mạng AS không ổn định?"}
    D -- "Có" --> E{"Có thể vận hành khóa ký, xác minh claim và token ngắn hạn?"}
    E -- "Có" --> F["JWT access token là ứng viên mạnh"]
    E -- "Không" --> G["Cân nhắc opaque với introspection HA và cache có kiểm soát"]
    D -- "Không" --> H{"Cần hạn chế lộ metadata hoặc quản trị trạng thái tập trung?"}
    H -- "Có" --> G
    H -- "Không" --> I["Cả hai khả thi: đo latency, chi phí, độ trễ thu hồi và mức phức tạp"]
    C --> J["Xác định SLO thu hồi, TTL cache, độ sẵn sàng và phân quyền động"]
    F --> J
    G --> J
    I --> J
```

Sơ đồ giúp nêu câu hỏi đúng thứ tự: **mức rủi ro khi token còn được chấp nhận**, **cách xác minh**, rồi **khả năng vận hành**. Không nên bắt đầu chỉ từ sở thích công nghệ hoặc giả định “JWT là hiện đại hơn”.

## 5. Điều kiện bắt buộc khi chọn JWT: Resource Server phải xác minh đầy đủ

Đọc payload JWT bằng cách giải mã base64url **không phải xác minh**. Một attacker có thể tự tạo chuỗi có payload trông hợp lệ. RS chỉ cấp quyền sau khi thư viện mật mã đáng tin cậy xác minh chữ ký và hệ thống kiểm tra tất cả điều kiện liên quan.

Trình tự khái niệm:

```text
1. Nhận Authorization: Bearer <access_token> qua HTTPS.
2. Xác định đây là loại token API được phép chấp nhận.
3. Xác minh chữ ký với khóa tin cậy của issuer được cấu hình.
   - Chỉ chấp nhận thuật toán được cấu hình cho issuer.
   - Từ chối "alg": "none" và các cách nhầm lẫn thuật toán/khóa.
4. Kiểm tra iss, aud, exp, nbf (nếu có), loại token/typ theo profile.
5. Kiểm tra scope và các ràng buộc khác mà API yêu cầu.
6. Kiểm tra quyền thực tế với tài nguyên, tenant, người dùng hoặc service.
7. Nếu mọi điều kiện đều đạt: xử lý request; ngược lại từ chối.
```

Các điểm dễ sai:

**Khóa ký và thuật toán.** RS phải sử dụng khóa thuộc issuer tin cậy, không tự động tin `jku`, `x5u` hoặc URL lấy khóa được đưa vào token. `kid` chỉ chọn trong tập khóa hợp lệ. Cần chống nhầm lẫn giữa thuật toán bất đối xứng và HMAC; kiểm tra thuật toán bằng allowlist.

**Audience và issuer.** Xác minh chữ ký thành công nhưng `aud` không chứa API nhận request thì **phải từ chối**. Nếu nhiều AS được tin cậy, phải ràng buộc mỗi issuer với tập khóa và chính sách riêng để tránh nhầm token giữa các nhà phát hành.

**Loại token.** Một **ID token** của OpenID Connect không được mặc nhiên dùng làm access token. Với profile JWT access token theo RFC 9068, RS cần áp dụng yêu cầu định dạng, claim và `typ` tương ứng để chống nhầm các loại JWT.

**Thời hạn.** Kiểm tra token chưa hết hạn và chưa được sử dụng trước thời điểm cho phép. Khoảng bù lệch đồng hồ phải nhỏ, có chủ đích; không sử dụng một `exp` đã qua hoặc tùy tiện bỏ qua thời hạn.

**Phân quyền.** Ví dụ `scope=orders.read` vẫn không cho phép xem đơn hàng của tenant khác. Kiểm tra tenant, chủ thể, sở hữu tài nguyên và chính sách thời điểm hiện tại là trách nhiệm của RS.

Khi `kid` không tìm thấy, RS có thể thử làm mới JWKS từ nguồn đáng tin cậy với giới hạn tần suất. Nếu vẫn không có khóa phù hợp, phải **từ chối xác minh**; không bỏ qua chữ ký vì JWKS đang lỗi.

## 6. Revocation: khác biệt quyết định giữa hai mô hình

Xét một access token được cấp lúc 09:00, hết hạn lúc 09:10. AS ghi nhận thu hồi lúc 09:03.

| Cách RS xác minh | Hành vi có thể xảy ra ở 09:04 | Giới hạn nhận biết thu hồi |
| --- | --- | --- |
| JWT: chỉ kiểm tra chữ ký, claim và `exp` | Token vẫn có thể vượt qua xác minh | Cho đến thời điểm token hết hạn, nếu không có cơ chế thu hồi ngoài JWT. |
| JWT + kiểm tra `jti` bị chặn tại RS | Có thể bị từ chối nếu dữ liệu chặn đã cập nhật | Theo độ trễ phân phối danh sách chặn và TTL cache. |
| Opaque + introspection mỗi lần cần xác minh | AS có thể trả `active: false`, RS từ chối | Tùy thời điểm cập nhật trạng thái ở AS, độ trễ mạng và chính sách AS. |
| Opaque + cache introspection 30 giây | Token có thể vẫn được chấp nhận nếu cache cũ còn hiệu lực | Trong khoảng cache được phép; có thể giảm bằng TTL ngắn hoặc invalidation chủ động. |

**JWT không có cơ chế thu hồi tức thời tích hợp chỉ nhờ chữ ký.** Có thể rút ngắn vòng đời access token, sử dụng danh sách `jti` thu hồi, điều tra quyền ở dịch vụ chính sách, hoặc dùng token exchange để cấp JWT ngắn hạn. Tất cả làm tăng độ phức tạp và có thể tái tạo một phần phụ thuộc mạng mà JWT định tránh.

**Opaque không tự bảo đảm thu hồi tức thời.** Nếu RS cache `active: true` quá lâu hoặc chạy theo chính sách “dùng cache cũ khi AS lỗi”, token bị thu hồi vẫn có thể được chấp nhận. Thời hạn và cơ chế vô hiệu hóa cache phải được đưa vào yêu cầu bảo mật ngay từ thiết kế.

Trong cả hai trường hợp, nếu quyền truy cập của người dùng bị rút trong lúc access token vẫn hợp lệ, API có thể cần một phép kiểm tra **authorization trực tuyến** độc lập với phép xác minh tính hợp lệ của token.

## 7. Hiệu năng: đo toàn bộ chi phí thay vì chỉ đếm một lần xác minh

Với JWT, RS phải thực hiện tính toán mật mã (kiểm tra chữ ký), parse payload và kiểm tra claim. Phần việc này có thể làm tại chỗ, không gọi AS trên từng request nếu khóa đã được cache hợp lệ.

Với opaque token, introspection có thể thêm một lần gọi mạng AS, xử lý xác thực máy khách introspection và kiểm tra chính sách. RS có thể cache kết quả introspection trong TTL ngắn, nhưng cache tăng độ trễ nhận biết thu hồi.

Ví dụ **giả định để tính tải**, không phải benchmark:

- Một cụm RS xử lý **2.000 request/giây**, mỗi request có một access token.
- Nếu mọi request đều introspect và không cache, có thể phát sinh xấp xỉ **2.000 lượt introspection/giây**.
- Nếu phần lớn request dùng lại một số token và cache hit 95%, số lần introspection còn khoảng **100 lượt/giây** trong trường hợp mô hình cache đó thực sự đạt hit rate này.
- Với JWT và public key có sẵn, các lần xác minh có thể diễn ra cục bộ; vẫn có chi phí CPU, phân phối/cập nhật JWKS và kiểm tra quyền nghiệp vụ.

Khi chọn kiến trúc, đo **p95/p99 latency, tỷ lệ lỗi, số lần gọi AS, CPU ký/xác minh, cache hit, thời gian nhận biết thu hồi và độ trễ cập nhật quyền**. Đừng giả định JWT luôn nhanh hơn trong mọi hệ thống: thuật toán, phần cứng, cache, mạng và cách triển khai đều ảnh hưởng.

## 8. Tính sẵn sàng và hành vi khi Authorization Server gặp sự cố

Lý do quan trọng để chọn JWT là **RS có thể tiếp tục xác minh token đã phát hành** khi AS tạm thời không thể phục vụ introspection, miễn là RS còn khóa xác minh phù hợp và token vẫn đáp ứng chính sách.

Tuy nhiên, JWT không hoàn toàn độc lập khỏi hạ tầng AS:

- RS cần nhận khóa mới khi AS xoay khóa. JWKS cache phải có giới hạn, cơ chế refresh và kế hoạch cho trường hợp xuất hiện `kid` mới.
- Nếu khóa ký bị lộ và cần vô hiệu hóa gấp, hệ thống phải có cách dừng tin khóa đó; cache JWKS quá dài có thể làm chậm phản ứng.
- Khi RS không có khóa phù hợp hoặc gặp lỗi xác minh, hệ thống **không** được tự động chấp nhận JWT chưa được kiểm chứng.
- Client vẫn cần liên hệ AS để được cấp hoặc làm mới token; xác minh cục bộ tại RS không làm token mới tự xuất hiện khi AS đang ngừng hoạt động.

Với opaque token, RS phải định nghĩa rõ:

- Timeout và retry có giới hạn khi introspection chậm/lỗi.
- Cache hợp lệ được dùng tối đa bao lâu, có chấp nhận kết quả cũ khi AS không sẵn sàng hay không.
- Circuit breaker, rate limiting, đa vùng và cơ chế giám sát để tránh làm AS quá tải.
- Khi **chưa đủ căn cứ xác minh**, cần từ chối truy cập và có thể trả `503 Service Unavailable` cho sự cố phụ thuộc xác minh, thay vì mặc định cho phép.

Thay đổi từ opaque sang JWT để cải thiện khả năng chịu lỗi phải kèm kế hoạch **quản lý khóa và thu hồi khi có sự cố bảo mật**. Nếu API cần trạng thái quyền tức thời từ cơ sở dữ liệu trung tâm, khả năng phục vụ khi mất kết nối vẫn có giới hạn dù token là JWT.

## 9. Scope, audience và Bearer: không được bỏ qua khi đã chọn JWT

Cả hai định dạng đều cần token **đúng mục đích**:

| Trường hợp | Kiểm tra cần thực hiện |
| --- | --- |
| `GET /orders/42` tại `orders-api` | Token được cấp cho `orders-api`, có `orders.read` và chủ thể có quyền trên đơn hàng `42`. |
| `POST /orders` tại `orders-api` | Token dành cho `orders-api`, có `orders.write` và chủ thể được tạo đơn trong tenant tương ứng. |
| `GET /invoices/77` tại `billing-api` | Token dành cho `billing-api`, có `invoices.read` và chủ thể có quyền trên hóa đơn `77`. |

Nếu JWT có chữ ký hợp lệ, `exp` còn hạn, nhưng `aud` chỉ là `orders-api`, `billing-api` phải từ chối. Đừng dùng một access token có audience quá rộng chỉ để bỏ qua việc quản lý quyền theo từng API. Có thể dùng **OAuth 2.0 Resource Indicators (RFC 8707)** để yêu cầu token cho resource cụ thể nếu AS hỗ trợ.

JWT access token vẫn có thể là **bearer token**: kẻ lấy được chuỗi token còn hiệu lực có thể phát lại nó. Chữ ký không chứng minh người gửi HTTP chính là người được cấp token. Nếu yêu cầu chống phát lại ở mức cao, cân nhắc **sender-constrained tokens** qua DPoP hoặc mTLS khi toàn bộ thành phần liên quan hỗ trợ.

## 10. Bảo vệ dữ liệu khi token được đọc hoặc ghi log

Khi chọn JWT, hãy xem payload là dữ liệu **có thể bị nhìn thấy** bởi client, thiết bị, thành phần trung gian có quyền truy cập token và bất kỳ ai lấy cắp token. JWT ký bảo vệ **tính toàn vẹn**, không bảo đảm **tính bí mật** của claim.

Các thực hành phù hợp cho cả JWT và opaque token:

1. Gửi token qua **HTTPS**, trong `Authorization: Bearer ...`; không đặt token trong URL.
2. Không lưu access token trong log, trace, exception, analytics, báo cáo lỗi hoặc source code.
3. Giới hạn phạm vi token bằng audience, scope và thời hạn; không gắn quyền rộng khi không cần.
4. Trong browser, chống XSS và hạn chế JavaScript bên thứ ba; `localStorage` không bảo vệ token trước XSS. Có thể cân nhắc Backend-for-Frontend (BFF) giữ access token phía server khi phù hợp.
5. Kiểm soát redirect để tránh gửi `Authorization` sang host ngoài dự kiến.
6. Không xem JWT hoặc opaque token là “khó bị đánh cắp” chỉ vì định dạng token khác nhau.

Với JWT, cần thêm nguyên tắc **không đưa PII hoặc quyền chi tiết không cần thiết vào payload**. Với opaque token, AS cần bảo vệ introspection endpoint và giới hạn metadata trả cho từng RS.

## 11. Các tình huống kiến trúc cụ thể

### Tình huống A: Cụm API nội bộ có lưu lượng cao

Một nền tảng có nhiều microservice trong nhiều vùng, AS cấp token cho API nội bộ, các dịch vụ cần xử lý nhanh ngay cả khi kết nối tới AS chập chờn. Quyền trong token tương đối ổn định, token được cấp ngắn hạn, đội vận hành có JWKS, rotation và kiểm tra audience/scope thống nhất.

**JWT là lựa chọn hợp lý** vì RS có thể xác minh độc lập. Nhưng cần quy định token sống bao lâu, quyền nào phải tra cứu động và cách ứng cứu nếu khóa ký hoặc token bị lộ.

### Tình huống B: API thanh toán cần thu hồi quyền rất nhanh

API xử lý hành động giá trị cao; yêu cầu nghiệp vụ cần vô hiệu hóa token sau khóa tài khoản hoặc sự kiện gian lận trong thời gian rất ngắn. AS có khả năng introspection sẵn sàng cao; RS có thể hạn chế TTL cache hoặc nhận invalidation chủ động.

**Opaque token thường phù hợp hơn** để tập trung kiểm tra trạng thái hoạt động. Dẫu vậy, vẫn phải đánh giá độ trễ thu hồi thực tế và kiểm tra quyền giao dịch ngay lúc thực hiện. JWT có thể đáp ứng khi có cơ chế trạng thái trực tuyến riêng, nhưng không còn ưu thế “chỉ xác minh cục bộ”.

### Tình huống C: Ứng dụng đối tác gọi nhiều API độc lập

Đối tác cần truy cập `orders-api` và `billing-api` với scope khác nhau. Việc JWT hay opaque **không quyết định phân quyền đúng**: AS phải phát hành token với audience phù hợp; mỗi RS phải xác minh token đúng đích và áp dụng quyền cụ thể. Nếu bên ngoài không nên nhìn metadata, opaque token có thể giảm lộ thông tin. Nếu nhiều RS cần xác minh cục bộ, JWT có thể thuận lợi với hợp đồng ký/xác minh rõ ràng.

### Tình huống D: Kết hợp opaque bên ngoài và JWT nội bộ

Một API gateway nhận **opaque token** từ ứng dụng bên ngoài, introspect với AS; sau đó một thành phần đáng tin cậy có thể dùng **token exchange** hoặc dịch vụ phát hành nội bộ để cấp **JWT ngắn hạn, audience hẹp** cho service nội bộ.

```mermaid
sequenceDiagram
    autonumber
    participant Client as Client bên ngoài
    participant GW as API Gateway
    participant AS as Authorization Server
    participant S as Internal Service
    Client->>GW: Bearer opaque token
    GW->>AS: Introspection / xác minh token
    AS-->>GW: active + metadata hợp lệ
    GW->>AS: Token exchange có xác thực (nếu được hỗ trợ)
    AS-->>GW: JWT nội bộ, audience=service
    GW->>S: Bearer JWT nội bộ
    S->>S: Xác minh chữ ký, issuer, audience, thời hạn, scope
    S-->>GW: Kết quả
    GW-->>Client: Kết quả
```

Đây là **một kiến trúc có thể lựa chọn**, không phải chức năng mặc định của OAuth 2.0. Gateway không được tự biến metadata do client gửi thành JWT đáng tin cậy. Token exchange/phát hành nội bộ phải thực hiện bởi thành phần có thẩm quyền, có xác thực và chính sách giảm quyền, giới hạn audience, TTL; downstream service vẫn phải xác minh token và quyền.

## 12. Checklist trước khi quyết định chọn JWT

Trước khi dùng JWT access token thay opaque token, hãy trả lời được:

- **Độ trễ:** Có yêu cầu p95/p99 hoặc lưu lượng đủ lớn để việc xác minh cục bộ tạo lợi ích rõ ràng không? Đã đo tải/cost introspection và mức cache thực tế chưa?
- **Thu hồi:** Thời gian tối đa token bị thu hồi vẫn có thể được chấp nhận là bao nhiêu? Có đáp ứng bằng TTL JWT hay cần denylist/kiểm tra trực tuyến?
- **Quyền:** Những quyền nào đủ ổn định trong thời hạn token? Quyền nào phải kiểm tra theo thời gian thực hoặc theo từng tài nguyên?
- **Audience:** Mỗi RS xác minh `aud`, `iss`, chữ ký, `exp`, scope và loại access token đúng profile không?
- **Khóa ký:** Có quản lý private key, JWKS tin cậy, cache, rotation, emergency rotation và ứng cứu khóa bị lộ không?
- **Riêng tư:** JWT có chứa dữ liệu không nên lộ cho client hay phát sinh rủi ro khi bị ghi log không?
- **Sẵn sàng:** Khi AS, JWKS endpoint hoặc dịch vụ quyền gặp lỗi, RS biết cách từ chối an toàn và phục hồi có giới hạn không?
- **Client:** Token được giữ kín, gửi đúng API qua HTTPS và không bị phát lại qua URL, redirect hoặc log không?

Nếu yêu cầu **độ trễ thấp + xác minh phân tán + claim ổn định + token ngắn hạn + quản lý khóa vững** cùng xuất hiện, JWT thường là lựa chọn có cơ sở. Nếu ưu tiên **trạng thái tập trung + thu hồi nhanh + hạn chế lộ metadata**, opaque token với introspection thường phù hợp hơn. Một hệ thống lớn có thể dùng cả hai ở các ranh giới tin cậy khác nhau, với chính sách xác minh, audience và quyền nhất quán.

## 13. Câu hỏi tự kiểm tra

1. Vì sao JWT đã xác minh chữ ký vẫn có thể được API chấp nhận sau khi AS ghi nhận thu hồi?
2. Nếu API không kết nối được JWKS và gặp một `kid` chưa biết, có được bỏ qua xác minh chữ ký không? Vì sao?
3. Token JWT chứa `scope=orders.read` và có audience `orders-api` có được dùng cho `billing-api` không?
4. Nếu phải dừng quyền truy cập ngay khi tài khoản bị khóa, JWT sống 15 phút có đủ đáp ứng mà không có cơ chế khác không?
5. Khi API chạy đa vùng có độ trễ introspection cao, những điều kiện nào giúp JWT trở thành lựa chọn hợp lý?
6. Vì sao lựa chọn opaque token cũng không tự giải quyết bài toán thu hồi tức thời nếu RS đang cache `active: true`?

**Tài liệu chuẩn tham khảo:** RFC 7519 (JSON Web Token), RFC 8725 (JSON Web Token Best Current Practices), RFC 9068 (JWT Profile for OAuth 2.0 Access Tokens), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 8707 (Resource Indicators for OAuth 2.0), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
