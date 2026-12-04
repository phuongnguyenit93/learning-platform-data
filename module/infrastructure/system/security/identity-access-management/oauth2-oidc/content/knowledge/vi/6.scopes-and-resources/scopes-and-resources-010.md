# Xử lý thiếu scope và quyền thay đổi theo thời gian

Trong OAuth 2.0, `scope` mô tả phạm vi quyền mà client yêu cầu và Authorization Server có thể cấp cho access token. Tuy nhiên, quyền truy cập thực tế còn phụ thuộc tài nguyên cụ thể, chủ thể đang thực hiện thao tác, chính sách của tổ chức và trạng thái hiện tại của dữ liệu. Một access token từng hợp lệ có thể không còn đủ quyền sau khi người dùng đổi vai trò, bị thu hồi consent, mất quyền với một dự án hoặc tài khoản bị khóa.

Vì vậy, ứng dụng cần xử lý hai tình huống xuyên suốt vòng đời truy cập: token hiện tại không có scope cần thiết và quyền đã cấp thay đổi theo thời gian. Client cần hướng người dùng qua quy trình cấp thêm quyền phù hợp; resource server phải kiểm tra quyền trên từng yêu cầu; Authorization Server phải áp dụng trạng thái và chính sách mới khi cấp hoặc làm mới token. Không có một lần đăng nhập hay một access token nào bảo đảm quyền sẽ giữ nguyên mãi mãi.

## 1. Scope là gì và giới hạn đến đâu?

Scope là một chuỗi định danh quyền do Authorization Server hoặc hệ thống API quy ước. Client đưa scope vào yêu cầu ủy quyền để nêu rõ những gì ứng dụng muốn thực hiện. Ví dụ:

```text
scope=projects.read projects.write files.read
```

Trong ví dụ này, client xin quyền đọc dự án, sửa dự án và đọc tệp. Tên scope không có ý nghĩa phổ quát: `projects.read` ở một hệ thống có thể khác với scope cùng tên ở nhà cung cấp khác. Client và API phải hiểu cùng một hợp đồng scope do nhà cung cấp định nghĩa.

Các giá trị scope phân biệt chữ hoa/chữ thường và được phân tách bằng dấu cách trong tham số `scope`. Scope `openid` có ý nghĩa đặc biệt trong OIDC: nó yêu cầu lớp xác thực danh tính và ID token. Nó không tự cấp quyền đọc hay ghi một API nghiệp vụ. Các scope như `profile` hoặc `email` thường yêu cầu nhóm claim người dùng theo OIDC; quyền API vẫn do hệ thống tài nguyên định nghĩa.

Scope giúp giới hạn quyền được ủy quyền ở mức chức năng hoặc nhóm hành động. Nó không nhất thiết xác định người dùng được thao tác trên mọi đối tượng thuộc nhóm đó. Ví dụ, scope `projects.read` có thể cho phép gọi chức năng đọc dự án, nhưng API vẫn phải kiểm tra người dùng có thuộc nhóm dự án cụ thể hay được chia sẻ dự án đó hay không.

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Scope | Client được yêu cầu thực hiện nhóm hành động nào? | `projects.read`, `projects.write`. |
| Resource indicator | Client đang yêu cầu token để truy cập tài nguyên nào? | Tham số `resource=https://api.example.net/projects` theo RFC 8707. |
| Audience (`aud`) | Token được phát hành cho bên nhận nào? | `https://api.example.net/projects` nếu AS dùng định danh này làm audience. |
| Subject / principal | Ai hoặc workload nào đang được đại diện? | Người dùng có `sub` hoặc dịch vụ nền. |
| Quyền trên đối tượng | Chủ thể có quyền thao tác trên bản ghi cụ thể này không? | Người dùng được xem dự án `P-42` vì là thành viên dự án. |
| Chính sách hiện tại | Thao tác có được phép ở thời điểm này theo quy định hiện hành không? | Dự án đã khóa nên không còn cho sửa. |

Scope cũng không đồng nghĩa với role. Role như `project-admin` thường là vai trò nghiệp vụ trong hệ thống; scope như `projects.write` là quyền mà client được ủy quyền để gọi API. Một hệ thống có thể ánh xạ role sang scope khi phát hành token, nhưng API vẫn cần áp dụng chính sách đối tượng và trạng thái hiện tại. Không nên đưa toàn bộ danh sách role nghiệp vụ vào token rồi mặc định chúng luôn còn hiệu lực.

### Scope được yêu cầu và scope được cấp

Client có thể yêu cầu nhiều scope, nhưng Authorization Server quyết định scope thực tế dựa trên client đã đăng ký, grant, consent, trạng thái người dùng, chính sách tổ chức và tài nguyên đích. Máy chủ có thể cấp ít quyền hơn yêu cầu.

Ví dụ, client yêu cầu `projects.read projects.write`, nhưng người dùng chỉ chấp thuận quyền đọc. Access token được cấp có thể chỉ chứa `projects.read`. Client phải dùng tập quyền thực tế được cấp, không được giả định mọi scope đã yêu cầu đều xuất hiện trong token.

Theo OAuth 2.0, nếu scope được cấp khác với scope yêu cầu, phản hồi token phải nêu trường `scope` để client biết tập quyền đã cấp. Nếu scope được cấp giống hệt scope yêu cầu, trường này có thể được lược bỏ. Khi xử lý phản hồi, client cần áp dụng đúng quy tắc giao thức và hợp đồng của Authorization Server.

## 2. Scope, resource và audience phối hợp với nhau

Scope mô tả quyền; resource indicator giúp client nêu tài nguyên mà access token được yêu cầu sử dụng; audience xác định bên nhận token. Ba yếu tố này bổ sung cho nhau.

Giả sử một ứng dụng làm việc với hai API:

- API dự án: `https://api.example.net/projects`.
- API tệp: `https://api.example.net/files`.

Ứng dụng có thể yêu cầu token cho API dự án với scope `projects.read`, và một token khác cho API tệp với scope `files.read`. Token dành cho API dự án không nên được API tệp chấp nhận chỉ vì nó có chữ ký hợp lệ.

OAuth 2.0 Resource Indicators (RFC 8707) định nghĩa tham số `resource` để client chỉ rõ tài nguyên dự định truy cập trong yêu cầu cấp token. Authorization Server có thể dùng thông tin này để phát hành token giới hạn audience phù hợp, tùy khả năng hỗ trợ và chính sách của nhà cung cấp.

Ví dụ minh họa yêu cầu ủy quyền:

```text
GET /authorize?response_type=code&client_id=work-app&redirect_uri=https%3A%2F%2Fapp.example.net%2Fcallback&scope=openid%20projects.read&resource=https%3A%2F%2Fapi.example.net%2Fprojects&state=...&code_challenge=...&code_challenge_method=S256
```

Đây là ví dụ rút gọn; giá trị thực phải được URL-encode và yêu cầu phải có các tham số bảo vệ cần thiết. `resource` không thay thế `scope`, và client không thể tự quyết định audience được cấp. Authorization Server phải kiểm tra resource có được hỗ trợ và client có được phép xin token cho tài nguyên đó không.

Resource server cần xác minh tối thiểu:

1. Token được phát hành bởi issuer tin cậy.
2. Audience của token bao gồm API hiện tại.
3. Token còn hiệu lực và đúng loại token được API chấp nhận.
4. Scope hoặc quyền tương ứng đủ cho hành động được yêu cầu.
5. Chủ thể có quyền trên tài nguyên cụ thể theo chính sách hiện tại.

Chỉ có scope đúng mà audience sai vẫn phải bị từ chối. Tương tự, audience đúng nhưng thiếu scope cũng không đủ điều kiện gọi API.

## 3. Vì sao client có thể bị thiếu scope?

Một yêu cầu API có thể thiếu quyền vì nhiều nguyên nhân:

- Client chỉ yêu cầu scope tối thiểu cho chức năng ban đầu, nhưng người dùng chuyển sang một chức năng cần quyền cao hơn.
- Authorization Server chỉ cấp một phần scope vì consent, chính sách tổ chức hoặc quyền của người dùng không cho phép cấp toàn bộ.
- Người dùng đã thu hồi consent hoặc quản trị viên thay đổi chính sách cấp quyền.
- Access token được phát hành trước khi người dùng được cấp quyền mới, nên token chưa phản ánh scope mới.
- Client xin token cho sai resource hoặc API nhận token có audience khác.
- Ứng dụng dùng nhầm token, chẳng hạn gửi ID token thay access token, hoặc gửi token của một phiên/tài khoản khác.
- API đã thay đổi hợp đồng quyền hoặc yêu cầu một scope mới cho thao tác nhạy cảm hơn.

Không phải mọi lỗi truy cập đều là thiếu scope. Token hết hạn, chữ ký không hợp lệ, issuer không tin cậy hoặc audience sai là những lỗi khác và cần được xử lý đúng nguyên nhân. Client không nên tự động xin thêm scope khi API thực tế đang từ chối vì token sai issuer hoặc sai audience.

## 4. Resource Server phản hồi khi thiếu scope

Khi access token hợp lệ nhưng không có quyền cần thiết, Resource Server thường trả HTTP `403 Forbidden`. Với Bearer Token, RFC 6750 định nghĩa lỗi `insufficient_scope` và cách truyền thông tin qua header `WWW-Authenticate`.

Ví dụ:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope", scope="projects.write"
Content-Type: application/json

{
  "error": "insufficient_scope",
  "message": "The token does not grant permission to update this project."
}
```

Header có thể nêu scope cần thiết để client hiểu yêu cầu quyền. Nội dung JSON ở ví dụ là quy ước của API; định dạng phản hồi cụ thể có thể khác nhau.

Phân biệt một số trường hợp thường gặp:

| Tình huống | Phản hồi thường dùng | Hành động phù hợp |
|---|---|---|
| Thiếu hoặc token không hợp lệ | `401 Unauthorized`, có thể kèm `error="invalid_token"`. | Client kiểm tra phiên/token và thực hiện xác thực hoặc làm mới token theo quy trình. |
| Token hợp lệ nhưng thiếu scope | `403 Forbidden`, có thể kèm `error="insufficient_scope"` và scope cần thiết. | Client cân nhắc yêu cầu thêm scope qua Authorization Server. |
| Token đúng scope nhưng người dùng không có quyền với bản ghi cụ thể | `403 Forbidden` hoặc `404 Not Found` theo chính sách chống lộ thông tin. | Không xin thêm scope chung; hiển thị kết quả phù hợp hoặc yêu cầu quy trình cấp quyền trên tài nguyên. |
| Token dành cho API khác | Thường từ chối như token không hợp lệ đối với resource server. | Lấy token mới cho đúng resource/audience. |
| Tài nguyên đã bị khóa hoặc chính sách hiện tại cấm thao tác | Thường `403 Forbidden` hoặc mã nghiệp vụ riêng. | Thông báo trạng thái; không lặp lại yêu cầu token nếu scope không phải nguyên nhân. |

API nên trả thông tin đủ để client xử lý nhưng không tiết lộ dữ liệu nội bộ, quy tắc chống gian lận hoặc thông tin về tài nguyên mà người gọi không được phép biết. Không nên trả về danh sách đầy đủ role, user khác hoặc lý do bảo mật chi tiết cho bên không tin cậy.

## 5. Client xử lý thiếu scope như thế nào?

Client cần phân loại lỗi trước khi thực hiện bước tiếp theo. Nếu access token hết hạn, client có thể dùng refresh token tại token endpoint. Nếu token hợp lệ nhưng thiếu scope, refresh token thông thường không tự mở rộng quyền đã cấp. Client cần yêu cầu quyền bổ sung qua luồng ủy quyền và consent phù hợp.

Một quy trình hợp lý:

1. Nhận phản hồi API và xác định lỗi có phải `insufficient_scope` hay không.
2. Kiểm tra scope cần thiết, resource/audience và tập scope thực tế của token nếu client có thể biết theo hợp đồng.
3. Xác định chức năng có thực sự cần quyền bổ sung hay có thể tiếp tục ở chế độ giới hạn.
4. Nếu cần quyền bổ sung, khởi tạo Authorization Code Flow với scope cần thiết và đúng resource, dùng `state`, PKCE và `nonce` khi dùng OIDC.
5. Authorization Server đánh giá chính sách và hiển thị consent nếu cần. Người dùng có thể chấp thuận toàn bộ, chấp thuận một phần hoặc từ chối.
6. Client xác minh phản hồi, lưu token mới theo cách an toàn và chỉ tiếp tục khi token có quyền thực tế đáp ứng yêu cầu.
7. Nếu người dùng từ chối hoặc máy chủ không cấp scope, client giữ chức năng ở trạng thái giới hạn và giải thích hành động chưa thể thực hiện.

Client không nên lặp vô hạn yêu cầu API rồi xin token lại sau mỗi lỗi. Một lần từ chối consent hoặc chính sách không cho phép phải kết thúc bằng trạng thái rõ ràng. Không được tự động xin mọi scope chỉ vì API từng trả lỗi thiếu quyền.

### Incremental authorization

Incremental authorization là cách xin thêm quyền đúng lúc người dùng cần một chức năng cụ thể. Ứng dụng có thể chỉ xin `projects.read` khi người dùng xem danh sách dự án. Khi người dùng chọn sửa một dự án, ứng dụng mới yêu cầu `projects.write` nếu chưa có.

Cách làm này giảm lượng quyền ứng dụng nắm giữ trong phần lớn thời gian và giúp người dùng hiểu vì sao ứng dụng cần quyền mới. Tuy nhiên, client phải giữ trạng thái phiên và giao dịch đăng nhập đúng cách, xử lý trường hợp provider cấp một phần quyền và tránh làm mất quyền đã có khi thay token. Cách kết hợp token cũ và token mới phụ thuộc chính sách của Authorization Server; client không được tự ghép claim hoặc giả định token mới luôn chứa mọi scope cũ.

### Không dùng refresh token để vượt qua consent

Refresh token cho phép client yêu cầu access token mới theo quyền đã được cấp và chính sách hiện tại. Nó không phải giấy phép để client tự mở rộng scope. Nếu client muốn quyền mới, phải sử dụng quy trình ủy quyền phù hợp; Authorization Server quyết định có cần consent mới hay không.

Client có thể gửi scope hẹp hơn khi refresh nếu Authorization Server hỗ trợ downscoping. Việc xin scope rộng hơn qua refresh token không được coi là cơ chế cấp quyền mới trừ khi nhà cung cấp và chuẩn mở rộng xác định rõ cách xử lý. Client phải tuân thủ hợp đồng của AS và không dựa vào hành vi riêng của một nhà cung cấp như thể đó là bảo đảm chung của OAuth.

## 6. Quyền thay đổi theo thời gian

Quyền truy cập không cố định trong suốt vòng đời token. Một số thay đổi phổ biến:

- Người dùng rời nhóm hoặc đổi vai trò trong tổ chức.
- Quản trị viên thu hồi consent hoặc vô hiệu hóa client.
- Tài khoản bị khóa, đăng xuất toàn bộ hoặc bị đánh dấu có nguy cơ.
- Người dùng bị xóa khỏi dự án, hồ sơ được chuyển chủ sở hữu hoặc tài liệu đổi mức phân loại.
- Chính sách tổ chức thay đổi, chẳng hạn yêu cầu MFA cho thao tác nhạy cảm hoặc cấm tải dữ liệu ra ngoài.
- Dịch vụ nền bị thu hẹp quyền sau khi nhiệm vụ hoàn tất hoặc khi workload bị xâm phạm.

Authorization Server có thể cập nhật trạng thái và chính sách ngay, nhưng access token đã phát hành không phải lúc nào cũng tự thay đổi theo. Đặc biệt, JWT tự chứa có thể tiếp tục có chữ ký hợp lệ và còn hạn dù role hoặc consent của chủ thể đã thay đổi.

### Token là ảnh chụp quyền tại thời điểm cấp

Có thể xem claim quyền trong access token như một ảnh chụp trạng thái tại thời điểm phát hành. Nếu API chỉ xác minh chữ ký và claim cục bộ, nó biết token được issuer tin cậy phát hành và claim chưa bị sửa, nhưng không tự biết mọi thay đổi mới trong cơ sở dữ liệu người dùng hoặc tài nguyên.

Ví dụ, lúc 09:00 người dùng là thành viên dự án và được cấp JWT có scope `projects.read`. Đến 09:30 quản trị viên xóa người dùng khỏi dự án. Đến 09:31 JWT vẫn có chữ ký hợp lệ và chưa hết hạn. Nếu API chỉ dựa vào scope trong token, nó có thể tiếp tục cho đọc dự án. Để quyền thay đổi có hiệu lực sớm, API cần kiểm tra thành viên dự án hoặc trạng thái phiên/chính sách hiện tại tại thời điểm yêu cầu.

Điều này cũng áp dụng với opaque token nếu API cache kết quả introspection quá lâu. Token có trạng thái thu hồi ở Authorization Server nhưng API có thể vẫn dùng kết quả `active: true` cũ trong thời gian cache.

## 7. Các cách làm quyền mới có hiệu lực

Không có một cơ chế duy nhất phù hợp mọi hệ thống. Có thể kết hợp nhiều cách theo mức độ nhạy cảm của tài nguyên và thời gian thu hồi mong muốn.

| Cơ chế | Cách hoạt động | Đánh đổi |
|---|---|---|
| Access token thời hạn ngắn | Token cũ tự hết hiệu lực nhanh hơn; client xin token mới theo trạng thái hiện tại. | Tăng tần suất refresh và phụ thuộc AS hơn. |
| Introspection | API hỏi AS trạng thái token ở thời điểm gần hiện tại. | Thêm độ trễ và phụ thuộc dịch vụ introspection; cache có thể làm chậm thu hồi. |
| Kiểm tra quyền trên tài nguyên | API truy vấn membership, ownership hoặc policy hiện tại trước thao tác. | Thêm truy vấn dữ liệu/policy, cần thiết kế hiệu năng và tính nhất quán. |
| Denylist / token revocation state | API kiểm tra token hoặc `jti` có nằm trong danh sách bị chặn không. | Cần lưu trữ, phân phối và dọn dữ liệu; có thể tăng chi phí mỗi yêu cầu. |
| Phiên bản quyền hoặc trạng thái tài khoản | Token mang phiên bản; API so với phiên bản hiện tại của chủ thể/tenant. | Cần đồng bộ phiên bản và định nghĩa phạm vi vô hiệu hóa. |
| Sự kiện thu hồi/phân phối trạng thái | AS hoặc hệ thống IAM phát sự kiện để API/gateway cập nhật cache hoặc chặn token. | Cần bảo đảm giao nhận, thứ tự, khả năng phát lại và xử lý khi mất sự kiện. |
| Token exchange / downscoping | Dịch vụ trung gian xin token hẹp hơn cho API đích. | Cần quản lý chuỗi ủy quyền và kiểm tra actor/subject đúng cách. |

### Access token ngắn hạn

Thời hạn ngắn giảm khoảng thời gian token cũ còn được chấp nhận sau khi quyền thay đổi. Tuy nhiên, thời hạn ngắn không tự thu hồi token tức thời. Hệ thống phải cân bằng giữa mức rủi ro, trải nghiệm người dùng, tải token endpoint và khả năng refresh.

### Introspection và thu hồi

Với opaque token, Authorization Server có thể đánh dấu token không còn hoạt động. Resource server gọi introspection sẽ nhận `active: false`. Với JWT, resource server cũng có thể dùng introspection hoặc trạng thái bổ sung nếu nhà cung cấp hỗ trợ; chữ ký hợp lệ không bắt buộc API phải chấp nhận token nếu chính sách hiện tại đã từ chối.

Cache kết quả introspection cần có TTL phù hợp. Nếu yêu cầu thu hồi trong vài giây, TTL không thể dài hơn mục tiêu đó cộng với độ trễ đồng bộ. Các API nhạy cảm có thể bỏ cache hoặc kiểm tra trạng thái riêng cho những thao tác có tác động lớn.

### Kiểm tra quyền tại tài nguyên

Scope thường là quyền ở mức API hoặc nhóm chức năng. Quyền trên một đối tượng cụ thể cần được đánh giá bằng dữ liệu và chính sách hiện tại. Ví dụ, `documents.read` chỉ cho biết token có quyền gọi chức năng đọc tài liệu; API vẫn kiểm tra người dùng có quyền đọc tài liệu `D-17` hay không.

Một quyết định truy cập có thể kết hợp:

- **Subject:** người dùng hoặc workload thực hiện yêu cầu.
- **Client:** ứng dụng đang đại diện cho chủ thể.
- **Action:** hành động như đọc, cập nhật, xóa hoặc chia sẻ.
- **Resource:** đối tượng cụ thể và thuộc tính của nó.
- **Context:** thời gian, thiết bị, vị trí mạng, mức xác thực, trạng thái rủi ro hoặc quy định tổ chức.

Đây là cách tư duy theo thuộc tính/chính sách (ABAC/PBAC). Scope có thể là một điều kiện trong quyết định, nhưng không nên thay thế toàn bộ kiểm tra quyền ở cấp đối tượng.

## 8. Consent, quyền người dùng và quyền của client

Consent là sự chấp thuận cho client truy cập một số dữ liệu hoặc thực hiện một số hành động thay mặt người dùng. Consent có thể được cấp theo từng scope, tài nguyên hoặc chính sách của nhà cung cấp. Quản trị viên tổ chức cũng có thể áp dụng consent thay mặt tổ chức hoặc giới hạn ứng dụng được phép sử dụng.

Consent không đồng nghĩa người dùng có quyền trên mọi tài nguyên. Ví dụ, người dùng có thể đồng ý cho ứng dụng đọc danh sách dự án, nhưng chỉ có thể xem các dự án mà họ là thành viên. Authorization Server có thể cấp scope `projects.read`, còn API kiểm tra membership của từng dự án.

Khi consent bị thu hồi, Authorization Server cần áp dụng chính sách đối với refresh token và access token liên quan. Client có thể phải xin ủy quyền lại. Resource server cần có cơ chế nhận biết token không còn hiệu lực nếu yêu cầu thu hồi sớm. Xóa consent trên giao diện quản lý không tự động bảo đảm mọi API đang xác minh JWT cục bộ lập tức nhận biết thay đổi.

Một client cũng có thể bị thu hẹp quyền do quản trị viên thay đổi cấu hình đăng ký, dù người dùng chưa thu hồi consent. Vì vậy, quyền được cấp cần được đánh giá từ nhiều nguồn: đăng ký client, consent, chính sách tổ chức, trạng thái người dùng và quyền trên tài nguyên.

## 9. Downscoping và token cho dịch vụ trung gian

Trong kiến trúc nhiều dịch vụ, một client có thể nhận token với quyền rộng hơn mức một dịch vụ trung gian cần để gọi API tiếp theo. Downscoping là quá trình tạo token mới có tập quyền hẹp hơn hoặc giới hạn tài nguyên rõ hơn.

Ví dụ, ứng dụng backend có token cho `projects.read projects.write files.read`. Khi gọi dịch vụ xem trước tệp, backend có thể xin token chỉ có `files.read` và chỉ dành cho API tệp. Dịch vụ xem trước không cần nhận quyền sửa dự án.

OAuth 2.0 Token Exchange (RFC 8693) có thể được dùng trong một số kiến trúc để đổi token đầu vào thành token mới với subject, actor, audience hoặc scope phù hợp. Đây là cơ chế cần cấu hình và hỗ trợ ở Authorization Server; không phải mọi nhà cung cấp đều triển khai giống nhau. Dịch vụ trung gian phải giữ đúng quan hệ giữa người dùng (subject) và dịch vụ thực hiện (actor), tránh biến token của một dịch vụ thành token đại diện sai cho người dùng.

Downscoping giúp giảm tác động nếu token của dịch vụ trung gian bị lộ. Nó không thay thế kiểm tra quyền ở API đích và không cho phép dịch vụ tự nâng quyền vượt quá quyền được ủy quyền ban đầu.

## 10. Áp dụng theo loại ứng dụng

| Loại ứng dụng | Cách xử lý scope và quyền thay đổi |
|---|---|
| Web app có backend | Backend giữ token; yêu cầu scope theo chức năng; khi thiếu scope thì khởi tạo lại Authorization Code Flow và xử lý consent. API vẫn kiểm tra membership và chính sách hiện tại. |
| SPA | Dùng Authorization Code với PKCE; chỉ xin scope cần thiết; tránh lưu token lâu trong nơi dễ bị XSS đọc. Có thể dùng BFF để giữ token ở backend. |
| Mobile | Dùng trình duyệt hệ thống và PKCE; xin thêm scope khi người dùng chọn chức năng cần quyền; bảo vệ refresh token bằng kho lưu trữ an toàn của hệ điều hành. |
| Service-to-service | Dùng Client Credentials hoặc workload identity với scope/audience giới hạn; cập nhật quyền workload và thu hồi token khi dịch vụ thay đổi nhiệm vụ hoặc bị xâm phạm. |
| API gateway và microservices | Xác minh audience/scope tại biên; khi chuyển tiếp nội bộ, dùng token exchange hoặc credential riêng có quyền hẹp; không mặc định mọi dịch vụ tin cậy cùng một token. |

Với ứng dụng có người dùng, yêu cầu scope bổ sung nên gắn với hành động cụ thể để người dùng hiểu lý do. Với dịch vụ nền, scope cần được cấp theo chức năng của workload và không gắn giả với một người dùng chỉ để tận dụng quyền người dùng. Với API, việc xác minh token phải đi kèm kiểm tra quyền tài nguyên và trạng thái hiện tại.

## 11. Ví dụ: quyền đọc có sẵn, quyền sửa được cấp sau

Một ứng dụng quản lý dự án ban đầu chỉ xin `projects.read`. Người dùng có thể xem danh sách dự án và chi tiết dự án mà họ là thành viên. Khi người dùng nhấn nút “Cập nhật mô tả”, client gọi API cập nhật bằng access token hiện tại.

API xác minh chữ ký/opaque token, issuer, audience và thời hạn. Token có scope `projects.read` nhưng thiếu `projects.write`, nên API trả `403 Forbidden` với lỗi `insufficient_scope` và thông tin scope cần thiết. Client hiểu đây là thiếu quyền ở mức chức năng, không phải token hết hạn.

Client khởi tạo OIDC Authorization Code Flow với PKCE, yêu cầu `openid projects.read projects.write` và đúng resource API dự án. Authorization Server kiểm tra đăng ký client, consent và chính sách. Nếu người dùng chấp thuận, máy chủ phát hành token mới có quyền thực tế được cấp. Client xác minh phản hồi và dùng access token mới gọi API.

API vẫn kiểm tra người dùng có quyền sửa đúng dự án đó hay không. Nếu người dùng không còn là thành viên dự án, API từ chối dù token có `projects.write`. Nếu quản trị viên thu hồi quyền sửa sau khi token được cấp, hệ thống cần introspection, kiểm tra policy hiện tại, trạng thái phiên hoặc cơ chế thu hồi để thay đổi có hiệu lực theo mục tiêu thời gian.

Trong ví dụ này, scope bổ sung cho phép client gọi chức năng cập nhật; quyền trên dự án cụ thể vẫn được quyết định bởi API. Việc cấp token mới không tự cấp membership cho người dùng và không vô hiệu hóa các chính sách khác.

## 12. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Xin mọi scope ngay khi đăng nhập | Người dùng cấp quyền rộng hơn nhu cầu và khó hiểu mục đích. | Dùng least privilege và incremental authorization. |
| Cho rằng scope đồng nghĩa quyền trên mọi bản ghi | Người dùng có thể đọc/sửa dữ liệu của người khác. | Kiểm tra quyền ở cấp đối tượng và tenant tại API. |
| Nhầm thiếu scope với token hết hạn | Client làm mới token liên tục nhưng không có thêm quyền. | Phân biệt `invalid_token` và `insufficient_scope`. |
| Tự động xin thêm scope sau mọi lỗi 403 | Có thể tạo vòng lặp consent hoặc gây áp lực xin quyền không cần thiết. | Phân loại lỗi, xin đúng scope khi chức năng thực sự cần và xử lý từ chối rõ ràng. |
| Giả định refresh token tự mở rộng quyền | Client có thể dựa vào hành vi không được chuẩn bảo đảm hoặc bỏ qua consent. | Dùng luồng ủy quyền để xin quyền mới; tuân thủ chính sách AS khi refresh/downscope. |
| Chỉ kiểm tra chữ ký JWT | Quyền đã thay đổi vẫn có thể bị chấp nhận đến khi token hết hạn. | Kết hợp token ngắn hạn với introspection hoặc kiểm tra policy/trạng thái hiện tại khi cần. |
| Cache introspection quá lâu | Thu hồi consent hoặc token không có hiệu lực kịp thời ở API. | Đặt TTL theo mục tiêu thu hồi và mức rủi ro. |
| Bỏ qua audience/resource | Token dành cho API khác được chấp nhận. | Kiểm tra `aud` và resource theo hợp đồng. |
| Đưa toàn bộ role vào token và coi là luôn đúng | Role cũ tồn tại sau khi người dùng đổi nhóm hoặc bị khóa. | Chỉ đưa claim cần thiết; kiểm tra trạng thái quyền hiện tại cho thao tác nhạy cảm. |
| Dùng quyền người dùng cho workload nền | Audit sai chủ thể và cấp quyền quá rộng cho dịch vụ. | Dùng danh tính workload riêng và scope theo nhiệm vụ. |

## 13. Nguyên tắc cần ghi nhớ

1. Scope biểu diễn phạm vi quyền được yêu cầu/cấp cho client; nó không tự quyết định quyền trên từng đối tượng dữ liệu.
2. Resource/audience xác định token dành cho API nào; scope xác định nhóm hành động được phép yêu cầu.
3. Authorization Server có thể cấp ít scope hơn yêu cầu; client phải dùng quyền thực tế được cấp.
4. `insufficient_scope` thường dẫn đến `403 Forbidden`; `invalid_token` thường dẫn đến `401 Unauthorized` và cần xử lý theo nguyên nhân.
5. Khi thiếu scope, client chỉ xin thêm quyền qua quy trình ủy quyền phù hợp và phải xử lý trường hợp người dùng từ chối.
6. Refresh token không phải cơ chế tự động vượt consent hoặc nâng quyền; quyền mới cần được Authorization Server cấp theo chính sách.
7. Quyền thay đổi theo thời gian; JWT đã phát hành có thể giữ claim cũ, còn cache introspection có thể làm chậm thu hồi.
8. Dùng token ngắn hạn, introspection, trạng thái thu hồi, kiểm tra policy và quyền trên tài nguyên theo mức độ rủi ro.
9. Cấp scope tối thiểu cho từng ứng dụng/workload và ghi nhận rõ chủ thể, client, tài nguyên, hành động trong audit.

Khi thiết kế quyền cho một API, hãy xác định scope cần cho chức năng, resource/audience của token, quyền trên đối tượng cụ thể và cách hệ thống phản ứng khi consent, role hoặc trạng thái tài nguyên thay đổi. Nhờ đó, quyền truy cập vừa đủ cho công việc hiện tại và có thể được thu hẹp khi bối cảnh thay đổi.
