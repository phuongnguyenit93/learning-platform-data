# Chứng minh sở hữu thiết bị và nguy cơ sao chép bí mật dùng chung

Một ứng dụng yêu cầu người dùng nhập mật khẩu và mã sáu chữ số trên điện thoại. Người vận hành thường diễn giải rằng mã đúng chứng minh người đăng nhập **đang cầm đúng chiếc điện thoại đã đăng ký**. Kết luận đó có thể sai: nếu bí mật tạo mã đã bị sao chép, một thiết bị khác cũng có thể sinh mã hợp lệ. Ngược lại, một khóa mật mã được giữ trong bộ xác thực có bảo vệ tốt có thể chứng minh quyền kiểm soát khóa mà không cần gửi khóa bí mật cho máy chủ.

Trong xác thực đa yếu tố (*multi-factor authentication – MFA*), **yếu tố sở hữu** (*possession factor*) không đơn giản là “người dùng có điện thoại”. Cần xem **bằng chứng nào được tạo**, **bên xác minh kiểm tra gì**, **bí mật hoặc khóa có thể sao chép đến đâu**, và **đường đăng ký, đồng bộ, khôi phục có làm suy yếu sự độc lập giữa các yếu tố hay không**.

Bài thuộc chương **Tính độc lập và mức bảo đảm xác thực**. Nội dung trình bày các nguyên lý bảo mật chung, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hoặc nhà cung cấp cụ thể.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **sở hữu vật lý một thiết bị**, **kiểm soát một bộ xác thực**, **kiểm soát một bí mật** và **chứng minh quyền kiểm soát một khóa mật mã**.
2. Giải thích cơ chế **bí mật dùng chung** (*shared secret*) của HOTP/TOTP và tại sao bản sao của seed có thể tạo mã hợp lệ như bản gốc.
3. Đọc được sự khác nhau giữa **mã OTP**, **HMAC challenge–response** và **chữ ký bất đối xứng** theo khả năng bị sao chép, chống phát lại và ràng buộc dịch vụ.
4. Đánh giá thận trọng **khóa bảo mật, passkey gắn thiết bị, passkey có đồng bộ**, tính năng **user verification** và cơ chế xác thực bằng thông báo đẩy.
5. Nhận diện những điểm phụ thuộc chung giữa mật khẩu, thiết bị, kho bí mật, tài khoản đồng bộ và cơ chế khôi phục.
6. Thiết kế yêu cầu đăng ký, lưu trữ, thay thế, thu hồi và kiểm thử bộ xác thực phù hợp với mức rủi ro của tài khoản.

## 2. Điều gì thực sự được chứng minh?

Trong một phiên xác thực, cần phân biệt bốn phát biểu sau:

| Phát biểu | Bằng chứng cần có | Điều **chưa** chắc được chứng minh |
| --- | --- | --- |
| “Người này có điện thoại” | Quan sát vật lý hoặc quy trình kiểm tra tương ứng | Điện thoại chứa đúng khóa đã đăng ký |
| “Người này nhận được SMS ở số X” | Mã gửi tới số X được trình lại | Đang sở hữu đúng chiếc điện thoại ban đầu |
| “Bên này biết seed OTP K” | Mã OTP được tính đúng từ K | Chỉ có duy nhất một bản K; bản K chưa bị sao chép |
| “Bên này có thể sử dụng private key tương ứng khóa công khai đã đăng ký” | Chữ ký hợp lệ trên thử thách mới | Khóa nằm trên một thiết bị duy nhất hoặc người chủ hợp pháp vừa thao tác |

**Bằng chứng mật mã chứng minh khả năng sử dụng một bí mật hoặc khóa trong thời điểm xác thực; tự nó không chứng minh tính duy nhất vật lý của thiết bị.** Nếu khóa bị nhân bản, được đồng bộ hoặc bị phần mềm độc hại sử dụng trái phép, bên xác minh có thể thấy một phản hồi hợp lệ mà không biết có bao nhiêu bản khóa tồn tại.

### 2.1. Những khái niệm phải tách riêng

- **Thiết bị:** điện thoại, máy tính, thẻ thông minh, khóa bảo mật hoặc thiết bị khác.
- **Bộ xác thực (*authenticator*):** cơ chế lưu giữ và dùng bí mật/khóa để tạo bằng chứng xác thực.
- **Bí mật/khóa:** dữ liệu cần được bảo vệ; có thể là seed đối xứng hoặc private key.
- **Bên xác minh (*verifier*):** dịch vụ kiểm tra bằng chứng và quyết định xác thực.
- **Người dùng đã đăng ký:** chủ thể được liên kết với bộ xác thực trong quy trình enrollment/binding.
- **Bước kích hoạt:** PIN, sinh trắc hoặc thao tác tương tác để cho phép authenticator sử dụng khóa.

Một điện thoại có thể chứa nhiều authenticator; một authenticator có thể được khôi phục trên nhiều thiết bị tùy thiết kế. Vì thế **“mỗi thiết bị là một yếu tố”** và **“mỗi mã là một thiết bị”** đều là suy luận thiếu cơ sở.

## 3. Bốn cơ chế chứng minh thường gặp

| Cơ chế | Bí mật/khóa ở phía người dùng | Phía verifier cần gì? | Bằng chứng phiên | Điểm cần cảnh giác |
| --- | --- | --- | --- | --- |
| **HOTP/TOTP** | Seed đối xứng K | K hoặc cách xác minh dẫn xuất từ K | Mã ngắn đúng cho bộ đếm/thời gian | Sao chép seed tạo bộ sinh mã tương đương |
| **HMAC challenge–response** | Khóa đối xứng K | Thường phải bảo vệ K hoặc năng lực xác minh tương đương | MAC trên challenge | Sao chép K; rò rỉ khóa ở phía verifier |
| **Chữ ký bất đối xứng** | Private key | Public key đã đăng ký | Chữ ký trên challenge/ngữ cảnh | Private key có thể bị xuất, đồng bộ hoặc sử dụng trái phép tùy authenticator |
| **SMS/đẩy thông báo** | Quyền nhận tin hoặc credential ứng dụng | Hạ tầng gửi tin/push và trạng thái đăng ký | Mã hoặc approval được kiểm tra | SIM swap, chiếm phiên, push fatigue, yếu tố đích không được ràng buộc |

Không phải mọi “push” đều là một giao thức chứng minh sở hữu như nhau: có hệ thống dùng một phản hồi ứng dụng đã được ký, có hệ thống chủ yếu dựa trên trạng thái phiên và API. Phải xem thiết kế cụ thể thay vì chỉ dựa vào tên chức năng.

### 3.1. Ba câu hỏi khi đọc giao thức

1. **Tươi mới (*freshness*):** phản hồi có liên kết với thử thách, thời gian hoặc bộ đếm mới để chống dùng lại không?
2. **Ràng buộc (*binding*):** phản hồi có liên kết với đúng tài khoản, dịch vụ, phiên hoặc giao dịch cần xác thực không?
3. **Bảo vệ khóa:** cần đánh cắp hoặc điều khiển điều gì để tạo được phản hồi hợp lệ?

Ba câu hỏi này giúp phân biệt một mã OTP ngắn với một chữ ký xác thực bị ràng buộc chặt vào dịch vụ và thử thách mới.

## 4. TOTP/HOTP: mã đúng không chứng minh thiết bị duy nhất

**HOTP** là cơ chế mã dùng một lần dựa trên HMAC và bộ đếm; **TOTP** phát triển từ nguyên lý tương tự nhưng dùng giá trị thời gian chia bước. Về mặt khái niệm:

\[
\operatorname{HOTP}(K,C)=\operatorname{Truncate}(\operatorname{HMAC}(K,C))
\]

\[
\operatorname{TOTP}(K,t)=\operatorname{HOTP}\left(K,\left\lfloor\frac{t-T_0}{X}\right\rfloor\right)
\]

Trong đó, \(K\) là **bí mật gốc dùng chung**, \(C\) là bộ đếm, \(X\) là độ dài bước thời gian và \(T_0\) là mốc bắt đầu. Trước khi hiển thị mã ngắn, thuật toán còn thực hiện các bước định dạng/giảm số chữ số theo đặc tả. Công thức trên dùng để hiểu mô hình, **không phải mã triển khai hoàn chỉnh**.

Sơ đồ:

~~~text
           Enrollment: cấp seed K
                    |
           +--------+--------+
           |                 |
           v                 v
      Authenticator      Verifier
         giữ K             giữ K
           |                 |
           v                 v
    Tính TOTP(K,t)     Tính/kiểm tra theo K,t
           |                 |
           +---- mã OTP ---->|
                             |
                    So khớp + giới hạn thử
~~~

Ở trạng thái bình thường, người có authenticator đã đăng ký trình mã phù hợp. Tuy nhiên, nếu seed \(K\) từng bị sao chép trong khi đăng ký, sao lưu hoặc sau đó, **mọi bản sao có cùng seed và thời gian tương ứng đều có thể sinh mã hợp lệ**.

### 4.1. Ví dụ hai điện thoại cùng sinh mã

~~~text
Điện thoại A: seed K ──> TOTP = 482731
                            ^
                            |  cùng seed, cùng bước thời gian
                            v
Điện thoại B: seed K ──> TOTP = 482731

Verifier: biết K, kiểm tra mã 482731
          -> không thể chỉ nhờ mã mà xác định A hay B
~~~

**Số 482731** chỉ là ví dụ minh họa, không phải mã đang hoạt động.

Do đó, việc app hiển thị một mã đúng không chứng minh **“chính chiếc điện thoại A đã đăng ký”** đang ở trong tay người dùng. Nó chủ yếu chứng minh bên trình mã đang có **khả năng tạo hoặc nhận được mã hợp lệ**; seed có thể vẫn chỉ nằm trên A, hoặc đã bị sao chép.

### 4.2. Những nơi seed TOTP có thể bị sao chép

- **Mã QR và chuỗi thiết lập** trong lúc enrollment bị chụp ảnh, lưu log hoặc chia sẻ ngoài ý muốn.
- **Bản sao lưu/đồng bộ authenticator** được bảo vệ chưa đủ tốt.
- **Thiết bị đã bị xâm nhập** làm lộ seed nếu phần mềm lưu trữ cho phép đọc/xuất.
- **Kho lưu phía verifier** bị lộ hoặc nhân viên/dịch vụ có quyền truy cập không cần thiết.
- **Quy trình chuyển thiết bị** tái sử dụng seed cũ thay vì quản lý đăng ký thiết bị mới theo chính sách.
- **Tài liệu/hồ sơ hỗ trợ** vô tình lưu lại QR, URI đăng ký hoặc seed ở dạng có thể đọc.

Một bản sao seed **không nhất thiết phải đánh cắp điện thoại gốc**. Đây là khác biệt quan trọng giữa *chiếm quyền sở hữu thiết bị vật lý* và *chiếm năng lực tạo bằng chứng*.

### 4.3. HOTP có được miễn rủi ro sao chép?

Không. HOTP dùng bộ đếm thay vì thời gian, nhưng vẫn dựa vào cùng một seed \(K\). Việc sao chép seed cho phép bên khác tạo mã phù hợp; sự chênh lệch bộ đếm có thể làm một số mã bị verifier từ chối hoặc cần đồng bộ lại, **không tạo bảo đảm seed không thể bị nhân bản**.

## 5. Bí mật dùng chung: rủi ro ở cả hai phía

Trong mô hình đối xứng, **cả authenticator và verifier** (hoặc hệ thống xác minh được ủy quyền) thường phải giữ bí mật đủ để tạo hoặc kiểm tra đáp ứng. Điều này tạo hai miền bảo vệ.

| Nơi chứa bí mật | Tình huống rủi ro | Hậu quả |
| --- | --- | --- |
| Thiết bị người dùng | Mất máy, malware, sao lưu/đồng bộ không an toàn | Bên khác có thể tạo mã nếu lấy được K |
| Máy chủ verifier | Cơ sở dữ liệu seed bị lộ, quyền quản trị quá rộng | Có thể ảnh hưởng nhiều tài khoản cùng lúc |
| Luồng enrollment | QR/URI bị chụp hoặc truyền sai nơi | Secret lộ trước cả lần xác thực đầu tiên |
| Hệ thống hỗ trợ/khôi phục | Tiết lộ seed hoặc tái dùng seed trong ticket | Mất tính bảo mật dù luồng đăng nhập bình thường an toàn |

**Mã OTP hiển thị không phải bí mật gốc**, nhưng vẫn là bằng chứng nhạy cảm trong thời gian nó còn hợp lệ và không được lưu/in công khai. Quan trọng hơn, bảo vệ mã OTP không thay thế bảo vệ seed: seed bị lộ cho phép tính nhiều mã tương lai.

### 5.1. Kiểm soát phù hợp cho verifier

- Mã hóa dữ liệu nhạy cảm khi lưu và truyền, tách quyền truy cập, theo dõi hoạt động truy xuất seed.
- Dùng cơ chế quản lý khóa/HSM hoặc dịch vụ chuyên trách phù hợp kiến trúc và mức bảo đảm.
- Không đưa seed vào **log, telemetry, crash report, ticket, analytics** hoặc môi trường kiểm thử kém bảo vệ.
- Giới hạn số lần thử mã, độ lệch thời gian hợp lý và xử lý tái sử dụng mã theo chính sách.
- Khi nghi ngờ seed bị lộ, **thu hồi đăng ký cũ và tạo seed mới** sau khi xác minh người dùng đủ mạnh; chỉ đổi mật khẩu không sửa được seed bị sao chép.
- Tách biệt môi trường và quyền của người vận hành để hạn chế ảnh hưởng hàng loạt.

Không nên suy rằng “seed đã được mã hóa trong database” là đủ: nếu ứng dụng hoặc tài khoản vận hành có thể giải mã hàng loạt, đó vẫn là một đường xâm nhập cần bảo vệ.

## 6. Challenge–response với khóa đối xứng

Không phải mọi bằng chứng sở hữu dùng chung bí mật đều là OTP thời gian. Một bộ xác thực có thể nhận **challenge mới** và trả **mã xác thực thông điệp** (*MAC*) dựa trên khóa đối xứng.

~~~text
Verifier                               Authenticator
   |                                        |
   |------ challenge ngẫu nhiên ---------->|
   |                                        |
   |                               R = MAC(K, challenge,
   |                                      ngữ cảnh được ràng buộc)
   |                                        |
   |<------------- R ----------------------|
   |                                        |
   |-- Kiểm tra K, challenge, ngữ cảnh ---->|
~~~

Nếu được thiết kế đúng, challenge mới giúp chống **phát lại một phản hồi cũ**. Nhưng nếu khóa \(K\) bị sao chép, bản sao vẫn có thể tạo phản hồi hợp lệ cho những challenge mới. Một challenge ngẫu nhiên **không tự tạo tính không thể nhân bản của bí mật**.

Để có giá trị bảo vệ, cần:

1. Challenge đủ khó đoán, còn hiệu lực trong một khoảng phù hợp và **không tái dùng**.
2. Phản hồi ràng buộc với đúng tài khoản, mục đích và bối cảnh phiên/giao dịch khi cần.
3. Verifier kiểm tra đúng thuật toán, khóa, challenge, freshness và chống replay.
4. Bí mật được bảo vệ ở cả nơi tạo phản hồi lẫn nơi xác minh.

Nếu chỉ ký/MAC một chuỗi challenge nhưng bỏ qua loại giao dịch hoặc dịch vụ, một phản hồi có thể bị dùng sai ngữ cảnh trong thiết kế không an toàn. Vì thế cần xem **giao thức hoàn chỉnh**, không chỉ có phép tính mật mã.

## 7. Chữ ký bất đối xứng: verifier không cần giữ private key

Trong mô hình bất đối xứng, authenticator tạo cặp khóa:

- **Private key:** dùng ký, cần được bảo vệ ở phía authenticator.
- **Public key:** đăng ký tại verifier, dùng kiểm tra chữ ký và không cần giữ bí mật.

~~~text
        Khi đăng ký
Authenticator                               Verifier
 Tạo private/public key ---- public key ----> Lưu khóa công khai
 Giữ private key

        Khi xác thực
Verifier --- challenge mới, ngữ cảnh -------> Authenticator
Verifier <---------- chữ ký --------------- Authenticator
         Kiểm tra public key, challenge,
         tài khoản, ngữ cảnh và chính sách
~~~

**Ưu điểm quan trọng:** một vụ lộ cơ sở dữ liệu chỉ chứa **public keys** không trực tiếp cung cấp private keys cho kẻ tấn công như vụ lộ các seed TOTP. Đây là một lợi ích kiến trúc đáng kể, mặc dù verifier vẫn phải chống sửa binding tài khoản, xâm nhập phiên và các đường cấp credential mới.

**Giới hạn:** chữ ký hợp lệ chứng minh bên tạo chữ ký có thể sử dụng private key tương ứng. Nếu private key bị xuất, đồng bộ, sao chép hoặc một tiến trình trên thiết bị bị chiếm có thể yêu cầu ký, một chữ ký hợp lệ **không tự xác nhận** người dùng thật đã chủ động thao tác hay chỉ có một thiết bị chứa khóa.

### 7.1. Giữ khóa trong phần cứng có ích thế nào?

Một bộ xác thực có **khóa không cho xuất trực tiếp**, cơ chế chống thử PIN hàng loạt và yêu cầu kích hoạt tại chỗ có thể làm việc nhân bản khóa khó hơn đáng kể.

Tuy nhiên:

- “Hardware-backed” là đặc điểm cần được **chứng minh hoặc bảo đảm bằng thiết kế/attestation và chính sách phù hợp**, không chỉ tin vào tên sản phẩm.
- Không cho xuất khóa không đồng nghĩa hoàn toàn không thể dùng khóa trái phép: malware hoặc thiết bị đã mở khóa có thể lợi dụng đường gọi ký tùy biện pháp bảo vệ.
- Thuộc tính **không xuất được** khác với **không thể bị xâm nhập bằng mọi cách**.
- Attestation có thể hỗ trợ nhận biết loại hoặc đặc tính authenticator trong bối cảnh phù hợp, nhưng không tự bảo đảm từng phiên là do chủ tài khoản thực hiện; cũng cần cân nhắc quyền riêng tư và chính sách tin cậy.

## 8. FIDO2/WebAuthn: chứng minh khóa và ràng buộc dịch vụ

WebAuthn/FIDO2 là ví dụ nổi bật của xác thực mật mã với **challenge mới** và ràng buộc với **relying party (RP)**. Ở mức ý tưởng, khi kiểm tra assertion đăng nhập, verifier cần xác thực:

~~~text
Tài khoản / credential đã đăng ký?
             |
             v
Challenge có đúng lượt yêu cầu, chưa hết hạn?
             |
             v
Chữ ký hợp lệ với public key của credential?
             |
             v
RP ID hash, origin và các ràng buộc giao thức đúng?
             |
             v
User Presence / User Verification có đạt policy?
             |
             v
Chấp nhận hoặc từ chối theo chính sách phiên
~~~

Đây là **sơ đồ kiểm tra khái niệm**, không phải danh sách thay thế đầy đủ quy trình xác minh WebAuthn theo đặc tả. Triển khai thực tế phải sử dụng thư viện/giao thức được kiểm thử và chính sách tương ứng.

### 8.1. Vì sao cơ chế này giúp chống phishing?

Trong một triển khai WebAuthn đúng, bằng chứng chữ ký được ràng buộc với **RP ID/origin và challenge** của dịch vụ thật. Trang giả mạo ở origin khác thường không thể khiến authenticator tạo một assertion hợp lệ cho dịch vụ thật theo cách mã TOTP nhập tay có thể bị chuyển tiếp.

Nhưng **phishing resistance không đồng nghĩa miễn nhiễm mọi tấn công**:

- Thiết bị/phiên sau khi đăng nhập có thể bị chiếm.
- Verifier có thể có cấu hình origin hoặc recovery yếu.
- Người dùng có thể bị dẫn sang một **phương thức fallback** không chống phishing.
- Một ứng dụng độc hại có thể lợi dụng quyền truy cập hoặc thao tác đã được người dùng chấp nhận.

Vì thế, phải đánh giá **cả phương thức đăng nhập và đường đi vòng còn được cho phép**.

### 8.2. User Presence và User Verification

Hai thuộc tính cần tách rõ:

| Thuộc tính | Ý nghĩa | Không tự chứng minh |
| --- | --- | --- |
| **UP – User Presence** | Có sự hiện diện/tương tác theo cơ chế authenticator, ví dụ chạm khóa | Đã kiểm tra PIN hoặc sinh trắc |
| **UV – User Verification** | Authenticator kiểm tra người dùng cục bộ theo cơ chế được hỗ trợ | Khóa không thể sao chép, người dùng không thể bị lừa hoặc thiết bị không bị chiếm |

Một khóa có **UP nhưng không UV** có thể cung cấp yếu tố sở hữu được bảo vệ tốt; điều này **không tự biến** nó thành một authenticator đa yếu tố. Khi chính sách yêu cầu xác minh người dùng cục bộ, verifier cần yêu cầu và kiểm tra UV phù hợp. PIN hoặc sinh trắc tại thiết bị là **cơ chế kích hoạt/kiểm tra tại authenticator**, không phải một chuỗi bí mật nhất thiết phải gửi cho ứng dụng.

## 9. Passkey gắn thiết bị và passkey được đồng bộ

Không phải mọi passkey có cùng đặc tính về khả năng sao chép hoặc khôi phục.

| Đặc tính | Credential gắn thiết bị (*device-bound*) | Credential có thể đồng bộ (*syncable*) |
| --- | --- | --- |
| Mục tiêu lưu trữ | Private key được ràng buộc/bảo vệ tại authenticator cụ thể | Credential có cơ chế đồng bộ/khôi phục qua hệ sinh thái |
| Dùng trên thiết bị khác | Thường cần đăng ký thêm authenticator | Có thể có bản dùng được sau đồng bộ |
| Khả năng phục hồi khi mất máy | Phụ thuộc bộ xác thực dự phòng và recovery | Có thể thuận tiện hơn khi đổi máy |
| Rủi ro phải đánh giá | Mất máy, kích hoạt trái phép, thiết bị bị chiếm | Bảo vệ tài khoản đồng bộ, thiết bị tham gia, khôi phục và quyền truy cập khóa |
| Điều **không được suy ra** | “Không thể bị tấn công” | “Không còn MFA” hoặc “mọi bản đồng bộ đều yếu” |

**Một passkey được đồng bộ vẫn có thể cho xác thực chống phishing và yêu cầu UV.** Tuy nhiên, chứng minh quyền sử dụng **credential đã đăng ký** không phải chứng minh **đúng một chiếc điện thoại vật lý duy nhất** đang tồn tại. Nếu tổ chức cần một khóa được giữ trên thiết bị/loại phần cứng được quản lý, phải có chính sách, loại authenticator và kiểm chứng thuộc tính phù hợp.

WebAuthn có những tín hiệu về khả năng backup/trạng thái backup đối với credential trong các trường hợp hỗ trợ; chúng **không thay thế toàn bộ xác minh cấu hình thiết bị hoặc attestation**, và việc diễn giải cần theo đặc tả, phần mềm phía verifier và chính sách áp dụng.

### 9.1. “Có thể đồng bộ” khác “bị lộ”

Đồng bộ được bảo vệ bằng mật mã không mặc nhiên có nghĩa private key đang bị kẻ tấn công đọc được. Đánh giá đúng phải hỏi:

- Ai có thể thêm thiết bị vào tài khoản đồng bộ?
- Khóa được mã hóa và quản lý khôi phục ra sao?
- Có yêu cầu xác minh người dùng tại mỗi lần dùng credential không?
- Nếu tài khoản đồng bộ bị chiếm, những bước nào còn ngăn tạo thêm bản sử dụng được?
- Có thể phát hiện, quản lý và thu hồi những credential/thiết bị không còn tin cậy không?

Đó là đánh giá **mô hình đe dọa**, không phải phép đếm thiết bị.

## 10. Sinh trắc học và PIN có vai trò gì trong chứng minh sở hữu?

Một thiết bị có thể yêu cầu PIN, dấu vân tay hoặc nhận diện khuôn mặt **trước khi dùng khóa riêng**. Cần phân biệt:

1. **Mở khóa giao diện thiết bị:** có thể cho truy cập màn hình chính, nhưng chưa chắc được yêu cầu lại khi dùng authenticator.
2. **Kích hoạt authenticator:** một bước cụ thể để cho phép dùng khóa hoặc seed.
3. **User verification được báo và kiểm tra:** giao thức cho bên xác minh biết authenticator đã thực hiện kiểm tra cục bộ theo chính sách.

Một ứng dụng hiển thị “Đã xác minh khuôn mặt” không tự là bằng chứng mật mã cho máy chủ nếu bước đó chỉ xảy ra trên giao diện ứng dụng mà không có cơ chế ràng buộc với assertion.

**PIN dự phòng và sinh trắc** có thể là **hai lựa chọn thay thế** để kích hoạt cùng một khóa. Không cộng cả hai thành ba yếu tố trong một phiên nếu chỉ một lựa chọn được thực hiện.

## 11. SMS và thông báo đẩy: chứng minh cái gì?

### 11.1. Mã qua SMS

Mã SMS được gửi tới **số điện thoại**. Người trình đúng mã chứng minh có khả năng nhận hoặc truy cập mã đó tại thời điểm xác minh; nó **không chứng minh độc quyền sở hữu chiếc điện thoại ban đầu**.

Những đường mất quyền kiểm soát cần xem xét:

- Chuyển SIM/chiếm số (*SIM swap*, port-out).
- Chuyển tiếp SMS, thông báo hiện trên thiết bị khác hoặc hệ sinh thái đồng bộ.
- Lừa người dùng đọc/nhập mã trên trang giả.
- Thay số qua quy trình hỗ trợ hoặc khôi phục yếu.

SMS có thể đem lại giá trị bổ sung ở một số bối cảnh, nhưng thường không được xếp tương đương phương thức mật mã chống phishing, và nhiều tiêu chuẩn xem mạng điện thoại là kênh có giới hạn.

### 11.2. Push approval

Một thông báo “Approve / Deny” có thể an toàn hơn hoặc yếu hơn tùy thiết kế:

- Thiết bị/app được đăng ký bằng khóa hoặc thông tin xác thực nào?
- Phản hồi có được ràng buộc mật mã với **challenge, tài khoản và yêu cầu cụ thể** không?
- Có yêu cầu xác minh người dùng/khóa màn hình thích hợp không?
- Có hiển thị **tên dịch vụ, vị trí ước lượng, hành động đang được duyệt** cho người dùng không?
- Có bảo vệ trước **push fatigue**, bấm đồng ý nhầm và lặp yêu cầu không?

Number matching hoặc hiển thị thông tin giao dịch có thể giảm **chấp thuận nhầm**, nhưng **không tự biến** mọi push thành giao thức chống phishing mạnh như WebAuthn. Bấm “Có” nhiều lần không tạo thêm nhiều yếu tố.

## 12. Tính độc lập: khác nhóm yếu tố chưa đủ

Giả sử tài khoản yêu cầu mật khẩu và TOTP:

~~~text
                       Tài khoản đăng nhập
                              |
                  +-----------+-----------+
                  |                       |
              Mật khẩu                 TOTP seed
                  |                       |
                  +-----------+-----------+
                              |
                 Cùng kho bí mật / cùng
                 tài khoản đồng bộ / cùng
                   thiết bị đã bị chiếm?
                              |
                              v
                    Nguy cơ chiếm đồng thời
~~~

Mật khẩu thuộc **kiến thức**, bộ xác thực TOTP thường thuộc **sở hữu/kiểm soát authenticator**. Việc hai nhóm khác nhau có thể đáp ứng định nghĩa MFA, **nhưng không có nghĩa hai đường tấn công độc lập về thống kê hoặc tổ chức**.

Những phụ thuộc cần phân tích:

| Phụ thuộc chung | Câu hỏi kiểm tra | Nguy cơ |
| --- | --- | --- |
| Kho mật khẩu chứa cả seed OTP | Ai có thể mở/đồng bộ kho? | Một lần chiếm kho có thể cung cấp cả hai |
| Một tài khoản cloud đồng bộ nhiều credential | Quy trình thêm thiết bị mới mạnh đến đâu? | Lạm dụng quyền tài khoản đồng bộ |
| Điện thoại đã mở khóa | Có yêu cầu xác minh lại trước mỗi hành động nhạy cảm? | Lợi dụng phiên/thiết bị đang hoạt động |
| Email khôi phục | Có thể reset cả password và MFA qua email? | Bỏ qua hai yếu tố đăng nhập |
| Helpdesk | Có thể tắt MFA chỉ bằng thông tin dễ tra cứu? | Leo thang qua quy trình hỗ trợ |
| Verifier giữ nhiều seed đối xứng | Ai có thể truy xuất giải mã hàng loạt? | Rò rỉ nhiều tài khoản từ một điểm |

### 12.1. Khác biệt giữa phân loại và mức bảo đảm

Một đánh giá có trách nhiệm nên ghi riêng:

- **Phân loại:** có bao nhiêu nhóm yếu tố thực sự được xác minh?
- **Khả năng nhân bản:** có thể sao chép seed/khóa ở những vị trí nào?
- **Ràng buộc ngữ cảnh:** bằng chứng có ràng buộc challenge, RP/origin hoặc giao dịch không?
- **Khôi phục:** có thể tạo một authenticator mới dễ hơn dùng authenticator cũ không?
- **Mức bảo đảm tổng thể:** có đáp ứng yêu cầu chính sách/tiêu chuẩn được chọn không?

Không có quy tắc đúng cho mọi tổ chức rằng “hai thiết bị luôn an toàn hơn một thiết bị” hoặc “bất kỳ OTP nào đều tương đương một khóa bảo mật”.

## 13. Enrollment: chỗ dễ tạo bản sao đầu tiên

Khi hệ thống đăng ký một authenticator mới, thường có một **bí mật hoặc khóa gắn với tài khoản**. Đây là thời điểm nhạy cảm vì người dùng có thể chụp QR, lưu ảnh thiết lập hoặc chuyển thông tin sang một thiết bị khác.

### 13.1. Đăng ký TOTP

Luồng đúng về nguyên tắc:

~~~text
Xác minh người dùng đủ mạnh
            |
            v
Tạo seed mới, ngẫu nhiên, riêng cho đăng ký này
            |
            v
Chuyển seed qua kênh được bảo vệ
            |
            v
Người dùng thiết lập authenticator
            |
            v
Xác minh mã chứng minh cài đặt thành công
            |
            v
Kích hoạt binding + ghi audit/cảnh báo
~~~

**Không được coi QR còn hiển thị sau đăng ký là thông tin vô hại**: nếu nó chứa seed, ai có bản sao có thể tạo cùng mã. Nên giới hạn thời gian hiển thị, tránh lưu vào lịch sử ảnh/log và kiểm soát quy trình đổi thiết bị.

### 13.2. Đăng ký authenticator bất đối xứng

Mô hình chủ yếu là tạo/lưu private key trong authenticator và chuyển **public key, credential metadata hợp lệ** cho verifier, gắn với đúng tài khoản và ngữ cảnh đăng ký.

Lúc này cần kiểm tra:

- Ai cho phép **thêm authenticator**?
- Tài khoản đã được xác minh và có yêu cầu step-up hay không?
- Có kiểm tra **attestation** hoặc thuộc tính thiết bị nếu chính sách yêu cầu không?
- Có phát hiện những thay đổi bất thường khi thêm nhiều authenticator không?
- Có lưu đủ dữ liệu để **thu hồi credential** bị nghi xâm nhập không?

Lợi ích “verifier không giữ private key” chỉ có ý nghĩa nếu quyền **đăng ký public key mới** và sửa binding tài khoản cũng được bảo vệ.

## 14. Backup, đổi máy và khôi phục: tính độc lập không dừng ở login

Một hệ thống có hai nhóm yếu tố mạnh khi đăng nhập vẫn có thể bị vượt qua qua tính năng **“Tôi mất điện thoại”**.

### 14.1. Những đường bypass thường gặp

- Reset authenticator bằng email chưa được xác minh đủ mạnh.
- Cấp lại seed hoặc cho đăng ký token mới chỉ qua một mật khẩu đã lộ.
- Nhân viên hỗ trợ xóa MFA dựa trên vài câu hỏi cá nhân dễ thu thập.
- Recovery code được lưu chung với mật khẩu.
- Phiên đăng nhập cũ cho phép thêm thiết bị mới mà không xác thực lại.

### 14.2. Yêu cầu tối thiểu của quy trình recovery

1. Xác định **mức độ nhạy cảm của tài khoản** và ngưỡng bằng chứng cần để phục hồi.
2. Có **phương thức dự phòng được đăng ký trước** khi có thể, thay vì tạo lỗ hổng hỗ trợ khẩn cấp.
3. Khi thêm hoặc thay authenticator, yêu cầu **xác thực lại/step-up** tương xứng.
4. Thông báo tới kênh đã đăng ký, lưu audit và có cơ chế phản hồi khi phát hiện thay đổi trái phép.
5. Thu hồi seed/credential cũ bị nghi lộ và tạo khóa/seed mới phù hợp.
6. Với tài khoản đặc quyền, cân nhắc **phê duyệt độc lập và kiểm soát nhiều người** cho recovery rủi ro cao.
7. Không tiết lộ trực tiếp seed, private key hoặc recovery code trong ticket/log.

Khôi phục có thể cần giải pháp riêng để đáp ứng khả năng tiếp cận và tình huống mất thiết bị. Mục tiêu là **không biến recovery thành con đường dễ nhất cho kẻ tấn công**.

## 15. Thiết kế chống phát lại và chống lừa đảo

**Replay** là sử dụng lại bằng chứng đã có; **phishing** có thể thu bằng chứng hoặc điều khiển người dùng cấp bằng chứng cho phiên của kẻ tấn công. Hai vấn đề có liên quan nhưng không giống nhau.

| Biện pháp | Giúp đối phó | Giới hạn |
| --- | --- | --- |
| Thử thách ngẫu nhiên, mới cho từng phiên | Replay chữ ký/MAC cũ | Không ngăn kẻ tấn công có private key/seed tạo phản hồi mới |
| TOTP bước thời gian ngắn | Giảm thời gian mã có hiệu lực | Không ngăn chuyển tiếp mã theo thời gian thực |
| Rate limiting và kiểm soát dùng lại OTP | Đoán mã và dùng lại cùng OTP | Không giải quyết seed bị sao chép |
| Ràng buộc RP/origin đúng trong WebAuthn | Nhiều kiểu phishing/replay giữa dịch vụ | Không ngăn chiếm phiên sau xác thực |
| Transaction binding/phê duyệt có ngữ cảnh | Xác nhận nhầm một giao dịch khác | Chỉ hiệu quả khi nội dung xác minh được ràng buộc và bảo vệ |
| Yêu cầu UV hoặc PIN kích hoạt tại authenticator | Dùng khóa trái phép khi thiếu bước kích hoạt | Phụ thuộc chất lượng authenticator và chính sách |

**Đừng nhầm “mã chỉ dùng một lần” với “mã không thể bị lừa lấy”.** Một mã chưa từng dùng vẫn có thể bị nhập vào trang giả và được kẻ tấn công chuyển tiếp ngay.

## 16. Đánh giá mức bảo đảm: không suy từ biểu tượng điện thoại

Các hệ thống xác thực có thể được đánh giá theo khung **Authentication Assurance Level (AAL)** hoặc chính sách doanh nghiệp khác. Chỉ nhìn vào việc “có một thiết bị” hoặc “có hai bước” là chưa đủ để gán mức bảo đảm.

Đánh giá ít nhất:

| Khía cạnh | Câu hỏi |
| --- | --- |
| **Nguồn bí mật/khóa** | Khóa được tạo ở đâu và ai có quyền truy cập? |
| **Khả năng sao chép** | Seed/private key có thể xuất, backup hoặc đồng bộ không? |
| **Bảo vệ bộ xác thực** | Có khóa bảo vệ, secure hardware, chống đoán PIN và kiểm soát thao tác ký không? |
| **Phishing resistance** | Bằng chứng có được ràng buộc với dịch vụ/origin không? |
| **Xác minh người dùng** | Có yêu cầu UV và verifier có kiểm tra kết quả không? |
| **Enrollment/recovery** | Ai có thể thêm hoặc thay authenticator và bằng chứng cần gì? |
| **Bảo vệ verifier** | Có giữ seed đối xứng? Làm sao bảo vệ và giám sát? |
| **Session management** | Session có thể bị chiếm hoặc kéo dài khi không xác thực lại không? |
| **Độc lập trước tấn công** | Một kho/tài khoản/thiết bị bị chiếm có làm lộ mọi yếu tố không? |

Khi cần tuyên bố đáp ứng một mức AAL hoặc chuẩn cụ thể, phải đối chiếu **đúng phiên bản tài liệu quy phạm và loại authenticator thực tế**. Bài học này không thay thế kiểm thử/chứng nhận chính thức.

## 17. Ma trận rủi ro theo tình huống

| Tình huống | Điều xảy ra | Bằng chứng “sở hữu” còn nói lên điều gì? | Xử lý ưu tiên |
| --- | --- | --- | --- |
| Điện thoại thất lạc, seed chỉ nằm trong app có bảo vệ | Người khác cầm được máy | Chưa biết họ tạo được OTP hay không | Khóa/thu hồi authenticator theo chính sách, bảo vệ tài khoản |
| Seed TOTP bị sao chép từ ảnh QR | Bản sao tạo được mã | Không xác định được thiết bị gốc | Revoke seed và enroll lại qua xác minh đủ mạnh |
| Verifier bị lộ kho seed | Nhiều tài khoản có thể bị nhân bản OTP | Mã hợp lệ không chứng minh quyền kiểm soát thiết bị gốc | Ứng cứu rò rỉ, tái đăng ký và bảo vệ phía server |
| Khóa FIDO gắn thiết bị bị mất | Người khác có vật lý thiết bị | Phải xét bước UV/PIN và trạng thái khóa | Thu hồi credential, kiểm tra hoạt động bất thường |
| Tài khoản sync passkey bị chiếm | Có nguy cơ thêm/khôi phục bản credential | Số thiết bị có thể khác dự kiến | Bảo vệ account sync, revoke, kiểm tra binding và policy |
| Người dùng bị lừa nhập OTP trên trang giả | Mã hợp lệ được chuyển tiếp | OTP chứng minh mã đúng, không chứng minh đúng origin | Ưu tiên phương thức kháng phishing, giám sát phiên |
| Helpdesk cho reset MFA quá dễ | Kẻ tấn công đăng ký thiết bị mới | Không cần vượt qua authenticator ban đầu | Siết recovery, audit và thông báo |

Ma trận dùng để thiết kế kiểm soát, không phải hướng dẫn chiếm quyền hoặc thử tấn công trên tài khoản không được cấp phép.

## 18. Ba tình huống thực tế để phân tích

### 18.1. Một QR TOTP, hai bộ sinh mã

Một nhân viên đăng ký TOTP cho tài khoản công việc. Trong lúc thiết lập, họ vô tình lưu ảnh QR vào một thư mục ảnh đồng bộ cho nhiều người. Sau đó, hệ thống nhận một mã đúng. Verifier **không thể chỉ dựa vào mã đó** để biết mã được tạo từ điện thoại nhân viên hay một thiết bị khác đã đọc ảnh QR.

**Bài học:** cần bảo vệ QR/seed từ lúc phát hành; nếu nghi ảnh bị truy cập ngoài ý muốn, **thu hồi seed cũ và đăng ký lại**. Việc người dùng đổi mật khẩu không xóa được những bản sao seed đã tồn tại.

### 18.2. Cùng một thiết bị, nhưng dùng khóa riêng có UV

Một người dùng xác thực bằng passkey trong điện thoại. Authenticator giữ private key và yêu cầu PIN hoặc sinh trắc cục bộ để tạo assertion. Dịch vụ kiểm tra chữ ký, challenge, RP/origin và yêu cầu UV theo chính sách.

Trong kiến trúc phù hợp, đây có thể là một **bộ xác thực mật mã đa yếu tố** dù chỉ có một thiết bị vật lý và một luồng tương tác. Tuy nhiên, bên đánh giá vẫn cần xác định credential có thể được đồng bộ không, khóa được bảo vệ thế nào và recovery có cho phép người lạ cấp lại credential dễ dàng không.

**Bài học:** số thiết bị không quyết định trực tiếp số yếu tố; bằng chứng giao thức và chính sách mới là cơ sở.

### 18.3. MFA mạnh ở login, yếu ở khôi phục

Một tổ chức yêu cầu khóa bảo mật khi đăng nhập quản trị, nhưng cho phép nhân viên hỗ trợ xóa khóa bằng một email yêu cầu không có bước xác minh độc lập. Kẻ tấn công không cần sử dụng khóa ban đầu nếu có thể kích hoạt đường thay thiết bị yếu.

**Bài học:** kiểm soát sở hữu phải bao gồm **đăng ký, thu hồi và khôi phục**, không chỉ một lần ký challenge thành công.

## 19. Checklist thiết kế và kiểm thử an toàn

### 19.1. Dành cho người thiết kế hệ thống

- [ ] Ghi rõ **bằng chứng verifier kiểm tra** và loại authenticator, thay vì chỉ ghi “OTP” hay “phone”.
- [ ] Xác định seed/khóa có thể sao chép, backup, đồng bộ hoặc xuất ở những đâu.
- [ ] Cấp seed/khóa riêng cho từng đăng ký phù hợp; bảo vệ enrollment QR/URI.
- [ ] Kiểm tra challenge/freshness, chống replay, rate limit và ràng buộc ngữ cảnh thích hợp.
- [ ] Nếu dùng WebAuthn, kiểm tra challenge, chữ ký, RP ID/origin và cờ UP/UV theo yêu cầu.
- [ ] Bảo vệ secret phía verifier; hạn chế quyền truy cập hàng loạt và ghi audit.
- [ ] Kiểm soát thêm/xóa authenticator, thay số, chuyển máy và recovery.
- [ ] Có phương thức dự phòng an toàn và khả năng thu hồi khi mất thiết bị.
- [ ] Không để fallback yếu âm thầm hạ mức bảo đảm của tài khoản nhạy cảm.
- [ ] Có giám sát, cảnh báo và quy trình ứng cứu khi nghi secret bị lộ.

### 19.2. Các phép kiểm thử được phép trong lab

| ID | Phép thử | Kết quả cần xác nhận |
| --- | --- | --- |
| **T1** | Cùng một seed TOTP cấu hình trên hai bộ giả lập trong lab | Cùng thời điểm có thể sinh mã tương ứng; không kết luận thiết bị duy nhất |
| **T2** | Dùng lại OTP đã chấp nhận | Verifier xử lý theo chính sách chống replay và rate limit |
| **T3** | Thử mã sai quá số lần cho phép trên tài khoản test | Có rate limit/chống đoán phù hợp |
| **T4** | Đổi thiết bị theo quy trình đã phê duyệt | Yêu cầu xác thực bổ sung, ghi audit và thông báo |
| **T5** | Thu hồi authenticator test | Credential/seed cũ không còn được chấp nhận |
| **T6** | WebAuthn assertion có challenge hoặc origin không hợp lệ trong môi trường test | Verifier từ chối |
| **T7** | Chính sách yêu cầu UV nhưng assertion không đáp ứng UV | Verifier từ chối |
| **T8** | Dùng đường recovery đã định nghĩa trong lab | Không thể bỏ qua kiểm soát tương đương mức rủi ro |

Các phép thử phải dùng **tài khoản, thiết bị và hệ thống lab có quyền sử dụng**, không tìm cách đọc secret hoặc chiếm tài khoản của người khác. Với WebAuthn, nên dùng bộ kiểm thử giao thức và thư viện xác minh đáng tin cậy, tránh tự viết lại thuật toán mật mã để “thử nhanh”.

## 20. Bài tập vận dụng

**Bài 1 – Đánh giá tuyên bố sở hữu.** Một nhà cung cấp viết: “Người nhập đúng TOTP chứng minh đang cầm chiếc điện thoại được đăng ký.” Hãy viết lại phát biểu cho chính xác và nêu hai điều kiện có thể khiến nó sai.

**Gợi ý:** mã đúng chỉ chứng minh có khả năng tạo/nhận mã; seed có thể đã bị sao chép hoặc người dùng bị lừa chuyển tiếp mã.

**Bài 2 – Thiết kế threat model.** Xét một tài khoản dùng mật khẩu và TOTP, trong đó cả mật khẩu và seed được đồng bộ trong một kho bí mật. Vẽ sơ đồ tài nguyên, đường chiếm chung và tối thiểu ba biện pháp giảm rủi ro.

**Bài 3 – So sánh giao thức.** Điền bảng:

| Tiêu chí | TOTP | HMAC challenge–response | WebAuthn |
| --- | --- | --- | --- |
| Verifier cần giữ loại dữ liệu nào? | ? | ? | ? |
| Phản hồi có gắn challenge mới? | ? | ? | ? |
| Rủi ro khi secret bị sao chép | ? | ? | ? |
| Có ràng buộc đúng RP/origin theo mặc định? | ? | ? | ? |

**Bài 4 – Đọc tín hiệu UP/UV.** Một khóa bảo mật chỉ cần chạm, còn một passkey trên thiết bị yêu cầu UV. Hãy giải thích vì sao không thể suy số yếu tố chỉ từ số lần chạm hoặc số màn hình, và verifier cần kiểm tra gì.

**Bài 5 – Xem xét quy trình khôi phục.** Tài khoản đặc quyền dùng khóa phần cứng nhưng có thể thêm khóa mới bằng email xác nhận. Hãy đề xuất các bước xác minh lại, phê duyệt, thông báo và thu hồi nhằm tránh hạ mức bảo đảm.

## 21. Câu hỏi tự kiểm tra

**Hỏi:** Nhập đúng mã TOTP có chứng minh người dùng đang cầm chiếc điện thoại ban đầu không?

**Đáp:** Không chắc. Nó chứng minh khả năng cung cấp mã hợp lệ; nếu seed được sao chép hoặc mã bị chuyển tiếp, thiết bị ban đầu không cần hiện diện.

**Hỏi:** Vì sao việc dùng HMAC với challenge mới vẫn không chứng minh một thiết bị duy nhất?

**Đáp:** Vì challenge mới chống sử dụng lại phản hồi cũ, nhưng bản sao của cùng khóa \(K\) vẫn có thể tạo phản hồi đúng cho challenge mới.

**Hỏi:** Chữ ký bất đối xứng có ưu điểm gì so với verifier giữ seed OTP?

**Đáp:** Verifier có thể kiểm tra chữ ký bằng **public key**, không cần giữ private key. Lộ kho public keys không trực tiếp cung cấp khóa ký tương ứng, dù vẫn cần bảo vệ binding tài khoản và server.

**Hỏi:** Passkey được đồng bộ có mặc nhiên không phải MFA hoặc không kháng phishing không?

**Đáp:** Không. Cần đánh giá giao thức, UV, cách bảo vệ/đồng bộ khóa và recovery. Đồng bộ ảnh hưởng threat model và mức bảo đảm, không tự xóa khả năng ràng buộc origin của WebAuthn.

**Hỏi:** User Presence và User Verification có giống nhau không?

**Đáp:** Không. UP phản ánh tương tác/hiện diện; UV phản ánh việc authenticator xác minh người dùng cục bộ. Bên xác minh phải kiểm tra tín hiệu tương ứng với chính sách.

**Hỏi:** Tại sao cùng lưu mật khẩu và seed TOTP trong một kho có thể làm suy yếu tính độc lập?

**Đáp:** Một lần xâm nhập kho có thể cung cấp cả bí mật kiến thức lẫn bí mật dùng để tạo mã sở hữu. Hai nhóm yếu tố khác loại vẫn có thể cùng bị phá qua một đường tấn công.

**Hỏi:** Đổi mật khẩu có xử lý được seed TOTP đã bị lộ không?

**Đáp:** Không. Phải **thu hồi seed/đăng ký cũ** và tạo seed mới qua quy trình binding an toàn; đồng thời điều tra nguồn rò rỉ.

**Hỏi:** Vì sao cần kiểm tra quy trình khôi phục trước khi tuyên bố MFA mạnh?

**Đáp:** Nếu kẻ tấn công có thể đăng ký một authenticator mới bằng đường khôi phục yếu, họ không cần chiếm authenticator ban đầu. Mức bảo đảm của tài khoản phụ thuộc cả vòng đời xác thực.

## 22. Tổng kết

Để đánh giá **chứng minh sở hữu thiết bị**, đừng bắt đầu bằng câu hỏi “Người dùng có mấy điện thoại?”. Hãy xác định:

1. **Bằng chứng nào?** Mã OTP, MAC, chữ ký, thông báo được xác nhận hay quyền nhận SMS?
2. **Nó chứng minh điều gì?** Kiểm soát một seed/khóa, có khả năng nhận mã, hay sử dụng một authenticator đã đăng ký?
3. **Có thể sao chép không?** Seed, private key hoặc quyền đồng bộ/khôi phục có thể xuất hiện ở những nơi nào?
4. **Được ràng buộc và bảo vệ thế nào?** Challenge mới, RP/origin, UV, hạn chế thử sai, chống replay và lưu khóa?
5. **Có đường đi vòng không?** Enrollment, thay thiết bị, recovery, fallback và session có hạ mức bảo đảm không?

**Ghi nhớ:** **Một mã đúng chứng minh năng lực tạo hoặc nhận bằng chứng hợp lệ, không tự chứng minh một thiết bị vật lý duy nhất.** Bí mật TOTP/HOTP dùng chung có thể bị sao chép; chữ ký bất đối xứng giảm nhu cầu lưu private key ở verifier nhưng vẫn phụ thuộc bảo vệ khóa và quy trình binding. MFA đáng tin cậy đòi hỏi đồng thời **yếu tố phù hợp, tính độc lập trước các đường chiếm quyền chung, giao thức xác minh đúng và vòng đời authenticator an toàn**.
