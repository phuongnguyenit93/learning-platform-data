# Tập vô hạn đếm được và cách xây dựng phép liệt kê

Một tập có thể chứa vô hạn phần tử nhưng vẫn có thể được sắp thành một danh sách theo thứ tự: phần tử thứ nhất, thứ hai, thứ ba và cứ tiếp tục như vậy, sao cho không bỏ sót phần tử nào. Những tập như thế được gọi là **vô hạn đếm được**. Khái niệm này cho thấy “vô hạn” không phải lúc nào cũng có cùng kích thước: tập số tự nhiên, tập số nguyên và tập số hữu tỉ đều vô hạn đếm được, trong khi tập số thực thì không.

Trong toán rời rạc và khoa học máy tính, phép liệt kê giúp mô tả cách duyệt không gian trạng thái, sinh cấu hình, tổ chức tìm kiếm và phân tích kích thước dữ liệu. Tuy nhiên, cần phân biệt khả năng liệt kê về mặt toán học với khả năng xây dựng một thuật toán hữu hạn để sinh phần tử. Một tập có thể đếm được mà chưa chắc có một chương trình hiệu quả để liệt kê theo cách ta mong muốn.

## 1. Hữu hạn, vô hạn và vô hạn đếm được

### 1.1. Tập hữu hạn

Một tập \(A\) là hữu hạn nếu nó có đúng \(n\) phần tử với một số tự nhiên \(n\) nào đó. Ta ký hiệu số phần tử của tập hữu hạn là \(|A|=n\).

Ví dụ:

\[
A=\{2,4,6,8\},\qquad |A|=4.
\]

Tập rỗng \(\varnothing\) là tập hữu hạn có 0 phần tử.

### 1.2. Tập vô hạn

Một tập không hữu hạn được gọi là vô hạn. Ví dụ:

\[
\mathbb{N}=\{0,1,2,3,\ldots\}
\]

là tập vô hạn vì với mọi số tự nhiên \(n\), số \(n+1\) vẫn là số tự nhiên và lớn hơn \(n\). Không có phần tử cuối cùng trong dãy này.

Trong bài học này, dùng quy ước:

\[
\mathbb{N}=\{0,1,2,3,\ldots\},\qquad
\mathbb{N}^{+}=\{1,2,3,\ldots\}.
\]

Một số tài liệu ký hiệu \(\mathbb{N}\) bắt đầu từ 1. Cần kiểm tra quy ước trước khi xây dựng song ánh hoặc viết phép liệt kê.

### 1.3. Tập vô hạn đếm được

Một tập \(A\) được gọi là **vô hạn đếm được** (countably infinite) nếu tồn tại một song ánh:

\[
f:\mathbb{N}\rightarrow A.
\]

Điều này có nghĩa là ta có thể ghép mỗi số tự nhiên với đúng một phần tử của \(A\), và mỗi phần tử của \(A\) được ghép với đúng một số tự nhiên.

Tương đương, ta có thể viết các phần tử của \(A\) thành một dãy:

\[
a_0,a_1,a_2,\ldots
\]

sao cho:

- Mỗi \(a_n\) thuộc \(A\).
- Mọi phần tử của \(A\) xuất hiện trong dãy.
- Không có phần tử nào xuất hiện lặp lại nếu dãy được xây dựng theo dạng song ánh.

Ví dụ, \(\mathbb{N}\) là vô hạn đếm được vì ánh xạ đồng nhất \(f(n)=n\) là song ánh từ \(\mathbb{N}\) đến chính nó.

### 1.4. Thuật ngữ “đếm được” có thể bao gồm tập hữu hạn

Trong nhiều tài liệu, **đếm được** (countable) được dùng theo nghĩa rộng: tập hữu hạn hoặc vô hạn đếm được. Theo cách dùng này:

- Tập hữu hạn là đếm được.
- Tập vô hạn đếm được là đếm được nhưng không hữu hạn.
- Tập không đếm được (uncountable) là tập không hữu hạn và không thể ghép song ánh với \(\mathbb{N}\).

Trong bài học, cụm “vô hạn đếm được” luôn chỉ trường hợp vô hạn có thể liệt kê bằng các chỉ số tự nhiên.

## 2. Phép liệt kê và song ánh

### 2.1. Liệt kê không bỏ sót

Một phép liệt kê của tập \(A\) là cách tạo ra một dãy các phần tử sao cho mọi phần tử của \(A\) đều xuất hiện ở một vị trí hữu hạn nào đó.

Nếu dãy không lặp phần tử:

\[
A=\{a_0,a_1,a_2,\ldots\},
\]

thì nó xác định một song ánh giữa \(\mathbb{N}\) và \(A\).

Nếu dãy cho phép lặp, ta có thể mô tả bằng một toàn ánh:

\[
g:\mathbb{N}\rightarrow A.
\]

Với một tập vô hạn, nếu mỗi phần tử xuất hiện ít nhất một lần trong dãy thì ta có thể bỏ những lần xuất hiện lặp để thu được một phép liệt kê không lặp. Vì vậy, với tập vô hạn, hai cách mô tả “có một toàn ánh từ \(\mathbb{N}\)” và “có một song ánh với \(\mathbb{N}\)” dẫn đến cùng khái niệm vô hạn đếm được.

### 2.2. Vì sao phải xuất hiện ở một vị trí hữu hạn?

Một phép liệt kê phải cho biết mỗi phần tử nằm ở một chỉ số \(n\in\mathbb{N}\) cụ thể. Không thể nói một phần tử chỉ xuất hiện “sau vô hạn bước”, vì không có chỉ số tự nhiên nào biểu diễn vị trí đó.

Ví dụ, dãy:

\[
0,2,4,6,8,\ldots
\]

liệt kê tất cả số tự nhiên chẵn không âm. Mỗi số chẵn \(2k\) xuất hiện ở vị trí \(k\), là một chỉ số hữu hạn.

### 2.3. Tập vô hạn đếm được có thể có phần tử lớn tùy ý

Một tập vô hạn đếm được không nhất thiết có một thứ tự tự nhiên đi kèm hoặc có một quy luật số học đơn giản. Nếu tập có một quan hệ thứ tự được xác định, nó cũng không nhất thiết có phần tử nhỏ nhất theo quan hệ đó. Điều quan trọng đối với tính đếm được là tồn tại cách ghép các phần tử của tập với các chỉ số tự nhiên.

Ví dụ, tập:

\[
S=\{2^n\mid n\in\mathbb{N}\}
=\{1,2,4,8,16,\ldots\}
\]

là vô hạn đếm được qua ánh xạ \(f(n)=2^n\). Các phần tử tăng rất nhanh, nhưng mỗi phần tử vẫn có một chỉ số tự nhiên xác định.

## 3. Liệt kê các số nguyên

Tập số nguyên:

\[
\mathbb{Z}=\{\ldots,-3,-2,-1,0,1,2,3,\ldots\}
\]

không thể liệt kê theo thứ tự tăng dần bắt đầu từ một phần tử nhỏ nhất, vì không có số nguyên nhỏ nhất. Tuy vậy, ta có thể xen kẽ số không âm và số âm:

\[
0,1,-1,2,-2,3,-3,\ldots
\]

Định nghĩa ánh xạ \(f:\mathbb{N}\rightarrow\mathbb{Z}\):

\[
f(n)=
\begin{cases}
0,&n=0,\\
\frac{n+1}{2},&n\text{ lẻ},\\
-\frac{n}{2},&n>0\text{ chẵn}.
\end{cases}
\]

Một vài giá trị đầu:

| \(n\) | \(f(n)\) |
|---:|---:|
| 0 | 0 |
| 1 | 1 |
| 2 | -1 |
| 3 | 2 |
| 4 | -2 |
| 5 | 3 |
| 6 | -3 |

Mỗi số nguyên không âm \(k\) xuất hiện tại chỉ số \(2k-1\) nếu \(k>0\), còn 0 ở chỉ số 0. Mỗi số nguyên âm \(-k\), với \(k>0\), xuất hiện tại chỉ số \(2k\). Do đó mọi số nguyên đều xuất hiện đúng một lần.

Ta đã xây dựng một song ánh từ \(\mathbb{N}\) đến \(\mathbb{Z}\), nên:

\[
|\mathbb{Z}|=|\mathbb{N}|.
\]

Đẳng thức này nói hai tập có cùng lực lượng, dù \(\mathbb{N}\) là tập con thực sự của \(\mathbb{Z}\). Với tập vô hạn, một tập con thực sự vẫn có thể có cùng lực lượng với tập ban đầu.

## 4. Liệt kê các cặp số tự nhiên

### 4.1. Vì sao không thể liệt kê theo từng hàng mãi mãi?

Xét tích Descartes:

\[
\mathbb{N}\times\mathbb{N}
=\{(a,b)\mid a,b\in\mathbb{N}\}.
\]

Có thể hình dung các cặp số như một bảng vô hạn:

| \(a\backslash b\) | 0 | 1 | 2 | 3 | ... |
|---|---|---|---|---|---|
| 0 | (0,0) | (0,1) | (0,2) | (0,3) | ... |
| 1 | (1,0) | (1,1) | (1,2) | (1,3) | ... |
| 2 | (2,0) | (2,1) | (2,2) | (2,3) | ... |
| 3 | (3,0) | (3,1) | (3,2) | (3,3) | ... |
| ... | ... | ... | ... | ... | ... |

Nếu liệt kê hết hàng 0 trước, ta sẽ không bao giờ chuyển sang hàng 1 vì hàng 0 có vô hạn phần tử. Cách khắc phục là đi theo các đường chéo có tổng tọa độ cố định.

### 4.2. Liệt kê theo đường chéo

Ta lần lượt liệt kê các cặp có tổng tọa độ:

\[
a+b=0,\;1,\;2,\;3,\ldots
\]

Dãy bắt đầu:

\[
(0,0),
(0,1),(1,0),
(0,2),(1,1),(2,0),
\]

\[
(0,3),(1,2),(2,1),(3,0),\ldots
\]

Với mỗi cặp \((a,b)\), tổng \(a+b\) là một số tự nhiên hữu hạn. Vì vậy, cặp đó nằm trên một đường chéo hữu hạn và sẽ được liệt kê sau hữu hạn bước.

Mỗi cặp xuất hiện đúng một lần vì tổng \(a+b\) xác định duy nhất đường chéo, còn vị trí trên đường chéo xác định \(a\) và \(b\). Do đó \(\mathbb{N}\times\mathbb{N}\) vô hạn đếm được.

### 4.3. Công thức ghép cặp

Có thể xây dựng song ánh từ \(\mathbb{N}\times\mathbb{N}\) đến \(\mathbb{N}\) bằng cách đánh chỉ số các đường chéo.

Đặt \(s=a+b\). Trước đường chéo thứ \(s\) có:

\[
0+1+\cdots+s-1=\frac{s(s+1)}{2}
\]

cặp. Trong đường chéo \(s\), nếu đi theo thứ tự \((0,s),(1,s-1),\ldots,(s,0)\), vị trí của \((a,b)\) là \(a\). Vì vậy chỉ số của cặp là:

\[
\pi(a,b)=\frac{(a+b)(a+b+1)}{2}+a.
\]

Đây là một hàm ghép cặp (pairing function). Mỗi cặp số tự nhiên có một chỉ số tự nhiên duy nhất.

## 5. Liệt kê các số hữu tỉ

### 5.1. Số hữu tỉ là thương của hai số nguyên

Tập số hữu tỉ:

\[
\mathbb{Q}=
\left\{\frac{p}{q}\mid p\in\mathbb{Z},\;q\in\mathbb{Z},\;q\ne0\right\}.
\]

Mỗi số hữu tỉ có thể được biểu diễn bằng một phân số. Tuy nhiên, một số có nhiều cách biểu diễn:

\[
\frac12=\frac24=\frac36=\cdots.
\]

Nếu liệt kê mọi cặp tử số và mẫu số mà không xử lý trùng lặp, cùng một số hữu tỉ sẽ xuất hiện nhiều lần.

### 5.2. Dùng phân số tối giản

Với số hữu tỉ dương, ta có thể chọn biểu diễn tối giản:

\[
\frac{p}{q},\qquad p,q\in\mathbb{N}^{+},\quad
\gcd(p,q)=1.
\]

Điều kiện \(\gcd(p,q)=1\) bảo đảm tử số và mẫu số không có ước chung lớn hơn 1. Mỗi số hữu tỉ dương có đúng một biểu diễn tối giản với mẫu số dương.

Ta liệt kê các cặp \((p,q)\) theo đường chéo \(p+q=s\), chỉ giữ các cặp nguyên tố cùng nhau:

\[
\begin{aligned}
s=2 &: \quad \frac11,\\
s=3 &: \quad \frac12,\frac21,\\
s=4 &: \quad \frac13,\frac31,\\
s=5 &: \quad \frac14,\frac23,\frac32,\frac41,\\
s=6 &: \quad \frac15,\frac51,\\
&\quad\ldots
\end{aligned}
\]

Các phân số \(2/2\), \(2/4\), \(3/3\) không xuất hiện vì chúng không tối giản.

Mọi cặp số nguyên dương \((p,q)\) có tổng hữu hạn, nên nó thuộc một đường chéo hữu hạn. Nếu \(\gcd(p,q)=1\), phân số tương ứng sẽ được liệt kê. Vì mọi số hữu tỉ dương có biểu diễn tối giản, phép liệt kê này không bỏ sót số nào và cũng không lặp số.

### 5.3. Liệt kê tất cả số hữu tỉ

Sau khi liệt kê số hữu tỉ dương, ta có thể thêm 0 và xen kẽ mỗi số dương với số đối của nó:

\[
0,\;1,\;-1,\;\frac12,\;-\frac12,\;2,\;-2,\;
\frac13,\;-\frac13,\ldots
\]

Thứ tự cụ thể có thể khác; điều quan trọng là mọi số hữu tỉ dương xuất hiện, mọi số đối của chúng xuất hiện, và 0 xuất hiện đúng một lần.

Do đó tồn tại một phép liệt kê không lặp của \(\mathbb{Q}\), suy ra:

\[
|\mathbb{Q}|=|\mathbb{N}|.
\]

Vậy tập số hữu tỉ là vô hạn đếm được, dù giữa hai số hữu tỉ khác nhau luôn có một số hữu tỉ khác.

### 5.4. Mật độ không đồng nghĩa với không đếm được

Tính chất “giữa hai số khác nhau luôn có một số khác” là tính **trù mật** của thứ tự trên \(\mathbb{Q}\). Nó không làm tập số hữu tỉ trở thành không đếm được.

Đếm được nói về khả năng ghép các phần tử với chỉ số tự nhiên, còn trù mật nói về vị trí tương đối giữa các phần tử theo thứ tự. Đây là hai thuộc tính khác nhau.

## 6. Những quy tắc xây dựng tập đếm được

Các kết quả sau rất hữu ích khi chứng minh một tập mới là đếm được.

### 6.1. Tập con của một tập đếm được

Mọi tập con của một tập đếm được cũng đếm được hoặc hữu hạn.

Nếu \(A\) có phép liệt kê \(a_0,a_1,\ldots\), ta duyệt dãy này và chỉ giữ lại những phần tử thuộc tập con \(B\subseteq A\). Nếu \(B\) vô hạn, quá trình lọc tạo ra một phép liệt kê của \(B\). Nếu \(B\) hữu hạn, ta thu được một danh sách hữu hạn.

Ví dụ, tập số chính phương:

\[
S=\{0,1,4,9,16,\ldots\}
\]

là tập con của \(\mathbb{N}\), nên đếm được. Có thể liệt kê trực tiếp bằng \(n\mapsto n^2\).

### 6.2. Hợp của hữu hạn tập đếm được

Nếu \(A_1,\ldots,A_k\) đều đếm được, thì hợp:

\[
A_1\cup A_2\cup\cdots\cup A_k
\]

cũng đếm được. Ta lần lượt liệt kê từng tập; nếu có phần tử lặp giữa các tập, có thể bỏ lần xuất hiện sau.

Ví dụ:

\[
\mathbb{Z}=\mathbb{N}\cup(-\mathbb{N}^{+})
\]

là hợp của hai tập đếm được.

### 6.3. Hợp đếm được của các tập đếm được

Một kết quả mạnh hơn: nếu mỗi tập \(A_i\) đếm được, với \(i\in\mathbb{N}\), thì:

\[
\bigcup_{i\in\mathbb{N}}A_i
\]

cũng đếm được.

Giả sử mỗi tập \(A_i\) có một phép liệt kê \(a_{i,0},a_{i,1},\ldots\). Ta có thể sắp các cặp chỉ số \((i,j)\) theo đường chéo như phần tích \(\mathbb{N}\times\mathbb{N}\), rồi xuất phần tử \(a_{i,j}\). Vì mọi cặp chỉ số xuất hiện ở một vị trí hữu hạn, mọi phần tử thuộc hợp đều được gặp. Nếu phần tử lặp, bỏ các lần lặp sau.

Đây là lý do hợp đếm được của các tập đếm được vẫn đếm được. Kết quả này thường được dùng khi chia một tập thành các nhóm theo độ dài, kích thước hoặc một chỉ số tự nhiên.

### 6.4. Tích Descartes của hai tập đếm được

Nếu \(A\) và \(B\) đếm được, thì \(A\times B\) đếm được. Thật vậy, có thể mã hóa mỗi phần tử của \(A\) và \(B\) bằng một chỉ số tự nhiên, rồi dùng hàm ghép cặp để mã hóa cặp chỉ số thành một số tự nhiên.

Lặp lại lập luận này, tích hữu hạn:

\[
A_1\times A_2\times\cdots\times A_k
\]

của các tập đếm được cũng đếm được.

### 6.5. Tập chuỗi hữu hạn trên bảng chữ cái hữu hạn

Cho bảng chữ cái hữu hạn \(\Sigma\). Gọi \(\Sigma^n\) là tập các chuỗi có độ dài \(n\), và \(\Sigma^*\) là tập mọi chuỗi hữu hạn, kể cả chuỗi rỗng:

\[
\Sigma^*=\bigcup_{n=0}^{\infty}\Sigma^n.
\]

Với mỗi \(n\), tập \(\Sigma^n\) là hữu hạn vì bảng chữ cái hữu hạn. \(\Sigma^*\) là hợp đếm được của các tập hữu hạn, nên đếm được.

Đây là nền tảng toán học cho việc liệt kê chuỗi, tên biến, biểu thức cú pháp và đầu vào hữu hạn của một chương trình.

## 7. Tập không đếm được: đối chiếu với số thực

### 7.1. Tập số thực không thể liệt kê

Tập số thực \(\mathbb{R}\) không đếm được. Một kết quả quan trọng hơn là khoảng \((0,1)\) cũng không đếm được.

Ý tưởng chứng minh Cantor là giả sử có một danh sách chứa tất cả số thực trong khoảng, rồi xây dựng một số thực mới khác mọi phần tử trong danh sách ở ít nhất một chữ số.

Để tránh sự nhập nhằng của biểu diễn thập phân như \(0.5000\ldots=0.4999\ldots\), có thể chứng minh trước rằng tập tất cả dãy nhị phân vô hạn không đếm được.

### 7.2. Lập luận đường chéo Cantor cho dãy nhị phân

Giả sử mọi dãy vô hạn gồm các chữ số 0 và 1 có thể được liệt kê:

\[
\begin{aligned}
s_0&=(s_{00},s_{01},s_{02},\ldots),\\
s_1&=(s_{10},s_{11},s_{12},\ldots),\\
s_2&=(s_{20},s_{21},s_{22},\ldots),\\
&\vdots
\end{aligned}
\]

Ta xây dựng dãy \(t=(t_0,t_1,t_2,\ldots)\) bằng cách đổi chữ số trên đường chéo:

\[
t_n=1-s_{nn}.
\]

Vì \(t_n\ne s_{nn}\), dãy \(t\) khác \(s_n\) ít nhất ở vị trí thứ \(n\). Điều này đúng với mọi \(n\), nên \(t\) không trùng bất kỳ dãy nào trong danh sách.

Ta đã xây dựng một dãy nhị phân vô hạn bị bỏ sót, trái với giả sử danh sách chứa tất cả các dãy. Vì vậy tập các dãy nhị phân vô hạn không đếm được.

### 7.3. Liên hệ dãy nhị phân với một tập con của số thực

Mỗi dãy nhị phân \((b_1,b_2,\ldots)\) xác định một số thực:

\[
x=\sum_{n=1}^{\infty}\frac{2b_n}{3^n},
\qquad b_n\in\{0,1\}.
\]

Đây là biểu diễn trong hệ tam phân chỉ dùng các chữ số 0 và 2. Hai dãy nhị phân khác nhau cho hai số thực khác nhau: tại vị trí đầu tiên khác nhau, chênh lệch ở chữ số đó lớn hơn tổng tối đa của tất cả phần đuôi có thể bù lại.

Do đó có một đơn ánh từ tập dãy nhị phân vô hạn vào đoạn \([0,1]\). Vì tập dãy nhị phân không đếm được, đoạn \([0,1]\), và do đó \(\mathbb{R}\), cũng không đếm được.

Kết quả này cho thấy có nhiều hơn một kích thước vô hạn: \(\mathbb{N}\) và \(\mathbb{Q}\) đếm được, còn \(\mathbb{R}\) không đếm được.

## 8. Phép liệt kê toán học và thuật toán sinh phần tử

### 8.1. Phép liệt kê có tính toán được

Trong toán học, nói một tập đếm được chỉ khẳng định tồn tại một song ánh với \(\mathbb{N}\), hoặc một dãy bao phủ tập đó. Điều này tự nó không bảo đảm ta có một chương trình hữu hạn, hiệu quả để tính phần tử thứ \(n\).

Một **phép liệt kê hiệu quả** cần có một thủ tục tính được phần tử tiếp theo sau hữu hạn bước. Trong khoa học máy tính, đây là khác biệt quan trọng giữa:

- Tồn tại một cách đánh số về mặt toán học.
- Có thuật toán cụ thể để sinh phần tử theo chỉ số.
- Có thuật toán hiệu quả với thời gian và bộ nhớ chấp nhận được.

Ba điều kiện này không đồng nghĩa.

### 8.2. Sinh số nguyên theo thứ tự xen kẽ

Một bộ sinh số nguyên đơn giản:

    def integers():
        yield 0
        n = 1
        while True:
            yield n
            yield -n
            n += 1

Dãy được sinh là:

    0, 1, -1, 2, -2, 3, -3, ...

Mỗi số nguyên xuất hiện đúng một lần. Bộ sinh là vô hạn, nhưng tại mỗi thời điểm chỉ cần lưu một biến đếm và giá trị hiện tại.

### 8.3. Sinh số hữu tỉ dương bằng phân số tối giản

Có thể sinh số hữu tỉ dương theo tổng tử số và mẫu số. Dùng Fraction để chuẩn hóa phân số và gcd để giữ các cặp nguyên tố cùng nhau:

    from fractions import Fraction
    from math import gcd

    def positive_rationals():
        total = 2
        while True:
            for numerator in range(1, total):
                denominator = total - numerator
                if gcd(numerator, denominator) == 1:
                    yield Fraction(numerator, denominator)
            total += 1

Mỗi phân số dương tối giản \(p/q\) xuất hiện khi total = p + q. Vì mỗi số hữu tỉ dương có đúng một dạng tối giản với mẫu dương, bộ sinh không bỏ sót và không lặp giá trị.

Để sinh toàn bộ số hữu tỉ, có thể xuất 0 trước rồi xen kẽ mỗi số dương với số đối:

    def rationals():
        yield Fraction(0, 1)
        for value in positive_rationals():
            yield value
            yield -value

Đây là bộ sinh vô hạn. Không có một lần gọi nào trả về “toàn bộ” \(\mathbb{Q}\); mỗi lần lặp chỉ lấy thêm một phần tử.

### 8.4. Liệt kê theo đường chéo để tránh mắc kẹt

Một nguyên tắc quan trọng trong thiết kế phép liệt kê là không để một nhóm vô hạn chiếm toàn bộ thời gian trước khi chuyển sang nhóm tiếp theo.

Nếu duyệt hết một hàng vô hạn trước khi chuyển hàng, các hàng sau không bao giờ được xét. Duyệt theo đường chéo bảo đảm mỗi cặp chỉ số có tổng hữu hạn được gặp sau hữu hạn bước.

Ý tưởng này xuất hiện trong:

- Sinh mọi cặp tham số.
- Duyệt các cấu hình có nhiều chiều.
- Tìm kiếm công bằng (fair search) trong nhiều nhánh sinh vô hạn.
- Duyệt các cặp chương trình, công thức hoặc trạng thái được mã hóa bằng số tự nhiên.

## 9. Ứng dụng trong khoa học máy tính

### 9.1. Không gian trạng thái đếm được

Nếu trạng thái của một hệ thống được mô tả bằng một số hữu hạn thành phần lấy từ các tập đếm được, tập trạng thái có thể được mã hóa bằng một tập chỉ số tự nhiên.

Ví dụ, trạng thái gồm một cặp số nguyên \((a,b)\) thuộc \(\mathbb{Z}\times\mathbb{Z}\) là đếm được vì \(\mathbb{Z}\) đếm được và tích của hai tập đếm được cũng đếm được.

Việc mã hóa trạng thái bằng chỉ số hữu ích khi xây dựng thuật toán duyệt, lưu trữ, tìm kiếm hoặc chứng minh rằng mọi trạng thái sẽ được xét ở một bước hữu hạn.

### 9.2. Chuỗi hữu hạn và dữ liệu tuần tự

Với bảng chữ cái hữu hạn, tập tất cả chuỗi hữu hạn là đếm được. Điều này bao gồm:

- Tên biến và định danh hữu hạn.
- Chuỗi lệnh trong một ngôn ngữ lập trình.
- Thông điệp có độ dài hữu hạn trên một bảng ký tự.
- Các cấu hình văn bản hoặc giao thức được mã hóa thành chuỗi hữu hạn.

Về mặt lý thuyết, có thể liệt kê mọi chuỗi theo độ dài tăng dần, rồi theo thứ tự từ điển trong từng độ dài. Mỗi chuỗi hữu hạn sẽ xuất hiện sau hữu hạn bước.

### 9.3. Tìm kiếm công bằng trong không gian vô hạn

Một thuật toán tìm kiếm có nhiều nhánh, mỗi nhánh có thể sinh vô hạn ứng viên. Nếu thuật toán đi sâu mãi trong nhánh đầu tiên, nó có thể không bao giờ kiểm tra nghiệm nằm ở nhánh thứ hai.

Duyệt theo tầng hoặc theo đường chéo phân bổ lượt kiểm tra cho các nhánh. Nếu một nghiệm nằm ở một vị trí hữu hạn trong phép liệt kê, chiến lược công bằng sẽ gặp nghiệm đó sau hữu hạn bước, với điều kiện mỗi bước xử lý từng ứng viên kết thúc.

Đây là ý tưởng cơ bản của tìm kiếm theo chiều rộng trên cây có phân nhánh hữu hạn và các chiến lược dovetailing trong tính toán.

### 9.4. Không gian đầu vào hữu hạn của chương trình

Với bảng chữ cái hữu hạn và đầu vào là chuỗi có độ dài hữu hạn, mọi đầu vào có thể được liệt kê. Điều này hỗ trợ:

- Kiểm thử vét cạn cho giới hạn độ dài nhỏ.
- Tìm phản ví dụ theo thứ tự kích thước.
- Sinh dữ liệu kiểm thử có hệ thống.
- Đặc tả không gian đầu vào trong mô hình toán học.

Tuy nhiên, một tập đầu vào đếm được có thể vô hạn. Kiểm tra một tiền tố hữu hạn của phép liệt kê không chứng minh chương trình đúng với mọi đầu vào.

## 10. Những nhầm lẫn thường gặp

- **Nhầm vô hạn với không đếm được:** tập số tự nhiên, số nguyên và số hữu tỉ đều vô hạn đếm được.
- **Nhầm tập con thực sự với nhỏ hơn về lực lượng:** một tập vô hạn có thể song ánh với tập con thực sự của nó.
- **Duyệt theo hàng vô hạn:** có thể khiến các hàng sau không bao giờ được xét; cần dùng đường chéo hoặc cách sắp xếp công bằng.
- **Liệt kê cặp phân số mà không loại trùng:** \(1/2\), \(2/4\) và \(3/6\) là cùng một số hữu tỉ.
- **Nhầm trù mật với không đếm được:** giữa hai số hữu tỉ luôn có số hữu tỉ khác, nhưng \(\mathbb{Q}\) vẫn đếm được.
- **Cho rằng mọi phép liệt kê toán học đều tính được:** tồn tại song ánh không tự động cung cấp thuật toán hiệu quả.
- **Cho rằng một tiền tố hữu hạn bao phủ tập vô hạn:** mọi phần tử phải xuất hiện tại một chỉ số hữu hạn, nhưng không có tiền tố hữu hạn nào chứa toàn bộ tập vô hạn.
- **Nhầm toàn ánh với song ánh:** một dãy có thể lặp phần tử mà vẫn bao phủ tập; để có song ánh, cần liệt kê không lặp.

## 11. Tự kiểm tra

1. Định nghĩa một tập vô hạn đếm được bằng song ánh.
2. Vì sao dãy \(0,1,-1,2,-2,\ldots\) chứng minh \(\mathbb{Z}\) đếm được?
3. Vì sao duyệt từng hàng của \(\mathbb{N}\times\mathbb{N}\) có thể không bao giờ đến hàng thứ hai?
4. Vai trò của điều kiện \(\gcd(p,q)=1\) khi liệt kê số hữu tỉ dương là gì?
5. Vì sao \(\mathbb{Q}\) trù mật nhưng vẫn đếm được?
6. Nêu một lý do tập chuỗi hữu hạn trên bảng chữ cái hữu hạn là đếm được.
7. Phép liệt kê toán học khác phép liệt kê hiệu quả ở điểm nào?
8. Ý tưởng đường chéo Cantor dùng để chứng minh điều gì?
9. Vì sao duyệt theo đường chéo hữu ích khi tìm kiếm trong nhiều nhánh vô hạn?

**Gợi ý trả lời:**

1. Tồn tại song ánh \(f:\mathbb{N}\rightarrow A\).
2. Mỗi số nguyên không âm và âm đều xuất hiện tại một chỉ số tự nhiên hữu hạn, đúng một lần.
3. Vì hàng đầu tiên có vô hạn phần tử; nếu chờ duyệt hết hàng đó thì không bao giờ chuyển hàng.
4. Nó giữ lại biểu diễn tối giản duy nhất của mỗi số hữu tỉ dương, tránh lặp cùng một giá trị.
5. Trù mật mô tả thứ tự giữa các phần tử; đếm được mô tả khả năng ghép với \(\mathbb{N}\). Hai thuộc tính độc lập.
6. Tập chuỗi là hợp đếm được của các tập chuỗi có độ dài cố định; mỗi tập ở một độ dài là hữu hạn.
7. Phép liệt kê toán học chỉ cần tồn tại một cách đánh số; phép liệt kê hiệu quả cần một thủ tục tính được phần tử sau hữu hạn bước.
8. Nó chứng minh tập tất cả dãy nhị phân vô hạn không thể được liệt kê đầy đủ, từ đó suy ra số thực không đếm được.
9. Nó bảo đảm mọi cặp chỉ số hữu hạn được gặp sau hữu hạn bước, tránh một nhánh vô hạn chiếm toàn bộ quá trình.

## 12. Kết nối với các chủ đề tiếp theo

Tập vô hạn đếm được cho thấy một tập vô hạn vẫn có thể được đánh số bằng các số tự nhiên. Các phép liệt kê số nguyên, số hữu tỉ và cặp số tự nhiên minh họa những kỹ thuật xây dựng song ánh, còn quy tắc đóng dưới hợp đếm được và tích hữu hạn giúp chứng minh nhiều cấu trúc mới vẫn đếm được.

Đối chiếu với lập luận đường chéo Cantor cho thấy tồn tại những tập lớn hơn về lực lượng, chẳng hạn tập số thực. Trong khoa học máy tính, cách liệt kê và duyệt công bằng hỗ trợ sinh cấu hình, tìm kiếm không gian vô hạn và mô hình hóa chuỗi hữu hạn. Hãy luôn phân biệt khả năng liệt kê về mặt toán học với khả năng tính toán một phần tử cụ thể bằng thuật toán.
