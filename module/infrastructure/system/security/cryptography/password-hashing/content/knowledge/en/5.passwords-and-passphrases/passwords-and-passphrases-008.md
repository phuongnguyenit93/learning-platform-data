# Tránh quy tắc gây phản tác dụng

## 1. Bài toán: chính sách mật khẩu có thể làm giảm an toàn

Trong chương **Mật khẩu và passphrase** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chúng ta cần biết cách tạo, lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa; lựa chọn Argon2id, bcrypt, scrypt hoặc PBKDF2; dùng salt, điều chỉnh chi phí, nâng cấp hash và bảo vệ luồng đăng nhập. Nhưng ngay cả khi tầng lưu trữ làm đúng, **chính sách đặt mật khẩu thiếu hợp lý vẫn có thể khiến người dùng tạo ra những bí mật dễ đoán hoặc tái sử dụng**.

Một chính sách phản tác dụng thường có hai đặc điểm: nó tạo thêm phiền toái cho người dùng, nhưng lại **không làm tăng đáng kể chi phí của kẻ tấn công**. Chẳng hạn, bắt đổi mật khẩu sau mỗi 30 ngày có thể khiến nhiều người sửa hậu tố tháng; bắt có chữ hoa, chữ thường, số và ký tự đặc biệt có thể dẫn đến mẫu `Matkhau2026!`; cấm dán mật khẩu làm việc sử dụng trình quản lý mật khẩu khó khăn hơn.

Bài này hướng đến ba năng lực:

1. Nhận diện quy tắc nào khiến người dùng chọn mật khẩu dễ đoán, khó sử dụng hoặc làm phát sinh lỗ hổng trong quá trình xác minh.
2. Thay quy tắc hình thức bằng những kiểm soát có tác dụng với **đoán trực tuyến**, **đoán ngoại tuyến** và **mật khẩu đã bị lộ**.
3. Đưa ra và kiểm thử một chính sách mật khẩu/passphrase có thể vận hành cùng hệ thống password hashing an toàn.

**Nguyên tắc cốt lõi:** Hãy đánh giá một quy tắc theo tác động thực tế lên **khả năng đoán trúng, mức độ tái sử dụng, khả năng dùng công cụ quản lý mật khẩu, hành vi đăng nhập và chi phí vận hành**. Việc một mật khẩu vượt qua biểu thức chính quy không chứng minh nó khó đoán.

## 2. Hiểu đúng mô hình đe dọa trước khi viết quy tắc

| Tình huống | Điều kẻ tấn công có thể làm | Kiểm soát trực tiếp hữu ích |
| --- | --- | --- |
| Đoán mật khẩu **trực tuyến** qua API | Gửi nhiều lần thử vào hệ thống đăng nhập | Giới hạn thử theo nhiều tín hiệu, phát hiện bất thường, MFA/passkeys, phản hồi chung |
| Đoán mật khẩu **ngoại tuyến** khi có DB hash | Tự thử ứng viên trên phần cứng của mình; không đi qua API | Mật khẩu khó đoán, salt ngẫu nhiên, KDF chuyên dụng với cost phù hợp, pepper nếu có kế hoạch quản lý tốt |
| **Credential stuffing** | Dùng tên đăng nhập/mật khẩu đã lộ ở dịch vụ khác | Mật khẩu duy nhất mỗi dịch vụ, kiểm tra mật khẩu đã lộ, MFA/passkeys, phát hiện lạm dụng |
| **Phishing** hoặc mã độc | Lấy trực tiếp mật khẩu hoặc phiên đăng nhập | Xác thực chống phishing khi có thể, quản lý phiên, giáo dục người dùng, kiểm soát thiết bị |
| **Từ chối dịch vụ** nhắm vào đăng nhập | Gửi nhiều yêu cầu làm cạn CPU/RAM KDF, hoặc cố ý khóa tài khoản người khác | Giới hạn tải xác minh, hàng đợi/worker pool, chính sách chặn mềm và phục hồi hợp lý |

Một password hash tốt **không** bù cho mật khẩu đã bị lừa lấy hoặc tái sử dụng. Tương tự, CAPTCHA hay rate limiting **không** chặn được việc thử mật khẩu ngoại tuyến khi kẻ tấn công đã có bản sao hash.

Sự phân biệt này giúp tránh đưa ra các quy tắc chỉ để tạo cảm giác nghiêm ngặt. Mỗi quy tắc phải trả lời được: **nó giảm xác suất tấn công thành công ở nhánh nào và gây ra chi phí gì cho người dùng?**

## 3. Những quy tắc thường gây phản tác dụng

### 3.1. Bắt buộc đủ nhóm ký tự

**Quy tắc thường gặp:** “Mật khẩu phải có ít nhất một chữ hoa, một chữ thường, một chữ số và một ký tự đặc biệt.”

**Vì sao có thể phản tác dụng?** Người dùng thường đáp ứng bằng một cấu trúc dự đoán được: viết hoa chữ đầu, thay vài chữ bằng số, thêm năm hiện tại và dấu `!` ở cuối. Các công cụ dò đoán có thể ưu tiên những phép biến đổi này. Trong khi đó, một passphrase dài do bộ sinh chọn ngẫu nhiên chỉ gồm các từ và dấu cách có thể bị từ chối, dù cách sinh của nó tốt.

**Thay thế:**

- Ưu tiên **độ dài phù hợp**, mật khẩu **duy nhất** và việc **loại bỏ các lựa chọn phổ biến, đã rò rỉ hoặc gắn chặt với ngữ cảnh tài khoản**.
- Cho phép ký tự đa dạng nhưng không ép người dùng phải sử dụng tất cả các loại.
- Khuyến khích trình quản lý mật khẩu sinh mật khẩu ngẫu nhiên hoặc passphrase được chọn ngẫu nhiên từ danh sách từ.
- Khi cần hiển thị đánh giá độ mạnh, dùng công cụ ước lượng khả năng bị đoán có xét mẫu phổ biến, không chấm điểm đơn thuần bằng số nhóm ký tự.

Ví dụ, `MatKhau2026!` có thể vượt qua nhiều regex nhưng vẫn đi theo mẫu dễ đoán. Ngược lại, một chuỗi dài gồm các ký tự được chọn **đồng đều bằng CSPRNG** có thể khó đoán dù không chứa dấu `!`. Không thể khẳng định entropy của một mật khẩu tự nghĩ chỉ từ hình thức của nó.

### 3.2. Ép đổi mật khẩu định kỳ dù không có dấu hiệu rủi ro

**Quy tắc thường gặp:** “Mọi tài khoản phải đổi mật khẩu mỗi 30, 60 hoặc 90 ngày.”

**Vì sao có thể phản tác dụng?** Khi phải nhớ quá nhiều lần đổi, người dùng dễ chọn mật khẩu gốc rồi tăng số ở cuối, ghi ra nơi không an toàn hoặc dùng lại cùng bí mật giữa các hệ thống. Mật khẩu `...01!`, `...02!`, `...03!` không tạo ra những bí mật độc lập khó đoán nếu quy tắc chuyển đổi đã rõ.

**Thay thế:** Yêu cầu đổi mật khẩu **khi có bằng chứng hoặc nghi ngờ mật khẩu đã bị lộ**, sự kiện chiếm tài khoản, yêu cầu phục hồi, hoặc khi thực sự cần theo chính sách rủi ro. Hỗ trợ cơ chế khôi phục an toàn, thu hồi phiên thích hợp và MFA. Môi trường có yêu cầu pháp lý hoặc hợp đồng đặc thù vẫn phải tuân thủ nghĩa vụ áp dụng, nhưng nên ghi rõ lý do và biện pháp giảm tác động.

Đừng nhầm **nâng cấp cost của Argon2id** với **buộc người dùng đổi mật khẩu**. Có thể nâng cấp hash khi người dùng đăng nhập thành công (xác minh hash cũ rồi rehash mật khẩu vừa cung cấp); việc tăng cost không mặc nhiên yêu cầu người dùng chọn mật khẩu mới.

### 3.3. Cấm dán mật khẩu hoặc chặn trình quản lý mật khẩu

**Quy tắc thường gặp:** Tắt paste ở ô mật khẩu, chặn autofill hoặc yêu cầu gõ bằng tay.

**Vì sao có thể phản tác dụng?** Điều này làm người dùng ngại sử dụng chuỗi dài, ngẫu nhiên và duy nhất do trình quản lý mật khẩu tạo ra. Người dùng có thể quay lại dùng mật khẩu dễ nhớ và tái sử dụng ở nhiều dịch vụ. Nó còn làm giảm khả năng truy cập với người dùng cần công cụ hỗ trợ.

**Thay thế:** Cho phép paste, autofill, trình quản lý mật khẩu và các cơ chế hỗ trợ truy cập. Dùng thuộc tính autocomplete phù hợp ở giao diện, chẳng hạn `current-password` cho đăng nhập và `new-password` cho tạo/đổi mật khẩu. Cung cấp nút hiện/ẩn mật khẩu có chủ đích để người dùng kiểm tra lỗi nhập trên thiết bị đáng tin cậy. Bảo vệ mật khẩu qua TLS và không ghi nội dung vào log hay analytics.

### 3.4. Giới hạn độ dài quá thấp hoặc âm thầm cắt chuỗi

**Quy tắc thường gặp:** “Tối đa 12 hoặc 16 ký tự” hay giao diện nhận chuỗi dài nhưng server chỉ dùng phần đầu.

**Vì sao có thể phản tác dụng?** Giới hạn quá thấp khiến passphrase dài và chuỗi do trình quản lý mật khẩu tạo ra không dùng được. **Cắt thầm lặng** có thể khiến hai chuỗi khác nhau được xác minh như cùng một mật khẩu, tạo bất ngờ nguy hiểm khi đổi mật khẩu hoặc đăng nhập.

**Thay thế:** Chấp nhận mật khẩu đủ dài, ít nhất **64 ký tự** theo thực hành được nhiều hướng dẫn an toàn khuyến nghị, đồng thời đặt giới hạn kỹ thuật cao hơn hoặc phù hợp để ngăn đầu vào quá lớn gây quá tải. Nếu vượt giới hạn thực, từ chối rõ ràng **trước khi hash**, không tự cắt. Phân biệt rõ **ký tự Unicode** và **số byte UTF-8**.

Lưu ý đặc biệt khi duy trì **bcrypt**: nhiều cách triển khai lịch sử chỉ xử lý **72 byte đầu** của mật khẩu. Không đưa mật khẩu dài vào bcrypt rồi mặc nhiên cho rằng toàn bộ chuỗi được kiểm chứng. Cần kiểm tra đặc tính thư viện, đặt chính sách tương thích minh bạch và lập kế hoạch chuyển hash cũ sang Argon2id hoặc phương án phù hợp khi người dùng đăng nhập thành công. Một số thư viện có thể từ chối mật khẩu quá dài thay vì âm thầm cắt; không giả định hành vi giống nhau giữa các phiên bản.

### 3.5. Cấm dấu cách, ký tự Unicode hoặc tự động biến đổi mật khẩu

**Quy tắc thường gặp:** “Mật khẩu chỉ gồm chữ ASCII và số”; tự gọi `trim()`, chuyển chữ thường hoặc xóa dấu trước khi hash.

**Vì sao có thể phản tác dụng?** Cấm dấu cách gây khó cho passphrase; loại bỏ Unicode tạo rào cản không cần thiết cho người dùng ở nhiều ngôn ngữ. Việc âm thầm `trim()` khiến `"bi mat"` và `"bi mat "` có thể trở thành cùng giá trị, trái với kỳ vọng khi người dùng nhập một bí mật chính xác.

**Thay thế:**

- Cho phép dấu cách và ký tự Unicode khi hệ thống có thể xử lý nhất quán.
- Không tự động chuyển chữ hoa/thường, xóa dấu, bỏ khoảng trắng hoặc cắt mật khẩu.
- Nếu áp dụng **Unicode normalization** theo chính sách/tiêu chuẩn triển khai (ví dụ NFC), hãy thực hiện **nhất quán tại đăng ký, đăng nhập và đổi mật khẩu**, kiểm thử rõ hành vi và tránh thay đổi tùy tiện gây lỗi với hash cũ.
- Xác định rõ quy tắc đếm độ dài theo ký tự/code point hoặc theo byte; thông báo giới hạn minh bạch.

Đối với dịch vụ đang có người dùng, thay đổi cách chuẩn hóa đầu vào có thể khiến mật khẩu cũ không xác minh được. Cần thử nghiệm tương thích và kế hoạch chuyển đổi, không chỉ sửa một dòng xử lý chuỗi.

### 3.6. Tự khóa tài khoản cứng sau vài lần sai

**Quy tắc thường gặp:** “Sai ba lần thì khóa tài khoản vô thời hạn.”

**Vì sao có thể phản tác dụng?** Kẻ tấn công có thể cố ý nhập sai mật khẩu của nhiều người để làm họ không đăng nhập được. Giới hạn thử là cần thiết, nhưng **khóa cứng thiếu cơ chế phục hồi** chuyển nguy cơ đoán mật khẩu thành nguy cơ từ chối dịch vụ.

**Thay thế:** Áp dụng rate limiting/throttling theo tài khoản cùng các tín hiệu khác, tăng thời gian chờ hoặc thử thách theo rủi ro, phát hiện hành vi phân tán và cung cấp quy trình khôi phục an toàn. Tránh dựa duy nhất vào IP hoặc một ngưỡng chung cho mọi tình huống. Luồng trả về cũng cần tránh tiết lộ tài khoản có tồn tại hay không.

### 3.7. Cấm tất cả từ điển, hoặc buộc “mật khẩu khác hoàn toàn” bằng mẹo hình thức

**Quy tắc thường gặp:** Chặn mọi mật khẩu chứa một từ có nghĩa; cấm người dùng nhập mật khẩu mới nếu có một chuỗi con trùng với mật khẩu cũ; yêu cầu ít nhất ba ký tự thay đổi mỗi kỳ.

**Vì sao có thể phản tác dụng?** Nhiều passphrase mạnh được tạo bằng cách **chọn ngẫu nhiên các từ trong danh sách**. Chặn từng từ đơn lẻ có thể vô tình loại bỏ loại mật khẩu này. Ngược lại, điều kiện “thay ba ký tự” thường dễ qua bằng cách thêm hậu tố, mà không làm bí mật khó đoán hơn đáng kể.

**Thay thế:** Kiểm tra **toàn bộ mật khẩu** có thuộc tập phổ biến/đã bị rò rỉ hoặc có thể đoán từ thông tin tài khoản hay không. Một số bộ đánh giá có thể xét các mẫu cấu trúc và thông tin ngữ cảnh. Tránh thiết kế bộ lọc cấm mọi từ có nghĩa xuất hiện trong passphrase. Nếu có yêu cầu về lịch sử mật khẩu, xác định rõ mục đích chống tái sử dụng thực sự và triển khai qua cơ chế xác minh an toàn, không lưu mật khẩu rõ.

### 3.8. Thông báo lỗi và đường phụ tiết lộ thông tin tài khoản

**Quy tắc thường gặp:** Đăng nhập sai trả “email không tồn tại” ở một nhánh và “sai mật khẩu” ở nhánh khác; luồng đặt lại mật khẩu trả trạng thái khác biệt rõ ràng khi người dùng không tồn tại.

**Vì sao có thể phản tác dụng?** Dù chính sách mật khẩu tốt, kẻ tấn công có thể **dò tài khoản hợp lệ** và dồn thử đoán vào những tài khoản đó. Việc dùng thông báo lỗi chung cũng cần đi cùng kiểm soát khác biệt về thời gian phản hồi và giới hạn thử.

**Thay thế:** Thiết kế thông báo ngoài giao diện ở mức cần thiết, không tiết lộ bí mật. Với xác minh mật khẩu, dùng thư viện KDF có cơ chế kiểm tra an toàn; cân nhắc kiểm chứng với hash giả đã chuẩn bị sẵn ở nhánh tài khoản không tồn tại để giảm khác biệt thời gian. Ghi sự kiện an toàn nội bộ nhưng không ghi mật khẩu hoặc hash đầy đủ.

## 4. Bảng đối chiếu: quy tắc cũ và chính sách thay thế

| Chính sách dễ gây vấn đề | Hậu quả thường gặp | Cách tiếp cận phù hợp hơn |
| --- | --- | --- |
| Bắt đủ chữ hoa, chữ thường, số, dấu đặc biệt | Mẫu biến đổi dễ đoán, loại bỏ passphrase hữu ích | Độ dài đủ, blocklist mật khẩu phổ biến/lộ, sinh ngẫu nhiên và hỗ trợ trình quản lý |
| Ép đổi mỗi 30–90 ngày | Hậu tố tăng dần, tái sử dụng hoặc ghi nhớ thiếu an toàn | Đổi khi nghi ngờ hoặc xác nhận lộ, khôi phục đúng quy trình |
| Tối đa 12 ký tự | Cản trở mật khẩu dài và passphrase | Hỗ trợ độ dài lớn, giới hạn tài nguyên hợp lý, lỗi rõ ràng |
| Cắt mật khẩu mà không thông báo | Nhiều chuỗi có thể cùng giá trị được xác minh | Xử lý trọn vẹn hoặc từ chối rõ ràng trước khi hash |
| Cấm paste và autofill | Người dùng chọn mật khẩu dễ nhớ/tái sử dụng | Cho phép trình quản lý mật khẩu, paste, autofill |
| Cấm dấu cách, Unicode | Hạn chế passphrase và gây lỗi quốc tế hóa | Chấp nhận đầu vào đa dạng với quy tắc chuẩn hóa nhất quán |
| Sai ít lần là khóa vĩnh viễn | Có thể bị khai thác gây khóa tài khoản hàng loạt | Throttling theo rủi ro, chặn mềm và phục hồi an toàn |
| Chấm “mạnh” vì đủ bốn nhóm ký tự | Đánh giá sai mức dễ đoán | Đánh giá dựa vào mật khẩu phổ biến, mẫu và nguồn sinh |
| Dùng SHA-256 trực tiếp hoặc mã hóa để lưu mật khẩu | Dò đoán nhanh hoặc rủi ro lộ khóa giải mã | KDF chuyên dụng, salt riêng, cost được benchmark |

Một chính sách mới có thể loại bỏ nhiều cản trở hình thức mà **vẫn nghiêm ngặt hơn về an toàn thực tế**, vì nó tăng độ khó đoán, giảm reuse và có kiểm soát phù hợp cho từng loại tấn công.

## 5. Đề xuất chính sách mẫu cho một dịch vụ mới

Đây là **mẫu thiết kế để điều chỉnh theo tiêu chuẩn đang áp dụng và bối cảnh hệ thống**, không phải bộ con số bất biến cho mọi tổ chức.

### 5.1. Đầu vào và trải nghiệm

1. Yêu cầu độ dài tối thiểu theo mô hình xác thực: chẳng hạn dùng mức **15 ký tự** làm mốc thiết kế cho mật khẩu dùng một mình, với chính sách phù hợp khi mật khẩu là một yếu tố trong MFA. Tham chiếu phiên bản NIST SP 800-63B hiện hành và yêu cầu tổ chức trước khi chốt.
2. Chấp nhận **ít nhất 64 ký tự**; đặt trần kỹ thuật tương thích với thư viện và nguồn lực để chống đầu vào quá lớn. Không cắt im lặng.
3. Cho phép dấu cách, Unicode và các ký tự in được khi luồng xử lý hỗ trợ; quy định nhất quán về mã hóa/normalization. Không tự `trim()` hoặc đổi chữ thường.
4. Không bắt buộc kết hợp các nhóm ký tự hoặc tạo mẹo biến đổi như thêm `!` và số.
5. Cho phép paste, autofill, trình quản lý mật khẩu, các công cụ hỗ trợ tiếp cận và chức năng hiện/ẩn mật khẩu có kiểm soát.
6. Kiểm tra mật khẩu **toàn chuỗi** đối với danh sách phổ biến/đã bị lộ và các giá trị dễ đoán liên quan tới tài khoản hoặc dịch vụ. Xử lý dữ liệu kiểm tra sao cho mật khẩu không bị lộ sang log/analytics/nhà cung cấp kiểm tra.
7. Không buộc đổi định kỳ chỉ vì thời gian trôi qua; buộc đổi khi có nghi ngờ lộ bí mật hoặc lý do rủi ro rõ ràng.

### 5.2. Xử lý phía máy chủ

- Khi đăng ký và đổi mật khẩu: kiểm tra chính sách trên **server**, sinh **salt ngẫu nhiên riêng**, dùng KDF đáng tin cậy (thường đánh giá Argon2id cho hệ thống mới) và lưu nguyên chuỗi hash cùng metadata; không lưu mật khẩu rõ.
- Khi đăng nhập: xác minh bằng thuật toán và tham số tương ứng với hash lưu, trả thông báo chung khi sai, giới hạn thử trực tuyến, quản lý phiên và MFA khi phù hợp.
- Khi thay đổi thuật toán/cost: **rehash sau xác minh thành công** hoặc sau reset mật khẩu, cập nhật có điều kiện để tránh ghi đè thay đổi đồng thời. Duy trì khả năng xác minh hash cũ trong giai đoạn chuyển đổi.
- Khi tăng tải: benchmark KDF, giám sát p95/p99 xác minh, số tác vụ đồng thời, CPU/RAM và áp dụng giới hạn concurrency để giảm nguy cơ DoS.
- Khi ghi log: chỉ lưu mã sự kiện/chỉ số cần thiết, không lưu mật khẩu, hash đầy đủ, token đặt lại hay pepper.

### 5.3. Mẫu thông điệp giao diện

**Thông điệp gây khó khăn:**

> Mật khẩu phải có một chữ hoa, một chữ thường, một số, một ký tự đặc biệt; tối đa 12 ký tự và không được dán.

**Thông điệp dễ hành động hơn:**

> Hãy dùng mật khẩu dài và duy nhất cho tài khoản này. Bạn có thể dùng trình quản lý mật khẩu hoặc passphrase được tạo ngẫu nhiên. Chúng tôi cho phép dán mật khẩu và không yêu cầu đủ từng loại ký tự. Mật khẩu quá phổ biến hoặc đã xuất hiện trong dữ liệu rò rỉ sẽ không được chấp nhận.

Khi từ chối mật khẩu, giải thích **lý do an toàn ở mức cần thiết** như “Mật khẩu này quá phổ biến; hãy chọn một mật khẩu khác hoặc dùng trình quản lý mật khẩu”, tránh đưa lại nội dung mật khẩu trong thông điệp hay log.

## 6. Ví dụ tích hợp kiểm tra chính sách và password hashing

### 6.1. Luồng xử lý

```mermaid
flowchart TD
    A["Người dùng tạo hoặc đổi mật khẩu"] --> B["Kiểm tra đầu vào phía server"]
    B --> C{"Độ dài, kích thước và định dạng hợp lệ?"}
    C -- "Không" --> D["Báo yêu cầu rõ ràng, không echo mật khẩu"]
    C -- "Có" --> E["Đối chiếu mật khẩu phổ biến/đã lộ và ngữ cảnh"]
    E --> F{"Có thể đoán hoặc đã lộ?"}
    F -- "Có" --> G["Từ chối và gợi ý mật khẩu khác"]
    F -- "Không" --> H["Hash với KDF và salt ngẫu nhiên riêng"]
    H --> I["Lưu chuỗi hash chuẩn; không lưu mật khẩu rõ"]
```

Sau đó, luồng đăng nhập phải xác minh password hash bằng thư viện tương ứng, áp dụng giới hạn thử và chỉ cấp phiên khi tất cả điều kiện xác thực đạt.

### 6.2. Mã giả minh họa quy tắc an toàn

Mã giả dưới đây thể hiện **các bước chính sách**, chưa phải endpoint production. Việc kiểm tra mật khẩu đã lộ cần một thành phần có dữ liệu cập nhật và cơ chế bảo vệ riêng; biến `breachChecker` đại diện cho thành phần đó, không phải hàm có sẵn.

```text
function validateNewPassword(password, accountContext):
    require password is a string

    # Mốc tham khảo; điều chỉnh theo mô hình xác thực và tiêu chuẩn áp dụng.
    minimumCharacters = 15
    acceptedMaxCharacters = 128
    acceptedMaxUtf8Bytes = 1024

    # Giữ nguyên chuỗi do người dùng nhập; chỉ dùng một chính sách
    # Unicode normalization nhất quán nếu hệ thống đã thiết kế điều đó.
    canonical = applyDocumentedUnicodePolicy(password)

    if countUnicodeCodePoints(canonical) < minimumCharacters:
        return reject("Mật khẩu cần dài hơn")

    if countUnicodeCodePoints(canonical) > acceptedMaxCharacters:
        return reject("Mật khẩu vượt giới hạn ký tự")

    if utf8ByteLength(canonical) > acceptedMaxUtf8Bytes:
        return reject("Mật khẩu vượt giới hạn xử lý")

    # Kiểm tra toàn mật khẩu; không cấm mọi từ đơn lẻ trong passphrase.
    if breachChecker.isKnownCompromised(canonical):
        return reject("Mật khẩu đã xuất hiện trong dữ liệu rò rỉ")

    if contextAwareGuessChecker.isTooPredictable(canonical, accountContext):
        return reject("Mật khẩu dễ đoán từ thông tin tài khoản")

    return accept(canonical)
```

**Điểm cần thận trọng:** `applyDocumentedUnicodePolicy` phải giống nhau khi tạo và xác minh mật khẩu. Phần mềm không được tự động rút ngắn hoặc làm mất thông tin đầu vào. `contextAwareGuessChecker` không được biến một quy tắc quá mạnh thành việc chặn mọi passphrase có các từ thông thường; hãy thử nghiệm với cả mật khẩu ngẫu nhiên và passphrase được chọn ngẫu nhiên.

Nếu triển khai bằng ngôn ngữ có sự khác biệt giữa đơn vị mã UTF-16, Unicode code point và byte UTF-8, cả giao diện lẫn server phải thống nhất cách đo. Hạn chế kích thước request sớm để tránh tác vụ KDF nhận lượng dữ liệu bất thường. Trong giai đoạn chuyển đổi từ hệ thống legacy, cần giữ khả năng xác minh mật khẩu cũ theo đúng cách xử lý tại thời điểm hash được tạo, rồi nâng cấp an toàn.

### 6.3. Một tình huống thực tế

Nhóm sản phẩm đang muốn sửa ba quy tắc cũ: **12 ký tự tối đa**, **bắt buộc ít nhất một ký tự đặc biệt** và **đổi mật khẩu mỗi 60 ngày**. Họ cũng dùng bcrypt cho các tài khoản cũ.

Một cách thay đổi có trách nhiệm:

1. Kiểm tra cách xử lý input hiện tại, đặc biệt khả năng cắt ở 72 **byte** và sự nhất quán của Unicode.
2. Thiết kế chính sách mới chấp nhận mật khẩu dài, có dấu cách, paste/autofill; thay yêu cầu ký tự đặc biệt bằng kiểm tra mật khẩu phổ biến/đã lộ.
3. Thử trên nhóm tài khoản mẫu, kể cả hash bcrypt đã tồn tại; xác minh được mật khẩu cũ trong khi mật khẩu mới dùng cấu hình KDF hiện hành.
4. Khi mật khẩu cũ được xác minh thành công, rehash theo chính sách mới và lưu an toàn; không suy đoán hoặc tự dịch hash bcrypt cũ mà không có mật khẩu gốc.
5. Gỡ yêu cầu đổi 60 ngày nếu không còn lý do chính sách/rủi ro; vẫn buộc đổi khi có bằng chứng lộ hoặc sự cố.
6. Theo dõi tỷ lệ hoàn thành đăng ký/đổi mật khẩu, tỷ lệ bị chặn vì mật khẩu phổ biến, độ trễ verify, tải KDF, lỗi login và tín hiệu lạm dụng.

Đổi chính sách thành công phải tạo ra **hành vi an toàn hơn**, giảm mật khẩu yếu/tái sử dụng và duy trì được năng lực xác minh, chứ không chỉ giảm số lần người dùng gặp thông báo lỗi.

## 7. Kiểm thử để phát hiện quy tắc phản tác dụng

| Trường hợp | Kết quả kỳ vọng |
| --- | --- |
| Passphrase dài được sinh ngẫu nhiên, chỉ chứa từ và dấu cách | Không bị từ chối chỉ vì không có chữ số hay ký tự đặc biệt |
| Mật khẩu ngẫu nhiên từ trình quản lý, dài hơn 64 ký tự | Được chấp nhận khi trong giới hạn kỹ thuật được công bố; không bị cắt |
| Mật khẩu phổ biến có đủ bốn nhóm ký tự | Bị từ chối nếu nằm trong danh sách cấm hoặc bị đánh giá là dễ đoán |
| Mật khẩu có dấu cách ở đầu/cuối | Được xử lý đúng theo chính sách đã công bố; không âm thầm `trim()` |
| Ký tự Unicode ngoài ASCII | Được xử lý nhất quán khi đăng ký, xác minh và đổi mật khẩu |
| Dán mật khẩu và autofill | Hoạt động trên giao diện đăng ký, đăng nhập và đổi mật khẩu |
| Nhập chuỗi vượt giới hạn kỹ thuật | Có lỗi rõ ràng; không cắt, không gây tràn bộ nhớ |
| Hai chuỗi chỉ khác ở ký tự sau byte 72 khi thử với bcrypt legacy | Hành vi đặc thù thư viện được nhận diện; có đường chuyển đổi an toàn |
| Đăng nhập sai nhiều lần | Giới hạn và kiểm soát lạm dụng hoạt động; người dùng hợp lệ có cách phục hồi |
| Tài khoản không tồn tại so với sai mật khẩu | Phản hồi không tiết lộ thông tin tài khoản một cách không cần thiết |
| Có hash cũ, đăng nhập đúng | Xác minh được theo thuật toán cũ; rehash khi thích hợp và cập nhật có điều kiện |
| Có hash cũ, đăng nhập sai | Không cấp phiên, không rehash |
| Nghi ngờ lộ mật khẩu | Có quy trình đổi mật khẩu, thu hồi phiên và giám sát thích hợp |
| Log/telemetry sau lỗi validation | Không chứa mật khẩu rõ, hash đầy đủ, token hoặc pepper |

Không nên viết test chỉ xác nhận regex mới cho phép chuỗi bất kỳ. Hãy kiểm thử **cả đường đi từ giao diện qua API đến hash/verify**, vì quy tắc có thể bị thực thi khác nhau ở frontend, backend, thư viện KDF và nơi lưu trữ.

## 8. Vận hành: đo kết quả của thay đổi chính sách

Khi sửa quy tắc mật khẩu, có thể đo các chỉ số tổng hợp sau, nhưng **không thu thập nội dung mật khẩu**:

- Tỷ lệ hoàn thành đăng ký, đổi mật khẩu và đặt lại mật khẩu.
- Tỷ lệ bị từ chối do ngắn, vượt giới hạn, thuộc tập bị lộ hoặc dễ đoán.
- Số lần phải thử lại khi tạo mật khẩu, nhất là ở người dùng trình quản lý mật khẩu và passphrase.
- Tỷ lệ đăng nhập thất bại bất thường, số lần kích hoạt giới hạn thử và dấu hiệu credential stuffing.
- p95/p99 thời gian xác minh hash, sử dụng CPU/RAM, độ dài hàng đợi tác vụ KDF.
- Tỷ lệ tài khoản còn dùng hash legacy và tỷ lệ nâng cấp thành công sau đăng nhập.

**Không** dùng việc giảm lỗi đăng ký như bằng chứng duy nhất cho tăng an toàn. Ví dụ, bỏ toàn bộ kiểm tra mật khẩu phổ biến có thể giảm lỗi nhưng làm tài khoản dễ bị credential stuffing hơn. Cần xem đồng thời **khả năng sử dụng, tỷ lệ mật khẩu bị lộ hoặc dễ đoán, lạm dụng đăng nhập và hiệu năng hệ thống**.

Khi thay đổi độ dài hoặc normalization, lập danh sách trường hợp tương thích với hash cũ, thử trước trên môi trường gần production và theo dõi sự cố đăng nhập. Nếu triển khai chính sách mới kết hợp tăng cost KDF, cần giới hạn số verify đồng thời để không tạo ra điểm nghẽn hoặc rủi ro từ chối dịch vụ.

## 9. Bài tập tình huống và gợi ý lời giải

### Bài tập 1 — Chọn chính sách nào?

**Tình huống:** Hai chính sách được đề xuất:

- A: Mật khẩu 8–12 ký tự, phải có đủ bốn nhóm ký tự, thay 30 ngày/lần.
- B: Cho phép mật khẩu/passphrase dài, chặn các mật khẩu phổ biến và đã lộ, hỗ trợ trình quản lý mật khẩu, đổi khi có lý do rủi ro, lưu bằng KDF chuyên dụng.

**Gợi ý lời giải:** B có nhiều cơ chế nhắm đến khó đoán, tránh reuse và lưu trữ an toàn hơn. A có thể dẫn đến biến thể dự đoán được và ngăn passphrase dài. Tuy nhiên B vẫn cần quy định rõ độ dài tối thiểu, giới hạn tài nguyên, cách kiểm tra blocklist, rate limiting, phiên và benchmark KDF.

### Bài tập 2 — Một chuỗi “đạt regex” có đủ mạnh không?

**Tình huống:** `CongTy2026!` vượt qua yêu cầu hoa/thường/số/ký tự đặc biệt.

**Gợi ý lời giải:** Không thể kết luận mạnh từ regex. Nó có cấu trúc dễ suy luận nếu người tấn công biết tên công ty và năm. Đánh giá nên xét dữ liệu tài khoản, các mẫu phổ biến và danh sách bị lộ. Nếu mật khẩu này bị chặn, gợi ý dùng trình quản lý mật khẩu hoặc passphrase được chọn ngẫu nhiên, không khuyến khích đổi `!` thành `@` hay thêm số khác.

### Bài tập 3 — Tác dụng phụ của `trim()`

**Tình huống:** Người dùng tạo mật khẩu `"cau noi toi nay "` có dấu cách cuối. Frontend giữ nguyên, backend đăng ký dùng `trim()`, còn backend đăng nhập không `trim()`.

**Gợi ý lời giải:** Hai luồng không đồng nhất: đăng ký hash một chuỗi nhưng đăng nhập thử xác minh chuỗi khác. Cần thống nhất chính sách đầu vào tại các đường xử lý, tránh âm thầm biến đổi và kiểm thử khoảng trắng/Unicode. Nếu hệ thống cũ đã có nhiều hash chịu tác động của xử lý không nhất quán, cần kế hoạch chuyển đổi có kiểm soát để tránh khóa tài khoản.

### Bài tập 4 — Chống brute force mà không tự tạo DoS

**Tình huống:** Sau ba lần đăng nhập sai, hệ thống khóa vĩnh viễn tài khoản. Một kẻ tấn công có danh sách email hợp lệ.

**Gợi ý lời giải:** Kẻ tấn công có thể cố ý khóa hàng loạt tài khoản. Giữ kiểm soát thử đoán nhưng bổ sung throttling dựa trên rủi ro, phát hiện hành vi phân tán, kiểm soát nguồn, giới hạn tải KDF và đường phục hồi. Thông báo lỗi không nên giúp xác nhận danh sách tài khoản.

### Bài tập 5 — Nâng cấp bcrypt và tăng độ dài

**Tình huống:** Hệ thống muốn chấp nhận passphrase trên 72 byte nhưng đang có nhiều hash bcrypt cũ.

**Gợi ý lời giải:** Không được cho rằng bcrypt phiên bản đang dùng xác minh toàn bộ chuỗi dài. Cần đo/kiểm tra hành vi thư viện, lựa chọn KDF mới hỗ trợ mục tiêu, lưu định dạng nhận diện thuật toán, hỗ trợ xác minh hash cũ rồi rehash từ mật khẩu người dùng vừa cung cấp hoặc khôi phục tài khoản. Tuyệt đối không âm thầm cắt các mật khẩu mới để phù hợp bcrypt cũ.

## 10. Checklist rà soát chính sách và tiêu chí hoàn thành

Trước khi phát hành, người phụ trách chính sách nên kiểm tra:

- [ ] Mỗi quy tắc có mục tiêu bảo mật cụ thể và được giải thích bằng mô hình đe dọa.
- [ ] Không bắt buộc thành phần ký tự chỉ để đạt regex; mật khẩu dài và passphrase được hỗ trợ.
- [ ] Có kiểm tra mật khẩu phổ biến, bị lộ và dễ đoán từ ngữ cảnh, không chặn tùy tiện mọi từ có nghĩa.
- [ ] Hỗ trợ paste, autofill, trình quản lý mật khẩu và các công cụ hỗ trợ tiếp cận.
- [ ] Độ dài tối thiểu, tối đa, giới hạn byte và Unicode được xác định rõ; không cắt hay biến đổi im lặng.
- [ ] Không bắt đổi mật khẩu định kỳ nếu không có cơ sở rủi ro hoặc nghĩa vụ chính sách.
- [ ] Có giới hạn thử trực tuyến, chống dò tài khoản và quản lý phiên/MFA thích hợp.
- [ ] Mật khẩu được lưu bằng KDF chuyên dụng, salt riêng, cost đã benchmark, không lưu rõ/không ghi log.
- [ ] Có kế hoạch xác minh và nâng cấp hash cũ khi thay đổi thuật toán hoặc tham số.
- [ ] Đã kiểm thử trên frontend, API, thư viện xác minh và dữ liệu legacy, cùng cách xử lý sự cố.

**Tiêu chí hoàn thành bài:** Bạn có thể giải thích **vì sao** một quy tắc gây phản tác dụng, đề xuất cách thay thế ít gây cản trở mà an toàn hơn, chứng minh tác dụng bằng kiểm thử, và liên hệ chính sách mật khẩu với khả năng chống dò đoán ngoại tuyến, Argon2id/bcrypt/scrypt/PBKDF2, salt, cost, rehash và bảo vệ luồng đăng nhập.

### Tài liệu tham khảo để tìm hiểu tiếp

- [NIST SP 800-63B — Authentication and Lifecycle Management](https://pages.nist.gov/800-63-4/sp800-63b.html): hướng dẫn về mật khẩu, độ dài, ký tự, blocklist, hỗ trợ nhập mật khẩu và xử lý xác thực. Kiểm tra phiên bản áp dụng trong tổ chức trước khi biến thành quy định bắt buộc.
- [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): thực hành chống dò đoán trực tuyến, chính sách mật khẩu và quản lý xác thực.
- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): password hashing bằng Argon2id, bcrypt, scrypt, PBKDF2, salt, pepper và nâng cấp hash.
- [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): thiết kế luồng khôi phục và đặt lại mật khẩu an toàn.
