# Gắn thử thách với phương tiện, tài khoản, phiên, mục đích và giao dịch

Một người dùng vừa xác thực bằng passkey để **xem hồ sơ**. Vài giây sau, hệ thống lại chấp nhận kết quả ấy để **thêm khóa bảo mật mới** hoặc **chuyển tiền**. Dù chữ ký xác thực ban đầu hoàn toàn hợp lệ, việc tái sử dụng nó cho một mục đích khác là lỗi nghiêm trọng: hệ thống đã kiểm tra được *bằng chứng xác thực* nhưng không kiểm tra đúng *ngữ cảnh mà bằng chứng được cấp cho*.

Trong một luồng xác thực an toàn, **thử thách (challenge)** phải gắn với **phương tiện xác thực, tài khoản, phiên/yêu cầu, mục đích và — khi cần phê duyệt thao tác nhạy cảm — giao dịch cụ thể**. Bên xác minh (*verifier*) phải kiểm tra tất cả những ràng buộc đó trước khi ghi nhận xác thực thành công hoặc cho phép thực hiện hành động.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** của kiến thức **bảo mật xác thực đa yếu tố (MFA)** nói chung. Các nguyên tắc độc lập với ngôn ngữ lập trình, framework, giao diện hay nhà cung cấp danh tính.

> **Thông điệp chính:** Một bằng chứng mật mã đúng không đương nhiên hợp lệ cho **mọi người, mọi phiên, mọi mục đích và mọi giao dịch**. Hệ thống phải xác nhận **đúng bằng chứng, đúng ngữ cảnh, đúng thời điểm và chưa được sử dụng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **challenge/nonce**, **credential**, **phiên đăng nhập**, **mục đích xác thực** và **giao dịch cần phê duyệt**.
- Giải thích vì sao thử thách phải có tính ngẫu nhiên, thời hạn hữu hạn và chống dùng lại.
- Xác định dữ liệu phía verifier cần lưu để ràng buộc thử thách với **account, authenticator, session, action, transaction**.
- Hiểu cách WebAuthn kiểm tra **challenge, credential, chữ ký, RP ID, origin, UP/UV**.
- Nhận ra giới hạn của TOTP/HOTP, SMS OTP và push đối với **ràng buộc mật mã theo giao dịch**.
- Thiết kế **step-up authentication** khác với việc chấp thuận nội dung một giao dịch.
- Phát hiện lỗi **cross-account, cross-session, cross-purpose, replay, race condition** và **time-of-check/time-of-use (TOCTOU)**.
- Xây dựng quy trình hủy, hết hạn, thu hồi và thay đổi dữ liệu giao dịch mà không giữ lại phê duyệt cũ.
- Lập ma trận kiểm thử cùng tiêu chí chấp nhận để đánh giá một luồng xác thực được ủy quyền.

## 2. Năm đối tượng phải phân biệt

| Đối tượng | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Challenge/nonce** | Giá trị mới, khó dự đoán, dùng chứng minh phản hồi thuộc một lượt xác thực | Một chuỗi ngẫu nhiên do verifier phát cho WebAuthn |
| **Authenticator/credential** | Phương tiện hoặc bí mật/khóa được phép tạo bằng chứng | Passkey, khóa FIDO2, ứng dụng TOTP, thiết bị push đã liên kết |
| **Tài khoản (account/subject)** | Danh tính mà kết quả xác thực được ghi nhận cho | Một account ID nội bộ ổn định |
| **Phiên/yêu cầu (session/request)** | Ngữ cảnh cụ thể đang chờ hoàn tất xác thực | Một phiên web đang đăng nhập hoặc một step-up request |
| **Mục đích và giao dịch (purpose/transaction)** | Vì sao cần xác thực và những dữ liệu/hành động nào được phép | Đăng nhập, thêm passkey, đổi email, duyệt chuyển tiền đến người nhận X |

Một **challenge** không phải mật khẩu, không phải session cookie và không nên được sử dụng như token mang quyền truy cập. Nó là **đầu vào của một nghi thức xác minh**.

**Tài khoản** và **phiên** cũng khác nhau: cùng một người có thể mở nhiều tab, nhiều trình duyệt hoặc nhiều thiết bị đồng thời. Một phản hồi hợp lệ cho phiên A không được tự động hoàn tất yêu cầu đang chờ ở phiên B.

## 3. “Gắn thử thách” nghĩa là gì?

Có hai lớp cần tách biệt:

**Lớp 1 – Ràng buộc trong giao thức mật mã.** Một giao thức như WebAuthn buộc phản hồi liên quan tới challenge cụ thể và ngữ cảnh RP/origin. Verifier phải kiểm tra chứng cứ đó bằng khóa đã đăng ký.

**Lớp 2 – Ràng buộc nghiệp vụ tại verifier.** Server biết challenge đang thuộc account nào, credential nào được chấp nhận, phiên nào khởi tạo, mục đích gì và — nếu cần — giao dịch nào đang chờ. Server từ chối việc dùng kết quả hợp lệ cho một ngữ cảnh khác.

Có đủ lớp 1 nhưng thiếu lớp 2 vẫn có thể xảy ra lỗi. Ví dụ, chữ ký WebAuthn đúng cho một challenge có thể bị ứng dụng gắn nhầm sang tài khoản khác nếu hệ thống chỉ dựa vào trường account do client gửi.

Ngược lại, chỉ lưu vài trường `account_id`, `purpose` trong trình duyệt rồi tin chúng cũng không đủ. **Các ràng buộc quyết định phải được quản lý hoặc bảo vệ tính toàn vẹn ở phía verifier**, không lấy giá trị do client tùy ý sửa làm nguồn sự thật.

### Sơ đồ khái niệm

```mermaid
flowchart LR
    U["Yêu cầu thao tác"] --> V["Verifier tạo challenge"]
    V --> B["Bản ghi đang chờ:<br/>account, credential, session,<br/>purpose, transaction, expiry"]
    V --> A["Authenticator"]
    A --> R["Bằng chứng / phản hồi"]
    R --> C{"Xác minh mật mã<br/>và mọi ràng buộc"}
    B --> C
    C -->|"Đạt"| S["Tiêu thụ challenge<br/>và cấp quyền đúng mục đích"]
    C -->|"Sai / hết hạn"| X["Từ chối + ghi sự kiện"]
```

## 4. Tạo challenge đúng: mới, khó đoán, có hạn

Với **challenge ngẫu nhiên** của giao thức mật mã, nên:

1. Sinh từ **bộ tạo số ngẫu nhiên mật mã (CSPRNG)** đáng tin cậy.
2. Sử dụng **entropy đủ mạnh**, ví dụ 128 bit hoặc hơn cho challenge ngẫu nhiên do ứng dụng tạo theo chính sách và yêu cầu giao thức.
3. Tạo **challenge mới cho từng yêu cầu độc lập**; không dùng một giá trị cố định cho mỗi tài khoản.
4. Có **thời hạn ngắn, rõ ràng**, nhưng chọn thời gian theo khả năng sử dụng và rủi ro, không lấy một con số bất biến cho mọi cơ chế.
5. Ràng buộc với bản ghi pending và **tiêu thụ hoặc vô hiệu hóa sau khi hoàn tất**.
6. Hủy khi tài khoản/phiên/chính sách hoặc nội dung giao dịch liên quan không còn hợp lệ.

**Base64url, chuỗi thập lục phân hay QR chỉ là cách biểu diễn.** Chúng không tự tạo entropy. Giá trị lấy từ timestamp, số thứ tự yêu cầu hoặc email người dùng rồi mã hóa trông phức tạp vẫn có thể dự đoán được.

### Phân biệt thời hạn

- **Thời hạn challenge:** khoảng thời gian một thử thách còn có thể nhận phản hồi.
- **Thời hạn phiên đăng nhập:** khoảng thời gian người dùng đã xác thực được tiếp tục truy cập.
- **Độ mới của MFA/step-up:** khoảng thời gian kết quả xác thực được chấp nhận cho loại thao tác đã định.
- **Thời hạn giao dịch chờ phê duyệt:** khoảng thời gian nội dung giao dịch còn được phép thực hiện nếu đã được xác nhận.

Đó là **bốn chính sách khác nhau**. Challenge hết hạn không đồng nghĩa phiên đang đăng nhập phải hết hạn; một phiên còn hiệu lực cũng không bảo đảm step-up cho giao dịch hiện tại còn mới.

## 5. Bản ghi thử thách ở phía verifier

Một mô hình dữ liệu khái niệm:

```yaml
challenge_id: "req-example-123"
challenge_digest: "sha256-of-opaque-random-challenge"
account_id: "account-42"
session_binding: "opaque-session-reference"
purpose: "ADD_AUTHENTICATOR"
allowed_authenticator_ids:
  - "credential-17"
transaction_id: null
transaction_version: null
transaction_digest: null
required_assurance: "phishing-resistant-with-uv"
created_at: "2030-02-18T08:00:00Z"
expires_at: "2030-02-18T08:03:00Z"
status: "PENDING"
attempt_count: 0
```

**Đây là schema minh họa, không phải cấu hình hay một định dạng chuẩn.** `challenge_digest` chỉ tượng trưng cho cách lưu/tra cứu phù hợp; một triển khai WebAuthn có thể lưu challenge nguyên gốc được bảo vệ trong session store hoặc lưu giá trị băm để so khớp. `session_binding` là tham chiếu an toàn phía server, **không phải session token cần xuất vào log**.

| Trường | Ràng buộc chống lỗi gì? |
| --- | --- |
| `challenge_id` / giá trị challenge | Định danh đúng yêu cầu và ngăn dùng bằng chứng cũ |
| `account_id` | Tránh xác nhận nhầm người hoặc chuyển chứng thực sang tài khoản khác |
| `allowed_authenticator_ids` | Chỉ chấp nhận credential được gắn và còn hiệu lực cho account đó |
| `session_binding` | Tránh dùng phản hồi từ một tab/thiết bị/phiên khác |
| `purpose` | Ngăn dùng chứng thực đăng nhập cho thao tác đổi quyền/đổi MFA |
| `transaction_id/version/digest` | Ràng buộc phê duyệt với nội dung giao dịch bất biến |
| `required_assurance` | Ngăn hạ yêu cầu MFA, UV hoặc chống phishing giữa các bước |
| `expires_at` | Giới hạn giá trị của phản hồi bị giữ lại |
| `status/attempt_count` | Chống replay, giới hạn thử và xử lý cạnh tranh |

**Lưu giá trị an toàn và hạn chế truy cập.** Không đưa toàn bộ phiên, khóa riêng, OTP, seed hoặc dữ liệu giao dịch nhạy cảm vào log chỉ để tiện gỡ lỗi.

## 6. Ràng buộc với phương tiện: đúng credential, đúng trạng thái

**Đúng chữ ký không đủ nếu dùng sai khóa.** Verifier phải biết credential được chấp nhận thuộc tài khoản nào, đã được đăng ký hợp lệ chưa và còn hoạt động hay không.

Ví dụ với passkey:

- Credential ID chỉ là thông tin tra cứu; cần kiểm tra **khóa công khai và sự liên kết với account**.
- Authenticator đã bị thu hồi/đình chỉ **không được tiếp tục xác thực** dù vẫn có khả năng ký.
- Khi yêu cầu **User Verification (UV)**, phải kiểm tra UV trong bằng chứng đã xác minh.
- Nếu chính sách bắt buộc **khóa do tổ chức quản lý/khóa gắn thiết bị**, cần thêm các bằng chứng và thuộc tính phù hợp; không suy ra từ tên thiết bị.
- Khi có nhiều credential hợp lệ, verifier có thể cho phép một **tập credential** thay vì một ID duy nhất, nhưng phải ghi và kiểm tra tập cho phép **theo account và chính sách**.

### Bẫy “đổi phương thức giữa chừng”

Giả sử giao dịch yêu cầu passkey có UV nhưng client chuyển sang OTP SMS. Nếu verifier chấp nhận kết quả SMS chỉ vì cùng account, đó là **downgrade**. Chính sách mức bảo đảm phải là quyết định phía server, gắn với yêu cầu pending; client chỉ có thể chọn phương thức nằm trong tập được phép.

**Nhiều phương tiện không đồng nghĩa nhiều yếu tố** nếu chúng cùng một loại bằng chứng hoặc cùng bí mật bị sao chép. Phải kiểm tra điều kiện MFA thực tế theo chính sách.

## 7. Ràng buộc với tài khoản: tránh xác thực nhầm người

Một challenge có thể được khởi tạo khi người dùng nhập địa chỉ email, nhưng **email hiển thị không nhất thiết là định danh nội bộ ổn định**.

Thiết kế tốt nên:

- Tạo account reference dựa trên **định danh đã phân giải ở server**, không chỉ trường tên tài khoản do client gửi ở bước cuối.
- Gắn challenge với đúng account; không chấp nhận client thay account sau khi challenge đã phát.
- Với đăng nhập không cần khai báo tên tài khoản trước (discoverable passkeys), giải quyết credential → account theo bản ghi tin cậy và kiểm tra đầy đủ, rồi buộc nó khớp với ngữ cảnh kỳ vọng nếu có.
- Xử lý account bị khóa, bị xóa, đổi trạng thái hoặc mất quyền **trước khi cấp phiên**.
- Không cho ID của người dùng A đi kèm bằng chứng từ credential thuộc B rồi tạo phiên của A.

**Ví dụ lỗi:** trình duyệt gửi `account_id=A` cùng WebAuthn assertion hợp lệ của credential B; hệ thống chỉ xác minh chữ ký của B rồi phát session cho A. Đây là lỗi **cross-account binding** rất nghiêm trọng.

**Kết quả đúng:** chỉ tạo phiên cho account đã được xác minh theo credential và đúng quy trình, hoặc từ chối khi account chưa khớp.

## 8. Ràng buộc với phiên: hai tab không phải một yêu cầu

Một tài khoản có thể có đồng thời:

- Tab A đang đăng nhập bằng passkey.
- Tab B đang thay email khôi phục.
- Điện thoại C đang xác nhận một giao dịch khác.

Nếu cùng một challenge hoặc cùng một trạng thái “MFA đã đạt” được chia sẻ vô điều kiện, bằng chứng từ A có thể vô tình làm B/C hoàn tất.

### Quy tắc thiết kế

1. Mỗi lượt xác thực/step-up có **request ID riêng** và đối chiếu với challenge riêng.
2. Ràng buộc request với **phiên đang chờ** hoặc một cơ chế tương đương dành cho luồng đăng nhập chưa có session hoàn chỉnh.
3. Khi xác thực hoàn tất, cập nhật **đúng yêu cầu**; không đặt một cờ toàn cục `user_mfa_ok=true` để mọi hành động cùng sử dụng.
4. Nếu session ID được **luân chuyển sau đăng nhập** nhằm chống session fixation, phải chuyển ngữ cảnh pending sang session mới bằng cơ chế tin cậy, không chỉ so cookie đã cũ.
5. Khi logout, hủy phiên, nghi chiếm phiên hoặc thay đổi trạng thái bảo mật trọng yếu, vô hiệu hóa những yêu cầu liên quan theo chính sách.

**Lưu ý:** với luồng xác thực liên thiết bị, phía authenticator có thể ở thiết bị khác; **session binding là liên kết phía verifier của yêu cầu được khởi tạo**, không phải yêu cầu hai thiết bị chia sẻ cùng cookie.

## 9. Ràng buộc với mục đích: đăng nhập khác đổi khóa

Các mục đích cần phân biệt thường gồm:

| Mục đích | Hành động được phép khi thành công | Điều không được tự suy ra |
| --- | --- | --- |
| `LOGIN` | Tạo phiên đăng nhập ở mức bảo đảm được chứng minh | Không đồng nghĩa cho phép mọi thay đổi nhạy cảm |
| `STEP_UP_PROFILE` | Xác thực lại trước thao tác hồ sơ được định rõ | Không phải quyền thay MFA hay duyệt tiền |
| `ADD_AUTHENTICATOR` | Tiếp tục quy trình liên kết yếu tố mới | Không được bỏ xác minh enrollment/credential mới |
| `REMOVE_AUTHENTICATOR` | Xem xét thu hồi yếu tố theo policy | Không tự xóa yếu tố cuối hoặc mở recovery yếu |
| `CHANGE_RECOVERY` | Đổi kênh khôi phục đúng điều kiện | Không tái sử dụng cho reset mật khẩu khác |
| `AUTHORIZE_TRANSACTION` | Phê duyệt đúng giao dịch cụ thể | Không chấp thuận toàn bộ giao dịch tương lai |
| `ACCOUNT_RECOVERY` | Thực hiện các bước phục hồi có kiểm soát | Không mặc nhiên tạo phiên quản trị đầy đủ |

Đây là **nhãn nghiệp vụ minh họa**, không phải những hằng số bắt buộc của tiêu chuẩn.

### Lỗi “đúng MFA, sai mục đích”

Người dùng xác thực để **xem dữ liệu**. Hệ thống lại dùng cùng kết quả như bằng chứng đã xác thực **đổi số điện thoại**. Kể cả challenge và chữ ký đều hợp lệ, việc chuyển mục đích làm thay đổi ý nghĩa của sự chấp thuận.

**Nguyên tắc:** khi mục đích thay đổi, phải có **yêu cầu/challenge mới hoặc cơ chế nâng mức đã được định nghĩa rõ**, được verifier kiểm tra; không nhờ một trường `purpose` mà client có thể thay tùy ý.

## 10. Ràng buộc với giao dịch: xác thực người khác với phê duyệt nội dung

**Authentication** chứng minh người đang thực hiện một bước có quyền kiểm soát danh tính/credential.

**Transaction authorization** yêu cầu người dùng **kiểm tra và đồng ý với một hành động cụ thể**, chẳng hạn chuyển 20 triệu đồng tới người nhận X, cấp quyền quản trị cho tài khoản Y hoặc xóa một bộ dữ liệu.

Một lần WebAuthn đăng nhập thành công **không tự chứng minh** người dùng đã đọc và chấp nhận **số tiền, người nhận hoặc quyền** của một giao dịch phát sinh sau đó.

### Ví dụ giao dịch cần bảo vệ

Giả sử người dùng tạo yêu cầu:

| Trường | Giá trị minh họa |
| --- | --- |
| Loại | Chuyển tiền |
| Tài khoản nguồn | `SOURCE-001` |
| Người nhận | `BENEFICIARY-778` |
| Số tiền | `20.000.000 VND` |
| Ghi chú | “Thanh toán hợp đồng” |
| Mã giao dịch | `TX-2048` |

Người dùng phải xác nhận **những dữ liệu quan trọng** được server dùng khi thực thi. Nếu attacker thay người nhận thành `BENEFICIARY-999` sau khi người dùng xác thực, chứng cứ phê duyệt cũ không được coi là hợp lệ cho nội dung mới.

### Bản rút gọn giao dịch phải nhất quán

Một cách thiết kế là verifier lưu **snapshot bất biến** của dữ liệu giao dịch quan trọng, phiên bản hoặc digest trên một biểu diễn xác định:

```text
Transaction binding (khái niệm)

transaction_id: TX-2048
transaction_version: 3
type: TRANSFER
source_id: SOURCE-001
beneficiary_id: BENEFICIARY-778
amount_minor_units: 20000000
currency: VND
policy_version: 7
digest: HASH(canonical_transaction_snapshot)
```

**Không dùng mã giao dịch đơn lẻ nếu bản ghi dưới mã đó có thể bị sửa mà challenge vẫn còn hợp lệ.** Đảm bảo snapshot/phiên bản/digest bám sát **dữ liệu thực thi cuối cùng**, bao gồm những trường có ý nghĩa bảo mật.

### Canonicalization quan trọng

Phải thống nhất biểu diễn trước khi băm hoặc so sánh:

- Số tiền ở **đơn vị nhỏ nhất** với quy tắc tiền tệ rõ; không so chuỗi định dạng theo vùng.
- **Định danh người nhận thực** đã được server xác minh, không chỉ tên hiển thị.
- Đồng tiền, tài khoản nguồn, loại hành động, quyền/vai trò và phiên bản giao dịch.
- Cách xử lý giá trị rỗng, thứ tự trường, Unicode và số học để không có hai diễn giải.
- Những thay đổi nghiệp vụ quan trọng phải tạo **phiên bản hoặc thử thách mới**.

Một digest khớp có giá trị **tính toàn vẹn dữ liệu** khi được tính và bảo vệ đúng. Nó **không tự chứng minh người dùng đã nhìn thấy hoặc hiểu nội dung**.

## 11. Liên kết xác nhận người dùng với nội dung nhìn thấy

Một kiểu tấn công phổ biến: giao diện hiển thị “Chuyển 20 triệu cho A”, nhưng server hoặc mã độc đã chuẩn bị “Chuyển 200 triệu cho B”.

Để giảm rủi ro:

1. Dữ liệu xác nhận phải đến từ **nguồn giao dịch tin cậy phía server**, không chỉ một bản ghi tùy ý ở client.
2. Người dùng thấy **các trường quan trọng**: đối tượng, số tiền, đồng tiền, quyền hoặc hậu quả.
3. Hành động xác nhận phải liên quan tới **đúng giao dịch đang chờ**, với thời hạn và trạng thái riêng.
4. Nếu giao dịch bị sửa sau khi hiển thị hoặc xác thực, **hủy phê duyệt và yêu cầu làm lại**.
5. Nếu mức rủi ro cao, cân nhắc **màn hình/thiết bị xác nhận độc lập hoặc cơ chế ký nội dung giao dịch có bảo đảm**, sau khi đánh giá khả năng thiết bị thật sự hiển thị dữ liệu đáng tin.

**Giới hạn WebAuthn:** WebAuthn tiêu chuẩn ràng buộc chữ ký với challenge, RP ID/origin và dữ liệu giao thức. Việc đưa **digest giao dịch** vào một bản ghi challenge ở server giúp ràng buộc **quy trình nghiệp vụ**, nhưng **không tự biến chữ ký WebAuthn thành chữ ký phê duyệt mọi chi tiết giao dịch đã được hiển thị một cách an toàn trên authenticator**. Muốn bảo đảm “người dùng đã xác nhận chính nội dung này trên thiết bị tin cậy”, cần thêm nghi thức/giao diện đáng tin phù hợp.

Tham khảo [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html) về chống thay đổi nội dung và kiểm tra trước khi thực thi.

## 12. WebAuthn: những ràng buộc đã có trong giao thức

Khi xác thực bằng FIDO2/WebAuthn:

1. RP phát **challenge mới** và ghi lại ngữ cảnh đang chờ.
2. Trình duyệt/client yêu cầu authenticator sử dụng credential phù hợp với **RP ID**.
3. Authenticator tạo **assertion** chứa dữ liệu authenticator và chữ ký.
4. Verifier kiểm tra **challenge** phản hồi đúng yêu cầu ban đầu.
5. Verifier kiểm tra **origin**, **RP ID hash** và các điều kiện ngữ cảnh tương ứng.
6. Verifier xác minh **chữ ký** với khóa công khai đã lưu và credential thuộc đúng account.
7. Verifier kiểm tra **User Presence (UP)**, **User Verification (UV)** khi chính sách yêu cầu, cùng các thông tin liên quan.
8. Verifier mới kiểm tra **session, purpose, transaction** trong bản ghi server và quyết định có chấp nhận hay không.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant B as Trình duyệt
    participant RP as Verifier / RP
    participant K as Passkey / Khóa
    U->>B: Bắt đầu step-up cho giao dịch T
    B->>RP: Yêu cầu xác thực giao dịch
    RP->>RP: Lưu challenge C + account + session + purpose + version(T)
    RP-->>B: Challenge C, RP ID, UV policy
    B->>K: Yêu cầu ký WebAuthn
    K->>U: UP / PIN / sinh trắc nếu cần
    K-->>B: Assertion chứa chữ ký
    B->>RP: Gửi assertion và request context
    RP->>RP: Kiểm tra WebAuthn và bản ghi C
    RP->>RP: So khớp transaction version + quyền
    RP-->>B: Phê duyệt / từ chối đúng thao tác T
```

### Không suy diễn quá mức về UV

UV cho biết authenticator báo đã xác minh người dùng theo cơ chế cục bộ. Nó **không chứng minh người dùng đồng ý với số tiền hoặc quyền được hiển thị**. Vì vậy, giao dịch giá trị cao cần kiểm soát xác nhận **nội dung** bên cạnh UV.

### Tại sao WebAuthn chống phishing hiệu quả?

Một trang giả ở origin không phù hợp thường không thể lấy được chữ ký hợp lệ cho RP thật do ràng buộc RP ID/origin. Nhưng bảo vệ này **không tự ngăn chiếm session, enrollment sai, mã độc điều khiển giao diện hoặc recovery yếu**.

Nguồn chuẩn: [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/).

## 13. TOTP/HOTP và SMS OTP không giống challenge mật mã WebAuthn

Đây là điểm dễ hiểu sai nhất của bài.

| Cơ chế | Đầu vào để tạo bằng chứng | Ràng buộc vốn có với giao dịch? | Điều verifier cần làm |
| --- | --- | --- | --- |
| **TOTP** | Shared secret và bước thời gian | **Không**; mã không chứa account/session/purpose/transaction | Gắn lượt nhập mã với yêu cầu pending, chống replay, giới hạn thử |
| **HOTP** | Shared secret và counter | **Không**; mã phụ thuộc counter, không ký nội dung nghiệp vụ | Đồng bộ counter, chống replay, giới hạn thử và gắn luồng |
| **SMS/email OTP** | Mã ngẫu nhiên do server phát cho một luồng cụ thể | Có thể **ràng buộc tại server** với request; mã không tự là bằng chứng chống phishing | Gắn mã với account/session/purpose, bảo vệ kênh, TTL, one-use, rate limit |
| **Push/OOB** | Yêu cầu gửi đến authenticator đã đăng ký | Phụ thuộc thiết kế; có thể gắn request/transaction | Xác minh thiết bị/kênh, ý định người dùng, dữ liệu xác nhận và request ID |
| **WebAuthn** | Khóa riêng ký dữ liệu chứa challenge/RP context | Có ràng buộc mật mã với **challenge/RP**; giao dịch cần thiết kế thêm ở lớp nghiệp vụ | Xác minh chữ ký và các ràng buộc server, giao dịch và mục đích |

**Không thể làm TOTP “ký giao dịch” chỉ bằng cách viết thêm `transaction_id` bên cạnh mã trong request.** Mã TOTP được tính từ seed và thời gian; nó không phụ thuộc transaction ID. Việc ràng buộc account/session/purpose bằng **trạng thái verifier** giúp hạn chế sử dụng sai luồng, nhưng không tạo ra cùng tính chất mật mã hoặc chống phishing như WebAuthn.

### OTP theo từng yêu cầu vẫn cần chống đoán

Nếu verifier phát mã riêng qua SMS hoặc phương thức OOB, mã có thể được lưu kèm `challenge_id`, `account_id`, `session_binding`, `purpose` và TTL. Tuy nhiên, một mã ngắn vẫn có thể bị đoán/phishing nếu thiếu **giới hạn thử và bảo vệ kênh**.

**Email OTP không được mặc định coi là authenticator OOB đạt NIST SP 800-63B-4**. Việc dùng email cho xác minh địa chỉ hoặc recovery cần được đánh giá riêng theo mục đích.

## 14. Push approval và “xác nhận nhầm giao dịch”

Ví dụ nhân viên khởi tạo đăng nhập trên laptop, nhận push trên điện thoại:

- **Luồng yếu:** màn hình chỉ ghi “Có yêu cầu đăng nhập, đồng ý không?”; người dùng có thể chấp thuận một yêu cầu của kẻ tấn công.
- **Luồng tốt hơn:** authenticator đã đăng ký nhận request riêng, giao diện hiển thị ngữ cảnh và có thao tác người dùng phù hợp; kết quả được verifier gắn với request ID đang chờ.
- **Với giao dịch nhạy cảm:** ứng dụng xác nhận cần hiển thị **nội dung giao dịch đáng tin cậy**, không chỉ tên tài khoản hoặc vị trí gần đúng.

### Nguyên tắc để tránh lạm dụng

- Đừng coi mọi phản hồi **“Approve”** từ cùng một thiết bị là phê duyệt cho **mọi yêu cầu đang chờ**.
- Mỗi push có **định danh riêng** và chỉ hoàn tất đúng request.
- Chặn phản hồi cũ, phản hồi sau khi hủy hoặc từ authenticator đã bị thu hồi.
- Chống **MFA fatigue**: giới hạn số lần gửi, có nút từ chối/báo cáo.
- Với OOB theo tiêu chuẩn NIST, cần đánh giá **cơ chế chuyển bí mật giữa hai kênh** theo các yêu cầu áp dụng; chỉ hiển thị cùng số rồi bấm “Đồng ý” không tự chứng minh đủ.
- Hướng dẫn người dùng chỉ xác nhận thao tác **do chính họ khởi tạo** và có thông tin khớp.

**Number matching giúp giảm bấm nhầm**, nhưng không tự biến một luồng push thành phương thức chống phishing hoặc phê duyệt nội dung giao dịch mạnh.

## 15. Luồng step-up: khi nào được dùng lại kết quả MFA?

Đăng nhập thành công không có nghĩa người dùng phải thực hiện lại MFA cho **mọi cú nhấp**. Hệ thống có thể xây dựng chính sách **độ mới xác thực** và mức bảo đảm theo từng hành động.

Tuy nhiên phải xác định:

- Một kết quả MFA thuộc **account/phiên nào**?
- Mức bảo đảm được chứng minh là gì (ví dụ có UV hoặc phishing-resistant)?
- Nó được thực hiện **khi nào**, còn đủ mới cho hành động này không?
- Nó có được cấp cho **mục đích sử dụng lại được phép** hay không?
- Hành động hiện tại là truy cập thường, đổi yếu tố hay phê duyệt một giao dịch **cụ thể**?

**Hai mô hình khác nhau:**

1. **Step-up theo phiên:** sau khi hoàn tất MFA, phiên được nâng mức bảo đảm trong khoảng thời gian/điều kiện do chính sách xác định. Chỉ áp dụng cho tập hành động được phép.
2. **Phê duyệt theo giao dịch:** bằng chứng chỉ hợp lệ cho **một giao dịch cụ thể**, không thể dùng lại để phê duyệt giao dịch tiếp theo.

Nếu nghiệp vụ yêu cầu xác nhận nội dung giao dịch, **không thay thế bằng một cờ “MFA trong 5 phút gần đây”** mà không có ràng buộc giao dịch.

## 16. Máy trạng thái của một yêu cầu xác thực/giao dịch

Một mô hình an toàn cần trạng thái rõ ràng:

```text
CREATED
   |
   | Sinh challenge / snapshot / policy
   v
PENDING
   |    \
   |     \--- hết hạn / user hủy / trạng thái thay đổi --> INVALIDATED
   |
   | Bằng chứng đúng, kiểm tra toàn bộ ràng buộc
   v
VERIFIED
   |
   | Kiểm tra lần cuối transaction snapshot + phân quyền
   v
AUTHORIZED
   |
   | Thực thi đúng một lần
   v
EXECUTED

Bất kỳ trạng thái nào không hợp lệ --> REJECTED / EXPIRED
```

**`VERIFIED` chưa phải `EXECUTED`.** Xác thực danh tính là một bước; quyền thực hiện và nội dung giao dịch phải được xác minh riêng **ngay trước lúc thực thi**.

### Khi nào cần hủy challenge?

- Người dùng hủy yêu cầu.
- Phiên/account bị khóa, logout hoặc bị thu hồi.
- Authenticator được yêu cầu bị xóa hoặc đổi trạng thái.
- Mục đích, mức bảo đảm hoặc giao dịch thay đổi.
- Giao dịch hết hạn, bị chỉnh sửa hoặc bị thực hiện ở nơi khác.
- Verifier phát hiện thử sai quá giới hạn, dấu hiệu replay hoặc vi phạm chính sách.

Trạng thái cần được quản lý **ở nguồn tin cậy**, không chỉ dưới một biến trong giao diện.

## 17. Chống replay và cạnh tranh đồng thời

Một challenge đã được xác minh **không được hoàn tất hai yêu cầu** chỉ vì hai request đến cùng lúc.

### Ví dụ race condition

Hai request gần như đồng thời gửi một WebAuthn assertion hoặc cùng mã OTP:

1. Request A đọc trạng thái `PENDING`.
2. Request B cũng đọc `PENDING`.
3. Cả hai đều xác minh đầu vào.
4. A và B đều đánh dấu “thành công” rồi hai giao dịch được thực hiện.

**Cách giải quyết:** việc chuyển trạng thái **pending → consumed/authorized** phải có tính **nguyên tử** tại điểm quyết định. Có thể dùng cơ chế kiểm soát cạnh tranh của kho trạng thái phù hợp (transaction, compare-and-swap, optimistic concurrency hoặc tương đương), sau đó bảo đảm thao tác nghiệp vụ **idempotent** hoặc có cơ chế chống thực thi trùng.

**Không dùng “challenge đủ ngẫu nhiên” để thay thế kiểm tra trạng thái đã dùng.** Giá trị khó đoán vẫn có thể bị ghi lại và gửi lại.

### Nếu mạng timeout sau khi thực thi

Một phản hồi HTTP bị mất có thể khiến client gửi lại. Hệ thống cần phân biệt:

- **Yêu cầu thực thi trùng:** không thực hiện hành động lần hai.
- **Yêu cầu hỏi kết quả cũ:** có thể trả trạng thái từ giao dịch đã hoàn tất theo chính sách.
- **Yêu cầu thay nội dung:** phải từ chối hoặc yêu cầu xác thực giao dịch mới.

Đây là lý do nên gắn phê duyệt với **transaction ID và phiên bản bất biến**, không chỉ với một mã OTP.

## 18. TOCTOU: giao dịch bị sửa sau khi đã xác minh

**Time of Check to Time of Use (TOCTOU)** là khoảng hở giữa lúc hệ thống kiểm tra điều kiện và lúc thực hiện hành động.

**Ví dụ:**

1. Người dùng xem và chấp thuận chuyển tiền tới tài khoản A.
2. Hệ thống đánh dấu “đã xác thực MFA”.
3. Dữ liệu người nhận trong bản nháp bị thay thành B.
4. Hệ thống thực thi giao dịch, chỉ kiểm tra còn cờ MFA.

**Kết quả:** đúng người có thể đã xác thực nhưng **không phê duyệt giao dịch B**.

### Biện pháp

- Chốt **snapshot giao dịch** hoặc phiên bản có tính toàn vẹn khi bắt đầu xin phê duyệt.
- Khi dữ liệu quan trọng đổi, **vô hiệu hóa phê duyệt** và phát challenge mới.
- Ngay tại cổng thực thi, kiểm tra giao dịch vẫn là phiên bản đã được phê duyệt.
- Bảo đảm quyền, số dư, giới hạn, trạng thái tài khoản và điều kiện nghiệp vụ vẫn hợp lệ.
- Kiểm soát xử lý đồng thời để không có giao dịch chen ngang phá điều kiện.
- Ghi dấu vết **phiên bản được xác minh** và **phiên bản được thực thi**, không lưu bí mật xác thực.

OWASP nhấn mạnh việc bảo vệ dữ liệu giao dịch trước sửa đổi, ngăn thực thi vượt bước và kiểm tra authorization tại thời điểm thực hiện. Xem [Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

## 19. Tránh confused deputy và chuyển ngữ cảnh giữa dịch vụ

Một ứng dụng phụ thuộc nhà cung cấp danh tính (**IdP**) có thể nhận thông tin người dùng đã đăng nhập, nhưng **không được tự suy ra một assertion hợp lệ ở dịch vụ A là phê duyệt cho mọi hành động của dịch vụ B**.

Trong môi trường SSO, cần kiểm tra:

- **Issuer và audience:** token/assertion được phát cho bên nào?
- **Account/subject mapping:** danh tính ở IdP liên kết đúng account nội bộ nào?
- **Authentication context:** đã thực hiện phương thức/mức bảo đảm được yêu cầu chưa?
- **Auth time:** độ mới của xác thực có phù hợp với bước nhạy cảm không?
- **Request correlation:** phản hồi có khớp yêu cầu đăng nhập/step-up mà ứng dụng khởi tạo không?
- **Authorization:** người dùng có quyền thực hiện hành động trong ứng dụng không?
- **Transaction binding:** thông tin xác thực IdP có chứng minh phê duyệt một **giao dịch cụ thể** không, hay chỉ chứng minh phiên?

Những tham số trong OpenID Connect/OAuth như `state`, `nonce` hoặc `PKCE` có mục đích riêng (gắn luồng ủy quyền, chống replay/mix-up, bảo vệ authorization code). **Không nhầm chúng với challenge WebAuthn hoặc chứng cứ phê duyệt giao dịch**. Hệ thống vẫn phải đối chiếu ngữ cảnh nghiệp vụ ở phía server.

## 20. Luồng thực hành: thêm passkey mới khi đã đăng nhập

**Mục tiêu:** ngăn kẻ có session cũ tự thêm credential mới mà không chứng minh quyền kiểm soát tài khoản đủ mạnh.

### Bước 1 – Yêu cầu

Người dùng chọn “Thêm passkey”. Verifier tạo yêu cầu có:

- Account ID từ session đã xác minh.
- Purpose = `ADD_AUTHENTICATOR`.
- Session/request binding.
- Chính sách step-up cần đáp ứng.
- Hạn và trạng thái `PENDING`.

### Bước 2 – Xác thực lại

Người dùng xác thực bằng một yếu tố/luồng phù hợp. Verifier không cho kết quả từ purpose `LOGIN` cũ hoàn tất `ADD_AUTHENTICATOR` nếu chính sách đòi step-up mới.

### Bước 3 – Đăng ký credential mới

Verifier phát **challenge đăng ký WebAuthn riêng**; kiểm tra response về challenge, RP/origin, UV theo chính sách, credential và việc liên kết account.

**Challenge step-up và challenge đăng ký là hai nghi thức khác nhau**: bước đầu chứng minh người yêu cầu có quyền, bước sau chứng minh credential mới được tạo/đăng ký đúng. Không sử dụng một cờ “MFA passed” để bỏ qua kiểm tra response đăng ký.

### Bước 4 – Kích hoạt và thông báo

Credential mới được liên kết đúng tài khoản, event được ghi, người dùng được thông báo qua **kênh đã tin cậy trước thay đổi**, và có phương án thu hồi nếu thao tác không do họ khởi tạo.

### Điểm kiểm thử

Một người có cookie từ phiên yếu nhưng không có khả năng step-up **không thể** thêm credential mới. Một response đăng ký của account khác hoặc challenge cũ **không được chấp nhận**.

## 21. Luồng thực hành: phê duyệt chuyển tiền

**Giả định:** một giao dịch chuyển tiền được coi là rủi ro cao và yêu cầu xác nhận nội dung.

1. Người dùng nhập số tiền, đồng tiền, tài khoản nguồn và người nhận.
2. Verifier kiểm tra quyền cơ bản, tạo **bản nháp giao dịch có ID/phiên bản**.
3. Dịch vụ hiển thị thông tin đáng tin cậy để người dùng rà soát.
4. Verifier tạo yêu cầu xác thực/phê duyệt gắn **account, session, purpose = AUTHORIZE_TRANSACTION, transaction ID/version/digest**.
5. Người dùng thực hiện cơ chế xác thực được chính sách cho phép.
6. Verifier xác minh bằng chứng, chống replay và so khớp đúng pending request.
7. Verifier kiểm tra **nội dung giao dịch hiện tại chưa đổi** so với snapshot được phê duyệt.
8. Phân quyền, hạn mức và các điều kiện nghiệp vụ được kiểm tra **tại thời điểm thực hiện**.
9. Giao dịch chỉ được thực thi **một lần**.
10. Log ghi ID giao dịch, phiên bản, loại xác thực, kết quả và thời gian; không ghi OTP/seed/private key.

### Nếu người nhận thay đổi?

**Hủy trạng thái phê duyệt và tạo yêu cầu mới.** Không cho rằng cùng tài khoản và cùng phiên thì phê duyệt cũ vẫn hợp lệ.

### Nếu cần chứng minh người dùng đã duyệt đúng dữ liệu?

Phải sử dụng **cơ chế xác nhận nội dung đủ tin cậy** trong thiết kế; WebAuthn assertion thông thường gắn challenge với RP, không mặc định ký một thông điệp chi tiết mà người dùng đã nhìn thấy trên authenticator. Màn hình bị mã độc điều khiển vẫn có thể hiển thị thông tin khác so với dữ liệu phía server.

## 22. Những lỗi thường gặp và hậu quả

| Lỗi thiết kế | Tình huống dẫn đến lỗi | Hậu quả |
| --- | --- | --- |
| Dùng một challenge cố định cho mọi phiên | Tiện giảm trạng thái | Dễ replay và mất tính mới |
| Không gắn account | Response từ credential B kèm ID A | Cross-account authentication |
| Tin account/credential do client gửi | Client đổi ID trước verify | Xác thực nhầm danh tính |
| Không gắn session/request | Hai tab có yêu cầu cùng lúc | Cross-session approval |
| Chỉ có cờ `mfa_ok` toàn cục | Đăng nhập xong được đổi MFA | Cross-purpose authorization |
| Không lưu mức bảo đảm yêu cầu | Client chọn SMS thay FIDO | Downgrade phương thức |
| Chỉ kiểm tra chữ ký | Không kiểm tra challenge/origin/RP ID | Nhận assertion sai ngữ cảnh |
| Chấp nhận phản hồi sau khi xóa credential | Không kiểm tra trạng thái hiện hành | Revoke không có tác dụng |
| Không chống replay atomically | Hai request cùng mã đi đồng thời | Duyệt/thực thi trùng |
| Giao dịch thay đổi sau phê duyệt | Snapshot có thể sửa | TOCTOU, duyệt nhầm nội dung |
| Chỉ gắn `transaction_id` | Bản ghi cùng ID bị sửa | Phê duyệt áp sai dữ liệu |
| Coi UV là đồng ý với giao dịch | Chỉ yêu cầu chạm/PIN | Không chứng minh consent theo nội dung |
| Mã OTP dùng chung nhiều mục đích | TOTP hiện tại được nhập ở nhiều form | Không có transaction-specific cryptographic binding |
| Dựa vào xác thực IdP mà bỏ authorization | Tin token là đủ mọi quyền | Lạm quyền ứng dụng |
| Log OTP và token để “debug” | Dữ liệu nhạy cảm vào log | Chiếm yếu tố/phiên |

## 23. Kiểm thử âm và dương theo từng ràng buộc

Các ca dưới đây chỉ dùng **tài khoản, phương tiện và môi trường được phép**. Không thử lấy bằng chứng đăng nhập của người khác.

| Ca thử | Kỳ vọng |
| --- | --- |
| Challenge mới, đúng credential, đúng account/session/purpose | Được chấp nhận **nếu mọi chính sách khác đạt** |
| Challenge hết hạn | Từ chối |
| Challenge cũ đã được dùng | Từ chối |
| Hai request dùng cùng bằng chứng đồng thời | Chỉ một kết quả được tiêu thụ theo chính sách |
| Credential thuộc account B, request thuộc A | Từ chối |
| Client sửa account ID sau khi nhận challenge | Từ chối |
| Response của phiên/tab A gửi vào phiên/tab B | Từ chối |
| Challenge `LOGIN` được gửi để hoàn tất `ADD_AUTHENTICATOR` | Từ chối |
| Challenge step-up cũ sau khi logout/session revoke | Từ chối |
| Verifier yêu cầu UV, assertion có UV=0 | Từ chối |
| Chữ ký đúng nhưng RP ID/origin không khớp | Từ chối |
| Credential bị thu hồi trong lúc request đang chờ | Từ chối |
| Policy yêu cầu phishing-resistant, client đổi sang SMS | Từ chối hoặc xử lý qua ngoại lệ hợp lệ riêng |
| TOTP đúng nhưng gửi ngoài pending context | Không tự đánh dấu giao dịch bất kỳ là đã duyệt |
| Push của request A dùng để duyệt request B | Từ chối |
| Người nhận/số tiền đổi sau khi challenge phát | Hủy phê duyệt và phát yêu cầu mới |
| Giao dịch cùng ID nhưng version khác | Từ chối |
| Gửi lại request thực thi sau timeout mạng | Không thực thi trùng |
| Thay đổi policy/ràng buộc bảo đảm giữa chừng | Đánh giá lại hoặc hủy yêu cầu cũ |
| Xóa authenticator cuối khi policy không cho phép | Chặn ngay cả khi xác thực lại thành công |
| Cảnh báo thay đổi MFA không được gửi tới kênh cũ | Báo lỗi và xử lý theo chính sách vòng đời |

**Kết quả “bị từ chối” phải có nguyên nhân an toàn và log tối thiểu**, không tiết lộ dữ liệu bí mật hoặc giúp kẻ tấn công phân biệt tài khoản ở quy mô lớn.

## 24. Audit và bảo vệ quyền riêng tư

Ghi những gì cần cho điều tra và đối soát:

- Account ID, credential ID nội bộ (hoặc tham chiếu phù hợp), purpose.
- Request/challenge ID **không mang quyền** và transaction ID/version.
- Thời điểm tạo, hết hạn, tiêu thụ, hủy và kết quả.
- Mức bảo đảm yêu cầu và đã xác minh, ví dụ UV required/met.
- Thay đổi trạng thái authenticator, phiên và kết quả authorization.
- Lỗi cross-account/session/purpose/transaction, replay và yêu cầu bị từ chối.
- Actor và nguồn thay đổi chính sách/duyệt ngoại lệ nếu có.

**Không lưu** secret OTP, PIN, recovery code, private key, session token hoặc assertion thô nếu không có lý do và cơ chế bảo vệ được đánh giá đặc biệt. Challenge ngẫu nhiên có thể không phải mật khẩu, nhưng log nguyên văn challenge/request vẫn có thể tăng rủi ro tương quan hoặc tái sử dụng nếu luồng khác bị lỗi.

Với giao dịch tài chính hoặc dữ liệu nhạy cảm, log có thể ghi **digest/ID/phiên bản** thay cho toàn bộ chi tiết cá nhân; quyền đọc và thời gian lưu phải được kiểm soát theo chính sách.

## 25. Bài tập tự đánh giá

**Bài A – Đúng chữ ký, sai tài khoản**

Một passkey của user B tạo chữ ký đúng cho challenge của B. Client gửi thêm `account_id=A` và server tạo session cho A.

**Đáp án:** Sai ràng buộc account. Phải phân giải credential → account và xác minh đúng ngữ cảnh, không tin account ID tùy ý của client.

**Bài B – Hai tab cùng đăng nhập**

Tab A và B cùng mở một tài khoản; một kết quả WebAuthn ở A làm B hoàn tất.

**Đáp án:** Thiếu ràng buộc request/session hoặc dùng trạng thái MFA quá rộng. Cần challenge riêng và cập nhật đúng yêu cầu.

**Bài C – Mã TOTP dùng để duyệt giao dịch**

Người dùng nhập TOTP để xem tài khoản. Website dùng cùng mã để chứng nhận họ đã phê duyệt chuyển tiền.

**Đáp án:** TOTP không chứa nội dung giao dịch; mục đích và transaction binding phải được kiểm soát ở verifier, và không suy từ OTP đó rằng người dùng đã nhìn thấy/chấp thuận nội dung.

**Bài D – Sửa số tiền sau xác minh**

Giao dịch đã được xác thực cho 2 triệu đồng, client đổi dữ liệu thành 20 triệu đồng trước khi thực thi.

**Đáp án:** Vi phạm snapshot/transaction binding và TOCTOU. Hủy phê duyệt, kiểm tra version/digest tại cổng thực thi, yêu cầu phê duyệt mới.

**Bài E – Challenge ngẫu nhiên nhưng dùng hai lần**

Hệ thống tạo challenge 256 bit và không lưu trạng thái đã tiêu thụ. Hai request dùng lại cùng assertion đều được chấp nhận.

**Đáp án:** Entropy cao không thay thế **one-use/replay protection**. Cần chuyển trạng thái nguyên tử và chống thực thi trùng.

**Bài F – UV=1 trên một trang giả**

Người dùng sử dụng passkey có UV tại một website có tên miền khác với RP thật.

**Đáp án:** Client/đối tượng xác thực tuân WebAuthn không nên tạo assertion hợp lệ cho RP ID không được phép; verifier còn phải kiểm tra origin, RP ID và chữ ký. UV=1 tự nó không đủ để vượt kiểm tra RP.

**Bài G – Người dùng vừa xác thực để đăng nhập**

Dịch vụ lưu `mfa_ok=true` toàn tài khoản trong 24 giờ và dùng nó để bỏ mọi step-up cho đổi email, thêm khóa và chuyển tiền.

**Đáp án:** Độ mới, mức bảo đảm và mục đích đã bị gộp sai. Thiết kế chính sách theo phiên/hành động, yêu cầu ràng buộc giao dịch khi cần, không dùng cờ toàn cục.

## 26. Checklist thiết kế luồng xác thực an toàn

- [ ] Mỗi yêu cầu có **challenge mới** từ nguồn ngẫu nhiên đủ mạnh khi giao thức cần.
- [ ] Challenge có **thời hạn**, trạng thái và được **tiêu thụ đúng một lần**.
- [ ] Bản ghi phía verifier gắn **account, authenticator, session/request, purpose**.
- [ ] Giao dịch nhạy cảm có **transaction ID, version và snapshot/digest** dữ liệu trọng yếu.
- [ ] Client không thể thay account/purpose/policy sau khi phát challenge để đổi quyền.
- [ ] Credential được kiểm tra thuộc đúng account và chưa bị revoke.
- [ ] WebAuthn xác minh challenge, signature, RP ID/origin, UP/UV theo policy.
- [ ] Không dùng UV hoặc chạm khóa làm bằng chứng tự động của việc đồng ý với **nội dung** giao dịch.
- [ ] Với OTP, phân biệt ràng buộc tại verifier và ràng buộc mật mã theo giao dịch.
- [ ] Mức bảo đảm được chọn/enforce ở server, tránh downgrade sang phương thức yếu.
- [ ] Kết quả của phiên/tab A không hoàn tất yêu cầu phiên/tab B.
- [ ] Không chuyển kết quả `LOGIN` sang `ADD_AUTHENTICATOR` hoặc `AUTHORIZE_TRANSACTION` ngoài chính sách.
- [ ] Khi dữ liệu giao dịch đổi, challenge/phê duyệt cũ bị hủy.
- [ ] Có kiểm tra transaction version và authorization **ngay trước thực thi**.
- [ ] Chuyển trạng thái và chống replay có tính **nguyên tử** ở hệ thống nhiều node.
- [ ] Thực thi giao dịch có cơ chế chống trùng khi request retry.
- [ ] Session/logout/revoke authenticator làm hủy các pending requests có liên quan theo policy.
- [ ] Với SSO, kiểm tra assertion/token, audience, issuer, account mapping, auth time và mức bảo đảm.
- [ ] Có kiểm soát push fatigue, phishing, malicious endpoint và đường recovery yếu.
- [ ] Đã kiểm thử âm các trường hợp **cross-account, cross-session, cross-purpose, cross-transaction, replay, TOCTOU**.
- [ ] Audit có request ID và kết quả nhưng không lộ OTP, khóa riêng hoặc session token.

## Ghi nhớ

- **Challenge chứng minh tính mới**; account/session/purpose/transaction binding chứng minh **bằng chứng được dùng đúng ngữ cảnh**.
- **Chữ ký đúng không đủ nếu khóa thuộc sai tài khoản hoặc response đến sai yêu cầu.**
- **WebAuthn gắn mật mã với challenge và RP**, nhưng ràng buộc giao dịch nghiệp vụ và việc người dùng thấy nội dung cần được thiết kế riêng.
- **TOTP/HOTP không tự ký dữ liệu giao dịch**; verifier chỉ có thể kiểm soát ngữ cảnh sử dụng mã theo quy trình của mình.
- **Đăng nhập, step-up và phê duyệt giao dịch là các mục đích khác nhau**; không tái dùng kết quả tùy tiện.
- **Dữ liệu giao dịch đổi → phê duyệt cũ mất hiệu lực**; kiểm tra lại ngay trước khi thực thi.
- **Chống replay cần trạng thái dùng một lần và xử lý cạnh tranh**, không chỉ challenge ngẫu nhiên.
- Một hệ thống an toàn phải kết hợp **xác thực, phân quyền, quản lý phiên, bảo vệ giao dịch và vòng đời authenticator**.

### Tài liệu tham khảo

- [W3C – Web Authentication (WebAuthn) Level 3](https://www.w3.org/TR/webauthn-3/): challenge, RP ID, origin, xác minh assertion, UP/UV và replay resistance.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): tính mới, authentication intent, ràng buộc phiên, authenticator và mức bảo đảm.
- [NIST – Authenticator Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): replay resistance, challenge/nonce và authentication intent.
- [NIST – Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/): phiên, session secrets, reauthentication và cách mức bảo đảm được kế thừa.
- [OWASP – Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): ràng buộc nội dung, chống TOCTOU, kiểm tra trước thực thi và tính duy nhất theo giao dịch.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, step-up, giới hạn thử và chính sách.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session fixation, token lifecycle và bảo vệ phiên.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn MFA, đăng ký/thay yếu tố và recovery.

**Phạm vi sử dụng:** Các mô hình dữ liệu, tên trạng thái và tình huống trong bài mang tính học tập để thiết kế/đánh giá trong phạm vi được ủy quyền. Khi triển khai thực tế, phải dựa trên chuẩn giao thức đang áp dụng và kiểm tra riêng yêu cầu pháp lý, giao dịch, thiết bị tin cậy và khả năng phục hồi của hệ thống.
