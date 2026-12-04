# Audience, resource và scope khi trao đổi

OAuth 2.0 Token Exchange cho phép một client gửi token hiện có đến Authorization Server (AS) để nhận một token mới phù hợp với dịch vụ đích hoặc ngữ cảnh gọi tiếp theo. Cơ chế này thường xuất hiện trong kiến trúc nhiều dịch vụ: một API nhận access token từ client, sau đó cần gọi API khác thay mặt người dùng hoặc dưới danh nghĩa workload. Thay vì chuyển nguyên token ban đầu qua mọi dịch vụ, client có thể yêu cầu AS phát hành token mới với audience, resource và scope được giới hạn cho bước tiếp theo.

Ba thuộc tính này giải quyết ba câu hỏi khác nhau. **Audience** cho biết token mới dành cho bên nhận nào. **Resource** chỉ ra protected resource mà client muốn truy cập. **Scope** mô tả quyền hoặc thao tác được yêu cầu tại resource đó. Chọn đúng ba thuộc tính giúp token chỉ có thể được dùng tại dịch vụ dự kiến và chỉ thực hiện các thao tác cần thiết.

## 1. Token Exchange dùng trong tình huống nào?

RFC 8693 định nghĩa OAuth 2.0 Token Exchange. Client gửi một token đang có (subject token), tùy chọn một token đại diện cho actor (actor token), cùng thông tin đích và quyền mong muốn đến token endpoint. AS xác minh các token đầu vào, áp dụng policy và có thể phát hành token mới.

Ví dụ một ứng dụng quản lý đơn hàng có luồng:

1. Người dùng đăng nhập vào ứng dụng và nhận access token dành cho API Gateway.
2. API Gateway nhận request đọc đơn hàng.
3. Gateway cần gọi Orders API ở phía sau.
4. Gateway gửi subject token đến AS để đổi lấy token dành cho Orders API.
5. AS xác minh token đầu vào, xác định gateway có được phép hành động trong ngữ cảnh đó không, rồi phát hành token mới có audience/resource là Orders API và scope orders.read.
6. Gateway gọi Orders API bằng token mới.

Token dành cho Gateway không nhất thiết phù hợp để gọi Orders API. Đổi token giúp AS cấp credential theo đúng resource và quyền của bước tiếp theo.

~~~text
Client / người dùng
       |
       | access token dành cho Gateway
       v
API Gateway
       |
       | subject_token + target resource/audience + requested scope
       v
Authorization Server
       |
       | token mới giới hạn cho Orders API
       v
API Gateway ----------------------> Orders API
               access token mới
~~~

Token Exchange không phải một cách decode rồi sửa claim trong JWT. Client không tự đổi audience, subject hoặc scope. AS là bên quyết định token mới có được cấp hay không và nội dung token mới phải phản ánh policy.

## 2. Các tham số cơ bản của RFC 8693

Token Exchange được gửi đến token endpoint bằng grant type:

~~~text
urn:ietf:params:oauth:grant-type:token-exchange
~~~

Các tham số quan trọng:

| Tham số | Vai trò |
|---|---|
| grant_type | Chỉ định Token Exchange grant theo RFC 8693. |
| subject_token | Token đại diện cho subject hoặc ngữ cảnh đang được trao đổi. |
| subject_token_type | URI định danh loại của subject_token, ví dụ access token. |
| actor_token | Tùy chọn; token đại diện cho actor đang thực hiện việc trao đổi hoặc hành động thay mặt subject. |
| actor_token_type | URI định danh loại của actor_token. |
| audience | Tùy chọn; bên nhận hoặc dịch vụ đích mà token mới được yêu cầu dành cho. |
| resource | Tùy chọn; protected resource mà client muốn truy cập, theo Resource Indicators. |
| scope | Tùy chọn; quyền mà client yêu cầu trong token mới. |
| requested_token_type | Tùy chọn; loại token đầu ra mà client mong muốn. |

Ví dụ request rút gọn:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<subject-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.net%2Forders
&audience=orders-api
&scope=orders.read
~~~

Client confidential phải xác thực tại token endpoint theo phương thức đã đăng ký. Token đầu vào là credential nên chỉ gửi qua TLS, không ghi vào URL hoặc log.

## 3. Audience: token dành cho ai?

Audience xác định bên nhận được phép sử dụng token. Với access token JWT, audience thường được thể hiện qua claim aud. Resource Server phải kiểm tra token có được phát hành cho chính API đang nhận request hay không.

Ví dụ:

| Token | Audience | API có thể chấp nhận |
|---|---|---|
| Token dành cho Gateway | gateway-api | API Gateway |
| Token đổi cho Orders API | orders-api | Orders API |
| Token đổi cho Billing API | billing-api | Billing API |

Nếu Orders API nhận token chỉ dành cho gateway-api, API phải từ chối token đó, dù chữ ký hợp lệ và token chưa hết hạn. Chữ ký chỉ xác minh token được ký bởi issuer; audience mới xác định token được phát hành cho resource nào.

Audience giúp ngăn token substitution và giảm khả năng một token bị dùng ở API khác. Nếu mọi API trong hệ thống đều chấp nhận token có chữ ký từ cùng issuer mà bỏ qua aud, một token bị đánh cắp ở dịch vụ này có thể được thử tại dịch vụ khác.

Audience cần được xác định theo định danh ổn định của resource server, không dựa vào tên hiển thị do client tự gửi. AS và RS phải thống nhất quy tắc so khớp, kể cả khi có nhiều audience.

## 4. Resource: client muốn truy cập tài nguyên nào?

Tham số resource xác định protected resource mà client muốn truy cập. RFC 8707 định nghĩa Resource Indicators for OAuth 2.0 và cho phép client chỉ rõ URI của resource trong authorization request hoặc token request theo flow được hỗ trợ.

Ví dụ:

~~~text
resource=https://api.example.net/orders
~~~

Resource URI giúp AS biết token được yêu cầu cho API hoặc nhóm tài nguyên nào. AS có thể dùng thông tin đó để chọn audience, policy, scope được phép và loại token. Giá trị resource phải được so khớp với resource đã đăng ký hoặc được AS tin cậy; không chấp nhận URI tùy ý chỉ vì client gửi lên.

Một số hệ thống dùng resource URI trực tiếp làm audience, một số ánh xạ resource URI sang một audience nội bộ. Đây là quyết định của AS và hợp đồng giữa AS với RS. Không giả định mọi triển khai đều biến resource thành aud theo cùng một cách.

Resource và audience có liên hệ nhưng không đồng nghĩa:

| Thuộc tính | Câu hỏi chính | Ví dụ |
|---|---|---|
| resource | Client muốn truy cập protected resource nào? | https://api.example.net/orders |
| audience | Token mới được phát hành cho bên nhận/dịch vụ nào? | orders-api |
| scope | Client muốn làm những thao tác nào tại resource đó? | orders.read |

Resource thường mô tả đích tài nguyên theo URI; audience mô tả bên nhận token theo ngữ nghĩa của issuer và token profile. AS có thể ánh xạ chúng với nhau nhưng cần quy tắc rõ ràng.

## 5. Scope: token mới cho phép làm gì?

Scope mô tả quyền mà client yêu cầu cho token mới. Scope cần được định nghĩa theo resource server và policy của AS. OAuth 2.0 không quy định một bộ scope nghiệp vụ dùng chung cho mọi API.

Ví dụ với Orders API:

| Scope | Ý nghĩa do API định nghĩa |
|---|---|
| orders.read | Đọc đơn hàng trong phạm vi subject/tenant được phép. |
| orders.update | Cập nhật một số thuộc tính đơn hàng. |
| orders.cancel | Hủy đơn hàng nếu policy nghiệp vụ cho phép. |
| orders.admin | Thực hiện thao tác quản trị đã được giới hạn. |

Client chỉ nên yêu cầu scope tối thiểu cho bước tiếp theo. Nếu service chỉ cần đọc trạng thái đơn hàng, không nên yêu cầu orders.update hoặc orders.admin.

AS có thể cấp ít scope hơn yêu cầu hoặc từ chối toàn bộ yêu cầu. RS chỉ được dựa vào quyền thực tế trong token đã xác minh, không dựa vào scope client đã gửi ở request ban đầu.

Scope không tự chứng minh người dùng có quyền trên mọi đơn hàng. Orders API vẫn phải kiểm tra subject, tenant, ownership, membership, trạng thái đơn hàng và policy nghiệp vụ. Scope thường cho phép gọi chức năng; quyền trên từng đối tượng cần được đánh giá riêng.

## 6. Kết hợp audience, resource và scope

Một yêu cầu Token Exchange nên xác định cả đích và quyền:

- resource: protected resource mà client muốn gọi.
- audience: bên nhận token mới.
- scope: thao tác cần thực hiện tại resource.

Ví dụ một gateway cần đọc thông tin đơn hàng:

~~~text
resource = https://api.example.net/orders
audience = orders-api
scope    = orders.read
~~~

AS kiểm tra:

1. Subject token có hợp lệ và được phát hành bởi issuer tin cậy không?
2. Subject token có đại diện cho subject được phép truy cập Orders API không?
3. Client đang yêu cầu exchange có được phép lấy token cho Orders API không?
4. Resource URI có thuộc danh sách resource được đăng ký/cho phép không?
5. Audience có khớp với resource và policy không?
6. Scope yêu cầu có nằm trong quyền nguồn và policy cấp quyền không?
7. Actor có được phép hành động thay mặt subject không?

Nếu mọi điều kiện đạt, AS phát hành token mới với audience/resource và scope được policy cho phép. Nếu scope yêu cầu vượt quyền nguồn, AS có thể thu hẹp scope hoặc từ chối; không được tự nâng quyền.

## 7. Scope downscoping khi trao đổi token

Downscoping là cấp token mới với ít quyền hơn token nguồn. Đây là một mục tiêu quan trọng của Token Exchange trong kiến trúc nhiều dịch vụ.

Ví dụ:

| Thuộc tính | Token nguồn | Token mới |
|---|---|---|
| Audience | gateway-api | orders-api |
| Scope | orders.read orders.update billing.read | orders.read |
| Thời hạn | 30 phút còn lại | 5 phút |
| Mục đích | Gọi Gateway API | Chỉ đọc dữ liệu đơn hàng |

Token mới có phạm vi nhỏ hơn, thời hạn ngắn hơn và được giới hạn cho dịch vụ đích. Nếu token mới bị lộ, tác động dự kiến nhỏ hơn so với việc dùng token nguồn có quyền rộng.

Downscoping cần được AS thực thi. Client không thể tự xóa scope khỏi payload JWT rồi coi token đã được thu hẹp. Nếu JWT được ký, sửa claim sẽ làm chữ ký không còn hợp lệ; nếu opaque token, client cũng không thể thay đổi quyền phía AS.

Không phải mọi AS đều tự động cấp đúng tập con scope. AS phải có policy rõ ràng về quan hệ giữa scope nguồn, scope được yêu cầu và scope được cấp. Một số scope có thể được cấp dựa trên quyền ứng dụng, consent hoặc policy bổ sung; không chỉ dựa trên phép giao chuỗi đơn giản.

## 8. Subject token và actor token

Token Exchange phân biệt subject và actor:

- **Subject token** mang ngữ cảnh về subject mà hành động hướng đến hoặc được thực hiện thay mặt.
- **Actor token** là tùy chọn, thể hiện actor đang yêu cầu hoặc thực hiện hành động trong ngữ cảnh delegation.

Ví dụ:

- Alice là subject.
- API Gateway là actor trực tiếp gọi AS để đổi token.
- Orders API là resource server nhận token mới.

AS cần biết Alice có quyền đọc đơn hàng và Gateway có được phép đại diện Alice trong luồng này không. Không được coi việc có subject token là tự động cho phép mọi client đổi token thay subject.

Trong JWT profile, claim act có thể biểu diễn actor context theo định dạng được định nghĩa. Một số triển khai cũng dùng thông tin actor lồng nhau để thể hiện chuỗi delegation. RS chỉ diễn giải các claim này theo profile mà issuer cam kết; không tự suy ra ngữ nghĩa từ một trường tùy ý.

Subject và actor không nên bị gộp thành một user ID. Nếu gateway gọi API thay Alice, audit cần có thể ghi Alice là subject và Gateway là actor. Nếu workload gọi API app-only, không tạo user giả để làm cho token trông giống delegated token.

## 9. Impersonation và delegation

Token Exchange có thể được dùng trong các mô hình impersonation hoặc delegation, nhưng RFC 8693 không buộc mọi AS phải triển khai một cách hiểu nghiệp vụ giống nhau. Chính sách phải định nghĩa rõ:

| Mô hình | Ý nghĩa | Kiểm soát cần có |
|---|---|---|
| Impersonation | Actor được phép hành động với danh tính subject theo policy cụ thể. | Quyền impersonate rõ ràng, audit actor, phạm vi và thời hạn chặt. |
| Delegation | Actor hành động thay mặt subject nhưng actor vẫn được nhận diện. | Subject và actor được giữ riêng; quyền actor bị giới hạn theo grant/policy. |
| App-only | Client/workload tự hành động bằng application permission. | Không giả lập user subject; giới hạn client, resource và scope. |

Impersonation có rủi ro cao vì hệ thống downstream có thể nhìn thấy hành động như thể subject tự thực hiện nếu actor context bị bỏ qua. Nếu nghiệp vụ cần delegation, hãy giữ dấu vết actor trong token hoặc audit. Không âm thầm chuyển delegated request thành app-only request rộng quyền hơn.

## 10. Ví dụ request và response

Ví dụ gateway yêu cầu token dành cho Orders API, đại diện cho Alice:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <gateway-client-auth>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange
&subject_token=<alice-access-token>
&subject_token_type=urn:ietf:params:oauth:token-type:access_token
&actor_token=<gateway-actor-token>
&actor_token_type=urn:ietf:params:oauth:token-type:access_token
&resource=https%3A%2F%2Fapi.example.net%2Forders
&audience=orders-api
&scope=orders.read
&requested_token_type=urn:ietf:params:oauth:token-type:access_token
~~~

AS có thể trả:

~~~json
{
  "access_token": "<new-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders.read"
}
~~~

Response cho biết loại token được phát hành, token type, thời hạn và scope được cấp. Client cần dùng token mới cho Orders API và không tiếp tục gửi subject token ban đầu nếu token đó không dành cho resource này.

Ví dụ là minh họa giao thức. Cách AS ánh xạ audience/resource, yêu cầu actor token và cấu trúc claim trong access token phụ thuộc policy và profile được triển khai.

## 11. Xác minh token mới tại Resource Server

Orders API phải xử lý token mới như một access token độc lập và xác minh đầy đủ. Việc token được tạo bằng Token Exchange không làm giảm yêu cầu xác minh.

RS nên kiểm tra:

1. Chữ ký hoặc trạng thái token theo cơ chế của issuer.
2. Issuer có thuộc danh sách tin cậy không.
3. Audience có bao gồm Orders API không.
4. Token type và profile có đúng access token dành cho API không.
5. exp, nbf và các điều kiện thời gian có hợp lệ không.
6. Scope có chứa orders.read hoặc quyền endpoint yêu cầu không.
7. Subject và actor có được diễn giải đúng theo profile không.
8. Subject có quyền trên đơn hàng/tenant cụ thể không.
9. Client/actor có còn được phép hoạt động không nếu policy yêu cầu kiểm tra trạng thái.

Không nhận ID token làm token gọi Orders API. Không chỉ kiểm tra chữ ký rồi bỏ qua audience. Không tin actor hoặc subject do Gateway gửi trong HTTP header nếu chúng không được chứng minh bằng token hoặc cơ chế delegation tin cậy.

## 12. Ràng buộc resource và audience để tránh confused deputy

Confused deputy xảy ra khi một dịch vụ có quyền rộng bị client lợi dụng để thực hiện hành động mà client không được phép tự thực hiện. Trong Token Exchange, Gateway có thể được cấp quyền gọi nhiều API. Nếu Gateway chấp nhận mọi resource URI và scope từ request bên ngoài rồi đổi token mà không áp dụng policy, Gateway có thể trở thành confused deputy.

Biện pháp:

- Allowlist resource/audience mà client được phép yêu cầu.
- Ràng buộc client ID với resource và scope cụ thể.
- Xác minh subject token trước khi exchange.
- Xác minh actor/client được phép đại diện subject.
- Giới hạn scope mới theo policy và quyền nguồn.
- Không cho client bên ngoài tự chỉ định audience tùy ý.
- Ghi audit subject, actor, target resource, scope được yêu cầu và scope được cấp.
- Resource Server vẫn thực hiện authorization trên đối tượng.

AS nên xem resource/audience là đầu vào cần kiểm tra policy, không phải tham số để phản chiếu nguyên văn vào token. Một client có quyền gọi Orders API không đồng nghĩa nó có quyền yêu cầu token cho Admin API.

## 13. Kiểm soát chuỗi delegation

Trong kiến trúc nhiều dịch vụ, một request có thể đi qua nhiều actor:

~~~text
Alice
  |
  v
Web application
  |
  v
API Gateway
  |
  v
Order orchestration service
  |
  v
Orders API
~~~

Mỗi lần đổi token cần giữ rõ subject gốc, actor hiện tại và resource đích. Nếu token mới được đổi tiếp, AS phải áp dụng policy cho actor chain và không để chuỗi delegation làm tăng quyền qua từng bước.

Một số nguyên tắc:

- Mỗi service chỉ được đổi token cho downstream resource đã được cấp phép.
- Không cho actor tự thêm một actor khác vào chuỗi nếu AS không cho phép.
- Không làm mất subject gốc khi nghiệp vụ cần audit theo người dùng.
- Giới hạn độ sâu/độ dài actor chain theo policy nếu hệ thống hỗ trợ.
- Resource Server chỉ tin actor claims do issuer phát hành và xác minh.
- Audit cần giữ correlation ID xuyên suốt các lần exchange.

Token Exchange không phải cơ chế truyền toàn bộ lịch sử request. Nếu cần trace nhiều bước, dùng audit/correlation metadata riêng và tránh nhồi dữ liệu không cần thiết vào token.

## 14. Scope và quyền nguồn khi đổi token

AS cần định nghĩa quan hệ giữa quyền trong subject token, quyền của actor/client và quyền được yêu cầu cho token mới. Có thể xem đây là nhiều điều kiện cùng phải thỏa mãn:

- Subject có quyền hoặc consent cần thiết cho thao tác.
- Client/actor được phép thực hiện exchange và gọi resource đích.
- Resource được yêu cầu nằm trong phạm vi client được phép truy cập.
- Scope yêu cầu được policy cho phép.
- Các điều kiện bổ sung như tenant, transaction, risk level hoặc thời hạn đều đạt.

Không nên giả định chỉ cần scope của subject token là đủ. Một gateway có thể có application permission để gọi API nhưng không có quyền đại diện mọi người dùng. Ngược lại, một user có quyền trên resource nhưng client đang gọi không được phép dùng delegation flow đó.

Ví dụ: Alice có orders.read, nhưng client chỉ được đăng ký cho billing-api. Client không thể yêu cầu AS đổi token sang orders-api chỉ vì subject token của Alice chứa orders.read. AS cần kiểm tra cả quyền của client và resource target.

## 15. Thời hạn và vòng đời token mới

Token mới thường nên có thời hạn phù hợp với tác vụ downstream và không dài hơn mức cần thiết. AS có thể phát hành token ngắn hạn hơn token nguồn để giảm tác động khi token bị lộ.

Các yếu tố cần cân nhắc:

- Thời gian cần hoàn thành tác vụ downstream.
- Thời hạn còn lại của subject token.
- Chính sách của client và resource.
- Mức độ nhạy cảm của scope.
- Khả năng thu hồi hoặc kiểm tra trạng thái token.
- Actor chain và khả năng token được cache ở nhiều service.

Không mặc định token exchange luôn kéo dài thời hạn token nguồn hoặc luôn giữ nguyên exp. AS phải áp dụng policy để quyết định thời hạn token mới.

Nếu token mới là bearer token, cần bảo vệ như credential nhạy cảm: chỉ gửi qua TLS, giới hạn nơi lưu, tránh log và không chuyển sang resource khác. Nếu hệ sinh thái hỗ trợ sender-constrained token, cân nhắc ràng buộc token với client phù hợp với threat model.

## 16. Lỗi thường gặp khi chọn audience, resource và scope

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Bỏ qua audience | Token có thể được dùng tại API khác. | Ràng buộc aud với resource server nhận token. |
| Dùng resource URI tùy ý từ request | AS có thể phát token cho resource ngoài policy. | Allowlist và đăng ký resource; kiểm tra client-resource relationship. |
| Coi resource và audience là một trường | Ánh xạ sai token recipient hoặc resource. | Định nghĩa rõ resource URI và audience identifier; quy định mapping tại AS. |
| Yêu cầu scope quá rộng | Token mới có quyền vượt nhu cầu downstream. | Least privilege và downscoping theo policy. |
| Tin scope client yêu cầu là scope được cấp | RS cho phép thao tác không có trong token. | Chỉ dùng scope thực tế trong token/introspection response. |
| Chỉ kiểm tra quyền subject | Client/actor trái phép có thể đổi token thay subject. | Kiểm tra cả subject, actor/client và delegation policy. |
| Gộp actor với subject | Mất dấu vết ai thực hiện hành động. | Giữ actor context và audit riêng. |
| Gateway đổi token theo mọi tham số caller gửi | Gateway trở thành confused deputy. | Policy allowlist resource/audience/scope và kiểm tra subject token. |
| Chuyển nguyên token nguồn đến mọi downstream API | Token có audience quá rộng hoặc không đúng resource. | Exchange token riêng cho từng resource cần thiết. |
| RS chỉ kiểm tra chữ ký | Token hợp lệ nhưng sai audience/scope vẫn được chấp nhận. | Kiểm tra issuer, audience, token type, scope và resource policy. |
| Cho rằng token exchange tự động downscope | Token mới có thể giữ quyền rộng ngoài mong muốn. | AS phải thực thi policy cấp scope; client xác minh scope trả về. |

## 17. Checklist thiết kế Token Exchange

Trước khi triển khai, xác nhận:

- AS hỗ trợ RFC 8693 và công bố rõ loại subject token/actor token được chấp nhận.
- Client được xác thực tại token endpoint theo registration.
- Subject token được xác minh về issuer, chữ ký/trạng thái, audience, thời hạn và loại token.
- Actor token được xác minh nếu flow yêu cầu actor context.
- Resource URI thuộc danh sách resource được AS tin cậy.
- Audience mới xác định đúng resource server nhận token.
- Scope yêu cầu tối thiểu và được AS kiểm tra với quyền nguồn, client, actor và policy.
- AS có thể từ chối hoặc cấp ít quyền hơn khi request vượt policy.
- Token mới có thời hạn và token type phù hợp với tác vụ.
- Resource Server xác minh issuer, audience, token type, scope và quyền trên resource.
- Actor/subject được giữ riêng trong token profile và audit.
- Có kiểm soát confused deputy, token substitution và actor-chain abuse.
- Token đầu vào/đầu ra không xuất hiện trong log, URL hoặc telemetry.
- Có kiểm thử resource không được phép, audience sai, scope vượt quyền, actor trái phép và subject token hết hạn.

## 18. Nguyên tắc cần ghi nhớ

1. Token Exchange theo RFC 8693 đổi token nguồn thành token mới theo policy của Authorization Server.
2. Subject token đại diện cho subject; actor token tùy chọn thể hiện actor đang hành động trong ngữ cảnh exchange.
3. Audience xác định bên nhận token; Resource chỉ protected resource được yêu cầu; Scope mô tả quyền cần tại resource.
4. AS có thể ánh xạ resource URI sang audience nhưng phải có quy tắc rõ ràng.
5. Scope được yêu cầu không đồng nghĩa scope được cấp; client và RS phải dùng quyền thực tế trong token mới.
6. Downscoping giới hạn quyền token mới, nhưng phải do AS thực thi.
7. Client phải được phép đổi token cho resource/audience cụ thể; có subject token không đồng nghĩa được đại diện subject ở mọi API.
8. Giữ actor và subject riêng để tránh mất dấu vết delegation và audit.
9. Resource Server phải xác minh audience, scope và quyền trên từng tài nguyên; chữ ký hợp lệ không đủ.
10. Allowlist resource, kiểm tra client/actor và giới hạn scope giúp ngăn confused deputy và privilege escalation.

Token Exchange hữu ích khi một request cần đi qua nhiều dịch vụ với ranh giới quyền khác nhau. Chọn đúng resource và audience giúp token đến đúng nơi; chọn scope tối thiểu giới hạn thao tác; giữ subject và actor riêng giúp downstream hiểu ai đang được đại diện và dịch vụ nào thực hiện hành động. AS phải thực thi toàn bộ policy đó trước khi phát hành token mới.
