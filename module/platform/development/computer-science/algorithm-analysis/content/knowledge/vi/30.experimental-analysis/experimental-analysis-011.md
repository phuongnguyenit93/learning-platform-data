# Đồ thị log–log và giới hạn của suy ra số mũ từ dữ liệu

Đồ thị log–log là công cụ thường dùng để quan sát cách thời gian chạy tăng theo kích thước đầu vào. Nếu thời gian có dạng gần:

\[
T(n)\approx c n^p
\]

thì lấy logarit hai vế cho ta:

\[
\log T(n)\approx\log c+p\log n
\]

Trên đồ thị có trục hoành \(\log n\) và trục tung \(\log T(n)\), dữ liệu có thể nằm gần một đường thẳng. Độ dốc của đường thẳng là ước lượng số mũ \(p\).

Tuy nhiên, một đường thẳng đẹp trên một khoảng kích thước hữu hạn không chứng minh thuật toán có độ phức tạp \(\Theta(n^p)\). Hằng số, số hạng bậc thấp, chi phí khởi động, cache, I/O, nhiễu đo và sự thay đổi của workload có thể làm độ dốc quan sát được khác số mũ tiệm cận.

Bài học này giải thích cách dựng và đọc đồ thị log–log, cách ước lượng số mũ từ dữ liệu, rồi phân tích các trường hợp dễ gây kết luận sai. Mục tiêu là dùng đồ thị để kiểm tra giả thuyết tăng trưởng và phát hiện điểm chuyển chế độ, không biến kết quả benchmark thành một chứng minh Big-O.

## 1. Đồ thị log–log biểu diễn điều gì?

Giả sử đo thời gian chạy \(T(n)\) ở nhiều kích thước đầu vào \(n\). Trên đồ thị thông thường, ta vẽ:

- Trục hoành: kích thước đầu vào \(n\).
- Trục tung: thời gian chạy \(T(n)\).

Nếu \(n\) tăng qua nhiều bậc độ lớn, các giá trị nhỏ có thể bị dồn sát gốc. Đồ thị log–log lấy logarit cho cả hai trục:

\[
x=\log n,\qquad y=\log T(n)
\]

Nhờ vậy, ta quan sát được xu hướng tăng trưởng trên phạm vi kích thước rộng hơn.

Cơ số logarit không làm thay đổi độ dốc nếu dùng cùng một cơ số cho cả hai trục. Có thể dùng \(\ln\), \(\log_2\) hoặc \(\log_{10}\), miễn nhất quán.

### Ví dụ hàm lũy thừa

Nếu:

\[
T(n)=c n^p
\]

thì:

\[
\log T(n)=\log c+p\log n
\]

Đây là phương trình đường thẳng:

\[
y=\alpha+px
\]

với \(\alpha=\log c\). Vì vậy, độ dốc \(p\) của đường thẳng trên đồ thị log–log tương ứng với số mũ của hàm lũy thừa.

Một số trường hợp:

| Hàm tăng trưởng | Độ dốc log–log khi \(n\) đủ lớn |
|---|---:|
| \(T(n)=c\) | 0 |
| \(T(n)=cn\) | 1 |
| \(T(n)=cn\log n\) | Tiến gần 1 từ phía trên |
| \(T(n)=cn^2\) | 2 |
| \(T(n)=cn^3\) | 3 |

Độ dốc là chỉ báo về dạng tăng trưởng đang quan sát, không tự nó chứng minh cận tiệm cận.

## 2. Ước lượng số mũ từ hai điểm đo

Với hai phép đo \((n_1,T_1)\) và \((n_2,T_2)\), độ dốc secant trên đồ thị log–log là:

\[
\boxed{
p_{\text{eff}}
=\frac{\log T_2-\log T_1}
{\log n_2-\log n_1}
}
\]

Tương đương:

\[
p_{\text{eff}}
=\frac{\log(T_2/T_1)}{\log(n_2/n_1)}
\]

Đây là **số mũ hiệu dụng** (*effective exponent*) trên khoảng từ \(n_1\) đến \(n_2\).

### Ví dụ

Nếu tăng kích thước đầu vào gấp đôi và thời gian tăng gấp bốn:

\[
\frac{n_2}{n_1}=2,\qquad
\frac{T_2}{T_1}=4
\]

thì:

\[
p_{\text{eff}}=\frac{\log4}{\log2}=2
\]

Dữ liệu trên khoảng đó phù hợp với tăng trưởng bậc hai.

Nếu thời gian chỉ tăng gấp đôi khi kích thước tăng gấp đôi:

\[
p_{\text{eff}}=1
\]

thì dữ liệu phù hợp với tăng trưởng tuyến tính trên khoảng đo.

### Không nên dùng một cặp điểm duy nhất

Một cặp điểm rất nhạy với nhiễu đo. Nên đo nhiều kích thước, lặp lại mỗi kích thước và xem xu hướng của nhiều khoảng liên tiếp. Nếu độ dốc thay đổi mạnh, có thể thuật toán đang ở các chế độ khác nhau hoặc dữ liệu đo chưa ổn định.

## 3. Hồi quy tuyến tính trên logarit

Với nhiều điểm đo, đặt:

\[
x_i=\log n_i,\qquad y_i=\log T_i
\]

Ta khớp mô hình:

\[
y_i=\alpha+p x_i+\varepsilon_i
\]

Trong đó:

- \(\alpha\): hệ số chặn, liên quan đến hằng số \(c\).
- \(p\): độ dốc cần ước lượng.
- \(\varepsilon_i\): sai số đo và phần mô hình chưa giải thích.

Nếu dùng hồi quy bình phương tối thiểu, ước lượng độ dốc là:

\[
\widehat p=
\frac{\sum_i(x_i-\overline x)(y_i-\overline y)}
{\sum_i(x_i-\overline x)^2}
\]

Hệ số chặn được ước lượng bằng:

\[
\widehat\alpha=\overline y-\widehat p\,\overline x
\]

Nếu mô hình lũy thừa phù hợp, ta có:

\[
\widehat c=e^{\widehat\alpha}
\]

khi dùng logarit tự nhiên.

### Cần xem phần dư

Sau khi khớp đường thẳng, tính phần dư:

\[
r_i=y_i-(\widehat\alpha+\widehat p x_i)
\]

Nếu phần dư có cấu trúc rõ ràng, chẳng hạn cong lên hoặc cong xuống theo \(x_i\), mô hình lũy thừa đơn có thể không phù hợp trên toàn khoảng đo.

Không nên chỉ báo cáo hệ số \(R^2\) cao. Một đường thẳng có thể khớp tốt trong một khoảng hẹp dù hàm thật là \(n\log n\), hàm mũ hoặc tổng của nhiều số hạng.

## 4. Độ dốc hiệu dụng có thể thay đổi theo n

Nếu \(T(n)\) không phải một lũy thừa thuần, độ dốc trên đồ thị log–log có thể thay đổi theo kích thước.

Đạo hàm:

\[
p_{\text{eff}}(n)
=\frac{d\log T(n)}{d\log n}
=\frac{nT'(n)}{T(n)}
\]

mô tả độ dốc cục bộ khi hàm khả vi. Trong dữ liệu rời rạc, ta ước lượng bằng công thức hai điểm ở phần trước.

### Ví dụ: số hạng bậc hai cộng tuyến tính

Giả sử:

\[
T(n)=an^2+bn+c
\]

Khi \(n\) nhỏ, \(bn+c\) có thể chi phối. Khi \(n\) lớn, \(an^2\) chi phối và độ dốc tiến gần 2.

Vì vậy, một benchmark chỉ đo kích thước nhỏ có thể cho độ dốc gần 1 dù số hạng tiệm cận là bậc hai.

Điểm mà \(an^2\) bắt đầu lớn hơn rõ rệt \(bn+c\) là một điểm chuyển chế độ (*crossover*). Muốn quan sát số mũ tiệm cận, cần đo đủ xa sau điểm chuyển này, nếu tài nguyên cho phép.

## 5. Hàm n log n có thể trông gần tuyến tính

Xét:

\[
T(n)=cn\log n
\]

Lấy logarit:

\[
\log T(n)=\log c+\log n+\log\log n
\]

Độ dốc cục bộ là:

\[
p_{\text{eff}}(n)
=1+\frac{1}{\log n}
\]

với logarit tự nhiên trong biểu thức này.

Khi \(n\) tăng, số hạng \(1/\log n\) giảm chậm và độ dốc tiến gần 1. Trên một khoảng đo hữu hạn, đường cong có thể rất gần đường thẳng có độ dốc 1.

Do đó, không thể chỉ nhìn đồ thị log–log và kết luận \(T(n)=\Theta(n)\) nếu dữ liệu cũng có thể phù hợp với \(n\log n\).

### Cách kiểm tra bổ sung

Có thể so sánh các tỷ lệ:

- Nếu \(T(n)/n\) gần hằng số, dữ liệu có thể phù hợp với tuyến tính.
- Nếu \(T(n)/(n\log n)\) gần hằng số, dữ liệu có thể phù hợp với \(n\log n\).
- Nếu \(T(n)/n^2\) gần hằng số, dữ liệu có thể phù hợp với bậc hai.

Đây vẫn là kiểm tra thực nghiệm trên miền đo, không phải chứng minh tiệm cận.

## 6. Hàm mũ nên được xem trên đồ thị nào?

Giả sử:

\[
T(n)=c a^n,\qquad a>1
\]

Lấy logarit:

\[
\log T(n)=\log c+n\log a
\]

Vì vậy, đồ thị \(\log T(n)\) theo \(n\) là đường thẳng. Đây là đồ thị bán log (*semi-log*), chỉ lấy log ở trục thời gian.

Trên đồ thị log–log:

\[
\log T(n)=\log c+n\log a
\]

không phải hàm tuyến tính theo \(\log n\). Độ dốc hiệu dụng là:

\[
p_{\text{eff}}(n)
=n\ln a
\]

với logarit tự nhiên. Độ dốc log–log tăng tuyến tính theo \(n\), không tiến đến một hằng số.

Trong thực tế, nếu thời gian tăng quá nhanh, ta có thể không đo được đủ kích thước lớn để thấy rõ dạng hàm mũ. Cần kết hợp đồ thị, phân tích thuật toán và giới hạn của dữ liệu đo.

## 7. Hằng số và chi phí cố định làm lệch độ dốc

Thời gian đo thường có dạng:

\[
T_{\text{measured}}(n)
=T_{\text{algorithm}}(n)+T_0
\]

Trong đó \(T_0\) có thể gồm:

- Khởi tạo tiến trình hoặc runtime.
- Tạo dữ liệu đầu vào.
- Khởi tạo bộ nhớ hoặc cấu trúc dữ liệu.
- Chi phí gọi hàm và đồng hồ đo.
- Chi phí cố định của I/O.

Nếu thuật toán thực sự chạy tuyến tính \(cn\), ta đo:

\[
T(n)=T_0+cn
\]

Ở kích thước nhỏ, \(T_0\) có thể chi phối và làm độ dốc log–log thấp hơn 1. Khi \(n\) đủ lớn, phần \(cn\) chi phối và độ dốc tiến gần 1.

Nếu thời gian đo rất nhỏ so với độ phân giải của đồng hồ, sai số tương đối có thể lớn. Cần tăng số lần lặp trong một lần đo hoặc dùng công cụ đo phù hợp.

## 8. Thiết kế kích thước đầu vào

Muốn ước lượng độ dốc, nên chọn nhiều kích thước trải trên một khoảng đủ rộng.

Một cách thường dùng là tăng kích thước theo cấp số nhân:

\[
n_i=n_0r^i,\qquad r>1
\]

Ví dụ có thể tăng gấp đôi hoặc gấp bốn sau mỗi mức. Các điểm cách đều trên trục log giúp quan sát sự thay đổi theo nhiều bậc độ lớn.

Nếu chỉ tăng \(n\) một lượng nhỏ quanh một giá trị, độ dốc có thể khó phân biệt giữa \(n\), \(n\log n\) và \(n^{1.1}\).

### Chọn dữ liệu đại diện

Cần xác định thuật toán đang được đo theo:

- Worst-case input.
- Average-case theo một phân phối cụ thể.
- Best-case.
- Dữ liệu thực tế hoặc trace đã thu thập.

Ví dụ, thuật toán sắp xếp có thể có thời gian khác nhau trên mảng đã sắp xếp, đảo ngược, gần sắp xếp hoặc ngẫu nhiên. Nếu chỉ đo một loại dữ liệu, độ dốc thu được chỉ mô tả loại dữ liệu đó.

Với số nguyên, cần xác định kích thước theo số phần tử hay tổng số bit của giá trị. Nếu số nguyên lớn dần theo \(n\), chi phí phép toán có thể tăng dù số phần tử giữ nguyên.

## 9. Lặp lại phép đo và mô tả nhiễu

Một lần đo không đủ để ước lượng thời gian ổn định. Với mỗi kích thước \(n\), nên chạy nhiều lần độc lập hoặc nhiều lần đo được kiểm soát.

Các thống kê thường dùng:

- Trung vị thời gian.
- Trung bình và độ lệch chuẩn.
- Phân vị cao như p95 hoặc p99 nếu quan tâm tail latency.
- Khoảng tin cậy cho trung bình hoặc cho độ dốc.

Trung vị ít nhạy với một vài lần chạy bị gián đoạn. Trung bình phù hợp khi muốn ước lượng kỳ vọng và phân phối có đặc điểm phù hợp. Cần nêu rõ thống kê nào được dùng khi khớp mô hình log–log.

### Nhiễu nhân và nhiễu cộng

Nếu thời gian đo có nhiễu nhân, ví dụ lần chạy này nhanh hơn 5% và lần khác chậm hơn 8%, logarit có thể biến nhiễu nhân thành sai số cộng tương đối dễ mô hình hóa.

Nếu nhiễu chủ yếu là cộng cố định, lấy log có thể làm méo các điểm thời gian nhỏ. Khi đó, cần xem xét mô hình có hằng số cộng hoặc đo lại ở kích thước đủ lớn.

Không nên loại bỏ outlier chỉ vì nó không nằm trên đường thẳng. Trước hết phải tìm nguyên nhân như context switch, page fault, GC, thermal throttling hoặc tải nền.

## 10. Điểm chuyển chế độ và hiệu ứng phần cứng

Độ dốc có thể thay đổi khi dữ liệu vượt qua một ngưỡng tài nguyên:

- Vừa L1 cache nhưng không còn vừa L2.
- Vừa LLC nhưng không còn vừa RAM.
- Vượt RAM và bắt đầu dùng bộ nhớ ngoài.
- Một cấu trúc dữ liệu bắt đầu gây nhiều page fault.
- Bộ cấp phát chuyển sang chiến lược khác.
- Thuật toán chuyển từ một nhánh triển khai sang nhánh khác.

Ví dụ, một phép quét mảng có thể rất nhanh khi toàn bộ dữ liệu nằm trong cache. Khi kích thước vượt cache, băng thông DRAM chi phối và độ dốc thời gian thay đổi. Khi vượt RAM, I/O ngoài bộ nhớ có thể làm thời gian tăng mạnh hơn nữa.

Một đường log–log có nhiều đoạn gần thẳng với độ dốc khác nhau thường phản ánh nhiều chế độ, không nhất thiết là lỗi đo.

## 11. Đồ thị log–log không chứng minh Big-O

Big-O là phát biểu về hành vi khi \(n\) tiến tới vô hạn:

\[
T(n)=O(f(n))
\]

nghĩa là tồn tại hằng số \(c,n_0\) sao cho:

\[
T(n)\leq cf(n),\qquad n\geq n_0
\]

Benchmark chỉ quan sát một tập hữu hạn giá trị \(n\). Không thể từ một số điểm hữu hạn chứng minh bất đẳng thức cho mọi \(n\) đủ lớn.

Một đường thẳng có độ dốc 2 trên miền đo có thể:

- Thật sự phản ánh thuật toán bậc hai.
- Là đoạn trung gian của hàm khác.
- Bị ảnh hưởng bởi chi phí cố định hoặc cache.
- Là kết quả của dữ liệu đầu vào cụ thể.
- Che giấu một điểm chuyển chế độ ở kích thước lớn hơn.

Đồ thị log–log nên được dùng để kiểm tra giả thuyết, tìm điểm bất thường và chọn kích thước benchmark tiếp theo. Chứng minh độ phức tạp vẫn cần phân tích mã, vòng lặp, truy hồi hoặc mô hình chi phí.

## 12. Ví dụ: phân biệt tuyến tính, n log n và bậc hai

Giả sử có ba giả thuyết:

\[
H_1:T(n)=c_1n
\]

\[
H_2:T(n)=c_2n\log n
\]

\[
H_3:T(n)=c_3n^2
\]

Trên đồ thị log–log:

- \(H_1\) có độ dốc 1.
- \(H_2\) có độ dốc tiến gần 1 nhưng thay đổi chậm.
- \(H_3\) có độ dốc 2 khi số hạng bậc hai chi phối.

Có thể so sánh thêm:

\[
\frac{T(n)}n,\qquad
\frac{T(n)}{n\log n},\qquad
\frac{T(n)}{n^2}
\]

Nếu một tỷ lệ dần ổn định khi \(n\) tăng, giả thuyết tương ứng có thể phù hợp hơn. Tuy nhiên, hằng số và miền đo vẫn có thể khiến nhiều mô hình cùng khớp dữ liệu.

Một phương pháp tốt là khớp nhiều mô hình, xem phần dư, khoảng tin cậy và kiểm tra dự đoán trên kích thước chưa dùng để khớp.

## 13. Quy trình phân tích đồ thị log–log

Có thể dùng quy trình sau:

1. Xác định đúng biến kích thước đầu vào \(n\), kể cả độ dài bit nếu cần.
2. Nêu loại dữ liệu: worst-case, random, average-case hoặc trace thực tế.
3. Chọn các kích thước trải trên nhiều bậc độ lớn, thường theo cấp số nhân.
4. Đo lặp lại và ghi rõ warm-up, seed, môi trường, cache và I/O.
5. Tổng hợp thời gian bằng thống kê phù hợp.
6. Vẽ đồ thị log–log và ước lượng độ dốc.
7. Tính độ dốc hiệu dụng giữa các cặp điểm liên tiếp để phát hiện điểm chuyển chế độ.
8. Khớp hồi quy tuyến tính trên logarit nếu mô hình lũy thừa là giả thuyết hợp lý.
9. Xem phần dư, khoảng tin cậy và các điểm có ảnh hưởng lớn.
10. So sánh với các mô hình thay thế như \(n\log n\), đa thức có số hạng thấp hoặc hàm mũ.
11. Kiểm tra giả thuyết trên kích thước hoặc trace chưa dùng khi khớp.
12. Kết luận đây là bằng chứng thực nghiệm hỗ trợ một mô hình, không phải chứng minh tiệm cận.

## 14. Những lỗi thường gặp

**Đọc độ dốc như một chứng minh Big-O.** Độ dốc chỉ là ước lượng trên miền đo hữu hạn.

**Dùng quá ít kích thước đầu vào.** Một vài điểm có thể tạo ra đường thẳng giả.

**Không đo lặp lại.** Nhiễu hệ thống có thể làm thay đổi đáng kể độ dốc.

**Bỏ qua hằng số khởi động.** \(T_0+cn\) có thể trông không tuyến tính khi \(n\) nhỏ.

**Nhầm \(n\log n\) với \(n\).** Trên miền hữu hạn, độ dốc của \(n\log n\) tiến gần 1 và có thể khó phân biệt.

**Dùng log–log để nhận diện hàm mũ mà không kiểm tra semi-log.** Hàm mũ thường tuyến tính trên đồ thị \(\log T\) theo \(n\), không phải \(\log T\) theo \(\log n\).

**Đổi workload giữa các kích thước.** Độ dốc khi đó có thể phản ánh thay đổi dữ liệu thay vì thay đổi kích thước.

**Bỏ qua cache và I/O.** Điểm chuyển chế độ phần cứng có thể làm độ dốc thay đổi.

**Chỉ báo cáo \(R^2\).** Độ khớp cao không chứng minh mô hình là đúng hoặc duy nhất.

**Loại bỏ outlier tùy tiện.** Một điểm bất thường có thể phản ánh một vấn đề thực như page fault hoặc GC.

**Dùng giá trị số thay cho kích thước mã hóa.** Với số nguyên lớn, phải xét số bit của toán hạng.

## 15. Tự kiểm tra

**Câu 1.** Nếu \(T(n)=cn^p\), độ dốc trên đồ thị log–log bằng bao nhiêu?

**Gợi ý:** \(p\), vì \(\log T(n)=\log c+p\log n\).

**Câu 2.** Vì sao đồ thị log–log của \(n\log n\) có thể trông gần tuyến tính?

**Gợi ý:** Độ dốc cục bộ là \(1+1/\log n\), tiến gần 1 khi \(n\) tăng.

**Câu 3.** Muốn nhận diện hàm mũ \(T(n)=ca^n\), nên xem đồ thị nào?

**Gợi ý:** Đồ thị \(\log T(n)\) theo \(n\) (semi-log) gần tuyến tính.

**Câu 4.** Số mũ hiệu dụng từ hai điểm đo được tính thế nào?

**Gợi ý:** \(p_{\text{eff}}=\log(T_2/T_1)/\log(n_2/n_1)\).

**Câu 5.** Vì sao hằng số cộng \(T_0\) làm sai lệch độ dốc ở kích thước nhỏ?

**Gợi ý:** Khi \(T_0\) chi phối \(cn\), thời gian không còn tỷ lệ trực tiếp với \(n\).

**Câu 6.** Đường thẳng trên đồ thị log–log có chứng minh \(T(n)=\Theta(n^p)\) không?

**Gợi ý:** Không. Nó chỉ là bằng chứng thực nghiệm trên tập kích thước hữu hạn.

**Câu 7.** Vì sao cần đo nhiều loại workload?

**Gợi ý:** Thuật toán có thể có thời gian khác nhau theo thứ tự, phân phối và cấu trúc dữ liệu đầu vào.

**Câu 8.** Nếu độ dốc thay đổi khi kích thước vượt cache, nên diễn giải thế nào?

**Gợi ý:** Có thể hệ thống đã chuyển sang chế độ bị chi phối bởi tầng bộ nhớ khác; không nên gán một số mũ duy nhất cho toàn miền đo.

