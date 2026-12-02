# Giới hạn số lần thử và ngăn tái sử dụng mã OTP

## 1. Vấn đề: mã đúng chưa chắc được dùng đúng cách

Mã dùng một lần (*One-Time Password – OTP*) thường ngắn và dễ nhập, chẳng hạn sáu chữ số. Ưu điểm này cũng tạo hai rủi ro thiết kế:

- **Đoán mã trực tuyến:** nếu hệ thống cho thử không giới hạn, đối tượng tấn công có thể liên tục gửi mã đoán cho đến khi trùng.
- **Tái sử dụng mã (*replay*):** nếu máy chủ chấp nhận lại một OTP đã xác thực thành công, cùng một bằng chứng có thể mở thêm phiên hoặc phê duyệt thêm hành động.

Ví dụ, nhân viên nhận một mã TOTP sáu chữ số từ ứng dụng xác thực, đăng nhập thành công ở trình duyệt A. Trong khoảng thời gian mã vẫn xuất hiện trên ứng dụng, một yêu cầu khác gửi **chính mã ấy** từ trình duyệt B. Nếu máy chủ chỉ so mã với thời gian hiện tại mà **không ghi dấu đã sử dụng**, yêu cầu thứ hai có thể cũng thành công.

Bài thuộc chương **Mã dùng một lần**, module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung bàn về **bảo mật chung**, độc lập với ngôn ngữ lập trình hoặc sản phẩm.

**Nguyên tắc cốt lõi:** Máy chủ xác thực (*verifier*) phải **giới hạn số lần đoán** và **chấp nhận mỗi mã hợp lệ tối đa một lần trong phạm vi hiệu lực tương ứng**. Mã hết hạn không được tự sống lại; việc gửi lại mã hay tạo phiên mới không được xóa lịch sử thử sai của người đang bị giới hạn.

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tính **đúng mã**, **còn hiệu lực**, **đúng ngữ cảnh** và **chưa từng được sử dụng**.
2. Giải thích vì sao OTP sáu chữ số cần *rate limiting* ngay cả khi đã có mật khẩu.
3. Thiết kế giới hạn theo tài khoản/yếu tố xác thực, thử thách, nguồn truy cập và kênh gửi mã.
4. Phân biệt chống replay ở **TOTP**, **HOTP** và **mã ngẫu nhiên gửi SMS/email/ứng dụng**.
5. Nhận ra lỗi đặt lại bộ đếm khi yêu cầu mã mới, đăng nhập lại hoặc đổi địa chỉ IP.
6. Hiểu vì sao việc đánh dấu mã đã dùng cần **nguyên tử (*atomic*)** trên các máy chủ xác thực.
7. Cân bằng phòng chống đoán mã với nguy cơ **khóa nhầm tài khoản**, gây gián đoạn và lạm dụng gửi mã.
8. Kiểm tra hành vi xác thực qua các tình huống thực tế và tiêu chí nghiệm thu bảo mật.

## 3. Các loại OTP và điểm cần lưu trạng thái

| Loại | Mã được tạo như thế nào? | Cách giới hạn hiệu lực | Trạng thái chống replay |
|---|---|---|---|
| **TOTP** (*Time-Based OTP*) | Từ bí mật chia sẻ và bước thời gian | Cửa sổ thời gian, sai lệch đồng hồ có giới hạn | Lưu bước thời gian/mã đã chấp nhận của từng authenticator |
| **HOTP** (*HMAC-Based OTP*) | Từ bí mật chia sẻ và bộ đếm | Bộ đếm phía thiết bị và khoảng tìm kiếm hữu hạn | Tiến bộ đếm phía verifier khi thành công; không chấp nhận lại giá trị cũ |
| **OTP gửi SMS/thoại/email** | Dịch vụ phát sinh mã ngẫu nhiên rồi gửi qua kênh | Thời hạn và mục đích của từng thử thách | Lưu trạng thái thử thách: chưa dùng, đã dùng, hết hạn, thu hồi |
| **Mã phê duyệt giao dịch** | Có thể là OTP hoặc challenge riêng | Ngoài thời hạn, còn phải gắn với giao dịch cụ thể | Đánh dấu đã dùng **cho đúng giao dịch**, không dùng lại cho giao dịch khác |
| **Recovery code** | Bộ mã dự phòng phát cho người dùng | Thường có hiệu lực cho đến khi dùng/thu hồi | Mỗi recovery code bị tiêu thụ một lần |

**Đừng đánh đồng OTP với MFA.** Một OTP có thể là một yếu tố trong quy trình MFA; một mã gửi vào **cùng kênh đang bị chiếm** hoặc dùng như cơ chế đăng nhập duy nhất không tự chứng minh hệ thống đã có hai yếu tố độc lập. Việc giới hạn thử sai và chống replay chỉ bảo vệ **một phần** của quá trình xác thực.

## 4. Mô hình đe dọa ngắn gọn

~~~mermaid
flowchart TD
    U["Người dùng hợp lệ"] -->|"Nhận hoặc tạo mã"| O["OTP"]
    O --> V["Verifier"]
    A["Đối tượng không có mã"] -->|"Nhiều lần đoán"| V
    B["Đối tượng biết một mã cũ"] -->|"Gửi lại mã đã dùng"| V
    C["Nhiều phiên/địa chỉ IP"] -->|"Phân tán yêu cầu"| V
    V --> L["Giới hạn thử sai dùng chung"]
    L --> X{"Mã đúng, còn hạn,<br/>đúng ngữ cảnh, chưa dùng?"}
    X -- Không --> R["Từ chối + ghi nhận"]
    X -- Có --> T["Tiêu thụ nguyên tử"]
    T --> S["Cấp phiên hoặc cho phép hành động"]
~~~

**Tài sản cần bảo vệ:** tài khoản, phiên đăng nhập, giao dịch, authenticator, bí mật sinh mã và khả năng sử dụng dịch vụ của người hợp lệ.

**Đường tấn công cần xét:** đoán liên tục từ một nguồn, đoán phân tán từ nhiều nguồn, yêu cầu gửi lại mã để làm mới hạn mức, thử cùng mã ở hai phiên, gửi đồng thời lên nhiều máy chủ và lợi dụng đường khôi phục yếu hơn.

**Ranh giới tin cậy:** điện thoại hoặc ứng dụng xác thực có thể tạo/nhận mã; nhưng chỉ **verifier phía máy chủ** được quyết định có chấp nhận, tính số lần thất bại, ghi dấu tiêu thụ và cấp quyền. Giới hạn chỉ nằm trong giao diện người dùng không đủ vì yêu cầu vẫn có thể được gửi tới máy chủ theo đường khác.

## 5. Vì sao giới hạn số lần thử là bắt buộc?

Một OTP sáu chữ số có khoảng **1.000.000 khả năng** từ `000000` đến `999999`. Nếu mã được chọn ngẫu nhiên, phân bố đều, và chỉ có **một** giá trị đúng, xác suất đoán trúng ở **một lần thử** là:

\[
P \approx \frac{1}{10^6}.
\]

Nếu được phép thử nhiều mã khác nhau, xác suất tích lũy tăng lên. Ở mức trực giác, khi số lần thử còn nhỏ so với số khả năng:

\[
P_{\text{thành công}} \approx \frac{\text{số lần thử}\times\text{số giá trị đang được chấp nhận}}{\text{số khả năng mã}}.
\]

Ví dụ *minh họa toán học* với một mã sáu chữ số hợp lệ duy nhất, 5 lần đoán độc lập cho xác suất xấp xỉ `5/1.000.000`. Đây **không phải phép đo thực nghiệm** hay dự đoán khả năng thành công ngoài thực tế. Nếu verifier chấp nhận nhiều bước TOTP để bù lệch đồng hồ, số giá trị có thể được chấp nhận cùng lúc tăng; cần đánh giá thêm hiệu ứng của cửa sổ xác thực.

Những yếu tố như mã không đồng đều, người dùng có nhiều authenticator, mã tái phát hành và tài khoản đích lớn có thể thay đổi bức tranh rủi ro. Vì vậy **không dựa vào độ dài mã để thay thế giới hạn số lần thử**.

### Mức giới hạn theo NIST

**NIST SP 800-63B-4** quy định giới hạn các lần xác thực thất bại liên tiếp khi áp dụng yêu cầu throttling: **không quá 100 lần đối với một authenticator cụ thể trên một tài khoản**, rồi vô hiệu hóa authenticator đó theo yêu cầu tương ứng. **100 là giới hạn trên, không phải mức khuyến nghị để cho phép người dùng thử 100 OTP trước khi hệ thống can thiệp.** Tổ chức có thể đặt các giới hạn thấp hơn và áp dụng tăng thời gian chờ, phát hiện bot hoặc tín hiệu rủi ro. <https://pages.nist.gov/800-63-4/sp800-63b.html>

Khi áp dụng tiêu chuẩn, phải đọc toàn bộ điều kiện liên quan đến loại authenticator và phiên bản áp dụng; không suy diễn một ngưỡng duy nhất phù hợp mọi hệ thống. Đối với OTP ngắn, một chính sách thực tế thường **giới hạn chặt ở mỗi thử thách**, kết hợp hạn mức dài hơn tại tài khoản/yếu tố, thay vì chỉ đợi chạm giới hạn trên.

## 6. Thiết kế rate limiting nhiều lớp

Đơn vị hạn chế quan trọng nhất là **tài khoản và authenticator**, không phải duy nhất địa chỉ IP.

| Phạm vi | Theo dõi điều gì? | Ngăn rủi ro nào? |
|---|---|---|
| **Tài khoản + authenticator** | Tổng thất bại liên tiếp trên các phiên/thiết bị và máy chủ | Đoán phân tán, tạo phiên mới để né giới hạn |
| **Một thử thách OTP** | Số lần nhập sai, hạn dùng, trạng thái tiêu thụ | Đoán liên tục một mã được phát hành |
| **Địa chỉ IP/nguồn truy cập** | Tần suất từ một nguồn hoặc nhóm nguồn | Bot gửi lưu lượng lớn; đây chỉ là lớp phụ |
| **Thiết bị/phiên** | Tần suất bất thường, thay đổi ngữ cảnh | Hỗ trợ phát hiện lạm dụng nhưng không là khóa giới hạn duy nhất |
| **Kênh gửi lại mã** | Số yêu cầu phát SMS/email/push, khoảng cách giữa các lần | Spam, tốn chi phí, quấy rối người nhận |
| **Chức năng khôi phục** | Thử mã dự phòng, đổi yếu tố, reset | Đường bypass có thể yếu hơn đăng nhập chính |

### Ví dụ chính sách để thảo luận

Một tổ chức có thể **thiết kế ban đầu** như sau, sau đó đánh giá theo rủi ro và phản hồi người dùng:

- Mỗi thử thách OTP ngẫu nhiên: tối đa **5 lần nhập sai**, sau đó thử thách không còn chấp nhận.
- Tài khoản/authenticator: giới hạn bổ sung, chẳng hạn **10 lần sai trong 15 phút** làm tăng thời gian chờ hoặc yêu cầu kênh xác minh phù hợp.
- Gửi lại mã: có **thời gian chờ** giữa các yêu cầu và giới hạn tổng số lần gửi trong một khoảng thời gian.
- Khi thất bại kéo dài: có **ngưỡng cứng** và quy trình khôi phục an toàn; đối chiếu với giới hạn bắt buộc của tiêu chuẩn áp dụng.

**Các số 5, 10 và 15 phút chỉ là ví dụ thiết kế, không phải giá trị bắt buộc của NIST hoặc OWASP.** Chính sách thật cần thử về bảo mật, hỗ trợ người dùng, khả năng tiếp cận và nguy cơ bị cố tình khóa tài khoản.

**Không nên:** chỉ đếm sai trên một cookie phiên, một nút giao diện hoặc một IP. Kẻ tấn công có thể phân tán yêu cầu qua nhiều phiên hoặc nguồn; trong khi người dùng hợp lệ dùng chung IP công ty có thể bị khóa nhầm nếu mọi chính sách chỉ dựa vào IP.

## 7. Những sai lầm làm vô hiệu giới hạn thử sai

| Sai lầm | Hậu quả | Thiết kế đúng |
|---|---|---|
| Đếm thất bại trong trình duyệt | Thay phiên/giao diện làm mất bộ đếm | Kiểm soát phía verifier |
| Đếm chỉ theo IP | Nhiều IP cùng đoán một tài khoản vẫn được | Giới hạn chính theo tài khoản/authenticator |
| Tạo mã mới thì xóa số lần sai | Người dùng hoặc kẻ xấu có vô hạn đợt đoán | **Giữ bộ đếm phù hợp xuyên yêu cầu gửi lại mã** |
| Mỗi máy chủ giữ bộ đếm riêng | Yêu cầu phân tán né giới hạn | Trạng thái chia sẻ nhất quán/atomic |
| Chỉ giới hạn xác minh, không giới hạn gửi mã | Spam SMS/email, tăng chi phí và làm phiền | Giới hạn cả issuance/resend |
| Khóa toàn bộ tài khoản không có đường phục hồi | Có thể gây từ chối dịch vụ cho người hợp lệ | Backoff có giới hạn và recovery được bảo vệ |
| Cho mã cũ hợp lệ sau khi gửi mã mới | Nhiều mã có thể dùng đồng thời ngoài chủ đích | Chính sách thay thế/thu hồi rõ ràng |
| Đếm sai chỉ khi mã đã hết hạn | Đoán mã sai nhưng còn hạn không bị tính | Ghi nhận mọi thất bại hợp lệ theo chính sách |
| Đăng nhập thành công bằng đường yếu làm xóa mọi dấu hiệu | Che nỗ lực bất thường trước đó | Reset bộ đếm theo quy tắc đã định, giữ audit độc lập |

Đặc biệt, **mã mới không được xóa ngân sách thử sai còn liên quan**. NIST nhấn mạnh đối với mã ngoài băng rằng việc phát hành bí mật xác thực mới không được làm đặt lại số lần thất bại liên tiếp.

## 8. “Dùng một lần” phải là thuộc tính của máy chủ

OTP không tự biến mất khỏi màn hình sau khi sử dụng. Với TOTP, người dùng vẫn nhìn thấy cùng mã cho đến khi sang bước thời gian mới; với SMS, tin nhắn còn trong hộp thư. **Tính một lần phải được thực thi ở verifier**.

Một yêu cầu chỉ được thành công khi đồng thời thỏa các điều kiện:

1. **Đúng chủ thể:** mã thuộc tài khoản/authenticator đã đăng ký.
2. **Đúng mục đích:** đăng nhập, đặt lại mật khẩu hoặc phê duyệt hành động phù hợp.
3. **Đúng phiên/thử thách hoặc giao dịch:** nếu mã là loại được gắn với một yêu cầu cụ thể.
4. **Còn hiệu lực:** chưa hết hạn và không bị thu hồi.
5. **Đúng về mật mã:** so khớp an toàn với mã được phát hành hoặc tính toán.
6. **Chưa bị tiêu thụ:** chưa có lần xác thực thành công khác dùng bằng chứng ấy.
7. **Không vượt hạn mức thử:** các kiểm soát throttling và lock đang cho phép xử lý.

Ví dụ mã xác minh email để **đổi mật khẩu** không nên mặc nhiên được dùng để **phê duyệt chuyển tiền**. Một mã đúng nhưng sai ngữ cảnh vẫn phải bị từ chối.

### Mô hình trạng thái cho OTP ngẫu nhiên

~~~mermaid
stateDiagram-v2
    [*] --> Issued: Tạo thử thách
    Issued --> Issued: Nhập sai, tăng bộ đếm
    Issued --> Consumed: Xác thực đúng và tiêu thụ nguyên tử
    Issued --> Expired: Vượt thời hạn
    Issued --> Revoked: Gửi mã mới hoặc hủy theo chính sách
    Issued --> Blocked: Hết ngân sách thử
    Consumed --> [*]
    Expired --> [*]
    Revoked --> [*]
    Blocked --> [*]
~~~

Các trạng thái **Consumed**, **Expired**, **Revoked**, **Blocked** là trạng thái kết thúc đối với thử thách này. Chuyển từ **Issued → Consumed** phải diễn ra **nguyên tử**, nếu không hai yêu cầu đồng thời có thể cùng thấy “chưa dùng” và cùng được chấp nhận.

## 9. Chống replay với TOTP: nhớ bước đã chấp nhận

**TOTP** được tính từ bí mật chia sẻ và giá trị bước thời gian. RFC 6238 thường lấy bước **30 giây** làm ví dụ khuyến nghị; verifier có thể cho phép độ lệch đồng hồ hữu hạn nhằm hỗ trợ người dùng.

Điểm dễ nhầm:

- *Trong cùng một bước thời gian*, thiết bị thường hiển thị một giá trị OTP không đổi.
- Việc mã vẫn hiển thị và đúng thuật toán **không có nghĩa mã được dùng lại sau lần xác thực thành công**.
- RFC 6238 yêu cầu verifier **không chấp nhận lần thứ hai** cho OTP đã xác thực thành công trong bước/cửa sổ liên quan.
- Nếu verifier chấp nhận các bước lùi/tiến, cơ chế chống replay phải xét **toàn bộ cửa sổ được chấp nhận**, không chỉ bước hiện tại.

**Trạng thái cần ghi cho từng authenticator:** bước thời gian đã chấp nhận hoặc tập bằng chứng đã tiêu thụ trong thời gian còn hiệu lực. Sau khi mã thành công, lưu dấu tiêu thụ **trước khi** cho phép phiên/hành động sử dụng kết quả. Cách đánh dấu phải bảo đảm không cho một yêu cầu song song khác cùng xác thực bằng mã đó.

> Ví dụ: TOTP của người dùng A được chấp nhận ở bước thời gian `T`. Một yêu cầu thứ hai dùng đúng mã và cùng bước `T` bị từ chối, dù đồng hồ vẫn còn trong 30 giây ấy.

### Cửa sổ lệch đồng hồ và rủi ro

Mở rộng phạm vi chấp nhận nhiều bước làm tăng cơ hội người dùng có đồng hồ sai đăng nhập được, nhưng cũng **tăng số giá trị có thể khớp**. Cần chọn cửa sổ dựa vào đồng hồ của authenticator, độ trễ thực tế và mức rủi ro. Đảm bảo máy chủ đồng bộ thời gian; không để cửa sổ rộng tùy tiện.

Nếu cùng chuỗi số tình cờ xuất hiện ở hai bước gần nhau, thiết kế phải xử lý ánh xạ bước/tiêu thụ nhất quán; không được dùng cùng bằng chứng đã xác thực thành công để hợp thức hóa một xác thực khác trong thời hạn hiệu lực. Xem [RFC 6238, mục Validation/Resynchronization](https://www.rfc-editor.org/rfc/rfc6238).

## 10. Chống replay với HOTP: bộ đếm chỉ tiến

**HOTP** không thay theo thời gian mà dựa trên **bộ đếm**. Verifier có thể cho phép tìm một phạm vi bộ đếm phía trước để bù cho việc người dùng bấm sinh mã nhưng chưa gửi mã trước đó.

Khi thành công:

- Xác định bộ đếm nào đã tạo ra mã đúng.
- **Cập nhật bộ đếm phía verifier** đến giá trị tiếp theo, không để bộ đếm cũ tiếp tục hợp lệ.
- Đảm bảo cập nhật nguyên tử nếu có nhiều yêu cầu cùng xác thực.
- Có giới hạn thử sai **xuyên nhiều phiên** và phạm vi tìm kiếm đồng bộ hữu hạn.

Nếu bộ đếm của thiết bị và verifier lệch quá xa, hệ thống cần **quy trình đồng bộ lại có kiểm soát**, không nên tự mở phạm vi tìm kiếm vô hạn. RFC 4226 khuyến nghị throttling và quản lý bộ đếm của từng thiết bị; việc mở rộng look-ahead window làm tăng nhu cầu hạn chế thử mã. Xem [RFC 4226, mục 7.2–7.4](https://www.rfc-editor.org/rfc/rfc4226).

## 11. Chống replay với SMS/email OTP và recovery code

Khác với TOTP/HOTP, mã gửi qua SMS/email thường do dịch vụ phát hành cho **một thử thách cụ thể**.

**Phân biệt chuẩn:** NIST SP 800-63B-4 **không chấp nhận email làm kênh xác thực ngoài băng (out-of-band authentication)**. Mã gửi email để **xác minh địa chỉ email** hoặc **khôi phục tài khoản** là những trường hợp khác, với yêu cầu riêng; không được coi email OTP là yếu tố MFA ngoài băng đáp ứng chuẩn chỉ vì có chức năng nhập mã. Các nguyên tắc giới hạn thử và dùng một lần vẫn hữu ích khi bảo vệ các mã dạng này.

Thiết kế nên có:

- Mã được tạo bằng **bộ sinh số ngẫu nhiên có bảo đảm mật mã**; không đoán được từ thời gian, số thứ tự hoặc thông tin người dùng.
- Một **challenge ID** không đoán được, ràng buộc với đúng tài khoản, mục đích, ngữ cảnh và thời hạn.
- Lưu mã ở dạng được bảo vệ; với OTP ngắn có không gian giá trị nhỏ, **băm thuần SHA-256 không đủ chống dò ngoại tuyến nếu kho lưu bị lộ**. Cân nhắc HMAC có khóa bảo vệ tách riêng hoặc cơ chế an toàn tương đương.
- Sau khi mã đúng: **chỉ một lần** chuyển trạng thái thử thách thành `consumed`. Các yêu cầu tiếp theo với mã đó bị từ chối.
- Sau khi hết hạn/thu hồi: mã không bao giờ được hợp lệ lại chỉ vì client hoặc đồng hồ thay đổi.
- Khi gửi mã mới: xác định rõ mã cũ có bị thu hồi không; đối với quy trình đơn giản nên **vô hiệu thử thách cũ** để giảm số mã đang hiệu lực.
- **Không reset** bộ đếm thất bại ở tài khoản/authenticator khi phát hành mã mới.

NIST SP 800-63B-4 yêu cầu bí mật xác thực ngoài băng được chấp nhận **một lần**, thời gian hoàn tất xác thực **không quá 10 phút** và áp dụng rate limiting cho bí mật có độ dài thấp hơn 64 bit. **10 phút là ranh giới tối đa trong yêu cầu nêu trên, không phải thời hạn tốt nhất cho mọi dịch vụ**; tùy trường hợp có thể đặt ngắn hơn với kế hoạch hỗ trợ người dùng có độ trễ nhận mã. <https://pages.nist.gov/800-63-4/sp800-63b/authenticators/>

Với **recovery code**, mỗi mã trong tập dự phòng cần được đánh dấu đã dùng sau khi xác thực thành công. Một recovery code còn chưa dùng nhưng bị thu hồi khi người dùng tái tạo bộ mã cũng phải không còn hiệu lực.

## 12. Vấn đề nhiều phiên, nhiều máy chủ: đánh dấu nguyên tử

Một lỗi triển khai tinh vi là hai yêu cầu cùng gửi mã đúng tới hai máy chủ xác thực:

~~~text
Thời điểm          Máy chủ A                   Máy chủ B
----------------------------------------------------------------
t0                 Đọc OTP: chưa dùng         Đọc OTP: chưa dùng
t1                 Kiểm tra mã: đúng          Kiểm tra mã: đúng
t2                 Cấp phiên thành công       Cấp phiên thành công
t3                 Đánh dấu đã dùng           Đánh dấu đã dùng
~~~

Kết quả: cả hai yêu cầu được phép dù chỉ có một OTP. **Giải pháp không phải “so sánh mã nhanh hơn”**, mà là **quyết định chấp nhận và đánh dấu tiêu thụ phải không thể đồng thời thành công**.

### Mẫu giao dịch đúng ở mức khái niệm

~~~text
Khi nhận yêu cầu:
  1. Kiểm tra ngân sách thử sai dùng chung.
  2. Xác minh tài khoản, mục đích, thử thách, thời hạn và mã.
  3. Thực hiện thao tác nguyên tử trên trạng thái tin cậy:
       chỉ một yêu cầu được chuyển "chưa dùng" -> "đã dùng"
       đồng thời ghi nhận kết quả xác thực.
  4. Chỉ yêu cầu thắng chuyển trạng thái mới được nhận phiên/quyền.
  5. Yêu cầu thua bị từ chối là "đã sử dụng".
~~~

Đây là **pseudocode độc lập công nghệ**. Hệ thống thật có thể dùng giao dịch cơ sở dữ liệu, cập nhật có điều kiện hoặc primitive atomic trong kho trạng thái chia sẻ, nhưng phải chứng minh được các tính chất:

- Không có hai yêu cầu cùng tiêu thụ được một thử thách.
- Các giới hạn thử sai được duy trì qua nhiều worker, vùng/điểm phục vụ theo thiết kế.
- Việc cấp phiên/quyền không xảy ra trước khi biết yêu cầu đã thắng quyền tiêu thụ mã.
- Trường hợp lỗi mạng/timeout sau xác thực được xử lý có chủ đích; không “dùng lại OTP để thử tiếp” một cách không kiểm soát.
- Dữ liệu hết hạn được dọn dẹp nhưng **không vô tình phục hồi** mã đã dùng hoặc xóa bộ đếm còn cần thiết.

### Chống replay không đồng nghĩa chống gửi lại HTTP một cách chung chung

Người dùng có thể bấm nút hai lần do mạng chậm. Verifier vẫn phải từ chối **lần sử dụng OTP thứ hai**; ở lớp trải nghiệm, hệ thống có thể cung cấp kết quả của yêu cầu trước theo **cơ chế idempotency gắn đúng client, phiên và tác vụ**. Không biến việc xử lý retry hợp lệ thành khả năng cấp nhiều phiên/giao dịch từ cùng một bằng chứng xác thực.

## 13. Cân bằng bảo mật, UX và từ chối dịch vụ

Giới hạn quá lỏng tạo cơ hội đoán mã. Nhưng **khóa tài khoản dài hạn chỉ vì người khác gửi vài mã sai** có thể bị lạm dụng gây từ chối dịch vụ cho người hợp lệ.

Các biện pháp cân bằng:

1. **Backoff theo mức độ:** yêu cầu chờ tăng dần sau nhiều lần thất bại thay vì khóa cứng ngay.
2. **Giới hạn ở nhiều lớp:** account/authenticator giữ vai trò chính; IP, thiết bị và hành vi là tín hiệu bổ trợ.
3. **Tạm khóa thử thách thay vì luôn khóa toàn bộ tài khoản:** kết hợp hạn mức xuyên thử thách để tránh gửi mã mới vô hạn.
4. **Đường khôi phục an toàn:** người dùng hợp lệ có thể chứng minh danh tính bằng phương thức khác đã phê duyệt.
5. **Cảnh báo bất thường:** phát hiện yêu cầu gửi mã quá nhiều hoặc thất bại bất thường, không công bố mã hay thông tin nhạy cảm.
6. **Thông báo lỗi trung tính:** không để phản hồi công khai tiết lộ một tài khoản có tồn tại, đã có số điện thoại hay đang có thử thách hợp lệ hay không.
7. **Hỗ trợ khả năng tiếp cận:** người dùng có độ trễ SMS, thiết bị hỗ trợ hoặc điều kiện khó khăn cần một kênh hợp lệ mà không buộc bỏ chính sách bảo mật.

**CAPTCHA là biện pháp phụ**, không thay thế giới hạn dùng chung phía máy chủ. Throttle cũng không được đặt chỉ ở ứng dụng di động hoặc JavaScript giao diện.

### Người dùng cần được biết điều gì?

Nên hiển thị thông điệp rõ nhưng không tiết lộ điều kiện xác minh nhạy cảm, ví dụ:

> “Bạn đã nhập mã không hợp lệ hoặc mã không còn sử dụng được. Hãy kiểm tra mã mới nhất, thử lại sau một lúc hoặc chọn phương thức khôi phục đã đăng ký.”

Khi tài khoản bị hạn chế, hướng dẫn hỗ trợ phải rõ ràng, không khuyến khích người dùng liên tục yêu cầu mã mới để “thử cho tới khi được”. Với mã đã dùng, không trả về nội dung OTP hoặc chi tiết giúp kẻ tấn công xác định mã đúng.

## 14. Ghi nhận sự kiện mà không để lộ OTP

Để điều tra đoán mã và replay, các hệ thống nên ghi những sự kiện như:

| Sự kiện | Trường không nhạy cảm nên có |
|---|---|
| Phát hành mã | Mã tham chiếu thử thách, thời gian, mục đích, kênh, account ID đã bảo vệ |
| Nhập mã sai | Thời điểm, loại thất bại tổng quát, số lần thử hiện tại, nguồn theo chính sách |
| Bị throttle/khóa | Phạm vi, thời hạn, chính sách/ký hiệu nguyên nhân, correlation ID |
| Mã dùng thành công | Challenge/factor ID, mục đích, thời điểm tiêu thụ, phiên kết quả |
| Phát hiện mã đã dùng | Sự kiện replay, hệ thống/cơ chế liên quan, quyết định từ chối |
| Thu hồi mã/gửi lại | Thử thách cũ và mới, lý do, trạng thái liên kết |
| Thay đổi yếu tố MFA | Người phê duyệt/nguồn yêu cầu, bằng chứng audit, thời gian |

**Không log** mã OTP nguyên văn, bí mật TOTP/HOTP, recovery code, token phiên hoặc toàn bộ nội dung SMS/email. IP, thiết bị, mã tài khoản và metadata vẫn có thể là dữ liệu cá nhân, nên cần giới hạn truy cập, mục đích và thời gian lưu theo chính sách.

Nếu nghi có replay, cần phân biệt **cùng mã được gửi hai lần** với **hai lần được chấp nhận thành công**: chỉ trường hợp thứ hai mới chứng minh verifier đã vi phạm tính dùng một lần. Một lần dùng mã cũ bị từ chối là dấu hiệu hệ thống đang chặn đúng.

## 15. Bốn tình huống thực tế

### Tình huống A — Người dùng yêu cầu gửi mã mới nhiều lần

Người dùng không nhận được SMS, bấm “Gửi lại” liên tục rồi thử nhiều mã. Nếu mỗi lần gửi lại làm mới **toàn bộ** ngân sách đoán, người khác có thể tận dụng kênh phát mã để kéo dài thử sai.

**Xử lý đúng:** giới hạn phát mã; xác định mã cũ bị thu hồi khi mã mới được tạo; giữ bộ đếm tài khoản/authenticator qua các lần gửi lại; cung cấp hướng xử lý khi mạng chậm hoặc số không còn kiểm soát.

### Tình huống B — TOTP được nhập đúng ở hai trình duyệt

Một người dùng thử cùng mã trên trình duyệt A và B trong cùng bước 30 giây. Nếu A đã thành công, B phải bị từ chối cho **lần dùng lại đó** dù mã vẫn hiển thị trên điện thoại.

**Xử lý đúng:** lưu và xác minh trạng thái tiêu thụ **ở verifier**, dùng cập nhật nguyên tử; không chỉ kiểm tra TOTP tính ra có trùng không.

### Tình huống C — Kẻ gian phân tán các lần nhập sai

Một tài khoản nhận nhiều lần nhập OTP sai từ các mạng khác nhau; mỗi IP chỉ có một số ít yêu cầu. Giới hạn theo từng IP đơn lẻ có thể không phát hiện tổng số thử sai.

**Xử lý đúng:** đếm ở tài khoản/authenticator xuyên phiên, bổ sung phân tích nguồn và hành vi; đừng cho phép người khác cố tình khóa vô hạn tài khoản người dùng hợp lệ.

### Tình huống D — Giao dịch thanh toán và mã dùng một lần

Một người dùng được yêu cầu xác nhận thay đổi người thụ hưởng. Mã OTP hợp lệ cho giao dịch A không được dùng để xác nhận giao dịch B.

**Xử lý đúng:** liên kết challenge với **đúng tài khoản, hành động, đối tượng và giá trị giao dịch** theo chính sách; tiêu thụ mã nguyên tử; khi dữ liệu giao dịch thay đổi phải yêu cầu xác minh phù hợp. Không coi “OTP đúng” là quyền ký mọi giao dịch.

## 16. Checklist kiểm thử chấp nhận

Chỉ thực hiện trong **môi trường thử nghiệm và tài khoản được cấp phép**. Không kiểm thử brute force trên dịch vụ thật hoặc tài khoản của người khác.

| Trường hợp thử | Kết quả phải đạt |
|---|---|
| Nhập đúng OTP mới, còn hạn, đúng ngữ cảnh | **Thành công một lần** |
| Gửi lại cùng OTP đã thành công | **Từ chối** |
| Hai yêu cầu dùng cùng mã đúng gần như đồng thời | **Tối đa một** yêu cầu được chấp nhận |
| Dùng OTP của tài khoản A cho B | Từ chối |
| Dùng OTP reset mật khẩu cho giao dịch khác | Từ chối |
| Gửi mã sau khi hết hạn | Từ chối |
| Gửi mã cũ sau khi mã mới thay thế theo policy | Từ chối |
| Nhập sai nhiều lần trong cùng thử thách | Bị hạn chế theo ngân sách của thử thách |
| Yêu cầu mã mới sau nhiều lần sai | **Không xóa** giới hạn còn hiệu lực tại account/authenticator |
| Gửi các lần nhập sai từ nhiều phiên/IP | Cùng chịu giới hạn liên quan tới tài khoản |
| Gửi mã liên tục | Bị throttle ở đường phát/gửi mã |
| Dùng TOTP ở bước thời gian đã tiêu thụ | Từ chối, kể cả khi vẫn nằm trong cửa sổ chấp nhận |
| Đồng hồ thiết bị lệch nhỏ trong mức đã duyệt | Hoạt động theo cửa sổ có giới hạn, vẫn chống replay |
| Quá ngưỡng sai liên tiếp | Có cơ chế bảo vệ và recovery; không cho đoán mã vô hạn |
| Xem log khi thất bại/thành công | Không thấy OTP, secret hoặc token |
| Người dùng hợp lệ bị chặn do thử sai | Có hướng phục hồi an toàn, không bypass MFA bằng một câu hỏi yếu |

**Tiêu chí nghiệm thu quan trọng nhất:** không có cách nào dùng **một mã đã được chấp nhận** để cấp quyền thêm lần nữa, kể cả trên hai máy chủ khác nhau; và không có cách nào có ngân sách đoán **không giới hạn** bằng việc mở phiên mới, đổi IP hoặc yêu cầu mã mới.

## 17. Câu hỏi ôn tập và đáp án ngắn

1. **Vì sao OTP sáu chữ số cần rate limiting?** Vì không gian mã nhỏ và có thể bị đoán trực tuyến.
2. **Giới hạn chỉ theo IP có đủ không?** Không; cần giới hạn theo tài khoản/authenticator xuyên phiên.
3. **Gửi lại OTP có được xóa số lần sai?** Không đối với bộ đếm còn liên quan ở tài khoản/authenticator.
4. **TOTP còn hiện trên màn hình có dùng lại được sau khi thành công?** Không; verifier phải chống replay.
5. **HOTP chống replay bằng cách nào?** Tiến bộ đếm khi mã đúng và không chấp nhận lại counter cũ.
6. **OTP SMS/email có cần trạng thái consumed không?** Có; mã và thử thách chỉ được xác thực một lần.
7. **Vì sao cần cập nhật nguyên tử?** Để hai yêu cầu đồng thời không cùng dùng thành công một OTP.
8. **Mở cửa sổ TOTP rộng hơn có cái giá gì?** Tăng số giá trị được chấp nhận và yêu cầu kiểm soát đoán mã chặt hơn.
9. **100 lần theo NIST là mức mục tiêu nên cho phép?** Không; đó là giới hạn trên trong điều kiện quy định, có thể cần thấp hơn.
10. **Khóa tài khoản vĩnh viễn khi vài lần nhập sai có luôn tốt?** Không; dễ gây từ chối dịch vụ và khóa người hợp lệ.
11. **Mã đúng cho mục đích A có hợp lệ cho B không?** Không nếu challenge được ràng buộc mục đích đúng.
12. **Chống replay OTP có loại bỏ phishing và chiếm phiên không?** Không; phải bổ sung bảo vệ kênh, session và phương thức MFA thích hợp.

## 18. Tóm tắt

Một hệ thống OTP đáng tin cậy phải đáp ứng **hai yêu cầu tách biệt nhưng bổ trợ**:

1. **Không đoán được với ngân sách thử trực tuyến khả thi:** tạo mã đủ ngẫu nhiên, giới hạn số lần thử ở phía máy chủ, trên tài khoản/authenticator và thử thách, xuyên nhiều phiên và máy chủ. Việc phát mã mới không được cấp thêm vô hạn lượt thử.
2. **Không tái sử dụng được sau thành công:** kiểm tra hạn dùng và ngữ cảnh, lưu dấu mã/bước/counter đã dùng, thực hiện tiêu thụ **nguyên tử** trước khi cấp phiên hoặc hoàn tất hành động.

Hạn dùng ngắn **không thay thế** chống replay; chống replay **không thay thế** throttling; và cả hai **không biến OTP thành phương thức chống phishing**. Kết hợp với chính sách MFA phù hợp, quản lý phiên, khôi phục an toàn và kiểm thử cạnh tranh để giảm rủi ro thực tế.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu về giới hạn xác thực thất bại, tính dùng một lần, hiệu lực OTP và quản lý authenticator.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): đặc điểm OTP và out-of-band, chống replay và giới hạn phát mã.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): bước thời gian, cửa sổ lệch và yêu cầu không chấp nhận lại OTP đã thành công.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): bộ đếm, look-ahead, throttling và đồng bộ lại.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout, cân bằng bảo mật và khả năng sử dụng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): yếu tố MFA, vòng đời xác thực và giới hạn các phương thức OTP.
