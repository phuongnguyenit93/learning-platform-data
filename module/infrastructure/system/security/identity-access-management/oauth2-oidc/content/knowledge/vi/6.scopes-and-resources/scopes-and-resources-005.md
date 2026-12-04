# Audience khác scope

Trong OAuth 2.0, **audience** và **scope** mô tả hai khía cạnh khác nhau của access token. Audience cho biết token được phát hành để resource server hoặc API nào tiếp nhận. Scope mô tả nhóm quyền mà client được cấp khi truy cập tài nguyên. Một token chỉ phù hợp khi được gửi đến đúng nơi nhận và có đủ quyền cho hành động đang yêu cầu.

Ví dụ, một ứng dụng đặt hàng có thể nhận access token với audience `https://api.example.com/orders` và scope `orders.read`. Audience cho biết token dành cho Orders API; scope cho biết token được phép đọc đơn hàng theo chính sách của API. Nếu token có `orders.read` nhưng audience chỉ đến Billing API, Orders API phải từ chối token. Nếu audience đúng Orders API nhưng token chỉ có `orders.read`, API cũng phải từ chối thao tác xóa đơn hàng.

OAuth 2.0 tập trung vào ủy quyền; OpenID Connect (OIDC) bổ sung xác thực người dùng. Trong OIDC, ID token có audience là client đã yêu cầu xác thực, còn access token có audience hướng đến resource server. Vì vậy, cần phân biệt audience của ID token với audience của access token khi xác minh từng loại token.

## 1. Audience và scope trả lời hai câu hỏi khác nhau

Khi một client yêu cầu access token, authorization server cần xác định token được cấp cho tài nguyên nào và quyền nào được phép. Hai thông tin này không thể thay thế cho nhau:

| Khái niệm | Câu hỏi | Ví dụ | Thành phần kiểm tra chính |
|---|---|---|---|
| Audience (`aud`) | Token được gửi đến resource server/API nào? | `orders-api` hoặc `https://api.example.com/orders` | Resource server xác minh token có dành cho chính API đó không. |
| Scope (`scope`) | Token được phép thực hiện nhóm hành động nào? | `orders.read`, `orders.write` | Resource server kiểm tra quyền cần thiết cho endpoint/hành động. |

Audience xác định **nơi nhận**; scope xác định **phạm vi quyền**. Có thể hình dung access token như một thẻ truy cập: audience là cổng hoặc khu vực mà thẻ được chấp nhận, còn scope là những việc chủ thẻ được phép làm bên trong khu vực đó. Thẻ hợp lệ ở khu vực này không có nghĩa người giữ thẻ được làm mọi việc.

Scope không nhất thiết ánh xạ trực tiếp một-một với URL, HTTP method hoặc một bản ghi dữ liệu. Một scope như `orders.read` có thể cho phép đọc nhiều loại thông tin đơn hàng, trong khi API vẫn cần kiểm tra người dùng có quyền xem đơn hàng cụ thể hay không. Tương tự, audience thường xác định một resource server hoặc nhóm endpoint; nó không mô tả chi tiết từng thao tác.

## 2. Scope: quyền client yêu cầu và được cấp

Trong OAuth 2.0, tham số `scope` cho biết quyền mà client muốn có. Giá trị thường là danh sách các chuỗi phân tách bằng dấu cách; các chuỗi scope có tính phân biệt chữ hoa/chữ thường. Ý nghĩa của từng scope do authorization server và resource server thống nhất trong hệ thống.

Ví dụ:

```text
scope=orders.read orders.write profile
```

Trong ví dụ này, client yêu cầu đọc đơn hàng, ghi/cập nhật đơn hàng và nhận một số thông tin hồ sơ theo định nghĩa của nhà cung cấp. Đây là yêu cầu, không phải quyết định cấp quyền cuối cùng. Authorization server có thể:

- Cấp tất cả scope được yêu cầu nếu client, người dùng và chính sách đều cho phép.
- Chỉ cấp một phần scope, ví dụ chỉ `orders.read`.
- Từ chối yêu cầu hoặc yêu cầu người dùng hoàn tất consent.
- Giới hạn scope theo loại client, tài nguyên, tenant, trạng thái người dùng hoặc chính sách quản trị.

Client phải sử dụng quyền thực tế được cấp trong phản hồi token. Không được giả định rằng scope trả về luôn giống hệt scope yêu cầu. Nếu quyền cần thiết không được cấp, ứng dụng phải thông báo hoặc xử lý theo nghiệp vụ, không tự coi quyền đã có.

### Scope tối thiểu

Nguyên tắc least privilege yêu cầu client chỉ xin các quyền cần cho tác vụ hiện tại. Ví dụ, màn hình danh sách đơn hàng chỉ cần `orders.read`; không nên xin `orders.write`, `orders.delete` hoặc quyền quản trị nếu không có chức năng tương ứng. Quyền càng rộng thì thiệt hại tiềm tàng càng lớn khi token bị đánh cắp hoặc ứng dụng bị xâm phạm.

Một số hệ thống dùng scope theo nhóm chức năng (`orders.read`, `orders.write`), số khác dùng scope theo tài nguyên (`documents`) hoặc kết hợp nhiều cấp. Tên scope không tự mang ý nghĩa bảo mật chung cho mọi nhà cung cấp. Các bên phải định nghĩa rõ scope cấp quyền gì, áp dụng trên tài nguyên nào, có giới hạn theo chủ thể hay tenant không và hành vi nào cần kiểm tra thêm.

## 3. Audience: token được phát hành cho resource server nào?

Audience là bên nhận dự kiến của token. Với JWT, thông tin này thường nằm trong claim `aud`. Resource server phải xác minh audience có chứa định danh của chính nó trước khi chấp nhận token. Giá trị audience có thể là một chuỗi hoặc danh sách chuỗi tùy định dạng token và tiêu chuẩn áp dụng.

Ví dụ payload access token JWT mang tính minh họa:

```json
{
  "iss": "https://id.example.com",
  "sub": "user-2481",
  "aud": "https://api.example.com/orders",
  "client_id": "orders-web",
  "scope": "orders.read",
  "exp": 1796400000,
  "iat": 1796396400
}
```

Trong ví dụ, token được phát hành bởi issuer `https://id.example.com`, dành cho Orders API và có scope `orders.read`. API cần xác minh chữ ký hoặc cơ chế xác thực token tương ứng, issuer, audience, thời hạn và scope trước khi xử lý yêu cầu. Các claim trong ví dụ không có nghĩa mọi access token đều là JWT hoặc đều chứa chính xác các trường này.

Access token có thể là:

- **JWT/self-contained token:** resource server có thể xác minh chữ ký bằng khóa tin cậy và kiểm tra claim theo profile token được áp dụng. Claim `aud` thường thể hiện resource server dự kiến.
- **Opaque token:** token không cho client hoặc resource server biết trực tiếp nội dung. Resource server có thể dùng introspection hoặc cơ chế tra cứu được authorization server hỗ trợ để xác định trạng thái, audience và quyền.

Không được mặc định mọi access token đều có thể giải mã và đọc claim. Client thường xem access token như một chuỗi opaque và gửi đến resource server được chỉ định. Chỉ resource server hoặc thành phần được ủy quyền mới quyết định cách xác minh token theo hợp đồng của hệ thống.

## 4. Audience của ID token khác audience của access token

OIDC sử dụng ID token để chuyển bằng chứng xác thực từ OpenID Provider đến client. Do đó, `aud` của ID token phải nhận diện OIDC client đã gửi Authentication Request. Ngược lại, access token dùng để gọi API nên audience của nó phải nhận diện resource server/API được phép nhận token.

| Token | Audience thường hướng đến | Bên xác minh | Mục đích |
|---|---|---|---|
| ID token | OIDC client (`client_id`) | Client | Xác minh kết quả xác thực người dùng và tạo phiên đăng nhập. |
| Access token | Resource server/API | Resource server | Cho phép truy cập tài nguyên trong phạm vi quyền được cấp. |

Ví dụ, ứng dụng `orders-web` nhận ID token có `aud` là `orders-web`, đồng thời nhận access token có `aud` là `orders-api`. Ứng dụng xác minh ID token cho chính nó; Orders API xác minh access token cho API. Nếu ứng dụng gửi ID token đến Orders API, API phải từ chối vì token không được phát hành cho API. Nếu ứng dụng gửi access token đến một API khác, API đó cũng phải từ chối khi audience không khớp.

Việc chữ ký hợp lệ không làm token phù hợp với mọi nơi nhận. Một token do issuer đáng tin cậy phát hành vẫn có thể bị dùng sai nếu resource server không kiểm tra audience. Đây là lý do kiểm tra `aud` phải gắn với định danh resource server cụ thể, không chỉ kiểm tra token có chữ ký đúng.

## 5. Chọn resource và yêu cầu token cho đúng API

Một hệ thống có thể có nhiều API độc lập, ví dụ Orders API, Billing API và Profile API. Client cần yêu cầu token cho đúng tài nguyên mà nó định gọi. OAuth 2.0 Resource Indicators for OAuth 2.0 (RFC 8707) định nghĩa tham số `resource` để client chỉ ra resource server dự kiến nhận token.

Ví dụ yêu cầu token hoặc yêu cầu ủy quyền có thể chỉ định:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=CODE_VERIFIER&
resource=https%3A%2F%2Fapi.example.com%2Forders&
```

Đây là ví dụ khái niệm. Tham số `resource` có thể được sử dụng ở authorization request hoặc token request tùy grant và quy tắc của RFC 8707; authorization server phải hỗ trợ và áp dụng chính sách tương ứng. Một số nhà cung cấp dùng tham số riêng như `audience`; đó là khác biệt triển khai và không nên mặc định tương đương chuẩn `resource` nếu chưa kiểm tra tài liệu của nhà cung cấp.

Authorization server có thể dùng resource indicator để ràng buộc access token với API được yêu cầu, đặt claim `aud` phù hợp trong JWT hoặc phát hành opaque token có metadata tương đương. Client không được tự sửa claim `aud` hay tự biến một token dành cho API này thành token cho API khác.

### Một token cho nhiều API?

Một số hệ thống cho phép token có nhiều audience, nhưng việc cấp token cho nhiều resource mở rộng phạm vi nơi token có thể được chấp nhận. Nếu token bị đánh cắp, kẻ tấn công có thể thử dùng nó ở nhiều API hơn. Nên ưu tiên token riêng cho từng resource server hoặc nhóm tài nguyên có ranh giới tin cậy tương đồng, trừ khi kiến trúc và chính sách có lý do rõ ràng để dùng nhiều audience.

Nếu một client cần gọi Orders API và Billing API, cách thiết kế thường an toàn hơn là xin token dành cho Orders API với scope cần thiết, sau đó xin token khác dành cho Billing API với scope riêng. Điều này giúp giảm quyền lan truyền, tách biệt audit và thu hồi, đồng thời giới hạn hậu quả nếu một token bị lộ.

## 6. Resource server kiểm tra audience và scope như thế nào?

Resource server không nên chỉ kiểm tra một trong hai. Nó cần xác minh token hợp lệ và dành cho chính API, sau đó kiểm tra scope và các quy tắc ủy quyền của tài nguyên cụ thể.

Một chuỗi kiểm tra điển hình:

1. Nhận access token từ header `Authorization: Bearer` qua kết nối TLS.
2. Xác minh token theo định dạng và cơ chế được hệ thống quy định: chữ ký và claim đối với JWT, hoặc introspection/tra cứu đối với opaque token.
3. Kiểm tra issuer là authorization server tin cậy.
4. Kiểm tra audience có chứa định danh của API hiện tại.
5. Kiểm tra token chưa hết hạn, chưa bị thu hồi theo cơ chế trạng thái được áp dụng và đúng loại token.
6. Kiểm tra scope có quyền cần thiết cho endpoint hoặc hành động.
7. Kiểm tra quyền trên tài nguyên cụ thể: chủ sở hữu, tenant, quan hệ, trạng thái nghiệp vụ và chính sách bổ sung.

Ví dụ ma trận quyết định:

| Audience | Scope | API yêu cầu | Kết quả |
|---|---|---|---|
| `orders-api` | `orders.read` | Đọc đơn hàng | Có thể cho phép nếu các kiểm tra khác đạt. |
| `orders-api` | `orders.read` | Xóa đơn hàng | Từ chối vì thiếu quyền xóa. |
| `billing-api` | `orders.read` | Đọc đơn hàng trên Orders API | Từ chối vì sai audience. |
| `orders-api` | `orders.write` | Ghi/cập nhật đơn hàng | Có thể cho phép nếu quyền trên đơn hàng cụ thể cũng đạt. |
| `orders-api` | Không có scope cần thiết | Đọc đơn hàng | Từ chối vì thiếu quyền. |

Trong ví dụ, “có thể cho phép” nhấn mạnh scope không phải toàn bộ quyết định. API vẫn cần kiểm tra người dùng có quyền xem hoặc cập nhật đúng đơn hàng đó hay không. Ví dụ, `orders.read` không nên cho phép người dùng đọc đơn hàng của tenant khác nếu chính sách yêu cầu cô lập tenant.

Nếu thiếu audience hoặc audience không đúng, resource server phải từ chối token thay vì tự suy đoán dựa trên scope. Nếu thiếu scope, API nên trả lỗi phù hợp, thường là `403 Forbidden`; nếu token không hợp lệ hoặc không dành cho API, phản hồi thường là `401 Unauthorized` theo cách triển khai bearer token và error handling.

## 7. Các tình huống thường gây nhầm lẫn

### Có scope đúng nhưng audience sai

Client nhận token chứa `orders.read`, nhưng token được phát hành cho `billing-api`. Orders API không được chấp nhận token này. Scope mô tả quyền, không chứng minh token được phát hành cho Orders API. Việc chấp nhận có thể tạo ra confused deputy: một API bị dụ dùng token dành cho hệ thống khác.

### Audience đúng nhưng scope không đủ

Token dành cho `orders-api` nhưng chỉ có `orders.read`. Khi client gửi yêu cầu xóa đơn hàng, API từ chối vì token không có quyền cần thiết. Audience đúng không đồng nghĩa quyền đầy đủ.

### Client yêu cầu scope rộng hơn consent được cấp

Client yêu cầu `orders.read orders.write`, nhưng người dùng hoặc chính sách chỉ cho phép `orders.read`. Authorization server có thể cấp một phần quyền. Client phải đọc scope thực tế được cấp và không được suy ra rằng `orders.write` có hiệu lực.

### Một token được nhiều API chấp nhận

Token có nhiều audience hoặc được các API cùng chấp nhận theo cấu hình quá rộng có thể làm tăng phạm vi ảnh hưởng khi bị đánh cắp. Mỗi resource server cần xác định audience riêng, chỉ chấp nhận token dành cho mình và giới hạn quyền theo scope. Không cấu hình một audience chung như `all-apis` nếu không có mô hình tin cậy và kiểm soát rõ ràng.

### Dùng scope thay cho kiểm tra quyền đối tượng

Scope `documents.read` có thể cho phép đọc tài liệu nói chung, nhưng API vẫn cần kiểm tra người dùng có quyền đọc tài liệu có ID cụ thể hay không. Scope không tự ngăn truy cập ngang giữa người dùng, nhóm hoặc tenant. Phải kết hợp kiểm soát truy cập ở cấp đối tượng và nghiệp vụ.

## 8. Những lỗi bảo mật thường gặp và biện pháp phòng vệ

- **Không kiểm tra audience:** token hợp lệ cho API khác bị chấp nhận. Hãy cấu hình định danh audience của từng resource server và từ chối khi không khớp.
- **Coi scope là audience:** API nghĩ có `orders.read` là đủ để nhận token. Hãy kiểm tra cả đích đến lẫn quyền.
- **Cấp scope quá rộng:** token bị lộ có thể thực hiện nhiều hành động. Yêu cầu scope tối thiểu, giới hạn consent và quyền theo client/user/resource.
- **Dùng một token cho nhiều API không cần thiết:** tăng nơi có thể chấp nhận token. Ưu tiên token theo resource và audience hẹp.
- **Tin claim từ token chưa xác minh:** kẻ tấn công có thể sửa `aud` hoặc `scope` nếu chữ ký không được kiểm tra. Xác minh token trước khi đọc claim để ra quyết định.
- **Cho phép API chấp nhận ID token:** audience của ID token hướng đến client. Resource server chỉ nhận access token có audience phù hợp.
- **Bỏ qua quyền ở cấp đối tượng:** scope hợp lệ nhưng người dùng có thể truy cập dữ liệu của người khác. Thực hiện authorization theo chủ sở hữu, tenant và quy tắc nghiệp vụ.
- **Giả định mọi token đều là JWT:** opaque token không thể xác minh bằng cách decode. Dùng cơ chế introspection hoặc xác minh được authorization server quy định.
- **Tự sửa audience phía client:** client không thể tự biến token thành token dành cho API khác. Phải yêu cầu token mới từ authorization server cho resource phù hợp.

## 9. Checklist thiết kế và kiểm tra

Khi thiết kế OAuth 2.0/OIDC cho một ứng dụng hoặc API, hãy xác nhận:

1. Đã xác định resource server nào sẽ nhận token và định danh audience được cấu hình nhất quán giữa authorization server và API chưa?
2. Scope đã được định nghĩa theo hành động cần thiết, có ý nghĩa rõ và tuân theo nguyên tắc quyền tối thiểu chưa?
3. Client có yêu cầu đúng resource bằng cơ chế được authorization server hỗ trợ, chẳng hạn tham số `resource` theo RFC 8707, không?
4. Resource server có xác minh chữ ký/trạng thái token, issuer, audience, thời hạn và loại token trước khi xử lý không?
5. API có kiểm tra scope cần thiết cho từng endpoint và quyền trên đối tượng/tenant cụ thể không?
6. ID token có audience dành cho client và access token có audience dành cho API không? API có từ chối ID token không?
7. Nếu token có nhiều audience, lý do nghiệp vụ và ranh giới tin cậy có được ghi nhận, kiểm soát và kiểm thử không?
8. Client có xử lý trường hợp authorization server chỉ cấp một phần scope hoặc từ chối resource được yêu cầu không?
9. Có kiểm thử các trường hợp scope đúng nhưng audience sai, audience đúng nhưng scope thiếu, token hết hạn, token bị thu hồi và token sai issuer không?

Audience và scope bổ sung cho nhau trong quyết định ủy quyền. Audience giúp resource server xác định token có dành cho mình; scope giúp xác định client được cấp những quyền nào. Chỉ khi token hợp lệ, đúng resource, đủ scope và đáp ứng chính sách ở cấp tài nguyên cụ thể, API mới nên cho phép yêu cầu.
