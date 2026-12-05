# Đếm trạng thái theo tập con, đoạn và nhiều tham số

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Xác định một trạng thái quy hoạch động (DP) cần lưu những thông tin nào để mô tả đầy đủ phần bài toán còn lại.
- Đếm số trạng thái khi chỉ số trạng thái là một tập con, một đoạn liên tiếp hoặc nhiều tham số.
- Phân biệt số trạng thái với số chuyển tiếp được xét từ mỗi trạng thái.
- Ước lượng thời gian bằng tổng số công việc trên các chuyển tiếp và ước lượng bộ nhớ theo số trạng thái được lưu.
- Phân tích các ví dụ subset DP, bài toán người bán hàng (TSP), DP trên đoạn và DP nhiều chiều.
- Phân biệt không gian trạng thái lý thuyết với số trạng thái thực sự đạt tới.
- Nhận biết khi nào có thể dùng bảng thưa, memoization hoặc cuộn chiều để giảm bộ nhớ.
- Đánh giá ảnh hưởng của giới hạn tham số và kích thước số học đến độ phức tạp thực tế.

## 1. Trạng thái DP là gì và vì sao phải đếm?

Quy hoạch động chia bài toán thành các bài toán con có trạng thái. Một trạng thái phải giữ đủ thông tin để xác định kết quả tối ưu, số cách hoặc giá trị cần tính cho phần bài toán tương ứng. Khi đã xác định được trạng thái và quan hệ chuyển, ta có thể ước lượng độ phức tạp bằng cách đếm số trạng thái cần tính và lượng công việc để tính mỗi trạng thái.

Một cách phân tích cơ bản là:

\[
\text{Thời gian}
\approx
\text{số trạng thái được tính}
\times
\text{chi phí trung bình để tính một trạng thái}.
\]

Đây là cận trên hữu ích khi chi phí mỗi trạng thái được chặn đồng đều. Nếu số chuyển tiếp thay đổi đáng kể giữa các trạng thái, nên cộng trực tiếp:

\[
T=\sum_{s\in\mathcal S_{\mathrm{computed}}}
\left(
C_{\mathrm{local}}(s)+
\sum_{t\in Next(s)}C_{\mathrm{transition}}(s,t)
\right),
\]

trong đó \(\mathcal S_{\mathrm{computed}}\) là tập trạng thái thực sự được tính và \(Next(s)\) là các trạng thái hoặc lựa chọn được xét khi xử lý \(s\).

Bộ nhớ thường phụ thuộc vào số trạng thái được giữ đồng thời:

\[
S=O\bigl(|\mathcal S_{\mathrm{stored}}|\cdot B_{\mathrm{state}}\bigr),
\]

với \(B_{\mathrm{state}}\) là dung lượng lưu một giá trị trạng thái, khóa và metadata. Trong mô hình mỗi giá trị chiếm một số từ nhớ cố định, ta thường viết gọn \(O(|\mathcal S_{\mathrm{stored}}|)\).

Ba dạng chỉ số thường làm số trạng thái tăng theo những cách khác nhau:

1. **Tập con:** một trạng thái biểu diễn một tập con của \(n\) phần tử, thường mã hóa bằng bitmask.
2. **Đoạn:** một trạng thái biểu diễn đoạn liên tiếp \([l,r]\) trong dãy.
3. **Nhiều tham số:** một trạng thái được xác định bởi tích của hai hay nhiều chỉ số, chẳng hạn \((i,j,k)\).

Đếm đúng miền giá trị của từng chỉ số là bước đầu tiên để đánh giá thời gian và bộ nhớ.

## 2. Quy trình đếm trạng thái

Trước khi viết công thức, hãy trả lời bốn câu hỏi:

- Một trạng thái được nhận diện bởi những biến nào?
- Mỗi biến có thể nhận những giá trị nào?
- Có tổ hợp chỉ số nào không hợp lệ hoặc không cần tính không?
- Thuật toán có tính toàn bộ không gian trạng thái hay chỉ các trạng thái đạt tới?

Nếu trạng thái là \(s=(x_1,\ldots,x_m)\), với \(x_i\) có \(N_i\) giá trị, số tổ hợp tối đa là:

\[
|\mathcal S|\leq\prod_{i=1}^{m}N_i.
\]

Dấu bằng xảy ra khi mọi tổ hợp đều hợp lệ. Nếu có ràng buộc giữa các chỉ số, số trạng thái có thể nhỏ hơn tích này.

Ví dụ, nếu hai chỉ số thỏa \(0\leq j\leq i\leq n\), số cặp không phải \((n+1)^2\), mà là:

\[
\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}{2}
=\Theta(n^2).
\]

Cùng bậc tiệm cận nhưng khác hệ số gần hai lần. Với nhiều ràng buộc hơn, việc đếm chính xác có thể làm thay đổi cả bậc tăng trưởng.

## 3. DP theo tập con: không gian có \(2^n\) tập

Cho tập gồm \(n\) phần tử phân biệt. Mỗi phần tử có hai lựa chọn: thuộc hoặc không thuộc tập con. Vì vậy, số tập con là:

\[
2^n.
\]

Nếu mỗi trạng thái DP tương ứng với một tập con \(S\), không gian trạng thái có tối đa \(2^n\) trạng thái.

### Mã hóa tập con bằng bitmask

Có thể đánh số phần tử từ 0 đến \(n-1\). Số nguyên **mask** có \(n\) bit biểu diễn một tập con:

- Bit thứ \(i\) bằng 1 nếu phần tử \(i\) thuộc tập.
- Bit thứ \(i\) bằng 0 nếu phần tử \(i\) không thuộc tập.

Ví dụ với \(n=4\):

| mask nhị phân | Tập con |
|---|---|
| 0000 | \(\varnothing\) |
| 0001 | \(\{0\}\) |
| 0101 | \(\{0,2\}\) |
| 1110 | \(\{1,2,3\}\) |
| 1111 | Toàn bộ tập |

Một mảng **dp[mask]** có \(2^n\) ô. Nếu mỗi ô chứa một giá trị kích thước hằng số, bộ nhớ là:

\[
S(n)=O(2^n).
\]

Để duyệt mọi tập con, vòng lặp thường có dạng:

~~~text
for mask = 0 .. (1 << n) - 1:
    process(mask)
~~~

Vòng lặp có \(2^n\) lần, chưa tính công việc bên trong.

Trong cài đặt, kiểu số dùng để lưu mask phải có đủ \(n\) bit. Biểu thức dịch bit như \(1\ll n\) có thể tràn hoặc cho kết quả sai nếu \(n\) vượt độ rộng kiểu số. Khi đó cần dùng bitset hoặc biểu diễn tập hợp bằng nhiều từ máy.

### Đếm chuyển tiếp khi thêm hoặc bỏ một phần tử

Một cách chuyển phổ biến là xét mọi phần tử chưa có trong tập:

~~~text
for mask = 0 .. (1 << n) - 1:
    for bit = 0 .. n - 1:
        if bit is not in mask:
            nextMask = mask with bit added
            update(nextMask)
~~~

Mỗi trạng thái có nhiều nhất \(n\) lựa chọn. Vì vậy, cận trên thời gian là:

\[
T(n)=O(n2^n).
\]

Số trạng thái là \(2^n\), còn số lần xét lựa chọn có thể là \(n2^n\). Không nên nhầm hai con số này.

Nếu chỉ xét phần tử chưa có trong mask, tổng số chuyển tiếp hợp lệ qua mọi tập con là:

\[
\sum_{S\subseteq U}(n-|S|)
=n2^{n-1}.
\]

Lý do: với mỗi phần tử \(x\), có đúng \(2^{n-1}\) tập con không chứa \(x\), và mỗi tập như vậy có một chuyển tiếp thêm \(x\). Tổng chính xác vẫn là \(\Theta(n2^n)\).

## 4. Ví dụ subset DP: bài toán người bán hàng

Bài toán người bán hàng (Traveling Salesperson Problem, TSP) yêu cầu tìm chu trình có chi phí nhỏ nhất đi qua mỗi thành phố đúng một lần rồi quay về thành phố xuất phát.

Giả sử có \(n\geq2\) thành phố, đánh số thành phố xuất phát là 0. Một trạng thái quy hoạch động có thể được định nghĩa:

\[
dp[S][v]
\]

là chi phí nhỏ nhất của một đường đi bắt đầu ở thành phố 0, thăm đúng các thành phố trong tập \(S\subseteq\{1,\ldots,n-1\}\), và kết thúc ở thành phố \(v\in S\).

Trạng thái cần lưu cả tập thành phố đã thăm và thành phố cuối cùng. Chỉ lưu tập \(S\) là chưa đủ, vì chi phí nối tiếp phụ thuộc vào điểm kết thúc.

Với mỗi thành phố \(v\neq0\), trạng thái cơ sở là:

\[
dp[\{v\}][v]=w(0,v).
\]

Các trạng thái có nhiều hơn một thành phố được tính bằng cách xét thành phố đứng trước \(v\).

### Đếm số trạng thái

Với mỗi tập \(S\), có \(|S|\) lựa chọn cho thành phố cuối \(v\). Số trạng thái hợp lệ là:

\[
\begin{aligned}
N
&=\sum_{S\subseteq\{1,\ldots,n-1\}}|S|\\
&=(n-1)2^{n-2}.
\end{aligned}
\]

Do đó:

\[
N=\Theta(n2^n).
\]

### Đếm chuyển tiếp

Để tính **dp[S][v]**, ta thử thành phố đứng ngay trước \(v\), gọi là \(u\in S\setminus\{v\}\):

\[
dp[S][v]
=
\min_{u\in S\setminus\{v\}}
\left(
dp[S\setminus\{v\}][u]+w(u,v)
\right).
\]

Mỗi trạng thái có nhiều nhất \(n-2\) lựa chọn trước đó. Vì vậy, thời gian tổng thể có cận:

\[
T(n)=O(n^2 2^n).
\]

Bộ nhớ bảng DP là:

\[
S(n)=O(n2^n).
\]

Sau khi tính xong các trạng thái, ta đóng chu trình bằng cách chọn điểm cuối \(v\) và cộng chi phí quay về 0:

\[
\min_{v\in\{1,\ldots,n-1\}}
\left(dp[U][v]+w(v,0)\right),
\]

với \(U\) là tập tất cả thành phố không phải điểm xuất phát.

Ví dụ này cho thấy trạng thái theo tập con thường tạo ra độ phức tạp hàm mũ. Một thuật toán có thể khả thi với \(n\) nhỏ, nhưng số trạng thái tăng rất nhanh khi \(n\) tăng.

## 5. Đếm trạng thái theo đoạn liên tiếp

Trong DP trên đoạn, một trạng thái được xác định bởi hai đầu mút \(l,r\), thường biểu diễn đoạn:

\[
[l,r],\qquad 1\leq l\leq r\leq n.
\]

Ví dụ:

\[
dp[l][r]
\]

có thể là chi phí tối ưu để xử lý đoạn từ vị trí \(l\) đến vị trí \(r\).

Không phải mọi cặp \((l,r)\) trong hình vuông \(n\times n\) đều hợp lệ. Chỉ có những cặp thỏa \(l\leq r\).

Số đoạn không rỗng là:

\[
\begin{aligned}
N
&=\sum_{l=1}^{n}(n-l+1)\\
&=n+(n-1)+\cdots+1\\
&=\frac{n(n+1)}{2}\\
&=\Theta(n^2).
\end{aligned}
\]

Vì vậy, bảng hai chiều **dp[n][n]** có \(O(n^2)\) ô, nhưng chỉ khoảng một nửa số ô tương ứng với đoạn hợp lệ.

Nếu cho phép đoạn rỗng hoặc dùng chỉ số biên \([l,r)\), công thức đếm thay đổi đôi chút, nhưng số trạng thái vẫn là \(\Theta(n^2)\).

### Thứ tự tính theo độ dài đoạn

Một trạng thái đoạn thường phụ thuộc vào các đoạn ngắn hơn. Vì vậy, có thể tính theo độ dài:

~~~text
for length = 1 .. n:
    for left = 1 .. n - length + 1:
        right = left + length - 1
        compute dp[left][right]
~~~

Số lần lặp của vòng trong khi độ dài bằng **length** là \(n-\text{length}+1\). Tổng số lần tính trạng thái:

\[
\sum_{\ell=1}^{n}(n-\ell+1)
=\frac{n(n+1)}{2}
=\Theta(n^2).
\]

## 6. Ví dụ interval DP: nhân chuỗi ma trận

Cho chuỗi \(n\) ma trận \(A_1,A_2,\ldots,A_n\). Phép nhân ma trận có tính kết hợp, nên ta có thể đặt dấu ngoặc theo nhiều cách. Mục tiêu là tìm cách đặt dấu ngoặc có chi phí nhân vô hướng nhỏ nhất.

Định nghĩa:

\[
dp[i][j]
\]

là số phép nhân vô hướng ít nhất để tính tích \(A_iA_{i+1}\cdots A_j\).

Nếu \(i=j\), chỉ có một ma trận nên:

\[
dp[i][i]=0.
\]

Với \(i<j\), thử vị trí chia \(k\) giữa \(i\) và \(j\):

\[
dp[i][j]
=
\min_{i\leq k<j}
\left(
dp[i][k]+dp[k+1][j]+p_{i-1}p_kp_j
\right),
\]

trong đó kích thước ma trận \(A_i\) là \(p_{i-1}\times p_i\).

### Số trạng thái

Mỗi trạng thái là một đoạn \([i,j]\) hợp lệ, nên có:

\[
N=\frac{n(n+1)}{2}=\Theta(n^2)
\]

trạng thái.

### Số chuyển tiếp

Một đoạn có độ dài \(\ell\) có \(\ell-1\) vị trí chia. Tổng số lần xét vị trí chia qua mọi đoạn là:

\[
\begin{aligned}
R
&=\sum_{\ell=2}^{n}(n-\ell+1)(\ell-1)\\
&=\frac{n(n-1)(n+1)}{6}\\
&=\Theta(n^3).
\end{aligned}
\]

Mỗi chuyển tiếp thực hiện một số phép toán hằng số, nên:

\[
T(n)=O(n^3).
\]

Bảng lưu các giá trị **dp[i][j]** cần:

\[
S(n)=O(n^2).
\]

Đây là ví dụ điển hình cho sự khác nhau giữa số trạng thái và số chuyển tiếp: có \(\Theta(n^2)\) trạng thái, nhưng mỗi trạng thái có thể xét \(O(n)\) điểm chia, dẫn đến thời gian \(\Theta(n^3)\).

## 7. Trạng thái nhiều tham số: tích các miền giá trị

Nhiều bài toán cần trạng thái có từ hai chỉ số trở lên. Nếu trạng thái là:

\[
dp[i][j][k],
\]

và các miền giá trị lần lượt có \(N_i,N_j,N_k\) khả năng, số trạng thái tối đa là:

\[
N=N_iN_jN_k.
\]

Tổng quát, với \(m\) chỉ số:

\[
N=\prod_{q=1}^{m}N_q
\]

nếu mọi tổ hợp đều hợp lệ.

Ví dụ, nếu:

- \(i\) có \(n+1\) giá trị.
- \(j\) có \(m+1\) giá trị.
- \(k\) có \(B+1\) giá trị.

Thì số trạng thái tối đa là:

\[
(n+1)(m+1)(B+1)
=\Theta(nmB)
\]

khi các tham số lớn.

### Ví dụ: quy hoạch động ba chiều

Giả sử một bài toán xử lý hai chuỗi và một ngân sách thao tác. Trạng thái có thể là:

\[
dp[i][j][b],
\]

trong đó:

- \(i\) là số ký tự đầu đã xử lý của chuỗi thứ nhất.
- \(j\) là số ký tự đầu đã xử lý của chuỗi thứ hai.
- \(b\) là ngân sách còn lại hoặc đã sử dụng.

Nếu độ dài hai chuỗi là \(n,m\), ngân sách có giới hạn \(B\), số trạng thái tối đa là:

\[
(n+1)(m+1)(B+1).
\]

Nếu mỗi trạng thái có tối đa 3 chuyển tiếp, thời gian là \(O(nmB)\). Nếu mỗi trạng thái phải thử \(O(B)\) lựa chọn ngân sách, thời gian có thể lên đến \(O(nmB^2)\). Cùng một số trạng thái nhưng số chuyển tiếp khác nhau dẫn đến thời gian khác nhau.

## 8. Ví dụ nhiều tham số: bài toán ba lô 0/1

Có \(n\) vật phẩm, mỗi vật có trọng lượng và giá trị. Ba lô có sức chứa \(W\). Mỗi vật được chọn tối đa một lần.

Một trạng thái thường dùng:

\[
dp[i][w]
\]

là giá trị lớn nhất có thể đạt được khi chỉ xét \(i\) vật phẩm đầu và tổng trọng lượng không vượt quá \(w\).

Gọi \(weight_i\) và \(value_i\) lần lượt là trọng lượng và giá trị của vật phẩm thứ \(i\). Với \(weight_i\leq w\), công thức chuyển là:

\[
dp[i][w]
=
\max\left(
dp[i-1][w],
dp[i-1][w-weight_i]+value_i
\right).
\]

Nếu \(weight_i>w\), chỉ có thể bỏ vật phẩm và giá trị bằng \(dp[i-1][w]\).

Miền chỉ số:

\[
0\leq i\leq n,\qquad 0\leq w\leq W.
\]

Số trạng thái tối đa:

\[
N=(n+1)(W+1)=\Theta(nW).
\]

Mỗi trạng thái có hai lựa chọn:

- Không lấy vật phẩm thứ \(i\).
- Lấy vật phẩm thứ \(i\), nếu đủ sức chứa.

Vì mỗi trạng thái có số chuyển tiếp hằng số, thời gian là \(O(nW)\). Bộ nhớ bảng hai chiều cũng là \(O(nW)\).

Đây là thuật toán giả đa thức: thời gian đa thức theo giá trị số \(W\), nhưng không nhất thiết đa thức theo số bit cần để biểu diễn \(W\). Nếu \(W\) rất lớn nhưng được mã hóa nhị phân ngắn, bảng DP có thể không khả thi.

### Cuộn chiều để giảm bộ nhớ

Công thức 0/1 knapsack chỉ cần hàng của vật phẩm trước. Có thể dùng một mảng một chiều:

~~~text
dp[0 .. W] = 0

for i = 1 .. n:
    for w = W down to weight[i]:
        dp[w] = max(
            dp[w],
            dp[w - weight[i]] + value[i]
        )
~~~

Duyệt **w** theo chiều giảm để không dùng vật phẩm hiện tại nhiều lần trong cùng một lượt. Thời gian vẫn là \(O(nW)\), nhưng bộ nhớ giảm từ \(O(nW)\) xuống \(O(W)\).

Việc cuộn chiều thay đổi số trạng thái được lưu đồng thời, không thay đổi số trạng thái logic cần xử lý qua toàn bộ thuật toán.

## 9. Ràng buộc giữa các chỉ số làm giảm số trạng thái

Công thức tích các miền giá trị là cận trên. Nếu các chỉ số có quan hệ, số trạng thái hợp lệ có thể nhỏ hơn đáng kể.

### Ví dụ: chỉ số có thứ tự

Nếu trạng thái **dp[i][j]** chỉ hợp lệ khi \(0\leq j\leq i\leq n\), số trạng thái là:

\[
N=\sum_{i=0}^{n}(i+1)
=\frac{(n+1)(n+2)}{2}.
\]

Nếu cấp phát ma trận vuông, ta có thể dành \(O(n^2)\) ô dù một số ô không được dùng. Nếu lưu bảng thưa hoặc chỉ lưu các cặp hợp lệ, số mục có thể gần với số trạng thái thật.

### Ví dụ: tổng các thành phần không vượt ngân sách

Giả sử trạng thái có ba chỉ số không âm \((i,j,k)\), với ràng buộc:

\[
i+j+k\leq B.
\]

Nếu mỗi chỉ số riêng lẻ có thể chạy từ 0 đến \(B\), tích miền cho cận trên \((B+1)^3\). Nhưng số bộ ba hợp lệ là:

\[
\binom{B+3}{3}=\Theta(B^3).
\]

Ở đây bậc tiệm cận vẫn là \(B^3\), nhưng hệ số nhỏ hơn. Với nhiều ràng buộc hoặc miền thưa, chênh lệch có thể lớn hơn.

## 10. Không gian trạng thái lý thuyết và trạng thái đạt tới

Không phải thuật toán DP nào cũng tính mọi trạng thái trong miền chỉ số.

Có hai cách triển khai thường gặp:

- **Tabulation (bottom-up):** thường duyệt một bảng có cấu trúc xác định và tính nhiều hoặc toàn bộ trạng thái hợp lệ.
- **Memoization (top-down):** chỉ tính trạng thái khi nó được gọi từ trạng thái ban đầu, rồi lưu kết quả để tránh tính lại.

Gọi:

- \(N\) là tổng số trạng thái hợp lệ theo định nghĩa.
- \(R\) là số trạng thái thực sự đạt tới từ trạng thái gốc.

Ta luôn có:

\[
R\leq N.
\]

Với bảng dày, bộ nhớ thường là \(O(N)\). Với memoization và bảng băm, bộ nhớ dữ liệu có thể là \(O(R)\), cộng overhead của cấu trúc tra cứu và ngăn xếp đệ quy.

Thời gian top-down cũng phụ thuộc vào số trạng thái đạt tới và số chuyển tiếp được duyệt từ chúng. Tuy nhiên, mỗi lần tra bảng băm có chi phí kỳ vọng, và quản lý đệ quy có overhead riêng. Không nên kết luận top-down luôn nhanh hơn bottom-up chỉ vì nó có thể bỏ qua trạng thái không đạt tới.

### Khi nào bảng thưa có lợi?

Bảng thưa phù hợp khi:

- Không gian trạng thái lý thuyết rất lớn.
- Chỉ một phần nhỏ trạng thái có thể đạt tới.
- Có thể lưu khóa trạng thái một cách gọn và tra cứu hiệu quả.
- Overhead của bảng băm không lấn át phần bộ nhớ tiết kiệm.

Nếu gần như mọi trạng thái đều được tính, mảng liên tục thường tiết kiệm metadata hơn và có tính cục bộ bộ nhớ tốt hơn.

## 11. Đếm chuyển tiếp: công việc nằm trong vòng lặp của trạng thái

Sau khi đếm trạng thái, cần xem một trạng thái phải thử bao nhiêu lựa chọn.

Gọi \(deg(s)\) là số chuyển tiếp được xét từ trạng thái \(s\). Nếu mỗi chuyển tiếp tốn \(O(1)\), tổng thời gian là:

\[
T=O\left(
|\mathcal S_{\mathrm{computed}}|
+\sum_{s\in\mathcal S_{\mathrm{computed}}}deg(s)
\right).
\]

Nếu mọi trạng thái có không quá \(q\) chuyển tiếp, ta có cận đơn giản:

\[
T=O(Nq).
\]

Một số mẫu thường gặp:

| Dạng trạng thái | Số trạng thái | Chuyển tiếp tối đa mỗi trạng thái | Cận thời gian điển hình |
|---|---:|---:|---:|
| Một tập con mask | \(2^n\) | \(O(n)\) | \(O(n2^n)\) |
| Tập con và phần tử cuối | \(O(n2^n)\) | \(O(n)\) | \(O(n^2 2^n)\) |
| Đoạn \([l,r]\) | \(O(n^2)\) | \(O(n)\) điểm chia | \(O(n^3)\) |
| Hai chỉ số \((i,j)\) | \(O(nm)\) | \(O(1)\) | \(O(nm)\) |
| Ba chỉ số \((i,j,k)\) | \(O(nmB)\) | \(O(B)\) | \(O(nmB^2)\) |

Bảng là các mẫu điển hình, không phải quy tắc bắt buộc. Phải đếm đúng lựa chọn trong bài toán cụ thể.

## 12. Số trạng thái, thời gian và bộ nhớ là ba đại lượng khác nhau

Một bảng DP có \(N\) trạng thái không tự động có thời gian \(O(N)\), vì mỗi trạng thái có thể xét nhiều chuyển tiếp. Ngược lại, một thuật toán có thể xử lý \(N\) trạng thái nhưng chỉ giữ một số hàng hoặc lớp tại một thời điểm.

Cần phân biệt:

- **Số trạng thái logic:** số bài toán con khác nhau được định nghĩa.
- **Số trạng thái được tính:** số trạng thái mà lần chạy thực sự xử lý.
- **Số trạng thái được lưu đồng thời:** số giá trị DP phải giữ cùng lúc.
- **Số chuyển tiếp:** tổng số lựa chọn hoặc cạnh trong đồ thị trạng thái được xét.

Ví dụ, knapsack 0/1 có \(O(nW)\) trạng thái logic. Bản hai chiều lưu \(O(nW)\) giá trị cùng lúc. Bản cuộn một chiều vẫn xử lý các lớp trạng thái theo từng \(i\), nhưng chỉ lưu \(O(W)\) giá trị đồng thời.

Với DP trên tập con, nếu mọi trạng thái phụ thuộc vào các tập nhỏ hơn và cần truy cập chúng về sau, việc cuộn bộ nhớ có thể khó hơn. Phải xem thứ tự phụ thuộc trước khi bỏ một lớp dữ liệu.

## 13. Ước lượng dung lượng thực tế

Phân tích Big-O thường giả định mỗi ô DP chứa một giá trị kích thước hằng số. Điều này có thể không đúng nếu giá trị là số nguyên rất lớn, chuỗi, tập hợp hoặc đối tượng phức tạp.

Nếu có \(N\) trạng thái và mỗi giá trị trung bình chiếm \(B\) byte, payload cần khoảng:

\[
M_{\mathrm{payload}}=NB.
\]

Nếu dùng bảng băm, cần cộng thêm khóa, bucket, con trỏ và hệ số tải. Nếu dùng mảng liên tục, cần tính capacity và kiểu dữ liệu. Nếu dùng số nguyên lớn, dung lượng mỗi giá trị phụ thuộc số bit của kết quả.

Ví dụ, bảng DP \(2^n\) ô với mỗi ô là số nguyên 8 byte cần tối thiểu:

\[
8\cdot2^n\text{ byte}
\]

cho payload, chưa tính phần quản lý bộ nhớ.

Một số giá trị tham khảo:

| \(n\) | \(2^n\) trạng thái | Payload nếu mỗi trạng thái 8 byte |
|---:|---:|---:|
| 10 | 1.024 | 8 KiB |
| 20 | 1.048.576 | 8 MiB |
| 25 | 33.554.432 | 256 MiB |
| 30 | 1.073.741.824 | 8 GiB |

Bảng cho thấy số trạng thái hàm mũ tăng rất nhanh. Giới hạn bộ nhớ thực tế có thể khiến một thuật toán subset DP không khả thi trước khi thời gian trở thành vấn đề.

## 14. Cách chọn biểu diễn trạng thái

Một biểu diễn tốt cần đủ thông tin cho chuyển tiếp nhưng không giữ dữ liệu dư thừa.

Khi thiết kế, hãy kiểm tra:

- Hai lịch sử khác nhau có thể gộp thành cùng trạng thái nếu mọi quyết định tương lai chỉ phụ thuộc vào thông tin được giữ hay không?
- Có cần lưu cả tập con và phần tử cuối, hay chỉ tập con đã đủ?
- Với DP trên đoạn, có cần lưu cả hai đầu mút hay có thể dùng một chỉ số biên?
- Với DP nhiều tham số, có chỉ số nào được suy ra từ các chỉ số còn lại?
- Có thể mã hóa trạng thái thành số nguyên hoặc bitmask để giảm overhead không?
- Có thể lưu giá trị theo lớp hoặc cuộn chiều mà vẫn giữ đủ các trạng thái phụ thuộc không?

Gộp hai trạng thái không tương đương có thể làm mất tính đúng đắn. Ngược lại, giữ quá nhiều thông tin làm tăng số trạng thái và bộ nhớ mà không cần thiết.

### Ví dụ: vì sao TSP cần lưu thành phố cuối?

Hai đường đi có thể đã thăm cùng một tập thành phố \(S\), nhưng kết thúc ở hai thành phố khác nhau. Chi phí để đi tiếp đến thành phố \(v\) phụ thuộc vào thành phố cuối của đường đi trước. Vì vậy, trạng thái chỉ có mask không đủ để xác định chi phí tối ưu của phần tiếp theo. Cần thêm chỉ số **last**.

Đây là lý do số trạng thái TSP là \(O(n2^n)\), không chỉ \(O(2^n)\).

## 15. Thứ tự tính và quan hệ phụ thuộc

Một DP chỉ có thể tính đúng nếu trạng thái phụ thuộc đã có kết quả trước khi trạng thái hiện tại được sử dụng.

- DP tập con thường tính theo số bit 1 tăng dần, hoặc theo một thứ tự topo của các chuyển tiếp.
- DP trên đoạn thường tính theo độ dài đoạn tăng dần.
- DP nhiều tham số thường duyệt theo thứ tự các chỉ số sao cho mọi trạng thái tiền nhiệm đã được tính.

Thứ tự duyệt cũng ảnh hưởng khả năng cuộn bộ nhớ. Nếu trạng thái ở lớp \(i\) chỉ phụ thuộc lớp \(i-1\), có thể giữ hai lớp. Nếu nó phụ thuộc nhiều lớp cũ, cần giữ đủ các lớp đó hoặc tái cấu trúc công thức.

### Ví dụ với DP trên đoạn

Trong matrix-chain multiplication, **dp[i][j]** phụ thuộc vào **dp[i][k]** và **dp[k+1][j]**, đều là đoạn ngắn hơn \([i,j]\). Vì vậy, duyệt theo độ dài tăng dần bảo đảm các đoạn con đã được tính.

Nếu duyệt theo **i** hoặc **j** một cách tùy tiện, có thể truy cập các ô chưa được khởi tạo.

## 16. Tối ưu số trạng thái và số chuyển tiếp

Có hai hướng tối ưu khác nhau:

1. Giảm số trạng thái cần tính hoặc lưu.
2. Giảm số chuyển tiếp phải xét trong mỗi trạng thái.

Một số kỹ thuật:

- Loại bỏ trạng thái không thể đạt tới bằng cách kiểm tra điều kiện hợp lệ.
- Dùng bảng thưa khi trạng thái đạt tới ít hơn nhiều so với toàn không gian.
- Nén trạng thái bằng cách bỏ chỉ số suy ra được.
- Dùng bitmask và phép toán bit để kiểm tra hoặc cập nhật tập con.
- Tận dụng tính chất đơn điệu hoặc cấu trúc của hàm chuyển để giảm số điểm chia.
- Cuộn chiều nếu chỉ cần các lớp trước.
- Lưu predecessor thay vì sao chép toàn bộ đường đi tại mỗi trạng thái.

Ví dụ, DP trên đoạn matrix-chain có \(O(n^2)\) trạng thái và \(O(n)\) điểm chia mỗi trạng thái. Nếu một bài toán có thêm tính chất toán học cho phép giới hạn tập điểm chia hoặc tối ưu phép tìm cực tiểu, thời gian có thể giảm mà số trạng thái không đổi. Điều đó cho thấy tối ưu chuyển tiếp và tối ưu trạng thái là hai vấn đề riêng.

## 17. Các giới hạn của phân tích số trạng thái

Đếm trạng thái là nền tảng, nhưng vẫn cần xem xét các yếu tố sau:

- **Chi phí chuyển tiếp không hằng số:** một chuyển tiếp có thể cần sao chép chuỗi, so sánh tập hợp hoặc thực hiện phép toán số lớn.
- **Số học lớn:** cộng, nhân hoặc so sánh số nguyên lớn không nhất thiết là \(O(1)\).
- **Bảng thưa:** tra cứu có overhead và hiệu năng phụ thuộc cấu trúc dữ liệu.
- **Tính trạng thái đạt tới:** memoization có thể bỏ qua nhiều trạng thái, nhưng cần tính chi phí gọi hàm và tra bảng.
- **Bộ nhớ đầu ra:** lưu đường đi hoặc lời giải đầy đủ có thể cần thêm bộ nhớ ngoài bảng giá trị DP.
- **Khả năng song song:** nhiều trạng thái cùng lớp có thể độc lập, nhưng cần tính bộ nhớ cho các tác vụ đồng thời và đồng bộ.
- **Giới hạn tham số:** DP giả đa thức có thể không khả thi khi một tham số số học rất lớn.

Một báo cáo tốt nên nêu rõ mô hình chi phí đang dùng, thay vì chỉ ghi số ô của bảng.

## 18. Quy trình phân tích một bài DP mới

Khi gặp bài toán quy hoạch động, hãy thực hiện:

1. **Định nghĩa trạng thái bằng lời:** giải thích chính xác mỗi trạng thái đại diện cho bài toán con nào.
2. **Liệt kê chỉ số:** tập con, đầu mút đoạn, vị trí, ngân sách, số lượng hoặc tham số khác.
3. **Đếm miền giá trị:** tính số giá trị cho từng chỉ số.
4. **Áp dụng ràng buộc:** loại các tổ hợp không hợp lệ và tính số trạng thái hợp lệ.
5. **Xác định trạng thái gốc và trạng thái đích:** tránh tính những miền không cần thiết.
6. **Viết chuyển tiếp:** xác định mọi lựa chọn cần xét từ một trạng thái.
7. **Đếm tổng chuyển tiếp:** dùng tổng theo trạng thái nếu số lựa chọn không đồng đều.
8. **Tính thời gian:** cộng chi phí khởi tạo, chuyển tiếp, tra cứu và khôi phục lời giải.
9. **Tính bộ nhớ:** phân biệt số trạng thái logic, số trạng thái lưu đồng thời và kích thước mỗi giá trị.
10. **Xem khả năng tối ưu:** bảng thưa, cuộn chiều, bitmask, nén trạng thái hoặc tối ưu chuyển tiếp.
11. **Kiểm tra miền tham số:** đặc biệt với DP có độ phức tạp giả đa thức hoặc hàm mũ.
12. **Nêu giả định:** kiểu số, cách mã hóa, kích thước dữ liệu và cấu trúc lưu trữ.

## 19. Những lỗi thường gặp

- **Đếm tích các miền mà quên ràng buộc.** DP trên đoạn chỉ có các cặp \(l\leq r\), không phải mọi cặp.
- **Đồng nhất số trạng thái với thời gian.** Một trạng thái có thể thử nhiều chuyển tiếp.
- **Đếm trạng thái nhưng quên chỉ số phụ.** TSP cần cả tập đã thăm và thành phố cuối.
- **Cho rằng mọi trạng thái lý thuyết đều được tính.** Memoization có thể chỉ tính các trạng thái đạt tới.
- **Cho rằng trạng thái không đạt tới không chiếm bộ nhớ trong mọi cách cài đặt.** Bảng dày vẫn có thể cấp phát toàn bộ ô.
- **Nhầm cuộn chiều với giảm số trạng thái logic.** Cuộn chiều chủ yếu giảm số giá trị lưu đồng thời.
- **Bỏ qua kích thước giá trị.** Số nguyên lớn, chuỗi và cấu trúc động làm dung lượng mỗi trạng thái tăng.
- **Nhầm \(O(nW)\) là đa thức theo mọi cách mã hóa \(W\).** Đây có thể là độ phức tạp giả đa thức.
- **Dùng thứ tự duyệt không phù hợp.** Trạng thái phụ thuộc có thể chưa được tính.
- **Không tính bộ nhớ khôi phục lời giải.** Lưu predecessor hoặc toàn bộ đường đi có thể tạo thêm chi phí.

## 20. Tự kiểm tra

### Câu 1

Một DP có một trạng thái cho mỗi tập con của tập \(n\) phần tử. Có tối đa bao nhiêu trạng thái?

**Đáp án:** \(2^n\), vì mỗi phần tử có hai lựa chọn: thuộc hoặc không thuộc tập con.

### Câu 2

Một DP trên đoạn có trạng thái \([l,r]\), với \(1\leq l\leq r\leq n\). Có bao nhiêu trạng thái không rỗng?

**Đáp án:** \(n(n+1)/2=\Theta(n^2)\), vì với mỗi \(l\), có \(n-l+1\) lựa chọn cho \(r\).

### Câu 3

Một DP có \(O(n^2)\) trạng thái và mỗi trạng thái thử \(O(n)\) điểm chia. Thời gian là bao nhiêu?

**Đáp án:** \(O(n^3)\), vì có tối đa \(O(n)\) chuyển tiếp trên mỗi trạng thái.

### Câu 4

Knapsack 0/1 có bảng **dp[i][w]** với \(n\) vật phẩm và sức chứa \(W\). Có thể giảm bộ nhớ xuống \(O(W)\) mà vẫn giữ thời gian \(O(nW)\) không?

**Đáp án:** Có. Dùng một mảng một chiều và duyệt trọng lượng theo chiều giảm để tránh dùng lại vật phẩm hiện tại. Số trạng thái logic qua toàn bộ quá trình vẫn là \(O(nW)\), nhưng chỉ giữ \(O(W)\) giá trị cùng lúc.

### Câu 5

TSP dùng trạng thái \((S,v)\). Vì sao không chỉ dùng \(S\)?

**Đáp án:** Chi phí tiếp tục phụ thuộc vào thành phố cuối cùng của đường đi. Hai đường đi thăm cùng tập thành phố nhưng kết thúc ở các thành phố khác nhau có chi phí nối tiếp khác nhau, nên cần lưu thêm \(v\).

## Kết luận

Đếm trạng thái là bước nền tảng để phân tích quy hoạch động, nhưng cần đếm đúng cấu trúc chỉ số. Tập con thường tạo \(2^n\) trạng thái; đoạn liên tiếp tạo \(n(n+1)/2=\Theta(n^2)\) trạng thái; nhiều tham số thường tạo tích các miền giá trị, có thể giảm khi tồn tại ràng buộc. Thời gian còn phụ thuộc số chuyển tiếp được xét từ mỗi trạng thái, trong khi bộ nhớ phụ thuộc số giá trị được lưu đồng thời và dung lượng mỗi giá trị. Phân biệt trạng thái lý thuyết với trạng thái đạt tới, bảng dày với bảng thưa và số trạng thái logic với số ô lưu cùng lúc giúp đánh giá đúng khả năng mở rộng của thuật toán.
