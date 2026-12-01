# Cơ chế OTP và giới hạn của mã dùng một lần

> **Chương:** Mã dùng một lần  
> **Phạm vi module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA), các yếu tố xác thực và giới hạn bảo đảm của từng phương thức. Bài học thuộc **an toàn thông tin nói chung**, không phụ thuộc ngôn ngữ lập trình hoặc sản phẩm cụ thể.

## 1. Vì sao một mã chỉ dùng một lần vẫn có thể bị đánh cắp?

Một người dùng đăng nhập vào dịch vụ bằng mật khẩu rồi nhập sáu chữ số do ứng dụng xác thực tạo ra. Mã chỉ hiển thị trong khoảng ngắn và được gọi là **one-time password (OTP)**. Hệ thống có thêm một lớp phòng thủ quan trọng: kẻ chỉ biết mật khẩu thường không thể đăng nhập nếu không có mã còn hợp lệ.

Tuy nhiên, nếu người dùng nhập mật khẩu và OTP vào một trang giả, kẻ tấn công có thể **chuyển tiếp mã ngay trong thời gian còn hiệu lực** đến trang thật. Hệ thống có thể nhận OTP đó lần đầu và cấp phiên cho kẻ tấn công. Việc mã hết hạn nhanh hoặc chỉ được chấp nhận một lần **không tự ngăn được** kiểu tấn công này.

Để hiểu giới hạn ấy, cần phân biệt ba câu hỏi:

1. **Mã được tạo ra thế nào?** Theo bộ đếm, thời gian, hay do máy chủ sinh ngẫu nhiên rồi gửi đi?
2. **Máy chủ xác minh và tiêu thụ mã thế nào?** Hết hạn, chống đoán thử, chống dùng lại và xử lý đồng thời ra sao?
3. **Mã chứng minh điều gì?** Quyền kiểm soát một authenticator/kênh nhận mã, hay sự hiện diện của đúng người dùng tại đúng website và đúng giao dịch?

OTP giúp giải quyết một số rủi ro nhưng không trả lời tất cả các câu hỏi của xác thực mạnh.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích OTP, authenticator, verifier và ý nghĩa chính xác của “dùng một lần”.
- Phân biệt **HOTP**, **TOTP** và **mã dùng một lần được gửi qua kênh khác** như SMS.
- Mô tả cách bên tạo và bên kiểm tra có thể tính cùng mã mà không gửi mã trước qua mạng.
- Phân tích secret dùng chung, thời gian/bộ đếm, cửa sổ kiểm tra, hạn dùng và nguy cơ phát lại.
- Hiểu vì sao mật khẩu + TOTP có thể tạo MFA nhưng **không phải** xác thực chống phishing.
- Đánh giá rủi ro đoán mã, chiếm SIM, lộ seed, giả mạo trang đăng nhập và khôi phục yếu.
- Thiết kế yêu cầu bảo mật cho quy trình cấp phát, xác minh, thay thiết bị và thu hồi OTP.
- Chọn phương thức phù hợp theo rủi ro, quyền riêng tư, khả năng tiếp cận và tiêu chuẩn áp dụng.

## 2. OTP là gì? Không nên đồng nhất mọi mã sáu chữ số

**OTP (One-Time Password)** là một giá trị xác thực chỉ được phép sử dụng **một lần** trong phạm vi có hiệu lực do giao thức/verifier quy định. OTP có thể là sáu chữ số, tám chữ số hoặc một chuỗi ở định dạng khác; hình thức hiển thị không tự quyết định mức an toàn.

Trong thực tế, từ “OTP” thường được dùng rộng cho nhiều luồng khác nhau. Cần phân biệt:

| Loại | Ai tạo mã? | Người dùng nhận bằng cách nào? | Điều kiện chính |
|---|---|---|---|
| **HOTP** (HMAC-based OTP) | Authenticator tính từ khóa bí mật và **bộ đếm** | Xem trên thiết bị/ứng dụng OTP | Bên kiểm tra theo dõi bộ đếm và chống dùng lại |
| **TOTP** (Time-based OTP) | Authenticator tính từ khóa bí mật và **thời gian** | Xem trên thiết bị/ứng dụng OTP | Đồng bộ giờ đủ tốt và kiểm tra hạn sử dụng |
| **Mã gửi qua SMS/voice** | Thường do **verifier** tạo ngẫu nhiên | Kênh điện thoại đã đăng ký | Gắn với yêu cầu xác thực, hạn dùng và kênh sở hữu |
| **Mã qua ứng dụng out-of-band** | Verifier tạo và gửi/trao đổi qua kênh riêng | Ứng dụng đã liên kết nhận hoặc chuyển mã | Kênh phụ được xác thực và gắn với lần yêu cầu |
| **Mã qua email** | Hệ thống tạo và gửi tới hộp thư | Người dùng đọc email | Có thể phục vụ xác minh email/khôi phục; không mặc định là yếu tố MFA độc lập |
| **Mã khôi phục (recovery code)** | Hệ thống tạo trước, cấp cho người dùng lưu | Người dùng cất giữ riêng | Dùng một lần để khôi phục, khác với OTP sinh liên tục |

**Không phải mã nào người dùng phải nhập cũng là TOTP.** Mã SMS gửi từ ngân hàng thường là mã ngẫu nhiên được phát hành cho một lần yêu cầu; nó không nhất thiết được tính theo công thức TOTP và người dùng không biết seed của nó.

### 2.1. Thuật ngữ quan trọng

- **Authenticator:** vật hoặc ứng dụng dùng để chứng minh quyền kiểm soát yếu tố xác thực, ví dụ token tạo OTP.
- **Claimant:** người/bên đang muốn chứng minh quyền truy cập.
- **Verifier:** hệ thống đối chiếu mã với thông tin đã đăng ký.
- **Seed/shared secret:** khóa bí mật dài hạn được authenticator và verifier dùng chung để tạo mã HOTP/TOTP.
- **Nonce:** giá trị biến đổi giúp lần tính mã khác lần trước; trong HOTP là bộ đếm, trong TOTP là bước thời gian.
- **Replay:** dùng lại mã hoặc thông điệp đã bị quan sát/thu thập.
- **Phishing relay / adversary-in-the-middle (AiTM):** bên giả mạo dụ người dùng nhập mã và chuyển tiếp nó đến dịch vụ thật trong thời gian còn hiệu lực.

### 2.2. “Dùng một lần” được thực thi bởi verifier

Một ứng dụng TOTP thường hiển thị **cùng một mã** trong toàn bộ bước thời gian, ví dụ 30 giây. Người dùng có thể nhìn thấy và chép mã nhiều lần. Mã không tự biến mất ngay khi đã nhập vào trình duyệt.

Để mã thực sự chỉ sử dụng một lần, **verifier phải ghi nhận đã chấp nhận mã nào** và từ chối mọi lần dùng lại khi mã còn hiệu lực. Nếu verifier chỉ so sánh “đúng sáu chữ số ở phút này” mà không quản lý việc tiêu thụ, nó có thể vô tình cho phép cùng TOTP đăng nhập lại trong cùng khoảng thời gian.

Vì vậy, **“mã hết hạn nhanh” và “mã chỉ dùng một lần” là hai điều kiện khác nhau**.

## 3. HOTP: mã phụ thuộc bộ đếm

HOTP được mô tả trong **RFC 4226**. Authenticator và verifier chia sẻ một khóa bí mật `K`, cùng thống nhất thuật toán và có trạng thái bộ đếm `C`.

Ở mức khái niệm:

~~~text
HOTP(K, C) = Truncate(HMAC(K, C)) mod 10^d

K = khóa bí mật dùng chung
C = giá trị bộ đếm
d = số chữ số OTP (thường 6 hoặc 8)
~~~

HMAC là phép xác thực thông điệp dùng khóa; bước `Truncate` lấy một phần kết quả HMAC theo quy tắc của HOTP, sau đó phép chia lấy dư chuyển thành mã `d` chữ số, thêm số 0 ở đầu nếu cần. RFC 4226 định nghĩa HOTP dùng HMAC-SHA-1; các biến thể triển khai phải tương thích thuật toán đã thống nhất.

### 3.1. Quy trình một lần sử dụng

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Authenticator HOTP
    participant V as Verifier
    U->>A: Yêu cầu mã mới
    A->>A: Tính HOTP(K, C); tăng bộ đếm local
    A-->>U: Hiển thị mã
    U->>V: Nhập mã trên phiên xác thực
    V->>V: Kiểm tra theo bộ đếm hợp lệ
    alt Mã hợp lệ, chưa từng sử dụng
      V->>V: Ghi nhận đã dùng; nâng bộ đếm
      V-->>U: Tiếp tục xác thực
    else Mã sai, cũ hoặc đã dùng
      V-->>U: Từ chối, áp dụng giới hạn thử
    end
~~~

**Bên tạo mã và bên kiểm tra không cần gửi seed qua mạng mỗi lần đăng nhập.** Cả hai đã có khóa chung và tính kết quả theo cùng bộ đếm.

### 3.2. Vấn đề lệch bộ đếm

Nếu người dùng bấm nút lấy mã nhiều lần mà không đăng nhập, bộ đếm ở authenticator có thể đi trước verifier. Một hệ thống HOTP thường có **look-ahead window**: thử một số giá trị bộ đếm kế tiếp để tìm mã hợp lệ.

Ví dụ minh họa:

- Verifier đang chờ `C = 100`.
- Người dùng đã tạo nhưng chưa dùng hai mã cho `C = 100` và `101`.
- Mã đang hiện ứng với `C = 102`.
- Verifier chỉ được tìm trong cửa sổ đã định, nếu khớp thì **chuyển bộ đếm vượt quá giá trị đã dùng**, không chấp nhận lại các mã cũ.

Cửa sổ càng lớn, số giá trị hợp lệ mà kẻ đoán mã có thể thử càng nhiều; phải kết hợp giới hạn số lần thử và thuật toán đồng bộ an toàn. Không mở cửa sổ quá rộng chỉ để tránh yêu cầu người dùng xử lý thiết bị lệch trạng thái.

### 3.3. Ưu và nhược điểm riêng của HOTP

**Ưu điểm:** không yêu cầu đồng hồ chính xác; token vật lý offline có thể hoạt động ở nơi không có sóng hoặc Internet.

**Nhược điểm:** quản lý bộ đếm phức tạp; nhiều token dùng chung một seed, các thao tác sinh mã nhưng bỏ qua và lỗi đồng bộ có thể gây trải nghiệm khó hiểu. Bộ đếm của verifier phải cập nhật **nguyên tử** khi xác thực để tránh hai yêu cầu đồng thời dùng cùng một mã thành công.

HOTP phù hợp khi có lý do vận hành dùng token dựa trên sự kiện, nhưng nhiều ứng dụng hiện đại lựa chọn TOTP do không phải đồng bộ bộ đếm bằng thao tác bấm nút.

## 4. TOTP: mã phụ thuộc thời gian

TOTP được mô tả trong **RFC 6238** và kế thừa nguyên lý HOTP. Thay vì bộ đếm mỗi lần bấm, nó sử dụng **bước thời gian**:

~~~text
T = floor((thời_gian_hiện_tại - T0) / X)
TOTP(K, T) = HOTP(K, T)

T0 = mốc thời gian được thống nhất
X  = độ dài bước thời gian, đơn vị giây
K  = secret dùng chung
~~~

**`X = 30 giây` là cấu hình phổ biến, không phải quy luật cho mọi dịch vụ.** Thuật toán, số chữ số và bước thời gian phải được thống nhất giữa authenticator và verifier.

Ví dụ với `T0 = 0` và `X = 30 giây`:

| Thời điểm minh họa | Bước TOTP | Mã do ứng dụng hiển thị |
|---|---:|---|
| 12:00:00–12:00:29 | `T = n` | Mã A |
| 12:00:30–12:00:59 | `T = n+1` | Mã B |
| 12:01:00–12:01:29 | `T = n+2` | Mã C |

Các chữ **A/B/C là ký hiệu**, không phải mã tính thật. Trong cùng bước thời gian, ứng dụng có thể hiển thị mã A nhiều lần; verifier vẫn chỉ được chấp nhận **một lần** khi mã còn hợp lệ.

### 4.1. Tại sao TOTP hoạt động offline?

Authenticator không phải liên tục hỏi verifier “mã hôm nay là gì”. Nếu nó đã giữ secret `K` và có đồng hồ đủ chính xác, nó tự tính TOTP cục bộ. Vì vậy:

- Ứng dụng tạo TOTP có thể hoạt động khi điện thoại không có kết nối Internet.
- Điện thoại **không cần nhận SMS** để tạo TOTP.
- Một người chỉ có ảnh chụp mã cũ sẽ không tạo được mã về sau, nếu chưa có seed.
- Nếu **seed bị sao chép**, kẻ tấn công có thể tự sinh các mã tương lai mà không cần điện thoại thật.

TOTP không xác nhận “đúng người đang cầm máy” một cách tuyệt đối; nó chứng minh quyền sử dụng **khóa tạo mã** trong bối cảnh được đăng ký.

### 4.2. Lệch đồng hồ và cửa sổ chấp nhận

Đồng hồ điện thoại và máy chủ có thể lệch nhau vài giây. Mã được tạo cuối một bước 30 giây có thể tới verifier sau khi bước mới bắt đầu. Do đó hệ thống thường kiểm tra **cửa sổ nhỏ** quanh thời điểm máy chủ, ví dụ bước hiện tại và một bước trước; cách chọn cụ thể phải dựa trên đồng hồ, độ trễ và chính sách an toàn.

RFC 6238 khuyến nghị hạn chế cửa sổ bù trễ, vì cửa sổ dài tăng cơ hội mã cũ vẫn có giá trị. NIST yêu cầu TOTP có **thời hạn xác định** có xét lệch đồng hồ và thời gian người dùng nhập mã.

Cần phân biệt:

- **Bước tạo mã**: thời gian `X` dùng để tính ra chuỗi số.
- **Cửa sổ xác minh**: những bước được verifier cho phép khi kiểm tra.
- **Đã sử dụng**: trạng thái chống replay của mã/bước đã được chấp nhận.

Một mã hợp lệ theo đồng hồ nhưng **đã tiêu thụ** vẫn phải bị từ chối. Tránh gia hạn không giới hạn thời gian hoặc chấp nhận quá nhiều bước chỉ để giảm cuộc gọi hỗ trợ.

### 4.3. HOTP và TOTP khác nhau ở đâu?

| Tiêu chí | HOTP | TOTP |
|---|---|---|
| Giá trị thay đổi | Bộ đếm sự kiện `C` | Bước thời gian `T` |
| Cần đồng hồ chính xác? | Không | Có, trong sai số cho phép |
| Có thể hoạt động offline? | Có | Có |
| Nguồn bí mật | Khóa dùng chung | Khóa dùng chung |
| Sai lệch chủ yếu | Bấm tạo mã nhưng không dùng | Đồng hồ lệch/độ trễ |
| Chiến lược đồng bộ | Cửa sổ bộ đếm, cập nhật counter | Cửa sổ bước thời gian, theo dõi mã đã dùng |
| Rủi ro dùng lại | Cùng counter không được chấp nhận lại | Cùng mã trong thời hạn không được chấp nhận lại |
| Chống phishing theo chuẩn NIST? | Không | Không |

Không nên chọn HOTP/TOTP chỉ dựa vào giao diện sáu chữ số. Sự phù hợp còn phụ thuộc seed, thiết bị, khả năng khôi phục, kiểm soát replay và mô hình đe dọa.

## 5. Vòng đời seed: từ đăng ký đến thu hồi

Đối với HOTP/TOTP, **seed/shared secret là tài sản quan trọng nhất**. Mọi mã ngắn hạn đều được tính từ seed ấy và nonce tương ứng. Nếu seed bị lộ, việc đổi mật khẩu tài khoản **không tự khiến** các mã do kẻ tấn công tạo ra mất hiệu lực.

### 5.1. Đăng ký (binding/provisioning)

Một quy trình an toàn cần có:

1. Người dùng đã xác thực ở mức thích hợp để **thêm authenticator mới**; với tài khoản đặc quyền có thể cần xác thực lại mạnh và kiểm soát bổ sung.
2. Hệ thống tạo secret đủ mạnh bằng **bộ sinh số ngẫu nhiên mật mã**; mỗi authenticator có secret riêng.
3. Secret được cấp qua kênh an toàn, thường hiển thị dưới dạng **QR provisioning** hoặc mã nhập thủ công; màn hình này phải được bảo vệ khỏi người không có quyền.
4. Người dùng thêm secret vào ứng dụng/thiết bị đã chọn.
5. Hệ thống yêu cầu nhập một mã OTP hợp lệ để **chứng minh quá trình thiết lập thành công**.
6. Verifier ghi nhận authenticator đã liên kết, thời điểm tạo, thuộc tính và biện pháp thông báo phù hợp.
7. QR/seed không tiếp tục được hiển thị trong lịch sử, ảnh chụp, log hoặc hệ thống hỗ trợ.

**QR dùng cài TOTP không chỉ là “mã để quét”: nó có thể chứa trực tiếp seed dài hạn.** Ai sao chép được QR có thể nhập cùng seed trên thiết bị khác và tạo mã giống nhau. Không đính kèm QR thật vào ticket, email hoặc tài liệu đào tạo.

### 5.2. Lưu giữ seed đúng cách

Verifier cần có khả năng tính lại OTP, vì vậy thường phải giữ secret ở dạng **có thể dùng lại để thực hiện phép HMAC**, được bảo vệ bằng mã hóa/quản lý khóa và phân quyền hẹp.

Khác với mật khẩu mà verifier có thể lưu **hash một chiều**, chỉ hash seed theo kiểu lưu mật khẩu thường **không đủ** để verifier tái tạo TOTP/HOTP. Chính vì vậy xâm nhập kho seed hoặc tài khoản có quyền truy xuất seed là một rủi ro lớn.

Biện pháp nền tảng:

- Mã hóa seed khi lưu và bảo vệ khóa giải mã bằng hệ thống quản lý khóa phù hợp.
- Giới hạn quyền đọc seed tới thành phần verifier cần thiết; phân tách trách nhiệm quản trị.
- Không ghi seed vào log, trace, bản sao database không được bảo vệ hoặc telemetry.
- Kiểm tra quyền truy cập, lưu vết thao tác quản trị và có cơ chế xoay/thu hồi khi nghi ngờ lộ.
- Mỗi thiết bị/đăng ký nên có định danh rõ để thu hồi có chọn lọc.
- Xem xét backup/sync của ứng dụng OTP như một phần của mô hình đe dọa, không mặc định “không bao giờ sao chép được”.

### 5.3. Đổi điện thoại, đồng bộ và phục hồi

Khi người dùng đổi thiết bị:

- Ưu tiên quy trình **liên kết authenticator mới**, kiểm tra thành công rồi **thu hồi cái cũ** khi phù hợp.
- Nếu ứng dụng OTP hỗ trợ cloud sync, cần hiểu cách seed được mã hóa, quyền truy cập tài khoản đồng bộ, phương thức khôi phục và chính sách tổ chức.
- Không coi việc đồng bộ seed đồng nghĩa với “yếu tố sở hữu tuyệt đối không thể sao chép”.
- Với tài khoản nhạy cảm, cân nhắc nhiều authenticator được đăng ký độc lập và cơ chế dự phòng có cùng mức bảo vệ.
- Quy trình hỗ trợ khi mất thiết bị phải xác minh quyền kiểm soát tài khoản một cách tương xứng, không chỉ dựa vào thông tin công khai.

**Một seed được dùng trên hai điện thoại không tự trở thành hai yếu tố.** Đó thường là **hai bản sao của cùng một yếu tố sở hữu/khóa bí mật**.

## 6. Verifier kiểm tra OTP thế nào để “một lần” thực sự là một lần?

Một dịch vụ triển khai xác minh OTP phải coi đây là **trạng thái bảo mật**, không chỉ là phép so sánh chuỗi.

### 6.1. Quy trình khái niệm với HOTP/TOTP

~~~text
Bắt đầu từ một yêu cầu xác thực hợp lệ:
  1. Xác định tài khoản và authenticator đã đăng ký.
  2. Kiểm tra tài khoản, phiên/yêu cầu và giới hạn thử.
  3. Xác định các nonce hợp lệ trong cửa sổ nhỏ được phép.
  4. Tính mã kỳ vọng từ secret của authenticator.
  5. So sánh mã được gửi với giá trị kỳ vọng.
  6. Nếu khớp:
       - Kiểm tra nonce/mã chưa từng được chấp nhận.
       - Ghi nhận đã sử dụng và cập nhật bộ đếm/bước thời gian.
       - Chỉ sau đó hoàn tất sự kiện xác thực.
     Nếu không khớp:
       - Ghi nhận thất bại, áp dụng throttling phù hợp.
  7. Không lưu hoặc in mã thô trong log.
~~~

Đây là **giả mã kiến trúc**, không phải mã triển khai được chứng nhận an toàn. Trong hệ thống có nhiều phiên/replica, bước “chưa dùng → đánh dấu đã dùng → thành công” phải đủ **nguyên tử** để hai yêu cầu đồng thời không cùng tiêu thụ một mã.

### 6.2. Chống phát lại và chống đoán thử là hai cơ chế khác nhau

- **Replay resistance:** mã đã được chấp nhận không thể tiếp tục được chấp nhận lại khi còn hiệu lực.
- **Throttling/rate limiting:** kẻ tấn công không thể thử một lượng lớn mã sai để đoán được mã còn hợp lệ.

Một hệ thống có replay protection nhưng không có rate limit vẫn có thể bị brute force. Một hệ thống giới hạn số lần thử nhưng cho dùng cùng TOTP nhiều lần trong cửa sổ lại không đạt mục tiêu chống phát lại.

Theo NIST SP 800-63B-4, verifier OTP phải chỉ chấp nhận **mỗi mã một lần khi còn hiệu lực**. Với đầu ra có ít hơn 64 bit, phải có giới hạn số lần thử thất bại theo tài khoản. OTP 6 chữ số rõ ràng nằm trong trường hợp đó.

### 6.3. Vì sao sáu chữ số vẫn có thể đủ khi kiểm soát đúng?

Một mã thập phân 6 chữ số có khoảng **1.000.000 khả năng**. Với một mã hoàn toàn khó đoán và **một** giá trị hợp lệ, một lần đoán ngẫu nhiên có xác suất xấp xỉ:

~~~text
P(đoán trúng trong 1 lần) = 1 / 1.000.000 = 0,0001%

Nếu nỗ lực thử q lần và mỗi lần có w giá trị ứng viên được chấp nhận,
xác suất xấp xỉ cho q*w nhỏ so với 1.000.000 là:

P ≈ (q × w) / 1.000.000
~~~

Đây chỉ là **ước lượng minh họa**: xác suất thực tế phụ thuộc thuật toán, số cửa sổ, nonce, số phiên, cách xử lý trùng mã và rate limiting. Nó cho thấy tại sao việc chấp nhận nhiều bước thời gian hoặc cho thử hàng nghìn lần làm rủi ro tăng.

Đối với OTP được phát hành bởi verifier, mã cũng phải được sinh bằng **nguồn ngẫu nhiên mật mã**, không lấy từ thời gian hệ thống, bộ đếm tăng tuần tự hoặc số ngẫu nhiên thông thường có thể dự đoán.

### 6.4. Các kiểm soát vận hành bắt buộc xem xét

| Kiểm soát | Mục tiêu | Lỗi phổ biến |
|---|---|---|
| Giới hạn lần thử | Chặn brute force online | Reset số lần sai khi yêu cầu gửi lại mã |
| Hạn dùng | Giảm thời gian mã có thể bị lợi dụng | Giữ mã hợp lệ quá lâu |
| Tiêu thụ một lần | Chặn replay sau lần chấp nhận | Cho dùng cùng mã ở hai phiên đồng thời |
| Cửa sổ kiểm tra hẹp | Bù lệch đồng hồ/counter có kiểm soát | Mở quá rộng để giảm phiền người dùng |
| Gắn với đúng tài khoản/authenticator | Ngăn mã của người khác được dùng nhầm | Chỉ so sánh mã toàn cục, không kiểm tra đối tượng |
| Gắn yêu cầu xác thực/phiên với trạng thái server | Chặn mix-up và một số lạm dụng luồng | Hoàn tất login dù request context đã hết hạn |
| Bảo vệ seed | Chống tạo mã giả hàng loạt | Log QR provisioning, seed và bản sao |
| Kênh thu mã an toàn | Bảo vệ khi nhập mã | Gửi OTP trên kết nối không được xác thực |
| Audit hạn chế dữ liệu | Điều tra lạm dụng | Ghi nguyên OTP, seed, token vào log |

**Gắn OTP với đúng phiên trên máy chủ có ích**, nhưng nếu mã vẫn được người dùng gõ vào một trang giả, kẻ tấn công có thể relay ngay vào một phiên được tạo ở website thật. Vì thế các biện pháp trên **không tự biến OTP thành phishing-resistant**.

## 7. Mã OTP do máy chủ gửi: SMS, voice, ứng dụng và email

Khác với TOTP/HOTP tự tạo từ seed, mã gửi qua kênh khác thường có chu trình:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Dịch vụ/Verifier
    participant D as Thiết bị/kênh đã đăng ký
    U->>S: Bắt đầu yêu cầu xác thực
    S->>S: Tạo mã ngẫu nhiên và trạng thái yêu cầu
    S->>D: Gửi mã qua kênh thứ hai
    D-->>U: Hiển thị hoặc đọc mã
    U->>S: Chuyển mã trong phiên chính
    S->>S: Kiểm tra kênh, mã, hạn dùng, số lần thử
    alt Hợp lệ, chưa sử dụng
      S->>S: Tiêu thụ mã
      S-->>U: Hoàn tất bước xác thực
    else Không hợp lệ
      S-->>U: Từ chối
    end
~~~

Đây là mô hình **out-of-band (OOB)** khi kênh thứ hai là authenticator đủ điều kiện, được liên kết và được xác thực đúng; không phải cứ gửi một chuỗi số qua một nơi khác là đạt OOB theo tiêu chuẩn.

### 7.1. SMS/voice OTP: lợi về độ phủ, rủi ro về kênh điện thoại

Ưu điểm:

- Nhiều người dùng có điện thoại mà không cần cài app.
- Có thể làm giải pháp chuyển tiếp hoặc hỗ trợ nhóm người dùng nhất định.

Rủi ro:

- **SIM swap**, chuyển số, tái cấp SIM hoặc mất quyền kiểm soát số điện thoại.
- Chặn/đọc SMS trên thiết bị hoặc qua các thành phần trung gian.
- Không có sóng, roaming, trì hoãn nhận tin và lỗi nhà mạng.
- Kẻ giả mạo trang đăng nhập có thể lấy mã người dùng tự nhập.
- Kẻ gian lợi dụng hỗ trợ khách hàng để thay số điện thoại đã đăng ký.

**Theo NIST SP 800-63B-4, OOB qua PSTN (SMS/voice) là restricted authenticator.** Tổ chức phải đánh giá rủi ro, có phương án thay thế và xem tín hiệu SIM swap/number porting trước khi tin kênh này. Đổi số điện thoại đăng ký là **binding authenticator mới**, cần quy trình tương xứng. 

Không nên khẳng định mọi OTP SMS chắc chắn yếu đến mức không có giá trị: nó có thể giảm thiểu rủi ro dùng lại mật khẩu bị lộ. Nhưng cũng không được coi SMS ngang với mật mã ràng buộc website về chống phishing.

### 7.2. OTP qua email: không mặc nhiên là yếu tố thứ hai

Mã qua email hữu ích để **xác minh quyền nhận thư**, hoàn tất một số quy trình khôi phục hoặc thông báo hoạt động. Tuy nhiên:

- Hộp thư có thể chỉ được bảo vệ bằng cùng mật khẩu hoặc một phiên đã bị chiếm.
- Thư có thể được chuyển tiếp, truy cập từ nhiều thiết bị hoặc đọc qua tài khoản bên thứ ba.
- Hộp thư không chứng minh một authenticator sở hữu độc lập theo yêu cầu OOB.

NIST SP 800-63B-4 quy định **không được dùng email làm out-of-band authentication**; mã xác minh địa chỉ email hoặc recovery là trường hợp khác và không chịu cùng quy định như một sự kiện đăng nhập OOB. 

Vì thế một sản phẩm gửi mã tới email vẫn có thể gọi mã ấy là “OTP” theo nghĩa giao diện, nhưng **không được lấy tên gọi đó để tự tuyên bố đạt chuẩn MFA/AAL2**.

### 7.3. Quy tắc riêng cho mã OOB do verifier phát hành

NIST SP 800-63B-4 yêu cầu với OOB:

- Mã ngẫu nhiên có độ dài **ít nhất sáu chữ số thập phân hoặc tương đương**.
- Một yêu cầu xác thực OOB phải hoàn tất **không quá 10 phút**.
- Mã chỉ được chấp nhận **một lần** trong thời hạn.
- Nếu mã ngắn dưới 64 bit, phải giới hạn số lần thử thất bại theo tài khoản.
- **Phát hành lại mã không được reset số lần thất bại đã ghi nhận**.
- Với thông báo đẩy, phải có biện pháp chống lạm dụng số lượng/yêu cầu liên tiếp. 

**Mốc 10 phút là giới hạn trên cho OOB theo NIST**, không phải khuyến nghị rằng mọi OTP nên sống đủ 10 phút. Nhiều hệ thống dùng thời hạn ngắn hơn dựa trên rủi ro, tốc độ nhận tin và khả năng tiếp cận.

## 8. OTP có phải MFA hay không?

**OTP là một phương thức tạo/kiểm tra mã; MFA là thuộc tính của quá trình xác thực dùng các nhóm yếu tố độc lập.** Chúng không đồng nghĩa.

| Quy trình | Có thể kết luận gì? | Không nên kết luận gì? |
|---|---|---|
| Chỉ nhập TOTP từ ứng dụng đã đăng ký | Có thể xác minh quyền kiểm soát **một authenticator sở hữu** | Tự động là MFA hai yếu tố |
| Password + TOTP từ authenticator được liên kết hợp lệ | Có thể hình thành hai nhóm **biết + sở hữu** | Tự động chống phishing hoặc đạt mọi mức AAL |
| Password + một mật khẩu khác | Hai bí mật tri thức | Hai yếu tố độc lập |
| Password + mã email tới hộp thư có cùng điều kiện truy cập | Có thêm bước kiểm tra/kênh liên lạc | Mặc định đạt AAL2 theo NIST |
| Password + SMS OTP | Có thể là hai nhóm yếu tố khi thiết kế đáp ứng chuẩn | Chống phishing hoặc không có rủi ro SIM swap |
| Thiết bị OTP cần PIN/sinh trắc **trước mỗi lần sinh mã** | Có thể là **multi-factor OTP authenticator** | Chắc chắn đạt AAL3 |
| Passkey có user verification theo giao thức đủ điều kiện | Có thể kết hợp sở hữu + kích hoạt người dùng theo giao thức | Nó là OTP nhập tay |

### 8.1. Ứng dụng TOTP có khóa màn hình thì sao?

Việc điện thoại có PIN/vân tay là lớp bảo vệ tốt. Nhưng để tuyên bố một **multi-factor OTP authenticator** theo phân loại NIST, phải xem authenticator có thật sự yêu cầu **activation factor** đúng cơ chế **cho mỗi lần tạo mã** và verifier tin cậy vào phân loại ấy hay không.

Một ứng dụng tạo mã liên tục ngay cả khi điện thoại mở khóa không trở thành multi-factor OTP chỉ vì hệ điều hành từng có màn hình khóa. Ngược lại, password + TOTP vẫn có thể là một quá trình MFA hợp lệ vì yếu tố “biết” được verifier xác minh ở bước password, nếu những điều kiện độc lập và kỹ thuật khác đáp ứng.

**Cùng một điện thoại không tự động làm MFA vô hiệu**, nhưng việc lưu password, seed TOTP và mã khôi phục trong cùng một nơi bị chiếm quyền làm tăng rủi ro phụ thuộc chung. Phải đánh giá đường tấn công thực tế thay vì chỉ đếm thiết bị.

### 8.2. Quan hệ với AAL

NIST định nghĩa **Authenticator Assurance Levels (AAL)** dựa trên bằng chứng xác thực và yêu cầu kỹ thuật:

- **AAL1:** cho phép một hoặc nhiều yếu tố; OTP đơn yếu tố có thể là một phương thức phù hợp trong điều kiện cần thiết.
- **AAL2:** yêu cầu chứng minh hai nhóm yếu tố khác nhau và đáp ứng yêu cầu verifier/authenticator, giao thức, chống replay và các quy tắc liên quan. Password + TOTP **có thể** đáp ứng nếu triển khai đủ chuẩn; AAL2 còn phải cung cấp **một lựa chọn xác thực chống phishing**.
- **AAL3:** cần phương thức mật mã chống phishing với private key không thể xuất và các đặc tính bổ sung; **HOTP/TOTP nhập tay không thể tự tạo nên AAL3**.

Một tài khoản đăng ký TOTP không đồng nghĩa **mọi phiên** đều đạt AAL2: cần biết người dùng có thực sự hoàn tất quá trình hai yếu tố trong lần truy cập và bước khôi phục/nâng cấp quyền có đường vòng hay không.

## 9. Giới hạn cốt lõi của OTP trước các kiểu tấn công

### 9.1. Phishing thời gian thực và AiTM

~~~text
Người dùng             Website giả             Website thật
    |                      |                        |
    |-- password --------->|-- password ----------->|
    |<-- yêu cầu OTP ------|<-- yêu cầu OTP --------|
    |-- mã TOTP hiện tại ->|-- relay ngay ---------->|
    |                      |<-- phiên hợp lệ --------|
    |                      |
                 Kẻ tấn công đã đăng nhập trước khi mã hết hạn
~~~

Ví dụ trên minh họa **cơ chế lạm dụng**, không phải hướng dẫn triển khai tấn công. Khả năng replay sau khi mã đã dùng có thể bị chặn, nhưng **lần sử dụng đầu tiên** vẫn có thể bị kẻ tấn công chiếm qua relay.

NIST nêu rõ các OTP/OOB đòi người dùng **nhập tay kết quả xác thực** không được xem là phishing-resistant vì mã không được ràng buộc mật mã với verifier/phiên cụ thể như các giao thức thích hợp. 

**Bài học:** tránh quảng bá TOTP/SMS là “phishing-proof”. Với giao dịch giá trị cao hoặc tài khoản đặc quyền, cân nhắc WebAuthn/FIDO2 hoặc cơ chế mật mã có ràng buộc verifier theo chính sách.

### 9.2. Lộ seed hoặc mất quyền kiểm soát kênh nhận mã

- **Lộ seed TOTP/HOTP:** kẻ tấn công có thể tạo mã hợp lệ trong tương lai; cần thu hồi authenticator và cấp secret mới, không chỉ đợi mã cũ hết hạn.
- **SIM swap:** kẻ tấn công kiểm soát số điện thoại nhận SMS OTP; cần xử lý rủi ro thay số/nhà mạng.
- **Chiếm email:** nếu sản phẩm dựa vào email code như cơ chế đăng nhập/khôi phục, hộp thư bị chiếm có thể làm mất lớp kiểm soát ấy.
- **Compromise verifier:** với HOTP/TOTP, verifier thường giữ secret đối xứng, nên xâm nhập thành phần có quyền giải mã seed có thể ảnh hưởng nhiều tài khoản.

### 9.3. Dùng lại mã, race condition và nhiều cửa sổ

Hai yêu cầu có thể đồng thời gửi cùng một mã đến hai node dịch vụ. Nếu cả hai chỉ kiểm tra “chưa dùng” rồi cùng đánh dấu sau, mã có thể được chấp nhận hai lần.

Thiết kế verifier phải bảo đảm cập nhật trạng thái tiêu thụ ở kho đồng bộ hoặc cơ chế tương đương **trước khi phát hành thành công**. Với HOTP cần quản lý counter, với TOTP cần quản lý bước/mã đã sử dụng trong cửa sổ hợp lệ. Những chi tiết này thường không hiện trên giao diện nhưng quyết định tính “one-time” thật.

### 9.4. Session hijacking và đường vòng khôi phục

Ngay cả khi OTP bảo vệ bước đăng nhập, hệ thống vẫn có thể bị:

- Đánh cắp session cookie hoặc token sau xác thực.
- Phần mềm độc hại điều khiển phiên đã đăng nhập.
- CSRF/lỗi phân quyền cho phép thao tác không cần xác thực lại.
- Support vô hiệu hóa MFA sau một cuộc gọi giả mạo.
- Cho phép thay đổi số điện thoại/đăng ký lại OTP bằng mật khẩu đơn lẻ.

**OTP không thay thế quản lý phiên, chống gian lận giao dịch, kiểm soát quyền và quy trình khôi phục an toàn.**

## 10. Đánh giá theo trường hợp sử dụng

Chọn phương thức nên dựa vào **mức thiệt hại nếu giả mạo**, khả năng tiếp cận, điều kiện offline và mô hình đe dọa, không chỉ chi phí gửi SMS.

| Bối cảnh | OTP có ích ra sao? | Giới hạn hoặc lựa chọn mạnh hơn cần cân nhắc |
|---|---|---|
| Dịch vụ phổ thông, người dùng chưa có authenticator mạnh | Password + TOTP có thể giảm rủi ro chỉ lộ password | Cần cung cấp lựa chọn chống phishing và recovery an toàn khi yêu cầu AAL2 |
| Người dùng không có sóng điện thoại | Ứng dụng TOTP/token HOTP vẫn có thể tạo mã offline | Cần quản lý seed, đồng hồ/counter, phương án dự phòng |
| Người dùng ít thiết bị, khó cài ứng dụng | SMS có độ phủ nhất định | PSTN restricted, SIM swap, roaming; đưa ra phương thức thay thế |
| Nhân viên truy cập dữ liệu nội bộ nhạy cảm | TOTP là một bước chuyển từ chỉ dùng password | Cân nhắc passkey/khóa bảo mật chống phishing, bảo vệ endpoint |
| Quản trị viên cấp lại tài khoản cho người khác | OTP đơn lẻ không đủ để đánh giá rủi ro | Xem xét xác thực mật mã mức cao, phê duyệt, audit và phân tách nhiệm vụ |
| Thay đổi tài khoản nhận tiền | OTP có thể dùng trong step-up nếu chính sách cho phép | Cần chống session hijack, kiểm soát giao dịch và xác nhận ngữ cảnh |
| Máy công cộng hoặc thiết bị dùng chung | OTP làm tăng ma sát cho kẻ chỉ biết password | Không để lộ seed trên màn hình công cộng; đăng xuất/khóa phiên |
| Dịch vụ đăng nhập không mật khẩu bằng email code | Giảm nhu cầu nhớ password | Chỉ chứng minh quyền vào mailbox theo thiết kế; không tự là MFA chống phishing |

**“Cần giao dịch xác nhận” không đồng nghĩa “cần gửi một OTP bất kỳ”.** Nếu mã không gắn mật mã với nội dung giao dịch, kẻ tấn công có thể lừa người dùng nhập mã mà không hiểu hành động đang được phê duyệt.

## 11. Danh sách kiểm tra cho hệ thống triển khai OTP

Một đánh giá chuyên môn cần dựa vào **bằng chứng triển khai**. Danh sách này không phải “mẫu code” mà là bộ câu hỏi cho kiến trúc, kiểm thử và vận hành.

### 11.1. Cấp phát và lưu trữ

- [ ] Seed HOTP/TOTP được sinh bằng nguồn ngẫu nhiên mật mã, không dùng chung giữa các authenticator không cần thiết.
- [ ] Seed và QR provisioning được truyền qua kênh bảo vệ, không nằm trong URL/log/ticket có thể truy cập rộng.
- [ ] Người dùng phải xác minh quyền trước khi liên kết thiết bị mới; xác nhận OTP thử sau provisioning.
- [ ] Verifier bảo vệ secret đối xứng bằng mã hóa, kiểm soát quyền và audit phù hợp.
- [ ] Có thể thu hồi từng authenticator và cấp secret mới khi mất thiết bị/lộ seed.
- [ ] Backup/sync của OTP app được đánh giá như nguồn sao chép seed.
- [ ] Có thông báo bảo mật khi thêm/gỡ authenticator, phù hợp với rủi ro và quyền riêng tư.

### 11.2. Xác minh và chống lạm dụng

- [ ] Mã được kiểm tra trong **phạm vi tài khoản + authenticator + yêu cầu xác thực** thích hợp.
- [ ] Verifier chỉ chấp nhận mã **một lần**, kể cả khi request song song hoặc retry.
- [ ] Có thời hạn và cửa sổ kiểm tra phù hợp; không chấp nhận mã quá cũ.
- [ ] Có giới hạn số lần thử thất bại, được thực thi trên nhiều phiên/node và không bị reset bởi resend.
- [ ] Các phản hồi lỗi không tiết lộ tài khoản có tồn tại hoặc mã gần đúng hay không.
- [ ] Có kiểm tra đồng hồ/lệch counter; xử lý hỗ trợ không tự động tắt MFA.
- [ ] Các kênh thu mã sử dụng truyền thông có bảo vệ và xác thực.
- [ ] Log chỉ lưu loại kết quả, thời điểm, metadata cần thiết; **không lưu mã/seed bản rõ**.

### 11.3. Chống hạ cấp và vòng đời

- [ ] Người dùng không thể bỏ OTP hoặc thêm thiết bị mới bằng quy trình yếu hơn mà không có đánh giá rủi ro.
- [ ] Recovery codes được phát hành, lưu trữ, tiêu thụ một lần và thu hồi theo chính sách.
- [ ] Nhân viên hỗ trợ không có đường bypass tùy ý; thao tác đặc quyền cần phê duyệt, audit.
- [ ] Với tài nguyên cần AAL2, có lựa chọn chống phishing theo yêu cầu NIST và người dùng được khuyến khích sử dụng.
- [ ] Với tài nguyên cần mức cao hơn, không tuyên bố HOTP/TOTP nhập tay là AAL3.
- [ ] Có thử nghiệm accessibility: người dùng không smartphone, thị lực hạn chế, mạng yếu, đồng hồ lệch.
- [ ] Có phương án xử lý gian lận và sự cố lộ seed/chiếm số điện thoại.

## 12. Bài thực hành đánh giá kiến trúc

### Tình huống A — TOTP dùng hai lần trong 30 giây

Dịch vụ chọn bước TOTP 30 giây. Người dùng nhập mã lúc 10:00:05, đăng nhập thành công. Cùng mã ấy được gửi lần nữa lúc 10:00:14 và cũng thành công.

**Câu hỏi:** sai ở đâu? Việc “mã tự đổi sau 30 giây” đã đủ chống replay chưa?

**Phân tích mong đợi:** verifier chưa thực hiện **single-use acceptance** cho mã/bước đã chấp nhận, hoặc xử lý song song sai. Phải từ chối lần thứ hai dù thời hạn chưa kết thúc; kiểm thử cả các node backend chạy đồng thời.

### Tình huống B — HOTP bị lệch bộ đếm

Token HOTP đã tạo ba mã nhưng người dùng không dùng chúng. Sau đó người dùng bấm lần thứ tư và nhận mã mới, hệ thống báo sai.

**Câu hỏi:** cần xử lý ra sao? Có nên tăng cửa sổ kiểm tra lên vô hạn?

**Phân tích mong đợi:** đây có thể là sai lệch counter. Có thể dùng một cửa sổ look-ahead **có giới hạn**, thủ tục đồng bộ lại an toàn và throttling; không giữ vô hạn các mã quá cũ hoặc cho thử không giới hạn.

### Tình huống C — Phishing qua trang đăng nhập giả

Một nhân viên nhận email dẫn đến trang giả. Nhân viên nhập password và TOTP; mã được chuyển tiếp ngay đến trang thật.

**Câu hỏi:** tại sao OTP “dùng một lần” không cản được? Giải pháp dài hạn là gì?

**Phân tích mong đợi:** kẻ tấn công đã sử dụng mã **trước hoặc thay cho người dùng thật**. Replay resistance sau khi mã được tiêu thụ không cản relay thời gian thực. Giải pháp gồm xác thực chống phishing theo giao thức như WebAuthn/FIDO2, bảo vệ phiên, phát hiện bất thường và nâng cao cảnh giác.

### Tình huống D — Tài khoản bị thay số điện thoại

Một người tự nhận là khách hàng gọi hỗ trợ yêu cầu đổi số nhận SMS OTP. Sau cuộc gọi, họ yêu cầu đặt lại mật khẩu và đăng nhập thành công.

**Câu hỏi:** sai ở kênh OTP hay quy trình quản trị authenticator?

**Phân tích mong đợi:** rủi ro cốt lõi là **binding lại số điện thoại như authenticator mới** mà không xác minh đủ mức. Phải kiểm soát thay số, theo dõi tín hiệu SIM swap, giới hạn quyền hỗ trợ, thông báo và điều tra.

### Tình huống E — Thiết bị không có Internet

Ứng dụng OTP trên điện thoại không kết nối mạng, vẫn hiển thị TOTP đều đặn; mã bị từ chối sau khi người dùng thay múi giờ và chỉnh giờ thủ công.

**Câu hỏi:** ứng dụng có cần Internet để tạo mã không? Vì sao hệ thống có thể từ chối?

**Phân tích mong đợi:** TOTP dựa vào seed và **thời gian**, không cần nhận dữ liệu mạng liên tục. Từ chối có thể vì lệch đồng hồ; cần đồng bộ thời gian chính xác, không mở rộng cửa sổ tùy tiện hoặc gửi seed cho nhân viên hỗ trợ.

## 13. Ma trận kiểm thử nghiệm thu

| Mã | Thử nghiệm | Kết quả mong đợi |
|---|---|---|
| T01 | TOTP đúng, chưa dùng, trong cửa sổ hợp lệ | Chấp nhận một lần |
| T02 | Gửi lại TOTP đã chấp nhận trong cùng bước thời gian | **Từ chối** |
| T03 | Hai yêu cầu gửi cùng TOTP đồng thời tới hai node | Tối đa một yêu cầu được chấp nhận |
| T04 | TOTP quá hạn hoặc ngoài cửa sổ | Từ chối, không mở rộng tự động |
| T05 | Đồng hồ lệch nhẹ trong dung sai đã thiết kế | Có thể chấp nhận theo policy, chỉ một lần |
| T06 | Đoán sai liên tiếp hoặc trên nhiều phiên | Throttling/lockout phù hợp, có audit |
| T07 | Xin gửi lại mã ngẫu nhiên sau khi thử sai nhiều lần | **Không** reset bộ đếm thất bại |
| T08 | HOTP trong look-ahead window được chấp nhận | Counter được cập nhật đúng, mã cũ hết giá trị |
| T09 | HOTP ngoài cửa sổ đã cho | Từ chối hoặc vào quy trình resync an toàn |
| T10 | Thử mã OTP của tài khoản A trên tài khoản B | Từ chối |
| T11 | QR/seed xuất hiện trong log hoặc ảnh chụp hỗ trợ | **Fail kiểm soát bảo mật**, khắc phục và rotate seed |
| T12 | Người dùng thay thiết bị, hủy authenticator cũ | Authenticator bị thu hồi không đăng nhập được |
| T13 | Hỗ trợ cố đổi số SMS mà không xác minh đủ | Chặn, ghi audit và yêu cầu quy trình đúng |
| T14 | Website giả dụ nhập mã mới được tạo | Bài đánh giá **không** được tuyên bố OTP chống phishing |
| T15 | Đăng nhập bằng email code nhưng sản phẩm gắn nhãn “MFA chuẩn NIST” | Kiểm toán yêu cầu chỉnh nhãn/chính sách |
| T16 | Người dùng không có smartphone hoặc mạng di động | Có phương thức thay thế phù hợp mức rủi ro |

**Không dùng seed, mã OTP hoặc số điện thoại thật trong bộ test công khai.** Tạo tài khoản và mã giả trong môi trường thử được ủy quyền. Với bài kiểm thử chống đoán thử, chọn giới hạn nhỏ và không tạo lưu lượng gây ảnh hưởng dịch vụ thật.

### 13.1. Bằng chứng nên lưu khi nghiệm thu

- Phiên bản tiêu chuẩn và thiết kế giao thức được áp dụng.
- Loại authenticator: HOTP, TOTP, OOB, recovery.
- Các tham số đã được chấp thuận: độ dài, thời hạn/cửa sổ, số lần thử và chính sách resend.
- Thiết kế quản lý seed, quyền truy cập, ghi nhận single-use và hành vi nhiều node.
- Kết quả test từng trường hợp, không chứa mã thật.
- Quy trình đăng ký, mất thiết bị, thu hồi và giám sát gian lận.
- Ngoại lệ đã được chủ sở hữu rủi ro phê duyệt, có thời hạn và biện pháp bù đắp.

**Đạt test chức năng mã hợp lệ không đồng nghĩa hoàn tất đánh giá bảo mật.** Những quy trình như thêm thiết bị và reset MFA có thể quyết định đường tấn công dễ nhất.

## 14. Các hiểu nhầm cần tránh

| Hiểu nhầm | Sự thật |
|---|---|
| “OTP là MFA.” | OTP là cơ chế mã; MFA đòi hai nhóm yếu tố hoặc authenticator đa yếu tố đủ điều kiện |
| “Hai mã OTP là hai yếu tố.” | Hai mã thuộc cùng một yếu tố/kênh không tự tạo hai nhóm yếu tố |
| “TOTP sáu chữ số chắc chắn an toàn vì có một triệu mã.” | Còn phải giới hạn số lần thử, cửa sổ, bảo vệ seed và kênh thu |
| “TOTP cần Internet để chạy.” | Authenticator tính cục bộ bằng seed và đồng hồ |
| “TOTP chỉ dùng một lần vì sau 30 giây mã tự đổi.” | Verifier phải chống dùng lại **ngay trong thời gian còn hiệu lực** |
| “HOTP không có vấn đề đồng bộ.” | Counter có thể lệch khi tạo mã nhưng không sử dụng |
| “Mã SMS giống hệt mã TOTP.” | SMS thường là mã ngẫu nhiên được gửi; cơ chế sinh và rủi ro khác |
| “Mã email tự động là MFA độc lập.” | Hộp thư không phải OOB authenticator được NIST chấp nhận cho đăng nhập |
| “OTP bảo vệ khỏi phishing.” | Mã nhập tay có thể bị relay trực tiếp |
| “Chỉ bị lộ một mã, không đáng lo.” | Một mã còn hợp lệ có thể bị kẻ tấn công dùng trước chủ tài khoản |
| “Bị lộ seed thì cứ chờ mã hết hạn.” | Seed cho phép tạo **nhiều mã tương lai**; phải thu hồi/cấp mới |
| “Có MFA thì không thể chiếm tài khoản.” | Còn session hijack, malware, SIM swap, recovery bypass và lỗi phân quyền |
| “Thêm mã vào SMS là đã đạt AAL3.” | AAL3 cần các yêu cầu mật mã, chống phishing và bảo vệ khóa khác |

## 15. Câu hỏi tự kiểm tra và tiêu chí đạt

1. OTP khác mật khẩu tĩnh ở điểm nào? Nó có tự xác minh danh tính pháp lý không?
2. Trong HOTP, giá trị nào thay đổi sau khi tạo mã? Khi nào verifier phải cập nhật nó?
3. Trong TOTP, điều gì xảy ra khi đồng hồ authenticator lệch 50 giây?
4. Vì sao cùng TOTP có thể hiển thị 30 giây mà vẫn chỉ được chấp nhận một lần?
5. Tại sao số lần thử sai phải được giới hạn xuyên phiên và không reset khi người dùng gửi lại mã?
6. Vì sao seed TOTP/HOTP phải được giữ bí mật, và chuyện gì xảy ra khi QR provisioning bị chụp?
7. Đăng nhập bằng password + TOTP khác đăng nhập chỉ bằng TOTP như thế nào về số nhóm yếu tố?
8. Email OTP, SMS OTP và TOTP khác nhau về người tạo mã, kênh nhận và rủi ro nào?
9. Vì sao mã OTP không được xem là phishing-resistant theo NIST?
10. Khi khách hàng mất điện thoại, làm thế nào để tránh quy trình recovery trở thành đường vòng bypass MFA?
11. Khi dịch vụ chạy nhiều backend, điều kiện nào giúp chống hai yêu cầu cùng tiêu thụ một OTP?
12. Với tài khoản quản trị quan trọng, lúc nào nên chọn phương thức mật mã chống phishing thay vì OTP nhập tay?

**Tiêu chí đạt:** Người học phân biệt HOTP/TOTP và mã OOB; giải thích được shared secret, nonce, window, expiry, single-use, rate limiting; nhận diện đúng giới hạn phishing/AiTM và rủi ro seed/SIM/recovery; biết đề xuất lựa chọn thay thế theo rủi ro mà không nhầm OTP với MFA hoặc AAL.

## 16. Tổng kết và nguồn tham khảo

**OTP giảm giá trị của một mã bị quan sát sau khi nó hết hạn hoặc đã được chấp nhận**, đồng thời tạo lớp phòng thủ quan trọng khi kết hợp hợp lệ với các yếu tố khác. HOTP dựa trên **bộ đếm**, TOTP dựa trên **thời gian**, còn SMS/app OOB thường truyền **mã ngẫu nhiên do verifier phát hành**. Dù dùng loại nào, việc chấp nhận một lần, kiểm soát đoán thử, bảo vệ seed/kênh nhận và khôi phục an toàn là điều kiện không thể bỏ qua.

**Giới hạn căn bản:** OTP được nhập tay **không ràng buộc mật mã với verifier thật**, vì vậy có thể bị relay trong tấn công phishing thời gian thực. Khi rủi ro giả mạo cao, hãy đánh giá các giao thức chống phishing như WebAuthn/FIDO2 và bảo vệ phiên/ủy quyền, thay vì tiếp tục cộng thêm mã ngắn.

**Nguồn kỹ thuật chính thức:**

- [RFC 4226 — HOTP: An HMAC-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc4226): thuật toán theo bộ đếm, look-ahead window, đồng bộ và throttling.
- [RFC 6238 — TOTP: Time-Based One-Time Password Algorithm](https://www.rfc-editor.org/rfc/rfc6238): thuật toán theo thời gian, bước thời gian, độ trễ và cửa sổ kiểm tra.
- [NIST SP 800-63B-4 — Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): single/multi-factor OTP, out-of-band, PSTN restriction, single-use, throttling và các yêu cầu xác minh.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 và mối quan hệ giữa MFA và phishing resistance.
- [NIST SP 800-63B-4 — Phishing Resistance và Replay Resistance](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/#phishing-resistance): yêu cầu ràng buộc verifier và giới hạn của mã nhập tay.
- [W3C Web Authentication (WebAuthn)](https://www.w3.org/TR/webauthn-3/): ví dụ giao thức khóa công khai có cơ chế ràng buộc RP/website để chống phishing khi triển khai đúng.

