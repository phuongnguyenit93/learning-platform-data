# Phân biệt OTP sinh trên thiết bị với mã được gửi qua kênh khác

Khi một dịch vụ yêu cầu nhập mã sáu chữ số, người dùng có thể lấy mã từ ứng dụng xác thực, tin nhắn SMS, email hoặc cuộc gọi. Các màn hình trông gần giống nhau, nhưng **nguồn tạo mã, cách chứng minh quyền kiểm soát, phụ thuộc hạ tầng và rủi ro an ninh khác nhau đáng kể**.

**OTP** (*one-time password*, mã dùng một lần) mô tả tính chất của **mã được dùng để xác thực**, không tự nói mã được sinh ở đâu, chuyển qua kênh nào hay có tạo thành xác thực đa yếu tố (MFA) hay không. Bài học này làm rõ sự khác biệt giữa **mã do bộ xác thực sinh tại thiết bị** và **mã do dịch vụ tạo rồi gửi tới một địa chỉ/kênh liên lạc**; từ đó đánh giá mức bảo đảm của từng phương án.

Nội dung thuộc lĩnh vực **an toàn thông tin và xác thực đa yếu tố nói chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc sản phẩm cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **OTP, authenticator, verifier, kênh xác thực chính và kênh nhận mã phụ**.
2. Giải thích cơ chế sinh mã **HOTP/TOTP tại thiết bị** và cơ chế **mã ngẫu nhiên do máy chủ tạo rồi gửi**.
3. Nhận diện bằng chứng được xác minh trong từng trường hợp, tránh nhầm **mã đúng = sở hữu duy nhất một điện thoại**.
4. So sánh khả năng hoạt động ngoại tuyến, phụ thuộc mạng, khả năng sao chép seed, SIM swap, chiếm email và phishing.
5. Phân tích khi nào mật khẩu kết hợp một phương thức OTP có thể tạo hai nhóm yếu tố và khi nào chỉ là **hai bước hoặc hai kênh**.
6. Đặt yêu cầu bảo mật cho phát hành, xác minh, giới hạn thử, chống phát lại, đăng ký, thu hồi và khôi phục phương thức OTP.
7. Lựa chọn phương thức phù hợp với rủi ro tài khoản, khả năng sử dụng và chính sách bảo đảm xác thực.

## 2. Năm khái niệm cần tách biệt

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **OTP** | Mã nào được trình và chỉ được chấp nhận trong điều kiện một lần/hạn định? | Sáu hoặc tám chữ số |
| **Nguồn tạo mã** | Bên nào thực sự tính hoặc phát hành mã? | Authenticator TOTP hoặc dịch vụ xác thực |
| **Authenticator** | Bí mật/thiết bị/cơ chế nào cung cấp bằng chứng? | Ứng dụng giữ seed, khóa phần cứng, quyền nhận SMS |
| **Kênh truyền** | Mã hoặc thông báo đi theo con đường nào? | Hiển thị cục bộ, SMS, email, cuộc gọi, kết nối ứng dụng |
| **Verifier** | Bên nào quyết định mã hợp lệ cho tài khoản và yêu cầu nào? | Dịch vụ xác thực của hệ thống |

**Một mã xuất hiện trên điện thoại không nhất thiết do điện thoại tạo ra.** Ứng dụng TOTP có thể tự tính mã từ seed đã đăng ký. Trong khi đó, ứng dụng nhắn tin chỉ **hiển thị SMS được gửi đến**, còn mã có thể do máy chủ tạo trước đó.

Tương tự, **hai kênh không tự tạo thành hai yếu tố**: một mật khẩu đăng nhập và một mã gửi email có thể cùng phụ thuộc vào một hộp thư hoặc một bí mật bị lộ.

### 2.1. Hai luồng thường bị gọi chung là “OTP”

~~~text
LUỒNG A — Mã được sinh trong authenticator

       Thiết bị người dùng                    Dịch vụ
       (giữ secret K)                         (xác minh theo K)
            |                                      |
   Tính OTP từ K và thời gian/bộ đếm               |
            |                                      |
            +--------- người dùng nhập mã -------->|
                                                   |
                                          So khớp + kiểm tra dùng lại

LUỒNG B — Mã được dịch vụ tạo rồi gửi

            Dịch vụ                           Kênh nhận phụ
                |                                  |
       Sinh mã ngẫu nhiên R                        |
                +----- gửi R qua SMS/email ------->|
                                                   |
   Người dùng đọc R và nhập ở luồng đăng nhập chính |
                |<---------------------------------+
                |
       Đối chiếu R và trạng thái yêu cầu
~~~

Luồng B có thể dùng một kênh ngoài luồng đăng nhập chính (*out-of-band*) nếu nó đáp ứng các yêu cầu của cơ chế xác thực ngoài băng đang áp dụng. Tuy nhiên, **gửi qua một kênh khác không mặc nhiên đủ điều kiện là authenticator sở hữu độc lập theo mọi tiêu chuẩn**.

## 3. Loại A: OTP sinh trên thiết bị từ bí mật đã đăng ký

Hai dạng tiêu biểu là **HOTP** (*HMAC-based One-Time Password*) và **TOTP** (*Time-based One-Time Password*).

### 3.1. Đăng ký bí mật gốc

Trước khi nhận mã, thiết bị và dịch vụ cần có thông tin bí mật liên quan đến cùng tài khoản:

1. Dịch vụ cấp một **seed/bí mật gốc K** đủ ngẫu nhiên cho lần đăng ký authenticator.
2. Người dùng đưa K vào ứng dụng hoặc thiết bị xác thực qua một quy trình được bảo vệ; thường bằng QR chứa dữ liệu thiết lập.
3. Dịch vụ lưu K hoặc bảo quản khả năng xác minh tương đương.
4. Authenticator sử dụng K để sinh mã, thông thường **không cần nhận mã mới từ máy chủ mỗi lần đăng nhập**.

Seed khác mã OTP: **mã hiển thị có thời hạn**, còn seed có thể dùng để tạo nhiều mã trong tương lai. Vì vậy QR hoặc URI chứa seed là **bí mật nhạy cảm**, không phải “ảnh để lưu kỷ niệm”.

### 3.2. HOTP dựa trên bộ đếm

HOTP dùng khóa bí mật K và một giá trị bộ đếm C. Mô hình đơn giản:

\[
\operatorname{HOTP}(K,C)=\operatorname{Truncate}(\operatorname{HMAC}(K,C))
\]

Hàm `Truncate` trong công thức khái quát biểu thị các bước rút gọn và định dạng mã theo đặc tả; công thức không phải một triển khai hoàn chỉnh.

- Authenticator tăng bộ đếm theo cách sử dụng của nó.
- Verifier theo dõi trạng thái bộ đếm và có thể cho phép một khoảng đồng bộ phù hợp.
- Nếu hai phía lệch bộ đếm, mã đúng trên thiết bị vẫn có thể bị từ chối.
- **Sao chép K** vẫn có thể tạo một bộ sinh mã khác; dùng bộ đếm không làm K không thể sao chép.

### 3.3. TOTP dựa trên thời gian

TOTP sử dụng bí mật K và một bộ đếm suy ra từ thời gian:

\[
\operatorname{TOTP}(K,t)=\operatorname{HOTP}
\left(K,\left\lfloor\frac{t-T_0}{X}\right\rfloor\right)
\]

Trong đó \(X\) là độ dài bước thời gian, \(T_0\) là mốc quy ước. Một bước thời gian **30 giây** thường gặp, nhưng không nên mặc định mọi dịch vụ dùng đúng giá trị hoặc cửa sổ chấp nhận giống nhau.

Điểm vận hành:

- Mã được tính **cục bộ** từ seed và đồng hồ; sau khi đăng ký, ứng dụng TOTP thường **không cần SMS, dữ liệu di động hay mạng Internet** để tạo mã.
- Thiết bị phải có thời gian tương đối đúng; đồng hồ lệch quá giới hạn của verifier sẽ gây thất bại.
- Verifier thường chấp nhận một cửa sổ thời gian nhỏ để xử lý sai số, đồng thời phải giới hạn lần thử và chống dùng lại khi phù hợp.
- Cùng một seed và cùng bước thời gian có thể sinh **cùng mã trên nhiều bản sao authenticator**.

### 3.4. Đang chứng minh điều gì?

Một mã HOTP/TOTP hợp lệ chủ yếu chứng minh bên trình mã có khả năng **tạo hoặc nhận mã tương ứng với seed đã đăng ký**. Nó **không chứng minh độc quyền sở hữu chiếc điện thoại ban đầu**.

Ví dụ:

~~~text
Điện thoại A ── Seed K ──> mã 357219
Điện thoại B ── Seed K ──> mã 357219

Verifier nhận mã 357219
-> Không thể chỉ dựa vào mã để phân biệt A hay B
~~~

Các chữ số là minh họa, không phải mã thật. Rủi ro sao chép xuất hiện khi seed bị lộ qua QR, kho sao lưu, đồng bộ hoặc thiết bị bị xâm nhập. Không kết luận mọi ứng dụng TOTP đều cho xuất seed: đặc tính bảo vệ phụ thuộc sản phẩm và thiết bị.

## 4. Loại B: mã do dịch vụ tạo và gửi tới kênh khác

Ở dạng này, mã không được thiết bị người dùng tính từ seed HOTP/TOTP đã đăng ký. Dịch vụ thường:

1. Tạo một **mã ngẫu nhiên** cho yêu cầu xác thực cụ thể.
2. Gắn mã với tài khoản, giao dịch/phiên và thời điểm hết hạn.
3. Gửi mã qua **điểm nhận đã đăng ký hoặc được xác minh**: SMS, thoại hoặc email, tùy chính sách.
4. Nhận mã người dùng nhập ở giao diện chính và kiểm tra tính hợp lệ, thời hạn, số lần thử và trạng thái đã sử dụng.

~~~text
Người dùng trên trang đăng nhập
            |
            v
   Dịch vụ nhận yêu cầu mã
            |
            v
    Sinh mã ngẫu nhiên R
            |
       +----+-----+
       |          |
       v          v
      SMS       Email / thoại
       |          |
       +----+-----+
            |
  Người dùng nhận, đọc R
            |
            v
  Nhập lại ở trang đăng nhập
            |
            v
  Verifier kiểm tra đúng yêu cầu
~~~

**Khác biệt cốt lõi:** thiết bị nhận mã đóng vai trò **điểm tiếp nhận/hiển thị**, không nhất thiết là nơi tạo mã. Bằng chứng mà verifier kiểm tra là khả năng trình đúng **mã đã được phát hành cho địa chỉ/kênh đó**, không phải bằng chứng rằng người dùng đang sở hữu một thiết bị vật lý duy nhất.

### 4.1. SMS OTP

Mã được dịch vụ gửi tới **số điện thoại** thông qua hạ tầng viễn thông. Một số mô hình sử dụng SMS như kênh ngoài băng thuộc yếu tố sở hữu, nhưng đây là **phương thức có hạn chế bảo mật**:

- **SIM swap/port-out:** kẻ tấn công có thể chiếm quyền nhận tin mà không cầm điện thoại gốc.
- Tin nhắn có thể được **chuyển tiếp, đồng bộ hoặc hiển thị trên màn hình khóa**.
- Việc giao mã phụ thuộc vào nhà mạng, vùng phủ sóng, chính sách chặn tin và tốc độ gửi.
- Mã có thể bị lừa nhập vào trang giả và **chuyển tiếp trong thời gian còn hiệu lực**.
- Đổi số điện thoại là thay đổi nhạy cảm, cần xác minh lại và thông báo.

Không nên hứa rằng “nhận được SMS” tương đương “thiết bị đã đăng ký không thể bị nhân bản”. Theo các khung tiêu chuẩn nghiêm ngặt, dùng mạng điện thoại công cộng có thể chịu hạn chế hoặc yêu cầu kiểm soát bổ sung.

### 4.2. Mã qua cuộc gọi thoại

Máy chủ hoặc dịch vụ gọi đọc mã qua số đã đăng ký. Về bản chất đây vẫn là **mã được phát qua hạ tầng viễn thông**, không phải TOTP sinh cục bộ.

Ưu điểm là có thể hữu ích với người dùng khó nhận SMS hoặc cần phương án tiếp cận khác. Rủi ro bao gồm chuyển tiếp cuộc gọi, chiếm quyền số, hộp thư thoại và các vấn đề kênh viễn thông tương tự. **Không mặc định cuộc gọi thoại có bảo đảm cao hơn SMS.**

### 4.3. Email OTP

Dịch vụ sinh mã rồi gửi đến hộp thư. Quy trình này chứng minh người nhập mã có quyền **truy cập hoặc nhận được nội dung email đó** tại thời điểm xác minh.

Nhưng email có thể:

- Được mở từ cùng phiên và thiết bị với ứng dụng chính.
- Dùng lại cùng mật khẩu đã bị lộ.
- Là **kênh đặt lại mật khẩu** hoặc đổi yếu tố của chính tài khoản đang xác thực.
- Được chuyển tiếp tự động hoặc đồng bộ tới nhiều thiết bị.

Vì vậy **không tự công nhận mã email là yếu tố sở hữu độc lập đạt mức bảo đảm MFA cao**. Nó có thể hữu ích cho xác nhận địa chỉ email, liên kết đăng nhập hoặc kiểm tra rủi ro thấp, nhưng giá trị assurance phải được đánh giá theo luồng và tiêu chuẩn áp dụng.

### 4.4. Push và email link không phải luôn là OTP

Một thông báo **Approve/Deny** có thể dùng xác nhận push nhưng **không có mã OTP để nhập**. Một **magic link** email có thể chứa token đăng nhập thay vì mã số. Chúng là những **cơ chế xác thực hoặc cấp phiên riêng**, cần đánh giá authenticator, binding, replay, phishing và recovery của chính cơ chế đó; không gom mọi thứ “được gửi sang ứng dụng khác” thành HOTP/TOTP.

## 5. Bảng so sánh trực tiếp

| Tiêu chí | HOTP/TOTP sinh cục bộ | Mã dịch vụ tạo và gửi qua kênh phụ |
| --- | --- | --- |
| **Ai tạo mã?** | Authenticator tính từ seed và counter/thời gian | Máy chủ/dịch vụ phát hành mã cho yêu cầu |
| **Bí mật gốc trên thiết bị?** | Có seed/khả năng sinh mã đã đăng ký | Không nhất thiết có seed OTP; dựa vào quyền nhận tin |
| **Mạng trên thiết bị lúc lấy mã** | Thường không cần cho TOTP/HOTP sau enrollment | Cần kênh nhận hoạt động: SMS/thoại/email |
| **Lệch đồng hồ** | Quan trọng với TOTP | Không ảnh hưởng việc tính mã ở thiết bị, nhưng mã vẫn có hạn |
| **Lệch bộ đếm** | Quan trọng với HOTP | Không áp dụng theo cách HOTP |
| **Nguy cơ sao chép** | Seed K bị lộ cho phép tạo mã trong tương lai | Mã có thể bị đọc/chuyển tiếp; điểm nhận có thể bị chiếm |
| **Phụ thuộc bên trung gian** | Không cần nhà mạng để tạo mã; vẫn cần dịch vụ xác minh | Phụ thuộc nhà mạng/nhà cung cấp email hoặc kênh giao |
| **Trì hoãn nhận mã** | Chủ yếu liên quan mở ứng dụng/đồng hồ | Tin nhắn có thể đến muộn hoặc bị chặn |
| **Kháng phishing theo mặc định** | **Không** với mã nhập tay | **Không** với mã nhập tay |
| **Khi mất thiết bị/địa chỉ nhận** | Cần authenticator dự phòng hoặc recovery | Cần khôi phục/đổi điểm nhận có kiểm soát |
| **Rủi ro phía verifier** | Phải bảo vệ seed hoặc năng lực xác minh tương đương | Phải bảo vệ mã đang phát hành, trạng thái yêu cầu và hạ tầng gửi |

**Điểm giống:** mã ngắn đều cần xác minh an toàn, giới hạn lần thử, hạn dùng phù hợp và kiểm soát phát lại. **Điểm khác:** một bên dựa trên **seed đã chia sẻ trước**, bên kia dựa trên **bí mật mới được phát hành qua kênh nhận**.

## 6. Cùng nhập sáu chữ số nhưng bằng chứng không giống nhau

Giả sử trang đăng nhập hiển thị ô “Nhập mã xác nhận”. Ba người dùng nhận mã theo cách khác nhau:

| Người dùng | Nguồn mã | Điều được kiểm tra |
| --- | --- | --- |
| A | TOTP trong authenticator đã đăng ký | Khả năng trình mã theo seed K và bước thời gian |
| B | SMS do dịch vụ gửi | Khả năng truy cập mã được gửi đến số đã đăng ký |
| C | Email do dịch vụ gửi | Khả năng truy cập hộp thư hoặc mã đã được gửi tới hộp thư |

Không thể nhìn vào **độ dài mã, màu giao diện hay số bước** để kết luận ba luồng có mức bảo đảm như nhau.

### 6.1. “Mã ở điện thoại” không đồng nghĩa “điện thoại tự sinh mã”

Ứng dụng nhắn tin có thể hiển thị mã đã được dịch vụ tạo. Trong khi đó ứng dụng xác thực TOTP tính mã từ seed trong thiết bị. Một ứng dụng của nhà cung cấp còn có thể **nhận push** để người dùng phê duyệt; đó lại là một giao thức khác. Cần phân loại **theo nguồn bí mật và cách verifier kiểm tra**, không theo vị trí người dùng nhìn thấy mã.

### 6.2. “Kênh khác” không đồng nghĩa “yếu tố khác”

Email và SMS là các kênh khác nhau, nhưng nếu một tài khoản email có thể khôi phục số điện thoại, hoặc email được mở trên cùng một phiên đã bị chiếm, **sự khác biệt kênh không đủ chứng minh tính độc lập**.

Tương tự, hai mã được gửi đến hai địa chỉ email không tự tạo thành “xác thực hai yếu tố”. MFA phải đánh giá **nhóm bằng chứng thực sự được verifier kiểm tra** cùng các đường bị vượt qua.

## 7. Mã một lần có thực sự không thể phát lại?

Tên “one-time” là yêu cầu thiết kế, **không phải thuộc tính tự phát sinh chỉ vì mã đổi sau mỗi 30 giây**.

### 7.1. Với HOTP/TOTP

- **HOTP:** verifier phải quản lý bộ đếm/cửa sổ chấp nhận và cập nhật trạng thái đúng khi một mã được dùng; xử lý lệch bộ đếm phải giới hạn.
- **TOTP:** verifier phải giới hạn sai lệch thời gian; những bước thời gian được chấp nhận rộng hơn đồng nghĩa nhiều mã hợp lệ hơn trong một khoảng.
- Khi chính sách yêu cầu một OTP chỉ được chấp nhận **một lần**, cần theo dõi trạng thái đã dùng để không chấp nhận lại cùng bằng chứng trong cửa sổ còn hiệu lực.
- Cần **rate limiting, khóa/chờ có kiểm soát** và cơ chế xử lý thử sai để chống đoán mã ngắn.

Một hệ thống chấp nhận cùng mã TOTP nhiều lần trong cùng cửa sổ có thể làm suy yếu ý nghĩa “dùng một lần”, ngay cả khi đồng hồ và công thức đúng.

### 7.2. Với mã máy chủ gửi

Mỗi mã cần có dữ liệu trạng thái rõ ràng:

~~~text
Account / request identifier
        |
        +-- Code được tạo bởi bộ sinh số ngẫu nhiên an toàn
        +-- Ngày phát hành / thời điểm hết hạn
        +-- Số lần thử còn lại và giới hạn gửi lại
        +-- Kênh hoặc điểm nhận đã đăng ký
        +-- Trạng thái: pending / consumed / expired / revoked
        +-- Mục đích: login / step-up / thay authenticator
~~~

Khi xác minh thành công, hệ thống cần **đánh dấu mã/yêu cầu đã sử dụng một cách nhất quán**, không cho cùng mã tái sử dụng trong một phiên khác. Mã phải được sinh bằng nguồn ngẫu nhiên phù hợp với bảo mật; không dùng số tăng tuần tự hoặc mã đoán được từ thời gian hiện tại.

**Không gửi lại cùng một mã quá nhiều lần vô hạn** hay cho phép người dùng đổi kênh nhận mà không xác minh. Các yêu cầu cấp mới cần có giới hạn gửi, cơ chế chống spam và chính sách vô hiệu mã cũ rõ ràng.

## 8. OTP và phishing: hai loại mã đều có thể bị chuyển tiếp

Ví dụ người dùng bị dẫn tới trang đăng nhập giả. Kẻ tấn công yêu cầu mật khẩu và một OTP, sau đó **chuyển tiếp ngay** mã vừa nhận tới dịch vụ thật trong thời gian mã còn hợp lệ.

~~~text
Người dùng -> Trang giả -> Dịch vụ thật
        |          |             |
        | mật khẩu |             |
        |--------->|------------>|
        | OTP      |             |
        |--------->|------------>|
        |          |        Xác thực có thể đạt
        |          |        nếu không có bảo vệ bổ sung
~~~

Sơ đồ chỉ minh họa rủi ro ở mức khái niệm, không phải hướng dẫn thực hiện tấn công.

Cả **TOTP nhập tay** lẫn **SMS/email OTP nhập tay** đều không tự ràng buộc mã với tên miền hoặc origin của ứng dụng thật. Vì vậy:

- **Thời hạn ngắn** giúp giảm cửa sổ mã bị dùng, nhưng không ngăn chuyển tiếp thời gian thực.
- **Thiết bị nhận mã tách riêng** giúp giảm một số đường chiếm bí mật, nhưng người dùng vẫn có thể nhập mã vào trang giả.
- **MFA vẫn hữu ích** trước các kiểu lộ mật khẩu đơn lẻ; chỉ không nên đánh đồng nó với **phishing-resistant authentication**.

Với tài khoản cần khả năng kháng phishing cao, nên cân nhắc **bộ xác thực mật mã có ràng buộc dịch vụ**, chẳng hạn triển khai FIDO2/WebAuthn đúng cách, cùng kiểm soát recovery và phiên đăng nhập.

## 9. Độc lập yếu tố: phải xét nơi mất kiểm soát

| Tình huống | Vấn đề chung | Hướng đánh giá |
| --- | --- | --- |
| Mật khẩu + TOTP, seed lưu cùng kho mật khẩu | Một lần chiếm kho có thể cung cấp cả hai | Phân tách hoặc tăng bảo vệ kho; kiểm tra đồng bộ |
| Mật khẩu + SMS trên điện thoại đăng nhập | Thiết bị bị chiếm có thể tác động giao diện và mã nhận | Bảo vệ endpoint, giới hạn phiên và cân nhắc phương thức mạnh hơn |
| Mật khẩu + email OTP, email dùng cùng mật khẩu | Một bí mật có thể mở hai dịch vụ | Không mặc định công nhận hai yếu tố độc lập |
| Mật khẩu + TOTP trên thiết bị riêng | Có thêm ranh giới vật lý | Vẫn kiểm tra phishing, seed backup và recovery |
| Đăng nhập bằng một mã email duy nhất | Chỉ có một cơ chế kiểm tra mã | Không tự gọi là MFA nếu thiếu bằng chứng khác |
| Mật khẩu + khóa bảo mật có chữ ký | Kiến thức và năng lực dùng private key | Kiểm tra RP/origin, UP/UV, bảo vệ khóa và recovery |

**Phân loại MFA và tính độc lập trước tấn công là hai câu hỏi khác nhau.** Hai nhóm yếu tố có thể tồn tại trên cùng điện thoại, nhưng một kho bí mật hoặc một thiết bị bị chiếm toàn quyền sẽ làm rủi ro tương quan tăng lên.

## 10. Đăng ký TOTP và đăng ký kênh nhận mã

### 10.1. TOTP: bảo vệ seed khi enrollment

Quy trình nên có:

1. Xác minh người yêu cầu đăng ký hoặc thay authenticator đủ mạnh.
2. Cấp **seed riêng, ngẫu nhiên**, bảo vệ QR/URI thiết lập và không lưu trong log.
3. Yêu cầu mã thử để chứng minh authenticator đã được cấu hình.
4. Gắn authenticator với đúng tài khoản; lưu dấu vết và thông báo phù hợp.
5. Có cách thu hồi/tái đăng ký khi nghi seed bị lộ.

**Sao chép QR chứa seed có thể tạo bản sao authenticator**. Nếu nghi seed đã rò rỉ, việc đổi riêng mật khẩu **không** làm mất năng lực sinh OTP của bản sao; cần thu hồi seed cũ và đăng ký seed mới theo chính sách.

### 10.2. Mã gửi: bảo vệ địa chỉ nhận

Điều quan trọng là **xác minh và quản lý điểm nhận**:

- Số điện thoại hoặc email có thực sự thuộc quyền kiểm soát của người dùng không?
- Thay số/email có yêu cầu xác thực lại và cảnh báo tới kênh cũ không?
- Có hạn chế số lần thay đổi, gửi mã và thử mã không?
- Có dấu hiệu số điện thoại vừa được chuyển SIM hoặc yêu cầu recovery đáng ngờ không, nếu hệ thống có thể thu thập tín hiệu đó hợp pháp?
- Có tài khoản/phiên khôi phục nào cho phép thay điểm nhận mà không cần yếu tố mạnh hơn không?

**Khác biệt:** khi thay điện thoại có cài TOTP, người dùng cần khôi phục/đăng ký authenticator. Với SMS, khi thay **máy nhưng giữ nguyên số** có thể vẫn nhận mã qua SIM/eSIM sau chuyển đổi hợp lệ; nhưng điều này cũng cho thấy **số điện thoại, không phải phần cứng cũ, là điểm nhận được tin cậy**.

## 11. Mất mạng, mất máy, chậm mã: xử lý đúng loại lỗi

| Triệu chứng | Với OTP sinh trên thiết bị | Với mã được gửi |
| --- | --- | --- |
| Không có dữ liệu di động/Wi-Fi | TOTP thường vẫn hiện mã nếu đã thiết lập | Email/app cần kết nối; SMS/thoại cần dịch vụ viễn thông tương ứng |
| Không nhận thấy mã | Kiểm tra ứng dụng, seed, đồng hồ/bộ đếm | Kiểm tra điểm nhận, vùng phủ sóng, lọc thư, trạng thái gửi |
| Mã bị từ chối | Đồng hồ lệch, bộ đếm lệch, sai seed, dùng lại, hết bước | Mã hết hạn, dùng lại, thuộc yêu cầu cũ, gửi tới kênh khác |
| Đổi điện thoại | Cần chuyển/đăng ký lại authenticator an toàn | Nếu giữ quyền số/email, có thể tiếp tục nhận qua kênh |
| Mất hoàn toàn quyền truy cập | Dùng authenticator dự phòng hoặc quy trình recovery | Khôi phục số/hộp thư hoặc cập nhật điểm nhận sau xác minh |
| Nghi bị lộ mã hiện tại | Hạn chế phiên/cửa sổ, điều tra, không nhập lại ở nơi lạ | Hủy yêu cầu, tạo mã mới theo policy và kiểm tra điểm nhận |
| Nghi seed/điểm nhận bị chiếm lâu dài | **Thu hồi seed, đăng ký lại** | Bảo vệ/đổi điểm nhận, thu hồi phiên và kiểm tra account recovery |

**Không giải quyết mọi lỗi bằng cách gửi mã thêm nhiều lần**: điều đó có thể làm tăng spam, nhầm mã cũ/mới và cơ hội xã hội hóa tấn công. Cần phân biệt lỗi vận hành thông thường với dấu hiệu chiếm quyền.

## 12. Thiết kế verifier an toàn cho cả hai loại

Những nguyên tắc chung:

1. **Xác định đúng mục đích.** Mã cho đăng nhập không nên tự được chấp nhận để xóa yếu tố hoặc đổi thông tin khôi phục khi chính sách yêu cầu xác minh mạnh hơn.
2. **Ràng buộc với đúng tài khoản/yêu cầu.** Không kiểm tra mã “đúng ở đâu đó” rồi cấp phiên cho tài khoản khác.
3. **Giới hạn thời gian hoặc bộ đếm** theo đúng loại mã và rủi ro.
4. **Chống phát lại và đoán mã** bằng trạng thái xác minh, giới hạn lượt thử và giám sát.
5. **Bảo vệ bí mật.** Không in seed, mã còn hiệu lực, token hoặc thông tin xác thực đầy đủ vào log/ticket.
6. **Quản lý phiên sau đăng nhập.** MFA ở bước đầu không thay thế thu hồi phiên và xác thực lại cho tác vụ nhạy cảm.
7. **Bảo vệ thay đổi enrollment/recovery.** Không để một kênh yếu xóa hết các yếu tố mạnh.

### 12.1. Khác biệt ở dữ liệu xác minh

| Nội dung | HOTP/TOTP | Mã do dịch vụ phát hành |
| --- | --- | --- |
| Verifier cần giữ | Seed/bộ xác minh liên quan; thời gian hoặc bộ đếm | Mã hoặc biểu diễn xác minh an toàn, expiry, request ID |
| Điều kiện đối chiếu | Đúng theo seed, thời gian/bộ đếm, trạng thái đã dùng | Đúng yêu cầu, mã, thời hạn, trạng thái consumed |
| Cấp mã mới | Thông thường không gửi mã mỗi phiên | Tạo mã ngẫu nhiên mới và gửi theo policy |
| Bảo vệ hạ tầng | Kho seed và logic đồng bộ | Kênh gửi, trạng thái phát hành và lưu mã |

Mã có không gian giá trị nhỏ (ví dụ sáu chữ số) **không nên được lưu như mật khẩu mạnh thông thường rồi giả định phép băm không khóa đủ ngăn đoán ngoại tuyến khi kho dữ liệu lộ**. Hãy dùng phương án bảo vệ dữ liệu xác minh phù hợp, chẳng hạn cơ chế keyed verifier do hệ thống bảo vệ, và bảo đảm hạn dùng/ngân sách thử tại server.

### 12.2. Phản hồi lỗi không nên tiết lộ quá nhiều

Thông báo như “Không có tài khoản”, “Số này chưa đăng ký”, “Mã còn ba lần thử” có thể tạo rủi ro dò tài khoản hoặc hỗ trợ người tấn công nếu thiết kế thiếu kiểm soát. Cân bằng **thông báo đủ cho người dùng sửa lỗi** với **bảo vệ định danh và giới hạn thử**; tránh in số điện thoại/email đầy đủ khi không cần thiết.

## 13. Ví dụ thực tế: ba luồng và ba kết luận khác nhau

### Tình huống A — Nhân viên không có sóng điện thoại

Nhân viên đã đăng ký TOTP trên điện thoại, nhưng đang ở khu vực không có Internet hoặc sóng di động. Ứng dụng vẫn có thể **tính mã từ seed và đồng hồ**; nếu đồng hồ đúng, mã có thể được dùng khi thiết bị đăng nhập khác kết nối được tới dịch vụ.

**Kết luận:** “không có sóng” không tự giải thích việc TOTP không sinh mã. Hãy kiểm tra đồng hồ, trạng thái đăng ký và cửa sổ xác minh trước khi yêu cầu thay phương thức.

### Tình huống B — Tin nhắn đến trên điện thoại mới

Người dùng chuyển số điện thoại hợp lệ sang máy mới và vẫn nhận được SMS OTP. Dịch vụ xác minh mã gửi tới số đã đăng ký, nhưng **không hề chứng minh máy cũ còn được sở hữu**.

**Kết luận:** SMS xác minh quyền truy cập kênh/số ở thời điểm nhận; việc bảo vệ thay số và chuyển SIM ảnh hưởng trực tiếp mức bảo đảm.

### Tình huống C — Hộp thư đồng thời dùng để reset mật khẩu

Dịch vụ yêu cầu mật khẩu, sau đó gửi mã đến email có thể được truy cập bằng chính mật khẩu bị lộ hoặc một phiên đã bị chiếm. Email cũng là kênh đặt lại mật khẩu.

**Kết luận:** hai bước không bảo đảm hai yếu tố độc lập. Cần đánh giá đường chiếm hộp thư và recovery, tránh tuyên bố “MFA mạnh” chỉ vì mã được gửi qua email.

## 14. Chọn phương thức theo rủi ro và nhu cầu

| Nhu cầu | Hướng lựa chọn | Điều kiện cần xem |
| --- | --- | --- |
| Dễ triển khai với khả năng dùng ngoại tuyến | TOTP đã đăng ký | Bảo vệ seed, clock, khôi phục thiết bị |
| Thiết bị chuyên dụng không phụ thuộc ứng dụng điện thoại | Token HOTP/TOTP phần cứng | Bảo vệ seed/thiết bị, counter và thay thế |
| Người dùng chưa cài authenticator | SMS/thoại có thể là phương án chuyển tiếp theo chính sách | Giới hạn bảo mật của mạng điện thoại, SIM swap |
| Xác nhận email hoặc hỗ trợ luồng rủi ro thấp | Mã hoặc liên kết email có kiểm soát | Không tự xem là yếu tố sở hữu độc lập cao |
| Tài khoản giá trị cao hoặc đặc quyền | Ưu tiên authenticator mật mã kháng phishing | Ràng buộc dịch vụ, UV/bảo vệ khóa, recovery và thiết bị |
| Người dùng cần khả năng tiếp cận đặc biệt | Cung cấp phương án thay thế được quản lý | Tránh biến hỗ trợ thành đường bypass yếu |

Đây là **khung ra quyết định**, không phải xếp hạng bảo mật tuyệt đối. Một authenticator được triển khai sai hoặc có recovery quá yếu có thể kém an toàn dù cơ chế tạo mã trên lý thuyết mạnh hơn.

## 15. Checklist đánh giá một hệ thống “gửi mã xác thực”

Trước khi gắn nhãn **“MFA”**, **“out-of-band authentication”** hoặc **“đáp ứng mức bảo đảm cao”**, hãy xác minh:

- [ ] Mã **do ai tạo**: authenticator hay dịch vụ?
- [ ] Có **seed/khóa đã đăng ký** trên thiết bị không? Ai có thể sao chép nó?
- [ ] Nếu gửi mã, **kênh nhận** là SMS, thoại, email hay ứng dụng khác?
- [ ] Verifier chứng minh được quyền kiểm soát **authenticator riêng** hay chỉ xác minh quyền truy cập hộp thư/số?
- [ ] Có yếu tố nào khác thực sự được kiểm tra hay chỉ nhiều màn hình liên tiếp?
- [ ] Mã có được giới hạn **hạn dùng, lượt thử, phạm vi yêu cầu và dùng lại** không?
- [ ] Có biện pháp chống **phishing chuyển tiếp mã**, hoặc đã nêu rõ đây là hạn chế?
- [ ] Đăng ký, đổi điện thoại/số/email và **khôi phục tài khoản** có được xác minh lại đủ mạnh không?
- [ ] Có phương án dự phòng không làm giảm mức bảo đảm mục tiêu?
- [ ] Sau đăng nhập, phiên/token và các tác vụ nhạy cảm có được bảo vệ không?
- [ ] Có ghi audit/cảnh báo nhưng **không lộ mã, seed hoặc thông tin nhạy cảm** không?
- [ ] Chính sách có đối chiếu với **tiêu chuẩn và phiên bản áp dụng**, thay vì chỉ dựa vào tên phương thức?

## 16. Bài tập vận dụng

### Bài 1 — Phân loại nguồn mã

Với mỗi trường hợp, ghi **ai tạo mã**, **kênh nhận/hiển thị**, **điều verifier kiểm tra** và **rủi ro chính**:

1. Sáu số thay đổi trong ứng dụng TOTP dù điện thoại bật chế độ máy bay.
2. Mã do dịch vụ gửi SMS sau khi người dùng nhập mật khẩu.
3. Mã do dịch vụ gửi đến email đã đăng ký.
4. Một token phần cứng HOTP tăng bộ đếm sau mỗi lần bấm.
5. Ứng dụng hiện nút Approve nhưng không có mã để nhập.

**Gợi ý:** trường hợp 5 không nhất thiết là OTP; phải phân tích giao thức xác nhận push riêng.

### Bài 2 — Phân tích yếu tố thực sự

Một ứng dụng yêu cầu mật khẩu và mã gửi email; người dùng dùng cùng mật khẩu để mở email. Hãy trả lời:

- Có hai **bước** không?
- Có bằng chứng đủ để kết luận hai **nhóm yếu tố độc lập** không?
- Một lần lộ mật khẩu có thể ảnh hưởng những đường nào?
- Thay đổi nào giúp bảo vệ tài khoản tốt hơn?

### Bài 3 — Rà soát bảo mật verifier

Một hệ thống TOTP chấp nhận mã trong cửa sổ nhiều bước thời gian và cho nhập lại cùng mã nhiều lần. Một hệ thống SMS chấp nhận mã của yêu cầu đăng nhập cũ.

Hãy chỉ ra nguyên nhân thiết kế của từng hệ thống và đề xuất tiêu chí thử nghiệm **hạn dùng, trạng thái đã dùng, rate limiting và ràng buộc yêu cầu** trong môi trường lab được phép.

### Bài 4 — Xây ma trận lựa chọn

Thiết kế một chính sách cho ba nhóm: người dùng phổ thông, nhân viên nội bộ và tài khoản quản trị. Với mỗi nhóm, nêu **phương thức ưu tiên, phương thức dự phòng, điểm yếu còn lại và quy trình phục hồi**.

### Bài 5 — Tình huống mất thiết bị

Người dùng mất điện thoại chứa TOTP nhưng còn quyền truy cập email và một phương thức dự phòng đã đăng ký. Hãy lập kế hoạch khôi phục **không tiết lộ seed**, có xác minh người yêu cầu, thu hồi seed cũ nếu cần và lưu audit.

## 17. Câu hỏi tự kiểm tra

**Hỏi:** Mã hiển thị trong ứng dụng TOTP có cần được máy chủ gửi về mỗi 30 giây không?

**Đáp:** Không. Sau enrollment, authenticator thường tự tính mã từ seed và đồng hồ; verifier cũng có khả năng kiểm tra theo seed và thời gian. Chu kỳ thực tế phụ thuộc cấu hình.

**Hỏi:** Nếu người dùng đổi điện thoại mà vẫn nhận SMS ở số cũ, điều đó chứng minh gì?

**Đáp:** Họ có quyền nhận mã ở số đó tại thời điểm xác minh; không chứng minh chiếc điện thoại vật lý ban đầu vẫn được kiểm soát.

**Hỏi:** Vì sao cùng độ dài sáu chữ số không có nghĩa hai phương thức tương đương?

**Đáp:** Vì cách tạo mã, bí mật nền tảng, kênh truyền, cách bảo vệ, phụ thuộc mạng và đường chiếm quyền khác nhau.

**Hỏi:** Không có mạng, ứng dụng TOTP có thể sinh mã không?

**Đáp:** Thường có, nếu đã được đăng ký và thiết bị có đồng hồ hoạt động phù hợp. Việc gửi mã tới dịch vụ để hoàn tất đăng nhập vẫn cần một kết nối thích hợp ở thiết bị đăng nhập.

**Hỏi:** Email OTP kết hợp mật khẩu có tự động tạo MFA độc lập không?

**Đáp:** Không. Cần đánh giá hộp thư, các yếu tố bảo vệ hộp thư và đường đặt lại mật khẩu; hai kênh hoặc hai bước không tự chứng minh hai yếu tố.

**Hỏi:** TOTP bị sao chép seed khác gì SMS bị chuyển SIM?

**Đáp:** Với TOTP, bản sao seed có thể tính những mã tương lai; với SMS, thay đổi quyền nhận số/kênh có thể làm mã do máy chủ gửi tới nơi khác. Biện pháp thu hồi và bảo vệ cũng khác nhau.

**Hỏi:** OTP chỉ dùng một lần có tự chống phishing không?

**Đáp:** Không. Mã nhập tay có thể bị lừa lấy và chuyển tiếp khi còn hiệu lực. Cần bảo vệ chống phishing phù hợp nếu rủi ro yêu cầu.

**Hỏi:** Chỉ đổi mật khẩu có đủ khi seed TOTP bị lộ không?

**Đáp:** Không. Cần thu hồi seed/bộ xác thực cũ và đăng ký lại an toàn, đồng thời kiểm tra phiên và khả năng lộ các bí mật khác.

## 18. Tổng kết

Có hai mô hình **mã dùng một lần** thường bị nhầm:

1. **HOTP/TOTP sinh trên thiết bị:** authenticator giữ bí mật đã đăng ký và tự tính mã từ bộ đếm/thời gian; cần bảo vệ seed và xử lý đồng bộ, dùng lại mã.
2. **Mã do dịch vụ tạo rồi gửi:** dịch vụ sinh mã cho một yêu cầu cụ thể, chuyển qua SMS, thoại hoặc email; cần bảo vệ kênh nhận, điểm nhận, hạn dùng và trạng thái của mã.

Cả hai có thể cải thiện bảo vệ đăng nhập trong bối cảnh phù hợp, nhưng **không tự kháng phishing** và **không tự bảo đảm hai yếu tố độc lập**. Đặc biệt, SMS có rủi ro kênh viễn thông, email có rủi ro cùng mật khẩu/recovery, còn TOTP có rủi ro seed bị sao chép.

**Ghi nhớ:** **Phân biệt nơi mã được tạo, nơi mã được nhận và bằng chứng verifier thực sự kiểm tra.** Một mã xuất hiện trên điện thoại không nhất thiết do điện thoại tạo ra; một mã được gửi qua kênh phụ không nhất thiết là yếu tố mới. Muốn đánh giá mức bảo đảm MFA đúng, phải xét **nguồn bí mật, tính độc lập, chống phát lại, phishing, đăng ký/thay thế và khôi phục**, không chỉ đếm số lần nhập mã.
