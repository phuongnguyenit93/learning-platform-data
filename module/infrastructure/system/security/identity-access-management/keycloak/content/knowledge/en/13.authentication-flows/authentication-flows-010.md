# Ngăn cấu hình nhánh cho phép bỏ qua bước bắt buộc

Trong Keycloak, đặt một execution thành **Required** chưa đủ để chứng minh mọi lần đăng nhập đều phải qua bước đó. Execution có thể nằm trong một nhánh không được chọn, dưới một Conditional subflow bị bỏ qua, hoặc song song với một đường xác thực khác đã đủ để hoàn tất flow.

Để ngăn đường đi yếu hơn chính sách, cần đánh giá **toàn bộ những đường có thể thành công**, bao gồm cookie SSO, form, passkey, IdP, khôi phục credential và cấu hình riêng của client. Mục tiêu là bảo đảm mỗi đường được chấp nhận đều cung cấp bằng chứng xác thực đúng yêu cầu của nghiệp vụ.

Bài học tập trung vào cấu hình và kiểm thử authentication flow của Keycloak, áp dụng chung cho các nền tảng ứng dụng, không phụ thuộc Java hay Spring.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Chuyển một yêu cầu như “MFA bắt buộc” thành điều kiện kiểm tra rõ ràng.
- Giải thích vì sao Required ở một bước con có thể không bảo vệ toàn flow.
- Nhận diện các nhánh Alternative, Conditional hoặc Allow Access làm yếu yêu cầu.
- Phân biệt bỏ qua ngoài ý muốn với tái sử dụng ngữ cảnh xác thực hợp lệ.
- Thiết kế hành vi khi user chưa có credential, provider lỗi hoặc user đổi phương thức.
- Kiểm thử các đường thành công và đường phải bị từ chối trước khi kích hoạt cấu hình.

## 2. Bắt đầu từ chính sách cần bảo vệ

“Mọi người phải nhập OTP” có thể mang nhiều ý nghĩa:

| Cách hiểu | Ví dụ yêu cầu thực tế |
| --- | --- |
| Chỉ nhánh mật khẩu phải có yếu tố bổ sung | Passkey phù hợp được chấp nhận như một đường khác |
| Mọi lần đăng nhập mới phải đáp ứng MFA | Có thể tái sử dụng phiên SSO đã đạt MFA trong cửa sổ cho phép |
| Mỗi hành động nhạy cảm phải có xác thực mạnh đủ mới | Cần step-up và kiểm tra ở tài nguyên, không chỉ flow đăng nhập |
| Phải nhập đúng OTP ở mỗi lần xác thực | Không tự xem mọi phương thức khác là tương đương |

Nếu không thống nhất cách hiểu, một nhánh Cookie không hỏi OTP có thể bị gọi là lỗi dù chính sách cho phép SSO. Ngược lại, một phiên chỉ có mật khẩu được tái sử dụng cho hành động yêu cầu mức mạnh có thể là lỗi dù UI trông vẫn bình thường.

### 2.1. Viết điều kiện theo kết quả

Ví dụ chính sách:

```text
P1: Với đăng nhập bằng mật khẩu vào client quản trị,
    chỉ hoàn tất khi yếu tố thứ hai được đáp ứng theo chính sách.

P2: User chưa có yếu tố thứ hai không được đi vào ứng dụng quản trị
    bằng một đường password-only.

P3: Hành động xuất dữ liệu cần ACR mạnh và độ mới phù hợp,
    đồng thời vẫn phải có quyền nghiệp vụ.
```

Cách diễn đạt này chỉ rõ phạm vi client, trạng thái credential và nơi kiểm tra. Nó tốt hơn yêu cầu mơ hồ “đặt OTP thành Required”.

### 2.2. Quy tắc đánh giá mọi đường thành công

Một nguyên tắc thiết kế:

```text
Với mỗi đường có thể dẫn đến kết quả được chấp nhận:
    đường đó phải đáp ứng chính sách áp dụng cho nó.
```

Nếu tồn tại một đường thành công mà không đáp ứng chính sách, việc các đường khác rất mạnh không bù được thiếu sót đó.

Một đường không có cùng màn hình OTP vẫn có thể hợp lệ nếu nó cung cấp cơ chế tương đương đã được chính sách chấp nhận. Cần đánh giá bằng chứng, không chỉ tên màn hình.

## 3. Required có phạm vi theo cây flow

Xét cấu trúc rút gọn:

```text
Browser
├── Cookie                         Alternative
└── Forms                          Alternative
    ├── Username Password Form     Required
    └── OTP Form                   Required
```

OTP là Required **khi nhánh Forms được thực thi theo cấu trúc này**. Nếu Cookie thành công và nhánh Forms không được chọn, việc có OTP Required bên trong không khiến OTP trở thành một bước toàn cục.

Keycloak xử lý requirement cùng vị trí lồng nhau. Tài liệu Browser flow mô tả việc cookie SSO hợp lệ có thể hoàn tất đường đăng nhập mà không chạy nhánh Forms. [Hướng dẫn authentication flows của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

### 3.1. Kiểm tra cả các phần tử cha

Khi xem một bước bắt buộc, phải đi từ bước đó lên gốc:

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Cha có đang Disabled không? | Bước con không cứu được một nhánh đã bị tắt |
| Cha có Conditional không? | Điều kiện có thể làm cả nhánh bị bỏ qua |
| Cha có Alternative không? | Có thể có đường khác hoàn tất mà không chọn cha |
| Có chuyển hướng IdP trước đó không? | Quy trình có thể chuyển sang đường broker khác |
| Đang sửa đúng flow hiệu lực không? | Binding/override có thể vẫn chọn một flow khác |

### 3.2. Không coi requirement là độ ưu tiên

`Required` không có nghĩa “ưu tiên chạy bước này trước”. `Alternative` không có nghĩa “chạy thêm nếu còn thời gian”. Các nhãn này tham gia quyết định kết quả của nhóm.

Đặc biệt, trộn Required với Alternative ở cùng cấp không phải cách ghép điều kiện AND/OR tùy ý. Khi các thành phần Required đủ để đánh giá flow, Alternative cùng cấp có thể không chạy như người cấu hình mong đợi.

Giải pháp thường là biểu diễn đúng nhóm và nhánh bằng subflow, sau đó kiểm thử, thay vì đổi hàng loạt các dropdown sang Required.

## 4. Lỗi nhánh thay thế yếu hơn chính sách

### 4.1. Có đường password-only song song với password + OTP

Cấu trúc minh họa có vấn đề nếu chính sách cấm password-only:

```text
Chọn cách đăng nhập
├── Password only                   Alternative
│   └── Password                    Required
└── Password with OTP               Alternative
    ├── Password                    Required
    └── OTP                         Required
```

Nhánh thứ hai có OTP Required nhưng nhánh thứ nhất vẫn cung cấp một đường khác không yêu cầu OTP. Không cần làm sai OTP để chứng minh cấu hình thiếu: chỉ cần chỉ ra một đường được phép thành công bằng mật khẩu đơn thuần.

Cách sửa phụ thuộc chính sách:

- Loại bỏ hoặc nâng cấp đường password-only nếu không được phép.
- Nếu là ngoại lệ, giới hạn ngoại lệ bằng điều kiện đáng tin cậy và mô tả rõ phạm vi.
- Nếu các đường thay thế đều được phép, bảo đảm từng đường đáp ứng mức tương đương đã thỏa thuận.

Không giả định một failure của nhánh Required luôn sẽ hoặc luôn sẽ không chuyển sang nhánh khác. Kết quả còn phụ thuộc trạng thái authenticator và engine. Việc đánh giá cần dựa trên các đường được cấu hình hợp lệ và thử nghiệm thực tế.

### 4.2. OTP đặt Alternative cạnh bước mật khẩu Required

Ví dụ dễ bị hiểu sai:

```text
Forms
├── Username Password Form          Required
└── OTP Form                        Alternative
```

Đây không diễn đạt rõ “mật khẩu và OTP”. Nếu OTP là yêu cầu không thể thiếu trong nhánh này, cần requirement và cấu trúc phù hợp để nó thực sự trở thành điều kiện hoàn tất.

Nếu cần “mật khẩu và một trong các yếu tố bổ sung”, có thể biểu diễn quan hệ như sau:

```text
Nhánh đăng nhập tương tác
├── Username Password Form          Required
└── Yếu tố bổ sung                  Required
    ├── OTP                         Alternative
    └── WebAuthn second factor      Alternative
```

Sơ đồ chỉ thể hiện quan hệ trong nhánh đăng nhập tương tác. Chính sách đăng ký credential, ngữ cảnh user, SSO và broker vẫn phải được xử lý riêng. Không dùng sơ đồ làm bản import hoàn chỉnh cho mọi realm.

## 5. Conditional có thể làm nhánh bắt buộc bị bỏ qua

Một Conditional subflow hoạt động theo kết quả các điều kiện của nó. Nếu điều kiện không được đáp ứng, cả subflow có thể bị xem như Disabled, dù bên trong có bước Required.

### 5.1. “User đã có OTP” không đồng nghĩa “User phải có OTP”

Ví dụ:

```text
Forms
├── Username Password Form          Required
└── 2FA                             Conditional
    ├── Condition - User Configured Required
    └── OTP Form                    Required hoặc Alternative theo thiết kế
```

Nếu điều kiện chỉ cho chạy 2FA khi user đã cấu hình credential, user chưa có credential có thể hoàn tất phần còn lại mà không thực hiện 2FA. Điều này phù hợp với một chính sách triển khai tùy chọn, nhưng không đáp ứng yêu cầu MFA bắt buộc cho mọi user trong phạm vi.

Không kiểm thử chỉ bằng tài khoản quản trị viên đã có OTP rồi kết luận toàn bộ user đều được bảo vệ.

### 5.2. Phải định nghĩa đường cho người chưa có credential

Có ba hướng nghiệp vụ cần phân biệt:

| Hướng | Ý nghĩa |
| --- | --- |
| Từ chối truy cập tới khi được cấp/đăng ký credential hợp lệ | Phù hợp khi không cho phép tự thiết lập ngay trong lần đăng nhập này |
| Yêu cầu đăng ký credential qua quy trình được kiểm soát | Cho phép onboarding, cần điều kiện xác minh phù hợp |
| Cho phép vào ứng dụng không có yếu tố bổ sung | Chỉ hợp lệ nếu chính sách chấp nhận và phạm vi đã được xác định |

Không để hướng thứ ba xuất hiện chỉ vì một conditional trả false mà chưa ai quyết định nghiệp vụ.

### 5.3. Dùng fallback có kết quả bảo vệ rõ ràng

Keycloak có ví dụ kiểm tra subflow 2FA trước đó rồi từ chối nếu nó chưa thành công, hoặc yêu cầu thiết lập OTP theo một phương án khác.

Mô hình minh họa cho **nhánh mật khẩu đã xác thực nền**:

```text
Forms
├── Username Password Form                 Required
├── 2FA đã có credential                   Conditional
│   ├── Condition - User Configured        Required
│   ├── OTP                                Alternative
│   └── WebAuthn second factor             Alternative
└── Từ chối nếu 2FA chưa thành công         Conditional
    ├── Condition - sub-flow executed      Required
    │   ├── Flow name: nhánh 2FA ở trên
    │   └── Check result: not-executed
    └── Deny Access                        Required
```

Tên `not-executed` cần được hiểu theo ý nghĩa được tài liệu hóa của điều kiện: kiểm tra ngược việc subflow đã thực thi với kết quả thành công. Không chỉ dựa vào việc một màn hình từng hiện ra.

Phải trỏ đúng subflow và đặt fallback ở nơi thực sự được đánh giá. Nếu cả Forms bị bỏ qua do một đường khác, fallback nằm trong Forms cũng không tự bảo vệ đường đó.

Cấu trúc Conditional 2FA, kiểm tra subflow và fallback được mô tả trong [các ví dụ 2FA conditional của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_conditional-2fa).

## 6. Không dùng Allow Access làm phương án dự phòng xác thực

`Allow Access` là authenticator trả kết quả thành công theo chức năng của nó. Nó không yêu cầu user chứng minh mật khẩu, OTP hoặc quyền sở hữu một khóa chỉ vì được đặt trong nhóm “MFA”.

Ví dụ cấu trúc có thể làm yếu nhóm yếu tố bổ sung:

```text
Yếu tố bổ sung                         Required
├── OTP                                Alternative
└── Allow Access                       Alternative
```

Một nhánh luôn thành công không phải cơ chế dự phòng tương đương với một yếu tố xác thực. Tên của subflow không thay đổi bằng chứng mà execution cung cấp.

Tương tự, không sửa lỗi provider hoặc vấn đề onboarding bằng cách thêm Allow Access vào nhánh lỗi rồi giữ nguyên tuyên bố “MFA bắt buộc”.

`Deny Access` có thể được dùng trong những nhánh cần từ chối theo điều kiện. Tuy vậy, một Deny Access nằm trong nhánh không chạy không bảo vệ những đường khác. Cần đánh giá cả điều kiện và vị trí của nó. [Tài liệu Keycloak về Allow Access và Deny Access](https://www.keycloak.org/docs/latest/server_admin/index.html#_conditions-in-conditional-flows).

## 7. Dữ liệu điều kiện phải có nguồn tin cậy

Một flow có thể dùng điều kiện dựa trên role, thuộc tính user, group, client scope hoặc credential đã sử dụng. Bên cạnh logic true/false, phải xác định **ai có thể làm dữ liệu đó thay đổi**.

### 7.1. Thuộc tính tự chỉnh sửa có thể vô hiệu hóa chính sách

Giả sử tổ chức dùng thuộc tính:

```text
mfa_exempt = true
```

để bỏ qua một bước. Nếu user có quyền tự sửa thuộc tính này qua profile hoặc một API tích hợp, quyền được miễn xác thực đã bị chuyển cho chính người cần chịu chính sách.

Cần kiểm soát nguồn ghi, quyền chỉnh sửa và đồng bộ thuộc tính. Chỉ ẩn trường khỏi theme chưa đủ nếu đường API vẫn cho phép ghi.

Keycloak có cấu hình quyền xem/sửa thuộc tính hồ sơ người dùng. Các thuộc tính làm đầu vào cho quyết định bảo mật cần được quản lý theo quyền phù hợp. [Hướng dẫn user profile của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_user-profile).

### 7.2. Role và group cũng cần quản trị đúng

Nếu một role quyết định miễn MFA, việc gán role đó là hành động có tác động bảo mật. Cần kiểm tra quyền quản trị, role tổng hợp, group kế thừa và nguồn đồng bộ.

Không chỉ xem tên role trong một tài khoản thử nghiệm mà bỏ qua cách nó được cấp cho các tài khoản khác.

### 7.3. Optional scope và query parameter không tự là mệnh lệnh bắt buộc

Nếu MFA chỉ được kích hoạt khi client gửi một optional scope hoặc một tham số yêu cầu mức, người dùng có thể đi bằng yêu cầu không chứa dữ liệu đó nếu không có chính sách khác bảo vệ.

Khi hoạt động thật sự yêu cầu mức mạnh, tài nguyên phải kiểm tra kết quả theo chính sách server. Không đặt toàn bộ yêu cầu bảo vệ vào một tham số do client có thể bỏ hoặc thay đổi.

Tương tự, một ngoại lệ dựa trên mạng/IP phải sử dụng nguồn thông tin đã được proxy và hệ thống triển khai kiểm soát. Một header hoặc query tùy ý không phải bằng chứng người dùng đang ở mạng tin cậy.

## 8. Có user trong ngữ cảnh chưa có nghĩa đã xác thực user

Một bước nhập username có thể xác định tài khoản mục tiêu mà chưa chứng minh người đang thao tác sở hữu tài khoản đó.

Ví dụ về giả định sai:

```text
Username Form                 Required
OTP setup hoặc Allow Access   Required
```

Việc tất cả dòng đều có chữ Required không chứng minh đã có cơ chế xác thực đầu tiên phù hợp.

Cần phân biệt:

- Nhận diện user để chọn chính sách.
- Xác thực quyền sở hữu credential.
- Đăng ký credential mới.
- Đặt user vào ngữ cảnh theo một ánh xạ danh tính đã tin cậy.

Keycloak lưu ý rằng một số authenticator yếu tố thứ hai có thể cho user chưa có credential thiết lập credential trong lúc đăng nhập. Vì vậy, flow phải có cơ chế xác thực đầu tiên phù hợp, chẳng hạn mật khẩu hoặc WebAuthn passwordless được cấu hình đúng. [Lưu ý khi tạo flow của Keycloak](https://www.keycloak.org/docs/latest/server_admin/index.html#_authentication-flows).

Nếu nghiệp vụ yêu cầu chứng minh một yếu tố đã tồn tại từ trước, không coi việc vừa thiết lập yếu tố đó là cùng bằng chứng.

## 9. Kiểm tra mọi đường ngoài nhánh form

### 9.1. Cookie SSO

SSO là cơ chế hợp lệ, không phải mặc nhiên lỗ hổng. Câu hỏi là ngữ cảnh được tái sử dụng có đáp ứng chính sách hay không.

Kiểm tra:

```text
Phiên được tạo bằng phương thức nào?
Mức xác thực nào đã đạt?
Mức đó còn đủ mới không?
Client hiện tại có yêu cầu cao hơn không?
```

Nếu chính sách cần step-up, phải dùng logic mức xác thực và kiểm tra claim phù hợp. Không chỉ thêm OTP trong Forms rồi kỳ vọng cookie luôn bị buộc chạy qua nhánh đó.

### 9.2. Đăng nhập qua IdP

Khi Browser flow chuyển sang một IdP, quá trình có thể tiếp tục theo đường broker và không chạy phần còn lại của Browser flow như một danh sách tuần tự thông thường.

Nếu yếu tố bổ sung phải chạy sau đăng nhập IdP, cần cấu hình post login flow hoặc cơ chế thích hợp và kiểm thử kết quả cuối cùng. First broker login chỉ phục vụ ngữ cảnh lần đầu và liên kết/tạo tài khoản, không thay thế một chính sách yêu cầu sau mọi lần đăng nhập IdP.

Không tin một IdP bất kỳ đã thực hiện MFA chỉ vì người dùng đăng nhập thành công ở đó. Cần chính sách tin cậy và ánh xạ ngữ cảnh rõ ràng. [Hướng dẫn Keycloak về post login flow](https://www.keycloak.org/docs/latest/server_admin/index.html#_identity_broker_post_login).

### 9.3. Passkey và phương thức khác

Một đường passkey có thể được chính sách chấp nhận mà không hỏi OTP. Điều đó cần dựa trên cấu hình và tính chất của phương thức, bao gồm các yêu cầu xác minh người dùng thích hợp.

Không gộp mọi “WebAuthn” thành cùng một ý nghĩa. WebAuthn passwordless và WebAuthn dùng như yếu tố thứ hai có vai trò khác trong cấu trúc flow.

### 9.4. Recovery và khôi phục credential

Một đường recovery yếu có thể làm mất mục tiêu của đường đăng nhập chính mạnh hơn. Cần kiểm tra user có thể đi qua quên mật khẩu, đăng ký yếu tố mới, liên kết tài khoản hoặc thay thông tin khôi phục theo cách nào.

Các đường này không nhất thiết phải hiển thị cùng màn hình MFA, nhưng phải có bằng chứng và chính sách được chấp nhận. Không tạm bỏ kiểm tra chỉ để “người dùng không bị kẹt” mà không xác định phương án khôi phục đúng.

### 9.5. Những loại grant khác

Nếu ứng dụng còn cho phép một đường cấp token khác như Direct Access Grants, chỉnh Browser flow không tự đưa đường đó qua cùng màn hình xác thực. Cần kiểm kê những đường thực sự được bật và áp dụng chính sách phù hợp cho từng loại.

Không coi việc thử thành công Browser flow là bằng chứng mọi cách lấy token của client đã đáp ứng cùng mức.

## 10. Xác nhận đúng flow đang có hiệu lực

Một cấu hình không có đường bỏ qua vẫn không bảo vệ request nếu request đang dùng một flow cũ khác.

Cần kiểm kê:

| Điểm chọn | Ví dụ cần kiểm tra |
| --- | --- |
| Realm binding | Browser, Registration, Reset credentials |
| Client override | Một client vẫn dùng Browser legacy |
| Client Policies | Điều kiện chọn sang flow khác |
| IdP configuration | First login và post login flow |
| Tenant/realm | Yêu cầu được gửi tới issuer nào |
| Giao thức/loại yêu cầu | Browser OIDC, SAML hoặc token endpoint |

Khi có nhiều client dùng chung SSO, ý nghĩa mức xác thực cũng phải nhất quán. Nếu một flow yếu gán cùng mức mạnh mà một flow khác dùng để bảo vệ, đường yếu có thể ảnh hưởng việc tái sử dụng phiên ở client khác.

## 11. Quy trình rà soát cấu hình trước khi kích hoạt

### 11.1. Chốt phạm vi chính sách

Ghi rõ user, client, hành động và các ngoại lệ được phép. Ví dụ:

```text
Client: admin-portal
Đối tượng: người quản trị khóa học
Chính sách: mức mạnh trước khi vào các thao tác quản trị nhạy cảm
Ngoại lệ: chỉ các phương thức tương đương đã được phê duyệt
User chưa có credential: không được đi đường password-only
```

### 11.2. Vẽ cây và liệt kê các đường có thể thành công

Với mỗi đường, ghi:

```text
Điều kiện vào nhánh
Cơ chế xác thực đầu tiên
Yếu tố bổ sung hoặc bằng chứng tương đương
Điều kiện để nhánh bị bỏ qua
Kết quả claim/mức xác thực
Điểm tài nguyên kiểm tra kết quả
```

Đừng chỉ đọc từ trên xuống một lần. Hãy xét cả các lựa chọn Try another way, SSO và IdP.

### 11.3. Tìm một phản ví dụ

Đặt câu hỏi: “Có tài khoản hoặc trạng thái credential nào cho phép thành công mà thiếu bằng chứng bắt buộc không?”

Một phản ví dụ có thể được ghi như sau:

```json
{
  "client": "admin-portal",
  "userState": "password_configured_otp_absent",
  "entryPath": "browser_password",
  "observedPath": [
    "Username Password Form: success",
    "Conditional 2FA: skipped"
  ],
  "unexpectedOutcome": "application_access_granted"
}
```

Đây là mẫu bằng chứng thử nghiệm, không phải cấu trúc event bắt buộc của Keycloak.

Một phản ví dụ đủ rõ sẽ giúp sửa đúng điều kiện hoặc điểm chốt. Không cần đổi toàn bộ flow nếu lỗi nằm ở một nhánh cụ thể.

### 11.4. Sửa ở nơi bao phủ đúng phạm vi

Có thể cần:

- Đổi quan hệ nhóm/requirement trong nhánh liên quan.
- Loại bỏ đường thành công yếu hơn chính sách.
- Thêm hành vi từ chối hoặc onboarding được kiểm soát cho trường hợp thiếu credential.
- Áp dụng chính sách riêng cho broker hoặc SSO.
- Bổ sung kiểm tra mức và độ mới tại API.

Không chỉ chuyển một gate lên cấp cao nhất mà không kiểm tra lại Required/Alternative và ngữ cảnh user. Thay vị trí có thể làm hỏng logic hoặc vẫn không bao phủ một đường broker.

### 11.5. Chạy lại các đường liên quan

Một bản sửa ngăn bypass cần giữ được những đường được phép. Nếu ngăn được password-only nhưng làm hỏng passkey được phê duyệt, cấu hình vẫn chưa đạt mục tiêu.

## 12. Thực thi chính sách tại tài nguyên

Authentication flow tạo và mô tả ngữ cảnh xác thực. API vẫn cần kiểm tra quyền và mức phù hợp với hành động.

Pseudocode:

```text
handleSensitiveOperation(request):
    context = validateCredentialForThisResource(request)
    requireBusinessPermission(context, request.target)

    policy = requiredAuthenticationFor(request.operation)
    if context does not satisfy policy:
        denyOrChallengeForStepUp()

    executeAccordingToBusinessRules(request)
```

Đây là tầng kiểm soát độc lập với việc giao diện có hiển thị một nút hay không. Không dùng ID Token như access token cho API chỉ vì nó chứa thông tin mức xác thực.

Nếu chính sách dựa vào ACR, cần kiểm tra issuer, ý nghĩa giá trị và độ mới theo hợp đồng. Tham số yêu cầu ACR từ trình duyệt có thể bị đổi; kết quả được xác minh mới là dữ liệu dùng cho quyết định.

Một token có chữ ký hợp lệ nhưng được cấu hình gán mức sai vẫn có thể gây sai quyết định. Vì vậy, kiểm tra tại API bổ sung cho cấu hình flow đúng, không thay thế việc thiết kế flow đúng.

## 13. Ma trận kiểm thử bỏ qua

| Ca | Biến thể cần thử | Điều cần bảo đảm |
| --- | --- | --- |
| A | User có mật khẩu và OTP | Đường chuẩn thành công đúng chính sách |
| B | User chỉ có mật khẩu | Không được vào phạm vi yêu cầu yếu tố bổ sung bằng đường yếu |
| C | Xóa OTP khỏi user đã từng dùng MFA | Không âm thầm tạo đường password-only ngoài chính sách |
| D | OTP sai, hủy màn hình hoặc quay lại | Không xuất hiện nhánh thành công không được phép |
| E | Try another way | Mọi lựa chọn được chấp nhận đều đáp ứng chính sách |
| F | Cookie từ phiên chỉ có mật khẩu | Không được coi là mức mạnh khi chính sách yêu cầu cao hơn |
| G | Cookie từ phiên mức mạnh còn/hết tuổi | Tái sử dụng hoặc step-up theo đúng chính sách |
| H | Đăng nhập IdP lần đầu/lần tiếp theo | Những yêu cầu bắt buộc được xử lý đúng cả hai đường |
| I | User có và không có passkey | Không nhầm đăng ký, nhận diện và xác thực |
| J | User tự sửa thuộc tính liên quan điều kiện | Không tự cấp quyền miễn bước bảo vệ |
| K | Bỏ optional scope/ACR yêu cầu trong URL | Tài nguyên vẫn thực thi mức cần thiết |
| L | Client có override cũ | Không đánh giá sai flow đang được chọn |
| M | Quên mật khẩu hoặc recovery | Không làm yếu điều kiện truy cập sau khôi phục |
| N | Provider yếu tố bổ sung không sẵn sàng | Không tự chuyển sang Allow Access hoặc đường password-only |
| O | Một grant khác còn được bật | Không tạo đường lấy token trái chính sách của client |

Không chỉ kiểm tra UI đã hiện OTP. Sau mỗi ca, quan sát kết quả xác thực, claim phù hợp và khả năng thực hiện một thao tác được bảo vệ.

### 13.1. Kiểm thử thiếu credential theo từng trạng thái

Một tập tài khoản thử nghiệm nên có:

```text
Không có credential bổ sung
Chỉ OTP
Chỉ WebAuthn second factor
OTP và WebAuthn
Passkey/passwordless nếu được hỗ trợ
Credential đã bị gỡ hoặc không còn sử dụng được
```

Tập này giúp phát hiện điều kiện được viết chỉ đúng cho một user mẫu.

### 13.2. Kiểm thử dữ liệu điều kiện

Với mỗi role hoặc thuộc tính làm thay đổi đường đi, thử:

- Có giá trị và không có giá trị.
- Giá trị hợp lệ và giá trị không mong đợi.
- Đến từ nguồn quản trị và nguồn user có thể tự ghi.
- Có thay đổi do đồng bộ từ hệ thống bên ngoài.
- Điều kiện thuận và điều kiện bị đảo kết quả.

Không giả định dữ liệu thiếu luôn đồng nghĩa “cần bảo vệ hơn”. Trong nhiều cấu hình, dữ liệu thiếu khiến điều kiện false và bỏ cả nhánh.

## 14. Triển khai có thể quay lui

Thực hiện trên bản sao flow có alias riêng trong môi trường thử nghiệm. Ghi lại binding, override và cấu hình liên quan trước khi thay đổi.

Khi một bản sửa đã vượt qua các ca cần thiết:

1. Xác định phạm vi client/realm áp dụng.
2. Chuyển điểm chọn flow đúng phạm vi.
3. Readback cấu hình có hiệu lực.
4. Thử lại đường thành công và các đường bắt buộc bị chặn.
5. Theo dõi tỷ lệ lỗi, yêu cầu enrollment và phản hồi hỗ trợ.
6. Giữ phương án khôi phục binding/override trước đó.

Không sửa ngay flow đang dùng rồi xóa bản cũ trước khi biết có thể đăng nhập quản trị để khôi phục. Với một realm dùng chung nhiều tenant, cần xem tác động tới tất cả đường xác thực liên quan.

Quay lui cấu hình không tự hoàn tác các credential đã được tạo, xóa hoặc reset trong thời gian thử. Những thay đổi dữ liệu cần được xem xét riêng.

## 15. Bài thực hành: chứng minh nhánh bắt buộc không bị bỏ qua

Trong realm thử nghiệm, chọn một client và một chính sách cụ thể, chẳng hạn nhánh mật khẩu phải có yếu tố bổ sung trước khi vào ứng dụng quản trị.

1. Sao chép flow nguồn sang alias thử nghiệm.
2. Vẽ cây và đánh dấu các điểm có thể kết thúc thành công.
3. Chuẩn bị user có OTP và user chưa có OTP.
4. Chứng minh hành vi của Conditional 2FA ở cả hai user.
5. Nếu user chưa có OTP được phép vào ngoài ý muốn, ghi lại phản ví dụ.
6. Thiết kế fallback từ chối hoặc onboarding theo chính sách đã chọn.
7. Kiểm tra mọi nhánh thay thế, Cookie và IdP thuộc phạm vi.
8. Thử hủy, sai credential, Try another way và xóa credential.
9. Kiểm tra kết quả tại tài nguyên được bảo vệ, không chỉ màn hình login.
10. Quay lại cấu hình nguồn và ghi sự khác biệt về hành vi.

Kết quả thực hành cần chỉ ra được yêu cầu bảo vệ, đường nào từng làm yếu yêu cầu, thay đổi nào đã chặn đường đó và bằng chứng những đường hợp lệ vẫn hoạt động. Đây là cách đánh giá “bước bắt buộc” theo hành vi của toàn hệ thống thay vì chỉ theo một nhãn Required trong cây cấu hình.