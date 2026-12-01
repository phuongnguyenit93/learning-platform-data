# Khôi phục là một đường xác thực cần duy trì mức bảo đảm phù hợp

Một hệ thống yêu cầu người dùng đăng nhập bằng **passkey chống phishing**, nhưng khi mất điện thoại, chỉ cần nhấn “Quên mật khẩu”, nhận đường dẫn qua email rồi **xóa toàn bộ MFA**. Kẻ tấn công không cần phá passkey: họ chỉ cần chiếm hộp thư. Đây là ví dụ về một nguyên tắc nền tảng của bảo mật xác thực: **đường khôi phục tài khoản cũng là một đường giành quyền kiểm soát danh tính**.

Khôi phục tài khoản (*account recovery*) cần giúp người dùng hợp lệ quay lại khi mất phương tiện, đồng thời **không biến một biện pháp dự phòng yếu thành cách bỏ qua mọi yêu cầu MFA**. Điều này không có nghĩa mọi bước hỗ trợ phải dùng đúng thiết bị đã mất; thay vào đó, tổ chức phải thiết kế **bằng chứng thay thế phù hợp với mức rủi ro và mức bảo đảm cần cấp trở lại**, quản lý chặt việc liên kết phương tiện mới, giới hạn quyền trong giai đoạn chưa đủ bằng chứng và để lại dấu vết kiểm toán.

Bài thuộc chương **Khôi phục quyền truy cập** của nội dung **bảo mật xác thực đa yếu tố (MFA)** nói chung, không gắn với ngôn ngữ lập trình, hệ điều hành hoặc sản phẩm cụ thể.

> **Nguyên tắc cốt lõi:** Đừng đánh giá hệ thống chỉ qua màn hình đăng nhập mạnh nhất. Hãy hỏi: **người không có yếu tố MFA hiện hữu có thể đi qua đường nào để thêm yếu tố mới, phát phiên mới hoặc lấy lại quyền quản trị?** Đường đó phải được xem là một phần của cơ chế xác thực và quản lý danh tính.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khôi phục quyền truy cập**, **khôi phục phương tiện MFA**, **đặt lại mật khẩu**, **xác minh danh tính lại** và **đăng ký phương tiện mới**.
- Giải thích vì sao **đường khôi phục yếu nhất** có thể làm suy giảm bảo vệ của đường đăng nhập chính.
- Liên hệ yêu cầu **mức bảo đảm xác thực (AAL)**, **mức bảo đảm kiểm tra danh tính (IAL)** và chính sách quyền truy cập với quy trình phục hồi.
- So sánh yếu tố dự phòng, mã khôi phục, liên hệ khôi phục, email/SMS, help desk và tái kiểm tra danh tính theo những rủi ro riêng.
- Thiết kế trạng thái **yêu cầu → xác minh → cấp quyền giới hạn → liên kết phương tiện mới → khôi phục hoàn tất**.
- Bảo vệ chống lộ mã, giả mạo help desk, SIM swap, chiếm hộp thư, thay kênh liên hệ và lạm dụng phiên hiện hữu.
- Xác định khi nào cần **thu hồi yếu tố, phiên/token và cảnh báo qua kênh độc lập**.
- Kiểm thử các ca bình thường và bất thường, có tiêu chí rõ về **bảo đảm được khôi phục**.

## 2. Đặt lại mật khẩu không đồng nghĩa khôi phục an toàn

Một số thao tác thường bị gộp dưới nút “Khôi phục tài khoản” nhưng có mục tiêu khác nhau:

| Thao tác | Điều thay đổi | Điều phải bảo vệ |
| --- | --- | --- |
| **Đặt lại mật khẩu** | Thay một yếu tố *điều biết* | Quyền yêu cầu reset, token một lần, thông báo và phiên |
| **Khôi phục phương tiện MFA** | Thêm/thay authenticator bị mất | Quyền được liên kết phương tiện mới với **đúng tài khoản** |
| **Khôi phục quyền truy cập** | Cho phép người dùng quay lại một hoặc nhiều dịch vụ | Bằng chứng đủ cho **mức quyền và hành động** được cấp |
| **Tái kiểm tra danh tính (re-proofing)** | Xác minh lại danh tính người yêu cầu khi những bằng chứng cũ không còn dùng được | Độ tin cậy của quy trình xác minh ngoài các yếu tố đã mất |
| **Thu hồi phương tiện bị chiếm** | Vô hiệu hóa credential/seed/token cũ | Ngăn kẻ khác tiếp tục dùng yếu tố hoặc phiên bị lộ |
| **Khôi phục qua IdP/SSO** | Khôi phục khả năng xác thực tại nguồn danh tính liên kết | Tác động tới **mọi ứng dụng phụ thuộc** vào nguồn đó |

Một đường dẫn email có thể được dùng để **kiểm tra quyền truy cập hộp thư hoặc khởi tạo quy trình reset**, nhưng **quyền đọc email không tự chứng minh người gửi yêu cầu đáp ứng mức MFA ban đầu**. Tương tự, người biết mật khẩu nhưng mất khóa FIDO2 không nên tự thêm một khóa mới mà không có bước xác minh phù hợp.

## 3. Mức bảo đảm phải gắn với một sự kiện xác thực thực tế

**AAL (Authentication Assurance Level)** mô tả mức bảo đảm của **quá trình xác thực**, không phải nhãn vĩnh viễn trên tài khoản. **IAL (Identity Assurance Level)** liên quan chất lượng kiểm tra và liên kết danh tính lúc đăng ký hoặc xác minh lại. **FAL (Federation Assurance Level)** liên quan mức bảo đảm của giao thức liên kết/khẳng định giữa IdP và RP.

Ba khái niệm này cần được phân biệt:

- Một người đã được kiểm tra danh tính rất kỹ **vẫn không tự có một phiên MFA mạnh** nếu họ vừa đăng nhập bằng phương thức yếu.
- Một passkey có thể xác thực mạnh **nhưng vẫn có thể bị gắn sai tài khoản** qua quy trình recovery/enrollment không an toàn.
- Một assertion SSO được ký đúng **không chứng minh phương thức khôi phục đạt mức bảo đảm RP yêu cầu**, nếu RP không kiểm tra ngữ cảnh và thời điểm xác thực.

### “Duy trì mức bảo đảm phù hợp” nghĩa là gì?

1. **Không tự nâng mức bảo đảm:** sau khi xác minh bằng một kênh yếu, không đánh dấu phiên là đã đạt AAL cao chỉ vì tài khoản trước đó yêu cầu MFA.
2. **Bảo vệ quyền cấp lại credential:** chỉ liên kết phương tiện mới sau quy trình chứng minh quyền kiểm soát tài khoản phù hợp với rủi ro.
3. **Không cấp quyền vượt bằng chứng:** nếu người dùng chưa hoàn tất phục hồi đủ mạnh, hạn chế quyền hoặc từ chối thao tác nhạy cảm theo chính sách.
4. **Xem xét trường hợp đặc biệt có căn cứ:** các tiêu chuẩn có những quy định phục hồi/đăng ký lại riêng; **không suy rằng lúc nào cũng phải dùng chính yếu tố đã mất**.
5. **Khôi phục mức cao bằng xác thực mới:** sau khi hoàn thành liên kết phương tiện, người dùng phải thực hiện xác thực đáp ứng chính sách trước khi được ghi nhận mức bảo đảm tương ứng.

**Lưu ý:** Không tồn tại một quy tắc chung “chỉ cần email + 24 giờ chờ là tương đương AAL2/AAL3”. Khi tổ chức tuyên bố tuân thủ NIST, phải đối chiếu chính xác các quy định **account recovery, authenticator binding, re-proofing và AAL** trong phiên bản tiêu chuẩn áp dụng.

## 4. Threat model: ai có thể lợi dụng recovery?

| Đối tượng/khả năng | Mục tiêu tấn công | Điểm yếu bị nhắm |
| --- | --- | --- |
| Kẻ có **mật khẩu đã lộ** | Thêm MFA của mình thay vì vượt MFA hiện có | “Đăng nhập bằng mật khẩu rồi thêm thiết bị” |
| Kẻ chiếm **hộp thư** | Dùng email reset để lấy lại tài khoản | Coi email là đủ để vô hiệu hóa MFA |
| Kẻ thực hiện **SIM swap** | Nhận mã SMS khôi phục | Đổi chủ SIM/số hoặc chuyển mạng giữ số |
| Kẻ giữ **phiên web bị đánh cắp** | Xóa authenticator, đổi email recovery | Không yêu cầu xác thực lại trước thay đổi |
| Kẻ có **mã khôi phục lộ** | Vượt qua yếu tố đã mất | Mã không one-time hoặc không bị giới hạn thử |
| Kẻ giả danh khi gọi hỗ trợ | Lừa nhân viên reset MFA | Kiểm tra thông tin công khai, thiếu quy trình |
| Người nội bộ vượt quyền | Thay phương tiện của người khác | Quyền reset quá rộng, thiếu audit/phê duyệt |
| Kẻ gây rối | Khóa tài khoản người hợp lệ qua yêu cầu recovery giả | Không có kiểm soát chống từ chối dịch vụ |
| Kẻ kiểm soát IdP | Tạo phiên ở nhiều ứng dụng phụ thuộc | Quản trị liên kết danh tính và recovery tập trung bị chiếm |

**Tài sản cần bảo vệ** không chỉ là mật khẩu mà còn gồm: danh tính được liên kết, phương tiện MFA đã đăng ký, phương tiện dự phòng, kênh khôi phục, recovery code, session/refresh token, quyền quản trị, log và lịch sử thay đổi.

### Câu hỏi kiểm tra nhanh

Nếu kẻ tấn công có **mật khẩu nhưng không có MFA**, họ có thể đăng ký MFA mới không? Nếu có **email nhưng không có mật khẩu/MFA**, họ có thể được hỗ trợ xóa MFA không? Nếu có **phiên cũ**, họ có thể đổi kênh khôi phục trước khi thêm thiết bị mới không?

Bất kỳ câu trả lời “có” nào đều phải được giải thích bằng **bằng chứng, điều kiện và giới hạn quyền** cụ thể, không dựa vào việc quy trình có nhiều màn hình.

## 5. Những đường phục hồi phổ biến và giới hạn

| Đường khôi phục | Có thể hữu ích khi | Rủi ro/bảo đảm cần đánh giá |
| --- | --- | --- |
| **Authenticator dự phòng đã đăng ký** | Mất một trong nhiều khóa/thiết bị | Kiểm tra đúng phương tiện còn hoạt động, mức xác thực và quyền thay yếu tố |
| **Mã khôi phục dùng một lần** | Mất phương tiện chính nhưng còn bộ mã được cấp trước | Có thể bị sao chép/phishing; kiểm soát entropy, lưu trữ, one-use, rate limit |
| **Khôi phục qua authenticator khác** | Còn một yếu tố đã bind ở mức phù hợp | Một yếu tố còn lại không tự đủ mọi chính sách; xét mức bảo đảm |
| **Email xác minh** | Liên hệ, gửi cảnh báo, hỗ trợ một phần recovery | Không tự đồng nghĩa MFA; email có thể bị chiếm hoặc đồng bộ |
| **SMS/thoại** | Người dùng thiếu ứng dụng, có số đã đăng ký | SIM swap/porting; PSTN là phương thức bị hạn chế trong OOB theo NIST |
| **Người liên hệ khôi phục** | Có cơ chế xác minh bổ sung được thiết kế trước | Dễ bị thông đồng, social engineering; không coi lời xác nhận đơn giản là MFA |
| **Help desk có kiểm soát** | Không còn phương tiện hợp lệ; cần đánh giá thủ công | Giả mạo danh tính, lạm quyền, sai sót con người |
| **Tái kiểm tra danh tính** | Thiếu bằng chứng sử dụng credential cũ | Phải chống giấy tờ giả, lộ dữ liệu và sai liên kết với tài khoản |
| **Break-glass** | Sự cố nghiêm trọng với tài khoản vận hành đặc biệt | Phải được quản trị riêng; không là đường recovery thông thường |

**Thứ tự ưu tiên hợp lý:** tận dụng **phương thức dự phòng đủ bảo đảm đã đăng ký trước** trước khi xét các đường chứng minh danh tính lại phức tạp hoặc yếu hơn.

## 6. Quy trình tổng thể: phục hồi không phải một nút “bỏ MFA”

```mermaid
flowchart TD
    A["Người dùng yêu cầu khôi phục"] --> B["Đánh giá tài khoản và rủi ro"]
    B --> C{"Còn phương tiện dự phòng đạt policy?"}
    C -->|"Có"| D["Xác thực bằng phương tiện dự phòng"]
    C -->|"Không"| E["Quy trình recovery / re-proofing được duyệt"]
    E --> F{"Bằng chứng và thẩm quyền đủ?"}
    F -->|"Không"| X["Từ chối hoặc hỗ trợ an toàn"]
    F -->|"Có"| G["Trạng thái phục hồi có kiểm soát"]
    D --> H["Đăng ký và xác minh phương tiện mới"]
    G --> H
    H --> I["Thu hồi phương tiện không còn tin cậy"]
    I --> J["Xử lý phiên/token + thông báo độc lập"]
    J --> K["Xác thực lại ở mức cần cấp quyền"]
    K --> L["Khôi phục quyền phù hợp + đóng hồ sơ"]
```

Các giai đoạn phải **có trạng thái phía server**, không chỉ trang giao diện. Người dùng không được tạo phiên quyền cao chỉ bằng việc **bắt đầu** recovery hoặc nhận được email báo đang xử lý.

### Trạng thái minh họa

```text
RECOVERY_REQUESTED
    |
    v
EVIDENCE_PENDING -- hủy / hết hạn / sai quá giới hạn --> CLOSED_DENIED
    |
    | Bằng chứng phù hợp được kiểm tra
    v
RECOVERY_AUTHORIZED
    |
    | Liên kết và xác minh authenticator mới
    v
NEW_FACTOR_VERIFIED
    |
    | Thu hồi yếu tố cũ + rà soát session/token
    v
RECOVERY_COMPLETED

Mọi trạng thái: nếu có dấu hiệu chiếm quyền -> SUSPENDED_FOR_REVIEW
```

Trạng thái **RECOVERY_AUTHORIZED** không đồng nghĩa đã có phiên MFA mới. Nó chỉ cho phép những bước recovery được chính sách quy định.

## 7. Chuẩn bị trước khi mất thiết bị

Một quy trình phục hồi an toàn bắt đầu **từ lúc đăng ký MFA**, chứ không phải sau sự cố.

- Khuyến khích đăng ký **ít nhất một authenticator dự phòng** khi chính sách và khả năng sử dụng cho phép.
- Cấp **recovery codes** an toàn nếu phương án này được hỗ trợ và chấp nhận; giải thích chúng là **bí mật có thể dùng để lấy lại quyền truy cập**.
- Định nghĩa **kênh liên hệ đã được xác minh**, cơ chế cập nhật kênh và cách cảnh báo khi thay đổi.
- Cung cấp phương thức phù hợp cho người **không có smartphone**, người dùng thiết bị hỗ trợ hoặc người cần khả năng tiếp cận.
- Với tài khoản quan trọng, xem xét **hai khóa riêng biệt** được giữ ở những nơi khác nhau; không sao chép seed OTP vô kiểm soát.
- Công bố quy trình hỗ trợ, người chịu trách nhiệm, cách xác minh và thời gian/điều kiện xử lý theo chính sách.

**Tránh nghịch lý:** muốn đăng ký yếu tố dự phòng lại phải xác thực bằng đúng yếu tố đang bị mất. Người dùng nên được chuẩn bị trước khi tình huống đó xảy ra.

## 8. Authenticator dự phòng: ít hạ bảo đảm nhất khi thực hiện đúng

Ví dụ nhân viên đã đăng ký **hai khóa FIDO2** tại IdP. Một khóa bị mất, khóa còn lại vẫn dùng được.

Một đường xử lý khả thi:

1. Người dùng truy cập dịch vụ qua kênh chính thức.
2. Đăng nhập/xác thực bằng **khóa dự phòng còn hiệu lực** ở mức chính sách yêu cầu.
3. Yêu cầu **xác thực lại** trước khi thêm khóa thay thế nếu thao tác được xếp loại nhạy cảm.
4. Đăng ký khóa mới bằng **challenge riêng**; kiểm tra credential mới thuộc đúng account.
5. Thu hồi khóa mất, thông báo thay đổi và kiểm tra các phiên có nguy cơ.
6. Lưu bằng chứng phục hồi và hoàn tất.

Trong nhiều trường hợp, đây là **thay thế authenticator** hơn là một ngoại lệ hạ bảo đảm, bởi người dùng vẫn có phương tiện mạnh đã được đăng ký.

**Cần phân biệt:** hai điện thoại cùng dùng một **TOTP seed được sao chép** không tương đương hai authenticator độc lập có thể thu hồi riêng. Nếu một thiết bị chứa seed chung bị chiếm, **cần xoay vòng seed chung** theo chính sách.

## 9. Mã khôi phục dùng một lần: nhỏ nhưng đặc biệt nhạy cảm

**Recovery code** thường được phát trước khi sự cố để người dùng cất giữ độc lập với thiết bị chính. Nó khác với TOTP:

- Không được sinh từ một seed TOTP chung theo thời gian.
- Thường là một **mã dự phòng có thể tiêu thụ một lần**, không phải mã luân phiên mỗi 30 giây.
- Có thể làm cơ sở cho **một bước recovery**, nhưng không mặc định cấp mọi quyền hay nâng trạng thái xác thực lên AAL cao.

### Yêu cầu an toàn

1. Sinh mã bằng **CSPRNG**, có entropy phù hợp với độ rủi ro và tiêu chuẩn áp dụng.
2. Cấp trong **phiên đủ tin cậy**, giải thích cách lưu ở nơi bảo vệ, độc lập với thiết bị chính.
3. Ở server, lưu **giá trị kiểm chứng được bảo vệ**; với mã ngẫu nhiên đủ entropy có thể dùng hàm băm hoặc HMAC phù hợp, tránh lưu mã nguyên văn để truy xuất.
4. Giới hạn thử, theo dõi bất thường và chống enumeration; **không reset lượt sai tùy tiện mỗi khi yêu cầu lại mã**.
5. Áp dụng **thời hạn, trạng thái và one-use** theo thiết kế; sử dụng thành công phải vô hiệu hóa mã một cách **nguyên tử**.
6. Thông báo khi mã được dùng hoặc khi bộ mã được tạo lại; không gửi bộ mã thật qua ticket/chat.
7. Cho phép thu hồi bộ mã cũ, phát bộ mới sau xác minh phù hợp và ghi nhận sự kiện.

### Ví dụ quy tắc sử dụng

```text
recovery_request: REQ-1042
account: ACCOUNT-42
requested_action: REBIND_MFA
recovery_code_status: AVAILABLE

Nếu mã khớp và chưa sử dụng:
    đánh dấu CONSUMED atomically
    cho phép đi tiếp quy trình bind phương tiện mới
    không tự cấp session admin hoặc coi là đã đạt MFA mạnh

Nếu mã sai/hết hạn/đã dùng:
    từ chối, ghi số lần thử và áp chính sách bảo vệ
```

**Mã khôi phục dễ bị phishing như một bí mật có thể nhập lại.** Nếu người dùng đưa mã cho trang giả, người khác có thể sử dụng trước. Vì vậy không dựa hoàn toàn vào việc mã “khó đoán” để chống lừa đảo.

## 10. Email, SMS và số điện thoại: kênh liên hệ không tự là quyền khôi phục

### Email

Một email reset có thể chứng minh **người yêu cầu đang truy cập hộp thư tại thời điểm đó**. Nó **không tự chứng minh** chủ tài khoản vẫn kiểm soát các yếu tố MFA cũ, danh tính pháp lý, hoặc một xác thực đa yếu tố mới vừa diễn ra.

Rủi ro gồm: mật khẩu email bị lộ, phiên email còn mở trên thiết bị khác, tự động chuyển tiếp, hộp thư dùng chung và tài khoản đồng bộ bị chiếm.

### SMS/thoại

Số điện thoại có thể bị **SIM swap, chuyển mạng giữ số, đổi chủ thuê bao hoặc chuyển tiếp**. Theo NIST SP 800-63B-4, dùng PSTN cho **xác thực ngoài băng** thuộc nhóm phương thức **restricted**, cần xem điều kiện và kiểm soát tương ứng.

### Hệ quả cho recovery

- Email/SMS có thể là **kênh thông báo hoặc một mảnh của quy trình kiểm chứng**, không mặc định được dùng một mình để hạ MFA.
- Thay email/số nhận thông báo là **thao tác nhạy cảm**; không để kênh vừa đổi thành bằng chứng duy nhất cho các thao tác tiếp theo.
- Khi kênh cũ đã mất, sử dụng **quy trình riêng** có xác minh tương xứng thay vì gửi một liên kết tới địa chỉ mới do người yêu cầu tự khai.
- Thất bại chuyển phát hoặc không phản hồi **không có nghĩa người dùng đã đồng ý**.

**Không quảng bá “khôi phục qua email” là một sự kiện MFA đạt AAL2 chỉ vì email có hộp thư riêng.**

## 11. Đổi kênh khôi phục là một thao tác xác thực nhạy cảm

Kẻ tấn công có phiên bị đánh cắp có thể thực hiện chuỗi:

1. Đổi email khôi phục từ A sang B do mình kiểm soát.
2. Yêu cầu reset yếu tố MFA.
3. Nhận mã ở B.
4. Đăng ký passkey/TOTP mới rồi xóa thiết bị cũ.

Nếu hệ thống không xem **đổi kênh** là hành động nhạy cảm, bảo vệ MFA ở trang đăng nhập sẽ bị vượt qua.

### Kiểm soát đề xuất

- Yêu cầu **reauthentication/step-up** phù hợp trước khi đổi kênh liên hệ quan trọng.
- Thông báo qua **kênh đã xác minh trước thay đổi** khi có thể và theo chính sách.
- Đánh giá **chuỗi thay đổi liên tiếp**; không cho một kênh mới tự động lập tức phê duyệt thay yếu tố khác.
- Hạn chế quyền trong giai đoạn rủi ro cao hoặc áp thời gian chờ có kiểm soát khi phù hợp.
- Ghi kênh cũ, kênh mới theo cách bảo vệ quyền riêng tư và có audit đầy đủ.
- Nếu chủ tài khoản báo “Không phải tôi”, bắt đầu **quy trình ứng cứu**, không chỉ gửi email thêm lần nữa.

**Một địa chỉ mới xác nhận nhận được email không tự chứng minh việc đổi địa chỉ là do chủ tài khoản hợp pháp yêu cầu.**

## 12. Help desk và khôi phục có người xử lý

Hỗ trợ thủ công là kênh hữu ích khi mọi phương tiện đã mất, nhưng cũng là mục tiêu của **social engineering**.

**Quy trình tối thiểu nên xác định:**

- **Danh tính người yêu cầu** và tài khoản đích dựa trên nguồn tin cậy; không chỉ tên, ngày sinh, bộ phận hoặc thông tin có trên mạng.
- **Bằng chứng phục hồi** được chính sách chấp nhận, có thể bao gồm re-proofing theo mức rủi ro và quy định.
- **Thẩm quyền nhân viên hỗ trợ:** ai được bắt đầu, ai được phê duyệt, ai được thực thi reset.
- **Phân tách nhiệm vụ** hoặc phê duyệt hai bên cho tài khoản có quyền cao khi cần.
- **Bước người dùng tham gia** theo quy trình xác minh, thay vì nhân viên tự đặt một mật khẩu hoặc thêm credential tùy ý.
- **Thông báo độc lập** và ticket có nhật ký rõ về người thao tác, lý do và kết quả.
- **Giới hạn lượt yêu cầu**, chống quấy rối/từ chối dịch vụ và có đường khiếu nại.

### Tránh những cách làm sai

- “Đọc đúng ngày sinh và bốn số cuối điện thoại thì được reset MFA”.
- “Nhân viên hỗ trợ có quyền xóa tất cả authenticator mà không cần ghi lý do”.
- “Gửi mã OTP của người dùng cho nhân viên để họ kiểm tra”.
- “Sau khi reset, cấp ngay tài khoản quản trị đầy đủ dù chưa xác thực lại”.

**Help desk không phải ngoại lệ nằm ngoài bảo mật.** Đây là một thành phần của **đường xác thực/khôi phục**, phải có kiểm soát danh tính, phân quyền và truy vết tương xứng.

## 13. Tái kiểm tra danh tính (re-proofing) khi đã mất mọi yếu tố

Nếu người dùng **không còn authenticator hoặc recovery code hợp lệ**, tổ chức có thể cần tái kiểm tra danh tính theo chính sách đã công bố.

Một thiết kế phải cân nhắc:

1. **Nguồn bằng chứng độc lập:** dữ liệu nào có thể xác minh mà không chỉ dựa vào email/số vừa mất?
2. **Chống giả mạo:** giấy tờ, video, cuộc gọi, đặc điểm sinh trắc hoặc dữ liệu hồ sơ có thể bị giả, tái sử dụng hoặc lộ.
3. **Liên kết chính xác:** danh tính đã kiểm tra được ánh xạ với **đúng account nội bộ**, không nhầm người cùng tên.
4. **Quyền riêng tư:** chỉ thu thập dữ liệu cần thiết; giới hạn mục đích, quyền truy cập và thời gian lưu.
5. **Năng lực người kiểm tra/nhà cung cấp:** quy trình có phù hợp mức IAL/tính pháp lý được yêu cầu không?
6. **Bằng chứng quyết định:** lưu kết quả và nguồn phê duyệt ở mức kiểm toán cần thiết; không lưu tràn lan ảnh giấy tờ nếu không có căn cứ.
7. **Khả năng tiếp cận:** có phương án cho người không thể dùng một loại giấy tờ/thiết bị hoặc không thể xác minh trực tuyến.

**Re-proofing không đồng nghĩa “đăng nhập bằng MFA”.** Nó có thể là bước xác minh chủ tài khoản để **cho phép đăng ký authenticator mới**, sau đó người dùng vẫn phải thực hiện một **sự kiện xác thực mới** ở mức cần thiết.

Tham khảo khái niệm proofing trong [NIST SP 800-63A-4](https://pages.nist.gov/800-63-4/sp800-63a.html).

## 14. Người liên hệ khôi phục và chứng thực xã hội

Một số sản phẩm dùng **recovery contact**: người được chỉ định từ trước hỗ trợ chủ tài khoản khi mất thiết bị.

Lợi ích: không phụ thuộc hoàn toàn vào một hộp thư hoặc số điện thoại, dễ tiếp cận với người không có nhiều thiết bị.

Rủi ro:

- Người liên hệ bị lừa, mất tài khoản hoặc thông đồng.
- Người thân/đồng nghiệp không biết cách xác minh người yêu cầu.
- Người liên hệ rời tổ chức, đổi số, chết hoặc không còn phù hợp.
- Một thao tác “đồng ý” đơn giản có thể bị hiểu nhầm là xác thực chủ tài khoản.

**Kiểm soát gợi ý:** đăng ký liên hệ từ trước khi tài khoản còn tin cậy; hạn chế thay liên hệ; thông báo khi đổi; cân nhắc nhiều người hoặc bằng chứng bổ sung tùy rủi ro; giới hạn quyền của liên hệ ở **hỗ trợ recovery**, không cho đăng nhập trực tiếp như chủ tài khoản.

**Không mặc nhiên coi xác nhận của một người quen là bằng chứng đáp ứng AAL**. Phải đối chiếu quy định recovery và phương án bảo đảm thực tế.

## 15. Phân tầng chính sách theo mức rủi ro

Một **ma trận quyết định recovery** giúp đội vận hành tránh tùy tiện:

| Tình huống | Bằng chứng có thể còn | Cách xử lý phù hợp hơn | Quyền sau bước đầu |
| --- | --- | --- | --- |
| Mất một khóa, còn khóa FIDO2 dự phòng | Authenticator đã bind còn hoạt động | Xác thực mạnh rồi thay khóa | Theo mức xác thực thực tế và quyền |
| Mất TOTP, còn mã khôi phục | Recovery code được cấp trước | Kiểm tra mã một lần, đánh giá rủi ro, bind yếu tố mới | Chỉ những bước được policy recovery cho phép đến khi đủ bảo đảm |
| Mất thiết bị và nghi email bị chiếm | Không tin email là kênh duy nhất | Tạm hạn chế, kiểm tra danh tính qua quy trình độc lập | Không cấp đặc quyền ngay |
| Tài khoản nhân viên bình thường mất hết yếu tố | Không còn authenticator | Help desk/re-proofing đúng thẩm quyền | Giới hạn khi bằng chứng chưa hoàn tất |
| Tài khoản quản trị mất hết yếu tố | Rủi ro rất cao | Phục hồi có phê duyệt tách biệt, giám sát, xác thực mạnh mới | Không tự cấp quyền admin qua email |
| Tài khoản bị khóa/nghi chiếm | Bằng chứng cũ đáng ngờ | Ứng cứu trước, xác minh độc lập và thu hồi credential | Chặn hoặc hạn chế theo chính sách |
| Đối tác/nhân viên nghỉ việc | Quyền truy cập có thể không còn | Xác minh trạng thái hợp đồng/vai trò trước recovery | Không phục hồi quyền đã thu hồi |

Bảng này **không ấn định một số bằng chứng chung cho mọi AAL**. Khi hệ thống cần tuân thủ chuẩn, phải áp dụng đúng **loại recovery, mức danh tính và yêu cầu xác thực** của phiên bản tiêu chuẩn còn hiệu lực.

### Khi nào nên từ chối?

- Không xác lập được account đúng người, hoặc có dấu hiệu giả mạo chưa giải quyết.
- Kênh duy nhất người yêu cầu kiểm soát **chính là kênh bị nghi xâm phạm**.
- Phục hồi sẽ cấp quyền bị thu hồi hoặc quyền trái chính sách.
- Không có phương án đạt mức bảo đảm cần thiết cho tài nguyên nhạy cảm.
- Quy trình được yêu cầu vi phạm nghĩa vụ pháp lý/hợp đồng hoặc yêu cầu kiểm soát bắt buộc.

**Từ chối một đường recovery yếu** không đồng nghĩa bỏ mặc người dùng: cần cung cấp đường hỗ trợ an toàn và minh bạch về các bước cần thiết.

## 16. Phiên recovery không phải phiên sử dụng dịch vụ đầy đủ

Có thể cần cho người dùng thực hiện một số bước recovery ngay khi chưa có MFA bình thường. Nhưng phạm vi phải **hạn chế theo mục đích**.

Ví dụ **recovery grant** phía server:

```yaml
recovery_request_id: "REC-2048"
subject_id: "ACCOUNT-42"
purpose: "REBIND_AUTHENTICATOR"
status: "EVIDENCE_VERIFIED"
allowed_actions:
  - "REGISTER_NEW_AUTHENTICATOR"
  - "VERIFY_NEW_AUTHENTICATOR"
expires_at: "2030-06-10T09:15:00Z"
max_uses: "policy-defined"
assurance_claim: "recovery-only; not an AAL elevation"
```

Đây là **mẫu khái niệm**, không phải token được phép gửi nguyên ra client.

Các quy tắc cốt lõi:

- Grant có **thời hạn**, được ràng buộc với account/yêu cầu và có thể gắn với session hợp lệ.
- Grant **không tự dùng để xem dữ liệu nhạy cảm, cấp quyền, chuyển tiền hoặc đổi một kênh khác**.
- Các bước bind mới chỉ được gọi bằng grant/phiên được phép; chống CSRF, replay và cạnh tranh đồng thời.
- Nếu recovery bị hủy, hết hạn hoặc nghi chiếm, **vô hiệu hóa grant**.
- Khi đăng ký xong, người dùng phải xác thực bằng phương tiện mới **theo policy thực tế** trước khi cấp quyền tương ứng.

**“Cho phép đăng ký lại MFA” không đồng nghĩa “MFA đã được xác minh đủ để dùng mọi chức năng”.**

## 17. Liên kết authenticator mới: tách phê duyệt khỏi kích hoạt

Khi recovery đã được chấp thuận, **đăng ký yếu tố mới** vẫn phải có các bước xác minh độc lập.

### Ví dụ với passkey

1. Verifier xác định account chính xác từ **recovery request được duyệt**.
2. Phát **challenge WebAuthn registration riêng**, đúng RP ID và origin.
3. Authenticator tạo credential mới; ứng dụng kiểm tra registration response, challenge, các điều kiện UV/attestation nếu policy yêu cầu.
4. Lưu credential ID/public key gắn với đúng account, không tin account ID do client tự sửa.
5. Kết thúc trạng thái pending chỉ khi đăng ký được kiểm tra hợp lệ.
6. Thông báo qua kênh đã tin cậy trước thay đổi khi còn khả thi.

### Ví dụ với TOTP

1. Sinh **seed mới bằng CSPRNG**, không tái sử dụng seed bị mất/lộ.
2. Hiển thị QR trong phiên recovery được bảo vệ, không gửi QR qua email hoặc dịch vụ QR công cộng.
3. Giữ seed ở trạng thái **PENDING**.
4. Yêu cầu mã TOTP đầu tiên và xác minh ở server trước khi chuyển **ACTIVE**.
5. Thu hồi seed cũ nếu không còn tin cậy, xử lý replay/rate limit và audit.

**Bước recovery cho phép bắt đầu đăng ký; bằng chứng đăng ký chứng minh authenticator mới được liên kết đúng.** Không bỏ qua phần sau vì help desk đã đánh dấu ticket “được duyệt”.

## 18. Mất thiết bị và thiết bị bị chiếm là hai tình huống khác nhau

**Mất thiết bị nhưng chưa có bằng chứng bị chiếm:** rủi ro vẫn tồn tại, cần xét liệu thiết bị có khóa màn hình/khóa riêng bảo vệ, có authenticator dự phòng không và mức nhạy cảm của tài khoản.

**Nghi bị chiếm hoặc có bằng chứng lộ:** phải ưu tiên **incident response** và coi credential/session liên quan có thể không còn tin cậy.

| Hành động | Mất thiết bị, chưa rõ bị chiếm | Thiết bị bị chiếm hoặc nghi lộ mạnh |
| --- | --- | --- |
| Xác thực bằng phương tiện dự phòng | Ưu tiên nếu còn | Chỉ dùng phương tiện được đánh giá **không cùng bị chiếm** |
| Thu hồi phương tiện cũ | Theo chính sách rủi ro, có thể cần sớm | Ưu tiên thu hồi và ngăn sử dụng tiếp |
| Seed TOTP dùng chung nhiều máy | Đánh giá có cần thay seed | **Xoay vòng seed** nếu nghi lộ |
| Session/refresh token | Rà soát, thu hồi theo nguy cơ | Ưu tiên hủy những phiên/token có khả năng bị lộ |
| Thông báo chủ tài khoản | Có | Cảnh báo và hướng dẫn hành động an toàn |
| Kiểm tra hoạt động gần đây | Nên có | Cần điều tra theo quy trình ứng cứu |
| Quyền nhạy cảm | Xác thực lại trước khi dùng | Có thể tạm hạn chế cho tới khi xác minh xong |

**Không phục hồi thiết bị mới rồi để mọi phiên cũ tiếp tục hoạt động vô điều kiện.** Thay authenticator chưa chắc làm **cookie, access token hoặc refresh token cũ** mất hiệu lực; việc đó cần chính sách và cơ chế thu hồi riêng.

## 19. Thu hồi yếu tố và phiên sau khi khôi phục

Một lần recovery thành công nên kích hoạt rà soát:

- Những authenticator nào **đã mất, nghi lộ hoặc không còn được người dùng kiểm soát**?
- Có credential mới nào **không do người dùng hợp pháp đăng ký**?
- Có phiên trên thiết bị lạ, session cookie/refresh token lâu ngày hoặc grant step-up còn sống không?
- Email/số liên hệ, recovery contacts, mã dự phòng và thiết bị tin cậy có bị thay đổi không?
- Quyền truy cập hiện tại có còn phù hợp với vai trò, trạng thái hợp đồng và mức bảo đảm vừa đạt không?

Một thiết kế có thể buộc **đăng nhập lại** sau khi hoàn tất recovery. Với tài khoản rủi ro cao hoặc nghi chiếm, cần cân nhắc **đăng xuất các phiên khác**, thu hồi refresh token và giám sát hậu sự cố theo chính sách.

### Federation

Nếu IdP xử lý recovery, các RP có thể vẫn giữ **phiên riêng**. Không mặc nhiên tin rằng “đã reset MFA tại IdP” sẽ tự chấm dứt phiên ở mọi ứng dụng. Cần xem khả năng lan truyền sự kiện, logout, thu hồi token và khoảng trễ áp dụng ở từng RP.

## 20. Thông báo độc lập để chủ tài khoản phát hiện recovery trái phép

**Các sự kiện nên được xem xét cảnh báo:**

- Bắt đầu yêu cầu recovery nghiêm trọng.
- Recovery code được sử dụng.
- Help desk phê duyệt hoặc reset MFA.
- Thêm/xóa authenticator.
- Đổi email/số hoặc liên hệ khôi phục.
- Thay đổi quyền sau recovery.

**Kênh nhận cảnh báo** nên ưu tiên các kênh **đã xác minh trước thay đổi**, khi còn đáng tin, thay vì chỉ dùng kênh vừa được thêm. Nếu kênh cũ không còn, hệ thống cần đường xử lý khác có kiểm toán và không được đánh dấu “chủ tài khoản đã nhận” chỉ vì thông điệp được tạo.

### Thông báo mẫu

> **Thông báo bảo mật: phương tiện đăng nhập đã được thay đổi**
>
> Một phương tiện MFA mới đã được đăng ký cho tài khoản **n•••@example.test** lúc **09:30 ngày 10/06/2030 (UTC+7)** thông qua quy trình khôi phục.
>
> Nếu bạn vừa thực hiện khôi phục, hãy kiểm tra danh sách phương tiện và phiên đang hoạt động trong ứng dụng chính thức. Nếu **không phải bạn**, hãy mở ứng dụng/địa chỉ dịch vụ bạn đã biết và dùng mục **Báo cáo tài khoản bị chiếm** hoặc kênh hỗ trợ chính thức.
>
> Không cung cấp mật khẩu, mã OTP, recovery code hoặc PIN cho bất kỳ ai để “xác nhận thông báo”.

**Thông báo chỉ là lớp phát hiện và ứng cứu**, không thay thế bằng chứng cần có **trước khi** thêm phương tiện.

## 21. Khôi phục qua IdP và ứng dụng liên kết

Với SSO, phải xác định **nơi sở hữu danh tính và authenticator**:

| Trường hợp | Bên thường sở hữu recovery | Trách nhiệm phía ứng dụng |
| --- | --- | --- |
| MFA đăng nhập được quản lý tại IdP | IdP/IAM | Kiểm tra assertion/token, thời điểm/mức bảo đảm, trạng thái tài khoản và phiên RP |
| Ứng dụng giữ **passkey riêng** cho hành động nhạy cảm | Ứng dụng/RP | Quản lý rebind, recovery và revoke credential local |
| Ứng dụng dùng MFA tập trung, duyệt giao dịch local | IdP khôi phục xác thực; ứng dụng bảo vệ giao dịch | Không coi recovery tại IdP là **phê duyệt giao dịch** |
| Đối tác đăng nhập từ IdP ngoài | IdP đối tác theo hợp đồng, RP quyết định mức tin | Kiểm tra issuer, mapping danh tính, nghĩa `acr/amr`, rủi ro khôi phục |
| Workload/service account | Chính sách định danh máy riêng | Quản lý khóa/chứng thư/managed identity, không bắt nhân viên reset MFA người dùng |

**Một khẳng định `acr` hoặc thời điểm token mới không tự chứng minh recovery đã khôi phục đủ mức bảo đảm**. RP cần kiểm tra **sự kiện xác thực thực, phương thức và mức bảo đảm** theo hợp đồng IdP–RP, cùng quyền của tài khoản và thời gian phiên.

Nếu tổ chức có nhiều IdP, không dùng một chuỗi `acr=strong` chung để mặc nhiên tin các quy trình recovery có bảo đảm tương đương.

## 22. Giảm rủi ro lừa đảo, quấy rối và khóa tài khoản giả

Đường recovery thường bị lạm dụng không chỉ để chiếm quyền mà còn để gây **từ chối dịch vụ**:

- Kẻ tấn công liên tục tạo yêu cầu reset khiến người dùng nhận nhiều email/SMS.
- Form recovery để lộ tài khoản tồn tại qua thông báo lỗi khác nhau.
- Kẻ tấn công gửi yêu cầu sai khiến tài khoản hợp lệ bị khóa hoàn toàn.
- Đường dẫn recovery bị đánh cắp qua URL log, browser history hoặc hệ thống theo dõi.
- Phishing giả mạo thông báo “tài khoản cần xác minh ngay”.

### Kiểm soát

1. Thông báo kết quả yêu cầu theo cách **không dễ liệt kê tài khoản**.
2. Giới hạn tần suất theo ngữ cảnh hợp lý nhưng không khóa vô thời hạn người hợp lệ chỉ vì người lạ gửi yêu cầu sai.
3. Token/đường dẫn reset cần có **entropy cao, thời hạn ngắn, dùng một lần** và được bảo vệ khi truyền/lưu.
4. Không đưa token vào log, analytics, lịch sử URL của bên thứ ba hoặc email forwarding không kiểm soát.
5. Bảo vệ form khỏi CSRF, automation và thử mã hàng loạt theo rủi ro.
6. Hướng dẫn người dùng **tự mở website chính thức**, không nhập mã trên trang lạ.
7. Có đường hỗ trợ khi recovery bị spam hoặc khi người dùng không nhận được mã.

**Không coi email đã được gửi là bằng chứng người dùng nhận, đọc hoặc đồng ý phục hồi tài khoản.**

## 23. Tình huống thực hành A: người dùng mất điện thoại TOTP

**Bối cảnh:** một nhân viên chỉ có ứng dụng TOTP trên điện thoại đã mất, nhưng trước đó đã được cấp **mã khôi phục** và công ty có hệ thống danh tính tập trung.

### Cách làm cần tránh

- Nhân viên hỗ trợ yêu cầu mật khẩu tài khoản rồi tắt MFA vô hạn.
- Cấp lại seed TOTP cũ qua email để nhân viên quét trên điện thoại mới.
- Coi bất cứ ai đọc được mã khôi phục là đủ dùng mọi quyền quản trị ngay lập tức.

### Luồng được kiểm soát

1. Người dùng mở trang recovery chính thức; hệ thống ghi yêu cầu liên kết **đúng account**.
2. Kiểm tra mã khôi phục **được cấp trước**, giới hạn thử và tiêu thụ một lần nguyên tử.
3. Đánh giá chính sách: mã này cho phép **bắt đầu đăng ký MFA mới** hay cần thêm bằng chứng tùy rủi ro?
4. Cấp quyền hạn chế cho bước rebind, không tự mở mọi chức năng.
5. Tạo **TOTP seed mới**, QR bảo vệ và xác minh mã đầu tiên.
6. Thu hồi seed cũ của điện thoại mất; rà soát phiên/token.
7. Gửi thông báo tới kênh còn tin cậy, ghi audit và yêu cầu xác thực lại theo chính sách trước khi sử dụng ứng dụng.

**Kết quả mong đợi:** người dùng hợp lệ quay lại với authenticator mới, còn seed cũ không thể dùng; không có bước nào tự biến mã khôi phục thành một phiên mức cao khi chưa chứng minh đủ.

## 24. Tình huống thực hành B: tài khoản quản trị mất khóa FIDO2

**Bối cảnh:** quản trị viên chỉ còn quyền truy cập hộp thư, đã mất khóa FIDO2 chính và dự phòng. Chính sách yêu cầu **phương thức chống phishing** cho tài khoản quản trị.

### Thách thức

- Email không tự chứng minh quyền sở hữu khóa đã mất.
- Tài khoản quản trị có thể thay đổi cấu hình danh tính cho rất nhiều người.
- Việc mở bypass bằng mật khẩu hoặc SMS có thể làm mức bảo vệ giảm nghiêm trọng.

### Quy trình khả thi

1. **Tạm hạn chế thao tác quản trị** và xác định có nhiệm vụ khẩn cấp cần chuyển cho quản trị viên khác đang đạt chính sách không.
2. Khởi tạo recovery theo **kênh chính thức**, xác minh danh tính và quyền theo quy trình có kiểm soát.
3. Áp **phê duyệt tách biệt/dual control** nếu chính sách tài khoản đặc quyền yêu cầu.
4. Cấp hoặc liên kết **khóa mới** qua bước kiểm tra độc lập và audit; không chỉ gắn khóa do người gọi điện tự khai.
5. Thu hồi khóa cũ và những phiên/token có nguy cơ.
6. Yêu cầu đăng nhập/xác thực lại bằng phương tiện mới đạt policy trước khi phục hồi quyền quản trị.
7. Gửi cảnh báo tới kênh tin cậy và thực hiện hậu kiểm.

**Nếu chưa có bằng chứng đủ:** không cấp quyền quản trị đầy đủ; xử lý công việc qua người/đường vận hành khác đã được phê duyệt. Đây là một quyết định an toàn, không phải thất bại hỗ trợ.

## 25. Bảng lỗi triển khai cần tránh

| Lỗi | Hậu quả | Kiểm soát đúng hướng |
| --- | --- | --- |
| Email reset đủ để xóa mọi MFA | Chiếm mailbox → chiếm account | Recovery proof phù hợp và giới hạn quyền |
| Coi mã khôi phục là MFA mạnh mặc định | Tự nâng mức bảo đảm | Phân biệt recovery grant với sự kiện xác thực |
| Recovery code không one-use | Replay | Trạng thái tiêu thụ nguyên tử và rate limiting |
| Phát lại TOTP seed cũ khi đổi máy | Seed bị lộ tiếp tục dùng | Sinh seed mới, thu hồi seed cũ |
| Người dùng tự đổi recovery email bằng session yếu | Kẻ có cookie chuyển kênh về mình | Reauthentication, cảnh báo kênh cũ |
| Help desk reset theo thông tin công khai | Social engineering | Quy trình re-proofing/approval có bằng chứng |
| Nhân viên hỗ trợ tự duyệt yêu cầu của mình | Lạm quyền | Phân tách nhiệm vụ theo mức rủi ro |
| Khôi phục xong nhưng session cũ còn nguyên | Kẻ tấn công vẫn truy cập | Rà soát và thu hồi phiên/token |
| Kênh mới là nơi duy nhất nhận cảnh báo | Chủ tài khoản cũ không biết | Thông báo độc lập qua kênh đã tin cậy |
| Không kiểm tra account mapping IdP/RP | Gắn yếu tố mới sang tài khoản khác | Subject binding và kiểm tra issuer |
| Recovery grant dùng cho mọi API | Vượt phạm vi | Scope ngắn, chỉ cho rebind, enforce tại API |
| Mọi yêu cầu sai đều khóa account | Dễ bị gây gián đoạn | Rate limiting cân bằng và đường hỗ trợ |
| Giữ ảnh giấy tờ khôi phục vô hạn | Rủi ro quyền riêng tư | Tối thiểu dữ liệu và retention theo policy |
| Đánh dấu “recovered” khi chưa test yếu tố mới | Người dùng vẫn không đăng nhập được | Verify credential mới trước khi hoàn tất |
| Có đường recovery web mạnh nhưng API cũ bypass | Cùng tài khoản vẫn dễ bị chiếm | Kiểm tra mọi đường client/legacy/help desk |

## 26. Kiểm thử chấp nhận và kiểm thử âm

Chỉ thực hiện trong phạm vi **tài khoản, môi trường và phương tiện được ủy quyền**.

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Người dùng còn authenticator dự phòng đạt policy | Cho phép thay yếu tố theo đúng xác thực/step-up |
| Nhập recovery code hợp lệ lần đầu | Chỉ cho phép phạm vi recovery đã quy định |
| Dùng lại recovery code đã tiêu thụ | **Từ chối** |
| Gửi đồng thời hai yêu cầu cùng mã | Không có hai lần chấp nhận trái chính sách |
| Dò nhiều mã sai | Có giới hạn thử, cảnh báo phù hợp |
| Chỉ biết mật khẩu nhưng không có MFA | Không tự thêm authenticator mới |
| Chỉ có email bị chiếm | Không tự hạ MFA và cấp session quyền cao |
| Đổi email khôi phục rồi thêm passkey ngay | Có kiểm soát chuỗi thay đổi, kênh cũ được cảnh báo |
| Thử dùng recovery grant để xem dữ liệu nhạy cảm | **Từ chối ngoài scope** |
| Cố bind credential vào account khác | **Từ chối** |
| Passkey/TOTP mới chưa xác minh | Chưa ACTIVE, không được dùng như yếu tố hoàn chỉnh |
| Thu hồi seed/khóa cũ | Authenticator cũ không còn được chấp nhận |
| Session cũ được tạo trước recovery | Được xử lý theo chính sách revoke/reauth |
| Recovery bị hủy, hết hạn hoặc nghi lộ | Grant không còn hiệu lực |
| Help desk không có quyền phê duyệt | **Không thể thực hiện reset** |
| Giả danh nhân viên bằng thông tin công khai | Quy trình không tự cấp quyền |
| Email thông báo bị bounce | Ghi lỗi và xử lý theo policy, không đánh dấu đã đọc |
| Thông báo “Không phải tôi” | Kích hoạt ứng cứu, không yêu cầu gửi OTP |
| Phiên bị khóa nhưng đã hoàn tất re-proofing | Không cấp quyền bị thu hồi trái chính sách |
| IdP recovery thành công, RP còn phiên cũ | RP xử lý timeout/revocation theo thiết kế |
| Tài khoản quản trị recovery bằng kênh yếu | Không tự cấp lại quyền admin |
| Người dùng không thể dùng smartphone/sinh trắc | Có đường phù hợp, không mặc định bỏ bảo đảm |

**Bằng chứng mỗi phép thử:** trạng thái account và authenticator trước/sau, phương thức/assurance thực sự đạt, session/token còn hiệu lực hay không, audit, notification và quyết định cho phép/từ chối. Không ghi các **bí mật phục hồi thật** vào biên bản kiểm thử.

## 27. Bài tập tự kiểm tra

**Câu 1.** Một hệ thống dùng passkey có UV để đăng nhập, nhưng ai nhận email reset cũng có thể xóa passkey và đăng nhập chỉ bằng mật khẩu. Đường bảo vệ yếu nhất ở đâu?

**Đáp án:** **Khôi phục tài khoản**. Nó cấp quyền liên kết/bỏ yếu tố mà không có bằng chứng phù hợp, khiến lớp passkey trên đường login bị vượt qua.

**Câu 2.** Người dùng còn một khóa FIDO2 dự phòng hợp lệ. Có cần hạ chính sách MFA để thay khóa bị mất không?

**Đáp án:** Thường **không**. Có thể xác thực bằng phương tiện dự phòng đạt chính sách và thực hiện thao tác đăng ký/thu hồi theo quy trình.

**Câu 3.** Vì sao không tái cấp seed TOTP cũ qua email?

**Đáp án:** Seed là bí mật tạo nhiều OTP tương lai. Nếu thiết bị cũ đã mất hoặc bị chiếm, gửi lại seed cũ tiếp tục duy trì bí mật có nguy cơ lộ; cần **seed mới** và thu hồi seed cũ.

**Câu 4.** Một recovery code đã được dùng để bắt đầu đăng ký passkey mới. Có được coi là đã đạt mức AAL của passkey mới chưa?

**Đáp án:** **Không tự động**. Code chỉ chứng minh điều mà **quy trình recovery** được phép công nhận. Passkey mới phải được đăng ký/xác minh hợp lệ và người dùng phải có sự kiện xác thực đáp ứng policy trước khi cấp quyền tương ứng.

**Câu 5.** Help desk hỏi ngày sinh và tên người quản lý rồi đặt lại MFA cho tài khoản quản trị. Rủi ro chính?

**Đáp án:** **Social engineering và thiếu bằng chứng độc lập**. Những dữ kiện đó thường có thể bị biết trước; quyền reset tài khoản đặc quyền cần quy trình xác minh, phân quyền và phê duyệt chặt hơn.

**Câu 6.** Sau recovery tại IdP, người dùng phát hiện một phiên từ thiết bị lạ vẫn hoạt động ở ứng dụng. Vì sao?

**Đáp án:** IdP và RP có thể duy trì **phiên khác nhau**. Thu hồi authenticator hoặc reset tại IdP không mặc nhiên thu hồi cookie/token tại mọi RP; cần cơ chế và chính sách liên thông.

**Câu 7.** Một người không có điện thoại và không thể dùng vân tay. Có phải nên cấp ngoại lệ bỏ MFA vô thời hạn?

**Đáp án:** Không. Trước tiên cần **phương thức thay thế vẫn đáp ứng mức bảo đảm**, như khóa bảo mật có PIN hoặc cơ chế phù hợp được tổ chức chấp thuận. Khả năng tiếp cận phải được thiết kế từ trước.

## 28. Checklist thiết kế recovery an toàn

- [ ] Đã mô hình hóa recovery như **một đường xác thực và cấp quyền liên kết authenticator**, không chỉ reset mật khẩu.
- [ ] Có phân biệt **AAL, IAL, FAL** và mức bảo đảm thực tế của sự kiện sau recovery.
- [ ] Đã xác định tài nguyên/nhóm người dùng nào cần chính sách recovery nghiêm ngặt hơn.
- [ ] Ưu tiên **authenticator dự phòng đủ mức** trước khi dùng các đường giảm bảo đảm.
- [ ] Có recovery code an toàn nếu được hỗ trợ: **entropy, bảo vệ khi lưu, one-use, rate limit, audit**.
- [ ] Không lấy email/SMS hay việc biết thông tin công khai làm **bằng chứng MFA mạnh mặc định**.
- [ ] Đổi email, số điện thoại và liên hệ khôi phục được xem là thao tác nhạy cảm.
- [ ] Help desk có quy trình xác minh danh tính, phân quyền và phê duyệt theo rủi ro.
- [ ] Nếu cần re-proofing, có cơ chế chống giả mạo, ánh xạ đúng account và bảo vệ dữ liệu cá nhân.
- [ ] Recovery grant **chỉ cấp quyền cần để phục hồi**, không tự cấp quyền giao dịch/quản trị.
- [ ] Challenge/mã/token có hạn, gắn request/account, chống replay và race condition.
- [ ] Authenticator mới phải được **đăng ký, xác minh và kích hoạt** theo đúng giao thức.
- [ ] Seed/credential đã mất hoặc nghi lộ được thu hồi/rotate phù hợp.
- [ ] Session/refresh token và các quyền tạm sau sự cố được đánh giá, thu hồi nếu cần.
- [ ] Đã xem xét IdP/RP có phiên và cơ chế logout/revoke khác nhau.
- [ ] Thông báo phục hồi/đổi phương tiện được gửi qua **kênh đã tin cậy từ trước** khi có thể.
- [ ] Có cơ chế xử lý “Không phải tôi”, escalation và hậu kiểm.
- [ ] Đã chống enumeration, spam yêu cầu, token lộ qua URL/log và DoS.
- [ ] Có phương thức phục hồi phù hợp với người không có smartphone hoặc không thể dùng sinh trắc.
- [ ] Đường recovery không tự cấp quyền đã bị thu hồi hoặc vượt chính sách hợp đồng/pháp lý.
- [ ] Đã kiểm thử **cross-account, sai phương thức, email/SIM bị chiếm, replay, session cũ, help desk và legacy/API bypass**.
- [ ] Có owner, log đủ, retention hợp lý và bằng chứng đóng hồ sơ recovery.

## Ghi nhớ

- **Khôi phục tài khoản là một đường quay lại quyền kiểm soát danh tính**, cần bảo vệ như chính việc xác thực.
- **Không còn MFA không có nghĩa phải bỏ MFA**; hãy ưu tiên phương tiện dự phòng, mã phục hồi được cấp an toàn và quy trình xác minh độc lập.
- **Recovery không tự nâng AAL.** Chỉ cấp mức quyền tương ứng với bằng chứng thực sự được kiểm tra và chính sách đang áp dụng.
- **Email, SMS, help desk và mã khôi phục có rủi ro riêng**; không tự coi một trong số đó là thay thế tương đương cho passkey mạnh.
- **Cho phép rebind khác với cấp phiên đầy đủ**; phương tiện mới phải được xác minh trước khi kích hoạt.
- **Khi thiết bị bị nghi chiếm, phải xử lý credential, kênh khôi phục và phiên/token**, không chỉ đổi một yếu tố.
- **Thông báo độc lập, audit và đường báo cáo sự cố** giúp chủ tài khoản phát hiện recovery trái phép.
- **Đường phục hồi an toàn phải vừa bảo vệ người dùng, vừa có khả năng tiếp cận**, với quyết định phù hợp rủi ro và chuẩn áp dụng.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): account recovery, authenticator binding, bảo vệ mã và phương tiện khôi phục, quản lý phiên và mức bảo đảm.
- [NIST SP 800-63A-4 – Identity Proofing and Enrollment](https://pages.nist.gov/800-63-4/sp800-63a.html): identity proofing, bằng chứng danh tính và cân nhắc re-proofing.
- [NIST SP 800-63C-4 – Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html): quan hệ IdP/RP, bảo vệ liên kết danh tính và phiên ứng dụng phụ thuộc.
- [OWASP – Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset token, chống enumeration, giới hạn yêu cầu, thông báo và an toàn phiên.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): recovery, đổi authenticator, chống hạ MFA và phương thức dự phòng.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): reauthentication, phát hiện tấn công và bảo vệ đường đăng nhập.
- [OWASP – Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie, session/token revocation và xác thực lại.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): quản lý passkey, cơ chế xác thực mật mã và khả năng khôi phục tùy hệ sinh thái.

**Phạm vi sử dụng:** Những lưu đồ, cấu trúc dữ liệu và kịch bản trong bài là ví dụ học tập. Việc thiết kế recovery thực tế phải đối chiếu **mức bảo đảm, yêu cầu pháp lý, tiêu chuẩn đang có hiệu lực và quyền hạn của tổ chức**; không tự nhận một luồng khôi phục đạt chuẩn chỉ vì nó có nhiều bước xác minh.
