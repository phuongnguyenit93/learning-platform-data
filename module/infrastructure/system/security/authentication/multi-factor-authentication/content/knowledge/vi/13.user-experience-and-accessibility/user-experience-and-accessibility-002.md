# Thiết kế MFA cho người dùng có nhu cầu trợ năng

## 1. MFA chỉ an toàn khi người dùng thực sự sử dụng được

Một người dùng khiếm thị nhận được mã OTP trên điện thoại nhưng màn hình nhập mã không đọc được bằng trình đọc màn hình. Một người gặp khó khăn vận động không thể nhấn nút rất nhỏ trên khóa bảo mật. Người khác không nghe được cuộc gọi đọc mã xác thực. Nếu hệ thống chỉ có một con đường đăng nhập, họ có thể mất quyền truy cập hoặc phải nhờ người khác thực hiện MFA hộ — tạo thêm rủi ro lộ thông tin xác thực.

**Khả năng tiếp cận (accessibility)** không có nghĩa bỏ MFA hay cấp ngoại lệ yếu hơn. Mục tiêu là để người dùng có khả năng, thiết bị và hoàn cảnh khác nhau đều có **cách xác thực độc lập, an toàn, dùng được**. Một phương thức thuận tiện với nhóm này có thể là rào cản với nhóm khác.

Bài thuộc chương **Trải nghiệm và khả năng tiếp cận** trong chủ đề **xác thực đa yếu tố (MFA)**. Đây là kiến thức bảo mật chung, **không phụ thuộc ngôn ngữ lập trình, framework hoặc sản phẩm cụ thể**.

Sau bài này, bạn có thể:

- Nhận diện rào cản trong toàn bộ hành trình **đăng ký → đăng nhập → xác thực lại → dự phòng/khôi phục**.
- Chọn phương thức MFA theo **khả năng tiếp cận, mức bảo đảm và tính khả dụng**, thay vì chỉ theo công nghệ phổ biến.
- Hiểu ý nghĩa các tiêu chí **Accessible Authentication** của WCAG 2.2 và mối quan hệ với password manager, copy/paste, OTP, sinh trắc học.
- Thiết kế giao diện và hướng dẫn MFA hoạt động với bàn phím, trình đọc màn hình, phóng to, công cụ nhập liệu hỗ trợ và điều kiện mất kênh liên lạc.
- Lập kiểm thử thực tế và cơ chế dự phòng **không làm suy giảm yêu cầu an ninh**.

## 2. Nhu cầu trợ năng là vấn đề của nhiệm vụ, không phải nhãn người dùng

Không nên suy đoán khả năng của ai chỉ từ một tình trạng sức khỏe hoặc từ thiết bị họ sử dụng. Hãy xem **các thao tác hệ thống bắt buộc người dùng làm** và những rào cản có thể xuất hiện.

| Nhu cầu hoặc hoàn cảnh | Rào cản MFA thường gặp | Hướng thiết kế cần cân nhắc |
|---|---|---|
| **Không nhìn rõ/không dùng màn hình thị giác** | Mã hiển thị dưới dạng ảnh, hướng dẫn chỉ bằng màu, QR không có đường khác | Tương thích trình đọc màn hình; nhãn và thông báo văn bản; cách đăng ký khác ngoài QR |
| **Thị lực thấp, cần phóng to/độ tương phản cao** | Mã hoặc nút nhỏ, bố cục vỡ khi zoom, không thấy phần tử đang focus | Chữ co giãn, tương phản đủ, giao diện reflow, focus rõ |
| **Khó vận động/chạm chính xác** | Bắt thao tác kéo-thả, giữ nút, chạm nhiều vùng nhỏ hoặc chuyển app liên tục | Điều hướng bàn phím/công cụ hỗ trợ, vùng chạm phù hợp, giảm thao tác không cần thiết |
| **Không thể nghe âm thanh** | Chỉ đọc mã qua cuộc gọi thoại hoặc xác nhận bằng âm thanh | Kênh phi âm thanh và authenticator khác đủ mức |
| **Khó ghi nhớ/chép mã, xử lý nhanh hoặc duy trì chú ý** | Phải nhớ chuỗi số qua nhiều màn hình, mã hết hạn quá nhanh, hướng dẫn phức tạp | Hỗ trợ password manager/autofill/paste; từng bước rõ; phương thức không cần chép mã |
| **Khó phát âm hoặc không thể giao tiếp bằng thoại** | Helpdesk chỉ xác minh qua cuộc gọi hoặc đọc mã | Kênh hỗ trợ bằng văn bản hoặc hình thức tiếp cận được với xác minh tương đương |
| **Không có smartphone, thiết bị cũ hoặc mạng kém** | Bắt buộc app di động, nhận SMS/push, hoặc NFC không tương thích | Phương thức phần cứng/thiết bị khác đã đăng ký, thiết kế dự phòng theo phụ thuộc thực tế |
| **Hạn chế tạm thời hoặc tình huống** | Tay bị thương, màn hình vỡ, nơi ồn, đi công tác mất sóng | Lựa chọn thay thế đủ chuẩn và có thể sử dụng ngay |

Nguyên tắc: **cùng một mức bảo vệ, có nhiều cách đạt được** khi chính sách cho phép. Người dùng không cần tiết lộ chẩn đoán, tình trạng sinh trắc hay lý do cá nhân để được chọn một phương thức đã được phê duyệt.

## 3. Tách ba câu hỏi: an toàn, sử dụng được và sẵn sàng

Một phương thức chỉ nên được chấp nhận khi cùng thỏa ba tiêu chí:

1. **Bảo đảm (assurance):** authenticator có đáp ứng mức AAL, yêu cầu chống phishing, chống dùng lại và chính sách của hành động không?
2. **Tiếp cận (accessibility):** người dùng có thực hiện được mọi bước **mà không cần nhờ người khác giữ hoặc tiết lộ bí mật** không?
3. **Khả dụng (availability):** người dùng có thiết bị, kết nối, nguồn điện và đường khôi phục cần thiết khi phương thức chính gặp sự cố không?

Ví dụ, một token TOTP phần cứng không cần smartphone có thể giải quyết vấn đề **khả dụng**, nhưng màn hình nhỏ và mã đổi liên tục lại không phù hợp với một số người dùng. Khóa WebAuthn có thể chống phishing, nhưng cần kiểm tra khả năng sử dụng qua cổng USB/NFC, PIN, thao tác chạm và công cụ hỗ trợ.

```mermaid
flowchart TD
  A[Người dùng cần hoàn thành MFA] --> B{Phương thức có đáp ứng bảo đảm bắt buộc?}
  B -->|Không| C[Không cấp quyền yêu cầu mức đó; tìm phương thức khác đủ mức]
  B -->|Có| D{Người dùng sử dụng được với công cụ/trợ năng của họ?}
  D -->|Không| E[Chọn authenticator hoặc luồng tiếp cận hơn nhưng vẫn đủ mức]
  D -->|Có| F{Thiết bị, mạng và dự phòng có sẵn?}
  F -->|Không| G[Chuẩn bị backup hoặc hỗ trợ recovery an toàn]
  F -->|Có| H[Đăng ký, kiểm tra, vận hành và theo dõi]
  E --> D
  G --> F
```

**Không đồng nhất hai thiết bị với hai yếu tố.** Một multi-factor cryptographic authenticator có thể dùng yếu tố sở hữu cùng PIN/sinh trắc kích hoạt ngay trên một thiết bị. Ngược lại, hai lần nhập mật khẩu không tạo hai loại yếu tố. Khả năng tiếp cận được thiết kế dựa trên **giao thức xác thực thực tế**, không theo số màn hình hay số thông báo.

## 4. WCAG 2.2: Accessible Authentication áp dụng vào MFA ra sao?

**WCAG 2.2** là bộ tiêu chí về khả năng tiếp cận nội dung và giao diện web. Với MFA, cần đặc biệt hiểu hai tiêu chí về xác thực có kiểm tra chức năng nhận thức (*cognitive function test*), ví dụ bắt ghi nhớ mật khẩu, ghi nhớ một chuỗi hoặc giải câu đố:

| Tiêu chí WCAG 2.2 | Cấp độ | Ý nghĩa chính xác |
|---|---|---|
| **3.3.8 Accessible Authentication (Minimum)** | **AA** | Không bắt người dùng vượt một kiểm tra chức năng nhận thức ở bất kỳ bước xác thực nào, **trừ khi** bước đó có một trong: phương thức xác thực thay thế không đòi kiểm tra đó; cơ chế hỗ trợ hoàn thành; nhận diện đối tượng; hoặc nhận diện nội dung cá nhân |
| **3.3.9 Accessible Authentication (Enhanced)** | **AAA** | Điều kiện chặt hơn: nếu có kiểm tra chức năng nhận thức thì phải có **phương thức thay thế** không đòi kiểm tra đó **hoặc cơ chế hỗ trợ** hoàn thành; ngoại lệ nhận diện đối tượng/nội dung cá nhân của 3.3.8 không còn đủ |

Điều này **không đồng nghĩa WCAG cấm mọi mật khẩu hoặc mọi OTP**. Ví dụ, một ô mật khẩu cho phép password manager điền tự động có thể cung cấp *mechanism to assist*; ô OTP hỗ trợ dán mã có thể giảm yêu cầu nhớ và chép thủ công. Tuy nhiên, phải **kiểm thử thực tế** từng bước và cơ chế hỗ trợ, thay vì cho rằng cứ thêm `autocomplete` là toàn bộ quy trình tự động đạt WCAG.

### 4.1. Những tiêu chí WCAG khác cần xem trong luồng MFA

| Tiêu chí | Áp dụng thực tế |
|---|---|
| **2.1.1 Keyboard (A)** | Chọn phương thức, nhập mã, xem lỗi, từ chối push và hoàn tất đăng ký phải dùng được bằng bàn phím hoặc công cụ nhập liệu tương đương; không phụ thuộc thao tác chuột |
| **2.2.1 Timing Adjustable (A)** | Các giới hạn thời gian do nội dung đặt cần được xem theo yêu cầu và **ngoại lệ của tiêu chí**; không tự bỏ hạn mã OTP vì lý do bảo mật |
| **2.4.7 Focus Visible (AA)** và **2.4.11 Focus Not Obscured (Minimum, AA)** | Người dùng thấy phần tử đang thao tác; hộp thoại MFA hoặc thông báo không che mất hoàn toàn mục đang focus |
| **1.3.5 Identify Input Purpose (AA)** | Trường thông tin người dùng thuộc phạm vi tiêu chí có ý nghĩa được xác định bằng chương trình để hỗ trợ tự động điền; khai báo phù hợp từng loại trường |
| **1.4.3 Contrast (Minimum, AA)** và **1.4.11 Non-text Contrast (AA)** | Mã, nhãn, trạng thái, icon, viền focus và nút quan trọng có tương phản đạt yêu cầu áp dụng; không phân biệt thành công/thất bại chỉ bằng màu |
| **1.4.4 Resize Text (AA)** và **1.4.10 Reflow (AA)** | Phóng to chữ và màn hình vẫn đọc/nhập được, không cắt nút Xác nhận hoặc thông báo lỗi |
| **2.5.8 Target Size (Minimum, AA)** | Mục tiêu thao tác có kích thước/khoảng cách phù hợp, xét các ngoại lệ; đặc biệt quan trọng cho Approve, Deny và lựa chọn phương thức |
| **4.1.3 Status Messages (AA)** | Thông báo mã sai, hết hạn, gửi lại, kết quả thành công được công nghệ trợ năng nhận biết mà không bắt người dùng tìm thủ công |

WCAG áp dụng trong ngữ cảnh **nội dung/giao diện web**; việc tuân thủ giao diện không tự chứng minh **mức AAL** hay bảo mật của verifier. Cần kiểm tra **cả WCAG lẫn yêu cầu an ninh xác thực**. Ngoài web, nên áp dụng các nguyên tắc tương ứng cho ứng dụng và thiết bị vật lý.

## 5. Chọn phương thức MFA tiếp cận được mà không hạ bảo đảm

| Phương thức | Lợi ích tiếp cận tiềm năng | Rào cản cần kiểm tra | Điểm bảo mật cần nhớ |
|---|---|---|---|
| **Passkey/WebAuthn trên nền tảng hỗ trợ** | Có thể không cần chép mã; tích hợp cơ chế xác minh người dùng của hệ điều hành | Trình đọc màn hình có đọc được hộp thoại hệ thống? Có PIN thay sinh trắc? Thiết bị có tương thích? | WebAuthn triển khai đúng có khả năng chống phishing; AAL còn tùy loại authenticator và cấu hình |
| **Khóa bảo mật FIDO2 phần cứng** | Không yêu cầu smartphone, có thể chống phishing | Cổng USB/NFC, yêu cầu chạm vật lý, nút nhỏ, thời gian thao tác, PIN | Cần đăng ký khóa dự phòng; không mặc nhiên mọi khóa đạt AAL3 |
| **App TOTP** | Có thể dùng offline để **tạo** mã; một số app hỗ trợ đọc màn hình và sao chép | Mã đổi nhanh, chuyển app, chọn nhầm tài khoản, đồng hồ lệch | OTP nhập tay **không chống phishing** và phải chống replay/đoán mã |
| **Token OTP phần cứng có màn hình** | Không phụ thuộc app điện thoại hoặc mạng để sinh mã | Chữ số nhỏ, thiếu âm thanh/trợ năng, nút khó nhấn, pin | Phần cứng bảo vệ seed không tự chống relay mã |
| **Push MFA có đối chiếu số** | Có thể hiển thị ngữ cảnh rõ, tránh thao tác phê duyệt mù | Phải đọc/chuyển số giữa ứng dụng, timeout, thông báo khó đọc | Number matching giảm fatigue, **không phải phishing-resistant MFA** |
| **SMS/voice OTP** | Có thể hữu ích trong một số điều kiện thiết bị | Không nghe được mã, không có sóng, lệ thuộc số điện thoại, khó chép số | PSTN là phương thức **restricted** trong NIST; không dùng làm đường giảm chuẩn tùy tiện |
| **Sinh trắc làm yếu tố kích hoạt** | Không cần nhớ một PIN trong nhiều trường hợp | Không phải ai cũng dùng được cảm biến; điều kiện thiết bị thay đổi | Cần giải pháp kích hoạt thay thế đủ điều kiện; sinh trắc không phải bí mật có thể thay đơn giản |

**Lựa chọn đúng không phải một công nghệ duy nhất cho tất cả.** Nếu chính sách yêu cầu **phishing-resistant MFA**, hãy cung cấp những phương thức **đều chống phishing và tiếp cận được**, thay vì buộc người cần trợ năng chọn SMS/TOTP để nhận quyền tương đương. Với NIST SP 800-63B-4 (2025), verifier AAL2 phải cung cấp một lựa chọn chống phishing; AAL3 có các yêu cầu cao hơn về phương thức mật mã và khóa.

### 5.1. Phương thức chính và phương thức thay thế phải có giá trị thực tế

Đăng ký hai authenticator nhưng cả hai cùng ở một điện thoại dễ mất không tạo khả dụng độc lập. Một khóa FIDO2 dự phòng được cất riêng có thể phù hợp với người không dùng smartphone; một passkey trên thiết bị khác có thể giúp người gặp khó khăn chép OTP. Tuy nhiên, **passkey đồng bộ trên nhiều thiết bị** có thể vẫn phụ thuộc cùng một tài khoản đồng bộ; cần đánh giá rủi ro chung và đường khôi phục của nhà cung cấp.

## 6. Thiết kế đăng ký (enrollment) tiếp cận được

Người dùng phải **tự đăng ký và xác nhận** authenticator của họ, không cần giao seed, PIN hoặc khóa riêng cho một người hỗ trợ. Một luồng đăng ký tốt thực hiện các bước sau:

1. **Giải thích lựa chọn bằng ngôn ngữ dễ hiểu:** nói rõ cần thiết bị gì, có cần mạng/điện thoại không, thao tác vật lý ra sao và có cách thay thế nào.
2. **Cho chọn phương thức phù hợp trong tập đã được phê duyệt:** không mặc định người có smartphone luôn muốn dùng sinh trắc, hoặc người không có smartphone phải dựa vào SMS.
3. **Bắt đầu từ phiên đủ bảo đảm:** khi gắn thêm authenticator, kiểm tra lại người yêu cầu theo chính sách; không chỉ dựa vào session cookie cũ.
4. **Cung cấp hướng dẫn theo từng bước có thể đọc bằng công nghệ trợ năng:** nhãn rõ, focus hợp lý, tình trạng hoàn tất và nút quay lại/hủy dễ tìm.
5. **Nếu hiển thị QR, có cách tương đương khi không quét được:** ví dụ lựa chọn nhập seed thủ công trong kênh bảo vệ, khi giao thức/phương thức cho phép; không gửi QR/seed lên chat hỗ trợ.
6. **Kiểm tra quyền kiểm soát authenticator mới:** hoàn tất thử thách xác thực trước khi đánh dấu đã đăng ký; thông báo thành công và sự kiện bảo mật qua kênh độc lập.
7. **Mời thử phương thức dự phòng:** xác nhận người dùng thực sự đăng nhập được với phương thức mới trước khi mất thiết bị chính.

```mermaid
flowchart TD
  A[Chọn phương thức MFA trong danh sách đủ chuẩn] --> B[Kiểm tra thiết bị và khả năng tiếp cận]
  B --> C{Người dùng có thể thao tác độc lập?}
  C -->|Không| D[Chọn cách khác đáp ứng cùng yêu cầu bảo đảm]
  D --> B
  C -->|Có| E[Reauth / kiểm tra quyền gắn authenticator]
  E --> F[Đăng ký qua kênh bảo vệ]
  F --> G[Kiểm chứng authenticator mới và trạng thái]
  G --> H[Thông báo độc lập, hướng dẫn backup và thử đăng nhập]
```

Với WebAuthn, luồng đăng ký cần tương tác đúng với **hộp thoại của trình duyệt/hệ điều hành**; dịch vụ không nên dựng một giao diện giả rồi yêu cầu người dùng đưa PIN khóa hoặc dữ liệu sinh trắc cho website. Với TOTP, QR provisioning có thể chứa **seed bí mật dài hạn**. Chỉ được mở qua kênh đã xác thực và bảo vệ; nếu cần hỗ trợ, hướng dẫn thao tác chứ không yêu cầu người dùng chia sẻ seed.

## 7. OTP: giảm yêu cầu ghi nhớ và chép mã, vẫn giữ giới hạn bảo mật

Mã OTP được tạo theo thời gian (TOTP) thường thay đổi sau một khoảng ngắn, ví dụ 30 giây ở cấu hình phổ biến. Người dùng có thể mất thêm thời gian để đọc bằng trình đọc màn hình, chuyển giữa ứng dụng hoặc nhập bằng công cụ hỗ trợ. Một form chỉ cho gõ từng số thủ công, xóa mã khi bị lỗi và **chặn dán** sẽ tạo rào cản không cần thiết.

### 7.1. Các hành vi nên hỗ trợ

- **Cho phép dán nguyên mã**, kể cả khi giao diện hiển thị nhiều ô; có thể dùng một trường nhập duy nhất có nhãn rõ.
- **Hỗ trợ tự động điền OTP** khi nền tảng có cơ chế đáng tin; không vô hiệu hóa password manager/autofill tùy tiện.
- **Không bắt nhớ mã** từ màn hình này sang màn hình khác nếu có thể dùng copy/paste hoặc phương thức khác không cần chép.
- Hiển thị thông tin **mã đang chờ, mã hết hạn, số lần còn được thử** theo chính sách, dùng văn bản rõ và thông báo cho công nghệ trợ năng.
- Khi mã hết hạn, giữ người dùng trong **luồng an toàn có thể bắt đầu lại**, không xóa toàn bộ tiến trình mà không giải thích.
- Tránh ô nhập tự nhảy focus bất ngờ, ngăn phím Backspace hoạt động không đoán được hoặc làm rối thứ tự đọc màn hình.

```text
Ví dụ hướng dẫn tốt:

Tiêu đề: Nhập mã xác thực
Mô tả: Mở ứng dụng xác thực đã đăng ký và nhập mã đang hiển thị.
Trường nhập: Mã xác thực (6 chữ số)
Trợ giúp: Có thể dán mã hoặc sử dụng tính năng tự động điền.
Lỗi: Mã không hợp lệ hoặc đã hết hạn. Kiểm tra ứng dụng và thử mã mới.
Lựa chọn khác: Dùng phương thức xác thực khác đã đăng ký.

Mã và nhãn trong ví dụ chỉ minh họa giao diện.
```

**Không giải quyết khả năng tiếp cận bằng cách để OTP sống vô hạn.** Verifier vẫn cần giới hạn thời hạn, giới hạn thử và ngăn chấp nhận lại một mã đã dùng. Nếu người dùng không thể hoàn tất trong thời gian hợp lệ, cân nhắc phương thức **không yêu cầu chép mã**, chẳng hạn WebAuthn phù hợp, hoặc điều chỉnh cửa sổ xác minh **trong giới hạn được đánh giá rủi ro**. Không tự biến một OTP ngắn thành mã dùng nhiều lần để tiện nhập.

### 7.2. Đồng hồ đếm ngược và thông báo thay đổi mã

Đồng hồ đếm mỗi giây có thể khiến trình đọc màn hình liên tục thông báo, che mất hướng dẫn chính. Ưu tiên báo thay đổi **có ý nghĩa** như mã sắp hết hạn, không tạo vùng live liên tục phát lại từng giây. Bảo đảm focus không bị giật về đầu form khi mã đổi. Nếu yêu cầu gửi lại mã, phải giải thích **mã nào còn hiệu lực** mà không để kẻ tấn công gửi yêu cầu không giới hạn.

## 8. Passkey, khóa bảo mật và sinh trắc: linh hoạt trong cùng mức bảo đảm

WebAuthn/FIDO2 có thể giảm thao tác sao chép mã và chống phishing khi triển khai đúng. Nhưng giao diện thường có phần do **hệ điều hành, trình duyệt, authenticator** kiểm soát. Do đó, nhóm thiết kế phải kiểm thử **toàn bộ trải nghiệm qua các thành phần**, không chỉ màn hình riêng của website.

Kiểm tra tối thiểu:

- Hộp thoại chọn passkey hoặc khóa được **trình đọc màn hình** đọc đúng, có thứ tự focus, thông báo thất bại và lối quay lại.
- Người dùng có thể chọn **PIN thay vì sinh trắc**, hoặc chọn authenticator khác đủ mức nếu không dùng được cảm biến, theo khả năng và chính sách thực tế.
- Nếu cần chạm khóa vật lý, vị trí cảm biến/nút, thời gian phản hồi và cách kết nối **không gây rào cản không thể vượt qua**; cân nhắc thiết bị có hình thức khác.
- Nếu phải quét mã QR để đăng nhập qua thiết bị khác, có phương án khác khi người dùng không thể quét hoặc không thể sử dụng hai thiết bị.
- Khi khóa mất/hỏng, có backup đã đăng ký hoặc account recovery phù hợp, **không cấp quyền cùng mức bằng đường yếu hơn chỉ vì thiết bị không dùng được**.

**Sinh trắc không phải yêu cầu bắt buộc của mọi MFA.** Trong nhiều multi-factor authenticator, một **activation secret (PIN)** có thể là lựa chọn thay thế theo điều kiện chuẩn. Tuy nhiên, không suy rằng bất kỳ PIN hay passkey nào cũng đạt AAL3: cần đánh giá bảo vệ private key, khả năng xuất khóa, phần cứng và các yêu cầu khác của NIST SP 800-63B-4.

## 9. Push MFA: ngữ cảnh dễ hiểu và nút từ chối tiếp cận được

Một thông báo push chỉ hỏi **Approve/Deny** vừa tạo nguy cơ *MFA fatigue* vừa dễ gây thao tác nhầm. Với người sử dụng trình đọc màn hình hoặc điều khiển bằng giọng nói, một yêu cầu lạ có thể bị đọc không đầy đủ hoặc nút Chấp thuận ở vị trí khó phân biệt.

Hãy thiết kế để người dùng biết rõ:

1. **Tôi có chủ động bắt đầu đăng nhập/thao tác này không?** Nếu không, từ chối và báo cáo.
2. **Đây là dịch vụ/tài khoản/thao tác nào?** Thông tin phải dễ đọc; không chỉ dùng icon hoặc màu.
3. **Tôi đang xác nhận bằng phương thức nào?** Nếu phải nhập số đối chiếu, hướng dẫn nguồn số ở **phiên đăng nhập do chính mình mở**.
4. **Làm sao từ chối?** Nút **Từ chối / Tôi không yêu cầu** rõ ràng, kích thước phù hợp, không đặt quá sát Approve.
5. **Nếu không thể thao tác push?** Có lựa chọn authenticator khác đã đăng ký và đủ mức.

**Number matching** giúp chống kiểu nhấn Approve vô thức nhưng **không tự chống phishing thời gian thực**: kẻ tấn công có thể lừa người dùng nhập số từ phiên của kẻ tấn công. Theo NIST SP 800-63B-4 (2025), khi dùng mô hình out-of-band tương ứng, cần **chuyển bí mật từ kênh chính sang kênh phụ**; chỉ hiển thị hai số giống nhau rồi hỏi có khớp không không phải cách đáp ứng yêu cầu chuyển bí mật của chuẩn. Giao diện cần vừa tiếp cận được vừa đảm bảo **bằng chứng được verifier kiểm chứng**.

Nếu một người không thể đọc/chuyển số trong thời hạn cho phép, cung cấp cách khác **đủ bảo đảm**, không bật chế độ tự động Approve. Giới hạn tần suất gửi push ở phía dịch vụ để người dùng không phải chịu áp lực thông báo dồn dập.

## 10. Trạng thái, lỗi và thông báo: thiết kế cho cả người dùng lẫn trợ năng

Luồng MFA thường xảy ra trong thời điểm người dùng muốn hoàn thành công việc nhanh. Thông báo mơ hồ hoặc focus sai có thể gây thử lại liên tục, khóa tài khoản hoặc khiến họ làm theo liên kết hỗ trợ giả.

| Tình huống | Thông báo/hành vi nên có | Cần tránh |
|---|---|---|
| Đang chờ xác thực | Nêu chính xác bước hiện tại, phương thức được chọn và lối hủy | Chỉ có biểu tượng quay không nhãn |
| Mã sai hoặc hết hạn | Nêu rằng mã không hợp lệ/hết hạn, chỉ cách thử mã mới, thông báo lỗi cho trợ năng | Xóa form âm thầm, đổi focus bất ngờ, tiết lộ thông tin tài khoản quá mức |
| Không nhận SMS/push | Giải thích kiểm tra kết nối và **phương thức khác đã đăng ký** | Gửi lại vô hạn hoặc tự đổi sang kênh yếu |
| Khóa bảo mật không phản hồi | Cung cấp cách kiểm tra kết nối, thoát hộp thoại hoặc chọn phương thức khác | Treo màn hình và bắt khởi động lại toàn bộ không lý do |
| Người dùng từ chối push lạ | Xác nhận đã từ chối, hướng dẫn báo cáo qua kênh tin cậy | Yêu cầu Approve để dừng thông báo |
| Bước xác thực thành công | Thông báo dễ nhận biết và chuyển focus/điều hướng có thể dự đoán | Chỉ đổi màu nút, không có trạng thái văn bản |

**Đừng thiết kế lỗi gây lộ trạng thái tài khoản cho người chưa xác thực.** Lỗi cần đủ rõ để người dùng hành động, nhưng không nhất thiết tiết lộ username tồn tại, danh sách thiết bị đã đăng ký hoặc yếu tố nào còn hoạt động. Đây là điểm phải cân bằng giữa **khả năng hiểu được** và **chống liệt kê tài khoản**.

### 10.1. Quy tắc thao tác nhất quán

- Mỗi nút, ô nhập, liên kết có **tên truy cập được**; thứ tự focus đi cùng thứ tự đọc và thao tác.
- Không dùng thông báo chỉ xuất hiện khi rê chuột hoặc chỉ đọc khi nhìn màn hình.
- Tránh CAPTCHA hình ảnh/âm thanh làm chốt duy nhất; đánh giá lựa chọn chống bot không bắt người dùng vượt bài kiểm tra nhận thức khó tiếp cận.
- Khi xuất hiện hộp thoại MFA, quản lý focus hợp lý, trả focus về vị trí trước đó khi đóng; không khóa bàn phím vào vùng không thoát được.
- Không cấm dán mật khẩu hoặc mã OTP. Việc dán **không tự làm hệ thống mất MFA**; verifier vẫn chịu trách nhiệm kiểm chứng, giới hạn thử và chống dùng lại.

## 11. Khôi phục tài khoản và hỗ trợ cũng phải tiếp cận được

Một người không thể dùng phương thức chính có thể mất điện thoại, quên PIN hoặc không thao tác được phần cứng. **Authenticator dự phòng đã đăng ký** và **account recovery** là hai cơ chế khác nhau:

| Trường hợp | Đường hợp lý | Ranh giới bảo mật |
|---|---|---|
| Còn khóa/passkey/TOTP khác đã đăng ký, đủ mức | Dùng phương thức thay thế để đăng nhập | Không cần cấp quyền bằng recovery yếu hơn |
| Không còn authenticator nào đủ mức | Dùng **quy trình account recovery** theo chính sách IAL/AAL | Recovery không tự biến email/đường hỗ trợ thành MFA AAL cao |
| Không thể gọi điện hỗ trợ hoặc nghe mã thoại | Dùng kênh hỗ trợ văn bản/trực tiếp khác đã được bảo vệ | Không bỏ bước xác minh vì đổi hình thức liên hệ |
| Không thể đến văn phòng hoặc điểm hỗ trợ | Xem các hình thức recovery từ xa được **chuẩn/chính sách cho phép** | Không hứa một phương án từ xa sẽ đủ cho mọi tài khoản AAL3/IAL3 |
| Mất thiết bị có dấu hiệu bị trộm | Có đường **báo mất/đình chỉ** riêng ngay khi nhận tin | Báo mất để khóa thiết bị không đồng nghĩa đã được cấp lại toàn quyền |

NIST SP 800-63B-4 mô tả saved/issued recovery codes, recovery contacts và repeated identity proofing khi phù hợp. **Tổ hợp bằng chứng cần thiết phụ thuộc AAL/IAL**, không thể áp một mã email duy nhất cho mọi tài khoản. Khi thiết kế trợ năng cho recovery, hãy cho người dùng lựa chọn cách **tương tác** với quy trình hợp lệ (văn bản, công nghệ hỗ trợ, phương tiện thay thế) mà **không hạ tiêu chuẩn chứng minh quyền kiểm soát**.

Đội hỗ trợ không nên yêu cầu người dùng đọc OTP, PIN, seed TOTP hoặc recovery code qua cuộc gọi/chat. Hướng dẫn họ nhập bí mật trên **giao diện tin cậy** và ghi nhận kết quả kiểm chứng, không lưu bí mật vào ticket. Việc thêm authenticator mới phải được bảo vệ và thông báo qua kênh độc lập để chủ tài khoản phát hiện đăng ký trái phép.

## 12. Bốn kịch bản thiết kế và phương án phù hợp

### Kịch bản A — Người dùng không nhìn được QR và mã số

Trang đăng ký TOTP chỉ có ảnh QR, không có hướng dẫn văn bản. Khi đăng nhập, sáu ô mã không có nhãn, trình đọc màn hình chỉ thông báo “edit text”.

**Cải thiện:** cung cấp hướng dẫn được đọc bằng trợ năng và **đường nhập thủ công** của quy trình TOTP khi được hỗ trợ; bảo vệ seed như bí mật thật, không nhờ helpdesk nhìn/chép mã hộ. Tại form OTP, dùng một ô có nhãn rõ, hỗ trợ dán/autofill và phản hồi lỗi có thể nghe được. Nếu chuyển qua app TOTP vẫn khó thao tác, đề xuất WebAuthn/phương thức khác **đáp ứng chính sách**.

### Kịch bản B — Người dùng không thể sử dụng cảm biến sinh trắc

Ứng dụng yêu cầu chạm vân tay để mở passkey, nhưng người dùng không thể dùng cảm biến hoặc cảm biến thường xuyên lỗi.

**Cải thiện:** khi authenticator/hệ điều hành hỗ trợ, cho dùng **PIN hoặc activation secret** đáp ứng yêu cầu xác minh người dùng; hoặc đăng ký authenticator khác đủ mức. Không yêu cầu người dùng chứng minh tình trạng sức khỏe để được chọn phương thức khác. Kiểm tra **AAL thực tế** thay vì mặc định PIN thay sinh trắc luôn tương đương mọi cấu hình.

### Kịch bản C — Người dùng không nghe được voice OTP

Tài khoản chỉ cho xác thực thứ hai bằng cuộc gọi điện thoại. Người dùng không nghe được nội dung cuộc gọi và bị khóa khỏi tài khoản.

**Cải thiện:** cung cấp lựa chọn khác được phê duyệt như passkey/khóa bảo mật hoặc phương thức OTP tiếp cận được, **đăng ký trước khi xảy ra sự cố** khi có thể. Không coi nhờ người khác nghe và đọc lại mã là cơ chế MFA an toàn. PSTN còn là phương thức **restricted** theo NIST, nên cần đánh giá rủi ro thay vì coi thoại là giải pháp bao trùm.

### Kịch bản D — Người dùng thao tác chậm và bị hết hạn TOTP

Người dùng phải chuyển qua lại giữa hai ứng dụng, nhập sáu chữ số bằng công cụ hỗ trợ vận động; sau mỗi lần chuyển, mã lại hết hạn.

**Cải thiện:** cho dán hoặc tự điền mã, cung cấp thông báo trạng thái rõ, không tự xóa nội dung không cần thiết; thử phương thức WebAuthn không phải chép số nếu dùng được. Verifier vẫn giới hạn hiệu lực và chống replay, **không tăng thời hạn tùy tiện**. Kiểm thử với công cụ trợ năng thực tế để chọn giải pháp giải quyết đúng rào cản.

## 13. Bộ kiểm thử tiếp cận và an ninh cho toàn bộ hành trình

Chỉ dùng **tài khoản thử nghiệm và môi trường được phép**, kết hợp kiểm thử tự động với **người sử dụng công nghệ trợ năng thực tế**. Quét WCAG tự động không phát hiện hết lỗi focus, thời gian, thông báo hoặc cách người dùng hiểu yêu cầu MFA.

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Đăng ký MFA chỉ bằng bàn phím | Chọn, bắt đầu, hoàn tất, hủy đều dùng được; focus rõ và không bị mắc kẹt |
| Dùng trình đọc màn hình trên web/mobile hỗ trợ | Tiêu đề, ô nhập, lỗi, trạng thái, nút từ chối/đổi phương thức có tên và thứ tự hợp lý |
| Phóng to chữ/zoom, màn hình hẹp, độ tương phản cao | Không che nút xác nhận hoặc mất nội dung; trạng thái không chỉ thể hiện bằng màu |
| Dán nguyên OTP sáu chữ số | Mã được nhận đúng và xác minh theo verifier, không bị chia ô sai hoặc cấm paste |
| Thử mã OTP chậm/hết hạn | Thông báo dễ hiểu và khởi động lại an toàn; mã hết hạn không được chấp nhận sai |
| Tắt/không dùng sinh trắc, chọn PIN hay phương thức khác | Có đường thay thế **đủ mức**, không tiết lộ bí mật lên giao diện không tin cậy |
| Không có smartphone hoặc voice OTP | Vẫn có lựa chọn đã đăng ký và phù hợp với AAL của tài nguyên |
| Đăng nhập khi push không tới | Có phương thức khác phù hợp; không tự bỏ MFA |
| Nhận push lạ hoặc số đối chiếu sai | Người dùng từ chối/báo cáo được; hệ thống không cấp phiên trái phép |
| Mất khóa chính, còn khóa dự phòng | Dùng backup hợp lệ; thu hồi khóa mất, đăng ký lại an toàn |
| Mất tất cả authenticator | Recovery có xác minh theo IAL/AAL, hỗ trợ tiếp cận được, không có bypass qua helpdesk |
| API nhận request khi MFA còn chờ | Từ chối quyền riêng; giao diện tiếp cận không làm yếu kiểm soát phía server |
| Trợ năng hiển thị lỗi thử sai/replay | Người dùng được phản hồi phù hợp; mã đã dùng không được xác minh lại |

### 13.1. Kết hợp thiết bị và công cụ kiểm thử

Nên thử tối thiểu các nhóm sử dụng phù hợp với sản phẩm: **bàn phím không chuột**, trình đọc màn hình (ví dụ NVDA/VoiceOver/TalkBack nếu nền tảng hỗ trợ), **phóng to/zoom và reflow**, độ tương phản cao, điều khiển giọng nói hoặc thiết bị chuyển mạch, hỗ trợ nhập liệu và **thiết bị có kết nối hạn chế**. Không bắt mọi người tham gia thử nghiệm phải công khai tình trạng sức khỏe. Hãy kiểm tra họ **hoàn thành nhiệm vụ độc lập được không**, chứ không chỉ trả lời câu hỏi “có nhìn thấy nút không?”.

Các chỉ số nên theo dõi theo cách tôn trọng quyền riêng tư: tỷ lệ hoàn tất theo phương thức, số lần phải thử lại, thời gian hoàn thành, thất bại do timeout, mức dùng backup/recovery, phản ánh từ hỗ trợ và sự cố an ninh. Tránh thu thập/ghép dữ liệu sức khỏe để phân nhóm người dùng nếu không có cơ sở và nhu cầu chính đáng.

## 14. Sai lầm phổ biến và nguyên tắc sửa

| Sai lầm | Vì sao không đạt mục tiêu | Cách sửa |
|---|---|---|
| “Mọi người đều phải dùng smartphone và dấu vân tay” | Không phù hợp mọi khả năng, thiết bị và điều kiện | Cung cấp tập authenticator đủ chuẩn, gồm lựa chọn phi sinh trắc khi thích hợp |
| “Có MFA là tốt, accessibility là phần riêng” | Người dùng bị loại trừ hoặc phải nhờ người khác thao tác | Thiết kế khả năng tiếp cận xuyên enrollment, login, step-up và recovery |
| “OTP bảo mật hơn khi cấm paste” | Tăng gánh nặng ghi nhớ/chép mã, không tự chống phishing | Cho paste/autofill, vẫn giữ kiểm tra server và giới hạn thử |
| “Mã cứ hết hạn thì kéo dài vô thời hạn” | Tăng cửa sổ đoán/relay và làm hỏng tính một lần | Giữ giới hạn hợp lý, chuyển sang phương thức phù hợp hơn |
| “Hai ô giống số rồi nhấn Approve là chống phishing” | Number matching không ràng buộc origin mật mã | Dùng WebAuthn/FIDO2 khi yêu cầu chống phishing, thiết kế push đúng quy trình |
| “Người không dùng được khóa thì tắt MFA cho họ” | Tạo đường downgrade dễ bị tấn công | Cung cấp lựa chọn **tương đương mức bảo đảm** và recovery bảo vệ riêng |
| “Chỉ kiểm thử màn hình đăng nhập” | Bỏ lỗi đăng ký, timeout, reset, thay yếu tố và SSO | Kiểm thử **toàn hành trình**, gồm nhánh thất bại và trợ năng |
| “Trình quét WCAG báo đạt nên đã an toàn” | WCAG và AAL đánh giá hai thuộc tính khác nhau | Kiểm thử cả accessibility lẫn bảo mật, giao thức và quyền |
| “Đường helpdesk cho nhu cầu trợ năng không cần xác minh” | Kẻ tấn công có thể mạo danh để gỡ MFA | Giữ yêu cầu xác minh, đa dạng cách tương tác tiếp cận được |

## 15. Bài tập tự đánh giá

### Bài 1 — Đường đăng nhập chỉ có QR

Một dịch vụ cho người dùng đăng ký TOTP bằng cách quét QR, không có lựa chọn khác. Người dùng không thể dùng camera hoặc đọc mã trên màn hình. Bạn sẽ đề xuất thay đổi nào **mà không làm lộ seed**?

**Đáp án định hướng:** thêm hướng dẫn có thể đọc bằng công nghệ trợ năng; nếu giao thức hỗ trợ, cho nhập seed thủ công qua kênh được bảo vệ; cung cấp authenticator khác đủ AAL nếu TOTP không phù hợp. Không chụp QR/seed gửi cho helpdesk.

### Bài 2 — Cấm copy/paste OTP

Một đội sản phẩm cấm dán OTP vì nghĩ điều này ngăn kẻ xấu dùng mã bị lấy cắp. Hãy giải thích tác động lên khả năng tiếp cận và vì sao biện pháp đó không chặn phishing thời gian thực.

**Đáp án:** cấm paste làm khó người dùng cần công cụ trợ năng hoặc khó ghi nhớ/chép mã. Kẻ tấn công vẫn có thể nhập/chuyển tiếp OTP thủ công. Bảo vệ phải dựa vào chống replay, rate limit, kênh tin cậy và phương thức chống phishing khi cần.

### Bài 3 — Sinh trắc không dùng được

Hệ thống yêu cầu mọi người dùng passkey xác minh bằng vân tay. Người dùng không thể dùng cảm biến. Hãy nêu lựa chọn vừa tiếp cận được vừa giữ mức bảo đảm.

**Đáp án:** hỗ trợ PIN/activation secret nếu authenticator cho phép và đáp ứng chính sách, hoặc authenticator khác đã được phê duyệt; kiểm tra user verification thực tế và AAL thay vì mặc định mọi PIN tương đương.

### Bài 4 — Push number matching trong điều kiện dùng trình đọc màn hình

Người dùng nhận push có hai nút đặt sát nhau, số đối chiếu chỉ xuất hiện như ảnh và tự hết hạn rất nhanh. Nêu ít nhất ba vấn đề cùng hướng xử lý.

**Đáp án:** số cần có biểu diễn văn bản tiếp cận được; nút đủ lớn, nhãn rõ và focus dễ dự đoán; giảm thao tác khó và thử với trình đọc màn hình; cung cấp phương thức khác đủ mức khi không thể hoàn thành, vẫn giữ giới hạn và chống spam push.

### Bài 5 — Khôi phục khi không thể gọi điện

Một người mất điện thoại và không thể sử dụng kênh hỗ trợ thoại. Hệ thống cho phép helpdesk nhận email rồi tắt MFA ngay. Lỗi bảo mật là gì? Bạn thay bằng quy trình nào?

**Đáp án:** email không tự chứng minh đủ quyền kiểm soát tài khoản; một yêu cầu trợ năng không phải lý do bỏ xác minh. Cần kênh hỗ trợ bằng văn bản/đường tương tác tiếp cận được, kiểm tra bằng chứng recovery theo IAL/AAL, gắn authenticator mới và thông báo độc lập.

### Bài 6 — Lựa chọn ba trục

Một nhân viên không có smartphone, thường làm ở nơi mạng di động kém và cần MFA chống phishing. Hãy so sánh SMS, token TOTP phần cứng và khóa FIDO2 tương thích thiết bị của họ.

**Đáp án:** SMS phụ thuộc PSTN và không chống phishing; token TOTP không cần mạng để tạo mã nhưng OTP nhập tay vẫn không chống phishing; khóa FIDO2/WebAuthn có thể đáp ứng chống phishing nếu triển khai đúng và thiết bị/cơ chế kích hoạt tiếp cận được. Đăng ký khóa dự phòng độc lập và đường recovery phù hợp.

## 16. Checklist thiết kế MFA tiếp cận được

- [ ] Phương thức được chọn theo **mức bảo đảm, nhu cầu thao tác và tính khả dụng**, không chỉ theo thiết bị phổ biến.
- [ ] Luồng MFA có thể hoàn tất bằng **bàn phím, trình đọc màn hình, phóng to và công cụ trợ năng** trong phạm vi nền tảng hỗ trợ.
- [ ] Các bước có kiểm tra nhận thức được đánh giá theo **WCAG 2.2 3.3.8 (AA)** và, nếu mục tiêu AAA, **3.3.9**; có cơ chế hỗ trợ hoặc phương thức thay thế thích hợp.
- [ ] Không chặn password manager, tự điền hoặc dán mã OTP khi chúng giúp người dùng hoàn thành luồng.
- [ ] Mã OTP/challenge vẫn có thời hạn, giới hạn thử, chống dùng lại; không giải quyết trợ năng bằng mã sống vô hạn.
- [ ] Màn hình QR, thông báo push, lỗi, timeout, nút Approve/Deny và đổi phương thức có nhãn và tương tác phù hợp.
- [ ] Có phương thức **phi sinh trắc** đủ mức cho người không dùng được cảm biến; không bắt tiết lộ dữ liệu sức khỏe để đổi phương thức.
- [ ] Khi bắt buộc **chống phishing**, mọi đường vào quyền tương ứng phải có phương thức đáp ứng, kể cả dự phòng.
- [ ] Enrollment, thay authenticator, backup và recovery được thiết kế **tiếp cận được và bảo vệ**, không gửi secret qua helpdesk.
- [ ] Có lựa chọn không phụ thuộc smartphone/voice OTP khi nhóm người dùng và chính sách cần.
- [ ] API và verifier chỉ cấp quyền sau khi xác minh đủ MFA, không dựa vào cờ giao diện hoặc ngoại lệ trợ năng.
- [ ] Đã thử toàn hành trình với công nghệ trợ năng, người dùng thực tế và các tình huống hết hạn, mất thiết bị, mạng lỗi.
- [ ] Theo dõi tỷ lệ thất bại, thử lại và phản ánh người dùng, đồng thời tôn trọng riêng tư dữ liệu.

## Tài liệu tham khảo chính thức

- [W3C — WCAG 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication (Minimum/Enhanced), Keyboard, Timing Adjustable, Target Size, Focus, Contrast và Status Messages.
- [W3C — Understanding SC 3.3.8: Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): kiểm tra chức năng nhận thức và các cơ chế hỗ trợ/phương thức thay thế.
- [W3C — Understanding SC 3.3.9: Accessible Authentication (Enhanced)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-enhanced.html): yêu cầu nâng cao đối với xác thực tiếp cận được.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): AAL, user experience, mật mã, OTP, sinh trắc và khôi phục.
- [NIST SP 800-63B-4 — Usability Considerations](https://pages.nist.gov/800-63-4/sp800-63b.html#usability-considerations): thiết kế khả dụng và hỗ trợ người dùng trong xác thực.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn phương thức, giới hạn, chống bypass và recovery.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): đăng ký và sử dụng authenticator mật mã, gồm user presence và user verification.
