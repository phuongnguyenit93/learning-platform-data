# Chứng minh quyền kiểm soát yếu tố trước khi kích hoạt

## 1. Một mã mới chưa chắc là yếu tố xác thực đã được đăng ký an toàn

Người dùng mở phần cài đặt tài khoản, quét mã QR để thêm ứng dụng TOTP rồi đóng trang. Hệ thống lập tức đánh dấu “Đã bật MFA” dù **chưa yêu cầu nhập mã từ ứng dụng**. Nếu mã QR được quét nhầm, ứng dụng không lưu được khóa, hoặc thông tin thiết lập bị người khác nhìn thấy, hệ thống có thể đang tin vào một yếu tố chưa được kiểm chứng.

Ngược lại, nếu hệ thống chỉ yêu cầu **nhập đúng OTP gửi tới một số điện thoại mới** rồi cho thay yếu tố MFA cũ, kẻ tấn công có thể thêm **số của chính mình** vào một tài khoản đã bị chiếm phiên. Người đó thực sự kiểm soát số mới, nhưng **không có quyền liên kết số ấy với tài khoản của nạn nhân**.

Vì thế, một quy trình đăng ký yếu tố xác thực (*authenticator enrollment/binding*) cần **hai cổng kiểm soát khác nhau**:

1. **Quyền được thay đổi tài khoản:** người yêu cầu thêm yếu tố phải được xác thực, được phép thực hiện thao tác nhạy cảm và đáp ứng chính sách của tài khoản.
2. **Quyền kiểm soát yếu tố mới:** hệ thống phải nhận bằng chứng rằng authenticator, khóa hoặc kênh mới **thực sự có thể được bên đăng ký sử dụng**.

Chỉ khi cả hai cổng đạt, thông tin xác thực mới nên chuyển từ **chờ xác minh** sang **đang hoạt động**.

Bài thuộc chương **Đăng ký và vòng đời yếu tố** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **bảo mật chung**, không phụ thuộc ngôn ngữ lập trình, nền tảng hoặc nhà cung cấp.

> **Nguyên tắc:** “Nhập mã đúng từ thiết bị mới” chứng minh khả năng sử dụng kênh/khóa mới ở mức tương ứng; “đã đăng nhập vào tài khoản” chứng minh một phiên từng được xác thực. **Không điều nào tự thay thế điều còn lại.** Đặc biệt, quyền kiểm soát một số điện thoại không tự chứng minh danh tính pháp lý hay quyền sở hữu tài khoản trực tuyến.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **identity proofing**, **reauthentication**, **proof of possession/control**, **authenticator binding** và **activation**.
- Mô tả quy trình hai cổng: **xác minh quyền thêm** và **kiểm chứng yếu tố mới**.
- Xác định bằng chứng phù hợp cho TOTP, HOTP, SMS/thoại, push, passkey/khóa FIDO2 và mã dự phòng.
- Thiết kế trạng thái `pending → verified → active`, quản lý thời hạn, số lần thử, tiêu thụ một lần và hủy yêu cầu.
- Chặn các tình huống kẻ gian thêm yếu tố sau khi chiếm phiên, đăng ký nhầm thiết bị, lộ QR, thay số qua SIM swap hoặc lạm dụng helpdesk.
- Phân biệt **đăng ký lần đầu**, **bổ sung yếu tố**, **thay thế yếu tố**, **khôi phục khi mất mọi yếu tố**.
- Đưa ra tiêu chí kiểm thử và quy trình ứng phó khi phát hiện đăng ký yếu tố trái phép.

## 3. Năm khái niệm cần tách bạch

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| **Identity proofing** – chứng minh danh tính | Tài khoản ban đầu được gắn với **đúng người** chưa? | Kiểm tra danh tính theo mức rủi ro khi cấp tài khoản nhân viên |
| **Authentication/reauthentication** – xác thực lại | Người đang yêu cầu thêm yếu tố có kiểm soát **authenticator hiện có** không? | Yêu cầu khóa bảo mật đang đăng ký trước khi thêm khóa mới |
| **Proof of possession/control** – chứng minh quyền kiểm soát | Yếu tố **mới** đã được thiết lập và có thể tạo/nhận bằng chứng hợp lệ chưa? | Nhập mã TOTP vừa sinh từ ứng dụng mới |
| **Binding** – liên kết authenticator | Bằng chứng mới được gắn với **đúng tài khoản** theo chính sách chưa? | Lưu credential ID và khóa công khai vào hồ sơ được phê duyệt |
| **Activation** – kích hoạt | Từ thời điểm này yếu tố mới có thể dùng để **xác thực thật** chưa? | Chuyển trạng thái yếu tố sang `active` sau tất cả bước kiểm chứng |

Ba sự thật khác nhau:

- **Một phiên đã đăng nhập** không bảo đảm còn đủ mới hoặc đủ mạnh để cấp quyền thêm yếu tố xác thực.
- **Người nhận được SMS ở số mới** có thể không phải chủ tài khoản đang được thay MFA.
- **Một QR/TOTP secret đã được hiển thị** không chứng minh ứng dụng mới đã cài đúng và tạo được mã hợp lệ.

**Sinh trắc học** như khuôn mặt/vân tay thường dùng **cục bộ để kích hoạt** một authenticator mật mã; trong WebAuthn, máy chủ kiểm tra tín hiệu xác minh người dùng (UV) chứ không nhận ảnh sinh trắc thô. Không nên coi “quét vân tay” là toàn bộ thủ tục gắn một tài khoản với passkey mới.

## 4. Mô hình chuẩn: yêu cầu, xác minh, kích hoạt

~~~mermaid
flowchart TD
    A["Yêu cầu thêm yếu tố mới"] --> B{"Có quyền thay đổi tài khoản?<br/>Reauthentication/step-up"}
    B -- Không --> X["Từ chối + audit"]
    B -- Có --> C["Tạo yêu cầu binding pending<br/>đúng tài khoản và mục đích"]
    C --> D["Thiết lập yếu tố mới qua kênh bảo vệ"]
    D --> E["Nhận bằng chứng kiểm soát<br/>OTP / khóa / challenge"]
    E --> F{"Đúng, còn hạn, chưa dùng,<br/>đúng authenticator/yêu cầu?"}
    F -- Không --> G["Giữ pending / hạn chế thử / hủy"]
    F -- Có --> H["Xác nhận và ghi binding nguyên tử"]
    H --> I["Kích hoạt yếu tố mới"]
    I --> J["Thông báo qua kênh độc lập<br/>và cho phép báo đăng ký sai"]
~~~

Sơ đồ là **mô hình quản trị**, không bắt buộc các hệ thống phải dùng cùng tên bảng/trạng thái. Điều bắt buộc về an toàn là **không cho yếu tố chưa được phê duyệt và chưa được chứng minh quyền kiểm soát tham gia đăng nhập**.

### Trạng thái vòng đời đề xuất

| Trạng thái | Được dùng đăng nhập? | Điều kiện chuyển |
|---|---|---|
| `requested` | Không | Người dùng gửi yêu cầu |
| `pending` | Không | Đã xác thực quyền thay đổi, phát sinh vật liệu thiết lập/thử thách |
| `verified` | Chưa, nếu còn điều kiện phê duyệt | Có bằng chứng kiểm soát mới hợp lệ |
| `active` | Có, trong phạm vi chính sách | Đã liên kết an toàn vào đúng tài khoản và hoàn tất kiểm soát |
| `suspended` | Không | Nghi vấn rủi ro hoặc yêu cầu tạm khóa |
| `revoked` | Không | Thu hồi vĩnh viễn yếu tố |
| `expired` | Không | Quá hạn hoàn tất đăng ký, phải bắt đầu yêu cầu mới |

Không nên chỉ có một cờ `enabled=true/false` nếu cần điều tra lỗi đăng ký, thời hạn, người phê duyệt hoặc các yêu cầu bị hủy.

## 5. Cổng thứ nhất: ai được phép thêm yếu tố?

Đăng ký authenticator mới là **thay đổi quyền truy cập dài hạn**: một khi kích hoạt, thiết bị hoặc khóa mới có thể đăng nhập vào tài khoản nhiều lần trong tương lai. Nó thường nhạy cảm **hơn** một lần xem thông tin thông thường.

### Chính sách xác thực lại

Trước khi cho thêm yếu tố, hệ thống nên:

1. Kiểm tra **tài khoản đang hoạt động**, không ở trạng thái bị khóa/điều tra.
2. Xác minh phiên hiện tại có đủ **độ mới và mức bảo đảm** để thực hiện thao tác nhạy cảm; yêu cầu xác thực lại khi cần.
3. Dựa vào **authenticator đã gắn trước đó** hoặc luồng khôi phục được phê duyệt, thay vì coi yếu tố *đang được thêm* là bằng chứng quyền thay đổi tài khoản.
4. Kiểm tra quyền thao tác và giới hạn cho vai trò (người dùng, quản trị viên, tài khoản hỗ trợ).
5. Đặt hạn dùng cho yêu cầu đăng ký và phát hiện yêu cầu bất thường (thiết bị mới, thay số, nhiều lần thất bại).
6. Với tài khoản quyền cao, cân nhắc **phương thức chống phishing**, phê duyệt bổ sung hoặc quy trình quản trị có kiểm toán.

**NIST SP 800-63B-4, mục Authenticator Binding:** khi gắn authenticator bổ sung vào tài khoản, CSP phải yêu cầu xác thực ở mức **thấp hơn giữa** (a) mức AAL cao nhất tài khoản đang có khả năng thực hiện và (b) mức AAL cao nhất authenticator mới sẽ được dùng. Quy tắc này tránh đòi một mức bảo đảm mà tài khoản hiện tại chưa thể thực hiện; **không có nghĩa** cho phép bỏ xác thực hoặc tự hạ yêu cầu khi người dùng có thể dùng yếu tố mạnh hơn. Quy trình **khôi phục khi mất mọi authenticator** là tình huống khác, có các điều kiện riêng.

Nguồn: [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/).

### Ví dụ chiếm phiên

Kẻ gian có cookie của một phiên ứng dụng đã đăng nhập. Nếu trang “Thêm thiết bị MFA” chỉ cần phiên đó mà không kiểm tra lại, kẻ gian có thể đăng ký điện thoại riêng. Kể cả sau khi cookie bị thu hồi, **yếu tố mới đã liên kết** vẫn có thể trở thành đường chiếm tài khoản lâu dài.

Cần **reauthentication/step-up** khi thêm phương thức xác thực, đồng thời phát hiện thay đổi trái phép, thông báo qua kênh độc lập và cho phép thu hồi nhanh.

## 6. Cổng thứ hai: bằng chứng kiểm soát phụ thuộc loại yếu tố

Không tồn tại một kiểu “nhập OTP” áp dụng đúng cho mọi phương thức.

| Yếu tố mới | Bằng chứng kiểm soát hợp lý | Điều **chưa** được chứng minh |
|---|---|---|
| **Ứng dụng TOTP** | Nhập mã TOTP tính từ bí mật vừa provision; verifier so đúng tài khoản, thời điểm và yêu cầu | QR đã được lưu an toàn, bí mật chỉ có trên một thiết bị |
| **Thiết bị HOTP** | Nhập mã tính từ bí mật/bộ đếm liên kết; verifier kiểm tra vùng đồng bộ phù hợp | Chỉ một người kiểm soát thiết bị suốt tương lai |
| **Số điện thoại SMS/thoại** | Nhập mã một lần gửi đến số mới đã xác minh theo chính sách | Chủ thuê bao hợp pháp, người đăng ký tài khoản gốc, tính ổn định trước SIM swap |
| **Ứng dụng push/OOB** | Chứng minh endpoint mới có khóa/credential riêng, đáp ứng challenge gắn với yêu cầu qua kênh bảo vệ | Thông báo “Đã gửi push” hoặc “Đã mở ứng dụng” không đủ |
| **Passkey/FIDO2** | Hoàn tất nghi thức đăng ký WebAuthn hợp lệ; có thể yêu cầu **xác thực thử** bằng credential vừa đăng ký | Attestation không có thì không mặc nhiên biết model/nguồn gốc thiết bị; synced passkey không chỉ thuộc một máy |
| **Recovery code** | Phát hành/lưu trạng thái mã dự phòng an toàn; có thể hướng dẫn người dùng xác nhận lưu trữ | Người dùng chắc chắn đã lưu được mã chỉ vì trang từng hiển thị |
| **Email address** | Xác nhận sở hữu/quyền truy cập hộp thư tại thời điểm thử | Email OTP không tự được coi là authenticator OOB MFA theo NIST |

Để thành **MFA**, hệ thống còn phải đáp ứng yêu cầu về **yếu tố độc lập hoặc authenticator đa yếu tố**; chứng minh quyền kiểm soát một kênh không biến kênh đó thành yếu tố mạnh trong mọi điều kiện.

## 7. Ví dụ thực tế 1 — Kích hoạt ứng dụng TOTP

Một người đăng nhập vào cổng dịch vụ, chọn thêm ứng dụng sinh mã dùng một lần. Hệ thống tạo bí mật TOTP và hiển thị QR.

### Quy trình hợp lý

1. **Xác thực quyền thay đổi:** phiên đủ tin cậy, yêu cầu reauthentication với yếu tố hiện có theo chính sách.
2. **Tạo đăng ký chờ:** sinh bí mật ngẫu nhiên thích hợp, gắn `pending_enrollment_id` với đúng tài khoản. Không đánh dấu TOTP mới `active`.
3. **Chuyển bí mật qua kênh được bảo vệ:** hiển thị QR/nội dung cấu hình trong trang đáng tin; không đưa QR vào email/log hoặc công cụ phân tích. QR chứa **bí mật chia sẻ**, ai sao chép được có thể sinh các mã tương tự.
4. **Nhập mã xác nhận:** người dùng quét QR và nhập mã vừa sinh từ ứng dụng.
5. **Xác minh phía máy chủ:** so mã với bí mật đang chờ và bước thời gian trong cửa sổ lệch được phép; giới hạn lần thử, chống replay và kiểm tra thời hạn yêu cầu.
6. **Kích hoạt nguyên tử:** liên kết bí mật TOTP đã chứng minh được sử dụng với đúng tài khoản rồi chuyển trạng thái `active`. Hủy yêu cầu đang chờ khác không còn hợp lệ theo chính sách.
7. **Hậu kiểm:** hướng dẫn thử đăng nhập hoặc kiểm tra phương thức dự phòng, thông báo độc lập rằng tài khoản đã được thêm yếu tố.

~~~text
Tài khoản: A
Yếu tố cũ: khóa bảo mật đã đăng ký
Yêu cầu mới: thêm ứng dụng TOTP T1
  -> A reauthenticate bằng khóa cũ: PASS
  -> Tạo secret S1 ở trạng thái pending, hết hạn theo policy
  -> Hiển thị QR(S1) một lần trong phiên được bảo vệ
  -> Nhận mã từ ứng dụng T1, kiểm tra với S1: PASS
  -> Kích hoạt T1: active
  -> Thông báo A qua kênh đã xác minh trước
~~~

**Sai lầm:** coi “người dùng đã xem QR” là bằng chứng kiểm soát. QR có thể bị chụp bởi người thứ ba, ứng dụng có thể chưa lưu cấu hình, hoặc người dùng đã quét nhầm bằng thiết bị khác.

**Giới hạn:** nhập đúng mã chỉ chứng minh khả năng sinh mã từ **bí mật TOTP**. Vì bí mật có thể được sao chép/đồng bộ tùy nền tảng, không được suy ra “chắc chắn chỉ có một điện thoại duy nhất nắm giữ yếu tố”.

## 8. Ví dụ thực tế 2 — Thêm số điện thoại để nhận OTP

Một người muốn đổi số nhận mã xác thực từ số A sang số B.

Quy trình yếu: chỉ gửi OTP tới **B**, nhận đúng mã, ngay lập tức **xóa A** và coi B là yếu tố duy nhất. Kẻ chiếm phiên có thể thay A bằng số do mình kiểm soát.

Quy trình an toàn hơn:

1. Kiểm tra người yêu cầu có quyền thay authenticator bằng **yếu tố hiện có** hoặc recovery đã phê duyệt.
2. Đánh giá thay đổi **số đang nhận MFA** là sự kiện gắn authenticator mới, không chỉ sửa thông tin liên hệ.
3. Gửi mã xác nhận tới B để kiểm tra **khả năng nhận thông điệp** tại thời điểm đó.
4. Giới hạn số lần thử và phát mã, hết hạn mã, tiêu thụ một lần; không công bố mã trong log.
5. Cân nhắc tín hiệu SIM swap, chuyển mạng giữ số, tái cấp số và khả năng rủi ro cao; khi cần yêu cầu phương thức độc lập với số.
6. Chỉ thay thế A khi B đã được xác minh và các điều kiện tài khoản đạt; thông báo qua kênh **đã tin cậy trước đó**.
7. Nếu A là yếu tố duy nhất đã mất, đi qua **recovery**, không giả định việc nhận OTP ở B chứng minh người đó sở hữu tài khoản gốc.

**Phân biệt rõ:** mã SMS thành công chứng minh **quyền nhận tin qua số B hiện tại** trong phạm vi thiết kế. Nó không chứng minh danh tính pháp lý, quyền sở hữu dài hạn hay loại trừ chuyển SIM trái phép.

NIST xem PSTN OOB (SMS/thoại) là **restricted authenticator** với rủi ro và giới hạn cần đánh giá. Dịch vụ nhạy cảm nên cung cấp lựa chọn chống phishing, không để SMS là đường reset duy nhất cho một tài khoản dùng khóa bảo mật mạnh.

## 9. Ví dụ thực tế 3 — Thêm thiết bị push

Một ứng dụng xác thực mới có thể nhận thông báo phê duyệt. Chỉ gửi push đến ứng dụng và thấy thông báo đã được mở **chưa chứng minh đủ** rằng nó được gắn với đúng người, đúng tài khoản.

Luồng thiết kế:

- Người dùng xác thực lại trước khi bắt đầu.
- Hệ thống tạo **yêu cầu pairing/binding** cho tài khoản A và một thử thách ngắn hạn.
- Ứng dụng trên thiết bị mới thiết lập kết nối bảo vệ, đăng ký **khóa/credential riêng** theo mô hình triển khai và chứng minh quyền sử dụng nó.
- Nếu phải chuyển thử thách giữa hai thiết bị, người dùng chủ động chuyển mã hoặc QR từ phiên đã xác thực sang ứng dụng mới; verifier kiểm tra yêu cầu, kênh và authenticator.
- Verifier chỉ chấp nhận **thiết bị mới được xác minh**, gắn với đúng yêu cầu còn hạn, sau đó kích hoạt.
- Thông báo việc thêm thiết bị theo kênh độc lập; có nút báo “Không phải tôi”.

**Không dùng:** push chỉ hỏi “Đồng ý/Từ chối” làm bằng chứng đầy đủ cho một giao dịch đăng ký yếu tố mới. Nếu người dùng đã bị spam push hoặc tưởng rằng đang xác thực yêu cầu khác, họ có thể chấp thuận nhầm.

### Trường hợp liên kết giữa hai thiết bị theo NIST

NIST SP 800-63B-4 yêu cầu trong **binding giữa hai endpoint** có kênh được bảo vệ và **mã binding** do CSP sinh ngẫu nhiên, được người dùng chuyển thủ công hoặc qua phương thức cục bộ như QR (không gửi qua email không an toàn). Mã phải **dùng một lần**, hiệu lực **không quá 10 phút**. Độ mạnh tối thiểu là **40 bit** khi người dùng đã nhập một định danh theo trường hợp tiêu chuẩn mô tả, hoặc **112 bit** trong trường hợp còn lại. <https://pages.nist.gov/800-63-4/sp800-63b/events/>

Các con số này là **yêu cầu cho mã binding trong bối cảnh cụ thể**, **không phải** quy định mọi mã OTP khi đăng nhập phải có 112 bit. Không dùng mã QR tĩnh hoặc link có hạn vô thời hạn để liên kết thiết bị.

## 10. Ví dụ thực tế 4 — Gắn passkey hoặc khóa bảo mật FIDO2

Ở passkey/FIDO2, cơ chế kiểm chứng dựa trên **khóa mật mã**, không phải OTP dùng chung.

1. **Cho phép đăng ký:** người dùng đã xác thực lại và có quyền thêm credential.
2. **Tạo challenge đăng ký:** RP sinh giá trị ngẫu nhiên mới; xác định RP ID, origin hợp lệ và chính sách xác minh người dùng (UV).
3. **Tạo credential:** authenticator chuẩn bị khóa công khai–riêng tương ứng với RP; khóa riêng được giữ/sử dụng theo thiết kế của authenticator.
4. **Nhận kết quả đăng ký WebAuthn:** RP xác minh `clientDataJSON`, challenge, origin, RP ID hash, định dạng attestation object và các điều kiện của quy trình.
5. **Lưu liên kết:** lưu credential ID, public key và metadata cần thiết với **đúng tài khoản**, không lưu private key hoặc dữ liệu sinh trắc thô.
6. **Kiểm chứng sử dụng:** có thể yêu cầu đăng nhập/thử xác thực bằng credential mới qua **challenge xác thực khác**, xác minh chữ ký và UV khi chính sách yêu cầu.
7. **Kích hoạt/thông báo:** hoàn tất bản ghi, quản lý ngoại lệ và gửi cảnh báo độc lập nếu có credential mới.

**Điểm quan trọng:** nghi thức **đăng ký** WebAuthn và nghi thức **xác thực** WebAuthn khác nhau. Đăng ký cung cấp khóa công khai và dữ liệu gắn credential; **xác thực bằng challenge mới** là một bước hậu kiểm hữu ích để chắc rằng authenticator có thể dùng credential vừa được thêm. Không phải mọi chính sách đều bắt buộc có một lần đăng nhập thứ hai; nếu dùng, phải thiết kế mà không làm hỏng luồng người dùng.

### Attestation có phải bằng chứng sở hữu hợp pháp thiết bị?

**Không.** Attestation có thể cung cấp thông tin về đặc tính hoặc nguồn gốc authenticator **khi được hỗ trợ và kiểm chứng**. Nó không tự chứng minh người cầm thiết bị là chủ tài khoản, không thay bước xác thực quyền thêm yếu tố và không có mặt trong mọi passkey công khai.

Một passkey đồng bộ (*synced passkey*) có thể có bản sao được bảo vệ trên nhiều thiết bị. Xác thực thành công chứng minh quyền sử dụng **credential/khóa được chấp nhận**, **không tự xác định duy nhất một thiết bị vật lý**. Nếu tổ chức cần thiết bị được quản lý hoặc credential không xuất được, phải có chính sách và khả năng xác minh riêng.

Nguồn: [W3C WebAuthn Level 3](https://www.w3.org/TR/webauthn-3/); [NIST SP 800-63B-4 – Authenticator Binding](https://pages.nist.gov/800-63-4/sp800-63b/events/).

## 11. Mã khôi phục và yếu tố dự phòng

Mã dự phòng (*recovery codes*) giúp người dùng lấy lại quyền truy cập khi authenticator chính không còn khả dụng. Tuy nhiên:

- **Phát mã** và cho người dùng nhìn thấy danh sách không chứng minh mã đã được lưu an toàn.
- Không nên ghi recovery code vào logs, email không an toàn hoặc bản ghi hỗ trợ.
- Nếu hướng dẫn người dùng thử một mã để kiểm tra khả năng dùng, mã đã kiểm tra phải được **tiêu thụ hoặc xử lý theo policy dùng một lần**, không tự phục hồi.
- Mã dự phòng cần được bảo vệ khi lưu trữ và **thu hồi/đổi mới** khi người dùng báo nghi lộ.
- Việc cấp bộ mã mới cũng là **thay đổi authenticator** cần xác thực quyền và thông báo phù hợp.

Nên khuyến khích người dùng duy trì **hai phương thức xác thực độc lập phù hợp** nếu dịch vụ cho phép. Một phương thức dự phòng yếu hơn đường chính quá nhiều có thể trở thành cách tấn công đơn giản nhất vào tài khoản.

## 12. Đăng ký lần đầu, bổ sung, thay thế và recovery khác nhau thế nào?

| Tình huống | Bằng chứng quyền thao tác | Điểm rủi ro chính |
|---|---|---|
| **Đăng ký lần đầu khi tạo tài khoản** | Identity proofing, kênh onboarding, quy trình cấp tài khoản đáng tin | Người giả mạo có thể tự gắn yếu tố của mình ngay từ đầu |
| **Bổ sung yếu tố khi tài khoản đang hoạt động** | Reauthentication bằng authenticator đã gắn, đáp ứng chính sách AAL | Phiên bị chiếm thêm thiết bị lạ |
| **Thay thế yếu tố còn sử dụng được** | Xác thực với yếu tố cũ + bằng chứng kiểm soát yếu tố mới | Xóa yếu tố cũ quá sớm, người dùng bị khóa |
| **Mất toàn bộ yếu tố cần thiết** | Account recovery và identity verification theo mức rủi ro | Helpdesk/đường reset trở thành bypass yếu |
| **Thay thiết bị vì hỏng/sắp hết hạn** | Quy trình bổ sung/thay thế được phê duyệt | Quên thu hồi thiết bị cũ sau khi thay |
| **Tài khoản nghi bị chiếm** | Quy trình xử lý sự cố riêng, nâng mức kiểm tra | Attacker có thể đã gắn authenticator khác và giữ phiên |

### Quy tắc không được nhầm

**Recovery không phải “bỏ qua cổng thứ nhất”.** Khi không còn authenticator cũ, tổ chức cần một **cơ chế chứng minh danh tính/khôi phục đã được thiết kế trước**; không cho phép chủ tài khoản chỉ cần đọc thông tin dễ tìm như ngày sinh, số nhân viên hoặc nhận SMS ở một số mới.

Nếu chưa có cách chứng minh đủ tin cậy, nên **tạm ngưng thay đổi yếu tố** và chuyển tới quy trình hỗ trợ có kiểm soát, thay vì tự hạ yêu cầu.

## 13. Mô hình rủi ro: ai có thể thêm yếu tố trái phép?

| Mối đe dọa | Cách phát sinh | Kiểm soát tại thời điểm binding |
|---|---|---|
| **Chiếm phiên web** | Người khác có cookie hoặc thiết bị đang mở tài khoản | Reauthentication/step-up, challenge ngắn hạn, thông báo độc lập |
| **Lộ QR TOTP** | Bí mật chia sẻ bị nhìn/chụp/sao chép | QR chỉ hiện trong phiên bảo vệ, secret không ghi log; revoke nếu lộ |
| **SIM swap/chuyển số** | Người khác nhận OTP ở số đã đăng ký | Không dùng SMS đơn độc để thay yếu tố quyền cao, xét risk signal |
| **Mạo danh helpdesk** | Kẻ gian yêu cầu reset và thêm điện thoại riêng | Identity verification, phê duyệt, kiểm toán, chính sách ngoại lệ |
| **Phishing binding code** | Người dùng chuyển mã/QR cho kẻ giả mạo | Nguồn phát mã tin cậy, xác minh ngữ cảnh, chống reuse |
| **Race condition** | Hai yêu cầu cùng xác nhận một challenge | Chuyển trạng thái nguyên tử, khóa theo yêu cầu/tài khoản phù hợp |
| **Tái dùng bí mật cũ** | QR/mã hết hạn vẫn được chấp nhận | Hạn dùng, consumed/revoked, không hồi sinh khi retry |
| **Lỗ hổng quyền ứng dụng** | Người dùng có thể gọi API thêm factor của tài khoản khác | Server xác minh account ID theo phiên và quyền, không tin client |
| **Giảm mức bảo đảm qua fallback** | Tài khoản có khóa bảo mật nhưng reset chỉ qua email/SMS | Recovery tương xứng, review mọi đường phụ |
| **Gắn passkey không kiểm tra chính sách** | Credential có UV/nguồn gốc không phù hợp yêu cầu | Kiểm tra WebAuthn, UV/UP và thuộc tính theo risk policy |

**Không giả định mọi yêu cầu thay yếu tố lạ là gian lận.** Người dùng có thể thực sự đổi điện thoại, SIM hoặc thêm khóa dự phòng. Điều quan trọng là **bằng chứng cho phép và kiểm soát phải được đánh giá trước khi kích hoạt**, có kênh xử lý báo nhầm.

## 14. Quản lý thử thách và giao dịch xác minh

Một hệ thống có thể lưu bản ghi yêu cầu theo cấu trúc sau (mang tính khái niệm):

~~~text
enrollment:
  enrollment_id: mã tham chiếu nội bộ không thể đoán
  account_id: tài khoản mục tiêu
  requested_by: chủ thể/phiên đã qua xác thực lại
  factor_type: totp | oob | phone | webauthn | recovery
  factor_reference: tham chiếu an toàn đến credential/đích mới
  challenge_reference: tham chiếu bí mật hoặc challenge ngắn hạn
  purpose: bind_new_authenticator
  status: pending | verified | active | expired | revoked
  attempts: số lần xác minh thất bại
  created_at / expires_at: mốc thời gian
  verified_at / activated_at: bằng chứng thời điểm
  audit_correlation_id: liên kết nhật ký
~~~

Đây là **sơ đồ dữ liệu minh họa**, không phải schema tiêu chuẩn bắt buộc. Không lưu **TOTP secret, private key, mã OTP hoặc recovery code** dưới dạng plaintext trong log, analytics hoặc bản xuất danh sách người dùng. Nếu cần lưu bí mật để tính OTP, bảo vệ bằng cơ chế mã hóa/quản lý khóa phù hợp và giới hạn quyền truy cập.

### Các điều kiện bắt buộc về thiết kế

1. **Đúng tài khoản:** không chấp nhận `account_id` tùy ý do trình duyệt gửi khi hoàn tất yêu cầu.
2. **Đúng yêu cầu:** proof thuộc chính `enrollment_id` đang chờ; không dùng bằng chứng từ request khác.
3. **Đúng yếu tố:** proof được tạo/nhận bởi yếu tố mới đang muốn gắn; không dùng mã của số/khóa khác.
4. **Đúng mục đích:** mã xác thực để đăng nhập không tự trở thành mã phê duyệt thêm yếu tố.
5. **Còn hạn và chưa dùng:** proof quá hạn hoặc đã tiêu thụ không được thử lại để kích hoạt.
6. **Giới hạn sai liên tiếp:** rate limiting ở tài khoản, yếu tố và thử thách phù hợp; yêu cầu mã mới không xóa lịch sử lạm dụng cần thiết.
7. **Chuyển trạng thái nguyên tử:** chỉ một yêu cầu được kích hoạt; các xác nhận đồng thời phải có kết quả nhất quán.
8. **Không cấp quyền sớm:** yếu tố `pending` không được dùng để đăng nhập, reset hoặc thay yếu tố khác.
9. **Xóa dữ liệu tạm:** bí mật/challenge chưa hoàn tất được hủy an toàn sau hết hạn/hủy yêu cầu; không tác động tới authenticator đã hoạt động hợp lệ.
10. **Thông báo và phản ứng:** có audit rõ, kênh thông báo độc lập và cách thu hồi nhanh khi người dùng báo đăng ký không phải mình.

## 15. Vì sao phải thông báo qua kênh độc lập?

Giả sử kẻ gian chiếm phiên và đăng ký số điện thoại của mình. Nếu hệ thống chỉ gửi thông báo “Đã thêm MFA” tới **số mới**, kẻ gian cũng là người nhận cảnh báo; chủ tài khoản không biết.

NIST yêu cầu khi gắn authenticator mới, CSP **thông báo cho subscriber bằng cơ chế độc lập với giao dịch binding**. <https://pages.nist.gov/800-63-4/sp800-63b/events/>

Cách thực hiện có thể gồm:

- Thông báo qua địa chỉ/kênh **đã được xác minh từ trước**, tách khỏi kênh vừa đăng ký.
- Cung cấp **thời gian, loại yếu tố và hướng báo cáo** nếu người dùng không thực hiện.
- Không gửi bí mật TOTP, binding code, thông tin nhạy cảm hoặc link reset vô hạn trong cảnh báo.
- Với tài khoản quyền cao, chuyển sự kiện tới đội bảo mật hoặc người quản trị theo chính sách.
- Nếu người dùng báo không phải mình, **tạm khóa/thu hồi factor**, kiểm tra yếu tố khác và phiên/token, điều tra giao dịch gần thời điểm đó.

Thông báo không thay thế bảo vệ trước kích hoạt, nhưng giúp phát hiện tình huống khi một lớp kiểm soát bị vượt qua.

## 16. Khi nào thay yếu tố cũ?

Đừng xóa một yếu tố đang dùng **trước khi** yếu tố mới hoàn tất kiểm chứng, trừ khi cần thu hồi khẩn cấp do nghi bị chiếm.

### Thay thế có kiểm soát

~~~text
Yếu tố cũ: active
Yêu cầu thay thế: pending
  -> Kiểm tra quyền thay đổi bằng yếu tố cũ
  -> Xác minh yếu tố mới: verified
  -> Kích hoạt yếu tố mới: active
  -> Hậu kiểm khả năng sử dụng và phương thức dự phòng
  -> Thu hồi yếu tố cũ: revoked
~~~

Với đổi máy hợp pháp, có thể cần một khoảng chuyển tiếp có kiểm soát tùy chính sách. Tuy nhiên không để yếu tố cũ hoạt động vô hạn khi đã bị mất hoặc nghi lộ. Với sự cố, ưu tiên **chặn sử dụng trái phép**, sau đó áp dụng recovery an toàn để khôi phục cho chủ tài khoản.

Đối với **passkey đồng bộ**, một credential có thể hoạt động trên nhiều thiết bị. Thu hồi credential ở RP có thể khiến **tất cả bản sao** không đăng nhập được; hệ thống cần giải thích ảnh hưởng trước khi thao tác và bảo vệ tài khoản đồng bộ.

## 17. Ba tình huống thực tế cần phân tích

### Tình huống A — QR đã hiển thị nhưng người dùng chưa có mã TOTP

**Diễn biến:** nhân viên mở QR thêm TOTP trên laptop, nhưng điện thoại hết pin. Trang tự báo “MFA enabled”.

**Lỗi:** thiếu bằng chứng sử dụng bí mật mới; hệ thống đánh dấu `active` quá sớm.

**Xử lý đúng:** giữ `pending`, cho tiếp tục trong thời hạn an toàn, yêu cầu mã sinh từ ứng dụng trước khi kích hoạt. Nếu yêu cầu hết hạn, thu hồi secret chờ và bắt đầu lại.

### Tình huống B — OTP từ số mới đúng, nhưng không phải chủ tài khoản

**Diễn biến:** kẻ gian chiếm cookie web, mở trang cài đặt và thêm số của mình. Dịch vụ gửi OTP tới số đó, kẻ gian nhập đúng.

**Lỗi:** máy chủ đã chứng minh quyền kiểm soát **số mới**, nhưng không chứng minh người yêu cầu **được phép sửa tài khoản**.

**Xử lý đúng:** reauthentication bằng yếu tố đã đăng ký/khôi phục được phê duyệt trước khi thêm; cảnh báo qua kênh độc lập; kiểm tra phiên đáng ngờ.

### Tình huống C — Đăng ký khóa FIDO2 mới và mất khóa cũ

**Diễn biến:** quản trị viên thêm khóa mới, khóa cũ bất ngờ mất trong lúc thực hiện.

**Rủi ro:** luồng đăng ký đang chờ có thể bị hiểu nhầm là quyền tắt kiểm tra cũ. Nếu cắt khóa cũ khi chưa có proof mới, người dùng có thể bị khóa khỏi tài khoản.

**Xử lý đúng:** nếu chưa hoàn thành reauthentication hợp lệ thì **không tự tiếp tục** như đã đủ điều kiện. Chuyển sang quy trình recovery/incident theo mức rủi ro. Khi khóa mới được gắn đúng, kiểm tra đăng nhập thử, bảo đảm khả năng khôi phục và thu hồi khóa cũ nếu nghi bị chiếm.

## 18. Bộ kiểm thử chấp nhận

Thực hiện trên môi trường test với tài khoản/thiết bị được cấp phép. Không thử chiếm quyền tài khoản của người khác.

| Kiểm thử | Kết quả mong đợi |
|---|---|
| Người dùng chưa xác thực lại cố thêm yếu tố mới | Bị từ chối hoặc yêu cầu step-up phù hợp |
| Có phiên hợp lệ nhưng chưa chứng minh điều khiển TOTP mới | **Chưa active** |
| Nhập đúng TOTP từ pending secret, yêu cầu còn hạn | Có thể chuyển verified rồi active sau tất cả điều kiện |
| Nhập mã của yêu cầu khác | Từ chối |
| Nhập lại mã binding đã dùng | Từ chối |
| Thử thách hết hạn/hủy | Từ chối; không hồi sinh khi trang tải lại |
| Thử sai nhiều lần rồi yêu cầu mã mới | Giới hạn còn liên quan **không bị xóa** |
| Hai yêu cầu cùng hoàn tất một enrollment | Tối đa một chuyển trạng thái thành công |
| Người nhận được OTP ở số mới nhưng không xác thực quyền sửa tài khoản | Không được thay yếu tố cũ |
| Khóa WebAuthn đăng ký có origin/RP ID sai | Từ chối |
| Chính sách buộc UV nhưng authenticator không đáp ứng | Không kích hoạt theo chính sách |
| Đăng ký WebAuthn thành công nhưng dùng thử thất bại | Báo lỗi và không coi đường đăng nhập mới là đã sẵn sàng theo quy trình có hậu kiểm |
| Yêu cầu bị hủy sau khi secret TOTP lộ | Secret chờ bị thu hồi, không thể kích hoạt |
| Yếu tố mới được thêm thành công | Người dùng nhận thông báo qua cơ chế **độc lập** |
| Người dùng báo thêm yếu tố không phải mình | Có thể thu hồi và điều tra phiên/token |
| Yếu tố cũ bị thu hồi | Không được dùng để xác thực lại |
| Log/công cụ quan sát ghi sự kiện | Không chứa OTP, TOTP secret, QR provisioning, recovery code hoặc private key |
| Hai yếu tố cùng loại được thêm | Chính sách giới hạn/kiểm kê rõ; không gắn nhầm tài khoản |

**Tiêu chí quan trọng nhất:** một yếu tố mới **không thể được sử dụng** nếu chưa có cả **quyền thêm hợp lệ** và **bằng chứng kiểm soát yếu tố mới**, với tất cả điều kiện thời hạn, ngữ cảnh và trạng thái đáp ứng.

## 19. Checklist vận hành

- [ ] Có phân biệt onboarding/đăng ký lần đầu, thêm mới, thay thế và account recovery.
- [ ] Quy trình thêm yếu tố yêu cầu xác thực lại ở mức phù hợp, không chỉ tin một cookie cũ.
- [ ] Yếu tố mới ở trạng thái pending cho đến khi bằng chứng kiểm soát được xác minh.
- [ ] TOTP/HOTP phải sinh mã thật từ secret/counter mới, không coi việc xem QR là hoàn tất.
- [ ] SMS/thoại xác minh quyền nhận số, **không** thay thế bằng chứng sở hữu tài khoản.
- [ ] Push/thiết bị mới có challenge và kênh bảo vệ, không chỉ bấm Approve.
- [ ] WebAuthn đăng ký đúng challenge, origin, RP ID và chính sách UV/attestation cần thiết.
- [ ] Mã binding, challenge và yêu cầu đăng ký có hạn, dùng một lần, giới hạn thử và bảo vệ cạnh tranh.
- [ ] Pending factor không có quyền đăng nhập, reset hoặc thay yếu tố khác.
- [ ] Có thông báo độc lập, audit và đường báo đăng ký trái phép/thu hồi nhanh.
- [ ] Hỗ trợ mất mọi yếu tố qua account recovery có kiểm soát, không bypass tùy tiện.
- [ ] Có kế hoạch cho yếu tố dự phòng và thu hồi yếu tố cũ sau thay thế.
- [ ] Không lưu OTP, QR secret, recovery code hoặc private key ở log/phân tích.

## 20. Bài tập tự đánh giá

### Bài 1 — Hai bằng chứng khác nhau

Một dịch vụ yêu cầu người dùng nhập mã SMS ở số mới trước khi đổi MFA nhưng không yêu cầu xác thực lại. Hãy giải thích dịch vụ **đã xác minh điều gì** và **chưa xác minh điều gì**. Đề xuất sửa đúng cổng kiểm soát.

### Bài 2 — Kích hoạt TOTP bị lỗi

Người dùng đã quét QR nhưng nhập sai mã ba lần và đóng trình duyệt. Bạn thiết kế trạng thái yếu tố và cách xử lý secret đang chờ ra sao để không bật yếu tố chưa được xác nhận?

### Bài 3 — Passkey đồng bộ

Một passkey được đăng ký thành công trên điện thoại rồi đồng bộ tới laptop. Điều này chứng minh kiểm soát **credential** hay một **thiết bị duy nhất**? Khi mất điện thoại, thu hồi credential sẽ có hệ quả gì?

### Bài 4 — Kẻ gian chiếm phiên

Một người khác có cookie ứng dụng nhưng không có authenticator cũ. Hãy thiết kế bước step-up, cảnh báo và thu hồi để họ không thể gắn điện thoại mới.

### Bài 5 — Khôi phục có giới hạn

Người dùng mất toàn bộ yếu tố và không thể hoàn tất reauthentication bằng phương thức cũ. Hãy thiết kế quy trình recovery kiểm soát danh tính, phê duyệt, tạm hạn chế và audit. Vì sao không dùng mã gửi đến số **mới tự khai** làm bằng chứng duy nhất?

### Bài 6 — Kiểm thử cạnh tranh

Hai yêu cầu hoàn tất cùng một challenge binding đúng trong cùng một thời điểm. Điều kiện nào bảo đảm chỉ một lần kích hoạt thành công? Kết quả nào chứng minh hệ thống sai?

### Câu hỏi ôn tập

1. Proof of control và reauthentication trước khi thêm yếu tố khác nhau ra sao?
2. Vì sao QR TOTP được hiển thị không đủ để kích hoạt MFA?
3. Một mã SMS ở số mới chứng minh quyền gì và không chứng minh điều gì?
4. Khi thêm authenticator mới, NIST yêu cầu thông báo như thế nào?
5. Trường hợp binding giữa hai endpoint dùng mã ngắn hạn theo NIST có yêu cầu gì về một lần dùng/thời hạn?
6. Vì sao không được sử dụng yếu tố `pending` để đăng nhập?
7. Attestation WebAuthn có mặc nhiên chứng minh đúng chủ tài khoản không?
8. Synced passkey có đồng nghĩa mỗi credential chỉ có một thiết bị không?
9. Vì sao recovery không được giảm toàn bộ kiểm soát của enrollment?
10. Khi nào nên thu hồi yếu tố cũ trong quy trình thay thế bình thường?
11. Nếu kẻ gian chiếm phiên, quy trình nào giúp tránh thêm yếu tố lâu dài?
12. Khi binding sai, đội bảo mật cần kiểm tra thêm những gì ngoài factor mới?

**Đáp án gợi ý:** (1) quyền sửa tài khoản so với khả năng dùng yếu tố mới; (2) chưa có mã được xác minh; (3) kiểm soát kênh số tại thời điểm, không xác nhận chủ tài khoản; (4) qua cơ chế độc lập với giao dịch binding; (5) bảo vệ kênh, mã chỉ một lần và tối đa 10 phút trong trường hợp nêu; (6) chưa đạt điều kiện; (7) không; (8) không; (9) trở thành bypass của hệ thống; (10) sau khi yếu tố mới đã kiểm chứng/hoạt động, trừ trường hợp nghi bị chiếm; (11) reauthentication, audit và cảnh báo; (12) phiên/token, quyền, các authenticator khác, hành động bất thường.

## 21. Tổng kết

**Kích hoạt yếu tố xác thực** không phải thao tác đổi một cờ trong hồ sơ người dùng. Nó là một **nghi thức liên kết danh tính với authenticator mới**, có hai điều kiện độc lập:

1. Người thực hiện có **quyền thay đổi tài khoản**, được xác thực lại hoặc phục hồi theo chính sách phù hợp.
2. Người đăng ký **chứng minh khả năng kiểm soát authenticator mới** bằng bằng chứng tương ứng: mã TOTP/HOTP, quyền nhận SMS có giới hạn, challenge thiết bị push hoặc credential mật mã WebAuthn.

Yếu tố chỉ được dùng sau khi cả hai điều kiện được đánh giá đúng, yêu cầu còn hạn và chưa dùng, trạng thái cập nhật an toàn và người dùng được thông báo. **Đăng ký lần đầu, thay thế và khôi phục** đòi đường kiểm soát riêng; quy trình khôi phục yếu có thể phá hỏng lợi ích của mọi phương thức MFA mạnh.

Đây là nền tảng để xây dựng vòng đời MFA đáng tin cậy: **thêm đúng yếu tố cho đúng tài khoản, đúng người, đúng thời điểm, và có khả năng thu hồi khi cần**.

## Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding tại enrollment, thêm authenticator sau enrollment, liên kết giữa endpoint, thông báo và recovery.
- [NIST SP 800-63B-4 – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): yếu tố OTP/OOB, độ mạnh, bảo vệ bí mật, vòng đời và thiết bị.
- [W3C – Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): nghi thức đăng ký, `clientDataJSON`, `attestationObject`, RP ID, origin và điều kiện xác minh.
- [RFC 6238 – TOTP](https://www.rfc-editor.org/rfc/rfc6238): mã theo thời gian, cửa sổ lệch và xác thực dùng một lần.
- [RFC 4226 – HOTP](https://www.rfc-editor.org/rfc/rfc4226): bộ đếm, xác minh và đồng bộ mã OTP.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): đăng ký yếu tố mới, thay đổi phương thức MFA, khôi phục và kiểm soát lạm dụng.
