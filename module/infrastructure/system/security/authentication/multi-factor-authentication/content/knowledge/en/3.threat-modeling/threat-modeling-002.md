# Dò mật khẩu, credential stuffing và vai trò của MFA

Mật khẩu vẫn được sử dụng để đăng nhập vào nhiều dịch vụ. Khi kẻ tấn công đoán được mật khẩu hoặc có được thông tin đăng nhập từ một vụ rò rỉ, tài khoản có thể bị chiếm đoạt dù ứng dụng không có lỗi lập trình. **Xác thực đa yếu tố (MFA)** làm giảm đáng kể nguy cơ này bằng cách yêu cầu thêm bằng chứng xác thực độc lập, nhưng **không phải biện pháp duy nhất** và không loại bỏ mọi đường chiếm tài khoản.

Bài thuộc chương **Mô hình đe dọa** của mô-đun bảo mật xác thực đa yếu tố. Nội dung phân tích ba kiểu tấn công thường bị nhầm lẫn — **dò mật khẩu**, **credential stuffing** và **password spraying** — rồi chỉ ra MFA chặn được mắt xích nào, những đường đi vòng còn tồn tại và cách thiết kế phòng vệ nhiều lớp. Đây là kiến thức **bảo mật chung**, áp dụng cho website, ứng dụng, dịch vụ định danh và tài khoản tổ chức; không phụ thuộc ngôn ngữ lập trình.

Sau bài học, bạn có thể phân loại sự kiện đăng nhập bất thường, vẽ đường đi của một vụ chiếm tài khoản, đề xuất chính sách MFA phù hợp, lựa chọn tín hiệu giám sát và đánh giá những hạn chế của khóa tài khoản, CAPTCHA hay chặn địa chỉ IP.

## 1. Phân biệt ba cách tấn công vào mật khẩu

Một hệ thống có nhiều lần đăng nhập thất bại không tự cho biết kẻ tấn công đang làm gì. Cần xem **nguồn mật khẩu**, **phạm vi tài khoản** và **cách các lần thử phân bố**.

| Khái niệm | Bản chất | Đặc điểm quan sát thường gặp | Điểm phòng vệ nổi bật |
| --- | --- | --- | --- |
| **Dò mật khẩu (password guessing / brute force)** | Thử nhiều ứng viên mật khẩu để tìm mật khẩu đúng của một hoặc một số tài khoản. | Một tài khoản có nhiều lần thử sai; số lần thử có thể phân tán qua nguồn khác nhau. | Giới hạn số lần thử theo tài khoản và ngữ cảnh, kiểm soát bot, mật khẩu mạnh. |
| **Credential stuffing** | Sử dụng **cặp định danh và mật khẩu đã bị lộ** từ nguồn khác để đăng nhập vào dịch vụ, dựa trên khả năng tái sử dụng mật khẩu. | Nhiều tài khoản bị thử với cặp thông tin có sẵn; một số lần đúng mật khẩu dù trước đó ít thử sai. | Mật khẩu riêng cho từng dịch vụ, phát hiện thông tin đăng nhập bị lộ, MFA và bảo vệ phiên. |
| **Password spraying** | Thử một số mật khẩu phổ biến đối với **nhiều tài khoản**, thay vì tập trung vào một tài khoản. | Nhiều định danh khác nhau cùng gặp một kiểu đăng nhập thất bại; từng tài khoản có thể ít lỗi. | Giới hạn theo nhiều chiều, nhận diện hoạt động lan rộng, chính sách mật khẩu và MFA. |

**Điểm phân biệt then chốt:** credential stuffing **không nhất thiết phải “đoán” mật khẩu**. Nếu người dùng đã dùng chung mật khẩu ở hai dịch vụ và một dịch vụ bị lộ, thông tin có sẵn có thể đăng nhập đúng ngay lần thử đầu tiên tại dịch vụ thứ hai.

### Hai tình huống khác cần phân biệt

- **Dò mật khẩu ngoại tuyến (offline password cracking):** sau khi có bản sao dữ liệu mật khẩu băm hoặc bí mật tương đương, kẻ tấn công có thể thử đoán **ngoài hệ thống đăng nhập**. Rate limiting trên trang login **không ngăn được hoạt động ngoại tuyến**; an toàn của dữ liệu lưu trữ và thuật toán băm mật khẩu phù hợp là lớp bảo vệ chính. MFA có thể giảm khả năng đăng nhập bằng mật khẩu được khôi phục, nhưng không bảo vệ được dữ liệu đã bị lấy khỏi nguồn.
- **Dò mã yếu tố thứ hai (OTP guessing):** nếu verifier cho thử nhiều mã OTP mà không giới hạn, yếu tố thứ hai cũng có thể bị tấn công. Vì vậy MFA cần bảo vệ **cả bước xác minh phụ**, không chỉ bước mật khẩu.

Những nhóm tấn công này có thể kết hợp trong một vụ việc. Chúng là **mẫu đe dọa để phân tích**, không phải nhãn có thể xác định chắc chắn chỉ từ một địa chỉ IP hoặc một lỗi đăng nhập.

## 2. Vì sao credential stuffing đặc biệt nguy hiểm?

Người dùng thường có nhiều tài khoản và đôi khi dùng lại cùng mật khẩu. Khi một dịch vụ khác bị rò rỉ, danh sách thông tin đăng nhập có thể được sử dụng để thử trên dịch vụ không hề bị xâm nhập.

```mermaid
flowchart LR
    A["Tài khoản ở dịch vụ A<br/>bị lộ thông tin đăng nhập"] --> B["Kẻ tấn công nắm cặp<br/>định danh + mật khẩu"]
    B --> C["Thử đăng nhập dịch vụ B"]
    C --> D{"Mật khẩu có trùng?"}
    D -->|Không| E["Từ chối đăng nhập"]
    D -->|Có| F{"Có yếu tố xác thực<br/>độc lập và hợp lệ?"}
    F -->|Không| G["Chặn ở bước MFA"]
    F -->|Có / bị vượt qua| H["Có nguy cơ chiếm phiên"]
    H --> I["Truy cập dữ liệu / đổi cấu hình / lạm dụng tài khoản"]
```

Dịch vụ B có thể không hề để lộ cơ sở dữ liệu mật khẩu. **Nguồn rủi ro nằm ở việc tái sử dụng mật khẩu** và khả năng hệ thống coi mật khẩu là bằng chứng đủ để tạo phiên.

### Tài sản cần bảo vệ

Trong mô hình đe dọa, không chỉ bảo vệ “mật khẩu” mà còn cần xác định:

- **Tài khoản và danh tính:** khả năng kẻ khác tự nhận là người dùng.
- **Phiên đăng nhập:** session cookie, access token, refresh token và cơ chế gia hạn.
- **Yếu tố MFA:** seed TOTP, khóa bảo mật, thiết bị xác thực, dữ liệu đăng ký và khóa khôi phục.
- **Dữ liệu/tác vụ có giá trị:** thông tin cá nhân, tài chính, quyền quản trị, thay đổi số điện thoại, địa chỉ nhận tiền hoặc xuất dữ liệu.
- **Hệ thống phát hiện và phục hồi:** audit log, khả năng thu hồi phiên, cảnh báo và quy trình hỗ trợ người dùng.

Mô hình chỉ tập trung vào tỷ lệ nhập mật khẩu sai sẽ **bỏ lỡ** một trường hợp nguy hiểm: mật khẩu bị lộ được nhập **đúng ngay từ đầu**, rồi kẻ tấn công tìm cách vượt MFA hoặc lấy phiên đang tồn tại.

## 3. Lập mô hình đe dọa theo ranh giới tin cậy

Một luồng đăng nhập thường gồm người dùng, client, dịch vụ xác thực, kho credential, bộ xác minh MFA, hệ thống phiên và tài nguyên ứng dụng.

```mermaid
flowchart TD
    U["Người dùng và thiết bị"] --> C["Trình duyệt / ứng dụng"]
    C --> L["Dịch vụ đăng nhập"]
    L <--> P["Kho mật khẩu đã băm<br/>và trạng thái tài khoản"]
    L --> R["Chính sách / đánh giá rủi ro"]
    R --> V["Bộ xác minh MFA"]
    V <--> A["Authenticator của người dùng"]
    V --> S["Dịch vụ tạo / nâng mức phiên"]
    S --> B["Tài nguyên và API ứng dụng"]
    L --> T["Sự kiện bảo mật"]
    V --> T
    S --> T
    X["Nguồn thông tin đăng nhập bị lộ"] -. "Thử dùng lại thông tin" .-> C
```

### Các ranh giới quan trọng

| Ranh giới | Điều hệ thống phải kiểm tra | Sai lầm điển hình |
| --- | --- | --- |
| **Client → Login Service** | Input có hợp lệ, tốc độ thử có bất thường, kết nối có an toàn không? | Tin client tự khai đã qua CAPTCHA hoặc MFA. |
| **Login Service → Credential Store** | Mật khẩu được đối chiếu an toàn; dữ liệu lưu trữ được bảo vệ. | Lưu mật khẩu bản rõ hoặc băm nhanh không phù hợp. |
| **Login Service → MFA Verifier** | Đúng tài khoản, đúng giao dịch và phương thức đang hoạt động? | Cho phép bỏ bước MFA bằng việc sửa request. |
| **Verifier → Session Service** | Bằng chứng đã xác minh, còn hiệu lực, không bị replay? | Cấp phiên đầy đủ sau khi chỉ qua mật khẩu. |
| **Session → API nghiệp vụ** | Phiên có đủ quyền và mức xác thực cần thiết? | Cho phép đổi MFA/email hoặc chuyển tiền chỉ vì có session cũ. |
| **Recovery/Helpdesk → Account** | Việc khôi phục có chứng minh đúng danh tính và được kiểm soát? | Dùng recovery yếu hơn hẳn MFA rồi cho chiếm tài khoản. |

**Kẻ tấn công có thể kiểm soát client và dữ liệu gửi lên.** Vì vậy, kết quả “MFA thành công” phải do **verifier/IdP đáng tin cậy** xác nhận, gắn với đúng tài khoản và phiên; không được dựa vào một trường do client tự gửi.

### Giả định cần ghi rõ

Một mô hình hữu ích cần nói rõ: dịch vụ dùng đăng nhập trực tiếp hay IdP tập trung; MFA bắt buộc với mọi tài khoản hay chỉ nhóm quản trị; loại yếu tố đang dùng; session kéo dài bao lâu; có cơ chế “nhớ thiết bị” không; người dùng có được khôi phục bằng email/SMS không; các API hoặc giao thức cũ có đi vòng chính sách đăng nhập không.

Nếu chưa biết một giả định, đánh dấu là **chưa kiểm chứng** thay vì mặc nhiên coi tính năng bảo vệ đã tồn tại.

## 4. Đường đi của một vụ chiếm tài khoản

Có thể mô tả theo các pha sau:

1. **Có được thông tin đăng nhập:** mật khẩu được đoán ra, bị lộ ở dịch vụ khác hoặc bị đánh cắp qua phishing/malware.
2. **Tiếp cận cổng đăng nhập:** kẻ tấn công thử xác thực qua website, API hoặc giao thức được hỗ trợ.
3. **Qua bước mật khẩu:** hệ thống xác nhận cặp thông tin đúng.
4. **Gặp lớp bảo vệ tiếp theo:** MFA, đánh giá rủi ro, kiểm tra thiết bị hoặc yêu cầu xác thực lại.
5. **Tìm đường khai thác còn lại:** đánh lừa người dùng cung cấp OTP, gây push fatigue, khai thác recovery yếu hoặc sử dụng session/token bị lấy cắp.
6. **Chiếm quyền và duy trì:** tạo phiên, thay đổi thiết bị MFA, đổi địa chỉ khôi phục, tạo token hoặc thực hiện hành động không được phép.
7. **Phát hiện/phản ứng:** hệ thống phát hiện bất thường, chặn hành động, thu hồi phiên/credential và thông báo cho người dùng.

**MFA thường làm khó pha 4**, nhưng hệ thống vẫn phải bảo vệ **pha 5–7**. Ví dụ kẻ tấn công không thể tự tạo mã từ seed TOTP, nhưng có thể lừa người dùng nhập mã thật vào trang giả và chuyển mã ngay sang trang thật nếu không có bảo vệ chống phishing.

### Cây tấn công ở mức phân tích

```mermaid
flowchart TD
    G["Mục tiêu: chiếm tài khoản"] --> P["Đăng nhập bằng credential"]
    G --> S["Chiếm phiên đã xác thực"]
    G --> R["Lạm dụng recovery"]
    P --> P1["Dò đúng mật khẩu"]
    P --> P2["Dùng lại mật khẩu bị lộ"]
    P --> P3["Thử mật khẩu phổ biến trên nhiều account"]
    P1 --> M{"MFA hợp lệ bắt buộc?"}
    P2 --> M
    P3 --> M
    M -->|Có| STOP["Chặn nếu không có bằng chứng thứ hai"]
    M -->|Có nhưng bị lừa / fallback yếu| BYPASS["Nguy cơ vượt lớp bảo vệ"]
    M -->|Không| ACCESS["Nguy cơ tạo phiên"]
    S --> ACCESS
    R --> ACCESS
```

Đây là **attack tree định tính** nhằm xác định những đường cần kiểm soát. Không sử dụng sơ đồ để suy ra xác suất tấn công hoặc mức độ an toàn tuyệt đối.

## 5. MFA giúp gì và không giúp gì?

**Giá trị cốt lõi:** nếu mật khẩu đã bị đoán hoặc bị tái sử dụng từ một vụ rò rỉ, verifier vẫn yêu cầu **bằng chứng sở hữu hoặc yếu tố độc lập** trước khi cấp phiên được bảo vệ. Điều này làm giảm đáng kể tác động của một mật khẩu bị lộ.

| Tình huống | MFA thay đổi rủi ro thế nào? | Giới hạn cần lưu ý |
| --- | --- | --- |
| Dò được mật khẩu | Người tấn công còn phải vượt một yếu tố khác. | Nếu MFA tùy chọn/bị tắt ở một đường đăng nhập, đường đó vẫn dễ bị chiếm. |
| Credential stuffing với cặp đúng | Phần lớn thông tin đăng nhập bị lộ không còn đủ để tạo phiên đầy đủ. | Phishing, session theft, push fatigue, recovery hoặc yếu tố kém độc lập vẫn là rủi ro. |
| Password spraying thành công trên một tài khoản | Lớp MFA làm giảm khả năng chuyển mật khẩu đúng thành quyền truy cập. | Vẫn cần phát hiện hành vi thử rộng và bảo vệ người dùng chưa bật MFA. |
| Dò mã OTP | Verifier phải giới hạn thử mã, chống replay và giữ transaction binding. | Mã ngắn có thể bị đoán nếu cho thử không giới hạn. |
| Kẻ tấn công chiếm session **sau** MFA | MFA lúc đăng nhập **không tự bảo vệ** session đã bị đánh cắp. | Cần session security, thu hồi và reauthentication cho thao tác nhạy cảm. |
| Reset MFA qua helpdesk thiếu kiểm tra | Có thể bypass MFA qua đường recovery. | Cần xác minh danh tính, audit và phê duyệt theo rủi ro. |

### Phương thức MFA không có sức bảo vệ giống nhau

- **FIDO2/WebAuthn hoặc passkey được cấu hình phù hợp:** sử dụng mật mã khóa công khai và ràng buộc RP ID/origin, có khả năng **chống phishing**. Với chính sách yêu cầu user verification, một authenticator có thể đáp ứng nhiều yếu tố trong một thao tác.
- **TOTP trong ứng dụng xác thực:** tăng an toàn so với mật khẩu đơn lẻ, nhưng **có thể bị phishing thời gian thực**; cần giữ seed bí mật, giới hạn thử và chống replay.
- **Push approval:** thuận tiện nhưng có nguy cơ **push fatigue** hoặc xác nhận nhầm. Number matching và hiển thị ngữ cảnh giảm rủi ro, không tự tạo bảo vệ chống phishing mạnh như WebAuthn.
- **SMS/voice OTP:** phụ thuộc số điện thoại/nhà mạng, có rủi ro SIM swap hoặc chuyển tiếp và phishing; không nên là phương án chính cho hệ thống có yêu cầu bảo đảm cao khi có lựa chọn mạnh hơn.
- **Recovery codes:** phục vụ khôi phục khi mất authenticator, cần sử dụng một lần và được bảo vệ; không thể xem đây là “ngoại lệ không cần kiểm tra”.

**Không phải cứ có hai màn hình thì là MFA.** Hai mật khẩu hoặc mật khẩu kèm câu hỏi bí mật vẫn thuộc cùng nhóm *knowledge*. Độ độc lập của yếu tố và cách verifier kiểm tra mới là điều quyết định.

## 6. Phòng thủ nhiều lớp: không chuyển toàn bộ trách nhiệm cho MFA

Một hệ thống muốn chống dò mật khẩu và credential stuffing phải có các lớp bảo vệ **trước, trong và sau** đăng nhập.

### 6.1. Trước đăng nhập: giảm giá trị của mật khẩu bị lộ

- Khuyến khích **mật khẩu duy nhất cho mỗi dịch vụ**, cho phép dùng password manager và mật khẩu dài dễ ghi nhớ.
- Có chính sách **chặn mật khẩu phổ biến, dễ đoán hoặc đã xuất hiện trong dữ liệu rò rỉ** khi đặt/đổi mật khẩu, theo nguồn kiểm tra đáng tin cậy.
- Lưu mật khẩu bằng hàm băm chuyên dụng cho mật khẩu với **salt riêng** và tham số đủ mạnh (ví dụ Argon2id khi phù hợp), quản lý secret/pepper nếu có một cách tách biệt.
- Không lưu mật khẩu bản rõ, không dùng băm nhanh thông thường như SHA-256 đơn lẻ để lưu mật khẩu đăng nhập.
- Cân nhắc **đăng nhập không mật khẩu bằng passkey** để giảm phụ thuộc vào mật khẩu có thể tái sử dụng, đồng thời bảo vệ enrollment và recovery của passkey.

**Phân biệt online và offline:** giới hạn truy vấn đăng nhập giúp chống thử trực tuyến; băm mật khẩu an toàn giúp tăng chi phí dò mật khẩu khi kho hash bị lấy. Hai biện pháp bảo vệ các ranh giới khác nhau.

### 6.2. Trong đăng nhập: giới hạn lạm dụng mà không gây khóa oan hàng loạt

| Biện pháp | Giá trị | Điều cần tránh |
| --- | --- | --- |
| **Giới hạn tốc độ theo tài khoản** | Ngăn một tài khoản bị thử liên tục. | Chỉ dùng khóa cứng kéo dài dễ tạo điều kiện gây từ chối dịch vụ cho người dùng hợp lệ. |
| **Giới hạn theo nguồn/thiết bị/mạng** | Phát hiện bot và những cụm thử bất thường. | Chặn chỉ theo IP có thể làm hại người dùng sau NAT, mạng công ty hoặc di động. |
| **Giới hạn theo chiều rộng** | Nhận ra một nguồn/nhóm nguồn gây lỗi trên nhiều tài khoản. | Chỉ xem số lỗi mỗi tài khoản sẽ bỏ lỡ password spraying. |
| **Thử thách thích ứng** | Tăng kiểm tra khi có dấu hiệu nguy cơ, giảm ảnh hưởng đến người dùng hợp lệ. | CAPTCHA không phải lớp chống bot duy nhất; bot hoặc dịch vụ hỗ trợ có thể vượt qua. |
| **MFA bắt buộc theo chính sách** | Mật khẩu đúng vẫn chưa đủ tạo phiên. | Không để API/legacy login hoặc recovery đi vòng. |
| **Thông báo lỗi đồng nhất** | Giảm khả năng suy ra tài khoản có tồn tại hay không. | Trả lỗi khác biệt về nội dung/thời gian hoặc endpoint khác tiết lộ enumeration. |
| **Bảo vệ kênh và phiên** | TLS, chống session fixation, cookie/token policy, kiểm soát CSRF. | Tưởng rằng MFA bù cho session hoặc token không an toàn. |

Không có một **ngưỡng số lần thử chung cho mọi tổ chức**. Các ngưỡng phải được xác định theo rủi ro, khối lượng đăng nhập hợp lệ, phương thức MFA, khả năng bị lạm dụng khóa tài khoản và kết quả giám sát. Với mã OTP có không gian giá trị nhỏ, **rate limit tại verifier là yêu cầu cốt lõi**, không được bỏ qua vì đã có rate limit ở bước mật khẩu.

### 6.3. Sau đăng nhập: ngăn biến tài khoản bị chiếm thành thiệt hại kéo dài

- Cấp phiên đầy đủ **chỉ sau khi hoàn tất chính sách xác thực**; trạng thái “đã nhập đúng mật khẩu, chờ MFA” phải có quyền rất hạn chế.
- Áp dụng **phân quyền** riêng: MFA thành công không tự trao quyền quản trị.
- Yêu cầu **xác thực lại/step-up** khi thêm thiết bị MFA, đổi kênh phục hồi, thay credential hoặc thực hiện giao dịch nhạy cảm.
- Phát hiện việc đăng nhập và thao tác bất thường: thay đổi thiết bị, yêu cầu token mới, đổi email/số điện thoại, xuất dữ liệu hàng loạt.
- Hỗ trợ **thu hồi session, token và authenticator**, thông báo sự kiện bảo mật và cơ chế báo cáo “không phải tôi”.

## 7. Đo độ hiệu quả MFA bằng các bất biến an toàn

Thay vì chỉ đo tỷ lệ người dùng đã bật MFA, cần kiểm tra **những điều không được phép xảy ra**.

### Các bất biến thiết kế

1. **Mật khẩu đúng nhưng MFA chưa hoàn tất** → không truy cập được tài nguyên yêu cầu MFA.
2. **Mã OTP sai, hết hạn hoặc đã được sử dụng** → không thể hoàn thành xác thực.
3. **Challenge MFA của phiên A** → không thể dùng để hoàn thành phiên B.
4. **Authenticator bị thu hồi** → không thể được verifier chấp nhận ở giao dịch mới.
5. **Bỏ qua màn hình MFA bằng cách sửa request** → server vẫn từ chối cấp phiên đầy đủ.
6. **Đường đăng nhập thay thế/legacy** → không được âm thầm cấp quyền yếu hơn chính sách.
7. **Khôi phục hoặc đổi MFA** → yêu cầu xác minh danh tính/step-up phù hợp và ghi audit.
8. **Token/phiên bị vô hiệu hóa** → không còn được dùng để truy cập theo chính sách thu hồi.
9. **WebAuthn assertion có RP ID/origin/challenge sai** → bị từ chối.
10. **Người dùng không có quyền vào tài nguyên** → vẫn bị từ chối dù MFA đã thành công.

### Cách thể hiện chính sách đăng nhập

```text
Bắt đầu yêu cầu đăng nhập
  |
  +-- Kiểm tra danh tính và mật khẩu hoặc authenticator chính
  |     |
  |     +-- Không đạt --> Từ chối + rate limit + audit tối thiểu
  |     |
  |     +-- Đạt --> Xác định chính sách xác thực bắt buộc
  |                      |
  |                      +-- Cần MFA -->
  |                      |       Tạo challenge ràng buộc tài khoản/phiên
  |                      |       Xác minh tại MFA verifier
  |                      |       Chống hết hạn, replay, đoán mã
  |                      |       Chỉ tiếp tục khi thực sự đạt
  |                      |
  |                      +-- Đã đạt mức xác thực yêu cầu -->
  |                              Cấp phiên an toàn
  |                              Áp dụng phân quyền cho tài nguyên
  |
  +-- Mọi ngả thất bại --> Không cấp phiên đầy đủ
```

Đây là **luồng chính sách**, không phải code triển khai. Cần kiểm chứng trên phía server và trong tất cả các giao thức/cổng đăng nhập được hỗ trợ.

## 8. Tín hiệu phát hiện dò mật khẩu và credential stuffing

Một hệ thống chỉ đếm **tổng số lần đăng nhập sai** có thể không phân biệt được lỗi người dùng với tấn công. Cần thu các tín hiệu đủ để **tương quan**, bảo vệ riêng tư và giảm báo động giả.

| Tín hiệu | Có thể gợi ý điều gì? | Cảnh báo khi diễn giải |
| --- | --- | --- |
| Nhiều lần sai trên **một tài khoản** | Dò mật khẩu hoặc người dùng quên mật khẩu. | Không tự kết luận là tấn công nếu không xem ngữ cảnh. |
| Nhiều tài khoản bị thử từ cùng nguồn/nhóm nguồn | Password spraying hoặc credential stuffing. | Proxy, NAT, trường học/công ty có thể chia sẻ IP. |
| Nhiều lần **đúng mật khẩu nhưng trượt MFA** | Có thể có mật khẩu bị lộ, phishing hoặc người dùng gặp lỗi MFA. | Không mặc định mọi lỗi MFA là tấn công; cần xem yêu cầu push, thiết bị và lịch sử. |
| Nhiều phiên đăng nhập đến từ thiết bị/chế độ mới | Thay đổi hành vi hoặc chiếm tài khoản. | Du lịch, thay máy, mạng di động tạo biến động hợp lệ. |
| Tăng yêu cầu push bị từ chối | Push fatigue hoặc người dùng nhận thông báo không mong muốn. | Cần xem cùng account, thời gian và context. |
| Gia tăng reset MFA/đổi email ngay sau đăng nhập | Nguy cơ attacker duy trì quyền truy cập. | Có thể là đợt chuyển thiết bị hợp pháp; cần phê duyệt theo rủi ro. |
| Thử OTP thất bại có hệ thống | Dò yếu tố thứ hai hoặc lỗi đồng bộ thời gian. | Không nên ghi chính OTP vào log để phân tích. |
| Lỗi tăng khi một phương thức đăng nhập thay thế hoạt động | Khả năng bypass policy ở một đường riêng. | Kiểm tra cấu hình và log từng endpoint/giao thức. |

### Cấu trúc sự kiện nên ghi

Log xác thực có thể chứa:

- Thời điểm, **request/transaction ID**, định danh tài khoản đã được tối thiểu hóa và kết quả từng giai đoạn.
- Phương thức yêu cầu/thực hiện (ví dụ mật khẩu, WebAuthn, TOTP) nhưng **không lưu nội dung bằng chứng**.
- Nguồn truy cập và tín hiệu rủi ro ở mức phù hợp với chính sách quyền riêng tư.
- Mã nguyên nhân tổng quát: `PRIMARY_FAILED`, `MFA_REQUIRED`, `MFA_FAILED`, `MFA_VERIFIED`, `RATE_LIMITED`, `SESSION_REVOKED`.
- Đường đăng nhập/IdP và thông tin policy để truy vết cấu hình sai.

Không ghi **mật khẩu, mã OTP, TOTP seed, recovery code, private key, token phiên, cookie hoặc raw biometric** vào log. Chỉ những người được phân quyền mới có thể xem sự kiện. Có thời hạn lưu và quy trình xử lý dữ liệu phù hợp.

### Đừng dùng một tín hiệu để kết luận chắc chắn

“Có nhiều lỗi từ một địa chỉ IP” **không đủ** để gọi là credential stuffing. “Có một mật khẩu đúng rồi MFA sai” **không đủ** để kết luận credential đã lộ. Mô hình phát hiện cần kết hợp nhiều chiều: số tài khoản, tần suất, phân bố kết quả, bối cảnh thiết bị, thay đổi lịch sử và các thông tin cảnh báo rò rỉ có căn cứ.

## 9. Tình huống thực hành phân loại

### Tình huống A — Một người dùng nhập sai nhiều lần

**Quan sát:** một tài khoản nhập sai mật khẩu liên tiếp trong thời gian ngắn, cùng thiết bị quen thuộc.

**Khả năng:** người dùng quên mật khẩu hoặc có hoạt động dò mật khẩu. **Chưa đủ bằng chứng** xác định mục đích.

**Kiểm soát phù hợp:** giới hạn số lần thử có cân nhắc khả năng khóa oan, cảnh báo khi bất thường, cung cấp đường phục hồi an toàn, kiểm tra những nguồn khác có đang thử cùng account không.

**Vai trò MFA:** nếu sau đó mật khẩu bị đoán đúng, MFA bắt buộc vẫn là lớp ngăn cấp phiên. Nhưng khóa tài khoản không được thiết kế theo cách cho phép người ngoài dễ gây DoS.

### Tình huống B — Nhiều tài khoản bị thử, một số mật khẩu đúng

**Quan sát:** nhiều tài khoản có các lần xác thực từ nguồn lạ; một số qua bước mật khẩu nhưng thất bại ở MFA.

**Khả năng:** phù hợp với **credential stuffing** nếu bằng chứng bổ sung cho thấy các cặp credential có sẵn được dùng lại, song log riêng lẻ chưa thể chứng minh nguồn bị rò rỉ.

**Kiểm soát phù hợp:** chống bot theo nhiều chiều, yêu cầu MFA, kiểm tra mật khẩu xuất hiện trong dữ liệu rò rỉ theo cách an toàn, cảnh báo người dùng có nguy cơ, giám sát chuyển sang recovery hay các cổng đăng nhập khác.

**Vai trò MFA:** ngăn nhiều lần mật khẩu đúng biến thành phiên đầy đủ, đồng thời tạo tín hiệu về thông tin đăng nhập có thể đã bị lộ.

### Tình huống C — Mỗi tài khoản chỉ sai ít lần nhưng số tài khoản rất lớn

**Quan sát:** số lỗi trên mỗi tài khoản thấp, nhưng cùng khoảng thời gian nhiều định danh được thử với mô hình giống nhau.

**Khả năng:** có dấu hiệu **password spraying**.

**Kiểm soát phù hợp:** giám sát theo chiều rộng trên nhiều tài khoản và nguồn, chính sách chặn mật khẩu yếu/phổ biến, MFA và đánh giá tập trung ở IdP.

**Sai lầm cần tránh:** chỉ đặt ngưỡng khóa dựa trên số lần sai của **từng tài khoản**, rồi kết luận không có tấn công vì không tài khoản nào vượt ngưỡng.

### Tình huống D — Người dùng liên tục nhận yêu cầu push bất thường

**Quan sát:** người dùng không đăng nhập nhưng nhận nhiều yêu cầu xác nhận từ ứng dụng MFA.

**Khả năng:** thông tin đăng nhập đầu tiên có thể đã bị lộ hoặc có một luồng tạo push sai. Không được suy ra chi tiết khi chưa điều tra.

**Phản ứng:** người dùng **không duyệt** yêu cầu, báo cáo qua kênh chính thức; hệ thống giới hạn request, đóng giao dịch liên quan, phân tích nguồn và yêu cầu thay đổi credential khi cần.

**Vai trò MFA:** push chỉ có giá trị khi người dùng hiểu rõ yêu cầu và verifier ràng buộc phản hồi với giao dịch cụ thể. Number matching/hiển thị ngữ cảnh giúp giảm nhấn nhầm nhưng không thay thế phòng chống phishing.

### Tình huống E — MFA đã được bật nhưng kẻ tấn công vẫn vào được

**Quan sát:** phiên trái phép tồn tại dù tài khoản được cấu hình MFA.

**Giả thuyết cần kiểm tra:**

- Phiên hoặc token đã bị đánh cắp **sau** lần xác thực hợp lệ?
- Có một đường đăng nhập/API cũ không yêu cầu MFA?
- Recovery/helpdesk có cho thay authenticator bằng thủ tục yếu hơn?
- Người dùng bị phishing TOTP hoặc lừa duyệt push?
- Hệ thống có tin cờ “MFA passed” do client cung cấp?
- Các phiên đã tồn tại trước khi bật MFA có còn quyền đầy đủ?

**Bài học:** câu hỏi đúng không phải “MFA có bật không?” mà là **“Ở đường nào, khi nào và với bằng chứng nào hệ thống cấp quyền truy cập?”**

## 10. Ứng phó khi nghi credential stuffing hoặc dò mật khẩu

Khi phát hiện chiến dịch đăng nhập bất thường, thực hiện xử lý theo mức độ rủi ro, không tự khóa hàng loạt tài khoản chỉ vì một nguồn IP:

1. **Xác thực tín hiệu:** đối chiếu số tài khoản, số lần thử, kết quả primary/MFA, nguồn và baseline bình thường; loại trừ phần lớn lỗi tích hợp hay sự cố người dùng.
2. **Xác định phạm vi:** các tài khoản có mật khẩu đã được xác nhận đúng, có phiên đáng ngờ, các tài khoản đặc quyền và dịch vụ bị nhắm tới.
3. **Giới hạn thiệt hại:** áp dụng throttling/rate limits/challenge theo chính sách; có thể tạm dừng những phiên hoặc yêu cầu rủi ro cao.
4. **Bảo vệ tài khoản thực sự bị ảnh hưởng:** yêu cầu đặt mật khẩu mới khi có căn cứ lộ, kiểm tra/thu hồi session và token bất thường, bảo vệ lại MFA/recovery.
5. **Thông báo có ích:** hướng dẫn người dùng xác minh hoạt động, không duyệt push không mong muốn và sử dụng kênh hỗ trợ chính thức; tránh gửi nội dung gây hoang mang hoặc tiết lộ tài khoản.
6. **Kiểm tra đường đi vòng:** API/legacy auth, remembered devices, reset MFA, helpdesk, phiên tồn tại trước thời điểm yêu cầu MFA.
7. **Giữ bằng chứng đúng quy định:** sự kiện có timestamp, request ID và metadata tối thiểu, không giữ bản rõ mật khẩu/OTP.
8. **Phục hồi và cải tiến:** điều chỉnh chính sách, thử regression, theo dõi tác động đến người dùng hợp lệ và rà soát sau sự cố.

### Khi nào phải yêu cầu đổi mật khẩu?

Không phải mỗi lần nhập sai mật khẩu đều là bằng chứng đã lộ. Việc **ép đổi mật khẩu hàng loạt** có thể làm tăng yêu cầu hỗ trợ, tạo cơ hội phishing mới và khiến người dùng chọn mật khẩu yếu. Ưu tiên hành động theo bằng chứng: cặp credential bị lộ có liên quan, đăng nhập trái phép, phiên bất thường hoặc kết quả điều tra xác nhận rủi ro.

Nếu buộc đổi mật khẩu, cần **thu hồi hoặc đánh giá phiên/token còn hiệu lực**, bởi đổi mật khẩu **không luôn tự làm mất hiệu lực mọi session**. Nếu nghi có chiếm đoạt yếu tố thứ hai, phải xử lý cả authenticator và kênh recovery.

## 11. Đo hiệu quả của biện pháp bảo vệ

Số lần thử bị chặn không đồng nghĩa hệ thống an toàn, vì có thể kẻ tấn công chỉ chuyển sang đường khác. Cần đo theo nhiều chiều:

| Chỉ số | Câu hỏi trả lời | Cảnh báo diễn giải |
| --- | --- | --- |
| Tỷ lệ tài khoản bắt buộc MFA | Bao nhiêu tài khoản nằm trong phạm vi bảo vệ? | “Đã đăng ký” chưa chắc MFA được bắt buộc ở mọi đường login. |
| Tỷ lệ dùng phương thức phishing-resistant | Bao nhiêu người dùng có WebAuthn/FIDO2 đúng policy? | Đừng gộp mọi OTP/push vào cùng mức bảo đảm. |
| Primary success nhưng MFA thất bại | Có bao nhiêu phiên có mật khẩu đúng nhưng bị chặn? | Cần phân biệt tấn công với thiết bị/mã bị lỗi. |
| Số account có login bất thường | Mức độ lan rộng của sự kiện | Không chỉ đếm số request hoặc IP. |
| Account takeover được xác nhận | Có bao nhiêu vụ chiếm tài khoản thật? | Cần định nghĩa và quy trình xác nhận nhất quán. |
| Tỷ lệ reset MFA/recovery | Có đường lạm dụng sau khi chặn password không? | Recovery hợp pháp cũng tạo lưu lượng. |
| Khóa oan và độ trễ đăng nhập | Biện pháp mới có làm hại người dùng hợp lệ? | Phòng thủ quá mạnh có thể gây DoS gián tiếp. |
| Thời gian phát hiện/thu hồi | Có giảm thiệt hại khi vụ việc xảy ra? | Cần đo đến lúc phiên/token nguy hiểm thật sự bị vô hiệu hóa. |

Đặt ngưỡng trước khi đánh giá, thử trên staging hoặc rollout có kiểm soát và theo dõi người dùng có nhu cầu hỗ trợ đặc biệt. **Không hy sinh khả năng truy cập hợp lệ chỉ để làm đẹp chỉ số chặn bot.**

## 12. Bảng kiểm đánh giá mô hình đe dọa

- [ ] Đã phân biệt **password guessing**, **credential stuffing**, **password spraying** và **offline password cracking**.
- [ ] Đã xác định các tài sản cần bảo vệ: tài khoản, session, authenticator, recovery và hành động nhạy cảm.
- [ ] Đã ghi rõ đường đăng nhập qua website, API, IdP, giao thức cũ và cơ chế nhớ thiết bị.
- [ ] Không cấp phiên đầy đủ khi mật khẩu đúng nhưng chính sách MFA chưa hoàn tất.
- [ ] Bước xác minh MFA kiểm tra đúng account/session/challenge, thời hạn, replay và giới hạn thử.
- [ ] Không có đường bypass MFA bằng client flag, reset yếu hoặc tài khoản ngoại lệ không được quản trị.
- [ ] Ưu tiên phương thức **phishing-resistant** cho tài khoản rủi ro cao khi khả thi.
- [ ] Đã xem xét TOTP phishing, push fatigue, SMS/SIM swap, session theft và recovery abuse.
- [ ] Giới hạn thử theo **nhiều chiều**, không chỉ khóa tài khoản hoặc chặn IP đơn lẻ.
- [ ] Có cơ chế nhận diện mật khẩu phổ biến/bị lộ khi đặt mật khẩu và sử dụng băm mật khẩu phù hợp.
- [ ] Có log sự kiện đăng nhập/MFA/recovery đủ điều tra nhưng không chứa mật khẩu, OTP, seed hay token.
- [ ] Đã kiểm thử trường hợp nhập sai, mã hết hạn, replay, challenge thuộc phiên khác và đường login thay thế.
- [ ] Có cơ chế thu hồi phiên/token/authenticator và phản ứng khi phát hiện đăng nhập trái phép.
- [ ] Kiểm tra chính sách reset MFA, recovery và quyền hỗ trợ người dùng như những đường xác thực có rủi ro cao.
- [ ] Đã đo tỷ lệ khóa oan, hiệu quả chặn và tác động trải nghiệm người dùng.
- [ ] Kết luận bảo mật dựa trên **đường cấp quyền truy cập thật**, không chỉ trạng thái bật MFA.

**Kết luận:** dò mật khẩu tìm một mật khẩu đúng, credential stuffing lợi dụng **thông tin đăng nhập đã bị lộ và được dùng lại**, còn password spraying thử những mật khẩu phổ biến trên nhiều tài khoản. MFA làm giảm đáng kể khả năng biến một mật khẩu bị lộ thành phiên truy cập hợp lệ, đặc biệt khi được **bắt buộc đúng chỗ** và dùng phương thức chống phishing. Tuy nhiên, hệ thống vẫn phải bảo vệ password storage, login rate limits, verifier, session, recovery và các đường đăng nhập thay thế. Mô hình đe dọa tốt không hỏi duy nhất “MFA đã bật chưa?” mà hỏi **“Kẻ tấn công có thể đi từ mật khẩu bị lộ đến quyền truy cập bằng những đường nào, và từng đường được kiểm soát ra sao?”**

### Tài liệu tham khảo

- [OWASP – Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html)
- [OWASP – Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html)
- [OWASP – Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)
- [OWASP – Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)
- [NIST SP 800-63B – Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html)
- [MITRE ATT&CK – Brute Force (T1110) và các kỹ thuật con](https://attack.mitre.org/techniques/T1110/)
- [W3C – Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/)
