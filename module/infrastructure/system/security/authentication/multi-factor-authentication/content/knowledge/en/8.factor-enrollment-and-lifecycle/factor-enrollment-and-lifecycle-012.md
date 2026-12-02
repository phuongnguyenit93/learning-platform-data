# Chuyển ứng dụng OTP, đổi số điện thoại và thay thiết bị

> **Chương:** Đăng ký và vòng đời yếu tố  
> **Module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các yếu tố và cách duy trì độ tin cậy của chúng trong suốt vòng đời tài khoản. Đây là kiến thức **bảo mật nói chung**, không gắn với ngôn ngữ lập trình hoặc một hệ sinh thái thiết bị cụ thể.

## 1. Tình huống: đổi điện thoại không chỉ là chuyển dữ liệu

Một người dùng mua điện thoại mới. Họ sao chép ứng dụng tạo mã TOTP sang máy mới rồi xóa ứng dụng trên máy cũ. Một người khác chuyển nhà mạng và đổi số nhận SMS OTP. Cả hai tưởng rằng “MFA đã được chuyển xong”. Tuy nhiên:

- Trong trường hợp TOTP, **cùng seed có thể đang tồn tại ở cả hai máy**, hoặc đã được lưu trong bản sao lưu/sync. Xóa biểu tượng ứng dụng không tự thu hồi seed từng được sao chép.
- Trong trường hợp SMS, **số mới là một điểm nhận mã khác**. Chứng minh người yêu cầu đọc được SMS tại số mới không chứng minh họ có quyền thay authenticator đã bảo vệ tài khoản.
- Nếu mất điện thoại cũ, người dùng không còn cách xác thực đủ mạnh để tự thay đổi yếu tố. Đây là **khôi phục tài khoản**, không phải đường tắt “tắt MFA rồi đăng ký lại”.

Hành động nhỏ trên giao diện — *Change authenticator*, *Change phone number*, *Replace device* — thực tế là **thay đổi chuỗi kiểm soát tài khoản**. Nếu một kẻ tấn công có mật khẩu bị lộ hoặc cookie phiên đánh cắp được phép tự thay MFA, lớp bảo vệ vốn được thiết kế chống chiếm tài khoản sẽ bị vô hiệu hóa từ chính chức năng quản lý nó.

**Nguyên tắc xuyên suốt bài học:**

> **Xác thực đủ mạnh trước khi thay đổi → liên kết và kiểm chứng phương thức mới → chỉ sau đó thu hồi phương thức cũ → thông báo và lưu bằng chứng.**  
> Nếu phương thức cũ đã mất hoặc bị nghi xâm phạm, đi qua **quy trình recovery riêng có kiểm soát**, không mặc định bỏ qua MFA.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt *chuyển dữ liệu/seed*, *liên kết authenticator mới*, *thay thiết bị* và *khôi phục tài khoản*.
2. Giải thích cách TOTP/HOTP được liên kết với tài khoản và nguy cơ seed còn tồn tại sau khi chuyển ứng dụng.
3. Thiết kế trình tự chuyển ứng dụng OTP an toàn khi **còn** và khi **không còn** thiết bị cũ.
4. Giải thích vì sao đổi số nhận SMS/voice là thay đổi authenticator theo NIST SP 800-63B-4.
5. Xử lý các tình huống SIM swap, chuyển mạng giữ số, tái cấp số, điện thoại bị mất và passkey đồng bộ.
6. Xác định kiểm soát cần thiết cho người dùng, bộ phận hỗ trợ và hệ thống xác thực.
7. Viết yêu cầu nghiệm thu, audit và phản ứng sự cố mà không tạo đường vòng password-only.
8. Đánh giá tính khả dụng và phương án dự phòng tương xứng với mức bảo đảm cần duy trì.

## 2. Hiểu đúng “authenticator” trong vòng đời MFA

**Authenticator** là phương tiện hoặc bí mật được liên kết với tài khoản để chứng minh quyền kiểm soát một yếu tố khi xác thực. Việc liên kết được gọi là **binding/enrollment**; việc ngừng chấp nhận gọi là **revocation/unbinding**.

| Phương thức | Đối tượng cần quản lý | Khi chuyển sang nơi khác, rủi ro chủ yếu |
|---|---|---|
| **TOTP trong ứng dụng** | Shared secret (*seed*), cấu hình thời gian/thuật toán, trạng thái đăng ký | Seed bị sao chép; máy cũ vẫn có thể tạo mã |
| **HOTP trên token/ứng dụng** | Shared secret và bộ đếm đã đồng bộ | Bản sao seed/counter lệch; mã cũ còn hiệu lực ngoài dự kiến |
| **SMS/voice OTP** | Số đã đăng ký và quyền kiểm soát thiết bị/kênh PSTN | SIM swap, porting, chuyển tiếp cuộc gọi, số tái cấp |
| **Push authentication** | Credential/khóa và thiết bị ứng dụng đã liên kết với verifier | Push token hoặc thiết bị cũ vẫn được phép phê duyệt |
| **Passkey/WebAuthn** | Credential ID, public key tại dịch vụ, private key ở authenticator | Không hiểu khác biệt giữa credential gắn thiết bị và đồng bộ |
| **Khóa bảo mật rời** | Credential gắn với khóa cụ thể và cơ chế kích hoạt | Mất token, cấp lại mà không thu hồi credential cũ |
| **Recovery code** | Bí mật dự phòng dùng một lần, trạng thái đã sử dụng | Sao chép mã hoặc dùng recovery để vượt quy trình binding |

**Không đồng nhất số điện thoại, thiết bị và authenticator.** Một điện thoại có thể chứa nhiều TOTP seed, passkey và ứng dụng push; một số điện thoại có thể được chuyển sang SIM/thiết bị khác; một passkey có thể được đồng bộ qua nhiều thiết bị. Mỗi loại có chính sách đăng ký và thu hồi khác nhau.

### 2.1. Sơ đồ vòng đời

~~~mermaid
flowchart LR
    A["Đăng ký ban đầu"] --> B["Liên kết và xác minh authenticator"]
    B --> C["Sử dụng thường ngày"]
    C --> D{"Thay đổi xảy ra?"}
    D -->|"Đổi app/thiết bị/số"| E["Xác thực đủ mức + kiểm tra rủi ro"]
    E --> F["Liên kết phương thức mới"]
    F --> G["Kiểm tra đăng nhập mới thành công"]
    G --> H["Thu hồi phương thức cũ"]
    H --> I["Thông báo + audit + rà soát phiên"]
    I --> C
    D -->|"Mất hoặc bị chiếm"| R["Recovery / incident response riêng"]
    R --> F
~~~

Sơ đồ là trình tự tham chiếu. **Không cố dùng thiết bị cũ để xác nhận khi thiết bị đã bị đánh cắp hoặc bị xâm phạm**; trong tình huống ấy, quy trình recovery và thu hồi khẩn cấp có thể được kích hoạt trước khi người dùng đăng ký lại.

### 2.2. Khác biệt giữa các hành động

- **Migration:** đưa phương thức đang dùng sang app hoặc thiết bị khác. Có thể là *sao chép cùng secret* hoặc *đăng ký một secret/credential mới*.
- **Replacement:** thay authenticator đang liên kết bằng một authenticator khác; cần chứng minh quyền thay và quản lý thời điểm thu hồi.
- **Additional binding:** đăng ký thêm authenticator độc lập làm dự phòng, không nhất thiết xóa cái cũ.
- **Account recovery:** khôi phục khi người dùng không còn kiểm soát đủ authenticator để đạt mức xác thực mong muốn.
- **Compromise response:** xử lý nghi lộ seed, mất SIM, khóa bị đánh cắp hoặc liên kết trái phép; cần ưu tiên bảo vệ tài khoản và điều tra.

Đổi điện thoại **không tự là recovery** nếu người dùng còn authenticator đủ mạnh khác để xác thực và liên kết thiết bị mới một cách bình thường.

## 3. Chuyển ứng dụng TOTP: ba con đường với mức rủi ro khác nhau

TOTP (RFC 6238) tính mã ngắn hạn từ **shared secret** và thời gian. Ứng dụng tạo mã có thể làm việc offline; máy chủ giữ thông tin cho phép xác minh mã đó. Có ba kiểu “chuyển app” thường gặp:

| Cách chuyển | Điều gì được chuyển? | Máy cũ còn tạo mã không? | Kết luận bảo mật |
|---|---|---|---|
| **Export/import hoặc quét mã chuyển ứng dụng** | Thường là **cùng seed TOTP** | **Có thể có** nếu bản sao vẫn tồn tại | Không phải rotate secret; cần quản lý tất cả bản sao |
| **Khôi phục từ cloud backup/sync của ứng dụng OTP** | Secret hoặc credential trong hệ thống đồng bộ | **Có thể**, tùy đồng bộ và thu hồi | Phải đánh giá bảo vệ tài khoản sync và điểm khôi phục |
| **Đăng ký lại TOTP từ từng dịch vụ** | **Seed mới** do từng dịch vụ cấp qua binding mới | Seed cũ phải bị vô hiệu hóa sau chuyển | Có thể thu hồi thực sự nếu verifier không còn chấp nhận seed cũ |

**Điểm then chốt:** app OTP không nhất thiết là nơi dịch vụ quyết định đã thu hồi yếu tố. **Verifier của từng dịch vụ** mới biết seed/credential nào đang được phép sử dụng.

### 3.1. Phương án A — Giữ cùng seed qua chuyển ứng dụng

Một số ứng dụng hỗ trợ xuất dữ liệu OTP hoặc đồng bộ được bảo vệ. Người dùng chuyển dữ liệu sang máy mới, rồi cả máy mới và máy cũ có thể hiển thị **cùng mã TOTP** ở cùng thời điểm.

Ưu điểm: đỡ phải đăng ký lại tại từng dịch vụ, hữu ích khi thay máy mà vẫn kiểm soát được thiết bị cũ.

Rủi ro và điều kiện:

- Tệp/QR xuất có thể chứa **nhiều seed dài hạn**, không chỉ một mã sáu chữ số.
- Bản sao QR hoặc ảnh chụp màn hình có thể tạo thêm một thiết bị thứ ba mà người dùng không biết.
- Bản sao trong cloud backup hoặc kho mật khẩu vẫn tồn tại sau khi xóa app trên điện thoại.
- Nếu nghi seed đã lộ, **không được coi thao tác import là khôi phục an toàn**; cần rotate/đăng ký lại tại dịch vụ.
- Sau khi chuyển, phải kiểm tra ứng dụng mới có tạo mã hợp lệ, đồng hồ chính xác và các mục đã xuất đầy đủ.

**Không đưa QR export hoặc seed vào email, ticket, chat, ổ đĩa chia sẻ hay ảnh chụp tài liệu học tập.** Mã sáu số hết hạn nhanh; còn QR provisioning/seed có thể cho phép tạo các mã trong tương lai.

### 3.2. Phương án B — Liên kết lại TOTP bằng seed mới tại dịch vụ

Khi dịch vụ hỗ trợ **thay authenticator TOTP**, lựa chọn an toàn hơn về thu hồi là tạo seed mới:

1. Vào đúng địa chỉ/ứng dụng chính thức; xác thực lại bằng phương thức đã đăng ký và đáp ứng chính sách.
2. Chọn thao tác đổi hoặc thêm authenticator; dịch vụ kiểm tra quyền, rủi ro và thời hạn xác thực.
3. Dịch vụ tạo **seed mới ngẫu nhiên**, chỉ cấp qua quy trình bảo vệ.
4. Người dùng quét QR **trên thiết bị mới**, kiểm tra tên tài khoản/dịch vụ.
5. Dịch vụ yêu cầu nhập **mã xác minh tạo từ seed mới** để chứng minh provisioning thành công.
6. Dịch vụ ghi nhận binding mới, gửi thông báo qua kênh độc lập.
7. Sau khi cách đăng nhập mới được kiểm chứng, seed/credential cũ được **thu hồi tại verifier**.
8. Kiểm tra phương thức cũ không còn được chấp nhận; cập nhật danh sách thiết bị và mã khôi phục nếu chính sách yêu cầu.

Nếu dịch vụ chỉ cho **một** TOTP authenticator, giao diện có thể thay seed cũ ngay khi thiết lập seed mới. Trong trường hợp đó, hệ thống cần **quy trình chuyển trạng thái nguyên tử, có xử lý lỗi**: không để tài khoản mất cả hai phương thức khi người dùng chưa xác minh seed mới, đồng thời không giữ seed cũ hoạt động vô hạn.

**Không có một nút “chuyển toàn bộ TOTP” ở cấp hệ điều hành có thể buộc tất cả dịch vụ từ xa thu hồi secret cũ**. Mỗi dịch vụ có mô hình binding riêng.

### 3.3. Phương án C — Chuyển sang một loại authenticator khác

Người dùng có thể muốn thay TOTP bằng passkey, khóa FIDO2 hoặc một phương thức chống phishing. Đây là **đăng ký yếu tố khác**, không phải sao chép seed TOTP.

Đối với tài khoản nhạy cảm, đây có thể là dịp nâng bảo vệ khỏi phishing relay. Tuy vậy, cần:

- Đảm bảo phương thức mới đáp ứng mức AAL và chính sách của tài nguyên.
- Xác minh rằng verifier đã nhận credential mới và đăng nhập được.
- Chỉ thu hồi TOTP cũ khi không làm mất khả năng recovery cần thiết.
- Kiểm tra không còn đường đăng nhập cũ yếu hơn nhưng vẫn có quyền truy cập tương đương trái với chính sách.

### 3.4. Một checklist ngắn dành cho người dùng còn máy cũ

~~~text
[ ] Đăng nhập dịch vụ thật bằng phương thức đang hợp lệ.
[ ] Kiểm tra phương án thêm hoặc thay OTP được dịch vụ hỗ trợ.
[ ] Cài và bảo vệ thiết bị/ứng dụng mới trước khi thao tác.
[ ] Không chụp/chia sẻ QR hoặc seed xuất từ ứng dụng.
[ ] Xác nhận mã trên thiết bị mới hoạt động qua verifier.
[ ] Kiểm tra tài khoản có authenticator dự phòng phù hợp.
[ ] Thu hồi seed/thiết bị cũ tại từng dịch vụ khi cần.
[ ] Thử đăng nhập mới và xác minh phương thức cũ bị từ chối.
[ ] Kiểm tra thông báo thay đổi và danh sách thiết bị.
[ ] Chỉ sau đó mới xóa an toàn dữ liệu khỏi máy cũ.
~~~

Đối với thiết bị **đã bị mất hoặc bị đánh cắp**, bỏ bước dùng máy cũ; chuyển sang phần recovery/incident ở mục 7 và 8.

## 4. HOTP và các ứng dụng OTP không chỉ dùng thời gian

HOTP (RFC 4226) khác TOTP ở **bộ đếm sự kiện**. Nếu hai bản sao ứng dụng HOTP cùng giữ seed nhưng có bộ đếm tách biệt, mỗi bản có thể đi trước hoặc đi sau verifier, gây lỗi đồng bộ và tăng cửa sổ chấp nhận.

Do đó, khi chuyển một authenticator HOTP:

- Không mặc định copy seed là đủ; còn phải quản lý **trạng thái counter**.
- Dùng cơ chế resynchronization chính thức, có giới hạn và bảo vệ chống đoán thử.
- Nếu hỗ trợ, **cấp authenticator mới có secret độc lập** sẽ dễ kiểm toán hơn sao chép token.
- Verifier phải bảo đảm mã/counter đã chấp nhận không được dùng lại và cập nhật trạng thái nguyên tử.

**TOTP và HOTP khác thuật toán vận hành**, nhưng đều có rủi ro chung: bản sao secret ở máy cũ có thể tiếp tục tạo mã đúng nếu verifier vẫn tin secret đó.

## 5. Đổi số điện thoại nhận SMS/voice là binding mới

Một người dùng có thể đổi số vì chuyển nơi ở, đổi thuê bao, mất SIM hoặc muốn dùng số công việc. Theo **NIST SP 800-63B-4**, việc đặt hoặc thay **số điện thoại đã đăng ký** dùng xác thực ngoài băng qua PSTN được xem là **liên kết một authenticator mới**, không chỉ là cập nhật trường liên hệ.

**Nhận được OTP tại số mới chỉ chứng minh ai đó kiểm soát kênh mới ở thời điểm đó**; không chứng minh người đó được quyền thay yếu tố đang bảo vệ tài khoản.

### 5.1. Trình tự thay số khi người dùng còn authenticator hợp lệ

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Dịch vụ / CSP
    participant N as Số mới
    participant O as Kênh thông báo độc lập
    U->>S: Yêu cầu thay số nhận OTP
    S->>U: Yêu cầu tái xác thực đủ mức
    U-->>S: Bằng chứng authenticator đang liên kết
    S->>S: Kiểm tra quyền + tín hiệu rủi ro
    S->>N: Gửi mã xác nhận số mới
    N-->>U: Mã qua SMS/voice
    U->>S: Nhập mã còn hạn
    S->>S: Xác minh + tiêu thụ mã, bind số mới
    S->>O: Thông báo thay authenticator
    S->>S: Thu hồi số cũ theo chính sách
~~~

Các bước quản trị cần bảo vệ:

1. **Phân biệt số liên hệ với số nhận OTP.** Người dùng có thể cập nhật số để nhận thông báo mà không được tự thay số dùng xác thực, nếu chính sách tách hai trường.
2. **Tái xác thực trước thay đổi** bằng authenticator đã liên kết ở mức yêu cầu; không chỉ dựa vào cookie phiên cũ.
3. **Kiểm tra rủi ro:** thiết bị lạ, hành vi bất thường, SIM swap, number porting, thay số mới liên tục, dấu hiệu chiếm session.
4. **Xác minh điểm nhận mới:** gửi mã có thời hạn, giới hạn thử, chỉ chấp nhận một lần.
5. **Thông báo qua kênh độc lập** đã có trước đó, không chỉ gửi tới số mới mà người yêu cầu vừa nhập.
6. **Quản lý chuyển trạng thái:** tránh chấp nhận cả số cũ và số mới vô thời hạn; xác minh cấu hình cuối cùng, ghi audit.
7. **Áp kiểm soát bổ sung** cho giao dịch rủi ro cao sau khi đổi số theo chính sách, chẳng hạn step-up bằng khóa bảo mật hoặc đánh giá lại giao dịch.

Việc trì hoãn một số thao tác nhạy cảm sau đổi số có thể là **biện pháp quản trị rủi ro nội bộ**, không phải một thời hạn bắt buộc chung áp dụng cho mọi dịch vụ theo NIST.

### 5.2. Các tình huống dễ nhầm

| Tình huống | Bản chất thay đổi | Cách đánh giá |
|---|---|---|
| **Đổi điện thoại nhưng giữ nguyên SIM và số** | Điểm cuối/thiết bị nhận có thể thay đổi, số vẫn như cũ | Kiểm tra quyền sở hữu thiết bị, trạng thái binding và rủi ro |
| **Chuyển nhà mạng nhưng giữ số** | Định tuyến và quan hệ nhà mạng thay đổi | Xem tín hiệu *number porting*; không tự cho rằng luôn an toàn |
| **Đổi sang số mới hoàn toàn** | **Binding số nhận OTP mới** | Cần xác thực đủ mức và xác minh số mới |
| **eSIM bị chuyển sang thiết bị khác** | Quyền kiểm soát số có thể chuyển sang điểm cuối mới | Theo dõi SIM/device change; đánh giá chiếm tài khoản |
| **Mất số cũ** | Không còn phương thức SMS/voice đã đăng ký | Dùng authenticator khác hoặc recovery; không chỉ OTP tới số mới |
| **Số cũ bị nhà mạng cấp lại** | Người khác có thể nhận mã của tài khoản cũ | Thu hồi binding cũ và điều tra nguy cơ truy cập trái phép |
| **Số tổng đài/VoIP chuyển tiếp** | Nhiều người/điểm cuối có thể nhận cuộc gọi | Đánh giá tính phù hợp làm authenticator sở hữu cá nhân |

**SMS/voice qua PSTN là phương thức bị hạn chế (*restricted authenticator*)** trong NIST SP 800-63B-4; nhà cung cấp phải đáp ứng các điều khoản liên quan và cung cấp loại authenticator thay thế. Trước khi gửi OOB qua PSTN, verifier **nên** xét tín hiệu đổi SIM, đổi thiết bị, chuyển số hoặc hành vi bất thường.

### 5.3. Vì sao không dùng SMS gửi số mới để xác nhận việc đổi số?

Nếu chỉ cần mật khẩu và OTP ở **số mới do người yêu cầu tự nhập**, kẻ biết mật khẩu đã lộ có thể nhập **số của chính mình**, nhận mã và chiếm tài khoản. Việc chứng minh số mới hoạt động là **bước cần nhưng không đủ**.

Nếu người dùng không còn authenticator cũ, phải chuyển sang **quy trình account recovery đã thiết kế trước**, với mức bằng chứng phù hợp chứ không thay thế bằng OTP của số lạ.

## 6. Thay thiết bị: cùng điện thoại nhưng nhiều loại khóa khác nhau

Đổi máy ảnh hưởng từng phương thức theo cách riêng:

| Authenticator trên máy cũ | Trên máy mới thường cần gì? | Cần làm với máy cũ |
|---|---|---|
| **App TOTP** | Chuyển seed có bảo vệ **hoặc** đăng ký secret mới ở từng dịch vụ | Xóa bản sao sau khi xác minh; thu hồi seed cũ tại verifier nếu đã rotate |
| **Push MFA** | Liên kết lại thiết bị/app và credential nhận push với verifier | Gỡ đăng ký thiết bị cũ; kiểm tra push token/registration cũ không còn được chấp nhận |
| **SMS/voice** | Chuyển SIM/eSIM/số, nhưng đánh giá nguy cơ quyền kiểm soát | Vô hiệu hóa SIM cũ khi cần; theo dõi porting/SIM swap |
| **Passkey đồng bộ** | Có thể khôi phục qua hệ sinh thái passkey đã được phép | Quản lý thiết bị tin cậy, thu hồi thiết bị cũ và kiểm tra phiên |
| **Passkey gắn thiết bị** | Đăng ký credential mới với dịch vụ | Thu hồi credential của thiết bị cũ khi không còn dùng |
| **Khóa bảo mật vật lý** | Dùng khóa đã đăng ký trên thiết bị mới hoặc đăng ký khóa mới | Nếu khóa mất/bị đánh cắp, thu hồi credential liên quan |
| **Recovery codes** | Truy cập bản lưu an toàn đã được cung cấp trước | Không lưu chung với toàn bộ credential bị mất |

### 6.1. Passkey đồng bộ không phải chuyển TOTP seed

Passkey/WebAuthn dùng **khóa công khai**; dịch vụ giữ public key và credential ID, authenticator hoặc hệ sinh thái passkey quản lý private key. Khi passkey được đồng bộ, việc đổi máy có thể không cần tạo một credential mới ở từng dịch vụ, tùy cơ chế của nhà cung cấp.

Nhưng **khôi phục qua cloud là một ranh giới tin cậy riêng**. Cần đánh giá tài khoản nhà cung cấp sync, các bước khôi phục, danh sách thiết bị và khả năng thu hồi. NIST SP 800-63B-4 có điều kiện cho **syncable authenticators tại AAL2**, nhưng AAL3 yêu cầu khóa không thể xuất theo những điều khoản liên quan. Không coi “passkey hoạt động trên máy mới” là bằng chứng khóa luôn gắn phần cứng.

### 6.2. Phương thức push thường phụ thuộc đăng ký thiết bị

Không tự suy luận rằng đăng nhập cùng tài khoản ứng dụng trên điện thoại mới sẽ chuyển luôn binding của push MFA. Tùy kiến trúc, verifier có thể gắn một credential thiết bị, khóa mật mã hoặc đăng ký riêng. Cần kiểm tra **danh sách authenticator được liên kết tại dịch vụ**, không chỉ tên ứng dụng đã cài.

Một thiết bị cũ có thể còn được phép **duyệt push** dù người dùng không giữ máy. Khi nghi ngờ đã mất quyền kiểm soát, phải thu hồi binding cũ; chỉ tắt thông báo trên thiết bị không đủ.

## 7. Khi mất điện thoại hoặc không còn yếu tố cũ: dùng account recovery

Khi người dùng **không còn kiểm soát những authenticator cần thiết** để đạt AAL mong muốn, cần **account recovery**. NIST SP 800-63B-4 tách recovery khỏi xác thực thông thường vì bằng chứng, quy trình và rủi ro khác nhau.

### 7.1. Recovery không phải nút “Skip MFA”

Các nhóm phương thức recovery được NIST nhận diện gồm:

- **Saved recovery codes:** mã đã cấp để người dùng cất giữ an toàn từ trước.
- **Issued recovery codes:** mã được phát hành theo quy trình xác minh và chuyển phát được quy định.
- **Recovery contacts:** bên liên hệ được liên kết theo quy trình phục hồi.
- **Lặp lại identity proofing:** thực hiện lại bước kiểm chứng danh tính đã áp dụng, khi thích hợp.
- Những phương thức đặc thù khác có thể được tổ chức chấp nhận **theo đánh giá rủi ro và tài liệu hóa**.

Không suy luận rằng **một email hoặc một mã SMS gửi tới số mới** luôn đủ để khôi phục mọi tài khoản. Yêu cầu kết hợp bằng chứng recovery **phụ thuộc AAL và lịch sử proofing**, phải đối chiếu điều khoản cụ thể của tiêu chuẩn và chính sách hệ thống.

### 7.2. Quy trình recovery có thể quản trị

~~~mermaid
flowchart TD
    A["Người dùng không còn authenticator đủ mức"] --> B["Khởi tạo recovery qua kênh chính thức"]
    B --> C["Áp chính sách recovery của tài khoản / AAL"]
    C --> D{"Bằng chứng hợp lệ và đánh giá rủi ro đạt?"}
    D -->|Không| E["Từ chối hoặc chuyển kiểm tra có giám sát"]
    D -->|Có| F["Cho phép bind authenticator mới theo phạm vi"]
    F --> G["Xác minh phương thức mới + thu hồi phương thức mất"]
    G --> H["Thông báo độc lập, audit, rà soát phiên"]
~~~

Khi recovery thành công, hệ thống cần xem đó là **sự kiện có rủi ro**, ghi nhận và thông báo. Không tự động nâng mọi phiên cũ lên mức bảo đảm cao chỉ vì tài khoản vừa vượt recovery.

### 7.3. Nhân viên hỗ trợ không được “cấp lại MFA” bằng thông tin dễ biết

Tên, ngày sinh, địa chỉ, số nhân viên hoặc câu hỏi bí mật có thể bị lộ hoặc suy đoán. Một nhân viên hỗ trợ có thể bị **social engineering** để gỡ MFA rồi cho kẻ tấn công đăng ký TOTP của họ.

Biện pháp cần có:

- Quy trình recovery được phê duyệt, không tùy nghi theo cảm tính.
- Phân quyền nhân viên và phê duyệt bổ sung khi tài khoản nhạy cảm.
- Kênh kiểm chứng đủ tin cậy, không dựa duy nhất vào kênh đã bị chiếm.
- Thông báo thay authenticator, audit và khả năng điều tra/hủy liên kết sai.
- Giới hạn thời gian và phạm vi credential/phiên được cấp trong recovery.
- Không cung cấp secret OTP cũ hoặc QR provisioning cho nhân viên hỗ trợ.

## 8. Mất, đánh cắp hoặc nghi lộ thiết bị: thứ tự ứng phó khác chuyển máy bình thường

**Nếu thiết bị vẫn do người dùng kiểm soát**, có thể thêm và thử authenticator mới trước khi thu hồi cái cũ. **Nếu thiết bị đã bị đánh cắp hoặc seed lộ**, ưu tiên giảm nguy cơ kẻ tấn công sử dụng nó.

### 8.1. Các bước ứng phó

1. **Báo sự cố qua kênh chính thức**, đánh giá thiết bị nào và dịch vụ nào có thể bị ảnh hưởng.
2. **Bảo vệ tài khoản/phiên:** thu hồi những phiên đáng nghi, rà soát đổi mật khẩu nếu có nguy cơ bị lộ, kiểm tra thay đổi email/số/recovery.
3. **Thu hồi authenticator mất/compromised tại các verifier liên quan.** Xóa từ xa thiết bị có thể hữu ích nhưng **không thay thế revocation phía dịch vụ**.
4. **Kiểm tra nhà mạng** nếu là SIM/eSIM hoặc số nhận SMS/voice; xử lý SIM swap/number porting.
5. **Dùng authenticator dự phòng hoặc recovery hợp lệ** để liên kết phương thức mới.
6. **Rà soát audit:** đăng nhập lạ, lần đổi yếu tố, thêm recovery contact, thiết bị và giao dịch.
7. **Thông báo và theo dõi** theo quy trình sự cố; cập nhật phương án dự phòng để tránh lặp lại.

Nếu nghi **seed TOTP đã bị sao chép**, chỉ đổi thiết bị hoặc xóa ứng dụng cũ **không đủ**. Phải tạo seed/credential mới tại dịch vụ và bảo đảm seed cũ không còn được verifier chấp nhận.

### 8.2. Sự khác biệt giữa hai kiểu mất mát

| Tình huống | Hướng ưu tiên |
|---|---|
| Máy cũ bị hỏng nhưng không có dấu hiệu lộ secret | Dùng backup/recovery, bind mới, thu hồi cái cũ khi xác minh được |
| Máy cũ bị đánh cắp, có nguy cơ mở khóa | Thu hồi thiết bị/credential và phiên đáng nghi sớm; điều tra |
| QR export TOTP bị chụp | Coi seed có thể đã bị sao chép, rotate tại từng dịch vụ |
| SIM swap chưa được giải quyết | Không gửi thêm OTP tới số có thể bị chiếm; dùng kênh độc lập |
| Passkey sync account bị chiếm | Bảo vệ tài khoản sync, các thiết bị được tin cậy và credential tại RP; không chỉ thay PIN điện thoại |
| Khóa bảo mật phần cứng bị mất | Thu hồi credential của khóa ở các RP; đăng ký khóa thay thế theo policy |

## 9. Yêu cầu cho hệ thống và đội vận hành

Một UI thân thiện không đủ; dịch vụ cần bảo vệ **đặc quyền thay authenticator** và khả năng kiểm toán.

### 9.1. Mẫu quy tắc chính sách

~~~text
ĐẦU VÀO:
  account
  requested_change_type
  authentication_evidence
  requested_AAL
  device_and_session_risk
  recovery_state

QUY TẮC:
  1. Xác định tác vụ: thêm, thay, thu hồi, đổi số, phục hồi.
  2. Yêu cầu xác thực đủ mức trước binding mới.
  3. Kiểm tra rủi ro của phiên, thiết bị, SIM/porting và lịch sử thay đổi.
  4. Chỉ cấp seed/credential mới qua kênh được bảo vệ.
  5. Xác minh rằng authenticator mới thực sự dùng được.
  6. Ghi nhận binding mới; thu hồi cái cũ theo trạng thái chuyển đổi.
  7. Gửi thông báo độc lập và lưu audit.
  8. Nếu không có authenticator đủ mức:
       DÙNG recovery theo chính sách, KHÔNG tự bỏ MFA.
~~~

Theo NIST SP 800-63B-4, khi **liên kết authenticator bổ sung sau enrollment**, CSP phải yêu cầu xác thực ở mức **thấp hơn giữa AAL cao nhất tài khoản hiện có và AAL cao nhất mà authenticator mới sẽ được dùng**. Cách diễn đạt này tránh trường hợp tài khoản mới chỉ có AAL1 bị yêu cầu thực hiện AAL2 vốn chưa khả thi để thêm phương thức AAL2 đầu tiên. Chính sách tổ chức có thể thêm kiểm soát theo rủi ro; không biến một phiên AAL1 thành bằng chứng AAL2.

### 9.2. Đảm bảo tính nhất quán khi thay đổi

Một lần thay MFA có nhiều bước và có thể lỗi giữa chừng. Ví dụ:

- Dịch vụ phát seed mới nhưng ứng dụng chưa quét được.
- Người dùng xác minh mã mới nhưng backend chưa lưu binding.
- Số mới xác minh được nhưng thông báo bảo mật không gửi được.
- Seed cũ đã bị xóa trong lúc session đăng ký mới hết hạn.
- Hai request đổi MFA chạy đồng thời, một request ghi đè request kia.

Thiết kế cần **quản lý trạng thái chuyển đổi rõ ràng**: pending → verified → active → revoked, có timeout, giới hạn thử, bảo vệ race condition, xử lý rollback hoặc hỗ trợ an toàn khi chuyển đổi thất bại. Đừng để hai phiên song song đều thay đổi credential mà không phát hiện xung đột.

### 9.3. Bằng chứng và giám sát

| Sự kiện | Nội dung tối thiểu cần theo dõi | Không nên lưu |
|---|---|---|
| Khởi tạo đổi yếu tố | Tài khoản, thời điểm, loại thao tác, mức xác thực đã có | Mật khẩu/PIN/seed thô |
| Binding mới | ID authenticator, phương thức, kết quả xác minh | QR provisioning, private key |
| Đổi số | Trạng thái xác minh, tín hiệu SIM/porting, kết quả chính sách | OTP SMS/voice và số đầy đủ ở log công khai |
| Thu hồi | Authenticator nào bị vô hiệu, ai thực hiện, lý do | Bí mật đủ để tái tạo authenticator |
| Recovery | Phương thức recovery, trạng thái duyệt, thông báo | Recovery code nguyên văn |
| Cảnh báo bất thường | Thiết bị lạ, nhiều lần thay liên tiếp, thay bằng kênh đáng ngờ | Dữ liệu nhận diện không cần thiết |

Cần giới hạn người xem log, chính sách retention và cơ chế phản ứng khi phát hiện binding trái phép. **Mã mới và seed dài hạn là bí mật**, không phải dữ liệu “debug” được phép đưa vào ticket.

## 10. Những lỗi thiết kế phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
|---|---|---|
| **Cho đổi MFA bằng session đang đăng nhập** | Cookie bị chiếm có thể đủ để chiếm luôn authenticator | Reauthentication/step-up đủ mức và kiểm soát rủi ro |
| **Chỉ gửi mã tới số mới để xác minh quyền đổi số** | Kẻ biết mật khẩu có thể nhập số của chính mình | Xác thực chủ tài khoản trước, rồi xác minh điểm nhận mới |
| **Xóa app cũ là xong migration** | Seed có thể vẫn ở backup, máy khác, ảnh QR | Rotate/revoke ở verifier nếu cần loại bỏ quyền cũ |
| **Quét QR export qua email/chat** | Lộ secret dài hạn của nhiều tài khoản | Chuyển qua cơ chế được bảo vệ, không lưu bản sao tùy tiện |
| **Đăng ký mới trước rồi bỏ qua bước thử** | Người dùng bị khóa nếu seed/credential mới không hoạt động | Xác minh authenticator mới qua verifier |
| **Giữ số cũ và số mới cùng hoạt động vô hạn** | Mở thêm kênh chiếm mã không được quản lý | Chuyển trạng thái có giới hạn, thu hồi theo policy |
| **Cho helpdesk xóa MFA khi biết ngày sinh** | Social engineering và dữ liệu cá nhân bị lộ | Recovery có kiểm chứng/phê duyệt, audit |
| **Dùng email OTP như MFA thay thế mặc định** | Không phải OOB authenticator đăng nhập theo NIST | Phân biệt xác minh liên hệ/recovery với MFA |
| **Không thông báo khi thêm authenticator** | Chủ tài khoản khó nhận ra chiếm đoạt | Thông báo độc lập với transaction binding |
| **Đồng bộ app OTP nhưng không kiểm tra recovery cloud** | Tài khoản sync có thể là đường chiếm seed | Đánh giá mã hóa, bảo vệ sync/recovery, thiết bị tin cậy |
| **Coi push trên máy mới là tự động liên kết** | Credential máy cũ có thể vẫn được tin | Kiểm tra danh sách binding, revoke cái cũ |
| **Một phương thức dự phòng nằm cùng máy mất** | Mất cả primary và backup trong một sự cố | Đăng ký backup có sự độc lập phù hợp |

## 11. Hướng dẫn cho người dùng và helpdesk theo từng tình huống

### 11.1. Người dùng còn thiết bị cũ, muốn đổi app OTP

- Xác minh mình đang thao tác **trong dịch vụ chính thức**.
- Kiểm tra app mới hỗ trợ chuyển dữ liệu nào và nguy cơ seed được sao chép.
- Nếu dịch vụ hỗ trợ rotate TOTP, chọn đăng ký seed mới và kiểm tra mã từ máy mới.
- Xác nhận đã có phương thức dự phòng không cùng điểm lỗi.
- Thu hồi authenticator cũ ở dịch vụ khi cần, rồi mới xóa dữ liệu trên máy cũ.

**Helpdesk nên hỏi:** “Bạn còn thiết bị cũ và có thể xác thực đủ mức không?”; không yêu cầu người dùng gửi ảnh QR, mã OTP còn hiệu lực hoặc seed.

### 11.2. Người dùng đổi số, còn authenticator khác

- Dùng authenticator đã liên kết để tái xác thực.
- Yêu cầu thay số qua chức năng chính thức; kiểm tra số mới và các cảnh báo rủi ro.
- Nhận thông báo thay số ở kênh độc lập.
- Kiểm tra số cũ đã ngừng nhận mã cho tài khoản và các thiết bị lạ.
- Nếu hệ thống thông báo dấu hiệu SIM swap/porting đáng ngờ, giải quyết trước khi giao dịch giá trị cao.

**Helpdesk không nên** chấp nhận chỉ mã tới số mới hoặc thông tin cá nhân công khai làm bằng chứng đủ quyền đổi MFA.

### 11.3. Người dùng mất máy hoặc mất số

- Chặn việc dùng phương thức bị mất khi có nguy cơ chiếm đoạt.
- Sử dụng authenticator dự phòng đã liên kết hoặc quy trình recovery do dịch vụ cung cấp.
- Sau khi được xác minh, đăng ký phương thức mới và thu hồi phương thức cũ.
- Xem lại những phiên, thay đổi quyền và thông tin liên hệ gần thời điểm mất.
- Cấp lại/đánh giá mã recovery theo chính sách khi chúng có thể đã bị lộ.

### 11.4. Người dùng đang chuyển nhiều tài khoản

**Không coi việc mã của một dịch vụ hoạt động là bằng chứng mọi dịch vụ khác đã chuyển.** Mỗi nhà cung cấp duy trì seed/credential độc lập. Tạo **danh sách tên dịch vụ, trạng thái chuyển và kết quả thử đăng nhập**, tuyệt đối không ghi seed, mã QR hay recovery codes vào bảng theo dõi.

## 12. Khả năng tiếp cận và quyền riêng tư

Một quy trình thay thiết bị an toàn phải hữu dụng trong đời thực:

- Người dùng không còn điện thoại hoặc không có sóng cần **đường khôi phục thích hợp**, không bị bắt buộc nhận SMS ở số đã mất.
- Người dùng khuyết tật cần giao diện hỗ trợ screen reader, chữ rõ, thao tác đủ thời gian và phương thức không phụ thuộc duy nhất sinh trắc.
- Người dùng không sở hữu smartphone cần lựa chọn phù hợp như khóa bảo mật, token tương thích hoặc phương thức khác đạt mức bảo đảm được yêu cầu.
- Số điện thoại, lịch sử thiết bị và hành vi đổi authenticator là **dữ liệu cá nhân**; cần giới hạn thu thập, quyền truy cập và retention.
- Thông báo thay đổi phải dễ nhận biết nhưng **không tiết lộ seed, mã recovery hoặc toàn bộ thông tin nhạy cảm** qua kênh không bảo vệ.
- Người dùng có quyền kiểm tra và quản lý các authenticator đã liên kết trong phạm vi chính sách; không được đặt cơ chế xóa tài khoản/thu hồi quá khó khiến họ bỏ mặc thiết bị cũ.

**Tính khả dụng và bảo mật không phải lựa chọn loại trừ nhau.** Cơ chế dự phòng tốt nên giúp người dùng hợp lệ không mất tài khoản mà không tạo một đường thay yếu tố quá dễ cho kẻ tấn công.

## 13. Ma trận kiểm thử nghiệm thu vòng đời MFA

| Mã | Tình huống kiểm thử | Kết quả cần |
|---|---|---|
| T01 | Người dùng có TOTP cũ hợp lệ, đăng ký seed mới | Yêu cầu xác thực đủ mức; seed mới phải được chứng minh hoạt động |
| T02 | Đăng ký TOTP mới nhưng chưa xác minh mã | Không kích hoạt hoàn tất hoặc thu hồi seed cũ quá sớm |
| T03 | Seed cũ đã được revoke sau chuyển | Mã từ seed cũ bị từ chối |
| T04 | Export/import cùng TOTP seed sang hai máy | Hiểu đó là **hai bản sao cùng secret**, không phải hai yếu tố độc lập |
| T05 | Ảnh QR export bị lộ trong lab | Xử lý như nguy cơ lộ seed, rotate/revoke phù hợp |
| T06 | Chuyển HOTP nhưng counter bị lệch | Không chấp nhận cửa sổ vô hạn; xử lý resync có kiểm soát |
| T07 | Người dùng đổi số nhận SMS khi còn phương thức đủ mạnh | Tái xác thực trước binding; xác minh số mới |
| T08 | Chỉ biết mật khẩu và số mới muốn đổi MFA | Không mặc định được quyền thay authenticator bảo vệ tài khoản |
| T09 | Thay số có tín hiệu SIM swap hoặc number porting bất thường | Kiểm soát rủi ro tăng cường hoặc dừng theo policy |
| T10 | Số cũ bị thu hồi, hệ thống gửi mã thử tới số cũ | Không coi số cũ là authenticator còn hợp lệ |
| T11 | User đổi máy, push app mới cài nhưng chưa liên kết | Không nhận phê duyệt từ thiết bị mới khi chưa bind |
| T12 | Thiết bị push cũ đã bị revoke | Không thể tiếp tục duyệt yêu cầu |
| T13 | Passkey đồng bộ được dùng trên máy mới | Đánh giá trạng thái credential/UV và chính sách AAL, không mặc nhiên AAL3 |
| T14 | Passkey device-bound cũ bị mất | Credential cũ bị revoke tại RP, credential mới qua binding/recovery |
| T15 | Người dùng mất toàn bộ authenticator | Chỉ có recovery theo chính sách; không có password-only bypass mặc định |
| T16 | Helpdesk cố gỡ MFA bằng thông tin dễ đoán | Từ chối và ghi nhận thao tác |
| T17 | Một phiên bị đánh cắp yêu cầu thêm TOTP của attacker | Reauthentication/risk controls chặn đường chiếm tài khoản |
| T18 | Hai request đổi authenticator chạy đồng thời | Trạng thái không bị ghi đè trái phép; audit rõ lần thay đổi |
| T19 | Thay authenticator thành công | Chủ tài khoản nhận **thông báo độc lập** với transaction |
| T20 | Mất thiết bị đã có bằng chứng compromise | Thu hồi credential, rà soát phiên và điều tra trước khi coi hoàn tất |
| T21 | User không có smartphone hoặc không dùng được sinh trắc | Có quy trình thay thế phù hợp và đủ mức bảo đảm |
| T22 | Nhân viên hỗ trợ xem log thao tác chuyển OTP | Không tìm thấy seed, QR, OTP hay recovery code nguyên văn |

**Chỉ kiểm thử trong môi trường được ủy quyền**, sử dụng tài khoản, số thử và secret giả. Không gửi mã thật hoặc bản sao dữ liệu xác thực của người khác vào hệ thống báo lỗi/ticket.

### 13.1. Bằng chứng phải có khi nghiệm thu

1. Chính sách yêu cầu AAL khi **thêm/thay/gỡ authenticator**.
2. Sơ đồ và state machine cho pending/verified/active/revoked.
3. Bằng chứng xác thực lại, đánh giá rủi ro và kết quả xác minh phương thức mới.
4. Bằng chứng thiết bị/seed cũ không còn được phép khi đã thu hồi.
5. Log thông báo độc lập, phản hồi khi người dùng báo thay đổi trái phép.
6. Trường hợp recovery, người phê duyệt và bằng chứng đủ theo chính sách.
7. Ràng buộc privacy, quyền xem log, thời hạn lưu dữ liệu và xử lý sự cố.
8. Kiểm thử accessibility và phương thức dự phòng thực tế.

## 14. Tình huống thực hành

### Tình huống A — “Tôi xóa ứng dụng trên máy cũ rồi”

Người dùng chuyển TOTP sang điện thoại mới bằng chức năng export/import. Mã tạo trên máy mới hoạt động. Người dùng xóa app trên máy cũ, sau đó bán điện thoại.

**Phân tích:** nếu cùng seed đã được sao chép, verifier vẫn chấp nhận mã từ secret đó. Xóa app trên máy cũ có thể giảm rủi ro nếu xóa an toàn, nhưng không chứng minh seed không còn trong backup/ảnh QR. Nếu cần thu hồi quyền máy cũ hoặc nghi dữ liệu đã lộ, phải **rotate secret tại từng dịch vụ**, xác minh seed mới và revoke seed cũ.

### Tình huống B — “Tôi đổi số, gửi mã tới số mới cho tôi”

Người yêu cầu cung cấp mật khẩu tài khoản và số điện thoại mới, đề nghị hệ thống gửi một mã tới số mới để “xác minh danh tính”, trong khi số cũ đã mất.

**Phân tích:** mã gửi số mới chỉ xác minh quyền nhận tại điểm mới; chưa chứng minh được quyền thay authenticator của tài khoản. Cần **recovery đúng chính sách** hoặc xác thực bằng authenticator khác đã liên kết. Không tự chuyển thành password + SMS mới.

### Tình huống C — Mất điện thoại có app push và TOTP

Cùng một điện thoại chứa push MFA và app TOTP; người dùng không có backup authenticator.

**Phân tích:** dù có hai ứng dụng, **điểm lỗi chung là một thiết bị**. Cần recovery hợp lệ, rà soát nguy cơ chiếm tài khoản và cấp lại cả hai binding. Phòng ngừa: đăng ký phương thức dự phòng không phụ thuộc cùng thiết bị trước khi mất.

### Tình huống D — Thay SIM không đổi số nhưng tài khoản đăng nhập lạ

Người dùng đang dùng SMS OTP, phát hiện mất sóng bất ngờ và phiên đăng nhập lạ. Nhà mạng xác nhận SIM vừa được cấp lại.

**Phân tích:** đây có thể là **SIM swap**; không chỉ là “gửi lại OTP” hay chờ mã cũ hết hạn. Cần xử lý tài khoản/phiên, liên hệ nhà mạng, thu hồi hoặc tạm dừng kênh SMS có nguy cơ và chuyển sang authenticator độc lập, kiểm tra số và giao dịch thay đổi.

### Tình huống E — Nhân viên hỗ trợ đổi MFA để “giúp nhanh”

Một người tự xưng là quản lý gọi helpdesk yêu cầu gỡ MFA của nhân viên, cung cấp mã nhân viên, địa chỉ và tên phòng ban.

**Phân tích:** thông tin có thể bị lộ; chức vụ được tuyên bố không phải bằng chứng xác thực. Support phải dùng **quy trình phê duyệt/recovery có kiểm chứng**, lưu audit và thông báo cho tài khoản liên quan. Không mở ngoại lệ bằng cảm tính.

## 15. Tổng kết và tài liệu chính thức

**Thay thiết bị không đồng nghĩa thay authenticator; chuyển ứng dụng TOTP có thể chỉ sao chép seed; đổi số nhận OTP thực chất là binding một điểm nhận mới.** Điều quan trọng nhất là dịch vụ có thể trả lời:

- Ai đã chứng minh quyền thay đổi?
- Authenticator mới đã được kiểm chứng hoạt động chưa?
- Authenticator cũ còn được verifier chấp nhận hay đã thu hồi?
- Có bản sao seed/credential nào nằm ngoài kiểm soát?
- Nếu mất phương thức cũ, recovery có đủ bảo đảm?
- Người dùng có nhận được thông báo độc lập và có thể phản hồi sự cố không?

Một quy trình tốt **xác thực trước, bind mới an toàn, thử hoạt động, thu hồi đúng thời điểm, thông báo và audit**. Khi nghi bị xâm phạm, ưu tiên thu hồi và điều tra thay vì cố hoàn tất một cuộc chuyển đổi thông thường.

**Nguồn tham khảo chính thức:**

- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): binding, renewal, compromise, loss, revocation và account recovery.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, OOB và quy định PSTN về thay số nhận mã.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): yêu cầu AAL và phương pháp xác thực phù hợp.
- [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/): credential đồng bộ, bảo vệ khóa và các giới hạn AAL.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): cơ chế TOTP theo thời gian và secret dùng chung.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): cơ chế HOTP theo bộ đếm, đồng bộ và chống đoán thử.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): khuyến nghị thay MFA factors, recovery và thông báo.

