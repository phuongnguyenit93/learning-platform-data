# Mật khẩu cộng PIN không tạo thành hai yếu tố độc lập

## 1. Mục tiêu: đếm đúng yếu tố xác thực, không đếm ô nhập liệu

Một trang đăng nhập yêu cầu người dùng nhập **mật khẩu** ở bước thứ nhất, sau đó nhập thêm **PIN sáu chữ số** ở bước thứ hai. Giao diện có hai màn hình, hai lần kiểm tra và hai giá trị bí mật khác nhau. Liệu đây có phải xác thực đa yếu tố (Multi-Factor Authentication — MFA)?

**Không, nếu cả mật khẩu và PIN đều là những bí mật người dùng phải nhớ và gửi đến hệ thống để xác minh.** Cả hai cùng thuộc nhóm **“thứ bạn biết” (something you know)**. Hệ thống đang dùng **hai thông tin xác thực cùng một loại yếu tố**, không phải hai yếu tố độc lập.

Điều đáng chú ý là **tên gọi “PIN” không đủ để kết luận về thiết kế xác thực**. Một PIN cố định nhập vào website khác với PIN được kiểm tra cục bộ trên khóa bảo mật nhằm mở quyền sử dụng khóa mật mã. Trong trường hợp thứ hai, hệ thống có thể xác thực đồng thời **quyền kiểm soát một thiết bị giữ khóa** và **một yếu tố kích hoạt**, qua một giao thức an toàn. Bài học sẽ phân tích rõ sự khác biệt đó.

Đây là bài trong chương **Tính độc lập và mức bảo đảm xác thực** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **an ninh xác thực nói chung**, áp dụng cho tài khoản, dịch vụ, thiết bị và quy trình quản lý danh tính; **không gắn với một ngôn ngữ lập trình hay framework cụ thể**.

Sau bài học, bạn có thể:

1. Phân loại mật khẩu, PIN, mã OTP, khóa bảo mật, thiết bị và sinh trắc học theo **bằng chứng xác thực thực sự**.
2. Giải thích vì sao hai bí mật cùng loại không đáp ứng nguyên tắc đa yếu tố.
3. Phân biệt **PIN đăng nhập do máy chủ kiểm tra** và **PIN kích hoạt authenticator được kiểm tra cục bộ**.
4. Nhận ra sự khác nhau giữa số **bước đăng nhập**, số **bí mật** và số **yếu tố độc lập**.
5. Đánh giá kịch bản tấn công chung, điểm lỗi chung và rủi ro đánh cắp tài khoản.
6. Hiểu quan hệ giữa MFA và **Authentication Assurance Level (AAL)** theo NIST SP 800-63B-4.
7. Đưa ra tiêu chí kiểm tra một luồng đăng nhập trước khi gọi nó là MFA.

> **Kết luận trung tâm:** Mật khẩu + PIN ghi nhớ = **kiến thức + kiến thức**. Hệ thống có thể thêm một lớp xác minh, nhưng **không trở thành MFA chỉ vì có hai ô hoặc hai màn hình**.

## 2. Khái niệm nền tảng: yếu tố, authenticator và bằng chứng

### 2.1. Ba loại yếu tố xác thực

Trong cách phân loại thông dụng của NIST, ba loại yếu tố là:

| Loại yếu tố | Tên tiếng Anh | Ví dụ | Cần chứng minh điều gì? |
| --- | --- | --- | --- |
| **Kiến thức** | Something you know | Mật khẩu, passphrase, PIN được nhớ | Người xác thực biết bí mật hoặc thông tin đã đăng ký |
| **Sở hữu/kiểm soát** | Something you have | Thiết bị giữ khóa mật mã, khóa bảo mật phần cứng, thẻ thông minh, thiết bị tạo OTP đã ràng buộc | Người xác thực kiểm soát authenticator đã được đăng ký |
| **Đặc điểm sinh trắc** | Something you are | Vân tay, khuôn mặt, mống mắt dùng để kích hoạt authenticator | Có đặc điểm sinh trắc phù hợp trong quy trình kiểm tra được bảo vệ |

Một **authenticator** là phương tiện dùng để chứng minh quyền kiểm soát một hoặc nhiều yếu tố thông qua giao thức xác thực. Ví dụ, khóa bảo mật có thể giữ private key và yêu cầu PIN cục bộ trước khi ký một challenge.

Không phải mọi thông tin “khác nhau” đều là loại yếu tố khác nhau. Các ví dụ như **câu hỏi bảo mật**, tên thú cưng, mật khẩu thứ hai hoặc PIN tĩnh đều thuộc kiểu kiến thức. Các thông tin như **vị trí đăng nhập, địa chỉ IP, thời gian trong ngày hoặc dấu vân tay thiết bị theo nghĩa fingerprint trình duyệt** thường là *tín hiệu rủi ro/ngữ cảnh*; không tự động trở thành yếu tố xác thực độc lập.

**Lưu ý về sinh trắc:** Trong mô hình assurance của NIST, sinh trắc học không được xem là authenticator độc lập có thể thay thế bằng chứng sở hữu. Nó được dùng cùng **authenticator vật lý** và cơ chế so khớp phù hợp. Một nút “đăng nhập bằng khuôn mặt” không đủ để kết luận AAL hay MFA nếu không biết cơ chế và bằng chứng phía sau.

### 2.2. Phân biệt bốn khái niệm dễ lẫn

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Secret** (bí mật) | Giá trị nào cần giữ kín? | Mật khẩu tài khoản, PIN tĩnh |
| **Factor** (yếu tố) | Loại bằng chứng về người đăng nhập là gì? | Kiến thức, sở hữu, sinh trắc |
| **Authenticator** | Phương tiện nào tạo bằng chứng cho verifier? | Khóa FIDO2, ứng dụng OTP có seed, mật khẩu |
| **Authentication step** (bước xác thực) | Giao diện hoặc hệ thống kiểm tra mấy lần? | Màn hình nhập mật khẩu rồi màn hình nhập PIN |

Số secrets ≠ số factors. Số màn hình ≠ số factors. Thậm chí **một thao tác xác thực duy nhất** bằng authenticator đa yếu tố có thể chứng minh hai yếu tố, nếu giao thức thực sự yêu cầu cả hai.

### 2.3. Khái niệm “độc lập” trong ngữ cảnh MFA

Hai yếu tố độc lập về **loại bằng chứng** khi chúng kiểm tra **hai lớp kiểm soát khác nhau**. Ví dụ:

- Mật khẩu chứng minh người dùng biết một bí mật.
- Khóa bảo mật chứng minh người dùng kiểm soát private key đã ràng buộc với tài khoản.

Kẻ chỉ biết mật khẩu không mặc nhiên sở hữu private key. Ngược lại, lấy được thiết bị nhưng không có yếu tố kích hoạt có thể chưa đủ dùng khóa.

Tuy nhiên, **khác loại yếu tố chưa bảo đảm hoàn toàn độc lập trước mọi kịch bản tấn công**. Nếu cả mật khẩu và seed OTP được lưu trong cùng một máy đã nhiễm mã độc, chúng có thể bị đánh cắp cùng lúc. Do đó, cần xét cả **phân loại yếu tố** và **khả năng bị xâm phạm chung**.

## 3. Chứng minh: mật khẩu + PIN cố định vẫn là một loại yếu tố

Giả sử hệ thống yêu cầu:

1. Người dùng nhập mật khẩu `RiverStone!47`.
2. Hệ thống kiểm tra mật khẩu trên máy chủ.
3. Người dùng nhập PIN tĩnh `583214`.
4. Máy chủ so sánh PIN với giá trị đã đăng ký.
5. Nếu cả hai đúng, hệ thống tạo phiên đăng nhập.

Hai giá trị trên chỉ là **dữ liệu minh họa**, không phải bí mật nên sử dụng cho tài khoản thật.

Phân loại:

```text
Mật khẩu tài khoản
    └── Người dùng biết -> YẾU TỐ KIẾN THỨC

PIN cố định tài khoản
    └── Người dùng biết -> YẾU TỐ KIẾN THỨC

Hai lần nhập/kiểm tra
    └── Hai bằng chứng cùng loại -> KHÔNG PHẢI MFA
```

Sơ đồ:

```mermaid
flowchart TD
    A["Người dùng"] --> B["Bước 1: nhập mật khẩu"]
    A --> C["Bước 2: nhập PIN tĩnh"]
    B --> D["Máy chủ kiểm tra secret kiến thức #1"]
    C --> E["Máy chủ kiểm tra secret kiến thức #2"]
    D --> F{"Cả hai đúng?"}
    E --> F
    F -->|Có| G["Cấp phiên đăng nhập"]
    F -->|Không| H["Từ chối"]
    G --> I["Kết luận: 2 bí mật, 1 loại yếu tố"]
```

Theo [NIST SP 800-63-4, mục Authenticators](https://pages.nist.gov/800-63-4/sp800-63.html), nhiều phương thức cùng một yếu tố vẫn thuộc **xác thực một yếu tố** về mặt phân loại; NIST đưa chính **PIN do người dùng tạo cùng mật khẩu** làm ví dụ không hình thành hai yếu tố. [OWASP MFA Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html) cũng nhấn mạnh kết luận này.

### 3.1. Hai bí mật khác nhau có hoàn toàn vô ích?

Không nhất thiết. Nếu hai bí mật được tạo độc lập, lưu trữ đúng cách và bị kiểm tra với rate limiting, người tấn công chỉ biết một bí mật có thể chưa đăng nhập được. **Đây là lớp kiểm soát bổ sung trong cùng nhóm kiến thức**.

Nhưng lợi ích này khác bản chất MFA:

- Một trang giả mạo có thể hỏi và lấy **cả mật khẩu lẫn PIN** trong cùng phiên.
- Người dùng thường ghi hoặc lưu cả hai gần nhau, tạo **điểm lỗi chung**.
- Mã độc hoặc keylogger có thể thấy cả hai khi được nhập.
- Người dùng có thể chọn PIN dễ đoán, tạo khóa xác thực yếu.
- Quy trình quên PIN có thể dựa trên chính mật khẩu hoặc email đã bị chiếm, khiến lớp thứ hai không có giá trị đáng kể.

Do đó, không nên gọi đây là “2FA” để báo cáo tuân thủ, không xem như đáp ứng yêu cầu MFA và không sử dụng nó làm lý do bỏ qua một authenticator độc lập.

### 3.2. “Hai mật khẩu ở hai hệ thống khác nhau” có phải hai yếu tố?

Vẫn **không**, nếu cả hai chỉ kiểm tra bí mật người dùng biết. Dù mật khẩu thứ nhất được kiểm tra bởi dịch vụ A và mật khẩu thứ hai bởi dịch vụ B, hệ thống vẫn dùng **kiến thức + kiến thức**. Phân tách kho lưu và quản trị có thể giảm rủi ro lộ chung, nhưng không làm đổi **loại yếu tố**.

### 3.3. PIN dài, được sinh ngẫu nhiên có trở thành yếu tố sở hữu không?

Không. **Độ dài, độ ngẫu nhiên và nơi lưu trữ** ảnh hưởng đến sức mạnh bí mật nhưng không tự làm thay đổi phân loại. Một PIN 20 chữ số mà người dùng phải nhớ và nhập trực tiếp vào verifier vẫn là yếu tố kiến thức. Ngược lại, một mã OTP 6 chữ số từ thiết bị đã đăng ký có thể cung cấp bằng chứng sở hữu thiết bị — vì **nguồn gốc và cơ chế xác minh**, không phải vì độ dài sáu chữ số.

## 4. Ngoại lệ quan trọng: PIN để kích hoạt authenticator giữ khóa

Giờ xét tình huống khác:

1. Người dùng có khóa bảo mật FIDO2 hoặc thẻ thông minh đã đăng ký với dịch vụ.
2. Thiết bị chứa **khóa mật mã** liên quan đến tài khoản; máy chủ không cần nhận private key.
3. Thiết bị yêu cầu người dùng nhập **PIN cục bộ** hoặc so khớp sinh trắc trước khi được sử dụng.
4. Sau khi kích hoạt, thiết bị ký hoặc tạo bằng chứng mật mã cho challenge của dịch vụ.
5. Máy chủ xác minh bằng chứng phù hợp với khóa công khai/định danh đã đăng ký và ngữ cảnh yêu cầu.

Ở đây có hai lớp:

- **Sở hữu/kiểm soát:** thiết bị giữ khóa mật mã (something you have).
- **Kiến thức hoặc sinh trắc:** PIN/bằng chứng sinh trắc để kích hoạt việc sử dụng authenticator (something you know/are).

Nếu giao thức và thiết bị **thực sự thực thi yêu cầu kích hoạt**, luồng có thể là **multi-factor cryptographic authentication** dù người dùng chỉ tương tác với một authenticator.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as Dịch vụ xác thực
    participant A as Khóa/Authenticator
    V->>A: Challenge gắn với yêu cầu xác thực
    A->>U: Yêu cầu PIN hoặc sinh trắc cục bộ
    U->>A: Cung cấp yếu tố kích hoạt
    A->>A: Xác minh kích hoạt và dùng khóa bí mật
    A-->>V: Bằng chứng mật mã gắn challenge
    V->>V: Xác minh chữ ký, challenge, origin/RP ID và policy
    V-->>U: Chấp nhận hoặc từ chối
```

**Điểm phân biệt:** PIN ở ví dụ này **không chỉ là bí mật thứ hai gửi đến website**. Nó được dùng **tại authenticator hoặc thiết bị liên quan** để mở quyền sử dụng một khóa đã đăng ký. Bằng chứng về yếu tố sở hữu đến từ **quyền kiểm soát khóa và giao thức xác minh**, không đến từ con số PIN.

Trong [NIST SP 800-63B-4, phần Activation Secrets](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/), PIN cục bộ như vậy được gọi là **activation secret**. Nó phải nằm trong authenticator và thiết bị liên quan, không được gửi đến verifier trung tâm như một mật khẩu tài khoản thông thường.

### 4.1. Không phải cứ “nhập PIN để mở khóa điện thoại” là website đã dùng MFA

Một trường hợp dễ nhầm:

1. Người dùng nhập PIN để mở màn hình điện thoại.
2. Mở trình duyệt.
3. Đăng nhập website chỉ bằng một mật khẩu tài khoản.

Website **không tự nhận được bằng chứng mật mã** chứng minh quyền kiểm soát authenticator chỉ vì điện thoại đã được mở khóa. Phải xem **giao thức đăng nhập thực tế**: website có yêu cầu và xác minh assertion từ một authenticator đã đăng ký hay không; có yêu cầu user verification hay không?

Một PIN mở màn hình chỉ có thể được tính vào MFA của dịch vụ nếu nó là **yếu tố kích hoạt thực sự trong một quy trình xác thực mật mã được dịch vụ chấp nhận và kiểm chứng**. Không suy luận từ trải nghiệm UI.

### 4.2. “PIN của thiết bị” và “PIN của tài khoản” khác nhau

| Khía cạnh | PIN tài khoản được máy chủ so sánh | PIN cục bộ kích hoạt khóa bảo mật |
| --- | --- | --- |
| Vai trò | Bí mật đăng nhập kiểu kiến thức | Yếu tố kích hoạt authenticator |
| Nơi xác minh | Verifier/server theo giao thức mật khẩu | Authenticator hoặc thiết bị liên quan |
| Có gửi PIN đến dịch vụ? | Thường gửi qua kênh được bảo vệ để máy chủ kiểm tra | **Không**, theo mô hình activation secret của NIST |
| Có thêm bằng chứng sở hữu? | Không, nếu chỉ là PIN | **Có thể có**, qua khóa/thiết bị tạo bằng chứng mật mã |
| Phân loại | Cùng loại với mật khẩu | Kết hợp với yếu tố sở hữu trong authenticator đa yếu tố |
| Điều phải kiểm tra | Cách lưu/so sánh secret và bảo vệ đoán thử | Khóa đã ràng buộc, kích hoạt cục bộ, challenge, giao thức, policy |

**Không đánh đồng với thẻ nhựa chỉ in số PIN**: một mảnh giấy hoặc thẻ chứa PIN tĩnh mà người dùng đọc rồi nhập chỉ là **nơi lưu bí mật**. Muốn có bằng chứng sở hữu authenticator, hệ thống cần một bí mật/khóa do thiết bị kiểm soát và một phép xác thực có thể kiểm chứng.

## 5. So sánh các luồng đăng nhập thường gặp

| Luồng | Bằng chứng thực sự | Có phải MFA? | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Mật khẩu + PIN tĩnh do máy chủ kiểm tra | Kiến thức + kiến thức | **Không** | Hai bí mật cùng loại |
| Mật khẩu + mật khẩu thứ hai | Kiến thức + kiến thức | **Không** | Hai lần kiểm tra không đổi loại |
| Mật khẩu + câu hỏi bảo mật | Kiến thức + kiến thức | **Không** | Câu trả lời còn có thể dễ tra cứu |
| PIN tĩnh + câu hỏi bí mật | Kiến thức + kiến thức | **Không** | Đều dựa vào việc biết thông tin |
| Mật khẩu + mã 6 số **cố định** do người dùng ghi nhớ | Kiến thức + kiến thức | **Không** | Số chữ số không xác định factor |
| Mật khẩu + TOTP từ ứng dụng authenticator đã đăng ký | Kiến thức + quyền kiểm soát OTP authenticator | **Có thể là MFA** | Seed phải được bảo vệ; OTP dễ bị phishing/relay |
| Mật khẩu + mã OTP từ token phần cứng đã đăng ký | Kiến thức + quyền kiểm soát token | **Có thể là MFA** | Cần xác minh mã, thời hạn và chống replay |
| Mật khẩu + SMS OTP gửi tới số đã ràng buộc | Kiến thức + thiết bị/đường nhận ngoài băng | **Có thể là MFA, nhưng yếu hơn** | SIM swap, chiếm số và phishing; PSTN là phương án hạn chế trong NIST |
| Mật khẩu + email OTP trong chính hộp thư có cùng mật khẩu | Có thể có chung điểm lỗi, độc lập yếu | **Không nên mặc định đạt MFA** | Cần xét cách kiểm soát mailbox và chính sách assurance |
| Khóa bảo mật **không yêu cầu PIN/biometric** + mật khẩu tài khoản | Sở hữu + kiến thức | **Có thể là MFA** | Xác minh key assertion và mật khẩu |
| Khóa bảo mật yêu cầu PIN cục bộ, cung cấp assertion hợp lệ | Sở hữu + kiến thức | **Có thể là MFA qua một authenticator** | Phải thực thi user verification theo yêu cầu |
| Khóa bảo mật yêu cầu sinh trắc cục bộ, assertion hợp lệ | Sở hữu + sinh trắc | **Có thể là MFA qua một authenticator** | Sinh trắc gắn với authenticator và kiểm tra an toàn |
| Passkey có user verification được dịch vụ yêu cầu/xác minh | Khóa mật mã + yếu tố kích hoạt phù hợp | **Có thể là MFA** | Xem policy, UV, loại credential và phạm vi assurance |
| Mật khẩu + địa chỉ IP ở văn phòng | Kiến thức + tín hiệu mạng | **Không tự thành MFA** | IP có thể dùng trong risk policy |
| Mật khẩu + thiết bị được gắn cookie “đã tin cậy” | Kiến thức + dấu hiệu phiên/trình duyệt | **Không tự thành MFA** | Cookie không mặc nhiên là authenticator sở hữu đạt chuẩn |

Hai chữ **“có thể”** trong bảng là chủ đích: một tên công nghệ chưa chứng minh toàn bộ cách triển khai đáp ứng chính sách. Cần kiểm tra **ràng buộc authenticator với tài khoản, nguồn phát hành, bảo vệ secret/key, giao thức, cơ chế chống replay và quy trình khôi phục**.

## 6. Mã số sáu chữ số: PIN hay OTP?

Người dùng thường nhìn thấy sáu chữ số rồi gọi chung là “PIN”. Nhưng phương thức tạo và kiểm tra làm thay đổi ý nghĩa:

### Trường hợp A — PIN tĩnh

Một tài khoản có PIN `583214`. Người dùng nhập cùng giá trị đó ở mọi lần đăng nhập; máy chủ so sánh với secret đã lưu. Đó là **knowledge factor**.

### Trường hợp B — TOTP

Một authenticator đã đăng ký giữ seed bí mật, dựa vào thời gian để tạo mã thay đổi. Verifier cũng có cơ chế kiểm tra mã tương ứng. Khi cơ chế và seed được bảo vệ phù hợp, mã được dùng để **chứng minh quyền kiểm soát OTP authenticator**. Nó được **đọc rồi gõ lại** nhưng không vì thế mà chuyển thành yếu tố kiến thức.

Mã OTP vẫn có thể bị **giả mạo trang đăng nhập, relay trong thời gian còn hiệu lực** hoặc bị lộ nếu seed bị sao chép. TOTP không mặc nhiên chống phishing.

### Trường hợp C — Mã SMS

Một số điện thoại được ràng buộc nhận mã dùng một lần. Bằng chứng được thiết kế xoay quanh **khả năng nhận thông điệp tại thiết bị/đường liên lạc**, không phải khả năng nhớ một bí mật cố định. Nhưng số điện thoại có thể bị chuyển SIM, bị chiếm đoạt hoặc bị lấy mã qua social engineering. Không tự coi SMS là lựa chọn đủ mạnh cho mọi mức rủi ro.

### Trường hợp D — “OTP” nhưng server chấp nhận lặp mã

Nếu hệ thống cấp một “mã dùng một lần” nhưng không buộc mã hết hạn và không ngăn sử dụng lại, hoặc cho phép mã dự phòng bị tái sử dụng, thiết kế có thể không đáp ứng các thuộc tính chống replay cần thiết. **Tên “OTP” không bảo đảm tính một lần; phải kiểm thử hành vi thực tế.**

## 7. Hai tầng nguy cơ: phân loại yếu tố và điểm lỗi chung

### 7.1. Điểm lỗi chung khi hai secret đều thuộc kiến thức

```mermaid
flowchart LR
    A["Trang giả mạo hoặc keylogger"] --> B["Thu mật khẩu"]
    A --> C["Thu PIN tĩnh"]
    B --> D["Đăng nhập bằng cả hai bí mật"]
    C --> D
    D --> E["Account takeover nếu không có bằng chứng khác"]
```

Một người bị lừa nhập cả hai secret có thể mất tài khoản. Việc PIN nằm ở màn hình thứ hai không tạo rào cản chống phishing có bản chất khác; attacker chỉ cần mô phỏng cả hai màn hình.

### 7.2. Hai yếu tố khác loại cũng có thể cùng bị đánh cắp

Ví dụ người dùng lưu mật khẩu trong trình duyệt và lưu seed TOTP trong cùng môi trường không được bảo vệ. Mã độc trên máy đó có thể đọc cả hai. Điều này **không thay đổi phân loại lý thuyết của TOTP**, nhưng làm giảm khả năng độc lập trước kịch bản thiết bị bị chiếm.

Tương tự, nếu attacker kiểm soát cả tài khoản email lẫn số điện thoại dùng để khôi phục tài khoản, có thể đi vòng qua MFA chính. Đánh giá yếu tố xác thực mà bỏ qua **đăng ký, thay thế, recovery và phiên đăng nhập** sẽ bỏ sót nhiều đường tấn công.

### 7.3. Bảng mô hình đe dọa

| Mối đe dọa | Mật khẩu + PIN tĩnh | Mật khẩu + OTP trên thiết bị | Khóa mật mã gắn với dịch vụ và UV |
| --- | --- | --- | --- |
| Đoán được một secret | Còn secret kia nếu độc lập | Cần thêm OTP | Cần quyền kiểm soát khóa và điều kiện kích hoạt |
| Phishing hỏi cả hai mã | Cả hai có thể bị lấy | OTP có thể bị relay | WebAuthn/FIDO gắn với RP/origin có khả năng chống phishing khi xác minh đúng |
| Keylogger trên máy nhập | Có thể lấy cả hai | Có thể lấy mật khẩu/mã hiện thời | Khó trích xuất private key chỉ bằng ghi phím; endpoint compromise vẫn là rủi ro |
| Rò rỉ kho mật khẩu/PIN máy chủ | Có thể làm lộ hai bí mật kiểm tra | Tùy cách giữ seed verifier | Verifier không cần lưu private key của người dùng |
| Mất riêng thiết bị | Không áp dụng với hai secret ghi nhớ | Có thể mất OTP authenticator | Khóa cần được bảo vệ bằng kích hoạt/thu hồi phù hợp |
| Chiếm kênh recovery | Có thể reset cả hai secret | Có thể thay yếu tố OTP | Có thể đăng ký authenticator khác nếu recovery yếu |

Bảng là so sánh **khả năng kiểm soát về mặt nguyên lý**, không phải tuyên bố một loại MFA bất khả xâm phạm. Khả năng chống phishing của WebAuthn phụ thuộc việc verifier kiểm tra đúng challenge, origin, RP ID, chữ ký và policy. Một phiên đã bị đánh cắp hoặc endpoint bị kiểm soát vẫn cần biện pháp bảo vệ riêng.

## 8. Kiến trúc PIN cục bộ và chữ ký mật mã: điều hệ thống phải kiểm tra

Một triển khai dùng PIN để kích hoạt authenticator mật mã chỉ có ý nghĩa khi **dịch vụ thực sự nhận được bằng chứng từ authenticator**.

Kiến trúc logic:

```text
Người dùng
  | nhập PIN hoặc xác minh sinh trắc cục bộ
  v
Authenticator đã đăng ký
  | xác minh activation factor; dùng khóa không tiết lộ secret
  | ký challenge hoặc tạo cryptographic assertion
  v
Verifier
  | kiểm tra chữ ký/khóa gắn tài khoản
  | kiểm tra challenge, ngữ cảnh dịch vụ và chính sách UV
  v
Kết quả xác thực
```

**Những điều kiện thiết kế phải xem xét:**

1. **Khóa đã ràng buộc:** verifier biết public key hoặc định danh authenticator liên quan đến tài khoản đúng.
2. **Challenge mới:** mỗi lần xác thực dùng challenge phù hợp để giảm nguy cơ replay.
3. **Nguồn gốc dịch vụ:** với WebAuthn, verifier kiểm tra origin và RP ID đúng ngữ cảnh; không chấp nhận assertion dùng cho một website giả.
4. **User Verification (UV):** nếu policy yêu cầu xác thực bằng PIN/sinh trắc cục bộ, bên nhận phải yêu cầu và xác minh trạng thái UV phù hợp.
5. **User Presence (UP):** một cử chỉ chạm hoặc sự hiện diện có thể biểu thị ý định; **UP không đồng nghĩa UV**, cũng không tự thêm yếu tố kiến thức/sinh trắc.
6. **Giới hạn thử PIN:** authenticator cần cơ chế chống thử đoán cục bộ và bảo vệ khóa theo mức assurance.
7. **Đăng ký, thay thế, thu hồi:** việc thêm khóa mới hoặc reset PIN phải được bảo vệ tương ứng, không biến recovery thành cửa sau yếu.

**Ví dụ ngược:** Một website yêu cầu người dùng nhập PIN thiết bị trực tiếp vào form rồi tuyên bố “đã kiểm tra thiết bị”. Nếu website không nhận bằng chứng mật mã từ authenticator, việc thu PIN không tự chứng minh sở hữu thiết bị; còn tạo rủi ro tiết lộ PIN.

### 8.1. User Presence khác User Verification

Trong WebAuthn:

- **UP (User Present):** authenticator xác nhận có tương tác hiện diện như thao tác chạm.
- **UV (User Verified):** authenticator đã thực hiện kiểm tra người dùng cục bộ theo cơ chế hỗ trợ, như PIN hoặc sinh trắc.

Một website yêu cầu **UV** nhưng chỉ kiểm tra **UP** đã bỏ qua điều kiện quan trọng của policy đa yếu tố. Ngược lại, nhìn thấy cờ UV có giá trị đúng chỉ là một phần bằng chứng: vẫn phải xác minh assertion mật mã đầy đủ, challenge/origin/RP ID và sự ràng buộc tài khoản.

Tham khảo [W3C Web Authentication](https://www.w3.org/TR/webauthn/) và NIST SP 800-63B-4 về authenticators.

## 9. Mức bảo đảm xác thực: không thể tự phong AAL2 bằng hai bí mật

NIST SP 800-63B-4 (ấn bản **tháng 7/2025**) phân biệt ba mức **Authenticator Assurance Level (AAL)**. AAL nói về mức tin cậy vào quá trình xác thực, không đơn thuần là số ô đăng nhập.

| Mức | Khái quát | Điều cần nhớ cho chủ đề này |
| --- | --- | --- |
| **AAL1** | Mức bảo đảm cơ bản; có thể dùng một yếu tố | Mật khẩu + PIN tĩnh không tự nâng thành AAL2 |
| **AAL2** | Cần chứng minh **hai yếu tố khác nhau** thông qua phương thức/giao thức phù hợp | Có thể là hai authenticators một yếu tố kết hợp, hoặc một authenticator đa yếu tố |
| **AAL3** | Mức cao hơn; yêu cầu khóa mật mã không xuất được và cơ chế chống phishing cùng các yêu cầu liên quan | Không phải mọi MFA hay passkey đều đạt AAL3 |

Theo [NIST SP 800-63B-4, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/), AAL2 yêu cầu **hai yếu tố khác nhau**. Một phương án AAL2 có thể dùng:

- Hai authenticators một yếu tố có vai trò bổ sung, ví dụ **mật khẩu + bằng chứng sở hữu từ một single-factor cryptographic authenticator**, hoặc
- Một **multi-factor authenticator**, ví dụ authenticator mật mã yêu cầu kích hoạt cục bộ bằng PIN hoặc sinh trắc.

**Không nên suy luận ngược:** có hai yếu tố khác loại **chưa đủ** để tự khẳng định đáp ứng toàn bộ yêu cầu AAL2. Còn phải kiểm tra loại authenticator được phép, bảo vệ kênh, cryptography, ràng buộc tài khoản, replay resistance, chính sách phiên và các yêu cầu khác. Với AAL2, NIST hiện yêu cầu verifier **cung cấp lựa chọn xác thực chống phishing**, dù không phải mọi lần dùng AAL2 đều bắt buộc chọn phương án đó. AAL3 yêu cầu authenticator mật mã có khóa riêng **không thể xuất**, bảo đảm chống phishing và các yêu cầu nghiêm ngặt hơn.

### 9.1. MFA không đồng nghĩa chống phishing

Mật khẩu + TOTP có thể là MFA nhưng attacker vẫn có thể điều hành trang đăng nhập giả và chuyển mã TOTP hợp lệ sang dịch vụ thật ngay khi người dùng nhập. Ngược lại, WebAuthn/FIDO được thiết kế để ràng buộc bằng chứng với **định danh dịch vụ (RP ID)/nguồn gốc**, giảm khả năng dùng assertion trên website giả. Đó là lý do tổ chức thường ưu tiên **phishing-resistant MFA** cho tài khoản nhạy cảm.

### 9.2. Passkey đồng bộ và khóa phần cứng

Một passkey có user verification có thể cung cấp xác thực đa yếu tố cho tài khoản, nhưng không tự đồng nghĩa **AAL3**. Chẳng hạn **syncable passkeys** có thể được sao lưu/đồng bộ private key theo mô hình được quản lý; NIST không chấp nhận loại khóa có thể xuất/sync đó cho AAL3. Cần đánh giá loại authenticator, bảo vệ khóa và các yêu cầu áp dụng theo mức assurance mục tiêu.

## 10. Cách thẩm định một hệ thống tự nhận “2FA”

Khi đánh giá một đăng nhập, đừng bắt đầu bằng câu hỏi “Có mấy bước?”. Hãy dùng sáu câu hỏi theo thứ tự:

1. **Hệ thống đang kiểm tra bằng chứng gì ở từng bước?** Password, PIN tĩnh, mã sinh từ authenticator, chữ ký khóa, sinh trắc hay một tín hiệu ngữ cảnh?
2. **Bằng chứng đó thuộc loại yếu tố nào?** Knowledge, possession hay inherence? Nếu chỉ là knowledge + knowledge, dừng kết luận: **không phải MFA**.
3. **Verifier có thật sự nhận và xác minh bằng chứng khác loại?** Ví dụ với WebAuthn phải xác minh cryptographic assertion; với OTP cần ràng buộc authenticator.
4. **Hai yếu tố có điểm lỗi chung đáng kể không?** Cùng thiết bị không được bảo vệ, cùng secret store, cùng quy trình reset yếu hoặc cùng đường nhập dễ phishing?
5. **Giao thức có chống replay, phishing và thử đoán phù hợp không?** Không chỉ quan sát UI.
6. **Đăng ký, khôi phục và thay thế yếu tố được bảo vệ thế nào?** Một liên kết reset email yếu có thể hạ thấp toàn bộ assurance.

### Mẫu phiếu đánh giá

| Trường | Cần ghi |
| --- | --- |
| Chức năng | Đăng nhập, step-up cho giao dịch, recovery, reset PIN |
| Bằng chứng bước 1 | Loại, nơi nhập, nơi xác minh, có tái sử dụng không |
| Bằng chứng bước 2 | Loại, nguồn phát hành, nơi xác minh, có ràng buộc tài khoản không |
| Các loại yếu tố | Một hay từ hai loại khác nhau |
| Giao thức / thiết bị | Password verifier, OTP verifier, WebAuthn/FIDO, smart card... |
| Phishing/replay | Cơ chế chống hoặc rủi ro tồn tại |
| Recovery | Ai có thể thêm/thay authenticator và dựa vào điều gì |
| Kết luận | SFA nhiều bước, MFA, hay thiếu thông tin để kết luận |

Với hệ thống “password + PIN do server kiểm tra”, có thể kết luận **SFA nhiều bước / hai secrets kiến thức** ngay từ bước phân loại. Với hệ thống “PIN thiết bị + chữ ký mật mã”, cần xem **bằng chứng giao thức** và chính sách để kết luận cụ thể.

## 11. Thí nghiệm tư duy: cùng một PIN, hai kiến trúc khác nhau

Giả sử một doanh nghiệp có nhân viên tên Minh, sử dụng PIN `583214` (giá trị giả định) trong hai mô hình sau.

### Mô hình A — Form đăng nhập hai bước

Minh nhập mật khẩu trên trang đăng nhập rồi nhập PIN `583214` vào trang kế tiếp. Server đã lưu/kiểm tra cả hai secrets. Khi đối tượng tấn công dựng trang giả mạo, họ có thể thu và thử lại cả hai bí mật. **Không có bằng chứng sở hữu riêng.**

**Kết luận:** hai secrets kiến thức, **không phải MFA**. Có thể có thêm rào cản với người tấn công chỉ biết một secret, nhưng rủi ro phishing chung vẫn lớn.

### Mô hình B — Khóa bảo mật cần PIN cục bộ

Minh gắn khóa bảo mật đã đăng ký vào thiết bị, nhập PIN `583214` khi authenticator yêu cầu cục bộ, rồi thiết bị ký challenge gắn với dịch vụ. Website chỉ nhận **cryptographic assertion**, không nhận PIN. Bị lộ riêng PIN cũng chưa đủ để tạo assertion nếu không có quyền kiểm soát khóa.

**Kết luận:** có thể là **MFA bằng một authenticator đa yếu tố** nếu bắt buộc kiểm tra yếu tố kích hoạt và verifier xác minh assertion đúng chuẩn.

### Vì sao cùng chuỗi số lại cho kết luận khác?

```text
Mô hình A:
    password -> verifier
    PIN tĩnh -> verifier
    Bằng chứng: người dùng biết hai secret

Mô hình B:
    PIN -> authenticator (kiểm tra cục bộ)
    authenticator giữ khóa -> tạo assertion mật mã
    assertion -> verifier
    Bằng chứng: quyền kiểm soát khóa + kích hoạt bằng PIN
```

**Không phải chuỗi PIN thay đổi bản chất**, mà là **vai trò của PIN trong giao thức và loại bằng chứng cuối cùng mà verifier thực sự xác nhận**.

## 12. Thiết kế chính sách: thay “mật khẩu + PIN tĩnh” bằng MFA thực sự

Nếu tổ chức đang triển khai hai bí mật ghi nhớ và muốn nâng mức bảo vệ, có thể xây dựng lộ trình:

### Bước 1 — Xác định yêu cầu rủi ro và assurance

Phân loại tài khoản thông thường, tài khoản có quyền nhạy cảm, người quản trị, thao tác tài chính hoặc thay đổi thông tin phục hồi. Quyết định mục tiêu chính sách thay vì chỉ yêu cầu “thêm một ô mã số”.

### Bước 2 — Chọn yếu tố sở hữu được ràng buộc

Ưu tiên authenticator có bằng chứng mật mã gắn dịch vụ và cơ chế kích hoạt phù hợp, chẳng hạn **FIDO2/WebAuthn** khi hệ thống hỗ trợ. Với hệ thống legacy, TOTP/hardware OTP có thể là bước cải thiện, nhưng cần đánh giá rủi ro phishing. SMS OTP có thể là phương án chuyển tiếp trong một số bối cảnh, không nên mặc định là mạnh nhất.

### Bước 3 — Thiết kế enrollment và recovery

Không để người chỉ biết password + PIN tĩnh có thể tự đăng ký yếu tố sở hữu mới **mà không trải qua kiểm tra bổ sung** tương xứng với rủi ro. Quy trình mất thiết bị, đổi điện thoại, cấp backup authenticator, vô hiệu hóa khóa cũ và recovery phải được kiểm soát.

### Bước 4 — Ràng buộc đúng ngữ cảnh đăng nhập

Challenge, phiên đăng nhập và identity đang xác thực phải được liên kết. Không chấp nhận OTP/recovery code lặp lại. Với WebAuthn, xác minh challenge, origin, RP ID, chữ ký, UV/UP theo policy. Không gửi PIN kích hoạt cục bộ đến server như một mật khẩu thứ ba.

### Bước 5 — Bảo vệ thử đoán và quản lý phiên

Đặt rate limiting cho password, PIN, OTP và recovery; giám sát hành vi bất thường; giới hạn quyền và thời hạn phiên; yêu cầu step-up khi rủi ro hoặc tác vụ nhạy cảm đòi hỏi. Không để một phiên đã được đăng nhập một yếu tố từ trước tự động có quyền thực hiện mọi tác vụ MFA nếu policy yêu cầu xác thực lại.

### Bước 6 — Hỗ trợ sử dụng và khôi phục có trách nhiệm

Cung cấp phương án dự phòng phù hợp cho người mất thiết bị, có nhu cầu hỗ trợ tiếp cận hoặc thiết bị không hỗ trợ công nghệ lựa chọn. Tránh tạo đường bypass yếu chỉ vì quy trình MFA khó dùng.

### Checklist triển khai

- [ ] Đã phân loại các bằng chứng theo **yếu tố**, không theo số bước.
- [ ] Không ghi nhãn “MFA” cho password + PIN tĩnh cùng loại knowledge.
- [ ] Authenticator bổ sung được ràng buộc với đúng tài khoản.
- [ ] Verifier kiểm tra đầy đủ bằng chứng, thời hạn và ngữ cảnh.
- [ ] PIN kích hoạt cục bộ không bị website yêu cầu nhập như secret trung tâm.
- [ ] Các kênh enrollment, reset, recovery và thay thiết bị có bảo vệ.
- [ ] Có giới hạn thử sai và cảnh báo hành vi bất thường.
- [ ] Có chính sách bảo vệ phiên và thao tác nhạy cảm.
- [ ] Có kiểm tra phishing và rủi ro đồng nhiễm trên cùng thiết bị.
- [ ] Có bằng chứng kiểm thử, tài liệu thiết kế và người chịu trách nhiệm.

## 13. Những điều cần kiểm tra trong thử nghiệm bảo mật

Việc phân loại yếu tố là **bài tập về thiết kế**; đánh giá triển khai cần thêm phép kiểm thử ở môi trường được cho phép. Có thể tạo bảng kiểm thử không cần viết mã:

| Ca kiểm thử | Dự kiến ở password + PIN tĩnh | Dự kiến ở authenticator mật mã được bảo vệ |
| --- | --- | --- |
| Chỉ có mật khẩu đúng | Không đăng nhập nếu PIN còn được yêu cầu | Không thể dùng khóa nếu cần yếu tố sở hữu |
| Chỉ có PIN đúng | Không đăng nhập nếu cần mật khẩu | PIN không tạo được assertion khi thiếu khóa |
| Mật khẩu và PIN đều đúng | Đăng nhập; vẫn **không phải MFA** | Không phải luồng so sánh tương đương |
| Trang giả mạo hỏi cả hai secret | Có thể thu cả hai | Không thể dùng chữ ký hợp lệ cho RP khác nếu WebAuthn xác minh đúng |
| PIN sai nhiều lần | Phải bị giới hạn đoán thử | Authenticator cần giới hạn thử activation secret |
| Gửi lại assertion cũ | Không áp dụng theo dạng này | Phải bị từ chối khi challenge không còn hợp lệ |
| Bỏ qua kiểm tra UV khi policy yêu cầu | Không có UV để kiểm tra | Phải từ chối assertion không đáp ứng UV |
| Đăng ký thiết bị mới qua recovery | Phải có kiểm soát bổ sung | Phải bảo vệ quy trình thay authenticator |
| Mất thiết bị chứa khóa | Không áp dụng | Cần cơ chế thu hồi/khôi phục có bảo vệ |

Thử nghiệm nhằm xác nhận **hành vi và bằng chứng**, không chỉ việc giao diện hiển thị nhãn “MFA enabled”. Kiểm tra trên tài khoản lab hoặc môi trường được ủy quyền; không thu thập mật khẩu, PIN hoặc sinh trắc thật của người khác.

### Nên lưu những bằng chứng nào?

- Kiến trúc và sơ đồ luồng xác thực đã được phê duyệt.
- Loại authenticator, phương thức đăng ký/ràng buộc tài khoản.
- Vị trí xác minh PIN và bằng chứng verifier nhận được.
- Điều kiện fail/retry/lockout, challenge và replay protection.
- Cách xác minh RP ID/origin/UV nếu dùng WebAuthn.
- Kiểm thử thay thế, hủy, khôi phục authenticator.
- Kết quả đối chiếu với mức AAL mà tổ chức đặt mục tiêu.

Không cần lưu **giá trị rõ của mật khẩu, PIN, private key hoặc seed OTP** để chứng minh một luồng là MFA.

## 14. Những ngộ nhận cần sửa

| Ngộ nhận | Sửa lại cho chính xác |
| --- | --- |
| “Có hai màn hình đăng nhập thì là 2FA.” | Hai màn hình có thể kiểm tra cùng một yếu tố. |
| “Password và PIN là hai yếu tố vì một cái có chữ, một cái có số.” | Cả hai đều là bí mật người dùng biết. |
| “PIN dài 12 số đủ mạnh nên trở thành yếu tố thứ hai.” | Độ mạnh bí mật không thay đổi **loại yếu tố**. |
| “PIN lưu trên một thẻ nhựa nghĩa là sở hữu.” | Chỉ đọc mã tĩnh từ thẻ không tự chứng minh quyền kiểm soát authenticator mật mã. |
| “Cứ mã sáu số là PIN kiến thức.” | OTP sáu số có thể chứng minh quyền kiểm soát authenticator; xét nguồn và giao thức. |
| “Người dùng đã mở khóa điện thoại bằng PIN thì website dùng MFA.” | Website phải thực sự nhận và xác minh bằng chứng autent của thiết bị nếu muốn tính yếu tố sở hữu. |
| “Một khóa bảo mật yêu cầu PIN tức là hai mật khẩu.” | PIN là activation secret; bằng chứng sở hữu đến từ khóa/thiết bị và assertion mật mã. |
| “MFA là chống phishing.” | Nhiều cách MFA vẫn bị phishing; cần phân biệt **phishing-resistant MFA**. |
| “Càng nhiều yếu tố thì đương nhiên đạt AAL3.” | AAL3 còn có yêu cầu về crypto, non-exportable key, phishing resistance và các đặc tính khác. |
| “Sinh trắc thay thế mọi phương pháp xác thực.” | Sinh trắc cần được dùng trong kiến trúc authenticator thích hợp; không mặc nhiên là authenticator độc lập. |
| “Có yếu tố thứ hai thì recovery không quan trọng.” | Recovery yếu có thể trở thành đường vòng để chiếm tài khoản. |
| “Cookie thiết bị tin cậy luôn là yếu tố sở hữu.” | Cookie/dấu hiệu trình duyệt không tự đạt yêu cầu của một authenticator sở hữu. |

## 15. Bài tập tình huống

### Bài tập 1 — Phân loại theo yếu tố

Một ứng dụng yêu cầu người dùng nhập mật khẩu, sau đó một PIN sáu chữ số ghi nhớ và không thay đổi trong nhiều tháng. Hãy trả lời: có mấy secrets, mấy loại yếu tố, có phải MFA không, và nên mô tả chính xác cho người dùng thế nào?

### Bài tập 2 — Hai PIN giống nhau, kết luận khác nhau

Tình huống A: PIN được máy chủ so sánh với giá trị đã đăng ký. Tình huống B: PIN được kiểm tra bên trong khóa bảo mật và không được gửi đến website; website nhận assertion chữ ký gắn với challenge của mình. Hãy chỉ ra bằng chứng sở hữu xuất hiện ở đâu và vì sao hai kết luận khác nhau.

### Bài tập 3 — Phân biệt TOTP và PIN tĩnh

Hai ô trên giao diện đều ghi “Nhập mã 6 số”. Ở luồng A mã giống nhau mọi lần; ở luồng B mã từ ứng dụng OTP thay đổi theo thời gian và được tạo từ seed trên thiết bị đã đăng ký. Hãy giải thích vì sao **nhìn vào UI không đủ** để phân loại.

### Bài tập 4 — Kiểm tra điểm lỗi chung

Một người dùng lưu password và TOTP seed trong cùng một ứng dụng đồng bộ không được bảo vệ. Dù hai loại yếu tố về lý thuyết khác nhau, hãy phân tích kịch bản xâm nhập chung và đề xuất cách giảm nguy cơ.

### Bài tập 5 — Kiểm tra WebAuthn

Một dịch vụ nói rằng mọi đăng nhập phải có PIN cục bộ với authenticator. Trong bản thiết kế, verifier kiểm tra chữ ký và challenge nhưng **bỏ qua UV**. Hãy xác định phần chính sách nào chưa được chứng minh và cách sửa quy trình kiểm chứng.

### Bài tập 6 — Thiết kế phương án thay thế

Một hệ thống hiện tại dùng password + PIN tĩnh, được quảng bá là “2FA”. Hãy viết đề xuất ngắn: cách sửa thông điệp sản phẩm, authenticator sở hữu phù hợp để bổ sung, cách ràng buộc thiết bị, giới hạn thử sai và phục hồi tài khoản.

### Bài tập 7 — Đánh giá mức AAL

So sánh: (a) password + PIN tĩnh; (b) password + OTP authenticator đã đăng ký; (c) WebAuthn có key gắn tài khoản và UV; (d) authenticator đồng bộ dùng khóa có thể xuất. Hãy chỉ ra trường hợp nào **không đáp ứng điều kiện hai yếu tố**, và vì sao không thể tự phong AAL3 chỉ từ tên công nghệ.

### Câu hỏi tự đánh giá

1. Thế nào là một *authentication factor*?
2. Vì sao hai bí mật độc lập về **giá trị** không nhất thiết độc lập về **loại yếu tố**?
3. Một PIN có thể đóng hai vai trò khác nhau nào trong xác thực?
4. Vì sao mã OTP cũng được gõ vào ô nhập nhưng có thể chứng minh yếu tố sở hữu?
5. Điều kiện nào khiến PIN kích hoạt khóa mật mã có ý nghĩa trong MFA?
6. UP và UV trong WebAuthn khác nhau ở điểm nào?
7. MFA có luôn chống phishing không?
8. Password + PIN tĩnh có đáp ứng AAL2 chỉ nhờ hai bước xác minh không?
9. Vì sao đăng ký thiết bị và account recovery phải được xem là một phần của thiết kế MFA?
10. Cần thu thập bằng chứng gì để kiểm toán tính độc lập của các yếu tố mà không làm lộ secrets?

## 16. Đáp án và lập luận mẫu

### 16.1. Đáp án ngắn cho ba câu điển hình

**Bài tập 1:** Có **hai secrets**, nhưng chỉ **một loại yếu tố — kiến thức**. Vì vậy không phải MFA. Có thể mô tả là “đăng nhập bằng mật khẩu và PIN bổ sung”, **không** tuyên bố “xác thực hai yếu tố”.

**Bài tập 2:** Ở A, máy chủ so hai giá trị bí mật nên vẫn chỉ là knowledge. Ở B, authenticator đã đăng ký sở hữu khóa mật mã, PIN chỉ dùng để kích hoạt; verifier kiểm chứng assertion, vì vậy có thể có **possession + knowledge**.

**Bài tập 5:** Verifier chưa xác nhận việc user verification bắt buộc đã xảy ra. Cần yêu cầu UV theo policy, kiểm tra UV trong assertion **cùng** chữ ký, challenge, RP ID/origin và ràng buộc tài khoản; không chỉ dựa vào một nút chạm (UP).

### 16.2. Quy trình tự chấm

Một câu trả lời đạt yêu cầu phải:

- Nêu rõ **loại yếu tố** của từng bằng chứng, không suy luận từ số bước.
- Giải thích **nơi giữ secret/khóa** và nơi thực thi kiểm tra.
- Phân biệt **xác thực MFA về mặt kiến trúc** với **mức AAL được chứng minh**.
- Xem xét phishing, replay, điểm lỗi chung và recovery.
- Đề xuất kiểm chứng dựa trên giao thức và trạng thái quan sát được, không dựa trên nhãn marketing.

## 17. Kết luận

**Mật khẩu cộng PIN tĩnh do người dùng ghi nhớ không tạo thành hai yếu tố độc lập**, vì chúng cùng thuộc nhóm **something you know**. Hai bước có thể làm khó người tấn công chỉ biết một bí mật, nhưng không thỏa định nghĩa MFA và không đủ điều kiện gọi là AAL2 chỉ nhờ số lượng secrets.

Sự khác biệt xuất hiện khi **PIN là yếu tố kích hoạt cục bộ cho một authenticator giữ khóa mật mã**: người dùng phải kiểm soát thiết bị/khóa và hoàn tất một phép kích hoạt, còn dịch vụ xác minh bằng chứng mật mã đã ràng buộc. Khi đó có thể đạt MFA, tùy giao thức, chính sách UV và các yêu cầu bảo đảm khác.

Khi đánh giá bất kỳ luồng đăng nhập nào, hãy hỏi **“Tôi đang xác minh những loại bằng chứng nào?”** thay vì **“Tôi nhìn thấy bao nhiêu ô nhập?”**. Đây là nền tảng để xây dựng MFA thực sự, tránh nhầm lẫn trong thiết kế và đánh giá đúng mức bảo đảm xác thực.

### Tài liệu tham khảo

- [NIST SP 800-63-4 — Digital Identity Guidelines, mục Authenticators](https://pages.nist.gov/800-63-4/sp800-63.html): định nghĩa ba loại yếu tố và ví dụ PIN + password không hình thành hai yếu tố.
- [NIST SP 800-63B-4 — Authentication and Authenticator Management (2025)](https://pages.nist.gov/800-63-4/sp800-63b.html): quy định xác thực và các loại authenticator.
- [NIST SP 800-63B-4 — Authenticators, Passwords, Multi-Factor Cryptographic Authentication và Activation Secrets](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): phân biệt PIN kiểm tra trung tâm và PIN cục bộ kích hoạt khóa.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): điều kiện AAL1, AAL2, AAL3 và phishing resistance.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): phân loại yếu tố, mối đe dọa, enrollment và recovery.
- [CISA — Implementing Phishing-Resistant MFA](https://www.cisa.gov/sites/default/files/publications/fact-sheet-implementing-phishing-resistant-mfa-508c.pdf): phân biệt MFA thường với giải pháp chống phishing.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn/): credential, challenge, RP ID, origin, user presence và user verification.
