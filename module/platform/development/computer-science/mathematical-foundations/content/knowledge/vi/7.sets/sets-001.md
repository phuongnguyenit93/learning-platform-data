# Tập hợp, phần tử và các cách mô tả tập

Trong **Computer Science Mathematical Foundations**, tập hợp là một trong những cấu trúc cơ bản để mô tả dữ liệu, miền giá trị và nhóm đối tượng mà thuật toán xử lý. Tập hợp cho phép ta nói rõ một đối tượng có thuộc một nhóm hay không, nhóm gồm những phần tử nào và một nhóm có nằm trọn trong nhóm khác hay không. Các khái niệm này là nền tảng cho logic, quan hệ, hàm, đồ thị, cơ sở dữ liệu và nhiều cấu trúc toán học rời rạc.

Bài học giới thiệu tập hợp, phần tử, ký hiệu thuộc và không thuộc, tập rỗng, tập con, đẳng thức tập hợp và các cách mô tả tập bằng liệt kê, lời văn hoặc điều kiện xác định. Ta cũng thực hành chuyển đổi giữa các cách mô tả và nhận biết những lỗi thường gặp khi dùng ký hiệu tập hợp.

## 1. Tập hợp và phần tử

**Tập hợp** (set) là một bộ sưu tập xác định rõ các đối tượng được gọi là **phần tử** (element hoặc member) của tập hợp đó. Đối tượng có thể là số, ký tự, chuỗi, người dùng, tệp, đỉnh đồ thị hoặc các đối tượng toán học khác.

Ví dụ, tập các số nguyên dương nhỏ hơn 5 có thể viết:

\[
A=\{1,2,3,4\}.
\]

Các số 1, 2, 3 và 4 là phần tử của \(A\). Số 5 không phải phần tử của \(A\).

Ký hiệu:

- \(x\in A\): \(x\) thuộc tập \(A\).
- \(x\notin A\): \(x\) không thuộc tập \(A\).

Với ví dụ trên:

\[
3\in A,\qquad 5\notin A.
\]

Ký hiệu \(\in\) mô tả quan hệ giữa một đối tượng và một tập hợp. Nó không phải phép so sánh lớn hơn/nhỏ hơn và cũng không có nghĩa hai đối tượng bằng nhau.

### Tập hợp không ghi nhận thứ tự và phần tử lặp

Trong định nghĩa toán học thông thường, thứ tự liệt kê phần tử không làm thay đổi tập hợp và một phần tử chỉ được tính một lần. Do đó:

\[
\{1,2,3\}=\{3,2,1\}=\{1,1,2,3\}.
\]

Cả ba cách viết đều biểu diễn cùng một tập hợp. Điều này khác với danh sách (list) hoặc dãy (sequence) trong lập trình, nơi thứ tự và số lần xuất hiện thường có ý nghĩa.

Ví dụ, danh sách `[1, 1, 2, 3]` có bốn vị trí và chứa số 1 hai lần, còn tập hợp `{1, 1, 2, 3}` chỉ có ba phần tử phân biệt: 1, 2 và 3.

### Phần tử có thể là một tập hợp

Một phần tử của tập hợp cũng có thể là một tập hợp khác. Cần phân biệt:

\[
2\in\{1,2,3\}
\]

với:

\[
\{2\}\in\{\{1\},\{2\},\{3\}\}.
\]

Ở biểu thức thứ hai, `{2}` là một phần tử của tập hợp bên ngoài. Trong khi đó, `2` không phải phần tử trực tiếp của tập hợp bên ngoài ấy. Ngoặc nhọn lồng nhau thể hiện các cấp cấu trúc khác nhau.

## 2. Tập hợp được xác định như thế nào?

Một tập hợp phải được mô tả đủ rõ để xác định một đối tượng có thuộc tập hay không. Nếu tiêu chí mơ hồ, chẳng hạn “những số khá lớn”, ta chưa có một định nghĩa toán học chính xác vì chưa biết ranh giới của tập.

Ta thường bắt đầu bằng cách xác định **miền đang xét** (universe hoặc domain of discourse). Miền \(U\) là phạm vi các đối tượng mà bài toán cho phép xét. Sau đó, một điều kiện có thể chọn ra các phần tử tạo thành tập con của \(U\).

Ví dụ, nếu \(U=\mathbb{Z}\) là tập số nguyên, ta có thể định nghĩa tập số nguyên chẵn:

\[
E=\{x\in\mathbb{Z}\mid x\text{ chia hết cho }2\}.
\]

Nếu đổi miền thành số tự nhiên, tập được mô tả cũng thay đổi. Vì vậy, khi dùng một điều kiện như “số chẵn”, “số dương” hoặc “người dùng hợp lệ”, cần nói rõ đối tượng được lấy từ miền nào.

## 3. Các cách mô tả tập hợp

Có nhiều cách biểu diễn cùng một tập. Lựa chọn cách viết phụ thuộc vào số lượng phần tử, quy luật của chúng và mục đích sử dụng.

### Liệt kê phần tử (roster form)

Với tập hữu hạn có ít phần tử, ta có thể liệt kê tất cả phần tử bên trong dấu ngoặc nhọn, ngăn cách bằng dấu phẩy:

\[
B=\{2,4,6,8,10\}.
\]

Cách này trực quan và thuận tiện khi cần xem chính xác từng phần tử. Với tập có nhiều phần tử nhưng tuân theo một quy luật dễ nhận ra, dấu ba chấm có thể được dùng để rút gọn:

\[
C=\{1,2,3,\ldots,100\}.
\]

Dấu \(\ldots\) chỉ có ý nghĩa khi quy luật tiếp tục đã rõ. Ví dụ `{2, 4, 6, ...}` thường được hiểu là các số chẵn dương, nhưng nếu không nêu miền hoặc quy luật trong một ngữ cảnh không rõ ràng, người đọc có thể phải đoán. Với tập vô hạn, nên kết hợp dấu ba chấm với mô tả bằng điều kiện khi cần tránh mơ hồ.

### Mô tả bằng lời

Ta có thể định nghĩa tập bằng một câu diễn đạt tiêu chí chọn phần tử:

- \(D\) là tập tất cả các ngày trong tuần.
- \(P\) là tập các số nguyên tố nhỏ hơn 20.
- \(V\) là tập các đỉnh của một đồ thị.

Cách mô tả bằng lời dễ đọc, nhưng cần tránh từ ngữ không có tiêu chí kiểm tra. “Các số đẹp” hoặc “người dùng tốt” không đủ chính xác nếu chưa có định nghĩa cụ thể cho “đẹp” hoặc “tốt”.

### Ký hiệu điều kiện (set-builder notation)

Khi tập có nhiều phần tử hoặc được xác định bởi một quy tắc, ta dùng ký hiệu điều kiện:

\[
S=\{x\in U\mid P(x)\}.
\]

Cách đọc: \(S\) là tập gồm tất cả phần tử \(x\) thuộc miền \(U\) sao cho mệnh đề \(P(x)\) đúng. Dấu \(\mid\) có thể đọc là “sao cho”; một số tài liệu dùng dấu hai chấm \(:\) thay thế.

Ví dụ, tập các số nguyên dương nhỏ hơn 6 là:

\[
S=\{x\in\mathbb{Z}\mid 0<x<6\}.
\]

Tập này tương đương với cách liệt kê:

\[
S=\{1,2,3,4,5\}.
\]

Một ví dụ khác là tập các bình phương của số tự nhiên:

\[
Q=\{n^2\mid n\in\mathbb{N}\}.
\]

Ở đây, mỗi phần tử của \(Q\) được tạo ra bằng cách lấy bình phương một số tự nhiên. Cần nêu quy ước về \(\mathbb{N}\) vì một số tài liệu bắt đầu từ 0, còn một số bắt đầu từ 1.

### Mô tả bằng khoảng (interval notation)

Với các tập con của số thực được xác định bởi bất đẳng thức, ký hiệu khoảng thường ngắn gọn:

| Ký hiệu | Điều kiện tương ứng | Ý nghĩa |
|---|---|---|
| \((a,b)\) | \(a<x<b\) | Không chứa hai đầu mút |
| \([a,b]\) | \(a\leq x\leq b\) | Chứa cả hai đầu mút |
| \([a,b)\) | \(a\leq x<b\) | Chứa \(a\), không chứa \(b\) |
| \((a,b]\) | \(a<x\leq b\) | Không chứa \(a\), chứa \(b\) |
| \((a,\infty)\) | \(x>a\) | Lớn hơn \(a\), không có cận trên |
| \((-\infty,b]\) | \(x\leq b\) | Nhỏ hơn hoặc bằng \(b\), không có cận dưới |

Dấu ngoặc vuông cho biết đầu mút hữu hạn được lấy vào tập; dấu ngoặc tròn cho biết đầu mút không được lấy. Vô cực không phải một số thực nên luôn đi với ngoặc tròn.

Ví dụ:

\[
\{x\in\mathbb{R}\mid 2\leq x<5\}=[2,5).
\]

Ký hiệu khoảng áp dụng cho tập số thực. Nếu miền chỉ gồm số nguyên, điều kiện \(2\leq x<5\) cho tập `{2, 3, 4}`, không phải toàn bộ khoảng liên tục `[2, 5)`.

## 4. Tập rỗng và tập đơn

**Tập rỗng** là tập không có phần tử nào, ký hiệu \(\varnothing\) hoặc `{}`:

\[
\varnothing=\{x\in\mathbb{Z}\mid x^2+1=0\}.
\]

Không có số nguyên nào bình phương cộng 1 bằng 0, nên tập được mô tả là tập rỗng. Tập rỗng là duy nhất: mọi cách mô tả không có phần tử đều biểu diễn cùng một tập \(\varnothing\).

**Tập đơn** (singleton) là tập có đúng một phần tử. Ví dụ:

\[
A=\{0\}.
\]

Tập `{0}` có một phần tử là số 0; nó khác tập rỗng vì:

\[
0\in\{0\},\qquad 0\notin\varnothing.
\]

Cũng cần phân biệt `{∅}` với `∅`: tập `{∅}` có một phần tử, và phần tử đó là tập rỗng; còn `∅` không có phần tử nào.

## 5. Tập con và quan hệ bao hàm

Tập \(A\) là **tập con** (subset) của tập \(B\) nếu mọi phần tử của \(A\) đều thuộc \(B\). Ký hiệu:

\[
A\subseteq B.
\]

Định nghĩa hình thức:

\[
A\subseteq B\iff \forall x\,(x\in A\rightarrow x\in B).
\]

Ví dụ, với \(A=\{1,2\}\) và \(B=\{1,2,3\}\), ta có \(A\subseteq B\) vì cả 1 và 2 đều thuộc \(B\).

Nếu \(A\subseteq B\) và \(A\neq B\), ta nói \(A\) là **tập con thực sự** (proper subset) của \(B\), ký hiệu thường dùng là \(A\subsetneq B\).

Mọi tập đều là tập con của chính nó:

\[
A\subseteq A.
\]

Tập rỗng là tập con của mọi tập:

\[
\varnothing\subseteq A.
\]

Điều này đúng vì không có phần tử nào của tập rỗng vi phạm điều kiện “mọi phần tử của \(\varnothing\) đều thuộc \(A\)”. Trong logic, mệnh đề phổ dụng với tiền đề không có trường hợp đúng được xem là đúng một cách hiển nhiên (vacuously true).

### Phân biệt thuộc và tập con

Hai ký hiệu \(\in\) và \(\subseteq\) diễn đạt hai quan hệ khác nhau:

- \(x\in A\) nói rằng \(x\) là một phần tử trực tiếp của \(A\).
- \(A\subseteq B\) nói rằng mọi phần tử của \(A\) cũng là phần tử của \(B\).

Ví dụ, với \(A=\{1,2\}\) và \(B=\{1,2,3\}\):

\[
1\in A,\qquad A\subseteq B.
\]

Biểu thức \(A\in B\) sai trong ví dụ này vì \(B\) chứa các số 1, 2, 3 chứ không chứa tập `{1,2}` như một phần tử trực tiếp.

Tuy nhiên, nếu \(C=\{\{1,2\},3\}\) thì \(A\in C\) đúng, vì toàn bộ tập `{1,2}` là một phần tử của \(C\). Không thể thay \(\in\) bằng \(\subseteq\) chỉ vì một đối tượng có hình thức là tập hợp.

## 6. Đẳng thức giữa hai tập hợp

Hai tập hợp bằng nhau khi chúng có đúng cùng các phần tử. Ký hiệu:

\[
A=B\iff \forall x\,(x\in A\leftrightarrow x\in B).
\]

Nói cách khác, mỗi phần tử của \(A\) thuộc \(B\) và mỗi phần tử của \(B\) cũng thuộc \(A\). Một cách chứng minh đẳng thức tập hợp phổ biến là chứng minh hai chiều bao hàm:

\[
A\subseteq B\quad\text{và}\quad B\subseteq A.
\]

Từ đó kết luận \(A=B\).

### Ví dụ chứng minh hai cách mô tả cùng một tập

Đặt:

\[
A=\{x\in\mathbb{Z}\mid 0<x<4\},\qquad B=\{1,2,3\}.
\]

Ta chứng minh \(A=B\):

- Nếu \(x\in A\), thì \(x\) là số nguyên thỏa \(0<x<4\). Các số nguyên thỏa điều kiện này chỉ có thể là 1, 2 hoặc 3, nên \(x\in B\). Do đó \(A\subseteq B\).
- Nếu \(x\in B\), thì \(x\) bằng 1, 2 hoặc 3. Mỗi giá trị đều là số nguyên lớn hơn 0 và nhỏ hơn 4, nên \(x\in A\). Do đó \(B\subseteq A\).

Hai chiều bao hàm đều đúng, vì vậy \(A=B\).

Cách chứng minh này đặc biệt hữu ích khi một tập được mô tả bằng điều kiện còn tập kia được liệt kê phần tử, hoặc khi cần chứng minh hai biểu thức tập hợp tương đương.

## 7. Kích thước của tập hợp

Với tập hữu hạn \(A\), **lực lượng** (cardinality) là số phần tử phân biệt của tập, ký hiệu \(|A|\) hoặc \(\#A\):

\[
A=\{a,b,c\}\quad\Rightarrow\quad |A|=3.
\]

Nếu một phần tử xuất hiện nhiều lần trong cách ghi, nó vẫn chỉ được tính một lần. Vì thế:

\[
|\{1,1,2,2,3\}|=3.
\]

Tập rỗng có lực lượng bằng 0; tập đơn có lực lượng bằng 1:

\[
|\varnothing|=0,\qquad |\{x\}|=1.
\]

Với tập vô hạn, không thể đếm hết các phần tử bằng một số nguyên không âm hữu hạn. Chẳng hạn \(\mathbb{N}\) và \(\mathbb{Z}\) đều là tập vô hạn. Lý thuyết về lực lượng của tập vô hạn phân biệt các kích thước vô hạn khác nhau; chủ đề này cần các khái niệm sâu hơn như ánh xạ một-một và tương ứng song ánh.

Trong khoa học máy tính, lực lượng tập hợp thường biểu diễn số lượng trạng thái, số khóa phân biệt, số đỉnh của đồ thị hoặc số giá trị đầu vào có thể có. Khi dùng ký hiệu \(|A|\), cần biết \(A\) là tập, không phải danh sách có phần tử lặp.

## 8. Chuyển đổi giữa các cách mô tả

Một kỹ năng quan trọng là đọc một cách biểu diễn rồi chuyển sang cách khác mà không thay đổi tập được mô tả.

| Cách mô tả | Ví dụ | Cách viết tương đương |
|---|---|---|
| Bằng lời | Các số nguyên chẵn từ 0 đến 8 | \(\{0,2,4,6,8\}\) |
| Liệt kê | \(\{1,3,5,7\}\) | \(\{x\in\mathbb{Z}\mid 1\leq x\leq 7,\ x\text{ lẻ}\}\) |
| Điều kiện | \(\{x\in\mathbb{Z}\mid x^2=9\}\) | \(\{-3,3\}\) |
| Khoảng | \([0,1)\) | \(\{x\in\mathbb{R}\mid 0\leq x<1\}\) |

Khi chuyển đổi, cần giữ nguyên miền. Ví dụ:

\[
\{x\in\mathbb{Z}\mid 0<x<4\}=\{1,2,3\},
\]

nhưng:

\[
\{x\in\mathbb{R}\mid 0<x<4\}
\]

chứa vô hạn số thực giữa 0 và 4. Bỏ mất ký hiệu miền \(\mathbb{Z}\) hoặc \(\mathbb{R}\) có thể làm thay đổi hoàn toàn tập hợp.

### Ví dụ: tập các mã trạng thái hợp lệ

Giả sử một giao thức dùng các mã số nguyên từ 100 đến 599. Ta có thể mô tả tập mã hợp lệ bằng lời:

“Tập các số nguyên từ 100 đến 599, kể cả hai đầu mút.”

Bằng ký hiệu điều kiện:

\[
Status=\{s\in\mathbb{Z}\mid 100\leq s\leq 599\}.
\]

Bằng khoảng nguyên hoặc liệt kê rút gọn:

\[
Status=\{100,101,102,\ldots,599\}.
\]

Ba cách mô tả có cùng ý nghĩa. Nếu miền là số thực thì khoảng `[100,599]` sẽ chứa các giá trị thập phân, không phù hợp với giả định mã trạng thái là số nguyên.

## 9. Ứng dụng của tập hợp trong khoa học máy tính

Tập hợp xuất hiện trong nhiều mô hình dữ liệu và thuật toán:

- **Miền đầu vào:** tập các giá trị mà hàm hoặc thuật toán chấp nhận, chẳng hạn tập số nguyên không âm.
- **Tập trạng thái:** tập mọi trạng thái hợp lệ của một hệ thống hoặc máy trạng thái.
- **Tập người dùng:** tập các tài khoản đã xác thực, tài khoản đang hoạt động hoặc tài khoản có một vai trò cụ thể.
- **Đồ thị:** tập đỉnh \(V\) và tập cạnh \(E\) được dùng để định nghĩa đồ thị \(G=(V,E)\).
- **Tập kết quả:** tập các giá trị mà một hàm có thể tạo ra hoặc một truy vấn có thể trả về.

Ví dụ, nếu \(U\) là tập tất cả tài khoản và \(Active(x)\) là điều kiện tài khoản đang hoạt động, tập tài khoản hoạt động được định nghĩa:

\[
A=\{x\in U\mid Active(x)\}.
\]

Nếu \(Admin(x)\) biểu diễn tài khoản có vai trò quản trị, ta có:

\[
Admins=\{x\in U\mid Admin(x)\}.
\]

Hai tập này có thể giao nhau hoặc một tập có thể là tập con của tập kia, tùy quy tắc phân quyền của hệ thống. Ta cần định nghĩa rõ điều kiện để có thể kiểm tra các quan hệ ấy.

Trong lập trình, kiểu `set` ở một số ngôn ngữ hiện thực hóa ý tưởng tập hợp: không lưu trùng phần tử và thường hỗ trợ kiểm tra phần tử có thuộc tập hay không. Cấu trúc thực thi có thể có quy tắc về kiểu dữ liệu, khả năng băm hoặc thứ tự duyệt riêng; những quy tắc triển khai đó không thay đổi ý nghĩa toán học của tập hợp.

## 10. Những lỗi thường gặp khi mô tả tập

| Lỗi | Cách hiểu đúng |
|---|---|
| Cho rằng thứ tự liệt kê làm thay đổi tập | \(\{1,2,3\}=\{3,2,1\}\). |
| Đếm phần tử lặp nhiều lần | Tập chỉ giữ các phần tử phân biệt; `{1,1,2}` có lực lượng 2. |
| Nhầm \(x\in A\) với \(A\subseteq B\) | Một bên là quan hệ phần tử, bên kia là quan hệ bao hàm giữa hai tập. |
| Nhầm \(\varnothing\) với \(\{\varnothing\}\) | Tập rỗng không có phần tử; tập chứa tập rỗng có đúng một phần tử. |
| Bỏ qua miền xác định | Cùng một điều kiện có thể tạo ra tập khác nhau trên số nguyên và số thực. |
| Dùng dấu ba chấm mà không có quy luật rõ | Người đọc không biết phần tử tiếp theo được xác định như thế nào. |
| Dùng tiêu chí mơ hồ | Một tập cần điều kiện kiểm tra được để xác định một đối tượng có thuộc tập hay không. |

## 11. Tự kiểm tra

**Câu 1.** Hai cách viết \(\{1,2,2,3\}\) và \(\{3,2,1\}\) có biểu diễn cùng một tập không? Vì sao?

**Gợi ý:** Có. Thứ tự không quan trọng và phần tử lặp chỉ được tính một lần; cả hai tập đều có các phần tử 1, 2, 3.

**Câu 2.** Với \(A=\{a,b\}\), biểu thức nào đúng: \(a\in A\), \(\{a\}\in A\) hay \(\{a\}\subseteq A\)?

**Gợi ý:** \(a\in A\) đúng; \(\{a\}\in A\) sai nếu `A` chỉ chứa hai phần tử `a` và `b`; \(\{a\}\subseteq A\) đúng vì phần tử duy nhất của `{a}` thuộc `A`.

**Câu 3.** Viết tập các số nguyên từ -2 đến 2 bằng ký hiệu điều kiện và bằng cách liệt kê.

**Gợi ý:** \(\{x\in\mathbb{Z}\mid -2\leq x\leq 2\}=\{-2,-1,0,1,2\}\).

**Câu 4.** Tập \(\{x\in\mathbb{Z}\mid x^2=2\}\) có bao nhiêu phần tử?

**Gợi ý:** Không có số nguyên nào bình phương bằng 2, nên đây là tập rỗng và có lực lượng 0.

**Câu 5.** Nếu \(A\subseteq B\) và \(B\subseteq A\), ta kết luận được điều gì?

**Gợi ý:** Hai tập có cùng phần tử, do đó \(A=B\).

**Câu 6.** Vì sao cần ghi rõ miền khi mô tả \(\{x\mid 0<x<1\}\)?

**Gợi ý:** Nếu miền là số nguyên thì tập rỗng; nếu miền là số thực thì tập chứa tất cả số thực nằm giữa 0 và 1. Miền quyết định các giá trị được xét.

## 12. Kết nối với các chủ đề tiếp theo

Tập hợp cung cấp ngôn ngữ để xác định miền của biến, nhóm đối tượng và điều kiện thành viên. Quan hệ được xây dựng từ các cặp phần tử của tích Descartes; hàm là một dạng quan hệ có quy tắc gán đầu ra duy nhất; đồ thị được mô tả bằng tập đỉnh và tập cạnh. Trong logic, phát biểu về mọi phần tử hoặc có ít nhất một phần tử đều được diễn đạt bằng lượng từ trên miền tập hợp.

Khi mô hình hóa một bài toán, hãy xác định miền trước, mô tả rõ điều kiện chọn phần tử và kiểm tra các ký hiệu thuộc, tập con, bằng nhau có đang được dùng đúng vai trò hay không. Một định nghĩa tập hợp chính xác giúp các bước suy luận và thuật toán phía sau có nền tảng rõ ràng.