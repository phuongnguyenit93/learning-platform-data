# Ma trận kề, ma trận liên thuộc và diễn giải quan hệ

Đồ thị có thể được mô tả bằng danh sách đỉnh và cạnh, nhưng khi cần tính toán trên máy tính hoặc nghiên cứu các quan hệ giữa nhiều đối tượng, biểu diễn bằng ma trận thường thuận tiện hơn. Hai cách biểu diễn cơ bản là **ma trận kề**, ghi nhận quan hệ giữa từng cặp đỉnh, và **ma trận liên thuộc**, ghi nhận quan hệ giữa đỉnh với cạnh.

Ma trận kề còn có thể được hiểu như ma trận của một quan hệ hai ngôi trên tập đỉnh. Cách nhìn này kết nối lý thuyết đồ thị với quan hệ, phép hợp thành quan hệ, đường đi và tính đạt tới trong toán rời rạc. Những cấu trúc đó hỗ trợ mô hình hóa mạng máy tính, liên kết giữa trang web, quan hệ phụ thuộc và nhiều bài toán trên dữ liệu.

## 1. Cố định thứ tự các đỉnh và cạnh

Trước khi lập ma trận, cần chọn thứ tự cho các đỉnh. Giả sử:

\[
V=\{v_1,v_2,\ldots,v_n\}.
\]

Hàng và cột thứ \(i\) của ma trận kề đều tương ứng với đỉnh \(v_i\). Nếu đồ thị có các cạnh:

\[
E=\{e_1,e_2,\ldots,e_m\},
\]

thì cột thứ \(j\) của ma trận liên thuộc tương ứng với cạnh \(e_j\).

Thứ tự này phải được giữ nhất quán trong toàn bộ phép tính. Nếu đổi thứ tự đỉnh, ma trận kề sẽ đổi thứ tự hàng và cột tương ứng, nhưng đồ thị được biểu diễn vẫn không thay đổi. Tương tự, đổi thứ tự cạnh chỉ hoán vị các cột của ma trận liên thuộc.

## 2. Ma trận kề của đồ thị vô hướng

Cho đồ thị vô hướng đơn \(G=(V,E)\) với \(n\) đỉnh. **Ma trận kề** \(A=(a_{ij})\) là ma trận vuông cấp \(n\), xác định bởi:

\[
a_{ij}=
\begin{cases}
1,&\text{nếu }\{v_i,v_j\}\in E,\\
0,&\text{nếu hai đỉnh không kề nhau.}
\end{cases}
\]

Vì cạnh vô hướng không có hướng nên nếu \(v_i\) kề \(v_j\), thì \(v_j\) cũng kề \(v_i\). Do đó:

\[
A=A^{T}.
\]

Đồ thị đơn không có khuyên (cạnh nối một đỉnh với chính nó), vì vậy các phần tử trên đường chéo chính bằng 0:

\[
a_{ii}=0.
\]

### Ví dụ

Xét đồ thị có:

\[
V=\{A,B,C,D\},\qquad
E=\{\{A,B\},\{A,C\},\{B,C\},\{C,D\}\}.
\]

Theo thứ tự đỉnh \(A,B,C,D\), ma trận kề là:

\[
A=
\begin{bmatrix}
0&1&1&0\\
1&0&1&0\\
1&1&0&1\\
0&0&1&0
\end{bmatrix}.
\]

Chẳng hạn, \(a_{13}=1\) vì \(A\) kề \(C\), còn \(a_{14}=0\) vì \(A\) không kề \(D\).

### Đọc bậc đỉnh từ ma trận kề

Trong đồ thị vô hướng đơn, tổng các phần tử trên hàng \(i\) bằng bậc của đỉnh \(v_i\):

\[
\deg(v_i)=\sum_{j=1}^{n}a_{ij}.
\]

Với ví dụ trên:

\[
\deg(A)=2,\quad
\deg(B)=2,\quad
\deg(C)=3,\quad
\deg(D)=1.
\]

Tổng tất cả các phần tử của ma trận kề bằng hai lần số cạnh, vì mỗi cạnh \(\{v_i,v_j\}\) được ghi ở cả \(a_{ij}\) và \(a_{ji}\):

\[
\sum_{i=1}^{n}\sum_{j=1}^{n}a_{ij}=2|E|.
\]

Đây là dạng ma trận của định lý bắt tay:

\[
\sum_{v\in V}\deg(v)=2|E|.
\]

## 3. Ma trận kề của đồ thị có hướng

Với đồ thị có hướng, mỗi cạnh là một cung có thứ tự. Ta quy ước \(a_{ij}=1\) nếu có cung đi từ \(v_i\) đến \(v_j\):

\[
a_{ij}=
\begin{cases}
1,&\text{nếu }(v_i,v_j)\in E,\\
0,&\text{nếu không có cung từ }v_i\text{ đến }v_j.
\end{cases}
\]

Ma trận kề của đồ thị có hướng nói chung không đối xứng. Phần tử \(a_{ij}\) mô tả cung \(v_i\to v_j\), còn \(a_{ji}\) mô tả cung ngược \(v_j\to v_i\); hai cung này là hai khả năng riêng biệt.

Với quy ước hàng là đỉnh xuất phát và cột là đỉnh đích:

- Tổng hàng \(i\) là bậc ra của \(v_i\), ký hiệu \(\deg^+(v_i)\).
- Tổng cột \(j\) là bậc vào của \(v_j\), ký hiệu \(\deg^-(v_j)\).

\[
\deg^+(v_i)=\sum_j a_{ij},
\qquad
\deg^-(v_j)=\sum_i a_{ij}.
\]

Ví dụ, xét các cung \(A\to B\), \(A\to C\), \(B\to C\) và \(C\to A\). Theo thứ tự \(A,B,C\):

\[
A=
\begin{bmatrix}
0&1&1\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Đỉnh \(A\) có bậc ra 2 và bậc vào 1. Tổng bậc ra bằng tổng bậc vào và đều bằng số cung:

\[
\sum_{v\in V}\deg^+(v)
=\sum_{v\in V}\deg^-(v)=|E|.
\]

Nếu đồ thị có nhiều cung cùng hướng giữa một cặp đỉnh, có thể dùng ma trận kề với \(a_{ij}\) là số cung từ \(v_i\) đến \(v_j\), thay vì chỉ dùng 0 và 1. Với đồ thị có trọng số, \(a_{ij}\) thường lưu trọng số của cạnh hoặc cung; khi không có liên kết, cần một quy ước riêng để phân biệt với trọng số 0.

## 4. Ma trận liên thuộc đỉnh–cạnh

Ma trận kề tập trung vào từng cặp đỉnh. **Ma trận liên thuộc** biểu diễn quan hệ giữa đỉnh và cạnh. Với đồ thị vô hướng, ma trận liên thuộc \(B=(b_{ij})\) có \(n\) hàng và \(m\) cột:

\[
b_{ij}=
\begin{cases}
1,&\text{nếu đỉnh }v_i\text{ là đầu mút của cạnh }e_j,\\
0,&\text{nếu không.}
\end{cases}
\]

Với đồ thị vô hướng đơn, mỗi cạnh có đúng hai đầu mút khác nhau, nên mỗi cột có đúng hai số 1.

### Ví dụ

Vẫn dùng đồ thị có các cạnh:

\[
e_1=\{A,B\},\quad
e_2=\{A,C\},\quad
e_3=\{B,C\},\quad
e_4=\{C,D\}.
\]

Theo thứ tự hàng \(A,B,C,D\) và cột \(e_1,e_2,e_3,e_4\), ma trận liên thuộc là:

\[
B=
\begin{bmatrix}
1&1&0&0\\
1&0&1&0\\
0&1&1&1\\
0&0&0&1
\end{bmatrix}.
\]

Cột thứ nhất có số 1 tại hàng \(A\) và \(B\), cho biết cạnh \(e_1\) nối hai đỉnh này. Hàng thứ ba có ba số 1, cho biết đỉnh \(C\) thuộc ba cạnh.

### Đọc bậc đỉnh từ ma trận liên thuộc

Trong đồ thị vô hướng đơn:

\[
\deg(v_i)=\sum_{j=1}^{m}b_{ij}.
\]

Vì mỗi cạnh có hai đầu mút nên:

\[
\sum_{i=1}^{n}\sum_{j=1}^{m}b_{ij}=2m=2|E|.
\]

Như vậy, tổng hàng của ma trận liên thuộc cho bậc đỉnh, còn tổng cột bằng 2 trong trường hợp đồ thị vô hướng đơn.

Với đa đồ thị có cạnh song song, mỗi cạnh vẫn có cột riêng. Hai cột có thể giống nhau nếu hai cạnh nối cùng một cặp đỉnh. Vì vậy ma trận liên thuộc vẫn giữ được thông tin về từng cạnh, trong khi ma trận kề dạng đếm chỉ ghi số lượng cạnh giữa hai đỉnh.

Nếu có khuyên, cần nêu quy ước rõ ràng. Theo quy ước bậc đỉnh của đồ thị vô hướng, một khuyên đóng góp 2 vào bậc của đỉnh. Ma trận liên thuộc 0–1 thường ghi một số 1 tại đỉnh mang khuyên; khi đó tổng hàng không còn trực tiếp bằng bậc nếu không điều chỉnh. Có thể ghi giá trị 2 cho ô tương ứng để phản ánh quy ước này.

## 5. Ma trận liên thuộc có hướng

Đối với đồ thị có hướng, có thể dùng ma trận liên thuộc có dấu. Mỗi cung được định hướng từ đỉnh xuất phát (tail) đến đỉnh đích (head). Ta quy ước:

\[
b_{ij}=
\begin{cases}
-1,&v_i\text{ là đỉnh xuất phát của }e_j,\\
+1,&v_i\text{ là đỉnh đích của }e_j,\\
0,&v_i\text{ không thuộc cung }e_j.
\end{cases}
\]

Với một cung không phải khuyên, cột tương ứng có đúng một giá trị \(-1\) và một giá trị \(+1\). Tổng các phần tử trong mỗi cột bằng 0.

Ví dụ, với ba cung \(A\to B\), \(A\to C\), \(B\to C\), theo thứ tự hàng \(A,B,C\) và cột \(e_1,e_2,e_3\):

\[
B=
\begin{bmatrix}
-1&-1&0\\
+1&0&-1\\
0&+1&+1
\end{bmatrix}.
\]

Nếu một vectơ \(x\) gán giá trị dòng cho mỗi cung, tích \(Bx\) biểu diễn cân bằng dòng tại các đỉnh theo quy ước dấu đã chọn: giá trị âm tương ứng với dòng ròng đi ra, giá trị dương tương ứng với dòng ròng đi vào. Đây là nền tảng cho mô hình luồng trên mạng.

Với khuyên có hướng, đỉnh xuất phát và đỉnh đích trùng nhau nên hai dấu triệt tiêu tại cùng một hàng; cột liên thuộc có thể trở thành cột 0. Vì vậy, nếu cần lưu riêng khuyên, phải giữ thông tin đó trong cấu trúc cạnh hoặc quy ước biểu diễn bổ sung.

## 6. Diễn giải ma trận kề như ma trận của một quan hệ

Một **quan hệ hai ngôi** \(R\) trên tập \(V\) là tập con của tích Descartes:

\[
R\subseteq V\times V.
\]

Khi thứ tự các phần tử của \(V\) đã được cố định, ta xây dựng ma trận quan hệ \(M_R=(r_{ij})\):

\[
r_{ij}=
\begin{cases}
1,&(v_i,v_j)\in R,\\
0,&(v_i,v_j)\notin R.
\end{cases}
\]

Đây chính là ma trận kề của đồ thị có hướng biểu diễn quan hệ \(R\). Mỗi cặp \((v_i,v_j)\) tương ứng với một khả năng có quan hệ từ \(v_i\) đến \(v_j\).

Với đồ thị vô hướng đơn, quan hệ kề là đối xứng và không có phần tử tự liên hệ:

\[
r_{ij}=r_{ji},\qquad r_{ii}=0.
\]

Ngược lại, một ma trận 0–1 đối xứng có đường chéo bằng 0 xác định một đồ thị vô hướng đơn trên tập đỉnh đã chọn.

### Các tính chất của quan hệ nhìn qua ma trận

Với ma trận 0–1 biểu diễn quan hệ trên \(V\):

| Tính chất | Diễn giải bằng ma trận |
|---|---|
| Phản xạ | Mọi phần tử đường chéo chính đều bằng 1 |
| Phi phản xạ | Mọi phần tử đường chéo chính đều bằng 0 |
| Đối xứng | \(M_R=M_R^T\) |
| Phản đối xứng | Với \(i\neq j\), không đồng thời có \(r_{ij}=1\) và \(r_{ji}=1\) |
| Bắc cầu | Nếu \(r_{ij}=1\) và \(r_{jk}=1\), thì \(r_{ik}=1\) với mọi \(i,j,k\) |

Một quan hệ tương đương là quan hệ vừa phản xạ, đối xứng, vừa bắc cầu. Các lớp tương đương của nó tạo thành một phân hoạch của tập \(V\). Đây là cách chuyển một quan hệ thành các nhóm phần tử có cùng đặc trưng.

## 7. Phép nhân ma trận và đường đi

Ma trận kề cho phép đọc thông tin về đường đi bằng phép nhân ma trận.

### Nhân ma trận thông thường

Với ma trận kề \(A\), phần tử \((i,j)\) của \(A^2\) là:

\[
(A^2)_{ij}=\sum_{k=1}^{n}a_{ik}a_{kj}.
\]

Mỗi tích \(a_{ik}a_{kj}\) bằng 1 khi có cạnh hoặc cung \(v_i\to v_k\) và \(v_k\to v_j\). Vì vậy \((A^2)_{ij}\) đếm số hành trình độ dài 2 từ \(v_i\) đến \(v_j\), tức số cách chọn đỉnh trung gian \(v_k\).

Tổng quát, với \(t\geq1\):

\[
(A^t)_{ij}
=\text{số walk độ dài }t\text{ từ }v_i\text{ đến }v_j.
\]

Ở đây, walk là dãy đỉnh mà hai đỉnh liên tiếp được nối bởi cạnh hoặc cung; walk có thể lặp lại đỉnh và cạnh. Vì thế số walk không nhất thiết bằng số đường đi đơn.

### Ví dụ nhỏ

Với đồ thị có hướng \(A\to B\), \(A\to C\), \(B\to C\), \(C\to A\), ma trận kề là:

\[
A=
\begin{bmatrix}
0&1&1\\
0&0&1\\
1&0&0
\end{bmatrix}.
\]

Bình phương ma trận:

\[
A^2=
\begin{bmatrix}
1&0&1\\
1&0&0\\
0&1&1
\end{bmatrix}.
\]

Phần tử \((A^2)_{11}=1\) cho biết có một walk độ dài 2 từ \(A\) về \(A\), cụ thể là \(A\to C\to A\). Phần tử \((A^2)_{13}=1\) ghi nhận walk \(A\to B\to C\).

### Nhân Boolean và tính đạt tới

Nếu chỉ cần biết có hay không một walk, ta dùng phép nhân Boolean. Trong phép này:

- Phép cộng được thay bằng phép OR (\(\lor\)).
- Phép nhân được thay bằng phép AND (\(\land\)).

Tích Boolean của hai ma trận \(P,Q\) có phần tử:

\[
(P\odot Q)_{ij}
=\bigvee_{k=1}^{n}(p_{ik}\land q_{kj}).
\]

Phần tử này bằng 1 khi tồn tại ít nhất một đỉnh trung gian \(v_k\) sao cho có bước từ \(v_i\) đến \(v_k\), rồi từ \(v_k\) đến \(v_j\). Lũy thừa Boolean bậc \(t\) của ma trận kề cho biết có walk độ dài đúng \(t\) hay không.

Nếu cần xác định mọi cặp đỉnh có thể đi tới nhau bằng walk có độ dài bất kỳ, có thể lấy hợp Boolean của:

\[
I\lor A\lor A^{[2]}\lor\cdots\lor A^{[n-1]},
\]

trong đó \(A^{[t]}\) là lũy thừa Boolean và \(I\) là ma trận đơn vị. Với hai đỉnh khác nhau có thể đi tới nhau, luôn tồn tại một đường đi đơn dài không quá \(n-1\), vì đường đi đơn không lặp đỉnh. Nếu chỉ xét khả năng đi tới giữa hai đỉnh khác nhau thì có thể bỏ \(I\); nếu muốn quan hệ đạt tới phản xạ, giữ \(I\).

## 8. So sánh ma trận kề và ma trận liên thuộc

| Đặc điểm | Ma trận kề | Ma trận liên thuộc |
|---|---|---|
| Kích thước | \(n\times n\) | \(n\times m\) |
| Mô tả | Quan hệ giữa cặp đỉnh | Quan hệ giữa đỉnh và cạnh |
| Cách đọc | Ô \((i,j)\) cho biết liên kết từ \(v_i\) đến \(v_j\) | Ô \((i,j)\) cho biết \(v_i\) có thuộc cạnh \(e_j\) hay không |
| Bậc đỉnh | Tổng hàng (vô hướng); tổng hàng/cột (có hướng) | Tổng hàng theo quy ước liên thuộc |
| Thông tin cạnh song song | Có thể lưu số cạnh trong ô | Mỗi cạnh có cột riêng |
| Không gian lưu trữ | \(O(n^2)\) | \(O(nm)\) nếu lưu ma trận đầy đủ |

Ma trận kề thuận tiện khi cần kiểm tra nhanh hai đỉnh có kề nhau không hoặc thực hiện phép nhân ma trận. Ma trận liên thuộc thuận tiện khi cần làm việc trực tiếp với tập cạnh, mô hình luồng hoặc mô tả cấu trúc đỉnh–cạnh.

Với đồ thị thưa có rất nhiều đỉnh nhưng ít cạnh, cả hai ma trận đầy đủ có thể tốn bộ nhớ. Danh sách kề hoặc danh sách cạnh thường tiết kiệm hơn. Ma trận vẫn hữu ích về mặt toán học và trong những phép tính đại số trên đồ thị.

## 9. Biểu diễn bằng chương trình

Đoạn mã sau tạo ma trận kề của một đồ thị vô hướng đơn từ danh sách cạnh. Mỗi đỉnh được ánh xạ thành một chỉ số trong ma trận.

~~~python
def adjacency_matrix(vertices, edges):
    index = {vertex: i for i, vertex in enumerate(vertices)}
    n = len(vertices)
    matrix = [[0] * n for _ in range(n)]

    for u, v in edges:
        i, j = index[u], index[v]
        matrix[i][j] = 1
        matrix[j][i] = 1

    return matrix


vertices = ["A", "B", "C", "D"]
edges = [("A", "B"), ("A", "C"), ("B", "C"), ("C", "D")]
for row in adjacency_matrix(vertices, edges):
    print(row)
~~~

Để tạo ma trận liên thuộc, ta dùng một cột cho mỗi cạnh:

~~~python
def incidence_matrix(vertices, edges):
    index = {vertex: i for i, vertex in enumerate(vertices)}
    matrix = [[0] * len(edges) for _ in vertices]

    for edge_index, (u, v) in enumerate(edges):
        matrix[index[u]][edge_index] = 1
        matrix[index[v]][edge_index] = 1

    return matrix
~~~

Hai đoạn mã giả định đồ thị vô hướng đơn, không có khuyên. Nếu xử lý đa đồ thị, cần giữ từng cạnh song song trong danh sách riêng; nếu xử lý đồ thị có hướng, ma trận kề chỉ ghi ô từ đỉnh xuất phát đến đỉnh đích và ma trận liên thuộc có dấu dùng \(-1,+1\) theo quy ước đã nêu.

## 10. Ứng dụng và lỗi thường gặp

### Ứng dụng

- **Mạng máy tính:** ma trận kề mô tả thiết bị nào kết nối trực tiếp với thiết bị nào; bậc ra và bậc vào có thể mô tả số kết nối gửi và nhận trong mạng có hướng.
- **Mạng xã hội:** quan hệ theo dõi có hướng được biểu diễn bằng ma trận không nhất thiết đối xứng; quan hệ bạn bè hai chiều thường tạo ma trận đối xứng.
- **Quan hệ phụ thuộc:** nếu một tác vụ phụ thuộc vào tác vụ khác, ma trận kề của đồ thị có hướng biểu diễn các phụ thuộc trực tiếp; phép nhân Boolean hỗ trợ phân tích phụ thuộc gián tiếp.
- **Phân tích luồng:** ma trận liên thuộc có dấu mô tả cân bằng luồng tại các đỉnh trong mạng.
- **Phân nhóm theo quan hệ tương đương:** các lớp tương đương là các khối của một phân hoạch, có thể được suy ra từ quan hệ được biểu diễn bằng ma trận.

### Lỗi thường gặp

- **Đổi thứ tự đỉnh nhưng quên đổi hàng và cột:** mọi chỉ số trong ma trận phải theo cùng một thứ tự đỉnh.
- **Coi ma trận kề của đồ thị có hướng là đối xứng:** chỉ có đồ thị vô hướng mới bắt buộc đối xứng.
- **Nhầm tổng hàng và tổng cột:** với quy ước hàng là đỉnh xuất phát, hàng cho bậc ra và cột cho bậc vào.
- **Nhầm ma trận liên thuộc với ma trận kề:** ma trận liên thuộc có cột tương ứng với cạnh, nên kích thước là \(n\times m\).
- **Bỏ qua cạnh song song:** trong đa đồ thị, mỗi cạnh cần được giữ riêng nếu dùng ma trận liên thuộc; ma trận kề có thể lưu số cạnh thay vì giá trị 0–1.
- **Dùng phép nhân số học khi chỉ cần tồn tại:** nhân ma trận thông thường đếm số walk; nhân Boolean chỉ ghi nhận có ít nhất một walk.
- **Đồng nhất walk với đường đi đơn:** walk có thể lặp đỉnh, còn đường đi đơn không lặp đỉnh.

## 11. Bài tập tự kiểm tra

**Bài 1.** Đồ thị vô hướng đơn có thứ tự đỉnh \(A,B,C\) và các cạnh \(\{A,B\}\), \(\{B,C\}\). Hãy viết ma trận kề và xác định bậc từng đỉnh.

**Đáp án:**

\[
A=
\begin{bmatrix}
0&1&0\\
1&0&1\\
0&1&0
\end{bmatrix},
\qquad
\deg(A)=1,\ \deg(B)=2,\ \deg(C)=1.
\]

**Bài 2.** Đồ thị có hướng có các cung \(A\to B\), \(C\to B\), \(B\to C\). Theo thứ tự \(A,B,C\), hãy xác định bậc vào và bậc ra.

**Đáp án:** Ma trận kề là:

\[
A=
\begin{bmatrix}
0&1&0\\
0&0&1\\
0&1&0
\end{bmatrix}.
\]

Bậc ra lần lượt là \(1,1,1\); bậc vào lần lượt là \(0,2,1\).

**Bài 3.** Một đồ thị vô hướng đơn có 5 đỉnh và 4 cạnh. Tổng tất cả các phần tử của ma trận kề bằng bao nhiêu?

**Đáp án:** \(2|E|=2\cdot4=8\).

**Bài 4.** Một đồ thị vô hướng đơn có 4 đỉnh và 3 cạnh. Ma trận liên thuộc đầy đủ có kích thước bao nhiêu và có bao nhiêu số 1?

**Đáp án:** Ma trận có kích thước \(4\times3\). Mỗi cột có hai số 1 nên toàn ma trận có \(2\cdot3=6\) số 1.

**Bài 5.** Cho quan hệ \(R\) trên tập \(\{1,2,3\}\) với \(R=\{(1,1),(2,2),(3,3),(1,2),(2,1)\}\). Hãy viết ma trận quan hệ và xác định các tính chất phản xạ, đối xứng.

**Đáp án:**

\[
M_R=
\begin{bmatrix}
1&1&0\\
1&1&0\\
0&0&1
\end{bmatrix}.
\]

Đường chéo chính toàn 1 nên quan hệ phản xạ. Ma trận đối xứng qua đường chéo chính nên quan hệ đối xứng.

**Bài 6.** Trong một đồ thị có hướng, nếu \((A^2)_{ij}=3\), điều đó cho biết điều gì?

**Đáp án:** Có đúng 3 walk độ dài 2 từ đỉnh \(v_i\) đến đỉnh \(v_j\), tức có 3 lựa chọn đỉnh trung gian tạo thành hai cung liên tiếp.

Khi đọc hoặc xây dựng ma trận đồ thị, hãy xác định loại đồ thị, thứ tự đỉnh, thứ tự cạnh và ý nghĩa của từng phần tử trước khi tính toán. Nhờ vậy, ma trận kề, ma trận liên thuộc và ma trận quan hệ trở thành những biểu diễn nhất quán để phân tích cấu trúc đồ thị.
