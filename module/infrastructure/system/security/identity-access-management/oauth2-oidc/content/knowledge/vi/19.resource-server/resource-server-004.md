# Introspection cho token khi kiến trúc yêu cầu

Resource server cần xác định access token gửi kèm API request có còn hiệu lực và có được phép truy cập tài nguyên mà nó bảo vệ hay không. Với token opaque, resource server không thể tự đọc nội dung token để kiểm tra chữ ký hoặc claim. Với một số kiến trúc dùng JWT, tổ chức cũng cần biết token đã bị thu hồi hoặc thay đổi trạng thái cấp quyền trước thời điểm hết hạn hay chưa. **Token introspection** cho phép resource server hỏi authorization server (AS) về trạng thái hiện tại của token qua một endpoint được bảo vệ.

RFC 7662 định nghĩa giao thức OAuth 2.0 Token Introspection. Resource server gửi token đến introspection endpoint; AS trả về thông tin về token, trong đó trường `active` cho biết token có đang hoạt động theo đánh giá của AS hay không. Resource server vẫn phải kiểm tra audience, scope và quyền nghiệp vụ trước khi phục vụ request. Introspection là một nguồn thông tin phục vụ quyết định truy cập, không thay thế toàn bộ authorization logic của API.

Trong module `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC`, introspection là lựa chọn kiến trúc hữu ích khi cần kiểm tra trạng thái tập trung, hỗ trợ opaque token hoặc rút ngắn độ trễ thu hồi. Nó cũng tạo thêm một lời gọi mạng và phụ thuộc vào tính sẵn sàng của AS. Vì vậy, cần lựa chọn dựa trên yêu cầu về thu hồi, hiệu năng, độ tin cậy và mức nhạy cảm của tài nguyên. Các nguyên tắc áp dụng chung cho web, mobile và dịch vụ, không phụ thuộc Java, Spring hay framework cụ thể.

## 1. Token introspection giải quyết vấn đề gì?

Access token đại diện cho quyền mà client được cấp để truy cập một resource server. Resource server phải quyết định token có hợp lệ trong ngữ cảnh API hiện tại hay không.

Có hai nhóm token thường gặp:

- **Opaque token:** chuỗi không mang cấu trúc claim có thể được resource server đọc và xác minh độc lập. Resource server thường cần hỏi AS hoặc một hệ thống quản lý token để biết token có hợp lệ không.
- **JWT access token:** token có cấu trúc claim và chữ ký; resource server có thể xác minh chữ ký, issuer, audience và thời hạn bằng khóa tin cậy. Tuy nhiên, xác minh JWT cục bộ không tự cho biết một token đã bị thu hồi sau khi phát hành hay chưa.

Introspection cung cấp trạng thái tập trung từ AS. Nó đặc biệt hữu ích khi:

- AS phát hành opaque access token.
- Tổ chức cần thu hồi quyền có hiệu lực nhanh hơn thời hạn JWT.
- Quyền hoặc trạng thái tài khoản có thể thay đổi trong lúc token vẫn còn hạn.
- Resource server cần metadata token do AS quản lý, ví dụ scope, subject, client hoặc audience.
- Nhiều API cần áp dụng một nguồn trạng thái token nhất quán.

Không phải mọi hệ thống đều cần introspection. Nếu JWT ngắn hạn, rủi ro chấp nhận token đã thu hồi trong phần thời gian còn lại thấp và API có thể xác minh cục bộ an toàn, việc gọi AS cho từng request có thể không đem lại lợi ích tương xứng.

## 2. RFC 7662 và introspection endpoint

RFC 7662 mô tả một endpoint mà resource server được phép gọi để hỏi trạng thái token. Endpoint này phải được bảo vệ; AS chỉ nên trả thông tin token cho resource server hoặc client được xác thực và được ủy quyền phù hợp.

Request thường dùng HTTP POST với nội dung `application/x-www-form-urlencoded`:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<access-token>&token_type_hint=access_token
```

Trong ví dụ:

- `token` là token cần kiểm tra.
- `token_type_hint` là gợi ý loại token; đây là tham số tùy chọn và không phải bằng chứng về loại token.
- Thông tin xác thực trong header đại diện cho resource server đang gọi introspection endpoint. Phương thức xác thực cụ thể phụ thuộc đăng ký client và chính sách AS.

Không gửi token trong URL query string. URL thường xuất hiện trong access log, proxy log, lịch sử trình duyệt hoặc hệ thống giám sát. Dùng TLS để bảo vệ request và response trên đường truyền, đồng thời cấu hình logging để không ghi token hoặc credential xác thực introspection.

### Introspection endpoint phải là endpoint tin cậy

Resource server cần lấy địa chỉ introspection endpoint từ metadata hoặc cấu hình AS đã được phê duyệt. Không lấy URL từ token chưa xác minh, header do client gửi hoặc tham số request tùy ý. Nếu resource server bị điều khiển để gửi token đến endpoint không tin cậy, token có thể bị rò rỉ.

Resource server cũng phải xác minh danh tính AS qua TLS và chỉ chấp nhận response từ endpoint đã cấu hình. Một response JSON có trường `active: true` từ một máy chủ bất kỳ không phải bằng chứng token hợp lệ.

## 3. Đọc response introspection

Response RFC 7662 có dạng JSON. Trường bắt buộc quan trọng nhất là `active`, một boolean cho biết token có đang hoạt động theo đánh giá của AS hay không.

Ví dụ response rút gọn cho token đang hoạt động:

```json
{
  "active": true,
  "scope": "orders.read orders.submit",
  "client_id": "orders-portal",
  "username": "user-184",
  "token_type": "Bearer",
  "exp": 1796385600,
  "iat": 1796382000,
  "sub": "user-184",
  "aud": ["https://orders.api.example"],
  "iss": "https://identity.example.com",
  "jti": "token-reference-7f31"
}
```

Các trường ngoài `active` là tùy chọn theo RFC 7662 và khả năng AS. Một số trường thường gặp:

| Trường | Ý nghĩa | Cách resource server sử dụng |
| --- | --- | --- |
| `active` | Token đang hoạt động theo đánh giá của AS. | Nếu `false`, từ chối token. Nếu `true`, tiếp tục các kiểm tra còn lại. |
| `scope` | Scope gắn với token. | So sánh với scope cần cho endpoint/hành động. |
| `client_id` | Client mà token được cấp cho. | Áp dụng policy theo ứng dụng gọi API nếu cần. |
| `sub` | Chủ thể mà token đại diện, nếu có. | Ánh xạ tới danh tính/tài khoản phù hợp. |
| `aud` | Tài nguyên hoặc resource server mà token hướng tới. | Xác nhận API hiện tại nằm trong audience được phép. |
| `iss` | Issuer phát hành token, nếu được trả về. | Đối chiếu với AS đã cấu hình tin cậy. |
| `exp` | Thời điểm token hết hạn. | Không chấp nhận token đã hết hạn; xử lý sai lệch đồng hồ có giới hạn. |
| `iat` | Thời điểm token được phát hành. | Hỗ trợ kiểm tra tuổi token và điều tra. |
| `nbf` | Thời điểm token bắt đầu có hiệu lực, nếu có. | Không chấp nhận token trước thời điểm hiệu lực. |
| `token_type` | Loại token, ví dụ `Bearer`. | Áp dụng cách sử dụng token phù hợp. |
| `jti` | Định danh token, nếu có. | Hỗ trợ audit hoặc đối chiếu denylist theo thiết kế. |

AS có thể trả thêm claim hoặc metadata theo chính sách. Resource server chỉ nên dùng các trường đã được thống nhất trong hợp đồng tích hợp; không suy diễn quyền từ claim không rõ nguồn hoặc không được định nghĩa.

### Khi `active` là false

Nếu token không tồn tại, hết hạn, bị thu hồi hoặc không được AS coi là hợp lệ cho yêu cầu introspection, AS có thể trả `active: false`. Resource server cần từ chối token và không cố giải mã hoặc chấp nhận nó theo một đường xử lý dự phòng không an toàn.

Response không nên tiết lộ quá nhiều lý do chi tiết cho người gọi không đáng tin cậy. Việc token không tồn tại, đã hết hạn hay bị thu hồi có thể được xử lý tương tự ở phía API; chi tiết vận hành có thể được ghi trong audit log nội bộ mà không chứa token.

## 4. `active: true` chưa đồng nghĩa request được phép

`active: true` chỉ cho biết AS coi token đang hoạt động. Resource server vẫn phải xác định token có phù hợp với API và hành động đang yêu cầu hay không.

Một quy trình kiểm tra thường gồm:

1. Xác minh response đến từ introspection endpoint tin cậy qua TLS.
2. Kiểm tra `active` là boolean `true`; thiếu trường hoặc kiểu dữ liệu sai phải được xử lý như response không hợp lệ.
3. Kiểm tra `iss` nếu response có trường này và đối chiếu với issuer được cấu hình.
4. Kiểm tra `aud` có chứa định danh resource server hiện tại.
5. Kiểm tra `exp` và `nbf` nếu được trả về; áp dụng clock skew nhỏ, có giới hạn.
6. Kiểm tra token type và các điều kiện binding nếu hệ thống sử dụng token ràng buộc với chứng thư hoặc khóa.
7. Kiểm tra scope hoặc quyền tương ứng với endpoint/hành động.
8. Kiểm tra authorization nghiệp vụ như quyền sở hữu tài nguyên, tenant, trạng thái tài khoản và quan hệ dữ liệu.

Ví dụ, token có `active: true` và scope `orders.read` có thể được phép đọc đơn hàng nhưng không được phép hủy đơn hàng nếu hành động hủy yêu cầu `orders.cancel`. Tương tự, token hợp lệ cho API kho hàng không thể được dùng tại API thanh toán nếu audience không khớp.

## 5. Bảo vệ introspection endpoint và xác thực resource server

Introspection endpoint là một giao diện nhạy cảm vì nó nhận bearer token và có thể tiết lộ metadata về token. AS cần xác thực resource server gọi endpoint và giới hạn response theo quyền của resource server đó.

Các biện pháp quan trọng:

- **Client authentication:** đăng ký từng resource server và yêu cầu phương thức xác thực phù hợp, ví dụ client secret được bảo vệ, `private_key_jwt` hoặc mTLS theo khả năng AS.
- **Authorization:** chỉ cho resource server hỏi token thuộc phạm vi mà nó được phép kiểm tra; không cho mọi client tùy ý tra cứu token.
- **TLS:** bảo vệ request/response và xác minh chứng thư máy chủ.
- **Rate limiting:** giới hạn tần suất theo client, token và nguồn gọi để giảm nguy cơ dò token hoặc gây quá tải.
- **Response minimization:** chỉ trả các claim cần thiết cho resource server đó.
- **Audit:** ghi client ID, thời điểm, kết quả và request ID; không ghi token thô hoặc secret.
- **Network controls:** giới hạn mạng có thể truy cập endpoint nếu kiến trúc cho phép, nhưng không xem network allowlist là thay thế cho client authentication.

Không dùng một credential introspection chung cho toàn bộ hệ thống nếu có thể cấp credential riêng theo resource server. Khi một API bị compromise, credential riêng giúp giới hạn phạm vi và thu hồi mà không ảnh hưởng mọi dịch vụ.

## 6. Luồng introspection giữa resource server và AS

Một luồng điển hình:

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token
    RS->>RS: Kiểm tra định dạng và chính sách đầu vào
    RS->>AS: POST /introspect + token, resource-server authentication
    AS->>AS: Xác minh resource server và trạng thái token
    AS-->>RS: JSON response (active, scope, aud, exp...)
    RS->>RS: Kiểm tra active, audience, scope và quyền nghiệp vụ
    RS-->>C: API response hoặc 401/403
```

Resource server thường gọi introspection qua backend-to-backend channel. Client gọi API không được quyền tự yêu cầu introspection thay cho resource server và không được quyết định kết quả introspection bằng dữ liệu gửi kèm.

### Phân biệt 401 và 403

- Trả `401 Unauthorized` khi token thiếu, không hợp lệ, hết hạn, bị thu hồi hoặc không thể được xác minh theo chính sách xác thực.
- Trả `403 Forbidden` khi token hợp lệ nhưng không có scope/quyền hoặc không đáp ứng chính sách truy cập tài nguyên.

Việc chọn mã lỗi cần nhất quán với hợp đồng API và không làm lộ thông tin nhạy cảm. Một số hệ thống dùng response chung để tránh tiết lộ tài nguyên có tồn tại hay không.

## 7. Introspection so với xác minh JWT cục bộ

Hai cách tiếp cận có ưu điểm và chi phí khác nhau:

| Tiêu chí | Introspection | JWT local validation |
| --- | --- | --- |
| Kiểm tra trạng thái | Hỏi AS về trạng thái hiện tại tại thời điểm introspection. | Thường kiểm tra chữ ký và claim cục bộ; không tự biết trạng thái thu hồi mới nhất. |
| Độ trễ request | Có thêm network round trip nếu không dùng cache. | Thường thấp hơn vì không cần gọi AS mỗi request. |
| Phụ thuộc AS | Phụ thuộc endpoint introspection và mạng, trừ khi dùng cache có kiểm soát. | Phụ thuộc tải/cập nhật JWKS định kỳ; có thể xác minh khi AS tạm thời gián đoạn nếu đã có khóa. |
| Token opaque | Phù hợp vì AS có thể tra cứu trạng thái mà client không cần giải mã token. | Không thể xác minh cục bộ nếu token không có cấu trúc/chữ ký mà resource server hiểu. |
| Thu hồi sớm | Có thể phản ánh nhanh nếu AS cập nhật trạng thái và cache không quá dài. | Token có thể được chấp nhận đến `exp`, trừ khi có denylist hoặc kiểm tra trạng thái bổ sung. |
| Khả năng mở rộng | Tạo tải lên AS; cần cache, scale và rate limit. | Tải xác minh phân tán ở resource server; cần quản lý khóa và thuật toán đúng. |

Không có lựa chọn đúng cho mọi hệ thống. Một số kiến trúc dùng JWT local validation cho request thông thường và introspection cho API nhạy cảm hoặc token thuộc loại opaque. Cách kết hợp phải rõ ràng, nhất quán và không tạo đường fallback cho phép token không hợp lệ vượt qua kiểm tra.

### Khi nào nên chọn introspection?

Introspection đáng cân nhắc khi:

- Token opaque là yêu cầu của AS.
- Tổ chức cần trạng thái token tập trung và khả năng phản ánh thu hồi sớm.
- Tài nguyên có rủi ro cao và chấp nhận chi phí kiểm tra trạng thái trực tuyến.
- Quyền hoặc trạng thái user/client thay đổi thường xuyên.
- Nhiều API cần cùng một quyết định trạng thái từ AS.

JWT local validation phù hợp khi cần hiệu năng và khả năng hoạt động độc lập, access token có TTL ngắn và tổ chức chấp nhận cửa sổ thu hồi tương ứng. Nếu cần thu hồi sớm với JWT, có thể bổ sung introspection, denylist, session version hoặc một cơ chế cập nhật trạng thái khác.

## 8. Cache kết quả introspection

Gọi AS cho mọi API request có thể tạo độ trễ và tải lớn. Resource server có thể cache kết quả introspection, nhưng cache làm chậm khả năng nhận biết token bị thu hồi.

Thời gian cache cần cân bằng:

- TTL ngắn hơn giúp cập nhật trạng thái thu hồi nhanh hơn nhưng tăng số request đến AS.
- TTL dài hơn giảm tải và độ trễ nhưng có thể tiếp tục chấp nhận token sau khi AS đã thu hồi.
- Cache không được sống lâu hơn thời hạn còn lại của token.
- Kết quả `active: false` có thể cache ngắn để giảm việc lặp lại tra cứu token không hợp lệ, nhưng cần xem xét nguy cơ từ chối nhầm khi trạng thái thay đổi theo cách nhà cung cấp hỗ trợ.
- Cache key cần ràng buộc với issuer, resource server và token fingerprint an toàn; không ghi token thô vào cache key log hoặc metric.

Ví dụ, nếu API yêu cầu thời gian thu hồi tối đa khoảng 30 giây, cache positive result cần có TTL và cơ chế invalidation phù hợp để đáp ứng mục tiêu đó. Con số cụ thể phải dựa trên yêu cầu nghiệp vụ, không áp dụng mặc định cho mọi hệ thống.

### Không cache response quá thời hạn token

Nếu response introspection có `exp`, TTL cache không được kéo dài quá thời điểm token hết hạn. Resource server cũng cần xét `nbf` nếu có. Khi thời gian hệ thống không đồng bộ, dùng clock synchronization và clock skew có giới hạn; không kéo dài token vô thời hạn để bù sai lệch đồng hồ.

Nếu AS có cơ chế push event hoặc back-channel thông báo thu hồi, cache có thể được invalidated sớm. Tuy nhiên, chỉ dựa vào event khi cơ chế đó có xác thực nguồn, xử lý retry, thứ tự sự kiện và khả năng phục hồi đã được thiết kế.

## 9. Xử lý lỗi và tình huống AS không khả dụng

Introspection là lời gọi mạng nên có thể timeout, lỗi TLS, lỗi xác thực resource server, HTTP 5xx hoặc response sai định dạng. Cần phân biệt token inactive với việc không thể kiểm tra token.

| Tình huống | Xử lý đề xuất |
| --- | --- |
| `active: false` | Từ chối token; yêu cầu client lấy credential hợp lệ theo flow phù hợp. |
| Response thiếu `active` hoặc sai kiểu dữ liệu | Coi response không hợp lệ và từ chối request; ghi nhận lỗi vận hành. |
| HTTP 401/403 từ introspection endpoint | Kiểm tra credential/authorization của resource server; không diễn giải thành token người dùng hợp lệ. |
| Timeout hoặc AS 5xx | Áp dụng chính sách fail closed hoặc dùng cache còn hiệu lực trong giới hạn rủi ro đã phê duyệt. |
| TLS/certificate validation lỗi | Không bỏ qua kiểm tra TLS; dừng introspection và báo lỗi. |
| Response issuer/audience không phù hợp | Từ chối response/token theo hợp đồng tin cậy. |
| Cache hết hạn khi AS mất kết nối | Không kéo dài cache vô hạn; quyết định theo mức nhạy cảm và mục tiêu sẵn sàng đã định nghĩa. |

Với API tài chính, dữ liệu sức khỏe hoặc thao tác quản trị, fail closed thường phù hợp hơn: nếu không thể xác minh trạng thái token, không thực hiện hành động nhạy cảm. Với nội dung ít rủi ro, tổ chức có thể cho phép dùng cache gần nhất trong một cửa sổ rất ngắn nếu đã đánh giá tác động và có giới hạn rõ ràng. Không có quy tắc fail-open chung an toàn cho mọi loại tài nguyên.

Không được khi introspection lỗi thì tự động bỏ qua xác minh và chấp nhận token. Đây là lỗi fail-open có thể biến sự cố AS thành đường vượt qua authorization.

## 10. Hiệu năng và khả năng mở rộng

Introspection thêm một network hop và có thể trở thành nút thắt nếu mọi API request đều gọi AS. Cần đo lường latency, tỉ lệ cache hit, lỗi endpoint và tải theo resource server.

Các biện pháp vận hành:

- Dùng connection pooling và timeout hợp lý.
- Giới hạn retry; dùng exponential backoff và jitter cho lỗi tạm thời, tránh retry đồng loạt.
- Dùng circuit breaker để ngăn AS quá tải do một resource server tiếp tục gửi request khi endpoint lỗi.
- Cache kết quả với TTL theo yêu cầu thu hồi.
- Scale introspection endpoint theo số lượng resource server và request rate.
- Dùng rate limit theo resource server/client và theo token fingerprint.
- Tách metric cho `active=false`, lỗi xác thực resource server, timeout, HTTP 5xx và response không hợp lệ.
- Tránh ghi token thô trong trace, metric label hoặc exception.

Nếu một API gateway thực hiện introspection thay cho nhiều backend, cần bảo đảm gateway không chỉ xác minh token một lần rồi chuyển thông tin quyền không đáng tin cậy qua header do client có thể giả mạo. Header nội bộ phải được gateway ghi đè, kết nối giữa gateway và backend phải được xác thực, và backend cần chỉ tin nguồn đã xác thực.

## 11. Bảo vệ dữ liệu và tránh rò rỉ token

Introspection request chứa chính access token cần kiểm tra. Vì vậy, endpoint, proxy, tracing và hệ thống quan sát phải được cấu hình để không làm lộ token.

- Gửi token trong body POST theo giao thức; không đưa vào URL.
- Dùng TLS và xác minh chứng thư AS.
- Không ghi request body hoặc Authorization header vào log.
- Không đưa token vào exception message, metric label, distributed trace hoặc crash dump.
- Giới hạn response claim ở mức tối thiểu cần thiết.
- Mã hóa cache nếu cache lưu thông tin nhạy cảm và giới hạn người có thể truy cập.
- Xóa cache entry khi logout/revocation event đến hoặc khi credential bị thu hồi theo cơ chế được hỗ trợ.
- Không trả response introspection thô cho client API cuối; chỉ trả kết quả nghiệp vụ cần thiết.

Nếu cần liên kết log giữa các request, dùng request ID hoặc fingerprint token được tạo bằng cơ chế an toàn và không thể đảo ngược thực tế; không dùng token nguyên bản làm correlation ID.

## 12. Ví dụ: API đơn hàng kiểm tra opaque access token

Một ứng dụng web nhận access token opaque từ AS để gọi Orders API. API không thể giải mã token nên dùng introspection.

1. Client gửi `GET /orders/123` với access token trong header Authorization qua TLS.
2. Orders API gửi token đến introspection endpoint bằng POST, đồng thời xác thực chính resource server.
3. AS kiểm tra token có được phát hành, còn hạn, chưa bị thu hồi và phù hợp với policy introspection hay không.
4. AS trả `active: true`, audience `https://orders.api.example` và scope `orders.read`.
5. Orders API xác minh audience khớp, scope đủ và người dùng có quyền xem đơn hàng `123` thuộc tenant của họ.
6. Nếu mọi điều kiện đạt, API trả dữ liệu; nếu token inactive thì trả 401; nếu token active nhưng thiếu quyền đọc đơn hàng thì trả 403 theo hợp đồng API.
7. Người dùng thu hồi grant tại OP. Lần introspection tiếp theo sau khi trạng thái được cập nhật trả `active: false`; API từ chối token.

Nếu Orders API cache kết quả `active: true` trong 60 giây, token có thể tiếp tục được chấp nhận trong phần thời gian cache còn hiệu lực. Vì vậy, TTL cần được chọn dựa trên mục tiêu thu hồi và mức rủi ro của dữ liệu đơn hàng.

## 13. Checklist triển khai introspection

- [ ] Chọn introspection vì có yêu cầu opaque token, trạng thái thu hồi tập trung hoặc policy cần kiểm tra trực tuyến.
- [ ] Lấy introspection endpoint từ metadata/cấu hình AS đã được tin cậy.
- [ ] Xác thực resource server khi gọi endpoint; cấp credential riêng theo dịch vụ khi phù hợp.
- [ ] Gửi token bằng POST qua TLS; không đưa token vào URL.
- [ ] Không ghi token hoặc credential introspection vào log, trace, metric hay exception.
- [ ] Kiểm tra response có `active` boolean hợp lệ.
- [ ] Khi active, tiếp tục kiểm tra issuer, audience, thời hạn, token type, scope và quyền nghiệp vụ.
- [ ] Không coi `active: true` là quyết định cho phép mọi API operation.
- [ ] Cache với TTL không vượt thời hạn token và đáp ứng mục tiêu thu hồi.
- [ ] Có chính sách rõ cho timeout, AS 5xx, lỗi TLS và cache hết hạn; không fail-open tùy tiện.
- [ ] Giới hạn rate, retry, connection và response claim để bảo vệ AS.
- [ ] Có metric/audit để theo dõi trạng thái token và tình trạng endpoint mà không lộ credential.
- [ ] Kiểm thử thu hồi token, lỗi mạng, response sai định dạng, token sai audience và scope thiếu.

Token introspection giúp resource server hỏi AS về trạng thái hiện tại của access token, đặc biệt hữu ích với opaque token hoặc kiến trúc cần thu hồi tập trung. Để sử dụng an toàn, endpoint phải được bảo vệ, response phải được xác minh và diễn giải đúng, cache phải phản ánh mục tiêu thu hồi, và resource server vẫn phải kiểm tra audience, scope cùng quyền nghiệp vụ trước khi trả dữ liệu.
