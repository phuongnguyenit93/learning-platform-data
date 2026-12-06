# Các tiên đề xác suất và hệ quả cơ bản

Xác suất cung cấp một cách định lượng mức độ có thể xảy ra của một sự kiện. Khi tung xúc xắc cân bằng, xác suất xuất hiện mặt 6 là `1/6`; khi chọn ngẫu nhiên một lá bài từ bộ bài chuẩn, xác suất rút được lá cơ là `1/4`. Để các phép tính như vậy nhất quán trong mọi mô hình, lý thuyết xác suất được xây dựng từ một số tiên đề chung.

Ba tiên đề Kolmogorov quy định xác suất của một sự kiện không âm, xác suất của toàn bộ không gian mẫu bằng 1, và xác suất của hợp một họ sự kiện đôi một rời nhau bằng tổng xác suất của chúng. Từ ba điều kiện này, ta suy ra nhiều quy tắc quen thuộc: xác suất biến cố không thể, biến cố đối, tính đơn điệu, công thức cộng hai biến cố, bất đẳng thức hợp và quy tắc cộng trên một phân hoạch.

Bài học thuộc chương **Xác suất cơ sở** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**. Các tiên đề và hệ quả giúp mô hình hóa sự không chắc chắn trong thuật toán ngẫu nhiên, kiểm thử, mô phỏng và phân tích dữ liệu. Trọng tâm của bài là hiểu cấu trúc không gian xác suất, phát biểu đúng các tiên đề và chứng minh những công thức cơ bản thay vì chỉ ghi nhớ chúng.

Sau bài học, bạn có thể:

- Xác định không gian mẫu, biến cố và họ biến cố được phép gán xác suất.
- Phát biểu ba tiên đề xác suất Kolmogorov.
- Suy ra xác suất của biến cố rỗng, biến cố đối và các biến cố lồng nhau.
- Áp dụng công thức cộng cho hai biến cố bất kỳ.
- Dùng bất đẳng thức hợp để chặn xác suất của nhiều biến cố.
- Tính xác suất của một biến cố bằng cách chia không gian mẫu thành các trường hợp rời nhau.
- Nhận biết các giả thiết cần có trước khi dùng công thức đếm trên các kết quả đồng khả năng.

## 1. Không gian xác suất và các khái niệm cơ bản

Một mô hình xác suất gồm ba thành phần:

\[
\boxed{(\Omega,\mathcal F,P)}
\]

Trong đó:

- `Ω` là **không gian mẫu**: tập hợp tất cả kết quả có thể xảy ra của phép thử.
- `𝓕` là **họ biến cố**: một tập các tập con của Ω mà ta gán xác suất. Họ này chứa Ω và đóng dưới phép lấy phần bù, hợp đếm được; nó được gọi là một sigma đại số.
- `P` là **hàm xác suất**: ánh xạ mỗi biến cố `A∈𝓕` tới một số thực `P(A)`.

Một phần tử `ω∈Ω` là một kết quả đơn lẻ. Một biến cố A là tập các kết quả làm cho điều kiện A xảy ra. Biến cố A xảy ra khi kết quả quan sát được thuộc A.

### Ví dụ: tung một con xúc xắc

Với một con xúc xắc sáu mặt:

\[
\Omega=\{1,2,3,4,5,6\}.
\]

Một số biến cố:

- `A={2,4,6}`: xuất hiện số chẵn.
- `B={5,6}`: xuất hiện số lớn hơn 4.
- `C={1,3,5}`: xuất hiện số lẻ.
- `∅`: không có kết quả nào thỏa điều kiện.
- `Ω`: mọi kết quả đều thỏa điều kiện.

Vì Ω hữu hạn nên trong ví dụ này ta có thể chọn `𝓕` là tập tất cả các tập con của Ω. Với mô hình có không gian mẫu vô hạn, đặc biệt là mô hình liên tục, không nhất thiết mọi tập con đều thuộc họ biến cố; ta chỉ gán xác suất cho các tập thuộc `𝓕`.

### Các phép toán trên biến cố

Với hai biến cố A và B:

- `A∪B`: A xảy ra hoặc B xảy ra, có thể cả hai.
- `A∩B`: cả A và B cùng xảy ra.
- `Aᶜ=Ω\A`: A không xảy ra, gọi là biến cố đối của A.
- `A\B=A∩Bᶜ`: A xảy ra nhưng B không xảy ra.

Hai biến cố A và B **xung khắc** (rời nhau) nếu:

\[
A\cap B=\varnothing.
\]

Khi đó chúng không thể cùng xảy ra trong một lần thực hiện phép thử.

## 2. Ba tiên đề xác suất Kolmogorov

Một hàm `P:𝓕→ℝ` là hàm xác suất nếu thỏa ba tiên đề sau.

### Tiên đề 1 – Không âm

Với mọi biến cố `A∈𝓕`:

\[
\boxed{P(A)\ge0.}
\]

Xác suất không thể là số âm. Tiên đề này không nói rằng xác suất luôn dương; một biến cố có thể có xác suất bằng 0.

### Tiên đề 2 – Chuẩn hóa

Xác suất của toàn bộ không gian mẫu bằng 1:

\[
\boxed{P(\Omega)=1.}
\]

Một phép thử được giả định sẽ cho ra một kết quả thuộc Ω, nên biến cố “một kết quả nào đó trong Ω xảy ra” là chắc chắn.

### Tiên đề 3 – Cộng tính đếm được

Nếu `A₁,A₂,...` là một dãy biến cố đôi một rời nhau, nghĩa là:

\[
A_i\cap A_j=\varnothing\quad\text{khi }i\ne j,
\]

thì:

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(A_i).
}
\]

Đối với một họ hữu hạn biến cố đôi một rời nhau, công thức tương ứng là:

\[
P(A_1\cup\cdots\cup A_n)
=P(A_1)+\cdots+P(A_n).
\]

Điều kiện rời nhau rất quan trọng. Nếu các biến cố có phần giao, cộng trực tiếp các xác suất sẽ đếm phần giao nhiều lần.

### Vì sao cần họ biến cố `𝓕`?

Trong mô hình hữu hạn, ta thường lấy `𝓕=2^Ω`, tức mọi tập con của Ω đều là biến cố. Với không gian mẫu vô hạn, việc giới hạn các tập được xem là biến cố giúp hàm xác suất được định nghĩa nhất quán và bảo đảm các phép toán cần thiết vẫn nằm trong miền của P.

## 3. Hệ quả thứ nhất: xác suất của biến cố rỗng

Ta có:

\[
\boxed{P(\varnothing)=0.}
\]

### Chứng minh

Hai biến cố Ω và ∅ rời nhau, đồng thời:

\[
\Omega\cup\varnothing=\Omega.
\]

Theo tiên đề cộng tính:

\[
P(\Omega\cup\varnothing)=P(\Omega)+P(\varnothing).
\]

Theo tiên đề chuẩn hóa, vế trái và `P(Ω)` đều bằng 1:

\[
1=1+P(\varnothing).
\]

Suy ra `P(∅)=0`.

Biến cố rỗng là biến cố không có kết quả nào thỏa mãn. Nó không thể xảy ra, nên xác suất bằng 0.

## 4. Hệ quả thứ hai: xác suất biến cố đối

Với biến cố A, biến cố đối `Aᶜ` gồm tất cả kết quả không thuộc A. Hai biến cố A và `Aᶜ` rời nhau và hợp của chúng bằng Ω:

\[
A\cap A^c=\varnothing,\qquad A\cup A^c=\Omega.
\]

Áp dụng tiên đề cộng tính và chuẩn hóa:

\[
P(A)+P(A^c)=P(\Omega)=1.
\]

Do đó:

\[
\boxed{P(A^c)=1-P(A).}
\]

### Ví dụ

Nếu xác suất một yêu cầu mạng bị lỗi là `0,03`, xác suất yêu cầu đó không bị lỗi là:

\[
1-0,03=0,97.
\]

Quy tắc biến cố đối thường giúp tính xác suất của một sự kiện khó đếm trực tiếp. Thay vì đếm tất cả trường hợp “ít nhất một lỗi”, ta có thể tính “không có lỗi” rồi lấy 1 trừ đi.

### Giới hạn của xác suất

Từ không âm và công thức biến cố đối:

\[
P(A)\ge0,
\]

\[
1-P(A)=P(A^c)\ge0.
\]

Suy ra:

\[
\boxed{0\le P(A)\le1.}
\]

Đây là một hệ quả, không cần thêm tiên đề thứ tư.

## 5. Hệ quả thứ ba: tính đơn điệu

Nếu hai biến cố thỏa:

\[
A\subseteq B,
\]

thì:

\[
\boxed{P(A)\le P(B).}
\]

Nói cách khác, nếu mọi kết quả làm A xảy ra cũng làm B xảy ra, xác suất của A không thể lớn hơn xác suất của B.

### Chứng minh

Vì `A⊆B`, ta có thể viết B thành hợp rời nhau:

\[
B=A\cup(B\setminus A).
\]

Theo tính cộng tính hữu hạn:

\[
P(B)=P(A)+P(B\setminus A).
\]

Tiên đề không âm cho `P(B\A)≥0`, nên:

\[
P(B)\ge P(A).
\]

### Hệ quả: xác suất của hiệu hai biến cố lồng nhau

Từ đẳng thức trên:

\[
\boxed{P(B\setminus A)=P(B)-P(A)\quad\text{khi }A\subseteq B.}
\]

Ví dụ, xác suất một số được chọn ngẫu nhiên từ 1 đến 10 thuộc tập số chẵn là `5/10`. Biến cố “chọn được số 6” nằm trong biến cố “chọn được số chẵn”, vì vậy xác suất của biến cố thứ nhất không thể lớn hơn xác suất của biến cố thứ hai.

## 6. Công thức cộng cho hai biến cố bất kỳ

Với hai biến cố A và B, công thức cộng tổng quát là:

\[
\boxed{P(A\cup B)=P(A)+P(B)-P(A\cap B).}
\]

Ta trừ xác suất phần giao vì khi cộng `P(A)+P(B)`, các kết quả thuộc cả A và B đã bị tính hai lần.

### Chứng minh bằng phân hoạch rời nhau

Phân tích hợp thành ba phần đôi một rời nhau:

\[
A\cup B=(A\setminus B)\cup(A\cap B)\cup(B\setminus A).
\]

Theo tính cộng tính:

\[
\begin{aligned}
P(A\cup B)={}&P(A\setminus B)+P(A\cap B)\\
&+P(B\setminus A).
\end{aligned}
\]

Mặt khác:

\[
P(A)=P(A\setminus B)+P(A\cap B),
\]

\[
P(B)=P(B\setminus A)+P(A\cap B).
\]

Cộng hai đẳng thức sau làm `P(A∩B)` xuất hiện hai lần. Trừ đi một lần phần giao, ta thu được:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

### Trường hợp xung khắc

Nếu A và B xung khắc, `A∩B=∅` và `P(A∩B)=0`. Khi đó:

\[
\boxed{P(A\cup B)=P(A)+P(B).}
\]

Đây là trường hợp đặc biệt của công thức cộng tổng quát.

### Ví dụ: xúc xắc

Tung một xúc xắc cân bằng. Gọi:

- A là biến cố ra số chẵn: `{2,4,6}`.
- B là biến cố ra số lớn hơn 4: `{5,6}`.

Ta có:

\[
P(A)=\frac36,\qquad P(B)=\frac26,
\]

\[
A\cap B=\{6\},\qquad P(A\cap B)=\frac16.
\]

Do đó:

\[
\begin{aligned}
P(A\cup B)
&=\frac36+\frac26-\frac16\\
&=\frac46=\frac23.
\end{aligned}
\]

Kiểm tra trực tiếp, `A∪B={2,4,5,6}` có bốn kết quả trong sáu kết quả đồng khả năng, cũng cho `4/6`.

## 7. Bất đẳng thức hợp (Union Bound)

Với một họ biến cố hữu hạn hoặc đếm được `A₁,A₂,...`, ta có:

\[
\boxed{
P\left(\bigcup_i A_i\right)
\le\sum_iP(A_i).
}
\]

Đây là **bất đẳng thức hợp**. Nó cho một cận trên của xác suất ít nhất một biến cố xảy ra.

### Ý tưởng chứng minh

Với hai biến cố:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\le P(A)+P(B),
\]

vì xác suất phần giao không âm. Áp dụng lặp lại cho hợp hữu hạn, ta được bất đẳng thức cho mọi số lượng biến cố hữu hạn. Với dãy đếm được, đặt:

\[
D_1=A_1,\qquad
D_i=A_i\setminus\bigcup_{j=1}^{i-1}A_j\quad(i\ge2).
\]

Các `Dᵢ` đôi một rời nhau, hợp của chúng bằng hợp các `Aᵢ`, và `Dᵢ⊆Aᵢ`. Vì vậy:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\sum_{i=1}^{\infty}P(D_i)
\le\sum_{i=1}^{\infty}P(A_i).
\]

Không cần các biến cố độc lập để dùng bất đẳng thức hợp.

### Ví dụ: nhiều thành phần có thể lỗi

Một hệ thống có 4 thành phần. Gọi `Aᵢ` là biến cố thành phần i bị lỗi, với:

\[
P(A_1)=0,01,\quad P(A_2)=0,02,
\]

\[
P(A_3)=0,015,\quad P(A_4)=0,005.
\]

Xác suất có ít nhất một thành phần lỗi được chặn trên bởi:

\[
P(A_1\cup A_2\cup A_3\cup A_4)
\le0,01+0,02+0,015+0,005=0,05.
\]

Vì vậy xác suất có ít nhất một lỗi không vượt quá 5%. Đây là cận trên; xác suất thực tế có thể nhỏ hơn do các biến cố lỗi có thể chồng lấp.

### Công thức bao hàm–loại trừ cho ba biến cố

Với ba biến cố A, B và C:

\[
\begin{aligned}
P(A\cup B\cup C)={}&P(A)+P(B)+P(C)\\
&-P(A\cap B)-P(A\cap C)-P(B\cap C)\\
&+P(A\cap B\cap C).
\end{aligned}
\]

Khi cộng ba xác suất riêng, các phần giao đôi bị tính hai lần. Ta trừ ba phần giao đôi, nhưng phần giao cả ba khi đó bị loại quá nhiều; vì vậy phải cộng lại một lần `P(A∩B∩C)`. Quy tắc này là bước tiếp theo của công thức cộng hai biến cố.

## 8. Cộng xác suất trên một phân hoạch

Một **phân hoạch** của Ω là một họ biến cố `A₁,...,Aₙ` thỏa:

1. Các biến cố đôi một rời nhau.
2. Hợp của chúng bằng toàn bộ Ω.

Khi đó:

\[
\Omega=A_1\cup\cdots\cup A_n.
\]

Theo tính cộng tính và chuẩn hóa:

\[
\boxed{P(A_1)+\cdots+P(A_n)=1.}
\]

Với phân hoạch đếm được, tổng tương ứng là chuỗi xác suất và cũng bằng 1.

### Ví dụ: phân nhóm kết quả xúc xắc

Tung xúc xắc cân bằng và chia kết quả thành ba biến cố:

- `A₁={1,2}`.
- `A₂={3,4}`.
- `A₃={5,6}`.

Ba biến cố rời nhau và hợp bằng Ω. Mỗi biến cố có xác suất `2/6=1/3`, nên:

\[
P(A_1)+P(A_2)+P(A_3)
=\frac13+\frac13+\frac13=1.
\]

### Quy tắc xác suất toàn phần

Nếu B là một biến cố và `A₁,...,Aₙ` là phân hoạch của Ω, thì:

\[
B=(B\cap A_1)\cup\cdots\cup(B\cap A_n).
\]

Các phần giao này đôi một rời nhau. Vì vậy:

\[
\boxed{P(B)=\sum_{i=1}^{n}P(B\cap A_i).}
\]

Nếu xác suất có điều kiện đã được định nghĩa và `P(Aᵢ)>0`, ta có thể viết tiếp:

\[
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i).
\]

Đẳng thức này được gọi là công thức xác suất toàn phần. Nó giúp chia một bài toán phức tạp thành các trường hợp rời nhau, chẳng hạn phân tích lỗi theo loại thiết bị hoặc phân nhóm đầu vào theo kích thước.

## 9. Mô hình đồng khả năng và công thức đếm

Nếu không gian mẫu hữu hạn gồm N kết quả đơn và tất cả kết quả có xác suất bằng nhau, thì với biến cố A:

\[
\boxed{P(A)=\frac{|A|}{|\Omega|}.}
\]

Đây là công thức xác suất cổ điển. Nó không phải một tiên đề riêng; nó được suy ra từ các tiên đề khi các kết quả đơn đồng khả năng.

### Ví dụ

Một hộp có 5 viên bi đỏ và 3 viên bi xanh, chọn ngẫu nhiên một viên. Không gian mẫu gồm 8 viên bi riêng biệt và mỗi viên được chọn với xác suất như nhau. Biến cố chọn được bi đỏ có 5 kết quả thuận lợi:

\[
P(\text{đỏ})=\frac58.
\]

Nếu mỗi màu chỉ được xem như một kết quả mà không xét số lượng viên, hai màu không đồng khả năng. Khi đó không thể dùng tỷ lệ số màu thuận lợi trên tổng số màu để tính xác suất chọn được bi đỏ.

### Điều kiện phải kiểm tra

Trước khi dùng `|A|/|Ω|`, cần xác nhận:

- Ω hữu hạn và khác rỗng.
- Các kết quả đơn được mô hình hóa đầy đủ.
- Mọi kết quả đơn có cùng xác suất.

Nếu các kết quả không đồng khả năng, ta phải cộng xác suất của từng kết quả trong A hoặc dùng một mô hình xác suất phù hợp khác.

## 10. Đồng nhất thức De Morgan cho biến cố

Các phép toán trên biến cố tuân theo luật tập hợp. Đặc biệt:

\[
\boxed{(A\cup B)^c=A^c\cap B^c,}
\]

\[
\boxed{(A\cap B)^c=A^c\cup B^c.}
\]

Kết hợp với công thức biến cố đối, ta có:

\[
P((A\cup B)^c)=1-P(A\cup B).
\]

Do đó, nếu cần xác suất “không A và không B”, ta có thể tính:

\[
P(A^c\cap B^c)=1-P(A\cup B).
\]

Với nhiều biến cố, định luật De Morgan giúp chuyển đổi giữa “ít nhất một biến cố xảy ra” và “không biến cố nào xảy ra”. Đây là cách tính thường tiện hơn khi biến cố đối có cấu trúc đơn giản.

## 11. Ví dụ tổng hợp: kiểm tra ít nhất một lỗi

Một phép xử lý có hai bước. Gọi A là biến cố bước thứ nhất lỗi và B là biến cố bước thứ hai lỗi. Giả sử:

\[
P(A)=0,04,\quad P(B)=0,03,
\]

\[
P(A\cap B)=0,01.
\]

Xác suất có ít nhất một bước lỗi:

\[
\begin{aligned}
P(A\cup B)
&=P(A)+P(B)-P(A\cap B)\\
&=0,04+0,03-0,01\\
&=0,06.
\end{aligned}
\]

Vậy xác suất có ít nhất một lỗi là 6%. Xác suất không có bước nào lỗi là:

\[
P((A\cup B)^c)=1-0,06=0,94.
\]

Không thể tính `P(A∩B)` bằng `P(A)P(B)` nếu chưa có giả thiết độc lập. Giá trị phần giao 0,01 được cung cấp riêng trong ví dụ.

## 12. Những lỗi thường gặp

- **Coi ba tiên đề là ba công thức có thể dùng không cần điều kiện:** tiên đề cộng tính chỉ áp dụng trực tiếp cho các biến cố đôi một rời nhau.
- **Cộng xác suất của hai biến cố có giao:** phải trừ `P(A∩B)` để tránh đếm trùng.
- **Nhầm xung khắc với độc lập:** xung khắc nghĩa là không thể cùng xảy ra; độc lập là điều kiện xác suất khác. Hai khái niệm không đồng nghĩa.
- **Cho rằng xác suất bằng 0 luôn có nghĩa là sự kiện logic bất khả thi:** trong không gian mẫu liên tục, một kết quả đơn có thể có xác suất 0 dù vẫn thuộc Ω.
- **Dùng công thức `|A|/|Ω|` khi kết quả không đồng khả năng:** công thức này đòi hỏi mọi kết quả đơn có cùng xác suất.
- **Quên biến cố đối:** `P(Aᶜ)=1−P(A)`, không phải `1/P(A)`.
- **Dùng tính đơn điệu sai chiều:** nếu `A⊆B` thì `P(A)≤P(B)`.
- **Cho rằng tổng xác suất của các biến cố bất kỳ bằng 1:** tổng bằng 1 khi các biến cố tạo thành một phân hoạch của Ω.
- **Dùng bất đẳng thức hợp như một đẳng thức:** hợp các biến cố có thể chồng lấp nên tổng xác suất thường chỉ là cận trên.
- **Áp dụng xác suất toàn phần với các trường hợp không bao phủ Ω:** các biến cố phải tạo thành một phân hoạch.
- **Tự giả định độc lập để nhân xác suất:** các tiên đề cơ bản không suy ra độc lập; phải có giả thiết hoặc chứng minh riêng.
- **Nhầm phần giao và phần hợp:** `A∩B` là cả hai cùng xảy ra; `A∪B` là ít nhất một xảy ra.

## 13. Quy trình giải bài toán bằng tiên đề xác suất

Khi giải một bài toán xác suất cơ bản, hãy làm theo các bước:

1. **Mô tả phép thử:** xác định điều gì được thực hiện và kết quả được quan sát.
2. **Xây dựng không gian mẫu Ω:** liệt kê hoặc mô tả mọi kết quả có thể xảy ra.
3. **Xác định biến cố:** chuyển điều kiện của đề bài thành tập con của Ω.
4. **Kiểm tra mô hình:** xác định các biến cố thuộc 𝓕 và các kết quả đơn có đồng khả năng hay không.
5. **Chọn tiên đề hoặc hệ quả:** dùng không âm, chuẩn hóa, cộng tính, biến cố đối, tính đơn điệu, công thức cộng hoặc bất đẳng thức hợp.
6. **Phân hoạch nếu cần:** chia Ω thành các trường hợp rời nhau để cộng xác suất.
7. **Tránh giả thiết chưa được cho:** không tự xem hai biến cố là độc lập và không tự xem kết quả là đồng khả năng.
8. **Kiểm tra kết quả:** xác suất phải nằm trong `[0,1]`; các biến cố bao phủ Ω phải có tổng xác suất bằng 1.

| Dấu hiệu của bài toán | Công cụ phù hợp |
|---|---|
| “Không xảy ra A” | `P(Aᶜ)=1−P(A)` |
| `A⊆B` | Tính đơn điệu `P(A)≤P(B)` |
| “A hoặc B” | Công thức cộng hai biến cố |
| A và B xung khắc | Cộng xác suất trực tiếp |
| “Ít nhất một trong nhiều lỗi” | Bất đẳng thức hợp hoặc biến cố đối |
| Chia thành các trường hợp loại trừ nhau và đầy đủ | Phân hoạch và quy tắc xác suất toàn phần |
| Kết quả đơn hữu hạn, đồng khả năng | Tỷ lệ số kết quả thuận lợi |

## 14. Bài tập tự kiểm tra

**Bài 1 – Tiên đề.** Phát biểu ba tiên đề Kolmogorov. Nêu rõ điều kiện cần có trong tiên đề cộng tính đếm được.

**Bài 2 – Biến cố rỗng.** Dùng các tiên đề để chứng minh `P(∅)=0`.

**Bài 3 – Biến cố đối.** Nếu xác suất một gói tin bị mất là 0,008, xác suất gói tin không bị mất là bao nhiêu? Nêu công thức đã dùng.

**Bài 4 – Tính đơn điệu.** Giả sử `A⊆B`, `P(A)=0,2` và `P(B)=0,6`. Tính `P(B\A)` và giải thích vì sao kết quả không âm.

**Bài 5 – Công thức cộng.** Cho `P(A)=0,4`, `P(B)=0,5` và `P(A∩B)=0,15`. Tính `P(A∪B)`.

**Bài 6 – Xung khắc.** Hai biến cố A và B xung khắc, với `P(A)=0,25`, `P(B)=0,35`. Tính xác suất hợp và giải thích vì sao không cần trừ phần giao.

**Bài 7 – Bất đẳng thức hợp.** Một chương trình có 5 loại lỗi với xác suất tương ứng `0,01; 0,02; 0,015; 0,005; 0,01`. Dùng bất đẳng thức hợp để chặn xác suất xuất hiện ít nhất một loại lỗi.

**Bài 8 – Phân hoạch.** Một xúc xắc được chia thành ba nhóm kết quả `{1,2}`, `{3,4}`, `{5,6}`. Xác minh đây là phân hoạch và tính tổng xác suất của ba biến cố.

**Bài 9 – Đồng khả năng.** Một hộp có 4 bi đỏ, 3 bi xanh và 5 bi trắng. Chọn ngẫu nhiên một viên. Tính xác suất chọn bi xanh và nêu lý do có thể dùng tỷ lệ số phần tử.

**Bài tập tổng hợp:** Một hệ thống có ba dịch vụ A, B, C. Xác suất mỗi dịch vụ gặp lỗi lần lượt là `0,02`, `0,03`, `0,04`; xác suất giao từng cặp được cho là `P(A∩B)=0,005`, `P(A∩C)=0,01`, `P(B∩C)=0,008`; và `P(A∩B∩C)=0,002`. Hãy tính xác suất ít nhất một dịch vụ lỗi bằng nguyên lý bao hàm–loại trừ cho ba biến cố. Sau đó dùng bất đẳng thức hợp để đưa ra một cận trên và so sánh với kết quả chính xác. Giải thích vì sao không thể nhân ba xác suất riêng lẻ nếu chưa biết các dịch vụ độc lập.

Các tiên đề Kolmogorov là nền móng của xác suất: xác suất không âm, toàn bộ không gian mẫu có xác suất 1 và các biến cố rời nhau có tính cộng. Từ đó suy ra xác suất biến cố rỗng, biến cố đối, tính đơn điệu, công thức cộng, bất đẳng thức hợp và quy tắc phân hoạch. Khi áp dụng, hãy xác định rõ quan hệ giữa các biến cố và kiểm tra giả thiết đồng khả năng hoặc độc lập thay vì tự mặc định chúng.
