# Consent screen và ý nghĩa quyền người dùng đồng ý

Trong OAuth 2.0, **consent** là quyết định cho phép một client truy cập dữ liệu hoặc thực hiện hành động trong phạm vi mà authorization server (AS) quản lý. **Consent screen** là giao diện AS dùng để giải thích ứng dụng nào đang yêu cầu quyền, muốn truy cập dữ liệu gì và người dùng có thể chấp thuận hay từ chối. Trong OpenID Connect (OIDC), giao diện này có thể xuất hiện sau khi người dùng đăng nhập tại OpenID Provider (OP), nhưng đăng nhập và consent là hai quyết định khác nhau.

Người dùng có thể xác thực thành công nhưng từ chối cấp quyền cho ứng dụng. Ngược lại, AS có thể không cần hỏi lại consent nếu đã có grant hợp lệ hoặc chính sách tổ chức cho phép cấp quyền trước. Vì vậy, consent screen cần diễn đạt đúng ý nghĩa của scope, giúp người dùng đưa ra lựa chọn có hiểu biết và không khiến họ nhầm rằng chỉ cần đăng nhập là ứng dụng đã được phép truy cập mọi dữ liệu.

Trong module **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC**, consent kết nối authorization request, scope, client registration, UserInfo, access token và thu hồi quyền. Các nguyên tắc dưới đây áp dụng cho ứng dụng web, SPA, mobile và dịch vụ nói chung; không phụ thuộc Java, Spring hay Spring Security.

## 1. Consent là gì?

Consent là sự chấp thuận của người dùng đối với một yêu cầu truy cập được mô tả cụ thể. Trong OAuth 2.0, AS nhận authorization request từ client, xác định người dùng và chính sách, rồi quyết định có cần hiển thị consent hay không. Nếu cần, AS trình bày ứng dụng cùng các quyền được yêu cầu. Người dùng có thể chấp thuận, từ chối hoặc hủy quy trình.

Ví dụ: một ứng dụng quản lý lịch muốn đọc lịch cá nhân để đề xuất thời gian học. Người dùng cần biết ứng dụng nào đang yêu cầu, lịch nào sẽ được đọc, dữ liệu có được ghi hoặc chia sẻ hay không, và quyền được duy trì theo chính sách nào. Nút “Cho phép” cần thể hiện quyết định cụ thể đó.

Consent thường gắn với một hoặc nhiều yếu tố:

- Người dùng hoặc chủ thể có quyền quyết định.
- Client đã đăng ký với AS, có tên và thông tin nhà phát hành được xác minh.
- Scope hoặc quyền cụ thể mà client yêu cầu.
- Resource/audience mà quyền áp dụng, ví dụ API hồ sơ hoặc API tệp.
- Chính sách thời hạn, lưu giữ grant và điều kiện thu hồi.
- Ngữ cảnh tổ chức, tenant hoặc chính sách quản trị nếu hệ thống có quản lý tập trung.

OAuth 2.0 không quy định một mẫu giao diện consent duy nhất hoặc bắt buộc mọi authorization request đều phải hỏi người dùng. AS có thể dùng chính sách, grant cũ hoặc quy trình phê duyệt của tổ chức để quyết định. Tuy nhiên, khi hiển thị consent, nội dung phải trung thực với quyền thực tế mà AS có thể cấp.

## 2. Phân biệt đăng nhập, consent và authorization

Ba khái niệm thường xuất hiện gần nhau nhưng giải quyết những câu hỏi khác nhau:

| Khái niệm | Câu hỏi | Thành phần chính | Kết quả |
|---|---|---|---|
| Authentication | Người đang đăng nhập là ai? | OP/IdP xác minh credential, MFA hoặc phiên SSO | Kết quả xác thực; OIDC có thể phát hành ID token |
| Consent | Người dùng có đồng ý cho client yêu cầu các quyền này không? | Người dùng và AS theo chính sách | Grant/consent được ghi nhận hoặc yêu cầu bị từ chối |
| Authorization | Client/chủ thể có được thực hiện hành động trên tài nguyên cụ thể không? | AS khi cấp token và resource server khi xử lý API | Access token và quyết định cho phép/từ chối từng request |

Đăng nhập thành công không đồng nghĩa với consent. Consent được lưu cũng không có nghĩa mọi request API đều phải được chấp nhận. Resource server vẫn phải xác minh access token, scope, audience, tenant, trạng thái tài khoản và quyền trên tài nguyên cụ thể.

OIDC bổ sung lớp xác thực cho OAuth. Scope `openid` báo hiệu yêu cầu OIDC; ID token cung cấp thông tin xác thực cho client. Consent có thể được hiển thị trong cùng trải nghiệm đăng nhập, nhưng không biến ID token thành bằng chứng rằng người dùng đã đồng ý mọi quyền nghiệp vụ.

## 3. Scope thể hiện điều gì trên consent screen?

Scope là chuỗi định danh quyền mà client yêu cầu trong authorization request. Scope thường là đầu vào để AS áp dụng chính sách và xác định quyền nào có thể được cấp. Tên scope mang tính kỹ thuật, vì vậy consent screen cần chuyển chúng thành mô tả dễ hiểu về dữ liệu hoặc hành động.

Ví dụ:

| Scope kỹ thuật | Cách giải thích cho người dùng | Câu hỏi cần làm rõ |
|---|---|---|
| `openid` | Xác minh danh tính của bạn qua nhà cung cấp đăng nhập | Ứng dụng nhận ID token và định danh nào? |
| `profile` | Xem một số thông tin hồ sơ cơ bản | Những trường hồ sơ nào được trả về? |
| `email` | Xem địa chỉ email và trạng thái xác minh nếu provider cung cấp | Email có được chia sẻ hoặc dùng để liên hệ không? |
| `courses.read` | Xem danh sách khóa học bạn được phép truy cập | Chỉ đọc hay còn tải nội dung? |
| `files.read` | Đọc các tệp trong phạm vi được cấp | Tất cả tệp hay chỉ tệp bạn chọn? |
| `files.write` | Tạo hoặc cập nhật tệp trong phạm vi được cấp | Có thể sửa, xóa hay chỉ tạo mới? |
| `calendar.read` | Xem sự kiện lịch | Lịch cá nhân, lịch nhóm hay lịch tổ chức? |
| `offline_access` | Duy trì quyền truy cập khi bạn không mở ứng dụng, nếu provider hỗ trợ | Refresh token được cấp và quản lý ra sao? |

Tên scope trong bảng là ví dụ; ý nghĩa thực tế phải được định nghĩa bởi AS và API. Không được suy ra quyền từ tên có vẻ quen thuộc. Ví dụ, `files.write` có thể chỉ cho phép tạo tệp, hoặc có thể bao gồm cập nhật/xóa tùy hợp đồng. Consent phải diễn đạt đúng hành vi thực tế.

### Scope không phải danh sách dữ liệu được bảo đảm trả về

Scope thường mô tả quyền hoặc nhóm claim/dữ liệu mà client có thể yêu cầu. Việc một scope xuất hiện trong request không bảo đảm AS sẽ cấp nó, provider sẽ có dữ liệu tương ứng hoặc API sẽ chấp nhận mọi thao tác. AS có thể từ chối scope, cấp một tập con hoặc yêu cầu phê duyệt bổ sung. Resource server vẫn kiểm tra quyền cho từng tài nguyên.

Trong OIDC, scope `profile` và `email` liên quan đến nhóm claim chuẩn. UserInfo chỉ trả những claim mà provider có thể và được phép cung cấp. Nếu client yêu cầu `email` nhưng người dùng chưa có email hoặc provider không thể chia sẻ, client phải xử lý việc claim vắng mặt.

## 4. Consent screen cần trình bày những thông tin nào?

Một consent screen tốt giúp người dùng trả lời được: “Ứng dụng nào đang yêu cầu?”, “Ứng dụng muốn làm gì?”, “Dữ liệu nào bị ảnh hưởng?”, “Quyền kéo dài bao lâu?” và “Tôi có thể từ chối hoặc thu hồi ở đâu?”.

### Danh tính ứng dụng

Hiển thị tên ứng dụng, nhà phát hành/tổ chức, biểu tượng đã được xác minh và thông tin nhận diện cần thiết. Các thông tin này nên lấy từ client registration đã được quản trị, không cho client tự gửi một tên tùy ý trong mỗi authorization request rồi hiển thị như thông tin đã xác minh.

Nếu ứng dụng là bên thứ ba, cần giúp người dùng phân biệt ứng dụng đó với chính nhà cung cấp tài khoản. Không tạo giao diện khiến người dùng nghĩ họ đang cấp quyền trực tiếp cho IdP trong khi thực tế đang cấp quyền cho một client khác.

### Dữ liệu và hành động

Mô tả từng quyền bằng động từ và đối tượng cụ thể: đọc hồ sơ, xem lịch, tạo tệp, gửi thư hoặc quản lý thanh toán. Tránh chỉ hiển thị chuỗi scope kỹ thuật hoặc các nhãn mơ hồ như “Truy cập đầy đủ”. Tách quyền đọc khỏi quyền ghi, chia sẻ hoặc xóa nếu API có thể phân biệt.

### Phạm vi tài nguyên

Nêu rõ quyền áp dụng cho dữ liệu nào: hồ sơ của chính người dùng, các tệp được chọn, toàn bộ lịch, một tenant hay tài nguyên của tổ chức. Nếu quyền được giới hạn theo resource hoặc audience, giao diện cần phản ánh giới hạn đó.

### Thời hạn và duy trì truy cập

Không hứa một thời hạn mà hệ thống không bảo đảm. Nếu grant có thể được lưu lâu dài hoặc client có thể nhận refresh token, giải thích ứng dụng có thể tiếp tục truy cập khi người dùng không mở ứng dụng theo chính sách nào. Nếu access token ngắn hạn nhưng refresh token có thể duy trì quyền lâu hơn, không chỉ hiển thị thời hạn access token rồi khiến người dùng hiểu nhầm quyền sẽ tự mất ngay.

### Lựa chọn rõ ràng

Nút chấp thuận, từ chối và hủy phải dễ tìm, có ý nghĩa rõ ràng. Người dùng không nên bị buộc đồng ý với quyền không cần thiết chỉ để hoàn thành một thao tác không liên quan. Nếu một quyền là tùy chọn, nên cho phép từ chối quyền đó mà vẫn sử dụng các chức năng không phụ thuộc vào nó.

## 5. Ví dụ consent screen và cách diễn giải

Giả sử một cổng học tập muốn kết nối với tài khoản tổ chức để hiển thị hồ sơ và danh sách khóa học. Authorization request có thể yêu cầu:

```text
response_type=code
scope=openid profile email courses.read
```

Consent screen nên diễn giải như sau:

```text
Ứng dụng: Learning Planner
Nhà phát hành: Example Learning Services

Ứng dụng muốn:
  - Xác minh danh tính tài khoản tổ chức của bạn.
  - Xem tên hiển thị và một số thông tin hồ sơ cơ bản.
  - Xem địa chỉ email nếu tài khoản có và provider cho phép chia sẻ.
  - Đọc danh sách khóa học mà tài khoản của bạn được phép truy cập.

Ứng dụng không yêu cầu quyền sửa hoặc xóa khóa học.

[Từ chối] [Cho phép]
```

Đây là ví dụ nội dung, không phải giao diện bắt buộc. Câu “không yêu cầu quyền sửa hoặc xóa” chỉ nên xuất hiện nếu scope và API thực sự không cấp các hành động đó. Mô tả trên consent cần được sinh từ metadata quyền đã quản trị và mapping đã kiểm thử, không viết tùy tiện theo từng request.

### Một ví dụ quyền quá rộng

Nếu ứng dụng chỉ cần đọc danh sách khóa học nhưng yêu cầu `courses.manage`, consent screen không thể sửa vấn đề bằng cách dùng câu chữ nhẹ nhàng. Client cần giảm scope về quyền tối thiểu; AS cần từ chối quyền không phù hợp theo chính sách. Giao diện minh bạch không thay thế thiết kế quyền đúng.

## 6. Khi nào AS hiển thị consent?

Không phải mọi lần đăng nhập đều cần màn hình consent. AS quyết định dựa trên grant đã lưu, chính sách client, loại dữ liệu, rủi ro và yêu cầu tổ chức.

Các tình huống thường cần consent:

- Người dùng lần đầu cấp quyền cho một client.
- Client yêu cầu scope mới hoặc quyền rộng hơn grant hiện có.
- Client thay đổi mục đích sử dụng hoặc resource được truy cập.
- Consent cũ đã hết hiệu lực hoặc bị thu hồi.
- Chính sách yêu cầu xác nhận lại sau một khoảng thời gian hoặc khi có thay đổi nhạy cảm.
- Quyền truy cập liên quan đến dữ liệu nhạy cảm hoặc hành động có tác động lớn.

AS có thể không hiển thị consent khi:

- Người dùng đã có grant hợp lệ cho đúng client, scope và resource.
- Client là ứng dụng first-party đã được tổ chức phê duyệt trước theo chính sách rõ ràng.
- Quyền được cấp thông qua quy trình quản trị tổ chức, chẳng hạn administrator consent.
- Request không tăng quyền và provider cho phép tiếp tục dựa trên quyết định trước đó.

Việc bỏ qua consent screen phải dựa trên chính sách có thể kiểm tra và giải thích. Không nên ẩn consent chỉ để tăng tỷ lệ hoàn tất đăng nhập hoặc vì client tự khai báo là ứng dụng nội bộ.

## 7. Consent đã lưu và incremental authorization

AS có thể lưu grant để người dùng không phải chấp thuận lại cùng một quyền trong mọi phiên. Một grant nên được gắn với đúng người dùng, client, scope, resource/audience và chính sách. Nếu cùng client yêu cầu quyền mới, AS cần đánh giá phần quyền tăng thêm.

### Incremental authorization

Incremental authorization là cách yêu cầu quyền theo thời điểm chức năng thực sự cần đến. Ví dụ:

1. Người dùng đăng nhập cổng học tập; client chỉ yêu cầu `openid profile`.
2. Người dùng mở trang danh sách khóa học; client xin thêm `courses.read` nếu chưa có grant.
3. Người dùng chọn xuất tài liệu; client mới yêu cầu `files.read`.
4. Nếu người dùng từ chối `files.read`, họ vẫn có thể dùng những chức năng không cần quyền đọc tệp.

Cách tiếp cận này giảm quyền ban đầu, giúp consent screen ngắn và dễ hiểu hơn. Ứng dụng nên giải thích trước vì sao chức năng cần quyền bổ sung, chỉ yêu cầu đúng lúc và không lặp yêu cầu sau khi người dùng đã từ chối trừ khi có thay đổi thực sự.

### Phần quyền mới và quyền đã cấp

Nếu grant hiện có là `profile`, nhưng client yêu cầu thêm `email` và `courses.read`, AS có thể chỉ hiển thị hai quyền mới. Giao diện cần tránh khiến người dùng nghĩ họ đang đồng ý lại toàn bộ quyền cũ hoặc một phạm vi rộng hơn thực tế. Hệ thống cần lưu được grant cuối cùng và phần thay đổi trong quyết định mới.

## 8. Người dùng từ chối consent thì điều gì xảy ra?

Nếu người dùng chọn từ chối, AS không cấp authorization code thành công cho yêu cầu đó và có thể redirect về callback đã xác minh với lỗi như `access_denied` cùng `state`. Client phải kiểm tra state, nhận biết lỗi và không gọi token endpoint để đổi code.

Client nên:

- Giải thích chức năng nào không thể hoạt động khi thiếu quyền.
- Cho phép tiếp tục dùng các chức năng không cần quyền đã bị từ chối.
- Không tạo phiên hoặc trạng thái quyền giả định rằng consent đã thành công.
- Không lặp lại consent prompt liên tục để gây áp lực.
- Cung cấp đường dẫn đến thông tin quyền hoặc hướng dẫn quản trị nếu quyền cần administrator consent.

Nếu AS trả lỗi do `prompt=none`, chẳng hạn `consent_required`, client có thể bắt đầu request cho phép tương tác nếu người dùng đang thực hiện thao tác và chính sách cho phép. Client không được coi lỗi đó là consent thành công.

## 9. Consent, UserInfo và claim hồ sơ

UserInfo endpoint của OIDC trả claim về người dùng khi client gửi access token phù hợp. Consent screen có thể giải thích việc ứng dụng muốn đọc các claim hồ sơ nào, nhưng cần phân biệt scope được cấp với các claim thực tế được trả về.

Ví dụ, `profile` có thể cho phép client yêu cầu một số claim như `name`, `given_name`, `family_name`, `picture` hoặc `locale`; `email` liên quan đến `email` và `email_verified`. Tuy nhiên:

- Provider có thể không có một số dữ liệu.
- Người dùng có thể chưa cung cấp dữ liệu đó.
- Chính sách provider có thể giới hạn claim được chia sẻ.
- Consent hoặc scope có thể không bao gồm nhóm dữ liệu đó.
- UserInfo response có thể chỉ trả một tập claim nhỏ hơn client mong đợi.

Client phải xử lý claim vắng mặt và kiểm tra `sub` trong UserInfo khớp với `sub` của ID token đã xác minh. Không nên diễn giải consent cho `profile` thành việc người dùng đã đồng ý chia sẻ mọi dữ liệu cá nhân có thể tồn tại trong hệ thống IdP.

## 10. Consent của người dùng và administrator consent

Trong hệ thống tổ chức, một số scope có thể ảnh hưởng đến dữ liệu của nhiều người hoặc tài nguyên toàn tenant. Người dùng cuối có thể không có thẩm quyền cấp những quyền đó. AS có thể yêu cầu administrator consent hoặc một quy trình phê duyệt nội bộ.

| Loại quyết định | Ai quyết định? | Ví dụ | Hệ quả |
|---|---|---|---|
| User consent | Người dùng đang đăng nhập | Cho ứng dụng xem hồ sơ cá nhân | Grant gắn với người dùng và client |
| Administrator consent | Quản trị viên được ủy quyền | Cho ứng dụng đọc danh bạ tổ chức | Grant theo tenant/chính sách tổ chức |
| Pre-approval / first-party policy | Tổ chức hoặc chủ sở hữu AS theo chính sách | Ứng dụng nội bộ đã được kiểm duyệt | AS có thể bỏ qua prompt tương tác trong phạm vi cho phép |
| Policy denial | AS hoặc quản trị viên theo chính sách | Client không được phép yêu cầu quyền quản lý dữ liệu nhạy cảm | Không cấp scope dù người dùng muốn đồng ý |

Không được giả định mọi người dùng có quyền cấp mọi scope. Consent không vượt qua chính sách bảo mật, quyền quản trị hoặc giới hạn của resource server.

## 11. Ghi nhận và quản lý consent grant

AS cần lưu thông tin đủ để áp dụng quyết định đã đưa ra, xử lý yêu cầu tiếp theo và hỗ trợ thu hồi. Cấu trúc thực tế phụ thuộc provider, nhưng một bản ghi consent có thể cần:

| Trường dữ liệu | Mục đích |
|---|---|
| Subject/user ID | Xác định người dùng hoặc chủ thể đã cấp grant |
| Client ID | Xác định ứng dụng nhận quyền |
| Issuer/tenant context | Xác định miền danh tính và tổ chức áp dụng |
| Scope được cấp | Lưu quyền thực tế, không chỉ scope client từng yêu cầu |
| Resource/audience | Giới hạn API/tài nguyên mà grant áp dụng |
| Decision | Chấp thuận, từ chối, administrator approval hoặc policy denial |
| Timestamp | Thời điểm quyết định và lần cập nhật gần nhất |
| Expiry/policy version | Thời hạn hoặc phiên bản chính sách áp dụng nếu có |
| Grant ID | Định danh để tra cứu, thu hồi và audit |
| Actor/context | Người dùng, quản trị viên hoặc quy trình tự động đã đưa ra quyết định |

Không phải mọi hệ thống đều lưu một bản ghi từ chối lâu dài; việc lưu phải tuân theo mục đích, chính sách riêng tư và yêu cầu kiểm toán. Nếu lưu, dữ liệu phải được bảo vệ và không dùng để theo dõi người dùng ngoài mục đích đã thông báo.

### Lưu scope được cấp, không chỉ scope được yêu cầu

AS có thể cấp ít quyền hơn client yêu cầu. Token response có thể trả `scope` thực tế được cấp, đặc biệt khi tập scope khác với request. Client phải dùng tập quyền thực tế và xử lý chức năng không được cấp. Không suy luận rằng mọi scope trong authorization request đều đã được chấp thuận.

## 12. Thu hồi consent và tác động đến token

Người dùng hoặc quản trị viên có thể thu hồi grant khi không còn muốn ứng dụng truy cập dữ liệu. AS cần xác định grant liên quan, ngừng cấp quyền mới theo chính sách và thu hồi refresh token/token family liên quan nếu có. Hệ thống cũng cần xem xét access token đã phát hành.

Thu hồi consent không luôn làm mọi access token mất hiệu lực ngay lập tức. Nếu access token là JWT tự chứa và API chỉ xác minh chữ ký cùng thời hạn, API có thể tiếp tục chấp nhận token đến `exp`. Các cách xử lý gồm:

- Access token có thời hạn ngắn để giảm cửa sổ sử dụng sau thu hồi.
- Opaque token với introspection để resource server hỏi trạng thái tại AS.
- Denylist hoặc trạng thái thu hồi theo token/session/grant nếu kiến trúc hỗ trợ.
- Version hoặc trạng thái grant được resource server kiểm tra khi cần hiệu lực gần tức thời.
- Thu hồi refresh token để ngăn cấp access token mới.

Logout ứng dụng, logout IdP, thu hồi refresh token và thu hồi consent là các hành động liên quan nhưng không đồng nghĩa. Giao diện quản lý quyền cần giải thích hành động nào sẽ chấm dứt và quyền nào có thể còn hiệu lực đến khi token hết hạn.

## 13. Thiết kế consent screen tránh lừa dối và consent fatigue

Consent fatigue xảy ra khi người dùng liên tục nhìn thấy các yêu cầu quyền giống nhau và có xu hướng chấp thuận mà không đọc. Consent screen quá dài, mơ hồ hoặc xuất hiện sai thời điểm làm giảm khả năng đưa ra quyết định có hiểu biết.

Các nguyên tắc thiết kế:

- Yêu cầu scope tối thiểu, theo từng chức năng.
- Hiển thị prompt khi có quyền mới hoặc thay đổi đáng kể, không hỏi lại vô ích.
- Dùng ngôn ngữ dễ hiểu, mô tả hành động cụ thể thay vì thuật ngữ giao thức.
- Tách quyền đọc, ghi, xóa và quản trị khi có thể.
- Nêu rõ dữ liệu/tài nguyên và phạm vi tenant.
- Làm nút từ chối/hủy dễ tìm như nút chấp thuận.
- Không dùng màu sắc, bố cục hoặc thông điệp gây áp lực để ép người dùng đồng ý.
- Không gộp quyền tùy chọn vào một nút duy nhất nếu có thể cho phép lựa chọn riêng.
- Cung cấp nơi xem lại ứng dụng đã được cấp quyền và cách thu hồi.
- Cập nhật nội dung khi scope hoặc hành vi API thay đổi.

### Dark patterns cần tránh

- Nút “Cho phép” nổi bật còn nút “Từ chối” bị ẩn hoặc đặt ở vị trí khó tìm.
- Dùng câu gây sợ hãi như “Từ chối sẽ làm mất tài khoản” khi điều đó không đúng.
- Gọi quyền rộng là “cần thiết để đăng nhập” dù ứng dụng chỉ cần quyền đó cho một tính năng phụ.
- Đặt sẵn lựa chọn đồng ý với quyền tùy chọn.
- Yêu cầu người dùng chấp thuận lại liên tục sau khi họ đã từ chối mà không có lý do mới.
- Dùng tên/biểu tượng giống IdP để làm người dùng nhầm bên nhận quyền.

## 14. Consent và quyền riêng tư

Consent trong OAuth là một phần của quyết định cấp quyền trong giao thức. Nó không tự động thay thế cơ sở pháp lý, nghĩa vụ thông báo hoặc các yêu cầu bảo vệ dữ liệu áp dụng cho tổ chức. Một nút “Cho phép” trong consent screen không mặc nhiên chứng minh mọi hoạt động xử lý dữ liệu sau đó đều hợp lệ.

Thiết kế cần:

- Nêu mục đích sử dụng dữ liệu và chỉ yêu cầu dữ liệu cần thiết.
- Không chia sẻ claim cho bên thứ ba ngoài phạm vi đã thông báo.
- Đặt thời hạn lưu dữ liệu và quy trình xóa khi hết mục đích.
- Phân biệt dữ liệu xác thực, dữ liệu hồ sơ và dữ liệu nghiệp vụ.
- Hạn chế dữ liệu cá nhân trong token vì token có thể đi qua nhiều thành phần và được lưu trên thiết bị.
- Có cơ chế cập nhật thông tin, thu hồi quyền và xử lý yêu cầu của chủ thể dữ liệu theo chính sách áp dụng.
- Bảo vệ log và audit record; không ghi token hoặc thông tin nhạy cảm không cần thiết.

Nếu ứng dụng cần một dữ liệu nhạy cảm, hãy giải thích rõ vì sao cần, dùng ở chức năng nào, ai nhận và thời gian lưu dự kiến. Không dùng consent screen để che giấu một mục đích xử lý rộng hơn.

## 15. Bảo vệ luồng consent trong OAuth/OIDC

Consent screen là mục tiêu có giá trị vì nó ảnh hưởng đến quyền client có thể nhận. Cần bảo vệ cả authorization flow và giao diện.

### Bảo vệ giao thức

- Kiểm tra `client_id`, redirect URI, response type, scope và resource theo client registration.
- Dùng Authorization Code Flow với PKCE cho public client; bảo vệ code và verifier.
- Client tạo `state` ngẫu nhiên và kiểm tra callback để chống CSRF/login CSRF.
- Với OIDC, dùng `nonce` và xác minh ID token đầy đủ.
- Chỉ redirect đến URI đã đăng ký chính xác; tránh open redirect.
- Không đưa access token, refresh token hoặc client secret vào URL.
- Gắn consent grant với đúng subject, client, issuer/tenant, scope và resource.
- Không cho client tăng quyền chỉ bằng cách thay đổi mô tả hoặc tham số ngoài hợp đồng.

### Bảo vệ giao diện

- Hiển thị danh tính ứng dụng từ client registration đã xác minh.
- Bảo vệ trang đăng nhập/consent khỏi clickjacking bằng chính sách phù hợp.
- Dùng HTTPS và cookie phiên có thuộc tính bảo mật phù hợp.
- Hạn chế script bên thứ ba trên trang đăng nhập và consent.
- Không đưa dữ liệu token, code hoặc credential vào analytics.
- Ghi audit quyết định consent và thay đổi grant với quyền truy cập giới hạn.

## 16. Ví dụ luồng consent từ đầu đến cuối

Một ứng dụng lịch học muốn đọc danh sách khóa học và hồ sơ cơ bản từ tài khoản tổ chức.

1. Client đăng ký với AS và khai báo redirect URI, thông tin ứng dụng cùng scope được phép yêu cầu.
2. Người dùng chọn đăng nhập; client tạo `state`, `nonce`, PKCE verifier/challenge rồi chuyển trình duyệt đến authorization endpoint.
3. AS xác minh client, redirect URI, scope và chính sách.
4. AS xác thực người dùng bằng mật khẩu, passkey, MFA hoặc phiên SSO theo chính sách.
5. AS kiểm tra grant đã lưu. Nếu chưa có consent cho `courses.read`, AS hiển thị consent screen với tên ứng dụng và mô tả quyền.
6. Người dùng chấp thuận hoặc từ chối. AS ghi nhận quyết định theo chính sách.
7. Nếu được chấp thuận, AS cấp authorization code. Nếu bị từ chối, AS trả lỗi phù hợp về callback đã xác minh.
8. Client kiểm tra `state`, đổi code cùng PKCE verifier tại token endpoint và nhận token response.
9. Client xác minh ID token; access token được dùng cho API có audience phù hợp.
10. Resource server xác minh access token và kiểm tra scope cùng quyền trên từng khóa học.
11. Khi người dùng thu hồi quyền, AS ngừng cấp token mới theo grant và áp dụng cơ chế thu hồi token/phiên đã phát hành.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Client
    participant AS as Authorization Server / OP
    participant API as Resource Server
    C->>AS: Authorization request: client, redirect, scope, state, PKCE, nonce
    AS->>AS: Kiểm tra client và chính sách
    AS->>U: Đăng nhập nếu cần
    U->>AS: Xác thực
    AS->>AS: Kiểm tra grant/consent hiện có
    opt Cần consent mới hoặc quyền bổ sung
        AS->>U: Consent screen mô tả ứng dụng và quyền
        U->>AS: Chấp thuận hoặc từ chối
    end
    alt Được chấp thuận và policy cho phép
        AS-->>C: Redirect callback với code + state
        C->>AS: Đổi code + code_verifier
        AS-->>C: ID token + access token (+ refresh token nếu cấp)
        C->>C: Xác minh ID token và tạo phiên
        C->>API: Gọi API bằng access token
        API->>API: Xác minh token và quyền tài nguyên
        API-->>C: Kết quả
    else Bị từ chối
        AS-->>C: Redirect callback với access_denied + state
        C->>C: Kiểm tra state, hiển thị chức năng không được cấp
    end
```

## 17. Các lỗi thường gặp khi thiết kế consent

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi đăng nhập là consent | Ứng dụng có thể dùng dữ liệu ngoài ý định người dùng | Tách authentication khỏi consent và authorization |
| Hiển thị scope kỹ thuật mà không giải thích | Người dùng không hiểu quyền đang cấp | Mapping scope sang hành động/dữ liệu cụ thể |
| Yêu cầu scope quá rộng | Tăng tác động khi token bị lộ và làm người dùng khó đánh giá | Least privilege và incremental authorization |
| Cho rằng mọi scope được request đều được cấp | Client thực hiện chức năng không có quyền | Dùng scope thực tế trong token response và xử lý quyền thiếu |
| Bỏ qua consent không theo chính sách | Người dùng không biết ứng dụng được cấp quyền | Chỉ skip theo grant/pre-approval hợp lệ |
| Consent cũ không gắn đúng client/tenant/resource | Quyền có thể bị dùng nhầm giữa ứng dụng hoặc tổ chức | Ràng buộc grant với subject, client, issuer, tenant và resource |
| Nút từ chối bị ẩn hoặc gây áp lực | Người dùng không có lựa chọn thực chất | Thiết kế lựa chọn cân bằng, rõ ràng |
| Lặp prompt sau khi người dùng từ chối | Consent fatigue và hành vi ép buộc | Tôn trọng quyết định; chỉ hỏi lại khi có thay đổi hợp lý |
| Không hỗ trợ thu hồi | Người dùng khó kiểm soát quyền đã cấp | Cung cấp trang quản lý grant và quy trình revoke |
| Nói thu hồi consent làm mọi token mất hiệu lực ngay | Tạo kỳ vọng sai về hiệu lực token đang tồn tại | Giải thích TTL, introspection/denylist và giới hạn thực tế |
| Dùng consent như bằng chứng tuân thủ duy nhất | Bỏ sót nghĩa vụ riêng tư/pháp lý khác | Tách consent OAuth khỏi cơ sở xử lý dữ liệu và thông báo riêng tư |

## 18. Danh sách kiểm tra consent screen

- Tên, nhà phát hành và biểu tượng client có được lấy từ registration đã xác minh không?
- Người dùng có hiểu ứng dụng nào đang nhận quyền không?
- Mỗi scope có mô tả dữ liệu/hành động bằng ngôn ngữ rõ ràng không?
- Quyền đọc, ghi, xóa, chia sẻ và quản trị có được phân biệt không?
- Phạm vi resource, tenant và dữ liệu có được mô tả đúng không?
- Nội dung có phản ánh chính xác quyền AS có thể cấp và API thực sự thực thi không?
- Quyền tùy chọn có thể được từ chối độc lập không?
- Nút chấp thuận, từ chối và hủy có dễ tìm và không gây áp lực không?
- Chính sách skip consent có dựa trên grant/pre-approval được quản lý không?
- Incremental authorization có được dùng để yêu cầu quyền đúng thời điểm không?
- Grant có gắn với đúng subject, client, issuer/tenant, scope và resource không?
- Có nơi xem lại và thu hồi quyền đã cấp không?
- Client có xử lý `access_denied`, `consent_required` và scope được cấp một phần không?
- Access token/refresh token sau thu hồi có được xử lý theo cơ chế thực tế của hệ thống không?
- Nội dung và dữ liệu consent có được audit, bảo vệ và lưu giữ theo chính sách không?
- Consent OAuth có được phân biệt với thông báo riêng tư và nghĩa vụ pháp lý khác không?

## 19. Tài liệu chuẩn nên tham khảo

- **OAuth 2.0 – RFC 6749:** authorization request, scope, resource owner authorization và access token.
- **OpenID Connect Core 1.0:** scope `openid`, profile/email claims, UserInfo và authentication request.
- **OAuth 2.0 Security Best Current Practice – RFC 9700:** khuyến nghị bảo vệ authorization flow, client và token.
- **OAuth 2.0 Token Revocation – RFC 7009:** thu hồi token tại authorization server.
- **OAuth 2.0 Token Introspection – RFC 7662:** kiểm tra trạng thái token tại authorization server.

Consent screen là nơi chuyển một yêu cầu quyền kỹ thuật thành quyết định mà người dùng có thể hiểu. Khi client yêu cầu quyền tối thiểu, AS xác định đúng grant, giao diện giải thích rõ dữ liệu và hành động, đồng thời người dùng có thể từ chối hoặc thu hồi, OAuth/OIDC sẽ hỗ trợ trao quyền minh bạch hơn. Quyết định consent vẫn phải đi cùng xác minh token và kiểm tra quyền tại resource server cho từng request.
