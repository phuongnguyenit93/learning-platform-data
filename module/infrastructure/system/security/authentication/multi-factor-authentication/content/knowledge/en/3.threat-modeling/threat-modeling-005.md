# Mã độc trên thiết bị và việc mất tính độc lập giữa các yếu tố

Xác thực đa yếu tố (MFA) được thiết kế để một bí mật bị lộ, chẳng hạn mật khẩu, không đủ cho kẻ tấn công đăng nhập. Tuy nhiên, nếu mã độc kiểm soát thiết bị nơi người dùng nhập mật khẩu, nhận mã OTP hoặc sử dụng bộ xác thực, **nhiều lớp bằng chứng có thể cùng bị ảnh hưởng bởi một điểm xâm nhập**. Một trường hợp khác còn khó nhận ra hơn: kẻ tấn công không cần phá cả hai yếu tố, mà chiếm **phiên đăng nhập đã được MFA xác thực**.

Bài học thuộc chương **Mô hình đe dọa** của module xác thực đa yếu tố. Trọng tâm là nhận diện năng lực thực tế của mã độc trên thiết bị, đánh giá mức độc lập giữa các yếu tố và thiết kế phòng vệ nhiều lớp. Đây là kiến thức **an toàn thông tin tổng quát**, không gắn với bất kỳ ngôn ngữ lập trình, hệ điều hành hay sản phẩm thương mại nào.

> **Thông điệp chính:** Hai yếu tố thuộc hai nhóm khác nhau có thể vẫn là MFA về mặt phân loại, nhưng **không độc lập hoàn toàn trước một thiết bị hoặc một phiên bị chiếm quyền**. Phân loại yếu tố, mức bảo đảm xác thực và mức rủi ro sau khi thiết bị bị xâm nhập phải được đánh giá riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **mã độc trên endpoint** có thể làm suy yếu mật khẩu, TOTP, SMS, thông báo đẩy, khóa bảo mật và phiên sau đăng nhập theo những cách khác nhau.
2. Phân biệt **lộ bí mật**, **sử dụng bộ xác thực trái phép**, **chuyển tiếp bằng chứng** và **chiếm phiên sau MFA**.
3. Đánh giá **tính độc lập trước tấn công** của hai yếu tố khi chúng nằm cùng thiết bị, dùng chung kho đồng bộ hoặc cùng phụ thuộc một quy trình khôi phục.
4. Lập mô hình đe dọa theo **tài sản – đường tấn công – ranh giới tin cậy – biện pháp kiểm soát – rủi ro còn lại**.
5. Chọn biện pháp phòng vệ phù hợp: thiết bị được quản lý, bộ xác thực mật mã, xác minh người dùng, bảo vệ phiên và xác nhận giao dịch.
6. Xây checklist phát hiện, ứng cứu và diễn tập bằng tài khoản mô phỏng **mà không phải triển khai mã độc thật**.

## 2. Những khái niệm cần tách bạch

### 2.1. Yếu tố, thiết bị và phiên

Trong MFA, ba nhóm yếu tố quen thuộc là:

| Nhóm | Bằng chứng thường gặp | Ví dụ |
| --- | --- | --- |
| **Kiến thức** (*something you know*) | Bí mật mà người dùng biết | Mật khẩu, PIN được kiểm tra như bí mật ghi nhớ |
| **Sở hữu/kiểm soát** (*something you have*) | Khả năng dùng authenticator đã đăng ký | Thiết bị TOTP, khóa bảo mật, bộ xác thực mật mã |
| **Sinh trắc** (*something you are*) | Đặc điểm sinh trắc được kiểm tra | Vân tay, khuôn mặt theo cơ chế xác minh phù hợp |

**Thiết bị** là vật hoặc môi trường chứa bộ xác thực; **yếu tố** là loại bằng chứng; **phiên** là trạng thái cho phép tiếp tục truy cập sau xác thực. Một điện thoại có thể chứa cả trình quản lý mật khẩu và ứng dụng TOTP. Ngược lại, một khóa mật mã có thể dùng cùng máy tính mà private key vẫn không được xuất ra cho hệ điều hành.

**Không có quy tắc “hai yếu tố phải nằm trên hai thiết bị” áp dụng cho mọi MFA.** Câu hỏi quan trọng hơn là: nếu thiết bị A bị chiếm quyền, kẻ tấn công có thể đạt được những khả năng nào đối với từng bằng chứng và đối với phiên đang hoạt động?

### 2.2. Độc lập về phân loại và độc lập trước xâm nhập

Giả sử tài khoản sử dụng mật khẩu và mã TOTP:

- **Khác loại:** mật khẩu thuộc nhóm kiến thức; bộ tạo TOTP đã đăng ký thường biểu thị quyền kiểm soát authenticator. Hai nhóm khác nhau có thể đáp ứng cách phân loại MFA.
- **Nguy cơ tương quan:** nếu mật khẩu và seed TOTP cùng có thể bị lấy từ một kho bí mật bị chiếm, một sự kiện xâm nhập có thể cung cấp cả hai.
- **Bảo đảm toàn quy trình:** còn phụ thuộc vào đăng ký yếu tố, bảo vệ thiết bị, hạn chế thử mã, chống phishing, khôi phục và quản lý phiên.

Vì vậy, không nên kết luận **“không phải MFA”** chỉ vì hai yếu tố ở cùng điện thoại; nhưng cũng không được kết luận **“đã có MFA nên mã độc trên điện thoại không còn đáng ngại”**.

### 2.3. Đầu cuối (*endpoint*) bị xâm nhập là gì?

Trong bài này, **endpoint** có thể là máy tính cá nhân, điện thoại, máy tính bảng hoặc môi trường người dùng tương tác với dịch vụ. “Bị xâm nhập” là một tập trạng thái, không phải một công tắc bật/tắt: mã độc có thể chỉ đọc được một phần dữ liệu, quan sát giao diện, chiếm quyền trình duyệt hoặc có đặc quyền cao trên hệ điều hành. **Không được giả định mọi mã độc đều đọc được khóa phần cứng hay mọi cơ chế bảo vệ đều đã thất bại.**

## 3. Mô hình tổng quát: một điểm xâm nhập, nhiều tài sản

~~~text
                           Người dùng
                               |
                         Thiết bị A
              +----------------+----------------+
              |                |                |
         Trình duyệt      Kho mật khẩu      Authenticator
              |                |           OTP/passkey/push
              |                |                |
          Phiên truy cập    Mật khẩu       Seed/khóa hoặc
          cookie/token                     quyền yêu cầu ký
              +----------------+----------------+
                               |
                        Thiết bị có mã độc?
                               |
          +--------------------+--------------------+
          |                    |                    |
     Quan sát dữ liệu     Điều khiển thao tác    Chiếm phiên
     nếu có quyền đọc     trong giao diện       đã xác thực
          |                    |                    |
          +--------------------+--------------------+
                               |
                     Rủi ro truy cập trái phép
~~~

Sơ đồ là **bản đồ tài sản và đường rủi ro**, không khẳng định tất cả nhánh đều khả thi trong cùng một thiết bị. Ví dụ, một khóa phần cứng không cho xuất private key có thể chống việc **sao chép khóa**, nhưng vẫn cần kiểm soát việc **yêu cầu ký** và **bảo vệ phiên đã đăng nhập**.

### 3.1. Tài sản cần bảo vệ

Trong threat model, liệt kê cả những tài sản không nằm trên màn hình MFA:

1. **Thông tin xác thực:** mật khẩu, PIN, seed OTP, recovery codes.
2. **Khóa mật mã:** private key, dữ liệu đồng bộ hoặc credential có thể xuất.
3. **Kênh sử dụng authenticator:** quyền truy cập ứng dụng, thông báo push, giao diện xác nhận và hệ điều hành.
4. **Phiên đăng nhập:** session cookie, access/refresh tokens và trạng thái “thiết bị đáng tin”.
5. **Quy trình quản trị:** thêm/xóa yếu tố, thay số điện thoại, khôi phục tài khoản.
6. **Tác vụ nhạy cảm:** chuyển tiền, thay địa chỉ nhận, cấp quyền quản trị, đổi mật khẩu.

Nếu chỉ bảo vệ seed OTP nhưng bỏ qua session token hoặc quyền đổi authenticator, đánh giá sẽ bỏ sót những đường đi vòng MFA.

## 4. Phân cấp năng lực mã độc: tránh suy luận quá mức

Mã độc có năng lực khác nhau tùy quyền truy cập, thời điểm hoạt động và cơ chế bảo vệ thiết bị.

| Mức xâm nhập giả định | Khả năng cần đánh giá | Giới hạn cần kiểm chứng |
| --- | --- | --- |
| **Quan sát giao diện** | Nhìn nội dung màn hình, ô nhập, thông báo hiển thị | Không đồng nghĩa truy cập được seed hoặc private key |
| **Chiếm bối cảnh trình duyệt** | Sửa giao diện, đọc dữ liệu mà ngữ cảnh đó được phép, tác động phiên | Không phải mặc nhiên đọc được mọi cookie `HttpOnly` hoặc vùng khóa phần cứng |
| **Quyền truy cập dữ liệu ứng dụng** | Lấy tệp/cache/bí mật mà quyền đó cho phép, nếu không được bảo vệ tốt | Sandbox, mã hóa và kiểm soát của hệ điều hành có thể hạn chế |
| **Điều khiển thiết bị/đặc quyền cao** | Tác động nhiều ứng dụng, quan sát/lạm dụng phiên, gọi dịch vụ hệ thống | Không mặc định xuất được khóa không cho xuất, phá mọi secure hardware hay vượt UV |
| **Kiểm soát tài khoản đồng bộ hoặc recovery** | Thêm thiết bị, phục hồi dữ liệu/bộ xác thực theo cơ chế được cấp | Phụ thuộc bảo vệ đồng bộ, step-up và chính sách enrollment |

Đây là **các mức năng lực để phân tích**, không phải cách phân loại chuẩn hóa mọi loại mã độc. Một tiện ích trình duyệt có thể nhìn thấy nội dung trang nhưng không đọc được dữ liệu của ứng dụng TOTP; một phần mềm độc hại ở thiết bị di động có thể lợi dụng quyền trợ năng/thông báo nhưng vẫn bị hạn chế bởi cơ chế bảo vệ khóa.

**Cách viết kết luận tốt:** “Trong giả định kẻ tấn công có quyền X trên thiết bị Y, bí mật Z có thể bị đọc nếu không có lớp bảo vệ W.” Tránh câu khẳng định không điều kiện “mã độc luôn lấy được tất cả yếu tố”.

## 5. Bốn đường làm suy yếu MFA

| Đường rủi ro | Mã độc hoặc kẻ tấn công đạt được gì? | Điều bị ảnh hưởng |
| --- | --- | --- |
| **A – Lấy bí mật** | Mật khẩu, recovery code hoặc seed OTP nằm ở vùng có thể đọc | Có thể tái tạo bằng chứng ngoài thiết bị gốc |
| **B – Dùng authenticator trái phép** | Yêu cầu tạo mã/chữ ký hoặc lợi dụng phiên ứng dụng đã được kích hoạt | Bằng chứng có thể hợp lệ dù người dùng không chủ ý |
| **C – Chuyển tiếp/lừa xác nhận** | Người dùng nhập mã hoặc chấp thuận yêu cầu sai bối cảnh | Yếu tố có thật nhưng được dùng cho phiên khác |
| **D – Chiếm phiên sau MFA** | Sử dụng quyền truy cập đã được thiết lập, không phải vượt lại hai yếu tố | Đường truy cập sau đăng nhập |

Một sự cố có thể liên quan nhiều đường, nhưng **đường D rất quan trọng**: nếu phiên đã được xác thực bị chiếm, việc bổ sung mã OTP vào bước đăng nhập **không tự ngăn** hành động trong phiên đó.

### 5.1. Đường A: sao chép bí mật

Một seed TOTP bị đọc từ bản sao lưu hoặc kho bí mật có thể cho phép thiết bị khác tạo mã hợp lệ. Tương tự, recovery code hoặc mật khẩu bị lộ có thể được sử dụng ngoài máy ban đầu. Rủi ro phụ thuộc cách lưu bí mật, quyền truy cập và cơ chế bảo vệ.

**Lớp phòng vệ:** quản lý bí mật riêng biệt, hạn chế xuất seed, bảo vệ bản sao lưu, thu hồi/tái đăng ký khi nghi lộ và phân tách quyền khôi phục.

### 5.2. Đường B: sử dụng khóa mà không xuất khóa

Một private key được giữ trong phần cứng và không cho xuất có thể chống được việc sao chép private key. Tuy nhiên, nếu mã độc có thể điều khiển một ứng dụng đã đăng nhập, thao tác giao diện hoặc kích hoạt một yêu cầu xác thực mà người dùng chấp thuận nhầm, **khả năng sử dụng khóa** vẫn cần được đánh giá.

**Lớp phòng vệ:** yêu cầu xác minh người dùng đúng thời điểm, buộc thao tác nhạy cảm phải có phê duyệt có ngữ cảnh, bảo vệ đường gọi authenticator và quản lý quyền trên thiết bị.

### 5.3. Đường C: nhận nhầm yêu cầu

Mã độc hoặc giao diện giả mạo có thể hiển thị một bối cảnh mà người dùng tưởng là yêu cầu hợp lệ. Với mã OTP nhập tay, việc mã có thời hạn không tự bảo vệ khỏi chuyển tiếp ngay. Với push, việc bấm Approve không có nghĩa người dùng đã xác nhận **đúng giao dịch**.

**Lớp phòng vệ:** ưu tiên xác thực mật mã ràng buộc dịch vụ; dùng số đối chiếu (*number matching*) và hiển thị ngữ cảnh trong các hệ thống push phù hợp, kèm giới hạn yêu cầu và xác nhận giao dịch độc lập khi rủi ro cao.

### 5.4. Đường D: tận dụng phiên đã xác thực

Sau MFA, dịch vụ cấp phiên để người dùng không phải xác thực lại ở mỗi thao tác. Nếu mã độc có khả năng sử dụng phiên đang hoạt động hoặc lấy token theo điều kiện hệ thống cho phép, nó có thể thực hiện tác vụ **mà không phải giải lại MFA**.

**Lớp phòng vệ:** bảo vệ phiên, thời hạn phù hợp, thu hồi token, kiểm soát thiết bị, xác thực lại cho tác vụ rủi ro cao và giám sát hoạt động bất thường. Đây là một vấn đề **quản lý phiên và thiết bị**, không chỉ là chất lượng thuật toán OTP.

## 6. Mật khẩu và ứng dụng TOTP trên cùng thiết bị

Một tình huống phổ biến là người dùng đăng nhập trên điện thoại có sẵn trình quản lý mật khẩu và ứng dụng TOTP. Hai bằng chứng có thể thuộc **hai nhóm yếu tố**, nhưng người đánh giá cần xem mức tách biệt thực tế.

~~~text
              Thiết bị người dùng
                 /          \
                v            v
        Password manager   TOTP authenticator
            password             seed
                \               /
                 \             /
                  Có chung kho đồng bộ?
                  Có chung phiên unlock?
                  Mã độc có quyền đọc cả hai?
                            |
                            v
                 Nguy cơ cùng bị chiếm
~~~

### 6.1. Trường hợp rủi ro cao

- Mật khẩu và seed TOTP được lưu cùng một nơi mà kẻ tấn công có thể giải mã sau **một lần chiếm quyền**.
- Ảnh QR thiết lập OTP được đồng bộ vào kho ảnh ít được bảo vệ.
- Recovery codes nằm chung tệp với mật khẩu.
- Mã độc có quyền quan sát cả quá trình tự điền mật khẩu và nhập OTP trong phiên thật.

### 6.2. Trường hợp có ranh giới bảo vệ tốt hơn

- Ứng dụng/khóa được cô lập bởi quyền hệ điều hành và lưu trữ có bảo vệ.
- Bí mật hoặc khóa không cho xuất; thao tác nhạy cảm yêu cầu xác minh người dùng lại.
- Kho mật khẩu và authenticator có cơ chế bảo vệ độc lập phù hợp.
- Khóa mật mã ràng buộc với đúng dịch vụ và thử thách mới, thay vì mã OTP có thể chuyển tiếp.

**Không mặc định:** mọi ứng dụng TOTP cho phép đọc seed, hoặc mọi trình quản lý mật khẩu chứa TOTP đều không thể dùng an toàn. Kết luận phải dựa vào **khả năng đọc bí mật, cơ chế tách biệt và threat model**.

## 7. SMS OTP và thiết bị bị kiểm soát

Nếu cùng điện thoại vừa mở ứng dụng đăng nhập vừa nhận SMS, mã độc có thể làm rủi ro tăng lên thông qua các quyền mà nó thực sự có, như quan sát thông báo, điều khiển giao diện hoặc truy cập dữ liệu tin nhắn trong những môi trường cho phép.

Song song, SMS còn có những rủi ro **không cần mã độc trên thiết bị**, như chiếm số qua SIM swap hoặc chuyển tiếp mã qua phishing.

| Mối đe dọa | Có cần chiếm thiết bị không? | Cách phòng vệ chính |
| --- | --- | --- |
| Lộ mã qua thông báo/giao diện | Có thể cần quyền quan sát thiết bị | Giới hạn hiển thị nhạy cảm và bảo vệ endpoint |
| SIM swap/chiếm quyền số | Không nhất thiết | Kiểm soát thay số, cảnh báo và hỗ trợ từ nhà mạng |
| Nhập mã vào trang giả | Không | Xác thực ràng buộc dịch vụ và đào tạo nhận biết |
| Chiếm phiên sau đăng nhập | Không nhất thiết phải đọc SMS | Quản lý phiên, thu hồi, step-up |

**Kết luận:** mật khẩu + SMS có thể cung cấp thêm một nhóm yếu tố trong một số triển khai, nhưng **không phải cơ chế kháng phishing mạnh**, và tính độc lập chịu ảnh hưởng từ thiết bị, nhà mạng và quy trình phục hồi.

## 8. Thông báo đẩy và nguy cơ chấp thuận nhầm

Thông báo đẩy từ ứng dụng xác thực đã đăng ký có thể tạo bằng chứng rằng thiết bị/người dùng đã phê duyệt yêu cầu. Tuy nhiên, thiết kế và mức bảo đảm của “push MFA” không đồng nhất giữa các sản phẩm.

Các tình huống cần mô hình hóa:

1. **Push fatigue:** người dùng nhận nhiều yêu cầu và bấm đồng ý để ngừng bị làm phiền.
2. **Giao diện bị can thiệp:** mã độc hiển thị sai bối cảnh hoặc che thông tin thật của yêu cầu.
3. **Phiên authenticator đã kích hoạt:** thiết bị/app có thể xử lý yêu cầu mà không đòi xác minh người dùng bổ sung theo thiết kế.
4. **Đăng ký lại thiết bị:** kẻ tấn công đi qua recovery để nhận push trên thiết bị mới.

Các biện pháp như **number matching**, hiển thị vị trí/thông tin đăng nhập và giới hạn tốc độ gửi giúp giảm phê duyệt nhầm; nhưng **không tự bảo đảm** người dùng nhìn thấy đúng giao dịch trên một thiết bị đã bị kiểm soát. Với giao dịch giá trị cao, cần cơ chế xác nhận có ngữ cảnh phù hợp và bên xác minh phải kiểm tra được sự ràng buộc đó.

## 9. Passkey, khóa bảo mật và giới hạn của mã độc

Đối với WebAuthn/FIDO2, authenticator tạo bằng chứng mật mã gắn với **challenge** và **relying party (RP)**. Bên xác minh kiểm tra chữ ký, challenge, RP ID/origin cùng các thuộc tính như **user presence (UP)** và **user verification (UV)** theo chính sách.

### 9.1. Điều được bảo vệ tốt hơn OTP nhập tay

- Private key không cần gửi tới verifier.
- Assertion có ràng buộc mật mã với dịch vụ/challenge, giúp chống nhiều dạng phishing chuyển tiếp mã.
- Một khóa phần cứng không cho xuất có thể làm việc **sao chép khóa** khó hơn.
- **UV** có thể yêu cầu xác minh người dùng cục bộ trước khi authenticator sử dụng khóa.

### 9.2. Những rủi ro vẫn còn

- Mã độc trên thiết bị có thể **lợi dụng phiên đăng nhập** sau khi xác thực hoàn tất.
- Giao diện bị can thiệp có thể làm người dùng hiểu sai tác vụ hoặc chấp thuận một yêu cầu không mong muốn.
- Nếu chính sách cho phép **fallback yếu** hoặc khôi phục tài khoản không đủ mạnh, kẻ tấn công có thể không cần vượt qua passkey ban đầu.
- Với credential có đồng bộ, việc bảo vệ **tài khoản đồng bộ, thiết bị được thêm và quy trình recovery** trở thành một phần của threat model.
- Một số loại thiết bị có thể cho phần mềm yêu cầu **sử dụng** khóa dưới các điều kiện nhất định; điều này khác với việc **xuất** khóa.

**Điều không được kết luận:** “Mã độc chắc chắn trích xuất được private key FIDO”, hoặc ngược lại, “Có khóa FIDO thì mã độc trên endpoint không còn gây hại”. Hai câu đều bỏ qua năng lực thực tế của kẻ tấn công và ranh giới bảo vệ.

### 9.3. UP không đồng nghĩa UV

| Tín hiệu | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **UP** | Có thao tác/hiện diện theo cơ chế authenticator | Không chứng minh PIN/sinh trắc đã được kiểm tra |
| **UV** | Authenticator đã xác minh người dùng cục bộ theo cơ chế hỗ trợ | Không chứng minh endpoint sạch mã độc hoặc phiên sau đó an toàn |

Một khóa có UP nhưng không UV có thể là **một yếu tố sở hữu** được bảo vệ tốt. Khi chính sách yêu cầu bộ xác thực đa yếu tố, verifier cần yêu cầu/kiểm tra thuộc tính phù hợp thay vì chỉ thấy chữ ký hợp lệ.

## 10. Khi kẻ tấn công không cần phá MFA: chiếm phiên

Đây là nhánh quan trọng riêng biệt trong mọi mô hình đe dọa MFA.

~~~text
Người dùng thật
     |
  Password + MFA thành công
     |
     v
Dịch vụ cấp session cookie / token
     |
     v
Trình duyệt và ứng dụng tiếp tục làm việc
     |
     +-------------------------------+
     |                               |
     v                               v
Người dùng hợp lệ                Mã độc sử dụng/
                                chiếm quyền phiên
                                     |
                                     v
                           Yêu cầu có thể được coi
                           là đã xác thực trước đó
~~~

**Chiếm phiên không chứng minh hai yếu tố đã bị phá.** Nó tận dụng quyền truy cập được cấp **sau khi** cả hai yếu tố đã được xác minh. Vì thế việc đánh giá chỉ hỏi “có bắt buộc nhập OTP không?” sẽ bỏ sót nguy cơ này.

### 10.1. Những lớp bảo vệ phiên cần đánh giá

- Cookie/token được bảo vệ theo cơ chế phù hợp với nền tảng, bao gồm những thuộc tính như `Secure`, `HttpOnly` và `SameSite` trong ứng dụng web khi thích hợp.
- Không lưu token dài hạn ở vị trí không cần thiết hoặc dễ truy cập; giới hạn phạm vi và thời gian hiệu lực.
- Có khả năng **thu hồi phiên**, chấm dứt mọi thiết bị hoặc khóa tài khoản khi phát hiện sự cố.
- Xác thực lại/step-up cho tác vụ rủi ro cao, đặc biệt khi đổi authenticator hoặc cấp quyền nhạy cảm.
- Phát hiện phiên mới bất thường, thay đổi thiết bị, địa điểm/ngữ cảnh và những thao tác không phù hợp hành vi thông thường.
- Xác định liệu ứng dụng có hỗ trợ các cơ chế **ràng buộc token với client/thiết bị** phù hợp hay không, thay vì giả định cookie nào cũng có tính chất này.

Những thuộc tính cookie và kiểm soát XSS có thể giúp chống các đường tấn công web nhất định, **nhưng không phải bảo đảm tuyệt đối khi toàn bộ endpoint hoặc trình duyệt bị chiếm quyền**. Đánh giá cần bao gồm cả bảo vệ thiết bị.

## 11. Dùng hai thiết bị có giải quyết triệt để không?

Đặt mật khẩu trên máy tính và TOTP trên điện thoại khác có thể giảm **một số rủi ro điểm lỗi chung**, nếu hai thiết bị thực sự được quản trị và bảo vệ riêng. Nhưng không thể coi khoảng cách vật lý là đủ.

| Thiết kế | Lợi ích tiềm năng | Còn phải kiểm tra |
| --- | --- | --- |
| Mật khẩu trên máy tính, TOTP trên điện thoại riêng | Mã độc chỉ ở máy tính khó truy cập seed trong điện thoại hơn | Máy tính có thể quan sát OTP người dùng nhập; phishing/session |
| Khóa bảo mật phần cứng riêng với UV | Khó nhân bản khóa, có bước kích hoạt | User approval, endpoint compromise, session sau login |
| Hai điện thoại cùng đồng bộ seed | Thuận tiện khi mất máy | Tài khoản đồng bộ chung, số bản sao seed |
| Điện thoại riêng nhưng SMS chuyển tiếp lên máy tính | Tiện sử dụng | Mất lợi ích phân tách đường nhận mã |
| Thiết bị riêng và quy trình recovery dùng một email yếu | Tách vật lý ở login | Một recovery path có thể thay cả yếu tố |

**Hai thiết bị chỉ giảm rủi ro tương quan nếu các ranh giới tin cậy giữa chúng thực sự tồn tại.** Trường hợp kẻ tấn công đã chiếm máy tính chứa phiên đăng nhập, điện thoại riêng có thể không ngăn được mọi thao tác trái phép trong phiên.

## 12. Mô hình cây tấn công để tìm điểm chung

Thay vì liệt kê “malware rất nguy hiểm”, hãy phân rã mục tiêu của kẻ tấn công thành đường hành động.

~~~text
Mục tiêu: thao tác trái phép trong tài khoản
|
+-- A. Đăng nhập mới
|   |
|   +-- Có mật khẩu hoặc vượt yếu tố kiến thức
|   |
|   +-- Có bằng chứng yếu tố thứ hai
|       |
|       +-- Seed OTP bị sao chép nếu có quyền truy cập
|       +-- Mã OTP bị quan sát/chuyển tiếp
|       +-- Authenticator bị dùng trái phép
|       +-- Bypass qua recovery/fallback yếu
|
+-- B. Dùng phiên đã đăng nhập
|   |
|   +-- Truy cập phiên/browser đang hoạt động
|   +-- Chiếm token/phiên trong phạm vi có thể
|
+-- C. Thay cơ chế xác thực
    |
    +-- Đăng ký authenticator mới trái phép
    +-- Xóa yếu tố hiện có
    +-- Dùng đường khôi phục không đủ bảo vệ
~~~

Cây này cho thấy một thay đổi như “dùng khóa bảo mật không cho xuất” có thể chặn mạnh **nhánh sao chép khóa**, nhưng không tự chặn toàn bộ nhánh **dùng phiên hiện có** hoặc **thay authenticator qua recovery**.

### 12.1. Nguyên tắc đánh giá rủi ro tương quan

Giả sử:

- \(P\) là sự kiện kẻ tấn công có mật khẩu.
- \(O\) là sự kiện kẻ tấn công có khả năng vượt cơ chế sở hữu.

Với một luồng đăng nhập thật sự cần cả hai:

\[
\Pr(P\cap O)=\Pr(P)\Pr(O\mid P)
\]

Nếu cùng một mã độc hoặc kho bí mật bị chiếm làm tăng khả năng có cả mật khẩu và OTP, không thể giả định \(\Pr(O\mid P)=\Pr(O)\). Không nên nhân hai tỷ lệ bảo mật ước đoán như thể các sự kiện độc lập. Công thức chỉ là **khung lập luận**, không phải công cụ dự báo xác suất chính xác cho hệ thống thực.

## 13. Thực hành threat modeling theo sáu bước

### Bước 1 — Chọn kịch bản và tài sản

Ví dụ: tài khoản nhân viên sử dụng mật khẩu và TOTP trên thiết bị cá nhân, truy cập hệ thống lưu dữ liệu nhạy cảm.

Xác định tài sản: mật khẩu, seed, thiết bị, mã OTP đang có hiệu lực, session token, quyền truy cập dữ liệu, recovery codes, danh sách authenticator được đăng ký.

### Bước 2 — Vẽ đường dữ liệu và ranh giới tin cậy

~~~text
Người dùng -> Thiết bị đăng nhập -> Dịch vụ xác thực
                    |
             Kho mật khẩu / TOTP
                    |
             Hệ điều hành, ứng dụng,
             backup và tài khoản sync

Dịch vụ xác thực -> Phiên ứng dụng -> Tác vụ nhạy cảm

Helpdesk / Email recovery -> Đăng ký lại authenticator
~~~

Đặt dấu hỏi ở chỗ dữ liệu đi qua **thiết bị không quản lý**, **kho đồng bộ**, **bên thứ ba** hoặc **đường hỗ trợ**.

### Bước 3 — Xác định năng lực kẻ tấn công

Viết rõ giả định, ví dụ:

- Kẻ tấn công chỉ điều khiển một tiện ích trình duyệt được cài sai quyền.
- Hoặc họ có quyền đọc một kho bí mật đã mở khóa.
- Hoặc họ có khả năng điều khiển giao diện của điện thoại.
- Hoặc họ chiếm được phiên sau khi MFA thành công.

Không gộp các giả định này thành câu “thiết bị bị hack” rồi suy mọi biện pháp đều vô dụng.

### Bước 4 — Chỉ ra đường chiếm quyền

Đối với từng giả định, trả lời:

1. Bí mật nào có thể bị đọc, nếu có?
2. Authenticator nào có thể bị sử dụng trái phép, nếu có?
3. Có thể thao tác với phiên đã cấp mà không nhập MFA nữa không?
4. Có thể đăng ký lại yếu tố qua recovery không?
5. Người dùng hoặc verifier có nhìn thấy bằng chứng bất thường nào?

### Bước 5 — Chọn kiểm soát có thể xác minh

Ví dụ: từ tài khoản cá nhân không quản lý sang thiết bị được quản lý; thay OTP nhập tay bằng phương thức mật mã có ràng buộc origin; giới hạn session và step-up; dùng chính sách bảo vệ/thay authenticator.

### Bước 6 — Ghi rủi ro còn lại

Không chỉ ghi “đã bật MFA”. Phải chỉ ra **nhánh nào đã giảm**, **nhánh nào chưa có biện pháp** và **ai sở hữu việc cải thiện**.

## 14. Ma trận kiểm soát: mỗi biện pháp giải quyết đường nào?

| Biện pháp | Lợi ích chính | Không thể tự giải quyết |
| --- | --- | --- |
| **Quản lý thiết bị, cập nhật, EDR/MDM khi phù hợp** | Giảm xác suất endpoint bị mã độc kiểm soát | Không chứng minh mọi endpoint luôn sạch |
| **Phân tách kho mật khẩu và seed/khóa** | Giảm đường lấy cả hai bằng một lần truy cập | Không ngăn quan sát mã trong phiên |
| **Authenticator bảo vệ khóa, hạn chế xuất** | Giảm nhân bản private key | Không loại bỏ mọi nguy cơ dùng khóa/chiếm phiên |
| **WebAuthn/FIDO2 với xác minh đúng** | Chống nhiều kiểu phishing OTP | Không ngăn mọi tác động của mã độc trên endpoint |
| **Yêu cầu UV/reauthentication phù hợp** | Giảm sử dụng credential khi thiếu xác minh người dùng | Không bảo đảm ứng dụng sau đăng nhập vô hại |
| **Thiết bị riêng cho yếu tố thứ hai** | Có thể tách đường truy cập bí mật | Không ngăn trang giả lấy OTP hoặc phiên bị chiếm |
| **Bảo vệ session và thu hồi nhanh** | Giảm cửa sổ khai thác phiên | Không chữa seed đã rò rỉ |
| **Transaction binding/step-up cho giao dịch** | Tăng bảo vệ tác vụ rủi ro cao | Không hiệu quả nếu thông tin người dùng xác nhận cũng bị giả mạo mà không có kiểm chứng |
| **Recovery được bảo vệ, audit thay đổi yếu tố** | Chặn đường bypass qua cấp lại authenticator | Không loại bỏ mã độc đang tồn tại |
| **Giám sát bất thường và diễn tập** | Rút ngắn thời gian phát hiện/ứng cứu | Không thay thế biện pháp phòng ngừa |

Biện pháp chỉ có ý nghĩa nếu được **triển khai đúng và kiểm thử tại đúng đường tấn công**. Ví dụ, một dịch vụ hỗ trợ passkey nhưng vẫn cho phép đăng nhập bằng mật khẩu + SMS không kiểm soát có thể giữ nguyên đường tấn công yếu cho cùng tài khoản.

## 15. Phòng vệ theo thiết bị và danh tính

### 15.1. Bảo vệ endpoint

Những biện pháp phổ biến:

- Cập nhật hệ điều hành, trình duyệt và ứng dụng theo lịch quản trị rủi ro.
- Giảm đặc quyền người dùng và phần mềm; quản trị tiện ích trình duyệt, ứng dụng sideload và quyền truy cập nhạy cảm.
- Dùng giải pháp bảo vệ/giám sát endpoint phù hợp đối tượng, cùng cảnh báo thay đổi quyền, truy cập dữ liệu và hành vi bất thường.
- Kiểm tra thiết bị trước khi cấp quyền truy cập tài nguyên nhạy cảm theo mô hình quản lý thiết bị được tổ chức chấp nhận.
- Khuyến khích khóa màn hình, xác minh người dùng và bảo vệ bản sao lưu/dữ liệu đồng bộ.

**Giới hạn:** kiểm tra “device compliant” chỉ phản ánh điều kiện được đo ở thời điểm cụ thể; không phải chứng nhận thiết bị không thể bị xâm nhập.

### 15.2. Bảo vệ danh tính

- Ưu tiên **authenticator mật mã kháng phishing** cho tài khoản nhạy cảm nếu triển khai được.
- Kiểm tra đúng UP/UV, challenge và binding theo chính sách, không chỉ ghi nhận “người dùng đã chạm khóa”.
- Giữ quyền quản lý authenticator và recovery ở mức chặt chẽ tương ứng rủi ro.
- Yêu cầu xác thực lại khi thay yếu tố, cấp quyền, đổi thông tin nhạy cảm hoặc phát hiện ngữ cảnh bất thường.
- Thu hồi session/token kịp thời khi có tín hiệu chiếm tài khoản hoặc thiết bị.

### 15.3. Bảo vệ tác vụ nhạy cảm

Đối với giao dịch quan trọng, cần phân biệt **xác thực đăng nhập** và **xác nhận hành động**.

Ví dụ người dùng đã đăng nhập bằng MFA nhưng muốn chuyển khoản hoặc cấp quyền quản trị. Chỉ bắt nhập một OTP chung không bảo đảm người dùng **đã xác nhận đúng người nhận, số tiền hoặc quyền được cấp**. Một cơ chế xác nhận giao dịch tốt cần gắn bằng chứng với các trường quan trọng và có đường hiển thị/kiểm chứng đáng tin cậy theo threat model.

## 16. Khi cần xác nhận giao dịch độc lập

Giả sử máy tính truy cập ứng dụng có thể bị mã độc thay đổi nội dung biểu mẫu. Người dùng nhìn thấy “Chuyển 100 đơn vị cho A”, trong khi yêu cầu gửi đi chứa người nhận B. Nếu thông báo xác nhận ở thiết bị thứ hai chỉ nói “Approve login”, nó **không cung cấp đủ bối cảnh** để xác minh giao dịch.

Quy trình được thiết kế tốt hơn có thể:

1. Dịch vụ tạo **thử thách ràng buộc với giao dịch cụ thể**.
2. Kênh xác nhận đáng tin hiển thị **người nhận, giá trị, loại hành động**.
3. Người dùng xác nhận thông tin khớp với ý định của mình.
4. Bên xác minh kiểm tra bằng chứng gắn với **đúng dữ liệu giao dịch**, còn hiệu lực và không bị phát lại.

Tuy nhiên, ngay cả “xác nhận qua thiết bị thứ hai” cũng yếu nếu **cả hai giao diện hiển thị đều bị kiểm soát** hoặc người dùng không kiểm tra chi tiết. Đây là chỗ cần nêu rõ **ranh giới tin cậy của màn hình xác nhận**, không chỉ tuyên bố có out-of-band approval.

## 17. Phát hiện sớm: tín hiệu cần theo dõi

Một số chỉ báo **không tự chứng minh đã có mã độc**, nhưng đáng đưa vào điều tra khi xuất hiện cùng ngữ cảnh phù hợp:

| Tín hiệu | Có thể phản ánh | Cần đối chiếu |
| --- | --- | --- |
| Nhiều yêu cầu MFA/push bất thường | Password bị lộ, push fatigue, thử đăng nhập trái phép | IP/thiết bị/ngữ cảnh và lịch sử yêu cầu |
| Một phiên mới xuất hiện không phù hợp lịch sử | Tài khoản/phiên có thể bị dùng trái phép | Phương thức login, thiết bị, nguồn mạng |
| Thêm hoặc thu hồi authenticator ngoài ý muốn | Chiếm account management/recovery | Người thực hiện, xác thực lại, kênh thông báo |
| Bất thường trên endpoint | Ứng dụng/quyền truy cập lạ, hành vi mã độc | Telemetry từ giải pháp bảo vệ và điều tra thiết bị |
| Đăng nhập MFA thành công rồi thao tác trái quy luật | Lạm dụng phiên hoặc tài khoản | Lịch sử hành vi, quyền, tác vụ nhạy cảm |
| Nhiều mã OTP sai hoặc thời gian lệch bất thường | Thử mã, đồng hồ sai, đồng bộ hoặc người dùng nhầm | Rate limiting, vận hành và chỉ báo khác |
| Recovery codes được dùng bất ngờ | Mất authenticator hoặc kênh recovery bị lạm dụng | Danh tính người yêu cầu, nguồn tạo phiên mới |

Nên giữ log **đủ để điều tra** nhưng không ghi seed OTP, private key, mã đang có hiệu lực, toàn bộ session token hoặc dữ liệu cá nhân không cần thiết. Quyền truy cập và thời gian lưu log phải tương ứng chính sách bảo mật/quyền riêng tư.

## 18. Runbook ứng cứu khi nghi endpoint đã bị mã độc chiếm

Mục tiêu là **cắt đường truy cập trái phép, bảo vệ bằng chứng, khôi phục danh tính và thiết bị** theo quy trình của tổ chức.

### Giai đoạn 1 — Khoanh vùng an toàn

1. Ghi nhận thời điểm, tài khoản, thiết bị và hành vi bất thường đã quan sát.
2. Sử dụng **một thiết bị/kênh quản trị đáng tin** để thực hiện thay đổi tài khoản; không tiếp tục nhập bí mật nhạy cảm trên thiết bị nghi bị chiếm.
3. Phối hợp nhóm bảo mật/IT để cô lập hoặc xử lý thiết bị theo mức độ sự cố, tránh xóa chứng cứ không chủ đích.
4. Đánh giá quyền truy cập dữ liệu/tác vụ quan trọng có thể đã bị ảnh hưởng.

### Giai đoạn 2 — Thu hồi quyền truy cập

5. Thu hồi các **phiên/token** liên quan theo khả năng hệ thống; kiểm tra trạng thái thiết bị được tin cậy.
6. Đổi mật khẩu và thu hồi/đăng ký lại **seed hoặc authenticator bị nghi có thể sao chép** theo quy trình xác minh người dùng phù hợp.
7. Kiểm tra danh sách authenticator, phương thức khôi phục và quyền được cấp; thu hồi những mục bất thường.
8. Nếu có giao dịch hoặc quyền quan trọng đã bị thay đổi, xử lý theo runbook nghiệp vụ và quy trình ứng cứu riêng.

### Giai đoạn 3 — Phục hồi và xác minh

9. Khôi phục hoặc thay thiết bị theo hướng dẫn bảo mật; không dựa vào giả định phần mềm độc hại đã biến mất chỉ vì đổi mật khẩu.
10. Chỉ đăng ký bộ xác thực mới từ **thiết bị và kênh đã được xác minh an toàn**.
11. Xác thực lại hoạt động tài khoản, phiên, MFA, recovery và giám sát chỉ báo tái diễn.
12. Ghi bằng chứng, quyết định xử lý, người phê duyệt, rủi ro còn lại và bài học cải tiến.

**Phân biệt loại bí mật:** nếu mã độc chỉ quan sát một mã OTP đã hết hiệu lực, phương án xử lý có thể khác với trường hợp **seed TOTP đã bị lộ**. Nếu nghi private key không cho xuất bị lạm dụng nhưng không bị sao chép, vẫn cần đánh giá thiết bị, phiên và quyền sử dụng credential; không suy kết luận chỉ từ một log đăng nhập thành công.

## 19. Diễn tập an toàn không cần chạy mã độc thật

Một cuộc diễn tập bàn (*tabletop exercise*) có thể kiểm thử thiết kế MFA bằng **hồ sơ giả định, tài khoản thử nghiệm và log tổng hợp**, không tạo hoặc phát tán mã độc.

### 19.1. Tình huống A — Mật khẩu và seed cùng kho

**Giả định:** nhân viên lưu mật khẩu và seed TOTP của một tài khoản test trong cùng kho bí mật. Một sự cố khiến kho đó có nguy cơ bị truy cập trái phép.

Yêu cầu nhóm học viên trả lời:

- Đây có còn là hai nhóm yếu tố trên sơ đồ đăng nhập không?
- Ranh giới bảo vệ chung là gì?
- Việc chỉ đổi mật khẩu có đủ không?
- Cần thu hồi phiên, seed và phương thức recovery nào?
- Log nào giúp xác định có đăng ký authenticator mới bất thường?

**Kết luận mong đợi:** MFA có thể vẫn tồn tại theo phân loại, nhưng rủi ro bị chiếm **đồng thời** tăng; nếu nghi lộ seed, phải thu hồi/tái đăng ký đúng cách, không chỉ đổi mật khẩu.

### 19.2. Tình huống B — Khóa FIDO, nhưng phiên bị lạm dụng

**Giả định:** nhân viên đã đăng nhập thành công bằng khóa bảo mật có UV, rồi phát hiện một hành động nhạy cảm không do mình thực hiện trong cùng phiên.

Câu hỏi:

- Có đủ bằng chứng để kết luận private key FIDO bị sao chép không?
- Những nhánh threat model nào giải thích được sự cố?
- Làm thế nào thu hồi phiên và bảo vệ thao tác nhạy cảm tiếp theo?
- Nên kiểm tra thiết bị, ứng dụng, session events và quyền tài khoản ở đâu?

**Kết luận mong đợi:** cần điều tra **lạm dụng phiên hoặc endpoint** trước khi khẳng định thuật toán/chìa khóa FIDO bị phá. MFA mạnh ở login không tự bảo đảm toàn bộ phiên an toàn.

### 19.3. Tình huống C — Push trên thiết bị riêng

**Giả định:** người dùng nhận một thông báo push không rõ nguồn gốc trên điện thoại, trong khi máy tính đang sử dụng có dấu hiệu bị can thiệp giao diện.

Câu hỏi:

- Những thông tin nào người dùng cần kiểm tra trước khi chấp thuận?
- Number matching giúp gì, và khi nào chưa đủ?
- Nếu push chỉ ghi “Approve”, liệu có xác nhận đúng một giao dịch nhạy cảm không?
- Hệ thống cần ghi nhận, giới hạn số lần gửi và cảnh báo thế nào?

**Kết luận mong đợi:** không chấp thuận yêu cầu không chủ ý; giảm push fatigue và yêu cầu **bằng chứng gắn với đúng ngữ cảnh** cho thao tác rủi ro.

## 20. Checklist đánh giá MFA trước nguy cơ mã độc

### A. Yếu tố và vị trí bí mật

- [ ] Xác định từng yếu tố và bộ xác thực thật sự được verifier kiểm tra.
- [ ] Liệt kê thiết bị, ứng dụng, kho bí mật và tài khoản đồng bộ liên quan.
- [ ] Xác định seed/khóa có thể xuất, sao chép hoặc đồng bộ theo cơ chế nào.
- [ ] Kiểm tra nguy cơ một điểm xâm nhập làm lộ cả mật khẩu và yếu tố thứ hai.

### B. Bảo vệ thiết bị và sử dụng authenticator

- [ ] Mô tả năng lực mã độc trong threat model thay vì giả định “toàn quyền”.
- [ ] Có biện pháp bảo vệ/giám sát thiết bị tương ứng mức độ rủi ro.
- [ ] Khi sử dụng private key, biết khóa có được bảo vệ, yêu cầu UP/UV thế nào.
- [ ] Không dựa vào kết luận “private key không xuất được” để bỏ qua bảo vệ phiên.

### C. Luồng đăng nhập và thao tác

- [ ] Xác minh challenge, RP/origin hoặc ngữ cảnh theo giao thức đang dùng.
- [ ] Chống đoán, phát lại và lạm dụng yêu cầu MFA theo cơ chế phù hợp.
- [ ] Có cơ chế chống phishing đáp ứng rủi ro của tài khoản.
- [ ] Tác vụ nhạy cảm có step-up/transaction binding khi cần.
- [ ] Phiên/token có thời hạn, quyền thu hồi và giám sát phù hợp.

### D. Vòng đời và ứng cứu

- [ ] Đăng ký/thay authenticator có bước xác thực lại an toàn.
- [ ] Recovery, mã dự phòng và helpdesk không trở thành đường bypass dễ hơn đăng nhập.
- [ ] Có cảnh báo khi thêm/xóa yếu tố và khi phiên bất thường xuất hiện.
- [ ] Có runbook dùng thiết bị sạch, thu hồi phiên và tái đăng ký khi cần.
- [ ] Có diễn tập định kỳ bằng môi trường/tình huống hợp lệ, không dùng mã độc thật.

## 21. Câu hỏi tự kiểm tra

**Hỏi:** Mật khẩu và TOTP ở cùng điện thoại có tự động không còn là MFA không?

**Đáp:** Không. Chúng có thể thuộc hai nhóm yếu tố khác nhau. Tuy nhiên, phải đánh giá liệu một lần chiếm thiết bị/kho bí mật có thể làm lộ hoặc lạm dụng cả hai, và biện pháp bảo vệ tương ứng.

**Hỏi:** Mã độc trên máy tính có mặc nhiên lấy được private key từ khóa bảo mật phần cứng không?

**Đáp:** Không. Khả năng xuất khóa phụ thuộc bộ xác thực và cơ chế bảo vệ. Nhưng mã độc vẫn có thể lợi dụng **phiên đã xác thực**, giao diện hoặc những đường sử dụng credential mà policy cho phép.

**Hỏi:** Vì sao “dùng hai thiết bị” chưa đủ chứng minh độc lập hoàn toàn?

**Đáp:** Hai thiết bị có thể dùng chung kho đồng bộ, recovery path, cách chuyển tiếp mã hoặc cùng bị điều khiển. Thêm nữa, một phiên trên máy tính đã bị chiếm có thể bị lạm dụng sau khi MFA được xác minh.

**Hỏi:** OTP còn hạn ngắn có ngăn phishing chuyển tiếp ngay không?

**Đáp:** Không chắc. Mã có thể được sử dụng khi vẫn còn hiệu lực. Xác thực mật mã ràng buộc với đúng dịch vụ/origin giúp chống nhiều kiểu phishing này tốt hơn.

**Hỏi:** Điều gì khác nhau giữa mất seed OTP và chiếm một session token?

**Đáp:** Seed có thể cho phép tạo những mã OTP hợp lệ trong tương lai đến khi bị thu hồi. Session token cho quyền truy cập trong phạm vi/thời gian của phiên hiện có; xử lý thường cần thu hồi phiên và xác minh điều kiện xâm nhập, đồng thời xem có lộ thêm bí mật không.

**Hỏi:** WebAuthn có UV có loại bỏ mọi nguy cơ từ thiết bị nhiễm mã độc không?

**Đáp:** Không. UV nâng mức kiểm soát khi dùng authenticator, nhưng thiết bị và phiên ứng dụng vẫn có thể là mục tiêu. Cần bảo vệ endpoint, recovery và các thao tác sau đăng nhập.

**Hỏi:** Vì sao cần threat model cho việc thay yếu tố và recovery?

**Đáp:** Vì kẻ tấn công có thể đăng ký authenticator mới hoặc xóa MFA qua đường yếu mà không cần phá yếu tố ban đầu. Đây là đường đi vòng quan trọng của toàn bộ hệ thống xác thực.

**Hỏi:** Khi nghi thiết bị có mã độc, có nên chỉ đổi mật khẩu ngay trên thiết bị đó không?

**Đáp:** Không nên dựa vào thiết bị đang nghi bị kiểm soát để nhập bí mật mới. Cần theo quy trình ứng cứu, ưu tiên kênh/thiết bị đáng tin, thu hồi phiên và kiểm tra các authenticator hoặc secret có thể bị ảnh hưởng.

## 22. Tổng kết

**Mã độc trên thiết bị đe dọa tính độc lập thực tế của MFA theo nhiều cách khác nhau.** Nó có thể:

1. Làm lộ đồng thời nhiều bí mật nếu chúng nằm trong cùng vùng có thể truy cập.
2. Lạm dụng quyền dùng bộ xác thực mà không nhất thiết trích xuất được khóa.
3. Tác động giao diện khiến người dùng chuyển tiếp mã hoặc chấp thuận sai ngữ cảnh.
4. Tận dụng **phiên đã được MFA xác thực**, bỏ qua nhu cầu vượt lại từng yếu tố.
5. Khai thác đường thay authenticator hoặc khôi phục yếu.

**Ghi nhớ:** **MFA không thay thế bảo vệ endpoint và session.** Hãy phân biệt nhóm yếu tố với ranh giới tin cậy thực tế, mô tả chính xác quyền của mã độc, bảo vệ bí mật/khóa, ưu tiên cơ chế kháng phishing khi phù hợp, bảo vệ tác vụ sau đăng nhập và diễn tập ứng cứu. Mục tiêu không phải chứng minh “mã độc khiến mọi MFA vô dụng”, mà là biết **lớp nào vẫn chống chịu được, lớp nào có thể bị vượt và cần bổ sung kiểm soát ở đâu**.
