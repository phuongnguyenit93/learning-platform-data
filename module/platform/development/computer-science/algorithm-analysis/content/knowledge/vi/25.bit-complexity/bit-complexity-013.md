# Phân biệt độ phức tạp tính toán với sai số số học và tính ổn định

*Chương: Độ phức tạp bit*

Một thuật toán có thể chạy nhanh nhưng trả về kết quả thiếu chính xác; một thuật toán có thể cho kết quả rất chính xác nhưng tốn nhiều thời gian và bộ nhớ. Hai nhận xét này không mâu thuẫn vì **độ phức tạp tính toán**, **sai số số học** và **tính ổn định số** đo ba khía cạnh khác nhau.

Độ phức tạp mô tả lượng tài nguyên cần dùng khi kích thước đầu vào tăng. Trong mô hình bit, chi phí còn phụ thuộc số bit của toán hạng; trong mô hình phép toán số học, ta có thể đếm số phép cộng, nhân hoặc chia. Sai số số học đo chênh lệch giữa kết quả tính và giá trị tham chiếu đúng. Tính ổn định đánh giá cách thuật toán kiểm soát sai số phát sinh trong quá trình tính toán.

Một phép tính có \(O(n)\) phép toán không nhất thiết có sai số nhỏ. Ngược lại, một thuật toán ổn định không nhất thiết có độ phức tạp thấp. Khi phân tích một chương trình số học, cần trả lời riêng ba câu hỏi:

1. Thuật toán thực hiện bao nhiêu công việc và cần bao nhiêu bộ nhớ?
2. Kết quả lệch bao nhiêu so với giá trị đúng hoặc tham chiếu?
3. Thuật toán có làm sai số đầu vào và sai số làm tròn tăng lên quá mức hay không?

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Với thuật toán số học, phân tích đầy đủ cần kết hợp mô hình chi phí bit với mô hình sai số và điều kiện của bài toán.

## 1. Ba câu hỏi khác nhau

Xét một chương trình nhận dữ liệu \(x\) và trả kết quả \(\widehat{y}\), trong khi giá trị toán học cần tính là \(y=f(x)\).

**Độ phức tạp tính toán** hỏi:

- Có bao nhiêu phép toán?
- Các toán hạng dài bao nhiêu bit?
- Thuật toán cần bao nhiêu bộ nhớ?
- Thời gian thay đổi thế nào khi đầu vào lớn hơn?

**Sai số số học** hỏi:

- Kết quả \(\widehat{y}\) lệch bao nhiêu so với \(y\)?
- Sai số là tuyệt đối hay tương đối?
- Sai số có vượt ngưỡng ứng dụng chấp nhận không?

**Tính ổn định số** hỏi:

- Sai số làm tròn trong từng phép toán được thuật toán truyền đi như thế nào?
- Sai số có bị khuếch đại bởi các bước tiếp theo không?
- Kết quả có thể được xem là nghiệm chính xác của một bài toán gần với bài toán ban đầu không?

Ba câu hỏi có liên quan nhưng không thể thay thế nhau. Đếm phép toán không chứng minh được độ chính xác; sai số nhỏ trên một bộ dữ liệu không chứng minh được thuật toán ổn định cho mọi đầu vào; một thuật toán ổn định cũng có thể quá tốn kém.

## 2. Độ phức tạp phép toán và độ phức tạp bit

Trong mô hình số học trừu tượng, một phép cộng hoặc nhân được tính là một phép toán. Ví dụ, phép nhân ma trận vuông kích thước \(n\) bằng thuật toán thông thường cần:

\[
\Theta(n^3)
\]

phép nhân và cộng số học.

Mô hình này hữu ích khi các phép toán trên số được xem có chi phí tương đương. Tuy nhiên, nếu số nguyên có độ dài tăng theo đầu vào, một phép nhân không còn có chi phí hằng số.

Với hai số nguyên \(b\) bit:

- Cộng hoặc trừ có chi phí \(O(b)\) bit operations.
- Nhân phổ thông có chi phí \(O(b^2)\).
- Nhân nhanh có thể đạt \(M(b)\) nhỏ hơn \(b^2\), tùy thuật toán.
- Sao chép hoặc đọc toàn bộ số cần \(O(b)\) bit operations.

Vì vậy, cần phân biệt:

| Mô hình | Đại lượng được đếm |
|---|---|
| Arithmetic-operation model | Số phép cộng, trừ, nhân, chia, so sánh |
| Bit-complexity model | Số thao tác bit, có xét độ dài toán hạng |
| Floating-point operation count | Số phép toán dấu phẩy động (flops) |
| Numerical error analysis | Sai số đầu ra và cách sai số lan truyền |
| Stability analysis | Mức kiểm soát sai số do thuật toán gây ra |

Một thuật toán có thể có \(O(n^3)\) phép toán số học nhưng chi phí bit lớn hơn nhiều nếu các số trung gian tăng độ dài. Cũng có thể cùng một số phép toán nhưng hai cách tổ chức tính toán tạo ra sai số rất khác nhau.

## 3. Mô hình số học dấu phẩy động

Máy tính thường biểu diễn số thực bằng số dấu phẩy động có độ chính xác hữu hạn. Một phép toán thực hiện trên máy có thể được mô hình hóa:

\[
\operatorname{fl}(a\circ b)
=(a\circ b)(1+\delta),
\qquad |\delta|\le u,
\]

trong đó:

- \(\circ\) là phép toán được hỗ trợ, chẳng hạn cộng, trừ, nhân hoặc chia.
- \(\operatorname{fl}\) là kết quả sau làm tròn.
- \(u\) là unit roundoff của định dạng và quy tắc làm tròn.
- \(\delta\) là sai số tương đối phát sinh ở phép toán đó.

Mô hình này giả định kết quả chính xác không bị overflow hoặc underflow và phép toán nằm trong miền áp dụng của định dạng. Với số 0, số subnormal hoặc phép toán đặc biệt, có thể cần mô hình sai số tuyệt đối hoặc phân tích riêng.

Trong IEEE 754 binary64, độ chính xác significand là 53 bit và unit roundoff khi làm tròn về số gần nhất là:

\[
u=2^{-53}\approx1{,}11\cdot10^{-16}.
\]

Khoảng cách từ 1 đến số dấu phẩy động kế tiếp lớn hơn 1 là \(2^{-52}\), thường được gọi là machine epsilon trong nhiều tài liệu. Cần phân biệt đại lượng này với unit roundoff \(u\), vốn bằng một nửa khoảng cách đó trong trường hợp đang xét.

## 4. Sai số làm tròn và sai số đầu vào

Kết quả gần đúng có thể sai vì ít nhất hai nguồn:

1. **Sai số dữ liệu:** đầu vào đo được hoặc được lưu trữ đã khác giá trị thực.
2. **Sai số làm tròn:** các phép toán trên máy làm tròn kết quả về định dạng hữu hạn.

Ví dụ, một cảm biến đo nhiệt độ có thể trả về \(20{,}1^\circ C\) dù giá trị vật lý thực là \(20{,}13^\circ C\). Sau đó, chương trình thực hiện các phép cộng, nhân hoặc chia trên số đã đo và phát sinh thêm sai số làm tròn.

Ngay cả khi mọi phép toán được thực hiện chính xác, dữ liệu đầu vào không chính xác vẫn có thể khiến kết quả khác giá trị vật lý thực. Ngược lại, đầu vào có thể được cho chính xác nhưng các phép tính dấu phẩy động vẫn tạo sai số làm tròn.

Khi báo cáo sai số, phải xác định giá trị tham chiếu là:

- Nghiệm toán học từ dữ liệu đầu vào chính xác.
- Nghiệm của bài toán với dữ liệu đã được làm tròn.
- Giá trị đo vật lý có độ không chắc chắn.
- Kết quả độ chính xác cao dùng làm tham chiếu thực nghiệm.

Các lựa chọn này trả lời những câu hỏi khác nhau.

## 5. Sai số tiến (forward error)

Sai số tiến đo khoảng cách giữa kết quả thuật toán và đáp án đúng:

\[
E_{\mathrm{forward}}=
|\widehat{y}-y|.
\]

Nếu \(y\ne0\), sai số tương đối tiến là:

\[
E_{\mathrm{forward,rel}}
=\frac{|\widehat{y}-y|}{|y|}.
\]

Với bài toán vector, ta thường dùng một chuẩn:

\[
E_{\mathrm{forward}}
=\|\widehat{y}-y\|.
\]

Sai số tiến là thước đo trực tiếp mức chính xác của kết quả người dùng nhận được. Tuy nhiên, chỉ biết sai số tiến chưa giải thích được sai lệch đến từ dữ liệu đầu vào, điều kiện bài toán hay cách thuật toán thực hiện.

## 6. Sai số lùi (backward error)

Sai số lùi hỏi: kết quả mà thuật toán trả về có phải là đáp án chính xác của một bài toán hơi khác, với dữ liệu đầu vào chỉ bị thay đổi một lượng nhỏ hay không?

Nếu bài toán là:

\[
y=f(x),
\]

ta tìm một nhiễu \(\Delta x\) sao cho:

\[
\widehat{y}=f(x+\Delta x).
\]

Độ lớn nhỏ nhất hoặc một cận cho \(\|\Delta x\|\) được gọi là sai số lùi. Một thuật toán có sai số lùi nhỏ được xem là backward stable trong mô hình tương ứng.

Đối với bài toán giải hệ tuyến tính:

\[
Ax=b,
\]

thuật toán trả về \(\widehat{x}\). Sai số lùi có thể được đo bằng độ nhiễu nhỏ nhất \(\Delta A,\Delta b\) sao cho:

\[
(A+\Delta A)\widehat{x}=b+\Delta b.
\]

Nếu \(\Delta A,\Delta b\) nhỏ tương đối so với \(A,b\), kết quả là nghiệm chính xác của một hệ tuyến tính gần với hệ ban đầu.

Sai số lùi nhỏ là một tiêu chuẩn mạnh về chất lượng thuật toán, nhưng không tự động bảo đảm sai số tiến nhỏ nếu bài toán nhạy với nhiễu đầu vào.

## 7. Conditioning: độ nhạy của bài toán

Conditioning (điều kiện số) mô tả độ nhạy vốn có của bài toán toán học đối với nhiễu đầu vào. Nó không phụ thuộc trực tiếp vào cách cài đặt một thuật toán cụ thể.

Với hàm một biến khả vi \(y=f(x)\), hệ số điều kiện tương đối cục bộ thường được định nghĩa:

\[
\boxed{
\kappa_f(x)=
\left|\frac{x f'(x)}{f(x)}\right|
}
\]

khi \(x\ne0\) và \(f(x)\ne0\).

Với nhiễu nhỏ:

\[
\frac{|\Delta y|}{|y|}
\approx
\kappa_f(x)\frac{|\Delta x|}{|x|}.
\]

Nếu \(\kappa_f(x)\) lớn, một nhiễu tương đối nhỏ ở đầu vào có thể gây ra nhiễu tương đối lớn ở đầu ra. Bài toán như vậy được gọi là ill-conditioned tại vùng đầu vào đang xét.

Nếu \(\kappa_f(x)\) gần 1 hoặc bị chặn vừa phải, bài toán thường được xem là well-conditioned theo thước đo đó.

## 8. Stability: tính ổn định của thuật toán

Stability (tính ổn định số) mô tả cách thuật toán thực hiện bài toán. Một thuật toán ổn định kiểm soát được sai số do các phép toán hữu hạn chính nó tạo ra.

Phân biệt:

| Khái niệm | Phụ thuộc vào | Câu hỏi |
|---|---|---|
| Conditioning | Bài toán và dữ liệu | Nhiễu đầu vào nhỏ có thể làm đáp án thay đổi bao nhiêu? |
| Stability | Thuật toán và mô hình số học | Thuật toán có làm sai số tính toán tăng quá mức không? |
| Forward error | Kết quả đầu ra | Kết quả trả về khác đáp án bao nhiêu? |
| Backward error | Kết quả và dữ liệu đầu vào | Kết quả là đáp án chính xác của bài toán gần nào? |

Một bài toán ill-conditioned có thể khiến mọi thuật toán gặp khó nếu đầu vào có nhiễu. Thuật toán ổn định vẫn có thể trả kết quả có sai số tiến lớn vì chính bài toán khuếch đại nhiễu. Ngược lại, một bài toán well-conditioned vẫn có thể bị thuật toán không ổn định xử lý kém.

## 9. Liên hệ giữa conditioning, backward error và forward error

Trong điều kiện thích hợp, sai số tiến có thể được chặn xấp xỉ bởi tích của hệ số điều kiện và sai số lùi:

\[
\text{forward error}
\ \lesssim\
\kappa\cdot\text{backward error}.
\]

Đây là quan hệ định tính; hệ số cụ thể và các số hạng bậc cao phụ thuộc bài toán, chuẩn và định nghĩa sai số.

Ý nghĩa:

- Nếu bài toán well-conditioned (\(\kappa\) nhỏ) và thuật toán backward stable, ta thường kỳ vọng sai số tiến nhỏ.
- Nếu bài toán ill-conditioned (\(\kappa\) lớn), sai số lùi nhỏ vẫn có thể tạo sai số tiến lớn.
- Nếu thuật toán không backward stable, sai số lùi lớn có thể làm sai số tiến tệ hơn ngay cả khi bài toán được điều kiện tốt.

Vì vậy, đánh giá chất lượng số cần xem cả bài toán và thuật toán.

## 10. Ví dụ: phép trừ hai số gần nhau

Xét:

\[
f(a,b)=a-b.
\]

Nếu \(a\) và \(b\) gần bằng nhau, kết quả \(a-b\) nhỏ so với từng toán hạng. Một nhiễu rất nhỏ trong \(a\) hoặc \(b\) có thể chiếm tỷ lệ lớn so với hiệu.

Hệ số điều kiện tương đối theo nhiễu tương đối ở hai đầu vào có dạng:

\[
\kappa_{\mathrm{sub}}
=\frac{|a|+|b|}{|a-b|}.
\]

Khi \(a\approx b\), mẫu số nhỏ và hệ số có thể rất lớn.

Ví dụ:

\[
a=1{,}000001,\qquad b=1{,}000000.
\]

Hiệu đúng là:

\[
a-b=0{,}000001.
\]

Nếu mỗi đầu vào đã bị làm tròn với sai số tuyệt đối cỡ \(10^{-7}\), sai lệch đó có thể chiếm một phần đáng kể của hiệu \(10^{-6}\).

Hiện tượng này thường được gọi là cancellation hoặc catastrophic cancellation. Cần phân biệt:

- Bài toán lấy hiệu gần nhau vốn nhạy với nhiễu đầu vào.
- Một thuật toán có thể còn làm tình hình tệ hơn nếu tạo thêm sai số không cần thiết trước phép trừ.

Không phải mọi phép trừ hai số gần nhau đều là một thuật toán không ổn định; phải xét toàn bộ cách tạo toán hạng và mô hình đầu vào.

## 11. Ví dụ: công thức nghiệm phương trình bậc hai

Với:

\[
ax^2+bx+c=0,
\]

công thức nghiệm quen thuộc:

\[
x_{1,2}=\frac{-b\pm\sqrt{b^2-4ac}}{2a}.
\]

Nếu \(b>0\) và \(\sqrt{b^2-4ac}\) gần bằng \(b\), tử số:

\[
-b+\sqrt{b^2-4ac}
\]

là hiệu của hai số gần nhau. Các chữ số có nghĩa có thể bị mất khi trừ.

Một cách tính ổn định hơn trong nhiều trường hợp là đặt:

\[
q=-\frac12\left(b+\operatorname{sign}(b)
\sqrt{b^2-4ac}\right),
\]

rồi tính:

\[
x_1=q/a,\qquad x_2=c/q.
\]

Cách này tránh phép trừ hai số gần nhau ở một nghiệm; nghiệm còn lại được suy ra từ tích hai nghiệm \(c/a\). Cần xử lý riêng trường hợp \(q=0\), \(a=0\), biệt thức âm hoặc các trường hợp suy biến.

Hai cách có cùng bậc số phép toán số học \(O(1)\), nhưng hành vi sai số có thể khác nhau đáng kể. Đây là ví dụ rõ ràng rằng cùng độ phức tạp không đồng nghĩa cùng tính ổn định.

## 12. Ví dụ: cộng nhiều số theo thứ tự khác nhau

Với số thực chính xác, phép cộng có tính kết hợp:

\[
(a+b)+c=a+(b+c).
\]

Với số dấu phẩy động, mỗi phép cộng có thể làm tròn, nên hai thứ tự có thể cho kết quả khác nhau.

Xét:

\[
a=10^{16},\qquad b=-10^{16},\qquad c=1.
\]

Trong một định dạng có độ chính xác hữu hạn:

- Tính \((a+b)+c\) có thể cho 1.
- Tính \(a+(b+c)\) có thể cho 0 nếu \(b+c\) bị làm tròn thành \(b\).

Số phép cộng vẫn là hai trong cả hai cách. Work và arithmetic complexity như nhau, nhưng sai số kết quả khác nhau vì cấu trúc tính toán khác nhau.

## 13. Cộng tuần tự và pairwise summation

Tổng:

\[
S=\sum_{i=1}^{n}x_i
\]

có thể được tính tuần tự bằng \(n-1\) phép cộng. Trong mô hình dấu phẩy động chuẩn, một cận sai số tuyệt đối thường dùng là:

\[
|\widehat{S}-S|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|,
\qquad
\gamma_k=\frac{ku}{1-ku},
\]

với \((n-1)u<1\), không có overflow/underflow và các giả định làm tròn phù hợp.

Pairwise summation cộng các phần tử theo cây cân bằng. Số phép cộng vẫn là \(\Theta(n)\), nhưng depth của cây là \(\Theta(\log n)\). Một cận sai số tương ứng thường có dạng:

\[
|\widehat{S}-S|
\le\gamma_{\lceil\log_2 n\rceil}
\sum_{i=1}^{n}|x_i|
\]

với cách tổ chức cây và giả định làm tròn tương ứng.

Pairwise summation thường giảm hệ số tăng sai số từ phụ thuộc \(n\) xuống phụ thuộc \(\log n\), đồng thời hỗ trợ song song hóa. Nó không loại bỏ sai số và kết quả có thể khác tổng tuần tự.

## 14. Kahan summation

Kahan summation dùng một biến hiệu chỉnh để theo dõi phần nhỏ bị mất trong lần cộng trước. Mã giả:

~~~text
kahan_sum(x):
    sum = 0
    correction = 0
    for value in x:
        y = value - correction
        t = sum + y
        correction = (t - sum) - y
        sum = t
    return sum
~~~

Thuật toán vẫn thực hiện \(O(n)\) phép toán số học và dùng \(O(1)\) bộ nhớ phụ. Trong nhiều tình huống, nó cho kết quả chính xác hơn phép cộng tuần tự thông thường, đặc biệt khi cộng các số có độ lớn rất khác nhau.

Kahan summation không phải bảo đảm chính xác tuyệt đối cho mọi dãy và mọi định dạng. Cần xem giả định về rounding, overflow, compiler transformations và dữ liệu. Nó cũng có phụ thuộc tuần tự nên không có depth logarithmic như cây pairwise nếu giữ nguyên vòng lặp cơ bản.

## 15. Ví dụ: giải hệ tuyến tính

Xét hệ:

\[
Ax=b,
\]

trong đó \(A\) là ma trận \(n\times n\).

Khử Gauss với pivoting một phần thường cần:

\[
\Theta(n^3)
\]

phép toán số học và:

\[
\Theta(n^2)
\]

bộ nhớ để lưu ma trận.

Đây là phân tích arithmetic complexity. Nếu các hệ số là số nguyên hoặc hữu tỷ có độ dài bit lớn, độ phức tạp bit còn phụ thuộc độ dài các số trung gian, mẫu số và tử số. Phân tích số học không tự động cho cận bit.

Về ổn định, pivoting một phần thường hoạt động tốt trong thực tế và có các bảo đảm backward-error dưới những giả định nhất định. Tuy nhiên, hệ số tăng trưởng của các phần tử trung gian có thể lớn trong trường hợp xấu; không nên tuyên bố thuật toán luôn có sai số nhỏ độc lập với dữ liệu.

Độ nhạy của nghiệm còn phụ thuộc condition number của \(A\). Nếu \(A\) gần suy biến, một nhiễu nhỏ ở \(A\) hoặc \(b\) có thể làm nghiệm thay đổi mạnh, ngay cả khi thuật toán giải ổn định.

## 16. Độ phức tạp bit của số học chính xác

Số học chính xác (exact arithmetic) tránh sai số làm tròn bằng cách biểu diễn số nguyên hoặc hữu tỷ chính xác. Nhưng nó không miễn phí.

Ví dụ, cộng hai số nguyên \(b\) bit cần \(O(b)\) bit operations; nhân có chi phí \(M(b)\). Trong một thuật toán, tử số và mẫu số của phân số có thể tăng độ dài qua từng bước.

Với phép tính hữu tỷ:

\[
\frac ab+\frac cd=\frac{ad+bc}{bd},
\]

tử số và mẫu số có thể tăng số bit. Rút gọn bằng ước chung lớn nhất giúp giảm kích thước nhưng cũng tốn thời gian.

Exact arithmetic có thể cho đáp án toán học chính xác, nhưng thời gian và bộ nhớ có thể tăng mạnh do bit growth. Vì vậy:

- Exact không đồng nghĩa với nhanh.
- Floating-point không đồng nghĩa với không ổn định.
- Cần phân tích riêng độ dài số và sai số số học.

## 17. Độ chính xác p là một tham số tài nguyên

Trong số học dấu phẩy động hoặc số học độ chính xác tùy ý, có thể xem số bit chính xác \(p\) là một tham số đầu vào của mô hình.

Ta có thể viết:

\[
T(n,p)
\]

để biểu diễn thời gian theo kích thước bài toán \(n\) và độ chính xác \(p\).

Ví dụ:

- Cộng hai số \(p\) bit cần \(O(p)\) bit operations.
- Nhân hai số \(p\) bit cần \(M(p)\).
- Lưu một số \(p\) bit cần \(O(p)\) bộ nhớ.
- Một thuật toán thực hiện \(k(n)\) phép nhân số lớn có thể cần chi phí cỡ \(k(n)M(p)\), nếu mọi toán hạng có kích thước \(O(p)\).

Tăng \(p\) có thể giảm sai số làm tròn nhưng tăng thời gian và bộ nhớ. Chọn độ chính xác vì vậy là một quyết định thuật toán, không chỉ là cấu hình hiển thị.

## 18. Ước lượng độ chính xác cần thiết

Giả sử bài toán well-conditioned với condition number \(\kappa\), và thuật toán backward stable tạo sai số lùi cỡ unit roundoff \(u\). Trong mô hình đơn giản:

\[
\text{relative forward error}
\approx O(\kappa u).
\]

Nếu muốn sai số tương đối không vượt \(\tau\), ta cần chọn độ chính xác sao cho:

\[
\kappa u\lesssim\tau.
\]

Với định dạng nhị phân có \(p\) bit significand và \(u\) xấp xỉ \(2^{-p}\), một ước lượng sơ bộ là:

\[
p\gtrsim\log_2\left(\frac{\kappa}{\tau}\right).
\]

Thường cần thêm guard bits để bù các hằng số, số bước tính, sai số của các phép toán khác và độ không chắc chắn của ước lượng \(\kappa\).

Đây chỉ là quy tắc định cỡ trực giác. Bảo đảm thực tế phải dựa trên cận sai số của thuật toán và bài toán cụ thể; nếu \(\kappa\) rất lớn, tăng precision có thể vẫn không đủ trong giới hạn tài nguyên.

## 19. Trade-off giữa thời gian và độ chính xác

Giả sử có hai thuật toán giải cùng bài toán:

| Thuật toán | Arithmetic work | Sai số/ổn định |
|---|---:|---|
| Cách A | \(O(n^2)\) | Nhanh hơn nhưng có thể khuếch đại sai số trên một số đầu vào |
| Cách B | \(O(n^2)\) | Cùng bậc công việc nhưng backward stable hơn |
| Cách C | \(O(n^2\log p)\) hoặc phụ thuộc \(M(p)\) | Dùng độ chính xác cao hơn để kiểm soát sai số |

Các biểu thức chỉ minh họa rằng độ phức tạp và độ ổn định là hai trục đánh giá. Trong ứng dụng thực tế, có thể chấp nhận một thuật toán tốn thêm hằng số hoặc thêm độ chính xác nếu kết quả đáng tin cậy hơn.

Mặt khác, một thuật toán ổn định nhưng có work quá lớn có thể không đáp ứng thời hạn. Thiết kế tốt thường tìm cách đạt độ ổn định cần thiết với chi phí thấp nhất có thể.

## 20. Phân biệt độ phức tạp với độ chính xác trong benchmark

Một benchmark số học nên ghi riêng:

- Kích thước đầu vào \(n\).
- Độ dài bit hoặc precision \(p\).
- Số phép toán số học hoặc số bit operations ước lượng.
- Thời gian CPU và wall-clock.
- Bộ nhớ cực đại.
- Sai số tuyệt đối và tương đối.
- Condition number hoặc chỉ báo độ nhạy nếu có.
- Loại thuật toán và quy tắc làm tròn.

Nếu chỉ ghi thời gian chạy, ta không biết kết quả có đủ chính xác không. Nếu chỉ ghi sai số, ta không biết phải trả bao nhiêu tài nguyên để đạt độ chính xác đó.

Khi so sánh hai thuật toán, cần dùng cùng đầu vào, cùng precision hoặc ghi rõ sự khác biệt, cùng tiêu chuẩn sai số và cùng cách tạo giá trị tham chiếu.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Cho rằng ít phép toán nghĩa là chính xác | Số phép toán không đo sai số | Phân tích forward/backward error |
| Cho rằng thuật toán ổn định luôn cho sai số tiến nhỏ | Bài toán ill-conditioned có thể khuếch đại nhiễu | Xem condition number |
| Nhầm conditioning với stability | Một thuộc về bài toán, một thuộc về thuật toán | Đánh giá hai yếu tố riêng |
| Xem exact arithmetic là miễn phí | Số trung gian có thể tăng số bit | Phân tích bit complexity và memory |
| Dùng \(O(n^3)\) arithmetic ops làm cận bit | Bỏ qua kích thước hệ số và trung gian | Thêm tham số độ dài bit/precision |
| Đếm flops rồi kết luận thời gian thực | Bỏ qua băng thông, cache và chi phí số lớn | Báo mô hình và benchmark phù hợp |
| Dùng sai số của một bộ dữ liệu làm bảo đảm | Không đại diện cho mọi đầu vào | Chứng minh cận hoặc nêu phạm vi thực nghiệm |
| Nhầm machine epsilon với unit roundoff | Hai đại lượng khác nhau theo quy ước | Nêu rõ định nghĩa và định dạng |
| Cho rằng pairwise/Kahan loại bỏ mọi sai số | Các phương pháp vẫn có sai số và giả định | Báo cận, mô hình và giới hạn |
| Tăng precision mà không xét conditioning | Bài toán quá nhạy có thể vẫn cần tài nguyên rất lớn | Ước lượng \(\kappa\) và precision mục tiêu |
| Bỏ overflow và underflow | Mô hình sai số tương đối chuẩn có thể không còn đúng | Kiểm tra miền biểu diễn và xử lý riêng |

## 22. Quy trình phân tích thuật toán số học

Khi đánh giá một thuật toán có tính toán số:

1. **Xác định bài toán toán học.** Nêu hàm, nghiệm hoặc đại lượng cần tính.
2. **Xác định mô hình đầu vào.** Số nguyên, hữu tỷ, dấu phẩy động, dữ liệu đo hay dữ liệu có nhiễu?
3. **Chọn mô hình chi phí.** Arithmetic operations, bit complexity hay floating-point operations?
4. **Theo dõi kích thước toán hạng.** Số bit hoặc precision tăng ra sao?
5. **Tính thời gian và bộ nhớ.** Bao gồm số trung gian và vùng làm việc.
6. **Định nghĩa sai số.** Chọn absolute, relative, mixed, forward hoặc backward error.
7. **Đánh giá conditioning.** Bài toán có nhạy với nhiễu đầu vào không?
8. **Đánh giá stability.** Thuật toán có kiểm soát sai số làm tròn không?
9. **Kiểm tra trường hợp xấu.** Cancellation, số rất lớn/nhỏ, overflow, underflow và dữ liệu suy biến.
10. **Chọn precision.** Liên hệ mục tiêu sai số với condition number và unit roundoff.
11. **So sánh thuật toán.** Xét cả chi phí, độ chính xác và khả năng song song.
12. **Báo cáo thực nghiệm.** Ghi thời gian, bộ nhớ, precision, sai số và cách tạo tham chiếu.

## 23. Bài tập tự kiểm tra

### Bài 1

Một thuật toán có \(O(n^3)\) phép toán số học. Có thể kết luận nó có \(O(n^3)\) bit operations không?

**Đáp án:** Không. Cần biết độ dài bit của toán hạng và số trung gian; phép toán trên số lớn có thể tốn nhiều bit operations.

### Bài 2

Forward error đo điều gì?

**Đáp án:** Độ lệch giữa kết quả thuật toán trả về và nghiệm đúng, chẳng hạn \(\|\widehat{y}-y\|\).

### Bài 3

Backward error nhỏ có luôn bảo đảm forward error nhỏ không?

**Đáp án:** Không. Nếu bài toán ill-conditioned, condition number lớn có thể khuếch đại sai số lùi thành sai số tiến lớn.

### Bài 4

Conditioning thuộc về bài toán hay thuật toán?

**Đáp án:** Thuộc về bài toán và dữ liệu; stability thuộc về thuật toán và cách thực hiện số học.

### Bài 5

Vì sao hai cách tính tổng có cùng số phép cộng có thể cho kết quả khác nhau?

**Đáp án:** Thứ tự phép cộng khác nhau làm thay đổi các bước làm tròn; phép cộng dấu phẩy động không có tính kết hợp tuyệt đối.

### Bài 6

Nếu thuật toán backward stable và condition number là \(\kappa\), sai số tiến tương đối thường được kỳ vọng ở bậc nào theo unit roundoff \(u\)?

**Đáp án:** Thường ở bậc \(O(\kappa u)\), với các giả định và cận cụ thể của bài toán.

### Bài 7

Tăng precision từ \(p\) lên \(2p\) có thể tác động thế nào?

**Đáp án:** Có thể giảm sai số làm tròn, nhưng tăng kích thước toán hạng, thời gian phép toán số lớn và bộ nhớ. Mức tăng cụ thể phụ thuộc thuật toán số học và mô hình chi phí.

## 24. Kết luận

Độ phức tạp tính toán, sai số số học và tính ổn định là ba tiêu chí độc lập cần được phân tích cùng nhau. Arithmetic complexity đếm số phép toán; bit complexity tính cả độ dài toán hạng; forward error đo độ lệch của kết quả; backward error đo mức nhiễu đầu vào cần thiết để kết quả trở thành nghiệm chính xác; conditioning mô tả độ nhạy của bài toán; stability mô tả cách thuật toán kiểm soát sai số tính toán.

Một thuật toán có thể nhanh nhưng không ổn định, hoặc ổn định nhưng tốn nhiều tài nguyên. Bài toán ill-conditioned có thể khuếch đại sai số ngay cả khi thuật toán backward stable. Số học chính xác loại bỏ làm tròn nhưng có thể tạo số trung gian rất lớn; tăng precision giảm sai số nhưng làm tăng chi phí bit và bộ nhớ.

Vì vậy, đánh giá thuật toán số cần nêu rõ mô hình chi phí, độ dài dữ liệu, tiêu chuẩn sai số, condition number, giả định làm tròn và giới hạn biểu diễn. Chỉ khi kết hợp các thông tin này mới có thể lựa chọn giải pháp vừa đủ nhanh, vừa dùng tài nguyên hợp lý và tạo ra kết quả đáng tin cậy.
