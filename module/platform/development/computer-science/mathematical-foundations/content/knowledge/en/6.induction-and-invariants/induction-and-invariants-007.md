# Quy nạp nhiều biến và thứ tự từ điển

Một tính chất có thể phụ thuộc vào hai chỉ số, chẳng hạn kích thước hai chuỗi, số hàng và số cột của một bảng hoặc hai tham số của một hàm đệ quy. Khi đó, câu “giả sử đúng với trường hợp nhỏ hơn” chưa đủ rõ: nhỏ hơn theo tổng hai chỉ số, theo từng thành phần hay ưu tiên một chỉ số trước?

Quy nạp nhiều biến cần một cách tổ chức những trường hợp đã biết và những trường hợp mới. Thứ tự từ điển cung cấp một lựa chọn quan trọng: so thành phần thứ nhất trước; chỉ khi thành phần đó bằng nhau mới so thành phần tiếp theo. Nhờ vậy, một tham số có thể tăng khi một tham số được ưu tiên hơn đã giảm.

Trong chương **Quy nạp và bất biến**, kỹ năng này giúp lập luận về bảng quy hoạch động, các đối tượng có nhiều kích thước và sự kết thúc của đệ quy có nhiều tham số.

## 1. Mục tiêu có nhiều biến phải được viết đúng lượng từ

Quy ước:

\[
\mathbb N=\{0,1,2,\ldots\}.
\]

Giả sử cần chứng minh:

\[
\forall m\in\mathbb N,\forall n\in\mathbb N,\ P(m,n).
\]

Ta cần bao phủ mọi cặp \((m,n)\in\mathbb N^2\), không chỉ đường chéo \((0,0),(1,1),(2,2),\ldots\).

Nếu chứng minh \(P(k,k)\rightarrow P(k+1,k+1)\) từ cơ sở \(P(0,0)\), ta mới có kết quả trên đường chéo. Các cặp \((0,1),(1,0),(2,5)\) vẫn chưa được xử lý.

Một bước chuyển phải được đánh giá cùng với các trường hợp cơ sở để biết chính xác chúng bao phủ phần nào của miền hai chiều.

## 2. Quy nạp lồng nhau

Một cách tự nhiên là coi mỗi hàng là một phát biểu lớn:

\[
Q(m):\quad\forall n\in\mathbb N,\ P(m,n).
\]

Sau đó quy nạp theo \(m\).

### 2.1. Cơ sở ngoài

Cần chứng minh:

\[
Q(0),\quad\text{tức là}\quad
\forall n\in\mathbb N,\ P(0,n).
\]

Nếu điều này chưa có trực tiếp, có thể dùng quy nạp bên trong theo \(n\): chứng minh \(P(0,0)\), rồi chứng minh \(P(0,n)\rightarrow P(0,n+1)\).

Chỉ kiểm tra \(P(0,0)\) chưa tự chứng minh toàn bộ hàng 0.

### 2.2. Bước ngoài

Giả sử:

\[
Q(k):\quad\forall n\in\mathbb N,\ P(k,n).
\]

Cần chứng minh \(Q(k+1)\), tức toàn bộ hàng \(k+1\). Ta có thể lại quy nạp theo \(n\):

- Cơ sở trong: chứng minh \(P(k+1,0)\).
- Bước trong: giả sử \(P(k+1,n)\), chứng minh \(P(k+1,n+1)\).

Ở bước trong, có thể dùng cả:

\[
\forall t\in\mathbb N,\ P(k,t)
\]

và:

\[
P(k+1,n).
\]

Thông tin của hàng trước đúng với **mọi** chỉ số thứ hai. Thông tin của hàng hiện tại mới chỉ được cấp đến mức giả thiết trong đang cho phép.

### 2.3. Lỗi về phạm vi giả thiết

Nếu chỉ giả sử \(P(k,n)\) cho một \(n\) cụ thể, ta không được tự dùng \(P(k,n+10)\). Ngược lại, khi giả thiết ngoài là \(\forall t\,P(k,t)\), ta có quyền thay \(t\) bằng một giá trị phù hợp, miễn là nó nằm trong miền.

Viết tên hai giả thiết “ngoài” và “trong” giúp người đọc biết mỗi lần áp dụng đang dựa vào thông tin nào.

## 3. Quy nạp theo tổng hai chỉ số

Khi các trường hợp phụ đều giảm tổng kích thước, có thể đặt:

\[
t=m+n.
\]

Một lựa chọn là:

\[
Q(t):\quad
\forall m,n\in\mathbb N,
\ m+n=t\rightarrow P(m,n).
\]

Sau đó chứng minh \(Q(t)\) bằng quy nạp trên \(t\). Mỗi lớp \(m+n=t\) là một đường chéo của lưới chỉ số.

Nếu chứng minh một cặp có tổng \(t+1\) chỉ dùng những cặp có tổng đúng bằng \(t\), quy nạp thường trên \(Q(t)\) có thể đủ. Nếu cần dùng nhiều tổng nhỏ hơn, có thể dùng quy nạp mạnh hoặc đặt mục tiêu tích lũy \(m+n\le t\).

Không được dùng một trường hợp có tổng lớn hơn trong khi chỉ có giả thiết về các tổng nhỏ hơn.

## 4. Ví dụ: Đếm đường đi trên lưới

Gọi \(G(m,n)\) là số đường đi từ \((0,0)\) đến \((m,n)\), mỗi bước chỉ đi sang phải một đơn vị hoặc lên trên một đơn vị.

Ta có:

\[
G(m,0)=G(0,n)=1.
\]

Với \(m,n>0\), bước cuối đi đến từ \((m-1,n)\) hoặc \((m,n-1)\), hai loại không trùng nhau, nên:

\[
G(m,n)=G(m-1,n)+G(m,n-1).
\]

**Mệnh đề.** Với mọi \(m,n\in\mathbb N\):

\[
G(m,n)=\binom{m+n}{m}.
\]

Ở đây \(\binom ab=a!/[b!(a-b)!]\) với \(0\le b\le a\), và \(0!=1\).

### Chứng minh theo tổng t = m + n

**Cơ sở t = 0.** Khi đó \(m=n=0\). Có một đường đi rỗng, nên:

\[
G(0,0)=1=\binom00.
\]

**Bước quy nạp.** Giả sử công thức đúng với mọi cặp có tổng \(t\). Xét cặp \((m,n)\) có tổng \(t+1\).

Nếu \(m=0\) hoặc \(n=0\), kết quả đúng theo công thức ở biên và \(\binom a0=\binom aa=1\).

Nếu \(m,n>0\), cả hai cặp \((m-1,n)\) và \((m,n-1)\) đều có tổng \(t\). Theo giả thiết quy nạp:

\[
\begin{aligned}
G(m,n)
&=G(m-1,n)+G(m,n-1)\\
&=\binom{t}{m-1}+\binom{t}{m}\\
&=\binom{t+1}{m}\\
&=\binom{m+n}{m}.
\end{aligned}
\]

Dòng cộng hai hệ số dùng đẳng thức Pascal, có thể kiểm tra trực tiếp từ công thức giai thừa trong miền \(1\le m\le t\) đang xét.

Vậy công thức đúng với mọi cặp có tổng \(t+1\). Theo quy nạp, nó đúng trên toàn bộ \(\mathbb N^2\). \(\square\)

Các điểm trên hai trục được xử lý trực tiếp trong bước quy nạp; không được dùng công thức \(G(m-1,n)\) tại \(m=0\), vì khi đó chỉ số âm nằm ngoài định nghĩa.

## 5. Định nghĩa thứ tự từ điển trên N²

Với hai cặp số tự nhiên, định nghĩa:

\[
(a,b)<_{\mathrm{lex}}(m,n)
\]

khi và chỉ khi:

\[
a<m
\quad\lor\quad
(a=m\land b<n).
\]

Thành phần thứ nhất được ưu tiên. Nếu nó nhỏ hơn, không cần so sánh thành phần thứ hai.

Ví dụ:

\[
(1,1000)<_{\mathrm{lex}}(2,0),
\]

vì \(1<2\). Đồng thời:

\[
(2,3)<_{\mathrm{lex}}(2,4),
\]

vì thành phần thứ nhất bằng nhau và \(3<4\).

Nhưng:

\[
(3,0)\not<_{\mathrm{lex}}(2,1000),
\]

vì thành phần được ưu tiên đã lớn hơn.

Tên gọi xuất phát từ cách so từ theo vị trí đầu tiên khác nhau. Với cặp số, thứ tự ưu tiên cần được nêu rõ; nếu ưu tiên thành phần thứ hai, ta đang dùng một quan hệ khác.

## 6. Vì sao thứ tự từ điển trên N² là thứ tự tốt?

Cần chứng minh mọi tập con không rỗng \(S\subseteq\mathbb N^2\) có phần tử nhỏ nhất theo thứ tự từ điển.

Xét tập các thành phần thứ nhất xuất hiện trong \(S\):

\[
M=\{m\in\mathbb N:\exists n\in\mathbb N,(m,n)\in S\}.
\]

Tập \(M\) không rỗng, nên có phần tử nhỏ nhất \(m_0\).

Tiếp theo xét các thành phần thứ hai trong hàng đó:

\[
N_0=\{n\in\mathbb N:(m_0,n)\in S\}.
\]

Theo cách chọn \(m_0\), tập \(N_0\) không rỗng. Chọn \(n_0=\min N_0\).

Khi đó \((m_0,n_0)\in S\). Với bất kỳ \((m,n)\in S\):

- Hoặc \(m>m_0\), khi đó \((m_0,n_0)<_{\mathrm{lex}}(m,n)\).
- Hoặc \(m=m_0\), khi đó \(n\ge n_0\).

Vậy \((m_0,n_0)\) là phần tử nhỏ nhất của \(S\) theo thứ tự từ điển. \(\square\)

Do đó không tồn tại một dãy cặp số tự nhiên giảm nghiêm ngặt vô hạn theo thứ tự này. Nếu có, tập các cặp xuất hiện sẽ có một phần tử nhỏ nhất, nhưng cặp tiếp theo trong dãy lại nhỏ hơn nó.

## 7. Nguyên lý quy nạp theo thứ tự từ điển

Để chứng minh \(P(m,n)\) đúng với mọi \((m,n)\in\mathbb N^2\), có thể làm như sau:

> Lấy \((m,n)\) tùy ý. Giả sử \(P(a,b)\) đúng với mọi \((a,b)<_{\mathrm{lex}}(m,n)\). Từ đó chứng minh \(P(m,n)\).

Giả thiết này cho phép dùng:

1. Mọi cặp có thành phần thứ nhất nhỏ hơn \(m\), với thành phần thứ hai tùy ý trong \(\mathbb N\).
2. Mọi cặp có thành phần thứ nhất bằng \(m\) và thành phần thứ hai nhỏ hơn \(n\).

Lý do nguyên lý đúng là lập luận phản ví dụ nhỏ nhất. Nếu có cặp sai, tập các cặp sai có phần tử nhỏ nhất \((m,n)\). Mọi cặp nhỏ hơn đều đúng, nên bước suy luận đã nêu làm \(P(m,n)\) đúng, mâu thuẫn.

### Các trường hợp cơ sở không biến mất

Tại \((0,0)\), không có cặp nhỏ hơn để viện dẫn. Phải chứng minh mục tiêu trực tiếp từ dữ kiện nền.

Tại \((0,n)\) với \(n>0\), chỉ có thông tin cùng hàng 0 ở những chỉ số thứ hai nhỏ hơn.

Tại \((m,0)\) với \(m>0\), có thể dùng toàn bộ các hàng có thành phần thứ nhất nhỏ hơn \(m\), nhưng không có cặp cùng hàng với thành phần thứ hai âm.

Viết dạng tổng quát “giả sử mọi trường hợp nhỏ hơn đúng” không cho phép bỏ qua những nghĩa vụ biên này.

## 8. Một điểm khác với quy nạp n → n + 1

Theo thứ tự từ điển, mọi cặp \((0,n)\) đều đứng trước \((1,0)\). Vì hàng 0 không có phần tử lớn nhất, \((1,0)\) không có một cặp đứng ngay trước nó.

Vì vậy không nên hình dung quy nạp từ điển là một chương trình đi qua từng cặp của hàng 0 rồi sau một số bước hữu hạn mới đến \((1,0)\). Đó không phải cách nguyên lý hoạt động.

Lập luận cho \((1,0)\) dùng một kết quả phổ quát đã được chứng minh về hàng 0. Quy nạp là cách tổ chức chứng minh, không bắt buộc là thao tác liệt kê tuần tự mọi trường hợp đứng trước.

Tập \(\mathbb N^2\) vẫn có thể được liệt kê theo đường chéo. Tuy nhiên, cách liệt kê theo đường chéo và thứ tự từ điển là hai cách tổ chức khác nhau; không được tự đồng nhất chúng.

## 9. Phân biệt ba cách so độ lớn

| Cách tổ chức | Điều kiện giảm điển hình | Có cho phép một thành phần tăng không? |
|---|---|---|
| Theo tổng | \(a+b<m+n\) | Có, nếu tổng vẫn giảm |
| Theo từng thành phần | \(a\le m,b\le n\), và ít nhất một bất đẳng thức nghiêm | Không |
| Theo thứ tự từ điển, ưu tiên thành phần đầu | \(a<m\), hoặc \(a=m,b<n\) | Có, ở thành phần sau khi thành phần đầu đã giảm |

Quan hệ theo từng thành phần không so sánh được mọi cặp. Ví dụ, \((1,5)\) và \((2,0)\) có một thành phần nhỏ hơn và một thành phần lớn hơn, nên không cặp nào nhỏ hơn cặp kia theo nghĩa từng thành phần.

Theo từ điển ưu tiên thành phần đầu:

\[
(1,5)<_{\mathrm{lex}}(2,0).
\]

Theo tổng, tổng của cặp đầu là 6, lớn hơn tổng của cặp sau là 2. Vì vậy ba cách không thể thay thế lẫn nhau trong một chứng minh.

Cần chọn quan hệ phù hợp với các phụ thuộc thực tế. Nếu có một lời gọi giảm tham số đầu nhưng tăng mạnh tham số sau, tổng hai tham số có thể không giảm, trong khi thứ tự từ điển vẫn phù hợp.

## 10. Ví dụ: Một bộ đếm được đặt lại

Xét thủ tục trên số tự nhiên:

```text
process(m, n):
    nếu m = 0:
        kết thúc
    nếu n > 0:
        process(m, n - 1)
    ngược lại:
        process(m - 1, 2*m + 3)
```

Mỗi lời gọi chỉ thực hiện một lời gọi con. Các phép tính được hiểu trên số nguyên toán học.

Nếu dùng tổng \(m+n\), nhánh \(n=0\) gây khó khăn:

\[
(m,0)\longrightarrow(m-1,2m+3).
\]

Tổng mới là \(3m+2\), lớn hơn tổng cũ \(m\) khi \(m>0\). Tổng không phải đại lượng giảm cho nhánh này.

### Chứng minh kết thúc bằng quy nạp từ điển

Gọi \(P(m,n)\) là “lời gọi `process(m,n)` kết thúc”. Giả sử mọi lời gọi có cặp tham số nhỏ hơn \((m,n)\) theo từ điển đều kết thúc.

- Nếu \(m=0\), thủ tục kết thúc trực tiếp.
- Nếu \(m>0,n>0\), lời gọi con có cặp \((m,n-1)<_{\mathrm{lex}}(m,n)\), nên kết thúc theo giả thiết.
- Nếu \(m>0,n=0\), lời gọi con có cặp \((m-1,2m+3)<_{\mathrm{lex}}(m,0)\), vì thành phần đầu đã giảm. Thành phần thứ hai vẫn là số tự nhiên, nên lời gọi con kết thúc theo giả thiết.

Ba trường hợp bao phủ miền; các thao tác ngoài lời gọi con đều hữu hạn. Vậy thủ tục kết thúc với mọi \(m,n\in\mathbb N\). \(\square\)

Một đoạn diễn tiến là:

\[
(2,1)\rightarrow(2,0)\rightarrow(1,7)\rightarrow(1,6)
\rightarrow\cdots\rightarrow(1,0)\rightarrow(0,5).
\]

Tại \((0,5)\), thủ tục kết thúc theo nhánh cơ sở, không cần thành phần thứ hai bằng 0.

## 11. Lời gọi đệ quy lồng nhau cần giả thiết đủ mạnh

Xét các phương trình định nghĩa một hàm trên \(\mathbb N^2\):

\[
A(m,n)=
\begin{cases}
n+1 & \text{nếu }m=0,\\
A(m-1,1) & \text{nếu }m>0,n=0,\\
A\bigl(m-1,A(m,n-1)\bigr) & \text{nếu }m>0,n>0.
\end{cases}
\]

Ta muốn bảo đảm việc tính theo các quy tắc này kết thúc và cho một số tự nhiên xác định.

Dùng quy nạp từ điển, giả sử điều đó đúng với mọi cặp nhỏ hơn \((m,n)\).

- Với \(m=0\), kết quả \(n+1\) xác định và thuộc \(\mathbb N\).
- Với \(m>0,n=0\), cặp \((m-1,1)\) nhỏ hơn, nên lời gọi được xác định và kết thúc.
- Với \(m>0,n>0\), trước hết cặp \((m,n-1)\) nhỏ hơn. Do đó lời gọi trong kết thúc và cho một giá trị \(v\in\mathbb N\). Tiếp theo, cặp \((m-1,v)\) nhỏ hơn \((m,n)\), bất kể \(v\) lớn đến đâu, nên lời gọi ngoài cũng kết thúc và cho một số tự nhiên xác định.

Điểm quan trọng là phải giải quyết lời gọi trong trước để có một giá trị hợp lệ làm đối số cho lời gọi ngoài. Giả thiết về toàn bộ các hàng nhỏ hơn cho phép dùng mọi \(v\in\mathbb N\), không chỉ những \(v<n\).

Nếu giả thiết chỉ nói về các cặp có cả hai thành phần nhỏ hơn hoặc chỉ nói về tổng nhỏ hơn, bước áp dụng cho \((m-1,v)\) chưa chắc hợp lệ.

Chứng minh kết thúc trong mô hình toán học không cung cấp ngay một chặn tài nguyên hữu ích cho máy tính. Độ sâu đệ quy và kích thước giá trị trung gian vẫn cần phân tích riêng trước khi triển khai với bộ nhớ và kiểu số hữu hạn.

## 12. Mở rộng lên hữu hạn nhiều thành phần

Với bộ \((x_1,\ldots,x_d)\in\mathbb N^d\), trong đó \(d\) là số nguyên dương cố định, thứ tự từ điển so ở vị trí đầu tiên có giá trị khác nhau.

Để một bộ mới nhỏ hơn bộ cũ:

- Các thành phần trước vị trí quyết định phải giữ nguyên.
- Thành phần ở vị trí quyết định phải giảm.
- Các thành phần sau đó có thể thay đổi tùy ý trong \(\mathbb N\).

Tính thứ tự tốt được thiết lập bằng cách chọn lần lượt giá trị nhỏ nhất ở thành phần thứ nhất, rồi thành phần thứ hai trong nhóm đã chọn, tiếp tục đến thành phần thứ \(d\).

Điều kiện các miền thành phần có thứ tự tốt là quan trọng. Nếu thành phần thứ hai được phép là số nguyên tùy ý, dãy:

\[
(0,0)>(0,-1)>(0,-2)>\cdots
\]

giảm vô hạn theo từ điển. Vì vậy không thể dùng kết luận kết thúc tương tự mà bỏ qua miền của các thành phần.

## 13. Các lỗi thường gặp

### 13.1. Không nói “nhỏ hơn” theo quan hệ nào

Câu “các tham số nhỏ hơn nên áp dụng quy nạp” cần một quan hệ cụ thể và một kiểm tra tương ứng. Trong ví dụ bộ đếm, tham số thứ hai có thể tăng, nên không thể viện dẫn quan hệ giảm theo từng thành phần.

### 13.2. Chỉ chứng minh trên một đường của lưới

Cơ sở \((0,0)\) và bước \((m,n)\rightarrow(m+1,n+1)\) chỉ đi theo đường chéo. Muốn kết luận toàn bộ \(\mathbb N^2\), phải có cấu trúc bao phủ các cặp ngoài đường chéo.

### 13.3. Thiếu các trục hoặc chỉ số biên

Một công thức sử dụng \(m-1\) và \(n-1\) chỉ có nghĩa trong miền \(m,n>0\). Các trường hợp \(m=0\) hoặc \(n=0\) cần được xử lý bằng cơ sở hoặc quy tắc riêng.

### 13.4. Đảo thứ tự ưu tiên giữa chừng

Nếu đã dùng thứ tự ưu tiên \(m\), không được ở một nhánh khác kết luận “nhỏ hơn” chỉ vì \(n\) giảm trong khi \(m\) tăng. Cần một thứ tự hoặc đại lượng thống nhất xử lý mọi nhánh, hoặc một cách chứng minh khác đủ rõ.

### 13.5. Cho rằng tổng luôn giảm khi một tham số giảm

Từ \(m' < m\) không suy ra \(m'+n'<m+n\) nếu \(n'\) có thể tăng mạnh. Cần kiểm tra tổng bằng bất đẳng thức thực sự hoặc dùng một quan hệ phù hợp hơn.

### 13.6. Bỏ qua lời gọi con trong cùng

Với biểu thức \(A(m-1,A(m,n-1))\), không thể dùng ngay giá trị của lời gọi trong nếu chưa bảo đảm nó được xác định và thuộc miền. Phần quy nạp phải chứng minh điều đó trước khi sử dụng kết quả làm đối số mới.

## 14. Bài tập có lời giải

### Bài 1: So cặp theo từ điển

Với ưu tiên thành phần thứ nhất, so sánh \((2,100)\) và \((3,0)\).

**Lời giải:** \((2,100)<_{\mathrm{lex}}(3,0)\), vì \(2<3\). Thành phần thứ hai không quyết định trong trường hợp này.

### Bài 2: Kiểm tra tổng

Một lời gọi chuyển từ \((m,n)\) sang \((m-1,n+10)\), với \(m>0\). Có thể dùng tổng hai tham số làm đại lượng giảm không?

**Lời giải:** Không, tổng tăng 9. Tuy nhiên, cặp giảm theo thứ tự từ điển ưu tiên \(m\), miễn là các tham số vẫn ở trong \(\mathbb N\).

### Bài 3: Đổi thứ tự ưu tiên

Một lời gọi chuyển từ \((m,n)\) sang \((m+5,n-1)\), với \(n>0\). Nó có giảm theo từ điển ưu tiên \(m\) không?

**Lời giải:** Không, vì thành phần đầu tăng. Nếu đo bằng cặp \((n,m)\), tức ưu tiên \(n\), bước đó giảm theo từ điển. Để chứng minh toàn thuật toán kết thúc, phải kiểm tra cách chọn ưu tiên này phù hợp với mọi lời gọi còn lại.

### Bài 4: Giả thiết ngoài

Trong quy nạp lồng nhau, giả thiết ngoài là \(\forall n\,P(k,n)\). Khi chứng minh \(P(k+1,7)\), có được dùng \(P(k,100)\) không?

**Lời giải:** Có, nếu 100 thuộc miền chỉ số. Giả thiết ngoài bao phủ toàn bộ hàng \(k\), không chỉ những cột nhỏ hơn 7. Tuy nhiên nó chưa cho phép dùng \(P(k+1,100)\).

### Bài 5: Thiếu biên

Một chứng minh cho mọi \(m,n\in\mathbb N\) dùng \(P(m-1,n)\) và \(P(m,n-1)\) mà không tách trường hợp. Điều gì cần kiểm tra?

**Lời giải:** Tại \(m=0\) hoặc \(n=0\), một chỉ số bị âm. Cần xử lý các trục bằng quy tắc riêng và chỉ áp dụng bước có hai chỉ số trước trong miền \(m,n>0\).

### Bài 6: Thứ tự từ điển có dãy giảm vô hạn không?

Vì \((1,0)\) lớn hơn mọi \((0,n)\), liệu có thể tạo một dãy giảm vô hạn bắt đầu từ \((1,0)\) không?

**Lời giải:** Không. Bước đầu có thể chọn một \((0,N)\) với \(N\) rất lớn nhưng hữu hạn. Sau đó, thành phần đầu không thể giảm dưới 0, nên thành phần thứ hai phải giảm nghiêm ngặt trong \(\mathbb N\) và chỉ giảm được hữu hạn lần. Không có một số tự nhiên “vô hạn” để chọn làm \(N\).

## 15. Chọn một cấu trúc quy nạp phù hợp

Trước khi viết, hãy xác định mọi trường hợp mà một bước chứng minh hoặc lời gọi đệ quy cần dùng. Nếu chúng giảm tổng kích thước, quy nạp theo tổng thường đơn giản. Nếu toàn bộ một hàng nhỏ hơn cần được dùng với chỉ số thứ hai tùy ý, quy nạp lồng nhau hoặc thứ tự từ điển thường thể hiện đúng sự phụ thuộc.

Trong mọi cách, cần nêu miền, thứ tự ưu tiên, các trường hợp biên và điều kiện để từng trường hợp phụ thực sự nhỏ hơn. Một khi các phụ thuộc này rõ ràng, quy nạp nhiều biến trở thành một chuỗi nghĩa vụ cụ thể thay vì một lời nhắc mơ hồ rằng “bài toán nhỏ hơn nên đúng”.