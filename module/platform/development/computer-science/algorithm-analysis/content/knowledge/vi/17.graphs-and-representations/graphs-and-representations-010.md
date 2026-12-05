# Floyd–Warshall và ba chiều lặp theo số đỉnh

Floyd–Warshall là thuật toán quy hoạch động dùng để tìm đường đi ngắn nhất giữa mọi cặp đỉnh trong một đồ thị có trọng số. Thuật toán biểu diễn trạng thái bằng ma trận khoảng cách và lần lượt cho phép từng đỉnh trở thành đỉnh trung gian trên đường đi. Cách tổ chức ba vòng lặp lồng nhau theo số đỉnh thể hiện trực tiếp thứ tự của các trạng thái quy hoạch động.

Thuật toán có thời gian \(\Theta(n^3)\) và dùng \(\Theta(n^2)\) bộ nhớ cho ma trận, với \(n\) là số đỉnh. Nó xử lý được cạnh có trọng số âm nếu đồ thị không chứa chu trình âm. Ngoài khoảng cách, có thể lưu thêm ma trận đỉnh kế tiếp để khôi phục đường đi cụ thể.

Bài học này xây dựng công thức chuyển, giải thích vì sao vòng lặp theo đỉnh trung gian phải ở ngoài cùng, chứng minh tính đúng đắn bằng bất biến, phân tích số phép toán theo quy mô đồ thị và trình bày các trường hợp biên quan trọng khi cài đặt.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phát biểu bài toán đường đi ngắn nhất giữa mọi cặp đỉnh.
- Khởi tạo ma trận khoảng cách từ danh sách cạnh hoặc ma trận kề.
- Định nghĩa trạng thái theo tập đỉnh trung gian được phép sử dụng.
- Suy ra công thức chuyển của Floyd–Warshall.
- Viết ba vòng lặp theo đúng thứ tự và giải thích vai trò của từng chỉ số.
- Chứng minh thuật toán đúng bằng bất biến theo số đỉnh trung gian.
- Phân tích thời gian \(\Theta(n^3)\) và bộ nhớ \(\Theta(n^2)\).
- Phân biệt đồ thị có cạnh âm với đồ thị có chu trình âm.
- Nhận biết và phát hiện chu trình âm bằng đường chéo ma trận.
- Khôi phục đường đi bằng ma trận đỉnh kế tiếp.
- Tránh lỗi khi dùng giá trị vô cực, số nguyên có giới hạn và thứ tự vòng lặp.

## 2. Bài toán đường đi ngắn nhất giữa mọi cặp đỉnh

Cho đồ thị có trọng số:

\[
G=(V,E),
\]

trong đó \(V\) là tập đỉnh, \(E\) là tập cạnh và mỗi cạnh có trọng số. Đặt:

\[
n=|V|,\qquad m=|E|.
\]

Với mỗi cặp đỉnh \(i,j\), ta muốn tìm tổng trọng số nhỏ nhất của một đường đi từ \(i\) đến \(j\).

Ký hiệu khoảng cách ngắn nhất:

\[
\delta(i,j).
\]

Nếu không tồn tại đường đi từ \(i\) đến \(j\), ta quy ước:

\[
\delta(i,j)=+\infty.
\]

Nếu \(i=j\) và không có chu trình âm làm giảm vô hạn chi phí, khoảng cách bằng 0 vì đường đi rỗng có trọng số 0.

Floyd–Warshall giải quyết tất cả \(n^2\) cặp đỉnh trong cùng một lần chạy. Đầu ra chính là ma trận:

\[
D[i][j]=\delta(i,j).
\]

Thuật toán làm việc với đồ thị có hướng hoặc vô hướng. Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được xem như hai cung \(u\to v\) và \(v\to u\) có cùng trọng số.

### 2.1. Ví dụ về nhu cầu tìm mọi cặp

Trong mạng giao thông, ta có thể cần biết chi phí đi ngắn nhất giữa mọi cặp thành phố để:

- Tra cứu nhanh nhiều truy vấn nguồn và đích.
- Tính chi phí di chuyển giữa các điểm trong một quy trình.
- Xác định các cặp đỉnh không liên thông.
- Phân tích độ gần giữa các nút trong mạng.
- Phát hiện chu trình có tổng trọng số âm khi mô hình cho phép trọng số âm.

Nếu chỉ cần đường đi từ một nguồn đến các đỉnh khác, một thuật toán đường đi ngắn nhất một nguồn có thể phù hợp hơn. Floyd–Warshall đặc biệt thuận tiện khi cần toàn bộ ma trận khoảng cách hoặc đồ thị có số đỉnh vừa phải và biểu diễn ma trận phù hợp.

## 3. Ý tưởng quy hoạch động: giới hạn đỉnh trung gian

Điểm cốt lõi của Floyd–Warshall là xây dựng lời giải theo tập đỉnh được phép xuất hiện bên trong đường đi.

Đánh số các đỉnh từ 0 đến \(n-1\). Với \(k\) từ 0 đến \(n\), định nghĩa:

\[
D^{(k)}[i][j]
\]

là độ dài đường đi ngắn nhất từ \(i\) đến \(j\), với điều kiện mọi đỉnh trung gian trên đường đi chỉ được lấy trong tập:

\[
\{0,1,\ldots,k-1\}.
\]

Đỉnh đầu \(i\) và đỉnh cuối \(j\) vẫn được phép là bất kỳ đỉnh nào. Điều kiện giới hạn chỉ áp dụng cho các đỉnh nằm giữa đường đi.

### 3.1. Trạng thái ban đầu

Khi \(k=0\), không được dùng đỉnh trung gian nào. Vì vậy đường đi hợp lệ chỉ có thể là:

- Đường đi trực tiếp từ \(i\) đến \(j\) nếu có cạnh.
- Đường đi rỗng nếu \(i=j\).
- Không có đường đi nếu không có cạnh trực tiếp và \(i\ne j\).

Do đó:

\[
D^{(0)}[i][j]=
\begin{cases}
0 & \text{nếu } i=j,\\
w(i,j) & \text{nếu có cạnh trực tiếp } i\to j,\\
+\infty & \text{nếu không có cạnh trực tiếp.}
\end{cases}
\]

Nếu có nhiều cạnh song song từ \(i\) đến \(j\), phải lấy trọng số nhỏ nhất:

\[
D^{(0)}[i][j]=\min_{e:i\to j}w(e).
\]

Nếu có cạnh tự khuyên \(i\to i\) trọng số âm, cần giữ giá trị âm nhỏ hơn 0 cho ô đường chéo; cách khởi tạo tổng quát là bắt đầu bằng 0 rồi lấy min với mọi cạnh đầu vào, kể cả cạnh tự khuyên.

Mã giả khởi tạo ma trận khoảng cách và ma trận đỉnh kế tiếp:

~~~text
initialize(n, edges, directed):
    for i = 0 to n - 1:
        for j = 0 to n - 1:
            D[i][j] = INF
            next[i][j] = NIL

        D[i][i] = 0
        next[i][i] = i

    for each edge (u, v, w) in edges:
        if w < D[u][v]:
            D[u][v] = w
            next[u][v] = v

        if not directed and w < D[v][u]:
            D[v][u] = w
            next[v][u] = u

    return D, next
~~~

Việc so sánh với giá trị hiện có xử lý đúng cạnh song song. Với cạnh tự khuyên âm, trọng số âm nhỏ hơn 0 nên sẽ thay thế giá trị đường đi rỗng trên đường chéo và để lại dấu hiệu chu trình âm.

### 3.2. Bước thêm một đỉnh trung gian

Giả sử đã biết \(D^{(k)}\), tức khoảng cách tối ưu khi chỉ được dùng các đỉnh trung gian từ 0 đến \(k-1\).

Khi cho phép thêm đỉnh \(k\), một đường đi ngắn nhất từ \(i\) đến \(j\) thuộc một trong hai trường hợp:

1. Đường đi không sử dụng \(k\) làm đỉnh trung gian. Khi đó chi phí tốt nhất vẫn là \(D^{(k)}[i][j]\).
2. Đường đi có sử dụng \(k\). Khi đó ta có thể tách đường đi thành đoạn từ \(i\) đến \(k\) và đoạn từ \(k\) đến \(j\). Cả hai đoạn chỉ cần dùng các đỉnh trung gian thuộc 0 đến \(k-1\).

Chi phí tốt nhất của trường hợp thứ hai là:

\[
D^{(k)}[i][k]+D^{(k)}[k][j].
\]

Ta chọn phương án nhỏ hơn:

\[
\boxed{
D^{(k+1)}[i][j]
=
\min\left(
D^{(k)}[i][j],
D^{(k)}[i][k]+D^{(k)}[k][j]
\right)
}
\]

Đây là công thức chuyển của Floyd–Warshall theo chỉ số bắt đầu từ 0.

### 3.3. Vì sao chỉ cần xét đi qua \(k\) một lần trong công thức?

Với giả định không có chu trình âm, một đường đi ngắn nhất có thể được chọn sao cho không lặp đỉnh. Nếu đường đi đi qua \(k\), ta tách tại lần xuất hiện của \(k\) thành hai đoạn. Những đỉnh trung gian trong mỗi đoạn đều thuộc tập đã được cho phép ở giai đoạn trước.

Nếu có chu trình âm, có thể đi vòng qua chu trình đó nhiều lần để làm tổng trọng số giảm mãi; khi ấy không tồn tại khoảng cách ngắn nhất hữu hạn cho một số cặp. Thuật toán vẫn có thể phát hiện dấu hiệu này, nhưng không thể biến một giá trị không bị chặn dưới thành khoảng cách hữu hạn hợp lệ.

## 4. Ba vòng lặp theo số đỉnh

Công thức chuyển có ba chỉ số:

- \(k\): đỉnh trung gian mới được phép sử dụng.
- \(i\): đỉnh xuất phát.
- \(j\): đỉnh đích.

Vì mỗi giai đoạn \(k\) cập nhật mọi cặp \((i,j)\), thuật toán có ba vòng lặp lồng nhau.

~~~text
floyd_warshall(D, n):
    for k = 0 to n - 1:
        for i = 0 to n - 1:
            for j = 0 to n - 1:
                if D[i][k] != INF and D[k][j] != INF:
                    candidate = D[i][k] + D[k][j]

                    if candidate < D[i][j]:
                        D[i][j] = candidate

    return D
~~~

Mã giả trên giả sử ma trận đã được khởi tạo đúng. Chỉ số bắt đầu từ 0, vì vậy giai đoạn \(k\) lần lượt cho phép đỉnh 0, 1, ..., \(n-1\) làm đỉnh trung gian.

### 4.1. Vai trò của vòng lặp ngoài cùng

Vòng lặp theo \(k\) phải bao quanh hai vòng lặp \(i,j\). Khi bắt đầu một giai đoạn \(k\), ma trận biểu diễn các đường đi chỉ dùng những đỉnh trung gian đã được xử lý trước đó.

Trong giai đoạn này, thuật toán kiểm tra xem có lợi hơn nếu nối đường đi \(i\to k\) với đường đi \(k\to j\) hay không.

Sau khi hoàn tất toàn bộ cặp \((i,j)\), ma trận đã phản ánh việc cho phép đỉnh \(k\) làm trung gian. Giai đoạn kế tiếp mới được thêm đỉnh \(k+1\).

Nếu đặt \(i\) hoặc \(j\) ở vòng ngoài cùng thay cho \(k\), ta không còn thực hiện tuần tự các lớp trạng thái theo công thức chuyển đã chứng minh. Một thứ tự vòng lặp khác có thể cần một chứng minh và cách cập nhật khác; không thể tự ý hoán đổi ba vòng lặp rồi mặc định thuật toán vẫn đúng.

### 4.2. Vì sao có thể cập nhật trực tiếp trên một ma trận?

Công thức lý thuyết dùng hai ma trận liên tiếp \(D^{(k)}\) và \(D^{(k+1)}\). Khi cài đặt, ta thường chỉ dùng một ma trận \(D\) và cập nhật tại chỗ.

Trong giai đoạn \(k\), các giá trị \(D[i][k]\) và \(D[k][j]\) đóng vai trò các đoạn đường đã biết. Nếu không có chu trình âm, việc cập nhật theo công thức không làm cho một đường đi tốt hơn cần dùng đỉnh \(k\) lặp lại để tiếp tục giảm khoảng cách trong cùng giai đoạn. Vì thế cách cập nhật tại chỗ cho kết quả giống cách dùng hai ma trận theo từng lớp trạng thái.

Điều này cũng giải thích vì sao điều kiện không có chu trình âm là quan trọng đối với diễn giải khoảng cách hữu hạn.

## 5. Ví dụ từng bước

Xét đồ thị có hướng gồm ba đỉnh \(0,1,2\) với các cạnh:

\[
0\to1:4,\qquad
1\to2:2,\qquad
0\to2:11,\qquad
2\to0:3.
\]

Không có cạnh trực tiếp từ 1 đến 0 hoặc từ 2 đến 1.

### 5.1. Ma trận khởi tạo

Đặt \(INF\) là ký hiệu cho không có đường đi trực tiếp. Ma trận ban đầu:

\[
D^{(0)}=
\begin{bmatrix}
0 & 4 & 11\\
INF & 0 & 2\\
3 & INF & 0
\end{bmatrix}.
\]

Đường chéo bằng 0 vì đường đi rỗng từ một đỉnh đến chính nó có trọng số 0.

### 5.2. Cho phép đỉnh 0 làm trung gian

Khi \(k=0\), kiểm tra xem đi từ \(i\) đến 0 rồi từ 0 đến \(j\) có tốt hơn đường hiện có không.

Ví dụ, đường \(2\to0\to1\) có chi phí:

\[
3+4=7.
\]

Trước đó không có đường trực tiếp từ 2 đến 1, nên:

\[
D[2][1]=7.
\]

Ma trận sau giai đoạn này:

\[
D^{(1)}=
\begin{bmatrix}
0 & 4 & 11\\
INF & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.3. Cho phép đỉnh 1 làm trung gian

Khi \(k=1\), đường từ 0 đến 2 có thể đi qua 1:

\[
0\to1\to2.
\]

Chi phí:

\[
4+2=6.
\]

Vì \(6<11\), cập nhật:

\[
D[0][2]=6.
\]

Ma trận:

\[
D^{(2)}=
\begin{bmatrix}
0 & 4 & 6\\
INF & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.4. Cho phép đỉnh 2 làm trung gian

Khi \(k=2\), đường từ 1 đến 0 có thể đi qua 2:

\[
1\to2\to0.
\]

Chi phí:

\[
2+3=5.
\]

Do đó:

\[
D[1][0]=5.
\]

Ma trận cuối cùng:

\[
D^{(3)}=
\begin{bmatrix}
0 & 4 & 6\\
5 & 0 & 2\\
3 & 7 & 0
\end{bmatrix}.
\]

### 5.5. Đọc kết quả

- Khoảng cách từ 0 đến 2 là 6, qua 1.
- Khoảng cách từ 1 đến 0 là 5, qua 2.
- Khoảng cách từ 2 đến 1 là 7, qua 0.
- Mọi cặp đỉnh đều liên thông theo hướng đi trong đồ thị ví dụ này.

Ví dụ cho thấy một đường đi ngắn nhất có thể không phải cạnh trực tiếp. Thuật toán dần phát hiện các đường đi ghép từ những đoạn đã biết.

## 6. Chứng minh tính đúng đắn bằng bất biến

Ta chứng minh bằng quy nạp theo số đỉnh trung gian được phép.

**Bất biến:** Sau khi hoàn thành giai đoạn \(k\), với mọi cặp \(i,j\), giá trị \(D[i][j]\) là độ dài đường đi ngắn nhất từ \(i\) đến \(j\) mà mọi đỉnh trung gian đều thuộc tập \(\{0,1,\ldots,k\}\), với giả định không có chu trình âm có thể làm khoảng cách giảm vô hạn.

### 6.1. Cơ sở quy nạp

Trước khi xử lý đỉnh trung gian nào, ma trận chứa:

- 0 trên đường chéo.
- Trọng số cạnh trực tiếp nhỏ nhất ở các cặp có cạnh.
- \(INF\) nếu không có cạnh trực tiếp.

Đó chính là đường đi ngắn nhất khi không được dùng đỉnh trung gian. Bất biến đúng ở trạng thái ban đầu.

### 6.2. Bước quy nạp

Giả sử bất biến đúng sau khi đã cho phép các đỉnh từ 0 đến \(k-1\). Xét một cặp \(i,j\) khi thêm đỉnh \(k\).

Một đường đi hợp lệ sau khi thêm \(k\) có thể không dùng \(k\) làm đỉnh trung gian. Khi đó đường đi tốt nhất đã được biểu diễn bởi \(D[i][j]\) trước cập nhật.

Nếu đường đi dùng \(k\), ta tách nó tại \(k\) thành hai đoạn:

\[
i\leadsto k,\qquad k\leadsto j.
\]

Mọi đỉnh trung gian trong hai đoạn đều thuộc tập 0 đến \(k-1\). Theo giả thiết quy nạp, chi phí tối ưu của hai đoạn lần lượt là \(D[i][k]\) và \(D[k][j]\).

Do đó đường đi tốt nhất trong trường hợp qua \(k\) có chi phí:

\[
D[i][k]+D[k][j].
\]

Lấy min giữa trường hợp không qua \(k\) và trường hợp qua \(k\) chính là công thức chuyển. Vì vậy bất biến tiếp tục đúng sau giai đoạn \(k\).

### 6.3. Kết thúc

Sau khi xử lý tất cả \(n\) đỉnh, mọi đỉnh đều được phép làm trung gian. Mọi đường đi trong đồ thị đều chỉ sử dụng các đỉnh thuộc tập đó.

Vì bất biến đúng ở giai đoạn cuối:

\[
D[i][j]=\delta(i,j)
\]

cho mọi cặp đỉnh có khoảng cách ngắn nhất hữu hạn. Nếu tồn tại chu trình âm có thể tiếp cận và rời khỏi trong hành trình tương ứng, khái niệm khoảng cách ngắn nhất không còn là một số hữu hạn; trường hợp đó được phân tích riêng ở phần sau.

## 7. Phân tích thời gian theo ba vòng lặp

Gọi \(n\) là số đỉnh.

Vòng lặp ngoài cùng chạy \(n\) lần. Với mỗi giá trị \(k\), vòng lặp \(i\) chạy \(n\) lần. Với mỗi cặp \((k,i)\), vòng lặp \(j\) chạy \(n\) lần.

Tổng số lần xét bộ ba chỉ số là:

\[
n\cdot n\cdot n=n^3.
\]

Mỗi lần chỉ thực hiện số phép toán hằng số:

- Kiểm tra hai khoảng cách có hữu hạn hay không.
- Cộng hai khoảng cách.
- So sánh ứng viên với khoảng cách hiện tại.
- Có thể cập nhật một ô ma trận.

Vì vậy thời gian của phần lặp là:

\[
\boxed{T(n)=\Theta(n^3)}.
\]

Đây là cận chặt vì thuật toán chuẩn thực hiện đủ ba vòng lặp qua mọi bộ ba \((k,i,j)\), bất kể đồ thị có ít cạnh hay nhiều cạnh.

### 7.1. Chi phí khởi tạo

Nếu đầu vào là danh sách cạnh, ta khởi tạo ma trận \(n\times n\) rồi duyệt \(m\) cạnh để cập nhật trọng số nhỏ nhất. Chi phí:

\[
O(n^2+m).
\]

Nếu đầu vào đã là ma trận kề, việc chuẩn hóa ma trận thường cần \(O(n^2)\).

Tổng thời gian vẫn là:

\[
O(n^3+n^2+m)=O(n^3)
\]

với đồ thị đơn có \(m=O(n^2)\) và \(n\) đủ lớn.

### 7.2. Vì sao số cạnh không xuất hiện trong phần lặp?

Floyd–Warshall dùng ma trận khoảng cách và xét mọi cặp đỉnh qua từng đỉnh trung gian. Phần lặp không duyệt trực tiếp từng cạnh trong danh sách kề.

Vì vậy thời gian chính phụ thuộc \(n\), không phụ thuộc trực tiếp \(m\). Một đồ thị thưa vẫn cần khoảng \(n^3\) lần xét bộ ba nếu dùng Floyd–Warshall chuẩn.

Điều này là lý do cần cân nhắc thuật toán khác khi đồ thị có rất nhiều đỉnh nhưng ít cạnh.

## 8. Phân tích bộ nhớ

Ma trận khoảng cách có \(n\) hàng và \(n\) cột:

\[
n^2
\]

ô nhớ. Mỗi ô lưu một trọng số hoặc giá trị \(INF\).

Thuật toán cập nhật ma trận tại chỗ, chỉ cần thêm một số biến như \(i,j,k\) và giá trị ứng viên. Do đó:

- Bộ nhớ cho ma trận khoảng cách: \(\Theta(n^2)\).
- Bộ nhớ phụ ngoài ma trận: \(O(1)\) với phiên bản lặp không lưu đường đi.

Tổng bộ nhớ của cách cài đặt này là:

\[
\boxed{S(n)=\Theta(n^2)}.
\]

Nếu lưu thêm ma trận đỉnh kế tiếp hoặc ma trận đỉnh trước để khôi phục đường đi, cần thêm \(O(n^2)\) ô. Bậc tổng thể vẫn là \(\Theta(n^2)\), nhưng hằng số bộ nhớ tăng.

### 8.1. Ví dụ quy mô

Nếu có \(n=1000\) đỉnh, ma trận chứa:

\[
1000^2=1\,000\,000
\]

ô. Với mỗi ô dùng 8 byte, riêng ma trận chiếm khoảng 8 MB theo đơn vị thập phân, chưa tính cấu trúc dữ liệu và ma trận phụ.

Nếu tăng số đỉnh lên 10.000, số ô tăng lên 100 triệu. Bộ nhớ tăng theo bình phương số đỉnh, nên giới hạn bộ nhớ có thể trở thành rào cản trước cả thời gian chạy.

## 9. Đồ thị có trọng số âm

Floyd–Warshall có thể xử lý cạnh trọng số âm. Công thức chuyển không yêu cầu mọi cạnh đều không âm.

Ví dụ:

\[
A\to B: 5,\qquad
B\to C: -3,\qquad
A\to C: 7.
\]

Đường trực tiếp từ A đến C có chi phí 7. Đường qua B có chi phí:

\[
5+(-3)=2.
\]

Thuật toán cập nhật khoảng cách A đến C thành 2.

### 9.1. Cạnh âm và chu trình âm khác nhau

- **Cạnh âm:** một cạnh riêng lẻ có trọng số nhỏ hơn 0.
- **Chu trình âm:** một chu trình khép kín có tổng trọng số nhỏ hơn 0.

Có cạnh âm không đồng nghĩa có chu trình âm. Nếu không có chu trình âm, đường đi ngắn nhất giữa các cặp liên quan vẫn có thể xác định được.

### 9.2. Phát hiện chu trình âm

Sau khi chạy Floyd–Warshall, nếu có đỉnh \(v\) thỏa:

\[
D[v][v]<0,
\]

thì tồn tại chu trình âm đi từ \(v\) quay lại \(v\).

Trong đồ thị không có chu trình âm, đường chéo cuối cùng phải bằng 0 nếu không có cạnh tự khuyên âm.

Nếu có chu trình âm, việc đi qua chu trình đó nhiều lần làm tổng trọng số giảm mãi. Không tồn tại một giá trị đường đi ngắn nhất hữu hạn cho các cặp có thể đi đến chu trình và từ chu trình đi tiếp đến đích.

### 9.3. Ảnh hưởng của chu trình âm đến các cặp khác

Một chu trình âm chỉ làm khoảng cách từ \(i\) đến \(j\) không bị chặn dưới nếu:

- Có đường đi từ \(i\) đến một đỉnh của chu trình âm.
- Có đường đi từ chu trình âm đến \(j\).

Vì vậy, không phải mọi cặp đỉnh trong đồ thị đều bị ảnh hưởng bởi một chu trình âm nằm ở vùng không thể tiếp cận từ chúng.

Floyd–Warshall chuẩn có thể phát hiện các đỉnh nằm trên chu trình âm qua đường chéo âm. Muốn phân loại mọi cặp bị ảnh hưởng, có thể dùng thêm thông tin khả đạt: cặp \((i,j)\) bị ảnh hưởng nếu tồn tại \(v\) với \(D[v][v]<0\), \(i\) đi được đến \(v\) và \(v\) đi được đến \(j\).

## 10. Khôi phục đường đi cụ thể

Ma trận khoảng cách chỉ cho biết độ dài đường đi. Trong nhiều ứng dụng, ta còn cần biết các đỉnh phải đi qua.

Có thể lưu ma trận next, trong đó:

\[
next[i][j]
\]

là đỉnh kế tiếp cần đi đến sau \(i\) trên một đường đi ngắn nhất từ \(i\) đến \(j\).

### 10.1. Khởi tạo ma trận next

- Nếu có cạnh trực tiếp \(i\to j\), đặt \(next[i][j]=j\).
- Nếu không có đường đi trực tiếp, đặt \(next[i][j]=NIL\).
- Có thể đặt \(next[i][i]=i\) để biểu diễn đường đi rỗng, nhưng khi truy vết cần xử lý riêng trường hợp \(i=j\).

Nếu có nhiều cạnh song song, chỉ đặt next theo cạnh có trọng số nhỏ nhất được giữ trong ma trận khoảng cách.

### 10.2. Cập nhật khi tìm thấy đường tốt hơn

Khi đường đi qua \(k\) tốt hơn đường hiện tại:

\[
D[i][k]+D[k][j]<D[i][j],
\]

ta cập nhật:

\[
D[i][j]\leftarrow D[i][k]+D[k][j],
\]

và:

\[
next[i][j]\leftarrow next[i][k].
\]

Lý do: đường mới bắt đầu bằng đoạn từ \(i\) đến \(k\), nên bước đi đầu tiên từ \(i\) cũng là bước đầu tiên của đường ngắn nhất từ \(i\) đến \(k\).

Mã giả:

~~~text
if D[i][k] != INF and D[k][j] != INF:
    candidate = D[i][k] + D[k][j]

    if candidate < D[i][j]:
        D[i][j] = candidate
        next[i][j] = next[i][k]
~~~

### 10.3. Truy vết đường đi

Để khôi phục đường đi từ \(u\) đến \(v\):

~~~text
reconstruct_path(next, u, v):
    if next[u][v] == NIL:
        return no path

    path = [u]
    current = u

    while current != v:
        current = next[current][v]
        if current == NIL:
            return no path
        append current to path

    return path
~~~

Nếu không có chu trình âm và ma trận next được cập nhật đồng bộ với ma trận khoảng cách, quá trình truy vết sẽ đi theo các bước của một đường đi ngắn nhất.

Trong cài đặt thực tế, nên thêm giới hạn số bước hoặc kiểm tra lặp đỉnh để tránh vòng lặp vô hạn nếu dữ liệu bị lỗi, ma trận next không nhất quán hoặc đồ thị có chu trình âm.

## 11. Cài đặt an toàn với giá trị vô cực

Trong mã giả, \(+\infty\) là ký hiệu toán học. Trong chương trình, ta thường dùng một giá trị nguyên lớn để đại diện cho không có đường đi.

Không nên cộng trực tiếp hai giá trị INF, vì phép cộng số nguyên có giới hạn có thể tràn.

Điều kiện:

~~~text
if D[i][k] != INF and D[k][j] != INF:
    candidate = D[i][k] + D[k][j]
~~~

đảm bảo chỉ cộng khi cả hai đoạn đường đều tồn tại.

### 11.1. Chọn giá trị INF

Nếu dùng kiểu số nguyên có giới hạn, cần chọn INF đủ lớn để lớn hơn mọi khoảng cách hữu hạn có thể xuất hiện, nhưng vẫn đủ nhỏ để các phép cộng hợp lệ không tràn.

Có thể dùng kiểu số rộng hơn, phép cộng có kiểm tra tràn hoặc phép cộng bão hòa. Không nên tùy tiện đặt INF bằng giá trị lớn nhất của kiểu rồi cộng thêm trọng số.

Nếu trọng số cạnh có thể âm, cũng cần bảo đảm miền giá trị đủ chứa tổng âm của nhiều cạnh.

### 11.2. So sánh khi dùng số thực

Nếu trọng số là số thực, sai số biểu diễn có thể ảnh hưởng đến phép so sánh. Trong một số ứng dụng, cần dùng ngưỡng sai số phù hợp khi so sánh hai giá trị gần nhau. Tuy nhiên, ngưỡng không được chọn tùy tiện vì có thể bỏ qua một đường đi thực sự tốt hơn.

Nếu yêu cầu chính xác, hãy cân nhắc biểu diễn số nguyên theo đơn vị nhỏ nhất hoặc kiểu số chính xác thích hợp.

### 11.3. Cạnh song song và cạnh tự khuyên

Khi khởi tạo từ danh sách cạnh:

- Với cạnh song song \(u\to v\), giữ trọng số nhỏ nhất.
- Với cạnh tự khuyên dương, giá trị 0 của đường đi rỗng vẫn tốt hơn.
- Với cạnh tự khuyên âm, cập nhật đường chéo thành giá trị âm để phản ánh chu trình âm.
- Với đồ thị vô hướng, ghi nhận cả hai hướng của mỗi cạnh.

Những chi tiết khởi tạo này quyết định ma trận ban đầu có biểu diễn đúng đồ thị hay không.

## 12. Vì sao ba vòng lặp có chi phí bậc ba?

Có thể nhìn thuật toán theo số trạng thái và số phép chuyển:

- Có \(n\) lựa chọn đỉnh trung gian \(k\).
- Với mỗi \(k\), có \(n\) lựa chọn đỉnh xuất phát \(i\).
- Với mỗi cặp \(k,i\), có \(n\) lựa chọn đỉnh đích \(j\).

Mỗi bộ ba \((k,i,j)\) tương ứng một lần kiểm tra khả năng rút ngắn đường đi qua \(k\).

Số lần kiểm tra là:

\[
\sum_{k=1}^{n}\sum_{i=1}^{n}\sum_{j=1}^{n}1
=n^3.
\]

Không có vòng lặp nào phụ thuộc số cạnh. Do đó độ phức tạp phần cập nhật là \(\Theta(n^3)\).

Nếu muốn giảm thời gian bằng cách bỏ qua một số ô không thể cải thiện, có thể dùng điều kiện hoặc cấu trúc dữ liệu bổ sung. Nhưng cận của thuật toán Floyd–Warshall chuẩn vẫn là \(\Theta(n^3)\), và các tối ưu thực tế cần được đánh giá riêng.

## 13. So sánh với thuật toán đường đi ngắn nhất khác

Floyd–Warshall không phải lựa chọn duy nhất cho bài toán đường đi ngắn nhất.

| Thuật toán | Bài toán chính | Điều kiện trọng số | Ghi chú |
|---|---|---|---|
| BFS | Một nguồn trên đồ thị không trọng số | Cạnh có chi phí bằng nhau | Thời gian \(O(n+m)\) |
| Dijkstra | Một nguồn | Trọng số cạnh không âm | Có thể chạy lặp từ nhiều nguồn |
| Bellman–Ford | Một nguồn | Cho phép cạnh âm, phát hiện chu trình âm có thể tiếp cận | Thường \(O(nm)\) |
| Floyd–Warshall | Mọi cặp đỉnh | Cho phép cạnh âm nếu không có chu trình âm | \(O(n^3)\), ma trận \(O(n^2)\) |

Nếu chạy Dijkstra từ mọi đỉnh, tổng chi phí phụ thuộc cách cài đặt hàng đợi ưu tiên và mật độ đồ thị. Với đồ thị thưa, cách đó có thể tốt hơn Floyd–Warshall. Với đồ thị dày hoặc khi cần ma trận khoảng cách đầy đủ và số đỉnh không quá lớn, Floyd–Warshall có ưu điểm về tính đơn giản và cấu trúc ma trận đều đặn.

Không nên so sánh chỉ bằng một biểu thức tiệm cận mà bỏ qua:

- Số đỉnh và số cạnh.
- Trọng số âm có xuất hiện không.
- Cần một nguồn hay mọi cặp.
- Bộ nhớ dành cho ma trận.
- Số lượng truy vấn cần trả lời.
- Chi phí thực tế của thao tác trên cấu trúc dữ liệu.

## 14. Các biến thể và mở rộng

### 14.1. Đồ thị vô hướng

Với mỗi cạnh vô hướng \(\{u,v\}\) trọng số \(w\), khởi tạo:

\[
D[u][v]=w,\qquad D[v][u]=w.
\]

Sau đó chạy cùng thuật toán. Ma trận khoảng cách cuối cùng đối xứng nếu đồ thị không có chu trình âm.

### 14.2. Đồ thị không trọng số

Có thể xem mỗi cạnh có trọng số 1. Floyd–Warshall vẫn cho khoảng cách theo số cạnh ít nhất, nhưng BFS từ mỗi nguồn thường hiệu quả hơn nếu chỉ cần khoảng cách trên đồ thị không trọng số.

### 14.3. Ma trận khả đạt

Nếu chỉ cần biết có đường đi từ \(i\) đến \(j\) hay không, có thể thay phép cộng và min bằng phép toán logic.

Đặt \(R[i][j]\) là true nếu có đường đi trực tiếp hoặc đường đi rỗng. Công thức chuyển:

\[
R[i][j]\leftarrow
R[i][j]\lor(R[i][k]\land R[k][j]).
\]

Đây là bao đóng bắc cầu của quan hệ cạnh và cũng có ba vòng lặp theo đỉnh trung gian, xuất phát, đích. Cấu trúc lặp giống Floyd–Warshall nhưng đại lượng được tính là khả đạt thay vì khoảng cách.

### 14.4. Tối ưu theo bit

Với ma trận khả đạt, có thể biểu diễn mỗi hàng bằng bitset. Khi \(R[i][k]\) đúng, ta hợp hàng \(k\) vào hàng \(i\) bằng phép OR theo từng khối bit. Cách này có thể giảm số phép toán máy thực tế, nhưng cần phân tích theo độ rộng từ máy và kích thước bitset.

## 15. Những lỗi thường gặp

- **Đặt vòng lặp \(k\) vào trong cùng.** Điều này làm mất thứ tự các lớp trạng thái theo đỉnh trung gian.
- **Khởi tạo đường chéo sai.** Đường đi rỗng có trọng số 0; cạnh tự khuyên âm cần được giữ lại.
- **Dùng INF rồi cộng trực tiếp.** Có thể tạo kết quả sai hoặc tràn số.
- **Bỏ qua cạnh song song.** Cần giữ trọng số nhỏ nhất giữa cùng một cặp đỉnh.
- **Cho rằng có cạnh âm là thuật toán thất bại.** Floyd–Warshall hỗ trợ cạnh âm nếu không có chu trình âm.
- **Không kiểm tra chu trình âm.** Đường đi ngắn nhất có thể không tồn tại dưới dạng giá trị hữu hạn.
- **Cho rằng mọi cặp đều bị ảnh hưởng bởi một chu trình âm.** Chỉ các cặp có thể đi tới chu trình và đi tiếp từ chu trình mới có khoảng cách không bị chặn dưới.
- **Quên đồng bộ ma trận next.** Khoảng cách có thể đúng nhưng đường đi khôi phục bị sai.
- **Dùng bộ nhớ \(O(n)\) cho ma trận.** Cần \(n^2\) ô để lưu mọi khoảng cách.
- **Cho rằng đồ thị thưa làm ba vòng lặp tự giảm.** Floyd–Warshall chuẩn vẫn xét \(n^3\) bộ ba.
- **Dùng Floyd–Warshall cho một truy vấn nguồn duy nhất mà không cân nhắc lựa chọn khác.** BFS hoặc Dijkstra có thể phù hợp hơn tùy trọng số.
- **Không xác định mô hình trọng số.** Cần biết trọng số nguyên hay thực, có âm không, và miền tổng có thể đạt.

## 16. Bài tập tự kiểm tra

### Bài 1: Công thức chuyển

Viết công thức tính \(D^{(k+1)}[i][j]\) từ ma trận ở giai đoạn \(k\).

**Lời giải.**

\[
D^{(k+1)}[i][j]
=
\min\left(
D^{(k)}[i][j],
D^{(k)}[i][k]+D^{(k)}[k][j]
\right).
\]

### Bài 2: Số lần xét bộ ba

Đồ thị có 40 đỉnh. Floyd–Warshall chuẩn xét bao nhiêu bộ ba \((k,i,j)\)?

**Lời giải.**

\[
40^3=64\,000.
\]

Mỗi bộ ba tương ứng một lần kiểm tra đường đi qua đỉnh trung gian đang xét.

### Bài 3: Độ phức tạp

Vì sao thời gian Floyd–Warshall là \(\Theta(n^3)\), kể cả khi đồ thị chỉ có rất ít cạnh?

**Lời giải.** Ba vòng lặp đều chạy theo số đỉnh và xét đủ \(n^3\) bộ ba. Phần cập nhật không duyệt danh sách cạnh nên số cạnh không làm giảm số lần lặp chuẩn.

### Bài 4: Cạnh âm

Một đồ thị có cạnh trọng số \(-2\) nhưng không có chu trình âm. Floyd–Warshall có thể tính khoảng cách ngắn nhất không?

**Lời giải.** Có. Thuật toán cho phép cạnh âm; điều kiện cần là không có chu trình âm làm đường đi giảm vô hạn.

### Bài 5: Phát hiện chu trình âm

Sau khi chạy Floyd–Warshall, nếu \(D[v][v]=-3\), ta kết luận gì?

**Lời giải.** Có một chu trình âm đi từ \(v\) quay lại \(v\). Các cặp có thể đi tới chu trình và đi tiếp từ chu trình có khoảng cách không bị chặn dưới.

### Bài 6: Bộ nhớ

Nếu chỉ lưu ma trận khoảng cách cho \(n\) đỉnh, bộ nhớ là bao nhiêu?

**Lời giải.**

\[
\Theta(n^2).
\]

Có \(n^2\) cặp đỉnh cần lưu khoảng cách.

### Bài 7: Khôi phục đường đi

Khi một đường đi qua \(k\) cải thiện khoảng cách từ \(i\) đến \(j\), cập nhật next như thế nào?

**Lời giải.**

\[
next[i][j]\leftarrow next[i][k].
\]

Đường đi mới bắt đầu bằng đoạn từ \(i\) đến \(k\), nên bước đầu tiên từ \(i\) được lấy từ đường đi \(i\) đến \(k\).

### Bài 8: Thứ tự vòng lặp

Vì sao vòng lặp \(k\) phải ở ngoài cùng trong cách cài đặt chuẩn?

**Lời giải.** Mỗi giai đoạn \(k\) mở rộng tập đỉnh trung gian được phép từ 0 đến \(k-1\) thành 0 đến \(k\). Hoàn thành mọi cặp \((i,j)\) trước khi chuyển sang \(k+1\) bảo đảm ma trận đầu vào của mỗi lớp trạng thái đã được tính đúng.

## 17. Kết luận

Floyd–Warshall giải bài toán đường đi ngắn nhất giữa mọi cặp đỉnh bằng cách lần lượt cho phép từng đỉnh trở thành trung gian. Trạng thái \(D^{(k)}[i][j]\) mô tả khoảng cách tốt nhất khi chỉ dùng các đỉnh trung gian trong tập đã xử lý. Công thức chuyển chọn giữa đường đi không qua \(k\) và đường đi ghép qua \(k\).

Ba vòng lặp theo thứ tự \(k,i,j\) thực hiện \(n^3\) lần xét bộ ba, tạo thời gian \(\Theta(n^3)\). Ma trận khoảng cách cần \(\Theta(n^2)\) bộ nhớ. Thuật toán hỗ trợ cạnh âm nếu không có chu trình âm; đường chéo âm sau khi chạy là dấu hiệu phát hiện chu trình âm. Có thể lưu thêm ma trận next để khôi phục đường đi, nhưng phải cập nhật đồng bộ với khoảng cách.

Khi chọn Floyd–Warshall, hãy cân nhắc số đỉnh, nhu cầu tìm mọi cặp, bộ nhớ ma trận, miền trọng số và khả năng có chu trình âm. Cần triển khai cẩn thận giá trị vô cực và phép cộng để tránh tràn số.
