# Cận hợp và đánh giá xác suất của nhiều sự kiện

Một thành phần có xác suất lỗi nhỏ chưa đủ để kết luận toàn bộ hệ thống ít lỗi. Một chương trình có thể chạy hàng triệu lần, một mạng có hàng nghìn kết nối, hoặc một thuật toán có nhiều điều kiện cần đồng thời đúng. Ta cần đánh giá khả năng **ít nhất một** sự kiện xấu xuất hiện.

**Cận hợp**, còn gọi là bất đẳng thức Boole, cung cấp một công cụ đơn giản:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)\le\sum_{i=1}^{n}P(A_i).
\]

Điểm mạnh của nó là không yêu cầu các sự kiện độc lập. Đổi lại, đây thường là một cận trên, không phải xác suất chính xác.

Trong chương **Xác suất cơ sở**, bài học này phát triển cận hợp từ phép đếm, chứng minh bằng biến chỉ báo và áp dụng vào ngân sách sai số, độ tin cậy và va chạm ngẫu nhiên. Trọng tâm là lập luận đúng về nhiều sự kiện mà không giả định thêm những quan hệ chưa được biết.

## 1. “Ít nhất một” và “tất cả” dưới dạng tập hợp

Giả sử \(A_i\) là sự kiện xấu thứ \(i\).

Sự kiện có ít nhất một điều xấu xảy ra là:

\[
A_1\cup A_2\cup\cdots\cup A_n.
\]

Sự kiện không điều xấu nào xảy ra là:

\[
A_1^c\cap A_2^c\cap\cdots\cap A_n^c.
\]

Theo định luật De Morgan:

\[
\bigcap_{i=1}^{n}A_i^c
=\left(\bigcup_{i=1}^{n}A_i\right)^c.
\]

Vì vậy, cận trên cho xác suất ít nhất một lỗi lập tức cho cận dưới cho xác suất mọi điều kiện đều tốt.

Ví dụ, nếu \(A_i\) là biến cố lần chạy thứ \(i\) trả kết quả sai, thì \(\bigcup_iA_i\) nghĩa là có ít nhất một lần chạy sai. Nó khác với việc một lần chạy được chọn ngẫu nhiên bị sai, và cũng khác với tất cả các lần chạy đều sai.

## 2. Từ hai biến cố đến cận hợp

Với hai biến cố bất kỳ:

\[
P(A\cup B)=P(A)+P(B)-P(A\cap B).
\]

Vì \(P(A\cap B)\ge0\):

\[
P(A\cup B)\le P(A)+P(B).
\]

Trực giác: cộng xác suất từng biến cố có thể đếm nhiều lần những kết quả thuộc cả hai. Việc đếm lặp làm tổng lớn hơn hoặc bằng xác suất hợp.

Lặp lập luận cho \(n\) biến cố thu được:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\sum_{i=1}^{n}P(A_i).
}
\]

Vì xác suất không vượt quá 1, dạng hữu ích hơn là:

\[
\boxed{
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\min\left(1,\sum_{i=1}^{n}P(A_i)\right).
}
\]

Nếu chỉ biết các cận \(P(A_i)\le p_i\), vẫn có:

\[
P\left(\bigcup_{i=1}^{n}A_i\right)
\le\min\left(1,\sum_{i=1}^{n}p_i\right).
\]

Không cần biết chính xác từng xác suất để kiểm soát xác suất tổng thể.

## 3. Chứng minh bằng các trường hợp không đếm trùng

Đặt:

\[
B_1=A_1,
\qquad
B_i=A_i\setminus\bigcup_{j<i}A_j\quad(i\ge2).
\]

\(B_i\) gồm những kết quả thuộc \(A_i\) nhưng chưa được tính trong bất kỳ biến cố đứng trước nào.

Khi đó:

- Các \(B_i\) đôi một rời nhau.
- Hợp của các \(B_i\) bằng hợp của các \(A_i\).
- \(B_i\subseteq A_i\), nên \(P(B_i)\le P(A_i)\).

Do đó:

\[
P\left(\bigcup_iA_i\right)
=\sum_iP(B_i)
\le\sum_iP(A_i).
\]

Chứng minh này chỉ dùng tính cộng trên các biến cố rời nhau và tính đơn điệu. Không có bước nào đòi hỏi độc lập.

## 4. Chứng minh bằng biến chỉ báo và số sự kiện xảy ra

Với một biến cố \(A\), đặt biến chỉ báo:

\[
\mathbf1_A(\omega)=
\begin{cases}
1,&\omega\in A,\\
0,&\omega\notin A.
\end{cases}
\]

Đặt:

\[
N=\sum_{i=1}^{n}\mathbf1_{A_i}.
\]

\(N\) đếm số sự kiện xấu xảy ra. Với mỗi kết quả sơ cấp:

\[
\mathbf1_{\cup_iA_i}\le\sum_i\mathbf1_{A_i}=N.
\]

Nếu không có sự kiện nào xảy ra, cả hai vế bằng 0. Nếu có một hoặc nhiều sự kiện xảy ra, vế trái bằng 1 còn vế phải ít nhất là 1.

Lấy kỳ vọng và dùng tính tuyến tính:

\[
P\left(\bigcup_iA_i\right)
=\mathbb E[\mathbf1_{\cup_iA_i}]
\le\mathbb E[N]
=\sum_iP(A_i).
\]

Ở đây \(\mathbb E[N]\) là số sự kiện xấu trung bình theo phân bố của mô hình. Tính tuyến tính của kỳ vọng không yêu cầu các chỉ báo độc lập.

Cách nhìn này giải thích ý nghĩa cận hợp: xác suất có ít nhất một lỗi không vượt quá số lỗi kỳ vọng.

## 5. Khi nào cận chặt, khi nào cận lỏng?

### 5.1. Các sự kiện rời nhau

Nếu các \(A_i\) đôi một rời nhau, nhiều nhất một sự kiện có thể xảy ra. Không có đếm lặp nên:

\[
P\left(\bigcup_iA_i\right)=\sum_iP(A_i).
\]

Đây là trường hợp cận hợp đạt đẳng thức.

Tổng quát hơn, đẳng thức trong cận hợp chưa chặn bởi 1 xảy ra khi xác suất có từ hai sự kiện trở lên cùng xảy ra bằng 0. Các tập có thể giao nhau về mặt tập hợp nhưng phần giao đó mang xác suất 0.

### 5.2. Các sự kiện trùng nhau

Giả sử \(A_1=\cdots=A_n=A\), với \(P(A)=p\). Khi đó:

\[
P\left(\bigcup_iA_i\right)=p,
\]

trong khi tổng bằng \(np\).

Ví dụ, mười màn hình cùng hiển thị một cảnh báo có xác suất xuất hiện 1%. Xác suất thấy cảnh báo ở ít nhất một màn hình vẫn là 1%, dù cận hợp cho 10%.

Cận vẫn đúng nhưng có thể lớn hơn giá trị thật nhiều lần do cùng thông tin bị đếm lặp.

### 5.3. Cận lớn hơn 1 không phải xác suất lớn hơn 1

Nếu có 100 biến cố, mỗi biến cố có xác suất không quá 0,02, tổng các cận là 2. Kết luận là:

\[
P(\text{ít nhất một})\le1,
\]

một cận đúng nhưng không có thêm thông tin.

Không được báo “xác suất bằng 200%”. Cần thay mô hình sự kiện, tìm cận từng sự kiện tốt hơn hoặc khai thác thông tin giao nhau nếu muốn có kết quả hữu ích.

## 6. Không cần độc lập, nhưng độc lập có thể cho công thức chính xác

Nếu \(A_1,\ldots,A_n\) độc lập tương hỗ, thì các biến cố bù cũng độc lập, nên:

\[
P\left(\bigcup_iA_i\right)
=1-P\left(\bigcap_iA_i^c\right)
=1-\prod_{i=1}^{n}(1-P(A_i)).
\]

Nếu mọi xác suất bằng \(p\):

\[
P(\text{ít nhất một})=1-(1-p)^n.
\]

Cận hợp vẫn cho:

\[
1-(1-p)^n\le np.
\]

Ví dụ, 20 phép kiểm tra độc lập, mỗi phép có xác suất báo nhầm 1% khi hệ thống không có lỗi:

- Cận hợp: xác suất có ít nhất một báo nhầm không quá 20%.
- Công thức độc lập: \(1-0{,}99^{20}\approx18{,}21\%\).

Nếu không biết quan hệ phụ thuộc, chỉ cận hợp được bảo đảm từ những thông tin trên.

**Độc lập từng đôi chưa đủ** để thay xác suất không có sự kiện nào bằng tích của tất cả xác suất bù. Công thức tích cần mức độc lập tương ứng với toàn bộ họ biến cố đang xét.

## 7. Khoảng cận khi chỉ biết xác suất riêng lẻ

Vì mỗi \(A_i\) là tập con của hợp:

\[
P\left(\bigcup_iA_i\right)\ge P(A_i).
\]

Kết hợp:

\[
\boxed{
\max_iP(A_i)
\le P\left(\bigcup_iA_i\right)
\le\min\left(1,\sum_iP(A_i)\right).
}
\]

Ví dụ, ba sự kiện có xác suất 0,10; 0,15; 0,20. Không biết sự phụ thuộc, ta chỉ có thể bảo đảm:

\[
0{,}20\le P(A_1\cup A_2\cup A_3)\le0{,}45.
\]

Cận dưới có thể đạt khi các sự kiện nhỏ hơn nằm trong sự kiện lớn nhất. Cận trên có thể đạt nếu chúng rời nhau. Cùng các xác suất riêng lẻ không xác định duy nhất xác suất hợp.

## 8. Biết giao từng đôi: cận Bonferroni

Nếu biết thêm các xác suất giao, ta có thể cải thiện việc đánh giá. Một cận dưới là:

\[
\boxed{
\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
\le P\left(\bigcup_iA_i\right).
}
\]

Kết hợp với cận hợp:

\[
\sum_iP(A_i)-\sum_{i<j}P(A_i\cap A_j)
\le P\left(\bigcup_iA_i\right)
\le\sum_iP(A_i).
\]

Nếu cận dưới âm, có thể thay bằng 0; cũng có thể kết hợp với cận dưới \(\max_iP(A_i)\).

### 8.1. Vì sao trừ giao từng đôi cho cận dưới?

Xét một kết quả thuộc đúng \(r\) biến cố. Trong tổng các chỉ báo riêng lẻ, nó đóng góp \(r\). Trong tổng giao từng đôi, nó đóng góp \(\binom r2\).

Ta luôn có:

\[
r-\binom r2\le\mathbf1_{\{r\ge1\}}.
\]

Lấy kỳ vọng cho cận dưới đã nêu. Những kết quả thuộc nhiều biến cố có thể bị trừ quá nhiều, nên ta nhận cận dưới chứ chưa chắc đẳng thức.

### 8.2. Ví dụ ba sự kiện

Giả sử:

\[
P(A_1)=P(A_2)=P(A_3)=0{,}02,
\]

và mỗi giao từng đôi có xác suất \(0{,}001\). Khi đó:

\[
0{,}06-3\cdot0{,}001
\le P(A_1\cup A_2\cup A_3)
\le0{,}06,
\]

hay:

\[
0{,}057\le P(A_1\cup A_2\cup A_3)\le0{,}06.
\]

Khoảng hẹp cho thấy cận hợp khá sát trong mô hình này. Với ba biến cố, xác suất chính xác còn cộng thêm \(P(A_1\cap A_2\cap A_3)\) vào cận dưới.

Cận hợp hữu ích khi ta muốn bỏ qua mọi giao để có một bảo đảm đơn giản. Cận có giao hữu ích khi phần cải thiện đủ lớn so với công sức xác định các tương tác.

## 9. Ngân sách sai số cho toàn bộ hệ thống

Giả sử cần xác suất ít nhất một lỗi không vượt quá \(\delta\). Một điều kiện đủ là chọn các ngân sách \(\delta_i\) sao cho:

\[
P(A_i)\le\delta_i,
\qquad
\sum_i\delta_i\le\delta.
\]

Khi đó:

\[
P\left(\bigcup_iA_i\right)\le\delta.
\]

### 9.1. Chia đều

Nếu có \(n\) sự kiện, có thể đặt:

\[
\delta_i=\frac\delta n.
\]

Ví dụ, cần kiểm soát 1.000 lần chạy với tổng xác suất có lỗi không quá \(10^{-6}\). Nếu mỗi lần chạy có xác suất lỗi không quá \(10^{-9}\), thì cận hợp đáp ứng yêu cầu.

Không cần giả định lỗi giữa các lần chạy độc lập, miễn là các cận xác suất từng lần được xác lập cho đúng mô hình chung.

### 9.2. Chia không đều

Các phần có chi phí kiểm soát khác nhau không nhất thiết nhận cùng ngân sách. Ví dụ, với ba giai đoạn:

\[
\delta_1=0{,}001,\quad
\delta_2=0{,}002,\quad
\delta_3=0{,}0005,
\]

ta có tổng \(0{,}0035\). Nếu mỗi giai đoạn tuân thủ cận tương ứng:

\[
P(\text{có ít nhất một lỗi})\le0{,}0035,
\]

và:

\[
P(\text{không có lỗi nào})\ge0{,}9965.
\]

Đây là bảo đảm đủ. Tổng lớn hơn mục tiêu không tự chứng minh hệ thống thật sự vi phạm mục tiêu; nó chỉ cho thấy cận đang dùng chưa đủ để chứng minh đáp ứng.

### 9.3. Chân trời thời gian phải được nêu rõ

Cận cho 1.000 lần chạy không tự động là cận cho một triệu lần chạy. Khi dùng tỷ lệ lỗi trên mỗi yêu cầu để đánh giá vận hành dài hạn, số yêu cầu là một phần của mô hình.

Nếu số lần chạy ngẫu nhiên hoặc quá trình dừng phụ thuộc dữ liệu, cần đưa cơ chế đó vào phân tích. Không nên lấy số lần chạy trung bình rồi thế vào một công thức cho số lần cố định mà chưa có lập luận.

## 10. Ví dụ va chạm: đếm các cặp rồi dùng cận hợp

Giả sử \(q\) đối tượng nhận độc lập các nhãn đều trong \(m\) nhãn. Ta muốn đánh giá xác suất có hai đối tượng trùng nhãn.

Với mỗi cặp \(i<j\), đặt:

\[
A_{ij}=\{\text{nhãn của }i\text{ bằng nhãn của }j\}.
\]

Với một cặp cố định:

\[
P(A_{ij})=\frac1m.
\]

Có \(\binom q2\) cặp. Biến cố có va chạm là hợp của tất cả \(A_{ij}\), nên:

\[
\boxed{
P(\text{có va chạm})
\le\min\left(1,\frac{\binom q2}{m}\right)
=\min\left(1,\frac{q(q-1)}{2m}\right).
}
\]

Các sự kiện va chạm có thể liên hệ với nhau, ví dụ ba đối tượng cùng nhãn. Điều này không làm cận hợp mất hiệu lực.

### 10.1. Ví dụ số

Với 20 đối tượng và 1.000 nhãn:

\[
P(\text{va chạm})\le\frac{\binom{20}{2}}{1000}=\frac{190}{1000}=0{,}19.
\]

Đây là cận trên 19%, chưa phải xác suất chính xác.

Nếu muốn tính chính xác theo giả thiết độc lập và đều, có thể dùng biến cố bù:

\[
P(\text{va chạm})
=1-\prod_{i=0}^{q-1}\left(1-\frac{i}{m}\right)
\quad\text{khi }q\le m.
\]

Cận hợp đơn giản hơn và thường đủ để chọn kích thước không gian nhãn.

### 10.2. Chọn số bit từ mục tiêu xác suất

Nếu nhãn có \(b\) bit và phân bố đều thì \(m=2^b\). Để cận hợp không vượt \(\delta>0\), với \(q\ge2\), chỉ cần:

\[
\frac{\binom q2}{2^b}\le\delta.
\]

Tương đương:

\[
b\ge\log_2\left(\frac{\binom q2}{\delta}\right).
\]

Chọn số bit nguyên đủ lớn, đồng thời không âm. Ví dụ \(q=1000\), \(\delta=10^{-6}\):

\[
\binom{1000}{2}=499500,
\]

nên cần \(2^b\ge499500\cdot10^6\); \(b=39\) đáp ứng điều kiện này.

Kết luận thuộc mô hình nhãn ngẫu nhiên đều. Nó không tự bảo đảm một hàm băm thực tế đáp ứng các giả thiết, và không phân tích được mọi kiểu lựa chọn đầu vào phụ thuộc nhau.

## 11. Nhiều điều kiện trong phân tích thuật toán

Giả sử một thuật toán thành công nếu mọi điều kiện \(G_1,\ldots,G_k\) đều đúng. Đặt \(A_i=G_i^c\). Nếu:

\[
P(A_i)\le\varepsilon_i,
\]

thì:

\[
\boxed{
P\left(\bigcap_iG_i\right)
\ge\max\left(0,1-\sum_i\varepsilon_i\right).
}
\]

Cách làm thường dùng là chứng minh từng điều kiện riêng rồi cộng ngân sách lỗi. Các điều kiện không cần độc lập.

### 11.1. Số sự kiện tăng cùng kích thước đầu vào

Giả sử với đầu vào kích thước \(n\), có nhiều nhất \(n^2\) sự kiện xấu, mỗi sự kiện có xác suất không quá \(n^{-4}\). Khi đó:

\[
P(\text{ít nhất một sự kiện xấu})
\le n^2\cdot n^{-4}=n^{-2}.
\]

Thuật toán thỏa mọi điều kiện với xác suất ít nhất \(1-n^{-2}\).

Ngược lại, nếu có \(n\) sự kiện và chỉ biết mỗi sự kiện có xác suất không quá \(1/n\), cận hợp chỉ cho 1. Việc từng sự kiện trở nên hiếm khi \(n\) tăng chưa đủ để tổng khả năng có lỗi trở nên nhỏ; cần xét cả tốc độ tăng số sự kiện.

### 11.2. Sự kiện được chọn thích ứng

Nếu phép kiểm tra tiếp theo phụ thuộc kết quả trước đó, một cận chỉ được chứng minh cho phép kiểm tra cố định chưa chắc vẫn đúng sau khi chọn theo dữ liệu.

Một cách đủ để xử lý là có cận xác suất lỗi có điều kiện cho mọi lịch sử có thể xảy ra:

\[
P(A_i\mid\text{lịch sử trước bước }i)\le\delta_i.
\]

Trong mô hình lịch sử hữu hạn hoặc đếm được, lấy trung bình theo các lịch sử cho \(P(A_i)\le\delta_i\), rồi dùng cận hợp. Ý chính là phải chứng minh cận cho đúng cơ chế lựa chọn; cận hợp không tự sửa được một cận thành phần đã dùng sai ngữ cảnh.

## 12. Hai hệ quả mở rộng

### 12.1. Ít nhất \(r\) sự kiện xảy ra

Với \(N\) là số sự kiện xảy ra và \(r\ge1\), bất đẳng thức Markov cho:

\[
P(N\ge r)\le\frac{\mathbb E[N]}r
=\frac{\sum_iP(A_i)}r.
\]

Cận hợp là trường hợp \(r=1\). Chẳng hạn, nếu số lỗi kỳ vọng không quá 0,01, xác suất có ít nhất hai lỗi không quá 0,005. Cận không cần độc lập và có thể chưa chặt.

### 12.2. Chứng minh tồn tại một cấu hình tốt

Nếu:

\[
\sum_iP(A_i)<1,
\]

thì:

\[
P\left(\bigcap_iA_i^c\right)>0.
\]

Do đó, tồn tại ít nhất một kết quả tránh được mọi sự kiện xấu. Đây là một cách dùng xác suất để chứng minh tồn tại một đối tượng tổ hợp phù hợp, dù chưa chỉ ra trực tiếp đối tượng đó.

Điều kiện tổng nhỏ hơn 1 là điều kiện đủ. Nếu tổng bằng hoặc lớn hơn 1, vẫn có thể tồn tại cấu hình tốt; cận này chỉ chưa chứng minh được điều đó.

## 13. Họ biến cố đếm được

Cận hợp còn đúng với một dãy đếm được \(A_1,A_2,\ldots\):

\[
P\left(\bigcup_{i=1}^{\infty}A_i\right)
\le\sum_{i=1}^{\infty}P(A_i).
\]

Nếu cấp ngân sách:

\[
P(A_i)\le\frac\delta{2^i},
\]

thì tổng ngân sách là \(\delta\), nên xác suất có ít nhất một sự kiện xấu trong toàn bộ dãy không vượt quá \(\delta\).

Nếu tổng phân kỳ, cận không cung cấp bảo đảm tốt hơn 1. Không mở rộng lập luận “cộng xác suất từng biến cố” một cách máy móc sang một họ không đếm được; phát biểu trên dành cho hữu hạn hoặc đếm được.

## 14. Các lỗi thường gặp

| Lỗi | Cách hiểu chính xác |
|---|---|
| Dùng dấu bằng khi cộng xác suất nhiều sự kiện | Tổng là cận trên; đẳng thức cần không có phần chồng xác suất dương. |
| Cho rằng phải có độc lập mới dùng cận hợp | Cận hợp không cần độc lập. |
| Nhân xác suất bù mà chưa chứng minh độc lập | Công thức tích không đúng cho phụ thuộc tùy ý. |
| Coi tổng lớn hơn 1 là một xác suất | Phải chặn trên bởi 1; kết quả khi đó có thể không hữu ích. |
| Chỉ nhìn xác suất mỗi sự kiện mà bỏ số sự kiện | Tổng rủi ro phụ thuộc cả hai. |
| Xem cận trên vượt mục tiêu là bằng chứng hệ thống thất bại | Cận chưa đủ chặt không chứng minh giá trị thật vượt mục tiêu. |
| Đếm số đối tượng thay vì số cặp trong bài va chạm | Có \(\binom q2\) sự kiện trùng nhãn theo cặp. |
| Dùng cận của một bước cố định cho bước được chọn sau khi xem dữ liệu | Cần xác lập lại cận theo đúng cơ chế chọn hoặc lịch sử. |

## 15. Bài tập tự kiểm tra

### Bài 1: Cộng ngân sách

Bốn giai đoạn có xác suất lỗi không quá \(0{,}001\), \(0{,}002\), \(0{,}001\), \(0{,}0005\). Tìm cận trên xác suất có ít nhất một lỗi và cận dưới xác suất không lỗi.

**Gợi ý đối chiếu:** Tổng là \(0{,}0045\). Hai cận lần lượt là \(0{,}0045\) và \(0{,}9955\), không cần giả thiết độc lập.

### Bài 2: Cận đúng nhưng lỏng

Có 50 sự kiện hoàn toàn trùng nhau, mỗi sự kiện có xác suất \(0{,}01\). So sánh cận hợp với xác suất thật của hợp.

**Gợi ý đối chiếu:** Cận hợp cho \(0{,}5\), còn giá trị thật là \(0{,}01\).

### Bài 3: Chọn ngân sách mỗi lần

Có 200 lần chạy. Muốn xác suất ít nhất một lần sai không quá \(0{,}001\), có thể đặt cùng cận lỗi mỗi lần bằng bao nhiêu?

**Gợi ý đối chiếu:** Một lựa chọn đủ là \(0{,}001/200=0{,}000005=5\cdot10^{-6}\).

### Bài 4: Va chạm theo cặp

Có 10 đối tượng nhận nhãn độc lập, đều trong 1.000 nhãn. Dùng cận hợp đánh giá xác suất có va chạm.

**Gợi ý đối chiếu:** Có \(\binom{10}{2}=45\) cặp, nên xác suất không quá \(45/1000=0{,}045\).

### Bài 5: Số sự kiện tăng

Với đầu vào kích thước \(n\), có nhiều nhất \(n^3\) sự kiện xấu, mỗi sự kiện có xác suất không quá \(n^{-5}\). Chứng minh xác suất mọi sự kiện đều không xảy ra ít nhất là \(1-n^{-2}\).

**Gợi ý đối chiếu:** Cận hợp cho tổng xác suất xấu không quá \(n^3n^{-5}=n^{-2}\), rồi lấy biến cố bù.

### Bài 6: Phân biệt kết luận với giới hạn của công cụ

Một phân tích cho tổng các cận thành phần bằng 1,4. Có thể kết luận xác suất có lỗi lớn hơn 0,1 không?

**Gợi ý đối chiếu:** Không. Đây là cận trên chưa hữu ích. Các sự kiện có thể chồng nhau rất nhiều; muốn có cận dưới cần thông tin khác, chẳng hạn một xác suất thành phần hoặc các giao thích hợp.

## 16. Những điều cần nắm vững

Cận hợp chuyển các đánh giá riêng lẻ thành bảo đảm cho sự kiện “ít nhất một”: xác suất hợp không vượt tổng xác suất các thành phần. Phần chồng nhau chỉ làm cận lỏng hơn, nên không cần giả thiết độc lập.

Khi các sự kiện mô tả lỗi, cận hợp cho phép chia ngân sách sai số và bảo đảm mọi điều kiện tốt đồng thời đúng với xác suất đủ cao. Việc đếm đúng số sự kiện, chẳng hạn số cặp trong bài va chạm, quan trọng ngang với việc đánh giá từng xác suất.

Một cận trên cần được đọc đúng là bảo đảm một phía. Nếu cận đủ nhỏ, ta đã chứng minh mục tiêu; nếu cận quá lớn, cần phân tích tốt hơn thay vì kết luận ngay giá trị thật cũng lớn. Khi biết thêm giao nhau hoặc tính độc lập, có thể cải thiện cận hoặc tính chính xác, nhưng những giả thiết đó phải được nêu và kiểm tra riêng.