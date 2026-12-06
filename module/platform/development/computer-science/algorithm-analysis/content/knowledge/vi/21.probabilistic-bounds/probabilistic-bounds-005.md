# Cận xác suất

## Chặn xác suất hợp các biến cố mà không cần giả định độc lập

Khi một thuật toán có nhiều bước ngẫu nhiên, lỗi toàn cục thường xảy ra nếu ít nhất một trong nhiều sự kiện bất lợi xuất hiện. Ví dụ, một phép kiểm tra có thể cho kết quả sai, một mẫu có thể bỏ sót phần tử quan trọng, một truy vấn có thể vượt giới hạn thời gian hoặc một cặp khóa có thể va chạm. Muốn bảo đảm thuật toán thành công, ta cần chặn xác suất hợp của tất cả các biến cố bất lợi.

**Bất đẳng thức hợp** (union bound, hay bất đẳng thức Boole) cho một cách chặn đơn giản:

\[
\boxed{
\Pr\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}\Pr(A_i)
}
\]

Bất đẳng thức đúng với mọi tập biến cố trên cùng một không gian xác suất; không cần các biến cố độc lập, độc lập từng cặp hoặc xung khắc. Nếu mỗi biến cố có xác suất không quá \(\varepsilon_i\), xác suất ít nhất một biến cố xảy ra không vượt quá tổng các \(\varepsilon_i\), và luôn có thể chặn thêm bởi 1.

Bài học thuộc chương **Cận xác suất** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bất đẳng thức hợp là công cụ cơ bản để chuyển các bảo đảm xác suất cục bộ thành bảo đảm cho toàn bộ thuật toán, kể cả khi các bước dùng chung dữ liệu hoặc phụ thuộc vào lịch sử thực thi.

Sau bài học, người học có thể:

- Phát biểu bất đẳng thức hợp cho hữu hạn và đếm được nhiều biến cố.
- Chứng minh bất đẳng thức bằng tính dưới cộng của xác suất hoặc biến chỉ báo.
- Giải thích vì sao không cần giả định độc lập.
- Chặn xác suất ít nhất một lỗi từ các cận xác suất riêng lẻ.
- Phân biệt xác suất hợp với kỳ vọng số biến cố xảy ra.
- Nhận diện khi nào union bound chặt và khi nào nó lỏng.
- Dùng xác suất có điều kiện để xử lý các bước ngẫu nhiên phụ thuộc hoặc thích nghi.
- Kết hợp union bound với Markov và các cận đuôi khác.
- Sử dụng các bất đẳng thức Bonferroni khi biết thêm xác suất giao.
- Phân bổ ngân sách lỗi cho nhiều thành phần của thuật toán.
- Áp dụng cận hợp vào va chạm băm, lấy mẫu, kiểm tra ngẫu nhiên và hệ thống nhiều bước.
- Nêu rõ mô hình xác suất và giới hạn của kết luận.

## 1. Biến cố và hợp của các biến cố

Một phép thử ngẫu nhiên được mô tả bằng không gian mẫu \(\Omega\). Mỗi biến cố A là một tập con của \(\Omega\). Biến cố A xảy ra khi kết quả của phép thử thuộc A.

Với các biến cố \(A_1,A_2,\ldots,A_n\), hợp của chúng là:

\[
A_1\cup A_2\cup\cdots\cup A_n
\]

Hợp xảy ra khi **ít nhất một** trong các biến cố thành phần xảy ra. Vì vậy:

\[
\omega\in\bigcup_{i=1}^{n}A_i
\quad\Longleftrightarrow\quad
\exists i:\omega\in A_i
\]

Trong phân tích thuật toán, ta thường định nghĩa:

- \(A_i\): bước i xảy ra lỗi.
- \(B_i\): phép kiểm tra thứ i bỏ sót trường hợp cần phát hiện.
- \(C_{xy}\): cặp khóa x,y va chạm.
- \(D_i\): tác vụ i vượt ngưỡng thời gian.
- \(E_i\): lần lấy mẫu thứ i không chứa phần tử cần thiết.

Nếu thuật toán chỉ thất bại khi có ít nhất một sự kiện bất lợi, biến cố thất bại toàn cục là hợp của các biến cố đó.

### 1.1. Hợp không yêu cầu các biến cố rời nhau

Hai biến cố có thể xảy ra đồng thời. Ví dụ, trong cùng một lần chạy, bước 2 và bước 5 đều có thể thất bại. Hợp vẫn chỉ là sự kiện “có ít nhất một lỗi”.

Nếu cộng xác suất từng biến cố, một kết quả có nhiều biến cố cùng xảy ra có thể được tính nhiều lần. Union bound chấp nhận việc đếm thừa này để tạo ra một cận trên đơn giản.

### 1.2. Phân biệt hợp và giao

- \(A\cup B\): A hoặc B hoặc cả hai xảy ra.
- \(A\cap B\): A và B cùng xảy ra.
- \(A^c\): A không xảy ra.

Union bound chặn xác suất hợp. Nó không trực tiếp cho xác suất giao. Muốn chặn giao, có thể dùng:

\[
P(A\cap B)\le\min(P(A),P(B))
\]

vì giao là tập con của từng biến cố.

### 1.3. Biến cố thành công và thất bại

Nếu thuật toán thành công khi không có biến cố bất lợi nào xảy ra, ta có:

\[
\text{Success}
=\left(\bigcup_{i=1}^{n}A_i\right)^c
\]

Theo quy tắc phần bù:

\[
P(\text{Success})
=1-P\left(\bigcup_{i=1}^{n}A_i\right)
\]

Do đó, một cận trên cho xác suất hợp sẽ trở thành cận dưới cho xác suất thành công.

## 2. Phát biểu bất đẳng thức hợp

Với mọi biến cố hữu hạn \(A_1,\ldots,A_n\):

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i)
}
\]

Vì xác suất không vượt quá 1, có thể viết dạng hữu ích hơn:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le
\min\left(1,\sum_{i=1}^{n}P(A_i)\right)
}
\]

Nếu đã biết các cận \(P(A_i)\le\varepsilon_i\), suy ra:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\min\left(1,\sum_{i=1}^{n}\varepsilon_i\right)
\]

Đây là dạng thường dùng nhất khi phân tích xác suất lỗi của thuật toán.

### 2.1. Ví dụ trực tiếp

Một thuật toán có bốn loại sự kiện lỗi với các xác suất:

\[
P(A_1)\le0.01,\quad
P(A_2)\le0.02,\quad
P(A_3)\le0.005,\quad
P(A_4)\le0.015
\]

Không cần biết các sự kiện có phụ thuộc nhau hay không:

\[
\begin{aligned}
P(A_1\cup A_2\cup A_3\cup A_4)
&\le0.01+0.02+0.005+0.015\\
&=0.05
\end{aligned}
\]

Vậy xác suất ít nhất một loại lỗi xảy ra không quá 5%. Nếu thuật toán chỉ thất bại khi một trong các sự kiện này xảy ra, xác suất thành công ít nhất là 95%.

### 2.2. Khi tổng cận lớn hơn 1

Giả sử có 20 biến cố, mỗi biến cố có xác suất không quá 0.1. Tổng các cận bằng 2. Union bound cho:

\[
P\left(\bigcup_i A_i\right)\le2
\]

Nhưng xác suất luôn không vượt quá 1, nên kết quả có ích hơn là:

\[
P\left(\bigcup_i A_i\right)\le1
\]

Cận 1 là đúng nhưng không cung cấp thông tin về mức độ rủi ro. Điều đó có nghĩa union bound có thể quá lỏng khi số biến cố lớn hoặc xác suất thành phần chưa đủ nhỏ.

## 3. Chứng minh bằng tính dưới cộng của xác suất

Với hai biến cố A và B:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

Vì \(P(A\cap B)\ge0\):

\[
P(A\cup B)\le P(A)+P(B)
\]

Áp dụng lặp lại cho nhiều biến cố:

\[
\begin{aligned}
P\left(\bigcup_{i=1}^{n}A_i\right)
&=P\left(\left(\bigcup_{i=1}^{n-1}A_i\right)\cup A_n\right)\\
&\le P\left(\bigcup_{i=1}^{n-1}A_i\right)+P(A_n)\\
&\le\sum_{i=1}^{n}P(A_i)
\end{aligned}
\]

Bước cuối dùng quy nạp. Đây là chứng minh ngắn gọn cho trường hợp hữu hạn.

### 3.1. Ý nghĩa của việc trừ phần giao

Trong công thức hai biến cố, phần giao được trừ vì nếu A và B cùng xảy ra thì phép cộng \(P(A)+P(B)\) đã đếm kết quả đó hai lần.

Union bound bỏ qua phần trừ này. Vì xác suất giao không âm, bỏ phần trừ tạo ra một cận trên hợp lệ, dù có thể không chặt.

### 3.2. Trường hợp các biến cố xung khắc

Nếu các biến cố đôi một xung khắc:

\[
A_i\cap A_j=\varnothing\quad(i\ne j)
\]

thì xác suất hợp bằng tổng xác suất:

\[
P\left(\bigcup_iA_i\right)=\sum_iP(A_i)
\]

Trong trường hợp này, union bound đạt dấu bằng. Không cần độc lập; các biến cố xung khắc với nhau là một cấu trúc khác với độc lập.

### 3.3. Chứng minh bằng bao hàm tập hợp

Với mọi kết quả \(\omega\), nếu \(\omega\) thuộc hợp của các A_i thì nó thuộc ít nhất một A_i. Vì vậy, khi đếm xác suất bằng cách cộng xác suất thành phần, mọi kết quả thuộc hợp được đếm ít nhất một lần. Một số kết quả có thể được đếm nhiều lần, nên tổng xác suất thành phần không nhỏ hơn xác suất hợp.

Lập luận này là trực giác tập hợp của tính dưới cộng.

## 4. Chứng minh bằng biến chỉ báo

Một cách chứng minh khác rất hữu ích trong phân tích thuật toán là dùng biến chỉ báo.

Định nghĩa:

\[
I_i=
\begin{cases}
1 & \text{nếu }A_i\text{ xảy ra}\\
0 & \text{nếu }A_i\text{ không xảy ra}
\end{cases}
\]

Đặt:

\[
N=\sum_{i=1}^{n}I_i
\]

N là số biến cố xảy ra.

Biến cố hợp xảy ra khi và chỉ khi N ít nhất bằng 1:

\[
\left\{\bigcup_iA_i\right\}=\{N\ge1\}
\]

Với mọi số nguyên không âm N:

\[
\mathbf{1}_{\{N\ge1\}}\le N
\]

Lấy kỳ vọng:

\[
\begin{aligned}
P\left(\bigcup_iA_i\right)
&=E[\mathbf{1}_{\{N\ge1\}}]\\
&\le E[N]\\
&=E\left[\sum_iI_i\right]\\
&=\sum_iE[I_i]\\
&=\sum_iP(A_i)
\end{aligned}
\]

Ta thu được union bound.

### 4.1. Không cần độc lập ở bước nào?

Tính tuyến tính:

\[
E\left[\sum_iI_i\right]=\sum_iE[I_i]
\]

đúng dù các biến chỉ báo phụ thuộc nhau. Chứng minh không dùng tích xác suất hoặc phân rã phân bố chung. Vì vậy, không cần giả định độc lập.

### 4.2. Ý nghĩa của N

N đếm số sự kiện xảy ra, còn biến chỉ báo của hợp chỉ cho biết có ít nhất một sự kiện xảy ra hay không.

Ví dụ, nếu ba sự kiện cùng xảy ra thì N = 3, nhưng biến chỉ báo của hợp vẫn bằng 1. Do đó:

\[
P(N\ge1)\le E[N]
\]

Khi nhiều sự kiện thường xảy ra đồng thời, kỳ vọng N có thể lớn hơn nhiều so với xác suất hợp. Đây là một lý do union bound có thể lỏng.

### 4.3. Chặn số sự kiện vượt ngưỡng

Cũng từ N, bất đẳng thức Markov cho mọi t > 0:

\[
P(N\ge t)\le\frac{E[N]}{t}
=\frac{\sum_iP(A_i)}{t}
\]

Union bound là trường hợp ngưỡng t = 1. Nếu mục tiêu là chặn ít nhất k sự kiện xảy ra, có thể dùng dạng Markov này.

## 5. Vì sao không cần giả định độc lập?

Union bound chỉ dùng hai sự thật:

1. Xác suất của một biến cố không âm.
2. Xác suất của hợp không lớn hơn tổng xác suất các biến cố thành phần.

Không có bước nào yêu cầu:

\[
P(A_i\cap A_j)=P(A_i)P(A_j)
\]

Đó mới là điều kiện độc lập của một cặp biến cố.

### 5.1. Ví dụ các biến cố phụ thuộc hoàn toàn

Giả sử A và B là cùng một biến cố, nên A = B và:

\[
P(A)=P(B)=0.2
\]

Khi đó:

\[
P(A\cup B)=0.2
\]

Union bound cho:

\[
P(A\cup B)\le0.2+0.2=0.4
\]

Cận đúng nhưng lỏng gấp đôi xác suất thực.

### 5.2. Ví dụ các biến cố phụ thuộc theo hướng đối nghịch

Giả sử B = A^c và P(A) = 0.4. Khi đó:

\[
P(A\cup B)=1
\]

và:

\[
P(A)+P(B)=0.4+0.6=1
\]

Union bound đạt dấu bằng dù hai biến cố phụ thuộc và xung khắc.

### 5.3. Ví dụ các biến cố độc lập

Nếu A và B độc lập:

\[
P(A\cup B)=P(A)+P(B)-P(A)P(B)
\]

Union bound bỏ phần giao:

\[
P(A\cup B)\le P(A)+P(B)
\]

Cả hai công thức đều đúng, nhưng công thức dùng độc lập cho giá trị chính xác hơn. Union bound vẫn hợp lệ nếu không biết hoặc không muốn dùng giả định độc lập.

### 5.4. Không được suy ra độc lập từ union bound

Việc một phép chứng minh dùng union bound không nói gì về tính độc lập của các biến cố. Chúng có thể độc lập, phụ thuộc, xung khắc hoặc giống hệt nhau.

Điều cần kiểm tra là xác suất từng biến cố hoặc cận trên của chúng, không phải quan hệ độc lập.

## 6. Hữu hạn và đếm được nhiều biến cố

Union bound cũng đúng với một dãy đếm được các biến cố \(A_1,A_2,\ldots\):

\[
\boxed{
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}P(A_i)
}
\]

Vế phải có thể là vô hạn; khi đó cận vẫn đúng nhưng không hữu ích. Nếu tổng xác suất hữu hạn và nhỏ, ta có một bảo đảm xác suất hữu ích.

### 6.1. Lập luận từ hợp hữu hạn

Đặt:

\[
U_n=\bigcup_{i=1}^{n}A_i
\]

Khi n tăng, \(U_n\) là dãy biến cố tăng và:

\[
\bigcup_{i=1}^{\infty}A_i
=\bigcup_{n=1}^{\infty}U_n
\]

Tính liên tục từ dưới của xác suất cho:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
=\lim_{n\to\infty}P(U_n)
\]

Với mỗi n, áp dụng union bound hữu hạn:

\[
P(U_n)\le\sum_{i=1}^{n}P(A_i)
\]

Lấy giới hạn, ta được bất đẳng thức đếm được.

### 6.2. Ví dụ sự kiện lỗi theo thời gian

Một dịch vụ chạy vô hạn nhiều chu kỳ. Gọi A_i là biến cố chu kỳ i có lỗi nghiêm trọng. Nếu:

\[
P(A_i)\le\frac{1}{2^{i+2}}
\]

thì:

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}\frac{1}{2^{i+2}}
=\frac14
\]

Đây là cận xác suất có ít nhất một lỗi trong toàn bộ chuỗi chu kỳ theo mô hình đã cho. Các chu kỳ không cần độc lập.

### 6.3. Tổng xác suất không hội tụ

Nếu tổng \(\sum_iP(A_i)\) phân kỳ, union bound đếm được chỉ cho cận vô hạn và không cung cấp thông tin. Điều đó không có nghĩa hợp chắc chắn xảy ra; chỉ có nghĩa cận này chưa đủ mạnh.

## 7. Cận cho nhiều lỗi của thuật toán

Giả sử một thuật toán gồm n bước. Bước i có thể mắc lỗi với biến cố A_i. Nếu thuật toán sai khi có ít nhất một bước lỗi, biến cố thất bại toàn cục là:

\[
F=\bigcup_{i=1}^{n}A_i
\]

Nếu từng bước thỏa:

\[
P(A_i)\le\varepsilon_i
\]

thì:

\[
P(F)\le\sum_{i=1}^{n}\varepsilon_i
\]

Nếu tất cả bước có cùng cận \(\varepsilon\):

\[
\boxed{P(F)\le n\varepsilon}
\]

và:

\[
P(\text{thành công})\ge1-n\varepsilon
\]

Cận thành công chỉ hữu ích khi \(n\varepsilon\le1\); nếu không, có thể dùng cận dưới tầm thường bằng 0.

### 7.1. Ví dụ chia ngân sách lỗi

Một thuật toán có 100 phép kiểm tra ngẫu nhiên. Mỗi phép kiểm tra có xác suất bỏ sót lỗi không quá \(10^{-5}\). Khi đó:

\[
P(\text{ít nhất một lần bỏ sót})
\le100\cdot10^{-5}=10^{-3}
\]

Vậy xác suất không có lần bỏ sót nào ít nhất là 0.999.

Không cần các phép kiểm tra độc lập. Chúng có thể dùng chung mẫu ngẫu nhiên hoặc dữ liệu trung gian.

### 7.2. Ngân sách lỗi không đều

Nếu các bước có mức độ quan trọng khác nhau, không nhất thiết phân bổ cùng một \(\varepsilon\). Ta có thể chọn các ngân sách \(\varepsilon_i\) sao cho:

\[
\sum_i\varepsilon_i\le\delta
\]

Khi đó xác suất lỗi toàn cục không quá \(\delta\).

Có thể dành ngân sách nhỏ hơn cho bước quan trọng hoặc khó khôi phục, miễn từng cận xác suất được chứng minh.

### 7.3. Lỗi của các thành phần độc lập về mặt thiết kế

Ngay cả khi các thành phần được phát triển riêng, lỗi xác suất của chúng không tự động độc lập. Nếu chúng dùng chung dữ liệu, seed, trạng thái hoặc môi trường, các biến cố có thể phụ thuộc.

Union bound cho phép ghép bảo đảm mà không phải chứng minh các thành phần độc lập.

## 8. Xác suất có điều kiện và các bước thích nghi

Trong thuật toán ngẫu nhiên, bước sau thường phụ thuộc vào lịch sử các bước trước. Ta có thể vẫn dùng union bound.

Giả sử \(\mathcal{F}_{i-1}\) biểu diễn toàn bộ thông tin có trước bước i. Nếu với mọi lịch sử có thể xảy ra:

\[
P(A_i\mid\mathcal{F}_{i-1})\le\varepsilon_i
\]

thì lấy kỳ vọng hai vế:

\[
P(A_i)
=E[P(A_i\mid\mathcal{F}_{i-1})]
\le\varepsilon_i
\]

Sau đó:

\[
P\left(\bigcup_iA_i\right)\le\sum_i\varepsilon_i
\]

Cách làm này xử lý được các bước ngẫu nhiên có điều kiện, không cần chúng độc lập.

### 8.1. Lựa chọn phụ thuộc lịch sử

Ví dụ, thuật toán chọn pivot dựa trên cấu trúc phân vùng hiện tại. Phân bố của pivot ở bước sau phụ thuộc kết quả trước đó. Nếu tại mỗi bước, xác suất chọn một pivot gây sự kiện xấu được chặn có điều kiện bởi \(\varepsilon_i\), ta có thể chặn xác suất ít nhất một bước xấu bằng tổng các cận.

Cần định nghĩa chính xác A_i và lịch sử trước bước i. Không nên giả định mỗi bước có cùng phân bố như bước đầu.

### 8.2. Bước có thể không được thực hiện

Nếu thuật toán có thể dừng trước bước i, định nghĩa A_i là “bước i được thực hiện và gây lỗi”. Gọi \(R_i\) là biến cố bước i được thực hiện.

Nếu:

\[
P(\text{lỗi ở bước i}\mid\mathcal{F}_{i-1},R_i)\le\varepsilon_i
\]

thì:

\[
\begin{aligned}
P(A_i)
&=E[\mathbf{1}_{R_i}
P(\text{lỗi ở bước i}\mid\mathcal{F}_{i-1},R_i)]\\
&\le\varepsilon_iP(R_i)\\
&\le\varepsilon_i
\end{aligned}
\]

Do đó union bound vẫn cho cận \(\sum_i\varepsilon_i\).

### 8.3. Khi cận có điều kiện chỉ đúng trung bình

Nếu chỉ biết xác suất lỗi trung bình theo một số lịch sử, cần diễn đạt cẩn thận. Một cận có điều kiện không đúng trên mọi lịch sử có thể không cung cấp bảo đảm đồng đều như mong muốn.

Hãy xác định liệu \(\varepsilon_i\) là:

- Cận cho mọi lịch sử trước bước i.
- Cận trung bình theo lịch sử.
- Cận chỉ đúng khi một điều kiện trạng thái được thỏa mãn.

Sau đó suy ra cận vô điều kiện tương ứng, thay vì bỏ qua điều kiện.

## 9. Union bound và xác suất va chạm

Một ứng dụng quen thuộc là chặn xác suất có ít nhất một cặp va chạm.

Giả sử có n khóa. Với mỗi cặp không thứ tự \(\{i,j\}\), đặt A_ij là biến cố hai khóa cùng bucket. Nếu:

\[
P(A_{ij})\le\frac1m
\]

thì có \(\binom n2\) cặp. Union bound cho:

\[
P(\text{có ít nhất một va chạm})
\le\binom n2\frac1m
\]

Hay:

\[
\boxed{
P(\text{va chạm bất kỳ})
\le\min\left(1,\frac{n(n-1)}{2m}\right)
}
\]

Không cần các biến cố va chạm theo cặp độc lập.

### 9.1. Ví dụ số

Có n = 20 khóa và m = 1.000 bucket. Nếu mỗi cặp va chạm với xác suất không quá 1/1.000:

\[
P(\text{có va chạm})
\le\frac{\binom{20}{2}}{1000}
=\frac{190}{1000}=0.19
\]

Cận cho biết xác suất có ít nhất một cặp va chạm không quá 19%. Xác suất thật có thể thấp hơn.

### 9.2. Tại sao không cần độc lập giữa các cặp?

Hai biến cố va chạm A_12 và A_13 cùng phụ thuộc vào bucket của khóa 1. Chúng không nhất thiết độc lập. Union bound chỉ cộng xác suất riêng lẻ nên vẫn áp dụng.

### 9.3. Chọn m để đạt mục tiêu

Muốn xác suất có va chạm không quá \(\delta\), có thể yêu cầu:

\[
\binom n2\frac1m\le\delta
\]

Suy ra một điều kiện đủ:

\[
m\ge\frac{n(n-1)}{2\delta}
\]

Đây là điều kiện đủ từ union bound, không nhất thiết là kích thước tối ưu. Nếu có cấu trúc xác suất mạnh hơn, có thể tìm cận tốt hơn.

## 10. Union bound trong lấy mẫu và kiểm tra ngẫu nhiên

Một thuật toán có thể kiểm tra nhiều thuộc tính hoặc lấy nhiều mẫu. Nếu bất kỳ phép kiểm tra nào bỏ sót lỗi, toàn bộ thủ tục có thể đưa ra kết luận sai.

Giả sử có k phép kiểm tra, và B_i là biến cố phép kiểm tra i bỏ sót lỗi. Nếu:

\[
P(B_i)\le\varepsilon_i
\]

thì:

\[
P(\text{ít nhất một lần bỏ sót})
\le\sum_{i=1}^{k}\varepsilon_i
\]

### 10.1. Kiểm tra lặp lại

Nếu cùng một kiểm tra được chạy nhiều lần, các lần chạy có thể sử dụng mẫu hoặc seed phụ thuộc nhau. Nếu mỗi lần có cận lỗi có điều kiện \(\varepsilon_i\), union bound vẫn áp dụng.

Nếu muốn xác suất tất cả lần kiểm tra đều bỏ sót, đó là xác suất giao:

\[
P(B_1\cap\cdots\cap B_k)
\]

Union bound không trực tiếp tính giao. Trong trường hợp độc lập, có thể nhân xác suất, nhưng cần chứng minh độc lập đúng theo mô hình.

### 10.2. Nhiều thuộc tính cần bảo đảm

Giả sử một bộ kiểm tra xác suất xác minh đồng thời 50 thuộc tính. Nếu mỗi thuộc tính có xác suất báo sai không quá \(2\cdot10^{-4}\), xác suất ít nhất một thuộc tính bị báo sai không quá:

\[
50\cdot2\cdot10^{-4}=0.01
\]

Vì vậy xác suất mọi thuộc tính đều được xử lý đúng ít nhất là 0.99.

### 10.3. Kiểm tra trên dữ liệu phụ thuộc

Nếu các mẫu được lấy từ cùng một tập dữ liệu hoặc dùng chung một trạng thái ngẫu nhiên, các lỗi có thể tương quan. Không cần giả định các mẫu độc lập để áp dụng union bound; chỉ cần có cận xác suất cho từng biến cố lỗi.

## 11. Union bound cho nhiều truy vấn hoặc nhiều người dùng

Một hệ thống có thể phải đáp ứng nhiều truy vấn, phiên làm việc hoặc người dùng. Nếu mỗi truy vấn có xác suất vượt ngưỡng nhỏ, xác suất có ít nhất một truy vấn vượt ngưỡng được chặn bằng tổng các xác suất riêng.

Giả sử Q_i là biến cố truy vấn i có độ trễ lớn hơn L:

\[
P(Q_i)\le\varepsilon_i
\]

Với N truy vấn:

\[
P(\exists i:Q_i)
\le\sum_{i=1}^{N}\varepsilon_i
\]

Nếu mọi truy vấn có cùng cận \(\varepsilon\):

\[
P(\text{có truy vấn vượt L})\le N\varepsilon
\]

### 11.1. Cận cho từng yêu cầu và cận toàn hệ thống

Cận 99,9% cho một yêu cầu không đồng nghĩa cận 99,9% cho một lô gồm hàng nghìn yêu cầu.

Nếu có N yêu cầu và xác suất lỗi từng yêu cầu là \(\varepsilon\), union bound cho cận toàn lô Nε. Khi N tăng, ngân sách lỗi cho mỗi yêu cầu cần giảm nếu muốn giữ xác suất lỗi toàn lô cố định.

### 11.2. Chia ngân sách theo nhóm

Có thể chia truy vấn thành nhóm theo mức độ quan trọng. Nếu nhóm g có N_g yêu cầu và mỗi yêu cầu có cận \(\varepsilon_g\), thì:

\[
P(\text{có lỗi bất kỳ})
\le\sum_gN_g\varepsilon_g
\]

Cách chia nhóm giúp quản lý ngân sách lỗi, nhưng mỗi cận thành phần vẫn cần được chứng minh.

## 12. Union bound và nhiều vòng lặp

Một vòng lặp có thể thực hiện tối đa T lần. Gọi A_i là biến cố vòng lặp thứ i vi phạm một điều kiện bất biến hoặc gây lỗi.

Nếu mỗi lần có cận:

\[
P(A_i)\le\varepsilon
\]

thì:

\[
P(\text{ít nhất một vi phạm})\le T\varepsilon
\]

Điều này đúng dù trạng thái vòng lặp i phụ thuộc mọi vòng lặp trước.

### 12.1. Vòng lặp có số lần chạy cố định

Nếu T là hằng số hoặc được chặn xác định, áp dụng trực tiếp union bound.

Ví dụ, một thuật toán thực hiện 500 lần cập nhật ngẫu nhiên. Nếu mỗi cập nhật có xác suất vi phạm không quá \(10^{-7}\), xác suất có ít nhất một vi phạm không quá:

\[
500\cdot10^{-7}=5\cdot10^{-5}
\]

### 12.2. Vòng lặp có số lần chạy ngẫu nhiên

Nếu số lần lặp N là biến ngẫu nhiên, không nên thay T bằng \(E[N]\) một cách máy móc. Có thể chia theo sự kiện N vượt ngưỡng T:

\[
P(\text{có lỗi})
\le P(N>T)+P(\text{có lỗi trong T bước đầu})
\]

Nếu mỗi bước trong T bước có cận \(\varepsilon\), thì:

\[
P(\text{có lỗi})
\le P(N>T)+T\varepsilon
\]

Cách này tách rủi ro chạy quá nhiều bước khỏi rủi ro lỗi trong các bước được xét.

Nếu có cận xác suất có điều kiện cho từng bước và có thể đánh chỉ số đến vô hạn với tổng ngân sách hội tụ, cũng có thể áp dụng union bound đếm được.

## 13. Cận Bonferroni: cải thiện khi biết xác suất giao

Union bound chỉ dùng xác suất từng biến cố. Nếu biết thêm xác suất giao từng cặp, ta có thể thu được cận chặt hơn.

Với hai biến cố:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B)
\]

Với n biến cố, đặt:

\[
S_1=\sum_iP(A_i)
\]

và:

\[
S_2=\sum_{i<j}P(A_i\cap A_j)
\]

Bất đẳng thức Bonferroni bậc hai cho cận dưới:

\[
\boxed{
S_1-S_2\le P\left(\bigcup_iA_i\right)
}
\]

Cận trên bậc một chính là union bound:

\[
P\left(\bigcup_iA_i\right)\le S_1
\]

Vì vậy:

\[
S_1-S_2
\le P\left(\bigcup_iA_i\right)
\le S_1
\]

### 13.1. Ý nghĩa

S_1 cộng xác suất các biến cố và đếm thừa các phần giao. S_2 trừ đi phần giao từng cặp. Với các giao bậc cao hơn, một kết quả có thể được trừ và cộng nhiều lần; bất đẳng thức Bonferroni bảo đảm chiều cận đúng khi dừng ở số hạng thích hợp.

### 13.2. Ví dụ ba biến cố

Giả sử:

\[
P(A_1)=P(A_2)=P(A_3)=0.1
\]

và mọi giao đôi có xác suất 0.02. Khi đó:

\[
S_1=0.3,\quad S_2=3\cdot0.02=0.06
\]

Ta có:

\[
0.24\le P(A_1\cup A_2\cup A_3)\le0.3
\]

Nếu biết thêm giao ba, có thể dùng công thức bao hàm – loại trừ chính xác:

\[
P(A_1\cup A_2\cup A_3)
=S_1-S_2+P(A_1\cap A_2\cap A_3)
\]

### 13.3. Khi nào đáng dùng?

Nếu các biến cố chồng lấp mạnh, union bound có thể rất lỏng. Nếu có thể tính hoặc chặn các giao đôi, Bonferroni cho thêm thông tin. Tuy nhiên, tính xác suất giao có thể khó hơn nhiều so với tính xác suất từng biến cố.

## 14. So sánh union bound với công thức độc lập

Nếu các biến cố \(A_1,\ldots,A_n\) độc lập toàn bộ, xác suất không biến cố nào xảy ra là:

\[
P\left(\bigcap_iA_i^c\right)
=\prod_i(1-P(A_i))
\]

Do đó:

\[
P\left(\bigcup_iA_i\right)
=1-\prod_i(1-P(A_i))
\]

Công thức này thường chính xác hơn union bound, nhưng cần giả định độc lập toàn bộ.

### 14.1. Với xác suất nhỏ

Nếu các xác suất p_i đều nhỏ, tổng \(\sum_i p_i\) có thể xấp xỉ xác suất hợp khi phần giao ít ảnh hưởng. Tuy nhiên, xấp xỉ này cần được biện minh bằng mô hình hoặc các cận giao.

Union bound vẫn là cận trên hợp lệ mà không cần xấp xỉ.

### 14.2. Độc lập từng cặp chưa đủ cho công thức tích

Để viết:

\[
P\left(\bigcap_iA_i^c\right)=\prod_iP(A_i^c)
\]

cần độc lập toàn bộ của các biến cố, không chỉ độc lập từng cặp. Độc lập từng cặp không luôn kéo theo độc lập chung cho ba hay nhiều biến cố.

### 14.3. Chọn công cụ theo thông tin sẵn có

| Thông tin có | Công cụ phù hợp |
|---|---|
| Chỉ biết cận từng \(P(A_i)\) | Union bound |
| Biết xác suất giao đôi | Bonferroni bậc hai |
| Biết toàn bộ phân bố giao hoặc cấu trúc tương đương | Bao hàm – loại trừ |
| Các biến cố độc lập toàn bộ | Công thức tích phần bù |
| Cần chặn số biến cố xảy ra ít nhất k | Markov trên tổng biến chỉ báo |
| Cần cận đuôi mạnh và có điều kiện phù hợp | Chernoff, Hoeffding hoặc công cụ tập trung khác |

Không nên dùng một công cụ mạnh hơn nếu các giả định của nó chưa được chứng minh.

## 15. Phân bổ ngân sách xác suất

Giả sử thuật toán có các thành phần lỗi A_1,...,A_n và mục tiêu là:

\[
P\left(\bigcup_iA_i\right)\le\delta
\]

Một chiến lược là chọn các ngân sách \(\varepsilon_i\) sao cho:

\[
P(A_i)\le\varepsilon_i,\qquad
\sum_i\varepsilon_i\le\delta
\]

Khi đó xác suất lỗi toàn cục không vượt quá \(\delta\).

### 15.1. Phân bổ đều

Cách đơn giản nhất là:

\[
\varepsilon_i=\frac{\delta}{n}
\]

Nếu có 100 bước và muốn xác suất lỗi toàn bộ không quá \(10^{-6}\), mỗi bước cần cận lỗi không quá \(10^{-8}\).

### 15.2. Phân bổ không đều

Nếu chi phí để giảm xác suất lỗi ở mỗi bước khác nhau, có thể phân bổ ngân sách không đều. Ví dụ, một bước kiểm tra rẻ có thể được thiết kế với xác suất lỗi rất nhỏ; bước khác đắt hơn có thể nhận ngân sách lớn hơn.

Bài toán thiết kế có thể được viết:

- Chọn tham số \(\theta_i\) cho từng thành phần.
- Có cận lỗi \(p_i(\theta_i)\).
- Có chi phí \(c_i(\theta_i)\).
- Tối thiểu hóa tổng chi phí \(\sum_i c_i(\theta_i)\).
- Với ràng buộc \(\sum_i p_i(\theta_i)\le\delta\).

Union bound biến yêu cầu xác suất toàn cục thành ràng buộc ngân sách dễ quản lý.

### 15.3. Ngân sách theo mức ưu tiên

Một hệ thống có thể đặt ngân sách riêng cho:

- Tính đúng đắn của kết quả.
- Tính toàn vẹn dữ liệu.
- Thời gian phản hồi.
- Tính sẵn sàng.
- Lỗi trong các bước phụ trợ.

Tổng ngân sách vẫn phải nằm trong giới hạn mục tiêu nếu muốn chặn xác suất xảy ra bất kỳ sự kiện bất lợi nào.

## 16. Union bound trong phân tích thuật toán ngẫu nhiên

Một thuật toán ngẫu nhiên có thể thất bại theo nhiều cách. Ta định nghĩa các biến cố bất lợi để chia nhỏ bài toán.

Ví dụ, thuật toán gồm:

1. Lấy một mẫu dữ liệu.
2. Chọn một cấu trúc phân vùng.
3. Kiểm tra một tập điều kiện.
4. Ghép kết quả từ các nhánh.
5. Trả về lời giải.

Gọi A_i là biến cố bước i vi phạm điều kiện cần thiết. Nếu mỗi biến cố có cận xác suất \(\varepsilon_i\), xác suất thuật toán vi phạm ít nhất một điều kiện không vượt quá tổng.

### 16.1. Bảo đảm thành công

Nếu thuật toán chắc chắn đúng khi không có A_i nào xảy ra, thì:

\[
P(\text{thuật toán sai})
\le\sum_i\varepsilon_i
\]

và:

\[
P(\text{thuật toán đúng})
\ge1-\sum_i\varepsilon_i
\]

Đây là cách chứng minh một bảo đảm thành công với xác suất cao.

### 16.2. Phân rã lỗi phải đầy đủ

Union bound chỉ chặn các biến cố đã liệt kê. Nếu còn một nguyên nhân lỗi không nằm trong hợp, kết luận về lỗi toàn cục chưa được chứng minh.

Vì vậy, trước khi áp dụng bất đẳng thức, cần chứng minh:

\[
\text{Failure}\subseteq\bigcup_iA_i
\]

Nếu bao hàm này đúng, ta có:

\[
P(\text{Failure})
\le P\left(\bigcup_iA_i\right)
\le\sum_iP(A_i)
\]

Nếu không chứng minh được bao hàm, việc cộng xác suất các lỗi đã biết chưa đủ để bảo đảm thuật toán.

### 16.3. Các biến cố có thể không độc lập

Các bước có thể dùng chung seed, trạng thái, dữ liệu hoặc kết quả trung gian. Điều này không ảnh hưởng đến union bound. Nó chỉ ảnh hưởng đến khả năng dùng công thức chính xác hơn hoặc các cận tập trung yêu cầu độc lập.

## 17. Kết hợp union bound với các bất đẳng thức khác

Union bound thường là bước cuối sau khi đã chặn từng xác suất thành phần.

### 17.1. Kết hợp Markov

Nếu X_i là biến ngẫu nhiên không âm và A_i là biến cố \(X_i\ge t_i\), Markov cho:

\[
P(A_i)\le\frac{E[X_i]}{t_i}
\]

Union bound suy ra:

\[
P(\exists i:X_i\ge t_i)
\le\sum_i\frac{E[X_i]}{t_i}
\]

Không cần các X_i độc lập.

### 17.2. Kết hợp Chebyshev

Nếu X_i có kỳ vọng \(\mu_i\) và phương sai hữu hạn, Chebyshev cho:

\[
P(|X_i-\mu_i|\ge t_i)
\le\frac{\operatorname{Var}(X_i)}{t_i^2}
\]

Do đó:

\[
P(\exists i:|X_i-\mu_i|\ge t_i)
\le\sum_i\frac{\operatorname{Var}(X_i)}{t_i^2}
\]

Các biến ngẫu nhiên có thể phụ thuộc nhau; Chebyshev được áp dụng riêng cho từng biến rồi union bound ghép lại.

### 17.3. Kết hợp cận đuôi theo từng bước

Nếu mỗi bước có cận đuôi:

\[
P(X_i\ge t_i)\le q_i
\]

thì:

\[
P(\exists i:X_i\ge t_i)\le\sum_iq_i
\]

Cách này hữu ích khi cần bảo đảm mọi thành phần đều nằm dưới ngưỡng tương ứng.

## 18. Union bound không phải cận dưới

Union bound cho cận trên của xác suất hợp. Nó không cho biết hợp phải có xác suất ít nhất bằng tổng xác suất thành phần.

Ví dụ, nếu A_1 = A_2 = A và P(A)=0.2, thì:

\[
P(A_1\cup A_2)=0.2
\]

trong khi tổng xác suất bằng 0.4.

Một cận dưới đơn giản luôn đúng là:

\[
P\left(\bigcup_iA_i\right)\ge\max_iP(A_i)
\]

vì hợp chứa từng biến cố thành phần.

Nếu biết xác suất giao, có thể dùng Bonferroni hoặc bao hàm – loại trừ để có cận dưới tốt hơn.

### 18.1. Không suy ra xác suất chính xác

Từ \(P(A_i)\le\varepsilon_i\), ta chỉ có cận trên tổng. Không thể kết luận xác suất hợp bằng tổng, trừ khi có thêm điều kiện như các biến cố đôi một xung khắc.

### 18.2. Không suy ra xác suất các sự kiện cùng xảy ra

Union bound không cung cấp cận chính xác cho:

\[
P(A_1\cap\cdots\cap A_n)
\]

Đây là giao, không phải hợp. Cần dùng xác suất có điều kiện, cận giao hoặc giả định độc lập phù hợp.

## 19. Khi nào union bound lỏng?

Union bound có thể lỏng vì một kết quả thuộc nhiều biến cố thành phần bị tính nhiều lần trong tổng.

### 19.1. Các biến cố gần như trùng nhau

Nếu mọi A_i đều gần như cùng một sự kiện, hợp có xác suất gần bằng xác suất một biến cố, trong khi tổng có thể tăng theo n.

### 19.2. Nhiều biến cố xảy ra đồng thời

Nếu nhiều biến cố thường cùng xảy ra, kỳ vọng số biến cố \(E[N]\) có thể lớn hơn đáng kể xác suất \(P(N\ge1)\).

### 19.3. Số biến cố rất lớn

Ngay cả khi từng xác suất rất nhỏ, tổng có thể không còn nhỏ khi số biến cố tăng. Cần giảm xác suất thành phần, giảm số sự kiện hoặc dùng một phân tích cấu trúc mạnh hơn.

### 19.4. Cách cải thiện

Có thể cân nhắc:

- Tính các giao đôi và dùng Bonferroni.
- Dùng bao hàm – loại trừ nếu cấu trúc giao đủ đơn giản.
- Khai thác độc lập toàn bộ nếu đã chứng minh.
- Dùng bất đẳng thức tập trung nếu các biến có cấu trúc phù hợp.
- Gom các sự kiện phụ thuộc thành nhóm và phân tích theo cấu trúc.
- Định nghĩa lại sự kiện xấu để tránh đếm nhiều sự kiện gần tương đương, miễn phân rã lỗi vẫn đầy đủ.

Không nên làm cận phức tạp hơn nếu mục tiêu chỉ cần một bảo đảm đủ tốt và union bound đã đạt yêu cầu.

## 20. Những lỗi thường gặp

1. **Cho rằng union bound cần độc lập.** Bất đẳng thức đúng với mọi quan hệ phụ thuộc.
2. **Nhân xác suất thay vì cộng.** Tích xác suất liên quan đến giao của các biến cố độc lập, không phải hợp.
3. **Nhầm hợp với giao.** Hợp là ít nhất một sự kiện; giao là tất cả cùng xảy ra.
4. **Coi tổng xác suất là xác suất chính xác của hợp.** Tổng chỉ là cận trên nói chung.
5. **Quên chặn xác suất bởi 1.** Có thể viết min(1, tổng).
6. **Nhầm xung khắc với độc lập.** Hai biến cố xung khắc có xác suất dương thường phụ thuộc.
7. **Bỏ sót biến cố lỗi.** Phân rã lỗi phải bao phủ mọi cách thuật toán thất bại.
8. **Dùng cận từng bước nhưng không xác định nguồn ngẫu nhiên.** Mỗi xác suất phải được tính trong cùng mô hình xác suất phù hợp.
9. **Giả định các bước thích nghi có phân bố không đổi.** Cần dùng xác suất có điều kiện theo lịch sử.
10. **Dùng cận cho số bước cố định khi số bước là biến ngẫu nhiên.** Phải xử lý sự kiện dừng hoặc chặn số bước.
11. **Nhầm kỳ vọng số lỗi với xác suất có lỗi.** \(E[N]\) là số lỗi trung bình; \(P(N\ge1)\) là xác suất có ít nhất một lỗi.
12. **Dùng union bound để kết luận về giao.** Bất đẳng thức này chặn hợp.
13. **Dùng độc lập từng cặp như độc lập toàn bộ.** Công thức tích phần bù cho nhiều biến cố cần điều kiện mạnh hơn.
14. **Bỏ qua phần giao khi cần cận chặt.** Có thể dùng Bonferroni nếu biết xác suất giao.
15. **Diễn giải cận lớn hơn 1 như một xác suất.** Cần lấy min với 1; cận lớn hơn 1 chỉ là cận vô ích.
16. **Không chứng minh điều kiện thành công.** Cần chỉ ra rằng nếu không biến cố xấu nào xảy ra thì thuật toán thực sự thành công.

## 21. Quy trình áp dụng union bound

Khi cần chứng minh xác suất toàn cục, có thể dùng trình tự sau:

1. Xác định chính xác biến cố toàn cục cần chặn.
2. Liệt kê các biến cố thành phần A_i.
3. Chứng minh rằng biến cố toàn cục là hợp hoặc là tập con của hợp các A_i.
4. Xác định không gian xác suất và nguồn ngẫu nhiên.
5. Tính hoặc chặn riêng từng \(P(A_i)\).
6. Nếu bước phụ thuộc lịch sử, dùng xác suất có điều kiện để lấy cận vô điều kiện.
7. Cộng các cận thành phần.
8. Lấy min với 1 nếu cần.
9. Chuyển cận lỗi thành cận thành công bằng phép bù.
10. Kiểm tra tổng ngân sách có đạt mục tiêu \(\delta\) không.
11. Nếu cận quá lỏng, xem xét giao đôi, Bonferroni hoặc công cụ tập trung phù hợp.
12. Nêu rõ giới hạn: union bound không chứng minh độc lập và không cho xác suất chính xác.

### 21.1. Mẫu chứng minh

Một chứng minh ngắn có thể trình bày:

- Gọi A_i là biến cố thành phần thứ i.
- Theo định nghĩa lỗi, \(F\subseteq\bigcup_iA_i\).
- Với mỗi i, chứng minh \(P(A_i)\le\varepsilon_i\).
- Áp dụng union bound:

\[
\begin{aligned}
P(F)
&\le P\left(\bigcup_iA_i\right)\\
&\le\sum_iP(A_i)\\
&\le\sum_i\varepsilon_i\\
&\le\delta
\end{aligned}
\]

- Kết luận \(P(\text{Success})\ge1-\delta\) nếu Success là biến cố phần bù của Failure.

## 22. Bài tập tự kiểm tra

### Bài 1: Phát biểu union bound

Với hai biến cố A và B, bất đẳng thức hợp là gì?

**Đáp án:**

\[
P(A\cup B)\le P(A)+P(B)
\]

Không cần độc lập.

### Bài 2: Bốn biến cố lỗi

Có bốn biến cố với xác suất không quá 0.01, 0.02, 0.03 và 0.04. Chặn xác suất ít nhất một biến cố xảy ra.

**Đáp án:**

\[
P(\cup_iA_i)\le0.01+0.02+0.03+0.04=0.10
\]

### Bài 3: Nhiều bước cùng cận

Một thuật toán có 200 bước, mỗi bước có xác suất lỗi không quá \(10^{-6}\). Chặn xác suất có lỗi bất kỳ.

**Đáp án:**

\[
P(\text{lỗi bất kỳ})\le200\cdot10^{-6}=2\cdot10^{-4}
\]

### Bài 4: Cận xác suất thành công

Nếu xác suất lỗi toàn cục không quá 0.002, cận dưới xác suất thành công là bao nhiêu?

**Đáp án:**

\[
P(\text{Success})\ge1-0.002=0.998
\]

### Bài 5: Phụ thuộc hoàn toàn

A và B là cùng một biến cố có xác suất 0.3. Tính xác suất hợp và cận union bound.

**Đáp án:**

\[
P(A\cup B)=0.3
\]

Union bound cho \(P(A\cup B)\le0.6\). Cận đúng nhưng lỏng.

### Bài 6: Biến cố xung khắc

A và B xung khắc, có xác suất 0.2 và 0.5. Tính xác suất hợp.

**Đáp án:**

\[
P(A\cup B)=0.2+0.5=0.7
\]

Union bound đạt dấu bằng.

### Bài 7: Không cần độc lập

Vì sao có thể áp dụng union bound cho các bước thuật toán phụ thuộc nhau?

**Đáp án:**

Vì chứng minh chỉ dùng tính dưới cộng của xác suất hoặc tính tuyến tính của kỳ vọng các biến chỉ báo; không dùng điều kiện độc lập.

### Bài 8: Số biến cố kỳ vọng

Có 5 biến cố với xác suất lần lượt 0.1, 0.2, 0.05, 0.15 và 0.1. Kỳ vọng số biến cố xảy ra là bao nhiêu?

**Đáp án:**

\[
E[N]=0.1+0.2+0.05+0.15+0.1=0.6
\]

Do đó \(P(N\ge1)\le0.6\).

### Bài 9: Số cặp va chạm

Có 10 khóa, mỗi cặp va chạm với xác suất không quá 1/100. Chặn xác suất có ít nhất một va chạm.

**Đáp án:**

Có \(\binom{10}{2}=45\) cặp:

\[
P(\text{va chạm})\le45/100=0.45
\]

### Bài 10: Bước thích nghi

Nếu xác suất lỗi có điều kiện của bước i theo mọi lịch sử trước đó không quá \(\varepsilon_i\), có thể chặn xác suất lỗi toàn bộ bằng tổng các \(\varepsilon_i\) không?

**Đáp án:**

Có. Lấy kỳ vọng của cận có điều kiện để được \(P(A_i)\le\varepsilon_i\), rồi áp dụng union bound.

### Bài 11: Số bước ngẫu nhiên

Một thuật toán chạy tối đa T bước với xác suất 0.99. Mỗi bước có xác suất lỗi không quá \(\varepsilon\). Chặn xác suất có lỗi trong T bước hoặc chạy quá T bước.

**Đáp án:**

\[
P(\text{lỗi hoặc quá T bước})
\le0.01+T\varepsilon
\]

Vì xác suất chạy quá T bước không quá 0.01 và union bound cho T bước đầu không quá Tε.

### Bài 12: Bonferroni

Với ba biến cố, tổng xác suất riêng là S_1 = 0.4 và tổng xác suất giao đôi là S_2 = 0.1. Cho một khoảng cận cho xác suất hợp.

**Đáp án:**

\[
0.4-0.1\le P(\cup_iA_i)\le0.4
\]

Tức là xác suất hợp nằm trong [0.3, 0.4].

### Bài 13: Ngân sách lỗi

Một thuật toán có 8 thành phần. Muốn xác suất lỗi toàn cục không quá \(8\cdot10^{-5}\), có thể phân bổ đều ngân sách mỗi thành phần bao nhiêu?

**Đáp án:**

\[
\varepsilon_i=\frac{8\cdot10^{-5}}8=10^{-5}
\]

Mỗi thành phần cần có xác suất lỗi không quá \(10^{-5}\).

### Bài 14: Tổng cận lớn hơn 1

Có 15 biến cố, mỗi biến cố có xác suất không quá 0.2. Union bound thô cho 3. Cận xác suất hữu ích nhất là gì?

**Đáp án:**

\[
P(\cup_iA_i)\le\min(1,3)=1
\]

Cận này đúng nhưng không cho thông tin hữu ích về xác suất hợp.

## 23. Kết luận về chặn xác suất hợp các biến cố

Bất đẳng thức hợp cho phép chặn xác suất ít nhất một trong nhiều biến cố xảy ra bằng tổng xác suất của từng biến cố:

\[
P\left(\bigcup_iA_i\right)\le\sum_iP(A_i)
\]

Nó đúng cho hữu hạn hoặc đếm được nhiều biến cố và không cần giả định độc lập. Có thể chứng minh bằng tính dưới cộng của xác suất hoặc bằng biến chỉ báo: chỉ báo của hợp không vượt quá tổng các chỉ báo thành phần.

Trong phân tích thuật toán, union bound chuyển các bảo đảm cục bộ thành bảo đảm toàn cục. Nếu mỗi bước có xác suất lỗi không quá \(\varepsilon_i\), xác suất có ít nhất một lỗi không quá tổng các ngân sách này. Cách lập luận vẫn đúng khi các bước phụ thuộc hoặc lựa chọn theo lịch sử, miễn cận xác suất riêng được chứng minh trong mô hình tương ứng.

Union bound có thể lỏng vì các biến cố chồng lấp và bị đếm nhiều lần. Nếu biết xác suất giao, có thể dùng Bonferroni hoặc bao hàm – loại trừ; nếu có độc lập toàn bộ, có thể dùng công thức tích phần bù. Khi chỉ có cận xác suất thành phần, union bound là lựa chọn an toàn và đơn giản.

Một chứng minh đầy đủ phải xác định các biến cố bất lợi, chứng minh chúng bao phủ mọi cách thuật toán thất bại, nêu nguồn ngẫu nhiên và tính từng cận thành phần. Tổng các cận phải nằm trong ngân sách lỗi mong muốn. Khi các điều kiện này được nêu rõ, ta có thể đưa ra bảo đảm xác suất cho toàn bộ thuật toán mà không cần giả định các bước độc lập.

