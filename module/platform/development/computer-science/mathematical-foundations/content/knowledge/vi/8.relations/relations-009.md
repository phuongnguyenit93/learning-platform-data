# Bao đóng phản xạ, đối xứng và bắc cầu

Một quan hệ trên tập \(A\) có thể thiếu một số cặp cần thiết để thỏa mãn tính phản xạ, đối xứng hoặc bắc cầu. **Bao đóng** của quan hệ là quan hệ nhỏ nhất chứa quan hệ ban đầu và có thêm tính chất đang yêu cầu. Ta tạo bao đóng bằng cách bổ sung những cặp có thứ tự còn thiếu, đồng thời giữ lại mọi cặp vốn có.

Ba loại bao đóng thường gặp là:

- **Bao đóng phản xạ:** bổ sung mọi cặp \((a,a)\) để mỗi phần tử có quan hệ với chính nó.
- **Bao đóng đối xứng:** bổ sung cặp đảo \((b,a)\) mỗi khi đã có \((a,b)\).
- **Bao đóng bắc cầu:** bổ sung \((a,c)\) khi có thể đi từ \(a\) đến \(c\) qua một hoặc nhiều bước quan hệ.

Các phép xây dựng này có ý nghĩa trực tiếp trong khoa học máy tính. Chúng giúp mô hình hóa khả năng đạt tới trong đồ thị, quan hệ phụ thuộc, kết nối hai chiều, và các nhóm đối tượng tương đương.

Bài học thuộc module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc. Sau bài học, người học có thể:

- Nhận biết tính phản xạ, đối xứng và bắc cầu của một quan hệ.
- Xây dựng bao đóng nhỏ nhất cho từng tính chất.
- Giải thích vì sao công thức bao đóng chứa quan hệ ban đầu, thỏa tính chất và là nhỏ nhất.
- Tính bao đóng bắc cầu bằng phép hợp thành quan hệ hoặc thuật toán trên ma trận kề.
- Phân biệt bao đóng bắc cầu \(R^+\) với bao đóng phản xạ bắc cầu \(R^*\).
- Kết hợp các bao đóng để xây dựng quan hệ tương đương và ứng dụng vào bài toán đồ thị.

## 1. Quan hệ và ba tính chất cần bao đóng

Trong bài học này, \(A\) là một tập hợp và \(R\) là quan hệ hai ngôi trên \(A\), nghĩa là:

\[
R\subseteq A\times A.
\]

Nếu \((a,b)\in R\), ta cũng viết \(aRb\), đọc là “\(a\) có quan hệ \(R\) với \(b\)”.

Ba tính chất được xét:

### 1.1. Tính phản xạ

Quan hệ \(R\) **phản xạ** nếu mọi phần tử đều có quan hệ với chính nó:

\[
\forall a\in A,\quad (a,a)\in R.
\]

Ví dụ, quan hệ “bằng” trên tập số nguyên là phản xạ vì \(a=a\) với mọi số nguyên \(a\).

Quan hệ “nhỏ hơn” trên số nguyên không phản xạ, vì không có số nguyên nào nhỏ hơn chính nó.

### 1.2. Tính đối xứng

Quan hệ \(R\) **đối xứng** nếu:

\[
\forall a,b\in A,\quad
(a,b)\in R\Rightarrow(b,a)\in R.
\]

Ví dụ, quan hệ “có cùng ngày sinh” là đối xứng: nếu người \(a\) có cùng ngày sinh với người \(b\), thì \(b\) cũng có cùng ngày sinh với \(a\).

Quan hệ “là cha/mẹ của” không đối xứng: nếu \(a\) là cha/mẹ của \(b\), thì \(b\) không vì thế mà là cha/mẹ của \(a\).

### 1.3. Tính bắc cầu

Quan hệ \(R\) **bắc cầu** nếu:

\[
\forall a,b,c\in A,\quad
(a,b)\in R\land(b,c)\in R
\Rightarrow(a,c)\in R.
\]

Ví dụ, quan hệ “nhỏ hơn” trên số nguyên là bắc cầu: nếu \(a<b\) và \(b<c\), thì \(a<c\).

Quan hệ “là bạn trực tiếp của” trong một mạng xã hội không nhất thiết bắc cầu. Nếu \(a\) là bạn của \(b\) và \(b\) là bạn của \(c\), chưa chắc \(a\) là bạn của \(c\).

### 1.4. Bao đóng là gì?

Với một tính chất \(P\), **bao đóng của \(R\) theo tính chất \(P\)** là quan hệ \(S\) thỏa mãn:

1. \(R\subseteq S\): giữ nguyên mọi cặp ban đầu.
2. \(S\) có tính chất \(P\).
3. Với mọi quan hệ \(T\) chứa \(R\) và có tính chất \(P\), ta có \(S\subseteq T\).

Điều kiện thứ ba thể hiện tính **nhỏ nhất theo quan hệ bao hàm**. Ta chỉ thêm những cặp bắt buộc để đạt tính chất, không thêm tùy ý những cặp không cần thiết.

## 2. Bao đóng phản xạ

Bao đóng phản xạ của \(R\) là quan hệ nhận được bằng cách thêm tất cả cặp \((a,a)\) còn thiếu trên tập \(A\).

Đặt:

\[
I_A=\{(a,a)\mid a\in A\}
\]

là **quan hệ đồng nhất** trên \(A\). Khi đó:

\[
\boxed{R_{\mathrm{ref}}=R\cup I_A}
\]

### 2.1. Ví dụ

Cho:

\[
A=\{a,b,c,d\}
\]

và:

\[
R=\{(a,b),(b,c),(c,d)\}.
\]

Quan hệ \(R\) chưa phản xạ vì thiếu các cặp \((a,a)\), \((b,b)\), \((c,c)\), \((d,d)\).

Ta có:

\[
I_A=\{(a,a),(b,b),(c,c),(d,d)\}.
\]

Do đó:

\[
\begin{aligned}
R_{\mathrm{ref}}=\{&
(a,b),(b,c),(c,d),\\
&(a,a),(b,b),(c,c),(d,d)\}.
\end{aligned}
\]

Mọi phần tử trong \(A\) đều có cặp tự liên hệ, nên \(R_{\mathrm{ref}}\) phản xạ.

### 2.2. Vì sao đây là bao đóng nhỏ nhất?

- \(R_{\mathrm{ref}}\) chứa \(R\), vì phép hợp không loại bỏ cặp ban đầu.
- \(R_{\mathrm{ref}}\) phản xạ, vì đã thêm mọi cặp trong \(I_A\).
- Nếu \(T\) là một quan hệ phản xạ chứa \(R\), thì \(T\) bắt buộc chứa mọi cặp \((a,a)\) với \(a\in A\). Vì vậy \(T\) chứa cả \(R\cup I_A\).

Suy ra \(R_{\mathrm{ref}}\subseteq T\) với mọi quan hệ phản xạ \(T\) chứa \(R\). Đây chính là tính nhỏ nhất.

### 2.3. Khi nào cần bao đóng phản xạ?

Bao đóng phản xạ phù hợp khi mô hình yêu cầu mỗi đối tượng tự liên hệ với chính nó:

- Quan hệ “có thể đạt tới” nếu cho phép đứng yên mà không đi qua cạnh nào.
- Quan hệ tương đương cần bao gồm mỗi phần tử trong lớp của chính nó.
- Quan hệ thứ tự cần thỏa điều kiện mọi phần tử nhỏ hơn hoặc bằng chính nó.
- Mô hình trạng thái cần biểu diễn thao tác không làm thay đổi trạng thái.

Cần phân biệt việc thêm cặp \((a,a)\) theo yêu cầu toán học với việc một đồ thị ban đầu có vòng lặp tại đỉnh \(a\). Bao đóng phản xạ chủ động thêm vòng lặp cho mọi đỉnh, kể cả khi đồ thị chưa có cạnh tự nối.

## 3. Bao đóng đối xứng

Bao đóng đối xứng của \(R\) được tạo bằng cách bổ sung cặp đảo cho mọi cặp đã có.

Quan hệ đảo (quan hệ nghịch đảo) của \(R\) được định nghĩa:

\[
R^{-1}=\{(b,a)\mid(a,b)\in R\}.
\]

Khi đó:

\[
\boxed{R_{\mathrm{sym}}=R\cup R^{-1}}
\]

### 3.1. Ví dụ

Với:

\[
R=\{(a,b),(b,c),(c,d)\},
\]

ta có:

\[
R^{-1}=\{(b,a),(c,b),(d,c)\}.
\]

Vì vậy:

\[
\begin{aligned}
R_{\mathrm{sym}}=\{&
(a,b),(b,a),\\
&(b,c),(c,b),\\
&(c,d),(d,c)\}.
\end{aligned}
\]

Mỗi cặp có trong quan hệ đều có cặp đảo tương ứng. Do đó quan hệ mới đối xứng.

### 3.2. Vì sao đây là bao đóng nhỏ nhất?

- \(R_{\mathrm{sym}}\) chứa \(R\).
- Nếu \((a,b)\in R_{\mathrm{sym}}\), thì cặp \((b,a)\) cũng thuộc \(R_{\mathrm{sym}}\): nếu cặp ban đầu đến từ \(R\), cặp đảo nằm trong \(R^{-1}\); nếu cặp đến từ \(R^{-1}\), cặp đảo nằm trong \(R\).
- Nếu \(T\) đối xứng và chứa \(R\), thì với mọi \((a,b)\in R\), tính đối xứng buộc \((b,a)\in T\). Vì vậy \(T\) chứa \(R^{-1}\) và chứa \(R\cup R^{-1}\).

Do đó \(R_{\mathrm{sym}}\) là quan hệ đối xứng nhỏ nhất chứa \(R\).

### 3.3. Biểu diễn bằng đồ thị

Một quan hệ hai ngôi có thể biểu diễn bằng đồ thị có hướng: mỗi phần tử là một đỉnh và \((a,b)\) là một cạnh có hướng từ \(a\) đến \(b\).

Bao đóng đối xứng bổ sung cạnh ngược chiều cho mỗi cạnh hiện có. Trong ví dụ trên, các cạnh:

\[
a\to b,\quad b\to c,\quad c\to d
\]

được bổ sung thành:

\[
a\leftrightarrow b,\quad
b\leftrightarrow c,\quad
c\leftrightarrow d.
\]

Các cạnh hai chiều biểu thị quan hệ có thể đi theo cả hai hướng. Tuy nhiên, bao đóng đối xứng chưa bảo đảm tính bắc cầu: từ \(aRb\) và \(bRc\), ta vẫn chưa bắt buộc có \(aRc\).

## 4. Bao đóng bắc cầu

Bao đóng bắc cầu bổ sung những cặp cần thiết để mọi đường đi gồm nhiều bước được rút gọn thành một quan hệ trực tiếp giữa điểm đầu và điểm cuối.

Với quan hệ \(R\), định nghĩa lũy thừa quan hệ:

\[
R^1=R
\]

và:

\[
R^{n+1}=R^n\circ R.
\]

Ở đây, hợp thành quan hệ được hiểu là:

\[
(a,c)\in P\circ Q
\iff
\exists b\in A:
(a,b)\in P\land(b,c)\in Q.
\]

Nói cách khác, \((a,c)\in R^2\) nếu có một phần tử \(b\) sao cho \(aRb\) và \(bRc\).

Bao đóng bắc cầu là:

\[
\boxed{
R^+=\bigcup_{n\geq1}R^n
=R\cup R^2\cup R^3\cup\cdots
}
\]

Nó chứa mọi cặp \((a,c)\) mà có một đường đi từ \(a\) đến \(c\) gồm ít nhất một bước quan hệ.

### 4.1. Ví dụ tính bao đóng bắc cầu

Cho:

\[
A=\{a,b,c,d\}
\]

và:

\[
R=\{(a,b),(b,c),(c,d)\}.
\]

Các cặp ban đầu biểu diễn ba bước:

\[
a\to b,\qquad b\to c,\qquad c\to d.
\]

Từ đường đi hai bước, ta bổ sung:

\[
(a,c),\qquad(b,d).
\]

Từ đường đi ba bước, ta bổ sung:

\[
(a,d).
\]

Vì vậy:

\[
\boxed{
R^+=\{
(a,b),(b,c),(c,d),
(a,c),(b,d),(a,d)
\}
}
\]

Quan hệ này bắc cầu. Ví dụ, có \((a,b)\) và \((b,c)\), nên đã có \((a,c)\); có \((a,c)\) và \((c,d)\), nên đã có \((a,d)\).

### 4.2. Vì sao đây là bao đóng nhỏ nhất?

Ta cần chứng minh ba điều kiện.

**Thứ nhất, \(R^+\) chứa \(R\).**

Vì \(R^1=R\) là một thành phần của hợp:

\[
R\subseteq R^+.
\]

**Thứ hai, \(R^+\) bắc cầu.**

Giả sử \((a,b)\in R^+\) và \((b,c)\in R^+\). Khi đó tồn tại \(i,j\geq1\) sao cho:

\[
(a,b)\in R^i,\qquad(b,c)\in R^j.
\]

Theo định nghĩa hợp thành:

\[
(a,c)\in R^{i+j}.
\]

Vì \(i+j\geq1\), ta có \((a,c)\in R^+\). Do đó \(R^+\) bắc cầu.

**Thứ ba, \(R^+\) là nhỏ nhất.**

Giả sử \(T\) là một quan hệ bắc cầu chứa \(R\). Vì \(R\subseteq T\), ta có \(R^1\subseteq T\).

Dùng tính bắc cầu, nếu \(R^k\subseteq T\) thì \(R^{k+1}=R^k\circ R\subseteq T\). Theo quy nạp, mọi \(R^k\) đều nằm trong \(T\).

Vì thế:

\[
R^+=\bigcup_{k\geq1}R^k\subseteq T.
\]

Vậy \(R^+\) là bao đóng bắc cầu nhỏ nhất chứa \(R\).

### 4.3. Bao đóng bắc cầu không nhất thiết phản xạ

Trong ví dụ đường đi \(a\to b\to c\to d\), không có đường đi nào quay lại một đỉnh đã đi qua. Vì vậy \(R^+\) không chứa các cặp:

\[
(a,a),(b,b),(c,c),(d,d).
\]

Do đó \(R^+\) không phản xạ.

Nếu một đỉnh nằm trên một chu trình có độ dài dương, bao đóng bắc cầu sẽ chứa cặp tự liên hệ của đỉnh đó. Chẳng hạn, nếu có \(aRb\) và \(bRa\), thì \((a,a)\in R^2\).

Điều này cho thấy bao đóng bắc cầu chỉ thêm các cặp có đường đi dương tính; nó không tự động thêm cặp tự liên hệ cho mọi phần tử.

## 5. Phân biệt \(R^+\) và \(R^*\)

Trong nhiều tài liệu, ta gặp hai ký hiệu:

- \(R^+\): bao đóng bắc cầu, ứng với đường đi có ít nhất một bước.
- \(R^*\): bao đóng phản xạ bắc cầu, ứng với đường đi có thể có không bước nào.

Bao đóng phản xạ bắc cầu được định nghĩa:

\[
\boxed{R^*=I_A\cup R^+}
\]

Trong lý thuyết đồ thị, \(R^+\) thường tương ứng với khả năng đi từ một đỉnh đến đỉnh khác qua một hoặc nhiều cạnh; \(R^*\) cho phép cả đường đi độ dài 0, nên mỗi đỉnh luôn đạt tới chính nó.

Với ví dụ \(R=\{(a,b),(b,c),(c,d)\}\):

\[
R^+=\{
(a,b),(b,c),(c,d),(a,c),(b,d),(a,d)
\}
\]

và:

\[
R^*=R^+\cup
\{(a,a),(b,b),(c,c),(d,d)\}.
\]

Không nên dùng hai ký hiệu này thay thế cho nhau nếu bài toán phân biệt đường đi có độ dài dương và đường đi có thể bằng 0.

## 6. Tính bao đóng trên tập hữu hạn

Khi \(A\) có \(n\) phần tử, ta có thể tính bao đóng bắc cầu bằng cách liệt kê các đường đi hoặc dùng ma trận.

### 6.1. Giới hạn số bước cần xét

Nếu \(A\) hữu hạn với \(n\) đỉnh, mọi cặp có đường đi giữa hai đỉnh khác nhau đều có thể được nối bằng một đường đi đơn, không lặp đỉnh, có độ dài không vượt quá \(n-1\).

Với cặp \((a,a)\), nếu cần xác định có đường đi dương quay về \(a\), chỉ cần xét một chu trình đơn có độ dài không vượt quá \(n\).

Do đó, có thể tính:

\[
R^+=R\cup R^2\cup\cdots\cup R^n.
\]

Giới hạn này áp dụng cho quan hệ trên tập hữu hạn. Với tập vô hạn, không thể mặc định có một số mũ hữu hạn chung như vậy.

### 6.2. Cách lặp bằng hợp thành quan hệ

Có thể xây dựng lần lượt:

\[
T_1=R,
\]

\[
T_{k+1}=T_k\cup(T_k\circ R).
\]

Khi đó:

\[
T_k=R\cup R^2\cup\cdots\cup R^k.
\]

Ta tiếp tục đến \(k=n\) với tập hữu hạn \(n\) phần tử. Kết quả là \(T_n=R^+\).

Cách này dễ hiểu theo định nghĩa: mỗi vòng lặp thêm những cặp đạt được bằng cách nối một đường đi đã biết với một bước quan hệ nữa.

## 7. Thuật toán Warshall trên ma trận

Với tập hữu hạn \(A=\{v_1,\ldots,v_n\}\), biểu diễn quan hệ \(R\) bằng ma trận Boolean \(M\):

\[
M[i,j]=
\begin{cases}
1 & \text{nếu }(v_i,v_j)\in R,\\
0 & \text{nếu không.}
\end{cases}
\]

Thuật toán Warshall cập nhật khả năng đi từ \(v_i\) đến \(v_j\) thông qua các đỉnh trung gian.

Khi cho phép đỉnh \(v_k\) làm đỉnh trung gian, công thức cập nhật là:

\[
\boxed{
M[i,j]\leftarrow
M[i,j]\lor(M[i,k]\land M[k,j])
}
\]

Nếu đã có đường từ \(v_i\) đến \(v_j\), giữ nguyên giá trị 1. Nếu chưa có, nhưng có đường từ \(v_i\) đến \(v_k\) và từ \(v_k\) đến \(v_j\), thì bổ sung đường đi mới.

### 7.1. Mã giả

~~~text
Warshall(M, n):
    for k = 1 to n:
        for i = 1 to n:
            for j = 1 to n:
                M[i][j] = M[i][j] OR
                          (M[i][k] AND M[k][j])
    return M
~~~

- Nếu khởi tạo \(M\) bằng ma trận kề của \(R\) và giữ nguyên đường chéo ban đầu, kết quả biểu diễn bao đóng bắc cầu \(R^+\).
- Nếu đặt \(M[i,i]=1\) cho mọi \(i\) trước khi chạy, kết quả biểu diễn bao đóng phản xạ bắc cầu \(R^*\).

Thuật toán sử dụng ba vòng lặp lồng nhau, nên thời gian chạy là:

\[
O(n^3).
\]

Ma trận cần bộ nhớ:

\[
O(n^2).
\]

### 7.2. Ví dụ ma trận

Với thứ tự đỉnh \(a,b,c,d\) và:

\[
R=\{(a,b),(b,c),(c,d)\},
\]

ma trận ban đầu là:

\[
M_R=
\begin{bmatrix}
0&1&0&0\\
0&0&1&0\\
0&0&0&1\\
0&0&0&0
\end{bmatrix}.
\]

Sau khi chạy Warshall, ma trận bao đóng bắc cầu là:

\[
M_{R^+}=
\begin{bmatrix}
0&1&1&1\\
0&0&1&1\\
0&0&0&1\\
0&0&0&0
\end{bmatrix}.
\]

Các số 1 mới tương ứng với:

\[
(a,c),\qquad(b,d),\qquad(a,d).
\]

Nếu tính \(R^*\), ta đặt thêm 1 trên đường chéo chính:

\[
M_{R^*}=
\begin{bmatrix}
1&1&1&1\\
0&1&1&1\\
0&0&1&1\\
0&0&0&1
\end{bmatrix}.
\]

### 7.3. Cách khác bằng tìm kiếm đồ thị

Nếu đồ thị được lưu bằng danh sách kề, có thể chạy BFS hoặc DFS từ từng đỉnh nguồn:

1. Chọn một đỉnh \(s\).
2. Duyệt tất cả đỉnh có thể đạt tới từ \(s\).
3. Với mỗi đỉnh \(t\) được thăm, thêm \((s,t)\) vào bao đóng.
4. Lặp lại với mọi đỉnh nguồn.

Với \(n\) đỉnh và \(m\) cạnh, cách làm này có độ phức tạp xấp xỉ:

\[
O(n(n+m)).
\]

Cách dùng ma trận thuận tiện khi đồ thị dày hoặc cần truy vấn nhiều cặp. BFS/DFS từ từng đỉnh thường phù hợp hơn khi đồ thị thưa và được lưu bằng danh sách kề.

## 8. Kết hợp các bao đóng

Một quan hệ có thể cần thỏa nhiều tính chất cùng lúc. Khi đó, chỉ lấy một bao đóng riêng lẻ có thể chưa đủ.

### 8.1. Bao đóng phản xạ và đối xứng

Để tạo một quan hệ vừa phản xạ vừa đối xứng, có thể dùng:

\[
S=R\cup I_A\cup R^{-1}.
\]

Quan hệ này chứa \(R\), có đủ mọi cặp tự liên hệ và mọi cặp đảo.

Tuy nhiên, \(S\) chưa chắc bắc cầu. Nếu cần thêm tính bắc cầu, phải tiếp tục lấy bao đóng bắc cầu.

### 8.2. Bao đóng tương đương

Quan hệ tương đương là quan hệ đồng thời:

- Phản xạ.
- Đối xứng.
- Bắc cầu.

Bao đóng tương đương nhỏ nhất chứa \(R\) có thể xây dựng bằng cách trước hết thêm các cặp phản xạ và đối xứng, sau đó lấy bao đóng bắc cầu:

\[
\boxed{
R_{\mathrm{eq}}=
(R\cup I_A\cup R^{-1})^+
}
\]

Vì quan hệ bên trong đã phản xạ và đối xứng, bao đóng bắc cầu của nó vẫn phản xạ và đối xứng, đồng thời có tính bắc cầu. Đây là quan hệ tương đương nhỏ nhất chứa \(R\).

### 8.3. Ví dụ về bao đóng tương đương

Cho:

\[
A=\{a,b,c,d\},\qquad R=\{(a,b),(b,c)\}.
\]

Thêm các cặp tự liên hệ và cặp đảo, ta có các quan hệ hai chiều giữa \(a,b\) và giữa \(b,c\). Khi lấy bao đóng bắc cầu, ta có thêm quan hệ giữa \(a,c\) và chiều ngược lại.

Các phần tử \(a,b,c\) trở thành một lớp tương đương; \(d\) là lớp riêng vì không có cặp nào nối \(d\) với các phần tử còn lại.

Quan hệ tương đương thu được có các cặp trong:

\[
\{a,b,c\}\times\{a,b,c\}
\]

và cặp \((d,d)\).

Cách xây dựng này xuất hiện khi gom các đối tượng theo chuỗi điều kiện tương đương, ví dụ các phần tử được nối với nhau bởi những quan hệ ban đầu và ta muốn coi toàn bộ nhóm là cùng một lớp.

## 9. Ứng dụng trong khoa học máy tính

### 9.1. Khả năng đạt tới trong đồ thị có hướng

Trong đồ thị có hướng, quan hệ cạnh trực tiếp \(R\) thường không bắc cầu. Nếu có cạnh \(a\to b\) và \(b\to c\), đồ thị có thể không chứa cạnh trực tiếp \(a\to c\).

Bao đóng bắc cầu bổ sung mọi cặp đỉnh mà có đường đi giữa chúng. Nhờ đó, ta có thể trả lời câu hỏi:

- Từ một trạng thái có thể đi đến trạng thái nào?
- Một đỉnh có phụ thuộc gián tiếp vào đỉnh nào?
- Một dịch vụ có thể gọi tới dịch vụ nào thông qua nhiều bước?
- Có đường đi giữa hai thành phần hay không?

Trong đồ thị có chu trình, bao đóng bắc cầu có thể chứa cặp \((v,v)\) nếu tồn tại chu trình dương xuất phát và quay lại \(v\).

### 9.2. Quan hệ phụ thuộc và thứ tự công việc

Giả sử \(aRb\) biểu thị công việc \(a\) phải hoàn tất trước công việc \(b\). Nếu:

\[
aRb,\qquad bRc,
\]

thì \(a\) cũng là tiền đề gián tiếp của \(c\). Bao đóng bắc cầu giúp truy vấn toàn bộ quan hệ phụ thuộc gián tiếp.

Nếu quan hệ phụ thuộc có chu trình, điều đó có thể báo hiệu một vòng phụ thuộc khiến lịch thực thi không thể sắp xếp theo thứ tự topo. Bao đóng bắc cầu hỗ trợ phát hiện các cặp \((a,a)\) do chu trình dương tạo ra.

### 9.3. Quan hệ hai chiều và đồ thị vô hướng

Nếu một quan hệ biểu diễn kết nối trực tiếp hai chiều, tính đối xứng là yêu cầu tự nhiên. Bao đóng đối xứng bổ sung cạnh ngược để biểu diễn mọi kết nối theo cả hai hướng.

Ví dụ, dữ liệu ban đầu có thể ghi nhận \(a\) kết nối với \(b\) nhưng thiếu bản ghi chiều ngược. Nếu ngữ nghĩa của bài toán yêu cầu kết nối hai chiều, bao đóng đối xứng giúp chuẩn hóa quan hệ.

Không nên áp dụng bao đóng đối xứng cho quan hệ có hướng về mặt ngữ nghĩa như “gửi yêu cầu tới”, “là tiền nhiệm của” hoặc “phụ thuộc vào”, vì thêm cạnh ngược có thể làm thay đổi ý nghĩa dữ liệu.

### 9.4. Chuẩn hóa và phân nhóm dữ liệu

Trong xử lý dữ liệu, quan hệ tương đương được dùng để xác định những đối tượng được xem là cùng nhóm. Ví dụ:

- Hai mã định danh được xem là tương đương sau khi chuẩn hóa.
- Hai trạng thái được gom vào cùng lớp theo quy tắc nghiệp vụ.
- Các phần tử được nối với nhau qua một chuỗi quan hệ và cần xác định thành phần liên thông.

Bao đóng phản xạ, đối xứng và bắc cầu giúp biến một tập liên kết ban đầu thành quan hệ tương đương khi ngữ nghĩa bài toán yêu cầu.

### 9.5. Phân tích chương trình và luồng điều khiển

Một chương trình có thể được biểu diễn bằng đồ thị luồng điều khiển. Bao đóng bắc cầu cho biết khối lệnh nào có thể được đi tới từ một khối lệnh khác qua một hoặc nhiều nhánh.

Thông tin này hỗ trợ:

- Phân tích khả năng thực thi một đoạn mã.
- Tìm khối lệnh có thể ảnh hưởng tới khối khác qua nhiều bước.
- Kiểm tra đường đi tới một trạng thái kết thúc.
- Xác định vùng có thể đạt tới khi phân tích tĩnh.

Các kết luận này phụ thuộc vào đồ thị đã mô hình hóa. Nếu đồ thị bỏ sót nhánh, ngoại lệ hoặc luồng bất đồng bộ, bao đóng cũng không thể tự khôi phục thông tin đã thiếu.

## 10. Những nhầm lẫn thường gặp

**Cho rằng bao đóng là thay thế quan hệ ban đầu.** Bao đóng phải chứa toàn bộ cặp ban đầu; nó chỉ được phép bổ sung cặp.

**Nhầm bao đóng phản xạ với bao đóng bắc cầu.** Phản xạ thêm mọi cặp tự liên hệ; bắc cầu thêm cặp nối đầu và cuối của các đường đi nhiều bước.

**Cho rằng bao đóng đối xứng tự động bắc cầu.** Bổ sung cạnh đảo không tạo ra mọi cạnh nối qua hai bước. Cần tính bắc cầu riêng nếu bài toán yêu cầu.

**Cho rằng \(R^+\) luôn phản xạ.** Một phần tử chỉ có cặp tự liên hệ trong \(R^+\) nếu tồn tại đường đi dương quay lại chính nó. Muốn mọi phần tử có cặp tự liên hệ, dùng \(R^*=I_A\cup R^+\).

**Nhầm đường đi có độ dài 0 với đường đi dương.** \(R^*\) bao gồm khả năng đứng yên; \(R^+\) yêu cầu ít nhất một bước quan hệ.

**Thêm cặp ngoài tập nền.** Bao đóng của quan hệ trên \(A\) chỉ gồm các cặp thuộc \(A\times A\). Không được tự tạo phần tử mới.

**Bỏ qua tính nhỏ nhất.** Một quan hệ bất kỳ có tính chất yêu cầu và chứa \(R\) chưa chắc là bao đóng. Cần chứng minh không có quan hệ nhỏ hơn nào vẫn chứa \(R\) và thỏa tính chất đó.

**Áp dụng tính đối xứng cho quan hệ có hướng.** Chỉ bổ sung cặp đảo khi ngữ nghĩa bài toán yêu cầu quan hệ hai chiều.

## 11. Quy trình giải bài toán bao đóng

Khi được yêu cầu tìm bao đóng của một quan hệ, có thể làm theo trình tự:

1. **Xác định tập nền:** ghi rõ \(A\) và bảo đảm mọi cặp thuộc \(A\times A\).
2. **Viết quan hệ ban đầu:** liệt kê các cặp có thứ tự hoặc lập ma trận Boolean.
3. **Xác định tính chất cần đạt:** phản xạ, đối xứng, bắc cầu hay kết hợp nhiều tính chất.
4. **Áp dụng công thức phù hợp:**
   - Phản xạ: \(R\cup I_A\).
   - Đối xứng: \(R\cup R^{-1}\).
   - Bắc cầu: \(R^+=\bigcup_{k\geq1}R^k\).
5. **Kiểm tra tính chất:** xác nhận các cặp bắt buộc đã có.
6. **Kiểm tra tính nhỏ nhất:** giải thích mọi cặp được thêm đều bị tính chất yêu cầu bắt buộc.
7. **Nếu tập hữu hạn:** dùng phép hợp thành, ma trận Warshall hoặc tìm kiếm đồ thị để tính hiệu quả.
8. **Nếu cần nhiều tính chất:** chọn thứ tự xây dựng phù hợp và kiểm tra lại tất cả tính chất sau cùng.

Khi dùng ma trận, hãy xác định thứ tự các phần tử trước khi điền hàng và cột. Một ma trận có thể đúng về hình thức nhưng sai quan hệ nếu thứ tự đỉnh không thống nhất.

## 12. Bài tập tự kiểm tra

**Bài 1 — Bao đóng phản xạ.** Cho \(A=\{1,2,3\}\) và \(R=\{(1,2),(2,3)\}\). Tìm bao đóng phản xạ của \(R\).

**Bài 2 — Bao đóng đối xứng.** Với quan hệ \(R\) ở Bài 1, tìm \(R_{\mathrm{sym}}\).

**Bài 3 — Bao đóng bắc cầu.** Với quan hệ \(R\) ở Bài 1, tìm \(R^+\).

**Bài 4 — Phân biệt \(R^+\) và \(R^*\).** Với quan hệ \(R\) ở Bài 1, hãy liệt kê các cặp có trong \(R^*\) nhưng không có trong \(R^+\).

**Bài 5 — Kiểm tra tính chất.** Cho \(A=\{a,b,c\}\) và:

\[
R=\{(a,a),(b,b),(c,c),(a,b),(b,a)\}.
\]

Quan hệ này có phản xạ, đối xứng và bắc cầu không? Nếu thiếu tính chất nào, hãy tìm bao đóng tương ứng.

**Bài 6 — Quan hệ bắc cầu.** Cho \(R=\{(1,2),(2,3),(3,1)\}\) trên \(A=\{1,2,3\}\). Tìm \(R^+\). Có cặp tự liên hệ nào trong kết quả không?

**Bài 7 — Ma trận.** Cho ma trận kề theo thứ tự \(a,b,c\):

\[
M=
\begin{bmatrix}
0&1&0\\
0&0&1\\
0&0&0
\end{bmatrix}.
\]

Tính ma trận bao đóng bắc cầu và giải thích các số 1 mới được thêm.

**Bài 8 — Kết hợp tính chất.** Cho \(A=\{a,b,c\}\), \(R=\{(a,b),(b,c)\}\). Hãy mô tả cách xây dựng bao đóng tương đương nhỏ nhất chứa \(R\), rồi liệt kê các cặp của quan hệ thu được.

**Bài 9 — Ứng dụng đồ thị.** Một đồ thị có hướng có các cạnh \(u\to v\), \(v\to w\), \(w\to z\). Hãy nêu các cặp mới được thêm vào bao đóng bắc cầu.

**Bài 10 — Chọn mô hình.** Một quan hệ biểu diễn “dịch vụ A gọi trực tiếp dịch vụ B”. Có nên tự động lấy bao đóng đối xứng không? Giải thích theo ngữ nghĩa của quan hệ.

**Đáp án gợi ý:**

1. Thêm \((1,1),(2,2),(3,3)\). Kết quả là \(R\cup\{(1,1),(2,2),(3,3)\}\).
2. Thêm các cặp đảo \((2,1),(3,2)\) vào \(R\).
3. Bổ sung \((1,3)\), vì có đường \(1\to2\to3\). Do đó \(R^+=\{(1,2),(2,3),(1,3)\}\).
4. \(R^*\) có thêm \((1,1),(2,2),(3,3)\), là các cặp của quan hệ đồng nhất.
5. Quan hệ phản xạ vì có đủ ba cặp tự liên hệ; đối xứng vì \((a,b)\) có cặp đảo \((b,a)\); bắc cầu vì các cặp nối được không tạo yêu cầu cặp nào bị thiếu. Đây đã là quan hệ tương đương.
6. Đường đi tạo chu trình \(1\to2\to3\to1\). Bao đóng chứa mọi cặp có thứ tự trên \(A\): \(A\times A\), bao gồm \((1,1),(2,2),(3,3)\).
7. Ma trận kết quả là:
   \[
   \begin{bmatrix}
   0&1&1\\
   0&0&1\\
   0&0&0
   \end{bmatrix}.
   \]
   Cặp mới là \((a,c)\), do đường đi \(a\to b\to c\).
8. Thêm các cặp tự liên hệ và các cặp đảo; sau đó lấy bao đóng bắc cầu. Vì \(a,b,c\) được nối thành một chuỗi hai chiều sau bước đối xứng, kết quả là \(A\times A\), gồm 9 cặp.
9. Các cặp mới là \((u,w)\), \((v,z)\) và \((u,z)\).
10. Không. “Gọi trực tiếp” là quan hệ có hướng; A gọi B không có nghĩa B gọi A. Chỉ lấy bao đóng đối xứng nếu nghiệp vụ định nghĩa quan hệ là kết nối hai chiều.

## 13. Kết luận học tập

Bao đóng phản xạ, đối xứng và bắc cầu là cách bổ sung tối thiểu các cặp có thứ tự để một quan hệ đạt tính chất mong muốn. Với quan hệ \(R\) trên tập \(A\), các công thức cơ bản lần lượt là:

\[
R_{\mathrm{ref}}=R\cup I_A,\qquad
R_{\mathrm{sym}}=R\cup R^{-1},\qquad
R^+=\bigcup_{n\geq1}R^n.
\]

Bao đóng phản xạ bắc cầu \(R^*=I_A\cup R^+\) cho phép cả đường đi độ dài 0. Khi cần một quan hệ tương đương, ta kết hợp các cặp tự liên hệ, cặp đảo và bao đóng bắc cầu.

Trong khoa học máy tính, các bao đóng giúp giải quyết bài toán khả năng đạt tới, phụ thuộc gián tiếp, kết nối hai chiều và phân nhóm dữ liệu. Khi áp dụng, cần xác định tập nền, ý nghĩa của từng cặp và loại đường đi mà bài toán cho phép; sau đó kiểm tra cả tính chất lẫn tính nhỏ nhất của quan hệ kết quả.
