# Dự đoán nghiệm và kiểm chứng bằng quy nạp

Một quan hệ truy hồi cho biết giá trị hiện tại phụ thuộc vào những giá trị trước hoặc vào các bài toán nhỏ hơn như thế nào. Tuy nhiên, dạng truy hồi thường chưa cho thấy rõ giá trị ở chỉ số lớn hoặc tốc độ tăng trưởng. Ta muốn chuyển từ quy tắc từng bước sang một công thức tường minh hoặc một cận dễ sử dụng hơn.

Một phương pháp cơ bản gồm hai giai đoạn: **dự đoán nghiệm** bằng quan sát, khai triển hoặc biến đổi; sau đó **kiểm chứng bằng quy nạp**. Hai giai đoạn có nhiệm vụ khác nhau. Dự đoán giúp tìm ứng viên, còn quy nạp chứng minh ứng viên thực sự đúng trên toàn bộ miền.

## 1. Cần biết gì trước khi đoán?

Xét truy hồi:

\[
a_0=3,
\qquad a_n=2a_{n-1}+1\quad(n\ge1).
\]

Một phát biểu đầy đủ cần có:

- Miền chỉ số, ở đây là \(n\in\mathbb N_0=\{0,1,2,\ldots\}\).
- Giá trị khởi đầu, ở đây là \(a_0=3\).
- Quy tắc áp dụng, ở đây cho mọi số nguyên \(n\ge1\).

Nếu bỏ giá trị khởi đầu, có nhiều dãy khác nhau thỏa mãn cùng quy tắc. Chẳng hạn, \(a_0=0\) và \(a_0=3\) tạo hai dãy khác nhau dù đều dùng bước \(a_n=2a_{n-1}+1\).

Đối với truy hồi nhiều bước như:

\[
a_n=a_{n-1}+a_{n-2}\quad(n\ge2),
\]

thường cần biết cả \(a_0\) và \(a_1\). Khi kiểm chứng nghiệm, phải kiểm tra đủ các điều kiện đầu đã xác định dãy.

## 2. Quan sát giá trị để hình thành giả thuyết

Với ví dụ trên:

| \(n\) | \(a_n\) | \(a_n+1\) |
|---:|---:|---:|
| 0 | 3 | 4 |
| 1 | 7 | 8 |
| 2 | 15 | 16 |
| 3 | 31 | 32 |
| 4 | 63 | 64 |

Cột \(a_n+1\) là các lũy thừa liên tiếp của `2`. Điều này gợi ý:

\[
a_n=4\cdot2^n-1=2^{n+2}-1.
\]

Đây mới là ứng viên. Một số giá trị đầu không thể loại trừ khả năng công thức sai ở một chỉ số lớn hơn.

### Những đại lượng nên thử quan sát

| Dấu hiệu trong dãy hoặc truy hồi | Thao tác gợi ý |
|---|---|
| Hiệu liên tiếp gần như hằng số | Xét \(a_n-a_{n-1}\), thử dạng tuyến tính |
| Hiệu tăng tuyến tính | Thử dạng bậc hai |
| Tỉ số liên tiếp gần như hằng số | Thử dạng hàm mũ |
| Nhân một hằng số rồi cộng một hằng số | Dịch dãy bằng cách cộng hoặc trừ một hằng số |
| Chia đôi kích thước ở mỗi bước | Xét chỉ số theo \(\log n\) hoặc đặt \(n=2^k\) |
| Mỗi mức cộng cùng một lượng sau chuẩn hóa | Chia cho hệ số tăng trưởng chính rồi lấy tổng |

Các dấu hiệu này không phải định lý tự động quyết định nghiệm. Chúng hướng dẫn việc tìm một ứng viên phù hợp với cấu trúc truy hồi.

## 3. Khai triển truy hồi để tìm dạng nghiệm

Từ:

\[
a_n=2a_{n-1}+1,
\]

thay tiếp \(a_{n-1}=2a_{n-2}+1\):

\[
a_n=2^2a_{n-2}+2+1.
\]

Thêm một bước:

\[
a_n=2^3a_{n-3}+2^2+2+1.
\]

Sau `k` bước, ta dự đoán dạng trung gian:

\[
a_n=2^ka_{n-k}+\sum_{j=0}^{k-1}2^j,
\qquad0\le k\le n.
\]

Cho `k = n`:

\[
a_n=2^na_0+\sum_{j=0}^{n-1}2^j.
\]

Vì \(a_0=3\) và tổng cấp số nhân bằng \(2^n-1\):

\[
a_n=3\cdot2^n+2^n-1=4\cdot2^n-1.
\]

Khai triển giúp tìm công thức và lý do xuất hiện của nó. Khi trình bày một lời giải, ta có thể chứng minh dạng khai triển theo `k`, hoặc kiểm chứng trực tiếp công thức cuối theo `n`.

Không nên dùng dấu “...” để che một bước chưa rõ số lần lặp hoặc chưa xác định điểm dừng.

## 4. Kiểm chứng nghiệm chính xác bằng quy nạp

Muốn chứng minh:

\[
a_n=4\cdot2^n-1\qquad(n\ge0),
\]

ta làm như sau.

### Cơ sở

Tại `n = 0`:

\[
4\cdot2^0-1=3=a_0.
\]

Ứng viên thỏa mãn điều kiện đầu.

### Bước quy nạp

Giả sử với một số nguyên \(n\ge0\):

\[
a_n=4\cdot2^n-1.
\]

Từ truy hồi:

\[
\begin{aligned}
a_{n+1}
&=2a_n+1\\
&=2(4\cdot2^n-1)+1\\
&=4\cdot2^{n+1}-1.
\end{aligned}
\]

Đây chính là công thức cần có tại `n + 1`. Suy ra công thức đúng với mọi \(n\ge0\).

### Vì sao đây là kiểm chứng nghiệm của truy hồi?

Truy hồi cùng điều kiện đầu xác định duy nhất dãy theo từng chỉ số. Ứng viên có cùng giá trị đầu và được giữ đúng qua mỗi bước chuyển, nên không thể khác dãy ban đầu ở bất kỳ chỉ số nào.

Lập luận này cũng có thể diễn đạt bằng phản chứng: nếu có chỉ số khác nhau đầu tiên, các giá trị trước đó bằng nhau và cùng một truy hồi phải tạo ra cùng giá trị tại chỉ số ấy, dẫn đến mâu thuẫn.

## 5. Tìm nghiệm bằng cách biến đổi đại lượng

Với:

\[
a_n=2a_{n-1}+1,
\]

cộng `1` hai vế:

\[
a_n+1=2(a_{n-1}+1).
\]

Đặt \(b_n=a_n+1\). Khi đó:

\[
b_0=4,
\qquad b_n=2b_{n-1}.
\]

Dãy `b` là cấp số nhân:

\[
b_n=4\cdot2^n,
\]

nên \(a_n=b_n-1=4\cdot2^n-1\).

Đây là ví dụ của việc chọn một đại lượng mới để làm truy hồi đơn giản hơn. Sau biến đổi, vẫn cần theo dõi điều kiện đầu: bỏ qua việc \(b_0=a_0+1\) có thể làm sai hệ số của nghiệm.

### Khái quát cho truy hồi tuyến tính một bước

Nếu:

\[
a_n=r a_{n-1}+b,
\]

với \(r\ne1\), ta tìm một hằng số `s` thỏa mãn:

\[
s=rs+b.
\]

Khi đó \(s=b/(1-r)\), và:

\[
a_n-s=r(a_{n-1}-s).
\]

Dạng này gợi ý:

\[
a_n=s+(a_0-s)r^n.
\]

Để tránh trường hợp ký hiệu \(0^0\), có thể phát biểu công thức này cho \(n\ge1\), còn \(a_0\) dùng trực tiếp giá trị ban đầu; nếu \(r\ne0\), công thức cũng dùng được tại `n = 0` theo định nghĩa lũy thừa thông thường.

Riêng khi \(r=1\), quy tắc trở thành \(a_n=a_{n-1}+b\), nên ứng viên phù hợp là:

\[
a_n=a_0+nb.
\]

Việc tách `r = 1` là cần thiết vì công thức cho `s` có mẫu \(1-r\).

## 6. Dự đoán đa thức từ phần tăng thêm

Xét:

\[
a_0=0,
\qquad a_n=a_{n-1}+2n-1\quad(n\ge1).
\]

Phần tăng thêm là các số lẻ:

\[
1,3,5,7,\ldots
\]

Các giá trị đầu của dãy là:

\[
0,1,4,9,16,\ldots
\]

Ta đoán \(a_n=n^2\).

### Kiểm chứng

Cơ sở: \(a_0=0=0^2\).

Giả sử \(a_n=n^2\). Khi đó:

\[
a_{n+1}=a_n+2(n+1)-1
=n^2+2n+1=(n+1)^2.
\]

Vậy \(a_n=n^2\) với mọi \(n\ge0\).

### Kiểm tra ứng viên bằng hiệu

Với một truy hồi dạng:

\[
a_n=a_{n-1}+h(n),
\]

ứng viên \(F(n)\) phải thỏa mãn:

\[
F(0)=a_0,
\qquad F(n)-F(n-1)=h(n)\quad(n\ge1).
\]

Đây là cách kiểm chứng ngắn gọn: cùng giá trị đầu và cùng phần tăng thì tạo ra cùng một dãy.

Nếu hiệu của ứng viên không khớp `h(n)`, không cần tiếp tục thử nhiều giá trị để biết ứng viên không thể là nghiệm tổng quát.

## 7. Đoán cận tăng trưởng thay vì công thức chính xác

Trong phân tích thuật toán, ta thường chỉ cần một cận như \(O(n)\), \(O(n\log n)\) hoặc \(\Theta(n^2)\). Khi đó giả thuyết quy nạp là một bất đẳng thức, không phải một đẳng thức.

Xét:

\[
T(1)=d,
\qquad T(n)=T(n-1)+n\quad(n\ge2),
\]

với hằng số \(d>0\).

Khai triển gợi ý tổng các số từ `2` đến `n`, nên ta đoán \(T(n)=O(n^2)\).

### Chọn một mệnh đề đủ cụ thể

Không nên chỉ giả sử “\(T(n)=O(n^2)\)” rồi biến đổi ký hiệu một cách mơ hồ. Hãy đặt mệnh đề:

\[
T(n)\le Cn^2
\]

với một hằng số `C` sẽ được chọn để xử lý cả cơ sở và bước chuyển.

Cơ sở `n = 1` yêu cầu \(d\le C\).

Giả sử \(T(n)\le Cn^2\). Khi đó:

\[
T(n+1)\le Cn^2+n+1.
\]

Để suy ra \(T(n+1)\le C(n+1)^2\), chỉ cần:

\[
n+1\le C(2n+1).
\]

Với \(n\ge1\), điều này đúng nếu \(C\ge1\). Vì vậy chọn:

\[
C=\max(d,1)
\]

sẽ làm cả cơ sở và bước quy nạp hợp lệ.

Kết luận \(T(n)=O(n^2)\). Muốn kết luận \(\Theta(n^2)\), cần thêm cận dưới; chẳng hạn khai triển cho:

\[
T(n)=d+\sum_{k=2}^{n}k,
\]

và tổng này có cận dưới bậc hai khi `n` đủ lớn.

## 8. Đoán sai cũng cung cấp thông tin

Xét truy hồi trên các kích thước là lũy thừa của `2`:

\[
T(1)=d,
\qquad T(n)=2T(n/2)+n\quad(n=2^k,\ k\ge1),
\]

với \(d>0\).

Ta thử đoán \(T(n)\le Cn\). Dùng giả thiết cho `n/2`:

\[
T(n)\le2C(n/2)+n=Cn+n.
\]

Biểu thức này không nằm dưới `Cn`. Hạng cộng `n` không có phần chênh lệch nào trong giả thuyết để hấp thụ.

Một bước chứng minh không khép lại chưa tự nó chứng minh dự đoán sai; có thể ta đã chặn quá thô hoặc chọn mệnh đề quy nạp chưa phù hợp. Nhưng ở đây nó gợi ý cần thêm một thừa số tăng theo số mức chia đôi.

### Chuẩn hóa để tìm dự đoán mới

Đặt:

\[
S_k=T(2^k).
\]

Khi đó:

\[
S_0=d,
\qquad S_k=2S_{k-1}+2^k.
\]

Chia cho \(2^k\), đặt \(B_k=S_k/2^k\):

\[
B_k=B_{k-1}+1,
\qquad B_0=d.
\]

Ta đoán \(B_k=d+k\), nên:

\[
T(n)=n(d+\log_2 n).
\]

### Kiểm chứng trên miền đã cho

Tại `n = 1`, công thức cho \(T(1)=d\).

Giả sử công thức đúng tại `n/2`, với `n` là lũy thừa của `2` lớn hơn `1`:

\[
\begin{aligned}
T(n)
&=2\left[\frac n2\left(d+\log_2\frac n2\right)\right]+n\\
&=n(d+\log_2 n-1)+n\\
&=n(d+\log_2 n).
\end{aligned}
\]

Vậy nghiệm đúng trên các kích thước \(n=2^k\), và có bậc \(\Theta(n\log n)\) khi `n` tăng qua miền đó.

Kết quả này cũng xác nhận dự đoán tuyến tính ban đầu sai: \(T(n)/n=d+\log_2 n\) tăng không bị chặn.

### Không tự động mở rộng miền

Ta chưa chứng minh công thức chính xác cho mọi số nguyên dương. Nếu thuật toán chia một kích thước lẻ thành hai phần có sàn và trần, truy hồi phải mô tả các kích thước ấy. Có thể bậc tăng trưởng vẫn giữ nguyên, nhưng cần thêm lập luận chứ không chỉ bỏ điều kiện “lũy thừa của `2`”.

## 9. Khi nào cần quy nạp mạnh?

Quy nạp thường giả sử tính chất ở chỉ số `n` để chứng minh ở `n + 1`. Quy nạp mạnh cho phép giả sử tính chất đúng ở mọi chỉ số nhỏ hơn chỉ số đang xét.

Với truy hồi phụ thuộc \(n-1\), quy nạp thường thường đủ. Với truy hồi phụ thuộc nhiều chỉ số hoặc kích thước như \(\lfloor n/2\rfloor\), quy nạp mạnh giúp trình bày giả thiết trực tiếp hơn.

### Ví dụ: một truy hồi chia đôi có lấy phần nguyên

Cho:

\[
a_0=0,
\qquad a_n=a_{\lfloor n/2\rfloor}+1\quad(n\ge1).
\]

Các giá trị đầu:

\[
a_1=1,\quad a_2=a_3=2,\quad
 a_4=a_5=a_6=a_7=3.
\]

Ta dự đoán:

\[
a_n=\lfloor\log_2 n\rfloor+1\qquad(n\ge1),
\]

và vẫn giữ riêng \(a_0=0\).

Cơ sở `n = 1`: \(a_1=a_0+1=1\), khớp công thức.

Với \(n\ge2\), giả sử công thức đúng cho mọi số nguyên dương nhỏ hơn `n`. Đặt:

\[
k=\lfloor\log_2 n\rfloor,
\qquad 2^k\le n<2^{k+1}.
\]

Khi đó:

\[
2^{k-1}\le\lfloor n/2\rfloor<2^k,
\]

nên:

\[
\left\lfloor\log_2\lfloor n/2\rfloor\right\rfloor=k-1.
\]

Do \(1\le\lfloor n/2\rfloor<n\), áp dụng giả thiết quy nạp mạnh:

\[
a_n=a_{\lfloor n/2\rfloor}+1
=((k-1)+1)+1=k+1.
\]

Đó là công thức cần chứng minh. Việc tách riêng `n = 1` tránh áp dụng công thức logarit cho đối số `0`.

## 10. Những lỗi thường gặp khi kiểm chứng

### Chỉ kiểm tra vài số hạng

Một công thức khớp `5` hay `100` giá trị đầu vẫn có thể sai về sau. Cần chứng minh rằng truy hồi bảo toàn công thức trên toàn bộ miền.

### Bỏ điều kiện đầu

Cùng một quy tắc \(a_n=2a_{n-1}+1\) có họ nghiệm phụ thuộc \(a_0\). Kiểm tra quy tắc mà không kiểm tra cơ sở có thể xác nhận nhầm một dãy khác.

### Giả sử điều cần chứng minh

Trong bước chứng minh ở `n + 1`, chỉ được dùng giả thiết hợp lệ ở các chỉ số đã cho phép, không được thay ngay \(a_{n+1}\) bằng công thức đích rồi coi đó là đẳng thức đã biết.

### Chọn hằng số phụ thuộc n

Muốn chứng minh \(T(n)\le Cn^2\), `C` phải cố định. Không được chọn lại `C` ở từng bước hoặc đặt \(C=n\).

### Quên cơ sở khi tăng sức mạnh giả thuyết

Một bất đẳng thức mạnh hơn có thể thuận lợi cho bước chuyển nhưng lại sai ở chỉ số đầu. Sau khi sửa giả thuyết, phải kiểm tra lại đủ các cơ sở cần thiết.

### Dùng giả thiết ở ngoài miền

Nếu giả thiết chỉ có cho các kích thước là lũy thừa của `2`, không thể áp dụng nó cho một kích thước tùy ý. Nếu giả thiết chỉ có cho chỉ số dương, không thể thay đối số `0` vào công thức logarit.

### Coi thất bại của một cách chặn là phản ví dụ

Từ việc suy ra một cận trên quá lớn không thể kết luận ngay ứng viên sai. Cần phân biệt “chưa chứng minh được bằng bất đẳng thức này” với “đã tìm được giá trị vi phạm”. Phân tích lại phép chặn hoặc tìm nghiệm chính xác sẽ giúp quyết định.

## 11. Quy trình thực hành

1. **Viết đủ truy hồi:** miền, điều kiện đầu và phạm vi áp dụng.
2. **Tính một số giá trị nhỏ:** dùng để phát hiện dạng và kiểm tra chỉ số.
3. **Khai triển hoặc biến đổi:** xác định số mức, phần cộng thêm và điểm dừng.
4. **Phát biểu ứng viên rõ ràng:** công thức chính xác hay bất đẳng thức với hằng số?
5. **Chọn dạng quy nạp:** thường, mạnh hoặc theo chỉ số mới như \(k=\log_2 n\).
6. **Kiểm tra cơ sở:** đủ số điều kiện đầu và đúng miền.
7. **Thay ứng viên vào truy hồi:** chỉ dùng giả thiết tại các đầu vào nhỏ hơn được phép.
8. **Khép bước chuyển:** đưa kết quả đúng về dạng đích, với các hằng số cố định.
9. **Kết luận đúng phạm vi:** phân biệt nghiệm chính xác, cận trên và cận chặt.

Khi dự đoán thay đổi, hãy quay lại phát biểu mệnh đề và điều kiện đầu. Không chỉ sửa vài dòng ở giữa chứng minh rồi giữ nguyên một kết luận không còn phù hợp.

## 12. Bài tập tự luyện

### Bài 1: truy hồi cộng hằng số

Cho \(a_0=5\), \(a_n=a_{n-1}+3\) với \(n\ge1\). Hãy đoán công thức tường minh và chứng minh bằng quy nạp.

**Gợi ý:** theo dõi số lần đã cộng thêm `3`.

### Bài 2: dịch dãy

Cho \(a_0=2\), \(a_n=3a_{n-1}+2\) với \(n\ge1\). Hãy thử xét \(a_n+1\), tìm ứng viên và kiểm chứng đủ cơ sở lẫn bước chuyển.

### Bài 3: số gia gợi ý bình phương

Cho \(a_0=0\), \(a_n=a_{n-1}+2n\). Hãy đoán một đa thức bậc hai, rồi kiểm tra hiệu giữa hai giá trị liên tiếp của đa thức đó.

### Bài 4: cận trên chưa phải cận chặt

Với \(T(1)=1\), \(T(n)=T(n-1)+n\), một bạn chứng minh \(T(n)\le n^2\). Đã đủ kết luận \(T(n)=\Theta(n^2)\) chưa? Hãy bổ sung phần còn thiếu.

### Bài 5: kiểm tra miền chia đôi

Với \(a_0=0\), \(a_n=a_{\lfloor n/2\rfloor}+1\), vì sao công thức \(a_n=\log_2 n+1\) chỉ đúng tại một số kích thước, còn công thức có dấu phần nguyên mới phù hợp cho mọi số nguyên dương?

## 13. Điều cần nắm vững

Dự đoán nghiệm là bước sáng tạo dựa trên dữ liệu nhỏ, khai triển và cấu trúc của truy hồi. Kiểm chứng bằng quy nạp là bước lập luận bảo đảm ứng viên thỏa mãn điều kiện đầu và được duy trì qua mọi bước phụ thuộc.

Một lời giải đáng tin cậy phải nói rõ đang chứng minh công thức chính xác hay một cận tăng trưởng, dùng giả thiết ở đâu và kết luận trên miền nào. Chính sự rõ ràng đó cho phép chuyển một quan sát về dãy số thành bằng chứng về hành vi của thuật toán.