# Không dùng dữ liệu claim không được xác minh làm quyết định quyền

Trong một API bảo vệ bằng OAuth 2.0 và OpenID Connect (OIDC), token thường mang các claim mô tả chủ thể, phạm vi truy cập hoặc ngữ cảnh của yêu cầu. API chỉ được dùng những claim này sau khi xác minh token và kiểm tra chúng có đúng ý nghĩa trong hợp đồng bảo mật của hệ thống. Một payload JWT có thể đọc được không đồng nghĩa với dữ liệu đáng tin cậy.

Nếu API lấy một giá trị như `role=admin` từ payload chưa xác minh rồi cấp quyền quản trị, người gọi có thể tự sửa payload để vượt qua kiểm soát truy cập. Ngay cả token có chữ ký hợp lệ cũng có thể không phù hợp với API hiện tại, đã hết hạn, hoặc chứa quyền đã cũ. Vì vậy, xác minh token và quyết định quyền là hai bước liên tiếp, có mục đích riêng.

Sau bài học, người học có thể:

- Phân biệt claim được xác minh với dữ liệu chỉ được giải mã hoặc do người gọi tự gửi.
- Xác định loại token và nguồn claim phù hợp cho API.
- Mô tả các bước xác minh chữ ký, issuer, audience, thời hạn và mục đích sử dụng token.
- Áp dụng scope, role, tenant và quyền trên tài nguyên theo chính sách rõ ràng.
- Nhận diện các lỗi phổ biến khi dùng claim để phân quyền.

## 1. Claim là gì?

Claim là một mệnh đề về chủ thể hoặc ngữ cảnh được biểu diễn trong token. Ví dụ:

- `sub`: định danh chủ thể mà issuer cấp token.
- `iss`: issuer phát hành token.
- `aud`: đối tượng nhận token.
- `exp`, `nbf`, `iat`: các mốc thời gian liên quan đến hiệu lực token.
- `scope`: các phạm vi truy cập được cấp cho token.
- `roles`, `groups`, `permissions`: thông tin vai trò hoặc quyền theo quy ước của hệ thống.
- `tenant_id`: ngữ cảnh tổ chức hoặc tenant, nếu issuer có định nghĩa claim này.
- `acr`, `amr`: thông tin về mức hoặc phương thức xác thực trong các luồng OIDC có sử dụng chúng.

Không phải claim nào cũng là quyền. `sub` giúp nhận diện chủ thể; `aud` cho biết token dành cho bên nhận nào; `exp` cho biết thời điểm hết hạn. Các claim này có thể tham gia kiểm tra bảo mật, nhưng không tự động cấp quyền đọc, sửa hay xóa một tài nguyên.

Ý nghĩa của claim phụ thuộc vào hợp đồng giữa authorization server, ứng dụng khách và API. Chẳng hạn, claim `roles` có thể mô tả vai trò trong toàn tổ chức, vai trò trong một ứng dụng, hoặc chỉ là dữ liệu hồ sơ. API phải biết rõ issuer nào phát hành claim, claim áp dụng cho audience nào, giá trị được định nghĩa ra sao và khi nào quyền được cập nhật.

### Chọn đúng loại token

API thường nhận **access token** để kiểm soát truy cập tài nguyên. Access token có thể là JWT hoặc opaque token:

- Với JWT, resource server có thể xác minh token cục bộ bằng khóa tin cậy của issuer.
- Với opaque token, resource server thường hỏi authorization server qua introspection endpoint để biết token còn active và các thuộc tính liên quan.

**ID token** của OIDC phục vụ client xác nhận kết quả xác thực người dùng trong phiên đăng nhập. ID token được phát hành cho client và có audience tương ứng với client đó. API không nên dùng ID token thay access token để cấp quyền truy cập tài nguyên. Một ID token hợp lệ trong ứng dụng web vẫn có thể không phải token hợp lệ dành cho API.

## 2. Vì sao giải mã payload không đủ?

JWT thường có dạng ba phần được mã hóa Base64URL: header, payload và signature. Header và payload có thể được giải mã mà không cần khóa bí mật. Việc giải mã chỉ cho biết token chứa chuỗi dữ liệu nào; nó không chứng minh dữ liệu đó do issuer đáng tin cậy phát hành và chưa bị sửa.

Giả sử API nhận token có payload:

~~~json
{
  "sub": "user-184",
  "roles": ["reader"],
  "aud": "orders-api"
}
~~~

Nếu API chỉ giải mã payload, người gọi có thể thay giá trị `reader` thành `admin`, rồi gửi lại token đã bị chỉnh sửa. Chữ ký của token ban đầu không còn khớp với payload mới. Một resource server xác minh chữ ký sẽ từ chối token; một resource server chỉ đọc payload có thể cấp nhầm quyền.

JWT ký bằng JWS cũng không mặc nhiên được mã hóa. Người có token thường có thể đọc các claim trong payload. Vì vậy, không đặt mật khẩu, khóa bí mật hoặc dữ liệu cá nhân nhạy cảm vào payload với giả định rằng chữ ký sẽ che giấu chúng.

Có ba câu hỏi độc lập cần trả lời trước khi dùng claim:

1. **Tính toàn vẹn và nguồn gốc:** token có được ký bởi issuer mà API tin cậy không?
2. **Tính phù hợp:** token có được phát hành cho API này, đúng loại token và còn hiệu lực không?
3. **Tính đủ điều kiện cấp quyền:** claim có mang ý nghĩa quyền mà chính sách của API yêu cầu, và quyền đó còn phù hợp với trạng thái hiện tại không?

Chữ ký hợp lệ chỉ trả lời một phần câu hỏi đầu tiên. Nó không tự chứng minh rằng token dành cho API này hoặc rằng chủ thể vẫn còn quyền trong dữ liệu nghiệp vụ.

## 3. Xác minh token trước khi đọc claim

Một resource server nên thực hiện quy trình xác minh thống nhất trước khi đưa claim vào ngữ cảnh phân quyền.

### Bước 1: Nhận token từ kênh được quy định

Với bearer access token, API thường nhận token trong header Authorization qua TLS. API cần kiểm tra định dạng và giới hạn kích thước đầu vào phù hợp. Không lấy danh tính hay quyền từ các trường do client tự gửi như `X-User-Role`, `X-Tenant-Id`, query parameter hoặc JSON body.

Nếu hệ thống dùng API gateway để xác thực rồi chuyển danh tính xuống dịch vụ, phải bảo đảm gateway xác thực đúng cách, loại bỏ các header định danh do bên ngoài tự đặt và chỉ cho phép đường truyền nội bộ đã được bảo vệ. Một header có tên đáng tin cậy vẫn là dữ liệu không đáng tin nếu người gọi có thể tự tạo nó.

### Bước 2: Xác minh chữ ký bằng khóa tin cậy

Với JWT có chữ ký, API cần:

- Chọn issuer và nguồn khóa tin cậy từ cấu hình đã được quản trị.
- Xác minh chữ ký bằng khóa công khai tương ứng, thường được phân phối qua JWKS của issuer.
- Giới hạn thuật toán được chấp nhận bằng cấu hình của API. Không để trường `alg` trong token tự quyết định thuật toán mà API sẽ tin dùng.
- Dùng `kid` để chọn một khóa trong tập khóa tin cậy đã lấy từ JWKS. Không tải khóa từ URL tùy ý do token cung cấp.
- Từ chối token nếu chữ ký không hợp lệ, khóa không xác định hoặc thuật toán không nằm trong danh sách cho phép.

Khi issuer xoay vòng khóa, API cần cập nhật JWKS theo cơ chế có kiểm soát. Nếu không tìm thấy `kid`, API có thể làm mới bộ khóa tin cậy theo chính sách rồi thử xác minh lại; nếu vẫn không xác minh được thì phải từ chối token. Không chuyển sang chế độ bỏ qua chữ ký để giữ tính sẵn sàng.

### Bước 3: Kiểm tra claim chuẩn và mục đích token

Sau khi xác minh chữ ký, API tiếp tục kiểm tra:

- `iss` phải khớp chính xác issuer mà API cấu hình tin cậy.
- `aud` phải bao gồm định danh của API nhận token. Token dành cho một dịch vụ khác không được tự động chấp nhận.
- `exp` phải còn hiệu lực và `nbf`, nếu có, phải cho phép token được sử dụng tại thời điểm hiện tại. Có thể cấu hình một khoảng sai lệch đồng hồ nhỏ, có giới hạn.
- Loại token và profile claim phải phù hợp với access token mà API chấp nhận. Không suy luận mục đích chỉ từ việc token có vẻ giống JWT.
- Các claim bắt buộc theo hợp đồng, chẳng hạn `sub` hoặc `scope`, phải tồn tại và có kiểu dữ liệu hợp lệ.

Tùy giao thức và profile được triển khai, API có thể cần kiểm tra thêm các claim như `azp`, `client_id`, `jti` hoặc `typ`. Chỉ áp dụng các kiểm tra này theo hợp đồng token cụ thể; không coi một tên claim riêng lẻ là bằng chứng đủ để cấp quyền.

### Bước 4: Tạo ngữ cảnh bảo mật đã xác minh

Sau các bước trên, ứng dụng mới tạo ngữ cảnh bảo mật từ claim đã xác minh. Nên chuẩn hóa kiểu dữ liệu và cách biểu diễn, chẳng hạn chuyển scope thành tập các chuỗi chính xác, kiểm tra `sub` là chuỗi không rỗng và kiểm tra `tenant_id` theo định dạng đã quy định.

Nếu claim thiếu, sai kiểu hoặc có giá trị ngoài hợp đồng, hãy từ chối theo chính sách. Không tự gán giá trị mặc định có quyền cao như `admin`, `owner` hoặc tenant mặc định. Mặc định phải là không cấp quyền.

### Nếu access token là opaque

Opaque token không có payload JWT để API tự xác minh. Resource server cần gọi introspection endpoint đã cấu hình của authorization server, xác thực kết nối theo yêu cầu và kiểm tra kết quả, đặc biệt là trạng thái `active` cùng audience, scope và các thuộc tính được hợp đồng quy định.

Nếu cache kết quả introspection để giảm độ trễ, thời gian cache phải phù hợp với thời hạn token và yêu cầu thu hồi quyền. Cache quá lâu có thể khiến token đã bị thu hồi vẫn được chấp nhận. Không dùng phản hồi introspection từ một máy chủ không được tin cậy.

## 4. Đọc claim theo đúng ý nghĩa phân quyền

| Claim hoặc dữ liệu | Ý nghĩa thường gặp | Giới hạn khi ra quyết định quyền |
|---|---|---|
| `sub` | Định danh chủ thể trong phạm vi issuer | Không tự chứng minh chủ thể có quyền trên mọi tài nguyên. Nên định danh chủ thể bằng cặp issuer và subject khi cần tránh nhầm giữa các issuer. |
| `scope` | Phạm vi truy cập được cấp cho access token | Thường biểu diễn quyền được ủy quyền cho client hoặc token. Phải so khớp từng scope theo hợp đồng; không dùng kiểm tra chuỗi con. |
| `roles`, `groups` | Vai trò hoặc nhóm theo quy ước của issuer | Chỉ dùng khi issuer, audience, tenant và ý nghĩa từng giá trị đã được xác định. Thành viên nhóm không mặc nhiên là quyền quản trị API. |
| `tenant_id` | Ngữ cảnh tenant được issuer xác nhận | Phải đối chiếu tenant của tài nguyên và trạng thái thành viên hiện tại. Không nhận tenant từ request để ghi đè claim đã xác minh. |
| `aud` | Bên nhận mà token hướng tới | Là điều kiện phù hợp của token, không phải scope hay quyền nghiệp vụ. |
| `exp`, `nbf` | Thời hạn sử dụng token | Xác định token có được chấp nhận về thời gian hay không; không cho biết người dùng có còn là quản trị viên. |
| `email`, `name` | Thuộc tính hồ sơ | Có thể thay đổi hoặc được tái sử dụng; không nên dùng làm khóa định danh hay căn cứ cấp quyền nhạy cảm. |
| `acr`, `amr` | Mức hoặc phương thức xác thực | Chỉ dùng khi chính sách có yêu cầu rõ ràng, chẳng hạn yêu cầu xác thực đa yếu tố cho thao tác nhạy cảm. |

Đặc biệt, scope và role không thể thay thế nhau. Scope thường thể hiện phạm vi mà client được cấp trong một lần ủy quyền, ví dụ `orders:read`. Role thường thể hiện vị trí hoặc trách nhiệm của chủ thể trong một tổ chức hay ứng dụng, ví dụ `billing-manager`. Một người có role quản lý vẫn có thể không được client hiện tại cấp scope để thực hiện một thao tác cụ thể.

API nên xác định chính sách kết hợp rõ ràng. Ví dụ, để đọc đơn hàng, token phải có scope `orders:read`, chủ thể phải có quyền truy cập tenant chứa đơn hàng, và chính sách nghiệp vụ phải cho phép chủ thể đọc đơn hàng đó. Chỉ có một trong các điều kiện này là chưa đủ.

## 5. Kết hợp claim đã xác minh với kiểm tra tài nguyên

Xác minh token trả lời câu hỏi “ai đang gọi và token này có hợp lệ cho API không?”. Phân quyền còn phải trả lời “chủ thể này có được thực hiện hành động này trên tài nguyên cụ thể không?”.

Ví dụ, một API đọc đơn hàng có thể áp dụng luồng sau. Đây là giả mã độc lập với ngôn ngữ và framework:

~~~text
rawToken = readBearerToken(request)

verified = verifyAccessToken(
    rawToken,
    trustedIssuer = configuredIssuer,
    expectedAudience = "orders-api",
    allowedAlgorithms = configuredAlgorithms
)

if verified is invalid:
    return 401 Unauthorized

claims = verified.claims
subject = requireString(claims["sub"])
tenantId = requireString(claims["tenant_id"])
scopes = parseExactSpaceDelimitedScopes(claims["scope"])

if "orders:read" not in scopes:
    return 403 Forbidden

order = loadOrder(request.orderId)

if order does not exist:
    return 404 Not Found

if order.tenantId != tenantId:
    deny according to resource disclosure policy

membership = loadCurrentMembership(subject, tenantId)

if membership is not active:
    return 403 Forbidden

if policy does not allow subject to read order:
    return 403 Forbidden

return order
~~~

Các điểm cần chú ý:

- Hàm xác minh phải xác minh token đầy đủ; không chỉ giải mã payload rồi trả về claim.
- Scope được phân tích thành các phần tử chính xác. Không kiểm tra bằng cách tìm chuỗi con, vì scope `orders:read-all` không đồng nghĩa với `orders:read`.
- `tenant_id` chỉ được lấy từ ngữ cảnh token đã xác minh theo hợp đồng issuer. API vẫn phải so sánh nó với tenant thực tế của đơn hàng.
- Với quyền có thể bị thu hồi trong thời gian token còn hiệu lực, API cần kiểm tra trạng thái thành viên hoặc quyền hiện tại từ nguồn dữ liệu có thẩm quyền.
- Quy tắc trả về 403 hay 404 khi tài nguyên thuộc tenant khác phụ thuộc chính sách chống dò tìm tài nguyên. Dù chọn cách nào, API cũng không được trả dữ liệu của tenant khác.

Với thao tác nhạy cảm như thay đổi quyền, thanh toán hoặc xuất dữ liệu lớn, có thể cần kiểm tra trạng thái quyền mới nhất, mức xác thực, phê duyệt bổ sung hoặc ràng buộc nghiệp vụ. Token hợp lệ không thay thế các kiểm soát đó.

## 6. Những lỗi thường gặp

### Chỉ giải mã JWT rồi cấp quyền

**Lỗi:** API đọc payload, thấy `roles: ["admin"]` và cho phép thao tác quản trị.

**Cách sửa:** Xác minh chữ ký, issuer, audience, thời hạn và loại token trước. Chỉ dùng claim từ kết quả xác minh thành công.

### Tin thuật toán hoặc nguồn khóa do token tự khai báo

**Lỗi:** API chấp nhận bất kỳ thuật toán nào trong header, hoặc tải khóa từ URL như `jku` do token chỉ định.

**Cách sửa:** Cấu hình danh sách thuật toán cho phép và JWKS của issuer tin cậy. Chỉ dùng `kid` để chọn khóa trong tập khóa đó.

### Dùng ID token để gọi API

**Lỗi:** Client gửi ID token sau đăng nhập và API coi token đó là quyền truy cập tài nguyên.

**Cách sửa:** API yêu cầu access token dành cho đúng audience. Client dùng ID token cho mục đích xác thực phiên đăng nhập theo OIDC.

### Tin header định danh do client gửi

**Lỗi:** API tin `X-User-Id`, `X-Role` hoặc `X-Tenant-Id` mà không xác thực nguồn tạo header.

**Cách sửa:** Dùng access token đã xác minh hoặc ngữ cảnh do gateway tin cậy chuyển tiếp qua kênh được bảo vệ. Gateway phải loại bỏ giá trị cùng tên do client tự gửi.

### Coi role trong token là trạng thái quyền luôn mới nhất

**Lỗi:** Người dùng đã bị gỡ khỏi nhóm quản trị nhưng access token cũ vẫn còn hạn và chứa role cũ.

**Cách sửa:** Chọn thời hạn token phù hợp, cơ chế thu hồi hoặc introspection khi cần, và kiểm tra quyền hiện tại từ nguồn dữ liệu có thẩm quyền đối với thao tác nhạy cảm. Chữ ký hợp lệ không làm claim cũ trở thành trạng thái hiện tại.

### Dùng email làm định danh chính

**Lỗi:** API gắn quyền với email. Email có thể đổi hoặc được cấp lại cho người khác.

**Cách sửa:** Dùng định danh chủ thể ổn định theo hợp đồng issuer, thường là `iss` kết hợp `sub`; dùng email cho liên lạc hoặc hiển thị khi phù hợp.

### Bỏ qua kiểm tra quyền trên từng tài nguyên

**Lỗi:** Người dùng có scope `orders:read` được phép đọc mọi đơn hàng, kể cả đơn hàng thuộc tenant khác.

**Cách sửa:** Kết hợp scope với tenant, quan hệ sở hữu, membership và chính sách nghiệp vụ của tài nguyên. Kiểm tra quyền tại mọi điểm truy cập dữ liệu, kể cả khi API có nhiều endpoint hoặc đường gọi nội bộ.

## 7. Thiết kế và vận hành an toàn

Một hợp đồng token rõ ràng giúp các dịch vụ đưa ra quyết định nhất quán. Nhóm phát triển nên thống nhất:

- Issuer được tin cậy và cách lấy, làm mới, xoay vòng khóa.
- Audience và loại access token mà từng API chấp nhận.
- Danh sách thuật toán được phép và các claim bắt buộc.
- Cấu trúc, kiểu dữ liệu và ý nghĩa của scope, role, group, tenant.
- Nguồn có thẩm quyền để kiểm tra membership, trạng thái tài khoản và quyền có thể thay đổi nhanh.
- Thời hạn access token, thời gian cache introspection và yêu cầu thu hồi.
- Cách ghi log quyết định cho phép hoặc từ chối mà không lưu bearer token hay dữ liệu nhạy cảm không cần thiết.

Authorization server nên chỉ phát hành claim cần thiết cho audience tương ứng. Việc đưa quá nhiều role hoặc dữ liệu hồ sơ vào token làm tăng lượng dữ liệu phải bảo vệ và khiến API dễ hiểu nhầm claim. Khi một quyền cần thay đổi tức thời, không nên phụ thuộc hoàn toàn vào một JWT dài hạn chứa bản sao trạng thái cũ.

Các kiểm thử bảo mật nên bao gồm ít nhất những tình huống sau:

1. Payload bị sửa nhưng chữ ký không hợp lệ.
2. Token có chữ ký hợp lệ nhưng sai issuer hoặc sai audience.
3. Token hết hạn, chưa đến thời điểm hiệu lực hoặc sai loại token.
4. Token hợp lệ nhưng thiếu scope cần thiết.
5. Scope gần giống nhau nhưng không trùng chính xác.
6. Claim bắt buộc bị thiếu hoặc sai kiểu dữ liệu.
7. Chủ thể thuộc tenant A yêu cầu tài nguyên của tenant B.
8. Role hoặc membership đã bị thu hồi trong khi token cũ vẫn còn hiệu lực.
9. Client tự gửi header giả mạo danh tính hoặc vai trò.
10. Khóa ký được xoay vòng hoặc `kid` không còn tồn tại trong JWKS.

Khi ghi log, ưu tiên lưu mã yêu cầu, API, hành động, kết quả quyết định, issuer đã xác minh và mã định danh nội bộ phù hợp. Không ghi nguyên bearer token. Nếu cần đối chiếu token, dùng định danh an toàn như `jti` theo chính sách bảo vệ dữ liệu và giới hạn quyền truy cập log.

## 8. Tình huống thực tế

Một dịch vụ quản lý đơn hàng nhận access token và có endpoint `GET /admin/reports`. Nhóm phát triển giải mã JWT để lấy claim `department` và `role`, sau đó cho phép nếu `role` bằng `admin`. Trong một lần kiểm thử, người gọi thay payload để tự đặt role thành admin. Vì dịch vụ không xác minh chữ ký, yêu cầu được chấp nhận.

Sau khi sửa lỗi, dịch vụ xác minh access token bằng khóa của issuer đã cấu hình, kiểm tra issuer, audience, thời hạn và loại token. Dịch vụ chỉ chấp nhận scope quản trị được định nghĩa cho API. Với báo cáo theo phòng ban, dịch vụ còn kiểm tra chủ thể có membership hiện tại trong phòng ban tương ứng và tài nguyên có thuộc phạm vi được phép hay không.

Một thời gian sau, người dùng bị thu hồi quyền quản trị nhưng token đã cấp vẫn chưa hết hạn. Nếu API chỉ dựa vào role trong token, quyền cũ tiếp tục tồn tại cho đến khi token hết hạn. Với endpoint có tác động lớn, dịch vụ kiểm tra quyền hiện tại qua nguồn dữ liệu có thẩm quyền hoặc cơ chế introspection/thu hồi phù hợp. Như vậy, xác minh chữ ký ngăn giả mạo claim, còn kiểm tra trạng thái hiện tại xử lý độ trễ giữa lúc quyền thay đổi và lúc token hết hiệu lực.

## 9. Tự kiểm tra

**Tình huống 1:** Một JWT có payload chứa `"role": "admin"`, nhưng API mới chỉ giải mã Base64URL và chưa xác minh chữ ký. API có thể dùng claim này để cấp quyền không?

Không. Dữ liệu mới chỉ được giải mã, chưa được chứng minh nguồn gốc và tính toàn vẹn. API phải xác minh token đầy đủ trước khi sử dụng claim.

**Tình huống 2:** Một access token có chữ ký hợp lệ và chứa scope `orders:read`. Điều đó có nghĩa người dùng được đọc mọi đơn hàng không?

Không. Scope chỉ đáp ứng một phần chính sách. API còn phải kiểm tra tenant, quyền trên tài nguyên cụ thể và các ràng buộc nghiệp vụ.

**Tình huống 3:** API nhận ID token hợp lệ từ client và muốn dùng claim `sub` trong đó để cho phép gọi endpoint dữ liệu. Có thể chấp nhận không?

Không nên. API cần access token được phát hành cho đúng audience của API. ID token có mục đích và audience dành cho client trong luồng OIDC.

**Tình huống 4:** Chữ ký access token hợp lệ, nhưng người dùng vừa bị thu hồi membership trong tenant. API có nên tiếp tục cho phép thao tác nhạy cảm chỉ vì claim role trong token vẫn còn không?

Không. Với quyền cần cập nhật kịp thời, API phải kiểm tra trạng thái hiện tại từ nguồn có thẩm quyền hoặc áp dụng cơ chế thu hồi/introspection và thời hạn token phù hợp.

## 10. Nguyên tắc cần ghi nhớ

- Giải mã token chỉ giúp đọc dữ liệu; xác minh token mới thiết lập cơ sở tin cậy.
- Chỉ chấp nhận access token đúng issuer, audience, loại token, chữ ký và thời hạn.
- Dùng claim theo đúng hợp đồng và ý nghĩa; scope, role, subject, tenant và audience có vai trò khác nhau.
- Kết hợp claim đã xác minh với kiểm tra quyền hiện tại và quyền trên từng tài nguyên.
- Khi thiếu dữ liệu tin cậy hoặc không thỏa chính sách, mặc định từ chối truy cập.

