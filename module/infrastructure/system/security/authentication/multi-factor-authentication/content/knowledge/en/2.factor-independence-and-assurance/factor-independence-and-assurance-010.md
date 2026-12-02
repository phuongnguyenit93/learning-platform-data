# Phương tiện đa yếu tố và việc kết hợp nhiều phương tiện độc lập

## 1. Vấn đề: nhiều bước xác thực chưa chắc tạo ra nhiều lớp bảo vệ độc lập

Giả sử có hai cách đăng nhập vào một hệ thống quan trọng:

- **Cách A:** nhập mật khẩu trên máy tính, sau đó nhập mã từ ứng dụng xác thực trên điện thoại.
- **Cách B:** dùng một khóa bảo mật đã đăng ký, mở khóa bằng PIN hoặc sinh trắc học ngay trên thiết bị rồi xác nhận yêu cầu đăng nhập bằng mật mã.

Cách A dùng **hai phương tiện xác thực**: một bí mật ghi nhớ và một phương tiện tạo mã. Cách B có thể dùng **một phương tiện xác thực đa yếu tố**: khóa mật mã được kiểm soát bằng một yếu tố kích hoạt, chẳng hạn PIN hoặc sinh trắc học. Cả hai có thể đáp ứng yêu cầu xác thực đa yếu tố trong thiết kế thích hợp; không phải cứ có hai ứng dụng hay hai màn hình thì mạnh hơn một thiết bị xác thực được thiết kế tốt.

Bây giờ xét thêm tình huống: người dùng lưu mật khẩu và bí mật tạo mã TOTP trong cùng một kho dữ liệu, mở bằng cùng một phương thức yếu. Hệ thống vẫn *trông như* hỏi mật khẩu rồi mã OTP, nhưng kẻ tấn công chiếm được kho đó có thể lấy cả hai. **Hai loại yếu tố theo định nghĩa chưa chắc tương ứng với hai điểm thất bại độc lập trong thực tế.**

Bài học này thuộc chương **Tính độc lập và mức bảo đảm xác thực** của chủ đề xác thực đa yếu tố (MFA) trong bảo mật nói chung. Nội dung không phụ thuộc vào hệ điều hành, ứng dụng, dịch vụ danh tính hay ngôn ngữ lập trình cụ thể.

**Sau bài học, bạn có thể:**

1. Phân biệt **yếu tố xác thực**, **phương tiện xác thực (authenticator)**, **thiết bị**, **kênh** và **bên xác minh**.
2. Giải thích sự khác nhau giữa **kết hợp nhiều phương tiện đơn yếu tố** và **một phương tiện đa yếu tố**.
3. Phân tích tính độc lập về loại yếu tố, bí mật/khóa, môi trường bị chiếm quyền và đường khôi phục.
4. Nhận diện tổ hợp bảo mật yếu dù có hai hoặc nhiều bước, và tránh đếm hai phương tiện cùng loại thành MFA.
5. Lựa chọn tổ hợp phù hợp cho tài khoản phổ thông, dữ liệu nhạy cảm và tài khoản đặc quyền.
6. Giải thích mối quan hệ giữa phương tiện xác thực, khả năng chống phishing và **mức bảo đảm xác thực**.
7. Kiểm tra chính sách đăng ký, sử dụng, dự phòng, thay thế và thu hồi phương tiện.

## 2. Thuật ngữ cốt lõi: một yếu tố không đồng nghĩa một phương tiện

Trong bảo mật danh tính, cần tách các lớp sau:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Yếu tố xác thực (authentication factor)** | Bằng chứng dựa trên loại thuộc tính nào? | Điều biết, điều có/kiểm soát, đặc điểm sinh trắc học. |
| **Phương tiện xác thực (authenticator)** | Công cụ/bí mật nào tạo ra hoặc cung cấp bằng chứng xác thực? | Mật khẩu, ứng dụng TOTP đã đăng ký, khóa bảo mật, passkey. |
| **Thiết bị (device)** | Phần cứng/môi trường nào chứa hoặc sử dụng phương tiện? | Điện thoại, laptop, khóa USB/NFC, thẻ thông minh. |
| **Kênh xác thực (channel)** | Thông tin/thử thách được truyền qua con đường nào? | Trình duyệt, mạng di động, ứng dụng xác thực, giao thức mật mã. |
| **Bên xác minh (verifier)** | Thành phần nào kiểm tra bằng chứng và quyết định chấp nhận? | Dịch vụ danh tính hoặc máy chủ xác thực. |
| **Relying party (RP)** | Ứng dụng/dịch vụ dựa vào kết quả xác thực để cấp quyền truy cập? | Cổng công việc, email, dịch vụ tài chính. |
| **Yếu tố kích hoạt (activation factor)** | Điều gì cho phép sử dụng một phương tiện đã được kiểm soát? | PIN hoặc sinh trắc học mở khóa việc dùng khóa riêng. |
| **Mức bảo đảm xác thực (authentication assurance)** | Mức tin cậy nào đạt được theo yêu cầu và phương pháp kiểm soát cụ thể? | Mức AAL theo NIST và các tiêu chí tương ứng. |

Ba nhóm yếu tố thường gặp là:

- **Knowledge – điều bạn biết:** mật khẩu, passphrase, PIN.
- **Possession – điều bạn có/kiểm soát:** một authenticator giữ khóa/bí mật, khóa bảo mật phần cứng, thiết bị có phương tiện được đăng ký.
- **Inherence – đặc điểm sinh trắc học:** vân tay, khuôn mặt, đặc điểm sinh học được kiểm tra theo thiết kế phù hợp.

Một **điện thoại** có thể chứa nhiều thứ: mật khẩu được lưu, ứng dụng sinh TOTP, khóa mật mã của passkey, cảm biến sinh trắc học. Nhưng không được suy ra rằng chỉ vì có ba chức năng trên một điện thoại thì hệ thống luôn nhận được ba yếu tố độc lập. Phải xét **bằng chứng mà bên xác minh thực sự kiểm tra** và **cách chúng được bảo vệ**.

### Tại sao gọi là “phương tiện”?

Một phương tiện là cơ chế thực tế để tạo bằng chứng. Ví dụ **mã TOTP sáu chữ số** được nhìn thấy trên màn hình là *đầu ra* của một phương tiện giữ bí mật TOTP. Nó không phải một thiết bị độc lập hay một yếu tố mới chỉ vì người dùng đọc và gõ lại con số.

Tương tự, một **mã dự phòng** do hệ thống phát ra không trở thành “khóa bảo mật thứ hai” chỉ vì người dùng cất nó ở túi khác. Phân loại yếu tố phải dựa vào cơ chế xác thực, không dựa vào vị trí vật lý hay cách đặt tên trong giao diện.

## 3. Phương tiện đơn yếu tố và phương tiện đa yếu tố

### 3.1. Phương tiện đơn yếu tố (*single-factor authenticator*)

Một phương tiện đơn yếu tố tạo bằng chứng chủ yếu dựa trên **một nhóm yếu tố**:

- **Mật khẩu:** chứng minh kiến thức về một bí mật.
- **Khóa mật mã chỉ cần hiện diện/chạm, không xác minh người dùng:** chứng minh quyền kiểm soát authenticator; có thể là một possession factor.
- **Ứng dụng TOTP:** thể hiện khả năng sử dụng bí mật đã liên kết với một authenticator; không phải một knowledge factor bổ sung chỉ vì người dùng gõ mã.
- **Mã qua SMS:** có thể được coi là một dạng kiểm soát kênh/thiết bị đã đăng ký, nhưng chịu những hạn chế quan trọng về quyền kiểm soát số điện thoại và tính an toàn của mạng viễn thông.

Khi xác thực chỉ dùng một phương tiện đơn yếu tố, hệ thống thường chưa có MFA.

### 3.2. Kết hợp hai phương tiện đơn yếu tố khác loại

Ví dụ:

```text
Mật khẩu (knowledge)
       +
Ứng dụng TOTP đã đăng ký (possession)
       ↓
Bên xác minh kiểm tra cả hai
       ↓
Một cơ chế MFA gồm hai phương tiện đơn yếu tố
```

Hai phương tiện **không bắt buộc** nằm trên hai thiết bị vật lý khác nhau để được xem là kết hợp hai nhóm yếu tố. Nhưng nếu cùng nằm trên một thiết bị hay cùng phụ thuộc một tài khoản đồng bộ, chúng có thể chịu **rủi ro bị chiếm đồng thời**; cần xem thêm phần 5 và 7.

### 3.3. Một phương tiện đa yếu tố (*multi-factor authenticator*)

Một phương tiện có thể thực hiện xác thực dựa trên **quyền kiểm soát khóa/bí mật** kết hợp với **yếu tố kích hoạt** trước khi cho sử dụng khóa.

Ví dụ phương tiện mật mã được thiết kế để yêu cầu:

1. Người dùng có thiết bị giữ khóa riêng hoặc quyền kiểm soát credential.
2. Người dùng nhập PIN hoặc được thiết bị xác minh sinh trắc học để kích hoạt khóa.
3. Thiết bị tạo bằng chứng mật mã cho challenge phù hợp.
4. Bên xác minh kiểm tra bằng chứng và tín hiệu xác minh người dùng theo chính sách.

Một authenticator có thể kết hợp **possession + knowledge** (khóa + PIN) hoặc **possession + inherence** (khóa + xác minh sinh trắc). Đây có thể là MFA trong **một trải nghiệm và một thiết bị**, nếu cơ chế và yêu cầu của verifier thực sự đáp ứng tiêu chí đa yếu tố.

**Lưu ý:** không phải cứ một khóa bảo mật, passkey hay cảm biến vân tay xuất hiện trên màn hình thì tự động đạt MFA. Cần phân biệt authenticator yêu cầu **user presence (UP)** – ví dụ thao tác chạm – với **user verification (UV)** – ví dụ PIN/sinh trắc học hợp lệ. Chạm một nút để thể hiện hiện diện **không đồng nghĩa** một knowledge hoặc inherence factor đã được xác minh.

## 4. Tính độc lập cần đánh giá ở nhiều lớp

“Tính độc lập của yếu tố” không phải một biến nhị phân “có/không”. Có ít nhất bốn câu hỏi quan trọng:

| Lớp độc lập | Câu hỏi | Ví dụ đạt tốt hơn | Ví dụ có rủi ro phụ thuộc |
| --- | --- | --- | --- |
| **Khác loại yếu tố** | Bằng chứng có thuộc hai nhóm factor khác nhau không? | Mật khẩu + khóa mật mã. | Mật khẩu + PIN; hai câu hỏi bảo mật. |
| **Độc lập bí mật/khóa** | Lộ một bí mật có làm lộ bí mật còn lại không? | Mật khẩu ghi nhớ riêng và khóa FIDO không xuất khóa riêng. | Mật khẩu và seed TOTP lưu cùng một kho có cơ chế bảo vệ yếu. |
| **Độc lập miền bị chiếm quyền** | Một sự cố trên thiết bị/tài khoản/nhà cung cấp có chiếm được cả hai không? | Thiết bị xác thực được quản lý riêng với máy tính rủi ro cao. | Mật khẩu, OTP và email khôi phục đều nằm trong cùng điện thoại đã bị kiểm soát. |
| **Độc lập đường khôi phục** | Có thể bỏ qua tất cả yếu tố qua một thao tác yếu hơn không? | Quy trình reset có xác minh, kiểm toán và phê duyệt phù hợp. | Chỉ cần kiểm soát email hoặc gọi hỗ trợ là bỏ được MFA. |

Một hệ thống có thể **đáp ứng hai nhóm yếu tố trên lý thuyết** nhưng vẫn có điểm thất bại chung do cách cất giữ/đồng bộ. Ngược lại, một phương tiện đa yếu tố trên một thiết bị được bảo vệ bởi phần cứng, user verification và mật mã ràng buộc website có thể cung cấp bảo đảm cao dù không dùng hai thiết bị.

Không nên vì vậy dùng quy tắc cứng “hai thiết bị luôn an toàn hơn một thiết bị” hoặc “một thiết bị không thể là MFA”. Chất lượng phương tiện, khả năng chống phishing, giới hạn truy xuất khóa, chính sách khôi phục và cách bảo vệ endpoint quan trọng không kém số lượng thiết bị.

### Hai kiểu độc lập dễ nhầm

- **Độc lập để đáp ứng định nghĩa MFA:** hai bằng chứng thuộc nhóm yếu tố khác nhau, hoặc một authenticator đa yếu tố có cơ chế kiểm tra phù hợp.
- **Độc lập để chống sự cố có tương quan:** một loại tấn công, một lỗ hổng hoặc một sự cố vận hành không dễ làm mất đồng thời mọi lớp bảo vệ.

Lớp thứ hai quyết định rất nhiều về **rủi ro thực tế**, nhưng không phải chỉ đếm số yếu tố trong một chuẩn.

## 5. “Miền thất bại chung” – vì sao hai yếu tố có thể cùng bị chiếm?

Một *common failure domain* là một thành phần mà khi nó gặp sự cố hoặc bị kiểm soát, nhiều lớp xác thực khác nhau cũng bị ảnh hưởng.

```mermaid
flowchart TD
    A["Tài khoản và phiên cần bảo vệ"] --> B["Mật khẩu"]
    A --> C["TOTP / passkey / khóa"]
    A --> D["Quy trình khôi phục"]
    E["Thiết bị người dùng"] -. "Có thể chứa" .-> B
    E -. "Có thể chứa" .-> C
    F["Kho mật khẩu / tài khoản đồng bộ"] -. "Có thể chứa" .-> B
    F -. "Có thể chứa" .-> C
    G["Email và số điện thoại khôi phục"] -. "Có thể thay đổi" .-> D
    H["Kẻ tấn công chiếm một miền chung"] --> E
    H --> F
    H --> G
```

Ví dụ các miền phụ thuộc thường gặp:

1. **Cùng một password manager/vault:** nếu cả mật khẩu và seed OTP được lưu trong một vault và kẻ tấn công chiếm được quyền giải mã nó, hai bằng chứng có thể bị lộ đồng thời. Điều này **không có nghĩa mọi password manager đều không an toàn**; mức rủi ro phụ thuộc bảo vệ vault, thiết bị, đồng bộ và phương thức mở khóa.
2. **Cùng một thiết bị đã bị chiếm quyền sâu:** malware có thể quan sát thao tác người dùng, thu token phiên hoặc yêu cầu authenticator ký khi người dùng đang xác thực. Phần cứng bảo vệ khóa giúp giảm rủi ro trích xuất khóa, nhưng không giải quyết mọi loại malware.
3. **Cùng một số điện thoại:** SMS OTP và cuộc gọi OTP về cùng số không tạo hai possession factors độc lập; SIM swap hoặc chuyển hướng có thể tác động cả hai.
4. **Cùng một tài khoản đồng bộ:** nhiều passkey trên các thiết bị có thể dựa vào một hệ sinh thái đồng bộ. Cần đánh giá cách bảo vệ và khôi phục tài khoản đồng bộ, đặc biệt với tài khoản đặc quyền.
5. **Cùng một địa chỉ email:** email làm kênh OTP và kênh “quên MFA” có thể trở thành đường vòng nếu hộp thư bị chiếm.
6. **Cùng một nhân viên hỗ trợ hoặc quy trình reset yếu:** người tấn công không cần vượt qua từng authenticator nếu có thể yêu cầu loại bỏ chúng.

**Điểm thực hành:** vẽ sơ đồ nơi lưu khóa/bí mật, nơi kích hoạt, nơi verifier kiểm tra và đường hồi phục. Không chỉ ghi “MFA=ON”.

## 6. Bảng phân loại những cách kết hợp thường gặp

Bảng này đánh giá **cơ chế**, không cấp chứng chỉ tuân thủ cho một sản phẩm cụ thể.

| Tổ hợp | Có hai nhóm factor? | Nhận xét về độc lập và mức bảo vệ |
| --- | --- | --- |
| **Mật khẩu + PIN ghi nhớ khác** | **Không** | Cùng là knowledge; hai chuỗi không thành MFA. |
| **Mật khẩu + câu hỏi bảo mật** | **Không** | Cùng knowledge, câu trả lời thường dễ bị tìm hoặc đoán. |
| **Mật khẩu + ứng dụng TOTP trên điện thoại riêng** | **Có, nếu thiết kế đúng** | Knowledge + possession; OTP vẫn có thể bị phishing/relay. |
| **Mật khẩu + TOTP trên chính điện thoại đăng nhập** | **Có thể có** | Không bắt buộc hai thiết bị, nhưng cùng endpoint làm tăng rủi ro bị chiếm đồng thời. |
| **Mật khẩu + TOTP lưu cùng một vault chứa mật khẩu** | **Có thể phân loại hai loại**, nhưng phụ thuộc mạnh | Một lần chiếm vault có thể tiết lộ cả hai; không lý tưởng cho rủi ro cao. |
| **Mật khẩu + SMS OTP tới số đăng ký** | **Thường có**, với bảo đảm hạn chế | Kết hợp knowledge + kênh possession; SIM swap và phishing là rủi ro. |
| **Mã SMS + mã cuộc gọi tới cùng số** | **Không nên tính là hai yếu tố độc lập** | Cùng số và cùng miền bị chiếm. |
| **Hai ứng dụng TOTP dùng chung một seed** | **Không tạo hai yếu tố độc lập** | Thực chất cùng credential có thể sao chép, chỉ là hai bản của một phương tiện. |
| **Hai khóa FIDO đăng ký làm dự phòng, dùng một khóa mỗi lần** | **Không tự tạo hai yếu tố** | Hai phương tiện possession thay thế nhau; tăng khả năng phục hồi, không cộng dồn factors trong một lần. |
| **Khóa FIDO không yêu cầu UV, dùng một mình** | **Không mặc nhiên là MFA** | Có thể là chứng cứ possession đơn yếu tố; phải xét policy và giao thức. |
| **Khóa FIDO + PIN/UV thực sự được verifier yêu cầu** | **Có thể là phương tiện đa yếu tố** | Possession + yếu tố kích hoạt; mật mã ràng buộc website giúp chống phishing. |
| **Passkey có user verification bằng PIN/sinh trắc** | **Có thể là MFA mật mã** | Phải kiểm tra UV và cấu hình thực; không mặc định mọi passkey đều giống nhau. |
| **Vân tay + khuôn mặt** | **Không tự động** | Cùng lớp sinh trắc học; không có possession/knowledge theo cách đếm thông thường. |
| **Mật khẩu + mã gửi tới email cùng tài khoản** | **Không nên xem là MFA mạnh** | Độc lập thấp, email có thể bị chiếm hoặc chính là tài khoản đang đăng nhập; kiểm tra policy/chẩn đoán rõ. |
| **Mật khẩu + “đăng nhập từ IP quen thuộc”** | **Không** | IP/vị trí là tín hiệu rủi ro, không phải authenticator. |
| **Mật khẩu + khóa bảo mật độc lập** | **Có** | Knowledge + possession; nếu dùng FIDO/WebAuthn đúng cách có khả năng chống phishing mạnh. |

### Bốn kết luận từ bảng

- **Hai ứng dụng không nhất thiết là hai yếu tố.** Hai giao diện tạo cùng loại bằng chứng, thậm chí từ một seed, không tăng số nhóm yếu tố.
- **Hai thiết bị không tự động tạo MFA.** Hai khóa possession dùng riêng lẻ là dự phòng, không phải hai nhóm yếu tố cùng được xác minh.
- **Một thiết bị có thể thực hiện MFA.** Một authenticator mật mã đa yếu tố dùng quyền giữ khóa và PIN/sinh trắc có thể đủ trong cấu hình thích hợp.
- **Đúng định nghĩa chưa đủ để kết luận an toàn trước phishing hoặc chiếm phiên.** Cần xem chất lượng giao thức và các miền phụ thuộc.

## 7. Kết hợp hai phương tiện hay dùng một phương tiện đa yếu tố?

Cả hai mô hình đều hợp lệ khi được thiết kế đúng; khác nhau về cách triển khai và rủi ro.

**Hai phương tiện đơn yếu tố:** mật khẩu và authenticator TOTP/khóa riêng; verifier phải xác minh được cả hai. **Ưu điểm:** có thể triển khai tăng cường trên hệ thống đã có mật khẩu, nhiều lựa chọn phù hợp người dùng. **Hạn chế:** thêm thao tác đăng nhập, mất thiết bị hoặc bị phishing OTP, phụ thuộc cách lưu giữ và đường khôi phục.

**Một phương tiện đa yếu tố:** một thiết bị mật mã giữ khóa và yêu cầu PIN/sinh trắc để tạo bằng chứng. **Ưu điểm:** có thể kết hợp yếu tố trong một thao tác, dùng chữ ký mật mã và ràng buộc với dịch vụ. **Hạn chế:** cần xác định yêu cầu UV, khả năng dùng trên các thiết bị, hỗ trợ chuẩn và cách thay thế khi mất authenticator.

| Tiêu chí | Hai phương tiện đơn yếu tố | Một phương tiện đa yếu tố |
| --- | --- | --- |
| Số phương tiện | Từ hai trở lên. | Một phương tiện có cơ chế đa yếu tố. |
| Ví dụ | Mật khẩu + TOTP; mật khẩu + khóa chỉ possession. | Khóa mật mã cần PIN; passkey có user verification. |
| Vị trí vật lý | Có thể cùng hoặc khác thiết bị. | Thường tích hợp trong một thiết bị/khóa. |
| Khả năng chống phishing | Phụ thuộc phương tiện thứ hai và giao thức; OTP truyền thống không chống relay. | WebAuthn/FIDO2 phù hợp có thể chống phishing tốt. |
| Rủi ro liên quan thiết bị | Có thể tách miền chiếm quyền hoặc cùng phụ thuộc một endpoint. | Phụ thuộc bảo vệ khóa và yếu tố kích hoạt của authenticator. |
| Khôi phục và dự phòng | Cần quản lý từng phương tiện và bí mật liên quan. | Cần authenticator dự phòng, bảo vệ đồng bộ/khôi phục nếu có. |
| Mức bảo đảm | Phải xét tiêu chí của chính sách/chuẩn. | Cũng phải xét tiêu chí của chính sách/chuẩn; không tự động cao hơn. |

Câu hỏi đúng không phải “mô hình nào nhiều bước hơn?” mà là **“Bên xác minh nhận được bằng chứng nào, bằng chứng đó bị ràng buộc với dịch vụ ra sao, và một sự cố có thể làm mất bao nhiêu lớp bảo vệ?”**

## 8. Cùng thiết bị và khác thiết bị: đánh giá bằng kịch bản tấn công

Một cách hiểu quá đơn giản là “để TOTP trên điện thoại khác máy tính thì an toàn, còn để trên cùng điện thoại thì không còn MFA”. Thực tế, **phân loại MFA** và **rủi ro chiếm quyền đồng thời** là hai bài toán khác nhau.

### 8.1. Máy tính đăng nhập, điện thoại tạo TOTP

Người dùng nhập mật khẩu trên laptop và đọc TOTP từ điện thoại.

- Khi **chỉ lộ mật khẩu**, kẻ tấn công thường chưa đủ điều kiện đăng nhập.
- Khi **chỉ mất laptop** nhưng điện thoại vẫn an toàn, phương tiện TOTP còn tách biệt với thiết bị đăng nhập.
- Khi **điện thoại bị lấy cắp**, kẻ tấn công vẫn có thể cần mật khẩu, PIN mở thiết bị hoặc quyền truy cập ứng dụng.
- Khi **bị phishing thời gian thực**, người dùng có thể nhập cả mật khẩu lẫn TOTP vào trang giả; kẻ tấn công có thể chuyển tiếp chúng trong thời hạn cho phép.

Kết luận: tách thiết bị giúp giảm **một số rủi ro** nhưng không tự biến TOTP thành cơ chế chống phishing.

### 8.2. Cùng điện thoại chứa mật khẩu và ứng dụng TOTP

Người dùng có thể đăng nhập vào website từ chính chiếc điện thoại chứa password manager và ứng dụng TOTP. Các yếu tố vẫn có thể thuộc hai nhóm về mặt cơ chế, nhưng mức độc lập trước **thiết bị bị chiếm quyền** có thể thấp hơn.

Cần hỏi: mật khẩu được lưu ở đâu, seed TOTP có được bảo vệ riêng không, hệ điều hành đã được cập nhật không, thiết bị có khóa màn hình đáng tin không, ứng dụng có thể bị malware đọc hoặc điều khiển không, tài khoản sao lưu/đồng bộ nào có quyền truy cập?

Không nên kết luận “MFA vô hiệu” chỉ vì hai phương tiện ở cùng một thiết bị. Cần **đánh giá nguy cơ cụ thể** và cân nhắc phương thức mật mã mạnh hơn khi tài khoản có tác động cao.

### 8.3. Khóa bảo mật kết nối với laptop, kích hoạt bằng PIN

Ở kịch bản này, laptop là thiết bị giao tiếp với website, khóa bảo mật là authenticator. Nếu khóa yêu cầu PIN hoặc cơ chế xác minh người dùng phù hợp, có thể có possession + activation factor.

Một laptop bị malware kiểm soát vẫn có khả năng lừa thao tác, can thiệp trải nghiệm người dùng hoặc đánh cắp phiên sau xác thực. Tuy nhiên khóa riêng nằm trong phần cứng chuyên dụng có thể khó bị trích xuất hơn so với bí mật có thể sao chép; WebAuthn còn liên kết bằng chứng với đúng website.

**Bài học:** đếm thiết bị không thay thế đánh giá khóa và giao thức.

### 8.4. Hai thiết bị xác thực có dùng cùng tài khoản đồng bộ

Hai điện thoại riêng có thể cùng nhận passkey hoặc TOTP seed qua một tài khoản đồng bộ. Điều này tăng khả năng truy cập khi mất một máy, nhưng cũng tạo **miền khôi phục/đồng bộ chung**. Nếu tài khoản đồng bộ có cơ chế khôi phục yếu, lợi ích tách thiết bị có thể giảm.

Không suy ra mọi credential đồng bộ đều kém an toàn. Cần đánh giá mã hóa, bảo vệ đăng nhập vào hệ sinh thái đồng bộ, điều kiện thêm thiết bị, khả năng thu hồi và mức bảo đảm mà chính sách yêu cầu.

## 9. Mức bảo đảm xác thực: không chỉ cộng số yếu tố

**Authentication Assurance Level (AAL)** là khái niệm trong bộ hướng dẫn danh tính số NIST SP 800-63. AAL diễn tả mức tin cậy về **quá trình xác thực** dựa trên yêu cầu kỹ thuật và vận hành của các phương tiện, kênh, bên xác minh và cách quản lý vòng đời.

Nhìn ở mức khái quát:

| Mức AAL | Ý nghĩa học tập | Điều không nên suy luận |
| --- | --- | --- |
| **AAL1** | Có cơ chế xác thực ở mức cơ bản; có thể dùng một yếu tố hoặc hơn theo yêu cầu áp dụng. | Không phải cứ có mật khẩu mạnh là đạt mức bảo vệ cao cho mọi rủi ro. |
| **AAL2** | Yêu cầu chứng minh bằng **nhiều yếu tố** theo yêu cầu kỹ thuật của chuẩn, thông qua tổ hợp authenticator hoặc một phương tiện đa yếu tố phù hợp. | “Có hai bước” hoặc “có SMS OTP” không tự chứng minh toàn bộ triển khai đạt AAL2. |
| **AAL3** | Mức bảo đảm cao hơn, yêu cầu cơ chế mật mã chống phishing và các thuộc tính bảo vệ khóa/phần cứng cùng quy trình tương ứng. | Một khóa gắn nhãn FIDO hoặc bất kỳ passkey nào **không tự động** làm cả hệ thống đạt AAL3. |

Để đánh giá tuân thủ thực tế, phải đọc **đúng phiên bản NIST SP 800-63B được tổ chức áp dụng**, kiểm tra các yêu cầu chuẩn tắc về loại authenticator, verifier, xác minh người dùng, chống replay, giao thức được bảo vệ, mức bảo vệ khóa và vòng đời. Bảng trên nhằm giúp hiểu nguyên lý, **không phải bản checklist chứng nhận AAL**.

### 9.1. Vì sao hai phương tiện không tự động nâng lên AAL3?

Ví dụ mật khẩu + SMS OTP sử dụng hai nhóm bằng chứng trong nhiều cách triển khai, nhưng SMS vẫn chịu rủi ro chuyển SIM, chuyển hướng và phishing. Nó không có những đặc tính bảo vệ khóa và ràng buộc bên xác minh như cơ chế mật mã chống phishing.

Ngược lại, một authenticator phần cứng có PIN/UV và WebAuthn có thể đáp ứng những yêu cầu bảo vệ mạnh hơn, **nhưng** còn phải đánh giá phần cứng, thiết kế khóa, chính sách xác minh, đăng ký, thu hồi và môi trường vận hành. Không có công thức “một thiết bị phần cứng = AAL3”.

### 9.2. Mức bảo đảm khác quyền truy cập

Một người có thể đăng nhập với mức bảo đảm cao nhưng vẫn được cấp quyền quá rộng. Ngược lại, một hệ thống có phân quyền hợp lý nhưng cho phép tài khoản quản trị đăng nhập bằng một mật khẩu rò rỉ vẫn có rủi ro nghiêm trọng.

Quyết định truy cập nên kết hợp: **mức bảo đảm xác thực**, độ nhạy cảm tài nguyên, quyền tối thiểu, thiết bị/ngữ cảnh, quản lý phiên và thời điểm yêu cầu xác thực lại.

## 10. Khả năng chống phishing là thuộc tính khác với số yếu tố

**Phishing resistance** đánh giá khả năng cơ chế xác thực ngăn việc một trang giả mạo dùng bằng chứng do người dùng cung cấp để xác thực với dịch vụ thật.

### 10.1. Mật khẩu + TOTP: độc lập một phần nhưng có thể bị chuyển tiếp

```mermaid
flowchart LR
    A["Người dùng"] -->|"Mật khẩu + OTP"| B["Trang đăng nhập giả"]
    B -->|"Chuyển tiếp khi mã còn hiệu lực"| C["Dịch vụ thật"]
    C -->|"Nếu xác minh thành công"| D["Phiên của kẻ tấn công"]
```

Sơ đồ chỉ minh họa rủi ro *adversary-in-the-middle / real-time phishing*, không phải một quy trình tấn công cần thực hành. Người dùng có thể vô tình cung cấp cả hai bằng chứng cho một website giả trong thời gian ngắn.

### 10.2. WebAuthn/FIDO2: khóa gắn với danh tính website

Trong cơ chế WebAuthn phù hợp, authenticator ký một thử thách theo ngữ cảnh **Relying Party ID** và **origin** được trình duyệt/ứng dụng cùng verifier kiểm tra. Trang giả ở miền khác không thể đơn giản lấy chữ ký cho một RP rồi sử dụng nó như bằng chứng hợp lệ cho RP thật.

Lợi ích chống phishing đến từ **thiết kế giao thức và ràng buộc verifier**, không chỉ vì “người dùng có một USB”.

### 10.3. Vẫn phải bảo vệ phiên đã cấp

Ngay cả sau một lần xác thực mạnh, ứng dụng có thể cấp cookie hoặc access token. Nếu phiên bị đánh cắp, attacker có thể sử dụng nó mà chưa cần vượt qua authenticator trong một số hệ thống.

Vì vậy cần quản lý phiên, tuổi phiên, bảo vệ token, kiểm tra hành động rủi ro, thu hồi thiết bị và khả năng xác thực lại (*step-up*). **Phishing-resistant MFA không phải cơ chế bảo vệ vô điều kiện cho mọi hoạt động sau đăng nhập.**

## 11. Kết hợp nhiều phương tiện để dự phòng không giống kết hợp chúng khi đăng nhập

Có hai cách dùng nhiều authenticator rất khác nhau:

**Kết hợp đồng thời theo chính sách:** người dùng phải chứng minh được các yếu tố khác loại trong **cùng một sự kiện xác thực** hoặc qua một phương tiện đa yếu tố thích hợp.

**Đăng ký nhiều phương tiện thay thế:** người dùng chỉ cần dùng **một trong số các phương tiện** đã đăng ký để đăng nhập; những phương tiện khác để dự phòng khi mất thiết bị.

Ví dụ người dùng có hai khóa bảo mật, khóa A dùng hằng ngày và khóa B được cất dự phòng. Đăng ký hai khóa giúp **tăng tính sẵn sàng**, nhưng khi dùng khóa A một mình, hệ thống không tự xác minh khóa B. Hai khóa dự phòng **không biến một possession factor thành hai nhóm factor**.

Tương tự, một tài khoản cho chọn bất kỳ một trong các phương thức:

```text
Đăng nhập bằng:
  [1] Khóa WebAuthn có user verification
  [2] Mã SMS
  [3] Mã khôi phục
```

Hệ thống có thể hỗ trợ một phương thức rất mạnh nhưng đường [2] hoặc [3] yếu hơn. Kẻ tấn công thường cố tìm **đường dễ nhất được phép**, không nhất thiết dùng phương thức mà tổ chức khuyến nghị.

### Phân biệt ba mục tiêu

| Mục tiêu | Câu hỏi đánh giá | Thiết kế ví dụ |
| --- | --- | --- |
| **Tăng bảo đảm đăng nhập** | Một lần xác thực cần những bằng chứng nào? | Mật khẩu + FIDO hoặc authenticator đa yếu tố có UV. |
| **Tăng tính sẵn sàng** | Mất một authenticator có bị khóa tài khoản không? | Đăng ký hai khóa có kiểm soát hoặc credential dự phòng. |
| **Giảm điểm thất bại chung** | Một sự cố có thể làm hỏng/cướp mọi phương tiện không? | Khóa dự phòng lưu ngoài thiết bị chính, recovery được bảo vệ độc lập. |

Một tổ chức có thể cần **cả ba** mục tiêu. Nhưng thiết kế ba cơ chế này không đồng nghĩa và không nên đo bằng cùng một chỉ số “số yếu tố”.

## 12. Đăng ký và khôi phục: nơi tính độc lập thường bị phá vỡ

Ngay cả tổ hợp mật khẩu + khóa bảo mật tốt cũng không còn nhiều ý nghĩa nếu bất kỳ ai kiểm soát một email yếu cũng có thể thêm khóa mới hoặc gỡ khóa cũ.

Một vòng đời đáng tin cậy gồm:

1. **Liên kết authenticator với đúng tài khoản:** yêu cầu xác thực hiện có đủ mạnh, xác minh phương tiện mới hoạt động thật.
2. **Quản lý khóa/bí mật:** ngăn lộ seed OTP, private key, mã QR đăng ký; giữ bản ghi phương tiện được cấp nhưng không thu thập bí mật không cần thiết.
3. **Thêm phương tiện dự phòng:** xác thực người yêu cầu, thử phương tiện và thông báo thay đổi đến kênh tin cậy.
4. **Thay đổi/thu hồi:** khi thiết bị mất hoặc không còn an toàn, thu hồi authenticator liên quan, xem xét phiên và token đã cấp.
5. **Khôi phục toàn bộ:** áp dụng quy trình xác minh danh tính tương xứng với rủi ro, ghi nhật ký và phê duyệt khi cần.
6. **Kiểm tra đường vòng:** đảm bảo ứng dụng cũ, đường đăng nhập khác, nhân viên hỗ trợ hoặc cơ chế reset không vô tình hạ thấp mức bảo đảm.

### Tình huống minh họa

Một doanh nghiệp yêu cầu quản trị viên dùng khóa mật mã + PIN để đăng nhập. Tuy nhiên khi “mất khóa”, nhân viên hỗ trợ được phép bỏ mọi yêu cầu MFA chỉ dựa trên thông tin cá nhân và một cuộc gọi không xác minh.

Kẻ tấn công không cần phá khóa; họ nhắm vào **quy trình khôi phục**. Đó là lý do sự độc lập của **các con đường khôi phục** cũng quan trọng như tính độc lập của các yếu tố khi đăng nhập.

### Tài khoản đồng bộ và phương tiện khôi phục

Với passkey đồng bộ, có thể cần đăng nhập vào hệ sinh thái tài khoản để khôi phục trên thiết bị mới. Cần đánh giá:

- Độ mạnh của đăng nhập vào tài khoản đồng bộ.
- Cơ chế thêm một thiết bị mới và yêu cầu xác minh.
- Quyền truy cập bản sao credential, khả năng xuất/khôi phục và bảo vệ khóa.
- Cách phát hiện, thu hồi và đáp ứng khi một thiết bị bị xâm phạm.
- Chính sách của tổ chức về passkey đồng bộ so với khóa gắn thiết bị.

Tính sẵn sàng tăng lên nhờ đồng bộ, nhưng phải kiểm soát miền phụ thuộc mới. Không coi đồng bộ là tự động “không an toàn”, cũng không coi nó là bằng chứng độc lập hoàn toàn.

## 13. Chọn tổ hợp theo mô hình rủi ro

Một lựa chọn hợp lý phải cân bằng **tác động khi bị chiếm**, **mối đe dọa có khả năng xảy ra**, **khả năng sử dụng**, **khôi phục** và **yêu cầu tiêu chuẩn**.

| Bối cảnh | Tổ hợp/phương tiện nên cân nhắc | Mục đích chính | Cần xác minh thêm |
| --- | --- | --- | --- |
| **Tài khoản cá nhân thông thường** | Passkey có UV; hoặc mật khẩu riêng + ứng dụng TOTP khi dịch vụ chưa hỗ trợ tốt hơn. | Giảm rủi ro lộ mật khẩu và phishing theo khả năng nền tảng. | Recovery, thiết bị thất lạc, phiên còn hoạt động. |
| **Email chính / tài khoản danh tính trung tâm** | Ưu tiên phương thức chống phishing và có authenticator dự phòng an toàn. | Bảo vệ tài khoản dùng để khôi phục nhiều dịch vụ. | Kênh gỡ MFA, bảo mật tài khoản đồng bộ, token/phiên. |
| **Tài khoản quản trị hệ thống** | Authenticator mật mã chống phishing phù hợp, kiểm soát phần cứng và UV theo chính sách. | Chống chiếm quyền tác động rộng. | Ràng buộc thiết bị, cấp phát, thu hồi, khôi phục đặc quyền. |
| **Người làm việc trên thiết bị dùng chung** | Phương tiện cá nhân tách biệt và không để bí mật lưu trên endpoint dùng chung. | Giảm miền thất bại chung và rò rỉ thông tin. | Quyền truy cập máy trạm, session logout, nơi lưu authenticator. |
| **Người không có smartphone** | Khóa bảo mật hoặc thiết bị được tổ chức cấp nếu nền tảng hỗ trợ. | Bảo đảm khả năng tiếp cận và quyền riêng tư. | Tính tương thích, thiết bị dự phòng và hỗ trợ. |
| **Hệ thống ngoại tuyến/thiết bị chuyên dụng** | Phương tiện phù hợp điều kiện kết nối, chẳng hạn TOTP hoặc khóa mật mã tùy hạ tầng. | Duy trì khả năng hoạt động mà không phụ thuộc SMS. | Đồng hồ, vòng đời cấp phát, kiểm chứng và khôi phục. |
| **Tài khoản dịch vụ tự động** | Danh tính workload, chứng chỉ/khóa hoặc token ngắn hạn được bảo vệ theo thiết kế. | Xác thực máy-máy và hạn chế credential lâu dài. | Không áp OTP thủ công; kiểm soát cấp phát, quyền, thu hồi, quay vòng. |

Ví dụ **mật khẩu + SMS** có thể tốt hơn chỉ dùng mật khẩu khi không còn lựa chọn nào, nhưng không nên khẳng định đáp ứng mức bảo đảm cao trong môi trường có yêu cầu chống phishing. Thay vào đó, đặt nó trong **lộ trình nâng cấp** phù hợp khả năng hỗ trợ thực tế.

### Nguyên tắc tránh tối ưu sai

Đừng cố tăng số bước vô hạn để “tăng độ bảo mật”. Nhiều bước khó hiểu có thể dẫn đến người dùng bỏ cuộc, lưu mã không an toàn, chấp thuận yêu cầu push không đọc hoặc tìm đường vượt quy trình. Thiết kế cần **ít thao tác không cần thiết nhưng bằng chứng mạnh, rõ ràng và khó bị giả mạo**.

## 14. Khung đánh giá một tổ hợp xác thực

Dùng một bảng ngắn cho mỗi chính sách hoặc phương thức đề xuất:

| Câu hỏi | Bằng chứng cần ghi | Tín hiệu phải xem lại |
| --- | --- | --- |
| Hai nhóm yếu tố nào thực sự được xác minh? | Knowledge/possession/inherence hoặc multi-factor authenticator có activation. | Chỉ đếm hai màn hình, hai PIN hoặc hai ứng dụng. |
| Phương tiện nào giữ khóa/bí mật? | Mật khẩu, TOTP secret, hardware/private key, credential store. | Không biết yếu tố thứ hai được lưu ở đâu. |
| Có **user verification** không? | PIN/sinh trắc được thiết bị dùng theo giao thức và chính sách. | Chỉ có user presence nhưng gắn nhãn “MFA mạnh”. |
| Có ràng buộc với verifier/origin không? | Cơ chế challenge và kiểm tra origin/RP ID khi phù hợp. | Chỉ có OTP có thể nhập lại ở bất kỳ website nào. |
| Một endpoint bị chiếm có ảnh hưởng cả hai không? | Sơ đồ thiết bị và trust boundaries. | Mật khẩu và OTP/seed cùng lộ từ một kho dữ liệu. |
| Hai authenticator dự phòng có chung nguồn không? | Bí mật/khóa, đồng bộ, nguồn cấp và cách khôi phục. | Hai bản sao TOTP cùng seed được xem như hai yếu tố. |
| Đường reset/bypass có yếu hơn không? | Quy trình enrollment/recovery, phê duyệt, audit. | Chỉ cần email/SMS chưa bảo vệ để gỡ MFA. |
| Có giới hạn brute force/replay không? | Rate limit, độ hiệu lực, chống dùng lại mã và log. | OTP có thể đoán thử vô hạn hoặc dùng lại. |
| Phiên sau đăng nhập được bảo vệ thế nào? | Thời hạn, thu hồi, step-up, bảo vệ cookie/token. | Mọi phiên tồn tại vô hạn dù có MFA mạnh. |
| Có đáp ứng chính sách/mức bảo đảm mục tiêu không? | Tài liệu chuẩn theo phiên bản, kiểm thử, đánh giá security. | Suy luận AAL chỉ từ tên sản phẩm hoặc số yếu tố. |

**Cách sử dụng:** đánh dấu từng câu hỏi là *Đã có bằng chứng*, *Chưa rõ* hoặc *Không đạt*. Đối với tài khoản rủi ro cao, một đường khôi phục không được kiểm soát có thể là **điều kiện dừng triển khai**, dù các bước đăng nhập bình thường rất mạnh.

## 15. Kiểm thử tính độc lập và mức bảo đảm trước khi đưa vào sử dụng

Một tổ hợp MFA có thể trông đúng trên sơ đồ nhưng vẫn yếu khi vận hành. Vì vậy cần kiểm tra **cả đăng nhập hợp lệ, từ chối, thay đổi phương tiện và khôi phục** trong môi trường kiểm thử hoặc với tài khoản được cấp phép.

| Kịch bản kiểm tra | Phép thử an toàn | Kết quả kỳ vọng |
| --- | --- | --- |
| **Thiếu một yếu tố bắt buộc** | Thử đăng nhập bằng mật khẩu đúng nhưng không cung cấp phương tiện bổ sung. | Không hoàn tất xác thực khi chính sách yêu cầu MFA. |
| **Hai knowledge factors bị nhầm thành MFA** | Rà soát thiết kế chỉ có mật khẩu + PIN. | Không ghi nhận là hai nhóm yếu tố khác loại. |
| **Authenticator không xác minh người dùng** | Kiểm tra thông tin cấu hình/đặc tính thiết bị và yêu cầu UV. | Không nâng mức bảo đảm chỉ vì có thao tác chạm UP. |
| **Mã OTP sai/hết hạn/đã dùng** | Dùng mã thử nghiệm không hợp lệ trong giới hạn được phép. | Từ chối, có chống thử lại và không tiết lộ thông tin quá mức. |
| **Ràng buộc website của WebAuthn** | Kiểm chứng thiết kế và cơ chế browser/RP ID trong môi trường test được quản lý. | Không chấp nhận bằng chứng xác thực cho origin/RP khác. |
| **Mất phương tiện chính** | Thử quy trình đăng nhập bằng authenticator dự phòng đã đăng ký. | Khôi phục quyền truy cập hợp lệ mà không bỏ yêu cầu bảo mật. |
| **Yêu cầu thêm phương tiện mới** | Người dùng đã đăng nhập nhưng chưa qua bước xác minh mạnh hơn, yêu cầu thêm khóa. | Hệ thống yêu cầu xác minh phù hợp và phát cảnh báo/audit. |
| **Thu hồi phương tiện cũ** | Thu hồi một authenticator trong tài khoản test rồi thử sử dụng lại. | Không được xác thực với phương tiện đã thu hồi. |
| **Khôi phục qua bộ phận hỗ trợ** | Thử quy trình hỗ trợ với bằng chứng thiếu, không dùng thông tin giả để lừa nhân viên. | Không reset MFA nếu chưa đạt chính sách xác minh danh tính. |
| **Đường đăng nhập cũ/ứng dụng phụ** | Kiểm tra danh mục giao thức và client được cho phép. | Không tồn tại đường đơn yếu tố có thể bypass policy yêu cầu MFA. |
| **Phiên sau khi thu hồi** | Trong lab, kiểm tra các phiên/token liên quan theo chính sách. | Những phiên rủi ro được thu hồi hoặc buộc xác thực lại khi cần. |
| **Thiết bị/khả năng tiếp cận** | Thử quy trình với phương thức thay thế được phê duyệt. | Người dùng hợp lệ không bị buộc phải sử dụng một thiết bị cá nhân duy nhất. |

Không thử chiếm tài khoản người khác, thu thập OTP của người thật hoặc tạo website phishing để “kiểm tra” ngoài phạm vi được phép. Những yêu cầu như bảo vệ chống phishing và tách trust domain có thể được đánh giá qua tài liệu giao thức, cấu hình, kiểm thử tích hợp được phê duyệt và bằng chứng từ nhà cung cấp.

### Ba kết quả phải ghi riêng

**MFA classification:** tổ hợp có thực sự dùng hai nhóm yếu tố hoặc một multi-factor authenticator phù hợp không?

**Security assurance:** mức bảo vệ khóa, giao thức, verifier, chống phishing, replay, khôi phục và các yêu cầu chuẩn có đáp ứng mục tiêu không?

**Operational resilience:** phương tiện dự phòng, tính khả dụng và quy trình cấp lại có đủ mạnh mà không gây khóa tài khoản hàng loạt không?

Một câu trả lời “đạt MFA” **không tự thay thế** hai câu trả lời còn lại.

## 16. Ba tình huống phân tích để ra quyết định

### Tình huống 1 – Mật khẩu và OTP cùng một kho

Một nhân viên sử dụng password manager lưu mật khẩu của cổng quản trị. Họ cũng lưu seed TOTP cho chính cổng đó trong cùng kho, và có thể mở kho trên nhiều thiết bị.

**Phân tích:**

- Về **loại yếu tố**, verifier đang kiểm tra mật khẩu và mã từ bí mật TOTP: đây có thể là knowledge + possession.
- Về **độc lập lưu trữ**, cả hai phụ thuộc vào một kho và tài khoản đồng bộ. Nếu kho bị giải mã trái phép, kẻ tấn công có thể lấy cả hai.
- Về **khả năng sử dụng**, cách lưu này tiện và hạn chế nguy cơ thất lạc mã; không nên đánh đồng tiện lợi với bảo đảm cao.
- Về **mức bảo đảm cho tài khoản quản trị**, cần xem xét chuyển sang authenticator mật mã chống phishing và cơ chế cấp phát/dự phòng được quản lý.

**Quyết định hợp lý:** không tuyên bố “vì lưu cùng kho nên chắc chắn không có MFA” hoặc “có hai trường nhập nên hoàn toàn độc lập”. Phải ghi rõ **tổ hợp yếu tố** và **rủi ro chiếm đồng thời**, rồi đối chiếu chính sách của tài khoản.

### Tình huống 2 – Hai khóa bảo mật phần cứng

Một người quản trị có khóa A và khóa B. Họ sử dụng khóa A hằng ngày, giữ khóa B trong két để dự phòng.

**Phân tích:**

- Hai khóa có thể giảm nguy cơ **mất quyền truy cập** khi một khóa hỏng hoặc mất.
- Khi chỉ dùng khóa A, verifier **không** nhận được hai bằng chứng possession độc lập chỉ vì khóa B tồn tại.
- Nếu khóa A yêu cầu PIN/UV và đáp ứng cơ chế multi-factor authenticator, **một khóa A** có thể cung cấp nhiều yếu tố theo thiết kế, không phải vì có khóa B.
- Khóa B cũng cần bảo vệ riêng, đăng ký đúng người và thu hồi nếu bị mất.

**Quyết định hợp lý:** ghi khóa B là phương án **dự phòng được quản lý**, không cộng thêm “một yếu tố” vào phiên đăng nhập đã dùng khóa A.

### Tình huống 3 – Khóa mạnh nhưng reset bằng cuộc gọi

Một ngân hàng hoặc hệ thống doanh nghiệp yêu cầu phương tiện mật mã có user verification để đăng nhập. Tuy nhiên nhân viên hỗ trợ được phép tắt MFA khi người gọi biết tên, ngày sinh và số điện thoại.

**Phân tích:**

- Quy trình đăng nhập chính có thể sử dụng authenticator mạnh.
- Quy trình reset chỉ hỏi kiến thức cá nhân dễ tìm kiếm có thể thành **đường chiếm tài khoản dễ nhất**.
- Việc đánh giá assurance cần bao gồm chính sách xác minh danh tính, thông báo, phân quyền người hỗ trợ, kiểm toán và thu hồi phiên.
- Phương thức thay thế phải đáp ứng mức bảo vệ phù hợp thay vì làm hỏng toàn bộ thiết kế.

**Quyết định hợp lý:** chưa chấp nhận mức bảo đảm của hệ thống nếu **recovery/bypass** không đáp ứng rủi ro, dù màn hình đăng nhập có khóa mật mã mạnh.

## 17. Checklist lựa chọn phương tiện cho cá nhân và tổ chức

Một checklist ngắn có thể sử dụng trước khi triển khai:

- [ ] Đã xác định chính xác hai nhóm yếu tố hoặc multi-factor authenticator mà verifier chấp nhận.
- [ ] Không đếm hai mật khẩu/PIN, hai ứng dụng cùng seed hoặc hai kênh chung số thành hai yếu tố độc lập.
- [ ] Đã mô tả thiết bị, nơi lưu bí mật/khóa và tài khoản đồng bộ liên quan.
- [ ] Đã kiểm tra yêu cầu **user verification**, không nhầm với **user presence**.
- [ ] Đã biết phương thức có **chống phishing** hay chỉ yêu cầu nhập mã có thể relay.
- [ ] Đã xác định rủi ro thiết bị bị chiếm, SIM swap, malware, mất khóa và sự cố nhà cung cấp.
- [ ] Có phương tiện dự phòng đủ tin cậy và không dùng chung mọi điểm thất bại.
- [ ] Đã kiểm tra cách thêm, thay, thu hồi phương tiện và phục hồi khi mất tất cả thiết bị.
- [ ] Không có đường đăng nhập cũ, token/phiên hoặc quy trình hỗ trợ vô tình bỏ qua mức bảo đảm cần thiết.
- [ ] Đã đánh giá khả năng tiếp cận và bảo đảm người dùng hợp lệ có thể tiếp tục công việc.
- [ ] Đã chọn mức bảo đảm mục tiêu theo rủi ro, đối chiếu đúng chuẩn/phiên bản áp dụng.
- [ ] Có kiểm thử, bằng chứng và trách nhiệm theo dõi/thu hồi khi xảy ra sự cố.

Nếu một mục chưa rõ, ghi **“chưa kiểm chứng”** thay vì tự suy luận “an toàn”. Đặc biệt với tài khoản có quyền cao, các mục về phishing resistance, recovery và phiên thường mang tính quyết định.

## 18. Bài tập thực hành và câu hỏi tự đánh giá

### Bài A – Phân loại yếu tố hay chỉ là hai bước?

Với các cặp sau, hãy phân tích **nhóm yếu tố**, **số phương tiện**, **điểm thất bại chung** và **rủi ro phishing**:

1. Mật khẩu + PIN khác.
2. Mật khẩu + TOTP trên điện thoại riêng.
3. Mật khẩu + TOTP cùng kho mật khẩu.
4. Khóa WebAuthn có PIN/UV, không có mật khẩu tài khoản.
5. Hai khóa bảo mật đã đăng ký, nhưng mỗi lần chỉ dùng một khóa.
6. SMS + cuộc gọi thoại qua cùng số.
7. Passkey đồng bộ trên laptop và điện thoại.

Không chỉ trả lời “MFA: có/không”. Với trường hợp thiếu thông tin, cần **nêu giả định**: ví dụ đã xác minh UV chưa, seed OTP lưu ở đâu, verifier kiểm tra những gì?

### Bài B – Vẽ sơ đồ miền thất bại

Chọn một tài khoản thử nghiệm hoặc một cấu hình giả định. Vẽ sơ đồ nối các thành phần: website/dịch vụ, mật khẩu, phương tiện thứ hai, thiết bị, nơi đồng bộ, email/số điện thoại và quy trình khôi phục.

Đánh dấu thành phần nào, nếu bị chiếm, có thể khiến **hai hoặc nhiều lớp bảo vệ cùng mất hiệu lực**. Đề xuất một cải tiến ưu tiên, chẳng hạn authenticator chống phishing, tách nơi lưu dự phòng hoặc tăng bảo mật recovery.

**Không cung cấp mật khẩu, TOTP seed, QR đăng ký, mã OTP, private key hay mã khôi phục của tài khoản thật** trong bài tập.

### Bài C – Thiết kế chính sách cho ba nhóm người dùng

Cho một hệ thống giả định có: (a) người dùng thông thường, (b) nhân viên xử lý dữ liệu nhạy cảm, (c) quản trị viên hệ thống.

Với mỗi nhóm, hãy ghi:

- Mức tác động khi tài khoản bị chiếm.
- Phương thức chính và dự phòng được đề xuất.
- Yêu cầu chống phishing và user verification.
- Nguy cơ dùng chung thiết bị/đồng bộ.
- Quy trình khôi phục và phê duyệt khi mất tất cả phương tiện.
- Một phép thử chứng minh không có đường bypass yếu.

### Câu hỏi ôn tập

1. Khác nhau giữa *factor*, *authenticator*, *device* và *channel* là gì?
2. Khi nào **một** phương tiện được xem là authenticator đa yếu tố?
3. Vì sao user presence không tự động tương đương user verification?
4. Hai phương tiện ở cùng điện thoại có chắc chắn không phải MFA không?
5. Hai khóa phần cứng đăng ký dự phòng có tạo hai yếu tố độc lập trong một lần đăng nhập không?
6. Vì sao mật khẩu và TOTP cùng một vault có nguy cơ bị chiếm đồng thời?
7. TOTP trên điện thoại khác laptop có chống phishing thời gian thực không? Vì sao?
8. Khả năng chống phishing của WebAuthn đến từ đâu?
9. Tại sao một khóa FIDO có nhãn “security key” chưa đủ chứng minh AAL3?
10. AAL2 khác với việc đơn giản “nhập hai thứ” ở điểm nào?
11. Vì sao tính sẵn sàng của authenticator dự phòng và mức bảo đảm đăng nhập là hai mục tiêu khác nhau?
12. Một quy trình reset MFA yếu có thể làm suy yếu một authenticator mạnh thế nào?
13. Những loại phụ thuộc nào phát sinh khi dùng passkey đồng bộ?
14. MFA mạnh có tự bảo vệ phiên đăng nhập và token khỏi mọi hình thức chiếm quyền không?
15. Khi tổ chức yêu cầu mức bảo đảm cao, cần kiểm tra thêm gì ngoài số lượng yếu tố?

## 19. Tài liệu tham khảo

Các tài liệu sau giúp đối chiếu thuật ngữ và yêu cầu kỹ thuật khi đánh giá thực tế. Đối với việc xác định **mức AAL**, phải đọc bản tiêu chuẩn và profile chính thức được cơ quan/tổ chức áp dụng, không dựa riêng vào bảng diễn giải trong bài này.

- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): định nghĩa authenticator đơn yếu tố/đa yếu tố, activation factor, quản lý vòng đời và mức bảo đảm xác thực.
- [NIST SP 800-63 – Digital Identity Guidelines](https://pages.nist.gov/800-63-4/): phạm vi tổng thể về định danh, xác thực, liên kết danh tính và federation.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): rủi ro của các phương thức, thiết kế enrollment/recovery, hạn chế chống phishing và đánh giá MFA.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): kiến thức về khóa mật mã, passkeys và trải nghiệm dùng phương tiện xác thực mật mã.
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): RP ID, origin, user presence, user verification và xác thực bằng khóa công khai.
- [IETF RFC 6238 – TOTP](https://datatracker.ietf.org/doc/html/rfc6238): thuật toán mã một lần dựa trên thời gian, minh họa giới hạn của mã được truyền cho người dùng nhập.
- [IETF RFC 4226 – HOTP](https://datatracker.ietf.org/doc/html/rfc4226): thuật toán mã một lần dựa trên bộ đếm.
- [CISA – Multifactor Authentication](https://www.cisa.gov/mfa): hướng dẫn bảo vệ tài khoản và khuyến khích phương pháp MFA chống phishing khi khả thi.

### Kết luận

**Kết hợp nhiều phương tiện xác thực độc lập không có nghĩa là dùng nhiều ứng dụng, nhiều thiết bị hay nhiều bước hơn.** Điều quan trọng là bên xác minh có kiểm tra các bằng chứng thuộc **những nhóm yếu tố phù hợp**, cách giữ khóa/bí mật có giảm rủi ro bị chiếm đồng thời, và giao thức có chống phishing theo yêu cầu hay không.

Có thể đạt MFA bằng **hai phương tiện đơn yếu tố khác loại** hoặc **một phương tiện đa yếu tố** được thiết kế và kiểm tra đúng. Tuy nhiên mức bảo đảm thực tế còn phụ thuộc vào chất lượng authenticator, user verification, bảo vệ thiết bị/khóa, phiên đăng nhập, đăng ký, thu hồi và đặc biệt **quy trình khôi phục**.

Khi đánh giá một thiết kế, hãy hỏi: **“Một sự cố duy nhất có thể vượt qua hoặc vô hiệu hóa bao nhiêu lớp bảo vệ, và hệ thống vẫn đáp ứng yêu cầu xác thực nào khi điều đó xảy ra?”**
