# Required actions cho xác minh email hoặc cập nhật hồ sơ

Một người dùng có thể nhập đúng mật khẩu nhưng vẫn cần hoàn tất bước bổ sung trước khi tiếp tục vào ứng dụng. Keycloak biểu diễn nhiều bước như vậy bằng required actions: hành động bắt buộc trong vòng đời tài khoản hoặc quá trình đăng nhập. Xác minh email và cập nhật hồ sơ là hai trường hợp thường gặp.

Required action giúp gắn một yêu cầu vào đúng ngữ cảnh danh tính. Nó không thay thế việc kiểm tra quyền ở API, không tự thu hồi mọi token đã cấp và cũng không phải cách bỏ qua một schema hồ sơ đang cấu hình sai. Bài học giải thích cách kích hoạt, thực thi và kiểm chứng các hành động này trong một realm ứng dụng.

## 1. Required action nằm ở đâu trong luồng?

Trong một luồng đăng nhập tương tác thông thường, người dùng xác thực trước, sau đó hoàn thành những hành động bắt buộc còn thiếu. Khi các điều kiện được đáp ứng, Keycloak mới tiếp tục phản hồi giao thức theo transaction đó.

```mermaid
flowchart TB
    Start[Ứng dụng khởi tạo đăng nhập]
    Auth[Người dùng hoàn tất các bước xác thực]
    Check{Còn hành động bắt buộc?}
    Profile[Cập nhật hoặc xác nhận hồ sơ]
    Email[Xác minh email]
    Continue[Tiếp tục luồng và trở về client theo giao thức]
    Start --> Auth
    Auth --> Check
    Check -->|Có: dữ liệu hồ sơ| Profile
    Check -->|Có: email| Email
    Profile --> Check
    Email --> Check
    Check -->|Không| Continue
```

Sơ đồ thể hiện ý nghĩa, không cam kết mọi realm luôn thực thi các hành động theo đúng một thứ tự cố định. Thứ tự và điều kiện phụ thuộc cấu hình provider, flow và phiên bản.

Required action khác với bước xác thực mật khẩu hoặc MFA trong authentication flow. Một bên chứng minh chủ thể bằng phương thức xác thực; bên kia buộc chủ thể hoàn thành một yêu cầu tài khoản trong ngữ cảnh được hỗ trợ. Hai cơ chế có thể phối hợp nhưng không có cùng vai trò.

## 2. Những hành động liên quan đến bài học

| Hành động | Mục tiêu | Điều cần chuẩn bị |
| --- | --- | --- |
| `VERIFY_EMAIL` | Xác minh khả năng kiểm soát địa chỉ email | Email đúng, SMTP, URL công khai và hành động có hiệu lực |
| `UPDATE_PROFILE` | Yêu cầu người dùng cập nhật hồ sơ theo khả năng được cung cấp | Trường dữ liệu, quyền sửa và validation phù hợp |
| Verify Profile hoặc cơ chế tương đương ở phiên bản hỗ trợ | Kiểm tra hồ sơ còn phù hợp với yêu cầu hiện tại | Schema User Profile và điều kiện đánh giá rõ ràng |

Tên hiển thị và tập hành động có thể khác theo phiên bản. Các định danh đưa vào API phải là định danh mà triển khai thực tế hỗ trợ và đã bật khi cần.

`UPDATE_PROFILE` và cơ chế kiểm tra hồ sơ động không nên được coi là một hành động giống nhau trong mọi phiên bản. Một hành động có thể được gán tường minh, trong khi một cơ chế khác đánh giá dữ liệu và schema để quyết định có cần yêu cầu cập nhật hay không.

## 3. Những cách làm phát sinh required action

### 3.1. Gán trực tiếp cho một user

Quản trị viên có thể thêm required action vào tài khoản cụ thể theo giao diện hoặc Admin REST API được hỗ trợ.

Ví dụ, sau một đợt rà soát dữ liệu, tài khoản `learner01` cần xác minh email. Gán `VERIFY_EMAIL` cho user đó cho phép xử lý theo phạm vi cá nhân thay vì thay chính sách của toàn realm.

### 3.2. Đặt làm hành động mặc định

Trong phần cấu hình required actions của realm, một provider có thể có trạng thái enabled và default action theo phiên bản.

Cần phân biệt:

- **Enabled:** hành động được bật để có thể sử dụng theo cơ chế tương ứng.
- **Default action:** được áp dụng theo cơ chế mặc định, thường liên quan tài khoản mới và luồng cấp phát được hỗ trợ.

Bật default action không phải thao tác gán hàng loạt cho mọi user hiện có. Cần kiểm tra riêng các đường tạo user: tự đăng ký, quản trị tạo mới, import hoặc liên kết nguồn ngoài.

### 3.3. Phát sinh từ chính sách realm hoặc hồ sơ

Yêu cầu xác minh email của realm hoặc một schema User Profile có thuộc tính bắt buộc có thể làm phát sinh bước xử lý khi điều kiện tương ứng chưa được đáp ứng.

Do đó, một user không có mục hiển thị trong danh sách required actions tĩnh chưa chắc không còn yêu cầu động. Cần chạy luồng thực tế và đối chiếu trạng thái dữ liệu cùng cấu hình.

### 3.4. Gửi email yêu cầu thực hiện hành động

Quản trị viên có thể gửi một email hành động bằng API hoặc chức năng giao diện tương ứng. Đây là cách dẫn người dùng vào một luồng có thời hạn để thực hiện các việc được yêu cầu.

Gửi email thành công không đồng nghĩa người dùng đã hoàn thành hành động. Cần xác nhận trạng thái sau khi người dùng thực hiện.

## 4. Chuẩn bị realm lab

Ví dụ dùng:

```text
Realm: workforce-lab
User: learner01
Client: lab-web
Issuer: https://id.auth-lab.test:8443/realms/workforce-lab
Redirect URI: https://app.auth-lab.test:3443/callback
```

Chuẩn bị:

- Client có luồng đăng nhập tương tác đang hoạt động.
- User có credential phù hợp.
- Hồ sơ trình duyệt người dùng tách khỏi hồ sơ quản trị.
- Một hộp thư lab nhận được thư.
- SMTP và hostname HTTPS đã được kiểm tra.
- Schema User Profile đủ rõ để người dùng có thể hoàn thành các trường cần sửa.

Không dùng một địa chỉ email giả không nhận được thư để đánh giá luồng xác minh. Không thay đổi user thật hoặc flow quản trị nền tảng chỉ để thử hành động của bài.

## 5. Gán hành động trong Admin Console

### 5.1. Kiểm tra provider

Trong phần xác thực hoặc required actions của realm:

1. Xác nhận đang ở `workforce-lab`.
2. Xem hành động cần dùng có được phiên bản cung cấp không.
3. Kiểm tra trạng thái enabled và cấu hình liên quan.
4. Không đặt làm mặc định toàn realm nếu mục tiêu chỉ là một user lab.

### 5.2. Gán cho user cụ thể

Mở `learner01` và tìm trường tương tự `Required user actions`:

1. Ghi nhận các hành động đang có.
2. Thêm hành động cần kiểm tra.
3. Giữ lại những hành động khác vẫn cần thiết.
4. Lưu rồi đọc lại trạng thái.

Nếu chỉ muốn thử xác minh email, thêm `VERIFY_EMAIL`. Nếu muốn thử cập nhật hồ sơ, chọn hành động tương ứng theo phiên bản và schema.

Không xóa toàn bộ danh sách required actions để làm cho đăng nhập hết bị chặn. Có thể có yêu cầu đổi mật khẩu hoặc hoàn tất bảo vệ tài khoản được gán từ một quy trình khác.

## 6. Gán bằng Admin REST API có đối soát

Đọc user trước:

```http
GET /admin/realms/workforce-lab/users/<user-id> HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
```

Một phần biểu diễn liên quan có thể là:

```json
{
  "requiredActions": ["VERIFY_EMAIL", "UPDATE_PROFILE"]
}
```

Đây là minh họa trạng thái mong muốn của danh sách, không phải chỉ dẫn gửi đè lên mọi user. Khi cập nhật qua endpoint user, phải giữ các hành động còn cần thiết và tuân theo hợp đồng của phiên bản đang dùng.

Logic của automation nên gồm:

```text
Đọc đúng User ID trong đúng realm
    -> Đọc các hành động hiện tại
    -> Hợp nhất hành động mới, không thêm trùng
    -> Cập nhật theo API được hỗ trợ
    -> Đọc lại và xác nhận
```

Cần xử lý thay đổi đồng thời. Nếu một quy trình khác vừa thêm yêu cầu bảo vệ tài khoản, không dùng bản danh sách cũ để vô tình xóa yêu cầu đó.

## 7. Thực hành xác minh email

### 7.1. Chuẩn bị trạng thái

User cần có email đúng và trạng thái xác minh phù hợp với kịch bản. Để kiểm tra đường chưa xác minh, dùng user lab chưa được đánh dấu email verified.

Không đánh dấu verified bằng tay rồi kết luận required action đã hoạt động. Đó là thay đổi quản trị trạng thái, không phải bằng chứng người dùng đã nhận và sử dụng liên kết.

### 7.2. Khởi tạo một lần đăng nhập mới

Dùng hồ sơ người dùng mở ứng dụng và bắt đầu đăng nhập. Sau khi xác thực, quan sát yêu cầu xác minh email theo flow.

Kiểm tra:

- Trang hướng dẫn nhắc đúng địa chỉ theo chính sách hiển thị.
- Có khả năng gửi thư theo cấu hình.
- Thư tới hộp thư lab.
- Link sử dụng đúng hostname HTTPS và realm.
- Link còn hiệu lực khi mở.

### 7.3. Hoàn tất và đọc lại trạng thái

Sau khi người dùng sử dụng link hợp lệ:

- Xác nhận trạng thái email đã xác minh của đúng user.
- Xác nhận yêu cầu tương ứng đã được xử lý theo cơ chế của phiên bản.
- Kiểm tra người dùng tiếp tục luồng hoặc nhận thông báo hoàn tất phù hợp.
- Thử một lần đăng nhập mới để bảo đảm không bị lặp bước ngoài dự kiến.

Email đã xác minh chỉ chứng minh quyền kiểm soát địa chỉ trong ngữ cảnh đó. Nó không tự chứng minh danh tính pháp lý, tư cách nhân viên hay việc đã hoàn tất MFA.

### 7.4. Khi email thay đổi

Nếu email được sửa trước khi hành động hoàn tất, cần kiểm tra link cũ và trạng thái mới được xử lý đúng chính sách. Link liên quan địa chỉ cũ không được trở thành lý do coi một địa chỉ mới chưa được chứng minh là đáng tin.

Với user liên kết identity provider hoặc LDAP, xác định nguồn nào sở hữu email và trạng thái xác minh. Nếu tin trạng thái do nguồn ngoài cung cấp, phải có cơ sở tin cậy và cấu hình ánh xạ tương ứng.

## 8. Thực hành cập nhật hồ sơ

### 8.1. Chọn một yêu cầu mà user có thể hoàn thành

Ví dụ, yêu cầu người dùng bổ sung một trường liên lạc hoặc tên còn thiếu. Trước khi gán hành động, kiểm tra:

- Trường có trong schema User Profile.
- Ngữ cảnh user được xem và sửa theo chính sách.
- Dữ liệu không bị provider bên ngoài đặt chỉ đọc theo cách mâu thuẫn.
- Validation có thể được người dùng đáp ứng.
- Thông báo lỗi đủ rõ để sửa đầu vào.

Nếu một thuộc tính chỉ admin được sửa nhưng lại bắt buộc user tự cung cấp trong bước này, luồng có thể bị mắc kẹt. Cần cấp phát dữ liệu qua đúng nguồn hoặc đổi quy trình.

### 8.2. Quan sát form và validation

Đăng nhập bằng một transaction mới. Khi form cập nhật xuất hiện:

1. Kiểm tra chỉ có những trường thuộc phạm vi user được phép thao tác.
2. Thử một giá trị sai có kiểm soát để xem validation phía server.
3. Nhập giá trị hợp lệ.
4. Hoàn tất hành động.
5. Đọc lại hồ sơ để xác nhận dữ liệu thực sự đã được lưu.

Một form không còn hiển thị chưa đủ chứng minh dữ liệu đúng. Giá trị có thể được chuẩn hóa, bị provider ghi đè hoặc chưa nằm ở nguồn mà ứng dụng sử dụng.

### 8.3. Verify Profile và schema thay đổi

Ở phiên bản có cơ chế kiểm tra hồ sơ theo schema, việc thêm thuộc tính bắt buộc có thể làm những user cũ cần bổ sung dữ liệu khi đi qua luồng tương ứng.

Điều này hữu ích khi triển khai một yêu cầu hồ sơ mới, nhưng cần kế hoạch chuyển đổi. Không chỉ kiểm tra bằng user mới đã đủ mọi trường rồi kết luận các tài khoản cũ không bị ảnh hưởng.

## 9. Gửi email thực hiện nhiều hành động

Admin REST API có endpoint dạng:

```text
PUT /admin/realms/{realm}/users/{user-id}/execute-actions-email
```

Một request minh họa:

```http
PUT /admin/realms/workforce-lab/users/<user-id>/execute-actions-email?client_id=lab-web&redirect_uri=https%3A%2F%2Fapp.auth-lab.test%3A3443%2Fcallback&lifespan=900 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-access-token>
Content-Type: application/json

["VERIFY_EMAIL", "UPDATE_PROFILE"]
```

Các giá trị phải phù hợp với phiên bản, provider đã bật, user và chính sách của môi trường. `lifespan` trong ví dụ diễn đạt thời hạn theo đơn vị endpoint yêu cầu; với endpoint này là số giây, nên `900` tương ứng 15 phút.

Cần kiểm tra:

- `client_id` là client dự kiến.
- Redirect URI thuộc danh sách client cho phép.
- URL query được encode đúng.
- Hộp thư user nhận được thư.
- Các hành động yêu cầu có thể hoàn tất trong môi trường.

Không chuyển tiếp một redirect URI bất kỳ do người gọi không tin cậy cung cấp vào công cụ quản trị. Quy trình gửi email cũng cần kiểm soát đích trở về.

### 9.1. Danh sách hành động không phải một flow tùy ý

Không dùng vị trí trong mảng request làm bảo đảm rằng mọi phiên bản sẽ thực thi đúng một thứ tự do mình suy ra. Thứ tự thực tế còn phụ thuộc cơ chế required action và các điều kiện liên quan.

Nếu cập nhật hồ sơ có thể thay email, cần kiểm tra quan hệ giữa cập nhật và xác minh. Mục tiêu cuối cùng là email hiện tại có trạng thái đúng và hồ sơ thỏa schema, không phải chỉ nhìn thấy hai màn hình theo thứ tự mong muốn.

### 9.2. Email hành động là một đầu vào nhạy cảm

Link có thể cho phép người nhận thực hiện hành động trong thời hạn và ngữ cảnh được cấp. Bảo vệ nó khỏi log, công cụ phân tích hoặc kênh chia sẻ ngoài phạm vi.

Không tự kéo thời hạn lên rất dài để tránh hỗ trợ gửi lại. Cần chọn thời gian phù hợp với độ trễ nhận thư và mức rủi ro của hành động.

## 10. Required action không thay thế thu hồi phiên và token

Gán một required action không nên được coi là cách bảo đảm user đang dùng API sẽ lập tức bị chặn. Cần phân biệt:

| Đường đi | Điều phải kiểm chứng |
| --- | --- |
| Đăng nhập tương tác mới | Hành động được đánh giá và yêu cầu đúng |
| Phiên SSO đã tồn tại | Khi nào flow thực sự đánh giá lại điều kiện |
| Refresh token | Hành vi theo chính sách và loại token của triển khai |
| API xác minh JWT cục bộ | Token đã cấp có thể tiếp tục theo hạn và cơ chế thu hồi được thực thi |
| Client Credentials | Là danh tính dịch vụ, không phải form hành động của người dùng thông thường |
| Luồng không có trình duyệt tương tác | Không mặc định có khả năng hiển thị hoặc hoàn tất form required action |

Nếu mục tiêu là thu hồi quyền tức thời hoặc yêu cầu mọi người dùng xác thực lại, cần thiết kế riêng với phiên, token, client và API. Không thêm `UPDATE_PROFILE` rồi suy rằng mọi request hiện tại sẽ bị Keycloak chặn.

Tương tự, luồng đưa mật khẩu trực tiếp vào token endpoint không phải cách phù hợp để hoàn tất những bước tương tác như xác minh email hoặc cập nhật hồ sơ. Cần dùng luồng được hỗ trợ cho mục tiêu tương ứng.

## 11. Chẩn đoán vòng lặp hoặc hành động không xuất hiện

### User đăng nhập nhưng không thấy hành động

Kiểm tra đúng realm, đúng user, hành động đã được gán hoặc điều kiện động có thực sự phát sinh không. Xem provider có được bật, trạng thái hồ sơ đã thỏa chưa và lần thử có đi qua flow tương tác cần kiểm tra không.

### Hành động cứ xuất hiện lại

Đối chiếu dữ liệu sau khi lưu, required actions còn tồn tại và schema hiện tại. Nguồn liên kết có thể ghi đè dữ liệu, hoặc một tác vụ tự động có thể liên tục gán lại hành động.

### Form yêu cầu một trường user không được sửa

Rà soát permissions của User Profile, required rule và nguồn dữ liệu. Sửa sự mâu thuẫn ở quy trình; không mở quyền sửa các thuộc tính ảnh hưởng phân quyền chỉ để thoát form.

### Link xác minh hoặc email hành động không dùng được

Kiểm tra thời hạn, hostname, realm, trạng thái user, email hiện tại và việc hành động đã được xử lý trước đó. Dùng kết quả lỗi và log có kiểm soát, không gửi nguyên link vào một kênh hỗ trợ công khai.

### Thư không tới

Phân biệt lỗi kết nối SMTP, xác thực gửi thư, chính sách người gửi và việc hộp thư chặn hoặc phân loại thư. Gửi thành công ở tầng SMTP không chứng minh người dùng đã nhìn thấy thư.

### Đã xóa hành động nhưng luồng vẫn yêu cầu bổ sung hồ sơ

Có thể yêu cầu đến từ schema hoặc cơ chế kiểm tra động, không chỉ danh sách tĩnh trên user. Kiểm tra cả hai lớp.

### Đã hoàn thành nhưng ứng dụng vẫn báo chưa đủ thông tin

Kiểm tra ứng dụng đang dùng token mới hay claim cũ và mapper có phát hành trường cần thiết không. Lưu dữ liệu hồ sơ không tự sửa nội dung token đã cấp trước đó.

## 12. Ma trận kiểm thử

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| User chưa xác minh, có `VERIFY_EMAIL` | Được dẫn qua hành động phù hợp |
| User hoàn tất link hợp lệ | Trạng thái đúng của đúng tài khoản được cập nhật |
| Link đã hết hạn | Không hoàn tất như một link còn hiệu lực |
| Email thay đổi trước khi hoàn tất | Không nhầm bằng chứng của địa chỉ cũ với địa chỉ mới |
| Hồ sơ thiếu trường user được sửa | Có thể bổ sung và hoàn tất |
| Giá trị hồ sơ sai định dạng | Server không chấp nhận dữ liệu sai |
| Trường bắt buộc chỉ admin được sửa | Phát hiện mâu thuẫn và xử lý quy trình trước khi áp dụng rộng |
| User đã đáp ứng điều kiện | Không bị lặp lại yêu cầu ngoài chính sách |
| Có hành động khác đã gán | Thêm yêu cầu mới không làm mất yêu cầu cũ |
| User cũ sau khi schema thay đổi | Được xử lý theo kế hoạch chuyển đổi |
| Email hành động có redirect không được phép | Không chuyển về đích ngoài chính sách |
| API đang giữ access token cũ | Hành vi đúng thời hạn và cơ chế thu hồi đã thiết kế |

Ghi nhận mã truy vết, trạng thái hành động và dữ liệu kiểm chứng cần thiết. Không đưa password, token, cookie hoặc link hành động nguyên bản vào báo cáo chia sẻ.

## 13. Triển khai rộng cho nhiều tài khoản

Khi cần yêu cầu nhiều user xác minh hoặc bổ sung hồ sơ:

1. Xác định tập user và nguồn dữ liệu chính xác.
2. Kiểm tra SMTP, khả năng nhận thư và kênh hỗ trợ.
3. Đánh giá user nào có dữ liệu chỉ đọc hoặc không thể tự hoàn tất.
4. Thử trên một nhóm đại diện trong môi trường thích hợp.
5. Gán hành động mà vẫn giữ các yêu cầu đang tồn tại.
6. Theo dõi số người đã hoàn tất, còn chờ và gặp lỗi.
7. Xử lý các trường hợp ngoại lệ theo quy trình có thẩm quyền.

Không coi việc gửi hết một đợt email là kết thúc triển khai. Kết quả cần là người dùng thực sự đạt trạng thái hồ sơ hoặc xác minh mong muốn mà không bị mắc kẹt trong flow.

## 14. Tiêu chí hoàn thành

Người học cần chứng minh được:

- Hành động được chọn đúng mục đích và được phiên bản cung cấp.
- Phân biệt enabled, default action, gán theo user và điều kiện động.
- User có thể hoàn tất xác minh email hoặc cập nhật hồ sơ trong flow tương tác.
- Schema và quyền sửa không tạo yêu cầu bất khả thi.
- Link hành động có thời hạn, đúng realm và đích trở về hợp lệ.
- Trạng thái sau hành động được đọc lại và không làm mất yêu cầu bảo vệ khác.
- Phiên và token đã tồn tại được đánh giá riêng với mục tiêu thu hồi truy cập.

Required actions hữu ích khi một điều kiện tài khoản cần được hoàn tất trước khi tiếp tục. Khi kết hợp đúng với SMTP, User Profile và vòng đời phiên, chúng tạo một quy trình có thể kiểm chứng thay vì chỉ thêm một cờ “bắt buộc” vào user rồi chờ hệ thống tự xử lý mọi trường hợp.