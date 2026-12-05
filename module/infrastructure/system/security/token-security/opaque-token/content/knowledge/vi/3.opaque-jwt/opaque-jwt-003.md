# Opaque và JWT: Khác nhau về trạng thái

> **Chương:** Opaque và JWT  
> **Chủ đề:** Khác nhau về trạng thái  
> **Phạm vi:** Cách OAuth 2.0 access token được xác minh, thời điểm thay đổi trạng thái được ghi nhận, và hệ quả khi token bị thu hồi, hết hạn hoặc hệ thống xác thực gặp sự cố.

## 1. Trạng thái của token thực sự là gì?

Trong hệ thống OAuth 2.0, **access token** được client trình cho **Resource Server (RS)** để truy cập API. **Authorization Server (AS)** chịu trách nhiệm cấp token và quản lý thông tin cấp quyền. Khi nói một thiết kế token là *stateful* hoặc *stateless*, trước hết phải hỏi: **bên xác minh cần tra cứu trạng thái thay đổi được ở đâu để quyết định cho phép request?**

Có ít nhất ba lớp trạng thái khác nhau:

| Lớp trạng thái | Ví dụ | Có thể thay đổi sau khi token được cấp? |
| --- | --- | --- |
| **Trạng thái token/grant** | Token bị thu hồi; grant bị vô hiệu hóa; tài khoản bị chặn theo chính sách AS | Có |
| **Dữ kiện được đóng gói khi cấp token** | `sub`, `aud`, `scope`, `exp`, thời điểm cấp | Không đổi đối với chính giá trị token đã phát hành |
| **Trạng thái nghiệp vụ tại RS** | Người dùng còn là thành viên dự án không? Đơn hàng có thuộc tenant này không? | Có |

Điểm quyết định không nằm ở việc chuỗi token có dễ đọc hay không. **Opaque access token** thường là một chuỗi khó đoán, được dùng làm *reference* đến trạng thái do AS quản lý. **JWT access token** là token có cấu trúc chứa claim được bảo vệ bằng chữ ký (thường là JWS), nhờ đó RS có thể kiểm tra chữ ký và claim ngay tại chỗ nếu tin cậy khóa của AS.

Từ đó phát sinh hai kiểu phổ biến:

- **Opaque reference + introspection:** RS gọi AS để hỏi trạng thái hiện tại của token, nhận metadata như `active`, `scope`, `aud`, `exp` rồi tự quyết định phân quyền. Việc xác minh thường **phụ thuộc trạng thái từ xa**.
- **JWT tự xác minh:** RS kiểm tra chữ ký, issuer, audience, thời gian và scope từ JWT cùng khóa/metadata tin cậy đã có. Việc xác minh token trên mỗi request có thể **không cần gọi AS**.

Tuy nhiên, đây là **kiểu triển khai thường gặp**, không phải định nghĩa cứng của token. JWT cũng có thể được introspect hoặc kiểm qua denylist; opaque token có thể được xác minh bằng cơ chế khác nếu thiết kế có giao ước tin cậy phù hợp. **“JWT = stateless, opaque = stateful” là cách nói tắt dễ gây hiểu nhầm.**

## 2. Opaque reference token: trạng thái tập trung tại Authorization Server

Xét một API quản lý đơn hàng. AS cấp access token cho ứng dụng `storefront`. Giá trị client cầm chỉ là một handle bí mật:

```text
access_token = 5iP3xV...q7dM    (minh họa; không có claim đọc trực tiếp)
```

AS quản lý bản ghi hoặc ánh xạ tương đương với các thuộc tính: `client_id`, chủ thể, scope, audience, thời điểm hết hạn, trạng thái thu hồi và ràng buộc khác nếu có. RS không được suy luận quyền từ các ký tự trong handle.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant AS as Authorization Server
    participant S as Token State Store
    C->>RS: GET /orders + opaque access token
    RS->>AS: POST /introspect (RS đã xác thực)
    AS->>S: Tra cứu token và trạng thái
    S-->>AS: Scope, audience, expiry, revoked
    AS-->>RS: active: true + metadata được phép
    RS->>RS: Kiểm aud, scope, quyền trên đơn hàng
    RS-->>C: 200 hoặc lỗi truy cập
```

### Tại sao gọi là stateful?

Với mô hình reference token, **kết quả xác minh phụ thuộc vào trạng thái có thể được sửa sau khi phát hành**. AS có thể đặt token thành revoked, cập nhật tình trạng grant hoặc áp dụng chính sách tài khoản. Lần tra cứu kế tiếp có thể trả `active: false`, mặc dù client vẫn gửi chính chuỗi token cũ.

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), introspection là HTTP POST đã được bảo vệ, trong đó RS gửi token để AS trả về thông tin như sau:

```json
{
  "active": true,
  "client_id": "storefront",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Khi token không hoạt động, AS thường trả:

```json
{"active": false}
```

Trong RFC 7662, `active` là trường bắt buộc; các trường khác phụ thuộc AS. **HTTP 200 của introspection không có nghĩa token hợp lệ**: RS phải đọc `active` và tiếp tục kiểm tra đúng audience, scope, thời hạn cũng như chính sách nghiệp vụ. Bản thân RFC không yêu cầu mọi AS nhất thiết lưu token trong SQL; AS có thể dùng kho phân tán, cache hoặc một cấu trúc tra cứu phù hợp khác.

### “Tập trung” có nghĩa thu hồi tức thì?

Không hẳn. Nếu mỗi request thật sự hỏi AS và AS truy xuất trạng thái mới nhất, việc thu hồi thường có thể được nhìn thấy ở lần kiểm tra tiếp theo. Nhưng nếu RS **cache** phản hồi introspection, thông tin `active: true` có thể vẫn được dùng cho đến khi cache hết hạn hoặc được vô hiệu hóa.

Ví dụ:

```text
12:00:00  RS introspect token -> active=true; cache 30 giây
12:00:07  AS đánh dấu token revoked
12:00:08  RS dùng cache cũ -> vẫn có thể chấp nhận token
12:00:30  Cache hết hạn -> introspect lại -> active=false
```

Khoảng trễ này là kết quả thiết kế cache, không phải AS không hỗ trợ thu hồi.

## 3. JWT access token: dữ kiện phát hành được đóng gói trong token

Một JWT access token thường chứa các claim có thể kiểm chứng bằng chữ ký của AS:

```json
{
  "iss": "https://auth.example.com",
  "sub": "user-42",
  "aud": "https://api.example.com/orders",
  "scope": "orders:read",
  "iat": 1893492000,
  "nbf": 1893492000,
  "exp": 1893495600,
  "jti": "2e2c..."
}
```

Payload phía trên chỉ minh họa, **không phải toàn bộ JWT**. Trong JWT có chữ ký, claim được bảo vệ tính toàn vẹn nhưng thông thường **không được mã hóa**; người sở hữu JWT vẫn có thể đọc payload. RS không nên coi JWT là nơi lưu dữ liệu bí mật nếu không có cơ chế bảo vệ riêng.

RS cần xác minh **chữ ký hợp lệ**, thuật toán được cấu hình cho issuer, khóa phù hợp, `iss` tin cậy, `aud` dành cho chính API, `exp`/`nbf`, loại token cùng những claim bắt buộc theo hợp đồng (ví dụ [RFC 9068](https://www.rfc-editor.org/rfc/rfc9068.html)). Sau đó RS kiểm tra scope và quyền nghiệp vụ. Thư viện JWT phải áp dụng cấu hình tin cậy: không để token tự quyết định thuật toán/khóa hoặc URL lấy khóa từ dữ liệu không đáng tin.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant RS as Orders Resource Server
    participant K as Trusted key cache
    C->>RS: GET /orders + signed JWT access token
    RS->>K: Lấy khóa issuer phù hợp (đã cache)
    K-->>RS: Public key tin cậy
    RS->>RS: Kiểm chữ ký, iss, aud, exp, scope
    RS->>RS: Kiểm quyền trên đơn hàng
    RS-->>C: 200 hoặc lỗi truy cập
```

Trong ví dụ này, mỗi request **không cần truy vấn trạng thái token tại AS**. RS có thể quyết định JWT hợp lệ dựa trên token, khóa công khai tin cậy và thời gian hiện tại.

**Hệ quả của xác minh stateless:** AS không thể chỉ cập nhật một bản ghi `revoked=true` rồi kỳ vọng tất cả RS tự biết token đã bị thu hồi. Nếu RS chỉ kiểm chữ ký và `exp`, token có chữ ký hợp lệ thường vẫn được chấp nhận đến khi hết hạn, trừ khi có cơ chế bổ sung cập nhật quyết định của RS.

> **Stateless chỉ mô tả một phần đường xác minh request.** AS vẫn có thể lưu người dùng, grant, refresh token, khóa ký, lịch sử đăng nhập và phiên; RS vẫn có thể phải đọc database để phân quyền nghiệp vụ. Không có nghĩa “toàn bộ hệ thống không có trạng thái”.

## 4. So sánh trực tiếp hai cách kiểm tra trạng thái

| Câu hỏi | Opaque reference + introspection | JWT xác minh cục bộ |
| --- | --- | --- |
| Thông tin cấp quyền ở đâu? | AS giữ metadata/trạng thái, RS nhận qua tra cứu. | Các claim cơ bản được chốt vào token lúc phát hành. |
| RS lấy trạng thái hiệu lực thế nào? | Gọi AS hoặc dùng cache introspection còn hợp lệ. | Kiểm chữ ký, khóa, thời gian và claim; không nhất thiết hỏi AS. |
| AS thu hồi trước hạn có được RS biết ngay? | Lần introspection mới có thể thấy; cache có thể làm trễ. | Không, nếu RS chỉ dùng xác minh stateless; cần thêm denylist, introspection, thông báo thu hồi hoặc chính sách khác. |
| Thay đổi scope sau phát hành? | AS có thể thay đổi trạng thái/metadata tùy hợp đồng và chính sách. | Scope trong JWT cũ không đổi; phải có token mới hoặc lớp kiểm tra trạng thái bổ sung. |
| Khi AS/đường mạng gặp sự cố? | Request chưa có cache hợp lệ thường không xác minh được. | Request vẫn có thể xác minh nếu đã có khóa tin cậy và dữ kiện cần thiết. |
| Khi token hết hạn? | AS trả `active: false`; RS cũng có thể kiểm `exp` nếu có. | RS tự kiểm `exp`/thời gian, không cần AS. |
| Độ trễ mỗi request | Có thể tốn round trip đến AS; cache giảm chi phí. | Thường kiểm chữ ký cục bộ; cache khóa giúp giảm phụ thuộc mạng. |
| Chi phí vận hành | AS/introspection, token state store, caching và dự phòng. | Quản lý khóa/JWKS, vòng đời JWT, ràng buộc claim và chiến lược thu hồi. |
| Lộ metadata trong chuỗi token | Reference token không cần tiết lộ claim khi nhìn vào chuỗi. | Payload JWT có chữ ký thường đọc được dù không sửa được. |
| Quyền truy cập đối tượng nghiệp vụ | RS vẫn phải kiểm tra quyền hiện tại. | RS vẫn phải kiểm tra quyền hiện tại. |

Không nên suy ra kiểu nào “an toàn tuyệt đối” chỉ từ cách lưu trạng thái. Hai hệ thống có thể cùng đạt mục tiêu bảo mật nếu ràng buộc scope/audience, thời gian hiệu lực, thu hồi và xử lý lỗi hợp lý.

## 5. Thu hồi token làm thay đổi điều gì?

Xét một access token được cấp lúc 09:00, hết hạn lúc 09:30. Lúc 09:05, quản trị viên khóa tài khoản hoặc người dùng đăng xuất. Hệ thống cần quyết định token còn hợp lệ ở thời điểm nào.

### Trường hợp A: opaque reference introspection trên mỗi request

```text
09:00  Token được cấp, active=true, exp=09:30
09:05  AS thu hồi access token, active=false
09:06  RS introspect lại -> active=false -> từ chối
```

Khả năng nhận biết thay đổi nằm ở **lần truy vấn trạng thái mới**. Nếu AS dùng kho dữ liệu phân tán, còn phải tính độ trễ sao chép hoặc nhất quán dữ liệu; nếu RS dùng cache, phải tính thêm TTL của cache.

### Trường hợp B: JWT chỉ xác minh chữ ký

```text
09:00  JWT được ký, exp=09:30
09:05  AS vô hiệu hóa phiên hoặc refresh token
09:06  RS vẫn thấy chữ ký hợp lệ, aud đúng, exp chưa tới
09:30  JWT hết hạn -> RS từ chối
```

Việc AS vô hiệu hóa **refresh token** sẽ ngăn hoặc hạn chế cấp access token mới tùy chính sách, nhưng **không tự động sửa JWT access token đã ký**. Các JWT cũ chỉ bị từ chối trước `exp` khi RS có cơ chế biết về quyết định thu hồi.

### Trường hợp C: JWT có thêm denylist hoặc introspection

```text
09:00  JWT được ký, jti=abc123
09:05  AS phát sự kiện thu hồi jti=abc123
09:06  RS nhận sự kiện / tra denylist -> từ chối JWT cũ
```

Cách này khôi phục khả năng thu hồi, nhưng RS đã bổ sung **trạng thái** vào đường xác minh. JWT vẫn là JWT; điều thay đổi là **chiến lược xác thực**, không phải định dạng.

### Thời gian phơi nhiễm sau thu hồi

Một mô hình gần đúng để đánh giá thời gian hệ thống có thể vẫn chấp nhận token bị thu hồi:

```text
Opaque + cache:
  Cửa sổ trạng thái cũ <= TTL cache còn lại
  cộng độ trễ cập nhật/lan truyền của AS nếu có.

JWT chỉ kiểm tại chỗ:
  Cửa sổ trạng thái cũ <= thời gian sống còn lại của JWT
  (giả định không có cơ chế thu hồi khác).

JWT + denylist/phát sự kiện:
  Cửa sổ trạng thái cũ phụ thuộc độ trễ cập nhật denylist,
  thời hạn cache kết quả và tình trạng hệ thống phân phối.
```

Đây là **ước lượng kiến trúc**, không phải cam kết tuyệt đối: đồng hồ lệch, thời gian thực thi, cache phân tán, lỗi dữ liệu và chính sách grace period có thể làm cửa sổ khác đi. Khi có yêu cầu pháp lý hoặc an ninh về “thu hồi trong N giây”, phải kiểm thử thực nghiệm với lỗi mạng, cache và các vùng triển khai.

## 6. Phân biệt trạng thái token với trạng thái người dùng và nghiệp vụ

Một vấn đề quan trọng là **“token còn active” không đồng nghĩa “chủ thể được thực hiện mọi thao tác”**.

Ví dụ nhân viên `user-42` đang có token với scope `orders:read` và audience `Orders API`. Trong lúc token còn hạn:

1. Quản trị viên gỡ nhân viên khỏi nhóm `finance`.
2. Nhân viên chuyển sang tenant khác.
3. Một đơn hàng chuyển quyền sở hữu sang người khác.

Nếu JWT chỉ chứa role, tenant hoặc scope tại thời điểm cấp, những claim đó có thể **cũ** cho đến khi JWT hết hạn hoặc RS kiểm tra trạng thái mới. Opaque introspection cũng không tự bảo đảm dữ liệu cập nhật đúng nếu AS giữ bản sao quyền cũ, hoặc nếu RS cache phản hồi đã cũ.

Có thể tách hai quyết định:

```text
1. Token authentication:
   Token có hợp lệ, đúng issuer/audience, chưa hết hạn,
   và đáp ứng ràng buộc của AS không?

2. Resource authorization:
   Chủ thể có quyền trên đối tượng cụ thể ngay lúc này không?
   (owner, tenant, ACL, role/relationship mới nhất...)
```

Một hệ thống dùng JWT stateless để xác thực **vẫn có thể stateful về phân quyền** vì RS đọc ACL từ database mỗi lần cần. Ngược lại, dù opaque token được introspect trên mỗi request, RS vẫn phải kiểm tra tenant hoặc quyền tài nguyên. Không nên nhét toàn bộ quyền đối tượng biến đổi liên tục vào JWT sống lâu rồi xem chúng là chân lý cố định.

## 7. Cache quyết định độ mới của trạng thái

Cache là điểm gặp nhau giữa hiệu suất và độ mới. Nó có thể tồn tại ở nhiều lớp:

| Cache | Mục đích | Rủi ro khi dữ liệu cũ |
| --- | --- | --- |
| **Introspection result ở RS** | Giảm HTTP round trip tới AS với opaque token hoặc JWT được introspect. | Dùng `active: true`, scope hoặc audience cũ sau khi thu hồi/chỉnh quyền. |
| **Token state/replica trong AS** | Giảm truy vấn lưu trữ, mở rộng khả năng phục vụ introspection. | AS phản hồi trạng thái chưa kịp đồng bộ. |
| **JWKS/public key ở RS** | Xác minh chữ ký JWT cục bộ mà không gọi AS thường xuyên. | Không nhận khóa mới/khóa đã rút; có thể từ chối JWT mới hoặc vẫn tin khóa cần loại bỏ. |
| **ACL/quyền nghiệp vụ** | Giảm tải database của RS. | Quyền đối tượng hoặc tenant đã thay đổi nhưng RS vẫn cho phép. |
| **Denylist hoặc trạng thái phiên** | Hỗ trợ thu hồi JWT trước khi hết hạn. | Sự kiện thu hồi chưa đến, hoặc bản sao denylist chậm cập nhật. |

### Chọn TTL cho introspection

Với phản hồi `active: true`, TTL cache cần bị giới hạn bởi thời gian hiệu lực còn lại của token. Một lựa chọn minh họa:

```text
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Trong đó `exp`, `now` dùng cùng đơn vị giây. `safety_margin` hỗ trợ tránh chấp nhận dữ liệu sát thời điểm hết hạn. Không dùng cache quá `exp` để biến token hết hạn thành token còn hoạt động; RS vẫn phải kiểm tra hạn ngay cả khi cache hit.

TTL càng ngắn thường càng gần trạng thái mới, nhưng tăng lưu lượng tới AS. TTL dài có thể làm giảm độ trễ mỗi request, nhưng phải chấp nhận cửa sổ thu hồi chậm hơn hoặc triển khai **invalidation** đáng tin cậy.

### Cache khóa ký JWT khác cache hiệu lực token

JWKS giúp RS biết **khóa công khai nào có thể dùng để kiểm chữ ký**, nhưng **không phải danh sách JWT còn active**. Khi AS thu hồi riêng một token, việc RS có JWKS mới cũng không tự báo token nào bị thu hồi. Ngược lại, bỏ một khóa khỏi tập khóa tin cậy có thể ảnh hưởng hàng loạt JWT do khóa đó ký, phụ thuộc việc các RS cập nhật khóa và chính sách luân chuyển.

Để tránh ngừng dịch vụ khi xoay khóa, AS thường cần **giai đoạn chồng lấp**: công bố khóa mới đủ sớm, tiếp tục cho phép RS xác minh các token cũ trong thời gian thích hợp, rồi mới rút khóa theo kế hoạch. Trong sự cố lộ private key, có thể phải rút khóa khẩn cấp và chấp nhận tác động rộng; chính sách thông thường và ứng phó sự cố cần được phân biệt.

## 8. Khả năng chịu lỗi: khi thành phần xác minh gặp sự cố

Hãy so sánh tác động khi AS hoặc mạng đến AS không hoạt động:

### Với opaque token cần introspection

Nếu RS chưa có thông tin introspection còn hiệu lực, nó không đủ bằng chứng để cho request đi qua. Hành vi phù hợp thường là **fail closed**: từ chối việc cấp quyền chưa xác minh được, có thể trả HTTP `503 Service Unavailable` để phân biệt sự cố xác thực nội bộ với token khách hàng không hợp lệ.

Một chính sách dùng cache trong lúc AS lỗi chỉ nên dùng **cache còn hiệu lực theo TTL và hạn token đã định** cho các request phù hợp mức độ rủi ro. Không tự kéo dài TTL vô hạn, không suy diễn `active: true` từ token nhìn có vẻ hợp lệ. Đối với endpoint chuyển tiền hoặc thay đổi quyền, chính sách có thể yêu cầu introspection mới và từ chối khi không kiểm tra được.

Các biện pháp giảm phụ thuộc gồm triển khai AS/token store có dự phòng, timeout hữu hạn, connection pooling, circuit breaker, retry có giới hạn, cân bằng tải, cache ngắn và giám sát thời gian đáp ứng.

### Với JWT được kiểm cục bộ

RS có thể tiếp tục xác minh JWT khi AS tạm ngừng, **nếu RS đã có khóa công khai tin cậy và token đáp ứng chính sách**. Đây là lợi thế quan trọng cho API lưu lượng cao hoặc hệ thống nhiều vùng.

Dù vậy, JWT không đồng nghĩa “hoạt động được dù mọi thứ hỏng”: một token dùng `kid` mới mà RS chưa tải được khóa sẽ không xác minh được; yêu cầu lấy dữ liệu ACL, trạng thái tenant hoặc denylist vẫn phụ thuộc các dịch vụ tương ứng. Nếu không có khóa phù hợp, RS phải từ chối token thay vì bỏ qua chữ ký.

| Sự cố | Opaque + introspection | JWT xác minh cục bộ |
| --- | --- | --- |
| AS không truy cập được | Cache hợp lệ có thể cứu một số request; request chưa kiểm tra được phải fail closed. | Có thể tiếp tục nếu khóa/claim và dữ liệu phân quyền đã sẵn sàng. |
| AS đổi trạng thái thu hồi khi mạng đứt | RS có nguy cơ dùng cache cũ cho đến TTL hết; nếu không còn cache thì từ chối. | RS không thấy thu hồi nếu không có kênh trạng thái bổ sung. |
| JWT dùng `kid` lạ | Không áp dụng nếu chỉ tra cứu opaque handle. | Phải tải khóa từ nguồn tin cậy; nếu không được, không chấp nhận. |
| Cơ sở dữ liệu phân quyền nghiệp vụ lỗi | RS có thể không đủ điều kiện cho phép dù token active. | RS có thể không đủ điều kiện cho phép dù JWT hợp chữ ký. |

## 9. Các kiểu kết hợp: định dạng token không khóa chặt mô hình trạng thái

Một kiến trúc thực tế có thể dùng nhiều cơ chế:

**JWT + introspection.** RS nhận JWT nhưng vẫn introspect trên mỗi request hoặc các thao tác nhạy cảm. Kết quả có thể phản ánh thu hồi tập trung. Đổi lại, đường xác minh lại phụ thuộc AS giống một hệ thống stateful.

**JWT + denylist `jti`.** RS xác minh chữ ký và claim, sau đó kiểm `jti` trên denylist hiện tại. Giải pháp này cần đặt thời hạn lưu denylist ít nhất đến lúc JWT hết hạn (với điều kiện chính sách đồng hồ và cache phù hợp), đồng bộ giữa RS và tính đến lỗi truy vấn.

**JWT ngắn hạn + refresh token có trạng thái.** Access token chỉ sống vài phút, RS tự xác minh. AS lưu và quản lý refresh token/refresh grant để từ chối cấp access token mới sau khi thu hồi. Quyết định này **giới hạn** thời gian tồn tại của access token cũ nhưng không thu hồi tức thì chính token đó.

**Opaque + introspection cache.** Token vẫn là reference handle, nhưng RS tránh gọi AS trên mỗi request. Hệ thống có trạng thái tập trung tại AS, song quyết định trong một khoảng TTL có thể dựa vào bản sao tạm thời tại RS.

**Gateway xác minh rồi chuyển thông tin cho API nội bộ.** Gateway có thể introspect opaque hoặc xác minh JWT. Các API phía sau cần chỉ tin metadata do gateway chuyển qua kênh được bảo vệ; phải loại bỏ header danh tính do client tự gửi và dùng xác thực nội bộ đáng tin cậy.

```mermaid
flowchart TD
    A[RS nhận access token] --> B{Dạng xác minh được cấu hình?}
    B -->|Introspection| C[AS trả trạng thái token]
    B -->|JWT tại chỗ| D[Kiểm chữ ký và claim]
    C --> E{Active và đúng aud, scope, hạn?}
    D --> F{Cần kiểm thu hồi động?}
    F -->|Có| G[Tra trạng thái hoặc denylist]
    F -->|Không| H[Tiếp tục theo claim đã ký]
    G --> E
    H --> E
    E -->|Không| I[Từ chối]
    E -->|Có| J[Kiểm quyền nghiệp vụ hiện tại]
    J -->|Cho phép| K[Xử lý request]
    J -->|Từ chối| I
```

Lưu ý: đây là sơ đồ **chính sách minh họa**. Khi triển khai thật, từng nhánh phải có đủ kiểm tra issuer, audience, token type, thời gian, thuật toán/khóa, ràng buộc sender-constrained nếu có và đường lỗi rõ ràng. Không thể xác định an toàn chỉ dựa trên việc token “trông giống JWT” hay “trông ngẫu nhiên”.

## 10. Thiết kế theo yêu cầu nghiệp vụ

Giả sử một nền tảng có ba API:

- **Catalog API:** đọc danh mục công khai hoặc dữ liệu ít nhạy cảm, lưu lượng rất cao.
- **Orders API:** truy cập đơn hàng của từng khách, cần xác minh owner/tenant.
- **Payments API:** tạo thanh toán, hoàn tiền và tác vụ rủi ro cao, cần giới hạn thời gian thu hồi.

Một hướng thiết kế có thể là:

| API / tiêu chí | Hướng xác minh cân nhắc | Điều kiện bắt buộc |
| --- | --- | --- |
| Catalog API cần độ trễ rất thấp và độc lập AS | JWT access token sống ngắn, xác minh chữ ký cục bộ | Đúng issuer/audience/scope, khóa tin cậy, expiry ngắn và chính sách token rõ ràng. |
| Orders API cần quản lý phiên, quyền owner thường thay đổi | Opaque introspection có cache TTL ngắn **hoặc** JWT + kiểm ACL hiện tại | Kiểm đúng audience/scope; xác minh owner/tenant ở RS trên từng tài nguyên. |
| Payments API cần thu hồi nhanh và tính nhạy cảm cao | Opaque introspection gần thời gian thực **hoặc** JWT + trạng thái thu hồi mạnh | Giới hạn cửa sổ cache/replica, fail closed và kiểm quyền nghiệp vụ bổ sung. |

Đây không phải bảng áp đặt “API nào bắt buộc dùng loại token nào”. Việc lựa chọn phải dựa vào các thông số đo được: lưu lượng cực đại, thời gian thu hồi tối đa chấp nhận, độ trễ p95/p99, SLA của AS, đồng bộ đa vùng, mật độ thao tác nhạy cảm và khả năng vận hành cache/denylist.

Một cách viết yêu cầu thiết kế cụ thể hơn câu “token phải thu hồi được ngay” là:

> “Sau khi hệ thống ghi nhận lệnh thu hồi quyền, các request chuyển tiền đến mọi RS phải bị từ chối trong vòng 10 giây ở điều kiện vận hành đã xác định; trong thời gian không thể xác minh trạng thái, không được cho phép chuyển tiền.”

Từ yêu cầu đó, nhóm triển khai mới chọn TTL, invalidation, phương án consistency và kiểm thử lỗi. Một JWT 5 phút với xác minh stateless thuần túy không đáp ứng yêu cầu 10 giây; một opaque token cache 60 giây và không có invalidation cũng không đáp ứng. **Điều cần chọn là mô hình quan sát trạng thái phù hợp yêu cầu**, sau đó mới chọn định dạng token.

## 11. Tự kiểm tra hiểu biết

**Tình huống 1.** AS thu hồi opaque token lúc 14:10. RS đã cache `active: true` lúc 14:09:50 với TTL 30 giây. Không có cơ chế xóa cache. Đến 14:10:05, RS có thể còn chấp nhận token không?

**Trả lời:** Có, nếu dữ liệu cache vẫn hợp lệ theo chính sách RS và các kiểm tra khác vẫn qua. Lần cache này hết hạn khoảng 14:10:20, nên việc thu hồi không nhất thiết được nhìn thấy ở 14:10:05.

**Tình huống 2.** JWT của người dùng hết hạn sau 20 phút. Admin gỡ role của người dùng sau 2 phút. RS chỉ kiểm chữ ký và role trong JWT. Hệ quả?

**Trả lời:** RS có thể tiếp tục chấp nhận role cũ đến khi JWT hết hạn. Cần kiểm trạng thái role hiện tại, áp dụng denylist/introspection, event invalidation hoặc giảm thời hạn token tùy mục tiêu thu hồi.

**Tình huống 3.** AS tạm ngừng 30 giây. Một RS kiểm JWT tại chỗ bằng khóa đã cache, một RS khác introspect opaque token trên từng request. API nào có thể tiếp tục phục vụ?

**Trả lời:** RS dùng JWT có thể tiếp tục xác minh token cũ hợp lệ nếu không cần gọi dịch vụ đang lỗi khác. RS dùng opaque không có cache introspection hợp lệ phải từ chối những request chưa xác minh được. Cả hai vẫn cần kiểm phân quyền tài nguyên.

**Tình huống 4.** RS introspect JWT và nhận `active: false` nhưng chữ ký, `aud`, `exp` đều hợp lệ. Cho phép hay từ chối?

**Trả lời:** Từ chối theo chính sách yêu cầu introspection: phản hồi `active: false` nghĩa AS không coi token đang hoạt động. Chữ ký hợp lệ không thể vượt qua quyết định thu hồi của bước trạng thái bắt buộc.

**Tình huống 5.** Người dùng giữ opaque token nhưng Orders API nhận `active: true` và `aud` chỉ có Payments API. Có được đọc đơn hàng không?

**Trả lời:** Không. Trạng thái active không thay thế kiểm tra audience, scope và quyền tài nguyên.

## 12. Những hiểu nhầm cần tránh

- **“JWT luôn stateless.”** JWT là định dạng; hệ thống có thể kiểm tra denylist, phiên hoặc introspection, vì vậy xác minh vẫn stateful.
- **“Opaque luôn gọi AS mỗi request.”** Nhiều hệ thống cache phản hồi introspection, hoặc AS/RS có cơ chế tra cứu khác theo thiết kế.
- **“Opaque có thể thu hồi tức thì ở mọi nơi.”** Cache và dữ liệu phân tán có thể trì hoãn áp dụng lệnh thu hồi.
- **“JWT hết hạn là đủ để bảo vệ thay đổi quyền.”** Token sống dài có thể mang claim cũ; các quyền nhạy cảm hoặc thay đổi nhanh cần trạng thái mới.
- **“JWT không phải lưu gì ở server.”** AS vẫn có thể cần quản lý grant, refresh token, khóa, người dùng; RS vẫn cần quyền nghiệp vụ.
- **“Introspection báo active là request được phép.”** RS còn phải kiểm audience, scope, thời hạn, ràng buộc token và quyền trên tài nguyên.
- **“AS lỗi thì cứ cho qua.”** Nếu thiếu bằng chứng cần thiết để xác minh, phải áp dụng chính sách fail closed, kể cả khi có cache/hạ tầng dự phòng.

## 13. Tài liệu đối chiếu

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): khái niệm access token và nhiệm vụ của AS/RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): trạng thái `active`, metadata, yêu cầu bảo vệ endpoint và lưu ý cache.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): cơ chế và phạm vi thu hồi access/refresh token.
- [RFC 7519 — JSON Web Token](https://www.rfc-editor.org/rfc/rfc7519.html): định dạng JWT và các registered claim.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html): lưu ý thiết kế và cấu hình xác minh JWT.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): profile claim, loại token và kiểm tra JWT access token.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): ràng buộc access token với tài nguyên dự kiến.

**Điều cần nhớ:** Khi so sánh opaque và JWT về trạng thái, hãy hỏi **RS lấy quyết định hiệu lực từ trạng thái hiện tại của AS hay từ claim đã được ký tại thời điểm phát hành?** Câu trả lời này dự báo độ trễ thu hồi, phụ thuộc mạng, chiến lược cache và khả năng chịu lỗi; định dạng token chỉ là một phần trong quyết định thiết kế.
