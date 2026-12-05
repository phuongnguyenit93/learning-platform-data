# Thu hồi client trong OAuth 2.0: vô hiệu hóa danh tính ứng dụng và kiểm soát các token đã cấp

**Thu hồi client** (*client revocation*) là cách nói thường dùng trong vận hành hệ thống OAuth 2.0 để chỉ việc **vô hiệu hóa hoặc chấm dứt quyền của một OAuth client đã đăng ký**. Hệ quả mong muốn có thể là ngăn ứng dụng xin token mới, ngăn sử dụng refresh token, thu hồi các access token đã phát hành, hủy grant/consent, hoặc xóa hẳn bản đăng ký client. Tuy nhiên, các hành động đó **không phải một thao tác duy nhất** và **không tự động xảy ra cùng lúc**.

Với **opaque access token**, Authorization Server (AS) thường quản lý trạng thái token tại phía server. Resource Server (RS) kiểm tra bằng **introspection** theo RFC 7662 hoặc kết quả cache còn hạn. Vì vậy, ngay cả khi AS đã vô hiệu hóa client, RS **có thể chưa biết** nếu đang giữ một kết quả introspection cũ báo `active: true`. Thiết kế thu hồi client phải bao quát **nguồn trạng thái, phạm vi ảnh hưởng, thứ tự thao tác và thời gian lan truyền**.

Bài thuộc chương **Revocation** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Mục tiêu là hiểu cơ chế opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh hiệu lực qua introspection, đồng thời quản lý scope, audience, thời hạn, thu hồi, caching và khả năng chịu lỗi khi xử lý một client bị vô hiệu hóa.

> **Điểm cốt lõi:** **RFC 7009 định nghĩa endpoint thu hồi token, không định nghĩa một lệnh chung “revoke client_id” làm mọi thứ tự biến mất.** Vô hiệu client registration, thu hồi client credential, hủy grant, thu hồi refresh token và vô hiệu access token là **các đối tượng/phạm vi khác nhau**. Hệ thống phải chọn rõ chính sách cascade, thực thi tại AS, rồi kiểm chứng RS đã ngừng chấp nhận token theo mức độ rủi ro.

## 1. “Client” trong OAuth 2.0 là ai?

**OAuth client** là ứng dụng hoặc dịch vụ yêu cầu quyền truy cập tài nguyên được bảo vệ. Client có một `client_id` do AS cấp/đăng ký để xác định bản đăng ký. Tùy loại client, nó có thể xác thực bằng secret, khóa ký hoặc chứng chỉ.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **Authorization Server (AS)** | Đăng ký client, xác thực, cấp token, quản lý grant/trạng thái | `https://auth.example.com` |
| **OAuth client** | Xin access token và gọi API | `orders-web`, `inventory-worker` |
| **Resource Server (RS)** | Nhận access token và thực thi quyền trên API | Orders API |
| **Resource owner** | Chủ thể có quyền cấp sự ủy quyền khi grant yêu cầu | Người dùng `user-123` |
| **Client registration** | Hồ sơ client, phương thức auth, grant types, redirect URIs, scopes/resources | Record `client_id=orders-web` |
| **Client credential** | Bằng chứng confidential client dùng để xác thực với AS | Secret, private key JWT, mTLS cert |
| **Authorization grant** | Quyền ủy quyền mà AS quản lý cho client/chủ thể/resource | Grant ID `g-17` |
| **Access token** | Credential client dùng ở RS | Opaque handle `opq_9Lq...` |
| **Refresh token** | Credential client dùng tại token endpoint xin access token mới | `rft_W8x...` |

**`client_id` thông thường không phải bí mật.** Việc biết client ID không chứng minh một bên sở hữu client registration hoặc có quyền thu hồi nó. Các thao tác quản trị/hủy client phải có xác thực, phân quyền, audit và chống lạm dụng riêng.

### Confidential client và public client

- **Confidential client** có khả năng bảo vệ credential, ví dụ web backend hoặc service-to-service. Có thể dùng `client_secret_basic`, `private_key_jwt`, mTLS hoặc phương thức được AS hỗ trợ.
- **Public client** không có secret được bảo vệ đáng tin cậy trong ứng dụng phân phối cho người dùng, ví dụ SPA thuần, ứng dụng mobile. Nó thường dùng authorization code + PKCE.

**Thu hồi client registration áp dụng cho cả hai loại**, nhưng **xoay/vô hiệu client secret chỉ có ý nghĩa khi có secret thực sự**. Public client không thể được “thu hồi an toàn” chỉ bằng cách đổi một secret từng được nhúng trong mã ứng dụng.

## 2. Phân biệt các lớp thu hồi

Để tránh sai phạm vi, trước hết phải nêu chính xác **đối tượng bị vô hiệu**:

| Hành động | Đối tượng trực tiếp | Hệ quả chắc chắn nếu triển khai đúng | Điều **không tự động** được đảm bảo |
|---|---|---|---|
| **Vô hiệu client registration** | Hồ sơ `client_id` | AS có thể từ chối grant/token request mới thuộc client | Mọi access token đã phát hành ngay lập tức invalid |
| **Thu hồi hoặc xoay client secret** | Một credential xác thực client | Request xác thực bằng credential đó thất bại sau khi ngừng chấp nhận | Token đã cấp bằng credential cũ lập tức inactive |
| **Xóa public key/certificate đăng ký** | Phương thức xác thực client dùng khóa/cert | Assertion/cert không còn được chấp nhận theo policy | Token bearer đã cấp tự biến mất |
| **Thu hồi authorization grant/consent** | Sự ủy quyền giữa principal–client–resource | AS không dùng grant đó cho lần cấp mới/refresh nếu policy đã thực thi | Các access token đang sống bị vô hiệu ngay ở mọi RS |
| **Thu hồi refresh token hoặc token family** | Credential làm mới | Không thể dùng refresh token bị thu hồi để lấy token mới | Access token đã phát hành tự inactive, nếu AS chưa triển khai cascade |
| **Thu hồi access token** | Token cụ thể | AS coi token không hoạt động từ khi ghi trạng thái có thẩm quyền | RS đang cache `active:true` biết ngay |
| **Chặn client ở RS theo policy** | Miền truy cập tài nguyên | RS không cho token của client đó dùng tại API được cấu hình | AS chấm dứt phát token hoặc token bị revoke trên AS khác |
| **Xóa client registration** | Bản đăng ký AS | Không còn bản đăng ký theo giao thức/quy trình hỗ trợ | Mọi dữ liệu audit, grant, token, cache được xóa ngay |

### Hai mục tiêu khác nhau

**Mục tiêu A — chặn cấp token mới:** AS từ chối mọi luồng token issuance và refresh mà client không còn quyền thực hiện. Đây thường là biện pháp trực tiếp khi vô hiệu client.

**Mục tiêu B — chặn sử dụng token cũ:** AS phải đánh giá các access token đã cấp là không được dùng nữa, và RS phải nhận được kết luận đó hoặc áp chính sách chặn độc lập. Nếu không có mục tiêu B, một access token còn hạn **vẫn có thể truy cập API** sau khi client bị disable.

Khi gửi yêu cầu vận hành “thu hồi client”, hãy yêu cầu người thực hiện xác định **A, B, hay cả hai**, kèm thời hạn lan truyền và phạm vi tenant/resource.

## 3. Thu hồi client là thuật ngữ nghiệp vụ, không phải một HTTP endpoint OAuth chung

OAuth 2.0 không cung cấp một yêu cầu tiêu chuẩn kiểu:

```http
POST /revoke-client HTTP/1.1
Content-Type: application/json

{"client_id":"orders-web"}
```

Đây **không phải API chuẩn chung**. Một AS có thể có administrative API để disable client, nhưng URL và hành vi phụ thuộc sản phẩm.

Các tiêu chuẩn cần phân biệt:

| Tiêu chuẩn | Đối tượng/phạm vi | Liên quan tới thu hồi client |
|---|---|---|
| **RFC 6749** | OAuth 2.0 framework: client, grant, token endpoint, scope | Nền tảng xác thực client và cấp quyền |
| **RFC 7009** | Token Revocation endpoint | Thu hồi token được chỉ định; cascade phụ thuộc chính sách và token/grant |
| **RFC 7662** | Token Introspection endpoint | RS biết token active/inactive theo trạng thái AS |
| **RFC 7591** | Dynamic Client Registration | Đăng ký client động khi AS hỗ trợ |
| **RFC 7592** | Dynamic Client Registration Management | Quản lý/xóa đăng ký client động khi AS hỗ trợ và cấp quyền |
| **RFC 8705** | mTLS client authentication và certificate-bound access tokens | Xử lý chứng chỉ/khóa xác thực và ràng buộc bên gửi |
| **RFC 9700** | OAuth 2.0 Security Best Current Practice | Các nguyên tắc tăng cường bảo vệ token và luồng ủy quyền |

Không đánh đồng **xóa đăng ký theo RFC 7592**, **thu hồi token theo RFC 7009** và **vô hiệu ứng dụng trong một console quản trị**. Đó là các giao diện và đối tượng khác nhau.

## 4. Tại sao một tổ chức cần thu hồi client?

Một số tình huống điển hình:

| Sự kiện | Mục tiêu xử lý chính | Mức độ ưu tiên |
|---|---|---|
| **Client secret bị lộ** | Ngăn attacker xin token mới, rà soát token/grant đã cấp | Cao, có thể khẩn cấp |
| **Private key hoặc mTLS key bị đánh cắp** | Vô hiệu bằng chứng xác thực cũ, điều tra assertion/token | Cao |
| **Ứng dụng bị chiếm quyền** | Chặn cả token mới và token đã phát hành nếu có nguy cơ sử dụng | Khẩn cấp |
| **Đối tác chấm dứt hợp đồng** | Ngắt client và mọi quyền truy cập tài nguyên của đối tác | Theo offboarding/SLA |
| **Ứng dụng nội bộ ngừng hoạt động** | Dừng grant, credentials, xóa cấu hình sau retention | Theo thay đổi có kế hoạch |
| **Scope/audience đã cấp vượt quyền** | Thu hồi hoặc giảm quyền các token/grant liên quan | Theo rủi ro dữ liệu |
| **Phát hiện misuse hoặc token replay** | Khoanh vùng client/grant/token family, điều tra | Khẩn cấp |
| **Tenant đóng tài khoản** | Chấm dứt các client và grant thuộc tenant đó | Theo chính sách tenant |
| **Xoay credential bình thường** | Thay credential an toàn mà không mất dịch vụ ngoài kế hoạch | Không nhất thiết thu hồi toàn client |

**Không phải mọi sự cố đều cần xóa client registration ngay.** Đôi khi cần `SUSPENDED` để chặn cấp quyền, giữ metadata phục vụ điều tra, sau đó ra quyết định hủy vĩnh viễn. Xóa vật lý quá sớm có thể mất quan hệ client–grant–token cần cho thu hồi có mục tiêu và audit.

## 5. Mô hình vòng đời client

Ứng dụng có thể đặt những trạng thái **nội bộ** sau:

```text
PENDING     = đã tạo đăng ký nhưng chưa được phép vận hành
ACTIVE      = đủ điều kiện dùng grant/token endpoint theo policy
SUSPENDED   = tạm ngừng cấp token và các quyền liên quan theo policy
DISABLED    = ngừng cấp token đến khi quản trị viên phục hồi
DELETED     = bản đăng ký không còn dùng; giữ tombstone/audit nếu cần
```

**Đây không phải enum chuẩn bắt buộc của OAuth.** Các trạng thái cần được hệ thống định nghĩa về quyền, hành vi và việc tiếp tục tin các token đã cấp.

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> ACTIVE: phê duyệt đăng ký
    ACTIVE --> SUSPENDED: phát hiện rủi ro
    SUSPENDED --> ACTIVE: điều tra và cho phép khôi phục
    ACTIVE --> DISABLED: offboarding / quản trị
    SUSPENDED --> DISABLED: quyết định chấm dứt
    DISABLED --> ACTIVE: tái kích hoạt được phê duyệt
    DISABLED --> DELETED: kết thúc retention/quy trình
    DELETED --> [*]
```

### Các quy tắc phải gắn với trạng thái

Ví dụ chính sách chặt:

| Client state | Token issuance mới | Refresh token grant | Access token đã cấp |
|---|---|---|---|
| `ACTIVE` | Có thể cấp nếu mọi điều kiện đạt | Có thể cấp nếu grant và refresh token hợp lệ | Xác minh trạng thái token riêng |
| `PENDING` | Không | Không | Không nên có token cấp từ client chưa active |
| `SUSPENDED` | Không | Không | Từ chối nếu chính sách suspension có hiệu lực trên mọi token |
| `DISABLED` | Không | Không | Từ chối nếu chính sách disable gồm invalidation/cascade |
| `DELETED` | Không | Không | Không chấp nhận token thuộc client cũ theo chính sách |

Tại bảng này, cột cuối **phụ thuộc chính sách**: chỉ gắn `status=DISABLED` vào bảng client **không đủ** nếu introspection implementation chỉ kiểm tra `token.status` và `token.exp`. Hệ thống phải thực sự tham chiếu client state hoặc cập nhật trạng thái những token bị ảnh hưởng.

### Trạng thái bảo mật không được lấy từ client

Không cho client gửi:

```json
{"client_id":"orders-web","state":"ACTIVE"}
```

rồi coi nó đã được tái kích hoạt. Tác vụ enable/disable phải được ủy quyền cho admin/workflow nội bộ với bảo vệ phù hợp, có audit và tránh lạm dụng.

## 6. Thu hồi client registration khác thu hồi client credential

**Client registration** xác định danh tính ứng dụng, grant types và chính sách. **Client credential** chứng minh ứng dụng sở hữu quyền xác thực.

Giả sử client `inventory-worker` có secret `secret-A`. Khi secret bị lộ, AS có thể:

1. Vô hiệu `secret-A`.
2. Cấp `secret-B` qua quy trình rotation an toàn.
3. Giữ client registration `inventory-worker` hoạt động nếu kiểm soát sự cố.
4. Hoặc **suspend toàn client** nếu nguy cơ attacker đã chiếm workload hoặc cấp token trái phép.
5. Rà soát và thu hồi những token/grant có thể bị lợi dụng.

**Đổi secret không tự vô hiệu access token** đã cấp. Secret là credential của **client → AS**, còn access token là credential **client → RS**. Hai luồng cần chính sách riêng.

### Secret rotation bình thường

```text
T0  AS chấp nhận secret-A
T1  AS đăng ký secret-B theo khả năng sản phẩm
T2  Client instances chuyển dần sang secret-B
T3  Xác nhận tất cả instance xác thực thành công
T4  AS vô hiệu secret-A
T5  Theo dõi invalid_client, kết thúc chuyển đổi
```

Một số AS **không cho phép hai secret cùng hoạt động**; khi đó cần kế hoạch khác. Không kéo dài cửa sổ sử dụng secret-A vô hạn.

### Credential compromise

Khi nghi lộ `secret-A`, không nên kéo dài giai đoạn hai secret để giữ availability nếu attacker còn có thể dùng `secret-A` xin token. Có thể cần **disable client tạm thời** hoặc cắt credential cũ ngay, xử lý workload rollout như một phần incident response.

**Không tái kích hoạt client hoặc secret chỉ để giảm lỗi 401/invalid_client mà chưa xác minh nguồn xâm nhập.**

## 7. Các phương thức xác thực confidential client và ý nghĩa thu hồi

| Phương thức | Cần thu hồi/đổi gì? | Rủi ro cần quan tâm |
|---|---|---|
| **`client_secret_basic`** | Shared secret của client và quyền chấp nhận secret tại AS | Secret có thể bị sao chép, mã hóa form URL sai, lộ log |
| **`client_secret_post`** | Secret tương tự | Body token request dễ bị capture nếu logging sai |
| **`client_secret_jwt`** | Khóa bí mật ký assertion, policy xác thực | Assertion có thể bị replay nếu lifetime/claim/ràng buộc yếu |
| **`private_key_jwt`** | Public key/JWKS registration của client, khóa private bị nghi lộ | Chữ ký giả mạo nếu attacker có khóa; quản lý `kid`/`jti` |
| **mTLS** | Trust certificate/registration, private key/certificate | TLS termination, certificate renewal và binding của token |
| **Public client không có secret tin cậy** | Client registration/grants/token state/permission | `client_id` có thể bị công khai/sao chép, không phải bằng chứng sở hữu |

### `private_key_jwt`

Nếu khóa ký client assertion bị lộ, có thể gỡ khóa khỏi tập được AS chấp nhận và phát khóa mới sau khi kiểm soát workload. AS cần từ chối assertion ký bởi khóa cũ theo chính sách. Nhưng access token đã cấp trước đó **không tự mất hiệu lực** nếu không có chính sách token/grant tương ứng.

### mTLS và certificate-bound token

**mTLS client authentication** tại AS và **certificate-bound access token** tại RS là hai lớp khác nhau. Nếu AS không còn tin chứng chỉ client cho các request token mới, một access token bearer đã cấp vẫn có thể còn dùng được nếu không có cascade.

Nếu access token đã được **ràng buộc với chứng chỉ** theo RFC 8705, RS phải kiểm tra binding khi token được sử dụng. Xoay/thu hồi chứng chỉ có thể ảnh hưởng đến token đang sống tùy chính sách PKI, kiểm tra chứng chỉ và cách RS thực thi binding. **Không giả định chỉ việc xóa certificate khỏi client registration sẽ tự khiến mọi RS biết ngay.**

## 8. Thu hồi public client có những giới hạn nào?

Một SPA hoặc mobile app là public client trong những điều kiện phổ biến. Nó thường chỉ có `client_id` và PKCE, **không có client secret bảo mật đáng tin**.

Khi ngừng hỗ trợ một phiên bản ứng dụng hoặc toàn bộ public client:

- AS từ chối authorization request/token request mới của `client_id` bị disable theo policy.
- AS chặn refresh token liên quan và thu hồi grant/token family khi có yêu cầu.
- AS có thể vô hiệu access token đã cấp, hoặc RS có thể chặn `client_id` theo chính sách khẩn cấp.
- Cần cân nhắc các phiên bản ứng dụng đang cài trên thiết bị và thời điểm người dùng nhận bản mới.
- Không dựa vào việc đổi một chuỗi secret nhúng trong app để ngăn attacker đã tải ứng dụng.
- Không chấp nhận yêu cầu tự thu hồi client chỉ vì bên gọi khai báo đúng `client_id`.

**PKCE bảo vệ authorization code flow, không phải cơ chế admin authentication để xóa client registration.**

### Thu hồi một bản cài hay toàn bộ client?

Một mobile app có thể có hàng triệu bản cài dùng **cùng client ID**. Disable toàn client sẽ làm tất cả người dùng bị ảnh hưởng. Nếu chỉ một thiết bị bị mất, giải pháp thường phù hợp hơn là **thu hồi grant/refresh token family hoặc session của thiết bị đó**, không phải hủy toàn bộ app client.

Hãy định nghĩa phạm vi thu hồi theo **client, tenant, người dùng, thiết bị, grant, token family** thay vì thao tác quá rộng.

## 9. RFC 7009: thu hồi token, không phải xóa client

**OAuth 2.0 Token Revocation** (RFC 7009) định nghĩa một endpoint để client gửi token cần thu hồi. Ví dụ confidential client:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.com
Authorization: Basic <confidential-client-credential>
Content-Type: application/x-www-form-urlencoded

token=rft_W8x...&token_type_hint=refresh_token
```

AS xác thực/ủy quyền caller theo chính sách, xác định token và thực hiện thu hồi nếu phù hợp.

### Những quy tắc đáng nhớ

- `token` là **giá trị token** cần thu hồi, **không phải client ID**.
- `token_type_hint` giúp tối ưu tra cứu, **không phải bằng chứng** và AS không được dựa hoàn toàn vào hint sai để bỏ qua xử lý hợp lệ.
- RFC 7009 yêu cầu hỗ trợ thu hồi **refresh token** và khuyến nghị hỗ trợ thu hồi **access token**.
- AS phải áp xác thực/phân quyền phù hợp, đặc biệt với confidential client, để không cho client tùy ý thu hồi token của client khác.
- Response thành công thường là **HTTP 200**; với token không hợp lệ/không tìm thấy cũng thường trả **200** để tránh tạo endpoint thăm dò sự tồn tại của token.
- Thu hồi một token có thể dẫn tới thu hồi **token khác cùng authorization grant** theo chính sách và quy tắc AS, không nên giả định cascade giống nhau ở mọi sản phẩm.

Ví dụ response:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

HTTP 200 ở revocation endpoint **không chứng minh RS đã xóa hết cache** hoặc một access token đang sống đã được tất cả vùng xử lý. Để xác nhận hiệu quả ở tầng tài nguyên, cần đo hành vi RS và introspection sau thu hồi.

### Không gửi `client_id` thay cho token

Sai:

```http
POST /oauth2/revoke HTTP/1.1
Content-Type: application/x-www-form-urlencoded

token=orders-web&token_type_hint=client
```

Trong RFC 7009, thao tác này không có nghĩa “disable client orders-web”. Nếu một sản phẩm AS có API quản trị vô hiệu client, phải dùng đúng giao diện/permission của sản phẩm ấy.

## 10. Quản lý và xóa đăng ký client qua RFC 7592 khi có hỗ trợ

**RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol** cung cấp cơ chế quản lý một bản đăng ký client đã được tạo động theo RFC 7591 khi AS hỗ trợ giao thức và cấp thông tin quản lý tương ứng.

Ví dụ minh họa về **request xóa đăng ký** (endpoint và credential chỉ là ví dụ):

```http
DELETE /register/client/registration-123 HTTP/1.1
Host: auth.example.com
Authorization: Bearer <registration-access-token>
```

Khi hợp đồng quản lý được hỗ trợ và request hợp lệ, AS có thể phản hồi thành công theo RFC 7592, thường **HTTP 204 No Content**.

**`registration_access_token` ở đây là credential để quản lý bản đăng ký**, không phải bearer access token dùng gọi Orders API. Nó cần được bảo vệ và giới hạn quyền riêng.

### Những điều cần xác minh trước khi xóa

1. AS có **thực sự hỗ trợ** RFC 7592 hoặc management API tương đương không?
2. Bên yêu cầu có quyền xóa **đúng bản đăng ký** không?
3. Việc xóa có cấm cấp token mới ngay không?
4. Các **refresh token, access token, grant, consent** còn sống được xử lý như thế nào?
5. Có chính sách retention, audit và tombstone cho client ID cũ không?
6. RS có cần một sự kiện invalidation riêng để ngừng chấp nhận token trong thời hạn yêu cầu không?

**Xóa client registration không tự là bằng chứng mọi token đã bị thu hồi trên mọi RS.** Tác dụng phụ liên quan token/grant phải được xác định từ AS triển khai và hợp đồng của hệ thống.

### Cẩn thận với registration management token

Một registration access token bị đánh cắp có thể cho phép sửa hoặc xóa bản đăng ký trong phạm vi quyền của nó. Hãy tách nó khỏi access token người dùng, kiểm soát thời hạn/quyền/rotation và không đặt trong frontend/log.

## 11. Thiết kế “cascade revocation” cho client bị disable

**Cascade revocation** nghĩa là vô hiệu hóa client kéo theo các đối tượng thuộc client theo chính sách. Có nhiều mức:

| Mức | Hành động | Hệ quả |
|---|---|---|
| **L0 — Issuance block** | Đánh dấu client không được cấp token mới | Hạn chế token tương lai |
| **L1 — Refresh/grant block** | Vô hiệu refresh token, token family, grants/consent liên quan | Chặn kéo dài quyền bằng refresh hoặc grant cũ |
| **L2 — Access-token block** | AS coi các access token còn sống của client là inactive | Chặn sử dụng token khi RS xác minh lại |
| **L3 — Resource enforcement** | RS nhận invalidation hoặc kiểm tra client-deny policy | Giảm cửa sổ tiếp tục chấp nhận token |
| **L4 — Cleanup** | Xóa dữ liệu sau retention/đối soát | Giảm dữ liệu lưu, không thay bước chặn quyền |

Một tổ chức có thể chọn:

- **Offboarding có kế hoạch:** L0 + L1 + L2, có thời gian chuyển đổi được phê duyệt; L3 tùy yêu cầu thu hồi.
- **Credential bị lộ:** L0/L1/L2 nhanh, cân nhắc L3 và điều tra token bất thường.
- **Lỗi client tạm thời:** L0 khi đang chẩn đoán, chỉ mở lại sau khi kiểm tra; không nhất thiết xóa dữ liệu.
- **Thiết bị riêng bị mất:** thu hồi một grant/token family, không thu hồi toàn client.

**Không gọi tất cả là “revoke client thành công” nếu chỉ thực hiện L0.** Hệ thống nên trả kết quả và metric cho từng lớp.

## 12. Một quy trình disable client an toàn từ đầu đến cuối

Một quy trình quản trị có thể gồm:

```mermaid
sequenceDiagram
    autonumber
    actor O as Security Operator
    participant M as Admin Management API
    participant A as Authorization Server
    participant D as Token/Grant Store
    participant E as Revocation Event Bus
    participant R as Resource Server
    O->>M: Disable client C (scope, reason, operator)
    M->>M: Xác thực admin, RBAC, approval và audit
    M->>D: Ghi client state DISABLED + revocation epoch
    D-->>M: Commit có thẩm quyền
    M->>A: Phát lệnh chặn token issuance/refresh
    A->>D: Kiểm tra client state trước cấp token
    M->>D: Revoke grants/token family/access tokens theo policy
    D-->>M: Commit trạng thái thu hồi
    M->>E: Công bố event phiên bản/correlation ID
    E-->>R: Invalidate cache / cập nhật deny policy
    R->>A: Introspection khi cần hoặc cache miss
    A->>D: Đọc token và client state
    D-->>A: Token thuộc client DISABLED
    A-->>R: active:false theo hợp đồng
    R-->>O: Số liệu chặn token / xác nhận giám sát
```

Đây là luồng tham khảo, **không phải giao thức chuẩn bắt buộc**. Trong hệ thống phân tán, các bước có thể được tổ chức thành transaction, outbox event, retry có idempotency và trạng thái tiến trình. Điều quan trọng là xác định **điểm commit từ khi token mới bị chặn** và **điểm RS thực sự ngừng chấp nhận token cũ**.

### Tránh “đã thành công” quá sớm

Một administrative API trả HTTP 200 sau khi ghi `client.status=DISABLED` có thể chưa xóa grant hay cache RS. Do đó kết quả quản trị nên phân biệt:

```json
{
  "client_id": "orders-web",
  "client_state": "DISABLED",
  "issuance_block": "committed",
  "grants_revocation": "in_progress",
  "access_token_revocation": "in_progress",
  "resource_cache_invalidation": "pending",
  "operation_id": "revocation-op-238"
}
```

**Schema minh họa**, không phải chuẩn OAuth. Trường `pending` không nên được diễn đạt là “mọi token đã bị vô hiệu hoàn toàn”. Nếu công cụ quản trị có yêu cầu chờ hoàn tất, cần báo trạng thái từng bước và timeout rõ ràng.

## 13. Cấu trúc dữ liệu hỗ trợ thu hồi theo client

Để trả lời “token nào thuộc client này?”, AS cần mô hình liên kết giữa client, grant, refresh token family và access token.

Một schema khái niệm:

```yaml
client:
  client_id: "orders-web"
  tenant_id: "tenant-a"
  state: "DISABLED"
  disabled_at: "2026-12-05T03:00:00Z"
  revocation_epoch: 7
  updated_by: "security-operator"

authorization_grant:
  grant_id: "grant-17"
  client_id: "orders-web"
  subject_id: "user-123"
  tenant_id: "tenant-a"
  status: "REVOKED"

token_record:
  token_fingerprint: "HMAC-SHA256-of-token"
  token_type: "access_token"
  grant_id: "grant-17"
  client_id: "orders-web"
  client_epoch_at_issue: 6
  issuer: "https://auth.example.com"
  audience: "https://api.example.com/orders"
  scope: "orders:read"
  issued_at: 1924988400
  expires_at: 1924992000
  status: "ACTIVE"
```

Dữ liệu trên có thể chứa **`token_record.status=ACTIVE`** nhưng client đã bị disable tại epoch mới. Nếu chính sách quyết định *disable client làm token cũ inactive*, introspection **không được chỉ đọc `token_record.status`**.

Một predicate nội bộ có thể là:

```text
is_token_active(record, client, grant, now):
    return
        record exists
        AND record.status == ACTIVE
        AND now < record.expires_at
        AND grant.status == ACTIVE
        AND client.state == ACTIVE
        AND record.client_epoch_at_issue == client.revocation_epoch
```

**Đây là ví dụ thiết kế, không phải RFC 7662 bắt buộc.** Một số hệ thống dùng trực tiếp `client.status`, một số dùng `revocation_epoch`, một số cập nhật từng token. Nếu epoch tăng cho mỗi lần **xoay credential bình thường** mà không định thu hồi token cũ, predicate trên sẽ vô tình revoke mọi token; vì vậy **epoch phải đại diện đúng sự kiện bất hợp lệ hóa token**, không phải mọi thay đổi cấu hình client.

### Vì sao cần token fingerprint?

Với opaque token ngẫu nhiên entropy cao, AS có thể lưu HMAC fingerprint để tra cứu mà không giữ raw bearer token trong database. Quản lý client–token vẫn dựa trên `client_id`/grant, giúp **revoke hàng loạt theo client** mà không cần biết token gốc.

## 14. Tránh race giữa disable client và phát hành token

Một lỗi nghiêm trọng xuất hiện khi issuance xử lý client state **một lần ở đầu request** rồi commit token sau khi client đã disable.

```text
10:00:00.000  AS nhận token request cho client C
10:00:00.010  AS đọc C.state = ACTIVE
10:00:00.020  Admin disable C, commit state=DISABLED
10:00:00.050  Token request cũ commit access token mới
10:00:00.060  AS trả token cho client C
```

Nếu yêu cầu bảo mật là “kể từ khi disable được commit, không cấp token mới”, luồng trên vi phạm mong đợi nếu hệ thống không có cơ chế đồng bộ.

### Các chiến lược giảm race

- Kiểm tra client state trong **transaction hoặc cơ chế khóa/versioning** liên quan commit token.
- Lưu `revocation_epoch` và so sánh lúc commit; nếu epoch thay đổi, không phát token hoặc phát token mà introspection đánh giá inactive theo policy.
- Đặt **fencing token/version** cho request token issuance có thời gian xử lý dài.
- Ngăn request mới vào token endpoint ngay khi client disabled đã được commit trên nguồn có thẩm quyền.
- Test các trường hợp issuance và revoke xảy ra **đồng thời ở nhiều vùng**.

### Tính chất cần kiểm chứng

**Invariant mạnh:**

```text
If disable(client) is committed at time T,
no token granted under a pre-disable authorization state
may become usable after T, according to the declared policy.
```

Để đạt tính chất đó, không đủ chỉ “đọc trạng thái client trước khi cấp”. Cần xác định **điểm tuyến tính (linearization point)** cho disable, issuance và introspection. Trong hệ thống có consistency eventual, có thể cần chấp nhận một cửa sổ lan truyền đã công bố, hoặc thay kiến trúc để có ràng buộc mạnh hơn.

## 15. Introspection của opaque token sau khi client bị thu hồi

Giả sử một access token `T` còn hạn tới 10:30 nhưng client `orders-web` bị disable lúc 10:05.

RS gửi:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_9Lq...&token_type_hint=access_token
```

Nếu chính sách AS là **disable client vô hiệu token đang sống**, AS cần đánh giá client state/grant/revocation epoch và có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
```

RS từ chối request bảo vệ. **`active:false` không cho RS biết chắc lý do là “client bị disable”**. Theo RFC 7662, response âm thường không công bố thông tin về token hoặc nguyên nhân, giúp tránh token probing.

### Nếu AS chỉ chặn issuance?

Một AS có thể triển khai disable client chỉ để từ chối **request token mới**, còn access token cũ vẫn active đến `exp`. Khi đó introspection có thể tiếp tục trả `active:true` cho token cũ.

**Không được ngầm giả định hai mô hình tương đương.** Hệ thống cần định nghĩa chính sách và kiểm thử đầu cuối. Nếu yêu cầu thu hồi client là chặn truy cập ngay, **issuance-only không đáp ứng**.

### AS cần kiểm tra gì trước khi trả active?

Một chính sách mẫu:

```text
active =
    token_exists
    AND token_not_expired
    AND token_not_revoked
    AND grant_not_revoked
    AND client_allowed_to_continue_using_existing_tokens
    AND introspection_caller_authorized_for_token
```

Dù AS trả `active:true`, RS vẫn phải kiểm tra **issuer, audience, scope, tenant và quyền dữ liệu**. Nếu token có sender constraint, RS còn phải kiểm tra proof/binding.

### DB/AS lỗi không được trả giả `active:true`

Nếu AS không đọc được client state do database timeout, nó **chưa biết client có bị disable hay không**. Nó phải xử lý theo một chính sách lỗi an toàn, không trả active mặc định. Khi RS không nhận được kết luận đáng tin cậy và cache không còn hợp lệ, **không cấp quyền**.

## 16. Cache introspection: vì sao thu hồi client không hiệu lực tức thì ở RS?

Một RS có thể cache response `active:true` của token thuộc client vừa bị disable. Điều này tạo **cửa sổ chấp nhận token cũ**, tương tự thu hồi access token.

```text
10:00:00  RS introspect token T -> active:true
10:00:00  RS cache metadata 30 giây
10:00:08  AS disable client C, token T thuộc C
10:00:15  RS nhận request với T và dùng cache cũ -> có thể cho phép
10:00:30  Cache hết TTL
10:00:31  RS introspect T -> active:false
```

Trong ví dụ, từ lúc disable đến lúc RS biết kết quả mới có **cửa sổ khoảng 23 giây** nếu không có cơ chế invalidation. Nếu AS multi-region còn replication lag, thời gian có thể dài hơn.

### Cache TTL nên giới hạn thế nào?

Nếu `exp` đáng tin cậy được AS công bố:

```text
positive_cache_ttl =
  max(0, min(
    policy_max_ttl,
    exp - now - safety_margin
  ))
```

TTL không được vượt `exp`; với yêu cầu thu hồi client có SLO ngắn, `policy_max_ttl` cũng cần ngắn hoặc có event invalidation đáng tin cậy.

Nếu response không có `exp`, RS phải dùng hợp đồng và TTL bảo thủ, không tự giả định token còn hạn dài. Không dùng trạng thái cache quá TTL mặc định khi AS lỗi.

### Cache key phải phân vùng đúng

Một cache entry không nên dùng chéo issuer/tenant hoặc RS. Một khóa tham khảo:

```text
cache_key = HMAC(
  cache_secret,
  encode_unambiguously(
    opaque_token,
    trusted_issuer,
    rs_identity,
    tenant,
    audience,
    policy_version
  )
)
```

Không log raw token trong metric label. Nếu một AS trả metadata khác theo **bên gọi introspection**, cache cho RS-A không được tái dùng tùy tiện tại RS-B.

### Invalidation event có thay nguồn trạng thái không?

Không. Event giúp RS **xóa cache hoặc cập nhật policy** nhanh hơn. Nó cần:

- Xác thực nguồn sự kiện và giới hạn quyền publish/subscribe.
- Idempotency và thứ tự/phiên bản (monotonic sequence/epoch).
- Cơ chế retry, DLQ, replay sau outage.
- Xử lý lost event và cache miss bằng introspection có thẩm quyền.
- Tránh invalidation phạm vi quá rộng gây bão introspection nếu không có rate limiting.

**Event bus không nên được dùng như một bằng chứng cho phép** token nếu nguồn có thẩm quyền không xác nhận.

## 17. Thu hồi toàn client trong hệ thống đa vùng và eventual consistency

Một tổ chức có nhiều AS instance, token store replicated, gateway và RS. Vô hiệu client ở vùng A không đảm bảo vùng B nhận trạng thái ngay lập tức.

```mermaid
flowchart TD
    O["Admin disable client C"] --> A["AS region A: commit DISABLED/epoch++"]
    A --> E["Reliable outbox/event"]
    A --> D["Replicated token/client store"]
    E --> R1["RS region A: invalidate cache"]
    E --> R2["RS region B: invalidate cache"]
    D --> B["AS region B: introspection/issuance"]
    B --> Q{"State mới đã hiển thị?"}
    Q -- Có --> F["Không cấp token mới / inactive theo policy"]
    Q -- Chưa --> G["Nguy cơ issuance hoặc active response stale"]
```

### Các mốc thời gian cần đo

| Mốc | Ý nghĩa |
|---|---|
| `t_disable_requested` | Người có quyền yêu cầu disable |
| `t_disable_committed` | Trạng thái client bị disable tại nguồn có thẩm quyền |
| `t_token_issuance_blocked_all_regions` | Tất cả đường phát token không còn cấp cho client |
| `t_refresh_grants_revoked` | Các grant/refresh token cần vô hiệu đã được đánh dấu |
| `t_access_tokens_inactive_at_AS` | Mọi AS cần thiết trả inactive cho token bị ảnh hưởng |
| `t_rs_cache_invalidated` | Cache RS không còn bằng chứng cũ |
| `t_rs_denies_access` | Request với token của client không còn được RS cho phép |
| `t_audit_complete` | Đã ghi đủ bằng chứng công việc và xác nhận mức ảnh hưởng |

Không đồng nhất **admin API trả thành công** với `t_rs_denies_access`. SLO phải nói rõ đo **ngăn phát token mới**, **trạng thái introspection** hay **khả năng thực tế gọi API**.

### Một chỉ số tham khảo

```text
client_revocation_enforcement_delay =
    t_rs_denies_access - t_disable_committed
```

Chỉ số chỉ có ý nghĩa nếu có cách đo ở các RS liên quan. Một request bị từ chối do **AS outage/unknown** có thể làm số liệu đẹp hơn nhưng không chứng minh RS đã biết client disabled; cần phân biệt kết quả đó với `verified_inactive`.

## 18. Scope, audience và tenant khi thu hồi client

Một client có thể được cấp token cho nhiều Resource Server, với scope và audience khác nhau. Phạm vi thu hồi phải được xác định cụ thể.

Ví dụ:

| Client | Audience | Scope | Ngữ cảnh |
|---|---|---|---|
| `orders-web` | Orders API | `orders:read` | Đọc đơn hàng |
| `orders-web` | Billing API | `invoices:read` | Xem hóa đơn |
| `inventory-worker` | Inventory API | `inventory:write` | Đồng bộ kho |
| `partner-shipper` | Shipment API | `shipments:update` | Cập nhật giao vận |

Nếu client `orders-web` bị lộ credential và có nguy cơ toàn bộ grant bị lợi dụng, có thể cần revoke **mọi token cho cả Orders lẫn Billing API**. Nếu chỉ một audience bị cấp sai quyền, có thể thiết kế **thu hồi theo resource/grant/token family** để tránh làm gián đoạn các token không liên quan.

### Tenant isolation

Giả sử cùng một tên client hiển thị tại hai tenant:

```text
tenant-a / orders-web
tenant-b / orders-web
```

Không được dựa vào display name để thu hồi sai tenant. Client ID có thể là duy nhất toàn AS hoặc được namespace theo issuer/tenant, tùy sản phẩm. API quản trị cần định danh **đúng issuer + client ID + tenant** từ nguồn tin cậy và kiểm tra quyền của operator.

Không cho người dùng tenant A vô hiệu hóa client tenant B bằng cách sửa `tenant_id` trong request.

### Scope không được dùng làm bằng chứng client còn hoạt động

Một token có `scope=orders:read` và `aud=Orders API` vẫn phải bị từ chối nếu trạng thái AS/chính sách đã xác minh rằng client bị disable và token bị vô hiệu theo cascade. **Scope và audience là điều kiện phân quyền, không thay trạng thái thu hồi.**

## 19. Refresh token family và grants khi client bị thu hồi

Một confidential client có thể nhận **refresh token** để xin access token mới. Khi vô hiệu client, chặn refresh thường là một phần thiết yếu.

Ví dụ token lineage:

```text
Grant G
  client_id = orders-web
  user = user-123
  refresh token family F
    RT1 --rotate--> RT2 --rotate--> RT3
    RT1 (spent)
    RT2 (spent)
    RT3 (current)
  access tokens:
    AT1, AT2, AT3
```

Khi client bị compromise, một chính sách có thể:

- Revoke **grant G**.
- Revoke **toàn bộ family F**, không chỉ RT3.
- Chặn token endpoint cấp refresh/access token mới cho client.
- Revoke các access token AT1–AT3 đang sống nếu policy yêu cầu.
- Xác minh RS không còn chấp nhận chúng sau propagation.

**Chỉ thu hồi RT3 không đảm bảo mọi access token AT1–AT3 đang sống trở thành inactive.** Ngược lại, chỉ thu hồi một access token cũng không ngăn client dùng refresh token còn hợp lệ xin token mới.

### Refresh token đã bị reuse thì sao?

Nếu AS phát hiện reuse của một refresh token đã rotate (ví dụ RT1 bị dùng lại), nó có thể áp chính sách **revoke token family** và buộc reauthorization. Đây là một signal của token compromise, nhưng **không nhất thiết chứng minh toàn client registration đã bị xâm nhập**. Hệ thống nên điều tra phạm vi trước khi disable hàng loạt.

### Consent revocation

Hủy consent/grant của **một người dùng với một client** là phạm vi hẹp hơn disable client registration. Khi user thu hồi quyền ứng dụng, AS nên chặn refresh/grant và xử lý token liên quan theo chính sách. Không mặc định tác động tới các người dùng khác của cùng client.

## 20. Token tự mô tả JWT và opaque token có khác nhau khi thu hồi client?

### Opaque access token

- RS thường introspect qua AS hoặc dùng cache còn hạn.
- AS có thể tham chiếu **client state/grant status** khi tính `active`.
- Revoke client có thể vô hiệu hàng loạt token bằng một policy check tại AS mà **không cần cập nhật từng token**, nếu thiết kế có liên kết và tính nhất quán phù hợp.
- Cache và replication tạo độ trễ thực tế trước khi RS từ chối.

### JWT access token

- RS có thể xác minh chữ ký, `iss`, `aud`, `exp`, `nbf` và scope **cục bộ**, không phải gọi AS mỗi request.
- **JWT còn chữ ký hợp lệ và chưa hết hạn không tự biết client registration đã bị disable.**
- Để thu hồi trước `exp`, hệ thống cần cơ chế bổ sung: introspection/denylist, token version/epoch được kiểm tra ở RS, push invalidation đáng tin cậy, short lifetime hoặc gateway policy.
- Nếu chỉ chặn client issuance, JWT cũ có thể vẫn được chấp nhận tới `exp`.

| Khía cạnh | Opaque + introspection | JWT xác minh offline |
|---|---|---|
| Chặn token mới | AS kiểm tra client state | AS cũng phải kiểm tra client state |
| Chặn refresh/grant | AS token/grant store | AS token/grant store |
| Token cũ active khi client disabled? | Phụ thuộc AS introspection policy và cache | Có thể tiếp tục được chấp nhận nếu chỉ dựa chữ ký và `exp` |
| Thu hồi trước hạn | Thường thuận lợi nếu AS còn trạng thái và RS hỏi lại | Cần cơ chế trạng thái bổ sung nếu muốn tức thời |
| Cache tạo cửa sổ stale | Có, introspection cache | Có thể có cache policy/version/denylist |
| RS còn kiểm tra scope/audience/ACL? | Có | Có |

**Định dạng opaque không tự bảo đảm thu hồi ngay.** “Có thể introspect trực tuyến” khác với “mọi RS introspect mọi request và tất cả AS nhất quán tức thì”.

## 21. Lỗi HTTP phải phân biệt theo nơi xảy ra

Khi vô hiệu client, có ít nhất ba nhóm request bị ảnh hưởng.

### A. Client gọi token endpoint

Nếu confidential client dùng credential đã bị thu hồi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <old-client-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials
```

AS có thể trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="oauth-token"
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_client"}
```

Nếu client **được xác thực hợp lệ** nhưng policy không cho sử dụng grant, một lỗi như `unauthorized_client` có thể phù hợp. Lựa chọn mã theo RFC 6749 và thiết kế AS, không tiết lộ trạng thái nội bộ quá chi tiết.

### B. Client gọi Resource Server với token đã inactive

```http
GET /orders/42 HTTP/1.1
Host: api.example.com
Authorization: Bearer opq_9Lq...
```

Sau introspection `active:false`, RS thường trả:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
```

Không cần trả body “client orders-web đã bị Security Team thu hồi lúc...” cho bất kỳ bearer token không hợp lệ nào.

### C. RS không xác minh được vì AS lỗi

Nếu AS timeout hoặc HTTP 5xx và RS không có cache còn hiệu lực, outcome là **chưa đủ bằng chứng**:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store

{"error":"authentication_dependency_unavailable"}
```

**Không trả `invalid_token` một cách chắc chắn** khi chưa có kết luận từ AS. Fail closed nghĩa là không cấp quyền, nhưng vẫn phân biệt lỗi xác minh với token đã bị thu hồi.

### Bảng tổng hợp

| Sự kiện | Thành phần phản hồi | Mã thường phù hợp |
|---|---|---|
| Secret sai/bị vô hiệu | AS token endpoint | `invalid_client`, thường 401 khi dùng HTTP authentication |
| Grant type client không được phép | AS token endpoint | `unauthorized_client` |
| Refresh token/grant bị revoke | AS token endpoint | `invalid_grant` khi phù hợp |
| Access token đã inactive | RS | 401 `invalid_token` |
| Token active nhưng không có scope | RS | 403 `insufficient_scope` |
| Token active nhưng không có quyền trên bản ghi | RS | 403 hoặc 404 theo policy |
| AS introspection không khả dụng | RS | 503/lỗi phụ thuộc tương đương |
| Admin không có quyền disable client | Management API | 403 theo hợp đồng quản trị |
| Admin gửi lại lệnh disable cùng operation ID | Management API | Idempotent status/result theo hợp đồng |

## 22. Một trường hợp đặc biệt: “disable client” có chặn cả client_credentials không?

**Có nếu token endpoint thực thi client state đúng chính sách.** Nhưng cần nhớ authorization code và client credentials grant có các đặc trưng khác:

- **Authorization code grant:** client có thể có nhiều authorization grants của người dùng; cần chặn token exchange và refresh token liên quan, cân nhắc token cũ của nhiều user.
- **Client credentials grant:** token thường đại diện cho service principal của client. Disable client có thể ảnh hưởng toàn bộ batch jobs và service-to-service calls.
- **Device grant/extension grant** khi AS hỗ trợ: phải đưa mọi endpoint cấp token liên quan vào phạm vi; không chặn chỉ `/token` trên một đường mà để grant endpoint khác bỏ qua trạng thái.
- **Public client:** không thể dựa vào client secret để chặn; AS cần quản lý registration/grant và PKCE policy.

### Điều gì xảy ra với một công việc batch đang chạy?

Giả sử `inventory-worker` đã xin access token lúc 10:00, được disable lúc 10:03, token hết hạn lúc 10:10. Nếu AS chỉ chặn token mới, batch có thể tiếp tục dùng token cũ tới 10:10. Nếu policy yêu cầu **cắt truy cập ngay**, cần vô hiệu token cũ ở AS/RS; job phải xử lý 401 và dừng thao tác được bảo vệ.

Không cho worker tự nới `exp` hoặc lấy token khác từ một client ID có quyền rộng hơn để “đi vòng” quyết định disable.

## 23. Thực thi chặn client tại RS: khi nào cần, khi nào nguy hiểm?

AS có thể vô hiệu mọi access token của client qua introspection. Nhưng với yêu cầu khẩn cấp và cache RS dài, tổ chức có thể cần **deny policy tại RS/gateway** bổ sung.

Ví dụ một danh sách deny nội bộ:

```yaml
client_deny_policy:
  trusted_issuer: "https://auth.example.com"
  client_ids:
    - "partner-shipper"
  applies_to_audiences:
    - "https://api.example.com/shipments"
  effective_from: "2026-12-05T03:00:00Z"
  policy_version: 42
```

**Chỉ dùng metadata client ID đã được xác minh**. Đừng tin header `X-Client-Id` do caller gửi hoặc phần body tùy ý để bypass policy.

### Ưu điểm và giới hạn

**Ưu điểm:** Có thể chặn truy cập nhanh hơn chờ introspection TTL nếu gateway/RS được cập nhật đúng. Giúp đáp ứng tình huống compromise cấp bách.

**Giới hạn:**

- RS phải nhận policy/version kịp thời và chống stale.
- Hệ thống nhiều issuer có thể trùng `client_id`. Deny key nên gắn **issuer + client ID + tenant/audience khi cần**.
- Không được dùng cache metadata cũ thiếu client_id để mặc định coi client không nằm trong denylist.
- Policy deny tại RS không tự chặn AS tiếp tục cấp token.
- Một event bị bỏ sót có thể làm chặn không đồng nhất.
- Admin có thể vô tình chặn quá rộng và gây outage.

**Nên đặt deny policy như một lớp phòng vệ bổ sung**, không thay nguồn trạng thái AS và kiểm soát issuance/grant.

## 24. Bảo mật endpoint thu hồi và quản trị client

Một API vô hiệu client có tác động lớn. Nếu attacker có thể gọi nó với client ID bất kỳ, hệ thống dễ bị **denial of service** diện rộng.

### Yêu cầu bảo vệ

| Kiểm soát | Mục tiêu |
|---|---|
| **Xác thực admin/workload** | Biết ai yêu cầu thao tác |
| **RBAC/ABAC theo tenant và client** | Không cho operator thu hồi client ngoài phạm vi |
| **Approval hoặc four-eyes với đối tượng nhạy cảm** | Giảm thao tác nhầm/độc hại |
| **Idempotency key/operation ID** | Retry không làm hành động không mong muốn |
| **Audit không chứa secret** | Điều tra ai, khi nào, vì sao và phạm vi |
| **Rate limit và chống abuse** | Ngăn spam revoke/disable |
| **Change window và emergency override kiểm soát** | Cân bằng an ninh và khả dụng |
| **Trusted client registry lookup** | Không dựa vào display name hoặc input của caller |
| **Không leak trạng thái token cho caller không đủ quyền** | Tránh enumeration và lộ metadata |
| **Chống CSRF với console chạy trên browser** | Ngăn request thu hồi do trang ngoài kích hoạt |

### Quyền tự thu hồi token của client khác quyền admin

Một OAuth client được phép gọi RFC 7009 để thu hồi token của chính nó **không nên mặc định có quyền disable toàn bộ client registration hoặc client của tenant khác**. Hai API phải có role/scope và kênh xác thực riêng.

### Không lạm dụng client credential làm khóa admin

Nếu `client_secret` bị lộ, attacker có thể giả mạo client ở một số endpoint. Vì vậy, **đừng để chỉ credential đó đủ quyền vô hiệu mọi client khác** hoặc xem/đổi registration management token có thẩm quyền rộng.

## 25. Mô hình API quản trị tham khảo

Dưới đây là **giao diện nội bộ minh họa**, không phải RFC 7009 hay RFC 7592.

```http
POST /admin/oauth-clients/orders-web/disable HTTP/1.1
Host: admin.auth.example.com
Authorization: Bearer <admin-access-token-with-explicit-permission>
Idempotency-Key: disable-orders-web-incident-238
Content-Type: application/json

{
  "reason_code": "credential_compromise",
  "tenant_id": "tenant-a",
  "revocation_policy": "ISSUANCE_GRANTS_AND_ACCESS_TOKENS",
  "operator_ticket": "SEC-238"
}
```

Admin service cần **xác minh quyền** của admin token với issuer/audience/scope/tenant/role, kiểm tra client đích, yêu cầu phê duyệt khi thích hợp và không gửi raw credential trong body/log.

Response minh họa:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{
  "operation_id": "disable-op-238",
  "client_id": "orders-web",
  "client_state": "DISABLED",
  "issuance_block": "committed",
  "grants": "pending",
  "access_tokens": "pending",
  "rs_propagation": "pending"
}
```

Chọn **202 Accepted** nếu có xử lý bất đồng bộ; **200 OK** hoặc mã khác có thể phù hợp nếu công việc đồng bộ, theo contract. Không tuyên bố tất cả RS đã vô hiệu token chỉ vì server admin nhận lệnh.

### API status cần có kết quả từng lớp

```json
{
  "operation_id": "disable-op-238",
  "client_id": "orders-web",
  "issuance_block": "completed",
  "refresh_grants_revoked": "completed",
  "access_token_policy": "completed_at_authoritative_store",
  "rs_invalidation": "partial",
  "last_verified_at": "2026-12-05T03:00:31Z"
}
```

Nếu RS invalidation partial, quy trình cần retry/escalation và **ghi rõ mức bảo đảm còn thiếu**.

## 26. Pseudocode cho AS: kiểm tra trạng thái client trước cấp token

Mục tiêu của AS là không cấp token cho client bị disable, đồng thời không vi phạm tính nhất quán khi admin thao tác song song.

```text
issue_access_token(request):
    client = authenticate_or_identify_client_according_to_grant(request)

    if client is unknown:
        return INVALID_CLIENT_OR_REQUEST

    grant = validate_grant_and_bound_client(request, client)
    if grant invalid:
        return INVALID_GRANT_OR_CLIENT_POLICY_ERROR

    # Kiểm tra trạng thái từ nguồn có thẩm quyền.
    current_client = load_client_with_consistency_guarantee(client.id)

    if current_client.state != ACTIVE:
        return CLIENT_NOT_PERMITTED

    authorized_scope = evaluate_granted_scopes(
        grant, request.scope, client.allowed_scopes
    )
    audience = verify_allowed_resource(request, current_client, grant)

    # Tại điểm commit, kiểm tra version/epoch để chặn race disable.
    transaction:
        assert_client_state_and_epoch_still_active(current_client)
        assert_grant_is_still_active(grant)
        token_record = create_token_record(
            client_id=current_client.id,
            grant_id=grant.id,
            client_epoch_at_issue=current_client.revocation_epoch,
            scope=authorized_scope,
            audience=audience,
            expires_at=bounded_expiration()
        )
        commit(token_record)

    return opaque_access_token_once_to_authorized_client()
```

Các hàm là **pseudocode**, không bảo đảm atomicity nếu DB/AS phân tán không hỗ trợ transaction tương ứng. Cần xác định điểm commit, quyền client và token issuance consistency bằng thiết kế cụ thể.

### Một lỗi cần tránh

```text
if client_secret_correct:
    issue_token()  # Bỏ qua client.state, grant, scope, audience
```

Xác thực client thành công chỉ chứng minh đúng credential, **không có nghĩa client còn được phép hoạt động** hoặc được cấp mọi quyền.

## 27. Pseudocode cho AS: introspection theo client policy

RS nhận opaque token, AS tra cứu fingerprint:

```text
introspect(token, authenticated_rs):
    authorize_introspection_caller(authenticated_rs)

    token_record = token_store.lookup_hmac(token)

    if lookup_unavailable:
        return SERVICE_DEPENDENCY_ERROR

    if token_record absent:
        return {"active": false}

    client = load_client_authoritatively(token_record.client_id)
    grant = load_grant_if_required(token_record.grant_id)

    if client_or_grant_store_unavailable:
        return SERVICE_DEPENDENCY_ERROR

    if token_record.expired or token_record.revoked:
        return {"active": false}

    if client.state != ACTIVE:
        return {"active": false}  # Nếu disable có hiệu lực trên access tokens

    if epoch_policy_enabled:
        if token_record.client_epoch_at_issue != client.revocation_epoch:
            return {"active": false}

    if grant_revoked_or_caller_not_authorized_for_token(grant, authenticated_rs):
        return {"active": false}

    return {
        "active": true,
        "client_id": token_record.client_id,
        "scope": authorized_scope_for_rs(token_record, authenticated_rs),
        "aud": authorized_audience_for_rs(token_record, authenticated_rs),
        "iss": trusted_issuer,
        "exp": token_record.expires_at
    }
```

RFC 7662 không yêu cầu mọi AS dùng đúng cách này. Nhưng nếu hệ thống tuyên bố client disable làm token đã cấp inactive, **phải có một đường xác minh/đánh giá thực sự chặn được token đó**.

### Introspection response thiếu metadata

`{"active":true}` có thể hợp lệ theo RFC 7662, nhưng nếu RS cần scope/audience để cấp quyền và không có nguồn dữ liệu tương đương, **không tự cho phép**. Thu hồi client không miễn việc xác minh scope/audience và ACL.

## 28. Pseudocode cho RS: fail closed và chống cache stale

```text
authorize_resource_request(request):
    token = parse_valid_bearer(request)
    if token missing_or_invalid_syntax:
        return UNAUTHORIZED_OR_INVALID_REQUEST

    context = trusted_issuer_and_resource_configuration(request.route)
    info = cache.get_if_valid(token, context)

    if info missing:
        try:
            info = call_authenticated_introspection(token, context)
        except TimeoutOrProtocolError:
            return SERVICE_UNAVAILABLE_AND_NO_BUSINESS_ACCESS

    if info.active is not boolean true:
        return INVALID_TOKEN

    if info.exp exists and current_time() >= info.exp:
        return INVALID_TOKEN

    if not issuer_tenant_audience_are_trusted(info, context):
        return DENY_WRONG_TRUST_OR_RESOURCE

    if emergency_client_deny_policy_enabled:
        if verified_client_identity_is_denied(info.client_id, context):
            return INVALID_TOKEN_OR_POLICY_DENIAL

    if not required_scope_is_granted(info.scope, request):
        return INSUFFICIENT_SCOPE

    if not resource_acl_allows(info, request.resource):
        return RESOURCE_FORBIDDEN

    return ALLOW
```

**Không gọi một endpoint introspection mới lấy từ token/header do người gửi cung cấp.** RS chỉ hỏi AS thuộc cấu hình tin cậy. Khi AS lỗi, RS **không tự suy token active**, kể cả client ID từng được biết.

## 29. Quản lý sự cố: client secret bị đánh cắp

Một playbook cho confidential client bị nghi lộ secret:

### Giai đoạn 1 — Khoanh vùng

1. Xác định **issuer, client ID, tenant, owner, grant types, audiences** từ registry có thẩm quyền.
2. Thu thập sự kiện bất thường: token issuance, IP/workload, time window, refresh, scope bất thường.
3. Đánh giá secret bị lộ do code, CI log, backup, endpoint hay máy chủ bị chiếm.
4. Quyết định **disable toàn client** hay thu hồi credential/grant có mục tiêu.

### Giai đoạn 2 — Ngăn khai thác

1. Vô hiệu secret/khóa/cert bị lộ hoặc disable client ngay theo mức nguy cơ.
2. Kiểm tra token endpoint **không cấp token mới** từ credential cũ.
3. Revoke refresh token/grants liên quan để chặn kéo dài quyền.
4. Vô hiệu các opaque access token đang sống nếu policy yêu cầu.
5. Invalidate cache RS hoặc phát emergency deny policy cho phạm vi nhạy cảm.

### Giai đoạn 3 — Xác minh và khôi phục

1. Kiểm tra tại **từng AS region** và RS quan trọng.
2. Chạy integration test với token cũ/credential cũ trong môi trường kiểm soát.
3. Xác nhận không có request mới được cấp quyền sau SLO thu hồi.
4. Cấp credential mới, thay đổi workload và giám sát.
5. Chỉ tái kích hoạt client sau khi xác minh nguồn lộ đã được xử lý.
6. Lưu incident timeline, reason, approvals và bằng chứng mà không ghi raw token.

**Không dùng credential đã lộ để chạy một chuỗi test công khai** có thể làm token/secret bị ghi vào log hệ thống khác. Có thể dùng token kiểm thử được kiểm soát hoặc dữ liệu sự kiện đã redacted.

## 30. Offboarding đối tác và client máy–máy

Giả sử đối tác giao hàng `partner-shipper` sử dụng client credentials, scope `shipments:update`, audience Shipment API.

### Thu hồi có kế hoạch

- Thống nhất thời điểm kết thúc quyền truy cập với đối tác.
- Tại thời điểm hiệu lực, AS chặn client credentials grant và refresh nếu có.
- Revoke access token đã cấp khi policy yêu cầu.
- Kiểm tra Shipment API không nhận token cũ sau deadline đã cam kết.
- Không xóa client/transaction audit quá sớm nếu cần đối soát.
- Loại credential, cert, endpoint subscription và quyền vận hành khác **ngoài OAuth** theo kế hoạch.

### Tình huống công việc đang thực thi

Một lệnh cập nhật vận đơn bắt đầu trước khi disable nhưng commit sau đó. Hệ thống phải có chính sách **thời điểm quyền được kiểm tra** (tại request start, trước commit, hoặc checkpoint job dài). Không mặc định mọi batch đang chạy tự chấm dứt đúng micro-giây disable.

### Tránh gây outage ngoài phạm vi

Không dùng tên hiển thị `partner` để thu hồi tất cả client của mọi tenant. Cần định danh **đúng issuer/client ID**, audience/tenant và các grant bị ảnh hưởng; có preview hoặc dry-run *chỉ để xem phạm vi* trước thao tác quản trị nghiêm trọng, không thay bước disable thật.

## 31. Khôi phục client sau khi đã disable

Tái kích hoạt client là một thao tác bảo mật, không đơn giản là đổi `DISABLED` thành `ACTIVE`.

Cần cân nhắc:

| Câu hỏi | Quy tắc |
|---|---|
| Client credential cũ có bị lộ? | Không tái sử dụng bí mật đã compromise |
| Grants/consent cũ còn hợp lệ không? | Có thể yêu cầu reauthorization |
| Refresh token family đã revoke? | Không làm sống lại token family bị thu hồi |
| Access token cũ đã inactive vì epoch? | Không tự khôi phục bằng việc đặt state ACTIVE nếu policy yêu cầu thu hồi vĩnh viễn |
| Client có đổi scopes/audience không? | Review như thay đổi quyền |
| Có đổi tenant/owner không? | Xác minh lại quyền quản trị và ánh xạ principal |
| Có token đang ở RS cache cũ không? | Đánh giá invalidation và freshness khi enable |
| Có audit và approval không? | Lưu đầy đủ sự kiện và lý do phục hồi |

### Đặc biệt quan trọng: tránh “hồi sinh token”

Nếu hệ thống chỉ đánh giá:

```text
active = token.active AND client.state == ACTIVE
```

thì sau khi disable rồi enable, một token **chưa hết hạn và chưa revoke** có thể lại được chấp nhận. Đây có thể là **lỗi bảo mật** nếu disable được hiểu là thu hồi vĩnh viễn token cũ.

Giải pháp như **revocation epoch**, revoke token/grant vĩnh viễn hoặc epoch/token binding theo policy giúp bảo đảm token cấp trước sự kiện disable **không tự sống lại** sau khi client được bật trở lại.

## 32. Tác động tới người dùng, consent và đăng xuất

Một OAuth client có thể có hàng nghìn người dùng đã cấp quyền. Khi thu hồi toàn client:

- Người dùng có thể nhận 401 từ API và cần thông báo rõ “ứng dụng không còn được phép kết nối”, không phải yêu cầu login lại vô tận.
- **End-user session** ở IdP có thể vẫn tồn tại; disable OAuth client **không tự đăng xuất người dùng khỏi mọi ứng dụng khác**.
- Grant/consent của từng user có thể cần hủy theo chính sách và retention.
- BFF session cookie của một ứng dụng bị disable có thể vẫn tồn tại trên browser, nhưng BFF **không nên dùng token/grant đã bị revoke**.
- Nếu yêu cầu cắt phiên ngay ở BFF, phải **vô hiệu session server-side**, không chỉ xóa cookie.
- Không nhầm `client disabled` với `user account disabled` hoặc `device session revoked`.

### Phạm vi tác động cần được truyền đạt

Ví dụ thông báo vận hành nội bộ:

```text
Client: orders-web (issuer auth.example.com, tenant-a)
Effective: 2026-12-05 10:00 UTC
Token issuance: blocked
Refresh grants: revoked
Existing access tokens: inactive at AS; RS propagation measured separately
User sessions: BFF-owned sessions disabled by application workflow
Other applications/IdP login sessions: unaffected unless separately specified
```

Đây là **mẫu thông tin**, không phải bằng chứng rằng các bước đã hoàn tất trong một hệ thống cụ thể.

## 33. Logging, metrics và SLO thu hồi client

Để vận hành tốt, cần thấy **chặn cấp token** khác **chặn sử dụng token**.

| Metric | Ý nghĩa |
|---|---|
| `client_disable_operation_total` | Số lệnh disable, theo reason và kết quả |
| `client_disable_commit_latency` | Thời gian ghi client state có thẩm quyền |
| `token_issuance_denied_disabled_client_total` | Request cấp token bị chặn vì client state |
| `refresh_grant_revoked_total` | Số grant/refresh token family đã vô hiệu |
| `access_token_revocation_total` | Số token/chính sách access token được revoke |
| `introspection_inactive_due_to_client_total` | Thống kê **nội bộ AS** khi inactive vì client state |
| `rs_client_deny_policy_hit_total` | Request RS bị chặn bởi deny policy khẩn cấp |
| `introspection_cache_invalidation_lag` | Trễ truyền event đến RS cache |
| `client_revocation_enforcement_delay` | Trễ RS ngừng cấp quyền theo mục tiêu |
| `client_revocation_partial_failure_total` | Bước cascade/invalidation chưa hoàn tất |
| `as_replication_lag` | Trễ cập nhật giữa vùng |
| `introspection_unknown_total` | Không xác minh được token do timeout/5xx/schema |
| `client_reenable_total` | Theo dõi thao tác tái kích hoạt có rủi ro |

**Không dùng raw access/refresh token làm metric label**, không ghi client secret, private key, registration access token hoặc `Authorization` header vào log. Nếu cần correlation, dùng **operation ID, issuer, client ID trong phạm vi quyền** và token fingerprint/HMAC an toàn.

### Hai loại SLO khác nhau

**Issuance SLO:** sau khi admin disable được commit, không có token mới nào được cấp trong khoảng đã cam kết.

**Enforcement SLO:** sau khi disable được commit, các RS liên quan ngừng cấp quyền cho token cũ trong khoảng đã cam kết.

Hai SLO có thể khác nhau vì **AS replication, positive cache TTL và event propagation**. Không công bố “thu hồi tức thì” nếu thực tế chỉ có TTL cache 60 giây và không có invalidation.

## 34. Lỗi thường gặp khi thu hồi client

| Sai lầm | Tại sao sai | Cách xử lý |
|---|---|---|
| “RFC 7009 có lệnh `revoke-client_id`.” | RFC 7009 thu hồi **token** | Dùng management API phù hợp để disable client |
| “Đổi secret làm mọi access token cũ inactive.” | Credential AS và token RS là hai đối tượng | Revoke tokens/grants theo policy |
| “Xóa registration bảo đảm RS không nhận token nữa.” | RS cache/JWT offline có thể vẫn cho phép | Xác minh AS/RS, invalidation và SLO |
| “Chỉ cần đánh dấu client disabled trong DB.” | Token issuance/introspection có thể không đọc client state | Gắn state check vào đường xử lý thật |
| “Introspection `active:true` nhưng client disabled vẫn cho phép.” | Vi phạm chính sách nếu disable phải vô hiệu token | Sửa predicate và cache/invalidation |
| “`active:false` chứng minh client vừa bị revoke.” | RFC 7662 không buộc nêu lý do | Không suy nguyên nhân từ response âm |
| “Xóa một refresh token là revoke cả grant.” | Cascade tùy AS/policy | Định nghĩa token family/grant revocation rõ |
| “Disable public client bằng cách đổi secret nhúng trong app.” | Public client không giữ secret đáng tin | Chặn registration/grant/token |
| “Chặn issuance là đã ngừng truy cập API.” | Token còn sống có thể tiếp tục được RS chấp nhận | Triển khai L2/L3 và đo enforcement |
| “Cache RS sẽ tự biết khi client disable.” | Cache dương vẫn giữ kết quả cũ | TTL/invalidation, short cache cho rủi ro cao |
| “Khi AS timeout thì cứ coi token active.” | Fail-open | Không cấp quyền khi thiếu bằng chứng |
| “Khi AS timeout thì luôn nói token bị revoke.” | Chưa có kết luận | Phân loại lỗi phụ thuộc, fail closed |
| “Dùng `client_id` do browser khai báo để kiểm tra denylist.” | Client ID chưa xác minh có thể bị spoof | Dùng metadata token/issuer đáng tin |
| “Tenant có cùng tên client thì revoke tất cả.” | Có thể gây cross-tenant outage | Định danh issuer, client ID và tenant |
| “Enable lại client là cho phép token cũ quay lại.” | Có thể hồi sinh token trước sự kiện revoke | Epoch/grant revocation không thể đảo ngược tùy policy |
| “Trả HTTP 200 từ admin API nghĩa là mọi vùng xong.” | Saga/event async có thể pending | Trả trạng thái per-stage, đo lag |
| “Client credentials grant không có user nên không cần revoke.” | Service token vẫn có quyền truy cập tài nguyên | Quản lý scope/audience/token state đầy đủ |
| “Xóa audit ngay khi client bị disable.” | Mất bằng chứng điều tra/tuân thủ | Retention có kiểm soát, tối thiểu hóa dữ liệu |
| “Token opaque không thể phát lại nếu DB chỉ lưu fingerprint.” | Bearer token bị lấy từ client/log vẫn có thể replay | Bảo vệ bearer, TTL, scope, sender constraint nếu hỗ trợ |

## 35. Bộ kiểm thử thu hồi client theo từng lớp

Dùng **fake clock, nguồn trạng thái kiểm thử và nhiều RS giả lập** để đo ranh giới. Với mỗi case bị từ chối, cần assertion **không phát hành token trái phép** và **không thực hiện side effect trên API**.

| # | Tình huống | Kết quả mong đợi |
|---:|---|---|
| 1 | Client `ACTIVE`, secret hợp lệ, scope/resource được phép | AS có thể cấp token theo grant |
| 2 | Client `DISABLED`, secret đúng | AS không cấp token mới |
| 3 | Client `SUSPENDED`, `private_key_jwt` đúng | AS không cấp token mới |
| 4 | Public client `DISABLED` nhưng `client_id`/PKCE hợp lệ | AS không cấp token |
| 5 | Token request bắt đầu trước disable, commit sau | Không có token **dùng được** sau điểm disable theo policy |
| 6 | Client credentials grant bị disable | Request mới bị chặn |
| 7 | Authorization code đã cấp trước disable, đổi sau disable | AS từ chối token exchange theo policy |
| 8 | Refresh token còn hạn nhưng client disabled | AS từ chối refresh |
| 9 | Refresh token của client A được client B gửi | AS không cấp token |
| 10 | Revoke refresh token RT3 trong family, policy revoke cả family | RT1/RT2/RT3 không được dùng lại |
| 11 | Chỉ revoke refresh, access token còn sống, policy không cascade | Test xác nhận phạm vi thực tế, không giả định inactive |
| 12 | Disable client với policy cascade access token | Introspection mới trả `active:false` |
| 13 | Client disabled nhưng token record vẫn `ACTIVE` | AS vẫn trả inactive nếu policy yêu cầu |
| 14 | Client enable lại sau disable | Token cũ không tự sống lại nếu epoch/policy cấm |
| 15 | AS trả `active:false` không có lý do | RS từ chối, không tự ghi “client revoked” |
| 16 | RS cache dương còn hạn sau disable | Đo cửa sổ stale thực tế và policy |
| 17 | RS nhận invalidation đúng version | Cache token/client context bị xóa |
| 18 | RS nhận event duplicate | Idempotent, không lỗi |
| 19 | RS nhận event cũ sau event mới | Không rollback policy version |
| 20 | RS miss event nhưng cache TTL hết | Introspection mới phát hiện inactive |
| 21 | RS cache hết TTL và AS timeout | Fail closed, không dùng stale |
| 22 | AS DB đọc client state timeout | Không trả active mặc định |
| 23 | AS region B replica stale | Test phát hiện issuance/introspection inconsistency |
| 24 | RS cache key thiếu issuer/tenant | Test phát hiện sử dụng chéo ngữ cảnh |
| 25 | Admin không có permission disable | Management API từ chối và ghi audit |
| 26 | Tenant A cố disable client tenant B | Từ chối cross-tenant |
| 27 | Request admin thiếu CSRF token trên browser console | Từ chối theo chính sách |
| 28 | Retry cùng idempotency key | Không phát sinh hành động ngoài phạm vi; trả operation hiện có |
| 29 | Management API báo `partial` | Không được hiển thị thành “fully completed” |
| 30 | RFC 7009 revoke token không tồn tại | HTTP 200 theo giao thức, không tiết lộ tồn tại token |
| 31 | RFC 7009 gửi `token_type_hint` sai | AS không mặc định bỏ qua token hợp lệ chỉ vì hint |
| 32 | Client A cố revoke token thuộc client B | AS chặn theo client ownership/authorization |
| 33 | Public client chỉ biết client ID thử xóa registration | Không đủ quyền quản trị |
| 34 | Registration access token không có quyền DELETE | RFC 7592/management API từ chối |
| 35 | Xóa registration thành công nhưng token cache còn sống | Test cho thấy cần cascade/invalidation riêng |
| 36 | `private_key_jwt` ký bằng khóa đã bị rút | AS không xác thực client |
| 37 | mTLS cert bị vô hiệu tại AS | Token request không dùng cert cũ; kiểm tra token binding riêng |
| 38 | Client secret cũ đã rotate và hết thời gian chuyển tiếp | `invalid_client` theo policy |
| 39 | Token active nhưng scope không đủ | RS từ chối `insufficient_scope` |
| 40 | Token active nhưng audience sai | RS từ chối |
| 41 | Token active đúng scope/audience nhưng principal sai tenant | RS từ chối ACL |
| 42 | JWT offline còn `exp` sau disable | Xác nhận cần cơ chế deny/state bổ sung |
| 43 | Token có issuer khác nhưng trùng `client_id` | Deny policy không áp sai issuer |
| 44 | Resource Server đọc `X-Client-Id` do caller giả mạo | Không dùng làm identity tin cậy |
| 45 | User thu hồi consent của riêng họ | Không vô hiệu toàn client cho người dùng khác |
| 46 | Một thiết bị mất refresh token | Revoke grant/family đúng thiết bị, không phá toàn app nếu không cần |
| 47 | BFF session bị revoke nhưng token AS còn hạn | BFF chặn session; RS state kiểm tra riêng |
| 48 | Token đã `exp` trước thời điểm disable | Không được chấp nhận dù cascade đang pending |
| 49 | Admin thao tác enable sau khi token đã bị revoke | Token/grant cũ không hồi sinh trái policy |
| 50 | Raw bearer token xuất hiện trong admin/AS/RS log | Test/audit phát hiện và redaction |
| 51 | Lệnh disable bị lặp do queue retry | State/event/epoch idempotent |
| 52 | AS outage làm saga cascade partial | Kết quả partial rõ ràng, retry và escalation |
| 53 | Token sender-constrained được gọi thiếu proof | RS từ chối dù AS chưa revoke |
| 54 | Service batch bắt đầu trước disable, kết thúc sau | Thực thi checkpoint/revalidation theo policy |
| 55 | Thêm issuer/AS mới nhưng không cập nhật policy chặn client | Test cấu hình tránh bypass multi-AS |

### Given–When–Then mẫu

```text
Given:
  Issuer https://auth.example.com has client orders-web
  Client orders-web has one opaque access token T (not expired)
  Orders API trusts this issuer and requires orders:read
  Client disable policy invalidates existing access tokens

When:
  Security operator disables orders-web
  AS commits client DISABLED and increments token revocation epoch
  Resource Server next revalidates T after cache invalidation

Then:
  AS introspection returns active:false
  Orders API rejects T with 401 invalid_token
  No protected order data is returned or modified
  AS refuses subsequent token issuance/refresh for orders-web
  Audit records operation ID and outcomes without raw T
```

Đây là một test về **một chính sách đã chọn**, không chứng minh mọi AS ngoài đời có cùng cascade mặc định. Khi hợp đồng chỉ chặn issuance, expected behavior phải khác và phải được nêu rõ.

## 36. Câu hỏi tự kiểm tra

**Câu 1.** AS vô hiệu `client_id=orders-web`. Có chắc mọi access token đã cấp lập tức bị tất cả RS từ chối không?

**Đáp án:** Không. Điều đó phụ thuộc policy AS, cập nhật grant/token state, introspection và cache RS. Chỉ chặn token mới là chưa đủ để ngừng access token cũ.

**Câu 2.** RFC 7009 cho phép gửi `client_id` vào tham số `token` để xóa client registration không?

**Đáp án:** Không. RFC 7009 thu hồi token được gửi đến revocation endpoint; quản lý client registration là quy trình khác, có thể dùng RFC 7592 khi AS hỗ trợ hoặc admin API riêng.

**Câu 3.** Vô hiệu client secret có làm token bearer đã cấp không thể phát lại không?

**Đáp án:** Không tự động. Client secret dùng ở AS; bearer access token dùng ở RS. Phải thu hồi token/grant hoặc có sender constraint/chính sách RS riêng.

**Câu 4.** AS trả introspection `{"active":false}`. RS có thể biết chắc client registration đã bị delete không?

**Đáp án:** Không. False có thể do token hết hạn, bị thu hồi, không tồn tại hoặc quyền introspection. RS phải từ chối nhưng không tự suy nguyên nhân.

**Câu 5.** Đã disable client nhưng RS còn cache `active:true` 20 giây. Muốn dừng truy cập nhanh cần làm gì?

**Đáp án:** Giảm TTL/invalidate cache và có thể áp deny policy đã xác minh tại RS/gateway, đồng thời AS vô hiệu token/grant và duy trì consistency. Không dựa vào cache để tự biết sự kiện.

**Câu 6.** Nếu AS timeout trong khi RS đang kiểm tra token thuộc client vừa disable, RS nên trả `active:true` để không ảnh hưởng người dùng không?

**Đáp án:** Không. RS không có kết luận mới và phải fail closed khi không có bằng chứng cache hợp lệ, phân loại lỗi phụ thuộc thay vì gán token revoked.

**Câu 7.** Một mobile app có cùng client ID trên hàng triệu thiết bị. Mất một điện thoại có nên disable toàn client không?

**Đáp án:** Thường không nếu chỉ một thiết bị/grant bị ảnh hưởng. Thu hồi grant/refresh family/phiên phù hợp phạm vi, trừ khi sự cố cho thấy toàn ứng dụng hoặc registration bị xâm phạm.

**Câu 8.** Sau khi client từ `DISABLED` được bật lại `ACTIVE`, có nên tự cho token cũ còn hạn tiếp tục dùng?

**Đáp án:** Không nếu chính sách disable đã thu hồi token cũ vĩnh viễn. Dùng token/grant revocation hoặc epoch để tránh “hồi sinh” access token.

**Câu 9.** JWT offline có chữ ký đúng và `exp` ở tương lai. Client phát hành nó vừa bị disable. RS biết ngay không?

**Đáp án:** Không chỉ bằng kiểm tra JWT offline. Cần kiểm tra client deny/version, introspection hoặc cơ chế trạng thái/invalidation bổ sung nếu yêu cầu thu hồi trước hạn.

**Câu 10.** Vì sao “xóa client registration thành công” khác “thu hồi client hoàn tất”?

**Đáp án:** Quản lý registration chỉ là một lớp. Các refresh/access token, grant, session và cache RS có trạng thái/vòng đời riêng; phải theo dõi kết quả từng bước.

## 37. Checklist triển khai thu hồi client

- [ ] Phân biệt rõ **client registration, client credential, grant/consent, refresh token, access token và session**.
- [ ] Có tài liệu xác định **“disable client” chặn issuance-only hay cascade đến token đang sống**.
- [ ] Quản trị viên chọn đúng **issuer + client ID + tenant**, không chỉ dựa display name.
- [ ] Public và confidential client có chính sách khác nhau; không xem public `client_id` là bí mật.
- [ ] Confidential client dùng phương thức auth đăng ký, credential compromise có runbook rotation/disable riêng.
- [ ] Các token endpoint/grant type đều kiểm tra client state và grant state.
- [ ] Issuance và disable có giải pháp chống race/replication lag hoặc SLO được công bố rõ.
- [ ] Có mô hình liên kết client → grant → refresh family → access token để thu hồi đúng phạm vi.
- [ ] RFC 7009 được dùng cho token revocation, không giả định đó là API xóa client.
- [ ] RFC 7592 chỉ dùng khi AS hỗ trợ và caller có registration management permission.
- [ ] AS nội bộ quy định và kiểm thử cascade: issuance block, refresh/grant revocation, access-token invalidation.
- [ ] Không để client `DISABLED` nhưng introspection vẫn `active:true` nếu policy yêu cầu vô hiệu token cũ.
- [ ] AS xác thực/ủy quyền RS khi introspection và không công bố metadata trái quyền.
- [ ] RS kiểm tra `active`, issuer, audience, scope, expiration và ACL; không coi `client_id` do caller tự khai là tin cậy.
- [ ] RS cache introspection có TTL giới hạn, không vượt `exp` đáng tin cậy và có invalidation khi cần.
- [ ] Cache key gắn đúng issuer, tenant, RS identity và policy context.
- [ ] Event revocation có xác thực, version/order, retry, idempotency, DLQ và hồi phục sau mất sự kiện.
- [ ] AS/RS fail closed nếu không có kết quả xác minh còn hạn; phân biệt `active:false` với timeout/5xx.
- [ ] Có phòng vệ tránh client/tenant khác vô hiệu đối tượng trái quyền; admin API có RBAC/approval/audit.
- [ ] Reenable không làm hồi sinh token/grant đã bị revoke theo policy.
- [ ] Phân biệt SLO chặn token mới với SLO RS ngừng chấp nhận token cũ.
- [ ] BFF/browser session và IdP login session được xử lý riêng khi offboarding.
- [ ] Không ghi raw client secret, registration access token, refresh/access token hoặc private key vào log/metrics.
- [ ] Test concurrency disable–issuance, multi-region consistency, cache stale, token-family cascade, JWT offline và token sender constraint.
- [ ] Có playbook compromise/offboarding/recovery, bao gồm xác nhận từng AS region và RS.

## Ghi nhớ

**“Thu hồi client” là một mục tiêu vận hành có nhiều lớp, không phải một lệnh OAuth 2.0 duy nhất.** Vô hiệu client registration hoặc credential **chặn khả năng xác thực/xin token mới** theo chính sách, nhưng **không tự chứng minh** mọi access token đã cấp đã mất hiệu lực. RFC 7009 thu hồi **token**; RFC 7592 hỗ trợ **quản lý đăng ký client động** khi AS có triển khai. Hủy grant, refresh token family, access token và phiên ứng dụng là những quyết định riêng cần được kết nối rõ ràng.

Với **opaque access token**, Authorization Server có thể xét trạng thái client/grant khi trả **introspection RFC 7662**, để RS từ chối token đã bị vô hiệu. Tuy nhiên, **positive cache, replication và event propagation** tạo cửa sổ trễ. Muốn thu hồi client an toàn phải **chặn issuance, xử lý token/grant đang sống, kiểm soát cache, xác minh kết quả tại RS** và tránh token cũ sống lại khi reenable. Trong mọi trường hợp, RS vẫn phải kiểm tra scope, audience, expiration và quyền tài nguyên; khi không có bằng chứng xác minh, **fail closed**.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 7591 — OAuth 2.0 Dynamic Client Registration Protocol](https://www.rfc-editor.org/rfc/rfc7591); [RFC 7592 — OAuth 2.0 Dynamic Client Registration Management Protocol](https://www.rfc-editor.org/rfc/rfc7592); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700).
