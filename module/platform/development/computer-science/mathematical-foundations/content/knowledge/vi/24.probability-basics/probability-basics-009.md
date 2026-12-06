# Định lý Bayes và ảnh hưởng của xác suất nền

## 1. Vì sao cần định lý Bayes?

Trong nhiều bài toán, ta quan sát một dấu hiệu rồi muốn suy luận nguyên nhân có thể tạo ra dấu hiệu đó. Ví dụ:

- Một bộ lọc phát hiện thư rác và ta muốn biết một email bị đánh dấu có thực sự là thư rác hay không.
- Một phép kiểm tra cho kết quả dương tính và ta muốn đánh giá khả năng người được kiểm tra có tình trạng đang xét.
- Một hệ thống giám sát phát cảnh báo và ta muốn ước lượng khả năng thật sự có sự cố.

Câu hỏi thường gặp là: nếu sự kiện \(A\) đã xảy ra, xác suất quan sát được \(B\) là bao nhiêu, tức \(P(B\mid A)\)? Nhưng trong suy luận, ta thường cần chiều ngược lại: sau khi quan sát \(B\), xác suất \(A\) xảy ra là bao nhiêu, tức \(P(A\mid B)\).

Hai xác suất có điều kiện này nói về hai câu hỏi khác nhau. Định lý Bayes cho phép chuyển từ xác suất của bằng chứng khi biết nguyên nhân sang xác suất của nguyên nhân khi đã quan sát bằng chứng. Khi thực hiện phép chuyển đổi, ta phải tính đến **xác suất nền** (prior probability, hay base rate) của nguyên nhân trước khi quan sát bằng chứng.

## 2. Xác suất có điều kiện và công thức Bayes

Với hai biến cố \(A,B\) và \(P(B)>0\), xác suất có điều kiện của \(A\) khi biết \(B\) là

\[
P(A\mid B)=\frac{P(A\cap B)}{P(B)}.
\]

Tương tự, nếu \(P(A)>0\),

\[
P(B\mid A)=\frac{P(A\cap B)}{P(A)}.
\]

Từ hai biểu thức này, ta có

\[
P(A\cap B)=P(B\mid A)P(A)
\]

và

\[
P(A\cap B)=P(A\mid B)P(B).
\]

Đặt hai vế bằng nhau, ta thu được **định lý Bayes**:

\[
\boxed{
P(A\mid B)=\frac{P(B\mid A)P(A)}{P(B)}
}.
\]

Ý nghĩa của các thành phần:

- \(P(A)\): xác suất tiên nghiệm của \(A\), được xác định trước khi quan sát \(B\).
- \(P(B\mid A)\): khả năng xuất hiện bằng chứng \(B\) nếu \(A\) đúng.
- \(P(B)\): xác suất quan sát bằng chứng \(B\) trong toàn bộ tình huống.
- \(P(A\mid B)\): xác suất hậu nghiệm của \(A\) sau khi đã quan sát \(B\).

Bayes kết hợp xác suất nền với mức độ phù hợp của bằng chứng. Một bằng chứng có thể thường xuất hiện khi \(A\) đúng, nhưng nếu \(A\) vốn rất hiếm và bằng chứng cũng thường xuất hiện khi \(A\) sai, xác suất hậu nghiệm vẫn có thể thấp.

## 3. Xác suất nền và công thức Bayes với nhiều giả thuyết

Thông thường, bằng chứng có thể được giải thích bởi nhiều giả thuyết loại trừ nhau. Giả sử \(A_1,A_2,\ldots,A_n\) tạo thành một phân hoạch của không gian mẫu:

- Các biến cố đôi một không giao nhau.
- Hợp của chúng là toàn bộ không gian mẫu.
- \(P(B)>0\).

Theo công thức xác suất toàn phần:

\[
P(B)=\sum_{i=1}^{n}P(B\mid A_i)P(A_i).
\]

Thay vào công thức Bayes, ta có

\[
\boxed{
P(A_j\mid B)=
\frac{P(B\mid A_j)P(A_j)}
{\sum_{i=1}^{n}P(B\mid A_i)P(A_i)}
}.
\]

Mẫu số là tổng xác suất tạo ra bằng chứng \(B\) từ tất cả các giả thuyết. Vì vậy, không thể chỉ xét khả năng \(B\) xuất hiện khi một giả thuyết đúng; cần so sánh với khả năng \(B\) xuất hiện trong những trường hợp còn lại.

**Xác suất nền** là xác suất tiên nghiệm của giả thuyết trước khi nhận bằng chứng. Nếu một lỗi chỉ xảy ra ở 1 trong 10.000 giao dịch, thì xác suất nền của lỗi là \(0{,}0001\). Dù một tín hiệu có khả năng phát hiện lỗi cao, số lượng trường hợp không lỗi rất lớn vẫn có thể tạo ra nhiều cảnh báo sai.

## 4. Ví dụ kinh điển: kiểm tra có độ nhạy cao nhưng xác suất mắc bệnh sau kết quả dương tính không cao

Giả sử một quần thể có 10.000 người và các thông số của một phép kiểm tra giả định như sau:

- Tỷ lệ người có tình trạng \(D\) trong quần thể là \(1\%\).
- Độ nhạy (sensitivity) là \(99\%\): nếu một người có \(D\), xác suất kết quả dương tính là \(99\%\).
- Độ đặc hiệu (specificity) là \(95\%\): nếu một người không có \(D\), xác suất kết quả âm tính là \(95\%\).

Ta cần tính xác suất một người thật sự có \(D\) khi kết quả kiểm tra dương tính, tức \(P(D\mid +)\).

### 4.1. Chuyển tỷ lệ thành số lượng

Trong 10.000 người:

| Nhóm thực tế | Số người | Dương tính | Âm tính |
|---|---:|---:|---:|
| Có \(D\) | 100 | 99 | 1 |
| Không có \(D\) | 9.900 | 495 | 9.405 |
| Tổng | 10.000 | 594 | 9.406 |

Trong 100 người có \(D\), phép kiểm tra phát hiện đúng 99 người. Trong 9.900 người không có \(D\), tỷ lệ dương tính giả là \(1-0{,}95=5\%\), nên có \(9.900\times0{,}05=495\) kết quả dương tính giả.

Tổng cộng có \(99+495=594\) người nhận kết quả dương tính. Chỉ 99 người trong số đó thật sự có \(D\).

### 4.2. Áp dụng định lý Bayes

Ta có:

\[
P(D)=0{,}01,\quad
P(+\mid D)=0{,}99,\quad
P(+\mid \neg D)=0{,}05.
\]

Theo xác suất toàn phần:

\[
\begin{aligned}
P(+)
&=P(+\mid D)P(D)\\
&\quad+P(+\mid\neg D)P(\neg D)\\
&=0{,}99\cdot0{,}01+0{,}05\cdot0{,}99\\
&=0{,}0594.
\end{aligned}
\]

Do đó:

\[
\begin{aligned}
P(D\mid +)
&=\frac{P(+\mid D)P(D)}{P(+)}\\
&=\frac{0{,}99\cdot0{,}01}{0{,}0594}\\
&=\frac{99}{594}\\
&=\frac16\approx16{,}67\%.
\end{aligned}
\]

Kết quả dương tính không đồng nghĩa với xác suất có \(D\) là \(99\%\). Con số \(99\%\) là độ nhạy \(P(+\mid D)\), còn điều cần tìm là xác suất hậu nghiệm \(P(D\mid+)\).

### 4.3. Vì sao xác suất nền ảnh hưởng mạnh?

Trong ví dụ trên, nhóm không có \(D\) lớn gấp 99 lần nhóm có \(D\). Chỉ 5% của nhóm lớn này nhận kết quả dương tính giả, nhưng số dương tính giả (495) vẫn lớn hơn nhiều số dương tính thật (99).

Nếu giữ độ nhạy \(99\%\) nhưng tăng độ đặc hiệu lên \(99{,}9\%\), tỷ lệ dương tính giả chỉ còn \(0{,}1\%\). Khi đó:

\[
P(D\mid+)
=
\frac{0{,}99\cdot0{,}01}
{0{,}99\cdot0{,}01+0{,}001\cdot0{,}99}
\approx90{,}91\%.
\]

Một thay đổi nhỏ trong tỷ lệ dương tính giả tạo ra thay đổi lớn ở xác suất hậu nghiệm. Điều này đặc biệt quan trọng khi sự kiện cần phát hiện rất hiếm.

## 5. Độ nhạy, độ đặc hiệu và giá trị dự đoán

Trong ví dụ kiểm tra, ta cần phân biệt bốn đại lượng:

| Đại lượng | Công thức | Ý nghĩa |
|---|---|---|
| Độ nhạy | \(P(+\mid D)\) | Tỷ lệ dương tính trong nhóm thật sự có \(D\) |
| Độ đặc hiệu | \(P(-\mid\neg D)\) | Tỷ lệ âm tính trong nhóm không có \(D\) |
| Tỷ lệ dương tính giả | \(P(+\mid\neg D)=1-\text{độ đặc hiệu}\) | Tỷ lệ người không có \(D\) nhưng nhận kết quả dương tính |
| Giá trị dự đoán dương | \(P(D\mid+)\) | Tỷ lệ có \(D\) trong nhóm nhận kết quả dương tính |

Độ nhạy và độ đặc hiệu được tính khi đã biết tình trạng thực tế. Giá trị dự đoán dương được tính khi đã biết kết quả kiểm tra. Chúng không thể hoán đổi cho nhau.

Tương tự, **giá trị dự đoán âm** là \(P(\neg D\mid-)\), xác suất không có \(D\) khi nhận kết quả âm tính. Theo Bayes:

\[
P(\neg D\mid-)
=
\frac{P(-\mid\neg D)P(\neg D)}
{P(-\mid D)P(D)+P(-\mid\neg D)P(\neg D)}.
\]

Cả giá trị dự đoán dương và âm đều phụ thuộc vào xác suất nền của quần thể được kiểm tra.

## 6. Tỷ số khả dĩ và cập nhật xác suất bằng chứng

Một cách nhìn khác về định lý Bayes là so sánh **tỷ số khả dĩ** (likelihood ratio). Với bằng chứng \(B\) và giả thuyết \(A\), nếu các xác suất liên quan nằm trong khoảng cho phép, tỷ số khả dĩ của \(B\) là

\[
LR(B)=\frac{P(B\mid A)}{P(B\mid\neg A)}.
\]

- Nếu \(LR(B)>1\), bằng chứng \(B\) ủng hộ \(A\) hơn \(\neg A\).
- Nếu \(LR(B)<1\), bằng chứng \(B\) ủng hộ \(\neg A\) hơn \(A\).
- Nếu \(LR(B)=1\), bằng chứng có cùng khả năng xuất hiện dưới hai giả thuyết và không làm thay đổi tỷ lệ giữa chúng.

Dạng odds của Bayes là

\[
\boxed{
\frac{P(A\mid B)}{P(\neg A\mid B)}
=
\frac{P(A)}{P(\neg A)}
\cdot
\frac{P(B\mid A)}{P(B\mid\neg A)}
}.
\]

Trong đó:

- **Odds tiên nghiệm** là \(P(A)/P(\neg A)\).
- **Tỷ số khả dĩ** cho biết bằng chứng nghiêng về giả thuyết nào.
- **Odds hậu nghiệm** là odds sau khi cập nhật bằng chứng.

Với ví dụ kiểm tra ở trên:

\[
LR(+)=\frac{0{,}99}{0{,}05}=19{,}8.
\]

Odds tiên nghiệm là \(0{,}01/0{,}99=1/99\). Do đó:

\[
\text{Odds hậu nghiệm}
=\frac1{99}\cdot19{,}8
=0{,}2
=\frac15.
\]

Odds \(1:5\) tương ứng với xác suất \(1/(1+5)=1/6\), đúng với kết quả \(16{,}67\%\) đã tính.

### 6.1. Cập nhật nhiều bằng chứng

Nếu có các bằng chứng \(B_1,B_2,\ldots,B_m\), ta có thể cập nhật odds lần lượt. Trong trường hợp các bằng chứng **độc lập có điều kiện khi biết giả thuyết** (và cũng độc lập có điều kiện dưới giả thuyết đối lập), tỷ số khả dĩ kết hợp bằng tích:

\[
LR(B_1,\ldots,B_m)
=\prod_{i=1}^{m}
\frac{P(B_i\mid A)}{P(B_i\mid\neg A)}.
\]

Vì vậy,

\[
\text{Odds hậu nghiệm}
=
\text{Odds tiên nghiệm}\times
\prod_{i=1}^{m}LR(B_i).
\]

Không được nhân các tỷ số khả dĩ nếu bằng chứng phụ thuộc lẫn nhau mà chưa mô hình hóa sự phụ thuộc. Ví dụ, hai cảnh báo được tạo từ cùng một cảm biến và cùng một tín hiệu gốc thường không phải hai bằng chứng độc lập.

## 7. Ảnh hưởng của xác suất nền trong các ứng dụng máy tính

Định lý Bayes không chỉ dùng trong các ví dụ kiểm tra. Nó còn giúp diễn giải kết quả của nhiều hệ thống phân loại và phát hiện sự kiện hiếm.

### 7.1. Phát hiện thư rác

Giả sử trong một tập email, chỉ \(2\%\) email là thư rác. Một bộ lọc có:

\[
P(\text{đánh dấu}\mid\text{rác})=0{,}95
\]

và

\[
P(\text{đánh dấu}\mid\text{không rác})=0{,}02.
\]

Xác suất một email bị đánh dấu thật sự là thư rác bằng

\[
\begin{aligned}
P(\text{rác}\mid\text{đánh dấu})
&=\frac{0{,}95\cdot0{,}02}
{0{,}95\cdot0{,}02+0{,}02\cdot0{,}98}\\
&=\frac{0{,}019}{0{,}0386}\\
&\approx49{,}22\%.
\end{aligned}
\]

Dù bộ lọc phát hiện được 95% thư rác, chỉ khoảng một nửa email bị đánh dấu trong quần thể giả định này thực sự là thư rác. Nguyên nhân là số email bình thường nhiều hơn đáng kể.

### 7.2. Phát hiện lỗi hiếm trong hệ thống

Giả sử một hệ thống giám sát chỉ gặp lỗi nghiêm trọng ở \(0{,}1\%\) phiên chạy. Một cảnh báo có độ nhạy \(99\%\) và tỷ lệ cảnh báo giả \(1\%\). Xác suất có lỗi khi thấy cảnh báo là

\[
\begin{aligned}
P(\text{lỗi}\mid\text{cảnh báo})
&=\frac{0{,}99\cdot0{,}001}
{0{,}99\cdot0{,}001+0{,}01\cdot0{,}999}\\
&=\frac{0{,}00099}{0{,}01098}\\
&\approx9{,}02\%.
\end{aligned}
\]

Một hệ thống có độ nhạy cao vẫn có thể tạo ra phần lớn cảnh báo sai khi sự cố rất hiếm. Vì vậy, khi đánh giá hệ thống giám sát, không nên chỉ báo cáo độ nhạy; cần xem cả tỷ lệ cảnh báo giả và tỷ lệ sự cố nền.

## 8. Quy trình giải bài toán Bayes

Khi gặp bài toán suy luận từ bằng chứng, có thể thực hiện theo các bước:

1. **Xác định giả thuyết:** đặt tên biến cố cần suy luận, chẳng hạn \(D\) là “có lỗi”.
2. **Xác định bằng chứng:** ghi rõ biến cố đã quan sát, chẳng hạn \(B\) là “hệ thống phát cảnh báo”.
3. **Tìm xác suất nền:** xác định \(P(D)\) và \(P(\neg D)\) trước khi quan sát bằng chứng.
4. **Tìm khả năng có điều kiện:** xác định \(P(B\mid D)\) và \(P(B\mid\neg D)\).
5. **Tính xác suất bằng chứng:** dùng công thức xác suất toàn phần.
6. **Áp dụng Bayes:** tính \(P(D\mid B)\).
7. **Kiểm tra ý nghĩa:** xác suất hậu nghiệm phải nằm trong \([0,1]\), và cần phân biệt rõ xác suất có điều kiện theo hai chiều.

Với bài toán có nhiều giả thuyết, hãy bảo đảm các giả thuyết tạo thành một phân hoạch hoặc bổ sung các trường hợp còn thiếu. Nếu các giả thuyết không loại trừ nhau, không thể dùng trực tiếp công thức tổng xác suất toàn phần ở dạng phân hoạch mà không điều chỉnh mô hình.

## 9. Những lỗi suy luận thường gặp

- **Đảo ngược xác suất có điều kiện:** \(P(B\mid A)\) không nói chung bằng \(P(A\mid B)\). Độ nhạy không phải giá trị dự đoán dương.
- **Bỏ qua xác suất nền:** chỉ nhìn vào độ chính xác hoặc tỷ lệ phát hiện mà không tính mức phổ biến của sự kiện.
- **Nhầm độ đặc hiệu với tỷ lệ dương tính giả:** tỷ lệ dương tính giả bằng \(1-\text{độ đặc hiệu}\).
- **Chỉ đếm trường hợp dương tính thật:** phải tính cả dương tính giả trong mẫu số khi tính \(P(A\mid B)\).
- **Coi các bằng chứng là độc lập:** không được nhân các xác suất hoặc tỷ số khả dĩ nếu chưa có giả thiết độc lập phù hợp.
- **Dùng tỷ lệ nền sai quần thể:** xác suất nền phải tương ứng với nhóm đối tượng và bối cảnh đang xét. Một mô hình được đánh giá trên tập dữ liệu cân bằng có thể cho giá trị dự đoán khác khi triển khai trong quần thể có tỷ lệ sự kiện rất thấp.

## 10. Bài tập tự kiểm tra

**Bài 1.** Một lỗi xuất hiện trong \(2\%\) yêu cầu. Bộ phát hiện có độ nhạy \(90\%\) và tỷ lệ dương tính giả \(5\%\). Tính xác suất một yêu cầu thật sự có lỗi khi bộ phát hiện báo lỗi.

**Bài 2.** Một bộ lọc thư rác đánh dấu đúng \(98\%\) thư rác và đánh dấu nhầm \(1\%\) email bình thường. Nếu \(5\%\) email là thư rác, tính xác suất email bị đánh dấu thực sự là thư rác.

**Bài 3.** Giải thích vì sao tăng độ đặc hiệu có thể làm tăng giá trị dự đoán dương rất mạnh khi sự kiện cần phát hiện hiếm.

**Bài 4.** Một bằng chứng có \(P(B\mid A)=0{,}8\) và \(P(B\mid\neg A)=0{,}2\). Tính tỷ số khả dĩ của bằng chứng và giải thích ý nghĩa.

**Bài 5.** Hai cảnh báo cùng được tạo ra từ một cảm biến và cùng phụ thuộc vào một tín hiệu đo. Vì sao không nên mặc nhiên nhân hai tỷ số khả dĩ như thể hai cảnh báo độc lập?

**Đáp án kiểm tra:**

- Bài 1:

\[
P(A\mid+)=
\frac{0{,}90\cdot0{,}02}
{0{,}90\cdot0{,}02+0{,}05\cdot0{,}98}
=\frac{0{,}018}{0{,}067}
\approx26{,}87\%.
\]

- Bài 2:

\[
P(\text{rác}\mid\text{đánh dấu})
=
\frac{0{,}98\cdot0{,}05}
{0{,}98\cdot0{,}05+0{,}01\cdot0{,}95}
\approx83{,}76\%.
\]

- Bài 3: Khi sự kiện hiếm, số trường hợp không có sự kiện rất lớn. Giảm tỷ lệ dương tính giả sẽ làm giảm đáng kể số cảnh báo sai, nhờ đó tăng tỷ lệ trường hợp dương tính thật trong tổng số kết quả dương tính.
- Bài 4: \(LR(B)=0{,}8/0{,}2=4\). Bằng chứng \(B\) có khả năng xuất hiện dưới \(A\) cao gấp 4 lần so với dưới \(\neg A\), nên làm odds của \(A\) tăng gấp 4.
- Bài 5: Hai cảnh báo có thể mang thông tin trùng lặp vì cùng phụ thuộc một tín hiệu. Khi đó xác suất đồng thời phải được tính có điều kiện theo cấu trúc phụ thuộc; nhân hai tỷ số khả dĩ riêng lẻ sẽ đếm lặp bằng chứng.

Định lý Bayes giúp chuyển xác suất của bằng chứng dưới một giả thuyết thành xác suất của giả thuyết sau khi quan sát bằng chứng. Xác suất nền quyết định điểm xuất phát của phép suy luận; kết hợp nó với độ tin cậy và khả năng tạo cảnh báo sai của bằng chứng giúp đánh giá đúng kết quả trong các bài toán xác suất, phân loại và phát hiện sự kiện hiếm.
