# Lựa chọn phương thức theo bảo đảm, tính khả dụng và khả năng tiếp cận

## 1. Bài toán: phương thức mạnh nhưng người dùng không đăng nhập được thì sao?

Một tổ chức muốn thay mật khẩu kết hợp mã SMS bằng một phương thức MFA chống phishing. Nhóm kỹ thuật đề xuất chỉ cho đăng nhập bằng khóa bảo mật USB. Tuy nhiên, một số nhân viên làm việc ngoài hiện trường trên điện thoại không có cổng USB tương thích; người dùng khác không thể thao tác nút nhỏ trên khóa; một số nơi không có sóng di động ổn định. Nếu tổ chức xử lý mọi trường hợp bằng cách cho phép nhân viên hỗ trợ gỡ MFA chỉ sau một cuộc gọi, phương án tưởng rất mạnh sẽ có **đường vòng yếu**.

Việc lựa chọn phương thức xác thực đa yếu tố (Multi-Factor Authentication — MFA) vì vậy cần xét đồng thời ba mục tiêu:

1. **Mức bảo đảm (assurance):** xác thực có đủ sức chống lại đe dọa và đáp ứng mức AAL được yêu cầu không?
2. **Tính khả dụng (availability):** phương thức có hoạt động ở thời điểm người dùng cần truy cập, kể cả khi mất mạng, hỏng thiết bị, hết pin, đổi điện thoại hoặc dịch vụ phụ trợ gặp sự cố không?
3. **Khả năng tiếp cận (accessibility):** người dùng với khác biệt về thị giác, thính giác, vận động, nhận thức, tuổi tác, thiết bị và điều kiện kinh tế có thể thực hiện quy trình hay không?

Ba mục tiêu **không thay thế cho nhau**. Một phương thức dễ dùng không đương nhiên đạt AAL2. Một phương thức chống phishing không đương nhiên hoạt động khi người dùng mất authenticator. Và một phương thức có dự phòng nhưng cho phép khôi phục quá dễ có thể hạ thấp mức bảo vệ thực tế.

Bài học thuộc lĩnh vực **an ninh xác thực nói chung**, không phụ thuộc ngôn ngữ lập trình, framework hoặc sản phẩm cụ thể. Mục đích là giúp người học **đưa ra quyết định chọn phương thức có thể giải thích, kiểm thử và vận hành**, chứ không chỉ liệt kê các công nghệ MFA.

### Kết quả cần đạt

Sau bài, người học có thể thiết lập các điều kiện tối thiểu về mức bảo đảm; so sánh passkey, khóa mật mã, TOTP, OTP phần cứng, push và SMS trên ba trục; thiết kế phương án dự phòng an toàn; nhận biết các rào cản tiếp cận; xây dựng ma trận quyết định và kế hoạch kiểm chứng với người dùng thực tế.

## 2. Định nghĩa chính xác ba trục đánh giá

| Trục | Câu hỏi cần trả lời | Bằng chứng cần thu thập | Ví dụ lỗi lựa chọn |
|---|---|---|---|
| **Bảo đảm (A)** | Ai có thể mạo danh người dùng, qua cách nào? Cơ chế có đáp ứng AAL mục tiêu? | Loại yếu tố, giao thức, khả năng chống phishing/replay, cách giữ khóa, enrollment và recovery | Gắn nhãn AAL3 chỉ vì dùng khóa có tên FIDO2 |
| **Khả dụng (V)** | Người dùng có thể đăng nhập khi một thiết bị, mạng hoặc nhà cung cấp lỗi? | Phụ thuộc hạ tầng, tỷ lệ hoàn tất, khả năng dự phòng, vận hành khi sự cố | Chỉ dùng SMS nơi không có sóng hoặc Roaming bị chặn |
| **Tiếp cận (X)** | Người dùng có thể hoàn tất xác thực bằng phương thức tương thích năng lực, công cụ hỗ trợ và điều kiện của họ? | Kiểm thử với người dùng đa dạng, WCAG, hỗ trợ bàn phím/đọc màn hình, lựa chọn thay thế | Buộc mọi người nhìn và chép mã rất nhỏ trong vài giây |

Một hệ thống nên xử lý theo **hai vòng quyết định**:

1. **Vòng điều kiện bắt buộc:** loại các phương thức không đạt AAL tối thiểu, không tuân thủ yêu cầu pháp lý, không được hỗ trợ trên thiết bị mục tiêu hoặc không có đường truy cập hợp lệ cho nhóm người dùng phải phục vụ.
2. **Vòng tối ưu:** trong những phương án **đều đủ điều kiện**, so sánh tính khả dụng, tiếp cận, chi phí hỗ trợ và mức độ thuận tiện; có thể chọn nhiều phương thức tương đương để bao phủ người dùng tốt hơn.

Không cộng điểm trải nghiệm tốt để bù một **thiếu sót bảo mật bắt buộc**. Chẳng hạn, nếu chính sách yêu cầu authenticator chống phishing, SMS dễ sử dụng đến đâu cũng không thể thay thế điều kiện này.

```mermaid
flowchart TD
  A[Phân nhóm người dùng và quyền truy cập] --> B[Xác định mức bảo đảm bắt buộc]
  B --> C[Loại phương thức không đáp ứng điều kiện]
  C --> D[Kiểm tra phụ thuộc mạng, thiết bị và điểm lỗi chung]
  D --> E[Kiểm thử tiếp cận với người dùng đại diện]
  E --> F[Chọn tập phương thức chính và dự phòng đủ mức]
  F --> G[Kiểm thử mất thiết bị, recovery và gián đoạn dịch vụ]
  G --> H[Đo thực tế, cải thiện và đánh giá định kỳ]
```

## 3. Mức bảo đảm nào là điều kiện sàng lọc?

NIST SP 800-63B-4 (tháng 7/2025) mô tả ba **Authentication Assurance Levels (AAL)**. Đây là khung tham chiếu quan trọng khi chọn xác thực số; nghĩa vụ bắt buộc áp dụng cho một tổ chức còn phụ thuộc pháp luật, chính sách và hợp đồng cụ thể.

| Mức | Yêu cầu cốt lõi liên quan lựa chọn | Hệ quả đối với phương thức |
|---|---|---|
| **AAL1** | Có thể dùng một yếu tố với các yêu cầu xác thực tương ứng | Có thể chọn phương thức đơn giản hơn nếu rủi ro cho phép; vẫn nên cân nhắc MFA |
| **AAL2** | Hai yếu tố phân biệt hoặc một multi-factor authenticator; cơ chế đáp ứng chuẩn, chống replay | Verifier **phải cung cấp ít nhất một lựa chọn chống phishing**; không phải mọi lần đăng nhập AAL2 đều bắt buộc chọn nó theo yêu cầu chung |
| **AAL3** | Yêu cầu nghiêm hơn, gồm xác thực mật mã chống phishing, khóa riêng không xuất được, bảo vệ phần cứng và điều kiện yếu tố/kích hoạt tương ứng | Phương thức được dùng **phải** đáp ứng những yêu cầu này; không thể suy từ nhãn sản phẩm hoặc số bước nhập |

**Lưu ý:** Password + TOTP, mã SMS hay push thường **không chống phishing theo nghĩa giao thức của NIST** vì một kẻ tấn công trung gian có thể yêu cầu và chuyển tiếp thông tin xác thực. WebAuthn/FIDO2 triển khai đúng cách có cơ chế ràng buộc với bên xác minh. Một passkey đồng bộ có thể phù hợp cho các trường hợp AAL2 theo điều kiện tương ứng nhưng **không đáp ứng yêu cầu khóa riêng không xuất được của AAL3**. Một khóa bảo mật phần cứng cũng chưa tự động được chứng nhận AAL3 nếu thiếu các điều kiện khác.

### 3.1. 'Hai thiết bị' không phải điều kiện tuyệt đối của MFA

MFA đòi các **loại yếu tố** khác nhau — biết, sở hữu, đặc điểm sinh trắc thích hợp — chứ không nhất thiết là hai thiết bị. Một authenticator mật mã trong thiết bị được kích hoạt bằng PIN hoặc xác minh sinh trắc hợp lệ có thể là **multi-factor authenticator**. Ngược lại, hai mật khẩu trên hai màn hình vẫn thuộc cùng yếu tố biết.

Tuy nhiên, khi nhiều yếu tố cùng tồn tại trên một thiết bị, cần xét khả năng **một lần chiếm quyền thiết bị hoặc quy trình recovery** có thể ảnh hưởng đồng thời các yếu tố. Tính độc lập là vấn đề kỹ thuật và vận hành, không chỉ là nhãn công nghệ.

### 3.2. Không nhầm điều kiện của chuẩn với lựa chọn của tổ chức

Một tổ chức có thể yêu cầu nhân viên đặc quyền chỉ dùng phương thức chống phishing dù về nguyên tắc một số phiên AAL2 có thể dùng authenticator khác. Đó là **chính sách chặt hơn** khung tối thiểu, không phải mâu thuẫn. Cần lưu riêng: mức bắt buộc theo quy định, mức theo threat model và chính sách nội bộ.

## 4. Bảng so sánh phương thức theo ba trục

Bảng là đánh giá **định tính** cho các triển khai thường gặp, không phải giấy chứng nhận AAL cho một sản phẩm. Cấu hình, mức bảo vệ khóa, trình duyệt, hệ điều hành và quy trình đăng ký/khôi phục có thể làm kết quả khác nhau.

| Phương thức | Bảo đảm/kháng phishing | Phụ thuộc ảnh hưởng khả dụng | Rào cản tiếp cận cần xét |
|---|---|---|---|
| **Passkey WebAuthn đồng bộ có user verification** | Có thể MFA và chống phishing; không tự đạt AAL3 | Thiết bị/OS/browser hỗ trợ, tài khoản đồng bộ, luồng dùng thiết bị khác | Không dùng được sinh trắc? Có PIN thay thế; người không có thiết bị hiện đại? |
| **Khóa FIDO2 phần cứng + PIN/user verification** | Chống phishing; có thể phù hợp môi trường bảo đảm cao nếu đáp ứng đủ chuẩn | Phải mang khóa, cổng USB/NFC/Bluetooth phù hợp; có khóa dự phòng | Nút nhỏ, độ khéo tay, cổng kết nối, chi phí mua và sử dụng |
| **Thẻ thông minh/chứng chỉ với khóa được bảo vệ** | Mạnh khi giao thức và chính sách khóa đạt yêu cầu | Đầu đọc, driver, PKI, hạn dùng chứng chỉ, quy trình cấp lại | Thiết bị hỗ trợ, vận động, đào tạo, đầu đọc tương thích |
| **Mật khẩu + app TOTP** | Hai yếu tố khi app giữ bí mật đúng cách; **không chống phishing** | App/seed đã đăng ký, đồng hồ thiết bị, mất điện thoại | Đọc/chép mã, giới hạn thời gian, chuyển giữa hai thiết bị |
| **Mật khẩu + OTP phần cứng** | Hai yếu tố khi thiết bị token đúng chuẩn; OTP vẫn có thể bị phishing | Token vật lý, pin/tuổi thọ và tình trạng thất lạc | Màn hình số nhỏ, chữ khó đọc, thao tác phím, mua thiết bị |
| **Mật khẩu + push xác nhận thông thường** | Có thể hai yếu tố; **không mặc nhiên chống phishing** | Internet trên điện thoại, dịch vụ push, pin, thông báo bị chặn | Thông báo dễ bỏ lỡ; cần ngữ cảnh rõ và tránh fatigue |
| **Mật khẩu + SMS/voice OTP** | Hai yếu tố trong trường hợp đáp ứng yêu cầu nhưng PSTN thuộc loại **restricted** theo NIST; không chống phishing | Mạng viễn thông, số điện thoại, roaming, nhà mạng, SIM swap | Không có sóng/điện thoại, không nghe được cuộc gọi, nhập mã |
| **Email mã/link** | Có giá trị cho một số quy trình xác minh/khôi phục; **không dùng làm out-of-band authenticator theo NIST 800-63B-4** | Email provider, khả năng truy cập inbox và tài khoản email | Có thể dễ sử dụng nhưng inbox cũng có thể bị chiếm hoặc không truy cập được |

### 4.1. Phân biệt ba câu hỏi về passkey

- **Có chống phishing không?** WebAuthn ràng buộc xác thực với bên xác minh và origin/RP ID phù hợp, thay vì chuyển tiếp một mã gõ tay.
- **Có đạt AAL mục tiêu không?** Cần xem passkey có user verification, cách giữ khóa, đồng bộ, khả năng xuất khóa và các yêu cầu normative khác. Không suy AAL3 từ chữ 'passkey'.
- **Có dùng được cho toàn bộ người dùng không?** Xem thiết bị cũ, browser hỗ trợ, cross-device flow, PIN thay sinh trắc và phương án dự phòng khi người dùng đổi hệ sinh thái.

### 4.2. SMS/voice: khả dụng với một số người, không phải mặc định an toàn

Tin nhắn/call có thể phù hợp hơn app smartphone cho một số người dùng dùng điện thoại phổ thông, nhưng dễ thất bại ở vùng thiếu sóng, khi roaming, khi nhà mạng chậm hoặc số điện thoại bị chuyển trái phép. Theo NIST 2025, xác thực qua **PSTN là restricted**: nếu chấp nhận phải đánh giá và chấp nhận rủi ro, cung cấp phương án **không restricted ở cùng AAL** cho người dùng, thông báo rủi ro và có kế hoạch chuyển đổi khi cần.

Không đặt mục tiêu phục vụ người không có smartphone bằng cách **buộc tất cả chỉ dùng SMS**. Có thể cân nhắc khóa bảo mật, token chuyên dụng và các phương án khác đủ mức bảo đảm tùy đối tượng. **Email không phải thay thế out-of-band MFA tuân thủ NIST chỉ vì nó dễ nhận hơn SMS.**

### 4.3. Push có number matching không tự thành chống phishing

Hiển thị một con số hoặc tên dịch vụ giúp người dùng nhận ra yêu cầu đáng ngờ và giảm việc chấp thuận vô ý. Tuy vậy, một luồng push thường vẫn có thể bị điều khiển trong chiến dịch phishing/relay, đặc biệt khi người dùng bị dụ làm theo chỉ dẫn kẻ tấn công. Hãy phân biệt **giảm một kiểu tấn công** với **phishing-resistant authentication theo giao thức**.

## 5. Khả dụng: 'không cần mạng ở bước tạo mã' chưa phải 'đăng nhập được khi mất mạng'

Khả dụng phải xét **toàn bộ đường đăng nhập**, không chỉ thiết bị tạo mã:

```mermaid
flowchart TD
  A[Người dùng cần truy cập dịch vụ] --> B[Thiết bị có hoạt động không?]
  B --> C[Có authenticator và yếu tố kích hoạt?]
  C --> D[Mạng đến verifier/IdP có hoạt động?]
  D --> E[Provider phụ trợ hoạt động?]
  E --> F[Thử thách được xác minh đúng?]
  F --> G[Session và quyền truy cập được cấp]
  C --> H[Đường dự phòng khi mất authenticator]
  D --> I[Quy trình gián đoạn dịch vụ phù hợp]
```

Ví dụ **app TOTP có thể tạo mã khi điện thoại không kết nối Internet**, nhưng một dịch vụ web từ xa vẫn phải **giao tiếp với verifier** để kiểm chứng mã và tạo phiên. Một khóa FIDO2 có thể ký challenge không cần kết nối Internet riêng trên khóa, nhưng trình duyệt và dịch vụ xác thực vẫn cần giao tiếp. Không quảng cáo giải pháp 'đăng nhập từ xa khi offline' chỉ vì authenticator tạo mã offline.

### 5.1. Phân loại các điểm lỗi theo phương thức

| Điểm lỗi | Phương thức dễ bị ảnh hưởng | Điều cần kiểm tra |
|---|---|---|
| Không có sóng di động | SMS/voice, app push dùng dữ liệu di động | Có phương thức độc lập nhà mạng không? |
| Mất Internet trên thiết bị phụ | Push, luồng đồng bộ hoặc xác thực chéo thiết bị tùy thiết kế | TOTP/khóa phần cứng có phù hợp điều kiện này không? |
| Hết pin điện thoại | App TOTP, push, passkey chỉ có trên điện thoại | Có authenticator backup hoặc thiết bị thứ hai không? |
| Mất/đổi điện thoại | TOTP seed, push enrollment, passkey không đồng bộ | Chính sách thay thiết bị và thu hồi factor cũ? |
| Mất khóa vật lý | FIDO2 hardware key, smart card, OTP token | Có khóa dự phòng đã đăng ký và quy trình cấp lại không? |
| Không có USB/NFC phù hợp | Khóa cứng hoặc smart card trên thiết bị khác | Có biến thể connector hỗ trợ và lựa chọn khác cùng mức không? |
| IdP/verifier ngừng hoạt động | **Tất cả đăng nhập từ xa** phụ thuộc IdP đó | Có kiến trúc chịu lỗi, thông báo trạng thái và cơ chế vận hành khẩn cấp có kiểm soát? |
| Thay đổi browser/OS | Passkey, WebAuthn, smart card driver | Có ma trận hỗ trợ và kiểm thử sau nâng cấp không? |
| Khóa tài khoản vì nhập sai | Mọi phương thức có giới hạn thử | Có thông báo rõ, thời gian chờ phù hợp và hỗ trợ khôi phục an toàn không? |

### 5.2. Ba mức gián đoạn cần thiết kế khác nhau

1. **Sự cố của một người dùng:** mất điện thoại/khóa, sensor hỏng. Giải pháp thường là authenticator dự phòng đã gắn, hoặc quy trình recovery được kiểm soát.
2. **Sự cố của một nhà cung cấp/kênh:** SMS gateway, push service hoặc hệ sinh thái đồng bộ gặp lỗi. Giải pháp là **đa dạng công nghệ**, hạn chế cùng một điểm lỗi và có thông báo tình trạng dịch vụ.
3. **Sự cố hệ thống xác thực trung tâm:** IdP/verifier không xác thực được. Không thể cứu bằng việc thêm một app OTP nếu app vẫn phải gửi mã về cùng verifier. Cần phương án chịu lỗi, dự phòng có kiểm soát hoặc khả năng duy trì phiên hiện có theo chính sách; không tự bật bỏ qua MFA cho mọi tài khoản.

### 5.3. Không nhầm độ sẵn sàng với khả năng phục hồi bảo mật

Một nút 'Tôi không có thiết bị, đăng nhập bằng email' có thể làm tỷ lệ thành công cao nhưng đồng thời tạo đường tấn công dễ hơn. Khả dụng đúng nghĩa là **có lối tiếp cận vẫn đáp ứng yêu cầu bảo đảm**, chứ không phải biến tình huống lỗi thành quyền miễn kiểm tra.

Nếu không có phương thức nào đủ điều kiện trong một thời điểm, cách an toàn có thể là **chưa cho phép thao tác nhạy cảm**, hướng dẫn người dùng đến quy trình hỗ trợ hoặc cho phép tiếp tục tác vụ ít rủi ro bằng phiên/quyền đã cấp theo chính sách. Tránh hứa quyền truy cập bằng mọi giá.

## 6. Khả năng tiếp cận: thiết kế cho các năng lực và hoàn cảnh khác nhau

Một người không thể đọc mã nhỏ, không nghe được điện thoại, không thao tác nút trên khóa hoặc không ghi nhớ được mật khẩu **không phải là người dùng 'làm sai'**. Đó là tín hiệu rằng phương thức cần có lựa chọn thay thế và giao diện phù hợp. Không nhất thiết biết người dùng có tình trạng gì; cần hỗ trợ theo **khả năng và công cụ họ sử dụng**, tránh thu thập thông tin nhạy cảm không cần thiết.

| Rào cản | Ví dụ thiết kế gây khó khăn | Hướng cải thiện |
|---|---|---|
| Thị giác | Mã sáu số nhỏ, tự biến mất, chỉ dùng màu phân biệt lỗi | Chữ tương phản, zoom, screen reader; cho dán nguyên mã, giải thích bằng text |
| Thính giác | Chỉ phát mã qua cuộc gọi thoại và đọc rất nhanh | Có phương án không phụ thuộc nghe âm thanh, dùng app/khóa phù hợp |
| Vận động/khéo tay | Nhấn nút rất nhỏ trên token, nhập OTP qua sáu ô bắt chuyển focus | Hỗ trợ bàn phím/công cụ trợ năng, mục tiêu chạm đủ lớn, nhập/dán mã liền mạch |
| Nhận thức/trí nhớ | Bắt nhớ mật khẩu phức tạp hoặc chép mã từ thiết bị khác | Password manager/autofill, paste, WebAuthn, hướng dẫn từng bước không bắt nhớ |
| Không dùng sinh trắc | Bắt buộc vân tay dù tay bị thương hoặc thiết bị không có sensor | Cung cấp PIN hoặc phương thức phi sinh trắc phù hợp; không ép ghi mẫu sinh trắc |
| Không có smartphone/điện thoại mới | Chỉ hỗ trợ app và passkey yêu cầu OS mới | Cân nhắc khóa/token tương thích, thiết bị được cấp phát, phương án được đánh giá cùng AAL |
| Kết nối hạn chế | Push/SMS không đến, QR cross-device không hoàn thành | Phương thức ít phụ thuộc kênh đó, dự phòng và hỗ trợ trực tuyến/ngoại tuyến phù hợp |
| Khả năng đọc hiểu/ngôn ngữ | Cảnh báo toàn thuật ngữ, không biết yêu cầu MFA nào hợp lệ | Hướng dẫn rõ ràng, bản địa hóa, ví dụ dễ hiểu, nút từ chối và báo sự cố |

### 6.1. WCAG 2.2: Accessible Authentication là yêu cầu về **toàn bộ quá trình**

**WCAG 2.2, Success Criterion 3.3.8 — Accessible Authentication (Minimum), mức AA** yêu cầu quá trình xác thực không bắt người dùng hoàn thành bài kiểm tra chức năng nhận thức, trừ khi có phương án/điều kiện ngoại lệ được tiêu chuẩn cho phép. Ví dụ một cơ chế hỗ trợ người dùng qua **password manager, autofill hoặc copy–paste** có thể tránh việc họ phải ghi nhớ và nhập lại dữ liệu bằng trí nhớ.

**Success Criterion 3.3.9 — Accessible Authentication (Enhanced), mức AAA** chặt hơn: không dựa vào các ngoại lệ nhận diện vật thể hoặc nội dung cá nhân theo cách được chấp nhận ở mức Minimum; nhấn mạnh phương thức thay thế hoặc cơ chế hỗ trợ việc xác thực. Hai tiêu chí **không cấm toàn bộ mật khẩu hay OTP**, nhưng một thiết kế bắt người dùng tự nhớ/chép mã mà không có hỗ trợ hoặc phương án thích hợp có thể gây thất bại về tiếp cận.

Không được tự tuyên bố một ứng dụng **đạt WCAG 2.2 AA** chỉ vì trang nhập OTP cho phép dán. Cần kiểm tra toàn bộ hành trình, các tiêu chí WCAG khác, trình duyệt, công cụ trợ năng, thông báo lỗi và các bước recovery.

### 6.2. Những chi tiết UI ảnh hưởng rõ đến khả năng tiếp cận

- **Không chặn paste hoặc autofill** trên password/OTP chỉ với lập luận 'an toàn hơn'. Việc ngăn paste có thể buộc người dùng phải chép thủ công và làm hỏng cách dùng password manager.
- Nếu dùng nhiều ô cho OTP, phải hỗ trợ **dán cả mã**, điều hướng bằng bàn phím, focus hợp lý và cách đọc mã bằng screen reader; không buộc người dùng nhập từng số theo ô khi có lựa chọn tốt hơn.
- Thông báo lỗi cần giải thích **điều gì xảy ra và bước tiếp theo** mà không tiết lộ bí mật; không chỉ đỏ viền hoặc phát âm thanh.
- **Không dùng chỉ một kênh âm thanh** hoặc chỉ một thao tác cảm ứng để xác nhận; kiểm tra với bàn phím, switch control và hỗ trợ đọc màn hình.
- Nếu hết hạn mã hoặc phiên, **thông báo và hỗ trợ làm lại phù hợp**; thời gian ngắn bất hợp lý tạo gánh nặng nhưng kéo dài quá mức cũng ảnh hưởng rủi ro. Cần cân bằng với giới hạn hiệu lực theo cơ chế đã chọn.
- Với sinh trắc, luôn có **phương án phi sinh trắc** đáp ứng mức bảo đảm yêu cầu; một người không dùng được sensor không nên phải mất hoàn toàn quyền truy cập.
- Cung cấp đường **Tôi không thể dùng phương thức này** rõ ràng, nhưng đường này phải dẫn tới lựa chọn bảo mật phù hợp, không tự bỏ bước xác thực.

### 6.3. Đánh giá bằng người dùng thật, không suy đoán về nhóm người dùng

Mời người có nhu cầu tiếp cận khác nhau thử **đăng ký, đăng nhập thường ngày, đổi thiết bị và khôi phục**, vì lỗi lớn thường xảy ra ở bước ít dùng. Lưu sự đồng ý, tôn trọng dữ liệu cá nhân và tránh biến đặc điểm sinh trắc/khuyết tật thành điều kiện để được hỗ trợ.

## 7. Cấu hình phương thức chính, dự phòng và khôi phục

Đây là ba khái niệm khác nhau:

| Loại | Mục đích | Ví dụ | Rủi ro cần tránh |
|---|---|---|---|
| **Chính (primary)** | Dùng trong phần lớn lần đăng nhập | Passkey có user verification; khóa FIDO2 được tổ chức cấp | Chỉ có một thiết bị hoặc không hỗ trợ một nhóm người dùng |
| **Dự phòng (backup authenticator)** | Được **gắn với tài khoản từ trước**, có thể dùng khi phương thức chính không khả dụng | Khóa FIDO2 thứ hai, authenticator khác đã đăng ký đạt AAL yêu cầu | Dự phòng yếu hơn cho phép kẻ tấn công cố ý chọn nó |
| **Khôi phục (recovery)** | Phục hồi quyền kiểm soát khi không còn authenticator phù hợp | Mã khôi phục, quy trình xác minh/cấp lại đã duyệt, hỗ trợ có kiểm soát | Helpdesk/email reset quá dễ, cấp lại authenticator cho kẻ mạo danh |

**Mã khôi phục không mặc nhiên thay thế MFA ở cùng AAL.** Cách nó được tạo, lưu, giới hạn sử dụng, kết hợp bằng chứng khác và cách gắn lại authenticator phải được đánh giá theo quy trình recovery tương ứng. Không đặt recovery codes trong cùng thiết bị/tài khoản bị mất nếu mục tiêu là dự phòng độc lập; cũng không yêu cầu người dùng ghi nó lên giấy ở nơi không an toàn.

### 7.1. Hành trình khi mất thiết bị

```mermaid
flowchart TD
  A[Người dùng báo mất authenticator] --> B{Có backup đã đăng ký đủ mức?}
  B -->|Có| C[Xác thực bằng backup hợp lệ]
  C --> D[Thu hồi authenticator mất và gắn phương thức mới]
  B -->|Không| E[Quy trình recovery có xác minh/kiểm soát]
  E --> F{Bằng chứng đủ theo chính sách?}
  F -->|Không| G[Không cấp quyền nhạy cảm; hướng dẫn hỗ trợ]
  F -->|Có| D
  D --> H[Thông báo, ghi audit và theo dõi bất thường]
```

Nếu nhà cung cấp cung cấp tùy chọn đăng ký **hai passkey trên hai thiết bị độc lập**, cần giải thích rõ việc khóa có thể đồng bộ cùng một tài khoản cloud; hai thiết bị vật lý không nhất thiết là **hai nguồn khôi phục độc lập**. Để tránh một lỗi chung, cân nhắc phương thức dự phòng khác hệ sinh thái, ví dụ một khóa phần cứng được quản lý riêng, miễn đáp ứng mức bảo đảm.

### 7.2. Cách cấp lại yếu tố không được dễ hơn chiếm tài khoản

Việc gỡ một authenticator, đổi số điện thoại, thêm passkey hoặc cấp khóa mới là **hành động nhạy cảm**. Cần xác minh lại ở mức phù hợp, giới hạn số người có quyền hỗ trợ, giám sát các yêu cầu bất thường và thông báo cho chủ tài khoản qua kênh có độ tin cậy phù hợp.

Với tài khoản đặc quyền, nếu người dùng mất hết authenticator, quy trình có thể cần **xác minh tăng cường và phê duyệt nhiều người**. Không nên có nút miễn MFA tức thời chỉ vì deadline kinh doanh. Mọi ngoại lệ phải có phạm vi, thời hạn, người chịu trách nhiệm, audit và đánh giá rủi ro.

## 8. Phương pháp lựa chọn có thể lặp lại và kiểm chứng

Một cách ra quyết định tốt tránh nhận xét cảm tính như 'khóa cứng an toàn nhất cho tất cả' hoặc 'SMS dễ dùng nhất'. Quy trình sáu bước:

### Bước 1 — Phân nhóm người dùng và công việc

Xác định ai sử dụng, thiết bị nào, từ đâu, tần suất đăng nhập, công việc khẩn cấp hay không, cần truy cập khi đi công tác/mất sóng hay không và người dùng có lựa chọn công cụ trợ năng nào. Không cần hỏi hay lưu tình trạng y tế cụ thể để nhận biết những rào cản sản phẩm cần khắc phục.

### Bước 2 — Đặt ngưỡng bảo đảm bắt buộc

Từ mức tác động và nghĩa vụ áp dụng, xác định AAL hoặc các đặc tính bắt buộc, ví dụ **phishing-resistant**, **user verification**, khóa không export được và yêu cầu kiểm định ở một số trường hợp. Nêu rõ ngưỡng áp dụng cho *người dùng/giao dịch nào*, không áp một nhãn tùy tiện cho cả dịch vụ.

### Bước 3 — Lập danh sách phương thức đạt điều kiện

Loại phương thức chưa đáp ứng yêu cầu. Kiểm tra giao thức/cấu hình thực tế, không chỉ tên thương mại. Với FIDO2/WebAuthn, xem khả năng user verification; với khóa phần cứng, xem tính bảo vệ private key và giao thức; với app OTP, xem rủi ro relay, seed và vận hành.

### Bước 4 — Kiểm tra khả dụng và tiếp cận bằng tình huống cụ thể

Đưa mỗi phương thức qua các kịch bản mất sóng, hết pin, không có smartphone, cổng USB không tương thích, thay thiết bị, không dùng được sinh trắc, cần screen reader, mạng IdP lỗi và mất toàn bộ authenticator. **Nếu một nhóm người dùng bắt buộc không có đường hợp lệ, phương thức đó không thể là phương án duy nhất.**

### Bước 5 — Chọn tổ hợp thay vì một phương thức duy nhất

Thường nên đưa ra **một phương thức chính có ma sát thấp** và ít nhất một **backup có bảo đảm tương đương hoặc đủ mức cho quyền được truy cập**. Dự phòng bằng công nghệ khác giúp giảm phụ thuộc chung nhưng không được mở đường downgrade.

### Bước 6 — Kiểm chứng với dữ liệu, ghi rõ các quyết định

Thử nghiệm với nhóm người dùng đại diện, đo kết quả, review rủi ro và cập nhật theo thời gian. Công bố lựa chọn hỗ trợ và hướng dẫn xử lý sự cố ở ngôn ngữ dễ hiểu; tránh buộc người dùng hỏi bộ phận kỹ thuật mỗi khi đổi thiết bị.

## 9. Ma trận chấm điểm **sau khi** qua cổng bảo đảm

Khi nhiều phương thức cùng thỏa **điều kiện tối thiểu**, tổ chức có thể dùng bảng chấm điểm để so sánh mức độ phù hợp. Điểm dưới đây **chỉ là ví dụ minh họa**, không phải điểm chuẩn NIST, WCAG hay số liệu được đo từ người dùng.

Giả sử nhóm cần chọn MFA cho lực lượng làm việc văn phòng và ngoài hiện trường, yêu cầu tối thiểu AAL2 và ưu tiên phương án chống phishing. Tất cả phương thức được đưa vào vòng chấm **đã vượt cổng bảo đảm tương ứng với vai trò**. Chấm 1–5, điểm cao là phù hợp hơn, theo ba tiêu chí vận hành:

| Tiêu chí (trong các phương thức đã đủ mức) | Trọng số minh họa | Ý nghĩa mức 5 |
|---|---:|---|
| Khả dụng trên thiết bị và mạng của nhóm đích | 40% | Hoạt động ổn định trong nhiều kịch bản sử dụng được xác minh |
| Khả năng tiếp cận và mức hỗ trợ công cụ trợ năng | 40% | Nhiều người dùng đa dạng hoàn thành luồng dễ dàng |
| Chi phí cấp phát, hỗ trợ và recovery | 20% | Ít gánh nặng vận hành trong vòng đời |

Điểm ví dụ của **hai phương án đều đã được kiểm tra đáp ứng AAL mục tiêu**:

| Lựa chọn đã qua cổng bảo đảm | Khả dụng (40%) | Tiếp cận (40%) | Vận hành (20%) | Tổng minh họa |
|---|---:|---:|---:|---:|
| Phương án A | 4 | 3 | 4 | **3,6/5** |
| Phương án B | 3 | 5 | 3 | **3,8/5** |

Ví dụ tính cho B: `3 × 0,4 + 5 × 0,4 + 3 × 0,2 = 3,8`. Điểm chỉ có ý nghĩa khi tiêu chí được định nghĩa, người dùng thật được kiểm chứng và **bằng chứng đáp ứng AAL đã được xác minh trước**. Sự khác biệt 0,2 có thể nằm trong sai số đánh giá; đừng suy ra B chắc chắn tốt hơn cho mọi tổ chức.

**Bẫy chấm điểm:** một phương thức không đáp ứng yêu cầu chống phishing **không được lọt vào bảng chỉ vì có điểm tiếp cận cao**. Nếu một nhóm người dùng không thể dùng bất kỳ phương thức nào trong tập đủ điều kiện, nhiệm vụ là **thiết kế lại tập phương án**, không hạ yêu cầu không có phê duyệt.

## 10. Bốn tình huống lựa chọn điển hình

### 10.1. Dịch vụ đông người dùng, thiết bị rất đa dạng

**Bối cảnh:** người dùng truy cập bằng máy tính, smartphone đời mới hoặc cũ; một số không dùng được biometric và một số không sở hữu smartphone. Hệ thống đánh giá các chức năng tài khoản có tác động trung bình, chọn AAL2 làm mục tiêu tham chiếu.

**Hướng lựa chọn:** cung cấp lựa chọn WebAuthn/passkey chống phishing với user verification, hướng dẫn PIN hoặc phương án phi sinh trắc khi cần. Đánh giá thêm lựa chọn phù hợp cho người không có thiết bị tương thích (ví dụ khóa vật lý được hỗ trợ, hoặc hình thức khác thỏa mức bảo đảm theo chính sách); cân nhắc hỗ trợ cấp phát cho nhóm ít điều kiện. Tránh chỉ có một phương thức biometric độc quyền.

**Kiểm chứng:** tỷ lệ đăng ký theo nhóm thiết bị, xác thực qua bàn phím/screen reader, đổi điện thoại, hỗ trợ và chi phí. Phương án khác đủ AAL có thể được dùng dù không cùng công nghệ với passkey; tổ chức phải rõ ràng nếu yêu cầu chống phishing bắt buộc cho mọi lần đăng nhập ở một phân nhóm.

### 10.2. Quản trị viên có quyền tác động diện rộng

**Bối cảnh:** nhân viên có thể cấp quyền đặc biệt, thay cấu hình an ninh hoặc truy cập dữ liệu số lượng lớn. Mức tác động được tổ chức đánh giá cao.

**Hướng lựa chọn:** lấy AAL3 làm **điểm khởi đầu đánh giá** theo khung NIST khi phù hợp; kiểm tra thật sự các yêu cầu về khóa mật mã chống phishing, key không export được, bảo vệ phần cứng, user verification và các điều kiện liên quan. Cấp **hai authenticator đáp ứng chính sách** và kế hoạch recovery được phê duyệt; chuẩn bị thiết bị quản trị, giám sát và quyền tối thiểu.

**Điểm không được bỏ qua:** khóa USB dùng với laptop có cổng không phù hợp, nhân viên có hạn chế vận động hoặc không thể dùng sensor cần **phương án tương đương đủ mức**, không thể chỉ được nhận một OTP email để 'vào tạm'.

### 10.3. Nhân viên hiện trường và môi trường ít sóng

**Bối cảnh:** người dùng di chuyển giữa khu vực có sóng tốt và khu vực mất kết nối di động. Thiết bị đôi khi phải dùng ngoài trời, đeo găng hoặc có pin hạn chế.

**Hướng lựa chọn:** không phụ thuộc hoàn toàn SMS hay push. Xem khả năng dùng app TOTP hoạt động khi thiết bị không có mạng **tại bước tạo mã**, hoặc thiết bị FIDO/token vật lý tương thích và đủ yêu cầu bảo đảm. Kiểm tra đường tới dịch vụ chính vì **authenticator offline không giúp verifier xác minh khi không có kết nối mạng**.

**Kiểm chứng:** thử thiết bị thật, kết nối chập chờn, thời gian thao tác, màn hình dưới ánh sáng mạnh, găng tay, mất thiết bị và khả năng nhận hỗ trợ. Nếu công việc **phải tiếp tục hoàn toàn offline**, cần một mô hình quyền/truy cập offline riêng với giới hạn và đồng bộ có kiểm soát; không tự gắn đó là 'MFA online vẫn hoạt động khi offline'.

### 10.4. Người dùng có nhu cầu tiếp cận khác nhau

**Bối cảnh:** một bộ phận cần screen reader; nhóm khác không thể dùng vân tay, gặp khó khăn khi chép mã hoặc nghe cuộc gọi thoại.

**Hướng lựa chọn:** ưu tiên luồng không buộc tự ghi nhớ/chép OTP, có lựa chọn PIN/user verification theo khả năng; hỗ trợ password manager, autofill, copy–paste, điều hướng bàn phím, hướng dẫn text và phương thức thay thế đủ mức. Mời những nhóm người dùng này **thử trực tiếp** quy trình đăng ký và recovery.

**Điểm không được bỏ qua:** không có 'một phương thức tốt nhất cho mọi dạng khuyết tật'. Việc đưa ra nhiều lựa chọn hợp lệ quan trọng hơn đoán trước điều kiện sức khỏe của người dùng.

## 11. Khi phương thức chính thất bại: kịch bản vận hành phải được thiết kế trước

| Sự cố | Hành động phù hợp | Không nên làm |
|---|---|---|
| Hết pin/mất điện thoại | Dùng backup đã đăng ký, hỗ trợ khôi phục theo mức rủi ro, thu hồi factor cũ | Đổi ngay sang mã email chưa được đánh giá |
| Mất khóa bảo mật | Thu hồi khóa mất, dùng khóa backup, ghi audit và thông báo | Cho nhân viên helpdesk bỏ mọi MFA chỉ qua cuộc gọi |
| Nhà mạng không gửi SMS | Sử dụng phương thức độc lập PSTN nếu được đăng ký và đáp ứng mức | Tắt MFA cho toàn bộ người dùng hoặc gửi mã không giới hạn |
| Trình duyệt không hỗ trợ passkey | Hướng dẫn hệ điều hành/browser tương thích, cung cấp phương thức khác đủ mức | Tự động quay về mật khẩu đơn lẻ cho thao tác đặc quyền |
| Sensor sinh trắc không dùng được | Dùng PIN/activation secret hoặc authenticator phi sinh trắc phù hợp | Ép người dùng cung cấp dữ liệu sinh trắc ở nơi khác |
| IdP ngừng hoạt động | Kích hoạt kế hoạch khôi phục dịch vụ/khả dụng đã kiểm thử, hạn chế thao tác rủi ro cao | Tạo một tài khoản quản trị không bảo vệ và dùng lâu dài |
| Người dùng không biết xử lý | Hướng dẫn dễ hiểu, kênh hỗ trợ tiếp cận được, quy trình xác minh phù hợp | Yêu cầu họ tiết lộ OTP hoặc password cho nhân viên hỗ trợ |

### 11.1. Tài khoản khẩn cấp (break-glass) không phải lỗ hổng được hợp pháp hóa

Một số môi trường quản trị cần cơ chế truy cập khẩn cấp khi hệ thống xác thực chính gặp sự cố. Tài khoản như vậy phải có quyền tối thiểu phù hợp, credential bảo vệ mạnh, phân quyền người được sử dụng, giám sát, thông báo, ghi audit và kiểm thử định kỳ. Nó **không phải lý do** giữ một đường vào bằng mật khẩu yếu hoặc miễn MFA vĩnh viễn.

### 11.2. Đường dự phòng cần ngang mức bảo đảm khi được dùng để truy cập cùng tài nguyên

Nếu dịch vụ buộc AAL3 nhưng khi mất khóa người dùng có thể vào cùng quyền chỉ bằng mật khẩu + SMS, kẻ tấn công sẽ chọn **đường dễ hơn**. Để duy trì mức bảo đảm, phải đánh giá toàn bộ **phương thức được phép dùng trong thực tế**, không chỉ phương thức mặc định trên trang đăng nhập.

Nếu recovery không thể chứng minh AAL yêu cầu ngay tại thời điểm cấp lại, tổ chức cần thiết kế **quy trình khác với quyền/tác vụ giới hạn** cho tới khi người dùng được gắn lại authenticator hợp lệ. Gọi quy trình đó là *khôi phục có kiểm soát*, không khai báo nó là một lần xác thực AAL cao khi chưa đủ yêu cầu.

## 12. Hành trình người dùng: đánh giá hơn một màn hình đăng nhập

Một phương thức cần được kiểm tra trong **toàn vòng đời**:

1. **Mời và đăng ký:** người dùng có hiểu vì sao phải dùng MFA, cần thiết bị gì, chi phí ai chịu? Có thể đăng ký bằng công cụ trợ năng?
2. **Đăng nhập thường ngày:** thao tác có rõ ràng, hợp lý, không yêu cầu tiết lộ bí mật cho người khác?
3. **Đăng nhập ở thiết bị mới:** hệ thống có luồng an toàn, tránh nhầm người đang xác thực và người xác nhận? Có phương án tương thích?
4. **Sự cố ngắn:** không có sóng, sensor lỗi, thông báo chậm; có cách thử lại không tạo spam/phishing fatigue?
5. **Sự cố dài:** mất/đổi thiết bị, cấp lại khóa, quyền và dữ liệu đã đăng ký có thể phục hồi an toàn?
6. **Kết thúc:** thu hồi authenticator khi nhân viên nghỉ việc hoặc mất thiết bị, ngừng phiên, lưu audit đúng thời hạn và bảo vệ quyền riêng tư.

Điểm yếu ở bước (5) có thể khiến phương thức rất mạnh ở bước (2) không còn đáng tin. Trước khi rollout, thiết kế hướng dẫn ngắn cho mọi đường đi và kiểm tra với bộ phận hỗ trợ khách hàng.

## 13. Đo chất lượng sau triển khai, không chỉ đếm số người bật MFA

| Chỉ số | Dùng để hiểu gì? | Cần tránh diễn giải sai |
|---|---|---|
| **Tỷ lệ đăng ký thành công** theo nhóm thiết bị | Ai có thể bắt đầu dùng phương thức | Tỷ lệ cao không chứng minh có khả năng chống phishing |
| **Tỷ lệ hoàn thành đăng nhập** | Đăng nhập thường ngày có khả dụng không | Không tự quy lỗi thất bại cho người dùng |
| **Thời gian hoàn thành p50/p95** | Mức độ thuận tiện và các trường hợp chậm | Không đo riêng trung bình, vì tail latency có thể rất lớn |
| **Tỷ lệ fallback/recovery** | Phương thức chính hay thất bại ở đâu | Tỷ lệ fallback cao có thể là rủi ro downgrade |
| **Yêu cầu hỗ trợ, reset và mất thiết bị** | Gánh nặng vòng đời | Không chỉ giảm số ticket bằng cách cấp quyền dễ dãi |
| **Sự cố chiếm tài khoản và MFA fatigue** | Hiệu quả giảm tấn công thực tế | Cần dữ liệu và bối cảnh, không suy từ tương quan đơn giản |
| **Khả năng hoàn thành bằng công cụ trợ năng** | Mức độ tiếp cận của luồng xác thực | Không chỉ chạy kiểm tra tự động, cần người dùng thực tế |
| **Phụ thuộc nhà cung cấp và số giờ gián đoạn** | Khả năng chịu lỗi hạ tầng | Không gộp mọi sự cố vào 'lỗi OTP' khi nguyên nhân là IdP |

Nên đo bằng **dữ liệu tối thiểu cần thiết**, có phân quyền và thời hạn lưu. Khi muốn phân tích chênh lệch trải nghiệm, ưu tiên kiểm thử tự nguyện/được đồng ý, tránh thu thập đặc điểm nhạy cảm hoặc suy đoán tình trạng sức khỏe của từng tài khoản.

### 13.1. Bộ thử nghiệm thực tế trước khi chấp thuận một phương thức

- **Bảo đảm:** verify user intent, khóa không export khi bắt buộc, chống relay/phishing theo yêu cầu, enrollment không bị chiếm, fallback không yếu hơn.
- **Khả dụng:** thử hai mạng khác nhau, mất sóng, hết pin, mất thiết bị, browser cũ, IdP downtime, hỗ trợ từ xa và khôi phục sau lỗi.
- **Tiếp cận:** kiểm thử bàn phím, screen reader, zoom, các tương tác không đòi nghe, không đòi sinh trắc, nhập/dán OTP, hướng dẫn dễ hiểu và thiết bị hạn chế thao tác.
- **Vận hành:** đo cấp phát khóa/token, chi phí hỗ trợ, thay đổi nhân sự, thu hồi authenticator và giám sát bất thường.

Chỉ coi một đường sử dụng là **đủ đáp ứng** khi nó đã được thử từ lúc enrollment tới login, recovery và revocation. Một sơ đồ kiến trúc đẹp không chứng minh được người dùng thực sự đăng nhập thành công.

## 14. Quy trình rollout và quản lý thay đổi

**Giai đoạn 1 — Khảo sát.** Xác định nhu cầu bảo đảm, nhóm quyền, thiết bị/phần mềm đang dùng, kết nối và các tình huống hạn chế. Chọn user research có sự tham gia của nhóm dễ bị loại trừ.

**Giai đoạn 2 — Thử nhỏ.** Cấp phát phương thức chính và backup đủ mức, kiểm thử đăng ký, các lần login, mất thiết bị, lỗi nhà mạng, compatibility và tiếp cận. Không đánh giá chỉ với nhóm kỹ thuật viên sử dụng thiết bị đời mới.

**Giai đoạn 3 — Mở rộng có hỗ trợ.** Cung cấp tài liệu ngắn, kênh hỗ trợ, hướng dẫn enrollment an toàn, thông báo hạn chuyển đổi; theo dõi người chưa thể đăng ký mà không ép họ dùng phương thức không tương thích.

**Giai đoạn 4 — Kiểm soát đường cũ.** Tắt/giới hạn luồng đăng nhập hoặc API cũ không thực thi MFA thích hợp, bảo vệ self-service reset và theo dõi việc sử dụng fallback. Với PSTN restricted, ghi nhận rủi ro và kế hoạch dịch chuyển theo chính sách.

**Giai đoạn 5 — Đánh giá lại.** Khi AAL mục tiêu, công nghệ, thiết bị hoặc bối cảnh người dùng đổi, đánh giá lại phương thức, chính sách recovery và tài liệu. Dữ liệu trải nghiệm thực tế là cơ sở cho cải tiến, không phải lý do hạ yêu cầu bí mật.

## 15. Những ngộ nhận khiến quyết định sai

| Ngộ nhận | Điều cần hiểu đúng |
|---|---|
| 'Càng nhiều bước càng bảo mật' | Phải xét các yếu tố phân biệt, giao thức, phishing resistance và đường vòng |
| 'Có passkey tức là AAL3' | Cần xem loại khóa, user verification, exportability, phần cứng và yêu cầu chuẩn |
| 'Cùng một điện thoại không phải MFA' | Một multi-factor authenticator có thể chứa hai yếu tố; cần đánh giá common-mode risk |
| 'Token TOTP làm việc offline nghĩa là login offline' | Verifier/IdP cho dịch vụ từ xa vẫn phải kiểm chứng và tạo phiên |
| 'SMS dễ dùng nên phù hợp mọi người' | Sóng, roaming, SIM swap, thính giác, thiết bị và rủi ro restricted thay đổi theo đối tượng |
| 'Cho phép email reset sẽ tăng khả dụng mà không ảnh hưởng an ninh' | Recovery yếu có thể trở thành đường chiếm tài khoản được ưa thích nhất |
| 'Không cho paste OTP an toàn hơn' | Có thể tạo rào cản nhận thức và làm hỏng password manager/assistive flow |
| 'Sinh trắc là bắt buộc khi dùng passkey' | PIN hoặc phương án user verification khác có thể phù hợp; không được ép sinh trắc |
| 'Tất cả người dùng có một phương thức tốt nhất' | Thiết bị, năng lực và bối cảnh khác nhau; cần tập lựa chọn đủ mức |
| 'Đã đạt AAL cao thì không cần kiểm thử truy cập' | Assurance và accessibility là hai trục khác nhau, đều cần bằng chứng |

## 16. Bài tập áp dụng

### Bài tập 1 — Phân biệt ba trục

Một người dùng không nhận được SMS khi đi công tác quốc tế. Mật khẩu và điện thoại đều còn, nhưng số điện thoại không roaming. Hãy phân loại: lỗi thuộc bảo đảm, khả dụng hay tiếp cận? Đề xuất phương án dự phòng **không phụ thuộc nhà mạng** và nêu điều kiện cần xác minh để vẫn giữ mức bảo đảm yêu cầu.

**Đáp án định hướng:** trước hết là **khả dụng** do phụ thuộc PSTN/roaming; có thể xem TOTP hoặc WebAuthn/khóa vật lý phù hợp, nhưng phải kiểm chứng AAL và rủi ro phishing theo chính sách. Không tự bỏ MFA.

### Bài tập 2 — Trường hợp không thể dùng sinh trắc

Một dịch vụ chỉ cho kích hoạt passkey bằng vân tay. Người dùng có hạn chế vận động hoặc sensor không đọc được. Thiết kế thay đổi nào vừa cải thiện tiếp cận vừa không mặc nhiên giảm bảo đảm?

**Đáp án định hướng:** cho dùng **PIN/activation secret phi sinh trắc** trên authenticator phù hợp hoặc phương thức khác đạt mức yêu cầu; kiểm thử bàn phím, screen reader, kích thước mục tiêu chạm và luồng recovery. Không ép thu mẫu sinh trắc.

### Bài tập 3 — Dự phòng làm yếu phương thức chính

Nhân viên quản trị dùng khóa bảo mật có PIN, nhưng có thể yêu cầu bỏ MFA chỉ bằng email gửi helpdesk. Hãy xác định đường chiếm tài khoản, sửa chính sách và mô tả audit/approval cần có.

**Đáp án định hướng:** kẻ tấn công chiếm/giả mạo email → lừa helpdesk → đăng ký authenticator mới. Cần xác minh tăng cường, giới hạn quyền helpdesk, dùng backup đã đăng ký hoặc quy trình recovery chặt với kiểm soát bổ sung, thông báo và thu hồi.

### Bài tập 4 — Tính điểm sau cổng bảo đảm

Giả sử hai phương thức đã được xác minh đạt yêu cầu của một nhóm người dùng. Phương thức A có điểm khả dụng 4, tiếp cận 3, vận hành 4; phương thức B là 3, 5, 3. Dùng trọng số **40%–40%–20%**, tính điểm và giải thích vì sao không thể dùng điểm này để hợp thức hóa phương thức thiếu chống phishing khi chính sách bắt buộc.

**Đáp án:** A = 3,6; B = 3,8. Chấm điểm vận hành chỉ áp dụng **sau** các điều kiện bảo đảm bắt buộc; điểm cao không sửa được lỗi không đạt chuẩn.

### Bài tập 5 — Kiểm thử tiếp cận từ enrollment đến recovery

Thiết kế một bộ kịch bản kiểm tra cho người dùng cần screen reader và người dùng có khó khăn khi chép OTP. Bao gồm đăng ký authenticator, đăng nhập, hết hạn mã, đổi thiết bị và báo mất thiết bị; đề xuất chỉ số đo và thông tin nào **không nên** thu thập.

**Đáp án định hướng:** thử keyboard/screen reader, autofill và paste, text thông báo lỗi, phương thức thay thế đủ AAL, đường hỗ trợ an toàn; đo hoàn thành/thất bại/thời gian/yêu cầu trợ giúp; không thu thập tình trạng sức khỏe hay mẫu biometric nếu không cần thiết và không có cơ sở phù hợp.

### Bài tập 6 — Ra quyết định cho lực lượng hiện trường

Một đơn vị có 60 người làm việc tại khu vực sóng kém, một nửa dùng điện thoại cũ, thường xuyên cần truy cập dữ liệu có mức tác động trung bình. Hãy đề xuất **tập** phương thức chính/dự phòng, chứng cứ cần kiểm tra về AAL2, kịch bản mất mạng và cách hỗ trợ người dùng không có smartphone.

**Gợi ý:** không chọn SMS/push làm con đường duy nhất; kiểm tra phương thức cryptographic hoặc token/OTP phù hợp thiết bị và điều kiện hoạt động, cung cấp lựa chọn phishing-resistant theo khung NIST, bảo đảm có network đến verifier khi cần và thiết kế recovery có kiểm soát. Đánh giá kinh phí cấp phát và khả năng tiếp cận thực tế.

## 17. Checklist trước khi phê duyệt lựa chọn MFA

- [ ] Đã xác định nhóm người dùng, giao dịch được bảo vệ và mức tác động khi xác thực sai.
- [ ] Có ngưỡng bảo đảm/AAL bắt buộc và tài liệu giải thích phương thức đáp ứng ngưỡng đó như thế nào.
- [ ] Phân biệt số thao tác, số thiết bị, họ yếu tố và tính độc lập thực tế.
- [ ] Nếu dùng NIST AAL2, verifier có lựa chọn chống phishing và thỏa các điều kiện kỹ thuật tương ứng; AAL3 phải đáp ứng các yêu cầu chặt hơn.
- [ ] Đã kiểm tra nguy cơ phishing, SIM swap, thiết bị bị chiếm, phiên bị đánh cắp và quy trình recovery yếu.
- [ ] Đã phân tích không có sóng/Internet, hết pin, mất thiết bị, trình duyệt cũ, cổng kết nối, lỗi nhà cung cấp và IdP outage.
- [ ] Đã có phương thức không restricted khi dùng PSTN restricted theo những điều kiện áp dụng.
- [ ] Người dùng có phương án phi sinh trắc và đường thao tác phù hợp screen reader, bàn phím, paste/autofill, ngôn ngữ và nhu cầu sử dụng khác nhau.
- [ ] Quy trình enrollment, backup authenticator, đổi thiết bị, recovery và thu hồi được kiểm thử, không cho bypass yếu hơn yêu cầu.
- [ ] Bảng lựa chọn/chấm điểm chỉ so sánh những phương thức **đã qua cổng bảo đảm**.
- [ ] Đã kiểm thử với người dùng đại diện, gồm nhóm có thể bị loại trừ bởi thiết kế mặc định.
- [ ] Có kế hoạch hỗ trợ, theo dõi gián đoạn, đo tỷ lệ hoàn thành và rà soát định kỳ.
- [ ] Quyết định/ngoại lệ có người chịu trách nhiệm, căn cứ, thời hạn và đánh giá rủi ro tồn dư.

## Tài liệu tham khảo chính thức và thực hành

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu AAL, authenticator, khôi phục, việc dùng PSTN và lưu ý khả dụng.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): điều kiện AAL1/AAL2/AAL3, phishing resistance và key exportability.
- [NIST SP 800-63B-4 — Customer Experience Considerations](https://pages.nist.gov/800-63-4/sp800-63b/customer/): dùng phương án thay thế và giảm rào cản trong vòng đời authenticator.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): phương thức biometric, SMS/voice restricted, out-of-band và replay resistance.
- [W3C — WCAG 2.2, 3.3.8/3.3.9](https://www.w3.org/TR/WCAG22/): yêu cầu Accessible Authentication ở mức AA và AAA.
- [W3C WAI — Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): ví dụ về password manager, copy–paste, OTP và WebAuthn.
- [W3C WAI — Understanding Accessible Authentication (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-enhanced.html): cách giảm gánh nặng nhận thức trong xác thực.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn MFA, tránh downgrade, bảo vệ recovery và xử lý đe dọa.
