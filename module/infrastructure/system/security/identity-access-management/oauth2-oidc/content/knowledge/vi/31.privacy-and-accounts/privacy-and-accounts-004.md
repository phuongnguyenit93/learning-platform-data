# Lưu giữ, cập nhật và xóa dữ liệu hồ sơ

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, ta phân biệt OAuth 2.0 dùng cho ủy quyền với OpenID Connect (OIDC) dùng cho xác thực, rồi tìm hiểu authorization code, PKCE, scope, access token, ID token, xác minh token, quản lý phiên, consent, refresh và thu hồi cho ứng dụng web, mobile và dịch vụ. Bài này tập trung vào vòng đời dữ liệu hồ sơ: tổ chức lưu dữ liệu nào, giữ trong bao lâu, sửa dữ liệu ra sao và xử lý yêu cầu xóa tài khoản như thế nào trong hệ thống có identity provider, ứng dụng relying party và nhiều dịch vụ phụ thuộc.

Các nguyên tắc áp dụng cho mọi ngôn ngữ, framework và nhà cung cấp. Nghĩa vụ pháp lý cụ thể phụ thuộc khu vực, loại dữ liệu, vai trò của tổ chức và mục đích xử lý; cần ánh xạ quy trình kỹ thuật với chính sách và yêu cầu pháp lý đang áp dụng.

## Dữ liệu hồ sơ đi qua những đâu?

Trong hệ thống OAuth/OIDC, dữ liệu người dùng có thể xuất hiện ở nhiều nơi và có mục đích khác nhau:

| Nơi lưu | Ví dụ dữ liệu | Vai trò |
|---|---|---|
| Identity provider (IdP) | Tên hiển thị, email, số điện thoại, phương thức xác thực, trạng thái tài khoản, thuộc tính bảo mật | Quản lý danh tính và xác thực người dùng. |
| Ứng dụng relying party (RP/client) | Hồ sơ ứng dụng, tùy chọn, địa chỉ giao hàng, cấu hình cá nhân | Cung cấp chức năng riêng của ứng dụng. |
| Token và claim | `sub`, `email`, `name`, `email_verified`, `auth_time`, scope hoặc role theo thiết kế | Mang thông tin hoặc quyền cần thiết cho một giao dịch; thường là bản chụp tại thời điểm phát hành. |
| Resource server và dịch vụ nội bộ | Mã người dùng, quyền, dữ liệu nghiệp vụ, cache hồ sơ | Thực hiện nghiệp vụ và kiểm soát truy cập. |
| Hệ thống vận hành | Audit event, log đăng nhập, lịch sử consent, bản sao lưu | Bảo mật, điều tra, khôi phục và tuân thủ. |

Không phải dữ liệu nào cũng cần được sao chép đến mọi thành phần. Mỗi nơi lưu cần có mục đích, chủ sở hữu, căn cứ xử lý, thời hạn giữ và cách xử lý khi dữ liệu thay đổi hoặc tài khoản bị xóa.

Một cách phân chia hữu ích là xác định **nguồn dữ liệu có thẩm quyền**. IdP có thể là nguồn chính cho email đăng nhập và phương thức xác thực; ứng dụng có thể là nguồn chính cho tùy chọn giao diện hoặc địa chỉ giao hàng. Khi có nhiều nguồn, cần quy định rõ nguồn nào được phép cập nhật từng thuộc tính và cách giải quyết xung đột.

## Phân biệt hồ sơ, tài khoản, phiên và quyền ủy quyền

Các đối tượng sau thường liên quan nhưng có vòng đời khác nhau:

- **Hồ sơ (profile):** các thuộc tính mô tả người dùng hoặc tùy chọn cá nhân.
- **Tài khoản (account):** quan hệ đăng nhập và trạng thái người dùng trong một hệ thống.
- **Phiên (session):** trạng thái đăng nhập đang hoạt động tại IdP hoặc ứng dụng.
- **Grant/consent:** quyền mà người dùng hoặc chủ thể đã cấp cho client truy cập một số tài nguyên.
- **Token:** credential được phát hành để chứng minh quyền hoặc kết quả xác thực trong một phạm vi và thời hạn.
- **Liên kết liên bang (federated link):** quan hệ giữa tài khoản nội bộ và danh tính từ một IdP bên ngoài.

Xóa một thuộc tính hồ sơ không đồng nghĩa xóa tài khoản. Đăng xuất không đồng nghĩa thu hồi mọi token. Thu hồi consent không tự động xóa hồ sơ. Xóa tài khoản cũng cần xử lý phiên, grant, token, liên kết danh tính, dữ liệu nghiệp vụ và bản sao lưu theo chính sách tương ứng.

## Lưu giữ dữ liệu theo mục đích và thời hạn

Không nên giữ dữ liệu hồ sơ vô thời hạn chỉ vì có thể lưu được. Với mỗi nhóm dữ liệu, xác định:

1. **Mục đích:** dữ liệu cần cho đăng nhập, liên lạc, thực hiện hợp đồng, cá nhân hóa, bảo mật hay nghĩa vụ lưu trữ nào?
2. **Tối thiểu cần thiết:** có thể dùng định danh nội bộ hoặc thuộc tính ít nhạy cảm hơn không? Có cần lưu cả giá trị gốc và bản sao không?
3. **Căn cứ xử lý:** tổ chức dựa trên consent, hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp hay căn cứ phù hợp khác theo luật áp dụng?
4. **Thời hạn:** dữ liệu cần tồn tại bao lâu để hoàn thành mục đích? Sự kiện nào bắt đầu hoặc kết thúc thời hạn?
5. **Vị trí và bên nhận:** dữ liệu có trong IdP, RP, log, cache, kho phân tích, nhà cung cấp hay bản sao lưu nào?
6. **Kết thúc vòng đời:** khi hết mục đích, dữ liệu được xóa, ẩn danh, tổng hợp hoặc hạn chế xử lý như thế nào?

Ví dụ bảng chính sách:

| Nhóm dữ liệu | Mục đích | Quy tắc lưu giữ cần xác định |
|---|---|---|
| Email đăng nhập | Đăng nhập, thông báo bảo mật và khôi phục tài khoản | Giữ khi tài khoản hoạt động; cập nhật sau khi xác minh địa chỉ mới; xóa hoặc tách khỏi tài khoản khi kết thúc theo chính sách. |
| Tên hiển thị và ảnh đại diện | Hiển thị trong ứng dụng | Cho phép sửa; chỉ giữ trong thời gian còn cần cho tính năng. |
| Thuộc tính xác thực | MFA, passkey, thiết bị tin cậy | Có kiểm soát truy cập chặt; thu hồi khi người dùng gỡ phương thức hoặc tài khoản đóng. |
| Consent/grant | Chứng minh phạm vi ủy quyền | Lưu trạng thái và thời điểm cần thiết để vận hành, kiểm toán; không giữ token thô làm bằng chứng consent. |
| Access/refresh token | Truy cập tài nguyên | Chỉ lưu ở nơi cần thiết, bảo vệ như credential và xóa/thu hồi theo vòng đời token. |
| Log bảo mật | Phát hiện gian lận và điều tra | Lưu theo thời hạn được phê duyệt; giảm hoặc che dữ liệu nhận dạng không cần thiết. |
| Dữ liệu giao dịch | Thực hiện nghiệp vụ và nghĩa vụ lưu hồ sơ | Theo lịch lưu trữ nghiệp vụ/pháp lý riêng; có thể cần tách khỏi hồ sơ đăng nhập. |

Thời hạn cụ thể không thể chọn chỉ dựa trên một con số chung cho mọi hệ thống. Chủ sở hữu dữ liệu, bộ phận pháp lý và bảo mật cần thống nhất lịch lưu giữ, ngoại lệ legal hold và quy trình hủy.

## OIDC claims không phải hồ sơ có thẩm quyền

ID token là assertion về kết quả xác thực dành cho OIDC client. Nó có thể chứa một số claim hồ sơ như `name` hoặc `email`, nhưng thường là ảnh chụp dữ liệu tại thời điểm token được phát hành. Thay đổi email trong IdP không sửa nội dung của ID token đã phát hành trước đó.

Tương tự, access token có thể mang claim phục vụ resource server, nhưng không nên dùng token như kho hồ sơ lâu dài. Token có thời hạn, có thể bị thu hồi hoặc hết hiệu lực, và chỉ nên chứa thông tin cần thiết cho mục đích của token.

Nếu client cần dữ liệu hồ sơ mới nhất, có thể dùng OIDC UserInfo Endpoint với access token có scope phù hợp, hoặc API hồ sơ của ứng dụng. UserInfo trả về claim gắn với subject mà access token đại diện; client phải xác minh phản hồi và đảm bảo `sub` khớp với subject đã xác minh từ ID token. Không tự suy ra rằng mọi claim trong ID token sẽ luôn đồng bộ với UserInfo.

Khi lưu hồ sơ nội bộ, nên giữ định danh liên kết như cặp issuer và subject (`iss`, `sub`) theo hợp đồng OIDC. `sub` chỉ duy nhất trong phạm vi issuer; không coi một giá trị `sub` đơn lẻ là định danh toàn cục. Nếu IdP dùng pairwise subject identifier, cùng một người có thể có `sub` khác nhau ở các client khác nhau. Cần thiết kế liên kết tài khoản có xác minh, tránh tự động ghép hồ sơ chỉ vì hai tài khoản có cùng email.

## Cập nhật dữ liệu hồ sơ an toàn

### Xác minh người yêu cầu và thuộc tính thay đổi

Trước khi cập nhật, xác định người yêu cầu có quyền với tài khoản hay không. Với thay đổi nhạy cảm như email đăng nhập, số điện thoại khôi phục, phương thức MFA hoặc thông tin thanh toán, có thể cần xác thực lại, xác minh kênh mới hoặc bước phê duyệt bổ sung.

Không coi việc người dùng đang có một phiên cũ là đủ cho mọi thay đổi nhạy cảm. Chính sách có thể yêu cầu recent authentication, kiểm tra `auth_time`, MFA hoặc xác nhận qua kênh độc lập. Token/claim chỉ là đầu vào cho quyết định; ứng dụng vẫn phải kiểm tra trạng thái phiên và quy tắc nghiệp vụ.

### Quy trình cập nhật email

Một quy trình an toàn thường gồm:

1. Người dùng yêu cầu thay đổi email và xác thực lại nếu chính sách yêu cầu.
2. Hệ thống kiểm tra định dạng, tính duy nhất theo quy tắc tài khoản và rủi ro liên kết nhầm.
3. Gửi thông điệp xác minh đến địa chỉ mới bằng một token xác minh ngắn hạn, dùng một lần và gắn với đúng tài khoản cùng mục đích.
4. Chỉ sau khi xác minh thành công mới đánh dấu email mới là đã xác minh và chuyển nó thành địa chỉ chính theo chính sách.
5. Thông báo thay đổi đến kênh cũ hoặc kênh bảo mật khác khi phù hợp để người dùng phát hiện thay đổi trái phép.
6. Cập nhật nguồn dữ liệu có thẩm quyền, phát sự kiện cho các hệ thống phụ thuộc và xử lý cache.
7. Rà soát phiên, yếu tố khôi phục và hoạt động bất thường; thu hồi phiên/token nếu có dấu hiệu tài khoản bị chiếm.

Không đánh dấu `email_verified=true` chỉ vì người dùng đã nhập địa chỉ mới. Claim này phải phản ánh trạng thái xác minh theo chính sách của issuer.

### Cập nhật thuộc tính giữa IdP và ứng dụng

Nếu IdP là nguồn chính, ứng dụng nên nhận cập nhật qua UserInfo, API hồ sơ, webhook hoặc cơ chế đồng bộ được nhà cung cấp hỗ trợ. Mỗi sự kiện cần có định danh người dùng, loại thuộc tính thay đổi, thời điểm, phiên bản hoặc mã sự kiện để xử lý lặp an toàn.

Nếu ứng dụng là nguồn chính cho một thuộc tính, không ghi ngược thuộc tính đó vào IdP trừ khi có API và chính sách rõ ràng. Tránh vòng lặp đồng bộ trong đó IdP cập nhật RP, RP ghi lại IdP, rồi hai bên liên tục phát sự kiện.

Khi đồng bộ thất bại, cần retry có giới hạn, hàng đợi lỗi và khả năng đối soát. Không âm thầm tiếp tục dùng dữ liệu cũ vô thời hạn đối với thuộc tính ảnh hưởng đến bảo mật hoặc quyền truy cập. Với dữ liệu hiển thị ít nhạy cảm, có thể chấp nhận độ trễ nếu chính sách nêu rõ.

## Xóa dữ liệu và đóng tài khoản

Yêu cầu “xóa tài khoản” cần được phân tích thành các hành động cụ thể. Người dùng có thể chỉ muốn xóa một thuộc tính, ngắt liên kết IdP, đóng tài khoản ứng dụng hoặc yêu cầu xóa dữ liệu cá nhân. Những hành động này không nhất thiết có cùng phạm vi.

### Phân loại yêu cầu

| Yêu cầu | Phạm vi xử lý |
|---|---|
| Xóa thuộc tính | Xóa hoặc thay thế một trường hồ sơ nếu không còn cần thiết và không có căn cứ giữ lại. |
| Thu hồi consent | Ngăn client tiếp tục dùng grant tương ứng; xử lý token và phiên theo chính sách. |
| Ngắt liên kết IdP | Xóa quan hệ đăng nhập liên bang; cần bảo đảm người dùng còn phương thức đăng nhập hợp lệ nếu tài khoản tiếp tục tồn tại. |
| Vô hiệu hóa tài khoản | Chặn đăng nhập và hoạt động mới; dữ liệu có thể vẫn được giữ trong thời gian điều tra, khôi phục hoặc nghĩa vụ lưu trữ. |
| Xóa tài khoản ứng dụng | Kết thúc tài khoản tại RP và xử lý dữ liệu do RP kiểm soát, bao gồm dữ liệu nghiệp vụ theo chính sách. |
| Xóa danh tính tại IdP | Yêu cầu IdP xử lý tài khoản và dữ liệu thuộc quyền kiểm soát của IdP; không tự động xóa bản sao tại mọi RP. |

Giao diện yêu cầu xóa cần giải thích phạm vi, dữ liệu nào sẽ xóa, dữ liệu nào có thể phải giữ và tác động đến đăng nhập liên kết hoặc giao dịch đang mở. Không hứa xóa ngay mọi bản sao nếu hệ thống còn backup, legal hold hoặc nghĩa vụ lưu trữ hợp lệ.

### Quy trình xóa tài khoản ở relying party

Một quy trình điển hình có thể gồm:

1. **Xác thực yêu cầu:** xác minh người yêu cầu kiểm soát tài khoản; với thao tác nhạy cảm, yêu cầu xác thực gần đây hoặc bước xác nhận bổ sung.
2. **Ghi nhận yêu cầu:** tạo request ID, thời điểm, phạm vi và trạng thái xử lý. Không ghi credential hoặc dữ liệu hồ sơ thô không cần thiết vào audit.
3. **Chặn hoạt động mới:** chuyển tài khoản sang trạng thái pending deletion/disabled theo chính sách, ngăn đăng nhập mới và tác vụ nhạy cảm.
4. **Kết thúc phiên:** vô hiệu hóa session phía server tại RP và yêu cầu IdP kết thúc phiên nếu có cơ chế tích hợp phù hợp.
5. **Thu hồi quyền:** thu hồi refresh token, grant hoặc consent liên quan bằng endpoint/cơ chế được IdP hỗ trợ; xử lý access token đã phát hành tại resource server.
6. **Xử lý liên kết:** gỡ federated identity link, thiết bị tin cậy, phương thức khôi phục và các liên kết tài khoản theo chính sách.
7. **Xử lý dữ liệu:** xóa hoặc ẩn danh dữ liệu hồ sơ, dữ liệu ứng dụng và cache thuộc phạm vi; gửi yêu cầu đến processor hoặc hệ thống phụ thuộc.
8. **Giữ lại ngoại lệ hợp lệ:** tách dữ liệu cần giữ theo nghĩa vụ pháp lý, chống gian lận hoặc tranh chấp khỏi dữ liệu hoạt động; hạn chế truy cập và đặt ngày xem xét/xóa.
9. **Xử lý backup:** áp dụng lịch hết hạn backup và cơ chế tombstone để bản ghi đã xóa không bị khôi phục trở lại hệ thống hoạt động.
10. **Xác nhận:** thông báo kết quả và phạm vi đã xử lý; nếu một hệ thống phụ thuộc chưa hoàn tất, ghi rõ trạng thái và tiếp tục theo dõi.

Thứ tự thực tế có thể khác theo kiến trúc, nhưng phải ngăn tài khoản tiếp tục sử dụng quyền trong khi việc xóa đang được xử lý.

## Thu hồi consent, token và phiên không phải là xóa dữ liệu

OAuth Token Revocation (RFC 7009) cho phép client yêu cầu authorization server thu hồi token. Thu hồi refresh token thường ngăn việc xin access token mới bằng token đó. Tuy nhiên, thu hồi token không đồng nghĩa xóa hồ sơ người dùng hoặc dữ liệu nghiệp vụ.

Access token dạng JWT tự xác minh có thể tiếp tục được resource server chấp nhận đến `exp` nếu API không có cơ chế kiểm tra trạng thái bổ sung. Vì vậy quy trình đóng tài khoản cần xác định cách chặn access token còn hiệu lực: introspection, denylist, sự kiện thu hồi, session/version check hoặc thời hạn token ngắn theo chính sách.

Logout tại RP thường kết thúc phiên ứng dụng. OIDC logout có thể thông báo kết thúc phiên giữa RP và OP/IdP bằng cơ chế mà hai bên hỗ trợ. Nhưng logout không tự xóa grant, refresh token, hồ sơ hoặc dữ liệu trong mọi dịch vụ. Từng hành động phải được điều phối rõ.

Thu hồi consent cũng có phạm vi cụ thể: nó thay đổi quyền client được phép sử dụng trong tương lai. Hệ thống cần quyết định có thu hồi token đã cấp, kết thúc phiên client hay giữ dữ liệu được tạo hợp pháp trước đó. Việc rút consent không tự động làm mọi dữ liệu đã xử lý biến mất; căn cứ lưu giữ và nghĩa vụ liên quan vẫn cần được đánh giá.

## Dữ liệu trong log, cache, bản sao và hệ thống phụ thuộc

Xóa một bản ghi trong cơ sở dữ liệu chính không đảm bảo dữ liệu đã biến mất khỏi toàn hệ thống. Hãy lập bản đồ các bản sao:

- Cache tại API gateway, resource server, ứng dụng và CDN.
- Search index, data warehouse, analytics và hệ thống báo cáo.
- Log ứng dụng, audit, APM, crash report và ticket hỗ trợ.
- Hàng đợi, dead-letter queue, event store và dữ liệu đồng bộ tạm thời.
- Nhà cung cấp xử lý dữ liệu, IdP liên bang và ứng dụng tích hợp.
- Snapshot, backup, bản sao phục hồi thảm họa và thiết bị lưu trữ ngoại tuyến.

Với cache, có thể xóa theo user ID, subject key hoặc version; đảm bảo cache miss không tự tái tạo dữ liệu đã xóa từ một nguồn cũ. Với event-driven system, phát sự kiện xóa có định danh duy nhất, cho phép consumer xử lý lặp an toàn và theo dõi trạng thái từng hệ thống.

Backup thường không thể chỉnh sửa từng bản ghi ngay lập tức. Tổ chức có thể áp dụng thời hạn hết hạn cố định, kiểm soát truy cập chặt và tombstone để khi restore, hệ thống áp dụng lại các yêu cầu xóa đã phát sinh sau thời điểm backup. Không đưa dữ liệu đã xóa trở lại hoạt động chỉ vì khôi phục snapshot cũ.

Log bảo mật có thể cần giữ một số thông tin tối thiểu để điều tra hoặc đáp ứng nghĩa vụ. Khi được phép, giảm định danh trực tiếp, che dữ liệu, tách bảng ánh xạ và hạn chế quyền truy cập. Không xóa hoặc thay đổi audit bắt buộc theo cách phá vỡ tính toàn vẹn của bằng chứng; thay vào đó xác định rõ căn cứ, thời hạn và quyền truy cập.

## Federated account và vòng đời tại nhiều hệ thống

Một người dùng có thể đăng nhập vào nhiều RP bằng cùng IdP. Xóa tài khoản ở một RP không nhất thiết xóa tài khoản ở IdP hoặc các RP khác. Ngược lại, IdP đóng tài khoản có thể khiến các RP mất khả năng xác thực người dùng trong tương lai nhưng không tự xóa dữ liệu RP đã lưu.

Thiết kế liên bang cần xác định:

- Bên nào là nguồn có thẩm quyền cho từng thuộc tính.
- IdP có phát sự kiện account disabled/deleted hay không và RP nhận bằng cơ chế nào.
- RP xử lý tài khoản khi không còn xác thực được với IdP.
- Cách liên kết và ngắt liên kết tài khoản mà không ghép nhầm hai người.
- Quy trình xóa dữ liệu ở các processor và hệ thống tích hợp.
- Cách xử lý tài khoản có nhiều phương thức đăng nhập hoặc nhiều liên kết IdP.

Không dùng email làm khóa liên kết duy nhất nếu email có thể thay đổi hoặc được tái sử dụng. Dùng định danh ổn định theo hợp đồng issuer/subject và yêu cầu xác minh khi người dùng liên kết một danh tính mới. Nếu IdP dùng pairwise subject, cần dùng cơ chế account linking do IdP hỗ trợ hoặc quy trình xác minh người dùng rõ ràng.

## Ví dụ: người dùng đổi email rồi yêu cầu xóa tài khoản

Giả sử Alice dùng IdP để đăng nhập vào một ứng dụng thương mại điện tử. Email trong IdP là nguồn chính cho email xác thực; địa chỉ giao hàng là dữ liệu do ứng dụng quản lý.

Khi Alice đổi email, IdP xác minh địa chỉ mới và phát sự kiện cập nhật. RP nhận sự kiện, xác minh nguồn phát, cập nhật email hồ sơ và xóa cache cũ. ID token đã phát hành trước đó vẫn có thể chứa email cũ cho đến khi hết hạn; ứng dụng không dùng claim cũ làm nguồn chính để ghi đè dữ liệu mới.

Khi Alice yêu cầu xóa tài khoản, RP xác minh yêu cầu, chặn phiên mới, kết thúc phiên hiện tại, thu hồi refresh token/grant liên quan, gỡ liên kết IdP và xóa hồ sơ cùng dữ liệu không còn căn cứ giữ. Nếu có giao dịch cần lưu theo nghĩa vụ pháp lý, dữ liệu đó được tách khỏi hồ sơ hoạt động, giới hạn truy cập và giữ theo lịch riêng. Cache được xóa; backup được xử lý theo chu kỳ hết hạn và tombstone. RP thông báo phần đã xóa và phần phải giữ cùng lý do, nếu chính sách yêu cầu.

Ví dụ này cho thấy cập nhật claim và xóa tài khoản là hai quy trình có nhiều thành phần; chỉ sửa bản ghi hồ sơ trong IdP hoặc chỉ xóa một hàng trong RP là chưa đủ.

## Kiểm thử vòng đời dữ liệu

Kiểm thử nên xác nhận cả kết quả ở giao diện và trạng thái tại các hệ thống liên quan:

| Tình huống | Kết quả mong đợi |
|---|---|
| Người dùng sửa tên hiển thị | Nguồn có thẩm quyền cập nhật; các bản sao được đồng bộ theo SLA đã định. |
| Người dùng thay email đăng nhập | Email mới chỉ được đánh dấu xác minh sau bước xác minh; email cũ không ghi đè ngược lại. |
| IdP phát sự kiện cập nhật lặp | RP xử lý idempotent, không tạo bản ghi hoặc thông báo trùng. |
| UserInfo trả `sub` khác ID token đã xác minh | Client từ chối ghép dữ liệu và ghi nhận lỗi giao thức. |
| Người dùng thu hồi consent | Client không tiếp tục dùng grant; token/phiên liên quan được xử lý theo chính sách. |
| Người dùng logout | Phiên tại RP kết thúc; các cơ chế logout liên bang hoạt động theo cấu hình. |
| Người dùng yêu cầu xóa tài khoản | Tài khoản bị chặn; phiên, grant, liên kết và dữ liệu thuộc phạm vi được xử lý. |
| JWT access token cũ còn hạn sau thu hồi | Resource server từ chối theo cơ chế thu hồi/trạng thái đã thiết kế hoặc chấp nhận trong giới hạn rủi ro đã công bố. |
| Backup cũ được restore | Tombstone được áp dụng lại; dữ liệu đã xóa không trở lại hệ thống hoạt động. |
| Một processor không nhận được yêu cầu xóa | Có retry, cảnh báo, trạng thái chưa hoàn tất và chủ sở hữu xử lý. |
| Tài khoản có legal hold | Dữ liệu thuộc phạm vi hold được tách, hạn chế truy cập và không bị xóa trái nghĩa vụ. |

## Checklist thiết kế và vận hành

- [ ] Lập danh mục dữ liệu hồ sơ, mục đích, nguồn có thẩm quyền, vị trí lưu và bên nhận.
- [ ] Đặt thời hạn lưu giữ cho từng nhóm dữ liệu và sự kiện bắt đầu/kết thúc thời hạn.
- [ ] Chỉ đưa claim cần thiết vào ID/access token; không dùng token làm hồ sơ lâu dài.
- [ ] Liên kết OIDC account theo issuer và subject; không tự ghép chỉ bằng email.
- [ ] Xác minh lại người dùng trước thay đổi nhạy cảm; xác minh email/số điện thoại mới trước khi đánh dấu verified.
- [ ] Đồng bộ thay đổi có phiên bản, idempotency, retry và đối soát.
- [ ] Phân biệt xóa thuộc tính, thu hồi consent, logout, unlink IdP, disable account và delete account.
- [ ] Khi xóa, xử lý phiên, grant, refresh token, access token còn hiệu lực và các liên kết.
- [ ] Lập bản đồ cache, log, analytics, hàng đợi, processor và backup.
- [ ] Có tombstone hoặc cơ chế tương đương để dữ liệu đã xóa không quay lại sau restore.
- [ ] Tách dữ liệu phải giữ theo nghĩa vụ hợp lệ; giới hạn truy cập và thời hạn giữ.
- [ ] Ghi nhận request ID và trạng thái xử lý mà không lưu credential hoặc dữ liệu nhạy cảm thừa.
- [ ] Kiểm thử cập nhật, xóa, đồng bộ liên bang, thu hồi token và phục hồi backup.

Quản lý dữ liệu hồ sơ là vòng đời xuyên suốt IdP, RP và các dịch vụ phụ thuộc. Một quy trình đáng tin cậy phải biết dữ liệu nào có thẩm quyền ở đâu, cập nhật có xác minh, xóa đúng phạm vi, xử lý riêng phiên và token, đồng thời bảo đảm bản sao lưu hoặc hệ thống tích hợp không đưa dữ liệu đã xóa trở lại hoạt động.
