# Rủi ro social engineering trong khôi phục tài khoản

**Social engineering** (thao túng tâm lý, kỹ thuật xã hội) là việc tác động vào con người hoặc quy trình để khiến một người, bộ phận hỗ trợ hay hệ thống **cấp quyền, tiết lộ thông tin hoặc bỏ qua một bước xác thực** mà lẽ ra không được phép. Trong khôi phục tài khoản (*account recovery*), rủi ro thường nằm ở câu hỏi: **ai thực sự có quyền yêu cầu lấy lại tài khoản khi không còn dùng được mật khẩu, email, thiết bị hoặc MFA cũ?**

Ví dụ, kẻ tấn công có thể biết tên, email, số điện thoại hoặc vài thông tin giao dịch của chủ tài khoản. Họ liên hệ bộ phận hỗ trợ và nói rằng vừa bị mất điện thoại nên cần tắt MFA ngay. Nếu nhân viên coi những thông tin dễ thu thập đó là bằng chứng đủ mạnh, đối thủ có thể chiếm tài khoản **mà không cần bẻ khóa password hash**.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta học cách lưu và xác minh mật khẩu chống dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, dùng salt, chọn work factor cho Argon2id, bcrypt, scrypt, PBKDF2 và bảo vệ luồng đăng nhập. Bài thuộc chương **Khôi phục tài khoản**, tập trung vào mặt còn lại của an toàn credential: **quy trình khôi phục phải ít nhất đủ tin cậy để không làm vô hiệu các lớp bảo vệ ở đường đăng nhập bình thường**.

> Password KDF có thể làm việc dò đoán mật khẩu rất đắt đỏ, nhưng không thể bảo vệ tài khoản nếu một cuộc trao đổi với nhân viên hỗ trợ đủ để xóa MFA và cấp quyền đặt mật khẩu mới cho sai người.

## 1. Khôi phục tài khoản là một đường cấp quyền đặc biệt

Người dùng có thể cần khôi phục vì quên mật khẩu, mất thiết bị MFA, mất quyền truy cập email, thay số điện thoại hoặc nghi ngờ tài khoản đã bị chiếm. Đó đều là tình huống hợp lệ, nhưng chúng cũng tạo cơ hội cho đối thủ **giả làm chủ tài khoản**.

| Đường đi | Người dùng thông thường chứng minh điều gì? | Rủi ro khi bỏ qua bước xác thực |
|---|---|---|
| Đăng nhập bằng mật khẩu | Biết mật khẩu phù hợp hash đã lưu; qua MFA nếu yêu cầu | Mật khẩu bị đoán, lộ hoặc dùng lại |
| Đặt lại mật khẩu qua email | Kiểm soát kênh nhận token reset và thỏa điều kiện chính sách | Email bị chiếm hoặc liên kết bị lộ |
| Khôi phục thiết bị MFA | Chứng minh quyền sở hữu tài khoản theo phương pháp khôi phục đã đăng ký | Kẻ gian xin bỏ một yếu tố bảo vệ |
| Khôi phục qua nhân viên hỗ trợ | Cung cấp bằng chứng đủ tin cậy qua một quy trình được phê duyệt | Nhân viên bị thuyết phục dùng quyền đặc biệt |
| Thay email hoặc số điện thoại khôi phục | Chứng minh quyền thay kênh đang có quyền đặt lại tài khoản | Đối thủ chuyển quyền khôi phục sang kênh của họ |

**Khôi phục không phải đăng nhập đơn giản hơn.** Đây là cơ chế phục hồi quyền khi một yếu tố thường dùng không còn sẵn có. Nếu chính sách khôi phục chỉ yêu cầu những thông tin công khai hoặc dễ mua được, mức an toàn của hệ thống có thể tụt xuống thấp hơn mức an toàn của luồng đăng nhập.

### Phân biệt ba loại bằng chứng

- **Thông tin nhận dạng:** tên, ngày sinh, email, số điện thoại, địa chỉ hoặc mã đơn hàng. Chúng giúp tìm đúng hồ sơ, nhưng bản thân chúng thường **không chứng minh** người yêu cầu là chủ tài khoản.
- **Bằng chứng kiểm soát một yếu tố:** khả năng dùng passkey đã đăng ký, mã khôi phục dự phòng, thiết bị tin cậy, token gửi tới kênh đang được xác minh. Độ mạnh phụ thuộc cách đăng ký và bảo vệ yếu tố đó.
- **Bằng chứng thẩm định danh tính:** quy trình kiểm tra theo chính sách và mức rủi ro, có thể cần thêm kiểm soát chống giả mạo và phê duyệt độc lập. Giấy tờ tùy thân hay hình ảnh **không tự động** là bằng chứng không thể làm giả.

Không nên gộp các loại trên thành một “điểm tin cậy” chỉ vì người yêu cầu biết nhiều chi tiết. Những chi tiết đều có thể đến từ **cùng một nguồn dữ liệu đã bị lộ**, nên không nhất thiết tạo thành nhiều yếu tố độc lập.

## 2. Mô hình đe dọa: ai có thể tác động vào recovery?

Hệ thống cần xét cả kẻ tấn công bên ngoài, người trong tổ chức lạm dụng đặc quyền và những sai lầm vô ý trong quá trình hỗ trợ.

| Tác nhân / nguồn rủi ro | Khả năng có thể có | Mục tiêu cần ngăn |
|---|---|---|
| Người ngoài biết thông tin công khai về nạn nhân | Tên, email, mạng xã hội, số điện thoại, lịch sử công khai | Giả danh để xin đổi kênh khôi phục |
| Đối thủ có dữ liệu từ một vụ rò rỉ khác | Thông tin cá nhân, địa chỉ, đơn hàng cũ, câu hỏi bảo mật | Dùng dữ liệu cũ làm “bằng chứng” |
| Đối thủ đã truy cập email của nạn nhân | Đọc link reset, nhận thông báo và có thể xóa email cảnh báo | Đặt lại mật khẩu hoặc thay phương thức đăng nhập |
| Đối thủ chiếm quyền số điện thoại | Có thể nhận SMS hoặc cuộc gọi trong thời gian chiếm quyền | Vượt bước khôi phục dựa riêng trên SMS |
| Nhân viên hỗ trợ bị thao túng | Có quyền xem tài khoản, tạo case hoặc đề xuất hành động nhạy cảm | Bỏ kiểm tra và thực hiện override |
| Người trong tổ chức lạm dụng quyền | Sử dụng credential hoặc tính năng support hợp lệ | Chiếm tài khoản, sửa audit hoặc che dấu thay đổi |
| Bot/tác nhân tự động | Gửi hàng loạt yêu cầu reset và ticket | Liệt kê tài khoản, làm tê liệt support, quấy rối người dùng |

**Không cần mô tả chi tiết kịch bản lừa đảo để phòng thủ.** Chỉ cần xác định **điểm quyết định quyền**, ai có thể ảnh hưởng quyết định đó, bằng chứng được chấp nhận, và điều kiện nào phải khiến quy trình dừng lại hoặc chuyển cấp.

## 3. Những hình thức social engineering thường ảnh hưởng đến recovery

### 3.1. Giả mạo nhân viên hoặc giả mạo chủ tài khoản

Người yêu cầu có thể tự xưng là chủ tài khoản, quản trị viên, đồng nghiệp hoặc nhân viên bảo mật. Họ đưa ra tên chức vụ, số ticket, thông tin công ty hoặc lý do cấp bách. **Danh xưng và sự tự tin không phải yếu tố xác thực**.

Đối với nhân viên hỗ trợ, email gửi đến hoặc thông tin hiển thị trên điện thoại chỉ là **dữ liệu từ kênh giao tiếp**. Chúng không tự chứng minh người đó có quyền yêu cầu tắt MFA, đổi email khôi phục hoặc chuyển quyền quản trị.

**Phòng thủ:** xác minh qua kênh được đăng ký trước đó và có tính độc lập với kênh đang yêu cầu, hoặc chuyển vào quy trình recovery có kiểm soát. Không gọi lại số điện thoại mới do người yêu cầu vừa cung cấp rồi xem đó là xác minh độc lập.

### 3.2. Tạo cảm giác cấp bách, sợ hãi hoặc áp lực quyền lực

Người yêu cầu có thể kể rằng “đang có sự cố sản xuất”, “sắp mất một hợp đồng” hoặc “lãnh đạo cần xử lý ngay”. Mục đích là khiến nhân viên bỏ qua bước kiểm tra theo chính sách.

**Phòng thủ:** trường hợp khẩn cấp có thể được **ưu tiên tiếp nhận và đánh giá nhanh**, nhưng **không tự động được giảm mức xác thực**. Với tài khoản đặc quyền, sự cấp bách thường là lý do tăng giám sát hoặc phê duyệt độc lập, không phải miễn kiểm soát.

### 3.3. Dùng thông tin cá nhân bị lộ làm câu trả lời bảo mật

Câu hỏi như “tên thú cưng”, “trường học đầu tiên”, “ngày sinh” hoặc “địa chỉ cũ” có thể được tìm trên mạng, từ người quen hoặc từ các vụ rò rỉ dữ liệu. Các câu trả lời dễ đoán cũng có thể được ghi nhớ hoặc chia sẻ.

**Phòng thủ:** không dùng **security questions/KBA** (*knowledge-based authentication*) dựa trên dữ liệu cá nhân làm yếu tố duy nhất cho recovery có quyền cao. Nếu hệ thống cũ đang dùng, phải đánh giá và lên lộ trình thay thế bằng yếu tố có chứng cứ kiểm soát mạnh hơn.

### 3.4. Lợi dụng mất SIM hoặc đổi số điện thoại

Số điện thoại là tài sản cần quản lý và có thể bị chuyển quyền kiểm soát. SMS hữu ích cho một số luồng thông báo/xác minh nhưng có rủi ro trước việc mất SIM, chuyển số hoặc can thiệp của nhà mạng.

**Phòng thủ:** không xem việc nhận một SMS vào **số mới khai báo trong cùng ticket** là bằng chứng đủ để thay toàn bộ yếu tố khôi phục. Với rủi ro cao, cần phương án mạnh hơn SMS đơn lẻ, kiểm tra thay đổi kênh gần đây và cảnh báo tới kênh cũ khi phù hợp.

### 3.5. Chiếm email rồi yêu cầu thay phương thức đăng nhập

Nếu email là yếu tố duy nhất để đặt lại mật khẩu và hủy MFA, đối thủ chiếm email có thể vượt qua mọi lớp khác. Token reset có TTL ngắn không đủ khi đối thủ vẫn kiểm soát mailbox và có thể xin token mới.

**Phòng thủ:** phân tách **đặt lại mật khẩu** với **hủy yếu tố MFA hoặc chuyển kênh khôi phục**. Những hành động thứ hai có thể yêu cầu bằng chứng bổ sung, thông báo tới kênh cũ, trì hoãn có kiểm soát hoặc review độc lập theo độ nhạy tài khoản.

### 3.6. Tài liệu và âm thanh/hình ảnh giả mạo

Giấy tờ, ảnh chụp hoặc giọng nói trong cuộc gọi không mặc nhiên chứng minh quyền sở hữu tài khoản. Ảnh có thể bị chỉnh sửa, giấy tờ có thể bị đánh cắp và giọng nói có thể bị giả mạo bằng công nghệ tổng hợp.

**Phòng thủ:** nếu chính sách thật sự cần thẩm định danh tính, phải có quy trình đáng tin cậy, quyền riêng tư và khả năng kiểm tra độc lập tương ứng. Không thu thập giấy tờ tùy thân theo mặc định chỉ để thay cho thiết kế recovery tốt; càng lưu nhiều dữ liệu nhạy cảm càng tăng trách nhiệm bảo vệ.

## 4. Vì sao hash mạnh không ngăn được một recovery yếu?

Giả sử hệ thống lưu mật khẩu bằng Argon2id với salt ngẫu nhiên riêng và chi phí CPU/RAM được benchmark. Đối thủ lấy được bảng hash phải tốn tài nguyên để thử mật khẩu ngoại tuyến.

Nhưng nếu bộ phận hỗ trợ có tính năng:

~~~text
helpdesk_override(account_id):
    disable_all_mfa()
    set_recovery_email(requested_email)
    issue_password_reset_link()
~~~

và không có bước phê duyệt/kiểm tra danh tính tương ứng, thì kẻ tấn công chỉ cần thao túng **quy trình quyền truy cập**. Password KDF vẫn hoạt động đúng, nhưng không được dùng để xác minh người nhận quyền reset.

| Lớp bảo vệ | Chống được điều gì? | Không chống được điều gì? |
|---|---|---|
| **Salt riêng** | Giảm lợi ích tái sử dụng phép hash giữa bản ghi | Nhân viên cấp quyền recovery sai người |
| **Argon2id/bcrypt/scrypt/PBKDF2 có cost phù hợp** | Làm mỗi lần thử mật khẩu ngoại tuyến tốn chi phí | Bỏ qua xác thực qua hỗ trợ khách hàng |
| **MFA** | Tăng độ khó khi đăng nhập bằng mật khẩu bị lộ | Quy trình hỗ trợ tự hủy MFA thiếu bằng chứng |
| **Token reset đủ entropy, TTL, single-use** | Chống đoán token và hạn chế cửa sổ dùng lại | Kênh nhận token đã bị chiếm hoặc support cấp token sai người |
| **Quy trình recovery có assurance tương xứng** | Giảm nguy cơ chuyển quyền khi thiếu yếu tố đăng nhập | Không sửa được mọi rủi ro dữ liệu lộ hoặc gian lận ngoài hệ thống |

**Kết luận thiết kế:** bảo vệ password hash, đăng nhập, recovery và quyền của nhân viên hỗ trợ phải được xem như **một chuỗi bảo vệ liên tục**. Mắt xích yếu nhất có thể là bước “mất điện thoại” hoặc “đổi email” chứ không phải hàm băm.

## 5. Đánh giá độ tin cậy của bằng chứng

Không phải bằng chứng nào cũng có cùng giá trị. Một bảng phân loại **minh họa**:

| Tín hiệu/bằng chứng | Điều nó thực sự chứng minh | Có nên đủ để hủy MFA? |
|---|---|---|
| Biết tên, email, địa chỉ, ngày sinh | Có thể biết thông tin về tài khoản | **Không** |
| Gọi từ số điện thoại hiển thị giống hồ sơ | Cuộc gọi đang hiển thị số đó, phụ thuộc hạ tầng điện thoại | **Không**, nếu chỉ dựa vào caller ID |
| Trả lời câu hỏi bảo mật dựa trên thông tin cá nhân | Biết một câu trả lời có thể đã lộ | **Không** nếu là yếu tố duy nhất |
| Kiểm soát email đã xác minh trước đó | Có thể nhận nội dung trên kênh email đó lúc này | Phụ thuộc rủi ro; có thể chưa đủ cho hủy MFA |
| Mã khôi phục dự phòng đã cấp và lưu an toàn | Sở hữu một bí mật phục hồi được phát hành trước | Có thể là đường phục hồi chính thức nếu giới hạn và single-use |
| Passkey/khóa bảo mật đã đăng ký | Có khả năng sử dụng một authenticator gắn với tài khoản | Mạnh hơn nhiều tín hiệu cá nhân, nhưng vẫn cần kiểm tra trạng thái |
| Quy trình thẩm định danh tính được phê duyệt | Bằng chứng đã trải qua kiểm tra theo mức assurance quy định | Còn phụ thuộc mô hình tài khoản, quyền và chính sách |

Không nên cộng “biết email + biết ngày sinh + biết địa chỉ” thành **ba yếu tố độc lập**. Ba thông tin có thể cùng xuất phát từ một vụ rò rỉ dữ liệu. Ngược lại, **phương pháp khôi phục được đăng ký từ trước** và lưu riêng với MFA thường tạo cơ sở tin cậy tốt hơn một yếu tố vừa được người yêu cầu đưa ra.

### Nguồn bằng chứng phải được phân định rõ

- **Dữ liệu có từ trước sự cố:** kênh khôi phục, thiết bị, recovery code đã đăng ký và chưa thu hồi.
- **Dữ liệu do người yêu cầu cung cấp trong ticket:** email mới, số điện thoại mới, ảnh, câu chuyện mất thiết bị; xem là **lời khai cần kiểm chứng**, không dùng để tự chứng minh chính nó.
- **Tín hiệu độc lập từ hệ thống:** sự kiện bảo mật, lịch sử đăng ký yếu tố, phiên hợp lệ, thay đổi gần đây, cảnh báo rủi ro.

Đối với tài khoản có quyền quản trị hoặc tài sản giá trị cao, chính sách nên định nghĩa rõ **những chứng cứ tối thiểu** và **những tổ hợp không bao giờ đủ** để override.

## 6. Một quy trình khôi phục an toàn theo mức rủi ro

Mỗi sản phẩm có yêu cầu khác nhau, nhưng một cấu trúc phòng thủ có thể như sau:

~~~mermaid
flowchart TD
    A["Yêu cầu khôi phục tài khoản"] --> B["Rate limit, kiểm tra dữ liệu và phát hiện lạm dụng"]
    B --> C["Tạo case có phạm vi, thời hạn và audit"]
    C --> D{"Còn yếu tố khôi phục đã đăng ký?"}
    D -->|Có| E["Xác minh bằng recovery code / passkey / kênh hợp lệ"]
    D -->|Không| F["Chuyển quy trình thẩm định tăng cường"]
    E --> G{"Bằng chứng đủ theo policy?"}
    F --> H["Thu thập chứng cứ tối thiểu và kiểm tra độc lập"]
    H --> I{"Tài khoản quyền cao hoặc nhiều tín hiệu rủi ro?"}
    I -->|Có| J["Phê duyệt độc lập / thời gian chờ / review"]
    I -->|Không| G
    J --> G
    G -->|Không| K["Từ chối hoặc chuyển hỗ trợ theo chính sách"]
    G -->|Có| L["Cấp quyền recovery phạm vi hẹp, TTL và single-use"]
    L --> M["Người dùng đặt mật khẩu mới / đăng ký lại yếu tố theo policy"]
    M --> N["Commit nhất quán, thu hồi phiên/token phù hợp"]
    N --> O["Thông báo tới kênh liên quan và ghi audit"]
~~~

Sơ đồ là kiến trúc tham khảo. Không phải mọi tài khoản đều phải có bước kiểm tra giấy tờ hoặc hai người phê duyệt; những biện pháp này nên dành cho **hành động/rủi ro tương ứng**. Ngược lại, tài khoản đặc quyền không nên có đường “hỗ trợ nhanh” tự động tắt MFA chỉ vì một cuộc gọi cấp bách.

### Các nguyên tắc xuyên suốt

1. **Bắt đầu từ phương thức recovery đã đăng ký từ trước** khi cần có cơ chế dự phòng.
2. **Không cho người yêu cầu tự tạo bằng chứng xác thực của mình**, ví dụ nhập email mới rồi yêu cầu gửi mã tới chính email đó để chứng minh quyền sở hữu tài khoản cũ.
3. **Tách quyền:** token đặt lại mật khẩu không tự cho quyền thay email, tắt MFA hoặc truy cập dữ liệu.
4. **Có thời hạn và số lần sử dụng:** mọi quyền khôi phục tạm thời cần scope, TTL, single-use hoặc điều kiện thu hồi rõ ràng.
5. **Trì hoãn/kiểm tra bổ sung khi rủi ro cao:** đặc biệt khi yếu tố, email và mật khẩu cùng bị yêu cầu đổi trong một lượt.
6. **Thông báo trên kênh đã có từ trước** khi khả thi và an toàn, để chủ tài khoản nhận biết và có đường phản đối.
7. **Đảm bảo tính sẵn sàng:** chính sách chặt quá mức có thể khóa luôn người dùng thật, nên phải có một đường escalations được kiểm soát.

## 7. Khi người dùng mất cả mật khẩu, email và MFA

Đây là trường hợp **khó nhất về assurance**. Nếu không còn bằng chứng có thể xác minh và mọi kênh cũ đều mất, hệ thống không thể chắc chắn chỉ nhờ lời kể rằng người yêu cầu chính là chủ tài khoản.

Các lựa chọn có thể bao gồm:

- Dùng recovery code dự phòng do chủ tài khoản được hướng dẫn lưu an toàn trước đó.
- Xác minh bằng thiết bị/passkey khác hoặc một phương thức khôi phục đã đăng ký từ trước.
- Thẩm định danh tính tăng cường qua quy trình được phê duyệt, có đánh giá rủi ro và phê duyệt độc lập khi cần.
- Áp dụng thời gian chờ có kiểm soát cho hành động quyền cao, kèm cảnh báo tới kênh cũ.
- Không cấp lại quyền nếu không thể đạt **ngưỡng bằng chứng tối thiểu**; hướng dẫn đường khiếu nại hoặc các cách xử lý dữ liệu/quyền lợi theo chính sách.

**Không có một cơ chế khôi phục an toàn tuyệt đối khi tất cả bằng chứng đều biến mất.** Một hệ thống phải công khai nội bộ sự đánh đổi giữa khả năng phục hồi và nguy cơ chiếm quyền, thay vì tạo một “đường cửa sau” bí mật cho nhân viên hỗ trợ.

## 8. Kịch bản nhạy cảm: đổi email hoặc vô hiệu MFA

Hai thao tác dưới đây thường nguy hiểm hơn việc chỉ gửi lại link reset:

### Thay email khôi phục

Thay email thường chuyển **khả năng nhận token reset trong tương lai**. Nếu cho đổi email chỉ bằng cách chứng minh quyền nhận thư ở **email mới**, đối thủ đã có kênh của họ có thể chiếm quyền mà không cần kiểm soát email cũ.

Biện pháp có thể:

- Xác thực lại bằng yếu tố đang được đăng ký hoặc bằng quy trình recovery đủ tin cậy.
- Thông báo tới email/kênh cũ, trừ khi điều đó tạo rủi ro cần chính sách riêng.
- Gắn một thời gian chờ hoặc giới hạn hành động nhạy cảm sau đổi kênh tùy mức rủi ro.
- Ngăn đổi email và tự hủy mọi MFA trong cùng bước có mức kiểm soát thấp.
- Ghi ai phê duyệt, phương thức chứng minh và phiên bản chính sách, không lưu thừa bằng chứng nhạy cảm.

### Vô hiệu hoặc tái đăng ký MFA

Hủy MFA không phải thao tác “hỗ trợ kỹ thuật nhỏ”. Nó làm giảm mức bảo vệ các lần đăng nhập tiếp theo. Với tài khoản có yêu cầu MFA mạnh, recovery MFA nên yêu cầu **bằng chứng tương đương theo chính sách**, như recovery code đã phát từ trước hoặc quy trình thẩm định riêng.

Khi phải tái đăng ký:

- Vô hiệu phương thức cũ **theo quyết định rõ ràng**, không âm thầm.
- Chỉ cho enrollment yếu tố mới qua một **phiên recovery có phạm vi hẹp, thời hạn ngắn**.
- Gửi thông báo thay đổi tới kênh tin cậy cũ nếu còn khả năng.
- Hạn chế cấp quyền nhạy cảm ngay sau thay đổi nếu rủi ro phù hợp.
- Đánh giá thu hồi phiên/token cũ, nhất là khi nghi ngờ bị chiếm quyền.

## 9. Thiết kế quy trình hỗ trợ: nhân viên không trở thành yếu tố xác thực

Một lỗi tổ chức phổ biến là nhân viên có quyền override nhưng không có hướng dẫn hay cơ chế kỹ thuật bắt buộc. Khi đó toàn bộ bảo mật phụ thuộc vào việc nhân viên có đủ tỉnh táo trong cuộc gọi.

### Phân quyền tối thiểu

| Vai trò | Nên được phép | Không nên được phép |
|---|---|---|
| Support cấp đầu | Tạo case, kiểm tra trạng thái chung, hướng dẫn recovery chuẩn | Xem plaintext password, đọc recovery token, tắt MFA tùy ý |
| Người thẩm định recovery | Xem chứng cứ **tối thiểu cần thiết**, ghi quyết định trong workflow | Bỏ qua điều kiện bắt buộc hoặc tự sửa audit |
| Người phê duyệt độc lập | Duyệt hành động quyền cao theo chính sách | Tự tạo rồi tự duyệt case mà không có ràng buộc |
| Dịch vụ cấp token | Tạo quyền recovery scope hẹp sau khi policy đã đạt | Tạo token từ một lệnh client không được ủy quyền |
| Bộ phận an toàn thông tin | Rà soát bất thường, sự cố, kiểm tra điều khiển và audit | Dùng quyền khẩn cấp như đường thao tác thường nhật |

**Dual control** hoặc quy tắc hai người phê duyệt có ích cho thao tác rủi ro cao, nhưng không phải lá bùa: nếu hai người chỉ tin cùng một dữ liệu giả, chất lượng bằng chứng vẫn không tăng. Cần tách **người thực hiện, người duyệt và nguồn kiểm tra**, cùng với audit chống sửa trái phép.

### Checklist xử lý ticket cho nhân viên

1. Kiểm tra yêu cầu đang đòi **hành động nào**: reset password, đổi email, gỡ MFA, phục hồi admin hay xuất dữ liệu.
2. Trao đổi bằng ngôn ngữ bình tĩnh; không cho áp lực cấp bách thay thế chính sách.
3. Không yêu cầu người dùng tiết lộ mật khẩu hiện tại, OTP/MFA, recovery code hoặc token reset **qua chat/email/điện thoại với nhân viên**. Những bí mật này phải được nhập trên kênh xác minh chuyên dụng khi thích hợp.
4. Không tin caller ID, tên người gửi, ảnh chụp hoặc chi tiết tài khoản dễ tra cứu là bằng chứng độc lập.
5. Đối chiếu phương thức hồi phục đã đăng ký từ trước; nếu không đủ, chuyển quy trình tăng cường.
6. Không tự gửi link reset tới một địa chỉ mới chỉ vì người yêu cầu cung cấp địa chỉ đó.
7. Ghi kết quả kiểm tra, phiên bản policy và người phê duyệt; **không sao chép giấy tờ/mật khẩu vào ghi chú tùy tiện**.
8. Dừng/chuyển cấp nếu có dấu hiệu yêu cầu liên tục đổi nhiều yếu tố hoặc thông tin mâu thuẫn.

Phải có cơ chế kỹ thuật bảo đảm nhân viên cấp đầu **không thể** vô hiệu MFA chỉ bằng một nút không kiểm soát. Đào tạo chống phishing hữu ích nhưng không thay thế quyền tối thiểu và workflow bắt buộc.

## 10. Recovery token: scope, entropy, TTL và single-use

Khi người yêu cầu đã qua chính sách phù hợp, hệ thống có thể cấp một **recovery token** hoặc **phiên khôi phục tạm**. Đó là một **quyền truy cập giới hạn**, không phải mật khẩu mới hay phiên đăng nhập đầy đủ.

Thuộc tính tối thiểu:

| Thuộc tính | Ví dụ mô tả | Vì sao cần |
|---|---|---|
| `purpose` | `password-reset`, `mfa-reenroll` | Chặn dùng token sai mục đích |
| `account_id` | Định danh chủ tài khoản | Không áp dụng token của account A cho B |
| `issued_at` và `expires_at` | Thời hạn do server cấp | Token không có hiệu lực vô hạn |
| `consumed_at` / `revoked_at` | Trạng thái dùng/thu hồi | Chống replay và hủy khi phát hiện rủi ro |
| `assurance_level` / `policy_version` | Mức bằng chứng đã đạt theo chính sách | Không cho một đường yếu tự cấp quyền cao |
| `case_id` và người phê duyệt khi cần | Tham chiếu audit có kiểm soát | Điều tra và chứng minh quy trình |
| `token_digest` | Digest/HMAC của token ngẫu nhiên | Không cần lưu raw token trong database |

Với link ngẫu nhiên, sinh token đủ entropy từ **CSPRNG**, ví dụ 32 byte được mã hóa URL-safe. Không dùng số điện thoại, thời gian hoặc mã tài khoản làm token. Nếu dùng OTP ngắn, phải có giới hạn số lần thử nghiêm ngặt theo luồng/tài khoản/nguồn.

**Lưu ý về hash:** có thể lưu digest/HMAC của token ngẫu nhiên entropy cao, ví dụ SHA-256(rawToken), vì nó khác với mật khẩu do người dùng chọn. Không dùng `SHA256(password)` làm password hash: mật khẩu con người dễ đoán, cần password KDF chậm với salt. Token cần được truyền qua TLS, tránh rò qua URL log, analytics, referrer, browser history và email chuyển tiếp.

### Quy tắc không được bỏ

- GET mở trang recovery không được tự động thực hiện thay credential; email scanner có thể mở link trước người dùng.
- Kiểm tra TTL và trạng thái chưa dùng **khi thực hiện thay đổi**, không chỉ lúc render form.
- Consume token và thay credential **trong cùng transaction nguyên tử** khi mô hình dữ liệu cho phép.
- Không để hai request đồng thời cùng dùng một token để đặt hai mật khẩu.
- Sau một lần recovery thành công, vô hiệu các thử thách cũ theo chính sách.
- Nếu thay đổi yếu tố recovery cao hơn phạm vi token, yêu cầu thẩm định bổ sung; không mở rộng quyền token sau khi phát hành.

## 11. Vòng đời mật khẩu sau recovery

Khi quyền recovery đã được chấp nhận và người dùng đặt một mật khẩu mới:

1. Kiểm tra chính sách mật khẩu mới, độ dài, byte/Unicode và mật khẩu đã lộ.
2. Dùng **Argon2id** nếu là lựa chọn được tổ chức phê duyệt, hoặc bcrypt, scrypt, PBKDF2-HMAC trong các môi trường phù hợp.
3. Sinh **salt ngẫu nhiên mới** cho mỗi lần tạo hash; không dùng lại salt của hash cũ.
4. Áp dụng **work factor hiện hành đã benchmark**, không hạ cost dưới tải khôi phục cao.
5. Lưu hash cùng thuật toán, phiên bản, cost và salt; không lưu plaintext hoặc bản mã khôi phục được.
6. Tăng phiên bản credential và điều chỉnh phiên/refresh token theo chính sách, đặc biệt khi nghi ngờ chiếm quyền.
7. Ghi audit, thông báo thay đổi và thu hồi recovery token còn mở.

Ví dụ:

~~~text
Trước recovery:
  stored = bcrypt(cost=10, salt=S_old, password=P_old)

Sau recovery thành công:
  stored = Argon2id(m,t,p, salt=S_new, password=P_new)

S_new được sinh CSPRNG mới; thuật toán và cost
lấy từ policy được phê duyệt, không lấy từ client.
~~~

Không có thao tác `decrypt(oldHash)`. Người dùng không cần biết mật khẩu cũ nếu đã qua một quy trình recovery đủ tin cậy để đặt **mật khẩu mới**. **Đừng băm lại hash cũ như một mật khẩu** rồi gọi đó là nâng cấp chuẩn: nếu bản sao hash cũ đã bị lộ, đối thủ vẫn có thể thử đoán trên dữ liệu lịch sử.

### Giới hạn giữa recovery và hoàn tất đăng nhập

Ngay sau đổi mật khẩu, không nhất thiết cấp phiên đăng nhập đã vượt MFA. Tùy mô hình rủi ro, có thể yêu cầu bước MFA mới, kiểm tra thiết bị hoặc đăng nhập lại, nhất là khi account vừa trải qua thao tác reset yếu tố thứ hai. **Quyền đặt mật khẩu mới không mặc nhiên là quyền đọc dữ liệu hay thực hiện giao dịch.**

## 12. Ví dụ quy trình và mã giả

### Luồng nghiệp vụ

~~~mermaid
sequenceDiagram
    actor U as Người yêu cầu
    participant S as Dịch vụ recovery
    participant H as Bộ phận thẩm định
    participant DB as Credential/recovery store
    participant K as Password KDF
    participant N as Hệ thống thông báo

    U->>S: Yêu cầu khôi phục
    S->>S: Rate limit, kiểm tra đầu vào và risk signals
    S->>DB: Tạo case phạm vi hẹp
    alt Có phương thức phục hồi đã đăng ký
        S->>U: Yêu cầu chứng minh bằng phương thức hợp lệ
        U->>S: Hoàn tất thử thách trên kênh chuyên dụng
    else Không còn phương thức
        S->>H: Chuyển thẩm định theo mức rủi ro
        H-->>S: Kết quả và phê duyệt có audit
    end
    S->>S: Kiểm tra bằng chứng/policy đủ mức
    S->>DB: Phát hành token scope hẹp, TTL, one-time
    S-->>U: Quy trình đặt credential mới
    U->>S: Gửi token và mật khẩu mới qua TLS
    S->>K: Hash mật khẩu mới, salt mới, cost hiện hành
    K-->>S: Hash tự mô tả
    S->>DB: Transaction: kiểm tra token, consume, cập nhật credential
    DB-->>S: Commit hoặc từ chối
    S->>N: Thông báo và sự kiện bảo mật theo policy
    S-->>U: Kết quả an toàn, không tự cấp vượt quyền
~~~

### Mã giả ra quyết định recovery

~~~text
function requestRecovery(identifier, context):
    enforceRequestLimitsAndBotControls(context)
    account = lookupAccountSafely(identifier)
    # Phản hồi công khai không tiết lộ account có tồn tại hay không.
    if account exists:
        case = createScopedRecoveryCase(account)
        offerPreRegisteredRecoveryMethod(case)
    return neutralRecoveryRequestResponse()

function authorizeRecovery(caseId, evidence, context):
    enforceAttemptAndWorkflowLimits(caseId, context)
    case = loadCaseWithVersion(caseId)
    requireCaseOpenAndNotExpired(case)
    policy = getApprovedRecoveryPolicy(case.targetAction, case.riskTier)
    result = evaluateIndependentEvidenceUnderPolicy(evidence, case, policy)

    if not result.meetsRequiredAssurance:
        auditDeniedOrEscalatedDecision(case, result.safeReason)
        return denyOrEscalateWithoutGrantingRights()

    if policy.requiresIndependentApproval:
        requireRecordedApprovalFromSeparateAuthorizedReviewer(case)

    return issueRandomSingleUseScopedRecoveryToken(
        case.accountId,
        purpose = case.targetAction,
        assurance = result.assurance,
        expiresAt = approvedServerTimePlusTtl()
    )

function completePasswordRecovery(rawToken, newPassword, context):
    enforceRateLimitAndRequestSize(context)
    challenge = lookupChallengeByTokenDigest(rawToken)
    requireValidPurposeAndInitialExpiry(challenge)
    validateNewPasswordPolicy(newPassword)

    withBoundedPasswordKdfPermit():
        replacementHash = approvedHasher.hash(
            newPassword,
            currentHashPolicy
        )  # Salt ngẫu nhiên mới.

    begin short transaction
        requireChallengeStillUnusedUnrevokedAndUnexpired(challenge)
        requireRecoveryApprovalStillValid(challenge)
        atomicallyConsumeChallenge(challenge)
        updateCredentialAndIncrementVersion(
            challenge.accountId, replacementHash
        )
        revokeOtherOutstandingRecoveryChallenges(challenge.accountId)
        recordSecurityOutboxEvent(challenge.accountId, "password-recovered")
    commit

    enforceSessionAndMfaReenrollmentPolicy(challenge.accountId)
    return safeRecoveryCompletionResponse()
~~~

**Mã giả là khung tư duy, không phải endpoint production.** Phải kiểm tra **lại** TTL, quyền và trạng thái case tại transaction cuối, vì chúng có thể thay đổi trong lúc KDF đang chạy. Phải đảm bảo token chỉ được consume **nếu** credential update commit thành công. Nếu cập nhật DB lỗi, rollback cả hai; nếu một request khác đã đổi mật khẩu, xử lý conflict an toàn thay vì ghi đè.

## 13. Quản lý phiên, cảnh báo và quyền sau recovery

Đối thủ có thể đã có một phiên hợp lệ hoặc refresh token ngay cả khi chủ tài khoản đổi mật khẩu. Vì vậy, cập nhật password hash chỉ là **một phần** phản ứng phục hồi.

| Hành động sau recovery | Lý do | Điểm cần thiết kế |
|---|---|---|
| Thu hồi phiên hoặc refresh token | Không để phiên bị chiếm giữ tiếp tục hoạt động | Session store, revocation epoch và thời điểm hiệu lực |
| Thông báo tới kênh cũ hoặc kênh đáng tin | Chủ tài khoản có cơ hội phát hiện thay đổi | Không tiết lộ token/mật khẩu; hỗ trợ phản đối |
| Giới hạn hành động nhạy cảm tạm thời | Giảm rủi ro ngay sau thay đổi MFA/email | Thời gian chờ dựa rủi ro, tránh khóa oan vô thời hạn |
| Kiểm tra yếu tố MFA đã đăng ký | Không âm thầm giữ yếu tố có thể bị đối thủ kiểm soát | Quy trình tái đăng ký có scope và audit |
| Ghi nhận sự kiện và phê duyệt | Phục vụ điều tra, phát hiện chuỗi case bất thường | Giới hạn dữ liệu nhạy cảm và phân quyền |
| Theo dõi bất thường đăng nhập sau recovery | Nhận diện chiếm quyền tiếp diễn | Tín hiệu vừa đủ, không giám sát quá mức |

Nếu dùng access token tự chứa, **tăng credential_version trong database không tự làm token cũ hết hiệu lực** nếu các dịch vụ chấp nhận token không bao giờ kiểm tra trạng thái mới. Cần thiết kế session validation, token TTL, revocation list/epoch hoặc cơ chế tương ứng.

Thông báo cần nói rõ **đã có yêu cầu hoặc thay đổi nào**, thời điểm và **cách báo cáo nếu không phải chính chủ**, nhưng không tiết lộ đủ bí mật để người nhận thực hiện thao tác mới ngoài ý muốn. Một email “khôi phục đã hoàn tất” đến kênh cũ có thể là bằng chứng quan trọng trong điều tra, dù kẻ gian đã đổi kênh khôi phục.

## 14. Account enumeration và quấy rối qua yêu cầu recovery

Một endpoint `/forgot-password` hoặc `/recover-account` có thể tạo hai kiểu rủi ro:

1. Trả lỗi khác nhau với account có thật và không tồn tại, giúp **liệt kê tài khoản**.
2. Cho gửi email/SMS hoặc tạo ticket vô hạn về cùng mục tiêu, giúp **quấy rối nạn nhân và làm quá tải support**.

Biện pháp phối hợp:

- Phản hồi trung tính về sự tồn tại của account, trong khi nội bộ lưu trạng thái đủ để điều tra.
- Rate limit theo nguồn, định danh mục tiêu, phiên recovery, dải mạng theo chính sách và công suất toàn dịch vụ.
- Cooldown resend và quota email/SMS, tránh để một kẻ gian khiến chủ tài khoản nhận quá nhiều thông báo.
- Tách bước tra cứu account khỏi quyết định cấp quyền; không trả về yếu tố recovery đã đăng ký cho người lạ.
- Nếu sử dụng challenge/bot detection, kiểm tra accessibility và false positive; không cho CAPTCHA thay bằng chứng quyền sở hữu tài khoản.
- Giới hạn thời hạn case và số lần mở lại, để một yêu cầu chưa xác minh không sống mãi và được dùng như quyền chờ.
- Đánh giá chênh lệch timing giữa account có/không có thật, nhưng không tạo vô số phép KDF đắt đỏ chỉ để “làm thời gian giống nhau”.

**Rate limiting bảo vệ recovery trực tuyến**, không ngăn đối thủ đã lấy bảng hash thử đoán ngoại tuyến. Trong chiều ngược lại, Argon2id mạnh không ngăn một bot tạo hàng nghìn ticket giả danh. Hai hướng phòng thủ bổ sung cho nhau.

## 15. Dữ liệu bằng chứng, quyền riêng tư và kiểm toán

Quy trình manual review có thể dẫn tới thu thập ảnh giấy tờ, video, dữ liệu định danh hoặc lịch sử giao dịch. Những dữ liệu này **có giá trị nhạy cảm** và bản thân chúng có thể bị lộ, bị dùng lại để social engineering ở nơi khác.

Một chính sách quản trị dữ liệu nên xác định:

- **Tối thiểu hóa:** chỉ yêu cầu bằng chứng cần thiết cho mức rủi ro; ưu tiên phương thức đã đăng ký trước khi thu dữ liệu mới.
- **Tách quyền truy cập:** nhân viên support không mặc nhiên xem mọi giấy tờ, recovery code, hash hoặc mật khẩu.
- **Thời hạn lưu:** quy định khi nào xóa bằng chứng thô và giữ metadata audit cần thiết; không giữ bản sao vô hạn.
- **Mục đích sử dụng:** không dùng dữ liệu recovery cho marketing, huấn luyện hoặc mục đích thứ cấp không phù hợp chính sách.
- **Mã hóa/phân quyền:** bảo vệ đường truyền, lưu trữ và backup của dữ liệu nhận dạng khi bắt buộc phải thu.
- **Bất biến tương đối của audit:** log hành động nhạy cảm có cơ chế hạn chế sửa/xóa trái phép; nhân viên thực hiện không nên tự xóa dấu vết.
- **Quyền truy cập hợp lệ:** có quy trình hỗ trợ người dùng khi bằng chứng bị sai, từ chối hoặc có tranh chấp.

**Không thu mật khẩu, OTP, recovery code hoặc token reset qua chat với nhân viên** chỉ để “xác thực tiện hơn”. Với giá trị bí mật cần nhập, cung cấp luồng xác minh được bảo vệ và có giới hạn, tránh lưu bí mật trong ticket/ảnh chụp màn hình.

## 16. Metrics và dấu hiệu cần giám sát

| Chỉ số/tín hiệu | Vì sao hữu ích | Cảnh báo cách diễn giải |
|---|---|---|
| Số yêu cầu recovery theo ngày và theo nguồn | Phát hiện chiến dịch tự động và thay đổi hành vi | Đột biến cũng có thể do sự cố đăng nhập hợp lệ |
| Tỷ lệ case bị từ chối/chuyển cấp | Quan sát mức rủi ro và gánh nặng support | Tỷ lệ cao không tự chứng minh nhân viên làm đúng |
| Tỷ lệ mất cả mật khẩu và MFA | Đo nhu cầu quy trình thẩm định tăng cường | Tránh buộc người dùng gửi giấy tờ không cần thiết |
| Số lần hủy MFA/đổi email do support | Theo dõi những thao tác đặc quyền | Nên có audit riêng cho từng người thực hiện/phê duyệt |
| Thời gian từ mở case tới cấp quyền | Phát hiện đường override quá nhanh hoặc ách tắc | Không đặt KPI tốc độ làm tăng áp lực bỏ kiểm tra |
| Nhiều ticket nhắm cùng account | Có thể là hành vi quấy rối hoặc tranh chấp quyền | Cần xác minh trước khi kết luận |
| Số recovery bị phản đối sau thông báo | Tín hiệu quy trình cấp quyền nhầm | Không bỏ qua phản hồi vì “đã có giấy tờ” |
| Login bất thường sau khi đổi credential | Có thể phát hiện tài khoản vừa bị chiếm | Kết hợp tín hiệu hợp pháp, giữ riêng tư |
| Lỗi TTL, replay và token đã consume | Đánh giá độ đúng của kiểm soát token | Không log raw token |
| Số lần vượt quota, latency KDF và queue | Chống DoS cho recovery và password hashing | Không hạ KDF cost dưới tải |

Để đo chất lượng, cần xem thêm **false positive** (chặn người dùng hợp lệ), thời gian phục hồi hợp lệ, số lần gửi lại token, và **false negative** (yêu cầu gian lận được chấp nhận) trong phạm vi có thể đánh giá. Không nên tối ưu số ticket đóng mỗi giờ như tiêu chí duy nhất cho nhân viên.

## 17. Tình huống phân tích

### Tình huống A — Gọi từ “số điện thoại đã lưu” để xin bỏ MFA

Người gọi có số hiển thị trùng hồ sơ và biết tên/ngày sinh, khẳng định điện thoại MFA đã mất. Nhân viên được yêu cầu tắt MFA để “kịp cuộc họp”.

**Đánh giá:** Caller ID và thông tin cá nhân không đủ chứng minh quyền sở hữu. Không tắt MFA theo áp lực. Hướng dẫn dùng recovery code/thiết bị đã đăng ký hoặc chuyển quy trình tăng cường được phê duyệt, tùy chính sách tài khoản.

### Tình huống B — Đối thủ có thể đọc email của nạn nhân

Một tài khoản yêu cầu MFA khi đăng nhập, nhưng quy trình reset qua email cho phép đặt mật khẩu mới và đồng thời xóa mọi yếu tố MFA.

**Đánh giá:** Đây là đường vượt MFA. Tách quyền reset password và reset MFA; đánh giá mức tin cậy email trong ngữ cảnh này, yêu cầu bằng chứng bổ sung hoặc recovery riêng cho MFA. Khi nghi ngờ email bị chiếm, thông báo chỉ qua chính email ấy là không đủ.

### Tình huống C — Người yêu cầu đổi email sang địa chỉ mới

Người dùng nói đã mất mailbox cũ và cung cấp email mới. Nhân viên gửi mã tới email mới; người yêu cầu nhập đúng mã nên được cấp quyền thay email.

**Đánh giá:** Mã chỉ chứng minh người yêu cầu kiểm soát **email mới**, không chứng minh họ là chủ **tài khoản cũ**. Cần nguồn bằng chứng độc lập đã gắn với account hoặc thẩm định tăng cường trước khi chuyển kênh khôi phục.

### Tình huống D — Người dùng gửi giấy tờ tùy thân

Một ảnh giấy tờ có tên khớp tài khoản, nhân viên dự định chấp nhận ngay mà không kiểm tra nguồn, tính xác thực hoặc điều kiện account quyền cao.

**Đánh giá:** Ảnh và tên khớp không tự đủ. Nếu nghiệp vụ thực sự sử dụng identity proofing, cần quy trình được đánh giá, kiểm soát dữ liệu nhạy cảm và phê duyệt theo rủi ro. Không tự động dùng ảnh như “mật khẩu phụ”.

### Tình huống E — Cùng một nhân viên tạo và duyệt case admin

Nhân viên support có thể tạo request, tự đánh dấu đã xác minh và kích hoạt nút xóa MFA cho tài khoản quản trị.

**Đánh giá:** Có nguy cơ lạm dụng và lỗi đơn điểm. Cần tách quyền thực hiện/phê duyệt, workflow bắt buộc và audit độc lập, cùng ngưỡng bằng chứng cao cho account đặc quyền.

### Tình huống F — Recovery token còn hạn nhưng đã được dùng

Người dùng đã đặt mật khẩu mới, nhưng token vẫn chưa hết TTL và một tab cũ tiếp tục gửi request đặt mật khẩu khác.

**Đánh giá:** Token phải **single-use**. Thao tác consume và thay password hash cần nguyên tử, với kiểm tra `consumed_at IS NULL` và `expires_at > now` tại commit. Không lấy TTL làm bằng chứng token còn quyền.

### Tình huống G — Sự cố rò rỉ bảng password hash cũ

Ứng dụng từng dùng SHA-256 trực tiếp không salt. Nhóm chuyển sang Argon2id nhưng vẫn cho nhân viên support gửi mật khẩu tạm qua email theo yêu cầu caller.

**Đánh giá:** Cả hai vấn đề đều quan trọng. Argon2id giúp bảo vệ hash mới trước dò đoán ngoại tuyến, nhưng gửi mật khẩu tạm hoặc cấp quyền recovery sai người vẫn tạo đường chiếm tài khoản. Cần loại bỏ cả hash lỗi thời lẫn quy trình support yếu.

### Tình huống H — Recovery hợp lệ bị chặn mãi

Người dùng thật mất cả thiết bị và email, nhưng hệ thống không có recovery code, đường kiểm tra độc lập hoặc khả năng khiếu nại; tài khoản bị khóa vô thời hạn.

**Đánh giá:** Đảm bảo an toàn không có nghĩa bỏ qua tính phục hồi. Cần công bố lựa chọn recovery, hỗ trợ đăng ký phương thức dự phòng từ trước và thiết kế đường escalation có mức tin cậy phù hợp. Nếu không thể xác minh đủ chắc chắn, có thể không cấp quyền nhưng phải có xử lý rõ ràng và nhân văn.

## 18. Kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Người yêu cầu chỉ biết email/ngày sinh/địa chỉ | Không đủ để tắt MFA hoặc chuyển email khôi phục |
| Caller ID hoặc tên email giống hồ sơ | Không tự được xem là bằng chứng quyền sở hữu |
| Recovery code hợp lệ đã đăng ký | Chấp nhận đúng mục đích và chỉ một lần theo policy |
| Recovery code sai/dùng lại | Từ chối, rate limit và không tiết lộ dữ liệu account |
| Người dùng kiểm soát email mới nhưng không có chứng cứ cũ | Không tự được đổi email tài khoản |
| Người dùng có mật khẩu đúng nhưng mất MFA | Không xóa MFA chỉ vì biết mật khẩu; dùng đường recovery được phê duyệt |
| Account thường so với account quản trị | Mức assurance/phê duyệt và hậu kiểm phù hợp rủi ro |
| Case nhạy cảm thiếu phê duyệt độc lập bắt buộc | Không thể cấp token/hủy yếu tố |
| Người tạo case tự phê duyệt khi policy cấm | Bị chặn bằng kiểm soát quyền và audit |
| Token recovery sai purpose/account | Không thể thay mật khẩu hoặc yếu tố khác |
| Token hết TTL hoặc đã consumed | Không còn quyền dù email còn chứa link |
| Hai request dùng cùng token đồng thời | Tối đa một commit thành công |
| Case bị thu hồi trong lúc KDF đang chạy | Recheck trước commit, không thay credential |
| Password reset thành công | Hash mới với salt CSPRNG mới và cost hiện hành |
| Mất KMS/pepper nếu hệ thống sử dụng | Fail closed; không bỏ pepper hay hạ KDF cost |
| Account bị khóa/vô hiệu hóa vì an toàn | Recovery không tự vượt điều kiện trạng thái |
| Email đã tồn tại/không tồn tại | Phản hồi không dễ liệt kê account; có rate limit |
| Yêu cầu recovery hàng loạt vào một account | Cooldown/quota và chống quấy rối hoạt động |
| Giả lập phishing/support override | Nhân viên không thể bỏ bước xác minh bằng thao tác thủ công |
| Thay email/MFA có thông báo tới kênh cũ khi phù hợp | Chủ tài khoản có đường phát hiện và phản đối |
| Recovery xong nhưng access token cũ còn sống | Hành vi đúng policy revocation/credential epoch |
| Support lưu ảnh giấy tờ trong ghi chú tự do | Bị ngăn hoặc được xử lý theo chính sách thu thập/lưu dữ liệu tối thiểu |
| Đăng ký yếu tố mới sau recovery | Phiên recovery chỉ có scope hẹp, không tự cấp quyền đầy đủ |
| Người dùng hợp lệ không còn yếu tố | Có đường escalation/hỗ trợ phù hợp, không hứa cấp quyền khi thiếu bằng chứng |
| Kiểm tra audit/log/backup | Không có plaintext password, OTP, recovery code, raw token hoặc pepper |

Nên kiểm thử cả **đường kỹ thuật** và **đường con người**: tabletop exercise cho support, kiểm tra phân quyền thực tế, tình huống bất thường, tính đúng của transaction, cũng như đo tỷ lệ chặn nhầm. Một bài kiểm tra “token hết hạn đúng” không chứng minh quy trình recovery đã chống được social engineering nếu nhân viên vẫn có thể cấp token tùy ý.

## 19. Checklist trước khi vận hành

- [ ] Đã mô hình hóa các đường recovery: quên password, mất MFA, mất email/số điện thoại, đổi kênh và account đặc quyền.
- [ ] Không dùng tên, ngày sinh, địa chỉ, caller ID hay security question dễ đoán làm bằng chứng duy nhất.
- [ ] Ưu tiên phương thức đã đăng ký **trước** khi mất tài khoản, như recovery code, passkey/thiết bị khác theo chính sách.
- [ ] Đường mất tất cả yếu tố có quy trình kiểm tra tăng cường, giới hạn quyền và cách xử lý khi không đủ bằng chứng.
- [ ] Đổi email và reset MFA là hành động nhạy cảm riêng, không tự động đi kèm reset password.
- [ ] Support có quyền tối thiểu, workflow bắt buộc, phê duyệt độc lập cho hành động nguy cơ cao và audit chống sửa trái phép.
- [ ] Nhân viên không yêu cầu người dùng đọc OTP, password, recovery code hoặc token qua ticket/cuộc gọi.
- [ ] Token recovery có CSPRNG entropy cao, scope theo account/purpose, TTL và one-time use; không lưu raw token trong DB/log.
- [ ] Recheck điều kiện case/token ở lúc commit và bảo đảm consume token + đổi credential nguyên tử.
- [ ] Password hash mới dùng salt riêng, Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt và work factor đã benchmark.
- [ ] Không cho bot/abuse ép server chạy KDF không giới hạn; không hạ chi phí hash vì quá tải.
- [ ] Có rate limit/cooldown, phản hồi trung tính và đánh giá account enumeration trên đường recovery.
- [ ] Sau recovery, xử lý phiên/refresh token, đăng ký lại yếu tố và quyền của phiên tạm theo mô hình rủi ro.
- [ ] Thông báo tới kênh tin cậy cũ khi phù hợp, hỗ trợ phản đối và điều tra hoạt động bất thường.
- [ ] Bằng chứng người dùng được tối thiểu hóa, bảo vệ theo quyền riêng tư, giới hạn thời gian lưu và phân quyền.
- [ ] Kiểm thử cả fraud/abuse, race, support overrides, điều kiện account đặc quyền, false positive và khả năng phục hồi hợp lệ.

**Kết luận:** Rủi ro social engineering trong khôi phục tài khoản xuất hiện khi hệ thống **nhầm lời khai, thông tin cá nhân hoặc sự khẩn cấp với bằng chứng quyền sở hữu**. Một quy trình bảo mật phải xem recovery như **đường cấp quyền đặc biệt**, tách quyền reset mật khẩu với thay email/hủy MFA, sử dụng phương thức khôi phục đăng ký từ trước, phê duyệt có kiểm soát cho trường hợp rủi ro cao và ghi audit đủ để điều tra. Sau khi quyền khôi phục thực sự được xác nhận, mật khẩu mới vẫn phải được lưu bằng **password KDF với salt mới, work factor phù hợp**, kèm token TTL/single-use và quản lý phiên. **Hash mạnh bảo vệ mật khẩu bị lộ; chính sách recovery mạnh bảo vệ tài khoản khi con người hoặc quy trình bị thao túng.**
