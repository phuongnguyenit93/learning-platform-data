# Chi phí bằng số trạng thái nhân chi phí chuyển trong đúng điều kiện

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Ta cũng xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Quy hoạch động**. Một cách ước lượng thường gặp là: thời gian của quy hoạch động bằng số trạng thái nhân chi phí chuyển trạng thái. Công thức này rất hữu ích, nhưng chỉ đúng khi ta đếm đúng số trạng thái được tính, mỗi trạng thái được xử lý một số lần bị chặn, và chi phí liệt kê cũng như đánh giá các chuyển trạng thái đã được tính đầy đủ.

Công thức tổng quát hơn là:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}} C(s)
\]

Trong đó \(\mathcal S_{\mathrm{computed}}\) là tập trạng thái thực sự được tính và \(C(s)\) là tổng chi phí xử lý trạng thái s, bao gồm việc liệt kê các lựa chọn hoặc trạng thái tiền nhiệm, đọc giá trị đã lưu, tính ứng viên và ghi kết quả.

Nếu mọi trạng thái có chi phí xử lý không vượt quá C và có S trạng thái được tính, ta có:

\[
T=O(SC)
\]

Để kết luận \(\Theta(SC)\), còn cần chứng minh có đủ trạng thái và mỗi trạng thái thực sự tốn chi phí cùng bậc đó. Trong nhiều bài, chỉ có cận trên \(O(SC)\) là điều ta cần hoặc có thể chứng minh.

## 1. Quy hoạch động gồm trạng thái và chuyển trạng thái

Quy hoạch động giải bài toán bằng cách biểu diễn các bài toán con thành **trạng thái**. Mỗi trạng thái chứa đủ thông tin để xác định phần bài toán còn lại và kết quả cần lưu. Một **chuyển trạng thái** mô tả cách tính giá trị của trạng thái hiện tại từ một hoặc nhiều trạng thái khác.

Ví dụ, với bài toán tìm số Fibonacci:

\[
F(0)=0,\quad F(1)=1
\]

\[
F(i)=F(i-1)+F(i-2),\quad i\geq 2
\]

Trạng thái là chỉ số i. Có n+1 trạng thái nếu tính từ 0 đến n. Mỗi trạng thái không phải cơ sở chỉ đọc hai trạng thái trước, thực hiện một phép cộng rồi lưu kết quả.

Nếu dùng bảng và tính mỗi trạng thái đúng một lần, thời gian là \(\Theta(n)\). Ta có thể diễn đạt bằng số trạng thái nhân số chuyển tối đa trên mỗi trạng thái:

\[
S=n+1,\qquad C=O(1)
\]

\[
T=O(SC)=O(n)
\]

### 1.1. Trạng thái không chỉ là một ô trong bảng

Một trạng thái là một cấu hình thông tin của bài toán con. Nó có thể được biểu diễn bằng:

- Một chỉ số, chẳng hạn \(dp[i]\).
- Một cặp chỉ số, chẳng hạn \(dp[i][j]\).
- Một bộ nhiều tham số, chẳng hạn \(dp[i][w][k]\).
- Một đỉnh, tập con, mặt nạ bit hoặc cấu hình của hệ thống.
- Một khóa phức hợp trong bảng băm hoặc từ điển.

Số biến dùng để mô tả trạng thái không tự quyết định số trạng thái. Nếu trạng thái có dạng \((i,j)\), với i có n giá trị và j có m giá trị, số tổ hợp tối đa là nm. Nếu trạng thái có ba thành phần với miền kích thước n, m và q, tích n m q là cận trên của số tổ hợp, nhưng có thể có nhiều tổ hợp không hợp lệ hoặc không thể đạt tới.

### 1.2. Chuyển trạng thái là công việc cần đếm

Một trạng thái có thể có một vài chuyển đơn giản, hoặc phải xét hàng nghìn lựa chọn.

Ví dụ:

\[
dp[i]=\min_{1\leq j\leq i}\{dp[i-j]+cost(j)\}
\]

Để tính dp[i], thuật toán xét i lựa chọn j. Nếu mỗi lựa chọn được xử lý trong \(O(1)\), chi phí trạng thái i là \(O(i)\), không phải \(O(1)\).

Với i từ 1 đến n, tổng số lựa chọn là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Có n trạng thái, nhưng không thể nói thời gian là \(O(n)\) chỉ vì mỗi trạng thái được tính một lần. Cần nhân số trạng thái với số chuyển được xét trên mỗi trạng thái, hoặc cộng trực tiếp số chuyển.

## 2. Đếm số trạng thái S

Bước đầu tiên là xác định tập trạng thái và số trạng thái thực sự được tính.

Giả sử một trạng thái có dạng:

\[
dp[i_1,i_2,\ldots,i_d]
\]

và thành phần thứ j có \(r_j\) giá trị hợp lệ. Số tổ hợp tối đa là:

\[
S_{\max}=\prod_{j=1}^{d}r_j
\]

Đây là cận trên nếu ta duyệt toàn bộ bảng. Số trạng thái hợp lệ hoặc đạt tới có thể nhỏ hơn.

### 2.1. Ví dụ một chiều

Nếu dp[i] được xác định cho \(0\leq i\leq n\), số trạng thái là n+1, do đó:

\[
S=\Theta(n)
\]

### 2.2. Ví dụ hai chiều

Nếu dp[i][j] được định nghĩa với \(0\leq i\leq n\) và \(0\leq j\leq m\), số trạng thái trong bảng đầy đủ là:

\[
S=(n+1)(m+1)=\Theta(nm)
\]

Nếu m = n, số trạng thái là \(\Theta(n^2)\). Nếu m là một hằng số độc lập với n, số trạng thái chỉ là \(\Theta(n)\).

### 2.3. Ví dụ ba chiều

Nếu trạng thái dp[i][j][k] có ba miền kích thước lần lượt là n+1, m+1 và q+1, bảng đầy đủ có:

\[
S=(n+1)(m+1)(q+1)=\Theta(nmq)
\]

Không nên tự động gọi đây là \(O(n^3)\) trừ khi m và q cùng bậc với n. Khi các tham số độc lập, giữ chúng trong biểu thức giúp kết luận chính xác hơn.

### 2.4. Trạng thái hợp lệ và trạng thái đạt tới

Có ba tập có thể khác nhau:

1. Tất cả tổ hợp chỉ số có thể tạo ra.
2. Các trạng thái hợp lệ theo định nghĩa bài toán.
3. Các trạng thái thực sự được thuật toán tính trong lần chạy.

Bottom-up thường duyệt một vùng bảng được xác định trước, có thể bao gồm cả những trạng thái không cần thiết nếu không tối ưu miền duyệt. Top-down với memoization thường chỉ tính các trạng thái được gọi từ trạng thái ban đầu.

Khi dùng công thức \(O(SC)\), hãy nói rõ S là số tổ hợp trong bảng, số trạng thái hợp lệ hay số trạng thái thực sự được tính. Nếu muốn cận chặt cho một cách cài đặt cụ thể, phải đếm đúng tập mà cách cài đặt đó duyệt.

## 3. Đếm số chuyển và chi phí xử lý mỗi trạng thái

Gọi \(E_s\) là tập các chuyển hoặc lựa chọn mà thuật toán xét khi tính trạng thái s. Nếu mỗi chuyển có chi phí \(c_e\), chi phí của trạng thái là:

\[
C(s)=C_{\mathrm{base}}(s)+\sum_{e\in E_s}c_e
\]

Trong đó \(C_{\mathrm{base}}(s)\) bao gồm chi phí kiểm tra, khởi tạo giá trị, tra cứu và ghi kết quả không được tính trong các chuyển.

Tổng thời gian là:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}}C(s)
\]

Nếu mỗi trạng thái có tối đa C chuyển, mỗi chuyển có chi phí \(O(1)\), và chi phí cơ sở cũng \(O(1)\), ta suy ra:

\[
T=O(SC)
\]

Nếu số chuyển khác nhau giữa các trạng thái, công thức tổng thường chính xác hơn:

\[
T=O\left(S+\sum_s |E_s|\right)
\]

với giả định mỗi chuyển được xử lý trong thời gian hằng số.

### 3.1. Không phải cứ có C công thức là có C chuyển

Một công thức có thể viết gọn bằng phép lấy min hoặc max trên một tập lựa chọn. Chi phí thực tế phụ thuộc cách cài đặt:

- Duyệt mọi lựa chọn: số chuyển bằng số lựa chọn được xét.
- Dùng cấu trúc dữ liệu để lấy cực trị: có thể giảm số thao tác, nhưng mỗi thao tác trên cấu trúc có chi phí riêng.
- Dùng tiền xử lý hoặc bảng phụ: chi phí được chuyển sang một giai đoạn khác, phải tính tổng.
- Dùng công thức đóng: có thể tránh duyệt các chuyển, nhưng cần chứng minh và tính chi phí số học.

Ví dụ, biểu thức:

\[
dp[i]=\min_{j<i}\{dp[j]+w(j,i)\}
\]

có i−1 ứng viên ở trạng thái i. Nếu duyệt toàn bộ, tổng số chuyển là:

\[
\sum_{i=1}^{n}(i-1)=\Theta(n^2)
\]

Nếu có một cấu trúc dữ liệu giúp truy vấn min nhanh hơn trong điều kiện đặc biệt, độ phức tạp có thể giảm. Nhưng khi đó ta phải phân tích cấu trúc dữ liệu và số thao tác cập nhật/truy vấn mới.

### 3.2. Chi phí của một chuyển có thể lớn hơn O(1)

Giả sử mỗi chuyển tạo một chuỗi mới bằng cách nối hai chuỗi dài tối đa L. Nếu phép nối sao chép các ký tự, chi phí một chuyển có thể là \(O(L)\), không phải \(O(1)\).

Nếu có S trạng thái và tối đa C chuyển mỗi trạng thái, cận thời gian khi đó là:

\[
T=O(SCL)
\]

Tương tự, nếu một chuyển sao chép mảng kích thước k, sắp xếp danh sách ứng viên hoặc tính một phép toán trên số nguyên lớn, cần đưa chi phí đó vào mô hình.

Công thức số trạng thái nhân số chuyển chỉ cho đúng cận thời gian khi chi phí của từng chuyển đã được tính.

## 4. Điều kiện để dùng công thức O(S·C)

Công thức \(O(SC)\) dựa trên một số giả định. Trước khi áp dụng, hãy kiểm tra các điều kiện sau.

### 4.1. Mỗi trạng thái được tính hữu hạn lần bị chặn

Trong bottom-up, mỗi ô được duyệt một lần thường thỏa điều kiện này. Trong top-down, cần memoization để một trạng thái đã tính được tái sử dụng thay vì giải lại.

Nếu không có memoization, cùng một trạng thái có thể được tính lặp lại qua nhiều đường trong cây lời gọi. Khi đó, số nút lời gọi có thể lớn hơn nhiều số trạng thái phân biệt.

### 4.2. Số chuyển trên mỗi trạng thái có cận đã biết

Nếu mỗi trạng thái xét tối đa C lựa chọn, C phải được biểu diễn theo tham số đầu vào. Không được gọi C là hằng số nếu số lựa chọn tăng theo n.

Ví dụ, nếu trạng thái i xét mọi j từ 0 đến i, số chuyển ở trạng thái i là O(i), và C lớn nhất là O(n). Với n trạng thái, cận đơn giản là O(n²).

### 4.3. Chi phí mỗi chuyển phải được tính đầy đủ

Đọc một số nguyên cố định độ rộng có thể được xem là \(O(1)\) trong mô hình RAM. Nhưng sao chép một mảng, nối chuỗi, duyệt danh sách hoặc tính số nguyên có hàng nghìn bit có thể không phải hằng số.

Nếu thao tác chuyển có chi phí D, cận phù hợp là \(O(SCD)\), cộng các chi phí phụ.

### 4.4. Không bỏ sót chi phí khởi tạo và lưu trữ

Khởi tạo bảng S ô thường tốn \(O(S)\) thời gian nếu phải ghi giá trị mặc định vào từng ô. Tra cứu memo, quản lý khóa, cấp phát trạng thái và lưu kết quả cũng có chi phí.

Nếu C ít nhất là 1 và mỗi trạng thái có một số thao tác hằng số, \(O(S)\) thường được hấp thụ trong \(O(SC)\). Nhưng nếu có trạng thái không có chuyển, hoặc C được định nghĩa chỉ là số chuyển thành công, cần ghi rõ chi phí cơ sở riêng.

### 4.5. Thứ tự tính phải bảo đảm các trạng thái phụ thuộc đã sẵn sàng

Bottom-up cần duyệt theo thứ tự topo của đồ thị phụ thuộc hoặc theo thứ tự chỉ số phù hợp. Top-down cần bảo đảm trạng thái cơ sở và quy tắc đệ quy không tạo vòng lặp phụ thuộc không được xử lý.

Đếm trạng thái và chuyển không thay thế chứng minh rằng thứ tự tính cho kết quả đúng.

## 5. Ví dụ 1: Fibonacci với memoization

Truy hồi:

\[
F(0)=0,\quad F(1)=1
\]

\[
F(n)=F(n-1)+F(n-2)
\]

Nếu dùng đệ quy thuần không lưu kết quả, cùng một trạng thái như F(n−2) có thể được tính lại nhiều lần. Cây lời gọi có số nút tăng theo hàm mũ.

Dùng memoization:

~~~text
FIB(n):
    if n <= 1:
        return n

    if memo[n] is computed:
        return memo[n]

    memo[n] = FIB(n - 1) + FIB(n - 2)
    return memo[n]
~~~

Có n+1 trạng thái từ 0 đến n. Mỗi trạng thái không cơ sở xét tối đa hai lời gọi con; các lời gọi đã tính chỉ tra cứu bảng.

Do đó:

\[
S=\Theta(n),\qquad C=O(1)
\]

và:

\[
T(n)=O(n)
\]

Bộ nhớ memo là \(O(n)\), ngăn xếp đệ quy sâu \(O(n)\). Nếu dùng bottom-up và chỉ giữ hai giá trị trước, thời gian vẫn \(O(n)\) nhưng bộ nhớ phụ có thể là \(O(1)\).

Điểm quyết định là memoization làm cho mỗi trạng thái chỉ được mở rộng một lần. Nếu bỏ kiểm tra memo, công thức số trạng thái nhân số chuyển không còn mô tả số lời gọi thực tế.

## 6. Ví dụ 2: Bài toán ba lô 0/1

Có n món đồ. Món i có trọng lượng \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa tối đa W. Mỗi món chỉ được chọn hoặc không chọn.

Đặt:

\[
dp[i][c]
\]

là giá trị lớn nhất có thể đạt được khi xét i món đầu tiên với sức chứa c.

Điều kiện cơ sở:

\[
dp[0][c]=0
\]

Với món i:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & c<w_i\\
\max(dp[i-1][c],dp[i-1][c-w_i]+v_i), & c\geq w_i
\end{cases}
\]

Có tối đa \((n+1)(W+1)=\Theta(nW)\) trạng thái. Mỗi trạng thái xét tối đa hai lựa chọn: bỏ món hoặc lấy món. Mỗi lựa chọn cần một số phép toán và truy cập bảng hằng số trong mô hình RAM.

Vì vậy:

\[
S=\Theta(nW),\qquad C=O(1)
\]

\[
T(n,W)=O(nW)
\]

Nếu cài đặt duyệt đầy đủ bảng và mỗi ô được tính bằng một số thao tác cố định, thời gian thường là \(\Theta(nW)\).

### 6.1. Vì sao đây là thời gian giả đa thức?

W là giá trị số của sức chứa, không phải số bit dùng để biểu diễn W. Độ dài biểu diễn nhị phân của W chỉ là \(\Theta(\log W)\).

Nếu W rất lớn nhưng được biểu diễn bằng ít bit, thuật toán \(O(nW)\) có thể mất thời gian rất lớn. Vì vậy, đây là thuật toán giả đa thức: thời gian đa thức theo giá trị W, nhưng không nhất thiết đa thức theo độ dài mã hóa đầu vào.

Khi báo cáo độ phức tạp, cần ghi \(O(nW)\), không rút gọn thành \(O(n)\) nếu W không phải hằng số.

### 6.2. Tối ưu bộ nhớ xuống O(W)

Ta có thể dùng một mảng một chiều dp[c]. Khi xử lý từng món, duyệt c giảm dần:

~~~text
KNAPSACK-01(weights, values, n, W):
    dp[0 .. W] = 0

    for i = 1 to n:
        for c = W down to weights[i]:
            dp[c] = max(
                dp[c],
                dp[c - weights[i]] + values[i]
            )

    return dp[W]
~~~

Duyệt c giảm dần bảo đảm dp[c - w_i] vẫn là kết quả của các món trước đó, nên mỗi món chỉ được dùng một lần. Nếu duyệt tăng dần, một giá trị vừa cập nhật có thể bị dùng lại trong cùng lượt, biến bài toán thành ba lô không giới hạn.

Số phép cập nhật vẫn là tối đa n(W+1), nên thời gian \(O(nW)\), còn bộ nhớ bảng giảm xuống \(O(W)\).

Đây là ví dụ cho thấy tối ưu không gian không nhất thiết làm thay đổi số trạng thái logic hoặc bậc thời gian, nhưng có thể thay đổi cách lưu các lớp trạng thái.

## 7. Ví dụ 3: Dãy con chung dài nhất (LCS)

Cho hai chuỗi X có độ dài m và Y có độ dài n. Tìm độ dài dãy con chung dài nhất.

Đặt \(dp[i][j]\) là độ dài LCS của hai tiền tố X[0..i−1] và Y[0..j−1].

Điều kiện cơ sở:

\[
dp[i][0]=0,\qquad dp[0][j]=0
\]

Chuyển trạng thái:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X[i-1]=Y[j-1]\\
\max(dp[i-1][j],dp[i][j-1]),&X[i-1]\ne Y[j-1]
\end{cases}
\]

Có \((m+1)(n+1)=\Theta(mn)\) trạng thái. Mỗi trạng thái so sánh hai ký tự và đọc tối đa hai ô dp tiền nhiệm (hoặc một ô chéo khi hai ký tự bằng nhau), tức chi phí \(O(1)\) nếu truy cập mảng và so sánh ký tự là hằng số.

Do đó:

\[
T(m,n)=O(mn)
\]

Bảng đầy đủ dùng \(O(mn)\) bộ nhớ. Nếu chỉ cần độ dài, có thể lưu hai hàng liên tiếp để giảm bộ nhớ xuống \(O(\min(m,n))\), trong khi thời gian vẫn \(O(mn)\).

Nếu cần truy vết chuỗi con kết quả, ta phải lưu thêm thông tin hoặc dùng kỹ thuật truy vết phù hợp. Chi phí bộ nhớ và thời gian tái tạo kết quả cần được tính riêng theo yêu cầu đầu ra.

### 7.1. So sánh LCS với ba lô

| Bài toán | Số trạng thái | Chuyển tối đa mỗi trạng thái | Thời gian |
|---|---:|---:|---:|
| Ba lô 0/1 | \(\Theta(nW)\) | 2 | \(O(nW)\) |
| LCS | \(\Theta(mn)\) | Tối đa 2 giá trị dp tiền nhiệm | \(O(mn)\) |

Số chuyển của mỗi trạng thái là hằng số, nhưng số trạng thái có thể là tích của nhiều tham số đầu vào. Đó là lý do độ phức tạp không nhất thiết chỉ là O(n).

## 8. Ví dụ 4: Đường đi dài nhất trên đồ thị có hướng không chu trình

Với đồ thị có hướng không chu trình (DAG), ta có thể tính độ dài đường đi dài nhất kết thúc tại mỗi đỉnh.

Đặt \(dp[v]\) là trọng số đường đi dài nhất kết thúc ở v. Khởi tạo \(dp[v]=0\) cho các đỉnh được phép làm điểm bắt đầu và \(-\infty\) cho các đỉnh còn lại; tương đương, có thể thêm một siêu nguồn với cạnh trọng số 0 đến mọi đỉnh. Với mỗi cạnh \(u\to v\):

\[
dp[v]=\max(dp[v],dp[u]+w(u,v))
\]

Ta xử lý các đỉnh theo thứ tự topo. Mỗi đỉnh là một trạng thái, và mỗi cạnh được xét khi cập nhật đỉnh đích.

Gọi V là số đỉnh, E là số cạnh. Số trạng thái là V. Nhưng số chuyển từ trạng thái u phụ thuộc bậc ra của u. Tổng số chuyển trên toàn bộ đỉnh là:

\[
\sum_{u\in V}\deg^+(u)=E
\]

Nếu mỗi cạnh được xử lý trong \(O(1)\), tổng thời gian là:

\[
T(V,E)=O(V+E)
\]

Không nên lấy V nhân với bậc ra lớn nhất nếu có thể đếm tổng số cạnh chính xác. Cận \(O(V\cdot \Delta)\), với \(\Delta\) là bậc ra lớn nhất, là một cận trên có thể đúng nhưng thường lỏng hơn \(O(V+E)\).

Ví dụ này cho công thức tổng quát theo đồ thị trạng thái:

\[
T=O(|\mathcal S|+|\mathcal E|)
\]

nếu mỗi trạng thái và mỗi cạnh chuyển được xử lý trong thời gian hằng số.

## 9. Khi chi phí chuyển khác nhau giữa các trạng thái

Giả sử mỗi trạng thái s có \(c(s)\) chuyển, mỗi chuyển tốn \(O(1)\). Khi đó:

\[
T=O\left(S+\sum_s c(s)\right)
\]

Nếu một số trạng thái có nhiều chuyển hơn hẳn các trạng thái khác, dùng tổng này thường chính xác hơn phép nhân S với số chuyển tối đa.

Ví dụ, trong một đồ thị thưa, phần lớn đỉnh có bậc thấp và tổng bậc ra bằng E. Thời gian duyệt chuyển là O(E), không phải lúc nào cũng cần O(VΔ) nếu E nhỏ hơn.

### 9.1. Cận trung bình không thay thế cận tổng

Nếu trung bình mỗi trạng thái có C chuyển, tổng số chuyển là SC theo định nghĩa trung bình. Nhưng khi chi phí của một số trạng thái đặc biệt lớn, hãy kiểm tra xem phép tính trung bình đã tính đủ các trạng thái chưa và có bỏ sót chi phí ngoài chuyển hay không.

Để chứng minh cận xấu nhất, có thể dùng:

\[
\sum_s c(s)\leq S\cdot \max_s c(s)
\]

Đây là cận trên tổng quát. Nếu biết tổng chuyển chính xác hoặc có cận chặt hơn, hãy dùng thông tin đó.

### 9.2. Chuyển trạng thái có thể sinh nhiều ứng viên trùng

Một trạng thái có thể được tạo ra từ nhiều tiền nhiệm. Nếu thuật toán liệt kê tất cả tiền nhiệm, mỗi cạnh hoặc lựa chọn vẫn phải được tính. Việc nhiều lựa chọn dẫn đến cùng một trạng thái đích không có nghĩa chúng miễn phí.

Ngược lại, nếu ta có thể gộp các lựa chọn trùng trước khi xử lý, số chuyển thực sự có thể giảm. Cần phân tích đúng cách cài đặt, không chỉ đếm số trạng thái phân biệt cuối cùng.

## 10. Top-down và bottom-up: số trạng thái được tính khác nhau

Hai cách triển khai quy hoạch động có thể tính các tập trạng thái khác nhau.

### 10.1. Top-down với memoization

Top-down bắt đầu từ trạng thái cần trả lời, gọi đệ quy đến các trạng thái phụ thuộc và lưu kết quả khi tính xong.

Ưu điểm:

- Chỉ tính các trạng thái thực sự được truy cập từ trạng thái ban đầu.
- Có thể tiết kiệm công việc nếu phần lớn bảng không thể đạt tới.
- Công thức chuyển thường gần với định nghĩa đệ quy tự nhiên.

Điều kiện quan trọng: mỗi trạng thái đã tính phải được nhận diện và lưu lại. Nếu tra cứu memo không hiệu quả hoặc khóa trạng thái được tạo bằng cách sao chép dữ liệu lớn, chi phí tra cứu và tạo khóa cần được tính.

Nếu số trạng thái đạt tới là R và mỗi trạng thái xét tối đa C chuyển với chi phí D, thời gian có dạng:

\[
O(RCD)
\]

cộng chi phí khởi tạo và tra cứu.

### 10.2. Bottom-up

Bottom-up xác định thứ tự tính các trạng thái và điền bảng từ các trạng thái cơ sở lên trạng thái cần trả lời.

Ưu điểm:

- Tránh overhead lời gọi đệ quy.
- Dễ dự đoán vùng nhớ và thứ tự truy cập.
- Có thể tối ưu lưu trữ bằng cách chỉ giữ các lớp phụ thuộc gần nhất.

Nếu duyệt toàn bộ bảng có S trạng thái, thời gian phụ thuộc tổng số chuyển được xét trong toàn bộ bảng. Các trạng thái không cần thiết vẫn tạo chi phí nếu vòng lặp duyệt chúng.

### 10.3. So sánh

| Đặc điểm | Top-down có memo | Bottom-up |
|---|---|---|
| Tập trạng thái | Thường là các trạng thái đạt tới | Thường là miền bảng được duyệt |
| Tránh tính lặp | Nhờ memoization | Mỗi ô được duyệt theo thứ tự |
| Overhead | Đệ quy, tra cứu và quản lý memo | Vòng lặp, khởi tạo bảng |
| Thứ tự phụ thuộc | Theo lời gọi đệ quy | Phải chọn thứ tự topo hoặc thứ tự hợp lệ |
| Tối ưu bộ nhớ | Lưu các trạng thái đã đạt tới | Có thể nén các lớp nếu phụ thuộc cho phép |

Không có cách nào luôn nhanh hơn. Nếu bảng dày và gần như mọi trạng thái đều cần, bottom-up thường có chi phí quản lý thấp. Nếu không gian trạng thái rất thưa, top-down có memo có thể tránh tính nhiều ô không cần thiết.

## 11. Khi công thức số trạng thái nhân số chuyển không còn đủ

Công thức \(O(SC)\) có thể sai hoặc quá lạc quan nếu bỏ qua các chi phí sau.

### 11.1. Không lưu kết quả nên trạng thái bị tính lặp

Một trạng thái có thể được gọi từ nhiều trạng thái cha. Nếu không memoize, cùng bài toán con bị giải lại nhiều lần. Khi đó số lời gọi không còn bằng số trạng thái phân biệt.

Cách khắc phục là đếm cây lời gọi thực tế, hoặc thêm memoization rồi phân tích số trạng thái phân biệt và số chuyển.

### 11.2. Số lựa chọn tăng theo kích thước trạng thái

Nếu trạng thái i xét i lựa chọn, C không phải hằng số. Với n trạng thái, tổng chuyển có thể là \(\Theta(n^2)\).

Không nên viết “mỗi trạng thái có một chuyển” chỉ vì công thức truy hồi có một biểu thức min hoặc max. Cần đếm số giá trị nằm trong miền của phép min/max.

### 11.3. Chi phí mỗi chuyển không hằng số

Một chuyển có thể:

- Sao chép chuỗi hoặc mảng.
- Tạo một đối tượng phức tạp.
- Tìm kiếm trong cấu trúc dữ liệu.
- Sắp xếp một tập ứng viên.
- Thực hiện phép toán trên số nguyên lớn.
- Duyệt một danh sách hoặc tập con.

Nếu chi phí mỗi chuyển là D, phải nhân hoặc cộng D vào tổng.

### 11.4. Tạo khóa trạng thái tốn thời gian

Top-down thường dùng tuple, chuỗi hoặc cấu trúc phức hợp làm khóa memo. Nếu tạo và băm khóa cần O(d) cho d thành phần, hoặc sao chép một chuỗi độ dài L, chi phí tra cứu không nhất thiết là O(1).

Mô hình RAM thường coi thao tác trên khóa có kích thước cố định là hằng số. Với khóa có kích thước tăng theo đầu vào, phải tính riêng.

### 11.5. Số học trên số nguyên lớn

Nếu giá trị dp có thể chứa O(n) bit, phép cộng hoặc so sánh không còn là \(O(1)\) trong mô hình bit. Khi đó, chi phí số học phụ thuộc độ dài biểu diễn.

Ví dụ, cộng hai số nguyên L bit có chi phí \(O(L)\) theo mô hình thao tác bit cơ bản. Nếu mỗi trạng thái thực hiện C phép cộng số lớn, cận thời gian có thể là \(O(SCL)\).

### 11.6. Truy vết và dựng lại nghiệm

Tính giá trị tối ưu có thể chỉ cần lưu một số nguyên cho mỗi trạng thái. Nhưng dựng lại lời giải có thể phải lưu quyết định, duyệt ngược bảng hoặc tạo một danh sách kết quả.

Nếu cần xuất k phần tử, riêng việc ghi kết quả đã cần \(\Omega(k)\) thời gian. Hãy phân biệt thời gian tính giá trị, thời gian truy vết và thời gian xuất nghiệm.

## 12. Bộ nhớ quy hoạch động: số trạng thái không tự động bằng peak memory

Nếu lưu một giá trị cho mỗi trạng thái, bộ nhớ bảng thường là O(S). Nhưng đây chỉ là phần lưu trạng thái.

Tổng bộ nhớ còn có thể gồm:

- Bảng memo hoặc mảng dp.
- Ngăn xếp đệ quy.
- Danh sách chuyển hoặc cấu trúc phụ.
- Dữ liệu đầu vào và đầu ra.
- Các đối tượng trung gian tạo khi chuyển trạng thái.
- Bảng cha hoặc quyết định dùng để truy vết.

Nếu mỗi trạng thái lưu một giá trị kích thước cố định, bảng dùng O(S). Nếu mỗi trạng thái lưu một chuỗi hoặc tập con kích thước phụ thuộc n, bộ nhớ có thể là O(Sn) hoặc lớn hơn.

### 12.1. Nén bộ nhớ cần chứng minh phụ thuộc

Có thể giảm bộ nhớ nếu trạng thái hiện tại chỉ phụ thuộc một số lớp trước đó.

Ví dụ Fibonacci chỉ cần hai giá trị trước. Ba lô 0/1 có thể nén từ bảng hai chiều xuống một chiều nếu duyệt sức chứa theo chiều giảm. LCS chỉ cần hai hàng nếu chỉ cần độ dài.

Nén bộ nhớ không tự động giảm số trạng thái logic hoặc số chuyển cần xét. Vì vậy, thời gian có thể vẫn là O(SC) trong khi bộ nhớ giảm đáng kể.

### 12.2. Bảng thưa và bảng dày

Nếu chỉ một phần nhỏ các tổ hợp trạng thái hợp lệ, lưu bảng dày có thể tốn O(S_max) bộ nhớ dù chỉ R trạng thái được dùng. Một từ điển hoặc bảng băm chỉ lưu trạng thái đạt tới có thể dùng O(R) bộ nhớ, nhưng có overhead cho khóa và tra cứu.

Cần so sánh:

- Số trạng thái tối đa theo tích miền.
- Số trạng thái hợp lệ.
- Số trạng thái đạt tới.
- Chi phí quản lý cấu trúc lưu trữ.

## 13. Quy trình phân tích thời gian quy hoạch động

Để tránh kết luận sai, hãy phân tích theo trình tự sau:

1. **Định nghĩa trạng thái:** trạng thái đại diện cho bài toán con nào và gồm những tham số nào?
2. **Xác định miền mỗi tham số:** mỗi thành phần có bao nhiêu giá trị hợp lệ?
3. **Đếm trạng thái:** tính số trạng thái được duyệt hoặc đạt tới, không chỉ số chiều của bảng.
4. **Viết chuyển trạng thái:** liệt kê chính xác các tiền nhiệm hoặc lựa chọn được xét.
5. **Đếm chuyển mỗi trạng thái:** nếu thay đổi theo trạng thái, dùng tổng \(\sum_s c(s)\).
6. **Tính chi phí một chuyển:** đọc bảng, so sánh, sao chép, tìm kiếm, số học lớn và tạo đối tượng.
7. **Kiểm tra tính duy nhất:** mỗi trạng thái được tính một lần nhờ thứ tự bottom-up hoặc memoization chưa?
8. **Cộng chi phí phụ:** khởi tạo, tra cứu, tạo khóa, truy vết và xuất kết quả.
9. **Phân tích bộ nhớ:** số giá trị lưu, kích thước mỗi giá trị, ngăn xếp và dữ liệu tạm.
10. **Nêu mô hình và tham số:** giữ n, m, W, V, E hoặc độ dài bit riêng nếu chúng độc lập.

Một cách viết tổng quát:

\[
T=O\left(
T_{\mathrm{init}}+
\sum_{s\in\mathcal S_{\mathrm{computed}}}
\left(
C_{\mathrm{lookup}}(s)+
\sum_{e\in E_s}C_{\mathrm{transition}}(e)
\right)
+T_{\mathrm{reconstruct}}
\right)
\]

Nếu các chi phí tra cứu và chuyển đều O(1), có S trạng thái và tối đa C chuyển trên mỗi trạng thái, biểu thức rút gọn thành O(SC), cộng phần truy vết nếu có.

### 13.1. Bảng kiểm nhanh

| Câu hỏi | Nếu câu trả lời là có | Hệ quả cần tính |
|---|---|---|
| Mỗi trạng thái được tính đúng một lần? | Có memo hoặc thứ tự bottom-up | Có thể đếm theo trạng thái |
| Mỗi trạng thái có tối đa C chuyển? | C đã được chặn | Dùng cận O(SC) |
| Mỗi chuyển O(1)? | Dữ liệu và phép toán có kích thước cố định | Không cần nhân thêm D |
| Có trạng thái không đạt tới? | Top-down bỏ qua chúng | Đếm R trạng thái thực tế |
| Chuyển có số lượng biến thiên? | Có trạng thái xét nhiều lựa chọn | Dùng tổng \(\sum_s c(s)\) |
| Có sao chép hoặc số học lớn? | Chi phí phụ thuộc kích thước | Đưa chi phí đó vào mỗi chuyển |
| Có truy vết nghiệm? | Cần dựng hoặc xuất kết quả | Cộng chi phí truy vết và đầu ra |

## 14. Những lỗi thường gặp

**Đếm số chiều của bảng thay cho số trạng thái.** Bảng hai chiều có thể có nm trạng thái, không phải chỉ n hoặc m.

**Coi số chuyển luôn là hằng số.** Một trạng thái có thể phải xét mọi lựa chọn trước đó, khiến số chuyển tăng theo n.

**Quên memoization.** Có ít trạng thái phân biệt không có nghĩa cây lời gọi chỉ có từng ấy nút nếu cùng trạng thái bị giải lại nhiều lần.

**Bỏ qua chi phí một chuyển.** Nối chuỗi, sao chép mảng, tìm kiếm và số học lớn có thể tốn nhiều hơn O(1).

**Dùng bậc trung bình thay cho tổng chuyển khi cần cận xấu nhất.** Nếu bậc trạng thái biến thiên, hãy cộng tổng hoặc dùng cận lớn nhất có chứng minh.

**Nhầm số trạng thái tối đa với số trạng thái đạt tới.** Bottom-up có thể duyệt cả bảng; top-down có memo có thể chỉ tính phần reachable.

**Bỏ qua chi phí khởi tạo.** Tạo và gán giá trị mặc định cho bảng S ô có thể tốn O(S).

**Kết luận bộ nhớ bằng thời gian.** O(SC) thời gian không nói rằng bộ nhớ là O(SC). Nếu lưu một giá trị mỗi trạng thái, bảng có thể là O(S), cộng dữ liệu phụ.

**Cho rằng nén bảng làm giảm thời gian.** Nén bộ nhớ có thể giữ nguyên số trạng thái và số chuyển.

**Quên độ dài biểu diễn đầu vào.** O(nW) trong ba lô phụ thuộc giá trị W, nên có thể là giả đa thức theo mã hóa nhị phân.

**Bỏ qua truy vết và xuất nghiệm.** Tính giá trị tối ưu và tạo lời giải cụ thể là hai phần có thể có chi phí khác nhau.

## 15. Bài tập tự kiểm tra

**Bài 1.** Một bảng dp[i][j] có \(0\leq i\leq n\) và \(0\leq j\leq m\). Mỗi trạng thái xét tối đa bốn chuyển, mỗi chuyển O(1). Hãy xác định cận thời gian.

**Bài 2.** Một thuật toán có n trạng thái. Trạng thái i xét i lựa chọn, mỗi lựa chọn O(1). Tổng số chuyển được xét là bao nhiêu?

**Bài 3.** Vì sao đệ quy Fibonacci không memoization không thể phân tích thời gian chỉ bằng số trạng thái phân biệt nhân hai chuyển?

**Bài 4.** Bài toán ba lô 0/1 có n món và sức chứa W. Vì sao độ phức tạp O(nW) được gọi là giả đa thức?

**Bài 5.** Với đồ thị DAG có V đỉnh và E cạnh, mỗi đỉnh là một trạng thái và mỗi cạnh là một chuyển. Vì sao thời gian có thể là O(V+E) thay vì O(V) nhân bậc ra lớn nhất?

**Bài 6.** Một chuyển tạo chuỗi mới có độ dài tối đa L bằng cách sao chép ký tự. Nếu có S trạng thái và C chuyển mỗi trạng thái, hãy cho cận thời gian.

**Bài 7.** Top-down có memo chỉ tính R trạng thái đạt tới trong khi bảng bottom-up có S ô. Khi nào top-down có thể tiết kiệm công việc?

**Bài 8.** Một DP lưu một chuỗi độ dài O(n) ở mỗi trạng thái trong S trạng thái. Bộ nhớ bảng có thể là bao nhiêu?

**Bài 9.** Một DP có O(SC) thời gian và bảng lưu một giá trị cố định cho mỗi trạng thái. Vì sao không thể kết luận bộ nhớ là O(SC)?

**Bài 10.** Nếu chỉ cần giá trị tối ưu, một bảng có thể được nén xuống hai hàng. Điều kiện quan trọng nào phải được kiểm tra trước khi nén?

### Gợi ý đáp án

1. Có \((n+1)(m+1)=\Theta(nm)\) trạng thái, tối đa bốn chuyển O(1) mỗi trạng thái. Thời gian \(O(nm)\).
2. Tổng số chuyển là \(1+2+\cdots+n=n(n+1)/2=\Theta(n^2)\).
3. Cùng trạng thái F(k) được gọi lại từ nhiều nhánh. Số nút trong cây lời gọi lớn hơn số trạng thái phân biệt; memoization mới bảo đảm mỗi trạng thái chỉ mở rộng một lần.
4. W là giá trị số, trong khi độ dài biểu diễn W chỉ là \(\Theta(\log W)\). Thời gian đa thức theo W chưa chắc đa thức theo số bit đầu vào.
5. Tổng bậc ra của tất cả đỉnh bằng E. Cộng các chuyển trên toàn bộ trạng thái cho O(E), cộng xử lý đỉnh O(V).
6. Mỗi chuyển O(L), nên thời gian \(O(SCL)\), cộng chi phí phụ.
7. Khi chỉ một phần nhỏ trong S trạng thái có thể đạt tới từ trạng thái ban đầu, R nhỏ hơn S đáng kể và chi phí quản lý memo không lấn át phần tiết kiệm.
8. Có thể là O(Sn) nếu mỗi trạng thái giữ một chuỗi dài O(n), chưa tính overhead đối tượng.
9. Nếu mỗi trạng thái chỉ lưu một giá trị kích thước cố định, bảng cần O(S) ô. C là số chuyển được xét để tính thời gian, không phải số giá trị nhất thiết phải lưu đồng thời.
10. Phải xác định trạng thái hiện tại chỉ phụ thuộc những hàng nào và chọn thứ tự duyệt bảo đảm giá trị cũ chưa bị ghi đè trước khi sử dụng.

## Kết luận

Công thức “thời gian quy hoạch động bằng số trạng thái nhân chi phí chuyển” chỉ đáng tin khi ta đếm đúng tập trạng thái được tính, bảo đảm mỗi trạng thái được xử lý một số lần bị chặn và tính đủ số chuyển cùng chi phí của từng chuyển. Dạng tổng quát là cộng chi phí của mọi trạng thái; O(SC) là cận thuận tiện khi có S trạng thái và tối đa C chuyển với chi phí hằng số trên mỗi chuyển.

Hãy tách số trạng thái, số chuyển, chi phí mỗi chuyển, chi phí khởi tạo và truy vết. Với top-down, kiểm tra memoization và số trạng thái đạt tới; với bottom-up, kiểm tra vùng bảng thực sự được duyệt. Giữ các tham số độc lập như n, m, W, V và E trong kết quả, đồng thời phân biệt thời gian với bộ nhớ. Cách đếm này giúp đánh giá đúng thuật toán quy hoạch động và nhận ra khi một công thức ngắn gọn đang che giấu một vòng lặp hoặc thao tác tốn kém.
