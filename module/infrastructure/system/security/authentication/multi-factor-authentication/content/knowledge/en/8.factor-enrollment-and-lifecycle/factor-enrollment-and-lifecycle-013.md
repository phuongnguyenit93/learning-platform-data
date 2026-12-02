# Luân chuyển bí mật, khóa và thông tin đăng ký khi nghi ngờ lộ

## 1. Vì sao không thể chỉ “đổi mật khẩu” khi MFA gặp sự cố?

Một người dùng nghi ứng dụng sinh mã TOTP đã bị sao chép dữ liệu, hoặc điện thoại chứa passkey vừa bị mất. Họ đổi mật khẩu tài khoản rồi tiếp tục làm việc. Nhưng nếu **bí mật TOTP đã bị lộ**, người khác vẫn có thể sinh mã hợp lệ trong tương lai; nếu **credential FIDO2 hoặc phiên đăng nhập** đã bị chiếm, việc đổi mật khẩu chưa chắc làm chúng mất hiệu lực.

Đây là bài toán **luân chuyển và thu hồi yếu tố xác thực** (*authenticator rotation and revocation*) khi nghi có lộ lọt. Nó không chỉ là tạo một bí mật mới, mà là **chuyển quyền xác thực từ trạng thái không còn tin cậy sang một yếu tố mới đã được kiểm chứng**, đồng thời bảo vệ chủ tài khoản khỏi bị chiếm đoạt qua đường khôi phục.

Bài nằm trong chương **Đăng ký và vòng đời yếu tố**, thuộc module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, hướng tới mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Các nguyên tắc sau áp dụng cho **bảo mật hệ thống nói chung**, không gắn với ngôn ngữ lập trình hay một sản phẩm cụ thể.

> **Nguyên tắc trung tâm:** Khi một yếu tố bị nghi lộ, phải đánh giá **bí mật/khóa nào không còn đáng tin**, **ai đang kiểm soát tài khoản**, **những yếu tố và phiên nào phải bị thu hồi**, và **làm cách nào gắn yếu tố mới đúng người**. Chỉ thay vật liệu mật mã mà vẫn giữ đường phục hồi yếu hoặc phiên đã bị chiếm thì chưa giải quyết sự cố.

## 2. Mục tiêu học tập

Hoàn thành bài học, bạn có thể:

1. Phân biệt **rotation**, **replacement**, **revocation**, **re-enrollment**, **recovery** và **session invalidation**.
2. Nhận diện khi nào cần luân chuyển **TOTP/HOTP secret**, thay **credential FIDO2/passkey**, làm mới **khóa ứng dụng push**, hoặc cập nhật **số điện thoại và recovery codes**.
3. Đánh giá sự khác nhau giữa **lộ bằng chứng**, **mất thiết bị**, **chiếm tài khoản đồng bộ** và **chỉ có cảnh báo bất thường**.
4. Thiết kế chuỗi **phát hiện → cô lập → xác minh danh tính → cấp mới → kiểm chứng → thu hồi → hậu kiểm**.
5. Tránh dùng chính yếu tố đang nghi bị chiếm làm **bằng chứng duy nhất** để cấp một yếu tố mới.
6. Hiểu vì sao **đổi TOTP secret** khác **phát mã TOTP mới**, và **thay passkey** không phải chỉ sửa khóa công khai phía máy chủ.
7. Xử lý **các phiên/token đã tồn tại**, phương thức dự phòng, thiết bị đồng bộ và thông báo độc lập.
8. Xây dựng checklist kiểm thử để chứng minh yếu tố cũ bị vô hiệu thật, không chỉ hiển thị “Đã xóa”.

## 3. Từ điển thao tác: đổi cái gì, để làm gì?

| Thao tác | Ý nghĩa | Ví dụ |
|---|---|---|
| **Rotation – Luân chuyển** | Tạo bí mật/khóa mới thay cho bí mật/khóa cũ | Thay hạt giống TOTP bằng secret mới |
| **Replacement – Thay thế authenticator** | Đăng ký yếu tố mới, kết thúc quyền dùng yếu tố cũ | Thêm khóa bảo mật FIDO2 mới rồi thu hồi khóa mất |
| **Revocation – Thu hồi** | Làm verifier từ chối vật liệu xác thực cũ | Vô hiệu hóa credential ID bị nghi lộ |
| **Re-enrollment – Đăng ký lại** | Thực hiện nghi thức gắn yếu tố vào tài khoản | Tạo WebAuthn credential mới theo challenge |
| **Recovery – Khôi phục tài khoản** | Chứng minh quyền tài khoản khi không còn yếu tố đáng tin để đăng nhập | Quy trình hỗ trợ kiểm tra danh tính và phê duyệt cấp lại |
| **Session invalidation – Chấm dứt phiên** | Thu hồi/đòi xác thực lại các phiên hoặc token còn hoạt động | Đăng xuất thiết bị lạ và thu hồi refresh token |
| **Reset – Đặt lại** | Thuật ngữ chung; **không tự nói rõ thao tác bảo mật nào** | Nút “Reset MFA” phải được giải thích thực chất |

**Không nhầm vật liệu với bằng chứng:**

- **TOTP secret:** bí mật dài hạn dùng để sinh nhiều OTP theo thời gian. Khi lộ secret, hết hạn một mã sáu chữ số **không** xử lý được rủi ro.
- **OTP hiện tại:** mã ngắn hạn; chờ sang mã mới không phải rotation của TOTP secret.
- **HOTP secret/counter:** secret dài hạn và bộ đếm; tăng hoặc đồng bộ counter **không** sửa được việc secret đã bị lộ.
- **Passkey/FIDO2 credential:** liên kết **credential ID – khóa công khai ở RP – khóa riêng được authenticator sử dụng**. Thay credential thường cần **tạo cặp khóa/credential mới**, không thể chỉ thay chuỗi public key ở hồ sơ.
- **Số điện thoại/email khôi phục:** địa chỉ liên lạc và phương thức điều hướng thử thách, không mặc nhiên là khóa mật mã; việc thay chúng là **thay đường truy cập/khôi phục** nên vẫn là sự kiện bảo mật quan trọng.
- **Recovery code:** bí mật dùng một lần hoặc theo chính sách dự phòng, cần thu hồi/tạo lại khi có nguy cơ bị sao chép.

## 4. Nhận diện sự cố: nghi ngờ lộ không có nghĩa đã xác nhận bị chiếm

Những tín hiệu dưới đây nên kích hoạt **đánh giá rủi ro**, nhưng không phải lúc nào cũng chứng minh có kẻ tấn công.

| Tín hiệu | Giả thuyết cần kiểm tra | Phản ứng ban đầu |
|---|---|---|
| Ảnh chụp QR thiết lập TOTP xuất hiện ở nơi không kiểm soát | Secret TOTP có thể đã bị sao chép | Tạm ngưng dùng secret cũ, yêu cầu xác minh và cấp secret khác |
| Điện thoại có passkey bị mất | Thiết bị, phiên hoặc khóa đồng bộ có thể bị lạm dụng | Bảo vệ thiết bị, phiên, credential và tài khoản đồng bộ |
| Khóa bảo mật bị mất | Người khác có thể cầm authenticator thật | Đánh giá UP/UV/PIN, thu hồi credential liên quan theo rủi ro |
| Tài khoản quản lý passkey đồng bộ báo đăng nhập lạ | Có thể bị thêm thiết bị mới hoặc lộ bản sao khóa | Bảo vệ tài khoản đồng bộ và kiểm kê credential/thiết bị |
| Có yêu cầu “thêm MFA” mà chủ tài khoản phủ nhận | Kẻ gian có thể chiếm phiên hoặc recovery | Khóa luồng đăng ký, kiểm tra toàn bộ yếu tố và phiên |
| Điện thoại mất sóng đột ngột kèm cảnh báo đổi SIM | Có thể có SIM swap/port-out, hoặc sự cố nhà mạng | Xác minh qua nhà mạng chính thức và bảo vệ tài khoản phụ thuộc SMS |
| Recovery codes bị đưa vào tài liệu/chia sẻ sai quyền | Có khả năng bị sao chép | Thu hồi bộ mã và phát bộ khác qua quy trình đáng tin |
| Nhiều lần OTP sai hoặc push lạ | Phishing, dò mã, MFA fatigue; chưa chắc lộ secret | Giới hạn thử, cảnh báo, xem log và ngữ cảnh |

### Khi nào cần cô lập khẩn cấp?

Ưu tiên **thu hồi/chặn ngay** khi có bằng chứng đáng tin cho thấy một yếu tố dùng được đã bị đối tượng khác kiểm soát, hoặc quyền của tài khoản rất cao và hậu quả sử dụng sai vượt ngưỡng chấp nhận. Với tín hiệu chưa rõ, vẫn phải **bảo vệ phiên và hành động nhạy cảm** trong khi xác minh.

Không nên vì sợ khóa người dùng mà tiếp tục tin một bí mật **đã xác nhận bị lộ**. Ngược lại, không nên coi mọi người đổi điện thoại hợp pháp là kẻ gian và khóa vĩnh viễn không có đường giải quyết.

## 5. Mô hình đe dọa và phạm vi cần kiểm kê

~~~mermaid
flowchart TD
    A["Sự kiện nghi lộ"] --> B{"Đối tượng nào có thể không còn tin cậy?"}
    B --> C["Bí mật TOTP/HOTP, recovery code"]
    B --> D["Khóa/passkey hoặc thiết bị"]
    B --> E["Số/ứng dụng nhận OTP, push"]
    B --> F["Phiên/token hoặc account recovery"]
    C --> G["Chặn authenticator cũ + cấp vật liệu mới"]
    D --> G
    E --> G
    F --> H["Thu hồi phiên/token + bảo vệ kênh recovery"]
    G --> I["Xác minh chủ tài khoản + kiểm soát binding mới"]
    H --> I
    I --> J["Thử yếu tố mới, kiểm tra cũ bị từ chối"]
    J --> K["Audit, thông báo, theo dõi"]
~~~

**Các ranh giới tin cậy:**

- **Người dùng ↔ hệ thống cấp yếu tố:** phải xác minh người yêu cầu thay authenticator thực sự có quyền quản lý tài khoản.
- **Thiết bị/authenticator ↔ verifier:** phải chứng minh quyền kiểm soát **vật liệu mới** trước khi kích hoạt.
- **IdP ↔ ứng dụng/RP:** thu hồi MFA tại IdP **không tự động** thu hồi mọi phiên hoặc token tại ứng dụng.
- **Dịch vụ ↔ tài khoản đồng bộ/nhà mạng:** một hệ thống không tự kiểm soát mọi bản sao passkey hay quá trình cấp lại số điện thoại ở bên khác.
- **Helpdesk ↔ người dùng:** cơ chế hỗ trợ có thể trở thành đường vòng nếu chỉ hỏi thông tin dễ biết hoặc gửi mã đến địa chỉ mới tự khai.

Phạm vi điều tra cần trả lời **bốn nhóm đối tượng**: (1) tài khoản và quyền, (2) các authenticator đã đăng ký, (3) phiên/tokens còn hiệu lực, (4) kênh và thông tin recovery.

## 6. Quy trình tổng quát: cô lập trước, gắn mới có kiểm chứng

~~~mermaid
stateDiagram-v2
    [*] --> Suspected: Nhận cảnh báo nghi lộ
    Suspected --> Contained: Chặn hoặc hạn chế theo rủi ro
    Contained --> IdentityVerified: Xác minh đúng chủ tài khoản
    IdentityVerified --> NewPending: Tạo yếu tố thay thế đang chờ
    NewPending --> NewVerified: Chứng minh kiểm soát yếu tố mới
    NewVerified --> OldRevoked: Kích hoạt mới / thu hồi cũ theo chính sách
    OldRevoked --> Audited: Kiểm tra phiên, quyền và hậu kiểm
    Audited --> [*]
    NewPending --> Cancelled: Hết hạn / bằng chứng không đạt
    Cancelled --> Contained
~~~

Đây là sơ đồ **trạng thái nghiệp vụ**, không áp đặt một thứ tự cố định cho mọi sự cố.

**Ngoại lệ quan trọng:** nếu authenticator cũ **đã xác nhận lộ**, phải **thu hồi hoặc chặn việc sử dụng ngay khi phát hiện**, kể cả trước khi có yếu tố thay thế. Thứ tự “thêm mới rồi xóa cũ” chỉ phù hợp khi yếu tố cũ **vẫn còn đáng tin** hoặc rủi ro chuyển tiếp đã được chấp nhận rõ ràng. Không để một “thời gian song song” ngầm kéo dài nhằm tránh gián đoạn.

### Các bước thực hiện

1. **Tiếp nhận và phân loại:** ghi thời điểm, tài khoản, loại yếu tố, nguồn tín hiệu, mức rủi ro và người chịu trách nhiệm.
2. **Cô lập:** tạm khóa yếu tố nghi lộ; hạn chế thao tác nhạy cảm; chấm dứt các phiên/token đáng ngờ; nếu cần khóa tài khoản cho đến khi xác minh.
3. **Xác minh lại người được cấp quyền:** dùng **yếu tố khác còn tin cậy**; khi không còn, áp dụng account recovery có kiểm soát, không dùng chính yếu tố nghi lộ làm chứng cứ duy nhất.
4. **Cấp vật liệu mới trên môi trường đáng tin:** tạo secret/credential mới có bảo vệ, không tái dùng seed cũ hoặc sao chép credential nghi bị chiếm.
5. **Chứng minh kiểm soát yếu tố mới:** mã TOTP/HOTP đúng từ seed mới, thử thách WebAuthn hợp lệ, binding mã thiết bị OOB hoặc kiểm tra kênh liên lạc theo loại yếu tố.
6. **Chuyển trạng thái an toàn:** chỉ kích hoạt khi yêu cầu thuộc đúng tài khoản, còn hạn, chưa sử dụng, đủ quyền và không vượt giới hạn thử.
7. **Thu hồi/đối soát:** kiểm tra mọi bản ghi yếu tố cũ, các bản sao và đường dự phòng. Không dùng “xóa giao diện” làm bằng chứng thu hồi phía verifier.
8. **Hậu kiểm và thông báo:** thử nghiệm âm tính với yếu tố cũ, thử đăng nhập mới, kiểm tra phiên/token, gửi thông báo độc lập và theo dõi bất thường.

Trong sự cố đang diễn ra, một số bước phải thực hiện **song song** (ví dụ liên hệ nhà mạng, khóa tài khoản và thu hồi phiên); chỉ số thứ tự trong danh sách không phải nghĩa phải đợi hoàn tất bước trước để bắt đầu biện pháp bảo vệ khẩn cấp.

## 7. Luân chuyển TOTP: thay hạt giống, không phải đợi mã đổi

**TOTP** được tính từ **bí mật chia sẻ lâu dài** và bước thời gian, theo RFC 6238. Mã thường thay sau một khoảng ngắn; nhưng nếu seed bị lộ, người có seed **có thể tạo các mã tương lai**.

### Khi nghi lộ QR hoặc seed

1. **Đánh dấu authenticator TOTP cũ là nghi bị chiếm.** Nếu có dấu hiệu mạnh hoặc tài khoản nhạy cảm, chặn ngay theo chính sách.
2. **Xác minh người yêu cầu đổi** bằng factor độc lập còn tin cậy hoặc recovery được phê duyệt.
3. **Tạo seed TOTP hoàn toàn mới**, dùng nguồn ngẫu nhiên mật mã thích hợp; không tái dùng secret cũ, không lấy “mã sáu chữ số hiện tại” làm seed.
4. Hiển thị/cung cấp seed qua kênh đăng ký được bảo vệ, **không ghi QR hoặc seed vào log, email, analytics hay biên bản hỗ trợ**.
5. Đặt bản ghi mới ở trạng thái `pending`; yêu cầu người dùng nhập một mã TOTP **được sinh từ seed mới**.
6. Verifier kiểm tra mã, cửa sổ lệch đồng hồ hữu hạn, thời hạn đăng ký, hạn mức thử và tình trạng chưa dùng.
7. **Kích hoạt mới và bảo đảm seed cũ không còn được chấp nhận**. Nếu seed cũ đã lộ, bước chặn cũ phải được thực hiện sớm, không chờ người dùng hoàn tất khi rủi ro còn tồn tại.
8. Thu hồi phiên đáng ngờ, kiểm tra các authenticator khác; gửi thông báo qua kênh độc lập.

~~~text
Trước sự cố:
  Tài khoản A -> TOTP-S1 (active, nghi lộ)
Sau cô lập:
  TOTP-S1 -> revoked hoặc blocked
Đăng ký thay thế:
  TOTP-S2 (new random seed, pending)
  Người dùng nhập mã sinh từ S2 -> verifier kiểm tra -> verified
Sau xác nhận:
  TOTP-S2 -> active
  TOTP-S1 -> vẫn revoked, tuyệt đối không được phục hồi
~~~

**Lỗi phải tránh:**

- Đợi 30 giây để có OTP khác rồi báo đã “đổi khóa”.
- Tạo seed mới nhưng vẫn cho xác thực bằng seed cũ do quên đồng bộ giữa các máy chủ.
- Cho phép **một mã TOTP đã chấp nhận thành công** được dùng lại trong cửa sổ thời gian.
- Thêm seed mới vào **cùng tài khoản bị chiếm phiên** mà không xác thực lại.
- Chỉ xóa QR khỏi màn hình: người từng sao chép seed vẫn có thể sử dụng nó nếu verifier còn chấp nhận.

**Kiểm thử quyết định:** sau thu hồi, mã tạo từ `S1` phải **không thể đăng nhập**; mã từ `S2` chỉ dùng được sau khi đăng ký thành công và vẫn tuân thủ chính sách dùng một lần/giới hạn thử.

## 8. HOTP: đổi bí mật khác với đồng bộ bộ đếm

HOTP dùng **bí mật chia sẻ** và một **counter**, theo RFC 4226. Khi thiết bị nhấn tạo mã ngoài đồng bộ, verifier có thể phải điều chỉnh counter trong một cửa sổ hữu hạn.

**Nhưng nếu bí mật HOTP bị nghi lộ:**

- **Tăng counter hoặc resynchronize không phải rotation**; người có secret vẫn có thể sinh các giá trị theo counter phù hợp.
- Cần **thu hồi secret/credential cũ**, tạo và gắn seed mới qua quy trình tin cậy.
- Xác minh mã đầu tiên từ seed/counter mới, quản lý phạm vi đồng bộ hữu hạn và rate limiting.
- Đảm bảo counter cũ không được sử dụng để hợp thức hóa mã của authenticator đã thu hồi.
- Với phần cứng không hỗ trợ nạp seed mới một cách bảo mật, có thể phải **thay cả token**; không ép nhập secret bằng tay qua kênh không được bảo vệ.

Phân biệt **lệch counter** (lỗi vận hành có thể xử lý bằng đồng bộ) với **lộ secret** (vấn đề tin cậy đòi thay bí mật/thiết bị). Hai sự cố có triệu chứng nhập mã thất bại giống nhau nhưng biện pháp hoàn toàn khác.

## 9. Passkey/FIDO2: tạo credential mới, thu hồi credential cũ

Với WebAuthn, RP thường giữ **credential ID và khóa công khai**, còn authenticator sử dụng **khóa riêng** để ký thử thách đăng nhập. Khi mất thiết bị hoặc nghi khóa bị xâm phạm, biện pháp thông thường là **đăng ký một credential/cặp khóa mới rồi thu hồi credential bị ảnh hưởng tại RP**.

### Quy trình thay passkey/khóa bảo mật

1. Xác định **credential nào bị ảnh hưởng**: credential ID, loại authenticator, ngày thêm, các thiết bị/bản sao nếu có dữ liệu được phép truy cập.
2. Nếu có nguy cơ bị dùng trái phép, **chặn đăng nhập bằng credential nghi lộ** hoặc hạn chế tài khoản, không chờ người dùng có khóa thay thế.
3. Xác minh chủ tài khoản bằng authenticator khác còn tin cậy hoặc quy trình account recovery.
4. Chạy **nghi thức đăng ký WebAuthn mới**: challenge mới, origin/RP ID hợp lệ, kiểm tra kết quả đăng ký, cờ xác minh người dùng (UV) theo chính sách.
5. Lưu **credential ID và khóa công khai mới** cho đúng tài khoản; không “đổi tên” khóa công khai của credential cũ thành mới.
6. Có thể yêu cầu **một lần xác thực thử** bằng credential mới trước khi coi nó sẵn sàng, đặc biệt trong quá trình thay thế có kiểm soát.
7. Thu hồi credential cũ tại RP, kiểm tra rằng một authentication assertion được ký bằng khóa cũ **không còn được chấp nhận**, kể cả khi chữ ký hợp lệ về mặt mật mã.
8. Xem lại các phiên/token đã được cấp trước sự cố, thiết bị và đường recovery, sau đó gửi thông báo.

**Không có khái niệm phổ quát “cập nhật private key tại RP”.** RP không sở hữu private key để xoay trực tiếp; passkey mới thường được tạo bằng nghi thức đăng ký mới.

### Device-bound và synced passkey

| Loại credential | Rủi ro khi mất thiết bị | Hướng xử lý |
|---|---|---|
| **Device-bound** | Khóa có thể gắn với thiết bị/khóa bảo mật bị mất | Thu hồi credential tương ứng tại RP; đăng ký credential mới bằng thiết bị đáng tin |
| **Synced passkey** | Một credential có thể đã được sao lưu/đồng bộ tới nhiều thiết bị | Kiểm tra **tài khoản đồng bộ**, thiết bị được ủy quyền, credential tại RP và quy trình recovery |
| **Credential dùng trên thiết bị chung** | Người khác có thể kiểm soát phiên, PIN hoặc môi trường kích hoạt | Đánh giá UP/UV, đăng xuất/thu hồi, không giữ passkey cá nhân trên profile dùng chung |

**Cảnh báo:** với synced passkey, RP có thể chỉ thấy **một credential** và không thể thu hồi **riêng một bản sao trên thiết bị bị mất** mà giữ các bản sao cùng credential vẫn hoạt động. Khi đã nghi bản sao bị xâm phạm, có thể phải **thu hồi toàn bộ credential đó ở RP** và đăng ký credential mới. Tính năng “xóa passkey khỏi một thiết bị” trên nền tảng không tự thay thế việc thu hồi tại dịch vụ.

### Khóa công khai không phải bí mật

Lộ **khóa công khai** lưu tại RP, nếu không đi kèm việc sửa trái phép hồ sơ hoặc lộ khóa riêng, **không tương đương** lộ credential. Không tự thu hồi mọi passkey chỉ vì một log chứa public key: trước hết xác định có thật sự lộ private key, quyền đăng ký credential, phiên hoặc dữ liệu nhạy cảm khác không.

Nếu hệ thống quản lý credential của RP bị sửa trái phép, cần xem cả nguy cơ **thêm/thay public key gian lận**, không chỉ nguy cơ trộm private key.

## 10. Sinh trắc học, PIN và trộm thiết bị: nên “xoay” cái gì?

Trong WebAuthn/passkey thông thường, **PIN hoặc sinh trắc được kiểm tra cục bộ** để kích hoạt thao tác ký; RP nhận kết quả/chữ ký và cờ UV chứ **không nhận mẫu vân tay/khuôn mặt thô**.

Khi thiết bị bị mất, cần phân biệt:

- **Mất thiết bị nhưng PIN/UV chưa bị lộ:** nguy cơ có thể được giảm nhờ kiểm tra người dùng, nhưng vẫn cần thu hồi credential theo chính sách, bảo vệ phiên và tài khoản đồng bộ.
- **Mất thiết bị và PIN bị nhìn trộm:** kẻ cầm thiết bị có thể vượt bước UV bằng PIN; mức khẩn cấp cao hơn.
- **Thiết bị bị can thiệp sâu:** khóa hoặc phiên có thể bị lạm dụng theo khả năng thực tế của thiết bị; cần đánh giá thêm thay vì chỉ đổi PIN.
- **Mẫu sinh trắc bị lộ:** không thể “đổi khuôn mặt/vân tay” như đổi mật khẩu. Ưu tiên đánh giá việc lộ mẫu nằm ở đâu, tăng bảo vệ authenticator và chuyển sang phương thức khác khi cần.

**Đổi mã PIN không tự tạo credential WebAuthn mới**; **đăng ký lại vân tay không tự thu hồi mọi phiên RP**. Khi nghi khóa/passkey bị lạm dụng, phải xử lý credential tại dịch vụ theo mô hình rủi ro.

Đối với tài khoản đặc quyền, yêu cầu UV, phần cứng bảo vệ khóa, đánh giá synced/device-bound và chính sách thu hồi phải tương xứng quyền truy cập.

## 11. Ứng dụng push/OOB: thay thiết bị và khóa kênh phụ

Một ứng dụng push MFA có thể được gắn với thiết bị qua khóa hoặc credential riêng. Khi nghi điện thoại bị chiếm, **gửi thử một push mới** không chứng minh thiết bị cũ đã an toàn.

Quy trình hợp lý:

1. Thu hồi hoặc tạm dừng **đăng ký push của thiết bị bị nghi lộ**; chặn các yêu cầu còn chờ.
2. Xác minh chủ tài khoản bằng yếu tố **khác còn tin cậy** hoặc recovery.
3. Đăng ký ứng dụng trên thiết bị mới qua **quy trình pairing/binding**, có challenge ngắn hạn, kênh bảo vệ và chứng minh khả năng dùng khóa mới.
4. Không chỉ chấp nhận thông báo “Thiết bị đã nhận push” hoặc một nút `Approve` để hoàn tất đăng ký.
5. Xác minh **khóa/credential mới** và ràng buộc với đúng tài khoản, thiết bị và yêu cầu.
6. Thu hồi khóa/endpoint cũ và kiểm tra các push đến endpoint đó không thể hoàn tất đăng nhập.
7. Giới hạn push liên tục để tránh MFA fatigue, cảnh báo đăng ký yếu tố mới qua kênh độc lập.

**Khác với TOTP:** ứng dụng push có thể có cả khóa thiết bị, token thông báo và phiên ứng dụng. Đổi token phân phối thông báo **không nhất thiết** thay được credential xác thực gắn với thiết bị. Phải xác định thành phần nào thực sự quyết định việc verifier tin một câu trả lời push.

## 12. SMS/thoại và email: thay kênh không phải luân chuyển khóa mật mã

Khi nghi số điện thoại bị SIM swap/port-out hoặc email khôi phục đã bị chiếm:

- **Thay số nhận SMS/thoại** là thay thông tin đăng ký cho phương thức liên quan; không phải cập nhật một khóa mật mã tương đương passkey.
- **Nhận được OTP ở số mới** chỉ chứng minh khả năng nhận thông điệp tại số đó, **không chứng minh quyền sở hữu tài khoản cũ**.
- Đổi số đã đăng ký nhận mã OOB phải được xem là **gắn authenticator mới** và cần kiểm soát binding tương xứng.
- Khi nghi đang bị chiếm số, không gửi toàn bộ thông báo/đường khôi phục **chỉ tới số đang bị chiếm**.
- Với email bị chiếm, cần bảo vệ tài khoản email và các phiên của nó; không dùng link email từ hộp thư nghi bị chiếm làm bằng chứng duy nhất để gắn MFA mới.
- **Email code không được NIST SP 800-63B-4 chấp nhận như OOB authentication**; xác minh email và một số hoạt động recovery là mục đích khác, không tự được gọi là MFA đạt chuẩn.

Ưu tiên **phương thức độc lập với PSTN** và, khi mức rủi ro yêu cầu, xác thực mật mã **chống phishing**. SMS/thoại có thể giúp nhiều người dùng hơn chỉ dùng mật khẩu, nhưng có rủi ro chuyển số và phishing nên được NIST phân loại là **restricted authenticator**.

### Tình huống chuyển số hợp pháp

Người dùng thay SIM/eSIM hoặc chuyển mạng giữ số có thể tạo tín hiệu tương tự hành vi gian lận. Đừng mặc định mọi thay đổi hợp pháp đều là tấn công. Hãy kiểm tra sự kiện với nhà cung cấp qua kênh chính thức, yêu cầu xác thực độc lập khi cần và có đường hỗ trợ rõ ràng.

## 13. Recovery codes: đổi cả tập khi nghi bị sao chép

Bộ mã dự phòng thường được phát cho người dùng để khôi phục khi thiết bị chính không có sẵn.

Khi nghi bộ mã bị lộ:

1. Hạn chế hoặc **thu hồi các mã cũ** theo mức độ khẩn cấp.
2. Xác minh quyền người yêu cầu bằng factor khác còn tin cậy hoặc recovery có kiểm soát.
3. Tạo **bộ mã mới** bằng nguồn ngẫu nhiên mật mã; không tái sử dụng mã cũ.
4. Cung cấp qua phiên/kênh bảo vệ, tránh gửi mã nguyên văn trong email hoặc nhật ký hỗ trợ.
5. Lưu mã ở dạng được bảo vệ và kiểm tra **mỗi mã được dùng một lần**.
6. Vô hiệu hóa **toàn bộ mã cũ** khi bộ mới thay thế; ghi audit và thông báo độc lập.
7. Hướng dẫn lưu trữ bộ mới an toàn, tránh một bản duy nhất trên thiết bị có thể bị mất.

**Không nhầm mã dự phòng với mã OTP đăng nhập hiện tại.** “Làm mới mã TOTP” không thu hồi các recovery codes đã phát hành trước đó; phải kiểm kê chúng **riêng**.

Nếu một recovery code đã được sử dụng trong giai đoạn nghi lộ, điều tra xem có authenticator mới, mật khẩu mới hoặc phiên nào đã được thiết lập thông qua đường đó không.

## 14. Phiên/token: luân chuyển yếu tố không tự chấm dứt truy cập cũ

Các đối tượng cần xét riêng:

| Đối tượng | Khi yếu tố bị nghi lộ cần làm gì? | Giới hạn |
|---|---|---|
| **Phiên IdP** | Kiểm kê, chấm dứt hoặc buộc xác thực lại phiên đáng ngờ | Các RP có thể quản lý phiên riêng |
| **Phiên ứng dụng/RP** | Revoke/logout theo cơ chế ứng dụng, đánh giá timeout và quyền | Khóa IdP chưa chắc chấm dứt session RP |
| **Access token** | Xác định thời hạn, phạm vi và cơ chế thu hồi | Token tự chứa có thể tồn tại đến hạn nếu RP không đánh giá lại |
| **Refresh token** | Thu hồi và kiểm tra các token đã phát hành | Nếu còn hiệu lực có thể tiếp tục lấy token truy cập |
| **Personal/API token** | Rà soát token do tài khoản phát hành, thu hồi nếu ảnh hưởng | Có thể không đi qua MFA ở mỗi lần dùng |
| **Thiết bị được nhớ/“trusted”** | Xóa hoặc đánh giá lại trạng thái tin cậy theo nguy cơ | Không đồng nghĩa credential passkey |
| **Yếu tố dự phòng khác** | Kiểm tra có bị thay/đăng ký thêm không | “Đổi một MFA” không kiểm kê toàn bộ yếu tố |

Ví dụ: kẻ gian dùng TOTP bị lộ để đăng nhập vào một ứng dụng, rồi được cấp cookie dài hạn. Sau đó chủ tài khoản đổi TOTP seed. Nếu ứng dụng vẫn cho phép cookie cũ hoạt động, kẻ gian có thể tiếp tục truy cập mà **không cần nhập OTP**. Đây là lý do phải kết hợp **factor rotation với session containment**.

Không thể thu hồi dữ liệu đã được sao chép trước sự cố chỉ bằng đổi yếu tố; cần phối hợp với phân quyền, bảo vệ thiết bị, giám sát truy cập và quy trình xử lý dữ liệu.

## 15. Khi nào có thể chuyển tiếp có khoảng song song?

Trong **luân chuyển định kỳ không có dấu hiệu lộ**, một khoảng chuyển tiếp ngắn giữa yếu tố cũ và mới có thể giúp người dùng không bị khóa khỏi tài khoản, với điều kiện:

- Mỗi yếu tố có định danh/trạng thái riêng và phạm vi được xác định.
- Có **thời hạn rõ**, người phê duyệt và theo dõi hiệu lực.
- Mỗi yếu tố phải được đăng ký/kiểm chứng đúng quy trình.
- Yếu tố cũ được thu hồi sau khi dùng thử yếu tố mới thành công.
- Có thông báo và kiểm tra quyền đăng nhập bằng yếu tố đã thu hồi.

**Khi nghi lộ thực sự**, mô hình khác: không nên cho yếu tố cũ tiếp tục active chỉ để tránh bất tiện. Nếu rủi ro cao hoặc đã có bằng chứng lộ, **chặn cũ ngay**, chấp nhận khóa tạm và khôi phục có kiểm soát. Trường hợp tín hiệu chưa xác thực, có thể áp dụng hạn chế bổ sung trong khi điều tra và quyết định theo chính sách.

| Trường hợp | Yếu tố cũ | Yếu tố mới | Chốt an toàn |
|---|---|---|---|
| Luân chuyển kế hoạch, yếu tố cũ còn tin cậy | Có thể chuyển tiếp có giới hạn | Pending → verified → active | Đảm bảo không vượt thời gian song song |
| Secret TOTP lộ rõ | **Chặn/thu hồi sớm** | Cấp mới sau xác minh chủ tài khoản | Không dùng lại S1 kể cả mã vẫn đúng |
| Khóa bảo mật bị mất, có PIN/UV | Đánh giá rồi thu hồi theo rủi ro | Đăng ký khóa/credential khác | Kiểm tra đăng nhập cũ bị từ chối |
| Tài khoản sync passkey bị chiếm | Bảo vệ sync account, chặn credential nếu ảnh hưởng | Tạo credential sạch | Đánh giá mọi bản sao và recovery |
| Không còn yếu tố tin cậy | Khóa đường bị nghi | Phải qua account recovery | Không lấy yếu tố bị nghi làm xác minh duy nhất |

## 16. Ràng buộc cấp mới: không để kẻ gian “tự thay MFA” hộ nạn nhân

**Thay yếu tố** là một dạng **đăng ký authenticator mới**. Người làm thay phải chứng minh họ có quyền làm thế và kiểm soát yếu tố mới.

### Hai cổng bắt buộc

**Cổng A – Quyền đối với tài khoản:**

- Đã xác thực lại ở mức phù hợp và đủ mới?
- Có authenticator đã đăng ký **không bị nghi lộ** để làm bằng chứng?
- Nếu không, có quy trình **chứng minh danh tính/khôi phục** với trách nhiệm phê duyệt và audit?
- Có xác thực đúng chủ tài khoản, không chỉ đúng email hoặc số điện thoại mới tự khai?

**Cổng B – Kiểm chứng yếu tố mới:**

- TOTP/HOTP: có mã sinh **từ secret mới**?
- FIDO2: có kết quả đăng ký WebAuthn hợp lệ và, khi cần, một lần dùng thử với challenge mới?
- Push: có pairing và bằng chứng từ **khóa mới**, đúng yêu cầu?
- SMS/thoại: có xác minh quyền nhận số, nhưng **không dùng điều đó thay Cổng A**?
- Recovery code: có phát hành và quản lý tiêu thụ mã mới đúng chính sách?

Trong giai đoạn `pending`, authenticator mới **chưa được dùng để đăng nhập hay thay yếu tố khác**. Các bằng chứng chỉ được chấp nhận khi đúng tài khoản, đúng thử thách, chưa hết hạn, chưa dùng, trong hạn mức thử và được đánh dấu hoàn tất **nguyên tử**.

### Cảnh báo độc lập

Sau khi gắn authenticator mới, gửi thông báo qua **cơ chế độc lập với giao dịch binding** theo hướng dẫn NIST. Không chỉ gửi cảnh báo đến **số/ứng dụng vừa được thêm**, vì đó có thể là kênh do kẻ gian kiểm soát.

## 17. Mất mọi yếu tố: không thể “xoay” khi chưa xác minh được chủ tài khoản

Nếu người dùng mất khóa chính, điện thoại dự phòng và recovery codes, hệ thống không có yếu tố cũ đáng tin để thực hiện reauthentication. Đó là **account recovery**, không phải trường hợp chỉ cần nút “Đổi MFA”.

Các kiểm soát cần xét:

1. **Xác định danh tính** phù hợp mức rủi ro, qua nguồn đã được kiểm chứng và kênh hỗ trợ chính thức.
2. **Không dùng thông tin dễ tìm** như ngày sinh, số nhân viên, câu hỏi bí mật hoặc số mới tự khai làm chứng cứ duy nhất.
3. **Phân quyền hỗ trợ:** người tiếp nhận, người phê duyệt, thời hạn quyết định, kiểm toán và cảnh báo; tài khoản đặc quyền có thể cần phê duyệt kép.
4. **Đường tạm được giới hạn:** chỉ cho các thao tác cần để cấp authenticator mới, có thời hạn và ngăn leo thang quyền.
5. **Xác minh yếu tố mới** như một lần đăng ký mới, không gắn thẳng không qua thử thách.
6. **Thu hồi yếu tố cũ** đã mất/nghi lộ, xử lý các phiên và token theo phạm vi sự cố.
7. **Thông báo và hậu kiểm** để người dùng phát hiện thêm yếu tố trái phép hoặc tài khoản đã bị truy cập.

Đừng để sự thuận tiện của recovery **hạ độ mạnh của toàn bộ MFA**. Nếu không thể xác minh đủ tin cậy, cần **tạm khóa thay đổi** và chuyển luồng xử lý có kiểm soát, thay vì cấp ngay quyền cho người có thể là kẻ mạo danh.

## 18. Ba tình huống thực tế

### Tình huống A — Lộ ảnh QR TOTP trong cuộc họp

**Dữ kiện:** nhân viên A đã bật TOTP; trong bản ghi màn hình bị chia sẻ công khai có ảnh QR đã dùng để cài authenticator.

**Phân tích:** QR thiết lập có thể chứa **secret dài hạn**. Nếu QR đúng là của yếu tố đang active, người ngoài có thể sinh mã tiếp theo. Không chỉ xóa bản ghi hay chờ mã OTP thay sau 30 giây.

**Xử lý:** giới hạn truy cập tài khoản và thu hồi TOTP nghi lộ; xác minh A bằng phương thức khác, cấp seed mới, nhập mã từ seed mới, bật yếu tố mới, thu hồi mọi nơi còn chấp nhận seed cũ; kiểm tra đăng nhập lạ/phiên, thu hồi nếu cần, thông báo và lưu bằng chứng đã làm lộ.

### Tình huống B — Mất điện thoại chứa synced passkey

**Dữ kiện:** B mất điện thoại nhưng còn laptop đã đồng bộ passkey. Tài khoản đồng bộ cũng có cảnh báo đăng nhập lạ.

**Phân tích:** rủi ro không chỉ là điện thoại vật lý. Cần đánh giá **thiết bị mất, tài khoản sync, bản sao credential, phiên RP và thông tin recovery**. Một passkey cùng credential trên nhiều máy không thể luôn bị thu hồi chỉ riêng bản sao điện thoại tại RP.

**Xử lý:** bảo vệ/khóa thiết bị, xác minh hoạt động tài khoản đồng bộ, thu hồi thiết bị lạ/phiên lạ, cân nhắc thu hồi credential bị ảnh hưởng ở từng RP, dùng thiết bị còn tin cậy để đăng ký passkey mới, kiểm tra backup/recovery và các hành động bất thường.

### Tình huống C — Helpdesk bị gọi giả mạo để “đổi MFA”

**Dữ kiện:** C là quản trị viên sử dụng khóa FIDO2. Một người gọi hỗ trợ tự nhận đã mất khóa, đề nghị thay bằng số SMS mới.

**Phân tích:** người gọi có thể kiểm soát số mới và vượt kiểm tra SMS, nhưng điều đó **không chứng minh họ là C**. Đường helpdesk có nguy cơ trở thành bypass của FIDO2.

**Xử lý:** không dùng số mới làm bằng chứng duy nhất; áp dụng quy trình account recovery đã phê duyệt cho quyền cao, ghi audit/phê duyệt, cấp authenticator mới có UV và bảo đảm phù hợp, thông báo độc lập, thu hồi khóa cũ nghi bị chiếm và đánh giá phiên/token.

## 19. Kiểm toán, thông báo và bảo vệ dữ liệu khi luân chuyển

Một sự kiện rotation/recovery cần đủ dấu vết để trả lời **ai yêu cầu, điều kiện nào được thỏa, hệ thống đã chặn gì và yếu tố mới có thật sự hoạt động không**.

| Sự kiện | Dữ liệu nên lưu | Không nên lưu |
|---|---|---|
| Báo nghi lộ | Account ID, loại yếu tố, nguồn/timestamp, mức rủi ro | Mã OTP, secret, dữ liệu sinh trắc thô |
| Quyết định chặn/thu hồi | Credential/factor reference, thời điểm, tác nhân có quyền | Private key, TOTP seed hoặc recovery code |
| Reauthentication/recovery | Phương thức, kết quả, mức bảo đảm, người phê duyệt | Mã dùng một lần, ảnh giấy tờ không cần thiết |
| Đăng ký mới | Enrollment reference, loại yếu tố, thời gian, trạng thái | QR TOTP hoặc vật liệu khóa riêng |
| Kiểm chứng thành công | Yếu tố mới đã active, hạn dùng thử thách và kết quả | Toàn bộ challenge bí mật dạng rõ |
| Thu hồi phiên/token | Loại, phạm vi và kết quả thu hồi | Access/refresh token nguyên văn |
| Thông báo độc lập | Kênh, thời gian gửi, mã tham chiếu | Link reset không giới hạn hoặc bí mật |
| Hậu kiểm | Kết quả thử yếu tố cũ/mới, ngoại lệ, người xử lý | Dữ liệu xác thực không cần cho audit |

**Không đồng nhất “đã gửi cảnh báo” với “người dùng đã nhận và xác nhận”.** Với sự kiện rủi ro cao, cần chính sách theo dõi không phản hồi và kênh thông báo phù hợp, đồng thời không tiết lộ dữ liệu tài khoản cho bên không có quyền.

Nhật ký cũng là dữ liệu nhạy cảm: phân quyền người xem, lưu theo thời hạn và bảo vệ khỏi sửa/xóa trái phép.

## 20. Bộ kiểm thử chấp nhận an toàn

Chỉ kiểm thử trên **tài khoản, thiết bị và hệ thống được cấp quyền**. Không tạo yêu cầu reset giả mạo hoặc thử đoán MFA trên tài khoản thực của người khác.

| Kiểm thử | Kết quả bắt buộc |
|---|---|
| Đăng nhập bằng seed TOTP **đã thu hồi** | **Từ chối**, kể cả mã tính toán đúng |
| Mã TOTP từ seed mới nhưng enrollment còn `pending` | **Từ chối đăng nhập** |
| Nhập đúng mã TOTP mới trong enrollment còn hạn | Có thể chuyển `verified/active` sau đủ điều kiện |
| Một mã TOTP vừa dùng thành công được dùng lại | **Từ chối replay** |
| Chỉ tăng HOTP counter nhưng không đổi seed bị lộ | **Không được coi là đã luân chuyển an toàn** |
| Assertion WebAuthn ký đúng bằng **credential đã thu hồi** | **Từ chối** dù chữ ký khớp khóa cũ |
| Đăng ký WebAuthn từ origin/RP ID sai | Từ chối |
| Chính sách yêu cầu UV nhưng credential mới không đáp ứng | Không được kích hoạt theo chính sách |
| Một synced passkey bị thu hồi ở RP | Tất cả bản sao của **credential đó** bị RP từ chối |
| Bị chiếm phiên nhưng không còn yếu tố đáng tin | Không được tự thêm MFA mới chỉ nhờ cookie |
| Yếu tố mới chứng minh quyền kiểm soát nhưng không chứng minh quyền sửa tài khoản | Không kích hoạt |
| Người dùng thay số bằng OTP gửi đến số mới | Không bỏ qua xác thực quyền đối với tài khoản |
| Bộ recovery codes cũ sau tái cấp | Tất cả mã bị thu hồi đều bị từ chối |
| Yêu cầu binding hết hạn hoặc dùng lại | Không được kích hoạt |
| Hai phản hồi đồng thời cho một yêu cầu binding | Tối đa một lần hoàn tất hợp lệ |
| Thu hồi factor rồi giữ nguyên một phiên RP đáng ngờ | Phải được xử lý theo chính sách sự cố, không coi đã xong |
| Sau khi gắn yếu tố mới | Có thông báo qua **kênh độc lập**, không chỉ tới yếu tố mới |
| Log/audit xuất file | Không chứa secret, private key, QR hay mã dự phòng |
| Người hợp lệ mất mọi yếu tố | Có recovery đủ tin cậy; không mở bypass không giám sát |

**Tiêu chí hoàn tất sự cố:** yếu tố nghi lộ **không còn xác thực được**, yếu tố mới **được chứng minh và gắn đúng chủ tài khoản**, phiên/token đã được đánh giá/xử lý, đường phục hồi không bị hạ bảo đảm, và có bằng chứng hậu kiểm.

## 21. Bài tập và câu hỏi tự đánh giá

### Bài 1 — Đổi mã hay đổi bí mật?

Một người nói: “TOTP cứ 30 giây đổi mã, nên sau khi ảnh QR bị lộ chỉ cần đợi một phút.” Phân tích vì sao nhận định sai; ghi lại các bước cần có để luân chuyển TOTP an toàn.

### Bài 2 — Thu hồi passkey đồng bộ

Một tài khoản có passkey đồng bộ trên ba thiết bị. Một thiết bị bị mất, tài khoản sync cũng đáng ngờ. Phân biệt **xóa passkey cục bộ**, **thu hồi credential tại RP** và **bảo vệ tài khoản đồng bộ**. Đề xuất thứ tự xử lý.

### Bài 3 — Đường khôi phục yếu

Nhân viên có khóa bảo mật mạnh nhưng helpdesk cho reset MFA bằng mã gửi tới số vừa tự khai. Thiết kế hai cổng: **quyền đổi tài khoản** và **quyền kiểm soát số mới**; thêm các biện pháp audit và thông báo.

### Bài 4 — Session tồn tại sau rotation

Sau khi một user đổi TOTP seed, ứng dụng vẫn chấp nhận cookie được cấp trong giai đoạn nghi bị chiếm. Tại sao rotation không tự xóa cookie? Đội bảo mật phải kiểm tra loại phiên/token nào?

### Bài 5 — Luân chuyển có kế hoạch và do sự cố

So sánh khi nào cho phép yếu tố cũ và mới tồn tại song song, khi nào cần **chặn cũ trước**. Chỉ ra rủi ro của phương án “luôn để cũ thêm 7 ngày cho tiện”.

### Bài 6 — Chứng minh đã xử lý xong

Bạn nhận một báo cáo “Đã reset MFA thành công”. Viết tối thiểu sáu câu hỏi kiểm chứng: secret/credential cũ có bị thu hồi thật không, người được cấp mới là ai, session/token ra sao, recovery có yếu đi không, và log có chứa bí mật không?

### Câu hỏi ôn tập

1. Rotation khác revocation như thế nào?
2. Vì sao mã TOTP thay đổi không làm seed bị lộ trở nên an toàn?
3. Counter HOTP tăng lên có thay thế việc đổi secret không?
4. RP có sở hữu private key để “chỉnh sửa passkey” không?
5. Synced passkey khác device-bound trong quy trình thu hồi ở đâu?
6. Đổi PIN thiết bị có tự thu hồi WebAuthn credential không?
7. Nhận OTP tại số mới chứng minh quyền gì, chưa chứng minh điều gì?
8. Vì sao recovery codes cần được kiểm kê riêng?
9. Vì sao yếu tố `pending` không được dùng đăng nhập?
10. Khi yếu tố cũ đã lộ rõ, có nên luôn đợi cấp mới rồi mới thu hồi cũ?
11. Tại sao không dùng một cookie đã bị nghi chiếm làm bằng chứng duy nhất để thêm MFA?
12. Luân chuyển yếu tố có chấm dứt phiên RP/token đã phát hành không?
13. Vì sao phải thông báo qua kênh độc lập sau khi thêm yếu tố?
14. Kiểm thử nào chứng minh credential cũ thực sự không được chấp nhận?
15. Trường hợp mất mọi yếu tố cần quy trình gì thay vì reset đơn giản?

**Gợi ý đáp án:** (1) tạo vật liệu thay thế so với vô hiệu vật liệu cũ; (2) secret còn sinh mã tương lai; (3) không; (4) không, RP chỉ dùng khóa công khai; (5) một credential có thể có nhiều bản sao và cần xét sync account; (6) không; (7) nhận thông điệp hiện tại, không chứng minh chủ tài khoản cũ; (8) là đường dự phòng độc lập; (9) chưa đủ chứng minh; (10) không; (11) kẻ chiếm phiên có thể tự gắn yếu tố; (12) không tự động; (13) phát hiện đăng ký trái phép; (14) dùng bằng chứng cũ trong môi trường test phải bị từ chối; (15) account recovery có xác minh danh tính và phê duyệt.

## 22. Những ngộ nhận cần tránh

| Nhận định | Thực tế |
|---|---|
| “TOTP tự đổi mã nên không cần đổi seed.” | Seed bị lộ có thể sinh mã mới về sau |
| “Xóa QR khỏi email đủ để thu hồi TOTP.” | Secret có thể đã bị sao chép; phải thu hồi ở verifier |
| “Tăng counter HOTP là rotation.” | Counter không thay secret |
| “Đổi mật khẩu là thu hồi mọi yếu tố MFA.” | Authenticator và phiên/token có vòng đời riêng |
| “Đổi public key trong hồ sơ là thay passkey.” | Phải có credential mới và nghi thức gắn tin cậy |
| “Xóa passkey trên điện thoại là vô hiệu mọi bản sao đồng bộ.” | Phụ thuộc sync, credential RP và các bản sao khác |
| “Sinh trắc lộ thì chỉ cần đăng ký lại cùng vân tay.” | Sinh trắc không thể luân chuyển như mật khẩu |
| “Số mới nhận SMS đúng thì người đó là chủ tài khoản.” | Chỉ chứng minh kiểm soát kênh hiện tại |
| “Bật yếu tố mới rồi giữ cũ vô thời hạn là an toàn.” | Đường cũ có thể vẫn là điểm xâm nhập |
| “Thu hồi yếu tố cũ đồng thời đăng xuất mọi ứng dụng.” | Session/token cần xử lý riêng |
| “Recovery là thao tác hỗ trợ không cần xác minh mạnh.” | Đây là đường thay đổi quyền truy cập dài hạn |
| “Đã thấy status ‘revoked’ tức verifier thật sự từ chối.” | Phải kiểm tra kết quả xác thực âm tính ở mọi đường liên quan |

## 23. Tổng kết

Khi nghi một yếu tố MFA bị lộ, điều quan trọng nhất là **phục hồi sự tin cậy**, không phải làm mới một giao diện hay phát lại mã OTP:

- **TOTP/HOTP:** phải thay **bí mật gốc** nếu seed lộ; mã/counter mới không khắc phục được secret cũ.
- **FIDO2/passkey:** đăng ký **credential mới** và thu hồi credential bị ảnh hưởng tại dịch vụ; xem cả khóa đồng bộ, thiết bị, UV và account recovery.
- **Push, SMS, email, recovery code:** phải hiểu chính xác khóa/kênh/bộ mã nào bị ảnh hưởng và bảo vệ quy trình thay chúng.
- **Quyền tài khoản:** chỉ người được xác minh đủ tin cậy mới có thể thêm yếu tố mới; bằng chứng kiểm soát yếu tố mới **không thay** chứng minh quyền sở hữu tài khoản.
- **Phiên và quyền:** thu hồi authenticator **không tự** thu hồi session, API token hoặc dữ liệu đã bị sao chép.
- **Hậu kiểm:** xác minh **cũ bị từ chối, mới hoạt động đúng, thông báo độc lập đã được phát**, và không còn đường fallback yếu chưa được xử lý.

**Một lần rotation hoàn thành** khi hệ thống không còn tin vật liệu nghi lộ, chỉ tin yếu tố mới đã được gắn hợp lệ cho đúng tài khoản, và có bằng chứng kiểm chứng thực tế cho quyết định đó.

## Tài liệu tham khảo chính thức

- [NIST SP 800-63B-4 – Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): gắn, thay, thu hồi authenticator; thông báo độc lập và account recovery.
- [NIST SP 800-63B-4 – Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP/OOB, passkey, bảo vệ bí mật, thiết bị và vòng đời.
- [RFC 6238 – TOTP](https://www.rfc-editor.org/rfc/rfc6238): secret, bước thời gian và điều kiện chấp nhận mã TOTP.
- [RFC 4226 – HOTP](https://www.rfc-editor.org/rfc/rfc4226): secret, counter, giới hạn thử và đồng bộ.
- [W3C – Web Authentication Level 3](https://www.w3.org/TR/webauthn-3/): WebAuthn registration/authentication, credential, origin/RP ID và kiểm tra chữ ký.
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): thay yếu tố, khôi phục, chống bypass và cảnh báo thay đổi.
- [FIDO Alliance – Passkeys](https://fidoalliance.org/passkeys/): synced/device-bound passkeys, khóa mật mã và trải nghiệm phục hồi.
