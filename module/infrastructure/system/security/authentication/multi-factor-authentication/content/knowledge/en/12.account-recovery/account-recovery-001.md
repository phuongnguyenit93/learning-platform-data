# Mã khôi phục dùng một lần: tạo, lưu trữ và xác minh an toàn

Bạn làm mất điện thoại có ứng dụng xác thực và không thể nhận mã MFA. Nếu dịch vụ chỉ cho đặt lại MFA qua một email dễ bị chiếm, kẻ tấn công có thể đi vòng qua cơ chế đăng nhập mạnh. Ngược lại, nếu hoàn toàn không có phương án dự phòng, người dùng hợp pháp có thể mất quyền truy cập vĩnh viễn. **Mã khôi phục dùng một lần** (*single-use recovery code*, đôi khi gọi là *backup code*) giúp giải quyết tình huống này: người dùng cất trước một số bí mật ngẫu nhiên và có thể trình **một mã chưa dùng** theo chính sách khi mất authenticator thông thường.

Mã khôi phục không phải “mật khẩu phụ dùng mãi mãi”. Đây là **thông tin xác thực nhạy cảm được cấp trước sự cố**, phải đủ khó đoán, lưu giữ an toàn, kiểm tra một lần, có thể thu hồi và không được biến thành đường đăng nhập yếu hơn mà kẻ tấn công dễ khai thác. Đặc biệt, **mã hợp lệ không tự chứng minh người nhập là chủ danh tính ngoài đời thực, cũng không tự xác nhận tài khoản đã đáp ứng mọi mức bảo đảm MFA**.

Bài thuộc chương **Khôi phục quyền truy cập** của module xác thực đa yếu tố, dành cho việc hiểu MFA và các yếu tố liên quan. Đây là kiến thức an toàn thông tin tổng quát, **không gắn với ngôn ngữ lập trình, hệ điều hành hay nhà cung cấp sản phẩm**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **recovery code**, mã OTP đăng nhập, mã gửi SMS/email và authenticator dự phòng đã đăng ký.
2. Giải thích cách sinh mã bằng **bộ sinh số ngẫu nhiên an toàn mật mã (CSPRNG)**, đánh giá entropy và chọn định dạng dễ lưu nhưng khó đoán.
3. Thiết kế quy trình **cấp phát, hiển thị, xác nhận lưu trữ, thay mới và thu hồi** mà không lộ mã trong log hay kênh hỗ trợ.
4. Mô tả cách verifier lưu **biểu diễn kiểm chứng bảo vệ bí mật**, giới hạn thử và **tiêu thụ mã một cách nguyên tử** để chống dùng lại khi có request đồng thời.
5. Phân tích rủi ro **mất danh sách mã, rò rỉ bản chụp, chiếm kho đồng bộ, phishing, chiếm phiên và lạm dụng recovery**.
6. Xác định quyền mà một mã khôi phục được cấp: đăng nhập hạn chế, thay authenticator hoặc khôi phục có kiểm soát.
7. Lập checklist và ma trận kiểm thử các trường hợp hợp lệ, mã sai, mã đã dùng, tấn công phân tán, thu hồi và thay đổi yếu tố.

## 2. Mã khôi phục là gì và không phải là gì?

**Mã khôi phục dùng một lần** là một bí mật do hệ thống cấp hoặc thiết lập theo cơ chế được chấp thuận, người dùng giữ ngoài luồng xác thực thường ngày. Khi xảy ra tình huống khôi phục, verifier kiểm tra mã với tài khoản và chính sách tương ứng. Sau khi dùng thành công, **chính mã đó không được chấp nhận lại**.

| Cơ chế | Được tạo/dùng như thế nào? | Phân biệt quan trọng |
| --- | --- | --- |
| **Recovery code một lần** | Cấp trước, lưu dự phòng; chỉ dùng một lần cho luồng khôi phục đã quy định | Không tự sinh mã mới theo chu kỳ; mã đã dùng phải bị vô hiệu |
| **TOTP** | Authenticator dùng seed và thời gian để sinh các mã ngắn liên tiếp | Mất seed/authenticator có thể khiến cần recovery; TOTP không phải recovery code |
| **HOTP** | Authenticator dùng seed và bộ đếm | Có cơ chế đồng bộ bộ đếm khác mã dự phòng tĩnh |
| **SMS/email OTP** | Dịch vụ phát mã mới rồi gửi qua kênh nhận | Phụ thuộc kênh; không phải bộ mã đã phát trước để cất giữ |
| **Passkey/khóa FIDO2 dự phòng** | Một authenticator/credential đã được đăng ký riêng | Có thể là phương thức dự phòng mạnh, nhưng không phải “mã giấy” |
| **Mật khẩu dự phòng dùng nhiều lần** | Một bí mật có thể tái sử dụng | Không có tính *single-use*; rủi ro khác và không nên gọi nhầm |

**Recovery code không mặc nhiên là một yếu tố MFA độc lập.** Nó là bí mật có thể được người dùng lưu, chép, chia sẻ hoặc bị đánh cắp. Khi dùng để **thay thế yếu tố thứ hai**, mức bảo đảm của luồng khôi phục cần được đánh giá theo đúng chính sách. Đặc biệt, nếu mã được lưu chung với mật khẩu bị lộ, một lần chiếm kho dữ liệu có thể cung cấp cả hai bí mật.

### 2.1. Hai mục đích thường gặp phải quy định rõ

- **Đăng nhập dự phòng:** người dùng trình mật khẩu (hoặc bằng chứng khác) và một recovery code thay cho authenticator không còn sử dụng được; hệ thống quyết định quyền phiên sau đó theo chính sách.
- **Cấp lại authenticator:** người dùng sử dụng recovery code trong một quy trình xác minh đủ mạnh để thu hồi yếu tố cũ, đăng ký yếu tố mới và khôi phục quyền truy cập.

Một mã **không nên tự cấp mọi đặc quyền**: nếu được thiết kế chỉ để bắt đầu phục hồi, nó không được tự cho phép chuyển tiền, xóa audit hoặc cấp vai trò quản trị mà không có kiểm soát bổ sung.

## 3. Mô hình đe dọa: kẻ tấn công muốn đạt điều gì?

Để thiết kế đúng, cần xác định tài sản và các đường bị lạm dụng.

~~~text
Mục tiêu: truy cập trái phép qua đường khôi phục
|
+-- A. Lấy được mã có thật
|    +-- Ảnh chụp danh sách mã, bản in, tệp lưu không bảo vệ
|    +-- Chiếm kho mật khẩu/đồng bộ/bản sao lưu
|    +-- Phishing hoặc giả danh hỗ trợ viên để xin mã
|
+-- B. Đoán mã trực tuyến
|    +-- Mã quá ngắn hoặc sinh không đủ ngẫu nhiên
|    +-- Không giới hạn số lần thử; đổi IP/request để thử tiếp
|
+-- C. Dùng một mã nhiều lần
|    +-- Không cập nhật trạng thái đã dùng
|    +-- Hai request cùng lúc đều được chấp nhận
|    +-- Phát lại mã ở phiên/tài khoản khác
|
+-- D. Lạm dụng quy trình cấp/đổi mã
|    +-- Chiếm session để xem/tạo danh sách mã mới
|    +-- Đổi MFA qua recovery mà không kiểm tra quyền
|    +-- Helpdesk đặt lại MFA từ thông tin dễ biết
|
+-- E. Lạm dụng quyền sau khi khôi phục
     +-- Giữ phiên đã cấp trước khi mã bị thu hồi
     +-- Thêm authenticator của kẻ tấn công và duy trì truy cập
~~~

**Bảo vệ chỉ lúc kiểm tra chuỗi mã là chưa đủ**. Phải bảo vệ cả vòng đời cấp mã, nơi người dùng cất mã, trạng thái tại verifier, quyền khôi phục và phiên sau khi hoàn tất.

### 3.1. Ranh giới tin cậy cần vẽ

1. **Người dùng và nơi lưu mã:** tờ giấy, két an toàn, kho mật khẩu hoặc thiết bị cá nhân.
2. **Kênh cấp phát/hiển thị:** trang quản lý tài khoản đã xác thực, đường truyền bảo vệ, trình duyệt/ứng dụng.
3. **Verifier:** nơi lưu thông tin để kiểm tra mã, bộ đếm thử, trạng thái đã dùng/thu hồi.
4. **Dịch vụ quản lý tài khoản:** nơi thu hồi authenticator, đăng ký mới, cấp phiên hoặc đặt lại thông tin khôi phục.
5. **Đường hỗ trợ:** helpdesk, cơ chế recovery thay thế khi người dùng mất cả mã lẫn authenticator.

## 4. Vòng đời chuẩn của một bộ mã

~~~text
   Người dùng xác thực đủ mạnh để quản lý recovery
                         |
                         v
              Tạo danh sách mã ngẫu nhiên
                         |
                         v
        Lưu biểu diễn kiểm chứng ở verifier
                         |
                         v
       Hiển thị an toàn cho người dùng MỘT LẦN
                         |
                         v
                   Đang hoạt động
                  /       |       \
                 /        |        \
                v         v         v
          Dùng một mã  Thu hồi bộ   Thay bộ mã mới
                |         |         |
                v         v         v
           Mã consumed  Revoked   Bộ cũ revoked
                |
                v
      Luồng khôi phục/đổi yếu tố được kiểm soát
~~~

Mỗi mã thuộc một trong các trạng thái phù hợp như **active**, **consumed**, **revoked**; có thể thêm **expired** nếu chính sách có hạn dùng. Không để mã đã tiêu thụ quay lại active chỉ vì người dùng đăng nhập thành công hoặc hệ thống khởi động lại.

Một bộ mã có thể gồm **nhiều mã dùng một lần** để phục vụ các lần sự cố khác nhau. “Một lần” áp dụng **cho từng mã**, không nhất thiết toàn bộ bộ mã chỉ được dùng đúng một lần. Tuy nhiên, hệ thống có thể quy định **thay cả bộ sau một lần recovery có rủi ro cao**; chính sách này phải rõ ràng.

## 5. Tạo mã: ngẫu nhiên đủ mạnh, không dự đoán được

Mã phải được sinh bằng **CSPRNG** có khả năng tạo bí mật độc lập và khó dự đoán. Không dùng:

- Bộ đếm tăng dần, ngày tháng, số điện thoại hoặc ID tài khoản.
- Hàm random không dành cho mục đích mật mã.
- Giá trị có thể suy ra từ thời gian phát hành, địa chỉ email hoặc mã trước đó.
- Một seed yếu dùng để cấp cùng chuỗi mã cho nhiều người dùng.

### 5.1. Hiểu entropy thay vì chỉ đếm ký tự

Nếu bí mật chọn **đều** trong tập \(N\) giá trị:

\[
H=\log_2(N)\ \text{bit}
\]

Với bảng ký tự gồm \(A\) ký tự độc lập, mỗi mã có \(L\) ký tự được chọn đều:

\[
H=L\log_2(A)
\]

| Dạng mã ngẫu nhiên lý tưởng | Entropy xấp xỉ | Ghi chú |
| --- | ---: | --- |
| 6 chữ số thập phân | 20 bit | Phù hợp hơn với OTP ngắn có kiểm soát thử nghiêm ngặt, không nên mặc định đủ cho recovery dài hạn |
| 12 chữ số thập phân | 40 bit | Cần đánh giá đặc biệt nghiêm túc giới hạn thử và rò rỉ verifier |
| 20 ký tự từ bảng 32 ký tự | 100 bit | Có thể nhóm để người dùng đọc/chép dễ hơn |
| 26 ký tự từ bảng 32 ký tự | 130 bit | Ví dụ một định dạng bí mật dài, mạnh về không gian đoán |
| 32 ký tự hex ngẫu nhiên | 128 bit | Khá dài khi nhập tay nhưng dễ biểu diễn |

Những con số trên chỉ đúng nếu **mọi ký tự được chọn độc lập, đồng xác suất** hoặc mã được mã hóa không mất entropy từ số bit ngẫu nhiên thực sự. **Thêm dấu gạch nối, tiền tố có thể đoán hoặc checksum công khai không làm tăng entropy**.

**Ví dụ thiết kế:** sinh 128 bit ngẫu nhiên bằng CSPRNG, biểu diễn bằng 32 ký tự hex hoặc bằng một cách mã hóa khác giữ nguyên entropy. Đây là **ví dụ để học**, không phải một ngưỡng pháp lý/tiêu chuẩn bắt buộc cho mọi dịch vụ. Mức entropy cần đi cùng thời gian lưu, đối tượng rủi ro, nguy cơ lộ dữ liệu kiểm chứng và ngân sách thử.

### 5.2. Mỗi mã, mỗi tài khoản và mỗi lần cấp phải tách biệt

- Tạo **mã độc lập** cho từng vị trí trong bộ; tránh trùng lặp trong bộ và trên những phạm vi cần bảo vệ.
- Ràng buộc mã với **đúng account/tenant và purpose** tại verifier.
- Khi phát hành lại, sinh **bộ mới hoàn toàn**; không tính mã mới bằng cách sửa ký tự cuối của mã cũ.
- Không xuất hiện seed hoặc bí mật sinh mã trong log/analytics.

## 6. Định dạng dễ dùng nhưng không tiết lộ bí mật

Mã có thể được nhóm thành các khối ngắn để giảm lỗi chép tay. Ví dụ **chỉ minh họa, không phải mã thực**:

~~~text
Mã khôi phục 1: R7QX-M4PN-K8TC-5V2H-9JFD-W6AY
Mã khôi phục 2: U3BN-8QWV-F6TR-X2CH-7KMP-L5DA
~~~

**Không suy mức entropy của chuỗi ví dụ** nếu chưa biết bảng ký tự, quy tắc sinh và độ dài ngẫu nhiên thực. Các mã trong tài liệu không có giá trị xác thực.

Các nguyên tắc trình bày:

1. Chọn bảng ký tự ít gây nhầm như **O/0, I/1** khi phù hợp với khả năng tiếp cận.
2. Cho phép **sao chép an toàn, in hoặc lưu** theo hướng dẫn; hỗ trợ trình đọc màn hình khi cần.
3. Quy định rõ việc chuẩn hóa **chữ hoa/thường, khoảng trắng, dấu phân nhóm** trước khi kiểm tra; không áp dụng chuẩn hóa làm biến đổi bí mật ngoài ý muốn.
4. Có thể dùng **nhãn số thứ tự** để người dùng đánh dấu “mã số 3 đã dùng”; nhãn là metadata, không phải bí mật và không được dùng làm phần duy nhất để kiểm tra.
5. Nếu dùng checksum công khai để phát hiện lỗi nhập, phải bảo đảm **không đếm checksum như entropy bảo mật** và vẫn xác minh toàn bộ mã theo chính sách.

Không cần bắt người dùng nhập một mã dài nhiều lần chỉ để chứng minh đã lưu; có thể xác minh đã lưu theo cách phù hợp mà không khiến họ **đưa bí mật cho nhân viên hỗ trợ**.

## 7. Cấp phát mã: xác thực lại trước khi tạo hoặc thay bộ

Khả năng xem hoặc tạo mã khôi phục mới có thể **tương đương cấp quyền đăng nhập trong tương lai**. Vì vậy trang quản lý recovery là một thao tác nhạy cảm.

Luồng tham khảo:

1. Người dùng vào **trang bảo mật chính thức** qua phiên được bảo vệ.
2. Dịch vụ xác định **đúng tài khoản, tenant và quyền quản lý**.
3. Nếu chính sách yêu cầu, thực hiện **recent authentication/step-up** bằng authenticator hiện có đủ mạnh.
4. Verifier phát sinh bộ mã mới và **biểu diễn kiểm chứng**, gắn với đúng tài khoản.
5. Hiển thị bộ mã cho người dùng qua kết nối được bảo vệ, với cảnh báo về việc **chỉ hiển thị một lần**.
6. Người dùng lưu ở nơi an toàn; hệ thống cung cấp cách xác nhận đã tiếp nhận hướng dẫn mà không thu thập bản mã qua kênh hỗ trợ.
7. Khi hệ thống ghi bộ mã active, lưu **audit** và thông báo tới kênh bảo mật đã biết.

**Không cho một session cũ bị chiếm tự xem lại tất cả mã đang active ở dạng rõ.** Nếu thiết kế lưu biểu diễn kiểm chứng một chiều, hệ thống cũng **không thể và không nên “hiển thị lại mã cũ”**. Khi người dùng không còn bản mã, giải pháp thường là **thu hồi và cấp bộ mới sau xác minh thích hợp**.

### 7.1. Phân biệt “tạo mới” và “quay lại xem mã”

| Người dùng yêu cầu | Hành vi an toàn |
| --- | --- |
| “Cho xem lại mã đã cấp” | Không trả lại bí mật cũ nếu hệ thống chỉ lưu biểu diễn kiểm chứng; hướng dẫn tạo bộ mới |
| “Tạo bộ mới thay bộ cũ” | Reauth/step-up, xác nhận tác động và thay bộ theo policy |
| “Mất bản in” | Xác định có còn bản sao an toàn không; nếu không, thu hồi và cấp lại |
| “Nghi mã đã bị lộ” | Thu hồi khẩn cấp, điều tra phiên và recovery; không tiếp tục dùng mã nghi lộ |

## 8. Hiển thị, chuyển giao và lưu trữ: trách nhiệm hai phía

### 8.1. Ở phía dịch vụ

- Hiển thị mã qua **giao diện đã xác thực với kết nối được bảo vệ**, hạn chế nội dung bị lưu ở cache hoặc trang lịch sử.
- Tránh truyền mã qua **URL/query string**, email thường, thông báo push, log, công cụ phân tích hoặc lỗi crash.
- Không cho mã xuất hiện trong ticket/chat hỗ trợ hay màn hình của nhân viên không có nhu cầu.
- Có chính sách bảo vệ trang hiển thị đối với **XSS, truy cập từ session bị chiếm** và việc tự động thu thập nội dung.
- Chỉ lưu **bằng chứng đã cấp, trạng thái và biểu diễn kiểm chứng** cần thiết; không giữ bản rõ để tiện “gửi lại”.

**Một lần hiển thị** là nguyên tắc giảm nguy cơ, nhưng cần thiết kế trạng thái lỗi hợp lý: nếu trang mất kết nối trước khi người dùng nhận được mã, hệ thống có thể hủy yêu cầu và phát hành lại sau xác minh, thay vì để một bộ active mà người dùng không hề giữ.

### 8.2. Ở phía người dùng

Các cách bảo quản có thể phù hợp tùy rủi ro:

| Nơi lưu | Ưu điểm | Rủi ro cần cân nhắc |
| --- | --- | --- |
| **Bản in trong nơi cất giữ có kiểm soát** | Hoạt động khi mất Internet/điện thoại | Mất, người khác nhìn thấy, sao chép |
| **Trình quản lý mật khẩu được bảo vệ** | Tìm lại thuận tiện, có thể sao lưu an toàn | Phụ thuộc kho và tài khoản đồng bộ; nguy cơ lộ cùng mật khẩu |
| **Kho bí mật được quản lý của tổ chức** | Phân quyền, kiểm toán và quy trình bàn giao | Phải kiểm soát người được xem mã và phương án break-glass |
| **Tệp mã hóa riêng, được quản lý tốt** | Có thể dùng offline | Quản lý khóa giải mã, bản sao lưu và thiết bị chứa tệp |

Tránh lưu ở **ghi chú công khai, ảnh không bảo vệ, chat nhóm, email chuyển tiếp, ổ chia sẻ có quyền rộng**. Không dán bộ mã lên chính thiết bị có nguy cơ bị mất cùng với authenticator nếu mục tiêu là dự phòng cho sự cố mất thiết bị đó.

**Mục tiêu không phải luôn tách thiết bị bằng mọi giá**: một kho mật khẩu được bảo vệ tốt có thể là lựa chọn hợp lý cho nhiều người dùng. Nhưng nếu cả mật khẩu chính và recovery codes cùng có thể lộ chỉ sau một lần chiếm kho, **tính độc lập thực tế của phương án dự phòng sẽ giảm**.

## 9. Lưu ở verifier: không cần giữ bản mã rõ

Verifier cần kiểm tra **một mã được trình có nằm trong danh sách mã còn hiệu lực của đúng tài khoản không**, chứ không cần đọc lại mã dưới dạng văn bản.

Thiết kế lưu trữ có thể dùng:

- **Mã ngẫu nhiên entropy cao** và một **bản băm bảo mật** tương ứng, lưu kèm metadata account/bộ mã/trạng thái.
- Hoặc **HMAC/digest có khóa phía máy chủ** với khóa được bảo vệ riêng, khi phù hợp kiến trúc và mô hình rủi ro.
- Metadata: **account ID, tenant, batch ID, code reference, trạng thái, thời điểm phát hành/tiêu thụ/thu hồi**, version chính sách.

**Không nên lưu recovery code ở dạng rõ trong database để thuận tiện hỗ trợ.** Tuy nhiên, có một lưu ý quan trọng: mã chỉ có vài chữ số có thể bị thử **ngoại tuyến** rất nhanh nếu bản băm bị lộ. **Lưu hash không bù được entropy yếu**. Với mã đủ ngẫu nhiên và dài, digest/HMAC được bảo vệ cùng kiểm soát truy cập là những lựa chọn thiết kế hợp lý; phương án cụ thể phải được đánh giá theo threat model.

### 9.1. Ví dụ cấu trúc bản ghi — không phải schema chuẩn

~~~yaml
recovery_code_record:
  account_id: "<account-id>"
  tenant_id: "<tenant-id>"
  batch_id: "batch-example-08"
  code_ref: "code-example-03"
  verifier_digest: "<protected-digest-not-plaintext>"
  state: "active"
  issued_at: "<server-time>"
  consumed_at: null
  policy_version: "recovery-policy-example"
~~~

Không ghi mã người dùng nhập hay digest bảo mật nhạy cảm vào log công khai. **Nếu lựa chọn digest có khóa**, khóa phải có vòng đời, kiểm soát truy cập, rotation và phương án vận hành khi mất khóa.

## 10. Xác minh mã an toàn: đúng tài khoản, đúng mục đích, một lần duy nhất

Một verifier đúng cần kiểm tra:

1. Người dùng đang ở **luồng khôi phục được phép**, không phải một API không liên quan.
2. **Tài khoản/tenant** đích được xác định an toàn; mã của A không mở tài khoản B.
3. Bộ mã và mã cụ thể **còn active**, không bị revoke, hết hạn hoặc tiêu thụ trước đó.
4. Mã khớp **biểu diễn kiểm chứng** bằng cách so sánh phù hợp, không dùng logic có thể rò bí mật qua thời gian ở nơi có rủi ro.
5. **Ngân sách thử** theo account/recovery flow/nguồn chưa cạn.
6. Yêu cầu hiện tại có **nonce/request ID, hạn dùng và mục đích** phù hợp, khi policy dùng các thuộc tính này.
7. Khi chấp nhận, hệ thống **đánh dấu mã đã dùng một cách nguyên tử** trước hoặc cùng giao dịch cấp kết quả recovery; không cho hai request tiêu thụ mã cùng lúc.

~~~text
Người dùng nhập mã C để khôi phục tài khoản U
                    |
                    v
   Kiểm tra trạng thái account + quyền recovery
                    |
                    v
   Kiểm tra ngân sách thử theo nhiều chiều
                    |
                    v
   Đối chiếu C với danh sách mã active của U
              /                  \
            Sai                  Đúng
             |                     |
             v                     v
      Ghi lỗi, throttle      Atomic consume C
             |                     |
             v                     v
      Phản hồi an toàn     Cấp quyền recovery đúng policy
                                   |
                                   v
                         Audit + thông báo + kiểm tra phiên
~~~

**Không chỉ xóa dòng mã sau khi đã cấp phiên** nếu có khả năng một request khác đồng thời cũng xác minh mã đó. Phải bảo đảm **chỉ một request có thể chuyển mã từ active sang consumed và nhận quyền tương ứng**.

## 11. Chống phát lại và race condition

Lỗi điển hình:

~~~text
Request A                         Request B
    |                                 |
    v                                 v
Đọc code C = active              Đọc code C = active
    |                                 |
    v                                 v
Cho phép recovery               Cho phép recovery
    |                                 |
    +---------------+-----------------+
                    |
                    v
       Cùng một mã được chấp nhận hai lần
~~~

Thiết kế tốt hơn là **một thao tác kiểm tra–chuyển trạng thái có tính nguyên tử** theo bản ghi mã và account/request, ví dụ về mặt nguyên lý:

~~~text
BEGIN ATOMIC OPERATION
    if code_record.account != requested_account:
        REJECT
    if code_record.state != ACTIVE:
        REJECT
    if request/policy is no longer valid:
        REJECT
    mark code_record.state = CONSUMED
    record recovery authorization / transaction outcome
COMMIT
~~~

**Đây là giả mã, không phải cú pháp giao dịch có thể chạy trực tiếp.** Hệ thống thực cần xử lý **idempotency, rollback, mất kết nối, retry và nhiều máy chủ** để không vừa “đã tiêu thụ mã” vừa cấp quyền trùng lặp, hoặc ngược lại cấp quyền mà trạng thái mã vẫn active.

### 11.1. Kết quả lỗi mạng sau khi mã đã dùng

Nếu server đã tiêu thụ mã nhưng phản hồi thành công bị mất, người dùng có thể thấy “Lỗi mạng” rồi thử nhập lại và bị từ chối. Đây có thể là hành vi bảo mật đúng về mặt một lần, nhưng UX cần:

- Giải thích không thử mã cũ vô hạn.
- Có cơ chế truy vấn **trạng thái recovery đã xác thực** hoặc tiếp tục từ giao dịch đã được ghi nhận, nếu thiết kế hỗ trợ.
- Không cấp quyền lần thứ hai chỉ vì client gửi lại cùng yêu cầu.
- Cung cấp mã khác hoặc đường hỗ trợ phù hợp khi người dùng chưa hoàn tất khôi phục.

## 12. Giới hạn thử: mã dài vẫn cần chống lạm dụng

Entropy cao giúp chống đoán bí mật nhưng không thay **rate limiting**. Một số kiểm soát:

| Chiều giới hạn | Mục đích | Lưu ý |
| --- | --- | --- |
| **Tài khoản/tenant** | Chặn nhiều lần thử tập trung vào một nạn nhân | Tránh khóa vĩnh viễn dễ bị dùng gây DoS |
| **Luồng recovery/request** | Giới hạn thử cho một yêu cầu cụ thể | Không reset toàn bộ ngân sách khi tạo request mới |
| **Nguồn/thiết bị/địa chỉ mạng** | Chống abuse và tải lớn | Không đồng nhất IP với danh tính; NAT có thể dùng chung |
| **Phương thức recovery** | Phát hiện thử nhiều mã dự phòng hay nhiều đường fallback | Tránh kẻ gian chuyển kênh để nhận lượt mới |
| **Tạo/đổi bộ mã** | Chặn phát hành/rotation liên tục | Reauth, giới hạn yêu cầu và audit |

Ví dụ **chỉ để diễn tập**, không phải ngưỡng mặc định: tối đa **5 lần nhập sai trên một yêu cầu recovery**, có thêm ngân sách thất bại theo tài khoản trong một cửa sổ thời gian, sau đó áp dụng cooldown hoặc xác minh bổ sung. Hạn mức thực tế phụ thuộc entropy, đối tượng rủi ro và khả năng hỗ trợ người dùng.

**Không tiết lộ qua API** “mã thứ 4 đúng nhưng đã dùng” cho người chưa xác thực; các phản hồi chi tiết có thể giúp suy đoán bộ mã và trạng thái tài khoản.

### 12.1. Đừng biến rate limit thành công cụ khóa nạn nhân

Kẻ gian có thể cố nhập sai mã để chặn người dùng thật. Vì vậy:

- Ưu tiên **throttle/cooldown có thời hạn** và kiểm soát rủi ro thay vì khóa cứng vô thời hạn một cách tự động.
- Có quy trình hỗ trợ **xác minh người yêu cầu** khi cần mở lại quyền recovery.
- Duy trì giới hạn theo tài khoản và nguồn, nhưng không khóa hàng nghìn người dùng chỉ vì chung IP.
- Theo dõi cả **mẫu thử phân tán** và các trường hợp tạo yêu cầu mới liên tục.

## 13. Sau khi mã được chấp nhận, người dùng được phép làm gì?

Đây là quyết định quan trọng nhất của **chính sách recovery**, và không có một đáp án chung cho mọi hệ thống.

| Mô hình | Quyền sau khi dùng mã | Điều kiện cần thiết |
| --- | --- | --- |
| **Thay yếu tố thứ hai để đăng nhập** | Có thể hoàn tất đăng nhập nếu **yếu tố thứ nhất** đã đạt và policy cho phép | Mã đúng, chống phát lại, đánh giá assurance của luồng |
| **Phiên recovery hạn chế** | Được vào giao diện khôi phục, **không tự truy cập toàn bộ tài nguyên** | Chỉ cho đăng ký/thay yếu tố qua kiểm soát phù hợp |
| **Khôi phục tài khoản nhạy cảm** | Chỉ bắt đầu quy trình có kiểm tra bổ sung | Identity proofing/reauth bổ sung hoặc phê duyệt theo policy |
| **Tài khoản quản trị đặc quyền** | Có thể yêu cầu quy trình recovery riêng, nhiều người phê duyệt | Không cho một bí mật đơn lẻ tự loại bỏ mọi yếu tố mạnh |

Một recovery code có thể là **lookup secret** hoặc bằng chứng phục hồi được hệ thống định nghĩa, nhưng **không tự chứng minh đã đáp ứng AAL cao** hay tính kháng phishing. Với tài khoản đặc quyền, việc dùng mã thay một authenticator mạnh có thể phải được xử lý như **sự kiện hạ mức tạm thời có kiểm soát**.

### 13.1. Luồng phục hồi gợi ý

~~~text
Thiếu hoặc mất authenticator thông thường
                    |
                    v
        Người dùng mở recovery chính thức
                    |
                    v
     Xác minh bằng chứng còn lại + mã dự phòng
     (theo đúng chính sách và mức rủi ro)
                    |
                    v
           Atomic consume mã một lần
                    |
                    v
    Cấp quyền recovery hạn chế hoặc quyền phù hợp
                    |
                    v
        Thu hồi yếu tố mất/lộ nếu cần
                    |
                    v
        Đăng ký authenticator mới và kiểm tra
                    |
                    v
      Xem lại session, thông báo và audit
~~~

Không bắt người dùng trình **một authenticator đã mất**, nhưng cũng không vì vậy mà **bỏ mọi kiểm tra danh tính và quyền**. Nếu không còn cả mã lẫn authenticator, phải dùng **đường recovery khác được quản lý**, không tự tắt MFA.

## 14. Khóa phiên và giao dịch khôi phục vào đúng phạm vi

Một mã khôi phục bị lộ có thể được thử từ nhiều thiết bị. Vì vậy khi mã hợp lệ:

- Kết quả kiểm chứng phải thuộc về **đúng account/tenant và phiên recovery**.
- Cần xác định **mục đích đã cho phép**: thay TOTP, thu hồi passkey mất, mở lại account hay kết thúc một lượt login.
- Nếu cấp quyền hạn chế, chỉ cho **API cần thiết cho recovery**; không tin client tự khai vai trò “đã recovery”.
- Yêu cầu người dùng **xác nhận chính xác thay đổi** sẽ thực hiện.
- Duy trì một **request ID/challenge và trạng thái thời hạn** để không dùng kết quả của yêu cầu A cho B.
- Khi recovery hoàn tất, **hủy hoặc kết thúc quyền recovery tạm**; không để mã đã dùng trở thành phiên quản trị dài hạn.

**Mã dùng một lần khác phiên dùng nhiều request.** Có thể mã chỉ dùng một lần để tạo ra một phiên phục hồi ngắn, nhưng phiên đó vẫn cần **thời hạn, quyền tối thiểu, kiểm soát CSRF và cơ chế thu hồi**.

## 15. Thay bộ mã: luân chuyển và thu hồi có kiểm soát

Người dùng cần tạo bộ mã mới khi:

- Danh sách mã đã dùng gần hết.
- Mất bản in/tệp mã nhưng vẫn còn authenticator chính.
- Nghi mã đã lộ qua ảnh, chat, máy tính hoặc kho đồng bộ.
- Tổ chức thay đổi chính sách hoặc có sự kiện khôi phục nhạy cảm.

**Thay bộ mã (*rotation*)** nên gồm:

1. Xác minh quyền theo mức rủi ro, thường bằng **reauth/step-up**.
2. Tạo **bộ mới độc lập** bằng CSPRNG.
3. Trình bày rõ **bộ cũ sẽ bị vô hiệu** khi bộ mới có hiệu lực.
4. Đảm bảo người dùng có cơ hội lưu bộ mới an toàn; với quy trình thông thường có thể dùng trạng thái pending và xác nhận đã nhận.
5. **Kích hoạt bộ mới và thu hồi bộ cũ một cách nhất quán**, tránh cùng lúc nhiều bộ active nếu policy không cho phép.
6. Ghi audit và thông báo đến kênh đã được xác minh trước đó.

### 15.1. Nếu nghi mã cũ đã bị lộ, không chờ xác nhận lưu mã mới

Trong trường hợp nguy cơ khẩn cấp, nên **thu hồi bộ nghi lộ ngay theo quy trình ứng cứu**, sau đó cấp mới hoặc chuyển sang recovery được quản lý. Không giữ mã nghi bị chiếm hoạt động chỉ để chờ người dùng in danh sách thay thế.

### 15.2. Một mã đã dùng có thể cấp lại không?

**Không.** Cấp mới phải tạo **giá trị bí mật độc lập**, không đặt mã `consumed` trở lại `active`. Việc đánh dấu một mã “chưa dùng” trên giao diện không làm verifier quên trạng thái đã tiêu thụ.

## 16. Mất mã, mất thiết bị và nghi rò rỉ: ba tình huống khác nhau

### 16.1. Mất danh sách mã nhưng còn authenticator chính

Người dùng đăng nhập bằng phương thức hiện có, thực hiện reauth đủ mạnh, **thu hồi bộ mã cũ và phát bộ mới**. Không cho hệ thống gửi lại mã cũ bằng email.

### 16.2. Mất authenticator nhưng còn mã dự phòng

Người dùng theo **luồng recovery chính thức**, nhập mã còn hoạt động cùng bằng chứng bổ sung khi policy yêu cầu. Sau khi mã được tiêu thụ, hệ thống hỗ trợ thu hồi authenticator mất và đăng ký authenticator mới. Cần đánh giá các phiên đang hoạt động trên thiết bị bị mất.

### 16.3. Mất cả authenticator và bộ mã

**Không có bí mật đã đăng ký nào để tự động mở lại tài khoản.** Sử dụng quy trình khôi phục quyền sở hữu/danh tính khác tương xứng rủi ro, có kiểm toán và kiểm soát hỗ trợ viên. Không cho việc biết email, ngày sinh hoặc thông tin công khai tự thay thế mọi yếu tố.

### 16.4. Nghi mã bị chụp hoặc lộ ra ngoài

Xem các mã còn active trong bộ có thể đã bị sao chép. Cần:

1. Thu hồi bộ nghi lộ từ kênh đáng tin.
2. Xem lịch sử **mã nào đã được dùng**, recovery nào đã diễn ra, authenticator/phiên nào đã được thêm.
3. Thu hồi phiên và authenticator bất thường nếu có dấu hiệu chiếm tài khoản.
4. Phát bộ mã mới sau reauth/khôi phục thích hợp.
5. Xem lại nơi lưu và cách người dùng/nhân viên từng tiếp xúc với bộ mã.

**Đổi mật khẩu không tự vô hiệu hóa recovery codes** nếu verifier vẫn chấp nhận chúng; phải thu hồi đúng đối tượng.

## 17. Tính độc lập và lựa chọn nơi cất mã

Recovery codes có thể giảm nguy cơ bị khóa tài khoản sau khi mất thiết bị. Nhưng cần xét **sự phụ thuộc chung** với các yếu tố đang sử dụng.

| Thiết kế lưu mã | Lợi ích | Rủi ro tương quan |
| --- | --- | --- |
| Mã in ở nơi cất riêng, điện thoại chứa TOTP | Có thể dùng khi điện thoại bị mất | Rủi ro ai đó tiếp cận bản in |
| Mã lưu cùng kho mật khẩu chính | Dễ tìm khi cần | Nếu một lần chiếm kho có thể lấy cả mật khẩu và mã, hai lớp dự phòng cùng suy yếu |
| Mã trong thư mục ảnh của cùng điện thoại | Tiện sử dụng | Có thể mất cùng điện thoại hoặc bị đồng bộ không kiểm soát |
| Mã trong kho doanh nghiệp có phân quyền | Có thể quản lý truy cập, audit | Người có quyền xem kho trở thành một phần threat model |
| Mã chỉ ở thiết bị đã mất | Không cần nhớ chỗ cất khác | **Không giải quyết tốt** tình huống mất thiết bị đó |

Không có một nơi lưu duy nhất phù hợp cho mọi người. Hướng dẫn nên đưa ra **mô hình rủi ro rõ ràng và phương án khả thi**, tránh làm người dùng cất mã ở nơi quá bí mật đến mức khi mất authenticator họ cũng không thể lấy mã.

## 18. Quyền riêng tư, ghi log và hỗ trợ khách hàng

Để điều tra lạm dụng recovery, hệ thống nên lưu:

| Trường audit | Mục đích |
| --- | --- |
| Account/tenant và batch/code reference đã bảo vệ | Biết mã thuộc đúng bộ/tài khoản nào |
| Thời điểm cấp, dùng, thu hồi và trạng thái | Truy vết vòng đời |
| Kết quả kiểm tra, lý do từ chối ở mức nội bộ | Phát hiện đoán mã và replay |
| Request ID, nguồn/ngữ cảnh theo chính sách | Đối chiếu các thử nghiệm bất thường |
| Reauth/step-up hoặc phương án recovery đã áp dụng | Đánh giá quyền được khôi phục |
| Authenticator/session bị thay, thêm hoặc thu hồi | Điều tra chiếm tài khoản sau recovery |
| Người xử lý/phê duyệt khi có hỗ trợ viên | Trách nhiệm và khả năng kiểm tra |

**Không log bản rõ recovery code**, kể cả một phần đủ để đoán tiếp; không đưa mã vào crash reports, telemetry, ticket hoặc bản ghi hỗ trợ. Hạn chế quyền truy cập và thời gian lưu audit theo chính sách bảo mật/quyền riêng tư.

### 18.1. Nhân viên hỗ trợ không cần được nghe mã

Không nên yêu cầu người dùng **đọc mã khôi phục qua điện thoại, gửi qua email, chụp ảnh hoặc dán vào chat**. Người dùng chỉ nhập bí mật vào **giao diện xác thực chính thức**. Nhân viên hỗ trợ có thể hướng dẫn quy trình và đối chiếu **trạng thái hoàn tất không chứa bí mật**.

Nếu cần hỗ trợ đặc biệt khi mất mọi yếu tố, phải có **quy trình thẩm tra và phê duyệt độc lập**, chứ không biến việc đọc mã cho hỗ trợ viên thành thao tác mặc định.

## 19. Chính sách mẫu: cân bằng độ an toàn và khả năng phục hồi

Ví dụ một chính sách **minh họa, không phải quy định chung**:

| Quyết định | Chính sách tham khảo |
| --- | --- |
| **Điều kiện cấp bộ mã** | Người dùng đã được xác thực đủ mạnh và có quyền quản lý recovery |
| **Số mã trong bộ** | Một số mã độc lập, ví dụ 8 mã, mỗi mã dùng một lần |
| **Độ mạnh bí mật** | Mỗi mã được sinh bằng CSPRNG với entropy cao tương ứng rủi ro, ví dụ 128 bit |
| **Hiển thị** | Chỉ khi phát hành; không cho xem lại bản rõ về sau |
| **Lưu ở verifier** | Bản kiểm chứng bảo vệ bí mật và trạng thái, không giữ bản mã rõ |
| **Kiểm tra** | Đúng account/tenant/purpose, còn active, có limit và atomic consume |
| **Sau khi dùng** | Cấp phiên/khả năng thay yếu tố đúng policy, không mặc định toàn quyền |
| **Rotation** | Reauth, cấp bộ mới độc lập; thu hồi bộ cũ nhất quán |
| **Khi nghi lộ** | Thu hồi ngay, điều tra session/authenticator và cấp lại an toàn |
| **Tài khoản đặc quyền** | Có thể yêu cầu thêm phê duyệt/identity verification thay vì chỉ một mã |

Các con số và lựa chọn là **đầu vào cho threat modeling**. Chính sách production phải đánh giá **độ mạnh xác thực mục tiêu, thời gian mã tồn tại, số lần thử, nhu cầu người dùng, quyền riêng tư và yêu cầu tiêu chuẩn áp dụng**.

## 20. Ma trận kiểm thử an toàn

Chỉ thực hiện trên **tài khoản, mã giả lập và hệ thống lab được cấp quyền**. Không thử nhập mã đoán hoặc chiếm quy trình recovery của tài khoản thật.

| ID | Trường hợp kiểm thử | Kỳ vọng |
| --- | --- | --- |
| **T1** | Cấp bộ mã khi chưa reauth/không đủ quyền | Bị từ chối theo policy |
| **T2** | Cấp bộ mã hợp lệ | Các mã khác nhau, khó đoán, gắn đúng tài khoản |
| **T3** | Hiển thị bộ mã sau lần cấp trước | Không trả lại mã cũ ở dạng rõ |
| **T4** | Mã đúng, active, đúng account và recovery flow | Được tiêu thụ một lần và chỉ cấp quyền recovery phù hợp |
| **T5** | Mã sai | Từ chối, tính một lần thử; không tiết lộ thông tin mã khác |
| **T6** | Mã của tài khoản A dùng cho B | Từ chối dù mã A còn active |
| **T7** | Mã đã consumed được nhập lại | Từ chối |
| **T8** | Hai request đồng thời cùng một mã | Tối đa một request được cấp quyền theo trạng thái nguyên tử |
| **T9** | Request/cơ chế recovery đã hết hạn | Không hoàn tất chỉ vì mã đúng |
| **T10** | Nhiều mã sai qua IP/request khác nhau | Ngân sách cấp tài khoản vẫn hoạt động |
| **T11** | Gửi mã qua query string/log thử nghiệm | Thiết kế không làm lộ bản rõ qua URL, telemetry hay audit |
| **T12** | Xóa/thu hồi bộ mã | Toàn bộ mã cũ không còn được chấp nhận |
| **T13** | Rotation thông thường | Bộ mới hoạt động; bộ cũ hết hiệu lực sau chuyển trạng thái |
| **T14** | Nghi rò rỉ, thu hồi khẩn | Không tiếp tục nhận mã cũ trong lúc cấp bộ mới |
| **T15** | Một mã dùng để khôi phục yếu tố nhưng gọi API quản trị khác | Không tự có quyền vượt phạm vi recovery |
| **T16** | Mất kết nối sau khi mã được tiêu thụ | Không cấp quyền hai lần; có xử lý UX/retry an toàn |
| **T17** | Người dùng chỉ còn mã nhưng không còn authenticator | Đi theo đúng chính sách phục hồi, không đòi lại yếu tố đã mất |
| **T18** | Mất cả mã và authenticator | Chỉ được khôi phục qua quy trình khác đã phê duyệt |
| **T19** | Giới hạn thử bị cố ý làm cạn | Không gây khóa vĩnh viễn mà không có đường hỗ trợ an toàn |
| **T20** | Dùng recovery code để thêm authenticator mới | Có kiểm tra quyền, binding, audit và đánh giá session |
| **T21** | Mã hợp lệ nhưng thuộc tenant khác | Không khôi phục chéo tenant |
| **T22** | Nhiều server xử lý cùng một mã | Trạng thái consumed nhất quán, không tạo hai lần dùng |

### 20.1. Bất biến bảo mật

- **Không đủ quyền tạo bộ mã** → không cấp bí mật mới.
- **Mã không active/đã dùng/đã thu hồi** → không được chấp nhận.
- **Mã của tài khoản A** → không cấp quyền cho tài khoản B.
- **Một mã được chấp nhận** → chuyển trạng thái không thể tái sử dụng, kể cả khi request đồng thời.
- **Cạn ngân sách thử** → không được chuyển sang request hoặc IP mới để tự reset giới hạn tổng.
- **Đăng nhập/khôi phục bằng mã** → quyền và mức bảo đảm phải theo chính sách, không mặc định toàn quyền.
- **Đổi hoặc xóa bộ mã** → không làm rò bản rõ qua giao diện, log hoặc hỗ trợ viên.

## 21. Ba tình huống thực tế

### 21.1. Còn mật khẩu nhưng mất điện thoại TOTP

Người dùng có mật khẩu hợp lệ, đã lưu mã dự phòng trên giấy tại nơi an toàn và mất điện thoại chứa ứng dụng TOTP. Họ đăng nhập qua luồng recovery chính thức, trình mã dự phòng chưa dùng, rồi đăng ký authenticator thay thế.

**Điểm cần kiểm tra:** mã được tiêu thụ đúng một lần; seed TOTP trên máy mất có cần thu hồi không; có session trên máy bị mất phải chấm dứt không; sau khi khôi phục, tài khoản có còn phương án dự phòng đủ tốt không?

### 21.2. Danh sách mã bị chụp ảnh nhưng người dùng vẫn đăng nhập bình thường

Một bản chụp màn hình chứa toàn bộ recovery codes bị đồng bộ vào kho ảnh không còn đáng tin. Người dùng chưa thấy ai thử đăng nhập.

**Điểm cần kiểm tra:** không chờ có đăng nhập trái phép mới thu hồi. Nên xem mã **có nguy cơ bị lộ**, thu hồi bộ cũ, cấp lại bằng phiên/reauth tin cậy và kiểm tra lịch sử recovery, phiên, authenticator.

### 21.3. Nhân viên hỗ trợ yêu cầu người dùng đọc mã qua điện thoại

Người dùng gọi hỗ trợ vì mất khóa bảo mật. Một người tự nhận là nhân viên đề nghị đọc một mã dự phòng để “kiểm tra danh tính”.

**Điểm cần kiểm tra:** đây là tình huống rủi ro **tiết lộ bí mật khôi phục**. Người dùng không nên đọc mã cho người khác; nhân viên hỗ trợ phải hướng dẫn sử dụng giao diện hợp lệ hoặc quy trình identity proofing độc lập. Nếu mã đã bị tiết lộ, xử lý như bí mật có nguy cơ lộ.

## 22. Bài tập vận dụng

**Bài 1 — Thiết kế bộ mã.** Đề xuất định dạng mã đủ entropy và dễ nhập cho một dịch vụ có người dùng phổ thông. Ghi rõ nguồn ngẫu nhiên, số mã trong bộ, cách phân nhóm và vì sao tiền tố/checksum không phải entropy.

**Bài 2 — Thiết kế lưu trữ.** Mô tả bản ghi verifier gồm account ID, batch/code reference, digest và state. Giải thích vì sao không lưu bản rõ và vì sao hash không cứu được bí mật quá ngắn.

**Bài 3 — Atomic consume.** Hai request trình cùng một recovery code chưa dùng, đến hai máy chủ khác nhau. Vẽ luồng trạng thái để đảm bảo tối đa một request thành công và ghi audit nhất quán.

**Bài 4 — Chính sách quyền sau recovery.** So sánh một tài khoản diễn đàn ít rủi ro và một tài khoản quản trị. Mã khôi phục đơn lẻ được cấp quyền gì, cần kiểm tra bổ sung nào, có thu hồi session không?

**Bài 5 — Mất cả hai đường phục hồi.** Người dùng mất điện thoại và không tìm thấy mã giấy. Xây quy trình hỗ trợ hợp lệ không cần biết mã cũ nhưng không hạ kiểm soát danh tính.

**Bài 6 — Kiểm thử và evidence.** Chọn tám ca trong mục 20, mô tả tiền điều kiện, request, state trước–sau, phản hồi, audit và bằng chứng chứng minh mã chỉ dùng một lần.

## 23. Câu hỏi tự kiểm tra

**Hỏi:** Mã khôi phục dùng một lần có giống TOTP không?

**Đáp:** Không. TOTP được tính lại từ seed và thời gian; recovery code được cấp trước, lưu dự phòng và bị tiêu thụ vĩnh viễn sau khi dùng theo chính sách.

**Hỏi:** Một mã đủ dài có thể bỏ giới hạn thử không?

**Đáp:** Không. Entropy cao giúp chống đoán, nhưng vẫn cần rate limiting, chống lạm dụng API, enumeration và kiểm soát recovery.

**Hỏi:** Mã được lưu cùng mật khẩu trong một kho có làm mất toàn bộ giá trị không?

**Đáp:** Không thể kết luận tuyệt đối. Kho có thể được bảo vệ tốt và thuận tiện, nhưng **rủi ro cùng bị lộ** tăng nếu một lần chiếm kho mở được cả mật khẩu và recovery codes.

**Hỏi:** Có được gửi lại mã đã cấp qua email khi người dùng quên lưu không?

**Đáp:** Không nên. Dịch vụ không cần lưu bản rõ. Khi người dùng không còn bản mã, nên xác minh quyền và **cấp bộ mới, thu hồi bộ cũ**.

**Hỏi:** Vì sao không được chỉ kiểm tra mã đúng rồi mới đánh dấu “đã dùng” sau khi cấp phiên?

**Đáp:** Hai request đồng thời có thể cùng dùng một mã. Trạng thái phải được chuyển **nguyên tử** gắn với quyết định cấp quyền.

**Hỏi:** Đổi mật khẩu có tự vô hiệu hóa các recovery codes cũ không?

**Đáp:** Không mặc định. Phải thu hồi mã hoặc bộ mã tại verifier theo chính sách; đồng thời xem xét phiên và authenticator có nguy cơ.

**Hỏi:** Mã khôi phục đúng có tự chứng minh người dùng đạt MFA kháng phishing không?

**Đáp:** Không. Mã có thể bị sao chép hoặc phish. Mức bảo đảm phụ thuộc cả luồng, các bằng chứng khác, quyền recovery và chính sách tài khoản.

**Hỏi:** Nếu mất cả authenticator và recovery codes, dịch vụ có thể hỏi ngày sinh rồi xóa MFA không?

**Đáp:** Không nên dùng thông tin dễ biết làm toàn bộ bằng chứng. Cần quy trình khôi phục được quản lý và xác minh quyền sở hữu/danh tính phù hợp mức rủi ro.

**Hỏi:** Một recovery code dùng xong có thể cấp lại chính giá trị đó không?

**Đáp:** Không. Mã đã tiêu thụ không được trở lại active; lần cấp tiếp theo phải sinh **bí mật ngẫu nhiên mới**.

## 24. Tổng kết

Một hệ thống recovery codes an toàn cần bảo vệ **từ lúc sinh mã đến sau khi mã được sử dụng**:

1. **Tạo:** dùng CSPRNG và entropy phù hợp, mã độc lập, không dự đoán được.
2. **Cấp phát:** yêu cầu quyền và xác thực lại thích hợp; chỉ hiển thị bản rõ khi phát hành và hướng dẫn cất giữ an toàn.
3. **Lưu trữ:** người dùng chọn nơi bảo vệ và có thể lấy lại khi mất authenticator; verifier giữ **biểu diễn kiểm chứng**, trạng thái và metadata, không cần bản rõ.
4. **Xác minh:** đúng tài khoản, mục đích, yêu cầu, giới hạn thử; **tiêu thụ nguyên tử** để chặn dùng lại và race condition.
5. **Phục hồi:** cấp đúng quyền, có thể hạn chế vào thao tác thay yếu tố; bảo vệ phiên và xác nhận authenticator mới.
6. **Thu hồi:** khi mất hoặc nghi lộ phải thay bộ, kiểm tra lịch sử và xử lý những quyền truy cập có nguy cơ.
7. **Kiểm toán:** ghi đủ sự kiện để điều tra nhưng không ghi bí mật vào log hoặc kênh hỗ trợ.

**Ghi nhớ:** **Mã khôi phục không phải đường tắt để bỏ qua bảo mật, mà là một cơ chế khôi phục đã được chuẩn bị và quản trị trước.** Nó chỉ có giá trị khi **đủ khó đoán, được cất an toàn, chỉ chấp nhận một lần, có thể thu hồi và chỉ cấp quyền đúng phạm vi phục hồi**. Một thiết kế MFA mạnh vẫn có thể bị vô hiệu nếu kẻ tấn công chiếm được đường khôi phục yếu; vì vậy hãy coi recovery codes và vòng đời của chúng là một phần của **hệ thống xác thực**, không phải phụ lục in ra rồi bỏ quên.
