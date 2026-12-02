# Xác thực lại khi thêm, thay hoặc xóa phương tiện nhạy cảm

Người dùng đã đăng nhập vào một tài khoản có MFA và mở trang **Quản lý phương thức xác thực**. Họ muốn thêm passkey trên điện thoại mới, thay ứng dụng tạo mã TOTP hoặc xóa khóa bảo mật cũ. Nếu hệ thống chỉ kiểm tra rằng trình duyệt đang có phiên đăng nhập, một kẻ tấn công chiếm được phiên đó có thể **thêm bộ xác thực của mình**, **xóa lớp bảo vệ của chủ tài khoản** hoặc **đổi kênh khôi phục** để duy trì quyền truy cập lâu dài.

Vì thế, **thêm, thay và xóa phương tiện nhạy cảm phải được xem là thao tác bảo mật có ảnh hưởng đến quyền đăng nhập trong tương lai**, không phải chỉnh sửa thông tin cá nhân thông thường. Hệ thống cần **xác thực lại (*reauthentication*) hoặc nâng mức xác thực (*step-up*)** ở thời điểm phù hợp, xác minh đúng nội dung thay đổi, chứng minh bộ xác thực mới hoạt động và quản lý an toàn các trạng thái trước–sau.

Bài thuộc chương **Đăng ký và vòng đời yếu tố** trong module xác thực đa yếu tố. Ở đây, *phương tiện nhạy cảm* chủ yếu chỉ **authenticator và thành phần có thể cấp hoặc khôi phục quyền truy cập**: khóa bảo mật, passkey, ứng dụng OTP, thiết bị phê duyệt push, yếu tố dự phòng, mã khôi phục, email/số điện thoại khôi phục và thiết bị đáng tin. Đây là kiến thức an toàn thông tin chung, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **phiên đã đăng nhập** chưa đủ để cho phép thay đổi phương thức xác thực.
2. Phân biệt **xác thực lại**, **step-up**, **kiểm tra quyền quản lý yếu tố** và **chứng minh quyền kiểm soát phương tiện mới**.
3. Xác định mức kiểm soát khác nhau khi **thêm**, **thay**, **xóa**, **đặt lại** hoặc **đổi kênh khôi phục**.
4. Thiết kế luồng an toàn khi người dùng **còn yếu tố cũ** và khi **đã mất mọi yếu tố**.
5. Áp dụng các nguyên tắc: **xác thực gần đây**, **ràng buộc với đúng hành động/tài khoản**, **chống dùng lại**, **ghi audit** và **thông báo thay đổi**.
6. Phân tích rủi ro với TOTP, passkey/FIDO2, thiết bị push, SMS/email và passkey đồng bộ.
7. Viết ma trận kiểm thử và runbook ứng cứu khi có dấu hiệu thay đổi authenticator trái phép.

## 2. Vì sao thao tác quản lý yếu tố là mục tiêu giá trị cao?

Một lần đăng nhập trái phép có thể kết thúc khi phiên hết hạn. Nhưng nếu kẻ tấn công **đăng ký thêm authenticator của mình**, họ có thể quay lại sau khi mật khẩu đã được thay. Nếu họ **xóa yếu tố mạnh** hoặc **đổi kênh recovery**, tài khoản có thể bị hạ bảo đảm lâu dài.

| Thao tác | Tác động trực tiếp | Rủi ro nếu chỉ dựa vào session |
| --- | --- | --- |
| **Thêm passkey/khóa FIDO2** | Cấp thêm đường đăng nhập mới | Kẻ chiếm phiên cài khóa của mình |
| **Thêm ứng dụng TOTP** | Cấp quyền tạo OTP từ seed mới | Bí mật bị sao chép hoặc gắn nhầm tài khoản |
| **Thay thiết bị push** | Chuyển điểm phê duyệt MFA | Kẻ gian nhận yêu cầu phê duyệt trên thiết bị riêng |
| **Xóa authenticator** | Loại bỏ một cơ chế bảo vệ | Xóa yếu tố duy nhất hoặc phương thức kháng phishing |
| **Thay email/số khôi phục** | Chuyển đường lấy lại tài khoản | Vượt MFA bằng quy trình recovery |
| **Tạo/xem lại mã dự phòng** | Cấp bí mật thay thế khi mất yếu tố | Bản sao recovery code bị sử dụng sau này |
| **Bật “tin cậy thiết bị này”** | Có thể giảm yêu cầu xác thực trong các lần sau | Phiên/thiết bị lạ được ghi nhớ không phù hợp |

Những thao tác trên **không có cùng mức rủi ro**, nhưng đều có thể thay đổi ranh giới tin cậy. Chính sách nên xét cả **độ nhạy cảm của tài khoản** lẫn **quyền được tạo ra hoặc bị loại bỏ sau thay đổi**.

## 3. Phân biệt xác thực lại, step-up và xác minh phương tiện mới

| Hoạt động | Câu hỏi bảo mật | Ví dụ |
| --- | --- | --- |
| **Reauthentication** | Người đang yêu cầu có thể chứng minh lại quyền dùng authenticator đã tin cậy không? | Yêu cầu dùng passkey hiện có trước khi xóa khóa cũ |
| **Step-up** | Bằng chứng hiện tại có đạt mức mạnh hơn mà thao tác này yêu cầu không? | Từ phiên chỉ có mật khẩu sang khóa FIDO2 có UV |
| **Authorization** | Người đó có quyền thay yếu tố của **tài khoản/tenant này** không? | Người dùng không được xóa MFA của tài khoản khác |
| **New-authenticator proof** | Authenticator sắp thêm có thực sự được thiết lập và dùng được không? | TOTP nhập mã thử; WebAuthn hoàn tất đăng ký |
| **Change confirmation** | Người dùng đã chủ động chấp nhận **đúng thao tác** chưa? | Xác nhận “Xóa khóa A”, không phải chỉ “Tiếp tục” |
| **Recovery verification** | Khi không còn yếu tố cũ, có nguồn tin thay thế nào đủ mạnh để cấp lại quyền? | Quy trình khôi phục được phê duyệt và ghi audit |

Những bước này **không thay thế nhau**. Đăng ký passkey mới thành công chỉ chứng minh khả năng sử dụng khóa mới theo giao thức; **không tự chứng minh người được phép thêm khóa vào tài khoản**. Ngược lại, nhập lại mật khẩu có thể xác minh một bí mật đang biết nhưng chưa chắc đủ mạnh để cho phép xóa yếu tố chống phishing của tài khoản quản trị.

### 3.1. “Xác thực gần đây” nghĩa là gì?

Một phiên có thể được thiết lập bằng MFA từ nhiều giờ trước. **Recent authentication** yêu cầu xác thực lại đủ gần với thao tác nhạy cảm theo một **khoảng thời gian do chính sách quy định**, dựa trên mức rủi ro và thuộc tính phiên.

Hệ thống cần xem:

- **Thời điểm xác thực thực sự** và phương thức đã dùng, không chỉ thời điểm gửi request gần nhất.
- Bằng chứng đó có **đạt mức bảo đảm** mà hành động cần không.
- Người dùng có vừa **đổi thiết bị, địa điểm/ngữ cảnh hoặc bị phát hiện hành vi bất thường** không.
- Có cần **thao tác xác minh mới** ngay lúc thay đổi hay có thể chấp nhận một xác thực gần đây đã đạt chính sách.

Không lấy thời gian sống của cookie để suy rằng người dùng vừa được xác thực. Cũng không mặc định một mốc phút cố định là tiêu chuẩn chung cho mọi loại tài khoản.

## 4. Nguyên tắc cốt lõi: xác thực lại trước khi quyền mới có hiệu lực

~~~text
Người dùng đang có phiên
          |
          v
Yêu cầu THÊM / THAY / XÓA authenticator
          |
          v
Xác định account, tenant, action, đối tượng,
chính sách, trạng thái và rủi ro
          |
          v
Đã có bằng chứng xác thực gần đây đủ mạnh?
         / \
       Chưa  Có
        |     |
        v     |
  Reauth/step-up
        |     |
        +-----+
          |
          v
Kiểm tra quyền, ràng buộc action/request,
chứng minh phương tiện mới nếu cần
          |
          v
Xác nhận chính xác thay đổi
          |
          v
Commit trạng thái nhất quán + audit
          |
          v
Thông báo, xử lý phiên và kiểm chứng kết quả
~~~

**Điều kiện bắt buộc:** thất bại ở một bước kiểm tra phải **dừng thay đổi**. Không cho một lỗi hệ thống, timeout xác thực lại hoặc hủy giữa chừng tự chuyển thành thao tác thành công.

### 4.1. Ràng buộc xác thực lại với đúng ý định

Một lần step-up cho **“Thêm khóa dự phòng A”** không được âm thầm dùng để **“Xóa khóa chính B”**. Dịch vụ nên gắn việc ủy quyền thay đổi với:

- **Tài khoản và tenant** đúng.
- **Loại thao tác**: thêm, thay, xóa hay đổi recovery.
- **Đối tượng**: credential ID/thiết bị/kênh cần thay.
- **Thời gian, request ID/nonce, trạng thái chưa dùng**.
- Các điều kiện về **mức xác thực, vai trò, rủi ro** và xác nhận người dùng.

Không đủ nếu phía client gửi mỗi `reauthenticated=true` hoặc máy chủ cho phép mọi hành động quản lý MFA trong một thời gian dài sau một lần xác thực lại.

## 5. Ma trận chính sách theo loại thay đổi

| Thao tác | Bằng chứng trước thay đổi | Bước riêng cần kiểm tra | Quyết định sau thay đổi |
| --- | --- | --- | --- |
| **Thêm authenticator dự phòng** | Reauth bằng yếu tố đã tin cậy, đủ mức | Chứng minh authenticator mới, đúng tài khoản | Gắn mới; thông báo, lưu audit |
| **Thay authenticator khi còn yếu tố cũ** | Reauth với yếu tố hiện còn | Đăng ký/kiểm tra mới trước khi thu hồi cũ | Chuyển đổi có kiểm soát |
| **Xóa một authenticator còn dự phòng** | Reauth đủ mức và quyền xóa | Xác định đúng credential cần xóa | Thu hồi credential, kiểm tra phương án còn lại |
| **Xóa yếu tố cuối cùng** | Bằng chứng cao theo chính sách | Kiểm tra hậu quả mất truy cập/hạ cấp | Có thể chặn hoặc yêu cầu đăng ký thay thế trước |
| **Đổi email/số khôi phục** | Reauth mạnh phù hợp | Xác minh kênh mới, kiểm soát kênh cũ | Thông báo và xử lý rủi ro đổi điểm nhận |
| **Reset vì mất toàn bộ yếu tố** | Không thể yêu cầu dùng yếu tố đã mất | Recovery verification độc lập, kiểm soát đặc biệt | Thu hồi cũ, đăng ký mới, kiểm tra phiên |
| **Thay khóa quản trị** | Step-up đủ bảo đảm và quyền được phê duyệt | Có thể cần phê duyệt người thứ hai/quản lý thiết bị | Audit và ngăn fallback yếu |

Ma trận là **khung thiết kế**. Yêu cầu chính xác phải theo chính sách rủi ro, tiêu chuẩn xác thực đang áp dụng và khả năng phục hồi thực tế, không coi bảng này là quy định bắt buộc cho mọi dịch vụ.

## 6. Thêm authenticator: đừng chỉ xác minh thiết bị mới

Ví dụ người dùng đang có mật khẩu và TOTP, muốn thêm một passkey.

**Quy trình an toàn:**

1. Xác định tài khoản và nhận diện yêu cầu **“Thêm passkey”**.
2. Yêu cầu **xác thực lại bằng phương thức hiện có đủ mạnh** nếu phiên chưa đáp ứng chính sách.
3. Phát hành yêu cầu đăng ký có **challenge mới, thời hạn và account binding**.
4. Authenticator tạo credential; RP kiểm tra dữ liệu đăng ký theo WebAuthn, gồm challenge, RP ID/origin, UP/UV và chính sách phù hợp.
5. Chỉ khi đủ cả **quyền đăng ký** và **bằng chứng credential mới**, mới ghi credential ở trạng thái active.
6. Thông báo đến kênh đã đăng ký, ghi audit và hiển thị danh sách authenticator sau thay đổi.

~~~text
Xác thực lại thành công
          |
          v
Yêu cầu đăng ký mới (pending)
          |
          v
Authenticator tạo bằng chứng
          |
          v
Verifier kiểm tra và gắn đúng account
          |
          +-- FAIL --> Hủy/đóng pending; không cấp quyền
          |
          +-- PASS --> Active; audit + thông báo
~~~

**Không coi một màn hình “Đã tạo passkey” là kết quả cuối** nếu máy chủ chưa xác nhận credential mới được gắn đúng. Một khóa mới do kẻ gian nắm giữ cũng có thể tạo chữ ký hợp lệ; bước reauth trước đó mới là một phần giúp xác nhận **quyền được thêm khóa**.

### 6.1. Với TOTP, seed là bí mật cần bảo vệ

Khi thêm ứng dụng TOTP:

- Sinh **seed mới** cho yêu cầu đăng ký, bảo vệ QR/URI thiết lập.
- Chỉ cấp seed trong **phiên enrollment hợp lệ**, không đưa vào log hay công cụ hỗ trợ.
- Yêu cầu mã kiểm chứng từ seed trước khi bật trạng thái active.
- Giới hạn số lần thử, hết hạn yêu cầu pending và không tái dùng seed đã nghi lộ.
- Khi có nhiều authenticator TOTP, phải quản lý **binding và trạng thái từng authenticator**, tránh một mã của A được dùng để kích hoạt B.

Một mã TOTP đúng chứng minh có khả năng tạo/nhận mã theo seed, **không chứng minh chỉ có một thiết bị vật lý đang giữ seed**.

## 7. Thay authenticator khi người dùng vẫn còn phương thức cũ

Thay thiết bị được khuyến nghị theo trình tự **“xác minh người yêu cầu → đăng ký mới → kiểm tra mới → thu hồi cũ”**, nếu hoàn cảnh cho phép.

~~~text
Auth A đang hoạt động
        |
        v
Reauth bằng A hoặc bằng phương thức đủ mạnh khác
        |
        v
Đăng ký Auth B trong trạng thái pending
        |
        v
Kiểm tra B thực sự hoạt động
       / \
    FAIL PASS
     |    |
     v    v
  Giữ A  Kích hoạt B
             |
             v
       Thu hồi A theo yêu cầu
       và chính sách chuyển đổi
             |
             v
       Xác minh trạng thái cuối
~~~

Trình tự này giúp giảm nguy cơ **khóa nhầm người dùng** khi bộ xác thực mới chưa dùng được.

### 7.1. Ngoại lệ: yếu tố cũ có thể đã bị xâm nhập

Nếu có dấu hiệu Auth A bị lộ seed, bị mất và không còn tin cậy, không nên tiếp tục sử dụng nó để xác thực lại chỉ vì “đúng quy trình”. Cần **quy trình ứng cứu/recovery** phù hợp: sử dụng phương thức khác đã được đăng ký hoặc thẩm tra chủ tài khoản bằng cơ chế độc lập, rồi thu hồi A và xử lý phiên.

**Không có một thứ tự duy nhất cho mọi sự cố.** Với trường hợp chuyển máy bình thường, có thể kiểm tra B trước khi xóa A; với yếu tố bị chiếm, **ưu tiên ngăn sử dụng A trái phép** song song với khôi phục có kiểm soát.

### 7.2. Kiểm tra đối tượng được thay

Nếu người dùng có ba khóa bảo mật, giao diện phải giúp phân biệt khóa nào đang được thay dựa trên nhãn, ngày đăng ký và thông tin đáng tin nếu có. Tên do người dùng đặt chỉ là **nhãn quản lý**, không phải bằng chứng duy nhất về phần cứng.

Một yêu cầu “Thay khóa A bằng B” cần xác định **credential A**, không thu hồi nhầm khóa C vì hai khóa có tên giống nhau.

## 8. Xóa authenticator: bảo vệ thao tác giảm khả năng đăng nhập

Xóa một yếu tố có thể là:

- Loại bỏ một thiết bị đã bị mất.
- Dọn một phương thức không còn được sử dụng.
- Chuyển từ OTP nhập tay sang passkey mạnh hơn.
- Hạ cấp tài khoản khi xóa phương thức bắt buộc.
- Hành động do kẻ tấn công thực hiện để bỏ lớp bảo vệ.

Vì vậy, **nút “Xóa” là điểm cần kiểm tra reauth, quyền và hậu quả**.

### 8.1. Quy trình xóa an toàn

1. Xác định đúng **tài khoản/tenant** và credential mục tiêu.
2. Kiểm tra người yêu cầu **được phép quản lý** credential đó.
3. Yêu cầu reauth/step-up đủ mức, tránh xác minh chỉ bằng chính phương thức đang nghi bị chiếm.
4. Hiển thị rõ: **“Bạn sắp xóa khóa bảo mật X khỏi tài khoản Y”**.
5. Kiểm tra **chính sách tối thiểu**: sau xóa còn phương thức đăng nhập/recovery hợp lệ không?
6. Thực hiện vô hiệu hóa credential một cách nhất quán, ngăn đăng nhập mới bằng credential bị xóa.
7. Thông báo, ghi audit và đánh giá phiên/trusted devices đã được cấp.

**Không đủ** nếu hệ thống chỉ xóa nhãn thiết bị trong giao diện còn verifier vẫn chấp nhận chữ ký của credential cũ.

### 8.2. Xóa yếu tố cuối cùng

Tình huống xóa **authenticator cuối cùng** cần bảo vệ đặc biệt. Hệ thống phải tránh hai cực đoan:

- **Cho phép xóa thoải mái:** tài khoản bị hạ xuống mật khẩu hoặc cơ chế recovery yếu ngoài chính sách.
- **Chặn vĩnh viễn:** người dùng mất thiết bị không còn con đường hợp lệ để phục hồi.

Thiết kế phù hợp có thể yêu cầu **đăng ký phương thức thay thế trước khi xóa**, hoặc chuyển sang **recovery được quản lý** với bằng chứng đủ mạnh khi người dùng không còn khả năng sử dụng yếu tố cũ.

Không biến thông báo “Bạn chắc chắn muốn xóa?” thành **hàng rào bảo mật duy nhất**.

## 9. Đổi email, số điện thoại và mã khôi phục cũng cần xác thực lại

Email hoặc số điện thoại có thể chỉ là **kênh liên lạc**, không phải một yếu tố MFA độc lập. Nhưng nếu chúng được dùng để đặt lại mật khẩu, nhận mã dự phòng hoặc cấp lại authenticator, **thay đổi chúng có thể tương đương cấp quyền truy cập mới**.

Ví dụ: kẻ tấn công chiếm được phiên, đổi email khôi phục sang email của mình, rồi chờ dùng luồng “Quên mật khẩu”. Người dùng có thể vẫn đăng nhập MFA bình thường hôm nay, nhưng kẻ gian đã tạo **đường chiếm tài khoản trong tương lai**.

Để giảm rủi ro:

- Reauth/step-up trước khi thay thông tin recovery theo mức bảo đảm cần thiết.
- Kiểm tra quyền kiểm soát **điểm nhận mới** bằng quy trình phù hợp.
- Thông báo đến **kênh cũ** nếu còn đáng tin; không dùng một email mới vừa nhập làm nguồn xác minh duy nhất.
- Cân nhắc giữ trạng thái **pending** hoặc áp dụng kiểm soát bổ sung đối với thay đổi có rủi ro cao.
- Có cách báo cáo thay đổi không do chủ tài khoản thực hiện và đảo ngược/ứng cứu theo chính sách.

**Xem lại mã dự phòng** hoặc **phát hành bộ mã khôi phục mới** cũng là thao tác nhạy cảm; nếu mã đã được xem hoặc sao chép trái phép, người dùng không thể bảo vệ chúng chỉ bằng cách đổi mật khẩu.

## 10. Trường hợp mất mọi yếu tố: reauthentication không thể dựa trên thứ đã mất

Yêu cầu “hãy xác thực lại bằng khóa đã mất” là bế tắc. Khi không còn phương thức cũ đáng tin, phải tách một **quy trình recovery** đủ bảo đảm, không âm thầm bỏ qua kiểm tra.

~~~text
Người dùng không còn authenticator
               |
               v
Yêu cầu khôi phục có ghi nhận rủi ro
               |
               v
Xác minh người yêu cầu bằng nguồn tin
độc lập và chính sách tương ứng
          /            \
      Không đạt       Đạt
         |             |
         v             v
    Từ chối/ghi log   Phê duyệt recovery
                        |
                        v
                  Thu hồi yếu tố cũ
                  nếu mất/lộ/nghi lộ
                        |
                        v
                  Đăng ký yếu tố mới
                        |
                        v
                  Kiểm thử + xử lý
                  session + audit
~~~

### 10.1. Nguồn tin thay thế phải phù hợp rủi ro

Một dịch vụ bí danh ít rủi ro có thể sử dụng **authenticator dự phòng hoặc mã khôi phục** đã cấp. Hệ thống doanh nghiệp có thể dùng **nguồn danh tính đã thẩm tra, người quản lý được ủy quyền hoặc quy trình cấp lại khóa**. Tài khoản quản trị đặc quyền có thể cần **kiểm soát nhiều người** hoặc biện pháp xác minh bổ sung.

Không coi việc biết **ngày sinh, tên phòng ban hay email công khai** là bằng chứng đủ để xóa MFA mạnh. Đồng thời không mặc định mọi tài khoản phải dùng giấy tờ pháp lý; mức xác minh cần dựa vào yêu cầu dịch vụ và các quy định áp dụng.

### 10.2. Helpdesk không được là đường đi vòng dễ nhất

Khi nhân viên hỗ trợ có quyền đặt lại MFA, cần:

1. Xác định **thẩm quyền của nhân viên** và tài khoản được phép xử lý.
2. Có quy trình **xác minh người yêu cầu** không chỉ dựa trên dữ liệu dễ tìm.
3. Ghi **lý do, người duyệt, thời điểm, đối tượng bị thu hồi và credential mới**.
4. Thông báo qua kênh đã đăng ký và cho phép báo cáo gian lận.
5. Giới hạn hoặc theo dõi những trường hợp **reset lặp lại** và tài khoản có đặc quyền.

Recovery là **một lần cấp quyền đăng nhập mới**, không phải một thao tác dịch vụ khách hàng không có hậu quả bảo mật.

## 11. Chọn mức xác thực lại dựa trên rủi ro

Một chính sách nhất quán nên xét ít nhất:

| Tín hiệu | Ví dụ | Tác động đến quyết định |
| --- | --- | --- |
| **Độ nhạy cảm tài khoản** | Tài khoản phổ thông hay quản trị | Có thể yêu cầu authenticator mạnh/phê duyệt bổ sung |
| **Loại thay đổi** | Thêm khóa dự phòng hay xóa MFA cuối cùng | Xóa/yếu tố recovery thường ảnh hưởng lớn hơn |
| **Phương thức xác thực gần nhất** | Mật khẩu, TOTP, khóa bảo mật có UV | Chấp nhận hay yêu cầu step-up |
| **Tuổi phiên** | Mới xác thực hay session tồn tại lâu | Có cần thao tác xác minh mới không |
| **Trạng thái thiết bị/phiên** | Thiết bị quen thuộc, bất thường hoặc nghi bị chiếm | Tăng kiểm soát, đình chỉ hoặc điều tra |
| **Đường recovery còn lại** | Có khóa dự phòng không, email có đáng tin không | Ngăn khóa tài khoản hoặc hạ bảo đảm |
| **Nguồn thay đổi** | Giao diện chính chủ, API, helpdesk, IdP | Kiểm tra quyền và bằng chứng tương ứng |

### 11.1. Không suy AAL chỉ từ số nút bấm

Các khung hướng dẫn xác thực như NIST Digital Identity Guidelines phân biệt nhiều **mức bảo đảm xác thực (AAL)**. Đáp ứng yêu cầu mức nào phụ thuộc **authenticator, giao thức, bảo vệ bí mật, phiên, recovery và quy trình**; không thể gắn nhãn mức bảo đảm cao chỉ vì người dùng nhập một OTP hoặc bật push.

Với chính sách yêu cầu khả năng **chống phishing**, OTP nhập tay và push có number matching **không mặc nhiên tương đương** WebAuthn/FIDO2 được xác minh đúng. Nhưng dùng WebAuthn để reauth cũng **không tự ràng buộc một giao dịch thay đổi yếu tố**, trừ khi RP thiết kế và kiểm tra ràng buộc yêu cầu/thao tác phù hợp.

## 12. Luồng bảo mật kỹ thuật: giữ đúng trạng thái và chống thay đổi chéo

Xét yêu cầu “Xóa credential A khỏi tài khoản U”:

~~~text
REQUEST_CREATED
      |
      v
POLICY_EVALUATED
      |
      v
REAUTH_REQUIRED / ALREADY_SATISFIED
      |
      v
REAUTH_VERIFIED FOR U + ACTION + TARGET A
      |
      v
USER_CONFIRMED EXACT CHANGE
      |
      v
COMMIT: REVOKE CREDENTIAL A
      |
      v
VERIFY + AUDIT + NOTIFY
~~~

Nếu người dùng hủy, challenge hết hạn hoặc credential A thay đổi trạng thái do một phiên khác, không được hoàn thành thao tác chỉ nhờ **một cờ đã xác thực lại**.

### 12.1. Điều kiện phía verifier

- Request có **ID khó đoán, hạn dùng và trạng thái không tái sử dụng**.
- Chính sách, account/tenant, action và credential mục tiêu được xác định **phía server**.
- Reauth/step-up chứng minh bằng chứng **đạt policy và gắn với yêu cầu phù hợp**, không phải một chuỗi do client tự khai.
- **CSRF, quyền API và kiểm tra phiên** được áp dụng cho mọi đường thay đổi, không chỉ UI chính.
- Xử lý đồng thời đảm bảo **không ghi đè binding, không xóa nhầm** và không chấp nhận một phê duyệt cho hai yêu cầu.
- Chỉ thông báo “hoàn tất” khi trạng thái backend được ghi nhận và có khả năng xác minh.

### 12.2. Một ví dụ trạng thái — không phải API chuẩn

~~~yaml
change_request:
  id: "change-example-018"
  account_id: "<account-da-xac-minh>"
  tenant: "<tenant-duoc-phep>"
  action: "remove_authenticator"
  target_credential_ref: "<credential-id-noi-bo>"
  policy: "strong-reauth-required"
  reauth_state: "pending"
  change_state: "not_committed"
  expires_at: "<server-timestamp>"
~~~

Đây là **mô hình dữ liệu minh họa**. Không lưu session token, mã OTP còn hiệu lực, seed hoặc private key trong bản ghi có thể truy cập tùy ý. Verifier phải tự kiểm tra điều kiện và không tin các trường client gửi như nguồn quyền hạn.

## 13. Rủi ro với passkey, FIDO2 và credential đồng bộ

Với passkey/WebAuthn, RP thường lưu **credential ID, public key và trạng thái**. Authenticator giữ hoặc quản lý private key và tạo chữ ký trên challenge.

**Khi thêm passkey:**

- Kiểm tra **quyền được thêm** dựa trên reauth/step-up đủ mạnh.
- Xác minh đăng ký theo WebAuthn với đúng challenge, RP ID/origin và thuộc tính UP/UV cần thiết.
- Ghi credential vào **đúng tài khoản/tenant**; tránh một session quản trị khác tự đổi binding.

**Khi xóa passkey:**

- Reauth và kiểm tra đúng **credential mục tiêu**.
- RP phải **ngừng chấp nhận credential đã thu hồi** cho đăng nhập mới.
- Cân nhắc thu hồi phiên/token liên quan theo tình huống rủi ro.

### 13.1. Với passkey đồng bộ, xóa ở đâu?

Một passkey có thể được đồng bộ trên nhiều thiết bị dưới **cùng một credential**. Vì vậy:

| Thao tác | Hiệu lực thường có | Không nên mặc định |
| --- | --- | --- |
| **RP thu hồi credential** | Các bản sử dụng cùng credential không còn đăng nhập vào RP đó | Private key biến mất khỏi mọi thiết bị |
| **Xóa passkey trên một thiết bị** | Gỡ bản lưu/khả năng dùng trong phạm vi đó | RP đã xóa binding hay các bản sync khác đã mất |
| **Gỡ thiết bị khỏi tài khoản đồng bộ** | Giảm/quản trị quyền tham gia đồng bộ theo nhà cung cấp | RP tự thu hồi credential |
| **Đăng xuất/thu hồi session** | Chấm dứt quyền phiên theo cơ chế dịch vụ | Credential không thể được dùng xác thực mới |

Nếu mục tiêu là **loại bỏ một điện thoại bị mất nhưng giữ quyền trên máy tính bảng có cùng credential đồng bộ**, RP thường không có bằng chứng mật mã riêng để **thu hồi chỉ một bản sao** rồi tiếp tục tin cùng credential trên thiết bị kia. Có thể cần **đăng ký credential độc lập mới** và thu hồi credential chung cũ.

## 14. TOTP, SMS và push khi thay yếu tố

### 14.1. TOTP

Khi chuyển ứng dụng tạo OTP sang thiết bị mới, có thể xảy ra hai trường hợp:

- **Dùng lại/khôi phục seed cũ:** tiện lợi, nhưng thiết bị cũ hoặc bản backup có thể vẫn tạo mã; không thể tuyên bố đã thu hồi thiết bị cũ nếu seed còn dùng được.
- **Đăng ký seed mới:** sau khi kiểm tra quyền, tạo seed mới, xác minh mã, rồi thu hồi seed cũ theo chính sách. Điều này tách tốt hơn quyền của thiết bị cũ trong các trường hợp nguy cơ.

Nếu seed cũ **nghi đã bị lộ**, phải xử lý như sự cố; không dùng seed đó làm bằng chứng duy nhất cho quyền thay yếu tố.

### 14.2. SMS/thoại và thay số

Đổi số điện thoại không chỉ là thay một trường dữ liệu. Nếu số đang dùng nhận OTP hoặc mã khôi phục, thay đổi điểm nhận có thể làm **chuyển quyền tiếp nhận mã**. Cần reauth, xác minh quyền dùng số mới và đánh giá nguy cơ SIM swap/chiếm số, không coi số điện thoại là chứng minh danh tính pháp lý.

### 14.3. Push

Khi thay ứng dụng phê duyệt push:

1. Xác thực lại quyền được thay thiết bị.
2. Đăng ký **credential/thiết bị push mới** bằng cơ chế chứng minh quyền kiểm soát phù hợp.
3. Thử phê duyệt một yêu cầu được ràng buộc đúng tài khoản/ngữ cảnh.
4. Thu hồi binding của thiết bị cũ khi cần.

**Push token** chỉ phục vụ gửi thông báo, không tự là bằng chứng người dùng sở hữu authenticator đã đăng ký. Thông báo đã được giao hoặc nút “Approve” không được thay thế kiểm tra phản hồi có bảo vệ tại verifier.

## 15. Thông báo, thời gian chờ và phản hồi thay đổi bất thường

Thay đổi yếu tố cần **truy vết và khả năng phát hiện gian lận**, không chỉ ngăn chặn ở màn hình thao tác.

| Sự kiện | Thông báo nên làm rõ |
| --- | --- |
| Thêm phương thức mới | Tài khoản, loại phương thức, thời điểm, cách báo cáo nếu không phải chủ tài khoản |
| Xóa credential | Phương thức nào bị xóa, những đường đăng nhập nào bị ảnh hưởng |
| Thay kênh recovery | Kênh cũ/kênh mới được che phù hợp và hướng xử lý nếu không chủ ý |
| Reset MFA qua hỗ trợ | Yêu cầu recovery nào, thời gian, liên hệ chính thức để khiếu nại |
| Phát hiện thay đổi trái phép | Cảnh báo, trạng thái khóa/thu hồi, hướng dẫn từ thiết bị đáng tin |

**Gửi thông báo tới kênh đã biết trước thay đổi** có thể hữu ích, đặc biệt khi email/số mới bị kẻ gian kiểm soát. Tuy nhiên, thông báo **không chứng minh người dùng đã đọc** và không phải cơ chế bảo vệ duy nhất.

Một số thay đổi rủi ro cao có thể cần **thời gian chờ hoặc phê duyệt tăng cường** theo chính sách. Không có quy tắc chung rằng mọi thao tác cần cùng một thời gian chờ; phải cân bằng khả năng ngăn gian lận với nhu cầu khôi phục khẩn cấp.

## 16. Quản lý phiên sau khi thay đổi

Sau reauthentication và thay yếu tố, hệ thống cần quyết định xử lý **các phiên đã cấp từ trước**.

~~~text
Session S đã được cấp trước đó
              |
              v
      Thêm/xóa/thay yếu tố
              |
              v
      Có dấu hiệu xâm nhập?
        /             \
      Không             Có
       |                 |
       v                 v
  Áp dụng policy     Thu hồi phiên/token,
  phiên phù hợp      đánh giá thiết bị và
                     quyền truy cập liên quan
~~~

Cân nhắc:

- Khi thay một authenticator thông thường, có cần **xác thực lại một số phiên** cho hoạt động nhạy cảm không?
- Khi nghi bị chiếm tài khoản, có cần **đăng xuất mọi phiên** và thu hồi refresh token không?
- **Trusted-device cookies** có cho phép bỏ qua MFA sau khi phương thức mạnh bị xóa không?
- Có thay đổi nào ở **tài khoản quản trị, token API hoặc phiên ứng dụng liên kết** phải xử lý riêng không?

**Thu hồi credential ≠ thu hồi phiên.** Một passkey bị xóa khỏi danh sách đăng nhập có thể không ảnh hưởng ngay đến cookie đã cấp trước đó, trừ khi dịch vụ chủ động áp dụng chính sách quản lý phiên liên quan.

## 17. Bằng chứng và audit: ghi đủ để điều tra, không lộ bí mật

Một sự kiện quản lý authenticator nên có các trường tham chiếu:

| Thông tin | Lý do ghi | Giới hạn an toàn |
| --- | --- | --- |
| Account/tenant, actor và quyền | Xác định ai quản lý yếu tố của ai | Phân quyền xem dữ liệu định danh |
| Loại thay đổi và credential tham chiếu | Biết thêm, thay hay xóa đối tượng nào | Không lưu private key hoặc seed |
| Thời điểm, request ID, trạng thái | Điều tra replay và thao tác đồng thời | Không lưu token có thể tái sử dụng |
| Phương thức reauth/step-up đã đạt | Chứng minh điều kiện bảo vệ trước thay đổi | Không ghi OTP đang hiệu lực, mật khẩu, sinh trắc thô |
| Kết quả kiểm tra phương thức mới | Chứng minh enrollment hoàn tất | Chỉ lưu kết quả và tham chiếu đủ dùng |
| Hành động với session/trusted devices | Biết quyền cũ còn tồn tại không | Không in session token |
| Thông báo và xử lý recovery | Khả năng truy vết/ứng cứu | Chỉ lưu dữ liệu đúng mục đích |

**Không chỉ ghi “MFA changed = success”.** Cần biết **yếu tố nào**, **vì sao được phép**, **chứng minh bằng gì**, **tài khoản nào** và **quyền truy cập hiện tại ra sao**.

## 18. Tình huống phân tích

### Tình huống A — Session bị chiếm để thêm passkey

Một người dùng đã đăng nhập từ hôm trước. Kẻ tấn công có quyền sử dụng session cookie và vào trang quản lý bảo mật để thêm passkey. Dịch vụ chỉ kiểm tra session đang hoạt động nên cho phép.

**Điểm yếu:** không có recent-auth/step-up cho thao tác tạo **đường đăng nhập lâu dài**.

**Biện pháp:** yêu cầu reauth đủ mạnh trước enrollment; ràng buộc challenge với account/action; thông báo thay đổi; có cơ chế thu hồi credential mới và phiên khi phát hiện bất thường.

### Tình huống B — Đổi điện thoại TOTP nhưng để seed cũ hoạt động

Một người dùng đăng ký cùng seed TOTP trên điện thoại mới rồi xóa ứng dụng ở máy cũ. Dịch vụ không có thông tin nào để phân biệt hai bản seed.

**Điểm yếu:** xóa ứng dụng ở thiết bị cũ **không bảo đảm** bản sao seed đã biến mất khỏi mọi nơi.

**Biện pháp:** nếu yêu cầu thu hồi khả năng dùng của thiết bị cũ, dùng **seed mới**, xác minh thiết bị mới và thu hồi seed cũ; xử lý nghi ngờ rò rỉ theo runbook.

### Tình huống C — Xóa yếu tố cuối cùng làm hạ bảo mật

Một tài khoản quản trị được yêu cầu dùng khóa FIDO2. Người dùng bấm “Xóa khóa cuối cùng”, hệ thống chỉ hỏi lại mật khẩu rồi chuyển tài khoản sang đăng nhập bằng mật khẩu.

**Điểm yếu:** phương thức mới **không còn đáp ứng chính sách** tài khoản, dù có một bước hỏi lại.

**Biện pháp:** yêu cầu khóa thay thế đáp ứng chính sách trước khi xóa, hoặc recovery đặc quyền có phê duyệt và kiểm toán. Không để một mật khẩu đơn lẻ tự hạ cấp yêu cầu bắt buộc.

### Tình huống D — Đổi email khôi phục trước khi chiếm tài khoản

Kẻ gian dùng session bị chiếm để đổi email recovery rồi chờ khi cần đặt lại mật khẩu/MFA. Chủ tài khoản vẫn đăng nhập bình thường nên không nhận ra ngay.

**Điểm yếu:** hệ thống coi recovery email như dữ liệu hồ sơ ít nhạy cảm.

**Biện pháp:** reauth mạnh, xác minh địa chỉ mới, cảnh báo kênh cũ, phát hiện hành vi bất thường và kiểm soát thời điểm có hiệu lực theo rủi ro.

## 19. Ma trận kiểm thử trong môi trường được phép

Các ca kiểm thử dùng **tài khoản, thiết bị và dịch vụ lab được cấp quyền**, không cố sửa yếu tố của người khác.

| ID | Tình huống | Kết quả cần xác minh |
| --- | --- | --- |
| **T1** | Thêm authenticator từ session cũ không đạt recent-auth | Bị yêu cầu reauth hoặc từ chối |
| **T2** | Đạt reauth nhưng chưa chứng minh thiết bị mới | Credential mới vẫn pending, không đăng nhập được |
| **T3** | Chứng minh authenticator mới nhưng không có quyền thay tài khoản | Không tạo binding |
| **T4** | Reauth cho thêm A rồi thử dùng kết quả đó để xóa B | Không chấp nhận phê duyệt lệch action/target |
| **T5** | Đăng ký TOTP mới bằng mã sai/hết hạn | Không active; có giới hạn thử |
| **T6** | Đăng ký WebAuthn sai challenge hoặc RP/origin | Từ chối và không ghi credential |
| **T7** | Cố xóa yếu tố cuối cùng dưới mức chính sách | Chặn hoặc yêu cầu thay thế/recovery được duyệt |
| **T8** | Xóa một credential trong khi vẫn còn phương thức khác đủ mạnh | Chỉ đúng credential bị thu hồi; quyền khác không bị xóa nhầm |
| **T9** | Hai yêu cầu thay đổi MFA đồng thời | Không dùng chung reauth vô điều kiện, không ghi sai trạng thái |
| **T10** | Dùng lại request xác thực lại đã consumed/expired | Bị từ chối |
| **T11** | Thay số/email recovery không qua step-up | Không đổi điểm nhận |
| **T12** | Thay kênh recovery hợp lệ | Kênh mới được xác minh; thông báo kênh cũ phù hợp |
| **T13** | Người dùng mất toàn bộ yếu tố | Chỉ vào recovery được phê duyệt, có audit |
| **T14** | Helpdesk thiếu quyền cố đặt lại MFA quản trị | Không được cấp quyền reset |
| **T15** | Thu hồi passkey tại RP sau reauth | RP từ chối credential cũ, kể cả khi bản copy còn trên thiết bị |
| **T16** | Xóa passkey đồng bộ trên một thiết bị | Không mặc định RP hoặc bản sao khác đã thu hồi |
| **T17** | Nghi session bị chiếm, đã xóa authenticator lạ | Kiểm tra và thu hồi session/token liên quan |
| **T18** | Client gọi thẳng API quản lý MFA bỏ qua UI | API vẫn áp dụng quyền, reauth và binding |
| **T19** | Hủy giữa chừng sau reauth | Không ghi thay đổi nhạy cảm chưa hoàn tất |
| **T20** | Thử quyền trên cùng email ở hai tenant | Không thêm/xóa yếu tố chéo tenant |

### 19.1. Những bất biến cần giữ

- **Không đủ bằng chứng xác thực lại theo policy** → không thay yếu tố.
- **Không có quyền quản lý tài khoản/tenant** → không thêm, thay hoặc xóa.
- **Thiết bị mới chưa chứng minh hoạt động** → không đưa credential vào trạng thái active.
- **Reauth cho thao tác A** → không tự cho phép thao tác B.
- **Xóa yếu tố** → verifier thực sự từ chối credential đã thu hồi.
- **Không còn phương thức bắt buộc** → không tự hạ bảo đảm dưới chính sách.
- **Đường recovery** → không là lối bỏ qua thiếu xác minh và audit.
- **Đã xử lý credential** → vẫn đánh giá session/token riêng.

## 20. Checklist dành cho người thiết kế và vận hành

### Trước thay đổi

- [ ] Phân loại hành động: thêm, thay, xóa, đổi recovery hay đặt lại do mất yếu tố.
- [ ] Xác định tài khoản/tenant, quyền thao tác và **authenticator mục tiêu**.
- [ ] Đánh giá rủi ro, độ mạnh xác thực gần nhất và nhu cầu reauth/step-up.
- [ ] Không dùng yếu tố **đang nghi bị chiếm** làm bằng chứng duy nhất.
- [ ] Có đường recovery được quản lý nếu người dùng không thể dùng yếu tố cũ.

### Trong thay đổi

- [ ] Bằng chứng reauth gắn với account/action/target/request và hạn dùng.
- [ ] Verifier kiểm tra phía server; không tin cờ thành công do client khai.
- [ ] Phương thức mới được **thử và chứng minh** trước khi kích hoạt.
- [ ] Thao tác đồng thời, replay, CSRF và hủy giữa chừng được xử lý an toàn.
- [ ] Không xóa yếu tố cuối cùng hoặc hạ yêu cầu MFA một cách vô ý.

### Sau thay đổi

- [ ] Xác minh trạng thái credential mới/cũ thực sự đúng tại verifier.
- [ ] Cập nhật danh sách phương thức và cảnh báo chủ tài khoản.
- [ ] Đánh giá việc thu hồi session/trusted devices khi rủi ro yêu cầu.
- [ ] Ghi audit đủ điều tra nhưng không chứa seed, khóa, OTP hoặc token.
- [ ] Có hướng xử lý khi chủ tài khoản báo **“Không phải tôi”**.

## 21. Bài tập vận dụng

**Bài 1 — Phân tích thay đổi:** Với một tài khoản có hai khóa FIDO2, hãy thiết kế luồng xóa một khóa, gồm xác thực lại, lựa chọn đúng credential, kiểm tra còn khóa dự phòng và xác minh sau xóa.

**Bài 2 — Thay TOTP:** Người dùng còn điện thoại cũ và muốn chuyển sang máy mới. Xây quy trình thay seed, kiểm chứng mã trên máy mới, thu hồi seed cũ và đánh giá phiên đang hoạt động.

**Bài 3 — Recovery mất toàn bộ yếu tố:** Mô tả phương án cho tài khoản phổ thông và tài khoản quản trị; chỉ ra vì sao không thể dùng một yêu cầu email thiếu bảo vệ như phương pháp chung.

**Bài 4 — Ranh giới step-up:** Một lần reauth hợp lệ cho “Thêm passkey A” được thử tái sử dụng để “Đổi email recovery B”. Xác định các thuộc tính binding và trạng thái cần làm cho phép thử thất bại.

**Bài 5 — Điều kiện xóa cuối cùng:** Tài khoản phải có ít nhất một authenticator kháng phishing. Người dùng muốn xóa credential cuối. Hãy đề xuất thông báo UX, chính sách chặn/thay thế và đường recovery hợp lệ.

**Bài 6 — Kiểm thử đa tenant:** Một người có hai tài khoản cùng email ở hai tổ chức. Viết ca kiểm thử bảo đảm thao tác thêm khóa trong tổ chức X không ảnh hưởng credential thuộc tổ chức Y.

**Bài 7 — Hồ sơ sự cố:** Soạn bản ghi giả định khi có passkey lạ được thêm từ một session đã bị chiếm, gồm evidence, phạm vi credential, session/token, thu hồi, thông báo và các điều kiện đóng sự cố.

## 22. Câu hỏi tự kiểm tra

**Hỏi:** Người dùng đã đăng nhập bằng MFA rồi, tại sao vẫn phải xác thực lại khi thêm khóa mới?

**Đáp:** Phiên có thể đã cũ hoặc bị chiếm. Thêm khóa tạo quyền đăng nhập trong tương lai, nên cần bằng chứng xác thực đủ mạnh và đủ gần thời điểm thay đổi theo policy.

**Hỏi:** Đăng ký passkey mới hợp lệ có tự chứng minh người đăng ký là chủ tài khoản không?

**Đáp:** Không. Nó chứng minh việc tạo/kiểm soát credential mới theo giao thức; hệ thống vẫn phải xác minh **quyền được gắn** credential đó vào đúng tài khoản.

**Hỏi:** Có thể dùng một reauth cho tất cả thao tác quản lý yếu tố trong nhiều giờ không?

**Đáp:** Không nên mặc định. Cần áp dụng hạn dùng và **ràng buộc account/action/đối tượng** theo mức rủi ro, ngăn dùng phê duyệt thao tác A cho thao tác B.

**Hỏi:** Khi mất khóa cũ, yêu cầu reauth bằng chính khóa đó có hợp lý không?

**Đáp:** Không. Phải có authenticator dự phòng hoặc quy trình recovery độc lập, có xác minh người yêu cầu và kiểm toán phù hợp.

**Hỏi:** Vì sao chỉ đổi mật khẩu không đủ khi một passkey lạ đã được đăng ký?

**Đáp:** Credential WebAuthn có thể tiếp tục đăng nhập theo public key đã được RP chấp nhận. Cần **thu hồi credential lạ**, xử lý phiên và điều tra đường đăng ký trái phép.

**Hỏi:** Xóa passkey khỏi điện thoại có đồng nghĩa dịch vụ không chấp nhận nó nữa không?

**Đáp:** Không mặc định. Xóa bản lưu trên một thiết bị khác với **thu hồi credential tại RP**; với passkey đồng bộ còn có thể tồn tại bản sử dụng ở thiết bị khác.

**Hỏi:** Đổi email khôi phục có cần được bảo vệ gần như đổi yếu tố đăng nhập không?

**Đáp:** Có thể cần mức bảo vệ tương đương tùy rủi ro, vì email đó có thể được dùng để **cấp lại yếu tố hoặc reset quyền truy cập**. Cần reauth, xác minh email mới và cảnh báo kênh cũ phù hợp.

**Hỏi:** Thu hồi credential có chắc các phiên cũ đã hết hạn không?

**Đáp:** Không. Credential và phiên có vòng đời riêng. Khi có sự cố hoặc thay đổi rủi ro cao, cần đánh giá và thu hồi session/token theo chính sách.

**Hỏi:** Giao diện đã hỏi lại mật khẩu rồi thì xóa khóa FIDO2 cuối cùng của quản trị viên có an toàn không?

**Đáp:** Không nếu việc xóa làm tài khoản **không còn đáp ứng chính sách xác thực bắt buộc**. Cần authenticator thay thế đủ mạnh hoặc recovery/phê duyệt đặc biệt có kiểm soát.

## 23. Tổng kết

Thêm, thay và xóa phương tiện nhạy cảm phải được bảo vệ như **hành động thay đổi quyền truy cập tương lai**. Một quy trình đầy đủ gồm:

1. **Xác định đúng hành động và đối tượng**: tài khoản/tenant, loại thay đổi, credential hoặc kênh recovery.
2. **Xác thực lại/step-up theo rủi ro**: căn cứ vào phương thức, thời điểm xác thực gần nhất và trạng thái phiên.
3. **Bảo vệ binding**: phê duyệt dành cho đúng request/action/target, còn hiệu lực, không bị dùng lại.
4. **Kiểm chứng phương thức mới** trước khi kích hoạt; không thu hồi bừa phương thức cũ khi chưa có đường tiếp tục hợp lệ.
5. **Không hạ bảo đảm ngoài policy** khi xóa yếu tố cuối hoặc khôi phục tài khoản.
6. **Kiểm tra kết quả cuối**, quản lý session/token, gửi cảnh báo và lưu bằng chứng không chứa bí mật.

**Ghi nhớ:** **Một phiên đã đăng nhập không phải giấy phép vĩnh viễn để thay MFA.** Xác thực lại chứng minh quyền của người đang yêu cầu; kiểm chứng authenticator mới chứng minh phương thức mới hoạt động; còn xác nhận hành động và binding giúp ngăn việc thêm/xóa nhầm hoặc bị lợi dụng. Khi yếu tố cũ đã mất, sử dụng **recovery được quản lý**, không âm thầm bỏ xác minh. Chỉ coi thay đổi hoàn tất khi **trạng thái credential, chính sách xác thực, phiên và audit** đều được xử lý phù hợp.
