# Hành trình đổi phương thức, hết hạn mã và mất kết nối khi đang xác thực

Người dùng nhập đúng mật khẩu, chọn nhận mã OTP qua SMS, nhưng tin nhắn đến chậm. Họ chuyển sang ứng dụng xác thực, rồi ứng dụng thông báo **mã vừa hết hạn**. Cùng lúc, điện thoại mất mạng và yêu cầu push còn đang chờ. Nếu hệ thống chỉ thiết kế cho luồng “nhận mã → nhập đúng → đăng nhập”, người dùng rất dễ bị mắc kẹt, nhấn gửi lại liên tục, vô tình chấp thuận yêu cầu không do mình tạo hoặc bỏ cuộc.

**Trải nghiệm xác thực đa yếu tố (MFA) an toàn** cần bảo vệ cả những thời điểm không thuận lợi: **đổi phương thức**, **hết hạn hoặc không nhận được mã**, **mất kết nối**, **chuyển giữa nhiều thiết bị** và **người dùng cần công nghệ hỗ trợ**. Mục tiêu không phải làm mọi lỗi trở thành đăng nhập thành công, mà là giúp người dùng **biết trạng thái hiện tại, có lựa chọn hợp lệ, không mất dữ liệu cần thiết và không bị dẫn sang đường yếu hơn**.

Bài thuộc chương **Trải nghiệm và khả năng tiếp cận** của kiến thức **bảo mật xác thực đa yếu tố**, áp dụng chung cho mọi hệ thống, không gắn với ngôn ngữ lập trình, framework hay nhà cung cấp.

> **Nguyên tắc:** Khi xác thực gặp trục trặc, hệ thống phải **phục hồi hành trình người dùng**, không tự động **giảm yêu cầu bảo mật**. Chuyển phương thức chỉ được chọn trong tập yếu tố đã đăng ký và được chính sách chấp nhận; nếu không còn yếu tố hợp lệ, cần đi vào **quy trình khôi phục tài khoản riêng**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **chọn lại phương thức MFA**, **gửi lại thử thách**, **thử lại mã**, **hủy yêu cầu** và **khôi phục tài khoản**.
- Mô hình hóa trạng thái của một bước xác thực đang chờ, kể cả **hết hạn, ngắt mạng, đổi thiết bị và người dùng hủy**.
- Xây dựng thông báo **mã hết hạn**, **mã không chính xác**, **không nhận được thông báo** và **đang chờ kết nối** dễ hiểu nhưng không tiết lộ thông tin nhạy cảm.
- Giải thích sự khác nhau giữa **SMS OTP do server phát**, **TOTP tự sinh offline**, **HOTP**, **push/OOB** và **FIDO2/passkey** khi xảy ra sự cố.
- Chỉ ra các điểm cần chống **phishing, replay, thử mã hàng loạt, gửi thông báo dồn dập, hạ phương thức và nhầm phiên**.
- Áp dụng nguyên tắc tiếp cận của **WCAG 2.2**, bao gồm hỗ trợ công cụ quản lý mật khẩu, dán mã, bàn phím, trình đọc màn hình và giới hạn thời gian.
- Viết luồng kiểm thử cho mạng chập chờn, thiết bị mất kết nối, đổi phương thức giữa chừng và người dùng có nhu cầu hỗ trợ tiếp cận.

## 2. Trước hết, phân biệt năm hành động

| Hành động người dùng | Ý nghĩa | Hệ quả bảo mật cần xử lý |
| --- | --- | --- |
| **Thử lại** | Nhập một mã khác hoặc thực hiện lại thao tác trong cùng yêu cầu | Giữ giới hạn thử; không làm mã cũ sống lại |
| **Gửi lại mã/yêu cầu** | Tạo một thử thách mới hoặc gửi lại theo cơ chế của phương thức | Xác định mã nào còn hiệu lực, giới hạn tần suất và chống đua trạng thái |
| **Đổi phương thức** | Chọn một authenticator khác **đã được đăng ký** và nằm trong tập được phép | Ràng buộc cùng account/phiên/mục đích; không tự hạ mức bảo đảm |
| **Hủy xác thực** | Dừng yêu cầu hiện tại, không tiếp tục cấp quyền | Vô hiệu hóa yêu cầu đang chờ và kiểm tra kết quả đến muộn |
| **Khôi phục tài khoản** | Không còn cách dùng một yếu tố hợp lệ; phải chứng minh quyền kiểm soát theo quy trình khác | Không xem như đổi phương thức thông thường; kiểm tra danh tính, liên kết lại yếu tố và quyền |

Ví dụ, lựa chọn **“Dùng khóa bảo mật đã đăng ký”** thay cho SMS là đổi phương thức. Nhưng **“Tôi mất mọi thiết bị, hãy gửi email để tắt MFA”** là một đề nghị **khôi phục** có rủi ro cao, không phải bước chuyển lựa chọn ngang hàng.

## 3. Hành trình chuẩn và điểm đứt gãy

Một luồng có thể gồm:

1. Người dùng nhập định danh và hoàn thành bước xác thực ban đầu nếu chính sách yêu cầu.
2. Dịch vụ xác định **mức bảo đảm và phương thức còn hợp lệ** cho tài khoản/hành động.
3. Người dùng chọn một phương thức được phép, hoặc dịch vụ dùng phương thức ưu tiên đã đăng ký.
4. Verifier tạo yêu cầu đang chờ, gắn **account, session, purpose, authenticator/method, hạn và trạng thái**.
5. Người dùng nhận mã, xác nhận trên thiết bị hoặc thực hiện passkey.
6. Verifier kiểm tra **đúng thử thách, đúng phương tiện, đúng thời gian, chưa dùng lại**.
7. Chỉ khi đạt toàn bộ chính sách, dịch vụ mới hoàn tất xác thực hoặc cho phép hành động.

**Điểm dễ hỏng** nằm ở bước 3–6: người dùng không nhận được thông báo, chọn nhầm thiết bị, thời hạn đã qua, quét QR không mở được, mất mạng sau khi bấm xác nhận, hoặc dùng trình đọc màn hình không biết thông báo lỗi đã thay đổi.

### Bản đồ tình huống

| Sự cố | Trạng thái người dùng cần biết | Lối tiếp tục an toàn |
| --- | --- | --- |
| SMS chưa đến | Đang chờ; có thể gửi lại sau giới hạn | Đợi, gửi lại có kiểm soát hoặc chọn yếu tố khác |
| TOTP không khớp | Mã không còn hợp lệ hoặc sai; không tiết lộ seed | Xem đồng hồ thiết bị, dùng mã hiện tại, thử lại trong giới hạn |
| Push không xuất hiện | Chưa có xác nhận; có thể thiết bị offline | Mở app chính thức/kiểm tra mạng, thử lại hoặc đổi yếu tố |
| Mã vừa hết hạn | Yêu cầu đã hết hiệu lực | Xin thử thách mới, không nhập lại mã cũ |
| Mất mạng khi gửi mã | Kết quả có thể chưa rõ | Kiểm tra trạng thái server, tránh tự tạo nhiều giao dịch |
| Chuyển phương thức | Phương thức cũ không còn là lựa chọn của yêu cầu hiện tại | Thử thách mới gắn cùng mục đích, đúng mức bảo đảm |
| Mất tất cả thiết bị | Không thể hoàn tất MFA thông thường | Quy trình recovery riêng, không tự cấp phiên đầy đủ |

## 4. Máy trạng thái cho một bước MFA

Hệ thống cần một **trạng thái phía verifier** thay vì chỉ dựa vào trang đang mở.

```mermaid
flowchart TD
    A["PRIMARY_STEP_DONE"] --> B["CHOOSE_ALLOWED_FACTOR"]
    B --> C["CHALLENGE_PENDING"]
    C -->|"Bằng chứng hợp lệ"| D["VERIFIED_ONCE"]
    C -->|"Mã sai, còn lượt"| C
    C -->|"Hết hạn"| E["EXPIRED"]
    C -->|"Đổi phương thức"| F["SWITCHING"]
    C -->|"Hủy"| G["CANCELLED"]
    C -->|"Lỗi kết nối"| H["RESULT_UNKNOWN_OR_WAITING"]
    H -->|"Tra trạng thái an toàn"| C
    H -->|"Server đã hoàn tất"| D
    H -->|"Hết hạn / hủy"| E
    F -->|"Yếu tố khác được phép"| B
    E -->|"Tạo thử thách mới có giới hạn"| B
    D --> I{"Đủ policy và đúng mục đích?"}
    I -->|"Có"| J["AUTHENTICATED_OR_AUTHORIZED"]
    I -->|"Không"| K["DENIED_OR_STEP_UP_REQUIRED"]
```

**Trạng thái ngắt mạng ở giao diện không nhất thiết có nghĩa verifier chưa xử lý.** Một phản hồi HTTP bị mất có thể khiến người dùng nhìn thấy “không thành công” dù server đã nhận đúng OTP. Khi kết nối trở lại, nên **đối chiếu trạng thái yêu cầu** thay vì chấp nhận lại cùng mã hoặc cấp nhiều phiên/giao dịch ngoài ý muốn.

### Những thuộc tính cần lưu

```text
request_id          : định danh yêu cầu không mang quyền
account_ref         : tài khoản đã phân giải tại verifier
session_ref         : phiên / bước đăng nhập đang chờ
purpose             : LOGIN hoặc STEP_UP hoặc AUTHORIZE_ACTION
required_assurance  : mức và đặc tính phương thức được yêu cầu
selected_factor_ref : phương tiện hiện được chọn
challenge_ref       : thử thách / OTP transaction hiện hành
expires_at          : thời hạn ở phía server
state               : PENDING / VERIFIED / EXPIRED / CANCELLED...
attempt_budget      : chính sách giới hạn thử tổng thể
```

Đây là **mô hình khái niệm**, không phải định dạng triển khai bắt buộc. Không đưa OTP, seed, mã khôi phục, khóa riêng hoặc session token thật vào log.

## 5. Đổi phương thức giữa chừng: giữ ý định, thay thử thách

Khi người dùng đang chờ SMS nhưng muốn dùng passkey, dịch vụ cần **giữ ngữ cảnh bảo mật quan trọng** và **thay phần phụ thuộc phương thức**.

**Nên giữ:**

- Account/subject và phiên/yêu cầu đang xác thực.
- **Mục đích**: đăng nhập, thêm yếu tố, xác thực lại hay phê duyệt hành động.
- Mức bảo đảm tối thiểu, điều kiện chống phishing/UV nếu chính sách yêu cầu.
- Ngân sách chống lạm dụng áp dụng theo tài khoản và luồng, không được reset vô điều kiện.

**Cần tạo hoặc xử lý lại:**

- Authenticator được chọn và **tập phương thức được phép**.
- Challenge/OTP transaction mới của phương thức mới.
- Hạn, số lần gửi lại, trạng thái và liên hệ với yêu cầu cũ.
- Trạng thái đang chờ của phương thức trước, tránh hai đường cùng tự hoàn tất.

### Quy tắc an toàn

1. Chỉ hiển thị phương thức **đã đăng ký, còn hoạt động, phù hợp mức bảo đảm**.
2. Người dùng chọn phương thức khác từ **giao diện chính thức**; không nhận chỉ thị chuyển phương thức từ tin nhắn lạ.
3. Verifier đánh dấu yêu cầu cũ **không còn được dùng để hoàn tất chính yêu cầu này** và mở thử thách mới.
4. Kết quả đến muộn từ push/SMS cũ phải **không được hoàn tất** yêu cầu đã chuyển, nếu chính sách chỉ cho một thử thách active.
5. Nếu tất cả yếu tố được phép đều không khả dụng, hiển thị **đường recovery** thay vì hạ yêu cầu.
6. Ghi sự kiện chuyển đổi có kiểm toán, tránh lộ toàn bộ danh sách yếu tố cho người chưa được xác thực thích hợp.

**Chuyển phương thức không phải thao tác thêm phương tiện mới.** Đăng ký khóa mới hoặc số điện thoại mới yêu cầu **quy trình liên kết authenticator riêng**, không chỉ chọn trong danh sách ở trang MFA.

## 6. Tính tương đương bảo đảm: lối dự phòng không được yếu hơn chính sách

Một màn hình có thể đặt **“Dùng phương thức khác”** cạnh **“Quên thiết bị?”**, nhưng hai lựa chọn không thể có cùng quyền.

| Chính sách của hành động | Có thể cho chuyển sang | Không được mặc định chấp nhận |
| --- | --- | --- |
| MFA hai yếu tố thông thường | Một authenticator khác đã bind, đạt yêu cầu | Chỉ mật khẩu hoặc câu hỏi bảo mật |
| Yêu cầu **phishing-resistant** | FIDO2/passkey đáp ứng điều kiện hoặc phương thức khác thực sự chống phishing | TOTP/SMS chỉ vì sẵn có |
| Yêu cầu **UV** ở WebAuthn | Credential được verifier kiểm tra UV hợp lệ | Khóa chỉ có UP hoặc “chạm để đồng ý” |
| Xác thực lại để đổi MFA | Yếu tố dự phòng được policy cho phép, đủ mới | Một phiên đã tồn tại lâu hoặc email liên hệ mới |
| Phê duyệt giao dịch cụ thể | Phương thức đạt yêu cầu cộng kiểm tra đúng giao dịch | Một OTP từ yêu cầu đăng nhập khác |

**Một phương thức có thể đạt MFA mà không chống phishing**, như mật khẩu + TOTP, nhưng không thay thế đương nhiên cho chính sách yêu cầu **chống phishing**.

Đối với người không dùng được sinh trắc, **passkey/khóa có PIN** có thể là lựa chọn tương đương nếu đáp ứng yêu cầu. Hỗ trợ khả năng tiếp cận **không có nghĩa phải giảm bảo mật**.

## 7. Thiết kế giao diện chọn và đổi phương thức

Giao diện nên trả lời bốn câu hỏi: **Tôi đang làm gì? Đang chờ ở đâu? Có thể đổi sang gì? Chọn xong thì điều gì xảy ra?**

Đề xuất:

- Hiển thị một tiêu đề theo nhiệm vụ: **“Xác minh để đăng nhập”** hoặc **“Xác minh trước khi đổi email khôi phục”**.
- Mô tả phương thức đang dùng và thiết bị đích ở mức **đã che bớt thông tin**, nếu không gây lộ danh tính.
- Nút **“Dùng phương thức khác”** có nhãn rõ, dùng được bằng bàn phím/trình đọc màn hình.
- Danh sách phương thức chỉ gồm **phương tiện còn được phép**; đặt tên dễ phân biệt: “Khóa bảo mật”, “Ứng dụng tạo mã”, “Điện thoại kết thúc ••42”.
- Khi chọn phương thức mới, thông báo **“Yêu cầu SMS trước đó sẽ không còn dùng cho lượt xác minh này”** nếu đó là chính sách thực tế.
- Không bắt người dùng nhập lại thông tin hồ sơ hoặc nội dung giao dịch **không liên quan** chỉ vì đổi phương thức.
- Có đường **“Hủy xác thực”** rõ ràng và đường **“Tôi không còn phương tiện nào”** dẫn tới recovery chính thức.

### Cẩn trọng với thông tin tài khoản

Trước khi xác minh đủ, việc liệt kê “Bạn đã đăng ký khóa FIDO và số +84…” có thể làm lộ thông tin về tài khoản. Thiết kế cần bảo vệ **chống liệt kê tài khoản** theo ngữ cảnh; chỉ cung cấp chi tiết sau khi luồng đã có mức tin cậy phù hợp.

## 8. Mã OTP hết hạn: giải thích đúng loại thời gian

Một mã OTP có thể hết hạn vì:

- **SMS/push challenge** do verifier phát đã vượt TTL quy định.
- **TOTP** bước thời gian đã chuyển sang khoảng mới.
- **Recovery code hoặc OTP transaction** đã bị sử dụng, hủy hoặc thu hồi.
- **Yêu cầu xác thực** đã hết hạn dù mã người dùng nhập tưởng như đúng.
- Chính sách giới hạn thử hoặc trạng thái tài khoản đã thay đổi.

**Không dùng một thông báo “Sai mã” cho mọi tình huống** nếu có thể cung cấp chẩn đoán an toàn hơn, nhưng cũng không tiết lộ thông tin nội bộ giúp kẻ tấn công đoán mã hoặc dò tài khoản.

### Hành vi khi hết hạn

1. Verifier là nơi **quyết định hiệu lực cuối cùng**, không tin bộ đếm ngược của client.
2. Giao diện giải thích đơn giản: **“Mã này đã hết hiệu lực. Hãy dùng mã hiện tại hoặc yêu cầu mã mới.”**
3. Cho phép hành động tiếp theo phù hợp loại phương thức.
4. Đảm bảo mã cũ **không được chấp nhận sau khi đã hủy/tiêu thụ**.
5. Giữ lại những dữ liệu thao tác không nhạy cảm để người dùng không phải bắt đầu lại toàn bộ hành trình.
6. Tránh tự động gửi mã mới liên tục, gây spam hoặc khóa ngoài ý muốn.

**Thời gian mã** và **thời gian phiên** là hai đồng hồ khác nhau. Một thử thách SMS có thể hết hạn trong khi phiên đang chờ vẫn cho phép chọn phương thức khác.

## 9. “Gửi lại mã” khác nhau tùy phương thức

| Phương thức | Khi người dùng nói “gửi lại” | Điều cần làm |
| --- | --- | --- |
| **OTP do verifier phát qua SMS/thoại** | Phát/gửi lại bí mật cho một yêu cầu | Chính sách rõ về **mã cũ còn hợp lệ hay bị thay thế**, TTL, hạn gửi, one-use |
| **OTP do verifier phát qua email** | Gửi một mã thông điệp tới hộp thư | Đánh giá đúng mục đích; **email không được xem là OOB authenticator theo NIST SP 800-63B-4** |
| **TOTP** | **Không có mã để server gửi lại**; ứng dụng tự tính từ seed và đồng hồ | Hướng dẫn mở ứng dụng lấy mã hiện tại, kiểm tra thời gian đồng bộ |
| **HOTP** | Authenticator tạo mã theo counter, không phải tin nhắn gửi lại | Quản lý cửa sổ counter/resynchronization theo chính sách |
| **Push/OOB** | Có thể tạo yêu cầu push mới | Hủy/giới hạn request cũ, chống push fatigue và xác nhận nhầm |
| **Passkey/WebAuthn** | Có thể tạo **challenge mới** cho nghi thức xác thực | Kiểm tra lại đúng RP/credential/UP/UV và ngữ cảnh; không “gửi OTP” |
| **Recovery code** | Không có thao tác “gửi lại cùng bộ mã” thông thường | Chuyển sang recovery có kiểm soát nếu đã mất bộ mã |

### Chọn một chính sách rõ cho mã do server phát

Ví dụ dễ hiểu và an toàn: khi gửi SMS OTP mới cho **cùng yêu cầu**, verifier **vô hiệu hóa mã SMS cũ**, ghi hạn và chỉ chấp nhận mã mới một lần. Nếu hệ thống dùng chính sách khác, giao diện phải mô tả đúng để không làm người dùng lẫn lộn.

**Lưu ý:** Việc hủy OTP do server phát trong **một yêu cầu** không làm seed TOTP toàn tài khoản tự biến mất. Với TOTP, verifier phải quản lý **cửa sổ thời gian, chống dùng lại mã và giới hạn thử** theo đặc tính riêng.

## 10. TOTP offline: mã vẫn sinh được nhưng không chắc xác minh được

TOTP thường được tạo **ngay trên thiết bị**, kể cả khi điện thoại không có Internet, miễn ứng dụng còn seed và đồng hồ hợp lệ. Tuy nhiên:

- Website/verifier vẫn cần **nhận mã và kiểm tra tại server** để hoàn tất đăng nhập từ xa.
- Đồng hồ thiết bị lệch có thể khiến mã hợp lệ với người dùng nhưng **không khớp cửa sổ** mà verifier chấp nhận.
- TOTP có **cửa sổ hiệu lực**; quá trình sao chép/gõ có thể khiến mã đổi ngay trước khi gửi.
- Mã TOTP có thể bị phishing trong thời gian thực; **không chống phishing theo RP/origin** như WebAuthn.
- Một mã đã chấp nhận trong bước thời gian tương ứng cần được **chống replay**, không cho dùng lại tùy tiện.

### Lời nhắc hữu ích

> **Mã ứng dụng không được chấp nhận.** Hãy mở ứng dụng xác thực và dùng **mã đang hiển thị mới nhất**. Kiểm tra cài đặt ngày giờ tự động của thiết bị. Nếu vẫn không dùng được, chọn **Dùng phương thức khác**.

Không khuyên người dùng **tự thay đổi giờ thủ công** để “khớp mã” hoặc gửi ảnh QR/seed cho bộ phận hỗ trợ. Nếu nhiều người liên tục bị lệch đồng hồ, đội vận hành cần phân tích đồng bộ thời gian và chính sách cửa sổ xác minh; **nới quá rộng cửa sổ** có thể tăng cơ hội thử mã trái phép.

## 11. Push MFA: mất mạng, yêu cầu đến muộn và thông báo dồn dập

Push cần ứng dụng/thiết bị phụ tiếp cận verifier qua một đường phù hợp. Các lý do thất bại:

- Thiết bị tắt mạng, chế độ tiết kiệm pin hoặc hạn chế thông báo nền.
- Điện thoại đổi mạng, roaming hoặc nhà cung cấp push chậm.
- Người dùng đã đăng xuất ứng dụng xác thực hoặc thiết bị không còn được bind.
- Yêu cầu đã hết hạn nhưng thông báo đến **sau đó**.
- Có nhiều yêu cầu push cạnh tranh khiến người dùng không biết yêu cầu nào do mình tạo.

### Thiết kế đúng

1. Ứng dụng chính cho biết **“Đang chờ xác nhận trên thiết bị đã đăng ký”**.
2. Nếu không thấy push, cho phép người dùng **mở ứng dụng bảo mật chính thức** và xem yêu cầu đang chờ nếu cơ chế hỗ trợ.
3. Giới hạn **tần suất và tổng số yêu cầu** để chống *MFA fatigue/push bombing*.
4. Mỗi phản hồi push phải gắn **đúng request, account, authenticator và mục đích**.
5. Không chấp nhận “Approve” cho một yêu cầu **đã hủy, hết hạn hoặc được thay thế**.
6. Nếu chuyển sang phương thức khác, kết quả push cũ **không được hoàn tất** phiên yêu cầu đã chuyển.
7. Cho người dùng **Từ chối/Báo cáo không phải tôi**; kích hoạt xử lý dấu hiệu tấn công.
8. Khi đánh giá tuân thủ OOB, đối chiếu nghi thức cụ thể; **chạm “Đồng ý” chung chung không tự chứng minh chuyển bí mật/ràng buộc yêu cầu đầy đủ**.

**Thông báo nhiều lần không phải dấu hiệu nên bấm chấp thuận cho xong.** Giao diện nên dạy người dùng chỉ xác nhận yêu cầu **họ vừa khởi tạo**.

## 12. Mất kết nối ở thiết bị chính: trạng thái không chắc chắn

Ví dụ người dùng nhập OTP hợp lệ, nhấn **Xác minh**, nhưng Wi-Fi ngắt ngay sau khi request được gửi.

Có hai khả năng:

- Server **chưa nhận** yêu cầu xác minh.
- Server **đã xác minh thành công**, nhưng phản hồi không đến được trình duyệt.

Nếu client tự gửi lại cùng OTP liên tục, có thể gặp kết quả “mã đã dùng” dù **lần đầu đã thành công**. Nếu client tự chuyển sang trạng thái thành công mà không hỏi server, lại tạo nguy cơ **bỏ qua xác minh**.

### Cách xử lý

- Hiển thị thông báo trung tính: **“Kết nối bị gián đoạn. Chưa xác định được kết quả. Chúng tôi sẽ kiểm tra khi có mạng.”**
- Nếu hệ thống có khả năng tra cứu trạng thái yêu cầu an toàn, **đối chiếu trạng thái ở server** khi mạng phục hồi.
- Nếu server báo đã hoàn tất, khôi phục giao diện theo **phiên được server xác nhận**.
- Nếu server báo chưa hoàn tất, người dùng có thể thử lại theo trạng thái thực tế và giới hạn thử.
- Nếu yêu cầu đã hết hạn, cho phép khởi tạo yêu cầu mới phù hợp.
- Không gửi đi gửi lại **hành động nghiệp vụ nhạy cảm** chỉ vì mạng timeout; cần request/transaction ID và cơ chế chống thực thi trùng.

**Phía server luôn là nguồn sự thật.** Giao diện mất mạng không tự tạo bằng chứng xác thực hoặc quyền truy cập.

## 13. Retry, idempotency và yêu cầu đồng thời

Sự cố mạng thường khiến người dùng nhấn **Gửi lại**, **Xác minh** hoặc **Đổi phương thức** nhiều lần. Hệ thống cần quy tắc để các thao tác đồng thời không làm trạng thái rối.

**Ví dụ race condition:**

1. Người dùng đang chờ OTP SMS của yêu cầu A.
2. Họ nhấn **Đổi sang passkey**.
3. Ngay lúc đó SMS A được nhập/auto-fill và gửi xác minh.
4. Yêu cầu passkey B cũng hoàn tất.

Nếu cả A và B đều có thể cấp phiên hoặc phê duyệt giao dịch riêng, có nguy cơ **hai kết quả thành công** hoặc cấp quyền ngoài ý định.

**Biện pháp:**

- Chuyển trạng thái pending → switched/cancelled/verified bằng **thao tác nguyên tử** hoặc cơ chế tương đương.
- Xác định rõ **thử thách đang hoạt động**, không dựa vào thứ tự request tới giao diện.
- Dùng request ID/idempotency key khi phù hợp; khi retry, server có thể trả **trạng thái đã biết** thay vì thực thi lại.
- Khi OTP đã chấp nhận, đánh dấu **đã tiêu thụ** và không nhận replay.
- Bảo vệ cả **cửa sổ gửi lại** lẫn **tổng ngân sách thử sai**, kể cả khi người dùng đổi phương thức.
- Hủy các pending challenge liên quan khi logout, hết hạn phiên hoặc nghi ngờ bị chiếm.

**Không reset bộ đếm thử sai vô hạn khi người dùng chọn phương thức mới.** Một kẻ tấn công có thể lợi dụng chuyển phương thức để nhân số lần đoán nếu giới hạn không được áp dụng ở mức tài khoản/yêu cầu phù hợp.

## 14. Khả năng tiếp cận là một phần của an ninh xác thực

Một thiết kế MFA gây khó cho người sử dụng trình đọc màn hình, người có hạn chế vận động, trí nhớ hoặc khả năng nhìn có thể khiến họ **tránh bật MFA, chia sẻ mã với người khác hoặc phụ thuộc vào một đường recovery yếu**.

Các nhóm nhu cầu cần xét:

- **Thị giác:** người khiếm thị/nhìn kém, phóng đại chữ, tương phản, trình đọc màn hình.
- **Vận động:** khó chạm nút nhỏ, thao tác chính xác, chuyển giữa thiết bị hoặc nhập mã nhanh.
- **Nhận thức/ghi nhớ:** khó nhớ/chép mã, khó giải CAPTCHA, khó theo nhiều bước không rõ.
- **Thính giác:** không thể dựa vào hướng dẫn chỉ bằng cuộc gọi âm thanh.
- **Điều kiện thiết bị/mạng:** không sở hữu smartphone, điện thoại yếu, vùng phủ sóng kém, roaming.
- **Tình huống tạm thời:** tay bị thương, điện thoại hết pin, đổi máy, đi công tác.

**Không mặc định sinh trắc học là phương pháp duy nhất dễ dùng.** Một khóa bảo mật có PIN, passkey với phương thức kích hoạt thay thế hoặc authenticator phần cứng phù hợp có thể đạt yêu cầu mà không đòi một loại cảm biến cụ thể.

## 15. WCAG 2.2: xác thực có thể tiếp cận

WCAG 2.2 đưa ra các tiêu chí về truy cập nội dung web, trong đó có **Accessible Authentication (Minimum), 3.3.8**, và **Accessible Authentication (Enhanced), 3.3.9**.

Các nguyên tắc liên quan:

| Chủ đề | Cách áp dụng trong MFA |
| --- | --- |
| **Không đòi bài kiểm tra trí nhớ bắt buộc khi không có giải pháp hỗ trợ/thay thế** | Cho phép password manager, tự điền/dán mã hoặc phương thức khác phù hợp tiêu chí |
| **Dùng được bằng bàn phím** | Có thể chọn phương thức, nhập OTP, gửi lại và hủy mà không cần chuột |
| **Trình đọc màn hình biết lỗi/trạng thái** | Cập nhật “Mã đã hết hạn” hoặc “Đang chờ” bằng thông báo trạng thái có thể được công nghệ hỗ trợ nhận biết |
| **Nhãn và hướng dẫn rõ** | Ô nhập mã có tên, định dạng, yêu cầu và lỗi gắn đúng trường |
| **Thời gian và chuyển màn hình** | Không gây mất dữ liệu không cần thiết, hướng dẫn khi giới hạn thời gian ảnh hưởng tới thao tác |
| **Phóng to/tương phản/kích thước vùng chạm** | Nút chuyển phương thức và gửi lại đọc, chạm được trên màn hình nhỏ |
| **Không phụ thuộc màu sắc/âm thanh đơn lẻ** | Kết quả xác thực có văn bản rõ và trạng thái không chỉ thể hiện bằng màu/âm báo |

**Cẩn trọng với yêu cầu thời gian:** mã OTP có TTL vì an ninh; WCAG có những điều kiện và ngoại lệ cụ thể đối với giới hạn thời gian. Không mặc định mọi bộ đếm mã đều được miễn mọi tiêu chí, cũng không kéo dài OTP vô hạn để “đạt accessibility”. Thay vào đó, **thiết kế một lối tiếp tục hợp lệ khi hết hạn** và đối chiếu tiêu chí WCAG áp dụng.

Nguồn: [W3C – WCAG 2.2](https://www.w3.org/TR/WCAG22/), đặc biệt 3.3.8, 3.3.9, 2.1.1, 2.2.1, 2.2.6 và 4.1.3.

## 16. Ô nhập OTP: ưu tiên hỗ trợ, không đặt bẫy

Một số giao diện chia mã thành sáu ô nhỏ, chặn dán và đặt đồng hồ đếm ngược rất gắt. Điều đó có thể tạo rào cản **không cần thiết**.

### Khuyến nghị

- Có **nhãn đầy đủ**: “Mã xác minh gồm 6 chữ số” và mô tả phương thức đang dùng.
- Cho phép **dán toàn bộ mã** và tích hợp tự điền khi nền tảng hỗ trợ, với thao tác người dùng thích hợp.
- Có thể dùng **một ô nhập** với hỗ trợ phím số; nếu chia ô phải bảo đảm di chuyển bằng bàn phím, dán mã và trình đọc màn hình hoạt động đúng.
- Không vô hiệu hóa **password manager, copy/paste hoặc công cụ hỗ trợ** một cách tùy tiện.
- Không xóa toàn bộ form/giao dịch khi chỉ có lỗi mã.
- Khi gửi sai, làm rõ trường lỗi và hướng giải quyết; không **đặt lại giới hạn thử sai**.
- Khi OTP hết hạn, cho phép yêu cầu mã mới hoặc đổi phương thức trong policy.

**Tự điền SMS không tự là bằng chứng MFA đủ bảo đảm.** Verifier vẫn phải kiểm tra mã, thời hạn, account, request, one-use và giới hạn thử. Tính năng tự điền còn cần được đánh giá về quyền truy cập tin nhắn và nguy cơ phishing trong bối cảnh cụ thể.

## 17. Đồng hồ và thông báo thời gian cho mọi người

Một đồng hồ đếm ngược chỉ hiển thị bằng màu đỏ hoặc cập nhật mỗi giây có thể gây khó cho người dùng công nghệ hỗ trợ.

**Nên làm:**

- Hiển thị **mốc trạng thái dễ hiểu** như “Mã còn hiệu lực trong khoảng 1 phút” nếu giao diện có đủ dữ liệu, nhưng **server quyết định hạn thực tế**.
- Không yêu cầu người dùng phải quan sát từng giây mới biết làm gì.
- Tránh liên tục phát thông báo từng giây qua trình đọc màn hình; ưu tiên **thông báo ở các mốc hữu ích**, có nội dung ngắn.
- Khi hết hạn, hiển thị hành động tiếp theo **“Lấy mã mới”** hoặc **“Dùng phương thức khác”**.
- Không tự động xóa thông tin không bí mật người dùng đã nhập khi hết hạn.
- Không dùng thay đổi màu hoặc biểu tượng đồng hồ là tín hiệu duy nhất.
- Với thao tác cần thời gian nhiều hơn, cung cấp một **phương thức MFA tương đương** cho phép người dùng hoàn tất trong điều kiện phù hợp, thay vì tự hạ mức bảo đảm.

**Đồng hồ client chỉ hỗ trợ trải nghiệm**, không được tính TTL bảo mật dựa duy nhất vào đồng hồ điện thoại/trình duyệt vốn có thể sai lệch.

## 18. Chuyển giữa ứng dụng và thiết bị: giữ đúng ngữ cảnh

Một số người dùng mở website trên laptop và ứng dụng xác thực trên điện thoại; người khác mở cả hai trên cùng điện thoại rồi **chuyển ứng dụng**.

Rủi ro trải nghiệm:

- Khi quay lại browser, trang **tự tải lại** và xóa yêu cầu đang chờ.
- Deep link mở sai tài khoản hoặc sai phiên.
- Trình duyệt đã đóng tab hoặc hệ điều hành loại ứng dụng khỏi bộ nhớ.
- Một phiên login khác đã mở trên cùng thiết bị; người dùng nhập mã vào nhầm màn hình.
- Thông báo push đến trễ, không còn tương ứng yêu cầu mới.

**Thiết kế phù hợp:**

1. Duy trì **request ID và trạng thái phía server**, không chỉ trong bộ nhớ giao diện.
2. Khi người dùng quay lại, tra trạng thái pending theo phiên hiện tại; nếu hết hạn thì giải thích.
3. Hiển thị **mục đích và dịch vụ** đang được xác thực để người dùng tự đối chiếu.
4. Không tự chấp nhận phản hồi từ một tab/tài khoản khác.
5. Nếu dùng QR/number matching, thực hiện nghi thức được tiêu chuẩn và policy chấp nhận; không coi chỉ “hai thiết bị” là MFA.
6. Có đường thao tác bằng bàn phím hoặc hỗ trợ khác khi việc quét QR không khả thi.

**Cùng thiết bị không nhất thiết có nghĩa thiếu kênh độc lập**, nhưng cần đánh giá mô hình đe dọa và giao thức riêng; một thiết bị bị chiếm quyền có thể là điểm lỗi chung.

## 19. Thông báo lỗi: rõ ràng với người dùng, tiết chế với kẻ tấn công

| Tình huống | Cách diễn đạt nên dùng | Không nên |
| --- | --- | --- |
| OTP sai | “Mã không hợp lệ. Kiểm tra mã đang hiển thị và thử lại.” | Hiển thị số lần còn lại quá chi tiết nếu gây lộ chính sách bảo vệ |
| OTP hết hạn | “Mã đã hết hiệu lực. Hãy dùng mã mới hoặc chọn phương thức khác.” | “Đăng nhập thất bại” không giải thích đường tiếp tục |
| Không nhận SMS | “Tin nhắn có thể đến chậm. Bạn có thể chờ hoặc gửi lại sau khi nút khả dụng.” | Tự gửi 10 SMS liên tiếp |
| Push đến chậm | “Chưa nhận xác nhận. Chỉ chấp thuận yêu cầu do bạn vừa khởi tạo.” | “Cứ bấm đồng ý trên điện thoại” |
| Mất mạng | “Kết nối bị gián đoạn. Kết quả chưa xác định; hãy kết nối lại để kiểm tra.” | Ghi “sai mã” khi server chưa phản hồi |
| Đổi phương thức | “Bạn đang chuyển sang khóa bảo mật. Yêu cầu trước sẽ không còn dùng cho lượt này.” | Giữ đồng thời nhiều thử thách có thể cấp quyền |
| Không có phương thức hợp lệ | “Không thể tiếp tục bằng các phương thức hiện có. Xem cách khôi phục tài khoản.” | Cho nút “Bỏ qua MFA” |
| Quá nhiều thử sai | “Tạm thời chưa thể xác minh. Hãy thử lại theo hướng dẫn hoặc liên hệ hỗ trợ chính thức.” | Tiết lộ chi tiết thuật toán chống đoán |
| Nghi request lạ | “Nếu bạn không bắt đầu đăng nhập này, hãy từ chối và báo cáo.” | Khuyến khích chia sẻ OTP với nhân viên hỗ trợ |

Không nên biến thông báo quá chung thành **mù thông tin** khiến người dùng liên tục thử lại. Nhưng trong giai đoạn chưa đủ xác thực, tránh những thông điệp giúp dò tài khoản hoặc danh sách phương tiện đã đăng ký.

## 20. Chống lạm dụng mà không gây khóa oan

**Khó khăn:** nếu giới hạn quá chặt, người dùng mạng kém dễ bị khóa. Nếu quá lỏng, kẻ tấn công có thể dò OTP, gây spam push hoặc khai thác chuyển phương thức.

Phân tầng biện pháp:

- **Rate limit xác minh mã** ở mức yêu cầu, account và các tín hiệu phù hợp.
- **Giới hạn gửi lại** theo kênh nhận và thời gian, chống spam tới số/email.
- **Giới hạn push** để giảm MFA fatigue.
- **Không reset toàn bộ lỗi thử mã** chỉ vì người dùng đổi phương thức hoặc tải lại trang.
- Cân nhắc thời gian chờ tăng dần khi có hành vi bất thường, nhưng tránh cơ chế mà người lạ có thể dễ dàng gây **khóa vĩnh viễn** tài khoản hợp lệ.
- Có đường **hỗ trợ/khôi phục chính thức** khi bị khóa sai hoặc không còn phương tiện.
- Kiểm tra thay đổi phương thức nhiều lần nhằm né policy, nhưng không tự coi mỗi lần người dùng chọn lại là hành vi xấu.

NIST SP 800-63B-4 và OWASP đều coi **giới hạn thử, bảo vệ OTP, vòng đời authenticator và chống replay** là các thành phần quan trọng. Các ngưỡng số lần cụ thể phải theo **tiêu chuẩn/chính sách được áp dụng**, không suy từ ví dụ UX trong bài.

## 21. Ba tình huống thực tế

### Tình huống A – SMS đến sau khi người dùng đã đổi sang passkey

**Bối cảnh:** người dùng nhập mật khẩu, yêu cầu SMS; sau 40 giây chưa nhận được mã, họ chọn **Dùng passkey**. SMS đến muộn khi WebAuthn đang mở.

**Luồng mong đợi:**

1. Verifier đánh dấu thử thách SMS của **lượt đang chờ** không còn được dùng để hoàn tất lượt này.
2. Tạo WebAuthn challenge mới, giữ account/session/purpose và mức yêu cầu.
3. Giao diện hiển thị rõ người dùng đang dùng **passkey**, không tự điền SMS vào form còn sót.
4. Nếu SMS cũ được gửi xác minh do thao tác trễ, verifier **từ chối theo trạng thái yêu cầu**.
5. Nếu passkey thành công, verifier hoàn tất đúng một lần; không tạo thêm session/giao dịch từ SMS đến muộn.

**Bài học:** trải nghiệm đổi phương thức cần **đồng bộ trạng thái server**, không chỉ đổi màn hình.

### Tình huống B – TOTP đổi mã ngay lúc người dùng nhập

**Bối cảnh:** người dùng mở app TOTP lúc đồng hồ sắp sang chu kỳ mới, gõ chậm, mã không được chấp nhận.

**Luồng mong đợi:**

1. Thông báo **“Mã không hợp lệ hoặc đã hết hiệu lực”** và hướng dẫn lấy mã đang hiển thị mới nhất.
2. Không yêu cầu người dùng gỡ ứng dụng hoặc quét lại QR.
3. Không tự mở rộng cửa sổ TOTP quá rộng để sửa lỗi.
4. Nếu lỗi tái diễn, kiểm tra đồng bộ ngày giờ và thử yếu tố hợp lệ khác.
5. Giữ ngân sách chống đoán và ghi trạng thái an toàn.

**Bài học:** TOTP sinh offline không phụ thuộc SMS, nhưng **thời gian thiết bị và thời gian verifier** ảnh hưởng khả năng chấp nhận.

### Tình huống C – Push được duyệt nhưng laptop mất Wi-Fi

**Bối cảnh:** người dùng bắt đầu step-up ở laptop, nhận push trên điện thoại và chấp thuận đúng yêu cầu. Laptop mất mạng trước khi nhận phản hồi.

**Luồng mong đợi:**

1. Ứng dụng ghi **“Kết nối gián đoạn, đang kiểm tra kết quả”**, không ghi ngay thất bại.
2. Khi mạng trở lại, client **tra trạng thái** của yêu cầu hiện tại.
3. Nếu verifier đã ghi nhận thành công và session còn hợp lệ, giao diện tiếp tục đúng mục đích.
4. Nếu server chưa xử lý hoặc yêu cầu đã hết hạn, mở lối thử lại hợp lệ; không chấp nhận push cũ ngoài hạn.
5. Không cho một phản hồi push cấp quyền **hai lần** hoặc phê duyệt giao dịch khác.

**Bài học:** khả năng phục hồi sau lỗi mạng phải giữ tính **one-use, session binding và transaction binding**.

## 22. Khi nào phải chuyển sang khôi phục tài khoản?

**Đổi phương thức trong phiên** chỉ phù hợp khi vẫn còn **authenticator đã đăng ký và được chính sách cho phép**.

Cần quy trình recovery riêng khi:

- Người dùng **mất mọi thiết bị** hoặc không còn credential hợp lệ.
- Authenticator đã bị khóa, bị thu hồi hoặc hỏng không thể dùng.
- Số điện thoại/email khôi phục đã thay đổi/không còn thuộc quyền kiểm soát.
- Người dùng không thể đáp ứng mức bảo đảm yêu cầu bằng bất kỳ phương thức đang có.
- Có dấu hiệu tài khoản bị chiếm và thông tin liên hệ hoặc yếu tố hiện hữu không còn tin cậy.

Recovery phải kiểm tra **quyền kiểm soát tài khoản** bằng bằng chứng thay thế và quản lý **liên kết phương tiện mới**, không mặc định xóa MFA. Sau đó cần xét **session/token cũ**, thông báo thay đổi và yêu cầu xác thực mới đúng mức bảo đảm.

**Đừng “giúp” người dùng bằng cách âm thầm đăng ký một số mới từ màn hình chọn phương thức**, bởi kẻ tấn công cũng có thể khai số do họ kiểm soát.

## 23. Kiểm thử chức năng, bảo mật và tiếp cận

Các kiểm thử chỉ thực hiện trong **môi trường/tài khoản/thiết bị được ủy quyền**.

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| SMS OTP đến muộn sau khi chuyển sang passkey | Mã cũ không hoàn tất yêu cầu đã chuyển |
| Đổi phương thức nhiều lần | Chỉ có thử thách được phép hiện hành; chống spam và sai trạng thái |
| Phương thức thay thế yếu hơn policy | Không được chọn hoặc bị từ chối tại verifier |
| Thử đổi sang authenticator chưa đăng ký | Không được dùng; chuyển sang recovery khi thích hợp |
| Một mã OTP đã dùng gửi lại | Từ chối replay |
| Hai request xác minh đồng thời | Chỉ một lần tiêu thụ/chấp nhận theo policy |
| OTP do server phát đã hết hạn | Có đường xin mã mới và không chấp nhận mã cũ |
| “Gửi lại TOTP” | Giao diện hướng dẫn lấy mã trong app, không giả vờ server gửi seed/mã |
| Đồng hồ TOTP sai | Có hướng dẫn an toàn; không tự mở cửa sổ xác minh quá rộng |
| Push nhận sau khi yêu cầu đã hủy | Không được phép duyệt yêu cầu cũ |
| Gửi push hàng loạt | Bị giới hạn; có chức năng từ chối/báo cáo |
| Mất mạng trước khi request xác minh đến server | Có trạng thái chưa hoàn tất và lối thử lại |
| Mất mạng sau khi server chấp nhận mã | Khi kết nối lại hiển thị kết quả từ server, không chấp nhận OTP lần hai |
| Đăng xuất trong lúc MFA pending | Yêu cầu cũ không cấp quyền |
| Account bị khóa/thu hồi quyền giữa chừng | Kết quả MFA không bỏ qua trạng thái tài khoản |
| Phiên tab A dùng kết quả MFA của tab B | Không tự hoàn tất sai session/purpose |
| Trình đọc màn hình báo OTP hết hạn | Có thông báo trạng thái dễ nhận biết, không phát từng giây |
| Chỉ dùng bàn phím để chọn yếu tố và xác minh | Hoàn thành hành trình không cần chuột |
| Dán toàn bộ mã vào ô nhập | Hoạt động đúng, không chặn paste tùy tiện |
| Phóng to nội dung và màn hình nhỏ | Nút/chữ không mất và không bị che, có thể thao tác |
| Người dùng không thể dùng sinh trắc | Có phương thức kích hoạt/đăng nhập phù hợp đạt policy |
| SMS không nhận được do roaming | Có lựa chọn khác nếu đã đăng ký và được phép |
| Nhấn gửi lại liên tục | Không gây flood, không reset ngân sách thử sai |
| Không còn phương thức nào | Chỉ dẫn recovery an toàn; không có nút bỏ MFA |
| Thông báo lỗi có liên kết lạ | Không dẫn người dùng nhập OTP vào miền giả |
| API gọi trực tiếp bỏ qua giao diện MFA | Server vẫn enforce assurance/độ mới/mục đích |

**Kiểm thử bằng công nghệ hỗ trợ thật**, gồm ít nhất bàn phím, trình đọc màn hình và phóng to nội dung trên các nền tảng mục tiêu; chỉ nhìn vào ảnh màn hình hoặc chạy công cụ tự động chưa đủ chứng minh trải nghiệm tiếp cận đạt yêu cầu.

## 24. Bài tập tự đánh giá

**Câu 1.** Người dùng đang chờ SMS, chọn passkey rồi nhận SMS muộn. Có nên chấp nhận cả hai để “trải nghiệm tốt hơn” không?

**Đáp án:** Không. Verifier phải có trạng thái rõ về phương thức/challenge được phép và xử lý phản hồi đến muộn; nếu phương thức cũ đã hủy thì không dùng nó để hoàn tất lượt đang chờ.

**Câu 2.** TOTP trên điện thoại không có mạng có thể tạo mã không?

**Đáp án:** **Thường có**, vì mã dựa vào seed và đồng hồ. Nhưng xác minh đăng nhập từ xa vẫn cần verifier nhận và kiểm tra mã; đồng hồ lệch cũng có thể gây từ chối.

**Câu 3.** Tại sao không nên chặn dán mã OTP để “bắt người dùng gõ bằng tay”?

**Đáp án:** Điều đó gây khó cho công cụ hỗ trợ và người dùng có hạn chế vận động/nhận thức, nhưng không làm verifier chống phishing hay replay tốt hơn. Phải bảo vệ ở phía server và hỗ trợ copy/paste phù hợp.

**Câu 4.** Người dùng bấm xác minh, mạng ngắt; giao diện không biết kết quả. Có nên coi là sai mã và trừ lượt ngay trên client?

**Đáp án:** Không. Cần xác định **server có nhận/xác minh không** và đồng bộ lại trạng thái. Không tự quyết định thành công/thất bại ở client.

**Câu 5.** Ứng dụng yêu cầu FIDO2 chống phishing nhưng nút “Dùng phương thức khác” cho chuyển sang SMS OTP. Có vấn đề gì?

**Đáp án:** Đây có thể là **downgrade**. Tập phương thức đổi phải giữ các yêu cầu bảo đảm bắt buộc; nếu không còn phương thức đủ mức, từ chối hoặc dùng quy trình recovery/ngoại lệ hợp lệ riêng, không tự đánh dấu đã đạt chuẩn.

**Câu 6.** Một người dùng không thể quét QR do hạn chế thị giác. Có phải nên bỏ MFA?

**Đáp án:** Không. Cần lối xác thực tương đương và có thể tiếp cận, chẳng hạn phương thức sử dụng bàn phím/PIN hoặc authenticator phù hợp. Khả năng tiếp cận không đồng nghĩa giảm bảo đảm.

**Câu 7.** Người dùng gửi lại SMS ba lần rồi chọn push; hệ thống cấp lại toàn bộ ngân sách thử sai cho phương thức mới. Rủi ro?

**Đáp án:** Kẻ tấn công có thể **lách giới hạn thử** bằng cách đổi phương thức liên tục. Giới hạn cần được quản lý ở những phạm vi phù hợp (tài khoản, yêu cầu, kênh) và không reset tùy tiện.

## 25. Checklist thiết kế hành trình MFA

### Trạng thái và bảo mật

- [ ] Đã phân biệt **thử lại, gửi lại, đổi phương thức, hủy và recovery**.
- [ ] Verifier lưu **account, session/request, purpose, required assurance và trạng thái challenge**.
- [ ] Đổi phương thức chỉ chọn trong **tập yếu tố đã đăng ký, đang hoạt động và đủ mức bảo đảm**.
- [ ] Chuyển phương thức/hủy/hết hạn có quy tắc cho **kết quả đến muộn**.
- [ ] TTL và việc dùng lại mã được kiểm tra phía **server**, không tin đồng hồ client.
- [ ] Chống replay và yêu cầu đồng thời bằng cập nhật trạng thái nguyên tử hoặc cơ chế tương đương.
- [ ] Giới hạn thử và gửi lại không bị xóa vô điều kiện khi chuyển yếu tố.
- [ ] Không tự hạ từ phishing-resistant sang OTP yếu hơn nếu chính sách không cho.
- [ ] Không có đường “Bỏ qua MFA” khi mất kết nối hoặc không nhận được mã.
- [ ] Đường recovery tách biệt, có xác minh và kiểm soát liên kết yếu tố mới.

### Trải nghiệm và khả năng tiếp cận

- [ ] Người dùng biết **đang xác minh cho mục đích nào** và phương thức hiện hành.
- [ ] Có **Dùng phương thức khác**, **Thử lại** hoặc **Hủy** ở những trạng thái phù hợp.
- [ ] Thông báo hết hạn và lỗi mạng nêu **hành động tiếp theo rõ ràng**.
- [ ] Gửi lại mã theo đúng cơ chế SMS/TOTP/push/passkey, không đánh đồng.
- [ ] Có hỗ trợ **copy/paste, password manager/tự điền** khi phù hợp.
- [ ] Điều hướng bằng bàn phím, trình đọc màn hình, phóng to và thiết bị chạm được kiểm thử.
- [ ] Không chỉ dùng màu sắc, âm thanh hoặc đồng hồ nhảy mỗi giây để truyền trạng thái.
- [ ] Không yêu cầu người dùng nhớ/chép thông tin một cách không cần thiết; đã đối chiếu WCAG 2.2.
- [ ] Có lựa chọn đạt mức bảo đảm cho người không có smartphone hoặc không thể dùng sinh trắc.
- [ ] Không xóa dữ liệu giao dịch không bí mật chỉ vì hết hạn OTP.

### Vận hành

- [ ] Khi mạng phục hồi, giao diện **đối chiếu trạng thái server**.
- [ ] Có idempotency/chống thực thi trùng cho các thao tác có hậu quả.
- [ ] Push có giới hạn tần suất, từ chối và báo cáo yêu cầu lạ.
- [ ] Log ghi request ID, loại phương thức, trạng thái/lỗi và thời điểm **không lộ OTP/seed/token**.
- [ ] Đã kiểm thử các luồng mạng chập chờn, mã trễ, đổi tab, session revoke và API trực tiếp.
- [ ] Có hướng dẫn hỗ trợ chính thức, không khuyến khích chia sẻ OTP hoặc truy cập link lạ.
- [ ] Đã đánh giá tác động bảo mật của **mọi phương thức dự phòng** chứ không chỉ luồng chính.

## Ghi nhớ

- **Đổi phương thức không phải khôi phục tài khoản**; chỉ đổi giữa các yếu tố đã liên kết và đủ mức bảo đảm.
- **Hết hạn mã là một trạng thái bình thường** cần có lối tiếp tục hợp lệ, không phải lý do bỏ MFA.
- **TOTP có thể sinh offline, nhưng verifier vẫn cần nhận bằng chứng**; SMS, push và WebAuthn có cơ chế thử lại khác nhau.
- **Mất kết nối không chứng minh thành công hoặc thất bại**. Trạng thái phải được đồng bộ lại từ verifier.
- **Chống replay, rate limit, session binding và bảo đảm phương thức** phải tồn tại dù giao diện đổi nhiều lần.
- **Trải nghiệm dễ tiếp cận giúp người dùng duy trì MFA mạnh**: hỗ trợ dán mã, trình đọc màn hình, bàn phím, thời gian và phương thức thay thế phù hợp.
- **Không để một luồng fallback yếu hơn phá toàn bộ chính sách.** Khi không còn yếu tố đáp ứng, chuyển sang recovery được bảo vệ.

### Tài liệu tham khảo

- [W3C – Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): Accessible Authentication, keyboard access, timing, status messages, target size và hỗ trợ công nghệ trợ năng.
- [W3C – Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html): giảm yêu cầu kiểm tra chức năng nhận thức khi xác thực, hỗ trợ công cụ và phương thức thay thế.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): OTP, OOB, phương thức bị hạn chế, giới hạn thử, xác thực lại và vòng đời authenticator.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): lựa chọn yếu tố, MFA fatigue, thay phương tiện và recovery.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): error messages, login throttling, reauthentication và khả năng chống lạm dụng.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): phiên, timeout, bảo vệ token và thu hồi.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): challenge, RP/origin binding, UP/UV và xác minh phản hồi passkey.

**Phạm vi:** Các mốc thời gian, mô hình trạng thái và thông điệp ví dụ chỉ giúp thiết kế/đánh giá UX–security. Tiêu chí WCAG và bảo đảm MFA cần được đối chiếu **phiên bản tiêu chuẩn, công nghệ mục tiêu, chính sách tổ chức và thử nghiệm với người dùng/công nghệ hỗ trợ**; không tự tuyên bố đạt tuân thủ chỉ vì đã có nút “Dùng phương thức khác”.
