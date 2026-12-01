# OTP qua SMS và cuộc gọi: cách hoạt động và rủi ro

> **Chương:** Xác thực qua kênh liên lạc  
> **Phạm vi học:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA) và các yếu tố liên quan. Đây là kiến thức **an toàn thông tin chung**, không gắn với ngôn ngữ lập trình, hệ điều hành hoặc một nhà cung cấp dịch vụ cụ thể.

## 1. Bài toán: có mã OTP nhưng tài khoản vẫn có thể bị chiếm

Một khách hàng đăng nhập vào dịch vụ và được yêu cầu nhập mã sáu chữ số gửi qua SMS. Một ngày, họ không còn nhận được tin nhắn dù điện thoại vẫn hoạt động qua Wi-Fi. Ít phút sau, tài khoản có một lần đăng nhập lạ. Khi kiểm tra, khách hàng phát hiện số điện thoại đã bị chuyển sang SIM khác mà họ không yêu cầu.

Trong tình huống khác, một người nhận cuộc gọi tự xưng là bộ phận hỗ trợ. Giọng nói tự động đọc một mã OTP thật; người gọi đề nghị họ đọc lại mã để “xác minh danh tính”. Người dùng tưởng mình đang làm việc với dịch vụ, nhưng mã thực tế đang được sử dụng để hoàn tất một phiên đăng nhập do kẻ khác khởi tạo.

Cả hai tình huống cho thấy **mã chỉ dùng một lần không đồng nghĩa kênh nhận mã không thể bị chiếm**. Với SMS và cuộc gọi, độ tin cậy phụ thuộc vào **số điện thoại đã đăng ký, nhà mạng, thiết bị nhận, quy trình đổi số, hệ thống gửi mã và cách người dùng đối chiếu yêu cầu đăng nhập**.

Bài này giải thích cơ chế xác thực qua SMS/cuộc gọi và đánh giá rủi ro của chính **kênh liên lạc**. Nội dung không đi sâu thuật toán HOTP/TOTP vì OTP được gửi qua mạng điện thoại thường **do dịch vụ phát hành** chứ không phải mã do ứng dụng tự tính từ khóa bí mật và đồng hồ.

### Sau bài học, bạn có thể

- Mô tả luồng tạo, gửi, nhận và xác minh OTP qua SMS hoặc cuộc gọi thoại.
- Phân biệt **số điện thoại**, **SIM/thiết bị**, **người sử dụng thật** và **kênh chuyển phát**.
- Nêu khác biệt giữa mã SMS/cuộc gọi và mã TOTP tạo offline trong ứng dụng.
- Nhận diện SIM swap, chuyển số, tái sử dụng số, chuyển tiếp cuộc gọi, chiếm voicemail, chặn tin nhắn và lừa đảo OTP thời gian thực.
- Hiểu vì sao NIST SP 800-63B-4 xếp xác thực ngoài băng qua PSTN vào nhóm **restricted authenticator**.
- Xác định các biện pháp chống đoán mã, sử dụng lại mã, gửi mã hàng loạt và hạ cấp qua quy trình hỗ trợ.
- Đánh giá khi nào có thể chấp nhận SMS/voice, khi nào nên ưu tiên phương thức chống phishing.
- Lập checklist triển khai, kiểm thử và xử lý sự cố mà không cần tiếp xúc mã OTP thật.

## 2. SMS/voice OTP thuộc kiểu xác thực nào?

**SMS OTP** là mã ngắn hạn được dịch vụ gửi qua tin nhắn đến số điện thoại đã liên kết với tài khoản. **Voice OTP** là mã được đọc bằng cuộc gọi tự động hoặc một quy trình thoại được kiểm soát. Trong cấu hình xác thực ngoài băng (*out-of-band*, viết tắt OOB), người dùng nhận mã qua **kênh phụ**, rồi chuyển mã vào **phiên xác thực chính**.

Theo NIST SP 800-63B-4, một thiết bị OOB phải được định danh/xác thực theo một phương thức cho phép; đường điện thoại công cộng (*public switched telephone network* — **PSTN**) được cho phép với **các hạn chế riêng**. Thiết bị trên kênh phụ cần chứng minh quyền kiểm soát kênh/thiết bị được liên kết, không chỉ đơn thuần chứng minh một chuỗi số đã được gửi đi.

### 2.1. Hai kênh và ba đối tượng

~~~mermaid
flowchart LR
    U["Người dùng"] -->|"1. Mật khẩu hoặc yêu cầu đăng nhập"| P["Kênh chính: website / ứng dụng"]
    P --> V["Verifier / hệ thống xác thực"]
    V -->|"2. Sinh mã và gọi nhà cung cấp gửi tin"| G["SMS gateway / voice provider"]
    G -->|"3. SMS hoặc cuộc gọi PSTN"| D["Số/thiết bị đã đăng ký"]
    D -->|"4. Người dùng xem hoặc nghe mã"| U
    U -->|"5. Nhập mã vào phiên chính"| P
    V -->|"6. Kiểm tra mã + trạng thái"| P
~~~

Các thực thể có trách nhiệm khác nhau:

| Thành phần | Vai trò | Điều không được suy luận |
|---|---|---|
| **Verifier** | Tạo mã, xác định tài khoản/yêu cầu, kiểm tra và tiêu thụ mã | Gửi mã thành công đồng nghĩa người đúng nhận |
| **Nhà cung cấp SMS/voice** | Chuyển thông điệp qua hạ tầng viễn thông | Báo `delivered` đồng nghĩa người sở hữu tài khoản đã xem |
| **Nhà mạng/số điện thoại** | Định tuyến tới thuê bao hoặc điểm cuối hiện tại | Số vẫn do cùng một người kiểm soát suốt thời gian |
| **Thiết bị nhận** | Hiển thị SMS hoặc nhận cuộc gọi | Thiết bị sạch malware và chỉ người hợp lệ truy cập |
| **Người dùng** | Chuyển mã sang phiên đăng nhập | Mã được nhập vào đúng website, đúng phiên, đúng giao dịch |

**Số điện thoại là địa chỉ liên lạc, không phải danh tính bất biến.** SIM có thể bị đổi, số có thể được chuyển nhà mạng, hủy và cấp lại, hoặc cuộc gọi có thể được chuyển tiếp.

### 2.2. Mã SMS/voice khác TOTP trong ứng dụng

| Tiêu chí | SMS/voice OTP | TOTP từ ứng dụng xác thực |
|---|---|---|
| Ai sinh mã? | Verifier/server, thường ngẫu nhiên cho từng yêu cầu | Ứng dụng và verifier tính từ shared secret + thời gian |
| Phụ thuộc chuyển phát lúc đăng nhập? | **Có**: cần nhận SMS/cuộc gọi | **Không**: có thể tạo offline khi đồng hồ đúng |
| Rủi ro nổi bật | SIM swap, chuyển số, chặn SMS/thoại, sự cố nhà mạng | Lộ seed, đồng bộ seed, phishing relay |
| Có dùng số điện thoại? | Thông thường có | Không bắt buộc |
| Chống phishing nếu người dùng nhập mã tay? | **Không** | **Không** |
| Là MFA chỉ vì có mã? | **Không tự động** | **Không tự động** |

Một mã được gửi qua tin nhắn không nhất thiết là HOTP hay TOTP. Ngược lại, một ứng dụng có khả năng nhận thông báo qua mạng cũng không đồng nghĩa nó đang dùng SMS OTP.

## 3. Quy trình xác thực bằng SMS từng bước

Giả sử tài khoản đã liên kết một số điện thoại theo quy trình hợp lệ và người dùng đang hoàn tất đăng nhập.

1. Người dùng gửi yêu cầu đăng nhập tới **website/ứng dụng thật** qua kết nối được bảo vệ.
2. Verifier tạo một **yêu cầu xác thực có trạng thái** và mã ngẫu nhiên ngắn hạn bằng bộ sinh ngẫu nhiên mật mã.
3. Hệ thống chọn **số điện thoại đã đăng ký** với tài khoản; không lấy một số tùy ý vừa được nhập trên màn hình đăng nhập để tránh biến việc gửi mã thành bước đổi authenticator.
4. Dịch vụ chuyển thông điệp đến nhà cung cấp SMS; nhà mạng định tuyến tới thiết bị đang kiểm soát số.
5. Người dùng nhận mã, đối chiếu ngữ cảnh rồi nhập mã vào **phiên đăng nhập gốc**.
6. Verifier đối chiếu đúng tài khoản, yêu cầu, mã, thời hạn, trạng thái chưa sử dụng và giới hạn số lần thử.
7. Nếu hợp lệ, verifier **đánh dấu mã đã tiêu thụ** rồi hoàn tất xác thực; nếu không, từ chối và áp dụng kiểm soát tương ứng.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as Verifier
    participant S as SMS gateway / PSTN
    participant D as Điện thoại nhận
    U->>V: Yêu cầu đăng nhập hợp lệ
    V->>V: Sinh mã ngẫu nhiên + yêu cầu có hạn
    V->>S: Yêu cầu gửi SMS tới số đã liên kết
    S->>D: Phát tin nhắn
    D-->>U: Hiển thị OTP
    U->>V: Nhập OTP trong phiên chính
    V->>V: Kiểm tra mã + tài khoản + expiry + retry + single-use
    alt Hợp lệ và chưa dùng
       V->>V: Tiêu thụ mã nguyên tử
       V-->>U: Xác thực hoàn tất
    else Không hợp lệ / hết hạn
       V-->>U: Từ chối an toàn
    end
~~~

### 3.1. SMS gateway là bên vận chuyển, không phải verifier

Nhà cung cấp SMS có thể cho biết thông điệp đã được **chấp nhận vào hàng đợi**, **chuyển tới nhà mạng**, **phát tới thiết bị** hoặc **không phát thành công**. Các trạng thái này phục vụ điều phối và chẩn đoán; **không thay thế việc người dùng chứng minh kiểm soát mã**.

Ngược lại, việc verifier đánh dấu mã đã dùng **không phụ thuộc** vào tin nhắn đã được xác nhận “read”. Nhiều cơ chế SMS không có bằng chứng đáng tin rằng người hợp lệ đã thực sự đọc nội dung.

### 3.2. Mẫu tin nhắn rõ mục đích

~~~text
[Dịch vụ Ví dụ] Mã đăng nhập: 482731.
Chỉ nhập mã vào ứng dụng/trang chính thức khi bạn đang tự đăng nhập.
Không chia sẻ mã cho bất kỳ ai, kể cả người tự xưng là nhân viên hỗ trợ.
~~~

Mã `482731` là **mã giả phục vụ minh họa**. Nội dung tốt nên ngắn, nêu **mục đích**, tránh đường link lạ và tránh yêu cầu người dùng phản hồi mã qua tin nhắn khác hoặc cuộc gọi. Với giao dịch nhạy cảm, có thể thông báo loại hành động/giá trị ở dạng phù hợp để người dùng nhận biết yêu cầu bất thường, nhưng **việc ghi mô tả giao dịch vào SMS không tạo ràng buộc mật mã** giữa OTP và giao dịch.

**Không dựa tuyệt đối vào sender name.** Tên thương hiệu/SMS sender ID có thể bị giả mạo hoặc gây nhầm lẫn tùy hệ thống nhà mạng và tuyến gửi. Nội dung gửi không thể thay thế việc người dùng xác định đang ở đúng ứng dụng hoặc domain.

## 4. OTP qua cuộc gọi thoại hoạt động như thế nào?

Khi dùng **voice OTP**, verifier phát hành một mã ngắn hạn rồi yêu cầu hệ thống thoại tự động gọi tới số đã đăng ký. Tổng đài đọc mã bằng lời hoặc bằng công nghệ chuyển văn bản thành giọng nói. Người dùng nghe mã và nhập vào phiên chính.

### 4.1. Luồng cuộc gọi tự động

~~~text
1. Người dùng chọn phương thức nhận mã qua cuộc gọi.
2. Verifier tạo mã và yêu cầu xác thực có thời hạn.
3. Dịch vụ voice gọi số đã đăng ký qua kênh được phép.
4. Người nhận bắt máy và nghe: "Mã đăng nhập của bạn là ..."
5. Người nhận nhập mã vào giao diện ban đầu.
6. Verifier kiểm tra single-use, hạn dùng và giới hạn thử.
~~~

**Voice OTP không cần nhân viên thật đọc mã.** Nếu nhân viên hỗ trợ có thể tùy ý xem/đọc mã của khách hàng, hệ thống tăng nguy cơ lộ bí mật và lạm dụng đặc quyền. Thiết kế cần tách nhiệm vụ của nhân viên hỗ trợ khỏi bí mật xác thực.

### 4.2. Những rủi ro riêng của thoại

- **Chuyển tiếp cuộc gọi:** cuộc gọi có thể được định tuyến sang một số khác do người dùng hoặc kẻ tấn công cấu hình.
- **Voicemail:** hộp thư thoại có thể được truy cập qua PIN yếu, tính năng truy cập từ xa, dịch vụ chuyển lời thoại thành văn bản hoặc thiết bị dùng chung.
- **Caller ID spoofing:** hiển thị tên/số gọi đến không chứng minh người gọi là nhà cung cấp thật.
- **Vishing:** kẻ gian có thể lừa người dùng đọc mã, hoặc tự động tạo yêu cầu OTP rồi gọi giải thích sai mục đích.
- **Nghe lén/lộ thông tin:** mã được đọc thành tiếng, có thể bị người xung quanh nghe thấy hoặc hệ thống ghi âm lưu lại.
- **Chặn cuộc gọi/không tương thích:** tổng đài, thiết bị chống spam, điện thoại chung, số doanh nghiệp, chuyển máy nhánh hoặc vùng sóng yếu khiến mã không đến đúng người.

**Không nên coi cuộc gọi thoại an toàn hơn SMS chỉ vì người dùng phải nhấc máy.** Nó có thể phục vụ khả năng tiếp cận tốt hơn trong một số trường hợp, nhưng vẫn phụ thuộc PSTN và các đường chuyển tiếp cuộc gọi.

### 4.3. Nhận cuộc gọi thật khác xác minh nhân viên hỗ trợ

Một cuộc gọi có thể **thật sự được hệ thống gửi** vì kẻ tấn công đã bắt đầu đăng nhập bằng tên tài khoản của nạn nhân. Nếu người gọi sau đó yêu cầu nạn nhân đọc lại mã, mã vẫn đang phục vụ yêu cầu của **kẻ tấn công**.

Nguyên tắc dễ nhớ: **mã xác thực không được đọc cho nhân viên hỗ trợ, người gọi lạ hoặc chatbot**. Chỉ nhập mã trong một quy trình mà chính người dùng đã chủ động bắt đầu, trên kênh chính đã được kiểm tra. Nếu không tự yêu cầu đăng nhập, cần bỏ qua thông điệp và kiểm tra tài khoản qua kênh chính thức.

## 5. Những rủi ro chung của SMS và cuộc gọi

Các rủi ro có thể được phân nhóm theo **kẻ kiểm soát thông điệp**, **kẻ chiếm số điện thoại**, **kẻ lừa người dùng** và **lỗ hổng ở verifier**.

| Mối đe dọa | Đường xảy ra ở mức khái niệm | Tác động | Kiểm soát ưu tiên |
|---|---|---|---|
| **SIM swap/SIM reissue** | Số thuê bao được cấp sang SIM do bên khác kiểm soát | Mã đến sai người | Thẩm định thay SIM/số; tín hiệu nhà mạng; xác thực thay authenticator |
| **Number porting** | Số bị chuyển sang nhà mạng/thuê bao khác ngoài ý muốn | Chuyển tuyến SMS/voice | Giám sát porting và trì hoãn thao tác nhạy cảm khi rủi ro cao |
| **Tái cấp số (recycling)** | Số cũ bị bỏ và gán cho chủ thuê bao mới | Chủ mới nhận mã | Rà soát ràng buộc số; phương thức thay thế và cập nhật authenticator |
| **SMS interception** | Bên trung gian/hệ thống thiết bị đọc được SMS | Mã bị lộ | Không coi PSTN là kênh mã hóa đầu cuối; nâng cấp phương thức |
| **SMS-reading malware** | Phần mềm độc hại xem tin nhắn hoặc thông báo | Mã bị đánh cắp | Bảo vệ thiết bị, hạn chế quyền ứng dụng, phương thức chống phishing |
| **Call forwarding/voicemail takeover** | Cuộc gọi bị chuyển tiếp hoặc hộp thư thoại bị chiếm | Mã thoại bị lộ | Kiểm soát chuyển tiếp; không phát mã vào voicemail không tin cậy |
| **Phishing/AiTM** | Trang giả nhận rồi chuyển tiếp mã theo thời gian thực | Chiếm phiên ngay lần sử dụng đầu | FIDO2/WebAuthn hoặc phương thức chống phishing |
| **Vishing/mạo danh hỗ trợ** | Nạn nhân bị thuyết phục đọc mã | Kẻ gian hoàn tất đăng nhập | Thông điệp rõ mục đích; không bao giờ hỏi mã; quy trình hỗ trợ an toàn |
| **MFA fatigue/SMS flooding** | Gửi liên tục mã/yêu cầu để làm phiền | Người dùng mất cảnh giác, chi phí, DoS | Rate limit gửi mã và phát hiện bất thường |
| **Brute force OTP** | Thử nhiều mã ngắn | Đoán được mã hợp lệ | Throttling theo tài khoản, expiry, số lần thử có giới hạn |
| **Replay/race** | Dùng lại một mã trên nhiều phiên/nút backend | Mã được chấp nhận nhiều lần | Single-use atomic, khóa trạng thái giao dịch |
| **Recovery bypass** | Hỗ trợ cho đổi số/vô hiệu hóa MFA quá dễ | Vô hiệu hóa cả kênh chính mạnh | Binding/recovery có kiểm soát và audit |

### 5.1. SIM swap không phải lỗi của phép sinh mã

Trong sự cố SIM swap, bản thân mã OTP có thể được tạo **đúng chuẩn** và chỉ được dùng **một lần**. Vấn đề là hệ thống gửi mã đến một số mà **quyền kiểm soát thuê bao đã bị chuyển**. Vì vậy việc tăng độ dài OTP từ sáu lên tám chữ số không giải quyết nguyên nhân cốt lõi.

### 5.2. Phishing relay không phải lỗi “mã đã dùng lại”

Trong phishing thời gian thực, kẻ gian có thể dùng mã **trước người dùng thật**. Verifier vẫn thực hiện đúng quy tắc single-use: nó chấp nhận **một lần đầu tiên**, nhưng lần ấy thuộc phiên do kẻ gian khởi tạo. SMS và voice OOB **không chống phishing theo định nghĩa NIST**.

### 5.3. “Số điện thoại đã được xác minh” có thể đã lỗi thời

Một số đã được xác minh năm trước không chứng minh rằng cùng người hiện còn sở hữu số hôm nay. Tài khoản cần hỗ trợ cập nhật thông tin, phát hiện thay đổi bất thường và bảo đảm **không cho người ngoài đổi authenticator bằng quy trình yếu hơn chính authenticator đang bảo vệ**.

## 6. NIST SP 800-63B-4 nhìn nhận SMS và voice như thế nào?

**NIST SP 800-63B-4 (ấn bản cuối tháng 7/2025)** phân loại xác thực ngoài băng qua mạng điện thoại công cộng **PSTN** (SMS và cuộc gọi thoại) là **restricted authenticator**. “Bị hạn chế” **không đồng nghĩa bị cấm tuyệt đối**; nó đòi đánh giá, chấp nhận và quản lý rủi ro theo các điều kiện chuẩn tắc.

NIST là một **khung tham chiếu kỹ thuật**; việc các yêu cầu `SHALL` có bắt buộc về pháp lý đối với một tổ chức cụ thể hay không phụ thuộc phạm vi áp dụng. Khi thiết kế hệ thống, không được nhầm “có thể dùng trong một số tình huống” với “phương thức ưu tiên cho mọi mức rủi ro”.

### 6.1. Các điều kiện cốt lõi của xác thực OOB

| Điều kiện theo NIST | Ý nghĩa với SMS/voice |
|---|---|
| Thiết bị/kênh phụ phải được xác thực theo phương thức cho phép | Không chỉ gửi mã tới một số vừa nhập mà không có binding |
| Mã ngẫu nhiên **ít nhất sáu chữ số thập phân** hoặc tương đương | Không dùng mã dễ đoán từ thời gian, số thứ tự hoặc mẫu cố định |
| Toàn bộ lượt xác thực OOB phải hoàn thành trong **không quá 10 phút** | 10 phút là **giới hạn tối đa**, không phải thời gian mặc định nên đặt |
| Mã chỉ được chấp nhận **một lần** trong thời hạn | Replay/race cùng mã phải bị chặn |
| Mã có entropy **dưới 64 bit** phải có giới hạn số lần thử theo tài khoản | OTP 6 chữ số thuộc nhóm phải throttling |
| Cấp mã mới **không reset** số lần thử sai | Resend không phải cách vượt rate limit |
| Thay số điện thoại đã đăng ký là **binding authenticator mới** | Cần quy trình xác thực và audit tương ứng |
| Verifier **phải cung cấp các loại authenticator thay thế** cho người dùng PSTN | Không khóa người dùng vào phương thức bị hạn chế |
| Nên xét dấu hiệu SIM change, device swap, number porting, bất thường | Tín hiệu rủi ro giúp quyết định có dùng PSTN trong lượt đó |

Nguồn: NIST SP 800-63B-4, mục **3.1.3.1–3.1.3.3** và **3.2.9**. Với phương thức restricted, còn có yêu cầu thông báo rủi ro, đưa ra lựa chọn không bị hạn chế và có lộ trình thay thế phù hợp.

### 6.2. Những điều thường bị diễn giải sai

**“SMS bị NIST cấm hoàn toàn.”** Không chính xác. SMS/voice qua PSTN bị **restricted**, có thể được chấp nhận sau khi đánh giá rủi ro và đáp ứng những yêu cầu liên quan. Tuy nhiên trong tình huống rủi ro không thể chấp nhận, tổ chức phải chọn phương thức khác.

**“Mã SMS sáu số đáp ứng NIST nên đã đủ AAL2.”** Không chính xác. Độ dài mã chỉ là **một** điều kiện. Để xác nhận AAL2 còn cần đánh giá toàn bộ yếu tố xác thực, verifier, kênh, replay, throttling, phiên, binding, recovery và lựa chọn chống phishing.

**“AAL2 buộc mọi lượt đăng nhập phải dùng SMS/voice.”** Sai. NIST yêu cầu có **lựa chọn chống phishing** ở AAL2, còn SMS/voice không chống phishing và là phương thức bị hạn chế. Chính sách nội bộ có thể quy định mạnh hơn theo rủi ro.

**“Email OTP tương tự SMS nên cũng được xem là OOB.”** Không theo NIST SP 800-63B-4: **email không được dùng làm out-of-band authentication**; mã xác minh email hay mã khôi phục là mục đích khác và cần phân loại riêng.

### 6.3. PSTN và dịch vụ thoại Internet không đồng nhất

**Voice OTP qua số PSTN** thuộc phạm vi đánh giá kênh điện thoại của NIST. Nhưng một cuộc gọi ứng dụng qua Internet, hộp thư thoại ảo hoặc số VoIP chuyển tiếp không tự đáp ứng điều kiện xác thực **một thiết bị OOB cụ thể**. Cần đánh giá bản chất kênh, phương thức nhận diện authenticator và những tùy chọn được NIST cho phép, thay vì suy luận “nghe thấy mã” là đủ.

Nếu kênh thoại bị chuyển tiếp đến nhiều điểm cuối mà verifier không thể tin ai đang kiểm soát, rủi ro sở hữu thiết bị cần được xem xét lại.

## 7. Thiết kế verifier an toàn: các kiểm soát kỹ thuật

Một hệ thống tốt cần quản lý cả **đăng ký số**, **phát hành mã**, **đối chiếu mã** và **trạng thái phiên**.

### 7.1. Vòng đời một mã được phát hành

~~~text
Bắt đầu yêu cầu xác thực:
  - Xác định tài khoản và authenticator đã liên kết.
  - Kiểm tra số lần gửi/số lần nhập sai, tín hiệu SIM/number change.
  - Sinh mã ngẫu nhiên mật mã cho một yêu cầu có định danh.
  - Lưu trạng thái xác minh mã trong vùng được bảo vệ.
  - Gửi qua SMS hoặc cuộc gọi đúng số đã đăng ký.
  - Ấn định thời hạn và giới hạn thử.

Khi người dùng nhập mã:
  - Kiểm tra tài khoản, request/session, thời hạn và ngân sách thử.
  - Kiểm tra mã còn hợp lệ, chưa từng được chấp nhận.
  - Tiêu thụ mã theo thao tác nguyên tử trên kho trạng thái.
  - Chỉ sau đó mới tạo/nâng mức phiên xác thực.
  - Ghi audit sự kiện, không ghi nguyên mã.
~~~

Đây là **mô tả kiến trúc**, không phải công thức triển khai tự động. Tính nguyên tử của bước “chưa dùng → đã dùng” đặc biệt quan trọng khi dịch vụ có nhiều máy chủ hoặc người dùng nhấn xác nhận nhiều lần.

### 7.2. Phát hành lại mã (resend) phải có chính sách rõ

Hai thiết kế thường gặp:

- **Vô hiệu hóa mã cũ khi cấp mã mới:** giảm số mã đồng thời hợp lệ, nhưng tin nhắn đến không đúng thứ tự có thể khiến người dùng nhập nhầm.
- **Cho phép một số mã còn hợp lệ trong cửa sổ giới hạn:** dễ dùng hơn khi nhà mạng trễ, nhưng tăng số ứng viên có thể bị đoán hoặc bị sử dụng.

Không có một lựa chọn duy nhất cho mọi hệ thống; cần đánh giá rủi ro, thiết kế thông báo dễ hiểu và kiểm thử. Bất kể chọn cách nào, **yêu cầu mã mới không được làm mới ngân sách thử sai** theo NIST.

### 7.3. Tách chống spam gửi mã và chống brute force nhập mã

| Hạn chế | Áp dụng ở đâu? | Ví dụ hậu quả nếu thiếu |
|---|---|---|
| **Send rate limit** | Số yêu cầu gửi SMS/voice theo tài khoản, thiết bị, IP hoặc dấu hiệu abuse | SMS bombing, voice flooding, chi phí, làm phiền |
| **Verify rate limit** | Số lần **đoán mã** sai theo tài khoản/authenticator | Brute force sáu chữ số |
| **Expiry** | Yêu cầu và mã có hạn | Mã đến muộn vẫn dùng được quá lâu |
| **Single-use** | Trạng thái đã tiêu thụ, kể cả giữa nhiều backend | Cùng mã đăng nhập được hai phiên |
| **Context binding** | Yêu cầu/tài khoản/phiên gốc | Mã của tài khoản A bị thử vào tài khoản B hoặc request khác |
| **Risk-based controls** | Dấu hiệu SIM swap, porting, thay số và bất thường | Mã được gửi tới số vừa bị chiếm |

Rate limit không nên chỉ đặt trên IP: nhiều người dùng thật có thể dùng chung NAT, còn kẻ tấn công có thể thay IP. Hệ thống cần cân bằng bảo vệ, tránh khóa tài khoản do kẻ khác cố tình nhập sai, và có cơ chế giải quyết cho người dùng hợp lệ.

### 7.4. Không để nhà cung cấp thông điệp trở thành nguồn lộ OTP

Hệ thống gửi mã có thể có API request logs, debug logs, dashboards, webhook trạng thái, bảng phân tích và nhân viên hỗ trợ. Cần:

- Chỉ cấp token gửi tin theo **quyền tối thiểu** và xoay định kỳ.
- Tránh đưa OTP vào URL query, tên tài nguyên, metadata analytics hoặc log dài hạn.
- Phân quyền xem message content, không cho mọi operator đọc mã đang còn hiệu lực.
- Thiết lập retention, xóa dữ liệu và bảo vệ dữ liệu số điện thoại theo pháp luật/chính sách áp dụng.
- Xác nhận bên cung cấp chuyển phát có hợp đồng xử lý dữ liệu và kiểm soát truy cập phù hợp.
- Tách thông tin **delivery status** khỏi kết quả **authentication success**.

Kể cả khi mã OTP chỉ sống ít phút, việc lưu lại hàng triệu số điện thoại, thời điểm đăng nhập và lịch sử gửi tin vẫn tạo ra dữ liệu cá nhân nhạy cảm về hành vi.

## 8. Đăng ký, thay số và khôi phục: điểm quyết định mức bảo vệ thật

Một quá trình đăng nhập có thể yêu cầu password + SMS OTP, nhưng nếu nhân viên hỗ trợ được phép thay số sau khi nghe tên và ngày sinh thì **đường hồi phục yếu** có thể vô hiệu hóa MFA chính.

### 8.1. Đăng ký số lần đầu

Quy trình tối thiểu cần xem xét:

1. Xác thực người đang yêu cầu đăng ký theo mức phù hợp với tài khoản và rủi ro.
2. Yêu cầu cung cấp số qua quy trình có kiểm soát, với định dạng quốc tế và tránh trùng/sai do thao tác.
3. Gửi mã xác minh quyền nhận tới số đó; **việc chứng minh nhận mã không tự xác minh danh tính pháp lý người dùng**.
4. Chỉ liên kết số sau khi mã hợp lệ, còn hạn và chưa sử dụng.
5. Thông báo về việc đăng ký authenticator và phương án dự phòng phù hợp.

Nếu số thuộc thuê bao dùng chung, tổng đài nội bộ hoặc có call forwarding, cần đánh giá rủi ro và chính sách chấp nhận của dịch vụ; không tự xem nó tương đương thiết bị cá nhân chỉ vì mã đến.

### 8.2. Thay số là thay authenticator, không phải cập nhật hồ sơ thông thường

~~~mermaid
flowchart TD
    A["Yêu cầu thay số nhận OTP"] --> B{"Đã xác thực đủ để thay authenticator?"}
    B -->|Không| C["Chặn hoặc đưa vào recovery được phê duyệt"]
    B -->|Có| D["Đánh giá rủi ro: thiết bị/SIM/number porting"]
    D --> E["Xác minh số mới qua kênh thích hợp"]
    E --> F["Ghi audit, thông báo, áp dụng kiểm soát bổ sung"]
    F --> G["Liên kết số mới; thu hồi số cũ theo policy"]
~~~

**Đừng lấy “nhận được mã ở số mới” làm bằng chứng duy nhất rằng người yêu cầu có quyền thay authenticator của tài khoản.** Điều đó chỉ chứng minh ai đó kiểm soát điểm nhận mới tại thời điểm kiểm tra.

Với tài khoản có quyền cao, có thể cần xác thực lại bằng yếu tố mạnh khác, trì hoãn thay đổi, xác minh bổ sung hoặc phê duyệt theo chính sách. Cần cơ chế dành cho người mất số thật nhưng không được mở đường vòng tùy ý cho nhân viên hỗ trợ.

### 8.3. Đường khôi phục an toàn

Những trường hợp phải thiết kế trước:

- Mất SIM, mất điện thoại hoặc số đã bị hủy.
- Ở nước ngoài không nhận SMS/voice, roaming bị chặn.
- Không thể nghe thoại do khiếm thính hoặc không thể nhập mã do hạn chế vận động.
- Số bị nhà mạng chuyển cho người khác.
- Thiết bị có nguy cơ bị lộ mã, nhưng người dùng vẫn còn một authenticator khác.

Có thể hỗ trợ **authenticator dự phòng độc lập**, phương thức chống phishing, mã khôi phục được cấp và bảo vệ đúng cách, hoặc quy trình recovery đã định nghĩa. Các phương án đó cần đạt mức bảo vệ phù hợp, **không** chỉ là “nhân viên support bấm bỏ MFA”.

## 9. Trải nghiệm người dùng và khả năng tiếp cận

Phương thức an toàn về mặt giao thức nhưng không sử dụng được trong thực tế dễ khiến người dùng tìm cách đi vòng. Vì vậy cần thiết kế cho những tình huống:

| Khó khăn của người dùng | Hướng xử lý thích hợp |
|---|---|
| Điện thoại mất sóng hoặc SMS đến trễ | Thông báo trạng thái rõ, resend có giới hạn, có authenticator khác |
| Không nghe được mã qua điện thoại | Không coi voice là lựa chọn dự phòng duy nhất; hỗ trợ phương thức khác |
| Người dùng thị lực hạn chế | Nội dung/tương tác tương thích công cụ trợ năng, không chỉ hiển thị mã nhỏ |
| Không sở hữu smartphone | Cân nhắc khóa bảo mật hoặc phương thức không cần smartphone |
| Thiết bị dùng chung/thuê bao gia đình | Xem xét quyền riêng tư, người có thể đọc SMS/nghe cuộc gọi |
| Roaming, đổi SIM hoặc chuyển mạng | Có phương án xác thực khác để tránh khóa tài khoản |
| Nhiều mã đến không theo thứ tự | Thông báo chính xác mã còn hiệu lực, không tạo nhầm lẫn |
| Bị gọi hoặc nhắn dồn dập | Chặn gửi quá mức, thông báo đáng tin và hỗ trợ báo cáo lạm dụng |

Không khuyến nghị người dùng chuyển qua SMS/voice yếu hơn **chỉ vì giao diện WebAuthn/passkey hiện tại khó sử dụng**. Nên cải thiện khả năng tiếp cận của phương thức mạnh và cung cấp lựa chọn phù hợp, đã được đánh giá.

### 9.1. Nội dung cảnh báo dễ hiểu

**Nên:** “Mã này chỉ dành cho lần đăng nhập bạn vừa yêu cầu. Nếu không đăng nhập, không dùng và không chia sẻ mã.”

**Không nên:** “Nhân viên hỗ trợ có thể hỏi mã để xác minh”, “Đọc mã cho cuộc gọi đến” hoặc chèn một link không rõ nguồn vào tin nhắn.

Cảnh báo chỉ là một lớp hỗ trợ con người. Nó **không thay thế** phishing-resistant authentication; nạn nhân vẫn có thể bị lừa khi website giả mạo xuất hiện hợp lý.

## 10. Chọn phương thức theo mức độ rủi ro

SMS và voice có thể là bước cải thiện so với **chỉ mật khẩu**, nhưng không nên là mức bảo vệ mặc định cho mọi hành động nhạy cảm.

| Bối cảnh | Đánh giá SMS/voice OTP | Hướng thiết kế |
|---|---|---|
| Tài khoản phổ thông đang chuyển từ password-only | Có thể giảm rủi ro chỉ lộ mật khẩu khi kênh vẫn do người dùng kiểm soát | Chấp nhận có điều kiện, khuyến khích đăng ký phương thức không restricted |
| Người dùng cần phương án dự phòng vì khó tiếp cận ứng dụng xác thực | Voice/SMS có thể giúp một số nhóm | Cung cấp nhiều lựa chọn thực sự dùng được, không hạ cấp vô điều kiện |
| Dữ liệu cá nhân nhạy cảm, thay đổi email/số điện thoại | Rủi ro chiếm tài khoản và recovery đáng kể | Yêu cầu xác thực phù hợp, giám sát thay authenticator |
| Nhân viên quản trị hoặc người có quyền thay MFA người khác | PSTN dễ tạo đường tấn công rộng | Ưu tiên xác thực chống phishing và quản trị đặc quyền |
| Hành động giá trị cao như thay tài khoản nhận tiền | SMS/voice có thể bị relay và không ràng buộc giao dịch | Xem xét step-up chống phishing, kiểm soát giao dịch và phê duyệt |
| Khu vực sóng yếu hoặc thuê bao không ổn định | Phụ thuộc hạ tầng nhà mạng | Cho phương án khác độc lập kênh điện thoại |
| Người dùng mới chỉ xác minh số để liên hệ | Việc nhận OTP chứng minh tạm thời quyền nhận tin | **Không** tự nâng mức IAL/AAL chỉ vì số đã xác minh |

**Không có quy tắc “SMS luôn bị cấm” hoặc “SMS đủ cho mọi sản phẩm”.** Phải xuất phát từ thiệt hại nếu giả mạo, đối tượng người dùng, yêu cầu tiêu chuẩn và pháp luật cụ thể.

### 10.1. Các lựa chọn thường mạnh hơn đối với phishing

- **Passkey/WebAuthn có user verification**, triển khai đúng với domain/RP ID, có thể cung cấp xác thực chống phishing và phù hợp AAL2 khi các điều kiện khác đáp ứng.
- **Khóa bảo mật phần cứng** với đặc tính khóa/activation phù hợp cho các yêu cầu cao; muốn xác nhận AAL3 còn cần bằng chứng non-exportability và yêu cầu chuẩn tắc bổ sung.
- **Ứng dụng authenticator tạo TOTP** có thể tránh phụ thuộc PSTN nhưng **vẫn không chống phishing** khi người dùng nhập mã tay.
- **OOB qua ứng dụng riêng** có thể giảm một số rủi ro PSTN, nhưng cơ chế approve không ràng buộc với yêu cầu thật vẫn có nguy cơ MFA fatigue, và không tự được xem là phishing-resistant.

Phương thức nào cũng phải có đăng ký, thu hồi, khôi phục và chính sách phiên đủ mạnh. Chỉ thay giao diện OTP không thể sửa lỗ hổng authorization hoặc session hijacking.

## 11. Kiểm thử chấp nhận và giám sát

Một hệ thống gửi mã thành công chưa thể coi là hệ thống xác thực đúng. Cần thử **cả đường thành công, thất bại, đồng thời và khôi phục**.

### 11.1. Ma trận kiểm thử

| Mã | Tình huống trong môi trường thử | Kết quả mong đợi |
|---|---|---|
| T01 | Tài khoản đã đăng ký số hợp lệ, yêu cầu SMS OTP và nhập đúng mã | Hoàn tất duy nhất yêu cầu hợp lệ |
| T02 | Chọn voice OTP trên số được liên kết đúng | Mã được đọc đúng kênh, verifier kiểm tra đầy đủ |
| T03 | Nhập mã hết hạn | Từ chối, không kéo dài vô điều kiện |
| T04 | Nhập lại mã đã được chấp nhận | Từ chối ngay cả khi chưa hết thời gian |
| T05 | Hai request đồng thời cùng mã ở hai backend | Tối đa một request được chấp nhận |
| T06 | Nhập nhiều mã sai | Bị throttling theo chính sách, có audit |
| T07 | Liên tục yêu cầu resend | Giới hạn gửi; **không reset** bộ đếm verify failures |
| T08 | Mã tài khoản A được thử trên tài khoản B | Từ chối |
| T09 | SMS gateway trả `delivered` nhưng mã sai | **Không** xác thực dựa trên trạng thái phát tin |
| T10 | Tin nhắn/voice đến muộn hoặc không đến | Thông báo rõ và phương thức khác an toàn |
| T11 | Số bị thay mà không có đủ xác thực | Chặn và đưa vào quy trình recovery |
| T12 | Có chỉ báo SIM swap/number porting gần đây | Kích hoạt đánh giá rủi ro và hạn chế phù hợp |
| T13 | Số có chuyển tiếp cuộc gọi/voicemail không được kiểm soát | Đánh giá kênh nhận, không giả định chỉ chủ tài khoản nghe |
| T14 | Người dùng nhập mã qua trang giả trong mô phỏng an toàn | Không được tuyên bố SMS/voice phishing-resistant |
| T15 | Người dùng từ chối nhận SMS/không có số điện thoại | Có authenticator thay thế theo chính sách |
| T16 | Nhân viên hỗ trợ cố xem OTP đang còn hạn | Bị chặn bởi phân quyền/logging |
| T17 | Khôi phục tài khoản đặc quyền chỉ bằng cuộc gọi khai báo thông tin cá nhân | Từ chối đường hạ cấp |
| T18 | Thao tác có AAL yêu cầu cao nhưng phiên chỉ dùng SMS OTP | Không tự gán AAL cao; yêu cầu phương thức đủ điều kiện |

Mọi thử nghiệm phải dùng **tài khoản/thuê bao thử được cho phép**. Không gây SMS flooding, gọi tự động hoặc thử đoán mã đối với số và dịch vụ của người không liên quan.

### 11.2. Những bằng chứng nên lưu

- Định nghĩa kênh và phương thức xác thực thiết bị OOB.
- Quy trình binding, thay số, thu hồi, mất thiết bị và cấp lại authenticator.
- Thông số sinh mã, độ dài, hạn sử dụng, send/verify rate limit, single-use.
- Cách các node verifier đồng bộ trạng thái và xử lý retry/race.
- Risk signals: SIM change, device change, number porting, hành vi bất thường.
- Chính sách thay thế phương thức PSTN bị hạn chế.
- Hợp đồng với SMS/voice provider, quyền truy cập nội dung và retention.
- Kết quả kiểm thử, phê duyệt rủi ro và thời hạn ngoại lệ.

**Log vận hành chỉ cần các sự kiện như `OTP_SENT`, `OTP_DELIVERY_FAILED`, `OTP_VERIFIED`, `OTP_REJECTED`, `PHONE_CHANGE_REQUESTED`**, cùng metadata tối thiểu đã được phân loại. Không ghi mã dùng thật, token, lời đọc OTP nguyên văn hoặc số điện thoại đầy đủ vào nơi không cần thiết.

## 12. Phản ứng khi nghi ngờ số điện thoại đã bị chiếm

Tình huống đáng báo động: người dùng đột ngột mất dịch vụ di động, nhận thông báo đổi SIM/chuyển số không yêu cầu hoặc thấy các phiên đăng nhập lạ.

Một quy trình ứng phó phù hợp:

1. **Hạn chế nguy cơ ngay:** chặn hoặc giới hạn hành động tài khoản có giá trị cao; dùng cơ chế hỗ trợ chính thức, không yêu cầu người dùng đọc OTP.
2. **Xác minh qua kênh độc lập đã được phê duyệt:** không chỉ gửi thêm mã tới chính số có thể đã bị chiếm.
3. **Liên hệ nhà mạng qua kênh chính thức** để xử lý SIM/porting, đồng thời phối hợp bộ phận an ninh khi có dấu hiệu gian lận.
4. **Thu hồi các phiên/thiết bị đáng nghi** và thay authenticator bị chiếm; đánh giá đổi mật khẩu nếu cũng có nguy cơ lộ.
5. **Rà soát audit trails:** thời điểm thay số/SIM, lần gửi/kiểm tra mã, phiên đăng nhập, thay phương thức khôi phục, thay quyền và giao dịch.
6. **Thông báo/khôi phục an toàn** cho người dùng và theo dõi rủi ro tiếp diễn, tránh tiết lộ thêm dữ liệu.
7. **Sửa nguyên nhân:** quy trình hỗ trợ, chấp nhận rủi ro PSTN, quyền truy cập hệ thống gửi mã và kiểm soát recovery.
8. **Rút kinh nghiệm:** bổ sung bài test, đào tạo và lựa chọn phương thức mạnh hơn.

Nếu chỉ **hủy OTP đã gửi** mà số đã thực sự bị chuyển cho kẻ khác, các OTP tương lai vẫn có thể bị nhận sai người. Phải xử lý **quyền kiểm soát authenticator và các phiên**, không chỉ một mã ngắn hạn.

## 13. Tình huống tự đánh giá

### Tình huống A — Mã đúng nhưng đến số đã đổi chủ

Một số di động từng thuộc khách hàng A nhưng đã bị hủy; sau thời gian dài, nhà mạng cấp cho người B. Ứng dụng vẫn gửi SMS OTP tới số cũ của A. B nhận được mã.

**Câu hỏi:** mã có sai thuật toán không? Rủi ro thuộc lớp nào? Điều gì cần thay đổi?

**Kết luận mong đợi:** mã có thể được sinh hoàn toàn đúng. Rủi ro nằm ở **ràng buộc số với người dùng đã lỗi thời**. Cần vòng đời số điện thoại, xác thực đổi số, phương án thay thế và không suy luận “nhận được OTP” đồng nghĩa “là khách hàng A”.

### Tình huống B — Gọi đến từ “ngân hàng” và yêu cầu đọc mã

Người dùng nhận cuộc gọi có caller ID giống tổng đài thật. Trong lúc nói chuyện, họ nhận SMS OTP do ngân hàng thật gửi và người gọi yêu cầu đọc lại.

**Câu hỏi:** caller ID có xác minh danh tính người gọi không? Có nên đọc mã khi không tự đăng nhập?

**Kết luận mong đợi:** **không**. Caller ID có thể bị giả hoặc gây nhầm; một mã OTP thật có thể phát sinh từ yêu cầu do kẻ khác khởi tạo. Không đọc mã; kết thúc cuộc gọi và kiểm tra qua kênh chính thức.

### Tình huống C — Khách hàng yêu cầu đổi số vì mất SIM

Nhân viên hỗ trợ chỉ hỏi tên, địa chỉ và ngày sinh trước khi thay số nhận OTP.

**Câu hỏi:** tại sao cách này có thể làm giảm mức bảo vệ của toàn bộ MFA?

**Kết luận mong đợi:** thông tin cá nhân có thể bị lộ, mua hoặc suy đoán; chúng không đủ thay thế authenticator. Thay số là **binding authenticator mới** và phải đi qua recovery có mức bảo vệ được phê duyệt, có audit.

### Tình huống D — SMS đến chậm nên xin gửi năm lần

Dịch vụ gửi năm mã mới, nhưng mỗi lần đều reset bộ đếm nhập sai. Người dùng nhận những tin cũ theo thứ tự đảo ngược.

**Câu hỏi:** hai lỗi thiết kế chính là gì?

**Kết luận mong đợi:** một là **resend làm reset thất bại**, trái yêu cầu NIST; hai là thiếu chính sách rõ về những mã còn hiệu lực và cách truyền đạt cho người dùng. Cần xác định mã hợp lệ, giới hạn gửi và xử lý delay có kiểm soát.

### Tình huống E — OTP thoại được ghi âm

Tổng đài để lại OTP trên voicemail và hệ thống hỗ trợ lưu toàn bộ file ghi âm cuộc gọi lâu dài, người không phụ trách cũng có thể truy cập.

**Câu hỏi:** “mã sẽ hết hạn sau vài phút” có giải quyết hết rủi ro không?

**Kết luận mong đợi:** không. Khi mã còn hiệu lực, hộp thư thoại/file ghi âm có thể bị truy cập; nội dung và lịch sử cuộc gọi còn chứa dữ liệu cá nhân. Cần review voicemail, call recording, quyền và retention; phương thức thoại có thể không phù hợp với một số số điện thoại.

## 14. Câu hỏi kiểm tra và tiêu chí hoàn thành

1. Vì sao mã SMS do dịch vụ sinh không phải là TOTP do ứng dụng tạo offline?
2. Trong OOB authentication, kênh chính và kênh phụ có trách nhiệm gì?
3. Vì sao trạng thái `delivered` của nhà cung cấp SMS không chứng minh người hợp lệ đã xác thực?
4. SIM swap, chuyển số và tái cấp số có điểm chung gì trong mô hình đe dọa?
5. Cuộc gọi có caller ID đúng tên thương hiệu có bảo đảm người gọi thật không?
6. Vì sao voicemail và call forwarding là vấn đề riêng của voice OTP?
7. Tại sao resend phải không reset bộ đếm thử sai?
8. Vì sao mã bị relay qua trang giả vẫn có thể được chấp nhận một lần?
9. NIST gọi SMS/voice PSTN là **restricted** nghĩa là gì? Có cấm hoàn toàn không?
10. Vì sao thay số nhận OTP phải được xem như **liên kết authenticator mới**?
11. Email code có phải là out-of-band authenticator được NIST cho phép cho đăng nhập không?
12. Vì sao mã sáu chữ số cần rate limit và single-use nguyên tử trên nhiều backend?
13. Hệ thống nên làm gì khi nhận tín hiệu SIM change/number porting?
14. Với tài khoản quản trị, tại sao WebAuthn/khóa bảo mật thường là lựa chọn thích hợp hơn OTP nhập tay?
15. Một chính sách SMS/voice tốt phải tính tới accessibility và tình huống không có sóng ra sao?

**Tiêu chí đạt:** người học mô tả được cơ chế SMS và cuộc gọi; hiểu kênh PSTN bị hạn chế theo NIST, phân biệt xác minh số với xác minh đúng người, nhận diện các rủi ro SIM/porting/voicemail/phishing; nêu được bảo vệ verifier, quy trình thay số/recovery và lựa chọn thay thế theo mức rủi ro.

## 15. Tổng kết và tài liệu tham khảo

**SMS OTP và voice OTP không yếu vì mã nhất thiết được tạo sai.** Điểm hạn chế lớn nằm ở **quyền kiểm soát số điện thoại và đường chuyển phát**, cùng nguy cơ người dùng bị lừa chuyển mã vào phiên không phải của mình. Mã ngẫu nhiên, hết hạn ngắn và chỉ dùng một lần là điều kiện cần, nhưng không thể sửa SIM swap, voicemail takeover hoặc phishing relay.

Quy trình tốt phải bảo vệ cả **đăng ký số, gửi mã, xác minh, thay số, khôi phục, phiên và giám sát**. Với NIST SP 800-63B-4, PSTN OOB là phương thức **bị hạn chế**, cần đánh giá rủi ro, cung cấp lựa chọn thay thế, xem tín hiệu SIM/porting và có lộ trình nâng cấp. Đối với quyền truy cập nhạy cảm, nên ưu tiên **xác thực chống phishing** thay vì coi thêm OTP điện thoại là giải pháp cuối cùng.

**Tài liệu chính thức để đối chiếu khi thiết kế:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): các mục 3.1.3, 3.1.3.3 (PSTN), 3.2.9 (restricted authenticators), số lần thử, hạn dùng và single-use.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 và lựa chọn chống phishing ở AAL2.
- [NIST — SP 800-63B-4 Final Publication, July 2025](https://csrc.nist.gov/pubs/sp/800/63/B/4/final): phiên bản chính thức và phạm vi áp dụng.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): quản lý thêm/thay authenticator và các quy trình khôi phục.
- [NIST SP 800-63B-4 — Threats and Security Considerations](https://pages.nist.gov/800-63-4/sp800-63b/security/): mối đe dọa xác thực và các biện pháp bảo vệ liên quan.
- [W3C — Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): phương thức mật mã ràng buộc RP/website có thể chống phishing khi triển khai đúng.

