# Đơn vị đo, thứ nguyên và kiểm tra tính nhất quán của đại lượng

Một chương trình có thể tính đúng các phép cộng, nhân, chia nhưng vẫn cho kết quả sai vì trộn mili giây với giây, bit với byte hoặc số lượng với tốc độ. Những lỗi này không phải lúc nào cũng bị hệ thống kiểu dữ liệu phát hiện: nhiều đại lượng khác nhau đều có thể được lưu bằng một kiểu số.

Đơn vị đo và thứ nguyên giúp kiểm tra ý nghĩa của công thức trước khi chạy chương trình. Chúng cũng hỗ trợ đọc đặc tả, mô hình hóa hệ thống và phân tích chi phí thuật toán.

Trong chương **Ngôn ngữ toán học**, bài học này xây dựng cách ghi đại lượng rõ ràng, đổi đơn vị, kiểm tra phép toán và nhận ra giới hạn của phân tích thứ nguyên.

## 1. Một đại lượng gồm giá trị số và đơn vị

Thời lượng của một thao tác có thể được viết:

\[
t=250\text{ ms}=0.25\text{ s}.
\]

Đây là cùng một thời lượng với hai cách biểu diễn. Giá trị số thay đổi từ `250` thành `0.25`, còn đại lượng không đổi.

Có thể hình dung:

\[
\text{đại lượng}=\text{giá trị số}\times\text{đơn vị}.
\]

Chỉ ghi `timeout = 250` thường chưa đủ để hiểu ý nghĩa. Cần biết đó là mili giây, giây, số vòng lặp hay một mã quy ước.

### 1.1. Đơn vị đi cùng loại đại lượng

| Đại lượng | Đơn vị ví dụ | Ý nghĩa |
|---|---|---|
| Thời lượng | giây, mili giây | Một thao tác kéo dài bao lâu |
| Lượng dữ liệu | byte, bit | Có bao nhiêu dữ liệu |
| Tốc độ truyền | byte/giây, bit/giây | Dữ liệu được truyền theo thời gian |
| Số yêu cầu | yêu cầu | Bao nhiêu yêu cầu được đếm |
| Tốc độ đến | yêu cầu/giây | Có bao nhiêu yêu cầu đến trên một đơn vị thời gian |
| Chi phí phục vụ | giây/yêu cầu | Một yêu cầu cần bao nhiêu thời gian phục vụ theo mô hình |
| Tỉ lệ lỗi | không có đơn vị, hoặc phần trăm | Phần lỗi so với tổng trường hợp được xét |

“Tốc độ truyền” và “lượng dữ liệu” không phải cùng loại đại lượng, dù đều liên quan đến dữ liệu. Tương tự, “số yêu cầu” khác “số yêu cầu mỗi giây”.

### 1.2. Số đo không chỉ có một con số

Một giá trị còn cần ngữ cảnh:

- Đo trong khoảng thời gian nào?
- Là tổng, trung bình hay một phân vị?
- Đo cho một lõi xử lý hay toàn máy?
- Dữ liệu bao gồm phần tiêu đề giao thức hay chỉ nội dung?
- Thời gian là thời gian chờ, thời gian xử lý hay tổng thời gian phản hồi?

Đơn vị đúng là điều kiện cần, nhưng chưa đủ để hiểu một phép đo.

## 2. Thứ nguyên khác với đơn vị

Thứ nguyên mô tả bản chất của đại lượng, còn đơn vị là cách chọn chuẩn để biểu diễn nó.

Ví dụ:

- Giây, mili giây và phút đều là đơn vị thời gian.
- Mét và kilômét đều là đơn vị độ dài.
- Mét/giây và kilômét/giờ đều mô tả tốc độ theo độ dài trên thời gian.

Nếu dùng ký hiệu `T` cho thứ nguyên thời gian và `L` cho độ dài:

\[
\dim(t)=T,
\qquad
\dim(v)=LT^{-1}.
\]

Trong các mô hình phần mềm của bài học, ta còn giữ các nhãn:

- `D`: lượng dữ liệu.
- `N`: số yêu cầu hoặc số đối tượng đang đếm, khi cần phân biệt ngữ nghĩa.

Đây là những nhãn phục vụ mô hình ứng dụng, không phải khẳng định rằng mọi loại số đếm đều là một thứ nguyên vật lý cơ bản. Trong toán học, số đếm thường được xem là không thứ nguyên; giữ nhãn “yêu cầu”, “phần tử”, “gói tin” vẫn hữu ích để tránh trộn các loại số lượng.

### 2.1. Cùng thứ nguyên, khác đơn vị

Hai thời lượng `500 ms` và `2 s` có cùng thứ nguyên. Có thể cộng sau khi đổi về đơn vị chung:

\[
500\text{ ms}+2\text{ s}
=0.5\text{ s}+2\text{ s}
=2.5\text{ s}.
\]

Không được cộng thẳng các giá trị số thành `502` rồi gắn tùy ý một đơn vị.

### 2.2. Cùng thứ nguyên, vẫn có thể khác ý nghĩa

Thời gian phản hồi và thời gian CPU đều được đo bằng giây, nhưng là hai đại lượng khác nhau.

- Thời gian phản hồi mô tả khoảng chờ từ một mốc bắt đầu đến một mốc kết thúc của yêu cầu.
- Thời gian CPU mô tả thời gian xử lý được tích lũy theo phạm vi đo đã chọn.

Với nhiều luồng chạy song song, thời gian CPU cộng dồn có thể lớn hơn thời gian trôi qua trên đồng hồ. Không nên thay hai đại lượng cho nhau chỉ vì chúng cùng đơn vị.

Tương tự, số người dùng và số yêu cầu đều là số đếm, nhưng “mười người dùng” không thể tự xem là “mười yêu cầu”.

## 3. Đổi đơn vị bằng hệ số bằng một

Cách đổi đơn vị an toàn là nhân với một tỉ số biểu diễn cùng đại lượng ở tử và mẫu.

Vì:

\[
1\text{ s}=1000\text{ ms},
\]

ta có:

\[
250\text{ ms}\times\frac{1\text{ s}}{1000\text{ ms}}
=0.25\text{ s}.
\]

Đơn vị `ms` triệt tiêu, còn `s`.

Muốn đổi ngược:

\[
0.25\text{ s}\times\frac{1000\text{ ms}}{1\text{ s}}
=250\text{ ms}.
\]

Thay vì nhớ “lúc nào nhân, lúc nào chia”, hãy đặt hệ số sao cho đơn vị cần bỏ xuất hiện ở mẫu.

### 3.1. Đổi cả đơn vị ghép

Ví dụ:

\[
120\frac{\text{yêu cầu}}{\text{phút}}
\times\frac{1\text{ phút}}{60\text{ s}}
=
2\frac{\text{yêu cầu}}{\text{s}}.
\]

Hoặc:

\[
3\frac{\text{MB}}{\text{s}}
\times\frac{10^6\text{ B}}{1\text{ MB}}
=
3\times10^6\frac{\text{B}}{\text{s}}.
\]

Không chỉ tử số mà cả mẫu số đều có thể cần đổi.

### 3.2. Tiền tố phải theo cả lũy thừa

Nếu một công thức có bình phương hoặc lập phương của đơn vị, hệ số đổi đơn vị cũng phải được nâng lên lũy thừa tương ứng.

Ví dụ:

\[
1\text{ ms}=10^{-3}\text{ s}
\quad\Rightarrow\quad
1\text{ ms}^2=10^{-6}\text{ s}^2.
\]

Sai số này có thể xuất hiện khi xử lý phương sai thời gian hoặc những đại lượng chứa bình phương của số đo.

## 4. Bit, byte và tiền tố thập phân, nhị phân

Trong bài học, dùng quy ước:

- `b`: bit.
- `B`: byte, với `1 B = 8 b`.
- `kB = 10³ B`.
- `MB = 10⁶ B`.
- `GB = 10⁹ B`.
- `KiB = 2¹⁰ B = 1024 B`.
- `MiB = 2²⁰ B = 1 048 576 B`.
- `GiB = 2³⁰ B`.

Chữ hoa và chữ thường có ý nghĩa. `MB/s` và `Mbit/s` không phải cùng một tốc độ.

Một số giao diện hoặc tài liệu dùng cách viết không rõ ràng như `KB`. Khi đó, cần xem quy ước của nguồn dữ liệu, không tự kết luận là `1000` hay `1024` byte.

### 4.1. Đổi bit/giây sang byte/giây

Với tốc độ:

\[
24\text{ Mbit/s}=24\times10^6\text{ b/s},
\]

ta có:

\[
24\times10^6\frac{\text{b}}{\text{s}}
\times\frac{1\text{ B}}{8\text{ b}}
=
3\times10^6\frac{\text{B}}{\text{s}}.
\]

Đây là `3 MB/s` theo quy ước thập phân, không phải `24 MB/s`.

### 4.2. Phân biệt MB với MiB

Một tệp `12 MiB` có:

\[
12\times1\,048\,576
=12\,582\,912\text{ B}.
\]

Trong khi `12 MB` có `12 000 000 B`.

Chênh lệch không phải do mất dữ liệu; đó là khác biệt của đơn vị biểu diễn. Khi so sánh kích thước và thông lượng, hãy đổi chúng về cùng hệ đơn vị trước.

## 5. Các phép toán phải giữ nhất quán thứ nguyên

### 5.1. Cộng, trừ và so sánh cần đại lượng tương thích

Các biểu thức sau hợp lệ về loại đại lượng:

\[
2\text{ s}+500\text{ ms},
\qquad
10\text{ MB}-3\text{ MB}.
\]

Các biểu thức sau không có ý nghĩa trực tiếp trong mô hình thông thường:

\[
2\text{ s}+5\text{ MB},
\]

hoặc “`3 MB` lớn hơn `4 MB/s`”.

Một bên là lượng dữ liệu, bên kia là tốc độ. Muốn so sánh, phải bổ sung quan hệ thích hợp, chẳng hạn lượng dữ liệu truyền được trong một khoảng thời gian.

### 5.2. Nhân và chia tạo ra đơn vị mới

Nếu `r` là tốc độ truyền và `t` là thời lượng:

\[
D=rt.
\]

Đơn vị:

\[
\frac{\text{B}}{\text{s}}\cdot\text{s}=\text{B}.
\]

Ngược lại:

\[
t=\frac Dr,
\qquad
\frac{\text{B}}{\text{B/s}}=\text{s}.
\]

Nếu viết nhầm:

\[
t=Dr,
\]

vế phải có đơn vị `B²/s`, không phải thời gian. Kiểm tra đơn vị phát hiện lỗi ngay cả khi chưa thay số.

### 5.3. Hai vế của đẳng thức phải cùng thứ nguyên

Giả sử một mô hình thời gian có dạng:

\[
T(n)=\alpha n+\beta.
\]

Nếu `n` là số tự nhiên được xem là không thứ nguyên, còn `T(n)` là thời gian, thì `α` và `β` đều phải mang đơn vị thời gian.

Nếu giữ nhãn ứng dụng “phần tử” cho `n`, có thể ghi:

- `α`: thời gian/phần tử.
- `n`: số phần tử.
- `β`: thời gian cố định.

Ví dụ:

\[
T=
2\frac{\mu\text{s}}{\text{phần tử}}
\cdot5000\text{ phần tử}
+2\text{ ms}
=10\text{ ms}+2\text{ ms}
=12\text{ ms}.
\]

Hai cách ghi phải được dùng nhất quán. Không nên giữ nhãn ở một phép tính rồi bỏ tùy ý ở phép tính khác.

## 6. Đại lượng không thứ nguyên vẫn cần ngữ cảnh

Một tỉ số giữa hai đại lượng cùng loại có thể không còn đơn vị.

Ví dụ, trong `1000` yêu cầu có `20` yêu cầu lỗi:

\[
p=\frac{20\text{ yêu cầu lỗi}}{1000\text{ yêu cầu}}
=0.02=2\%.
\]

Tỉ lệ `0.02` và `2%` là cùng một giá trị. Số `2` và `2%` không bằng nhau.

### 6.1. Phần trăm khác điểm phần trăm

Nếu tỉ lệ lỗi tăng từ `2%` lên `3%`:

- Tăng `1` điểm phần trăm.
- Tăng tương đối `(3−2)/2 = 50%`.

Hai cách mô tả trả lời hai câu hỏi khác nhau. Cần nói rõ mẫu số của phép thay đổi tương đối.

### 6.2. Hàm mũ và logarit cần đối số phù hợp

Trong mô hình số thực, đối số của logarit thường phải là một số dương không thứ nguyên.

Thay vì viết mơ hồ:

\[
\log(t)
\]

với `t` là một thời lượng có đơn vị, có thể chuẩn hóa bằng một mốc thời gian `t_0>0`:

\[
\log\left(\frac{t}{t_0}\right).
\]

Tỉ số `t/t₀` không thứ nguyên và phải dương.

Tương tự, trong:

\[
e^{-\lambda t},
\]

đại lượng `λ` phải có đơn vị nghịch đảo thời gian để `λt` không thứ nguyên. Nếu `t` tính bằng giây, `λ` cần được biểu diễn tương ứng theo `1/s`.

Đây là một cách kiểm tra nhanh công thức trước khi quan tâm đến giá trị cụ thể.

## 7. Mốc thời gian và thời lượng có cùng đơn vị nhưng khác vai trò

Một dấu thời gian có thể được ghi bằng mili giây kể từ một mốc quy ước. Một thời lượng cũng có thể tính bằng mili giây.

Tuy nhiên:

- Dấu thời gian biểu diễn một vị trí trên trục thời gian.
- Thời lượng biểu diễn khoảng cách giữa hai vị trí hoặc độ dài của một khoảng.

Các phép toán có ý nghĩa thường là:

\[
\text{mốc kết thúc}
=
\text{mốc bắt đầu}
+
\text{thời lượng},
\]

và:

\[
\text{thời lượng}
=
\text{mốc kết thúc}
-
\text{mốc bắt đầu}.
\]

Cộng hai dấu thời gian không tự tạo ra một thời lượng hay một mốc có ý nghĩa theo cách diễn giải trên.

### 7.1. Cần cùng cơ sở đo

Trừ hai giá trị thời gian chỉ có ý nghĩa như mong muốn khi chúng có cùng cơ sở phù hợp. Ví dụ, hai dấu thời gian từ các đồng hồ chưa đồng bộ không tự cho độ trễ chính xác giữa hai máy.

Tương tự, đổi cả hai về giây không giải quyết được sai khác về mốc hoặc sự điều chỉnh đồng hồ. Đơn vị là một phần của đặc tả; nguồn và ý nghĩa của số đo cũng là một phần.

### 7.2. Ví dụ lỗi timeout

Giả sử một API nhận thời lượng tính bằng giây, còn cấu hình lưu `timeoutMs=250`.

Nếu truyền trực tiếp số `250`, hệ thống có thể chờ `250` giây thay vì `0.25` giây.

Phép chuyển đúng về ý nghĩa là:

```text
timeoutSeconds = timeoutMs / 1000.0
```

Kiểu phép chia cũng cần phù hợp. Nếu phép chia chỉ giữ phần nguyên, giá trị `250/1000` có thể bị cắt thành `0`, làm mất thời lượng cần biểu diễn.

## 8. Ví dụ đầy đủ: ước lượng thời gian truyền tệp

Giả sử:

- Tệp có kích thước `12 MiB`.
- Tốc độ dùng để truyền dữ liệu của tệp là hằng số `24 Mbit/s`.
- Bỏ qua thời gian thiết lập, tranh chấp, truyền lại và phần dữ liệu phụ ngoài tệp.

Đây là một mô hình lý tưởng dùng để tính thời gian truyền phần dữ liệu đã nêu.

### Bước 1 — Chọn đơn vị chung

Kích thước:

\[
D=12\times1\,048\,576
=12\,582\,912\text{ B}.
\]

Tốc độ:

\[
r=24\times10^6\text{ b/s}
=3\times10^6\text{ B/s}.
\]

### Bước 2 — Lập công thức và kiểm tra đơn vị

\[
t=\frac Dr.
\]

Đơn vị:

\[
\frac{\text{B}}{\text{B/s}}=\text{s}.
\]

### Bước 3 — Thay số

\[
t=
\frac{12\,582\,912}{3\,000\,000}\text{ s}
=
4.194304\text{ s}.
\]

Có thể báo khoảng `4.19` giây theo độ chính xác cần dùng.

### Bước 4 — Kiểm tra mức độ hợp lý

Tốc độ là khoảng `3 MB/s`, kích thước là khoảng `12.58 MB`, nên thời gian khoảng hơn `4` giây là hợp lý.

Nếu nhận được `0.52` giây, cần kiểm tra có quên hệ số `8` giữa bit và byte không. Nếu nhận được một giá trị đơn vị `B²/s`, công thức đã sai trước cả bước tính số.

### Bước 5 — Diễn giải trong phạm vi mô hình

Kết quả không phải cam kết thời gian tải thực tế. Nó dựa trên tốc độ hằng dành cho dữ liệu của tệp và các yếu tố đã bỏ qua.

Tính nhất quán đơn vị xác nhận công thức không trộn sai loại đại lượng. Nó không xác nhận các giả định về mạng có đúng ở một tình huống cụ thể hay không.

## 9. Ví dụ hệ thống: số yêu cầu, tốc độ và công suất

Giả sử một máy xử lý tuần tự cần:

\[
d=0.004\frac{\text{s}}{\text{yêu cầu}}
\]

cho mỗi yêu cầu. Bỏ qua thời gian phụ và giả sử máy luôn có việc, năng lực phục vụ lý tưởng là:

\[
\mu=\frac1d
=
250\frac{\text{yêu cầu}}{\text{s}}.
\]

Nếu tốc độ đến trung bình được mô hình hóa là:

\[
\lambda=180\frac{\text{yêu cầu}}{\text{s}},
\]

thì:

\[
\lambda d
=
180\frac{\text{yêu cầu}}{\text{s}}
\cdot
0.004\frac{\text{s}}{\text{yêu cầu}}
=
0.72.
\]

Tỉ số này không thứ nguyên. Trong mô hình công suất đơn giản, nó diễn đạt lượng thời gian phục vụ cần trên mỗi đơn vị thời gian, tương ứng `72%` công suất của một máy theo các giả định đang dùng.

### 9.1. Không lấy tốc độ trừ số lượng

Biểu thức:

\[
180\text{ yêu cầu/s}-20\text{ yêu cầu}
\]

không mô tả trực tiếp một đại lượng hợp lệ. Một bên là tốc độ, một bên là số lượng.

Nếu `20` là số yêu cầu cần phục vụ ở tốc độ `180` yêu cầu/s, phép chia:

\[
\frac{20\text{ yêu cầu}}{180\text{ yêu cầu/s}}
\]

mới cho một thời lượng theo mô hình tốc độ hằng.

### 9.2. Đúng đơn vị chưa đủ bảo đảm chất lượng dịch vụ

Tỉ số `0.72` không tự chứng minh mọi yêu cầu được trả lời trong một hạn chót. Thời gian chờ còn phụ thuộc thời điểm đến, mức biến thiên của thời gian phục vụ, lịch xử lý và các yếu tố hệ thống.

Hai luồng yêu cầu có cùng tốc độ trung bình nhưng khác độ dồn cục có thể tạo ra hàng đợi khác nhau. Cần thêm mô hình phù hợp nếu câu hỏi là độ trễ hoặc bảo đảm cho từng yêu cầu.

## 10. Đơn vị trong phép tổng, trung bình và tích phân

### 10.1. Tổng cần các số hạng cùng loại

Nếu `t_i` là thời lượng của thao tác thứ `i`, thì:

\[
T=\sum_{i=1}^{n}t_i
\]

có đơn vị thời gian, với điều kiện các thao tác được cộng theo ý nghĩa phù hợp, chẳng hạn các giai đoạn diễn ra tuần tự không chồng nhau.

Nếu các thao tác chạy song song, tổng thời lượng của từng thao tác không tự bằng thời gian trôi qua từ lúc bắt đầu đến lúc tất cả kết thúc.

### 10.2. Trung bình giữ đơn vị của đại lượng

Với `n>0` số đo thời gian:

\[
\bar t=\frac1n\sum_{i=1}^{n}t_i
\]

vẫn có đơn vị thời gian.

Khi gộp hai nhóm có số mẫu khác nhau, không nên lấy trung bình đơn giản của hai giá trị trung bình trừ khi số mẫu bằng nhau hoặc có lý do khác phù hợp.

Nếu nhóm thứ nhất có `n₁` mẫu với trung bình `m₁`, nhóm thứ hai có `n₂` mẫu với trung bình `m₂`, trung bình chung là:

\[
\frac{n_1m_1+n_2m_2}{n_1+n_2}.
\]

Công thức trung bình không trọng số cũng đúng đơn vị nhưng có thể sai ý nghĩa thống kê. Đây là ví dụ cho thấy kiểm tra đơn vị không phát hiện mọi sai sót.

### 10.3. Phương sai và độ lệch chuẩn khác đơn vị

Nếu các số đo là thời gian:

- Độ lệch `t_i−t̄` có đơn vị thời gian.
- Bình phương độ lệch có đơn vị thời gian bình phương.
- Phương sai có đơn vị như `ms²`.
- Độ lệch chuẩn có đơn vị như `ms`.

Không nên đọc một phương sai `9 ms²` thành “độ lệch chuẩn `9 ms`”. Độ lệch chuẩn tương ứng là `3 ms`.

### 10.4. Tích phân tốc độ tạo lượng tích lũy

Nếu `r(t)` có đơn vị byte/giây và thời gian tính bằng giây:

\[
D=\int_0^T r(t)\,dt
\]

có đơn vị byte.

Khi xấp xỉ bằng tổng:

\[
D\approx\sum_{k=0}^{m-1}r(t_k)\Delta t,
\]

mỗi số hạng phải có đơn vị:

\[
\frac{\text{B}}{\text{s}}\cdot\text{s}=\text{B}.
\]

Bỏ quên `Δt` sẽ khiến tổng mang đơn vị tốc độ thay vì lượng dữ liệu. Thay đổi tần suất lấy mẫu khi đó còn có thể làm kết quả thay đổi vô lý.

## 11. Quy trình kiểm tra tính nhất quán

Với một công thức hoặc đoạn tính toán, thực hiện:

1. **Ghi tên và ý nghĩa từng biến.** Tránh những tên như `size` hoặc `time` mà thiếu ngữ cảnh.
2. **Ghi đơn vị đầu vào và đầu ra.** Cả tử số lẫn mẫu số của tốc độ đều cần rõ.
3. **Chọn hệ đơn vị chung.** Đổi dữ liệu về đơn vị đã chọn ở ranh giới nhập.
4. **Kiểm tra phép cộng, trừ, so sánh.** Các đại lượng có tương thích không?
5. **Rút gọn đơn vị trong phép nhân, chia.** Đầu ra có đúng thứ nguyên cần tìm không?
6. **Kiểm tra đại lượng không thứ nguyên.** Tỉ lệ dùng dạng thập phân hay phần trăm? Mẫu số là gì?
7. **Thử trường hợp đơn giản và biên.** Dữ liệu gấp đôi có làm thời gian gấp đôi trong mô hình tốc độ hằng không? Tốc độ bằng không có làm phép chia không xác định không?
8. **Kiểm tra giả định và phép đo.** Cùng đơn vị nhưng có khác phạm vi, mốc đo hoặc cách tổng hợp không?

Trong mã, có thể ghi đơn vị trong tên như `timeoutMs`, `bytesTransferred`, `requestsPerSecond`, hoặc dùng những kiểu dữ liệu đại diện cho thời lượng và đại lượng. Điều quan trọng là duy trì quy ước nhất quán qua các hàm và ranh giới dữ liệu.

## 12. Những lỗi phổ biến

| Lỗi | Biểu hiện | Hướng sửa |
|---|---|---|
| Trộn giây và mili giây | Timeout lệch hệ số `1000` | Ghi đơn vị và đổi rõ tại ranh giới |
| Trộn bit với byte | Ước lượng truyền dữ liệu lệch hệ số `8` | Thống nhất `b` và `B` trước khi tính |
| Trộn tiền tố thập phân và nhị phân | Kích thước khác nhau dù dữ liệu giống nhau | Phân biệt `MB` và `MiB` |
| Trộn số lượng với tốc độ | Công thức cộng “yêu cầu” với “yêu cầu/s” | Xác định lại đại lượng hoặc khoảng thời gian |
| Nhầm phần trăm với giá trị thập phân | Dùng `5` thay cho `0.05` | Chuẩn hóa cách biểu diễn tỉ lệ |
| Cộng thời lượng song song như tuần tự | Ước lượng sai thời gian hoàn tất | Mô hình hóa lịch chạy và phần chồng nhau |
| Đổi đơn vị nhưng giữ sai mốc thời gian | Kết quả trừ thời gian vô lý | Kiểm tra cả cơ sở và nguồn đồng hồ |
| Công thức đúng đơn vị nhưng sai hệ số | Sai kết quả dù không có lỗi thứ nguyên | Kiểm tra suy luận, giả định và ví dụ chuẩn |
| Bỏ qua chia cho không | Tốc độ hoặc trung bình không xác định | Nêu miền hợp lệ của mẫu số |
| Trung bình các trung bình không có trọng số | Sai kết quả khi nhóm khác số mẫu | Dùng số lượng mẫu làm trọng số |

## 13. Bài tập tự kiểm tra

### Bài 1 — Đổi thời gian

Đổi `750 ms` sang giây và `1.5 s` sang mili giây.

**Gợi ý trả lời:** `0.75 s` và `1500 ms`.

### Bài 2 — Kiểm tra thứ nguyên

Với kích thước `D` tính bằng byte và tốc độ `r` tính bằng byte/giây, biểu thức nào có đơn vị thời gian: `D/r` hay `D·r`?

**Gợi ý trả lời:** `D/r`. Biểu thức tích có đơn vị `B²/s`.

### Bài 3 — Bit và byte

Một đường truyền lý tưởng có tốc độ `80 Mbit/s`. Theo quy ước trong bài, tốc độ tương ứng là bao nhiêu `MB/s`?

**Gợi ý trả lời:** `10 MB/s`, vì một byte có tám bit.

### Bài 4 — Hai loại megabyte

`1 MiB` có bằng `1 MB` không?

**Gợi ý trả lời:** không. `1 MiB = 1 048 576 B`; `1 MB = 1 000 000 B`.

### Bài 5 — Phần trăm

Tỉ lệ lỗi từ `4%` giảm xuống `3%`. Nó giảm bao nhiêu điểm phần trăm và giảm tương đối bao nhiêu phần trăm?

**Gợi ý trả lời:** giảm `1` điểm phần trăm; giảm tương đối `(4−3)/4=25%`.

### Bài 6 — Đại lượng ghép

Máy xử lý cần `5 ms/yêu cầu`. Năng lực phục vụ tuần tự lý tưởng, không có thời gian phụ và luôn có việc, là bao nhiêu yêu cầu/giây?

**Gợi ý trả lời:** `5 ms = 0.005 s`, nên `1/0.005 = 200` yêu cầu/giây.

### Bài 7 — Trung bình đúng đơn vị nhưng sai trọng số

Một nhóm có `10` phép đo với trung bình `100 ms`, nhóm khác có `90` phép đo với trung bình `20 ms`. Trung bình chung có phải `60 ms` không?

**Gợi ý trả lời:** không. Trung bình chung là `(10·100+90·20)/100=28 ms`. Giá trị `60 ms` chỉ là trung bình không trọng số của hai trung bình nhóm.

### Bài 8 — Đơn vị trong tổng tốc độ

Mỗi giây lấy một mẫu tốc độ `r_k` tính bằng byte/giây. Khi đổi sang lấy mẫu mỗi nửa giây, vì sao không thể chỉ cộng các `r_k` để ước lượng số byte truyền?

**Gợi ý trả lời:** cần nhân mỗi mẫu với độ dài khoảng mà nó đại diện. Tổng `r_k Δt` có đơn vị byte; tổng `r_k` đơn thuần vẫn có đơn vị byte/giây và phụ thuộc số mẫu theo cách không đúng với lượng tích lũy.

## 14. Nối kiểm tra đơn vị với lập luận toán học

Đơn vị đo giữ ý nghĩa của số trong các phép tính. Thứ nguyên giúp loại những công thức không thể phù hợp ngay từ cấu trúc. Ngữ cảnh đo lường xác định liệu hai đại lượng cùng đơn vị có thật sự được cộng, so sánh hoặc thay thế cho nhau không.

Khi xây dựng mô hình, hãy xem đơn vị như một phần của định nghĩa biến. Khi phân tích thuật toán và hệ thống, hãy tách số thao tác, thời gian, lượng dữ liệu và tốc độ. Sau khi công thức vượt qua kiểm tra đơn vị, tiếp tục kiểm tra giả định, hệ số, miền xác định và tính đúng đắn của suy luận.
