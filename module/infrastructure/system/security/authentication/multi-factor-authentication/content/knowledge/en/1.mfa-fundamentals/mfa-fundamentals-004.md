# Yếu tố kiến thức, sở hữu và sinh trắc học

**Xác thực đa yếu tố (Multi-Factor Authentication – MFA)** là cách kiểm tra danh tính người dùng bằng **ít nhất hai yếu tố thuộc những nhóm khác nhau**. Ba nhóm nền tảng thường gặp là **yếu tố kiến thức** (*something you know*), **yếu tố sở hữu** (*something you have*) và **yếu tố đặc điểm vốn có hay sinh trắc học** (*something you are*).

Hiểu đúng ba nhóm này quan trọng hơn việc đếm số màn hình đăng nhập. Một người có thể nhập hai mật khẩu liên tiếp nhưng vẫn chỉ dùng **một loại yếu tố**. Ngược lại, một thiết bị duy nhất có thể kết hợp **khóa mật mã được bảo vệ trên thiết bị** và **xác minh bằng PIN hoặc sinh trắc học** để đáp ứng một phương án xác thực nhiều yếu tố, tùy thiết kế và chính sách của hệ thống.

Bài thuộc chương **Nền tảng xác thực đa yếu tố** của module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, tập trung vào **bản chất xác thực đa yếu tố và các yếu tố liên quan**. Đây là kiến thức **an toàn thông tin tổng quát**, áp dụng cho tài khoản cá nhân, dịch vụ trực tuyến, thiết bị, doanh nghiệp và hệ thống định danh; **không phụ thuộc vào một ngôn ngữ lập trình, framework hay nền tảng công nghệ cụ thể**.

Sau bài này, người học có thể:

1. Phân loại đúng yếu tố kiến thức, sở hữu và sinh trắc học, kể cả các tình huống dễ gây nhầm lẫn.
2. Giải thích vì sao **hai bước đăng nhập** chưa chắc là **hai yếu tố độc lập**.
3. Phân tích lợi ích, điểm yếu và các kiểu tấn công đối với mật khẩu, OTP, thiết bị bảo mật và sinh trắc học.
4. Hiểu cách **passkey/WebAuthn** có thể kết hợp sở hữu với xác minh người dùng cục bộ và vì sao nó khác mã OTP.
5. Đề xuất cách **đăng ký, thay thế, khôi phục và thu hồi** yếu tố để không tạo đường vòng yếu hơn MFA.
6. Đánh giá một phương án MFA theo khả năng chống phishing, rủi ro mất thiết bị, quyền riêng tư và khả năng tiếp cận.

## 1. Ba yếu tố là ba loại bằng chứng khác nhau

Nguyên tắc của MFA là kết hợp **những dạng bằng chứng khó bị chiếm đoạt cùng một cách**, không đơn thuần thêm thao tác.

| Nhóm yếu tố | Câu hỏi cốt lõi | Ví dụ | Rủi ro điển hình |
| --- | --- | --- | --- |
| **Kiến thức** (*knowledge*) | Người dùng **biết điều gì**? | Mật khẩu, passphrase, mã PIN, câu trả lời bí mật | Đoán, lộ qua phishing, tái sử dụng, ghi lại |
| **Sở hữu** (*possession*) | Người dùng **kiểm soát vật hoặc phương tiện nào**? | Khóa bảo mật FIDO, smart card, thiết bị giữ khóa bí mật, ứng dụng tạo OTP | Mất/cướp thiết bị, sao chép secret, chiếm SIM, đánh cắp phiên |
| **Sinh trắc học/đặc điểm vốn có** (*inherence*) | Người dùng **có đặc điểm cơ thể hay sinh học nào**? | Vân tay, khuôn mặt, mống mắt; một số hệ thống dùng giọng nói | Giả mạo mẫu, sai nhận diện, lộ dữ liệu sinh trắc, cưỡng ép |

Ba nhóm có ý nghĩa **phân loại yếu tố**. Mỗi nhóm không mặc nhiên mạnh hơn nhóm khác trong mọi tình huống. Ví dụ, một ứng dụng tạo OTP lưu secret trên điện thoại yếu về chống phishing hơn một khóa bảo mật có xác thực nguồn gốc trang web, dù cả hai đều thuộc nhóm sở hữu.

### Ví dụ phân biệt nhanh

- **Mật khẩu + câu hỏi bí mật:** hai thông tin cần nhớ nhưng **cùng nhóm kiến thức**.
- **Mật khẩu + mã OTP từ ứng dụng trên điện thoại:** thường là **kiến thức + sở hữu**, nếu ứng dụng và secret được ràng buộc, quản lý độc lập phù hợp.
- **Mật khẩu + SMS OTP:** thường được trình bày là hai yếu tố, nhưng yếu tố sở hữu qua số điện thoại có rủi ro **SIM swap** và chuyển hướng tin nhắn.
- **Khóa bảo mật vật lý + PIN để mở khóa:** có thể kết hợp **sở hữu + kiến thức**, tùy authenticator và cách giao thức xác minh.
- **Thiết bị có passkey + vân tay xác minh tại thiết bị:** có thể kết hợp **sở hữu + sinh trắc học** trong một quá trình mật mã đa yếu tố.
- **Nhận diện khuôn mặt hai lần liên tiếp:** vẫn chỉ là **một nhóm yếu tố**.

Một yếu tố có giá trị khi hệ thống **thực sự xác minh bằng chứng** và biết bằng chứng đó gắn với danh tính đã đăng ký, chứ không chỉ yêu cầu người dùng thực hiện một thao tác.

## 2. Phân biệt định danh, xác thực, yếu tố và phương tiện xác thực

Các thuật ngữ thường bị dùng thay nhau nhưng phục vụ mục đích khác nhau:

| Thuật ngữ | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Định danh (identification)** | Người đang yêu cầu truy cập tuyên bố mình là ai? | Tên đăng nhập, email, mã nhân viên |
| **Xác thực (authentication)** | Có bằng chứng đáng tin rằng người đó kiểm soát danh tính này không? | Xác minh mật khẩu, OTP hoặc chữ ký khóa |
| **Yếu tố xác thực (authentication factor)** | Bằng chứng thuộc nhóm kiến thức, sở hữu hay sinh trắc học? | Biết PIN, giữ khóa bảo mật, khớp vân tay |
| **Authenticator / phương tiện xác thực** | Thiết bị, phần mềm hoặc cơ chế cụ thể giúp chứng minh yếu tố | Ứng dụng OTP, khóa FIDO, thiết bị lưu passkey |
| **Phân quyền (authorization)** | Danh tính đã xác thực được phép làm gì? | Đọc dữ liệu, phê duyệt giao dịch, quản trị |
| **Phiên đăng nhập (session)** | Làm sao hệ thống duy trì việc xác thực qua nhiều yêu cầu? | Cookie phiên hoặc token có thời hạn |

**Tên đăng nhập không phải yếu tố xác thực.** Biết email của một người không chứng minh đang là người đó. CAPTCHA cũng không phải yếu tố MFA: nó có thể giảm hoạt động tự động nhưng không chứng minh quyền sở hữu tài khoản.

**Một bước xác thực** là một tương tác trong quy trình; **một yếu tố xác thực** là loại bằng chứng. Không thể kết luận có MFA chỉ vì người dùng đã trải qua hai màn hình.

### Sơ đồ tư duy

~~~mermaid
flowchart TD
    A[Người dùng khai báo danh tính] --> B[Hệ thống yêu cầu bằng chứng]
    B --> C{Bằng chứng thuộc nhóm nào?}
    C --> D[Kiến thức]
    C --> E[Sở hữu]
    C --> F[Sinh trắc học]
    D --> G[Đánh giá độc lập, độ tin cậy và ràng buộc]
    E --> G
    F --> G
    G --> H{Đáp ứng chính sách MFA?}
    H -- Có --> I[Tạo phiên với quyền phù hợp]
    H -- Không --> J[Yêu cầu yếu tố khác hoặc từ chối]
~~~

Sơ đồ chỉ mô tả **logic đánh giá**. Hệ thống thực tế còn cần chính sách rủi ro, giới hạn thử, giám sát đăng nhập bất thường và bảo vệ phiên sau xác thực.

## 3. Yếu tố kiến thức: điều người dùng biết

Yếu tố kiến thức là bí mật hoặc thông tin mà người dùng cần biết để xác thực. Các ví dụ quen thuộc nhất:

- **Mật khẩu:** một chuỗi bí mật được đăng ký với tài khoản.
- **Passphrase:** cụm từ dài, thường dễ nhớ hơn một chuỗi ký tự ngẫu nhiên nếu được tạo đúng cách.
- **PIN:** mã ngắn dùng mở khóa thẻ, thiết bị hoặc authenticator.
- **Câu trả lời câu hỏi bảo mật:** về mặt phân loại là kiến thức, nhưng thường **không đủ mạnh** do dễ đoán, dễ tìm hoặc không thể giữ bí mật lâu dài.

### Ưu điểm

- Ít yêu cầu phần cứng chuyên biệt.
- Có thể thay đổi hoặc đặt lại theo quy trình kiểm soát.
- Dễ triển khai ở nhiều loại dịch vụ.
- Có thể là yếu tố bổ sung khi kết hợp authenticator sở hữu đáng tin.

### Hạn chế

- Người dùng có thể chọn bí mật yếu hoặc dùng lại ở nhiều nơi.
- Mật khẩu có thể bị thu thập qua website giả, email phishing, phần mềm độc hại hoặc rò rỉ dữ liệu.
- Khi được nhập trên thiết bị không đáng tin, bí mật có thể bị ghi lại.
- Các bí mật có thể bị lộ do chia sẻ, chụp ảnh, lưu trong ghi chú không bảo vệ hoặc bị quan sát khi nhập.

**Hai mật khẩu không tạo hai nhóm yếu tố.** Tương tự, mật khẩu cộng PIN do người dùng nhớ vẫn thuộc nhóm kiến thức nếu không có bằng chứng sở hữu độc lập.

### PIN có luôn là mật khẩu thứ hai không?

Không. **PIN của thiết bị hoặc khóa bảo mật** thường chỉ được kiểm tra **cục bộ để mở quyền sử dụng một khóa mật mã**. Dịch vụ trực tuyến có thể chỉ nhận một **cryptographic assertion** được ký bởi khóa đã đăng ký, không nhận PIN. Trong thiết kế phù hợp, PIN vừa chứng minh kiến thức với authenticator, vừa cho phép thiết bị chứng minh sở hữu khóa.

Ngược lại, nếu một website đơn thuần hỏi mật khẩu rồi hỏi một PIN tĩnh khác được lưu ở máy chủ, cả hai vẫn chủ yếu là **thông tin kiến thức**.

## 4. Thiết kế và vận hành yếu tố kiến thức an toàn

Mật khẩu không tự trở nên an toàn vì có một yếu tố khác đứng sau. Một phương án MFA tốt vẫn cần bảo vệ yếu tố kiến thức:

1. **Khuyến khích bí mật dài và khó đoán**, phù hợp chính sách của hệ thống.
2. **Chặn mật khẩu phổ biến hoặc đã lộ** bằng cơ chế kiểm tra được bảo vệ.
3. **Cho phép sử dụng trình quản lý mật khẩu** và hỗ trợ điền tự động an toàn khi phù hợp.
4. **Giới hạn tốc độ thử và chống đoán mật khẩu**, không dựa hoàn toàn vào yêu cầu ký tự phức tạp.
5. **Không gửi mật khẩu qua email, chat hoặc log**; không hiển thị lại trong kết quả hỗ trợ.
6. **Không yêu cầu đổi mật khẩu định kỳ vô cớ** nếu không có dấu hiệu rủi ro hoặc chính sách bắt buộc đã được đánh giá.
7. **Bảo vệ bước đặt lại mật khẩu** vì kẻ tấn công có thể bỏ qua quy trình đăng nhập thông thường bằng đường reset yếu.

**Câu hỏi như “tên thú cưng”, “trường học đầu tiên”** thường không phù hợp làm lớp bảo vệ mạnh: thông tin có thể xuất hiện trên mạng xã hội, bị người quen biết hoặc đoán qua nghiên cứu mục tiêu. Nếu được dùng cho hỗ trợ tài khoản, cần xem chúng là nguồn tín hiệu rất yếu, không thay thế yếu tố độc lập.

### Tình huống minh họa

Người dùng sử dụng cùng một mật khẩu tại dịch vụ A và B. Dịch vụ A bị lộ cơ sở dữ liệu, kẻ tấn công thử mật khẩu ở B. Nếu B chỉ dùng mật khẩu, tài khoản dễ bị chiếm. Nếu B yêu cầu thêm yếu tố sở hữu độc lập, việc biết mật khẩu **chưa đủ** để hoàn tất đăng nhập; đó là lợi ích thực tế của MFA.

Tuy nhiên, nếu B có quy trình **“quên mật khẩu” tự bỏ qua MFA** chỉ bằng một email dễ bị chiếm, lợi ích có thể bị triệt tiêu. Vì vậy, sự an toàn còn phụ thuộc vào **vòng đời tài khoản và khôi phục**, không chỉ màn hình đăng nhập.

## 5. Yếu tố sở hữu: điều người dùng kiểm soát

Yếu tố sở hữu dựa trên khả năng người dùng **giữ và sử dụng một thiết bị, vật mang bí mật hoặc khóa mật mã** đã được liên kết với tài khoản. Ví dụ:

| Phương tiện | Bằng chứng thường dùng | Lưu ý quan trọng |
| --- | --- | --- |
| **Khóa bảo mật FIDO2/WebAuthn** | Ký challenge bằng khóa riêng đã đăng ký | Khả năng chống phishing tốt khi dùng đúng giao thức và nguồn gốc website |
| **Smart card / thẻ mật mã** | Truy cập khóa/chứng chỉ được bảo vệ | Cần quản lý cấp phát, PIN, reader, thu hồi |
| **Ứng dụng tạo TOTP** | Mã dựa trên bí mật đã đăng ký và thời gian | Mã có thể bị nhập vào trang giả để chuyển tiếp |
| **Thiết bị/token HOTP** | Mã dùng bộ đếm và bí mật đã đăng ký | Cần đồng bộ bộ đếm, giới hạn thử |
| **Ứng dụng nhận push** | Phản hồi challenge trên thiết bị đã đăng ký | Cần chống nhấn chấp nhận mù quáng và push fatigue |
| **Điện thoại nhận SMS OTP** | Có khả năng nhận tin nhắn tại số đăng ký | Dễ bị ảnh hưởng bởi chiếm SIM, chuyển hướng và hạ tầng viễn thông |
| **Thiết bị có khóa mật mã bảo vệ phần cứng** | Thực hiện phép ký/chứng minh kiểm soát khóa | Cần hiểu thiết bị-bound, backup/sync và chính sách mở khóa |

Điện thoại **không tự động** là yếu tố sở hữu chỉ vì người dùng đang cầm nó. Hệ thống phải có cách **xác minh thiết bị hoặc bí mật/khóa gắn với thiết bị đã đăng ký**, đồng thời kiểm soát nguy cơ sao chép hoặc chuyển quyền.

### Sở hữu có nghĩa là không thể sao chép?

Không phải lúc nào cũng vậy. **Bí mật TOTP** có thể được sao lưu hoặc nhập vào nhiều thiết bị. Nếu bí mật bị sao chép, kẻ tấn công có thể tạo cùng mã dù không cầm điện thoại của nạn nhân. Trong khi đó, khóa riêng được giữ trong phần cứng chống xuất khóa có thể khó sao chép hơn, nhưng **thiết bị bị đánh cắp** hoặc **quy trình khôi phục tài khoản yếu** vẫn là rủi ro.

Vì thế cần phân biệt:

- **Sở hữu một vật vật lý**.
- **Kiểm soát một bí mật có thể sao chép**.
- **Kiểm soát một khóa mật mã được thiết kế khó trích xuất**.

Các phương án đều được sử dụng để chứng minh possession, nhưng **mức bảo đảm không ngang nhau**.

## 6. OTP: cùng nhóm sở hữu nhưng khác cơ chế và mức bảo vệ

**One-Time Password (OTP)** là mã được dùng trong một lượt xác minh hoặc một cửa sổ thời gian/đếm nhất định, với quy tắc hết hạn và chống sử dụng lại.

### TOTP — dựa trên thời gian

**Time-based One-Time Password (TOTP)** thường được sinh từ một **shared secret** và đồng hồ. Khi người dùng đăng ký ứng dụng xác thực, dịch vụ và ứng dụng có cùng bí mật khởi tạo. Mỗi bên dùng bí mật đó với thời gian để tính mã.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng OTP
    participant S as Dịch vụ
    U->>S: Đăng ký yếu tố OTP
    S-->>A: Secret khởi tạo qua kênh đăng ký được bảo vệ
    Note over A,S: Hai phía giữ shared secret
    U->>A: Mở ứng dụng
    A-->>U: Hiển thị mã TOTP hiện tại
    U->>S: Nhập mã
    S->>S: Kiểm tra secret, thời gian, giới hạn thử
    S-->>U: Thành công hoặc từ chối
~~~

**TOTP không yêu cầu kết nối mạng để sinh mã** sau khi đã đăng ký, nhưng điện thoại và dịch vụ phải có đồng hồ đủ đồng bộ. Nếu quét mã QR đăng ký trên trang giả hoặc bí mật seed bị lộ, kẻ tấn công có thể tự tạo mã.

**Mã có thời hạn ngắn không đồng nghĩa chống phishing.** Kẻ tấn công có thể yêu cầu người dùng nhập mã vào trang giả và chuyển tiếp đến dịch vụ thật trong khoảng thời gian mã còn hợp lệ.

### HOTP — dựa trên bộ đếm

**HMAC-based One-Time Password (HOTP)** dựa vào shared secret và bộ đếm sự kiện. Bên xác thực cần theo dõi, đồng bộ hoặc cho phép một cửa sổ bộ đếm có giới hạn. TOTP có thể được xem là một phương án OTP dùng bộ đếm suy ra từ thời gian, nhưng **vận hành và điều kiện đồng bộ khác nhau**.

### SMS OTP — tiện lợi nhưng có rủi ro riêng

SMS OTP có thể giúp người dùng chưa có khóa bảo mật hoặc ứng dụng xác thực chuyên dụng. Nhưng SMS chịu các rủi ro:

- **SIM swap / port-out:** kẻ tấn công chiếm quyền nhận SMS theo số điện thoại.
- **Chuyển hướng hoặc đọc SMS:** do thiết bị/hạ tầng hoặc tính năng đồng bộ thông báo không được bảo vệ.
- **Phishing và mã bị chuyển tiếp:** người dùng tự nhập mã vào trang giả.
- **Thay đổi số điện thoại:** số có thể bị thu hồi, cấp lại hoặc không còn do người dùng kiểm soát.
- **Khả năng tiếp cận:** không phải lúc nào người dùng cũng có sóng, roaming hoặc số điện thoại ổn định.

SMS có thể **tốt hơn chỉ dùng mật khẩu trong nhiều tình huống**, nhưng không nên mặc định nó có độ bảo đảm tương đương khóa FIDO có xác thực nguồn gốc website.

### Email OTP có chắc là yếu tố độc lập?

Không. Một mã gửi tới email **không mặc nhiên chứng minh yếu tố sở hữu độc lập**. Nếu người dùng đăng nhập email bằng cùng mật khẩu, email đang mở trên cùng phiên hoặc kẻ tấn công đã chiếm mailbox, mã có thể bị đọc mà không cần một yếu tố mới. Cần đánh giá **bảo mật, phiên và sự độc lập của hộp thư**, thay vì chỉ vì có “mã thứ hai” mà kết luận là MFA mạnh.

## 7. Push approval và nguy cơ mệt mỏi xác thực

Một số dịch vụ gửi thông báo đến ứng dụng đã đăng ký: “Bạn có muốn chấp nhận đăng nhập này không?”. Push có thể tiện lợi, nhưng cũng có vấn đề:

- Kẻ tấn công đã biết mật khẩu có thể **gửi yêu cầu lặp lại** cho đến khi người dùng bấm nhầm.
- Người dùng có thể **chấp nhận** chỉ để tắt thông báo.
- Thông báo chỉ ghi “Approve/Deny” mà không có ngữ cảnh có thể khiến người dùng không biết yêu cầu phát sinh từ đâu.
- Thiết bị có thông báo hiện trên màn hình khóa có thể bị thao tác không đúng chủ thể, tùy cấu hình.

Các biện pháp tăng chất lượng:

1. **Number matching**: người dùng nhập hoặc chọn con số hiển thị tại phiên đăng nhập hợp lệ.
2. **Hiển thị ngữ cảnh**: ứng dụng, khu vực, thiết bị hoặc thời gian — và nhắc người dùng không chấp nhận nếu không khởi tạo.
3. **Giới hạn tần suất**, chống spam và phát hiện nhiều lần từ chối.
4. **Báo cáo đăng nhập đáng ngờ** ngay tại yêu cầu.
5. **Yêu cầu mở khóa thiết bị** hoặc xác minh người dùng cục bộ khi phù hợp.
6. **Ưu tiên xác thực chống phishing** cho tài khoản có rủi ro cao.

Number matching **giảm rủi ro push fatigue**, nhưng không đồng nghĩa mang khả năng chống phishing mạnh ngang WebAuthn. Kẻ tấn công đang điều khiển một phiên phishing có thể tìm cách hiển thị hoặc lừa người dùng xác nhận challenge thật.

## 8. Sinh trắc học: điều thuộc về con người

Yếu tố sinh trắc học dùng một **đặc điểm sinh học hoặc hành vi liên quan đến cơ thể** để so sánh với mẫu đã đăng ký. Các loại phổ biến:

| Loại | Cách nhận diện khái quát | Hạn chế cần cân nhắc |
| --- | --- | --- |
| **Vân tay** | So sánh đặc trưng vân tay được cảm biến ghi nhận | Tay ướt, trầy xước, giả mạo vật lý, sai kết quả |
| **Khuôn mặt** | Phân tích đặc trưng khuôn mặt qua camera/cảm biến | Ảnh/video/mặt nạ, ánh sáng, thay đổi ngoại hình |
| **Mống mắt** | So sánh cấu trúc mống mắt | Thiết bị chuyên dụng, điều kiện chụp, khả năng tiếp cận |
| **Giọng nói** | Phân tích đặc trưng giọng và cách phát âm | Ghi âm phát lại, giọng tổng hợp, tiếng ồn, bệnh lý |
| **Đặc trưng hành vi** | Nhịp gõ phím, tương tác hoặc chuyển động | Biến đổi theo ngữ cảnh, thường hợp làm tín hiệu rủi ro hơn là yếu tố chính |

Không phải mọi công nghệ “nhận diện người” đều đạt cùng mức độ tin cậy. Chất lượng cảm biến, cách xử lý dữ liệu, chống giả mạo và chính sách sai số quyết định mức bảo đảm.

### Sinh trắc học không phải bí mật theo nghĩa mật khẩu

Dấu vân tay có thể để lại trên đồ vật; khuôn mặt hiện diện ở nơi công cộng; giọng nói có thể được ghi âm. Vì vậy, **không thể xem đặc điểm sinh trắc như một chuỗi bí mật dễ thay đổi**.

Điểm mạnh của sinh trắc học là **gắn với người dùng và thuận tiện**. Điểm yếu là **khó thu hồi hoặc thay đổi** nếu dữ liệu mẫu bị lộ, có thể bị giả mạo và có nguy cơ xâm phạm quyền riêng tư.

Nhiều thiết kế an toàn dùng sinh trắc học **để mở khóa một authenticator hoặc khóa mật mã tại thiết bị**, thay vì gửi ảnh vân tay/khuôn mặt thô đến dịch vụ để làm bằng chứng đăng nhập từ xa.

## 9. Xác suất nhận diện, presentation attacks và khả năng sống

Sinh trắc học là **so khớp xác suất**, không phải kiểm tra chính xác từng bit như mật khẩu. Hai khái niệm cơ bản:

- **False Acceptance Rate (FAR):** tỷ lệ hệ thống chấp nhận nhầm người hoặc mẫu không hợp lệ trong những điều kiện đánh giá xác định.
- **False Rejection Rate (FRR):** tỷ lệ hệ thống từ chối nhầm người hợp lệ trong những điều kiện đánh giá xác định.

Thay đổi ngưỡng so khớp có thể làm **tăng tính nghiêm ngặt nhưng giảm sự thuận tiện**, hoặc ngược lại. Không nên so sánh các con số FAR/FRR từ hai sản phẩm khác nhau nếu điều kiện thử và cách đo không tương đương.

### Presentation attack

**Presentation attack** là cố gắng đưa một vật hoặc tín hiệu giả trước cảm biến để được chấp nhận, ví dụ:

- Dùng bản in/ảnh/video để đánh lừa hệ thống nhận diện khuôn mặt yếu.
- Dùng vật liệu mô phỏng đặc trưng vân tay.
- Phát lại âm thanh hoặc dùng giọng tổng hợp chống lại hệ thống giọng nói.
- Dùng phương tiện khác để đánh lừa cảm biến về sự hiện diện của người thật.

**Presentation Attack Detection (PAD)** và kiểm tra sống (*liveness detection*) là các biện pháp nhằm giảm nguy cơ này. Tuy nhiên, **không công nghệ nào được coi là miễn nhiễm với mọi kiểu giả mạo**. Cần kiểm tra khả năng chống giả mạo bằng dữ liệu kiểm định phù hợp với hoàn cảnh sử dụng.

### Sinh trắc học và nhóm người dùng đa dạng

Một cảm biến có thể hoạt động khác nhau theo ánh sáng, chất lượng ảnh, độ tuổi, điều kiện sức khỏe, nghề nghiệp hoặc các nhóm người dùng khác nhau. Thiết kế MFA phải có **phương án thay thế an toàn** cho người không thể hoặc không muốn sử dụng sinh trắc học, thay vì khóa họ khỏi dịch vụ.

## 10. Sinh trắc học cục bộ và xác thực từ xa không giống nhau

Một nhầm lẫn phổ biến là: “Người dùng mở điện thoại bằng vân tay, vậy máy chủ đã nhận được vân tay của họ”. Trong nhiều hệ thống hiện đại, điều này **không đúng**.

Một quy trình thường gặp:

1. Thiết bị đã có **authenticator** hoặc khóa riêng dùng xác thực với dịch vụ.
2. Người dùng chạm vân tay/nhận diện khuôn mặt/nhập PIN **trên thiết bị**.
3. Thiết bị xác minh người dùng cục bộ.
4. Nếu thành công, authenticator được phép dùng khóa riêng để ký một challenge gắn với dịch vụ.
5. Dịch vụ xác minh **chữ ký và thông tin xác thực của authenticator**, chứ không nhận ảnh vân tay hoặc dữ liệu khuôn mặt thô.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant D as Thiết bị / Authenticator
    participant S as Dịch vụ
    S->>D: Challenge và danh tính dịch vụ
    D->>U: Yêu cầu PIN hoặc sinh trắc học
    U->>D: Xác minh cục bộ
    D->>D: Nếu hợp lệ, cho phép dùng khóa riêng
    D-->>S: Phản hồi mật mã ký challenge
    S->>S: Kiểm tra chữ ký, nguồn gốc và chính sách
    S-->>U: Cấp hoặc từ chối phiên
~~~

Mô hình này giảm nhu cầu **tập trung dữ liệu sinh trắc học ở máy chủ** và có thể tăng khả năng chống phishing nếu giao thức hỗ trợ ràng buộc đúng nguồn gốc. Tuy vậy, hệ thống vẫn cần bảo vệ thiết bị, khóa mật mã, quy trình thêm thiết bị mới và thu hồi.

**Không suy diễn rằng mọi hệ thống dùng nhận diện khuôn mặt đều làm như trên.** Một dịch vụ có thể gửi ảnh/đặc trưng lên server để so sánh. Đó là mô hình xử lý dữ liệu khác, cần đánh giá thêm về quyền riêng tư, bản mẫu và chống giả mạo.

## 11. Hai bước, hai yếu tố và đa yếu tố: đừng đếm màn hình

**2FA (Two-Factor Authentication)** là trường hợp MFA dùng hai loại yếu tố. **MFA** có thể dùng hai hoặc nhiều loại, nhưng thường trọng tâm là **đủ loại bằng chứng độc lập**, không phải càng nhiều bước càng tốt.

| Quy trình | Phân loại | Vì sao |
| --- | --- | --- |
| Mật khẩu + mật khẩu thứ hai | **Không phải 2FA đúng nghĩa** | Cùng nhóm kiến thức |
| Mật khẩu + câu hỏi bí mật | **Không phải 2FA đúng nghĩa** | Cùng nhóm kiến thức |
| Mật khẩu + TOTP từ authenticator đã đăng ký | **Thường là 2FA** | Kiến thức + sở hữu |
| Mật khẩu + SMS OTP đến số đã đăng ký | **Thường được dùng làm 2FA, có điểm yếu** | Kiến thức + sở hữu số/thiết bị, phụ thuộc viễn thông |
| Mật khẩu + email OTP | **Chưa đủ để kết luận** | Hộp thư có thể không độc lập, phụ thuộc phiên/mật khẩu |
| Thẻ thông minh + PIN mở thẻ | **Có thể là 2FA** | Sở hữu thẻ + kiến thức PIN |
| Passkey với user verification bằng vân tay | **Có thể là xác thực nhiều yếu tố trong một authenticator** | Khóa mật mã + xác minh đặc điểm vốn có |
| Vân tay + nhận diện khuôn mặt | **Hai phép kiểm tra cùng nhóm** | Đều là sinh trắc học |
| Vị trí GPS + địa chỉ IP | **Tín hiệu ngữ cảnh, không tự là MFA** | Không trực tiếp chứng minh một trong ba nhóm độc lập |
| CAPTCHA + mật khẩu | **Không phải MFA** | CAPTCHA chống tự động hóa, không là yếu tố định danh |

Số bước **không tương đương số yếu tố**. Một số thiết kế **single-step MFA** diễn ra trong một thao tác trên authenticator nhưng ràng buộc nhiều yếu tố; ngược lại, hai màn hình liên tiếp vẫn có thể chỉ là một nhóm.

### Hai thiết bị có chắc là hai yếu tố?

Không. Nếu cả hai thiết bị chỉ chứng minh **sở hữu** và không có yếu tố khác, thì vẫn là **một loại yếu tố**. Dùng hai chìa khóa bảo mật có thể tăng dự phòng nhưng không tự tạo kiến thức hoặc sinh trắc học.

Ngược lại, một thiết bị duy nhất **có thể** kết hợp các loại bằng chứng. Điều quyết định là **cơ chế xác minh và ràng buộc**, không phải số lượng điện thoại hoặc USB.

## 12. Độc lập giữa các yếu tố: bản chất của MFA

Giả sử người dùng có mật khẩu và ứng dụng OTP. Nếu kẻ tấn công chỉ biết mật khẩu, họ vẫn cần kiểm soát OTP để đăng nhập. Đây là lợi ích của tính độc lập.

Nhưng tính độc lập có thể bị suy giảm:

- Cùng một thiết bị bị nhiễm mã độc có thể làm lộ mật khẩu, mã OTP và token phiên.
- Email để reset mật khẩu và tắt MFA có thể đang đăng nhập trên chính thiết bị bị chiếm.
- Bộ phận hỗ trợ có thể bỏ qua yếu tố thứ hai bằng cách tin một số thông tin cá nhân dễ tìm.
- Secret OTP có thể được đồng bộ không bảo vệ hoặc xuất sang một thiết bị không kiểm soát.
- Một phiên đăng nhập đã bị chiếm có thể được dùng ngay cả khi kẻ tấn công không biết đủ các yếu tố ban đầu.

### Đánh giá độc lập theo câu hỏi

1. Mỗi yếu tố bị đánh cắp bằng **cùng một sự cố** hay cần hai đường tấn công khác nhau?
2. Một yếu tố bị chiếm có thể **đặt lại yếu tố kia** mà không có bước bảo vệ thêm không?
3. Hai yếu tố có dựa vào **cùng một bí mật hoặc cùng một phiên** không?
4. Người dùng có thể phát hiện hoặc từ chối yêu cầu xác thực do kẻ khác khởi tạo không?
5. Nếu mất thiết bị, quy trình khôi phục có biến MFA thành xác thực một yếu tố không?
6. Bản chất yếu tố có được **giao thức và verifier chứng minh**, hay chỉ do giao diện tự gắn nhãn?

**Không có MFA nào loại bỏ tuyệt đối rủi ro chiếm tài khoản.** Nó nhằm giảm xác suất một sự cố đơn lẻ đủ để chiếm quyền và tăng khả năng phát hiện, ngăn chặn.

## 13. Passkey và khóa FIDO/WebAuthn nằm ở đâu trong ba nhóm?

**Passkey** là phương tiện đăng nhập dựa trên **mật mã khóa công khai**, thường dùng với FIDO2/WebAuthn. Dịch vụ lưu **khóa công khai**, còn authenticator kiểm soát **khóa riêng**. Khi đăng nhập, authenticator ký challenge gắn với dịch vụ; máy chủ kiểm tra chữ ký và thông tin liên quan.

Các điểm cần phân biệt:

- **Khóa riêng được kiểm soát bởi authenticator** chứng minh yếu tố **sở hữu** hoặc kiểm soát phương tiện xác thực.
- **PIN, vân tay hoặc khuôn mặt** có thể là bước **user verification (UV)** cục bộ nhằm cho phép sử dụng khóa.
- **User presence (UP)** như chạm khóa không nhất thiết tương đương user verification bằng kiến thức hoặc sinh trắc học.
- **WebAuthn/FIDO** ràng buộc xác thực với **nguồn gốc dịch vụ (origin/RP ID)**, giảm khả năng kẻ tấn công chuyển tiếp thông tin đăng nhập qua trang giả.
- **Passkey đồng bộ** qua hệ sinh thái thiết bị có mô hình bảo vệ và khôi phục khác **khóa chỉ tồn tại trên một thiết bị**; phải đánh giá cả tài khoản đồng bộ và cách thêm thiết bị mới.

### Passkey có tự động nghĩa là hai yếu tố?

**Không phải mọi trường hợp đều giống nhau.** Một authenticator chỉ yêu cầu chạm xác nhận sự hiện diện không nhất thiết chứng minh thêm kiến thức hoặc sinh trắc học. Trong khi đó, một authenticator có xác minh người dùng cục bộ phù hợp có thể kết hợp **sở hữu + PIN/sinh trắc học** thành xác thực nhiều yếu tố.

Cần dựa trên **chính sách của hệ thống, thông tin user verification và mức bảo đảm của authenticator**, không chỉ thấy chữ “passkey” là khẳng định MFA.

### Vân tay có được gửi tới website không?

Trong mô hình WebAuthn phổ biến, **không**. Website nhận kết quả mật mã, không nhận mẫu vân tay. Đây là lợi ích riêng tư quan trọng. Tuy nhiên, điều đó không có nghĩa mọi dịch vụ nhận diện sinh trắc trên internet đều được thiết kế theo WebAuthn.

## 14. MFA thông thường và MFA chống phishing

**Phishing** là lừa người dùng tiết lộ bí mật, mã xác thực hoặc chấp nhận một hành động do kẻ tấn công khởi xướng. Khả năng chống phishing phụ thuộc **giao thức**, không chỉ số yếu tố.

### Ví dụ OTP có thể bị chuyển tiếp

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Trang giả mạo
    participant S as Dịch vụ thật
    U->>P: Nhập tên và mật khẩu
    P->>S: Chuyển tiếp tên và mật khẩu
    S-->>P: Yêu cầu OTP
    P-->>U: Hiển thị yêu cầu nhập OTP
    U->>P: Nhập mã TOTP
    P->>S: Chuyển tiếp OTP còn hiệu lực
    S-->>P: Đăng nhập thành công nếu không có bảo vệ khác
~~~

Câu chuyện mô tả **rủi ro**: người dùng vẫn dùng hai yếu tố, nhưng có thể bị lừa đưa kết quả xác thực vào một phiên giả mạo. TOTP giảm khả năng dùng lại lâu dài nhưng **không tự đảm bảo gắn với website đúng**.

### Vì sao WebAuthn chống phishing tốt hơn?

Với WebAuthn, phản hồi mật mã gắn với **nguồn gốc website và challenge**. Một trang giả mạo ở origin khác không thể dễ dàng sử dụng xác thực như thể nó đến từ origin thật. Đây là đặc tính **phishing-resistant authentication**.

Tuy vậy, vẫn cần bảo vệ:

- Thiết bị bị xâm nhập hoặc thao tác bởi người không có quyền.
- Quy trình đăng ký thêm authenticator.
- Quy trình khôi phục tài khoản.
- Cookie/token phiên sau đăng nhập và quyền truy cập ứng dụng.
- Tấn công lừa đảo yêu cầu người dùng tự thực hiện thao tác hợp lệ, ví dụ chuyển tiền.

**Chống phishing không đồng nghĩa miễn nhiễm với mọi tấn công.** MFA bảo vệ bước xác thực, còn quản lý phiên và phê duyệt hành động nhạy cảm vẫn là những lớp riêng.

## 15. Sinh trắc học và quyền riêng tư: dữ liệu đặc biệt nhạy cảm

Dữ liệu sinh trắc học có thể nhận diện người và khó thay thế sau khi bị lộ. Một thiết kế tốt cần đặt câu hỏi:

| Vấn đề | Câu hỏi cần xác minh |
| --- | --- |
| **Mục đích** | Tại sao phải thu thập sinh trắc thay vì dùng yếu tố khác? |
| **Tối thiểu hóa** | Có thể xác minh cục bộ và chỉ gửi kết quả mật mã không? |
| **Lưu trữ** | Hệ thống lưu hình ảnh thô hay template đặc trưng? Có mã hóa và phân quyền không? |
| **Thời hạn** | Dữ liệu được giữ bao lâu, xóa khi nào? |
| **Đồng ý và lựa chọn** | Người dùng có được thông tin rõ ràng và có phương án thay thế không? |
| **Truy cập** | Ai có thể xem, trích xuất hoặc sử dụng mẫu? |
| **Chia sẻ** | Dữ liệu có được đưa cho bên thứ ba, dùng cho mục đích khác không? |
| **Sự cố** | Nếu mẫu bị lộ, cách hạn chế tác hại là gì khi người dùng không thể đổi khuôn mặt? |
| **Sai số** | Có kiểm định khả năng chấp nhận nhầm/từ chối nhầm và chống giả mạo không? |

**Biometric template** là biểu diễn đặc trưng dùng cho so khớp, không nhất thiết là ảnh thô; tuy nhiên **template vẫn có thể là dữ liệu nhạy cảm**, không phải tự động vô hại chỉ vì không nhìn như ảnh.

Ưu tiên **xử lý và bảo vệ trên thiết bị** khi thiết kế cho phép, nhưng cũng phải đánh giá kiến trúc cụ thể. Không thể khẳng định “dữ liệu không rời thiết bị” cho một sản phẩm nếu chưa xác minh hoạt động thực tế.

### Quyền thay đổi và xóa

Người dùng có thể thay mật khẩu, thu hồi khóa bảo mật và xóa authenticator đã đăng ký. Với vân tay/khuôn mặt, việc thay thế không đơn giản như vậy. Vì thế, khi nghi ngờ lộ dữ liệu sinh trắc, giải pháp thường liên quan đến **thay đổi cách sử dụng hoặc bảo vệ authenticator, thu hồi khóa/thiết bị liên quan và kiểm soát matcher**, chứ không thể “đổi vân tay” như đổi mật khẩu.

## 16. Vòng đời yếu tố: đăng ký, sử dụng, thay thế, thu hồi, khôi phục

Một hệ thống có thể xác thực mạnh khi đăng nhập nhưng vẫn bị chiếm nếu người khác dễ dàng **đăng ký yếu tố mới** hoặc **tắt MFA**.

~~~mermaid
flowchart LR
    A[Kiểm tra danh tính trước đăng ký] --> B[Ràng buộc authenticator với tài khoản]
    B --> C[Kiểm tra người dùng kiểm soát yếu tố]
    C --> D[Sử dụng khi đăng nhập]
    D --> E[Giám sát và quản lý thiết bị]
    E --> F{Mất, thay hoặc nghi bị chiếm?}
    F -- Không --> D
    F -- Có --> G[Thu hồi / thay thế / khôi phục an toàn]
    G --> B
~~~

### Đăng ký ban đầu

- Xác thực đủ tin cậy trước khi thêm yếu tố.
- Đảm bảo việc đăng ký diễn ra trên **đúng dịch vụ**, có kết nối an toàn.
- Kiểm tra người dùng **thực sự kiểm soát authenticator** mới, không chỉ nhập một số điện thoại/email không được xác minh.
- Cấp thông báo đăng ký mới qua kênh phù hợp, giúp phát hiện thêm yếu tố trái phép.
- Cho phép người dùng quản lý danh sách authenticator có tên/thiết bị/ngày thêm, không phơi bày bí mật.

### Thay đổi hoặc thu hồi

- Khi mất điện thoại/khóa bảo mật, **thu hồi authenticator bị mất** càng sớm càng tốt.
- Khi đổi số điện thoại, không coi việc nhận SMS ở số mới là đủ bằng chứng nếu tài khoản đang có dấu hiệu rủi ro.
- Khi thay sinh trắc trên thiết bị, xem xét chính sách khiến khóa/phiên yêu cầu xác minh lại.
- Nếu phát hiện đăng ký bất thường, kiểm tra cả **phiên đang hoạt động và cơ chế khôi phục**.
- Cân nhắc vô hiệu hóa phiên hoặc tăng mức xác thực sau thay đổi yếu tố quan trọng.

### Khôi phục tài khoản là tuyến phòng thủ trọng yếu

Các phương án thường dùng gồm:

- **Authenticator dự phòng** đã đăng ký từ trước.
- **Mã khôi phục một lần** được cấp và lưu riêng an toàn.
- **Quy trình phục hồi có xác minh danh tính đủ mạnh**, thời gian chờ hoặc phê duyệt bổ sung khi rủi ro cao.
- **Quy trình hỗ trợ được ghi nhận và kiểm toán**, không chỉ tin dữ liệu cá nhân dễ tìm.

Mã khôi phục là **phương tiện recovery nhạy cảm**, không được mặc định xem như yếu tố MFA độc lập hay thay thế mọi yêu cầu xác minh. Nếu ai có mã cũng có thể vô hiệu hóa MFA, mã đó cần được bảo vệ tương đương một chìa khóa vào tài khoản.

**Quy tắc cốt lõi:** một đường khôi phục yếu có thể làm mất toàn bộ lợi ích của MFA khi đăng nhập.

## 17. MFA theo mức rủi ro và xác thực tăng cường

Không phải tài khoản hoặc hành động nào cũng có cùng rủi ro. Có thể phân loại yêu cầu:

| Tình huống | Mục tiêu bảo vệ | Hướng lựa chọn |
| --- | --- | --- |
| Tài khoản cá nhân thông thường | Giảm chiếm tài khoản do mật khẩu lộ | MFA thuận tiện, khuyến khích phương án chống phishing khi có |
| Nhân sự có quyền truy cập dữ liệu nhạy cảm | Bảo vệ thông tin và phiên | Phương tiện mạnh, quản lý thiết bị và giám sát đăng nhập |
| Quản trị viên đặc quyền | Giảm phishing/chiếm quyền có tác động lớn | Ưu tiên xác thực chống phishing, kiểm soát recovery nghiêm ngặt |
| Giao dịch chuyển tiền hoặc đổi thông tin bảo mật | Chặn hành động trái phép sau khi đăng nhập | **Step-up** và ràng buộc với hành động/giao dịch |
| Thiết bị dùng chung hoặc kiosk | Hạn chế lộ phiên và chiếm thiết bị | Thiết kế đăng nhập/đăng xuất, xác thực phù hợp môi trường |
| Người dùng không có smartphone | Đảm bảo khả năng tiếp cận | Khóa phần cứng, phương án dự phòng an toàn phù hợp |

**Step-up authentication** là yêu cầu xác thực lại hoặc tăng độ bảo đảm trước hành động nhạy cảm. Ví dụ người dùng đã đăng nhập nhưng muốn thay đổi số điện thoại dùng nhận OTP; hệ thống có thể yêu cầu dùng authenticator đã đăng ký trước đó hoặc một phương pháp có độ tin cậy phù hợp.

Việc gửi thêm OTP ở thời điểm giao dịch **không đủ** nếu mã dễ bị chuyển tiếp và người dùng không được cho biết **mình đang xác nhận hành động nào**. Với giao dịch rủi ro cao, nên thiết kế **ràng buộc xác nhận vào nội dung giao dịch** khi công nghệ hỗ trợ.

### Các tín hiệu ngữ cảnh không tự trở thành yếu tố mới

IP, vị trí địa lý, trình duyệt, địa chỉ thiết bị, thời gian, tốc độ gõ hay lịch sử hoạt động có thể giúp tính điểm rủi ro. Chúng thường là **risk signals**, không tự chứng minh knowledge/possession/inherence.

**Xác thực thích ứng (adaptive authentication)** có thể dùng tín hiệu để yêu cầu thêm yếu tố khi rủi ro tăng, nhưng không nên gọi một lượt kiểm tra IP là “yếu tố thứ hai” nếu không có bằng chứng xác thực độc lập.

## 18. So sánh các tổ hợp theo mối đe dọa thực tế

Không có một phương thức tối ưu tuyệt đối cho mọi tổ chức. Bảng sau là **đánh giá định tính có điều kiện**, không phải điểm số chứng nhận của một sản phẩm:

| Tổ hợp | Nhóm yếu tố | Chống phishing | Đặc điểm cần lưu ý |
| --- | --- | --- | --- |
| Mật khẩu đơn | Kiến thức | Thấp | Một bí mật có thể bị lộ/tái sử dụng |
| Mật khẩu + câu hỏi bí mật | Kiến thức + kiến thức | Thấp | Không tăng đa dạng loại bằng chứng |
| Mật khẩu + SMS OTP | Kiến thức + sở hữu qua số/thiết bị | Hạn chế | SIM swap, phishing, khả năng nhận SMS |
| Mật khẩu + TOTP | Kiến thức + sở hữu authenticator | Hạn chế | Mã có thể bị chuyển tiếp trong thời gian hợp lệ |
| Mật khẩu + push có number matching | Kiến thức + sở hữu thiết bị | Cải thiện so với push đơn giản, không mặc nhiên chống phishing | Phải bảo vệ ứng dụng và chống nhấn nhầm |
| Mật khẩu + khóa FIDO | Kiến thức + sở hữu khóa | Mạnh đối với tấn công trang giả khi cấu hình đúng | Quản lý mất khóa, đăng ký và recovery |
| Khóa FIDO với PIN | Sở hữu + kiến thức cục bộ | Mạnh khi WebAuthn/FIDO ràng buộc origin đúng | PIN có thể được kiểm tra cục bộ, chính sách UV quan trọng |
| Passkey với sinh trắc cục bộ | Sở hữu + sinh trắc học | Mạnh khi dùng WebAuthn đúng cách | Không phải website nhận vân tay; đánh giá sync/recovery |
| Sinh trắc học từ xa đơn lẻ | Sinh trắc học | Tùy kiến trúc, không tự chống phishing | Dữ liệu, sai số, giả mạo, quyền riêng tư |

Một nhận định “mạnh” trong bảng **không có nghĩa miễn nhiễm**. Ví dụ, khóa FIDO bảo vệ tốt trước việc trang giả đánh cắp mật khẩu/OTP nhưng **không ngăn được hoàn toàn mã độc ở endpoint hoặc việc một phiên đã xác thực bị chiếm**.

## 19. Những tình huống dễ nhầm và cách phân tích

### Tình huống A — Hai bí mật nhưng vẫn một yếu tố

Người dùng nhập mật khẩu rồi trả lời tên trường tiểu học. Cả hai là **kiến thức**. Thêm câu hỏi làm tăng số bước nhưng không chống tốt kiểu tấn công dựa trên thu thập thông tin cá nhân. Nên thay yếu tố thứ hai bằng phương tiện sở hữu hoặc xác thực mật mã có user verification phù hợp.

### Tình huống B — Điện thoại bị chiếm quyền

Một người đăng nhập bằng mật khẩu và TOTP lưu trên điện thoại. Nếu thiết bị có mã độc đọc được trình quản lý mật khẩu, OTP và phiên, các yếu tố đã bị xâm phạm qua **cùng một điểm yếu**. MFA vẫn có giá trị với nhiều kịch bản nhưng cần thêm bảo vệ endpoint, kiểm soát phiên và phát hiện bất thường.

### Tình huống C — Kẻ tấn công chuyển SIM

Kẻ tấn công chiếm số điện thoại dùng nhận SMS OTP và đã có mật khẩu. Dù dịch vụ hiển thị “2FA enabled”, hai bằng chứng có thể bị thỏa mãn. Điều này không phủ nhận mọi lợi ích của SMS; nó nhấn mạnh **mức bảo đảm khác nhau** giữa các loại possession.

### Tình huống D — Nhận diện khuôn mặt để mở passkey

Người dùng chạm nút “Sign in with passkey”, thiết bị yêu cầu nhận diện khuôn mặt và ký challenge. Website nhận **phản hồi mật mã**, không nhất thiết nhận mẫu khuôn mặt. Nên phân tích cả **kiểm soát khóa** và **user verification**, không gắn nhãn phương thức này là “chỉ sinh trắc học”.

### Tình huống E — Mất khóa bảo mật

Người dùng mất khóa FIDO nhưng còn một authenticator dự phòng. Hệ thống cho phép đăng nhập bằng phương án dự phòng đã ràng buộc và thu hồi khóa bị mất. Đây là recovery tốt hơn so với việc nhân viên hỗ trợ **tắt MFA chỉ vì người gọi biết ngày sinh**.

### Tình huống F — Nhân viên bị lừa phê duyệt push

Kẻ tấn công đã có mật khẩu và gửi liên tiếp yêu cầu push. Người dùng bấm đồng ý vì phiền. Hệ thống cần number matching, giới hạn tần suất, hướng dẫn từ chối yêu cầu không tự khởi tạo và cân nhắc phương thức chống phishing cho nhóm quyền cao.

### Tình huống G — Sinh trắc học không nhận diện được người hợp lệ

Một người bị thương ở ngón tay hoặc hệ thống khuôn mặt hoạt động kém trong điều kiện cụ thể. Họ cần phương án thay thế an toàn như PIN cục bộ hoặc authenticator khác, **không phải cung cấp dữ liệu cá nhân yếu để bỏ qua MFA**.

### Tình huống H — Mật khẩu được thay nhưng phiên cũ còn hiệu lực

Người dùng đã đổi mật khẩu và thêm khóa FIDO, nhưng một phiên web bị chiếm vẫn chưa bị thu hồi. MFA bảo vệ **lần xác thực mới**, không tự làm phiên cũ biến mất. Cần quản lý phiên, đăng xuất từ xa, thời hạn phiên và xác thực lại khi có sự kiện nhạy cảm.

## 20. Các sai lầm phổ biến khi thiết kế MFA

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đếm hai màn hình thành hai yếu tố | Cảm giác an toàn giả | Phân loại bằng chứng theo kiến thức/sở hữu/sinh trắc |
| Mật khẩu cộng câu hỏi bí mật được quảng cáo là 2FA | Cùng nhóm kiến thức, dễ lộ | Dùng yếu tố độc lập hơn |
| Coi SMS/TOTP là chống phishing tuyệt đối | Mã có thể bị chuyển tiếp | Ưu tiên giao thức xác thực gắn origin khi cần độ bảo đảm cao |
| Cho phép tắt MFA chỉ bằng email hoặc câu hỏi dễ đoán | Recovery yếu hơn login | Bảo vệ enrollment/recovery bằng xác minh mạnh |
| Lưu sinh trắc thô tập trung dù không cần | Rủi ro rò rỉ và quyền riêng tư | Ưu tiên xác minh cục bộ khi khả thi |
| Coi vân tay là mật khẩu có thể thay | Khó thu hồi sau lộ mẫu | Thiết kế bảo vệ template, khóa/thiết bị và phương án thay thế |
| Tin push approval không có ngữ cảnh | Người dùng chấp nhận nhầm | Number matching, rate limit, báo cáo gian lận |
| Không kiểm soát thêm thiết bị mới | Kẻ tấn công đăng ký authenticator riêng | Step-up, thông báo, audit và hạn chế rủi ro |
| Không có phương án dự phòng | Người dùng bị khóa tài khoản | Authenticator dự phòng và recovery được bảo vệ |
| Mọi người bắt buộc dùng smartphone cá nhân | Loại trừ người dùng và tăng áp lực riêng tư | Cung cấp lựa chọn thiết bị và hỗ trợ phù hợp |
| Chỉ dựa vào MFA để bảo vệ toàn bộ hệ thống | Bỏ qua phiên, endpoint và phân quyền | Bảo vệ theo nhiều lớp |
| Coi GPS/IP là yếu tố thứ hai | Nhầm tín hiệu rủi ro với bằng chứng xác thực | Dùng risk signals để tăng/giảm yêu cầu hợp lý |
| Không kiểm thử từ chối và timeout | Trạng thái bất thường đi vào luồng cho phép | Fail-closed theo chính sách và test luồng lỗi |

## 21. Checklist đánh giá một phương án MFA

Trước khi chọn hoặc đưa MFA vào vận hành, đội an toàn thông tin và chủ dịch vụ nên trả lời:

- [ ] Các bằng chứng thuộc **ít nhất hai nhóm yếu tố khác nhau** khi chính sách yêu cầu MFA?
- [ ] Mỗi yếu tố có **cơ chế kiểm tra thực sự** và được ràng buộc với tài khoản?
- [ ] Một sự cố đơn lẻ như mất mật khẩu hoặc chiếm mailbox có dễ vượt qua toàn bộ quy trình không?
- [ ] Phương án có **khả năng chống phishing** phù hợp mức rủi ro không?
- [ ] Credential, khóa riêng, shared secret OTP và thông tin sinh trắc được bảo vệ ở đâu?
- [ ] Có giới hạn thử, timeout, chống replay và xử lý bất thường phù hợp?
- [ ] Phần xác thực người dùng cục bộ (PIN/sinh trắc) có gắn với hành động sử dụng authenticator không?
- [ ] Quy trình **thêm, thay, thu hồi** yếu tố có cần xác minh đủ mạnh?
- [ ] **Khôi phục tài khoản** có rủi ro tạo đường vòng yếu hơn MFA thông thường không?
- [ ] Người dùng có authenticator dự phòng và hướng dẫn xử lý khi mất thiết bị không?
- [ ] Có phương án cho người không sử dụng được smartphone/sinh trắc học không?
- [ ] Thu thập và lưu trữ dữ liệu sinh trắc có cần thiết, có giảm thiểu và giới hạn truy cập không?
- [ ] Các sự kiện rủi ro như thêm thiết bị mới, đổi số điện thoại, tắt MFA có được thông báo và ghi nhận không?
- [ ] Có giám sát đăng nhập lạ, bảo vệ phiên và step-up cho hành động nhạy cảm không?
- [ ] Người dùng được đào tạo **không chia sẻ OTP, không chấp nhận push lạ và báo sự cố**?
- [ ] Phương án đã được kiểm thử cả **thành công, từ chối, timeout, thiết bị bị mất và recovery**?

Checklist là cơ sở thảo luận, không phải chứng nhận một hệ thống đã đạt mọi tiêu chuẩn. Những hệ thống tài chính, y tế hoặc hạ tầng quan trọng có thể cần đánh giá riêng theo yêu cầu pháp lý và tiêu chuẩn áp dụng.

## 22. Bài tập tự đánh giá

**Bài 1 — Phân loại.** Với mỗi phương thức sau, hãy chỉ ra nhóm yếu tố chính: mật khẩu, mã PIN của khóa bảo mật, thẻ thông minh, ứng dụng TOTP, khuôn mặt, vân tay, SMS OTP và câu hỏi bí mật.

**Bài 2 — Hai bước hay hai yếu tố?** Một ứng dụng yêu cầu password rồi câu trả lời về tên thú cưng. Có MFA đúng nghĩa không? Thay đổi tối thiểu nào giúp tăng sự đa dạng yếu tố?

**Bài 3 — Độ độc lập.** Một người lưu mật khẩu, TOTP secret và mã khôi phục trong cùng một tệp ghi chú không được bảo vệ trên máy tính. Hãy phân tích cách một sự cố có thể làm mất tác dụng của các yếu tố.

**Bài 4 — SMS và TOTP.** Nêu hai rủi ro điển hình của SMS OTP và một rủi ro phishing chung của cả SMS OTP và TOTP.

**Bài 5 — WebAuthn.** Giải thích sự khác biệt giữa “website nhận mẫu vân tay” và “thiết bị xác minh vân tay rồi ký challenge”. Tại sao không nên gọi mọi lần đăng nhập passkey là MFA nếu chưa biết chính sách user verification?

**Bài 6 — Sinh trắc học.** Cho biết FAR và FRR là gì; vì sao một thiết bị nhận diện khuôn mặt cần chống presentation attack và phương án thay thế cho người không thể sử dụng?

**Bài 7 — Push fatigue.** Một người nhận 15 yêu cầu đăng nhập không do mình khởi tạo. Họ nên xử lý thế nào? Đội bảo mật nên bổ sung biện pháp nào để hạn chế tấn công lặp?

**Bài 8 — Khôi phục.** Một dịch vụ yêu cầu khóa FIDO khi login nhưng bộ phận hỗ trợ tắt MFA sau khi người gọi đọc được ngày sinh. Phân tích lỗ hổng trong vòng đời yếu tố và đề xuất quy trình thay thế.

**Bài 9 — Tín hiệu ngữ cảnh.** Tại sao IP, GPS và trình duyệt mới không nên tự được coi là “yếu tố xác thực thứ hai”, dù vẫn hữu ích cho adaptive authentication?

**Bài 10 — Lựa chọn theo rủi ro.** Đề xuất phương thức đăng nhập cho nhân viên thông thường và quản trị viên hệ thống, nêu đánh đổi giữa chống phishing, chi phí, khả năng dùng và khôi phục.

**Bài 11 — Quyền riêng tư.** Một dịch vụ muốn lưu ảnh khuôn mặt thô của mọi người dùng dù thiết bị của họ đã hỗ trợ xác minh sinh trắc cục bộ. Hãy chỉ ra câu hỏi về tính cần thiết, lưu trữ, chia sẻ, thu hồi và lựa chọn thay thế.

**Bài 12 — Phiên đăng nhập.** Người dùng bật MFA sau khi tài khoản từng bị chiếm nhưng không thu hồi các phiên cũ. Giải thích vì sao vẫn có rủi ro và bước xử lý bổ sung.

### Gợi ý tự kiểm tra một số kết luận quan trọng

- Mật khẩu + câu hỏi bí mật: **không phải hai nhóm yếu tố**.
- Mật khẩu + TOTP độc lập: **thường là MFA**, nhưng **không chống phishing hoàn toàn**.
- Khóa bảo mật + PIN thiết bị: **có thể kết hợp possession + knowledge** khi giao thức xác thực phù hợp.
- Passkey với vân tay cục bộ: website thường nhận **bằng chứng mật mã**, không nhận vân tay thô.
- GPS/IP: **tín hiệu rủi ro**, không tự là một trong ba yếu tố xác thực.
- Thiết kế recovery yếu: **có thể làm sụp đổ toàn bộ giá trị của MFA**.

## 23. Tổng kết: chọn đúng yếu tố, không chỉ thêm bước

Ba nhóm yếu tố xác thực giúp giải quyết ba câu hỏi khác nhau:

- **Kiến thức:** Người dùng biết bí mật gì?
- **Sở hữu:** Người dùng kiểm soát authenticator hoặc khóa nào?
- **Sinh trắc học:** Người dùng có đặc điểm cơ thể nào được so khớp trong một cơ chế xác minh thích hợp?

**MFA hiệu quả** không đơn thuần có hai màn hình, hai mật khẩu hay hai mã. Nó kết hợp **bằng chứng độc lập**, ràng buộc từng authenticator với danh tính, bảo vệ chống phishing ở mức phù hợp và kiểm soát toàn bộ vòng đời đăng ký – sử dụng – thay thế – khôi phục – thu hồi.

Một lựa chọn mạnh cho môi trường rủi ro cao thường ưu tiên **phương tiện mật mã chống phishing**, có **user verification** phù hợp, **quản lý thiết bị** và **khôi phục an toàn**. Với người dùng đa dạng, giải pháp còn phải có **khả năng tiếp cận** và giảm thiểu việc thu thập dữ liệu sinh trắc.

Điều cần ghi nhớ nhất: **an toàn không nằm ở số lượng thao tác đăng nhập, mà ở chất lượng, sự độc lập, khả năng chống tấn công và cách quản lý các yếu tố xác thực trong suốt vòng đời tài khoản**.

### Hướng đọc thêm

- **NIST Digital Identity Guidelines (SP 800-63B):** khái niệm authenticator, mức bảo đảm, nhiều yếu tố, chống phishing và vòng đời xác thực.
- **OWASP Multifactor Authentication Cheat Sheet:** rủi ro và thực hành vận hành MFA, backup, recovery, reset và tăng độ bảo đảm.
- **FIDO Alliance / WebAuthn:** mật mã khóa công khai, xác thực gắn với nguồn gốc website, user presence và user verification.
- **Hướng dẫn bảo vệ dữ liệu và quyền riêng tư của tổ chức/quốc gia áp dụng:** xử lý dữ liệu sinh trắc, lưu trữ, thời hạn và quyền của người dùng.

Các hướng dẫn tiêu chuẩn có thể được cập nhật; khi thiết kế một dịch vụ thật, hãy đối chiếu **phiên bản tài liệu hiện hành và yêu cầu pháp lý cụ thể** thay vì xem mọi ví dụ trong bài là quy định bắt buộc cho tất cả hệ thống.
