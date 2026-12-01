# Bảo vệ, lưu trữ và thay thế bí mật OTP

## 1. Vì sao bí mật OTP quan trọng hơn một mã sáu chữ số?

Ứng dụng xác thực hiển thị mã OTP chỉ trong thời gian ngắn. Nhưng mã đó thường được tạo từ một **bí mật gốc tồn tại lâu dài**, gọi là *OTP secret*, *seed* hoặc *shared secret*. Nếu kẻ tấn công lấy được seed, họ có thể tạo nhiều mã hợp lệ về sau mà **không cần đánh cắp điện thoại** của người dùng.

Bài học thuộc chương **Mã dùng một lần** trong chủ đề xác thực đa yếu tố (MFA). Nội dung trình bày nguyên lý bảo mật chung cho dịch vụ trực tuyến, tài khoản doanh nghiệp và thiết bị xác thực, **không phụ thuộc ngôn ngữ lập trình**.

Sau bài học, bạn sẽ biết cách phân biệt seed với mã OTP, bảo vệ seed từ lúc tạo và đăng ký đến lúc thu hồi, thiết kế lưu trữ ở phía người dùng và máy chủ, chuyển đổi thiết bị an toàn và xử lý khi nghi lộ bí mật.

**Tình huống mở đầu:** Minh đổi điện thoại. Ứng dụng OTP trên máy cũ có một tài khoản công việc. Minh chụp màn hình mã QR đăng ký và gửi qua email cá nhân để quét trên máy mới. Dù việc chuyển mã có vẻ thuận tiện, **ảnh QR có thể chứa seed đủ để sao chép authenticator**. Mọi ai truy cập được ảnh có thể sinh mã giống ứng dụng của Minh. Đây không chỉ là rủi ro mất một mã dùng một lần.

## 2. Xác định đúng thứ cần bảo vệ

| Thành phần | Vai trò | Thời gian tồn tại | Cách bảo vệ |
|---|---|---|---|
| **Seed OTP** | Bí mật nền dùng để tạo/kiểm tra mã HOTP hoặc TOTP | Thường đến khi thay hoặc thu hồi authenticator | Giữ kín, bảo vệ khi cấp phát, lưu trữ và sao lưu |
| **Mã OTP** | Kết quả tính toán được trình trong một lần xác thực | Ngắn; phụ thuộc thời gian hoặc bộ đếm | Không chia sẻ, giới hạn lần thử và chống phát lại |
| **Bản ghi liên kết** | Gắn authenticator với tài khoản, thuật toán, cấu hình | Theo vòng đời authenticator | Kiểm soát quyền thay đổi, theo dõi lịch sử |
| **Recovery code** | Bí mật dự phòng khi mất authenticator | Đến khi dùng, thay hoặc thu hồi | Lưu riêng; thường kiểm tra bằng giá trị băm phù hợp |
| **Cookie/token phiên** | Duy trì phiên sau khi xác thực | Theo chính sách phiên | Hạn chế lộ và hỗ trợ thu hồi; không phải seed OTP |

**HOTP (RFC 4226)** tạo mã từ seed và bộ đếm; **TOTP (RFC 6238)** tạo mã từ seed và bước thời gian. Cả hai là dạng OTP dựa trên mật mã khóa bí mật chung. OTP gửi qua **SMS/email** không nhất thiết sử dụng seed TOTP/HOTP ở thiết bị nhận: hệ thống có thể sinh mã ngẫu nhiên, gửi mã qua kênh liên lạc rồi kiểm tra mã đó. Vì vậy, các nguyên tắc bảo vệ **seed dùng chung** dưới đây chủ yếu áp dụng cho HOTP/TOTP; SMS/email OTP cần thêm bảo vệ kênh gửi, trạng thái mã phía máy chủ và quy trình thay kênh.

### Ví dụ ngắn

```text
Authenticator của Minh                Dịch vụ xác minh
  Giữ bí mật K                          Giữ bí mật K đã bảo vệ
  K + thời gian/bộ đếm                   K + thời gian/bộ đếm
            \                            /
            -> Tính mã OTP <-  (cùng thuật toán)
                    |
          Minh nhập mã vào dịch vụ
                    |
           Kiểm tra + chống phát lại
```

Mã sáu chữ số là **đầu ra**, còn `K` mới là vật liệu bí mật trọng yếu. Việc ẩn mã trên màn hình không giải quyết được vấn đề nếu seed bị lộ khi đăng ký hoặc sao lưu.

## 3. Vòng đời của một bí mật OTP

```mermaid
flowchart LR
    A[Sinh seed an toàn] --> B[Đăng ký và ràng buộc]
    B --> C[Lưu trữ và sử dụng]
    C --> D[Đánh giá / sao lưu có bảo vệ]
    D --> E{Thiết bị thay đổi hay nghi lộ?}
    E -- Không --> C
    E -- Có --> F[Xác minh yêu cầu thay]
    F --> G[Đăng ký seed mới]
    G --> H[Kiểm chứng authenticator mới]
    H --> I[Thu hồi seed cũ]
    I --> C
```

Mỗi giai đoạn có rủi ro riêng:

1. **Sinh:** seed yếu hoặc trùng có thể bị đoán/tái sử dụng.
2. **Cấp phát và đăng ký:** seed lộ qua QR, URL, ảnh chụp, nhật ký hoặc người đứng cạnh.
3. **Lưu trữ:** thiết bị, cơ sở dữ liệu, bản sao lưu hoặc khóa giải mã bị xâm phạm.
4. **Xác minh:** mã bị đoán, dùng lại hoặc chuyển tiếp qua website lừa đảo.
5. **Thay thế:** kẻ tấn công lợi dụng bước “mất điện thoại” để gắn authenticator của họ.
6. **Thu hồi:** seed cũ vẫn được chấp nhận sau khi người dùng cho rằng đã chuyển thiết bị.

Nguyên tắc bao trùm: **mỗi authenticator có bí mật riêng**, có định danh và trạng thái riêng; cấp quyền thay/thu hồi phải được kiểm soát như một thao tác nhạy cảm. Không dùng một seed toàn cục cho nhiều tài khoản hoặc nhiều thiết bị.

## 4. Sinh seed và ràng buộc với tài khoản

### 4.1. Dùng nguồn ngẫu nhiên mật mã

Seed phải được tạo bằng **bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG)**, có độ dài và entropy phù hợp thuật toán/tiêu chuẩn áp dụng. Không tạo seed từ username, số điện thoại, thời điểm hiện tại, chuỗi số tăng dần hoặc mật khẩu của người dùng. Không tự chế thuật toán OTP khi HOTP/TOTP và các thư viện/giao thức đã được chuẩn hóa có thể đáp ứng yêu cầu.

Một số thiết kế HOTP/TOTP dùng seed 160 bit và có thể dùng độ dài khác theo yêu cầu thuật toán và tiêu chuẩn; cần bảo đảm nguồn entropy đủ mạnh. Quan trọng hơn một con số đơn lẻ là **không tái sử dụng**, không tiết lộ và bảo vệ được toàn bộ vòng đời seed.

### 4.2. Đăng ký phải là thao tác có xác minh

Quy trình đăng ký TOTP điển hình:

1. Người dùng truy cập dịch vụ **đúng địa chỉ** và đã được xác thực ở mức phù hợp.
2. Dịch vụ tạo seed riêng cho authenticator mới, ở trạng thái **chưa kích hoạt**.
3. Seed được chuyển cho ứng dụng xác thực qua một kênh được bảo vệ, thường là QR trên phiên đăng ký hợp lệ.
4. Người dùng quét mã và nhập OTP đầu tiên để chứng minh ứng dụng mới đã nhận seed.
5. Dịch vụ chỉ **kích hoạt** authenticator sau khi kiểm tra thành công, lưu sự kiện đăng ký và gửi thông báo thay đổi.

**Không coi việc hiển thị QR là đã đăng ký thành công.** Nếu người dùng đóng trình duyệt hoặc kẻ tấn công lấy ảnh QR, seed ở trạng thái chờ phải hết hạn/hủy theo chính sách. Khi quá trình đăng ký thất bại, không để vô hạn những seed “pending” có thể kích hoạt lại về sau.

### 4.3. QR và URI đăng ký là bí mật

Nhiều ứng dụng dùng URI theo quy ước `otpauth://` với các tham số như tên tài khoản, nhà cung cấp, thuật toán, số chữ số, chu kỳ/bộ đếm và **seed**. QR thường mã hóa chính URI này.

**Không chép URI hoặc QR thật vào email, ticket hỗ trợ, hệ thống analytics, log web, lịch sử chat, ảnh chụp hoặc mã nguồn.** Tránh để nội dung đăng ký xuất hiện trong referrer, URL HTTP có thể bị ghi log, cache trình duyệt hoặc nơi lưu trữ không phù hợp. Dùng HTTPS, giới hạn quyền truy cập trang đăng ký, thời gian sống của phiên và ngăn caching các nội dung nhạy cảm.

QR chỉ là **cách vận chuyển seed**, không tự phải là một kênh an toàn. Mã QR bị sao chép có thể giúp tạo một bản sao authenticator dù người dùng vẫn giữ thiết bị ban đầu.

## 5. Lưu trữ bí mật ở ứng dụng xác thực và phía dịch vụ

### 5.1. Trên điện thoại hoặc token phần cứng

Seed phải nằm trong vùng lưu trữ được bảo vệ theo khả năng của thiết bị và ứng dụng: khóa màn hình, mã hóa dữ liệu khi lưu, giới hạn quyền của ứng dụng khác và cơ chế bảo vệ khóa của hệ điều hành. Với token phần cứng, một số thiết kế hạn chế hoặc không cho xuất bí mật.

Người dùng nên:

- Cài ứng dụng xác thực từ nguồn đáng tin, cập nhật hệ điều hành/ứng dụng và bật khóa màn hình.
- Không cấp quyền truy cập thiết bị hoặc bản sao lưu cho người khác chỉ để “nhờ lấy mã”.
- Không chụp/lưu seed hoặc QR đăng ký trong bộ sưu tập ảnh, ghi chú không mã hóa hay cloud drive chia sẻ.
- Hiểu chính sách **đồng bộ và xuất dữ liệu** của ứng dụng OTP: khả năng khôi phục có thể hữu ích nhưng cũng mở rộng nơi seed được lưu.

**Đồng bộ OTP không mặc định là không an toàn**, nhưng cần biết ai có thể giải mã bản sao, tài khoản dùng để đồng bộ được bảo vệ thế nào và có thể thu hồi thiết bị/bản sao cũ ra sao. Một seed có thể khôi phục lên nhiều thiết bị đồng nghĩa các thiết bị đó có thể cùng tạo mã hợp lệ; máy chủ HOTP/TOTP thường không thể suy ra *chính xác thiết bị vật lý nào* đã tạo mã.

### 5.2. Trên máy chủ xác minh

Khác mật khẩu thường lưu **bộ kiểm tra băm có muối** mà không cần khôi phục mật khẩu rõ, verifier HOTP/TOTP cần **khả năng sử dụng seed** để tính hoặc kiểm tra mã dự kiến. Vì vậy **chỉ lưu hash một chiều của seed thường không đủ** cho cách xác minh HOTP/TOTP tiêu chuẩn.

Thiết kế điển hình là mã hóa seed khi lưu, bảo vệ khóa giải mã bằng hệ thống quản lý khóa và chỉ giải mã/sử dụng trong phạm vi dịch vụ xác thực được phép.

| Lớp bảo vệ | Thực hành nên có |
|---|---|
| Dữ liệu lúc lưu | Mã hóa seed bằng cơ chế mật mã được kiểm chứng; hạn chế bản plaintext |
| Khóa mã hóa | Quản lý trong KMS/HSM hoặc hệ thống khóa có quyền riêng, không đặt cạnh dữ liệu theo cách ai đọc DB cũng lấy được khóa |
| Phân quyền | Chỉ dịch vụ xác minh có quyền tối thiểu để dùng seed; tách quyền xem hồ sơ người dùng khỏi quyền giải mã |
| Khi truyền | Kết nối được xác thực và bảo vệ, hạn chế đường truyền seed; không xuất seed cho công cụ giám sát |
| Backup/replica | Sao lưu và bản sao cũng phải được mã hóa, hạn chế truy cập, có chính sách lưu giữ và xóa |
| Log và hỗ trợ | Không ghi seed, URI `otpauth://`, QR, mã OTP hoặc khóa giải mã vào logs/tickets |
| Thu hồi | Có trạng thái `pending/active/revoked`, thời điểm thay đổi, audit và quy trình xóa theo chính sách |

**Ví dụ mô hình lưu trữ (chỉ là sơ đồ dữ liệu, không phải schema bắt buộc):**

```text
Tài khoản: u-204
  Authenticator A:
    loại = TOTP
    trạng thái = active
    secret = <ciphertext được mã hóa>
    key_id = <tham chiếu khóa trong hệ thống quản lý khóa>
    thuật toán / số chữ số / chu kỳ = cấu hình đã ràng buộc
    last_accepted_step = <metadata chống phát lại nếu dùng>

  Authenticator B:
    loại = TOTP
    trạng thái = revoked
    revoked_at = <thời điểm>
```

Metadata có thể cần được bảo vệ quyền riêng tư nhưng **không thay thế seed**. Đừng xem “đã mã hóa trong database” là đủ nếu nhân viên, máy chủ ứng dụng hoặc pipeline có thể đồng thời đọc ciphertext **và** tự ý yêu cầu giải mã mọi seed mà không bị kiểm soát.

### 5.3. Chống rò rỉ qua những nơi ít được chú ý

Seed có thể vô tình bị nhân bản khi kiểm thử, debug, khôi phục database, chụp ảnh QR, xuất hồ sơ khách hàng hoặc sao lưu điện thoại. Rà soát cả cache, crash dump, bản sao DB, thông báo lỗi và công cụ hỗ trợ. Khi xử lý seed trong bộ nhớ, giảm phạm vi/thời gian tồn tại plaintext trong khả năng nền tảng; **không khẳng định có thể xóa sạch mọi bản sao khỏi RAM**.

Không dùng seed production trong môi trường phát triển, demo hoặc ảnh chụp tài liệu. Mọi mã/URI minh họa phải là dữ liệu giả và **không thể kích hoạt** cho tài khoản thật.

## 6. Xác minh OTP mà không làm suy yếu bí mật

Lưu trữ tốt chưa đủ nếu bộ kiểm tra OTP cho phép đoán mã hàng loạt hoặc chấp nhận lại cùng mã nhiều lần.

### 6.1. Với TOTP

- Đồng hồ của verifier và authenticator cần tương đối đồng bộ; chấp nhận **cửa sổ lệch thời gian nhỏ và có kiểm soát**, không mở rộng quá mức.
- Kiểm tra đúng tài khoản, authenticator, thuật toán, chu kỳ và số chữ số đã đăng ký.
- Giới hạn số lần thử theo tài khoản, phiên và ngữ cảnh rủi ro; có biện pháp xử lý brute force nhưng tránh để kẻ xấu dễ khóa tài khoản hàng loạt.
- Khi thiết kế yêu cầu một OTP **chỉ dùng một lần**, lưu và kiểm tra metadata của bước thời gian đã chấp nhận để ngăn phát lại trong cùng cửa sổ, kể cả khi nhiều máy chủ cùng xử lý.
- Không ghi mã OTP đầu vào hoặc mã dự kiến vào nhật ký để “dễ đối chiếu”.

Ví dụ: mã TOTP được xác nhận lúc 10:00:12 không nên tiếp tục được chấp nhận nhiều lần trong cùng bước thời gian chỉ vì giao diện cho phép gửi lại form. Phải xử lý cạnh tranh giữa các request/replica, không chỉ kiểm tra trạng thái trong bộ nhớ một máy.

### 6.2. Với HOTP

HOTP dùng **bộ đếm** thay vì đồng hồ. Verifier phải quản lý bộ đếm tương ứng, kiểm tra và **cập nhật atomically** khi chấp nhận mã để tránh dùng lại. Cơ chế đồng bộ lại bộ đếm cần giới hạn phạm vi tìm kiếm và kiểm soát thử sai; không mở cửa sổ không giới hạn chỉ để tránh lỗi người dùng bấm tạo mã nhiều lần.

### 6.3. Không nhầm chống phát lại với chống phishing

Ngay cả khi một mã chỉ được chấp nhận đúng một lần, nạn nhân vẫn có thể bị lừa nhập mã và kẻ tấn công sử dụng nó **trước** nạn nhân. OTP không tự ràng buộc với tên miền hoặc giao dịch. Với tài khoản rủi ro cao, cân nhắc **FIDO2/WebAuthn có khả năng chống phishing** thay vì chỉ tăng độ dài mã hoặc siết thời hạn TOTP.

## 7. Chuyển OTP sang điện thoại mới: hai đường khác nhau

### Cách A — Chuyển hoặc khôi phục dữ liệu trong ứng dụng OTP

Một số ứng dụng hỗ trợ chuyển tài khoản trực tiếp hoặc khôi phục bản sao đồng bộ được mã hóa. Quá trình này có thể giữ **cùng seed** trên thiết bị mới.

Ưu điểm: người dùng ít bị gián đoạn. Giới hạn: nếu máy cũ còn giữ bản sao, **cả hai thiết bị có thể tạo cùng mã**; nếu seed từng bị lộ, việc chuyển sang máy mới **không làm seed cũ an toàn trở lại**. Cần đánh giá cơ chế bảo vệ bản sao, quyền truy cập tài khoản đồng bộ và khả năng xóa dữ liệu trên máy cũ.

### Cách B — Đăng ký authenticator mới với seed mới

Đây là cách ưu tiên khi cần **thu hồi đáng tin cậy** quyền tạo mã của thiết bị cũ hoặc khi nghi seed bị lộ:

1. Người dùng bắt đầu yêu cầu thay thiết bị từ website/ứng dụng **đúng địa chỉ**.
2. Dịch vụ yêu cầu xác minh lại ở mức tương xứng rủi ro; không chỉ hỏi một thông tin công khai hoặc một email dễ chiếm.
3. Dịch vụ sinh **seed mới, độc lập** và hiển thị cách đăng ký qua phiên bảo vệ.
4. Người dùng xác nhận một OTP từ authenticator mới; dịch vụ chỉ kích hoạt khi kiểm tra thành công.
5. Dịch vụ thu hồi seed cũ theo chính sách, thông báo qua kênh đã đăng ký và ghi nhận sự kiện.
6. Người dùng kiểm tra đăng nhập bằng phương tiện mới và lưu phương án recovery đã được cấp.

**Điểm quyết định:** Nếu ứng dụng chỉ **copy seed cũ** sang máy mới, seed cũ chưa được thay. Muốn vô hiệu hóa bản sao trên thiết bị đã mất hoặc bị chiếm, phải **thay seed ở phía verifier** và chấm dứt chấp nhận seed cũ.

### So sánh

| Tiêu chí | Chuyển bản sao seed | Đăng ký seed mới |
|---|---|---|
| Có thể giữ mã cũ trên máy cũ? | **Có**, nếu bản sao vẫn tồn tại | **Không**, sau khi verifier thu hồi seed cũ đúng cách |
| Phù hợp đổi thiết bị bình thường? | Có thể, theo chính sách ứng dụng | Có |
| Phù hợp khi nghi seed đã lộ? | **Không đủ** | **Nên thực hiện**, đồng thời điều tra và bảo vệ tài khoản |
| Có cần quyền thay đổi MFA ở dịch vụ? | Có thể không, nếu chỉ chuyển cùng seed | **Có** |
| Nguy cơ gián đoạn | Thấp hơn nếu chuyển thành công | Cần quy trình xác nhận và recovery rõ |

## 8. Thay thế, luân chuyển và thu hồi seed theo chính sách

**Thay thiết bị** và **luân chuyển seed** không phải lúc nào cũng là một. Luân chuyển (*rotation/re-enrollment*) nghĩa là dịch vụ tạo, đăng ký và bắt đầu **chấp nhận seed mới**, đồng thời ngừng chấp nhận seed cũ theo chính sách.

### 8.1. Luân chuyển bình thường

Một quy trình có thể gồm:

1. Người dùng yêu cầu thay authenticator sau khi đăng nhập đáng tin cậy và thực hiện **xác minh lại** phù hợp.
2. Dịch vụ tạo bản ghi authenticator mới ở trạng thái `pending`, không ghi đè seed đang hoạt động.
3. Người dùng đăng ký seed mới bằng ứng dụng đã chọn, nhập OTP xác nhận và kiểm tra kết quả.
4. Dịch vụ kích hoạt bản ghi mới, thu hồi bản ghi cũ **theo chính sách bảo mật rõ ràng**.
5. Dịch vụ thông báo thay đổi qua kênh đã đăng ký trước đó, ghi audit event và cung cấp hướng dẫn khôi phục.

Nếu cho phép **hai authenticator cùng hoạt động tạm thời** để tránh khóa người dùng, phải giới hạn thời gian/phạm vi, ghi rõ thiết bị nào còn quyền và có cơ chế kết thúc chấp nhận seed cũ. Với tài khoản đặc quyền hoặc nghi bị chiếm, **không nên duy trì khoảng chồng lấn không cần thiết**.

### 8.2. Khi mất máy, không còn mã OTP

Không thể yêu cầu người dùng trình mã từ một máy đã bị mất. Do đó dịch vụ cần **đường khôi phục đã chuẩn bị trước**, ví dụ:

- Một authenticator dự phòng đã đăng ký và bảo vệ độc lập.
- Các **recovery codes** tạo trước, được lưu an toàn và có cơ chế dùng một lần.
- Quy trình xác minh danh tính do tổ chức phê duyệt, có đánh giá rủi ro, giới hạn quyền nhân viên hỗ trợ và audit.

Không nên cho phép “gửi ảnh giấy tờ và đọc số điện thoại” như một cách mở khóa tự động không xét chính sách. Cũng không nên để nhân viên hỗ trợ tự xem seed cũ để đọc mã giúp người dùng: **không ai cần biết seed để hỗ trợ khôi phục hợp lệ**.

### 8.3. Phân biệt recovery code và OTP seed

Recovery code thường được sinh độc lập, dùng **một lần** để khôi phục hoặc xác thực dự phòng. Nếu thiết kế chỉ cần kiểm tra giá trị đúng/sai, dịch vụ có thể lưu **bộ kiểm tra băm có muối/khóa phù hợp** thay vì giữ recovery code dạng rõ. Đây là khác biệt với TOTP/HOTP seed, vốn thường phải được khôi phục để tính HMAC.

Recovery code phải có entropy đủ mạnh, được hạn chế lần thử, chỉ hiển thị một lần theo chính sách, có thể thu hồi và **không được dùng như mã OTP thông thường**. Khi một mã đã dùng, phải hủy khả năng sử dụng lại; khi tạo bộ mã mới, thu hồi bộ cũ.

### 8.4. Đổi khóa mã hóa khác với đổi seed

Máy chủ có thể **mã hóa lại các seed bằng khóa KMS/HSM mới** mà vẫn giữ nguyên giá trị seed. Đó là *rotation of encryption keys*, giúp quản lý khóa bảo vệ dữ liệu lưu trữ; **không vô hiệu hóa bản sao seed OTP đã bị lộ**.

Ngược lại, thay seed yêu cầu đăng ký lại authenticator ở phía người dùng và cập nhật verifier. Nếu seed đã từng bị sao chép, chỉ đổi khóa mã hóa database hoặc xóa ảnh QR hiện tại **không thể làm kẻ tấn công mất khả năng tạo OTP** từ bản sao seed đã có.

## 9. Xử lý sự cố khi bí mật OTP có thể đã bị lộ

### Ví dụ giả định

Một nhân viên vô tình tải bản ghi QR đăng ký TOTP lên một ticket hỗ trợ công khai trong nội bộ. Ngày hôm sau, hệ thống ghi nhận đăng nhập bất thường. Không thể chắc chắn đó là nguyên nhân duy nhất, nhưng seed có thể đã bị người ngoài phạm vi truy cập xem hoặc sao chép.

**Các bước ứng phó theo mức độ ưu tiên:**

1. **Ngăn lộ thêm:** giới hạn quyền xem ticket/bản sao, ngừng chia sẻ QR/URI, báo nhóm bảo mật theo quy trình. Không đăng lại ảnh QR trong báo cáo để “chứng minh”.
2. **Xác định phạm vi:** những tài khoản và authenticator nào có seed bị lộ; seed có hiện trong bản sao lưu, log, hệ thống hỗ trợ hoặc đồng bộ thiết bị không?
3. **Hạn chế quyền truy cập trái phép:** thu hồi hoặc vô hiệu hóa authenticator bị nghi lộ theo chính sách; sử dụng authenticator/recovery hợp lệ để giữ kênh khôi phục cho người dùng.
4. **Đăng ký seed mới:** thực hiện xác minh lại ở mức phù hợp rồi cấp seed mới, kiểm tra hoạt động và bảo đảm seed cũ **không còn được chấp nhận**.
5. **Kiểm tra phiên và thay đổi tài khoản:** rà soát đăng nhập bất thường, thu hồi session/token khi cần, kiểm tra authenticator mới bị thêm trái phép và thay đổi quyền/địa chỉ khôi phục.
6. **Khắc phục nguyên nhân:** ngăn seed xuất hiện trong logs/tickets, siết quyền truy cập và kiểm tra quy trình enrollment/backup.

**Đừng chỉ đổi mật khẩu.** Password và TOTP seed là các bí mật khác nhau; đổi password không thu hồi seed đã lộ. Ngược lại, nếu sự cố cho thấy mật khẩu hay session cũng bị lộ, phải xử lý **từng loại credential** theo phạm vi tương ứng.

### Dấu hiệu cần chú ý nhưng không đủ để kết luận riêng lẻ

- Người dùng nhận OTP ngoài dự kiến hoặc thông báo thay đổi MFA.
- Đăng nhập từ thiết bị/hoàn cảnh không nhận ra.
- Tài khoản có seed mới hoặc phương tiện dự phòng mới mà chủ tài khoản không yêu cầu.
- Nhiều lần đoán mã thất bại, thay đổi tốc độ sử dụng mã hoặc lệch bộ đếm HOTP bất thường.
- Tài liệu chứa QR/URI/seed xuất hiện trong kho lưu trữ không được cấp phép.

**Phân biệt nguyên nhân:** Một mã TOTP bị chuyển tiếp qua trang phishing không nhất thiết đồng nghĩa seed đã lộ; tương tự, việc seed bị lộ không nhất thiết phải có dấu hiệu phishing trước đó. Điều tra theo chứng cứ, nhưng khi có bằng chứng seed đã bị sao chép, cần thay seed chứ không chỉ chờ mã hiện tại hết hạn.

## 10. OTP gửi qua SMS hoặc email: điểm khác trong lưu trữ và thay thế

Với mã do máy chủ **sinh ngẫu nhiên và gửi qua SMS/email**, người dùng thường không giữ một seed HOTP/TOTP. Máy chủ quản lý mã đang có hiệu lực hoặc **bộ kiểm tra tương ứng**, kèm thời hạn, tài khoản, mục đích xác thực, trạng thái đã dùng và số lần thử.

Biện pháp quan trọng gồm:

- Sinh mã không thể đoán bằng nguồn ngẫu nhiên an toàn; tránh mã tuần tự hoặc dựa trên timestamp.
- Mỗi mã gắn với **đúng tài khoản, mục đích và ngữ cảnh**; không dùng mã reset password cho mục đích đăng nhập khác.
- Có hạn hiệu lực, giới hạn lần thử, từ chối mã đã dùng và quản lý gửi lại sao cho không tạo nhiều mã còn hiệu lực vô kiểm soát.
- Không lưu mã rõ trong log hoặc để nhân viên hỗ trợ đọc mã đang hiệu lực.
- Khi đổi số điện thoại/email nhận OTP, kiểm tra quyền thay đổi bằng một quy trình an toàn, thông báo kênh cũ nếu phù hợp và cân nhắc thời gian chờ khi rủi ro cao.

**Lưu ý:** SMS/email OTP có rủi ro chiếm SIM, chiếm hộp thư và chuyển tiếp mã qua phishing. Dù quản lý mã tốt, đây vẫn không mặc định là phương thức MFA chống phishing. Nếu thay số/email khi nghi bị xâm phạm, cần xem cả **kênh liên lạc** và **phiên đã cấp**, không chỉ xóa một mã.

## 11. Ba tình huống thực hành có lời giải

### Tình huống A — Chuyển điện thoại nhưng quên máy cũ

**Đề:** Lan dùng ứng dụng TOTP đã đồng bộ để mở tài khoản trên điện thoại mới. Sau đó Lan bán máy cũ mà không chắc đã xóa dữ liệu ứng dụng.

**Phân tích:** Nếu cả hai máy còn giữ **cùng seed**, mã trên máy cũ vẫn có thể hợp lệ. Việc đổi điện thoại không có nghĩa verifier đã vô hiệu hóa authenticator cũ.

**Hướng xử lý:** Nếu muốn cắt quyền của thiết bị cũ hoặc không thể bảo đảm máy cũ được xóa sạch, dùng quy trình **đăng ký seed mới tại dịch vụ**, kiểm tra mã mới rồi thu hồi seed cũ. Đồng thời đánh giá quyền truy cập tài khoản đồng bộ và thu hồi thiết bị đăng nhập khác nếu cần.

### Tình huống B — Database lưu seed đã mã hóa

**Đề:** Dịch vụ giữ TOTP seed mã hóa trong database nhưng mọi nhân viên hỗ trợ đều có thể yêu cầu một API giải mã bất kỳ seed nào.

**Phân tích:** Mã hóa lưu trữ không đủ nếu quyền **sử dụng khóa giải mã** quá rộng. Chức năng hỗ trợ không cần xem seed của người dùng để giúp đổi authenticator.

**Hướng xử lý:** Tách quyền theo chức năng, giới hạn giải mã trong verifier, kiểm soát identity dịch vụ với KMS/HSM, ghi audit việc truy cập và xóa tính năng hiển thị seed cho nhân viên hỗ trợ. Cung cấp workflow reset/re-enrollment có xác minh thay thế.

### Tình huống C — Thay khóa KMS sau sự cố

**Đề:** Một bản sao QR TOTP đã bị rò rỉ. Đội vận hành mã hóa lại database bằng khóa KMS mới rồi kết luận tài khoản an toàn.

**Phân tích:** Seed TOTP **không đổi** nên bản sao seed bị lộ vẫn có thể tạo mã. Đổi khóa mã hóa bảo vệ dữ liệu lưu, không thu hồi bản sao authenticator.

**Hướng xử lý:** Thu hồi bản ghi seed cũ, đăng ký seed mới cho người dùng bằng quy trình được bảo vệ, xác minh chức năng và kiểm tra session/audit. Đồng thời xử lý nơi QR bị rò rỉ và bảo vệ khóa mã hóa đúng cách.

## 12. Checklist cho người dùng và người thiết kế hệ thống

**Đối với người dùng**

- [ ] Chỉ đăng ký OTP trên website/ứng dụng thật; không gửi ảnh QR hoặc URI đăng ký cho người khác.
- [ ] Khóa và cập nhật thiết bị; hiểu chính sách đồng bộ/sao lưu của ứng dụng OTP.
- [ ] Có phương án dự phòng an toàn trước khi đổi/mất điện thoại.
- [ ] Khi máy cũ không còn tin cậy, yêu cầu **seed mới**, không chỉ sao chép mã sang máy mới.
- [ ] Khi nghi lộ seed hoặc bị phishing, báo sự cố, kiểm tra phiên và thay authenticator theo hướng dẫn chính thức.

**Đối với nhà cung cấp dịch vụ**

- [ ] Sinh seed bằng CSPRNG, mỗi authenticator dùng seed độc lập; không tái sử dụng giữa tài khoản.
- [ ] Đăng ký trên phiên đáng tin cậy, có xác minh OTP đầu tiên và hết hạn bản ghi chờ.
- [ ] Bảo vệ QR/URI, tránh cache, log, ticket và analytics chứa seed.
- [ ] Mã hóa seed khi lưu, bảo vệ khóa giải mã, cấp quyền tối thiểu và bảo vệ cả bản sao lưu.
- [ ] Kiểm tra TOTP/HOTP đúng cấu hình, giới hạn thử sai và ngăn phát lại mã.
- [ ] Có quy trình re-enrollment, trạng thái `revoked`, thông báo thay đổi và audit.
- [ ] Recovery không yếu hơn đáng kể đường MFA chính; recovery codes được dùng một lần.
- [ ] Phân biệt **đổi khóa mã hóa** với **đổi seed OTP** khi xử lý sự cố.
- [ ] Có khả năng thu hồi phiên và xác định phạm vi khi seed hoặc thiết bị bị xâm phạm.

## 13. Tài liệu để đối chiếu

- [RFC 4226 — HOTP](https://www.rfc-editor.org/rfc/rfc4226): cơ chế OTP theo bộ đếm, yêu cầu bảo vệ bí mật, đồng bộ và giới hạn thử.
- [RFC 6238 — TOTP](https://www.rfc-editor.org/rfc/rfc6238): cơ chế OTP theo thời gian, seed và quản lý cửa sổ xác minh.
- [NIST SP 800-63B — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): vòng đời authenticator, chống phát lại, giới hạn thử và bảo đảm xác thực.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): enrollment, recovery, các phương tiện MFA và rủi ro vận hành.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): bảo vệ bí mật, kiểm soát truy cập, quản lý khóa và luân chuyển.

**Kết luận:** Một mã OTP ngắn hạn chỉ là phần nhìn thấy được của một **bí mật dài hạn**. Muốn HOTP/TOTP an toàn, phải bảo vệ seed khi sinh, cấp phát, lưu và sử dụng; thiết kế xác minh có giới hạn thử/chống phát lại; đồng thời có cơ chế **đăng ký mới và thu hồi seed cũ** khi đổi thiết bị hoặc nghi lộ. Sao chép OTP sang máy mới, xóa QR hay đổi khóa mã hóa database **không tự thay thế seed**. Hiểu rõ sự khác biệt đó giúp duy trì MFA đúng bản chất và hạn chế nguy cơ tài khoản bị chiếm.
