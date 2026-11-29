# Dãy hữu hạn, dãy vô hạn và chỉ số

Một dãy mô tả các phần tử theo vị trí. Thứ tự và số lần xuất hiện đều có ý nghĩa: dãy \((2,5,2)\) khác \((2,2,5)\), dù chúng chứa cùng những giá trị. Cách nhìn theo chỉ số giúp viết chính xác các số hạng, phần đầu của dãy, đoạn dữ liệu và phạm vi vòng lặp.

Trong khoa học máy tính, mảng, danh sách và dòng dữ liệu đều có thể được mô hình hóa bằng dãy. Bài học xây dựng định nghĩa toán học của dãy hữu hạn và vô hạn, sau đó dùng nó để giải thích đổi chỉ số và các lỗi lệch một thường gặp.

## 1. Dãy là một hàm từ tập chỉ số

Cho tập giá trị \(A\) và một tập chỉ số \(I\). Một dãy gán cho mỗi chỉ số \(i\in I\) đúng một phần tử của \(A\):

\[
a:I\longrightarrow A.
\]

Ta viết:

\[
a_i=a(i)
\]

và gọi \(a_i\) là **số hạng tại chỉ số \(i\)**.

Hai thành phần phải được phân biệt:

- \(i\) là chỉ số, dùng để chỉ vị trí.
- \(a_i\) là giá trị nằm ở vị trí đó.

Ví dụ với dãy \((7,4,7)\), nếu bắt đầu chỉ số từ 0:

\[
a_0=7,\qquad a_1=4,\qquad a_2=7.
\]

Các chỉ số 0 và 2 khác nhau nhưng có cùng giá trị. Dãy không bị yêu cầu là hàm đơn ánh.

Trong bài, quy ước mặc định là chỉ số bắt đầu từ 0. Khi một ví dụ dùng chỉ số bắt đầu từ 1, điều đó sẽ được nêu rõ.

## 2. Dãy hữu hạn và độ dài

Với số nguyên \(n\ge0\), đặt:

\[
I_n=\{0,1,\ldots,n-1\}.
\]

Khi \(n=0\), hiểu \(I_0=\varnothing\).

Một **dãy hữu hạn độ dài \(n\)** trong \(A\) là một hàm:

\[
a:I_n\to A.
\]

Ký hiệu liệt kê:

\[
(a_0,a_1,\ldots,a_{n-1}).
\]

Với \(n>0\):

- Chỉ số đầu là 0.
- Chỉ số cuối là \(n-1\).
- Có đúng \(n\) số hạng.

Ví dụ \((3,8,-1,8)\) có độ dài 4, không phải độ dài 3 chỉ vì chỉ số cuối bằng 3.

| Vị trí theo cách đếm thông thường | Chỉ số bắt đầu từ 0 | Số hạng |
|---|---:|---|
| Thứ nhất | 0 | \(a_0\) |
| Thứ hai | 1 | \(a_1\) |
| Thứ ba | 2 | \(a_2\) |
| Thứ \(n\) | \(n-1\) | \(a_{n-1}\) |

Cụm “số hạng thứ \(k\)” có thể gây nhầm nếu không biết quy ước. Trong công thức, dùng “số hạng tại chỉ số \(k\)” và ký hiệu \(a_k\) thường rõ ràng hơn.

### Dãy rỗng

Dãy độ dài 0 không có số hạng nào. Nó là hàm có miền xác định rỗng và được viết \(()\), hoặc bằng ký hiệu dãy rỗng tùy tài liệu.

Dãy rỗng không có chỉ số đầu hoặc cuối hợp lệ. Không diễn giải \(n-1=-1\) thành một vị trí chứa phần tử khi \(n=0\).

Dãy rỗng khác dãy một phần tử chứa 0:

\[
()\ne(0).
\]

Độ dài của chúng lần lượt là 0 và 1.

## 3. Dãy vô hạn

Đặt:

\[
\mathbb N_0=\{0,1,2,\ldots\}.
\]

Một **dãy vô hạn** trong \(A\), theo quy ước của bài, là một hàm:

\[
a:\mathbb N_0\to A.
\]

Ký hiệu:

\[
(a_i)_{i\ge0}
\quad\text{hoặc}\quad
(a_0,a_1,a_2,\ldots).
\]

Ví dụ:

\[
a_i=2i+1
\quad\Longrightarrow\quad
(1,3,5,7,\ldots),
\]

\[
b_i=(-1)^i
\quad\Longrightarrow\quad
(1,-1,1,-1,\ldots),
\]

\[
c_i=0
\quad\Longrightarrow\quad
(0,0,0,0,\ldots).
\]

Dãy vô hạn có vô hạn vị trí, không bắt buộc có vô hạn giá trị phân biệt. Dãy hằng 0 vẫn vô hạn vì nó có một số hạng tại mọi chỉ số tự nhiên.

Nó cũng không nhất thiết có giá trị lớn dần hoặc không bị chặn. Dãy \((-1)^i\) chỉ nhận hai giá trị.

### Không có số hạng cuối

Với mỗi chỉ số \(i\), vẫn có chỉ số \(i+1\). Vì vậy dãy vô hạn không có vị trí cuối cùng. Ký hiệu \(a_\infty\) không phải một số hạng được định nghĩa bởi miền \(\mathbb N_0\).

Muốn bàn về giới hạn của dãy cần một khái niệm riêng; không thể xem “vô hạn” như một chỉ số cuối để thay vào công thức.

## 4. So sánh dãy hữu hạn và dãy vô hạn

| Đặc điểm | Dãy hữu hạn độ dài \(n\) | Dãy vô hạn bắt đầu từ 0 |
|---|---|---|
| Tập chỉ số | \(\{0,\ldots,n-1\}\) | \(\mathbb N_0\) |
| Số vị trí | Hữu hạn | Vô hạn đếm được |
| Có số hạng cuối? | Có nếu \(n>0\) | Không |
| Có thể liệt kê toàn bộ trong hữu hạn bước? | Có, theo độ dài | Không |
| Có thể mô tả bằng công thức? | Có thể | Có thể |
| Có thể chứa giá trị lặp? | Có | Có |

Độ dài là thuộc tính của miền chỉ số, không được xác định bằng số giá trị khác nhau.

Chẳng hạn \((5,5,5,5)\) có độ dài 4 dù tập các giá trị chỉ là \(\{5\}\). Một dãy vô hạn toàn số 5 cũng có đúng một giá trị phân biệt nhưng vô hạn số hạng.

## 5. Dãy khác tập hợp

Tập hợp ghi nhận việc một phần tử có thuộc hay không. Nó không ghi thứ tự và không ghi số lần xuất hiện.

Ba dãy:

\[
(1,2,1),\qquad(1,1,2),\qquad(1,2)
\]

khác nhau, nhưng đều có tập các giá trị là \(\{1,2\}\).

Đối với dãy hữu hạn, hai dãy bằng nhau khi:

1. Có cùng độ dài.
2. Có cùng giá trị ở mọi chỉ số tương ứng.

Nếu \(a,b:I_n\to A\), điều kiện là:

\[
\boxed{a=b\iff\forall i\in I_n,\ a_i=b_i}.
\]

Không cần các giá trị ở những chỉ số khác nhau phải khác nhau. Hai vị trí bằng giá trị vẫn là hai vị trí của dãy.

Khi mô hình hóa sự kiện theo thời gian hoặc nội dung một mảng, thay dãy bằng tập hợp có thể làm mất thông tin cần thiết về thứ tự và bản sao lặp.

## 6. Cách mô tả một dãy

### 6.1. Liệt kê đầy đủ

Đối với dãy hữu hạn, liệt kê mọi giá trị xác định toàn bộ dãy:

\[
(4,1,4,7,2).
\]

Cần công bố quy ước chỉ số để liên hệ danh sách này với các ký hiệu \(a_i\).

### 6.2. Công thức theo chỉ số

Ví dụ:

\[
a_i=3i+2,\qquad i\ge0.
\]

Một số số hạng đầu:

\[
a_0=2,\ a_1=5,\ a_2=8,\ a_3=11.
\]

Cùng công thức nhưng đổi miền chỉ số sẽ cho một đối tượng khác. Nếu chỉ lấy \(0\le i<4\), ta có dãy hữu hạn \((2,5,8,11)\); nếu lấy mọi \(i\ge0\), ta có dãy vô hạn.

### 6.3. Quy tắc truy hồi và điều kiện đầu

Ví dụ:

\[
a_0=2,\qquad a_{i+1}=a_i+3\quad(i\ge0).
\]

Điều kiện đầu và quy tắc tạo số hạng tiếp theo xác định dãy \((2,5,8,11,\ldots)\).

Nếu chỉ viết \(a_{i+1}=a_i+3\) mà không nêu số hạng đầu, chưa xác định một dãy duy nhất. Mọi lựa chọn \(a_0=c\) đều tạo một dãy dạng \(a_i=c+3i\).

### 6.4. Hai cách mô tả có thể cho cùng một dãy

Chứng minh quy tắc truy hồi ở trên tương đương với \(a_i=3i+2\) bằng quy nạp:

- Tại \(i=0\), \(a_0=2=3\cdot0+2\).
- Giả sử \(a_i=3i+2\). Khi đó:

\[
a_{i+1}=a_i+3=3i+5=3(i+1)+2.
\]

Vì vậy công thức đúng với mọi chỉ số. Đây là một chứng minh bình đẳng của hai dãy vô hạn, thay vì chỉ so sánh vài số hạng đầu.

## 7. Dấu ba chấm không tự xác định một quy luật

Một phần đầu hữu hạn thường gợi ý quy luật nhưng không xác định duy nhất dãy vô hạn.

Ví dụ ba giá trị đầu:

\[
1,2,4
\]

phù hợp với:

\[
a_i=2^i,
\]

nhưng cũng phù hợp với:

\[
b_i=\frac{i^2+i+2}{2}.
\]

Tại \(i=0,1,2\), hai dãy giống nhau. Tại \(i=3\):

\[
a_3=8,\qquad b_3=7.
\]

Vì vậy, để định nghĩa một dãy trong một bài toán hoặc hợp đồng thuật toán, cần công thức, truy hồi đủ điều kiện đầu, hoặc một quy tắc xác định rõ cho mọi chỉ số.

Dấu “...” chỉ hữu ích khi quy luật đã được nêu hoặc đã được xác định không mơ hồ từ ngữ cảnh.

## 8. Điều kiện miền xác định của công thức

Công thức phải có giá trị tại mọi chỉ số thuộc miền.

Ví dụ:

\[
a_i=\frac1i,\qquad i\in\mathbb N_0
\]

không xác định một dãy số thực trên toàn \(\mathbb N_0\), vì \(i=0\) làm mẫu bằng 0.

Có thể sửa theo hai cách khác nhau:

\[
a_i=\frac1i,\qquad i\ge1,
\]

hoặc:

\[
b_i=\frac1{i+1},\qquad i\ge0.
\]

Hai mô tả tạo cùng danh sách giá trị \((1,1/2,1/3,\ldots)\) sau khi liên hệ chỉ số đúng, nhưng miền và công thức không giống nhau.

Tương tự, các công thức có căn, logarit hoặc phép chia khác đều cần kiểm tra miền. Chỉ số hợp lệ và công thức có nghĩa là hai yêu cầu phải đồng thời được thỏa mãn.

## 9. Bắt đầu từ 0 hay từ 1 và cách đổi chỉ số

Hai quy ước thường dùng cho dãy độ dài \(n\):

\[
(a_0,a_1,\ldots,a_{n-1})
\]

và:

\[
(b_1,b_2,\ldots,b_n).
\]

Để mô tả cùng một danh sách giá trị theo cùng thứ tự, đặt:

\[
\boxed{b_k=a_{k-1}\quad(1\le k\le n)},
\]

hoặc tương đương:

\[
\boxed{a_i=b_{i+1}\quad(0\le i<n)}.
\]

Ví dụ dãy bắt đầu từ 0 có:

\[
a_i=3i+1.
\]

Khi chuyển sang chỉ số bắt đầu từ 1, công thức đúng là:

\[
b_k=3(k-1)+1=3k-2.
\]

Nếu giữ nguyên \(b_k=3k+1\), số hạng đầu sẽ trở thành 4 thay vì 1; ta đã thay dãy giá trị, không chỉ đổi nhãn chỉ số.

Quy tắc thực hành là viết rõ mối liên hệ giữa chỉ số cũ và mới, thay vào công thức, rồi kiểm tra số hạng đầu và số hạng cuối nếu dãy hữu hạn.

## 10. Đoạn chỉ số đóng và đoạn nửa mở

### 10.1. Đoạn đóng

Các chỉ số nguyên từ \(l\) đến \(r\), tính cả hai đầu, là:

\[
[l,r]\cap\mathbb Z.
\]

Nếu \(l\le r\), số chỉ số là:

\[
r-l+1.
\]

Với dãy độ dài \(n>0\), toàn bộ chỉ số có thể viết là \([0,n-1]\cap\mathbb Z\).

### 10.2. Đoạn nửa mở

Đoạn nửa mở \([l,r)\) gồm các chỉ số:

\[
l,l+1,\ldots,r-1.
\]

Nếu \(l\le r\), số chỉ số là:

\[
\boxed{r-l}.
\]

Để chọn một đoạn của dãy độ dài \(n\), điều kiện là:

\[
\boxed{0\le l\le r\le n}.
\]

Toàn bộ dãy ứng với \([0,n)\). Cận phải \(n\) được phép trong cách mô tả đoạn, nhưng \(n\) không phải một chỉ số phần tử hợp lệ.

Ví dụ dãy \((4,1,4,7,2)\), độ dài 5:

| Đoạn | Chỉ số được chọn | Giá trị | Độ dài |
|---|---|---|---:|
| \([0,5)\) | 0,1,2,3,4 | \((4,1,4,7,2)\) | 5 |
| \([1,4)\) | 1,2,3 | \((1,4,7)\) | 3 |
| \([2,2)\) | Không có | Dãy rỗng | 0 |
| \([4,5)\) | 4 | \((2)\) | 1 |

Đoạn nửa mở làm trường hợp rỗng xuất hiện tự nhiên khi hai cận bằng nhau.

### Chia hai đoạn không trùng và không thiếu

Với \(0\le k\le n\):

\[
[0,n)=[0,k)\cup[k,n),
\]

hai phần không có chỉ số chung. Độ dài thỏa:

\[
k+(n-k)=n.
\]

Đây là lý do đoạn nửa mở thuận tiện cho chia để trị và xử lý các khối dữ liệu liên tiếp.

## 11. Tiền tố, hậu tố và đoạn con liên tiếp

Với dãy \(a=(a_0,\ldots,a_{n-1})\):

- **Tiền tố độ dài \(k\)** là đoạn \([0,k)\), với \(0\le k\le n\).
- **Hậu tố bắt đầu tại \(l\)** là đoạn \([l,n)\), với \(0\le l\le n\).
- **Đoạn con liên tiếp** là một đoạn \([l,r)\) bất kỳ hợp lệ.

Nếu muốn đánh chỉ số đoạn con lại từ 0, đặt:

\[
\boxed{b_j=a_{l+j},\qquad0\le j<r-l}.
\]

Đoạn con \(b\) có độ dài \(r-l\), chỉ số cục bộ \(j\) và chỉ số trong dãy gốc \(l+j\).

Ví dụ đoạn \([1,4)\) của \((4,1,4,7,2)\) là \(b=(1,4,7)\), với:

\[
b_0=a_1,\qquad b_1=a_2,\qquad b_2=a_3.
\]

Cần phân biệt chỉ số cục bộ và chỉ số gốc khi truyền một đoạn sang thuật toán con hoặc diễn giải vị trí kết quả trả về.

Dãy vô hạn cũng có tiền tố hữu hạn độ dài \(k\), gồm \(a_0,\ldots,a_{k-1}\). Việc lấy một tiền tố không làm toàn bộ dãy vô hạn có một số hạng cuối.

## 12. Dãy con không nhất thiết liên tiếp

Một **dãy con** giữ thứ tự các vị trí được chọn nhưng có thể bỏ qua vị trí giữa chúng.

Với dãy hữu hạn, có thể viết:

\[
b_j=a_{i_j},
\qquad
0\le i_0<i_1<\cdots<i_{m-1}<n.
\]

Điều kiện tăng nghiêm ngặt bảo đảm:

- Thứ tự gốc được giữ.
- Không dùng lại cùng một vị trí nhiều lần.

Ví dụ từ:

\[
a=(4,1,4,7,2),
\]

chọn chỉ số \(0,2,4\) được dãy con:

\[
(4,4,2).
\]

Nó không là một đoạn liên tiếp. Dãy \((1,4,7)\) vừa là dãy con vừa là đoạn liên tiếp.

Dãy \((2,1)\) không thể là dãy con của ví dụ này, vì 2 nằm sau 1 trong dãy gốc. Cùng có các giá trị cần tìm chưa đủ; thứ tự cũng phải phù hợp.

Với dãy vô hạn, một dãy con vô hạn được mô tả bằng hàm chỉ số tăng nghiêm ngặt:

\[
\phi:\mathbb N_0\to\mathbb N_0,
\qquad b_j=a_{\phi(j)}.
\]

Ví dụ chọn \(\phi(j)=2j\) lấy các số hạng ở chỉ số chẵn.

## 13. Dãy vô hạn và phần có thể tính theo nhu cầu

Một dãy vô hạn không cần được lưu toàn bộ để có ý nghĩa toán học. Một công thức có thể cho phép tính một số hạng tại chỉ số được yêu cầu; một quy tắc truy hồi có thể tạo thêm số hạng khi cần.

Ví dụ Java tính chính xác số hạng của \(a_i=3i+2\):

```java
import java.math.BigInteger;

static BigInteger term(BigInteger index) {
    if (index.signum() < 0) {
        throw new IllegalArgumentException("index must be nonnegative");
    }
    return index.multiply(BigInteger.valueOf(3)).add(BigInteger.valueOf(2));
}
```

Phương thức được đặt trong một lớp Java và giả sử đối số khác `null`. Nó tính một số hạng, không tạo toàn bộ dãy.

Đối với một mô tả truy hồi, tính số hạng tại chỉ số \(k\) có thể cần sinh các số hạng trước. Ký hiệu \(a_k\) tự nó không khẳng định thời gian truy cập là hằng số.

Tương tự, cùng một dãy hữu hạn có thể được lưu bằng mảng hoặc danh sách liên kết, với chi phí truy cập theo vị trí khác nhau. Định nghĩa dãy mô tả dữ liệu trừu tượng; biểu diễn quyết định nhiều chi tiết thuật toán.

## 14. Chỉ số trong vòng lặp và lỗi lệch một

Với mảng Java có độ dài \(n\), các chỉ số hợp lệ là \(0,\ldots,n-1\). Vòng lặp phù hợp:

```java
for (int i = 0; i < values.length; i++) {
    System.out.println(values[i]);
}
```

Nếu dùng `i <= values.length`, chương trình sẽ có lúc truy cập `values[n]`, nằm ngoài miền chỉ số. Nếu mảng rỗng, điều kiện `0 < 0` sai ngay, đúng với việc không có phần tử nào để xử lý.

### Một bất biến đơn giản

Ở đầu mỗi vòng, các vị trí thuộc \([0,i)\) đã được xử lý và các vị trí thuộc \([i,n)\) chưa được xử lý.

- Ban đầu \(i=0\): phần đã xử lý rỗng.
- Mỗi vòng xử lý vị trí \(i\), rồi tăng \(i\) lên 1, mở rộng phần đã xử lý đúng một vị trí.
- Khi dừng tại \(i=n\), toàn bộ \([0,n)\) đã được xử lý.

Mô hình đoạn nửa mở giúp viết bất biến trực tiếp và bao gồm cả trường hợp độ dài 0.

### Kiểm tra ba mốc

Khi viết công thức hoặc vòng lặp trên dãy hữu hạn, nên kiểm tra:

1. Chỉ số đầu có được xử lý không?
2. Chỉ số cuối hợp lệ có được xử lý đúng một lần không?
3. Có truy cập cận ngoài như \(n\) hoặc \(-1\) không?

Một công thức đúng ở giữa dãy vẫn có thể sai tại biên.

## 15. So sánh hai dãy vô hạn

Hai dãy \(a,b:\mathbb N_0\to A\) bằng nhau khi:

\[
\boxed{\forall i\ge0,\quad a_i=b_i}.
\]

So sánh một số hữu hạn giá trị đầu không đủ chứng minh điều này nếu không có thêm thông tin.

Với bất kỳ độ dài kiểm tra \(L\), xét:

\[
a_i=0\quad\text{với mọi }i,
\]

và:

\[
b_i=
\begin{cases}
0,&i<L,\\
1,&i\ge L.
\end{cases}
\]

Hai dãy có cùng tiền tố độ dài \(L\) nhưng khác nhau từ chỉ số \(L\). Vì vậy kiểm tra một tiền tố chỉ xác nhận sự bằng nhau trên miền chỉ số đã kiểm tra.

Để chứng minh hai dãy vô hạn bằng nhau, có thể dùng công thức tổng quát, quy nạp, hoặc chứng minh chúng có cùng điều kiện đầu và cùng quy tắc xác định duy nhất các số hạng tiếp theo.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách kiểm tra |
|---|---|
| Độ dài bằng chỉ số cuối | Với chỉ số từ 0 và dãy không rỗng, chỉ số cuối là \(n-1\). |
| Dãy giống tập hợp nên bỏ thứ tự và bản sao | Dãy ghi giá trị tại từng vị trí, bao gồm vị trí lặp giá trị. |
| Dãy vô hạn phải có vô hạn giá trị khác nhau | Dãy hằng là phản ví dụ. |
| Vô hạn nghĩa là giá trị tăng không giới hạn | Chỉ miền chỉ số vô hạn; các giá trị có thể bị chặn. |
| Có thể lấy \(a_\infty\) như số hạng cuối | \(\infty\) không thuộc miền chỉ số \(\mathbb N_0\). |
| Đổi bắt đầu từ 0 sang 1 mà giữ nguyên công thức | Thay chỉ số cũ bằng biểu thức theo chỉ số mới. |
| Đoạn \([l,r)\) có \(r-l+1\) phần tử | Nó có \(r-l\) phần tử; công thức cộng 1 dành cho đoạn đóng. |
| Cận phải \(n\) hợp lệ nên `a[n]` hợp lệ | \(n\) là cận ngoài của đoạn nửa mở, không phải một vị trí. |
| Dãy con phải liên tiếp | Dãy con chỉ yêu cầu chỉ số tăng; đoạn con liên tiếp có yêu cầu mạnh hơn. |
| Một vài số đầu xác định duy nhất quy luật vô hạn | Cần công thức hoặc quy tắc đầy đủ. |
| Công thức tạo dãy không cần kiểm tra miền | Mọi chỉ số hợp lệ phải cho một giá trị có nghĩa trong tập đích. |

## 17. Bài tập tự luyện có hướng dẫn

### Bài 1: Chỉ số và độ dài

Cho \(a=(9,3,9,1)\), chỉ số từ 0. Tìm độ dài, \(a_0\), \(a_2\), và chỉ số cuối.

**Hướng dẫn:** Độ dài 4, \(a_0=9\), \(a_2=9\), chỉ số cuối 3. Hai giá trị bằng nhau ở chỉ số 0 và 2 không làm giảm độ dài.

### Bài 2: Đổi chỉ số

Dãy vô hạn có \(a_i=5i-2\), \(i\ge0\). Viết công thức \(b_k\), \(k\ge1\), cho cùng danh sách giá trị.

**Hướng dẫn:** \(b_k=a_{k-1}=5(k-1)-2=5k-7\). Số hạng đầu \(b_1=-2=a_0\).

### Bài 3: Đoạn nửa mở

Với dãy \((2,4,6,8,10,12)\), viết đoạn \([2,5)\) và độ dài của nó.

**Hướng dẫn:** Các chỉ số 2,3,4 cho dãy \((6,8,10)\), độ dài \(5-2=3\).

### Bài 4: Dãy rỗng

Một đoạn \([4,4)\) có phần tử nào không? Với dãy độ dài 4, đoạn này có hợp lệ không?

**Hướng dẫn:** Không có phần tử nào. Nó vẫn là đoạn hợp lệ vì \(0\le4\le4\le4\). Điều đó không cho phép truy cập phần tử tại chỉ số 4.

### Bài 5: Dãy con và đoạn liên tiếp

Từ dãy \((1,3,5,7,9)\), \((1,5,9)\) là dãy con không? Có là đoạn liên tiếp không?

**Hướng dẫn:** Là dãy con, dùng các chỉ số 0,2,4. Không là đoạn liên tiếp vì bỏ qua những vị trí ở giữa.

### Bài 6: Miền xác định

Công thức \(a_i=1/(i-1)\), \(i\ge0\), có định nghĩa một dãy số thực trên toàn \(\mathbb N_0\) không?

**Hướng dẫn:** Không, vì chỉ số 1 làm mẫu bằng 0. Cần sửa miền hoặc sửa công thức, đồng thời nêu rõ dãy mới được định nghĩa như thế nào.

### Bài 7: Dãy vô hạn có ít giá trị

Cho \(a_i=i\bmod3\), \(i\ge0\). Viết sáu số hạng đầu và tập các giá trị của dãy.

**Hướng dẫn:** \((0,1,2,0,1,2,\ldots)\), tập các giá trị là \(\{0,1,2\}\). Dãy vẫn có vô hạn vị trí.

### Bài 8: Truy hồi và công thức

Cho \(a_0=4\), \(a_{i+1}=a_i+2\). Đề xuất công thức và chứng minh bằng quy nạp.

**Hướng dẫn:** \(a_i=4+2i\). Kiểm tra tại 0, rồi dùng \(a_{i+1}=4+2i+2=4+2(i+1)\).

### Bài 9: Phát hiện lỗi vòng lặp

Một mảng có độ dài \(n\), nhưng vòng lặp xử lý các chỉ số từ 1 đến \(n\), tính cả hai đầu. Với quy ước chỉ số từ 0, lỗi là gì?

**Hướng dẫn:** Bỏ sót chỉ số 0 và cố truy cập chỉ số \(n\) không hợp lệ. Duyệt từ 0 với điều kiện nhỏ hơn \(n\) bao phủ đúng các vị trí.

### Bài 10: Một tiền tố chưa đủ

Hai dãy vô hạn khớp ở một triệu số hạng đầu. Có thể kết luận chúng bằng nhau không?

**Hướng dẫn:** Chưa, nếu không có thêm lập luận về quy tắc của dãy. Chúng có thể bắt đầu khác nhau ở chỉ số tiếp theo hoặc một chỉ số xa hơn.

Một mô hình dãy chính xác luôn nêu được tập chỉ số, tập giá trị và quy tắc gán giá trị cho từng vị trí. Giữ rõ ba thành phần đó giúp chuyển giữa công thức toán học, đoạn dữ liệu và vòng lặp mà không mất thứ tự, bỏ sót phần tử hoặc truy cập ngoài miền.