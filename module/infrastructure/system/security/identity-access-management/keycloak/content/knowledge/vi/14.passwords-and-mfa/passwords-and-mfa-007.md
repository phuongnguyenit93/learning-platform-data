# Đăng ký, thay thế và xóa phương thức xác thực

Một hệ thống MFA chỉ đáng tin khi toàn bộ vòng đời phương thức xác thực được bảo vệ. Nếu người chiếm được một phiên cũ có thể tự thêm khóa của họ hoặc xóa yếu tố thứ hai, một màn hình đăng nhập mạnh chưa đủ bảo vệ tài khoản.

Trong Keycloak, cần quản lý đồng thời loại credential được phép, cách gắn credential với người dùng, flow sử dụng chúng và những phiên đã được tạo. Bài này xây dựng quy trình đăng ký, thay thế và xóa phương thức xác thực ở cấp hệ thống, không phụ thuộc ngôn ngữ hay framework của ứng dụng.

## 1. Phương thức, credential và thiết bị không phải một đối tượng

| Đối tượng | Ví dụ | Ý nghĩa khi thay đổi |
|---|---|---|
| Phương thức xác thực | Mật khẩu, OTP, WebAuthn | Cách hệ thống xác minh bằng chứng |
| Credential của người dùng | Một cấu hình OTP hoặc một credential WebAuthn đã đăng ký | Bản gắn cụ thể với tài khoản |
| Authenticator/thiết bị | Điện thoại, khóa bảo mật, nền tảng passkey | Nơi tạo hoặc sử dụng bằng chứng |
| Policy và flow | Quy tắc cho phép, yêu cầu và lựa chọn phương thức | Quyết định credential có thể được dùng lúc nào |
| Phiên và token | SSO, session ứng dụng, refresh token | Trạng thái truy cập đã tạo từ lần xác thực trước |

Một người có thể có nhiều credential cùng loại. Một điện thoại có thể chứa nhiều credential cho các tài khoản hoặc dịch vụ khác nhau. Passkey đồng bộ cũng có thể xuất hiện trên nhiều thiết bị trong khi phía RP vẫn xem là cùng một credential.

Do đó, “xóa điện thoại cũ” cần được chuyển thành thao tác chính xác: xóa credential nào của user nào, ở realm nào, và có cần xử lý phiên hay thông tin phía thiết bị không?

Đổi nhãn hoặc thứ tự ưu tiên của credential không có cùng ý nghĩa với thu hồi nó. Tên hiển thị chỉ giúp con người nhận diện, không phải bằng chứng mật mã về một thiết bị vật lý.

## 2. Vòng đời vận hành cần theo dõi

Có thể dùng mô hình sau để thiết kế quy trình:

```mermaid
flowchart LR
    A[Yêu cầu đăng ký] --> B[Xác minh người yêu cầu]
    B --> C[Tạo và chứng minh credential mới]
    C --> D[Kiểm tra có thể sử dụng]
    D --> E[Hoạt động]
    E --> F[Thay thế có kế hoạch]
    F --> C
    E --> G[Báo mất hoặc nghi bị chiếm]
    G --> H[Vô hiệu hóa theo quy trình sự cố]
    E --> I[Xóa theo yêu cầu hợp lệ]
```

Đây là mô hình vận hành, không phải danh sách trạng thái database mặc định của Keycloak. Điều quan trọng là có bằng chứng cho bước chuyển: ai yêu cầu, được xác minh thế nào, credential nào được tạo hoặc xóa và kết quả sau thay đổi.

NIST coi binding, mất cắp, thay thế và thu hồi là các sự kiện trong vòng đời authenticator; một credential được gắn với tài khoản là một quyền xác thực cần được quản lý và kiểm toán. Xem [Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 3. Ba đường thao tác trong Keycloak

| Đường thao tác | Đối tượng sử dụng | Trách nhiệm cần kiểm soát |
|---|---|---|
| Account Console | Người dùng quản lý tài khoản của mình | Phiên, tái xác thực, phương thức còn lại và trải nghiệm xác nhận |
| Required Actions | Realm hoặc quản trị viên yêu cầu người dùng thực hiện | Đối tượng áp dụng, chính sách đăng ký và điều kiện hoàn tất |
| Admin Console/Admin REST API | Quản trị hoặc quy trình hỗ trợ | Quyền quản trị, xác minh yêu cầu, chọn đúng user/credential và kiểm toán |

Account Console cung cấp khu vực quản lý cách đăng nhập; các mục hiển thị phụ thuộc cấu hình realm và loại credential. Required action như Configure OTP hoặc các action đăng ký WebAuthn là đường yêu cầu enrollment. Xem [Account Console và required actions của Keycloak](https://www.keycloak.org/docs/latest/server_admin/).

Không coi quyền truy cập ứng dụng thông thường là quyền quản trị credential của mọi user. Đặc biệt, không đưa token quản trị Keycloak xuống browser để một trang ứng dụng tự gọi API xóa credential.

Nếu ứng dụng muốn đưa người dùng đến một hành động trên Keycloak, sử dụng cơ chế được hỗ trợ và giữ trách nhiệm xác minh tại Keycloak. Không thu thập OTP seed hoặc khóa riêng về ứng dụng chỉ để tự dựng một giao diện quản lý tương tự.

## 4. Xác minh người yêu cầu trước khi thay đổi

Đăng ký thêm một phương thức là trao thêm quyền đăng nhập trong tương lai. Xóa một phương thức có thể làm tài khoản yếu đi hoặc bị khóa. Cả hai đều cần mức xác minh phù hợp, không chỉ một cookie chưa hết hạn.

Một chính sách nên nêu rõ:

```text
Thêm phương thức vào tài khoản đang có MFA:
  phải chứng minh quyền kiểm soát bằng yếu tố hiện có phù hợp

Đổi phương thức khi vẫn giữ phương thức cũ:
  xác minh đủ mới, thêm mới, kiểm tra, rồi thu hồi cũ

Mất toàn bộ phương thức cần thiết:
  đi qua recovery đã được thiết kế riêng

Yêu cầu từ quản trị viên:
  kiểm tra quyền của quản trị viên và căn cứ xác minh người dùng
```

Keycloak có cấu hình độ mới xác thực cho required action/AIA; khi có step-up phù hợp, thêm hoặc xóa credential có thể yêu cầu mức xác thực tương ứng với credential hiện có. Cần kiểm tra trên flow và phiên bản đang triển khai. Xem [Re-authentication during AIA](https://www.keycloak.org/docs/latest/server_admin/).

Không suy ra “vừa mở trang bảo mật” là “vừa tái xác thực mạnh”. Phiên SSO có thể được dùng lại. Ngược lại, yêu cầu tái xác thực cần được thiết kế sao cho người đã mất yếu tố có đường recovery rõ ràng, thay vì hỗ trợ viên tùy tiện tắt bảo vệ.

## 5. Đăng ký phương thức mới

### Chuẩn bị trước enrollment

Trước khi yêu cầu user đăng ký, xác nhận:

1. Loại phương thức được realm hỗ trợ và policy phù hợp đã được đặt.
2. Required action hoặc đường Account Console tương ứng được bật.
3. Có một flow thực sự sử dụng credential sau khi đăng ký.
4. Có quy tắc cho user mới, user hiện có và tài khoản qua IdP.
5. Có phương án khi người dùng hủy hoặc thiết bị không tương thích.

Việc cho phép đăng ký không tự làm MFA bắt buộc. Nếu flow chỉ yêu cầu yếu tố thứ hai khi user đã cấu hình, người chưa đăng ký có thể vẫn đăng nhập được. Ngược lại, bật một yêu cầu bắt buộc mà chưa chuẩn bị enrollment/recovery có thể làm người dùng bị khóa ngoài.

### Xác nhận quyền sử dụng credential mới

| Loại credential | Bằng chứng enrollment cần quan sát |
|---|---|
| Mật khẩu | Server chấp nhận giá trị theo password policy và cập nhật đúng user |
| OTP | Quy trình thiết lập xác nhận người dùng có thể tạo mã hợp lệ từ cấu hình mới |
| WebAuthn | Ceremony đăng ký được xác minh, credential gắn đúng tài khoản và đáp ứng policy |
| Recovery code nếu triển khai | Người dùng có cách lưu an toàn và hệ thống quản lý vòng đời theo chính sách |

Không coi việc hiển thị QR code là đã đăng ký OTP thành công. Không coi việc mở hộp thoại passkey là đã tạo credential.

Đối với OTP, QR code thường chứa thông tin bí mật có thể tạo mã. Không đưa QR, seed hoặc ảnh chụp của nó vào log hay ticket hỗ trợ. Đối với WebAuthn, sử dụng ceremony của browser/authenticator; ứng dụng không cần yêu cầu người dùng xuất khóa riêng.

### Kiểm tra sau đăng ký

Sau khi thành công, đọc lại danh sách credential qua giao diện phù hợp và thử một lần xác thực thực sự bằng phương thức mới trong bối cảnh kiểm soát. Giữ thông tin đối chiếu như loại, nhãn, thời điểm và định danh credential, nhưng không lưu bí mật vào biên bản.

NIST khuyến nghị người dùng có phương án xác thực dự phòng và xác nhận khả năng sử dụng authenticator mới. Thông báo độc lập về việc thêm phương thức cũng giúp phát hiện binding trái phép. Xem [Binding an Additional Authenticator](https://pages.nist.gov/800-63-4/sp800-63b/events/#binding-an-additional-authenticator).

## 6. Thay thế có kế hoạch: thêm mới, kiểm tra rồi bỏ cũ

Ví dụ người dùng chuyển sang điện thoại mới trong khi điện thoại cũ vẫn ở trong quyền kiểm soát:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant K as Keycloak
    participant N as Authenticator mới
    U->>K: Yêu cầu thêm/thay phương thức
    K->>U: Xác minh bằng phương thức hiện có theo chính sách
    U->>K: Hoàn thành xác minh
    K->>N: Thực hiện đăng ký credential mới
    N-->>K: Bằng chứng đăng ký hợp lệ
    U->>K: Thử đăng nhập bằng credential mới
    K-->>U: Xác nhận đáp ứng flow mục tiêu
    U->>K: Chọn đúng credential cũ để xóa
    K->>K: Xóa và ghi nhận thay đổi
```

Trình tự này giúp tránh xóa phương thức đang dùng được trước khi biết phương thức thay thế hoạt động. Đây là quy trình vận hành minh họa; khả năng thêm song song và các thao tác cụ thể phải phù hợp loại credential và bản Keycloak.

### Thay OTP không chỉ là sao chép ứng dụng

Nếu sao chép cùng seed sang điện thoại mới, điện thoại cũ vẫn có thể tạo mã từ seed đó. Đây không phải thu hồi quyền của thiết bị cũ.

Khi mục tiêu là loại bỏ khả năng xác thực từ cấu hình cũ, cần một credential/secret mới và xử lý credential cũ tại server. Xác minh chính xác hành vi của quy trình thiết lập đang dùng, thay vì suy ra “đã cài app mới” là “đã thay OTP”.

### Passkey đồng bộ không nhất thiết tạo credential mới

Một passkey có thể xuất hiện trên máy mới thông qua provider đồng bộ. Điều đó có thể là cùng credential được sử dụng ở endpoint khác, không phải một bản ghi đăng ký độc lập trong Keycloak.

Vì vậy, trước khi xóa một credential với nhãn thiết bị cũ, cần hiểu liệu các thiết bị khác có đang dùng cùng credential đó hay không. Nhãn do người dùng đặt không đủ để xác định ranh giới đồng bộ.

### Mật khẩu có cách thay thế khác

Đổi mật khẩu local không giống giữ hai khóa WebAuthn song song. Quy trình thay thế cần dùng password policy và xác minh phù hợp; không tự triển khai một khoảng thời gian chấp nhận cả mật khẩu cũ lẫn mới nếu hệ thống không có yêu cầu và cơ chế hỗ trợ rõ ràng.

## 7. Mất hoặc nghi bị chiếm: ưu tiên vô hiệu hóa và recovery

Quy trình thay thế có kế hoạch không nên được dùng nguyên vẹn cho credential đã nghi bị chiếm. Không giữ một credential nguy hiểm hoạt động chỉ để chờ người dùng rảnh đăng ký phương thức mới.

Một quy trình sự cố có thể gồm:

```text
Tiếp nhận và xác minh báo cáo
→ xác định credential/đối tượng bị ảnh hưởng
→ vô hiệu hóa theo mức độ khẩn cấp
→ xử lý phiên và token liên quan
→ recovery nếu cần
→ đăng ký và kiểm tra phương thức mới
→ thông báo và kiểm toán
```

Đây là quyết định cần được chuẩn bị trong chính sách vận hành. Tổ chức cần quy định thời hạn xử lý, người có quyền thực hiện và cách đánh giá yêu cầu giả mạo.

Nếu người dùng không còn đủ phương thức để xác thực, dùng quy trình recovery đã phê duyệt. Không lấy thông tin công khai như tên, phòng ban hoặc ngày sinh làm bằng chứng duy nhất để hỗ trợ viên tự bỏ MFA.

Một mã recovery hoặc phương thức dự phòng cũng có vòng đời riêng. Nếu đã sử dụng hoặc nghi bị lộ, phải xử lý theo cơ chế tương ứng; không biến nó thành một mật khẩu phụ dùng mãi.

## 8. Xóa đúng credential và giữ đúng chính sách

Trước khi xóa, xác nhận tối thiểu:

| Nội dung | Vì sao cần? |
|---|---|
| Realm và user ID | Tránh thao tác nhầm tài khoản, đặc biệt trong môi trường nhiều tenant |
| Loại credential | Phân biệt OTP, WebAuthn hai yếu tố và passwordless |
| Credential ID | Xác định bản ghi cụ thể thay vì vị trí trên danh sách |
| Nhãn và thời điểm | Giúp người dùng đối chiếu nhưng không thay định danh chính |
| Phương thức còn lại | Biết người dùng có thể đăng nhập và đáp ứng policy sau thao tác không |
| Mục tiêu xóa | Bỏ thiết bị cũ, xử lý mất cắp hay chuyển đổi chính sách? |

Không xóa theo “credential đầu tiên” hoặc một nhãn không duy nhất. Thứ tự hiển thị có thể thay đổi và một user có thể đặt cùng nhãn cho nhiều credential.

### Xóa yếu tố cuối có hai kiểu hậu quả

Nếu MFA là bắt buộc và không có recovery phù hợp, tài khoản có thể không đăng nhập được. Nếu flow chỉ áp dụng MFA khi user đã cấu hình, xóa credential cuối có thể khiến bước MFA bị bỏ qua.

Hai kết quả đều cần được đánh giá trước. Không mặc định giao diện tự bảo đảm mọi chính sách nghiệp vụ của hệ thống. Kiểm thử quy tắc xóa cuối, đường enrollment lại và việc user có thể tự hạ bảo đảm hay không.

Nếu mục tiêu là chuyển hẳn sang một phương thức khác, kiểm tra mọi flow/client còn chấp nhận loại cũ. Xóa một credential cụ thể không tương đương vô hiệu hóa phương thức đó cho toàn realm.

## 9. AIA: đưa người dùng đến hành động, không tự chứng minh đã hoàn tất

Application Initiated Actions cho phép client OIDC yêu cầu hành động ở Keycloak qua tham số `kc_action`. Ví dụ, `UPDATE_PASSWORD` yêu cầu cập nhật mật khẩu và `CONFIGURE_TOTP` yêu cầu thiết lập OTP. Đây là cơ chế riêng của Keycloak, không phải khả năng chung của OIDC hoặc SAML. Xem [Application initiated actions](https://www.keycloak.org/docs/latest/server_admin/).

Ví dụ tham số mang tính minh họa:

```text
kc_action=CONFIGURE_TOTP
```

Nó phải được đưa vào một yêu cầu đăng nhập OIDC hợp lệ, với client, redirect URI, state và các bảo vệ của luồng tương ứng. Không chỉ ghép một URL tùy ý rồi bỏ qua việc liên kết kết quả với giao dịch đang làm.

Một user có thể hủy hành động hoặc yêu cầu đã bị thay đổi. Việc browser quay về ứng dụng chưa chứng minh OTP đã được đăng ký. Trạng thái callback cũng cần được xử lý trong ngữ cảnh hợp lệ; không dùng riêng một query string để cấp quyền nhạy cảm.

Nếu chính sách đòi user có và sử dụng MFA, cần kiểm tra kết quả bảo đảm xác thực thích hợp, đồng thời phân biệt nó với trạng thái “có một credential đã đăng ký”. Một người có credential không có nghĩa mọi lần login đều đã dùng nó.

Với thao tác xóa credential, Keycloak hỗ trợ một action có tham số định danh credential; dùng Account Console thường giúp tránh việc ứng dụng tự viết lại quy trình quản lý credential. Không gán một action xóa không có đối tượng cụ thể cho toàn bộ user như một required action thông thường.

## 10. Quản trị và tự động hóa: tách khỏi quyền của người dùng cuối

Admin REST API có các thao tác đọc danh sách và xóa một credential cụ thể:

```http
GET /admin/realms/{realm}/users/{user-id}/credentials
DELETE /admin/realms/{realm}/users/{user-id}/credentials/{credentialId}
```

Đây là mô tả endpoint để hiểu phạm vi, không phải lệnh cần chạy trên hệ thống thật. Xem [User credentials trong Keycloak Admin REST API](https://www.keycloak.org/docs-api/latest/rest-api/index.html).

Endpoint xóa credential khác endpoint xóa user. Cũng có thao tác quản lý nhãn, thứ tự hoặc loại credential, nhưng mỗi thao tác có phạm vi khác nhau. Không thay một hành động xóa một khóa bị mất bằng việc vô hiệu hóa toàn bộ loại credential khi chưa có ý định đó.

Một quy trình quản trị cần:

1. Xác định user bằng ID trong đúng realm, không chỉ email hiển thị.
2. Đọc trạng thái và chọn credential mục tiêu theo bằng chứng.
3. Kiểm tra quyền quản trị và căn cứ xử lý yêu cầu.
4. Thực hiện hành động đúng phạm vi.
5. Đọc lại trạng thái, kiểm tra hiệu lực và ghi kết quả.

Không tự động xóa hàng loạt chỉ vì một báo cáo có các dòng trùng email. Nếu dữ liệu nguồn thiếu ID hoặc phạm vi tenant, cần giải quyết định danh trước hành động.

Token quản trị phải nằm trong thành phần được bảo vệ và có quyền phù hợp. Thay đổi từ ứng dụng công khai không nên được chuyển thành một API quản trị toàn quyền chỉ vì user có thể đăng nhập vào ứng dụng đó.

## 11. Credential, phiên và token phải được xử lý riêng

| Hành động | Không được tự suy ra |
|---|---|
| Xóa OTP/WebAuthn credential | Mọi phiên SSO và session ứng dụng đã mất |
| Đổi mật khẩu | Mọi access token hiện có lập tức bị API từ chối |
| Logout browser | Credential hoặc passkey đã bị xóa |
| Xóa bản ghi credential tại Keycloak | Mọi bản sao secret/credential trên thiết bị hoặc provider đã bị xóa |
| Xóa seed khỏi điện thoại | Server đã thu hồi credential và các bản sao khác |
| Thay một phương thức login | Offline access đã bị thu hồi |

Ví dụ, một API có thể kiểm tra JWT cục bộ đến khi token hết hạn. Người dùng xóa khóa bị mất tại Keycloak nhưng phiên ứng dụng đã được tạo từ trước vẫn cần cơ chế xử lý riêng theo yêu cầu nghiệp vụ.

Khi thao tác vì sự cố, xác định rõ phạm vi:

```text
Ngăn dùng credential này cho xác thực mới
Ngăn tiếp tục dùng phiên đã tồn tại
Ngăn refresh hoặc offline access liên quan
Ngăn quyền API theo thời hạn và cơ chế đã cam kết
```

Không hứa “đã vô hiệu hóa mọi truy cập” khi mới hoàn thành bước đầu. Nếu chỉ thay thiết bị bình thường, có thể không cần thu hồi rộng; nếu nghi có kẻ chiếm quyền, phạm vi thường phải được đánh giá rộng hơn.

## 12. Danh tính liên kết và phương thức ở hệ thống nguồn

Một tài khoản Keycloak có thể liên kết IdP bên ngoài hoặc dùng thư mục người dùng. Cần xác định credential đang do hệ thống nào quản lý.

| Trường hợp | Cách hiểu đúng |
|---|---|
| Credential local tại Keycloak | Quản lý bằng điểm thao tác và policy tương ứng của Keycloak |
| Mật khẩu do thư mục liên kết quản lý | Hành vi thay/xóa phụ thuộc provider và chính sách nguồn |
| Passkey/MFA được dùng ở IdP ngoài | Thay đổi tại Keycloak không tự thay đổi authenticator của IdP |
| Gỡ liên kết tài khoản IdP | Bỏ quan hệ liên kết, không mặc định xóa tài khoản hay credential ở IdP |

Nếu ứng dụng có thể đăng nhập qua nhiều đường, việc xóa một phương thức local không ngăn những đường khác theo thiết kế. Ngược lại, gỡ liên kết IdP duy nhất khi chưa có phương thức thay thế có thể khiến user mất đường vào tài khoản.

Trong hệ thống nhiều tenant, phải giữ phạm vi issuer/realm khi đối chiếu danh tính. Không chuyển một yêu cầu “xóa khóa của tài khoản ở tenant A” thành thao tác trên mọi tài khoản có cùng email.

## 13. Kiểm toán và thông báo thay đổi

Mỗi sự kiện quan trọng nên có đủ thông tin để điều tra:

```text
Thời điểm và mã tương quan
Actor: người dùng, quản trị viên hoặc dịch vụ
Đối tượng: realm, user ID
Hành động: thêm, kiểm tra, đổi nhãn, thay thế, xóa, recovery
Credential: ID/tham chiếu và loại phù hợp
Căn cứ xác minh và mức/độ mới liên quan
Kết quả, lỗi hoặc phần việc còn lại
```

Không đưa OTP seed, QR, password, PIN, recovery code hoặc token vào log. Metadata cũng cần quyền truy cập phù hợp; không công khai danh sách phương thức của mọi người dùng trên một dashboard hỗ trợ mở.

Thông báo nên gửi qua kênh đã được kiểm soát và giúp chủ tài khoản phản đối thay đổi nếu không phải họ thực hiện. Không dùng việc kẻ tấn công vừa đổi địa chỉ liên hệ như bằng chứng đủ để tin toàn bộ yêu cầu thêm credential.

Thông báo không thay cho xác minh trước thay đổi. Nó là lớp phát hiện và phản ứng khi có hành động trái phép hoặc nhầm lẫn.

## 14. Ma trận kiểm thử vòng đời

| Ca thử | Điều cần xác nhận |
|---|---|
| User mới được yêu cầu đăng ký | Không hoàn tất ngoài chính sách enrollment |
| User cũ thêm phương thức | Yêu cầu xác minh đủ mới và phù hợp |
| Hủy đăng ký hoặc đóng tab | Không ghi nhận nhầm đã có phương thức mới |
| Phương thức mới được tạo | Có thể dùng trong một lần xác thực đúng flow |
| Thay bình thường khi phương thức cũ còn dùng | Không bị khóa ngoài, sau cùng credential cũ không còn được chấp nhận |
| Báo mất/nghi bị chiếm | Credential bị xử lý kịp thời, recovery đúng quy trình |
| Xóa một trong nhiều credential | Chỉ credential mục tiêu bị tác động |
| Xóa credential cuối | Kết quả đúng chính sách, không vô tình bỏ MFA |
| Hai credential có cùng nhãn | Không xóa nhầm do dựa vào tên hoặc thứ tự |
| AIA bị hủy hoặc bỏ tham số | Ứng dụng không tự đánh dấu enrollment thành công |
| Phiên SSO cũ trước thay đổi | Không mặc định có độ mới đủ cho hành động nhạy cảm |
| Credential bị xóa nhưng session/token còn | Phản ánh đúng phạm vi và thực hiện hành động bổ sung nếu cần |
| Provider liên kết | Chọn đúng hệ thống quản lý credential |
| Hai tenant có thông tin giống nhau | Không tác động chéo tài khoản |
| Thao tác quản trị không đủ quyền | Bị từ chối, không có đường gọi API từ browser để vượt quyền |

Thử cả trường hợp có và không có phiên SSO, có phương thức dự phòng và mất toàn bộ phương thức. Một lần “xóa thành công” chỉ là bằng chứng của thao tác cụ thể, chưa bao phủ tính sẵn sàng và mức bảo đảm sau đó.

## 15. Bài tập tình huống

Một người dùng thay điện thoại. Hỗ trợ viên xóa OTP hiện tại trước, rồi gửi yêu cầu cấu hình OTP mới. User chưa hoàn tất vì điện thoại mới gặp lỗi. Flow chỉ hỏi OTP khi đã cấu hình, nên tài khoản có thể đăng nhập bằng mật khẩu. Hỗ trợ viên cho rằng user vẫn được bảo vệ vì required action đã từng được gửi.

Hãy xác định các vấn đề và cách sửa quy trình.

Một lời giải phù hợp là việc gửi yêu cầu không chứng minh enrollment hoàn tất. Xóa trước làm mất phương thức đang hoạt động; điều kiện “đã cấu hình” biến việc thiếu OTP thành đường bỏ qua MFA. Với thay thế bình thường, cần xác minh người dùng, chuẩn bị và kiểm tra phương thức mới theo khả năng hỗ trợ, rồi xóa đúng phương thức cũ. Với phương thức cũ đã bị mất hoặc nghi bị chiếm, dùng quy trình vô hiệu hóa và recovery riêng.

Sau thay đổi, kiểm tra lần đăng nhập thật và chính sách cho người chưa có credential. Không giải quyết khả năng bị khóa ngoài bằng cách âm thầm bỏ yêu cầu MFA cho nhóm vốn bắt buộc.