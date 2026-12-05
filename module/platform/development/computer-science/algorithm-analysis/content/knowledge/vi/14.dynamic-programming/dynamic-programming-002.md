# Số trạng thái có thể có khác với số trạng thái thực sự đạt tới

*Chương: Quy hoạch động*

Khi thiết kế quy hoạch động (dynamic programming, DP), ta thường mô tả trạng thái bằng một hoặc nhiều tham số rồi đếm số tổ hợp giá trị của các tham số đó. Tích các miền giá trị tạo ra một **không gian trạng thái ứng viên**. Tuy nhiên, không phải mọi tổ hợp đều có thể xuất hiện trong một quá trình hợp lệ. Một phần của không gian có thể không bao giờ đạt tới từ trạng thái khởi đầu.

Phân biệt hai số lượng này giúp ta hiểu đúng chi phí của thuật toán:

- **Số trạng thái có thể có** là số trạng thái trong miền mà cách định nghĩa DP cho phép xem xét.
- **Số trạng thái đạt tới** là số trạng thái thực sự có thể được sinh ra từ các trạng thái khởi đầu thông qua các chuyển trạng thái hợp lệ.

Nếu miền ứng viên có \(N\) trạng thái nhưng chỉ có \(|R|\) trạng thái đạt tới, với \(|R|\ll N\), một cách cài đặt chỉ xử lý các trạng thái đạt tới có thể tiết kiệm thời gian và bộ nhớ đáng kể. Ngược lại, một bảng DP dày vẫn có thể duyệt toàn bộ \(N\) ô, kể cả các ô không thể đạt tới.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Trong DP, đếm đúng số trạng thái được xét và số trạng thái thực sự xử lý là cơ sở để đánh giá chi phí theo kích thước đầu vào.

## 1. Trạng thái DP là gì?

Một trạng thái DP tóm tắt phần thông tin cần thiết để giải một bài toán con. Trạng thái phải đủ thông tin để:

1. Xác định bài toán con đang được giải.
2. Tính kết quả của trạng thái từ các trạng thái liên quan.
3. Bảo đảm hai lịch sử khác nhau nhưng có cùng trạng thái không cần được phân biệt thêm đối với phần còn lại của bài toán.

Ví dụ:

- \(dp[i]\): kết quả tốt nhất sau khi xét \(i\) phần tử.
- \(dp[i][w]\): kết quả tốt nhất khi xét \(i\) món đồ với giới hạn trọng lượng \(w\).
- \(dp[i][j]\): số cách hoặc chi phí liên quan đến hai tiền tố có độ dài \(i\) và \(j\).
- \(dp[S]\): kết quả gắn với tập con có mặt nạ bit \(S\).

Các tham số của trạng thái tạo ra miền giá trị ứng viên. Nếu \(i\) chạy từ 0 đến \(n\) và \(w\) chạy từ 0 đến \(W\), số cặp chỉ số là:

\[
N=(n+1)(W+1).
\]

Đây là số ô có thể cấp phát trong một bảng hai chiều. Nó chưa cho biết bao nhiêu ô tương ứng với tình huống thực sự có thể xảy ra.

## 2. Ba tập trạng thái cần phân biệt

Để tránh dùng từ “trạng thái có thể” theo nhiều nghĩa, ta tách ba tập:

**Miền ứng viên \(D\):** mọi tổ hợp tham số mà cấu trúc dữ liệu hoặc vòng lặp của thuật toán có thể biểu diễn.

**Tập trạng thái hợp lệ \(V\):** các trạng thái thỏa bất biến và ràng buộc của bài toán. Một trạng thái có thể biểu diễn được bằng chỉ số nhưng vẫn vô nghĩa về mặt ngữ nghĩa.

**Tập trạng thái đạt tới \(R\):** các trạng thái hợp lệ có thể được sinh ra từ trạng thái khởi đầu bằng một chuỗi chuyển trạng thái hợp lệ.

Thông thường:

\[
R\subseteq V\subseteq D.
\]

Ví dụ với \(dp[i][w]\), miền ứng viên có thể chứa mọi \(0\le i\le n\), \(0\le w\le W\). Nếu trọng lượng các món đều là số nguyên dương, trạng thái \((i,w)\) có thể không đạt tới vì không có tập con nào trong \(i\) món đầu có tổng trọng lượng đúng bằng \(w\). Một số trạng thái còn có thể bị loại ngay từ đầu bởi ràng buộc như \(w\) lớn hơn tổng trọng lượng đã xét.

Trong một số tài liệu, “state space” được dùng để chỉ tập hợp tất cả trạng thái hợp lệ, không bao gồm các tổ hợp vô nghĩa. Khi phân tích một thuật toán cụ thể, hãy định nghĩa rõ miền đang đếm để tránh so sánh hai số lượng không cùng phạm vi.

## 3. Mô hình trạng thái bằng đồ thị có hướng

Ta có thể xem DP như một đồ thị có hướng:

- Mỗi đỉnh là một trạng thái.
- Một cạnh \(u\to v\) biểu diễn phép chuyển hợp lệ từ trạng thái \(u\) sang trạng thái \(v\).
- Tập đỉnh ban đầu \(S_0\) chứa trạng thái khởi tạo.

Tập trạng thái đạt tới là bao đóng của \(S_0\) theo các cạnh chuyển:

\[
R=\{v\mid \text{có một đường đi từ một }s\in S_0
\text{ đến }v\}.
\]

Tương đương, \(R\) là tập nhỏ nhất thỏa:

1. \(S_0\subseteq R\).
2. Nếu \(u\in R\) và có chuyển trạng thái hợp lệ \(u\to v\), thì \(v\in R\).

Nếu đồ thị trạng thái là DAG (đồ thị có hướng không chu trình), ta có thể tính DP theo thứ tự topo. Đây là cấu trúc thường gặp khi mỗi chuyển trạng thái làm tăng chỉ số bước, tăng số phần tử đã xét hoặc giảm một đại lượng nguyên không âm.

### 3.1. Trạng thái đạt tới không chỉ phụ thuộc miền chỉ số

Hai trạng thái có chỉ số nằm trong giới hạn vẫn có thể khác nhau về khả năng đạt tới. Khả năng đạt tới phụ thuộc:

- Trạng thái khởi tạo.
- Các điều kiện của chuyển trạng thái.
- Dữ liệu đầu vào cụ thể.
- Bất biến phải được duy trì qua mọi bước.

Do đó, chỉ nhìn thấy \(0\le i\le n\) và \(0\le w\le W\) không đủ để khẳng định mọi cặp \((i,w)\) đều có ý nghĩa hoặc đạt tới.

## 4. Đếm số trạng thái ứng viên

Nếu trạng thái có \(d\) thành phần độc lập về miền chỉ số:

\[
s=(x_1,x_2,\ldots,x_d),
\]

và thành phần \(x_j\) có \(m_j\) giá trị, số trạng thái ứng viên tối đa là:

\[
\boxed{N=\prod_{j=1}^{d}m_j.}
\]

Ví dụ:

| Dạng trạng thái | Miền chỉ số | Số trạng thái ứng viên |
|---|---|---:|
| \(dp[i]\) | \(0\le i\le n\) | \(n+1\) |
| \(dp[i][w]\) | \(0\le i\le n,\ 0\le w\le W\) | \((n+1)(W+1)\) |
| \(dp[i][j]\) | \(0\le i\le n,\ 0\le j\le m\) | \((n+1)(m+1)\) |
| \(dp[i][j][k]\) | Ba miền lần lượt có \(n+1,m+1,K+1\) giá trị | \((n+1)(m+1)(K+1)\) |
| \(dp[S]\) | \(S\) là tập con của \(n\) phần tử | \(2^n\) |
| \(dp[S][v]\) | Tập con \(S\), vị trí \(v\) trong \(n\) phần tử | \(n2^n\) |

Đây là cận trên cấu trúc. Tập trạng thái hợp lệ và tập đạt tới có thể nhỏ hơn nhiều.

## 5. Ví dụ chính: bài toán tổng tập con

Cho các số nguyên dương \(a_1,a_2,\ldots,a_n\) và giới hạn \(S\). Ta muốn biết có tập con nào có tổng bằng một giá trị mục tiêu hay không.

Định nghĩa trạng thái:

\[
dp[i][s]=
\begin{cases}
\text{true},&\text{nếu có tập con của }i\text{ phần tử đầu có tổng }s,\\
\text{false},&\text{nếu không có.}
\end{cases}
\]

Miền ứng viên:

\[
0\le i\le n,\qquad 0\le s\le S.
\]

Vì vậy:

\[
N=(n+1)(S+1).
\]

Điều kiện ban đầu:

\[
dp[0][0]=\text{true}.
\]

Với phần tử tiếp theo có giá trị \(a_{i+1}\), các chuyển trạng thái là:

\[
dp[i+1][s]\gets dp[i+1][s]\lor dp[i][s]
\]

và nếu \(s+a_{i+1}\le S\):

\[
dp[i+1][s+a_{i+1}]
\gets dp[i+1][s+a_{i+1}]\lor dp[i][s].
\]

Một tổng chỉ đạt tới nếu nó là tổng của một tập con thực sự. Các số nằm trong khoảng \([0,S]\) nhưng không thể tạo thành từ các phần tử đã xét vẫn thuộc miền ứng viên, nhưng không thuộc tập đạt tới.

### 5.1. Minh họa với hai phần tử

Xét:

\[
a=[4,6],\qquad S=10.
\]

Các trạng thái đạt tới theo từng lớp \(i\):

| Số phần tử đã xét \(i\) | Các tổng đạt tới \(s\) |
|---:|---|
| 0 | \(\{0\}\) |
| 1 | \(\{0,4\}\) |
| 2 | \(\{0,4,6,10\}\) |

Miền ứng viên có:

\[
N=(2+1)(10+1)=33
\]

trạng thái \((i,s)\). Nhưng số trạng thái đạt tới chỉ là:

\[
R=1+2+4=7.
\]

Các trạng thái như \((1,1)\), \((1,2)\), \((2,3)\) hay \((2,8)\) nằm trong miền chỉ số nhưng không thể được tạo ra từ trạng thái ban đầu \((0,0)\).

Ví dụ này cho thấy:

\[
R\le N,
\]

và trong một số đầu vào, bất đẳng thức có thể rất chặt.

### 5.2. Cận từ số tập con

Sau khi xét \(i\) phần tử, chỉ có \(2^i\) cách chọn hoặc không chọn từng phần tử. Do đó số tổng phân biệt đạt tới không thể vượt quá:

\[
|R_i|\le\min(2^i,S+1).
\]

Nếu các giá trị phần tử tạo ra nhiều tổng trùng nhau, số trạng thái đạt tới còn nhỏ hơn. Nếu giới hạn \(S\) nhỏ, số tổng bị chặn bởi \(S+1\), bất kể có bao nhiêu tập con.

## 6. Bảng dày có thể xử lý cả trạng thái không đạt tới

Một cách cài đặt trực tiếp dùng bảng Boolean:

~~~python
def subset_sum_dense(a, S):
    n = len(a)
    dp = [[False] * (S + 1) for _ in range(n + 1)]
    dp[0][0] = True

    for i, x in enumerate(a):
        for s in range(S + 1):
            if dp[i][s]:
                dp[i + 1][s] = True
                if s + x <= S:
                    dp[i + 1][s + x] = True

    return dp[n][S]
~~~

Ở mỗi lớp \(i\), vòng lặp vẫn duyệt mọi \(S+1\) giá trị tổng. Điều kiện if ngăn chuyển từ trạng thái không đạt tới, nhưng không loại bỏ chi phí quét qua ô đó.

Vì vậy:

\[
T_{\mathrm{dense}}(n,S)=O(nS),
\]

và bảng đầy đủ cần:

\[
M_{\mathrm{dense}}(n,S)=O(nS).
\]

Nếu chỉ lưu hai lớp liên tiếp, bộ nhớ có thể giảm còn \(O(S)\), nhưng thời gian vẫn là \(O(nS)\) vì mỗi lớp vẫn quét toàn bộ miền tổng.

Điểm quan trọng: số trạng thái đạt tới \(|R|\) có thể nhỏ, nhưng cài đặt dày không tự động có thời gian \(O(|R|)\).

## 7. Xử lý thưa chỉ trên các trạng thái đạt tới

Ta có thể duy trì một tập các tổng thực sự đạt tới:

~~~python
def subset_sum_sparse(a, S):
    reachable = {0}

    for x in a:
        next_reachable = set(reachable)
        for s in reachable:
            if s + x <= S:
                next_reachable.add(s + x)
        reachable = next_reachable

    return S in reachable
~~~

Ở mỗi bước, thuật toán chỉ duyệt các tổng đã đạt tới ở lớp trước. Tập mới chứa:

- Mọi tổng cũ, tương ứng với việc không chọn phần tử mới.
- Mọi tổng cũ cộng giá trị phần tử mới, tương ứng với việc chọn phần tử đó.

Nếu \(R_i\) là tập tổng đạt tới sau khi xét \(i\) phần tử, chi phí kỳ vọng của thao tác với tập băm thường là:

\[
O\left(\sum_{i=0}^{n-1}|R_i|\right)
\]

với giả thiết thao tác thêm và tra cứu tập băm có thời gian kỳ vọng \(O(1)\). Bộ nhớ của hai tập đang giữ là \(O(\max_i|R_i|)\). Nếu cần lưu lại toàn bộ lớp để truy vết hoặc tái dựng lời giải, bộ nhớ có thể là \(O(\sum_i|R_i|)\).

Vì \(|R_i|\le S+1\), cận xấu nhất vẫn là \(O(nS)\). Nhưng nếu mỗi lớp chỉ có ít tổng đạt tới, cách thưa có thể giảm đáng kể công việc thực tế.

### 7.1. Vì sao cách thưa không bỏ sót trạng thái?

Chứng minh bằng quy nạp theo số phần tử đã xét:

**Cơ sở:** Khi chưa xét phần tử nào, chỉ có thể chọn tập rỗng, tổng bằng 0. Vì vậy \(R_0=\{0\}\) là chính xác.

**Bước quy nạp:** Giả sử \(R_i\) chứa đúng tất cả tổng có thể tạo từ \(i\) phần tử đầu. Với phần tử mới \(a_{i+1}\), mọi tập con của \(i+1\) phần tử thuộc một trong hai nhóm:

- Không chứa phần tử mới, nên tổng thuộc \(R_i\).
- Có chứa phần tử mới, nên tổng bằng \(s+a_{i+1}\) với \(s\in R_i\).

Thuật toán tạo chính xác hợp của hai nhóm đó, đồng thời loại tổng vượt giới hạn \(S\). Vì vậy tập mới chứa đúng các trạng thái đạt tới sau \(i+1\) phần tử.

## 8. Ví dụ: DP trên lưới có vật cản

Cho lưới \(m\times n\), bắt đầu ở ô \((0,0)\), chỉ được đi sang phải hoặc đi xuống, và một số ô bị chặn.

Miền trạng thái ứng viên là:

\[
D=\{(i,j)\mid 0\le i<m,\ 0\le j<n\}.
\]

Số trạng thái ứng viên:

\[
N=mn.
\]

Trạng thái khởi đầu là \((0,0)\). Một chuyển trạng thái có thể đi:

\[
(i,j)\to(i+1,j)
\]

hoặc:

\[
(i,j)\to(i,j+1),
\]

nếu ô đích nằm trong lưới và không bị chặn.

Một ô có tọa độ hợp lệ nhưng nằm sau một bức tường không thể vượt qua có thể không đạt tới từ ô bắt đầu. Tập trạng thái đạt tới \(R\) khi đó là tập ô có đường đi hợp lệ từ \((0,0)\).

### 8.1. Đếm trạng thái đạt tới

Giả sử lưới có nhiều vật cản chia vùng phía dưới thành các miền tách biệt. Tất cả \(mn\) ô vẫn thuộc miền tọa độ ứng viên, nhưng chỉ các ô trong vùng liên thông có hướng từ điểm bắt đầu mới đạt tới.

Nếu dùng bảng dày:

~~~python
for i in range(m):
    for j in range(n):
        if blocked[i][j]:
            continue
        dp[i][j] = ways_from_top + ways_from_left
~~~

hai vòng lặp vẫn duyệt \(mn\) ô, dù một phần lớn không thể đạt tới.

Nếu dùng DFS/BFS từ ô bắt đầu, ta chỉ thăm các ô đạt tới. Với mỗi ô có tối đa hai cạnh đi ra, thời gian là:

\[
O(|R|+|E_R|)=O(|R|),
\]

vì \(|E_R|\le2|R|\). Bộ nhớ cho hàng đợi hoặc ngăn xếp và tập đánh dấu là \(O(|R|)\).

Nếu mục tiêu là tính số đường đi, ta có thể truyền giá trị DP theo thứ tự topo trên các ô đã đạt tới. Cần bảo đảm thứ tự xử lý tôn trọng mọi cạnh phụ thuộc.

## 9. Trạng thái hợp lệ chưa chắc đạt tới

Một trạng thái có thể thỏa mọi ràng buộc cục bộ nhưng vẫn không có đường đi từ trạng thái khởi đầu.

Ví dụ, trong bài toán tổng tập con với các số \([4,6]\), trạng thái \((2,8)\) có:

- \(i=2\) nằm trong miền số phần tử đã xét.
- \(s=8\) nằm trong miền tổng từ 0 đến 10.
- Nhưng không có tập con nào của \(\{4,6\}\) có tổng bằng 8.

Vì vậy trạng thái này là một tổ hợp chỉ số hợp lệ, nhưng không đạt tới theo các chuyển trạng thái từ \((0,0)\).

Một ví dụ khác là DP đường đi trên đồ thị: đỉnh \(v\) tồn tại trong đồ thị và có thể được dùng làm một trạng thái, nhưng nếu không có đường đi từ nguồn \(s\) đến \(v\), trạng thái “đã đến \(v\) từ \(s\)” không đạt tới.

## 10. Cận reachability bằng bất biến

Ta có thể suy ra trạng thái nào không đạt tới mà không cần chạy toàn bộ thuật toán. Công cụ chính là bất biến.

Một bất biến là điều kiện đúng ở trạng thái khởi đầu và được bảo toàn qua mọi chuyển trạng thái. Nếu một trạng thái vi phạm bất biến, nó không thể đạt tới.

Ví dụ:

- Nếu mọi phần tử đều chẵn và tổng ban đầu bằng 0, mọi tổng đạt tới trong bài toán tổng tập con đều chẵn.
- Nếu mỗi bước chỉ tăng tọa độ \(i\) hoặc \(j\), trạng thái đạt tới từ \((0,0)\) phải có \(i,j\ge0\).
- Nếu một thao tác làm tăng số lượng phần tử đã chọn đúng một đơn vị, chỉ số lớp \(i\) phải phù hợp với số thao tác đã thực hiện.
- Nếu tổng tài nguyên không thể tăng quá tổng đầu vào, trạng thái có lượng tài nguyên lớn hơn cận đó không thể đạt tới.

Với ví dụ \([4,6]\), ước chung lớn nhất là 2, nên mọi tổng đạt tới phải chia hết cho 2. Điều này loại các tổng lẻ. Nhưng điều kiện chẵn chỉ là điều kiện cần, chưa đủ: tổng 2 và 8 cũng chẵn nhưng vẫn không đạt tới. Một bất biến có thể giúp giảm miền tìm kiếm mà không nhất thiết mô tả chính xác toàn bộ tập đạt tới.

## 11. Đếm trạng thái đạt tới bằng quy nạp hoặc duyệt đồ thị

Có hai cách phổ biến để xác định tập đạt tới:

**Phân tích toán học:** mô tả các trạng thái có thể được tạo ra bằng bất biến, công thức hoặc quy nạp. Cách này có thể cho cận chặt mà không cần liệt kê từng trạng thái.

**Duyệt đồ thị trạng thái:** bắt đầu từ \(S_0\), dùng BFS, DFS hoặc một hàng đợi để sinh các trạng thái mới, đánh dấu để không xử lý lặp.

Mã giả tổng quát:

~~~text
reachable = tập rỗng
frontier = các trạng thái khởi đầu

while frontier không rỗng:
    lấy một trạng thái u khỏi frontier
    nếu u đã được đánh dấu:
        tiếp tục
    đánh dấu u là đã đạt tới
    với mỗi trạng thái v sinh từ u:
        nếu v hợp lệ và chưa được đánh dấu:
            thêm v vào frontier
~~~

Nếu mỗi trạng thái chỉ được đánh dấu một lần và mỗi cạnh từ trạng thái đạt tới được xét số lần hằng số, thời gian duyệt là:

\[
O(|R|+|E_R|).
\]

Với DP, đồ thị thường là DAG nên có thể dùng thứ tự topo thay cho hàng đợi tổng quát. Nếu trạng thái có chu trình, cần xử lý chu trình theo đúng ngữ nghĩa bài toán; không thể mặc định một lượt topo tồn tại.

## 12. Bottom-up, top-down và ý nghĩa của “đã được tính”

Có một khác biệt quan trọng giữa trạng thái đạt tới theo chiều chuyển tiếp và trạng thái được đánh giá trong một cách cài đặt.

### 12.1. Bottom-up dày

Bottom-up dày thường duyệt theo miền chỉ số:

~~~python
for i in range(n + 1):
    for s in range(S + 1):
        tinh_dp(i, s)
~~~

Vòng lặp có thể tính hoặc kiểm tra mọi trạng thái ứng viên, kể cả những trạng thái không đạt tới. Số trạng thái được duyệt gần \(N\), dù chỉ \(R\) trạng thái có giá trị có ý nghĩa.

### 12.2. Bottom-up thưa

Bottom-up thưa duy trì danh sách hoặc tập các trạng thái đang đạt tới, rồi chỉ sinh các trạng thái kế tiếp từ chúng. Nếu cấu trúc dữ liệu hỗ trợ thêm và tra cứu hiệu quả, số trạng thái xử lý có thể gần \(R\).

### 12.3. Top-down có memoization

Top-down bắt đầu từ trạng thái đích cần trả lời rồi đệ quy đến các trạng thái phụ thuộc của nó. Tập trạng thái được đánh giá là **bao đóng phụ thuộc** của trạng thái đích: những trạng thái cần tính để giải trạng thái đích.

Tập này không nhất thiết giống tập đạt tới khi đi xuôi từ trạng thái khởi đầu. Hai khái niệm dùng hai hướng quan hệ khác nhau:

- Đạt tới xuôi: từ trạng thái khởi đầu theo các chuyển trạng thái của bài toán.
- Được top-down đánh giá: từ trạng thái truy vấn theo các cạnh phụ thuộc của công thức truy hồi.

Memoization bảo đảm mỗi trạng thái được tính tối đa một lần, nhưng số trạng thái được tính phụ thuộc truy vấn và cấu trúc phụ thuộc. Nếu một truy vấn chỉ cần một phần nhỏ của toàn bộ miền, top-down có thể tránh tính phần còn lại.

### 12.4. Không đồng nhất ba số lượng

Khi phân tích, nên ghi riêng:

- \(N=|D|\): số trạng thái ứng viên.
- \(r=|R|\): số trạng thái đạt tới theo chuyển tiếp đã định nghĩa.
- \(Q\): số trạng thái thực sự được thuật toán đánh giá hoặc duyệt.

Với bottom-up dày, \(Q\) có thể gần \(N\). Với bottom-up thưa, \(Q\) có thể gần \(R\). Với top-down, \(Q\) là số trạng thái trong bao đóng phụ thuộc của truy vấn. Tùy chiều định nghĩa chuyển tiếp, \(Q\) có thể khác \(R\).

## 13. Độ phức tạp theo số trạng thái được xử lý

Giả sử mỗi trạng thái \(u\) có một tập chuyển tiếp \(Succ(u)\). Đặt:

\[
E_R=\sum_{u\in R}|Succ(u)\cap R|.
\]

Nếu thuật toán xử lý mỗi trạng thái đạt tới một lần và xét mỗi chuyển tiếp một số lần hằng số, cận thời gian thường là:

\[
T_{\mathrm{sparse}}=O(|R|+|E_R|).
\]

Nếu mỗi trạng thái có tối đa \(c\) chuyển tiếp, với \(c\) là hằng số:

\[
T_{\mathrm{sparse}}=O(|R|).
\]

Với bảng dày, nếu thuật toán duyệt mọi trạng thái ứng viên và thực hiện công việc hằng số mỗi ô:

\[
T_{\mathrm{dense}}=O(N).
\]

Nếu mỗi ô xét \(d\) lựa chọn hoặc chuyển tiếp:

\[
T_{\mathrm{dense}}=O(Nd).
\]

Các công thức này cần tính cả chi phí sinh chuyển trạng thái và tra cứu kết quả. Nếu mỗi lần chuyển phải quét một tập lớn hoặc sắp xếp danh sách, chi phí trên cạnh không còn là hằng số.

## 14. Phân tích bộ nhớ

Số trạng thái được lưu và số trạng thái được tính cũng có thể khác nhau.

- Bảng dày lưu toàn bộ miền: \(O(N)\) ô.
- Bảng hai lớp chỉ lưu lớp hiện tại và lớp trước: có thể giảm xuống số trạng thái của hai lớp.
- Tập thưa chỉ lưu trạng thái đạt tới: \(O(|R|)\) phần tử, cộng overhead của cấu trúc dữ liệu.
- Memoization lưu các trạng thái được đánh giá: thường \(O(Q)\) mục, cộng ngăn xếp đệ quy.

Với subset sum:

- Bảng đầy đủ cần \(O(nS)\) bộ nhớ.
- Bảng cuộn theo hai lớp cần \(O(S)\).
- Tập thưa hai lớp cần \(O(\max_i|R_i|)\) phần tử đang sống.

Nếu cần truy vết tập con để biết phần tử nào được chọn, có thể phải lưu quyết định hoặc toàn bộ các lớp. Vì vậy tối ưu bộ nhớ cho giá trị cuối cùng có thể khác với tối ưu bộ nhớ để khôi phục nghiệm.

## 15. Khi nào tập trạng thái đạt tới nhỏ hơn nhiều?

Tập đạt tới thường thưa khi có ràng buộc cấu trúc mạnh:

- **Ràng buộc số học:** chỉ các tổng thỏa điều kiện chia hết, chẵn lẻ hoặc cận tài nguyên mới đạt tới.
- **Ràng buộc đồ thị:** chỉ các đỉnh có đường đi từ nguồn mới đạt tới.
- **Ràng buộc thứ tự:** chỉ những tiền tố hoặc khoảng thỏa bất biến mới được sinh ra.
- **Ràng buộc tổ hợp:** chỉ một phần các mặt nạ bit có thể xuất hiện do các cạnh hoặc lựa chọn bị cấm.
- **Ràng buộc truy vấn:** top-down chỉ cần tính các trạng thái phụ thuộc của truy vấn hiện tại.

Ví dụ, trong DP trên tập con, miền có \(2^n\) mặt nạ. Nếu các phép chuyển chỉ thêm một phần tử theo một quan hệ phụ thuộc chặt, số mặt nạ đạt tới có thể nhỏ hơn \(2^n\). Nhưng nếu mọi phần tử đều có thể được thêm theo mọi thứ tự hợp lệ, hầu hết hoặc tất cả tập con có thể đạt tới.

Không thể khẳng định DP thưa luôn nhanh hơn. Có bài toán mà gần như mọi trạng thái đều đạt tới, khi đó chi phí của tập băm hoặc cấp phát động có thể lớn hơn một bảng dày liên tục.

## 16. Tận dụng cận và bất biến để giảm miền trạng thái

Trước khi chọn cách cài đặt, hãy tìm các điều kiện cần cho một trạng thái có thể đạt tới.

### 16.1. Cận trên và cận dưới

Nếu một trạng thái lưu tổng trọng lượng \(w\) sau khi xét \(i\) món, thì:

\[
0\le w\le \min(W,\sum_{j=1}^{i}weight_j).
\]

Các giá trị lớn hơn tổng trọng lượng đã xét không thể đạt tới. Nếu chỉ số \(i\) được cố định, miền tổng có thể nhỏ hơn \(W+1\).

### 16.2. Tính chẵn lẻ hoặc đồng dư

Nếu mọi bước chỉ cộng một số chia hết cho \(d\), và tổng ban đầu chia hết cho \(d\), mọi trạng thái tổng đạt tới cũng phải đồng dư 0 modulo \(d\).

Khi đó có thể biểu diễn trạng thái bằng thương \(w/d\) nếu mọi điều kiện khác vẫn được bảo toàn. Tuy nhiên, nếu có bước chuyển cộng số không chia hết cho \(d\), phép rút gọn này không còn hợp lệ.

### 16.3. Quan hệ giữa các thành phần trạng thái

Một DP hai chiều có thể dùng chỉ số \((i,j)\) nhưng bất biến buộc \(j\le i\). Khi đó miền tam giác có:

\[
N_{\mathrm{valid}}=\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}2
=\Theta(n^2),
\]

thay vì \((n+1)^2\) trạng thái của hình vuông. Nếu còn các ràng buộc khác, tập đạt tới có thể nhỏ hơn nữa.

## 17. Tối ưu trạng thái thưa bằng frontier

Trong nhiều DP theo từng bước, ta không cần lưu mọi trạng thái đã đạt tới ở tất cả các lớp. Chỉ cần giữ **frontier**: tập trạng thái đang hoạt động để sinh lớp kế tiếp.

Ví dụ subset sum:

~~~python
reachable = {0}

for x in a:
    next_reachable = set()
    for s in reachable:
        next_reachable.add(s)
        if s + x <= S:
            next_reachable.add(s + x)
    reachable = next_reachable
~~~

Ở mỗi vòng, reachable chỉ chứa tổng sau các phần tử đã xử lý. Sau khi tạo next_reachable, tập cũ có thể được giải phóng nếu không cần truy vết.

Nếu mỗi lớp có tối đa \(R_{\max}\) trạng thái đạt tới, bộ nhớ frontier là \(O(R_{\max})\), thay vì lưu tổng \(O(\sum_i |R_i|)\) trạng thái của mọi lớp.

Tuy nhiên, frontier chỉ đủ nếu công thức chuyển của lớp tiếp theo cần lớp hiện tại. Nếu trạng thái cần tham chiếu đến nhiều lớp cũ, ta phải giữ thêm dữ liệu hoặc lưu lại thông tin truy vết.

## 18. Bitset: biểu diễn nhiều trạng thái bằng phép toán từ

Với bài toán tổng tập con, có thể dùng bitset để biểu diễn tập tổng đạt tới. Bit thứ \(s\) bằng 1 nếu tổng \(s\) đạt tới. Khi thêm phần tử có giá trị \(x\), phép dịch trái bitset \(x\) vị trí biểu diễn các tổng mới:

\[
B_{\mathrm{new}}=B\ \lor\ (B\ll x).
\]

Sau đó giới hạn các bit không vượt \(S\).

Mã giả:

~~~text
bits = 1        # chỉ tổng 0 đạt tới
for x in a:
    bits = bits OR (bits shifted left by x)
    bits = bits AND mask_of_bits_0_through_S
~~~

Bitset vẫn biểu diễn miền tối đa \(S+1\) trạng thái, nhưng xử lý nhiều trạng thái trong một phép toán trên từ máy. Nếu từ máy có \(w\) bit, một phép dịch và OR trên bitset dài \(S+1\) bit thường cần \(O((S+1)/w)\) thao tác từ máy.

Bitset không làm số trạng thái đạt tới thay đổi; nó thay đổi cách biểu diễn và chi phí xử lý. Đây là ví dụ cho thấy số trạng thái, số phép toán trừu tượng và số thao tác máy có thể là các đại lượng khác nhau.

## 19. Tình huống không nên loại trạng thái chỉ vì chưa thấy đạt tới

Một trạng thái chưa được sinh ra trong một phần của quá trình chưa chắc không thể đạt tới ở phần sau. Muốn loại bỏ trạng thái, cần chứng minh nó không thuộc bao đóng chuyển tiếp từ trạng thái khởi đầu, hoặc không thuộc bao đóng phụ thuộc cần cho truy vấn.

Các lỗi thường gặp:

- Chỉ xét một nhánh chuyển tiếp và quên nhánh còn lại.
- Dùng điều kiện cần như điều kiện đủ.
- Cắt trạng thái vượt cận mà không chứng minh mọi chuyển tiếp đều giữ cận.
- Loại trạng thái vì giá trị DP hiện tại là 0, dù 0 có thể là một giá trị hợp lệ chứ không phải dấu “chưa đạt tới”.
- Dùng cùng một giá trị sentinel cho cả trạng thái không tồn tại và trạng thái có kết quả hợp lệ bằng sentinel đó.

Hãy tách rõ:

- Trạng thái chưa được tính.
- Trạng thái đã tính và có giá trị 0.
- Trạng thái không thể đạt tới.
- Trạng thái đạt tới nhưng không có nghiệm cho mục tiêu phụ.

Trong code, có thể dùng một mảng visited hoặc tập khóa riêng để phân biệt trạng thái đã được đánh giá với giá trị DP được lưu.

## 20. Quy trình phân tích số trạng thái

Khi thiết kế hoặc đọc một thuật toán DP, hãy làm theo các bước:

1. **Định nghĩa trạng thái.** Nêu ý nghĩa từng thành phần và thông tin nó lưu.
2. **Đếm miền ứng viên.** Nhân số giá trị của từng thành phần chỉ số để có cận \(N\).
3. **Nêu trạng thái khởi đầu.** Xác định tập \(S_0\).
4. **Viết chuyển trạng thái.** Ghi điều kiện và hướng chuyển cho mọi lựa chọn.
5. **Tìm bất biến.** Suy ra những tổ hợp không thể hợp lệ hoặc không thể đạt tới.
6. **Ước lượng tập đạt tới.** Dùng công thức, quy nạp, cận hoặc duyệt đồ thị.
7. **Xác định cách cài đặt.** Bảng dày, bảng cuộn, tập thưa, memoization hay bitset.
8. **Đếm trạng thái thực sự xử lý.** Không đồng nhất \(N\), \(R\) và số trạng thái được đánh giá \(Q\).
9. **Đếm chuyển tiếp.** Tính chi phí sinh và xử lý các cạnh từ mỗi trạng thái.
10. **Đếm bộ nhớ và truy vết.** Xác định cần giữ toàn bộ bảng, frontier hay quyết định.
11. **Chứng minh tính đúng.** Bảo đảm không bỏ sót trạng thái có thể ảnh hưởng đáp án.
12. **Nêu cận xấu nhất.** Nếu dùng DP thưa, vẫn phải xét trường hợp mọi trạng thái đều đạt tới.

## 21. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Đồng nhất miền chỉ số với tập đạt tới | Có thể có nhiều tổ hợp không thể sinh ra | Định nghĩa riêng \(D,V,R\) |
| Thấy bảng có \(N\) ô rồi kết luận có \(N\) trạng thái đạt tới | Bảng dày có thể chứa nhiều ô không thể đạt tới | Phân tích chuyển tiếp từ trạng thái đầu |
| Thấy ít trạng thái đạt tới rồi kết luận code \(O(|R|)\) | Vòng lặp có thể vẫn quét toàn bộ miền | Đếm các vòng lặp và cấu trúc dữ liệu thực tế |
| Cho rằng memoization chỉ thăm trạng thái đạt tới từ base | Top-down đi theo quan hệ phụ thuộc từ truy vấn | Xác định đúng hướng đồ thị đang dùng |
| Dùng điều kiện cần như điều kiện đủ | Có thể giữ lại trạng thái không đạt tới hoặc loại nhầm trạng thái | Chứng minh đặc trưng chính xác hoặc gọi đó là cận |
| Loại trạng thái có giá trị DP bằng 0 | 0 có thể là giá trị hợp lệ | Dùng cờ visited riêng |
| Chỉ tính thời gian, bỏ qua bộ nhớ | Bảng dày, tập thưa và memoization có cách lưu khác nhau | Phân tích số mục được lưu và vòng đời |
| Nghĩ DP thưa luôn tốt hơn | Overhead của hash và cấp phát có thể lớn khi trạng thái dày | So sánh mật độ và đo thực nghiệm |
| Bỏ qua số chuyển tiếp | Một trạng thái có thể sinh nhiều lựa chọn | Đếm \(R\) và \(E_R\) |

## 22. Bài tập tự kiểm tra

### Bài 1

Một DP có trạng thái \((i,w)\), với \(0\le i\le n\) và \(0\le w\le W\). Có bao nhiêu trạng thái ứng viên?

**Đáp án:** \((n+1)(W+1)\).

### Bài 2

Với tập số \([4,6]\), liệt kê các tổng đạt tới sau khi xét 0, 1 và 2 phần tử.

**Đáp án:** Lần lượt là \(\{0\}\), \(\{0,4\}\), và \(\{0,4,6,10\}\).

### Bài 3

Với ví dụ trên và \(S=10\), số trạng thái ứng viên của \(dp[i][s]\) là bao nhiêu? Số trạng thái đạt tới là bao nhiêu?

**Đáp án:** Có \(3\cdot11=33\) trạng thái ứng viên và \(1+2+4=7\) trạng thái đạt tới.

### Bài 4

Một bảng DP dày duyệt mọi \(i=0,\ldots,n\) và \(s=0,\ldots,S\), nhưng chỉ chuyển tiếp khi ô hiện tại là true. Cận thời gian vẫn là gì nếu mỗi ô kiểm tra trong \(O(1)\)?

**Đáp án:** \(O(nS)\), vì vòng lặp vẫn quét mọi ô, kể cả ô false.

### Bài 5

Vì sao điều kiện “mọi tổng đạt tới đều chẵn” không đủ để kết luận mọi tổng chẵn trong đoạn đều đạt tới?

**Đáp án:** Đây chỉ là điều kiện cần. Với \([4,6]\), tổng 2 và 8 là chẵn nhưng không thể tạo thành từ các phần tử đã cho.

### Bài 6

Nếu một DP thưa xử lý mỗi trạng thái đạt tới một lần và mỗi trạng thái sinh tối đa 4 trạng thái con, cận thời gian theo \(|R|\) là bao nhiêu khi thao tác đánh dấu có chi phí kỳ vọng \(O(1)\)?

**Đáp án:** \(O(|R|)\), vì tổng số chuyển tiếp được xét không vượt \(4|R|\).

### Bài 7

Top-down memoization bắt đầu từ trạng thái đích. Tập trạng thái được tính có nhất thiết bằng tập trạng thái đạt tới xuôi từ trạng thái khởi đầu không?

**Đáp án:** Không. Top-down tính bao đóng các trạng thái phụ thuộc của truy vấn; tập này đi theo chiều phụ thuộc của công thức truy hồi và có thể khác tập đạt tới xuôi.

## 23. Kết luận

Miền trạng thái ứng viên cho biết có bao nhiêu tổ hợp tham số mà một cách định nghĩa DP có thể biểu diễn. Tập trạng thái hợp lệ loại các tổ hợp vi phạm ràng buộc của bài toán; tập trạng thái đạt tới tiếp tục loại những trạng thái không thể sinh ra từ trạng thái khởi đầu bằng các chuyển tiếp hợp lệ. Vì vậy, số trạng thái đạt tới không vượt số trạng thái ứng viên và có thể nhỏ hơn rất nhiều.

Chi phí thực tế phụ thuộc cách cài đặt. Bảng dày thường duyệt gần toàn bộ miền \(N\); DP thưa có thể chỉ xử lý \(|R|\) trạng thái và các chuyển tiếp liên quan; top-down memoization tính bao đóng phụ thuộc của truy vấn, vốn cần được phân biệt với reachability xuôi. Muốn tối ưu đúng, hãy xác định trạng thái, bất biến, trạng thái khởi đầu và chuyển tiếp trước khi chọn cấu trúc lưu trữ. Mọi phép loại bỏ trạng thái cần có chứng minh để bảo đảm không làm mất lời giải.
