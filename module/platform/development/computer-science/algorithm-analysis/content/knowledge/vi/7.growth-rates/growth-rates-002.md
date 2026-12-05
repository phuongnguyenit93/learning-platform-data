# Đa thức, siêu đa thức, hàm mũ và giai thừa

Khi kích thước đầu vào tăng, thời gian chạy và bộ nhớ của các thuật toán có thể tăng theo những tốc độ rất khác nhau. Một thuật toán cần \(n^2\) thao tác thường có khả năng xử lý đầu vào lớn tốt hơn một thuật toán cần \(2^n\) thao tác. Một thuật toán duyệt mọi hoán vị có thể còn tăng nhanh hơn cả hàm mũ với cơ số cố định. Vì vậy, nhận biết **tốc độ tăng trưởng** giúp ta dự đoán khả năng mở rộng và chọn cách giải phù hợp với quy mô dữ liệu.

Bài học thuộc chương **Tốc độ tăng trưởng** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong phạm vi bài này, ta tập trung phân biệt hàm đa thức, siêu đa thức, hàm mũ và giai thừa, rồi liên hệ các lớp tăng trưởng đó với thuật toán thực tế.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Nhận diện hàm đa thức và giải thích ý nghĩa của bậc đa thức cố định.
- Phân biệt tăng trưởng siêu đa thức với tăng trưởng hàm mũ.
- Giải thích tốc độ tăng của \(c^n\) khi \(c>1\) và của \(n!\).
- Dùng logarit để so sánh tốc độ tăng của hai hàm.
- Áp dụng công thức Stirling để ước lượng giai thừa.
- Nhận biết các lớp tăng trưởng trong vòng lặp, duyệt tập con và duyệt hoán vị.
- Hiểu vì sao tốc độ tăng là công cụ quan trọng nhưng chưa đủ để dự đoán thời gian chạy thực tế.

## 1. Tốc độ tăng trưởng và kích thước đầu vào

Gọi \(n\) là kích thước đầu vào và \(T(n)\) là số thao tác hoặc chi phí thời gian theo một mô hình tính toán đã chọn. Khi phân tích tiệm cận, ta quan tâm đến cách \(T(n)\) thay đổi khi \(n\) lớn dần.

Ví dụ:

- Một vòng lặp duyệt từng phần tử có thể cần \(T(n)=an+b\) thao tác.
- Hai vòng lặp lồng nhau có thể cần \(T(n)=an^2+bn+c\) thao tác.
- Một thuật toán thử mọi tập con có thể cần số bước tỷ lệ với \(2^n\).
- Một thuật toán thử mọi thứ tự sắp xếp có thể cần số bước tỷ lệ với \(n!\).

Các hằng số và thành phần bậc thấp thường không chi phối tốc độ tăng khi \(n\) đủ lớn. Vì vậy, ta dùng ký pháp tiệm cận như \(O\), \(\Omega\) và \(\Theta\) để mô tả cận trên, cận dưới và cận chặt.

Tốc độ tăng chỉ có ý nghĩa khi \(n\) được định nghĩa rõ. Với mảng, \(n\) thường là số phần tử; với đồ thị có thể cần cả số đỉnh \(V\) và số cạnh \(E\); với số nguyên lớn có thể cần số bit biểu diễn. Không nên so sánh hai hàm nếu biến kích thước trong chúng mang ý nghĩa khác nhau.

## 2. Hàm đa thức

Một hàm đa thức theo \(n\) có dạng:

\[
P(n)=a_kn^k+a_{k-1}n^{k-1}+\cdots+a_1n+a_0
\]

trong đó các hệ số \(a_i\) là hằng số và bậc \(k\) là một số nguyên không âm cố định. Nếu hệ số của \(n^k\) khác 0 và \(k\) là bậc lớn nhất, thì:

\[
P(n)\in\Theta(n^k)
\]

Ví dụ:

\[
7n^3+4n^2+20n+9\in\Theta(n^3)
\]

Khi \(n\) đủ lớn, thành phần \(n^3\) chi phối các thành phần bậc thấp hơn.

### Một số lớp đa thức thường gặp

| Tốc độ tăng | Ví dụ thuật toán hoặc thao tác |
| --- | --- |
| \(\Theta(1)\) | Truy cập một phần tử mảng theo chỉ số trong mô hình RAM |
| \(\Theta(\log n)\) | Tìm kiếm nhị phân |
| \(\Theta(n)\) | Duyệt một mảng |
| \(\Theta(n\log n)\) | Merge sort, heapsort |
| \(\Theta(n^2)\) | Xét mọi cặp phần tử |
| \(\Theta(n^3)\) | Một số thuật toán nhân ma trận cơ bản |

Các hàm \(n^k\) với \(k\) cố định đều là đa thức. Trong phân tích độ phức tạp, thuật toán có thời gian bị chặn bởi một đa thức theo kích thước đầu vào thường được gọi là thuật toán thời gian đa thức.

### Bậc đa thức phải là hằng số

Điều kiện “bậc cố định” rất quan trọng. Hàm \(n^{10}\) là đa thức vì số mũ 10 không phụ thuộc vào \(n\). Nhưng hàm:

\[
n^{\log n}
\]

không phải đa thức với bậc cố định, vì số mũ tăng theo \(n\). Hàm này tăng nhanh hơn mọi \(n^k\) với \(k\) cố định.

### Đa thức không đồng nghĩa luôn chạy nhanh

Thuật toán \(O(n^{100})\) vẫn có thời gian đa thức theo định nghĩa, nhưng thường không khả thi với đầu vào lớn. Ngược lại, thuật toán \(O(2^n)\) có thể chạy rất nhanh với \(n\) nhỏ. Phân loại đa thức là một tiêu chí lý thuyết quan trọng, không phải cam kết rằng mọi kích thước đầu vào đều xử lý được trong thời gian thực tế.

## 3. Hàm siêu đa thức

Một hàm tăng **siêu đa thức (superpolynomial)** nếu cuối cùng nó lớn hơn mọi đa thức có bậc cố định. Có thể diễn đạt bằng điều kiện: với mọi hằng số \(k>0\),

\[
\lim_{n\to\infty}\frac{f(n)}{n^k}=\infty
\]

Nói cách khác, không tồn tại một bậc đa thức cố định đủ để chặn trên tốc độ tăng của \(f(n)\) khi \(n\) tiến tới vô hạn.

Siêu đa thức là một khái niệm rộng. Nó bao gồm các hàm tăng theo hàm mũ và giai thừa, nhưng cũng bao gồm những hàm tăng nhanh hơn mọi đa thức mà vẫn chậm hơn \(c^n\) với mọi cơ số cố định \(c>1\).

### Ví dụ: \(n^{\log n}\)

Ta có:

\[
n^{\log_2 n}
=2^{(\log_2 n)^2}
\]

Hàm này tăng nhanh hơn \(n^k\) với mọi \(k\) cố định, vì số mũ \((\log_2 n)^2\) lớn hơn \(k\log_2 n\) khi \(n\) đủ lớn. Tuy nhiên:

\[
(\log_2 n)^2=o(n)
\]

nên \(n^{\log_2 n}=2^{o(n)}\), tức tăng chậm hơn \(c^n\) với mọi hằng số \(c>1\).

### Ví dụ: \(2^{\sqrt n}\)

Với mọi \(k\) cố định:

\[
\frac{2^{\sqrt n}}{n^k}\longrightarrow\infty
\]

do \(\sqrt n\) tăng nhanh hơn \(\log n\). Nhưng \(\sqrt n=o(n)\), nên \(2^{\sqrt n}\) vẫn là hàm dưới mũ theo nghĩa \(2^{o(n)}\).

Hai ví dụ này cho thấy không nên xem “siêu đa thức” và “hàm mũ” là hai nhóm loại trừ nhau. Hàm mũ là một trường hợp siêu đa thức; còn siêu đa thức có thể tăng chậm hơn hàm mũ thông thường.

### Hàm quasi-polynomial

Một dạng thường gặp là:

\[
n^{O((\log n)^c)}
\]

với \(c\) là hằng số dương. Khi số mũ là một hàm của \(\log n\), tốc độ có thể lớn hơn mọi đa thức nhưng nhỏ hơn hàm mũ \(2^{\Theta(n)}\) trong các trường hợp chuẩn. Những thuật toán có thời gian quasi-polynomial xuất hiện trong một số bài toán tổ hợp và lý thuyết độ phức tạp.

## 4. Hàm mũ

Hàm mũ theo kích thước đầu vào thường có dạng:

\[
T(n)=c^n
\]

với \(c>1\) là hằng số. Một dạng tổng quát là \(a^n\) nhân với đa thức, chẳng hạn \(n^2 3^n\); thành phần mũ vẫn chi phối tốc độ tăng.

### Cơ số ảnh hưởng mạnh đến tốc độ

Với \(1<a<b\), ta có:

\[
a^n=o(b^n)
\]

Vì:

\[
\frac{a^n}{b^n}=\left(\frac{a}{b}\right)^n\longrightarrow0
\]

Do đó, \(3^n\) tăng nhanh hơn \(2^n\), và \(2^n\) tăng nhanh hơn \(1.5^n\). Các hàm này đều thuộc nhóm hàm mũ, nhưng khác biệt về cơ số có thể tạo ra chênh lệch rất lớn ở kích thước vừa phải.

### Vì sao hàm mũ tăng nhanh hơn đa thức?

Xét \(n^k\) với \(k\) cố định và \(c>1\). Lấy logarit:

\[
\ln\left(\frac{n^k}{c^n}\right)
=k\ln n-n\ln c
\]

Khi \(n\) tăng, \(n\ln c\) tăng tuyến tính còn \(\ln n\) tăng chậm hơn tuyến tính. Vì vậy biểu thức tiến tới \(-\infty\), suy ra:

\[
\lim_{n\to\infty}\frac{n^k}{c^n}=0
\]

Do đó, bất kỳ hàm mũ \(c^n\) với \(c>1\) nào cũng cuối cùng tăng nhanh hơn mọi đa thức bậc cố định.

### Thuật toán thường có tăng trưởng hàm mũ

**Duyệt mọi tập con:** một tập có \(n\) phần tử có \(2^n\) tập con. Nếu thuật toán xử lý từng tập con với chi phí đa thức, tổng thời gian thường có dạng \(2^n\operatorname{poly}(n)\).

~~~text
FOR-EACH-SUBSET(A):
    for each subset S of A:
        process(S)
~~~

**Đệ quy phân nhánh:** nếu mỗi lời gọi tạo ra hai lời gọi con với kích thước giảm một đơn vị và chi phí ngoài đệ quy là hằng số, hệ thức:

\[
T(n)=2T(n-1)+O(1)
\]

có nghiệm \(T(n)=\Theta(2^n)\) với trường hợp cơ sở thích hợp.

Hàm mũ thường xuất hiện trong vét cạn, tìm kiếm không gian trạng thái và một số thuật toán chính xác cho bài toán tổ hợp. Nó không có nghĩa thuật toán vô dụng: với đầu vào nhỏ, có thể dùng được; với đầu vào lớn, cần giảm không gian tìm kiếm, khai thác cấu trúc, dùng quy hoạch động, nhánh cận, thuật toán xấp xỉ hoặc heuristic tùy yêu cầu.

## 5. Tốc độ giai thừa

Giai thừa của số nguyên không âm \(n\) được định nghĩa:

\[
n!=1\cdot2\cdot3\cdots n
\]

với \(0!=1\). Giai thừa đếm số hoán vị của \(n\) phần tử phân biệt. Vì thế, thuật toán duyệt mọi hoán vị thường có số trường hợp cần xem xét là \(n!\).

### Giai thừa tăng nhanh hơn hàm mũ cơ số cố định

Với mọi hằng số \(c>1\):

\[
\frac{n!}{c^n}\longrightarrow\infty
\]

Trực giác là trong tích \(1\cdot2\cdots n\), ngày càng nhiều thừa số lớn hơn \(c\). Có thể thấy điều này rõ hơn qua công thức Stirling ở phần tiếp theo. Vì vậy, \(n!\) tăng nhanh hơn \(c^n\) với mọi cơ số \(c\) cố định.

### Công thức Stirling

Khi \(n\) lớn, giai thừa có xấp xỉ:

\[
n!\sim\sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Trong đó ký hiệu \(\sim\) nghĩa là tỷ số giữa hai vế tiến tới 1 khi \(n\) tiến tới vô hạn.

Lấy logarit:

\[
\ln(n!)=n\ln n-n+O(\ln n)
\]

Do đó:

\[
\log_2(n!)=\Theta(n\log n)
\]

và có thể viết:

\[
n!=2^{\Theta(n\log n)}
\]

Đây là tốc độ lớn hơn \(c^n=2^{\Theta(n)}\) với mọi \(c>1\) cố định. Vì vậy, giai thừa đôi khi được gọi là tăng trưởng siêu mũ so với hàm mũ có cơ số cố định.

### Ví dụ: duyệt hoán vị

~~~text
FOR-EACH-PERMUTATION(A):
    for each permutation P of A:
        process(P)
~~~

Có \(n!\) hoán vị của \(n\) phần tử phân biệt. Nếu xử lý mỗi hoán vị tốn \(O(n)\), tổng thời gian là \(O(n\cdot n!)\). Thành phần đa thức \(n\) không làm thay đổi nhóm tăng trưởng giai thừa:

\[
n\cdot n!=2^{\Theta(n\log n)}
\]

Thuật toán dạng này thường chỉ phù hợp với kích thước rất nhỏ hoặc khi có thể cắt tỉa phần lớn nhánh tìm kiếm.

## 6. So sánh các nhóm tăng trưởng

Với các hằng số \(k>0\) và \(c>1\), một thứ tự tăng trưởng thường gặp là:

\[
\log n
\prec n^k
\prec n^{\log n}
\prec c^n
\prec n!
\prec n^n
\]

Ký hiệu \(\prec\) ở đây có nghĩa hàm bên trái là \(o\) của hàm bên phải trong điều kiện đã nêu. Thứ tự này là minh họa cho các đại diện điển hình; các hàm cụ thể vẫn cần so sánh theo định nghĩa và giả định.

| Nhóm | Hàm đại diện | Đặc điểm |
| --- | --- | --- |
| Đa thức | \(n^k\), \(k\) cố định | Bậc tăng là hằng số |
| Siêu đa thức dưới mũ | \(n^{\log n}\), \(2^{\sqrt n}\) | Nhanh hơn mọi đa thức, chậm hơn \(c^n\) cố định |
| Hàm mũ | \(c^n\), \(c>1\) | Số mũ tỷ lệ tuyến tính với \(n\) |
| Giai thừa | \(n!\) | Đếm hoán vị; nhanh hơn mọi \(c^n\) cố định |
| Lũy thừa biến thiên | \(n^n\) | Tăng nhanh hơn \(n!\) |

Một số phân biệt quan trọng:

- Mọi hàm \(c^n\) với \(c>1\) đều là siêu đa thức.
- Không phải mọi hàm siêu đa thức đều là hàm mũ dạng \(c^n\).
- Giai thừa tăng nhanh hơn mọi hàm mũ có cơ số cố định.
- “Đa thức” trong phân loại thời gian thường yêu cầu bậc không phụ thuộc vào kích thước đầu vào.

## 7. Dùng logarit để so sánh tốc độ tăng

Logarit biến tích thành tổng và lũy thừa thành phép nhân, nên rất hữu ích khi so sánh các hàm lớn.

Nếu \(f(n)>0\) và \(g(n)>0\), có thể so sánh:

\[
\ln f(n)\quad\text{và}\quad\ln g(n)
\]

Vì logarit là hàm tăng, thứ tự giữa hai giá trị được giữ nguyên. Đặc biệt, để xem \(f(n)\) có nhỏ hơn \(g(n)\) về tiệm cận hay không, xét:

\[
\ln\frac{f(n)}{g(n)}
=\ln f(n)-\ln g(n)
\]

Nếu biểu thức tiến tới \(-\infty\), thì \(f(n)=o(g(n))\). Nếu tiến tới \(+\infty\), thì \(g(n)=o(f(n))\).

### Ví dụ: đa thức so với hàm mũ

Với \(f(n)=n^4\) và \(g(n)=2^n\):

\[
\ln\frac{n^4}{2^n}
=4\ln n-n\ln2
\longrightarrow-\infty
\]

Suy ra:

\[
n^4=o(2^n)
\]

### Ví dụ: hàm mũ so với giai thừa

Dùng Stirling:

\[
\ln\frac{c^n}{n!}
=n\ln c-\left(n\ln n-n+O(\ln n)\right)
\]

Thành phần \(-n\ln n\) chi phối, nên biểu thức tiến tới \(-\infty\). Do đó:

\[
c^n=o(n!)
\]

với mọi \(c>1\) cố định.

## 8. Ảnh hưởng đến khả năng mở rộng

Tốc độ tăng trưởng giúp ước lượng điều gì xảy ra khi đầu vào tăng. Nếu tăng kích thước từ \(n\) lên \(2n\), các nhóm tiêu biểu thay đổi xấp xỉ như sau:

| Hàm chi phí | Tỷ lệ giữa chi phí tại \(2n\) và \(n\) |
| --- | --- |
| \(n\) | \(2\) |
| \(n^2\) | \(4\) |
| \(n^3\) | \(8\) |
| \(2^n\) | \(2^n\) |
| \(n!\) | \((n+1)(n+2)\cdots(2n)\) |

Với \(2^n\), tăng gấp đôi kích thước đầu vào khiến số trường hợp tăng từ \(2^n\) lên \(2^{2n}=4^n\), tức tỷ lệ \(2^n\). Với giai thừa:

\[
\frac{(2n)!}{n!}=(n+1)(n+2)\cdots(2n)
\]

tỷ lệ này cũng tăng rất nhanh theo \(n\).

Đó là lý do thuật toán đa thức thường có khả năng mở rộng tốt hơn thuật toán hàm mũ hoặc giai thừa. Tuy nhiên, mức độ khả thi còn phụ thuộc bậc đa thức, hằng số, bộ nhớ, cấu trúc dữ liệu, phần cứng và giới hạn thời gian của ứng dụng.

### Ví dụ quy mô

Số tập con của tập \(n\) phần tử:

- \(n=10\): \(2^{10}=1.024\) tập con.
- \(n=20\): \(2^{20}\) xấp xỉ một triệu tập con.
- \(n=30\): \(2^{30}\) vượt một tỷ tập con.

Số hoán vị:

- \(5!=120\).
- \(10!=3.628.800\).
- \(15!\) đã vượt một nghìn tỷ.

Các con số cho thấy vì sao vét cạn tập con và duyệt hoán vị nhanh chóng trở nên đắt đỏ. Những phép tính này chỉ đếm số trường hợp; nếu mỗi trường hợp còn cần nhiều thao tác hoặc bộ nhớ, chi phí tổng sẽ cao hơn.

## 9. Liên hệ với các kiểu thuật toán

### Thuật toán đa thức

Các thuật toán sắp xếp so sánh hiệu quả như merge sort có thời gian \(O(n\log n)\). Một số thuật toán đồ thị có thời gian \(O(V+E)\) hoặc \(O((V+E)\log V)\). Những thuật toán này thường có thể xử lý đầu vào lớn hơn đáng kể so với vét cạn, tùy giới hạn tài nguyên.

### Thuật toán hàm mũ

Quy hoạch động cho bài toán tập con, tìm kiếm trên không gian trạng thái hoặc vét cạn có thể có thời gian \(O(2^n\operatorname{poly}(n))\). Dù tăng trưởng hàm mũ, chúng vẫn hữu ích khi \(n\) nhỏ, khi cần lời giải chính xác hoặc khi có thể giảm mạnh số trạng thái.

### Thuật toán giai thừa

Các thuật toán duyệt mọi hoán vị thường có thời gian ít nhất tỷ lệ với \(n!\) nếu thực sự phải tạo và xử lý mọi thứ tự. Chúng thường phù hợp với bài toán có kích thước nhỏ, kiểm thử, hoặc làm chuẩn đối chiếu cho thuật toán xấp xỉ và heuristic.

### Cấu trúc đặc biệt có thể thay đổi cách giải

Một bài toán có cách phát biểu tổ hợp không nhất thiết phải được giải bằng cách liệt kê mọi khả năng. Có thể tồn tại thuật toán tham lam, quy hoạch động, nhánh cận, thuật toán xấp xỉ hoặc cấu trúc dữ liệu khai thác tính chất đặc biệt để giảm thời gian. Tốc độ của một cách vét cạn không chứng minh rằng mọi cách giải đều chậm; muốn kết luận về độ khó của bài toán cần cận dưới hoặc lập luận độ phức tạp phù hợp.

## 10. Những lỗi thường gặp

- **Gọi mọi hàm tăng nhanh là hàm mũ:** \(n^{\log n}\) là siêu đa thức nhưng tăng chậm hơn \(c^n\) với mọi \(c>1\) cố định.
- **Cho rằng mọi hàm siêu đa thức đều có dạng \(c^n\):** siêu đa thức là một nhóm rộng hơn.
- **Xem \(n^{\log n}\) là đa thức:** số mũ không cố định nên đây không phải đa thức theo định nghĩa thông dụng.
- **Nhầm \(n!\) với \(c^n\):** giai thừa tăng nhanh hơn mọi cơ số mũ cố định.
- **Bỏ qua cơ số:** \(3^n\) và \(2^n\) cùng là hàm mũ nhưng chênh lệch lớn khi \(n\) tăng.
- **Cho rằng đa thức luôn thực tế:** bậc rất cao hoặc hằng số lớn vẫn có thể khiến thuật toán không dùng được.
- **Kết luận độ khó của bài toán từ một thuật toán:** một thuật toán \(2^n\) chỉ cho cận trên của cách giải đó; cần cận dưới để nói về mọi thuật toán.
- **So sánh với kích thước đầu vào không rõ:** số phần tử, số bit và số đỉnh là các đại lượng khác nhau.
- **Bỏ chi phí xử lý mỗi trường hợp:** duyệt \(2^n\) trạng thái với \(O(n)\) thao tác mỗi trạng thái có tổng chi phí \(O(n2^n)\), không phải chỉ \(O(2^n)\) nếu xét chi phí đầy đủ.

## 11. Quy trình phân loại một hàm chi phí

Khi có biểu thức \(T(n)\), hãy thực hiện:

1. Xác định \(n\) biểu diễn kích thước nào và các giả định về đầu vào.
2. Rút gọn biểu thức, bỏ các hằng số và thành phần bậc thấp khi tìm tốc độ tăng tiệm cận.
3. Kiểm tra xem biểu thức có bị chặn bởi \(n^k\) với một \(k\) cố định hay không.
4. Nếu không phải đa thức, kiểm tra dạng siêu đa thức dưới mũ, chẳng hạn \(n^{\log n}\) hoặc \(2^{\sqrt n}\).
5. Nếu có dạng \(c^n\) với \(c>1\) cố định, nhận diện tăng trưởng hàm mũ.
6. Nếu có \(n!\), dùng công thức Stirling để so sánh với hàm mũ và các hàm khác.
7. Dùng logarit hoặc tỷ số \(f(n)/g(n)\) để chứng minh quan hệ tăng trưởng.
8. Nêu rõ kết luận áp dụng cho thuật toán cụ thể, trường hợp nào và tài nguyên nào.
9. Kết hợp phân tích lý thuyết với benchmark nếu cần quyết định khả năng triển khai.

## Kết luận

Hàm đa thức có bậc cố định; hàm siêu đa thức tăng nhanh hơn mọi đa thức cố định; hàm mũ \(c^n\) với \(c>1\) là một trường hợp siêu đa thức; còn \(n!\) tăng nhanh hơn mọi hàm mũ có cơ số cố định. Công thức Stirling cho thấy \(\log(n!)=\Theta(n\log n)\), vì vậy \(n!=2^{\Theta(n\log n)}\).

Phân loại tốc độ tăng giúp dự đoán khả năng mở rộng khi kích thước đầu vào tăng. Tuy nhiên, nó không thay thế việc xác định đúng kích thước, mô hình chi phí, tính đúng đắn và các giới hạn thực tế. Một đánh giá đầy đủ cần phân biệt cận của thuật toán với độ khó của bài toán, đồng thời cân nhắc hằng số, bộ nhớ, I/O và kết quả đo trên môi trường mục tiêu.
