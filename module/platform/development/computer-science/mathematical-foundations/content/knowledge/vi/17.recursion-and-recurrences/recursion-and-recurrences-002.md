# Quan hệ truy hồi, điều kiện đầu và nghiệm

Trong chương **Đệ quy và truy hồi**, bài học này trình bày cách mô tả một dãy bằng quan hệ truy hồi, vai trò của các điều kiện đầu và cách tìm nghiệm của quan hệ đó. Quan hệ truy hồi quy định cách tạo một số hạng từ những số hạng trước; điều kiện đầu xác định điểm bắt đầu. Hai thành phần phải đi cùng nhau để xác định một dãy cụ thể.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Quan hệ truy hồi là công cụ quan trọng để mô tả dãy số, thuật toán đệ quy, số bước thực thi, bộ nhớ và các quá trình được xây dựng từ những trạng thái trước đó.

Sau bài học, người học có thể:

- Nhận diện quan hệ truy hồi, bậc truy hồi và các điều kiện đầu cần thiết.
- Giải thích vì sao quy tắc truy hồi và điều kiện đầu cùng xác định một dãy.
- Tính các số hạng đầu và kiểm tra một công thức ứng viên.
- Tìm nghiệm đóng của một số quan hệ truy hồi tuyến tính hệ số hằng bậc một và bậc hai.
- Dùng phương trình đặc trưng cho nghiệm phân biệt và nghiệm lặp.
- Xử lý một số truy hồi không thuần nhất đơn giản.
- Chứng minh công thức nghiệm bằng quy nạp và kiểm tra điều kiện đầu.
- Liên hệ truy hồi với phân tích thuật toán đệ quy.

## 1. Quan hệ truy hồi là gì?

Một **quan hệ truy hồi** (*recurrence relation*) mô tả một số hạng của dãy thông qua một hoặc nhiều số hạng trước đó. Chẳng hạn:

\[
a_n=a_{n-1}+3,\qquad n\ge1
\]

quy định mỗi số hạng bằng số hạng ngay trước cộng 3.

Một quan hệ truy hồi thường gồm:

- **Quy tắc truy hồi:** công thức xác định số hạng mới từ các số hạng trước.
- **Điều kiện đầu:** một hoặc nhiều giá trị ban đầu của dãy.
- **Miền chỉ số:** các giá trị `n` mà quy tắc được áp dụng.

Ví dụ, quy tắc `aₙ=aₙ₋₁+3` chưa xác định duy nhất một dãy nếu chưa biết `a₀`. Nếu cho thêm `a₀=2`, ta có:

\[
a_0=2,\quad a_1=5,\quad a_2=8,\quad a_3=11,\ldots
\]

Nếu thay điều kiện đầu bằng `a₀=10`, quy tắc vẫn giữ nguyên nhưng dãy thu được là `10,13,16,19,...`.

Vì vậy, khi đề bài yêu cầu tìm dãy hoặc nghiệm truy hồi, cần đọc cả quy tắc lẫn điều kiện đầu.

## 2. Bậc của quan hệ truy hồi và số điều kiện đầu

Với truy hồi tuyến tính dạng:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\]

trong đó `cₖ≠0`, ta gọi đây là truy hồi bậc `k`. Để xác định dãy theo quy tắc này, thông thường cần biết `k` giá trị đầu liên tiếp:

\[
a_0,a_1,\ldots,a_{k-1}.
\]

Sau khi có đủ các giá trị đó, quy tắc tính được `aₖ`, rồi `aₖ₊₁` và các số hạng tiếp theo.

Ví dụ truy hồi Fibonacci:

\[
F_n=F_{n-1}+F_{n-2},\qquad n\ge2
\]

cần hai điều kiện đầu `F₀=0` và `F₁=1`. Nếu chỉ cho `F₀=0`, ta chưa biết `F₁`, nên chưa thể xác định duy nhất dãy.

Số điều kiện đầu cần thiết phụ thuộc vào dạng và miền xác định của truy hồi. Với truy hồi phi tuyến hoặc truy hồi có hệ số thay đổi theo `n`, cũng phải kiểm tra quy tắc có xác định duy nhất số hạng kế tiếp hay không.

## 3. Từ truy hồi tính các số hạng đầu

Trước khi tìm công thức đóng, hãy tính một vài số hạng đầu trực tiếp từ điều kiện đầu và quy tắc.

Xét:

\[
a_0=1,\qquad a_n=2a_{n-1}+1\quad(n\ge1).
\]

Ta tính lần lượt:

\[
\begin{aligned}
a_1&=2\cdot1+1=3,\\
a_2&=2\cdot3+1=7,\\
a_3&=2\cdot7+1=15,\\
a_4&=2\cdot15+1=31.
\end{aligned}
\]

Các số hạng đầu là `1,3,7,15,31,...`. Ta có thể dự đoán `aₙ=2ⁿ⁺¹−1`, nhưng dãy vài số hạng chỉ gợi ý công thức; cần chứng minh công thức đúng với mọi `n` trong miền.

## 4. Truy hồi bậc một dạng cộng hằng số

Xét dãy:

\[
a_0=A,\qquad a_n=a_{n-1}+d\quad(n\ge1),
\]

trong đó `A,d` là các hằng số.

Mỗi bước cộng thêm `d`:

\[
\begin{aligned}
a_1&=A+d,\\
a_2&=A+2d,\\
a_3&=A+3d.
\end{aligned}
\]

Do đó nghiệm đóng là:

\[
\boxed{a_n=A+nd.}
\]

### Chứng minh bằng quy nạp

Đặt `P(n): aₙ=A+nd`.

**Cơ sở:** `n=0`, ta có `a₀=A=A+0·d`.

**Bước quy nạp:** giả sử `aₖ=A+kd`. Khi đó:

\[
\begin{aligned}
a_{k+1}&=a_k+d\\
&=A+kd+d\\
&=A+(k+1)d.
\end{aligned}
\]

Vậy công thức đúng với mọi `n≥0`.

Đây là cấp số cộng. Trường hợp `d=0` cho dãy hằng `aₙ=A`.

## 5. Truy hồi bậc một dạng nhân với hằng số

Xét:

\[
a_0=A,\qquad a_n=ra_{n-1}\quad(n\ge1),
\]

trong đó `r` là hằng số. Ta có:

\[
a_1=Ar,\quad a_2=Ar^2,\quad a_3=Ar^3.
\]

Nghiệm đóng là:

\[
\boxed{a_n=Ar^n.}
\]

Chứng minh quy nạp tương tự: cơ sở `a₀=A`; nếu `aₖ=Arᵏ` thì `aₖ₊₁=raₖ=Arᵏ⁺¹`.

Đây là cấp số nhân. Nếu `r=0`, dãy có `a₀=A` và mọi số hạng sau bằng 0. Nếu `A=0`, toàn bộ dãy bằng 0.

## 6. Truy hồi bậc một dạng tuyến tính không thuần nhất

Một dạng thường gặp là:

\[
a_0=A,\qquad a_n=ca_{n-1}+d\quad(n\ge1),
\]

với `c,d` là hằng số. Đây là truy hồi tuyến tính bậc một không thuần nhất vì có số hạng cộng thêm `d`.

Nếu `c≠1`, nghiệm là:

\[
\boxed{a_n=c^nA+d\frac{c^n-1}{c-1}.}
\]

Có thể viết tương đương:

\[
a_n=\left(A-\frac{d}{1-c}\right)c^n+\frac{d}{1-c}.
\]

Nếu `c=1`, truy hồi trở thành `aₙ=aₙ₋₁+d`, nên:

\[
\boxed{a_n=A+nd.}
\]

### Ví dụ

Với:

\[
a_0=0,\qquad a_n=2a_{n-1}+1,
\]

ta có `c=2`, `d=1`, `A=0`. Vì vậy:

\[
a_n=2^n\cdot0+\frac{2^n-1}{2-1}
=\boxed{2^n-1}.
\]

Kiểm tra: `a₀=0`, `a₁=1`, `a₂=3`, `a₃=7`, khớp với truy hồi.

## 7. Kiểm tra công thức ứng viên có phải nghiệm không

Một dãy `aₙ` là nghiệm của truy hồi khi đồng thời:

1. Công thức thỏa mọi điều kiện đầu.
2. Thay công thức vào hai vế của quan hệ truy hồi, đẳng thức đúng với mọi chỉ số mà truy hồi áp dụng.

Ví dụ, đề xuất `aₙ=2ⁿ⁺¹−1` cho truy hồi:

\[
a_0=1,\qquad a_n=2a_{n-1}+1.
\]

Điều kiện đầu được thỏa vì `2⁰⁺¹−1=1`. Với `n≥1`:

\[
\begin{aligned}
2a_{n-1}+1
&=2(2^n-1)+1\\
&=2^{n+1}-1\\
&=a_n.
\end{aligned}
\]

Vậy công thức là nghiệm.

Nếu công thức chỉ thỏa truy hồi nhưng không thỏa điều kiện đầu, nó vẫn là một nghiệm của phương trình truy hồi theo nghĩa rộng, nhưng không phải nghiệm của bài toán giá trị đầu đang xét. Điều kiện đầu chọn đúng một dãy trong họ các nghiệm có thể có.

## 8. Truy hồi tuyến tính thuần nhất hệ số hằng

Một truy hồi tuyến tính bậc `k` thuần nhất hệ số hằng có dạng:

\[
a_n=c_1a_{n-1}+c_2a_{n-2}+\cdots+c_ka_{n-k},
\qquad n\ge k,
\]

trong đó các hệ số `c₁,...,cₖ` không phụ thuộc vào `n` và không có số hạng cộng thêm.

Ta tìm nghiệm bằng cách thử dạng lũy thừa:

\[
a_n=r^n.
\]

Thay vào truy hồi:

\[
r^n=c_1r^{n-1}+c_2r^{n-2}+\cdots+c_kr^{n-k}.
\]

Với `r` khác 0, chia cho `rⁿ⁻ᵏ` để thu được phương trình đặc trưng:

\[
\boxed{r^k-c_1r^{k-1}-c_2r^{k-2}-\cdots-c_k=0.}
\]

Các nghiệm của phương trình đặc trưng quyết định dạng nghiệm tổng quát của truy hồi. Sau đó dùng các điều kiện đầu để tìm các hằng số chưa biết.

## 9. Nghiệm đặc trưng phân biệt

Với truy hồi bậc `k`, nếu phương trình đặc trưng có `k` nghiệm phân biệt `r₁,...,rₖ` (trên trường số phức nếu cần), nghiệm tổng quát có dạng:

\[
\boxed{a_n=C_1r_1^n+C_2r_2^n+\cdots+C_kr_k^n.}
\]

Các hằng số `Cᵢ` được xác định từ `k` điều kiện đầu.

### Ví dụ: truy hồi bậc hai có hai nghiệm phân biệt

Xét:

\[
\begin{cases}
a_0=2,\\
a_1=5,\\
a_n=5a_{n-1}-6a_{n-2},&n\ge2.
\end{cases}
\]

Phương trình đặc trưng:

\[
r^2-5r+6=0
\]

phân tích thành:

\[
(r-2)(r-3)=0.
\]

Hai nghiệm là 2 và 3, nên:

\[
a_n=C_1 2^n+C_2 3^n.
\]

Dùng điều kiện đầu:

\[
C_1+C_2=2,
\]

\[
2C_1+3C_2=5.
\]

Giải hệ được `C₁=1`, `C₂=1`. Do đó:

\[
\boxed{a_n=2^n+3^n.}
\]

Kiểm tra hai số hạng đầu: `a₀=1+1=2`, `a₁=2+3=5`. Thay công thức vào truy hồi cũng cho:

\[
5(2^{n-1}+3^{n-1})-6(2^{n-2}+3^{n-2})
=2^n+3^n.
\]

Vì vậy công thức thỏa cả phương trình truy hồi lẫn điều kiện đầu.

## 10. Nghiệm đặc trưng lặp

Nếu phương trình đặc trưng có nghiệm `r` với bội `m`, các nghiệm tương ứng không chỉ là các bản sao của `rⁿ`. Ta cần các dạng độc lập:

\[
r^n,\quad nr^n,\quad n^2r^n,\quad\ldots,\quad n^{m-1}r^n.
\]

Vì vậy, với một nghiệm `r` bội `m`, phần nghiệm tương ứng có dạng:

\[
\boxed{(C_0+C_1n+\cdots+C_{m-1}n^{m-1})r^n.}
\]

### Ví dụ: nghiệm kép

Xét:

\[
\begin{cases}
a_0=1,\\
a_1=6,\\
a_n=6a_{n-1}-9a_{n-2},&n\ge2.
\end{cases}
\]

Phương trình đặc trưng:

\[
r^2-6r+9=(r-3)^2=0.
\]

Nghiệm `r=3` có bội 2. Nghiệm tổng quát:

\[
a_n=(C_0+C_1n)3^n.
\]

Từ `a₀=1`, suy ra `C₀=1`. Từ `a₁=6`:

\[
(1+C_1)3=6\quad\Rightarrow\quad C_1=1.
\]

Vậy:

\[
\boxed{a_n=(n+1)3^n.}
\]

Nghiệm lặp là lý do cần thêm thừa số đa thức theo `n`; nếu chỉ viết `C·3ⁿ`, ta không thể thỏa mãn đồng thời hai điều kiện đầu tùy ý của truy hồi bậc hai.

## 11. Trường hợp nghiệm phức

Phương trình đặc trưng có hệ số thực vẫn có thể có nghiệm phức. Nếu `r=α+iβ` là nghiệm thì nghiệm liên hợp `α−iβ` cũng là nghiệm.

Hai thành phần:

\[
C_1(\alpha+i\beta)^n+C_2(\alpha-i\beta)^n
\]

có thể được kết hợp để viết nghiệm thực dưới dạng liên quan đến biên độ và các hàm lượng giác. Nếu biểu diễn nghiệm bằng số phức, cần chọn các hằng số liên hợp phù hợp để dãy cuối cùng có giá trị thực khi điều kiện đầu và hệ số truy hồi là thực.

Ở mức nhập môn, điều quan trọng là không loại bỏ nghiệm phức khỏi phương trình đặc trưng. Nghiệm phức vẫn góp phần tạo ra nghiệm thực của dãy, thường dẫn đến dao động kết hợp với tăng trưởng hoặc suy giảm.

## 12. Truy hồi không thuần nhất

Một truy hồi tuyến tính không thuần nhất có dạng:

\[
a_n=c_1a_{n-1}+\cdots+c_ka_{n-k}+g(n),
\]

trong đó `g(n)` là số hạng cưỡng bức. Nghiệm thường được tìm bằng cách cộng:

\[
\text{nghiệm tổng quát}
=\text{nghiệm thuần nhất}
+\text{một nghiệm riêng}.
\]

Nghiệm thuần nhất giải phương trình nhận được khi đặt `g(n)=0`. Nghiệm riêng là một dãy cụ thể thỏa truy hồi không thuần nhất. Dạng nghiệm riêng thường được đoán dựa trên dạng của `g(n)`, rồi thay vào để xác định hệ số; nếu dạng đoán trùng với nghiệm thuần nhất thì phải nhân thêm một lũy thừa của `n` thích hợp.

### Ví dụ: số hạng cộng hằng

Xét:

\[
a_0=0,\qquad a_n=2a_{n-1}+1.
\]

Truy hồi thuần nhất tương ứng là:

\[
a_n=2a_{n-1},
\]

có nghiệm `C·2ⁿ`. Ta thử nghiệm riêng hằng `p`. Thay vào truy hồi:

\[
p=2p+1\quad\Rightarrow\quad p=-1.
\]

Vậy nghiệm tổng quát là:

\[
a_n=C2^n-1.
\]

Dùng `a₀=0`, ta có `C−1=0`, nên `C=1`. Kết quả:

\[
\boxed{a_n=2^n-1.}
\]

Đây là cùng ví dụ đã giải bằng cách lặp ở phần trước, nay được nhìn qua nghiệm thuần nhất và nghiệm riêng.

## 13. Truy hồi và thuật toán đệ quy

Một thuật toán đệ quy gọi lại chính nó trên bài toán con. Số bước chạy hoặc lượng bộ nhớ có thể được mô tả bằng quan hệ truy hồi.

### Ví dụ: thuật toán tìm kiếm nhị phân

Với mảng đã sắp xếp có `n` phần tử, mỗi bước tìm kiếm nhị phân loại bỏ khoảng một nửa phần tử. Bỏ qua chi phí hằng số của phép so sánh, số bước có dạng:

\[
T(n)=T(\lfloor n/2\rfloor)+c,
\]

với `T(1)` là một giá trị cơ sở và `c` là chi phí mỗi bước. Độ sâu đệ quy tỷ lệ với `log₂ n`, nên:

\[
T(n)=\Theta(\log n).
\]

Quan hệ này phản ánh số lần chia đôi kích thước đầu vào trước khi đạt trường hợp cơ sở.

### Ví dụ: Tháp Hà Nội

Để chuyển `n` đĩa, thuật toán chuyển `n−1` đĩa sang cọc phụ, chuyển đĩa lớn nhất, rồi chuyển `n−1` đĩa lên cọc đích. Số bước thỏa:

\[
T(0)=0,\qquad T(n)=2T(n-1)+1.
\]

Giải truy hồi thu được:

\[
\boxed{T(n)=2^n-1.}
\]

Vì vậy số bước tăng theo cấp số mũ. Một thuật toán có mô tả đệ quy ngắn vẫn có thể cần thời gian rất lớn khi kích thước đầu vào tăng.

## 14. Chứng minh nghiệm bằng quy nạp

Sau khi tìm được công thức đóng, nên chứng minh nó thỏa truy hồi và điều kiện đầu. Với truy hồi bậc `k`, bước quy nạp thường dùng `k` giả thiết trước đó.

Ví dụ với Fibonacci:

\[
F_0=0,\quad F_1=1,\quad F_n=F_{n-1}+F_{n-2}.
\]

Giả sử đã đề xuất một công thức `G(n)`. Để chứng minh `Fₙ=G(n)`, cần:

1. Kiểm tra `G(0)=F₀` và `G(1)=F₁`.
2. Giả sử `Fₖ=G(k)` và `Fₖ₊₁=G(k+1)`.
3. Dùng truy hồi để viết `Fₖ₊₂=Fₖ₊₁+Fₖ`.
4. Thay giả thiết quy nạp và chứng minh kết quả bằng `G(k+2)`.

Với truy hồi bậc cao hơn, số giá trị ban đầu và số giả thiết quy nạp cần dùng phải tương ứng với bậc truy hồi. Không thể dùng một điều kiện đầu duy nhất để chứng minh một truy hồi bậc hai nếu chưa có thông tin bổ sung.

## 15. Tính duy nhất của dãy khi đã có đủ điều kiện đầu

Xét một truy hồi xác định số hạng tiếp theo từ các số hạng trước, ví dụ:

\[
a_n=F(n,a_{n-1},\ldots,a_{n-k}).
\]

Nếu biết `k` giá trị đầu liên tiếp và hàm `F` xác định duy nhất một kết quả cho mỗi bộ đầu vào hợp lệ, thì dãy được xác định duy nhất.

Có thể chứng minh bằng quy nạp. Hai dãy `aₙ` và `bₙ` cùng thỏa truy hồi và có cùng `k` điều kiện đầu. Chúng bằng nhau tại các chỉ số ban đầu. Giả sử chúng bằng nhau ở các chỉ số trước `n`; khi thay vào cùng quy tắc `F`, ta thu được cùng giá trị ở chỉ số `n`. Vì vậy chúng bằng nhau tại mọi chỉ số.

Điều này giải thích vai trò của điều kiện đầu: chúng không chỉ giúp tính các số hạng đầu mà còn chọn ra một nghiệm duy nhất trong họ nghiệm của quan hệ truy hồi.

## 16. Những lỗi thường gặp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Chỉ nêu truy hồi mà thiếu điều kiện đầu | Có thể có nhiều dãy cùng thỏa một quy tắc | Cung cấp đủ giá trị đầu theo bậc truy hồi |
| Nhầm chỉ số bắt đầu | Công thức có thể dùng `a₀` nhưng truy hồi bắt đầu tại `n=1` hoặc ngược lại | Ghi rõ miền chỉ số và kiểm tra các số hạng đầu |
| Tìm công thức rồi chỉ kiểm tra vài số hạng | Một số ví dụ không chứng minh công thức tổng quát | Thay vào truy hồi và chứng minh bằng quy nạp |
| Dùng phương trình đặc trưng sai dấu | Hệ số của đa thức đặc trưng không khớp truy hồi | Thay dạng `rⁿ` trực tiếp vào truy hồi trước khi lập phương trình |
| Bỏ qua nghiệm lặp | Thiếu các nghiệm độc lập để thỏa điều kiện đầu | Với nghiệm bội `m`, dùng `n^j r^n` cho `j=0,...,m−1` |
| Bỏ nghiệm phức | Có thể làm mất thành phần cần thiết của nghiệm thực | Giữ nghiệm phức liên hợp hoặc chuyển sang dạng lượng giác |
| Áp dụng công thức thuần nhất cho truy hồi có số hạng cộng | Bỏ qua tác động của `g(n)` | Tìm thêm một nghiệm riêng hoặc dùng phương pháp phù hợp |
| Không kiểm tra nghiệm riêng | Công thức tổng quát có thể không thỏa điều kiện đầu | Dùng điều kiện đầu để xác định mọi hằng số |
| Nhầm truy hồi của số bước với công thức của dãy dữ liệu | Có thể bỏ sót chi phí tại mỗi lời gọi | Xác định rõ đại lượng đang được đếm và chi phí mỗi bước |

## 17. Quy trình giải một bài toán truy hồi

Khi gặp một quan hệ truy hồi, hãy thực hiện theo thứ tự:

1. **Xác định dãy cần mô tả:** ghi ý nghĩa của `aₙ` hoặc `T(n)`.
2. **Ghi miền chỉ số:** xác định truy hồi bắt đầu tại `n=1`, `n=2` hay một giá trị khác.
3. **Kiểm tra điều kiện đầu:** xác định có bao nhiêu giá trị ban đầu và chúng có đầy đủ không.
4. **Tính vài số hạng đầu:** dùng để hiểu quy tắc và phát hiện sai lệch chỉ số.
5. **Nhận diện dạng truy hồi:** bậc một, tuyến tính hệ số hằng, thuần nhất hay không thuần nhất.
6. **Chọn phương pháp:** lặp trực tiếp, biến đổi truy hồi, phương trình đặc trưng hoặc tìm nghiệm riêng.
7. **Dùng điều kiện đầu:** xác định các hằng số trong nghiệm tổng quát.
8. **Kiểm tra nghiệm:** thay công thức vào truy hồi và từng điều kiện đầu.
9. **Chứng minh:** dùng quy nạp để xác nhận công thức trên toàn miền chỉ số.
10. **Diễn giải:** nếu truy hồi mô tả thuật toán, chuyển nghiệm thành nhận xét về thời gian hoặc bộ nhớ.

Trước khi kết luận, tự hỏi:

- Quy tắc có xác định duy nhất số hạng tiếp theo không?
- Đã có đủ điều kiện đầu chưa?
- Bậc truy hồi có được xác định đúng không?
- Phương trình đặc trưng có nghiệm lặp hoặc nghiệm phức không?
- Có số hạng không thuần nhất cần xử lý riêng không?
- Công thức có thỏa cả truy hồi lẫn điều kiện đầu không?

## 18. Ghi nhớ

- Quan hệ truy hồi xác định số hạng mới từ các số hạng trước; điều kiện đầu xác định điểm bắt đầu.
- Truy hồi bậc `k` thường cần `k` giá trị đầu liên tiếp để xác định duy nhất dãy.
- Truy hồi cộng hằng tạo cấp số cộng; truy hồi nhân hằng tạo cấp số nhân.
- Truy hồi tuyến tính thuần nhất hệ số hằng được giải bằng phương trình đặc trưng.
- Nghiệm đặc trưng phân biệt tạo các thành phần `rᵢⁿ`; nghiệm bội cần thêm các thừa số đa thức theo `n`.
- Truy hồi không thuần nhất cần xét cả nghiệm thuần nhất và một nghiệm riêng.
- Công thức nghiệm phải thỏa cả phương trình truy hồi và tất cả điều kiện đầu.
- Quy nạp là cách xác nhận công thức đóng; truy hồi là công cụ mô tả các thuật toán đệ quy và phân tích tăng trưởng của chúng.
