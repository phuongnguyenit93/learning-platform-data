# Phân biệt yếu tố xác thực, phương tiện xác thực và thông tin xác thực

## 1. Vì sao ba khái niệm này dễ bị nhầm lẫn?

Khi đăng nhập tài khoản, bạn có thể nhập mật khẩu, mở ứng dụng sinh mã, chạm khóa bảo mật, quét vân tay hoặc xác nhận trên điện thoại. Tất cả đều xuất hiện trong quy trình xác thực, nhưng **không đóng cùng một vai trò**:

- **Yếu tố xác thực** cho biết *dựa vào loại bằng chứng nào* để chứng minh một người đang xác thực.
- **Phương tiện xác thực** là *cơ chế, thiết bị hoặc phần mềm cụ thể* mà người đó sử dụng để tạo/cung cấp bằng chứng.
- **Thông tin xác thực** là *dữ liệu dùng để gắn tài khoản với cơ chế xác thực, kiểm tra hoặc chứng minh quyền kiểm soát cơ chế đó*; trong thực tế, thuật ngữ này có nghĩa rộng và nghĩa hẹp cần phân biệt.

Ví dụ, một người mở khóa điện thoại bằng vân tay rồi dùng **passkey** để đăng nhập. Vân tay là đặc điểm sinh trắc, điện thoại có phần cứng/phần mềm quản lý khóa đóng vai trò phương tiện xác thực, khóa riêng và bản ghi thông tin đăng ký khóa công khai liên quan đến thông tin xác thực; chữ ký số gửi đến dịch vụ là **kết quả/bằng chứng của một lần xác thực**, không phải vân tay được gửi cho website.

Nếu gọi cả năm thứ đó là “yếu tố”, người học rất dễ kết luận sai rằng dùng hai mã PIN tức là MFA, có ứng dụng OTP tức là có hai yếu tố, hoặc sở hữu một chứng chỉ số công khai là đủ chứng minh danh tính.

Bài học thuộc chương **Nền tảng xác thực đa yếu tố**, tập trung vào **bảo mật chung**: khái niệm áp dụng cho website, email, ngân hàng, thiết bị cá nhân, hệ thống doanh nghiệp, tài khoản đám mây và cửa ra vào vật lý. Nội dung **không phụ thuộc ngôn ngữ lập trình hay nền tảng công nghệ cụ thể**.

Sau bài học, bạn có thể nhận diện yếu tố, phương tiện, thông tin xác thực và kết quả xác thực trong một tình huống; phân biệt hai bước kiểm tra với hai yếu tố độc lập; đánh giá một phương thức MFA có chống phishing hay không; đồng thời thiết kế quy trình đăng ký, khôi phục và thu hồi an toàn.

## 2. Nhìn toàn cảnh: “Ai?”, “Dựa vào đâu?”, “Dùng cái gì?”, “Đối chiếu điều gì?”

Đặt một tình huống: người dùng tên Mai đăng nhập tài khoản công việc bằng mật khẩu và khóa bảo mật FIDO2. Hệ thống cần trả lời những câu hỏi khác nhau:

| Câu hỏi | Khái niệm | Ví dụ trong tình huống của Mai |
|---|---|---|
| **Ai đang được nhận diện?** | Danh tính/tài khoản (identity/account) | Tài khoản `mai@example.test` |
| **Dựa vào loại bằng chứng gì?** | Yếu tố xác thực (authentication factor) | Điều Mai biết; thứ Mai sở hữu/kiểm soát |
| **Dùng cơ chế nào để chứng minh?** | Phương tiện xác thực (authenticator) | Mật khẩu ghi nhớ; khóa FIDO2 phần cứng |
| **Dữ liệu nào ràng buộc cơ chế với tài khoản?** | Thông tin xác thực/credential | Bộ kiểm tra mật khẩu được lưu an toàn; public key và credential ID đã đăng ký |
| **Bằng chứng nào được gửi trong lần đăng nhập?** | Authenticator output/authentication proof | Mật khẩu Mai nhập; chữ ký số cho một challenge |
| **Ai kiểm tra bằng chứng?** | Bộ phận xác minh (verifier) | Dịch vụ đăng nhập hoặc nhà cung cấp định danh |
| **Sau xác thực, người dùng dùng gì để duy trì phiên?** | Session credential/token | Cookie phiên đăng nhập do hệ thống cấp |

**Phân biệt quan trọng:** Tài khoản/email chỉ giúp hệ thống biết *đang xác thực cho ai*, không tự chứng minh người gửi yêu cầu thực sự là chủ tài khoản. Cookie phiên cho phép tiếp tục sử dụng một phiên đã xác thực; nó **không tự tạo thêm một yếu tố MFA**.

```mermaid
flowchart TD
    U[Người dùng được gắn với tài khoản] --> A[Phương tiện xác thực]
    F[Yếu tố: biết / có / là] --> A
    A --> O[Bằng chứng cho lần xác thực]
    C[Thông tin đăng ký / credential record] --> V[Bộ xác minh]
    O --> V
    V --> D{Kiểm tra thành công?}
    D -- Không --> X[Từ chối / giới hạn thử lại]
    D -- Có --> S[Cấp phiên đăng nhập theo chính sách]
```

Sơ đồ là **mô hình khái niệm**. Một số hệ thống kiểm tra bí mật chung, một số kiểm tra chữ ký bằng khóa công khai, một số thực hiện xác thực qua nhà cung cấp định danh khác. Điều cốt lõi là phải biết dữ liệu nào **bí mật**, dữ liệu nào **công khai**, dữ liệu nào chỉ có tác dụng **cho lần xác thực hiện tại**.

## 3. Định nghĩa chính xác, đồng thời nhận biết cách dùng phổ thông

### 3.1. Yếu tố xác thực — *authentication factor*

Đây là **loại đặc tính/bằng chứng** dựa trên đó việc kiểm tra danh tính được thực hiện. Mô hình phổ biến phân thành:

1. **Điều bạn biết** (*something you know*): mật khẩu, passphrase, PIN.
2. **Thứ bạn sở hữu hoặc kiểm soát** (*something you have*): khóa bảo mật, thiết bị giữ khóa mật mã, ứng dụng sở hữu bí mật OTP, thiết bị nhận mã qua kênh đã đăng ký.
3. **Đặc điểm thuộc về bạn** (*something you are*): vân tay, khuôn mặt, mống mắt hoặc đặc điểm sinh trắc được đo lường.

Một yếu tố là **phân loại về bản chất bằng chứng**, không phải tên thiết bị. Vì thế “điện thoại” không phải một loại yếu tố thứ tư, còn “mã sáu chữ số” là một dạng đầu ra/chứng minh, không phải một loại yếu tố mới.

### 3.2. Phương tiện xác thực — *authenticator*

Theo cách dùng chuẩn hóa trong hệ thống định danh số, authenticator là **thứ người dùng sở hữu/kiểm soát hoặc bí mật mà người dùng nắm giữ, được sử dụng để chứng minh danh tính**. Nó có thể là vật lý hoặc logic:

- Bí mật được ghi nhớ, như password/passphrase (*memorized secret authenticator*).
- Ứng dụng hoặc token phần cứng tạo mã OTP từ bí mật đã đăng ký.
- Khóa bảo mật FIDO2 hoặc bộ xác thực nền tảng trên điện thoại/máy tính giữ khóa mật mã.
- Một thiết bị/kênh out-of-band đã được đăng ký với hệ thống và có cơ chế chứng minh quyền kiểm soát phù hợp.

Trong tiếng Việt, **“phương tiện xác thực”** còn được dùng rộng hơn để chỉ *cách thực hiện*, ví dụ SMS, ứng dụng, khóa bảo mật, trình duyệt, máy quét vân tay. Cách gọi này hữu ích để giải thích, nhưng cần hỏi tiếp: **thực sự đang chứng minh yếu tố nào và bằng chứng được tạo ở đâu?**

Một điện thoại có thể chứa nhiều authenticator: trình quản lý passkey, ứng dụng TOTP, SIM nhận SMS, hoặc một phương thức phê duyệt push. **Một thiết bị vật lý không đương nhiên đồng nghĩa một yếu tố duy nhất**, và nhiều ứng dụng trên cùng điện thoại cũng không đương nhiên tạo nhiều yếu tố độc lập.

### 3.3. Thông tin xác thực — *credential*

**Nghĩa phổ thông:** “Credentials” thường chỉ tên đăng nhập/mật khẩu, khóa truy cập, mã bí mật, chứng chỉ, cặp khóa hoặc dữ liệu được dùng khi đăng nhập. Trong biểu mẫu, “nhập credentials” có thể chỉ đơn giản là nhập password.

**Nghĩa chặt trong hệ thống định danh:** Credential thường là **dữ liệu/bản ghi hoặc cấu trúc có giá trị xác nhận việc ràng buộc một danh tính/tài khoản với một hay nhiều authenticator**, đôi khi kèm thuộc tính khác. Ví dụ bản ghi đăng ký public key của một passkey trong dịch vụ, hoặc chứng chỉ số gắn khóa công khai với một chủ thể theo cơ chế cấp phát và xác minh phù hợp.

Phân biệt hai nghĩa này giúp tránh một lỗi thuật ngữ: **mật khẩu có thể vừa được gọi là “thông tin đăng nhập” trong giao tiếp thường ngày, vừa là “bí mật ghi nhớ” đóng vai trò authenticator trong mô hình chuyên môn**. Ba nhãn “yếu tố – phương tiện – thông tin xác thực” không phải ba hộp luôn loại trừ nhau; chúng mô tả **ba góc nhìn** về một quy trình.

### 3.4. Kết quả/bằng chứng xác thực — *authenticator output*

Đây là giá trị được tạo, lấy ra hoặc trình bày trong **một lần xác thực**:

- Password người dùng nhập vào biểu mẫu.
- Mã TOTP sáu chữ số từ ứng dụng.
- Mã gửi qua kênh xác thực phụ.
- Chữ ký mật mã được tạo bởi khóa riêng cho challenge và ngữ cảnh dịch vụ.

**Không gọi mọi mã OTP là một “yếu tố” riêng.** OTP là một dạng đầu ra; yếu tố nằm ở quyền kiểm soát phương tiện/bí mật sinh hoặc nhận OTP. Tương tự, chữ ký WebAuthn là output; private key được giữ trong authenticator, còn public key đã đăng ký giúp server kiểm tra.

### 3.5. Bộ xác minh — *verifier*

Verifier tiếp nhận hoặc kiểm tra bằng chứng từ authenticator, áp dụng quy tắc xác minh, chống phát lại và giới hạn thử lại. Verifier có thể chính là dịch vụ người dùng truy cập, một dịch vụ đăng nhập trung tâm hoặc một nhà cung cấp danh tính được tích hợp đúng cách.

**Xác thực** (authentication) trả lời “người này có chứng minh được quyền kiểm soát authenticator đã liên kết hay không?”. **Phân quyền** (authorization) trả lời “tài khoản đã xác thực được phép truy cập tài nguyên/hành động nào?”. Xác thực mạnh không tự cho phép mọi quyền.

## 4. Ba nhóm yếu tố cơ bản

| Nhóm | Ví dụ thường gặp | Bằng chứng cốt lõi | Nguy cơ cần lưu ý |
|---|---|---|---|
| **Kiến thức** — điều bạn biết | Password, passphrase, PIN | Chứng minh biết một bí mật | Phishing, đoán mật khẩu, dùng lại mật khẩu, ghi lộ |
| **Sở hữu/kiểm soát** — thứ bạn có | Security key, thiết bị chứa passkey, TOTP token, thẻ thông minh | Chứng minh kiểm soát bí mật/khóa hoặc thiết bị đã đăng ký | Mất cắp, sao chép/xâm nhập thiết bị, chuyển SIM, chiếm kênh |
| **Sinh trắc** — đặc điểm của bạn | Vân tay, nhận diện khuôn mặt, mống mắt | So khớp đặc điểm sinh học với mẫu tham chiếu bằng cảm biến/cơ chế phù hợp | Giả mạo, sai số nhận diện, cưỡng ép, rủi ro riêng tư |

### 4.1. Kiến thức: password và PIN vẫn cùng một yếu tố

Password và mã PIN đều thuộc nhóm **điều bạn biết**. Nếu hệ thống yêu cầu nhập cả mật khẩu lẫn mã PIN tự chọn nhưng không có thiết bị/khóa/sinh trắc độc lập, đây vẫn chỉ là **hai bí mật thuộc cùng một loại yếu tố**. Hai màn hình nhập không biến chúng thành xác thực đa yếu tố.

Điều tương tự thường đúng với các câu hỏi bảo mật (“trường cấp ba của bạn?”, “tên thú cưng?”): chúng vẫn là kiến thức, lại có thể dễ bị đoán hoặc tìm trên mạng xã hội. Không nên xem câu hỏi bảo mật là phương án MFA mạnh.

### 4.2. Sở hữu: phải chứng minh quyền kiểm soát

Một số điện thoại ghi trong hồ sơ chưa chứng minh ai đang sở hữu thiết bị; một địa chỉ email cũng chỉ là định danh/kênh liên lạc cho đến khi có bước chứng minh người dùng kiểm soát kênh tương ứng. Với OTP app, hệ thống dựa vào việc authenticator giữ một bí mật được đăng ký; với khóa FIDO2, hệ thống dựa vào khả năng tạo chữ ký từ private key đã đăng ký.

**Thứ được “có” phải được kiểm tra**, chứ không chỉ là một thuộc tính hồ sơ. Đồng thời, mức độ bảo đảm rất khác nhau giữa SMS, TOTP, phần cứng chống sao chép khóa và các giải pháp đồng bộ hóa khóa.

### 4.3. Sinh trắc: dữ liệu sinh học không phải mật khẩu

Vân tay hoặc khuôn mặt là **đặc điểm tương đối bền vững của một người**. Bạn không thể thay vân tay dễ dàng như đổi password. Do đó giải pháp sinh trắc phải xét sai số so khớp, chống giả mạo cảm biến (*presentation attack detection*), bảo vệ mẫu sinh trắc, quyền riêng tư và quy trình dự phòng khi người dùng không thể xác thực bằng sinh trắc.

Trong nhiều hệ thống hiện đại, sinh trắc được dùng để **mở khóa authenticator cục bộ**, ví dụ mở khóa khóa riêng của passkey trên điện thoại; website không nhận ảnh vân tay của người dùng. Theo hướng dẫn bảo đảm định danh số, không nên coi việc quét sinh trắc từ xa không có cơ chế bảo vệ bổ sung là tương đương một authenticator mật mã mạnh.

### 4.4. “Nơi bạn ở”, địa chỉ IP và hành vi có phải yếu tố thứ tư?

Địa chỉ IP, vị trí GPS, giờ truy cập, thiết bị từng sử dụng, tốc độ gõ phím và tín hiệu bất thường thường là **dữ liệu ngữ cảnh/rủi ro**. Chúng giúp quyết định khi nào cần kiểm tra bổ sung, nhưng **không tự động tạo một yếu tố xác thực độc lập** theo mô hình MFA cổ điển.

Một số thiết kế đánh giá đặc điểm hành vi như dạng sinh trắc hành vi; để được xem là yếu tố trong một chuẩn bảo đảm cụ thể, cần cơ chế nhận diện, chống giả mạo và đánh giá rõ ràng. Chỉ gắn nhãn “behavioral factor” trong giao diện không chứng minh hệ thống đạt MFA theo yêu cầu bảo mật.

## 5. Phương tiện xác thực: cùng yếu tố nhưng sức mạnh khác nhau

Hai phương tiện có thể cùng chứng minh **sở hữu**, nhưng khả năng chống đánh cắp, sao chép, chuyển tiếp và phishing khác nhau rất lớn:

| Phương tiện | Cơ chế | Yếu tố chủ yếu | Đặc điểm/giới hạn |
|---|---|---|---|
| Password/passphrase | Người dùng ghi nhớ bí mật | Kiến thức | Có thể bị lừa nhập vào website giả |
| Ứng dụng TOTP | Giữ bí mật chung, sinh mã theo thời gian | Sở hữu/kiểm soát authenticator | Mã có thể bị chuyển tiếp thời gian thực; phải bảo vệ seed |
| Token OTP phần cứng | Tạo mã từ bí mật/thuật toán đã đăng ký | Sở hữu | Có thể bị mất; mã vẫn có thể bị phishing |
| SMS OTP | Mã được gửi tới số điện thoại đã đăng ký | Quyền kiểm soát kênh/thiết bị nhận | Nguy cơ SIM swap, chuyển số, interception, phishing |
| Phê duyệt push | Ứng dụng đã đăng ký xác nhận challenge | Quyền kiểm soát ứng dụng/thiết bị | Push fatigue, chấp thuận nhầm, nguy cơ khi thiết bị bị chiếm |
| Security key FIDO2 | Ký challenge gắn với website bằng private key | Sở hữu khóa/thiết bị; có thể có xác minh người dùng cục bộ | Chống phishing tốt khi kiểm tra origin/RP ID đúng |
| Passkey trên điện thoại/máy tính | Dùng khóa riêng, WebAuthn; có thể đồng bộ trong hệ sinh thái | Quyền kiểm soát authenticator; có thể thêm PIN/sinh trắc cục bộ | Cần phân biệt có/không user verification và chính sách đồng bộ/khôi phục |
| Thẻ thông minh + PIN | Khóa riêng trên thẻ, PIN mở khóa chức năng ký | Sở hữu + kiến thức khi kiểm soát đúng | Phụ thuộc reader, PKI và xác minh chứng chỉ |
| Quét khuôn mặt/vân tay | So khớp sinh trắc bằng cảm biến | Sinh trắc | Phụ thuộc chống giả mạo, chất lượng sensor, lưu trữ template |

**Không có phương tiện nào tự mang nhãn “MFA” trong mọi cấu hình.** Cùng một khóa bảo mật có thể được dùng chỉ với thao tác chạm (user presence), hoặc yêu cầu thêm PIN/sinh trắc để xác minh người dùng (user verification). Một hệ thống yêu cầu password trước khi dùng khóa có thể có hai yếu tố; một thiết bị xác thực riêng cũng có thể đạt hai yếu tố nếu thực sự kết hợp sở hữu với xác minh người dùng cục bộ theo giao thức và chính sách đã được xác nhận.

**Chạm nút xác nhận trên khóa không đồng nghĩa yếu tố sinh trắc.** Đó thường là bằng chứng có người tương tác với thiết bị (*user presence*), không xác nhận riêng người đó là ai. Phải phân biệt `user presence` với `user verification`.

## 6. Thông tin xác thực: nên hỏi “được lưu ở đâu và dùng để kiểm tra điều gì?”

Trong một quy trình đăng nhập, **không phải mọi dữ liệu liên quan đều là credential theo cùng một nghĩa**. Có dữ liệu nhận dạng tài khoản, dữ liệu ràng buộc một authenticator với tài khoản, bí mật do authenticator giữ, đầu ra dùng trong một lần xác thực, và token duy trì phiên.

### 6.1. Nhận diện các lớp dữ liệu

| Dữ liệu | Vai trò đúng hơn | Có nên công khai? | Tồn tại bao lâu? |
|---|---|---|---|
| Username, số nhân viên, email đăng nhập | **Định danh tài khoản**, dùng để tìm bản ghi | Thường không phải bí mật; vẫn là dữ liệu cá nhân | Theo vòng đời tài khoản |
| Password/passphrase | Bí mật ghi nhớ, thường được gọi là login credential | **Không** | Cho đến khi đổi/thu hồi |
| Password verifier lưu trên máy chủ | Dữ liệu đối chiếu password, thường là salted password hash phù hợp | **Không**; cần chống dò offline khi DB lộ | Theo password hiện tại |
| TOTP shared secret/seed | Bí mật nền của OTP authenticator | **Không**; cả client và verifier phải bảo vệ | Đến khi đổi/gỡ authenticator |
| Mã TOTP sáu chữ số | **Authenticator output** cho lần xác thực | Không công khai; có thời hạn ngắn | Một khoảng thời gian ngắn |
| Public key và credential ID đăng ký cho passkey | Bản ghi **ràng buộc credential với tài khoản** để xác minh chữ ký | Public key không phải bí mật; credential ID là dữ liệu cần bảo vệ riêng tư theo ngữ cảnh | Đến khi gỡ/thu hồi credential |
| Private key của passkey/security key | Bí mật mật mã nằm trong authenticator hoặc kho khóa bảo vệ | **Không** | Theo vòng đời khóa/thiết bị |
| Chữ ký WebAuthn cho một challenge | **Bằng chứng cho một lần xác thực** | Không phải mật khẩu; vẫn phải chống phát lại và xử lý đúng ngữ cảnh | Cho lần xác thực cụ thể |
| Chứng chỉ số X.509 | Credential gắn danh tính/thuộc tính với public key, dựa vào cơ chế tin cậy PKI | Chứng chỉ công khai được; riêng tư tùy thuộc metadata | Theo thời hạn và trạng thái thu hồi |
| Session cookie/bearer token | **Bằng chứng quyền dùng một phiên hoặc gọi API** sau khi được cấp | **Không**, thường cho phép người có token sử dụng quyền | Theo hạn phiên/token, thu hồi |
| Recovery code | Bí mật dự phòng sử dụng để khôi phục | **Không**; thường mỗi mã dùng một lần | Đến khi dùng/đổi/thu hồi |

**Ví dụ đặc biệt quan trọng: chứng chỉ số và khóa riêng.** Một tệp chứng chỉ X.509 chỉ chứa public key và các khẳng định được ký của đơn vị cấp; ai cũng có thể sao chép phần công khai. Để xác thực bằng chứng chỉ theo cơ chế mật mã, người đăng nhập thường phải **chứng minh kiểm soát private key tương ứng**. **Chỉ gửi bản sao chứng chỉ công khai không chứng minh người đó sở hữu khóa riêng.**

### 6.2. Mật khẩu được lưu và kiểm tra như thế nào?

Ở hệ thống thiết kế đúng, máy chủ không cần giữ mật khẩu dạng rõ để so sánh. Nó có thể lưu **password verifier** được tạo bằng hàm băm mật khẩu chuyên dụng có muối riêng và tham số chi phí phù hợp, rồi kiểm tra khi người dùng nhập password.

Nguyên lý:

```text
Người dùng giữ password (bí mật)
           |
           v
Gửi qua kênh được bảo vệ tới verifier
           |
           v
Verifier tính/kiểm tra từ password nhập
so với password verifier đã lưu an toàn
```

Password bản thân là bí mật ghi nhớ; bản ghi trên server là dữ liệu hỗ trợ kiểm chứng. Không nên gọi **salt**, **password hash** và **password** là ba yếu tố khác nhau: cả ba thuộc **cùng một quy trình kiểm chứng yếu tố kiến thức**.

### 6.3. Với TOTP, mã sáu số khác với seed bí mật

Ứng dụng TOTP và verifier được khởi tạo với **bí mật chung**. Ứng dụng sử dụng thuật toán và mốc thời gian để sinh mã có thời hạn ngắn; verifier kiểm tra mã theo bí mật của tài khoản và khoảng thời gian được phép.

```text
Đăng ký:
  Dịch vụ tạo seed bí mật --> ứng dụng TOTP được liên kết
  Dịch vụ lưu seed bằng cơ chế bảo vệ phù hợp

Xác thực:
  Ứng dụng: seed + thời gian --> mã TOTP
  Người dùng nhập mã --> verifier kiểm tra bằng seed đã đăng ký
```

Mã TOTP là output tạm thời, còn seed là bí mật lâu dài cần bảo vệ. Chụp màn hình **QR code đăng ký TOTP** có thể nguy hiểm hơn nhiều so với nhìn thấy một mã TOTP đã hết hạn, vì QR đăng ký thường chứa seed. Không chia sẻ ảnh QR hoặc lưu trong album ảnh được đồng bộ không kiểm soát.

### 6.4. Credential có thể thay đổi mà yếu tố không đổi

Bạn thay mật khẩu cũ bằng mật khẩu mới: loại yếu tố vẫn là **kiến thức**. Bạn thay ứng dụng TOTP bằng khóa bảo mật: loại yếu tố có thể vẫn chứa **sở hữu**, nhưng phương tiện, giao thức, khả năng chống phishing và dữ liệu được đăng ký đã thay đổi. Bạn thu hồi một chứng chỉ và cấp chứng chỉ mới cho cùng private key (nếu policy cho phép): dữ liệu credential thay đổi, không nhất thiết thay đổi cả yếu tố.

Nhờ phân biệt này, ta tránh đánh giá bảo mật chỉ theo số lượng credential: **ba mật khẩu cho một tài khoản vẫn không biến thành ba yếu tố**.

## 7. Vòng đời xác thực: đăng ký, ràng buộc, sử dụng, duy trì phiên và thu hồi

Để hiểu quan hệ giữa ba khái niệm, cần xem **cả vòng đời** chứ không chỉ màn hình nhập OTP.

### 7.1. Đăng ký (*enrollment*) và ràng buộc (*binding*)

Người dùng đã được kiểm tra danh tính theo chính sách dịch vụ và thêm một phương tiện mới, ví dụ khóa bảo mật FIDO2:

1. Dịch vụ yêu cầu người dùng đăng nhập bằng cơ chế đủ tin cậy trước khi thêm authenticator.
2. Khóa tạo hoặc sử dụng cặp khóa thích hợp với dịch vụ, giữ private key trong phạm vi authenticator.
3. Dịch vụ nhận public key, credential ID và thông tin cần thiết để liên kết chúng với tài khoản.
4. Dịch vụ lưu bản ghi ràng buộc, hiển thị danh sách phương tiện đã đăng ký và thông báo khi có thêm phương tiện mới.
5. Người dùng chuẩn bị phương án khôi phục đã được bảo vệ nếu thiết bị mất hoặc hỏng.

Điểm cốt lõi: **có một chiếc khóa chưa đủ để chứng minh nó thuộc tài khoản cụ thể**. Phải có một bước ràng buộc đáng tin cậy giữa authenticator và danh tính/tài khoản. Với TOTP, ràng buộc là đăng ký seed và thường yêu cầu người dùng nhập một mã xác nhận đầu tiên.

### 7.2. Xác thực (*authentication*)

Khi đăng nhập lại, verifier không cần biết “điện thoại màu gì”, mà kiểm tra **bằng chứng phù hợp với authenticator đã đăng ký**:

- Với password: kiểm tra mật khẩu nhập khớp verifier đã lưu.
- Với TOTP: kiểm tra mã sinh từ seed theo thời gian, giới hạn cửa sổ và hạn chế thử lại.
- Với WebAuthn: kiểm tra challenge, chữ ký, RP ID/origin và các thuộc tính giao thức theo policy.
- Với xác thực cục bộ bằng sinh trắc: authenticator tự so khớp và thực hiện hành động được cho phép, chẳng hạn giải phóng quyền sử dụng khóa riêng.

Một lượt xác thực thành công chỉ chứng minh **đúng phạm vi**: verifier nhận được bằng chứng hợp lệ theo cơ chế đã cấu hình. Nó không tự chứng minh người dùng ngoài đời đang có mặt ở địa điểm nào, không bảo đảm thiết bị không nhiễm mã độc và không tự trao quyền quản trị.

### 7.3. Duy trì phiên (*session*)

Sau xác thực, ứng dụng thường cấp cookie phiên hoặc access token. Trong các request tiếp theo, hệ thống có thể kiểm tra token thay vì yêu cầu người dùng thực hiện MFA lại mỗi lần.

Điều này tạo một ranh giới an toàn mới: **người đánh cắp session token có thể chiếm phiên dù không biết password hay OTP**. Vì vậy cần bảo vệ cookie/token, TTL, ràng buộc ngữ cảnh khi thích hợp, kiểm soát CSRF/session fixation và cơ chế hủy phiên. Token duy trì phiên **không phải một yếu tố MFA bổ sung**.

### 7.4. Khôi phục, thay đổi, thu hồi

Người dùng có thể mất điện thoại, reset thiết bị, thay số, quên password hoặc bị khóa ngoài. Hệ thống phải có quy trình:

- Kiểm tra danh tính theo mức rủi ro trước khi thêm phương tiện thay thế.
- Cho phép gỡ authenticator cũ và hủy credential/bản ghi ràng buộc tương ứng.
- Cấp lại recovery codes khi cần; thông báo qua kênh độc lập về thay đổi nhạy cảm.
- Thu hồi session đang mở nếu có dấu hiệu bị chiếm đoạt hoặc theo chính sách.
- Xác minh quy trình khôi phục **không yếu hơn đáng kể** cơ chế MFA chính.

Một hệ thống quảng cáo “bắt buộc MFA” nhưng cho phép tắt MFA chỉ bằng email dễ bị chiếm có thể bị tấn công qua **đường khôi phục**, không cần phá phương tiện xác thực mạnh ban đầu.

## 8. Bảng phân tích tình huống thường gặp

Đọc bảng theo bốn cột: *thao tác*, *yếu tố*, *phương tiện*, *dữ liệu/bằng chứng*. Cột cuối cho biết có nên kết luận là MFA ngay hay không.

| Tình huống | Yếu tố liên quan | Phương tiện | Credential / output đáng chú ý | Có chắc là MFA? |
|---|---|---|---|---|
| Nhập username và password | Kiến thức | Bí mật ghi nhớ | Account ID + password được nhập | **Không**: username không là yếu tố |
| Nhập password rồi PIN riêng | Kiến thức + kiến thức | Hai bí mật ghi nhớ | Password, PIN | **Không**: cùng một loại yếu tố |
| Nhập password và trả lời câu hỏi bảo mật | Kiến thức + kiến thức | Bí mật ghi nhớ/câu trả lời | Password, câu trả lời | **Không** |
| Password + mã TOTP từ app đã đăng ký | Kiến thức + sở hữu/kiểm soát | Password và OTP authenticator | Password; mã tạm sinh từ seed | **Thường có**, nếu thiết kế và ràng buộc đúng |
| Password + SMS OTP đến số đã đăng ký | Kiến thức + quyền kiểm soát kênh nhận | Password và thiết bị/kênh SMS | Password; OTP tạm | **Thường được dùng như hai yếu tố**, nhưng an toàn hạn chế |
| Chỉ nhập mã TOTP, không thêm gì khác | Sở hữu/kiểm soát một authenticator | OTP app/token | Mã TOTP | **Không tự động** thành MFA |
| Password + link trong email cùng tài khoản | Có thể bị phụ thuộc chung | Password và quyền truy cập mailbox | Password; link/token tạm | **Không được mặc định kết luận** hai yếu tố độc lập |
| Hai ứng dụng TOTP trên cùng điện thoại | Hai authenticator thuộc cùng loại sở hữu | Hai ứng dụng/seed | Hai mã TOTP | **Không tự động** tạo hai loại yếu tố |
| Security key chạm để ký, không PIN/sinh trắc | Sở hữu/kiểm soát khóa | FIDO2 key | Chữ ký challenge | Có thể là **một yếu tố**, dù chống phishing tốt |
| Security key + PIN cục bộ đúng policy | Sở hữu + kiến thức | Khóa mật mã có user verification | Chữ ký; PIN không gửi website | Có thể là **MFA authenticator** |
| Passkey với sinh trắc cục bộ | Sở hữu khóa + sinh trắc theo policy UV | Authenticator nền tảng/FIDO2 | Chữ ký; mẫu vân tay không gửi server | Có thể thỏa **MFA**, tùy UV, cơ chế và bảo đảm |
| Mở khóa điện thoại bằng khuôn mặt để đọc tin nhắn | Sinh trắc cục bộ, quyền nhận SMS theo kênh | Cảm biến điện thoại + ứng dụng SMS | Biometric match; SMS | **Không mặc định** hai yếu tố độc lập cho website |
| Thẻ thông minh + PIN | Sở hữu + kiến thức | Smart card + reader | Private key ký challenge; cert | **Có thể**, nếu PIN thực sự kích hoạt thẻ |
| Đăng nhập từ IP quen thuộc | Không chứng minh yếu tố mới | Risk engine/nhận diện thiết bị | IP, geolocation, cookie | **Không** |
| Dùng cookie phiên đã cấp sau MFA | Không có bước chứng minh yếu tố mới ở request đó | Session mechanism | Session token/cookie | **Không phải một lần MFA mới** |

**Cách đọc “có thể”:** Kết luận MFA đòi hỏi thiết kế thực sự kiểm tra các yếu tố cần thiết và đáp ứng chính sách bảo đảm. Một sản phẩm có chữ “passkey”, “push”, “Face ID” hay “certificate” trong quảng cáo **chưa đủ** để xác định độ mạnh xác thực của toàn hệ thống.

## 9. Khi nào hai bước thật sự tạo thành hai yếu tố?

### 9.1. Số bước khác số yếu tố

```text
Password + PIN:
  2 bước nhập --> 2 bí mật được biết --> 1 LOẠI yếu tố (kiến thức)

Password + TOTP app:
  2 bước --> kiến thức + kiểm soát authenticator sở hữu
           --> 2 LOẠI yếu tố, nếu được ràng buộc/kiểm tra đúng
```

Đây là phép thử căn bản của **multi-factor authentication (MFA)**: hệ thống phải dựa trên **ít nhất hai loại yếu tố khác nhau**, hoặc một authenticator đa yếu tố được thiết kế để kiểm tra chúng theo giao thức và chính sách.

### 9.2. Hai yếu tố cũng phải chống được rủi ro phụ thuộc chung

Password và TOTP có thể thuộc hai loại yếu tố, nhưng nếu cả password và seed OTP đều được giữ trong một kho không được bảo vệ phù hợp, việc chiếm một điểm lưu trữ có thể khiến kẻ tấn công lấy cả hai. Vì vậy, **khác loại yếu tố** là điều kiện phân loại, còn **tính độc lập khi bị xâm nhập** là một đặc tính bảo mật thực tế cần đánh giá thêm.

Ví dụ khác:

- Nếu điện thoại bị chiếm quyền điều khiển và một ứng dụng có thể truy cập cả password lẫn OTP seed, ranh giới bảo vệ bị suy yếu.
- Nếu người dùng nhận OTP SMS và email trên cùng thiết bị, kẻ tấn công chiếm thiết bị/tài khoản có thể đọc cả hai kênh.
- Nếu cùng một quản trị viên có thể tự gỡ mọi yếu tố MFA không cần kiểm tra độc lập, chính sách có điểm yếu ở quyền quản trị hoặc quy trình khôi phục.

Điều này **không có nghĩa** cứ dùng password và TOTP trên cùng một điện thoại là “không phải MFA” trong mọi chuẩn. Cần phân biệt **phân loại yếu tố theo cơ chế** với **mức chống chịu trước kịch bản chiếm thiết bị**.

### 9.3. Multi-step authentication khác MFA

**Multi-step**: nhiều màn hình hoặc kiểm tra nối tiếp, có thể vẫn dùng một yếu tố. **MFA**: kiểm tra ít nhất hai loại yếu tố phù hợp. **2FA**: trường hợp MFA có hai yếu tố. **Step-up authentication**: yêu cầu chứng minh bổ sung ở một thời điểm nhạy cảm (đổi mật khẩu, chuyển tiền, cấp quyền cao).

Đừng dùng “đã qua nhiều bước” làm bằng chứng hệ thống đã MFA. Một vòng CAPTCHA, email OTP và xác nhận điều khoản có thể tăng số bước, nhưng CAPTCHA chủ yếu chống bot và xác nhận điều khoản không chứng minh yếu tố xác thực mới.

### 9.4. Passwordless không đồng nghĩa “không xác thực”

**Passwordless** nghĩa là người dùng không phải nhập password của tài khoản cho lần đăng nhập đó. Nó vẫn có thể dùng authenticator mật mã, challenge, xác minh người dùng cục bộ và policy bảo đảm. Có hệ thống passwordless chỉ kiểm tra một yếu tố, có hệ thống dùng authenticator đa yếu tố.

Không kết luận passwordless yếu hơn hoặc mạnh hơn MFA chỉ từ tên gọi. Phải xét **phương tiện**, **giao thức**, **user verification**, **khả năng chống phishing** và **quy trình khôi phục**.

## 10. Ví dụ đi sâu: passkey, FIDO2 và WebAuthn

**FIDO2/WebAuthn** giúp minh họa rõ ràng nhất sự khác nhau giữa phương tiện và thông tin xác thực. Một website đã đăng ký một cặp khóa gắn với dịch vụ cụ thể; authenticator dùng private key để ký challenge, còn website dùng public key đã liên kết với tài khoản để xác minh.

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant Site as Dịch vụ
    participant Browser as Trình duyệt
    participant Auth as Authenticator
    User->>Site: Yêu cầu đăng nhập
    Site-->>Browser: Challenge + thông tin dịch vụ
    Browser->>Auth: Yêu cầu ký theo RP ID/origin
    Auth->>User: Yêu cầu chạm / PIN / sinh trắc tùy policy
    User-->>Auth: Thực hiện xác minh cục bộ
    Auth-->>Browser: Assertion + chữ ký số
    Browser-->>Site: Gửi bằng chứng
    Site->>Site: Kiểm tra challenge, origin, RP ID, chữ ký và chính sách
    Site-->>User: Cho phép hoặc từ chối đăng nhập
```

Trong mô hình này:

| Khái niệm | Đối tượng tương ứng |
|---|---|
| Yếu tố sở hữu/kiểm soát | Quyền sử dụng authenticator giữ khóa mật mã |
| Yếu tố kiến thức hoặc sinh trắc (nếu bắt buộc) | PIN hoặc so khớp sinh trắc **tại authenticator** |
| Phương tiện xác thực | Hardware security key, điện thoại hoặc bộ xác thực nền tảng |
| Credential trong bản ghi dịch vụ | Public key, credential ID và dữ liệu đăng ký liên quan |
| Bí mật mật mã | Private key do authenticator quản lý |
| Authenticator output | Chữ ký và dữ liệu assertion cho challenge |
| Kết quả xác thực | Verifier kiểm tra hợp lệ rồi quyết định phiên đăng nhập |

### 10.1. Vì sao WebAuthn có khả năng chống phishing?

Trong triển khai đúng, bằng chứng được ràng buộc với **tên định danh dịch vụ (RP ID) và origin hợp lệ**. Một website giả mạo ở tên miền khác không thể đơn giản yêu cầu authenticator ký như website thật rồi chuyển tiếp kết quả để đăng nhập vào website thật. Khác với OTP sáu chữ số, chữ ký được tạo cho challenge và ngữ cảnh bên nhận xác định.

Khả năng chống phishing **không có nghĩa mọi rủi ro đều biến mất**. Thiết bị bị chiếm quyền, quy trình đăng ký khóa mới bị lợi dụng, cookie phiên bị đánh cắp hoặc tài khoản được khôi phục bằng kênh yếu vẫn có thể gây mất tài khoản.

### 10.2. User presence khác user verification

- **User presence (UP):** thiết bị biết rằng có người vừa tương tác, thường là chạm nút trên security key. Không nhất thiết xác minh đó là chủ sở hữu.
- **User verification (UV):** authenticator xác minh người dùng cục bộ, ví dụ PIN/biometric, theo chính sách. Với WebAuthn, dịch vụ có thể yêu cầu UV và kiểm tra kết quả.
- **Multi-factor cryptographic authenticator:** có thể kết hợp việc kiểm soát khóa/thiết bị với một bước kích hoạt kiến thức/sinh trắc thực sự. Cần kiểm tra cách authenticator và dịch vụ áp dụng policy, không suy từ biểu tượng trên màn hình.

Vì vậy, “khóa FIDO2” **không mặc định là hai yếu tố**, nhưng có thể là một phương tiện xác thực chống phishing mạnh ngay cả khi chỉ dùng yếu tố sở hữu. Nếu khóa yêu cầu PIN/sinh trắc theo đúng thiết kế, việc dùng nó có thể đáp ứng yêu cầu MFA của dịch vụ.

### 10.3. Passkey đồng bộ và passkey gắn thiết bị

Một số passkey được đồng bộ trong hệ sinh thái của nhà cung cấp, một số được bảo vệ để không xuất khóa khỏi thiết bị theo cách thông thường. Cả hai có thể dùng giao thức WebAuthn chống phishing, nhưng **mô hình kiểm soát khóa, phục hồi tài khoản và khả năng sao chép/đồng bộ khác nhau**.

Đối với dịch vụ yêu cầu bảo đảm cao, cần xem chính sách về nguồn gốc authenticator, độ tin cậy của bộ đồng bộ, khả năng khóa riêng bị xuất, quá trình khôi phục hệ sinh thái và yêu cầu user verification. Không đánh đồng “passkey được đồng bộ” với “password gửi lên máy chủ”: giao thức chứng minh vẫn khác, nhưng hệ thống quản lý và khôi phục khóa đóng vai trò quan trọng trong mô hình rủi ro.

## 11. OTP, SMS và push: ba phương thức không cùng mức bảo đảm

Nhiều hệ thống triển khai MFA bằng mã một lần vì dễ sử dụng trên thiết bị phổ biến. Tuy nhiên, *mã một lần* chỉ giải quyết một phần vấn đề **mã cũ bị dùng lại**, không tự chống website giả mạo hoặc kẻ tấn công chuyển tiếp mã ngay khi người dùng nhập.

### 11.1. TOTP và HOTP

- **HOTP**: mã dùng một lần được tính từ bí mật chung và **bộ đếm**.
- **TOTP**: mã được tính từ bí mật chung và **thời gian**, thường hiển thị theo chu kỳ ngắn.
- Cả hai đều đòi hỏi verifier và authenticator giữ bí mật chung phù hợp, bảo vệ đăng ký/seed và kiểm soát số lần đoán mã.
- TOTP cần xét sai lệch đồng hồ, cửa sổ kiểm tra hợp lý và hạn chế **phát lại cùng mã trong khoảng thời gian hiệu lực** theo thiết kế.

Trong cả hai trường hợp, người dùng thường **nhìn thấy một chuỗi số**. Dãy số đó **không chính là phương tiện xác thực**; phương tiện là ứng dụng hoặc token giữ bí mật để tạo ra nó. Dãy số không phải “yếu tố thứ tư” gọi là *điều bạn nhập*.

### 11.2. SMS OTP: kiểm tra quyền kiểm soát kênh liên lạc

SMS OTP thường được gửi đến số đã đăng ký. Đây là một **kênh phụ** tiện dụng nhưng có nguy cơ:

- **SIM swap/port-out**: kẻ tấn công chiếm quyền nhận tin nhắn của số điện thoại.
- Lộ mã trên màn hình khóa, bản sao lưu, tin nhắn chuyển tiếp hoặc thiết bị bị đánh cắp.
- Website giả yêu cầu người dùng nhập mã rồi **chuyển tiếp ngay** tới website thật.
- Phụ thuộc sóng di động, roaming, đường đi tin nhắn và nhà mạng.

SMS OTP có thể bổ sung bảo vệ so với chỉ dùng password, nhưng **không phải phương thức chống phishing**. Trong những chính sách bảo đảm cao, kênh điện thoại/SMS thường có các hạn chế và yêu cầu đánh giá bổ sung; không nên chọn chỉ vì người dùng quen nhận mã.

### 11.3. Push approval: “Đồng ý” chưa chắc là một quyết định có hiểu biết

Một ứng dụng có thể gửi thông báo “Bạn có đang đăng nhập không?”. Nếu bị yêu cầu liên tục, người dùng có thể vô tình chấp nhận (*MFA fatigue/push bombing*). Thiết kế tốt hơn có thể dùng number matching, thông tin dịch vụ và vị trí gần đúng, giới hạn số yêu cầu, cảnh báo giao dịch bất thường và báo cáo từ chối.

Tuy nhiên, **number matching không tự biến push thành phishing-resistant**. Nếu kẻ tấn công thuyết phục nạn nhân đọc/chọn số trong một phiên giả mạo, nguy cơ vẫn tồn tại. Cơ chế chống phishing cần ràng buộc bằng chứng với đúng dịch vụ và ngữ cảnh, như xác thực mật mã theo origin trong WebAuthn.

### 11.4. Không tự ghi mã OTP ra log

Verifier cần giới hạn thử sai, từ chối phát lại, hết hạn và bảo vệ bí mật sinh OTP. Người vận hành không nên lưu mã OTP, seed, link khôi phục hoặc raw Authorization headers trong log hỗ trợ khách hàng. Nếu người dùng báo mất điện thoại, phải kích hoạt quy trình thay authenticator, **không yêu cầu họ đọc mã OTP hiện tại cho nhân viên hỗ trợ**.

## 12. Sinh trắc: yếu tố thuộc con người, phương tiện là cảm biến và bộ kiểm tra

Một nhầm lẫn phổ biến là gọi “cảm biến vân tay” là *yếu tố xác thực*. Thực ra:

| Đối tượng | Phân loại hợp lý |
|---|---|
| Đặc điểm vân tay của người dùng | **Yếu tố sinh trắc** |
| Cảm biến vân tay trên điện thoại | Thiết bị thu nhận sinh trắc, một bộ phận của cơ chế |
| Phần mềm/bộ xử lý so khớp sinh trắc | Thành phần xác minh người dùng cục bộ |
| Mẫu tham chiếu/template được bảo vệ | Dữ liệu tham chiếu nhạy cảm, không phải một “yếu tố mới” |
| Kết quả “đã xác minh người dùng” trong authenticator | Quyết định cục bộ có thể cho phép dùng khóa |
| Chữ ký số từ khóa riêng sau khi mở khóa | Bằng chứng mật mã gửi đến verifier từ xa |

**Tại sao phải phân biệt?** Khi điện thoại xác minh khuôn mặt rồi sử dụng passkey, website có thể chỉ nhận assertion WebAuthn với tín hiệu user verification, chứ không giữ ảnh khuôn mặt hoặc mẫu tham chiếu sinh trắc. Tách vai trò này giảm việc chia sẻ dữ liệu sinh trắc không cần thiết.

### 12.1. Sinh trắc là phép so khớp có sai số

Khác password có thể so sánh theo dữ liệu rời rạc, nhận dạng sinh trắc thường có **ngưỡng so khớp**:

- **False accept**: chấp nhận một người không đúng.
- **False reject**: từ chối người hợp lệ.
- **Presentation attack**: dùng hình ảnh, bản in, mẫu giả hoặc cách trình bày giả trước cảm biến.
- **Presentation attack detection (PAD)**: cơ chế giảm khả năng chấp nhận dữ liệu giả mạo.

Mức ngưỡng, chất lượng cảm biến, điều kiện ánh sáng, tổn thương ngón tay và các yếu tố môi trường ảnh hưởng trải nghiệm và an toàn. Không có giải pháp sinh trắc nào bảo đảm tuyệt đối “không bao giờ nhầm”.

### 12.2. Dữ liệu sinh trắc khó thay thế

Nếu password lộ, bạn đổi password. Nếu mẫu sinh trắc bị lộ, người dùng không thể đơn giản “đổi vân tay” như thay mật khẩu. Vì thế cần tối thiểu hóa dữ liệu, bảo vệ template, giới hạn mục đích xử lý, chính sách lưu giữ/xóa phù hợp, và tránh sao chép dữ liệu sinh trắc giữa nhiều dịch vụ khi không cần.

Đối với nhiều ứng dụng, phương án phù hợp là **xác minh sinh trắc ngay trên thiết bị**, để thiết bị giữ mẫu tham chiếu và chỉ cho phép authenticator sử dụng khóa sau khi xác minh thành công. Chính sách vẫn phải có **phương án thay thế** cho người dùng không thể hoặc không muốn sử dụng sinh trắc.

### 12.3. Sinh trắc và PIN dự phòng

Trên thiết bị, người dùng có thể mở khóa passkey bằng vân tay **hoặc** PIN. Đây thường là **hai đường thay thế cho bước user verification cục bộ**, không có nghĩa trong một lần đăng nhập cả PIN lẫn vân tay đều được kiểm tra. Muốn biết phiên đó sử dụng những yếu tố nào, phải xem đường xác thực thực tế và yêu cầu của verifier.

Vì vậy, câu “điện thoại có Face ID và PIN nên mặc định ba yếu tố” là sai. Đếm các tính năng sẵn có không giống đếm các yếu tố **đã được kiểm tra**.

## 13. Các mối đe dọa khác nhau nhắm vào những lớp khác nhau

Một mô hình có thể đòi hỏi hai yếu tố nhưng vẫn bị tấn công qua cách xử lý credential, thiết bị, kênh truyền hoặc session. Hiểu ba lớp sẽ chỉ ra **đường tấn công thực sự**.

| Kịch bản | Thành phần bị nhắm đến | Vì sao MFA có thể chưa đủ? | Biện pháp ưu tiên |
|---|---|---|---|
| Trang đăng nhập giả lấy password | Bí mật kiến thức | Password có thể bị lừa nhập | Phishing-resistant authenticator, cảnh báo URL và password hygiene |
| Trang giả chuyển tiếp mã TOTP | Authenticator output | OTP có thể được dùng ngay khi còn hiệu lực | WebAuthn/FIDO2 có ràng buộc origin |
| SIM swap | Kênh nhận SMS | Người khác nhận được mã gửi đến số | Giảm phụ thuộc SMS, bảo vệ quy trình thay số |
| Kẻ tấn công gửi liên tục yêu cầu push | Phương tiện push và hành vi người dùng | Người dùng có thể bấm đồng ý nhầm | Giới hạn push, number matching, thông báo rõ, phương thức mạnh hơn |
| Malware kiểm soát thiết bị | Thiết bị chứa authenticator hoặc session | Có thể điều khiển thao tác, đọc dữ liệu hoặc đánh cắp phiên | Bảo vệ endpoint, cập nhật, cô lập khóa, theo dõi bất thường |
| Lộ database password verifiers | Thông tin đối chiếu của server | Password yếu có thể bị dò offline | Password hashing phù hợp, salt riêng, chính sách password |
| Lộ seed TOTP | Bí mật nền của OTP authenticator | Kẻ tấn công có thể tự sinh mã | Bảo vệ seed lúc đăng ký/lưu trữ, thu hồi và đăng ký lại |
| Đánh cắp session cookie | Phiên sau xác thực | Không cần thực hiện MFA lại để dùng phiên bị chiếm | Session security, TTL, phát hiện/thu hồi phiên |
| Chiếm đường khôi phục tài khoản | Enrollment/recovery | Có thể thêm authenticator của kẻ tấn công | Xác minh lại, cảnh báo, thời gian chờ/risk review |
| Lạm dụng quyền nhân viên hỗ trợ | Quy trình quản trị credential | Có thể gỡ hoặc thay phương tiện mà không đủ kiểm tra | Phân quyền, hai người phê duyệt khi cần, audit |

### 13.1. Phishing-resistant không đồng nghĩa “không thể bị đánh cắp tài khoản”

MFA chống phishing được thiết kế để ngăn người dùng vô tình trình bằng chứng **có thể sử dụng trên website thật** cho website giả. Đây là thuộc tính của **giao thức xác thực và cách kiểm tra ngữ cảnh**, không đơn thuần là có mã ngắn hạn hoặc một ứng dụng trên điện thoại.

Hệ thống vẫn cần chống chiếm phiên, bảo vệ enrollment/recovery, giới hạn đặc quyền và phát hiện giao dịch bất thường. Một phương thức MFA mạnh chỉ là **một lớp** trong bảo mật truy cập.

### 13.2. Hai mã độc lập không giải quyết được điểm lỗi chung

Nếu kẻ tấn công kiểm soát mailbox dùng làm phương án recovery, họ có thể không cần biết TOTP seed để chiếm tài khoản. Nếu cùng một tài khoản quản trị IdP có thể tắt MFA cho mọi user, việc thêm MFA cho từng user không giải quyết nguy cơ của chính tài khoản quản trị đó.

Vì thế, đánh giá MFA cần xem **toàn bộ hành trình xác thực và khôi phục**, không chỉ màn hình đăng nhập hiện tại.

## 14. Chọn phương tiện theo mức rủi ro, không chỉ theo số lớp

Lựa chọn MFA nên bắt đầu từ **tài sản được bảo vệ**, **kịch bản tấn công** và **khả năng sử dụng thực tế**. Ví dụ một tài khoản mạng xã hội cá nhân và tài khoản quản trị hệ thống tài chính có thể cần chính sách khác nhau.

| Bối cảnh | Yêu cầu nên cân nhắc | Phương tiện tham khảo | Lý do |
|---|---|---|---|
| Tài khoản cá nhân phổ thông | Dễ triển khai, giảm rủi ro password lộ, có recovery | TOTP app; passkey nếu hỗ trợ | Mạnh hơn password đơn lẻ; passkey có thể chống phishing tốt |
| Email chính dùng để khôi phục tài khoản khác | Bảo vệ khỏi phishing và chiếm phiên | Passkey/FIDO2 với UV theo chính sách | Mailbox là điểm khôi phục nhiều dịch vụ |
| Tài khoản quản trị doanh nghiệp | Khả năng chống phishing, thiết bị/khóa được quản lý, audit | Security key, smart card, passkey theo assurance policy | Giảm nguy cơ credential phishing của tài khoản đặc quyền |
| Giao dịch tài chính quan trọng | Xác thực mạnh và liên kết với hành động/giao dịch | Phương thức mật mã và xác nhận giao dịch theo chuẩn áp dụng | Đăng nhập thành công không đồng nghĩa phê duyệt mọi giao dịch |
| Nhân viên ở khu vực kết nối yếu | Có thể xác thực khi không có SMS roaming | TOTP offline, security key hoặc passkey phù hợp | Giảm phụ thuộc vào tin nhắn |
| Người dùng có nhu cầu tiếp cận đặc biệt | Có lựa chọn thay thế cho sinh trắc/thiết bị cụ thể | Hơn một phương tiện đã duyệt, recovery an toàn | Tránh khóa người dùng hợp lệ khỏi dịch vụ |

### 14.1. Độ bảo đảm xác thực không phải phép cộng đơn giản

Trong các khung tiêu chuẩn như **NIST SP 800-63B**, mức bảo đảm xác thực không chỉ dựa trên số yếu tố. Cần xét đặc tính authenticator, ràng buộc với tài khoản, chống phát lại, verifier, bảo vệ bí mật, hành vi session và các yêu cầu của cấp bảo đảm tương ứng.

Không nên tự gắn nhãn “đạt cấp cao nhất” cho một giải pháp chỉ vì nó dùng sinh trắc và điện thoại. Cần đánh giá theo **bản tiêu chuẩn và phiên bản cụ thể** mà tổ chức áp dụng, cùng bằng chứng kỹ thuật và vận hành tương ứng.

### 14.2. Đăng ký hai phương tiện dự phòng

Trong hệ thống cho phép, có thể đăng ký **hai khóa bảo mật riêng** hoặc một khóa và một passkey đáng tin cậy, cất phương tiện dự phòng an toàn. Điều này tăng khả năng khôi phục khi thiết bị chính hỏng.

Nhưng **hai phương tiện được đăng ký không đồng nghĩa mỗi lần đăng nhập đã sử dụng hai yếu tố**. Chúng có thể là hai lựa chọn **thay thế nhau**. Khi chính sách yêu cầu hai yếu tố trong một lần xác thực, verifier phải kiểm tra đúng điều kiện đó.

### 14.3. Quyền riêng tư và tính dễ sử dụng là yêu cầu bảo mật

Nếu MFA quá khó sử dụng, người dùng có thể giữ backup codes trên giấy dán màn hình, chia sẻ thiết bị hay tìm đường tắt qua hỗ trợ. Một hệ thống hiệu quả cần hướng dẫn rõ, hỗ trợ người không thể dùng một loại sinh trắc, chọn phương án dự phòng hợp lệ và cung cấp cảnh báo khi phương tiện bị thay đổi.

Mục tiêu là bảo vệ tài khoản **và** giúp chủ tài khoản hợp pháp tiếp tục làm việc, không phải tối đa hóa số màn hình xác nhận.

## 15. Xác thực, xác minh danh tính, SSO và phân quyền là các bước khác nhau

### 15.1. Xác minh danh tính lúc đăng ký khác xác thực lúc đăng nhập

**Identity proofing** có thể kiểm tra giấy tờ, hồ sơ hoặc quy trình nhận diện để xác lập tài khoản ban đầu. **Authentication** kiểm tra người đăng nhập hiện tại kiểm soát authenticator gắn với tài khoản đó. Một người có thể hoàn tất MFA nhưng tài khoản ban đầu được tạo bằng thông tin giả; MFA không tự chứng minh dữ liệu đăng ký là thật.

### 15.2. SSO/federation không tự nói lên số yếu tố đã kiểm tra

Trong **Single Sign-On (SSO)**, một nhà cung cấp danh tính (IdP) có thể xác thực người dùng rồi gửi assertion/token để các ứng dụng tin cậy. Ứng dụng nhận không nhất thiết trực tiếp xem password hoặc TOTP.

Muốn biết phiên đó có đáp ứng yêu cầu MFA hay không, hệ thống cần chính sách tin cậy và **thông tin về bối cảnh/phương thức xác thực** được truyền qua giao thức thích hợp (ví dụ các khai báo `amr`/`acr` khi chúng được định nghĩa và dùng đúng). Không suy ra “SSO = MFA”, hoặc “đăng nhập bằng tài khoản mạng xã hội = đã xác thực hai yếu tố”.

### 15.3. Xác thực mạnh không thay thế phân quyền

Đăng nhập bằng passkey có bảo đảm cao chỉ cho biết tài khoản đã chứng minh quyền kiểm soát authenticator theo quy tắc. Quyền đọc hồ sơ, chuyển tiền, xóa dữ liệu hoặc điều hành hệ thống vẫn cần **authorization** riêng.

Một số hành động nhạy cảm còn cần **step-up authentication**, xác nhận giao dịch hoặc người phê duyệt thứ hai. Đó là chính sách dành cho hành động, không phải lý do để người dùng phải thực hiện toàn bộ MFA lại cho mọi thao tác bình thường.

### 15.4. Đăng nhập qua cookie cũ không phải một xác thực mới

Nếu người dùng đăng nhập qua MFA vào buổi sáng và còn cookie phiên đến buổi chiều, một request lúc chiều có thể được chấp nhận **mà không có bước yếu tố mới tại thời điểm đó**. Hệ thống có thể xem phiên vẫn đạt mức bảo đảm theo chính sách thời gian/reauthentication; nhưng không nên mô tả request đó là “đã quét sinh trắc lần nữa”.

Đánh giá an toàn cần biết lúc nào phiên được xác thực, bằng phương pháp gì, yêu cầu xác thực lại sau bao lâu và cách xử lý khi token bị đánh cắp hoặc authenticator bị thu hồi.

## 16. Bốn tình huống thực tế: cùng ngôn ngữ phân tích cho mọi hệ thống

### Tình huống A — Đăng nhập tài khoản email

Người dùng nhập địa chỉ email và password, sau đó mở ứng dụng TOTP trên điện thoại để lấy mã sáu số.

| Thành phần | Xác định |
|---|---|
| Danh tính/tài khoản | Địa chỉ email và bản ghi tài khoản |
| Yếu tố 1 | Kiến thức: password |
| Phương tiện 1 | Bí mật ghi nhớ |
| Yếu tố 2 | Quyền kiểm soát ứng dụng/token TOTP đã đăng ký |
| Phương tiện 2 | Ứng dụng TOTP trên thiết bị |
| Credential/bí mật nền | Password/verifier tương ứng; seed TOTP |
| Output hiện tại | Password đã nhập và mã TOTP hiện tại |
| Kết quả | Verifier kiểm tra hai chứng minh, cấp phiên nếu hợp lệ |

Đây là ví dụ điển hình của MFA hai yếu tố, **nếu** cả hai cơ chế được liên kết đúng tài khoản và chính sách ngăn bỏ qua TOTP. Việc một kẻ lừa đảo hỏi mật khẩu và mã sáu số cùng lúc vẫn có thể dẫn đến chiếm tài khoản; do vậy có hai yếu tố **không đồng nghĩa chống phishing hoàn toàn**.

### Tình huống B — Mở cửa khu vực hạn chế

Nhân viên quẹt thẻ ra vào (thẻ được cấp riêng, có cơ chế xác minh mà hệ thống tin cậy), sau đó nhập PIN cá nhân:

- **Danh tính:** hồ sơ nhân viên gắn với thẻ đã cấp.
- **Yếu tố sở hữu:** thẻ/khóa vật lý được kiểm tra, không chỉ số ID in trên thẻ.
- **Yếu tố kiến thức:** PIN bí mật.
- **Phương tiện:** đầu đọc thẻ và bàn phím; thẻ là authenticator sở hữu, PIN là bí mật ghi nhớ.
- **Credential/dữ liệu ràng buộc:** bản ghi thẻ hoặc khóa với nhân viên; dữ liệu xác minh PIN.
- **Output:** phản hồi/proof từ thẻ và giá trị PIN được trình cho bộ kiểm tra.

Nếu đầu đọc chỉ chấp nhận **mã thẻ dễ sao chép** hoặc có nút thoát mở cửa không kiểm soát, mức an toàn thực tế sẽ thấp hơn kỳ vọng. Điều này minh họa **cơ chế kiểm chứng và khả năng sao chép** quan trọng hơn việc màn hình hiển thị “2FA”.

### Tình huống C — Đăng nhập hệ thống doanh nghiệp bằng passkey

Nhân viên chọn tài khoản, đặt ngón tay lên cảm biến của máy tính và dùng passkey đã đăng ký. Trình duyệt gửi assertion WebAuthn để IdP xác minh.

- **Yếu tố:** quyền kiểm soát authenticator giữ khóa, cộng với sinh trắc cục bộ khi user verification được yêu cầu và thực hiện.
- **Phương tiện:** bộ xác thực nền tảng của thiết bị, cảm biến và kho khóa bảo vệ.
- **Credential:** thông tin đăng ký public key/credential ID và cặp khóa tương ứng.
- **Output:** chữ ký mật mã cho challenge và các thuộc tính giao thức.
- **Không nên nói:** “Website giữ vân tay”, “email là yếu tố thứ hai”, hoặc “chữ ký là password mới”.

Nếu sau đó IdP cấp token đăng nhập cho ba ứng dụng nội bộ qua SSO, không có nghĩa mỗi ứng dụng đã trực tiếp kiểm tra vân tay. Chúng dựa vào **quan hệ tin cậy và assertion của IdP** cùng chính sách xác thực phù hợp.

### Tình huống D — Chuyển tiền trên ứng dụng tài chính

Người dùng đã đăng nhập bằng password và một OTP. Sau đó ứng dụng yêu cầu xác nhận chuyển khoản 50 triệu đồng cho người nhận mới.

Phải phân biệt **xác thực tài khoản** với **phê duyệt giao dịch cụ thể**. Một nút “Đồng ý” không hiển thị số tiền/người nhận có thể bị lợi dụng để chấp thuận hành động khác với mong muốn người dùng. Chính sách bảo vệ giao dịch có thể yêu cầu bước xác minh bổ sung được **gắn với nội dung giao dịch** và hiển thị rõ người nhận, số tiền, loại hành động.

Thực hiện step-up hoặc ký giao dịch theo chuẩn áp dụng không tự tạo yếu tố mới nếu chỉ lặp lại cùng một bí mật. Nó có thể tăng bảo đảm cho **hành động** nhờ ràng buộc ngữ cảnh và xác nhận đúng giao dịch. Đừng đồng nhất “đăng nhập đã MFA” với “mọi khoản chuyển tiền đã được người dùng phê duyệt”.

## 17. Một quy trình năm câu hỏi để phân loại mọi giải pháp xác thực

Khi gặp một sản phẩm mang nhãn “MFA”, “2-step verification”, “biometric login”, “passkey” hoặc “secure token”, đừng kết luận ngay. Hãy hỏi theo thứ tự:

### Câu 1 — Ai được liên kết với phương tiện?

Tài khoản/danh tính đã được xác lập và ràng buộc với thiết bị, seed, khóa hoặc bí mật như thế nào? Có thể thêm phương tiện mới chỉ bằng đường khôi phục yếu hay không?

### Câu 2 — Bằng chứng thuộc nhóm yếu tố nào?

Bạn đang chứng minh **biết bí mật**, **kiểm soát authenticator/khóa/thiết bị**, **đặc điểm sinh trắc**, hay chỉ cung cấp **ngữ cảnh rủi ro** như IP/vị trí? Nếu có hai bước, chúng có thật sự thuộc hai nhóm khác nhau không?

### Câu 3 — Phương tiện nào tạo hoặc tiếp nhận bằng chứng?

Password được nhớ ở đâu? Seed OTP do ứng dụng nào giữ? Private key nằm trong phần cứng hay kho đồng bộ? Cảm biến và bước user verification ở đâu? Yêu cầu trả lời này giúp phát hiện một điểm lưu trữ có thể làm lộ nhiều cơ chế cùng lúc.

### Câu 4 — Verifier kiểm tra dữ liệu nào?

Mã OTP tạm? Chữ ký gắn với challenge và origin? Dữ liệu đối chiếu password? Chỉ một cờ “approved” trong ứng dụng? Hệ thống có giới hạn thử lại, từ chối phát lại, kiểm tra đúng tên miền và đánh giá được kết quả không?

### Câu 5 — Mất hoặc bị chiếm phương tiện thì sao?

Ai có quyền reset MFA? Có tài khoản quản trị, nhân viên hỗ trợ hoặc mailbox khôi phục là đường tắt không? Session đang mở có bị thu hồi? Có phương án dự phòng cho người dùng hợp lệ nhưng không làm suy giảm toàn bộ mức bảo đảm không?

Một câu trả lời vững chắc cần mô tả **cả năm lớp**. Nếu chỉ trả lời “có mã sáu số”, bạn mới biết một phần đầu ra xác thực, chưa hiểu hệ thống MFA.

### Sơ đồ quyết định nhanh

```mermaid
flowchart TD
    A[Hệ thống có hai hoặc nhiều bước?] --> B{Mỗi bước kiểm tra điều gì?}
    B -->|Chỉ nhiều bí mật kiến thức| C[Không phải MFA chỉ vì nhiều bước]
    B -->|Kiến thức + sở hữu/sinh trắc| D[Ứng viên MFA: kiểm tra ràng buộc và độc lập]
    B -->|Chỉ IP/vị trí/CAPTCHA| E[Không có yếu tố xác thực mới]
    B -->|Một authenticator mật mã có UV| F[Kiểm tra chính sách và thuộc tính MFA authenticator]
    D --> G{Verifier thực sự bắt buộc và kiểm chứng đúng?}
    F --> G
    G -- Không --> H[Không đủ cơ sở kết luận MFA]
    G -- Có --> I[Đánh giá tiếp phishing resistance, recovery, session]
```

## 18. Những phát biểu sai phổ biến

| Phát biểu | Sai ở đâu? | Cách diễn đạt đúng |
|---|---|---|
| “Tên đăng nhập và mật khẩu là hai yếu tố” | Username thường là định danh, không phải bằng chứng | Một password thường chỉ chứng minh yếu tố kiến thức |
| “Password + PIN chắc chắn là 2FA” | Cả hai là bí mật ghi nhớ | Hai bước, nhưng cùng nhóm kiến thức |
| “Có mã OTP thì đã MFA” | OTP chỉ là output; chưa biết các yếu tố khác | Phải xác định authenticator và yêu cầu toàn phiên |
| “Hai ứng dụng bảo mật là hai yếu tố” | Hai ứng dụng có thể cùng chứng minh sở hữu | Đếm theo loại yếu tố và bằng chứng thực tế |
| “Có điện thoại nghĩa là đã xác minh sở hữu” | Đăng ký số hoặc tên thiết bị chưa chứng minh kiểm soát | Cần cơ chế challenge/response hoặc chứng minh kênh đã liên kết |
| “Vân tay được gửi lên mọi website” | Nhiều passkey dùng sinh trắc chỉ để mở khóa cục bộ | Website nhận assertion/chữ ký, không cần ảnh vân tay |
| “Chỉ cần chứng chỉ công khai là đăng nhập được” | Public cert có thể bị sao chép | Phải chứng minh quyền kiểm soát private key theo giao thức |
| “OTP chống phishing vì chỉ có hiệu lực 30 giây” | Kẻ lừa đảo có thể chuyển tiếp ngay | Phishing resistance cần ràng buộc bằng chứng với dịch vụ/ngữ cảnh |
| “Chạm security key là đã quét sinh trắc” | User presence không phải user verification | Phân biệt chạm nút, PIN và biometric |
| “Đăng nhập passkey lúc nào cũng là MFA” | Phụ thuộc policy UV và thiết kế authenticator | Xác định thực sự đã kiểm tra những yếu tố nào |
| “MFA mạnh thì không thể mất tài khoản” | Session, recovery và endpoint vẫn có thể bị chiếm | MFA là một phần của bảo vệ truy cập |
| “IP quen thuộc là yếu tố sở hữu” | IP là ngữ cảnh, có thể dùng chung/giả mạo/đổi | Dùng để đánh giá rủi ro, không mặc định tính là yếu tố |
| “Cookie được cấp sau MFA là yếu tố thứ ba” | Cookie duy trì phiên, không xác minh một yếu tố mới | Bảo vệ cookie như session credential |
| “Sở hữu hai khóa dự phòng nghĩa là luôn dùng hai yếu tố” | Hai khóa có thể chỉ là phương án thay thế | Xem authenticator nào thực sự được sử dụng trong phiên |
| “SSO mặc định đã MFA” | SSO mô tả đăng nhập liên kết, không nói số yếu tố | Kiểm tra IdP policy và assertion phù hợp |

**Mẹo nhận diện:** Khi nghe “phương tiện thứ hai”, hãy hỏi *nó chứng minh điều gì khác so với phương tiện thứ nhất?* Khi nghe “thông tin xác thực”, hãy hỏi *đó là bí mật, bản ghi liên kết, output một lần hay token phiên?*

## 19. Bài tập tự kiểm tra kèm hướng giải

### Bài 1 — Password và câu hỏi bảo mật

**Tình huống:** Website yêu cầu password và tên trường tiểu học của người dùng.

**Câu hỏi:** Có hai yếu tố không?

**Đáp án:** Không. Cả hai đều là thông tin người dùng **biết**. Hơn nữa, câu trả lời có thể bị suy đoán hoặc thu thập từ mạng xã hội. Đây là ví dụ “hai câu hỏi” không tạo MFA.

### Bài 2 — Nhận diện OTP seed và mã OTP

**Tình huống:** Khi đăng ký TOTP, website đưa một QR code; sau đó app hiển thị mã sáu chữ số mỗi chu kỳ.

**Câu hỏi:** Dữ liệu nào cần bảo vệ lâu dài? Mã nào là output?

**Đáp án:** QR đăng ký thường chứa **seed bí mật** — dữ liệu lâu dài cần bảo vệ chặt. Mã sáu số là **authenticator output** ngắn hạn. Lộ seed có thể cho phép tạo nhiều mã tiếp theo; lộ một mã hết hạn không có cùng tác động.

### Bài 3 — Security key và PIN

**Tình huống:** Một người chạm khóa FIDO2 để đăng nhập; phiên khác lại phải nhập PIN trên thiết bị trước khi chạm.

**Câu hỏi:** Hai phiên có chắc cùng số yếu tố?

**Đáp án:** Không. Chạm thường thể hiện **user presence**; PIN có thể cung cấp **user verification** thuộc kiến thức để kích hoạt khóa. Cần xem authenticator, chính sách verifier và thuộc tính kiểm tra thực sự của từng phiên.

### Bài 4 — Chứng chỉ số

**Tình huống:** Một nhân viên gửi file chứng chỉ công khai của mình cho hệ thống và khẳng định đã chứng minh danh tính.

**Câu hỏi:** Đã đủ chưa?

**Đáp án:** Chưa. Chứng chỉ công khai giúp xác nhận liên kết danh tính và public key theo PKI, nhưng không chứng minh người gửi **kiểm soát private key**. Giao thức xác thực cần challenge/chữ ký hoặc bằng chứng sở hữu khóa tương ứng.

### Bài 5 — Mật khẩu, SMS và đổi SIM

**Tình huống:** Tài khoản sử dụng password + SMS OTP; số điện thoại bị chuyển SIM sang kẻ tấn công.

**Câu hỏi:** Yếu tố nào bị suy yếu?

**Đáp án:** Kênh dùng để chứng minh **quyền kiểm soát số/thiết bị nhận SMS** bị chiếm. Password vẫn thuộc yếu tố kiến thức, nhưng nếu password cũng lộ, cơ chế bổ sung có thể bị vượt qua. Cần bảo vệ quy trình chuyển số, phục hồi và cân nhắc phương thức chống phishing mạnh hơn.

### Bài 6 — Passkey trên điện thoại

**Tình huống:** Người dùng quét vân tay trên điện thoại rồi trình duyệt gửi chữ ký WebAuthn.

**Câu hỏi:** Website nhận vân tay hay chữ ký? Thiết bị nào là authenticator?

**Đáp án:** Website thông thường nhận **assertion/chữ ký WebAuthn**, không cần nhận mẫu vân tay. Bộ xác thực nền tảng trên điện thoại giữ khóa và có thể xác minh vân tay cục bộ. Credential record ở website chứa dữ liệu đăng ký như public key/credential ID.

### Bài 7 — Hai địa chỉ email dự phòng

**Tình huống:** Một dịch vụ gửi hai link vào hai hộp thư đều được truy cập từ cùng một tài khoản tổng hợp.

**Câu hỏi:** Có thể gọi chắc chắn là MFA hai yếu tố không?

**Đáp án:** Không. Hai đường nhận email chưa chứng minh hai **loại yếu tố độc lập**; cả hai có thể phụ thuộc cùng một đăng nhập hoặc cùng một thiết bị. Cần xem phương thức đăng nhập vào mailbox và ranh giới kiểm soát thật sự.

### Bài 8 — MFA rồi mất cookie phiên

**Tình huống:** Người dùng vừa hoàn tất password + TOTP. Malware đánh cắp cookie phiên.

**Câu hỏi:** Kẻ tấn công có nhất thiết cần biết password và OTP để gửi request tiếp không?

**Đáp án:** Không nhất thiết. Bearer session cookie có thể cho phép dùng **phiên đã được xác thực** đến khi hết hạn/thu hồi hoặc khi chính sách yêu cầu xác thực lại. Đây là rủi ro session security, không phải “thêm yếu tố thứ ba”.

### Bài 9 — Nhận diện tín hiệu rủi ro

**Tình huống:** Hệ thống nói “đăng nhập từ đúng thành phố và đúng Wi-Fi nên đã có thêm hai yếu tố”.

**Câu hỏi:** Có chính xác không?

**Đáp án:** Không. Thành phố và Wi-Fi/IP là **ngữ cảnh** có thể hỗ trợ risk assessment, nhưng không mặc định được tính là hai yếu tố MFA theo ba nhóm cơ bản.

### Bài 10 — Đăng ký và khôi phục

**Tình huống:** Tài khoản bảo vệ bằng security key, nhưng nhân viên hỗ trợ có thể bỏ qua mọi bước bằng cách nhận một email yêu cầu reset.

**Câu hỏi:** Điểm yếu nằm ở đâu?

**Đáp án:** Quy trình **recovery và thay đổi credential/authenticator** yếu hơn đường xác thực chính. Cần xác minh danh tính phù hợp, audit, thông báo, quy tắc phê duyệt và hạn chế khả năng cấp lại authenticator trái phép.

### Bài 11 — Thay thế và đồng thời

**Tình huống:** Một tài khoản có hai passkey được đăng ký và người dùng mỗi lần chỉ dùng một trong hai.

**Câu hỏi:** Có phải đã dùng hai yếu tố vì có hai passkey?

**Đáp án:** Không. Hai passkey được đăng ký là hai **phương tiện có thể thay thế nhau**. Việc một lần xác thực có đạt MFA hay không phụ thuộc chính **passkey được sử dụng**, user verification và chính sách kiểm tra, không phải số lượng passkey trong danh sách.

### Bài 12 — Xác thực so với phân quyền

**Tình huống:** Nhân viên dùng smart card + PIN đăng nhập thành công nhưng không có quyền duyệt thanh toán.

**Câu hỏi:** Đây là lỗi MFA hay lỗi phân quyền?

**Đáp án:** Không nhất thiết có lỗi nào. Xác thực xác định quyền kiểm soát danh tính đã đăng ký; **phân quyền** quyết định được duyệt thanh toán hay không. Một đăng nhập hợp lệ không tự cấp mọi quyền.

## 20. Checklist kiểm tra một giải pháp MFA

Hãy dùng danh sách này khi học, đánh giá một sản phẩm hoặc xem xét chính sách đăng nhập của tổ chức:

- [ ] Đã phân biệt rõ **tài khoản/danh tính** với bằng chứng xác thực; không tính username thành yếu tố.
- [ ] Với mỗi bước, đã xác định nó thuộc nhóm **kiến thức, sở hữu/kiểm soát hay sinh trắc**.
- [ ] Đã liệt kê **phương tiện thực sự** (password, TOTP app, SMS, security key, passkey, smart card, cảm biến) thay vì chỉ ghi “mã xác thực”.
- [ ] Đã xác định **credential/bản ghi ràng buộc** và **bí mật nền** nằm ở đâu, ai được kiểm soát và cách chúng được bảo vệ.
- [ ] Đã phân biệt **authenticator output tạm thời** (OTP, chữ ký) với seed/private key hoặc bản ghi credential lâu dài.
- [ ] Không tuyên bố MFA chỉ vì có hai màn hình, hai PIN hoặc hai phương tiện cùng chứng minh một loại yếu tố.
- [ ] Đã kiểm tra **tính phụ thuộc chung**: hai cơ chế có thể bị chiếm từ cùng một kho, thiết bị, mailbox hoặc nhân viên hỗ trợ không?
- [ ] Đã kiểm tra liệu phương thức có **phishing-resistant** hay chỉ dựa trên mã có thể nhập/chuyển tiếp.
- [ ] Với passkey/security key, đã phân biệt **user presence** và **user verification**.
- [ ] Với sinh trắc, đã cân nhắc PAD, sai số so khớp, quyền riêng tư, lưu trữ mẫu và lựa chọn thay thế.
- [ ] Với SMS/push, đã đánh giá SIM swap, push fatigue, phishing và đường khôi phục.
- [ ] Quy trình **đăng ký, thêm, gỡ, thay và thu hồi authenticator** có xác minh và audit phù hợp.
- [ ] Các phương án backup/recovery không vô hiệu hóa chính sách MFA chính.
- [ ] Session cookie/access token được bảo vệ; xác định thời gian sống và khi nào cần reauthentication.
- [ ] SSO/IdP truyền và kiểm tra đúng **bối cảnh xác thực** theo yêu cầu, không mặc định SSO đồng nghĩa MFA.
- [ ] Các hành động có rủi ro cao được phân quyền và có thể yêu cầu step-up/transaction confirmation riêng.
- [ ] Có phương án sử dụng được cho người mất thiết bị, người khuyết tật hoặc người không thể dùng sinh trắc.
- [ ] Mức bảo đảm được đánh giá theo **tiêu chuẩn, threat model và phiên bản thực tế**, không theo khẩu hiệu sản phẩm.

## 21. Bảng thuật ngữ ngắn để ghi nhớ

| Thuật ngữ | Diễn giải một câu | Điều không nên nhầm |
|---|---|---|
| **Identity/account** | Chủ thể hoặc bản ghi tài khoản mà hệ thống đang xử lý | Username không tự chứng minh danh tính |
| **Identification/identifier** | Việc chỉ ra tài khoản/định danh, như email hoặc user ID | Không đồng nghĩa authentication |
| **Authentication factor** | Loại bằng chứng: biết, có/kiểm soát, là | Không phải tên thiết bị hay số màn hình |
| **Authenticator** | Cơ chế/bí mật/thiết bị dùng để chứng minh quyền kiểm soát khi xác thực | Không nhất thiết một thiết bị = một yếu tố |
| **Credential** | Dữ liệu/bản ghi ràng buộc danh tính với authenticator theo nghĩa chặt; thông tin đăng nhập theo nghĩa rộng | Không phải mọi dữ liệu liên quan đều là credential theo một nghĩa |
| **Secret / private key** | Vật liệu bí mật phải bảo vệ khỏi người không có quyền | Không công khai như public key/certificate |
| **Authenticator output** | Mã/chữ ký/bằng chứng trình bày trong lần xác thực | Không đồng nghĩa seed/khóa gốc |
| **Verifier** | Thành phần kiểm tra bằng chứng và quy tắc xác thực | Không mặc định cấp mọi quyền |
| **Enrollment/binding** | Đăng ký và gắn authenticator với tài khoản | Sở hữu thiết bị chưa đủ nếu chưa đăng ký đúng |
| **MFA / 2FA** | Xác thực nhiều yếu tố; 2FA là trường hợp hai yếu tố | Khác multi-step |
| **User presence (UP)** | Có tương tác vật lý/tín hiệu hiện diện với authenticator | Không tự xác minh đúng người |
| **User verification (UV)** | Authenticator xác minh người dùng cục bộ, như PIN/biometric | Không đồng nghĩa website nhận PIN/mẫu sinh trắc |
| **Phishing resistance** | Bằng chứng khó sử dụng qua website giả mạo khác ngữ cảnh | Không tự được tạo bởi TOTP/SMS ngắn hạn |
| **Session credential/token** | Giá trị duy trì quyền dùng một phiên hoặc gọi API | Không phải yếu tố mới |
| **Step-up authentication** | Xác minh bổ sung khi ngữ cảnh hoặc hành động tăng rủi ro | Không nhất thiết một loại yếu tố mới |
| **Authorization** | Quyết định hành động/tài nguyên nào tài khoản được phép truy cập | Khác xác thực |
| **Recovery** | Quy trình khôi phục quyền truy cập và thay/gỡ authenticator | Không nên là đường vòng bỏ qua bảo mật |

### Công thức ghi nhớ

```text
YẾU TỐ         = loại bằng chứng được yêu cầu
PHƯƠNG TIỆN    = cơ chế tạo/cung cấp bằng chứng
THÔNG TIN      = dữ liệu liên kết, lưu trữ hoặc dùng kiểm chứng
  XÁC THỰC       (credential có nghĩa rộng/hẹp tùy ngữ cảnh)
ĐẦU RA         = bằng chứng cho lần đăng nhập cụ thể
VERIFIER       = thành phần kiểm tra đầu ra theo credential đã đăng ký
SESSION        = quyền tiếp tục dùng phiên sau khi xác thực thành công
```

Ví dụ ngắn nhất: **sở hữu** là yếu tố; **khóa FIDO2** là phương tiện; **public key/credential ID đã đăng ký** là dữ liệu liên kết; **private key** là bí mật do authenticator kiểm soát; **chữ ký challenge** là output; **cookie** là phương tiện duy trì phiên, không phải yếu tố mới.

## 22. Tài liệu tham khảo và định hướng học tiếp

Các nguồn sau hữu ích khi cần đối chiếu định nghĩa chính thức hoặc triển khai một hệ thống cụ thể. Nội dung bài trình bày nguyên tắc độc lập nền tảng; từng bộ tiêu chuẩn có thể dùng thuật ngữ và tiêu chí assurance chi tiết khác nhau.

- [NIST — Digital Identity Guidelines, SP 800-63](https://pages.nist.gov/800-63-4/): khung định danh số, xác minh danh tính, xác thực và liên kết/federation; xem đúng phiên bản tài liệu tổ chức áp dụng.
- [NIST — SP 800-63B, Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): khái niệm factor, authenticator, credential, lifecycle, phishing resistance và session.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): giao thức public-key credential, challenge, RP ID, origin, user presence và user verification. Bản Working Draft/Recommendation có thể khác nhau theo thời điểm; cần dùng bản được hệ thống áp dụng.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): giới thiệu passkey, xác thực bằng khóa mật mã và các mô hình sử dụng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): các lựa chọn MFA, mối đe dọa, đăng ký và khôi phục.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): quy trình xác thực, reauthentication và cơ chế bảo vệ liên quan.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ phiên sau đăng nhập, cookie/token và logout/thu hồi.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): thuật toán OTP dựa trên bộ đếm.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): thuật toán OTP dựa trên thời gian.

Khi nghiên cứu tiêu chuẩn, nên chú ý các thuật ngữ **authenticator**, **credential**, **authenticator output**, **phishing-resistant**, **authentication assurance** và **session**, vì cách dùng từ “thông tin xác thực” trong giao tiếp thường ngày đôi khi bao phủ nhiều khái niệm khác nhau. Không suy diễn mức bảo đảm của một sản phẩm chỉ từ một thuật ngữ trên trang quảng cáo.

**Kết luận:** Muốn hiểu MFA đúng bản chất, hãy phân biệt ba câu hỏi: **dựa trên yếu tố nào**, **sử dụng phương tiện nào** và **dữ liệu/bằng chứng xác thực nào được đăng ký, giữ bí mật hoặc trình bày**. Sau đó kiểm tra hệ thống có thực sự xác minh các yếu tố khác nhau không, có chống phishing không, và liệu khôi phục hay phiên đăng nhập có tạo đường vòng hay không. Phân biệt chính xác những lớp này giúp đánh giá một giải pháp xác thực bằng cơ chế thực tế, thay vì chỉ đếm mã số, thiết bị hoặc số bước trên màn hình.
