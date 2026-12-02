# Tính độc lập của các yếu tố và những lỗi đếm yếu tố trong xác thực đa yếu tố

Một hệ thống yêu cầu người dùng nhập mật khẩu, nhập PIN rồi trả lời câu hỏi bí mật. Giao diện có ba bước, nhưng kẻ tấn công biết được thông tin người dùng ghi nhớ có thể vượt qua cả ba. Ở hệ thống khác, người dùng nhập mật khẩu và xác nhận trên một thiết bị đã đăng ký; tuy chỉ có hai thao tác, hai bằng chứng có thể thuộc **hai loại yếu tố xác thực khác nhau**. Số ô nhập liệu, số màn hình và số thông báo **không phải** thước đo số yếu tố.

Bài học này tập trung vào **tính độc lập của các yếu tố** (*factor independence*) và những cách **đếm nhầm yếu tố** khi thiết kế, triển khai hoặc đánh giá xác thực đa yếu tố (*multi-factor authentication — MFA*). Nội dung thuộc lĩnh vực an toàn thông tin nói chung, không phụ thuộc ngôn ngữ lập trình, hệ điều hành, nhà cung cấp dịch vụ hay một sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau khi hoàn thành bài, bạn có thể:

1. Phân biệt **yếu tố xác thực**, **bằng chứng xác thực**, **bộ xác thực** (*authenticator*), **bước xác thực** và **kênh giao tiếp**.
2. Nhận biết ba nhóm yếu tố phổ biến: **điều người dùng biết**, **vật/nguyên liệu mật mã người dùng sở hữu hoặc kiểm soát**, và **đặc điểm sinh trắc của người dùng**.
3. Xác định tại sao hai bằng chứng cùng một nhóm thường **không tạo thành MFA**, dù có hai mật khẩu, hai mã hoặc hai thiết bị.
4. Đánh giá tính độc lập dựa trên **đường chiếm quyền**, **nguồn quản lý bí mật**, **cơ chế khôi phục** và **cách bên xác minh kiểm tra bằng chứng**.
5. Phân tích đúng các trường hợp mật khẩu kết hợp TOTP, SMS OTP, email OTP, thông báo đẩy, sinh trắc học và passkey.
6. Giải thích vì sao **MFA có hai nhóm yếu tố** chưa đồng nghĩa với **mức bảo đảm xác thực cao** hoặc khả năng chống lừa đảo phishing.
7. Thiết kế danh sách kiểm tra và bài thử nghiệm để phát hiện **MFA hình thức**, điểm yếu trong đăng ký yếu tố, đổi thiết bị và khôi phục tài khoản.

## 2. Yếu tố xác thực là gì?

**Yếu tố xác thực** là một loại bằng chứng cho phép hệ thống kiểm tra người thực hiện yêu cầu đăng nhập có quyền kiểm soát một bí mật, một bộ xác thực hoặc một đặc điểm gắn với chủ thể đã đăng ký hay không.

Mô hình ba nhóm phổ biến:

| Nhóm | Tên tiếng Anh | Bản chất | Ví dụ |
| --- | --- | --- | --- |
| **Kiến thức** | *Something you know* | Thông tin mà người dùng biết | Mật khẩu, PIN được kiểm tra như bí mật, mật khẩu ghi nhớ |
| **Sở hữu/kiểm soát** | *Something you have* | Kiểm soát một thiết bị hoặc khóa/bộ xác thực đã đăng ký | Khóa bảo mật, thiết bị sinh OTP, ứng dụng xác thực có seed riêng, thẻ thông minh |
| **Sinh trắc** | *Something you are* | Đặc điểm cơ thể hoặc hành vi được kiểm tra bằng cơ chế sinh trắc | Vân tay, khuôn mặt, mống mắt |

Ba nhóm giúp thảo luận MFA, nhưng **chỉ tên nhóm không đủ** để kết luận cơ chế an toàn. Ví dụ, một mã OTP được nhập bằng tay là một *chuỗi số*; để phân loại đúng, phải xem mã đó được tạo ra hoặc nhận từ **bộ xác thực nào**, ai có thể truy cập bộ xác thực và bên xác minh kiểm tra nó bằng cách nào.

### 2.1. Những thứ thường bị hiểu nhầm là yếu tố

- **Tên đăng nhập, địa chỉ email hoặc số điện thoại:** thường là định danh để tìm tài khoản; tự chúng không chứng minh quyền kiểm soát.
- **CAPTCHA:** chủ yếu giúp hạn chế bot, không xác minh người dùng sở hữu một yếu tố đã đăng ký.
- **Địa chỉ IP, vị trí, loại trình duyệt hoặc dấu vân tay thiết bị thụ động:** tín hiệu rủi ro/ngữ cảnh, không nên tự được tính là yếu tố độc lập.
- **Nút “Tôi đồng ý” hoặc bước xác nhận cảnh báo:** là tương tác, không mặc nhiên tạo ra bằng chứng xác thực mới.
- **Mã giao dịch hoặc mã dự phòng:** phải xem nguồn phát hành và quyền truy cập; không mặc định đó là một loại yếu tố khác.
- **Số lần hỏi lại mật khẩu:** vẫn chỉ chứng minh cùng một bí mật kiến thức nếu không có bằng chứng mới.

**Quy tắc:** hãy hỏi *“Hệ thống vừa kiểm tra quyền kiểm soát điều gì?”*, thay vì *“Người dùng vừa nhập thêm gì?”*.

## 3. Phân biệt năm khái niệm thường bị trộn lẫn

| Khái niệm | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Yếu tố (*factor*)** | Bằng chứng thuộc nhóm nào? | Kiến thức, sở hữu, sinh trắc |
| **Bộ xác thực (*authenticator*)** | Công cụ hoặc bí mật nào tạo/cung cấp bằng chứng? | Khóa FIDO, ứng dụng OTP, mật khẩu |
| **Bước (*step*)** | Có bao nhiêu lần tương tác? | Nhập mật khẩu, mở ứng dụng, bấm xác nhận |
| **Kênh (*channel*)** | Bằng chứng đi qua đường nào? | Trình duyệt, ứng dụng, SMS, API |
| **Mức bảo đảm (*assurance*)** | Mức tin cậy của toàn bộ quá trình xác thực là bao nhiêu? | Phụ thuộc cơ chế, chống giả mạo, đăng ký và phục hồi |

Ví dụ người dùng nhập hai mật khẩu độc lập trên hai trang khác nhau:

~~~text
Bước 1: nhập mật khẩu A  --> kiến thức
Bước 2: nhập mật khẩu B  --> kiến thức
                              |
                              v
             Hai bước, hai bí mật,
             nhưng vẫn cùng một nhóm yếu tố
~~~

Ngược lại, một bộ xác thực mật mã yêu cầu người dùng mở khóa cục bộ bằng PIN hoặc sinh trắc rồi ký thử thách từ máy chủ có thể cung cấp **bằng chứng đa yếu tố trong một nghi thức xác thực**, nếu chính sách và cơ chế xác minh chứng minh được các thuộc tính cần thiết. Vì vậy **một lần chạm** cũng không đủ để nói đó là xác thực một yếu tố.

## 4. “Độc lập” có hai nghĩa cần đánh giá riêng

Khi nói “hai yếu tố độc lập”, nên tách **tính khác loại** và **tính độc lập về nguy cơ bị chiếm quyền**.

### 4.1. Khác loại: không cùng một nhóm

Ví dụ:

- Mật khẩu + PIN kiểm tra độc lập tại máy chủ: **kiến thức + kiến thức**.
- Vân tay + nhận diện khuôn mặt: **sinh trắc + sinh trắc**.
- Hai mã lấy từ hai thiết bị TOTP: thông thường là **sở hữu + sở hữu**.
- Mật khẩu + mã TOTP từ authenticator đã đăng ký: có thể là **kiến thức + sở hữu**.

Hai nhóm khác nhau là một phần quan trọng của MFA. Tuy nhiên, **đủ hai tên nhóm trên sơ đồ không có nghĩa cơ chế triển khai đã thực sự xác minh được cả hai**.

### 4.2. Độc lập trước tấn công: không cùng bị phá bởi một đường đơn giản

Giả sử người dùng có mật khẩu và ứng dụng OTP, nhưng cả mật khẩu lẫn bí mật tạo OTP đều được đồng bộ vào một kho đám mây mà kẻ tấn công đã chiếm tài khoản. Nhìn trên giấy, đó vẫn là hai loại yếu tố; **trong mô hình đe dọa cụ thể**, một đường xâm nhập có thể làm lộ cả hai.

Các dạng phụ thuộc thường gặp:

- Hai bí mật được lưu chung trong cùng kho không được bảo vệ đúng mức.
- Cả hai bước đều có thể bị vượt qua bằng một email khôi phục đã bị chiếm.
- Thiết bị sở hữu OTP đồng thời bị mở khóa và điều khiển bởi mã độc.
- Tác nhân tấn công điều khiển phiên trình duyệt, dẫn người dùng qua quy trình phishing để chuyển tiếp cả mật khẩu lẫn OTP.
- Bộ xác thực mới có thể được đăng ký chỉ bằng quyền truy cập phiên đăng nhập hiện tại, không cần kiểm tra bổ sung.

**Tính khác loại** là đặc điểm phân loại; **tính độc lập thực tế** là nhận định bảo mật theo đường tấn công. Cần kiểm tra cả hai.

### 4.3. Minh họa bằng xác suất, không dùng để đoán phần trăm an toàn

Gọi:

- \(K\): sự kiện kẻ tấn công vượt qua yếu tố kiến thức.
- \(P\): sự kiện kẻ tấn công vượt qua yếu tố sở hữu.

Nếu cả hai thực sự được yêu cầu và không có đường bỏ qua, một đường chiếm tài khoản có thể cần đồng thời \(K\) và \(P\). Khi ấy:

\[
\Pr(K\cap P)=\Pr(K)\Pr(P\mid K)
\]

Chỉ trong mô hình độc lập thống kê mới có thể thay \(\Pr(P\mid K)\) bằng \(\Pr(P)\). Với mật khẩu và OTP cùng bị đánh cắp qua một trang phishing, hoặc cả hai nằm trong một thiết bị đã bị chiếm, giả định đó có thể **không đúng**.

Đây là công cụ tư duy để phát hiện **rủi ro tương quan**, không phải công thức cấp điểm MFA cho một dịch vụ thực. Không tự nhân hai phần trăm ước đoán rồi tuyên bố nguy cơ bị chiếm tài khoản đã giảm theo đúng con số đó.

## 5. Quy trình nhận diện yếu tố trước khi đếm

Với **mỗi bước**, người đánh giá cần ghi:

1. Người dùng trình ra bằng chứng gì?
2. Bằng chứng xuất phát từ bí mật, thiết bị hay đặc điểm nào?
3. Ai tạo, đăng ký và nắm quyền kiểm soát bí mật hoặc bộ xác thực?
4. Hệ thống xác minh **thuộc tính nào** bằng kiểm tra mật mã hoặc kiểm tra thích hợp?
5. Bước này có dùng cùng yếu tố hoặc cùng đường chiếm quyền với bước trước không?
6. Có nhánh dự phòng, khôi phục, “remember this device” hoặc hỗ trợ viên nào cho phép vượt qua không?

Sơ đồ quyết định:

~~~text
Yêu cầu đăng nhập có nhiều bước?
             |
             v
Từng bước xác minh điều gì?
             |
       +-----+-------+
       |             |
  Chỉ UI/ngữ cảnh    Bằng chứng xác thực
       |             |
       v             v
 Không tính      Phân loại yếu tố
                     |
                     v
              Có đủ nhóm khác nhau?
                 /          \
              Không          Có
                |            |
                v            v
            Không nên     Kiểm tra độc lập,
            gọi là MFA    binding, replay,
                          recovery, bypass
                              |
                              v
                      Đánh giá mức bảo đảm
~~~

Một hệ thống có thể sử dụng cơ chế khác mô hình ba nhóm truyền thống; khi đó cần đối chiếu định nghĩa của tiêu chuẩn và loại authenticator thực tế, không cố gán nhãn để “đếm cho đủ”.

## 6. Bảng lỗi đếm yếu tố phổ biến

| Cơ chế đưa ra | Cách đếm dễ sai | Đánh giá đúng hơn |
| --- | --- | --- |
| Mật khẩu + PIN máy chủ | “Hai mã bí mật = 2FA” | Hai bằng chứng **kiến thức**; không có nhóm thứ hai |
| Mật khẩu + câu hỏi bí mật | “Hai câu trả lời = MFA” | Cùng nhóm **kiến thức**; câu trả lời còn dễ bị suy đoán/lộ |
| Vân tay + khuôn mặt | “Hai cách sinh trắc = hai yếu tố khác loại” | Hai phương thức **sinh trắc**, không phải hai nhóm |
| Hai ứng dụng sinh OTP trên hai máy | “Hai điện thoại = 2FA” | Thông thường cùng nhóm **sở hữu**; cần yếu tố khác nếu yêu cầu MFA |
| Mật khẩu + TOTP trong ứng dụng độc lập | “Chắc chắn tuyệt đối an toàn” | Có thể là **kiến thức + sở hữu**, nhưng phải kiểm tra seed, phishing, khôi phục |
| Mật khẩu + SMS OTP | “Kháng phishing vì có SMS” | Có hai nhóm theo cách triển khai thông thường, nhưng SMS dễ chịu SIM swap/chuyển tiếp mã |
| Mật khẩu + mã gửi email | “Email tạo thêm một thiết bị” | Email chứng minh truy cập hộp thư; thường **không bảo đảm** một nhóm sở hữu độc lập |
| Email OTP + SMS OTP | “Hai kênh nghĩa là hai yếu tố” | Khác kênh không chứng minh khác nhóm hoặc khác đường chiếm quyền |
| Mật khẩu + CAPTCHA | “CAPTCHA là yếu tố thứ hai” | CAPTCHA **không** là yếu tố xác thực |
| Mật khẩu + nhận diện IP | “IP quen thuộc là sở hữu” | IP thường chỉ là **tín hiệu ngữ cảnh** |
| Mật khẩu + bấm “Approve” vô danh | “Bấm nút là xác minh thiết bị” | Chỉ là yếu tố nếu có bằng chứng ràng buộc với authenticator đã đăng ký |
| Thẻ bảo mật có PIN cục bộ | “PIN luôn là yếu tố độc lập được server thấy” | Có thể là **multi-factor authenticator** nếu cơ chế chứng minh việc kích hoạt cục bộ |
| Passkey + user verification | “Mọi passkey mặc nhiên tương đương mức bảo đảm cao nhất” | Phải xét bảo vệ khóa, UV, đồng bộ, phục hồi, thiết bị và chính sách verifier |

Hai điểm cần nhớ: **đếm theo nhóm bằng chứng, không theo số thiết bị**, và **mức bảo đảm cần xét cách các nhóm bị vượt qua**.

## 7. Mật khẩu và PIN: vì sao không phải hai yếu tố?

Ví dụ ngân hàng nội bộ yêu cầu:

~~~text
Bước 1: nhập password
Bước 2: nhập PIN giao dịch ghi nhớ
=> Hệ thống kiểm tra hai bí mật do người dùng biết
~~~

Việc bắt buộc kẻ tấn công biết hai bí mật **có thể tăng độ khó** so với chỉ một mật khẩu, nếu cả hai mạnh và được bảo vệ riêng. Tuy nhiên, về phân loại **MFA**, chúng vẫn ở nhóm kiến thức. Đặt tên PIN là “token” trong cơ sở dữ liệu không biến nó thành yếu tố sở hữu.

Một PIN dùng để **mở khóa phần cứng bảo mật** lại là tình huống khác: PIN có thể là *activation secret* trong một bộ xác thực mật mã đa yếu tố. Khi đó cần đánh giá cơ chế khóa, hạn chế thử sai, bằng chứng cryptographic và thông tin xác minh được truyền về cho bên kiểm tra, không chỉ thấy chữ “PIN”.

**Câu hỏi phân biệt:** PIN được máy chủ so sánh với một bí mật người dùng nhớ, hay PIN chỉ dùng để kích hoạt một thiết bị có khóa riêng mà máy chủ kiểm tra bằng chữ ký?

## 8. Mật khẩu, TOTP và nguy cơ phụ thuộc cùng nguồn bí mật

**TOTP** (*time-based one-time password*) thường được sinh từ một bí mật đã đăng ký và thời gian hiện hành. Trong triển khai quen thuộc, người dùng:

1. Đăng nhập bằng mật khẩu đã biết.
2. Mở ứng dụng xác thực đã đăng ký.
3. Nhập mã TOTP hiện hành.

Hệ thống có thể xác minh **kiến thức + kiểm soát authenticator chứa seed TOTP**. Nhưng cần lưu ý:

- **Seed TOTP** là bí mật gốc. Nếu seed bị sao chép, nhiều thiết bị có thể sinh mã đúng mà không còn cần chiếc điện thoại ban đầu.
- **Mã TOTP ngắn và có thời hạn** phải được xác minh với cửa sổ thời gian hợp lý, rate limit và kiểm soát dùng lại theo chính sách.
- **TOTP nhập tay không ràng buộc tên miền của bên xác minh.** Trang phishing có thể thu mã và sử dụng trong thời hạn hợp lệ.
- **Sao lưu/đồng bộ seed** có thể tăng khả năng phục hồi nhưng cũng mở thêm đường truy cập; cần bảo vệ khóa và tài khoản đồng bộ.
- **Mật khẩu và seed cùng lưu một nơi** có thể khiến nguy cơ bị chiếm đồng thời tăng cao.

### 8.1. “Cùng điện thoại” có tự làm mất MFA không?

**Không nhất thiết.** Một điện thoại có thể chứa một khóa riêng trong phần cứng/bộ bảo vệ khóa, yêu cầu một phương thức kích hoạt riêng và cung cấp bằng chứng mật mã cho bên xác minh. Hai yếu tố nằm trên cùng thiết bị vật lý **không tự động** đồng nghĩa chúng chỉ là một yếu tố.

Tuy nhiên, **thiết bị bị chiếm toàn quyền**, một tài khoản cloud phục hồi được cả hai hoặc một luồng phishing có thể làm nguy cơ tương quan tăng mạnh. Vì vậy phải xét:

- Bí mật được lưu và dùng ở đâu?
- Mã/khóa có thể xuất hoặc sao chép không?
- Có kiểm tra mở khóa hoặc sinh trắc tại thời điểm sử dụng không?
- Bên xác minh có nhận được bằng chứng rằng bước kích hoạt đã diễn ra không?
- Nếu điện thoại bị mở khóa hoặc mã độc kiểm soát ứng dụng, điều gì còn ngăn được đăng nhập?

Không thể xếp mức bảo đảm chỉ bằng câu “người dùng dùng một điện thoại” hoặc “dùng hai điện thoại”.

## 9. SMS OTP: có yếu tố sở hữu nhưng mức bảo vệ hạn chế

Mật khẩu cộng mã OTP gửi qua SMS thường được xem là kết hợp **kiến thức** và quyền truy cập tới số điện thoại/thiết bị nhận tin. Trong nhiều chuẩn và chính sách bảo mật, kênh điện thoại công cộng được xem là **kênh có hạn chế**, không phải phương án lý tưởng cho tài khoản rủi ro cao.

Các điểm yếu đáng lưu ý:

- **SIM swap/chiếm quyền số điện thoại:** kẻ tấn công chuyển quyền nhận SMS sang thiết bị khác.
- **Tấn công hoặc lỗ hổng mạng viễn thông, chuyển tiếp tin nhắn:** mã có thể không đến đúng người.
- **Phishing:** người dùng bị lừa nhập mã lên trang giả; SMS không tự ràng buộc mã với domain của dịch vụ.
- **Tin nhắn xuất hiện trên màn hình khóa, thiết bị đồng bộ hoặc hệ thống chuyển tiếp:** tăng số nơi mã có thể bị đọc.
- **Khôi phục tài khoản và đổi số:** quy trình hỗ trợ yếu có thể cấp quyền nhận OTP cho người không đúng.

Như vậy: **có hai nhóm yếu tố không đồng nghĩa kháng phishing**. Không nên kết luận “đã bật SMS MFA thì không còn rủi ro chiếm tài khoản”. Khi hỗ trợ người dùng không có phương án khác, cần áp dụng biện pháp giới hạn rủi ro, rate limit, giám sát thay đổi số, cảnh báo bất thường và chính sách thay thế phù hợp.

## 10. Email OTP: khác kênh chưa chắc khác yếu tố

Mã gửi email có thể giúp xác nhận quyền truy cập **hộp thư**. Nhưng phải hỏi **hộp thư được bảo vệ bằng gì**, và hệ thống muốn xác minh **quyền sở hữu một authenticator độc lập** hay chỉ yêu cầu mở thêm một ứng dụng.

Ví dụ:

~~~text
Ứng dụng A:
  Đăng nhập bằng password X
  Nhận OTP tại email B

Email B:
  Cũng dùng password X
  Đang đăng nhập sẵn trên cùng thiết bị
  Đồng thời là kênh reset password của A
~~~

Một kẻ tấn công biết password X hoặc chiếm phiên email có thể đi qua cả hai bước. Vì thế **email OTP không nên mặc định được xếp là yếu tố sở hữu độc lập có bảo đảm cao**. Trong các khung tiêu chuẩn nghiêm ngặt, email thường được xem là kênh khôi phục/liên lạc hoặc xác nhận email hơn là out-of-band authenticator tương đương một thiết bị bảo mật đã đăng ký.

Điều cần đánh giá:

- Email có được dùng để **đặt lại yếu tố đầu tiên** không?
- Hộp thư có cùng mật khẩu hay có thể được reset qua cùng số điện thoại không?
- Quyền truy cập email có được xác thực riêng và đủ mạnh không?
- Bên kiểm tra có bằng chứng về **authenticator sở hữu** hay chỉ thấy một mã được chuyển qua hạ tầng email?

Kết luận phù hợp thường là: “đây là **bước xác nhận qua email**”, rồi đánh giá giá trị bổ sung theo threat model, thay vì tuyên bố chắc chắn là MFA mạnh.

## 11. Hai phương thức sinh trắc không tự thành MFA

Ví dụ ứng dụng yêu cầu nhận diện khuôn mặt rồi quét vân tay. Hai phép thử có thể sử dụng đặc trưng khác nhau, nhưng đều thuộc **nhóm sinh trắc**.

Sinh trắc học có đặc tính riêng:

- Dữ liệu sinh trắc **không phải bí mật** theo cách mật khẩu là bí mật.
- Phép so khớp thường dựa trên ngưỡng sai số; cần quan tâm **false accept**, **false reject**, chống giả mạo và *presentation attack detection*.
- Khi bị lộ mẫu sinh trắc, người dùng không dễ “đổi vân tay” như đổi mật khẩu.
- Thiết bị có thể có **đường dự phòng PIN/passcode**; mức bảo đảm phụ thuộc cách dự phòng được kiểm soát.
- Xác minh sinh trắc **tại thiết bị** khác với việc gửi ảnh khuôn mặt hoặc mẫu vân tay trực tiếp về một máy chủ ứng dụng.

Trong hệ thống hiện đại, sinh trắc thường **mở khóa một khóa mật mã lưu trên thiết bị**. Khi đó, giao thức có thể cung cấp bằng chứng rằng bộ xác thực đã yêu cầu và xác minh người dùng cục bộ. Không nên diễn giải rằng máy chủ đã trực tiếp nhận được “yếu tố sinh trắc” chỉ vì người dùng vừa chạm cảm biến.

## 12. Phân tích passkey, FIDO2 và bộ xác thực mật mã đa yếu tố

**Passkey** thường dựa trên WebAuthn/FIDO2, dùng một cặp khóa công khai–riêng. Bên xác minh giữ khóa công khai; khóa riêng được quản lý bởi authenticator và ký thử thách phù hợp với dịch vụ.

~~~text
Relying party (dịch vụ)              Authenticator
         |                                |
         |--- challenge + RP identity --->|
         |                                |
         |     Kiểm tra có người dùng?    |
         |     Yêu cầu PIN/sinh trắc?     |
         |                                |
         |<--- assertion có chữ ký -------|
         |                                |
  Verify signature, challenge,
  RP identity, origin, flags,
  policy và ràng buộc credential
~~~

### 12.1. Hai thuộc tính quan trọng: UP và UV

Trong WebAuthn, thường cần phân biệt:

- **User Presence (UP):** có tương tác/xác nhận rằng người dùng hiện diện, ví dụ chạm khóa; **không đồng nghĩa đã kiểm tra danh tính người dùng bằng PIN hay sinh trắc**.
- **User Verification (UV):** authenticator xác minh người dùng cục bộ bằng phương thức phù hợp, ví dụ PIN hoặc sinh trắc, rồi phản ánh thuộc tính này trong bằng chứng được kiểm tra.

**Khóa bảo mật chỉ cần chạm** có thể cung cấp bằng chứng sở hữu mạnh, nhưng không tự tạo hai nhóm nếu không có cơ chế xác minh bổ sung. Một **multi-factor cryptographic authenticator** có thể kết hợp quyền kiểm soát khóa riêng với bước kích hoạt/UV và cung cấp bằng chứng cho verifier theo nghi thức phù hợp.

### 12.2. Không đếm nhầm PIN, sinh trắc và passkey thành nhiều tầng độc lập vô hạn

Một phiên đăng nhập dùng passkey có UV không nên được báo cáo đơn giản là:

~~~text
1. Có thiết bị
2. Có khuôn mặt
3. Có PIN dự phòng
=> luôn là ba yếu tố độc lập
~~~

PIN và sinh trắc trong trường hợp này có thể là **hai phương án thay thế** để mở khóa cùng authenticator, không phải hai yếu tố đều phải được dùng trong mỗi phiên. Verifier cần xác nhận **chính sách nào đã được thực thi trong lần xác thực đó**, không cộng tất cả phương án có mặt trong menu cài đặt.

### 12.3. Passkey đồng bộ và passkey gắn thiết bị

Với passkey:

- **Device-bound credential** và **synced credential** có thể khác về khả năng xuất/đồng bộ khóa riêng, quản lý thiết bị và đường khôi phục.
- Đồng bộ có thể cải thiện khả năng sử dụng và khôi phục, nhưng đưa tài khoản đồng bộ, thiết bị khác và quy trình phục hồi vào threat model.
- **Phishing resistance** nhờ ràng buộc origin/RP và chữ ký không đồng nghĩa mọi passkey có mức bảo đảm **giống hệt nhau** về bảo vệ khóa, attestation hoặc chính sách thiết bị.
- Phải xác minh **challenge, chữ ký, RP ID, origin và các cờ cần thiết như UV**, thay vì chỉ kiểm tra phản hồi “đăng nhập thành công” từ SDK.

Không được đánh giá tính độc lập hoặc mức bảo đảm chỉ bằng biểu tượng “passkey” trên giao diện.

## 13. Tính độc lập về thiết bị không phải tính độc lập về yếu tố

Các tình huống thường gặp:

| Tình huống | Hai thiết bị riêng? | Hai nhóm yếu tố? | Nhận định |
| --- | --- | --- | --- |
| Hai token TOTP riêng | Có | Thường không | Cùng nhóm sở hữu |
| Mật khẩu trên laptop + token FIDO riêng có chạm | Có | Có thể có | Kiến thức + sở hữu; xét cấu hình và chính sách |
| Mật khẩu và TOTP app trên một điện thoại | Không | Có thể có | Khác nhóm, nhưng phải xét rủi ro chiếm cùng thiết bị |
| Passkey có UV trên một điện thoại | Không | Có thể đáp ứng MFA theo thiết kế | Cần kiểm tra tín hiệu UV, khóa và quy trình xác minh |
| Hai PIN trên hai thiết bị | Có | Không | Cả hai thuộc nhóm kiến thức nếu chỉ so sánh PIN |
| Sinh trắc trên điện thoại và sinh trắc trên laptop | Có | Không tự động | Cùng nhóm sinh trắc |

**Kết luận:** số lượng thiết bị là một thông tin về kiến trúc, **không phải phép đếm yếu tố**. Một hệ thống dùng hai thiết bị vẫn có thể thiếu MFA; một authenticator phần cứng hoặc nền tảng có cơ chế bảo vệ phù hợp có thể cung cấp nhiều thuộc tính trong một thiết bị.

## 14. Đường chiếm quyền chung và phụ thuộc tương quan

Khi thẩm định MFA, nên vẽ những con đường mà kẻ tấn công có thể vượt qua cả hai bước:

~~~text
                        Tài khoản mục tiêu
                               |
                +--------------+--------------+
                |                             |
            Password                     OTP / Passkey
                |                             |
         Kho mật khẩu                   Authenticator
                |                             |
                +--------------+--------------+
                               |
                Một tài khoản cloud bị chiếm?
                Một thiết bị đã unlock?
                Một luồng phishing/relay?
                Một helpdesk recovery path?
                               |
                               v
                     Nguy cơ phụ thuộc
~~~

### 14.1. Tấn công vào thiết bị đã mở khóa

Nếu thiết bị chứa ứng dụng mật khẩu và authenticator, kẻ tấn công chiếm toàn quyền điều khiển phiên đang mở có thể:

- Đọc hoặc tự điền mật khẩu từ kho đã mở.
- Lấy mã OTP nếu ứng dụng/seed được truy cập.
- Điều khiển trình duyệt đang có phiên hợp lệ.

Điều này **không chứng minh mọi mô hình MFA cùng thiết bị đều vô giá trị**. Các biện pháp như khóa chống xuất, secure hardware, xác minh người dùng cho mỗi thao tác nhạy cảm và cách ly ứng dụng có thể thay đổi đáng kể nguy cơ. Nhưng nó cho thấy phải đánh giá **tình trạng thiết bị và thời điểm yêu cầu xác minh**, không chỉ bảng “hai nhóm”.

### 14.2. Phishing và chuyển tiếp mã thời gian thực

OTP có thời hạn vẫn có thể bị lừa lấy và dùng ngay trên trang thật. Kẻ tấn công không nhất thiết phải biết seed TOTP lâu dài; họ có thể thu mã cho một phiên cụ thể. Cơ chế xác thực mật mã **ràng buộc với đúng dịch vụ/origin** giúp chống được nhiều kiểu phishing chuyển tiếp truyền thống tốt hơn OTP nhập tay.

Tuy nhiên, **phishing-resistant authentication không tự ngăn mọi cuộc tấn công**: mã độc trên thiết bị, chiếm session sau xác thực, cấp quyền cho ứng dụng độc hại hoặc quy trình khôi phục yếu vẫn có thể tạo đường truy cập.

### 14.3. Chiếm quyền nhà cung cấp khôi phục

Hai yếu tố có thể khác nhóm nhưng cùng được reset bởi:

- Một email khôi phục.
- Một số điện thoại có thể bị chiếm qua SIM swap.
- Một quy trình hỗ trợ viên chỉ hỏi thông tin cá nhân công khai.
- Một phiên đăng nhập cũ không yêu cầu xác thực lại.

Kẻ tấn công có thể **không cần vượt qua cả hai yếu tố tại màn hình đăng nhập** nếu họ đăng ký bộ xác thực mới thông qua một đường phục hồi yếu.

## 15. Đăng ký yếu tố và thay thiết bị cũng là một phần của bảo đảm

Một hệ thống có MFA mạnh ở màn hình đăng nhập nhưng cho phép thêm thiết bị mới bằng một email link chưa đủ bảo vệ có thể có điểm yếu nghiêm trọng.

**Vòng đời authenticator:**

~~~text
      Xác thực/đăng ký danh tính ban đầu
                     |
                     v
             Gắn authenticator
                     |
                     v
             Sử dụng khi đăng nhập
                     |
                     v
        Xác minh lại cho tác vụ nhạy cảm
                     |
             +-------+-------+
             |               |
             v               v
        Thay thiết bị     Mất thiết bị
             |               |
             +-------+-------+
                     |
                     v
          Thu hồi / khôi phục / đăng ký lại
                     |
                     v
              Lưu dấu vết và cảnh báo
~~~

Cần kiểm tra:

1. **Enrollment:** thiết bị/bí mật được đăng ký với đúng tài khoản bằng bằng chứng nào?
2. **Binding:** authenticator có được ràng buộc với tài khoản và dịch vụ đúng không?
3. **Activation:** cần xác minh người dùng tại thời điểm dùng khóa hay không?
4. **Replacement:** thay điện thoại/token yêu cầu xác thực lại mạnh đến mức nào?
5. **Recovery:** mất tất cả yếu tố thì khôi phục dựa trên bằng chứng gì?
6. **Revocation:** yếu tố bị mất hoặc nghi lộ có thể bị thu hồi nhanh không?
7. **Notification:** ai được cảnh báo khi thêm/xóa authenticator, đổi số, dùng mã dự phòng?
8. **Audit:** có lưu được sự kiện và chủ thể thực hiện mà không ghi lộ secret không?

**Mức bảo đảm của toàn bộ tài khoản thường bị giới hạn bởi đường truy cập hoặc khôi phục yếu nhất còn tồn tại.**

## 16. Mã dự phòng có phải là “yếu tố thứ hai” không?

**Recovery code / backup code** thường được phát hành để người dùng khôi phục quyền truy cập khi mất authenticator. Nó có thể là một bí mật dùng một lần, nhưng không nên tự coi một mã dự phòng cùng với mật khẩu là **một yếu tố sở hữu độc lập**, đặc biệt nếu:

- Mã được lưu chung với mật khẩu trong cùng kho.
- Bên xác minh không kiểm tra một authenticator sở hữu riêng.
- Mã dự phòng cho phép **bỏ qua** bước MFA trong tình huống khôi phục.

Mã dự phòng cần được sinh ngẫu nhiên đủ mạnh, bảo quản an toàn, giới hạn lần sử dụng, thu hồi sau khi dùng và ghi nhận hoạt động. Chính sách có thể sử dụng nó như **cơ chế khôi phục có kiểm soát**, không phải lý do tuyên bố mọi lần đăng nhập đều sử dụng hai nhóm yếu tố độc lập.

## 17. “Remember this device” và đăng nhập không cần hỏi mã

Một số hệ thống cho phép nhớ thiết bị/trình duyệt sau khi người dùng đã hoàn thành MFA. Khi đó những lần truy cập tiếp theo có thể dùng **session cookie** hoặc **trusted-device token**.

Phải phân biệt:

- Lần đăng nhập trước đó đã kiểm tra những yếu tố nào?
- Cookie/token hiện tại chứng minh điều gì: một phiên đã xác thực trước, thiết bị đã biết, hay một authenticator độc lập có chữ ký?
- Khi nào hệ thống phải **step-up authentication** cho hành động nhạy cảm?
- Nếu cookie bị đánh cắp, cơ chế ràng buộc phiên, thời hạn, thu hồi và phát hiện bất thường có đủ không?

**Không kết luận rằng mọi request đều dùng MFA** chỉ vì tài khoản “đã bật 2FA”. Chính sách phiên và **thời điểm xác minh gần nhất** là một phần của assurance.

## 18. Mức bảo đảm xác thực không bằng phép cộng yếu tố

Khái niệm **Authentication Assurance Level (AAL)** thường được dùng trong các khung hướng dẫn như NIST Digital Identity Guidelines để phân loại độ tin cậy của quy trình xác thực. MFA là thành phần quan trọng nhưng **không đủ** để gán một AAL chỉ bằng cách đếm nhóm yếu tố.

Mức bảo đảm phụ thuộc vào:

| Thành phần | Câu hỏi đánh giá |
| --- | --- |
| **Loại authenticator** | Là bí mật ghi nhớ, OTP, authenticator mật mã đơn yếu tố hay đa yếu tố? |
| **Khả năng chống phishing** | Có ràng buộc mật mã với dịch vụ/origin không, hay mã có thể chuyển tiếp? |
| **Bảo vệ khóa/bí mật** | Khóa xuất được không? Có phần cứng an toàn hoặc cơ chế kích hoạt phù hợp không? |
| **User verification** | Có kiểm tra người dùng tại thời điểm dùng authenticator và bằng chứng xác minh không? |
| **Binding & enrollment** | Authenticator có được đăng ký và gắn đúng với tài khoản không? |
| **Replay/rate limiting** | Có chặn mã dùng lại, đoán OTP, thử PIN hàng loạt và tấn công tự động không? |
| **Recovery & fallback** | Có một đường lấy lại tài khoản dễ hơn đường đăng nhập bình thường không? |
| **Session management** | Cookie/token, xác thực lại, timeout và thu hồi được bảo vệ ra sao? |
| **Threat model** | Tổ chức đang chống phishing, SIM swap, mất máy, malware hay tấn công nội bộ? |

**Phân biệt thêm:** mức bảo đảm **xác thực** không tự trả lời danh tính ngoài đời thực đã được thẩm tra như thế nào. Identity proofing, authentication và federation là các khía cạnh khác nhau; một tài khoản dùng MFA rất mạnh vẫn có thể được đăng ký dưới thông tin giả nếu quá trình chứng minh danh tính ban đầu không đáp ứng yêu cầu.

Với yêu cầu tuân thủ, phải dùng định nghĩa và tiêu chí **đúng phiên bản tiêu chuẩn được tổ chức áp dụng**, không suy AAL chỉ từ bảng ví dụ trong bài này.

## 19. Chống phishing khác với có hai yếu tố

| Phương thức | Có thể đáp ứng MFA? | Có chống phishing theo cơ chế xác thực? | Điều cần chú ý |
| --- | --- | --- | --- |
| Mật khẩu + TOTP | Có, nếu thiết kế đúng | **Không tự có** | Mã có thể bị chuyển tiếp |
| Mật khẩu + SMS OTP | Có trong nhiều mô hình, với hạn chế | **Không tự có** | SIM swap, phishing, chuyển tiếp tin |
| Mật khẩu + push từ thiết bị đã đăng ký | Có thể | Không mặc nhiên | Push fatigue, xác nhận nhầm, binding |
| Passkey/WebAuthn dùng đúng RP/origin | Có thể là multi-factor authenticator nếu yêu cầu UV phù hợp | **Có tính kháng phishing** khi xác minh đúng giao thức | UV, khóa, sync/recovery, origin |
| Khóa FIDO có UP nhưng không UV | Bằng chứng sở hữu | **Có tính kháng phishing** khi xác minh đúng giao thức | Cần yếu tố khác nếu policy yêu cầu MFA |
| Mật khẩu + email OTP | Không nên mặc định công nhận là MFA độc lập | Không tự có | Hộp thư, recovery, quyền truy cập cùng nguồn |

Một authentication protocol **có khả năng chống phishing** vẫn có thể được cấu hình yếu nếu bên xác minh bỏ qua kiểm tra origin/challenge/flags cần thiết, cho phép fallback sang OTP kém bảo vệ hoặc cấp lại authenticator qua quy trình recovery yếu.

## 20. Thiết kế chính sách xác thực theo rủi ro

Không có một tổ hợp thích hợp cho mọi tài khoản. Chính sách cần dựa trên **tác động khi bị chiếm quyền**, loại người dùng và khả năng phục hồi.

| Mức tác động | Hướng thiết kế tham khảo |
| --- | --- |
| Tài khoản phổ thông, dữ liệu ít nhạy cảm | Khuyến khích đăng ký authenticator mạnh, hạn chế mật khẩu yếu, hỗ trợ phục hồi an toàn |
| Tài khoản có dữ liệu cá nhân/tài chính | Yêu cầu MFA thực sự, rate limiting, cảnh báo thay đổi yếu tố và step-up cho giao dịch nhạy cảm |
| Nhân viên truy cập hệ thống nội bộ | Quản lý thiết bị, tài khoản và lifecycle; ưu tiên xác thực có khả năng chống phishing |
| Tài khoản quản trị/đặc quyền cao | Ưu tiên authenticator mật mã mạnh, chính sách ràng buộc/UV, hạn chế fallback yếu, giám sát và kiểm tra tuân thủ |
| Tài khoản phục hồi/break-glass | Tách trách nhiệm, phương án khẩn cấp đã kiểm tra, ghi audit và kiểm soát vật lý/tổ chức phù hợp |

Bảng là gợi ý về phương pháp chứ không phải mức phân loại pháp lý hoặc chứng nhận bảo mật. Tổ chức phải xác định tiêu chuẩn áp dụng, môi trường người dùng và rủi ro cụ thể.

### 20.1. Cân bằng sử dụng và bảo mật

Nếu cơ chế MFA quá khó dùng hoặc dễ làm mất tài khoản, người dùng có thể tìm đường đi vòng, chia sẻ mã hoặc dựa vào hỗ trợ viên để tắt MFA. Vì vậy:

- Cho phép đăng ký **nhiều authenticator mạnh** để dự phòng.
- Thiết kế quy trình thay thiết bị dễ hiểu nhưng không bỏ qua xác minh.
- Hỗ trợ khả năng tiếp cận và phương án thay thế phù hợp.
- Gửi thông báo khi thêm/xóa yếu tố hoặc có hoạt động rủi ro.
- Không dùng “mã email cho tiện” như một fallback vô điều kiện cho tài khoản cần assurance cao.

## 21. Quy trình đánh giá một hệ thống đang quảng cáo “2FA”

Hãy khảo sát **đường thực tế** thay vì chỉ đọc mô tả tính năng.

### Bước 1 — Vẽ các luồng xác thực

Ghi mọi lựa chọn:

- Đăng nhập lần đầu trên thiết bị mới.
- Đăng nhập trên thiết bị đã nhớ.
- Xác thực lại cho hành động nhạy cảm.
- Đăng nhập bằng tài khoản liên kết/SSO.
- Mất điện thoại, mất khóa hoặc mất mã dự phòng.
- Thêm, thay, xóa hoặc vô hiệu hóa authenticator.
- Đổi email, số điện thoại, mật khẩu và quyền truy cập.

### Bước 2 — Đếm theo bằng chứng thực tế

Với mỗi luồng, tạo bảng:

| Bước | Bằng chứng | Nhóm | Verifier kiểm tra gì? | Có thể bỏ qua không? |
| --- | --- | --- | --- | --- |
| 1 | Mật khẩu | Kiến thức | Kiểm tra bí mật ghi nhớ | Theo thiết kế |
| 2 | TOTP từ seed đã đăng ký | Sở hữu/kiểm soát authenticator | Mã theo seed + thời gian, chống đoán | Theo chính sách |
| 3 | CAPTCHA | Không phải yếu tố | Thử thách chống bot | Không liên quan số yếu tố |

### Bước 3 — Tìm các đường chiếm chung

Đặt câu hỏi phản chứng: **“Nếu kẻ tấn công kiểm soát duy nhất X, có thể vượt qua cả hai bước không?”**

Thử các giá trị X ở mức thiết kế:

- Email khôi phục.
- Số điện thoại.
- Trình duyệt có phiên đăng nhập.
- Máy đã mở khóa.
- Kho bí mật đồng bộ.
- Helpdesk/account recovery.
- Quyền quản trị tài khoản hoặc quyền đăng ký authenticator mới.

### Bước 4 — Xác minh thuộc tính bảo vệ

- OTP có time window, replay/rate limiting và bảo vệ seed không?
- Phương thức có **phishing resistance** không?
- Credential mật mã có binding với relying party và challenge không?
- Authenticator có yêu cầu UV và verifier thực sự kiểm tra kết quả không?
- Key/seed có thể export/sync hoặc reset bằng kênh yếu không?
- Session có bị tái sử dụng quá lâu, có step-up cho thao tác nhạy cảm không?

### Bước 5 — Ghi nhận kết luận có điều kiện

Không chỉ ghi “2FA: Có”. Một kết luận tốt hơn có cấu trúc:

~~~text
Luồng: đăng nhập bằng password + TOTP
Nhóm yếu tố: kiến thức + sở hữu (theo cơ chế đã đăng ký)
Đường chung: seed và password đồng bộ chung một kho
Kháng phishing: không (OTP nhập tay)
Recovery: email có thể thay yếu tố; cần kiểm tra bổ sung
Kết luận: có MFA theo nhóm yếu tố, nhưng assurance
          bị giảm bởi lưu trữ chung và recovery yếu
~~~

Không đưa thông tin bí mật thật hoặc mã OTP đang sử dụng vào hồ sơ đánh giá.

## 22. Tình huống phân tích: “hai bước nhưng một lần chiếm quyền”

Một dịch vụ yêu cầu mật khẩu và mã gửi email. Email đó cũng là nơi nhận liên kết đặt lại mật khẩu. Người dùng lưu mật khẩu ứng dụng và mật khẩu email trong cùng một trình quản lý mật khẩu đang mở sẵn.

Nhóm vận hành tuyên bố “đã có 2FA nên chỉ cần làm thêm màn hình nhập mã”. Đánh giá lại cho thấy:

1. Mật khẩu ứng dụng là **kiến thức**.
2. Mã email chứng minh **quyền truy cập hộp thư**, không mặc nhiên là quyền kiểm soát một thiết bị riêng được đăng ký.
3. Cùng một phiên/máy hoặc kho mật khẩu có thể mở cả ứng dụng và hộp thư.
4. Email còn là **đường khôi phục mật khẩu** của ứng dụng.
5. Khi email bị chiếm, kẻ tấn công có thể đặt lại yếu tố đầu tiên và sử dụng chính kênh email ở bước thứ hai.

**Kết luận:** hai màn hình không tự đủ để đánh giá là MFA độc lập. Đội cần xác định lại requirement, chọn authenticator sở hữu hoặc mật mã phù hợp, thiết kế recovery có kiểm soát và kiểm tra mọi đường đi vòng.

### 22.1. Thiết kế được cải thiện

- Dùng authenticator được ràng buộc với tài khoản, ưu tiên cơ chế mật mã chống phishing khi rủi ro cao.
- Thực hiện kiểm tra xác thực lại đủ mạnh khi đăng ký/thay đổi authenticator.
- Không cho một email chưa được bảo vệ đủ mạnh tự động xóa yếu tố thứ hai.
- Bảo vệ phiên đăng nhập, cảnh báo thay đổi yếu tố và ghi audit.
- Hạn chế quyền hỗ trợ viên; tạo quy trình recovery có xác minh phù hợp với mức rủi ro.

Điểm quan trọng nhất là **sửa đường tấn công chung**, không chỉ thêm một ô nhập mã mới.

## 23. Các nhầm lẫn cần tránh

1. **“Hai mật khẩu là hai yếu tố.”** Sai về nhóm; cả hai đều là kiến thức.
2. **“Hai thiết bị là hai yếu tố.”** Thiết bị không phải đơn vị đếm yếu tố; hai OTP vẫn thường cùng nhóm sở hữu.
3. **“Có sinh trắc và PIN trên màn hình đăng ký nghĩa là mỗi phiên dùng cả hai.”** Có thể đó là hai lựa chọn thay thế, cần xem evidence của phiên cụ thể.
4. **“OTP nào cũng chống phishing.”** OTP nhập tay có thể bị chuyển tiếp ngay trong thời gian còn hiệu lực.
5. **“Mã email luôn là yếu tố sở hữu.”** Phải đánh giá hộp thư, cơ chế đăng ký và đường khôi phục.
6. **“Hai yếu tố nhất định phải ở hai thiết bị vật lý.”** Không nhất thiết; quan trọng là cách bảo vệ và xác minh các bằng chứng.
7. **“Hai nhóm khác nhau là đủ cho mức bảo đảm cao nhất.”** Chưa đủ; còn khả năng giả mạo, phishing, binding, recovery, session và chính sách.
8. **“Chạm khóa FIDO đồng nghĩa đã kiểm tra PIN/sinh trắc.”** UP không đồng nghĩa UV.
9. **“Có thể bỏ qua bước MFA bằng email recovery mà không ảnh hưởng bảo mật.”** Đường phục hồi yếu có thể làm vô hiệu toàn bộ thiết kế.
10. **“Đã bật MFA thì session cookie bị đánh cắp không còn nguy hiểm.”** Chiếm phiên sau xác thực là đường tấn công khác.
11. **“Không cần xét thiết bị vì hai yếu tố đã khác nhóm.”** Cùng thiết bị/kho đồng bộ có thể tạo nguy cơ tương quan cao.
12. **“Chỉ cần đếm số câu hỏi hoặc số mã.”** Phải phân loại **bằng chứng xác thực đã được verifier kiểm tra**.

## 24. Bài tập thực hành trên giấy

### Bài 1 — Phân loại yếu tố

Với các tổ hợp sau, ghi nhóm bằng chứng, số nhóm phân biệt và có nên mặc định gọi là MFA hay không:

1. Mật khẩu + câu hỏi về tên trường tiểu học.
2. Mật khẩu + mã TOTP từ ứng dụng đã đăng ký.
3. Vân tay + quét khuôn mặt.
4. Hai mã OTP từ hai token sở hữu khác nhau.
5. Mật khẩu + CAPTCHA + mã gửi email.
6. Mật khẩu + khóa FIDO chỉ yêu cầu chạm.
7. Passkey yêu cầu UV bằng PIN hoặc sinh trắc trên thiết bị.
8. Mật khẩu + mã SMS được chuyển tiếp tự động vào hộp thư.

**Gợi ý:** đừng cộng CAPTCHA hoặc số thiết bị vào tổng yếu tố. Với email, SMS và passkey, ghi rõ **điều kiện hoặc hạn chế cần xác minh**, thay vì chọn đáp án chắc chắn chỉ theo tên sản phẩm.

### Bài 2 — Vẽ đường chiếm quyền chung

Một người dùng lưu mật khẩu và seed TOTP trong cùng tài khoản đồng bộ. Hãy vẽ:

- Đường đăng nhập bình thường.
- Đường kẻ tấn công chiếm tài khoản đồng bộ.
- Đường khôi phục khi mất điện thoại.
- Biện pháp giúp giảm nguy cơ các yếu tố bị phá cùng lúc.

**Tiêu chí hoàn thành:** chỉ ra tối thiểu hai điểm phụ thuộc chung và một đề xuất bảo vệ hoặc thay đổi kiến trúc có thể kiểm tra.

### Bài 3 — Đánh giá một luồng WebAuthn

Một dịch vụ dùng khóa FIDO/WebAuthn. Hãy trả lời:

- Trường hợp chỉ có **UP** khác gì trường hợp yêu cầu **UV**?
- Khi nào bộ xác thực này có thể được coi là multi-factor authenticator?
- Những kiểm tra nào bên xác minh phải thực hiện với challenge, RP identity, origin và chữ ký?
- Điều gì thay đổi trong threat model nếu credential được đồng bộ giữa nhiều thiết bị?

Không giả định giao diện có biểu tượng vân tay đồng nghĩa verifier đã nhận bằng chứng UV.

### Bài 4 — Kiểm tra recovery

Một tổ chức dùng mật khẩu + security key cho người quản trị, nhưng helpdesk có thể tắt security key khi người gọi trả lời ba câu hỏi cá nhân. Hãy xác định:

- Vì sao đây là một đường bypass?
- Hai yếu tố ở màn hình đăng nhập còn ý nghĩa tới đâu?
- Những kiểm soát về xác thực người yêu cầu, phê duyệt, thông báo và audit nào cần bổ sung?

### Bài 5 — Viết kết luận đánh giá

Chọn một cơ chế MFA bất kỳ và tạo bảng gồm:

| Trường bắt buộc | Nội dung cần ghi |
| --- | --- |
| Bằng chứng 1 và nhóm yếu tố | Không chỉ ghi tên trường nhập |
| Bằng chứng 2 và nhóm yếu tố | Xác định verifier kiểm tra gì |
| Authenticator và binding | Cách đăng ký, nơi lưu secret/khóa |
| Phishing resistance | Có hay không, với điều kiện gì |
| Đường chiếm quyền tương quan | Thiết bị, kho đồng bộ, email, phiên |
| Recovery/bypass | Thay thiết bị, mã dự phòng, hỗ trợ viên |
| Kết luận | MFA theo nhóm nào; giới hạn assurance |

## 25. Câu hỏi tự kiểm tra

**Hỏi:** Người dùng đi qua ba màn hình gồm mật khẩu, PIN và câu hỏi bí mật. Hệ thống có ba yếu tố không?

**Đáp:** Không. Ba bước đều dựa trên kiến thức; số màn hình không thay đổi nhóm yếu tố.

**Hỏi:** Có phải hai yếu tố bắt buộc nằm trên hai thiết bị khác nhau?

**Đáp:** Không. Có thể có bộ xác thực mật mã đa yếu tố trên một thiết bị; điều quan trọng là bằng chứng đã được kiểm tra, khả năng bảo vệ khóa và đường chiếm quyền chung.

**Hỏi:** Mật khẩu + TOTP có luôn chống phishing không?

**Đáp:** Không. Mã OTP nhập tay có thể bị thu thập và chuyển tiếp theo thời gian thực. Cần cơ chế ràng buộc mật mã với dịch vụ/origin để chống kiểu phishing này hiệu quả hơn.

**Hỏi:** Vì sao mã gửi email không tự được tính là yếu tố sở hữu độc lập?

**Đáp:** Truy cập hộp thư có thể dựa vào cùng mật khẩu, cùng phiên, hoặc cũng là đường khôi phục tài khoản. Phải xem verifier đang xác minh cái gì và đường chiếm quyền nào tồn tại.

**Hỏi:** UP và UV trong WebAuthn có giống nhau không?

**Đáp:** Không. UP phản ánh sự hiện diện/tương tác; UV phản ánh việc authenticator xác minh người dùng cục bộ theo cơ chế được hỗ trợ. Chỉ UP không chứng minh đã yêu cầu PIN hoặc sinh trắc.

**Hỏi:** Hai yếu tố khác nhóm có chắc độc lập khi thiết bị bị chiếm hoàn toàn không?

**Đáp:** Không. Hai nhóm có thể cùng phụ thuộc một thiết bị, kho đồng bộ hoặc recovery path. Phải đánh giá nguy cơ tương quan ngoài phân loại yếu tố.

**Hỏi:** MFA ở màn hình đăng nhập mạnh nhưng recovery chỉ cần email có vấn đề gì?

**Đáp:** Kẻ tấn công có thể đi theo đường phục hồi để đặt lại hoặc thay authenticator, tránh phải vượt cả hai yếu tố ở màn hình đăng nhập.

**Hỏi:** Vì sao “đã có 2FA” không đủ để xác nhận mức bảo đảm xác thực?

**Đáp:** Vì còn cần đánh giá loại authenticator, bảo vệ secret/khóa, chống phishing, binding, replay/rate limit, user verification, recovery và session management theo tiêu chuẩn áp dụng.

**Hỏi:** Có nên tính CAPTCHA, IP quen thuộc và câu hỏi “Bạn có muốn đăng nhập không?” như các yếu tố riêng?

**Đáp:** Không tự động. Đó thường là biện pháp chống bot, tín hiệu ngữ cảnh hoặc tương tác. Chỉ khi cơ chế cung cấp và kiểm tra bằng chứng của authenticator thực sự mới xem xét yếu tố xác thực tương ứng.

## 26. Tổng kết

**Tính độc lập của các yếu tố** không có nghĩa chỉ “hai câu hỏi”, “hai mã” hay “hai thiết bị”. Để đánh giá MFA đúng, phải trả lời ba lớp câu hỏi:

1. **Phân loại:** hệ thống thực sự kiểm tra những **nhóm bằng chứng xác thực nào**?
2. **Độc lập trước đe dọa:** các bằng chứng có thể cùng bị chiếm bởi một thiết bị, một kho bí mật, một phiên phishing hay một đường khôi phục yếu không?
3. **Mức bảo đảm:** cơ chế có bảo vệ khóa, chống phishing, kiểm tra đúng người, chống replay, đăng ký/thay thế an toàn và quản phiên phù hợp không?

**Ghi nhớ:** **Không đếm bước, đếm mã hoặc đếm thiết bị thay cho đếm yếu tố.** Hai nhóm khác nhau là điều kiện quan trọng của MFA nhưng **không đủ để kết luận mức bảo đảm cao**. Hãy đánh giá bằng chứng thực tế mà verifier nhận được, những đường chiếm quyền chung và toàn bộ vòng đời authenticator, đặc biệt là đăng ký, khôi phục và cơ chế đi vòng.
