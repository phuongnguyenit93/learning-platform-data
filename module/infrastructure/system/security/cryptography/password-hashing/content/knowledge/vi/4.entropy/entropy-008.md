# Đánh giá entropy thực tế của mật khẩu

Trong an toàn mật khẩu, **entropy** mô tả mức độ bất định của một bí mật trước khi người tấn công biết nó. Nhưng nhìn vào một chuỗi có 16 ký tự, chữ hoa, chữ thường, số và ký hiệu rồi kết luận “mật khẩu có 100 bit entropy” là một sai lầm phổ biến. Kết luận đó chỉ đúng nếu chuỗi thực sự được **lấy mẫu ngẫu nhiên, đều và độc lập** từ một không gian lựa chọn xác định. Mật khẩu do con người tự nghĩ thường có cấu trúc, thói quen và liên hệ với thông tin cá nhân; kẻ tấn công có thể ưu tiên các phỏng đoán phổ biến trước khi thử vét cạn.

Bài học này thuộc chương **Entropy** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là biết **đánh giá mức khó đoán trong điều kiện thực tế**, nhất là khi password hash bị lộ và đối thủ có thể thử đoán **ngoại tuyến**. Việc đánh giá phải kết hợp mô hình sinh mật khẩu, phân bố xác suất, thứ tự đoán của đối thủ và chi phí mỗi lần thử trên hệ thống lưu password hash bằng Argon2id, bcrypt, scrypt hoặc PBKDF2. Password hashing là phép dẫn xuất một chiều để **xác minh**, không phải mã hóa nhằm khôi phục mật khẩu gốc.

## 1. Entropy đo cái gì và không đo cái gì?

Giả sử biến ngẫu nhiên \(X\) biểu diễn mật khẩu được chọn từ một tập ứng viên. Nếu có \(N\) mật khẩu **đồng xác suất**, entropy lý thuyết là:

\[
H(X)=\log_2 N\quad\text{bit}.
\]

Nếu mật khẩu có \(L\) ký tự, mỗi ký tự được CSPRNG chọn độc lập và đều trong bảng \(A\) ký tự, thì \(N=A^L\), nên:

\[
H(X)=L\log_2 A.
\]

Điểm quan trọng nằm ở điều kiện **chọn ngẫu nhiên và đều**. Việc một mật khẩu *có thể viết bằng* 94 ký tự bàn phím không có nghĩa người dùng đã thực sự chọn từng ký tự từ 94 khả năng với xác suất bằng nhau.

Khi các mật khẩu không đồng xác suất, cần xét phân bố \(p(x)=P(X=x)\). Entropy Shannon:

\[
H(X)=-\sum_x p(x)\log_2 p(x)
\]

phản ánh độ bất định trung bình của phân bố. **Min-entropy**:

\[
H_\infty(X)=-\log_2\left(\max_x p(x)\right)
\]

nhấn mạnh xác suất của **mật khẩu dễ gặp nhất**. Hai thước đo này không cho biết trực tiếp số phép thử cần để tìm ra một mật khẩu cụ thể. Để ước lượng khả năng đoán thành công, phải xét **phân bố thực tế và chiến lược thử đoán của đối thủ**.

Ví dụ giả định: nếu 10% tài khoản trong một tập dùng cùng một mật khẩu phổ biến, đối thủ chỉ cần thử mật khẩu đó một lần cho mỗi tài khoản là có thể trúng khoảng 10% tài khoản (trước các biện pháp phòng thủ khác). Trong phân bố này, min-entropy không vượt quá \(-\log_2(0{,}1)\approx3{,}32\) bit, cho dù nhiều tài khoản khác dùng mật khẩu rất dài. Không nên hiểu con số 3,32 bit là entropy của *từng* mật khẩu.

### Những đại lượng thường bị nhầm lẫn

| Đại lượng | Ý nghĩa | Điều **không** thể suy ra trực tiếp |
|---|---|---|
| Độ dài chuỗi | Số ký tự hoặc số byte, tùy quy ước | Không chứng minh đã chọn ngẫu nhiên |
| Kích thước bảng ký tự | Số lựa chọn *có thể* xuất hiện ở mỗi vị trí | Không chứng minh xác suất các ký tự bằng nhau |
| Entropy Shannon | Bất định trung bình của một phân bố | Không phải thời gian bẻ khóa từng tài khoản |
| Min-entropy | Giới hạn rủi ro từ giá trị có xác suất cao nhất | Không mô tả đầy đủ toàn bộ thứ tự đoán |
| Số lần đoán/guess rank | Vị trí mà đối thủ thử được mật khẩu trong một danh sách ưu tiên | Không phải đại lượng nội tại, độc lập với đối thủ |
| Chi phí mỗi lần thử hash | Tài nguyên đối thủ phải trả để xác minh một phỏng đoán | Không làm mật khẩu yếu trở thành ngẫu nhiên |
| Độ dài đầu ra hash | Số byte của giá trị dẫn xuất được lưu | Không phải số bit entropy của mật khẩu |

Entropy được gán cho **cách lựa chọn bí mật**, không phải một điểm số chắc chắn có thể suy ra chỉ bằng cách đọc một chuỗi đã chọn.

## 2. Tính entropy khi nguồn sinh ngẫu nhiên đã biết

Khi dùng **bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG)** và chọn độc lập, đồng đều, có thể tính số bit bất định từ không gian lựa chọn. Đây là trường hợp phép tính có cơ sở mạnh nhất.

| Quy trình sinh | Không gian khả dĩ \(N\) | Entropy xấp xỉ |
|---|---:|---:|
| PIN gồm 6 chữ số được sinh đều, độc lập | \(10^6\) | 19,9 bit |
| 10 chữ số được sinh đều, độc lập | \(10^{10}\) | 33,2 bit |
| 12 chữ thường a–z được sinh đều, độc lập | \(26^{12}\) | 56,4 bit |
| 16 ký tự chữ hoa, chữ thường và số được sinh đều | \(62^{16}\) | 95,3 bit |
| 4 từ chọn độc lập và đều từ danh sách 7.776 từ | \(7776^4\) | 51,7 bit |
| 5 từ chọn độc lập và đều từ danh sách 7.776 từ | \(7776^5\) | 64,6 bit |

Các giá trị trong bảng là **entropy lý thuyết của phương pháp sinh đã nêu**, không phải ước tính cho bất cứ chuỗi nào có cùng hình dạng. Nếu người dùng chọn bốn từ thành một thành ngữ quen thuộc thì không thể áp dụng 51,7 bit của cách chọn từ ngẫu nhiên.

### Ví dụ tính một mật khẩu dạng cụm từ

Một trình quản lý mật khẩu sinh cụm gồm 5 từ bằng cách rút độc lập từ danh sách có 7.776 phần tử, mỗi phần tử có xác suất như nhau:

\[
N=7776^5\approx2{,}84\times10^{19}.
\]

\[
H=5\log_2(7776)\approx64{,}6\text{ bit}.
\]

Việc nối các từ bằng dấu gạch nối cố định **không thêm entropy**. Đặt ngẫu nhiên một dấu phân cách từ nhiều khả năng chỉ thêm entropy nếu quá trình chọn dấu thật sự ngẫu nhiên và bí mật đó có ý nghĩa đối với đối thủ. Nếu danh sách từ công khai, entropy vẫn giữ nguyên theo mô hình rút thăm đều; không cần giấu danh sách, chỉ cần không để lộ kết quả rút thăm.

Để kết quả đáng tin, phải kiểm tra cách sinh:

1. Dùng CSPRNG của nền tảng, không dùng đồng hồ, bộ tạo số giả ngẫu nhiên dành cho mô phỏng hoặc các quy tắc do người dùng tự nghĩ.
2. Tránh **modulo bias**: nếu ánh xạ số ngẫu nhiên vào danh sách bằng phép chia dư không đều, một số kết quả có thể có xác suất cao hơn. Dùng API chọn số trong khoảng theo cách không lệch (ví dụ lấy mẫu từ chối).
3. Chọn mỗi từ/ký tự theo đúng mô hình độc lập; không âm thầm loại các kết quả “trông khó đọc” hoặc ép mẫu bắt buộc theo một cách làm đổi phân bố mà không tính lại.
4. Nếu hệ thống loại trùng từ, ép có ký tự từ nhiều nhóm hoặc áp dụng các ràng buộc khác, phải tính trên **phân bố sau các ràng buộc**; không tiếp tục dùng công thức \(A^L\) một cách máy móc.

### Khi nào không thể tính trực tiếp?

Nếu đầu vào là mật khẩu do con người chọn, ta thường **không biết** phân bố chính xác \(p(x)\). Một chuỗi trông phức tạp có thể được tạo từ tên dịch vụ, năm sinh, mẫu bàn phím hoặc một phép thay chữ phổ biến. Không có đủ dữ liệu để xác định “entropy thật” của chuỗi ấy; nên nói đến **khả năng đoán được theo một mô hình tấn công và dữ liệu đã biết**.

## 3. Đánh giá mức dễ đoán của mật khẩu do người chọn

Kẻ tấn công thực tế thường không thử toàn bộ bảng ký tự theo thứ tự từ điển đơn giản. Họ ưu tiên các ứng viên có xác suất cao: mật khẩu phổ biến từ dữ liệu rò rỉ, từ điển ngôn ngữ, biến thể thêm năm/số/ký hiệu, tên tài khoản, thương hiệu dịch vụ và cấu trúc thường gặp.

Ví dụ minh họa (không dùng các chuỗi này làm mật khẩu thật):

| Ví dụ | Nhận xét đúng | Ngộ nhận thường gặp |
|---|---|---|
| `1234567890` | Nằm trong các mẫu đếm tăng dễ dự đoán | “10 chữ số ⇒ 33,2 bit” |
| `Password2026!` | Từ phổ biến + năm + ký hiệu theo mẫu | “Có đủ bốn nhóm ký tự nên rất mạnh” |
| `CongTy@2026` | Có thể bị ưu tiên khi kẻ tấn công biết tổ chức và năm | “Tên riêng hiếm gặp nên khó đoán” |
| 5 từ được rút bằng CSPRNG từ danh sách xác định | Có thể tính entropy theo số lựa chọn thực tế | “Từ ngữ dễ nhớ thì chắc chắn yếu” |
| Chuỗi ngẫu nhiên do trình quản lý mật khẩu tạo | Mạnh theo mô hình nguồn sinh nếu cấu hình phù hợp | “Không đọc được nên mặc nhiên có vô hạn entropy” |

Nếu người dùng tự sáng tác một cụm từ “ngẫu nhiên”, chúng ta **không thể mặc định** rằng các từ độc lập và đồng đều. Ngay cả từ hiếm gặp cũng có thể xuất hiện trong một kho mật khẩu lộ hoặc bị đoán do thông tin công khai về người dùng.

### Cách đánh giá trong ứng dụng

Với mật khẩu mới do người dùng nhập, nên phối hợp các kiểm tra:

- **Danh sách mật khẩu đã lộ hoặc thường gặp:** từ chối các giá trị xuất hiện trong tập đã biết, dùng một cơ chế tra cứu phù hợp với yêu cầu riêng tư; đừng dựa duy nhất vào số ký tự.
- **Bộ ước lượng khả năng đoán:** các công cụ mô hình hóa từ điển và mẫu (ví dụ dòng thư viện kiểu zxcvbn) có thể ước lượng số phỏng đoán theo những mẫu mà chúng nhận diện. Đây là **ước lượng theo mô hình**, không phải entropy được đo chắc chắn.
- **Dữ liệu liên quan tài khoản:** phát hiện biến thể dễ đoán từ username, email, tên dịch vụ hoặc các dữ liệu được phép xử lý trong quá trình đăng ký. Tránh thu thập quá nhiều dữ liệu cá nhân chỉ để kiểm tra mật khẩu.
- **Quy tắc Unicode/độ dài:** kiểm soát kích thước dữ liệu và cách mã hóa nhất quán; không cắt chuỗi âm thầm (đặc biệt lưu ý giới hạn 72 **byte** trong nhiều triển khai bcrypt).
- **Phản hồi cho người dùng:** giải thích cách tăng độ khó đoán, khuyến khích trình quản lý mật khẩu hoặc cụm từ được sinh ngẫu nhiên; tránh ép thêm những ký hiệu có thể dự đoán theo công thức.

Bộ ước lượng dùng dữ liệu tiếng Anh có thể bỏ sót mẫu thông dụng trong tiếng Việt. Vì thế, kết quả phụ thuộc vào từ điển, quy tắc biến đổi, bối cảnh địa phương và các mẫu mà đối thủ cũng biết. Không nên dùng “điểm mạnh” duy nhất của một thư viện làm bằng chứng rằng một mật khẩu không thể bị dò.

## 4. Từ entropy sang xác suất bị đoán

Điều cần biết trong một mô hình tấn công cụ thể thường là: **nếu đối thủ được thử \(q\) ứng viên, xác suất đoán trúng là bao nhiêu?**

### 4.1. Mật khẩu ngẫu nhiên đều

Nếu mật khẩu được lấy mẫu đều từ \(N\) giá trị, đối thủ thử \(q\) giá trị **khác nhau** và không có thêm thông tin, thì:

\[
P(\text{đoán trúng sau }q\text{ lần})=
\min\left(\frac{q}{N},1\right).
\]

Ví dụ một mật khẩu **10 chữ số sinh ngẫu nhiên đều** có \(N=10^{10}\). Nếu đối thủ được thử \(q=10^8\) chuỗi khác nhau, xác suất trúng là:

\[
\frac{10^8}{10^{10}}=0{,}01=1\%.
\]

Con số 1% chỉ áp dụng cho **mật khẩu sinh ngẫu nhiên đều 10 chữ số** và ngân sách một trăm triệu phỏng đoán độc nhất. Nếu chủ tài khoản tự chọn dãy số theo ngày sinh hoặc mẫu lặp, khả năng đoán thành công trong cùng ngân sách có thể cao hơn nhiều.

### 4.2. Mật khẩu có phân bố lệch

Với phân bố \(p(x)\) không đều, chiến lược tối ưu nếu biết phân bố là thử các mật khẩu theo xác suất giảm dần. Gọi \(x_1,x_2,\dots\) là thứ tự đó:

\[
P(\text{đoán trúng sau }q\text{ lần})=
\sum_{i=1}^{q}p(x_i),
\]

với các \(x_i\) khác nhau. Do đó, **tỷ lệ đoán trúng theo ngân sách** (guessing success curve) có ích hơn việc gắn một con số bit cho từng chuỗi người dùng.

Giả sử trong một tập người dùng giả lập, 20% mật khẩu thuộc 100 lựa chọn phổ biến nhất, 30% tiếp theo nằm trong 10.000 lựa chọn bổ sung và 50% còn lại phân tán trên không gian rộng hơn. Nếu đối thủ thử 100 giá trị phổ biến đầu tiên, tỷ lệ trúng trong mô hình đã là 20%. Việc nhiều tài khoản ở đuôi phân bố có mật khẩu rất mạnh không làm biến mất rủi ro ở 20% đầu.

### 4.3. Guess rank không tự động bằng entropy

*Guess rank* là số thứ tự một chuỗi xuất hiện trong **chiến lược thử đoán cụ thể**. Một công cụ có thể báo “cần khoảng \(10^6\) phỏng đoán” nhưng một đối thủ có dữ liệu rò rỉ mới hơn hoặc biết tên dịch vụ có thể xếp chuỗi lên trước. Lấy \(\log_2(10^6)\approx19{,}9\) bit đôi khi giúp hình dung quy mô số lần thử, nhưng **không chứng minh chuỗi đó có Shannon entropy hoặc min-entropy bằng 19,9 bit**.

## 5. Hai tình huống tấn công phải tính riêng

### 5.1. Đoán mật khẩu trực tuyến

Đối thủ phải gửi yêu cầu xác thực qua ứng dụng. Ngân sách \(q\) bị ảnh hưởng bởi:

- Rate limit theo tài khoản, nguồn và rủi ro; phát hiện hành vi tự động và kiểm soát tài nguyên.
- Khóa mềm, trì hoãn hoặc bước xác minh bổ sung được thiết kế để tránh gây từ chối dịch vụ cho nạn nhân.
- MFA: trúng mật khẩu chưa chắc có đủ quyền đăng nhập.
- Các giới hạn thực tế như thời gian, số lượng yêu cầu, cảnh báo vận hành và thay đổi thông tin xác thực.

Một mã ngắn có entropy thấp có thể được dùng trong **giao thức có giới hạn lần thử mạnh, hết hạn nhanh và ràng buộc ngữ cảnh**, ví dụ mã xác minh một lần; điều đó không làm mã ấy trở thành mật khẩu tài khoản phù hợp nếu bị lộ hash và có thể thử ngoại tuyến.

### 5.2. Dò đoán ngoại tuyến sau khi lộ bảng hash

Khi có bản sao hash, đối thủ thường thử ứng viên trên hạ tầng của mình. Họ không cần gửi yêu cầu qua API; **rate limit, CAPTCHA hoặc khóa tài khoản của hệ thống không hạn chế các lần thử ngoại tuyến**.

Chi phí kiểm tra một ứng viên lúc này phụ thuộc vào thuật toán, tham số, phần cứng, bộ nhớ, mức song song, cách đối thủ tối ưu hóa và số hash mục tiêu. Password hashing chuyên dụng nhằm tăng chi phí đó:

| Thuật toán | Nhóm cơ chế chính | Ý nghĩa khi đánh giá ngân sách đoán |
|---|---|---|
| **Argon2id** | Chi phí CPU/thời gian và bộ nhớ có thể điều chỉnh | Phải đo cả tốc độ và giới hạn bộ nhớ khi chạy song song |
| **scrypt** | Hàm dẫn xuất dùng nhiều bộ nhớ | Đánh giá tham số N/r/p, bộ nhớ và thông lượng thực |
| **bcrypt** | Work factor điều chỉnh số phép tính | Cần quan tâm cost, phiên bản và giới hạn đầu vào theo byte |
| **PBKDF2-HMAC** | Lặp nhiều lần PRF/HMAC | Cần chọn số vòng lặp và xem xét mức tăng tốc phần cứng của đối thủ |

Không thể suy tốc độ dò hash của đối thủ trực tiếp từ độ trễ 100 ms của một máy chủ: họ có thể dùng phần cứng khác, xử lý song song hoặc tối ưu cho thuật toán. Đồng thời, các thuật toán dùng bộ nhớ nhiều vẫn cần giới hạn mức đồng thời để tránh chính máy chủ đăng nhập bị cạn RAM.

**Salt ngẫu nhiên và riêng cho từng hash** chống tái sử dụng kết quả giữa các tài khoản, buộc đối thủ xử lý các salt khác nhau và làm cùng một mật khẩu thường sinh ra hash khác nhau. Salt **không tăng entropy vốn có của mật khẩu**, không phải bí mật và không ngăn đối thủ thử đoán một hash đã lộ. **Pepper** (nếu dùng) là bí mật phía ứng dụng, có thể bổ sung một lớp bảo vệ trước một số kịch bản lộ database, nhưng cũng không làm thay đổi phân bố mật khẩu người dùng đã chọn.

## 6. Kết hợp ngân sách đoán, thời gian và xác suất

Một báo cáo có thể đặt ngân sách thử đoán minh họa bằng:

\[
q=r\times T,
\]

trong đó \(r\) là tốc độ thử đoán **của đối thủ theo mô hình giả định** (lần/giây), còn \(T\) là thời gian tấn công (giây). Nếu đối thủ có thể thử \(10^3\) ứng viên/giây trong một ngày, \(q\approx8{,}64\times10^7\) ứng viên. Đây **không phải tốc độ mặc định** của Argon2id, bcrypt, scrypt hay PBKDF2; muốn báo cáo thực tế phải định lượng tốc độ trên công cụ và điều kiện liên quan.

Ví dụ, với **5 từ độc lập, đều** từ danh sách 7.776 từ, \(N\approx2{,}84\times10^{19}\). Nếu đối thủ có ngân sách \(q=10^9\) lần thử *khác nhau* trên một mật khẩu, xác suất đoán trúng xấp xỉ:

\[
P\approx\frac{10^9}{2{,}84\times10^{19}}
\approx3{,}5\times10^{-11}.
\]

Ngược lại, một cụm năm từ do người tự nghĩ có thể nằm trong danh sách ưu tiên của đối thủ rất sớm. Không thể dùng công thức trên nếu không có bằng chứng về quá trình rút từ ngẫu nhiên. Con số này cũng chỉ xét **một mật khẩu mục tiêu**; khi đối thủ nhắm nhiều tài khoản, xác suất đoán được *ít nhất một tài khoản* có thể khác đáng kể.

Một ước lượng thời gian “vét cạn toàn bộ không gian” hoặc “trung bình đi một nửa không gian” chỉ có cơ sở khi phân bố và chiến lược thử được nêu rõ. Đối với mật khẩu do con người chọn, đối thủ thường thành công nhanh hơn giả định vét cạn đều nếu đã có mẫu phổ biến hoặc dữ liệu liên quan người dùng.

### Bảng ghi giả định trước khi công bố kết quả

| Giả định phải ghi rõ | Ví dụ hợp lệ | Nếu thiếu sẽ dẫn đến |
|---|---|---|
| Đối tượng | Một tài khoản hay nhiều tài khoản | Nhầm xác suất cho một mục tiêu với rủi ro cả tập người dùng |
| Cách chọn mật khẩu | CSPRNG đều, cụm từ chọn bằng xúc xắc, hoặc người dùng tự nghĩ | Áp dụng sai entropy lý thuyết |
| Thông tin đối thủ có | Chỉ hash; hash và username; hoặc cả dữ liệu rò rỉ trước đó | Sai thứ tự đoán |
| Kênh tấn công | Online qua API hay offline với hash bị sao chép | Gán nhầm hiệu quả cho rate limit |
| Hash và cấu hình | Thuật toán, salt, tham số chi phí, phiên bản | Đánh giá sai chi phí mỗi phỏng đoán |
| Ngân sách | Số lần thử, thời gian, phần cứng và số mục tiêu | Công bố “mất bao nhiêu năm để crack” thiếu căn cứ |
| Kết quả cần báo cáo | Xác suất trúng trong ngân sách, đường cong đoán trúng, mức bất định | Trộn nhiều thước đo không cùng ý nghĩa |

## 7. Quy trình đánh giá entropy thực tế trong sản phẩm

Đánh giá tốt bắt đầu từ câu hỏi **cần hỗ trợ quyết định nào**, chẳng hạn: “Chính sách mật khẩu có chặn lựa chọn phổ biến không?”, “Người dùng có thể tạo cụm từ ngẫu nhiên an toàn không?” hoặc “Chi phí Argon2id đã làm giảm thông lượng đoán ngoại tuyến đến mức phù hợp chưa?”

### Bước 1 — Chọn mô hình nguồn sinh

Tách rõ mật khẩu do trình quản lý mật khẩu tạo, cụm từ sinh từ danh sách từ có CSPRNG và mật khẩu người dùng tự nghĩ. Với hai nhóm đầu, có thể tính không gian lựa chọn nếu thuật toán sinh được kiểm chứng; với nhóm cuối, chỉ đưa ra **ước lượng mức đoán được** dựa trên mô hình và bằng chứng, không tuyên bố entropy tuyệt đối của mỗi chuỗi.

### Bước 2 — Xác định điều kiện tấn công

Ghi rõ online/offline, thông tin đối thủ biết, số tài khoản mục tiêu, thuật toán hash và tham số hiện hành. Cấu hình cần được benchmark theo phần cứng và ngân sách tài nguyên của hệ thống, rồi xem xét kịch bản đối thủ với phần cứng mạnh hơn. Không lấy tốc độ brute force của SHA-256 để áp trực tiếp lên Argon2id, cũng không lấy thời gian một lần hash phía máy chủ làm tốc độ chắc chắn của đối thủ.

### Bước 3 — Đánh giá mẫu có thể đoán và kiểm tra lộ lọt

Tại thời điểm tạo/đổi mật khẩu, kiểm tra trực tiếp trong bộ nhớ bằng công cụ ước lượng, danh sách mật khẩu đã bị lộ và các quy tắc đơn giản về mẫu liên quan tài khoản. Nên duy trì hỗ trợ mật khẩu dài và trình quản lý mật khẩu; tránh những quy tắc hình thức khiến người dùng chọn các biến thể dễ đoán như bắt buộc “chữ hoa + số + ! ở cuối”.

Không xuất mật khẩu thật sang dashboard, log, công cụ phân tích, sự kiện hay dịch vụ không được kiểm soát. Nếu cần nghiên cứu thống kê, chỉ sử dụng tập dữ liệu tổng hợp hoặc dữ liệu tổng hợp giả lập/được cho phép theo chính sách bảo mật; ưu tiên metric tổng hợp như tỷ lệ bị từ chối do mật khẩu phổ biến, phân bố độ dài đã được gộp, tỷ lệ sử dụng mật khẩu do trình quản lý tạo nếu được đo hợp lệ. Metric tổng hợp cũng cần tránh nhóm quá nhỏ có thể làm lộ thông tin.

### Bước 4 — Lập kịch bản xác suất

Với nguồn CSPRNG đều, tính \(N\) và \(q/N\) theo ngân sách thử đoán. Với mật khẩu người dùng tự đặt, dùng *guessing success curve* từ mô hình đánh giá đã được kiểm nghiệm trên dữ liệu phù hợp; ghi rõ độ lệch và giới hạn mô hình. Không báo một con số “entropy trung bình người dùng” như thể nó quyết định an toàn của mọi tài khoản.

### Bước 5 — Đặt biện pháp bảo vệ phù hợp

- **Ở khâu tạo mật khẩu:** khuyến khích mật khẩu dài, duy nhất cho từng dịch vụ, dùng trình quản lý mật khẩu hoặc cụm từ được chọn ngẫu nhiên.
- **Ở khâu lưu trữ:** dùng password hash chuyên dụng với salt riêng và tham số chi phí được benchmark; tránh SHA-256 trực tiếp, mã hóa có thể giải mã hoặc tự viết hàm dẫn xuất.
- **Ở khâu đăng nhập:** áp dụng rate limit, kiểm soát bot/rủi ro và MFA khi phù hợp, không tiết lộ danh tính tài khoản qua phản hồi lỗi.
- **Trong vận hành:** xem xét điều chỉnh chi phí khi phần cứng thay đổi; hỗ trợ rehash khi đăng nhập thành công và chính sách xử lý hash cũ.
- **Khi xảy ra lộ dữ liệu:** đánh giá thuật toán, chi phí, độ phổ biến mật khẩu và phạm vi hash bị lộ; thực hiện kế hoạch ứng phó, thu hồi phiên/đặt lại mật khẩu theo mức rủi ro. Việc tăng tham số hash *sau* sự cố không làm bản sao hash cũ đã bị lấy đi trở nên khó đoán hơn.

### Bước 6 — Ghi kết quả có thể kiểm chứng

Một kết quả đánh giá nên nêu: phạm vi và giả định, nguồn sinh mật khẩu, công thức hoặc mô hình đoán, tham số hash, ngân sách đối thủ, số liệu thử nghiệm, khoảng bất định và quyết định sản phẩm. Nếu dữ liệu không đủ để định lượng xác suất, hãy ghi **“chưa thể ước lượng đáng tin cậy”** và chỉ rõ kiểm soát có thể áp dụng ngay.

## 8. Bài tập tình huống có lời giải

### Tình huống A — Cùng độ dài, khác cách sinh

Hai người dùng đều có mật khẩu dài 12 ký tự. Người thứ nhất dùng trình quản lý mật khẩu tạo **12 chữ thường a–z độc lập, đều**. Người thứ hai tự nghĩ một từ quen thuộc, viết hoa chữ đầu và thêm năm hiện tại.

**Phân tích:** Chỉ với người thứ nhất ta có cơ sở tính \(12\log_2(26)\approx56{,}4\) bit. Với người thứ hai, độ dài 12 không chứng minh số bit bất định; mẫu từ + năm có thể bị đoán sớm. Không nên dùng cùng một thang \(L\log_2 A\) để đánh giá cả hai.

### Tình huống B — “Thêm salt là thêm entropy mật khẩu?”

Hai tài khoản sử dụng cùng một mật khẩu yếu. Thư viện password hashing sinh salt riêng 128 bit, lưu hai chuỗi hash khác nhau.

**Phân tích:** Salt ngăn đối thủ dùng chung một bảng kết quả tính sẵn cho cả hai salt và giúp cô lập việc dò hash. Tuy nhiên, mật khẩu ban đầu **vẫn yếu theo phân bố lựa chọn của người dùng**. Không được cộng 128 bit salt vào entropy của mật khẩu để tuyên bố “mật khẩu có hơn 128 bit bảo mật”. Nếu biết salt, đối thủ vẫn có thể thử các mật khẩu phổ biến trên từng hash.

### Tình huống C — “Hash dài 256 bit nghĩa là mật khẩu 256 bit?”

Một ứng dụng lưu giá trị dẫn xuất dài 32 byte nhưng mật khẩu gốc là một trong 1.000 mật khẩu phổ biến.

**Phân tích:** Dù đầu ra dài 256 bit, tập ứng viên hiệu quả chỉ có 1.000 giá trị; đối thủ có thể kiểm tra danh sách đó qua hàm hash tương ứng. Việc dùng Argon2id hoặc scrypt làm **mỗi lần kiểm tra tốn chi phí hơn**, nhưng không làm các lựa chọn người dùng trở nên đồng đều trong không gian \(2^{256}\).

### Tình huống D — Ước lượng xác suất thay vì “bao nhiêu năm”

Một dịch vụ khuyến nghị cụm từ gồm 5 từ được sinh đều từ danh sách 7.776 từ; nhóm bảo mật chọn kịch bản một mục tiêu và ngân sách tấn công ngoại tuyến một tỷ ứng viên.

**Phân tích:** Nếu trình sinh thực sự chọn độc lập và đều, xác suất trúng xấp xỉ \(3{,}5\times10^{-11}\), theo phép tính ở mục 6. Báo cáo cần nêu đây là giả định về **nguồn sinh và số lần thử**, không phải dự đoán chắc chắn kẻ tấn công phải mất bao nhiêu năm. Nếu dịch vụ cho người dùng tự chọn năm từ, phép tính không còn áp dụng.

## 9. Những sai lầm cần nhận diện khi review

| Khẳng định | Vấn đề | Cách diễn đạt đúng |
|---|---|---|
| “Mật khẩu dài 16 ký tự nên có 100 bit entropy” | Không chứng minh quy trình chọn đều, độc lập | “Nếu sinh đều từ bảng 94 ký tự thì có khoảng 104,9 bit entropy lý thuyết” |
| “Có chữ hoa, chữ thường, số, ký hiệu là không thể crack” | Cấu trúc có thể dự đoán và xuất hiện trong dữ liệu rò rỉ | “Độ khó đoán phụ thuộc vào phân bố và ngân sách đối thủ” |
| “Mỗi hash chứa salt 128 bit nên mật khẩu tăng thêm 128 bit” | Salt không phải bí mật được chọn bởi người dùng | “Salt cô lập kết quả hash và chống tái sử dụng tính toán” |
| “SHA-256 tạo 256 bit nên đủ bảo vệ mọi mật khẩu” | Hàm băm nhanh thuận tiện cho đoán ngoại tuyến | “Dùng password hashing chuyên dụng có chi phí và salt” |
| “Có CAPTCHA là tránh được mọi dò đoán” | CAPTCHA chỉ ảnh hưởng đường online | “Phải bảo vệ hash bị lộ bằng chi phí tính toán phù hợp” |
| “Phần mềm chấm 4/4 sao nên biết chính xác entropy” | Bộ chấm dựa trên từ điển, mẫu và giả định hữu hạn | “Dùng làm tín hiệu ước lượng, kết hợp kiểm tra mật khẩu lộ và mô hình rủi ro” |
| “Máy chủ hash mất 100 ms nên GPU của đối thủ cũng mất 100 ms” | Phần cứng và mức song song khác nhau | “Benchmark thực tế, ghi giả định và đánh giá phần cứng đối thủ” |

## 10. Checklist kết thúc đánh giá

- [ ] Đã ghi rõ mật khẩu được **sinh bằng CSPRNG** hay **do con người tự chọn**.
- [ ] Chỉ dùng \(L\log_2 A\) hoặc \(\log_2 N\) khi có cơ sở cho giả định đồng đều, độc lập.
- [ ] Phân biệt entropy Shannon, min-entropy, guess rank và xác suất đoán trúng trong ngân sách.
- [ ] Với mật khẩu người dùng tự chọn, đã xét từ điển, rò rỉ, mẫu phổ biến, ngôn ngữ và thông tin liên quan tài khoản.
- [ ] Đã tách rõ đánh giá online và offline, không dựa vào rate limit khi hash bị đánh cắp.
- [ ] Đã ghi thuật toán hash, salt, tham số chi phí và giả định tốc độ phần cứng của đối thủ.
- [ ] Không cộng entropy của salt hoặc độ dài đầu ra hash vào entropy của mật khẩu.
- [ ] Có chính sách khuyến khích mật khẩu dài, duy nhất, được sinh ngẫu nhiên và kiểm tra mật khẩu đã lộ.
- [ ] Việc đo lường không lưu, log hoặc chia sẻ plaintext password và các bí mật khôi phục.
- [ ] Kết luận nêu phạm vi áp dụng, mức bất định và quyết định giảm rủi ro tương ứng.

**Kết luận:** Đánh giá entropy thực tế không phải phép đếm nhóm ký tự. Với mật khẩu sinh ngẫu nhiên, có thể tính entropy từ quy trình sinh đã được xác nhận. Với mật khẩu do con người chọn, cần xem xét xác suất lựa chọn và thứ tự thử đoán của đối thủ. Trong hệ thống lưu mật khẩu an toàn, **khả năng khó đoán của bí mật** và **chi phí mỗi lần thử do Argon2id, bcrypt, scrypt hoặc PBKDF2 tạo ra** là hai yếu tố phối hợp với nhau; không yếu tố nào thay thế yếu tố còn lại.
