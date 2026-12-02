# Ngăn khôi phục tài khoản làm giảm mức bảo đảm xác thực

Một tài khoản được bảo vệ bằng mật khẩu và WebAuthn vẫn có thể bị chiếm nếu người gọi hỗ trợ chỉ cần biết email, tên và mã nhân viên để được xóa MFA rồi đăng ký yếu tố mới. Kẻ tấn công không cần đánh bại WebAuthn; họ đi qua một đường khôi phục yếu hơn.

Vì vậy, mức bảo đảm của tài khoản phải được xét trên **toàn bộ vòng đời credential**: đăng ký, sử dụng, thay thế, thu hồi và khôi phục. Một flow đăng nhập mạnh không bù được quy trình cấp lại yếu tố thiếu bằng chứng.

Trong Keycloak, các công cụ như reset credential, required action, recovery code và quản trị phiên là những thành phần để xây quy trình. Chúng không tự xác định ai có quyền được khôi phục tài khoản trong mọi tình huống nghiệp vụ.

Bài học trình bày cách thiết kế các ranh giới ấy trong nền tảng danh tính tập trung, không phụ thuộc ngôn ngữ hoặc framework của ứng dụng.

## 1. Bắt đầu từ tài sản bị mất và bằng chứng còn lại

Không gộp tất cả yêu cầu thành “reset MFA”. Người dùng có thể đang ở những trạng thái rất khác nhau:

| Tình huống | Bằng chứng có thể còn | Vấn đề cần giải quyết |
|---|---|---|
| Quên mật khẩu, còn WebAuthn hoặc yếu tố phù hợp | Credential đã liên kết vẫn dùng được | Ràng buộc credential thay thế theo chính sách |
| Mất điện thoại OTP, còn phương thức dự phòng | Mật khẩu và recovery code hoặc credential khác | Thay yếu tố bị mất |
| Mất mọi yếu tố, còn kênh khôi phục đã thiết lập | Mã/kênh khôi phục và dữ liệu kiểm chứng phù hợp | Khôi phục tài khoản theo mức rủi ro |
| Mất mọi yếu tố và cả kênh khôi phục | Không còn bằng chứng online đủ dùng | Quy trình xác minh lại hoặc hỗ trợ có kiểm soát |
| Nghi secret hoặc thiết bị đã bị sao chép | Có thể còn quyền truy cập hợp lệ nhưng có nguy cơ chiếm dụng | Thu hồi credential và xử lý phiên liên quan |
| Vẫn đủ yếu tố nhưng muốn đổi thiết bị | Có thể xác thực ở mức cần thiết | Thao tác quản lý credential, không cần đường yếu hơn |

NIST phân biệt việc thay một credential khi vẫn xác thực được với quá trình phục hồi sau khi mất khả năng xác thực ở mức mong muốn. Tài liệu cũng mô tả các phương thức như mã khôi phục, liên hệ khôi phục và xác minh lại danh tính theo điều kiện tương ứng. [Account recovery trong NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html).

Phân loại đúng giúp tránh hai cực đoan: bắt người vẫn còn bằng chứng mạnh đi qua hỗ trợ thủ công không cần thiết, hoặc cho người mất mọi bằng chứng được cấp lại toàn quyền qua một thao tác quá dễ.

## 2. Mức bảo đảm đến từ chuỗi ràng buộc, không từ số credential

Sau khôi phục, tài khoản có thể lại có một mật khẩu và một OTP. Điều đó chưa chứng minh quá trình khôi phục giữ nguyên mức bảo đảm.

Xét chuỗi sau:

```text
Kẻ tấn công kiểm soát email
        ↓
Dùng email để đặt mật khẩu mới
        ↓
Dùng cùng email để được xóa OTP cũ
        ↓
Đăng ký OTP trên thiết bị của kẻ tấn công
        ↓
Tài khoản lại có hai yếu tố nhưng đã đổi chủ
```

Điểm yếu là bằng chứng cho việc thay credential, không phải công thức OTP.

Mỗi lần ràng buộc một yếu tố mới cần trả lời:

- Ai yêu cầu thay đổi?
- Bằng chứng nào liên kết người yêu cầu với tài khoản?
- Bằng chứng đó có độc lập với yếu tố bị mất hoặc nghi bị lộ không?
- Kết quả cho phép làm gì và có thời hạn nào?
- Chủ tài khoản có nhận được thông báo qua kênh phù hợp không?

Một credential mới được tạo thành công chỉ chứng minh thiết bị mới có thể sử dụng credential ấy. Nó không tự chứng minh người đăng ký là chủ hợp lệ nếu bước cho phép đăng ký đã bị vượt qua.

## 3. Những đường hạ mức thường bị bỏ sót

| Đường yếu | Vì sao gây rủi ro |
|---|---|
| Chỉ cần mật khẩu để xóa yếu tố thứ hai | Người lộ mật khẩu có thể vô hiệu hóa chính lớp bảo vệ còn lại |
| Cùng một email reset cả mật khẩu và MFA | Một kênh có thể trở thành chìa khóa cho mọi credential |
| Helpdesk hỏi thông tin công khai | Người ngoài có thể biết hoặc tìm được câu trả lời |
| Người dùng tự đổi kênh khôi phục rồi dùng ngay | Kẻ có phiên tạm thời có thể chuyển đường khôi phục sang mình |
| Xóa OTP trong realm dùng MFA Conditional | Người không còn credential có thể làm nhóm MFA bị bỏ qua |
| Bật required action đăng ký mới rồi coi là MFA cũ | Bằng chứng đăng ký mới bị đánh đồng với yếu tố đã được cấp trước |
| Fallback yếu nhưng vẫn gắn ACR mức cao | Ứng dụng và API không biết mức đã bị giảm |
| Reset mật khẩu nhưng để mọi phiên nguy hiểm tiếp tục | Bên đang giữ phiên hoặc token có thể còn quyền truy cập |
| Thông báo chỉ gửi đến địa chỉ vừa thay đổi | Chủ cũ có thể không biết sự kiện khôi phục |

Không nhất thiết mọi hàng đều xảy ra trong cấu hình Keycloak mặc định. Đây là các giả thuyết cần kiểm tra trên flow, chính sách tài khoản và quy trình hỗ trợ thực tế.

## 4. Đặt chính sách khôi phục theo mức tài khoản và hành động

Một tài khoản chỉ dùng để xem nội dung công khai và một tài khoản quản trị realm có hậu quả chiếm dụng khác nhau. Chính sách nên xác định phạm vi được bảo vệ thay vì một nút reset chung cho mọi đối tượng.

Ví dụ khái niệm:

| Nhóm | Yêu cầu thiết kế |
|---|---|
| Tài khoản thông thường | Có phương thức dự phòng được thiết lập trước và giới hạn thử |
| Tài khoản truy cập dữ liệu nhạy cảm | Bằng chứng khôi phục và quyền sau khôi phục được đánh giá theo rủi ro |
| Quản trị hoặc tài khoản đặc quyền | Quy trình hỗ trợ chặt hơn, quyền quản trị reset được giới hạn và giám sát |
| Tài khoản có yêu cầu assurance được cam kết | Phương thức khôi phục phải đáp ứng profile/tiêu chuẩn thực sự áp dụng |

Không tự gán số LoA nội bộ rồi coi đó là một mức AAL được chứng nhận. Nếu tổ chức cần đáp ứng một profile như NIST, phải đánh giá toàn bộ điều kiện của profile đó, gồm phương thức khôi phục, quản lý credential và thông báo, không chỉ tên của một claim.

Khi chưa có đủ bằng chứng cho quyền truy cập nhạy cảm, hệ thống có thể giữ trạng thái chờ khôi phục và chỉ cho phép những thao tác cần để hoàn tất quy trình. Điều đó phải được thực thi ở backend hoặc API, không chỉ bằng việc ẩn nút trên giao diện.

## 5. Chuẩn bị phương thức dự phòng trước khi mất yếu tố

Khôi phục dễ kiểm soát hơn khi tài khoản đã có đường dự phòng được cấp trong một ngữ cảnh đủ mạnh.

Các lựa chọn có thể gồm credential thứ hai, mã khôi phục hoặc một kênh khôi phục đã được xác minh theo chính sách. Chúng cần có vòng đời riêng: cấp phát, lưu giữ, thay thế, thu hồi và giới hạn sử dụng.

### Recovery code trong Keycloak

Keycloak hỗ trợ Recovery Authentication Code Form làm phương thức dự phòng cho yếu tố thứ hai trong các flow được cấu hình tương ứng. Mã được tiêu thụ theo cơ chế một lần của tính năng. [Recovery codes của Keycloak](https://www.keycloak.org/docs/26.5.7/server_admin/index.html).

Đây không phải quyền bỏ qua mọi điều kiện. Nếu chính sách là mật khẩu và một trong OTP/recovery code, recovery code chỉ thay cho nghĩa vụ được cho phép ở vị trí đó.

Cần kiểm tra:

- Mã được cấp khi người dùng đang ở ngữ cảnh được phép.
- Người dùng biết cách lưu ở nơi phù hợp, tránh cùng điểm mất với yếu tố chính.
- Mã đã dùng không tiếp tục tạo quyền trong lần sau.
- Việc phát bộ mã mới xử lý bộ cũ theo chính sách.
- Thử mã sai chịu giới hạn và có thể quan sát được.

### Phương thức dự phòng có thể cùng chung điểm thất bại

Hai ứng dụng OTP sao chép cùng secret trên hai thiết bị không tự là hai credential độc lập có thể thu hồi riêng. Một mã khôi phục được lưu ngay trong chiếc điện thoại duy nhất bị mất cũng có thể không giúp khôi phục.

Tương tự, email khôi phục, mật khẩu email và bản sao OTP cùng phụ thuộc một tài khoản đồng bộ có thể tạo điểm tập trung rủi ro. Cần đánh giá nguồn độc lập thực tế, không chỉ đếm tên phương thức.

## 6. Thiết kế luồng khôi phục thành các trạng thái rõ ràng

Có thể dùng mô hình kiến trúc sau:

```mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> RecoveryRequested: Yêu cầu khôi phục
    RecoveryRequested --> EvidenceChecked: Bằng chứng được kiểm tra
    EvidenceChecked --> RestrictedRebinding: Được phép thay credential trong phạm vi hẹp
    RestrictedRebinding --> CredentialVerified: Credential mới được kiểm chứng
    CredentialVerified --> Normal: Hoàn tất chính sách và xử lý trạng thái liên quan
    RecoveryRequested --> Rejected: Không đủ điều kiện
    EvidenceChecked --> Rejected: Bằng chứng không đạt
    RestrictedRebinding --> Expired: Hết hạn hoặc bỏ dở
```

Tên trạng thái là gợi ý cho hệ thống tích hợp, không phải danh sách trạng thái có sẵn mặc định trong Keycloak.

### Yêu cầu khôi phục

Tạo mã giao dịch nội bộ, xác định tài khoản theo cách hạn chế lộ thông tin và ghi nhận loại sự cố. Không tạo quyền thay credential chỉ vì người gửi biết username.

### Kiểm tra bằng chứng

Áp dụng chính sách theo những yếu tố còn lại, kênh đã được thiết lập và rủi ro của tài khoản. Nếu có hỗ trợ thủ công, cần bằng chứng và người chịu trách nhiệm rõ ràng.

### Cấp quyền ràng buộc lại trong phạm vi hẹp

Quyền tạm thời chỉ nên dùng cho hành động cần thiết, có thời hạn, ràng buộc tài khoản/giao dịch và không tự mang toàn bộ quyền ứng dụng.

### Kiểm chứng credential mới

Người dùng cần hoàn tất đăng ký và thử sử dụng theo cơ chế phù hợp. Việc chỉ mở được trang cấu hình chưa phải hoàn tất.

### Hoàn tất và xử lý trạng thái liên quan

Thu hồi hoặc thay thế yếu tố cũ theo quyết định, xử lý phiên/token liên quan, thông báo và lưu bằng chứng kiểm toán. Chỉ khôi phục quyền nhạy cảm khi các điều kiện đã đạt.

Các bước có thể trải qua nhiều hệ thống. Cần thiết kế cách xử lý lỗi hoặc gián đoạn để một giao dịch dở không tạo trạng thái có toàn quyền nhưng chưa hoàn tất bằng chứng.

## 7. Kiểm tra đúng các cơ chế Keycloak đang dùng

### Reset Credentials flow

Quy trình quên mật khẩu có thể có những bước liên quan credential khác. Không giả định nó chỉ thay mật khẩu và luôn giữ nguyên OTP. Phải mở đúng flow được bind và xem từng execution, condition cùng cấu hình của nó.

Tài liệu Keycloak mô tả những đường reset có thể yêu cầu người dùng cấu hình lại OTP sau khi dùng liên kết email. Do đó, việc email có thể dẫn tới thay cả mật khẩu lẫn yếu tố thứ hai cần được đánh giá theo chính sách của tổ chức. [Quản lý và khôi phục credential trong Keycloak](https://www.keycloak.org/docs/26.7.0/server_admin/).

### Required actions

Configure OTP hoặc hành động đăng ký WebAuthn tạo đường ràng buộc credential. Chúng không tự quyết định người đang đứng trước màn hình có bằng chứng đủ mạnh để được nhận yếu tố mới.

Gán required action sau khi xóa yếu tố cũ có thể dẫn đến việc người chỉ còn mật khẩu được cấp yếu tố mới. Đây có thể là thiết kế onboarding có chủ đích, nhưng không được tự coi là bảo toàn cùng mức assurance cho mọi loại tài khoản.

### Xóa credential khi MFA là Conditional

Nếu flow chỉ hỏi OTP khi người dùng đã cấu hình, việc xóa OTP có thể làm điều kiện không còn thỏa và nhóm MFA không chạy. Một thao tác hỗ trợ tưởng chỉ là “reset thiết bị” đã thay đổi đường xác thực.

Sau khi xóa hoặc reset credential trong lab, phải thử đăng nhập bằng các bằng chứng còn lại để chứng minh không xuất hiện đường vượt chính sách.

### Account Console và AIA

Đường tự quản lý thêm hoặc xóa credential cần được bảo vệ bằng xác thực lại và mức phù hợp. Một phiên SSO có từ lâu chưa chắc đủ để cho phép thay yếu tố.

Nếu dùng Application Initiated Action, kiểm tra hành động hoàn tất hay bị hủy, độ mới xác thực và chính sách đang áp dụng. Đừng coi callback quay về là bằng chứng đã thay credential thành công.

## 8. Bảo vệ liên kết và kênh khôi phục

Liên kết email hoặc mã khôi phục có thể mang quyền thực hiện hành động. Người có liên kết có thể sử dụng quyền đó trong phạm vi mà hệ thống cấp.

Cần xác định:

| Thuộc tính | Điều cần bảo vệ |
|---|---|
| Mục đích | Chỉ cho phép đúng hành động cần thiết |
| Tài khoản | Không đổi đích sang người dùng khác |
| Thời hạn | Đủ cho quy trình nhưng không kéo dài tùy tiện |
| Sử dụng lại | Kiểm tra và ngăn tác động lặp theo cơ chế hỗ trợ |
| Redirect | Chỉ quay về địa chỉ được cho phép |
| Ràng buộc giao dịch | Không nhầm giữa nhiều yêu cầu hoặc tab |
| Lưu và log | Không ghi token hành động hoặc mã nguyên vẹn |

Kiểm tra hành vi một lần và hết hạn trên đúng phiên bản Keycloak cùng loại action token đang dùng. Không suy mọi loại liên kết đều có cùng vòng đời chỉ vì cùng được gửi bằng email.

### Thay kênh khôi phục là thao tác nhạy cảm

Nếu người dùng có thể đổi email sang địa chỉ mới rồi lập tức dùng địa chỉ đó để reset mọi yếu tố, đường thay email đã trở thành một phần của đường chiếm tài khoản.

Cần bảo vệ việc thêm hoặc thay kênh, xác minh kênh mới và gửi thông báo qua các kênh đã biết theo chính sách. Không dùng việc người yêu cầu kiểm soát một địa chỉ vừa cung cấp làm bằng chứng duy nhất liên kết họ với tài khoản cũ.

## 9. Helpdesk không được trở thành yếu tố tùy ý

Một nhân viên hỗ trợ có quyền xóa credential thực chất đang nắm một phần quyền quyết định ai được truy cập tài khoản. Quyền đó cần được thiết kế tương ứng.

Các nguyên tắc thực hành:

- Giới hạn quyền quản trị theo realm, nhóm người dùng và loại thao tác cần hỗ trợ.
- Tách thao tác tiếp nhận yêu cầu khỏi quyết định nhạy cảm khi mức rủi ro cần điều đó.
- Dùng kênh liên hệ đã biết từ trước, không chỉ số điện thoại hoặc email do người gọi vừa cung cấp.
- Không dùng tên quản lý, ngày sinh, đơn vị công tác hoặc dữ liệu công khai như một bí mật mạnh.
- Có mã giao dịch, bằng chứng, người thực hiện và kết quả để kiểm toán.
- Có đường nâng cấp xử lý khi bằng chứng không đủ, thay vì tùy ý bỏ bước.

Phê duyệt của quản lý có thể là một phần bằng chứng nghiệp vụ, nhưng không tự là bằng chứng mật mã rằng người cầm thiết bị mới là chủ tài khoản. Cần nêu rõ nó đóng vai trò nào trong quyết định.

Không yêu cầu người dùng gửi mật khẩu, OTP đang dùng, QR secret hoặc private key cho hỗ trợ. Quy trình khôi phục phải xác minh quyền được thay yếu tố mà không biến hỗ trợ thành nơi thu thập bí mật dài hạn.

Đối với tài khoản đặc quyền, có thể cần phê duyệt độc lập hoặc thời gian chờ theo chính sách tổ chức. Những kiểm soát ấy phải được thực thi và lưu vết; một ghi chú “hãy cẩn thận” không tạo ra ranh giới thực tế.

## 10. Sau khôi phục phải xem cả phiên và token

Thu hồi một credential không tự có nghĩa mọi phiên đang hoạt động đã chấm dứt. Reset mật khẩu cũng không nên được hiểu theo một giả định chung là mọi access token trên mọi API lập tức bị từ chối.

Quy trình cần quyết định rõ:

| Trạng thái | Câu hỏi sau khôi phục |
|---|---|
| Credential cũ | Bị thu hồi, giữ lại hay chỉ thay một credential cụ thể? |
| Credential dự phòng | Có nghi bị lộ cùng sự cố và cần thay không? |
| Phiên SSO | Phiên nào cần kết thúc theo phạm vi? |
| Phiên ứng dụng | Client có nhận và thực hiện logout không? |
| Refresh token | Có tiếp tục xin token mới được không? |
| Offline access | Có cần xử lý riêng theo sự cố không? |
| Access token đã phát hành | API ngừng chấp nhận theo cơ chế và thời hạn nào? |
| Phiên quản trị hoặc liên kết IdP | Có đường truy cập khác còn bị ảnh hưởng không? |

Nếu sự cố là mất thiết bị không có dấu hiệu tài khoản bị dùng trái phép, phạm vi xử lý có thể khác sự cố secret đã bị lộ. Quyết định phải được ghi nhận, không mặc định một thao tác reset giải quyết mọi lớp.

Với API xác minh JWT cục bộ, token cũ có thể còn được chấp nhận đến khi hết hạn nếu không có thông tin thu hồi bổ sung. Khi yêu cầu là dừng ngay truy cập nhạy cảm, cần cơ chế thực thi phù hợp ở ứng dụng/API.

### Không tự nâng ngữ cảnh xác thực sau recovery

Một phiên tạm chỉ đủ để đăng ký lại credential không nên được gắn ACR của ngữ cảnh mạnh trước khi điều kiện tương ứng được đáp ứng. Refresh token không được biến quá trình khôi phục yếu thành một sự kiện MFA mới chỉ vì token vừa được phát hành.

Nếu dùng trạng thái như `recovery_pending`, nó cần do phía tin cậy quản lý và được backend/API kiểm tra theo kiến trúc. Đó là một lựa chọn thiết kế tích hợp, không phải cờ có tác dụng bảo vệ tự động chỉ nhờ được thêm vào hồ sơ.

## 11. Thông báo và kiểm toán giúp phát hiện phục hồi gian lận

Thông báo không thay thế kiểm tra bằng chứng, nhưng giúp chủ tài khoản phát hiện việc thay đổi trái phép.

Nên xác định những sự kiện cần thông báo theo chính sách:

- Yêu cầu khôi phục được chấp nhận.
- Credential được thêm, thay hoặc thu hồi.
- Kênh khôi phục được thay đổi.
- Mã dự phòng được cấp lại.
- Quy trình khôi phục hoàn tất hoặc bị phản đối.

NIST yêu cầu thông báo trong account recovery và mô tả việc dùng các địa chỉ thông báo đã lưu để giúp phát hiện gian lận. Khi áp dụng profile đó, cần triển khai đầy đủ các yêu cầu liên quan, không chỉ gửi một email tới nơi vừa nhận liên kết. [Account recovery notifications theo NIST](https://pages.nist.gov/800-63-4/sp800-63b.html).

Thông báo cần nêu loại sự kiện, thời điểm, cách phản đối và kênh hỗ trợ phù hợp. Không kèm lại secret OTP, mã dự phòng hoặc một liên kết quản trị có thể bị lạm dụng.

Log kiểm toán nên liên kết người yêu cầu, người xử lý, loại bằng chứng theo mã phân loại, credential bị tác động, phạm vi phiên đã xử lý và kết quả. Không lưu tài liệu hoặc dữ liệu cá nhân vượt quá nhu cầu và chính sách bảo vệ của tổ chức chỉ để làm log dễ đọc.

## 12. Kiểm thử bằng các kịch bản chiếm tài khoản giả lập

| Ca thử | Điều cần chứng minh |
|---|---|
| Chỉ biết mật khẩu nhưng mất OTP | Không tự xóa hoặc thay yếu tố ngoài chính sách |
| Chỉ kiểm soát email khôi phục | Không mặc định nhận toàn quyền thay mọi yếu tố |
| Xóa OTP trong flow Conditional | Không tạo đường đăng nhập trái yêu cầu MFA |
| Configure OTP sau reset | Phân biệt đăng ký mới với xác thực bằng credential cũ |
| Recovery code hợp lệ | Chỉ đáp ứng phạm vi được phép và được tiêu thụ đúng |
| Recovery code sai hoặc dùng lại | Bị từ chối và chịu giới hạn thử |
| Liên kết hết hạn hoặc dùng lại | Không tiếp tục cho phép thay credential |
| Thay địa chỉ khôi phục rồi reset ngay | Không vượt chính sách bảo vệ thay kênh |
| Giao dịch A dùng dữ liệu của tài khoản B | Không thay nhầm credential hoặc danh tính |
| Callback bị hủy hoặc lặp | Không đánh dấu hoàn tất giả hoặc thực hiện lại ngoài ý định |
| Bỏ dở sau khi xóa yếu tố | Không để tài khoản ở trạng thái toàn quyền nhưng thiếu bằng chứng |
| Credential cũ bị thu hồi | Không tiếp tục dùng để xác thực ngoài chính sách |
| Phiên/token cũ của bên nghi bị xâm nhập | Bị xử lý đúng phạm vi và thời hạn đã cam kết |
| Token trong trạng thái khôi phục | Không gọi được API nhạy cảm như phiên đã hoàn tất |
| Nhân viên hỗ trợ ngoài phạm vi quyền | Không reset được tài khoản không thuộc trách nhiệm |
| Thông báo bị phản đối | Có quy trình xử lý và quan sát được |

Các ca nên có tài khoản đối chứng và dữ liệu lab riêng. Ví dụ, sau khi reset OTP cho U1, xác minh U2 không bị ảnh hưởng và U1 chưa được cấp lại mức nâng cao trước khi đủ điều kiện.

Không chỉ kiểm tra màn hình “khôi phục thành công”. Gửi request trực tiếp đến tài nguyên nhạy cảm bằng các phiên và token trước, trong và sau quy trình để xác nhận ranh giới thực tế.

## 13. Một quy trình mẫu có thể đánh giá được

Giả sử người dùng mất thiết bị OTP nhưng còn mật khẩu và phương thức dự phòng đã cấp:

```text
1. Người dùng bắt đầu giao dịch khôi phục trong kênh chính thức.
2. Hệ thống xác minh các bằng chứng còn lại theo chính sách.
3. Cấp quyền tạm, ngắn hạn cho đúng việc ràng buộc credential mới.
4. Xử lý credential bị mất theo quyết định thu hồi.
5. Người dùng đăng ký và kiểm chứng credential mới.
6. Kiểm tra lại điều kiện để khôi phục quyền nhạy cảm.
7. Xử lý phiên/token theo phạm vi sự cố.
8. Gửi thông báo và hoàn tất log kiểm toán.
```

Nếu ở bước 2 không có bằng chứng đủ, quy trình chuyển sang xác minh lại hoặc hỗ trợ có kiểm soát. Nó không âm thầm đổi sang “chỉ cần mật khẩu” vì đường dự phòng không còn dùng được.

Nếu người dùng mất toàn bộ phương thức, không sao chép nguyên quy trình trên rồi bỏ bước xác minh dự phòng. Cần một quyết định dựa trên những bằng chứng khác phù hợp với mức tài khoản và lịch sử cấp danh tính.

Mức bảo đảm được duy trì khi quyền thay credential chỉ được cấp từ bằng chứng phù hợp, trạng thái khôi phục không mang quyền vượt mức và các phiên còn lại được xử lý có chủ đích. Keycloak cung cấp các công cụ quản lý danh tính, nhưng chính sách đầu cuối phải bảo vệ cả đường đăng nhập lẫn đường đưa một yếu tố mới vào tài khoản.