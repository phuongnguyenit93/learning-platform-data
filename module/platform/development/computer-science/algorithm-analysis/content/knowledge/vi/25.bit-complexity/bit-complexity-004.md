# Độ phức tạp bit

## Truy hồi chi phí phép nhân khi chia các toán hạng

Khi nhân hai số nguyên lớn, chi phí không thể luôn được xem là một phép toán hằng số. Nếu mỗi toán hạng có n bit, phép cộng thường cần thời gian tuyến tính theo n, còn phép nhân phụ thuộc vào thuật toán được dùng. Một cách thiết kế phép nhân là chia mỗi toán hạng thành các khối nhỏ hơn, thực hiện một số phép nhân đệ quy trên những khối đó rồi ghép kết quả.

Cách chia này tạo ra một hệ thức truy hồi. Nếu mỗi lời gọi kích thước n tạo ra a lời gọi con kích thước xấp xỉ n/b và phần chia, cộng, trừ, dịch cùng ghép kết quả tốn \(\Theta(n^d)\), ta có dạng:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

Với phép nhân số nguyên biểu diễn nhị phân, phần xử lý ngoài các lời gọi nhân thường tuyến tính, tức \(d=1\). Chia đôi theo cách nhân trực tiếp tạo bốn phép nhân con:

\[
T(n)=4T(n/2)+\Theta(n)
\]

Truy hồi này cho thời gian \(\Theta(n^2)\). Karatsuba dùng một đồng nhất thức đại số để chỉ cần ba phép nhân con:

\[
T(n)=3T(n/2)+\Theta(n)
\]

Do đó thời gian giảm còn \(\Theta(n^{\log_2 3})\), xấp xỉ \(\Theta(n^{1.585})\).

Bài học thuộc chương **Độ phức tạp bit** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Phân tích theo bit đặc biệt quan trọng với số nguyên lớn: số phép toán số học và chi phí thực hiện từng phép toán là hai đại lượng khác nhau.

Sau bài học, người học có thể:

- Xác định kích thước n là số bit của toán hạng.
- Phân biệt chi phí cộng, trừ, dịch và nhân số nguyên lớn.
- Thiết lập truy hồi khi chia mỗi toán hạng thành các phần.
- Giải thích vì sao nhân chia đôi trực tiếp tạo bốn phép nhân con.
- Suy ra truy hồi của Karatsuba từ đồng nhất thức đại số.
- Giải truy hồi bằng cây đệ quy và định lý Master.
- Hiểu ảnh hưởng của số lời gọi con, kích thước mỗi lời gọi và chi phí ghép.
- Xử lý độ dài lẻ, toán hạng không bằng độ dài và các trường hợp cơ sở.
- So sánh độ phức tạp bit với mô hình RAM có phép toán số học hằng số.
- Đọc và đánh giá cận thời gian của thuật toán nhân số nguyên lớn.

## 1. Vì sao phải phân tích phép nhân theo số bit?

Trong mô hình RAM đơn giản, ta thường xem cộng, nhân, so sánh hai số máy là các phép toán có chi phí O(1). Giả định này phù hợp khi mọi giá trị nằm trong một từ máy có độ dài cố định.

Nhưng số nguyên tùy ý có thể dài hàng nghìn, hàng triệu bit. Một phép nhân hai số như vậy phải đọc và xử lý nhiều bit, tạo ra kết quả dài hơn đầu vào. Vì thế, coi phép nhân là O(1) sẽ che khuất chi phí thực tế và có thể làm sai phân tích của thuật toán lớn hơn.

**Độ phức tạp bit** đo thời gian theo số bit cần xử lý, thường ký hiệu n cho độ dài bit của mỗi toán hạng.

### 1.1. Độ dài bit khác giá trị số học

Một số nguyên không âm x có độ dài bit:

\[
\ell(x)=
\begin{cases}
1,&x=0\\
\lfloor\log_2x\rfloor+1,&x>0
\end{cases}
\]

Nếu x có n bit thì:

\[
2^{n-1}\le x<2^n
\]

Độ dài biểu diễn là n, dù giá trị của x có thể rất lớn. Phân tích thuật toán phải dựa trên n, không dựa trực tiếp trên giá trị x.

Ví dụ, số \(2^{1000}\) có giá trị rất lớn nhưng chỉ cần 1001 bit trong biểu diễn nhị phân. Một số có hàng nghìn chữ số thập phân cũng có độ dài bit tỷ lệ với số chữ số.

### 1.2. Độ dài kết quả phép nhân

Nếu x và y đều có không quá n bit, ta có:

\[
0\le xy<2^{2n}
\]

Vì vậy, tích có không quá 2n bit. Việc tạo và lưu kết quả cũng cần xử lý số bit theo n.

### 1.3. Các phép toán cơ bản trên số n bit

Với biểu diễn nhị phân thông thường:

| Phép toán | Chi phí bit điển hình |
|---|---:|
| Đọc hoặc duyệt n bit | \(\Theta(n)\) |
| So sánh hai số n bit | \(O(n)\), trường hợp xấu nhất |
| Cộng hai số n bit | \(\Theta(n)\) |
| Trừ hai số n bit | \(\Theta(n)\) |
| Dịch trái một số lượng bit đã biết | Có thể O(1) nếu chỉ đổi độ lệch biểu diễn; O(n) nếu phải tạo bản sao |
| Nhân theo thuật toán phổ thông | \(\Theta(n^2)\) |

Chi phí chính xác phụ thuộc cách biểu diễn và thao tác được tính. Khi phân tích một thuật toán nhân, ta thường dùng cấu trúc mảng bit hoặc từ máy và tính phần chia, cộng, trừ, ghép theo O(n).

## 2. Nhân số nguyên bằng phép nhân phổ thông

Cho hai số nguyên không âm x và y, mỗi số có n bit. Phép nhân phổ thông tạo các tích riêng phần rồi cộng chúng lại.

Nếu:

\[
y=\sum_{i=0}^{n-1}y_i2^i
\]

với \(y_i\in\{0,1\}\), thì:

\[
xy=\sum_{i=0}^{n-1}y_i(x2^i)
\]

Mỗi bit \(y_i\) quyết định có cộng một bản dịch của x vào tổng hay không. Có n vị trí bit; mỗi lần cộng có thể xử lý O(n) bit. Vì vậy:

\[
T_{\text{school}}(n)=O(n^2)
\]

Một lập luận đếm các cặp vị trí bit cho cận \(\Theta(n^2)\) trong mô hình phép toán bit cơ bản.

### 2.1. Ma trận các tích bit

Có thể xem phép nhân như tạo tối đa \(n^2\) tích giữa một bit của x và một bit của y. Các tích này được cộng theo cột, có xử lý carry.

Số thao tác bit tăng theo số cặp vị trí:

\[
1+2+\cdots+n=\frac{n(n+1)}2=\Theta(n^2)
\]

Do đó thuật toán phổ thông có độ phức tạp bậc hai theo độ dài bit.

### 2.2. Đây là mốc so sánh

Các thuật toán chia để trị cải thiện phép nhân bằng cách giảm số phép nhân con. Chúng vẫn cần thực hiện phép cộng, trừ và ghép các khối. Mục tiêu là giảm tổng chi phí đệ quy nhiều hơn phần chi phí phụ trợ tăng thêm.

## 3. Chia toán hạng thành hai nửa

Đặt \(m=\lceil n/2\rceil\). Ta tách mỗi số thành phần cao và phần thấp:

\[
x=x_1 2^m+x_0
\]

\[
y=y_1 2^m+y_0
\]

Trong đó \(x_0,y_0\) chứa tối đa m bit thấp; \(x_1,y_1\) là các phần còn lại. Nếu n chẵn, mỗi phần có xấp xỉ n/2 bit.

Nhân hai biểu thức:

\[
\begin{aligned}
xy
&=(x_1 2^m+x_0)(y_1 2^m+y_0)\\
&=x_1y_1 2^{2m}
 +(x_1y_0+x_0y_1)2^m
 +x_0y_0
\end{aligned}
\]

Để tính tích, ta cần bốn tích của các phần nhỏ:

\[
x_1y_1,\quad x_1y_0,\quad x_0y_1,\quad x_0y_0
\]

Mỗi tích có toán hạng dài khoảng n/2 bit.

### 3.1. Phần việc ngoài các phép nhân con

Sau khi có bốn tích, thuật toán cần:

- Cộng hai tích chéo \(x_1y_0\) và \(x_0y_1\).
- Dịch các tích sang trái theo m hoặc 2m bit.
- Cộng ba thành phần để tạo kết quả.

Mỗi số trung gian có O(n) bit. Một số hằng phép cộng hoặc trừ trên các số O(n) bit tốn O(n) thời gian. Nếu thao tác dịch phải tạo dữ liệu mới, chi phí cũng O(n). Tổng phần việc ngoài đệ quy là O(n).

### 3.2. Truy hồi của phép nhân chia đôi trực tiếp

Có bốn lời gọi nhân kích thước khoảng n/2 và phần ghép tuyến tính:

\[
\boxed{T(n)=4T(n/2)+O(n)}
\]

Với n là lũy thừa của 2 và trường hợp cơ sở T(1)=\(\Theta(1)\), ta có thể viết:

\[
T(n)=4T(n/2)+cn
\]

với c là hằng số dương.

Đây là truy hồi mô tả một thuật toán đệ quy cụ thể. Nó không phải truy hồi của phép nhân phổ thông viết theo vòng lặp, dù kết quả tiệm cận giống nhau.

## 4. Giải truy hồi bằng cây đệ quy

Cây đệ quy biểu diễn các lời gọi con ở từng mức.

Với:

\[
T(n)=aT(n/b)+f(n)
\]

mỗi nút sinh a nút con, kích thước mỗi nút con xấp xỉ n/b. Ở mức i:

- Có \(a^i\) lời gọi.
- Mỗi lời gọi xử lý dữ liệu kích thước \(n/b^i\).
- Phần chi phí ngoài lời gọi con tại mỗi nút là \(f(n/b^i)\).

Nếu \(f(n)=\Theta(n^d)\), tổng chi phí ở mức i là:

\[
a^i\Theta\left((n/b^i)^d\right)
=\Theta\left(n^d(a/b^d)^i\right)
\]

Chi phí toàn cây phụ thuộc tỷ lệ \(a/b^d\).

### 4.1. Số mức đệ quy

Ta tiếp tục chia kích thước cho b cho đến khi đạt kích thước cơ sở n0:

\[
\frac{n}{b^h}\approx n_0
\]

Suy ra:

\[
h=\Theta(\log_b n)
\]

Với b cố định, chiều cao cây là \(\Theta(\log n)\).

### 4.2. Số lá

Mỗi nút sinh a nút con, nên số lá ở mức cuối xấp xỉ:

\[
a^h
=a^{\log_b n}
=n^{\log_b a}
\]

Nếu mỗi lá có chi phí hằng số, tổng chi phí lá là:

\[
\Theta(n^{\log_b a})
\]

Đây là nguồn gốc của số mũ \(\log_b a\) trong định lý Master.

### 4.3. Áp dụng cho bốn phép nhân con

Với phép nhân chia đôi trực tiếp:

\[
T(n)=4T(n/2)+\Theta(n)
\]

Ta có a=4, b=2 và d=1. Tỷ lệ:

\[
\frac{a}{b^d}=\frac42=2>1
\]

Chi phí ở các mức tăng dần về phía lá; tổng bị chi phối bởi số lá:

\[
n^{\log_2 4}=n^2
\]

Do đó:

\[
\boxed{T(n)=\Theta(n^2)}
\]

Chia toán hạng làm bài toán con nhỏ hơn, nhưng bốn lời gọi con khiến tổng công việc vẫn có bậc hai.

## 5. Định lý Master cho truy hồi chia để trị

Với truy hồi chuẩn:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

trong đó a≥1, b>1 và d≥0 là các hằng số, ta so sánh số mũ \(\log_b a\) với d.

| Điều kiện | Nghiệm tiệm cận |
|---|---|
| \(a<b^d\) | \(\Theta(n^d)\) |
| \(a=b^d\) | \(\Theta(n^d\log n)\) |
| \(a>b^d\) | \(\Theta(n^{\log_b a})\) |

Bảng này áp dụng cho dạng truy hồi chuẩn với các giả thiết đều đặn tương ứng. Khi phần phụ trợ là O(n) và a,b cố định như trong các ví dụ nhân ở đây, có thể dùng trực tiếp các trường hợp trên.

### 5.1. Ý nghĩa của ba trường hợp

- Nếu \(a<b^d\), chi phí ghép ở mỗi mức chi phối tổng thời gian.
- Nếu \(a=b^d\), mỗi mức có chi phí cùng bậc, và có \(\Theta(\log n)\) mức.
- Nếu \(a>b^d\), số lượng lời gọi con tăng nhanh hơn mức giảm kích thước; chi phí lá chi phối.

### 5.2. Vì sao số lời gọi con quan trọng?

Giảm kích thước mỗi bài toán con không đủ để bảo đảm thuật toán nhanh hơn. Cần xem đồng thời:

1. Có bao nhiêu lời gọi con a?
2. Mỗi lời gọi giảm kích thước theo hệ số b nào?
3. Phần việc ngoài lời gọi con có bậc n^d nào?

Đó là ba thành phần quyết định nghiệm của truy hồi.

## 6. Giảm số phép nhân con: ý tưởng Karatsuba

Phép nhân chia đôi trực tiếp dùng bốn phép nhân con. Karatsuba nhận thấy hai tích chéo có thể được khôi phục từ một tích bổ sung.

Vẫn viết:

\[
x=x_1 2^m+x_0,\qquad
y=y_1 2^m+y_0
\]

Định nghĩa ba tích:

\[
z_2=x_1y_1
\]

\[
z_0=x_0y_0
\]

\[
z_1=(x_1+x_0)(y_1+y_0)
\]

Khai triển tích thứ ba:

\[
z_1=x_1y_1+x_1y_0+x_0y_1+x_0y_0
\]

Suy ra tổng hai tích chéo:

\[
x_1y_0+x_0y_1=z_1-z_2-z_0
\]

Thay vào công thức tích:

\[
\boxed{
xy=z_2 2^{2m}+(z_1-z_2-z_0)2^m+z_0
}
\]

Chỉ cần ba phép nhân đệ quy: z2, z0 và z1.

### 6.1. Vì sao đồng nhất thức này đúng?

Ta có:

\[
\begin{aligned}
z_1-z_2-z_0
&=(x_1+x_0)(y_1+y_0)-x_1y_1-x_0y_0\\
&=x_1y_0+x_0y_1
\end{aligned}
\]

Đây chính xác là tổng hai tích chéo trong khai triển xy. Vì vậy biểu thức ghép khôi phục đúng tích ban đầu.

### 6.2. Thuật toán giả mã

    Karatsuba(x, y):
        nếu độ dài bit của toán hạng nhỏ hơn ngưỡng:
            trả về phép nhân phổ thông

        m = ceil(max(bit_length(x), bit_length(y)) / 2)
        x1, x0 = tách x tại vị trí m bit
        y1, y0 = tách y tại vị trí m bit

        z2 = Karatsuba(x1, y1)
        z0 = Karatsuba(x0, y0)
        z1 = Karatsuba(x1 + x0, y1 + y0)

        cross = z1 - z2 - z0
        trả về (z2 dịch trái 2m bit)
                 + (cross dịch trái m bit)
                 + z0

Các phép cộng, trừ và ghép nằm ngoài ba lời gọi đệ quy. Mỗi phép xử lý số có O(n) bit, nên phần phụ trợ tốn O(n).

### 6.3. Độ dài các toán hạng trong lời gọi thứ ba

Nếu x1 và x0 có m bit, tổng \(x_1+x_0\) có thể cần m+1 bit. Tương tự với \(y_1+y_0\).

Nếu đệm các phần cao thành m bit để ba phép nhân con dùng kích thước thống nhất, một cận truy hồi sát hơn là:

\[
T(n)=2T(\lceil n/2\rceil)+T(\lceil n/2\rceil+1)+O(n)
\]

Sai khác một số bit không làm thay đổi số mũ tiệm cận. Ta thường viết dạng chuẩn:

\[
\boxed{T(n)=3T(n/2)+O(n)}
\]

và có thể chứng minh kết quả bằng cách chặn các kích thước con trong khoảng n/2+O(1).

## 7. Giải truy hồi Karatsuba

Với:

\[
T(n)=3T(n/2)+\Theta(n)
\]

ta có:

- a=3.
- b=2.
- d=1.
- \(\log_2 3\approx1.585\).

Vì:

\[
3>2^1
\]

ta thuộc trường hợp thứ ba của định lý Master:

\[
\boxed{T(n)=\Theta(n^{\log_2 3})}
\]

Và:

\[
n^{\log_2 3}\approx n^{1.585}
\]

Đây là bậc tăng chậm hơn n² của phép nhân chia đôi trực tiếp.

### 7.1. Cây đệ quy Karatsuba

Ở mức i:

- Có \(3^i\) lời gọi.
- Mỗi lời gọi có kích thước xấp xỉ \(n/2^i\).
- Phần phụ trợ của mỗi lời gọi tốn O(n/2^i).

Tổng phần phụ trợ mức i:

\[
O\left(3^i\frac{n}{2^i}\right)
=O\left(n(3/2)^i\right)
\]

Chi phí này tăng theo i. Độ sâu là \(\Theta(\log_2 n)\), và số lá là:

\[
3^{\log_2 n}=n^{\log_2 3}
\]

Tổng thời gian bị chi phối bởi số lá, cho kết quả \(\Theta(n^{\log_2 3})\).

### 7.2. So sánh trực tiếp hai truy hồi

| Thuật toán | Số phép nhân con | Kích thước mỗi con | Phần phụ trợ | Thời gian |
|---|---:|---:|---:|---:|
| Chia đôi trực tiếp | 4 | khoảng n/2 | O(n) | \(\Theta(n^2)\) |
| Karatsuba | 3 | khoảng n/2 | O(n) | \(\Theta(n^{\log_2 3})\) |

Việc giảm từ bốn xuống ba lời gọi con làm thay đổi số mũ của thời gian, dù cả hai đều chia đôi toán hạng.

## 8. Tổng quát hóa truy hồi phép nhân

Xét một thuật toán chia toán hạng thành b khối có kích thước khoảng n/b. Nếu thuật toán cần a phép nhân con và phần cộng, trừ, dịch, nội suy hoặc ghép tốn \(\Theta(n^d)\), truy hồi có dạng:

\[
\boxed{T(n)=aT(n/b)+\Theta(n^d)}
\]

Với phép cộng và ghép các khối số nguyên, d thường là 1. Các thuật toán khác có thể có chi phí phụ trợ cao hơn, vì vậy phải xác định d từ cách kết hợp cụ thể.

### 8.1. Không chỉ đếm phép nhân

Một thuật toán có ít phép nhân con hơn chưa chắc nhanh hơn nếu phần ghép quá tốn kém. Ví dụ, nếu phần phụ trợ tăng thành \(\Theta(n^2)\), nó có thể chi phối toàn bộ thời gian.

Khi so sánh hai thuật toán, phải ghi đầy đủ:

- Số phép nhân đệ quy.
- Độ dài bit của từng toán hạng con.
- Số phép cộng và trừ.
- Chi phí dịch hoặc sao chép.
- Chi phí ghép kết quả.
- Ngưỡng chuyển sang thuật toán cơ sở.

### 8.2. Ví dụ các dạng truy hồi

| Truy hồi | Kết quả | Nhận xét |
|---|---|---|
| \(2T(n/2)+\Theta(n)\) | \(\Theta(n\log n)\) | Chi phí mỗi mức cùng bậc |
| \(3T(n/2)+\Theta(n)\) | \(\Theta(n^{\log_2 3})\) | Karatsuba |
| \(4T(n/2)+\Theta(n)\) | \(\Theta(n^2)\) | Chia đôi trực tiếp |
| \(8T(n/2)+\Theta(n^2)\) | \(\Theta(n^3)\) | Chi phí lá chi phối |
| \(2T(n/2)+\Theta(n^2)\) | \(\Theta(n^2)\) | Phần ghép chi phối |

Các ví dụ này minh họa cách số lời gọi và phần phụ trợ cùng quyết định kết quả. Không nên gán một độ phức tạp cho thuật toán chỉ từ số lời gọi con mà bỏ qua phần còn lại.

## 9. Độ dài lẻ, toán hạng không cân bằng và trường hợp cơ sở

Các công thức chia đôi thường viết n/2 để dễ phân tích. Trong chương trình thực tế, độ dài bit có thể lẻ và hai toán hạng có thể có độ dài khác nhau.

### 9.1. Độ dài lẻ

Nếu n lẻ, chọn:

\[
m=\lceil n/2\rceil
\]

Một phần có m bit và phần còn lại có không quá m bit. Ta có thể đệm số 0 ở đầu để các khối có cùng độ dài.

Kích thước lời gọi con khi đó là \(\lceil n/2\rceil+O(1)\). Số mức vẫn là O(log n), và các nghiệm tiệm cận không đổi.

### 9.2. Hai toán hạng có độ dài khác nhau

Giả sử x có p bit và y có q bit, với p≥q. Có thể:

- Đệm số 0 ở đầu toán hạng ngắn hơn để dùng cùng kích thước.
- Chia theo độ dài lớn nhất rồi xử lý các khối bằng 0.
- Dùng thuật toán bất cân bằng nếu chênh lệch độ dài lớn.

Nếu đệm khiến kích thước tăng từ q lên p, cần tính chi phí theo p. Trong nhiều trường hợp, cận theo độ dài lớn nhất \(n=\max(p,q)\) là một cách chặn đơn giản, nhưng có thể không sát nếu một toán hạng ngắn hơn rất nhiều.

### 9.3. Trường hợp cơ sở

Đệ quy phải dừng khi toán hạng đủ nhỏ. Một ngưỡng cố định n0 có thể dùng phép nhân phổ thông:

\[
T(n)=
\begin{cases}
\Theta(1),&n\le n_0\\
aT(n/b)+\Theta(n),&n>n_0
\end{cases}
\]

Ngưỡng n0 ảnh hưởng hằng số và hiệu năng thực tế, nhưng không thay đổi số mũ tiệm cận khi n0 cố định.

### 9.4. Số âm và số 0

Có thể xử lý dấu riêng:

1. Ghi nhận dấu của tích.
2. Nhân trị tuyệt đối của hai toán hạng.
3. Gán dấu cho kết quả.

Số 0 có thể trả kết quả ngay. Các bước xử lý dấu và trường hợp biên có chi phí không vượt quá O(n), nên không làm thay đổi truy hồi chính.

## 10. Chi phí phép cộng, trừ và ghép kết quả

Để dùng truy hồi \(aT(n/b)+O(n)\), phải chứng minh phần ngoài các phép nhân con thực sự tuyến tính.

### 10.1. Cộng hai số n bit

Cộng nhị phân duyệt từ bit thấp đến bit cao, duy trì carry. Mỗi vị trí bit thực hiện số thao tác hằng số:

\[
T_{\text{add}}(n)=\Theta(n)
\]

Kết quả có thể cần n+1 bit.

### 10.2. Trừ hai số n bit

Phép trừ tương tự, có borrow truyền qua các vị trí bit:

\[
T_{\text{sub}}(n)=\Theta(n)
\]

Nếu kết quả có thể âm, cần thêm quy ước biểu diễn dấu; phần xử lý này không làm thay đổi bậc tuyến tính.

### 10.3. Ghép các khối

Công thức:

\[
z_2 2^{2m}+z_1 2^m+z_0
\]

có thể được thực hiện bằng dịch trái và cộng. Các số trung gian có O(n) bit. Một số hằng phép cộng trên các số O(n) bit tốn O(n).

### 10.4. Dịch trái và biểu diễn

Dịch trái m bit trong hệ nhị phân tương đương nhân với \(2^m\), tức thêm m bit 0 ở cuối biểu diễn. Nếu dùng biểu diễn dạng lát cắt hoặc lưu độ lệch, thao tác có thể chỉ thay metadata. Nếu cần tạo mảng bit mới, thao tác tốn O(n).

Trong phân tích truy hồi, dùng cận O(n) là an toàn cho việc tạo và ghép dữ liệu tường minh. Không nên tính dịch trái là O(1) rồi quên chi phí sao chép hoặc xuất kết quả.

## 11. So sánh độ phức tạp bit với mô hình RAM

Mô hình RAM có thể xem một phép nhân hai số máy là O(1), vì mỗi số nằm trong một từ có độ dài cố định. Mô hình bit xem chi phí theo độ dài biểu diễn của số nguyên.

Hai mô hình trả lời hai câu hỏi khác nhau.

### 11.1. Khi nào phép nhân O(1) là hợp lý?

Nếu mọi số nằm trong một từ máy cố định, phép nhân phần cứng có thể được mô hình hóa bằng một thao tác hằng số. Đây là giả định phù hợp cho nhiều thuật toán xử lý số máy có giới hạn.

### 11.2. Khi nào cần độ phức tạp bit?

Cần phân tích bit khi:

- Số nguyên có độ dài tùy ý.
- Thuật toán dùng số rất lớn như trong mật mã.
- Đầu vào chứa phân số hoặc số hữu tỉ với tử và mẫu dài.
- Phép nhân số nguyên là thành phần chi phối.
- Cần so sánh thuật toán theo độ dài mã hóa chính xác.

### 11.3. Kích thước kết quả cũng quan trọng

Một thuật toán có thể thực hiện ít phép nhân nhưng tạo ra các số trung gian ngày càng dài. Khi đó chi phí các phép toán sau tăng theo độ dài bit của trung gian.

Vì vậy, phân tích chính xác cần chặn cả số lượng phép toán lẫn độ dài các toán hạng tại từng bước.

## 12. Từ phép nhân số nguyên đến thuật toán lớn hơn

Phép nhân số nguyên thường là một thành phần trong các thuật toán số học lớn hơn.

Ví dụ:

- Tính lũy thừa nhanh bằng bình phương và nhân.
- Thuật toán số học modulo.
- Kiểm tra số nguyên tố và các thuật toán mật mã.
- Tính định thức hoặc đa thức với hệ số lớn.
- Thuật toán trên phân số và số hữu tỉ.

Nếu một thuật toán thực hiện M phép nhân số n bit, chi phí phần nhân có thể được chặn bởi:

\[
O(M\cdot \operatorname{Mult}(n))
\]

trong đó \(\operatorname{Mult}(n)\) là chi phí của thuật toán nhân được chọn.

Nếu dùng nhân phổ thông:

\[
\operatorname{Mult}(n)=\Theta(n^2)
\]

Nếu dùng Karatsuba:

\[
\operatorname{Mult}(n)=\Theta(n^{\log_2 3})
\]

Việc thay thuật toán nhân có thể cải thiện độ phức tạp của thuật toán tổng thể nếu phép nhân là thành phần chi phối.

### 12.1. Phân tích lũy thừa nhanh

Tính \(a^e\) bằng bình phương và nhân cần O(log e) phép nhân số học. Nhưng nếu a có n bit, các số trung gian có thể có độ dài bit tăng theo e.

Không thể kết luận thời gian bit là O(log e) chỉ vì số phép nhân là O(log e). Phải nhân số lượng phép toán với chi phí từng phép nhân và độ dài toán hạng ở mỗi bước.

### 12.2. Số hữu tỉ

Khi nhân hai phân số:

\[
\frac ab\cdot\frac cd=\frac{ac}{bd}
\]

cần hai phép nhân số nguyên. Nếu các tử và mẫu có n bit, chi phí bit phụ thuộc vào thuật toán nhân số nguyên. Rút gọn bằng ước chung lớn nhất cũng có chi phí riêng cần tính.

### 12.3. Mật mã

Trong mật mã khóa công khai, các phép nhân và bình phương modulo trên số nguyên hàng trăm hoặc hàng nghìn bit là thao tác nền tảng. Thời gian của phép nhân số lớn ảnh hưởng trực tiếp đến hiệu năng của các thuật toán mật mã.

## 13. Chọn thuật toán nhân trong thực tế

Karatsuba có số mũ tốt hơn nhân phổ thông, nhưng không phải lúc nào cũng nhanh hơn trên đầu vào nhỏ.

Nguyên nhân:

- Karatsuba cần nhiều phép cộng và trừ.
- Có chi phí tạo các số trung gian.
- Đệ quy tạo thêm lời gọi và quản lý bộ nhớ.
- Hằng số của thuật toán phổ thông thường nhỏ.
- Hiệu năng phụ thuộc thư viện số lớn và kiến trúc máy.

Do đó, thư viện số nguyên thường dùng ngưỡng: kích thước nhỏ dùng nhân phổ thông; kích thước lớn hơn chuyển sang Karatsuba hoặc thuật toán khác.

### 13.1. Ngưỡng chuyển đổi

Giả sử:

\[
T_{\text{school}}(n)\approx c_2n^2
\]

và:

\[
T_{\text{Kara}}(n)\approx c_kn^{1.585}+c_an
\]

Dù số mũ của Karatsuba nhỏ hơn, với n nhỏ thì hằng số và chi phí phụ trợ có thể khiến nó chậm hơn. Điểm giao phụ thuộc cài đặt, phần cứng và biểu diễn dữ liệu.

### 13.2. Đo thực nghiệm

Để chọn ngưỡng, có thể đo:

- Thời gian nhân theo nhiều độ dài bit.
- Bộ nhớ tạm và số lần cấp phát.
- Chi phí cho toán hạng cân bằng và không cân bằng.
- Hiệu năng ở các kích thước gần điểm chuyển thuật toán.
- Độ ổn định khi dữ liệu có nhiều số 0 ở đầu hoặc các mẫu đặc biệt.

Đo thực nghiệm bổ sung cho phân tích tiệm cận. Nó không chứng minh độ phức tạp, nhưng giúp chọn ngưỡng phù hợp cho hệ thống thực tế.

## 14. Quy trình thiết lập truy hồi cho phép nhân

Khi phân tích một thuật toán nhân chia để trị, hãy làm theo trình tự:

1. **Chọn đơn vị kích thước.** Dùng số bit n của toán hạng.
2. **Viết cách chia.** Biểu diễn mỗi toán hạng bằng các khối nhỏ hơn.
3. **Khai triển tích.** Xác định các tích con cần tính.
4. **Đếm lời gọi đệ quy.** Ghi số lượng a.
5. **Xác định kích thước con.** Ghi hệ số giảm b và các sai lệch O(1).
6. **Tính phần phụ trợ.** Đếm phép cộng, trừ, dịch, sao chép và ghép.
7. **Viết truy hồi.** Dạng điển hình \(T(n)=aT(n/b)+f(n)\).
8. **Nêu trường hợp cơ sở.** Chọn ngưỡng n0 cố định.
9. **Giải truy hồi.** Dùng cây đệ quy hoặc định lý Master khi đủ điều kiện.
10. **Kiểm tra mô hình.** Đảm bảo mỗi phép toán trên số lớn được tính theo số bit.
11. **Đánh giá độ dài trung gian.** Không để số bit tăng ngoài cận đã giả định.
12. **So sánh thực tế.** Xem hằng số và ngưỡng chuyển đổi nếu mục tiêu là triển khai.

### 14.1. Mẫu trình bày chứng minh

Một phân tích ngắn nhưng đầy đủ có thể viết:

- Mỗi toán hạng có n bit.
- Phép chia tạo a toán hạng con, mỗi toán hạng có không quá n/b+O(1) bit.
- Mỗi lời gọi con giải một phép nhân trên các toán hạng con.
- Phần cộng, trừ và ghép kết quả tốn O(n) bit.
- Trường hợp cơ sở có kích thước không vượt quá n0.
- Do đó \(T(n)=aT(n/b)+O(n)\).
- Giải truy hồi để suy ra cận thời gian.

Không được bỏ bước chứng minh phần ghép là O(n), vì đây là giả thiết quyết định việc áp dụng định lý Master.

## 15. Những lỗi thường gặp

1. **Coi phép nhân số nguyên tùy ý là O(1).** Phải xét độ dài bit của toán hạng.
2. **Dùng giá trị số nguyên thay cho số bit.** Độ dài mã hóa mới là biến kích thước phù hợp.
3. **Chỉ đếm số phép nhân con.** Phần cộng, trừ và ghép cũng có chi phí.
4. **Viết bốn phép nhân con thành ba.** Chỉ Karatsuba dùng đồng nhất thức để giảm từ bốn xuống ba.
5. **Quên số hạng dịch.** Công thức ghép phải nhân các khối cao với lũy thừa của cơ số.
6. **Bỏ qua carry và borrow.** Cộng, trừ số n bit có thể cần duyệt tuyến tính qua các bit.
7. **Giả định các khối luôn có đúng n/2 bit.** Độ dài lẻ và tổng \(x_0+x_1\) có thể tạo thêm một bit.
8. **Dùng truy hồi chuẩn mà không nói trường hợp cơ sở.** Phải nêu ngưỡng dừng.
9. **Áp dụng định lý Master khi phần phụ trợ không đúng dạng.** Cần kiểm tra điều kiện của định lý.
10. **Nhầm số phép toán với chi phí bit.** Một phép toán trên số có độ dài tăng dần không có chi phí cố định.
11. **Coi dịch trái luôn miễn phí.** Nếu phải sao chép và tạo kết quả, thao tác có thể tốn O(n).
12. **Bỏ qua kích thước kết quả.** Tích hai số n bit có thể cần 2n bit.
13. **Kết luận Karatsuba luôn nhanh hơn trong mọi trường hợp.** Hằng số và kích thước nhỏ có thể khiến nhân phổ thông nhanh hơn.
14. **Dùng độ phức tạp của Karatsuba cho mọi thư viện.** Cài đặt thực tế có thể chuyển đổi giữa nhiều thuật toán.
15. **Nhân số phép nhân với O(1).** Trong mô hình bit, phải nhân với chi phí phép nhân ứng với độ dài toán hạng tại mỗi mức.

## 16. Bài tập tự kiểm tra

### Bài 1: Độ dài kết quả

Hai số nguyên không âm có tối đa n bit. Tích của chúng cần tối đa bao nhiêu bit?

**Đáp án:**

Vì mỗi số nhỏ hơn \(2^n\), tích nhỏ hơn \(2^{2n}\). Do đó tích cần không quá 2n bit.

### Bài 2: Phép nhân phổ thông

Vì sao phép nhân phổ thông có thời gian \(\Theta(n^2)\)?

**Đáp án:**

Có n bit của một toán hạng và tối đa n bit của toán hạng kia, tạo O(n²) cặp bit hoặc tích riêng phần. Công việc xử lý carry và cộng các hàng cũng nằm trong bậc n².

### Bài 3: Truy hồi chia đôi trực tiếp

Chia mỗi toán hạng thành hai nửa và tính đủ bốn tích con tạo truy hồi nào nếu phần ghép tuyến tính?

**Đáp án:**

\[
T(n)=4T(n/2)+\Theta(n)
\]

### Bài 4: Giải truy hồi bốn nhánh

Giải \(T(n)=4T(n/2)+\Theta(n)\).

**Đáp án:**

Vì \(\log_2 4=2>1\), chi phí lá chi phối theo định lý Master:

\[
T(n)=\Theta(n^2)
\]

### Bài 5: Đồng nhất thức Karatsuba

Với \(z_1=(x_1+x_0)(y_1+y_0)\), biểu thức nào cho tổng hai tích chéo?

**Đáp án:**

\[
x_1y_0+x_0y_1=z_1-x_1y_1-x_0y_0
\]

### Bài 6: Truy hồi Karatsuba

Karatsuba dùng ba phép nhân con kích thước khoảng n/2 và phần phụ trợ tuyến tính. Viết truy hồi.

**Đáp án:**

\[
T(n)=3T(n/2)+\Theta(n)
\]

### Bài 7: Số mũ Karatsuba

Giải truy hồi Karatsuba.

**Đáp án:**

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585})
\]

### Bài 8: Chi phí ghép

Nếu phần ghép của một thuật toán chia để trị tốn \(\Theta(n^2)\), có thể mặc nhiên dùng truy hồi với phần phụ trợ O(n) không?

**Đáp án:**

Không. Phải ghi đúng chi phí ghép là \(\Theta(n^2)\), rồi giải truy hồi tương ứng. Phần ghép có thể chi phối kết quả.

### Bài 9: Độ dài lẻ

Nếu n lẻ, chia đôi một toán hạng có thể tạo các phần dài bao nhiêu bit?

**Đáp án:**

Một phần có tối đa \(\lceil n/2\rceil\) bit, phần còn lại có không quá số bit đó. Sai khác một bit không thay đổi bậc tiệm cận.

### Bài 10: Tổng hai khối

Hai số có m bit được cộng lại có thể cần tối đa bao nhiêu bit?

**Đáp án:**

Tối đa m+1 bit do có thể phát sinh carry cuối cùng.

### Bài 11: Số lá của cây Karatsuba

Cây Karatsuba có ba nhánh mỗi nút và chiều cao xấp xỉ \(\log_2 n\). Số lá là bao nhiêu theo bậc?

**Đáp án:**

\[
3^{\log_2 n}=n^{\log_2 3}
\]

### Bài 12: So sánh hai thuật toán

Thuật toán A có thời gian \(\Theta(n^2)\), thuật toán B có thời gian \(\Theta(n^{1.585})\). Thuật toán nào có tốc độ tăng tiệm cận tốt hơn?

**Đáp án:**

B có tốc độ tăng chậm hơn khi n đủ lớn. Với n nhỏ, hằng số triển khai có thể làm thứ tự thời gian thực tế khác đi.

### Bài 13: Mô hình RAM

Vì sao phép nhân có thể được xem là O(1) trong mô hình RAM nhưng không phải O(1) trong mô hình bit?

**Đáp án:**

RAM đơn giản giả định toán hạng nằm trong một từ có độ dài cố định. Mô hình bit cho phép số nguyên dài tùy ý và tính chi phí theo số bit phải xử lý.

### Bài 14: Hệ số lời gọi con

Với truy hồi \(T(n)=8T(n/2)+\Theta(n^2)\), kết quả theo định lý Master là gì?

**Đáp án:**

Ta có \(\log_2 8=3>2\), nên:

\[
T(n)=\Theta(n^3)
\]

### Bài 15: Trường hợp cơ sở

Nếu Karatsuba dừng ở ngưỡng n0 cố định và dùng phép nhân phổ thông, điều đó có làm thay đổi số mũ tiệm cận không?

**Đáp án:**

Không. Ngưỡng cố định ảnh hưởng hằng số và hiệu năng thực tế, nhưng không thay đổi bậc \(\Theta(n^{\log_2 3})\).

### Bài 16: Số phép nhân không đủ

Một thuật toán dùng ba phép nhân con nhưng phần ghép tốn \(\Theta(n^2)\). Chỉ từ số nhánh 3, có thể kết luận thời gian là \(O(n^{1.585})\) không?

**Đáp án:**

Không. Truy hồi là \(T(n)=3T(n/2)+\Theta(n^2)\). Theo định lý Master, phần ghép chi phối và thời gian là \(\Theta(n^2)\).

## 17. Kết luận về truy hồi chi phí phép nhân khi chia các toán hạng

Phân tích phép nhân số nguyên lớn phải dùng số bit làm kích thước đầu vào. Khi chia mỗi toán hạng thành hai nửa, khai triển tích tạo bốn phép nhân con và phần cộng, dịch, ghép tuyến tính:

\[
T(n)=4T(n/2)+\Theta(n)=\Theta(n^2)
\]

Karatsuba dùng đồng nhất thức đại số để khôi phục hai tích chéo từ một tích bổ sung, nhờ đó chỉ cần ba phép nhân con:

\[
T(n)=3T(n/2)+\Theta(n)
=\Theta(n^{\log_2 3})
\]

Cây đệ quy và định lý Master cho thấy số lời gọi con, kích thước mỗi lời gọi và chi phí ghép cùng quyết định số mũ của thời gian. Việc giảm số phép nhân con chỉ mang lại cải thiện khi phần phụ trợ được kiểm soát.

Trong phân tích thực tế, cần tính cả độ dài các toán hạng trung gian, carry, borrow, dịch, sao chép, trường hợp cơ sở và ngưỡng chuyển thuật toán. Mô hình RAM có thể xem phép nhân số máy là hằng số, nhưng độ phức tạp bit phải tính chi phí theo độ dài biểu diễn. Đây là nền tảng để phân tích các thuật toán số học, mật mã và mọi chương trình thao tác với số nguyên lớn.

