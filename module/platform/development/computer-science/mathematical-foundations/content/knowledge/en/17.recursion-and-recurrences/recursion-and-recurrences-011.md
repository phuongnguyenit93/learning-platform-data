# Cận trên, cận dưới và so sánh nghiệm truy hồi

Một truy hồi có thể mô tả chính xác một dãy hoặc chỉ cung cấp bất đẳng thức cho chi phí của thuật toán. Trong nhiều trường hợp, không cần tìm công thức nghiệm đầy đủ: chỉ cần biết nghiệm tăng không quá nhanh, không quá chậm và có thể so sánh với một mô hình đơn giản hơn.

Bài học này trình bày cách xây dựng cận trên, cận dưới và chứng minh quan hệ giữa các nghiệm truy hồi. Trọng tâm là ý nghĩa của từng bất đẳng thức, điều kiện để truyền cận qua các lời gọi con và mức kết luận mà các cận thực sự cho phép.

## 1. Ba loại kết luận cần phân biệt

Cho hàm chi phí không âm \(T(n)\) và hàm so sánh \(g(n)>0\) khi `n` đủ lớn.

| Kết luận | Điều cần chứng minh |
|---|---|
| \(T(n)=O(g(n))\) | Tồn tại \(C>0,n_0\) sao cho \(T(n)\le Cg(n)\) với mọi \(n\ge n_0\) |
| \(T(n)=\Omega(g(n))\) | Tồn tại \(c>0,n_0\) sao cho \(T(n)\ge cg(n)\) với mọi \(n\ge n_0\) |
| \(T(n)=\Theta(g(n))\) | Cả cận trên và cận dưới cùng đúng |

Một cận trên bậc hai không nói nghiệm nhất thiết có bậc hai. Một cận dưới tuyến tính cũng không loại trừ nghiệm tăng theo hàm mũ.

Ví dụ, nếu mới biết:

\[
n\le T(n)\le n^2,
\]

thì ta có \(T=\Omega(n)\) và \(T=O(n^2)\). Chưa đủ để kết luận một cận \(\Theta\) cụ thể trong hai dạng đó.

Mục tiêu khi cần cận chặt là tìm hai hàm chặn có cùng bậc tăng trưởng.

## 2. Từ chi phí thực tế đến bất đẳng thức truy hồi

Giả sử một thuật toán có hai lời gọi con kích thước `n/2`, còn công việc ngoài đệ quy nằm giữa \(\alpha n\) và \(\beta n\), với \(0<\alpha\le\beta\).

Trên các kích thước chia hết phù hợp, có thể viết:

\[
2T(n/2)+\alpha n
\le T(n)
\le2T(n/2)+\beta n.
\]

Thay vì tìm đúng từng phép toán của phần việc địa phương, ta phân tích hai truy hồi đơn giản hơn ở hai phía.

Tuy nhiên, cận dưới này phải được biện minh cho hàm chi phí đang xét. Nếu \(T(n)\) là thời gian xấu nhất, cần xác nhận các bài toán con và phần việc tương ứng có thể tạo ra đủ chi phí cùng lúc. Không được mặc nhiên cộng các trường hợp xấu nhất riêng lẻ rồi coi đó là cận dưới.

Khi lập mô hình, hãy ghi rõ dữ kiện là:

- Một đẳng thức truy hồi.
- Một bất đẳng thức cận trên.
- Một bất đẳng thức cận dưới.
- Hay cả hai bất đẳng thức.

Chúng dẫn tới các mức kết luận khác nhau.

## 3. Nguyên tắc so sánh với hàm chặn

Xét truy hồi trên miền số nguyên không âm:

\[
T(n)=\sum_{i=1}^{k}a_iT(n_i)+f(n),
\]

trong đó:

- \(a_i\ge0\).
- Các chỉ số con \(n_i<n\).
- Có đủ điều kiện cơ sở cho các đầu vào không chia tiếp.

### Xây cận trên

Muốn chứng minh \(T(n)\le U(n)\), ta có thể kiểm tra:

1. Trên mọi trường hợp cơ sở, \(T(n)\le U(n)\).
2. Với mọi đầu vào đệ quy:

\[
\sum_i a_iU(n_i)+f(n)\le U(n).
\]

Nếu đã có \(T(n_i)\le U(n_i)\) ở các chỉ số nhỏ hơn, thì:

\[
T(n)
=\sum_i a_iT(n_i)+f(n)
\le\sum_i a_iU(n_i)+f(n)
\le U(n).
\]

Đây là quy nạp mạnh: cận đúng ở các bài toán nhỏ hơn được truyền lên bài toán hiện tại.

### Xây cận dưới

Muốn chứng minh \(T(n)\ge L(n)\), kiểm tra:

1. Trên các cơ sở, \(T(n)\ge L(n)\).
2. Với mọi đầu vào đệ quy:

\[
\sum_i a_iL(n_i)+f(n)\ge L(n).
\]

Khi đó:

\[
T(n)\ge\sum_i a_iL(n_i)+f(n)\ge L(n).
\]

Hàm `U` được chọn để chặn phía trên; hàm `L` được chọn để chặn phía dưới. Chúng không nhất thiết là nghiệm chính xác của truy hồi.

### Nếu chỉ có cận cho phần việc địa phương

Nếu \(f(n)\le f_+(n)\), có thể thay `f` bằng \(f_+\) khi xây cận trên. Nếu \(f(n)\ge f_-(n)\), có thể dùng \(f_-\) khi xây cận dưới.

Phải giữ đúng chiều bất đẳng thức ở từng phép thay thế.

## 4. Ví dụ: chặn một truy hồi cộng dồn

Xét:

\[
T(0)=0,
\qquad T(n)=T(n-1)+n\quad(n\ge1).
\]

Ta chứng minh:

\[
\frac12n^2\le T(n)\le n^2
\qquad(n\ge0).
\]

### Cơ sở

Tại `n = 0`, cả hai cận đều bằng `0`, khớp \(T(0)\).

### Cận trên

Giả sử \(T(n)\le n^2\). Khi đó:

\[
T(n+1)=T(n)+(n+1)
\le n^2+n+1
\le(n+1)^2,
\]

vì chênh lệch giữa biểu thức cuối và biểu thức trước là `n`, không âm.

### Cận dưới

Giả sử \(T(n)\ge n^2/2\). Khi đó:

\[
T(n+1)\ge\frac12n^2+n+1
\ge\frac12(n+1)^2,
\]

vì chênh lệch bằng `1/2`.

Vậy hai cận đúng theo quy nạp, và:

\[
T(n)=\Theta(n^2).
\]

Ta đã có cận chặt mà không cần dùng trước công thức chính xác \(T(n)=n(n+1)/2\).

## 5. Cận đúng có thể cần một giả thuyết mạnh hơn

Xét trên miền \(n=2^k\), với \(k\ge0\):

\[
T(1)=d>0,
\qquad T(n)=2T(n/2)+1\quad(n\ge2).
\]

Cây đệ quy gợi ý chi phí tuyến tính, nên thử chứng minh:

\[
T(n)\le Cn.
\]

Nếu dùng giả thiết ở `n/2`, ta chỉ thu được:

\[
T(n)\le2C(n/2)+1=Cn+1.
\]

Không thể từ đó suy ra \(T(n)\le Cn\).

Điều này không tự nó chứng minh cận tuyến tính sai. Vấn đề có thể nằm ở việc giả thuyết chưa giữ lại đủ phần chênh lệch để hấp thụ chi phí `1`.

### Thử cận U(n) = Cn - 1

Với:

\[
U(n)=Cn-1,
\]

ta có:

\[
2U(n/2)+1
=2(Cn/2-1)+1=Cn-1=U(n).
\]

Cơ sở yêu cầu:

\[
d\le C-1.
\]

Chọn \(C=d+1\), ta chứng minh được:

\[
T(n)\le(d+1)n-1.
\]

### Một cận dưới đơn giản

Đặt \(L(n)=dn\). Cơ sở thỏa mãn \(T(1)=L(1)\). Với bước đệ quy:

\[
2L(n/2)+1=dn+1\ge dn=L(n).
\]

Suy ra:

\[
dn\le T(n)\le(d+1)n-1,
\]

nên \(T(n)=\Theta(n)\) trên miền đang xét.

Bài học là: khi bước quy nạp không khép lại, cần xem xét tăng độ chính xác của giả thuyết, thay vì chỉ tăng hệ số `C` một cách máy móc. Trong ví dụ này, hạng `-1` tạo đúng phần chênh lệch cần thiết.

## 6. So sánh hai nghiệm truy hồi

Giả sử hai dãy có cùng cấu trúc phụ thuộc:

\[
A(n)=\sum_i a_iA(n_i)+g(n),
\]

\[
B(n)=\sum_i a_iB(n_i)+h(n),
\]

với \(a_i\ge0\), các chỉ số con nhỏ hơn chỉ số hiện tại.

Nếu:

- \(A(n)\le B(n)\) trên mọi trường hợp cơ sở.
- \(g(n)\le h(n)\) trên mọi bước đệ quy.

thì:

\[
A(n)\le B(n)
\]

trên toàn miền.

Chứng minh bằng quy nạp mạnh:

\[
\begin{aligned}
A(n)
&=\sum_i a_iA(n_i)+g(n)\\
&\le\sum_i a_iB(n_i)+h(n)\\
&=B(n).
\end{aligned}
\]

### Ví dụ: thay phần việc địa phương bằng cận đơn giản

Cho:

\[
A(1)=1,
\qquad A(n)=2A(n/2)+n+\log_2 n
\]

trên các lũy thừa dương của `2`.

Với \(n\ge2\):

\[
n\le n+\log_2 n\le2n.
\]

Định nghĩa hai dãy chặn:

\[
L(1)=1,\qquad L(n)=2L(n/2)+n,
\]

\[
U(1)=1,\qquad U(n)=2U(n/2)+2n.
\]

Nguyên tắc so sánh cho:

\[
L(n)\le A(n)\le U(n).
\]

Cả `L` và `U` đều có bậc \(n\log n\), nên:

\[
A(n)=\Theta(n\log n).
\]

Không cần tìm công thức chính xác cho phần cộng \(\log_2 n\) qua mọi nút của cây.

## 7. Dùng cây đệ quy để tạo cả hai cận

Xét:

\[
T(n)=2T(n/2)+f(n),
\qquad T(1)=d>0,
\]

trên miền \(n=2^h\), và giả sử:

\[
\alpha n\le f(n)\le\beta n
\]

với mọi kích thước đệ quy \(n\ge2\), trong đó \(0<\alpha\le\beta\).

Ở mức `i`:

- Có \(2^i\) nút.
- Mỗi nút có kích thước \(n/2^i\).
- Tổng công việc địa phương nằm giữa:

\[
2^i\alpha\frac{n}{2^i}=\alpha n
\]

và:

\[
2^i\beta\frac{n}{2^i}=\beta n.
\]

Có `h` mức chưa phải lá, cùng `n` lá. Tổng các công việc địa phương ở những nút khác nhau không chồng lấn, nên có thể cộng các cận theo mức:

\[
\alpha nh+dn\le T(n)\le\beta nh+dn.
\]

Vì \(h=\log_2 n\):

\[
T(n)=\Theta(n\log n).
\]

### Vì sao chỉ xét gốc hoặc lá có thể thiếu?

Từ công việc ở gốc, ta chỉ có \(T(n)\ge\alpha n\). Từ `n` lá, chỉ có \(T(n)\ge dn\). Cả hai đều là cận dưới tuyến tính và chưa đủ chặt.

Yếu tố \(\log n\) xuất hiện khi cộng công việc bậc `n` qua tất cả các mức. Cận dưới cần ghi nhận đủ phần công việc thực sự xảy ra, thay vì chỉ chọn một mức thuận tiện.

## 8. Những điều kiện không được bỏ qua

### Hệ số không âm giúp bảo toàn chiều so sánh

Từ \(A(k)\le B(k)\), nhân với hệ số \(a\ge0\) giữ nguyên chiều:

\[
aA(k)\le aB(k).
\]

Nếu `a` âm, chiều đảo lại. Vì vậy nguyên tắc so sánh đơn giản ở trên không được áp dụng nguyên dạng cho mọi truy hồi đại số có hệ số âm.

Một truy hồi mô tả tổng công việc thường có hệ số không âm, nhưng các truy hồi về dãy số nói chung có thể không có tính chất này.

### Các kích thước khác nhau cần thêm lập luận

Từ \(\lfloor n/2\rfloor\le\lceil n/2\rceil\), không tự động suy ra:

\[
T(\lfloor n/2\rfloor)\le T(\lceil n/2\rceil).
\]

Điều đó cần tính đơn điệu của `T`. Không phải mọi nghiệm truy hồi đều tăng theo chỉ số.

Nếu đang chứng minh cận bằng một hàm `U` đã biết tăng, có thể dùng tính đơn điệu của chính `U` sau khi thay \(T(k)\le U(k)\). Cần phân biệt rõ hai bước này.

### Cận tiệm cận phải xử lý được phần đầu miền

Giả sử phần việc địa phương chỉ thỏa \(f(n)\le Cn\) khi \(n\ge n_0\). Những lời gọi nhỏ hơn \(n_0\) vẫn xuất hiện trong cây đệ quy.

Một cách xử lý là gộp toàn bộ các kích thước nhỏ ấy thành vùng cơ sở hữu hạn rồi chọn hằng số cận đủ lớn để bao phủ chúng. Không được bỏ qua chúng trong chứng minh chỉ vì định nghĩa Big O nói về đầu vào lớn.

### Cận dưới phải đúng sau một ngưỡng, không chỉ ở vài điểm

Việc tìm được nhiều chỉ số có \(T(n)\ge cn^2\) chưa đủ kết luận \(T=\Omega(n^2)\). Bất đẳng thức phải đúng với mọi chỉ số trong miền sau một ngưỡng cố định.

Nếu miền đã giới hạn vào các lũy thừa của `2`, kết luận phải được hiểu trên miền đó cho tới khi có lập luận mở rộng.

## 9. Dữ kiện O trong truy hồi chỉ cho phép kết luận tương ứng

Giả sử chỉ biết:

\[
T(n)=2T(n/2)+O(n),
\qquad T(1)=1,
\]

và phần việc địa phương không âm.

Dữ kiện này cho phép xây cận trên \(O(n\log n)\), nhưng chưa đủ kết luận \(\Theta(n\log n)\).

Thật vậy, phần việc địa phương có thể là `1`, vốn thuộc \(O(n)\). Khi đó:

\[
T(n)=2T(n/2)+1
\]

có nghiệm bậc tuyến tính trên các lũy thừa của `2`.

Nếu biết thêm phần việc địa phương thuộc \(\Omega(n)\), ta mới có đủ hai phía để áp dụng lập luận tổng công việc mỗi mức và kết luận \(\Theta(n\log n)\).

Một ký hiệu cận trên ở đầu vào của phân tích không tự biến thành một cận chặt ở đầu ra.

## 10. So sánh hai thuật toán từ cận nghiệm

Giả sử đã chứng minh:

\[
T_A(n)=\Theta(n\log n),
\qquad T_B(n)=\Theta(n^2),
\]

trong cùng mô hình chi phí và với cùng cách đo kích thước đầu vào.

Từ cận trên của `A` và cận dưới của `B`, tồn tại các hằng số dương `C`, `c` sao cho:

\[
\frac{T_A(n)}{T_B(n)}
\le\frac{C n\log n}{c n^2}
=\frac Cc\frac{\log n}{n}
\longrightarrow0.
\]

Vậy chi phí của `A` nhỏ hơn theo nghĩa tiệm cận: tỉ số tiến về `0`. Điều này vẫn không xác định thuật toán nào nhanh hơn ở mọi kích thước nhỏ.

### Hai cận trên không đủ để xếp hạng

Nếu chỉ biết \(T_A=O(n^2)\) và \(T_B=O(n^2)\), ta chưa biết cả hai có cùng bậc, càng chưa biết cái nào nhỏ hơn.

Một hàm có thể là `n`, hàm kia là \(n^2\); cả hai đều thỏa cận trên đã nêu. Muốn có so sánh mạnh hơn, cần cận chặt hơn hoặc dữ kiện trực tiếp về các nghiệm.

### Cùng Θ không có nghĩa bằng nhau

Hai hàm `n` và `1000n` đều thuộc \(\Theta(n)\). Lớp tăng trưởng không ghi lại hệ số cụ thể, nên đánh giá thời gian thực tế vẫn cần xem cách cài đặt và môi trường chạy.

## 11. Quy trình lựa chọn cận

1. **Ghi đúng dữ kiện:** đẳng thức, cận trên hay cận dưới; điều kiện đầu và miền là gì?
2. **Đoán mức tăng trưởng:** từ tổng cộng dồn, cây đệ quy hoặc một truy hồi quen thuộc.
3. **Viết hàm chặn cụ thể:** chẳng hạn \(Cn^2\), \(Cn-1\) hoặc \(Cn\log n+Dn\).
4. **Kiểm tra vùng cơ sở:** chọn hằng số dùng được trên toàn bộ các cơ sở cần thiết.
5. **Thay vào bước truy hồi:** giữ đúng chiều và xác nhận các hệ số cho phép so sánh.
6. **Nếu bước chuyển chưa khép:** xem lại độ chặt của phép chặn và sức mạnh của giả thuyết.
7. **Tìm phía còn thiếu:** cận trên và cận dưới có cùng bậc chưa?
8. **Kết luận vừa đủ:** chỉ nêu \(\Theta\) khi đã chứng minh hai phía phù hợp.

## 12. Bài tập tự luyện

### Bài 1: chặn không cần nghiệm chính xác

Cho:

\[
T(0)=0,
\qquad T(n)=T(n-1)+3n\quad(n\ge1).
\]

Hãy chứng minh hai cận bậc hai bằng quy nạp, rồi kết luận một cận chặt.

### Bài 2: sửa giả thuyết quy nạp

Với \(T(1)=1\), \(T(n)=2T(n/2)+1\) trên \(n=2^k\), vì sao giả thuyết \(T(n)\le Cn\) không khép theo cách thế trực tiếp? Hãy thử \(T(n)\le Cn-1\) và chọn `C`.

### Bài 3: so sánh bằng phần việc địa phương

Hai dãy có cùng cơ sở và cùng hai lời gọi kích thước `n/2`. Phần việc địa phương lần lượt là `n` và \(n+\sqrt n\). Hãy thiết lập quan hệ giữa hai nghiệm và tìm một truy hồi đơn giản chặn phía trên dãy thứ hai.

### Bài 4: phát hiện kết luận quá mạnh

Một phân tích cho:

\[
T(n)\le2T(n/2)+5n.
\]

Người viết kết luận ngay \(T(n)=\Theta(n\log n)\). Cần bổ sung loại dữ kiện nào? Có thể dựng một hàm chi phí nhỏ hơn vẫn thỏa bất đẳng thức đã cho không?

### Bài 5: tránh giả sử tính đơn điệu

Vì sao từ \(k\le m\) không được tự động thay \(T(k)\) bằng \(T(m)\) trong một cận trên? Nếu đã biết \(T(k)\le Ck^2\), ta có thể tiếp tục chặn bằng \(Cm^2\) theo lập luận nào?

## 13. Điều cần nắm vững

Chặn nghiệm truy hồi là việc xây các hàm nằm phía trên hoặc phía dưới và chứng minh chúng được bảo toàn qua quy tắc phụ thuộc. Điều kiện đầu, chiều bất đẳng thức và dấu của hệ số đều là một phần của chứng minh.

Khi so sánh kết quả, hãy giữ đúng phạm vi thông tin: một cận trên chưa phải cận chặt, hai cận trên giống nhau chưa xác định thứ tự giữa hai nghiệm, và một bước quy nạp không khép chưa tự nó là phản ví dụ. Cận đáng tin cậy phải được chứng minh trên toàn bộ miền đã phát biểu và đủ cả hai phía nếu muốn kết luận bậc tăng trưởng chính xác.