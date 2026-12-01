# Hiện diện người dùng, xác minh người dùng và điều kiện đáp ứng MFA

Một khóa bảo mật yêu cầu **chạm ngón tay** khi đăng nhập. Một passkey khác yêu cầu **PIN hoặc nhận diện khuôn mặt**. Cả hai đều dùng công nghệ FIDO2/WebAuthn và đều có thể chống lại nhiều cuộc tấn công phishing, nhưng **không nhất thiết chứng minh cùng số yếu tố xác thực**.

Trong FIDO2, cần phân biệt hai tín hiệu:

- **User Presence (UP) – hiện diện người dùng:** authenticator xác nhận có tương tác hiện diện, ví dụ người dùng chạm khóa.
- **User Verification (UV) – xác minh người dùng:** authenticator kiểm tra người được phép dùng khóa, ví dụ bằng PIN cục bộ hoặc sinh trắc học.

Chạm khóa không tự động trở thành xác minh người dùng. Ngược lại, **một passkey có UV được kiểm tra đúng** có thể kết hợp quyền kiểm soát khóa mật mã (*điều sở hữu*) với PIN (*điều biết*) hoặc sinh trắc học (*đặc điểm vốn có*) trong **một lần đăng nhập**, không cần thêm màn hình OTP.

Bài thuộc chương **FIDO2, passkey và sinh trắc học** trong kiến thức **bảo mật xác thực đa yếu tố (MFA)** nói chung. Nội dung độc lập với ngôn ngữ lập trình, hệ điều hành và nhà cung cấp dịch vụ.

> **Điểm mấu chốt:** UP trả lời “có tương tác với authenticator không?”, UV trả lời “authenticator đã xác minh người dùng chưa?”. Muốn khẳng định một luồng **đáp ứng MFA**, còn phải xét **những yếu tố độc lập thực sự được kiểm tra**, chính sách của dịch vụ và mức bảo đảm của authenticator.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vai trò của **authenticator**, **relying party (RP)**, trình duyệt/client và **khóa công khai–khóa riêng** trong FIDO2/WebAuthn.
- Phân biệt UP, UV, PIN cục bộ, sinh trắc học, mở khóa thiết bị và thao tác chạm khóa.
- Đọc ý nghĩa các cờ **UP** và **UV** trong phản hồi WebAuthn ở mức khái niệm.
- Phân biệt chính sách WebAuthn `userVerification: required`, `preferred` và `discouraged`.
- Xác định khi nào một khóa chỉ có UP là **một yếu tố**, khi nào **mật khẩu + khóa** trở thành MFA và khi nào **passkey + UV** có thể là authenticator đa yếu tố.
- Hiểu vì sao **passwordless, phishing-resistant và MFA** là ba thuộc tính liên quan nhưng không đồng nghĩa.
- Đánh giá PIN/sinh trắc theo giới hạn bảo mật, quyền riêng tư và khả năng tiếp cận.
- Nhận biết tác động của **passkey đồng bộ**, credential gắn thiết bị, chính sách AAL và attestation.
- Lập checklist cho verifier, đăng ký yếu tố, xác thực lại, khôi phục và kiểm thử an toàn.

## 2. FIDO2/WebAuthn chứng minh điều gì?

FIDO2 thường gồm **WebAuthn** – chuẩn/API giữa dịch vụ, trình duyệt và authenticator – cùng **CTAP** dùng khi client giao tiếp với một số authenticator, chẳng hạn khóa bảo mật ngoài qua USB, NFC hoặc Bluetooth.

Trong quá trình đăng ký, authenticator tạo hoặc quản lý một **credential khóa công khai** cho dịch vụ. Dịch vụ lưu khóa công khai và thông tin nhận diện credential; **khóa riêng** được giữ và bảo vệ theo cơ chế của authenticator. Khi đăng nhập, authenticator **ký thử thách mới**, còn dịch vụ kiểm tra kết quả với khóa công khai đã đăng ký.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant C as Trình duyệt / Client
    participant A as Authenticator
    participant R as Dịch vụ (RP)
    U->>C: Mở đúng dịch vụ
    C->>R: Yêu cầu xác thực
    R-->>C: Challenge + RP ID + chính sách UV
    C->>A: Yêu cầu tạo assertion
    A->>U: Chạm / PIN / sinh trắc theo chính sách
    U-->>A: Tương tác cần thiết
    A-->>C: Chữ ký + authenticatorData (UP, UV...)
    C->>R: Trả WebAuthn assertion
    R->>R: Kiểm tra challenge, origin, RP ID, chữ ký, cờ
    R-->>C: Kết quả xác thực
```

Điểm mạnh của WebAuthn nằm ở việc bằng chứng mật mã **gắn với RP ID/origin dự kiến**. Một trang giả ở tên miền không phù hợp thông thường không lấy được chữ ký hợp lệ để đăng nhập vào RP thật khi client và verifier tuân thủ chuẩn.

**Chống phishing không tự có nghĩa MFA.** Một khóa mật mã chỉ chứng minh quyền kiểm soát khóa vẫn có thể chống phishing, dù chưa chứng minh yếu tố thứ hai.

## 3. User Presence (UP) là gì?

**User Presence** là phép thử tại authenticator nhằm cho thấy người dùng **có tương tác hiện diện** với thao tác mật mã.

Ví dụ thường gặp:

- Chạm nút hoặc vùng cảm ứng trên khóa bảo mật.
- Chấp thuận thao tác hiện diện theo cơ chế của authenticator.
- Thực hiện một tương tác mà thiết bị sử dụng làm dấu hiệu người dùng đang có mặt.

Trong dữ liệu authenticator của WebAuthn, cờ **UP** cho biết phép thử hiện diện đã thành công. Đối với luồng assertion WebAuthn chuẩn, verifier kiểm tra UP theo quy tắc của giao thức.

### UP không chứng minh những điều nào?

UP **không mặc nhiên chứng minh**:

- Người đang chạm là chủ sở hữu hợp pháp của tài khoản.
- Đã nhập PIN hoặc kiểm tra vân tay/khuôn mặt.
- Người đó đã đọc và hiểu nội dung giao dịch đang thực hiện.
- Thiết bị đã xác minh danh tính thực ngoài đời của người dùng.
- Authenticator đạt một mức bảo đảm AAL cụ thể.

Ví dụ: một khóa bảo mật không bật PIN, ai cầm khóa và chạm được vào nó **có thể** làm phép thử UP. Đó có thể là bằng chứng về **quyền kiểm soát một vật sở hữu**, nhưng chưa phải bằng chứng về **điều biết** hoặc **sinh trắc học**.

**UP không tương đương “xác nhận đúng giao dịch”.** Đối với thao tác chuyển tiền hoặc cấp quyền lớn, hệ thống cần cơ chế xác nhận ngữ cảnh, phân quyền và kiểm soát phiên riêng.

## 4. User Verification (UV) là gì?

**User Verification** là quá trình authenticator **xác minh cục bộ một người được phép sử dụng credential**, trước hoặc trong thao tác mật mã theo cơ chế mà authenticator hỗ trợ.

Một số phương thức:

| Cơ chế UV | Loại yếu tố đóng góp | Phạm vi |
| --- | --- | --- |
| **PIN của khóa bảo mật** | Điều người dùng biết | PIN được kiểm tra trong cơ chế của authenticator |
| **PIN/mật mã cục bộ của thiết bị** | Điều người dùng biết | Có thể được nền tảng dùng để kích hoạt credential theo chính sách |
| **Vân tay** | Đặc điểm sinh trắc | So khớp ở thiết bị/authenticator |
| **Khuôn mặt** | Đặc điểm sinh trắc | So khớp qua cơ chế xác minh tại thiết bị |
| **Phương thức cục bộ khác** | Tùy cơ chế được chứng thực | Phải đánh giá authenticator và chính sách áp dụng |

Khi phép kiểm tra cục bộ thành công, authenticator có thể đặt cờ **UV** trong dữ liệu WebAuthn đã được bảo vệ bằng chữ ký. RP xác minh **cờ và chữ ký**, chứ thông thường **không nhận PIN, ảnh khuôn mặt hoặc mẫu vân tay thô**.

### UV có ý nghĩa gì, và không có ý nghĩa gì?

UV cho RP bằng chứng rằng **authenticator báo đã thực hiện xác minh người dùng** theo cơ chế của nó. Tuy nhiên:

- Cờ UV **không cho biết nhất thiết là vân tay hay PIN** đã được dùng.
- Nó **không tự xác định tên hay danh tính pháp lý** của người vừa xác minh.
- Nếu nhiều người cùng biết PIN hoặc được đăng ký sinh trắc trên một thiết bị dùng chung, UV không thể tự phân biệt họ ở cấp RP.
- Độ tin cậy của UV phụ thuộc **authenticator, cấu hình, bảo vệ khóa, đường dẫn client và bằng chứng nguồn gốc thiết bị** khi chính sách cần.

**Không dùng câu “đã chạm khóa” thay cho “đã xác minh người dùng”.** Hai sự kiện có mục đích bảo mật khác nhau.

## 5. Bảng đối chiếu UP và UV

| Câu hỏi | **UP – hiện diện** | **UV – xác minh** |
| --- | --- | --- |
| Điều gì được xác nhận? | Có tương tác với authenticator | Có xác minh người được phép dùng authenticator |
| Ví dụ | Chạm khóa | PIN, vân tay, khuôn mặt |
| Có yêu cầu bí mật/đặc điểm cá nhân không? | Không nhất thiết | Có cơ chế xác minh cục bộ tương ứng |
| Cờ trong WebAuthn | `UP` | `UV` |
| Một mình đủ tạo MFA không? | **Không** | **Chưa thể kết luận nếu tách khỏi quyền kiểm soát khóa và chính sách** |
| Có thể được dùng trong một thao tác? | Có | Có |
| Liên quan đến bằng chứng sở hữu khóa? | Thể hiện tương tác với authenticator | Bổ sung yếu tố kích hoạt việc dùng khóa |
| Có tự chứng minh đúng giao dịch hay đúng người ngoài đời? | Không | Không |

**Cả UP và UV đều không thay thế chữ ký WebAuthn.** Chữ ký chứng minh quyền kiểm soát khóa của credential; UP/UV cung cấp thông tin về **cách authenticator cho phép thực hiện thao tác đó**.

## 6. Khi nào một thao tác xác thực được coi là MFA?

MFA đòi **ít nhất hai loại yếu tố xác thực khác nhau** được chứng minh theo một quy trình đủ tin cậy.

Ba nhóm yếu tố phổ biến:

1. **Điều biết:** mật khẩu, PIN hoặc bí mật kích hoạt mà người dùng nhớ.
2. **Điều sở hữu/kiểm soát:** khóa bảo mật, thiết bị/authenticator giữ khóa mật mã.
3. **Đặc điểm vốn có:** sinh trắc học được xác minh theo cơ chế phù hợp.

Trong WebAuthn, có hai cách cấu thành MFA cần phân biệt.

### Cách A — Hai authenticator/yếu tố phối hợp

Một dịch vụ yêu cầu:

- **Mật khẩu tài khoản** được verifier kiểm tra.
- **Khóa FIDO chỉ cần UP** được verifier xác thực bằng chữ ký hợp lệ.

Nếu mật khẩu và việc kiểm soát khóa là **hai bằng chứng độc lập**, đó có thể là MFA: *điều biết + điều sở hữu*. Khóa FIDO không nhất thiết phải có PIN riêng trong trường hợp này.

### Cách B — Một authenticator mật mã đa yếu tố

Một passkey/authenticator có:

- Khóa mật mã được bảo vệ và chỉ authenticator được phép sử dụng.
- **PIN hoặc sinh trắc cục bộ** cần thiết để kích hoạt thao tác xác thực.
- Dữ liệu WebAuthn có **UV hợp lệ**, RP kiểm tra và enforce đúng.

Khi các điều kiện kỹ thuật và chính sách đáp ứng, đây có thể là một **multi-factor cryptographic authenticator**: quyền kiểm soát khóa + yếu tố kích hoạt. Người dùng có thể đăng nhập **không mật khẩu tài khoản** mà vẫn có MFA.

**Không chỉ đếm số bước trên giao diện.** Một lần dùng passkey với UV có thể kiểm tra hai yếu tố; hai màn hình hỏi mật khẩu và câu hỏi bí mật vẫn chỉ thuộc một nhóm *điều biết*.

## 7. Ma trận trường hợp: UP, UV và MFA

| Luồng | Có UP/UV? | Những yếu tố thực sự tham gia | Có thể đáp ứng MFA? |
| --- | --- | --- | --- |
| Mật khẩu duy nhất | Không áp dụng WebAuthn | Điều biết | **Không** |
| Khóa FIDO chỉ chạm, không mật khẩu | UP, không UV | Quyền kiểm soát khóa | **Không chỉ nhờ UP** |
| Mật khẩu + khóa FIDO chỉ chạm | UP, không UV trên khóa | Điều biết + sở hữu khóa | **Có**, nếu cả hai được xác minh đúng |
| Passkey + PIN cục bộ, không mật khẩu | UP/UV hợp lệ theo giao thức | Sở hữu khóa + điều biết | **Có thể có**, nếu authenticator/policy đáp ứng |
| Passkey + sinh trắc cục bộ, không mật khẩu | UP/UV hợp lệ theo giao thức | Sở hữu khóa + đặc điểm vốn có | **Có thể có**, nếu authenticator/policy đáp ứng |
| Passkey được chấp nhận khi UV không có | UP, UV = 0 | Thường chỉ chứng minh khóa | **Không tự đáp ứng MFA** nếu không có yếu tố khác |
| Hai mật khẩu liên tiếp | Không áp dụng WebAuthn | Hai lần “điều biết” | **Không** |
| Mật khẩu + passkey có UV | UP/UV nếu được enforce | Có thể có nhiều yếu tố | **Có**, nhưng không được suy ra mức AAL cao chỉ từ số bước |

**“Có thể có”** không phải lời chứng nhận AAL hay FIPS. Cần xác minh cơ chế kích hoạt, quyền kiểm soát khóa, khả năng xuất/đồng bộ, cách verifier xử lý UV và vòng đời đăng ký/khôi phục.

### Ví dụ dễ mắc sai lầm

Một dịch vụ **không yêu cầu UV**; người dùng đăng nhập bằng khóa chỉ cần chạm. Nhà cung cấp gọi sản phẩm là “passwordless MFA” vì không có mật khẩu và có khóa FIDO. Đây là tuyên bố **không được suy ra chỉ từ luồng vừa mô tả**: dịch vụ đã có xác thực mật mã chống phishing, nhưng chưa chứng minh yếu tố thứ hai.

Ngược lại, khóa chỉ chạm có thể **là yếu tố thứ hai rất hữu ích** khi được ghép với mật khẩu tài khoản.

## 8. WebAuthn yêu cầu UV ở mức nào?

WebAuthn cho phép RP thể hiện nhu cầu xác minh người dùng qua ba giá trị:

| `userVerification` | Ý định của RP | Hệ quả với xác thực |
| --- | --- | --- |
| `required` | **Bắt buộc UV** | Nếu không thực hiện được UV, luồng phải thất bại; RP kiểm tra UV trong phản hồi |
| `preferred` | **Ưu tiên UV** | Có thể chấp nhận phản hồi không có UV, tùy chính sách |
| `discouraged` | **Không yêu cầu/không mong UV** | Không nên dựa vào UV để xác nhận MFA; không có nghĩa cấm mọi authenticator tự xác minh |

Đây là chính sách được gửi trong **yêu cầu tạo/lấy credential**, nhưng **quyết định tin cậy cuối cùng phải nằm ở verifier**.

### Cạm bẫy với `preferred`

Nếu ứng dụng muốn **bắt buộc MFA** nhưng gửi `preferred`, một authenticator có thể trả phản hồi **UV = 0**. Nếu backend vẫn cho đăng nhập như một trường hợp MFA, hệ thống đã **nâng mức bảo đảm sai**.

Vì vậy, với luồng passwordless cần UV để đáp ứng MFA:

- RP yêu cầu `userVerification: required` theo giao thức.
- RP kiểm tra cờ UV trong kết quả đã xác minh chữ ký.
- Nếu UV không có, RP **không ghi nhận “đã đạt MFA”**; từ chối hoặc yêu cầu một yếu tố khác tùy chính sách.
- Kiểm tra nhất quán cả **đăng ký** và **đăng nhập**, tránh đăng ký cấu hình một kiểu, thực thi kiểu khác.

**Tuy nhiên, `required` + UV = 1 chưa phải chứng nhận AAL hoàn chỉnh**. Còn phải xét cơ chế authenticator, quản lý credential, khôi phục tài khoản và các yêu cầu khác.

## 9. UP/UV được đưa vào bằng chứng mật mã như thế nào?

Trong WebAuthn, authenticator trả về **authenticatorData**. Trong đó có:

- Giá trị băm của **RP ID** (`rpIdHash`).
- Byte cờ, gồm **UP** và **UV**.
- Một số trạng thái/metadata liên quan, có thể có counter hoặc dữ liệu mở rộng.

Khi xác thực, authenticator tạo chữ ký trên dữ liệu authenticator và bản băm của dữ liệu client chứa **challenge/origin**. Nhờ vậy verifier có thể kiểm tra rằng các cờ liên quan là một phần của kết quả được bảo vệ bằng chữ ký **từ đúng credential**.

```text
Yêu cầu từ RP:
  challenge + RP ID + userVerification policy
                     |
                     v
Authenticator thực hiện xác thực:
  (tương tác UP) + (xác minh UV nếu cần)
                     |
                     v
Kết quả:
  authenticatorData { rpIdHash, flags: UP/UV/... }
  clientDataJSON { challenge, origin, type, ... }
  signature
                     |
                     v
RP xác minh chữ ký + challenge + RP ID + origin
  và kiểm tra UP/UV đúng chính sách
```

**Không lấy cờ UV từ một giá trị do client tự khai báo không được bảo vệ rồi tin ngay.** Trạng thái phải được lấy từ **phản hồi WebAuthn đã được xác minh đúng**, và credential phải gắn với tài khoản được yêu cầu.

## 10. Verifier phải kiểm tra những gì?

Một RP triển khai WebAuthn nên có ít nhất các điều kiện tương ứng với thuật toán kiểm tra của chuẩn:

1. **Challenge** khớp yêu cầu vừa phát, có hạn, gắn với giao dịch/phiên đang xử lý.
2. **Origin** phù hợp ứng dụng/tên miền được RP chấp nhận, gồm các quy tắc đặc biệt chỉ khi được cấu hình rõ.
3. **RP ID** khớp và `rpIdHash` trong authenticatorData chính xác.
4. **Loại tác vụ** đúng: phản hồi xác thực không bị nhầm với đăng ký.
5. **Credential ID/public key** thuộc đúng tài khoản/được phép cho yêu cầu hiện tại.
6. **Chữ ký** hợp lệ và che phủ dữ liệu chuẩn quy định.
7. **UP** đáp ứng yêu cầu kiểm tra hiện diện theo WebAuthn.
8. **UV** bằng 1 nếu RP yêu cầu user verification.
9. Những thông tin bổ sung như **counter, backup flags, extensions** được xử lý đúng theo định nghĩa và chính sách.
10. **Chống replay và kiểm soát phiên**: một phản hồi không được dùng lại cho yêu cầu khác, và sau đăng nhập quyền được cấp phù hợp.

**Quy trình không chỉ là “nhìn UV = 1”.** Một cờ UV lấy từ phản hồi không có chữ ký hợp lệ hoặc gắn sai challenge/RP **không chứng minh gì đáng tin cậy**.

### Luồng quyết định mẫu (giả mã trung lập)

```text
Khi nhận kết quả WebAuthn:
    Nếu challenge / origin / RP ID / credential không hợp lệ:
        TỪ CHỐI

    Nếu chữ ký không hợp lệ:
        TỪ CHỐI

    Nếu không có UP theo điều kiện giao thức:
        TỪ CHỐI

    Nếu chính sách yêu cầu UV:
        Nếu UV != 1:
            TỪ CHỐI hoặc yêu cầu yếu tố khác
        Ngược lại:
            đánh dấu đã đáp ứng yêu cầu UV cho giao dịch

    Nếu chính sách cần hai yếu tố:
        XÁC MINH thực sự có hai loại yếu tố được chứng minh
        Không suy diễn chỉ từ tên thiết bị hay chữ "passkey"

    Nếu mọi điều kiện đều đạt:
        CẤP PHIÊN và mức bảo đảm được phép
```

Đây là **mô hình kiểm tra**, không phải mã nguồn có thể chạy; triển khai thực tế cần thư viện/stack WebAuthn tuân thủ chuẩn và các kiểm soát phiên, đăng ký, thu hồi phù hợp.

## 11. PIN của authenticator khác mật khẩu tài khoản

Hai chuỗi ký tự người dùng nhập có thể trông giống nhau nhưng khác **nơi kiểm tra** và **mục đích**.

| Đặc điểm | Mật khẩu tài khoản | PIN kích hoạt authenticator |
| --- | --- | --- |
| Thành phần kiểm tra | Dịch vụ/verifier hoặc hệ thống xác thực tương ứng | Authenticator hoặc môi trường cục bộ được tin cậy |
| Mục đích | Chứng minh điều biết với dịch vụ | Cho phép sử dụng khóa riêng đang được bảo vệ |
| Có cần gửi nguyên PIN đến RP? | Không áp dụng cho PIN; mật khẩu đi qua luồng xác thực của dịch vụ | **Không**; RP thường chỉ nhận bằng chứng WebAuthn |
| Lộ PIN có đủ dùng passkey từ xa không? | Không cùng ngữ cảnh | Thường **chưa đủ** nếu kẻ tấn công không có quyền kiểm soát credential/thiết bị |
| Rủi ro chính | Phishing, tái sử dụng, đoán mật khẩu | PIN yếu, nhập nhầm giao diện, lộ thiết bị, giới hạn thử |

PIN nội bộ của khóa bảo mật là **activation secret**; nó không biến thành “mật khẩu website” chỉ vì người dùng phải nhập số. Authenticator phải hạn chế thử sai và bảo vệ quyền sử dụng private key theo mức bảo đảm cần đạt.

**Không tự kết luận một thiết bị đang mở khóa là RP đã có UV cho một assertion mới.** Cần xem cơ chế WebAuthn thực sự được thực hiện và UV flag của kết quả được kiểm tra.

## 12. Vân tay, khuôn mặt và sinh trắc học có vai trò gì?

Sinh trắc học có thể được authenticator sử dụng để **kích hoạt quyền dùng khóa**. Trong mô hình WebAuthn thông thường:

1. Thiết bị tiếp nhận mẫu sinh trắc (ví dụ ảnh/vân tay).
2. Cơ chế cục bộ so sánh với dữ liệu tham chiếu được bảo vệ.
3. Nếu thành công, authenticator cho phép thực hiện thao tác mật mã.
4. RP nhận **chữ ký và tín hiệu UV** theo WebAuthn, **không cần nhận mẫu vân tay/khuôn mặt gốc**.

NIST SP 800-63B-4 nhấn mạnh **đặc điểm sinh trắc không phải một authenticator độc lập tự nó**: khi dùng làm yếu tố xác thực, cần gắn với authenticator vật lý theo yêu cầu phù hợp.

### Các rủi ro đặc thù

- **False match/false non-match:** nhận nhầm hoặc từ chối nhầm người hợp lệ.
- **Presentation attack:** dùng bản sao dấu vân tay, ảnh, mặt nạ hoặc kỹ thuật đánh lừa cảm biến.
- **Dữ liệu sinh trắc bị lộ:** khó “thay mới” vân tay như thay PIN.
- **Dùng chung thiết bị:** nhiều người có thể được đăng ký sinh trắc, UV không xác định riêng ai ở dịch vụ.
- **Khả năng tiếp cận:** không phải ai cũng dùng được một loại cảm biến.

**Biện pháp tốt:** ưu tiên xử lý sinh trắc tại thiết bị, bảo vệ dữ liệu tham chiếu, giới hạn thử, có chống giả mạo thích hợp và cho phép một phương án kích hoạt thay thế như PIN **khi chính sách cho phép**.

### UV không phải “website vừa quét khuôn mặt của bạn”

RP thường không có dữ liệu để biết **vừa dùng khuôn mặt, vân tay hay PIN**. Nó nhận một tín hiệu đã được authenticator bảo vệ. Nếu chính sách pháp lý/thiết bị yêu cầu chính xác phương thức xác minh hoặc phần cứng cụ thể, cần cơ chế đánh giá và bằng chứng bổ sung; không suy ra chỉ từ UV = 1.

## 13. Sinh trắc học không đồng nghĩa nhận diện danh tính ngoài đời

Ba khái niệm cần tách:

- **Biometric recognition:** máy kiểm tra một đặc điểm sinh trắc có khớp dữ liệu tham chiếu hay không.
- **User Verification (UV):** authenticator xác nhận một người được phép dùng credential theo cơ chế cục bộ.
- **Identity proofing:** tổ chức kiểm tra danh tính thực của người đăng ký, một quá trình riêng.

Một kẻ tấn công có thể đăng ký **thiết bị của mình** vào tài khoản người khác thông qua quy trình khôi phục yếu. Sau đó họ dùng **vân tay thật của chính mình** để thực hiện UV trên thiết bị đó. UV thành công, nhưng **liên kết tài khoản–authenticator đã sai từ lúc đăng ký**.

Vì vậy, **UV không sửa được enrollment bị lạm dụng**. Muốn an toàn phải bảo vệ cả lúc cấp credential, thêm/xóa passkey, khôi phục và thu hồi tài khoản.

## 14. Cần xác minh lại mỗi lần hay chỉ cần từng mở khóa máy?

Với những thao tác nhạy cảm, nhiều người nghĩ cứ **UV = 1** nghĩa là người dùng vừa quét vân tay trong giây trước. Suy luận này không luôn đúng.

Tùy authenticator/nền tảng, việc xác minh cục bộ có thể được **quản lý theo phiên hoặc cơ chế kích hoạt**. Một kết quả UV chứng minh authenticator báo đã áp dụng user verification trong giao dịch theo quy tắc của nó; RP **không được tự suy ra thời điểm quét sinh trắc chính xác hoặc một màn hình nhắc cụ thể** chỉ từ cờ UV.

Với hệ thống cần xác thực lại cho giao dịch giá trị cao:

- Xác định **mức bảo đảm** và **độ mới của phiên** mà nghiệp vụ cần.
- Phát một **yêu cầu WebAuthn mới** có challenge riêng và yêu cầu UV thích hợp.
- Bảo đảm chính sách authenticator/activation factor phù hợp với yêu cầu; với chuẩn nghiêm ngặt, xem yêu cầu kích hoạt trong từng sự kiện.
- Kết hợp xác nhận **ngữ cảnh giao dịch** nếu cần (đối tượng nhận, số tiền, quyền sắp cấp).
- Không dùng cờ UV thay thế bảo vệ thiết bị, session hoặc kiểm tra quyền.

**Step-up authentication** là yêu cầu tăng bảo đảm ở thời điểm rủi ro cao. Nó không đồng nghĩa với việc cứ hiển thị thêm một nút xác nhận chung chung.

## 15. Passwordless, MFA và chống phishing là ba thuộc tính khác nhau

Hãy đánh giá riêng:

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Passwordless** | Có bỏ yêu cầu nhập mật khẩu tài khoản trong luồng này không? | Passkey đăng nhập trực tiếp |
| **MFA** | Có hai loại yếu tố độc lập được chứng minh không? | Khóa sở hữu + PIN/biometric, hoặc mật khẩu + khóa |
| **Phishing-resistant** | Bằng chứng có ràng buộc mật mã với dịch vụ đích để không thể dùng lại từ origin giả thông thường không? | WebAuthn với RP ID/origin được xác minh đúng |

Ví dụ một khóa FIDO chỉ chạm có thể **passwordless và phishing-resistant** nhưng chưa đủ **MFA** nếu không có yếu tố khác. Một luồng mật khẩu + TOTP là **MFA** nhưng không passwordless và không có cơ chế chống phishing dựa trên origin như WebAuthn. Một passkey có UV được enforce đúng có thể hội tụ **cả ba**, tùy cấu hình và yêu cầu bảo đảm.

**Không dùng một nhãn tiếp thị thay cho đánh giá kỹ thuật.**

## 16. Các dạng authenticator FIDO và tác động tới MFA

| Authenticator | Dấu hiệu hiện diện | Khả năng UV | Lưu ý khi kết luận MFA |
| --- | --- | --- | --- |
| **Khóa FIDO chỉ chạm** | Chạm khóa | Có thể không có | Là yếu tố sở hữu; cần thêm yếu tố độc lập |
| **Khóa bảo mật có PIN** | Tương tác với khóa | PIN nếu được yêu cầu/kiểm tra | Có thể là authenticator đa yếu tố |
| **Khóa có cảm biến sinh trắc** | Tương tác với khóa | Sinh trắc/PIN tùy thiết kế | Kiểm tra chính sách UV và nguồn gốc thiết bị |
| **Platform authenticator trên điện thoại** | Tương tác ở điện thoại | PIN/sinh trắc theo hệ điều hành | Không tự suy ra mức bảo đảm từ thương hiệu máy |
| **Passkey đồng bộ** | Tương tác trên thiết bị nhận khóa | UV cục bộ tùy chính sách | Đánh giá bảo vệ sync account và khả năng xuất khóa |
| **Passkey gắn thiết bị** | Tương tác ở thiết bị chứa khóa | UV tùy thiết kế | Kiểm tra thật khả năng không xuất khóa nếu policy yêu cầu |

**Tên thiết bị không bảo đảm UV luôn xảy ra.** Cùng một khóa có thể được dùng với chính sách UV khác nhau giữa các dịch vụ hoặc các thao tác.

### Đăng nhập trên máy tính bằng passkey trong điện thoại

Khi dùng cơ chế xác thực qua thiết bị khác (*cross-device/hybrid*), trình duyệt có thể phối hợp với điện thoại để thực hiện một yêu cầu WebAuthn. Số thiết bị không phải tiêu chí trực tiếp của MFA. Điều cần xem vẫn là **credential, quyền kiểm soát khóa, UP/UV, RP binding và việc verifier xác minh kết quả**.

Một QR dùng để bắt đầu kết nối thiết bị **không tự trở thành yếu tố xác thực**; bảo đảm đến từ các bước mật mã và xác minh người dùng thực sự diễn ra.

## 17. Passkey đồng bộ, khóa gắn thiết bị và mức bảo đảm

**Passkey đồng bộ** có thể cho phép một private key/credential được khôi phục hoặc đồng bộ sang thiết bị khác thông qua một *sync fabric*. **Device-bound credential** có thể được thiết kế để khóa không xuất khỏi thiết bị/authenticator nhất định.

Cả hai đều có thể dùng WebAuthn và chống phishing khi được triển khai đúng. Tuy nhiên **khả năng xuất khóa và cơ chế quản lý** ảnh hưởng đến mức bảo đảm.

Theo **NIST SP 800-63B-4**:

- **AAL2** yêu cầu hai loại yếu tố; có thể dùng một authenticator mật mã đa yếu tố hoặc sự kết hợp phù hợp của hai yếu tố.
- Passkey đồng bộ có thể được dùng ở **AAL2**, với các điều kiện bảo vệ khóa, sync fabric, xác minh người dùng và các kiểm soát cần thiết.
- **AAL3** yêu cầu authenticator mật mã có **khóa riêng không xuất được**, khả năng chống phishing, bảo vệ phần cứng và các điều kiện bổ sung; **syncable authenticator không được sử dụng tại AAL3** theo chuẩn này.

**Không có phép suy luận “UV = 1 → AAL3”**, kể cả khi UV thực hiện bằng sinh trắc học. AAL3 còn phụ thuộc nhiều điều kiện ngoài UP/UV, gồm việc bảo vệ khóa không xuất được và yêu cầu chứng nhận thích hợp.

### Các cờ backup của WebAuthn

Bên cạnh UP/UV, WebAuthn có:

- **BE – Backup Eligibility:** credential có được phép sao lưu/đồng bộ theo thiết kế hay không.
- **BS – Backup State:** credential hiện được báo ở trạng thái đã sao lưu hay chưa.

BE và BS có thể hỗ trợ đánh giá chính sách; **BE = 0 hoặc BS = 0 không tự chứng minh** credential đạt toàn bộ yêu cầu phần cứng/AAL3. Một RP cần xem thêm bằng chứng về authenticator, attestation và điều kiện bảo vệ khóa theo mức bảo đảm mục tiêu.

## 18. Attestation làm được gì, không làm được gì?

**Attestation** có thể cung cấp thông tin về **loại, nguồn gốc hoặc thuộc tính của authenticator** tại giai đoạn đăng ký, giúp RP tăng độ tin cậy vào khả năng bảo vệ khóa và cơ chế UV.

Nhưng:

- Không phải tất cả authenticator đều cung cấp attestation giống nhau.
- Một RP có thể không cần attestation chi tiết cho dịch vụ đại chúng có rủi ro vừa phải.
- Attestation không thay việc kiểm tra **chữ ký và cờ UV trong từng assertion**.
- Nó không chứng minh người đang xác thực chính là cá nhân đã được tổ chức kiểm tra danh tính.
- Chính sách attestation quá hạn chế có thể khiến người dùng chuyển sang phương thức **yếu hơn** như SMS OTP.

**Cần cân bằng bảo mật và khả năng triển khai.** Trong môi trường doanh nghiệp yêu cầu khóa phần cứng đã quản lý, attestation/thiết bị được kiểm soát có thể quan trọng; với người dùng đại chúng, nên đánh giá rủi ro trước khi yêu cầu một hệ sinh thái khóa duy nhất.

## 19. Kịch bản đe dọa: UP/UV đúng nhưng tài khoản vẫn có thể bị chiếm

### Kịch bản A — Mất khóa chỉ chạm

Kẻ tấn công lấy được khóa FIDO vốn không cần PIN. Nếu dịch vụ chỉ yêu cầu khóa này để đăng nhập, người giữ khóa có thể cố sử dụng nó.

**Kết luận:** UP chỉ xác nhận tương tác; không chứng minh người cầm khóa là chủ tài khoản. Cần UV hoặc yếu tố khác, khả năng thu hồi credential và phương án dự phòng.

### Kịch bản B — Passkey có UV nhưng enrollment bị lạm dụng

Kẻ tấn công chiếm được một phiên tài khoản và đăng ký passkey của chính mình vì dịch vụ không yêu cầu xác thực lại. Về sau họ dùng PIN hợp lệ của mình để làm UV.

**Kết luận:** UV chỉ chứng minh người được phép dùng **credential đang đăng ký**; nếu việc đăng ký sai, UV không cứu được quyền sở hữu tài khoản. Bảo vệ enrollment/recovery là bắt buộc.

### Kịch bản C — Thiết bị nhiễm mã độc

Kẻ tấn công không xuất được khóa riêng, nhưng điều khiển trình duyệt khi phiên đã được tạo, hoặc lạm dụng thao tác trong phiên người dùng.

**Kết luận:** Phishing resistance và UV không thay thế bảo vệ endpoint, cookie/session, phân quyền và kiểm soát giao dịch.

### Kịch bản D — Không có UV nhưng backend ghi “MFA = true”

RP yêu cầu WebAuthn theo kiểu `preferred`, nhận UV = 0 và vẫn gắn nhãn phiên là đa yếu tố dù không có mật khẩu hay phương thức thứ hai.

**Kết luận:** Đây là **lỗi chính sách xác thực**. RP phải enforce UV hoặc kết hợp yếu tố khác trước khi cấp mức bảo đảm MFA.

### Kịch bản E — Fallback yếu hơn passkey

Dịch vụ bắt buộc passkey + UV ở màn hình chính nhưng cho phép xóa passkey qua email hoặc help desk với thông tin dễ biết.

**Kết luận:** Luồng chính mạnh không bảo đảm toàn bộ vòng đời. Cần kiểm soát khôi phục, thông báo, log và thu hồi phiên.

## 20. Thiết kế xác thực lại (step-up) cho thao tác nhạy cảm

Những thao tác nên được đánh giá để yêu cầu **mức bảo đảm cao hơn hoặc xác thực lại**:

- Thêm/xóa passkey, khóa bảo mật hoặc thiết bị tin cậy.
- Thay email/số điện thoại khôi phục.
- Đổi quyền quản trị, xuất dữ liệu nhạy cảm.
- Chuyển tiền hoặc thay thông tin thụ hưởng.
- Mở phiên mới trên thiết bị/địa điểm bất thường khi chính sách đánh giá rủi ro yêu cầu.

### Cách ra quyết định

| Điều kiện | Quyết định mẫu |
| --- | --- |
| Phiên mới, WebAuthn UV hợp lệ và policy đủ | Cho phép thao tác trong quyền được cấp |
| Phiên cũ cần thao tác nhạy cảm | Yêu cầu một assertion WebAuthn mới với UV hoặc một step-up khác |
| WebAuthn chỉ UP, nhưng thao tác đòi MFA | Yêu cầu yếu tố bổ sung; không nâng mức bảo đảm tự động |
| Không có authenticator đạt policy | Từ chối thao tác hoặc chuyển sang quy trình recovery được kiểm soát |
| Vừa thay MFA/khôi phục tài khoản | Giám sát bổ sung, có thể giới hạn tạm hành động nhạy cảm theo chính sách |

**Xác thực lại phải gắn với đúng mục đích và phiên**. Không chấp nhận một kết quả WebAuthn từ giao dịch A làm bằng chứng cho giao dịch B nếu không có ràng buộc phù hợp. Với giao dịch đặc biệt, phải quan tâm tới việc **người dùng nhìn thấy và phê duyệt đúng nội dung**, không chỉ yêu cầu chạm khóa.

## 21. Đăng ký, thay thế, thu hồi và phục hồi

Một cơ chế MFA phụ thuộc cả vòng đời authenticator.

### Khi đăng ký

- Người dùng đã xác thực đủ mạnh để **thêm credential mới**.
- RP phát challenge mới và xác minh registration response.
- RP ghi đúng **credential ID/public key** vào tài khoản.
- RP kiểm tra UV nếu chính sách enrollment yêu cầu.
- RP lưu các thuộc tính cần thiết về loại authenticator/khả năng backup theo chính sách và quyền riêng tư.
- Thông báo qua kênh hiện hữu khi credential mới được thêm.

### Khi thay thiết bị

- Không mặc định ai đang có phiên còn hiệu lực đều được thêm passkey mới.
- Với thiết bị mất, có phương án dự phòng đã được đăng ký hoặc quy trình xác minh phục hồi độc lập.
- Thu hồi credential không còn tin cậy; rà soát cả **session và token đang sống**.

### Khi phục hồi tài khoản

- Không cho phép đường recovery dễ dàng hạ cấp thành chỉ email/SMS nếu mức bảo đảm yêu cầu mạnh hơn.
- Bộ phận hỗ trợ có quyền reset phải được phân quyền, xác minh đúng người và có log/phê duyệt phù hợp.
- Đảm bảo người dùng hợp lệ còn khả năng tiếp cận khi không dùng được sinh trắc học.

**Đường yếu nhất thường là đường kẻ tấn công sẽ chọn**, kể cả khi UP/UV của luồng chính được triển khai đúng.

## 22. Kiểm thử theo ma trận đầu vào và kết quả

Các ca dưới đây chỉ nên thực hiện trên **tài khoản, thiết bị và dịch vụ thử nghiệm được phép**.

| Ca thử | Kỳ vọng |
| --- | --- |
| Khóa chỉ chạm trả UP=1, UV=0; dịch vụ đòi UV | **Từ chối** |
| Passkey UV=1, chữ ký/challenge không hợp lệ | **Từ chối** |
| Passkey UV=1, RP ID hoặc origin không khớp | **Từ chối** |
| Mật khẩu đúng + khóa UP=1; policy chấp nhận hai yếu tố độc lập | Có thể **đạt MFA** |
| Khóa UP=1 không mật khẩu, không UV; policy đòi MFA | **Từ chối hoặc step-up** |
| Dùng `preferred` và nhận UV=0 | Không được mặc định ghi nhận MFA |
| UV=1 nhưng credential thuộc tài khoản khác | **Từ chối** |
| Replay assertion từ challenge đã dùng | **Từ chối** |
| Người dùng hủy PIN/sinh trắc khi `required` | Không hoàn tất xác thực |
| Khóa bị thu hồi vẫn thử đăng nhập | **Từ chối** |
| Thêm passkey mới từ một phiên bảo đảm thấp | Yêu cầu xác thực lại/kiểm soát phù hợp |
| Thiết bị không hỗ trợ sinh trắc nhưng hỗ trợ PIN | Có đường thay thế hợp lệ nếu policy cho phép |
| Passkey đồng bộ được dùng cho yêu cầu AAL3 của NIST | **Không được coi đạt AAL3** |
| Xóa authenticator nhưng session cũ còn sống | Xử lý theo chính sách thu hồi phiên, không coi revoke đã đủ |
| Đổi yếu tố qua help desk với thông tin công khai | Không được tự động chấp nhận reset |

**Không chỉ kiểm tra “đăng nhập thành công”.** Mỗi case cần ghi: chính sách UV được yêu cầu, UP/UV thực tế trong phản hồi **đã xác minh**, tài khoản/credential, kết quả từ chối/cho phép và tác động tới phiên.

## 23. Những ngộ nhận phổ biến

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “Chạm khóa là xác minh vân tay.” | Chạm thường là **UP**, không nhất thiết có UV. |
| “UP = 1 nghĩa là người dùng hợp pháp.” | UP xác nhận hiện diện/tương tác, không định danh người dùng. |
| “Chỉ cần passkey là luôn có MFA.” | Cần chứng minh hai yếu tố; passkey không UV có thể chỉ là một yếu tố. |
| “Chỉ khóa có PIN mới chống phishing.” | Khóa UP-only cũng có thể chống phishing nhờ ràng buộc WebAuthn; MFA là câu hỏi khác. |
| “Hai màn hình đăng nhập luôn bằng 2FA.” | Cần hai loại yếu tố, không phải hai bước. |
| “`preferred` bắt buộc UV.” | `preferred` có thể nhận phản hồi UV=0. |
| “RP yêu cầu `required` là khỏi cần kiểm tra cờ.” | RP vẫn phải **xác minh UV trong kết quả đã ký**. |
| “UV = 1 chứng minh người dùng vừa quét khuôn mặt.” | Không kết luận được modality hoặc thời điểm chính xác chỉ từ flag. |
| “Mẫu sinh trắc được gửi lên website.” | Với WebAuthn thông thường, kiểm tra sinh trắc diễn ra cục bộ. |
| “Có vân tay là đủ MFA dù không có khóa/thiết bị.” | Sinh trắc đơn lẻ không tự là authenticator đa yếu tố. |
| “Passkey đồng bộ chắc chắn đạt AAL3.” | NIST AAL3 không cho dùng syncable authenticator. |
| “Thiết bị gắn khóa + UV = chứng nhận AAL3.” | Cần thêm yêu cầu phần cứng, khóa, kiểm định và quy trình. |
| “UV tự chữa được tài khoản thêm passkey sai.” | Enrollment/recovery có thể là đường chiếm quyền riêng. |
| “MFA ngăn được đánh cắp session.” | Phiên/token còn cần bảo vệ độc lập. |

## 24. Bài tập tự kiểm tra

**Bài 1 – Khóa chỉ chạm**

Một ứng dụng cho đăng nhập không mật khẩu bằng khóa FIDO, chỉ chạm nút, không PIN/sinh trắc.

**Câu hỏi:** Có phishing resistance? Có MFA?

**Đáp án:** Có thể chống phishing khi WebAuthn xác minh đúng RP/origin, nhưng **chưa chứng minh MFA** vì mới thấy một yếu tố kiểm soát khóa và UP. Muốn MFA cần UV hợp lệ hoặc thêm yếu tố độc lập.

**Bài 2 – Mật khẩu cộng khóa UP-only**

Người dùng nhập mật khẩu tài khoản rồi chạm khóa FIDO. Không có PIN trên khóa.

**Câu hỏi:** Có thể được xem là MFA không?

**Đáp án:** **Có**, nếu mật khẩu và việc sở hữu/kiểm soát khóa được xác thực độc lập và đúng chính sách. UP không phải yếu tố bổ sung thứ ba; nó là tín hiệu tương tác với authenticator.

**Bài 3 – Dùng `preferred` cho luồng bắt buộc MFA**

RP yêu cầu `userVerification: preferred`, nhận phản hồi UV=0 và vẫn đánh dấu đã hoàn tất MFA.

**Câu hỏi:** Sai ở đâu?

**Đáp án:** `preferred` không bảo đảm UV. Nếu không có yếu tố thứ hai, backend đã ghi nhận sai mức xác thực. Cần enforce `required` và kiểm tra UV, hoặc buộc thêm yếu tố khác.

**Bài 4 – Passkey với vân tay**

Authenticator giữ private key, cần vân tay để ký; RP kiểm tra chữ ký và UV hợp lệ.

**Câu hỏi:** Website có xác định được người dùng đã quét ngón nào không?

**Đáp án:** Không theo tín hiệu WebAuthn thông thường. RP biết authenticator đã thực hiện UV, không nhận mẫu vân tay hay xác định modality cụ thể chỉ từ UV.

**Bài 5 – Khôi phục yếu**

Dịch vụ yêu cầu passkey có UV khi đăng nhập, nhưng chỉ cần email để yêu cầu hỗ trợ xóa tất cả passkey.

**Câu hỏi:** Đường tấn công nằm ở đâu?

**Đáp án:** **Khôi phục/reset authenticator**. Cần xác minh đủ mạnh, hạn chế quyền hỗ trợ, phê duyệt/log và thông báo thay đổi; tăng UV tại trang login không giải quyết điểm yếu này.

**Bài 6 – Đánh giá AAL3**

Một passkey được đồng bộ qua nhiều thiết bị, có UV và chống phishing.

**Câu hỏi:** Có đủ NIST AAL3 không?

**Đáp án:** **Không** theo SP 800-63B-4 vì syncable key là khóa có thể xuất/đồng bộ, trong khi AAL3 yêu cầu khóa riêng không xuất được và nhiều điều kiện bổ sung.

## 25. Checklist đánh giá UP, UV và MFA

- [ ] Phân biệt rõ **UP** (hiện diện) và **UV** (xác minh cục bộ).
- [ ] Xác định khóa được bảo vệ ở đâu và ai có thể sử dụng nó.
- [ ] Khi đòi MFA, đã xác định **hai loại yếu tố độc lập** nào thực sự được kiểm tra.
- [ ] Không coi nút chạm hoặc UP=1 đơn lẻ là xác minh người dùng.
- [ ] Nếu dùng passkey passwordless để đáp ứng MFA, yêu cầu UV đúng mức và kiểm tra nó.
- [ ] Không dựa vào `preferred` để tự suy ra UV sẽ luôn xảy ra.
- [ ] Kiểm tra chữ ký, challenge, origin, RP ID, credential/account và flags theo WebAuthn.
- [ ] Không lấy cờ UV từ dữ liệu do client tự khai báo thiếu bảo vệ.
- [ ] Đã xem sinh trắc là **yếu tố kích hoạt tại thiết bị**, không coi là danh tính pháp lý.
- [ ] PIN/UV được bảo vệ và hạn chế thử theo mức bảo đảm phù hợp.
- [ ] Có phương án PIN/khác phù hợp cho người không thể dùng sinh trắc học.
- [ ] Đã đánh giá **passkey đồng bộ** và **device-bound credential** theo yêu cầu xuất khóa.
- [ ] Không suy AAL2/AAL3 chỉ từ việc “có passkey” hoặc UV=1.
- [ ] Có bằng chứng attestation/thiết bị được quản lý nếu chính sách yêu cầu.
- [ ] Đã bảo vệ enrollment, thêm/xóa passkey, khôi phục và thu hồi.
- [ ] Có step-up phù hợp trước hành động nhạy cảm, không dựa vào phiên cũ vô hạn.
- [ ] Có kiểm soát phiên/token, thiết bị nhiễm mã độc và phishing ở các lớp khác.
- [ ] Đã kiểm thử các ca UV=0, UP=0, sai challenge/origin, replay và credential sai tài khoản.
- [ ] Có log kiểm toán nhưng không lưu PIN, dữ liệu sinh trắc thô hoặc private key.
- [ ] Đã đối chiếu phiên bản tiêu chuẩn, yêu cầu ngành và mức bảo đảm của tổ chức.

## Ghi nhớ

- **UP cho biết đã có tương tác với authenticator; UV cho biết đã xác minh người được phép dùng authenticator** theo cơ chế cục bộ.
- **UP không phải yếu tố xác thực bổ sung độc lập** với quyền sở hữu khóa; **PIN hoặc sinh trắc** có thể bổ sung yếu tố khi được kiểm tra và ràng buộc đúng.
- **Mật khẩu + khóa UP-only có thể là MFA**, nhưng **khóa UP-only dùng một mình** thì không tự đủ hai yếu tố.
- **Passkey có UV được enforce đúng có thể vừa passwordless, vừa MFA và chống phishing**; ba thuộc tính này phải đánh giá riêng.
- **RP phải xác minh cờ UV trong phản hồi WebAuthn hợp lệ** khi chính sách yêu cầu, không chỉ tin vào lựa chọn UI.
- **Sinh trắc thường được xác minh tại thiết bị**, không gửi mẫu thô cho dịch vụ; UV không chứng minh danh tính pháp lý.
- **UV không tự bảo đảm AAL3**, không thay kiểm soát đăng ký/khôi phục, không bảo vệ mọi phiên đã bị đánh cắp.
- **Mức bảo đảm thật là kết quả của toàn bộ hệ thống**: authenticator, khóa, verifier, phiên, vòng đời và chính sách.

### Tài liệu tham khảo

- [W3C – Web Authentication Level 3, Recommendation (2026)](https://www.w3.org/TR/webauthn-3/): định nghĩa User Presence, User Verification, `userVerification`, cờ UP/UV, xác minh assertion và RP ID/origin.
- [NIST SP 800-63B-4 – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): các loại yếu tố xác thực, authenticator mật mã, activation factor, sinh trắc học và AAL.
- [NIST – Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): điều kiện AAL2/AAL3 và yêu cầu phishing resistance/không xuất khóa.
- [NIST – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): single-factor/multi-factor cryptographic authenticators, PIN, sinh trắc và giới hạn thử.
- [NIST – Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): passkey đồng bộ, cờ UV/BE/BS, attestation và các yêu cầu theo mức bảo đảm.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): cách passkey hoạt động và thực hành bảo vệ người dùng.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA, enrollment, recovery và các rủi ro phổ biến.
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, hạn chế thử và bảo vệ đăng nhập.

**Lưu ý:** Các kết luận về MFA và AAL trong bài là nguyên tắc đánh giá kỹ thuật, không phải xác nhận tuân thủ cho một sản phẩm cụ thể. Khi xây dựng hệ thống thực tế, cần đối chiếu tiêu chuẩn còn hiệu lực, thiết bị được phép sử dụng, bằng chứng phần cứng và chính sách vận hành.
