# Post Login Flow và bước xác thực bổ sung

Người dùng đã đăng nhập thành công ở IdP bên ngoài, nhưng ứng dụng nội bộ cần thêm một bằng chứng xác thực do tổ chức kiểm soát. Chẳng hạn, tài khoản đối tác được xác thực qua IdP riêng rồi phải dùng OTP hoặc một phương thức được chấp nhận tại Keycloak trước khi tiếp tục.

**Post Login Flow** cho phép gắn các bước bổ sung sau lần xác thực qua một identity provider. Đây là một điểm kiểm soát trong đường đăng nhập qua broker, với phạm vi cần hiểu rõ: nó không tự chạy ở mọi HTTP request và không tự thay thế chính sách phiên, step-up hay phân quyền của ứng dụng.

Bài này thuộc chương Identity brokering của nền tảng quản lý danh tính tập trung Keycloak. Nội dung áp dụng cho ứng dụng dùng OIDC hoặc SAML, độc lập với ngôn ngữ lập trình và framework phía ứng dụng.

## 1. Post Login Flow nằm ở đâu?

Một lần đăng nhập qua broker có thể được hình dung như sau:

```mermaid
flowchart TD
    A[Ứng dụng bắt đầu đăng nhập qua Keycloak] --> B[Chuyển tới IdP ngoài]
    B --> C[IdP xác thực và trả kết quả]
    C --> D[Keycloak kiểm tra phản hồi giao thức]
    D --> E{Đã có liên kết danh tính?}
    E -->|Chưa| F[First Broker Login Flow]
    E -->|Có| G[Chọn tài khoản đã liên kết]
    F --> H[Post Login Flow nếu được cấu hình]
    G --> H
    H --> I[Các bước còn lại và required actions theo luồng]
    I --> J[Hoàn tất và trả kết quả cho ứng dụng nếu đủ điều kiện]
```

Sơ đồ mô tả vị trí trách nhiệm, không liệt kê mọi bước xử lý nội bộ của Keycloak. Nếu First Broker Login Flow không hoàn tất, không được coi rằng người dùng đã có quyền đi tiếp chỉ vì upstream xác thực thành công.

Keycloak mô tả Post Login Flow là nơi thực hiện hành động xác thực bổ sung sau đăng nhập qua provider, đồng thời có ví dụ bắt buộc OTP tại [Server Administration Guide: Post login flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_post_login_flow).

### Phân biệt các thành phần liên quan

| Thành phần | Câu hỏi chính |
|---|---|
| Kiểm tra phản hồi OIDC/SAML | Kết quả từ IdP ngoài có hợp lệ trong quan hệ tin cậy này không? |
| First Broker Login Flow | Danh tính chưa liên kết sẽ được tạo mới hoặc gắn vào tài khoản nào? |
| Post Login Flow | Sau lần xác thực qua provider này, cần thêm bước nào? |
| Required action | Tài khoản còn hành động bắt buộc nào phải hoàn tất? |
| Browser flow | Yêu cầu đăng nhập qua trình duyệt được xử lý bằng những đường nào? |
| Chính sách step-up | Ngữ cảnh hiện tại đã đạt mức xác thực mà client hoặc thao tác yêu cầu chưa? |
| Phân quyền ứng dụng | Danh tính đã xác thực được làm gì với tài nguyên này? |

Tạo đúng tài khoản không chứng minh đã hoàn tất MFA. Hoàn tất một bước OTP cũng không tự cấp role quản trị hoặc quyền truy cập tenant.

## 2. Khi nào nên dùng bước bổ sung?

Các tình huống phù hợp gồm:

- Một IdP ngoài chỉ cung cấp mức xác thực mà tổ chức chưa coi là đủ cho ứng dụng nội bộ.
- Tổ chức muốn giữ một yếu tố xác thực bổ sung dưới quyền quản lý của mình.
- Các provider có mức tin cậy khác nhau và cần chính sách bổ sung riêng.
- Đăng nhập qua provider phải đi qua một bước xác thực mà browser flow hiện tại không bao phủ.

Ví dụ chính sách:

| Provider | Mức tin cậy được tổ chức chấp nhận | Chính sách bổ sung minh họa |
|---|---|---|
| IdP đối tác | Đủ xác nhận tài khoản đối tác | Yêu cầu phương thức bổ sung tại Keycloak |
| IdP doanh nghiệp | Có hợp đồng mức bảo đảm và tín hiệu được kiểm chứng | Áp dụng chính sách theo mức bảo đảm thực tế |
| Provider xã hội | Phù hợp cho tài khoản thông thường | Không tự cấp quyền đặc biệt; yêu cầu bổ sung khi chính sách cần |

Bảng này là thiết kế minh họa. Không suy mức tin cậy từ tên thương hiệu provider. Cùng một IdP có thể cho phép nhiều phương thức, nhiều tenant hoặc nhiều mức xác thực khác nhau.

### Không đặt mọi nhu cầu vào một flow

Một thông báo điều khoản, một biểu mẫu hoàn thiện hồ sơ hoặc yêu cầu thay credential có thể phù hợp với required action hơn. Một thao tác chuyển tiền hoặc thay tài khoản thanh toán có thể cần step-up ngay trước thao tác, kể cả người dùng đã đăng nhập từ lâu.

Post Login Flow hữu ích khi điểm kiểm soát cần gắn với lần đăng nhập qua provider. Chọn nó vì đúng thời điểm và phạm vi, không chỉ vì tên có chữ “login”.

## 3. Phạm vi “sau đăng nhập” cần hiểu chính xác

### 3.1. Mỗi lần qua provider khác mỗi lần mở ứng dụng

Giả sử người dùng đăng nhập ứng dụng A qua IdP ngoài và hoàn tất OTP tại Keycloak. Sau đó họ mở ứng dụng B khi phiên SSO Keycloak còn hợp lệ.

Keycloak có thể dùng phiên SSO để xử lý đăng nhập B mà không chuyển sang provider ngoài lần nữa. Khi không có một lần xác thực broker mới, không được kỳ vọng Post Login Flow của provider tự chạy lại chỉ vì có client khác.

```text
Lần 1:
  Ứng dụng A → Keycloak → IdP ngoài → Post Login Flow → A

Lần 2 khi SSO còn hợp lệ:
  Ứng dụng B → Keycloak → dùng phiên phù hợp → B
```

Nếu ứng dụng B cần bằng chứng mới hoặc mức xác thực cao hơn, yêu cầu đó phải được thể hiện trong chính sách đăng nhập/step-up và được kiểm tra ở ứng dụng, thay vì chỉ dựa vào việc đã cấu hình Post Login Flow.

### 3.2. Không bảo vệ các đường chưa đi qua provider

Một người dùng có thể còn đường đăng nhập cục bộ, một provider khác hoặc cơ chế phục hồi khác. Gắn flow vào provider A không tự áp dụng cùng kiểm tra cho các đường đó.

Cần lập bản đồ các đường thành công của cùng tài khoản. Một nhánh mạnh nhưng một nhánh khác bỏ qua bước bắt buộc có thể làm chính sách tổng thể yếu hơn dự kiến.

### 3.3. Thay flow không tự hủy token đang lưu hành

Nếu hôm nay mới bật bước OTP, người dùng đã có phiên hoặc access token từ trước không tự được yêu cầu OTP ngay ở từng API request. Cần đánh giá chính sách phiên, thời hạn token và kế hoạch triển khai nếu muốn mức bảo đảm mới áp dụng sớm.

Đây là vấn đề chuyển đổi chính sách, không phải lý do để mặc định thu hồi mọi phiên. Nhóm vận hành cần chọn cách phù hợp với yêu cầu và tác động người dùng.

## 4. Ví dụ đơn giản: bắt buộc OTP sau IdP

Với yêu cầu dùng một phương thức OTP duy nhất, một flow tối giản có thể gồm:

```text
Flow: post-partner-otp
Type: basic flow

└── OTP Form                  REQUIRED
```

Cấu trúc này là ví dụ cho môi trường thử nghiệm cần OTP. Nó không phải một tệp cấu hình import và không phải chính sách phù hợp cho mọi tổ chức.

Trong trường hợp người dùng đã có OTP hợp lệ trên tài khoản Keycloak, bước xác minh OTP được yêu cầu. Khi chưa có credential tương ứng, cấu hình REQUIRED có thể dẫn tới quy trình thiết lập OTP qua required action, như ví dụ chính thức của Keycloak. Cần bảo đảm required action, OTP policy và giao diện thực tế hỗ trợ đường đó.

### Quy trình cấu hình thử nghiệm

1. **Chuẩn bị realm và provider thử nghiệm.** Luồng OIDC/SAML cơ bản phải đăng nhập được và liên kết đúng tài khoản trước khi thêm bước bổ sung.
2. **Tạo flow riêng.** Trong Authentication → Flows, tạo basic flow với tên rõ ràng như `post-partner-otp`.
3. **Thêm OTP Form.** Đặt requirement là REQUIRED theo mục tiêu của ví dụ; kiểm tra không có nhánh thành công khác bỏ qua nó.
4. **Đối chiếu enrollment.** Kiểm tra Configure OTP, OTP policy, theme và trường hợp người dùng chưa có OTP.
5. **Bind vào provider.** Tại Identity Providers → provider cần bảo vệ, chọn flow ở trường Post Login Flow rồi lưu.
6. **Thử bằng phiên mới.** Dùng tài khoản thử nghiệm và một ngữ cảnh không bị phiên SSO cũ che mất đường broker.
7. **Thử cả trường hợp thất bại.** Nhập sai, hủy, để hết phiên và thử tài khoản chưa có OTP.
8. **Xác minh ở ứng dụng.** Chỉ nhận kết quả đăng nhập phù hợp sau khi các điều kiện bắt buộc được đáp ứng.

Tên trường và thao tác giao diện có thể thay đổi theo phiên bản. Binding ở đây thuộc provider; không nhầm với thao tác bind flow làm Browser Flow của toàn realm.

### Vì sao không sao chép nguyên browser flow?

Browser flow có thể chứa Cookie, Identity Provider Redirector, Username Password Form và các nhánh phục vụ mục đích khác. Đưa nguyên cây đó vào Post Login Flow có thể tạo đường bỏ qua kiểm tra, yêu cầu mật khẩu cục bộ không phù hợp hoặc vòng chuyển hướng lại provider.

Hãy tạo flow có nhiệm vụ rõ: người dùng đã được broker xác định, bước còn thiếu là gì? Chỉ thêm các execution phù hợp với ngữ cảnh đó và kiểm tra mọi đường thành công.

## 5. Enrollment khác xác minh một phương thức đã có

Có ít nhất ba trạng thái:

| Trạng thái | Việc hệ thống cần làm |
|---|---|
| Chưa có phương thức bổ sung | Thiết lập theo quy trình được phép hoặc từ chối/hướng dẫn enrollment |
| Đã có phương thức | Xác minh quyền kiểm soát phương thức đó |
| Mất phương thức | Chạy quy trình khôi phục với mức bảo đảm phù hợp |

Một nhánh “chỉ yêu cầu OTP nếu user đã cấu hình” không bắt buộc người chưa có OTP phải đạt cùng chính sách. Nhánh CONDITIONAL có thể bị bỏ qua chính vì người dùng chưa có phương thức.

Tài liệu về conditions của Keycloak có ví dụ điều kiện 2FA, nhánh từ chối khi chưa cấu hình và nhánh bắt buộc thiết lập OTP. Tham khảo [Authentication conditions](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/conditions.adoc).

### Rủi ro ở lần thiết lập đầu

Giả sử kẻ tấn công chỉ có khả năng đăng nhập vào tài khoản upstream của nạn nhân, còn nạn nhân chưa có phương thức bổ sung ở Keycloak. Nếu chính sách cho phép người vừa qua upstream tự đăng ký OTP mới ngay, kẻ tấn công có thể đăng ký phương thức của mình.

Hành vi đó không nhất thiết là lỗi của OTP Form: nó phản ánh chính sách tin cậy khi enrollment. Tổ chức phải quyết định bằng chứng nào được chấp nhận để gắn phương thức đầu tiên.

Các mô hình có thể gồm enrollment trước trong quy trình được kiểm soát, lời mời đã kiểm chứng, phê duyệt phù hợp hoặc bước xác minh bổ sung. Mỗi mô hình cần được thiết kế thành quy trình thực tế; không thể giải quyết bằng một label “MFA” trên giao diện.

### Khôi phục không trở thành đường vòng

Nếu người dùng chọn mất thiết bị rồi một đường khôi phục bỏ toàn bộ kiểm tra, Post Login Flow mạnh ở đường thông thường cũng không đáp ứng mục tiêu tổng thể. Thiết kế phải bao phủ gỡ phương thức, đăng ký lại, recovery code và hỗ trợ quản trị.

Không tạo mã OTP cố định hoặc cho nhân viên hỗ trợ tắt bước bắt buộc chỉ vì upstream đã đăng nhập thành công. Bất kỳ ngoại lệ nào cũng cần có căn cứ xác minh và quyền thực hiện được tổ chức xác định.

## 6. Cho phép nhiều phương thức mà vẫn giữ điều kiện bắt buộc

Một tổ chức có thể cho phép OTP hoặc WebAuthn. Bài toán không chỉ là đặt hai dòng ALTERNATIVE cạnh nhau; cần xử lý cả trường hợp chưa cấu hình phương thức nào.

Thiết kế khái niệm:

```text
Nếu có phương thức bổ sung đủ điều kiện:
    Cho chọn một trong các phương thức được chính sách chấp nhận
    Phải xác minh thành công một phương thức
Nếu chưa có:
    Bắt buộc enrollment theo quy trình được phép
    hoặc dừng và hướng dẫn quy trình enrollment riêng
Nếu có phương thức nhưng xác minh thất bại:
    Không hoàn tất đăng nhập theo nhánh yêu cầu bước bổ sung
```

Một cây có thể dùng conditional subflow và các execution thay thế, kèm nhánh riêng để thiết lập hoặc từ chối khi nhánh xác minh chưa được thực hiện. Cấu hình cụ thể phải đối chiếu khả năng của phiên bản và phương thức được dùng.

Đặc biệt tránh hai lỗi:

- **Bỏ qua khi chưa cấu hình:** điều kiện kiểm tra user configured trả false, toàn nhánh 2FA bị bỏ qua và không có nhánh enrollment/deny phía sau.
- **Có đường thay thế quá rộng:** một execution khác thành công khiến bước bổ sung không cần chạy.

Requirement được diễn giải trong ngữ cảnh cây cha–con. Một execution REQUIRED bên trong một nhánh chưa bao giờ được chạy không tạo điều kiện bắt buộc cho toàn bộ flow.

## 7. Tận dụng MFA upstream một cách có kiểm chứng

Không phải mọi provider đều cần thêm cùng một phương thức tại Keycloak. Nếu IdP ngoài đã đáp ứng chính sách, tổ chức có thể muốn sử dụng bằng chứng đó. Điều này đòi hỏi hợp đồng rõ ràng:

- Tín hiệu nào mô tả phương thức hoặc mức xác thực?
- Tín hiệu có được ký và kiểm tra trong đúng ngữ cảnh không?
- IdP nào, tenant nào được phép khẳng định tín hiệu đó?
- Mức đó có đủ cho tài khoản và thao tác đang xét không?
- Bằng chứng còn mới đến mức nào?

Trong OIDC, `acr` mô tả authentication context class, `amr` mô tả các phương thức xác thực khi được cung cấp. Với SAML, có các thông tin authentication context tương ứng. Giá trị cụ thể phải được hai bên thống nhất; chuỗi có tên giống nhau không tự có ý nghĩa bảo đảm giống nhau.

Không dùng email domain, username, một thuộc tính người dùng tự sửa hoặc tên provider làm bằng chứng thay thế cho MFA. Cũng không đánh dấu mức bảo đảm cao chỉ vì token chứa một claim do mapper chèn cố định.

Nếu dùng điều kiện bỏ bước bổ sung khi upstream đủ mạnh, phải có nhánh xử lý thiếu claim, giá trị không biết, tín hiệu hết độ mới và lỗi xác minh. Không coi trường hợp không hiểu tín hiệu là đủ điều kiện để bỏ kiểm tra.

## 8. Post Login Flow và step-up giải quyết hai thời điểm khác nhau

Ví dụ:

```text
09:00  Người dùng đăng nhập qua IdP và hoàn tất bước bổ sung.
12:00  Phiên ứng dụng còn hợp lệ.
12:05  Người dùng muốn thay thông tin thanh toán.
```

Post Login Flow đã kiểm soát lần đăng nhập lúc 09:00. Nhưng thao tác lúc 12:05 có thể yêu cầu bằng chứng mới hoặc mạnh hơn. Đó là yêu cầu về độ mới và mức xác thực tại thời điểm thao tác.

Trong OIDC, các tham số như `max_age`, `prompt` và yêu cầu authentication context có vai trò khác nhau. `max_age` giới hạn độ tuổi xác thực theo hợp đồng giao thức; `prompt=none` không cho hiển thị giao diện tương tác và có thể dẫn tới lỗi cần tương tác nếu điều kiện chưa đạt. Xem [OpenID Connect Core: Authentication Request](https://openid.net/specs/openid-connect-core-1_0.html#AuthRequest).

Không suy rằng gửi `prompt=login` luôn có nghĩa bắt buộc một yếu tố thứ hai. Tái xác thực và MFA là hai yêu cầu khác nhau. Trong hệ thống broker còn cần kiểm chứng tham số được xử lý ở phía Keycloak hay chuyển tiếp upstream thế nào.

### Yêu cầu và kết quả phải khớp nhau

Keycloak có cơ chế cấu hình level of authentication và ánh xạ ACR để hỗ trợ step-up. Tham khảo [Authentication flows: Step-up authentication](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/authentication/flows.adoc).

Một bước OTP xuất hiện không tự chứng minh token sẽ có `acr=2`, và một claim có giá trị `2` không tự chứng minh OTP đã được yêu cầu đúng đường. Cần kết nối các phần: chính sách mức xác thực, điều kiện flow, thời hạn tái sử dụng mức đó, mapper và cách client kiểm tra kết quả.

Ứng dụng phải xác minh kết quả phù hợp với yêu cầu của nó. API sử dụng loại access token dành cho mình cùng dữ liệu bảo đảm đã được thiết kế; không lấy ID token làm access token gọi API. Việc trình duyệt đã nhìn thấy màn hình OTP không phải bằng chứng API có thể tin cậy.

## 9. Phiên và trải nghiệm người dùng

### Tránh hỏi lặp không có mục đích

Nếu cả upstream và Keycloak đều yêu cầu cùng loại thao tác ở mọi lần chuyển hướng, người dùng có thể gặp nhiều màn hình mà không hiểu phần nào thuộc hệ thống nào. Cần làm rõ tổ chức đang bổ sung bảo đảm gì, chấp nhận tín hiệu upstream nào và khi nào cần kiểm tra lại.

Không giảm số màn hình bằng cách bỏ bước bắt buộc. Hãy điều chỉnh chính sách phiên và tái sử dụng bằng chứng theo yêu cầu đã được thống nhất, đồng thời đo kết quả.

### Thông báo khi hủy, sai hoặc hết hạn

Người dùng cần biết họ đang xác minh ở Keycloak, phương thức nào được chấp nhận và phải làm gì khi không thể tiếp tục. Tránh thông báo chung rằng mật khẩu IdP sai khi lỗi thực tế là bước OTP cục bộ.

Khi phiên xác thực hết hạn, hướng dẫn bắt đầu lại luồng. Không phục hồi bằng cách mở thẳng biểu mẫu cũ hoặc bỏ kiểm tra trạng thái. Không tự động thử lại liên tục khi người dùng đã hủy, vì có thể tạo vòng lặp chuyển hướng.

### Đăng xuất có nhiều lớp

Ứng dụng, Keycloak và IdP ngoài có thể có các phiên riêng. Đăng xuất khỏi một lớp chưa chắc kết thúc tất cả. Khi kiểm thử “đăng nhập mới”, cần xác định những phiên nào còn sống để biết vì sao upstream không hỏi lại hoặc Post Login Flow không được đi qua như dự kiến.

Phiên trình duyệt sạch hữu ích trong phòng thử nghiệm, nhưng kiểm thử production còn cần các tình huống SSO tồn tại, nhiều tab và chuyển giữa client. Chỉ thử chế độ riêng tư sẽ bỏ sót nhiều đường tái sử dụng phiên thực tế.

## 10. Bảo vệ và vận hành bước bổ sung

Các yếu tố vận hành ảnh hưởng trực tiếp khả năng hoàn tất flow:

| Thành phần | Điều cần quan sát |
|---|---|
| OTP policy và đồng hồ | Thuật toán, cửa sổ chấp nhận và thời gian máy chủ phù hợp |
| Credential của tài khoản | Có cấu hình, bị gỡ, thay đổi hoặc khôi phục không? |
| Theme và thiết bị | Biểu mẫu, thông báo lỗi và phương thức hỗ trợ có hoạt động không? |
| Cụm Keycloak | Trạng thái xác thực được xử lý đúng khi request đi qua nhiều node |
| Provider upstream | Lỗi xác thực ngoài được phân biệt với lỗi bước cục bộ |
| Chính sách giới hạn | Có bảo vệ đoán mã và không vô tình khóa nhầm hàng loạt không? |
| Quyền quản trị | Ai được đổi flow, gỡ credential hoặc đặt ngoại lệ? |

Không ghi secret OTP, mã người dùng vừa nhập, recovery code, token hoặc assertion đầy đủ vào log. Sự kiện vận hành chỉ cần đủ dữ liệu được phép để xác định realm, provider, client, flow, bước xử lý và loại kết quả.

Ví dụ schema quan sát do tổ chức thiết kế:

```text
realm: partners
provider_alias: partner-oidc
client: learning-web
flow: post-partner-otp
stage: supplemental-authentication
result: challenge-failed
correlation_id: broker-login-example-001
```

Đây không phải tên sự kiện mặc định của Keycloak. Khi tích hợp giám sát, phải đối chiếu event và log thực tế của phiên bản triển khai.

### Chỉ số giúp đánh giá chính sách

Nên xem số lần bắt đầu, hoàn tất, nhập sai, hủy và hết hạn của bước bổ sung; tỉ lệ người cần enrollment; thời gian hoàn tất; số lần liên hệ hỗ trợ và mức chặn nhầm.

Nếu tỉ lệ enrollment đột ngột tăng ở nhóm người dùng cũ, cần điều tra thay đổi liên kết, credential, flow hoặc nguồn user. Không tự tắt bước bảo vệ chỉ vì nó trở thành một điểm gây lỗi có thể quan sát được.

## 11. Ma trận kiểm thử bắt buộc về hành vi

Dùng realm, provider và tài khoản thử nghiệm do nhóm kiểm soát. Thử cả kết quả tại giao diện lẫn điều kiện ứng dụng nhận được.

| Tình huống | Điều phải xác minh |
|---|---|
| User đã liên kết, đã có OTP | Bước bổ sung được yêu cầu khi đi qua provider và chính sách cần |
| User mới, chưa có OTP | Enrollment hoặc từ chối đúng chính sách, không âm thầm bỏ qua |
| User có nhiều phương thức | Chỉ phương thức được chấp nhận mới có thể hoàn tất |
| Nhập sai OTP | Không nhận kết quả đăng nhập thành công qua nhánh cần bảo vệ |
| Hủy bước bổ sung | Không hoàn tất vì upstream đã xác thực trước đó |
| Phiên hết hạn giữa chừng | Có đường bắt đầu lại an toàn |
| Thử nhiều mã | Giới hạn và giám sát có hiệu lực theo thiết kế |
| Có SSO Keycloak rồi mở client khác | Hành vi tái sử dụng phiên đúng chính sách; không suy Post Flow luôn chạy |
| Chỉ có SSO upstream | Quay về Keycloak vẫn áp dụng bước bổ sung theo chính sách provider |
| Đăng nhập bằng provider khác hoặc credential cục bộ | Không xuất hiện đường vòng trái yêu cầu chung |
| Yêu cầu `prompt=none` nhưng cần tương tác | Client xử lý lỗi và chuyển sang luồng phù hợp, không lặp vô hạn |
| Claim MFA upstream thiếu hoặc không hợp lệ | Không tự bỏ bước cục bộ ngoài chính sách |
| Tài khoản bị gỡ phương thức | Đường enrollment/khôi phục vẫn đáp ứng yêu cầu |
| Thay đổi flow khi phiên cũ còn hiệu lực | Hiểu rõ phạm vi áp dụng đối với phiên/token đang tồn tại |
| Request đi qua nhiều node | Kết quả nhất quán, không mất hoặc bỏ bước xác thực |
| Thao tác nhạy cảm sau nhiều giờ | Step-up/độ mới được xử lý đúng nếu có yêu cầu |

Đối với người đã có liên kết, không chỉ thử tài khoản mới. Một flow enrollment đặt ở First Login có thể làm bài thử người mới thành công nhưng người dùng cũ chưa có phương thức lại không đi qua bước đó.

Đối với nhiều phương thức, cần thử tài khoản không có bất kỳ phương thức nào. Đó là cách quan trọng để phát hiện nhánh conditional bị bỏ qua.

## 12. Ví dụ thiết kế theo yêu cầu thực tế

Một cổng đào tạo nhận người dùng từ IdP đối tác. Hợp đồng ban đầu chỉ xác nhận danh tính ngoài, chưa đủ để tổ chức cho phép quản trị khóa học.

Nhóm thiết kế quyết định:

- Người dùng thông thường được truy cập các nội dung theo role đã cấp.
- Lần đăng nhập qua provider cần một phương thức bổ sung theo chính sách của tổ chức.
- Người chưa có phương thức phải đi qua enrollment được kiểm chứng; không được bỏ qua vì chưa cấu hình.
- Thao tác thay đổi quyền quản trị cần bằng chứng có độ mới và mức bảo đảm riêng.
- Role quản trị được cấp bởi quy trình nội bộ, không được tự suy từ việc đã hoàn tất OTP.

Post Login Flow giải quyết điểm kiểm soát sau provider. Chính sách enrollment giải quyết việc gắn phương thức. Step-up giải quyết thời điểm thực hiện thao tác nhạy cảm. Phân quyền ứng dụng quyết định hành động nào được phép. Những phần này phải phối hợp, mỗi phần có tiêu chí kiểm thử riêng.

Người học có thể tự đánh giá thiết kế bằng bốn câu hỏi: flow chạy ở đường đăng nhập nào, ai chưa có credential sẽ đi đâu, đường thành công nào có thể bỏ bước bổ sung, và ứng dụng dựa vào bằng chứng nào để chấp nhận mức xác thực. Trả lời được bằng hành vi đã kiểm thử mới chứng minh chính sách có hiệu lực.