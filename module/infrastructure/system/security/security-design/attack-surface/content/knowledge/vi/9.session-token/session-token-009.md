# Token introspection: kiểm tra trạng thái và quyền hiệu lực của token

**Token introspection** là cơ chế để một hệ thống đang bảo vệ tài nguyên hỏi nhà cung cấp ủy quyền xem một token có còn hợp lệ và được phép sử dụng trong ngữ cảnh hiện tại hay không. Trong OAuth 2.0, cơ chế này được mô tả trong RFC 7662. Một resource server gửi token đến introspection endpoint của authorization server; endpoint trả về thông tin trạng thái, trong đó trường `active` cho biết token có được xem là đang hoạt động theo chính sách của authorization server hay không.

Introspection thường được dùng với opaque access token, vì resource server không thể tự đọc nội dung token. Nó cũng có thể được dùng với một số loại token khác nếu authorization server hỗ trợ. Với JWT access token, resource server có thể xác minh chữ ký và các claim tại chỗ, hoặc kết hợp xác minh cục bộ với introspection tùy yêu cầu về thu hồi, độ trễ và kiến trúc. Không phải mọi JWT đều cần introspection.

Trong quản lý bề mặt tấn công, introspection endpoint là một giao diện đặc quyền giữa resource server và authorization server. Nó nhận thông tin xác thực có giá trị cao, tiết lộ trạng thái token và có thể trở thành điểm nghẽn hoặc điểm bị lạm dụng nếu không được giới hạn. Kiểm kê cần ghi nhận ai được gọi endpoint, token nào được kiểm tra, dữ liệu nào được trả về, cách cache kết quả, cách xử lý khi endpoint không sẵn sàng và cách bảo vệ log.

## 1. Token introspection giải quyết vấn đề gì?

Access token thường được cấp cho client để truy cập một API hoặc tài nguyên. Resource server cần biết token có hợp lệ, còn hạn, đúng issuer, đúng audience và có quyền phù hợp với thao tác hay không. Với opaque token, giá trị token thường không mang cấu trúc claim có thể giải mã tại resource server. Vì vậy, resource server cần hỏi authorization server hoặc một dịch vụ tin cậy để biết trạng thái token.

Introspection cho phép authorization server áp dụng quyết định tập trung. Nó có thể đánh giá token dựa trên thời hạn, trạng thái thu hồi, client, grant, session, chính sách hoặc các điều kiện nội bộ khác. Resource server nhận kết quả để quyết định có tiếp tục xử lý request hay không.

Introspection giúp:

- Kiểm tra token có còn hoạt động theo trạng thái mà authorization server công bố.
- Hỗ trợ thu hồi tập trung mà không phải chờ token tự hết hạn trong mọi trường hợp.
- Lấy các thuộc tính cần thiết như subject, client, scope, audience và thời hạn.
- Giảm nhu cầu để resource server hiểu định dạng hoặc cơ chế nội bộ của token opaque.
- Áp dụng quyết định nhất quán cho nhiều API khi các API dùng chung authorization server.
- Tạo điểm quan sát để phát hiện token bất thường, client lạ hoặc hành vi gọi introspection không bình thường.

Introspection không thay thế toàn bộ bước authorization. `active: true` chỉ cho biết authorization server xem token là đang hoạt động; resource server vẫn phải kiểm tra token có dành cho API này, có scope hoặc quyền phù hợp, có đúng tenant và có đáp ứng chính sách nghiệp vụ hay không.

## 2. Các thành phần trong luồng introspection

Một luồng cơ bản có ba vai trò:

- **Client:** ứng dụng hoặc workload nhận access token và gửi request đến API.
- **Authorization server:** cấp token và cung cấp introspection endpoint.
- **Resource server:** API hoặc dịch vụ bảo vệ tài nguyên, xác minh token trước khi xử lý request.

Resource server thường xác thực chính nó với introspection endpoint bằng thông tin xác thực của client được đăng ký, ví dụ HTTP Basic authentication hoặc phương thức khác được authorization server hỗ trợ. Token đang được kiểm tra được gửi trong request theo định dạng mà endpoint yêu cầu. Kênh kết nối cần được bảo vệ bằng TLS.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as Resource server
    participant A as Authorization server
    C->>R: API request + access token
    R->>A: POST introspection (token)
    Note over R,A: TLS và xác thực resource server
    A->>A: Kiểm tra trạng thái và chính sách token
    A-->>R: active + claims được phép công bố
    R->>R: Kiểm tra audience, scope và quyền nghiệp vụ
    alt Token hợp lệ và đủ quyền
        R-->>C: Xử lý API request
    else Token không hợp lệ hoặc thiếu quyền
        R-->>C: 401 hoặc 403 theo ngữ nghĩa
    end
```

Trong thực tế, API gateway hoặc service mesh có thể thực hiện introspection thay cho từng backend. Khi đó cần ghi rõ nơi kiểm tra token, cách chuyển kết quả đáng tin cậy đến backend và cách ngăn client giả mạo header danh tính hoặc scope. Nếu backend vẫn có thể được gọi trực tiếp, phải bảo đảm nó không tin các header do client tự đặt để bỏ qua xác minh.

## 3. RFC 7662 và cấu trúc request/response

RFC 7662 định nghĩa một HTTP endpoint nhận request introspection. Request thường dùng phương thức `POST` với dữ liệu form-encoded, gồm tham số `token` và tùy chọn `token_type_hint`. Resource server phải được xác thực theo chính sách của authorization server. Endpoint có thể hỗ trợ thêm phương thức xác thực client tùy cấu hình.

Ví dụ minh họa request bằng `curl`:

```bash
curl --request POST \
  --user 'resource-server-client:CLIENT_SECRET_FROM_VAULT' \
  --header 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'token=ACCESS_TOKEN_FROM_SECURE_SOURCE' \
  --data-urlencode 'token_type_hint=access_token' \
  https://auth.example.com/oauth2/introspect
```

Đây là ví dụ cấu trúc. Không ghi secret hoặc token thật vào shell history, tài liệu, ticket hay log. Trong môi trường thực tế, lấy thông tin xác thực từ secret manager hoặc cơ chế credential an toàn của runtime; xác minh chứng thư TLS và dùng endpoint chính thức của authorization server.

### 3.1. Trường `active`

Response introspection có trường Boolean `active`. Đây là trường bắt buộc theo RFC 7662. Nếu `active` là `true`, authorization server cho biết token đang hoạt động theo chính sách của nó. Nếu `false`, resource server không được chấp nhận token như một credential đang hoạt động.

`active: false` có thể được trả về khi token không tồn tại, đã hết hạn, bị thu hồi, không được phát hành bởi server đó hoặc không được server công nhận trong ngữ cảnh kiểm tra. Resource server không nên dựa vào response để phân biệt các lý do nhạy cảm nếu authorization server không công bố chúng.

`active: true` không tự động cấp quyền cho mọi API. Resource server phải tiếp tục kiểm tra audience, scope, client, subject, tenant, token type và các điều kiện riêng của tài nguyên.

### 3.2. Các thuộc tính có thể xuất hiện

RFC 7662 cho phép response chứa thêm thông tin token. Tùy authorization server và chính sách công bố, các trường thường gặp gồm:

| Trường | Ý nghĩa thường dùng | Cách resource server nên sử dụng |
|---|---|---|
| `scope` | Các scope được cấp cho token | So sánh với scope cần cho endpoint và thao tác |
| `client_id` | Client được cấp token | Kiểm tra client có được phép dùng API hoặc luồng này không |
| `username` | Tên người dùng liên quan, nếu có | Chỉ dùng khi cần; không coi là định danh ổn định duy nhất |
| `token_type` | Loại token | Xác minh phù hợp với loại credential mà API chấp nhận |
| `exp` | Thời điểm hết hạn dạng Unix timestamp | Không sử dụng token sau thời điểm hết hạn |
| `iat` | Thời điểm token được cấp | Hỗ trợ kiểm tra tuổi token và điều tra |
| `nbf` | Thời điểm token bắt đầu có hiệu lực | Không chấp nhận token trước thời điểm này |
| `sub` | Subject của token | Liên kết với danh tính hoặc chủ thể theo chính sách |
| `aud` | Đối tượng nhận token | Xác nhận token được cấp cho resource server hiện tại |
| `iss` | Issuer của token | Xác nhận nguồn phát hành tin cậy |
| `jti` | Định danh token, nếu được cấp | Hỗ trợ truy vết hoặc đối chiếu thu hồi theo chính sách |
| `cnf` | Thông tin ràng buộc credential trong một số profile | Xác minh sender-constrained token khi áp dụng |

Không phải response nào cũng chứa mọi trường. Inventory cần ghi nhận schema thực tế do authorization server cung cấp và chỉ sử dụng thuộc tính cần thiết. Nếu một trường quan trọng vắng mặt, resource server cần có chính sách rõ ràng: từ chối, dùng nguồn tin cậy khác hoặc áp dụng quy tắc được phê duyệt. Không tự suy diễn giá trị thiếu.

### 3.3. Ví dụ response

```json
{
  "active": true,
  "scope": "orders.read orders.write",
  "client_id": "orders-web-client",
  "token_type": "Bearer",
  "exp": 1795860000,
  "iat": 1795856400,
  "sub": "user-4821",
  "aud": ["orders-api"],
  "iss": "https://auth.example.com/"
}
```

Các giá trị trên chỉ minh họa. Resource server cần kiểm tra `aud` có bao gồm API hiện tại, `scope` có đủ cho method, thời hạn còn hiệu lực và `iss` nằm trong danh sách nguồn tin cậy. Nếu API yêu cầu token gắn với một client hoặc tenant cụ thể, cần xác minh thêm `client_id`, subject và thuộc tính tương ứng.

## 4. Phân biệt introspection, JWT validation và token revocation

Các cơ chế này có liên quan nhưng không thay thế nhau hoàn toàn:

| Cơ chế | Mục đích | Đặc điểm |
|---|---|---|
| Token introspection | Hỏi authorization server về trạng thái và thuộc tính token | Có request mạng đến endpoint tin cậy; hỗ trợ opaque token và trạng thái tập trung |
| JWT validation | Resource server tự xác minh chữ ký và claim của JWT | Có thể xử lý cục bộ, nhưng trạng thái thu hồi có thể khó cập nhật tức thời nếu không có cơ chế bổ sung |
| Token revocation | Yêu cầu authorization server thu hồi token hoặc grant theo cơ chế hỗ trợ | Thay đổi trạng thái phía phát hành; resource server cần biết hoặc kiểm tra trạng thái mới |
| Session termination | Kết thúc phiên đăng nhập hoặc phiên ứng dụng | Có thể ảnh hưởng nhiều token/session tùy kiến trúc và chính sách |

Với JWT, xác minh chữ ký là điều kiện cần nhưng chưa đủ. Resource server vẫn cần kiểm tra issuer, audience, thời hạn, thuật toán được phép, loại token và quyền. Nếu yêu cầu phát hiện thu hồi nhanh, có thể kết hợp danh sách thu hồi, introspection, sự kiện cập nhật hoặc thời hạn token ngắn.

Với opaque token, introspection là cách phổ biến để resource server biết trạng thái token. Tuy nhiên, resource server cần thiết kế cache và hành vi khi authorization server không sẵn sàng. Việc gọi introspection cho từng request có thể tăng độ trễ và tải; cache quá lâu lại làm chậm khả năng phản ánh thu hồi.

## 5. Xác thực resource server với introspection endpoint

Introspection endpoint tiết lộ thông tin về token nên không được để bất kỳ client Internet nào tùy ý truy vấn. Authorization server cần xác thực resource server và giới hạn quyền truy vấn theo đăng ký, phạm vi hoặc chính sách.

Các biện pháp cần xem xét:

- Cấp credential riêng cho từng resource server hoặc workload; tránh dùng chung secret giữa nhiều API.
- Ưu tiên cơ chế xác thực client mạnh được nền tảng hỗ trợ, như private-key JWT hoặc mutual TLS khi phù hợp.
- Lưu secret và private key trong hệ thống quản lý bí mật; không hard-code hoặc ghi log.
- Giới hạn resource server được gọi introspection và loại token mà nó được phép kiểm tra.
- Dùng TLS, xác minh hostname và chứng thư của authorization server.
- Xoay vòng và thu hồi credential; có quy trình xử lý khi credential bị lộ.
- Giới hạn mạng hoặc private connectivity khi kiến trúc hỗ trợ, nhưng vẫn yêu cầu xác thực ở lớp ứng dụng.
- Áp dụng rate limit và giám sát theo client để ngăn lạm dụng hoặc dò trạng thái token.
- Tránh trả thông tin chi tiết cho caller không được xác thực.

Không gửi token của người dùng đến một introspection endpoint chỉ dựa trên URL nhận từ request hoặc cấu hình không được xác minh. Resource server phải dùng endpoint tin cậy gắn với issuer đã cấu hình.

## 6. Kiểm tra kết quả introspection trước khi cho phép truy cập

Sau khi nhận response, resource server cần áp dụng một chuỗi kiểm tra nhất quán. Không nên chỉ kiểm tra `active` rồi cho phép mọi thao tác.

### 6.1. Kiểm tra trạng thái và thời gian

- Response có định dạng hợp lệ và đến từ endpoint tin cậy không?
- `active` có phải Boolean và có giá trị `true` không?
- Token có còn trong thời hạn `exp` không?
- Nếu có `nbf`, thời điểm hiện tại đã đạt điều kiện chưa?
- Có chính sách giới hạn tuổi token hoặc thời gian lệch đồng hồ không?

### 6.2. Kiểm tra issuer, audience và loại token

`iss` cần khớp issuer tin cậy; `aud` cần bao gồm resource server hoặc API đang xử lý. Không chấp nhận token chỉ vì nó hoạt động ở một API khác. Xác minh `token_type` hoặc profile token phù hợp, tránh dùng ID token như access token. ID token được thiết kế để client xác nhận thông tin đăng nhập; nó không tự động là credential để gọi API.

### 6.3. Kiểm tra scope, client và subject

Scope phải đáp ứng quyền tối thiểu cho endpoint và method. Một token có `orders.read` không nên được dùng cho thao tác ghi. Nếu API dùng quyền theo đối tượng hoặc tenant, cần xác minh subject được phép truy cập đúng tài nguyên; scope rộng không thay thế kiểm tra quyền theo từng bản ghi.

`client_id` có thể được dùng để giới hạn loại client được phép gọi API. `sub` cần được diễn giải theo issuer và loại grant; không giả định mọi subject đều là người dùng con người. Với client credentials, subject có thể đại diện cho client hoặc principal khác tùy authorization server.

### 6.4. Kiểm tra sender constraint khi áp dụng

Bearer token có thể được sử dụng bởi bất kỳ bên nào sở hữu token. Với token được ràng buộc vào client hoặc khóa, resource server cần xác minh bằng chứng tương ứng, ví dụ mTLS certificate binding hoặc DPoP proof theo profile được triển khai. Không coi trường `cnf` xuất hiện trong response là đủ nếu chưa kiểm tra bằng chứng từ request và quy tắc của profile.

## 7. Cache introspection và cân bằng độ trễ với thu hồi

Gọi authorization server ở mọi request giúp nhận trạng thái mới nhất theo thời điểm truy vấn, nhưng làm tăng độ trễ, tải và phụ thuộc mạng. Cache response có thể giảm chi phí, nhưng tạo khoảng thời gian mà resource server tiếp tục chấp nhận token sau khi token bị thu hồi.

Khi thiết kế cache, cần xác định:

- **TTL tối đa:** thời gian cache không được vượt quá thời gian còn lại của token và giới hạn do chính sách bảo mật đặt ra.
- **Loại token:** token có quyền cao hoặc thao tác nhạy cảm có thể cần TTL ngắn hơn hoặc introspection thường xuyên hơn.
- **Kết quả inactive:** có thể cache ngắn để giảm truy vấn lặp, nhưng cần cân nhắc trường hợp token vừa được cấp hoặc trạng thái thay đổi.
- **Invalidation:** có cơ chế xóa cache khi nhận sự kiện thu hồi hoặc thay đổi trạng thái nếu nền tảng hỗ trợ.
- **Key cache:** không lưu token thô làm key dễ quan sát; dùng digest an toàn và giới hạn nơi lưu.
- **Phạm vi cache:** không chia sẻ kết quả giữa issuer, audience, tenant hoặc resource server khác nhau nếu chính sách khác nhau.
- **Bảo vệ dữ liệu:** cache cần giới hạn quyền truy cập, thời gian lưu và không ghi token/claims nhạy cảm ra log.

TTL cần được tính theo thời điểm hết hạn. Ví dụ, nếu token chỉ còn 20 giây, cache không thể giữ kết quả active thêm 60 giây. Cần xử lý clock skew có giới hạn và không để giá trị cache kéo dài vượt `exp`.

### 7.1. Cache theo mức độ rủi ro

Một API đọc nội dung ít nhạy cảm có thể chấp nhận cache ngắn theo chính sách chung. API quản trị, thay đổi quyền, thanh toán hoặc xuất dữ liệu hàng loạt thường cần kiểm tra trạng thái gần thời gian thực hơn. Quyết định cần dựa trên tác động nếu token bị thu hồi nhưng vẫn được chấp nhận trong thời gian cache.

### 7.2. Thu hồi và tính nhất quán

Nếu authorization server hỗ trợ sự kiện thu hồi hoặc kênh thông báo, resource server có thể dùng chúng để vô hiệu hóa cache sớm. Tuy nhiên, cần xác minh tính xác thực, thứ tự, khả năng mất sự kiện và cơ chế reconciliation. Nếu sự kiện bị mất, cache có thể giữ trạng thái cũ cho đến khi TTL hết hạn.

Không tuyên bố thu hồi tức thời nếu hệ thống còn cache hoặc có resource server chưa nhận cập nhật. Hãy ghi rõ giới hạn thời gian thu hồi thực tế trong kiến trúc và SLA.

## 8. Xử lý lỗi khi introspection endpoint không sẵn sàng

Authorization server có thể không truy cập được do mạng, DNS, TLS, timeout, rate limit, sự cố dịch vụ hoặc credential của resource server hết hạn. Cách resource server xử lý lỗi ảnh hưởng trực tiếp đến tính bảo mật và khả dụng.

| Tình huống | Hành vi cần xem xét |
|---|---|
| Token inactive | Từ chối request theo chính sách xác thực; không coi là lỗi tạm thời |
| Introspection trả response sai định dạng | Không chấp nhận token dựa trên dữ liệu không xác minh được; ghi nhận lỗi vận hành |
| Timeout hoặc kết nối thất bại | Áp dụng chính sách fail-closed hoặc cơ chế dự phòng đã được phê duyệt |
| HTTP `429` | Tôn trọng giới hạn, backoff và tránh retry dồn dập |
| HTTP `5xx` | Retry có giới hạn nếu an toàn; theo dõi availability và circuit breaker |
| Credential resource server không hợp lệ | Cảnh báo vận hành, không thử credential tùy tiện hoặc fallback bỏ xác thực |
| Cache active còn hiệu lực | Chỉ dùng nếu chính sách cho phép và TTL chưa hết, token chưa hết hạn |

Với fail-closed, resource server từ chối hoặc tạm ngừng xử lý khi không thể xác minh token. Cách này bảo vệ quyền nhưng có thể làm gián đoạn dịch vụ. Fail-open có thể duy trì khả dụng nhưng có nguy cơ chấp nhận token đã bị thu hồi hoặc không hợp lệ. Không nên dùng fail-open chung cho mọi API; nếu có ngoại lệ, cần giới hạn endpoint, thời gian, loại token và người phê duyệt.

Retry phải có giới hạn, exponential backoff và jitter phù hợp. Không retry vô hạn hoặc làm tăng tải lên authorization server khi đang có sự cố. Circuit breaker có thể ngăn hệ thống tiếp tục gọi một endpoint đang lỗi; khi mở circuit, hành vi với request mới phải tuân theo chính sách đã định.

## 9. Bảo vệ dữ liệu, log và quyền riêng tư

Token là credential có thể cho phép truy cập tài nguyên. Không ghi token thô vào log, trace, metric label, ticket, URL hoặc thông báo lỗi. Response introspection có thể chứa subject, username, scope, audience và dữ liệu định danh; chỉ thu thập trường cần thiết và bảo vệ tương tự dữ liệu bảo mật khác.

Log vận hành có thể ghi nhận:

- Resource server/client ID thực hiện truy vấn.
- Issuer hoặc tenant đã cấu hình.
- Kết quả active/inactive và loại lỗi ở mức cần thiết.
- Request ID, latency, status HTTP và thời điểm.
- Loại token hoặc scope đã được chuẩn hóa nếu cần điều tra.
- Kết quả kiểm tra audience/authorization mà không lưu token hoặc payload đầy đủ.

Nếu cần liên kết các lần kiểm tra cùng một token, dùng fingerprint hoặc digest được thiết kế phù hợp, không dùng token thô. Cần đánh giá khả năng suy ra token từ digest, quyền truy cập log, thời hạn lưu giữ và nguy cơ liên kết dữ liệu giữa các hệ thống.

Authorization server cũng cần giới hạn response theo resource server được xác thực. Không trả mọi claim hoặc thông tin hồ sơ nếu API chỉ cần biết trạng thái, scope và audience. Nguyên tắc tối thiểu dữ liệu giúp giảm hậu quả nếu log hoặc resource server bị xâm phạm.

## 10. Introspection endpoint như một tài sản cần bảo vệ

Introspection endpoint có thể bị lạm dụng để dò trạng thái token, gây tải hoặc lấy thông tin claim. Do đó, endpoint cần được quản lý như API nhạy cảm.

Các kiểm soát nên có:

- Chỉ chấp nhận request từ resource server được đăng ký và xác thực.
- Xác minh token được gửi theo đúng định dạng và giới hạn kích thước request.
- Áp dụng rate limit theo resource server, client và nguồn truy cập.
- Không trả chi tiết lý do token inactive cho caller nếu không cần thiết.
- Giới hạn claim trả về theo quyền và mục đích của resource server.
- Bảo vệ credential introspection và hỗ trợ xoay vòng.
- Dùng TLS và quản lý chứng thư, hostname, endpoint discovery đáng tin cậy.
- Ghi audit cho thay đổi cấu hình, client registration và chính sách endpoint.
- Giám sát số lượng token được kiểm tra, tỷ lệ inactive, lỗi xác thực và nguồn gọi bất thường.
- Có kế hoạch mở rộng, cache và phục hồi để endpoint không trở thành điểm nghẽn.

Nếu nhiều resource server dùng chung một credential, việc thu hồi hoặc điều tra trở nên khó hơn. Nên tách credential theo workload hoặc miền tin cậy khi khả thi và giới hạn quyền theo nhu cầu.

## 11. Kiểm kê và đánh giá rủi ro

Mỗi luồng introspection nên có bản ghi riêng. Nếu một resource server dùng nhiều authorization server hoặc nhiều issuer, ghi nhận từng endpoint và chính sách riêng.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Introspection ID, endpoint URL, issuer | Đây là endpoint của authorization server nào? |
| Caller | Resource server ID, client registration, workload identity | Ai được phép truy vấn? |
| Token | Token type, issuer, audience, profile | Loại token nào được introspect? |
| Giao thức | HTTP method, content type, TLS, client authentication | Request được bảo vệ ra sao? |
| Response | Active, claim được trả về, schema/version | Resource server nhận thông tin nào? |
| Authorization | Audience, scope, subject, client, tenant checks | Kết quả được dùng để cho phép hành động nào? |
| Cache | TTL, key strategy, invalidation, cache scope | Thu hồi có thể bị trễ bao lâu? |
| Availability | Timeout, retry, circuit breaker, fail policy | Điều gì xảy ra khi endpoint lỗi? |
| Logging | Redaction, request ID, retention, access control | Có thể điều tra mà không lộ credential không? |
| Ownership | Owner team, security contact, operator | Ai xử lý thay đổi và sự cố? |
| Lifecycle | Active, deprecated, last review, credential rotation | Endpoint và credential còn cần thiết không? |

Các phát hiện thường cần ưu tiên gồm:

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Introspection endpoint không yêu cầu xác thực resource server | Người ngoài có thể dò trạng thái hoặc thuộc tính token | Bắt buộc client authentication và giới hạn caller |
| Nhiều API dùng chung một credential mạnh | Một lần lộ credential ảnh hưởng nhiều resource server | Tách credential và thu hẹp quyền |
| Chỉ kiểm tra `active` | Token hợp lệ ở issuer khác hoặc API khác có thể bị dùng sai ngữ cảnh | Kiểm tra issuer, audience, scope, token type và quyền nghiệp vụ |
| Cache active quá lâu | Token bị thu hồi vẫn được chấp nhận | Giới hạn TTL theo exp và mức rủi ro; hỗ trợ invalidation |
| Fail-open không giới hạn | Token không thể xác minh vẫn có thể được chấp nhận | Xác định fail policy theo endpoint và loại thao tác |
| Token hoặc response đầy đủ được ghi log | Credential và dữ liệu định danh bị lộ | Redact, giảm thiểu dữ liệu và rà soát log hiện có |
| Không giám sát lỗi hoặc độ trễ introspection | Sự cố xác thực kéo dài mà không được phát hiện | Theo dõi availability, latency và tỷ lệ lỗi |
| Resource server tin header do client tự gửi | Có thể bỏ qua kiểm tra token ở backend | Xác thực tại trusted edge và bảo vệ đường backend |
| Endpoint discovery hoặc issuer không được xác minh | Token có thể bị gửi đến endpoint giả mạo | Gắn endpoint với issuer cấu hình tin cậy và xác minh TLS |

Đánh giá mức độ ưu tiên theo quyền của token, mức nhạy cảm của API, số resource server phụ thuộc, độ dài cache, khả năng fail-open và mức dữ liệu introspection tiết lộ.

## 12. Ví dụ bản ghi token introspection

Ví dụ dưới đây mô tả một resource server kiểm tra opaque access token trước khi cho phép đọc đơn hàng. Các giá trị chỉ minh họa cấu trúc inventory.

```yaml
token_introspection:
  id: INTROSPECT-ORDERS-001
  authorization_server:
    issuer: https://auth.example.com/
    endpoint: https://auth.example.com/oauth2/introspect
    protocol: oauth2-rfc7662
  resource_server:
    id: orders-api
    owner_team: commerce-platform
    client_authentication: private-key-jwt
    credential_storage: managed-secrets-vault
  token_policy:
    accepted_type: access-token
    token_format: opaque
    expected_audience: orders-api
    required_scopes:
      - orders.read
  response_validation:
    active_required: true
    issuer_validation: required
    audience_validation: required
    expiry_validation: required
    scope_validation: method-specific
    token_type_validation: required
  cache:
    enabled: true
    max_ttl: policy-defined
    never_exceed_token_expiry: true
    invalidation: revocation-event-when-supported
  availability:
    timeout: policy-defined
    retry: bounded-backoff
    circuit_breaker: enabled
    failure_policy: fail-closed-for-sensitive-actions
  logging:
    token_value: prohibited
    response_claims: minimum-required
    request_correlation: enabled
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
    credential_rotation: scheduled
```

Khi xác minh bản ghi, cần kiểm tra endpoint đúng issuer, credential chỉ thuộc orders-api, audience thực tế khớp API, scope được kiểm tra theo method và cache không vượt thời hạn token. Cần thử cả trường hợp token inactive, response thiếu claim bắt buộc, authorization server timeout và credential resource server hết hạn trong môi trường kiểm thử.

## 13. Kiểm thử có phạm vi

Kiểm thử introspection có thể tác động đến xác thực của nhiều API. Trước khi thực hiện, xác nhận authorization server, resource server, issuer, loại token, tenant, môi trường, giới hạn request và người phê duyệt. Ưu tiên môi trường staging, token thử nghiệm và client registration dành riêng cho kiểm thử.

Các bước xác minh phù hợp gồm:

1. Đối chiếu endpoint với issuer và metadata cấu hình tin cậy.
2. Kiểm tra resource server được xác thực trước khi gọi introspection.
3. Dùng token thử nghiệm hợp lệ, hết hạn, bị thu hồi và không đúng audience để xác minh kết quả.
4. Xác minh `active: true` chưa đủ nếu scope hoặc audience không phù hợp.
5. Kiểm tra response thiếu claim, sai kiểu dữ liệu hoặc không đúng schema được xử lý an toàn.
6. Kiểm tra cache TTL, giới hạn theo `exp` và khả năng invalidation sau thu hồi.
7. Mô phỏng timeout, `429`, `5xx` và credential lỗi trong môi trường thử nghiệm.
8. Xác minh fail policy không tự động chấp nhận token khi không thể kiểm tra.
9. Kiểm tra log, trace và metric không chứa token hoặc secret.
10. Xác nhận các API backend không tin header danh tính do client bên ngoài tự đặt.

Không dùng token của người dùng thật hoặc token production để thử nghiệm. Không gửi token đến endpoint không được xác minh và không tạo lượng lớn request làm ảnh hưởng authorization server. Nếu cần kiểm tra thu hồi production, phải dùng token thử nghiệm, phạm vi hẹp và quy trình được phê duyệt.

## 14. Checklist token introspection

- [ ] Đã xác định issuer, introspection endpoint và resource server được phép gọi.
- [ ] Resource server được xác thực bằng credential riêng và được bảo vệ bằng TLS.
- [ ] Credential được lưu an toàn, xoay vòng và thu hồi theo quy trình.
- [ ] Loại token và định dạng token được ghi nhận rõ.
- [ ] Response `active` được kiểm tra như điều kiện cần, không phải điều kiện đủ.
- [ ] Issuer, audience, expiry, token type, scope, client và subject được xác minh theo nhu cầu.
- [ ] Quyền theo tenant, đối tượng và hành động được kiểm tra tại resource server.
- [ ] Claim trả về được giới hạn theo mục đích và quyền của resource server.
- [ ] Cache TTL không vượt thời gian hết hạn token và giới hạn rủi ro.
- [ ] Có chính sách invalidation hoặc reconciliation khi token bị thu hồi.
- [ ] Timeout, retry, circuit breaker và fail-open/fail-closed được xác định.
- [ ] Introspection endpoint có rate limit và giám sát caller bất thường.
- [ ] Token, secret và claim nhạy cảm không bị ghi log ngoài nhu cầu.
- [ ] Gateway và backend có ranh giới tin cậy rõ ràng; header giả mạo bị loại bỏ.
- [ ] Kiểm thử dùng token, client và môi trường được phê duyệt.
- [ ] Thay đổi issuer, endpoint, credential, claim và cache policy được rà soát định kỳ.

## Kết luận

Token introspection cho phép resource server hỏi authorization server về trạng thái và thuộc tính của token, đặc biệt hữu ích với opaque access token và các kiến trúc cần quyết định thu hồi tập trung. Để sử dụng an toàn, cần xác thực resource server, bảo vệ kênh TLS, kiểm tra `active` cùng issuer, audience, thời hạn, scope và quyền nghiệp vụ, đồng thời thiết kế cache theo giới hạn thu hồi. Introspection endpoint cũng cần được kiểm kê như một API nhạy cảm với quyền truy cập, rate limit, logging và giám sát riêng. Khi luồng được xác minh, có owner và được kiểm thử trong phạm vi rõ ràng, tổ chức có thể duy trì quyết định truy cập nhất quán mà vẫn kiểm soát độ trễ, khả dụng và rủi ro lộ token.
