# So sánh lũy thừa logarit với lũy thừa của n

Trong phân tích thuật toán, ta thường gặp những hàm như \((\log n)^3\), \(n^{1/4}\), \(n^2\log n\) hoặc \(n^2(\log n)^5\). Nhìn vào biểu thức, số mũ của logarit và số mũ của \(n\) có thể khiến ta khó đoán hàm nào tăng nhanh hơn. Quy tắc quan trọng là: với mọi số mũ cố định dương, lũy thừa của \(n\) cuối cùng tăng nhanh hơn mọi lũy thừa cố định của \(\log n\).

Quy tắc này là nền tảng để so sánh các cận thời gian và bộ nhớ. Nó giúp ta xác định khi nào một hệ số logarit có thể được hấp thụ vào một lũy thừa nhỏ của \(n\), khi nào một thuật toán có thêm chi phí polylogarithmic, và vì sao một số thuật toán quy hoạch động hoặc chia để trị có thể có những thành phần tăng trưởng rất khác nhau.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta học cách đánh giá tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Bài học này thuộc chương **Tốc độ tăng trưởng** và tập trung vào việc so sánh trực tiếp lũy thừa logarit với lũy thừa của \(n\), đồng thời mở rộng sang các hàm có cả hai thành phần.

Sau bài học, bạn có thể:

- Giải thích vì sao \((\log n)^k\) tăng chậm hơn \(n^\varepsilon\) với mọi \(k,\varepsilon>0\) cố định.
- Chứng minh quan hệ \( (\log n)^k = o(n^\varepsilon) \) bằng phép đổi biến và bất đẳng thức mũ.
- So sánh hai hàm có dạng \(n^a(\log n)^b\) và \(n^c\).
- Phân biệt ảnh hưởng của số mũ của \(n\), số mũ của logarit và cơ số logarit.
- Áp dụng thứ bậc tăng trưởng để đơn giản hóa cận thời gian và bộ nhớ.
- Nhận biết các lỗi thường gặp khi bỏ qua hệ số logarit hoặc áp dụng kết luận tiệm cận cho kích thước nhỏ.

## 1. Ý nghĩa của việc so sánh tốc độ tăng trưởng

Hai hàm có thể cùng tăng khi \(n\) tăng nhưng tốc độ tăng khác nhau. Ví dụ, \(\log n\) tăng không giới hạn, nhưng tăng rất chậm so với \(n\). Tương tự, \((\log n)^{20}\) vẫn tăng chậm hơn \(n^{0.01}\) khi \(n\) đủ lớn, dù trong một khoảng kích thước hữu hạn, lũy thừa logarit có thể có giá trị lớn hơn.

Ta dùng ký hiệu tiệm cận để mô tả quan hệ này:

- \(f(n)=O(g(n))\): \(g\) là cận trên tiệm cận của \(f\).
- \(f(n)=\Omega(g(n))\): \(g\) là cận dưới tiệm cận của \(f\).
- \(f(n)=\Theta(g(n))\): hai hàm cùng bậc tăng trưởng.
- \(f(n)=o(g(n))\): \(f\) nhỏ hơn \(g\) theo nghĩa tỷ số \(f(n)/g(n)\) tiến về 0.

Trong bài học này, quan hệ quan trọng nhất là:

\[
(\log n)^k=o(n^\varepsilon)
\]

với mọi \(k>0\) và \(\varepsilon>0\) cố định.

Nói cách khác, khi \(n\) đủ lớn, tỷ số giữa lũy thừa logarit và lũy thừa dương của \(n\) nhỏ tùy ý. Vì vậy, \(n^\varepsilon\) cuối cùng lớn hơn \((\log n)^k\) theo một hệ số không bị chặn.

### 1.1. Cố định số mũ là điều kiện quan trọng

Kết luận trên áp dụng khi \(k\) và \(\varepsilon\) là các hằng số độc lập với \(n\). Nếu số mũ cũng thay đổi theo \(n\), chẳng hạn \(k=k(n)\), thì không thể áp dụng máy móc định lý này.

Trong phân tích độ phức tạp thông thường, số mũ trong \(n^a\) hoặc \((\log n)^b\) thường là hằng số. Đây là giả định cần nêu rõ khi so sánh các hàm.

### 1.2. Cơ số logarit không làm thay đổi thứ bậc

Với hai cơ số cố định \(a,b>1\):

\[
\log_a n=\frac{\log_b n}{\log_b a}
\]

Hệ số \(1/\log_b a\) là hằng số dương. Do đó, thay đổi cơ số logarit chỉ nhân hàm với một hằng số, không làm thay đổi bậc tiệm cận.

Vì vậy, khi so sánh tốc độ tăng trưởng, ta thường dùng \(\ln n\), \(\log_2 n\) hoặc \(\log_{10}n\) tùy sự thuận tiện. Điều quan trọng là cơ số phải là hằng số lớn hơn 1.

## 2. Định lý: lũy thừa logarit nhỏ hơn mọi lũy thừa dương của n

**Định lý.** Với mọi hằng số \(k>0\) và \(\varepsilon>0\):

\[
(\log n)^k=o(n^\varepsilon)
\]

Kết luận tương đương:

\[
\lim_{n\to\infty}\frac{(\log n)^k}{n^\varepsilon}=0
\]

Ta có thể chứng minh bằng cách đổi biến để chuyển logarit thành biến tuyến tính và lũy thừa của \(n\) thành hàm mũ.

### 2.1. Chứng minh bằng phép đổi biến

Chọn logarit tự nhiên để đơn giản. Đặt:

\[
x=\ln n
\]

Khi \(n\to\infty\), ta cũng có \(x\to\infty\), và:

\[
n^\varepsilon=e^{\varepsilon\ln n}=e^{\varepsilon x}
\]

Tỷ số cần xét trở thành:

\[
\frac{(\ln n)^k}{n^\varepsilon}
=
\frac{x^k}{e^{\varepsilon x}}
\]

Ta cần chứng minh biểu thức này tiến về 0.

Chọn một số nguyên \(m>k\). Từ khai triển chuỗi của hàm mũ, với \(x>0\):

\[
e^{\varepsilon x}
=
1+\varepsilon x+\frac{(\varepsilon x)^2}{2!}+\cdots
+\frac{(\varepsilon x)^m}{m!}+\cdots
\]

Mọi số hạng đều không âm, nên:

\[
e^{\varepsilon x}\geq \frac{(\varepsilon x)^m}{m!}
\]

Suy ra:

\[
0\leq \frac{x^k}{e^{\varepsilon x}}
\leq
\frac{m!}{\varepsilon^m x^{m-k}}
\]

Vì \(m-k>0\), khi \(x\to\infty\), mẫu số \(x^{m-k}\) tăng không giới hạn. Do đó:

\[
\lim_{x\to\infty}\frac{m!}{\varepsilon^m x^{m-k}}=0
\]

Theo định lý kẹp:

\[
\lim_{n\to\infty}\frac{(\ln n)^k}{n^\varepsilon}=0
\]

Logarit với cơ số bất kỳ lớn hơn 1 chỉ khác \(\ln n\) bởi một hệ số hằng số. Vì vậy, kết luận đúng với mọi cơ số logarit cố định lớn hơn 1.

### 2.2. Ý nghĩa của chứng minh

Chứng minh không dựa vào việc thử một số giá trị lớn của \(n\). Nó cho thấy tỷ số tiến về 0 theo định nghĩa giới hạn.

Ta có thể diễn đạt kết quả như sau: với bất kỳ hằng số \(M>0\), tồn tại một ngưỡng \(n_0\) sao cho:

\[
(\log n)^k \leq M n^\varepsilon
\]

với mọi \(n\geq n_0\). Thậm chí, vì tỷ số tiến về 0, ta có thể chọn hệ số ở vế phải nhỏ tùy ý bằng cách tăng ngưỡng đủ lớn.

Đây là lý do một lũy thừa dương dù nhỏ của \(n\) vẫn cuối cùng vượt mọi lũy thừa logarit cố định.

## 3. Hệ quả: lũy thừa của n lớn hơn lũy thừa logarit

Từ định lý trên, với \(a>0\) và \(k>0\):

\[
(\log n)^k=o(n^a)
\]

Tương đương:

\[
n^a=\omega((\log n)^k)
\]

Trong đó \(\omega\) là quan hệ đối ngẫu với \(o\): \(n^a\) lớn hơn \((\log n)^k\) theo tỷ số tiến đến vô hạn.

Ví dụ:

\[
\log^5 n=o(n^{1/3})
\]

\[
(\log n)^{100}=o(n^{0.01})
\]

\[
(\log n)^2=o(\sqrt n)
\]

Các số mũ logarit có thể lớn, còn số mũ của \(n\) có thể rất nhỏ; nếu tất cả đều là hằng số dương, lũy thừa của \(n\) vẫn thắng về lâu dài.

### 3.1. So sánh trực tiếp bằng tỷ số

Để so sánh \((\log n)^k\) với \(n^a\), ta xét:

\[
R(n)=\frac{(\log n)^k}{n^a}
\]

Nếu \(R(n)\to 0\), thì \((\log n)^k=o(n^a)\). Nếu tỷ số tiến đến vô hạn, chiều so sánh ngược lại. Nếu tỷ số tiến đến một hằng số dương hữu hạn, hai hàm có cùng bậc.

Ví dụ:

\[
\frac{(\log n)^4}{n^{1/2}}\to 0
\]

nên \((\log n)^4=o(n^{1/2})\).

Ngược lại:

\[
\frac{n^{1/2}}{(\log n)^4}\to\infty
\]

nên \(n^{1/2}\) tăng nhanh hơn \((\log n)^4\).

### 3.2. Trường hợp số mũ bằng 0

Nếu \(k=0\), ta có \((\log n)^0=1\) với \(n>1\). Khi đó:

\[
1=o(n^\varepsilon)
\]

với mọi \(\varepsilon>0\). Kết luận vẫn đúng.

Nếu \(\varepsilon=0\), định lý không còn đúng với \(k>0\), vì \((\log n)^k\) tăng không giới hạn và không phải \(o(1)\). Do đó điều kiện \(\varepsilon>0\) là thiết yếu.

## 4. So sánh n^a(log n)^b với n^c

Trong phân tích thuật toán, ta thường gặp hàm kết hợp một lũy thừa của \(n\) với một hệ số logarit:

\[
f(n)=n^a(\log n)^b
\]

Giả sử \(a,c\) là các hằng số thực và \(b\geq 0\) là hằng số. Ta muốn so sánh \(f(n)\) với \(n^c\).

Chia hai hàm:

\[
\frac{n^a(\log n)^b}{n^c}
=
\frac{(\log n)^b}{n^{c-a}}
\]

Có ba trường hợp chính.

### 4.1. Trường hợp a nhỏ hơn c

Nếu \(a<c\), đặt \(\varepsilon=c-a>0\). Theo định lý ở trên:

\[
(\log n)^b=o(n^{c-a})
\]

Do đó:

\[
\frac{n^a(\log n)^b}{n^c}\to 0
\]

Suy ra:

\[
n^a(\log n)^b=o(n^c)
\]

Vậy chênh lệch dương giữa hai số mũ của \(n\) đủ để lũy thừa \(n^c\) thắng mọi hệ số logarit có số mũ cố định.

**Ví dụ:**

\[
n^{1/3}(\log n)^7=o(n^{1/2})
\]

Vì \(1/2-1/3=1/6>0\), và:

\[
(\log n)^7=o(n^{1/6})
\]

Tương tự:

\[
n^2(\log n)^{100}=o(n^3)
\]

Dù số mũ logarit là 100, khoảng cách một đơn vị giữa số mũ của \(n\) vẫn đủ để \(n^3\) tăng nhanh hơn.

### 4.2. Trường hợp a bằng c

Nếu \(a=c\), tỷ số là:

\[
\frac{n^a(\log n)^b}{n^a}=(\log n)^b
\]

- Nếu \(b=0\), hai hàm bằng nhau theo biểu thức và có cùng bậc.
- Nếu \(b>0\), tỷ số tăng không giới hạn; hàm \(n^a(\log n)^b\) lớn hơn \(n^a\) theo nghĩa tiệm cận.
- Nếu chỉ xét \(b\geq0\), không có trường hợp hệ số logarit làm hàm nhỏ đi.

Ví dụ:

\[
n^2\log n=\omega(n^2)
\]

nhưng:

\[
n^2\log n=o(n^{2.1})
\]

Do đó, thêm một hệ số logarit làm hàm lớn hơn \(n^2\), nhưng vẫn nhỏ hơn mọi lũy thừa \(n^{2+\varepsilon}\) với \(\varepsilon>0\) cố định.

### 4.3. Trường hợp a lớn hơn c

Nếu \(a>c\), tỷ số có dạng:

\[
n^{a-c}(\log n)^b
\]

Với \(a-c>0\), thành phần \(n^{a-c}\) tăng không giới hạn. Khi \(b\geq0\), hệ số logarit không làm tỷ số nhỏ đi. Vì vậy:

\[
n^a(\log n)^b=\omega(n^c)
\]

Ví dụ:

\[
n^3\log n=\omega(n^2)
\]

vì tỷ số bằng \(n\log n\), tiến đến vô hạn.

### 4.4. Bảng quyết định

| Quan hệ giữa a và c | Kết luận với \(b\geq0\) |
|---|---|
| \(a<c\) | \(n^a(\log n)^b=o(n^c)\) |
| \(a=c,\ b=0\) | \(n^a(\log n)^b=\Theta(n^c)\) |
| \(a=c,\ b>0\) | \(n^a(\log n)^b=\omega(n^c)\) |
| \(a>c\) | \(n^a(\log n)^b=\omega(n^c)\) |

Bảng này là một quy tắc hữu ích khi so sánh các biểu thức thời gian. Trước hết so sánh số mũ của \(n\); chỉ khi các số mũ bằng nhau mới cần xét số mũ logarit.

## 5. So sánh các lũy thừa logarit với nhau

Nếu hai hàm đều là lũy thừa của logarit:

\[
f(n)=(\log n)^p,\qquad g(n)=(\log n)^q
\]

thì:

\[
\frac{f(n)}{g(n)}=(\log n)^{p-q}
\]

Với \(p,q\) là hằng số không âm:

- Nếu \(p<q\), thì \(f(n)=o(g(n))\).
- Nếu \(p=q\), hai hàm có cùng bậc.
- Nếu \(p>q\), thì \(f(n)=\omega(g(n))\).

Ví dụ:

\[
\log^2 n=o(\log^5 n)
\]

và:

\[
\log^5 n=o(n^{0.01})
\]

Kết hợp hai quan hệ:

\[
\log^2 n=o(\log^5 n)=o(n^{0.01})
\]

Cách viết chính xác hơn là cả hai tỷ số \(\log^2 n/\log^5 n\) và \(\log^5 n/n^{0.01}\) đều tiến về 0; từ đó suy ra \(\log^2 n=o(n^{0.01})\).

## 6. Thứ bậc tăng trưởng thường gặp

Các kết quả trên tạo thành một thứ bậc hữu ích. Chọn các hằng số \(k>1\), \(b>0\), \(0<\varepsilon<a<c\) và \(d>1\). Khi đó, một chuỗi thứ bậc điển hình là:

\[
1 \prec \log n \prec (\log n)^k \prec n^\varepsilon
\prec n^a \prec n^a(\log n)^b \prec n^c \prec d^n
\]

Các điều kiện đã nêu bảo đảm từng quan hệ trong chuỗi: \(k>1\) cho \(\log n\prec(\log n)^k\), \(0<\varepsilon<a\) cho \(n^\varepsilon\prec n^a\), \(b>0\) cho \(n^a\prec n^a(\log n)^b\), và \(a<c\) cho \(n^a(\log n)^b\prec n^c\). Cuối cùng, hàm mũ \(d^n\) với \(d>1\) tăng nhanh hơn mọi lũy thừa cố định của \(n\). Ký hiệu \(\prec\) ở đây biểu thị quan hệ \(o\), không phải một so sánh giá trị tại mọi kích thước nhỏ.

Một dạng tóm tắt thường dùng:

- Lũy thừa logarit: \((\log n)^k\).
- Lũy thừa dương của \(n\): \(n^\varepsilon\).
- Đa thức có hệ số logarit: \(n^a(\log n)^b\).
- Hàm mũ: \(c^n\), với \(c>1\) cố định.

Trong nhóm hàm này, mọi lũy thừa logarit cố định đều nhỏ hơn mọi lũy thừa dương cố định của \(n\). Các lũy thừa của \(n\) được so sánh bằng số mũ; nếu cùng số mũ thì hệ số logarit mới quyết định thứ tự.

### 6.1. Lũy thừa của n cũng nhỏ hơn hàm mũ

Mặc dù chủ đề chính là so sánh logarit với lũy thừa của \(n\), ta có thể mở rộng thứ bậc:

\[
n^a(\log n)^b=o(c^n)
\]

với \(a,b\) cố định và \(c>1\). Ý tưởng chứng minh tương tự: hàm mũ tăng nhanh hơn mọi đa thức. Điều này giải thích vì sao thuật toán có thời gian \(2^n\) cuối cùng tăng nhanh hơn thuật toán đa thức, dù với một số kích thước nhỏ, hằng số thực tế có thể khiến kết quả đo khác trực giác.

## 7. Ví dụ phân tích độ phức tạp

### 7.1. So sánh hai thuật toán có thêm hệ số logarit

Giả sử thuật toán A có thời gian:

\[
T_A(n)=n^2\log n
\]

và thuật toán B có thời gian:

\[
T_B(n)=n^{2.1}
\]

Ta xét tỷ số:

\[
\frac{T_A(n)}{T_B(n)}
=
\frac{\log n}{n^{0.1}}
\]

Theo định lý lũy thừa logarit nhỏ hơn lũy thừa dương của \(n\), tỷ số tiến về 0. Vì vậy:

\[
T_A(n)=o(T_B(n))
\]

Dù A có thêm hệ số logarit, nó tăng chậm hơn \(n^{2.1}\) về lâu dài.

### 7.2. So sánh n log n với n mũ 1.01

Xét:

\[
T_1(n)=n\log n,\qquad T_2(n)=n^{1.01}
\]

Tỷ số:

\[
\frac{T_1(n)}{T_2(n)}
=
\frac{\log n}{n^{0.01}}
\to0
\]

Suy ra \(n\log n=o(n^{1.01})\). Khoảng cách số mũ chỉ 0.01 nhưng vẫn thắng hệ số logarit khi \(n\) đủ lớn.

### 7.3. So sánh n² với n² log³ n

Xét:

\[
T_1(n)=n^2,\qquad T_2(n)=n^2\log^3 n
\]

Tỷ số \(T_2/T_1=\log^3 n\) tiến đến vô hạn. Do đó:

\[
n^2=o(n^2\log^3 n)
\]

Hai thuật toán cùng có phần \(n^2\), nhưng hệ số logarit tạo ra khác biệt tiệm cận.

### 7.4. So sánh n⁵ với n² log¹⁰⁰ n

Tỷ số:

\[
\frac{n^2\log^{100}n}{n^5}
=
\frac{\log^{100}n}{n^3}
\to0
\]

Suy ra:

\[
n^2\log^{100}n=o(n^5)
\]

Đây là ví dụ cho thấy không nên nhìn số mũ 100 của logarit rồi kết luận hàm lớn hơn \(n^5\). Cần so sánh phần mũ của \(n\) trước.

### 7.5. So sánh bộ nhớ

Giả sử thuật toán A dùng bộ nhớ phụ trợ \(S_A(n)=O((\log n)^2)\), còn thuật toán B dùng \(S_B(n)=O(n^{0.1})\). Khi \(n\) đủ lớn, \((\log n)^2=o(n^{0.1})\). Vì vậy, cận bộ nhớ của A tăng chậm hơn cận bộ nhớ của B.

Điều này không tự động có nghĩa A luôn dùng ít byte hơn trên mọi đầu vào thực tế. Hằng số, cách cài đặt và dữ liệu phụ trợ có thể ảnh hưởng ở kích thước hữu hạn. Kết luận chỉ mô tả xu hướng tiệm cận.

## 8. Hệ số logarit trong thuật toán và ký pháp tiệm cận

Một hệ số logarit thường xuất hiện khi thuật toán thực hiện một thao tác trên mỗi mức của cây cân bằng, chia đôi dữ liệu hoặc tìm kiếm trên cấu trúc có chiều cao logarit.

Ví dụ:

- Duyệt \(n\) phần tử, mỗi phần tử cần tìm kiếm nhị phân: \(O(n\log n)\).
- Một thuật toán xử lý \(n\) phần tử qua \(O(\log n)\) vòng: \(O(n\log n)\), nếu mỗi vòng có chi phí \(O(n)\).
- Cấu trúc cây cân bằng có chiều cao \(O(\log n)\), nên thao tác đi từ gốc đến lá có thể có chi phí \(O(\log n)\).

Khi so sánh \(n\log n\) với \(n^{1+\varepsilon}\), ta biết \(n\log n=o(n^{1+\varepsilon})\) với mọi \(\varepsilon>0\) cố định. Kết luận này giúp so sánh một thuật toán gần tuyến tính với các thuật toán có số mũ lớn hơn 1 một chút.

### 8.1. Không được bỏ hệ số logarit một cách tùy tiện

Từ \(n\log n\), không thể kết luận \(\Theta(n)\). Ta có:

\[
n=o(n\log n)
\]

vì tỷ số \((n\log n)/n=\log n\) tăng không bị chặn.

Tuy nhiên, ta có thể nói:

\[
n\log n=O(n^{1+\varepsilon})
\]

với mọi \(\varepsilon>0\) cố định. Điều này cho thấy hệ số logarit có thể được hấp thụ vào một lũy thừa dương nhỏ của \(n\), nhưng không thể bỏ đi khi muốn có cận chặt.

### 8.2. Polylogarithmic và polynomial

Một hàm được gọi là polylogarithmic nếu có dạng \((\log n)^k\) hoặc bị chặn bởi một lũy thừa logarit cố định. Một hàm polynomial thường có dạng \(n^a\) với số mũ cố định.

Các thuật toán có thời gian polylogarithmic thường có tốc độ tăng rất chậm theo kích thước đầu vào. Tuy nhiên, cần xem xét công việc mà thuật toán thực sự phải làm. Một thuật toán đọc toàn bộ mảng n phần tử không thể có thời gian nhỏ hơn \(\Omega(n)\) trong mô hình phải đọc từng phần tử, dù một bước tính toán trên chỉ số có thể là \(O(\log n)\).

Do đó, phân loại tăng trưởng phải đi cùng mô hình đầu vào và yêu cầu đầu ra.

## 9. Kích thước hữu hạn và crossover

Định lý tiệm cận mô tả điều xảy ra khi \(n\) đủ lớn. Nó không đảm bảo hàm có tốc độ tăng chậm hơn sẽ có giá trị nhỏ hơn ở mọi kích thước thực tế.

Ví dụ, \((\log n)^{100}\) cuối cùng nhỏ hơn \(n^{0.01}\), nhưng ngưỡng mà điều đó bắt đầu đúng có thể rất lớn. Trước ngưỡng ấy, lũy thừa logarit có thể có giá trị lớn hơn.

Khi so sánh hai thuật toán triển khai thực tế, cần cân nhắc:

- Kích thước đầu vào thường gặp.
- Hằng số ẩn trong ký hiệu O.
- Chi phí khởi tạo và cấp phát bộ nhớ.
- Hiệu ứng bộ nhớ đệm và truy cập dữ liệu.
- Chi phí I/O và giao tiếp.
- Phân phối đầu vào và trường hợp xấu nhất cần bảo đảm.

Phân tích tiệm cận cho biết xu hướng dài hạn; đo thực nghiệm cho biết điểm giao nhau và hành vi trên phần cứng cụ thể. Hai cách đánh giá bổ sung cho nhau.

### 9.1. Ví dụ về crossover

Giả sử:

\[
T_A(n)=100n\log n,\qquad T_B(n)=n^{1.2}
\]

Về tiệm cận, \(n\log n=o(n^{1.2})\), nên nếu bỏ qua các hằng số, A tăng chậm hơn B. Nhưng hệ số 100 có thể khiến A chậm hơn B trong một khoảng đầu vào. Chỉ từ ký hiệu tiệm cận không thể xác định chính xác kích thước mà hai thời gian bằng nhau.

Muốn tìm điểm giao nhau, ta cần giải hoặc ước lượng:

\[
100n\log n=n^{1.2}
\]

và tốt hơn nữa là đo trên môi trường thực tế nếu đây là quyết định triển khai.

## 10. Các lỗi thường gặp khi so sánh

**Nhìn số mũ logarit mà bỏ qua số mũ của n.** \(n^2\log^{100}n\) vẫn nhỏ hơn \(n^3\) về lâu dài. Số mũ của \(n\) cần được so sánh trước.

**Cho rằng logarit là hằng số.** \(\log n\) tăng không giới hạn. Nó tăng chậm, nhưng không phải \(O(1)\).

**Cho rằng mọi lũy thừa logarit đều nhỏ hơn mọi hàm tăng.** Kết luận chỉ đúng với mọi lũy thừa dương cố định của \(n\), không đúng với hàm tùy ý. Ví dụ \(\log n\) không nhỏ hơn \(\log\log n\) theo mọi cách so sánh, và một hàm có thể tăng chậm hơn logarit.

**Quên điều kiện số mũ cố định.** Nếu số mũ phụ thuộc vào \(n\), cần phân tích lại thay vì dùng định lý trực tiếp.

**Bỏ hệ số logarit khi cần cận chặt.** \(n\log n\) không phải \(\Theta(n)\), dù nó là \(O(n^{1+\varepsilon})\) với mọi \(\varepsilon>0\).

**Nhầm cơ số logarit.** Đổi cơ số logarit cố định chỉ tạo ra hệ số hằng số; không làm thay đổi thứ bậc.

**Dùng kết luận tiệm cận để khẳng định tốc độ thực tế ở mọi kích thước.** Hằng số và crossover có thể làm thứ tự thực nghiệm khác nhau trong miền đầu vào hữu hạn.

**Bỏ qua mô hình tính toán.** Nếu thuật toán phải đọc toàn bộ đầu vào hoặc xuất nhiều dữ liệu, chi phí đọc và ghi có thể đặt ra cận dưới lớn hơn một biểu thức polylogarithmic.

## 11. Quy trình so sánh hai hàm tăng trưởng

Khi cần so sánh hai biểu thức có logarit và lũy thừa của \(n\), có thể làm theo các bước:

1. **Viết rõ dạng hàm.** Tách phần lũy thừa của \(n\) và phần logarit.
2. **Xác nhận các số mũ là hằng số.** Nếu chúng phụ thuộc \(n\), cần phân tích riêng.
3. **So sánh số mũ của \(n\).** Nếu khác nhau, lấy hiệu hai số mũ để tạo một lũy thừa dương.
4. **Dùng định lý logarit nhỏ hơn lũy thừa.** Với mọi \(\varepsilon>0\), \((\log n)^k=o(n^\varepsilon)\).
5. **Nếu số mũ của n bằng nhau, so sánh số mũ logarit.**
6. **Dùng tỷ số để xác nhận chiều quan hệ.** Xét \(f(n)/g(n)\) và giới hạn của nó.
7. **Viết kết luận đúng mức.** Phân biệt O, Ω, Θ, o và \(\omega\).
8. **Nếu mục tiêu là triển khai, xem xét crossover và đo thực nghiệm.** Cận tiệm cận không thay thế số đo trên dữ liệu thực tế.

## 12. Bài tập tự kiểm tra

### Bài 1: So sánh logarit với lũy thừa

Chứng minh:

\[
(\log n)^4=o(n^{1/5})
\]

**Gợi ý:** Áp dụng định lý với \(k=4\) và \(\varepsilon=1/5\). Có thể đổi biến \(x=\ln n\) rồi dùng một số hạng bậc \(m>4\) trong khai triển hàm mũ.

### Bài 2: So sánh hai hàm có số mũ n khác nhau

So sánh:

\[
n^{2/3}(\log n)^8
\quad\text{và}\quad
n^{3/4}
\]

**Đáp án tham khảo:** Hiệu số mũ của \(n\) là \(3/4-2/3=1/12\). Vì \((\log n)^8=o(n^{1/12})\), nên:

\[
n^{2/3}(\log n)^8=o(n^{3/4})
\]

### Bài 3: So sánh khi số mũ n bằng nhau

So sánh \(n^3\log^2 n\) và \(n^3\log^5 n\).

**Đáp án tham khảo:** Tỷ số của hàm thứ nhất trên hàm thứ hai là \(1/\log^3 n\), tiến về 0. Do đó \(n^3\log^2 n=o(n^3\log^5 n)\).

### Bài 4: Hấp thụ hệ số logarit

Chứng minh:

\[
n^4(\log n)^{12}=O(n^{4.1})
\]

**Đáp án tham khảo:** Chia hai vế cần so sánh cho \(n^4\), ta cần chứng minh \((\log n)^{12}=O(n^{0.1})\). Định lý cho biết tỷ số \((\log n)^{12}/n^{0.1}\) tiến về 0, nên cận trên được thỏa mãn từ một ngưỡng đủ lớn.

### Bài 5: Bác bỏ một kết luận sai

Một người nói \(n\log n=\Theta(n)\) vì logarit tăng rất chậm. Hãy chỉ ra lỗi.

**Đáp án tham khảo:** Tỷ số \((n\log n)/n=\log n\) tiến đến vô hạn, nên không tồn tại cận trên hằng số của \(n\log n\) theo \(n\). Vì vậy \(n\log n\) không thuộc \(O(n)\), và càng không thể thuộc \(\Theta(n)\).

### Bài 6: So sánh với một số mũ nhỏ

So sánh \((\log n)^{50}\) với \(n^{0.001}\) khi \(n\) tiến đến vô hạn.

**Đáp án tham khảo:** Cả 50 và 0.001 đều là hằng số dương. Theo định lý, \((\log n)^{50}=o(n^{0.001})\). Ngưỡng để quan hệ thể hiện rõ có thể rất lớn, nhưng kết luận tiệm cận vẫn đúng.

### Bài 7: So sánh hai cận thời gian

Thuật toán A có \(T_A(n)=n\log^4 n\), thuật toán B có \(T_B(n)=n^{1.05}\). Thuật toán nào có tốc độ tăng tiệm cận nhỏ hơn?

**Đáp án tham khảo:** Tỷ số \(T_A/T_B=\log^4 n/n^{0.05}\) tiến về 0. Do đó \(T_A=o(T_B)\), nên A có tốc độ tăng tiệm cận nhỏ hơn.

## 13. Kết nối với phân tích thuật toán

Trong một bài phân tích thuật toán, ta thường thu được biểu thức thời gian hoặc bộ nhớ gồm nhiều thành phần. Chẳng hạn:

\[
T(n)=4n^2+3n\log^5 n+20(\log n)^8
\]

Số hạng \(n^2\) chi phối vì:

\[
n\log^5 n=o(n^2)
\]

và:

\[
(\log n)^8=o(n^2)
\]

Do đó:

\[
T(n)=\Theta(n^2)
\]

Lập luận này giúp đơn giản hóa biểu thức sau khi đã đếm hoặc ước lượng chi phí. Tuy nhiên, cần giữ lại các thành phần logarit khi chúng ảnh hưởng đến cận chặt hoặc khi so sánh hai thuật toán có cùng số mũ của \(n\).

Ví dụ, \(n\log n\) và \(n\log^2 n\) đều nhỏ hơn \(n^{1+\varepsilon}\) với mọi \(\varepsilon>0\), nhưng chúng không cùng bậc với nhau. Hệ số logarit vẫn có ý nghĩa khi hai phần đa thức trùng nhau.

Khi đánh giá giải pháp theo quy mô đầu vào, hãy kết hợp chứng minh tiệm cận với mô hình tài nguyên và đo thực nghiệm. Một cận \(O(n\log n)\) không nói trực tiếp thời gian chạy theo giây; chi phí truy cập bộ nhớ, I/O, hằng số và kích thước dữ liệu thực tế vẫn có thể quyết định lựa chọn.

## 14. Ghi nhớ

Với mọi \(k>0\) và \(\varepsilon>0\) cố định:

\[
(\log n)^k=o(n^\varepsilon)
\]

Đây là quy tắc cốt lõi để so sánh lũy thừa logarit với lũy thừa của \(n\). Khi so sánh \(n^a(\log n)^b\) với \(n^c\), hãy xét số mũ của \(n\) trước. Nếu \(a<c\), lũy thừa \(n^c\) thắng hệ số logarit; nếu \(a=c\), số mũ logarit quyết định; nếu \(a>c\), hàm có số mũ \(a\) lớn hơn về lâu dài.

Hãy nhớ rằng đây là kết luận tiệm cận với các số mũ cố định. Ở kích thước hữu hạn, hằng số và điểm crossover có thể làm kết quả đo khác trực giác. Dùng định lý để chứng minh thứ bậc tăng trưởng, rồi dùng phân tích mô hình và đo thực nghiệm để đánh giá hiệu quả trong môi trường cụ thể.
