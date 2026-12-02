# Mật khẩu người dùng thường yếu: entropy và khả năng bị đoán

Mật khẩu là một bí mật mà người dùng phải nhớ hoặc lưu giữ. Trong thực tế, nhiều người tự chọn mật khẩu theo các quy luật dễ nhớ: từ quen thuộc, tên riêng, ngày sinh, dãy số liên tiếp, tên dịch vụ hoặc một mẫu có thêm chữ hoa và ký tự đặc biệt. Những mẫu này cũng dễ xuất hiện ở đầu danh sách thử đoán của kẻ tấn công. Vì vậy, **một mật khẩu dài hoặc nhìn có vẻ phức tạp chưa chắc khó đoán**.

Đối với một hệ thống lưu và xác minh mật khẩu, sự yếu kém của mật khẩu có thể trở nên đặc biệt nguy hiểm khi cơ sở dữ liệu hoặc bản sao lưu chứa password hash bị lấy cắp. Kẻ tấn công có thể thử đoán **ngoại tuyến** trên thiết bị của họ. Thuật toán password hashing như Argon2id làm chậm từng phép thử, nhưng không thể biến một bí mật quá dễ đoán thành bí mật mạnh. Hiểu khái niệm **entropy** giúp người thiết kế phân biệt những gì thuộc về lựa chọn mật khẩu và những gì thuộc về cách lưu trữ, xác minh.

## 1. Entropy trong bài toán mật khẩu là gì?

Trong lý thuyết thông tin, entropy mô tả độ bất định của một biến ngẫu nhiên. Khi nói một mật khẩu “có bao nhiêu bit entropy”, ta phải biết **quy trình sinh mật khẩu và xác suất các kết quả**, chứ không chỉ nhìn vào chuỗi ký tự cuối cùng.

### Trường hợp sinh ngẫu nhiên đều

Nếu một bộ sinh chọn độc lập, đồng đều một giá trị trong **N** khả năng, entropy là:

\[
H = \log_2(N)\text{ bit}
\]

Nếu mỗi vị trí được chọn độc lập và đều từ một bảng chữ cái có **A** ký tự, với độ dài cố định **L**:

\[
N=A^L,\qquad H=L\log_2(A)
\]

Ví dụ, một mã số gồm 8 chữ số được sinh ngẫu nhiên đều có \(10^8\) khả năng, tương ứng khoảng **26,6 bit**. Một chuỗi 16 ký tự sinh độc lập từ 62 ký tự gồm chữ hoa, chữ thường và chữ số có khoảng **95,3 bit**.

Đây là công thức cho **quy trình sinh ngẫu nhiên đều**. Không được lấy công thức này áp dụng máy móc vào mật khẩu do con người tự chọn. Một người luôn đặt theo mẫu `TenRieng+Nam+!` không tạo ra tất cả chuỗi có cùng xác suất như bộ sinh ngẫu nhiên an toàn.

| Quy trình tạo bí mật | Số khả năng nếu chọn đều | Entropy lý thuyết xấp xỉ |
| --- | ---: | ---: |
| PIN 4 chữ số, ngẫu nhiên | \(10^4\) | 13,3 bit |
| PIN 6 chữ số, ngẫu nhiên | \(10^6\) | 19,9 bit |
| PIN 8 chữ số, ngẫu nhiên | \(10^8\) | 26,6 bit |
| 12 chữ thường, ngẫu nhiên từ 26 chữ cái | \(26^{12}\) | 56,4 bit |
| 16 ký tự chữ hoa/thường và số, ngẫu nhiên từ 62 ký tự | \(62^{16}\) | 95,3 bit |
| 4 từ được chọn ngẫu nhiên độc lập từ danh sách 7.776 từ | \(7776^4\) | 51,7 bit |
| 5 từ được chọn ngẫu nhiên độc lập từ danh sách 7.776 từ | \(7776^5\) | 64,6 bit |

Các ví dụ về từ chỉ đúng khi danh sách có 7.776 lựa chọn phân biệt và **mỗi từ thật sự được chọn ngẫu nhiên, độc lập, đồng xác suất**. Một câu trích dẫn nổi tiếng hoặc bốn từ tự liên tưởng không có bảo đảm tương đương.

### Entropy của phân bố thực tế

Người dùng không chọn tất cả mật khẩu với xác suất bằng nhau. Gọi \(p_i\) là xác suất một người chọn mật khẩu thứ \(i\) trong quần thể đang xét, entropy Shannon là:

\[
H(X)=-\sum_i p_i\log_2(p_i)
\]

Một khái niệm khác là **min-entropy**:

\[
H_\infty(X)=-\log_2\left(\max_i p_i\right)
\]

Min-entropy nhấn mạnh khả năng có một kết quả được chọn quá thường xuyên. Ví dụ, trong một quần thể giả định, nếu **10%** tài khoản dùng cùng một mật khẩu, chỉ **một lần đoán** đúng mật khẩu phổ biến đó có thể trúng 10% tài khoản; min-entropy của phân bố không vượt quá \(-\log_2(0{,}1)\approx3{,}32\) bit, cho dù bộ ký tự cho phép hàng tỷ chuỗi.

Shannon entropy, min-entropy và số phép đoán cần thiết không phải cùng một đại lượng. Với một cuộc tấn công cụ thể, điều đáng quan tâm là **xác suất đoán trúng sau một số lần thử** khi đối thủ sắp xếp ứng viên từ dễ trúng đến khó trúng. Nếu \(p_1\ge p_2\ge\cdots\), xác suất trúng trong \(q\) phép đoán đầu tiên là \(p_1+p_2+\cdots+p_q\). Các phân bố này khó biết chính xác, nên số “bit entropy” gán cho một mật khẩu do con người tự chọn chỉ có thể là **ước lượng theo mô hình**, không phải một phép đo chắc chắn từ độ dài và tập ký tự.

## 2. Vì sao mật khẩu do người dùng tự chọn thường dễ đoán?

### Mật khẩu tập trung vào một số mẫu phổ biến

Khi phải ghi nhớ, người dùng thường ưu tiên sự quen thuộc và tính lặp lại. Nhiều lựa chọn rơi vào các nhóm:

- Dãy phím hoặc số dễ thấy, chẳng hạn `12345678` hoặc `qwerty`.
- Từ thông dụng, tên riêng, biệt danh, địa danh, tên đội bóng hoặc tên ứng dụng.
- Ngày tháng, năm hiện tại, năm sinh, số điện thoại hay thông tin có thể suy ra từ hồ sơ công khai.
- Mẫu thay thế ký tự quen thuộc như `a → @`, `o → 0`, rồi thêm `!` ở cuối.
- Một mật khẩu cũ được nối thêm số tăng dần sau mỗi lần hệ thống buộc thay đổi.
- Cùng một mật khẩu sử dụng trên nhiều dịch vụ khác nhau.

Ví dụ minh họa, `Matkhau2026!` có chữ hoa, chữ thường, chữ số và ký tự đặc biệt. Tuy nhiên, nó theo khuôn mẫu từ quen thuộc + năm + dấu kết thúc, là loại ứng viên mà một chương trình dò đoán có thể ưu tiên. **Chỉ ép đủ bốn nhóm ký tự không tạo ra tính ngẫu nhiên**.

Mật khẩu tái sử dụng còn làm thay đổi mô hình đe dọa: nếu mật khẩu đã lộ từ dịch vụ A, đối thủ có thể thử chính giá trị đó với tài khoản ở dịch vụ B mà không cần tự suy luận entropy của mật khẩu mới. Đây là một trong những lý do quan trọng để mỗi tài khoản có **mật khẩu riêng biệt**.

### Thông tin cá nhân giúp thu hẹp không gian tìm kiếm

Trong tấn công có chủ đích, đối thủ có thể biết tên, năm sinh, biệt danh, tên công ty, dự án, tên thú cưng hoặc các mẫu thường dùng. Họ không cần duyệt tất cả chuỗi có thể sinh từ bàn phím; họ ưu tiên các kết hợp có xác suất cao với người dùng hoặc tổ chức bị nhắm tới.

Một mật khẩu có nhiều ký tự nhưng được tạo từ thông tin dễ tìm có thể kém an toàn hơn một chuỗi ngắn hơn được sinh **thật sự ngẫu nhiên**. Độ dài vẫn rất hữu ích, nhưng cần kết hợp với **khả năng chống đoán theo quy luật**, không chỉ độ dài hình thức.

### Người dùng thường đánh giá sai độ khó đoán

Khả năng con người đọc một chuỗi rồi thấy “rối” không tương đương với entropy. Máy có thể tự động kiểm tra các mẫu thông dụng, các phép thay chữ thành số và tập hợp mật khẩu đã rò rỉ. Một mật khẩu có vẻ lạ với người sử dụng vẫn có thể nằm ở rất gần đầu danh sách thử đoán của đối thủ.

## 3. Mật khẩu yếu bị khai thác như thế nào?

Hai bối cảnh cần phân biệt là **thử đăng nhập trực tuyến** và **dò đoán ngoại tuyến từ hash bị lộ**.

| Đặc điểm | Thử mật khẩu trực tuyến | Thử đoán ngoại tuyến |
| --- | --- | --- |
| Đối thủ kiểm tra ứng viên ở đâu? | Gửi yêu cầu tới máy chủ đăng nhập | Tính toán trên phần cứng do đối thủ kiểm soát |
| Điều kiện cần | Truy cập giao diện xác thực | Có hash và thông tin xác minh liên quan từ nguồn bị lộ |
| Giới hạn tốc độ và khóa tài khoản | Có thể cản trở đáng kể nếu thiết kế hợp lý | Không tác động trực tiếp tới quá trình tính hash ngoại tuyến |
| Yếu tố làm tăng chi phí mỗi lần thử | Rate limiting, các kiểm soát xác thực; chi phí xác minh ở máy chủ | KDF/password hashing, salt riêng, tham số chi phí, tài nguyên đối thủ |
| Nguy cơ từ tái sử dụng mật khẩu | Thử đăng nhập bằng mật khẩu lộ ở dịch vụ khác | Mật khẩu đoán được có thể được thử tại các dịch vụ khác |
| Kiểm soát bổ sung | MFA, phát hiện bất thường, quản lý phiên | Mã hóa backup, giới hạn quyền đọc dữ liệu, pepper được giữ riêng, MFA bảo vệ bước đăng nhập tiếp theo |

```mermaid
flowchart TD
    A[Người dùng tạo mật khẩu dễ đoán] --> B[Đối thủ xây danh sách ứng viên ưu tiên]
    B --> C{Đã lấy được hash?}
    C -->|Không| D[Thử trên API đăng nhập]
    D --> E[Rate limiting và các kiểm soát trực tuyến]
    C -->|Có| F[Kiểm tra ứng viên ngoại tuyến bằng hash và salt]
    F --> G[Chi phí mỗi lần thử phụ thuộc KDF và tham số]
    E --> H{Có đoán đúng?}
    G --> H
    H -->|Có| I[Nguy cơ chiếm tài khoản hoặc tái sử dụng mật khẩu]
    H -->|Không| J[Đối thủ chọn ứng viên tiếp theo]
```

### Tại sao hash tốt vẫn có thể bị đoán?

Nếu kẻ tấn công có chuỗi hash lưu trong cơ sở dữ liệu, họ thường thấy tên thuật toán, salt và các tham số chi phí. Họ có thể chọn một mật khẩu ứng viên, chạy đúng quy trình kiểm tra rồi so khớp. **Hash không có phép giải mã**; việc khôi phục mật khẩu trong trường hợp này thực chất là **thử đoán cho đến khi trúng**.

Password hashing chậm làm mỗi lần thử đắt đỏ hơn, nhưng nếu người dùng chọn một trong vài mật khẩu phổ biến nhất, đối thủ có thể chỉ cần rất ít phép thử. Điều này giải thích vì sao hệ thống phải xử lý **cả chất lượng mật khẩu lẫn cách lưu hash**.

## 4. Ví dụ định lượng: số khả năng khác với thời gian dò đoán

Giả sử một bí mật là **PIN gồm 8 chữ số được sinh ngẫu nhiên đều**. Nó có \(10^8=100.000.000\) khả năng. Nếu thử hết toàn bộ không gian, số lần thử tối đa là 100 triệu; khi không có thông tin bổ sung và sắp xếp ngẫu nhiên, số lần thử trung bình để trúng xấp xỉ một nửa.

| Tốc độ kiểm tra giả định | Thời gian thử tối đa 100 triệu ứng viên | Thời gian trung bình xấp xỉ |
| --- | ---: | ---: |
| 100 ứng viên/giây | 11,6 ngày | 5,8 ngày |
| 100.000 ứng viên/giây | 16 phút 40 giây | 8 phút 20 giây |

**Các tốc độ trên chỉ là giả định toán học để so sánh**, không phải số đo cho Argon2id, bcrypt hay phần cứng cụ thể. Tốc độ thực phụ thuộc thuật toán, tham số, lượng bộ nhớ, số thiết bị, mức song song và phương pháp tấn công. Một PIN dùng trong môi trường có giới hạn số lần nhập bằng phần cứng hoặc dịch vụ có thể có mô hình rủi ro khác một PIN mà hash đã bị lộ và có thể thử ngoại tuyến.

Hơn nữa, người dùng tự chọn `12345678` thì đối thủ có thể thử đúng ngay từ đầu; không thể lấy 100 triệu khả năng lý thuyết để chứng minh mật khẩu đó có 26,6 bit entropy thực tế.

Ví dụ khác, một hệ thống giả định có **20%** người dùng chọn mật khẩu nằm trong danh sách 100 giá trị rất phổ biến. Một đối thủ có đủ khả năng thử đúng 100 giá trị đó cho mỗi tài khoản sẽ có cơ hội tìm ra mật khẩu của khoảng 20% tài khoản, bất kể hệ thống về mặt cú pháp chấp nhận bao nhiêu ký tự. Con số 20% chỉ minh họa cơ chế phân bố xác suất, không phải thống kê phổ quát.

## 5. Salt và password hashing hỗ trợ thế nào khi entropy thấp?

Hệ thống xác thực nên lưu **hash mật khẩu chuyên dụng** thay vì mật khẩu bản rõ, mật khẩu có thể giải mã hay kết quả trực tiếp của các hàm hash nhanh như SHA-256. Cách phòng vệ phù hợp gồm:

1. **Salt ngẫu nhiên riêng cho từng bản ghi.** Nếu hai người cùng dùng một mật khẩu, salt khác nhau làm hash khác nhau. Salt ngăn việc tái sử dụng bảng kết quả tính sẵn giữa nhiều tài khoản, nhưng **không thêm entropy vào mật khẩu mà người dùng đã chọn**.
2. **KDF/password hashing có chi phí được điều chỉnh.** Argon2id, scrypt, bcrypt hoặc PBKDF2 được thiết kế để mỗi lần kiểm tra mật khẩu tốn nhiều tài nguyên hơn so với một phép SHA-256 đơn giản.
3. **Cấu hình theo hạ tầng thực tế.** Tăng tham số chi phí có thể làm chậm đối thủ nhưng cũng làm tăng độ trễ, tiêu thụ CPU/RAM và nguy cơ cạn tài nguyên trên máy chủ đăng nhập. Cần đo cả tải đồng thời.
4. **Lưu định dạng hash có thuật toán, salt và tham số.** Khi chính sách thay đổi, hệ thống có thể kiểm tra hash cũ và tạo hash mới sau một lần đăng nhập thành công.
5. **Phòng thủ nhiều lớp.** Chặn những mật khẩu quá phổ biến hoặc đã biết bị lộ; thêm MFA, giới hạn tốc độ đăng nhập và bảo vệ backup chứa hash.

### So sánh nhanh các lựa chọn

| Thuật toán | Cơ chế chi phí liên quan tới tấn công ngoại tuyến | Lưu ý thực hành |
| --- | --- | --- |
| **Argon2id** | Có thể điều chỉnh thời gian, bộ nhớ và mức song song | Thường được ưu tiên khi hệ sinh thái hỗ trợ; cần đo RAM và tải xác minh |
| **scrypt** | Dùng đáng kể bộ nhớ cùng chi phí tính toán | Lựa chọn thay thế phù hợp với tham số được hiệu chỉnh |
| **bcrypt** | Điều chỉnh số vòng xử lý qua `cost` | Có giới hạn đầu vào thường gặp 72 byte, cần hiểu hành vi thư viện với mật khẩu dài |
| **PBKDF2** | Lặp lại nhiều phép tính HMAC theo số vòng được cấu hình | Có tính tương thích rộng, chủ yếu làm tăng chi phí tính toán |

**Không có thuật toán nào cứu được một mật khẩu dễ đoán chỉ bằng việc thay tên thuật toán.** Một hash Argon2id tốt khiến việc thử đoán tốn chi phí, nhưng vẫn có thể bị đoán nếu ứng viên đúng nằm ngay trong vài lần thử đầu. Ngược lại, mật khẩu ngẫu nhiên mạnh không phải lý do để dùng thuật toán hash quá nhanh hoặc bỏ salt.

Pepper có thể thêm một lớp bí mật được quản lý ngoài cơ sở dữ liệu, nhưng chỉ hữu ích khi được triển khai và giữ độc lập đúng cách. Pepper không sửa được việc người dùng đặt mật khẩu phổ biến hoặc dùng lại mật khẩu ở nhiều dịch vụ.

## 6. Tạo mật khẩu khó đoán trong thực tế

### Lựa chọn A — Mật khẩu ngẫu nhiên bằng password manager

Cách thuận tiện cho nhiều tài khoản là dùng trình quản lý mật khẩu đáng tin cậy để **sinh một mật khẩu riêng cho mỗi dịch vụ**. Với tài khoản không cần nhớ mật khẩu bằng đầu, một chuỗi dài được tạo từ bộ sinh số ngẫu nhiên an toàn là lựa chọn rõ ràng hơn so với tự nghĩ ra mẫu chữ-số-ký-hiệu.

Ví dụ, sinh **20 ký tự độc lập, đều** từ bảng chữ cái gồm 64 ký tự sẽ cho entropy lý thuyết:

\[
20\log_2(64)=20\times6=120\text{ bit}
\]

Con số này dựa trên chất lượng bộ sinh ngẫu nhiên và việc chọn mỗi ký tự độc lập. Nếu người dùng tự viết 20 ký tự theo một mẫu quen thuộc, phép tính không còn áp dụng.

### Lựa chọn B — Passphrase gồm các từ được chọn ngẫu nhiên

Khi cần nhập thủ công và dễ ghi nhớ hơn, có thể dùng một cụm từ gồm **nhiều từ chọn ngẫu nhiên độc lập** từ danh sách thích hợp. Ví dụ, với danh sách 7.776 từ phân biệt, năm từ được rút ngẫu nhiên có khoảng 64,6 bit entropy lý thuyết.

Để phép tính có ý nghĩa, cần dùng nguồn ngẫu nhiên an toàn, biết rõ danh sách được chọn và tránh tự thay từ theo chủ đề, chủ ý tạo câu có nghĩa, lấy câu nói nổi tiếng hoặc chọn lại các kết quả “khó nhớ” theo cảm tính. Các dấu cách hoặc dấu nối phục vụ việc nhập; chúng không tự động làm tăng số bit nếu quy trình nối là cố định.

### Những cách tưởng mạnh nhưng không tạo thêm nhiều an toàn

| Cách tạo mật khẩu | Vì sao cần thận trọng |
| --- | --- |
| Viết hoa chữ đầu, thêm năm và dấu `!` | Mẫu biến đổi phổ biến, dễ xuất hiện trong danh sách thử đoán |
| Đảo ngược tên riêng hoặc thay một chữ bằng số | Có thể suy ra từ thông tin cá nhân và các quy tắc thay thế quen thuộc |
| Ghép các từ tự chọn vì dễ nhớ | Các từ không được rút ngẫu nhiên độc lập, khó tính entropy chính xác |
| Thay cùng một ký tự theo từng website | Nếu quy tắc bị đoán, mật khẩu ở nhiều website có thể liên quan với nhau |
| Dùng lại mật khẩu sinh ngẫu nhiên ở mọi tài khoản | Một lần rò rỉ hoặc lừa đảo có thể ảnh hưởng nhiều dịch vụ |

## 7. Thực hành Python: tạo mật khẩu ngẫu nhiên và tính entropy lý thuyết

Đoạn mã dưới đây dùng thư viện chuẩn Python. `secrets.choice` lấy lựa chọn dựa trên nguồn ngẫu nhiên phù hợp cho bí mật, còn `math.log2` tính số bit lý thuyết theo **quy trình sinh đã biết**.

```python
import math
import secrets
import string

# 52 chữ cái + 10 chữ số + 2 ký tự -_ = 64 ký tự.
alphabet = string.ascii_letters + string.digits + "-_"
length = 20

# Mỗi ký tự được chọn độc lập từ alphabet.
password = "".join(secrets.choice(alphabet) for _ in range(length))

theoretical_entropy_bits = length * math.log2(len(alphabet))
print(f"Độ dài: {len(password)} ký tự")
print(f"Entropy lý thuyết: {theoretical_entropy_bits:.1f} bit")

# Biến 'password' chứa bí mật đã tạo. Khi tích hợp thực tế,
# hãy chuyển trực tiếp vào trình quản lý mật khẩu hoặc nơi cần dùng.
# Không ghi mật khẩu vào log, telemetry hay mã nguồn.
```

Kết quả về entropy của cấu hình này là `120.0 bit`, còn giá trị `password` thay đổi ở mỗi lần chạy. **Đừng dùng công thức trên làm “máy chấm điểm” cho mật khẩu người dùng gõ vào**: công thức chỉ đúng khi biết chắc cách sinh các ký tự là độc lập và đồng đều.

Tương tự, nếu sử dụng danh sách từ, quy trình rút từ phải độc lập và đều. Một chương trình thực tế cần dùng nguồn từ phù hợp với ngôn ngữ và bảo đảm danh sách không chứa từ trùng hoặc quá khó nhập.

## 8. Thiết kế chính sách mật khẩu không gây phản tác dụng

Hệ thống phải giúp người dùng có khả năng chọn bí mật khó đoán mà vẫn sử dụng được lâu dài:

- **Chấp nhận mật khẩu dài và passphrase.** Giới hạn độ dài cần đủ rộng cho mật khẩu được sinh và passphrase; xác định rõ cách xử lý Unicode, số byte đầu vào và giới hạn tài nguyên để tránh hành vi cắt ngầm.
- **Cho phép dán mật khẩu và dùng password manager.** Không ngăn người dùng sử dụng công cụ tạo và lưu mật khẩu riêng cho từng website.
- **Chặn mật khẩu phổ biến, đã bị lộ hoặc rõ ràng liên quan đến tài khoản.** Kiểm tra theo chính sách và nguồn dữ liệu phù hợp; cân nhắc quyền riêng tư khi dùng dịch vụ kiểm tra mật khẩu bị rò rỉ.
- **Tránh bắt buộc các mẫu thành phần hình thức.** Ép có chữ hoa, chữ thường, số và ký hiệu không tự bảo đảm entropy, thường tạo ra các mẫu dự đoán được.
- **Không tự ý bắt người dùng đổi mật khẩu định kỳ khi không có lý do.** Việc buộc thay đổi liên tục có thể thúc đẩy các biến thể rất dễ đoán. Cần đổi khi có dấu hiệu hoặc bằng chứng mật khẩu bị lộ, theo chính sách áp dụng.
- **Hỗ trợ MFA, đặc biệt với tài khoản rủi ro cao.** MFA giảm tác động khi mật khẩu bị đoán hoặc bị lừa lấy, dù không thay thế mật khẩu mạnh.
- **Giới hạn số lần đăng nhập sai và theo dõi bất thường.** Đây là biện pháp cho tấn công trực tuyến; vẫn phải bảo vệ bản backup và cơ sở dữ liệu hash trước truy cập trái phép.

Các bộ kiểm tra sức mạnh mật khẩu nên được coi là **công cụ gợi ý**. Một bộ kiểm tra dựa trên mẫu, danh sách mật khẩu đã lộ và từ điển thường phản ánh khả năng đoán thực tế tốt hơn quy tắc “có đủ bốn nhóm ký tự”, nhưng không thể đo chính xác entropy của mọi mật khẩu cá nhân từ một chuỗi duy nhất.

### Khi nâng cấp hash cho tài khoản đang tồn tại

Nếu hệ thống chuyển từ hash nhanh hoặc tham số quá thấp sang Argon2id, scrypt, bcrypt hoặc PBKDF2 được cấu hình phù hợp, bản ghi cũ có thể được **xác minh bằng định dạng cũ rồi rehash từ mật khẩu người dùng vừa nhập**. Chỉ thực hiện rehash sau khi xác minh thành công; cập nhật có điều kiện để tránh ghi đè thao tác đổi mật khẩu xảy ra đồng thời.

Nâng cấp hash làm chậm dò đoán từ bản ghi bị lộ sau đó, **không tăng entropy của mật khẩu hiện tại**. Nếu mật khẩu yếu hoặc đã xác định bị rò rỉ, cần quy trình yêu cầu người dùng chọn mật khẩu mới. Backup cũ có thể còn giữ hash trước khi nâng cấp nên cũng cần chính sách truy cập, mã hóa và thời hạn lưu riêng.

## 9. Bài tập tình huống

### Tình huống 1 — Dài nhưng theo mẫu

Một người dùng đặt mật khẩu `TenCongTy2026!`. Nó dài, có chữ hoa, chữ thường, số và ký hiệu. **Có thể khẳng định nó có entropy cao bằng cách lấy số ký tự nhân với \(\log_2(\text{bảng chữ cái})\) không?**

**Trả lời:** Không. Công thức ấy giả định mọi vị trí đều được chọn ngẫu nhiên độc lập. Tên công ty, năm và dấu kết thúc theo mẫu là thông tin rất có thể được ưu tiên đoán. Nên dùng mật khẩu riêng do password manager tạo hoặc passphrase rút ngẫu nhiên.

### Tình huống 2 — Có salt nên đã đủ?

Một hệ thống lưu `SHA256(salt || password)`, trong đó salt là 16 byte ngẫu nhiên riêng cho mỗi tài khoản. **Nếu CSDL bị lộ, hệ thống có được coi là chống dò đoán ngoại tuyến tốt không?**

**Trả lời:** Không. Salt giảm tái sử dụng phép tính giữa nhiều bản ghi nhưng SHA-256 vẫn rất nhanh. Hệ thống cần password hashing chuyên dụng với chi phí phù hợp; đồng thời cải thiện chính sách mật khẩu và bảo vệ dữ liệu lưu trữ.

### Tình huống 3 — Passphrase thực sự ngẫu nhiên

Một chương trình chọn độc lập, đều **5 từ** từ danh sách 7.776 từ không trùng. Người dùng khác tự nghĩ một câu gồm 5 từ quen thuộc. **Hai người có chắc có entropy như nhau không?**

**Trả lời:** Không. Quy trình sinh ngẫu nhiên có entropy lý thuyết khoảng 64,6 bit. Câu tự nghĩ có phân bố chịu ảnh hưởng của ngôn ngữ, câu nói và thói quen; không thể gán cùng số bit chỉ vì cùng số từ.

### Tình huống 4 — Hash mạnh và mật khẩu phổ biến

Một bản backup chứa hash Argon2id với salt riêng và tham số chi phí được hiệu chỉnh tốt, nhưng nhiều tài khoản dùng mật khẩu phổ biến. **Biện pháp nào đang có tác dụng và biện pháp nào còn thiếu?**

**Trả lời:** Argon2id và salt làm đối thủ tốn chi phí mỗi phép đoán ngoại tuyến và khó tái sử dụng phép tính giữa tài khoản. Tuy nhiên, mật khẩu phổ biến vẫn có thể trúng ngay trong các lần thử đầu; cần chặn mật khẩu yếu/đã lộ, hỗ trợ mật khẩu sinh ngẫu nhiên, MFA và bảo vệ backup.

### Tình huống 5 — PIN có giới hạn số lần thử

Một thiết bị chỉ chấp nhận PIN 6 chữ số, nhưng thực thi giới hạn số lần thử bằng phần cứng được bảo vệ. **Có được lấy kết quả thử PIN ngoại tuyến để dự đoán trực tiếp khả năng vượt khóa thiết bị không?**

**Trả lời:** Không. Không gian PIN 6 chữ số sinh đều có khoảng 19,9 bit, nhưng thời gian và khả năng thử thực tế còn phụ thuộc cách thiết bị thực thi giới hạn, khả năng trích xuất dữ liệu xác minh và mức độ kháng can thiệp. Phải mô hình hóa đúng bối cảnh: bị lộ hash có thể thử ngoại tuyến khác với thiết bị chỉ cho phép vài lần nhập.

## 10. Kết nối entropy với thiết kế đăng nhập an toàn

Khi đánh giá một hệ thống mật khẩu, cần trả lời đồng thời ba nhóm câu hỏi. **Mật khẩu được tạo như thế nào?** Người dùng tự nghĩ theo thói quen, dùng lại trên nhiều dịch vụ, hay được sinh độc lập và ngẫu nhiên? **Hash được lưu thế nào?** Có salt ngẫu nhiên riêng, dùng Argon2id hoặc thuật toán phù hợp với tham số chi phí được đo đạc, có quy trình nâng cấp hash hay không? **Luồng xác thực và dữ liệu được bảo vệ ra sao?** Có giới hạn số lần thử trực tuyến, MFA, xử lý phiên an toàn, mã hóa backup và kiểm soát quyền đọc hash hay không?

Số ký tự và tập ký tự chỉ cung cấp **giới hạn entropy lý thuyết khi biết quy trình tạo**. Với mật khẩu do con người tự chọn, những mẫu quen thuộc và thông tin bị lộ làm khả năng đoán thực tế khác xa phép tính đơn giản. Hướng phòng thủ bền vững là **khuyến khích mật khẩu riêng, được sinh ngẫu nhiên hoặc passphrase thực sự ngẫu nhiên**, lưu chúng bằng password hashing chuyên dụng với salt và chi phí phù hợp, rồi bảo vệ toàn bộ đường đi của dữ liệu xác thực.
