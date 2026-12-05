# Hợp đếm được, tích hữu hạn và điều kiện bảo toàn tính đếm được

Trong khoa học máy tính, nhiều tập hợp được tạo ra bằng cách kết hợp các tập nhỏ hơn: tập các tệp thuộc nhiều thư mục, tập các trạng thái có thể đạt tới, tập các chuỗi hữu hạn trên một bảng chữ cái, hoặc tập các cặp dữ liệu lấy từ hai miền. Một câu hỏi quan trọng là: nếu từng tập thành phần có thể liệt kê được, tập hợp kết quả có còn liệt kê được không? Khái niệm **tính đếm được** giúp trả lời câu hỏi này và cho biết khi nào một phép xây dựng tạo ra tập hữu hạn hoặc đếm được, cũng như khi nào nó có thể tạo ra tập không đếm được.

Bài học này thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây dựng nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Hiểu hợp đếm được, tích hữu hạn và các điều kiện bảo toàn tính đếm được giúp lập luận về kích thước của không gian trạng thái, tập dữ liệu, chuỗi hữu hạn và cấu trúc tổ hợp.

## 1. Tập hữu hạn, đếm được và không đếm được

Hai tập \(A\) và \(B\) có cùng lực lượng nếu tồn tại một song ánh giữa chúng. Với tập vô hạn, ta dùng cách so sánh này để phân biệt các kích thước vô hạn.

Trong bài học này, **tập đếm được** được hiểu theo nghĩa *không quá đếm được*: tập hữu hạn hoặc tập có thể liệt kê thành một dãy vô hạn. Một tập vô hạn có thể đặt tương ứng một-một với \(\mathbb{N}_0=\{0,1,2,\ldots\}\) được gọi là **đếm được vô hạn**.

Một số ví dụ:

- \(\varnothing\) và mọi tập hữu hạn đều đếm được.
- \(\mathbb{N}_0\) là đếm được vô hạn.
- \(\mathbb{Z}\) là đếm được vô hạn, vì có thể liệt kê \(0,1,-1,2,-2,\ldots\).
- \(\mathbb{Q}\) là đếm được vô hạn, dù giữa hai số hữu tỉ bất kỳ luôn có vô số số hữu tỉ khác.
- \(\mathbb{R}\) là không đếm được.

Một tập \(A\) là đếm được khi và chỉ khi có thể xây dựng một đơn ánh từ \(A\) vào \(\mathbb{N}_0\). Với tập đếm được vô hạn, điều này tương đương với việc có một song ánh từ \(\mathbb{N}_0\) đến \(A\). Cách nhìn bằng hàm đơn ánh đặc biệt hữu ích khi chứng minh một tập con hoặc một tập được xây dựng từ các tập đếm được vẫn đếm được.

## 2. Hợp đếm được

Cho một họ tập hợp \((A_i)_{i\in I}\). Hợp của họ tập hợp là:

\[
\bigcup_{i\in I}A_i
=\{x\mid \exists i\in I:\ x\in A_i\}.
\]

Nếu \(I\) là tập đếm được và mỗi \(A_i\) đều đếm được, thì trong toán học thông thường với nguyên lý chọn đếm được, hợp của chúng là đếm được:

\[
\boxed{
I\text{ đếm được},\quad
\forall i\in I,\ A_i\text{ đếm được}
\ \Longrightarrow\
\bigcup_{i\in I}A_i\text{ đếm được}.
}
\]

Kết quả này được gọi là **định lý hợp đếm được**. Trường hợp hợp hữu hạn là hệ quả trực tiếp của nó.

### Ý tưởng chứng minh bằng liệt kê

Giả sử \(I=\mathbb{N}_0\), và với mỗi \(i\), ta đã có một cách liệt kê các phần tử của \(A_i\):

\[
A_i=\{a_{i,0},a_{i,1},a_{i,2},\ldots\}.
\]

Nếu một tập \(A_i\) hữu hạn và không rỗng, ta có thể liệt kê các phần tử của nó rồi lặp lại phần tử đã liệt kê để tạo thành một dãy vô hạn; nếu tập rỗng thì bỏ hàng tương ứng. Ta có thể hình dung các phần tử được sắp thành một bảng:

\[
\begin{array}{cccc}
a_{0,0}&a_{0,1}&a_{0,2}&\cdots\\
a_{1,0}&a_{1,1}&a_{1,2}&\cdots\\
a_{2,0}&a_{2,1}&a_{2,2}&\cdots\\
\vdots&\vdots&\vdots&\ddots
\end{array}
\]

Không thể liệt kê hết hàng thứ nhất rồi mới chuyển sang hàng thứ hai, vì hàng đầu tiên có thể vô hạn. Thay vào đó, ta đi theo các đường chéo có tổng chỉ số không đổi:

~~~text
(0,0)

(1,0) (0,1)

(2,0) (1,1) (0,2)

(3,0) (2,1) (1,2) (0,3)

...
~~~

Mỗi cặp chỉ số \((i,j)\in\mathbb{N}_0\times\mathbb{N}_0\) sẽ xuất hiện sau hữu hạn bước. Khi đọc phần tử \(a_{i,j}\) theo thứ tự này, ta thu được một dãy chứa mọi phần tử của hợp. Một phần tử có thể xuất hiện nhiều lần nếu nó thuộc nhiều tập hoặc xuất hiện nhiều lần trong các phép liệt kê; bỏ các lần lặp không làm mất phần tử nào. Vì vậy hợp là đếm được.

Lập luận này dựa trên việc có thể chọn một phép liệt kê cho mỗi tập \(A_i\). Trong các bài toán rời rạc và khoa học máy tính, các phép liệt kê thường được cho tường minh hoặc được xây dựng từ dữ liệu; khi đó ta có ngay cách liệt kê chung. Trong lý thuyết tập hợp tổng quát, mệnh đề “hợp đếm được của các tập đếm được là đếm được” gắn với nguyên lý chọn đếm được, nên cần hiểu giả thiết nền tảng khi làm việc trong các hệ tiên đề khác nhau.

### Hàm ghép cặp Cantor

Việc liệt kê theo đường chéo cũng cho thấy \(\mathbb{N}_0\times\mathbb{N}_0\) là đếm được. Một cách đánh số các cặp là hàm ghép cặp Cantor:

\[
\pi(i,j)=\frac{(i+j)(i+j+1)}{2}+j.
\]

Hàm này gán một số tự nhiên khác nhau cho mỗi cặp \((i,j)\), và mọi số tự nhiên đều nhận được từ đúng một cặp. Vì thế:

\[
\mathbb{N}_0\times\mathbb{N}_0\sim\mathbb{N}_0.
\]

Nếu mỗi phần tử của hợp được gắn với một cặp chỉ số xuất hiện trong bảng, ta có thể dùng cách đánh số các cặp để sắp xếp toàn bộ các ứng viên theo một dãy.

## 3. Ví dụ: tập số hữu tỉ là đếm được

Mọi số hữu tỉ có thể viết dưới dạng:

\[
\frac{p}{q},\quad p\in\mathbb{Z},\ q\in\mathbb{N},\ q>0.
\]

Với mỗi mẫu số dương \(q\), đặt:

\[
A_q=\left\{\frac{p}{q}\mid p\in\mathbb{Z}\right\}.
\]

Vì \(\mathbb{Z}\) đếm được và ánh xạ \(p\mapsto p/q\) có ảnh đếm được, mỗi \(A_q\) là đếm được. Hơn nữa:

\[
\mathbb{Q}=\bigcup_{q=1}^{\infty}A_q.
\]

Do \(\mathbb{N}\) là tập chỉ số đếm được, định lý hợp đếm được suy ra \(\mathbb{Q}\) đếm được.

Một số hữu tỉ có thể xuất hiện trong nhiều tập \(A_q\), ví dụ \(1/2=2/4\). Việc lặp lại này không ảnh hưởng đến tính đếm được; ta chỉ cần một dãy chứa mọi số hữu tỉ, không cần mỗi số xuất hiện đúng một lần. Nếu muốn liệt kê không lặp, có thể rút gọn phân số và chọn biểu diễn chuẩn.

## 4. Tích Descartes của hai tập đếm được

Với hai tập \(A,B\), tích Descartes là:

\[
A\times B=\{(a,b)\mid a\in A,\ b\in B\}.
\]

Nếu \(A\) và \(B\) đếm được thì \(A\times B\) cũng đếm được.

### Chứng minh bằng hàm ghép cặp

Vì \(A,B\) đếm được, tồn tại các đơn ánh:

\[
f:A\rightarrow\mathbb{N}_0,\qquad
g:B\rightarrow\mathbb{N}_0.
\]

Định nghĩa:

\[
h:A\times B\rightarrow\mathbb{N}_0,
\qquad
h(a,b)=\pi(f(a),g(b)).
\]

Nếu \(h(a_1,b_1)=h(a_2,b_2)\), tính đơn ánh của hàm ghép cặp cho:

\[
f(a_1)=f(a_2),\qquad g(b_1)=g(b_2).
\]

Vì \(f\) và \(g\) đều đơn ánh, suy ra \(a_1=a_2\) và \(b_1=b_2\). Do đó \(h\) đơn ánh. Vậy \(A\times B\) có thể nhúng đơn ánh vào \(\mathbb{N}_0\), nên là tập đếm được.

Nếu một trong hai tập rỗng thì tích Descartes rỗng, kết quả vẫn đúng. Nếu cả hai tập hữu hạn thì tích cũng hữu hạn.

### Ví dụ

Vì \(\mathbb{Z}\) và \(\mathbb{N}_0\) đều đếm được, tập các cặp số nguyên không âm và số nguyên:

\[
\mathbb{N}_0\times\mathbb{Z}
\]

là đếm được. Điều này cho phép liệt kê các cấu hình gồm hai thành phần, chẳng hạn một vị trí và một giá trị số nguyên, hoặc một cặp tọa độ nguyên.

## 5. Tích hữu hạn các tập đếm được

Kết quả cho hai tập có thể mở rộng cho bất kỳ số hữu hạn tập đếm được nào:

\[
\boxed{
A_1,A_2,\ldots,A_k\text{ đếm được}
\Longrightarrow
\prod_{i=1}^{k}A_i\text{ đếm được}.
}
\]

Ở đây:

\[
\prod_{i=1}^{k}A_i
=A_1\times A_2\times\cdots\times A_k
\]

là tập các bộ \(k\) thành phần \((a_1,\ldots,a_k)\), với \(a_i\in A_i\).

### Chứng minh bằng quy nạp theo số thừa số

- **Cơ sở \(k=1\):** tích chỉ là \(A_1\), vốn đếm được.
- **Bước quy nạp:** giả sử \(A_1\times\cdots\times A_k\) đếm được. Vì \(A_{k+1}\) cũng đếm được và tích của hai tập đếm được là đếm được, nên:

\[
(A_1\times\cdots\times A_k)\times A_{k+1}
\]

đếm được. Đây chính là tích \(k+1\) tập.

Theo nguyên lý quy nạp, tích của mọi số hữu hạn tập đếm được là đếm được.

Đặc biệt, nếu \(A\) đếm được thì mọi lũy thừa hữu hạn:

\[
A^k=\underbrace{A\times A\times\cdots\times A}_{k\text{ lần}}
\]

đều đếm được. Nếu \(A\) hữu hạn với \(|A|=n\), ta có \(|A^k|=n^k\). Nếu \(A\) đếm được vô hạn, \(A^k\) vẫn đếm được vô hạn khi \(k\geq1\).

## 6. Các phép xây dựng bảo toàn tính đếm được

Từ định lý hợp đếm được và tích hữu hạn, ta có một số quy tắc thường dùng.

### Tập con của tập đếm được

Nếu \(A\) đếm được và \(B\subseteq A\), thì \(B\) đếm được.

Lý do: một đơn ánh từ \(A\) vào \(\mathbb{N}_0\), khi hạn chế trên \(B\), vẫn là đơn ánh. Vì vậy \(B\) cũng có thể nhúng vào tập số tự nhiên.

Ví dụ, tập các số nguyên chẵn:

\[
2\mathbb{Z}=\{2n\mid n\in\mathbb{Z}\}
\]

là tập con của \(\mathbb{Z}\), nên đếm được.

### Ảnh của tập đếm được qua một hàm

Nếu \(A\) đếm được và \(f:A\rightarrow B\) là một hàm, thì ảnh:

\[
f(A)=\{f(a)\mid a\in A\}
\]

đếm được. Nếu liệt kê \(A\) thành \(a_0,a_1,\ldots\), ta có dãy \(f(a_0),f(a_1),\ldots\) chứa mọi phần tử của ảnh. Một số giá trị có thể lặp lại, nhưng ảnh vẫn là đếm được.

Ví dụ, \(\{n^2\mid n\in\mathbb{N}_0\}\), tập các số chính phương, là ảnh của \(\mathbb{N}_0\) qua hàm \(f(n)=n^2\), nên đếm được.

### Hợp hữu hạn và hợp đếm được

Nếu \(A_1,\ldots,A_k\) đều đếm được thì:

\[
A_1\cup\cdots\cup A_k
\]

đếm được. Tổng quát hơn, nếu có một họ tập đếm được được đánh chỉ số bởi một tập đếm được, hợp của cả họ vẫn đếm được theo định lý hợp đếm được.

Ví dụ, tập các số nguyên là hợp của tập số nguyên không âm và tập số nguyên âm; cả hai tập thành phần đều đếm được.

### Tập các dãy hữu hạn trên bảng chữ cái đếm được

Cho bảng chữ cái \(A\) đếm được. Tập các chuỗi có đúng \(k\) ký tự là \(A^k\), nên đếm được với mỗi \(k\) hữu hạn. Tập tất cả chuỗi hữu hạn:

\[
A^*=\bigcup_{k=0}^{\infty}A^k
\]

là hợp đếm được của các tập đếm được, do đó cũng đếm được.

Đây là kết quả quan trọng trong khoa học máy tính: nếu bảng chữ cái đếm được, tập tất cả chương trình hoặc chuỗi ký hiệu có độ dài hữu hạn được xây dựng từ bảng chữ cái đó là đếm được, miễn là cú pháp chỉ chọn một tập con của các chuỗi hữu hạn.

## 7. Phân biệt tích hữu hạn và tích vô hạn

Không được suy rộng kết quả tích hữu hạn sang tích vô hạn một cách tự động. Tích đếm được vô hạn các tập có thể không đếm được.

Ví dụ:

\[
\{0,1\}^{\mathbb{N}}
\]

là tập tất cả các dãy vô hạn chỉ gồm \(0\) và \(1\). Tập này không đếm được.

### Chứng minh bằng lập luận đường chéo Cantor

Giả sử ngược lại rằng mọi dãy nhị phân vô hạn đều có thể liệt kê:

\[
s_0,s_1,s_2,\ldots
\]

trong đó \(s_i(j)\) là bit ở vị trí \(j\) của dãy thứ \(i\). Xây dựng dãy \(t\) bằng cách đổi bit trên đường chéo:

\[
t(i)=1-s_i(i).
\]

Với mỗi \(i\), dãy \(t\) khác \(s_i\) tại ít nhất vị trí \(i\). Vì thế \(t\) không trùng với bất kỳ dãy nào trong danh sách, mâu thuẫn với giả thiết đã liệt kê hết. Do đó \(\{0,1\}^{\mathbb{N}}\) không đếm được.

Sự khác biệt là:

- Tích hữu hạn \(A_1\times\cdots\times A_k\) chỉ tạo bộ có số thành phần cố định và hữu hạn.
- Tích vô hạn \(\prod_{i=0}^{\infty}A_i\) tạo các dãy có vô hạn tọa độ; số lượng có thể vượt quá đếm được.

## 8. Một số phép xây dựng không bảo toàn tính đếm được

Các quy tắc ở trên cần được áp dụng đúng điều kiện. Không phải mọi thao tác trên tập đếm được đều cho kết quả đếm được.

### Tập lũy thừa

Nếu \(A\) là tập đếm được vô hạn thì tập lũy thừa \(\mathcal{P}(A)\), gồm tất cả tập con của \(A\), là không đếm được. Theo định lý Cantor, không có song ánh từ \(A\) đến \(\mathcal{P}(A)\); mạnh hơn, không có toàn ánh từ \(A\) lên tập lũy thừa của nó.

Với \(A=\mathbb{N}_0\), mỗi tập con tương ứng với một dãy nhị phân vô hạn chỉ ra phần tử nào được chọn. Vì tập các dãy nhị phân vô hạn không đếm được, \(\mathcal{P}(\mathbb{N}_0)\) cũng không đếm được.

### Hợp không đếm được các tập đếm được

Nếu tập chỉ số không đếm được, kết luận của định lý hợp đếm được không áp dụng. Ví dụ:

\[
\mathbb{R}=\bigcup_{x\in\mathbb{R}}\{x\}.
\]

Mỗi tập đơn phần tử \(\{x\}\) là hữu hạn, nhưng hợp được đánh chỉ số bởi \(\mathbb{R}\) là không đếm được.

Vì vậy, cần kiểm tra cả hai điều kiện: tập chỉ số phải đếm được và mỗi tập thành phần phải đếm được.

## 9. Ứng dụng trong khoa học máy tính

### Không gian trạng thái hữu hạn hoặc đếm được

Một trạng thái chương trình có thể được mô tả bằng một bộ gồm giá trị của các biến. Nếu mỗi biến nhận giá trị từ một tập đếm được và số biến là hữu hạn, không gian các bộ trạng thái là tích hữu hạn của các tập đếm được, nên đếm được.

Ví dụ, chương trình có ba biến nguyên \(x,y,z\) có không gian giá trị:

\[
\mathbb{Z}\times\mathbb{Z}\times\mathbb{Z},
\]

đếm được. Một tập trạng thái hợp lệ được xác định bằng điều kiện trên bộ ba là tập con của không gian này, do đó vẫn đếm được.

Nếu chương trình có một biến nhận giá trị là dãy nhị phân vô hạn tùy ý, miền giá trị của biến đó có thể không đếm được. Khi đó không gian trạng thái có thể không còn đếm được.

### Tập chương trình và chuỗi hữu hạn

Với một bảng chữ cái ký hiệu đếm được, tập các chuỗi hữu hạn là hợp đếm được của các tập chuỗi có độ dài \(0,1,2,\ldots\). Tập chương trình hợp lệ là tập con của tập chuỗi đó, nên cũng đếm được. Kết quả này cho phép nói rằng có thể liệt kê tất cả chương trình hữu hạn về mặt cú pháp, dù việc liệt kê không có nghĩa là ta có thể quyết định mọi thuộc tính của chúng.

### Các cặp dữ liệu và cấu trúc hữu hạn

Nếu tập khóa và tập giá trị đều đếm được, tập các cặp khóa–giá trị là đếm được. Tập các bản ghi có số trường cố định và mỗi trường lấy giá trị từ một tập đếm được cũng đếm được. Nếu cho phép bản ghi có độ dài hữu hạn tùy ý, ta lấy hợp đếm được theo độ dài và kết quả vẫn đếm được.

## 10. Bảng tổng hợp các điều kiện bảo toàn

| Phép xây dựng | Giả thiết | Kết quả |
|---|---|---|
| Lấy tập con \(B\subseteq A\) | \(A\) đếm được | \(B\) đếm được |
| Lấy ảnh \(f(A)\) | \(A\) đếm được | \(f(A)\) đếm được |
| Hợp hữu hạn | Mỗi tập thành phần đếm được | Hợp đếm được |
| Hợp đếm được | Tập chỉ số và từng tập thành phần đều đếm được | Hợp đếm được |
| Tích hai tập | Cả hai tập đếm được | Tích đếm được |
| Tích hữu hạn | Mỗi thừa số đếm được, số thừa số hữu hạn | Tích đếm được |
| Tập chuỗi hữu hạn \(A^*\) | \(A\) đếm được | \(A^*\) đếm được |
| Tập lũy thừa \(\mathcal{P}(A)\) | \(A\) đếm được vô hạn | \(\mathcal{P}(A)\) không đếm được |
| Tích vô hạn \(\{0,1\}^{\mathbb{N}}\) | Mỗi tọa độ có hai giá trị | Không đếm được |

Khi sử dụng bảng, hãy đọc đầy đủ cột giả thiết. Chẳng hạn, “hợp các tập đếm được là đếm được” chỉ đúng trong kết quả đang xét khi có không quá đếm được tập thành phần; không đúng với một họ được đánh chỉ số bởi toàn bộ số thực.

## 11. Quy trình chứng minh một tập là đếm được

Khi gặp một tập được định nghĩa bằng phép xây dựng, có thể chọn một trong các cách sau:

1. **Tìm phép liệt kê:** mô tả một dãy chứa mọi phần tử của tập.
2. **Tìm đơn ánh vào \(\mathbb{N}_0\):** gán cho mỗi phần tử một mã số tự nhiên khác nhau.
3. **Dùng tính đóng:** biểu diễn tập như tập con, ảnh, hợp đếm được hoặc tích hữu hạn của những tập đã biết là đếm được.
4. **Dùng quy nạp:** với tích hữu hạn, quy nạp theo số thừa số; với chuỗi hữu hạn, xét theo độ dài.
5. **Kiểm tra giả thiết:** xác nhận tập chỉ số đếm được, số thừa số hữu hạn và mọi miền thành phần đều đếm được.

Nếu muốn chứng minh một tập không đếm được, có thể tìm một tập con đã biết là không đếm được hoặc dùng lập luận đường chéo để chỉ ra rằng không một danh sách đếm được nào chứa hết các phần tử.

## 12. Bài tập tự kiểm tra

**Bài 1.** Giải thích vì sao \(\mathbb{Z}\) là đếm được bằng cách viết ra một phép liệt kê.

**Bài 2.** Cho \(A\) và \(B\) đếm được. Hãy nêu cách xây dựng đơn ánh từ \(A\times B\) vào \(\mathbb{N}_0\).

**Bài 3.** Chứng minh tích \(A_1\times A_2\times A_3\) đếm được nếu cả ba tập đều đếm được.

**Bài 4.** Cho mỗi \(n\in\mathbb{N}_0\), tập \(A_n\) là hữu hạn. Hợp \(\bigcup_{n=0}^{\infty}A_n\) có đếm được không? Nêu lý do.

**Bài 5.** Vì sao tập tất cả chuỗi nhị phân hữu hạn đếm được, trong khi tập tất cả dãy nhị phân vô hạn không đếm được?

**Bài 6.** Tập con của một tập đếm được có luôn đếm được không? Hãy giải thích bằng tính đơn ánh.

### Đáp án gợi ý

1. Liệt kê \(0,1,-1,2,-2,3,-3,\ldots\). Mỗi số nguyên xuất hiện sau hữu hạn vị trí.
2. Chọn đơn ánh \(f:A\to\mathbb{N}_0\) và \(g:B\to\mathbb{N}_0\). Dùng \(h(a,b)=\pi(f(a),g(b))\), với \(\pi\) là hàm ghép cặp Cantor. Tính đơn ánh của ba hàm suy ra \(h\) đơn ánh.
3. Trước hết \(A_1\times A_2\) đếm được theo kết quả tích hai tập. Tích của tập này với \(A_3\) tiếp tục đếm được; do đó tích ba tập đếm được.
4. Có, vì tập chỉ số \(\mathbb{N}_0\) đếm được và mỗi \(A_n\) hữu hạn nên đếm được; áp dụng định lý hợp đếm được.
5. Chuỗi hữu hạn có thể nhóm theo độ dài \(n\). Với mỗi độ dài, chỉ có hữu hạn \(2^n\) chuỗi; hợp đếm được theo \(n\) vẫn đếm được. Dãy vô hạn tạo thành tích vô hạn \(\{0,1\}^{\mathbb{N}}\), không đếm được theo lập luận đường chéo Cantor.
6. Có. Hạn chế một đơn ánh từ tập lớn vào \(\mathbb{N}_0\) trên tập con vẫn là đơn ánh, nên tập con cũng đếm được.

## Kết luận

Hợp đếm được của một họ đếm được các tập đếm được vẫn đếm được, và tích của một số hữu hạn tập đếm được cũng đếm được. Các kết quả này kéo theo những quy tắc bảo toàn quan trọng: tập con, ảnh của hàm, hợp đếm được, tích hữu hạn và tập các chuỗi hữu hạn trên bảng chữ cái đếm được đều đếm được. Tuy nhiên, hợp được đánh chỉ số bởi một tập không đếm được, tập lũy thừa của tập đếm được vô hạn và tích vô hạn có thể không đếm được. Kiểm tra đúng miền chỉ số, số thừa số và loại phép xây dựng là bước thiết yếu khi lập luận về lực lượng của một tập.