# Lựa chọn phương thức dự phòng khi SMS, email hoặc push không khả dụng

## 1. Tình huống và mục tiêu học tập

Một người dùng đang công tác ở vùng không có sóng điện thoại nên không nhận được SMS. Một người khác đã mất quyền truy cập hộp thư. Nhân viên thứ ba vẫn dùng được Internet trên máy tính nhưng ứng dụng xác thực không nhận thông báo push. Cả ba đều nói *không nhận được mã xác thực*, nhưng **nguyên nhân và phương thức dự phòng phù hợp hoàn toàn khác nhau**.

Trong hệ thống xác thực đa yếu tố (MFA), tính sẵn sàng là điều kiện để người dùng hợp pháp hoàn thành công việc. Tuy nhiên, một nút *bỏ qua MFA* hoặc chuyển tất cả về email chưa được kiểm chứng có thể khiến kẻ tấn công chọn đúng đường dễ nhất để chiếm tài khoản.

Bài học thuộc chương **Xác thực qua kênh liên lạc** và tập trung vào câu hỏi: **Khi kênh SMS, email hoặc push không hoạt động, chọn cách nào để tiếp tục hoặc khôi phục truy cập mà vẫn duy trì mức bảo đảm xác thực cần thiết?** Nội dung là bảo mật chung, không phụ thuộc ngôn ngữ lập trình, phần mềm hoặc nhà cung cấp.

Sau bài học, bạn có thể:

- Phân biệt lỗi **kênh liên lạc**, **authenticator**, **verifier/IdP** và **tài khoản bị chiếm**.
- Phân biệt *authenticator dự phòng đã đăng ký*, *phương thức khôi phục tài khoản* và *kênh thông báo*.
- So sánh passkey/WebAuthn, khóa bảo mật, app TOTP, token OTP phần cứng và recovery code theo rủi ro/phụ thuộc.
- Lựa chọn dự phòng theo mức bảo đảm (AAL), tình huống gián đoạn và khả năng tiếp cận.
- Thiết kế quy trình thay thiết bị, thu hồi yếu tố cũ và ứng phó khi mất mọi yếu tố.

## 2. Phân biệt bốn loại sự cố trước khi chọn dự phòng

**Không nhận được thông báo** là triệu chứng, chưa phải chẩn đoán. Hãy hỏi *thành phần nào không hoạt động* trước khi đưa ra lựa chọn.

| Loại sự cố | Ví dụ | Giải pháp không nên nhầm |
|---|---|---|
| **Kênh SMS/voice** | Mất sóng, không roaming, chặn tin, số hết hiệu lực, cổng SMS ngừng hoạt động | Gửi lại SMS liên tục không giúp khi không có sóng |
| **Kênh email** | Mailbox bị khóa, thư vào spam, chậm chuyển phát, dịch vụ email lỗi | Gửi link qua chính hộp thư đã mất quyền truy cập không phải recovery hữu hiệu |
| **Kênh push** | Điện thoại không có dữ liệu mạng, thông báo bị tắt, pin hết, push gateway lỗi | Cài lại app có thể xóa authenticator đang đăng ký nếu không có kế hoạch |
| **Authenticator bị mất/hỏng** | Mất điện thoại chứa passkey/TOTP, mất khóa bảo mật, token phần cứng hết pin | Thay kênh gửi mã không phục hồi được seed/private key đã mất |
| **Verifier/IdP không khả dụng** | Hệ thống kiểm chứng mã hoặc phát hành phiên bị gián đoạn | App TOTP tạo mã offline vẫn không đăng nhập từ xa được nếu verifier không hoạt động |
| **Dấu hiệu tấn công** | SIM swap, push bombing, reset mật khẩu bất thường, nhiều yêu cầu MFA lạ | Không tự động chuyển sang kênh yếu khi chính sự cố có thể do kẻ tấn công tạo |

Đầu tiên hãy kiểm tra có **phiên đăng nhập đang được người dùng chủ động khởi tạo** hay không. Nếu không có mà SMS/push xác thực vẫn đến, hướng xử lý là *từ chối và báo sự cố*, không phải hướng dẫn người dùng nhập mã để kiểm tra dịch vụ.

```mermaid
flowchart TD
  A[Không hoàn tất được MFA] --> B{Người dùng có khởi tạo đăng nhập?}
  B -->|Không / có yêu cầu lạ| C[Từ chối, báo cáo, điều tra nguy cơ chiếm tài khoản]
  B -->|Có| D{Verifier/IdP có hoạt động?}
  D -->|Không| E[Xử lý gián đoạn dịch vụ; không coi OTP offline là bypass]
  D -->|Có| F{Còn authenticator dự phòng đã đăng ký?}
  F -->|Có| G[Kiểm tra mức bảo đảm và dùng authenticator đủ điều kiện]
  F -->|Không| H[Quy trình account recovery được kiểm soát]
  G --> I[Kiểm tra trạng thái, cảnh báo và bổ sung backup an toàn]
  H --> I
```

## 3. Ba khái niệm không thể dùng thay tên cho nhau

| Khái niệm | Vai trò | Điều kiện thiết kế |
|---|---|---|
| **Authenticator dự phòng (backup/alternate authenticator)** | Một phương thức **đã gắn với tài khoản từ trước** và có thể dùng để xác thực thay phương thức chính | Được kiểm tra đúng yếu tố, mức AAL, quyền truy cập, trạng thái còn hiệu lực |
| **Account recovery** | Khôi phục quyền kiểm soát khi không còn đủ authenticator để xác thực ở mức cần thiết | Dùng quy trình có kiểm soát, xác minh độc lập, ghi nhận sự kiện và gắn authenticator mới |
| **Kênh thông báo** | Báo thay đổi yếu tố, cảnh báo sự cố, gửi hướng dẫn hoặc mã recovery theo chính sách | Không mặc nhiên là authenticator đủ mức; phải bảo vệ dữ liệu và chống giả mạo |

Ví dụ một mã được gửi qua email để **xác nhận địa chỉ** hoặc phục vụ **khôi phục tài khoản** không đồng nghĩa email đó là phương thức xác thực ngoài băng (*out-of-band authentication*) được chấp nhận theo NIST.

Theo **NIST SP 800-63B-4 (bản cuối 2025)**, **email không được dùng làm out-of-band authenticator**; tuy nhiên, **mã xác nhận email và mã khôi phục gửi qua email** thuộc mục đích riêng và không bị cấm chỉ bởi quy tắc này. Cần phân biệt **khôi phục** với **đăng nhập thường xuyên** và tuân thủ các điều kiện của từng quy trình.

**Quy tắc nền tảng:** backup authenticator có thể giúp tiếp tục đăng nhập nếu nó **đáp ứng chính sách hiện tại**; recovery nhằm phục hồi quyền kiểm soát và **không tự tạo ra một phiên AAL cao** chỉ vì người dùng nhập thành công một mã hỗ trợ.

## 4. Các lựa chọn dự phòng và mức phụ thuộc

| Lựa chọn | Hoạt động khi SMS không tới? | Khi email không tới? | Khi push không tới? | Điều kiện/giới hạn |
|---|---|---|---|---|
| **Passkey WebAuthn** trên thiết bị còn truy cập được | Thường có | Thường có | Thường có | Đã đăng ký, user verification phù hợp, verifier hoạt động; phụ thuộc thiết bị/hệ sinh thái |
| **Khóa FIDO2/WebAuthn phần cứng** | Có | Có | Có | Khóa đang có, thiết bị hỗ trợ USB/NFC..., đáp ứng yêu cầu AAL thực tế |
| **App TOTP đã đăng ký** | Có, nếu còn app/seed | Có | Có, nếu app còn dùng được | Mã có thể tạo không cần mạng, nhưng vẫn cần kết nối tới verifier để đăng nhập |
| **Token TOTP/HOTP phần cứng** | Có | Có | Có | Đã đăng ký/đồng bộ, không mất hoặc hết pin, verifier còn hoạt động |
| **App push dự phòng trên thiết bị khác** | Có thể | Có thể | Chỉ khi sự cố ở thiết bị/kênh chính | Nếu hỏng toàn bộ push gateway hoặc IdP chung, dự phòng này cũng lỗi |
| **SMS tới số thứ hai** | Có thể, nếu số/nhà mạng khác còn hoạt động | Có thể | Có thể | PSTN bị NIST xếp *restricted*; không độc lập trước mọi tấn công SIM swap hoặc lỗi nhà mạng |
| **Mã khôi phục lưu sẵn** | Có thể dùng cho **recovery** | Có thể dùng cho **recovery** | Có thể dùng cho **recovery** | Phải đáp ứng quy trình recovery tương ứng; không mặc nhiên ngang AAL của login |
| **Mã khôi phục được cấp qua kênh liên hệ** | Phụ thuộc kênh nhận mã | Phụ thuộc kênh nhận mã | Phụ thuộc kênh nhận mã | Chỉ dùng theo quy trình đã thiết kế, không thay MFA trực tiếp tùy tiện |

Trong bảng, từ **có** có nghĩa *không phụ thuộc trực tiếp kênh bị lỗi* trong điều kiện giả định, **không phải đảm bảo chắc chắn đăng nhập thành công**. Authenticator cần được gắn với tài khoản, chính sách phải cho phép sử dụng, và hệ thống xác thực trung tâm còn hoạt động.

### 4.1. Vì sao phương án chống phishing nên được ưu tiên?

Mã nhập tay từ SMS, TOTP hay một kênh liên lạc có thể bị kẻ tấn công **chuyển tiếp theo thời gian thực**. Một khóa WebAuthn/FIDO2 được triển khai đúng ràng buộc thử thách mật mã với bên xác minh, giảm nguy cơ relay qua website giả. Vì vậy, khi người dùng có thiết bị tương thích, **passkey hoặc khóa bảo mật** thường là phương án dự phòng đáng cân nhắc, nhất là với tài khoản rủi ro cao.

Tuy nhiên, **không phải mọi passkey hay mọi khóa vật lý đều tự động đạt AAL3**. Cần kiểm tra khóa riêng có thể xuất/đồng bộ hay không, bảo vệ phần cứng, kích hoạt yếu tố thứ hai và các yêu cầu khác của chuẩn đang áp dụng.

### 4.2. App TOTP độc lập kênh gửi mã nhưng không độc lập mọi thiết bị

Ứng dụng TOTP **tự tính mã dựa trên seed và thời gian**. Nếu dịch vụ SMS gặp lỗi nhưng điện thoại vẫn còn và app đã đăng ký, người dùng có thể tạo mã TOTP **không cần nhận SMS hoặc push**. Nhưng nếu điện thoại đó **bị mất, hỏng, khóa hoặc seed chỉ nằm trên chính thiết bị mất**, TOTP không phải đường dự phòng hữu hiệu.

Không nhầm **tạo mã khi offline** với **đăng nhập được vào dịch vụ từ xa khi offline**. Verifier vẫn phải nhận và kiểm chứng mã qua kênh phù hợp. Seed TOTP còn có rủi ro bị sao chép, đồng bộ qua dịch vụ cloud hoặc bị đọc khi thiết bị bị xâm nhập.

## 5. Trường hợp SMS hoặc voice OTP không khả dụng

### 5.1. Chẩn đoán trước khi đổi phương thức

Có thể hỏi người dùng **mà không yêu cầu họ tiết lộ mã**:

1. Người dùng có **chủ động đăng nhập** không, đúng dịch vụ và tài khoản không?
2. Điện thoại đang có sóng, roaming, nhận tin khác và số đăng ký còn thuộc quyền kiểm soát của người dùng không?
3. Có thông báo **đổi SIM/chuyển mạng/số điện thoại** hoặc yêu cầu xác thực lạ gần đây không?
4. Hệ thống gửi SMS có báo lỗi diện rộng không, hay chỉ một số điện thoại?
5. Người dùng đã có passkey, khóa bảo mật, TOTP hoặc token dự phòng **được gắn trước đó** không?

**Không yêu cầu gửi lại mã liên tục.** Việc này có thể làm tăng chi phí, gây nhầm lẫn nhiều mã đang chờ và tạo cơ hội thử mã. Verifier phải giới hạn lượt gửi/thử và chỉ chấp nhận bí mật hợp lệ một lần trong thời hạn thích hợp.

### 5.2. Cách chọn

- **Có passkey/khóa FIDO2 đủ mức:** dùng lựa chọn đó; không cần kênh PSTN.
- **Có TOTP/token phần cứng đã đăng ký:** cân nhắc nếu loại OTP cùng các yếu tố bổ sung đáp ứng AAL/chính sách đang yêu cầu.
- **Chỉ còn số điện thoại khác:** phải đánh giá tính độc lập, nguồn số, nguy cơ SIM swap/porting và tính *restricted* của PSTN; không xem số phụ là cách sửa đương nhiên.
- **Không còn authenticator nào phù hợp:** chuyển sang **account recovery đã được kiểm soát**, không tự bật email OTP như một bypass cho phiên đăng nhập có quyền cao.

NIST SP 800-63B-4 phân loại **PSTN (SMS/voice) là restricted authenticator**. Với trường hợp áp dụng khung NIST, tổ chức phải đánh giá/chấp nhận rủi ro, **cung cấp phương thức thay thế không restricted ở cùng AAL**, thông báo rủi ro cho người dùng và có kế hoạch di chuyển khi cần.

## 6. Trường hợp email không khả dụng

Email thường được sử dụng cho **thông báo bảo mật, xác minh địa chỉ liên hệ, khôi phục tài khoản** hoặc trong một số hệ thống cũ còn dùng làm mã đăng nhập. Vì các chức năng này khác nhau, cần chỉ rõ **email đang làm nhiệm vụ gì**.

| Email đang được dùng để... | Khi hộp thư không truy cập được | Hướng xử lý |
|---|---|---|
| Nhận thông báo thay đổi authenticator | Cảnh báo có thể không đến | Thử kênh thông báo độc lập đã đăng ký; không dừng audit hoặc mặc định mọi việc bình thường |
| Nhận mã **xác minh địa chỉ** | Không thể xác minh địa chỉ đó | Cập nhật địa chỉ qua phiên xác thực hợp lệ/quy trình quản lý liên hệ, rồi xác minh địa chỉ mới |
| Nhận **mã khôi phục được cấp** | Không có kênh nhận mã | Dùng recovery code lưu sẵn, contact recovery hợp lệ hoặc quy trình proofing/khôi phục khác theo chính sách |
| Là **email OTP đăng nhập** trong hệ thống cũ | Không hoàn thành bước đang yêu cầu | Chuyển sang authenticator **đã đăng ký, đủ mức**, không cho phép email OTP giả làm AAL2 out-of-band theo NIST |

Nếu mailbox bị chiếm, **đổi email liên hệ từ một yêu cầu không xác thực** có thể là con đường giành tài khoản. Khi thêm/đổi địa chỉ recovery, phải có xác minh phù hợp, ghi nhận thay đổi và thông báo cho các địa chỉ đã đăng ký khác nếu quy trình yêu cầu.

**Điểm phân biệt chuẩn:** Email được phép là **kênh nhận recovery code được cấp theo quy định**, nhưng **không phải out-of-band authenticator cho login** theo NIST 2025. Việc nhận được link trong email cũng không chứng minh người mở link đã kiểm soát một yếu tố sở hữu độc lập theo mức bảo đảm đang đòi hỏi.

## 7. Trường hợp push không khả dụng

Không nhận push có nhiều nguyên nhân: điện thoại mất Internet, hệ điều hành chặn thông báo, app bị xóa, thiết bị mất pin, push gateway gián đoạn hoặc authenticator đã bị hủy liên kết.

### 7.1. Phân biệt không có thông báo với không có quyền xác thực

Một số ứng dụng hỗ trợ **mở app để xác minh thủ công**, TOTP, hoặc nhiều phương thức khác; **không phải app push nào cũng có TOTP** và không phải thao tác thay đổi app nào cũng giữ được khóa đã đăng ký. Nếu app còn gắn tài khoản, có thể kiểm tra **cách xác minh khác do chính hệ thống hỗ trợ**. Tránh khuyên người dùng gỡ và cài lại app trước khi kiểm tra phương thức dự phòng, vì có thể mất seed/đăng ký.

### 7.2. Khi nào nên dùng phương thức khác?

- Có **WebAuthn/passkey, khóa bảo mật, TOTP hoặc token phần cứng** đã đăng ký và đủ AAL: dùng theo chính sách.
- Push gateway bị lỗi diện rộng: **thêm app push cùng hạ tầng** không giúp nếu vẫn phụ thuộc cùng dịch vụ; ưu tiên phương thức khác loại.
- Push liên tục đến dù người dùng **không đăng nhập**: có thể là MFA fatigue/push bombing; **từ chối, báo cáo và điều tra**, không đổi sang SMS chỉ để bỏ qua cảnh báo.
- App/điện thoại đã mất hoặc bị xâm phạm: **thu hồi authenticator cũ**, dùng backup hoặc recovery có xác minh trước khi gắn thiết bị mới.

**Number matching** giúp giảm phê duyệt vô thức khi push hoạt động, nhưng **không khắc phục push gateway mất kết nối** và **không tự biến push thành phương thức chống phishing**. Với rủi ro phishing cao, cân nhắc WebAuthn/FIDO2 thay vì chỉ dùng push có nhập số.

## 8. Cách chọn dự phòng theo AAL và mô hình đe dọa

Từ mức tác động nếu bị mạo danh, tổ chức chọn **mức bảo đảm yêu cầu**, rồi mới loại/chọn phương thức dự phòng. Không đổi thứ tự thành *cái nào còn nhận được mã thì cho vào*.

| Mức/điều kiện | Cách lựa chọn | Cảnh báo |
|---|---|---|
| **AAL1** hoặc quyền ít rủi ro | Chọn authenticator hợp lệ theo chuẩn/chính sách, bảo vệ phiên và kênh | Có thể chỉ cần một yếu tố, nhưng không dùng đường reset không kiểm soát |
| **AAL2** | Yêu cầu hai yếu tố hoặc một multi-factor authenticator phù hợp; **verifier phải cung cấp lựa chọn chống phishing** theo NIST 2025 | OTP nhập tay không tự chống phishing; không tuyên bố AAL2 chỉ vì có hai màn hình |
| **AAL3** | Phải dùng authenticator đáp ứng đầy đủ yêu cầu khóa mật mã không xuất được, phần cứng, chống phishing và yếu tố/kích hoạt tương ứng | Không hạ xuống password + SMS/TOTP chỉ vì khóa phần cứng thất lạc |
| **Chính sách bắt buộc chống phishing** | Dùng phương thức có ràng buộc verifier, ví dụ WebAuthn/FIDO2 phù hợp | Push, SMS, TOTP không đáp ứng yêu cầu này dù có number matching |

**AAL là đặc tính của giao dịch xác thực được thực hiện**, không phải nhãn của ứng dụng MFA. Một hệ thống có cả khóa FIDO2 và SMS vẫn có thể hoàn thành một phiên với mức bảo đảm thấp hơn nếu người dùng/kẻ tấn công được phép chọn đường SMS.

### 8.1. Ma trận lựa chọn theo lỗi chung

| Lỗi cần chịu đựng | Dự phòng ít phụ thuộc trực tiếp hơn | Dự phòng dễ cùng lỗi |
|---|---|---|
| Mạng di động/PSTN hỏng | Khóa WebAuthn, TOTP/token đã đăng ký | SMS tới cùng nhà mạng hoặc số khác trên cùng thiết bị mất sóng |
| Nhà cung cấp email ngừng hoạt động | Passkey, khóa phần cứng, OTP app/token | Link recovery tiếp tục gửi vào cùng mailbox |
| Hệ thống push bị lỗi | TOTP/token, WebAuthn | Push thứ hai phụ thuộc cùng gateway |
| Điện thoại mất hoặc hết pin | Khóa bảo mật/token riêng, passkey trên thiết bị khác không phụ thuộc điện thoại mất | TOTP, push và SMS đều trên **chính điện thoại bị mất** |
| Tài khoản đồng bộ của thiết bị bị chiếm | Authenticator ngoài hệ sinh thái đồng bộ, khóa phần cứng quản lý riêng | Nhiều passkey hoặc seed đồng bộ dưới cùng tài khoản bị chiếm |
| IdP/verifier mất khả dụng | Kế hoạch duy trì/khôi phục hệ thống xác thực, thiết kế chịu lỗi | Mọi OTP/passkey vẫn cần cùng verifier đang ngừng hoạt động |

**Hai thiết bị không đảm bảo hai đường độc lập.** Nếu passkey, app TOTP và email đều được khôi phục qua cùng tài khoản cloud, một lần chiếm tài khoản đó có thể ảnh hưởng cả ba. Ngược lại, một multi-factor authenticator có thể xác minh hai yếu tố trên cùng thiết bị khi thiết kế đúng; điều cần đánh giá là **điểm lỗi chung** và mức bảo đảm thực tế.

## 9. Thiết kế phương thức dự phòng ngay từ lúc đăng ký

Đừng đợi người dùng mất điện thoại mới hỏi phải khôi phục thế nào. Một chính sách khả dụng tốt nên:

1. **Khuyến khích ít nhất hai cách xác thực riêng** khi có thể; với tài khoản giá trị cao, ưu tiên những loại authenticator có **điểm lỗi độc lập**.
2. Cho người dùng **thêm backup trước khi xảy ra sự cố**, bảo vệ việc thêm bằng xác thực lại phù hợp, không cho một phiên bị chiếm tự thêm khóa của kẻ tấn công.
3. **Xác nhận dùng được thật** ngay sau đăng ký backup; không chỉ hiện thông báo *thêm thành công*.
4. Ghi chính sách quyền, AAL tương ứng, người dùng/thiết bị, thời điểm gắn và nguồn xác minh; bảo vệ thông tin riêng tư.
5. Tạo/trao **recovery code** an toàn nếu dịch vụ hỗ trợ; hướng dẫn lưu độc lập với thiết bị dễ mất và không in bí mật vào log hỗ trợ.
6. Đăng ký và xác minh **kênh thông báo/recovery** bổ sung, giảm phụ thuộc duy nhất một email hoặc một số điện thoại.
7. Diễn tập mất thiết bị và thu hồi; có đường hỗ trợ tiếp cận cho người không dùng được smartphone, khóa USB hoặc sinh trắc.

```mermaid
flowchart LR
  A[Người dùng còn authenticator chính] --> B[Reauth theo chính sách]
  B --> C[Đăng ký backup đủ mức]
  C --> D[Kiểm tra backup hoạt động]
  D --> E[Thông báo thay đổi qua kênh độc lập]
  E --> F[Quản lý/thu hồi theo vòng đời]
```

NIST SP 800-63B-4 yêu cầu nhà cung cấp cho phép gắn nhiều authenticator với tài khoản và **khuyến khích người dùng có ít nhất hai cách xác thực riêng**. Khi gắn thêm, quy trình phải xác thực ở mức thích hợp và thông báo qua cơ chế độc lập với giao dịch gắn. Điều này giúp giảm nhu cầu recovery và phát hiện sự kiện gắn trái phép.

## 10. Khi không còn phương thức phù hợp: account recovery

**Recovery** không phải nút đổi sang OTP yếu hơn để vào ngay. Đây là quy trình **phục hồi quyền kiểm soát tài khoản** và sau đó **gắn authenticator mới**. Nó có thể lâu hơn đăng nhập thường ngày; yêu cầu bảo mật không biến mất vì người dùng đang gặp sự cố.

NIST SP 800-63B-4 công nhận một số lớp recovery:

- **Saved recovery code:** mã lưu sẵn từ trước, người dùng giữ bảo mật và dùng một lần theo quy trình.
- **Issued recovery code:** mã được cấp khi cần và gửi tới địa chỉ recovery đã đăng ký (email, tin nhắn, thoại hoặc bưu chính theo điều kiện áp dụng).
- **Recovery contact:** người liên hệ đáng tin được chỉ định trước để hỗ trợ theo quy trình.
- **Repeated identity proofing:** xác minh lại danh tính ở phạm vi thích hợp nếu tài khoản đã qua identity proofing; không tự áp dụng cho tài khoản vốn chưa xác minh danh tính.

### 10.1. Các yêu cầu quan trọng, tránh nhầm mã khôi phục với OTP đăng nhập

Theo SP 800-63B-4, saved recovery code phải có **ít nhất 64 bit ngẫu nhiên** theo yêu cầu, được lưu ở verifier dưới dạng **hash**, chỉ dùng thành công một lần và phát hành mã mới sau khi sử dụng. Issued recovery code có điều kiện khác: ví dụ mã gửi bằng **SMS/voice tối đa 10 phút**, mã gửi **email tối đa 24 giờ** và phải được giới hạn thử; đây là **quy định cho recovery code**, không cho phép email trở thành out-of-band authenticator của phiên login.

Với tài khoản có khả năng xác thực **tối đa AAL2**, NIST yêu cầu một trong các con đường: **hai recovery code thuộc hai loại phương pháp khác nhau**, hoặc **một recovery code kết hợp một single-factor authenticator còn gắn**, hoặc **lặp lại identity proofing khi tài khoản đã được proofing**. Không được suy rằng *một email mã sáu chữ số là đủ khôi phục mọi tài khoản AAL2*. Với tài khoản đạt AAL3, quy trình còn tùy mức IAL và có yêu cầu riêng; cần đọc đúng quy định thay vì áp một công thức chung.

### 10.2. Quy trình khôi phục an toàn

```mermaid
flowchart TD
  A[Không còn đủ authenticator] --> B[Đưa vào quy trình recovery riêng]
  B --> C[Xác minh bằng phương thức recovery phù hợp IAL/AAL]
  C --> D{Đạt yêu cầu?}
  D -->|Không| E[Không cấp quyền nhạy cảm; hỗ trợ/điều tra]
  D -->|Có| F[Gắn authenticator mới qua kênh bảo vệ]
  F --> G[Thu hồi authenticator mất/bị xâm phạm]
  G --> H[Thông báo đến các kênh đã đăng ký, audit]
  H --> I[Kiểm tra trạng thái phiên và quyền]
```

**Cần phân biệt**: reporting một authenticator **bị mất/đánh cắp** có thể có quy trình bảo vệ khẩn cấp riêng để **đình chỉ** nó; điều đó **không đồng nghĩa** người báo mất được lập tức khôi phục quyền đăng nhập ở AAL cao. Nếu có bằng chứng mất/compromise, authenticator cũ phải được đình chỉ/vô hiệu hóa kịp thời.

## 11. Thiết kế dự phòng không làm hỏng khả năng tiếp cận

Đường dự phòng phải có ích cho những người **không có smartphone, không nghe được cuộc gọi, không dùng được sinh trắc hoặc không thao tác được token có nút nhỏ**.

| Rào cản thực tế | Cách xử lý cần cân nhắc |
|---|---|
| Không dùng smartphone/ứng dụng di động | Khóa bảo mật/token vật lý tương thích hoặc lựa chọn đủ mức theo chính sách; tổ chức có thể cấp phát thiết bị |
| Không có sóng di động, đi công tác quốc tế | TOTP/token hoặc WebAuthn đã đăng ký; kiểm tra vẫn có kết nối tới dịch vụ |
| Hạn chế thị giác/khéo tay | Authenticator tương thích screen reader, PIN thay biometric khi phù hợp, khóa có hình thức dễ thao tác; tránh ép chép mã nhỏ |
| Không dùng được điện thoại khi làm việc | Thiết bị phần cứng khác hoặc phương thức trên máy quản lý theo rủi ro; chuẩn bị trước khi vào khu vực hạn chế |
| Không đọc/nhớ được nhiều mã | Hỗ trợ autofill/copy-paste, thông báo lỗi rõ và phương thức không cần mã nhập tay như WebAuthn |
| Không tự tiếp cận kênh hỗ trợ | Có lựa chọn hỗ trợ tiếp cận được, xác minh độc lập và hướng dẫn rõ ràng, không đòi tiết lộ OTP qua cuộc gọi |

Không chặn **paste/autofill** chỉ vì nghĩ rằng nó làm yếu xác thực. Theo **WCAG 2.2**, khả năng tiếp cận của quá trình xác thực cần được kiểm thử toàn bộ — từ đăng ký, đăng nhập đến mất thiết bị và recovery — chứ không chỉ kiểm tra một ô nhập OTP.

**Đánh đổi đúng:** cấp nhiều phương thức **đều đủ điều kiện bảo đảm** để người dùng chọn, thay vì bắt một nhóm người dùng sử dụng đường yếu hơn hoặc mất hoàn toàn quyền truy cập.

## 12. Bốn tình huống lựa chọn dự phòng

### Tình huống A — Không có sóng di động nhưng điện thoại còn hoạt động

Người dùng có password + SMS OTP, hiện không nhận SMS. Họ đã đăng ký **app TOTP** và vẫn có điện thoại.

**Chọn:** thử TOTP nếu hệ thống cho phép và tổng quy trình đạt AAL/chính sách yêu cầu. TOTP có thể tạo mã khi không có sóng, nhưng cần kết nối verifier để đăng nhập. Về dài hạn, khuyến khích lựa chọn phishing-resistant. **Không chọn:** gửi SMS thêm hàng chục lần hoặc coi hộp thư là thay thế tự động.

### Tình huống B — Hộp thư bị khóa; hệ thống đang gửi recovery link vào đó

Người dùng vẫn còn một **khóa WebAuthn đã đăng ký** và có quyền vào trang quản lý tài khoản.

**Chọn:** xác thực với khóa ở mức phù hợp, vào quy trình thay địa chỉ recovery có xác minh lại và thông báo qua kênh độc lập đã đăng ký. **Không chọn:** tự chuyển thư sang một địa chỉ mới do người chưa xác thực yêu cầu, hoặc gỡ MFA để giải quyết lỗi email.

### Tình huống C — Push gateway lỗi diện rộng

Nhiều người dùng không nhận push, nhưng hệ thống đăng nhập chính vẫn hoạt động. Một số có **khóa bảo mật hoặc app TOTP**; số khác chỉ có push.

**Chọn:** cho nhóm có authenticator khác đủ mức chuyển sang phương thức đã đăng ký. Với người chỉ có push, dùng recovery/kế hoạch gián đoạn phù hợp; không cấp đăng nhập tràn lan bằng mật khẩu đơn lẻ. **Không chọn:** đăng ký một app push mới phụ thuộc chính gateway đang lỗi và coi đó là dự phòng.

### Tình huống D — Mất điện thoại chứa SMS, push và TOTP

Người dùng mất điện thoại; cả ba kênh/phương thức đều nằm trên một thiết bị. Người dùng có **khóa FIDO2 dự phòng** hoặc **mã khôi phục lưu an toàn**.

**Chọn:** xác thực bằng khóa dự phòng nếu đủ mức; nếu không có authenticator phù hợp, chuyển qua recovery theo chuẩn/chính sách, rồi thu hồi các authenticator trên thiết bị mất, gắn phương thức mới và kiểm tra phiên đáng ngờ. **Không chọn:** coi ba lựa chọn trên cùng một điện thoại là ba đường dự phòng độc lập.

## 13. Runbook tối thiểu cho đội hỗ trợ và vận hành

### Khi nhận yêu cầu 'không nhận được OTP/push'

1. **Xác nhận phạm vi:** lỗi một người hay nhiều người; verifier có hoạt động không; kênh nào bị lỗi.
2. **Loại trừ dấu hiệu tấn công:** push lạ, SIM swap, thay email, nhiều lần đăng nhập bất thường. Không yêu cầu người dùng đọc OTP/seed/recovery code cho nhân viên hỗ trợ.
3. **Liệt kê authenticator đã đăng ký** trong hệ thống có phân quyền, không tiết lộ bí mật; xác định phương thức nào còn dùng được.
4. **Đối chiếu AAL và chính sách:** chọn phương thức hợp lệ; nếu không có, dùng quy trình recovery đã định nghĩa.
5. **Kiểm tra hành động sau phục hồi:** hủy yếu tố cũ bị compromise, thông báo qua kênh độc lập, kiểm tra session và các thay đổi quyền.
6. **Ghi nhận sự cố không chứa secret:** loại lỗi, phương thức được sử dụng, quyết định phê duyệt và thời gian xử lý.

### Khi nhiều người dùng bị lỗi cùng lúc

Đây có thể là sự cố hạ tầng. Kích hoạt quy trình incident management cho SMS/push gateway, nhà cung cấp email hoặc IdP; công bố tình trạng qua kênh tin cậy, **không tự động tắt MFA trên diện rộng**. Nếu IdP/verifier chính ngừng hoạt động, ngay cả authenticator TOTP/FIDO2 hoạt động tốt vẫn không thể tự xác minh hoặc tạo phiên mới. Phải dựa vào **khả năng chịu lỗi và kế hoạch khôi phục dịch vụ**, không phát minh đường vòng không giám sát.

## 14. Bảng tránh sai lầm thường gặp

| Nhận định sai | Vì sao nguy hiểm | Cách hiểu đúng |
|---|---|---|
| 'SMS lỗi thì gửi mã qua email là MFA tương đương' | Email không phải out-of-band authenticator theo NIST 2025 | Dùng authenticator hợp lệ đã đăng ký hoặc recovery riêng |
| 'App TOTP offline nên đăng nhập được dù IdP hỏng' | Không có nơi kiểm chứng mã/tạo phiên | Cần verifier còn hoạt động hoặc kế hoạch khôi phục IdP |
| 'Push không đến thì bỏ MFA vài phút' | Kẻ tấn công có thể cố tình gây mất push để ép downgrade | Chỉ dùng backup đủ mức hoặc recovery có kiểm soát |
| 'Hai số điện thoại là dự phòng độc lập' | Có thể cùng nhà mạng/thiết bị, đều chịu SIM swap/PSTN risk | Đa dạng công nghệ, không chỉ thêm số |
| 'Mã recovery một lần = lần đăng nhập AAL3' | Recovery là quy trình riêng, không tự đáp ứng authenticator AAL3 | Áp dụng yêu cầu recovery theo IAL/AAL, gắn lại authenticator hợp lệ |
| 'Người dùng còn session nên có thể đổi MFA tùy ý' | Session có thể bị cướp; thay authenticator là hành động nhạy cảm | Yêu cầu reauth phù hợp, audit và thông báo |
| 'Hai passkey đồng bộ cùng cloud là hai nguồn độc lập' | Có thể cùng tài khoản/đường recovery | Đánh giá điểm lỗi chung, cân nhắc backup khác hệ sinh thái |
| 'Một phương thức mạnh phù hợp với mọi người' | Thiết bị/khả năng tiếp cận khác nhau | Cho lựa chọn đủ chuẩn với hỗ trợ hợp lý |

## 15. Bài tập thực hành

### Bài 1 — Chọn dự phòng khi mất kênh

Một nhân viên chỉ không nhận SMS khi đi nước ngoài, vẫn có Internet và **passkey đã đăng ký**. Đề xuất lựa chọn phù hợp và giải thích vì sao không cần mở một kênh email OTP mới.

**Đáp án định hướng:** sử dụng passkey ở mức bảo đảm phù hợp khi verifier hoạt động. Email không được dùng như out-of-band authenticator thay SMS theo NIST; thay kênh không có nghĩa thay đúng yếu tố.

### Bài 2 — Push lỗi hay dấu hiệu xâm nhập?

Một người dùng báo không nhận push nhưng hệ thống ghi nhận nhiều yêu cầu push vào đêm trước khi người này không hề đăng nhập. Hãy nêu các bước cần thực hiện **trước khi** cấp phương án dự phòng.

**Đáp án:** kiểm tra lịch sử phiên, chống push bombing, từ chối các yêu cầu lạ, xác minh trạng thái credential và thiết bị; không tự chuyển sang SMS/email khi có dấu hiệu kẻ tấn công đang kích hoạt MFA.

### Bài 3 — Mất tất cả authenticator trên một điện thoại

Tài khoản có password, SMS, TOTP và push trên điện thoại đã mất. Giải thích vì sao ba lựa chọn sau mật khẩu không có tính độc lập tốt, cách chuẩn bị trước và hướng recovery khi đã mất thiết bị.

**Đáp án:** cả ba phụ thuộc cùng thiết bị. Nên gắn khóa FIDO2/token độc lập hoặc backup phù hợp trước sự cố. Khi mất toàn bộ, dùng recovery có xác minh, thu hồi yếu tố cũ và thêm authenticator mới; không cấp quyền chỉ qua email bất ngờ.

### Bài 4 — Khôi phục AAL2 theo NIST 2025

Một tài khoản có AAL tối đa là AAL2, chưa còn authenticator nhiều yếu tố để sử dụng. Bộ phận hỗ trợ đề xuất chỉ cần một mã email. Theo các lựa chọn recovery trong NIST SP 800-63B-4, cần đánh giá những tổ hợp hoặc phương pháp nào?

**Đáp án:** hai recovery code từ hai lớp phương pháp khác nhau; hoặc một recovery code kết hợp single-factor authenticator còn gắn; hoặc repeated identity proofing nếu tài khoản đã được proofing. Một mã email đơn độc không tự thỏa yêu cầu đó.

### Bài 5 — Hệ thống SMS/IdP cùng lúc gián đoạn

Ứng dụng OTP trên điện thoại vẫn hiện mã nhưng máy chủ xác thực trung tâm không phản hồi. Tại sao không thể dùng mã đó để tạo phiên từ xa, và đội vận hành nên ưu tiên điều gì?

**Đáp án:** OTP phải được verifier kiểm chứng. Khi IdP ngừng hoạt động, khôi phục/dự phòng hạ tầng xác thực là biện pháp chính; không bỏ qua kiểm chứng mã để cấp phiên.

## 16. Checklist quyết định và vận hành

- [ ] Đã phân loại sự cố: SMS, email, push, mất authenticator, verifier/IdP hoặc dấu hiệu tấn công.
- [ ] Đã biết **tài khoản đang có authenticator nào được gắn**, loại yếu tố và mức bảo đảm từng phương thức.
- [ ] Có ít nhất một **lựa chọn thay thế không phụ thuộc trực tiếp kênh chính** khi điều kiện người dùng và chính sách cho phép.
- [ ] Không dùng email làm out-of-band authenticator; phân biệt rõ email recovery code và email OTP login.
- [ ] Đánh giá PSTN/SMS/voice là restricted theo NIST nếu tổ chức áp dụng chuẩn; cung cấp phương thức không restricted ở cùng AAL.
- [ ] Dự phòng không hạ AAL/chính sách bắt buộc chống phishing hoặc biến recovery thành bypass.
- [ ] Người dùng được khuyến khích đăng ký và **kiểm tra backup trước sự cố**; được hỗ trợ khi không có smartphone/sensor/cổng phần cứng phù hợp.
- [ ] Việc gắn mới, đổi liên hệ, thu hồi và recovery có xác minh, chống lạm dụng, thông báo và audit.
- [ ] Recovery code có vòng đời và giới hạn thử phù hợp; không lưu plaintext trong log/ticket.
- [ ] Có playbook ứng phó sự cố diện rộng; verifier/IdP mất kết nối không được 'giải quyết' bằng việc bỏ qua MFA.
- [ ] Theo dõi tỷ lệ fallback, thời gian khôi phục, sự cố chiếm tài khoản và khả năng tiếp cận của người dùng.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): phương thức, AAL, OTP, out-of-band và xử lý authenticator bị mất.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): email không dùng làm out-of-band authenticator, PSTN bị hạn chế, các loại cryptographic/OTP authenticators.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): đăng ký backup, account recovery, mã khôi phục, kênh thông báo và thu hồi yếu tố bị compromise.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): lựa chọn theo AAL1/AAL2/AAL3 và các yêu cầu chống phishing.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery codes, nhiều phương thức MFA, đổi factor, tránh bypass và ứng phó khi mất thiết bị.
- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication và các nguyên tắc về khả năng tiếp cận quy trình xác thực.
