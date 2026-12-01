# Giới hạn tần suất, khóa tạm thời và chống lạm dụng luồng MFA

## 1. Vì sao MFA vẫn cần giới hạn tần suất?

Xác thực đa yếu tố (Multi-Factor Authentication — **MFA**) bổ sung những bằng chứng xác thực thuộc các loại yếu tố khác nhau. Ví dụ, người dùng có thể đăng nhập bằng mật khẩu rồi xác nhận quyền kiểm soát ứng dụng tạo mã TOTP, hoặc dùng một authenticator mật mã yêu cầu PIN/sinh trắc cục bộ.

MFA giảm rủi ro do **chỉ một yếu tố bị lộ**, nhưng không làm cho các điểm xác minh trở nên miễn nhiễm với lạm dụng:

- Một đối tượng liên tục **đoán mã OTP ngắn** trong khoảng mã còn hiệu lực.
- Nhiều yêu cầu **gửi lại mã SMS/email** làm người dùng bị làm phiền hoặc khiến dịch vụ phát sinh chi phí.
- Các yêu cầu **push approval** được gửi dồn dập với hy vọng người dùng nhấn chấp thuận nhầm (*MFA fatigue/push bombing*).
- Những lần nhập sai cố ý khiến tài khoản hợp lệ bị **khóa liên tục**, tạo từ chối dịch vụ (Denial of Service — DoS).
- Một mã hoặc recovery code đã sử dụng bị **phát lại**, hoặc nhiều request cùng dùng mã trước khi trạng thái được ghi nhận.
- Luồng thêm authenticator, gỡ yếu tố hoặc khôi phục tài khoản bị gọi liên tục để tìm **đường vòng có mức xác thực thấp hơn**.

Vì vậy, thiết kế an toàn cần **rate limiting**, **throttling/backoff**, **temporary lockout**, chống phát lại, quan sát bất thường và quy trình phục hồi có kiểm soát. Những cơ chế này phải hạn chế kẻ lạm dụng **mà không cho phép người khác dễ dàng khóa tài khoản của người dùng hợp lệ**.

Bài thuộc chương **Thiết kế luồng xác thực an toàn** của module `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION`, nhằm **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Nội dung bàn về **an ninh xác thực tổng quát**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành, nhà cung cấp hay framework.

Sau bài học, bạn sẽ:

1. Phân biệt đoán OTP, replay, flooding, MFA fatigue và DoS bằng khóa tài khoản.
2. Thiết kế giới hạn theo **challenge, authenticator, tài khoản, nguồn yêu cầu và thao tác**.
3. Giải thích cách chọn cửa sổ giới hạn, thời gian chờ tăng dần và khóa tạm thời có thể khôi phục.
4. Thiết kế bộ đếm **nguyên tử, dùng chung nhiều máy chủ**, ngăn cả đua trạng thái và chia nhỏ lưu lượng để vượt hạn mức.
5. Chọn kiểm soát theo loại phương thức: TOTP, HOTP, SMS/email OTP, push, WebAuthn/FIDO2 và recovery codes.
6. Xử lý báo lỗi, ghi log, cảnh báo, bảo vệ quyền riêng tư và sự cố dịch vụ.
7. Kiểm thử giới hạn bằng tài khoản lab mà không gây gián đoạn hệ thống thực.

> **Nguyên tắc:** Giới hạn tần suất bảo vệ **quá trình xác minh và phát hành thử thách**; khóa tạm thời là **một biện pháp phản ứng**; còn MFA vẫn phải được xác minh đúng bằng chứng. Không được dùng tín hiệu IP, CAPTCHA hoặc “thiết bị quen” để thay yếu tố xác thực bắt buộc.

## 2. Phân loại rủi ro trước khi chọn giới hạn

| Kiểu lạm dụng | Hành vi quan sát | Tác động | Cơ chế phòng vệ chính |
| --- | --- | --- | --- |
| **Online OTP guessing** | Nhiều mã sai thử với cùng tài khoản/đợt xác minh | Tăng cơ hội đoán được mã còn hạn | Giới hạn số lần sai, hết hạn, khóa challenge/factor |
| **Password spraying/credential stuffing** | Thử đăng nhập trên nhiều tài khoản hoặc với thông tin lộ | Xâm nhập yếu tố đầu tiên, rồi gây tải tại MFA | Kiểm soát lớp đăng nhập đầu, giám sát theo nguồn và tập tài khoản |
| **Replay** | Dùng lại mã/challenge đã xác minh thành công | Một bằng chứng được chấp nhận nhiều lần | Tiêu thụ một lần bằng trạng thái nguyên tử |
| **MFA fatigue** | Liên tiếp gửi yêu cầu phê duyệt push | Người dùng chấp thuận nhầm | Hạn chế push, xác nhận có ngữ cảnh, number matching, phương thức chống phishing |
| **OTP delivery flooding** | Liên tục yêu cầu gửi lại SMS/email hoặc gọi thoại | Quấy rối, tốn phí, tăng nguy cơ lừa đảo | Giới hạn phát hành và gửi lại; một challenge có hiệu lực rõ ràng |
| **Lockout abuse / DoS** | Cố tình nhập sai để khóa tài khoản người khác | Người dùng thật không thể đăng nhập | Khóa có phạm vi/hạn dùng hợp lý, đánh giá nguồn và hỗ trợ phục hồi |
| **Enrollment/recovery abuse** | Liên tục thêm yếu tố, thử recovery code hoặc xin reset | Chiếm quyền dài hạn hoặc vượt MFA chính | Step-up, giới hạn riêng, kiểm tra quyền, thông báo và audit |
| **Resource exhaustion** | Tạo nhiều yêu cầu chưa hoàn tất và giữ tài nguyên | Quá tải verifier/IdP, SMS gateway, hàng đợi | Quota, timeout, giới hạn pending, chống tự động hóa ở biên |

### 2.1. Giới hạn không thay thế bảo đảm xác thực

Ba thuộc tính cần phân biệt:

- **Rate limiting:** hạn chế số yêu cầu hoặc số lần thử trong một khoảng thời gian.
- **Replay resistance:** không chấp nhận một bằng chứng đã được dùng ở ngữ cảnh không được phép.
- **Phishing resistance:** bằng chứng được ràng buộc với dịch vụ/ngữ cảnh để trang giả khó chuyển tiếp sử dụng.

Một OTP có thời hạn 30 giây nhưng verifier chấp nhận cùng mã hai lần vẫn có thể bị **replay**. Một OTP chỉ được dùng một lần vẫn có thể bị **relay thời gian thực** qua trang giả. Giới hạn số lần thử không giải quyết hoàn toàn hai vấn đề này; cần cơ chế phù hợp với từng thuộc tính.

### 2.2. Đâu là “một lần thử”?

Tùy luồng, hệ thống cần đếm **đúng sự kiện**:

- Một lần gửi OTP **sai** đến verifier khác một lần **yêu cầu phát mã mới**.
- Một lần gửi push khác một lần người dùng **chấp thuận/từ chối** push.
- Một OTP đã dùng được gửi lại khác một OTP sai chưa từng hợp lệ.
- Một challenge có nhiều request cạnh tranh không được khiến mỗi instance được “tặng” một hạn mức mới.

Nên có định danh chuẩn cho `account_id`, `authenticator_id`, `challenge_id`, `operation`, `session_id` (nếu cần) để có thể phân biệt và ghép các sự kiện đúng phạm vi.

## 3. Vì sao OTP ngắn cần giới hạn xác minh?

Giả sử mã gồm **sáu chữ số ngẫu nhiên phân bố đều**, có tối đa \(10^6\) giá trị. Nếu kẻ tấn công được thử \(q\) giá trị khác nhau trong cùng một lượt xác minh, xác suất đoán đúng tối đa theo mô hình đơn giản là:

\[
P(\text{đoán đúng}) \approx \frac{q}{10^6}
\]

Ví dụ, năm lần thử tương ứng tối đa khoảng **0,0005%** cho một mã ngẫu nhiên lý tưởng. Con số chỉ minh họa **một challenge độc lập**, không phải xác suất xâm nhập toàn bộ tài khoản. Thực tế còn phụ thuộc cửa sổ TOTP, số mã được verifier chấp nhận, số authenticator, số challenge có thể phát, số tài khoản bị nhắm tới và cách attacker phân bổ thử nghiệm.

Do đó:

1. Không cho thử không giới hạn chỉ vì mã “tự hết hạn”.
2. Không reset toàn bộ ngân sách đoán thử mỗi khi yêu cầu gửi lại mã.
3. Hạn chế đồng thời **số mã được phát** và **số lần có thể kiểm tra**.
4. Hết hạn/tiêu thụ mã không thay thế bộ đếm thất bại theo authenticator/tài khoản.
5. Với mã entropy thấp, phải có **giới hạn ở verifier**, không chỉ dựa vào trình duyệt.

NIST SP 800-63B-4 có các yêu cầu về **rate limiting** cho authenticator có đầu ra/bí mật xác thực ngắn và các cơ chế giới hạn thử. Khi triển khai, phải đối chiếu ngưỡng và quy tắc đúng **loại authenticator, AAL và phiên bản chuẩn**. Các con số ví dụ trong bài **không phải mức bắt buộc của NIST**.

## 4. Giới hạn nhiều tầng: không chỉ theo IP hoặc tài khoản

Một chính sách chỉ chặn IP dễ ảnh hưởng người dùng cùng NAT/VPN và có thể bị phân tán qua nhiều địa chỉ. Một chính sách chỉ chặn tài khoản lại tạo điều kiện cho kẻ khác **khóa tài khoản nạn nhân**. Cần giới hạn theo nhiều phạm vi, mỗi phạm vi bảo vệ một rủi ro.

| Phạm vi | Khóa giới hạn logic | Bảo vệ chủ yếu | Lưu ý |
| --- | --- | --- | --- |
| **Challenge / login attempt** | `challenge_id` hoặc yêu cầu đang chờ | Không đoán nhiều mã cho một thử thách | Không để tạo challenge mới cấp lại vô hạn ngân sách |
| **Authenticator** | `account_id + authenticator_id` | Giới hạn thử liên tục trên cùng yếu tố | Theo dõi qua nhiều lần phát mã; hỗ trợ factor-specific lock |
| **Tài khoản** | `account_id + operation` | Chống thử phân tán qua nhiều IP/thiết bị | Tránh khóa vĩnh viễn chỉ do lưu lượng của kẻ khác |
| **Nguồn yêu cầu** | IP, dải mạng hoặc tín hiệu thiết bị phù hợp | Giảm tự động hóa và flooding từ một nguồn | IP chia sẻ, VPN và IPv6 cần chính sách công bằng |
| **Kênh gửi mã** | `destination + purpose` với dữ liệu được bảo vệ | Giới hạn SMS/email/voice flooding và chi phí | Không lộ số/email đích trong khóa hoặc log |
| **Tài nguyên/hành động** | Thao tác đăng nhập, step-up, reset, enrollment... | Không dùng ngân sách của luồng này cho luồng khác | Có giới hạn riêng cho recovery và thay yếu tố |
| **Toàn hệ thống** | Tenant, service, SMS gateway, queue | Chống quá tải cơ sở hạ tầng | Không được tạo một điểm nghẽn làm sập mọi đăng nhập |

### 4.1. Kết hợp giới hạn như thế nào?

Một yêu cầu chỉ được xử lý khi **tất cả giới hạn liên quan** đều cho phép. Chẳng hạn, một request xác minh OTP có thể phải thỏa:

```text
allowed =
    challenge_budget_còn
    AND authenticator_budget_còn
    AND account_budget_còn
    AND source_budget_còn
    AND challenge_chưa_hết_hạn
    AND phương_thức_chưa_bị_tạm_khóa
```

Đây là mô hình logic, **không phải phép cộng các ngân sách**. Nếu account bị giới hạn nhưng request chuyển IP thì vẫn bị giới hạn. Nếu một IP dùng chung quá tải, các tài khoản hợp lệ khác cần được hỗ trợ bằng cơ chế điều tiết theo rủi ro, không mặc định khóa tài khoản.

### 4.2. Không dựa vào địa chỉ nhập từ client

IP được lấy từ kênh/kết nối hoặc header đã được **proxy đáng tin xác thực theo cấu hình**, không từ bất kỳ chuỗi địa chỉ nào do client tự khai. Device fingerprint, User-Agent, geolocation và cookie “thiết bị quen” là **tín hiệu rủi ro**, không tự là yếu tố sở hữu.

Giới hạn theo nguồn cần thiết, nhưng **ngân sách tài khoản/authenticator** mới giúp ngăn việc phân tán nhiều nguồn để thử cùng một mục tiêu.

## 5. Chọn cửa sổ giới hạn và hình thức phản ứng

| Cơ chế | Cách hiểu | Khi hữu ích | Điểm cần cân nhắc |
| --- | --- | --- | --- |
| **Fixed window** | Đếm trong các khối thời gian cố định | Đơn giản, rẻ | Dễ có đợt dồn sát ranh giới hai cửa sổ |
| **Sliding window** | Đếm trong khoảng nhìn ngược tính từ hiện tại | Hạn chế dồn đợt quanh ranh giới | Tốn lưu trữ/tính toán hơn |
| **Token bucket** | Có lượng token được bổ sung dần | Cho phép burst nhỏ nhưng giữ trung bình | Cần cấu hình dung lượng và tốc độ hợp lý |
| **Progressive delay / backoff** | Thời gian đợi tăng theo thất bại | Giảm lợi ích của thử liên tiếp | Tăng độ trễ cho người dùng thật, cần trần |
| **Temporary lockout** | Tạm chặn một loại xác minh hoặc tài khoản | Dừng chuỗi thử bất thường | Có thể bị lạm dụng để DoS |
| **Manual review / restricted recovery** | Quy trình xác minh bổ sung | Trường hợp rủi ro cao hoặc mất yếu tố | Chi phí hỗ trợ; phải chống social engineering |

**Nhiều giới hạn phục vụ mục đích khác nhau:** token bucket phù hợp hạn chế tải ở biên, còn việc **đếm sai liên tục theo authenticator** thường cần trạng thái riêng. Một cơ chế hạn chế trung bình không đương nhiên đủ bảo vệ OTP entropy thấp nếu nó vẫn cho phép quá nhiều lần thử trong một khoảng mã còn hạn.

### 5.1. Tránh các khóa cứng thiếu ngữ cảnh

Khóa toàn bộ tài khoản sau một vài request sai có thể vô tình cho attacker một “nút từ chối dịch vụ”: chỉ cần biết tên tài khoản là có thể liên tục khiến người dùng thật bị khóa.

Các lựa chọn giảm tác động:

- Khóa **challenge** hoặc **authenticator** trước khi khóa toàn bộ tài khoản, nếu threat model và policy cho phép.
- Tách **giới hạn truy cập từ nguồn đáng ngờ** với trạng thái đăng nhập hợp lệ đã có.
- Giới hạn thời gian khóa, có **thời hạn tự hết** và đường xác minh lại an toàn.
- Không tự động mở khóa bằng một mật khẩu duy nhất nếu điều đó làm yếu mức bảo đảm MFA.
- Đối với tài khoản có nguy cơ bị chiếm thực sự, có thể cần chặn rộng hơn kèm quy trình điều tra và hỗ trợ.

**Không có một ngưỡng “khóa sau N lần” tối ưu cho mọi hệ thống.** Cần chọn theo entropy, tỷ lệ truy cập hợp lệ, mức rủi ro, chi phí khóa nhầm và yêu cầu tiêu chuẩn áp dụng.

## 6. Trạng thái thử thách và trạng thái khóa tạm

Một request MFA không nên chỉ có hai giá trị `valid/invalid`. Nó có vòng đời cần theo dõi:

```mermaid
flowchart TD
    A["ISSUED: challenge được tạo"] --> B{"Yêu cầu xác minh"}
    B -->|Đúng, còn hạn, chưa dùng| C["CONSUMED: thành công đúng một lần"]
    B -->|Sai, còn ngân sách| D["FAILED_ATTEMPT: tăng bộ đếm"]
    D --> B
    B -->|Hết ngân sách| E["THROTTLED / TEMP_LOCK"]
    E -->|Hết cooldown và đạt policy| F["Có thể tạo challenge mới"]
    F --> A
    A -->|Hết hạn| G["EXPIRED"]
    A -->|Thu hồi/thay thế| H["REVOKED"]
    B -->|Hết hạn hoặc đã dùng| I["REJECT"]
```

Đây là sơ đồ **trạng thái khái niệm**: thực tế khóa tạm của **authenticator hoặc tài khoản** có thể tồn tại **độc lập với challenge**, không tự biến mất khi challenge hết hạn. Người dùng tạo challenge mới cũng không được làm mất bộ đếm sai chung.

### 6.1. Khóa gì, trong bao lâu và mở bằng cách nào?

| Loại khóa | Đối tượng | Điều kiện mở khóa hợp lý |
| --- | --- | --- |
| **Khóa challenge** | Mã/xác minh cụ thể | Challenge hết hạn; yêu cầu mới phải qua ngân sách cấp trên |
| **Cooldown gửi OTP/push** | Kênh gửi hoặc factor | Hết thời gian chờ; quota dài hạn vẫn được tính |
| **Tạm khóa authenticator** | Một phương thức đã ràng buộc | Hết cooldown hoặc quy trình xác minh hợp lệ theo policy |
| **Tạm hạn chế thao tác nhạy cảm** | Ví dụ đổi MFA, recovery | Reauthentication/step-up hoặc phê duyệt |
| **Khóa tài khoản** | Toàn bộ đăng nhập/tài nguyên | Quy tắc rõ, có thời hạn hoặc hỗ trợ xác minh chủ thể |

Nếu một phương thức bị khóa, không được mặc định cho phép chuyển sang **phương thức yếu hơn** chỉ vì muốn tránh gián đoạn. Nếu có authenticator dự phòng đã đăng ký, chính sách cần xác định việc dùng phương thức đó trong cooldown có được chấp nhận và ở mức assurance nào.

### 6.2. Hết hạn khóa không đồng nghĩa xóa mọi lịch sử

Hết cooldown có thể **cho phép thử lại trong ngân sách mới**, nhưng không nên xóa sạch lịch sử lạm dụng dài hạn. Có thể dùng nhiều cửa sổ (ngắn và dài), bộ đếm thất bại liên tục và tín hiệu gian lận. Việc “unlock” phải rõ ràng, có kiểm toán và không tạo vòng vô hạn để kẻ tấn công cứ hết năm phút lại đoán tiếp không giới hạn.

## 7. Kiểm soát riêng cho TOTP, HOTP và mã dùng một lần

### 7.1. TOTP: thời gian thay đổi nhưng ngân sách thử phải bền

TOTP được tạo từ **bí mật đã ràng buộc** và thời gian. Mã có thể thay đổi theo bước thời gian; verifier đôi khi cho sai lệch đồng hồ hạn chế. Vì vậy:

1. **Giới hạn số mã sai** theo authenticator/tài khoản qua các bước thời gian.
2. Cửa sổ cho phép càng rộng thì càng nhiều mã có thể phù hợp; cần cân bằng đồng bộ đồng hồ và rủi ro đoán thử.
3. Một OTP đã được chấp nhận **không được chấp nhận lại trong khoảng hiệu lực liên quan**.
4. Trạng thái tiêu thụ và bộ đếm sai phải nhất quán giữa các verifier.
5. Nếu mã sai vì lệch đồng hồ, cần xử lý đồng bộ thời gian/UX, không nới cửa sổ tùy tiện.

**Reset ngân sách thất bại mỗi 30 giây** chỉ vì TOTP hiển thị mã mới là một thiết kế dễ bị lạm dụng. Cần có giới hạn dài hơn theo factor/account.

### 7.2. HOTP: giới hạn thử và bảo vệ bộ đếm

HOTP dựa trên **counter**; verifier có thể cần một khoảng look-ahead hạn chế để xử lý thiết bị đã tạo mã nhưng chưa dùng. Nếu người dùng hoặc attacker nhập sai liên tục:

- Đếm sai và áp khóa theo authenticator.
- Không cho tìm kiếm vô hạn trong không gian counter.
- Chỉ tiến bộ đếm khi một mã hợp lệ được **tiêu thụ nguyên tử**.
- Có quy trình resynchronization được xác minh; không mặc định quay counter về trước hoặc bỏ kiểm tra để “sửa lỗi”.

Một request bị chặn bởi rate limiter **không được làm thay đổi counter xác thực thành công** của HOTP.

### 7.3. Mã SMS/email phát theo yêu cầu

Loại này cần **hai hệ giới hạn riêng**:

- **Issuance/delivery budget:** có được tạo/gửi mã mới không? Giới hạn theo tài khoản, kênh đích, thao tác và nguồn; tránh flooding/cost abuse.
- **Verification budget:** có được thử nhập mã không? Giới hạn theo challenge/factor/tài khoản và trạng thái mã đã dùng.

Ví dụ một nút “Gửi lại” không được cho phép kẻ khác gửi 200 tin nhắn chỉ bằng cách tạo 200 challenge mới. Có thể tái sử dụng cùng một challenge trong khoảng phù hợp hoặc thay mã theo policy, nhưng phải quản lý **mã nào còn hợp lệ**, trạng thái các mã cũ và ngân sách dùng chung.

Đối với SMS/PSTN, còn cần xem rủi ro **SIM swap, chuyển số, chiếm kênh nhận**; chỉ thêm rate limiting không làm SMS thành phương thức chống phishing.

### 7.4. Recovery codes

Recovery code là phương thức dự phòng giá trị cao. Các kiểm soát cần có:

- Sinh đủ ngẫu nhiên, lưu bằng cách bảo vệ thích hợp.
- **Mỗi mã chỉ tiêu thụ một lần**, kể cả khi hai request đến đồng thời.
- Hạn chế đoán thử **theo tài khoản và luồng recovery**, không chỉ theo IP.
- Không cho tạo lại bộ mã hoặc reset trạng thái đã dùng mà thiếu reauthentication/recovery tương xứng.
- Ghi audit và thông báo khi mã được sử dụng, nhưng không log chính mã.

Recovery **không nên trở thành đường mở khóa tự động chỉ cần một mật khẩu** sau khi attacker cố ý làm khóa authenticator chính.

## 8. Chống MFA fatigue và push bombing

Trong push MFA, một yêu cầu phê duyệt được gửi tới ứng dụng hoặc thiết bị đã đăng ký. Đối tượng có mật khẩu bị lộ có thể liên tục khởi tạo đăng nhập để tạo nhiều thông báo, hy vọng người dùng bấm **Approve** do mệt mỏi, nhầm lẫn hoặc muốn dừng thông báo.

```mermaid
flowchart LR
    A["Nhiều yêu cầu đăng nhập"] --> B["Verifier / push service"]
    B --> C["Thiết bị người dùng nhận thông báo"]
    C --> D{"Người dùng thật sự yêu cầu?"}
    D -- "Không" --> E["Từ chối / báo đáng ngờ"]
    D -- "Có" --> F["Kiểm tra ngữ cảnh và hoàn tất xác thực"]
    B --> G["Quota gửi, giới hạn pending, cảnh báo lạm dụng"]
    G --> H["Chặn spam trước khi đến thiết bị"]
```

### 8.1. Biện pháp phòng vệ phù hợp

1. **Giới hạn số lần gửi** theo tài khoản/factor và số yêu cầu pending; không phát vô hạn chỉ vì mật khẩu đúng.
2. **Hết hạn ngắn, hủy yêu cầu cũ** theo policy; phản hồi tới yêu cầu cũ không được áp vào lần đăng nhập mới.
3. **Number matching** hoặc xác nhận ngữ cảnh giúp giảm bấm nhầm; người dùng cần thấy yêu cầu mình đang thực hiện và lý do.
4. **Hiển thị thông tin rõ:** tên ứng dụng, loại hành động và ngữ cảnh an toàn khi phù hợp, tránh đưa thông tin nhạy cảm lên màn hình khóa.
5. **Nút báo “Không phải tôi”** dễ tìm, gắn với giám sát/ứng phó.
6. **Theo dõi hàng loạt từ chối/timeouts**, giảm lưu lượng và khuyến nghị kiểm tra yếu tố đầu tiên.
7. Với tài khoản nhạy cảm, **ưu tiên phishing-resistant authentication** như WebAuthn/FIDO2 khi phù hợp, thay vì xem push approval đơn giản là phương thức tốt nhất.

**Number matching không tự làm push trở thành phishing-resistant MFA.** Nó giúp chống phê duyệt nhầm, nhưng còn phụ thuộc việc bằng chứng xác thực có ràng buộc mật mã với dịch vụ và ngữ cảnh hay không.

### 8.2. Đừng khóa người dùng chỉ vì họ nhấn “Từ chối”

Một loạt phản hồi `Deny` có thể là người dùng đang chống tấn công đúng cách. Cần ưu tiên **chặn nguồn yêu cầu, khóa chuỗi challenge, tăng bảo vệ tài khoản và thông báo nguy cơ**, thay vì trừng phạt chủ tài khoản bằng khóa vĩnh viễn. Tín hiệu này cần được xử lý theo threat model và chính sách ứng phó, không coi mọi từ chối là lỗi của người dùng.

## 9. WebAuthn/FIDO2: ít bị đoán mã nhưng vẫn cần chống lạm dụng luồng

WebAuthn xác minh **chữ ký mật mã** của credential private key trên dữ liệu có challenge/RP ID/origin thích hợp, không dựa vào việc đoán một OTP sáu chữ số. Vì thế, các giới hạn thử **đoán OTP** không áp dụng trực tiếp cho chứng minh sở hữu khóa public-key.

Tuy nhiên, dịch vụ vẫn phải phòng chống:

- Tạo quá nhiều **registration/authentication challenges** không được hoàn tất.
- Spam yêu cầu chạm khóa hoặc xác minh cục bộ; tạo tải hoặc làm phiền người dùng.
- Thử nhiều credential IDs hoặc request sai định dạng gây tiêu hao tài nguyên.
- Lạm dụng **thêm/xóa authenticator**, recovery hoặc bước chuyển phương thức.
- Lạm dụng cơ chế **user verification**: PIN được kiểm tra cục bộ bởi authenticator có chính sách giới hạn thử riêng; website không nên thu PIN cục bộ qua biểu mẫu rồi tự so khớp như mã tài khoản.

Các kiểm soát:

1. Quota/challenge lifetime và giới hạn số yêu cầu đang chờ theo account/session.
2. Kiểm tra chữ ký, challenge mới, origin, RP ID, user presence/user verification theo policy.
3. Tiêu thụ challenge **một lần** khi được chấp nhận, kể cả khi requests đồng thời.
4. Kiểm soát tài nguyên, input size, timeout và logs mà không làm lộ credential.
5. Enrollment/recovery chỉ được thực hiện sau khi xác minh quyền thay đổi với mức bảo đảm phù hợp.

**Giới hạn tần suất không thay thế xác minh giao thức.** Một assertion có chữ ký đúng nhưng dùng challenge cũ, sai origin hoặc thiếu UV bắt buộc vẫn phải bị từ chối.

## 10. Bộ đếm nguyên tử khi có nhiều request và nhiều máy chủ

Một thiết kế sai có thể là:

```text
nếu failed_attempts < limit:
    kiểm_tra_mã()
    nếu sai: failed_attempts = failed_attempts + 1
```

Giả sử hai request cùng đọc `failed_attempts = 4` với `limit = 5`. Nếu kiểm tra và cập nhật rời rạc, cả hai có thể được **thử OTP**, trong khi bộ đếm cuối chỉ tăng một lần hoặc tăng sau khi quyền đã được cấp. Đây là **race condition / TOCTOU**.

### 10.1. Cần bảo vệ hai trạng thái, không chỉ một

- **Attempt budget:** có được thử ở thời điểm hiện tại hay không, và một lần thử đã được tính chưa.
- **Consume state:** OTP/challenge đúng có **chưa từng được chấp nhận** không.

Hai trạng thái này phải được thực thi bằng cơ chế đủ nhất quán trên **mọi verifier có thể chấp nhận cùng bằng chứng**.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant S as Nguồn trạng thái có thẩm quyền
    A->>S: Đăng ký một lần thử có điều kiện
    B->>S: Đăng ký một lần thử có điều kiện
    S-->>A: Được thử / tính vào budget
    S-->>B: Được thử hoặc bị chặn theo quota
    A->>S: Nếu mã đúng, thử tiêu thụ nguyên tử
    B->>S: Nếu mã đúng, thử tiêu thụ nguyên tử
    S-->>A: Một request thắng quyền tiêu thụ
    S-->>B: Request còn lại không được chấp nhận lại
```

### 10.2. Giả mã thiết kế

```text
function verify_mfa(account, factor, challenge, submitted_proof):
    require tài_khoản_và_yêu_cầu_hợp_lệ

    # Phối hợp attempt counters theo challenge/factor/account.
    allowed = reserve_attempt_atomically(
        account_id, factor_id, challenge_id, source_context, operation
    )
    if not allowed:
        return phản_hồi_bị_giới_hạn_không_lộ_bí_mật

    # Chỉ kiểm tra bằng chứng cho challenge còn hiệu lực.
    match = verify_proof_under_policy(submitted_proof, factor, challenge)
    if not match:
        record_failure_and_evaluate_cooldown_atomically()
        return phản_hồi_thất_bại_phù_hợp

    # Một bằng chứng hợp lệ không được cấp hai lần thành công.
    won = consume_challenge_or_otp_atomically(
        account_id, factor_id, challenge_id, submitted_proof
    )
    if not won:
        return phản_hồi_không_cấp_quyền

    record_mfa_completed_for_this_login_attempt()
    if all_required_factors_satisfied():
        create_session_after_state_committed()
```

Đây là **giả mã kiến trúc**, không phải mã dùng thẳng trong production. Chi tiết quan trọng:

- `reserve_attempt_atomically` phải **tính cả request sai** và không cho quá hạn mức khi có cạnh tranh. Tránh chỉ tăng counter **sau khi** xử lý phép thử.
- `record_failure...` chỉ xử lý trạng thái chính sách/cooldown ngoài ngân sách đã dự trữ; tránh **đếm hai lần** cùng một request.
- Điều kiện **OTP hợp lệ, chưa dùng, còn hạn** và thao tác tiêu thụ phải có **một quyết định nguyên tử**. Phép `verify_proof_under_policy` chạy ngoài transaction chỉ là kiểm tra sơ bộ nếu backend còn kiểm tra đầy đủ điều kiện khi commit.
- Nếu cập nhật trạng thái MFA cho login attempt nằm ở kho khác, phải thiết kế commit/retry an toàn; **không trả thành công và cấp phiên trước khi trạng thái xác thực có thẩm quyền được xác nhận**.
- Nếu mạng lỗi **sau commit**, retry của cùng request cần phục hồi trạng thái đã ràng buộc an toàn hoặc yêu cầu bằng chứng mới; **không mở lại mã đã tiêu thụ** để tiện retry.

### 10.3. Giao dịch, CAS và kho đếm phân tán

| Cơ chế | Có thể giúp gì? | Điều kiện phải kiểm tra |
| --- | --- | --- |
| **Transaction + row lock** | Kiểm tra ngân sách và chuyển trạng thái theo một thứ tự nhất quán | Phạm vi khóa đúng account/factor; giao dịch ngắn và commit trước cấp quyền |
| **Conditional update / compare-and-set (CAS)** | Chỉ một request thắng khi state còn thỏa điều kiện | Hệ dữ liệu có ngữ nghĩa ghi nguyên tử; kiểm tra kết quả |
| **Unique constraint/conditional insert** | Ngăn cùng challenge/OTP được tiêu thụ hai lần | Tất cả luồng phải dùng cùng ràng buộc trước khi cấp quyền |
| **Atomic counters trong key-value store** | Hạn chế request nhanh tại biên hoặc ở cấp account/factor | TTL, cửa sổ, nhất quán và độ bền khi failover |
| **Queue/serialization theo authenticator** | Giảm cạnh tranh trong một số kiến trúc | Không bỏ qua request từ đường khác; phải chống mất trạng thái |

Một mutex **trong một process** không đủ khi có nhiều instances. Cache/replica có replication trễ có thể khiến hai region cùng xem mã là “chưa dùng”. **Atomic ở một node không đồng nghĩa bền vững sau failover**; kiến trúc active-active phải có nguồn quyết định nhất quán hoặc cơ chế điều phối thích hợp.

### 10.4. Đồng hồ, cửa sổ và giới hạn tài nguyên

Cửa sổ thời gian dùng cho counter cần có **quy tắc thời gian nhất quán**; không tin timestamp do client tự gửi để mở lại quota. Quản lý TTL, cleanup, thay đổi đồng hồ, clock skew và khởi động lại dịch vụ. Một lỗi reset in-memory counters hoặc thiếu dữ liệu limiter không được tự biến thành **“cho qua mọi request”**.

## 11. Chọn chính sách khóa tạm: một ví dụ có thể kiểm thử

Bảng dưới đây là **chính sách lab minh họa**, **không phải giá trị mặc định nên áp dụng ngay trong production**, không phải ngưỡng chuẩn NIST. Đơn vị thời gian và số lần cần được hiệu chỉnh bằng threat model, lượng truy cập hợp lệ, entropy mã, SLA, khả năng phục hồi và tiêu chuẩn áp dụng.

| Đối tượng/thao tác | Quy tắc ví dụ trong lab | Phản ứng |
| --- | --- | --- |
| **OTP challenge** | Tối đa **5 lần thử** trong thời hạn challenge **5 phút** | Sau lần vượt ngân sách: đóng challenge |
| **TOTP/HOTP authenticator** | Tối đa **10 lần thử sai / 15 phút** trên factor | Cooldown factor **5 phút**; lịch sử dài hạn tiếp tục được lưu |
| **Tài khoản trên luồng MFA** | Tối đa **15 lần sai / 30 phút**, gộp các challenges | Tăng kiểm soát/step-up hoặc hạn chế theo policy |
| **Yêu cầu gửi mã SMS/email** | Một lần gửi lại mỗi **60 giây**, tối đa **5 lần/giờ** trên account+destination | Không gửi mới; thông báo thời gian thử lại |
| **Push MFA** | Tối đa **3 yêu cầu/10 phút**; tối đa **1 pending** cho cùng login attempt | Ngưng phát thêm, hủy/giới hạn yêu cầu cũ |
| **Recovery code** | Ngân sách thử riêng, rất nhỏ cho luồng recovery | Hạn chế recovery, tăng xác minh/phê duyệt |
| **Nguồn có lưu lượng bất thường** | Token bucket/giới hạn theo nguồn và tenant | Delay/429/chặn có thời hạn, bảo vệ người dùng cùng mạng |

**Cách dùng bảng:** khi tài khoản đã tiêu hết ngân sách chung, việc đổi IP hay tạo challenge mới **không được reset** ngân sách đó. Khi nguồn dùng chung vượt hạn mức, không vì thế chuyển tất cả chủ tài khoản sang trạng thái “MFA bị vô hiệu”. Các ngưỡng lab cần được kiểm thử ở biên, khi đồng thời, lúc failover và khi người dùng hợp lệ mất mạng.

### 11.1. Chính sách khóa tăng dần

Ví dụ sau một đợt vi phạm, factor bị cooldown ngắn; nếu lặp lại liên tục trong khoảng dài, thời gian chờ hoặc kiểm tra hỗ trợ có thể tăng. Nhưng cần có **trần hợp lý**, nhật ký lý do và đường khôi phục an toàn. Không nên tăng mãi tới khóa vĩnh viễn chỉ vì bất kỳ ai có username đều gửi request sai.

Chọn **thời hạn/ngưỡng theo risk tier** cũng không được vượt yêu cầu bảo vệ tối thiểu: risk thấp không biến năm chữ số thành OTP có entropy cao, và IP quen không tự là yếu tố sở hữu.

## 12. Phản hồi lỗi và trải nghiệm người dùng an toàn

Limiter tốt nhưng giao diện gây hiểu nhầm có thể khiến người dùng nhấn liên tục hoặc nhờ hỗ trợ bỏ MFA.

### 12.1. Thông báo nên làm gì?

- Cho biết **đang có giới hạn tạm thời**, gợi ý thử lại sau khoảng phù hợp hoặc chọn kênh hỗ trợ an toàn.
- Không tiết lộ OTP đúng/sai theo cách tạo **oracle** giúp đoán mã; không xác nhận account tồn tại cho người chưa được phép.
- Không hiển thị seed, OTP còn hiệu lực, recovery code, session token, số điện thoại/email đầy đủ.
- Tránh trả thông tin chi tiết “factor bị khóa, password đã đúng” cho đối tượng chưa được xác thực ở ngữ cảnh cho phép.
- Phân biệt **không gửi được mã**, **mã đã hết hạn**, **không đủ hạn mức**, **phiên không đủ mức bảo đảm** ở nội bộ; thông báo công khai có thể tổng quát hơn.

HTTP `429 Too Many Requests` và header `Retry-After` có thể dùng cho API khi phù hợp (theo RFC 6585), nhưng **không được coi status code là biện pháp bảo vệ**. Quan trọng là backend thực sự từ chối việc xác minh hoặc phát hành vượt quota. Thông tin thời gian thử lại cần nhất quán với chính sách và tránh lộ dữ liệu nhạy cảm.

### 12.2. Retry hợp lệ và request đã thành công nhưng mất phản hồi

Một người dùng có thể gửi lại request do timeout, ngay cả khi OTP trước đó đã được **tiêu thụ và commit**. Không mở lại OTP chỉ để trả thành công lần hai. Có thể:

- Cho client tra cứu **trạng thái của đúng login attempt đã ràng buộc**, không tiết lộ session cho người chỉ biết OTP.
- Khôi phục phản hồi theo cơ chế idempotency được bảo vệ.
- Hoặc yêu cầu OTP mới sau khi xác định trạng thái và áp chính sách quota.

**Idempotent retry** khác **cho OTP cũ được dùng để tạo một phiên mới**; hai điều không được đánh đồng.

## 13. Đăng ký, đổi yếu tố và recovery cũng phải có hạn mức

Đôi khi luồng đăng nhập chính có rate limit tốt, nhưng kẻ lạm dụng chuyển sang:

- **Đăng ký authenticator mới** liên tục để làm đầy tập credential.
- Tạo nhiều **QR provisioning TOTP** khiến seed cũ/mới bị lẫn hoặc lưu trữ quá tải.
- Yêu cầu **gửi mã đổi số điện thoại** liên tục tới nạn nhân.
- Thử đoán **recovery codes** hoặc các câu trả lời yếu.
- Gọi **reset MFA/help desk** liên tiếp để tìm một nhân viên chấp thuận.
- Tạo nhiều **challenge/WebAuthn registration** không hoàn tất nhằm tiêu hao tài nguyên.

Kiểm soát theo nguyên tắc:

1. **Thao tác nhạy cảm cần reauthentication/step-up** phù hợp, không chỉ cookie phiên còn hạn.
2. Đặt **quota riêng** cho enrollment, delete, replacement và recovery; liên kết với account/actor/request.
3. Mỗi enrollment request có **hạn dùng, binding và trạng thái PENDING**, không cho credential chưa xác minh thành ACTIVE.
4. Một request đã tiêu thụ/hết hạn không được mở lại để đăng ký thêm yếu tố.
5. Kiểm soát quyền help desk và số lần can thiệp; phê duyệt bổ sung cho tài khoản đặc quyền.
6. Thông báo thay đổi yếu tố qua kênh tin cậy, không chỉ kênh vừa được thay.
7. Recovery không tự cấp đầy đủ quyền trước khi hoàn thành gắn lại phương thức xác thực theo chính sách.

**Không để khóa tạm do thử OTP sai trở thành cái cớ tự động tắt MFA.** Khi người dùng mất authenticator thật, cần phục hồi theo quy trình đã phê duyệt, có khả năng xác minh chính chủ thể.

## 14. Đăng nhập, step-up và phiên sau xác thực

Giới hạn tần suất chỉ bảo vệ các **điểm yêu cầu/xác minh**. Sau khi MFA thành công, hệ thống thường cấp session cookie hoặc access/refresh tokens. Một token phiên bị đánh cắp có thể bị sử dụng mà **không cần thử OTP lại**.

Do đó cần:

- **Tạo phiên sau khi mọi yếu tố được verifier xác minh** và trạng thái hoàn thành đã commit.
- Giới hạn tuổi phiên, idle timeout, quyền truy cập và khả năng thu hồi.
- Tái tạo session identifier khi xác thực thành công hoặc nâng quyền để giảm session fixation.
- Yêu cầu **reauthentication/step-up** cho thay MFA, cấp quyền quản trị hoặc hành động nhạy cảm.
- Xem xét các tín hiệu rủi ro mới, không suy “IP quen” bảo đảm phiên không bị đánh cắp.
- Áp chính sách tại **backend/API**, không chỉ tại màn hình web; mobile/SSO/legacy endpoints không được cấp quyền tương đương qua luồng yếu hơn.

Một phiên đã đạt MFA, còn hạn và đáp ứng chính sách có thể được tiếp tục sử dụng mà **không phải nhập lại OTP ở mọi request**. Đây là quản trị phiên, không phải thiếu rate limiting. Ngược lại, **trạng thái “tài khoản bật MFA” không có nghĩa phiên đang dùng đã vượt MFA**.

## 15. Giám sát, phát hiện và phản ứng sự cố

### 15.1. Những sự kiện cần đo

| Tín hiệu | Có thể gợi ý | Hành động |
| --- | --- | --- |
| Nhiều OTP sai cho cùng factor trong thời gian ngắn | Đoán mã hoặc lỗi thiết bị/người dùng | Kiểm tra phân bố, factor budget và tình trạng đồng hồ |
| Tăng mạnh yêu cầu gửi SMS/email | Flooding, spam, tăng phí | Kiểm tra delivery quota/destination và nguồn |
| Nhiều push bị từ chối hoặc hết hạn | MFA fatigue, người dùng không chủ động đăng nhập | Hạn chế push, thông báo chủ tài khoản, kiểm tra yếu tố đầu |
| Số tài khoản bị tạm khóa tăng đột ngột | Lockout DoS hoặc chính sách quá khắt khe | Phân tích nguồn, tỷ lệ false positive, mở khóa hợp lệ |
| Mã đã tiêu thụ được gửi lại nhiều lần | Retry hợp lệ hoặc replay | Phân loại theo request/session/source mà không log mã |
| Một OTP được chấp nhận nhiều lần | **Lỗi bảo đảm single-use** | Khoanh vùng ngay, thu hồi phiên trái phép và sửa atomicity |
| Tỷ lệ `429` tăng sau một đợt triển khai | Config limit sai, traffic tăng hoặc tấn công | So sánh baseline, nguồn và ảnh hưởng người dùng |
| Enrollment/recovery bị gọi liên tục | Tìm đường vòng MFA | Hạn chế, step-up, audit help desk và cảnh báo |

Tín hiệu không phải kết luận. Nhiều lần nhập sai có thể do **đồng hồ TOTP lệch**, app khó dùng hoặc mất mạng. Điều tra cần xem **bối cảnh**, không chỉ tự động khóa tài khoản.

### 15.2. Log thế nào để hữu ích mà không lộ bí mật?

Ghi những trường như:

- Mã sự kiện, thời điểm, loại thao tác (`verify`, `send`, `push`, `recovery`).
- Định danh tài khoản/challenge/factor được **giảm dữ liệu hoặc pseudonymize** theo chính sách.
- Kết quả phân loại: `allowed`, `invalid`, `expired`, `consumed`, `throttled`, `temporarily_locked`, `recovered`.
- Rule ID và phiên bản policy, phạm vi hạn mức bị chạm, retry-after (nếu phù hợp).
- Chỉ báo nguồn/rủi ro cần thiết và thời hạn lưu.

**Không log:** mã OTP ở dạng rõ, QR TOTP/seed, private key, PIN, recovery code, session cookie hoặc access/refresh token. Nếu cần liên kết sự kiện, dùng request ID hoặc tag được bảo vệ thay vì lưu bí mật trong message, URL hay key chứa dữ liệu nhạy cảm.

### 15.3. Quy trình khi có dấu hiệu lạm dụng

1. **Xác nhận phạm vi**: yếu tố nào, tài khoản nào, luồng nào, có thất bại hệ thống hay không.
2. **Hạn chế nguồn gây hại** theo policy, tránh chặn nhầm hàng loạt người dùng chung mạng.
3. **Bảo vệ chủ tài khoản**: thông báo, hướng dẫn không chấp thuận push lạ, cung cấp kênh hỗ trợ an toàn.
4. **Đánh giá quyền đã cấp**: có OTP/phiên nào thành công bất thường? Có cần thu hồi session/tokens?
5. **Kiểm tra điểm yếu**: replay, atomic counters, policy ở API/SSO/recovery, config fail-open.
6. **Khắc phục và kiểm thử hồi quy**, cập nhật ngưỡng theo số liệu và bảo đảm.
7. **Theo dõi hậu sự cố**, báo cáo theo nghĩa vụ/quy trình của tổ chức nếu có.

## 16. Ma trận kiểm thử phòng thủ

Chỉ chạy trong **lab/staging hoặc trên tài khoản thử nghiệm được ủy quyền**, với lưu lượng thấp có kiểm soát và giới hạn rõ để không làm gián đoạn dịch vụ hoặc phát sinh chi phí SMS. Không kiểm thử bằng cách spam tài khoản hay thiết bị của người khác.

| Mã | Ca kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **L1** | Nhập sai tới ngưỡng giới hạn của một challenge | Challenge ngừng chấp nhận thử vượt quota |
| **L2** | Tạo challenge mới sau khi chạm giới hạn factor | Ngân sách factor/tài khoản **không reset** |
| **L3** | Đổi IP hoặc client trong lab cùng một tài khoản | Giới hạn account/factor vẫn có hiệu lực |
| **L4** | Nhiều tài khoản hợp lệ chung một IP/NAT | Có bảo vệ hạ tầng nhưng không khóa mọi tài khoản vô lý |
| **L5** | Đưa thử sai vào hai instances gần đồng thời | Bộ đếm nguyên tử, không cho vượt budget |
| **L6** | Thử lại OTP đã xác minh thành công | Không có lần xác minh thành công độc lập thứ hai |
| **L7** | TOTP chuyển sang time step mới | Giới hạn dài hạn theo authenticator vẫn giữ |
| **L8** | HOTP sai và counter ở ranh giới | Không tiến counter do request bị hạn chế; đồng bộ đúng |
| **L9** | TOTP lệch đồng hồ trong mức cho phép | Hành vi chấp nhận/từ chối đúng policy, không mở cửa sổ vô hạn |
| **D1** | Nhấn “gửi lại OTP” liên tiếp | Delivery cooldown/quota ngăn flooding |
| **D2** | Nhiều pending push cho cùng lần đăng nhập | Hạn chế, hủy/hết hạn đúng cách, không nhân số thông báo |
| **D3** | Người dùng chọn từ chối push không do mình khởi tạo | Có cảnh báo/kiểm soát, không tự khóa vĩnh viễn vì hành vi an toàn |
| **K1** | Tạm khóa factor theo policy | Có TTL, giải thích và mở lại theo quy trình; không bỏ MFA |
| **K2** | Người khác cố ý tạo sai để gây lockout trên tài khoản lab | Phát hiện/giảm DoS, có cách khôi phục đủ bảo đảm |
| **K3** | Phát mã OTP trong khi factor đang cooldown | Không vượt khóa bằng resend hoặc thay purpose |
| **F1** | Counter store không truy cập được | Fail-safe; không cho thử không giới hạn hoặc cấp quyền ngoài policy |
| **F2** | Kho lưu failover/restart trong lab | Quy tắc an toàn không mất trạng thái đã được xác nhận |
| **F3** | Commit OTP thành công nhưng response tới client thất lạc | Retry không tạo thêm lần chấp nhận/phiên trái phép |
| **R1** | Recovery code test đã dùng được gửi lại | Bị từ chối theo single-use |
| **R2** | Thêm/xóa authenticator qua API khi thiếu step-up | Backend từ chối hoặc yêu cầu xác thực phù hợp |
| **S1** | Đã vượt MFA nhưng phiên bị thu hồi | Session/token bị từ chối theo policy |
| **S2** | Risk engine đánh giá thấp, nhưng thao tác đòi mức xác thực cao | Vẫn phải đạt assurance floor, không dùng risk thấp làm yếu tố |

### 16.1. Cách kiểm chứng PASS

Không chỉ xem response `429` hoặc thông báo “Thử lại sau”. Với các ca cạnh tranh/cấp quyền, cần đối chiếu:

1. **Số request thực tế được xử lý**, số bị chặn, số xác minh thành công.
2. **Bộ đếm/cooldown có thẩm quyền** của challenge, factor và account.
3. **Trạng thái tiêu thụ OTP** và số phiên/quyền được cấp sau thử nghiệm.
4. **Hành vi ở nhiều instances** và khi mất kết nối tới store.
5. **Nhật ký kiểm toán**, không có secrets hoặc thông tin cá nhân thừa.

Một request trả lỗi sau khi **đã cấp phiên** không phải PASS; một request trả thành công nhưng không commit trạng thái single-use cũng không phải PASS.

## 17. Bài tập tình huống

### Bài tập 1 — OTP thay đổi nên có được reset hạn mức?

Hệ thống TOTP chỉ cho thử một lần mỗi bước thời gian nhưng không lưu thất bại qua các bước. Hãy chỉ ra rủi ro đoán thử kéo dài và đề xuất ngân sách theo factor/account kèm cửa sổ dài hơn.

### Bài tập 2 — Hai request cùng tới hạn mức

Bộ đếm của factor là bốn lần sai, giới hạn năm. Hai requests cùng đọc trạng thái, đều được xác minh, rồi cùng tăng bộ đếm. Hãy giải thích TOCTOU và chọn một giải pháp atomic reservation/CAS/transaction.

### Bài tập 3 — Cố ý khóa tài khoản người khác

Một tài khoản bị khóa một giờ sau ba lần nhập OTP sai, trong khi đối tượng không được phép chỉ cần biết tên đăng nhập để tạo các lần sai đó. Đánh giá DoS và thiết kế phản ứng khác giúp bảo vệ MFA mà người dùng hợp lệ vẫn có đường khôi phục.

### Bài tập 4 — Push fatigue

Một tài khoản liên tục nhận thông báo đăng nhập lạ sau khi mật khẩu bị lộ. Thiết kế giới hạn gửi push, cách hiển thị ngữ cảnh, number matching, nút từ chối và xử lý phía verifier. Vì sao number matching không tự đồng nghĩa chống phishing?

### Bài tập 5 — SMS flooding

Nút “Resend code” không có cooldown; một người không được phép có thể yêu cầu mã gửi tới số của nạn nhân liên tục. Thiết kế hai hạn mức **phát hành** và **xác minh**, cùng cách chống account enumeration và kiểm soát chi phí.

### Bài tập 6 — Recovery là đường vòng

MFA chính bị cooldown, nhưng trang khôi phục cho reset tất cả yếu tố khi nhập một mật khẩu và trả lời câu hỏi dễ tra cứu. Hãy xác định điều kiện bảo đảm bị phá và cách đưa recovery về quy trình được bảo vệ riêng.

### Bài tập 7 — Hai vùng địa lý

Hai region nhận cùng OTP và có bộ đếm/`consumed` đồng bộ chậm. Cả hai trả thành công. Hãy mô tả lỗi nhất quán và chọn nguồn quyết định/conditional update đủ mạnh; giải thích đánh đổi độ trễ hoặc khả năng sẵn sàng.

### Bài tập 8 — Hỗ trợ người dùng hợp lệ

Một nhóm người dùng trên mạng di động chia sẻ địa chỉ IP bị chặn bởi giới hạn toàn cục. Hãy đề xuất phân tầng hạn mức, phương thức xác thực dự phòng đủ mạnh, cách giảm false positive và bộ chỉ số vận hành.

### Câu hỏi tự đánh giá

1. Rate limiting, replay resistance và phishing resistance khác nhau thế nào?
2. Vì sao OTP entropy thấp không thể dựa vào hết hạn mà bỏ giới hạn thử?
3. Những phạm vi nào nên có hạn mức độc lập trong luồng MFA?
4. Vì sao chỉ chặn IP hoặc chỉ khóa account đều có hạn chế?
5. Cooldown, temporary lockout và disable MFA khác nhau ra sao?
6. Khi tạo challenge mới, ngân sách factor có nên mặc nhiên được reset không?
7. Tại sao counter phải được cập nhật nguyên tử khi nhiều request cùng tới?
8. Push number matching giúp gì và không bảo đảm điều gì?
9. Vì sao WebAuthn vẫn cần quota/chống lạm dụng dù không dùng OTP ngắn?
10. Khi limiter store lỗi, hệ thống có được cho qua mọi request không?
11. Thông tin nào phải loại khỏi logs MFA?
12. Tại sao recovery và enrollment cũng cần throttling và step-up?

## 18. Gợi ý đáp án và tiêu chí tự chấm

**Bài 1:** TOTP thay mã theo thời gian nhưng attacker có thể thử nhiều bước liên tục; ngân sách per-factor/account phải tồn tại qua các mã mới, kết hợp cửa sổ ngắn/dài và single-use.

**Bài 2:** Hai request đều thấy ngân sách còn một lượt trước khi bên kia cập nhật. Cần **reserve attempt atomically** và đồng bộ trạng thái tiêu thụ. Thực hiện trong transaction hoặc bằng CAS/conditional write đúng ngữ nghĩa và kiểm tra kết quả commit.

**Bài 3:** Một người ngoài có thể gây DoS bằng những request sai; không nên khóa toàn bộ tài khoản lâu vô hạn chỉ từ tín hiệu một nguồn. Có thể khóa challenge/factor có thời hạn, giới hạn theo nguồn và account, giám sát, và có quy trình khôi phục không hạ assurance.

**Bài 4:** Giới hạn phát push, không tích lũy nhiều pending prompts, hiển thị ngữ cảnh, number matching và báo đăng nhập lạ. Number matching giảm phê duyệt nhầm nhưng **không tự cung cấp ràng buộc mật mã với RP/origin**.

**Bài 5:** Cần ngân sách riêng cho **gửi mã** (account/destination/purpose/source) và **thử mã** (challenge/factor/account); thông điệp ra ngoài không nên tiết lộ có tài khoản hay không. Không phát mã mới vô hạn để né bộ đếm.

**Bài 6:** Recovery quá yếu cho phép thay yếu tố mà không chứng minh quyền phù hợp. Phải có recovery được phê duyệt, giới hạn thử và thẩm quyền, audit/thông báo, không dùng một câu hỏi dễ biết làm đường vượt MFA.

**Bài 7:** Eventual consistency cho phép cả hai region cùng coi mã chưa dùng. Cần một điểm quyết định nhất quán hoặc cơ chế điều phối đủ mạnh trước khi cấp thành công; không đợi “đồng bộ sau login”.

**Bài 8:** Tách per-account/factor quotas khỏi giới hạn IP, cân nhắc NAT/VPN và rủi ro thực tế, có xác thực dự phòng đủ mạnh. Đo tỷ lệ khóa nhầm, số lần hoàn thành step-up, tỷ lệ lỗi và chi phí hỗ trợ.

**Một bài làm đạt yêu cầu** phải nêu rõ **đối tượng bị giới hạn**, **thời hạn và điều kiện khóa/mở**, **nguồn trạng thái có thẩm quyền**, **bằng chứng xác thực không được thay thế**, **cơ chế kiểm thử đồng thời** và **cách giảm DoS/false positive**. Chỉ viết “chặn IP sau vài lần sai” là chưa đủ.

## 19. Kết luận

Giới hạn tần suất trong MFA không chỉ là thêm một bộ đếm vào biểu mẫu OTP. Một thiết kế tốt cần **nhiều ngân sách phối hợp** theo challenge, authenticator, tài khoản, nguồn và loại thao tác; phân biệt **xác minh mã** với **phát hành/gửi mã**; kiểm soát **push fatigue** và bảo vệ cả **enrollment/recovery**.

**Khóa tạm thời** giúp chặn chuỗi thử sai nhưng phải có phạm vi, thời hạn và đường khôi phục rõ ràng để không tạo công cụ DoS chống lại người dùng hợp lệ. Trong môi trường nhiều máy chủ, ngân sách thử và trạng thái tiêu thụ OTP cần **nguyên tử, nhất quán và fail-safe**; không cấp phiên trước khi hoàn tất kiểm tra và commit trạng thái có thẩm quyền.

Cuối cùng, bảo vệ MFA là một phần của **toàn bộ vòng đời xác thực**: chống đoán thử, replay, phishing, flooding, lạm dụng recovery, chiếm phiên và khóa nhầm. Mục tiêu là tăng độ khó tấn công mà vẫn bảo đảm người dùng hợp lệ có thể tiếp tục sử dụng tài khoản **không cần hạ mức bảo mật**.

### Tài liệu tham khảo

- [NIST SP 800-63B-4 — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): yêu cầu authenticator, rate limiting, OTP, bảo vệ phiên và quản lý yếu tố.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): kiểm soát thử sai cho phương thức xác thực, OTP và activation secrets.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): mức bảo đảm và xác thực lại.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): login throttling, account lockout và phòng chống lạm dụng.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, lựa chọn authenticator, phục hồi và bảo vệ vòng đời.
- [OWASP — Credential Stuffing Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Credential_Stuffing_Prevention_Cheat_Sheet.html): giới hạn đa tầng, đánh giá bot, bảo vệ trước nguồn phân tán.
- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): kiểm soát reset và chống gửi mã hàng loạt.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): vòng đời phiên và thu hồi.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): mã một lần theo thời gian và chống sử dụng lại.
- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): mã một lần theo counter, giới hạn thử và resynchronization.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): mã trạng thái `429 Too Many Requests`.
- [W3C — Web Authentication Level 2](https://www.w3.org/TR/webauthn-2/): challenge, origin, RP ID, assertion và UP/UV trong xác thực khóa công khai.
