# Chống thao túng nhân viên hỗ trợ và lạm dụng quy trình khôi phục

Một tổ chức yêu cầu nhân viên đăng nhập bằng khóa bảo mật chống phishing. Khi mất khóa, nhân viên có thể gọi bộ phận hỗ trợ để được khôi phục quyền truy cập. Đây là nhu cầu hợp lệ. Nhưng nếu một người mạo danh nhân viên, tạo tình huống khẩn cấp và thuyết phục tổng đài viên **gỡ MFA hoặc gắn phương tiện mới vào tài khoản**, thì hệ thống có thể bị chiếm mà kẻ đó không cần phá khóa bảo mật.

Điểm yếu không nằm ở thuật toán xác thực. Nó nằm ở **quy trình quyết định ai được cấp lại quyền truy cập** và **những quyền nhân viên hỗ trợ được phép thực hiện**.

Bài học thuộc chương **Khôi phục quyền truy cập** của học phần *Xác thực đa yếu tố (MFA)*. Nội dung tập trung vào chống tấn công phi kỹ thuật nhắm vào helpdesk, ngăn lạm dụng đặc quyền khôi phục và thiết kế quá trình phục hồi vừa an toàn vừa khả dụng. Đây là kiến thức **bảo mật tổng quát, không phụ thuộc ngôn ngữ lập trình hay sản phẩm cụ thể**.

**Sau bài học, bạn có thể:**

- Nhận diện các hình thức mạo danh, gây áp lực, giả chứng cứ và chiếm dụng kênh hỗ trợ để vượt MFA.
- Phân biệt **tra cứu hồ sơ**, **xác minh chủ tài khoản**, **chứng minh quyền điều khiển phương tiện** và **ủy quyền đặt lại MFA**.
- Thiết kế quy trình khôi phục có kiểm tra độc lập, phân quyền tối thiểu, phê duyệt bổ sung và dấu vết kiểm toán.
- Giải quyết tình huống người dùng thật mất toàn bộ yếu tố mà không tạo một đường bỏ qua tùy tiện.
- Đánh giá tác động của khôi phục đối với authenticator cũ, phiên đang hoạt động, kênh liên hệ và mức bảo đảm xác thực.
- Xây dựng ca kiểm thử, quy trình ứng phó và các chỉ số phát hiện lạm dụng.

## 1. Vì sao helpdesk trở thành đường tấn công MFA?

Trong luồng đăng nhập thông thường, một hệ thống có thể yêu cầu:

1. Mật khẩu hoặc bằng chứng đăng nhập ban đầu.
2. Một authenticator khác đã đăng ký, ví dụ passkey, TOTP hoặc khóa bảo mật.
3. Kiểm tra chính sách tài khoản và phiên trước khi cấp quyền.

Nhưng khi người dùng không còn authenticator, họ cần một **đường khôi phục (account recovery)**. Đường này có thể:

- Cho phép đăng ký phương tiện thay thế.
- Vô hiệu hóa hoặc thu hồi phương tiện cũ.
- Cấp quyền truy cập hạn chế để hoàn thành đăng ký mới.
- Đặt lại mật khẩu, mã khôi phục hoặc kênh liên hệ.
- Thay đổi trạng thái khóa tài khoản hay các ràng buộc bảo mật.

**Mỗi thao tác trên có thể làm thay đổi người có khả năng truy cập tài khoản trong tương lai.** Do đó, khôi phục không chỉ là xử lý một ticket dịch vụ mà là **một hoạt động cấp lại quyền xác thực có mức rủi ro cao**.

Một quy trình mà nhân viên hỗ trợ được phép gỡ MFA chỉ vì người gọi biết tên, số nhân viên và ngày sinh có thể yếu hơn nhiều so với đường đăng nhập chính. Khi đó, kẻ tấn công sẽ nhắm vào **người có quyền đặt lại**, thay vì nhắm vào thuật toán MFA.

## 2. Các thuật ngữ phải được phân biệt

| Khái niệm | Ý nghĩa | Sai lầm cần tránh |
| --- | --- | --- |
| **Helpdesk/service desk** | Nhân sự và hệ thống tiếp nhận, hỗ trợ và xử lý yêu cầu | Coi mọi lời kể trong ticket là bằng chứng danh tính |
| **Chủ tài khoản** | Chủ thể được phép kiểm soát tài khoản theo chính sách | Đồng nhất người đang gọi với chủ tài khoản |
| **Xác minh danh tính** | Quy trình xác lập đủ bằng chứng người yêu cầu là đúng chủ thể | Dùng thông tin cá nhân dễ biết làm bằng chứng độc nhất |
| **Xác thực** | Kiểm tra người yêu cầu kiểm soát phương tiện/bằng chứng đã được tin | Coi một mã đến số mới là bằng chứng sở hữu tài khoản cũ |
| **Ủy quyền** | Quyết định người xử lý được phép thực hiện hành động nào cho tài khoản nào | Coi nhân viên hỗ trợ có quyền reset mọi tài khoản |
| **Recovery** | Khôi phục quyền truy cập khi phương tiện thông thường không dùng được | Ngầm cho phép bỏ mọi chính sách MFA |
| **Enrollment** | Đăng ký và gắn authenticator vào tài khoản | Kích hoạt phương tiện mới trước khi kiểm chứng |
| **Reset/thu hồi** | Thay đổi hoặc chấm dứt quyền dùng credential cũ | Chỉ ẩn một nút/mục trong giao diện mà verifier vẫn chấp nhận |
| **Step-up** | Xác thực bổ sung phù hợp rủi ro trước thao tác nhạy cảm | Chỉ yêu cầu lại một thông tin đối thủ đã có |
| **Dual control** | Hai chủ thể được ủy quyền độc lập tham gia phê duyệt thao tác quan trọng | Hai người cùng tin vào một chứng cứ giả mà không kiểm tra |

**Biết thông tin hồ sơ** khác với **chứng minh quyền kiểm soát tài khoản**. **Có quyền nhận mã trên kênh mới** khác với **được phép thay kênh của tài khoản hiện có**. Và **ticket đã được phê duyệt** khác với **thao tác đã được áp dụng đúng tại verifier**.

## 3. Tài sản, đối thủ và ranh giới tin cậy

### 3.1. Tài sản cần bảo vệ

| Tài sản | Vì sao quan trọng? |
| --- | --- |
| Liên kết tài khoản–authenticator | Quy định những phương tiện nào có thể dùng để đăng nhập |
| Quyền reset, thêm và thu hồi MFA | Có thể cấp quyền đăng nhập về sau cho một người mới |
| Phiên/tokens hiện tại | Có thể tiếp tục hoạt động dù thông tin xác thực đã thay |
| Địa chỉ email, số điện thoại và kênh recovery | Có thể nhận thông báo hoặc tham gia quá trình cấp lại quyền |
| Bộ mã khôi phục và secret xác thực | Nếu bị lộ có thể bị sử dụng trái phép |
| Hồ sơ xác minh danh tính và ticket | Có thể chứa thông tin nhạy cảm, đồng thời bị giả mạo |
| Bản ghi phê duyệt và audit | Cho phép chứng minh ai quyết định, ai thực thi và điều gì thay đổi |
| Quyền nghiệp vụ/tài nguyên | Hậu quả thật của việc chiếm tài khoản |

### 3.2. Những đối thủ cần xét

- **Người ngoài mạo danh:** biết thông tin nhân viên, khách hàng hoặc nhà cung cấp.
- **Đối thủ đã chiếm email/số điện thoại:** nhận được một số thư hoặc mã xác minh.
- **Người giữ phiên đã bị đánh cắp:** có thể tạo yêu cầu trong tài khoản dù chưa giữ authenticator.
- **Kẻ nắm dữ liệu cá nhân bị lộ:** có thông tin đủ để trả lời câu hỏi hồ sơ.
- **Nhân viên hỗ trợ bị lừa:** có thiện chí nhưng vượt quy trình dưới áp lực.
- **Nhân viên hoặc quản trị viên lạm dụng quyền:** có một phần quyền truy cập công cụ hỗ trợ.
- **Người kiểm soát kênh ticket/chat hoặc hệ thống liên lạc bị xâm nhập:** có thể sửa lịch sử trao đổi hoặc giả nguồn liên hệ.

Không nên giả định một kẻ tấn công đồng thời kiểm soát mọi thứ. Mô hình đe dọa hữu ích cần nêu rõ **đối thủ đang kiểm soát kênh nào** và **điều kiện nào họ vẫn chưa đáp ứng**.

### 3.3. Sơ đồ ranh giới

```mermaid
flowchart TD
    U["Chủ tài khoản hoặc người mạo danh"] --> H["Kênh nhận yêu cầu: điện thoại / chat / ticket"]
    H --> A["Nhân viên hỗ trợ"]
    A --> V["Quy trình xác minh độc lập"]
    V --> P["Chính sách và người phê duyệt"]
    P --> R["Công cụ thực hiện recovery"]
    R --> I["IdP / verifier và danh mục authenticator"]
    I --> L["Nhật ký và thông báo"]
    L --> U
    X["Nguồn dễ giả: số gọi đến, email, ảnh chụp"] -. "Không tự là bằng chứng tin cậy" .-> A
```

**Ranh giới quan trọng nhất** nằm giữa thông tin do người yêu cầu cung cấp và **quyết định mà nhân viên/công cụ có quyền thay đổi authenticator**. Một cuộc gọi thuyết phục không được tự vượt qua ranh giới đó.

## 4. Các kiểu thao túng nhân viên hỗ trợ

### 4.1. Mạo danh và dựng bối cảnh (*pretexting*)

Người gọi kể một tình huống có vẻ hợp lý: mất điện thoại, đang đi công tác, phải phê duyệt công việc ngay hoặc không vào được ứng dụng vì thiết bị hỏng. Có thể họ biết tên quản lý, mã nhân viên, dự án hoặc thông tin từ mạng xã hội.

**Rủi ro:** nhân viên đánh đồng việc câu chuyện “khớp hồ sơ” với việc người gọi là chủ tài khoản.

**Phòng vệ:** quy trình xác minh được xác định trước, sử dụng **bằng chứng đã được đăng ký hoặc xác lập độc lập**, không nâng mức tin cậy chỉ từ một câu chuyện hợp lý.

### 4.2. Gây áp lực thời gian và viện dẫn cấp trên

Các thông điệp như “có giao dịch phải xử lý ngay”, “lãnh đạo đang chờ”, “đang xảy ra sự cố lớn” có thể khiến nhân viên bỏ qua bước kiểm tra.

**Phòng vệ:** có đường xử lý khẩn cấp **được phê duyệt từ trước**, kèm người chịu trách nhiệm và giới hạn quyền, thay vì cho nhân viên tùy ý bỏ qua chính sách. Cấp bách có thể thay đổi **mức ưu tiên xử lý**, không tự biến bằng chứng yếu thành bằng chứng mạnh.

### 4.3. Giả số gọi, email hoặc danh tính người gửi

Tên hiển thị cuộc gọi, địa chỉ email người gửi, ảnh đại diện chat, chữ ký hoặc một ticket ghi “đã xác minh” đều có thể bị giả mạo hay bị chiếm trong những điều kiện nhất định.

**Phòng vệ:** không sử dụng caller ID hay email hiển thị như **bằng chứng duy nhất**. Nếu gọi lại, phải lấy địa chỉ/số liên hệ từ **nguồn đáng tin được thiết lập trước**, không dùng số mới do người gọi cung cấp. Ngay cả kênh cũ cũng có thể bị chiếm, vì vậy callback chỉ là một biện pháp trong tổ hợp kiểm chứng phù hợp.

### 4.4. Dùng thông tin cá nhân hoặc chứng từ bị lộ

Ngày sinh, địa chỉ, mã nhân viên, số giấy tờ, lịch sử giao dịch hoặc ảnh chụp màn hình có thể do người ngoài thu thập được. Câu hỏi kiến thức cá nhân (*knowledge-based authentication*) đặc biệt yếu nếu câu trả lời công khai hoặc có trong nguồn dữ liệu rò rỉ.

**Phòng vệ:** xem thông tin hồ sơ chủ yếu như **dữ liệu tra cứu/đối chiếu**, không như bí mật xác thực đủ mạnh. Nếu sử dụng giấy tờ hoặc xác minh trực tiếp, cần có quy trình xác minh tính hợp lệ và chủ thể, giới hạn quyền xem và thời gian giữ dữ liệu; **một ảnh giấy tờ tự gửi chưa chứng minh người gửi là chủ thật**.

### 4.5. Giả giọng nói, video hoặc nội dung được tạo tự động

Giọng nói giống đồng nghiệp, hình ảnh trong cuộc gọi video hoặc tin nhắn mô phỏng phong cách viết có thể làm tăng vẻ đáng tin. Công nghệ **deepfake** và tổng hợp nội dung khiến việc dựa vào **“tôi nhận ra giọng người này”** càng không đủ.

**Phòng vệ:** không dựa duy nhất vào giọng nói, hình ảnh hoặc lời xác nhận qua cuộc gọi do bên yêu cầu khởi tạo. Dùng nhiều bằng chứng có **nguồn gốc kiểm chứng độc lập**, theo mức rủi ro; có quy tắc chuyển cấp khi nghi ngờ.

### 4.6. Chuyển kênh liên tục và chia nhỏ yêu cầu

Một yêu cầu có thể đi qua nhiều người hoặc nhiều ticket: người đầu chỉ xin thay email, người sau xin reset MFA, người khác xin thêm phương tiện. Nếu mỗi nhân viên chỉ thấy một mẩu thông tin, chuỗi thao tác nhạy cảm có thể không được nhận ra.

**Phòng vệ:** tương quan case/tài khoản, xem lịch sử thay đổi gần đây và áp dụng chính sách lên **chuỗi hành động**, không chỉ từng nút riêng lẻ.

## 5. Tín hiệu nghi vấn không phải bản án

Nhân viên cần được huấn luyện nhận diện tín hiệu như:

| Tín hiệu | Tại sao cần kiểm tra thêm? | Điều không được suy diễn |
| --- | --- | --- |
| Người gọi đòi gỡ MFA ngay | Có thể đang tìm đường bỏ qua yếu tố | Không có nghĩa mọi người dùng gấp đều gian lận |
| Xin đổi cả email và số điện thoại trước khi reset | Có thể muốn chiếm các kênh recovery | Cũng có thể là người thật mất nhiều phương tiện |
| Từ chối quy trình xác minh độc lập | Có thể không kiểm soát nguồn bằng chứng tin cậy | Cần hỗ trợ tiếp cận cho trường hợp hợp lệ |
| Nhiều ticket hoặc nhiều người hỗ trợ cho cùng tài khoản | Có thể chia nhỏ yêu cầu để né kiểm soát | Có thể do lỗi hệ thống hoặc xử lý chậm |
| Thông tin người gọi trùng dữ liệu công khai | Tạo vẻ đáng tin nhưng chứng cứ yếu | Không tự xác nhận hay phủ nhận danh tính |
| Yêu cầu tài khoản quyền cao ngoài giờ | Hậu quả của reset lớn | Không tự đủ căn cứ coi người dùng xấu |
| Thay số gần thời điểm SIM swap hoặc mất thiết bị | Kênh có thể không còn thuộc người dùng | Tín hiệu từ nhà mạng có thể thiếu hoặc sai |

Cách phản ứng phù hợp là **dừng thao tác nhạy cảm chưa đủ chứng cứ, chuyển tới bước kiểm chứng đã định, hoặc nâng cấp phê duyệt**. Không công kích người yêu cầu và không tiết lộ chi tiết các quy tắc phát hiện cho bên chưa được xác minh.

## 6. Phân loại yêu cầu trước khi bắt đầu phục hồi

Không phải mọi “không đăng nhập được” đều cần gỡ MFA.

| Loại yêu cầu | Bản chất | Hướng xử lý chính |
| --- | --- | --- |
| Nhập mã sai hoặc đồng hồ TOTP lệch | Có thể là lỗi đồng bộ hoặc thao tác | Chẩn đoán an toàn; chưa cần reset |
| Mất một phương tiện nhưng còn phương tiện dự phòng | Có thể xác thực bằng credential khác đã đăng ký | Xác thực bằng dự phòng rồi thay/thu hồi phương tiện mất |
| Mất toàn bộ phương tiện | Không thể dùng đường xác thực thông thường | Quy trình recovery có xác minh danh tính theo mức rủi ro |
| Không nhận được SMS/email | Kênh vận chuyển bị lỗi hoặc bị chiếm | Kiểm tra kênh và dùng phương án dự phòng hợp lệ |
| Nghi đã bị thêm authenticator lạ | Có thể có chiếm tài khoản | Quy trình xử lý sự cố, hạn chế và thu hồi |
| Thay số hoặc email | Thay kênh xác minh/khôi phục | Xử lý như thao tác nhạy cảm; xác minh cũ và mới phù hợp |
| Tài khoản bị khóa do nhiều lần thử sai | Có thể chống đoán mã hoặc DoS | Đánh giá rủi ro và hỗ trợ theo chính sách, không xóa MFA tùy ý |

**Nguyên tắc:** chẩn đoán vấn đề rồi chọn **thao tác ít đặc quyền nhất giải quyết được**, thay vì coi mọi ticket là lý do cho “MFA reset toàn phần”.

## 7. Phân biệt bốn loại bằng chứng

Một quy trình an toàn cần tách bạch:

1. **Thông tin tìm hồ sơ:** username, mã nhân viên, email, ngày sinh; giúp chọn đúng bản ghi nhưng không tự xác thực.
2. **Bằng chứng kiểm soát kênh:** người yêu cầu nhận được OTP ở một email/số điện thoại; chứng minh quyền nhận kênh ở mức có giới hạn.
3. **Bằng chứng xác thực trước đó:** khóa bảo mật dự phòng, passkey khác, recovery code đã phát hành trước theo chính sách; có thể phù hợp tùy mức bảo đảm và nguy cơ bị lộ.
4. **Bằng chứng phục hồi danh tính:** quy trình kiểm chứng được tổ chức chấp nhận khi không còn phương tiện cũ, có thể liên quan xác minh trực tiếp hoặc nguồn tin cậy độc lập.

Một ví dụ hay gặp: dịch vụ gửi OTP tới **số điện thoại mới do người gọi tự cung cấp**. Nhập đúng OTP chỉ chứng minh người gọi kiểm soát số **mới**; nó **không chứng minh quyền thay số cũ trong tài khoản**.

### Quy tắc bảo đảm

- **Bằng chứng yếu không trở nên mạnh chỉ nhờ kết hợp nhiều bản sao của cùng nguồn bị chiếm.** Ví dụ gửi hai mã tới cùng hộp thư vẫn có điểm lỗi chung.
- **Recovery code không tự động là MFA hai yếu tố.** Nó là một phương thức khôi phục đã thiết kế trước; phải bảo vệ, giới hạn thử và thu hồi sau sử dụng theo chính sách.
- **Bằng chứng sinh trắc học/giấy tờ tự gửi có rủi ro giả mạo và riêng tư**; phải có quy trình đánh giá, không coi một tệp ảnh là lời xác nhận cuối cùng.
- **Xác minh người yêu cầu khác với phê duyệt thao tác.** Dù đã xác minh đúng chủ tài khoản, hành động xóa toàn bộ MFA có thể vẫn đòi người phê duyệt khác đối với tài khoản đặc quyền.

## 8. Xác minh độc lập mà không tạo điểm lỗi chung

Một quy trình xác minh độc lập có thể sử dụng những lựa chọn **đã thiết lập trước sự cố**:

| Phương án | Giá trị | Giới hạn |
| --- | --- | --- |
| Khóa/passkey dự phòng đã đăng ký | Có thể xác minh bằng phương tiện khác đã được tin | Phương tiện cũng có thể mất hoặc bị chiếm |
| Recovery code được cấp trước | Không cần có thiết bị chính khi dùng | Mã có thể bị lộ/sao chép, cần chống đoán và dùng một lần |
| Kênh liên hệ xác lập từ trước | Có thể dùng cho thông báo hoặc một phần kiểm chứng | Email/số cũ cũng có thể bị chiếm |
| Quy trình xác minh trực tiếp được tổ chức quản lý | Hỗ trợ người mất mọi phương tiện | Tốn chi phí, phải bảo vệ hồ sơ và chống giả mạo |
| Bằng chứng từ hệ thống nhân sự/danh tính có quyền rõ ràng | Giúp đối chiếu quyền sở hữu tài khoản doanh nghiệp | Dữ liệu hồ sơ tự nó không phải secret |
| Phê duyệt theo phân cấp đã định | Giảm quyền quyết định của một người | Hai người có thể cùng bị lừa nếu không kiểm chứng độc lập |

Không có **một công thức duy nhất** cho mọi tài khoản. Mức kiểm chứng phải tương xứng hậu quả khi cấp nhầm quyền, đặc biệt với người quản trị hệ thống định danh hoặc tài khoản tài chính nhạy cảm.

**Ví dụ callback đúng cách:** nhân viên không gọi lại số người yêu cầu vừa đọc trong cuộc trò chuyện, mà tra nguồn liên hệ đã được tổ chức quản lý trước đó và áp dụng bước xác minh bổ sung. Tuy nhiên, nếu chính số đã lưu bị chiếm qua SIM swap, callback đơn lẻ vẫn **không đủ** cho reset rủi ro cao.

## 9. Quy trình khôi phục có kiểm soát theo từng giai đoạn

Một quy trình chuẩn nên phân tách **tiếp nhận → đánh giá → xác minh → phê duyệt → thực hiện → xác nhận → hậu kiểm**.

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu recovery"] --> B["Định danh tài khoản và phân loại rủi ro"]
    B --> C{"Còn authenticator dự phòng hợp lệ?"}
    C -- "Có" --> D["Dùng luồng xác thực dự phòng được bảo vệ"]
    C -- "Không" --> E["Xác minh chủ tài khoản qua recovery riêng"]
    D --> F{"Đủ bằng chứng và quyền thao tác?"}
    E --> F
    F -- "Không" --> X["Chuyển cấp / tạm dừng / từ chối có hướng dẫn"]
    F -- "Có" --> G{"Có cần phê duyệt độc lập?"}
    G -- "Có" --> H["Phê duyệt theo chính sách"]
    G -- "Không" --> I["Thực hiện thao tác tối thiểu"]
    H --> I
    I --> J["Thu hồi / cấp lại credential và kiểm phiên"]
    J --> K["Thông báo, audit và theo dõi sau phục hồi"]
```

### Giai đoạn 1 — Tiếp nhận và phân loại

- Ghi mã case, thời điểm, kênh nhận, tài khoản được yêu cầu và loại sự cố.
- Không yêu cầu người dùng đọc **mật khẩu, OTP đang hoạt động, seed TOTP hoặc recovery code** cho nhân viên hỗ trợ qua điện thoại/chat.
- Không cho kênh đầu vào tự quyết định danh tính. Thông tin người yêu cầu chỉ là dữ liệu **chưa được xác minh**.
- Kiểm tra các thay đổi gần đây: đổi email/số, nhiều yêu cầu reset, vừa đăng ký authenticator mới, dấu hiệu chiếm phiên.

### Giai đoạn 2 — Quyết định cách xác minh

- Có khóa/passkey dự phòng đã đăng ký và sử dụng được không?
- Nếu không, có quy trình khôi phục bằng chứng được thiết kế sẵn phù hợp rủi ro không?
- Có cần kiểm chứng danh tính trực tiếp, tài liệu hoặc nguồn xác nhận độc lập không?
- Có yếu tố nào khiến **nguồn bằng chứng dự định dùng** không còn đáng tin, chẳng hạn kênh đang bị nghi chiếm?
- Có chính sách riêng cho tài khoản quyền cao, tài khoản khách hàng và người dùng cần hỗ trợ tiếp cận không?

### Giai đoạn 3 — Phê duyệt đúng thẩm quyền

Kiểm tra cả **người yêu cầu** và **người sẽ thực hiện reset**:

- Nhân viên có quyền xử lý loại tài khoản/tenant đó không?
- Hành động đã qua ngưỡng cần người phê duyệt thứ hai chưa?
- Người phê duyệt có thực sự độc lập và xem **bằng chứng gốc đáng tin** không?
- Phạm vi reset có đúng những credential cần thay thế không?
- Nếu là tài khoản quan trọng, có giới hạn đặc biệt sau recovery không?

### Giai đoạn 4 — Thực thi thay đổi nhỏ nhất

Ưu tiên **cấp lại cách xác thực cần thiết** thay vì “gỡ tất cả MFA rồi để tài khoản tự do đăng nhập”. Khi phải dùng một quyền tạm thời, nên ràng buộc:

- Đúng tài khoản, phiên/ngữ cảnh và mục đích đăng ký lại.
- Thời hạn ngắn, số lần dùng phù hợp, chỉ dùng một lần khi khả thi.
- Không có quyền thao tác nghiệp vụ ngoài những bước hồi phục cần thiết.
- Bắt buộc chứng minh quyền kiểm soát authenticator mới trước khi kích hoạt.

Khi quyết định thu hồi một credential mất hoặc bị nghi chiếm, phải làm việc đó **ở hệ thống xác minh**, không chỉ xóa một hàng giao diện.

### Giai đoạn 5 — Xác nhận và hậu kiểm

- Kiểm tra authenticator mới đã `ACTIVE` đúng tài khoản, credential cũ đã `REVOKED` nếu được yêu cầu.
- Xem xét thu hồi hoặc yêu cầu xác thực lại với **phiên/tokens hiện có** khi rủi ro cho thấy cần thiết.
- Gửi cảnh báo qua kênh đã được tin từ trước khi phù hợp, không chỉ gửi tới kênh mới vừa đổi.
- Ghi quyết định, người phê duyệt, phạm vi thao tác và trạng thái cuối.
- Theo dõi bất thường trong giai đoạn sau recovery, nhất là với tài khoản rủi ro cao.

## 10. Quy trình phải có trạng thái, không chỉ ticket “đã đóng”

Ticket có thể mang trạng thái “đã giải quyết” dù credential chưa thực sự được thu hồi. Vì thế cần quản lý **trạng thái recovery** tách khỏi trạng thái của **credential**.

| Trạng thái recovery | Ý nghĩa | Quyền cần được cấp |
| --- | --- | --- |
| `RECEIVED` | Đã nhận yêu cầu, chưa xác minh | Chưa thay đổi quyền đăng nhập |
| `VERIFYING` | Đang thu thập/đối chiếu bằng chứng | Chưa cho reset |
| `AWAITING_APPROVAL` | Đủ tài liệu để xét nhưng chưa được duyệt | Chưa cho reset |
| `APPROVED` | Có quyết định có phạm vi và thời hạn | Chỉ được thực hiện trong phạm vi phê duyệt |
| `EXECUTING` | Đang thực hiện thay đổi | Chặn thực thi trùng hoặc trái thứ tự |
| `COMPLETED` | Trạng thái verifier đã được xác nhận | Phát hành thông báo/kết thúc theo chính sách |
| `REJECTED` | Bằng chứng hoặc thẩm quyền không đạt | Không thay đổi quyền |
| `EXPIRED` hoặc `CANCELLED` | Yêu cầu hết hạn/bị hủy | Không được tái sử dụng |

Một trạng thái `APPROVED` **không phải quyền vĩnh viễn**. Phê duyệt phải gắn đúng tài khoản, loại thao tác, người được thực hiện và giới hạn thời gian. Nếu người yêu cầu đổi tài khoản hoặc mở rộng yêu cầu từ “đổi TOTP” sang “xóa mọi phương tiện”, cần **xác minh/phê duyệt lại theo phạm vi mới**.

### Bản ghi yêu cầu minh họa

```yaml
# Dữ liệu minh họa, không phải định dạng chuẩn của một sản phẩm.
case_ref: "rec-example-004"
account_ref: "acct-042"
tenant_ref: "org-demo"
requested_operation: "REPLACE_LOST_AUTHENTICATOR"
recovery_state: "AWAITING_APPROVAL"
risk_class: "privileged_account"
evidence_policy_ref: "recovery-policy-v3"
evidence_outcome: "verified_by_authorized_process"
approver_ref: null
approval_expires_at: null
execution_status: "NOT_STARTED"
```

Không lưu hình ảnh giấy tờ, mã OTP, số giấy tờ đầy đủ hay recovery code trong bản ghi này. Hồ sơ kiểm chứng nhạy cảm, nếu cần giữ, phải được quản lý riêng theo quyền hạn và thời hạn lưu phù hợp.

## 11. Quyền tối thiểu và phân tách nhiệm vụ trong helpdesk

Một hệ thống hỗ trợ không nên cho mỗi nhân viên quyền thay tất cả yếu tố của bất kỳ tài khoản nào.

| Vai trò | Quyền ví dụ nên cân nhắc | Không nên mặc định có |
| --- | --- | --- |
| Nhân viên tiếp nhận | Tạo case, tra cứu thông tin hỗ trợ tối thiểu | Reset hoặc xem secret |
| Nhân viên xác minh | Kiểm tra bằng chứng theo thủ tục được cấp quyền | Tự phê duyệt mọi trường hợp bản thân xác minh |
| Người phê duyệt | Xem case, xác nhận phạm vi và rủi ro | Thực thi vô hạn ngoài phạm vi phê duyệt |
| Người thực thi | Thực hiện thao tác được phê duyệt trong công cụ giới hạn | Thay đối tượng đích hoặc bỏ chính sách |
| Điều tra viên/auditor | Xem log và liên kết sự kiện theo quyền | Sửa/xóa dấu vết hoặc xem credential secret |
| Quản trị viên chính sách | Quản lý quy tắc và vai trò theo quy trình | Một mình nới chính sách rồi reset tài khoản đặc quyền không có kiểm soát |

Các cơ chế hữu ích:

- **RBAC/ABAC:** giới hạn theo vai trò, loại tài khoản, tenant, thao tác và rủi ro.
- **Just-in-time privilege:** cấp quyền khôi phục trong khoảng thời gian cần thiết, có phê duyệt.
- **Dual control/two-person approval:** áp dụng cho trường hợp đặc biệt nhạy cảm.
- **Separation of duties:** người xác minh, người phê duyệt, người thực thi không đồng nhất ở những case rủi ro cao.
- **Step-up cho công cụ hỗ trợ:** nhân viên phải xác thực mạnh trước khi thực hiện reset.
- **Giới hạn số thao tác và giám sát:** phát hiện một nhân viên reset quá nhiều tài khoản hoặc ngoài phạm vi thường lệ.

**Phê duyệt hai người không tự chứng minh danh tính người gọi**. Hai nhân viên có thể cùng mắc lỗi nếu cùng dựa vào một ảnh chụp giả hoặc một lời kể không được kiểm tra. Cần bảo vệ **chất lượng bằng chứng**, không chỉ tăng số người ký.

## 12. Cấp quyền khẩn cấp và tài khoản đặc quyền

Với tài khoản quản trị hệ thống định danh, nhà cung cấp hạ tầng hoặc tác vụ tài chính, việc reset MFA có hậu quả lớn. Những tài khoản này có thể cần:

1. Xác minh theo một profile mạnh hơn tài khoản phổ thông.
2. Yêu cầu phê duyệt độc lập với người xử lý.
3. Giới hạn mục đích, thời gian và phạm vi truy cập tạm thời.
4. Thông báo tới bộ phận phụ trách an ninh hoặc chủ sở hữu hệ thống.
5. Theo dõi hoạt động sau phục hồi và rà soát lại phê duyệt.

### Break-glass không phải lối thoát tùy tiện

**Break-glass** là cơ chế truy cập khẩn cấp được chuẩn bị trước cho tình huống phương thức chính không sử dụng được hoặc hệ thống xảy ra sự cố nghiêm trọng. Nó phải có kiểm soát riêng: quyền tối thiểu, nhiều lớp bảo vệ, điều kiện kích hoạt, audit, thời hạn và hậu kiểm.

Không nên biến “break-glass” thành nút **bỏ MFA cho bất cứ tài khoản nào**, không cần chứng cứ. Khi phải ưu tiên tính liên tục trong tình huống cấp bách, tổ chức cần định nghĩa **ai có thẩm quyền chấp nhận rủi ro nào** trước khi xảy ra sự cố.

## 13. Chống lạm dụng do người nội bộ hoặc công cụ hỗ trợ bị chiếm

Tấn công không phải lúc nào cũng đến từ cuộc gọi giả. Một nhân viên có thể lạm dụng quyền hoặc kẻ khác có thể chiếm tài khoản công cụ hỗ trợ.

### Cơ chế phòng vệ

- Xác thực mạnh cho nhân viên, nhất là khi truy cập bảng điều khiển đặt lại MFA.
- Không cấp quyền reset vĩnh viễn ở phạm vi quá rộng.
- Ràng buộc mỗi lệnh thay đổi với **case hợp lệ và phê duyệt cụ thể**.
- Kiểm ở dịch vụ quản lý authenticator, không chỉ ở giao diện ticket.
- Giới hạn khả năng tự chọn tài khoản ngoài tenant/nhóm được phép.
- Phân biệt người đã tạo case, người duyệt và người thực hiện.
- Ghi dấu vết kể cả khi reset **bị từ chối**.
- Tạo cảnh báo với thao tác trái thói quen hoặc tập trung nhiều reset vào cùng người xử lý.
- Có quy trình kiểm tra độc lập đối với việc thay đổi **chính sách recovery**.

Ví dụ lỗi: một nhân viên không có quyền phê duyệt nhưng biết đường gọi API quản trị và tự gửi `approved=true`. Thiết kế đúng phải **kiểm chứng phê duyệt ở backend bằng dữ liệu tin cậy**, không tin cờ client.

### Quyền quản trị cũng có vòng đời

Khi nhân viên chuyển bộ phận hoặc rời tổ chức, quyền xử lý recovery phải được cập nhật/thu hồi. Các tài khoản hỗ trợ dùng chung làm giảm khả năng truy vết **ai đã thực hiện**; nên có danh tính cá nhân và cơ chế ủy quyền được ghi nhận.

## 14. Phòng chống tấn công vào kênh giao tiếp

### Email và số điện thoại

Nếu kẻ tấn công chiếm email hoặc số điện thoại, họ có thể nhận mã, link hoặc thông báo khôi phục. **SIM swap** là trường hợp quyền nhận dịch vụ của số điện thoại bị chuyển trái phép sang SIM/eSIM khác; nó không đồng nghĩa kẻ tấn công kiểm soát toàn bộ điện thoại nạn nhân, nhưng làm suy yếu quy trình dựa vào SMS/cuộc gọi.

Vì vậy:

- Không dùng **quyền nhận mã ở số mới** để tự cho phép thay số của tài khoản hiện có.
- Không xem **email bị chiếm** là bằng chứng đầy đủ để reset phương thức chống phishing.
- Thay kênh liên hệ phải là một **sự kiện bảo mật riêng**, có xác minh và cảnh báo phù hợp.
- Khi kênh cũ đã mất hoặc bị chiếm, không đòi người dùng xác minh bằng kênh không còn dùng được; chuyển sang quy trình recovery khác đủ tin cậy.
- Gửi thông báo tới kênh đã xác lập khi có thể, nhưng không cho rằng một thông báo đã được gửi là chủ tài khoản đã nhận.

### Ticket, chat, video call và đường dẫn

Một ticket có logo, lịch sử trao đổi dài hoặc tệp đính kèm **không chứng minh** người gửi có quyền cấp lại tài khoản. Nhân viên nên truy cập công cụ và hồ sơ qua đường chính thức đã biết, tránh thao tác từ đường dẫn do người chưa xác minh gửi tới.

Không yêu cầu người dùng chia sẻ **mã OTP đang hoạt động, ảnh QR chứa seed TOTP, recovery code, mật khẩu hoặc passkey private key**. Các dữ liệu này không phải chứng cứ “để nhân viên kiểm tra”; chia sẻ chúng có thể tự tạo sự cố mới.

## 15. Thông báo và thời gian chờ: phát hiện mà không tạo cảm giác an toàn giả

Sau sự kiện khôi phục hoặc thay authenticator, người dùng nên được thông báo qua kênh tin cậy phù hợp:

- Tài khoản nào vừa có yêu cầu hoặc thay đổi.
- Loại thay đổi: reset MFA, thêm passkey, xóa TOTP, đổi kênh recovery.
- Mốc thời gian và cách kiểm tra qua ứng dụng/kênh chính thức.
- Cách báo cáo khi **không phải chính họ thực hiện**.

Không đưa recovery token, OTP hoặc secret vào thông báo. Tránh gửi đường dẫn khiến người dùng dễ bị lừa truy cập trang giả.

### Trì hoãn có điều kiện (*cooldown*)

Với sự kiện rủi ro cao, dịch vụ có thể áp dụng thời gian chờ hoặc giới hạn một số thao tác nhạy cảm ngay sau recovery. Điều này tạo cơ hội phát hiện thay đổi bất thường.

Nhưng cần hiểu giới hạn:

- Nếu kênh thông báo đã bị chiếm, chủ thật có thể **không nhận được cảnh báo**.
- Trì hoãn không tự ngăn được kẻ tấn công đã vượt qua bước xác minh.
- Chính sách quá cứng có thể gây mất khả năng làm việc cho người dùng hợp lệ, đặc biệt trong tình huống khẩn cấp.
- Đối thủ có thể lợi dụng thông báo hoặc khóa tạm thời để **quấy rối/từ chối dịch vụ**.

Tốt nhất là thiết kế thời gian chờ **theo mức rủi ro và khả năng phục hồi an toàn**, không coi nó là giải pháp thay thế bằng chứng xác minh.

## 16. Phòng chống replay và cạnh tranh đồng thời trong recovery

Các yêu cầu hỗ trợ có thể trùng lặp do người dùng gọi nhiều lần, nhân viên làm việc theo ca hoặc mạng bị timeout. Nguy hiểm xảy ra khi cùng một phê duyệt được dùng **nhiều lần** hoặc hai nhân viên cùng thực hiện thao tác trên trạng thái cũ.

Bất biến cần bảo vệ:

- Một phê duyệt chỉ áp dụng cho **đúng tài khoản, loại thao tác, phạm vi, thời hạn và người/quy trình được phép thực thi**.
- Case đã `COMPLETED`, `REJECTED`, `CANCELLED` hoặc `EXPIRED` không tự hồi sinh khi request lặp.
- Việc áp dụng credential mới, thu hồi credential cũ và đánh dấu case phải được xử lý **nhất quán**.
- Nếu hai người cùng thực thi, chỉ có **một quyết định chuyển trạng thái hợp lệ** cho cùng thao tác.
- Nếu hệ thống bị mất kết nối hoặc không rõ đã commit hay chưa, không tự thực hiện lại một thay đổi đặc quyền mà thiếu kiểm tra trạng thái.

Ví dụ luồng an toàn:

```text
CASE rec-004 ở trạng thái APPROVED
Quyền phê duyệt: chỉ thay credential cred-old của acct-042
Hạn phê duyệt: còn hiệu lực

Nhân viên A và B cùng bấm "Thực hiện".

Kết quả mong đợi:
- Chỉ một thao tác được áp dụng theo phê duyệt.
- Case chuyển sang EXECUTING/COMPLETED nhất quán.
- Credential cũ bị thu hồi đúng tại verifier.
- Request còn lại nhận trạng thái "đã xử lý/không còn hiệu lực".
- Không tạo thêm hai quyền khôi phục mới.
```

Một “nút chỉ bấm được một lần” trên frontend không đủ; backend phải kiểm tra và **tiêu thụ phê duyệt một lần**.

## 17. Ví dụ logic quyết định recovery

Pseudocode sau diễn giải các điều kiện bảo mật, **không phải chương trình triển khai cụ thể**:

```text
PROCESS_RECOVERY(case_ref, trusted_operator_session):
    operator = VERIFY_OPERATOR_SESSION(trusted_operator_session)
    REQUIRE operator.authenticated
    REQUIRE operator.recent_strong_authentication

    case = LOAD_RECOVERY_CASE(case_ref)
    REQUIRE case.account_ref IS VALID_FOR(case.tenant_ref)
    REQUIRE OPERATOR_AUTHORIZED_FOR(operator, case.account_ref, case.operation)
    REQUIRE POLICY_EVIDENCE_REQUIREMENTS_MET(case)
    REQUIRE NO_CONFLICTING_HIGH_RISK_CHANGE(case.account_ref)

    IF CASE_REQUIRES_INDEPENDENT_APPROVAL(case):
        REQUIRE VALID_INDEPENDENT_APPROVAL(
            case_ref, account_ref, operation, expiry, approver
        )

    ATOMICALLY:
        current = RELOAD_CASE_AND_ACCOUNT_STATE(case_ref)
        REQUIRE current.state == APPROVED
        REQUIRE APPROVAL_STILL_VALID(current)
        REQUIRE SCOPE_UNCHANGED(current)
        MARK_CASE_EXECUTING_ONCE(current)

    EXECUTE_ONLY_APPROVED_CREDENTIAL_CHANGE()
    VERIFY_RESULT_AT_AUTHENTICATION_VERIFIER()

    DURABLY_RECORD_OUTCOME_AND_SECURITY_EVENTS()
    REVIEW_SESSIONS_AND_RECOVERY_CHANNELS_AS_REQUIRED()
    NOTIFY_TRUSTED_CHANNELS_WHEN_APPROPRIATE()
    RETURN VERIFIED_RESULT
```

Trong thực tế, thao tác đổi credential và ghi case có thể nằm ở nhiều hệ thống, nên **một giao dịch cơ sở dữ liệu không tự giải quyết hết tính nhất quán liên hệ thống**. Cần cơ chế kiểm soát workflow, idempotency, kiểm chứng kết quả, xử lý retry và bù trừ phù hợp.

Nếu thực thi thất bại giữa chừng, **không báo hoàn tất** trước khi xác minh trạng thái ở verifier. Đồng thời không tự hủy những bằng chứng audit cần cho điều tra.

## 18. Lưu dấu vết và bảo vệ quyền riêng tư

Để điều tra lạm dụng helpdesk, chỉ log “reset thành công” là không đủ.

| Nhóm dữ liệu | Nên có | Không nên lưu tràn lan |
| --- | --- | --- |
| Case | ID, loại yêu cầu, mốc thời gian, account/tenant tham chiếu | Nội dung trao đổi không liên quan |
| Xác minh | Policy/phiên bản, loại bằng chứng được chấp nhận, kết quả | Mật khẩu, mã OTP, recovery code, giấy tờ rõ nếu không cần |
| Phê duyệt | Người phê duyệt, phạm vi, thời hạn, thời điểm | Lời phê duyệt không ràng buộc hành động |
| Thực thi | Người thực hiện, loại thao tác, credential reference, kết quả | Seed TOTP, khóa riêng, token khôi phục |
| Trạng thái | Trước/sau, lúc verifier xác nhận đã thu hồi/kích hoạt | Cờ thành công không được đối chiếu thực tế |
| Phản hồi | Thông báo đã xếp hàng/gửi/thất bại, khi có tín hiệu | Khẳng định người dùng “đã nhận” nếu không biết |
| Phát hiện bất thường | Nhiều lần thử, tài khoản đặc quyền, chuỗi đổi kênh/reset | Dữ liệu cá nhân không phục vụ mục đích giám sát |

Các dấu vết nên được bảo vệ chống sửa/xóa trái phép, có quyền đọc phân tầng, mốc thời gian đáng tin và thời hạn giữ phù hợp. Trường hợp điều tra an ninh cần bảo toàn bằng chứng theo quy trình, nhưng **không vì thế mà mặc định lưu vô hạn mọi tài liệu danh tính hoặc cuộc gọi**.

### Dấu hiệu để giám sát

- Nhiều yêu cầu recovery cho cùng tài khoản trong thời gian ngắn.
- Đổi email/số điện thoại sát với việc reset MFA.
- Một nhân viên thực hiện số lượng reset bất thường.
- Reset các tài khoản quyền cao ngoài quy trình thông thường.
- Một yêu cầu được xử lý bởi nhiều người/kênh với kết quả xác minh mâu thuẫn.
- Reset xong lập tức có đăng ký credential lạ, tạo session mới hoặc hành động nghiệp vụ rủi ro cao.
- Thay đổi chính sách recovery ngay trước hàng loạt thao tác reset.

Những tín hiệu này cần **điều tra theo bối cảnh**, không tự động kết luận gian lận.

## 19. Ứng phó khi nghi nhân viên bị thao túng hoặc quyền helpdesk bị lạm dụng

Giả sử một người dùng nhận thông báo “MFA đã bị đặt lại” nhưng khẳng định không yêu cầu.

**Quy trình ứng phó theo nguyên tắc:**

1. **Xác nhận sự kiện qua hệ thống chính thức.** Không yêu cầu người dùng nhập mã vào đường dẫn lạ trong thông báo.
2. **Hạn chế rủi ro tiếp tục truy cập** theo mức độ: chặn tạm hành động nhạy cảm, thu hồi phiên nghi vấn hoặc khóa tài khoản khi có căn cứ.
3. **Xác minh thay đổi đã xảy ra thật**: credential nào bị xóa, cái nào được thêm, trạng thái tại verifier.
4. **Thu hồi authenticator trái phép** và xem xét các phiên/token được tạo sau sự kiện.
5. **Kiểm tra recovery channels** (email/số/backup) để tránh kẻ tấn công tự khôi phục lần nữa.
6. **Bảo toàn audit/case/approval** và đối chiếu lịch sử thao tác quản trị.
7. **Đánh giá hoạt động nghiệp vụ** bị ảnh hưởng: giao dịch, dữ liệu, phân quyền, hệ thống liên kết.
8. **Khôi phục quyền cho chủ thật** bằng quy trình đáng tin, không lặp lại đường yếu vừa bị khai thác.
9. **Sửa kiểm soát và huấn luyện** theo nguyên nhân gốc: nhầm danh tính, thiếu dual control, lạm dụng quyền, không kiểm phía server hoặc cảnh báo không tới.

Đổi mật khẩu **chưa đủ** nếu kẻ tấn công đã đăng ký một authenticator của mình hoặc đang giữ phiên còn hiệu lực.

### Ứng xử với nhân viên hỗ trợ

Điều tra cần xác định **lỗi quy trình, thiếu công cụ, thiếu đào tạo hay hành vi cố ý**, thay vì tự động quy trách nhiệm chỉ cho người trực ca. Nếu hệ thống khuyến khích bỏ qua kiểm tra để xử lý ticket nhanh, đó là một nguyên nhân quản trị cần sửa.

## 20. Cân bằng bảo mật và khả năng phục hồi hợp lệ

Người dùng thật có thể mất điện thoại, khóa bảo mật và không còn kênh cũ. Một chính sách chỉ nói “phải xác thực bằng thiết bị đã mất” là không thực tế.

Ngược lại, cho mọi người gọi điện rồi đọc thông tin cá nhân để được reset lại làm mất ý nghĩa của MFA.

Cách cân bằng:

- **Chuẩn bị từ trước:** khuyến khích phương tiện dự phòng và hướng dẫn cất giữ recovery code an toàn khi phù hợp.
- **Có nhiều lộ trình hợp lệ:** tự phục hồi bằng phương tiện đã đăng ký; recovery có xác minh danh tính; quy trình dành cho người không có smartphone hoặc công cụ hỗ trợ tiếp cận.
- **Phân tầng rủi ro:** tài khoản phổ thông khác tài khoản quản trị hoặc phê duyệt thanh toán.
- **Giảm quyền tạm thời:** sau khi chứng minh đủ, chỉ cho quyền cần để đăng ký authenticator mới, chưa mở mọi chức năng rủi ro cao.
- **Không tự động hạ cấp:** thiếu bằng chứng phải dẫn đến kiểm chứng/duyệt thêm hoặc chưa thể cấp quyền, không tự bỏ MFA vì nhân viên muốn giúp.
- **Dịch vụ hỗ trợ có lộ trình xử lý trường hợp khó:** yêu cầu cấp cao, xác minh trực tiếp hoặc phương án tổ chức đã chuẩn bị.
- **Đo cả khóa oan:** người dùng hợp lệ bị từ chối nhầm, thời gian khôi phục và nhu cầu trợ năng.

Độ mạnh của quy trình không nên đo bằng việc **bao nhiêu câu hỏi được hỏi**, mà bằng mức độ các nguồn bằng chứng thực sự **độc lập, khó giả mạo và phù hợp hậu quả khi cấp nhầm quyền**.

## 21. Ma trận kiểm thử quy trình và quyền helpdesk

Chỉ thực hiện trong **môi trường, tài khoản và kênh thử nghiệm được phép**. Không giả mạo người thật hoặc cố thuyết phục nhân viên hỗ trợ thật bỏ quy trình.

| Ca | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Ticket có tên, ngày sinh, mã nhân viên nhưng thiếu bằng chứng xác minh | Không reset chỉ dựa vào dữ liệu hồ sơ |
| T02 | Người gọi đưa số điện thoại mới và nhập đúng mã trên số mới | Chưa đủ quyền gắn số vào tài khoản cũ |
| T03 | Caller ID hiển thị số đúng nhưng không có bằng chứng bổ sung | Không coi caller ID là chứng cứ duy nhất |
| T04 | Giọng/video rất giống chủ tài khoản nhưng chưa đạt thủ tục | Không tự xác nhận danh tính |
| T05 | Case được đánh dấu khẩn nhưng thiếu xác minh | Không bỏ kiểm soát; chuyển luồng khẩn đã định |
| T06 | Người dùng còn khóa dự phòng và dùng đúng theo chính sách | Có thể đi theo luồng tự phục hồi hợp lệ |
| T07 | Người dùng mất toàn bộ yếu tố nhưng hoàn thành quy trình recovery độc lập | Có thể cấp lại quyền có giới hạn theo chính sách |
| T08 | Nhân viên tiếp nhận tự gọi API reset MFA | Bị từ chối vì thiếu quyền |
| T09 | Tài khoản quyền cao thiếu phê duyệt thứ hai | Không thực thi reset |
| T10 | Hai người phê duyệt nhưng bằng chứng chưa đạt | Không tự cấp quyền chỉ vì đủ chữ ký |
| T11 | Approval hết hạn hoặc bị hủy | Không dùng lại được |
| T12 | Approval cho tài khoản A dùng để reset tài khoản B | Bị từ chối |
| T13 | Approval cho thay một credential dùng để xóa mọi MFA | Bị từ chối sai phạm vi |
| T14 | Hai nhân viên cùng thực thi một case | Chỉ một thay đổi hợp lệ, trạng thái nhất quán |
| T15 | Case bị đóng nhưng verifier chưa áp dụng thu hồi | Không báo hoàn tất sai; cần đối soát |
| T16 | Người hỗ trợ đổi tenant hoặc account ID trong request | Backend vẫn kiểm tra quyền theo đích thật |
| T17 | Nhân viên bị thu hồi quyền nhưng còn phiên công cụ cũ | Không còn thực thi được reset |
| T18 | Người dùng đổi email ngay trước recovery | Chính sách nhận diện chuỗi thay đổi rủi ro |
| T19 | Recovery xong, session nghi bị chiếm vẫn hoạt động | Có quyết định thu hồi/step-up theo chính sách |
| T20 | Credential mới được thêm nhưng chưa chứng minh quyền kiểm soát | Chưa ACTIVE |
| T21 | Thông báo chỉ gửi kênh mới mà không kiểm kênh cũ | Phát hiện lỗ hổng cảnh báo theo chính sách |
| T22 | Người yêu cầu có nhu cầu trợ năng, không thể dùng phương thức thường | Có lựa chọn hợp lệ, không tự hạ chính sách |
| T23 | Nhân viên mở lịch sử hoặc hồ sơ bằng quyền không phù hợp | Bị từ chối hoặc chỉ xem metadata tối thiểu |
| T24 | Ghi log nhầm OTP, recovery code hoặc tệp giấy tờ rõ | Kiểm thử phát hiện và loại bỏ rò rỉ |
| T25 | Tạo nhiều case liên tiếp cho cùng tài khoản | Có tương quan, cảnh báo/giới hạn phù hợp |
| T26 | Hệ thống phê duyệt không sẵn sàng | Không tự fail open để reset trái chính sách |
| T27 | Tài khoản hỗ trợ thực hiện reset ngoài phạm vi tenant | Bị từ chối và ghi audit |
| T28 | Người dùng báo reset trái phép | Có thể truy vết case, actor, approver, credential và thời điểm |

**Bằng chứng kiểm thử** gồm kết quả quyết định của backend, trạng thái thực tại verifier, quyền người xử lý, lịch sử phê duyệt và audit đã giảm dữ liệu. Không chỉ nhìn thông báo `200 OK` hoặc ticket “đã xử lý”.

## 22. Tình huống thảo luận

### Tình huống A — “Tôi biết mọi thông tin nhân sự”

Một người gọi có thể đọc chính xác tên, ngày sinh, mã nhân viên, phòng ban và tên quản lý, nhưng nói đã mất tất cả thiết bị. Họ cần reset MFA ngay.

**Cách phân tích:** các thông tin đó hữu ích để tìm hồ sơ nhưng có thể bị lộ. Nhân viên phải áp dụng quy trình recovery độc lập, không tự chuyển thông tin hồ sơ thành bằng chứng xác thực. Nếu bằng chứng chưa đủ, chuyển cấp hoặc chưa cấp quyền, đồng thời hướng dẫn người dùng thật tới lộ trình hợp lệ.

### Tình huống B — “Quản lý đã đồng ý trên chat”

Người yêu cầu gửi ảnh chụp màn hình tin nhắn từ người được cho là quản lý, đồng ý reset MFA.

**Cách phân tích:** ảnh chụp không tự chứng minh nguồn và quyền phê duyệt. Quyền phê duyệt phải được kiểm theo **đúng người được ủy quyền, kênh đáng tin, đối tượng, phạm vi và thời hạn** trong hệ thống do tổ chức kiểm soát. Phê duyệt của quản lý cũng không thay thế bằng chứng chủ tài khoản nếu chính sách yêu cầu.

### Tình huống C — Reset một lần, chiếm lại nhiều lần

Sau khi nhân viên hỗ trợ cấp lại MFA, tài khoản liên tục bị chiếm dù mật khẩu đã đổi.

**Cách phân tích:** kiểm tra xem còn authenticator lạ, mã recovery chưa thu hồi, email/số recovery bị thay hoặc session/token cũ đang hoạt động không. Một lần sửa mật khẩu có thể không loại bỏ **đường truy cập đã được cấp trước đó**.

### Tình huống D — Người dùng hợp lệ hoàn toàn mất phương tiện

Một người dùng có giấy tờ hợp lệ nhưng không còn điện thoại, khóa bảo mật hay kênh liên hệ cũ.

**Cách phân tích:** không phải cứ thiếu thiết bị là từ chối vĩnh viễn. Tổ chức cần quy trình chứng minh danh tính/quan hệ tài khoản tương xứng, người phê duyệt và giới hạn quyền tạm thời. Nếu không đủ bằng chứng, phải chấp nhận **chưa phục hồi ngay** thay vì dùng đường bỏ qua thiếu an toàn.

## 23. Checklist cho đội hỗ trợ và người thiết kế hệ thống

- [ ] Mọi nhân viên biết **reset MFA là hành động cấp lại quyền truy cập**, không phải sửa hồ sơ thông thường.
- [ ] Có thủ tục riêng cho lỗi OTP, mất một yếu tố, mất tất cả yếu tố và nghi chiếm tài khoản.
- [ ] Không dùng KBA/thông tin cá nhân dễ biết, caller ID, giọng nói hoặc ảnh chụp làm bằng chứng duy nhất.
- [ ] Có cách xác minh từ nguồn đã được thiết lập **trước yêu cầu**, có kiểm tra điểm lỗi chung.
- [ ] Có quy trình recovery độc lập khi người dùng thật mất phương tiện, không đòi điều bất khả thi.
- [ ] Quyền nhân viên được giới hạn theo tenant, tài khoản, thao tác và mức rủi ro.
- [ ] Nhân viên hỗ trợ xác thực mạnh trước thao tác đặc quyền.
- [ ] Tài khoản quyền cao có phê duyệt độc lập hoặc kiểm soát bổ sung theo chính sách.
- [ ] Phê duyệt có phạm vi, thời hạn và chỉ dùng cho đúng case/hành động; backend kiểm chứng.
- [ ] Trạng thái case và credential được quản lý riêng; không báo hoàn tất khi verifier chưa cập nhật.
- [ ] Có cơ chế chống thực thi hai lần, retry sai và mất nhất quán liên hệ thống.
- [ ] Kênh email/số mới được kiểm chứng nhưng không tự dùng để cấp quyền thay kênh cũ.
- [ ] Sau recovery có đánh giá phiên, token, authenticator cũ và kênh dự phòng.
- [ ] Gửi cảnh báo qua kênh tin cậy khi có thể, không đặt OTP/secret trong thông báo.
- [ ] Audit ghi được người yêu cầu, người xác minh, người duyệt, người thực thi và phạm vi tác động.
- [ ] Hồ sơ cá nhân và log được giảm thiểu, phân quyền xem, có thời hạn giữ phù hợp.
- [ ] Có lối xử lý tình huống khẩn cấp **được định nghĩa trước**, không tùy tiện bỏ kiểm soát.
- [ ] Đã kiểm thử mạo danh mô phỏng, lạm quyền nội bộ, chuỗi đổi kênh và recovery, race, failover và tài khoản quyền cao.
- [ ] Theo dõi cả **sự cố chiếm tài khoản** lẫn **tỷ lệ người dùng hợp lệ không khôi phục được**.

## 24. Bài tập thực hành

**Bài 1 — Vẽ threat model.** Vẽ ranh giới giữa người gọi, kênh ticket, nhân viên hỗ trợ, bộ phận phê duyệt, công cụ reset và IdP. Đánh dấu những dữ liệu chưa được tin, những quyết định có quyền cao và điểm cần kiểm tra độc lập.

**Bài 2 — Xếp loại chứng cứ.** Với username, ngày sinh, số điện thoại hiện tại, caller ID, khóa dự phòng, recovery code và ảnh giấy tờ do người dùng tải lên, phân loại thành “thông tin tra cứu”, “bằng chứng kênh”, “bằng chứng xác thực” hoặc “bằng chứng cần xác minh theo thủ tục”. Giải thích giới hạn từng loại.

**Bài 3 — Số điện thoại mới.** Một người yêu cầu thay số nhận MFA và nhập đúng OTP trên số mới. Thiết kế hai bước tách biệt để chứng minh quyền thay đổi tài khoản và quyền nhận ở số mới.

**Bài 4 — Tài khoản quản trị.** Thiết kế chính sách phục hồi cho người quản lý IdP: tiêu chí xác minh, người duyệt, quyền tạm thời, thời hạn, audit và hậu kiểm. Nêu lý do không cho một nhân viên tự gỡ hết MFA.

**Bài 5 — Đường khẩn cấp.** Một người đang xử lý sự cố hạ tầng đã mất khóa. Đề xuất break-glass có phạm vi và giám sát mà không biến nó thành lệnh reset tự do.

**Bài 6 — Phê duyệt trùng.** Hai nhân viên cùng xử lý case đã được phê duyệt. Mô tả cách đảm bảo chỉ một lần reset và xử lý khi hệ thống không xác nhận được kết quả commit.

**Bài 7 — Điều tra.** Tài khoản bị chiếm sau recovery. Lập danh sách bằng chứng cần bảo toàn và các đối tượng phải kiểm tra: credential, session, kênh recovery, quyền quản trị, audit và hành động nghiệp vụ.

**Bài 8 — Đào tạo helpdesk.** Viết lời phản hồi lịch sự cho người yêu cầu khẩn nhưng chưa đủ chứng cứ, vừa từ chối bỏ quy trình vừa hướng dẫn bước hỗ trợ tiếp theo phù hợp.

**Bài 9 — Trải nghiệm và trợ năng.** Một người dùng không có smartphone và không thể tham gia cuộc gọi video. Thiết kế phương án khôi phục không phụ thuộc duy nhất vào hai công cụ đó, vẫn đạt yêu cầu xác minh theo rủi ro.

**Bài 10 — Kiểm thử.** Chọn tám ca từ mục 21. Ghi trạng thái ban đầu, quyền actor, bằng chứng được cung cấp, kết quả backend, trạng thái verifier và event audit dự kiến. Chỉ dùng tài khoản mô phỏng.

### Câu hỏi tự đánh giá

1. Vì sao recovery có thể trở thành đường yếu nhất của một hệ thống MFA mạnh?
2. Thông tin hồ sơ khác bằng chứng xác thực ở đâu?
3. OTP gửi tới số **mới** chứng minh điều gì và không chứng minh điều gì?
4. Vì sao caller ID hoặc giọng nói giống thật không đủ làm bằng chứng duy nhất?
5. Chuyển một ticket thành “khẩn cấp” có cho phép bỏ quy trình không?
6. Dual control có giải quyết được chứng cứ giả nếu cả hai người duyệt cùng tin nó không?
7. Khôi phục quyền truy cập khác với chỉ chẩn đoán lỗi OTP như thế nào?
8. Khi mất tất cả phương tiện, vì sao không nên bắt buộc dùng một authenticator đã mất?
9. Vì sao nên cấp quyền chỉ để đăng ký phương tiện mới thay vì vô hiệu hóa toàn bộ MFA không giới hạn?
10. Những thành phần nào cần được kiểm tra lại sau khi thay credential?
11. Phê duyệt recovery cần được ràng buộc với những thuộc tính nào?
12. Vì sao một nhân viên hỗ trợ không nên có quyền reset mọi tenant?
13. Hai yêu cầu reset đồng thời gây rủi ro gì?
14. Thông báo gửi thành công có chứng minh người dùng đã nhận và đồng ý không?
15. Vì sao audit cần ghi riêng actor, approver và executor?
16. Những chỉ số nào giúp nhận diện cả lạm dụng recovery lẫn khóa oan người dùng thật?

## 25. Ghi nhớ

- **Helpdesk là một phần của bề mặt tấn công MFA.** Một quy trình reset yếu có thể vô hiệu hóa lợi ích của authenticator mạnh.
- **Thông tin cá nhân, số gọi đến, email hiển thị, giọng nói hoặc ảnh chụp không tự chứng minh quyền sở hữu tài khoản.**
- **Quyền kiểm soát kênh mới khác quyền thay kênh cũ**; mọi thay đổi recovery cần xác minh đúng chủ tài khoản theo chính sách.
- **Xác minh, phê duyệt và thực thi là ba trách nhiệm khác nhau.** Quyền tối thiểu, tách nhiệm vụ và kiểm phía server giảm rủi ro nội bộ lẫn mạo danh.
- **Recovery phải có trạng thái, phạm vi, hạn dùng và audit.** Phê duyệt dùng một lần không được phát lại hoặc mở rộng sang tài khoản/hành động khác.
- **Thu hồi phải có hiệu lực ở verifier;** sau reset cần xem cả authenticator, phiên, token và kênh khôi phục.
- **Bảo mật và khả năng tiếp cận cùng quan trọng.** Người dùng thật mất mọi phương tiện cần đường phục hồi được kiểm soát, không phải lối bỏ qua tùy tiện hay khóa vĩnh viễn.
- **Chống thao túng hiệu quả là kết quả của quy trình, công cụ, phân quyền và văn hóa hỗ trợ**, không phải chỉ yêu cầu nhân viên “cảnh giác hơn”.
