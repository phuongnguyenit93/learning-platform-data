# Vòng lặp lồng nhau với số lần lặp độc lập

Vòng lặp lồng nhau xuất hiện trong nhiều thuật toán: duyệt ma trận, so sánh từng phần tử của hai danh sách, tạo mọi cặp ứng viên hoặc xử lý các tổ hợp chỉ số. Khi một vòng lặp nằm bên trong vòng lặp khác, số lần thực hiện thân vòng lặp trong thường phụ thuộc vào số lượt của vòng ngoài. Nếu hai số lần lặp độc lập, ta có thể đếm tổng số lượt bằng phép nhân. Đây là một trong những quy tắc cơ bản nhất khi phân tích thời gian chạy, nhưng cần xác định đúng tham số, điều kiện dừng và chi phí của thân vòng lặp.

Bài học này thuộc chương **Vòng lặp** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module học cách phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Việc đánh giá còn kết hợp cận dưới, độ khó bài toán, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào vòng lặp lồng nhau mà số lượt của từng vòng được xác định bởi các tham số đầu vào độc lập, từ đó xây dựng biểu thức thời gian và nhận biết những trường hợp không được phép nhân trực tiếp.

## 1. Vòng lặp lồng nhau là gì?

Một vòng lặp lồng nhau là vòng lặp có thân chứa một vòng lặp khác. Vòng ngoài điều khiển số lần vòng trong được khởi chạy. Ví dụ:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xu_ly(i, j)
~~~

Vòng ngoài chạy \(n\) lượt. Với mỗi lượt của vòng ngoài, vòng trong chạy \(m\) lượt. Nếu không có lệnh thoát sớm và các giới hạn không thay đổi trong quá trình chạy, thân xu_ly được gọi:

\[
n\cdot m
\]

lần.

Điểm cần chú ý là \(n\) và \(m\) là hai tham số có thể độc lập. \(m\) không được suy ra từ \(i\), và mỗi lần vào vòng trong đều có cùng số lượt. Vì vậy, tổng số lượt là tích của hai số lần lặp.

### 1.1. “Độc lập” trong ngữ cảnh vòng lặp

Trong bài học này, hai số lần lặp độc lập nghĩa là:

- Số lượt của vòng ngoài được xác định bởi tham số \(n\).
- Số lượt của vòng trong được xác định bởi tham số \(m\).
- Giới hạn \(m\) không phụ thuộc chỉ số \(i\) của vòng ngoài.
- Mỗi lần vòng trong được khởi chạy, nó thực hiện cùng một số lượt theo giới hạn đã cho.

Hai tham số không cần độc lập thống kê hay xác suất. Chúng chỉ là hai kích thước đầu vào riêng biệt trong mô hình phân tích. Chẳng hạn, một ma trận có \(n\) hàng và \(m\) cột; số hàng và số cột có thể khác nhau.

### 1.2. Mô hình chi phí

Ta giả sử các phép gán, tăng biến đếm, kiểm tra điều kiện và thao tác cơ bản trên một số nguyên máy có chi phí \(O(1)\). Đây là mô hình RAM cơ bản thường dùng để phân tích vòng lặp.

Nếu thân vòng lặp thực hiện một số cố định thao tác, chi phí mỗi lượt là \(\Theta(1)\). Nếu thân gọi một thuật toán khác, chi phí mỗi lượt có thể phụ thuộc vào \(n\), \(m\) hoặc dữ liệu; khi đó phải đưa chi phí lời gọi vào phép tính.

## 2. Đếm số lần thực hiện thân vòng lặp

Xét mã giả:

~~~text
for i = 0; i < n; i = i + 1:
    for j = 0; j < m; j = j + 1:
        thao_tac()
~~~

Giả sử \(n,m\) là số nguyên dương.

Vòng ngoài nhận các giá trị:

\[
i=0,1,2,\ldots,n-1,
\]

nên có đúng \(n\) lượt.

Ở mỗi lượt \(i\), vòng trong nhận các giá trị:

\[
j=0,1,2,\ldots,m-1,
\]

nên có đúng \(m\) lượt. Vì vòng trong được chạy lại từ đầu cho mỗi lượt vòng ngoài, số lần gọi thao_tac là:

\[
\underbrace{m+m+\cdots+m}_{n\text{ lần}}=nm.
\]

Nếu thao_tac có chi phí \(\Theta(1)\), tổng thời gian cho phần thân là:

\[
T(n,m)=\Theta(nm).
\]

Các thao tác khởi tạo, kiểm tra điều kiện và cập nhật biến đếm cũng cần được tính. Với \(n,m\geq1\), số thao tác điều khiển là \(O(nm+n)\), và \(nm\geq n\), nên chúng không làm thay đổi lớp \(\Theta(nm)\).

**Kết luận cơ bản:** hai vòng lặp lồng nhau có số lượt độc lập \(n\) và \(m\), với thân có chi phí hằng số, tạo ra thời gian \(\Theta(nm)\) khi \(n,m\geq1\).

## 3. Vì sao không luôn viết \(O(n^2)\)?

Khi cả hai vòng lặp đều chạy \(n\) lần, tích là \(n^2\). Nhưng nếu vòng ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần, kết quả tổng quát là \(nm\).

Ví dụ:

~~~text
for hang = 0 to so_hang - 1:
    for cot = 0 to so_cot - 1:
        doc_o(hang, cot)
~~~

Đặt \(n=\text{so\_hang}\) và \(m=\text{so\_cot}\). Số ô được đọc là \(nm\), do đó thời gian là \(\Theta(nm)\) nếu mỗi lần đọc một ô có chi phí hằng số trong mô hình đang xét.

Chỉ khi có thêm giả định \(m=\Theta(n)\), ta mới có:

\[
nm=\Theta(n^2).
\]

Nếu \(m\) nhỏ hơn nhiều so với \(n\), hoặc lớn hơn nhiều so với \(n\), việc viết \(n^2\) có thể mô tả sai tốc độ tăng trưởng.

| Quan hệ giữa hai kích thước | Thời gian |
|---|---|
| \(m=\Theta(1)\) | \(\Theta(n)\) |
| \(m=\Theta(n)\) | \(\Theta(n^2)\) |
| \(m=\Theta(\log n)\) | \(\Theta(n\log n)\) |
| \(m=\Theta(n^2)\) | \(\Theta(n^3)\) |
| Không có quan hệ đã biết giữa \(n,m\) | Giữ \(\Theta(nm)\) |

Khi đầu vào có nhiều tham số, nên giữ chúng trong kết quả cho đến khi đề bài cung cấp quan hệ giữa chúng.

## 4. Ví dụ 1: duyệt toàn bộ ma trận chữ nhật

Cho ma trận \(A\) có \(n\) hàng và \(m\) cột. Ta cần tính tổng tất cả phần tử:

~~~text
tong = 0
for i = 0 to n - 1:
    for j = 0 to m - 1:
        tong = tong + A[i][j]
return tong
~~~

Mỗi cặp chỉ số \((i,j)\) tương ứng với đúng một ô. Có \(n\) lựa chọn cho \(i\) và \(m\) lựa chọn cho \(j\), nên số ô được truy cập là:

\[
|\{(i,j):0\leq i<n,\ 0\leq j<m\}|=nm.
\]

Mỗi lượt đọc ô và cộng vào tổng có chi phí hằng số. Do đó:

\[
T(n,m)=\Theta(nm).
\]

Ma trận đã được lưu sẵn thì thuật toán dùng thêm \(O(1)\) bộ nhớ ngoài ma trận, vì chỉ cần biến tổng và hai chỉ số. Nếu tính cả bộ nhớ chứa ma trận, dung lượng đầu vào là \(\Theta(nm)\); cần phân biệt bộ nhớ đầu vào với bộ nhớ phụ của thuật toán.

Nếu ma trận là vuông \(n\times n\), thời gian trở thành \(\Theta(n^2)\). Với ma trận chữ nhật, giữ hai tham số thể hiện chính xác hơn số ô phải xử lý.

## 5. Ví dụ 2: tạo mọi cặp giữa hai danh sách

Cho hai danh sách \(A\) có \(n\) phần tử và \(B\) có \(m\) phần tử. Ta muốn tạo tất cả cặp \((A[i],B[j])\):

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xuat(A[i], B[j])
~~~

Mỗi phần tử của \(A\) được ghép với mọi phần tử của \(B\). Số cặp là:

\[
n\cdot m.
\]

Nếu xuất một cặp tốn thời gian hằng số, thời gian tạo kết quả là \(\Theta(nm)\). Nếu phải lưu tất cả các cặp, bộ nhớ cho kết quả cũng là \(\Theta(nm)\).

Đây còn là một cận dưới do đầu ra: thuật toán phải tạo và xuất \(nm\) cặp riêng biệt. Trong mô hình mỗi lần xuất một cặp có chi phí hằng số, không thể xuất toàn bộ kết quả trong thời gian \(o(nm)\).

Ví dụ này cho thấy đôi khi độ phức tạp lớn là hệ quả của yêu cầu bài toán. Nếu đặc tả yêu cầu mọi cặp, việc giảm thời gian xuống tuyến tính theo \(n+m\) là không thể nếu vẫn phải xuất đầy đủ \(nm\) kết quả.

## 6. Ví dụ 3: so sánh từng phần tử của hai tập dữ liệu

Giả sử cần đếm số cặp \((a,b)\) thỏa mãn một điều kiện:

~~~text
dem = 0
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if hop_le(A[i], B[j]):
            dem = dem + 1
return dem
~~~

Nếu hop_le chạy trong \(\Theta(1)\), mỗi cặp được kiểm tra một lần và tổng thời gian là \(\Theta(nm)\).

Nếu hop_le cần so sánh hai chuỗi có độ dài tối đa \(L\), chi phí mỗi lần có thể là \(O(L)\). Khi đó:

\[
T(n,m,L)=O(nmL).
\]

Nếu mỗi phép so sánh luôn đọc \(\Theta(L)\) ký tự, cận chặt cho phần so sánh là \(\Theta(nmL)\). Nếu so sánh thường dừng sớm ở ký tự đầu tiên khác nhau, thời gian thực tế có thể thấp hơn, nhưng cận xấu nhất vẫn cần xét trường hợp hai chuỗi có tiền tố chung dài.

Điểm cần nhớ: số cặp được xét là \(nm\), nhưng tổng thời gian còn phụ thuộc chi phí xử lý một cặp.

## 7. Ba vòng lặp có số lượt độc lập

Quy tắc mở rộng tự nhiên cho ba vòng lặp:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        for k = 0 to p - 1:
            thao_tac()
~~~

Với mỗi cặp \((i,j)\), vòng trong cùng chạy \(p\) lượt. Có \(nm\) cặp \((i,j)\), nên tổng số lượt là:

\[
n\cdot m\cdot p.
\]

Nếu thân có chi phí \(\Theta(1)\), thời gian là:

\[
T(n,m,p)=\Theta(nmp)
\]

với các tham số dương.

Tổng quát, với \(k\) vòng lặp lồng nhau có các số lượt độc lập \(n_1,n_2,\ldots,n_k\), số lần thực hiện thân là:

\[
\prod_{r=1}^{k}n_r.
\]

Nếu \(k\) là số cố định và thân có chi phí hằng số, thời gian thuộc:

\[
\Theta\left(\prod_{r=1}^{k}n_r\right).
\]

Nếu số vòng lặp hoặc số tham số tăng theo kích thước đầu vào, phải mô hình hóa riêng số chiều và chi phí điều khiển; không nên coi số vòng lặp là một hằng số khi nó không cố định.

## 8. Ví dụ 4: phép nhân ma trận dạng thông thường

Cho ma trận \(A\) kích thước \(n\times m\) và ma trận \(B\) kích thước \(m\times p\). Thuật toán nhân ma trận theo công thức trực tiếp:

~~~text
for i = 0 to n - 1:
    for j = 0 to p - 1:
        C[i][j] = 0
        for k = 0 to m - 1:
            C[i][j] = C[i][j] + A[i][k] * B[k][j]
~~~

Ba số lượt độc lập lần lượt là \(n\), \(p\) và \(m\). Phép nhân và cộng số học trong mỗi lượt được xem là \(O(1)\) theo mô hình số học trên số có kích thước cố định. Số phép nhân và cộng chính là:

\[
npm.
\]

Vì vậy, thời gian của thuật toán trực tiếp là:

\[
T(n,m,p)=\Theta(nmp).
\]

Phần khởi tạo \(C\) cần \(np\) thao tác. Tổng đầy đủ có dạng \(\Theta(np+nmp)\); với \(m\geq1\), biểu thức này là \(\Theta(nmp)\).

Nếu ba ma trận đều vuông kích thước \(n\times n\), ta đặt \(m=p=n\), nhận được \(\Theta(n^3)\). Nếu các chiều không bằng nhau, kết quả \(nmp\) giữ lại thông tin về từng chiều.

## 9. Công thức tổng quát khi thân vòng lặp có chi phí khác hằng số

Giả sử hai vòng lặp có \(n\) và \(m\) lượt độc lập. Gọi \(C(i,j)\) là chi phí khi thân được thực hiện tại cặp chỉ số \((i,j)\). Tổng chi phí của thân là:

\[
T_{\mathrm{body}}(n,m)
=\sum_{i=0}^{n-1}\sum_{j=0}^{m-1}C(i,j).
\]

Nếu tồn tại các hằng số \(c_1,c_2>0\) sao cho:

\[
c_1\leq C(i,j)\leq c_2
\]

với mọi cặp chỉ số, thì:

\[
T_{\mathrm{body}}(n,m)=\Theta(nm).
\]

Nếu chỉ biết \(C(i,j)\leq c_2\), ta chỉ kết luận được cận trên \(O(nm)\) cho phần thân. Nếu chi phí mỗi lượt có thể phụ thuộc vào chỉ số hoặc dữ liệu, cần đánh giá tổng hai lớp thay vì mặc định là \(\Theta(nm)\).

### 9.1. Chi phí phụ thuộc chỉ số ngoài

Ví dụ:

~~~text
for i = 1 to n:
    for j = 1 to m:
        xu_ly_mat_i_buoc()
~~~

Giả sử thao tác ở lượt \(i\) có chi phí \(\Theta(i)\). Với mỗi \(i\), có \(m\) lượt trong. Tổng thời gian là:

\[
T(n,m)=\Theta\left(
\sum_{i=1}^{n}\sum_{j=1}^{m}i
\right)
=\Theta\left(m\sum_{i=1}^{n}i\right).
\]

Do:

\[
\sum_{i=1}^{n}i=\frac{n(n+1)}{2}=\Theta(n^2),
\]

nên:

\[
T(n,m)=\Theta(mn^2).
\]

Số lần thực hiện thân vẫn là \(nm\), nhưng chi phí thân không còn là hằng số. Đây là lý do phải tách số lượt và chi phí mỗi lượt.

### 9.2. Chi phí phụ thuộc cả hai chỉ số

Nếu chi phí tại cặp \((i,j)\) là \(\Theta(i+j+1)\), tổng là:

\[
T(n,m)=\Theta\left(
\sum_{i=0}^{n-1}\sum_{j=0}^{m-1}(i+j+1)
\right).
\]

Ta tách tổng:

\[
T(n,m)=\Theta\left(
m\sum_{i=0}^{n-1}i
\;+\;n\sum_{j=0}^{m-1}j
\;+\;nm
\right).
\]

Suy ra:

\[
T(n,m)=\Theta(mn^2+nm^2+nm).
\]

Với \(n,m\geq1\), có thể rút gọn thành:

\[
T(n,m)=\Theta(nm(n+m)).
\]

Phép nhân \(nm\) chỉ đếm số lần gọi thân; phần tổng bổ sung mô tả lượng công việc thay đổi trong từng lần.

## 10. Chi phí điều khiển và trường hợp kích thước bằng 0

Trong phân tích tiệm cận thường giả sử các kích thước \(n,m\) dương. Tuy nhiên, khi viết chương trình thực tế, một chiều có thể bằng 0.

Với hai vòng for chuẩn:

~~~text
for i = 0; i < n; i++:
    for j = 0; j < m; j++:
        thao_tac()
~~~

số lần thực hiện thân vẫn chính xác là \(nm\). Nhưng vòng ngoài và điều kiện của vòng trong còn có chi phí điều khiển:

- Nếu \(n=0\), vòng ngoài không vào thân và chỉ cần kiểm tra điều kiện ban đầu.
- Nếu \(n>0,m=0\), vòng ngoài chạy \(n\) lượt; mỗi lượt khởi tạo và kiểm tra vòng trong một lần nhưng không thực hiện thân trong.
- Nếu \(n,m>0\), thân được gọi \(nm\) lần và chi phí điều khiển không vượt quá cùng bậc.

Một cận tổng quát bao gồm điều khiển có thể viết:

\[
O(1+n+nm)=O(1+n(m+1)).
\]

Với \(n,m\geq1\), biểu thức này rút gọn thành \(O(nm)\). Nếu thân có ít nhất một thao tác hằng số ở mỗi lượt thì tổng thời gian là \(\Theta(nm)\) trong miền dương.

Việc nêu rõ miền tham số giúp tránh khẳng định \(\Theta(nm)\) cho trường hợp \(m=0\), khi tích bằng 0 nhưng chương trình vẫn có thể chạy vòng ngoài.

## 11. Bước nhảy và giới hạn không bắt đầu từ 0

Không phải vòng lặp nào cũng tăng biến đếm thêm 1. Xét:

~~~text
for i = a; i < b; i = i + s:
    thao_tac()
~~~

với \(s>0\). Số lượt là:

\[
\max\left(0,\left\lceil\frac{b-a}{s}\right\rceil\right)
\]

trong trường hợp \(a,b,s\) là các giá trị phù hợp với điều kiện lặp. Nếu \(a,b,s\) được cố định theo đầu vào, số lượt phải được biểu diễn từ chúng, không tự động là \(b\).

Với hai vòng lặp:

~~~text
for i = a; i < b; i += s:
    for j = c; j < d; j += t:
        thao_tac()
~~~

số lần thực hiện thân là tích số lượt của từng vòng:

\[
\max\left(0,\left\lceil\frac{b-a}{s}\right\rceil\right)
\cdot
\max\left(0,\left\lceil\frac{d-c}{t}\right\rceil\right).
\]

Nếu \(s,t\) là hằng số dương và các khoảng có độ dài lần lượt \(\Theta(n)\), \(\Theta(m)\), kết quả vẫn là \(\Theta(nm)\). Nếu bước nhảy phụ thuộc đầu vào, cần giữ nó trong biểu thức.

## 12. Đổi thứ tự hai vòng lặp

Với hai vòng lặp có giới hạn độc lập và không có lệnh thoát sớm:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        xu_ly(i, j)
~~~

và:

~~~text
for j = 0 to m - 1:
    for i = 0 to n - 1:
        xu_ly(i, j)
~~~

cả hai đều thực hiện đúng tập hợp \(nm\) cặp chỉ số. Vì vậy số lần gọi thân không thay đổi và thời gian tiệm cận vẫn là \(\Theta(nm)\) nếu chi phí mỗi lần là hằng số.

Tuy nhiên, thứ tự truy cập bộ nhớ có thể ảnh hưởng đến thời gian thực tế. Với ma trận lưu theo hàng, duyệt cột trong vòng trong có thể truy cập các vị trí xa nhau hơn so với duyệt hàng trong vòng trong. Điều này tác động đến cache và tính cục bộ, dù số phép truy cập vẫn là \(nm\).

Để phân tích tiệm cận cơ bản, ta đếm số lượt. Để tối ưu chương trình thực tế, còn phải xem cách bố trí dữ liệu, cache line, phân trang và chi phí truy cập bộ nhớ.

## 13. Vòng lặp độc lập và khả năng song song

Nếu mỗi cặp chỉ số \((i,j)\) được xử lý độc lập, các lượt của hai vòng lặp có thể được thực hiện song song. Ví dụ, mỗi ô của ma trận được tính mà không phụ thuộc kết quả của ô khác.

Tổng công việc vẫn là:

\[
W(n,m)=\Theta(nm).
\]

Nếu có \(p\) bộ xử lý, tổng công việc đặt ra cận dưới \(\Omega(nm/p)\) cho thời gian song song. Ngoài ra, gọi \(D\) là độ dài đường găng — chuỗi phụ thuộc dài nhất — thì thời gian còn phải thỏa:

\[
T_p(n,m)\geq\max\left(\frac{W(n,m)}{p},D\right).
\]

Với các lượt thực sự độc lập, đường găng có thể ngắn, nhưng thời gian thực tế vẫn chịu chi phí lập lịch, đồng bộ, giao tiếp và mất cân bằng tải. Trong mô hình lý tưởng có phân chia đều, thời gian có thể gần \(W/p\) khi đường găng không chi phối; không thể suy ra mức tăng tốc này chỉ từ việc có hai vòng lặp.

Không phải vòng lặp có hai chỉ số là song song an toàn. Nếu các lượt cùng ghi vào một biến dùng chung, đọc dữ liệu do lượt khác đang cập nhật hoặc có phụ thuộc thứ tự, cần xử lý phụ thuộc và đồng bộ. Phân tích số lượt \(\Theta(nm)\) là phân tích tổng công việc, không tự động là thời gian chạy song song.

## 14. Vòng lặp có break hoặc điều kiện dừng phụ thuộc dữ liệu

Quy tắc nhân \(nm\) giả định vòng trong chạy đủ \(m\) lượt ở mỗi lượt vòng ngoài. Nếu có break, return hoặc điều kiện dừng phụ thuộc dữ liệu, số lượt thực tế có thể nhỏ hơn.

Ví dụ:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if tim_thay_muc_tieu(i, j):
            break
~~~

Mỗi lần vòng ngoài, vòng trong có thể dừng ngay ở lượt đầu hoặc chạy hết \(m\) lượt. Khi đó:

- Trường hợp tốt nhất có thể chỉ thực hiện \(\Theta(n)\) lần kiểm tra nếu mỗi vòng trong dừng ngay.
- Trường hợp xấu nhất có thể thực hiện \(\Theta(nm)\) lần kiểm tra nếu không tìm thấy mục tiêu.
- Thời gian trung bình phụ thuộc phân phối vị trí mục tiêu và xác suất dừng.

Nếu return thoát khỏi cả thuật toán khi tìm thấy mục tiêu, số lượt còn có thể bị giới hạn bởi vị trí tìm thấy. Phải xác định đúng phạm vi thoát: thoát vòng trong, vòng ngoài hay toàn bộ hàm.

## 15. Phân biệt tích số lượt với tích các cận không đúng điều kiện

Nếu một thuật toán có \(n\) lần gọi hàm và mỗi lần gọi có cận trên \(O(m)\), tổng thời gian là \(O(nm)\) khi cận \(O(m)\) áp dụng cho mọi lần gọi. Đây là quy tắc nhân cận trên.

Nếu một lần gọi có chi phí tốt nhất \(O(1)\) nhưng xấu nhất \(O(m)\), không thể dùng cận tốt nhất để kết luận tổng xấu nhất là \(O(n)\). Phải dùng cận phù hợp với trường hợp đang xét.

Tương tự, nếu mỗi lần gọi có kích thước con khác nhau \(m_i\), tổng là:

\[
T(n)=\sum_{i=1}^{n}T_i(m_i),
\]

không nhất thiết là \(n\) nhân với một giá trị \(T(m)\). Chỉ khi có cận đồng đều \(T_i(m_i)\leq C(m)\) cho mọi \(i\), ta mới suy ra tổng cận trên \(O(nC(m))\).

## 16. Bảng tổng hợp các dạng vòng lặp

Giả sử các tham số dương và thân có chi phí \(\Theta(1)\):

| Cấu trúc | Số lần thực hiện thân | Thời gian |
|---|---:|---:|
| Một vòng lặp \(n\) lượt | \(n\) | \(\Theta(n)\) |
| Hai vòng độc lập \(n,m\) lượt | \(nm\) | \(\Theta(nm)\) |
| Ba vòng độc lập \(n,m,p\) lượt | \(nmp\) | \(\Theta(nmp)\) |
| \(k\) vòng độc lập, \(k\) cố định | \(\prod_{r=1}^{k}n_r\) | \(\Theta(\prod_{r=1}^{k}n_r)\) |
| Hai vòng, trong chạy \(i\) lượt | \(\sum_{i=1}^{n}i\) | \(\Theta(n^2)\) |
| Hai vòng, trong chạy \(n-i+1\) lượt | \(\sum_{i=1}^{n}(n-i+1)\) | \(\Theta(n^2)\) |
| Hai vòng độc lập, thân tốn \(\Theta(L)\) | \(nm\) lượt, mỗi lượt \(L\) | \(\Theta(nmL)\) |

Bảng này dùng để nhận dạng nhanh cấu trúc. Khi điều kiện lặp phức tạp hoặc thân có chi phí biến thiên, cần quay lại phép đếm chính xác.

## 17. Quy trình phân tích một cặp vòng lặp lồng nhau

Khi gặp hai vòng lặp, hãy phân tích theo thứ tự:

1. **Xác định tham số đầu vào:** vòng ngoài phụ thuộc vào đại lượng nào, vòng trong phụ thuộc vào đại lượng nào?
2. **Viết rõ giá trị biến đếm:** xác định điểm bắt đầu, điều kiện dừng và bước nhảy.
3. **Đếm số lượt mỗi vòng:** không chỉ nhìn giá trị giới hạn; phải tính số giá trị biến đếm thực sự được duyệt.
4. **Kiểm tra tính độc lập:** số lượt vòng trong có thay đổi theo chỉ số vòng ngoài không?
5. **Đếm số lần thân chạy:** nếu hai số lượt độc lập, nhân chúng; nếu phụ thuộc nhau, viết tổng.
6. **Đánh giá chi phí thân:** hằng số, phụ thuộc \(n,m\), kích thước chuỗi hay cấu trúc dữ liệu?
7. **Cộng chi phí điều khiển và khởi tạo:** đặc biệt khi một tham số có thể bằng 0.
8. **Xét thoát sớm:** break, return hoặc điều kiện dữ liệu có thể làm thay đổi số lượt.
9. **Chọn trường hợp phân tích:** tốt nhất, xấu nhất, trung bình hoặc kỳ vọng.
10. **Giữ các tham số độc lập:** chỉ thay \(nm\) bằng \(n^2\) khi đã có giả định quan hệ thích hợp giữa \(n\) và \(m\).

## 18. Những lỗi thường gặp

- **Tự động bình phương \(n\):** vòng ngoài \(n\), vòng trong \(m\) tạo \(nm\), không phải \(n^2\) nếu chưa biết \(m=\Theta(n)\).
- **Đếm vòng trong chỉ một lần:** vòng trong được khởi chạy lại cho mỗi lượt vòng ngoài.
- **Nhân khi số lượt phụ thuộc chỉ số ngoài:** nếu vòng trong chạy \(i\) lượt, phải tính \(\sum_i i\).
- **Bỏ qua chi phí thân:** \(nm\) lần gọi một hàm tốn \(L\) thao tác có thể tạo \(O(nmL)\), không phải \(O(nm)\).
- **Quên điều kiện biên:** khi \(m=0\), thân trong không chạy nhưng vòng ngoài vẫn có thể lặp.
- **Nhầm số lần kiểm tra điều kiện với số lần thực hiện thân:** hai con số khác nhau một lượng phụ thuộc số vòng, dù thường cùng bậc khi tham số dương.
- **Bỏ qua break hoặc return:** lệnh thoát có thể thay đổi số lượt và khác nhau giữa tốt nhất, xấu nhất.
- **Gộp các tham số không có quan hệ:** \(n\) và \(m\) phải được giữ riêng nếu đầu vào không ràng buộc chúng.
- **Cho rằng đổi thứ tự vòng lặp luôn không ảnh hưởng:** số phép toán có thể giữ nguyên, nhưng tính cục bộ bộ nhớ và thời gian thực tế có thể khác.
- **Đồng nhất tổng công việc với thời gian song song:** \(\Theta(nm)\) là tổng số công việc; thời gian song song còn phụ thuộc bộ xử lý, phụ thuộc dữ liệu và chi phí điều phối.

## 19. Tự kiểm tra

**Câu 1.** Vòng ngoài chạy \(n\) lượt, vòng trong chạy \(m\) lượt ở mỗi lượt ngoài. Thân trong được thực hiện bao nhiêu lần?

**Đáp án:** \(nm\) lần, vì có \(n\) lần khởi chạy vòng trong và mỗi lần chạy \(m\) lượt.

**Câu 2.** Nếu thân vòng lặp có chi phí \(\Theta(1)\), với \(n,m\geq1\), thời gian là gì?

**Đáp án:** \(\Theta(nm)\), vì số lần thực hiện thân là \(nm\) và mỗi lần có chi phí hằng số chặt.

**Câu 3.** Khi nào có thể viết \(\Theta(nm)\) thành \(\Theta(n^2)\)?

**Đáp án:** Khi có thêm giả định \(m=\Theta(n)\), tức hai kích thước có cùng bậc tăng trưởng.

**Câu 4.** Vòng ngoài chạy \(n\) lần; vòng trong chạy \(i\) lần ở lượt ngoài thứ \(i\), với \(i=1,\ldots,n\). Tổng số lượt là bao nhiêu?

**Đáp án:** \(\sum_{i=1}^{n}i=n(n+1)/2=\Theta(n^2)\). Số lượt vòng trong phụ thuộc chỉ số ngoài nên phải tính tổng.

**Câu 5.** Nếu mỗi lần thân vòng lặp xử lý hai chuỗi dài tối đa \(L\) bằng phép so sánh \(O(L)\), thời gian của hai vòng độc lập là bao nhiêu?

**Đáp án:** \(O(nmL)\), vì có \(nm\) lần so sánh và mỗi lần có cận trên \(O(L)\).

**Câu 6.** Hai vòng lặp độc lập đổi thứ tự có làm thay đổi số lần thực hiện thân không?

**Đáp án:** Không, nếu giới hạn không đổi, không có thoát sớm và mỗi cặp chỉ số vẫn được duyệt đúng một lần. Số lượt vẫn là \(nm\), dù thứ tự truy cập bộ nhớ có thể ảnh hưởng thời gian thực tế.

**Câu 7.** Nếu vòng trong có break khi tìm thấy phần tử, có thể luôn kết luận thời gian là \(\Theta(nm)\) không?

**Đáp án:** Không. Số lượt phụ thuộc vị trí tìm thấy. Trường hợp tốt nhất có thể là \(\Theta(n)\), còn trường hợp xấu nhất có thể là \(\Theta(nm)\), tùy phạm vi thoát.

**Câu 8.** Với ba vòng lặp độc lập có lần lượt \(n,m,p\) lượt và thân hằng số, thời gian là gì?

**Đáp án:** \(\Theta(nmp)\), vì mỗi tổ hợp của ba chỉ số được xử lý một lần.

## Kết luận

Với hai vòng lặp lồng nhau có số lượt độc lập \(n\) và \(m\), mỗi lượt của vòng ngoài khởi chạy vòng trong đúng \(m\) lần, nên thân được thực hiện \(nm\) lần. Nếu thân có chi phí hằng số và các kích thước dương, thời gian là \(\Theta(nm)\); nếu thân có chi phí phụ thuộc dữ liệu, phải nhân hoặc cộng thêm chi phí đó theo từng lượt. Giữ riêng các tham số giúp phân tích đúng ma trận chữ nhật và bài toán có nhiều kích thước. Khi số lượt vòng trong phụ thuộc chỉ số ngoài, có thoát sớm hoặc có phụ thuộc dữ liệu, cần tính tổng hoặc phân tích từng trường hợp thay vì áp dụng máy móc phép nhân.
