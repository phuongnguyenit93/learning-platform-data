# User, credential và user profile

Trong Keycloak, **user** là tài khoản hoặc biểu diễn danh tính; **credential** là thông tin phục vụ chứng minh danh tính khi xác thực; **user profile** là tập thuộc tính hồ sơ cùng quy tắc quản lý chúng. Ba khái niệm liên quan chặt chẽ nhưng không thay thế nhau.

Ví dụ, học viên An có một tài khoản trong realm `learning`, đã đăng ký mật khẩu và một phương thức OTP, đồng thời có tên hiển thị và ngôn ngữ ưu tiên. Đổi tên hiển thị không phải đổi mật khẩu. Xóa một credential không phải xóa tài khoản. Và việc tài khoản có địa chỉ email không tự chứng minh người đang đăng nhập kiểm soát hộp thư đó.

## 1. Ba lớp trong cùng một danh tính

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| User | Đây là tài khoản nào trong phạm vi quản lý? | Tài khoản An thuộc realm `learning` |
| Credential | Bằng chứng nào được dùng để xác thực chủ thể? | Mật khẩu, OTP, public key credential WebAuthn |
| User profile | Ta biết gì về tài khoản và quản lý các thuộc tính đó thế nào? | Họ tên, email, mã nhân viên, ngôn ngữ ưu tiên |

```mermaid
flowchart TB
    R[Realm learning] --> U[User An]
    U --> I[Định danh và trạng thái tài khoản]
    U --> C[Các credential được đăng ký]
    U --> P[Giá trị thuộc tính hồ sơ]
    S[Cấu hình User Profile của realm] --> P
    C --> PW[Mật khẩu]
    C --> OTP[OTP]
    C --> WA[WebAuthn nếu được sử dụng]
```

Sơ đồ là mô hình khái niệm, không phải sơ đồ bảng database. Với user liên kết nguồn bên ngoài, vị trí lưu dữ liệu và cách kiểm tra credential phụ thuộc provider cũng như cấu hình tích hợp.

## 2. User là chủ thể có vòng đời riêng

Một user thuộc ngữ cảnh realm và có định danh nội bộ. User có thể được tạo thủ công, qua đăng ký, qua quy trình tự động hóa hoặc xuất hiện thông qua tích hợp nguồn danh tính theo cấu hình.

Các thông tin cần phân biệt khi nhìn một tài khoản:

- **Định danh:** khóa giúp hệ thống tham chiếu tới đúng tài khoản.
- **Thông tin đăng nhập/hiển thị:** username, email, họ tên theo chính sách realm.
- **Trạng thái:** tài khoản có được bật và có cần hoàn thành hành động bổ sung không.
- **Quan hệ:** tư cách thành viên group, role mapping hoặc liên kết với danh tính bên ngoài.
- **Credential:** các phương thức đã đăng ký hoặc nguồn có thể xác thực người dùng.

Hai tài khoản cùng hiển thị tên “Nguyễn An” vẫn có thể là hai chủ thể khác nhau. Tương tự, một người ở hai realm không mặc nhiên là một user chung chỉ vì username hoặc email giống nhau.

Trong ứng dụng OIDC, định danh chủ thể phải được hiểu cùng issuer. Không nên dùng tên hiển thị làm khóa liên kết hồ sơ nghiệp vụ. Khi chọn `sub` để liên kết, phải xét nguồn phát hành và cách cấu hình subject của hệ thống. [OpenID Connect Core — Subject Identifier](https://openid.net/specs/openid-connect-core-1_0.html#SubjectIDTypes).

### Tài khoản không nhất thiết có mật khẩu cục bộ

Một user mới được tạo có thể chưa có credential đủ để hoàn tất luồng đăng nhập. User đăng nhập qua IdP doanh nghiệp cũng không nhất thiết có một mật khẩu được Keycloak quản lý cục bộ.

Vì vậy, câu hỏi “user có tồn tại không?” khác với “user có thể xác thực bằng phương thức nào?”. Nếu người dùng chỉ đăng nhập thông qua IdP ngoài, yêu cầu đặt lại mật khẩu ở Keycloak có thể không tác động đến mật khẩu doanh nghiệp gốc.

## 3. Credential là vật liệu xác thực, không phải dữ liệu hồ sơ

Credential gắn với việc chứng minh danh tính. Mỗi loại có cơ chế kiểm tra và cách bảo vệ khác nhau.

| Loại | Cách hiểu | Điều cần phân biệt |
|---|---|---|
| Mật khẩu | Bí mật người dùng cung cấp, được kiểm tra theo cơ chế quản lý credential | Không phải trường hồ sơ có thể đọc lại để hiển thị |
| OTP | Bằng chứng được tạo từ cấu hình và bí mật dùng cho thuật toán OTP | Mã đang hiển thị và bí mật gốc tạo mã là hai thứ khác nhau |
| WebAuthn/passkey | Xác thực dựa trên cặp khóa và authenticator phù hợp | Keycloak dùng dữ liệu public key để xác minh; private key thuộc phía authenticator/hệ sinh thái passkey |

### Mật khẩu

Trong quản lý mật khẩu cục bộ, hệ thống lưu thông tin kiểm tra mật khẩu bằng cơ chế băm thích hợp, không cần cung cấp chức năng xem lại mật khẩu gốc cho quản trị viên. Khi quên mật khẩu, quy trình đúng là đặt lại sau bước kiểm chứng phù hợp, thay vì “giải mã mật khẩu để gửi lại”.

Thuật toán, tham số và chính sách mật khẩu phải theo cấu hình, phiên bản và yêu cầu triển khai. Không nên ghi cứng một thuật toán mặc định vào mô hình khái niệm vì giá trị mặc định có thể thay đổi.

### OTP

Với TOTP, mã phụ thuộc vào thời gian và một bí mật được chia sẻ giữa bên tạo mã và bên kiểm tra. Vì thế, lộ bí mật thiết lập nguy hiểm hơn việc chỉ nhìn thấy một mã đã hết hạn. Không đưa bí mật hoặc mã thiết lập vào hồ sơ người dùng, token hay nhật ký hỗ trợ. [RFC 6238 — nguyên lý TOTP](https://www.rfc-editor.org/rfc/rfc6238).

Một tài khoản có mật khẩu và OTP đã đăng ký chưa đủ để kết luận mọi lần đăng nhập đều bắt buộc hai yếu tố. Luồng xác thực còn quyết định yếu tố nào được yêu cầu, thay thế hoặc bỏ qua trong từng điều kiện.

### WebAuthn

WebAuthn sử dụng public key credential trong ngữ cảnh relying party. Khi xác thực, authenticator tạo bằng chứng mật mã để bên máy chủ kiểm tra. Tên nhãn “Khóa dự phòng” chỉ giúp người dùng nhận diện credential; nhãn đó không phải khóa bí mật và không tạo ra khả năng xác thực. [W3C Web Authentication — mô hình public key credential](https://www.w3.org/TR/webauthn-2/).

Một user có thể có nhiều phương thức hoặc nhiều credential được hỗ trợ, chẳng hạn một passkey chính và một phương thức dự phòng. Cần phân biệt việc **đăng ký** credential với việc **sử dụng** nó trong một lần xác thực cụ thể.

## 4. User profile có cả giá trị lẫn schema quản lý

“Hồ sơ của An” là các giá trị cụ thể như tên và ngôn ngữ ưu tiên. “Cấu hình User Profile của realm” là quy tắc chung mô tả thuộc tính nào được quản lý, điều kiện bắt buộc, validation và quyền đọc/sửa trong các ngữ cảnh được hỗ trợ. Keycloak áp dụng mô hình này trên các luồng hồ sơ như đăng ký, cập nhật tài khoản và quản trị. [Keycloak — User Profile](https://www.keycloak.org/docs/latest/server_admin/#_user-profile).

Ví dụ về **dữ liệu minh họa**, không phải file import hay cấu hình User Profile có thể áp dụng trực tiếp:

```json
{
  "realm": "learning",
  "userReference": "user-7f3a",
  "profileValues": {
    "firstName": "An",
    "lastName": "Nguyễn",
    "email": "an@example.com",
    "preferredLanguage": "vi",
    "employeeCode": "EMP-1042"
  },
  "registeredCredentialTypes": ["password", "otp"]
}
```

Ví dụ chỉ ghi tên loại credential để diễn đạt mô hình. Nó không chứa password, secret OTP, credential export hoặc token.

Một thiết kế thuộc tính cho hệ thống này có thể là:

| Thuộc tính | Ai cập nhật trong thiết kế ví dụ? | Kiểm tra cần thiết |
|---|---|---|
| Tên hiển thị | Người dùng hoặc quản trị viên được phép | Giới hạn độ dài và quy tắc ký tự phù hợp |
| Ngôn ngữ ưu tiên | Người dùng | Chỉ chấp nhận tập mã được hỗ trợ |
| Mã nhân viên | Quy trình đồng bộ từ hệ thống nhân sự | Không để người dùng tự sửa; kiểm tra định dạng và nguồn |
| Email | Theo chính sách tài khoản | Kiểm tra cú pháp và quy trình xác minh quyền kiểm soát hộp thư |

Đây là lựa chọn thiết kế, không phải bộ thuộc tính hay quyền mặc định của mọi realm.

### Validation không đồng nghĩa xác minh thực tế

Một email đúng cú pháp có thể chưa được xác minh. Một mã nhân viên đúng mẫu `EMP-1042` có thể vẫn không thuộc về người đang khai báo. Validation giá trị chỉ trả lời một phần câu hỏi; kiểm chứng nguồn và quy trình cập nhật trả lời phần còn lại.

Tương tự, thuộc tính tên `department=finance` không tự là bằng chứng người dùng thuộc phòng tài chính nếu người dùng có quyền tự sửa nó. Độ tin cậy của một thuộc tính phụ thuộc vào ai cung cấp, ai được sửa và cách kiểm chứng.

### Managed và unmanaged attributes

Thuộc tính được khai báo trong cấu hình User Profile có thể được quản lý bằng quy tắc rõ ràng. Thuộc tính chưa khai báo chịu chính sách unmanaged attributes của realm. Cần kiểm tra chính sách hiện có thay vì giả định cứ gửi thêm một trường qua API là trường đó sẽ được lưu hoặc hiển thị.

Thêm validation hoặc thay đổi thuộc tính bắt buộc cũng có thể ảnh hưởng tài khoản cũ. Trong ví dụ, nếu mới bắt buộc `employeeCode` cho mọi học viên, nhóm cá nhân không có mã nhân viên có thể không hoàn tất luồng hồ sơ. Yêu cầu thuộc tính phải phản ánh đúng tập người dùng và bối cảnh sử dụng.

## 5. Role, claim và profile không phải một loại dữ liệu

Role và group biểu diễn các quan hệ trong mô hình quyền/quản lý. Profile lưu các thuộc tính về người dùng. Claim là thông tin được đưa vào một thông điệp hoặc token theo cấu hình.

Ví dụ, hồ sơ có `preferredLanguage=vi` không có nghĩa mọi access token đều chứa claim này. Việc phát hành claim phụ thuộc client scope, protocol mapper và cấu hình giao thức tương ứng. Chỉ đưa thông tin mà bên nhận cần và được phép sử dụng.

Nếu ứng dụng phân quyền dựa trên `employeeCode` hoặc `department`, thuộc tính đó trở thành đầu vào nhạy cảm của quyết định. Cần kiểm soát quyền sửa và nguồn dữ liệu. Không nên đặt một cờ `isAdmin=true` vào trường người dùng tự khai báo rồi dùng cờ đó để cấp quyền quản trị.

Credential cũng không được dùng làm claim hồ sơ. Ứng dụng cần nhận kết quả xác thực và thông tin cần thiết, thay vì nhận mật khẩu hoặc secret dùng để tạo bằng chứng xác thực.

## 6. Vòng đời: các thao tác có tác động khác nhau

| Thao tác | Đối tượng chính bị thay đổi | Điều không nên suy ra tự động |
|---|---|---|
| Sửa họ tên | Giá trị profile | Không tạo tài khoản mới hoặc đổi credential |
| Đặt lại mật khẩu | Credential mật khẩu trong phạm vi hệ thống quản lý nó | Không đồng nghĩa xóa user hoặc đổi mật khẩu IdP ngoài |
| Xóa một phương thức OTP/WebAuthn | Credential tương ứng | Không đồng nghĩa mọi phương thức khác bị xóa |
| Tắt tài khoản | Trạng thái user | Không tự chứng minh mọi token đã phát hành bị API vô hiệu tức thì |
| Xóa user | Tài khoản và dữ liệu liên quan theo cơ chế của hệ thống | Không tự quyết định vòng đời mọi bản ghi nghiệp vụ của ứng dụng |

Quản trị credential còn cần quy trình khôi phục. Khi An mất thiết bị OTP, chỉ xóa credential vì một người gửi email yêu cầu là chưa đủ căn cứ. Cần xác minh người yêu cầu theo quy trình đã thiết kế, ghi nhận hành động và hướng dẫn đăng ký lại phương thức phù hợp.

Các thao tác user, profile và credential có API quản trị riêng; phải đối chiếu biểu diễn và quyền của từng endpoint khi tự động hóa. Không dùng cấu trúc JSON minh họa trong bài như payload quản trị. [Keycloak Admin REST API — Users và các biểu diễn liên quan](https://www.keycloak.org/docs-api/latest/rest-api/index.html#_users).

## 7. Đọc đúng tình huống để xử lý đúng đối tượng

**An sửa tên hiển thị nhưng ứng dụng còn tên cũ.** Kiểm tra nơi ứng dụng lấy tên: hồ sơ hiện tại, token cũ hay bản sao trong database ứng dụng. Chưa có cơ sở để đặt lại credential.

**An tồn tại trong danh sách user nhưng không đăng nhập bằng mật khẩu được.** Kiểm tra trạng thái, nguồn danh tính, credential hiện có và luồng xác thực. Việc user tồn tại không bảo đảm có mật khẩu cục bộ.

**An có OTP trong danh sách credential nhưng lần đăng nhập này không bị hỏi OTP.** Kiểm tra điều kiện và nhánh của authentication flow, phiên đăng nhập hiện có và yêu cầu của client. Danh sách credential không mô tả toàn bộ bằng chứng của một lần đăng nhập.

**Ứng dụng nhận `department=finance` và cho quyền phê duyệt.** Kiểm tra nguồn thuộc tính, quyền chỉnh sửa và chính sách phát hành claim trước khi tin giá trị đó. Chuỗi có tên đúng không tự mang mức tin cậy phù hợp.

Mỗi khi thiết kế hoặc điều tra một tài khoản, hãy tách ba câu hỏi: user nào đang được nói đến, credential nào thực sự dùng để xác thực, và thuộc tính hồ sơ nào đang được đọc hoặc sửa. Phân biệt ba lớp này giúp giữ danh tính ổn định, bảo vệ vật liệu xác thực và quản lý dữ liệu người dùng đúng quyền.
