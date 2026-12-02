# Thông báo lỗi và hỗ trợ người dùng mà không làm lộ thông tin nhạy cảm

Người dùng nhập mã xác thực một lần (OTP) nhưng màn hình chỉ hiện “Lỗi 401”. Họ không biết mã sai, hết hạn hay mạng bị gián đoạn, nên tiếp tục bấm gửi lại và gọi bộ phận hỗ trợ. Ở một hệ thống khác, màn hình lại báo quá chi tiết: “Tài khoản này có số điện thoại 09… và dùng ứng dụng xác thực trên iPhone”, ngay cả khi người hỏi chưa chứng minh mình là chủ tài khoản. Trải nghiệm thứ nhất gây bế tắc; trải nghiệm thứ hai tiết lộ dữ liệu có thể giúp kẻ tấn công nhắm mục tiêu.

**Thiết kế thông báo lỗi MFA tốt phải đồng thời hữu ích, dễ tiếp cận và không làm lộ bí mật hay trạng thái tài khoản cho sai người.** Hệ thống nên giải thích bước tiếp theo bằng ngôn ngữ rõ ràng, nhưng chỉ tiết lộ thông tin tương xứng với mức độ đã xác minh của người đang tương tác.

Bài thuộc chương **Trải nghiệm và khả năng tiếp cận**, mô-đun `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là an toàn thông tin nói chung, **không phụ thuộc ngôn ngữ lập trình, framework hay nhà cung cấp MFA**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại thông tin nhạy cảm có thể vô tình bị lộ qua lỗi đăng nhập, khôi phục, thông báo gửi mã và trao đổi với bộ phận hỗ trợ.
2. Viết thông báo **có ích nhưng không xác nhận sự tồn tại tài khoản, yếu tố MFA hoặc kênh khôi phục** cho người chưa có đủ quyền biết.
3. Giải thích đúng cách xử lý mã OTP sai/hết hạn, push không đến, passkey không khả dụng, thiết bị bị mất và giới hạn số lần thử.
4. Thiết kế thông báo dễ tiếp cận cho người dùng trình đọc màn hình, bàn phím, thiết bị hỗ trợ và người cần thêm thời gian.
5. Tổ chức helpdesk **xác minh quyền yêu cầu thay yếu tố**, không hỏi người dùng tiết lộ OTP, seed, QR, recovery code hay mật khẩu.
6. Tạo mã tham chiếu hỗ trợ, log và ticket đủ để điều tra lỗi nhưng không trở thành kho chứa bí mật.
7. Kiểm thử cả khả năng hoàn thành công việc của người dùng hợp lệ lẫn nguy cơ lộ thông tin và lạm dụng quy trình hỗ trợ.

## 2. Ba điều cần cân bằng

| Mục tiêu | Hệ thống cần làm | Lỗi thường gặp |
| --- | --- | --- |
| **Hữu ích** | Nói được chuyện gì không hoàn tất và bước an toàn tiếp theo | Chỉ hiện “Lỗi” hoặc mã nội bộ không giải thích |
| **Bảo mật và riêng tư** | Giới hạn chi tiết theo quyền đã xác minh; bảo vệ bí mật trong giao diện, email, log, ticket | Hiển thị “email này chưa đăng ký” hoặc địa chỉ khôi phục đầy đủ |
| **Khả năng tiếp cận** | Có thông báo bằng chữ, trình đọc màn hình nhận biết, thao tác bàn phím, đủ thời gian và phương thức thay thế | Chỉ đổi màu đỏ; bộ đếm ngắn; không thể dán mã OTP |

Không nên chọn cực đoan “mọi lỗi đều nói đúng một câu mơ hồ” hay “mọi lỗi đều nói chi tiết kỹ thuật”. **Độ chi tiết phải phụ thuộc trạng thái xác minh và loại thông tin**, còn bước hướng dẫn cần rõ trong cả hai trường hợp.

Ví dụ, một người chưa đăng nhập không nên biết liệu một email có được đăng ký hay không; nhưng người đang ở màn hình nhập mã của chính một yêu cầu hợp lệ vẫn cần biết **có thể thử lại, xin mã mới, dùng phương thức khác hoặc liên hệ hỗ trợ bằng cách nào**.

## 3. Những thông tin có thể bị lộ qua thông báo

Không chỉ mật khẩu hay OTP mới là dữ liệu nhạy cảm.

| Thông tin | Ví dụ rủi ro | Cách hạn chế |
| --- | --- | --- |
| **Sự tồn tại tài khoản** | “Không tìm thấy tài khoản của email X”, khác với “Sai mật khẩu” | Dùng thông báo trung lập trong luồng công khai |
| **Tình trạng bảo mật tài khoản** | “Tài khoản này chưa bật MFA” cho người lạ | Chỉ hiện chi tiết khi đã có quyền phù hợp |
| **Phương thức đã đăng ký** | “Người dùng A đang dùng SMS, không dùng FIDO2” | Không liệt kê factor trước khi xác minh đủ điều kiện |
| **Kênh liên hệ/khôi phục** | Số điện thoại đầy đủ, email cá nhân thứ hai | Chỉ hiển thị thông tin che bớt khi phù hợp; ưu tiên cho người đã xác minh |
| **OTP, recovery code, seed, QR đăng ký** | Ghi mã vào log, ảnh chụp hỗ trợ hoặc ticket | Không hiện lại/ghi nhận bí mật thô ở nơi không cần |
| **Trạng thái challenge** | Tiết lộ mã có đúng nhưng đã dùng hay còn bao nhiêu bước đếm | Chỉ trả chi tiết tối thiểu cần thiết, kiểm tra chống replay phía máy chủ |
| **Dữ liệu hạ tầng** | Stack trace, đường dẫn nội bộ, tên host, secret reference | Dùng mã lỗi công khai; giữ chẩn đoán kỹ thuật trong log bảo vệ |
| **Phiên và token** | URL có access token, session cookie, callback chứa bí mật | Không đưa vào lỗi, analytics, ticket hoặc ảnh chụp |
| **Dữ liệu cá nhân và thiết bị** | Vị trí chính xác, danh sách thiết bị, IP và serial number | Giới hạn theo mục đích hỗ trợ và quyền xem |

Ngay cả tên màn hình hoặc mã lỗi cũng có thể tạo kênh tiết lộ nếu chỉ người dùng có tài khoản mới nhận được một trạng thái đặc biệt. Cần xét **toàn bộ phản hồi**, không chỉ dòng chữ hiển thị.

## 4. Mức độ được phép tiết lộ phụ thuộc trạng thái xác minh

Một nguyên tắc thực hành là chia luồng thành ba mức:

| Trạng thái người yêu cầu | Điều có thể hướng dẫn | Điều không được mặc định tiết lộ |
| --- | --- | --- |
| **Chưa xác minh tài khoản**: nhập email, quên mật khẩu, yêu cầu gửi mã | Thông báo yêu cầu đã được tiếp nhận; bước tiếp theo và cách báo lỗi | Tài khoản có tồn tại không, dùng phương thức nào, email/điện thoại đầy đủ, có bị khóa hay không |
| **Đã vượt một bước nhưng chưa hoàn thành MFA**: phiên đăng nhập đang chờ | Trạng thái tác vụ hiện tại như “không xác minh được mã”, cách thử lại hoặc chọn đường khác theo chính sách | Tự động coi người đó là chủ sở hữu đủ quyền xem mọi yếu tố hoặc thay MFA; thông tin nhạy cảm ngoài nhu cầu |
| **Đã xác thực đủ mức cho hành động** | Hiển thị phương thức đã đăng ký, trạng thái thiết bị và lỗi cụ thể cần để quản lý tài khoản | Raw seed, private key, recovery codes sau khi đã phát, dữ liệu tài khoản khác |

**Nhập đúng mật khẩu chưa chắc cho quyền xem mọi cấu hình MFA.** Mật khẩu có thể bị lộ; phiên mới hoàn tất bước đầu vẫn là phiên **chưa đủ mức bảo đảm**. Khi thay yếu tố hoặc xem dữ liệu nhạy cảm, dịch vụ có thể yêu cầu xác thực lại bằng phương thức đủ mạnh và đủ mới.

```mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B{"Đã xác minh tới mức nào?"}
    B -->|Chưa xác minh| C["Thông báo trung lập + bước tiếp theo"]
    B -->|Đang chờ MFA| D["Hướng dẫn cho challenge hiện tại, không lộ cấu hình nhạy cảm"]
    B -->|Đủ quyền và mức xác thực| E["Chi tiết cần thiết cho tác vụ tài khoản"]
    C --> F["Khôi phục/hỗ trợ qua kênh chính thức"]
    D --> G["Thử lại, gửi mã, đổi phương thức hoặc khôi phục"]
    E --> H["Quản lý yếu tố và chẩn đoán có phân quyền"]
```

**Mức tiết lộ phải được kiểm soát ở backend**, không chỉ dựa vào giao diện ẩn dòng chữ. Nếu API trả toàn bộ số điện thoại và JavaScript chỉ che vài ký tự, dữ liệu vẫn đã được tiết lộ cho client.

## 5. Chống dò sự tồn tại tài khoản (*account enumeration*)

### 5.1. Một lỗi có thể tiết lộ điều gì?

Xét hai phản hồi trong luồng “Quên quyền truy cập”:

```text
Email đã đăng ký:   "Đã gửi mã đến tài khoản của bạn."
Email chưa đăng ký: "Không tìm thấy email này."
```

Người lạ có thể thử một danh sách email để xác định ai sử dụng dịch vụ. Thông tin này có thể hỗ trợ phishing có mục tiêu, credential stuffing hoặc tấn công người dùng cụ thể.

Thông báo trung lập hơn:

> “Nếu thông tin phù hợp với một tài khoản đủ điều kiện, chúng tôi sẽ gửi hướng dẫn qua kênh đã đăng ký. Hãy kiểm tra kênh liên hệ của bạn hoặc xem các lựa chọn hỗ trợ.”

Phản hồi này **không nói đã gửi mã thành công cho một tài khoản cụ thể**. Luồng xử lý nội bộ vẫn phải kiểm tra điều kiện, giới hạn thử và gửi thông báo thật sự khi phù hợp.

### 5.2. Không chỉ văn bản mới làm lộ

| Kênh tín hiệu | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| **Nội dung** | “Tài khoản tồn tại”, “Chưa bật MFA” | Thông báo trung lập trước khi được xác minh |
| **HTTP status/API error code** | Tài khoản tồn tại trả `200`, không tồn tại trả `404` | Chuẩn hóa hành vi công khai khi phù hợp; kiểm tra API thay vì chỉ UI |
| **Độ trễ** | Có tài khoản thì chờ gửi email 800 ms, không có thì trả ngay | Thiết kế xử lý và phản hồi tránh phân biệt rõ rệt qua thời gian |
| **Chuyển màn hình** | Tài khoản có MFA luôn chuyển trang chọn SMS, còn tài khoản khác dừng ngay | Không tiết lộ cấu hình yếu tố khi chưa được phép |
| **Khả năng gửi lại** | Chỉ email có tài khoản mới hiện nút resend | Duy trì UX trung lập và chặn lạm dụng phía server |
| **Giới hạn thử hoặc thông báo khóa** | Chỉ người có tài khoản nhận “Tài khoản đã bị khóa” | Không cung cấp oracle trạng thái account cho người lạ |
| **Phản hồi tích hợp** | SDK hoặc mobile API trả field `mfa_methods` cho người chưa đăng nhập | Áp chính sách bảo mật cho mọi client và giao thức |

Không cần làm tất cả đường xử lý **luôn có thời gian phản hồi tuyệt đối bằng nhau**; điều đó khó bảo đảm trong mạng thật. Mục tiêu là không tạo khác biệt có thể khai thác một cách đáng tin, kết hợp **giới hạn tần suất, chống lạm dụng và giám sát**.

### 5.3. Tránh “trung lập” tới mức gây bế tắc

Thông báo “Nếu tài khoản tồn tại…” nên kèm hướng dẫn hữu ích:

- Kiểm tra các kênh liên hệ **mà người dùng đã có quyền truy cập**, không cung cấp địa chỉ mới do người lạ chọn.
- Kiểm tra thư rác khi thích hợp, chờ khoảng thời gian theo hướng dẫn rồi yêu cầu lại.
- Cho phép quay lại, thử phương thức khác **nếu đã được phép**, hoặc bắt đầu quy trình khôi phục chính thức.
- Có kênh hỗ trợ có thể tiếp cận được, không buộc tiết lộ mã OTP hoặc ảnh QR.

Khả năng sử dụng **không đòi tiết lộ** tài khoản có tồn tại hay không.

## 6. Mẫu thông báo theo tình huống MFA

Các mẫu dưới đây là **gợi ý nội dung**, không phải quy tắc rằng mọi hệ thống phải dùng cùng một chuỗi. Cần điều chỉnh dựa trên mức đã xác minh và trạng thái challenge thật sự; không tuyên bố đã gửi thành công khi chưa biết kết quả.

| Tình huống | Mẫu hướng dẫn cho người dùng | Điều nên tránh |
| --- | --- | --- |
| Mã OTP không được chấp nhận | “Không thể xác minh mã. Kiểm tra mã và thử lại, hoặc chọn cách xác thực khác nếu có.” | “Mã của bạn là 123456”, “Bộ đếm HOTP hiện tại là 8142” |
| Mã được biết là hết hạn trong yêu cầu đang chờ hợp lệ | “Mã này không còn hiệu lực. Yêu cầu mã mới để tiếp tục.” | Cho biết một mã của tài khoản khác đã từng đúng |
| Mã đã được sử dụng | “Không thể sử dụng mã này. Hãy lấy mã mới và thử lại.” | Tiết lộ thời điểm hoặc phiên đã sử dụng mã cho người chưa được xác minh |
| Gửi lại OTP | “Đã tiếp nhận yêu cầu. Nếu đủ điều kiện, hướng dẫn mới sẽ được gửi qua kênh đã đăng ký.” | Công khai email hoặc số điện thoại đầy đủ |
| Quá nhiều lần thử | “Hiện chưa thể xác minh. Hãy thử lại sau hoặc chọn phương án hỗ trợ phù hợp.” | Công khai ngưỡng chặn chi tiết giúp tự động hóa đoán mã |
| Push chưa tới | “Chưa nhận được xác nhận. Kiểm tra kết nối và thông báo trên thiết bị bạn quản lý; chỉ chấp thuận yêu cầu do chính bạn bắt đầu.” | “Cứ bấm Chấp nhận trên mọi thông báo xuất hiện” |
| Push bị từ chối hoặc hết hạn | “Yêu cầu xác thực chưa hoàn tất. Bạn có thể bắt đầu lại khi sẵn sàng.” | Cố tạo phiên từ phê duyệt đến muộn |
| Passkey không khả dụng trên thiết bị này | “Không tìm thấy cách sử dụng passkey phù hợp tại đây. Thử thiết bị hoặc phương thức đã đăng ký khác.” | “Bạn chưa từng đăng ký passkey” khi chưa đủ quyền biết |
| Người dùng hủy lời nhắc WebAuthn | “Bạn đã đóng bước xác thực. Chọn Thử lại nếu muốn tiếp tục.” | Gán mặc định là “lỗi vân tay” hay “thiết bị bị xâm phạm” |
| Không thể kết nối dịch vụ xác thực | “Hiện chưa thể hoàn tất xác thực do sự cố kết nối. Hãy thử lại khi kết nối ổn định.” | Hiện hostname nội bộ, stack trace, đường dẫn secret |
| Mất thiết bị xác thực | “Không còn thiết bị của bạn? Sử dụng phương thức dự phòng đã đăng ký hoặc bắt đầu quy trình khôi phục.” | “Gửi seed/ảnh QR cho hỗ trợ để mở khóa” |
| Quy trình khôi phục chưa đạt | “Chúng tôi chưa thể xác nhận yêu cầu khôi phục. Xem các bước hỗ trợ tiếp theo.” | Tiết lộ dữ liệu dùng để so khớp hoặc cách vượt kiểm tra |

Nếu lỗi thực chất là **dịch vụ ngừng hoạt động**, đừng bảo người dùng nhập lại mã nhiều lần như thể họ đã làm sai. Khi có thể xác định lỗi hạ tầng, hãy cho biết đây là sự cố xử lý và hướng dẫn an toàn, không tiết lộ chi tiết kiến trúc.

### Cấu trúc một thông báo tốt

Một mẫu ngắn thường có ba phần:

```text
1. Điều người dùng cần biết: "Chưa thể hoàn tất xác thực."
2. Hành động tiếp theo: "Thử mã mới hoặc dùng cách đã đăng ký khác."
3. Đường hỗ trợ: "Nếu vẫn gặp lỗi, liên hệ hỗ trợ và cung cấp mã tham chiếu."
```

Không đổ lỗi cho người dùng khi nguyên nhân chưa được xác định, cũng không khẳng định tài khoản bị tấn công chỉ vì một lượt xác minh thất bại.

## 7. Thông báo phải phản ánh đúng cơ chế OTP, push và passkey

### 7.1. OTP: lỗi sai, hết hạn, gửi lại và dùng một lần

TOTP được tạo từ seed và thời gian; HOTP từ seed và bộ đếm; mã gửi qua email/SMS có thể do dịch vụ phát cho một yêu cầu cụ thể. Vì cơ chế khác nhau, **không nên dùng lời khuyên sai loại**:

- Với **TOTP**, có thể hướng dẫn kiểm tra ngày giờ thiết bị nếu đã xác định đây là phương thức theo thời gian; không yêu cầu người dùng đọc seed hoặc chụp QR.
- Với **HOTP**, bấm sinh mã nhiều lần có thể làm lệch bộ đếm; nếu cần đồng bộ lại, dùng quy trình chính thức có kiểm soát, không đòi người dùng gửi hai mã qua chat hỗ trợ.
- Với **mã gửi qua SMS/email**, giải thích mã có hiệu lực giới hạn và việc yêu cầu lại có thể làm mã cũ không sử dụng được tùy chính sách.
- Với **mọi OTP**, hệ thống phải giới hạn thử và chống replay ở verifier; thông báo đẹp không thay thế kiểm soát bảo mật.

**Một mã OTP có thể bị phishing theo thời gian thực.** Vì thế giao diện và nhân viên hỗ trợ cần nhắc: chỉ nhập mã vào giao diện chính thức do người dùng tự mở; không đọc mã cho người gọi, kể cả người đó xưng là nhân viên bảo mật.

### 7.2. Push: tránh tạo thói quen bấm chấp thuận vô điều kiện

Thông báo “Có yêu cầu đăng nhập, hãy Approve” quá chung chung có thể khuyến khích **MFA fatigue**: người dùng bị gửi nhiều yêu cầu rồi bấm chấp thuận để chúng biến mất.

Giao diện nên:

- Hiển thị dịch vụ hoặc bối cảnh phù hợp mà hệ thống có thể xác minh.
- Cho người dùng lựa chọn **Từ chối/Không phải tôi**, bên cạnh chấp thuận.
- Dùng number matching hoặc phương thức tương quan khác khi sản phẩm hỗ trợ, để người dùng đối chiếu với yêu cầu **do chính họ khởi tạo**.
- Không yêu cầu người dùng chấp thuận qua điện thoại hỗ trợ hoặc vì ai đó nói “đây là kiểm tra hệ thống”.
- Thông báo hết hạn hoặc hủy rõ ràng; một phê duyệt trễ không được làm sống lại yêu cầu cũ.

**Number matching hỗ trợ giảm duyệt nhầm**, nhưng không tự biến push thành một phương thức chống phishing tương đương FIDO2.

### 7.3. WebAuthn/passkey: đừng đoán nguyên nhân sinh trắc

Một yêu cầu passkey có thể thất bại vì người dùng hủy, trình xác thực không khả dụng, chưa có credential phù hợp, khóa bị thu hồi, ràng buộc RP ID/origin không khớp hoặc backend không xác minh được phản hồi.

Giao diện **không nên mặc định mọi lỗi là “vân tay sai”**. Trong WebAuthn thông thường, dịch vụ không cần nhận mẫu sinh trắc của người dùng; phần xác minh người dùng có thể diễn ra bằng PIN, sinh trắc hoặc cơ chế khác ở trình xác thực.

Thông báo tốt:

> “Không thể hoàn tất bằng passkey trên thiết bị này. Hãy thử lại hoặc chọn phương thức đã đăng ký khác.”

Sau khi người dùng được xác minh đủ quyền, ứng dụng có thể cung cấp hướng dẫn chi tiết hơn như **kết nối khóa bảo mật**, **mở khóa thiết bị**, hoặc **kiểm tra thiết bị khác chứa passkey**. Tuy nhiên, thông tin chẩn đoán từ trình duyệt không nên bị xem là bằng chứng chắc chắn rằng người dùng không có passkey.

## 8. Khả năng tiếp cận là yêu cầu bảo mật, không phải trang trí

Một quy trình MFA không dùng được với trình đọc màn hình, bàn phím hoặc người cần thêm thời gian sẽ buộc người dùng tìm cách né xác thực, chia sẻ tài khoản hay nhờ người khác đọc mã. **Giải pháp thay thế phải đủ bảo đảm và có thể sử dụng thực tế**.

### 8.1. Thông báo lỗi và công nghệ hỗ trợ

| Nhu cầu | Thiết kế nên có |
| --- | --- |
| Dùng bàn phím | Di chuyển tới trường lỗi, nút thử lại, quay lại và đổi phương thức không cần chuột |
| Dùng trình đọc màn hình | Lỗi có nhãn, mô tả và được thông báo khi xuất hiện; liên kết tới trường liên quan |
| Phân biệt màu | Lỗi có biểu tượng hoặc chữ rõ; **không chỉ dùng màu đỏ** |
| Người có thị lực kém | Nội dung đọc được khi phóng to, không mất nút/hướng dẫn vì bố cục |
| Người cần thêm thời gian | Cảnh báo trước khi hết hạn nếu có thể; cung cấp cách yêu cầu mã mới hoặc tiếp tục phù hợp |
| Người không thể dùng sinh trắc | Phương thức xác minh cục bộ khác đủ bảo đảm, ví dụ PIN/passkey hoặc khóa phù hợp |
| Người khó sử dụng điện thoại | Khóa bảo mật hoặc phương thức dự phòng đã được đánh giá, không bắt buộc SMS ở mọi trường hợp |
| Người dùng đa ngôn ngữ | Thuật ngữ nhất quán, hướng dẫn ngắn, dịch rõ “mã”, “yêu cầu”, “thiết bị”, “khôi phục” |

Ví dụ, khi người dùng nhập mã sai, hệ thống có thể **thông báo lỗi bằng vùng trạng thái hỗ trợ trình đọc màn hình** và giữ nội dung mã nhập nếu không làm tăng rủi ro theo thiết kế. Tránh làm mất focus hoặc tự chuyển trang khiến người dùng không biết chuyện gì đã xảy ra.

### 8.2. Bước nhập OTP

- Cho phép **dán mã** và dùng cơ chế tự điền mã một lần của nền tảng khi phù hợp; cấm dán không tự tạo bảo mật đáng kể.
- Gắn nhãn trường nhập rõ ràng, ví dụ “Mã xác thực gồm 6 chữ số”; tránh nhiều ô rời gây khó cho trình đọc màn hình nếu không được triển khai tốt.
- Thông báo giới hạn thời gian mà không gây áp lực; **không đọc to bộ đếm mỗi giây** qua trình đọc màn hình.
- Khi mã hết hạn, có cách yêu cầu mã mới, quay lại hoặc đổi phương thức thay vì đưa người dùng vào vòng lặp.
- Hỗ trợ lỗi nhập và kết nối chậm; phía server vẫn phải kiểm tra thời hạn, số lần thử và chống replay.

Ví dụ nhãn và thông báo ở mức nội dung:

```text
Trường nhập: "Mã xác thực"
Mô tả:      "Nhập mã trong ứng dụng xác thực của bạn."
Lỗi:        "Chưa xác minh được mã. Bạn có thể thử lại."
Hành động:  "Thử lại" | "Chọn cách khác" | "Cần trợ giúp?"
```

Không bao giờ dùng mẫu ví dụ để yêu cầu người dùng dán mã thật vào ticket hỗ trợ.

### 8.3. Bảo mật và thời hạn không phải đối lập tuyệt đối

Mã TOTP hoặc yêu cầu push có thời hạn theo giao thức và chính sách. Trợ năng **không có nghĩa bỏ kiểm tra hết hạn hay cho thử vô hạn**. Có thể cải thiện bằng:

- Phát challenge mới khi hết hạn và giữ ngữ cảnh điều hướng an toàn.
- Cho người dùng bắt đầu xác minh khi sẵn sàng thay vì đếm thời gian từ quá sớm.
- Có phương thức thay thế đã đăng ký và đường recovery được bảo vệ.
- Giảm yêu cầu nhập tay bằng passkey/FIDO2 khi phù hợp và được người dùng chấp nhận.

Tài liệu [WCAG của W3C](https://www.w3.org/TR/WCAG22/) cung cấp các tiêu chí liên quan đến lỗi nhập liệu, điều khiển bàn phím, thời gian và xác thực tiếp cận được; cần kiểm tra **theo tiêu chí và phiên bản được áp dụng**, không tuyên bố đạt WCAG chỉ vì có một dòng `aria-live`.

## 9. Bộ phận hỗ trợ: giúp người dùng mà không biến thành đường vượt MFA

Một trang lỗi thường kết thúc bằng nút **“Liên hệ hỗ trợ”**. Đường này phải được thiết kế an toàn như một phần của vòng đời xác thực. Kẻ tấn công có thể giả làm người dùng đang gặp khó khăn hoặc giả làm nhân viên hỗ trợ để lấy thông tin.

### 9.1. Những thứ nhân viên hỗ trợ không nên yêu cầu

| Không yêu cầu người dùng gửi | Vì sao? |
| --- | --- |
| Mật khẩu hoặc câu trả lời bí mật đầy đủ | Có thể cho phép chiếm quyền đăng nhập |
| Mã OTP còn hiệu lực | Có thể bị chuyển tiếp để hoàn tất yêu cầu xác thực |
| Recovery code | Có thể mở đường khôi phục hoặc đăng nhập ngoài ý muốn |
| Seed TOTP/HOTP hoặc mã QR cấp phát | Cho phép tạo mã OTP trong tương lai |
| Cookie phiên, access/refresh token | Có thể giúp sử dụng phiên đã xác thực |
| Khóa riêng của passkey/FIDO2 | Là vật liệu mật mã cốt lõi không nên tiết lộ |
| Ảnh màn hình chứa mã/QR/đường dẫn token | Dễ bị lưu trong ticket, email và hệ thống hỗ trợ |
| Phê duyệt push “để hỗ trợ kiểm tra” | Có thể xác nhận một lần đăng nhập do kẻ khác khởi tạo |

Nhân viên hỗ trợ có thể yêu cầu **mã tham chiếu sự kiện không phải bí mật**, thời điểm gần đúng, loại phương thức ở mức khái quát và thông báo lỗi đã được làm sạch.

**Nếu quy trình resync hoặc khôi phục hợp lệ cần người dùng nhập mã, họ chỉ nhập vào luồng chính thức có bảo vệ của dịch vụ**, không đọc mã cho người hỗ trợ qua điện thoại/chat.

### 9.2. Runbook xử lý yêu cầu “Tôi không đăng nhập được”

```mermaid
flowchart TD
    A["Người dùng báo không đăng nhập được"] --> B["Tiếp nhận qua kênh hỗ trợ chính thức"]
    B --> C["Thu thập mã tham chiếu, thời điểm, loại lỗi; không xin bí mật"]
    C --> D{"Chỉ cần hướng dẫn kỹ thuật chung?"}
    D -->|Có| E["Hướng dẫn thử lại, kết nối, đồng hồ, phương thức khác"]
    D -->|Không, cần xem/sửa tài khoản| F["Xác minh quyền yêu cầu theo chính sách"]
    F --> G{"Đủ bảo đảm cho thao tác?"}
    G -->|Không| H["Không tiết lộ cấu hình; chuyển recovery/kiểm tra nâng mức"]
    G -->|Có| I["Chỉ xem/sửa đúng phạm vi, phê duyệt khi cần"]
    I --> J["Thông báo qua kênh đáng tin, lưu audit và hậu kiểm"]
    E --> J
```

Một runbook hữu ích:

1. **Tiếp nhận không lấy bí mật:** hỏi mã tham chiếu, thời điểm lỗi, mô tả hiện tượng, loại thiết bị/phương thức mà người dùng tự chọn chia sẻ.
2. **Phân loại sự cố:** mã sai/hết hạn, push không đến, trình xác thực không khả dụng, lỗi mạng/dịch vụ, mất thiết bị, hay nghi bị tấn công.
3. **Hướng dẫn chung trước:** đưa bước không làm thay đổi bảo mật tài khoản, ví dụ kiểm tra kết nối, khởi tạo lại challenge hoặc thử trình xác thực dự phòng.
4. **Trước khi xem chi tiết hoặc thay đổi yếu tố, xác minh quyền người yêu cầu** bằng quy trình tương xứng với rủi ro; không chỉ dựa vào thông tin cá nhân dễ tìm.
5. **Nếu recovery là cần thiết**, chỉ dùng luồng khôi phục được duyệt và bảo vệ khỏi social engineering; có thể cần phê duyệt độc lập hoặc quyền phục hồi giới hạn.
6. **Không tự tắt MFA** để “mở tạm” nếu chính sách không cho phép; nếu có ngoại lệ, cần scope, thời hạn, người duyệt, audit và thu hồi.
7. **Thông báo thay đổi** qua kênh đã xác lập, không chỉ qua kênh vừa được yêu cầu thay đổi.
8. **Đóng ticket đúng cách:** lưu kết quả và sự kiện, tránh log OTP/token, kiểm tra các phiên hoặc credential liên quan khi có dấu hiệu chiếm tài khoản.

### 9.3. Xác minh chủ tài khoản không chỉ là hỏi ngày sinh

Thông tin như tên, ngày sinh, tên người quản lý hoặc địa chỉ email có thể đã công khai hoặc bị lộ. Các câu hỏi đó **không tự tạo mức bảo đảm tương đương trình xác thực đã đăng ký**.

Biện pháp có thể gồm một phương thức dự phòng đã đăng ký, kênh liên hệ được thiết lập trước, quy trình trực tiếp theo tổ chức hoặc phê duyệt nhiều bước tùy rủi ro. Nếu kênh email đang nghi bị chiếm, **đừng chỉ gửi mã reset vào chính email đó rồi coi vấn đề đã được giải quyết**.

Người được phép hỗ trợ nên thấy **kết quả xác minh và quyền hạn thao tác**, không nhất thiết thấy mọi dữ liệu bí mật của tài khoản.

## 10. Hỗ trợ người dùng bị mất hoặc không thể dùng yếu tố MFA

Lúc này người dùng có thể rất cần trợ giúp, nhưng sự gấp gáp cũng là điều kẻ tấn công thường lợi dụng.

| Tình huống | Hướng dẫn an toàn |
| --- | --- |
| Điện thoại hết pin, mất sóng | Thử khóa bảo mật/passkey hoặc phương thức đã đăng ký khác nếu có |
| Mất khóa vật lý hoặc điện thoại | Báo mất, thu hồi yếu tố không còn kiểm soát; xem xét các phiên trên thiết bị |
| Ứng dụng OTP bị xóa | Không yêu cầu seed từ người dùng; dùng recovery và đăng ký seed mới khi được xác minh |
| Không thể dùng sinh trắc | Dùng lựa chọn xác minh cục bộ khác nếu trình xác thực/chính sách hỗ trợ |
| Người dùng không dùng được SMS | Cung cấp phương thức thay thế đủ bảo đảm, không buộc phụ thuộc một số điện thoại |
| Không còn phương thức dự phòng | Chuyển sang account recovery với xác minh quyền theo mức rủi ro |
| Yêu cầu tắt MFA để giải quyết nhanh | Không mặc định; đánh giá giải pháp dự phòng hoặc ngoại lệ được phê duyệt |

**Recovery và bảo vệ tài khoản là một luồng riêng**, không được cho phép chỉ nhờ người hỗ trợ tin rằng câu chuyện nghe có vẻ hợp lý. Khi phát hành yếu tố mới, phải đánh giá việc thu hồi yếu tố cũ, thông báo bảo mật và phiên đang tồn tại.

## 11. Mã tham chiếu hỗ trợ và chẩn đoán kỹ thuật

Người dùng không cần xem stack trace để bộ phận kỹ thuật tìm được lỗi. Thay vào đó, ứng dụng có thể cung cấp một **mã tham chiếu công khai** gắn với sự kiện máy chủ.

Ví dụ phản hồi minh họa:

```json
{
  "error": "verification_not_completed",
  "message": "Chưa thể hoàn tất xác thực. Hãy thử lại hoặc chọn cách đã đăng ký khác.",
  "support_reference": "SUP-EXAMPLE-7K2P"
}
```

`SUP-EXAMPLE-7K2P` chỉ là **chuỗi ví dụ**, không phải mã sinh an toàn. Mã thực phải đủ khó đoán hoặc không thể dùng để suy ra tài khoản/thời gian/người dùng; nên có cơ chế hạn chế tra cứu và thời hạn lưu phù hợp.

### Phân tầng dữ liệu

| Nơi xuất hiện | Dữ liệu nên chứa | Dữ liệu không nên chứa |
| --- | --- | --- |
| **Màn hình công khai** | Thông báo trung lập, thao tác tiếp theo, mã hỗ trợ an toàn | Sự tồn tại account, số điện thoại đầy đủ, seed/OTP, stack trace |
| **Màn hình đã xác thực đủ quyền** | Trạng thái yếu tố cần quản lý, hướng dẫn cụ thể, sự kiện thay đổi | Raw secret, token hoặc dữ liệu tài khoản khác |
| **Ticket hỗ trợ** | Mã tham chiếu, thời điểm gần đúng, loại lỗi, hành động hỗ trợ, xác minh đã hoàn thành | Mật khẩu, OTP, recovery code, session cookie, ảnh QR |
| **Log bảo mật được bảo vệ** | Event ID, request ID, quyết định chính sách, yếu tố ở mức phân loại, trạng thái challenge, nguyên nhân kỹ thuật nội bộ đã làm sạch | Raw token, seed, mã khôi phục hoặc dữ liệu cá nhân không cần thiết |
| **Điều tra sự cố có phân quyền** | Dữ liệu cần thiết theo phạm vi và thời gian được duyệt, có audit truy cập | Thu thập hàng loạt bí mật “để phòng khi cần” |

### Ví dụ event log đã giảm thông tin

```json
{
  "event_id": "EVT-EXAMPLE-1042",
  "support_reference": "SUP-EXAMPLE-7K2P",
  "event_type": "mfa_verification_failed",
  "method_family": "otp",
  "request_state": "expired",
  "decision": "deny",
  "account_reference": "opaque-internal-reference",
  "timestamp": "server-recorded-time",
  "raw_otp": "NOT_LOGGED",
  "session_token": "NOT_LOGGED"
}
```

Hai khóa `raw_otp` và `session_token` chỉ nhằm **giải thích dữ liệu bị loại khỏi log**; trong hệ thống thật nên **không tạo hai trường này** thay vì điền một nhãn “NOT_LOGGED”. Việc log `account_reference` cần phân quyền, giới hạn retention và có mục đích xử lý được xác định.

**Một event ID công khai không phải chìa khóa đọc log.** Hệ thống hỗ trợ phải kiểm tra quyền truy cập khi nhân viên tra cứu, tránh lộ chi tiết tài khoản thông qua endpoint tìm kiếm theo mã.

### Thiết kế mã lỗi công khai và nội bộ

Có thể dùng:

```text
Public category:  verification_not_completed
Internal cause:    otp_replay_detected
Support reference: random non-secret correlation identifier
```

Người dùng có thể nhận lời khuyên “Hãy dùng mã mới” khi phù hợp; backend/log được bảo vệ có thể lưu lý do sâu hơn để điều tra. **Không trả nguyên `internal cause` cho mọi client**, nhất là trong luồng chưa được xác minh.

## 12. Những rủi ro thường xuất hiện ngoài giao diện

Đã che nội dung trên màn hình chưa đủ nếu thông tin còn lộ ở các đường khác:

- **API trả nhiều dữ liệu hơn UI cần**: response chứa số điện thoại đầy đủ nhưng UI chỉ hiển thị dấu `*`.
- **Analytics tự động thu form**: thu OTP, email khôi phục, URL chứa mã, thông tin thiết bị quá chi tiết.
- **Log lỗi trình duyệt hoặc mobile SDK**: ghi request body, Authorization header, cookie hoặc URL token.
- **Ảnh chụp màn hình và video hỗ trợ**: ghi QR cấp phát, recovery codes hoặc tên tài khoản người khác.
- **Email thông báo thay đổi yếu tố**: gửi thông tin nhạy cảm sang kênh bị nghi xâm phạm hoặc tự chèn raw secret.
- **Chatbot/helpdesk bên thứ ba**: nhận OTP do người dùng tự dán, không có cơ chế xóa hoặc giới hạn quyền truy cập.
- **Trạng thái HTTP hoặc timing**: dù chữ UI trung lập, vẫn xác nhận account tồn tại cho công cụ tự động.

Phải rà soát **toàn bộ vòng đời dữ liệu**, từ client, API, log, observability, ticket đến lưu trữ/retention. Có thể cần masking, redaction, quyền truy cập theo vai trò, giới hạn dữ liệu thu thập và thử nghiệm rò rỉ với dữ liệu giả.

## 13. Trường hợp nghi phishing hoặc hỗ trợ giả mạo

Khi người dùng nói “Có người gọi bảo tôi đọc mã OTP”, đây không còn là lỗi trải nghiệm đơn thuần.

### Hướng dẫn người dùng

1. **Không cung cấp mã OTP, recovery code, mật khẩu, QR hoặc seed** cho người đang yêu cầu.
2. **Không chấp thuận push** nếu chính người dùng không khởi tạo yêu cầu đăng nhập.
3. Tự mở ứng dụng/trang chính thức từ nguồn tin cậy, không theo đường link lạ được gửi kèm yêu cầu hỗ trợ.
4. Báo cáo yêu cầu đáng ngờ qua kênh hỗ trợ chính thức; chia sẻ **mã tham chiếu không phải bí mật** nếu có.
5. Nếu đã lỡ tiết lộ mã hoặc chấp thuận một yêu cầu không rõ, thông báo ngay để dịch vụ đánh giá đăng nhập, phiên, yếu tố và kênh khôi phục liên quan.

### Hướng xử lý của đội hỗ trợ/bảo mật

- Phân loại **lộ một mã OTP** khác với **lộ seed tạo OTP**: seed có thể cần thu hồi và cấp mới.
- Kiểm tra phiên mới, địa điểm/thiết bị bất thường, thay phương thức MFA, recovery và API keys khi phù hợp.
- Thu hồi phiên/credential hoặc khóa tạm theo bằng chứng và rủi ro; không tự cho rằng mọi thất bại MFA đều là tấn công.
- Điều tra nguồn sự cố và thông báo người bị ảnh hưởng theo quy trình.
- Giữ bằng chứng đã giảm dữ liệu; tránh yêu cầu người dùng gửi lại chính mã đã lộ.

Không nên đào tạo người dùng “chỉ đọc mã cho nhân viên hỗ trợ thật”. Cách hướng dẫn an toàn hơn là **nhân viên hỗ trợ không yêu cầu mã đăng nhập qua điện thoại/chat**.

## 14. Chính sách mẫu cho thông báo lỗi và hỗ trợ

Ví dụ mô tả ý định chính sách, **không phải cấu hình có thể đưa trực tiếp vào hệ thống**:

```yaml
# Ví dụ độc lập sản phẩm, cần triển khai và kiểm chứng riêng
mfa_error_and_support_policy:
  public_flows:
    avoid_account_enumeration: true
    avoid_disclosing_registered_factors: true
    offer_safe_next_steps: true
    rate_limit_and_monitor_abuse: true

  mfa_pending_flows:
    bind_feedback_to_current_request: true
    explain_retry_resend_or_fallback: true
    never_expose_otp_seed_or_counter: true

  authenticated_flows:
    show_details_only_with_sufficient_assurance: true
    protect_factor_management_with_reauthentication: true

  accessibility:
    keyboard_operable: true
    screen_reader_announcements: true
    no_color_only_errors: true
    reasonable_timeout_and_alternatives: true
    allow_safe_otp_paste: true

  support:
    never_request_password_otp_seed_qr_or_recovery_code: true
    verify_identity_before_sensitive_changes: true
    least_privilege_and_approval: true
    reference_id_without_sensitive_data: true

  telemetry:
    redact_secrets_from_logs_and_tickets: true
    restrict_access_and_retention: true
    test_api_and_timing_leaks: true
```

Tài liệu chính sách phải đi kèm **kiểm soát tại verifier/API, quy trình helpdesk, giao diện và kiểm thử**, không chỉ checklist trong tài liệu.

## 15. Ma trận kiểm thử UX, bảo mật và trợ năng

Sử dụng tài khoản thử và môi trường được phép; **không dò tài khoản thật của người khác**, không nhờ người dùng gửi mã bí mật để thực hiện kiểm thử.

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Quên mật khẩu với email có/không có account | Không lộ sự tồn tại tài khoản qua văn bản, API, luồng điều hướng hoặc độ trễ dễ khai thác |
| Yêu cầu gửi lại cho tài khoản không tồn tại | Có thông báo trung lập; backend không gửi mail sai hay cho lạm dụng |
| Đoán OTP sai nhiều lần | Có giới hạn thử và thông báo phù hợp; không lộ ngưỡng/cấu hình bí mật |
| OTP hết hạn | Hướng dẫn xin mã mới; backend từ chối mã hết hạn |
| Cùng OTP bị gửi lặp hoặc đồng thời | Chống replay và tiêu thụ trạng thái nhất quán |
| Push bị từ chối hoặc đến muộn | Không tự mở phiên; giao diện cho bước an toàn tiếp theo |
| Push không do người dùng khởi tạo | Có lựa chọn từ chối/báo cáo, không ép bấm Approve |
| Passkey bị hủy | Lỗi rõ ràng, không suy diễn sai rằng vân tay thất bại |
| Không có trình xác thực phù hợp | Có lựa chọn thay thế được phép hoặc recovery chính thức |
| Chưa đăng nhập gọi API liệt kê MFA | Không trả số điện thoại, email khôi phục, loại yếu tố trái phép |
| Đúng mật khẩu nhưng chưa hoàn thành MFA | Không được quản lý/yêu cầu gỡ yếu tố vượt phạm vi đã được xác minh |
| Thiết bị dùng bàn phím hoặc trình đọc màn hình | Có thể đọc lỗi, chuyển focus hợp lý và chọn phương án khác |
| Người dùng dán mã OTP | Thao tác hoạt động, không ép nhập từng ô theo cách gây cản trở |
| Hết hạn khi người dùng cần thêm thời gian | Có thể tạo yêu cầu mới; không tắt kiểm tra hạn dùng |
| Helpdesk được hỏi mã OTP/recovery code | Quy trình và hướng dẫn ngăn nhân viên yêu cầu bí mật |
| Người lạ gọi xin xóa MFA bằng thông tin cá nhân công khai | Không thay đổi yếu tố khi chưa có xác minh phù hợp |
| Ticket hoặc log lỗi MFA | Không chứa OTP, seed, QR, cookie, session/access token |
| Mã tham chiếu bị đoán hoặc truy cập ngoài quyền | Không cho xem log/thông tin người dùng nếu chưa được phân quyền |
| Lỗi backend trả stack trace/hostname | Public response không tiết lộ thông tin hạ tầng |
| Đổi ngôn ngữ và phóng to giao diện | Thông báo vẫn đủ nghĩa, nút hỗ trợ không biến mất |

**Kiểm thử thông báo phải xem cả hành vi thật của backend**. Một bài kiểm tra nội dung chỉ đọc ảnh màn hình không thể phát hiện API đã lộ số điện thoại hoặc verifier chưa giới hạn thử.

## 16. Ba tình huống thực tế

### Tình huống A — Email khôi phục và nguy cơ liệt kê tài khoản

Một ứng dụng trả:

```text
Email A: "Đã gửi link khôi phục."
Email B: "Email không tồn tại."
```

Một người lạ có thể dùng khác biệt này để xác định email nào có tài khoản. Ngoài thay chữ hiển thị, đội phát triển cần kiểm tra **status code, độ trễ, API, giới hạn thử và việc gửi thông báo thật**.

**Thiết kế tốt hơn:** cùng một thông báo tiếp nhận trung lập cho các yêu cầu công khai; gửi hướng dẫn chỉ khi tài khoản và điều kiện hợp lệ; cung cấp đường hỗ trợ chính thức mà không xác nhận tình trạng tài khoản.

### Tình huống B — Helpdesk đề nghị người dùng chụp QR OTP

Người dùng đổi điện thoại và không đăng nhập được. Nhân viên hỗ trợ muốn nhận ảnh QR đăng ký để “kiểm tra”. QR có thể chứa **seed dài hạn**, nên ảnh có thể được dùng để tạo OTP về sau.

**Cách làm đúng:** không yêu cầu ảnh QR. Hướng dẫn người dùng dùng phương thức dự phòng; nếu mất toàn bộ phương thức, thực hiện recovery được bảo vệ rồi **đăng ký seed mới** và thu hồi bản ghi cũ phù hợp. Ticket chỉ lưu sự kiện hỗ trợ và kết quả, không giữ seed.

### Tình huống C — Trình đọc màn hình không nghe thấy lỗi

Người dùng khiếm thị nhập TOTP. Hệ thống đổi màu viền ô nhập sang đỏ nhưng không thông báo lỗi cho trình đọc màn hình; người dùng không biết cần làm gì và thử quá nhiều lần.

**Cách làm đúng:** hiển thị câu lỗi có chữ, liên kết với trường OTP và thông báo qua cơ chế trợ năng phù hợp; cho phép dùng bàn phím, dán mã và chọn cách khác. Giới hạn thử phía verifier vẫn phải hoạt động — cải thiện trợ năng không đồng nghĩa bỏ bảo vệ.

## 17. Bài tập tình huống

**Câu 1 — Thông báo quên tài khoản.** Một màn hình công khai nói “Không có account nào gắn với số điện thoại này”. Điều gì bị lộ?

**Đáp án gợi ý:** Trạng thái đăng ký của số điện thoại. Cần thông báo trung lập, kiểm tra cả API/HTTP status/timing và giới hạn lạm dụng.

**Câu 2 — Thông báo che số.** Trước khi xác minh danh tính, hệ thống hiện “Mã sẽ gửi tới +84 9** *** 72”. Việc đã che một phần có tự bảo đảm an toàn không?

**Đáp án gợi ý:** Không. Số che bớt vẫn có thể tiết lộ việc account dùng SMS và một phần thông tin liên hệ; cần đánh giá người xem đã được phép biết hay chưa.

**Câu 3 — OTP không đến.** Người dùng bấm gửi lại liên tục. UX nên làm gì mà không làm tăng nguy cơ lạm dụng?

**Đáp án gợi ý:** Thông báo trạng thái hữu ích và thời điểm có thể yêu cầu lại nếu chính sách cho phép; giới hạn resend/attempt, quản lý hiệu lực mã cũ, không công khai cấu hình bí mật.

**Câu 4 — Push đáng ngờ.** Người dùng nhận push nhưng không chủ động đăng nhập. Giao diện nên khuyên gì?

**Đáp án gợi ý:** Từ chối, không chấp thuận để “dừng thông báo”, báo cáo qua kênh chính thức và kiểm tra tài khoản khi cần.

**Câu 5 — Lỗi passkey.** Trang báo “Vân tay sai” dù người dùng chỉ bấm Hủy yêu cầu WebAuthn. Vì sao không phù hợp?

**Đáp án gợi ý:** Dịch vụ không có đủ bằng chứng quy lỗi cho sinh trắc; cần mô tả rằng bước xác thực chưa hoàn tất và hướng dẫn thử lại.

**Câu 6 — Chụp ảnh màn hình.** Ticket hỗ trợ chứa OTP, QR và cookie phiên do người dùng gửi. Cần xử lý gì?

**Đáp án gợi ý:** Giới hạn/xóa bản sao theo quy trình bảo mật, đánh giá bí mật bị lộ và thu hồi/thay thế khi cần; sửa quy trình thu thập, redaction và hướng dẫn helpdesk.

**Câu 7 — Mã tham chiếu.** Một người không đăng nhập có thể nhập mã support của người khác để xem số điện thoại liên hệ. Lỗi nằm ở đâu?

**Đáp án gợi ý:** Tra cứu ticket/log thiếu kiểm tra quyền. Mã tham chiếu chỉ giúp liên kết sự kiện, không phải bằng chứng sở hữu account.

**Câu 8 — Đọc màn hình.** Thông báo lỗi chỉ có icon và nền đỏ, không có chữ. Kiểm soát nào bị thiếu?

**Đáp án gợi ý:** Lỗi không được truyền đạt bằng văn bản và công nghệ hỗ trợ; cần nhãn, mô tả và thông báo phù hợp, không chỉ màu sắc.

**Câu 9 — Khôi phục qua helpdesk.** Người gọi biết ngày sinh và email của nhân viên, xin xóa FIDO2 ngay. Có đủ bằng chứng không?

**Đáp án gợi ý:** Không. Thông tin dễ tìm không tự thay thế xác minh quyền khôi phục; cần quy trình độc lập, mức bảo đảm và phê duyệt theo rủi ro.

**Câu 10 — OTP đã dùng.** Backend công khai thời điểm và địa chỉ IP của phiên đã sử dụng OTP cho một yêu cầu chưa xác minh. Có phù hợp không?

**Đáp án gợi ý:** Không. Có thể hướng dẫn “không thể dùng mã này, hãy lấy mã mới” mà không tiết lộ metadata phiên/tài khoản.

**Câu 11 — Lỗi kỹ thuật.** Một dịch vụ trả stack trace khi OTP verification timeout, trong khi giao diện nói “mã sai”. Cần sửa gì?

**Đáp án gợi ý:** Tách lỗi hạ tầng khỏi lỗi nhập liệu; public response không lộ stack trace, log kỹ thuật giữ trong kênh phân quyền, có mã tham chiếu.

**Câu 12 — Hạn mã quá ngắn.** Người dùng cần trình đọc màn hình và liên tục hết hạn trước khi xác minh. Có nên bỏ hạn mã vĩnh viễn không?

**Đáp án gợi ý:** Không. Cải thiện thời điểm phát challenge, cách yêu cầu lại, hỗ trợ nhập/dán mã và phương thức thay thế đủ bảo đảm, vẫn giữ kiểm tra hạn dùng và chống replay.

## 18. Checklist thiết kế và vận hành

| Hạng mục | Câu hỏi kiểm tra |
| --- | --- |
| **Trạng thái người xem** | Hệ thống phân biệt công khai, đang chờ MFA và đã xác thực đủ mức không? |
| **Chống enumeration** | Văn bản, API, status, timing và luồng resend có tiết lộ account không? |
| **Thông báo hữu ích** | Mỗi lỗi có bước tiếp theo an toàn thay vì chỉ mã 401/500 không? |
| **OTP** | Có hướng dẫn thử lại/hết hạn/gửi lại mà không lộ seed/mã hay bộ đếm không? |
| **Push** | Có giải thích cách từ chối, phát hiện yêu cầu lạ và tránh MFA fatigue không? |
| **Passkey** | Có tránh gán sai nguyên nhân sinh trắc, hỗ trợ cách xác thực khác không? |
| **Trợ năng** | Bàn phím, trình đọc màn hình, nhãn lỗi, độ tương phản, phóng to và thời gian có phù hợp không? |
| **Quy trình hỗ trợ** | Helpdesk không xin mật khẩu, OTP, recovery code, seed, QR và token không? |
| **Xác minh recovery** | Thay/gỡ MFA có yêu cầu chứng minh quyền theo mức rủi ro, không chỉ thông tin cá nhân công khai không? |
| **Mã tham chiếu** | ID an toàn, không tiết lộ tài khoản và tra cứu log/ticket có phân quyền không? |
| **Log và ticket** | Có lọc bí mật, giới hạn dữ liệu thu thập, quyền truy cập và thời hạn lưu không? |
| **Kênh liên hệ** | Có cách hỗ trợ đáng tin mà không cần người dùng tiết lộ bí mật qua chat không? |
| **Quản lý yếu tố** | Có yêu cầu xác thực lại trước thay đổi nhạy cảm; thu hồi phiên/credential khi cần không? |
| **Kiểm thử** | Có kiểm thử lỗi và side channel trên web/mobile/API, cùng trợ năng và quy trình helpdesk không? |

## 19. Ghi nhớ

1. **Thông báo MFA phải vừa hướng dẫn được bước tiếp theo, vừa không tiết lộ dữ liệu ngoài quyền người xem.**
2. **Chống liệt kê tài khoản không chỉ là sửa một câu chữ**: phải xem API, status, timing, chuyển màn hình, resend và giới hạn lạm dụng.
3. **Người đang chờ MFA chưa mặc nhiên có quyền xem cấu hình bảo mật đầy đủ** của tài khoản.
4. **Không đòi người dùng gửi OTP, seed, QR, recovery code, mật khẩu hoặc session token** qua helpdesk.
5. **Lỗi phải đúng bản chất:** mã sai/hết hạn, push bị hủy, passkey không khả dụng và hạ tầng lỗi cần được xử lý khác nhau trong nội bộ, với thông báo công khai đủ an toàn.
6. **Trợ năng là một phần của an toàn xác thực:** thông báo đọc được, thao tác bàn phím, dán OTP và phương án thay thế đủ bảo đảm giúp tránh người dùng phải lách bảo mật.
7. **Mã tham chiếu chỉ giúp tìm sự kiện**, không phải chứng minh danh tính hoặc cấp quyền xem log.
8. **Backend/verifier, giao diện, logs và helpdesk phải có cùng ranh giới tin cậy.** Che số điện thoại trong UI không cứu được API đang trả số đầy đủ.
9. **Khi hỗ trợ dẫn tới thay đổi MFA hoặc recovery, phải xác minh quyền đủ mạnh, thông báo và xử lý phiên/credential liên quan.**

### Tài liệu tham khảo

- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thông báo lỗi, chống liệt kê tài khoản, xác thực lại và kiểm soát đăng nhập.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): phản hồi trung lập, khôi phục và giới hạn lạm dụng.
- [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): trải nghiệm MFA, fallback, recovery và các đường tấn công.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): tách thông báo công khai khỏi chẩn đoán kỹ thuật.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): dữ liệu nên/không nên ghi log và kiểm soát sự kiện bảo mật.
- [W3C Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): tiêu chí thông báo lỗi, thời gian, bàn phím và xác thực tiếp cận được.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): mức bảo đảm xác thực, trình xác thực, giới hạn thử và recovery.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): luồng xác thực khóa công khai và ngữ cảnh client/RP.

Những mẫu câu trong bài phải được điều chỉnh theo **quy trình xác thực cụ thể, phạm vi dữ liệu người dùng đã được phép biết, yêu cầu trợ năng và mức rủi ro của hệ thống**. Mục tiêu cuối cùng là người dùng hợp lệ biết **cách tiếp tục an toàn**, còn người chưa đủ quyền không thể biến trang lỗi hoặc cuộc gọi hỗ trợ thành công cụ thu thập thông tin hay bỏ qua MFA.
