# Nhân số nguyên theo cách học ở trường và theo Karatsuba

Khi nhân hai số nguyên lớn, số phép nhân được thực hiện trong một công thức đại số không đủ để mô tả chi phí. Một máy tính phải lưu các số dưới dạng bit, xử lý từng bit, truyền nhớ khi cộng và tạo ra kết quả có thể dài gần gấp đôi đầu vào. Vì vậy, cần phân tích theo độ dài biểu diễn nhị phân của các toán hạng.

Cách nhân theo từng chữ số mà ta học ở trường tạo ra khoảng \(n^2\) tích từng phần khi mỗi toán hạng có \(n\) bit. Tổng hợp các tích đó cũng tốn thời gian bậc hai, nên thời gian là \(\Theta(n^2)\) trong mô hình bit. Thuật toán Karatsuba dùng một đẳng thức đại số để thay bốn phép nhân các nửa số bằng ba phép nhân các nửa số. Đổi lại, nó thực hiện thêm một số phép cộng, trừ và dịch bit có chi phí tuyến tính. Hệ thức truy hồi của nó là:

\[
T(n)=3T(n/2+O(1))+O(n),
\]

từ đó suy ra:

\[
T(n)=\Theta(n^{\log_2 3})
\approx \Theta(n^{1.585}).
\]

Bài học này giải thích hai thuật toán từ mô hình chi phí bit, chứng minh công thức Karatsuba, tính hệ thức truy hồi, làm ví dụ bằng số nhị phân và phân tích những điều kiện ảnh hưởng đến hiệu năng triển khai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao độ dài bit là tham số phù hợp để phân tích phép nhân số nguyên lớn.
- Phân biệt mô hình phép toán số học đơn vị với mô hình chi phí bit.
- Mô tả cách nhân theo trường học bằng các tích từng phần.
- Chứng minh thuật toán nhân theo trường học có thời gian \(\Theta(n^2)\).
- Tách một số thành hai nửa để xây dựng công thức Karatsuba.
- Chứng minh công thức dùng ba phép nhân thay cho bốn phép nhân.
- Thiết lập và giải hệ thức truy hồi của Karatsuba.
- Tính kết quả của một ví dụ Karatsuba bằng số nhị phân.
- Phân tích số có độ dài bit không bằng nhau, số âm và trường hợp cơ sở.
- Giải thích ảnh hưởng của ngưỡng chuyển thuật toán và chi phí bộ nhớ.

## 2. Đo kích thước số nguyên bằng số bit

### 2.1. Độ dài biểu diễn

Với số nguyên không âm \(x>0\), độ dài biểu diễn nhị phân là:

\[
\ell(x)=\lfloor\log_2 x\rfloor+1.
\]

Số 0 được quy ước có độ dài biểu diễn là 1 bit trong cách mã hóa thông thường.

Nếu \(x\) có \(n\) bit thì:

\[
2^{n-1}\le x<2^n.
\]

Hai số có cùng số bit có thể có giá trị rất khác nhau, nhưng chúng cần cùng bậc số vị trí bit để biểu diễn và xử lý.

Khi nhân hai số có nhiều nhất \(n\) bit, tích có nhiều nhất \(2n\) bit:

\[
x<2^n,\quad y<2^n
\implies xy<2^{2n}.
\]

Do đó, riêng việc ghi kết quả đã cần thời gian ít nhất \(\Omega(n)\) trong mô hình phải xuất từng bit.

### 2.2. Vì sao không coi phép nhân là một thao tác hằng số?

Trong mô hình RAM số học đơn giản, một phép cộng hoặc nhân số nguyên có thể được giả định là một thao tác đơn vị. Giả định này hữu ích khi các số luôn nằm trong một kiểu máy có độ rộng cố định.

Nhưng nếu đầu vào chứa số nguyên tùy ý dài \(n\) bit, một phép nhân không có chi phí hằng số. Máy phải xử lý một lượng dữ liệu tăng theo \(n\). Phân tích theo bit sẽ tính số thao tác trên các bit, độ dài các số trung gian và chi phí truyền nhớ.

Ví dụ:

- Nhân hai số 32 bit có chi phí gần như cố định trên một kiến trúc cụ thể.
- Nhân hai số có một triệu bit cần thuật toán số học nhiều độ lớn hơn.
- Khi \(n\) tăng theo kích thước đầu vào, độ phức tạp theo n mới phản ánh đúng khả năng mở rộng.

Vì vậy, trong bài học này, \(n\) là độ dài bit của toán hạng, không phải giá trị số học của toán hạng.

### 2.3. Chi phí cộng, trừ và dịch bit

Cộng hai số không âm có nhiều nhất \(n\) bit bằng cách duyệt từ bit thấp lên bit cao và truyền nhớ. Mỗi vị trí cần một số thao tác hằng số, nên:

\[
T_{\mathrm{add}}(n)=O(n).
\]

Phép trừ hai số không âm có độ dài không quá n, khi kết quả được biểu diễn bằng độ lớn và xử lý mượn, cũng có chi phí:

\[
T_{\mathrm{sub}}(n)=O(n).
\]

Nếu dịch trái k bit bằng cách nối thêm k bit 0 vào biểu diễn, thao tác tạo một bản sao mới có thể tốn thời gian tỷ lệ với độ dài kết quả. Nếu biểu diễn hỗ trợ offset hoặc view, việc ghi nhận dịch có thể rẻ hơn; nhưng khi phải tạo kết quả tường minh, chi phí ghi các bit vẫn cần được tính.

Các phép cộng, trừ và dịch bit tuyến tính này là phần chi phí phụ trong Karatsuba.

## 3. Nhân theo cách học ở trường

### 3.1. Ý tưởng tích từng phần

Viết hai số nhị phân:

\[
x=\sum_{i=0}^{n-1}x_i2^i,
\qquad
y=\sum_{j=0}^{n-1}y_j2^j,
\]

trong đó mỗi \(x_i,y_j\) là 0 hoặc 1.

Khi khai triển tích:

\[
xy=
\sum_{i=0}^{n-1}
\sum_{j=0}^{n-1}
x_i y_j 2^{i+j}.
\]

Mỗi cặp vị trí bit tạo một tích từng phần \(x_i y_j\). Có \(n\) lựa chọn cho i và n lựa chọn cho j, nên số tích từng phần là:

\[
n\cdot n=n^2.
\]

Mỗi tích bit chỉ cần một phép AND hoặc một phép nhân bit có chi phí hằng số.

### 3.2. Cộng các hàng tích từng phần

Có thể hình dung thuật toán giống phép nhân thập phân ở trường:

1. Lấy từng chữ số của số thứ hai.
2. Nhân số thứ nhất với chữ số đó.
3. Dịch hàng tích theo vị trí chữ số.
4. Cộng tất cả các hàng lại.

Trong hệ nhị phân, mỗi hàng được dịch theo lũy thừa của 2. Việc cộng các hàng có thể thực hiện bằng bộ cộng nhiều toán hạng hoặc cộng lần lượt. Có n hàng, mỗi lần cộng xử lý tối đa \(O(n)\) bit ở các độ dài liên quan, nên phần cộng có cận \(O(n^2)\).

Kết hợp với n² tích từng phần:

\[
T_{\mathrm{school}}(n)=O(n^2).
\]

Một cận dưới cho chính cách triển khai tích từng phần này là \(\Omega(n^2)\), vì nó tạo và xử lý số lượng tích từng phần bậc \(n^2\). Do đó:

\[
\boxed{T_{\mathrm{school}}(n)=\Theta(n^2).}
\]

Đây là độ phức tạp của thuật toán nhân theo trường học. Nó không phải cận dưới vô điều kiện cho mọi thuật toán nhân số nguyên.

### 3.3. Ví dụ tích từng phần

Xét:

\[
x=1101_2=13,
\qquad
y=1011_2=11.
\]

Các bit của y từ thấp lên cao là 1, 1, 0, 1. Các hàng tích từng phần là:

\[
\begin{array}{r}
1101\\
11010\\
000000\\
1101000\\
\hline
10001111
\end{array}
\]

Kết quả:

\[
1101_2\cdot1011_2=10001111_2=143.
\]

Ở đây chỉ có 4 bit mỗi toán hạng, nên có tối đa \(4^2=16\) tích bit cần xét.

### 3.4. Pseudocode

Một cách mô tả khái niệm của thuật toán là:

    SCHOOL-MULTIPLY(x, y):
        result = 0
        for each bit position j of y:
            if bit j of y is 1:
                result = result + (x shifted left by j)
        return result

Vòng lặp có n lượt. Mỗi lượt cộng các số có độ dài không quá khoảng \(2n\) bit. Vì vậy, cách cài đặt cộng lần lượt có cận trên \(O(n^2)\). Nếu dùng các mảng bit và cộng nhiều hàng, số công việc vẫn cùng bậc.

## 4. Chia số thành hai nửa

Karatsuba bắt đầu bằng cách viết mỗi số thành phần cao và phần thấp.

Chọn \(k\) bit cho phần thấp:

\[
x=a\cdot2^k+b,
\qquad
y=c\cdot2^k+d,
\]

với:

\[
0\le b,d<2^k.
\]

Nếu x và y có khoảng n bit và ta chọn \(k\approx n/2\), thì a, b, c, d đều có độ dài xấp xỉ n/2 bit.

Khai triển trực tiếp:

\[
\begin{aligned}
xy
&=(a2^k+b)(c2^k+d)\\
&=ac2^{2k}+(ad+bc)2^k+bd.
\end{aligned}
\]

Nếu tính riêng ac, ad, bc và bd, ta cần bốn phép nhân các số có khoảng n/2 bit.

Điều này tạo hệ thức:

\[
T(n)=4T(n/2)+O(n),
\]

vẫn có nghiệm \(\Theta(n^2)\). Chỉ chia bài toán thành các nửa nhỏ hơn chưa đủ để cải thiện số mũ. Cần giảm số phép nhân đệ quy.

## 5. Ý tưởng cốt lõi của Karatsuba

### 5.1. Dùng một tích để thu được tổng hai tích chéo

Ta cần hai tích chéo:

\[
ad+bc.
\]

Thay vì tính ad và bc riêng, hãy tính:

\[
(a+b)(c+d).
\]

Khai triển:

\[
(a+b)(c+d)=ac+ad+bc+bd.
\]

Do đó:

\[
\boxed{ad+bc=(a+b)(c+d)-ac-bd.}
\]

Đặt:

\[
z_2=ac,
\qquad
z_0=bd,
\qquad
z_1=(a+b)(c+d)-z_2-z_0.
\]

Khi đó:

\[
z_1=ad+bc.
\]

Ta chỉ cần ba phép nhân đệ quy:

1. \(z_2=ac\).
2. \(z_0=bd\).
3. \((a+b)(c+d)\).

Sau đó dùng phép cộng và trừ để khôi phục tích chéo.

### 5.2. Công thức ghép kết quả

Thay ba giá trị vào công thức khai triển:

\[
\boxed{
xy=z_2\cdot2^{2k}+z_1\cdot2^k+z_0.
}
\]

Các phép nhân với \(2^k\) và \(2^{2k}\) chỉ là dịch trái theo số bit tương ứng.

Vậy một phép nhân n bit được chuyển thành ba phép nhân cỡ n/2 bit cùng một số phép cộng, trừ và dịch bit tuyến tính.

### 5.3. Vì sao số hạng giữa không âm?

Với các phần a, b, c, d không âm:

\[
z_1=(a+b)(c+d)-ac-bd=ad+bc\ge0.
\]

Vì vậy, có thể thực hiện phép trừ theo thứ tự đã nêu với số học số nguyên chính xác và không thu được kết quả âm ở z1. Trong cài đặt thực tế, cần đủ bit cho các tổng \(a+b\), \(c+d\), các tích và các phép trừ trung gian.

## 6. Ví dụ Karatsuba từng bước

Tiếp tục nhân:

\[
x=1101_2=13,\qquad y=1011_2=11.
\]

Mỗi số có 4 bit. Chọn \(k=2\), tức chia mỗi số thành hai nhóm 2 bit:

\[
1101_2=11_2\cdot2^2+01_2.
\]

Suy ra:

\[
a=3,\quad b=1.
\]

Tương tự:

\[
1011_2=10_2\cdot2^2+11_2,
\]

nên:

\[
c=2,\quad d=3.
\]

Tính ba tích:

\[
z_2=ac=3\cdot2=6,
\]

\[
z_0=bd=1\cdot3=3,
\]

\[
(a+b)(c+d)=(3+1)(2+3)=4\cdot5=20.
\]

Suy ra:

\[
z_1=20-6-3=11.
\]

Ghép kết quả:

\[
\begin{aligned}
xy
&=z_2\cdot2^4+z_1\cdot2^2+z_0\\
&=6\cdot16+11\cdot4+3\\
&=96+44+3\\
&=143.
\end{aligned}
\]

Do đó:

\[
1101_2\cdot1011_2=10001111_2.
\]

Kết quả trùng với phép nhân theo trường học.

## 7. Pseudocode Karatsuba

Để trình bày thuật toán, giả sử x và y là số nguyên không âm. Hàm BIT-LENGTH trả về số bit cần thiết để biểu diễn số.

    KARATSUBA(x, y):
        n = max(BIT-LENGTH(x), BIT-LENGTH(y))

        if n <= threshold:
            return SCHOOL-MULTIPLY(x, y)

        k = floor(n / 2)
        B = 2^k

        a = floor(x / B)
        b = x mod B
        c = floor(y / B)
        d = y mod B

        z2 = KARATSUBA(a, c)
        z0 = KARATSUBA(b, d)
        z1 = KARATSUBA(a + b, c + d) - z2 - z0

        return z2 * 2^(2k) + z1 * 2^k + z0

Trong mã thực tế, phép chia cho \(2^k\) là dịch phải k bit và phép lấy phần dư là giữ k bit thấp. Hai thao tác này có thể được triển khai hiệu quả trên biểu diễn nhị phân.

Ngưỡng threshold là số bit đủ nhỏ để thuật toán nhân theo trường học nhanh hơn việc tiếp tục tạo các lời gọi đệ quy. Ngưỡng này được lựa chọn bằng thực nghiệm trên kiến trúc và thư viện cụ thể.

## 8. Phân tích hệ thức truy hồi Karatsuba

### 8.1. Xác định chi phí mỗi mức

Với hai toán hạng có n bit, Karatsuba thực hiện:

- Ba phép nhân đệ quy với độ dài xấp xỉ n/2.
- Một số phép cộng để tính \(a+b\) và \(c+d\).
- Hai phép trừ để tính z1.
- Một số phép dịch và cộng để ghép kết quả.

Các phép cộng, trừ và ghép số có độ dài \(O(n)\), nên chi phí ngoài các lời gọi đệ quy là \(O(n)\).

Vì vậy:

\[
T(n)=3T(\lceil n/2\rceil+1)+O(n)
\]

Một chi tiết nhỏ là \(a+b\) và \(c+d\) có thể cần thêm một bit so với mỗi nửa ban đầu. Vì thế, hệ thức chặt hơn có thể ghi với kích thước con \(\lceil n/2\rceil+1\). Hằng số cộng thêm không làm thay đổi số mũ tiệm cận; khi áp dụng định lý Master, ta viết gọn thành:

Khi n là lũy thừa của 2, có thể viết đơn giản:

\[
T(n)=3T(n/2)+cn
\]

với c là hằng số.

### 8.2. Giải bằng định lý Master

Hệ thức có dạng:

\[
T(n)=aT(n/b)+f(n)
\]

với:

\[
a=3,\qquad b=2,\qquad f(n)=\Theta(n).
\]

Ta tính:

\[
n^{\log_b a}=n^{\log_2 3}.
\]

Vì:

\[
\log_2 3\approx1.58496
\]

nên:

\[
f(n)=\Theta(n)
=
O(n^{\log_2 3-\varepsilon})
\]

với một hằng số \(\varepsilon>0\). Theo trường hợp thứ nhất của định lý Master:

\[
\boxed{
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585}).
}
\]

Số mũ 1,585 nhỏ hơn 2, nên với kích thước đủ lớn, Karatsuba có bậc tăng trưởng tốt hơn phép nhân theo trường học.

### 8.3. Nhìn qua cây đệ quy

Ở mức 0 có một bài toán kích thước n.

Ở mức 1 có 3 bài toán kích thước xấp xỉ n/2.

Ở mức 2 có \(3^2\) bài toán kích thước xấp xỉ n/4.

Sau i mức:

- Số bài toán: \(3^i\).
- Kích thước mỗi bài toán: \(n/2^i\).
- Chi phí tuyến tính tại mỗi bài toán: \(O(n/2^i)\).

Tổng chi phí không đệ quy ở mức i là:

\[
O\left(3^i\frac{n}{2^i}\right)
=
O\left(n(3/2)^i\right).
\]

Độ sâu đệ quy xấp xỉ \(\log_2 n\). Tại mức cuối, số lá là:

\[
3^{\log_2 n}=n^{\log_2 3}.
\]

Tổng chi phí các mức có cùng bậc với số lá, cho kết quả \(O(n^{\log_2 3})\).

## 9. So sánh hai thuật toán

| Tiêu chí | Nhân theo trường học | Karatsuba |
|---|---|---|
| Số phép nhân đệ quy khi chia đôi | 4 | 3 |
| Chi phí ngoài phép nhân | Tuyến tính mỗi hàng, tổng bậc hai | Tuyến tính mỗi mức gọi |
| Hệ thức truy hồi | \(4T(n/2)+O(n)\) | \(3T(n/2)+O(n)\) |
| Thời gian | \(\Theta(n^2)\) | \(\Theta(n^{\log_2 3})\) |
| Độ sâu đệ quy | Không cần đệ quy | \(O(\log n)\) |
| Chi phí triển khai | Thường thấp | Cao hơn do chia, cộng, trừ và cấp phát |
| Kích thước phù hợp | Số nhỏ và vừa | Số lớn vượt ngưỡng thực nghiệm |

Cải thiện đến từ việc giảm số bài toán con từ bốn xuống ba. Các phép cộng và trừ bổ sung chỉ có chi phí tuyến tính, thấp hơn chi phí nhân bậc hai của cách chia bốn nhánh.

## 10. Số có độ dài bit không bằng nhau

Phân tích đơn giản thường giả định hai toán hạng đều có n bit. Trong ứng dụng, độ dài có thể khác nhau.

Gọi:

- \(p\) là số bit của x.
- \(q\) là số bit của y.
- Giả sử \(p\ge q\).

Nhân theo trường học có thể được phân tích là:

\[
T_{\mathrm{school}}(p,q)=O(pq)
\]

với cách tạo các tích từng phần theo các bit của toán hạng ngắn hơn và cộng vào vùng kết quả đủ dài.

Nếu dùng Karatsuba, có thể đệm số ngắn hơn bằng các bit 0 để có độ dài bằng nhau. Tuy nhiên, khi chênh lệch rất lớn, đệm đến p bit có thể tạo nhiều phép nhân đệ quy trên các nửa chứa chủ yếu số 0.

Một lựa chọn thực tế là chia số dài thành các khối có kích thước gần số ngắn hơn, nhân từng khối rồi cộng các kết quả đã dịch. Phân tích chính xác phụ thuộc chiến lược chia khối. Vì vậy, không nên áp dụng trực tiếp công thức \(\Theta(n^{1.585})\) cho hai toán hạng có độ dài rất khác nhau mà không nêu cách xử lý.

## 11. Số âm và số 0

### 11.1. Xử lý số âm

Một cách đơn giản là tách dấu khỏi độ lớn:

\[
x=s_x|x|,
\qquad
y=s_y|y|,
\]

trong đó \(s_x,s_y\in\{-1,+1\}\).

Tính tích độ lớn:

\[
p=|x|\cdot|y|
\]

bằng Karatsuba hoặc thuật toán nhân cơ sở, sau đó gán dấu:

\[
xy=(s_xs_y)p.
\]

Việc xử lý dấu chỉ cần số thao tác hằng số ngoài phần xử lý độ lớn. Nếu dùng biểu diễn bù hai với độ rộng cố định hoặc độ rộng tùy ý, thư viện số nguyên có thể dùng cách triển khai khác, nhưng phân tích độ lớn vẫn là phần cốt lõi.

### 11.2. Trường hợp số 0

Nếu một toán hạng bằng 0, thuật toán có thể trả về 0 ngay. Đây là trường hợp dừng sớm có thời gian phụ thuộc vào chi phí nhận biết biểu diễn số 0.

Khi phân tích xấu nhất theo độ dài n, vẫn phải xét các toán hạng không bằng 0 và cần thực hiện đầy đủ các phép nhân.

## 12. Trường hợp cơ sở và ngưỡng chuyển thuật toán

Karatsuba không cần chia đệ quy đến từng bit. Khi số bit nhỏ hơn một ngưỡng, nhân theo trường học thường nhanh hơn.

Giả sử:

\[
T(n)=
\begin{cases}
\Theta(1), & n\le n_0,\\
3T(n/2)+cn, & n>n_0.
\end{cases}
\]

Giá trị \(n_0\) không ảnh hưởng đến số mũ tiệm cận khi được xem là hằng số. Nhưng nó ảnh hưởng lớn đến hiệu năng thực tế.

Nếu ngưỡng quá nhỏ:

- Có nhiều lời gọi đệ quy.
- Tốn thời gian cấp phát và quản lý các số trung gian.
- Tăng chi phí điều phối.

Nếu ngưỡng quá lớn:

- Thuật toán quay lại nhân bậc hai trên những số vẫn còn đủ lớn.
- Mất một phần lợi ích của Karatsuba.

Các thư viện số nguyên lớn thường đo và lựa chọn ngưỡng theo kiểu máy, trình biên dịch, cách lưu limb và chi phí bộ nhớ.

## 13. Độ phức tạp bộ nhớ

Thời gian không phải tài nguyên duy nhất.

Độ sâu cây đệ quy của Karatsuba là:

\[
O(\log n).
\]

Do đó, riêng ngăn xếp lời gọi có độ sâu logarit. Tuy nhiên, mỗi lời gọi còn có thể tạo các số trung gian có độ dài tỷ lệ với kích thước bài toán hiện tại.

Nếu mỗi mức giữ nhiều bản sao của các số trung gian cho đến khi lời gọi con kết thúc, lượng bộ nhớ đỉnh có thể lớn hơn chi phí ngăn xếp thuần túy. Một cài đặt quản lý vùng nhớ tạm, tái sử dụng bộ đệm và giải phóng dữ liệu đúng thời điểm có thể giảm đáng kể chi phí này.

Vì vậy, cần phân biệt:

- Bộ nhớ ngăn xếp: số mức đệ quy.
- Bộ nhớ cho các số trung gian: phụ thuộc độ dài và thời điểm giải phóng.
- Bộ nhớ kết quả: tối đa khoảng \(2n\) bit.
- Bộ nhớ đầu vào: phụ thuộc cách lưu toán hạng.

Không thể kết luận toàn bộ bộ nhớ là \(O(\log n)\) chỉ vì độ sâu đệ quy là \(O(\log n)\).

## 14. Vì sao Karatsuba có thể nhanh hơn dù làm nhiều việc phụ?

Cách nhân theo trường học chủ yếu thực hiện tích bit và cộng các hàng. Karatsuba giảm số phép nhân đệ quy nhưng bổ sung các phép cộng, trừ và tạo số trung gian.

Với n nhỏ, phần chi phí phụ có thể lớn hơn phần tiết kiệm. Với n lớn, số mũ 1,585 giúp lượng công việc tăng chậm hơn bậc hai.

Có thể mô tả thời gian thực tế một cách khái quát:

\[
T_{\mathrm{school}}(n)\approx c_s n^2,
\]

\[
T_{\mathrm{K}}(n)\approx c_k n^{1.585}+d n
\]

trong đó các hằng số phụ thuộc triển khai và phần cứng. Hai đường chi phí có thể giao nhau tại một ngưỡng. Trước ngưỡng, cách nhân đơn giản nhanh hơn; sau ngưỡng, Karatsuba có thể thắng.

Điểm giao không thể suy ra chỉ từ số mũ tiệm cận. Cần đo trên các độ dài bit đại diện và cùng một môi trường thực thi.

## 15. Đo thực nghiệm có ý nghĩa

Để so sánh công bằng, cần kiểm soát các yếu tố sau:

- Tạo các toán hạng có đúng số bit mục tiêu, tránh chỉ dùng các số nhỏ có nhiều bit đầu bằng 0.
- Dùng nhiều bộ dữ liệu khác nhau, gồm các mẫu bit ngẫu nhiên, toàn bit 1 và các mẫu có cấu trúc.
- Đo riêng thời gian nhân, không cộng thời gian sinh dữ liệu nếu mục tiêu là đo bộ nhân.
- Kiểm tra kết quả hai thuật toán bằng phép so sánh số nguyên chính xác.
- Chạy lặp lại nhiều lần và dùng thống kê phù hợp như trung vị.
- Tăng dần độ dài bit để xác định vùng mà Karatsuba bắt đầu có lợi.
- Theo dõi bộ nhớ và số lần cấp phát nếu triển khai tạo nhiều số trung gian.

Thời gian thực nghiệm không thay thế chứng minh độ phức tạp. Nó giúp lựa chọn ngưỡng và phát hiện chi phí triển khai mà mô hình tiệm cận không thể hiện.

## 16. Những lỗi thường gặp

- **Đo n bằng giá trị số học.** Phải dùng số bit trong biểu diễn.
- **Coi một phép nhân số nguyên lớn là \(O(1)\).** Đây là giả định của mô hình đơn vị, không phải mô hình bit.
- **Nói nhân theo trường học có \(O(n^2)\) mà không giải thích.** Cần đếm tích từng phần và chi phí cộng.
- **Tính bốn tích con trong Karatsuba.** Mục tiêu là thay bốn tích bằng ba tích.
- **Viết sai dấu trong z1.** Công thức đúng là \((a+b)(c+d)-ac-bd\).
- **Quên chi phí cộng và trừ.** Các thao tác này tuyến tính theo độ dài bit.
- **Nhầm số mũ Karatsuba.** Số mũ là \(\log_2 3\), không phải \(\log_3 2\).
- **Cho rằng Karatsuba luôn nhanh hơn.** Với số nhỏ, chi phí phụ có thể làm nó chậm hơn.
- **Bỏ qua độ dài không cân bằng.** Đệm số ngắn bằng số 0 có thể gây công việc không cần thiết.
- **Bỏ qua bit của kết quả.** Tích có thể cần tới \(2n\) bit.
- **Cho rằng độ sâu đệ quy quyết định toàn bộ bộ nhớ.** Số trung gian và bộ đệm cũng chiếm bộ nhớ.
- **Dùng số âm mà không xác định cách biểu diễn.** Cần nêu cách tách dấu hoặc xử lý bù hai.
- **Coi cận \(\Theta(n^2)\) của nhân trường học là cận dưới cho mọi phép nhân.** Đây chỉ là cận của thuật toán cụ thể.

## 17. Bài tập tự kiểm tra

### Bài 1: Độ dài bit

Một số nguyên dương có 1000 bit. Giá trị của nó nằm trong khoảng nào?

**Lời giải.**

\[
2^{999}\le x<2^{1000}.
\]

### Bài 2: Đếm tích từng phần

Hai số nhị phân đều có n bit. Cách nhân theo trường học tạo bao nhiêu tích bit?

**Lời giải.** Mỗi bit của số thứ nhất kết hợp với mỗi bit của số thứ hai, nên có \(n^2\) tích từng phần.

### Bài 3: Độ phức tạp nhân trường học

Vì sao thuật toán nhân theo trường học có thời gian \(\Theta(n^2)\)?

**Lời giải.** Có \(\Theta(n^2)\) tích từng phần và việc cộng các hàng tích cũng có tổng chi phí \(O(n^2)\). Thuật toán cụ thể xử lý bậc \(n^2\) công việc, nên thời gian là \(\Theta(n^2)\).

### Bài 4: Công thức Karatsuba

Cho \(x=a2^k+b\), \(y=c2^k+d\). Hãy viết \(ad+bc\) theo ba tích \(ac\), \(bd\), \((a+b)(c+d)\).

**Lời giải.**

\[
ad+bc=(a+b)(c+d)-ac-bd.
\]

### Bài 5: Tính ba tích

Với \(a=3,b=1,c=2,d=3\), hãy tính \(z_0,z_1,z_2\).

**Lời giải.**

\[
z_2=ac=6,\quad z_0=bd=3,
\]

\[
z_1=(3+1)(2+3)-6-3=11.
\]

### Bài 6: Ghép kết quả

Với \(k=2,z_2=6,z_1=11,z_0=3\), tích bằng bao nhiêu?

**Lời giải.**

\[
6\cdot2^4+11\cdot2^2+3=96+44+3=143.
\]

### Bài 7: Giải hệ thức truy hồi

Cho:

\[
T(n)=3T(n/2)+O(n).
\]

Dùng định lý Master để xác định bậc thời gian.

**Lời giải.**

\[
n^{\log_2 3}\approx n^{1.585}
\]

lớn hơn \(n\) theo một lũy thừa cố định. Do đó:

\[
T(n)=\Theta(n^{\log_2 3}).
\]

### Bài 8: So sánh số mũ

Vì sao Karatsuba có bậc tăng trưởng tốt hơn nhân theo trường học?

**Lời giải.** Vì \(1.585<2\), nên khi n đủ lớn, \(n^{1.585}\) tăng chậm hơn \(n^2\), dù hằng số và chi phí phụ có thể làm Karatsuba chậm hơn ở kích thước nhỏ.

### Bài 9: Ngưỡng chuyển

Một thư viện dùng nhân theo trường học dưới ngưỡng \(n_0\) và Karatsuba trên ngưỡng đó. Vì sao lựa chọn này hợp lý?

**Lời giải.** Nhân theo trường học có chi phí triển khai thấp và hằng số nhỏ. Karatsuba có số mũ tốt hơn nhưng thêm chi phí đệ quy và số trung gian. Ngưỡng giúp chọn thuật toán nhanh hơn trong từng vùng kích thước.

## 18. Kết luận

Trong mô hình chi phí bit, phép nhân số nguyên lớn phải được phân tích theo số bit của toán hạng. Cách nhân theo trường học tạo \(n^2\) tích từng phần và có thời gian \(\Theta(n^2)\).

Karatsuba chia mỗi số thành hai nửa, dùng đẳng thức:

\[
ad+bc=(a+b)(c+d)-ac-bd
\]

để chỉ cần ba phép nhân đệ quy. Các phép cộng, trừ và dịch bit có chi phí tuyến tính, dẫn đến hệ thức:

\[
T(n)=3T(n/2)+O(n)
\]

và thời gian:

\[
T(n)=\Theta(n^{\log_2 3})
\approx\Theta(n^{1.585}).
\]

Karatsuba cải thiện số mũ tiệm cận nhưng không nhất thiết thắng trên mọi kích thước. Một triển khai thực tế cần chọn trường hợp cơ sở, quản lý số trung gian, xử lý độ dài không cân bằng và đo ngưỡng chuyển phù hợp. Khi so sánh các thuật toán số học, hãy luôn nêu mô hình chi phí và độ dài bit để kết luận có ý nghĩa chính xác.
