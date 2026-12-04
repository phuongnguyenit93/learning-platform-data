# Scope, chủ thể và loại token ứng dụng/người dùng

Resource Server (RS) là API hoặc dịch vụ bảo vệ tài nguyên và nhận access token từ client. Trước khi trả dữ liệu hoặc thực hiện thao tác, RS phải xác định token được phát hành cho API nào, quyền nào đã được cấp và token đại diện cho chủ thể nào. Trong OAuth 2.0 và OpenID Connect (OIDC), những câu hỏi này có liên quan nhưng không thể gộp thành một: scope mô tả phạm vi quyền, subject mô tả chủ thể theo profile token, còn loại token xác định mục đích sử dụng credential.

Một lỗi phổ biến là thấy token hợp lệ rồi mặc định đó là token của người dùng, hoặc thấy scope có tên giống một chức năng rồi cho phép truy cập mọi tài nguyên. Token có thể đại diện cho ứng dụng tự hành động (app-only) hoặc một ứng dụng đang hành động thay mặt người dùng (delegated). RS phải phân biệt hai trường hợp này theo hợp đồng token của Authorization Server (AS), rồi kết hợp quyền trong token với chính sách trên tài nguyên cụ thể.

## 1. Phân biệt loại token và định dạng token

Trước hết, cần tách hai khái niệm thường bị nhầm:

- **Mục đích token:** access token dùng để truy cập protected resource; ID token cung cấp thông tin xác thực OIDC cho client.
- **Định dạng token:** JWT là token có cấu trúc, thường được ký; opaque token là chuỗi không mang thông tin có thể đọc trực tiếp và cần được kiểm tra qua AS hoặc cơ chế tin cậy khác.

JWT và opaque không phải hai loại quyền. Một access token có thể là JWT hoặc opaque. ID token trong OIDC là JWT. Việc token trông giống JWT không đủ để kết luận nó là access token, và việc decode được payload không chứng minh token hợp lệ.

| Token | Người nhận chính | Mục đích | RS nên xử lý thế nào? |
|---|---|---|---|
| Access token | Resource Server được chỉ định trong audience/resource | Cho phép client gọi API trong phạm vi quyền đã cấp. | Xác minh token theo profile và chính sách của API. |
| ID token | OIDC client/Relying Party | Chứng minh kết quả xác thực và cung cấp claim định danh cho client. | Không nhận ID token làm bearer credential cho API nghiệp vụ. |
| Refresh token | OAuth client | Yêu cầu AS cấp access token mới theo điều kiện được phép. | Không chấp nhận refresh token như credential gọi API. |

ID token thường có audience là client_id của ứng dụng đăng nhập. Access token có audience là API hoặc resource server. Nếu RS nhận ID token thay access token, RS đang nhầm đối tượng nhận và mục đích của credential. ID token hợp lệ cho client không có nghĩa nó được phát hành để gọi API.

## 2. Scope là gì và scope không có nghĩa gì?

Scope là chuỗi quyền mà client yêu cầu và AS có thể cấp trong access token. Trong OAuth, ý nghĩa của scope được xác định bởi AS và resource server theo hợp đồng triển khai; OAuth không định nghĩa một danh sách scope nghiệp vụ dùng chung cho mọi hệ thống.

Ví dụ:

| Scope | Ý nghĩa có thể được API định nghĩa |
|---|---|
| reports.read | Đọc chức năng hoặc nhóm tài nguyên báo cáo theo policy. |
| reports.export | Yêu cầu xuất báo cáo. |
| invoices.write | Tạo hoặc cập nhật hóa đơn trong phạm vi được phép. |
| inventory.sync | Đồng bộ dữ liệu tồn kho cho workload được cấp quyền. |

Client có thể yêu cầu một tập scope, nhưng AS có thể cấp ít hơn, từ chối một phần hoặc yêu cầu consent/chính sách quản trị bổ sung. RS phải dùng các quyền thực sự có trong access token đã xác minh, không dùng danh sách client từng yêu cầu ở một bước trước đó.

Scope **không tự chứng minh**:

- Người dùng cụ thể đã đăng nhập hoặc yêu cầu hành động.
- Chủ thể có quyền trên mọi bản ghi thuộc API.
- Client được phép truy cập mọi tenant.
- Người dùng là chủ sở hữu của tài nguyên.
- Một claim role hoặc group do client tự gửi là đáng tin cậy.

Ví dụ, access token có scope reports.read có thể cho phép gọi endpoint đọc báo cáo, nhưng RS vẫn phải kiểm tra người dùng hoặc workload có quyền đọc báo cáo R-42, thuộc tenant nào và có quan hệ nào với báo cáo đó. Nếu chỉ kiểm tra scope mà bỏ qua quyền trên đối tượng, API có thể mắc lỗi Broken Object Level Authorization (BOLA/IDOR).

Scope thường biểu diễn quyền ở mức API/chức năng. Quyền trên từng đối tượng còn phụ thuộc subject, actor, tenant, ownership, membership, trạng thái tài nguyên và policy hiện hành.

## 3. Scope được yêu cầu và scope được cấp

Trong authorization request, client yêu cầu scope phù hợp với chức năng cần dùng. AS quyết định scope nào được cấp dựa trên client registration, grant, consent và policy. Token endpoint trả access token; RS phải đọc quyền từ token hoặc introspection response theo profile được thống nhất.

Ví dụ một client yêu cầu:

~~~text
scope=openid profile email reports.read reports.export
~~~

Trong ví dụ này, các scope OIDC như openid, profile và email phục vụ xác thực hoặc yêu cầu claim hồ sơ. Scope reports.read và reports.export là scope nghiệp vụ do hệ thống định nghĩa. Chúng có ý nghĩa riêng và không nên đánh đồng với nhau.

AS có thể chỉ cấp:

~~~text
scope=openid profile reports.read
~~~

Khi đó, client không được giả định mình có reports.export hoặc email. Nếu client cố gọi chức năng export, RS phải từ chối vì access token không chứa quyền cần thiết. Client có thể khởi tạo một yêu cầu cấp quyền bổ sung nếu AS và chính sách hỗ trợ, nhưng không được tự nâng scope ở phía API.

Scope có thể được biểu diễn dưới dạng chuỗi phân tách bằng dấu cách trong access token profile hoặc introspection response. Một số hệ thống dùng claim khác như permissions, roles hoặc scp. RS cần tuân theo định dạng chính thức của issuer; không tự suy luận rằng mọi trường có tên roles đều là scope OAuth.

## 4. App-only token và delegated user token

Một access token có thể đại diện cho ứng dụng tự hành động hoặc cho ứng dụng đang hành động thay mặt người dùng. Đây là khác biệt quan trọng khi RS quyết định quyền và ghi audit.

### App-only: ứng dụng tự hành động

Client Credentials Grant thường được dùng cho confidential client hoặc workload truy cập API dưới danh nghĩa chính client. Không có người dùng đăng nhập trong giao dịch cấp token. Quyền được cấp là application permission theo cấu hình và policy của AS.

Ví dụ: một workload chạy mỗi đêm để đồng bộ tồn kho. Token chứng minh workload đó được phép gọi Inventory API với scope inventory.sync. RS nên ghi workload là actor; không tạo ra một user ID giả để biểu diễn thao tác này.

### Delegated: ứng dụng hành động thay mặt người dùng

Trong Authorization Code Flow hoặc một cơ chế delegation/token exchange được AS hỗ trợ, token có thể mang ngữ cảnh người dùng đã được xác thực và client đang đại diện cho người dùng đó. RS cần xác định subject là người dùng, đồng thời nhận biết client/actor thực hiện lời gọi nếu token profile cung cấp thông tin này.

Ví dụ: Alice đăng nhập vào ứng dụng quản lý hóa đơn và xem một hóa đơn. Backend có thể gọi Billing API bằng token delegated. RS phải kiểm tra quyền của Alice đối với hóa đơn cụ thể và áp dụng policy hiện hành.

| Thuộc tính | App-only token | Delegated user token |
|---|---|---|
| Chủ thể được xác thực | Client/workload. | Người dùng trong ngữ cảnh delegation. |
| Quyền được cấp | Application permission. | Delegated permission, thường kết hợp quyền của người dùng và client. |
| Human user | Không nhất thiết có; thường không có. | Có subject người dùng theo profile token. |
| Audit | Ghi workload/client là actor; user subject không áp dụng. | Ghi người dùng là subject và client/service là actor nếu có. |
| Kiểm tra tài nguyên | App permission cộng policy tài nguyên/tenant. | Delegated permission, quyền người dùng và policy tài nguyên. |

Tên grant là một tín hiệu quan trọng nhưng RS không nên chỉ dựa vào tên grant do client tự khai. RS cần biết token profile do issuer cam kết và kiểm tra các claim được định nghĩa trong profile đó.

## 5. Diễn giải sub, client_id và actor

Các claim như sub, client_id và actor có thể giúp RS hiểu ai hoặc thành phần nào đang được đại diện. Tuy nhiên, OAuth 2.0 core không áp đặt một cách biểu diễn duy nhất cho mọi access token. Ngữ nghĩa phải được định nghĩa trong profile token của AS, chẳng hạn JWT access token profile hoặc hợp đồng cụ thể của tổ chức.

| Claim/thuộc tính | Câu hỏi | Lưu ý khi xử lý |
|---|---|---|
| iss | Ai phát hành token? | Phải khớp issuer tin cậy đã cấu hình. |
| aud | Token dành cho resource nào? | Phải bao gồm API đang nhận request. |
| sub | Token đại diện cho subject nào? | Có thể là người dùng hoặc client/service principal tùy profile. Không mặc định luôn là người. |
| client_id | Client nào yêu cầu hoặc gắn với token? | Xác định ứng dụng gọi; không thay thế subject người dùng. |
| act / actor context | Có actor nào đang hành động thay mặt subject không? | Chỉ diễn giải khi issuer phát hành theo profile hỗ trợ claim đó. |
| scope / scp | Quyền nào được cấp? | Dùng theo ngữ nghĩa do AS và API thống nhất. |
| jti | Định danh token nào? | Có thể hỗ trợ audit, chống replay hoặc denylist nếu hệ thống triển khai. |

Trong token app-only, sub có thể là định danh client hoặc service principal. Trong token delegated, sub có thể là người dùng và client_id xác định ứng dụng. Một số profile dùng actor claim để biểu diễn dịch vụ đang hành động thay mặt subject. RS không được tự gán nghĩa chỉ dựa vào tên claim.

Không dùng client_id làm user_id. Không chấp nhận X-User-Id, X-Actor hoặc header tương tự do client tùy ý gửi làm bằng chứng delegation. Nếu API cần biết người dùng được đại diện, thông tin đó phải đến từ token đã xác minh hoặc một cơ chế delegation tin cậy.

## 6. JWT access token và opaque access token

RS có thể nhận access token ở hai dạng phổ biến:

| Đặc điểm | JWT access token | Opaque access token |
|---|---|---|
| Hình thức | Token có cấu trúc, thường gồm header, payload và chữ ký. | Chuỗi không thể diễn giải trực tiếp. |
| Cách xác minh | Kiểm tra chữ ký, issuer, audience, thời hạn và claim theo profile. | Gọi introspection hoặc cơ chế xác minh trạng thái do AS cung cấp. |
| Khả năng kiểm tra offline | Có thể nếu có khóa công khai và policy phù hợp. | Thường không; cần hỏi AS hoặc cache trạng thái theo policy. |
| Thu hồi tức thời | Không tự động; token tự chứa có thể còn hợp lệ đến exp nếu không kiểm tra trạng thái bổ sung. | AS có thể báo inactive qua introspection sau khi thu hồi. |
| Rủi ro chính | Decode payload nhưng không xác minh chữ ký; chấp nhận sai issuer/audience/algorithm. | Lộ token bearer, introspection không an toàn hoặc cache trạng thái quá lâu. |

Định dạng token không cho biết token là app-only hay delegated. Cả JWT lẫn opaque token đều có thể được dùng trong các mô hình cấp quyền khác nhau. RS cần phân loại theo issuer, audience, token profile và quyền đã cấp.

### Xác minh JWT

Nếu RS nhận JWT access token, cần:

1. Chỉ chấp nhận thuật toán chữ ký đã cấu hình và được phép; không tin thuật toán do token tự chọn.
2. Lấy khóa từ JWKS endpoint của issuer tin cậy, xử lý key rotation theo kid và metadata đã xác minh.
3. Xác minh chữ ký; không chỉ Base64URL-decode payload.
4. Kiểm tra iss khớp chính xác issuer được cấu hình.
5. Kiểm tra aud chứa resource server hiện tại.
6. Kiểm tra exp, nbf và các điều kiện thời gian với clock skew nhỏ, có kiểm soát.
7. Kiểm tra token type/profile, ví dụ typ=at+jwt nếu issuer cam kết JWT access token theo RFC 9068.
8. Đọc subject, client và scope theo profile đã thỏa thuận.
9. Áp dụng policy API trước khi truy cập dữ liệu.

Claim typ=at+jwt hữu ích khi issuer sử dụng JWT Profile for OAuth 2.0 Access Tokens; không phải mọi JWT access token trên thực tế đều bắt buộc có đúng header này. RS phải theo profile được thống nhất, không tự áp dụng một giả định không tương thích với issuer.

### Xác minh opaque token bằng introspection

Với opaque token, RS gửi token đến introspection endpoint qua kết nối bảo mật và xác thực theo cấu hình. AS có thể trả active, scope, client_id, sub, aud, exp và các thuộc tính khác theo hợp đồng.

RS phải:

- Chỉ gọi introspection endpoint của issuer tin cậy.
- Xác thực RS với AS theo phương thức đã đăng ký.
- Bảo vệ token trong request và không ghi token vào log.
- Kiểm tra active=true, audience/resource, thời hạn, scope và subject/client theo profile.
- Giới hạn thời gian cache kết quả để cân bằng tải và độ mới trạng thái thu hồi.

Không coi mọi phản hồi introspection là cho phép. active=true chỉ nói token đang active theo AS; RS vẫn phải kiểm tra audience, scope và quyền trên tài nguyên.

## 7. Audience và token substitution

Audience ràng buộc access token với resource server dự kiến. Nếu một token được phát hành cho API A, API B phải từ chối token đó trừ khi token được cấp rõ ràng cho cả hai theo thiết kế và policy. Nếu mọi API chỉ kiểm tra chữ ký mà bỏ qua audience, token của dịch vụ này có thể bị dùng nhầm ở dịch vụ khác.

Ví dụ:

- API Reports có audience reports-api.
- API Billing có audience billing-api.
- Token dành cho reports-api không được chấp nhận tại billing-api chỉ vì cùng issuer ký token.

RS phải kiểm tra audience theo đúng quy tắc của profile token. Nếu token có nhiều audience, API cần xác định resource của chính nó có nằm trong danh sách được cấp hay không và policy có cho phép multi-audience token hay không.

Không dùng ID token để gọi API vì ID token thường có audience là OIDC client, không phải API. Cũng không dùng access token dành cho UserInfo endpoint ở API nghiệp vụ nếu audience/resource không phù hợp.

## 8. Từ scope đến quyết định quyền trên tài nguyên

RS thường cần nhiều bước hơn kiểm tra một chuỗi scope:

1. Xác minh access token hợp lệ.
2. Xác định app-only hay delegated theo token profile.
3. Kiểm tra scope/permission cần cho endpoint.
4. Xác định actor và subject đúng ngữ cảnh.
5. Kiểm tra tenant, ownership, membership hoặc quan hệ với resource.
6. Kiểm tra trạng thái tài nguyên và policy hiện tại.
7. Cho phép hoặc từ chối và ghi audit.

Ví dụ: token có scope documents.read và audience documents-api. Người dùng yêu cầu đọc tài liệu D-42. API cần kiểm tra tài liệu có thuộc tenant mà subject được phép truy cập hay không, subject có phải chủ sở hữu hoặc thành viên nhóm được chia sẻ không và tài liệu có đang ở trạng thái cho phép đọc không.

Đối với app-only token, policy có thể cho phép workload đọc một tập dữ liệu được giới hạn, ví dụ chỉ các bản ghi thuộc tenant đã gắn với workload. Không được cho workload truy cập tenant tùy ý chỉ vì token có scope documents.read.

Với delegated token, RS cần kết hợp scope được cấp cho client với quyền hiện tại của người dùng. Một người dùng có thể đăng nhập hợp lệ nhưng không có quyền sửa tài nguyên cụ thể. Token không làm mất hiệu lực các quy tắc nghiệp vụ hoặc ranh giới tenant.

## 9. Scope, role và group không giống nhau

Scope, role và group thường cùng xuất hiện trong token nhưng có vai trò khác:

| Khái niệm | Ý nghĩa điển hình | Ai định nghĩa? |
|---|---|---|
| Scope | Quyền client được yêu cầu/cấp để gọi resource hoặc chức năng API. | AS và Resource Server theo hợp đồng. |
| Role | Vai trò nghiệp vụ hoặc quyền tổng hợp trong một hệ thống. | Ứng dụng, tổ chức hoặc hệ thống quản trị quyền. |
| Group | Tập hợp người dùng hoặc workload theo tổ chức/chức năng. | Identity provider hoặc hệ thống directory. |

Một scope có tên admin không tự động chứng minh chủ thể là quản trị viên trong mọi ngữ cảnh. Một claim roles có thể là role của client, role của người dùng hoặc role trong một ứng dụng cụ thể. RS phải biết issuer, namespace, subject và quy tắc ánh xạ trước khi sử dụng.

Không nên ánh xạ group thành quyền truy cập trực tiếp mà không kiểm tra tenant và resource. Membership có thể thay đổi, claim có thể cũ và token có thể được phát hành trước khi người dùng bị gỡ khỏi nhóm.

## 10. Xử lý lỗi xác thực và lỗi quyền

RS cần phân biệt credential không hợp lệ với credential hợp lệ nhưng không đủ quyền:

| Tình huống | Phản hồi thường dùng | Ý nghĩa |
|---|---|---|
| Không có access token hoặc token sai/hết hạn | 401 Unauthorized | Client cần lấy credential hợp lệ hoặc xác thực lại. |
| Token sai issuer, audience, chữ ký hoặc token type | 401 Unauthorized | Credential không được chấp nhận tại API này. |
| Token hợp lệ nhưng thiếu scope cần thiết | 403 Forbidden; có thể kèm thông tin insufficient_scope theo Bearer Token Usage. | Token được nhận diện nhưng không có quyền chức năng cần thiết. |
| Scope đủ nhưng subject không có quyền trên resource | 403 hoặc 404 theo chính sách tránh tiết lộ tài nguyên. | Policy trên đối tượng từ chối. |
| Token bị thu hồi hoặc introspection báo inactive | 401 Unauthorized | Token không còn được chấp nhận. |

Không tiết lộ chi tiết nhạy cảm như resource có tồn tại hay không, tenant nào sở hữu dữ liệu hoặc lý do nội bộ của policy nếu thông tin đó giúp dò quét. Log nội bộ có thể ghi mã lý do chi tiết hơn nhưng phải bảo vệ quyền truy cập.

## 11. Thu hồi token và độ mới của quyền

Access token là credential có thời hạn. Khi consent bị thu hồi, workload bị vô hiệu hóa hoặc người dùng bị gỡ quyền, RS cần biết trạng thái thay đổi nhanh đến mức nào.

- Opaque token thường có thể được kiểm tra trạng thái qua introspection; kết quả cache cần có TTL phù hợp.
- JWT access token tự chứa có thể tiếp tục được chấp nhận đến exp nếu RS chỉ kiểm tra chữ ký và không tra cứu trạng thái thu hồi.
- Token lifetime ngắn giảm khoảng thời gian rủi ro nhưng không thay thế hoàn toàn revocation.
- Với thao tác nhạy cảm, RS có thể kiểm tra trạng thái tài khoản, phiên hoặc quyền hiện tại ở hệ thống có thẩm quyền.
- Denylist theo jti hoặc cơ chế event invalidation có thể hỗ trợ thu hồi nhanh nếu được thiết kế và vận hành nhất quán.

Không dùng scope đã cache vô thời hạn hoặc role claim cũ làm quyết định cuối cùng. Khi hệ thống yêu cầu thu hồi tức thời, cần thiết kế rõ luồng truyền sự kiện và hành vi khi AS/introspection không khả dụng.

## 12. Bảo vệ access token khi truyền và lưu

Access token thường là bearer credential: ai có token có thể sử dụng nó trong phạm vi token cho phép. RS và client cần:

- Truyền token trong Authorization: Bearer header qua TLS.
- Không đặt token trong query string, URL, tên file hoặc log.
- Không ghi token đầy đủ vào exception, trace, analytics hoặc crash report.
- Không gửi token đến host/resource không phải audience dự kiến.
- Giới hạn token ở scope và resource cần thiết.
- Dùng thời hạn phù hợp, bảo vệ cache và xóa token khi không còn cần.
- Tránh chia sẻ cùng một access token giữa nhiều workload có ranh giới tin cậy khác nhau.

RS nên trả WWW-Authenticate phù hợp khi cần theo Bearer Token Usage, nhưng không đưa token hoặc dữ liệu nhạy cảm vào thông báo lỗi. Các hệ thống trung gian như gateway, proxy và tracing agent cũng phải được cấu hình để che bearer token.

## 13. Ví dụ tổng hợp: API quản lý hóa đơn

Một hệ thống có Billing API và hai client:

- nightly-billing-worker chạy tác vụ đối soát tự động, dùng Client Credentials và nhận token app-only có audience billing-api, scope invoices.read và invoices.reconcile.
- web-portal cho phép Alice đăng nhập bằng OIDC và gọi Billing API thay mặt Alice với access token delegated có audience billing-api và scope invoices.read.

Khi worker gọi API, RS xác minh token và nhận diện client/workload. Policy chỉ cho phép worker đọc hóa đơn thuộc tenant đã cấu hình. Audit ghi nightly-billing-worker là actor và không gán user ID.

Khi Alice gọi API, RS xác minh access token, xác định subject là Alice và client là web-portal theo profile token. RS kiểm tra Alice có quyền xem hóa đơn cụ thể hay không, hóa đơn có thuộc tenant của cô ấy không và policy hiện tại có cho phép không. Scope invoices.read là điều kiện cần nhưng không thay thế các kiểm tra này.

Nếu web-portal gửi ID token thay access token, Billing API từ chối vì sai mục đích/audience. Nếu worker gửi token app-only nhưng tự thêm header X-User-Id: Alice, RS bỏ qua header đó vì không có bằng chứng delegation. Hai client có thể gọi cùng endpoint, nhưng RS phải giữ đúng ngữ cảnh actor/subject và áp dụng policy riêng.

## 14. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
|---|---|---|
| Dùng ID token làm access token | Nhầm audience và mục đích credential. | Chỉ nhận access token được cấp cho API. |
| Decode JWT mà không xác minh chữ ký | Token giả có thể được chấp nhận. | Xác minh chữ ký, issuer, audience, thời hạn và profile. |
| Bỏ qua audience | Token của API khác có thể bị dùng tại RS. | Ràng buộc token với resource server cụ thể. |
| Cho rằng sub luôn là người dùng | App-only token có thể bị ghi nhận sai thành human identity. | Diễn giải sub theo token profile và kiểm tra client/actor. |
| Dùng client_id làm user_id | Sai audit và có thể bỏ qua quyền người dùng. | Tách workload actor khỏi human subject. |
| Coi scope là quyền trên mọi đối tượng | Dẫn đến BOLA/IDOR hoặc truy cập chéo tenant. | Kiểm tra ownership, membership, tenant và policy tài nguyên. |
| Nhầm scope với role/group | Ánh xạ quyền sai ngữ cảnh. | Định nghĩa rõ namespace và nguồn claim. |
| Tin header user/role do client gửi | Client có thể giả mạo danh tính hoặc quyền. | Chỉ dùng token/identity assertion được xác minh. |
| Cache token status hoặc quyền quá lâu | Token/role đã thu hồi vẫn được chấp nhận. | TTL phù hợp, introspection hoặc kiểm tra policy hiện tại. |
| Dùng một token cho nhiều API không liên quan | Tăng tác động khi token bị lộ và dễ nhầm audience. | Phát hành token theo resource/audience và least privilege. |

## 15. Checklist cho Resource Server

Trước khi đưa API vào vận hành, kiểm tra:

- Chỉ nhận access token; từ chối ID token và refresh token ở endpoint nghiệp vụ.
- Xác định issuer tin cậy và cách lấy/rotate khóa hoặc introspection endpoint.
- Kiểm tra chữ ký hoặc active status, issuer, audience, thời hạn và token profile.
- Phân biệt app-only và delegated theo profile token đã thống nhất.
- Không giả định sub luôn là người dùng; xác minh client_id/actor khi cần.
- Chỉ chấp nhận scope/permission được định nghĩa cho API và endpoint.
- Kiểm tra quyền trên từng tài nguyên, tenant, ownership và membership.
- Xử lý thu hồi token và độ mới của role/permission theo mục tiêu thời gian.
- Phân biệt 401 với 403 và không làm lộ dữ liệu nhạy cảm qua lỗi.
- Che bearer token khỏi log, trace, proxy và hệ thống giám sát.
- Audit actor, subject, client, resource và quyết định authorization mà không lưu credential.
- Kiểm thử token sai audience, sai issuer, sai chữ ký, hết hạn, thiếu scope và truy cập chéo tenant.

## 16. Nguyên tắc cần ghi nhớ

1. Access token dành cho Resource Server; ID token dành cho OIDC client; refresh token chỉ dùng tại token endpoint theo điều kiện của AS.
2. JWT và opaque là định dạng token; chúng không tự cho biết token đại diện cho ứng dụng hay người dùng.
3. Scope mô tả quyền được cấp theo hợp đồng AS/API; scope không tự chứng minh ownership hoặc quyền trên mọi tài nguyên.
4. Client Credentials thường tạo app-only token; delegated token mang ngữ cảnh người dùng và client/actor theo profile.
5. sub có thể là người dùng hoặc service principal; luôn diễn giải theo profile token của issuer.
6. client_id nhận diện ứng dụng, không thay thế human subject.
7. RS phải xác minh issuer, audience, chữ ký/introspection, thời hạn, token type và scope trước khi xử lý request.
8. Sau kiểm tra token, RS vẫn phải kiểm tra tenant, ownership, membership và policy của tài nguyên.
9. Role, group và scope có ngữ nghĩa khác nhau; không ánh xạ tùy tiện giữa chúng.
10. Thiết kế revocation, cache và audit để quyền đã thu hồi không tiếp tục được sử dụng ngoài khoảng thời gian chấp nhận.

Resource Server an toàn cần trả lời rõ ba câu hỏi cho mỗi request: token này được phát hành cho API nào, quyền nào đã được cấp và chủ thể/actor nào đang thực hiện hành động. Khi phân biệt đúng app-only với delegated, access token với ID token và scope với quyền trên đối tượng, API có thể thực thi authorization chính xác mà không giả mạo danh tính người dùng hoặc mở rộng quyền ngoài dự kiến.
