# Tấn công đường đăng ký, thay đổi phương tiện và khôi phục tài khoản

Một hệ thống bắt buộc người dùng nhập mật khẩu rồi xác nhận bằng khóa bảo mật khi đăng nhập. Nhìn từ màn hình đăng nhập, đây là thiết kế có xác thực đa yếu tố (MFA) mạnh. Tuy nhiên, nếu một kẻ tấn công chỉ cần truy cập email, chiếm phiên đang mở hoặc thuyết phục nhân viên hỗ trợ để **thêm phương tiện xác thực của mình** vào tài khoản, thì những lần đăng nhập sau của kẻ đó có thể vượt qua MFA một cách “hợp lệ” về mặt giao thức.

Vì vậy, khi xây dựng **mô hình đe dọa (threat model)** cho MFA, không thể chỉ hỏi “có yếu tố thứ hai khi đăng nhập không?”. Phải xem xét cả **đăng ký ban đầu, bổ sung phương tiện, thay thiết bị, xóa yếu tố, thay kênh liên hệ, sử dụng mã dự phòng và khôi phục tài khoản**. Chính những đường đi này thường quyết định liệu kẻ tấn công có thể tạo một điểm bám lâu dài trong tài khoản hay không.

Bài học thuộc chương **Mô hình đe dọa**, trong học phần bảo mật tổng quát về xác thực đa yếu tố. Các nguyên tắc áp dụng cho tài khoản người dùng, tổ chức, ngân hàng, ứng dụng di động và dịch vụ trực tuyến; **không phụ thuộc ngôn ngữ lập trình hoặc công nghệ cụ thể**.

Sau bài học, bạn sẽ có thể:

- Vẽ vòng đời phương tiện xác thực và xác định **tài sản**, **đối thủ**, **điểm vào** và **ranh giới tin cậy**.
- Phân biệt chiếm tài khoản khi đăng nhập với chiếm tài khoản bằng cách **đăng ký thêm hoặc thay thế authenticator**.
- Phân tích các con đường tấn công qua phiên đã đăng nhập, email, số điện thoại, SIM swap, mã khôi phục và bộ phận hỗ trợ.
- Thiết kế kiểm soát theo từng hành động: xác thực lại, xác minh quyền sở hữu, cảnh báo, giới hạn thử, trì hoãn có điều kiện và thu hồi.
- Xây dựng ca kiểm thử bảo mật và quy trình ứng phó khi phương tiện bị mất hoặc tài khoản nghi bị chiếm.

## 1. Tại sao đường quản lý MFA quan trọng không kém đường đăng nhập?

MFA tăng yêu cầu đối với một lần đăng nhập: kẻ tấn công không chỉ cần mật khẩu mà còn phải đáp ứng một phương thức khác theo chính sách. Nhưng mọi tài khoản đều có **vòng đời**:

1. Tạo tài khoản và liên kết danh tính phù hợp.
2. Đăng ký phương tiện xác thực đầu tiên.
3. Sử dụng phương tiện để đăng nhập.
4. Thêm phương tiện dự phòng hoặc đổi điện thoại.
5. Tạm khóa, xóa hoặc thu hồi phương tiện cũ.
6. Khôi phục quyền truy cập khi người dùng mất toàn bộ phương tiện.

Mỗi bước tạo ra một con đường **cấp, thay đổi hoặc khôi phục quyền kiểm soát tài khoản**.

```mermaid
flowchart LR
    A["Tạo tài khoản"] --> B["Đăng ký phương tiện đầu tiên"]
    B --> C["Đăng nhập và dùng tài khoản"]
    C --> D["Thêm / thay / xóa phương tiện"]
    D --> C
    C --> E["Mất hoặc không dùng được phương tiện"]
    E --> F["Khôi phục quyền truy cập"]
    F --> B
    C --> G["Thu hồi / khóa / kết thúc tài khoản"]
    D --> G
```

Trong mô hình an toàn, **đăng ký thêm một phương tiện có thể nguy hiểm tương đương cấp một chìa khóa mới**. Người được phép có thêm phương tiện đó có thể không cần đánh cắp phương tiện cũ nữa.

Ví dụ: một tài khoản doanh nghiệp đã bật khóa bảo mật chống phishing. Nếu người có phiên web bị đánh cắp được phép thêm một passkey mới mà không cần xác thực lại ở mức phù hợp, yêu cầu khóa bảo mật trong các lần đăng nhập sau **không còn là rào cản hiệu quả** đối với kẻ tấn công đã chiếm được quy trình thêm phương tiện.

## 2. Thuật ngữ nền tảng và những ranh giới không được nhầm

| Thuật ngữ | Ý nghĩa trong mô hình đe dọa |
| --- | --- |
| **Tài khoản / identity** | Danh tính hoặc hồ sơ được hệ thống quản lý |
| **Authenticator / phương tiện xác thực** | Phương tiện tạo bằng chứng xác thực: khóa bảo mật, passkey, ứng dụng OTP, v.v. |
| **Enrollment / binding** | Đăng ký và gắn phương tiện với đúng tài khoản |
| **Authenticator management** | Thêm, đổi, xóa, tạm khóa, thu hồi phương tiện |
| **Recovery** | Quy trình lấy lại khả năng truy cập khi cách xác thực thông thường không sử dụng được |
| **Recovery code** | Mã dự phòng đã cấp trước để phục hồi theo chính sách; không tự động được coi là hai yếu tố |
| **Step-up / reauthentication** | Yêu cầu bằng chứng xác thực mới hoặc mạnh hơn cho hành động rủi ro |
| **Session / phiên** | Trạng thái sau khi đăng nhập, thường duy trì bằng cookie hoặc token |
| **Kênh liên hệ** | Email, số điện thoại hay phương thức gửi cảnh báo/phục hồi; không mặc nhiên là authenticator mạnh |
| **Relying party / dịch vụ sử dụng** | Bên dựa vào kết quả xác thực để phục vụ tài nguyên của mình |
| **Phê duyệt khôi phục** | Quyết định cho phép thiết lập lại quyền truy cập sau khi các điều kiện xác minh được đáp ứng |

Ba phân biệt đặc biệt quan trọng:

**Thứ nhất, “đã biết tên tài khoản” không có nghĩa “đã chứng minh là chủ tài khoản”.** Mã nhân viên, email, số điện thoại hay ngày sinh có thể là thông tin dễ biết hoặc đã bị lộ.

**Thứ hai, “có phiên đã đăng nhập” không đương nhiên đủ quyền thay đổi phương tiện xác thực.** Phiên có thể cũ, bị đánh cắp hoặc được tạo bằng phương thức không đáp ứng yêu cầu của hành động nhạy cảm.

**Thứ ba, “khôi phục được tài khoản” không đồng nghĩa “đã đạt lại mức bảo đảm ban đầu”.** Nếu phương pháp phục hồi yếu hơn đáng kể, việc đặt lại yếu tố cần được xem là một sự kiện rủi ro cao và có thể phải chịu giới hạn tạm thời.

## 3. Xác định tài sản cần bảo vệ

Threat model bắt đầu bằng tài sản, không bắt đầu bằng danh sách công cụ tấn công.

| Tài sản | Giá trị bảo vệ | Nếu bị chiếm hoặc sửa trái phép |
| --- | --- | --- |
| Liên kết giữa tài khoản và authenticator | Xác định những phương tiện nào được tin để đăng nhập | Kẻ tấn công có phương tiện của mình trong tài khoản |
| Khóa riêng hoặc bí mật dùng bởi authenticator | Tạo bằng chứng đăng nhập | Có thể giả danh hoặc sao chép khả năng xác thực, tùy thiết kế |
| Mã khôi phục và khóa dự phòng | Khôi phục khi mất phương tiện chính | Có thể dùng để bỏ qua đường đăng nhập thông thường |
| Phiên đăng nhập và token | Duy trì quyền truy cập sau xác thực | Người khác có thể hành động trong phiên đã xác thực |
| Địa chỉ email và số điện thoại khôi phục | Nhận thông báo, mã hoặc hướng dẫn phục hồi | Kẻ tấn công có thể chiếm quy trình đặt lại |
| Hồ sơ hỗ trợ và bằng chứng danh tính | Xác định ai đủ điều kiện được cấp lại quyền | Giả mạo yêu cầu hoặc lộ dữ liệu nhạy cảm |
| Nhật ký thêm/xóa/thu hồi phương tiện | Điều tra ai thay đổi quyền truy cập | Khó phát hiện, truy vết hoặc phục hồi sau sự cố |
| Quyền thao tác và dữ liệu nghiệp vụ | Tài liệu, thanh toán, thiết bị, thông tin cá nhân | Tác động thực tế từ việc chiếm tài khoản |

Một hệ thống cần bảo vệ **cả khả năng đăng nhập trong tương lai**. Đối thủ không nhất thiết phải lấy dữ liệu ngay; họ có thể thêm phương tiện, giữ quyền truy cập âm thầm rồi quay lại nhiều ngày sau.

## 4. Ai có thể tấn công và họ kiểm soát được gì?

Không nên đặt một đối thủ “toàn năng”. Hãy mô tả năng lực cụ thể để đánh giá kiểm soát có hiệu quả hay không.

| Hồ sơ đối thủ | Quyền kiểm soát giả định | Mục tiêu khả dĩ |
| --- | --- | --- |
| Kẻ biết mật khẩu | Có mật khẩu bị lộ hoặc tái sử dụng | Tìm đường không cần yếu tố thứ hai |
| Kẻ kiểm soát email | Đọc hoặc gửi email từ hộp thư liên hệ | Nhận liên kết khôi phục, thay cài đặt tài khoản |
| Kẻ chiếm số điện thoại | Nhận một số tin nhắn/cuộc gọi, ví dụ qua SIM swap | Lạm dụng SMS OTP hoặc quy trình dựa vào số điện thoại |
| Kẻ giữ phiên hợp lệ | Có cookie/token hoặc truy cập trình duyệt đã mở | Thêm phương tiện, thay kênh liên hệ, duy trì quyền truy cập |
| Người có thiết bị bị mất hoặc bị lấy trộm | Tiếp cận điện thoại/khóa vật lý; chưa chắc mở khóa được | Thử dùng authenticator, khai thác cơ chế mở khóa/dự phòng |
| Người biết thông tin cá nhân | Biết ngày sinh, số nhân viên, địa chỉ, lịch sử giao dịch | Mạo danh khi liên hệ hỗ trợ |
| Người nội bộ có quyền hỗ trợ | Có khả năng thực hiện một số bước reset theo quy trình | Lạm dụng quyền, bỏ qua kiểm soát hoặc bị lừa |
| Kẻ điều khiển ứng dụng/thiết bị bị xâm nhập | Có thể can thiệp giao diện, session hoặc dữ liệu tại thiết bị | Dẫn người dùng tới luồng đăng ký sai, chiếm phiên |

**SIM swap** là tình huống số điện thoại của người dùng bị chuyển quyền nhận dịch vụ sang SIM/eSIM do bên khác kiểm soát, theo một cách trái phép. Đây là rủi ro đối với quy trình dựa trên **quyền nhận SMS/cuộc gọi**, không đồng nghĩa kẻ tấn công kiểm soát toàn bộ thiết bị của nạn nhân.

Mỗi hồ sơ cần được đối chiếu với quy trình thật: nếu thêm passkey đòi một khóa bảo mật còn hoạt động mà đối thủ không kiểm soát, đường tấn công của kẻ chỉ biết mật khẩu có thể bị chặn. Nhưng nếu hệ thống cho phép thay thế khóa đó chỉ bằng email đã bị chiếm, lối phục hồi có thể phá vỡ rào chắn.

## 5. Ranh giới tin cậy trong vòng đời phương tiện

Một luồng quản lý authenticator thường đi qua nhiều thành phần:

```mermaid
flowchart TD
    U["Chủ tài khoản"] --> D["Thiết bị / authenticator hiện có"]
    U --> B["Ứng dụng hoặc trình duyệt"]
    B --> S["Dịch vụ quản lý tài khoản"]
    D --> B
    S --> M["Kho đăng ký authenticator"]
    S --> C["Email/SMS/push thông báo"]
    U --> H["Helpdesk hoặc kênh recovery"]
    H --> S
    S --> L["Audit và theo dõi bất thường"]
    C -. "Có thể bị chiếm độc lập" .-> U
```

Cần hỏi tại từng ranh giới:

1. Bên nhận **tin dữ liệu nào** do bên gửi cung cấp?
2. Bằng chứng đó có ràng buộc với **tài khoản, hành động và phiên hiện tại** không?
3. Có thể **phát lại hoặc dùng sai mục đích** bằng chứng không?
4. Người thực hiện có quyền gì: chỉ xem, thêm, xóa hay thay toàn bộ phương tiện?
5. Có dữ liệu nào được lấy trực tiếp từ **phiên hoặc kênh có thể bị chiếm** mà chưa được kiểm chứng độc lập?
6. Sự kiện có thể được ghi nhận và thu hồi sau đó không?

Ví dụ nguy hiểm: một phiên web đã đăng nhập được coi là đủ để thêm phương tiện mới; mã xác nhận thêm phương tiện được gửi đến email mà người có phiên cũng vừa thay đổi. Khi ấy **hai bước giao diện có thể dựa vào cùng một quyền kiểm soát đã bị chiếm**, không thực sự tăng độc lập.

## 6. Mối đe dọa tại đăng ký phương tiện đầu tiên

Đăng ký ban đầu (*initial enrollment*) là lúc hệ thống xác lập “từ nay, phương tiện này được tin để đăng nhập cho tài khoản này”.

### 6.1. Đăng ký trước khi xác minh chủ tài khoản

Một kịch bản rủi ro:

1. Tổ chức tạo tài khoản cho nhân viên nhưng chưa hoàn tất liên kết người thật với tài khoản.
2. Một người khác biết mã nhân viên hoặc chiếm được thư mời.
3. Người đó đăng ký phương tiện của mình đầu tiên.
4. Hệ thống từ đây coi phương tiện đó thuộc tài khoản hợp lệ.

Điểm yếu không nhất thiết nằm ở OTP hay khóa mật mã; nó nằm ở **bước xác định ai có quyền thực hiện enrollment**.

Biện pháp phòng vệ:

- Liên kết tài khoản với chủ thể qua quy trình đăng ký/identity proofing phù hợp mức rủi ro.
- Bảo vệ lời mời hoặc mã kích hoạt: thời hạn ngắn, dùng một lần, ràng buộc đối tượng và kênh chuyển giao thích hợp.
- Không xem thông tin công khai như tên, email hoặc mã nhân viên là bằng chứng duy nhất.
- Thông báo tới kênh đáng tin cậy khi lần đăng ký đầu tiên hoàn tất.
- Ghi rõ phương tiện nào đã được đăng ký, bởi luồng nào, vào thời điểm nào để hỗ trợ điều tra.
- Nếu chưa đủ tin cậy, không tự động cho phép các thao tác nhạy cảm trước khi hoàn tất xác minh theo chính sách.

### 6.2. Đăng ký đúng tài khoản nhưng nhầm phương tiện

Ngay cả khi người dùng hợp lệ đang đăng ký, họ có thể bị dẫn tới trang giả, chọn sai tài khoản hoặc làm theo hướng dẫn lừa đảo để gắn một phương tiện do người khác kiểm soát.

Với các phương thức khóa công khai như WebAuthn, việc đăng ký cần được hệ thống kiểm chứng theo giao thức, gồm challenge, ràng buộc với relying party và kết quả tạo credential. Nhưng **đúng giao thức chưa đủ để kết luận người ra lệnh thêm phương tiện có ý định hợp lệ**; cần bảo vệ nguồn gốc yêu cầu và ngữ cảnh thao tác.

Một giao diện quản lý nên hiển thị mục đích rõ ràng: “Đang thêm một phương tiện đăng nhập mới cho tài khoản này”, thay vì chỉ hiện thông điệp chung chung “Xác nhận để tiếp tục”.

## 7. Mối đe dọa khi thêm phương tiện vào tài khoản đang hoạt động

**Thêm authenticator** có thể tạo một đường đăng nhập mới độc lập với khóa/mã cũ. Đây là hành động rủi ro cao ngay cả khi chưa xóa bất kỳ yếu tố hiện có nào.

### 7.1. Chiếm phiên rồi thêm phương tiện

Kịch bản:

1. Người dùng đã đăng nhập từ trước; phiên còn hiệu lực.
2. Đối thủ có quyền sử dụng phiên đó do máy dùng chung, malware, token bị đánh cắp hoặc một sai sót quản lý phiên.
3. Đối thủ mở phần bảo mật và yêu cầu thêm authenticator mới.
4. Nếu dịch vụ chỉ kiểm tra “đã đăng nhập”, một phương tiện mới có thể được gắn vào tài khoản.
5. Đối thủ có khả năng truy cập tài khoản ở những lần sau ngay cả khi phiên bị đóng.

Cách giảm rủi ro:

- **Yêu cầu xác thực lại gần thời điểm thêm phương tiện**, theo phương thức và mức đảm bảo phù hợp.
- Không dùng chỉ mật khẩu cũ hoặc thông tin dễ biết làm bằng chứng bổ sung khi mô hình đe dọa đã gồm lộ mật khẩu.
- Ràng buộc xác nhận với **hành động cụ thể** (“thêm phương tiện X”) và phiên đang xử lý.
- Xác nhận phương tiện **mới hoạt động** trước khi đưa vào trạng thái có thể đăng nhập.
- Thông báo qua kênh đã được tin từ trước, cho người dùng cơ hội phát hiện thay đổi bất thường.
- Cho phép thu hồi nhanh phương tiện mới, đồng thời đánh giá các phiên đang mở.

**Không tuyệt đối hóa step-up:** nếu đối thủ đã chiếm cả phiên lẫn authenticator hiện có, việc xác thực lại bằng chính authenticator đó có thể không chặn được. Vì vậy cần kết hợp bảo vệ thiết bị, kiểm soát phiên, cảnh báo, giám sát và chính sách rủi ro.

### 7.2. “Xác thực lại” nhưng chỉ trên giao diện

Một nút “Nhập lại mật khẩu” không tự chứng minh hành động an toàn nếu:

- Đối thủ đã có mật khẩu.
- Việc xác thực lại không được **kiểm tra phía dịch vụ**.
- Kết quả được dùng cho nhiều hành động không liên quan trong thời gian dài.
- Xác nhận không ràng buộc với tài khoản/phương tiện đang thêm.
- Hệ thống có endpoint hoặc đường quản trị khác bỏ qua bước đó.

Yêu cầu an toàn là **chính sách được thực thi tại điểm quản lý authenticator**, không chỉ là một modal trong giao diện.

## 8. Thay phương tiện và xóa yếu tố cũ: nguy cơ khóa chủ tài khoản

Quy trình **thay điện thoại, thay khóa bảo mật hoặc chuyển sang ứng dụng OTP mới** khác với chỉ thêm một phương tiện dự phòng. Nó có thể bao gồm **vô hiệu hóa** phương tiện đang được tin.

Nguy cơ phổ biến:

| Tình huống | Hậu quả |
| --- | --- |
| Xóa phương tiện cũ trước khi kiểm tra phương tiện mới | Chủ tài khoản có thể tự khóa mình khỏi tài khoản |
| Thêm phương tiện mới mà không thông báo | Kẻ tấn công có khả năng đăng nhập lâu dài |
| Cho phép xóa toàn bộ MFA bằng một phiên cũ | Đường bảo vệ mạnh bị vô hiệu hóa qua chiếm phiên |
| Không thu hồi credential khi thiết bị mất | Kẻ có thiết bị có thể tiếp tục thử sử dụng |
| Chỉ xóa mục hiển thị mà không vô hiệu hóa credential thật | Phương tiện cũ vẫn có thể được verifier chấp nhận |
| Quên thu hồi session/token sau sự cố | Đối thủ giữ quyền truy cập dù đã thay mật khẩu/MFA |
| Chuyển đổi giữa phương thức có mức bảo đảm khác nhau mà không đánh giá | Đường đăng nhập mới yếu hơn chính sách dự kiến |

### Quy trình thay thế có kiểm soát

1. Xác minh **đúng tài khoản và ý định thay đổi**.
2. Kiểm tra người yêu cầu đáp ứng mức xác thực gần đây theo chính sách.
3. Tạo yêu cầu thêm phương tiện mới với thời hạn và trạng thái rõ ràng.
4. Hoàn tất **proof-of-possession** hoặc xác minh tương ứng trên phương tiện mới.
5. Chỉ sau khi hoàn thành, đánh dấu phương tiện mới ở trạng thái được phép sử dụng.
6. Thu hồi phương tiện cũ **theo ý định và thời điểm đã xác nhận**.
7. Cập nhật các phiên, thiết bị tin cậy và kênh khôi phục có liên quan.
8. Gửi thông báo tới kênh đã có từ trước và lưu sự kiện audit.

Khi phương tiện cũ đã **mất hoàn toàn**, không thể yêu cầu người dùng chứng minh bằng chính phương tiện đó. Lúc này phải chuyển sang **quy trình recovery riêng**, không được giả vờ rằng bước xác minh cũ vẫn tồn tại.

## 9. Thay email hoặc số điện thoại có thể là thay “chìa khóa khôi phục”

Một địa chỉ email hoặc số điện thoại đôi khi chỉ để nhận thông báo. Nhưng nếu dịch vụ cho phép dùng nó để **đặt lại mật khẩu hoặc thay MFA**, thì thay đổi kênh đó là hành động tác động trực tiếp tới an ninh tài khoản.

Ví dụ về chuỗi rủi ro:

```mermaid
flowchart LR
    A["Đối thủ có phiên hoặc quyền với email"] --> B["Đổi kênh khôi phục"]
    B --> C["Yêu cầu đặt lại / thay MFA"]
    C --> D["Đăng ký authenticator do đối thủ kiểm soát"]
    D --> E["Duy trì quyền đăng nhập"]
```

Các kiểm soát cần cân nhắc:

- Thay email/số điện thoại khôi phục phải được coi là **thao tác nhạy cảm**, không ngang với thay ảnh đại diện.
- Kiểm tra xác thực hiện tại, mức đảm bảo và rủi ro của phiên.
- Xác minh quyền kiểm soát **kênh mới**, nhưng không nhầm việc nhận được mã trên kênh mới với bằng chứng kênh cũ thuộc về người yêu cầu.
- Thông báo thay đổi tới **kênh cũ đã xác lập** khi có thể, kể cả khi người dùng đổi sang kênh mới.
- Với tài khoản rủi ro cao, cân nhắc thời gian chờ, phê duyệt bổ sung hoặc giới hạn tạm thời các thao tác nhạy cảm sau khi đổi.
- Có quy trình an toàn cho trường hợp **kênh cũ bị mất hoặc đã bị chiếm**; việc không nhận được email/SMS cũ không tự chứng minh yêu cầu đổi là hợp lệ.

### SIM swap và chuyển tiếp email

Nếu số điện thoại được dùng làm bằng chứng chính để đặt lại MFA, kẻ chiếm quyền nhận SMS có thể có lợi thế lớn. Tương tự, hộp thư bị chiếm có thể tạo điều kiện nhận link reset.

**Email và SMS là kênh giao tiếp hoặc cơ chế xác minh có các rủi ro riêng**, không tự trở thành yếu tố có mức bảo đảm giống khóa mật mã chống phishing. Khi dùng chúng cho recovery, phải xem xét năng lực đối thủ có thể chiếm email/số điện thoại mà không chiếm được phương tiện MFA chính.

Đổi một số điện thoại sau khi mới có sự kiện chuyển SIM bất thường có thể cần kiểm tra thêm; tuy nhiên tín hiệu rủi ro từ nhà mạng có thể không sẵn có hoặc không đủ tin cậy ở mọi nơi. Không phụ thuộc tuyệt đối vào một loại tín hiệu.

## 10. Khôi phục tài khoản là một phương thức cấp lại quyền truy cập

Khôi phục tài khoản (**account recovery**) có một mâu thuẫn khó tránh: cần giúp **chủ tài khoản thật** khi họ mất authenticator, nhưng không được mở lối đi dễ cho người **không phải chủ tài khoản**.

Một quy trình recovery thực chất có thể làm một hoặc nhiều việc sau:

- Cấp quyền truy cập tạm thời.
- Đặt lại mật khẩu.
- Vô hiệu hóa yêu cầu về phương tiện cũ.
- Cho phép đăng ký authenticator mới.
- Thu hồi credential và session hiện có.
- Thay kênh liên hệ hoặc thông tin danh tính đã xác minh.

Vì tác động lớn, recovery phải được xem như **một luồng xác thực/cấp quyền đặc biệt**, không chỉ là một biểu mẫu hỗ trợ khách hàng.

### 10.1. Trường hợp vẫn còn phương tiện dự phòng

Nếu người dùng đã đăng ký một khóa bảo mật dự phòng, passkey khác hoặc mã khôi phục hợp lệ từ trước, hệ thống có thể dùng phương án đó theo chính sách rồi hỗ trợ thay phương tiện bị mất.

Ưu điểm: bằng chứng dự phòng được thiết lập **trước khi sự cố xảy ra**. Tuy nhiên, nó vẫn cần bảo vệ khỏi lộ, bị đánh cắp, dùng lại trái phép hoặc bị chuyển giao cho người khác.

### 10.2. Trường hợp mất tất cả phương tiện

Nếu không còn cách xác thực thông thường, dịch vụ phải quyết định có đủ bằng chứng để cấp lại quyền hay không. Các lựa chọn có thể gồm xác minh danh tính theo mức rủi ro, chứng cứ đăng ký trước đó, quy trình được kiểm soát của tổ chức hoặc hỗ trợ trực tiếp.

**Không có quy tắc an toàn tuyệt đối rằng mọi tài khoản đều phải được khôi phục tự động.** Với tài khoản hoặc dữ liệu có mức đảm bảo rất cao, dịch vụ có thể cần trì hoãn, giới hạn quyền tạm thời, xác minh bổ sung hoặc chấp nhận việc chưa thể phục hồi ngay khi bằng chứng không đủ.

Không được coi thông tin như **ngày sinh, số căn cước, tên mẹ, địa chỉ hoặc mã nhân viên** là bí mật chỉ người thật mới biết. Những thông tin đó có thể đã công khai, bị lộ hoặc được đối thủ thu thập.

## 11. Mã khôi phục: công cụ cần thiết nhưng là tài sản nhạy cảm

**Recovery codes** thường được cấp trước để người dùng cất giữ phòng khi mất phương tiện thông thường.

Thuộc tính mong muốn:

- Đủ khó đoán và được tạo bằng cơ chế ngẫu nhiên phù hợp.
- Chỉ cấp cho người dùng theo kênh được bảo vệ.
- Được hướng dẫn cất giữ riêng, an toàn; không đăng vào chat, email công khai hoặc ảnh chụp màn hình chia sẻ.
- Có thời hạn sử dụng hoặc giới hạn theo chính sách; thường **dùng một lần** đối với mỗi mã.
- Không được sử dụng lại sau khi đã đổi hoặc thu hồi bộ mã.
- Có giới hạn số lần thử và giám sát hành vi dò đoán.
- Hệ thống không lưu mã rõ ở nơi truy cập rộng; cách kiểm chứng/lưu trữ phải phù hợp mức entropy và mô hình bảo mật.
- Việc dùng mã để recovery cần được ghi audit và thông báo phù hợp.

**Mã khôi phục không tự động là “yếu tố thứ hai” độc lập.** Nếu người dùng lưu mã dự phòng cùng mật khẩu trong một tệp bị lộ, hai thứ có thể bị đánh cắp cùng lúc. Cũng không nên gọi một chuỗi nhập duy nhất là MFA chỉ vì nó được đặt tên là “recovery code”.

### Trường hợp nguy hiểm

Một người đang ở trên máy tính công cộng chọn “hiển thị mã khôi phục”, rồi lưu ảnh chụp vào thư mục đồng bộ của máy. Sau đó kẻ khác lấy được ảnh. Đường recovery giờ phụ thuộc vào **một bí mật dễ bị sao chép**, khác với việc xác thực bằng khóa phần cứng.

Giải pháp không phải bỏ hoàn toàn mã khôi phục, mà là thiết kế phát hành, hướng dẫn bảo quản, kiểm soát sử dụng, thu hồi và phát hiện bất thường phù hợp.

## 12. Helpdesk và tấn công phi kỹ thuật

Nhân viên hỗ trợ có thể là kênh recovery hợp lệ khi người dùng không còn phương tiện. Nhưng đối thủ cũng có thể **mạo danh chủ tài khoản**, tạo cảm giác khẩn cấp hoặc khai thác quyền reset của nhân viên.

Ví dụ người gọi nói:

> “Tôi đang đi công tác, mất điện thoại và cần vào tài khoản gấp để phê duyệt giao dịch. Tôi có thể đọc mã nhân viên và ngày sinh.”

Thông tin đó có thể giúp **tìm hồ sơ**, nhưng không đủ để kết luận người gọi là chủ tài khoản. Một yêu cầu khẩn cấp không tự tạo quyền bỏ qua chính sách.

Các biện pháp nên có:

1. **Thủ tục xác minh được định nghĩa trước** theo loại tài khoản và mức rủi ro; không tùy ý cho nhân viên chọn câu hỏi yếu.
2. **Quyền tối thiểu:** nhân viên hỗ trợ chỉ được thực hiện loại thay đổi họ được phép, không cần xem secret hoặc khóa riêng.
3. **Phê duyệt hai người** hoặc phân tách nhiệm vụ cho tài khoản đặc biệt, khi phù hợp.
4. **Không nhận diện qua số gọi đến đơn thuần** hoặc thông tin hồ sơ có thể công khai.
5. **Audit cả hành động quản trị**, ai yêu cầu, ai duyệt, bằng chứng loại nào được chấp nhận, kết quả gì.
6. **Thông báo độc lập** qua kênh đã đăng ký trước nếu còn an toàn.
7. **Quy trình từ chối/leo thang** khi bằng chứng không đủ, thay vì ép hỗ trợ cấp quyền.

Cần giữ cân bằng: quy trình càng cứng nhắc càng dễ làm người dùng thật bị khóa. Giải pháp là **có nhiều phương án hợp lệ với mức xác minh tương xứng**, không phải tùy ý bỏ kiểm soát vì người gọi tỏ ra đáng tin.

## 13. Các đường tấn công ghép nhiều bước

Một threat model tốt không chỉ liệt kê “phishing”, “SIM swap” hay “session theft” riêng lẻ. Nó xem **các bước có thể nối tiếp nhau thế nào để đạt mục tiêu**.

### Kịch bản A — Chiếm phiên để duy trì quyền lâu dài

| Giai đoạn | Diễn biến | Điểm kiểm soát |
| --- | --- | --- |
| 1 | Đối thủ có quyền sử dụng phiên đang đăng nhập | Bảo vệ phiên, giới hạn thời hạn, phát hiện bất thường |
| 2 | Mở phần quản lý authenticator | Quyền truy cập quản trị tài khoản riêng |
| 3 | Yêu cầu thêm phương tiện mới | Reauthentication/step-up có hiệu lực phía dịch vụ |
| 4 | Phương tiện được liên kết | Xác minh phương tiện mới, cảnh báo và audit |
| 5 | Đối thủ đăng nhập lại về sau | Thu hồi credential lạ, session và kiểm tra hoạt động khác |

Nếu chỉ khắc phục giai đoạn 1 mà **không thu hồi authenticator lạ ở giai đoạn 4**, quyền truy cập của đối thủ có thể vẫn tồn tại.

### Kịch bản B — Chiếm kênh liên hệ để mở đường recovery

| Giai đoạn | Diễn biến | Điểm kiểm soát |
| --- | --- | --- |
| 1 | Đối thủ kiểm soát hộp thư hoặc số điện thoại | Bảo vệ kênh, đánh giá rủi ro |
| 2 | Yêu cầu khôi phục tài khoản | Không coi quyền nhận email/SMS là bằng chứng đủ cho mọi tài khoản |
| 3 | Vô hiệu hóa yếu tố cũ hoặc thêm yếu tố mới | Quy trình recovery độc lập và kiểm soát nâng quyền |
| 4 | Đối thủ giành quyền đăng nhập | Thu hồi, cảnh báo, kiểm tra hành động sau recovery |

Khi hệ thống có **lối khôi phục yếu hơn đăng nhập chính**, độ mạnh của MFA chính chỉ bảo vệ được những đường đi không qua recovery.

### Kịch bản C — Mạo danh hỗ trợ để reset

| Giai đoạn | Diễn biến | Điểm kiểm soát |
| --- | --- | --- |
| 1 | Đối thủ thu thập thông tin hồ sơ | Không dùng PII dễ biết làm “mật khẩu” |
| 2 | Gọi helpdesk với tình huống khẩn | Quy trình xác minh và chống social engineering |
| 3 | Nhân viên cấp lại quyền trái chính sách | RBAC, phê duyệt, audit, cảnh báo |
| 4 | Đối thủ đăng ký phương tiện riêng | Chính sách enrollment sau recovery, giới hạn rủi ro |

Các kịch bản này giúp thấy **mục tiêu của đối thủ là kiểm soát tài khoản**, không nhất thiết là “phá” thuật toán OTP hay WebAuthn.

## 14. Ma trận đe dọa theo từng thao tác quản lý

| Thao tác | Mục tiêu tấn công | Kiểm soát trọng tâm | Bằng chứng cần quan sát |
| --- | --- | --- | --- |
| Đăng ký phương tiện đầu tiên | Gắn phương tiện của người khác vào tài khoản chưa bảo vệ | Identity/account binding, invitation bảo vệ, hạn dùng | Sự kiện đăng ký đúng tài khoản và đúng quy trình |
| Thêm phương tiện | Duy trì đăng nhập từ thiết bị đối thủ | Step-up phù hợp, proof-of-possession, thông báo | Sự kiện thêm, phương tiện mới, mức xác thực của yêu cầu |
| Xóa phương tiện | Làm yếu hoặc khóa chủ tài khoản | Kiểm tra quyền, phương án còn lại, thu hồi đúng credential | Ai xóa, cái gì bị thu hồi, trạng thái sau xóa |
| Thay email/số điện thoại | Chiếm kênh recovery | Xác thực lại, kiểm kênh mới, cảnh báo kênh cũ | Kênh nào đổi, thời điểm, các sự kiện liền kề |
| Dùng mã recovery | Bỏ qua phương tiện chính | Mã khó đoán/dùng một lần, rate limit, audit | Mã có được chấp nhận một lần, lần dùng lại bị từ chối |
| Helpdesk reset | Lừa hoặc lạm dụng quyền nhân viên | Quy trình danh tính, phân quyền, phê duyệt | Chủ thể yêu cầu, người xử lý, chứng cứ/approval |
| Đổi toàn bộ MFA | Chiếm tài khoản và loại bỏ đường truy cập cũ | Recovery độc lập, giới hạn sau reset, thông báo | Authenticator cũ/mới và phiên bị thu hồi |
| Khóa/thu hồi khi mất thiết bị | Tiếp tục dùng credential bị mất | Vô hiệu hóa tại verifier, kiểm phiên và kênh backup | Thử đăng nhập bằng credential cũ bị từ chối |

Các kiểm soát trong bảng là **gợi ý thiết kế theo rủi ro**, không phải danh sách thao tác bắt buộc giống nhau cho mọi dịch vụ. Một diễn đàn ít rủi ro và hệ thống phê duyệt tiền có thể cần những mức kiểm chứng khác nhau, nhưng cả hai đều phải hiểu các đường đi tới quyền truy cập.

## 15. Xác thực lại: mạnh đến đâu và khi nào?

Khi một người đã đăng nhập muốn thêm/xóa MFA, hệ thống có thể yêu cầu **xác thực lại gần thời điểm thực hiện**.

Các câu hỏi thực tế:

- Việc xác thực lại có dùng **authenticator đã đăng ký trước** hay chính kênh mới sắp đăng ký?
- Có bảo vệ trước phishing, chuyển tiếp mã hoặc thao tác nhầm không?
- Bằng chứng có liên hệ với **yêu cầu hiện tại và hành động cụ thể** không?
- Nếu phiên vừa được xác thực yếu, có bắt buộc nâng mức đảm bảo không?
- Thời gian hiệu lực của bằng chứng xác thực lại có hợp lý với rủi ro?
- Với tài khoản có quyền cao, có cần phương thức chống phishing hoặc phê duyệt thứ hai không?
- Nếu không còn phương tiện cũ, hệ thống có chuyển đúng sang recovery được kiểm soát không?

**Yêu cầu một lần OTP bổ sung không tự đủ**: nếu đối thủ kiểm soát cùng số điện thoại dùng để nhận OTP và đặt lại tài khoản, việc thêm bước OTP vẫn phụ thuộc vào cùng điểm yếu.

Ngược lại, không nên bắt buộc một khóa bảo mật cũ không còn tồn tại trong mọi trường hợp: làm như vậy khiến người dùng hợp lệ không có cách khôi phục. **Đường recovery phải được thiết kế riêng** và được coi là ngoại lệ có kiểm soát, chứ không phải đường bỏ qua ẩn.

## 16. Cảnh báo, trì hoãn và bảo vệ người dùng: vai trò và giới hạn

**Thông báo thay đổi phương tiện** là công cụ phát hiện và phản hồi, không phải bằng chứng xác thực độc lập.

Nội dung cảnh báo nên cho người dùng biết:

- Loại sự kiện: thêm, xóa, thay phương tiện, đổi kênh recovery hoặc dùng mã khôi phục.
- Thời gian gần đúng và thông tin ngữ cảnh vừa đủ để nhận biết hành động.
- Hướng dẫn rõ ràng khi **không phải chính họ thực hiện**.
- Đường liên hệ/thu hồi đáng tin cậy, không dẫn người dùng tới một trang giả không rõ nguồn.

**Kênh cũ đã được tin** có thể hữu ích để cảnh báo khi kênh mới bị thay. Nhưng nếu kênh cũ cũng đã bị chiếm, cảnh báo có thể không tới được chủ tài khoản.

Một số hệ thống áp dụng **cooldown** hoặc hạn chế tạm thời sau recovery, đổi số điện thoại hoặc thêm authenticator. Điều này có thể tạo khoảng thời gian phát hiện hành vi bất thường, đặc biệt trước giao dịch rủi ro cao.

Tuy nhiên, thời gian chờ **không tự ngăn tấn công** nếu không ai nhận được cảnh báo, và có thể gây bất tiện nghiêm trọng cho người dùng thật. Phải thiết kế chính sách dựa trên mức rủi ro, có đường giải quyết trường hợp cấp bách được kiểm soát.

## 17. Tín hiệu rủi ro và quyết định theo ngữ cảnh

Một hệ thống có thể xem xét tín hiệu như:

- Phương tiện mới được yêu cầu thêm ngay sau khi mật khẩu vừa bị đặt lại.
- Email/số điện thoại recovery vừa thay, rồi lập tức xóa MFA cũ.
- Phiên chưa xác thực gần đây nhưng yêu cầu thao tác nhạy cảm.
- Thiết bị hoặc môi trường truy cập thay đổi lớn so với mẫu hoạt động thông thường.
- Nhiều lần nhập sai mã recovery hoặc nhiều yêu cầu reset thất bại.
- Yêu cầu helpdesk bất thường hoặc liên tục đổi kênh.
- Đăng ký nhiều authenticator mới trong một khoảng thời gian ngắn.

Những tín hiệu này dùng để **đánh giá rủi ro**, không phải chứng minh người dùng gian lận. Ví dụ đổi địa chỉ mạng có thể xảy ra khi người dùng đi công tác, dùng mạng di động hoặc VPN. Một hệ thống dựa quá nhiều vào vị trí hoặc “thiết bị lạ” có thể gây từ chối nhầm và xâm phạm quyền riêng tư.

Tùy mức độ, hệ thống có thể quyết định: cho phép, yêu cầu xác thực bổ sung, yêu cầu phê duyệt, trì hoãn, giới hạn thao tác hoặc chuyển sang xét duyệt. Nên ghi nhận **lý do chính sách** mà không lưu bí mật hay dữ liệu cá nhân quá mức.

## 18. Audit để phát hiện đường chiếm tài khoản

Khi điều tra sự cố, chỉ thấy log “đăng nhập thành công” là không đủ. Cần có dấu vết các **thao tác thay đổi quyền xác thực**.

Thông tin nên được lưu ở mức cần thiết:

| Nhóm sự kiện | Metadata có ích |
| --- | --- |
| Enrollment | Tài khoản tham chiếu, thời gian, trạng thái, loại phương tiện ở mức phù hợp |
| Thêm/xóa/thu hồi | Credential tham chiếu, loại thao tác, trạng thái trước/sau, nguồn yêu cầu |
| Xác thực lại | Thời gian, mức/method đã đáp ứng theo chính sách, không ghi secret |
| Recovery | Phương thức recovery, quyết định, người hoặc quy trình phê duyệt |
| Thay kênh liên hệ | Loại kênh được đổi, mốc thời gian, cảnh báo đã phát |
| Phiên | Session/token bị thu hồi hoặc tiếp tục hoạt động theo chính sách |
| Cảnh báo | Sự kiện nào kích hoạt, gửi qua kênh nào, kết quả gửi nếu biết |
| Điều tra | Correlation ID, case ID và trạng thái xử lý |

**Không lưu** mật khẩu, mã OTP, mã recovery, khóa riêng, liên kết reset nguyên vẹn, ảnh sinh trắc học hay câu trả lời dùng để xác minh cá nhân trong log có người đọc rộng.

Cũng cần hạn chế quyền xem log: metadata về tài khoản, thiết bị và địa chỉ liên hệ có thể nhạy cảm. Audit phải phục vụ điều tra mà không trở thành một nguồn lộ dữ liệu mới.

### Ví dụ bản ghi logic, không phụ thuộc sản phẩm

```text
event: authenticator_added
account_ref: U-042
credential_ref: C-202
initiated_via: active_session
reauthentication_policy: satisfied
notification: queued_to_existing_channel
result: success
```

Bản ghi này chỉ minh họa loại thông tin cần thiết; không phải bằng chứng rằng chính sách “satisfied” đã được thực thi đúng. Kiểm thử phải đối chiếu cách ra quyết định thật của hệ thống.

## 19. Bộ ca kiểm thử bảo mật cho enrollment, thay đổi và recovery

Thử nghiệm chỉ thực hiện trên **môi trường kiểm thử và tài khoản được cho phép**, không truy cập tài khoản của người khác.

| Ca | Điều kiện / yêu cầu | Kết quả mong đợi |
| --- | --- | --- |
| T1 | Có username và thông tin cá nhân nhưng không có bằng chứng đăng ký | Không được tự gắn authenticator vào tài khoản |
| T2 | Link/mã enrollment đã dùng một lần hoặc hết hạn | Không thể dùng lại để thêm phương tiện |
| T3 | Phiên đã cũ yêu cầu thêm passkey | Cần reauthentication/step-up theo chính sách |
| T4 | Phiên không đáp ứng yêu cầu mạnh nhưng gọi trực tiếp thao tác thêm authenticator | Bị từ chối ở phía dịch vụ, không chỉ bị ẩn nút |
| T5 | Phương tiện mới chưa hoàn tất xác minh quyền kiểm soát | Chưa được coi là credential đăng nhập hoạt động |
| T6 | Xóa phương tiện duy nhất còn hoạt động | Chỉ cho phép theo quy trình thay thế/recovery an toàn, không tạo trạng thái ngoài dự kiến |
| T7 | Đổi email khôi phục rồi ngay lập tức đặt lại MFA | Chính sách rủi ro và xác thực bổ sung được thực thi |
| T8 | Mã recovery được dùng thành công rồi dùng lần nữa | Lần dùng lại bị từ chối nếu chính sách quy định mã một lần |
| T9 | Nhập sai nhiều mã khôi phục | Có giới hạn thử và ghi nhận rủi ro thích hợp |
| T10 | Mất thiết bị và yêu cầu thu hồi credential | Credential đã thu hồi không được verifier chấp nhận |
| T11 | Helpdesk reset mà thiếu phê duyệt/quyền cần thiết | Từ chối và lưu dấu vết kiểm toán |
| T12 | Authenticator mới được thêm trái phép | Có khả năng cảnh báo, xác định sự kiện và thu hồi |
| T13 | Sau đổi MFA, token/phiên cũ vẫn tồn tại | Hành vi tuân theo chính sách thu hồi đã định và được kiểm thử |
| T14 | Người dùng không còn yếu tố cũ nhưng có đường khôi phục hợp lệ | Có thể được phục hồi theo mức rủi ro, không đòi điều không thể |
| T15 | Người dùng hoàn tất MFA mạnh nhưng không có quyền nghiệp vụ | Vẫn bị từ chối thao tác không được phân quyền |

Đừng chỉ đánh dấu **PASS** khi giao diện hiện thông báo thành công. Với các ca trên, cần kiểm tra **trạng thái credential thực tế, quyết định tại dịch vụ xác minh, session/token và log sự kiện**.

## 20. Xử lý khi nghi tài khoản đã bị gắn authenticator lạ

Kịch bản: người dùng nhận cảnh báo “đã thêm phương tiện đăng nhập mới” nhưng khẳng định mình không thực hiện.

### Quy trình ứng phó ở mức nguyên tắc

1. **Xác nhận nguồn cảnh báo an toàn.** Không nhập mật khẩu hay mã MFA vào đường dẫn đáng ngờ trong email/tin nhắn; truy cập kênh hỗ trợ chính thức đã biết.
2. **Giảm nguy cơ tiếp tục truy cập** theo chính sách: khóa tạm thời thao tác nhạy cảm hoặc hạn chế tài khoản khi có căn cứ.
3. **Rà soát toàn bộ authenticator** đã đăng ký, thời điểm thêm, phương pháp recovery và các thay đổi email/số điện thoại.
4. **Thu hồi phương tiện lạ** tại hệ thống xác thực; không chỉ xóa tên hiển thị.
5. **Đánh giá session/token đang hoạt động**, thu hồi những phiên cần thiết và kiểm tra thiết bị được tin cậy.
6. **Thay hoặc xoay các bí mật liên quan** khi phù hợp, đồng thời kiểm tra xem còn kênh khôi phục bị chiếm không.
7. **Kiểm tra tác động nghiệp vụ:** dữ liệu bị truy cập, giao dịch được tạo, quyền bị sửa và các tài khoản liên quan.
8. **Khôi phục quyền cho chủ tài khoản thật** bằng một quy trình đáng tin cậy trước khi mở lại đầy đủ.
9. **Lưu bằng chứng và cải thiện kiểm soát** ở đúng đường bị khai thác.

Chỉ đổi mật khẩu **có thể chưa đủ** nếu đối thủ vẫn giữ passkey/khóa bảo mật đã đăng ký hoặc phiên còn hiệu lực. Cũng đừng xóa hết dữ liệu audit ngay khi muốn “dọn tài khoản”; phải cân bằng bảo toàn bằng chứng, quyền riêng tư và chính sách giữ log.

### Nếu người dùng mất phương tiện thật

Đây không mặc nhiên là dấu hiệu bị tấn công. Tuy nhiên, dịch vụ không thể biết chỉ từ một câu tự khai rằng phương tiện thực sự đã mất. Quy trình tốt cần **giúp người dùng hợp lệ phục hồi** trong khi vẫn chống lại người mạo danh khai báo cùng lý do.

## 21. Đo hiệu quả kiểm soát mà không tự tạo cảm giác an toàn

Một số chỉ số có ích cho nhóm vận hành:

- Tỷ lệ yêu cầu thêm/xóa authenticator có kiểm tra xác thực lại theo chính sách.
- Số sự kiện đổi kênh khôi phục sát với sự kiện reset MFA.
- Tỷ lệ recovery thành công, thất bại và trường hợp người dùng hợp lệ bị từ chối nhầm.
- Số lần mã dự phòng bị thử sai hoặc dùng lại.
- Thời gian từ sự kiện thêm phương tiện bất thường đến khi người dùng được cảnh báo.
- Thời gian phát hiện, thu hồi và phục hồi sau sự cố.
- Tỷ lệ helpdesk reset không đủ chứng cứ hoặc bị chuyển cấp xem xét.
- Tỷ lệ tài khoản có phương tiện dự phòng mạnh được đăng ký từ trước.

Các số liệu cần được giải thích theo bối cảnh. **Số recovery thất bại tăng** có thể do tấn công bị chặn, nhưng cũng có thể do người dùng hợp lệ mất quyền truy cập. **Số phương tiện đăng ký tăng** có thể phản ánh chương trình tăng cường bảo mật, không nhất thiết là hành vi xấu.

Đừng tối ưu số liệu “ít ticket hỗ trợ nhất” bằng cách bỏ kiểm tra xác minh; điều đó có thể làm số sự cố chiếm tài khoản tăng dù trải nghiệm phục hồi trở nên nhanh hơn.

## 22. Checklist thiết kế đường đăng ký và recovery

Trước khi triển khai hoặc đánh giá một dịch vụ MFA, trả lời được các câu hỏi:

- [ ] Ai có quyền **đăng ký phương tiện đầu tiên**, và chứng cứ liên kết với chủ tài khoản là gì?
- [ ] Lời mời/mã kích hoạt có **giới hạn thời gian, dùng một lần và ràng buộc mục đích** không?
- [ ] Thêm/xóa/thay phương tiện có yêu cầu xác thực lại **được kiểm tra phía dịch vụ** không?
- [ ] Phương tiện mới có phải chứng minh quyền kiểm soát trước khi được kích hoạt không?
- [ ] Có cách phát hiện kẻ tấn công **chiếm phiên rồi thêm phương tiện** không?
- [ ] Đổi email/số điện thoại có được xử lý như thay **kênh khôi phục nhạy cảm** không?
- [ ] Có thông báo tới kênh đã đăng ký trước và đường phản hồi đáng tin cậy không?
- [ ] Mã recovery có khó đoán, giới hạn thử, dùng một lần và thu hồi được không?
- [ ] Người mất toàn bộ phương tiện có đường recovery được kiểm soát phù hợp rủi ro không?
- [ ] Helpdesk có quy trình kiểm chứng, phân quyền và phê duyệt không?
- [ ] Có thể **thu hồi credential thật**, không chỉ xóa mục trong giao diện không?
- [ ] Các phiên/token liên quan có được xét thu hồi sau sự cố hoặc thay đổi nhạy cảm không?
- [ ] Có kiểm tra được những thao tác không được phép qua mọi đường giao diện và dịch vụ không?
- [ ] Audit đủ truy vết enrollment, change, recovery và approval nhưng không lộ mã bí mật không?
- [ ] Có phương án dự phòng cho người dùng hợp lệ mà không hạ thấp toàn bộ chính sách xác thực không?

## 23. Bài tập thực hành và thảo luận

**Bài 1 — Vẽ threat model.** Với một tài khoản doanh nghiệp dùng mật khẩu và khóa bảo mật, vẽ sơ đồ gồm người dùng, authenticator, trình duyệt, hệ thống tài khoản, email và helpdesk. Đánh dấu ít nhất bốn ranh giới tin cậy và tài sản đi qua chúng.

**Bài 2 — Phiên bị chiếm.** Giả sử kẻ tấn công có một phiên web hợp lệ nhưng không có khóa bảo mật gốc. Thiết kế quy trình **thêm khóa mới** sao cho quyền có phiên đơn thuần chưa đủ. Nêu điểm kiểm tra ở giao diện và phía dịch vụ.

**Bài 3 — SIM swap.** Một dịch vụ cho phép thay toàn bộ MFA chỉ bằng mã SMS gửi tới số đã đăng ký. Phân tích tài sản, năng lực đối thủ, đường chiếm tài khoản, ảnh hưởng và hai biện pháp thay đổi thiết kế.

**Bài 4 — Thay điện thoại hợp lệ.** Người dùng vẫn còn điện thoại cũ và muốn chuyển sang máy mới. Thiết kế thứ tự đăng ký, thử phương tiện mới, thu hồi phương tiện cũ, thông báo và xử lý nếu bước chuyển thất bại giữa chừng.

**Bài 5 — Mất tất cả yếu tố.** Người dùng không còn điện thoại/khóa bảo mật và không có mã dự phòng. Đề xuất một quy trình recovery có thể kiểm chứng, chỉ ra lúc nào nên trì hoãn hoặc không cấp quyền ngay, và cách bảo vệ người dùng khỏi bị khóa tài khoản vô hạn.

**Bài 6 — Helpdesk.** Một người gọi có đầy đủ tên, mã nhân viên, ngày sinh và yêu cầu bỏ MFA gấp. Hãy viết tiêu chí để nhân viên hỗ trợ **không lấy các thông tin này làm bằng chứng duy nhất**, và khi nào cần chuyển cấp phê duyệt.

**Bài 7 — Ma trận kiểm thử.** Chọn sáu ca trong mục 19. Với mỗi ca, ghi: điều kiện ban đầu, hành động kiểm thử được phép, kết quả mong đợi và bằng chứng không nhạy cảm cần lưu.

**Bài 8 — Cảnh báo và phản hồi.** Soạn một thông báo cho người dùng vừa thêm passkey mới, thể hiện sự kiện, thời điểm, cảnh báo khi không phải chủ tài khoản và đường hỗ trợ đáng tin. Không đặt liên kết reset kèm secret trong thông báo.

**Bài 9 — Phân loại mức rủi ro.** Xem xét ba tài khoản: diễn đàn thảo luận, hồ sơ nhân viên và tài khoản phê duyệt thanh toán. Xác định điểm nào trong enrollment/recovery phải tăng mức kiểm chứng và vì sao.

**Bài 10 — Điều tra sự cố.** Một người dùng báo bị chiếm tài khoản dù đã đổi mật khẩu. Log cho thấy trước đó có thêm phương tiện mới qua phiên cũ. Lập danh sách tài sản và phiên cần kiểm tra/thu hồi, đồng thời xác định kiểm soát phòng ngừa đã thiếu.

### Câu hỏi tự đánh giá

1. Vì sao MFA mạnh khi đăng nhập không đủ nếu đường thêm authenticator yếu?
2. Tại sao đăng ký phương tiện đầu tiên cần liên kết chính xác với chủ tài khoản?
3. Đối thủ chiếm phiên nhưng không biết mật khẩu có thể gây nguy cơ gì ở phần quản lý MFA?
4. Vì sao xác thực lại phải được kiểm tra ở phía dịch vụ?
5. Kênh email/số điện thoại và authenticator mạnh khác nhau thế nào trong recovery?
6. SIM swap ảnh hưởng đường khôi phục dựa trên cơ chế nào?
7. Khi nào cần sử dụng recovery thay vì bắt người dùng dùng phương tiện cũ?
8. Mã recovery có tự động tạo ra MFA hai yếu tố không? Vì sao?
9. Vì sao xóa mục hiển thị trong giao diện chưa chắc đã thu hồi credential?
10. Thay authenticator có thể ảnh hưởng tới những session/token nào?
11. Vì sao helpdesk không nên chỉ dựa vào ngày sinh hay mã nhân viên?
12. Cảnh báo có giúp phát hiện thay đổi nhưng vì sao không phải bằng chứng xác thực?
13. Một cooldown sau recovery có lợi và có giới hạn gì?
14. Khi điều tra, vì sao cần kiểm tra cả phương tiện lạ lẫn những quyền nghiệp vụ đã bị dùng?
15. Vì sao hoàn thành MFA sau recovery không đồng nghĩa tự có quyền thực hiện mọi thao tác?

## 24. Ghi nhớ

- **Đăng ký, thêm, thay, xóa và khôi phục phương tiện là các đường cấp quyền xác thực**, cần được bảo vệ chặt như chính đăng nhập.
- **Mục tiêu của kẻ tấn công có thể là gắn authenticator của mình để đăng nhập về sau**, không phải trực tiếp phá OTP hoặc thuật toán mật mã.
- **Chiếm phiên, chiếm email/số điện thoại và lừa helpdesk** có thể nối thành đường tấn công dù phương thức MFA chính rất mạnh.
- **Enrollment cần chứng minh đúng chủ tài khoản; thêm/thay phương tiện cần xác thực lại và kiểm chứng phương tiện mới** theo mức rủi ro.
- **Recovery là trường hợp đặc biệt:** phải giúp người dùng thật khi mất yếu tố, nhưng không được dùng thông tin công khai hoặc một kênh dễ bị chiếm làm bằng chứng đủ cho mọi tài khoản.
- **Thu hồi credential, quản lý phiên, thông báo và audit** phải được thiết kế xuyên suốt vòng đời; đổi mật khẩu đơn lẻ có thể không đủ sau khi phương tiện lạ đã được thêm.
- **MFA không thay thế phân quyền:** ngay cả chủ thể đã xác thực mạnh vẫn phải được kiểm tra quyền với từng tài nguyên và hành động.
- **Threat model hiệu quả nối được đối thủ → điểm vào → ranh giới → hành động → tài sản bị tác động → kiểm soát và phép thử**, thay vì chỉ liệt kê tên các cuộc tấn công.
