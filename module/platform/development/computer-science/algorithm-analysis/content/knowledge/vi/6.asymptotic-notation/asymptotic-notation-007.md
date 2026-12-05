# Cộng, nhân và lấy cực đại các hàm không âm

Khi phân tích thời gian hoặc bộ nhớ, chi phí của một thuật toán thường được tạo thành từ nhiều phần: các giai đoạn chạy nối tiếp, những thao tác lặp lại, hoặc các nhánh xử lý khác nhau. Để rút gọn biểu thức, ta cần biết cách cộng, nhân và lấy cực đại các hàm chi phí mà không làm mất thông tin tiệm cận quan trọng. Với các hàm không âm, những phép toán này có các quy tắc rất hữu ích: tổng của một số cố định hàm tương đương về bậc tăng trưởng với hàm lớn nhất; tích của các cận có thể được nhân; và cực đại của các hàm cho biết nhánh hoặc trường hợp chi phối.

Bài học này thuộc chương **Ký hiệu tiệm cận** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Các quy tắc trong bài giúp kết hợp những phần chi phí thành một biểu thức tổng thể và xác định thành phần quyết định tốc độ tăng trưởng.

## 1. Giả định và ký hiệu

Gọi \(f(n)\), \(g(n)\), \(h(n)\) là các hàm mô tả chi phí theo kích thước đầu vào \(n\). Trong bài này, ta giả sử các hàm chi phí không âm từ một ngưỡng đủ lớn trở đi. Điều đó phù hợp với số phép toán, thời gian chạy, số byte sử dụng hoặc số lần đọc/ghi.

Các ký pháp được dùng:

- \(f(n)=O(g(n))\): \(f\) có cận trên tiệm cận bởi một hằng số nhân \(g\).
- \(f(n)=\Omega(g(n))\): \(f\) có cận dưới tiệm cận bởi một hằng số dương nhân \(g\).
- \(f(n)=\Theta(g(n))\): \(f\) có cả cận trên và cận dưới cùng bậc với \(g\).

Trong các phép cộng, nhân và cực đại, cần bảo đảm hệ số trong định nghĩa là hằng số không phụ thuộc \(n\). Nếu một số lượng hàm thay đổi theo \(n\), ta phải xem xét riêng số lượng đó; không thể tự động áp dụng quy tắc dành cho một số cố định hàm.

## 2. Cộng hai hàm chi phí

Giả sử một chương trình thực hiện hai giai đoạn nối tiếp. Giai đoạn thứ nhất tốn \(f(n)\), giai đoạn thứ hai tốn \(g(n)\). Tổng chi phí là:

\[
T(n)=f(n)+g(n).
\]

Nếu cả hai giai đoạn đều thực hiện, chi phí của giai đoạn này không xóa đi chi phí của giai đoạn kia. Với các hàm không âm, tổng ít nhất bằng từng thành phần:

\[
f(n)+g(n)\geq f(n),\qquad
f(n)+g(n)\geq g(n).
\]

Do đó, tổng có cận dưới ít nhất bằng thành phần lớn hơn. Mặt khác, tổng không vượt quá hai lần thành phần lớn hơn:

\[
\boxed{\max(f(n),g(n))
\leq f(n)+g(n)
\leq 2\max(f(n),g(n)).}
\]

Vì hệ số 2 là hằng số, ta có:

\[
\boxed{f(n)+g(n)=\Theta(\max(f(n),g(n)))}
\]

với hai hàm không âm. Đây là lý do khi cộng một số cố định hàm chi phí, ta thường chỉ giữ hàm tăng nhanh nhất.

### 2.1. Ví dụ

Xét:

\[
T(n)=5n^2+8n+12.
\]

Với \(n\) đủ lớn, \(n^2\) lớn hơn \(n\) và hằng số. Ta có thể chặn:

\[
5n^2\leq T(n)\leq25n^2\quad(n\geq1),
\]

vì \(8n\leq8n^2\) và \(12\leq12n^2\). Vậy:

\[
T(n)=\Theta(n^2).
\]

Hai số hạng \(8n\) và 12 vẫn là công việc thật của chương trình. Chúng chỉ không quyết định bậc tăng trưởng khi \(n\) đủ lớn.

### 2.2. Quy tắc với O

Nếu:

\[
f(n)=O(a(n)),\qquad g(n)=O(b(n)),
\]

thì:

\[
f(n)+g(n)=O(a(n)+b(n)).
\]

Với các hàm không âm:

\[
a(n)+b(n)=\Theta(\max(a(n),b(n))),
\]

nên có thể viết:

\[
f(n)+g(n)=O(\max(a(n),b(n))).
\]

Đặc biệt, nếu \(a(n)=O(b(n))\), ta có:

\[
f(n)+g(n)=O(b(n)).
\]

Đây là cách rút gọn thường gặp khi một thuật toán thực hiện nhiều giai đoạn, nhưng một giai đoạn có cận trên lớn hơn các giai đoạn còn lại.

### 2.3. Quy tắc với Ω

Nếu \(f(n)=\Omega(a(n))\) và \(g(n)=\Omega(b(n))\), thì:

\[
f(n)+g(n)=\Omega(\max(a(n),b(n))).
\]

Thật vậy, tồn tại \(c_1,c_2>0\) sao cho từ một ngưỡng đủ lớn:

\[
f(n)\geq c_1a(n),\qquad
g(n)\geq c_2b(n).
\]

Đặt \(c=\min(c_1,c_2)\). Khi đó:

\[
f(n)+g(n)\geq c(a(n)+b(n))
\geq c\max(a(n),b(n)).
\]

Nếu một thành phần đã có cận dưới \(\Omega(a(n))\), tổng các thành phần không âm cũng có cận dưới \(\Omega(a(n))\).

### 2.4. Quy tắc với Θ

Nếu:

\[
f(n)=\Theta(a(n)),\qquad
g(n)=\Theta(b(n)),
\]

thì:

\[
\boxed{f(n)+g(n)=\Theta(\max(a(n),b(n))).}
\]

Kết quả này kết hợp cận trên và cận dưới của tổng. Nó chỉ cần số thành phần là hữu hạn và cố định. Với một số cố định \(k\) hàm không âm:

\[
\sum_{i=1}^{k} f_i(n)
=\Theta\left(\max_{1\leq i\leq k}f_i(n)\right).
\]

Nếu mỗi \(f_i\) chỉ được biết qua một lớp \(\Theta(g_i)\), có thể thay từng \(f_i\) bằng \(g_i\) trong biểu thức cực đại để xác định lớp tăng trưởng.

## 3. Vì sao số lượng số hạng phải cố định?

Quy tắc tổng tương đương với cực đại dựa trên bất đẳng thức:

\[
\max_i f_i(n)
\leq \sum_{i=1}^{k}f_i(n)
\leq k\max_i f_i(n).
\]

Nếu \(k\) là hằng số, hai vế chỉ khác nhau bởi hệ số hằng. Nếu \(k\) phụ thuộc \(n\), hệ số \(k(n)\) có thể tăng và làm thay đổi lớp tăng trưởng.

Ví dụ, có \(n\) thao tác, mỗi thao tác tốn đúng một đơn vị:

\[
\sum_{i=1}^{n}1=n.
\]

Mỗi số hạng riêng lẻ là \(\Theta(1)\), và cực đại của chúng cũng là \(\Theta(1)\), nhưng tổng là \(\Theta(n)\). Vì vậy không thể thay một tổng có \(n\) số hạng bằng cực đại của một số hạng rồi bỏ qua số lượng số hạng.

Một ví dụ khác là:

\[
\sum_{i=1}^{n}i
=1+2+\cdots+n
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Ở đây số lượng số hạng tăng theo \(n\); tổng không thể được rút gọn chỉ bằng số hạng lớn nhất \(n\).

Khi phân tích một vòng lặp, cần đếm tổng số lần thực hiện thân vòng lặp. Nếu có \(n\) lần lặp và mỗi lần có chi phí \(C(n)\), tổng thường là \(nC(n)\), chứ không phải chỉ là chi phí lớn nhất của một lần lặp.

## 4. Nhân hai hàm chi phí

Phép nhân xuất hiện khi số lần thực hiện một thao tác được nhân với chi phí của mỗi lần. Với các hàm không âm, quy tắc nhân cho các cận tiệm cận có dạng:

Nếu:

\[
f(n)=O(a(n)),\qquad g(n)=O(b(n)),
\]

thì:

\[
\boxed{f(n)g(n)=O(a(n)b(n)).}
\]

Tương tự, nếu:

\[
f(n)=\Omega(a(n)),\qquad g(n)=\Omega(b(n)),
\]

thì:

\[
f(n)g(n)=\Omega(a(n)b(n)).
\]

Kết hợp hai phía, nếu \(f(n)=\Theta(a(n))\) và \(g(n)=\Theta(b(n))\), ta có:

\[
\boxed{f(n)g(n)=\Theta(a(n)b(n)).}
\]

Điều kiện không âm rất quan trọng khi diễn giải tích như chi phí. Các hệ số cận trên và cận dưới đều là hằng số dương, nên tích các hệ số vẫn là hằng số dương.

### 4.1. Ví dụ nhân các lớp tăng trưởng

Nếu:

\[
f(n)=\Theta(n),\qquad
g(n)=\Theta(\log n),
\]

thì:

\[
f(n)g(n)=\Theta(n\log n).
\]

Nếu cả hai hàm đều tuyến tính:

\[
\Theta(n)\cdot\Theta(n)=\Theta(n^2).
\]

Nếu một hàm là hằng số:

\[
\Theta(1)\cdot\Theta(n)=\Theta(n).
\]

### 4.2. Hai vòng lặp lồng nhau

Xét:

~~~text
for i = 1 to n:
    for j = 1 to n:
        xu_ly_mot_buoc()
~~~

Vòng ngoài chạy \(n\) lần. Với mỗi lần của vòng ngoài, vòng trong chạy \(n\) lần. Tổng số lần thực hiện thân trong là:

\[
n\cdot n=n^2.
\]

Nếu thân vòng lặp có chi phí \(\Theta(1)\), thời gian là \(\Theta(n^2)\).

Nếu vòng trong chạy \(\Theta(\log n)\) lần thay vì \(n\) lần, ta có:

\[
\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

Phép nhân này đúng vì mỗi lượt vòng ngoài đều thực hiện một số lượt vòng trong có cùng cấp tăng trưởng. Nếu số lượt vòng trong thay đổi theo \(i\), cần tính tổng thực tế.

### 4.3. Lời gọi hàm nằm trong vòng lặp

~~~text
for i = 1 to n:
    tim_kiem_nhi_phan(A, x)
~~~

Nếu mỗi lần tìm kiếm nhị phân trên mảng đã sắp xếp có thời gian \(O(\log n)\), và vòng ngoài thực hiện \(n\) lần, tổng thời gian là \(O(n\log n)\).

Nếu tìm kiếm có trường hợp tốt nhất \(O(1)\) và xấu nhất \(O(\log n)\), khi phân tích thời gian xấu nhất ta dùng cận xấu nhất cho mỗi lời gọi. Nếu các lời gọi có kích thước khác nhau, phải cộng chi phí theo kích thước của từng lần gọi.

## 5. Khi nào không thể nhân trực tiếp số lần lặp?

Không phải mọi vòng lặp lồng nhau đều có số lượt bằng tích của hai cận đơn giản. Nếu phạm vi vòng trong phụ thuộc vào biến vòng ngoài, số lượt tổng cộng có thể là một tổng.

Ví dụ:

~~~text
for i = 1 to n:
    for j = 1 to i:
        xu_ly_mot_buoc()
~~~

Với mỗi \(i\), vòng trong chạy \(i\) lần. Tổng số lần thực hiện là:

\[
\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

Kết quả vẫn là bậc hai, nhưng phải được suy ra từ tổng, không phải từ \(n\) nhân với một số lượt cố định của vòng trong.

Một ví dụ khác:

~~~text
for i = 1 to n:
    for j = i to n:
        xu_ly_mot_buoc()
~~~

Tổng số lượt là:

\[
\sum_{i=1}^{n}(n-i+1)
=n+(n-1)+\cdots+1
=\Theta(n^2).
\]

Quy tắc thực hành: nếu mỗi vòng trong có cùng số lượt cho mọi vòng ngoài, phép nhân là tự nhiên. Nếu số lượt thay đổi, hãy viết tổng trước rồi rút gọn.

## 6. Lấy cực đại của hai hàm

Phép cực đại xuất hiện khi chi phí được quyết định bởi nhánh đắt hơn hoặc khi ta cần một cận bao phủ nhiều trường hợp. Với hai hàm không âm:

\[
\boxed{\max(f(n),g(n))
\leq f(n)+g(n)
\leq2\max(f(n),g(n)).}
\]

Vì thế:

\[
f(n)+g(n)=\Theta(\max(f(n),g(n))).
\]

Nếu:

\[
f(n)=\Theta(a(n)),\qquad
g(n)=\Theta(b(n)),
\]

thì:

\[
\boxed{\max(f(n),g(n))
=\Theta(\max(a(n),b(n))).}
\]

Ví dụ:

\[
\max(n,n\log n)=\Theta(n\log n),
\]

vì \(n\log n\) lớn hơn \(n\) khi \(n\) đủ lớn.

Tương tự:

\[
\max(n^2,n\log n)=\Theta(n^2).
\]

Phép cực đại không cộng công việc của hai hàm; nó chọn giá trị lớn hơn tại mỗi kích thước đầu vào.

## 7. Cực đại khi phân tích các nhánh của thuật toán

Giả sử một thuật toán chọn đúng một trong hai nhánh:

~~~text
if dieu_kien:
    nhanh_A()
else:
    nhanh_B()
~~~

Nếu đang xét cận thời gian xấu nhất và đầu vào có thể khiến một trong hai nhánh được thực hiện, ta thường có:

\[
T_{\mathrm{worst}}(n)
=\max(T_A(n),T_B(n))
\]

trong trường hợp mỗi kích thước có thể tạo ra cả hai loại nhánh. Nếu ràng buộc đầu vào chỉ cho phép một nhánh ở một số kích thước hoặc chi phí phụ thuộc thêm vào dữ liệu, cần xác định tập đầu vào hợp lệ trước khi lấy cực đại.

Ví dụ, nhánh A có chi phí \(\Theta(n)\), nhánh B có chi phí \(\Theta(n^2)\). Nếu cả hai đều có thể xảy ra ở kích thước \(n\), cận xấu nhất là:

\[
T_{\mathrm{worst}}(n)
=\max(\Theta(n),\Theta(n^2))
=\Theta(n^2).
\]

Điều đó không có nghĩa mọi lần chạy đều tốn bậc hai. Nếu đầu vào khiến nhánh A chạy, thời gian có thể chỉ tuyến tính.

### 7.1. Cực đại và trường hợp xấu nhất

Với tập đầu vào hợp lệ \(\mathcal{I}_n\) có kích thước \(n\), thời gian xấu nhất được định nghĩa:

\[
T_{\mathrm{worst}}(n)
=\max_{I\in\mathcal{I}_n} C(I),
\]

trong đó \(C(I)\) là chi phí trên đầu vào \(I\). Phép cực đại ở đây lấy trên các đầu vào, không nhất thiết chỉ là cực đại của hai nhánh mã nguồn. Một nhánh có thể không đạt chi phí tối đa với mọi dữ liệu; phải xét những đầu vào thực sự kích hoạt nó.

### 7.2. Cực đại của các cận

Nếu mỗi trường hợp \(i\) có cận trên \(O(g_i(n))\), thì cận trên chung cho mọi trường hợp trong một tập hữu hạn là:

\[
O\left(\max_i g_i(n)\right).
\]

Đây là cách đưa nhiều trường hợp về một cận xấu nhất chung. Với một số cố định trường hợp, phép cực đại có cùng lớp \(\Theta\) với tổng các hàm mốc không âm.

## 8. Tổng, tích và cực đại trong các giai đoạn của chương trình

Một chương trình có thể gồm nhiều giai đoạn:

1. Đọc dữ liệu.
2. Tiền xử lý hoặc sắp xếp.
3. Thực hiện thuật toán chính.
4. Tạo và xuất kết quả.

Nếu các giai đoạn chạy nối tiếp, thời gian tổng là tổng thời gian từng giai đoạn:

\[
T(n)=T_1(n)+T_2(n)+T_3(n)+T_4(n).
\]

Với số giai đoạn cố định và chi phí không âm:

\[
T(n)=\Theta\left(\max_i T_i(n)\right)
\]

nếu các biểu thức được xét với quan hệ cận chặt phù hợp. Khi chỉ có cận trên, ta có thể dùng cận trên của thành phần lớn nhất để chặn tổng.

Ví dụ, đọc mảng tốn \(\Theta(n)\), sắp xếp tốn \(\Theta(n\log n)\), quét kết quả tốn \(\Theta(n)\). Tổng:

\[
T(n)=\Theta(n)+\Theta(n\log n)+\Theta(n)
=\Theta(n\log n).
\]

Nếu một giai đoạn được lặp \(r(n)\) lần và mỗi lượt tốn \(C(n)\), phần chi phí đó thường là tích:

\[
T_{\mathrm{lap}}(n)=r(n)C(n),
\]

hoặc là tổng nếu chi phí mỗi lượt thay đổi. Cuối cùng, nếu chương trình chọn một trong nhiều nhánh, thời gian xấu nhất được xác định bằng cực đại trên các nhánh khả thi.

## 9. Cận tiệm cận của tổng và tích: ví dụ tổng hợp

### 9.1. Tổng có một thành phần chi phối

Xét:

\[
T(n)=3n^2+7n\log n+12n+20.
\]

Với \(n\) đủ lớn:

\[
n\log n=O(n^2),\qquad n=O(n^2),\qquad 1=O(n^2).
\]

Mặt khác \(T(n)\geq3n^2\). Vì vậy:

\[
T(n)=\Theta(n^2).
\]

### 9.2. Tích của hai giai đoạn lặp

Giả sử mỗi trong \(n\) lượt của một vòng ngoài thực hiện một thao tác trên cây có chiều cao \(\Theta(\log n)\). Khi mỗi thao tác trên cây cần đi qua một đường dài theo chiều cao, tổng thời gian là:

\[
T(n)=\Theta(n)\cdot\Theta(\log n)
=\Theta(n\log n).
\]

### 9.3. Cực đại của hai thuật toán ứng viên

Giả sử cần một cận bao phủ chi phí của cả hai phương án, chẳng hạn khi đánh giá trường hợp đắt hơn có thể xảy ra:

\[
f(n)=\Theta(n\log n),\qquad
g(n)=\Theta(n^2).
\]

Khi lấy cận bao phủ cả hai:

\[
\max(f(n),g(n))=\Theta(n^2).
\]

Nếu thực tế chỉ chạy phương án nhanh hơn, biểu thức phù hợp có thể là \(\min(f(n),g(n))\), không phải cực đại. Cần xác định chương trình thật sự thực hiện cả hai, chọn một nhánh hay chạy song song rồi mới lập biểu thức.

## 10. Cực đại và cực tiểu không thể thay thế tùy ý

Phân tích xấu nhất thường dùng cực đại; phân tích tốt nhất thường dùng cực tiểu. Hai phép toán này trả lời các câu hỏi khác nhau.

Ví dụ, một thuật toán có hai nhánh:

- Nhánh A tốn \(\Theta(n)\).
- Nhánh B tốn \(\Theta(n^2)\).

Nếu cả hai đều có thể được kích hoạt:

\[
T_{\mathrm{worst}}(n)=\Theta(n^2),
\]

nhưng nếu có đầu vào kích hoạt nhánh A và đó là nhánh rẻ nhất:

\[
T_{\mathrm{best}}(n)=\Theta(n).
\]

Không thể lấy cực đại rồi gọi đó là thời gian tốt nhất, hoặc lấy cực tiểu rồi gọi đó là thời gian xấu nhất.

Nếu thuật toán lựa chọn một nhánh theo xác suất, thời gian kỳ vọng cần tính theo xác suất của từng nhánh:

\[
\mathbb{E}[T(n)]
=p(n)T_A(n)+(1-p(n))T_B(n).
\]

Không thể thay biểu thức kỳ vọng này bằng cực đại một cách tự động. Nếu \(p(n)\) phụ thuộc vào \(n\), xác suất cũng có thể ảnh hưởng đến lớp tăng trưởng của thời gian kỳ vọng.

## 11. Khi các hàm có thể âm hoặc có triệt tiêu

Các quy tắc tổng bằng cực đại dựa trên tính không âm. Nếu cho phép hàm âm, các số hạng có thể triệt tiêu nhau:

\[
f(n)=n,\qquad g(n)=-n+1.
\]

Khi đó:

\[
f(n)+g(n)=1,
\]

trong khi \(\max(|f(n)|,|g(n)|)=\Theta(n)\). Tổng không còn cùng lớp với cực đại trị tuyệt đối vì hai thành phần triệt tiêu.

Hàm chi phí của thuật toán vốn không âm, nên các quy tắc trong bài thường áp dụng trực tiếp. Tuy nhiên, biểu thức đại số trung gian có thể chứa số hạng âm. Khi rút gọn, phải kiểm tra dấu, miền xác định và khả năng triệt tiêu trước khi giữ lại số hạng lớn nhất.

Ví dụ:

\[
f(n)=n^2-n^2+n=n.
\]

Không thể kết luận biểu thức là \(\Theta(n^2)\) chỉ vì ban đầu xuất hiện hai số hạng bậc hai. Hai số hạng đó triệt tiêu hoàn toàn; hạng còn lại quyết định lớp tăng trưởng.

Một cách an toàn là rút gọn đại số trước, sau đó mới áp dụng quy tắc cận cho các hàm không âm.

## 12. Tổng của nhiều hàm và số tham số

Trong các bài toán có nhiều tham số, ta có thể có:

\[
T(n,m)=\Theta(n+m).
\]

Không phải lúc nào có thể thay biểu thức này bằng \(\Theta(\max(n,m))\) mà không nêu lý do. Với hai tham số không âm:

\[
\max(n,m)\leq n+m\leq2\max(n,m),
\]

nên thực ra hai biểu thức cùng lớp \(\Theta\). Tuy nhiên, giữ \(n+m\) có thể truyền tải rõ hơn rằng thuật toán xử lý cả hai phần dữ liệu.

Ví dụ, thuật toán duyệt đồ thị bằng danh sách kề có thời gian \(O(V+E)\). Có thể viết \(O(\max(V,E))\) về bậc tăng trưởng với hai tham số không âm, nhưng cách viết \(O(V+E)\) thường hữu ích hơn vì nó chỉ ra công việc đến từ cả đỉnh và cạnh.

Nếu có số lượng tham số hoặc số thành phần tăng theo đầu vào, cần giữ yếu tố đó. Ví dụ, tổng chi phí của \(k(n)\) giai đoạn, mỗi giai đoạn tốn \(f(n)\), là:

\[
T(n)=k(n)f(n).
\]

Nếu \(k(n)=n\) và \(f(n)=\Theta(\log n)\), tổng là \(\Theta(n\log n)\). Không được coi số lượng giai đoạn là một hằng số khi nó tăng theo \(n\).

## 13. Quy trình kết hợp các biểu thức chi phí

Khi phân tích một chương trình có nhiều phần, hãy thực hiện theo trình tự:

1. **Chia chương trình thành các phần:** xác định giai đoạn nối tiếp, vòng lặp, lời gọi lặp lại và nhánh điều kiện.
2. **Viết chi phí của từng phần:** dùng các tham số phù hợp, ví dụ \(n,m,V,E\), và nêu trường hợp đang xét.
3. **Chọn phép kết hợp đúng:** cộng cho các giai đoạn nối tiếp; nhân khi một công việc có chi phí đồng đều được lặp một số lần xác định; lấy cực đại cho cận xấu nhất trên các lựa chọn khả thi.
4. **Nếu số lượt thay đổi, viết tổng:** không thay tổng bằng tích nếu số lượt trong phụ thuộc vào biến ngoài.
5. **Rút gọn các hàm không âm:** dùng bất đẳng thức tổng và cực đại, sau khi kiểm tra số lượng thành phần là cố định.
6. **Nhân các cận khi phù hợp:** nếu số lần lặp là \(O(r(n))\) và mỗi lần có chi phí \(O(C(n))\), tổng cận trên là \(O(r(n)C(n))\).
7. **Giữ lại số lượng tăng theo đầu vào:** số vòng lặp, số nhánh hoặc số giai đoạn phụ thuộc \(n\) không được bỏ như hằng số.
8. **Kiểm tra dấu và triệt tiêu:** biểu thức chi phí cuối phải không âm; rút gọn đại số trước khi áp dụng quy tắc cực đại.
9. **Báo cáo cận phù hợp:** phân biệt cận trên, cận dưới và cận chặt; không biến một cận \(O\) thành kết luận \(\Theta\) nếu thiếu cận dưới.

## 14. Những lỗi thường gặp

- **Cộng các lớp \(\Theta\) bằng cách cộng số mũ:** \(\Theta(n)+\Theta(n^2)\) là \(\Theta(n^2)\), không phải \(\Theta(n^3)\).
- **Nhân chi phí của các giai đoạn nối tiếp:** hai giai đoạn chạy một lần thường có chi phí tổng là tổng, không phải tích.
- **Dùng cực đại cho công việc thực sự phải cộng:** nếu chương trình thực hiện cả hai giai đoạn, phải cộng chi phí; cực đại chỉ là cách rút gọn bậc tăng trưởng với số thành phần cố định và không âm.
- **Bỏ số lượng số hạng tăng theo \(n\):** tổng \(n\) số hạng hằng có chi phí \(\Theta(n)\), không phải \(\Theta(1)\).
- **Nhân số vòng lặp khi phạm vi thay đổi:** vòng trong chạy từ 1 đến \(i\) cần tổng \(\sum_i i\), không phải mặc định \(n\) nhân với \(n\) lượt cố định.
- **Dùng cực đại để mô tả thời gian trung bình:** thời gian kỳ vọng cần trọng số xác suất, không chỉ chọn nhánh đắt nhất.
- **Quên điều kiện không âm:** các số hạng âm có thể triệt tiêu; phải rút gọn đại số trước khi dùng quy tắc tổng-cực đại.
- **Nhân các cận không cùng mô hình:** cần bảo đảm các hàm mô tả cùng tham số và các hệ số là hằng số hợp lệ.
- **Kết luận Θ từ một cận O:** muốn có \(\Theta\), phải có cả cận trên và cận dưới cùng bậc.

## 15. Tự kiểm tra

**Câu 1.** Với hai hàm không âm \(f(n)\) và \(g(n)\), quan hệ nào đúng giữa tổng và cực đại của chúng?

**Đáp án:** \(\max(f,g)\leq f+g\leq2\max(f,g)\), nên \(f+g=\Theta(\max(f,g))\).

**Câu 2.** Rút gọn \(\Theta(n)+\Theta(n\log n)+\Theta(1)\).

**Đáp án:** \(\Theta(n\log n)\), vì \(n\log n\) tăng nhanh hơn \(n\) và hằng số.

**Câu 3.** Nếu \(f(n)=\Theta(n)\) và \(g(n)=\Theta(\log n)\), lớp của tích \(f(n)g(n)\) là gì?

**Đáp án:** \(\Theta(n\log n)\), theo quy tắc nhân hai hàm có cận chặt và không âm.

**Câu 4.** Một vòng ngoài chạy \(n\) lần; mỗi lần vòng trong chạy \(\log n\) lần. Nếu thân trong có chi phí hằng số, tổng thời gian là bao nhiêu?

**Đáp án:** \(\Theta(n\log n)\), vì số lượt của vòng ngoài nhân với số lượt vòng trong trên mỗi lần ngoài.

**Câu 5.** Vì sao tổng \(1+1+\cdots+1\) gồm \(n\) số hạng không phải \(\Theta(1)\)?

**Đáp án:** Vì số lượng số hạng tăng theo \(n\); tổng bằng \(n\), nên thuộc \(\Theta(n)\). Quy tắc tổng tương đương cực đại chỉ áp dụng trực tiếp cho số cố định số hạng.

**Câu 6.** Một thuật toán có hai nhánh khả thi, một nhánh \(\Theta(n)\), nhánh kia \(\Theta(n^2)\). Cận thời gian xấu nhất là gì?

**Đáp án:** \(\Theta(n^2)\), nếu ở mỗi kích thước có đầu vào hợp lệ kích hoạt nhánh bậc hai.

**Câu 7.** Vì sao không thể dùng cực đại thay cho thời gian kỳ vọng của thuật toán có nhánh ngẫu nhiên?

**Đáp án:** Thời gian kỳ vọng là tổng chi phí của từng nhánh nhân với xác suất xảy ra. Cực đại chỉ mô tả nhánh đắt nhất và thường tương ứng với phân tích xấu nhất.

**Câu 8.** Khi nào tổng hai biểu thức có các số hạng bậc cao không thể được rút gọn bằng cách chỉ giữ hạng lớn nhất ban đầu?

**Đáp án:** Khi có các số hạng âm triệt tiêu nhau. Cần rút gọn đại số và kiểm tra dấu trước khi áp dụng quy tắc cho hàm chi phí không âm.

## Kết luận

Với một số cố định các hàm chi phí không âm, tổng có cùng lớp tăng trưởng với hàm lớn nhất; tích của các hàm có cận \(O\), \(\Omega\) hoặc \(\Theta\) có thể được xử lý bằng cách nhân các hàm mốc tương ứng. Phép cực đại thường mô tả nhánh đắt nhất hoặc cận xấu nhất, trong khi các giai đoạn nối tiếp phải được cộng và công việc lặp lại phải được tính bằng tích hoặc tổng tùy số lượt. Các quy tắc này đòi hỏi hàm không âm, hệ số cố định và số lượng thành phần được kiểm soát. Khi số hạng phụ thuộc \(n\), có thể triệt tiêu hoặc có xác suất riêng, phải giữ cấu trúc của biểu thức cho đến khi chứng minh được phép rút gọn phù hợp.
