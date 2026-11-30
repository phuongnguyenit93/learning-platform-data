# Giới hạn của password hashing

Password hashing là một lớp bảo vệ thiết yếu khi hệ thống phải xác minh mật khẩu: thay vì lưu mật khẩu gốc, máy chủ lưu kết quả của một **hàm dẫn xuất khóa dành cho mật khẩu** (password-based key derivation function, thường gọi ngắn là password hash). Tuy nhiên, một bản ghi hash không đồng nghĩa với việc mật khẩu đã trở nên không thể bị tìm ra. Giá trị bảo vệ thực tế còn phụ thuộc vào độ khó đoán của mật khẩu, thuật toán và tham số sử dụng, cách lưu bí mật bổ sung, cũng như việc bảo vệ toàn bộ luồng đăng nhập.

Bài học này thuộc phần **Bức tranh tổng thể** của chủ đề `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là xác định những điều password hashing **có thể bảo vệ** và **không thể tự giải quyết**, đặc biệt trước nguy cơ **dò đoán ngoại tuyến (offline password guessing)**.

## 1. Ranh giới bảo vệ: từ mật khẩu gốc đến bản ghi hash

Trong một thiết kế thông thường, máy chủ tạo một `salt` ngẫu nhiên riêng cho mỗi mật khẩu, chọn tham số chi phí của thuật toán và lưu một bản ghi có thể biểu diễn như sau:

```text
record = {
    algorithm: "argon2id",
    parameters: {memory, iterations, parallelism},
    salt: <giá trị ngẫu nhiên>,
    hash: KDF(password, salt, parameters)
}
```

Khi người dùng đăng nhập, hệ thống tính lại KDF bằng mật khẩu vừa nhận và thông tin trong bản ghi để xác minh. Không cần giải mã hay khôi phục mật khẩu gốc từ hash. Đây là điểm khác biệt căn bản so với **mã hóa có thể giải mã**: password hashing được dùng để *kiểm tra một giá trị bí mật*, còn mã hóa dùng để *bảo vệ dữ liệu cần đọc lại* bằng khóa phù hợp.

Nếu chỉ cơ sở dữ liệu chứa hash bị lộ, kẻ tấn công thường không thể đọc ngay mật khẩu gốc từ bản ghi. Dù vậy, họ có thể lấy một mật khẩu ứng viên, tính hash theo cùng thuật toán, salt và tham số, rồi so sánh. Lặp lại thao tác này với nhiều ứng viên chính là dò đoán ngoại tuyến. Vì thế, **“không thể giải mã hash” không có nghĩa là “không thể đoán đúng mật khẩu”**.

| Tài sản hoặc tình huống | Password hashing giúp gì? | Giới hạn còn lại |
| --- | --- | --- |
| Lộ bảng tài khoản chứa salt và hash | Không tiết lộ trực tiếp mật khẩu như lưu plaintext | Vẫn có thể thử ứng viên ngoại tuyến; mật khẩu yếu dễ bị tìm ra hơn |
| Hai tài khoản dùng cùng mật khẩu | Salt độc lập làm cho bản ghi hash khác nhau | Không ngăn việc người dùng tái sử dụng mật khẩu ở nhiều dịch vụ |
| Kẻ tấn công gửi nhiều yêu cầu đăng nhập | Cho phép máy chủ xác minh mà không lưu plaintext | Hash không tự giới hạn tốc độ yêu cầu, phát hiện bot hay chặn credential stuffing |
| Người dùng nhập mật khẩu vào trang giả mạo | Không có tác dụng trực tiếp | Mật khẩu có thể bị lấy trước khi tới máy chủ thật |
| Máy chủ ứng dụng bị chiếm quyền điều khiển | Có thể vẫn hạn chế một số cách lộ dữ liệu lưu trữ | Kẻ tấn công có thể đánh cắp mật khẩu lúc được nhập, thay đổi mã kiểm tra hoặc lấy khóa bí mật khác |

## 2. Dò đoán ngoại tuyến: giới hạn quan trọng nhất

Giả sử một cuộc tấn công làm lộ `username`, `salt`, `hash`, tên thuật toán và tham số KDF. Đối tượng tấn công có thể thử mật khẩu trên máy của họ, không cần gửi yêu cầu tới endpoint đăng nhập. Vì vậy, **rate limiting, CAPTCHA hay khóa tài khoản trên máy chủ không làm chậm trực tiếp quá trình thử hash đã bị đánh cắp**.

Chi phí tấn công phụ thuộc đồng thời vào:

- **Không gian và thứ tự ứng viên:** mật khẩu phổ biến, biến thể theo tên/ngày sinh, hoặc mẫu dễ dự đoán thường bị thử sớm. Số ký tự không tự phản ánh độ mạnh nếu mẫu tạo mật khẩu dễ đoán.
- **Chi phí mỗi phép thử:** KDF được thiết kế để mỗi lần tính đủ tốn thời gian và/hoặc bộ nhớ, làm chậm cả xác minh hợp lệ lẫn thử đoán trái phép.
- **Năng lực của kẻ tấn công:** GPU, thiết bị chuyên dụng, số máy và ngân sách có thể làm thay đổi đáng kể tốc độ thử; không nên coi một tốc độ benchmark là bảo đảm lâu dài.
- **Phạm vi dữ liệu bị lộ:** chỉ có database, hay đồng thời có mã nguồn, máy chủ, bí mật `pepper` và quyền truy cập hạ tầng?

Một mô hình gần đúng để hình dung rủi ro với các ứng viên *đều có khả năng như nhau* là:

\[
T_{\text{thử hết}} \approx \frac{N}{R}
\]

Trong đó `N` là số ứng viên và `R` là số lần tính KDF mỗi giây trên hạ tầng tấn công. Nếu thứ tự mật khẩu phân bố đều, thời gian tìm được mật khẩu trung bình vào khoảng một nửa thời gian thử hết. **Đây chỉ là mô hình trực giác:** mật khẩu do con người tự đặt thường phân bố rất lệch và bị đoán theo danh sách ưu tiên, nên không thể dùng công thức này để chứng nhận mật khẩu của một tài khoản là an toàn.

Ví dụ, một mã PIN ngẫu nhiên có đúng sáu chữ số có tối đa một triệu khả năng. Dù dùng Argon2id với cấu hình phù hợp, không gian tìm kiếm này vẫn hữu hạn và nhỏ đối với kẻ tấn công có điều kiện thử ngoại tuyến. Ngược lại, mật khẩu dài sinh ngẫu nhiên bởi trình quản lý mật khẩu, hoặc passphrase đủ mạnh không theo mẫu phổ biến, làm tăng đáng kể chi phí tìm ứng viên đúng. **Thuật toán tốt không thể bù hoàn toàn cho bí mật quá dễ đoán.**

## 3. Salt và pepper giảm rủi ro theo hai cách khác nhau

### Salt: bắt buộc, duy nhất, nhưng không bí mật

`Salt` là chuỗi ngẫu nhiên được tạo bằng bộ sinh số ngẫu nhiên an toàn cho mật mã (CSPRNG), đủ dài và riêng biệt cho mỗi bản ghi. Salt được lưu cùng hash và **có thể công khai**. Nó giúp chống việc tái sử dụng bảng hash tính sẵn trên nhiều tài khoản và giúp hai người dùng có cùng mật khẩu không nhất thiết có cùng hash.

Salt **không** ngăn được việc thử từng mật khẩu ứng viên cho *một* tài khoản đã bị lộ hash. Không được dùng username, timestamp dễ dự đoán hoặc một salt cố định chung thay cho salt ngẫu nhiên riêng. Thư viện KDF chuyên dụng thường đã cung cấp cơ chế tạo salt và định dạng bản ghi phù hợp; nên ưu tiên cơ chế đã được kiểm chứng đó.

### Pepper: lớp bảo vệ bổ sung khi chỉ một phần hệ thống bị lộ

`Pepper` là bí mật chung do phía máy chủ quản lý, tách khỏi cơ sở dữ liệu hash, chẳng hạn trong dịch vụ quản lý khóa hoặc HSM. Khi tích hợp đúng cách vào quy trình đã được thiết kế và kiểm chứng, pepper có thể khiến bản dump database đơn thuần chưa đủ để kiểm tra ứng viên ngoại tuyến.

Tuy nhiên, pepper cũng có giới hạn: nếu máy chủ hoặc nơi lưu pepper bị chiếm quyền, lợi ích này có thể mất đi; việc luân chuyển pepper phức tạp vì thường không thể tạo hash mới từ hash cũ khi không có mật khẩu gốc. Pepper **không thay thế** salt, KDF có chi phí thích hợp hay xác thực đa yếu tố. Không nên tự ghép chuỗi pepper vào mật khẩu bằng một công thức tùy tiện rồi cho rằng đã có thiết kế an toàn; hãy áp dụng sơ đồ được tài liệu thư viện hoặc thiết kế bảo mật của hệ thống hỗ trợ.

## 4. Thuật toán mạnh vẫn có đánh đổi và giới hạn

Các KDF mật khẩu phổ biến đều làm tăng chi phí mỗi lần đoán, nhưng chúng không có mức bảo vệ tuyệt đối giống nhau trong mọi môi trường.

| KDF | Điểm mạnh chính | Giới hạn cần hiểu khi triển khai |
| --- | --- | --- |
| **Argon2id** | Kết hợp thời gian và bộ nhớ; là lựa chọn ưu tiên cho hệ thống mới khi thư viện và hạ tầng đáp ứng | Phải cấu hình bộ nhớ, số lượt và mức song song; cấu hình quá nhẹ dễ bị tấn công hơn, quá nặng có thể làm cạn tài nguyên máy chủ |
| **scrypt** | Có chi phí bộ nhớ, giúp tăng khó khăn khi thử lượng lớn ứng viên song song | Các tham số về bộ nhớ và CPU cần đo thực tế; không tự tránh được nguy cơ quá tải khi có nhiều yêu cầu xác minh |
| **bcrypt** | Được dùng lâu năm, có nhiều thư viện ổn định; thuận tiện khi duy trì hệ thống cũ | Không có chi phí bộ nhớ như Argon2id/scrypt; nhiều cách triển khai chỉ xử lý tối đa **72 byte đầu** của mật khẩu, cần hiểu chính xác hành vi thư viện |
| **PBKDF2** | Được chuẩn hóa rộng rãi, thuận tiện trong môi trường có yêu cầu tương thích hoặc tuân thủ cụ thể | Chủ yếu tăng chi phí CPU, nên có thể chịu bất lợi trước phần cứng thử song song; số vòng lặp phải được hiệu chỉnh và nâng cấp theo thời gian |

Không nên dùng trực tiếp SHA-256, SHA-512, MD5 hoặc phép băm nhanh thông thường để lưu mật khẩu, kể cả khi có thêm salt: mục đích thiết kế của những hàm băm này là **tính nhanh**, trái với mục đích làm tốn tài nguyên của password KDF.

**Tham số chi phí là lựa chọn vận hành, không phải hằng số bất biến.** Nâng chi phí thường giảm tốc độ thử ứng viên, đồng thời tăng thời gian đăng nhập hợp lệ, tải CPU/RAM và rủi ro bị lạm dụng để gây từ chối dịch vụ. Giá trị phù hợp phụ thuộc vào tài nguyên máy chủ, mức đồng thời cao điểm, giới hạn độ trễ và mức rủi ro; cần đo trên phần cứng thực và đánh giá lại định kỳ. Không thể kết luận hệ thống an toàn chỉ vì trường `algorithm` có giá trị `argon2id` hoặc `bcrypt`.

Với bcrypt, giới hạn thường được tính bằng **byte**, không phải ký tự hiển thị. Một chuỗi Unicode có thể chiếm nhiều byte hơn số ký tự nhìn thấy. Nếu có yêu cầu hỗ trợ mật khẩu dài, cần chọn thư viện/cách xử lý đã được khuyến nghị; tự cắt chuỗi hoặc tự thêm bước băm trước bcrypt có thể gây lỗi tương thích và làm xuất hiện rủi ro mới.

## 5. Hash chỉ bảo vệ một khâu của xác thực

Password hashing nằm ở phần lưu trữ và kiểm tra mật khẩu. Những khâu khác cần biện pháp độc lập:

| Rủi ro | Vì sao password hashing chưa đủ? | Biện pháp bổ sung điển hình |
| --- | --- | --- |
| **Brute force trực tuyến** | Kẻ tấn công vẫn gửi ứng viên qua API đăng nhập | Giới hạn tốc độ theo nhiều tín hiệu, phát hiện lạm dụng, phản hồi lỗi phù hợp |
| **Credential stuffing** | Mật khẩu lấy từ dịch vụ khác vẫn có thể đăng nhập đúng | MFA, phát hiện đăng nhập bất thường, khuyến khích mật khẩu riêng cho từng dịch vụ |
| **Phishing, keylogger** | Mật khẩu bị lấy tại nơi người dùng nhập, trước bước hashing | Xác thực chống phishing như passkey/WebAuthn, bảo vệ thiết bị, hướng dẫn nhận diện lừa đảo |
| **Nghe lén hoặc can thiệp đường truyền** | Hash lưu trong database không bảo vệ mật khẩu đang truyền lên máy chủ | TLS đúng cấu hình, bảo vệ phiên và token |
| **Lộ mật khẩu qua log hoặc telemetry** | Hash không xóa bản plaintext vô tình ghi trong request/log | Không ghi mật khẩu, rà soát logging và dữ liệu quan sát hệ thống |
| **Chiếm quyền phiên đăng nhập** | Kẻ tấn công dùng cookie/token phiên mà không cần biết mật khẩu | Cookie an toàn, giới hạn phiên, cơ chế thu hồi và giám sát phiên |

Một hệ thống dùng KDF rất mạnh vẫn có thể bị chiếm tài khoản nếu endpoint cho phép đoán không giới hạn hoặc người dùng bị lừa cung cấp mật khẩu. Ngược lại, bật MFA và giới hạn số lần đăng nhập cũng **không thay thế** việc lưu mật khẩu bằng KDF an toàn, bởi dữ liệu hash bị đánh cắp có thể bị phân tích hoàn toàn bên ngoài hệ thống.

## 6. Nâng cấp hash có giới hạn kỹ thuật riêng

Theo thời gian, phần cứng và kỹ thuật dò đoán thay đổi. Vì vậy, bản ghi cần chứa (hoặc định dạng hash cần mã hóa được) **thuật toán, phiên bản, salt và tham số chi phí**. Hệ thống cần cơ chế nhận diện hash cũ để nâng cấp dần. Một luồng thường dùng:

```text
Người dùng nhập mật khẩu
    -> Xác minh theo thuật toán/tham số được lưu trong bản ghi cũ
    -> Nếu hợp lệ và bản ghi cần nâng cấp:
         tạo salt mới, hash lại mật khẩu vừa nhập bằng chính sách mới
         cập nhật bản ghi an toàn
    -> Tiếp tục cấp phiên đăng nhập sau các bước kiểm tra cần thiết
```

Không thể “đổi” hàng loạt một hash cũ thành hash mới có chi phí cao hơn chỉ bằng cách xử lý hash cũ, rồi coi đó là tương đương với việc hash lại mật khẩu gốc theo KDF mới. **Rehash đúng nghĩa cần mật khẩu gốc tại thời điểm hợp lệ**, hoặc phải yêu cầu người dùng đặt mật khẩu mới. Nếu hash cũ đã bị lộ và mật khẩu có khả năng bị đoán, việc nâng tham số sau đó không xóa nguy cơ từ bản sao đã bị đánh cắp; cần đánh giá đặt lại mật khẩu, thu hồi phiên và các biện pháp ứng phó sự cố.

Khi thay đổi thuật toán hoặc tham số, nên duy trì xác minh tương thích với bản ghi cũ trong giai đoạn chuyển tiếp có kiểm soát, theo dõi tiến độ chuyển đổi, và đưa ra chính sách xử lý các tài khoản lâu không đăng nhập. Không được tự suy luận tham số từ ngày tạo tài khoản hoặc dùng một thuật toán mới để xác minh sai cách các bản ghi cũ.

## 7. Ví dụ đánh giá một thiết kế đăng nhập

**Tình huống:** ứng dụng có bảng `users` lưu email, salt và hash Argon2id. Mỗi tài khoản có salt riêng. API đăng nhập sử dụng HTTPS, nhưng không có giới hạn số lần thử; nhiều người dùng chọn mật khẩu phổ biến. Một ngày, bản sao database bị lấy cắp.

**Phân tích theo ranh giới bảo vệ:**

1. Cơ sở dữ liệu không chứa trực tiếp mật khẩu gốc, nên người có bản dump chưa thể chỉ đọc cột `password` để thấy plaintext.
2. Salt riêng ngăn việc dùng chung kết quả băm tính sẵn cho tất cả tài khoản; nhưng mỗi tài khoản vẫn có thể bị thử mật khẩu ứng viên ngoại tuyến.
3. Argon2id khiến mỗi lần thử tốn chi phí; các mật khẩu dễ đoán vẫn có thể bị tìm ra trước những mật khẩu dài, ngẫu nhiên.
4. HTTPS bảo vệ đường truyền nhưng không hạn chế tấn công ngoại tuyến trên dữ liệu bị lấy cắp.
5. Không giới hạn đăng nhập còn tạo thêm rủi ro đoán mật khẩu trực tuyến, độc lập với vụ rò rỉ database.

**Hướng cải thiện:** bảo đảm tham số Argon2id được đo và cập nhật phù hợp; áp dụng chính sách mật khẩu tránh giá trị phổ biến, hỗ trợ trình quản lý mật khẩu và passkey/MFA; thêm kiểm soát chống lạm dụng đăng nhập; giảm phạm vi lộ dữ liệu và giám sát truy cập; chuẩn bị quy trình thông báo, thu hồi phiên và đặt lại mật khẩu khi xảy ra sự cố. Nếu dùng pepper, phải quản lý nó tách biệt và cân nhắc khả năng luân chuyển.

## 8. Những câu hỏi kiểm tra trước khi kết luận “mật khẩu đã an toàn”

- Nếu chỉ bị lộ database, những thông tin nào cho phép đối tượng tấn công thử ứng viên ngoại tuyến? Có bí mật bảo vệ bổ sung nằm ngoài database không?
- Mỗi hash có salt được tạo ngẫu nhiên riêng không? Thuật toán và tham số chi phí có được lưu và kiểm chứng nhất quán không?
- Chi phí KDF đã được đo với tải đăng nhập đồng thời thực tế chưa? Có biện pháp chống lạm dụng tài nguyên xác minh không?
- Hệ thống hỗ trợ mật khẩu mạnh, không tái sử dụng, MFA hoặc passkey và kiểm soát đăng nhập trực tuyến ở mức nào?
- Nếu cần tăng chi phí hoặc thay thuật toán, hệ thống nhận biết và nâng cấp bản ghi cũ như thế nào? Nếu hash **đã bị đánh cắp**, phương án xử lý tài khoản bị ảnh hưởng là gì?

Password hashing giảm thiệt hại khi dữ liệu xác thực lưu trữ bị lộ bằng cách làm cho việc tìm lại mật khẩu phải trả chi phí dò đoán. **Giới hạn cốt lõi là mật khẩu vẫn có thể bị đoán, đặc biệt khi yếu hoặc bị tái sử dụng; và nhiều đường chiếm tài khoản không đi qua bản ghi hash.** Bảo vệ hiệu quả cần kết hợp KDF phù hợp, salt riêng, tham số được rà soát, quản lý bí mật, kiểm soát luồng đăng nhập và kế hoạch ứng phó khi dữ liệu bị xâm phạm.
