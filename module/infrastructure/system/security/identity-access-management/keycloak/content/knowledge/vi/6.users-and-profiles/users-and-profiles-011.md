# Account Console và khả năng tự quản lý của người dùng

Account Console là giao diện để người dùng tự quản lý tài khoản của mình trong một realm Keycloak. Tùy cấu hình, người dùng có thể cập nhật thông tin cá nhân, quản lý phương thức đăng nhập, xem và kết thúc phiên, quản lý liên kết với nhà cung cấp danh tính, hoặc kiểm tra các ứng dụng đang sử dụng tài khoản.

Trong một nền tảng danh tính tập trung, khả năng tự phục vụ giúp giảm công việc hỗ trợ và cho người dùng quyền kiểm soát tài khoản. Tuy nhiên, mọi thay đổi qua Account Console đều đi qua ranh giới bảo mật: ai được sửa thuộc tính nào, thay đổi đó tác động đến nguồn danh tính nào và quyền truy cập nào có thể phát sinh sau đó. Vì vậy, Account Console cần được thiết kế cùng chính sách hồ sơ, xác thực, phiên và liên kết danh tính.

Bài học thuộc chương **Người dùng và hồ sơ**, áp dụng cho hệ thống dùng OIDC hoặc SAML và cho ứng dụng ở nhiều nền tảng. Nội dung không phụ thuộc ngôn ngữ lập trình hay framework bảo mật của ứng dụng.

## 1. Account Console phục vụ ai?

### 1.1. Người dùng quản lý tài khoản của chính mình

Một học viên muốn đổi tên hiển thị, thêm phương thức xác thực hoặc đăng xuất một phiên không nhận ra. Thay vì yêu cầu đội vận hành chỉnh từng mục, học viên mở Account Console và thực hiện các hành động được realm cho phép.

Những hành động này phải giới hạn ở danh tính đang đăng nhập. Biết mã người dùng khác không được tạo ra quyền xem hồ sơ hay xóa credential của người đó.

### 1.2. Phân biệt các giao diện

| Giao diện hoặc thành phần | Đối tượng chính | Trách nhiệm |
|---|---|---|
| Trang đăng nhập và các bước xác thực | Người đang xác thực | Đăng nhập, nhập MFA, thực hiện bước bắt buộc trong luồng xác thực |
| Account Console | Người dùng cuối | Tự quản lý tài khoản hiện tại trong phạm vi được cấp |
| Admin Console | Quản trị viên | Quản lý realm, client, người dùng, role, group và cấu hình hệ thống theo quyền quản trị |
| Trang hồ sơ của ứng dụng | Người dùng của ứng dụng | Quản lý dữ liệu nghiệp vụ và thông tin mà ứng dụng sở hữu |

Một người có quyền sửa hồ sơ cá nhân trong Account Console không vì thế có quyền quản trị người dùng. Ngược lại, cấp role quản trị realm để làm nút đổi tên hoạt động là mở rộng quyền không cần thiết.

Các trang đăng nhập, Account Console và Admin Console cũng có thể dùng những loại theme khác nhau. Chỉnh giao diện đăng nhập không tự động chỉnh giao diện tài khoản.

## 2. Vị trí trong kiến trúc Keycloak

Account Console thuộc phạm vi một realm. URL thường có dạng:

```text
https://sso.example.com/realms/learning/account/
```

Địa chỉ thực tế còn phụ thuộc hostname, reverse proxy và context path mà hệ thống triển khai. Nếu có prefix đường dẫn, prefix đó phải được giữ đúng. Ứng dụng nên tạo liên kết từ cấu hình tin cậy thay vì ghép URL từ một realm hoặc hostname do người dùng tùy ý nhập.

Khi người dùng chưa có phiên phù hợp, truy cập giao diện tài khoản sẽ dẫn tới quá trình xác thực. Phiên SSO có thể giúp người đã đăng nhập vào một ứng dụng mở Account Console mà không nhập lại mật khẩu, tùy chính sách xác thực.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng
    participant C as Account Console
    participant K as Keycloak
    U->>A: Chọn Quản lý tài khoản
    A-->>U: Liên kết tới Account Console của realm
    U->>C: Mở giao diện tài khoản
    C->>K: Kiểm tra hoặc thiết lập phiên xác thực
    K-->>C: Danh tính và quyền tự phục vụ
    U->>C: Yêu cầu cập nhật hồ sơ
    C->>K: Gửi thao tác cho tài khoản hiện tại
    K->>K: Kiểm tra quyền, chính sách hồ sơ và nguồn lưu trữ
    K-->>C: Kết quả hoặc lỗi có thể xử lý
```

Giao diện không quyết định cuối cùng một thao tác có được phép hay không. Keycloak phải kiểm tra yêu cầu tại phía máy chủ, kể cả khi người dùng bỏ qua giao diện và tự gửi HTTP request.

### 2.1. Các client và role liên quan

Trong các realm Keycloak thông thường có các client tích hợp phục vụ chức năng tài khoản, thường gặp tên `account` và `account-console`. Các role tài khoản như `view-profile` hoặc `manage-account` có thể tham gia vào việc cho phép người dùng sử dụng chức năng tự phục vụ.

Cần kiểm tra client, role mapping hiệu lực, composite role và default role trong realm thực tế. Không coi một danh sách role trên phiên bản khác là cấu hình mặc định bất biến, và không xóa hoặc đổi thiết lập client tích hợp trước khi hiểu quan hệ giữa chúng.

Có ba lớp cần xét cùng nhau:

1. **Quyền của tài khoản:** người dùng có quyền sử dụng hành động tự phục vụ không?
2. **Chính sách dữ liệu:** thuộc tính hoặc credential đó có được chỉnh sửa trong ngữ cảnh người dùng không?
3. **Khả năng của nguồn lưu trữ:** kho cục bộ hoặc provider bên ngoài có chấp nhận thay đổi không?

Có role quản lý tài khoản không có nghĩa mọi thuộc tính đều được sửa, mọi nguồn LDAP đều cho ghi và mọi hành động nhạy cảm đều bỏ qua yêu cầu xác thực bổ sung.

## 3. Bản đồ chức năng tự phục vụ

Tên menu và khả năng hiển thị thay đổi theo phiên bản, theme, tính năng đã bật, quyền và cấu hình realm. Khi thiết kế tài liệu cho người dùng, nên dựa vào bản triển khai thực tế.

| Nhóm khả năng | Ví dụ | Điều kiện cần xét |
|---|---|---|
| Thông tin cá nhân | Họ tên, email, thuộc tính hồ sơ | User Profile, validator, quyền sửa, nguồn có thẩm quyền |
| Phương thức đăng nhập | Mật khẩu, OTP, WebAuthn hoặc passkey | Chính sách credential, luồng xác thực, khả năng provider |
| Hoạt động và phiên | Xem phiên, đăng xuất phiên | Thông tin được cung cấp và tác động tới client |
| Tài khoản liên kết | Quản lý liên kết tới IdP bên ngoài | Cấu hình broker, quyền liên kết, bằng chứng sở hữu danh tính |
| Ứng dụng và chấp thuận | Xem ứng dụng hoặc chấp thuận đã cấp | Quyền tài khoản, chính sách consent và cấu hình client |
| Đóng tài khoản | Quy trình tự yêu cầu xóa nếu được hỗ trợ và cho phép | Chính sách realm, nguồn danh tính và quy trình dữ liệu |

Không phải realm nào cũng cung cấp đầy đủ các nhóm này. Chức năng không xuất hiện có thể là chủ đích của chính sách, chưa có credential tương ứng hoặc không được phiên bản/theme đang dùng hỗ trợ.

## 4. Quản lý thông tin cá nhân bằng User Profile

### 4.1. Không phải mọi trường hồ sơ đều là dữ liệu tự khai báo

Một hồ sơ có thể chứa:

- Tên hiển thị và ngôn ngữ giao diện do người dùng chọn.
- Email dùng để nhận thông báo hoặc khôi phục truy cập.
- Mã nhân viên do hệ thống nhân sự cấp.
- Mã khách hàng do ứng dụng quản lý.
- Thuộc tính tổ chức dùng để xác định tenant hoặc phạm vi truy cập.

Các trường này có mức độ tin cậy khác nhau. Người dùng có thể sửa tên hiển thị nhưng không nên tự sửa mã tổ chức nếu hệ thống dùng mã đó để cấp quyền truy cập dữ liệu của tổ chức.

| Thuộc tính ví dụ | Cho người dùng sửa? | Nguồn có thẩm quyền |
|---|---|---|
| Tên hiển thị | Thường có thể | Người dùng, theo chính sách hồ sơ |
| Ngôn ngữ ưu tiên | Thường có thể | Người dùng |
| Email liên hệ | Tùy chính sách và cơ chế xác minh | Người dùng kết hợp xác minh, hoặc nguồn tổ chức |
| Mã nhân viên | Thường không | Hệ thống nhân sự hoặc thư mục |
| Mã tenant | Không cho tự đổi nếu quyết định quyền | Hệ thống quản trị tenant |
| Cấp quyền phê duyệt | Không dùng như trường tự khai báo | Quy trình cấp quyền có kiểm soát |

### 4.2. Vai trò của cấu hình User Profile

Cấu hình User Profile giúp mô tả thuộc tính, điều kiện bắt buộc, validator, quyền xem và quyền chỉnh sửa theo ngữ cảnh. Các cấu hình này giúp Account Console hiển thị trường phù hợp và giúp máy chủ kiểm tra dữ liệu được gửi lên.

Cần phân biệt:

- **Ẩn khỏi giao diện:** người dùng không nhìn thấy một trường trong trang hiện tại.
- **Không có quyền ghi:** máy chủ từ chối người dùng sửa trường đó.
- **Chỉ đọc từ nguồn ngoài:** giá trị có thể được hiển thị nhưng thay đổi phải diễn ra tại hệ thống nguồn.

Chỉ ẩn trường bằng CSS không tạo ra kiểm soát truy cập. Nếu trường có ý nghĩa bảo mật, chính sách máy chủ phải ngăn việc ghi trực tiếp.

Validator cũng không thay thế phân quyền. Một chuỗi `tenant_b` có thể đúng định dạng nhưng người thuộc `tenant_a` vẫn không được tự chuyển sang tenant đó.

### 4.3. Username và email có chính sách riêng

Khả năng chỉnh username và cách email được sử dụng còn phụ thuộc thiết lập realm. Không coi hai trường này như thuộc tính văn bản thông thường.

Đổi email cần được xem xét cùng:

1. Vai trò của email trong đăng nhập và khôi phục tài khoản.
2. Việc địa chỉ mới có cần được xác minh không.
3. Cách trạng thái xác minh được xử lý sau thay đổi.
4. Tác động tới ứng dụng và nguồn dữ liệu bên ngoài.
5. Cách thông báo hoặc phát hiện thay đổi đáng ngờ theo chính sách tổ chức.

Phải kiểm thử cấu hình thực tế để xác nhận quy trình đổi email yêu cầu và ghi nhận xác minh đúng mong muốn. Không cho người dùng tự sửa một cờ xác minh hoặc tự khai rằng họ đã sở hữu địa chỉ mới.

Trong OIDC, ứng dụng nên dùng định danh chủ thể phù hợp, thường là cặp `iss` và `sub`, để liên kết tài khoản; không dùng email làm khóa định danh bất biến. Nếu email đổi mà ứng dụng tạo một tài khoản nghiệp vụ mới hoặc chuyển dữ liệu sang người khác, lỗi nằm ở mô hình liên kết danh tính của ứng dụng.

### 4.4. Thuộc tính trong token chưa chắc thay đổi ngay

Giả sử người dùng đổi tên từ `Lan` thành `Lan Anh`. Account Console đã lưu thành công nhưng ứng dụng vẫn hiển thị `Lan` vì đang dùng claim từ token cũ hoặc bản sao hồ sơ trong cơ sở dữ liệu riêng.

Cập nhật hồ sơ không viết lại token đã phát hành. Cần xác định khi nào ứng dụng đọc lại hồ sơ, lấy token mới hoặc đồng bộ giá trị đã thay đổi. Với trường ảnh hưởng quyền truy cập, cơ chế cập nhật và cache phải được thiết kế cẩn thận hơn một thay đổi tên hiển thị.

## 5. Tự quản lý phương thức đăng nhập

### 5.1. Đổi mật khẩu

Khi tài khoản có mật khẩu do Keycloak quản lý hoặc nguồn liên bang hỗ trợ thao tác ghi tương ứng, Account Console có thể cung cấp hành động đổi hoặc cập nhật mật khẩu theo chính sách.

Các điểm cần thiết kế gồm:

- Mật khẩu mới phải đáp ứng chính sách đang áp dụng.
- Hoạt động nhạy cảm cần mức xác thực phù hợp với chính sách của hệ thống.
- Lỗi từ nguồn ngoài phải được xử lý rõ ràng, không hiển thị thành công khi nguồn chưa chấp nhận.
- Tác động tới các phiên và token cũ cần được xác định và kiểm thử riêng.

Không mặc định đổi mật khẩu tự đăng xuất mọi thiết bị. Nếu chính sách yêu cầu chấm dứt các phiên khác, cần xác nhận hành vi thực tế hoặc bổ sung bước xử lý phiên có chủ đích.

Người chỉ đăng nhập qua IdP bên ngoài có thể không có mật khẩu cục bộ. Quy trình đổi mật khẩu tại IdP phải do IdP hoặc hệ thống có thẩm quyền cung cấp. Thêm mật khẩu cục bộ cho một tài khoản broker là thêm một đường đăng nhập mới và phải là quyết định chính sách rõ ràng.

### 5.2. OTP và các yếu tố bổ sung

Nếu được cấu hình, người dùng có thể đăng ký ứng dụng OTP thông qua quy trình thiết lập được Keycloak cung cấp. Việc thêm credential cần chứng minh người dùng đã hoàn tất thiết lập, chẳng hạn xác nhận mã OTP trong luồng tương ứng.

Mã QR và bí mật dùng để đăng ký OTP là dữ liệu nhạy cảm. Không đưa chúng vào ảnh hướng dẫn có thông tin thật, log hỗ trợ hoặc công cụ phân tích giao diện.

Việc xóa một credential OTP cũng nhạy cảm như việc thêm credential. Nếu chính sách tổ chức yêu cầu MFA, không được cho rằng một màn hình quản lý credential tự bảo đảm người dùng luôn còn yếu tố thứ hai hợp lệ. Cần xem xét luồng xác thực, required action và đường khôi phục sau khi credential bị xóa hoặc thiết bị bị mất.

### 5.3. WebAuthn và passkey

Khi realm hỗ trợ WebAuthn hoặc passkey theo cấu hình triển khai, Account Console có thể tham gia vào việc đăng ký và quản lý credential tương ứng. Trải nghiệm cụ thể còn phụ thuộc trình duyệt, authenticator, chính sách và phiên bản Keycloak.

Người dùng nên đặt nhãn dễ nhận biết cho credential nếu giao diện hỗ trợ, ví dụ `Khóa bảo mật dự phòng` hoặc `Điện thoại cá nhân`. Nhãn chỉ giúp quản lý; nó không phải bằng chứng đáng tin về loại thiết bị hoặc người đang giữ thiết bị.

Xóa credential khỏi Keycloak làm thay đổi khả năng dùng credential đó để xác thực ở realm. Nó không có nghĩa dữ liệu đã được xóa khỏi thiết bị, trình quản lý passkey hoặc hệ thống đồng bộ credential của người dùng.

### 5.4. Khôi phục phải được thiết kế cùng tự phục vụ

Một hệ thống khuyến khích người dùng tự thêm phương thức đăng nhập cũng cần câu trả lời cho các trường hợp:

- Điện thoại giữ OTP bị mất.
- Khóa bảo mật duy nhất bị hỏng.
- Người dùng mất quyền truy cập IdP đã liên kết.
- Tài khoản không có email khôi phục phù hợp.
- Người dùng xóa nhầm phương thức cuối cùng có thể sử dụng.

Nếu triển khai có hỗ trợ mã khôi phục, cần có hướng dẫn tạo, lưu giữ và thay thế theo chức năng thực tế. Nếu không có, phải có quy trình hỗ trợ với bước xác minh danh tính tương xứng; không dùng câu hỏi dễ đoán để thay thế MFA.

Mục tiêu là giúp người dùng phục hồi truy cập mà không tạo đường vòng yếu hơn chính cơ chế xác thực đang bảo vệ tài khoản.

## 6. Xem hoạt động và kết thúc phiên

### 6.1. Phiên hiển thị không đồng nghĩa một thiết bị vật lý

Giao diện có thể hiển thị các phiên hoặc hoạt động với thông tin như thời điểm sử dụng, ứng dụng và dấu hiệu về trình duyệt hoặc địa chỉ mạng. Đây là dữ liệu hỗ trợ nhận biết, không phải bản kiểm kê phần cứng chính xác.

Một thiết bị có thể có nhiều phiên; nhiều thiết bị có thể dùng cùng địa chỉ IP; user agent có thể không đủ để xác định chủ thể. Không kết luận tài khoản bị chiếm đoạt chỉ từ việc xuất hiện một tên trình duyệt khác lạ, nhưng phải cung cấp đường xử lý khi người dùng nghi ngờ.

### 6.2. Đăng xuất một phiên và đăng xuất toàn bộ

Khi tính năng được cung cấp, người dùng có thể kết thúc một phiên hoặc các phiên trong phạm vi giao diện cho phép. Cần giải thích rõ phiên hiện tại có bị kết thúc hay không và thao tác tác động đến những ứng dụng nào.

Có ba lớp thường bị nhầm lẫn:

```text
Phiên SSO ở Keycloak
        ↓ liên quan nhưng không đồng nhất
Phiên đăng nhập của từng client
        ↓ có thể còn cookie hoặc cache riêng
Phiên riêng do ứng dụng quản lý
```

Nếu ứng dụng hỗ trợ thông báo logout và xử lý đúng, phiên riêng có thể được đóng khi có thông báo tương ứng. Nếu ứng dụng giữ cookie độc lập mà không nhận hoặc không xử lý logout, chỉ kết thúc phiên tại Keycloak có thể chưa kết thúc trải nghiệm đã đăng nhập tại ứng dụng.

### 6.3. Access token và phiên ngoại tuyến

JWT đã phát hành vẫn giữ nội dung và chữ ký cho tới khi hết hạn. Một API chỉ xác minh token cục bộ có thể tiếp tục chấp nhận token cũ sau khi người dùng bấm đăng xuất, tùy thiết kế thu hồi của hệ thống.

Offline session và offline token cũng cần được kiểm tra riêng nếu được sử dụng. Không coi danh sách phiên thông thường là bằng chứng bao phủ mọi hình thức truy cập nền.

Vì vậy, hướng dẫn người dùng nên nói chính xác phạm vi thao tác. Đội kỹ thuật phải kiểm thử khả năng đăng nhập lại, refresh token và truy cập API sau logout để xác nhận mức bảo vệ mà sản phẩm cam kết.

## 7. Quản lý tài khoản liên kết với IdP

Liên kết danh tính cho phép một tài khoản trong realm có quan hệ với danh tính tại IdP bên ngoài. Chức năng này hữu ích khi người dùng có nhiều cách đăng nhập nhưng vẫn cần dùng cùng một hồ sơ và dữ liệu nghiệp vụ.

### 7.1. Thêm liên kết phải chứng minh quyền sở hữu

Quy trình an toàn phải xác nhận người thao tác sở hữu tài khoản hiện tại và danh tính bên ngoài muốn liên kết theo chính sách đã đặt ra. Không tự động liên kết chỉ vì hai nguồn trả về cùng chuỗi email mà không đánh giá mức độ tin cậy và cấu hình broker.

Ví dụ, nếu một IdP cho phép tài khoản tự khai email chưa được xác minh, coi email đó là bằng chứng sở hữu tài khoản trong realm có thể dẫn đến chiếm đoạt tài khoản.

Account Console không thay thế các quyết định trong First Broker Login flow, chính sách tin cậy email và quy trình xử lý trùng danh tính. Những cấu hình đó phải nhất quán với hành vi liên kết mà sản phẩm cung cấp.

### 7.2. Gỡ liên kết không xóa tài khoản ở IdP

Gỡ liên kết chỉ bỏ quan hệ trong phạm vi được thao tác. Tài khoản Google, Microsoft Entra ID hoặc IdP khác vẫn có thể tồn tại. Phiên đăng nhập tại IdP cũng không mặc nhiên kết thúc.

Trước khi cho người dùng gỡ một liên kết, cần làm rõ họ còn cách đăng nhập nào khác được phép sử dụng. Với tổ chức yêu cầu chỉ đăng nhập qua IdP công ty, cho phép gỡ liên kết hoặc tự thêm đường đăng nhập cục bộ có thể mâu thuẫn với chính sách.

Cần kiểm tra thêm lần đăng nhập sau: broker có tạo tài khoản mới, yêu cầu liên kết lại hay từ chối theo cấu hình? Nếu không làm rõ, người dùng có thể vô tình tạo hai hồ sơ và không tìm thấy dữ liệu cũ.

### 7.3. Federation khác với liên kết broker

Liên kết tới IdP và User Federation không phải cùng một quan hệ. Một tài khoản LDAP có thể bị giới hạn chỉnh sửa vì thư mục là nguồn có thẩm quyền, trong khi một tài khoản cục bộ liên kết với IdP có cách quản lý khác.

Account Console phải phản ánh đúng khả năng của provider. Nếu một trường chỉ được sửa tại hệ thống nhân sự hoặc thư mục, giao diện nên chỉ rõ nơi xử lý thay vì cho nhập rồi trả lỗi khó hiểu.

## 8. Ứng dụng và chấp thuận của người dùng

Nếu realm và quyền tài khoản cho phép, người dùng có thể xem thông tin các ứng dụng liên quan hoặc các chấp thuận đã cấp.

Cần tách ba khái niệm:

- **Consent:** người dùng đã đồng ý cho một client yêu cầu phạm vi hoặc dữ liệu nào theo luồng của hệ thống.
- **Quyền truy cập nghiệp vụ:** ứng dụng có cho người đó xem khóa học, duyệt hóa đơn hoặc quản lý tổ chức hay không.
- **Dữ liệu đã được ứng dụng nhận:** thông tin đã gửi cho ứng dụng và có thể đang nằm trong kho dữ liệu của ứng dụng đó.

Thu hồi consent không tự động xóa dữ liệu đã được chuyển trước đó. Nó cũng không tương đương việc gỡ mọi role hoặc thu hồi mọi quyền nghiệp vụ. Tác động tới phiên, refresh token và lần cấp token tiếp theo phải được kiểm tra theo hành động cụ thể mà giao diện thực hiện.

Một nút mang nghĩa `Ngừng sử dụng ứng dụng` cần được diễn đạt theo hành vi thực tế. Không nên cam kết `Xóa mọi dữ liệu của tôi khỏi ứng dụng` nếu hệ thống chỉ thu hồi chấp thuận tại Keycloak.

## 9. Tự yêu cầu xóa tài khoản

Nếu phiên bản, tính năng và chính sách realm cung cấp khả năng tự xóa hoặc tự yêu cầu đóng tài khoản, chức năng đó cần một quy trình riêng. Không phải cứ có Account Console là người dùng được phép xóa tài khoản.

Quy trình cần xem xét:

1. Người thao tác đã được xác thực ở mức phù hợp chưa?
2. Tài khoản có sở hữu tài nguyên hoặc vai trò phải chuyển giao không?
3. Nguồn danh tính bên ngoài có nằm trong phạm vi xóa không?
4. Dữ liệu nghiệp vụ được xóa, chuyển giao hoặc giữ lại theo chính sách nào?
5. Các phiên và token đang tồn tại được xử lý ra sao?
6. Hệ thống có cho phép đăng ký lại hoặc tự cấp lại tài khoản không?

Xóa bản ghi Keycloak không tự xóa dữ liệu ở mọi ứng dụng. Nếu sản phẩm chưa có điều phối xử lý dữ liệu liên quan, có thể cung cấp luồng gửi yêu cầu đóng tài khoản thay cho một nút tự xóa được mô tả quá mức.

## 10. Đưa liên kết quản lý tài khoản vào ứng dụng

### 10.1. Dùng cấu hình tin cậy

Một cách tích hợp đơn giản là cung cấp liên kết tới Account Console của realm đã cấu hình:

```html
<a href="https://sso.example.com/realms/learning/account/">
  Quản lý tài khoản
</a>
```

Ví dụ này chỉ điều hướng người dùng, không cấp thêm quyền và không đưa token vào URL. Trong hệ thống nhiều realm, địa chỉ phải được chọn từ quan hệ tenant–realm do máy chủ kiểm soát hoặc cấu hình đã xác nhận.

Không nhận một URL tùy ý từ tham số rồi dùng nó làm địa chỉ quản lý tài khoản. Khi hỗ trợ quay lại ứng dụng hoặc gọi các luồng OIDC chuyên biệt, phải dùng cơ chế được phiên bản hỗ trợ và kiểm tra redirect URI theo danh sách được phép.

### 10.2. Không đưa quyền quản trị vào trình duyệt

Một ứng dụng không cần nhúng management token hay tài khoản quản trị chỉ để người dùng đổi thông tin cá nhân. Giao diện tài khoản tích hợp sử dụng luồng và API tự phục vụ tương ứng, không phải là lý do cấp quyền gọi Admin REST API cho mọi người dùng.

Nếu xây giao diện tự phục vụ riêng, đội phát triển phải lựa chọn API được hỗ trợ, xác định đầy đủ quyền, xử lý xác thực và kiểm tra giới hạn đối tượng. Việc sao chép một HTTP request nội bộ từ công cụ phát triển của trình duyệt không tạo thành hợp đồng API ổn định cho các lần nâng cấp.

### 10.3. Không nhúng tùy tiện bằng iframe

Ưu tiên điều hướng tới trang tài khoản theo thiết kế của hệ thống. Nhúng bằng iframe có thể gặp hạn chế về frame policy, cookie và trải nghiệm xác thực; đồng thời cần xét nguy cơ thao túng giao diện. Không gỡ bỏ cơ chế bảo vệ trình duyệt chỉ để làm một cách nhúng hoạt động mà chưa đánh giá thiết kế.

## 11. Bảo vệ và tùy biến Account Console

### 11.1. Tự phục vụ là một bề mặt nhạy cảm

Cần bảo vệ Account Console như một phần của hệ thống danh tính:

- Phục vụ qua HTTPS và cấu hình hostname, proxy header đúng với topology triển khai.
- Giữ redirect URI, nguồn truy cập và cấu hình client trong phạm vi cần thiết.
- Áp dụng chính sách xác thực và xác thực lại phù hợp với các hành động nhạy cảm.
- Kiểm soát quyền ghi thuộc tính ở máy chủ.
- Theo dõi thay đổi credential, liên kết và hồ sơ có ý nghĩa bảo mật.

Không mặc định mọi hành động đều yêu cầu nhập lại mật khẩu chỉ vì người dùng đang ở trang tài khoản. Cần kiểm thử điểm nào thực sự yêu cầu xác thực gần đây, yếu tố nào được sử dụng và hành vi khi phiên đã cũ. Với người dùng đăng nhập qua IdP, chính sách còn phải tương thích với phương thức xác thực có sẵn của họ.

### 11.2. Tùy biến giao diện không thay thế chính sách

Có thể điều chỉnh nhận diện thương hiệu, bản dịch và cách giải thích chức năng bằng cơ chế theme phù hợp. Tuy nhiên:

- Xóa nút khỏi giao diện không thu hồi quyền ở máy chủ.
- Đổi nhãn không làm thay đổi hành vi API.
- Thêm trường nhập không tự tạo ra chính sách lưu trữ và phân quyền an toàn.
- Đưa mã theo dõi bên thứ ba vào trang tài khoản có thể làm tăng phạm vi tiếp cận dữ liệu nhạy cảm.

Theme cần tương thích với phiên bản Keycloak được nâng cấp. Sau nâng cấp, phải kiểm tra cả chức năng lẫn cách giao diện diễn đạt các thao tác nhạy cảm, đặc biệt là quản lý credential và phiên.

### 11.3. Ghi nhận sự kiện có chọn lọc

Tùy cấu hình event và hệ thống quan sát, có thể theo dõi thay đổi hồ sơ, credential, liên kết và hoạt động đăng nhập. Không giả định mọi thay đổi từ Account Console đều được ghi dưới dạng admin event; tự phục vụ và thao tác quản trị có ngữ cảnh khác nhau.

Chỉ ghi dữ liệu cần thiết để điều tra và vận hành. Không ghi password, OTP, bí mật đăng ký, token hay thông tin credential nhạy cảm vào log. Phân quyền truy cập log và thời hạn lưu giữ phải phù hợp với mục đích sử dụng.

## 12. Ví dụ thiết kế cho nền tảng đào tạo nhiều tổ chức

Nền tảng có hai nhóm người dùng:

- Học viên cá nhân dùng tài khoản cục bộ hoặc IdP xã hội.
- Nhân viên công ty dùng IdP doanh nghiệp, với mã tổ chức do hệ thống cấp phát quản lý.

Một thiết kế tự phục vụ phù hợp:

| Chức năng | Học viên cá nhân | Nhân viên công ty |
|---|---|---|
| Sửa tên hiển thị | Cho phép theo chính sách hồ sơ | Theo quyết định trường nào lấy từ nguồn công ty |
| Đổi email | Có quy trình xác minh phù hợp | Chuyển tới nguồn công ty nếu email thuộc nguồn đó |
| Quản lý mật khẩu cục bộ | Cho tài khoản có phương thức này | Không tự thêm nếu tổ chức yêu cầu chỉ dùng IdP |
| Thêm phương thức MFA | Theo chính sách realm | Theo yêu cầu của tổ chức và nguồn xác thực |
| Sửa mã tổ chức | Không | Không |
| Gỡ liên kết IdP công ty | Không áp dụng hoặc theo chính sách | Hạn chế theo chính sách đăng nhập công ty |
| Xem và kết thúc phiên | Trong phạm vi được cung cấp | Trong phạm vi được cung cấp |
| Đóng tài khoản | Quy trình cá nhân đã xác định | Phối hợp quản trị tổ chức và nguồn cấp phát |

Khi một học viên đổi tên, ứng dụng cập nhật cách hiển thị mà không đổi khóa sở hữu dữ liệu. Khi một nhân viên rời công ty, việc thu hồi tư cách tổ chức phải đi từ hệ thống có thẩm quyền; không chờ người đó tự gỡ liên kết trong Account Console.

Nếu nhiều tổ chức dùng chung realm, Account Console không tự tạo ranh giới tenant cho mọi thuộc tính tùy chỉnh. Các trường có thể ảnh hưởng đến tenant, role hoặc group phải được quản lý bằng chính sách cấp quyền đáng tin cậy và không được mở cho tự sửa.

## 13. Kiểm tra trước khi mở cho người dùng

Nên kiểm tra trên cấu hình tương đương môi trường thật, với tài khoản thử nghiệm đại diện cho các nguồn danh tính khác nhau.

| Tình huống | Kết quả cần xác nhận |
|---|---|
| Người chưa đăng nhập mở Account Console | Đi qua luồng xác thực đúng realm |
| Người dùng sửa tên hợp lệ | Lưu thành công và ứng dụng cập nhật theo cơ chế đã định |
| Gửi trực tiếp yêu cầu sửa thuộc tính chỉ dành cho quản trị | Máy chủ từ chối hoặc không chấp nhận thay đổi trái quyền |
| Người dùng thay email | Trạng thái xác minh và khả năng đăng nhập theo đúng chính sách |
| Người dùng LDAP sửa trường chỉ đọc | Không ghi sai nguồn; có thông báo phù hợp |
| Đổi mật khẩu | Chính sách mật khẩu và tác động phiên đúng mong muốn |
| Thêm và xóa credential MFA | Đúng quyền, đúng mức xác thực và có đường khôi phục phù hợp |
| Gỡ liên kết đăng nhập | Không tạo đường vượt chính sách và không gây kết quả ngoài dự kiến |
| Đăng xuất một phiên | Kết quả tại Keycloak và ứng dụng được xác nhận riêng |
| Dùng access token cũ sau logout | Hành vi khớp với thiết kế thời hạn và thu hồi |
| Tài khoản không có quyền tự phục vụ cần thiết | Chức năng được bảo vệ cả ở giao diện và máy chủ |
| Hai người dùng cùng realm | Người này không đọc hoặc sửa tài nguyên tự phục vụ của người kia |
| Hai tenant dùng chung realm | Thuộc tính tự sửa không cho phép chuyển tenant hoặc nâng quyền |
| Nâng cấp Keycloak hoặc đổi theme | Các luồng tài khoản quan trọng vẫn hoạt động và hiển thị đúng |

## 14. Các lỗi thiết kế thường gặp

**Cho phép sửa thuộc tính dùng để cấp quyền.** Một trường tùy chỉnh bị coi là hồ sơ thông thường nhưng lại được mapper đưa vào claim quản trị. Cần phân loại dữ liệu theo mức tin cậy và khóa quyền sửa tại máy chủ.

**Dùng email làm khóa tài khoản.** Khi đổi email hoặc email được tái sử dụng, dữ liệu có thể bị tách nhầm hoặc gắn sang người khác. Dùng định danh chủ thể phù hợp và quản lý email như một thuộc tính có thể thay đổi.

**Bảo vệ bằng cách giấu menu.** Người dùng vẫn có thể gửi yêu cầu trực tiếp. Quyền phải được kiểm tra ở phía máy chủ.

**Cấp quyền Admin API để sửa hồ sơ cá nhân.** Điều này mở rộng quá mức quyền của trình duyệt hoặc ứng dụng. Dùng cơ chế tự phục vụ phù hợp và giữ quyền quản trị cho tác vụ quản trị.

**Cho rằng logout là thu hồi tức thì mọi token.** Cần xác nhận tác động tới access token, refresh token, phiên ngoại tuyến và cookie ứng dụng theo thiết kế thực tế.

**Cho phép gỡ đường đăng nhập cuối cùng mà không có phương án phục hồi.** Cần thiết kế chính sách credential, liên kết và hỗ trợ như một chuỗi thống nhất.

**Hứa xóa toàn bộ dữ liệu khi chỉ xóa tài khoản Keycloak.** Cần điều phối với ứng dụng và mô tả đúng tiến trình xử lý dữ liệu.

Account Console phát huy giá trị khi người dùng có thể tự thực hiện các thay đổi hợp lệ, hiểu tác động của từng thao tác và được bảo vệ khỏi việc vô tình làm mất khả năng truy cập. Nền tảng IAM chịu trách nhiệm duy trì ranh giới quyền, nguồn dữ liệu có thẩm quyền và sự nhất quán giữa hồ sơ, credential, phiên cùng các ứng dụng sử dụng danh tính.