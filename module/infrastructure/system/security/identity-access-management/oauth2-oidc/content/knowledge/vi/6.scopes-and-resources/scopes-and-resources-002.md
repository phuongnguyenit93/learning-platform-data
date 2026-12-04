# Quyền yêu cầu khác quyền thực sự được cấp

Trong OAuth 2.0, client gửi yêu cầu về những quyền nó muốn có, thường được biểu diễn bằng tham số `scope`. Yêu cầu này chỉ là đề xuất cho authorization server xem xét. Authorization server có thể cấp toàn bộ, cấp một phần, áp dụng scope mặc định hoặc từ chối yêu cầu theo chính sách, cấu hình client, danh tính người dùng và consent. Vì vậy, **scope client yêu cầu không tự động trở thành quyền đã được cấp**.

Ngay cả khi access token chứa một scope đã được cấp, điều đó cũng chưa có nghĩa người gọi được thao tác trên mọi tài nguyên. Resource server còn phải kiểm tra token có dành cho API đó hay không, quyền có bao gồm hành động được yêu cầu không, và chủ thể có được phép thao tác trên đối tượng cụ thể theo chính sách nghiệp vụ hay không. Một scope như `orders.read` có thể cho phép đọc đơn hàng nói chung, nhưng không nhất thiết cho phép người dùng A đọc đơn hàng riêng của người dùng B.

Để thiết kế authorization an toàn, cần phân biệt bốn lớp: **quyền client yêu cầu**, **quyền authorization server chấp thuận**, **quyền được thể hiện trong token**, và **quyết định cho phép hành động trên tài nguyên cụ thể của API**. Các lớp này phối hợp với nhau nhưng không thể thay thế nhau.

## Scope là yêu cầu về phạm vi truy cập

Scope là các chuỗi định danh phạm vi quyền mà client gửi trong authorization request hoặc token request. OAuth 2.0 không quy định một danh mục scope nghiệp vụ dùng chung cho mọi API. Authorization server và resource server thống nhất ý nghĩa của các scope trong hệ thống cụ thể.

Ví dụ một ứng dụng quản lý đơn hàng có thể yêu cầu:

```http
GET /authorize?response_type=code
    &client_id=order-portal
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20orders.read%20orders.write
    &state=... 
```

Các giá trị có thể được hiểu như sau:

| Scope | Ý nghĩa ví dụ |
| --- | --- |
| `openid` | Yêu cầu xác thực theo OpenID Connect và ID token. |
| `profile` | Yêu cầu một số claim hồ sơ người dùng theo OIDC. |
| `orders.read` | Yêu cầu khả năng đọc dữ liệu đơn hàng theo hợp đồng của API. |
| `orders.write` | Yêu cầu khả năng tạo hoặc cập nhật đơn hàng theo hợp đồng của API. |

`openid`, `profile`, `email`, `address` và `phone` là các scope được OIDC định nghĩa. Các tên như `orders.read`, `payments.refund` hoặc `calendar.events` là ví dụ scope do hệ thống/API đặt ra. Client không nên tự suy đoán rằng hai provider dùng cùng một tên scope thì chắc chắn có cùng ngữ nghĩa.

Scope thường được gửi dưới dạng danh sách chuỗi phân tách bằng dấu cách. Giá trị scope có phân biệt chữ hoa và chữ thường theo OAuth. Client nên coi scope nghiệp vụ là giá trị opaque: gửi và đọc theo hợp đồng của provider, không tự diễn giải tên scope bằng cách tách chuỗi hoặc suy ra quyền từ hậu tố nếu không có đặc tả quy định.

Một scope có thể biểu thị quyền rộng hoặc hẹp tùy thiết kế. `orders.read` có thể áp dụng cho mọi đơn hàng mà subject có quyền truy cập; `orders.read.own` có thể là một scope riêng chỉ cho đơn của chính subject. Tuy nhiên, không nên dựa vào cách đặt tên để bảo đảm giới hạn dữ liệu. Resource server vẫn phải thực thi kiểm tra quyền trên từng tài nguyên.

## Bốn lớp từ yêu cầu đến quyền thực thi

Quy trình cấp quyền có thể được nhìn thành bốn lớp liên tiếp:

1. **Client yêu cầu scope.** Ứng dụng đề nghị quyền cần cho tính năng đang thực hiện. Client có thể gửi nhiều scope hơn mức cần thiết do thiết kế kém hoặc do một số tính năng tùy chọn.
2. **Authorization server quyết định grant.** Server xét loại client, grant type, policy, quyền của người dùng, consent, quản trị viên phê duyệt và các giới hạn của resource. Server có thể từ chối hoặc chỉ chấp thuận một tập con.
3. **Token thể hiện quyền được cấp.** Access token được phát hành theo grant đã được chấp thuận. Tùy định dạng và profile, quyền có thể nằm trong trường `scope`, claim tương đương hoặc được tra cứu qua introspection. Không phải access token nào cũng là JWT hoặc có cấu trúc claim giống nhau.
4. **Resource server quyết định hành động.** API xác minh token, audience, thời hạn, scope/entitlement cần thiết, sau đó kiểm tra quyền trên bản ghi, tenant và ngữ cảnh nghiệp vụ trước khi thực hiện.

```mermaid
flowchart TD
    A[Client đề nghị scope] --> B[Authorization server đánh giá policy]
    B --> C{Quyền có được chấp thuận?}
    C -- Từ chối --> D[Không cấp token hoặc trả lỗi]
    C -- Cấp một phần/toàn bộ --> E[Phát hành access token theo grant]
    E --> F[Client gửi token đến đúng API]
    F --> G[Resource server xác minh token và audience]
    G --> H{Token có scope/entitlement phù hợp?}
    H -- Không --> I[Từ chối hành động]
    H -- Có --> J[Kiểm tra quyền trên tài nguyên và ngữ cảnh]
    J --> K{Policy nghiệp vụ cho phép?}
    K -- Không --> L[Từ chối truy cập đối tượng]
    K -- Có --> M[Thực hiện hành động]
```

Ví dụ, client yêu cầu `orders.read orders.write`, nhưng người dùng chỉ được chấp thuận `orders.read`. Authorization server phát hành access token có quyền đọc. Nếu client vẫn cố gọi API cập nhật đơn hàng, resource server phải từ chối vì token không có quyền ghi. Nếu token có `orders.read`, API vẫn phải kiểm tra đơn hàng có thuộc tenant hoặc phạm vi dữ liệu mà người dùng được phép xem hay không.

## Authorization server quyết định quyền được cấp

Authorization server không chỉ chuyển nguyên văn scope mà client gửi vào token. Nó áp dụng các giới hạn và chính sách liên quan:

- **Client registration:** client có được phép dùng grant type, resource, scope và phương thức xác thực đang yêu cầu hay không.
- **Resource và API:** scope có tồn tại và có được phép cấp cho client ở resource đích hay không.
- **Danh tính người dùng:** người dùng có tài khoản hợp lệ, thuộc tổ chức/tenant cần thiết và có entitlement tương ứng hay không.
- **Consent:** người dùng hoặc quản trị viên đã chấp thuận quyền cần thiết chưa, hoặc chính sách có cho phép bỏ qua màn hình consent trong trường hợp first-party/pre-approved hay không.
- **Policy tổ chức:** vai trò, nhóm, trạng thái tài khoản, thiết bị, vị trí, mức xác thực hoặc điều kiện rủi ro có giới hạn việc cấp quyền không.
- **Giới hạn grant hiện có:** refresh token hoặc authorization grant ban đầu đã được cấp những quyền nào.

Do đó, hai người dùng có thể đăng nhập cùng một client và gửi cùng một scope request nhưng nhận được các quyền khác nhau. Một nhân viên hỗ trợ có thể được cấp `tickets.read`, còn quản trị viên có thể được cấp thêm `tickets.assign`. Một tài khoản bị khóa hoặc chưa hoàn tất quy trình xác minh có thể không được cấp scope nhạy cảm.

Authorization server cũng có thể dùng scope mặc định khi client không gửi tham số `scope`, nếu chính sách và đặc tả cho phép. Không nên coi việc bỏ trống scope là yêu cầu quyền tối thiểu hoặc là yêu cầu không có quyền. Client cần biết rõ hành vi mặc định của provider và không dựa vào giả định.

### Consent là một đầu vào của quyết định cấp quyền

Consent thể hiện sự chấp thuận của người dùng hoặc quản trị viên đối với quyền mà ứng dụng muốn sử dụng. Nó có thể được thể hiện qua màn hình cấp quyền, chính sách admin consent hoặc cấu hình phê duyệt trước. Một số ứng dụng nội bộ có thể dùng consent đã được quản trị viên phê duyệt; một số ứng dụng bên thứ ba phải hiển thị nội dung quyền cho từng người dùng.

Consent không phải là access token và cũng không thay thế quyết định của authorization server. Người dùng có thể chấp thuận một yêu cầu nhưng server vẫn giới hạn scope do policy, hoặc từ chối do tài khoản không đủ điều kiện. Ngược lại, một số scope có thể được cấp theo policy mà không cần hiển thị màn hình consent riêng. Client phải dựa vào kết quả giao thức và token được phát hành, không tự suy ra quyền từ việc người dùng đã bấm nút đồng ý.

Giao diện consent nên mô tả tác vụ bằng ngôn ngữ dễ hiểu. Ví dụ, “xem đơn hàng” và “thay đổi trạng thái đơn hàng” dễ đánh giá hơn một danh sách tên kỹ thuật không có giải thích. Hãy xin quyền tối thiểu cần thiết và giải thích lý do nếu ứng dụng cần quyền nhạy cảm.

## Cách nhận biết scope thực sự được cấp

Trong OAuth 2.0, access token response có thể chứa tham số `scope`. Theo RFC 6749, nếu scope được cấp giống với scope client yêu cầu thì server có thể bỏ trường này trong phản hồi; nếu scope được cấp khác scope được yêu cầu, phản hồi phải nêu scope thực tế được cấp. Khi client không gửi scope, server có thể áp dụng giá trị mặc định theo chính sách.

Ví dụ client yêu cầu `orders.read orders.write`, nhưng server chỉ cấp `orders.read`. Phản hồi token có thể là:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "eyJ...example",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "orders.read"
}
```

Client phải dùng kết quả scope thực tế để điều chỉnh giao diện và tính năng. Nếu ứng dụng cần quyền ghi để hoàn tất tác vụ, nó có thể giải thích cho người dùng và khởi tạo quy trình yêu cầu quyền bổ sung theo chính sách. Client không được tự coi `orders.write` đã được cấp chỉ vì nó từng xuất hiện trong authorization request.

Nếu scope được cấp trùng hoàn toàn với scope yêu cầu, phản hồi có thể không có trường `scope`; khi đó client có thể hiểu theo quy tắc OAuth rằng scope không đổi. Tuy nhiên, khi triển khai với provider cụ thể, client cần tuân theo profile và tài liệu của provider, đồng thời xử lý trường hợp scope mặc định nếu request không chỉ định scope.

Scope trong token có thể được biểu diễn khác nhau tùy loại token và profile. Một JWT access token có thể có claim `scope` chứa chuỗi scope phân tách bằng dấu cách. Introspection response có thể trả trường `scope`. Một opaque token không thể được client đọc trực tiếp; chỉ resource server có thể tra cứu trạng thái và thuộc tính qua introspection hoặc cơ chế nội bộ. Client không nên tự giải mã token opaque hoặc dựa vào định dạng JWT nếu hợp đồng không quy định.

## Phân biệt quyền trong ID token và access token

OIDC định nghĩa scope phục vụ xác thực và lấy claim người dùng. `openid` yêu cầu OIDC; `profile`, `email`, `address` và `phone` yêu cầu các nhóm claim tương ứng. Các scope này không mặc nhiên cấp quyền gọi API nghiệp vụ.

| Thành phần | Mục đích | Dùng để quyết định quyền API? |
| --- | --- | --- |
| ID token | Cho OIDC client biết issuer đã xác thực subject nào và các thông tin xác thực liên quan. | Không. ID token dành cho client, audience thường là client_id. |
| Access token | Cho phép client gọi resource server trong phạm vi token được cấp. | Có, cùng với kiểm tra audience và policy nghiệp vụ của API. |
| UserInfo response | Cung cấp claim người dùng qua UserInfo endpoint bằng access token phù hợp. | Không tự cấp quyền nghiệp vụ; dữ liệu trả về là thông tin danh tính/hồ sơ. |
| Consent record | Ghi nhận quyết định chấp thuận theo chính sách provider. | Là một đầu vào của quyết định cấp quyền, không phải bằng chứng thay access token. |

Client không được gửi ID token đến API thay cho access token. API cũng không nên chấp nhận một ID token chỉ vì nó có chữ ký hợp lệ; audience và mục đích của ID token khác với access token. Nếu API cần danh tính người dùng, nó phải dùng access token có profile phù hợp và quy tắc xác thực riêng của resource server.

## Resource, audience và scope phối hợp với nhau

Scope mô tả loại hành động được yêu cầu hoặc cấp; resource/audience xác định nơi token được dùng. Hai khái niệm này bổ sung cho nhau.

Ví dụ, một nền tảng có hai API:

| Resource | Scope | Hành động ví dụ |
| --- | --- | --- |
| `https://api.example.com/orders` | `orders.read` | Đọc đơn hàng được phép truy cập. |
| `https://api.example.com/orders` | `orders.write` | Tạo hoặc cập nhật đơn hàng theo policy. |
| `https://api.example.com/payments` | `payments.read` | Xem trạng thái thanh toán. |
| `https://api.example.com/payments` | `payments.refund` | Hoàn tiền khi thỏa điều kiện nghiệp vụ. |

Một token có scope `payments.refund` nhưng audience dành cho API orders không nên được API payments chấp nhận. Tương tự, token có audience đúng nhưng thiếu scope yêu cầu cũng phải bị từ chối. API nên kiểm tra cả hai.

RFC 8707 định nghĩa Resource Indicators để client chỉ rõ resource đích bằng tham số `resource` trong authorization hoặc token request theo profile áp dụng. Một số nhà cung cấp dùng tham số audience riêng hoặc cấu hình resource ở client. Không nên giả định mọi provider hỗ trợ cùng tham số. Dù dùng cơ chế nào, resource server phải xác minh token được phát hành cho chính resource của nó.

Khi một client gọi nhiều API, nên cấp token riêng theo từng resource/audience nếu kiến trúc provider hỗ trợ. Điều này giới hạn tác động khi token bị lộ: token dành cho API đơn hàng không thể được tái sử dụng ở API thanh toán. Tránh tạo một token có audience quá rộng chỉ để giảm số lần lấy token.

## Scope chưa thay thế kiểm tra quyền trên từng tài nguyên

Scope thường biểu diễn quyền ở mức API hoặc nhóm hành động. Quyết định truy cập cuối cùng còn phụ thuộc dữ liệu và ngữ cảnh. Resource server có thể cần kiểm tra:

- **Subject:** người dùng hoặc workload đại diện trong access token là ai.
- **Tenant/organization:** subject có thuộc tổ chức sở hữu tài nguyên không.
- **Ownership:** subject có sở hữu bản ghi hoặc được chia sẻ quyền truy cập không.
- **Role/entitlement:** subject có vai trò nghiệp vụ hoặc quyền được cấp nội bộ không.
- **Resource state:** đối tượng có đang ở trạng thái cho phép thao tác không, ví dụ đơn hàng chưa hoàn tất mới có thể hủy.
- **Context:** hành động có thỏa điều kiện về thời gian, mức xác thực, thiết bị, rủi ro hoặc quy trình phê duyệt không.

Ví dụ API nhận yêu cầu `GET /orders/4821`. Access token hợp lệ có audience orders và scope `orders.read`. API vẫn truy vấn quyền sở hữu hoặc quan hệ chia sẻ của subject với đơn hàng 4821. Nếu đơn hàng thuộc tenant khác và không có quyền truy cập liên tổ chức, API phải từ chối. Việc scope đúng không làm mất hiệu lực kiểm tra cách ly tenant.

Với thao tác nhạy cảm như hoàn tiền, có thể cần scope `payments.refund`, vai trò `finance-approver`, giới hạn số tiền và bước phê duyệt bổ sung. Scope cho biết client có thể yêu cầu chức năng; policy nghiệp vụ xác định người gọi có được thực hiện giao dịch cụ thể hay không.

## Quyền delegated và quyền của ứng dụng

Không phải access token nào cũng đại diện cho cùng một loại chủ thể. Trong luồng delegated như Authorization Code, client gọi API thay mặt người dùng; token thường gắn với subject người dùng cùng client và các quyền được cấp. Trong Client Credentials, client gọi API bằng danh tính của chính workload/ứng dụng, không có người dùng đang đăng nhập.

| Loại quyền | Chủ thể đại diện | Ví dụ |
| --- | --- | --- |
| Delegated permission | Người dùng thông qua client | Ứng dụng đọc lịch của người dùng đã đăng nhập. |
| Application permission | Chính ứng dụng/workload | Dịch vụ đồng bộ đọc danh mục dùng chung theo quyền máy chủ cấp. |

Tên scope có thể trông giống nhau nhưng ý nghĩa và điều kiện cấp khác nhau theo grant type. API cần phân biệt token có subject người dùng với token của workload, dựa trên claim/profile đã được định nghĩa và xác minh. Không nên coi token Client Credentials là token người dùng chỉ vì nó có một claim định danh client.

Đối với application permission, consent hoặc phê duyệt có thể do quản trị viên tổ chức thực hiện thay vì từng người dùng. Quyền của workload nên được giới hạn chặt, gắn với resource cần thiết và kiểm soát bằng danh tính workload, khóa/chứng thư hoặc credential được bảo vệ.

## Quyền trong refresh token và vòng đời grant

Refresh token cho phép client yêu cầu access token mới theo authorization grant đã cấp. Nó không phải cách để client tự mở rộng quyền. Theo OAuth 2.0, scope trong refresh request không được vượt quá scope ban đầu đã được cấp; client có thể yêu cầu phạm vi hẹp hơn. Nếu client bỏ qua scope trong refresh request, server thường giữ phạm vi gắn với refresh token theo quy tắc áp dụng.

Ví dụ ban đầu client được cấp `orders.read orders.write`. Sau đó client có thể yêu cầu refresh token mới chỉ với `orders.read` nếu authorization server hỗ trợ downscoping. Client không thể gửi `payments.refund` trong refresh request để tự mở rộng quyền nếu grant ban đầu không có quyền đó.

Khi quyền người dùng thay đổi, consent bị thu hồi hoặc client bị vô hiệu hóa, authorization server có thể thu hồi grant/refresh token theo chính sách. Resource server cũng cần hiểu giới hạn của access token đã phát hành: JWT access token tự xác minh có thể tiếp tục hợp lệ đến thời điểm hết hạn nếu API không có cơ chế kiểm tra trạng thái thu hồi. Thời hạn token ngắn, introspection, denylist hoặc cơ chế đồng bộ sự kiện thu hồi có thể được dùng tùy yêu cầu.

Client cần xử lý các tình huống refresh thất bại như `invalid_grant`, token bị thu hồi, consent không còn hiệu lực hoặc phiên đăng nhập hết hạn. Khi cần quyền mới, hãy thực hiện authorization request theo quy trình tương ứng để người dùng/quản trị viên xem xét lại; không thử lặp refresh token với scope rộng hơn.

## Yêu cầu quyền tối thiểu và cấp quyền tăng dần

Client nên xin đúng quyền cần cho tác vụ hiện tại. Xin mọi scope ngay lần đăng nhập đầu có thể khiến người dùng khó hiểu, làm giảm tỷ lệ consent và tăng hậu quả nếu token bị lộ. Một cách tiếp cận là **incremental authorization**: bắt đầu với quyền cơ bản, sau đó chỉ yêu cầu quyền bổ sung khi người dùng bật một tính năng cần quyền đó.

Ví dụ ứng dụng lịch:

1. Khi đăng nhập, ứng dụng chỉ yêu cầu `openid profile` để xác thực và hiển thị tên người dùng.
2. Khi người dùng bật đồng bộ lịch, ứng dụng yêu cầu `calendar.read` và giải thích dữ liệu nào sẽ được đọc.
3. Nếu người dùng bật tính năng tạo sự kiện, ứng dụng yêu cầu thêm `calendar.write`.
4. Nếu người dùng từ chối quyền ghi, ứng dụng vẫn có thể cho họ dùng các chức năng chỉ cần đọc.

Không phải provider nào cũng hỗ trợ incremental authorization theo cùng cách. Có provider yêu cầu tương tác consent lại, có provider dùng tham số hoặc policy riêng. Client cần xử lý trường hợp scope mới không được cấp và giữ tính năng ở trạng thái phù hợp. Không nên làm hỏng toàn bộ phiên đăng nhập chỉ vì một quyền tùy chọn bị từ chối.

Resource server cũng nên áp dụng least privilege: tách scope đọc và ghi, tránh scope quản trị quá rộng, giới hạn token theo audience, thời hạn và subject, đồng thời kiểm tra quyền ở mức bản ghi. Khi một tính năng không còn cần quyền, ứng dụng nên dừng sử dụng scope đó và theo quy trình thu hồi hoặc cấp lại token hẹp hơn nếu hệ thống hỗ trợ.

## Mã lỗi và phản hồi khi quyền không đủ

OAuth định nghĩa một số lỗi ở authorization/token endpoint, ví dụ `invalid_scope` khi scope yêu cầu không hợp lệ hoặc không được chấp nhận. Resource server có thể trả `401 Unauthorized` khi token thiếu, sai, hết hạn hoặc không hợp lệ; với bearer token, phản hồi có thể dùng `WWW-Authenticate` và mã lỗi theo RFC 6750. Khi token hợp lệ nhưng không đủ quyền, API thường trả `403 Forbidden` hoặc mã lỗi nghiệp vụ tương ứng theo hợp đồng.

Client cần phân biệt:

| Tình huống | Cách hiểu và xử lý |
| --- | --- |
| Authorization server trả `invalid_scope` | Scope yêu cầu không được hỗ trợ/không hợp lệ theo chính sách. Kiểm tra cấu hình và tài liệu, không tự thử scope rộng hơn. |
| Token response cấp scope ít hơn yêu cầu | Tính năng cần scope bị thiếu phải được ẩn/khóa hoặc yêu cầu quyền bổ sung theo quy trình. |
| API trả `401` vì token không hợp lệ | Lấy token mới hoặc yêu cầu xác thực lại khi phù hợp; không lặp vô hạn với cùng token. |
| API trả `403` vì thiếu scope | Hiển thị rằng tài khoản/client chưa được cấp quyền cần thiết; chỉ yêu cầu quyền bổ sung nếu có căn cứ nghiệp vụ. |
| Token có scope nhưng API từ chối bản ghi | Đây có thể là quyết định đúng do tenant, ownership hoặc trạng thái tài nguyên; không nên coi là lỗi cấp scope. |

Không đưa access token, refresh token, authorization code hoặc dữ liệu cá nhân nhạy cảm vào thông báo lỗi/log. Log nên có correlation ID, loại lỗi và ngữ cảnh không nhạy cảm đủ để điều tra.

## Tình huống tổng hợp: đọc và cập nhật đơn hàng

Một ứng dụng web cho phép nhân viên xem và cập nhật đơn hàng. Nhân viên A chỉ có quyền đọc, nhân viên B có quyền cập nhật đơn trong chi nhánh của mình.

1. Client gửi yêu cầu OIDC Authorization Code + PKCE với `openid profile orders.read orders.write`.
2. Authorization server xác thực người dùng, kiểm tra client và policy. Với nhân viên A, server chỉ cấp `openid profile orders.read`; với nhân viên B, server có thể cấp cả hai scope nếu consent/policy cho phép.
3. Token response phản ánh scope được cấp. Client lưu trạng thái quyền để điều chỉnh giao diện, nhưng không dùng trạng thái giao diện làm cơ chế bảo vệ.
4. Khi gọi API, client gửi access token đến audience của API orders. API xác minh chữ ký hoặc introspection, issuer, audience, thời hạn và scope.
5. Với yêu cầu đọc, API kiểm tra nhân viên có quyền xem đơn hàng thuộc chi nhánh của mình. Với yêu cầu cập nhật, API còn yêu cầu `orders.write`, vai trò phù hợp và trạng thái đơn cho phép thay đổi.
6. Nếu nhân viên A gọi endpoint cập nhật, API từ chối vì token thiếu scope ghi. Nếu nhân viên B có scope ghi nhưng cố cập nhật đơn của chi nhánh khác, API vẫn từ chối do policy dữ liệu.

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant C as Web client
    participant AS as Authorization server
    participant API as Orders API
    U->>C: Đăng nhập và mở chức năng đơn hàng
    C->>AS: Yêu cầu openid, orders.read, orders.write
    AS->>AS: Xác thực, kiểm tra policy và consent
    AS-->>C: Token với scope thực tế được cấp
    C->>API: GET /orders/4821 với access token
    API->>API: Kiểm tra token, audience, scope và quyền trên đơn hàng
    API-->>C: Dữ liệu nếu policy cho phép
    C->>API: PATCH /orders/4821 với access token
    API->>API: Kiểm tra orders.write và policy cập nhật
    API-->>C: Cho phép hoặc từ chối
```

Tình huống cho thấy scope là một lớp trong quyết định truy cập. Client đề nghị quyền; authorization server quyết định grant; access token mang quyền được cấp; resource server quyết định hành động trên tài nguyên theo chính sách của nó.

## Những lỗi thiết kế thường gặp

- **Coi scope request là quyền đã được cấp.** Luôn đọc kết quả token/authorization theo đặc tả và xử lý trường hợp scope bị thu hẹp hoặc bị từ chối.
- **Coi consent là bảo đảm API sẽ cho phép.** Consent chỉ là một đầu vào của quá trình cấp quyền; API vẫn kiểm tra token và policy.
- **Dùng ID token để gọi API.** ID token dành cho OIDC client; API cần access token có audience dành cho resource server.
- **Coi scope là kiểm tra quyền trên từng bản ghi.** API phải kiểm tra ownership, tenant, vai trò và trạng thái tài nguyên.
- **Dùng một scope quá rộng cho mọi hành động.** Tách quyền đọc, ghi, quản trị và thao tác nhạy cảm; cấp đúng nhu cầu.
- **Coi `scopes_supported` là danh sách scope đã cấp cho client.** Metadata chỉ mô tả khả năng server; client registration và policy vẫn có thể giới hạn.
- **Tự mở rộng quyền khi refresh.** Refresh token không cho phép vượt grant ban đầu; quyền mới cần authorization flow và policy tương ứng.
- **Không phân biệt quyền delegated và application.** API phải biết token đại diện cho người dùng hay workload để áp dụng đúng policy.
- **Cho rằng token có scope đúng thì dùng được ở mọi API.** Kiểm tra audience/resource và chỉ chấp nhận token dành cho API hiện tại.

Khi thiết kế luồng OAuth/OIDC, hãy ghi rõ scope client được phép yêu cầu, policy nào quyết định grant, cách nhận biết scope thực tế trong token và cách resource server kiểm tra quyền trên dữ liệu. Việc tách bạch các bước này giúp giao diện phản ánh đúng quyền được cấp, API không dựa vào giả định từ client, và hệ thống duy trì nguyên tắc quyền tối thiểu trên cả token lẫn tài nguyên.
