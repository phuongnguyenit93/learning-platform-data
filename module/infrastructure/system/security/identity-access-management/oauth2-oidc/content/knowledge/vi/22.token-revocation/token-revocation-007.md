# Vô hiệu hóa tài khoản, client hoặc quyền tài nguyên

Trong OAuth 2.0 và OpenID Connect (OIDC), quyền truy cập có thể cần bị dừng khi người dùng rời tổ chức, tài khoản bị khóa, client bị xâm nhập, thiết bị bị mất hoặc một quyền trên tài nguyên bị thu hồi. Việc đánh dấu một tài khoản là disabled ở hệ thống quản lý danh tính chưa chắc làm access token đang lưu ở các dịch vụ ngừng hoạt động ngay lập tức. Tương tự, thu hồi một token không tự động xóa mọi phiên, quyền cục bộ hoặc bản sao dữ liệu mà client đã nhận.

Vô hiệu hóa an toàn cần phối hợp nhiều lớp: hệ thống quản lý danh tính xác định trạng thái tài khoản; Authorization Server (AS) ngừng cấp quyền và thu hồi grant/token; Resource Server (RS) từ chối credential hoặc quyền đã bị vô hiệu; ứng dụng kết thúc phiên và xử lý dữ liệu theo chính sách. Phạm vi cần vô hiệu hóa phải được xác định rõ: một người dùng, một client, một grant, một token family hay chỉ một quyền trên một resource.

## 1. Phân biệt các đối tượng cần vô hiệu hóa

Những đối tượng sau có vòng đời và tác động khác nhau:

| Đối tượng | Ý nghĩa | Ví dụ lý do vô hiệu hóa |
|---|---|---|
| User account | Danh tính con người trong hệ thống quản lý người dùng hoặc OP. | Nhân viên nghỉ việc, tài khoản bị chiếm đoạt, vi phạm chính sách. |
| Client | Ứng dụng, dịch vụ hoặc workload đã đăng ký với AS. | Client secret/private key bị lộ, ứng dụng ngừng vận hành. |
| Authorization grant/consent | Quyền mà người dùng hoặc quản trị viên đã cấp cho một client. | Người dùng rút consent, quản trị viên gỡ quyền ứng dụng. |
| Access token | Credential ngắn hạn dùng gọi một resource server. | Token bị lộ hoặc cần chặn ngay. |
| Refresh token/token family | Credential dùng lấy access token mới; family có thể gồm các refresh token kế tiếp nhau do rotation. | Phát hiện replay, mất thiết bị, đăng xuất hoặc deprovision. |
| Resource permission | Quyền truy cập một API, tenant, project, file hoặc bản ghi cụ thể. | Người dùng bị gỡ khỏi nhóm, tài liệu đổi chủ sở hữu, quyền chia sẻ hết hạn. |
| Application session | Phiên đăng nhập cục bộ do RP/application quản lý. | Đăng xuất, khóa tài khoản, thay đổi mức rủi ro. |

Không đồng nhất các hành động này. Khóa tài khoản có thể cần dừng mọi phiên và grant của người dùng; thu hồi một consent có thể chỉ ảnh hưởng một client; gỡ quyền đọc một tài liệu có thể chỉ tác động một resource mà không cần kết thúc toàn bộ phiên đăng nhập.

## 2. Vô hiệu hóa tài khoản người dùng

Khi tài khoản người dùng bị disable, hệ thống phải ngăn đăng nhập mới và xác định cách xử lý các phiên, grant và token hiện có. Một trạng thái disabled ở directory hoặc OP không tự động được mọi RS biết đến, đặc biệt khi RS xác minh JWT offline.

Quy trình điển hình:

1. Hệ thống có thẩm quyền chuyển tài khoản sang trạng thái disabled/blocked và ghi nhận thời điểm, lý do, người hoặc hệ thống thực hiện.
2. OP từ chối các lần xác thực mới và không cấp thêm authorization code hoặc token cho tài khoản.
3. Thu hồi các refresh token, grant hoặc consent liên quan theo phạm vi chính sách.
4. Kết thúc phiên SSO và các phiên RP/application được quản lý nếu cơ chế tích hợp hỗ trợ.
5. Thông báo trạng thái tài khoản đến RS hoặc hệ thống policy qua introspection, event hoặc cơ chế đồng bộ đáng tin cậy.
6. RS từ chối request mới khi subject bị vô hiệu hóa, kể cả khi access token tự chứa chưa hết hạn nếu policy yêu cầu chặn ngay.
7. Xử lý quyền trên resource, dữ liệu, tài khoản downstream và các credential khác theo quy trình deprovision.
8. Ghi audit và xác nhận các hệ thống quan trọng đã áp dụng thay đổi.

Với thao tác rủi ro cao như khóa tài khoản do nghi ngờ chiếm đoạt, cần ưu tiên tốc độ thu hồi. Có thể phải vô hiệu hóa phiên và refresh token ngay, phát sự kiện khẩn đến RS và yêu cầu kiểm tra trạng thái hiện tại thay vì chờ access token hết hạn.

### Khóa tạm thời và xóa tài khoản

Khóa tạm thời và xóa tài khoản là hai trạng thái khác nhau. Tài khoản bị khóa có thể được mở lại sau khi xử lý sự cố; tài khoản bị xóa có thể cần deprovision và xử lý dữ liệu theo nghĩa vụ lưu giữ. Hệ thống nên lưu trạng thái, lý do và thời điểm thay đổi riêng để không vô tình kích hoạt lại tài khoản đã bị deprovision.

Không nên chỉ xóa bản ghi người dùng khỏi database ngay khi nhận yêu cầu. Hệ thống có thể cần giữ một định danh/tombstone tối thiểu để nhận diện và chặn token, phiên hoặc event cũ, đồng thời hoàn tất audit và xử lý dữ liệu theo chính sách.

## 3. Vô hiệu hóa client hoặc workload

Client cần bị vô hiệu hóa khi ứng dụng không còn được tin cậy, credential bị lộ, workload bị decommission hoặc quyền ứng dụng đã bị cấp sai. Disable client ở AS thường ngăn các lần xác thực client và yêu cầu token mới, nhưng không bảo đảm mọi access token đã phát hành đều bị từ chối tức thì.

Quy trình nên gồm:

- Disable client registration hoặc workload identity tại AS/identity platform.
- Thu hồi client secret, private key, certificate hoặc federated trust liên quan.
- Thu hồi grant, refresh token và token family gắn với client theo policy.
- Dừng workload/job/runner hoặc instance đã bị xâm nhập.
- Thông báo cho RS chặn client ID hoặc actor identity bị vô hiệu hóa.
- Xoay credential của các client khác nếu chúng dùng chung secret/key và có nguy cơ bị ảnh hưởng.
- Rà soát audit log để tìm token và resource đã được truy cập.

Mỗi workload nên có client identity và credential riêng theo ứng dụng, môi trường và ranh giới tin cậy. Nếu nhiều dịch vụ dùng chung một client credential, việc vô hiệu hóa một dịch vụ có thể làm gián đoạn các dịch vụ còn lại và khó xác định request nào cần chặn.

Không nhầm việc disable client với việc thu hồi quyền của người dùng. Một client có thể được dùng bởi nhiều người dùng; disable client có thể chặn toàn bộ ứng dụng, trong khi revoke một user grant chỉ ảnh hưởng quyền của một người đối với client đó.

## 4. Thu hồi quyền trên một resource cụ thể

Không phải mọi thay đổi quyền đều yêu cầu vô hiệu hóa tài khoản hoặc toàn bộ token. Ví dụ, người dùng bị gỡ khỏi một project, tài liệu được chuyển sang chủ sở hữu khác hoặc một quyền chia sẻ hết hạn. Trong trường hợp này, RS cần đánh giá quyền hiện tại trên resource khi xử lý request.

Một quyết định truy cập có thể phụ thuộc:

- Subject: người dùng hoặc workload đang yêu cầu.
- Actor/client: ứng dụng hoặc dịch vụ thực hiện request.
- Action: read, write, delete, share hoặc export.
- Resource: file, project, tenant, bản ghi hoặc API cụ thể.
- Relationship: ownership, membership, delegated access hoặc quyền chia sẻ.
- Context: trạng thái tài khoản, phiên, thiết bị và mức rủi ro.
- Policy version/current state: quyền hiện tại trong hệ thống có thẩm quyền.

Ví dụ, Alice có access token chứa scope documents.read. Khi Alice bị gỡ khỏi nhóm được chia sẻ tài liệu D-42, token vẫn có thể còn hạn và scope vẫn hợp lệ ở cấp API. Documents API phải kiểm tra membership/relationship hiện tại và từ chối đọc D-42. Không cần thu hồi mọi token của Alice nếu chỉ quyền trên tài liệu này thay đổi và policy cho phép kiểm tra ở resource server.

### Scope không thay thế quyền trên đối tượng

Scope như documents.read thường cho phép gọi chức năng đọc tài liệu trong phạm vi ứng dụng. Nó không chứng minh chủ thể được đọc mọi tài liệu. Nếu RS chỉ kiểm tra scope, quyền đã bị gỡ khỏi resource vẫn có thể được sử dụng cho đến khi token hết hạn.

Đối với quyền resource có thể thay đổi thường xuyên, RS nên truy vấn policy/relationship hiện tại hoặc dùng cache có TTL ngắn và cơ chế invalidation. Không lưu quyền sở hữu hoặc membership vào cache vô thời hạn.

## 5. OAuth token revocation endpoint

RFC 7009 định nghĩa token revocation endpoint để client yêu cầu AS thu hồi token. Client gửi token cần thu hồi và có thể kèm token_type_hint. AS phải xác thực client theo quy định áp dụng cho loại client và endpoint.

Ví dụ yêu cầu:

~~~http
POST /oauth2/revoke HTTP/1.1
Host: identity.example.net
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

token=<token-value>&token_type_hint=refresh_token
~~~

Các điểm quan trọng:

- Gửi request qua TLS; token là credential nên không đưa vào URL hoặc log.
- Dùng đúng revocation endpoint được công bố/cấu hình cho AS.
- Client confidential phải xác thực theo phương thức đã đăng ký; public client gửi định danh client theo yêu cầu của AS nhưng không có shared secret.
- token_type_hint chỉ là gợi ý để AS tìm token; nó không thay thế việc xác minh token.
- Theo RFC 7009, phản hồi thành công không tiết lộ token có hợp lệ hay đã bị thu hồi hay không; client không nên dựa vào response để suy ra trạng thái chi tiết.
- Theo RFC 7009, khi token được thu hồi là refresh token, AS SHOULD thu hồi cả access token dựa trên cùng authorization grant. Khi token được thu hồi là access token, AS MAY thu hồi refresh token tương ứng. Đây là hành vi theo grant liên quan; client vẫn cần hiểu chính sách và khả năng thực tế của provider.

Ví dụ response thành công:

~~~http
HTTP/1.1 200 OK
Content-Length: 0
~~~

AS trả kết quả thành công ngay cả khi token gửi lên không hợp lệ hoặc đã bị thu hồi, nhằm tránh tạo oracle tiết lộ trạng thái token. Client nên xem response thành công là yêu cầu revocation đã được endpoint xử lý theo giao thức, không phải bằng chứng rằng mọi RS đã cập nhật trạng thái tức thời.

## 6. Thu hồi refresh token và token family

Refresh token có thể tồn tại lâu hơn access token và cho phép client lấy access token mới. Khi cần chặn quyền lâu dài, thu hồi refresh token thường là bước quan trọng vì nếu refresh token còn hoạt động, client có thể tiếp tục nhận access token mới.

Nếu AS hỗ trợ refresh token rotation, mỗi lần sử dụng refresh token sẽ phát hành token kế tiếp và vô hiệu hóa token trước đó. Các token liên quan có thể được quản lý như một token family hoặc grant lineage.

Khi phát hiện refresh token cũ đã bị dùng lại sau khi rotation, AS có thể coi đây là dấu hiệu token bị sao chép và thu hồi toàn bộ family. Chính sách cụ thể cần được công bố và triển khai nhất quán; client phải xử lý yêu cầu đăng nhập lại khi family bị thu hồi.

Một quy trình revoke family có thể gồm:

1. Xác định grant/family liên quan đến subject, client và thiết bị.
2. Vô hiệu hóa refresh token hiện tại và các token kế tiếp trong family.
3. Không cho family tạo access token mới.
4. Thu hồi access token liên quan nếu AS hỗ trợ cascade hoặc RS có cơ chế kiểm tra trạng thái.
5. Kết thúc phiên RP/application tương ứng.
6. Ghi nhận lý do, thời điểm và tín hiệu phát hiện replay.

Không phải mọi AS đều biểu diễn family theo cùng một cách hoặc hỗ trợ thu hồi family qua một API riêng. Nếu provider chỉ hỗ trợ revoke một refresh token, cần xác định cách revoke grant/session liên quan và cách RS chặn access token đang còn hạn.

## 7. Giới hạn của việc thu hồi JWT access token

JWT access token thường tự chứa claim và chữ ký. RS có thể xác minh token offline bằng public key mà không cần hỏi AS mỗi request. Điều này tăng khả năng mở rộng nhưng tạo ra giới hạn: khi AS thu hồi token hoặc disable user/client, RS không tự biết thay đổi nếu chỉ kiểm tra chữ ký và thời hạn.

Ví dụ:

1. Alice nhận JWT access token có exp sau 20 phút.
2. Quản trị viên disable tài khoản Alice và thu hồi refresh token lúc phút thứ 5.
3. JWT vẫn có chữ ký hợp lệ và exp chưa đến.
4. RS chỉ xác minh chữ ký, issuer, audience và exp nên vẫn chấp nhận token đến khi hết hạn.

Đây không nhất thiết là lỗi mật mã; đó là hệ quả của mô hình xác minh offline. Nếu yêu cầu vô hiệu hóa ngay, RS cần thêm cơ chế trạng thái:

- Introspection cho token mà AS có thể đánh dấu inactive.
- Denylist theo jti hoặc token identifier, nếu token có định danh và hệ thống phân phối denylist đáng tin cậy.
- Account/client status lookup hoặc policy check tại hệ thống có thẩm quyền.
- Event-driven invalidation để RS nhận tín hiệu thu hồi.
- Access token lifetime ngắn để giới hạn thời gian tồn tại nếu không có kiểm tra tức thời.

Không có cơ chế nào tự động phù hợp cho mọi hệ thống. Cần xác định mục tiêu thời gian thu hồi, độ sẵn sàng, tải AS và hậu quả nếu một token đã thu hồi vẫn được chấp nhận trong vài phút.

## 8. Introspection và trạng thái token

RFC 7662 định nghĩa introspection endpoint để RS hỏi AS về trạng thái token. AS có thể trả thuộc tính active, scope, client_id, sub, aud, exp và các claim khác theo profile.

Ví dụ phản hồi:

~~~json
{
  "active": true,
  "scope": "documents.read",
  "client_id": "document-portal",
  "sub": "user-42",
  "aud": ["documents-api"],
  "exp": 1796400000
}
~~~

Khi token bị thu hồi hoặc subject/client không còn được phép theo chính sách introspection, AS có thể trả active=false. RS chỉ nên sử dụng introspection endpoint của issuer tin cậy, xác thực RS, gửi token qua TLS và không ghi token vào log.

Introspection tăng độ mới của trạng thái nhưng tạo thêm phụ thuộc mạng. RS có thể cache kết quả trong thời gian ngắn; TTL càng dài thì thay đổi thu hồi càng chậm được áp dụng. Với API nhạy cảm, có thể dùng TTL rất ngắn hoặc kiểm tra trực tiếp trạng thái ở các thao tác quan trọng.

active=true không tự động có nghĩa request được phép. RS vẫn phải kiểm tra audience, scope, subject, actor, tenant và quyền trên resource. Introspection xác nhận trạng thái token; authorization vẫn là trách nhiệm của RS.

## 9. Propagation: làm sao mọi Resource Server biết quyền đã bị thu hồi?

Trong hệ thống có nhiều API, gateway, cache và dịch vụ downstream, một sự kiện disable/revoke cần được truyền đến các điểm thực thi quyền. Nếu chỉ cập nhật ở AS, các RS xác minh JWT offline có thể tiếp tục chấp nhận token cũ.

Các cách phổ biến:

| Cơ chế | Cách hoạt động | Đánh đổi |
|---|---|---|
| Introspection mỗi request | RS hỏi AS trạng thái token khi xử lý request. | Trạng thái mới, nhưng tăng latency và phụ thuộc AS. |
| Introspection cache ngắn | RS cache active/status trong một TTL nhỏ. | Giảm tải; có độ trễ thu hồi tối đa theo TTL và propagation. |
| Denylist | RS kiểm tra token ID hoặc jti trong danh sách bị chặn. | Có thể chặn nhanh; cần phân phối, lưu trữ và dọn dữ liệu nhất quán. |
| Event/pub-sub | AS hoặc identity platform phát sự kiện disable/revoke đến RS. | Gần thời gian thực; cần xác thực event, retry và xử lý mất kết nối. |
| Account/client status lookup | RS kiểm tra trạng thái subject/client ở hệ thống có thẩm quyền. | Kiểm soát theo danh tính; tăng phụ thuộc và cần cache hợp lý. |
| Token lifetime ngắn | Token tự hết hạn nhanh. | Đơn giản; không phải thu hồi tức thời và có thể tăng tần suất cấp token. |

Một hệ thống có thể kết hợp nhiều cơ chế. Ví dụ, dùng JWT lifetime ngắn cho request thông thường, event để vô hiệu hóa client/user, và introspection hoặc status check cho thao tác chuyển tiền, xóa dữ liệu hoặc thay đổi quyền quản trị.

### Bảo vệ kênh sự kiện

Sự kiện revoke/disable có thể ảnh hưởng trực tiếp đến quyền truy cập nên phải xác minh nguồn gửi:

- Dùng mTLS, chữ ký sự kiện hoặc credential service-to-service theo hợp đồng.
- Gắn event ID, issuer, subject/client/resource, thời điểm và version.
- Chống replay và xử lý idempotent; nhận lại event không tạo tác động lặp ngoài ý muốn.
- Có retry, dead-letter queue và đối soát khi RS không nhận được event.
- Không cho caller tùy ý phát event disable user hoặc client.
- Ghi audit kết quả áp dụng event ở từng RS quan trọng.

Nếu event đến sai thứ tự, RS cần dùng version hoặc timestamp có quy tắc rõ ràng. Một event cũ không được phép kích hoạt lại quyền đã bị thu hồi bởi event mới hơn.

## 10. Vô hiệu hóa quyền resource mà không thu hồi toàn bộ token

Khi chỉ một quyền trên tài nguyên thay đổi, thu hồi toàn bộ token của người dùng có thể gây gián đoạn không cần thiết. Thay vào đó, RS nên kiểm tra policy và relationship hiện tại ở thời điểm request.

Ví dụ: Bob vẫn là người dùng đang hoạt động và có token documents.read, nhưng quản trị viên gỡ Bob khỏi project P-9. Project API cần từ chối truy cập project P-9 ngay khi membership change được áp dụng. Token của Bob vẫn có thể dùng để đọc project P-2 nếu quyền đó còn hiệu lực.

Các mô hình triển khai:

- **Centralized policy decision:** RS hỏi policy service về subject/action/resource.
- **Relationship-based authorization:** RS kiểm tra ownership, membership và sharing relation.
- **Versioned permissions:** token hoặc request mang version, RS đối chiếu với version hiện tại.
- **Event invalidation:** khi quyền đổi, cache quyền liên quan được xóa hoặc cập nhật.
- **Short-lived authorization cache:** cache chỉ giữ trong khoảng thời gian chấp nhận được.

Nếu quyền tài nguyên được nhúng vào JWT claim, cần hiểu rằng claim là snapshot tại thời điểm phát hành. Khi permission bị thu hồi, token cũ có thể tiếp tục mang claim cũ. Không dùng snapshot dài hạn làm nguồn quyết định duy nhất cho quyền có thể thay đổi nhanh.

## 11. Vô hiệu hóa nhiều lớp trong một quy trình deprovision

Khi một nhân viên nghỉ việc, quy trình không nên dừng ở thao tác disable tài khoản trong OP. Có thể cần:

1. Disable user account và chặn xác thực mới.
2. Thu hồi consent/grant và refresh token của các client liên quan.
3. Kết thúc phiên SSO và phiên ứng dụng theo khả năng tích hợp.
4. Chặn access token hiện tại tại RS theo mục tiêu thời gian thu hồi.
5. Gỡ role, group membership, tenant membership và quyền resource.
6. Disable client/workload credential nếu tài khoản bị xâm nhập liên quan đến workload.
7. Deprovision tài khoản ở ứng dụng downstream qua SCIM, event hoặc API quản trị.
8. Thu hồi API key, certificate, SSH key hoặc credential khác ngoài OAuth/OIDC nếu thuộc phạm vi offboarding.
9. Giữ tombstone/audit tối thiểu để ngăn tái tạo tài khoản ngoài ý muốn.
10. Xác nhận các hệ thống trọng yếu đã áp dụng và xử lý lỗi một phần.

Các bước có thể chạy song song nếu độc lập, nhưng phải có trạng thái theo dõi. Một quy trình deprovision cần xử lý trường hợp một hệ thống downstream tạm thời không khả dụng, retry có giới hạn và cảnh báo khi chưa thu hồi xong.

## 12. Thời gian thu hồi và mục tiêu vận hành

“Thu hồi ngay lập tức” cần được chuyển thành mục tiêu đo lường. Ví dụ, tổ chức có thể quy định:

| Loại thay đổi | Mục tiêu áp dụng | Cơ chế phù hợp |
|---|---|---|
| Client credential bị lộ | Chặn yêu cầu token mới ngay; chặn API trong vài giây/phút theo mức rủi ro. | Disable client/key, event khẩn, denylist hoặc status check. |
| User account bị chiếm đoạt | Chặn đăng nhập mới và phiên/token hiện tại theo SLA sự cố. | Disable account, revoke grant/family, event và introspection. |
| Consent bị thu hồi | Không cấp token mới; RS ngừng quyền theo thời hạn policy. | Revoke grant/refresh token, status propagation. |
| Quyền đọc một resource bị gỡ | Áp dụng ở request kế tiếp hoặc trong TTL rất ngắn. | Policy/relationship check và cache invalidation. |
| Access token thông thường hết hạn | Tự hết hạn theo exp. | Token lifetime và kiểm tra thời gian. |

Các con số SLA phải dựa trên mức độ nhạy cảm, kiến trúc và khả năng của hệ thống. Điều quan trọng là đo thời gian từ lúc thay đổi được ghi nhận đến khi tất cả RS quan trọng từ chối request bị cấm, thay vì chỉ đo thời gian API revocation trả về.

## 13. Fail-open, fail-closed và hoạt động khi hệ thống trạng thái lỗi

Khi AS, introspection endpoint, policy service hoặc event bus không khả dụng, RS cần chính sách rõ ràng:

- **Fail-closed:** từ chối request nếu không thể xác minh trạng thái cần thiết. Phù hợp với tài nguyên hoặc thao tác có rủi ro cao.
- **Fail-open có giới hạn:** tiếp tục dùng cache đã xác minh trong TTL tối đa được phê duyệt. Chỉ phù hợp khi hậu quả và khoảng trễ đã được chấp nhận.
- **Degraded mode:** cho phép thao tác ít rủi ro hoặc chỉ đọc một số dữ liệu, nhưng chặn hành động nhạy cảm.

Không nên để timeout mạng mặc nhiên khiến API bỏ qua kiểm tra thu hồi hoặc policy. Quyết định fail-open/closed phải theo endpoint, loại dữ liệu và mức độ rủi ro, được ghi nhận và kiểm thử.

## 14. Audit và bằng chứng thu hồi

Audit cần giúp trả lời:

- Ai hoặc hệ thống nào yêu cầu disable/revoke?
- Đối tượng nào bị ảnh hưởng: user, client, grant, token family hay resource permission?
- Lý do và thời điểm thay đổi là gì?
- AS đã ngừng cấp token mới chưa?
- Những RS nào đã nhận và áp dụng trạng thái mới?
- Còn phiên, token hoặc cache nào có thể tiếp tục truy cập không?
- Có request nào được chấp nhận sau thời điểm đáng lẽ phải chặn không?

Không ghi access token, refresh token, client secret hoặc private key đầy đủ vào log. Có thể ghi subject/client/resource ID, token identifier như jti nếu có, grant ID, event ID, thời điểm, lý do và kết quả xử lý.

Một sự kiện minh họa:

~~~json
{
  "event": "authorization_access_disabled",
  "target": {
    "type": "user",
    "issuer": "https://identity.example.net",
    "subject": "user-42"
  },
  "reason": "employment_ended",
  "requested_at": "2026-12-04T09:30:00Z",
  "actions": {
    "account_disabled": true,
    "refresh_grants_revoked": true,
    "application_sessions_terminated": true,
    "resource_servers_notified": true
  }
}
~~~

Đây là cấu trúc minh họa, không phải schema bắt buộc của OAuth/OIDC. Kết quả thực tế của từng action phải được xác nhận từ hệ thống tương ứng, không đánh dấu true chỉ vì đã gửi yêu cầu.

## 15. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ disable tài khoản tại OP | JWT hoặc phiên cục bộ có thể tiếp tục hoạt động. | Phối hợp revoke grant/token và propagation đến RS. |
| Chỉ revoke access token mà giữ refresh token | Client có thể lấy access token mới. | Thu hồi refresh token/family hoặc grant liên quan. |
| Cho rằng revoke endpoint 200 chứng minh mọi RS đã chặn | Client hiểu sai trạng thái propagation. | Theo dõi xác nhận áp dụng ở từng RS; RFC 7009 không phải ack toàn hệ thống. |
| Chỉ xóa JWK hoặc bỏ khóa khỏi JWKS để revoke token | RS cache khóa cũ vẫn có thể xác minh JWT. | Kết hợp status check, denylist, event và token lifetime. |
| Dùng JWT offline nhưng yêu cầu revoke tức thời | RS không biết token đã bị thu hồi. | Introspection, denylist, status lookup hoặc event invalidation. |
| Thu hồi mọi token khi chỉ một resource permission đổi | Gây gián đoạn rộng hơn cần thiết. | Kiểm tra policy/relationship tại resource server. |
| Cache quyền quá lâu | Quyền đã gỡ vẫn được áp dụng. | TTL ngắn, versioning và cache invalidation. |
| Event revoke không xác thực | Kẻ tấn công có thể khóa user/client hoặc thay đổi quyền. | Xác thực nguồn, chống replay và audit event. |
| Không xử lý event lặp hoặc sai thứ tự | Trạng thái quyền có thể bị ghi đè hoặc kích hoạt lại. | Idempotency key, version và monotonic state transition. |
| Không xử lý lỗi downstream | Deprovision bị dở dang nhưng hệ thống báo hoàn tất. | Retry, dead-letter, reconciliation và báo trạng thái từng hệ thống. |
| Dùng chung client credential | Khó khoanh vùng và thu hồi riêng workload bị ảnh hưởng. | Tách client identity và credential theo workload/environment. |

## 16. Checklist vô hiệu hóa

Trước khi vận hành quy trình disable/revoke, xác nhận:

- Có thể xác định rõ user, client, grant, token family và resource permission bị ảnh hưởng.
- Disable user ngăn xác thực mới và kích hoạt xử lý phiên/grant theo policy.
- Disable client ngăn token mới và thu hồi credential liên quan.
- Refresh token và token family được xử lý để không thể tiếp tục cấp access token.
- Access token đang còn hạn có cơ chế chặn phù hợp với mục tiêu thời gian thu hồi.
- RS kiểm tra trạng thái hoặc policy hiện tại khi cần, không chỉ dựa vào chữ ký JWT.
- Quyền trên resource được kiểm tra riêng; không thu hồi rộng nếu chỉ một quan hệ thay đổi.
- Event được xác thực, chống replay, idempotent và có retry/đối soát.
- Cache có TTL và invalidation rõ ràng.
- Có fail-open/fail-closed policy theo mức độ rủi ro.
- Audit ghi actor, target, reason, time và kết quả áp dụng.
- Không ghi token hoặc secret đầy đủ vào log.
- Có kiểm thử token cũ, refresh token replay, client bị disable, user bị disable và resource permission bị gỡ.

## 17. Nguyên tắc cần ghi nhớ

1. Disable user, disable client, revoke grant/token và gỡ resource permission là các hành động khác nhau.
2. Disable tài khoản ngăn xác thực mới nhưng không tự động làm mọi JWT hoặc phiên RP ngừng hoạt động.
3. Thu hồi refresh token/grant để ngăn client tiếp tục lấy access token mới.
4. RFC 7009 cung cấp revocation endpoint; response thành công không chứng minh mọi Resource Server đã áp dụng thu hồi.
5. JWT tự chứa có thể tiếp tục hợp lệ đến exp nếu RS không kiểm tra trạng thái bổ sung.
6. Introspection, denylist, event invalidation, status lookup và token lifetime ngắn có thể phối hợp để đạt mục tiêu thu hồi.
7. Scope không thay thế quyền trên resource; thay đổi ownership/membership cần được RS áp dụng theo policy hiện tại.
8. Token family và refresh-token rotation giúp phát hiện replay và thu hồi chuỗi token liên quan theo policy AS.
9. Deprovision cần bao phủ phiên, token, client credential, quyền downstream và dữ liệu theo chính sách.
10. Đo thời gian từ lúc yêu cầu disable/revoke đến khi RS thực sự từ chối request; không chỉ đo phản hồi của AS.

Một quy trình vô hiệu hóa đáng tin cậy phải xác định đúng đối tượng cần chặn, ngăn cấp credential mới, truyền trạng thái đến nơi thực thi quyền và xác nhận kết quả. Khi user, client, grant và resource permission được quản lý riêng, hệ thống có thể thu hồi đủ nhanh trong sự cố mà không làm gián đoạn các quyền không liên quan.
