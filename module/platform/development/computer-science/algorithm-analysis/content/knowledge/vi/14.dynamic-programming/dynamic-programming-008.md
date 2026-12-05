# Bộ nhớ bảng kết quả và ngăn xếp lời gọi

Quy hoạch động (dynamic programming, DP) giải bài toán bằng cách xác định các trạng thái con, tính kết quả của mỗi trạng thái và tái sử dụng kết quả đó. Cách triển khai thường gặp là đệ quy có ghi nhớ (top-down memoization) hoặc lặp theo thứ tự phụ thuộc (bottom-up tabulation). Cả hai đều có thể tính cùng một tập trạng thái, nhưng cách chúng sử dụng bộ nhớ khác nhau.

Trong DP top-down, chương trình lưu kết quả trạng thái vào bảng hoặc bản đồ ghi nhớ, đồng thời tạo các khung lời gọi trên ngăn xếp khi đi sâu vào đệ quy. Trong DP bottom-up, chương trình thường lưu bảng kết quả nhưng dùng vòng lặp thay cho lời gọi đệ quy, nên không cần ngăn xếp lời gọi sâu. Nếu chỉ nhìn vào kích thước bảng DP, ta có thể bỏ sót một phần bộ nhớ đáng kể của cách đệ quy. Ngược lại, nếu chỉ đếm độ sâu đệ quy, ta có thể đánh giá thấp bộ nhớ cần để lưu các trạng thái đã tính.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, tập trung phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Phạm vi học tập còn kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Bài này giải thích cách phân biệt bộ nhớ bảng kết quả với ngăn xếp lời gọi, cách tính bộ nhớ đỉnh và cách giảm bộ nhớ khi không cần giữ toàn bộ trạng thái.

## 1. Hai nguồn bộ nhớ khác nhau trong DP

Một chương trình DP có thể cần nhiều vùng nhớ cùng lúc. Hai thành phần quan trọng nhất là:

**Bảng kết quả (DP table hoặc memo table):** lưu giá trị đã tính cho các trạng thái để tránh tính lại. Bảng có thể là mảng một chiều, ma trận, mảng nhiều chiều, bảng băm hoặc một cấu trúc thưa.

**Ngăn xếp lời gọi (call stack):** lưu thông tin của các hàm đang thực thi và chưa trả về. Mỗi lời gọi thường có một khung chứa tham số, biến cục bộ, địa chỉ quay về và thông tin thực thi khác.

Ngoài hai thành phần này, chương trình còn có thể cần:

- Dữ liệu đầu vào.
- Mảng hoặc cấu trúc phụ dùng để chuyển trạng thái.
- Bộ nhớ lưu đường đi hoặc quyết định để khôi phục lời giải.
- Kết quả đầu ra.
- Bộ nhớ do runtime, trình thông dịch hoặc bộ cấp phát quản lý.

Một mô hình đơn giản:

\[
S_{\text{peak}}
\approx
S_{\text{input}}
+S_{\text{DP}}
+S_{\text{stack}}
+S_{\text{aux}}
+S_{\text{output}}.
\]

Đây là cách phân rã để phân tích; trong thực tế, một số vùng có thể được giải phóng hoặc tái sử dụng trước khi vùng khác đạt kích thước lớn nhất. Muốn ước lượng bộ nhớ đỉnh chính xác hơn, cần xét thời điểm các vùng cùng tồn tại.

## 2. Đếm bộ nhớ của bảng DP

Giả sử DP có \(N\) trạng thái và mỗi trạng thái lưu một giá trị có kích thước cố định. Khi đó:

\[
S_{\text{DP}}=\Theta(N).
\]

Nếu bảng có \(r\) chiều với kích thước lần lượt \(n_1,n_2,\ldots,n_r\), số ô là:

\[
N=\prod_{i=1}^{r}n_i.
\]

Ví dụ:

- Bảng một chiều có \(n+1\) ô: \(O(n)\) bộ nhớ.
- Bảng hai chiều \((n+1)\times(m+1)\): \(O(nm)\) bộ nhớ.
- Bảng ba chiều \((n+1)(m+1)(k+1)\): \(O(nmk)\) bộ nhớ.

Các chỉ số thường cần thêm một hàng hoặc cột cho trạng thái cơ sở, nhưng việc cộng 1 không làm thay đổi bậc tiệm cận khi kích thước lớn.

### 2.1. Số trạng thái có thể khác số trạng thái được tính

Một bài toán có thể định nghĩa \(O(nm)\) trạng thái, nhưng top-down chỉ thăm một phần trong số đó. Nếu dùng bảng băm và chỉ tạo mục khi trạng thái được yêu cầu, bộ nhớ thực tế có thể tỷ lệ với số trạng thái đạt tới \(R\):

\[
S_{\text{memo}}=O(R),\qquad R\le(n+1)(m+1).
\]

Ngược lại, bottom-up thường cấp phát bảng theo toàn bộ miền trạng thái trước khi điền kết quả, nên có thể dùng \(O(nm)\) bộ nhớ ngay cả khi một số trạng thái không cần thiết.

Bảng thưa có thể tiết kiệm bộ nhớ khi chỉ một phần nhỏ trạng thái được truy cập, nhưng mỗi mục thường có thêm chi phí khóa, con trỏ, metadata và cấu trúc băm. Một mảng đặc có thể dùng ít byte hơn trên mỗi trạng thái và có tính cục bộ bộ nhớ tốt hơn.

### 2.2. Kích thước của mỗi ô

Phân tích \(O(N)\) thường giả định mỗi ô chiếm một lượng bộ nhớ cố định, chẳng hạn một số nguyên có độ rộng cố định. Nếu giá trị là số nguyên lớn tùy ý, số bit cần lưu có thể tăng theo kích thước đầu vào.

Khi đó, nên tách:

\[
S_{\text{DP}}
=
\text{số trạng thái}
\times
\text{số bit trung bình mỗi giá trị}.
\]

Ví dụ, nếu có \(N\) giá trị và mỗi giá trị có thể cần \(B\) bit, bộ nhớ dữ liệu là \(O(NB)\) bit. Mô hình RAM từ thường gộp một từ máy thành một đơn vị, nhưng với số nguyên lớn hoặc chuỗi dài, cần xét số bit thực tế.

## 3. Đếm bộ nhớ của ngăn xếp lời gọi

Nếu mỗi lời gọi đệ quy cần một khung có kích thước \(O(1)\), và độ sâu đệ quy lớn nhất là \(D(n)\), thì:

\[
S_{\text{stack}}=O(D(n)).
\]

Độ sâu là số lời gọi đang hoạt động đồng thời trên một nhánh thực thi. Nó khác với tổng số lời gọi mà thuật toán thực hiện.

Ví dụ, một thuật toán có thể thực hiện hàng triệu lời gọi tuần tự nhưng mỗi lời gọi trả về trước khi lời gọi kế tiếp bắt đầu; khi đó độ sâu ngăn xếp có thể nhỏ. Ngược lại, một chuỗi đệ quy tuyến tính có \(n\) lời gọi lồng nhau sẽ cần \(O(n)\) khung trên ngăn xếp.

Cần kiểm tra thêm kích thước mỗi khung. Nếu một lời gọi tạo bản sao mảng \(O(n)\), giữ một bộ đệm lớn hoặc lưu một cấu trúc phụ, bộ nhớ ngăn xếp có thể lớn hơn \(O(D(n))\) với giả định khung hằng số.

## 4. Ví dụ Fibonacci: bảng nhớ và ngăn xếp

Dãy Fibonacci được định nghĩa:

\[
F(0)=0,\qquad F(1)=1,
\]

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

### 4.1. Đệ quy trực tiếp không ghi nhớ

~~~text
FIB-NAIVE(n):
    if n <= 1:
        return n

    return FIB-NAIVE(n - 1) + FIB-NAIVE(n - 2)
~~~

Cách này gọi lặp lại nhiều trạng thái. Thời gian tăng theo hàm mũ, thường được chặn bởi \(O(\varphi^n)\), trong đó \(\varphi\) là tỷ lệ vàng.

Tuy nhiên, bộ nhớ ngăn xếp không phải \(O(\varphi^n)\). Độ sâu lớn nhất của chuỗi lời gọi là \(n\), nên ngăn xếp cần \(O(n)\) bộ nhớ nếu mỗi khung có kích thước hằng số. Tổng số lời gọi là hàm mũ, nhưng chúng không cùng nằm trên ngăn xếp tại một thời điểm.

### 4.2. Top-down có memoization

~~~text
memo = array of n + 1 entries, initially UNKNOWN

FIB(n):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = FIB(n - 1) + FIB(n - 2)
    return memo[n]
~~~

Mỗi trạng thái \(F(i)\) được tính tối đa một lần. Có \(n+1\) trạng thái, nên:

- Thời gian: \(O(n)\).
- Bảng nhớ: \(O(n)\).
- Ngăn xếp lời gọi: \(O(n)\), vì nhánh đầu tiên có thể đi từ \(n\) xuống 1.
- Tổng bộ nhớ phụ: \(O(n)\).

Bảng nhớ và ngăn xếp cùng tồn tại trong lúc thuật toán đi sâu vào lời gọi. Vì cả hai đều là \(O(n)\), tổng vẫn là \(O(n)\), nhưng hệ số bộ nhớ có thể gần gấp đôi hoặc lớn hơn tùy cách triển khai.

### 4.3. Bottom-up dùng bảng

~~~text
FIB-TABLE(n):
    dp = array of n + 1 entries
    dp[0] = 0

    if n >= 1:
        dp[1] = 1

    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

Cách này có:

- Thời gian: \(O(n)\).
- Bảng DP: \(O(n)\).
- Ngăn xếp lời gọi: \(O(1)\) vì không dùng đệ quy.
- Tổng bộ nhớ phụ: \(O(n)\).

Đổi từ top-down sang bottom-up loại bỏ ngăn xếp đệ quy nhưng vẫn giữ toàn bộ bảng kết quả.

### 4.4. Bottom-up chỉ giữ hai giá trị

Nếu chỉ cần \(F(n)\), mỗi bước chỉ phụ thuộc hai giá trị trước đó:

~~~text
FIB-ROLLING(n):
    if n == 0:
        return 0

    previous = 0
    current = 1

    for i = 2 to n:
        next_value = previous + current
        previous = current
        current = next_value

    return current
~~~

Cách này có thời gian \(O(n)\), bộ nhớ phụ \(O(1)\), vì chỉ giữ hai trạng thái gần nhất và một biến tạm.

Bảng đầy đủ không cần thiết nếu kết quả cũ không được truy vấn lại và không cần dùng để khôi phục lời giải.

## 5. Top-down: bảng nhớ và độ sâu đệ quy không giống nhau

Trong top-down, số trạng thái đã ghi nhớ và độ sâu lời gọi đo hai điều khác nhau:

- Bảng nhớ phụ thuộc số trạng thái đã được tính và giữ lại.
- Ngăn xếp phụ thuộc số lời gọi đang hoạt động trên đường đi sâu nhất.

Gọi \(R(n)\) là số trạng thái đã được tính và \(D(n)\) là độ sâu lời gọi lớn nhất. Với mỗi ô có kích thước cố định:

\[
S_{\text{top-down}}=O(R(n)+D(n)).
\]

Không nên mặc định \(R(n)=D(n)\). Một trạng thái có thể có nhiều trạng thái con, nhưng sau khi một nhánh trả về, nhánh kế tiếp mới được xử lý. Bảng nhớ tích lũy kết quả của nhiều nhánh, còn ngăn xếp chỉ giữ đường đi hiện tại.

### 5.1. Ví dụ đường đi trên lưới

Cho lưới có \(n\) hàng và \(m\) cột. Từ ô \((i,j)\), chỉ được đi xuống hoặc sang phải. Đếm số đường đi từ góc trên trái đến ô \((n-1,m-1)\).

Định nghĩa:

\[
D(i,j)=D(i-1,j)+D(i,j-1)
\]

với các điều kiện biên thích hợp.

Top-down có memoization có thể được viết:

~~~text
COUNT(i, j):
    if i < 0 or j < 0:
        return 0

    if i == 0 and j == 0:
        return 1

    if memo[i][j] is known:
        return memo[i][j]

    memo[i][j] = COUNT(i - 1, j) + COUNT(i, j - 1)
    return memo[i][j]
~~~

Nếu các trạng thái đều được thăm:

- Bảng nhớ có \(O(nm)\) ô.
- Độ sâu lớn nhất không vượt quá \(O(n+m)\), vì mỗi bước giảm một tọa độ đi một đơn vị.
- Tổng bộ nhớ phụ là \(O(nm+n+m)=O(nm)\) với \(n,m\ge1\).

Nếu chỉ một vùng nhỏ của lưới có thể tới được, bảng băm memo có thể chỉ lưu các trạng thái đã thăm. Tuy nhiên, ngăn xếp vẫn phụ thuộc đường đi đệ quy sâu nhất.

### 5.2. Đếm độ sâu bằng đường đi dài nhất

Với DP top-down trên một đồ thị trạng thái không có chu trình phụ thuộc, lời gọi đệ quy đi theo các cạnh từ trạng thái đến trạng thái con. Độ sâu ngăn xếp không vượt quá số trạng thái trên một đường đi phụ thuộc dài nhất.

Nếu mỗi cạnh làm giảm một đại lượng nguyên không âm \(r\) ít nhất một đơn vị, và \(r\) ban đầu không vượt \(L\), độ sâu thường bị chặn bởi \(O(L)\).

Ví dụ, trong bài toán lưới, đại lượng \(i+j\) giảm một đơn vị mỗi bước quay ngược, nên độ sâu là \(O(n+m)\).

## 6. Bottom-up: bỏ ngăn xếp nhưng chưa chắc giảm bảng

Bottom-up tính trạng thái theo thứ tự mà các trạng thái phụ thuộc đã có kết quả. Nó thường thay thế đệ quy bằng vòng lặp.

Lợi ích:

- Không cần ngăn xếp lời gọi sâu.
- Tránh chi phí tạo và hủy nhiều khung hàm.
- Thứ tự truy cập bộ nhớ có thể liên tục và thân thiện với cache.
- Có thể dễ dàng tái sử dụng vùng nhớ.

Tuy nhiên, bottom-up không tự động giảm số ô của bảng. Nếu chương trình vẫn lưu tất cả trạng thái, bộ nhớ vẫn là \(O(N)\), trong đó \(N\) là số trạng thái.

Muốn giảm bộ nhớ, phải chứng minh chỉ một phần trạng thái cũ là cần thiết cho các bước sau. Khi đó mới có thể dùng rolling array, hai hàng, deque hoặc một cấu trúc nhỏ hơn.

## 7. Rolling array: chỉ giữ những lớp trạng thái cần thiết

Giả sử trạng thái ở hàng \(i\) chỉ phụ thuộc hàng \(i-1\). Khi tính hàng mới, không cần giữ toàn bộ các hàng trước đó.

Ví dụ, đếm số đường đi trên lưới bằng hai hàng:

~~~text
previous = array of m entries, initialized to 0

for i = 0 to n - 1:
    current = array of m entries

    for j = 0 to m - 1:
        if i == 0 and j == 0:
            current[j] = 1
        else:
            from_top = previous[j] if i > 0 else 0
            from_left = current[j - 1] if j > 0 else 0
            current[j] = from_top + from_left

    previous = current

return previous[m - 1]
~~~

Bảng đầy đủ cần \(O(nm)\) bộ nhớ. Hai hàng cần \(O(m)\) bộ nhớ, còn thời gian vẫn là \(O(nm)\).

Có thể dùng một hàng duy nhất nếu cập nhật theo thứ tự phù hợp:

~~~text
dp = array of m entries, initialized to 0

for i = 0 to n - 1:
    for j = 0 to m - 1:
        if i == 0 and j == 0:
            dp[j] = 1
        else:
            from_top = dp[j]
            from_left = dp[j - 1] if j > 0 else 0
            dp[j] = from_top + from_left

return dp[m - 1]
~~~

Ở đây, trước khi ghi **dp[j]**, giá trị cũ của nó là trạng thái từ hàng trên; **dp[j-1]** đã được cập nhật trong hàng hiện tại. Vì vòng trong đi từ trái sang phải, hai nguồn phụ thuộc được giữ đúng.

Bộ nhớ giảm còn \(O(m)\). Đổi lại, bảng không còn chứa kết quả của mọi ô, nên không thể truy vấn tùy ý trạng thái cũ sau khi hoàn tất.

## 8. Thứ tự cập nhật quyết định tính đúng đắn khi nén bảng

Nén bảng DP có thể làm sai thuật toán nếu ghi đè một giá trị trước khi nó được sử dụng.

Ví dụ, bài toán ba lô 0/1 có \(n\) món đồ, trọng lượng \(w_i\), giá trị \(v_i\), sức chứa \(W\). Đặt:

\[
dp[c]=\text{giá trị lớn nhất đạt được với sức chứa không vượt }c.
\]

Khi xử lý món đồ \(i\), công thức là:

\[
dp_{\text{mới}}[c]
=\max(dp_{\text{cũ}}[c],
dp_{\text{cũ}}[c-w_i]+v_i).
\]

Nếu dùng một mảng một chiều, phải duyệt sức chứa theo thứ tự giảm dần:

~~~text
dp = array of W + 1 zeros

for each item (weight, value):
    for c = W down to weight:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

Duyệt giảm dần bảo đảm **dp[c - weight]** vẫn là giá trị trước khi xử lý món đồ hiện tại. Nhờ đó, mỗi món đồ chỉ được dùng tối đa một lần.

Nếu duyệt tăng dần, **dp[c - weight]** có thể đã được cập nhật bằng chính món đồ đang xét, khiến một món đồ bị dùng nhiều lần. Thứ tự tăng dần phù hợp với một biến thể khác là ba lô không giới hạn số lần dùng mỗi món.

Đây là ví dụ cho thấy tiết kiệm bộ nhớ phải đi cùng chứng minh phụ thuộc và thứ tự cập nhật.

## 9. Khi nào cần giữ toàn bộ bảng?

Không phải bài toán nào cũng có thể nén bộ nhớ xuống vài hàng. Ta có thể cần toàn bộ bảng khi:

- Cần truy vấn nhiều trạng thái sau khi tính xong.
- Cần khôi phục đường đi hoặc lựa chọn tối ưu.
- Một trạng thái tương lai phụ thuộc vào nhiều lớp trước đó.
- Các trạng thái được yêu cầu theo thứ tự không thể tái tạo nếu đã xóa.
- Cần kiểm tra, đối chiếu hoặc lưu vết kết quả trung gian.

Ví dụ, bảng LCS (Longest Common Subsequence) cho hai chuỗi dài \(n\) và \(m\) thường cần \(O(nm)\) ô để lưu độ dài tiền tố:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,& x_i=y_j,\\
\max(dp[i-1][j],dp[i][j-1]),& x_i\ne y_j.
\end{cases}
\]

Nếu chỉ cần độ dài LCS, có thể dùng hai hàng và giảm bộ nhớ xuống \(O(\min(n,m))\) bằng cách đặt chiều ngắn hơn làm số cột.

Nếu cần khôi phục một dãy con cụ thể, ta phải lưu thêm thông tin hoặc dùng một thuật toán khôi phục phù hợp. Không thể xóa bảng rồi vẫn giả định có thể lần ngược mọi quyết định như trước.

## 10. Bộ nhớ để khôi phục lời giải

Một DP có thể trả về giá trị tối ưu mà không lưu đường đi, nhưng yêu cầu khôi phục lời giải làm tăng nhu cầu bộ nhớ.

Có một số lựa chọn:

**Lưu bảng cha hoặc hướng đi:** mỗi trạng thái lưu thêm lựa chọn dẫn tới trạng thái trước đó. Bộ nhớ phụ thường cùng bậc với số trạng thái, chẳng hạn \(O(nm)\).

**Lưu toàn bộ bảng giá trị:** sau khi tính xong, lần ngược từ trạng thái cuối bằng cách so sánh các ô lân cận. Không cần bảng cha riêng trong một số bài toán, nhưng vẫn giữ bảng \(O(nm)\).

**Tính lại khi truy vết:** không giữ mọi quyết định, nhưng có thể phải tính lại các phần của DP, làm tăng thời gian.

**Chia để trị khi khôi phục:** một số thuật toán có thể khôi phục lời giải với bộ nhớ thấp hơn bằng cách tính các điểm chia trung gian. Ví dụ, biến thể Hirschberg khôi phục LCS trong \(O(nm)\) thời gian và \(O(\min(n,m))\) bộ nhớ phụ, thay vì giữ toàn bộ bảng. Cách này đổi thêm công việc tính toán để giảm bộ nhớ.

Khi phân tích, cần nêu rõ bài toán yêu cầu “giá trị tối ưu” hay “một lời giải tối ưu cụ thể”. Hai yêu cầu có thể có độ phức tạp bộ nhớ khác nhau.

## 11. Đệ quy không ghi nhớ: ngăn xếp và tổng số lời gọi

Một lỗi phổ biến là suy ra bộ nhớ ngăn xếp từ tổng số lời gọi đệ quy.

Xét Fibonacci đệ quy trực tiếp:

~~~text
FIB(n):
    if n <= 1:
        return n

    return FIB(n - 1) + FIB(n - 2)
~~~

Số lời gọi tăng theo hàm mũ, nhưng chương trình thực hiện theo chiều sâu: lời gọi **FIB(n - 1)** phải trả về trước khi lời gọi **FIB(n - 2)** của khung hiện tại được thực hiện. Độ sâu tối đa chỉ là \(O(n)\).

Do đó:

- Thời gian: hàm mũ.
- Ngăn xếp: \(O(n)\).
- Bảng nhớ: không có.

Khi thêm memoization:

- Thời gian: \(O(n)\).
- Bảng nhớ: \(O(n)\).
- Ngăn xếp: \(O(n)\).

Sự khác biệt về thời gian đến từ việc không tính lại trạng thái, còn ngăn xếp vẫn phụ thuộc cấu trúc đường đi đệ quy sâu nhất.

## 12. Độ sâu đệ quy và nguy cơ tràn ngăn xếp

Bộ nhớ ngăn xếp không chỉ là một đại lượng trong ký hiệu Big-O. Hệ điều hành và runtime thường đặt giới hạn kích thước stack. Một thuật toán có độ sâu \(O(n)\) có thể gặp stack overflow khi \(n\) đủ lớn, ngay cả khi bảng DP vẫn vừa RAM.

Cần xem xét:

- Kích thước mỗi khung lời gọi.
- Giới hạn stack của tiến trình hoặc runtime.
- Chi phí tham số truyền theo giá trị hay tham chiếu.
- Biến cục bộ có chứa mảng lớn hay không.
- Có tối ưu lời gọi đuôi (tail-call optimization) hay không.

Không nên giả định trình biên dịch hoặc runtime luôn loại bỏ khung lời gọi đuôi. Tối ưu này phụ thuộc ngôn ngữ, trình biên dịch và chế độ chạy. Nếu độ sâu có thể rất lớn, bottom-up thường dễ kiểm soát hơn.

## 13. Đồ thị phụ thuộc và lịch thực thi

Có thể mô hình hóa DP bằng một đồ thị có hướng:

- Mỗi đỉnh là một trạng thái.
- Cạnh \(u\to v\) biểu diễn trạng thái \(u\) cần kết quả của trạng thái \(v\).
- Một thứ tự tính hợp lệ phải đảm bảo trạng thái phụ thuộc đã có kết quả trước khi trạng thái hiện tại được tính.

Top-down dùng đệ quy để đi theo các cạnh phụ thuộc và bảng memo để ghi nhớ trạng thái đã hoàn tất. Bottom-up chọn trước một thứ tự topo hoặc một thứ tự vòng lặp phù hợp.

Đồ thị này giúp tách hai câu hỏi:

1. **Có bao nhiêu trạng thái cần lưu?** Đây là câu hỏi về bảng DP.
2. **Đường đi thực thi sâu nhất dài bao nhiêu?** Đây là câu hỏi về ngăn xếp trong top-down.

Một đồ thị có nhiều đỉnh nhưng đường đi dài nhất ngắn có thể cần bảng lớn nhưng stack nông. Ngược lại, một chuỗi phụ thuộc dài có thể cần stack sâu dù số trạng thái chỉ tuyến tính.

Nếu đồ thị phụ thuộc có chu trình, cần xác định đó có phải DP theo một thứ tự giảm hay không. Memoization đơn giản có thể lặp vô hạn nếu trạng thái gọi lại chính nó trước khi được đánh dấu đang xử lý. Cần phát hiện trạng thái đang thăm hoặc dùng một mô hình giải bài toán khác.

## 14. So sánh top-down và bottom-up

| Tiêu chí | Top-down + memoization | Bottom-up |
|---|---|---|
| Cách đi qua trạng thái | Theo lời gọi đệ quy | Theo vòng lặp |
| Bảng kết quả | Lưu trạng thái đã tính | Thường lưu miền trạng thái cần thiết |
| Ngăn xếp lời gọi | Có, phụ thuộc độ sâu | Thường \(O(1)\) |
| Trạng thái không tới được | Có thể không tính | Có thể vẫn cấp phát bảng cho chúng |
| Thứ tự phụ thuộc | Được điều khiển bởi lời gọi | Phải xác định thứ tự lặp hợp lệ |
| Khả năng nén bộ nhớ | Có thể, nhưng khó hơn trong nhiều bài | Thường thuận lợi cho rolling array |
| Nguy cơ stack overflow | Có nếu đệ quy sâu | Không có đệ quy DP |
| Chi phí điều phối | Gọi hàm, tra memo | Vòng lặp và truy cập bảng |

Không có cách nào luôn tốt hơn. Top-down thuận tiện khi chỉ một phần trạng thái được truy cập hoặc công thức đệ quy tự nhiên. Bottom-up phù hợp khi có thứ tự tính rõ ràng và cần kiểm soát bộ nhớ, tránh đệ quy sâu hoặc nén bảng.

## 15. Tính bộ nhớ đỉnh thay vì chỉ cộng Big-O một cách máy móc

Tổng bộ nhớ trong một chương trình có thể thay đổi theo thời gian. Ví dụ, khi xây bảng DP:

1. Đầu vào vẫn còn trong RAM.
2. Bảng DP được cấp phát.
3. Ngăn xếp đệ quy tăng khi đi sâu.
4. Bảng hoặc bộ đệm phụ được tạo khi khôi phục kết quả.
5. Một số vùng được giải phóng sau khi tính xong.

Bộ nhớ đỉnh là giá trị lớn nhất của tổng các vùng còn sống tại cùng một thời điểm:

\[
S_{\text{peak}}=\max_t S_{\text{live}}(t).
\]

Nếu đầu vào \(O(n)\), bảng \(O(nm)\), stack \(O(n+m)\), và bộ đệm đầu ra \(O(\min(n,m))\), ta có thể viết:

\[
S_{\text{peak}}=O(nm+n+m).
\]

Với \(n,m\ge1\), biểu thức này rút gọn thành \(O(nm)\), nhưng việc ghi các thành phần riêng vẫn hữu ích để tìm cách tối ưu. Nếu bảng có thể được nén xuống \(O(m)\), stack hoặc bản sao đầu vào có thể trở thành phần chi phối tiếp theo.

### 15.1. Vòng đời của vùng nhớ

Một số cách giảm bộ nhớ:

- Tái sử dụng hai mảng hàng thay vì cấp phát hàng mới ở mỗi vòng.
- Giải phóng bảng memo khi không còn cần truy vấn.
- Không giữ cả đầu vào đã chuẩn hóa và bản sao nếu có thể xử lý tại chỗ.
- Truy vết sau khi giải phóng những vùng không còn cần thiết.
- Xử lý theo khối nếu dữ liệu lớn hơn RAM.

Khi tối ưu, phải bảo đảm không giải phóng vùng dữ liệu vẫn được một trạng thái hoặc lời gọi khác tham chiếu.

## 16. Đo bộ nhớ thực nghiệm

Phân tích tiệm cận cho biết xu hướng tăng, nhưng đo thực nghiệm giúp ước lượng byte và bộ nhớ đỉnh trên môi trường cụ thể.

Một quy trình đo hữu ích:

1. Chọn kích thước đầu vào đại diện và tăng dần \(n\), \(m\).
2. Đo riêng bộ nhớ bảng DP, stack nếu công cụ hỗ trợ, và tổng RSS hoặc working set của tiến trình.
3. Chạy top-down và bottom-up với cùng dữ liệu và cùng đặc tả.
4. Ghi nhận số trạng thái thực sự được tính, không chỉ số ô được cấp phát.
5. Đo cả giai đoạn khởi tạo, tính toán và khôi phục lời giải.
6. Lặp phép đo để giảm ảnh hưởng của tiến trình nền và trạng thái cấp phát.
7. Ghi rõ ngôn ngữ, runtime, kiểu dữ liệu và giới hạn stack.

Một bảng đo có thể ghi:

| Kích thước | Số trạng thái đã tính | Bộ nhớ DP | Độ sâu stack lớn nhất | Bộ nhớ đỉnh |
|---|---:|---:|---:|---:|
| \(n_1\) | ... | ... | ... | ... |
| \(n_2\) | ... | ... | ... | ... |
| \(n_3\) | ... | ... | ... | ... |

Không nên suy ra độ phức tạp chỉ từ một lần đo. Hãy tăng kích thước và quan sát xu hướng: bảng hai chiều thường tăng gần tỷ lệ \(nm\), còn stack có thể tăng theo chiều dài đường phụ thuộc lớn nhất.

## 17. Quy trình phân tích bộ nhớ của một bài DP

Khi đánh giá một lời giải quy hoạch động, hãy thực hiện theo các bước:

1. **Liệt kê trạng thái.** Mỗi trạng thái được xác định bởi những tham số nào?
2. **Đếm miền trạng thái.** Có bao nhiêu tổ hợp chỉ số hợp lệ?
3. **Xác định cách lưu.** Mảng đặc, bảng nhiều chiều, hash map hay chỉ một vài biến?
4. **Tính bộ nhớ bảng.** Số trạng thái nhân kích thước mỗi giá trị và metadata cần thiết.
5. **Nếu dùng đệ quy, tính độ sâu.** Tìm đường phụ thuộc dài nhất hoặc một đại lượng giảm ở mỗi lời gọi.
6. **Tính kích thước khung.** Kiểm tra mỗi khung có biến cục bộ hoặc bản sao dữ liệu lớn không.
7. **Cộng bộ nhớ phụ.** Bao gồm đầu vào, kết quả, bảng cha và cấu trúc tạm.
8. **Tìm cơ hội nén.** Xác định trạng thái cũ nào không còn được dùng sau khi tính lớp mới.
9. **Kiểm tra khả năng khôi phục.** Nén bảng có làm mất thông tin cần cho lời giải cuối không?
10. **Ước lượng bộ nhớ đỉnh.** Xét các vùng còn sống đồng thời và giới hạn RAM/stack của môi trường.

## 18. Những lỗi thường gặp

- **Đồng nhất số lời gọi với bộ nhớ stack.** Stack phụ thuộc độ sâu đồng thời, không phải tổng số lời gọi.
- **Chỉ tính bảng DP.** Top-down còn có ngăn xếp và khung lời gọi.
- **Cho rằng bottom-up luôn dùng ít bộ nhớ.** Nếu giữ toàn bộ bảng, bộ nhớ vẫn tỷ lệ với số trạng thái.
- **Cho rằng memoization luôn cần bảng đặc.** Có thể dùng map thưa nếu chỉ một phần trạng thái được thăm.
- **Bỏ qua metadata của bảng băm.** Bảng thưa có thể tốn nhiều byte mỗi mục hơn mảng đặc.
- **Nén bảng mà không kiểm tra thứ tự phụ thuộc.** Có thể ghi đè trạng thái cũ trước khi dùng.
- **Không phân biệt tính giá trị và khôi phục lời giải.** Khôi phục có thể cần bảng hoặc thông tin bổ sung.
- **Giả định tail-call optimization luôn tồn tại.** Không phải runtime nào cũng tối ưu lời gọi đuôi.
- **Bỏ qua bản sao dữ liệu trong khung hàm.** Truyền hoặc sao chép mảng có thể làm bộ nhớ tăng mạnh.
- **Chỉ đo bộ nhớ sau khi kết thúc.** Bộ nhớ đỉnh có thể xuất hiện giữa quá trình tính.
- **Đếm mỗi ô là một từ cố định trong mọi mô hình.** Số nguyên lớn hoặc đối tượng động có thể cần nhiều byte thay đổi theo giá trị.
- **Quên giới hạn stack.** Một thuật toán có độ phức tạp bộ nhớ lý thuyết chấp nhận được vẫn có thể tràn stack trong runtime cụ thể.

## 19. Bài tập tự kiểm tra

1. Một DP có \(n+1\) trạng thái, mỗi trạng thái lưu một số nguyên cố định. Bảng cần bao nhiêu bộ nhớ?
2. Một top-down memoization có \(R\) trạng thái đã tính và độ sâu đệ quy lớn nhất \(D\). Bộ nhớ phụ có thể được chặn như thế nào nếu mỗi ô và mỗi khung có kích thước hằng số?
3. Vì sao Fibonacci đệ quy trực tiếp có số lời gọi hàm mũ nhưng stack chỉ cần \(O(n)\)?
4. Top-down trên lưới \(n\times m\) có thể dùng bao nhiêu bộ nhớ cho bảng và stack?
5. Nếu bottom-up LCS chỉ cần độ dài kết quả, vì sao có thể giảm từ \(O(nm)\) xuống \(O(\min(n,m))\) bộ nhớ?
6. Trong ba lô 0/1, vì sao vòng sức chứa phải duyệt giảm dần khi dùng một mảng DP?
7. Khi nào bảng băm memo có thể dùng ít bộ nhớ hơn mảng đặc?
8. Vì sao nén bảng có thể làm mất khả năng khôi phục lời giải?
9. Một hàm đệ quy có độ sâu \(O(n)\), mỗi khung giữ một mảng cục bộ \(O(n)\). Cận bộ nhớ stack đơn giản có thể lên đến bao nhiêu?
10. Bộ nhớ đỉnh khác bộ nhớ sau khi hàm kết thúc như thế nào?

**Đáp án gợi ý**

1. \(O(n)\), vì có \(n+1\) ô và mỗi ô có kích thước cố định.
2. \(O(R+D)\), gồm bảng nhớ và ngăn xếp lời gọi.
3. Các nhánh được thực thi tuần tự; tổng số lời gọi lớn nhưng chỉ một đường gọi sâu nhất tồn tại đồng thời trên stack.
4. Bảng \(O(nm)\), stack \(O(n+m)\); tổng là \(O(nm+n+m)\), thường rút gọn thành \(O(nm)\) với \(n,m\ge1\).
5. Mỗi hàng chỉ phụ thuộc hàng trước và ô bên trái của hàng hiện tại, nên chỉ cần giữ hai hàng; đặt chiều ngắn hơn làm số cột.
6. Duyệt giảm để trạng thái ở sức chứa nhỏ hơn vẫn là giá trị trước khi xét món đồ hiện tại, tránh dùng một món nhiều lần.
7. Khi chỉ một phần nhỏ miền trạng thái được truy cập; map chỉ tạo mục cho trạng thái thực sự cần tính.
8. Vì trạng thái cũ có thể là thông tin duy nhất để lần ngược các quyết định hoặc tái tạo đường đi.
9. Có thể lên đến \(O(n^2)\), vì mỗi khung giữ \(O(n)\) dữ liệu và có \(O(n)\) khung đồng thời.
10. Bộ nhớ đỉnh là mức sử dụng lớn nhất tại bất kỳ thời điểm nào; sau khi hàm kết thúc, nhiều vùng tạm hoặc stack đã được giải phóng.

## 20. Ghi nhớ

Bảng DP và ngăn xếp lời gọi là hai nguồn bộ nhớ riêng. Bảng phụ thuộc số trạng thái được lưu; stack phụ thuộc độ sâu lời gọi đang hoạt động và kích thước từng khung. Trong top-down, hai phần thường cùng tồn tại. Bottom-up loại bỏ stack đệ quy nhưng chỉ giảm bộ nhớ bảng khi ta chứng minh có thể bỏ các lớp trạng thái cũ.

Muốn phân tích chính xác, hãy đếm số trạng thái, kích thước mỗi giá trị, độ sâu đường phụ thuộc, bộ nhớ khôi phục và các vùng cùng tồn tại ở thời điểm đỉnh. Rolling array có thể giảm bộ nhớ mạnh, nhưng thứ tự cập nhật phải giữ đúng quan hệ phụ thuộc. Lựa chọn top-down hay bottom-up nên dựa trên cấu trúc trạng thái, số trạng thái thực sự cần tính, giới hạn stack và yêu cầu khôi phục lời giải.
