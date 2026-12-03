# Bỏ hằng số và số hạng bậc thấp trong đúng điều kiện

Khi phân tích thời gian hoặc bộ nhớ của thuật toán, ta thường thu được một biểu thức có nhiều thành phần, chẳng hạn \(T(n)=7n^2+12n+40\). Ký pháp tiệm cận cho phép mô tả tốc độ tăng của biểu thức khi kích thước đầu vào \(n\) đủ lớn. Vì vậy, ta thường bỏ hệ số hằng số và các số hạng có tốc độ tăng thấp hơn để viết kết quả gọn hơn, ví dụ \(T(n)\in\Theta(n^2)\).

Tuy nhiên, thao tác rút gọn này chỉ đúng khi các điều kiện toán học được thỏa mãn. Hệ số được xem là hằng số phải thực sự không phụ thuộc vào kích thước đầu vào; số hạng chi phối phải còn hệ số khác 0 sau khi gộp các số hạng cùng bậc; các hàm phải được xét trên miền xác định và từ một ngưỡng đủ lớn. Nếu có triệt tiêu, tham số đầu vào thứ hai hoặc hệ số thay đổi theo \(n\), kết luận đơn giản có thể sai.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta dùng phân tích tiệm cận để đánh giá thời gian, bộ nhớ, chi phí I/O và khả năng mở rộng của thuật toán. Bài này tập trung vào cách bỏ hằng số và số hạng bậc thấp một cách có căn cứ, đồng thời phân biệt lớp \(\Theta\) với tương đương tiệm cận và với thời gian thực tế trên máy.

Sau bài học, người học có thể:

- Giải thích vì sao nhân một hàm với hằng số dương không làm thay đổi lớp tiệm cận.
- Xác định số hạng chi phối trong tổng hữu hạn các số hạng có tốc độ tăng khác nhau.
- Nhận ra trường hợp triệt tiêu khiến việc chọn số hạng bậc cao nhất ban đầu trở nên sai.
- Phân biệt hệ số cố định với hệ số phụ thuộc kích thước đầu vào.
- Xử lý đúng các biểu thức có nhiều biến hoặc tham số.
- Phân biệt \(O\), \(\Omega\), \(\Theta\) và tương đương tiệm cận.
- Biết khi nào kết quả tiệm cận hữu ích và khi nào cần giữ các hằng số để dự đoán hiệu năng thực tế.

## 1. Vì sao có thể bỏ hệ số hằng số?

Giả sử \(g(n)\) là hàm dương từ một kích thước đủ lớn trở đi và \(c\) là một hằng số dương không phụ thuộc \(n\). Theo định nghĩa Big-O, nếu:

\[
f(n)\le Cg(n)\qquad(n\ge n_0)
\]

với một hằng số \(C>0\), thì:

\[
cf(n)\le cC g(n).
\]

Vì \(cC\) vẫn là một hằng số dương, nhân hàm với \(c\) không làm thay đổi lớp Big-O. Lập luận tương tự áp dụng cho Big-Omega và Big-Theta. Do đó, với \(c>0\):

\[
O(cg(n))=O(g(n)),\qquad
\Omega(cg(n))=\Omega(g(n)),
\]

và:

\[
\Theta(cg(n))=\Theta(g(n)).
\]

Đẳng thức ở đây nói về **lớp hàm** được ký hiệu, không nói hai biểu thức số học bằng nhau. Chẳng hạn, \(5n\) không bằng \(n\), nhưng cả hai đều thuộc lớp \(\Theta(n)\).

### Ví dụ

Giả sử một thuật toán thực hiện:

\[
T(n)=8n+15.
\]

Với \(n\ge1\), ta có:

\[
8n\le T(n)\le23n.
\]

Vì vậy:

\[
T(n)\in\Theta(n).
\]

Hệ số 8 và phần cộng 15 ảnh hưởng đến số phép toán cụ thể, nhưng không thay đổi bậc tăng tuyến tính khi \(n\) tiến tới vô hạn.

Điều kiện \(c>0\) rất quan trọng. Nếu \(c=0\), hàm \(cg(n)\) trở thành hàm không; nếu \(c<0\), chiều bất đẳng thức và tính không âm có thể thay đổi. Khi phân tích chi phí, ta thường xét các hàm không âm kể từ một ngưỡng đủ lớn và các hệ số dương ở số hạng chi phối.

## 2. Vì sao có thể bỏ số hạng bậc thấp?

Xét tổng:

\[
f(n)=n^2+5n+8.
\]

Chia cả biểu thức cho \(n^2\):

\[
\frac{f(n)}{n^2}
=1+\frac{5}{n}+\frac{8}{n^2}.
\]

Khi \(n\to\infty\), hai phân số cuối tiến về 0, nên:

\[
\lim_{n\to\infty}\frac{f(n)}{n^2}=1.
\]

Điều đó cho biết \(f(n)\) và \(n^2\) có cùng tốc độ tăng; cụ thể, chúng còn tương đương tiệm cận. Vì thế:

\[
f(n)\in\Theta(n^2).
\]

Các số hạng \(5n\) và \(8\) được gọi là bậc thấp hơn so với \(n^2\), vì tỷ số của từng số hạng với \(n^2\) tiến về 0.

Một cách phát biểu tổng quát hơn: nếu \(g(n)>0\) từ một ngưỡng đủ lớn và \(h(n)=o(g(n))\), thì:

\[
\lim_{n\to\infty}\frac{h(n)}{g(n)}=0.
\]

Nếu \(f(n)=a g(n)+h(n)\), với hằng số \(a>0\), ta có:

\[
\lim_{n\to\infty}\frac{f(n)}{g(n)}=a.
\]

Do đó \(f(n)\in\Theta(g(n))\). Nếu \(a=1\), hai hàm còn tương đương tiệm cận. Điều kiện \(h=o(g)\) mô tả chính xác ý nghĩa “số hạng còn lại nhỏ hơn bậc chi phối”.

## 3. Quy tắc rút gọn đa thức

Với đa thức:

\[
p(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\]

giả sử \(d\ge0\), các hệ số đều cố định và \(a_d\ne0\). Khi \(n\) đủ lớn, số hạng bậc \(d\) chi phối các số hạng còn lại. Ta có:

\[
\lim_{n\to\infty}\frac{p(n)}{n^d}=a_d.
\]

Vì vậy:

\[
|p(n)|\in\Theta(n^d).
\]

Nếu \(p(n)\) biểu diễn chi phí không âm và \(a_d>0\), có thể viết trực tiếp:

\[
p(n)\in\Theta(n^d).
\]

### Ví dụ 1: số hạng bậc cao nhất có hệ số dương

\[
p(n)=6n^4+3n^2+9n+12.
\]

Chia cho \(n^4\):

\[
\frac{p(n)}{n^4}
=6+\frac{3}{n^2}+\frac{9}{n^3}+\frac{12}{n^4}
\longrightarrow6.
\]

Do đó \(p(n)\in\Theta(n^4)\). Khi mô tả tốc độ tăng, ta bỏ các số hạng bậc 2, bậc 1 và hằng số.

### Ví dụ 2: không có số hạng bậc cao hơn sau khi rút gọn

\[
q(n)=4n^3+2n^2-7n.
\]

Hệ số của \(n^3\) là 4, khác 0; các hệ số đều cố định. Vì thế \(q(n)\in\Theta(n^3)\) khi \(n\) đủ lớn. Một số giá trị nhỏ của \(n\) có thể làm biểu thức âm, nhưng nếu \(q\) được dùng làm mô hình chi phí thì cần kiểm tra miền hợp lệ hoặc cách định nghĩa chi phí. Kết luận về tốc độ tăng theo trị tuyệt đối không tự động biến một biểu thức âm ở miền đầu thành chi phí hợp lệ.

## 4. Phải gộp các số hạng cùng bậc trước khi bỏ số hạng thấp

Một lỗi quan trọng là chọn số hạng có số mũ lớn nhất trước khi cộng các hệ số cùng bậc. Những số hạng đó có thể triệt tiêu nhau.

Xét:

\[
f(n)=3n^2-3n^2+4n.
\]

Hai số hạng bậc hai triệt tiêu hoàn toàn:

\[
f(n)=4n.
\]

Vì vậy \(f(n)\in\Theta(n)\), không phải \(\Theta(n^2)\).

Tương tự:

\[
g(n)=5n^3-2n^3+7n
=3n^3+7n,
\]

nên \(g(n)\in\Theta(n^3)\). Trong trường hợp này, hệ số bậc ba sau khi gộp vẫn khác 0.

Quy trình an toàn là:

1. Thu gọn đại số và gộp tất cả số hạng có cùng dạng tăng trưởng.
2. Kiểm tra hệ số của số hạng có bậc cao nhất còn lại có khác 0 hay không.
3. So sánh các số hạng còn lại theo tốc độ tăng.
4. Chỉ sau đó mới bỏ các số hạng bậc thấp.

Không thể suy ra độ phức tạp từ cách viết chưa thu gọn nếu có khả năng triệt tiêu.

## 5. So sánh các lớp tăng trưởng

Khi \(n\) tiến tới vô hạn, một số lớp hàm thường gặp có thứ tự tăng trưởng như sau:

\[
1\prec\log n\prec n\prec n\log n
\prec n^2\prec n^3\prec 2^n\prec n!.
\]

Ký hiệu \(\prec\) ở đây chỉ rằng hàm bên phải tăng nhanh hơn hàm bên trái theo nghĩa tỷ số của hàm bên trái với hàm bên phải tiến về 0.

Các ví dụ thường gặp:

| Biểu thức | Lớp tiệm cận | Giải thích |
|---|---|---|
| \(7\log_2 n+20\) | \(\Theta(\log n)\) | Bỏ hệ số và hằng số cộng |
| \(4n+9\) | \(\Theta(n)\) | Số hạng tuyến tính chi phối |
| \(3n\log n+12n\) | \(\Theta(n\log n)\) | \(n\log n\) tăng nhanh hơn \(n\) |
| \(8n^2+5n\log n+2\) | \(\Theta(n^2)\) | \(n^2\) tăng nhanh hơn \(n\log n\) |
| \(2^n+100n^{10}\) | \(\Theta(2^n)\) | Hàm mũ chi phối đa thức cố định |

Với cơ số logarit cố định \(b>1\):

\[
\log_b n=\frac{\ln n}{\ln b}.
\]

Hệ số \(1/\ln b\) là hằng số, nên các logarit với cơ số cố định lớn hơn 1 cùng thuộc lớp \(\Theta(\log n)\). Tuy nhiên, nếu cơ số phụ thuộc vào \(n\), không thể dùng quy tắc này như thể đó là một hằng số. Ví dụ:

\[
\log_n n=1,
\]

trong khi \(\log_2 n\) tăng không giới hạn. Hai biểu thức không cùng lớp tiệm cận.

## 6. Hệ số phụ thuộc vào n không phải hằng số

Khi viết độ phức tạp, một đại lượng chỉ được xem là hằng số nếu nó không thay đổi theo biến kích thước đang phân tích. Một hệ số có vẻ đứng trước \(n\) trong biểu thức vẫn có thể phụ thuộc vào \(n\).

Ví dụ:

\[
f(n)=n\cdot(3n+2)=3n^2+2n.
\]

Hệ số \(3n+2\) không phải hằng số theo \(n\); nó tăng tuyến tính. Do đó không thể bỏ nó như một hệ số cố định. Sau khi khai triển, ta thấy \(f(n)\in\Theta(n^2)\).

Một ví dụ khác:

\[
g(n)=n\cdot\log n.
\]

Không được xem \(\log n\) là hằng số khi \(n\) tăng. Vì vậy \(g(n)\) thuộc lớp \(\Theta(n\log n)\), không phải \(\Theta(n)\).

Các tham số khác có thể được giữ cố định trong một phân tích cụ thể. Chẳng hạn, với \(T(n,k)=kn\), nếu \(k\) là một cấu hình cố định độc lập với \(n\), thì \(T(n,k)\in\Theta(n)\) theo \(n\). Nếu \(k\) cũng tăng theo \(n\), kết quả có thể khác. Khi phát biểu độ phức tạp tham số, cần nói rõ tham số nào cố định và tham số nào thay đổi.

## 7. Biểu thức có nhiều biến cần điều kiện quan hệ

Với một đầu vào có nhiều thành phần, không phải lúc nào cũng có một biến duy nhất chi phối mọi thành phần. Xét:

\[
T(n,m)=n^2+m.
\]

Nếu biết \(m\le n^2\), ta có:

\[
T(n,m)\in\Theta(n^2).
\]

Nếu \(m=n^3\), thì:

\[
T(n,m)\in\Theta(n^3).
\]

Nếu không có quan hệ nào giữa \(n\) và \(m\), cách viết phù hợp là giữ cả hai biến, chẳng hạn \(O(n^2+m)\). Không thể tự ý bỏ \(m\) chỉ vì \(n^2\) có số mũ lớn hơn.

Tương tự, với đồ thị, thời gian có thể được viết theo số đỉnh \(V\) và số cạnh \(E\). Nếu không biết đồ thị thưa hay dày, không nên thay \(E\) bằng một biểu thức chỉ theo \(V\) mà không nêu giả định. Một thuật toán duyệt đồ thị thường có chi phí \(O(V+E)\); việc rút gọn thành \(O(V^2)\) chỉ hợp lệ dưới quan hệ thích hợp, chẳng hạn \(E=O(V^2)\), và có thể làm mất thông tin quan trọng về đồ thị thưa.

## 8. Phân biệt Big-O, Big-Omega, Big-Theta và tương đương tiệm cận

Việc bỏ hằng số và số hạng bậc thấp phải gắn với loại kết luận đang đưa ra.

- **Big-O** mô tả cận trên tiệm cận: \(f(n)\) không tăng nhanh hơn một bội hằng số của \(g(n)\) kể từ một ngưỡng nào đó.
- **Big-Omega** mô tả cận dưới tiệm cận: \(f(n)\) ít nhất tăng bằng một bội hằng số của \(g(n)\) từ một ngưỡng nào đó.
- **Big-Theta** mô tả cận chặt: tồn tại cả cận trên và cận dưới cùng bậc.
- **Tương đương tiệm cận** \(f(n)\sim g(n)\) nghĩa là tỷ số \(f(n)/g(n)\) tiến tới 1.

Ví dụ:

\[
f(n)=5n^2+3n+8.
\]

Ta có:

\[
f(n)\in\Theta(n^2),
\]

nhưng:

\[
f(n)\not\sim n^2,
\]

vì:

\[
\lim_{n\to\infty}\frac{f(n)}{n^2}=5\ne1.
\]

Ngược lại, nếu:

\[
h(n)=n^2+3n+8,
\]

thì:

\[
\lim_{n\to\infty}\frac{h(n)}{n^2}=1,
\]

nên \(h(n)\sim n^2\). Hai biểu thức \(f\) và \(h\) đều thuộc \(\Theta(n^2)\), nhưng chỉ \(h\) tương đương tiệm cận với \(n^2\).

Điều này nhắc ta rằng “bỏ hệ số” là hợp lệ khi chỉ phân loại bằng \(O\), \(\Omega\), \(\Theta\). Nếu cần xấp xỉ tỷ số hoặc hằng số đầu trong một công thức tiệm cận, hệ số không thể bị bỏ qua.

## 9. Tiệm cận không thay thế thời gian chạy thực tế

Bỏ hệ số và số hạng bậc thấp giúp so sánh thuật toán khi đầu vào đủ lớn, nhưng không dự đoán chính xác thời gian trên một máy cụ thể.

Xét hai hàm:

\[
T_1(n)=1000n,\qquad T_2(n)=n^2.
\]

Về tiệm cận, \(T_1(n)\in\Theta(n)\) và \(T_2(n)\in\Theta(n^2)\). Nhưng tại \(n=100\), ta có \(T_1(100)=100.000\), còn \(T_2(100)=10.000\). Thuật toán tuyến tính trong ví dụ này có chi phí lớn hơn vì hệ số 1000. Khi \(n\) vượt 1000, thứ tự sẽ đảo lại theo hai mô hình đơn giản này.

Các yếu tố thực tế còn bao gồm chi phí khởi tạo, cấp phát bộ nhớ, cache, truy cập đĩa, bộ lập lịch, runtime, cách biên dịch và dữ liệu đầu vào. Vì vậy, khi chọn thuật toán cho kích thước dữ liệu dự kiến, cần kết hợp phân tích tiệm cận với đo thực nghiệm.

Một báo cáo rõ ràng có thể nêu cả hai lớp thông tin: bậc tiệm cận để mô tả khả năng mở rộng, và các phép đo trên kích thước đầu vào thực tế để đánh giá thời gian đáp ứng.

## 10. Điều kiện và giới hạn của phép rút gọn

Trước khi bỏ một hệ số hoặc số hạng, hãy kiểm tra các điều kiện sau:

1. **Miền đầu vào**: \(n\) có tiến tới vô hạn trong miền xác định không? Hàm có được xác định và không âm từ một ngưỡng trở đi không?
2. **Hệ số cố định**: hệ số có độc lập với \(n\) và các tham số đang tăng không?
3. **Hệ số chi phối khác 0**: sau khi thu gọn, số hạng có tốc độ tăng cao nhất còn hệ số khác 0 không?
4. **Không có triệt tiêu bị bỏ qua**: đã gộp các số hạng cùng bậc trước khi chọn số hạng chi phối chưa?
5. **Quan hệ giữa các biến**: nếu có \(n,m,V,E\), đã nêu quan hệ hoặc giữ nguyên các biến cần thiết chưa?
6. **Loại kết luận**: đang cần cận trên, cận dưới, cận chặt hay tương đương tiệm cận?
7. **Mục tiêu thực tế**: có cần giữ hằng số để ước lượng thời gian ở kích thước hữu hạn không?

Nếu bất kỳ điều kiện nào chưa rõ, hãy giữ biểu thức chi tiết hoặc phát biểu kết luận kèm giả định. Không nên rút gọn chỉ dựa vào hình thức của biểu thức.

## 11. Ví dụ tổng hợp

Giả sử một thuật toán có số phép toán:

\[
T(n)=12n^3+4n^2\log n+7n^2+30n+100.
\]

Với \(n\) đủ lớn, \(n^3\) tăng nhanh hơn \(n^2\log n\), \(n^2\), \(n\) và hằng số. Hệ số 12 cố định và khác 0. Do đó:

\[
T(n)\in\Theta(n^3).
\]

Bây giờ xét:

\[
S(n)=12n^3-12n^3+4n^2+30n.
\]

Sau khi gộp và triệt tiêu các số hạng bậc ba:

\[
S(n)=4n^2+30n,
\]

nên \(S(n)\in\Theta(n^2)\). Nếu chỉ nhìn vào số mũ lớn nhất trong biểu thức ban đầu, ta sẽ kết luận sai.

Cuối cùng, xét:

\[
R(n,m)=12n^3+4m.
\]

Nếu \(m\le n^3\), thì \(R(n,m)\in\Theta(n^3)\). Nếu \(m\) độc lập và có thể lớn hơn \(n^3\), hãy giữ dạng \(O(n^3+m)\) hoặc dùng \(\Theta(n^3+m)\) khi có cận hai phía phù hợp. Không có căn cứ để loại \(m\) nếu chưa biết quan hệ giữa hai biến.

## 12. Quy trình rút gọn biểu thức độ phức tạp

Khi đã đếm được số phép toán hoặc lập được hàm chi phí, hãy làm theo thứ tự:

1. Viết biểu thức đầy đủ, giữ lại mọi số hạng và tham số.
2. Khai triển hoặc thu gọn đại số khi cần.
3. Gộp các số hạng cùng bậc, xử lý triệt tiêu.
4. Xác định những hệ số nào là hằng số và những tham số nào thay đổi theo đầu vào.
5. So sánh tốc độ tăng của các số hạng còn lại trên miền đầu vào đã nêu.
6. Chọn số hạng chi phối nếu nó có hệ số khác 0 và các điều kiện được thỏa mãn.
7. Áp dụng đúng ký pháp \(O\), \(\Omega\), \(\Theta\) hoặc tương đương tiệm cận.
8. Giữ lại hệ số và các số hạng hữu ích nếu cần dự đoán hiệu năng ở kích thước hữu hạn.

## 13. Tự kiểm tra cách hiểu

**Tình huống 1.** Với \(f(n)=9n^2+20n+100\), có thể kết luận \(f(n)\in\Theta(n^2)\) không? Có. Hệ số 9 cố định và khác 0; các số hạng còn lại có bậc thấp hơn.

**Tình huống 2.** Với \(g(n)=7n^3-7n^3+2n\), số hạng nào chi phối? Sau khi gộp và triệt tiêu, \(g(n)=2n\), nên \(g(n)\in\Theta(n)\).

**Tình huống 3.** Với \(h(n)=n\log n+100n\), có thể bỏ \(100n\) khi xét bậc tiệm cận không? Có, vì \(\log n\) tăng không giới hạn nên \(n\log n\) tăng nhanh hơn \(n\). Hệ số 100 là cố định.

**Tình huống 4.** Với \(p(n)=n\cdot n\), có thể xem thừa số thứ hai là hằng số vì nó đứng cạnh dấu nhân không? Không. Cả hai thừa số đều phụ thuộc \(n\), nên \(p(n)=n^2\).

**Tình huống 5.** Với \(T(n,m)=n^2+m\), có thể bỏ \(m\) không? Chỉ khi có giả định như \(m=O(n^2)\). Nếu không có quan hệ giữa \(m\) và \(n\), phải giữ cả hai biến.

**Tình huống 6.** \(5n^2+o(n^2)\) có thuộc \(\Theta(n^2)\) không? Có, vì tỷ số với \(n^2\) tiến tới 5. Tuy nhiên, biểu thức đó không tương đương tiệm cận với \(n^2\), vì tỷ số không tiến tới 1.

## Kết luận

Có thể bỏ hệ số hằng số dương và số hạng bậc thấp khi phân tích lớp tiệm cận vì chúng không làm thay đổi tốc độ tăng dài hạn. Phép rút gọn cần hệ số thật sự cố định, số hạng chi phối còn hệ số khác 0 sau khi gộp, miền đầu vào phù hợp và quan hệ giữa các biến được xác định. Big-Theta chỉ giữ thông tin về bậc tăng; tương đương tiệm cận còn giữ tỷ số giới hạn, còn dự đoán hiệu năng thực tế có thể cần giữ hằng số và đo trên dữ liệu đại diện.