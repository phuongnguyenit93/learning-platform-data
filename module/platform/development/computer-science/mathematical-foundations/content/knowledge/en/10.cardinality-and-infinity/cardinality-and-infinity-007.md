# Lực lượng của tập lũy thừa và định lý Cantor

Một tập có \(n\) phần tử có \(2^n\) tập con. Với tập vô hạn, không thể chỉ dựa vào trực giác rằng “mọi thứ đều vô hạn nên bằng nhau”. Định lý Cantor cho một kết luận mạnh hơn: với bất kỳ tập \(A\) nào, tập tất cả các tập con của \(A\) luôn có lực lượng lớn hơn \(A\).

Bài học thuộc chương **Lực lượng và vô hạn**, trong nền tảng toán học cho khoa học máy tính. Ta sẽ đếm tập lũy thừa hữu hạn, chứng minh định lý Cantor bằng một lập luận đường chéo và tìm hiểu hệ quả đối với các tập con của số tự nhiên, chuỗi bit vô hạn và không gian hàm Boolean.

## 1. Tập lũy thừa và cấp độ đối tượng

Tập lũy thừa của \(A\) là:

\[
\boxed{\mathcal P(A)=\{S\mid S\subseteq A\}.}
\]

Mỗi phần tử của \(\mathcal P(A)\) là một **tập con** của \(A\).

Ví dụ:

\[
A=\{a,b\},
\]

\[
\mathcal P(A)=\{\varnothing,\{a\},\{b\},\{a,b\}\}.
\]

Cần phân biệt:

\[
a\in A,
\qquad
\{a\}\subseteq A,
\qquad
\{a\}\in\mathcal P(A).
\]

Tập lũy thừa chứa cả tập rỗng và chính \(A\), vì cả hai đều là tập con của \(A\).

### 1.1. Trường hợp tập rỗng

\[
\mathcal P(\varnothing)=\{\varnothing\}.
\]

Tập lũy thừa có một phần tử, không rỗng. Không có phần tử trong \(A\) vẫn có một cách chọn tập con: chọn không phần tử nào.

## 2. Lực lượng của tập lũy thừa hữu hạn

Nếu \(|A|=n\), thì:

\[
\boxed{|\mathcal P(A)|=2^n.}
\]

Với mỗi phần tử của \(A\), khi tạo một tập con có hai lựa chọn:

- Đưa phần tử vào.
- Không đưa phần tử vào.

Các lựa chọn độc lập cho \(n\) phần tử tạo \(2^n\) tập con phân biệt.

### 2.1. Song ánh với bộ bit

Đánh số:

\[
A=\{a_0,a_1,\ldots,a_{n-1}\}.
\]

Mỗi tập con \(S\subseteq A\) tương ứng với bộ bit:

\[
(\chi_S(a_0),\ldots,\chi_S(a_{n-1})),
\]

trong đó:

\[
\chi_S(a)=
\begin{cases}
1,&a\in S,\\
0,&a\notin S.
\end{cases}
\]

Hai tập con khác nhau có ít nhất một quyết định thành viên khác nhau, nên cho hai bộ bit khác nhau. Ngược lại, một bộ bit xác định duy nhất tập những phần tử có bit \(1\). Đây là một song ánh.

### 2.2. Một vài giá trị

| \(|A|\) | \(|\mathcal P(A)|\) |
|---|---|
| 0 | 1 |
| 1 | 2 |
| 2 | 4 |
| 3 | 8 |
| 4 | 16 |

Với \(n=0\), bộ bit rỗng là một đối tượng duy nhất, tương ứng tập con rỗng. Công thức \(2^0=1\) vẫn đúng.

## 3. So sánh lực lượng bằng ánh xạ

Ta viết:

\[
|A|\le|B|
\]

khi có một đơn ánh từ \(A\) vào \(B\).

Hai tập có cùng lực lượng khi có song ánh giữa chúng. Ký hiệu:

\[
|A|<|B|
\]

nghĩa là có đơn ánh từ \(A\) vào \(B\), nhưng không có song ánh giữa hai tập.

Để chứng minh \(\mathcal P(A)\) lớn hơn \(A\), ta sẽ làm hai việc:

1. Đưa mỗi phần tử \(A\) vào \(\mathcal P(A)\) theo một cách đơn ánh.
2. Chứng minh không có hàm toàn ánh từ \(A\) đến \(\mathcal P(A)\), nên đặc biệt không có song ánh.

Bước thứ hai phải nói về **mọi hàm có thể có**, không chỉ một hàm cụ thể bị thiếu giá trị.

## 4. Luôn có một đơn ánh vào tập lũy thừa

Định nghĩa:

\[
i:A\to\mathcal P(A),
\qquad
 i(a)=\{a\}.
\]

Nếu \(i(a)=i(b)\), thì \(\{a\}=\{b\}\), suy ra \(a=b\). Vậy \(i\) đơn ánh:

\[
|A|\le|\mathcal P(A)|.
\]

Đối với \(A=\varnothing\), hàm rỗng từ \(A\) vào \(\mathcal P(A)\) cũng đơn ánh.

Hàm tập một phần tử không toàn ánh vì không nhận tập rỗng làm giá trị. Nhưng chỉ riêng việc hàm \(i\) không toàn ánh chưa chứng minh không có một song ánh khác. Cần lập luận Cantor ở phần tiếp theo.

## 5. Định lý Cantor

**Định lý.** Với mọi tập \(A\):

\[
\boxed{|A|<|\mathcal P(A)|.}
\]

Phần cốt lõi là:

> Không có hàm toàn ánh \(f:A\to\mathcal P(A)\).

### 5.1. Lấy một hàm bất kỳ

Giả sử đã có một hàm:

\[
f:A\to\mathcal P(A).
\]

Với mỗi \(a\in A\), giá trị \(f(a)\) là một tập con của \(A\). Vì vậy, câu hỏi \(a\in f(a)\) có nghĩa.

Ta xây tập:

\[
\boxed{D=\{a\in A\mid a\notin f(a)\}.}
\]

Đây là một tập con của \(A\), nên:

\[
D\in\mathcal P(A).
\]

### 5.2. Chứng minh D không là giá trị của f

Giả sử có \(d\in A\) sao cho:

\[
f(d)=D.
\]

Theo định nghĩa \(D\):

\[
d\in D
\iff
 d\notin f(d)
\iff
 d\notin D.
\]

Đó là mâu thuẫn. Có thể tách thành hai trường hợp:

- Nếu \(d\in D\), định nghĩa cho \(d\notin f(d)=D\), mâu thuẫn.
- Nếu \(d\notin D\), từ \(f(d)=D\) có \(d\notin f(d)\). Vì \(d\in A\), định nghĩa lại cho \(d\in D\), mâu thuẫn.

Vậy không có \(d\in A\) nào thỏa \(f(d)=D\). Hàm \(f\) không toàn ánh.

### 5.3. Kết luận

Hàm \(f\) được lấy tùy ý, nên không hàm nào từ \(A\) đến \(\mathcal P(A)\) toàn ánh. Do đó không có song ánh.

Kết hợp với đơn ánh \(a\mapsto\{a\}\), suy ra:

\[
|A|<|\mathcal P(A)|.
\]

Chứng minh không cần giả sử \(A\) hữu hạn hay đếm được. \(\square\)

## 6. Vì sao đây là một lập luận đường chéo?

Nếu tạm hình dung \(A\) được dùng làm cả nhãn hàng và nhãn cột, hàng \(a\) mô tả tập \(f(a)\). Ô ở hàng \(a\), cột \(x\) ghi việc \(x\in f(a)\) có đúng hay không.

Đường chéo kiểm tra ô:

\[
a\in f(a).
\]

Tập \(D\) đảo quyết định trên đường chéo:

\[
a\in D\iff a\notin f(a).
\]

Do đó, với mỗi hàng \(a\), tập \(D\) khác \(f(a)\) ít nhất tại phần tử \(a\).

Không cần biết các ô khác. Một khác biệt về thành viên đã đủ chứng minh hai tập không bằng nhau.

Cách nhìn bằng bảng giúp hình dung; định nghĩa của \(D\) mới là chứng minh tổng quát, áp dụng cả khi không thể vẽ hay đánh số toàn bộ tập \(A\).

## 7. Ví dụ hữu hạn minh họa tập đường chéo

Cho:

\[
A=\{1,2,3\},
\]

và một hàm vào tập lũy thừa:

\[
f(1)=\{1,3\},
\qquad f(2)=\varnothing,
\qquad f(3)=\{2,3\}.
\]

Bảng thành viên:

| Tập ở hàng | Chứa 1? | Chứa 2? | Chứa 3? |
|---|---|---|---|
| \(f(1)=\{1,3\}\) | 1 | 0 | 1 |
| \(f(2)=\varnothing\) | 0 | 0 | 0 |
| \(f(3)=\{2,3\}\) | 0 | 1 | 1 |

Đường chéo là \(1,0,1\). Đảo thành \(0,1,0\), nên:

\[
D=\{2\}.
\]

Ta kiểm tra:

- \(D\ne f(1)\) vì \(1\) thuộc \(f(1)\) nhưng không thuộc \(D\).
- \(D\ne f(2)\) vì \(2\) thuộc \(D\) nhưng không thuộc \(f(2)\).
- \(D\ne f(3)\) vì \(3\) thuộc \(f(3)\) nhưng không thuộc \(D\).

Với tập ba phần tử, có tám tập con. Ví dụ chỉ cho ba giá trị của \(f\); tập đường chéo chỉ ra cụ thể một tập con bị bỏ sót.

## 8. Tập đường chéo phụ thuộc vào hàm đang xét

Cấu trúc lượng từ của chứng minh là:

\[
\forall f:A\to\mathcal P(A)\;\exists D\subseteq A,
\quad D\notin f(A).
\]

Tập \(D\) được tạo từ chính \(f\), nên có thể thay đổi khi \(f\) thay đổi.

Không phải ta đã tìm một tập con cố định bị mọi hàm bỏ sót. Khi \(A\ne\varnothing\), một tập con cụ thể \(T\subseteq A\) có thể là giá trị của hàm hằng \(f(a)=T\).

Điều Cantor chứng minh là không một hàm duy nhất nào nhận được **tất cả** tập con làm giá trị. Mỗi phương án lập danh sách đều có một tập con phù hợp để thoát khỏi danh sách đó.

## 9. Hệ quả: tập các tập con của số tự nhiên không đếm được

Áp dụng định lý với \(A=\mathbb N\):

\[
\boxed{|\mathbb N|<|\mathcal P(\mathbb N)|.}
\]

Nếu \(\mathcal P(\mathbb N)\) đếm được vô hạn, có thể viết mọi tập con thành danh sách:

\[
S_0,S_1,S_2,\ldots.
\]

Đặt:

\[
D=\{n\in\mathbb N\mid n\notin S_n\}.
\]

Với mọi \(k\), tập \(D\) khác \(S_k\) tại vị trí \(k\), nên không bằng bất kỳ mục nào trong danh sách. Danh sách không bao phủ mọi tập con.

Kết quả không chỉ nói rằng một cách liệt kê cụ thể chưa tốt. Công thức đường chéo áp dụng cho bất kỳ danh sách giả định nào.

Cho phép danh sách có các tập lặp lại cũng không giúp: chứng minh chỉ cần \(S_n\) là giá trị ở mỗi vị trí, và vẫn tạo một tập \(D\) không có trong toàn bộ danh sách.

## 10. Hàm đặc trưng và số mũ lực lượng

Với bất kỳ tập \(A\), mỗi tập con \(S\subseteq A\) tương ứng với hàm đặc trưng:

\[
\chi_S:A\to\{0,1\}.
\]

Ngược lại, từ một hàm \(h:A\to\{0,1\}\), lấy:

\[
S_h=\{a\in A\mid h(a)=1\}.
\]

Hai thao tác là ngược nhau, nên:

\[
\mathcal P(A)
\quad\text{tương ứng song ánh với}\quad
\{0,1\}^{A},
\]

trong đó \(\{0,1\}^{A}\) là tập mọi hàm từ \(A\) đến \(\{0,1\}\).

Vì vậy, ký hiệu lực lượng thường dùng là:

\[
\boxed{|\mathcal P(A)|=2^{|A|}.}
\]

Với tập hữu hạn, đây là phép đếm \(2^n\) quen thuộc. Với tập vô hạn, số mũ lực lượng được hiểu qua không gian hàm, không phải một phép tính số thực thông thường.

Đặc biệt:

\[
|\mathcal P(\mathbb N)|=2^{\aleph_0}>\aleph_0.
\]

## 11. Chuỗi bit vô hạn không thể được liệt kê hết

Một chuỗi bit vô hạn là một hàm:

\[
b:\mathbb N\to\{0,1\}.
\]

Nó tương ứng với tập vị trí có bit \(1\):

\[
S_b=\{n\in\mathbb N\mid b(n)=1\}.
\]

Do đó, tập mọi chuỗi bit vô hạn có cùng lực lượng với \(\mathcal P(\mathbb N)\) và không đếm được.

Nếu giả sử có danh sách các chuỗi:

\[
b_0,b_1,b_2,\ldots,
\]

thì chuỗi mới:

\[
d(n)=1-b_n(n)
\]

khác chuỗi thứ \(n\) tại bit thứ \(n\). Nó không nằm trong danh sách.

### 11.1. Chuỗi hữu hạn và chuỗi vô hạn khác nhau

Tập mọi chuỗi bit **hữu hạn** đếm được: liệt kê theo độ dài \(0,1,2,\ldots\), và trong mỗi độ dài có hữu hạn chuỗi để duyệt.

Tập mọi chuỗi bit **vô hạn** không đếm được theo lập luận trên.

Không thể suy từ “mỗi tiền tố hữu hạn có thể liệt kê” thành “mọi chuỗi vô hạn có thể liệt kê”. Một chuỗi vô hạn chứa quyết định cho toàn bộ các vị trí tự nhiên, không chỉ một đoạn hữu hạn.

## 12. Luôn có một lực lượng lớn hơn

Bắt đầu từ một tập \(A\), ta có chuỗi bất đẳng thức:

\[
|A|
<|\mathcal P(A)|
<|\mathcal P(\mathcal P(A))|
<\cdots.
\]

Mỗi bước áp dụng lại định lý Cantor cho tập ở bước trước.

Vì vậy, không có một lực lượng tập hợp lớn nhất: từ bất kỳ tập nào, tập lũy thừa của nó cho một tập có lực lượng lớn hơn.

Kết luận này không cần biết một công thức số học cụ thể cho lực lượng ở mỗi bước. Nó dựa trên cùng một chứng minh không có toàn ánh ở mọi cấp.

### 12.1. Không phải mọi tập con đều lớn hơn tập gốc

Định lý nói về tập \(\mathcal P(A)\) gồm **tất cả tập con**, không nói từng \(S\subseteq A\) lớn hơn \(A\).

Ví dụ, \(\varnothing\subseteq A\) có thể rất nhỏ. Một phần tử của tập lũy thừa và toàn bộ tập lũy thừa là hai cấp đối tượng khác nhau.

## 13. Một hệ quả cho không gian hàm và chương trình

Tập mọi hàm Boolean toàn phần trên số tự nhiên:

\[
\{f\mid f:\mathbb N\to\{0,1\}\}
\]

không đếm được, vì tương ứng với \(\mathcal P(\mathbb N)\).

Trong khi đó, các mô tả chương trình hữu hạn trên một bảng ký hiệu hữu hạn tạo thành một tập đếm được: có thể liệt kê mọi chuỗi ký hiệu theo độ dài, rồi theo một thứ tự cố định trong từng độ dài.

Với một mô hình thực thi tất định đã cố định, một chương trình xác định nhiều nhất một hàm đầu vào–đầu ra. Những chương trình kết thúc và trả Boolean cho mọi đầu vào chỉ là một phần trong các mô tả hữu hạn đó.

Do đó, các hàm Boolean toàn phần có thể được tính bằng chương trình trong mô hình ấy nhiều nhất là đếm được. Vì toàn bộ không gian hàm Boolean không đếm được, tồn tại hàm Boolean toàn phần không được tính bởi bất kỳ chương trình hữu hạn nào của mô hình.

Đây là một lập luận về sự tồn tại bằng lực lượng. Nó chưa chỉ ra một hàm cụ thể không tính được, cũng không tự cho một thuật toán nhận biết mọi chương trình toàn phần.

## 14. Các nhầm lẫn thường gặp

### 14.1. Dùng công thức hữu hạn mà không giải thích trường hợp vô hạn

\(|\mathcal P(A)|=2^{|A|}\) ở lực lượng vô hạn cần hiểu bằng tập các hàm đặc trưng. Không nên chỉ nói “hai mũ vô hạn lớn hơn vô hạn” mà không có định nghĩa và chứng minh.

### 14.2. Chứng minh một hàm không toàn ánh rồi kết luận không có song ánh nào

Một hàm thất bại không loại mọi hàm khác. Lập luận Cantor bắt đầu từ \(f\) tùy ý và tạo \(D\) riêng cho nó.

### 14.3. Cho rằng tập đường chéo nằm ngoài tập lũy thừa

\(D\subseteq A\), nên \(D\in\mathcal P(A)\). Nó nằm ngoài **ảnh của hàm \(f\)**, không nằm ngoài tập đích \(\mathcal P(A)\).

### 14.4. Cho rằng D phải không rỗng

Tập \(D\) có thể rỗng hoặc không rỗng tùy \(f\). Điều quan trọng là nó khác mọi \(f(a)\) tại phần tử \(a\), không phải kích thước riêng của \(D\).

### 14.5. Nhầm chuỗi bit hữu hạn với chuỗi bit vô hạn

Tập các chuỗi hữu hạn đếm được, nhưng tập các chuỗi vô hạn không đếm được. Phải giữ giới hạn độ dài trong mô hình.

### 14.6. Coi việc gán chỉ số cho một số tập con là liệt kê tất cả

Có thể liệt kê nhiều họ tập con, chẳng hạn tất cả các tập một phần tử. Điều đó không bao phủ toàn bộ \(\mathcal P(\mathbb N)\). Tập đường chéo tìm đúng một phần tử nằm ngoài danh sách giả định đầy đủ.

## 15. Cách trình bày một chứng minh Cantor

Một bản chứng minh ngắn nhưng đầy đủ cần có:

1. Hàm tùy ý \(f:A\to\mathcal P(A)\).
2. Định nghĩa \(D=\{a\in A:a\notin f(a)\}\).
3. Kiểm tra \(D\subseteq A\), nên \(D\) thuộc tập đích.
4. Giả sử \(f(d)=D\) và suy ra \(d\in D\iff d\notin D\).
5. Kết luận \(f\) không toàn ánh.
6. Kết hợp đơn ánh \(a\mapsto\{a\}\) để có bất đẳng thức lực lượng nghiêm ngặt.

Nếu thiếu bước 3, người đọc chưa thấy vật được tạo thuộc đúng loại đối tượng cần liệt kê. Nếu thiếu tính tùy ý của \(f\), kết luận chỉ áp dụng cho một hàm cụ thể.

## 16. Bài tập có lời giải

### Bài 1: Đếm tập lũy thừa hữu hạn

Nếu \(A=\{a,b,c,d\}\), tập lũy thừa có bao nhiêu phần tử?

**Lời giải:** \(2^4=16\), vì mỗi trong bốn phần tử có hai lựa chọn được chọn hoặc không chọn.

### Bài 2: Tập rỗng

Tính \(|\mathcal P(\varnothing)|\) và kiểm tra định lý Cantor trong trường hợp này.

**Lời giải:** \(\mathcal P(\varnothing)=\{\varnothing\}\), có lực lượng \(1\). Định lý cho \(0<1\), đúng.

### Bài 3: Tạo tập đường chéo

Cho \(A=\{1,2\}\), \(f(1)=\{1,2\}\), \(f(2)=\{1\}\). Tìm \(D\).

**Lời giải:** \(1\in f(1)\), nên \(1\notin D\). Còn \(2\notin f(2)\), nên \(2\in D\). Vậy \(D=\{2\}\), không bằng giá trị nào của \(f\).

### Bài 4: Tập D có thể rỗng không?

Nếu \(f(a)=\{a\}\) với mọi \(a\in A\), tập đường chéo là gì?

**Lời giải:** mọi \(a\) đều thuộc \(f(a)\), nên \(D=\varnothing\). Hàm tập một phần tử không nhận tập rỗng làm giá trị.

### Bài 5: Phân biệt tập đích và ảnh

Vì sao câu “\(D\) không nằm trong \(\mathcal P(A)\)” là sai trong chứng minh Cantor?

**Lời giải:** \(D\) được định nghĩa chỉ lấy phần tử từ \(A\), nên \(D\subseteq A\) và thuộc \(\mathcal P(A)\). Điều được chứng minh là \(D\notin f(A)\).

### Bài 6: Đảo bit đường chéo

Nếu chuỗi thứ \(n\) trong một danh sách là \(b_n\), công thức nào tạo chuỗi khác mọi mục?

**Lời giải:** \(d(n)=1-b_n(n)\). Với mỗi \(k\), chuỗi \(d\) khác \(b_k\) tại vị trí \(k\).

### Bài 7: Hữu hạn và vô hạn

Tại sao liệt kê mọi chuỗi bit theo độ dài không liệt kê mọi chuỗi bit vô hạn?

**Lời giải:** mỗi giai đoạn độ dài chỉ tạo các chuỗi hữu hạn. Một chuỗi vô hạn không thuộc bất kỳ tập chuỗi độ dài hữu hạn nào, nên không xuất hiện như một mục hoàn chỉnh trong phép liệt kê đó.

### Bài 8: Một hàm không toàn ánh đã đủ chưa?

Biết \(a\mapsto\{a\}\) không toàn ánh, có thể kết luận ngay \(|A|<|\mathcal P(A)|\) không?

**Lời giải:** chưa chỉ bằng dữ kiện đó. Cần loại khả năng có một song ánh khác. Lập luận đường chéo cho mọi \(f:A\to\mathcal P(A)\) mới bảo đảm không có toàn ánh nào.

## 17. Điều cần giữ khi dùng định lý Cantor

Tập lũy thừa hữu hạn có \(2^n\) phần tử, và hàm đặc trưng mở rộng cách nhìn ấy sang tập bất kỳ. Định lý Cantor chứng minh mọi tập lũy thừa đều có lực lượng lớn hơn tập gốc bằng cách tạo một tập con khác mọi giá trị của hàm giả định.

Hãy giữ rõ các cấp đối tượng: phần tử \(a\), tập con \(f(a)\), tập đường chéo \(D\) và tập tất cả tập con \(\mathcal P(A)\). Cấu trúc “khác mục thứ \(a\) tại vị trí \(a\)” là ý tưởng trung tâm giúp chứng minh không một danh sách nào bao phủ toàn bộ không gian tập con hoặc hàm Boolean tương ứng.