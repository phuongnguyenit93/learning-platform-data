# Phát lại, đánh cắp phiên và các đường vòng bỏ qua MFA

## 1. Vấn đề: có MFA không có nghĩa mọi đường vào tài khoản đều an toàn

Xác thực đa yếu tố (Multi-Factor Authentication — MFA) bổ sung bằng chứng từ ít nhất hai loại yếu tố khác nhau, chẳng hạn **mật khẩu (kiến thức)** và **khóa bảo mật đã đăng ký (sở hữu)**. MFA giúp giảm nguy cơ một mật khẩu bị lộ dẫn đến chiếm tài khoản, nhưng không phải một lớp bảo vệ bao trùm mọi giai đoạn sử dụng tài khoản.

Hãy xét ba sự cố:

1. Người dùng nhập mã xác thực một lần. Hệ thống vô tình **chấp nhận lại mã đã sử dụng**: đây là vấn đề **phát lại bằng chứng** (*replay*).
2. Người dùng đăng nhập hợp lệ bằng MFA, nhưng một đối tượng khác lấy được **cookie hoặc token phiên** rồi sử dụng phiên đó: đây là **đánh cắp/chiếm phiên** (*session theft/hijacking*). Đối tượng không nhất thiết phải vượt lại bước MFA.
3. Luồng đăng nhập bình thường yêu cầu MFA, nhưng trang khôi phục tài khoản hoặc một giao thức đăng nhập cũ cho phép truy cập chỉ với mật khẩu: đây là **đường vòng bỏ qua MFA** (*MFA bypass path*).

Ba rủi ro có thể cùng tồn tại nhưng có **điểm kiểm soát khác nhau**: tính mới và một lần của bằng chứng; quản lý vòng đời phiên; và tính nhất quán của chính sách trên mọi đường vào tài khoản.

Bài nằm trong chương **Mô hình đe dọa** thuộc module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Phạm vi là **bảo mật xác thực tổng quát** cho tài khoản, thiết bị, dịch vụ, hệ thống danh tính và các quy trình vận hành; không phụ thuộc ngôn ngữ lập trình hoặc framework.

Sau bài học, bạn có thể:

- Phân biệt **replay**, **relay thời gian thực**, **phishing**, **session hijacking**, **session fixation** và các đường bỏ qua chính sách MFA.
- Vẽ tài sản, luồng dữ liệu và ranh giới tin cậy trong một quy trình từ đăng nhập đến khôi phục tài khoản.
- Giải thích vì sao OTP hết hạn, mã dùng một lần, WebAuthn/FIDO và quản lý phiên xử lý **những lớp rủi ro khác nhau**.
- Nhận diện điểm yếu ở bước đăng ký/thay thế yếu tố, recovery, “nhớ thiết bị”, Single Sign-On (SSO), API và các luồng legacy.
- Chọn biện pháp phòng vệ theo từng rủi ro, có xét khả năng sử dụng và yêu cầu mức bảo đảm.
- Xây dựng ma trận kiểm thử **trong môi trường được cho phép**, quan sát kết quả và đề xuất phản ứng sự cố.

> **Nguyên tắc chính:** MFA bảo vệ quyết định **xác thực**, còn phiên và những quy trình **cấp lại hoặc thay thế quyền truy cập** phải có các kiểm soát riêng. Không được tuyên bố “đã bật MFA” nếu một đường khác vẫn cấp cùng quyền truy cập với mức bảo vệ yếu hơn.

## 2. Bốn đối tượng cần phân biệt trước khi lập mô hình đe dọa

| Đối tượng | Vai trò | Ví dụ | Mối đe dọa đặc trưng |
| --- | --- | --- | --- |
| **Yếu tố xác thực** | Loại bằng chứng người dùng cung cấp | Kiến thức, sở hữu, sinh trắc | Bị mất, đánh cắp, bị dùng sai mục đích |
| **Authenticator** | Phương tiện tạo bằng chứng xác thực | Ứng dụng TOTP, khóa FIDO2, thẻ thông minh | Seed/khóa bị sao chép, thiết bị bị mất hoặc bị thay |
| **Bằng chứng xác thực** | Giá trị/khẳng định được verifier kiểm tra tại một thời điểm | OTP, chữ ký challenge, assertion | Bị dùng lại, bị chuyển tiếp sang phiên khác |
| **Phiên truy cập** | Quyền truy cập sau khi đã xác thực | Session cookie, bearer access token, refresh token | Bị đánh cắp, không thu hồi được, tiếp tục dùng sau rủi ro |

**Verifier** là bên kiểm tra bằng chứng, còn **Relying Party (RP)** là dịch vụ dựa vào kết quả xác thực để cấp quyền. Trong hệ thống liên kết danh tính, một **Identity Provider (IdP)** có thể xác thực người dùng, rồi cấp xác nhận danh tính cho các ứng dụng RP; khi đó còn có **phiên IdP** và **phiên riêng của RP**.

Không phải mọi bí mật dùng trong xác thực đều là **yếu tố độc lập**: mật khẩu cộng PIN tĩnh được máy chủ so sánh vẫn thuộc nhóm kiến thức. Tương tự, một **session cookie** không tự trở thành một yếu tố sở hữu mới chỉ vì được lưu trên thiết bị người dùng.

## 3. Bản đồ tin cậy: từ đăng nhập đến phiên và khôi phục

```mermaid
flowchart LR
    U["Người dùng và authenticator"] -->|Mật khẩu / OTP / xác thực mật mã| V["Verifier / IdP"]
    V -->|Kết quả xác thực| S["Cấp phiên / token"]
    S -->|Cookie / token| B["Trình duyệt hoặc client"]
    B -->|Yêu cầu đã xác thực| A["Ứng dụng / API"]
    A -->|Kiểm tra quyền| D["Tài nguyên được bảo vệ"]
    R["Recovery / help desk / thay yếu tố"] -->|Đăng ký hoặc thay phương thức xác thực| V
    L["Legacy login / luồng phụ / SSO"] -->|Đường xác thực khác| V
    T["Đối tượng tấn công"] -. "Nhắm vào bằng chứng" .-> V
    T -. "Nhắm vào cookie/token" .-> B
    T -. "Lạm dụng đường vòng" .-> R
    T -. "Tìm luồng yếu hơn" .-> L
```

Đây là sơ đồ **logic**, không mô tả sản phẩm cụ thể. Một tài khoản có thể được bảo vệ tốt tại nút `Verifier` nhưng vẫn có điểm yếu ở nút `Cấp phiên` hoặc `Recovery`.

### 3.1. Tài sản cần bảo vệ

- **Credentials:** mật khẩu, seed OTP, private key, PIN kích hoạt, recovery codes.
- **Khả năng xác thực:** quyền dùng authenticator đã ràng buộc, thiết bị đang giữ khóa.
- **Phiên:** session ID/cookie, access token, refresh token, quyền truy cập từ SSO.
- **Trạng thái bảo mật tài khoản:** danh sách yếu tố đã đăng ký, trạng thái MFA, kênh recovery, thiết bị tin cậy, mức xác thực gần nhất.
- **Tài nguyên sau đăng nhập:** dữ liệu cá nhân, quyền quản trị, giao dịch, thiết lập bảo mật.
- **Bằng chứng kiểm toán:** thời gian, phương thức xác thực, thay đổi yếu tố, thu hồi phiên và nhật ký quản trị.

### 3.2. Đối tượng và giả định đe dọa

| Đối tượng / khả năng | Điều có thể xảy ra | Không được mặc định |
| --- | --- | --- |
| Người có mật khẩu đã lộ | Thử đăng nhập và tìm cách vượt MFA | Chưa chắc có thiết bị/sinh trắc của người dùng |
| Kẻ lừa đảo thời gian thực | Dụ người dùng cung cấp OTP hoặc chạm xác thực cho luồng khác | Không mặc định có thể vượt WebAuthn kiểm tra RP/origin đúng |
| Mã độc ở thiết bị đầu cuối | Có thể quan sát giao diện, đánh cắp session/token, thao túng yêu cầu | Không phải mọi khóa phần cứng đều bị trích xuất private key |
| Người chiếm kênh recovery | Có thể thay yếu tố, reset tài khoản hoặc cấp thiết bị mới | Không mặc định biết mật khẩu của tài khoản chính |
| Người có quyền nội bộ quá rộng | Có thể lạm dụng chức năng hỗ trợ, phiên đặc quyền, thao tác thay MFA | Không mặc định mọi nhân viên có quyền này |
| Người dùng vô tình | Có thể phê duyệt nhầm push, lưu recovery codes không an toàn | Không coi người dùng là nguồn lỗi duy nhất |

### 3.3. Ranh giới tin cậy cần đánh dấu

1. **Thiết bị người dùng ↔ verifier:** nơi bằng chứng được tạo, chuyển và kiểm tra.
2. **Verifier ↔ dịch vụ RP:** nơi tuyên bố “đã xác thực” được chuyển thành phiên và quyền.
3. **Trình duyệt/ứng dụng ↔ API:** nơi cookie/token được sử dụng lặp lại sau lần xác thực ban đầu.
4. **Help desk/recovery ↔ trạng thái MFA:** nơi một con đường phụ có thể thay đổi yếu tố xác thực.
5. **IdP ↔ các ứng dụng SSO:** nơi mức xác thực phải được truyền và thực thi đúng.
6. **Ứng dụng hiện đại ↔ các giao thức cũ:** nơi yêu cầu MFA có thể không được áp dụng đồng đều.

## 4. Phát lại (*replay*): dùng lại một bằng chứng đã được chấp nhận

**Replay** xảy ra khi một giá trị hoặc thông điệp xác thực đã được sử dụng trước đó lại được chấp nhận **trong một ngữ cảnh không được phép**. Vấn đề không chỉ là mã có thời hạn; verifier còn phải ràng buộc bằng chứng với **đúng lần yêu cầu, tài khoản, phiên và điều kiện sử dụng**.

Ví dụ: mã TOTP có hiệu lực trong một khoảng thời gian ngắn. Nếu verifier chấp nhận **cùng một mã cho cùng authenticator nhiều lần trong thời gian đó**, nó có thể tạo cơ hội phát lại. Một thiết kế chống replay cần bảo đảm mã chỉ được chấp nhận **một lần trong khoảng hiệu lực liên quan**, cùng giới hạn thử sai và kiểm soát đồng thời.

### 4.1. Replay không giống đoán mã

| Tấn công | Đối tượng tấn công có gì? | Điểm bảo vệ |
| --- | --- | --- |
| **Đoán thử** | Chưa biết mã/secret hợp lệ | Giới hạn số lần thử, theo dõi hành vi, khóa/chậm thử có kiểm soát |
| **Replay** | Có một mã/thông điệp từng hợp lệ | Dùng một lần, freshness, challenge/nonce, ràng buộc trạng thái |
| **Relay thời gian thực** | Chuyển tiếp mã/bằng chứng ngay khi người dùng tạo | Xác thực gắn với dịch vụ/ngữ cảnh; chống phishing, xác nhận giao dịch |
| **Đánh cắp phiên** | Có cookie/token đã được cấp sau khi xác thực | Bảo vệ và quản trị session/token, giới hạn quyền và thu hồi |

Một mã **ngắn hạn** làm giảm thời gian có thể bị lạm dụng nhưng không tự loại bỏ replay nếu verifier cho dùng mã đó lặp lại. Ngược lại, mã **chỉ được dùng một lần** vẫn có thể bị **relay ngay trong lần đầu** tới một luồng do attacker điều khiển.

### 4.2. TOTP, HOTP và mã khôi phục

| Phương thức | Cơ sở sinh mã | Quy tắc chống phát lại cần có | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **TOTP** | Seed + thời gian | Không chấp nhận lại mã đã dùng trong cửa sổ hợp lệ; xử lý lệch đồng hồ có kiểm soát | Mã dùng lần hai, bước thời gian lân cận, xử lý đồng thời |
| **HOTP** | Seed + bộ đếm | Duy trì trạng thái bộ đếm, không quay lại chấp nhận counter đã dùng | Đồng bộ bộ đếm và giới hạn tìm kiếm lệch |
| **SMS/voice OTP** | Mã được gửi tới kênh đã đăng ký | Có thời hạn, một lần sử dụng, gắn với đúng yêu cầu/tài khoản | Sử dụng lại, đổi số, chuyển SIM, khôi phục |
| **Email verification code** | Mã gửi qua email | Có thời hạn, một lần, gắn với yêu cầu cụ thể | Kênh email có thực sự độc lập, tài khoản email có bị chiếm? |
| **Recovery code** | Mã dự phòng phát trước | Mỗi mã chỉ dùng một lần, bị vô hiệu ngay khi tiêu thụ | Mã còn hiệu lực, bảo quản, tái cấp và thông báo |

**Một mã trông như “OTP” không tự bảo đảm cơ chế một lần**. Cần kiểm thử xem verifier có ghi nhận trạng thái tiêu thụ một cách **nguyên tử** hay không. Hai yêu cầu gần như đồng thời không được cùng chấp nhận một mã chỉ vì đều kiểm tra trạng thái “chưa dùng” trước khi cập nhật.

### 4.3. Chứng minh sự mới với challenge mật mã

Với giao thức dựa trên khóa công khai như WebAuthn/FIDO2, verifier sinh **challenge mới** và kiểm tra bằng chứng được tạo cho challenge đó. Khi xác minh đúng, assertion cũ không hợp lệ trong một yêu cầu mới.

```mermaid
sequenceDiagram
    participant U as Người dùng / Authenticator
    participant V as Verifier
    V->>U: Challenge mới gắn với lần xác thực
    U->>U: Xác minh yếu tố theo policy, tạo assertion
    U-->>V: Assertion mật mã cho challenge hiện hành
    V->>V: Kiểm tra chữ ký, challenge, RP ID/origin, UP/UV
    V->>V: Đánh dấu yêu cầu đã tiêu thụ
    V-->>U: Chấp nhận, tạo phiên nếu đạt
    Note over V: Assertion cũ không được chấp nhận cho yêu cầu khác
```

Sự chống replay đến từ **tính mới và ràng buộc của challenge, chữ ký và kiểm tra trạng thái**, không phải từ việc người dùng thấy một hộp thoại “Touch your key”.

### 4.4. Hành vi mong muốn của verifier

Một thiết kế phòng vệ cần xác định rõ:

- **Freshness:** mã/challenge còn hiệu lực và thuộc đúng lần yêu cầu.
- **Binding:** mã được kiểm tra với đúng tài khoản, hành động hoặc phiên phù hợp.
- **Single use:** mã/challenge không được tiêu thụ thành công hai lần trong phạm vi bị cấm.
- **Atomicity:** hai yêu cầu cạnh tranh không thể cùng vượt kiểm tra “chưa dùng”.
- **Retry limits:** không cho thử mã với tốc độ hoặc số lần vô hạn.
- **Logging an toàn:** ghi loại lỗi và ngữ cảnh cần thiết, không ghi OTP, private key hoặc recovery code ở dạng rõ.

## 5. Chuyển tiếp thời gian thực (*relay*) khác phát lại sau đó

Một rủi ro lớn của MFA dựa trên OTP là **attacker-in-the-middle / adversary-in-the-middle (AiTM)**. Về mặt khái niệm, người dùng tin rằng đang đăng nhập vào dịch vụ thật qua một trang giả hoặc trung gian không đáng tin; mã mới được tạo có thể bị chuyển tiếp **ngay khi còn hợp lệ**. Verifier nhận mã đúng lần đầu và không nhìn thấy rõ sự khác biệt chỉ từ giá trị OTP.

```text
Người dùng                   Kênh giả mạo                   Dịch vụ thật
   |                             |                              |
   |-- Mật khẩu / OTP mới ------>|-- Chuyển tiếp thời gian thực ->|
   |                             |                              |
   |                             |<-- Kết quả đăng nhập / phiên --|
   |                             |                              |
   |<-- Giao diện có vẻ hợp lệ ---|                              |
```

Sơ đồ thể hiện **mô hình đe dọa**, không phải hướng dẫn triển khai tấn công. Lưu ý đây không phải **replay một OTP đã tiêu thụ**: OTP có thể được sử dụng **đúng một lần**, nhưng tại **đích và ngữ cảnh do đối tượng tấn công chi phối**.

### 5.1. Vì sao TOTP “một lần” vẫn có thể bị phishing?

Vì mã TOTP là giá trị có thể đọc và nhập ở nơi khác; nó không mặc nhiên gắn mật mã với **tên miền hoặc bên yêu cầu**. Hệ thống phải bảo vệ thêm nguồn yêu cầu, dấu hiệu lừa đảo và phiên sau khi xác thực. Không nên đánh đồng thuộc tính **replay resistance** với **phishing resistance**.

### 5.2. WebAuthn/FIDO giảm rủi ro relay như thế nào?

Khi triển khai và xác minh đúng, WebAuthn/FIDO ràng buộc assertion với **Relying Party ID (RP ID)**, **origin** và **challenge**. Một trang ở nguồn gốc khác không thể đơn giản lấy assertion hợp lệ được tạo cho mình rồi dùng như bằng chứng cho dịch vụ thật.

Verifier phải kiểm tra **chữ ký**, **challenge**, **credential binding**, **origin**, **RP ID hash** và các điều kiện như **User Presence (UP)**, **User Verification (UV)** khi chính sách yêu cầu. Chỉ bật giao diện “Passkey” mà bỏ qua các bước xác minh không tạo bảo đảm này.

**Giới hạn:** xác thực chống phishing không làm cho thiết bị hoặc phiên đã cấp trở nên bất khả xâm phạm; mã độc trên endpoint, social engineering ở recovery hoặc đánh cắp token phiên vẫn là những mối đe dọa khác.

## 6. Đánh cắp phiên: vượt qua MFA sau khi người dùng đã xác thực

Sau khi người dùng vượt MFA, website hoặc ứng dụng thường tạo **session** để người dùng không phải nhập lại các yếu tố ở mỗi lần tải trang. Phiên được thể hiện bằng session cookie hoặc token. Đây là **bằng chứng cho một phiên đã được cấp quyền**, khác với OTP hoặc assertion dùng khi xác thực.

Nếu một người không được phép có được token phiên còn hiệu lực, họ có thể cố sử dụng token đó để gửi các yêu cầu như thể phiên thuộc về mình. Một hệ thống chỉ kiểm tra “cookie hợp lệ” mà không có bảo vệ bổ sung sẽ không tự yêu cầu MFA lại cho từng yêu cầu.

```mermaid
flowchart TD
    A["Người dùng đăng nhập hợp lệ"] --> B["Mật khẩu + MFA thành công"]
    B --> C["Verifier cấp session/token"]
    C --> D["Trình duyệt giữ và gửi cookie/token"]
    E["Thiết bị bị xâm nhập / lộ token / lưu trữ không an toàn"] -. "Token rơi vào tay người khác" .-> F["Đối tượng tấn công sử dụng token còn hiệu lực"]
    D --> G["API kiểm tra phiên"]
    F --> G
    G --> H{"Phiên hợp lệ và có quyền?"}
    H -->|Có| I["Truy cập tài nguyên"]
    H -->|Không| J["Từ chối / yêu cầu xác thực lại"]
```

### 6.1. Phân biệt các loại thông tin phiên

| Loại | Vai trò | Lưu ý phòng thủ |
| --- | --- | --- |
| **Session ID / session cookie** | Tham chiếu hoặc thể hiện phiên đăng nhập web | Bảo vệ trong trình duyệt, đặt thuộc tính cookie, tái sinh và thu hồi |
| **Access token** | Cho phép gọi API trong phạm vi quyền và thời gian nhất định | Kiểm tra issuer, audience, expiry, scope và điều kiện xác thực |
| **Refresh token** | Dùng để xin access token mới, thường có vòng đời dài hơn | Lưu trữ an toàn, rotation/reuse detection khi phù hợp, thu hồi |
| **IdP session** | Trạng thái đã đăng nhập tại nhà cung cấp danh tính | Ảnh hưởng khả năng SSO/đăng nhập lại |
| **RP/application session** | Phiên của chính ứng dụng dựa vào IdP | Có thể tồn tại sau khi IdP logout nếu chưa có cơ chế đồng bộ thu hồi |

Một token còn hiệu lực có thể được sử dụng nhiều lần **theo đúng thiết kế của phiên**. Do đó, không phải mọi lần dùng lại cookie đều là lỗi replay. Vấn đề là **người sử dụng token không được phép**, hoặc phiên vẫn được chấp nhận sau khi phải hết hiệu lực/thu hồi.

### 6.2. Nguồn rò rỉ phiên thường gặp

- Mã độc hoặc tiện ích trình duyệt có quyền quá rộng trên thiết bị.
- Session/token bị lưu trong log, URL, báo cáo lỗi hoặc công cụ giám sát không được bảo vệ.
- Thiết lập cookie không phù hợp, khiến giá trị bị lộ qua kênh/nguồn không mong muốn.
- Lỗ hổng ứng dụng như XSS làm tăng nguy cơ lạm dụng phiên (kể cả khi cookie dùng `HttpOnly`, XSS vẫn có thể thực hiện hành động thay người dùng trong cùng origin).
- Máy tính dùng chung, phiên không được đăng xuất, sao lưu hoặc đồng bộ browser profile không an toàn.
- Kênh truyền không được bảo vệ, proxy hoặc thành phần trung gian có quyền đọc dữ liệu nhạy cảm.

**Điểm quan trọng:** Một session bị đánh cắp **không chứng minh MFA đã bị giải mã hoặc vượt qua ở bước xác thực**. Attacker có thể đang lợi dụng quyền truy cập **sau** xác thực.

### 6.3. Session fixation khác session theft

- **Session theft/hijacking:** lấy hoặc sử dụng trái phép một session đã được cấp.
- **Session fixation:** làm nạn nhân sử dụng một session identifier mà attacker đã biết hoặc kiểm soát; nếu identifier không được thay đúng lúc sau xác thực, attacker có thể lợi dụng trạng thái vừa được nâng quyền.

Biện pháp quan trọng là **tạo lại định danh phiên khi đăng nhập thành công hoặc khi tăng mức xác thực/đặc quyền**, đồng thời vô hiệu hóa hoặc tách biệt định danh cũ theo thiết kế. Không chỉ đặt thời hạn cho cookie rồi coi như đã giải quyết session fixation.

## 7. Bảo vệ vòng đời phiên sau MFA

Các kiểm soát cần được áp dụng **đồng thời**, vì không có một thuộc tính cookie nào bảo vệ khỏi mọi loại chiếm phiên.

### 7.1. Lớp bảo vệ cookie và kênh truyền

| Kiểm soát | Mục đích | Giới hạn |
| --- | --- | --- |
| **HTTPS/TLS** | Giảm nguy cơ lộ token trên đường truyền | Không ngăn mã độc trên thiết bị đã mở khóa |
| Cookie `Secure` | Chỉ gửi cookie qua kết nối an toàn theo ngữ nghĩa trình duyệt | Không thay thế TLS đúng và HSTS |
| Cookie `HttpOnly` | Giảm khả năng JavaScript đọc giá trị cookie trực tiếp | Không ngăn XSS gửi hành động dưới phiên nạn nhân |
| Cookie `SameSite` phù hợp | Giảm một số tình huống gửi cookie cross-site | Không thay thế chống CSRF và kiểm tra origin |
| Giới hạn `Domain`/`Path` | Giảm phạm vi cookie được gửi | Không tự ngăn token dùng lại khi đã bị lộ |
| HSTS và cấu hình TLS đúng | Giảm nguy cơ downgrade và truy cập sai kênh | Cần cấu hình và kiểm tra tương thích |

Không đưa session ID, access token hoặc refresh token vào URL nếu có phương án an toàn hơn: URL có thể lọt vào history, log, analytics, referrer và các hệ thống quan sát khác.

### 7.2. Vòng đời và quyền hạn

- **Idle timeout:** tự hết hiệu lực sau thời gian không hoạt động phù hợp với mức rủi ro.
- **Absolute lifetime:** phiên không sống vô hạn dù người dùng còn hoạt động.
- **Reauthentication/step-up:** yêu cầu xác thực gần đây và đủ mạnh trước thao tác nhạy cảm như đổi yếu tố MFA, rút tiền, thay thông tin recovery hoặc cấp quyền quản trị.
- **Session rotation:** tạo lại định danh ở mốc xác thực/nâng quyền để giảm session fixation.
- **Revocation:** cho người dùng và quản trị viên thu hồi phiên/thiết bị bị nghi xâm nhập.
- **Refresh token controls:** rotation, phát hiện sử dụng lại và thu hồi chuỗi token khi phù hợp.
- **Authorization mỗi yêu cầu:** không dựa vào việc “đã qua MFA” để bỏ kiểm tra quyền tài nguyên.

**Step-up không phải chỉ hiện thêm cửa sổ hỏi mật khẩu:** phải dùng bằng chứng phù hợp với mức bảo đảm cần thiết, gắn xác thực lại với **chính người dùng, phiên và hành động**, và cập nhật trạng thái bảo đảm an toàn.

### 7.3. Ràng buộc token với bên sử dụng

Phần lớn session cookies và nhiều OAuth access tokens là **bearer credentials**: ai giữ token có thể cố sử dụng nó. Một số kiến trúc có thể triển khai **sender-constrained tokens**, như mTLS hoặc Demonstration of Proof-of-Possession (DPoP), để giảm khả năng sử dụng token ngoài bên giữ khóa tương ứng.

Đây là các giải pháp **theo giao thức và môi trường phù hợp**, không phải một tùy chọn bật chung cho mọi cookie trình duyệt. DPoP cũng không giải quyết việc endpoint đã bị điều khiển trực tiếp; người tấn công có thể dùng quyền đã hiện hữu trong thiết bị. Không thay thế quản trị phiên, giám sát và biện pháp bảo vệ endpoint.

### 7.4. Tránh ràng buộc phiên quá cứng vào IP hoặc User-Agent

IP, mạng di động, VPN và User-Agent có thể thay đổi hợp lệ. Dùng chúng làm **tín hiệu bất thường** có thể hữu ích, nhưng khóa cứng mọi phiên theo IP dễ khiến người dùng bị đăng xuất liên tục; đồng thời attacker có thể ở gần cùng mạng hoặc giả lập dấu hiệu trình duyệt. Chính sách cần cân bằng rủi ro, quyền riêng tư và khả năng sử dụng.

## 8. Các đường vòng MFA: vấn đề nằm ngoài trang đăng nhập chính

Một hệ thống có thể yêu cầu MFA ở giao diện chính nhưng lại cấp cùng quyền qua một **đường phụ có bảo đảm thấp hơn**. Khi lập mô hình, cần hỏi: *Ngoài nút Đăng nhập, còn cách nào tạo phiên, thay authenticator, lấy token hoặc nâng quyền?*

### 8.1. Khôi phục tài khoản và reset mật khẩu

Nếu một người có quyền kiểm soát email hoặc số điện thoại recovery có thể **đặt lại mật khẩu và tắt MFA**, attacker không cần vượt MFA hiện có. Đây là **đường vòng qua quy trình phục hồi**, không phải replay OTP.

Biện pháp:

1. Yêu cầu bằng chứng phù hợp với mức rủi ro khi **thay hoặc loại bỏ** yếu tố.
2. Hạn chế việc chỉ dựa vào một kênh có thể đã bị chiếm.
3. Gửi thông báo độc lập khi có yêu cầu và khi hoàn tất thay đổi.
4. Áp dụng thời gian chờ hoặc kiểm tra bổ sung với hành động nhạy cảm khi phù hợp.
5. Cho phép chủ tài khoản báo sự kiện đáng ngờ và thu hồi thay đổi/phiên theo quy trình đã thẩm định.

**Không nên xây recovery khó đến mức người dùng buộc tìm cách bỏ MFA**, nhưng cũng không để recovery trở thành “đăng nhập bằng mật khẩu một bước” được đổi tên.

### 8.2. Recovery codes và thiết bị dự phòng

Recovery codes là phương án dự phòng cần thiết cho nhiều hệ thống, nhưng phải được bảo vệ như credential có giá trị cao:

- Sinh ngẫu nhiên đủ mạnh; mỗi mã **chỉ sử dụng một lần**.
- Lưu trữ ở dạng phù hợp để không thể đọc tùy tiện từ phía server; giới hạn quyền truy cập.
- Hạn chế đoán thử và ghi nhận việc dùng mã.
- Thông báo sau khi sử dụng; hỗ trợ tạo bộ mã mới và vô hiệu bộ cũ.
- Khuyên người dùng cất giữ **tách biệt** với mật khẩu và thiết bị chính.

Một recovery code tĩnh có thể được dùng để vượt bước MFA thông thường, nên phải xem đây là một **quy trình thay thế có rủi ro riêng**, không gọi mã đó là “yếu tố sở hữu” chỉ vì được in trên giấy.

### 8.3. Đăng ký, thay thế và xóa authenticator

Đường vòng phổ biến là **thêm authenticator mới** khi chỉ có mật khẩu hoặc một phiên cũ. Khi authenticator mới được thêm thành công, attacker có thể không còn cần thiết bị MFA trước đó.

Cần xác định ai được:

- Đăng ký yếu tố đầu tiên và yêu cầu assurance của lần đăng ký.
- Thêm khóa bảo mật, ứng dụng OTP hoặc số điện thoại mới.
- Đặt lại PIN/biometrics của thiết bị theo quy trình hỗ trợ.
- Xóa yếu tố cũ hoặc tắt MFA.
- Xuất hoặc đồng bộ secrets/keys, nếu công nghệ cho phép.
- Truy cập danh sách các phiên và thiết bị đã đăng nhập.

Quy trình này cần **reauthentication/step-up** và kiểm soát rủi ro theo chính sách, không chỉ kiểm tra “đang có cookie hợp lệ”.

### 8.4. “Nhớ thiết bị” và ngoại lệ MFA

Tính năng “Remember this device” thường dùng cookie/trạng thái thiết bị để **giảm tần suất hỏi MFA**. Nó có thể hữu ích cho trải nghiệm sử dụng, nhưng cần kiểm tra:

- Cách ràng buộc thiết bị hoặc phiên; cookie có bị sao chép sang thiết bị khác dễ dàng không?
- Thời hạn, khả năng thu hồi và giới hạn số thiết bị tin cậy.
- Có bắt lại MFA khi đổi mật khẩu, đổi yếu tố, tăng quyền hoặc có rủi ro mới không?
- Các thao tác nhạy cảm có bỏ qua step-up chỉ vì thiết bị được đánh dấu tin cậy không?
- Cookie tin cậy có được tạo chỉ **sau** một lần MFA thực sự và kiểm tra đúng chính sách không?

**Cookie “nhớ thiết bị” không tự là một yếu tố sở hữu đạt chuẩn.** Nếu tính năng làm người dùng đăng nhập mãi không cần yếu tố bổ sung, cần thẩm định chính sách phiên và mức bảo đảm thực tế của các lần truy cập đó.

### 8.5. Help desk, quản trị viên và ngoại lệ khẩn cấp

Nhân viên hỗ trợ có thể được cấp chức năng reset yếu tố; đây là bề mặt bị nhắm tới bằng **social engineering**. Cần tách quyền, xác minh người yêu cầu qua phương thức được phê duyệt, ghi log thay đổi và phê duyệt bổ sung cho tài khoản nhạy cảm.

Tài khoản khẩn cấp (*break-glass*) có thể cần cơ chế riêng để duy trì khả năng vận hành khi IdP bị sự cố, nhưng phải cực kỳ hạn chế, được bảo vệ, giám sát, kiểm thử và rà soát sau sử dụng. **Không sử dụng ngoại lệ khẩn cấp làm đường đăng nhập hằng ngày.**

## 9. SSO, API và các luồng cũ: chính sách phải theo người dùng và quyền

### 9.1. Single Sign-On (SSO)

Trong SSO, người dùng có thể vượt MFA tại IdP rồi đăng nhập nhiều ứng dụng RP mà không thấy lại màn hình xác thực. Điều này **không nhất thiết là bỏ qua MFA** nếu các RP nhận và thực thi một xác nhận phù hợp về phương thức, mức bảo đảm và thời gian xác thực.

Rủi ro xuất hiện khi:

- RP chỉ kiểm tra “IdP đã đăng nhập” mà không xét **mức xác thực thực tế**.
- Ứng dụng yêu cầu thao tác đặc quyền nhưng chấp nhận xác thực từ nhiều giờ trước.
- Đường đăng nhập cục bộ của RP còn hoạt động và có chính sách yếu hơn SSO.
- Phiên IdP bị thu hồi nhưng phiên RP vẫn hoạt động quá lâu.
- Luồng SSO tạo token với audience/scope quá rộng hoặc kiểm tra token không đầy đủ.

Đối với OpenID Connect (OIDC), các claim như `auth_time`, `amr` và `acr` có thể giúp biểu đạt thời điểm, phương thức hoặc ngữ cảnh bảo đảm; **giá trị và ý nghĩa phải được thỏa thuận trong hệ thống IdP/RP**. Không suy diễn từ một chuỗi `amr` bất kỳ rằng phiên đã đạt AAL2.

### 9.2. API, CLI, ứng dụng di động và giao thức legacy

Một doanh nghiệp có thể bảo vệ tốt trang web nhưng còn:

- API cấp access token chỉ dựa vào mật khẩu.
- Đường đăng nhập trên ứng dụng cũ không yêu cầu cùng policy.
- Giao thức legacy không hỗ trợ MFA hoặc không chuyển tải trạng thái xác thực phù hợp.
- Khóa API/service accounts có quyền như người dùng quản trị mà không có quản trị vòng đời tương đương.
- Một endpoint “đăng nhập nhanh” hoặc luồng đối tác được miễn kiểm tra MFA mà không có đánh giá rủi ro.

**Không áp MFA của con người theo cách cơ học cho tài khoản máy-máy.** Service accounts thường cần workload identities, khóa/tokens được bảo vệ và giới hạn quyền; yêu cầu quan trọng là **không có đường nào cấp quyền tương đương với tài khoản người dùng qua mức kiểm soát thấp hơn**.

### 9.3. Đừng chỉ dựa vào kiểm tra ở giao diện

Ẩn nút “Tiếp tục” cho tới khi MFA hoàn thành là kiểm soát giao diện, **không phải bằng chứng rằng backend từ chối quyền truy cập khi MFA chưa đạt**. API, phiên, token và các thao tác thay đổi dữ liệu phải thực thi chính sách **ở phía tin cậy**.

Một dịch vụ cần định nghĩa rõ:

```text
Người dùng/tài khoản đã được xác thực ở mức nào?
    |
    +--> Phương thức được xác minh là gì?
    +--> Thời điểm xác thực gần nhất?
    +--> Session/token nào đang dùng?
    +--> Quyền thao tác hiện tại?
    +--> Hành động này có cần step-up?
    +--> Có ngoại lệ/recovery nào làm thay đổi assurance?
```

Không nên chỉ lưu một cờ Boolean kiểu “`mfa_enabled = true`” rồi dùng nó thay cho bằng chứng **MFA thực sự đã hoàn thành cho phiên hiện tại**.

## 10. Cây tấn công ở mức khái niệm

Một mô hình đe dọa có thể bắt đầu từ **mục tiêu của đối tượng tấn công: lấy được quyền truy cập của tài khoản được bảo vệ bằng MFA**.

```mermaid
flowchart TD
    A["Mục tiêu: sử dụng trái phép tài khoản có MFA"] --> B["Lạm dụng bằng chứng xác thực"]
    A --> C["Lạm dụng phiên đã tạo"]
    A --> D["Tìm đường cấp quyền khác"]
    B --> B1["Replay OTP/challenge nếu verifier không bảo vệ"]
    B --> B2["Relay thời gian thực hoặc push fatigue"]
    C --> C1["Lấy session cookie hoặc token"]
    C --> C2["Session fixation / phiên quá lâu"]
    D --> D1["Recovery / reset / thay yếu tố"]
    D --> D2["Remembered device / ngoại lệ"]
    D --> D3["SSO, API, login cũ, help desk"]
    B1 --> E["Tác động: truy cập và thay đổi trái phép"]
    B2 --> E
    C1 --> E
    C2 --> E
    D1 --> E
    D2 --> E
    D3 --> E
```

Cây này phục vụ **phòng vệ và kiểm thử**, không phải danh mục các bước khai thác. Nó giúp tránh thiên lệch vào một câu hỏi quá hẹp như “OTP có đủ dài không?” trong khi phiên và recovery mới là đường rủi ro đáng kể.

### 10.1. Ma trận tấn công – kiểm soát

| Kịch bản | Tài sản/ranh giới | Kiểm soát chính | Bằng chứng cần có |
| --- | --- | --- | --- |
| Mã TOTP được chấp nhận hai lần | OTP verifier | Single-use, atomic state update, TTL, retry limits | Kết quả thử mã đã tiêu thụ và yêu cầu cạnh tranh |
| OTP bị relay thời gian thực | Người dùng ↔ verifier | Phishing-resistant authenticator; cảnh báo ngữ cảnh; chống lừa đảo | Giao thức có ràng buộc RP/origin/challenge |
| Push bị phê duyệt nhầm | Thiết bị ↔ IdP | Number matching, context, rate limit, giảm prompt fatigue | Nhật ký yêu cầu/phê duyệt và phản hồi người dùng |
| Cookie phiên bị lộ | Trình duyệt ↔ RP | Cookie protection, session rotation/expiry/revocation | Thuộc tính cookie, xử lý sự kiện đăng xuất |
| Refresh token bị sao chép | Client ↔ token endpoint | Rotation/reuse detection, scope, sender constraint nếu phù hợp | Hành vi khi token cũ được dùng lại |
| Session fixation | Trước ↔ sau xác thực | Tái sinh session ID ở mốc xác thực/nâng quyền | Session cũ không nhận quyền vừa cấp |
| Reset yếu tố chỉ bằng email | Recovery ↔ enrollment | Đảm bảo recovery phù hợp, cảnh báo, phê duyệt | Sơ đồ recovery và kiểm thử quyền |
| “Nhớ thiết bị” dùng lâu không kiểm soát | Trust cookie ↔ login | TTL, thu hồi, step-up, binding | Policy và hành vi khi điều kiện thay đổi |
| Legacy/API bỏ MFA | Luồng phụ ↔ verifier/RP | Áp chính sách theo quyền, vô hiệu đường yếu | Danh mục endpoints/luồng và test phủ |
| SSO không truyền mức assurance | IdP ↔ RP | Xác thực claim, auth_time/acr/amr được hiểu nhất quán | Token validation, chính sách step-up tại RP |

## 11. Ba tình huống xuyên suốt: tìm nơi hệ thống thật sự thất bại

### Tình huống A — Mã OTP chỉ dùng một lần nhưng phiên vẫn bị chiếm

Một nhân viên truy cập trang đăng nhập giả, rồi nhập password và mã TOTP vừa tạo. Hệ thống thật xác thực được mã chỉ một lần; tuy nhiên một luồng trung gian không đáng tin có thể chi phối quá trình đăng nhập và tìm cách lấy **quyền truy cập phiên** được cấp sau đó.

**Nhận định sai:** “OTP chỉ dùng một lần nên không thể chiếm tài khoản.”

**Phân tích đúng:** cơ chế single-use có thể hoạt động tốt đối với **replay cũ** nhưng không loại bỏ **relay thời gian thực** và **session theft**. Cần bổ sung phishing-resistant MFA, bảo vệ session và phát hiện truy cập bất thường.

### Tình huống B — Khóa bảo mật tốt nhưng recovery yếu

Một tài khoản quản trị đăng nhập bằng khóa mật mã yêu cầu PIN cục bộ. Tuy nhiên quy trình hỗ trợ cho phép xóa khóa bảo mật khi người gọi đọc được vài thông tin cá nhân và kiểm soát email khôi phục.

**Nhận định sai:** “Dùng khóa bảo mật nên account takeover không thể xảy ra.”

**Phân tích đúng:** **đường thay yếu tố** có mức bảo vệ yếu hơn đường xác thực chính. Cần kiểm soát help desk, xác minh danh tính và quyền ở mức thích hợp, audit và notification, không chỉ nâng cấp authenticator.

### Tình huống C — SSO có MFA, ứng dụng vẫn cho quyền bằng phiên cũ

Người dùng đã qua MFA tại IdP; ứng dụng tạo phiên riêng. Sau khi quản trị viên thu hồi phiên IdP vì nghi ngờ mất thiết bị, phiên ứng dụng vẫn còn hợp lệ và có thể thực hiện thao tác nhạy cảm.

**Nhận định sai:** “Đã logout khỏi IdP thì mọi ứng dụng tự hết phiên ngay.”

**Phân tích đúng:** **IdP session** và **RP session** có vòng đời khác nhau. Cần cơ chế logout/revocation, session lifetime và step-up tại RP phù hợp. Thu hồi tại một hệ thống không tự đảm bảo mọi session và token liên quan đã bị hủy.

## 12. Thiết kế phòng vệ nhiều lớp, theo đúng điểm rủi ro

### Lớp 1 — Authenticator và bằng chứng

Ưu tiên authenticator **chống phishing** khi phù hợp, đặc biệt với tài khoản nhạy cảm; yêu cầu yếu tố độc lập; bảo vệ seed/private key; dùng challenge/nonce tươi và kiểm tra đúng ngữ cảnh. Đối với OTP, giới hạn thử, hết hạn và **một lần chấp nhận**.

### Lớp 2 — Verifier và quyết định cấp phiên

Ràng buộc yêu cầu với account/session/challenge, kiểm tra yếu tố thật sự đã hoàn thành, không tin thông số tự khai từ client. Tái sinh session identifier sau khi xác thực/nâng quyền. Không cấp session có mức quyền cao chỉ vì “đã đăng ký MFA”.

### Lớp 3 — Session, token và API

Bảo vệ cookie/TLS; kiểm soát thời hạn, quyền, thu hồi và step-up; xem xét sender-constrained tokens trong hệ thống phù hợp. Giữ **authorization** ở từng yêu cầu và không đưa tokens vào log/URL.

### Lớp 4 — Recovery và quản trị vòng đời

Bảo vệ enrolment, thay/xóa authenticator, recovery codes, trusted-device exceptions và quy trình hỗ trợ. Thông báo sự kiện nhạy cảm và cho phép phản hồi/thu hồi kịp thời.

### Lớp 5 — Giám sát và ứng phó

Theo dõi OTP replay attempts, đăng nhập lạ, đăng ký yếu tố mới, thay thiết bị, nhiều yêu cầu push, phiên từ môi trường bất thường và sử dụng tài khoản khẩn cấp. Có playbook ứng phó để **thu hồi phiên/tokens, vô hiệu yếu tố nghi ngờ, yêu cầu xác thực lại và điều tra**.

| Kiểm soát | Replay OTP | Relay/phishing | Stolen session | Recovery bypass |
| --- | --- | --- | --- | --- |
| OTP single-use + TTL | **Chính** | Hạn chế phần nào, không đủ | Không trực tiếp | Không |
| WebAuthn/FIDO phishing-resistant | Tăng chống replay | **Chính** khi triển khai đúng | Không tự bảo vệ phiên đã cấp | Không tự bảo vệ recovery |
| Session rotation/revocation | Không trực tiếp | Giảm hậu quả một số trường hợp | **Chính** | Hữu ích sau sự cố |
| Protected recovery/enrollment | Không trực tiếp | Giảm đường thay thế | Giảm hậu quả nếu thu hồi đồng bộ | **Chính** |
| Step-up trước thao tác nhạy cảm | Không thay OTP single-use | Giảm blast radius | **Giới hạn tác động** nếu được thực thi đúng | Hữu ích trong thay yếu tố |
| Audit, detection, response | Phát hiện | Phát hiện | Phát hiện và ứng phó | Phát hiện và ứng phó |

**Không có “một giải pháp MFA mạnh” thay thế toàn bộ các cột này.** Chọn biện pháp theo mô hình rủi ro và mức assurance mục tiêu.

## 13. Đánh giá rủi ro và ưu tiên sửa chữa

Không phải mọi điểm yếu có mức ảnh hưởng giống nhau. Có thể dùng ma trận định tính trước khi lựa chọn công việc:

| Mức | Khả năng xảy ra | Tác động | Ví dụ |
| --- | --- | --- | --- |
| **Cao** | Có đường dễ tiếp cận, thiếu xác minh/bảo vệ trọng yếu | Chiếm tài khoản đặc quyền hoặc dữ liệu nhạy cảm | API cấp phiên admin không yêu cầu chính sách MFA; recovery có thể tắt MFA chỉ bằng email |
| **Trung bình** | Cần điều kiện bổ sung hoặc lỗi không phổ biến | Truy cập hạn chế hoặc gây gián đoạn | Cookie “nhớ thiết bị” quá lâu nhưng chỉ cấp quyền thông thường |
| **Thấp hơn** | Khó khai thác trong kiến trúc hiện tại và tác động hạn chế | Ảnh hưởng nhỏ, có kiểm soát bổ sung | Một UX không rõ nhưng verifier vẫn thực thi đúng policy |

Đây là **ví dụ khởi đầu**, không phải thang điểm chính thức. Mỗi tổ chức phải xác định tài sản, loại người dùng, quyền hạn, mạng, kênh tấn công, tần suất và khả năng phát hiện riêng.

### Thứ tự ưu tiên thường hợp lý

1. **Đóng các đường bỏ qua chính sách** cấp cùng quyền chỉ bằng yếu tố yếu hơn.
2. **Khắc phục việc verifier chấp nhận replay** của bằng chứng hoặc bỏ qua challenge/trạng thái MFA.
3. **Bảo vệ và thu hồi phiên/tokens** vốn tồn tại lâu hoặc có quyền rộng.
4. **Tăng tính chống phishing** khi mối đe dọa relay/AiTM đáng kể.
5. **Củng cố enrollment/recovery**, logging, điều tra và trải nghiệm người dùng.

Nếu một đường bỏ qua cho phép cấp quyền quản trị ngay, việc cải thiện độ dài OTP của luồng chính không giải quyết đúng nguyên nhân rủi ro.

## 14. Ma trận kiểm thử an toàn trong môi trường được phép

Các ca dưới đây là **kiểm tra xác nhận biện pháp phòng vệ**, không hướng dẫn khai thác hệ thống thật. Chỉ thực hiện trên tài khoản test/tenant staging có sự cho phép, dữ liệu giả, và có phương án dọn phiên/thiết bị test.

| Mã | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **R1** | Gửi lại một OTP đã được sử dụng thành công cho **cùng** authenticator | **Từ chối** theo cơ chế single-use |
| **R2** | Hai yêu cầu thử tiêu thụ cùng một mã gần đồng thời trong lab | Không thể cùng thành công; trạng thái tiêu thụ được kiểm soát nguyên tử |
| **R3** | OTP hết hạn hoặc ngoài sai số đồng hồ được chấp nhận | Từ chối, không lộ chi tiết đủ để hỗ trợ đoán mã |
| **R4** | Gửi lại WebAuthn assertion của một challenge đã hết hiệu lực | Từ chối; không tạo phiên mới |
| **R5** | Assertion không đúng RP ID/origin hoặc chữ ký | Từ chối bất kể giao diện cho thấy “đã chạm” |
| **R6** | Authenticator thiếu UV khi dịch vụ yêu cầu UV | Từ chối trước khi tạo phiên |
| **S1** | Đăng nhập thành công bằng MFA sau một phiên chưa xác thực | Session identifier được thay/đảm bảo chống fixation phù hợp |
| **S2** | Đăng xuất hoặc thu hồi session test | Cookie/token phiên bị từ chối sau khi thu hồi theo thiết kế |
| **S3** | Thay password/yếu tố MFA trong môi trường test | Chính sách thu hồi/reauthentication của các phiên liên quan được áp dụng |
| **S4** | Phiên hết hạn không hoạt động hoặc hết hạn tuyệt đối | Không thể dùng tiếp mà không xác thực lại khi cần |
| **S5** | Thao tác đặc quyền khi xác thực trước đó đã quá cũ | Yêu cầu step-up phù hợp; không chỉ dựa vào cookie còn hạn |
| **B1** | Dùng recovery code test đã tiêu thụ | Mã cũ bị từ chối; việc dùng mã được ghi nhận |
| **B2** | Thêm/xóa authenticator từ một phiên assurance thấp | Từ chối hoặc yêu cầu xác thực lại/phê duyệt phù hợp |
| **B3** | Dùng “nhớ thiết bị” sau đổi yếu tố hoặc thu hồi trust | Trust cũ không tiếp tục bỏ qua MFA ngoài chính sách |
| **B4** | Đăng nhập qua API/ứng dụng phụ hoặc giao thức legacy | Không cấp quyền tương đương theo policy yếu hơn |
| **B5** | RP nhận phiên SSO nhưng thiếu mức bảo đảm bắt buộc | Yêu cầu step-up hoặc từ chối truy cập nhạy cảm |
| **B6** | Quy trình help desk và recovery test | Có phân quyền, xác minh, audit và notification đúng mức |

**Không thể kết luận R1 PASS chỉ vì OTP “khác nhau theo thời gian”**; phải kiểm tra hành vi verifier sau khi mã đã tiêu thụ. Tương tự, S2 cần kiểm tra **server-side validity** chứ không chỉ xem browser đã xóa cookie.

### 14.1. Các bằng chứng kiểm thử nên lưu

- Loại phương thức xác thực, trạng thái verifier và phiên bản/policy.
- Mã ca kiểm thử, kết quả PASS/FAIL và thời điểm.
- Định danh tài khoản test dạng đã giới hạn, không cần tiết lộ danh tính người thật.
- Trạng thái challenge/OTP “đã dùng”, “hết hạn” hoặc “bị từ chối” dưới dạng an toàn.
- Kết quả kiểm tra phiên/tokens đã thu hồi và yêu cầu step-up.
- Nhật ký việc thêm/xóa authenticator, recovery và ngoại lệ.

**Không** ghi OTP còn hiệu lực, recovery code, cookie phiên, refresh token, private key hoặc seed TOTP ở dạng rõ vào báo cáo.

## 15. Dấu hiệu phát hiện và quy trình ứng phó

### 15.1. Tín hiệu cần quan sát

| Tín hiệu | Có thể gợi ý | Hành động điều tra |
| --- | --- | --- |
| OTP đã dùng tiếp tục được thử | Replay hoặc retry bất thường | Đối chiếu account, thời gian, số lần thử và từ chối |
| Nhiều push prompts trong thời gian ngắn | MFA fatigue hoặc lỗi client | Thông báo người dùng, giới hạn yêu cầu, xác nhận nguồn |
| Login thành công rồi xuất hiện phiên từ môi trường rất khác | Chiếm phiên hoặc thay đổi hợp lệ của thiết bị/mạng | Đánh giá risk signals, quyền và hoạt động thực tế |
| Thêm authenticator mới ngay sau reset password | Có thể là recovery abuse | Xác minh chủ tài khoản qua kênh tin cậy, audit |
| Đổi recovery email/số điện thoại và tắt MFA liên tiếp | Nguy cơ chiếm tài khoản | Xem lại luồng khôi phục, giới hạn quyền và thu hồi |
| Nhiều refresh-token reuse events | Có thể token bị sao chép hoặc client lỗi | Kiểm tra token family, thu hồi theo chính sách |
| Tài khoản đặc quyền dùng luồng legacy | Policy bypass hoặc cấu hình thiếu | Kiểm tra chính sách bảo vệ, tắt/giới hạn luồng yếu |

Một tín hiệu **không đủ kết luận có tấn công**. Mạng di động thay IP, người dùng đổi thiết bị hoặc lỗi client có thể tạo dấu hiệu tương tự. Hệ thống phải cân bằng phát hiện với cảnh báo giả và quyền riêng tư.

### 15.2. Khi nghi bị chiếm phiên hoặc bypass MFA

1. **Xác nhận và khoanh vùng:** tài khoản, thiết bị, thời điểm, loại phiên/token và hành động có rủi ro.
2. **Ngăn truy cập tiếp:** thu hồi session/refresh tokens liên quan; vô hiệu authenticator bị nghi hoặc yêu cầu đăng ký lại khi cần.
3. **Bảo vệ kênh recovery:** chặn việc tự thêm yếu tố mới hoặc đổi email/số điện thoại trong lúc điều tra.
4. **Khôi phục quyền kiểm soát:** xác thực chủ tài khoản qua kênh/phương thức đáng tin, thay đổi secrets liên quan và cấp lại authenticator.
5. **Điều tra hậu quả:** kiểm tra tài nguyên, giao dịch và quyền đã bị dùng; MFA không tự hoàn tác thay đổi đã thực hiện.
6. **Khắc phục nguyên nhân:** sửa verifier replay, session lifecycle, chính sách SSO, luồng legacy hoặc recovery bị yếu.
7. **Ghi nhận và theo dõi:** kết quả, mức ảnh hưởng, biện pháp phục hồi, phát hiện tái diễn và các yêu cầu thông báo theo chính sách.

Đừng mặc định đổi mật khẩu là đủ: **session còn hiệu lực** hoặc **refresh token còn dùng được** có thể tiếp tục cấp truy cập nếu hệ thống không thu hồi đúng.

## 16. Bài tập tình huống

### Bài tập 1 — Nhận diện replay hay relay

Hệ thống TOTP từ chối mã cũ ở lần dùng thứ hai, nhưng người dùng vẫn có thể bị lừa nhập mã mới vào một trang giả và mất phiên. Phân biệt thuộc tính đã được bảo vệ và mối đe dọa còn lại; đề xuất một loại authenticator giảm nguy cơ chuyển tiếp thời gian thực.

### Bài tập 2 — Hai yêu cầu cùng một mã

Một verifier cho phép hai yêu cầu gần như đồng thời sử dụng cùng một recovery code test thành công. Hãy chỉ ra lỗi về **trạng thái tiêu thụ nguyên tử** và kết quả đúng của test R2/B1.

### Bài tập 3 — Phiên bị lộ sau MFA

Người dùng dùng khóa bảo mật và PIN để đăng nhập, sau đó mất cookie phiên qua một sự cố endpoint. Hãy giải thích vì sao attacker có thể không cần đánh bại FIDO để truy cập; đề xuất kiểm soát phiên và hành động ứng phó.

### Bài tập 4 — Session fixation

Ứng dụng không thay session identifier sau khi người dùng vượt qua MFA. Vì sao thiết kế này có rủi ro? Cần đổi định danh và xử lý session cũ ở thời điểm nào?

### Bài tập 5 — Recovery là đường vòng

Trang chính yêu cầu WebAuthn với UV, nhưng help desk có thể tắt yếu tố chỉ bằng thông tin dễ tra cứu. Vẽ ranh giới tin cậy bị vượt qua và nêu ít nhất bốn kiểm soát giảm rủi ro.

### Bài tập 6 — Remembered device

Một cookie “tin cậy” không hết hạn và vẫn còn hiệu lực sau khi người dùng đổi mật khẩu, xóa authenticator hoặc báo mất thiết bị. Hãy đánh giá rủi ro và đề xuất thời hạn, thu hồi, step-up và giám sát.

### Bài tập 7 — SSO và mức bảo đảm

Ứng dụng nhạy cảm nhận đăng nhập SSO từ IdP nhưng không kiểm tra thời điểm xác thực hoặc phương thức MFA. Hãy mô tả khi nào phải yêu cầu step-up, và vì sao chỉ nhìn thấy “SSO success” là chưa đủ.

### Bài tập 8 — Tìm đường bỏ qua chính sách

Một tổ chức có website, ứng dụng di động, API quản trị, help desk, service accounts và tài khoản khẩn cấp. Hãy lập một bảng kiểm tra **tất cả đường có thể cấp quyền người dùng**, nêu đường nào cần MFA, đường nào cần cơ chế workload identity riêng, và loại bằng chứng kiểm thử cần lưu.

### Bài tập 9 — Sắp xếp ưu tiên

Bạn có ba phát hiện: (A) trang chính dùng TOTP chưa chống phishing; (B) API quản trị có thể cấp phiên chỉ bằng password; (C) cookie session có thời hạn hơi dài nhưng cho phép thu hồi. Giải thích thứ tự xử lý trong bối cảnh ứng dụng quản trị có dữ liệu nhạy cảm và những giả định cần xác nhận trước khi quyết định.

### Câu hỏi tự đánh giá

1. Replay khác relay thời gian thực ở điểm nào?
2. Vì sao mã TOTP hết hạn nhanh vẫn có thể bị dùng lại nếu verifier không theo dõi trạng thái tiêu thụ?
3. Chữ ký WebAuthn gắn challenge và RP ID giúp chống rủi ro nào?
4. Vì sao OTP single-use không tự bảo vệ cookie phiên sau đăng nhập?
5. Session fixation khác với đánh cắp cookie đã cấp thế nào?
6. `Secure`, `HttpOnly` và `SameSite` bảo vệ cookie khác nhau ở đâu?
7. Vì sao “mfa_enabled=true” không chứng minh phiên hiện tại đã vượt MFA?
8. Nếu IdP đã thu hồi phiên, vì sao một ứng dụng RP vẫn có thể còn session?
9. Tại sao recovery codes cần được tiêu thụ một lần và giám sát?
10. Một hệ thống dùng khóa chống phishing ở login có thể vẫn bị chiếm qua con đường nào?
11. Khi nào cần step-up, và vì sao không chỉ dựa vào thời hạn session?
12. Vì sao kiểm thử backend và các luồng phụ quan trọng hơn chỉ nhìn giao diện MFA?

## 17. Gợi ý đáp án và tiêu chí tự kiểm tra

**Bài 1:** TOTP dùng một lần đã chống **replay một mã bị dùng lại**; nó chưa ngăn **relay mã mới ngay khi còn hiệu lực**. Xác thực mật mã gắn RP/origin/challenge như WebAuthn/FIDO có thể giảm nguy cơ AiTM phishing khi xác minh đúng.

**Bài 2:** Hai yêu cầu cùng chấp nhận một recovery code nghĩa là việc kiểm tra “chưa dùng” và cập nhật “đã dùng” không được kiểm soát nguyên tử. Trạng thái đúng là tối đa **một lần thành công**, những lần sau bị từ chối.

**Bài 3:** Sau MFA, session token có thể trở thành bearer credential; việc dùng token còn hiệu lực là một giai đoạn khác. Cần bảo vệ endpoint/cookie, giới hạn phiên, thu hồi tokens, xem xét step-up và điều tra hoạt động tài khoản.

**Bài 4:** Phiên chưa xác thực và phiên đã xác thực không nên chia sẻ identifier có thể bị cố định trước. Tái sinh session identifier sau đăng nhập và khi nâng quyền; định danh cũ phải không được kế thừa quyền mới.

**Bài 5:** Đường help desk có thể thay thế authenticator mà không đáp ứng assurance tương xứng. Cần kiểm soát xác minh yêu cầu, RBAC, phê duyệt, thông báo, audit và hạn chế sử dụng ngoại lệ.

**Bài 7:** RP cần biết liệu xác thực trước đó đủ mạnh và đủ gần thời điểm thao tác nhạy cảm không. Một phản hồi SSO thành công không tự bảo đảm đã có MFA phù hợp; phải xác minh token/claim và yêu cầu step-up khi cần.

**Bài 9:** Một đường API **cấp quyền quản trị mà bỏ qua MFA** thường cần ưu tiên xử lý ngay nếu có thể truy cập thực tế và tác động lớn. Hai phát hiện còn lại được đánh giá theo rủi ro phishing, session abuse, mức phơi lộ, khả năng thu hồi và người dùng chịu ảnh hưởng; không nên xếp hạng cứng nếu chưa biết điều kiện hệ thống.

Đáp án đạt yêu cầu phải phân biệt rõ **lớp bằng chứng đang bị tấn công**, **ranh giới tin cậy bị vượt qua**, **điều kiện để xác thực hoặc cấp quyền được chấp nhận**, **biện pháp phòng thủ phù hợp**, và **cách kiểm chứng trong môi trường được phép**.

## 18. Tổng kết

MFA là một biện pháp quan trọng nhưng không loại bỏ mọi đường chiếm tài khoản. **Replay** lạm dụng bằng chứng đã được dùng; **relay thời gian thực** chuyển tiếp bằng chứng mới; **session hijacking** lợi dụng quyền truy cập sau khi xác thực; còn **MFA bypass** đi qua những luồng khác có chính sách hoặc mức bảo đảm thấp hơn, như recovery, thay yếu tố, remembered devices, SSO hay API legacy.

Khi lập mô hình đe dọa, hãy đi theo **toàn bộ vòng đời**: *đăng ký yếu tố → xác thực → cấp và duy trì phiên → dùng quyền → thay/thu hồi yếu tố → khôi phục tài khoản*. Với mỗi ranh giới, hỏi: **bằng chứng nào đang được tin, có còn mới và đúng ngữ cảnh, ai có thể dùng nó, và còn đường nào tạo quyền tương đương mà không cần bằng chứng đó?**

Một kiến trúc đáng tin cần kết hợp **MFA độc lập và chống phishing khi thích hợp**, **bảo vệ replay**, **quản trị phiên/token**, **thực thi chính sách ở backend**, **recovery an toàn** và **giám sát/ứng phó**. Mục tiêu không phải thêm màn hình xác thực, mà là không để quyền truy cập quan trọng được cấp hoặc duy trì qua một con đường yếu hơn những gì chính sách đã cam kết.

### Tài liệu tham khảo chính thức và hướng dẫn thực hành

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu xác thực, replay resistance, phishing resistance và vòng đời authenticator.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OTP, cryptographic authenticators, activation factors và giới hạn sử dụng.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): mức bảo đảm, reauthentication và điều kiện theo AAL.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA bypass, recovery, prompt fatigue và quản trị yếu tố.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): xác thực lại, kiểm soát thử sai và luồng nhạy cảm.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): cookie, session fixation, session lifecycle và revocation.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset/recovery an toàn.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): xác nhận thao tác nhạy cảm và chống nhầm lẫn về ủy quyền.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-2/): challenge, origin, RP ID, chữ ký, UP và UV.
- [IETF RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): mã một lần dựa trên thời gian, cửa sổ xác minh và yêu cầu chống tái sử dụng.
- [IETF RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): mã một lần dựa trên bộ đếm và đồng bộ trạng thái.
- [IETF RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): ràng buộc token với bằng chứng sở hữu khóa trong OAuth.
