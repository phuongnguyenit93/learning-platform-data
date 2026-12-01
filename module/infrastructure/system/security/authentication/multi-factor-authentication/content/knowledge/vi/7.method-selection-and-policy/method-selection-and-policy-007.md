# Xác thực tăng cường khi thay đổi thông tin hoặc thực hiện giao dịch nhạy cảm

Một người đã đăng nhập thành công vào tài khoản có thể tiếp tục đọc thông tin thông thường mà không phải xác minh danh tính lại liên tục. Nhưng khi họ muốn **đổi email khôi phục, tắt MFA, thêm khóa đăng nhập mới, nâng quyền quản trị, đổi tài khoản nhận tiền hoặc chuyển một khoản tiền lớn**, việc dựa hoàn toàn vào phiên đăng nhập ban đầu có thể không đủ. Phiên có thể đã tồn tại từ lâu, thiết bị đang bị người khác sử dụng, hoặc cookie phiên bị đánh cắp.

**Xác thực tăng cường (step-up authentication)** là cách hệ thống **yêu cầu một mức chứng minh danh tính cao hơn hoặc mới hơn** trước khi cho phép một hành động có rủi ro. Mục đích không phải làm mọi thao tác trở nên khó khăn, mà là đặt một kiểm soát mạnh **đúng tại thời điểm hậu quả của hành động tăng lên**.

Bài thuộc chương **Lựa chọn phương thức và chính sách** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung là **kiến thức bảo mật tổng quát**, không phụ thuộc ngôn ngữ lập trình, sản phẩm ngân hàng, hệ thống định danh hay công nghệ ứng dụng cụ thể.

Sau bài học, bạn có thể:

1. Phân biệt **step-up**, **reauthentication**, **MFA**, **ủy quyền hành động** và **xác nhận giao dịch**.
2. Xác định thao tác nào cần tăng mức bảo đảm xác thực, dựa trên tác động, quyền và dấu hiệu rủi ro.
3. Thiết kế luồng step-up có **mục đích rõ ràng, thời hạn, phạm vi, kiểm tra lại chính sách và chống tái sử dụng**.
4. Lựa chọn phương thức phù hợp, ưu tiên **phishing-resistant MFA** cho những hoạt động có hậu quả lớn.
5. Bảo vệ **thay đổi email, số điện thoại, authenticator, khôi phục tài khoản, quyền truy cập và giao dịch** khỏi việc lợi dụng một phiên bị chiếm.
6. Kiểm thử các trường hợp **đổi nội dung giao dịch giữa chừng, dùng lại phê duyệt, chiếm phiên, fallback yếu và mất authenticator**.

## 1. Phân biệt các khái niệm trước khi viết chính sách

| Khái niệm | Câu hỏi nó giải quyết | Ví dụ |
| --- | --- | --- |
| **Authentication** (xác thực) | Người truy cập chứng minh danh tính bằng gì? | Mật khẩu, khóa bảo mật, passkey |
| **MFA** (đa yếu tố) | Có ít nhất hai nhóm bằng chứng xác thực phù hợp không? | Mật khẩu + authenticator sở hữu; khóa mật mã với user verification phù hợp |
| **Reauthentication** (xác thực lại) | Bằng chứng hiện tại đã quá cũ hoặc không còn đủ tin cậy chưa? | Yêu cầu xác minh lại sau một khoảng thời gian |
| **Step-up authentication** (xác thực tăng cường) | Hành động này cần **mức bảo đảm cao hơn hoặc mới hơn** không? | Yêu cầu khóa FIDO trước khi đổi yếu tố bảo mật |
| **Authorization** (phân quyền) | Người dùng có quyền làm hành động đó không? | Chỉ quản trị viên mới được cấp vai trò quản trị |
| **Transaction authorization** (xác nhận giao dịch) | Người dùng có thực sự đồng ý với **đúng hành động và nội dung cụ thể** không? | Xác nhận người nhận, số tiền và loại chuyển khoản |

**Xác thực lại không phải lúc nào cũng là step-up.** Ví dụ, yêu cầu nhập lại mật khẩu chỉ làm mới bằng chứng kiến thức; nếu hành động bắt buộc **phương thức chống phishing**, nhập lại mật khẩu chưa đủ.

**Step-up không đồng nghĩa lúc nào cũng thêm một ô OTP.** Hệ thống có thể yêu cầu **một authenticator mạnh hơn** hoặc một **lượt xác minh mới** bằng phương thức đã đạt mức bảo đảm cần thiết. Quan trọng là loại bằng chứng, mức bảo đảm, thời điểm và phạm vi hành động.

**Phân quyền vẫn là bắt buộc.** Một người được xác thực bằng khóa FIDO không tự có quyền bổ nhiệm mình làm quản trị viên. Step-up xác nhận người đang thao tác, còn authorization xác định họ **được phép** làm gì.

### Một tình huống để phân biệt

Người dùng đã đăng nhập bằng passkey sáng nay. Đến chiều, họ muốn thay số điện thoại khôi phục:

- **Đăng nhập sáng nay:** có bằng chứng xác thực ban đầu.
- **Chính sách đổi số:** xác định đây là hành động nhạy cảm.
- **Step-up:** có thể yêu cầu xác minh lại bằng authenticator đã đăng ký.
- **Authorization:** xác minh người dùng được phép thay số của **chính tài khoản đó**, không phải của người khác.
- **Xác nhận thay đổi:** hiển thị rõ số mới và kiểm tra quyền kiểm soát số mới bằng cơ chế thích hợp.
- **Hậu kiểm:** thông báo qua kênh cũ còn tin cậy, ghi sự kiện và đánh giá phiên hiện tại.

Mỗi lớp trả lời một câu hỏi khác nhau; không nên gộp tất cả vào câu “đã nhập đúng mã”.

## 2. Vì sao phiên đăng nhập hợp lệ vẫn có thể nguy hiểm?

Sau đăng nhập, dịch vụ thường cấp **cookie phiên hoặc token** để người dùng không phải xác thực cho từng yêu cầu. Đây là cơ chế cần thiết cho trải nghiệm bình thường, nhưng nó tạo ra một ranh giới quan trọng: **quyền đang được dùng ở thời điểm hiện tại có thể không phản ánh sự hiện diện và ý định của chủ tài khoản**.

Các tình huống cần xét:

- Người dùng đăng nhập trên thiết bị dùng chung rồi rời máy.
- Cookie phiên bị chiếm qua lỗ hổng hoặc thiết bị bị xâm nhập.
- Một tab độc hại hoặc mã chạy trong trang hợp pháp tìm cách kích hoạt thao tác.
- Người dùng bị lừa xác nhận một hành động mà họ không thực sự muốn.
- Phiên được tạo từ phương thức yếu nhưng sau đó truy cập tính năng có hậu quả lớn.
- Tài khoản bị chiếm một phần; kẻ tấn công cố đổi recovery channel hoặc thêm authenticator để **duy trì quyền truy cập**.

### Tài sản và hậu quả

| Tài sản | Hành động cần bảo vệ | Hậu quả khi bị lạm dụng |
| --- | --- | --- |
| **Danh tính tài khoản** | Đổi email/số khôi phục, mật khẩu, MFA | Mất quyền kiểm soát tài khoản |
| **Authenticator** | Thêm, xóa, tắt hoặc thay yếu tố xác thực | Tạo đường vào lâu dài cho kẻ tấn công |
| **Tiền và tài sản** | Chuyển tiền, thêm người nhận, đổi tài khoản thanh toán | Tổn thất tài chính |
| **Quyền hệ thống** | Nâng vai trò, tạo token, cấp quyền truy cập | Chiếm đặc quyền hoặc mở rộng phạm vi |
| **Dữ liệu nhạy cảm** | Xuất hàng loạt, chia sẻ công khai, xóa vĩnh viễn | Rò rỉ hoặc mất dữ liệu |
| **Chính sách bảo mật** | Tắt nhật ký, sửa quy tắc truy cập, giảm bảo vệ | Làm suy yếu khả năng phòng thủ/phát hiện |

Điểm chung là **hậu quả của hành động có thể lớn hơn hậu quả của việc chỉ xem trang tổng quan**. Vì thế, một lần xác thực mạnh trong quá khứ không nhất thiết đủ cho mọi thao tác mãi về sau.

## 3. Mô hình đe dọa cho xác thực tăng cường

Mô hình cần xác định ai có thể vượt qua đâu và bằng cách nào. Ví dụ trọng tâm: **kẻ tấn công có một phiên đang hoạt động nhưng không có authenticator độc lập của chủ tài khoản**.

~~~mermaid
flowchart TD
    A[Phiên đang hoạt động] --> B[Yêu cầu hành động nhạy cảm]
    B --> C[Kiểm tra quyền, loại hành động và rủi ro]
    C --> D{Mức xác thực hiện tại đủ mới và đủ mạnh?}
    D -- Không --> E[Yêu cầu step-up phù hợp]
    E --> F{Bằng chứng hợp lệ và gắn với yêu cầu?}
    F -- Không --> G[Từ chối / điều tra / recovery an toàn]
    F -- Có --> H[Kiểm lại hành động và dữ liệu hiện tại]
    D -- Có --> H
    H --> I{Quyền và nội dung còn hợp lệ?}
    I -- Không --> G
    I -- Có --> J[Thực thi đúng một hành động]
    J --> K[Ghi nhận, thông báo và giám sát]
~~~

**Ranh giới quan trọng:**

1. **Phiên → yêu cầu:** có thể có session hợp lệ mà không phải chủ tài khoản đang tương tác.
2. **Yêu cầu → chính sách:** client không được tự khai hành động là “ít nhạy cảm”.
3. **Chính sách → authenticator:** phương thức được yêu cầu phải phù hợp độ bảo đảm, không chỉ bất kỳ mã nào.
4. **Phê duyệt → thực thi:** bằng chứng vừa có phải gắn với đúng hành động và không bị dùng lại.
5. **Thực thi → trạng thái tài khoản:** cần ghi nhận, thông báo và có khả năng thu hồi khi phát hiện sai phạm.

Đừng dựa hoàn toàn vào JavaScript hay màn hình giao diện để chặn hành động. **Máy chủ thực hiện thao tác phải xác minh chính sách trước khi ghi thay đổi**, kể cả khi một client gửi yêu cầu trực tiếp không qua giao diện thông thường.

## 4. Phân loại hành động theo hậu quả và mức bảo đảm

Một chính sách tốt thường bắt đầu bằng **danh mục hành động**, không phải một quy tắc chung “mỗi lần đăng nhập hỏi OTP”.

| Nhóm | Ví dụ | Chính sách tham khảo |
| --- | --- | --- |
| **Thông thường** | Xem danh sách, đổi giao diện, đọc nội dung không nhạy cảm | Phiên hợp lệ và authorization; thường không cần hỏi lại mỗi lần |
| **Thay đổi hồ sơ ít rủi ro** | Đổi ảnh đại diện, cài đặt hiển thị | Có thể yêu cầu xác thực lại nếu phiên bất thường hoặc quá cũ |
| **Thay đổi thông tin bảo mật** | Đổi email, số khôi phục, mật khẩu, MFA | Step-up bắt buộc bằng authenticator đáng tin đã đăng ký; kiểm chứng kênh mới |
| **Giao dịch nhạy cảm** | Chuyển tiền, thay người nhận, thay tài khoản nhận thanh toán | Step-up và xác nhận rõ **nội dung giao dịch**; ràng buộc với yêu cầu cụ thể |
| **Đặc quyền và dữ liệu lớn** | Cấp quyền quản trị, xuất dữ liệu nhạy cảm, tạo khóa truy cập | Phương thức chống phishing, quyền tối thiểu, phê duyệt/giám sát bổ sung tùy tác động |
| **Thao tác không thể đảo ngược** | Xóa vĩnh viễn, thay khóa gốc, đóng tài khoản | Xác thực tăng cường, xác nhận rõ tác động, có thể cần chờ hoặc phê duyệt độc lập |

Bảng là **định hướng xây chính sách**, không phải tiêu chuẩn bắt buộc với mọi dịch vụ. Ví dụ, thay ảnh đại diện cũng có thể nhạy cảm trong một hệ thống định danh đặc biệt.

### Xếp loại bằng những câu hỏi cụ thể

- Hành động có **mất tiền, lộ dữ liệu, mở quyền hoặc mất tài khoản** không?
- Có thể **hoàn tác** dễ dàng và kịp thời không?
- Kẻ tấn công có thể dùng hành động này để **vượt MFA trong tương lai** không?
- Một phiên bị chiếm có thể thực hiện hàng loạt yêu cầu không?
- Có yêu cầu pháp lý, ngành hoặc cam kết hợp đồng nào về xác minh giao dịch không?
- Người dùng có thể **nhận biết và hiểu nội dung phê duyệt** tại thời điểm quyết định không?

Chính sách nên mô tả **mục tiêu bảo vệ và bằng chứng được chấp nhận**, không chỉ ghi “bật MFA”.

## 5. Điều kiện kích hoạt step-up: hành động quan trọng trước, tín hiệu rủi ro sau

Có hai loại lý do để yêu cầu step-up:

**A. Bắt buộc theo bản chất hành động.** Ví dụ, thêm authenticator hoặc chuyển tiền lớn phải có xác minh thích hợp **bất kể IP quen hay lạ**.

**B. Phát sinh theo ngữ cảnh rủi ro.** Ví dụ, một phiên đột ngột đổi thiết bị, có dấu hiệu chiếm phiên hoặc thực hiện nhiều thao tác bất thường, khiến hệ thống yêu cầu xác thực lại dù thao tác bình thường.

Tín hiệu có thể gồm:

- Phiên đã tồn tại lâu, chưa có xác thực lại phù hợp.
- Địa chỉ IP, mạng hoặc vùng địa lý thay đổi bất thường.
- Thiết bị chưa được quản lý hoặc báo không đáp ứng chính sách.
- Hành vi đăng nhập, số lần thử MFA hoặc giao dịch khác thường.
- Tài khoản vừa đổi phương thức khôi phục hoặc có cảnh báo xâm nhập.
- Thao tác bất thường về số tiền, người nhận, quyền hoặc khối lượng dữ liệu.

**IP, GPS và “thiết bị quen thuộc” là tín hiệu rủi ro, không phải yếu tố MFA.** Một IP đẹp không tự nâng mức bảo đảm, và IP lạ không tự kết luận gian lận.

### Hai quy tắc nền tảng

1. **Không hạ mức tối thiểu cho hành động nhạy cảm chỉ vì risk score thấp.** Ví dụ, nếu quản trị đặc quyền bắt buộc dùng FIDO/WebAuthn, mạng nội bộ không phải lý do bỏ yêu cầu đó.
2. **Rủi ro cao có thể yêu cầu nhiều hơn step-up.** Khi có dấu hiệu thiết bị bị chiếm, có thể cần từ chối, hạn chế quyền, trì hoãn, yêu cầu kiểm tra độc lập hoặc chuyển điều tra. Một mã OTP đúng không tự làm biến mất mọi rủi ro.

## 6. Đánh giá mức bảo đảm và độ mới của xác thực

Trước hành động nhạy cảm, hệ thống cần biết **đã xác thực bằng gì, khi nào, cho mục đích nào và trong trạng thái nào**.

Những thuộc tính thường quan trọng:

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Phương thức** | Mật khẩu đơn, OTP, khóa FIDO, passkey có UV hay cách khác? |
| **Nhóm yếu tố** | Có đáp ứng các yếu tố độc lập theo chính sách không? |
| **Khả năng chống phishing** | Bằng chứng có ràng buộc với đúng dịch vụ/origin không? |
| **Độ mới** | Xác thực mạnh được thực hiện cách đây bao lâu? |
| **Phiên và tài khoản** | Bằng chứng thuộc đúng session/principal nào? |
| **Trạng thái authenticator** | Credential còn hiệu lực, đã bị thu hồi hay bị nghi chiếm? |
| **Ngữ cảnh** | Có thay đổi rủi ro quan trọng kể từ khi xác thực không? |
| **Mục đích** | Bằng chứng có được dùng cho chính loại hành động này không? |

Các hướng dẫn như **NIST SP 800-63B** mô tả yêu cầu về authenticator và **Authenticator Assurance Levels (AAL)**. AAL **không phải điểm số IP** và không thể suy ra bằng cách cộng các risk signals. Một dịch vụ cần xác định mức bảo đảm nào phù hợp với chính sách/ngành của mình, rồi chọn phương thức đáp ứng yêu cầu đó.

**Thời hạn hiệu lực của step-up** cũng không có một con số phù hợp mọi hệ thống. Một hành động cấp quyền cao có thể cần bằng chứng cực kỳ mới; một thay đổi hồ sơ ít nhạy cảm có thể cho phép một khoảng thời gian dài hơn. Phải cân bằng rủi ro, khả năng tiếp cận và chi phí xác minh.

### Ví dụ

Người dùng đã xác thực bằng passkey có user verification khi mở ứng dụng 2 phút trước. Họ muốn xem một báo cáo nhạy cảm. Tùy chính sách, phiên có thể **đã đủ mạnh và đủ mới**, không cần lặp lại thao tác.

Nhưng nếu họ định **thay toàn bộ phương thức khôi phục** hoặc **chuyển tiền đến người nhận mới**, hệ thống có thể yêu cầu một xác nhận **gắn với hành động cụ thể**, không chỉ chấp nhận vì lần đăng nhập cách đây ít phút.

## 7. Chọn phương thức step-up theo mối đe dọa

| Phương thức | Lợi ích | Điểm cần lưu ý |
| --- | --- | --- |
| **Nhập lại mật khẩu** | Làm mới bằng chứng kiến thức, có thể phù hợp rủi ro thấp | Không tạo thêm yếu tố độc lập; dễ bị phishing |
| **TOTP** | Bổ sung sở hữu authenticator so với mật khẩu đơn | Mã nhập tay vẫn có thể bị chuyển tiếp qua trang giả |
| **SMS OTP** | Phổ biến, tiếp cận được nhiều người | SIM swap, đổi số, chuyển mã theo thời gian thực |
| **Email OTP** | Có thể hỗ trợ một số luồng | Hộp thư có thể không độc lập; rủi ro nếu email là kênh đang bị thay |
| **Push approval** | Tiện lợi, có thể hiển thị ngữ cảnh | Push fatigue; number matching giảm nhấn nhầm nhưng không tự chống phishing |
| **FIDO2/WebAuthn, passkey hoặc khóa bảo mật phù hợp** | Chữ ký gắn với dịch vụ, chống nhiều kiểu phishing/relay | Phải kiểm origin/RP ID/challenge/UV, bảo vệ enrollment và recovery |
| **Phê duyệt giao dịch có nội dung ràng buộc** | Giúp xác minh đúng hành động, người nhận, số tiền | Phụ thuộc thiết kế hiển thị đáng tin và binding phía server |

**Khuyến nghị theo rủi ro:** tài khoản quản trị, thay đổi yếu tố bảo mật cốt lõi và hành động hậu quả cao nên ưu tiên **phương thức chống phishing** khi có thể. TOTP/SMS vẫn có thể là lớp bảo vệ hơn chỉ mật khẩu trong một số bối cảnh, nhưng không nên quảng cáo tương đương WebAuthn về khả năng chống phishing.

### Không coi “có passkey” là đủ trong mọi trường hợp

Passkey sử dụng mật mã khóa công khai và có thể yêu cầu xác minh người dùng cục bộ bằng PIN hoặc sinh trắc học. Tuy nhiên, mức bảo đảm cụ thể còn phụ thuộc **user verification (UV)**, cách bảo vệ khóa, mô hình đồng bộ/gắn thiết bị, nguồn đăng ký và chính sách RP.

Một authenticator chỉ chứng minh **user presence (UP)** chưa chắc đáp ứng yêu cầu hai yếu tố; hệ thống phải kiểm cờ UV khi chính sách cần, thay vì chỉ tin tùy chọn client.

## 8. Luồng step-up an toàn từ yêu cầu đến thực thi

Một thiết kế vững chắc không chỉ đặt màn hình MFA trước nút “Lưu”. Nó cần quản lý **một yêu cầu hành động có trạng thái** trên máy chủ.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Ứng dụng
    participant S as Máy chủ chính sách
    participant A as Authenticator
    U->>C: Yêu cầu thay đổi hoặc giao dịch
    C->>S: Gửi dữ liệu hành động
    S->>S: Kiểm quyền, phân loại rủi ro, tạo pending action
    S-->>C: Hiển thị nội dung cần xác nhận
    S->>A: Phát challenge theo phương thức yêu cầu
    A-->>U: Yêu cầu xác minh
    U->>A: Hoàn tất xác minh hợp lệ
    A-->>S: Bằng chứng cho challenge
    S->>S: Kiểm bằng chứng, thời hạn và ràng buộc
    S->>S: Kiểm lại authorization và dữ liệu bất biến
    S->>S: Thực thi một lần, ghi sự kiện
    S-->>U: Thông báo kết quả
~~~

### Các bước cốt lõi

1. **Nhận yêu cầu:** ứng dụng gửi loại hành động và dữ liệu; server không tin nhãn “ít rủi ro” do client chọn.
2. **Kiểm tra sơ bộ:** xác nhận session, tài khoản, authorization và chính sách cần áp dụng.
3. **Tạo pending action:** có định danh, dữ liệu đã chuẩn hóa, thời hạn và chủ sở hữu.
4. **Hiển thị nội dung:** người dùng phải thấy họ sắp thay đổi điều gì trước khi xác minh.
5. **Thực hiện step-up:** bằng authenticator được phép cho mức bảo đảm đó.
6. **Xác minh server-side:** kiểm bằng chứng đúng tài khoản, session, challenge, phương thức, độ mới và chính sách.
7. **Kiểm lại trước commit:** nội dung yêu cầu không thay đổi, quyền vẫn hợp lệ, hạn mức và trạng thái tài nguyên chưa biến đổi ngoài dự kiến.
8. **Thực thi đúng một lần:** ngăn tái sử dụng phê duyệt cho nhiều thao tác.
9. **Ghi nhận và thông báo:** lưu vết đủ điều tra, không ghi secrets.

**Một step-up thành công không phải giấy phép sử dụng vô hạn**. Phạm vi cấp cho bước tăng cường phải rõ: được thực hiện **hành động nào**, với **dữ liệu nào**, trong **bao lâu**, bởi **tài khoản/phiên nào**.

## 9. Ràng buộc phê duyệt với đúng hành động

**Transaction binding** là cách liên kết bằng chứng phê duyệt với một hành động có nội dung xác định. Ví dụ với chuyển tiền:

- Tài khoản nguồn.
- Tài khoản hoặc định danh người nhận.
- Số tiền và đơn vị tiền.
- Phí hoặc thông tin cốt lõi nếu ảnh hưởng quyết định.
- Loại giao dịch, thời hạn và định danh yêu cầu.

Một mô hình pending action minh họa:

~~~yaml
pending_action:
  id: "transfer-EXAMPLE-01"
  account: "user-EXAMPLE"
  session: "session-EXAMPLE"
  kind: "transfer_money"
  details:
    from_account: "A-001"
    recipient: "B-002"
    amount: "2500000"
    currency: "VND"
  required_assurance: "phishing-resistant step-up"
  status: "awaiting_verification"
  expires_at: "<thời điểm hết hạn>"
~~~

Đây **không phải định dạng API hoặc policy chuẩn**; các giá trị và tên trường chỉ mô tả cách tư duy. Hệ thống thật phải bảo vệ integrity, kiểm soát cạnh tranh, bảo mật thông tin và thực thi theo thiết kế được kiểm chứng.

### Ba điều kiện quyết định

- **Đúng người/đúng authenticator:** phản hồi xác thực hợp lệ theo chính sách.
- **Đúng yêu cầu:** phản hồi thuộc pending action chưa hết hạn, không bị hủy/tiêu thụ.
- **Đúng nội dung:** dữ liệu sẽ thực thi khớp với dữ liệu đã được người dùng xem và chấp thuận.

Nếu người nhận hoặc số tiền thay đổi **sau khi người dùng xác minh**, không được dùng kết quả cũ để thực hiện giao dịch mới. Hệ thống phải tạo yêu cầu mới hoặc yêu cầu xác nhận lại.

### WebAuthn có tự ký từng trường giao dịch không?

**Không mặc nhiên.** Assertion WebAuthn tiêu chuẩn ký **authenticatorData và hash của clientDataJSON**, có challenge và origin, **không tự ký một bản mô tả giao dịch mà người dùng đọc bằng mắt**.

Máy chủ có thể **ràng buộc challenge với snapshot giao dịch** trong dữ liệu pending action và chỉ thực thi khi snapshot không đổi. Nhưng việc **người dùng đã thấy chính xác người nhận/số tiền trên một bề mặt hiển thị đáng tin** vẫn cần thiết kế giao diện và xác nhận phù hợp. Trong môi trường yêu cầu bảo đảm giao dịch ở mức cao, có thể cần phương thức xác nhận với **trusted display/transaction signing** đáp ứng yêu cầu chuyên ngành.

**Phishing resistance cho đăng nhập khác với chứng minh ý định đối với một giao dịch cụ thể.**

## 10. Chống thay đổi nội dung sau phê duyệt và dùng lại kết quả

Có hai lỗi cần đặc biệt chú ý.

### Time-of-check to time-of-use (TOCTOU)

Một yêu cầu được kiểm tra là hợp lệ ở thời điểm A, nhưng nội dung hoặc quyền thay đổi trước thời điểm B khi giao dịch được thực hiện.

Ví dụ: người dùng xác nhận chuyển khoản đến tài khoản **B-002**, nhưng một yêu cầu khác đổi người nhận thành **C-999** trước khi hệ thống commit.

**Giảm thiểu:**

- Lưu snapshot hành động bất biến hoặc có version được xác thực.
- Gắn challenge/step-up với **định danh + nội dung/phiên bản** của yêu cầu.
- Kiểm tra lại quyền, hạn mức, số dư, trạng thái tài nguyên ngay trước thực thi.
- Thực thi và chuyển trạng thái pending action bằng cơ chế **atomic/transactional** thích hợp.
- Nếu nội dung đổi, **bắt đầu lại xác nhận** thay vì kế thừa phê duyệt cũ.

### Replay hoặc dùng chung một bước step-up

Một bằng chứng vừa được dùng để đổi email không nên được áp dụng lại cho việc **tắt MFA** hoặc **tạo khóa API**, trừ khi chính sách chủ động thiết kế một phạm vi rất cụ thể và được kiểm soát.

Nên giới hạn bằng:

- **Purpose/action ID**.
- **Account và session binding**.
- **Độ mới và thời hạn**.
- **Đúng phương thức, mức bảo đảm**.
- **One-time consume** hoặc phạm vi tái sử dụng được quy định chặt.
- **Thu hồi** khi session bị chiếm, kết thúc hoặc thay đổi bảo mật quan trọng.

Không chỉ tin một trường **step_up_passed=true** do client gửi; đó không phải bằng chứng độc lập.

## 11. Thay email hoặc số điện thoại khôi phục

Đây thường là điểm có thể dẫn tới **chiếm tài khoản lâu dài**, vì email/số mới có thể được dùng để nhận mã đặt lại hoặc thông báo bảo mật.

Một quy trình thích hợp:

1. Xác định đang đổi **email liên hệ thông thường** hay **kênh có quyền khôi phục/xác thực**. Không áp cùng mức rủi ro cho mọi trường.
2. Yêu cầu **step-up bằng authenticator đã đăng ký trước đó** phù hợp mức bảo đảm. Không chỉ gửi OTP đến chính email/số mới mà người dùng đang định gắn.
3. Hiển thị rõ giá trị cũ và giá trị mới, có che bớt thông tin khi phù hợp quyền riêng tư.
4. **Kiểm tra quyền kiểm soát kênh mới** (ví dụ xác nhận liên kết/mã), nhưng **không nhầm bước này với bằng chứng đủ mạnh rằng chủ tài khoản cho phép thay đổi**.
5. Gửi thông báo độc lập đến kênh cũ còn tin cậy, khi có thể và an toàn.
6. Nếu rủi ro cao, cân nhắc **thời gian chờ, giới hạn chức năng nhạy cảm hoặc quy trình rà soát**.
7. Ghi lại thay đổi và cho phép khôi phục/đình chỉ khi phát hiện bất thường theo chính sách.

**Không cho phép thay toàn bộ yếu tố khôi phục bằng cách chỉ chứng minh kiểm soát kênh mới.** Kẻ tấn công cũng có thể kiểm soát một số điện thoại hoặc email họ tự nhập.

### Khi kênh cũ không còn truy cập được

Đừng buộc người dùng phải sử dụng một phương thức đã mất. Cần **quy trình recovery riêng** đủ tin cậy, có giới hạn, giám sát và kiểm toán; không tự “nới xuống email mới + IP quen” để bỏ qua yêu cầu.

## 12. Thay mật khẩu, bật/tắt MFA và thêm authenticator

Các thao tác này ảnh hưởng trực tiếp tới **cách tài khoản được xác thực trong tương lai**, do đó thường cần mức bảo vệ cao hơn đổi hồ sơ thông thường.

| Thao tác | Rủi ro | Kiểm soát quan trọng |
| --- | --- | --- |
| **Đổi mật khẩu** | Kẻ chiếm phiên khóa chủ tài khoản ngoài cửa | Yêu cầu reauth/step-up phù hợp, cảnh báo, xử lý phiên cũ |
| **Thêm passkey/khóa bảo mật** | Kẻ tấn công đăng ký khóa của mình | Step-up bằng phương thức đã tin cậy, kiểm quyền đăng ký, thông báo |
| **Tắt MFA** | Bỏ một lớp xác thực | Phương thức bảo đảm tương xứng, hạn chế fallback, đánh giá rủi ro cao |
| **Xóa authenticator** | Có thể loại bỏ phương tiện chủ tài khoản vẫn dùng | Chặn mất toàn bộ khả năng truy cập, xác minh yêu cầu |
| **Thay số/email nhận OTP** | Chuyển mã xác thực cho kẻ khác | Step-up với authenticator cũ hoặc recovery mạnh |
| **Đổi recovery codes** | Vô hiệu hóa/chiếm công cụ dự phòng | Xác minh phù hợp, thu hồi mã cũ, hướng dẫn lưu an toàn |
| **Thay thiết bị đáng tin** | Mở đường truy cập trên máy khác | Kiểm tra enrollment, giới hạn phiên và thông báo |

**Thêm một khóa mới** không trở nên an toàn chỉ vì WebAuthn của khóa mới xác minh thành công. Điều đó chứng minh **ai đó đang kiểm soát khóa mới**, chứ không tự chứng minh **chủ tài khoản muốn thêm khóa đó**. Phải bảo vệ **quyền thực hiện enrollment** bằng bằng chứng đã có.

**Tắt MFA** không nên được thực hiện qua một nhánh “quên thiết bị?” dễ hơn mọi chính sách khác. Phục hồi tài khoản và thay phương thức phải được xem như một **hành động bảo mật nhạy cảm**.

## 13. Giao dịch tài chính và thay đổi thông tin thanh toán

Các hành động có rủi ro tài chính cần xem xét riêng **xác thực danh tính**, **nội dung phê duyệt**, **giới hạn gian lận** và **khả năng hoàn tác**.

Một số tình huống:

- Chuyển tiền tới **người nhận mới**.
- Thay **tài khoản nhận thanh toán** trong hồ sơ nhà cung cấp.
- Rút hoặc chuyển tài sản có giá trị cao.
- Tăng hạn mức giao dịch.
- Cập nhật thông tin thanh toán định kỳ hoặc ủy quyền bên thứ ba.
- Thay chủ tài khoản hoặc người thụ hưởng.

### Mức tiền không phải chỉ báo duy nhất

Một khoản nhỏ nhưng **lặp lại nhiều lần** cũng có thể gây thiệt hại. Thêm người nhận mới có thể rủi ro hơn một khoản lớn tới người nhận đã được xác minh, tùy bối cảnh. Một chính sách nên kết hợp:

- Tính mới và độ tin cậy của người nhận.
- Giá trị và tần suất giao dịch.
- Hạn mức theo kỳ và theo tài khoản.
- Thay đổi bất thường ở thiết bị, phiên hoặc kênh khôi phục.
- Tác động không thể đảo ngược.
- Yêu cầu bảo mật/pháp lý của lĩnh vực áp dụng.

### Ví dụ luồng xác nhận

> Bạn đang chuyển **2.500.000 VND** từ tài khoản **A-001** đến **B-002**. Xác nhận nếu chính bạn vừa tạo lệnh này và các chi tiết đều đúng.

Đây chỉ là **minh họa cách trình bày nội dung**. Để được coi là transaction binding, hệ thống phải **ràng buộc phê duyệt với đúng dữ liệu trên server**, không chỉ hiển thị một đoạn chữ rồi dùng bất kỳ OTP nào để cho phép giao dịch khác.

Nếu giao diện yêu cầu xác minh “để đăng nhập” trong khi server sẽ **đổi tài khoản nhận tiền**, đó là lỗi nghiêm trọng về **ngữ cảnh phê duyệt**.

## 14. Cấp đặc quyền, tạo credential kỹ thuật và truy cập dữ liệu lớn

Trong tổ chức, thao tác nhạy cảm không chỉ là tiền. Ví dụ:

- Cấp hoặc kích hoạt vai trò quản trị.
- Tạo API token có quyền ghi/xóa rộng.
- Thêm quản trị viên vào nhóm phân quyền.
- Tắt nhật ký giám sát hoặc đổi chính sách bảo mật.
- Xuất hàng loạt dữ liệu khách hàng.
- Thay khóa mật mã của hệ thống.
- Đổi quy tắc cho phép đăng nhập hoặc vô hiệu hóa chính sách MFA.

Các trường hợp này có thể cần **nhiều lớp độc lập**:

1. **Authorization:** người dùng có quyền đề nghị thao tác.
2. **Step-up bằng phương thức mạnh:** ví dụ FIDO/WebAuthn khi phù hợp.
3. **Phê duyệt độc lập hoặc phân tách nhiệm vụ (separation of duties)** cho thao tác tác động lớn.
4. **Just-in-time access** hoặc giới hạn thời gian đặc quyền.
5. **Phạm vi quyền tối thiểu**, kiểm toán và khả năng thu hồi.
6. **Đánh giá rủi ro hiện thời** của phiên/thiết bị, có thể từ chối ngay cả khi MFA đạt.

Một quản trị viên đã step-up **không nên có toàn quyền không giới hạn** nếu chính sách chỉ cho phép họ duyệt một thay đổi cụ thể.

## 15. Giới hạn độ mới, phạm vi và quyền của phiên sau step-up

Bước step-up có thể cấp một **trạng thái xác thực tăng cường tạm thời** hoặc dùng trực tiếp để hoàn tất một pending action. Dù chọn mô hình nào, server cần quản lý ít nhất:

- **Identity:** principal/tài khoản được xác minh.
- **Session:** phiên cụ thể, không áp dụng cho mọi phiên khác.
- **Method/assurance:** phương thức nào đã được dùng, đạt chính sách gì.
- **Authentication time:** thời điểm xác thực diễn ra.
- **Purpose/scope:** hành động hoặc nhóm hành động nào được phép.
- **Expiry:** thời hạn chấp nhận.
- **Revocation:** vô hiệu khi phiên đăng xuất, đổi thông tin bảo mật, nghi bị chiếm hoặc chính sách thay đổi.

### Độ mới không có nghĩa bắt buộc hỏi lại liên tục

Nếu người dùng vừa xác thực bằng phương thức mạnh cho một hành động ít rủi ro hơn, hệ thống có thể tận dụng **bằng chứng còn đủ mới** theo chính sách. Nhưng không nên tự mở rộng một xác minh cho **một lần đổi email** thành quyền **thực hiện chuyển tiền và tắt MFA**.

Cần cân nhắc UX và khả năng tiếp cận, tránh đặt những yêu cầu trùng lặp không tăng giá trị. **Phạm vi chặt và thời gian hợp lý** tốt hơn một quy tắc “hỏi mã sau mọi cú nhấp”.

### Thiết bị quen và IP tin cậy

Cookie “remember this device”, IP văn phòng hay device posture có thể giúp đánh giá rủi ro, nhưng **không tự là yếu tố xác thực**. Không dùng chúng như cơ sở duy nhất để miễn step-up bắt buộc cho tài khoản có hậu quả cao.

## 16. Social engineering: phê duyệt sai hành động dù authenticator hợp lệ

Một bước step-up có thể được hoàn tất bởi chính chủ tài khoản nhưng vẫn gây hại nếu họ bị lừa **phê duyệt nhầm mục đích**.

Ví dụ:

- Tin nhắn giả danh hỗ trợ yêu cầu “xác minh để sửa lỗi”, trong khi hành động thực là thêm authenticator mới.
- Push notification chỉ hiện nút **Approve/Deny**, không nói rõ thao tác.
- Kẻ tấn công thúc ép người dùng nhập OTP đang nhận để “hủy giao dịch”.
- Người dùng đang ở một trang giả, bị dẫn dắt xác thực một yêu cầu từ dịch vụ thật.

### Những biện pháp làm giảm nguy cơ

- Hiển thị **đúng loại hành động, tên tài khoản, người nhận/phạm vi và hệ quả**.
- Dùng **phương thức chống phishing** ở những bước xác thực rủi ro cao.
- Hạn chế push bombing, có **number matching** hoặc xác minh ngữ cảnh khi phù hợp.
- Không chấp nhận một phê duyệt mơ hồ làm bằng chứng cho nhiều hành động.
- Cho người dùng nút **Từ chối/Không phải tôi** và kênh hỗ trợ độc lập.
- Không đào tạo nhân viên hỗ trợ yêu cầu người dùng đọc OTP hoặc phê duyệt thay cho họ.
- Khi cần, dùng **đường hiển thị đáng tin** hoặc cơ chế phê duyệt độc lập để chứng minh nội dung được người dùng xem.

**Number matching** giúp giảm bấm nhầm push, nhưng không tự trở thành **phishing-resistant authentication** theo giao thức. Kẻ tấn công có thể lừa người dùng đối chiếu số của chính luồng gian lận. Phương thức mạnh và xác nhận ý định phải được đánh giá riêng.

## 17. Khi người dùng mất authenticator: recovery không phải đường vòng dễ

Step-up sẽ gây khó nếu người dùng mất điện thoại hoặc khóa bảo mật. Một hệ thống an toàn cần có **đường khôi phục được thiết kế trước**, nhưng không thể chỉ bỏ bước xác minh vì người dùng gặp khó.

Các lựa chọn có thể được tổ chức theo mức bảo đảm:

- **Authenticator dự phòng đã đăng ký**.
- **Recovery codes một lần** được bảo vệ và giới hạn phạm vi.
- **Quy trình phục hồi có xác minh danh tính phù hợp**, ghi nhận/phê duyệt khi tác động cao.
- **Thời gian chờ và thông báo tới kênh cũ** cho các thay đổi nhạy cảm, khi chính sách yêu cầu.
- **Hỗ trợ thủ công có kiểm toán**, không dựa đơn thuần vào thông tin cá nhân có thể tìm trên mạng.

### Những sai lầm cần tránh

- Một tài khoản quản trị phải dùng khóa FIDO để đăng nhập nhưng có thể **tắt FIDO qua SMS** không hạn chế.
- “Quên mật khẩu/MFA” chỉ yêu cầu **tên trường học hoặc ngày sinh**.
- Gửi mã khôi phục vào **chính email đang bị chiếm**.
- Cho phép thay email khôi phục bằng cách chỉ chứng minh kiểm soát **email mới**.
- Thêm authenticator mới khi chỉ có cookie phiên cũ, không có xác minh thích hợp.

**Recovery không tự là một yếu tố MFA mới.** Đó là quy trình khôi phục quyền điều khiển tài khoản; phải được bảo vệ tương xứng hậu quả. Nếu không, kẻ tấn công sẽ chọn **đường yếu hơn**, bỏ qua step-up chính.

## 18. Giám sát, audit và thông báo sau thao tác nhạy cảm

Một chính sách step-up cần biết **điều gì được yêu cầu, điều gì đã được phê duyệt và thực tế điều gì đã xảy ra**.

| Trường sự kiện | Mục đích |
| --- | --- |
| **event_id và action_id** | Ghép đúng bước xác minh với thay đổi |
| **Tài khoản/định danh** | Xác định ai đang yêu cầu |
| **Loại hành động** | Đổi email, thêm MFA, chuyển tiền, cấp quyền... |
| **Phạm vi hoặc nội dung đã chuẩn hóa** | Đối chiếu hành động đã được xác nhận |
| **Session/challenge correlation** | Phát hiện dùng sai phiên hoặc tái sử dụng |
| **Mức bảo đảm/phương thức** | Kiểm chính sách được đáp ứng |
| **Thời điểm và thời hạn** | Xác nhận bằng chứng đủ mới |
| **Kết quả** | Bị từ chối, hết hạn, hoàn tất, hủy |
| **Risk indicators** | Phục vụ điều tra trong giới hạn quyền riêng tư |
| **Thông báo và hậu kiểm** | Biết người dùng đã được cảnh báo và kết quả cuối |

**Không ghi mật khẩu, PIN, OTP, seed TOTP, recovery code, private key hoặc mẫu sinh trắc học vào log.** Số tài khoản, thông tin người nhận và địa chỉ email cũng cần **giảm thiểu, che/ẩn hoặc kiểm soát truy cập** tùy mục đích và quy định.

### Các mẫu bất thường đáng cảnh báo

- Nhiều lần thất bại ở bước step-up cho một hành động.
- Chấp nhận sau chuỗi push bị từ chối hoặc hết hạn.
- Đổi MFA/recovery ngay sau đăng nhập từ thiết bị lạ.
- Thêm authenticator rồi lập tức đổi mật khẩu hoặc tạo token.
- Một pending action được cố thực hiện nhiều lần.
- Step-up của tài khoản A nhưng hành động lại nhắm tài khoản B.
- Giao dịch được sửa người nhận hoặc số tiền sau xác minh.
- Một quyền cao được cấp mà không có bằng chứng approval tương ứng.

**Một cảnh báo không tự chứng minh gian lận**; cần đối chiếu log, quyền, phiên, nguồn và hoàn cảnh hợp lệ, đồng thời tránh để hệ thống cảnh báo trở thành công cụ khóa người dùng tùy tiện.

## 19. Mẫu chính sách quyết định (minh họa)

Một tổ chức có thể mô tả quy tắc bằng bảng hoặc dữ liệu cấu hình. Mẫu sau là **khung chính sách khái niệm**, không phải cú pháp của một công cụ triển khai cụ thể:

~~~yaml
policy:
  actions:
    view_regular_profile:
      minimum_authentication: valid_session
      step_up: when_risk_requires

    change_recovery_email:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: reviewed_strong_authenticator
      require_verification_of_new_channel: true
      notify_old_channel: true
      approval_scope: this_change_only

    register_new_authenticator:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: phishing_resistant_when_available
      approval_scope: this_enrollment_only
      notify_existing_channels: true

    transfer_to_new_recipient:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: strong_method_for_transaction
      bind_to_transaction_details: true
      approval_scope: this_transfer_only

    grant_privileged_role:
      minimum_authentication: valid_session
      step_up: required
      accepted_method: phishing_resistant
      require_authorization_check: true
      require_independent_approval: according_to_risk
      approval_scope: this_role_change_only
~~~

**Không dùng nguyên mẫu này trong sản phẩm**: tên giá trị là mô tả, không phải chuẩn thực thi. Trong thực tế phải quy định rõ **cách kiểm mức bảo đảm, thời hạn cụ thể, phân quyền, xử lý lỗi, retry, backup/recovery và thứ tự kiểm tra**, sau đó triển khai/kiểm thử theo nền tảng đang dùng.

### Nguyên tắc áp dụng nhất quán

- Policy nên do **server quản lý**, không phụ thuộc vào nhãn do client chọn.
- Những hành động cùng mức hậu quả nên có **mức bảo vệ tương đương** trên mọi ứng dụng/kênh.
- Các phương thức fallback phải đáp ứng **mục tiêu bảo đảm**, không chỉ có tên “MFA”.
- Tài nguyên có hậu quả lớn có thể cần **deny hoặc phê duyệt bổ sung**, không chỉ một step-up.
- Tỷ lệ thành công UX và false positive cần được theo dõi để điều chỉnh chính sách không làm suy yếu bảo vệ.

## 20. Ma trận kiểm thử xác thực tăng cường

| Trường hợp | Kết quả cần kiểm tra |
| --- | --- |
| Phiên hợp lệ, chỉ xem nội dung thông thường | Không hỏi step-up ngoài chính sách |
| Thay email khôi phục mà chưa step-up | Không thực thi thay đổi |
| Xác thực lại chỉ bằng mật khẩu cho hành động bắt buộc phishing-resistant MFA | Không đạt yêu cầu |
| Step-up bằng authenticator thuộc tài khoản khác | Từ chối |
| Bằng chứng đúng nhưng challenge đã hết hạn | Từ chối |
| Dùng lại một step-up đã tiêu thụ cho giao dịch khác | Từ chối |
| Step-up của session A áp sang session B | Từ chối khi yêu cầu session binding |
| Đổi người nhận/số tiền sau khi người dùng xác nhận | Yêu cầu xác nhận lại; không dùng kết quả cũ |
| Tài khoản mất quyền trước khi commit | Kiểm lại authorization và từ chối |
| Hai yêu cầu đồng thời cùng approval | Không thực thi hai lần do race condition |
| Thêm authenticator mới bằng session cũ, chưa xác minh đủ mạnh | Không cho đăng ký |
| Xác minh kênh email/số mới nhưng không có bằng chứng quyền đổi | Không hoàn tất thay đổi nhạy cảm |
| IP quen, tài khoản quản trị chưa đủ MFA | Không bỏ chính sách tối thiểu |
| FIDO/WebAuthn hợp lệ nhưng thiết bị báo xâm nhập | Áp dụng chính sách thiết bị/rủi ro, có thể từ chối |
| Người dùng từ chối hoặc báo “Không phải tôi” | Không thực thi, hỗ trợ điều tra |
| Recovery bằng thông tin cá nhân công khai | Không được coi là bằng chứng đủ mạnh |
| Risk engine không khả dụng | Không tự bỏ bước bắt buộc |
| Giao dịch đã commit rồi gửi lại cùng action ID | Không tạo giao dịch thứ hai |
| Thao tác bị hủy trước khi xác minh | Challenge/pending action bị vô hiệu |
| Bản ghi audit có OTP hoặc PIN | Kiểm thử bảo mật FAIL, cần loại bỏ secrets khỏi log |

### Kiểm thử hai chiều

Không chỉ test giao diện có hiển thị step-up. Cần test **server-side** bằng những yêu cầu không đi qua màn hình bình thường, để đảm bảo API không cho phép client tự bỏ qua kiểm soát.

Đồng thời cần kiểm cả **khả năng tiếp cận và phục hồi**: người dùng không có smartphone, mất authenticator, mạng không ổn định hoặc dùng công nghệ hỗ trợ phải có phương án hợp lệ mà không bị buộc vào đường bảo mật yếu.

## 21. Bài tập tự đánh giá

**Bài 1 — Phân biệt mục tiêu.** Một website yêu cầu nhập lại mật khẩu trước khi chuyển tiền. Đó là reauthentication hay đã chắc chắn là step-up đáp ứng mọi chính sách? Vì sao?

**Bài 2 — Xếp loại hành động.** Hãy phân loại xem trang hồ sơ, đổi email khôi phục, thêm passkey, tăng hạn mức, xuất dữ liệu lớn và cấp vai trò quản trị nên yêu cầu những lớp bảo vệ nào.

**Bài 3 — Kiểm soát phiên bị chiếm.** Kẻ tấn công đã có cookie phiên nhưng không có khóa FIDO của chủ tài khoản. Những hành động nào nên bị chặn trước khi có step-up?

**Bài 4 — Đổi email.** Vì sao mã OTP gửi tới địa chỉ email **mới** chưa đủ chứng minh chủ tài khoản đã đồng ý thay địa chỉ khôi phục?

**Bài 5 — Ràng buộc giao dịch.** Người dùng xác nhận chuyển **2.500.000 VND** đến **B-002**, sau đó yêu cầu bị đổi thành **C-999**. Server cần làm gì, và nguyên nhân là gì?

**Bài 6 — WebAuthn.** Một assertion WebAuthn gắn với RP ID và origin đúng có tự chứng minh người dùng đã xem đúng số tiền hoặc quyền đang được cấp không? Cần gì thêm?

**Bài 7 — Fallback.** Tài khoản quản trị có khóa FIDO nhưng có nút “Dùng SMS để tắt MFA”. Đây là rủi ro gì và chính sách tốt hơn là gì?

**Bài 8 — Policy và IP.** Một quản trị viên đăng nhập từ IP văn phòng, thiết bị quen thuộc nhưng chỉ dùng mật khẩu. Có nên bỏ step-up khi cấp quyền cao không?

**Bài 9 — Phê duyệt lặp.** Hai request cùng dùng một bằng chứng step-up cho pending action đã được chấp thuận. Thiết kế trạng thái và tính nguyên tử cần bảo đảm điều gì?

**Bài 10 — Điều tra.** Sau khi có thông báo đổi recovery email, người dùng khẳng định không thực hiện. Dữ liệu nào cần xem và bước khẩn cấp nào có thể cần thiết?

### Gợi ý đáp án

- **Reauthentication** làm mới bằng chứng; **step-up** đòi mức bảo đảm phù hợp với hành động; **transaction authorization** xác minh nội dung cụ thể.
- **Thay email/MFA/recovery và cấp quyền cao** phải được xem như hành động có hậu quả lâu dài.
- **IP, thiết bị quen** không làm phát sinh yếu tố xác thực.
- **WebAuthn đăng nhập** bảo vệ bằng chứng xác thực gắn với dịch vụ, **không tự ký từng dữ liệu giao dịch**.
- **Pending action** phải có trạng thái, thời hạn, scope, nội dung bất biến hoặc version được kiểm và thực thi một lần.
- **Recovery và fallback** không được trở thành con đường dễ hơn để tắt MFA cho quyền cao.

## 22. Checklist trước khi đưa chính sách vào vận hành

- [ ] Đã xác định danh mục hành động theo **hậu quả và khả năng hoàn tác**.
- [ ] Có chính sách **mức xác thực tối thiểu** và độ mới cho từng nhóm hành động.
- [ ] Phân biệt rõ **MFA, reauthentication, step-up, authorization và transaction confirmation**.
- [ ] Ưu tiên phishing-resistant MFA cho nhóm hậu quả cao khi phù hợp.
- [ ] Server quyết định và kiểm tra chính sách, không tin client tự khai đã step-up.
- [ ] Bằng chứng step-up gắn với **tài khoản, phiên, mục đích, thời hạn và yêu cầu**.
- [ ] Pending action có snapshot/version và không thể bị thay nội dung sau phê duyệt.
- [ ] Có cơ chế chống replay, double submit, race condition và thực thi hai lần.
- [ ] Authorization và hạn mức được **kiểm lại ngay trước commit**.
- [ ] Thay email, số khôi phục, mật khẩu và authenticator có bước xác minh thích hợp.
- [ ] Bảo vệ enrollment/recovery/fallback tương xứng mức bảo đảm mong muốn.
- [ ] Phê duyệt giao dịch thể hiện **đúng người nhận, số tiền, loại hành động** và nội dung quan trọng.
- [ ] WebAuthn không bị diễn giải sai là chữ ký giao dịch tổng quát nếu chưa có binding riêng.
- [ ] Có phương án từ chối, báo cáo yêu cầu lạ và xử lý trường hợp mất authenticator.
- [ ] IP/GPS/device posture chỉ là tín hiệu rủi ro, không bị đếm là yếu tố MFA.
- [ ] Có audit và thông báo thay đổi nhạy cảm, không để lộ OTP/PIN/token trong log.
- [ ] Test cả API, tình huống giao dịch thay đổi, hành động đồng thời và lỗi dịch vụ.
- [ ] Theo dõi tỷ lệ chặn nhầm và ảnh hưởng tới người dùng có nhu cầu tiếp cận khác nhau.
- [ ] Có cách thu hồi phiên, authenticator và quyền đã cấp khi phát hiện gian lận.

## 23. Tổng kết

**Xác thực tăng cường đặt bằng chứng danh tính phù hợp ở đúng điểm rủi ro tăng lên.** Đổi thông tin khôi phục, thay authenticator, cấp quyền cao và giao dịch nhạy cảm không nên được phép chỉ vì người dùng đang giữ một cookie phiên hợp lệ.

Một chính sách tốt cần kết hợp:

- **Đánh giá hành động** theo hậu quả và yêu cầu mức bảo đảm.
- **Phương thức xác thực mạnh và đủ mới**, không mặc định OTP nào cũng đạt chống phishing.
- **Ràng buộc xác minh với đúng tài khoản, phiên, hành động và nội dung**.
- **Kiểm lại phân quyền/điều kiện trước thực thi**, chống sửa giao dịch giữa chừng và chống dùng lại kết quả.
- **Bảo vệ enrollment, recovery, session, audit và trải nghiệm người dùng**.

**Thông điệp cốt lõi:** *Đã đăng nhập không đồng nghĩa được phép thay mọi thứ; đã xác thực lại không đồng nghĩa đã phê duyệt đúng giao dịch. Step-up chỉ thực sự có giá trị khi chứng minh đúng người, đúng thời điểm, đúng mức bảo đảm và đúng hành động.*

### Tài liệu định hướng

- **NIST Digital Identity Guidelines (SP 800-63B):** mức bảo đảm authenticator, thời gian tái xác thực, phishing resistance và session management.
- **OWASP Authentication Cheat Sheet:** reauthentication cho sự kiện rủi ro, bảo vệ phiên và các thay đổi nhạy cảm.
- **OWASP Multifactor Authentication Cheat Sheet:** lựa chọn phương thức MFA, thay đổi yếu tố và khôi phục.
- **W3C WebAuthn / FIDO Alliance:** ràng buộc xác thực với đúng dịch vụ, user presence và user verification.
- **Chính sách bảo mật và quy định ngành áp dụng:** kiểm soát giao dịch, phân tách nhiệm vụ, audit và bảo vệ dữ liệu người dùng.

Khi đưa vào hệ thống thực tế, hãy đối chiếu **phiên bản hiện hành của tiêu chuẩn, công nghệ xác thực và yêu cầu pháp lý**, rồi thẩm định bằng kiểm thử có kiểm soát. Mẫu chính sách trong bài là tài liệu giảng dạy, **không phải cấu hình triển khai mặc định cho mọi dịch vụ**.
