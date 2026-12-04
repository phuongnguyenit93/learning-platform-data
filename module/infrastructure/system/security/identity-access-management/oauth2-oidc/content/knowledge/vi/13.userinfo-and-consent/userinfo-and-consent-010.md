# Không dùng UserInfo để thay thế kiểm tra quyền tại API

Trong OpenID Connect (OIDC), UserInfo endpoint cung cấp các claim về người dùng cho client đang có access token hợp lệ. Những claim này có thể gồm tên, email, ảnh hồ sơ hoặc một số thuộc tính khác mà OpenID Provider (OP) cho phép chia sẻ theo scope và consent. UserInfo giúp ứng dụng hiểu hồ sơ của người dùng đã đăng nhập; nó không phải cơ chế quyết định người dùng có được phép đọc, sửa hoặc xóa một tài nguyên cụ thể tại API hay không.

Một ứng dụng có thể biết người dùng là ai, có email nào và đã được OP xác thực, nhưng vẫn cần kiểm tra quyền ở từng API. Quyền truy cập phụ thuộc vào access token dành cho API, scope được cấp, vai trò hoặc thuộc tính hiện tại, quan hệ của chủ thể với tài nguyên và chính sách của hệ thống. Không thể suy ra rằng người dùng được phép thao tác trên mọi dữ liệu chỉ vì UserInfo trả về hồ sơ hợp lệ hoặc một claim có tên giống role.

## 1. UserInfo endpoint dùng để làm gì?

UserInfo là một protected resource do OP cung cấp trong OIDC. Client gửi access token đến endpoint này để nhận các claim về người dùng theo quyền đã được cấp. Endpoint thường trả JSON; định dạng và tập claim cụ thể phụ thuộc OP, scope, consent và cấu hình provider.

Ví dụ, client yêu cầu scope:

~~~text
openid profile email
~~~

Trong đó:

- **openid** yêu cầu lớp xác thực OIDC và ID token.
- **profile** yêu cầu một nhóm claim hồ sơ như name, given_name, family_name, picture hoặc preferred_username, tùy OP.
- **email** yêu cầu claim email và trạng thái email_verified nếu OP hỗ trợ, tùy chính sách và consent.

Các scope này thường giúp client hiển thị thông tin người dùng hoặc cá nhân hóa trải nghiệm. Chúng không tự cấp quyền đọc danh sách đơn hàng, sửa hồ sơ thanh toán, xem tài liệu nội bộ hay gọi các thao tác nghiệp vụ của API.

UserInfo cũng không nhất thiết trả tất cả claim trong nhóm scope. OP có thể giới hạn dữ liệu theo consent, chính sách, trạng thái tài khoản hoặc cách triển khai. Client cần xử lý trường hợp claim bị thiếu mà không tự suy diễn rằng người dùng không tồn tại hoặc được cấp quyền khác.

## 2. Phân biệt UserInfo, ID token và access token

Ba thành phần có mục đích khác nhau:

| Thành phần | Dùng cho ai? | Nội dung/chức năng | Không nên dùng để |
|---|---|---|---|
| ID token | Client/Relying Party | Bằng chứng OIDC về kết quả xác thực và các claim định danh gắn với phiên xác thực. | Gọi API nghiệp vụ hoặc thay thế access token. |
| UserInfo response | Client/Relying Party | Claim hồ sơ được OP cung cấp qua protected resource theo access token và scope. | Quyết định quyền truy cập trên tài nguyên của API nghiệp vụ. |
| Access token | Resource Server được chỉ định | Credential để gọi protected resource; có thể mang scope, audience và thông tin chủ thể. | Dùng như dữ liệu hồ sơ hoặc chấp nhận ở API không phải audience của token. |

ID token trả lời câu hỏi “OP đã xác thực chủ thể nào cho client này?”. UserInfo bổ sung các thuộc tính hồ sơ mà client được phép nhận. Access token cho phép client gọi một resource server theo quyền và phạm vi được cấp.

API nghiệp vụ phải kiểm tra access token được gửi đến nó. API không nên nhận ID token thay access token, cũng không nên chấp nhận một access token chỉ vì client đã gọi UserInfo thành công.

## 3. UserInfo không phải Authorization Server của API

UserInfo endpoint trả dữ liệu về chủ thể; nó không thay thế Authorization Server trong việc cấp quyền cho API và không thay thế policy enforcement của resource server. Có thể phân biệt ba câu hỏi:

1. **Danh tính:** ai đã đăng nhập? OIDC ID token và các claim được xác minh giúp client nhận biết chủ thể.
2. **Quyền được ủy quyền:** client được phép yêu cầu API thực hiện nhóm hành động nào? Authorization Server thể hiện quyền này qua access token, scope, audience và chính sách cấp token.
3. **Quyền trên tài nguyên cụ thể:** chủ thể có được đọc hoặc sửa bản ghi đang yêu cầu không? Resource server phải đánh giá policy, vai trò, tenant, ownership, membership và trạng thái tài nguyên tại thời điểm xử lý.

Ví dụ, UserInfo có thể trả name và email của nhân viên. Điều đó không chứng minh nhân viên được xem mọi hồ sơ nhân sự. Ngay cả khi access token có scope employees.read, API vẫn phải kiểm tra nhân viên đó có quyền xem hồ sơ cụ thể hay không, có thuộc đúng đơn vị/tenant không và dữ liệu có bị giới hạn bởi chính sách hiện hành không.

## 4. Luồng sử dụng UserInfo và gọi API đúng cách

Một ứng dụng có thể dùng UserInfo để hiển thị hồ sơ, sau đó gọi API nghiệp vụ bằng access token dành cho API đó:

~~~mermaid
sequenceDiagram
    participant C as OIDC Client
    participant OP as OpenID Provider
    participant UI as UserInfo Endpoint
    participant API as Business API
    C->>OP: Authorization Code + PKCE
    OP-->>C: ID token và access token theo resource/scope
    C->>C: Xác minh ID token
    C->>UI: Gửi access token dành cho UserInfo
    UI-->>C: Claim hồ sơ, gồm sub
    C->>C: So khớp sub với ID token
    C->>API: Gửi access token dành cho API
    API->>API: Xác minh token và kiểm tra policy/tài nguyên
    API-->>C: Chỉ trả dữ liệu được phép
~~~

Quy trình tổng quát:

1. Client thực hiện OIDC Authorization Code Flow với PKCE và xin scope cần thiết.
2. Client xác minh ID token theo OIDC trước khi tạo phiên đăng nhập.
3. Nếu cần thông tin hồ sơ, client gọi UserInfo bằng access token mà OP cấp cho UserInfo endpoint.
4. Client kiểm tra claim sub trong UserInfo response khớp chính xác với sub của ID token đã xác minh trong cùng phiên.
5. Khi gọi API nghiệp vụ, client dùng access token dành cho đúng API/resource và gửi qua TLS.
6. API tự xác minh token, audience, thời hạn, issuer và quyền; sau đó đánh giá quyền trên tài nguyên được yêu cầu.

Access token dành cho UserInfo không nhất thiết dùng được ở API nghiệp vụ. Nếu OP phát hành token với audience riêng cho UserInfo, API khác phải từ chối token đó. Client không nên giả định một access token có thể dùng cho mọi endpoint.

## 5. Kiểm tra subject giữa UserInfo và ID token

OIDC quy định claim sub là định danh chủ thể. Khi client sử dụng UserInfo endpoint cùng một luồng xác thực, client phải xác nhận sub trong UserInfo response khớp chính xác với sub trong ID token đã xác minh. Nếu hai giá trị khác nhau, client không được sử dụng các claim UserInfo đó để cập nhật hồ sơ của phiên hiện tại.

So khớp sub giúp phát hiện phản hồi UserInfo không thuộc người dùng của ID token, chẳng hạn token bị ghép nhầm, access token thuộc phiên khác hoặc cấu hình issuer/client sai. Client cũng phải gọi đúng UserInfo endpoint được công bố trong metadata của issuer đã tin cậy và bảo vệ access token khi truyền.

Không dùng email, name hoặc preferred_username để thay thế việc so khớp sub. Những thuộc tính đó có thể thay đổi, trùng nhau hoặc được provider cấp theo chính sách khác nhau. Khi có nhiều issuer, định danh liên kết nên gắn với cặp issuer và subject, không chỉ một giá trị subject đơn lẻ.

## 6. API phải xác minh access token độc lập

Resource server không nên dựa vào kết quả UserInfo do client gửi lên để quyết định yêu cầu API có hợp lệ hay không. Client là bên gọi API và có thể bị sửa đổi hoặc bị xâm nhập; dữ liệu do client tự khai báo không phải bằng chứng đáng tin cậy.

API cần xác minh access token theo định dạng và hợp đồng của Authorization Server:

- **Issuer:** token phải do issuer tin cậy phát hành.
- **Audience/resource:** token phải dành cho API đang nhận yêu cầu.
- **Thời hạn:** token chưa hết hạn và thỏa các điều kiện thời gian.
- **Chữ ký hoặc introspection:** JWT phải được xác minh chữ ký và thuật toán theo cấu hình tin cậy; opaque token phải được kiểm tra trạng thái qua introspection hoặc cơ chế được triển khai.
- **Token type và ngữ cảnh:** token phải đúng loại được API chấp nhận; không dùng ID token làm access token.
- **Scope/permission:** token phải có quyền cần thiết cho hành động API.
- **Chủ thể và client:** API xác định đúng subject, client hoặc actor theo mô hình ủy quyền.

Nếu API nhận JWT access token, việc decode payload không phải xác minh. API cần kiểm tra chữ ký bằng khóa tin cậy, issuer, audience, thời hạn và các claim theo profile token mà hệ thống đã thống nhất. Nếu API nhận opaque token, API có thể dùng introspection để xác nhận token còn active và lấy thông tin quyền theo hợp đồng.

## 7. Quyền trên từng tài nguyên phải được kiểm tra tại API

Scope thường biểu diễn nhóm hành động ở cấp API hoặc chức năng, ví dụ orders.read, orders.write hoặc documents.share. Scope không nhất thiết nói người dùng được truy cập mọi đơn hàng hoặc tài liệu. Resource server cần đánh giá quyền trên đối tượng cụ thể.

Một quyết định cho phép có thể phụ thuộc:

| Thành phần | Ví dụ câu hỏi |
|---|---|
| Subject | Người dùng hoặc workload nào đang yêu cầu? |
| Client/actor | Ứng dụng nào đang đại diện hoặc dịch vụ nào đang thực hiện? |
| Action | Đang đọc, cập nhật, xóa hay chia sẻ? |
| Resource | Bản ghi nào, thuộc tenant nào, có trạng thái gì? |
| Relationship | Chủ thể có phải chủ sở hữu, thành viên nhóm hoặc người được chia sẻ không? |
| Context | Phiên còn hiệu lực không, có yêu cầu MFA, thiết bị hoặc mức rủi ro nào không? |
| Current policy | Vai trò, membership và quy tắc hiện tại có cho phép hành động không? |

Ví dụ: token có scope documents.read và audience là Documents API. API vẫn phải kiểm tra người dùng có quyền đọc tài liệu D-42 hay không. Nếu tài liệu thuộc tenant khác hoặc người dùng đã bị gỡ khỏi nhóm, API phải từ chối dù token vẫn hợp lệ.

Đây là kiểm tra quyền ở cấp đối tượng. Nếu API chỉ kiểm tra scope mà không kiểm tra object ownership hoặc tenant boundary, có thể xảy ra lỗi Broken Object Level Authorization (BOLA/IDOR).

## 8. Vì sao claim trong UserInfo không thay thế policy hiện tại?

UserInfo có thể trả các claim tùy chỉnh như department, organization, group hoặc role nếu provider hỗ trợ. Những claim này có thể hữu ích làm thuộc tính đầu vào cho policy, nhưng không tự động trở thành quyết định cho phép.

Có một số giới hạn:

- Claim phản ánh trạng thái tại thời điểm provider tạo response; vai trò hoặc membership có thể đã thay đổi sau đó.
- Claim có thể chỉ có ý nghĩa trong hệ thống nguồn và không tương ứng với role của API đích.
- Một tên claim như admin hoặc groups không có ngữ nghĩa phổ quát; client và API phải có hợp đồng rõ về issuer, nguồn và cách diễn giải.
- UserInfo response thường được lấy qua access token của một phiên; API không nên tin một bản JSON do client gửi lên mà không có ràng buộc tin cậy.
- Dữ liệu hồ sơ có thể được cache; cache cũ có thể khiến quyết định quyền không phản ánh trạng thái hiện tại.

Nếu tổ chức muốn dùng thuộc tính từ OP trong policy API, cần xác định nguồn tin cậy, issuer, subject, thời điểm cập nhật, phạm vi tenant, thời hạn cache và cách xử lý thu hồi. Với thao tác nhạy cảm, API nên kiểm tra trạng thái quyền tại hệ thống có thẩm quyền thay vì chỉ dựa vào claim cũ.

## 9. Scope, consent và dữ liệu hồ sơ

Scope OIDC điều khiển nhóm claim mà client yêu cầu từ OP. Consent là quyết định cho phép client nhận dữ liệu hoặc thực hiện hành động theo chính sách provider. Cả hai giúp giới hạn việc chia sẻ thông tin, nhưng không thay thế authorization tại API nghiệp vụ.

| Scope | Dữ liệu thường được yêu cầu | Không đồng nghĩa với |
|---|---|---|
| openid | ID token và xác thực OIDC. | Quyền gọi mọi API. |
| profile | Một số claim hồ sơ như tên hoặc ảnh. | Quyền xem hoặc sửa hồ sơ nghiệp vụ của mọi người. |
| email | Claim email và có thể email_verified. | Quyền gửi thư, đổi email tài khoản hoặc truy cập dữ liệu riêng. |
| address | Claim địa chỉ nếu OP hỗ trợ. | Quyền truy cập địa chỉ giao hàng hoặc hồ sơ của người khác trong ứng dụng. |
| phone | Claim số điện thoại theo hỗ trợ của OP. | Quyền thay đổi số điện thoại hoặc thực hiện giao dịch qua SMS. |

Client nên xin scope tối thiểu theo chức năng. Một ứng dụng chỉ cần hiển thị tên có thể không cần email hoặc phone. Nếu người dùng từ chối một scope, client phải xử lý trạng thái thiếu claim phù hợp, không tự coi consent bị từ chối là quyền API bị thu hồi hoặc cố xin mọi scope không liên quan.

Scope API như orders.read do Authorization Server định nghĩa riêng với scope OIDC profile/email. Tên scope chỉ có ý nghĩa theo hợp đồng của issuer/resource server; không nên suy diễn quyền nghiệp vụ từ một scope hồ sơ.

## 10. Mã lỗi và cách xử lý

UserInfo và API nghiệp vụ có thể trả lỗi khác nhau:

| Tình huống | Phản hồi thường gặp | Cách client/API xử lý |
|---|---|---|
| Access token thiếu, hết hạn hoặc không hợp lệ tại UserInfo | 401 Unauthorized, thường kèm Bearer error invalid_token. | Client làm mới token theo quy trình được phép hoặc yêu cầu xác thực lại. |
| Token hợp lệ nhưng thiếu scope cần cho UserInfo | 403 Forbidden hoặc lỗi insufficient_scope theo hợp đồng. | Yêu cầu quyền phù hợp nếu chức năng thực sự cần và provider cho phép. |
| UserInfo sub không khớp ID token | Client từ chối response. | Không cập nhật hồ sơ; kiểm tra transaction, issuer và token đã dùng. |
| API nhận token sai audience | API từ chối token, thường là 401. | Client lấy access token cho đúng resource/API. |
| API nhận token hợp lệ nhưng thiếu scope | Thường 403 Forbidden. | Client xử lý thiếu quyền; không gọi UserInfo để tìm cách vượt qua. |
| Scope đủ nhưng chủ thể không có quyền với đối tượng | Thường 403 hoặc 404 theo chính sách chống lộ thông tin. | API từ chối; không nâng scope để thay quyền ownership/membership. |
| Provider không cung cấp một claim hồ sơ | Claim bị thiếu hoặc response chỉ có tập claim được phép. | Client hiển thị trạng thái chưa có dữ liệu hoặc bỏ qua trường tùy chọn. |

Không phải mọi lỗi 403 đều có thể khắc phục bằng cách xin thêm scope. Nếu người dùng không có quyền trên tài nguyên cụ thể, xin thêm scope chung không tạo ra quyền sở hữu hoặc membership.

## 11. Cache và độ mới của dữ liệu

Client có thể cache claim hồ sơ để giảm số lần gọi UserInfo, nhưng cần xác định thời hạn và cách cập nhật. Tên hiển thị có thể chấp nhận trễ một khoảng ngắn; trạng thái tài khoản, khóa người dùng hoặc quyền truy cập thường cần được cập nhật nhanh hơn.

Không nên dùng cache UserInfo làm nguồn duy nhất cho quyết định cấp quyền có tác động lớn. Khi người dùng bị gỡ khỏi nhóm hoặc tài khoản bị khóa, dữ liệu cache có thể còn cũ. API cần kiểm tra trạng thái hiện tại hoặc sử dụng cơ chế thu hồi/sự kiện phù hợp với mục tiêu thời gian.

Nếu cache UserInfo, nên:

- Gắn cache với cặp issuer/subject và client/tenant thích hợp.
- Chỉ lưu các claim cần thiết.
- Đặt TTL dựa trên độ nhạy của dữ liệu và mức độ thay đổi.
- Xóa hoặc cập nhật cache khi nhận sự kiện đáng tin cậy từ provider.
- Không cache access token như một phần của hồ sơ.
- Tránh để một subject ở issuer khác ghi đè dữ liệu cache của subject hiện tại.

## 12. Quyền riêng tư và bảo vệ dữ liệu UserInfo

UserInfo có thể chứa dữ liệu cá nhân. Client cần bảo vệ access token dùng để gọi endpoint và bảo vệ claim nhận về:

- Chỉ xin scope cần thiết và giải thích mục đích sử dụng.
- Gọi UserInfo qua TLS và không đưa bearer token vào URL.
- Không ghi access token hoặc toàn bộ response vào log, trace hay analytics.
- Giới hạn người và dịch vụ được đọc hồ sơ đã đồng bộ.
- Không chia sẻ claim cho dịch vụ downstream nếu không có mục đích và quyền phù hợp.
- Có thời hạn lưu, quy trình xóa và xử lý khi consent bị thu hồi.
- Tránh đưa claim nhạy cảm vào URL, tên file hoặc thông báo lỗi.

Client nên phân biệt dữ liệu cần cho giao diện với dữ liệu cần cho authorization. Ví dụ, email có thể hiển thị trong trang hồ sơ nhưng không nên trở thành điều kiện cho phép đọc tài liệu. Quyết định quyền phải dựa trên policy và quan hệ tài nguyên, không dựa vào việc một trường hồ sơ có giá trị hay không.

## 13. Ví dụ tổng hợp: ứng dụng quản lý tài liệu

Một ứng dụng yêu cầu scope openid profile email để đăng nhập và hiển thị tên/email người dùng. Ứng dụng cũng cần gọi Documents API để đọc tài liệu. Authorization Server cấp một access token có audience dành cho Documents API và scope documents.read theo consent/chính sách.

Sau khi đăng nhập, client gọi UserInfo bằng token dành cho UserInfo endpoint và nhận name, email, sub. Client xác minh sub khớp ID token đã xác minh rồi hiển thị hồ sơ. Khi người dùng mở tài liệu D-42, client gửi access token dành cho Documents API.

Documents API xác minh issuer, chữ ký hoặc introspection, audience, thời hạn và scope documents.read. API tiếp tục kiểm tra người dùng có thuộc tenant của D-42 và có quyền đọc tài liệu đó hay không. Nếu người dùng không phải thành viên được phép, API trả từ chối dù UserInfo response hợp lệ và scope documents.read có trong token.

Nếu client cố gửi JSON UserInfo có trường role=admin để gọi API, API phải bỏ qua dữ liệu do client tự khai báo. Quyết định quyền chỉ dựa trên token đã xác minh và policy có thẩm quyền ở phía server. Nếu provider cung cấp claim role đáng tin cậy, API chỉ có thể dùng nó theo hợp đồng và độ mới đã xác định, vẫn phải áp dụng kiểm tra tài nguyên/tenant.

## 14. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng UserInfo để quyết định quyền API | Hồ sơ hợp lệ bị hiểu nhầm là quyền truy cập. | API xác minh access token và thực thi policy riêng. |
| Dùng ID token gọi API nghiệp vụ | Nhầm audience và mục đích token. | Dùng access token dành cho đúng resource server. |
| Không so khớp UserInfo sub với ID token | Có thể gắn hồ sơ của subject khác vào phiên. | So khớp sub chính xác trước khi dùng claim. |
| Tin JSON hồ sơ do client gửi | Client có thể tự khai role hoặc email. | Không tin dữ liệu client; xác minh credential tại API. |
| Coi profile/email scope là quyền nghiệp vụ | Quyền API bị mở rộng sai. | Phân biệt scope OIDC với scope API do resource server định nghĩa. |
| Chỉ kiểm tra scope, bỏ qua quyền trên đối tượng | Có thể đọc/sửa dữ liệu tenant hoặc người dùng khác. | Kiểm tra ownership, membership, tenant và trạng thái tài nguyên. |
| Dùng claim role cũ làm quyết định vĩnh viễn | Quyền đã bị thu hồi vẫn được chấp nhận. | Đặt TTL phù hợp và kiểm tra policy hiện tại cho thao tác nhạy cảm. |
| Dùng token có audience cho UserInfo tại API khác | Token bị dùng sai resource. | Kiểm tra audience ở từng resource server. |
| Ghi token hoặc UserInfo vào log | Lộ bearer credential và dữ liệu cá nhân. | Redact token, giới hạn log và tối thiểu hóa claim. |
| Xin mọi scope ngay từ đầu | Thu thập dữ liệu quá mức và làm consent khó hiểu. | Least privilege và incremental authorization. |

## 15. Nguyên tắc cần ghi nhớ

1. UserInfo là protected resource cung cấp claim hồ sơ cho client có access token hợp lệ.
2. ID token xác nhận kết quả OIDC cho client; access token dùng để truy cập resource server; hai loại không thay thế nhau.
3. Khi dùng UserInfo, client phải xác nhận sub khớp với sub của ID token đã xác minh.
4. UserInfo không quyết định người dùng được phép truy cập tài nguyên nghiệp vụ nào.
5. API phải tự xác minh access token, audience, issuer, thời hạn, scope và ngữ cảnh.
6. API phải kiểm tra quyền trên đối tượng, tenant, ownership, membership và policy hiện tại.
7. Scope profile/email điều khiển claim hồ sơ; scope API phải được định nghĩa riêng theo hợp đồng authorization.
8. Claim tùy chỉnh từ UserInfo chỉ có thể là thuộc tính đầu vào cho policy khi nguồn, issuer, subject và độ mới được xác định; không phải quyết định cho phép tự động.
9. Giới hạn claim thu thập, bảo vệ access token và dữ liệu hồ sơ trong lưu trữ, log và hệ thống downstream.

Khi tích hợp UserInfo, hãy dùng endpoint để lấy đúng dữ liệu hồ sơ mà người dùng đã cho phép chia sẻ, xác minh subject trước khi cập nhật giao diện hoặc hồ sơ, rồi để từng API xác minh access token và quyết định quyền theo tài nguyên cụ thể. Cách phân chia này giữ rõ ranh giới giữa xác thực danh tính, chia sẻ claim và ủy quyền truy cập.
