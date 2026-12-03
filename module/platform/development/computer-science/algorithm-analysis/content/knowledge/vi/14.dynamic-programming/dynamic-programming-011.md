# Đếm trạng thái theo tập con, đoạn và nhiều tham số

Độ phức tạp của quy hoạch động (dynamic programming, DP) phụ thuộc vào hai yếu tố: có bao nhiêu trạng thái cần giải và mỗi trạng thái phải xét bao nhiêu chuyển tiếp. Khi trạng thái được biểu diễn bằng một tập con, một đoạn liên tiếp hoặc một bộ gồm nhiều tham số, cách đếm thường khác nhau.

Đếm trạng thái chính xác giúp dự đoán thời gian và bộ nhớ trước khi cài đặt. Ví dụ, một DP trên mọi tập con của \(n\) phần tử có thể có \(2^n\) trạng thái; một DP trên mọi đoạn của dãy dài \(n\) có \(n(n+1)/2\) trạng thái; một DP có ba chỉ số với miền lần lượt là \(n\), \(W\) và \(K\) có thể có đến \((n+1)(W+1)(K+1)\) trạng thái.

Bài học trình bày cách đếm ba dạng không gian trạng thái này, cách tính số chuyển tiếp và bộ nhớ, đồng thời phân biệt số trạng thái về mặt toán học với số trạng thái thực sự được duyệt hoặc cấp phát.

## 1. Trạng thái DP là gì?

Một trạng thái DP đại diện cho một bài toán con có thể được xác định bằng một bộ thông tin. Giá trị lưu tại trạng thái là lời giải tốt nhất, số cách, khả năng đạt được hoặc một đại lượng khác của bài toán con đó.

Ví dụ:

- \(dp[i]\): lời giải khi chỉ xét \(i\) phần tử đầu.
- \(dp[S]\): lời giải khi đã chọn hoặc đã xử lý tập con \(S\).
- \(dp[l][r]\): lời giải cho đoạn liên tiếp từ vị trí \(l\) đến \(r\).
- \(dp[i][w]\): lời giải khi xét \(i\) vật và giới hạn tài nguyên là \(w\).
- \(dp[S][v][b]\): lời giải khi tập đã chọn là \(S\), kết thúc tại \(v\), và còn ngân sách \(b\).

Mỗi chỉ số hoặc thành phần trạng thái cần có ý nghĩa rõ ràng. Khi đếm số trạng thái, ta đếm số tổ hợp giá trị chỉ số hợp lệ theo định nghĩa đó.

### 1.1. Ba số lượng cần phân biệt

Trong phân tích DP, ba đại lượng có thể khác nhau:

1. **Số trạng thái lý thuyết:** số bộ chỉ số thỏa miền và ràng buộc của định nghĩa trạng thái.
2. **Số trạng thái được tính hoặc thăm:** số trạng thái thuật toán thực sự xử lý trong một lần chạy.
3. **Số ô bộ nhớ được cấp phát:** số vị trí trong mảng, bảng băm hoặc cấu trúc lưu trữ được dành chỗ.

Một bảng DP đặc có thể cấp phát mọi ô trong miền chỉ số, kể cả ô không bao giờ được dùng. Một cách cài đặt top-down có nhớ kết quả chỉ tạo những trạng thái được gọi đến. Hai cách có thể giải cùng bài toán nhưng có bộ nhớ thực tế khác nhau.

### 1.2. Từ số trạng thái đến thời gian

Nếu có \(N\) trạng thái và mỗi trạng thái xử lý tối đa \(R\) chuyển tiếp, một cận đơn giản là:

\[
T=O(NR).
\]

Nếu số chuyển tiếp thay đổi theo trạng thái \(s\), công thức chính xác hơn là:

\[
T=O\left(\sum_{s\in\mathcal S}R(s)\right),
\]

trong đó \(\mathcal S\) là tập trạng thái được xử lý và \(R(s)\) là số lựa chọn được xét tại trạng thái \(s\).

Không nên chỉ đếm số trạng thái rồi kết luận độ phức tạp thời gian. Một DP có \(O(n^2)\) trạng thái, mỗi trạng thái xét \(O(n)\) điểm chia, sẽ có thời gian \(O(n^3)\).

## 2. Đếm trạng thái theo tập con

Với tập gồm \(n\) phần tử phân biệt, mỗi phần tử có hai lựa chọn độc lập: thuộc tập con hoặc không thuộc tập con. Vì vậy số tập con là:

\[
\boxed{2^n}.
\]

Nếu chỉ tính tập con không rỗng, số lượng là \(2^n-1\). Nếu chỉ tính tập con có đúng \(k\) phần tử, số lượng là:

\[
\boxed{\binom nk}.
\]

Đây là nền tảng để đếm các DP dùng bitmask.

### 2.1. Một trạng thái cho mỗi tập con

Giả sử:

\[
dp[S]
\]

lưu lời giải ứng với tập con \(S\subseteq\{1,\ldots,n\}\).

Có đúng một trạng thái cho mỗi tập con, nên:

\[
|\mathcal S|=2^n.
\]

Nếu bỏ trạng thái rỗng thì có \(2^n-1\) trạng thái. Hai cách đếm có cùng bậc \(O(2^n)\), nhưng khi cần công thức chính xác phải nêu rõ có tính tập rỗng hay không.

Ví dụ, một DP đếm số cách chia tập thành các nhóm có thể cần xét mọi tập con làm nhóm đầu tiên. Khi đó, mỗi mask đại diện cho một tập con và có thể dùng một mảng độ dài \(2^n\).

### 2.2. Trạng thái có thêm một phần tử thuộc tập

Một dạng thường gặp là:

\[
dp[S][v],\qquad v\in S.
\]

Trạng thái mô tả lời giải trên tập \(S\), với phần tử cuối hoặc điểm hiện tại là \(v\), và \(v\) phải thuộc \(S\).

Không phải mọi cặp \((S,v)\) đều hợp lệ. Với mỗi tập \(S\), chỉ có \(|S|\) lựa chọn cho \(v\). Tổng số trạng thái là:

\[
\begin{aligned}
N
&=\sum_{S\subseteq\{1,\ldots,n\}}|S|\\
&=n2^{n-1}.
\end{aligned}
\]

Có thể chứng minh bằng cách đếm theo từng phần tử: cố định một phần tử \(v\), có \(2^{n-1}\) tập con chứa \(v\), vì \(n-1\) phần tử còn lại được chọn tùy ý. Có \(n\) lựa chọn cho \(v\), nên tổng là \(n2^{n-1}\).

Do đó:

\[
\boxed{N=\Theta(n2^n)}.
\]

Nếu cài đặt một mảng chữ nhật kích thước \(2^n\times n\), ta cấp phát \(n2^n\) ô, bao gồm cả các cặp không hợp lệ \(v\notin S\). Số ô cấp phát và số trạng thái hợp lệ khi đó khác nhau một hệ số tiệm cận không đổi, nhưng số lượng chính xác khác nhau.

### 2.3. Ví dụ: DP đường đi qua các đỉnh

Một bài toán đường đi có thể dùng trạng thái:

\[
dp[S][v]
\]

để biểu diễn chi phí nhỏ nhất của một đường đi bắt đầu tại một đỉnh cố định nằm ngoài tập \(S\), thăm đúng các đỉnh trong \(S\), và kết thúc ở \(v\in S\).

Một chuyển tiếp điển hình là:

\[
dp[S][v]
=
\min_{u\in S\setminus\{v\}}
\left(dp[S\setminus\{v\}][u]+w(u,v)\right).
\]

Với mỗi trạng thái \((S,v)\), ta xét tối đa \(|S|-1\leq n-1\) lựa chọn trước đó.

Số trạng thái hợp lệ có bậc \(n2^n\). Nếu mỗi trạng thái xét tối đa \(O(n)\) phần tử trước đó, thời gian có cận:

\[
\boxed{O(n^2 2^n)}.
\]

Bộ nhớ để lưu toàn bộ bảng trạng thái có bậc:

\[
\boxed{O(n2^n)}.
\]

Đây là ví dụ điển hình cho việc phải tách số trạng thái khỏi số chuyển tiếp trên mỗi trạng thái.

### 2.4. Đếm theo kích thước tập con

Nếu trạng thái chỉ xét các tập có đúng \(k\) phần tử, số trạng thái là:

\[
\binom nk.
\]

Nếu xét mọi kích thước từ 0 đến \(n\), dùng đẳng thức nhị thức:

\[
\sum_{k=0}^{n}\binom nk=2^n.
\]

Nếu chỉ xét kích thước không vượt quá \(K\), số trạng thái là:

\[
\sum_{k=0}^{K}\binom nk.
\]

Không phải lúc nào tổng này cũng có thể thay bằng \(2^n\) nếu cần một cận chặt theo \(K\). Khi \(K\) nhỏ so với \(n\), miền trạng thái có thể nhỏ hơn đáng kể so với toàn bộ tập con.

### 2.5. Đếm các cặp tập con lồng nhau

Một số chuyển tiếp xét mọi tập con \(T\) của tập \(S\), tức \(T\subseteq S\). Tổng số cặp có thứ tự \((S,T)\) thỏa điều kiện này là:

\[
\boxed{3^n}.
\]

Với mỗi phần tử, có đúng ba khả năng:

1. Không thuộc \(S\).
2. Thuộc \(S\) nhưng không thuộc \(T\).
3. Thuộc cả \(T\) và \(S\).

Ba lựa chọn độc lập cho \(n\) phần tử tạo ra \(3^n\) cặp.

Vì vậy, nếu thuật toán duyệt mọi tập \(S\) và mọi tập con \(T\subseteq S\), tổng số cặp được xét là \(O(3^n)\), ngay cả khi số trạng thái chính chỉ là \(2^n\).

Nếu chỉ xét tập con thực sự hoặc loại bỏ tập rỗng, số lượng chính xác thay đổi nhưng bậc vẫn là \(O(3^n)\).

## 3. Biểu diễn tập con bằng bitmask

Với \(n\) phần tử, ta có thể dùng một số nguyên \(n\) bit để biểu diễn tập con:

- Bit thứ \(i\) bằng 1 nếu phần tử \(i\) thuộc tập.
- Bit thứ \(i\) bằng 0 nếu phần tử \(i\) không thuộc tập.

Khi đó mỗi mask nằm trong miền:

\[
0\leq mask<2^n.
\]

Các phép toán bit cho phép kiểm tra, thêm hoặc xóa một phần tử trong thời gian hằng số theo mô hình word-RAM khi mask vừa một từ máy.

Ví dụ:

~~~text
for mask = 0 to (1 << n) - 1:
    process(mask)
~~~

Vòng lặp duyệt mọi tập con đúng một lần, nên có \(2^n\) lượt.

### 3.1. Duyệt mọi tập con của một mask

Một cách duyệt phổ biến:

~~~text
sub = mask
while true:
    process(sub)
    if sub == 0:
        break
    sub = (sub - 1) & mask
~~~

Nếu mask có \(k\) bit bật, vòng lặp duyệt \(2^k\) tập con, gồm cả tập rỗng. Nếu thực hiện cho mọi mask, tổng số lượt là:

\[
\sum_{S\subseteq[n]}2^{|S|}=3^n.
\]

Đây là lý do các thuật toán dùng vòng lặp lồng nhau trên mask và submask thường có độ phức tạp \(O(3^n)\), không phải \(O(4^n)\) hay \(O(2^n)\).

### 3.2. Chi phí của phép toán bit

Khi \(n\) không vượt số bit của một từ máy, các phép AND, OR, XOR, shift hoặc kiểm tra bit thường được xem là \(O(1)\).

Nếu \(n\) lớn hơn kích thước từ máy và mask được biểu diễn bằng mảng nhiều từ, một phép toán bit có thể cần thời gian tỷ lệ với số từ:

\[
O\left(\left\lceil\frac nw\right\rceil\right),
\]

với \(w\) là số bit trong một từ máy.

Vì vậy, cận \(O(2^n)\) cho việc duyệt mask thường dùng mô hình mà mỗi mask và phép toán trên nó có chi phí hằng số. Khi phân tích bitset lớn hoặc số nguyên độ dài tùy ý, cần tính thêm chi phí biểu diễn.

## 4. Đếm trạng thái theo đoạn liên tiếp

Một trạng thái đoạn thường có dạng:

\[
dp[l][r],
\]

trong đó \(l\) là đầu trái, \(r\) là đầu phải và \(1\leq l\leq r\leq n\).

Ta không có \(n^2\) cặp hợp lệ vì những cặp \(l>r\) không đại diện cho đoạn không rỗng. Số đoạn không rỗng là:

\[
\begin{aligned}
N
&=\sum_{l=1}^{n}(n-l+1)\\
&=n+(n-1)+\cdots+1\\
&=\boxed{\frac{n(n+1)}2}.
\end{aligned}
\]

Do đó:

\[
\boxed{N=\Theta(n^2)}.
\]

Nếu quy ước cho phép đoạn rỗng, số trạng thái có thể tăng thêm \(O(n)\) hoặc được biểu diễn riêng; bậc tiệm cận vẫn là \(\Theta(n^2)\).

### 4.1. Đếm theo độ dài đoạn

Gọi \(len=r-l+1\). Với độ dài \(len\), đầu trái có thể nhận các giá trị:

\[
1,2,\ldots,n-len+1.
\]

Vì vậy có:

\[
n-len+1
\]

đoạn có độ dài đúng \(len\).

Cộng cho mọi độ dài:

\[
N=\sum_{len=1}^{n}(n-len+1)
=\frac{n(n+1)}2.
\]

Cách đếm này phù hợp với thứ tự tính DP theo độ dài đoạn tăng dần.

### 4.2. Ví dụ: DP trên mọi đoạn

Một truy hồi phân hoạch đoạn có thể có dạng:

\[
dp[l][r]
=
\min_{l\leq k<r}
\left(dp[l][k]+dp[k+1][r]+cost(l,k,r)\right).
\]

Với đoạn \([l,r]\), điểm chia \(k\) có tối đa \(r-l\) lựa chọn. Do đó:

- Số trạng thái: \(\Theta(n^2)\).
- Số chuyển tiếp trên một trạng thái: \(O(n)\).
- Tổng thời gian: \(O(n^3)\).
- Bộ nhớ lưu bảng DP: \(O(n^2)\).

Đây là mô hình cơ bản của nhiều bài toán quy hoạch động trên đoạn, chẳng hạn nhân chuỗi ma trận, ghép đoạn hoặc một số bài toán phân hoạch.

### 4.3. Tổng số điểm chia trên mọi đoạn

Có thể tính trực tiếp tổng số lựa chọn điểm chia:

\[
\sum_{1\leq l<r\leq n}(r-l).
\]

Với đoạn có độ dài \(len\), số đoạn là \(n-len+1\) và số điểm chia là \(len-1\). Tổng là:

\[
\begin{aligned}
R
&=\sum_{len=2}^{n}(n-len+1)(len-1)\\
&=\frac{n(n-1)(n+1)}6\\
&=\Theta(n^3).
\end{aligned}
\]

Cách đếm này cho thấy cận \(O(n^3)\) đến từ tổng chuyển tiếp thực tế, không chỉ từ phép nhân cận trên \(O(n^2)\cdot O(n)\).

### 4.4. Đoạn có thêm tham số

Nếu trạng thái có dạng:

\[
dp[l][r][k],
\]

trong đó \(k\) có \(K\) giá trị, thì một cận trên cho số trạng thái là:

\[
\frac{n(n+1)}2\cdot K
=\Theta(n^2K).
\]

Nếu \(k\) bị ràng buộc bởi độ dài đoạn, chẳng hạn \(1\leq k\leq r-l+1\), không phải mọi tổ hợp đều hợp lệ. Khi đó phải cộng theo từng độ dài:

\[
N=\sum_{len=1}^{n}(n-len+1)\cdot len.
\]

Tổng này có bậc \(\Theta(n^3)\). Đếm theo miền hợp lệ giúp tránh đánh giá thiếu hoặc thừa trạng thái.

## 5. Đếm trạng thái có nhiều tham số

Một trạng thái nhiều chiều thường được biểu diễn bằng bộ chỉ số:

\[
dp[i_1][i_2]\cdots[i_d].
\]

Nếu mỗi chỉ số \(i_j\) có \(m_j\) giá trị độc lập, số trạng thái của bảng chữ nhật là tích:

\[
\boxed{N=\prod_{j=1}^{d}m_j}.
\]

Đây là quy tắc tích Descartes: mỗi lựa chọn ở một chiều có thể kết hợp với mọi lựa chọn ở các chiều còn lại.

### 5.1. Ví dụ hai chiều: LCS

Bài toán dãy con chung dài nhất có hai chuỗi độ dài \(n\) và \(m\). Một trạng thái thường dùng là:

\[
dp[i][j]
\]

để biểu diễn độ dài LCS của hai tiền tố có độ dài \(i\) và \(j\).

Miền chỉ số:

\[
0\leq i\leq n,\qquad 0\leq j\leq m.
\]

Số trạng thái:

\[
\boxed{(n+1)(m+1)}.
\]

Mỗi trạng thái được tính từ một số hằng các trạng thái lân cận, nên:

\[
T(n,m)=O(nm),\qquad S(n,m)=O(nm)
\]

nếu lưu toàn bộ bảng.

Nếu chỉ cần giá trị cuối cùng, có thể dùng hai hàng liên tiếp để giảm bộ nhớ xuống \(O(\min(n,m))\), sau khi chọn chiều lưu phù hợp. Số trạng thái được tính vẫn là \(O(nm)\); tối ưu bộ nhớ không làm số phép tính giảm.

### 5.2. Ví dụ ba chiều: ba giới hạn độc lập

Giả sử:

\[
dp[i][w][k]
\]

mô tả kết quả khi:

- Đã xét \(i\) phần tử.
- Dùng không quá \(w\) đơn vị trọng lượng.
- Đã chọn hoặc sử dụng \(k\) đơn vị của một tài nguyên khác.

Nếu các miền là:

\[
0\leq i\leq n,\quad
0\leq w\leq W,\quad
0\leq k\leq K,
\]

số trạng thái tối đa:

\[
\boxed{(n+1)(W+1)(K+1)}.
\]

Nếu mỗi trạng thái có số chuyển tiếp hằng số, thời gian có cùng bậc với số trạng thái. Nếu mỗi trạng thái còn duyệt \(O(K)\) lựa chọn, thời gian tăng thêm một hệ số \(K\).

### 5.3. Ví dụ ba chiều: edit distance

Khoảng cách chỉnh sửa giữa hai chuỗi thường dùng DP hai chiều, vì trạng thái được xác định bởi hai vị trí tiền tố. Nếu mở rộng bài toán để xét thêm một trạng thái chế độ \(q\) có \(Q\) giá trị, ta có thể dùng:

\[
dp[i][j][q].
\]

Số trạng thái tối đa:

\[
(n+1)(m+1)Q.
\]

Việc thêm một tham số vào định nghĩa trạng thái thường nhân số trạng thái với kích thước miền của tham số đó. Đây là lý do cần cân nhắc kỹ một chiều trạng thái mới có thực sự cần thiết không.

## 6. Trạng thái kết hợp tập con, vị trí và ngân sách

Một số DP kết hợp nhiều dạng chỉ số. Ví dụ:

\[
dp[S][v][b],
\]

với:

- \(S\) là tập con của \(n\) phần tử.
- \(v\in S\) là vị trí cuối.
- \(b\) là ngân sách nguyên trong khoảng \(0\) đến \(B\).

Số trạng thái hợp lệ:

\[
\begin{aligned}
N
&=\sum_{S\subseteq[n]}|S|(B+1)\\
&=(B+1)n2^{n-1}.
\end{aligned}
\]

Do đó:

\[
\boxed{N=\Theta(Bn2^n)}.
\]

Nếu mỗi trạng thái xét tối đa \(O(n)\) phần tử trước đó, thời gian có thể là:

\[
O(Bn^2 2^n).
\]

Nếu còn duyệt mọi mức ngân sách hoặc mọi phân bổ ngân sách giữa các phần, số chuyển tiếp có thể cao hơn. Cần đếm chính xác vòng lặp bên trong thay vì chỉ nhân máy móc số chiều.

## 7. Ràng buộc giữa các chỉ số làm giảm số trạng thái

Tích số miền chỉ số là cận trên khi các chiều độc lập. Nhiều bài toán có ràng buộc khiến một số tổ hợp không hợp lệ.

Ví dụ:

\[
dp[i][j],\qquad 0\leq j\leq i\leq n.
\]

Nếu cấp phát bảng vuông, có \((n+1)^2\) ô. Nhưng số cặp hợp lệ là:

\[
\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}2
=\Theta(n^2).
\]

Bậc vẫn là \(\Theta(n^2)\), nhưng số ô hợp lệ chỉ xấp xỉ một nửa bảng vuông.

### 7.1. Đếm theo tổng thay vì tích

Xét các bộ không âm:

\[
(i,j,k),\qquad i+j+k\leq n.
\]

Số bộ này không phải \((n+1)^3\), vì các chỉ số bị ràng buộc bởi tổng. Thêm biến phụ \(z=n-i-j-k\), ta đếm số nghiệm không âm của:

\[
i+j+k+z=n.
\]

Theo phương pháp chia sao, số bộ là:

\[
\boxed{\binom{n+3}{3}=\Theta(n^3)}.
\]

Nếu ba chỉ số độc lập trong khoảng từ 0 đến \(n\), số bộ sẽ là \((n+1)^3\). Cả hai đều có bậc \(n^3\) trong ví dụ này, nhưng công thức chính xác khác nhau. Với các ràng buộc khác, cả bậc tiệm cận cũng có thể thay đổi.

### 7.2. Đếm theo kích thước tập con và ngân sách

Giả sử trạng thái là:

\[
dp[S][b],\qquad |S|\leq K,\quad 0\leq b\leq B.
\]

Số trạng thái tối đa:

\[
N=(B+1)\sum_{k=0}^{K}\binom nk.
\]

Nếu \(K=n\), tổng nhị thức bằng \(2^n\), nên \(N=(B+1)2^n\). Nếu \(K\) nhỏ, số trạng thái có thể nhỏ hơn nhiều.

Ràng buộc cardinality của tập con cần được đưa vào phép đếm thay vì luôn dùng \(2^n\).

## 8. Trạng thái khả thi, trạng thái đạt tới và trạng thái được lưu

Không phải mọi trạng thái trong miền chỉ số đều nhất thiết xuất hiện trong quá trình tính toán.

### 8.1. Trạng thái hợp lệ về mặt định nghĩa

Đây là các bộ chỉ số thỏa mọi ràng buộc của trạng thái. Ví dụ, với \(dp[S][v]\) và \(v\in S\), các cặp \(v\notin S\) không hợp lệ.

### 8.2. Trạng thái có thể đạt tới

Một trạng thái hợp lệ có thể vẫn không được sinh ra từ trạng thái khởi đầu thông qua các chuyển tiếp của bài toán.

Ví dụ, một bài toán đường đi có thể có nhiều tập con và đỉnh cuối hợp lệ theo cú pháp, nhưng nếu đồ thị không có cạnh phù hợp thì một số trạng thái không thể đạt tới.

### 8.3. Trạng thái thực sự được xử lý

Cách cài đặt top-down với memoization chỉ gọi các trạng thái cần thiết từ trạng thái gốc. Nếu chỉ một phần nhỏ không gian trạng thái có thể đạt tới, số trạng thái được tính có thể nhỏ hơn cận đầy đủ.

Cách cài đặt bottom-up thường duyệt một miền đã xác định theo thứ tự. Nếu không kiểm tra tính khả thi, nó có thể tính cả trạng thái không cần thiết.

### 8.4. Bảng so sánh

| Khái niệm | Cách xác định | Dùng để ước lượng |
|---|---|---|
| Trạng thái hợp lệ | Theo miền chỉ số và ràng buộc | Kích thước không gian trạng thái |
| Trạng thái đạt tới | Có đường chuyển tiếp từ trạng thái gốc | Công việc thực sự cần giải |
| Trạng thái được xử lý | Thuật toán đã tính hoặc duyệt | Thời gian chạy |
| Ô được cấp phát | Cấu trúc lưu trữ dành chỗ | Bộ nhớ cấp phát |

Khi dùng mảng đặc, bộ nhớ thường theo số ô được cấp phát. Khi dùng bảng băm hoặc từ điển, bộ nhớ thường theo số trạng thái được lưu, cộng overhead của cấu trúc dữ liệu.

## 9. Từ số trạng thái đến số chuyển tiếp

Một trạng thái có thể có ít hoặc nhiều lựa chọn tiếp theo. Vì vậy, sau khi đếm trạng thái, cần mô tả chuyển tiếp.

### 9.1. Chuyển tiếp hằng số

Nếu mỗi trạng thái chỉ xét một số hằng các trạng thái trước đó, tổng thời gian cùng bậc với số trạng thái:

\[
T=O(N).
\]

Ví dụ LCS hai chiều có một số hằng lựa chọn từ các ô bên trái, phía trên và chéo trên trái.

### 9.2. Chuyển tiếp tuyến tính

Nếu mỗi trạng thái xét tối đa \(n\) lựa chọn:

\[
T=O(Nn).
\]

Ví dụ DP trên tập con có thể chọn một phần tử trong tập để thêm hoặc bỏ. Với \(N=2^n\), thời gian có thể là \(O(n2^n)\).

### 9.3. Chuyển tiếp theo mọi điểm chia

Với DP đoạn, mỗi trạng thái \([l,r]\) có thể xét mọi điểm chia \(k\) nằm bên trong. Tổng số chuyển tiếp là \(\Theta(n^3)\), dù chỉ có \(\Theta(n^2)\) trạng thái.

### 9.4. Chuyển tiếp trên mọi submask

Nếu mỗi mask duyệt mọi submask, tổng số cặp mask/submask trên toàn bộ mask là \(3^n\). Khi đó thời gian có thể là \(O(3^n)\), ngay cả khi chỉ lưu \(O(2^n)\) giá trị DP.

### 9.5. Tính tổng theo trạng thái

Cách viết tổng quát nhất là:

\[
T=\Theta\left(
\sum_{s\in\mathcal S}
\bigl(cost(s)+R(s)\cdot c_{\text{transition}}\bigr)
\right),
\]

nếu mỗi lần xét chuyển tiếp có chi phí gần hằng số. Nếu một chuyển tiếp phải xử lý chuỗi, tập con hoặc số nguyên lớn, cần cộng chi phí đó riêng.

## 10. Bộ nhớ DP và cách giảm không gian lưu trữ

Nếu mỗi trạng thái lưu một giá trị có kích thước cố định, bộ nhớ bảng DP tỷ lệ với số trạng thái được lưu.

- DP tập con: \(O(2^n)\) hoặc \(O(n2^n)\).
- DP đoạn: \(O(n^2)\).
- DP hai chiều: \(O(nm)\).
- DP ba chiều: \(O(nmK)\).

Nhưng không phải lúc nào cũng cần giữ mọi lớp trạng thái.

### 10.1. Rolling array

Nếu hàng hiện tại chỉ phụ thuộc vào một số hàng trước đó, ta có thể tái sử dụng bộ nhớ.

Ví dụ LCS chỉ cần hàng trước và hàng hiện tại nếu chỉ lấy độ dài cuối cùng. Bộ nhớ giảm từ:

\[
O(nm)\quad\text{xuống}\quad O(\min(n,m)).
\]

Thời gian vẫn là \(O(nm)\).

### 10.2. Tính theo lớp cardinality

Một DP tập con đôi khi chỉ phụ thuộc vào các tập có ít hơn một phần tử. Có thể xử lý theo số phần tử trong tập và giải phóng các lớp cũ khi không còn cần.

Tuy nhiên, nếu trạng thái cần truy vết để dựng lại nghiệm, hoặc một chuyển tiếp tham chiếu đến nhiều lớp trước đó, phải giữ đủ thông tin cần thiết.

### 10.3. Lưu trạng thái thưa

Nếu chỉ một phần nhỏ trạng thái hợp lệ được đạt tới, bảng băm có thể tiết kiệm bộ nhớ so với mảng đặc. Nhưng cần tính overhead của khóa, con trỏ, bucket và chi phí tra cứu.

Mảng đặc có thể nhanh hơn nhờ truy cập trực tiếp và tính cục bộ bộ nhớ. Chọn cách lưu phụ thuộc vào tỷ lệ trạng thái thực sự được sử dụng.

### 10.4. Lưu thêm thông tin truy vết

Nếu cần dựng lại lời giải, có thể lưu lựa chọn trước đó cho mỗi trạng thái. Khi đó bộ nhớ có thể tăng thêm một lượng tỷ lệ với số trạng thái.

Một số bài toán chỉ lưu giá trị tối ưu rồi truy vết bằng cách tính lại; cách này tiết kiệm bộ nhớ nhưng có thể tăng thời gian.

## 11. Ví dụ tổng hợp: ba kiểu đếm trong một bài toán

Giả sử có \(n\) nhiệm vụ. Ta cần chọn một tập nhiệm vụ, xác định nhiệm vụ cuối cùng và theo dõi tổng chi phí không vượt ngân sách \(B\).

Đặt trạng thái:

\[
dp[S][v][b],
\]

trong đó \(v\in S\), còn \(b\) là mức ngân sách từ 0 đến \(B\).

### 11.1. Đếm trạng thái

Với mỗi tập \(S\), có \(|S|\) lựa chọn cho \(v\) và \(B+1\) lựa chọn cho \(b\):

\[
\begin{aligned}
N
&=(B+1)\sum_{S\subseteq[n]}|S|\\
&=(B+1)n2^{n-1}.
\end{aligned}
\]

Do đó:

\[
N=\Theta(Bn2^n).
\]

### 11.2. Đếm chuyển tiếp

Giả sử để tính trạng thái \((S,v,b)\), ta xét mọi \(u\in S\setminus\{v\}\). Có tối đa \(n-1\) lựa chọn. Nếu mỗi lựa chọn kiểm tra một điều kiện chi phí trong \(O(1)\), tổng thời gian có cận:

\[
O(Bn^2 2^n).
\]

Nếu còn phải thử mọi mức phân bổ ngân sách trước đó, số lựa chọn có thể là \(O(B)\) cho mỗi cặp \((S,v,u)\), dẫn đến một hệ số \(B\) khác. Cần viết đúng vòng lặp để không bỏ sót chiều chi phí.

### 11.3. Bộ nhớ

Nếu lưu toàn bộ trạng thái với giá trị có kích thước cố định:

\[
M=O(Bn2^n).
\]

Nếu mỗi giá trị hoặc chi phí là số nguyên lớn, cần nhân thêm chi phí lưu trữ theo số bit. Nếu chỉ lưu các lớp tập con liền kề, có thể giảm bộ nhớ trong trường hợp truy hồi không cần các lớp cũ hơn.

Ví dụ này kết hợp đếm theo tập con, vị trí trong tập và tham số ngân sách. Nó cũng cho thấy một tham số số nguyên có thể nhân không gian trạng thái theo hệ số \(B+1\).

## 12. Quy trình đếm không gian trạng thái

Khi gặp một bài toán quy hoạch động, hãy làm theo các bước:

1. Viết rõ ý nghĩa của từng trạng thái bằng lời.
2. Liệt kê từng chỉ số và miền giá trị của nó.
3. Xác định các ràng buộc giữa chỉ số, chẳng hạn \(v\in S\), \(l\leq r\), hoặc tổng các chỉ số không vượt \(n\).
4. Đếm số tổ hợp hợp lệ bằng quy tắc nhân, tổ hợp hoặc tổng theo lớp.
5. Phân biệt trạng thái hợp lệ với trạng thái có thể đạt tới.
6. Xác định cách cài đặt sẽ duyệt toàn bộ bảng hay chỉ các trạng thái được gọi đến.
7. Đếm số chuyển tiếp ở mỗi trạng thái hoặc tính trực tiếp tổng số chuyển tiếp.
8. Cộng chi phí của thao tác bên trong mỗi chuyển tiếp.
9. Tính bộ nhớ theo số trạng thái được lưu và kích thước mỗi giá trị.
10. Kiểm tra có thể dùng rolling array, lưu thưa hoặc truy vết lại để giảm bộ nhớ hay không.

## 13. Những lỗi thường gặp

- **Đếm mọi cặp chỉ số dù có ràng buộc.** Với đoạn \(l\leq r\), chỉ có \(n(n+1)/2\) cặp hợp lệ, không phải \((n+1)^2\).
- **Quên trạng thái rỗng hoặc trạng thái biên.** Khi cần công thức chính xác, phải nêu miền có tính các trường hợp đó hay không.
- **Đếm \(2^n\) trạng thái rồi kết luận thời gian \(O(2^n)\).** Mỗi trạng thái có thể có thêm \(O(n)\) hoặc nhiều chuyển tiếp.
- **Nhầm số trạng thái với số chuyển tiếp.** DP đoạn có \(O(n^2)\) trạng thái nhưng có thể cần \(O(n^3)\) thời gian.
- **Coi mọi cặp \((S,v)\) đều hợp lệ.** Nếu \(v\in S\), số trạng thái là \(n2^{n-1}\), không phải \(n2^n\).
- **Đếm mọi tổ hợp nhiều chiều bằng tích mà bỏ qua ràng buộc.** Nếu các chỉ số phụ thuộc nhau, phải đếm miền hợp lệ.
- **Bỏ qua số lần duyệt submask.** Tổng số cặp mask/submask có thể là \(3^n\).
- **Đồng nhất trạng thái hợp lệ với trạng thái đạt tới.** Top-down có nhớ kết quả có thể chỉ xử lý một phần không gian.
- **Đồng nhất bộ nhớ bảng với bộ nhớ đỉnh.** Mảng đặc, bảng băm và rolling array có lượng cấp phát khác nhau.
- **Không nêu đơn vị của tham số.** Với ngân sách \(B\), độ phức tạp \(O(nB)\) là giả đa thức theo \(B\) nếu \(B\) được mã hóa bằng số bit.

## 14. Câu hỏi tự kiểm tra

1. Vì sao tập gồm \(n\) phần tử có \(2^n\) tập con?
2. Có bao nhiêu trạng thái \((S,v)\) nếu \(S\subseteq[n]\) và \(v\in S\)?
3. Vì sao tổng số cặp \((S,T)\) thỏa \(T\subseteq S\) là \(3^n\)?
4. Có bao nhiêu đoạn không rỗng trong dãy dài \(n\)?
5. Vì sao DP đoạn có thể có \(O(n^2)\) trạng thái nhưng \(O(n^3)\) thời gian?
6. Nếu trạng thái DP có hai chỉ số với miền lần lượt là \(n+1\) và \(m+1\), số trạng thái tối đa là bao nhiêu?
7. Khi một trạng thái có thêm tham số ngân sách từ 0 đến \(B\), số trạng thái thay đổi thế nào?
8. Vì sao tích các kích thước miền chỉ là cận trên khi các chỉ số có ràng buộc?
9. Trạng thái hợp lệ, đạt tới và được cấp phát khác nhau ra sao?
10. Khi nào top-down với memoization có thể tiết kiệm bộ nhớ hơn bảng DP đặc?
11. Rolling array giảm bộ nhớ trong điều kiện nào?
12. Vì sao cần đếm số chuyển tiếp riêng sau khi đã đếm số trạng thái?

Đếm trạng thái là bước đầu để đánh giá một lời giải quy hoạch động. Khi xác định đúng miền chỉ số, tính các ràng buộc, đếm riêng chuyển tiếp và bộ nhớ, ta có thể dự đoán liệu một DP theo tập con, đoạn hoặc nhiều tham số có khả thi với quy mô đầu vào hay không.

