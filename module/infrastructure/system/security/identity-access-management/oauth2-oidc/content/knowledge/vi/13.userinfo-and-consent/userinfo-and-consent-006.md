# Consent theo phiên, theo client và theo tổ chức

Trong OAuth 2.0 và OpenID Connect (OIDC), **consent** là sự chấp thuận của người dùng hoặc người có thẩm quyền đối với việc một client yêu cầu truy cập dữ liệu hay thực hiện một nhóm hành động. Consent giúp người chấp thuận hiểu ứng dụng nào đang yêu cầu quyền gì và đưa ra quyết định theo ngữ cảnh. Cách lưu và áp dụng quyết định này có thể khác nhau: chỉ cho một lần hoặc một phiên, ghi nhớ cho một client cụ thể, hoặc được quản trị viên cấp ở phạm vi tổ chức/tenant.

Ba phạm vi consent thường gặp giải quyết ba câu hỏi khác nhau:

- **Theo phiên:** quyết định chỉ có hiệu lực trong giao dịch hoặc phiên đăng nhập hiện tại. Ứng dụng có thể cần hỏi lại khi bắt đầu phiên mới.
- **Theo client:** quyết định được ghi nhớ cho một người dùng và một ứng dụng cụ thể, thường gắn với các scope/resource đã chấp thuận. Khi ứng dụng xin quyền mới, người dùng có thể được hỏi lại.
- **Theo tổ chức:** quản trị viên của tổ chức phê duyệt một ứng dụng hoặc nhóm quyền cho tenant. Quyết định này có thể áp dụng cho nhiều thành viên, nhưng vẫn chịu giới hạn bởi policy và quyền của từng người.

OAuth 2.0 không bắt buộc mọi authorization server phải có một màn hình consent hoặc một mô hình lưu consent giống nhau. Đây là lựa chọn chính sách và sản phẩm của provider, được triển khai dựa trên các grant, scope, client registration và quy tắc quản trị. Vì vậy, khi tích hợp, cần hiểu rõ phạm vi của từng quyết định và không suy ra quyền truy cập chỉ từ việc người dùng đã bấm “Đồng ý”.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, consent là một phần của quá trình cấp quyền. OAuth 2.0 đảm nhiệm ủy quyền; OIDC bổ sung xác thực danh tính. Các nguyên tắc dưới đây áp dụng cho ứng dụng web, mobile và dịch vụ nói chung, không phụ thuộc Java, Spring hay framework cụ thể.

## Consent là gì và không phải là gì?

Consent là một quyết định chấp thuận có chủ thể, đối tượng, phạm vi và thời điểm. Trong một giao dịch OAuth/OIDC, client có thể yêu cầu scope như `calendar.read`, `calendar.write` hoặc `openid profile`. Authorization server đánh giá yêu cầu dựa trên cấu hình client, policy, danh tính người dùng, quyền quản trị và consent cần thiết. Kết quả có thể là cấp toàn bộ, cấp một phần hoặc từ chối.

Consent cần được phân biệt với các khái niệm sau:

| Khái niệm | Câu hỏi được trả lời | Vai trò |
| --- | --- | --- |
| Authentication | Người dùng là ai? | Xác minh danh tính; trong OIDC, kết quả được client nhận qua ID token đã xác minh. |
| Consent | Người dùng hoặc quản trị viên có chấp thuận việc client yêu cầu quyền này không? | Ghi nhận sự chấp thuận theo phạm vi và policy áp dụng. |
| Authorization grant | Authorization server cho phép client nhận quyền gì theo giao thức? | Là cơ sở để phát hành token hoặc xử lý bước tiếp theo của flow. |
| Access token | Client có credential nào để gọi resource server? | Mang hoặc tham chiếu quyền được cấp, cùng các ràng buộc như audience và thời hạn. |
| API authorization | Chủ thể có được thực hiện hành động trên tài nguyên cụ thể không? | Resource server kiểm tra token, scope, tenant, ownership, vai trò và policy nghiệp vụ. |

Consent không phải access token, cũng không phải vai trò quản trị trong ứng dụng. Một người dùng có thể chấp thuận `documents.read`, nhưng API vẫn phải kiểm tra tài liệu có thuộc phạm vi người đó được phép xem hay không. Ngược lại, người dùng có quyền nghiệp vụ trong hệ thống nhưng client chưa được cấp scope cần thiết thì API vẫn phải từ chối yêu cầu thiếu quyền.

## Ba phạm vi consent

Phạm vi consent xác định quyết định được ghi nhớ và áp dụng ở đâu. Một hệ thống có thể hỗ trợ một hoặc nhiều mô hình, hoặc kết hợp chúng theo loại quyền.

| Phạm vi | Chủ thể chấp thuận | Phạm vi ghi nhớ | Khi nào thường cần hỏi lại? |
| --- | --- | --- | --- |
| Theo phiên/giao dịch | Người dùng đang đăng nhập | Giao dịch authorization hoặc phiên được định nghĩa bởi provider | Khi giao dịch/phiên kết thúc, hết hạn hoặc quyền yêu cầu thay đổi. |
| Theo client | Người dùng | Cặp người dùng – client, có thể kèm tenant, resource và tập scope | Khi client xin scope mới, thay đổi mục đích đáng kể, grant hết hạn hoặc bị thu hồi. |
| Theo tổ chức | Quản trị viên có thẩm quyền của tenant | Tổ chức/tenant – client – tập quyền được phê duyệt | Khi quyền mới được thêm, admin thu hồi, policy thay đổi hoặc client thay đổi đáng kể. |

Các tên “theo phiên”, “theo client” và “theo tổ chức” mô tả mô hình chính sách. OAuth/OIDC không áp đặt một schema lưu consent duy nhất. Provider có thể đặt tên khác, kết hợp thời hạn và chính sách khác nhau. Client cần dựa vào tài liệu của provider và kết quả giao thức, không suy luận rằng consent sẽ được lưu lâu hay tự động áp dụng cho mọi lần đăng nhập.

## Consent theo phiên hoặc giao dịch

Consent theo phiên là quyết định chỉ có hiệu lực trong một phạm vi thời gian ngắn, thường gắn với một giao dịch authorization hoặc phiên người dùng tại provider. Khi bắt đầu một giao dịch mới, provider có thể yêu cầu người dùng xem lại quyền. Mô hình này hữu ích khi quyền nhạy cảm, mục đích chỉ diễn ra một lần hoặc tổ chức muốn người dùng chủ động xem lại từng lần chia sẻ dữ liệu.

Ví dụ, một người dùng mở ứng dụng phân tích tài chính và đồng ý cho ứng dụng đọc số dư để tạo báo cáo một lần. Provider có thể ghi nhận chấp thuận cho giao dịch hiện tại, phát hành token phù hợp và không ghi nhớ consent để tự động áp dụng cho lần kết nối sau. Khi ứng dụng yêu cầu đọc giao dịch ở một lần đăng nhập khác, người dùng phải xem và quyết định lại.

Một số đặc điểm của consent theo phiên:

- Quyết định được gắn với transaction/session context thay vì một grant lâu dài.
- Thời hạn có thể kết thúc khi phiên hoặc giao dịch kết thúc, hoặc theo TTL riêng do provider đặt.
- Client không được giả định consent sẽ tồn tại ở lần authorization request kế tiếp.
- Token được cấp vẫn có vòng đời riêng; việc phiên consent kết thúc không nhất thiết làm access token đã phát hành mất hiệu lực ngay lập tức.
- Nếu cần yêu cầu provider hiển thị lại màn hình consent, OIDC có tham số `prompt=consent`; hành vi thực tế và chính sách lưu quyết định vẫn phụ thuộc provider.

Không nhầm consent theo phiên với phiên đăng nhập SSO. Người dùng có thể vẫn đăng nhập tại OpenID Provider sau khi quyết định consent tạm thời kết thúc. Ngược lại, đăng xuất khỏi ứng dụng không nhất thiết xóa consent đã lưu lâu dài ở provider.

## Consent theo client

Consent theo client ghi nhớ rằng một người dùng đã chấp thuận một ứng dụng cụ thể truy cập một tập dữ liệu hoặc thực hiện một nhóm hành động. Mô hình này phù hợp với ứng dụng bên thứ ba mà người dùng có thể kết nối nhiều lần, ví dụ ứng dụng quản lý lịch được phép đọc lịch của một tài khoản.

Quyết định thường gắn với một số yếu tố:

- **Subject:** người dùng đã chấp thuận.
- **Client:** ứng dụng nhận quyền, được nhận diện bằng `client_id`.
- **Scope:** các quyền cụ thể đã chấp thuận, chẳng hạn `calendar.read`.
- **Resource/audience:** API hoặc tài nguyên mà quyền áp dụng, nếu provider quản lý theo resource.
- **Tenant:** tổ chức mà người dùng đang thao tác, nếu hệ thống đa tenant.
- **Thời gian và trạng thái:** thời điểm cấp, thời hạn, lần cập nhật và trạng thái thu hồi.

Ví dụ, người dùng A chấp thuận ứng dụng Lịch X với `calendar.read`. Khi ứng dụng X yêu cầu `calendar.read` lần tiếp theo, provider có thể không hiển thị lại màn hình consent nếu quyết định vẫn còn hiệu lực. Nếu X yêu cầu thêm `calendar.write`, provider có thể yêu cầu người dùng xem lại quyền mới. Consent cho ứng dụng X không tự động áp dụng cho ứng dụng Y, kể cả khi hai ứng dụng do cùng một nhà phát hành cung cấp.

Consent theo client hỗ trợ trải nghiệm kết nối lâu dài, nhưng cần quản lý thay đổi quyền. Các nguyên tắc nên áp dụng:

1. Ghi nhớ đúng client và subject; không dùng một consent chung cho mọi ứng dụng.
2. Lưu tập scope/resource được chấp thuận, không chỉ một cờ `consented=true`.
3. Khi client xin quyền mới, chỉ yêu cầu phần quyền tăng thêm cần thiết và trình bày rõ mục đích.
4. Nếu client bị đổi chủ sở hữu, đổi mục đích hoặc có thay đổi bảo mật đáng kể, xem xét yêu cầu consent lại theo policy.
5. Cho phép người dùng xem và thu hồi các kết nối ứng dụng đã cấp quyền.

## Consent theo tổ chức hoặc tenant

Trong môi trường doanh nghiệp, quyền truy cập của ứng dụng có thể cần được quản trị viên phê duyệt thay cho từng người dùng. Quyết định này thường được gọi là admin consent hoặc organization-wide consent. Nó gắn với tenant/tổ chức và một ứng dụng cụ thể, cho phép ứng dụng sử dụng các quyền được tổ chức phê duyệt theo policy.

Ví dụ, công ty triển khai ứng dụng quản lý lịch cho toàn bộ nhân viên. Quản trị viên xem xét ứng dụng, nhà phát hành, scope và dữ liệu cần truy cập. Sau khi phê duyệt `calendar.read`, thành viên trong tenant có thể sử dụng ứng dụng theo policy mà không cần mỗi người tự thực hiện cùng một bước consent. Nếu ứng dụng xin thêm `calendar.write`, quản trị viên có thể phải phê duyệt quyền mới trước khi quyền đó được cấp.

Consent tổ chức cần có các giới hạn rõ ràng:

- Chỉ quản trị viên hoặc vai trò được ủy quyền mới được cấp quyền ở phạm vi tenant.
- Quyết định phải gắn với đúng tenant và đúng client; không áp dụng sang tổ chức khác.
- Phân biệt delegated permissions (ứng dụng hành động thay mặt người dùng) với application permissions (ứng dụng/workload tự hành động).
- Admin consent không biến mọi thành viên thành quản trị viên và không tự cấp quyền nghiệp vụ trên mọi bản ghi.
- Tenant policy có thể giới hạn người dùng được sử dụng ứng dụng, nhóm được phép truy cập, vị trí dữ liệu hoặc loại hành động.
- Cần có audit trail cho người phê duyệt, quyền đã cấp, lý do, thời điểm và các lần thay đổi/thu hồi.

### Delegated permission và application permission

Hai loại quyền này có ngữ cảnh chấp thuận và thực thi khác nhau:

| Loại quyền | Ai là chủ thể thực hiện? | Consent thường gặp | Kiểm tra khi API nhận request |
| --- | --- | --- | --- |
| Delegated permission | Client hành động thay mặt người dùng đang đăng nhập. | Người dùng chấp thuận hoặc quản trị viên cấp thay theo policy. | Kiểm tra token, scope, subject người dùng và quyền của người đó trên tài nguyên. |
| Application permission | Chính ứng dụng/workload gọi API, không có người dùng tương tác trong request. | Thường cần quản trị viên tổ chức phê duyệt. | Kiểm tra danh tính workload, application role/permission, audience và policy tài nguyên. |

Ví dụ, `calendar.read` theo delegated permission có thể cho phép ứng dụng đọc lịch trong phạm vi người dùng hiện tại được phép truy cập. Application permission có thể cho dịch vụ đồng bộ đọc lịch của nhiều hộp thư trong tenant theo phạm vi admin đã phê duyệt. Đây là quyền có tác động rộng hơn và cần kiểm soát nghiêm ngặt.

## Cách các phạm vi consent phối hợp

Một hệ thống có thể áp dụng nhiều lớp consent cùng lúc. Ví dụ, quản trị viên phê duyệt ứng dụng ở cấp tổ chức; từng người dùng vẫn cần chấp thuận một số scope delegated; và một giao dịch cụ thể có thể cần xác nhận lại khi yêu cầu thao tác nhạy cảm.

Có thể hình dung quyền được cấp bị giới hạn bởi tất cả điều kiện liên quan:

```text
Quyền hiệu lực
  ⊆ scope client yêu cầu
  ∩ scope client được đăng ký/cho phép
  ∩ giới hạn của resource và policy server
  ∩ quyền tổ chức đã phê duyệt (nếu áp dụng)
  ∩ quyền người dùng đã chấp thuận (nếu áp dụng)
```

Đây là mô hình tư duy về các giới hạn đồng thời, không phải công thức bắt buộc trong OAuth. Một số quyền có thể không cần user consent; một số quyền chỉ cần admin consent; provider cũng có thể áp dụng policy bổ sung. Dù mô hình nào, một lớp chấp thuận không được mở rộng quyền vượt quá giới hạn của lớp còn lại.

Ví dụ:

1. Tổ chức phê duyệt ứng dụng X được yêu cầu `documents.read` trong tenant T.
2. Người dùng A đăng nhập vào tenant T và chấp thuận `documents.read` nếu policy yêu cầu user consent.
3. Client gửi authorization request chỉ yêu cầu scope `documents.read` và resource tương ứng.
4. Authorization server kiểm tra registration, admin consent, user consent và policy trước khi phát hành token.
5. Resource server xác minh token, audience và scope, rồi kiểm tra A có quyền xem tài liệu cụ thể trong tenant T hay không.

Nếu quản trị viên thu hồi quyền của ứng dụng X ở tenant T, consent cá nhân của A không thể tự khôi phục quyền tổ chức đã bị thu hồi. Nếu A thu hồi consent cá nhân trong mô hình yêu cầu user consent, quyền của A có thể bị giới hạn dù admin consent vẫn còn. Quy tắc ưu tiên cụ thể phải được provider và tổ chức xác định rõ.

## Consent, scope và yêu cầu quyền tăng dần

Scope là cách client biểu diễn phạm vi quyền muốn yêu cầu; consent là quyết định chấp thuận theo policy. Hai khái niệm liên quan nhưng không đồng nhất. Scope có thể được khai báo trong authorization request, ví dụ:

```http
GET /authorize?response_type=code
    &client_id=calendar-app
    &redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
    &scope=openid%20profile%20calendar.read
    &state=RANDOM_STATE
```

Provider có thể kiểm tra quyền đã được chấp thuận trước đó, quyết định có cần hiển thị consent hay không và phát hành token theo tập quyền thực tế được cấp. Nếu client xin thêm `calendar.write`, đó là thay đổi phạm vi cần được đánh giá riêng. Không nên gửi tất cả scope có thể dùng trong tương lai chỉ để tránh hiển thị consent lần nữa.

**Incremental authorization** là cách yêu cầu thêm quyền khi người dùng thực sự bật một tính năng cần quyền đó. Ví dụ:

1. Khi đăng nhập, ứng dụng chỉ yêu cầu `openid profile`.
2. Khi người dùng bật xem lịch, ứng dụng yêu cầu `calendar.read`.
3. Khi người dùng bật tạo sự kiện, ứng dụng yêu cầu thêm `calendar.write`.
4. Nếu người dùng từ chối quyền ghi, ứng dụng vẫn giữ các chức năng không cần quyền đó.

Một số provider hỗ trợ cấp quyền tăng dần hoặc lưu consent theo scope; một số provider có cách xử lý khác. Client cần kiểm tra tài liệu, xử lý trường hợp scope được cấp một phần và không giả định rằng một consent trước đó bao phủ các quyền mới.

## Khi nào cần yêu cầu hiển thị consent lại?

OIDC định nghĩa tham số `prompt` cho authorization request. Giá trị `prompt=consent` yêu cầu OpenID Provider hiển thị lại giao diện consent theo quy tắc OIDC và chính sách provider. Nó không có nghĩa server bắt buộc phải cấp mọi quyền, cũng không thay thế kiểm tra client registration hoặc admin approval.

Một số trường hợp có thể cần xem xét consent lại:

- Client yêu cầu scope mới hoặc resource mới.
- Mục đích sử dụng dữ liệu thay đổi đáng kể.
- Ứng dụng thay đổi nhà phát hành, quyền sở hữu hoặc chính sách xử lý dữ liệu.
- Consent trước đó hết hạn, bị thu hồi hoặc không còn đáp ứng policy.
- Tổ chức thay đổi chính sách hoặc yêu cầu admin phê duyệt lại.
- Thao tác có độ nhạy cảm cao cần xác nhận rõ trong transaction hiện tại.

Không lạm dụng `prompt=consent` cho mọi request. Việc yêu cầu người dùng chấp thuận liên tục có thể gây mệt mỏi và khiến họ bấm đồng ý theo thói quen. Chỉ yêu cầu lại khi có thay đổi có ý nghĩa hoặc policy yêu cầu. Với `prompt=none`, client yêu cầu provider xử lý không tương tác; nếu cần consent hoặc đăng nhập mà không thể hoàn tất âm thầm, provider có thể trả lỗi như `consent_required` hoặc `login_required` theo ngữ cảnh. Client phải xử lý các lỗi này bằng một luồng tương tác phù hợp.

## Thu hồi consent và ảnh hưởng đến token

Consent có thể bị thu hồi bởi người dùng, quản trị viên hoặc policy của tổ chức. Thu hồi consent có nghĩa là quyết định chấp thuận trước đó không còn được dùng để cấp quyền mới trong phạm vi bị thu hồi. Tuy nhiên, việc thu hồi consent không tự động bảo đảm mọi access token đã phát hành lập tức mất hiệu lực.

| Thành phần | Tác động có thể có khi consent bị thu hồi |
| --- | --- |
| Authorization grant | Provider có thể vô hiệu hóa grant hoặc đánh dấu không còn được dùng cho lần cấp token tiếp theo. |
| Refresh token | Có thể bị thu hồi hoặc refresh bị từ chối theo policy. |
| Access token opaque | Resource server có thể từ chối sớm nếu kiểm tra trạng thái qua introspection hoặc kho trạng thái trung tâm. |
| JWT access token tự xác minh | Có thể còn được chấp nhận đến `exp` nếu resource server không kiểm tra trạng thái thu hồi; cần thiết kế TTL và cơ chế thu hồi phù hợp. |
| Phiên ứng dụng | Ứng dụng có thể cần kết thúc phiên hoặc yêu cầu xác thực/consent lại tùy loại quyền bị thu hồi. |

Để thu hồi có hiệu lực nhanh, hệ thống có thể kết hợp revoke refresh token, endpoint revocation theo RFC 7009, introspection theo RFC 7662, token lifetime ngắn, denylist hoặc sự kiện thu hồi giữa authorization server và resource server. Không phải mọi kiến trúc đều hỗ trợ mọi cơ chế; cần đánh giá độ trễ và giới hạn của từng phương án.

Khi người dùng thu hồi quyền của một client, giao diện quản lý kết nối nên giải thích ứng dụng sẽ mất khả năng truy cập dữ liệu nào. Khi quản trị viên thu hồi quyền tổ chức, hệ thống cần ghi audit, thông báo cho chủ sở hữu ứng dụng theo quy trình và xác nhận resource server áp dụng quyết định mới.

## Thiết kế giao diện consent dễ hiểu và có trách nhiệm

Màn hình consent là nơi người dùng hoặc quản trị viên đưa ra quyết định có ảnh hưởng đến dữ liệu. Nội dung cần mô tả ứng dụng, nhà phát hành, dữ liệu được yêu cầu, mục đích và hệ quả của việc chấp thuận.

Một màn hình tốt nên:

- Hiển thị tên ứng dụng và nhà phát hành đã được xác minh theo quy trình của provider.
- Giải thích scope bằng ngôn ngữ người dùng, ví dụ “xem lịch” thay vì chỉ ghi `calendar.read`.
- Phân biệt quyền đọc, tạo, sửa, xóa và quyền quản trị.
- Cho biết dữ liệu thuộc tài khoản cá nhân hay phạm vi tổ chức.
- Nêu rõ khi nào quyền được ghi nhớ và cách thu hồi.
- Cho phép từ chối mà không gây hiểu nhầm hoặc ép người dùng chấp thuận quyền không cần thiết.
- Với admin consent, hiển thị phạm vi tenant, loại quyền delegated/application và tác động đến các thành viên.

Tránh giao diện gây hiểu lầm như nút “Tiếp tục” che giấu việc cấp quyền rộng, mô tả chung chung “truy cập tài khoản” hoặc gộp quyền đọc và ghi thành một mục không rõ tác động. Đối với quyền nhạy cảm, có thể cần giải thích thêm hoặc yêu cầu phê duyệt theo vai trò.

## Lưu trữ và quản lý bản ghi consent

Provider hoặc hệ thống quản lý danh tính có thể lưu bản ghi consent để xác định có cần hỏi lại hay không. Một mô hình dữ liệu tham khảo:

| Trường | Nội dung cần quản lý |
| --- | --- |
| `consent_id` | Định danh bản ghi consent. |
| `subject_id` | Người dùng đã chấp thuận, nếu là user consent. |
| `tenant_id` | Tổ chức/tenant mà quyết định áp dụng, nếu có. |
| `client_id` | Ứng dụng nhận quyền. |
| `resource` / `audience` | API hoặc resource mà quyền hướng tới. |
| `scopes` / `permissions` | Tập quyền được chấp thuận. |
| `consent_type` | Phân loại user, admin, session hoặc loại quyết định theo policy. |
| `granted_at`, `expires_at` | Thời điểm cấp và thời điểm hết hạn nếu có. |
| `status` | Trạng thái như active, revoked hoặc expired. |
| `approved_by` | Người dùng hoặc quản trị viên thực hiện quyết định. |
| `policy_version` | Phiên bản policy/điều khoản áp dụng tại thời điểm chấp thuận. |
| `audit_reference` | Tham chiếu sự kiện audit và lý do thay đổi. |

Đây là schema minh họa, không phải định dạng chuẩn OAuth/OIDC. Chỉ lưu dữ liệu cần thiết; bảo vệ bản ghi khỏi sửa trái phép; phân quyền người có thể đọc hoặc thay đổi; ghi lại lịch sử cấp, thay đổi và thu hồi. Không dùng một cờ đồng ý tổng quát để thay thế việc ghi rõ client, subject, resource và quyền.

Khi cập nhật consent, cần xử lý cạnh tranh giữa các yêu cầu đồng thời. Ví dụ, một phiên đang xin thêm scope trong khi quản trị viên thu hồi quyền tenant. Authorization server phải đảm bảo quyết định mới nhất và policy có thẩm quyền được áp dụng trước khi phát hành token. Resource server cũng cần nhận được thay đổi theo cơ chế đồng bộ phù hợp.

## Ví dụ tổng hợp: ứng dụng lịch trong doanh nghiệp

Một công ty triển khai ứng dụng Lịch X cho nhân viên. Ứng dụng cần đọc lịch để hiển thị lịch họp và chỉ một số người dùng cần cho phép tạo sự kiện.

1. Quản trị viên tenant T kiểm tra nhà phát hành và phê duyệt ứng dụng X với delegated permission `calendar.read`.
2. Nhân viên A đăng nhập qua OIDC. Client yêu cầu `openid profile calendar.read`; provider kiểm tra admin consent và policy. Nếu cần user consent, A chấp thuận đọc lịch.
3. Provider ghi nhớ consent theo client cho A trong tenant T theo policy. Lần sau X xin đúng scope đã chấp thuận, provider có thể không cần hỏi lại.
4. Khi A bật tính năng tạo sự kiện, X yêu cầu thêm `calendar.write`. Provider trình bày quyền mới và yêu cầu consent hoặc admin approval theo policy.
5. Nếu A từ chối, X vẫn hiển thị lịch và không bật tính năng tạo sự kiện.
6. Nếu quản trị viên thu hồi quyền `calendar.read` của X tại tenant T, các lần cấp token mới bị chặn theo policy. Refresh token/grant có thể bị thu hồi; resource server cần cơ chế xử lý access token đã phát hành.
7. API lịch xác minh access token, audience, scope và quyền của A đối với lịch cụ thể. Admin consent không cho phép A đọc lịch riêng tư của mọi nhân viên nếu policy không cấp quyền đó.

```mermaid
sequenceDiagram
    actor Admin as Quản trị viên tenant
    actor User as Nhân viên A
    participant App as Ứng dụng Lịch X
    participant OP as OpenID Provider / Authorization Server
    participant API as Calendar API
    Admin->>OP: Phê duyệt client X với calendar.read cho tenant T
    User->>App: Đăng nhập và kết nối lịch
    App->>OP: Authorization request: openid, profile, calendar.read
    OP->>OP: Kiểm tra admin consent, user consent và policy
    OP-->>App: Authorization code
    App->>OP: Đổi code tại token endpoint
    OP-->>App: ID token và access token theo grant
    App->>API: Gọi API bằng access token
    API->>API: Kiểm tra token, scope và quyền trên lịch của A
    API-->>App: Dữ liệu được phép truy cập
    Admin->>OP: Thu hồi quyền tenant của client X
    OP->>OP: Chặn cấp quyền mới và áp dụng policy thu hồi
```

## Kiểm soát bảo mật và quản trị consent

Consent là một phần của ranh giới tin cậy. Một quyết định bị giả mạo, cấp quá rộng hoặc lưu sai tenant có thể khiến ứng dụng truy cập dữ liệu vượt mục đích.

Các kiểm soát nên có:

1. **Xác minh client và nhà phát hành.** Hiển thị thông tin ứng dụng từ metadata đã xác minh; không tin tên hoặc logo do client tự khai báo mà không có kiểm tra.
2. **Least privilege.** Chỉ xin scope cần thiết cho tính năng hiện tại; tách scope đọc/ghi/quản trị; tránh quyền wildcard.
3. **Ràng buộc tenant.** Mọi admin consent phải gắn với tenant cụ thể. Không dùng quyết định của tenant A để cấp quyền cho tenant B.
4. **Phân quyền phê duyệt.** Chỉ admin có thẩm quyền mới cấp application permission hoặc quyền tổ chức rộng; có thể yêu cầu phê duyệt hai người với quyền đặc biệt nhạy cảm.
5. **Tách user consent và admin consent.** Lưu và kiểm tra hai loại quyết định riêng; không coi admin consent tự động là quyền trên mọi tài nguyên người dùng.
6. **Audit đầy đủ.** Ghi chủ thể, client, tenant, scope, resource, thời điểm, policy version, quyết định và sự kiện thu hồi. Không ghi token hoặc secret.
7. **Quản lý thay đổi.** Đánh giá lại khi client đổi chủ sở hữu, scope, resource, nhà phát hành hoặc mục đích sử dụng.
8. **Thu hồi có hiệu lực.** Kết nối consent revocation với grant, refresh token, access token và resource server theo yêu cầu thời gian.
9. **Bảo vệ dữ liệu consent.** Giới hạn quyền đọc/sửa, mã hóa khi cần, chống sửa trái phép và lưu audit bất biến phù hợp.
10. **Chống consent fatigue.** Không yêu cầu lại vô cớ; chỉ yêu cầu quyền bổ sung khi có tính năng thực sự cần và giải thích tác động rõ ràng.

## Xử lý các tình huống từ chối và lỗi consent

Authorization server có thể từ chối yêu cầu vì người dùng không chấp thuận, client không được phép yêu cầu scope, tổ chức chưa admin consent hoặc policy chặn quyền. Client cần phân biệt lỗi giao thức với quyết định từ chối:

| Tình huống | Cách xử lý |
| --- | --- |
| Người dùng từ chối consent | Kết thúc transaction an toàn; giữ các tính năng không cần quyền bị từ chối; không lặp prompt gây áp lực. |
| `consent_required` trong luồng không tương tác | Chuyển sang authorization request có tương tác để người dùng xem consent nếu policy cho phép. |
| Scope không hợp lệ hoặc không được client cho phép | Kiểm tra client registration và tài liệu provider; không tự thử scope rộng hơn. |
| Cần admin consent | Hướng dẫn chủ sở hữu/administrator đúng tenant thực hiện phê duyệt theo quy trình. |
| Admin đã thu hồi quyền | Dừng gọi API bằng grant cũ khi biết quyết định đã bị thu hồi; xử lý refresh/re-auth theo policy. |
| Chỉ một phần scope được cấp | Điều chỉnh tính năng theo quyền thực tế; yêu cầu thêm quyền khi cần, có giải thích. |

Không coi việc người dùng từ chối consent là lỗi cần retry tự động. Client nên lưu trạng thái từ chối ở mức cần thiết để tránh lặp prompt trong cùng luồng và tôn trọng quyết định của người dùng. Nếu người dùng chủ động chọn thử lại sau đó, bắt đầu giao dịch mới theo policy.

## Bảng kiểm khi thiết kế consent

| Nhóm | Câu hỏi cần trả lời |
| --- | --- |
| Phạm vi | Consent áp dụng theo transaction/session, theo client hay theo tenant? Có kết hợp nhiều phạm vi không? |
| Chủ thể | Ai được chấp thuận: người dùng, admin hay cả hai? Vai trò nào được cấp admin consent? |
| Quyền | Scope/resource nào được yêu cầu, cấp, ghi nhớ và thu hồi? Có tách delegated/application permission không? |
| Thời hạn | Consent có TTL, hết hạn theo phiên hay tồn tại đến khi thu hồi? |
| Thay đổi | Khi thêm scope, đổi mục đích, nhà phát hành hoặc owner, có cần hỏi lại/phê duyệt lại không? |
| Tenant | Bản ghi có gắn tenant và client chính xác không? Có chống nhầm lẫn giữa các tổ chức không? |
| Token | Thu hồi consent tác động thế nào đến grant, refresh token và access token đã phát hành? |
| Resource server | API kiểm tra audience, scope, subject, tenant và quyền trên từng tài nguyên ra sao? |
| Minh bạch | Màn hình có giải thích rõ dữ liệu, mục đích, loại quyền và cách thu hồi không? |
| Audit | Có ghi người chấp thuận, thời điểm, quyền, policy version và lý do thay đổi không? |

## Những lỗi thiết kế thường gặp

- **Coi consent một lần là chấp thuận vĩnh viễn.** Xác định rõ thời hạn và phạm vi; consent theo phiên không tự trở thành consent theo client.
- **Lưu một cờ `consented=true` cho mọi quyền.** Ghi rõ subject, client, tenant, resource và tập scope đã chấp thuận.
- **Dùng consent của một client cho client khác.** Gắn quyết định với `client_id` cụ thể và kiểm tra lại khi cấp token.
- **Coi admin consent là quyền của mọi nhân viên.** Admin consent chỉ cho phép ứng dụng hoạt động theo phạm vi đã phê duyệt; API vẫn kiểm tra quyền của từng subject và tài nguyên.
- **Nhầm delegated permission với application permission.** Phân biệt ứng dụng hành động thay mặt người dùng với workload tự gọi API; application permission thường có tác động rộng hơn.
- **Xin tất cả scope ngay lần đầu.** Áp dụng incremental authorization và chỉ xin quyền khi tính năng cần.
- **Dùng `prompt=consent` ở mọi lần đăng nhập.** Chỉ yêu cầu hiển thị lại khi quyền hoặc policy thay đổi đáng kể.
- **Cho rằng thu hồi consent lập tức vô hiệu hóa mọi access token.** Đánh giá TTL, introspection, revocation và cơ chế đồng bộ trạng thái ở resource server.
- **Không tách consent theo tenant.** Có thể cấp nhầm quyền giữa tổ chức; mọi quyết định admin phải gắn tenant rõ ràng.
- **Không ghi audit hoặc không có giao diện thu hồi.** Người dùng và quản trị viên cần biết ứng dụng nào đang có quyền và có thể chấm dứt quyền đó.

Khi thiết kế consent, hãy xác định ai có quyền chấp thuận, quyết định áp dụng trong bao lâu và cho client/resource nào. Consent theo phiên phù hợp với quyết định ngắn hạn; consent theo client hỗ trợ kết nối ứng dụng được ghi nhớ cho từng người dùng; consent theo tổ chức cho phép quản trị viên phê duyệt ở phạm vi tenant. Dù dùng mô hình nào, authorization server vẫn phải áp dụng client registration và policy, còn resource server phải xác minh token và quyền trên tài nguyên cụ thể. Cách phân tách này giúp người dùng hiểu rõ việc chia sẻ dữ liệu, quản trị viên kiểm soát ứng dụng trong tổ chức và API chỉ thực hiện hành động đã được cấp phép.
