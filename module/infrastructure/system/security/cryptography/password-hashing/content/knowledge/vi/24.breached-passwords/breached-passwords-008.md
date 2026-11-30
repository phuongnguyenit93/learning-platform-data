# Thông báo cho người dùng khi mật khẩu bị lộ: đúng sự thật, đúng lúc và có hành động an toàn

**Thông báo cho người dùng** là một phần quan trọng của quá trình phát hiện và ứng phó với rủi ro **mật khẩu bị lộ** (*breached passwords*). Khi mật khẩu của một tài khoản có thể đã xuất hiện trong dữ liệu rò rỉ, hoặc khi hệ thống bị xâm nhập làm lộ thông tin xác thực, tổ chức cần giúp người dùng hiểu **điều gì đã biết, điều gì chưa biết, tài khoản chịu rủi ro nào và họ phải làm gì tiếp theo**.

Thông báo tốt không chỉ là một email có tiêu đề khẩn cấp. Nó phải gắn với **bằng chứng được xác minh ở mức phù hợp**, cơ chế thay mật khẩu và thu hồi phiên thực sự hoạt động, các kênh giao tiếp đáng tin, chống phishing, khả năng hỗ trợ người dùng và việc cập nhật thông tin khi kết quả điều tra thay đổi.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta tìm hiểu cách lưu và xác minh mật khẩu bằng password KDF có salt riêng, phân biệt hash một chiều với mã hóa có thể giải mã, so sánh Argon2id, bcrypt, scrypt, PBKDF2, điều chỉnh work factor, nâng cấp hash và bảo vệ đường đăng nhập. Bài thuộc chương **Mật khẩu bị lộ**, tập trung vào **truyền thông với người dùng sau khi phát hiện hoặc nghi ngờ mật khẩu đã bị lộ**, chứ không chỉ việc tính password hash.

**Thông điệp cốt lõi:** phải phân biệt **“mật khẩu người dùng chọn trùng với một mật khẩu từng xuất hiện trong dữ liệu rò rỉ”**, **“thông tin đăng nhập của tài khoản cụ thể đã bị tiết lộ”** và **“hệ thống của chúng ta đã bị xâm nhập”**. Ba kết luận này khác nhau về độ chắc chắn, đối tượng chịu ảnh hưởng và hành động tiếp theo.

## 1. Tại sao thông báo là một biện pháp bảo mật?

Một password KDF tốt làm việc dò đoán **ngoại tuyến** tốn chi phí hơn khi đối thủ lấy được bản sao database chứa hash và salt. Tuy nhiên, KDF không ngăn người dùng **tái sử dụng mật khẩu đã lộ ở dịch vụ khác**, không thu hồi những phiên đã bị đánh cắp, và không tự động giúp chủ tài khoản nhận ra một sự kiện bất thường.

Ví dụ:

~~~text
T0: Người dùng đặt một mật khẩu giống mật khẩu từng có trong một vụ lộ dữ liệu.
T1: Hệ thống phát hiện mật khẩu đó nằm trong tập giá trị đã bị lộ.
T2: Hệ thống yêu cầu đổi mật khẩu, nhưng chỉ hiện một thông báo mơ hồ.
T3: Người dùng bỏ qua vì không biết đây là rủi ro gì.
~~~

Nếu thông báo giải thích ngắn gọn lý do, dẫn người dùng đến luồng đổi mật khẩu an toàn và hướng dẫn tránh tái sử dụng, cơ hội giảm rủi ro sẽ lớn hơn. Ngược lại, một email mơ hồ với nút “xác minh mật khẩu” có thể khiến người dùng **quen với mẫu phishing** hoặc tự đưa mật khẩu cho trang giả mạo.

Một thiết kế thông báo nên đạt bốn mục tiêu:

1. **Chính xác:** nêu mức độ chắc chắn của phát hiện, không gán nguyên nhân khi thiếu bằng chứng.
2. **Kịp thời:** hành động ngay đối với nguy cơ có thể bị khai thác, không chờ hoàn tất mọi kết luận phụ nếu việc chờ làm tăng thiệt hại.
3. **Có thể thực hiện:** người dùng biết truy cập đâu, phải làm gì và cách kiểm tra thay đổi đã thành công.
4. **Không tạo rủi ro mới:** email, SMS, thông báo đẩy, trang web và bộ phận hỗ trợ không được biến thành đường thu thập mật khẩu hoặc khôi phục tài khoản giả.

## 2. Phân loại tín hiệu: “bị lộ” có thể mang nhiều nghĩa

Trước khi soạn thông báo, phải xác định **nguồn thông tin và mức độ tin cậy**.

| Tín hiệu | Có thể suy ra điều gì? | Không được tự kết luận |
|---|---|---|
| Mật khẩu người dùng định chọn nằm trong danh sách mật khẩu đã lộ | Mật khẩu này không nên dùng vì có khả năng nằm trong tập ứng viên của kẻ tấn công | Tài khoản hiện tại chắc chắn đã bị xâm nhập |
| Công cụ đối chiếu báo mật khẩu hiện tại trùng tập mật khẩu từng lộ | Giá trị mật khẩu có rủi ro cao; cần thay theo policy | Dịch vụ của chúng ta chắc chắn là nguồn rò rỉ |
| Phát hiện cặp email/mật khẩu xuất hiện trong nguồn rò rỉ có độ tin cậy được thẩm định | Có cơ sở lo ngại credential cụ thể bị tiết lộ | Mọi phiên của tài khoản đã bị chiếm quyền, nếu chưa có bằng chứng |
| Thấy nhiều đăng nhập thất bại hoặc credential stuffing | Có thử đoán/tái sử dụng credential diễn ra | Mật khẩu đúng đã lộ hoặc đăng nhập thành công |
| Có phiên đăng nhập không được chủ tài khoản thừa nhận | Có dấu hiệu chiếm quyền đáng điều tra | Mọi dữ liệu trong tài khoản đã bị truy cập nếu chưa xác minh |
| Điều tra xác nhận database password hash bị truy cập trái phép | Có nguy cơ hash/salt bị sao chép, cần đánh giá khả năng dò đoán ngoại tuyến | Plaintext mật khẩu đã bị đọc, nếu chỉ có bằng chứng lộ hash |
| Điều tra xác nhận plaintext password hoặc bí mật xác thực có thể bị đọc | Nguy cơ trực tiếp và nghiêm trọng, cần hành động tương ứng | Mọi người dùng bị ảnh hưởng giống nhau nếu phạm vi chưa rõ |
| Chỉ nhận được tin đồn về một vụ lộ dữ liệu | Cần điều tra và xác minh nguồn | Một sự cố cụ thể đã được xác nhận |

Trong bài này, “phát hiện mật khẩu đã lộ” là **tên nhóm rủi ro**, không phải khẳng định rằng mọi bản ghi trùng trong tập rò rỉ đã từng được dùng để chiếm tài khoản.

### Phân biệt nguồn rò rỉ bên ngoài và sự cố nội bộ

Giả sử người dùng dùng mật khẩu giống một giá trị trong tập mật khẩu bị lộ từ dịch vụ khác. Tài khoản tại hệ thống hiện tại có thể **chưa bị đăng nhập trái phép** và password hash tại đây vẫn được bảo vệ bằng Argon2id. Nhưng mật khẩu vẫn không còn là lựa chọn tốt.

Trái lại, nếu **database password hash của chính hệ thống bị lấy cắp**, tổ chức phải đánh giá phạm vi bản ghi, thuật toán, salt, work factor, khả năng dò đoán ngoại tuyến và **nghĩa vụ thông báo sự cố**. Chỉ nói “hãy chọn mật khẩu mạnh hơn” là chưa đủ.

## 3. Mô hình rủi ro trước khi quyết định thông báo

Các yếu tố cần đánh giá bao gồm:

- **Bằng chứng:** phát hiện được xác nhận hay mới là tín hiệu sơ bộ? Có biết nguồn, thời điểm và độ tin cậy không?
- **Loại dữ liệu:** plaintext, cặp username/password, token phiên, password hash có salt hay chỉ email?
- **Thuật toán bảo vệ:** hash nhanh trực tiếp, hash không salt, bcrypt cost cũ, Argon2id, scrypt, PBKDF2; có dùng pepper tách biệt hay không?
- **Phạm vi ảnh hưởng:** một tài khoản, một nhóm tài khoản hay toàn bộ dịch vụ; tài khoản thường hay tài khoản có quyền cao?
- **Bằng chứng khai thác:** có login bất thường, thiết bị lạ, hành vi đổi kênh khôi phục, giao dịch trái phép hay không?
- **Thời gian phơi nhiễm:** dữ liệu có thể đã lộ từ lâu hay đang bị truy cập? Session/refresh token hiện còn tác dụng không?
- **Khả năng hành động:** đã có luồng đổi/reset mật khẩu an toàn, hỗ trợ MFA và thu hồi phiên hay chưa?
- **Yêu cầu pháp lý/hợp đồng:** luật áp dụng và các cam kết với đối tác có thể quy định thời hạn, nội dung và đối tượng thông báo.

Những yếu tố này giúp tách **độ khẩn cấp của hành động bảo vệ** khỏi **mức chắc chắn của lời giải thích nguyên nhân**. Tổ chức có thể khóa hoặc yêu cầu đặt lại mật khẩu do rủi ro cao trước khi biết mọi chi tiết, nhưng phải diễn đạt cho người dùng biết đâu là **sự thật đã xác minh**, đâu là **biện pháp phòng ngừa**.

### Ma trận phản ứng minh họa

| Tình huống | Hành động với tài khoản | Hướng thông báo |
|---|---|---|
| Mật khẩu mới nằm trong tập mật khẩu phổ biến/đã lộ | Không chấp nhận mật khẩu tại bước tạo/đổi | Phản hồi ngay trong biểu mẫu, giải thích nên chọn mật khẩu khác |
| Đối chiếu phát hiện mật khẩu hiện tại thuộc tập đã lộ | Yêu cầu hoặc khuyến nghị thay đổi theo policy, giám sát rủi ro | Thông báo rõ mật khẩu không còn phù hợp, không khẳng định đã bị chiếm quyền |
| Có dấu hiệu credential stuffing nhưng chưa thấy đăng nhập thành công | Rate limit, tăng kiểm tra, cân nhắc bảo vệ theo rủi ro | Cảnh báo khi có ý nghĩa cho người dùng; tránh gây hoang mang hàng loạt |
| Có căn cứ đáng tin một credential cụ thể bị lộ hoặc dùng trái phép | Đánh giá force reset, thu hồi phiên, MFA và điều tra | Thông báo ưu tiên, nêu hành động đã thực hiện và việc người dùng cần làm |
| Xác nhận lộ database password hash | Ứng phó sự cố, đánh giá sức mạnh hash, áp dụng bảo vệ theo mức nguy hiểm | Thông báo theo phạm vi đã biết, cập nhật khi điều tra tiến triển |
| Xác nhận plaintext mật khẩu có thể bị truy cập | Coi là nguy cơ cao, đặt lại, thu hồi phiên, giám sát chiếm quyền | Thông báo rõ nguy cơ và hành động khẩn cấp, không tiết lộ thêm bí mật |

Đây không phải hệ thống phân loại pháp lý hoặc bảng quy tắc tự động. Quyết định cuối phải dựa trên sự cố, chính sách nội bộ và hướng dẫn pháp lý áp dụng.

## 4. Thông báo phải phản ánh chính xác trạng thái xác minh

Những cách diễn đạt dễ gây hiểu nhầm:

~~~text
SAI khi chỉ có kết quả đối chiếu mật khẩu phổ biến:
"Tài khoản của bạn đã bị hacker xâm nhập."

SAI khi chỉ biết database hash bị lấy cắp:
"Mật khẩu gốc của tất cả người dùng đã bị đọc."

SAI khi chưa xác minh sự cố:
"Dữ liệu của chúng tôi tuyệt đối an toàn."
~~~

Các cách diễn đạt thận trọng hơn:

~~~text
"Mật khẩu bạn đang sử dụng xuất hiện trong một tập mật khẩu
đã từng bị lộ. Chúng tôi đề nghị bạn chọn mật khẩu mới,
duy nhất cho dịch vụ này."

"Chúng tôi phát hiện hoạt động đăng nhập bất thường liên quan
đến tài khoản của bạn. Để phòng ngừa, một số phiên đã bị
đăng xuất và chúng tôi yêu cầu bạn đặt lại mật khẩu."

"Điều tra xác nhận một phần dữ liệu xác thực của hệ thống
đã bị truy cập trái phép. Phạm vi ảnh hưởng và nguy cơ
đối với từng loại tài khoản đang được xác minh."
~~~

Không có câu mẫu nào phù hợp cho mọi sự cố. Nếu phạm vi còn chưa chắc chắn, thông báo **nêu rõ điều gì đang được xác minh** và cách người dùng nhận cập nhật mới.

### Phân biệt “mật khẩu có trong danh sách bị lộ” với “mật khẩu đã bị khai thác”

Một mật khẩu được dùng phổ biến có thể xuất hiện trong nhiều tập lộ dữ liệu, nhưng kết quả đối chiếu không chứng minh đối thủ đã đăng nhập vào tài khoản hiện tại. Ngược lại, không tìm thấy mật khẩu trong một danh sách rò rỉ **không chứng minh mật khẩu đó chưa từng bị lộ ở bất cứ đâu**. Dữ liệu kiểm tra có thể thiếu, cũ hoặc không bao phủ một sự cố riêng.

Vì vậy:

- Kết quả **trùng** là một tín hiệu rủi ro đủ quan trọng để thay mật khẩu theo policy.
- Kết quả **không trùng** không phải giấy chứng nhận mật khẩu an toàn tuyệt đối.
- Kết quả **không đủ tin cậy** cần có đường xử lý khác, không tự chuyển thành tuyên bố chắc chắn.

## 5. Khi nào nên thông báo?

Không phải lúc nào cũng cần email hàng loạt. Có thể thông báo tại **đúng điểm người dùng đưa ra quyết định** hoặc thông qua kênh bảo mật độc lập.

| Thời điểm | Kênh thích hợp | Mục tiêu |
|---|---|---|
| Người dùng đang chọn mật khẩu mới | Thông báo ngay trong form | Ngăn chọn mật khẩu đã lộ; không cần lưu/ gửi mật khẩu sang công cụ tùy tiện |
| Người dùng đăng nhập thành công nhưng mật khẩu hiện tại bị đánh giá rủi ro | Bước bảo mật sau xác minh, trung tâm thông báo tài khoản | Dẫn tới thay mật khẩu và xem lại phiên |
| Có nghi ngờ chiếm quyền đang diễn ra | Kênh an toàn đã đăng ký trước + ứng dụng | Giảm thời gian đối thủ tiếp tục sử dụng quyền |
| Xác nhận một sự cố bảo mật ảnh hưởng dữ liệu xác thực | Thông báo sự cố có kiểm chứng theo phạm vi và yêu cầu áp dụng | Minh bạch, hỗ trợ hành động bảo vệ và cập nhật tiến độ |
| Người dùng không đăng nhập lại nhiều ngày | Email/thông báo đẩy hoặc kênh đáng tin phù hợp | Không phụ thuộc hoàn toàn vào việc người dùng trở lại ứng dụng |
| Sau reset, đổi password hoặc thu hồi phiên do nguy cơ | Thông báo sự kiện bảo mật trên kênh tin cậy | Giúp chủ tài khoản phát hiện thao tác trái phép hoặc nhầm lẫn |

Nếu sự cố có thể đang gây hại, **không nên trì hoãn hành động chặn rủi ro chỉ vì chưa có bản báo cáo nguyên nhân hoàn chỉnh**. Nhưng cũng không nên phát đi tuyên bố đầy đủ về phạm vi khi bằng chứng còn thiếu. Có thể dùng **thông báo ban đầu** và **cập nhật tiếp theo** khi điều tra có kết quả.

### Không đưa ra thời hạn pháp lý chung khi chưa xác định phạm vi

Quy định thông báo vi phạm dữ liệu có thể khác theo quốc gia, ngành, loại dữ liệu, nơi người dùng cư trú và nghĩa vụ hợp đồng. Bài này không mặc định một con số giờ/ngày bắt buộc cho mọi hệ thống. Đội an toàn thông tin và pháp chế phải xác định **nghĩa vụ, người nhận, thời điểm bắt đầu tính và yêu cầu lưu bằng chứng thông báo** theo luật áp dụng.

## 6. Nội dung thông báo tốt cần có gì?

Một thông báo hữu ích nên trả lời các câu hỏi sau:

1. **Điều gì xảy ra?** Mật khẩu được chọn nằm trong danh sách đã lộ, có dấu hiệu sử dụng trái phép, hay dữ liệu hệ thống bị xâm nhập?
2. **Độ chắc chắn tới đâu?** Đã xác nhận hay đang điều tra; những điểm nào chưa thể kết luận?
3. **Dữ liệu/tài khoản nào có thể chịu ảnh hưởng?** Nêu phạm vi cụ thể khi biết, không mở rộng vô căn cứ.
4. **Tổ chức đã làm gì?** Chặn phiên, đặt lại mật khẩu bắt buộc, nâng cấp KDF, tăng giám sát, sửa điểm yếu hoặc cô lập hệ thống.
5. **Người dùng cần làm gì ngay?** Truy cập ứng dụng qua địa chỉ quen thuộc, đổi mật khẩu duy nhất, kiểm tra phiên/thiết bị, bật MFA và xem lại hoạt động nhạy cảm.
6. **Có cần đổi mật khẩu ở nơi khác?** Nếu đã tái sử dụng cùng mật khẩu, người dùng nên thay nó ở các dịch vụ khác thông qua trang chính thức của từng dịch vụ.
7. **Nếu không thực hiện được thì sao?** Hướng dẫn khôi phục tài khoản an toàn, kênh hỗ trợ và cách báo cáo hoạt động không phải do mình thực hiện.
8. **Khi nào có cập nhật tiếp?** Thông báo trạng thái điều tra và nơi cập nhật chính thức nếu có.

**Không bao giờ đưa mật khẩu gốc, recovery code, OTP, pepper, token phiên hoặc giá trị khôi phục có thể sử dụng vào nội dung thông báo.** Ngay cả khi một đội điều tra có khả năng biết mật khẩu đã lộ, không nên trích lại nó để “chứng minh” sự cố.

### Mẫu thông báo trong ứng dụng khi mật khẩu được chọn đã lộ

> Mật khẩu này từng xuất hiện trong dữ liệu mật khẩu bị lộ và có thể dễ bị người khác thử đoán. Hãy chọn một mật khẩu dài, duy nhất cho tài khoản này. Bạn có thể sử dụng trình quản lý mật khẩu để tạo và lưu mật khẩu mới.

Thông báo như vậy nằm ở đúng bước chọn mật khẩu, không khẳng định tài khoản bị chiếm. Sản phẩm nên chặn mật khẩu không đạt policy **trước khi tạo hash để lưu** nếu đang tạo credential mới.

### Mẫu cảnh báo khi có bằng chứng rủi ro trên tài khoản

> Chúng tôi phát hiện dấu hiệu hoạt động đăng nhập bất thường trên tài khoản của bạn. Để bảo vệ tài khoản, chúng tôi đã yêu cầu xác minh lại và có thể thu hồi các phiên liên quan. Vui lòng mở ứng dụng hoặc truy cập trang web chính thức theo địa chỉ bạn đã biết, kiểm tra hoạt động gần đây và đặt mật khẩu mới nếu được yêu cầu. Chúng tôi không bao giờ yêu cầu bạn gửi mật khẩu hoặc mã xác minh qua email hay cuộc gọi hỗ trợ.

Từng mệnh đề về hành động đã thực hiện **chỉ được dùng khi hệ thống thực sự làm được việc đó**; không viết “đã thu hồi mọi phiên” nếu mới chỉ gửi yêu cầu thu hồi vào một hàng đợi chưa hoàn tất.

### Mẫu thông báo sự cố xác nhận lộ password hash

> Điều tra bảo mật của chúng tôi đã xác nhận một số dữ liệu xác thực, bao gồm password hash, có thể đã bị truy cập trái phép. Password hash là giá trị dẫn xuất dùng để kiểm tra mật khẩu; nó không phải mật khẩu ở dạng dễ đọc, nhưng vẫn có nguy cơ bị dò đoán ngoại tuyến. Chúng tôi đang xác định phạm vi cụ thể và đã áp dụng các biện pháp bảo vệ tài khoản phù hợp. Vui lòng truy cập trung tâm bảo mật trong ứng dụng để xem trạng thái của bạn, thay mật khẩu nếu được yêu cầu và rà soát các phiên đăng nhập. Thông tin cập nhật sẽ được công bố qua kênh chính thức.

Thông báo này **chỉ là mẫu cấu trúc**. Phải sửa theo bằng chứng thật: nếu chắc chắn dữ liệu đã bị sao chép, không dùng ngôn ngữ mơ hồ “có thể”; nếu chưa biết ai bị ảnh hưởng, không tuyên bố tất cả đã bị ảnh hưởng. Có thể cần nêu thêm ngày sự cố, loại dữ liệu, nguy cơ và kênh hỗ trợ theo yêu cầu áp dụng.

## 7. Kênh gửi: đáng tin và không tạo thói quen phishing

Kẻ tấn công thường lợi dụng tin “mật khẩu bị lộ” để gửi email giả chứa nút đổi mật khẩu dẫn tới trang lấy cắp credential. Vì thế **cách gửi thông báo là một phần của mô hình đe dọa**.

### Nguyên tắc thông báo an toàn

- Khuyến khích người dùng **tự mở ứng dụng hoặc gõ địa chỉ website quen thuộc**, không phụ thuộc vào đường link rút gọn hoặc tên miền lạ trong email.
- Nếu dùng liên kết, chỉ dùng tên miền chính thức đã xác minh, đường dẫn rõ ràng, HTTPS và thiết kế chống chuyển hướng mở.
- Tránh đính kèm file yêu cầu chạy chương trình, cài extension hoặc nhập mật khẩu vào biểu mẫu bên ngoài ứng dụng.
- Email/SMS không yêu cầu người dùng **trả lời bằng mật khẩu, OTP, mã dự phòng, token reset hoặc ảnh chứa mã đăng nhập**.
- Có trung tâm bảo mật/trung tâm thông báo trong ứng dụng để người dùng tự đối chiếu cảnh báo nhận qua email.
- Bảo đảm địa chỉ gửi, hệ thống email và tên miền có cơ chế xác thực/chống giả mạo thích hợp, nhưng **không coi việc email “trông đúng” là bằng chứng tuyệt đối**.
- Thông báo đẩy chỉ hiển thị nội dung cần thiết vì màn hình khóa có thể bị người khác nhìn thấy.
- Tính đến người dùng sử dụng trình đọc màn hình, ngôn ngữ khác nhau hoặc không nhận được email kịp thời.

### Nếu kênh liên hệ đã bị chiếm?

Khi có dấu hiệu mailbox của chủ tài khoản cũng bị chiếm, **chỉ gửi email tới mailbox đó không bảo đảm chủ tài khoản đã được cảnh báo**. Đối thủ có thể đọc/xóa email và tiếp tục xin token reset.

Tùy mức rủi ro, có thể kết hợp thông báo trong ứng dụng, thiết bị/khóa đã đăng ký trước, kênh dự phòng đáng tin và quy trình hỗ trợ được kiểm soát. Không tự chuyển thông báo sang số điện thoại/email **vừa được người yêu cầu cung cấp trong một case recovery** mà xem đây là kênh độc lập đáng tin.

## 8. Liên kết thông báo với hành động bảo vệ có thể kiểm chứng

Một cảnh báo yêu cầu đổi mật khẩu sẽ thiếu tác dụng nếu người dùng phải tự tìm màn hình bị lỗi, hoặc nếu thao tác reset làm mất MFA và mở một đường chiếm quyền mới.

~~~mermaid
flowchart TD
    A["Tín hiệu mật khẩu bị lộ / hoạt động đáng ngờ"] --> B["Xác minh và phân loại rủi ro"]
    B --> C{"Nguy cơ cần can thiệp ngay?"}
    C -->|Có| D["Thu hồi phiên/giới hạn quyền/force reset theo policy"]
    C -->|Chưa đủ căn cứ| E["Theo dõi và đánh giá bổ sung"]
    D --> F["Ghi sự kiện và tạo thông báo phù hợp"]
    E --> F
    F --> G["Gửi qua kênh tin cậy + hiển thị trong ứng dụng"]
    G --> H["Người dùng mở trung tâm bảo mật chính thức"]
    H --> I["Xác minh quyền đổi/reset mật khẩu"]
    I --> J["Hash mật khẩu mới với salt mới và cost hiện hành"]
    J --> K["Commit credential và xử lý phiên/MFA"]
    K --> L["Thông báo hoàn tất + audit"]
~~~

**Không phải mọi tín hiệu đều phải force reset.** Ví dụ, một mật khẩu vừa được đề xuất nhưng chưa lưu có thể chỉ cần được từ chối tại form. Ngược lại, xác nhận plaintext password đã bị lộ có thể cần xử lý nghiêm ngặt hơn cảnh báo chung.

### Đổi mật khẩu có xác thực

Khi người dùng còn phiên đáng tin và biết mật khẩu hiện tại, luồng đổi thường:

1. Xác thực lại ở mức phù hợp; với tài khoản nhạy cảm có thể yêu cầu MFA.
2. Verify mật khẩu hiện tại bằng **hash đã lưu**, bao gồm salt và tham số cũ; **không sinh salt mới trong bước verify**.
3. Kiểm tra mật khẩu mới đủ dài, không nằm trong tập mật khẩu đã biết bị lộ và đáp ứng chính sách.
4. Sinh **salt CSPRNG mới** và tạo password hash bằng Argon2id/bcrypt/scrypt/PBKDF2 theo policy hiện hành.
5. Cập nhật bản ghi credential nguyên tử, dùng version/CAS để tránh ghi đè đổi mật khẩu đang xảy ra đồng thời.
6. Thu hồi/điều chỉnh phiên và token theo đánh giá rủi ro, gửi thông báo hoàn tất.

### Đặt lại mật khẩu khi không thể đăng nhập

Nếu tổ chức yêu cầu reset bắt buộc hoặc người dùng không còn quyền truy cập, sử dụng **luồng recovery** với thử thách đủ entropy, TTL, one-time use, kiểm soát rate limit và xác minh kênh sở hữu. GET vào link reset không được tự thay credential; email scanner có thể mở link. Khi hoàn tất, token được consume **nguyên tử** cùng việc ghi hash mới và điều chỉnh phiên.

Không gửi **mật khẩu tạm dạng plaintext** qua email rồi xem đó là cách khôi phục an toàn. Không cho nhân viên hỗ trợ tắt MFA chỉ vì người gọi biết email/ngày sinh hoặc nói đang gặp sự cố khẩn cấp.

## 9. Tại sao phải thay mật khẩu, không chỉ đổi salt?

Giả sử một bản sao password hash cũ đã bị đối thủ lấy. Sau đó dịch vụ rehash cùng plaintext với salt mới và cost lớn hơn:

~~~text
T0: leakedHash = bcrypt(P_old, salt_A, cost_weak)
T1: currentHash = Argon2id(P_old, salt_B, currentPolicy)
~~~

Hash hiện tại được bảo vệ tốt hơn, nhưng **bản sao T0 vẫn tồn tại**. Nếu đối thủ đoán được `P_old` từ dữ liệu T0, họ có thể thử chính mật khẩu đó trên tài khoản khi người dùng vẫn chưa đổi plaintext.

Vì thế phải phân biệt:

- **Nâng cấp hash:** thay thuật toán/cost/salt, cải thiện việc lưu trữ hiện tại; cần biết plaintext đúng tại thời điểm tạo.
- **Thay mật khẩu thực sự:** người dùng chọn một bí mật mới, duy nhất, không tiếp tục dựa vào `P_old` có nguy cơ đã bị lộ.
- **Thu hồi phiên:** hạn chế đối thủ tiếp tục dùng session/refresh token đã có.
- **MFA:** thêm lớp bảo vệ khi mật khẩu bị lộ, nhưng không cho phép bỏ qua việc đổi mật khẩu đã bị xác định không an toàn.

**Salt mới không khiến mật khẩu đã bị biết trở thành bí mật**. Nếu dữ liệu T0 từng bị sao chép, không có cách nào buộc đối thủ “quên” bản sao đó bằng việc cập nhật database hiện tại.

### Password hashing vẫn cần mạnh

| Thuật toán | Vai trò khi tạo hash mới sau sự cố | Điểm cần lưu ý |
|---|---|---|
| **Argon2id** | Lựa chọn thường được ưu tiên cho hệ thống mới, với salt/memory/time cost được kiểm chứng | Cần ngân sách RAM/CPU và giới hạn KDF đồng thời |
| **bcrypt** | Có thể phù hợp trong môi trường hỗ trợ, với salt tích hợp và cost được benchmark | Nhiều thư viện xử lý tối đa **72 byte đầu** của mật khẩu |
| **scrypt** | Password KDF hỗ trợ memory-hardness theo N/r/p | Cần theo dõi RAM và tương thích bản ghi |
| **PBKDF2-HMAC** | Có thể phù hợp với yêu cầu nền tảng/tuân thủ khi cấu hình đúng | Chủ yếu tốn CPU, cần salt riêng và iterations phù hợp |
| **MD5, SHA-1, SHA-256 trực tiếp** | Không phù hợp để tạo password hash từ mật khẩu con người | Tính quá nhanh và/hoặc không có salt/work factor cần thiết |

Không giảm work factor tự động khi có nhiều người đổi mật khẩu đồng thời sau sự cố. Thay vào đó, cần điều phối công suất, ưu tiên các đường đăng nhập hợp lệ, rate limit và KDF queue hữu hạn.

## 10. Thông báo không được để lộ mật khẩu hoặc dữ liệu nhạy cảm

Việc đối chiếu mật khẩu với nguồn dữ liệu rò rỉ có thể tự tạo rủi ro nếu triển khai bất cẩn.

**Không nên:**

- Gửi plaintext mật khẩu người dùng tới dịch vụ tra cứu bên ngoài mà chưa có mô hình bảo vệ/ủy quyền thích hợp.
- Ghi mật khẩu, raw reset token, pepper hoặc full credential vào email, log, tracing, analytics hay ticket hỗ trợ.
- Lưu danh sách plaintext mật khẩu người dùng “đã bị lộ” trong database báo cáo nội bộ để thuận tiện xử lý.
- Gửi hash của mật khẩu hiện tại ra ngoài một cách tùy tiện rồi nghĩ rằng hash luôn vô hại; một hàm hash nhanh không salt vẫn có thể bị đoán từ điển.
- Cho client tùy ý điều khiển URL dịch vụ kiểm tra hoặc địa chỉ email nhận thông báo.

**Có thể cân nhắc:**

- Dùng tập dữ liệu kiểm tra cục bộ được quản lý an toàn, có chính sách cập nhật, quyền truy cập và nguồn tin cậy.
- Dùng một giao thức tra cứu hạn chế tiết lộ (ví dụ thiết kế **k-anonymity bằng tiền tố hash**) khi cần truy vấn tập mật khẩu đã lộ ở nguồn ngoài, sau khi đã đánh giá cách thức hoạt động, metadata và rủi ro riêng tư.
- Giữ việc kiểm tra trong đường xử lý bảo vệ, không lưu plaintext lâu hơn cần.
- Lưu một **trạng thái rủi ro hoặc policy decision** cần thiết thay vì mật khẩu, như `password_rotation_required` và phiên bản quy tắc phát hiện.

Đối với cơ chế tra cứu theo tiền tố hash, điều quan trọng là **không gửi toàn bộ hash hoặc plaintext theo mặc định**, không coi cơ chế hạn chế tiết lộ là ẩn danh hoàn hảo, và phân biệt hash nhanh dùng làm **chỉ mục tập rò rỉ** với password KDF dùng **lưu credential**. Nếu một nguồn sử dụng SHA-1 cho phép tra cứu tập mật khẩu đã lộ, điều đó **không** làm SHA-1 trực tiếp trở thành thuật toán lưu mật khẩu an toàn.

## 11. Chống phishing trong thông báo và bộ phận hỗ trợ

Đối thủ có thể tạo thông báo giả rất giống thông báo thật và yêu cầu “xác minh tài khoản trong 10 phút” bằng một trang đăng nhập không chính thức.

Để giảm nguy cơ người dùng bị lừa:

| Thiết kế thông báo | Mức rủi ro | Cách làm tốt hơn |
|---|---|---|
| Email yêu cầu người dùng trả lời bằng mật khẩu hiện tại | Rất nguy hiểm | Không bao giờ thu mật khẩu qua email/chat/support |
| Email chứa link rút gọn hoặc domain khác lạ | Dễ bị giả mạo/khó kiểm tra | Hướng dẫn mở ứng dụng hoặc gõ địa chỉ chính thức |
| Đính kèm “công cụ kiểm tra mật khẩu” phải cài | Có thể là malware | Dùng tính năng được tích hợp trong sản phẩm chính thức |
| Support yêu cầu đọc OTP hoặc recovery code | Tạo đường chiếm quyền | Bí mật chỉ nhập trong luồng xác thực chuyên dụng |
| Thông báo chỉ có câu “hành động ngay hoặc mất tài khoản” | Áp lực khiến người dùng bỏ qua kiểm tra | Nêu hành động, lý do, mức độ khẩn và cách kiểm chứng |
| Tin nhắn không xuất hiện ở trung tâm bảo mật | Khó xác thực tính chính thức | Cung cấp trạng thái sự kiện trong ứng dụng khi khả thi |

**Sự khẩn cấp phải là lý do hành động có kiểm chứng, không phải lý do giảm tiêu chuẩn xác thực.** Khi hỗ trợ người dùng không thể truy cập email hoặc MFA, cần quy trình account recovery đủ tin cậy, không tắt bảo vệ chỉ vì người gọi kể đúng thông tin cá nhân.

## 12. Không biến thông báo thành công cụ spam hoặc liệt kê tài khoản

Các endpoint như `/forgot-password`, `/send-security-alert` hoặc `/resend-verification` có thể bị gọi nhiều lần để:

- Gửi hàng nghìn email/SMS tới một nạn nhân.
- Dò xem email nào có tài khoản qua response khác nhau.
- Tạo nhiều reset token rồi làm nhầm lẫn thứ tự email đến.
- Tiêu tốn ngân sách email, KDF, database hoặc support.

Biện pháp nên có:

1. **Rate limit đa chiều:** theo nguồn, tài khoản hoặc định danh mục tiêu đã chuẩn hóa, luồng, loại thông báo và quota toàn dịch vụ.
2. **Deduplication/cooldown:** gộp nhiều yêu cầu giống nhau trong một khoảng hợp lý mà không chặn thông báo quan trọng thật.
3. **Idempotency:** retry của hệ thống gửi không làm phát trùng vô hạn.
4. **Phản hồi trung tính:** với endpoint công khai, không lộ email có tồn tại hay không chỉ qua body/HTTP status/timing.
5. **Tách sự kiện bảo mật được hệ thống phát hiện** với yêu cầu resend do client gọi; client không được tự tạo cảnh báo “mật khẩu bị lộ” được xem là chính thức.
6. **Hạn mức chi phí KDF:** nếu flow có bước đổi/reset mật khẩu, không để request chưa xác thực chạy Argon2id/scrypt vô hạn.

Không dùng rate limit như lý do bỏ gửi **một cảnh báo sự cố thực sự quan trọng**. Cần chính sách ưu tiên/hàng đợi và đường dự phòng phù hợp khi một kênh liên hệ không thể gửi.

## 13. Theo dõi trạng thái thông báo: gửi không đồng nghĩa nhận được

Một thông báo có thể được **tạo**, **xếp hàng**, **chuyển tới nhà cung cấp email**, **giao tới mailbox**, **được mở** hoặc **được người dùng hành động**. Các trạng thái này không đồng nghĩa.

~~~mermaid
stateDiagram-v2
    [*] --> CREATED: Quyết định thông báo
    CREATED --> QUEUED: Ghi outbox
    QUEUED --> PROVIDER_ACCEPTED: Nhà cung cấp nhận yêu cầu
    PROVIDER_ACCEPTED --> DELIVERED: Có tín hiệu giao thành công
    PROVIDER_ACCEPTED --> BOUNCED: Giao thất bại
    QUEUED --> RETRY_PENDING: Lỗi gửi có thể thử lại
    RETRY_PENDING --> PROVIDER_ACCEPTED: Retry theo quota
    DELIVERED --> ACTIONED: Người dùng thực hiện bước bảo vệ
    DELIVERED --> UNCONFIRMED: Chưa quan sát thấy hành động
    BOUNCED --> ALTERNATE_CHANNEL: Xử lý kênh khác theo policy
~~~

**Không được tuyên bố “đã thông báo thành công tới tất cả người dùng” chỉ vì insert event hoặc gọi API gửi mail trả HTTP 202.** Nhà cung cấp có thể nhận request nhưng email bị bounce, đưa vào spam hoặc đến khi đã muộn. Ngược lại, dữ liệu “email đã mở” cũng không chứng minh người thật đã đọc: trình quét mail và chặn ảnh theo dõi có thể làm số liệu sai.

### Mô hình dữ liệu khái niệm

~~~text
credential_security_event
  event_id
  account_id
  event_type                 # breached-password-match / suspected-ATO / confirmed-incident
  evidence_level
  observed_at
  policy_version
  required_action            # rotate / reset / review / notify-only
  action_state               # pending / enforced / resolved

security_notification
  notification_id
  event_id
  account_id
  template_version
  channel
  recipient_reference        # Không nhất thiết lưu email plaintext trong log.
  delivery_state
  created_at
  last_attempt_at
  provider_reference
  dedupe_key

security_outbox
  message_id
  notification_id
  delivery_payload_reference # Không chứa mật khẩu, OTP hoặc token.
  retry_count
  next_attempt_at
~~~

Schema chỉ dùng để dạy cách tách **quyết định bảo mật**, **thông báo** và **hành vi thực thi**. Không tự suy trạng thái `ACTIONED` chỉ từ việc người dùng đã mở email. Phải xác định bằng hành động đáng tin như **credential_version tăng sau commit đổi mật khẩu**, và theo chính sách có thể còn cần xử lý phiên/MFA.

### Tính nhất quán khi gửi thông báo

Khi hệ thống bắt buộc đặt lại mật khẩu do sự cố, có thể ghi **trạng thái bắt buộc reset** và **outbox notification** trong một transaction ngắn. Worker gửi thư bất đồng bộ qua queue có quota và retry. Quyền đăng nhập bị hạn chế phải được **enforce bởi hệ thống xác thực**, không phụ thuộc email đã gửi hay chưa.

Với token reset, phải tách thông báo cảnh báo khỏi **token dùng để khôi phục**. Nếu gửi liên kết khôi phục, nó cần entropy cao, TTL, single-use, bảo vệ URL và chính sách chống resend abuse. Email thông báo không nên tự cấp một phiên đầy đủ quyền.

## 14. Mã giả: phân loại rủi ro và kích hoạt thông báo

Mã giả minh họa luồng **quyết định và gửi thông báo**. Nó không quy định thứ tự chính xác cho mọi sự cố, và không được coi là code production.

~~~text
function processCredentialRiskSignal(signal):
    requireTrustedSignalSourceAndSchema(signal)
    if isDuplicateSignal(signal.id):
        return alreadyProcessed()

    assessment = classifyEvidenceAndRisk(signal)
    # Không tự biến một breach-list match thành confirmed account takeover.
    requireApprovedPolicyVersion(assessment.policyVersion)

    accountScope = determineAffectedAccountsWithEvidence(assessment)
    for account in accountScope:
        action = chooseProportionateProtection(account, assessment)

        begin short transaction
            recordSecurityEvent(
                account.id,
                assessment.evidenceLevel,
                assessment.safeSummary,
                action,
                assessment.policyVersion
            )
            if action.requiresPasswordRotation:
                markRotationRequiredAndAdvanceSecurityEpoch(account)
            if action.requiresSessionRevocation:
                markRevocationRequirementWithEffectivePolicy(account)
            enqueueSecurityNotificationOutbox(
                account,
                approvedTemplateFor(assessment, action),
                dedupeKey = securityEventAndRecipientKey()
            )
        commit

    return acceptedForDeliveryAndMonitoring()

function deliverSecurityNotification(outboxEvent):
    enforceDeliveryQuotaAndRetryPolicy(outboxEvent)
    recipient = resolveTrustedContactChannel(outboxEvent.accountId)
    message = renderVersionedTemplateWithoutSecrets(outboxEvent)
    sendViaApprovedProvider(message, recipient)
    recordProviderAcceptedOrError()
    # Không ghi DELIVERED chỉ vì provider nhận request.

function completeRequiredPasswordReset(accountId, recoveryProof, newPassword):
    requireValidRecoveryAuthorityAndRateLimits(recoveryProof)
    validateNewPasswordAndBreachedPasswordPolicy(newPassword)
    withBoundedKdfPermit():
        replacement = currentPasswordHasher.hash(
            newPassword, approvedCurrentHashPolicy
        ) # Salt CSPRNG mới.

    begin short transaction
        requireRecoveryProofStillValidUnusedAndUnexpired(recoveryProof)
        consumeProofAndReplaceCredentialAtomically(accountId, replacement)
        advanceCredentialVersionAndRevocationState(accountId)
        enqueuePasswordChangedNoticeWithoutSecrets(accountId)
    commit

    return safeCompletionResponse()
~~~

**Điểm cần chú ý:** token recovery có thể hết hạn trong lúc tính KDF, nên quyền thay mật khẩu phải được **kiểm tra lại khi commit**. Nếu update thất bại, không được coi token đã dùng thành công hay email “đổi mật khẩu hoàn tất” là sự thật. Với phiên được yêu cầu thu hồi, các dịch vụ nhận token phải thực thi đúng epoch/revocation; không chỉ ghi cờ trong database mà vẫn chấp nhận access token cũ vô thời hạn.

## 15. Giám sát sau thông báo: điều gì chứng tỏ rủi ro đã giảm?

Không nên dùng “tỷ lệ email được mở” làm thước đo duy nhất. Một hệ thống cần các chỉ số sát với **hành động bảo vệ thực**:

| Chỉ số | Ý nghĩa | Giới hạn diễn giải |
|---|---|---|
| Số account xác định thuộc phạm vi ảnh hưởng | Cơ sở để biết ai cần thông báo | Phạm vi có thể thay đổi khi điều tra |
| Tỷ lệ event đã ghi outbox | Đo khả năng tạo yêu cầu gửi | Không chứng minh giao được email |
| Tỷ lệ provider accepted/delivered/bounced | Quan sát kênh gửi | Delivered không đồng nghĩa được đọc |
| Thời gian từ phát hiện tới áp dụng force reset hoặc thu hồi phiên | Đo tốc độ biện pháp giảm nguy cơ | Cần biết biện pháp có hiệu lực ở downstream hay không |
| Tỷ lệ người dùng đã thay password sau thông báo | Cho biết tiến độ hành động | Không chứng minh mật khẩu mới đủ mạnh nếu policy yếu |
| Tỷ lệ bật MFA sau cảnh báo | Đo hành động bảo vệ bổ sung | Không thay thế rotation của mật khẩu đã lộ |
| Các lần đăng nhập trái phép bị ngăn | Tín hiệu hiệu quả của kiểm soát | Cần phân biệt bot traffic và tài khoản thực sự bị chiếm |
| Số ticket hỗ trợ và thời gian phục hồi | Đánh giá tác động tới người dùng | Mức cao có thể do hệ thống reset quá nhiều |
| Tỷ lệ phản hồi nghi ngờ phishing | Nhận diện chiến dịch giả thông báo | Không lưu nội dung chứa bí mật do người dùng vô tình gửi |
| Tỷ lệ chặn nhầm / người dùng không thể truy cập | Đánh giá chi phí của chính sách phòng ngừa | Không dùng bảo mật làm lý do khóa người dùng vô thời hạn |

Thông tin đo lường và log không được chứa plaintext password, recovery code, token, pepper hay toàn bộ credential hash một cách không cần thiết. Nếu cần lưu bằng chứng sự cố, giới hạn quyền đọc, thời hạn lưu và mục đích sử dụng.

## 16. Xử lý người dùng không đọc được thông báo hoặc không thể đăng nhập

Một thông báo chỉ qua email sẽ không hiệu quả nếu người dùng đã mất mailbox, hộp thư bị chiếm hoặc các email giao không thành công. Kịch bản cần xem xét:

- **Email bounce:** thử kênh liên lạc khác đã đăng ký từ trước theo policy; không gửi bí mật tới địa chỉ mới tùy tiện.
- **Người dùng đang ở nước ngoài hoặc không có SIM:** có phương thức recovery khác hoặc hỗ trợ theo rủi ro, không buộc dùng một OTP SMS duy nhất.
- **Tài khoản quyền cao:** cần quy trình phục hồi có assurance cao hơn, không tự hủy MFA qua support cơ bản.
- **Người dùng sử dụng công cụ trợ năng:** thông báo và luồng đổi mật khẩu hỗ trợ đọc màn hình, bàn phím và lựa chọn thay thế hợp lý.
- **Force reset diện rộng:** phân bổ tài nguyên KDF và email để người dùng hợp lệ không bị mắc kẹt trong hàng đợi không giới hạn.
- **Tài khoản không hoạt động lâu năm:** có chính sách giữ trạng thái rủi ro/force reset khi quay lại, không xem không mở email là đã hoàn tất.

Nếu người dùng phản hồi rằng “tôi không yêu cầu đổi mật khẩu”, đó là một **tín hiệu bảo mật đáng điều tra**. Không yêu cầu họ gửi mật khẩu hoặc OTP cho nhân viên để kiểm chứng phản hồi; hướng dẫn vào trung tâm bảo mật qua ứng dụng chính thức.

## 17. Bài tập tình huống

### Tình huống A — Mật khẩu xuất hiện trong corpus, nhưng không có bằng chứng xâm nhập

Hệ thống đối chiếu khi người dùng chọn mật khẩu mới và thấy nó xuất hiện trong dữ liệu đã bị lộ. Nhóm định gửi email: “Tài khoản của bạn đã bị hacker chiếm.”

**Phân tích:** Kết luận quá mức. Nên từ chối mật khẩu ngay tại form, giải thích rằng mật khẩu này không phù hợp vì từng xuất hiện trong dữ liệu lộ, và hướng dẫn chọn mật khẩu duy nhất. Chưa có căn cứ nói tài khoản hiện tại đã bị chiếm quyền.

### Tình huống B — Database hash nội bộ bị sao chép

Điều tra xác nhận một bảng credential sử dụng bcrypt cost cũ đã bị truy cập trái phép. Đội truyền thông định viết: “Không lo vì mật khẩu đã được mã hóa.”

**Phân tích:** Password hashing không phải mã hóa có thể giải mã, và hash vẫn có nguy cơ bị dò đoán ngoại tuyến. Thông báo phải mô tả đúng việc hash/salt bị ảnh hưởng, đánh giá sức mạnh cost và chính sách salt, các bước khắc phục và yêu cầu người dùng thay mật khẩu theo mức nguy cơ. Không nói tất cả plaintext đã lộ nếu chưa có bằng chứng.

### Tình huống C — Email cảnh báo chứa nút trên domain mới

Sau sự cố, nhóm marketing dùng một tên miền gửi chiến dịch chưa từng được người dùng biết, kèm nút “Nhập lại mật khẩu”.

**Phân tích:** Dễ bị nhầm với phishing và tạo thói quen nguy hiểm. Nên xác thực tên miền, dùng thông báo trong ứng dụng, hướng dẫn người dùng mở trang chính thức tự gõ, và không đặt biểu mẫu nhập mật khẩu trên website bên thứ ba.

### Tình huống D — Đã gửi email nhưng chưa thu hồi token

Nhân viên vận hành báo “đã bảo vệ tất cả tài khoản” sau khi hàng đợi email nhận 50.000 event. Refresh token của một số tài khoản vẫn đang hoạt động.

**Phân tích:** Gửi cảnh báo không đồng nghĩa vô hiệu hóa phiên. Cần phân biệt trạng thái outbox/provider/delivery và **đã thực thi thu hồi**. Xác minh các dịch vụ tiêu thụ token tôn trọng session epoch/revocation policy.

### Tình huống E — Rehash nhưng giữ nguyên mật khẩu đã biết bị lộ

Hệ thống đổi từ PBKDF2 iterations thấp sang Argon2id, salt mới nhưng không yêu cầu người dùng thay mật khẩu từng nằm trong một vụ lộ đã xác nhận.

**Phân tích:** Hash mới chống tấn công ngoại tuyến tốt hơn, nhưng nếu mật khẩu gốc đã được biết hoặc nằm trong tập ứng viên phổ biến, kẻ tấn công vẫn có thể thử nó trực tuyến hay ở hệ thống khác. Với mật khẩu đã xác định không an toàn, cần **thay bí mật thực sự** và bổ sung kiểm soát đăng nhập.

### Tình huống F — Link reset bị mở bởi bộ quét email

Tổ chức gửi email đổi mật khẩu bắt buộc. Một email scanner truy cập link GET và backend tự động tiêu thụ token.

**Phân tích:** Người dùng thật có thể nhận “link đã sử dụng”. GET nên chỉ hiển thị trang; việc consume token và cập nhật credential cần xảy ra sau POST có chủ ý, kiểm tra lại TTL/one-time và giao dịch nguyên tử.

### Tình huống G — Thông báo quá nhiều khiến người dùng bỏ qua

Hệ thống gửi lại email “mật khẩu có thể bị lộ” mỗi lần một tín hiệu cùng loại xuất hiện, kể cả khi đã có event chưa xử lý.

**Phân tích:** Cần dedupe theo event/account/chính sách và cooldown phù hợp. Có thể gom thông tin trạng thái trong trung tâm bảo mật, nhưng không nên chặn hoàn toàn cảnh báo mức nguy cơ tăng cao hoặc đã có xác nhận chiếm quyền mới.

### Tình huống H — Support yêu cầu đọc OTP để “xác nhận thông báo”

Người dùng gọi hỗ trợ vì nhận tin mật khẩu bị lộ. Nhân viên định yêu cầu họ đọc mã xác minh vừa nhận để nhanh chóng khóa tài khoản.

**Phân tích:** Việc yêu cầu OTP qua cuộc gọi tạo tiền lệ dễ bị lừa đảo và có thể giúp chiếm quyền. Sử dụng workflow xác minh chuyên dụng; nhân viên không cần nghe hoặc lưu bí mật. Có cơ chế khóa theo rủi ro được phân quyền và audit riêng.

### Tình huống I — Thông báo tới email cũ sau khi đối thủ đổi email khôi phục

Đối thủ đã thay email account và yêu cầu reset; tổ chức chỉ gửi cảnh báo đến email mới.

**Phân tích:** Email mới có thể do đối thủ kiểm soát. Hành động thay kênh khôi phục là sự kiện nhạy cảm cần thông báo tới **kênh tin cậy trước khi thay đổi** khi khả thi, cùng cơ chế phản đối. Không tự cho rằng email hiện tại luôn độc lập với sự cố.

## 18. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Mật khẩu mới trùng tập đã lộ | Chặn hoặc xử lý theo policy và hiện thông báo đúng mức, không khẳng định ATO |
| Kết quả kiểm tra không tìm thấy mật khẩu | Không tuyên bố “chắc chắn chưa từng bị lộ” |
| Phát hiện nguy cơ qua nguồn chưa xác thực | Không phát cáo buộc sự cố đã xác nhận; chuyển điều tra đúng quy trình |
| Xác nhận lộ password hash nhưng không có plaintext | Mô tả đúng dữ liệu hash, salt, nguy cơ offline; không nói đã lộ plaintext |
| Xác nhận mật khẩu plaintext bị ảnh hưởng | Có phản ứng khẩn cấp tương ứng, yêu cầu đặt lại và quản lý phiên |
| Tài khoản có MFA và nghi ngờ ATO | Không coi MFA là lý do bỏ qua rủi ro mật khẩu/session đã lộ |
| Thông báo trong ứng dụng, email và trang chính thức | Nội dung nhất quán, đường truy cập đáng tin, không yêu cầu gửi mật khẩu/OTP |
| Email provider chỉ trả accepted | Không tự ghi nhận delivered hoặc user actioned |
| Email bounce hoặc không có kênh hợp lệ | Có đường fallback/escalation theo policy, không gửi tới email mới không chứng minh |
| Đối thủ spam API resend/security alert | Rate limit, dedupe, quota và chống enumeration hoạt động |
| Retry outbox nhiều lần | Không tạo thông báo trùng vô hạn; có trạng thái và idempotency |
| Mật khẩu mới sau cảnh báo | KDF được phê duyệt, salt mới, cost hiện hành; verify đúng |
| Mật khẩu cũ đã bị lộ | Có chính sách thay **plaintext secret**, không chỉ rehash |
| Token reset hết hạn, sai mục đích, đã dùng | Từ chối an toàn; không thể replay |
| Email scanner mở link GET | Không tự consume token hoặc đổi credential |
| Hai request reset cùng token đồng thời | Tối đa một transaction cập nhật credential thành công |
| Thay đổi credential xung đột với rehash | CAS tránh ghi đè mật khẩu mới hoặc khôi phục mật khẩu cũ |
| Forced reset đang bật nhưng email chưa đến | Quyền đăng nhập được enforce từ trạng thái bảo mật, không phụ thuộc email |
| Thu hồi phiên/refresh token sau sự cố | Chính sách áp dụng cả các dịch vụ tiêu thụ token, không chỉ database |
| Tài khoản không tồn tại | Phản hồi công khai không lộ trạng thái qua body/status/timing dễ đoán |
| KDF pool quá tải khi nhiều người reset | Hàng đợi hữu hạn, không giảm work factor hoặc lưu plaintext |
| Thông báo tới kênh cũ sau đổi recovery email | Có cơ chế cảnh báo/phản đối phù hợp |
| Support xử lý người dùng báo phishing | Không yêu cầu mật khẩu/OTP qua chat, có quy trình xác minh chuẩn |
| Người dùng không thể truy cập email/MFA | Có đường recovery đủ tin cậy, không mở lối tắt bỏ xác thực |
| Log, queue, analytics và crash reports | Không chứa plaintext password, recovery code, raw token, pepper |
| Phạm vi sự cố thay đổi sau kết quả điều tra | Có thể cập nhật thông báo với phiên bản và thời điểm rõ ràng |
| Kiểm tra quyền dữ liệu và audit | Chỉ người có quyền xem dữ liệu nhạy cảm; bảo vệ lịch sử quyết định |

Kiểm thử cần gồm **unit test cho phân loại/cấp độ bằng chứng**, **integration test cho workflow credential và thông báo**, **load test cho reset hàng loạt**, thử nghiệm về UX/phishing và diễn tập sự cố với bộ phận hỗ trợ, pháp lý, an toàn thông tin. Một email được gửi thành công trong môi trường test **không chứng minh** rằng người dùng đã được bảo vệ.

## 19. Checklist triển khai thông báo về mật khẩu bị lộ

- [ ] Đã phân biệt breach-list match, nghi ngờ credential stuffing, ATO, lộ hash nội bộ và lộ plaintext thực tế.
- [ ] Nội dung thông báo ghi rõ mức chắc chắn, phạm vi được xác minh và điều còn đang điều tra.
- [ ] Hành động bảo vệ khẩn cấp không bị trì hoãn chỉ để hoàn tất bản tường thuật, nhưng cũng không tuyên bố quá mức.
- [ ] Đã xác định kênh, thời điểm và yêu cầu pháp lý/hợp đồng áp dụng cho sự cố.
- [ ] Thông báo hướng dẫn người dùng mở ứng dụng/trang chính thức, không yêu cầu gửi mật khẩu hay OTP qua email/chat.
- [ ] Có thông báo trong ứng dụng/trung tâm bảo mật để kiểm tra tính chính thức của cảnh báo khi khả thi.
- [ ] Có bước rõ ràng để chọn mật khẩu mới, duy nhất và kiểm tra mật khẩu đã lộ, tránh tái sử dụng trên dịch vụ khác.
- [ ] Hash mới dùng Argon2id/bcrypt/scrypt/PBKDF2 được phê duyệt với salt CSPRNG mới và work factor benchmark.
- [ ] Có quy trình đổi hoặc reset với token TTL/single-use, bảo vệ MFA và chống social engineering qua support.
- [ ] Có chính sách thu hồi phiên, refresh token và xử lý tài khoản quyền cao khi rủi ro tương ứng.
- [ ] Không coi rehash với salt mới là cách xóa rủi ro của bản sao hash cũ đã bị lộ.
- [ ] Kết quả kiểm tra mật khẩu đã lộ không làm lộ plaintext hoặc hash đầy đủ ra bên thứ ba khi không cần thiết.
- [ ] Có phân quyền, rate limit, quota email/SMS, dedupe và cơ chế chống account enumeration.
- [ ] Sự kiện bảo mật, trạng thái force reset, outbox và trạng thái delivery được ghi/đồng bộ nhất quán.
- [ ] Không ghi “đã thông báo” khi chỉ mới queue email; có đo bounce, retry và đường liên hệ thay thế.
- [ ] Có metric tiến độ thay mật khẩu và xử lý phiên, không chỉ email open/click rate.
- [ ] Có kịch bản cho người dùng không nhận email, mất MFA, account đặc quyền và cảnh báo giả mạo.
- [ ] Dữ liệu audit/telemetry không chứa plaintext password, OTP, recovery token hoặc pepper.
- [ ] Đã kiểm thử sự cố giả, race condition, thử thách đã dùng, tải reset lớn, false positive và thay đổi phạm vi điều tra.

**Kết luận:** Khi mật khẩu có nguy cơ bị lộ, thông báo cho người dùng phải **đúng bằng chứng, đúng mức khẩn cấp, đúng kênh và gắn với hành động thực sự giảm nguy cơ**. Việc mật khẩu trùng một tập dữ liệu rò rỉ không tự chứng minh tài khoản đã bị chiếm; lộ password hash không đồng nghĩa chắc chắn plaintext đã bị đọc. Tổ chức cần mô tả minh bạch các khác biệt này, hướng dẫn chọn mật khẩu duy nhất, dùng password KDF có salt mới và work factor thích hợp, bảo vệ reset/MFA và thu hồi phiên khi cần. **Thông báo bảo mật không phải một email để hoàn thành KPI, mà là một phần của vòng đời khôi phục và bảo vệ quyền truy cập của người dùng.**
