# Đệ quy có ghi nhớ so với tính bảng theo thứ tự phụ thuộc

Quy hoạch động giải các bài toán có những trạng thái con lặp lại bằng cách lưu kết quả đã tính để tránh giải cùng một trạng thái nhiều lần. Có hai cách tổ chức phổ biến: **đệ quy có ghi nhớ** (memoization), bắt đầu từ trạng thái cần trả lời rồi tính các trạng thái phụ thuộc khi cần; và **tính bảng** (tabulation), xác định thứ tự trước rồi tính lần lượt các trạng thái từ nhỏ đến lớn.

Hai cách có thể tính cùng một hệ trạng thái và cho cùng kết quả, nhưng khác nhau ở cách khám phá trạng thái, thứ tự thực thi, chi phí ngăn xếp và lượng bảng cần lưu. Điều quyết định tính đúng đắn của tính bảng là thứ tự phải bảo đảm mọi trạng thái phụ thuộc đã được tính trước khi dùng nó. Điều quyết định hiệu quả của memoization là mỗi trạng thái chỉ được tính một lần và các lời gọi đệ quy phải tiến đến trường hợp cơ sở.

Trong học phần phân tích thuật toán, so sánh hai cách này giúp ta hiểu quan hệ giữa cấu trúc đệ quy, đồ thị phụ thuộc, thời gian và bộ nhớ. Việc chọn cách triển khai cần dựa trên số trạng thái thực sự cần đến, cấu trúc phụ thuộc và giới hạn ngăn xếp hoặc bộ nhớ của hệ thống.

## 1. Mô hình trạng thái của quy hoạch động

Một bài toán quy hoạch động thường được mô tả bằng các thành phần:

- **Trạng thái:** một cấu hình con đủ thông tin để xác định bài toán nhỏ hơn cần giải.
- **Giá trị trạng thái:** kết quả cần tính cho cấu hình đó, chẳng hạn chi phí nhỏ nhất, số cách hoặc độ dài lớn nhất.
- **Quan hệ chuyển:** công thức tính trạng thái hiện tại từ một hay nhiều trạng thái khác.
- **Trường hợp cơ sở:** trạng thái có kết quả biết trước và không cần chuyển tiếp.
- **Thứ tự phụ thuộc:** quan hệ cho biết trạng thái nào phải được giải trước trạng thái nào.

Ví dụ, với dãy Fibonacci:

\[
F(0)=0,\qquad F(1)=1,
\]

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge 2.
\]

Trạng thái là chỉ số `n`, giá trị trạng thái là `F(n)`, hai trạng thái phụ thuộc là `n-1` và `n-2`, còn `0` và `1` là các trường hợp cơ sở.

Một công thức chuyển chỉ cho biết cách tính giá trị. Để triển khai đúng, ta còn phải bảo đảm các trạng thái ở vế phải đã có kết quả trước khi thực hiện phép tính.

## 2. Đồ thị phụ thuộc giữa các trạng thái

Có thể biểu diễn các trạng thái thành một đồ thị có hướng:

- Mỗi đỉnh đại diện cho một trạng thái.
- Có cạnh `u → v` nếu trạng thái `v` cần giá trị của trạng thái `u` để tính.
- Vì cạnh đi từ trạng thái phụ thuộc đến trạng thái cần nó, một thứ tự topo của đồ thị sẽ đặt mọi trạng thái phụ thuộc trước trạng thái sử dụng nó.

Với Fibonacci, các cạnh cần thiết gồm:

```mermaid
flowchart LR
    F0[F(0)] --> F2[F(2)]
    F1[F(1)] --> F2
    F1 --> F3[F(3)]
    F2 --> F3
    F2 --> F4[F(4)]
    F3 --> F4
    F3 --> F5[F(5)]
    F4 --> F5
```

Một thứ tự hợp lệ là `F(0), F(1), F(2), F(3), F(4), F(5)`. Khi đó, mỗi giá trị được tính sau các giá trị mà nó cần.

Trong nhiều bài toán, đồ thị phụ thuộc là một DAG (Directed Acyclic Graph – đồ thị có hướng không chu trình). Điều này thường xảy ra khi mỗi chuyển tiếp làm giảm một thước đo như kích thước tiền tố, số phần tử chưa xử lý hoặc tổng các chỉ số. Nếu có chu trình phụ thuộc, công thức đệ quy thông thường không còn bảo đảm tiến đến trường hợp cơ sở; bài toán có thể cần thuật toán điểm cố định, thuật toán đường đi hoặc một mô hình khác.

## 3. Đệ quy có ghi nhớ (Memoization)

Memoization dùng cách viết đệ quy tự nhiên của quan hệ chuyển. Khi một trạng thái được yêu cầu:

1. Kiểm tra xem trạng thái đó đã có kết quả được lưu chưa.
2. Nếu đã có, trả kết quả ngay.
3. Nếu chưa có, giải các trạng thái phụ thuộc bằng lời gọi đệ quy.
4. Lưu kết quả của trạng thái hiện tại rồi trả về.

### Ví dụ Fibonacci có ghi nhớ

```text
memo = array of n + 1 entries, initially UNKNOWN

fib(n):
    if n <= 1:
        return n

    if memo[n] is not UNKNOWN:
        return memo[n]

    memo[n] = fib(n - 1) + fib(n - 2)
    return memo[n]
```

Lời gọi `fib(n)` chỉ mở rộng các trạng thái cần để tính `F(n)`. Khi `fib(k)` đã được tính, mọi lần gọi sau với cùng `k` dùng lại kết quả đã lưu.

Nếu tính `F(n)` với `n` không âm, các trạng thái `0, 1, ..., n` đều được truy cập. Mỗi trạng thái được tính tối đa một lần và mỗi trạng thái có không quá hai chuyển tiếp. Vì vậy:

\[
T(n)=O(n).
\]

Bảng `memo` cần `O(n)` ô. Độ sâu ngăn xếp đệ quy tối đa là `O(n)`, nên tổng bộ nhớ phụ trợ vẫn là `O(n)`.

### Memoization chỉ tính trạng thái được yêu cầu

Ưu điểm nổi bật của memoization là có thể tránh tính các trạng thái không cần thiết. Nếu một bài toán có một miền trạng thái lớn nhưng trạng thái gốc chỉ phụ thuộc vào một phần nhỏ của miền đó, cách tiếp cận từ trên xuống có thể tiết kiệm thời gian.

Ví dụ, một bài toán tối ưu trên đồ thị có thể định nghĩa trạng thái cho mọi cặp đỉnh và mọi tập con, nhưng truy vấn cụ thể chỉ chạm đến một phần của chúng. Memoization chỉ mở rộng các trạng thái có thể đi tới từ trạng thái gốc.

Tuy nhiên, lợi ích này phụ thuộc cách lưu memo. Nếu cấp phát một mảng dày cho toàn bộ miền trạng thái ngay từ đầu, bộ nhớ vẫn tỷ lệ với toàn bộ miền dù chỉ một phần trạng thái được tính. Dùng bảng băm hoặc cấu trúc thưa có thể lưu riêng những trạng thái đã chạm tới, đổi lại có overhead tra cứu và metadata.

## 4. Tính bảng (Tabulation)

Tabulation thường dùng cách tiếp cận từ dưới lên. Ta khởi tạo các trường hợp cơ sở, sau đó lặp qua các trạng thái theo một thứ tự sao cho mọi trạng thái phụ thuộc đã được tính trước.

### Ví dụ Fibonacci bằng bảng

```text
fib(n):
    if n <= 1:
        return n

    dp[0] = 0
    dp[1] = 1

    for i from 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
```

Vòng lặp đi theo thứ tự tăng của `i`. Khi tính `dp[i]`, hai giá trị `dp[i-1]` và `dp[i-2]` đã có sẵn. Mỗi trạng thái được tính một lần, nên thời gian là `O(n)` và bảng cần `O(n)` bộ nhớ.

Nếu chỉ cần giá trị Fibonacci cuối cùng, ta không cần giữ toàn bộ bảng:

```text
fib(n):
    if n <= 1:
        return n

    prev2 = 0
    prev1 = 1

    for i from 2 to n:
        current = prev1 + prev2
        prev2 = prev1
        prev1 = current

    return prev1
```

Phiên bản này vẫn có thời gian `O(n)` nhưng chỉ dùng `O(1)` bộ nhớ phụ trợ theo mô hình từ máy. Ta giữ hai trạng thái gần nhất vì không có bước tương lai nào cần các giá trị cũ hơn.

Các cận `O(n)` thời gian và `O(n)` ô nhớ ở trên đếm số phép cộng và số ô theo mô hình mà phép toán số nguyên vừa một từ được xem là `O(1)`. Nếu tính Fibonacci chính xác với số nguyên độ dài tùy ý, `F(i)` có `Θ(i)` bit. Dùng phép cộng số lớn tuyến tính theo số bit, tổng thời gian của `n` phép cộng là `Θ(n²)` bit thao tác. Bảng lưu toàn bộ `F(0),...,F(n)` cần `Θ(n²)` bit cho payload; cách chỉ giữ hai số gần nhất cần `Θ(n)` bit. Vì vậy, phải nêu mô hình chi phí khi báo cáo độ phức tạp của ví dụ.

## 5. Thứ tự tính bảng phải tuân theo phụ thuộc

Không phải cứ duyệt chỉ số tăng dần là đúng. Thứ tự phải xuất phát từ quan hệ chuyển.

Giả sử trạng thái `dp[i][j]` phụ thuộc vào:

\[
dp[i-1][j],\quad dp[i][j-1],\quad dp[i-1][j-1].
\]

Ta có thể duyệt `i` tăng dần, và với mỗi `i`, duyệt `j` tăng dần. Khi tính `dp[i][j]`:

- `dp[i-1][j]` nằm ở hàng trước, đã tính xong.
- `dp[i][j-1]` nằm bên trái trong hàng hiện tại, đã tính ở vòng lặp trước.
- `dp[i-1][j-1]` nằm ở hàng và cột trước, cũng đã tính.

Nếu đảo thứ tự vòng lặp mà một phụ thuộc chưa được tính, thuật toán có thể đọc giá trị chưa khởi tạo hoặc dùng một giá trị sai. Kết quả có thể sai dù công thức chuyển hoàn toàn đúng.

### Thứ tự topo tổng quát

Với một đồ thị phụ thuộc DAG, ta có thể tìm thứ tự topo bằng Kahn hoặc DFS. Sau đó tính giá trị của từng đỉnh theo thứ tự đó. Nếu mỗi trạng thái có chi phí chuyển tiếp hằng số hoặc tổng số cạnh là `E`, việc xử lý toàn bộ đồ thị tốn `O(V+E)` thời gian, chưa kể chi phí riêng của mỗi phép chuyển.

Trong quy hoạch động, thường không cần xây đồ thị tường minh. Ta dùng một thước đo giảm nghiêm ngặt để suy ra thứ tự hợp lệ: độ dài tiền tố, số vật đã xét, tổng chỉ số hoặc kích thước tập con. Khi thứ tự tự nhiên không rõ, đồ thị phụ thuộc giúp kiểm tra và tổ chức việc tính toán.

## 6. Ví dụ: dãy con chung dài nhất (LCS)

Cho hai chuỗi `X` có độ dài `m` và `Y` có độ dài `n`. Bài toán LCS tìm độ dài dãy con chung dài nhất của hai chuỗi, trong đó các ký tự được giữ nguyên thứ tự nhưng không nhất thiết liên tiếp.

Đặt `dp[i][j]` là độ dài LCS của hai tiền tố `X[0..i-1]` và `Y[0..j-1]`.

Trường hợp cơ sở:

\[
dp[0][j]=0,\qquad dp[i][0]=0.
\]

Quan hệ chuyển:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1, & X[i-1]=Y[j-1],\\
\max(dp[i-1][j],dp[i][j-1]), & X[i-1]\ne Y[j-1].
\end{cases}
\]

### Memoization cho LCS

```text
memo = matrix of (m + 1) by (n + 1), initially UNKNOWN

lcs(i, j):
    if i == 0 or j == 0:
        return 0

    if memo[i][j] is not UNKNOWN:
        return memo[i][j]

    if X[i - 1] == Y[j - 1]:
        memo[i][j] = 1 + lcs(i - 1, j - 1)
    else:
        memo[i][j] = max(
            lcs(i - 1, j),
            lcs(i, j - 1)
        )

    return memo[i][j]
```

Từ trạng thái `lcs(m,n)`, các lời gọi đệ quy đi về những tiền tố ngắn hơn. Memoization lưu kết quả mỗi cặp `(i,j)` đã thăm, nên mỗi trạng thái được tính tối đa một lần.

### Tabulation cho LCS

```text
lcsLength(X, Y):
    m = length(X)
    n = length(Y)
    dp = matrix of (m + 1) by (n + 1), filled with 0

    for i from 1 to m:
        for j from 1 to n:
            if X[i - 1] == Y[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    return dp[m][n]
```

Thứ tự `i` tăng và `j` tăng bảo đảm ba phụ thuộc đã được tính. Có `(m+1)(n+1)` trạng thái, mỗi trạng thái làm lượng công việc hằng số, nên:

\[
T(m,n)=O(mn),\qquad S(m,n)=O(mn).
\]

Trong trường hợp xấu nhất, memoization cũng có thể thăm `Θ(mn)` trạng thái, do đó có cùng bậc thời gian. Độ sâu ngăn xếp của lời gọi LCS tối đa là `O(m+n)` vì mỗi bước làm giảm ít nhất một chỉ số.

Nếu chỉ cần độ dài LCS, có thể lưu hai hàng liên tiếp và giảm bộ nhớ bảng xuống `O(min(m,n))`. Nếu cần khôi phục chính dãy con, phải giữ thêm thông tin đường đi hoặc dùng một thuật toán khôi phục phù hợp; tối ưu bộ nhớ cho giá trị không tự động cung cấp đủ thông tin để dựng lại lời giải.

## 7. So sánh số trạng thái được tính

Gọi:

- `V` là tổng số trạng thái trong miền DP đã xác định.
- `E` là tổng số quan hệ phụ thuộc hoặc chuyển tiếp được xét nếu tính toàn bộ miền.
- `V_r` và `E_r` là số trạng thái và cạnh thực sự được memoization chạm tới từ trạng thái gốc.

Nếu chi phí xử lý mỗi trạng thái và mỗi cạnh là hằng số:

\[
T_{\text{memo}}=O(V_r+E_r),
\]

trong khi tabulation toàn bộ miền thường có:

\[
T_{\text{tab}}=O(V+E).
\]

Nếu mọi trạng thái đều cần để trả lời, `V_r` và `E_r` có thể cùng bậc với `V` và `E`, nên hai cách thường có cùng độ phức tạp tiệm cận. Nếu chỉ một phần nhỏ miền trạng thái có thể đạt tới, memoization có thể tránh công việc không cần thiết.

Đây là mô hình đếm trạng thái và chuyển tiếp. Nếu mỗi phép chuyển có chi phí phụ thuộc kích thước dữ liệu, chẳng hạn so sánh chuỗi dài hoặc cộng số nguyên lớn, cần nhân số lần chuyển với chi phí thực hiện tương ứng.

## 8. So sánh bộ nhớ và chi phí thực thi

| Tiêu chí | Đệ quy có ghi nhớ | Tính bảng |
| --- | --- | --- |
| Hướng tiếp cận | Từ trạng thái yêu cầu đi xuống các phụ thuộc | Tính các phụ thuộc trước rồi đi lên |
| Thứ tự | Do luồng lời gọi đệ quy tạo ra | Do vòng lặp hoặc thứ tự topo xác định |
| Trạng thái không cần đến | Có thể không tính | Thường vẫn tính nếu duyệt toàn bảng |
| Lưu kết quả | Memo hoặc cache | Bảng DP |
| Ngăn xếp lời gọi | Có thể cần đến độ sâu đệ quy | Không cần ngăn xếp đệ quy |
| Overhead | Tra cứu cache và gọi hàm | Vòng lặp và truy cập bảng |
| Rủi ro chính | Đệ quy quá sâu, thiếu cache hoặc chu trình | Thứ tự duyệt sai, đọc trạng thái chưa tính |
| Tối ưu bộ nhớ | Lưu thưa các trạng thái đã thăm | Có thể giữ một phần bảng nếu phụ thuộc cho phép |

Memoization thường dễ viết gần với định nghĩa toán học và hữu ích khi miền trạng thái thưa. Tabulation thường tránh overhead lời gọi hàm, dễ kiểm soát thứ tự và có thể tối ưu bộ nhớ bằng cách chỉ giữ các lớp trạng thái cần thiết.

Tuy nhiên, không có kết luận rằng một cách luôn nhanh hơn. Kết quả thực tế còn phụ thuộc số trạng thái được thăm, cách tổ chức cache, bộ cấp phát, tính cục bộ bộ nhớ, độ sâu đệ quy và trình biên dịch.

## 9. Tối ưu không gian phụ thuộc vào thứ tự cập nhật

Khi một trạng thái chỉ cần một vài lớp trước đó, ta có thể ghi đè bảng cũ. Nhưng thứ tự cập nhật trở nên đặc biệt quan trọng vì giá trị vừa ghi có thể bị dùng lại trong cùng lượt.

### Ví dụ: bài toán ba lô 0/1

Có `n` vật, vật `i` có trọng lượng `wᵢ` và giá trị `vᵢ`. Với sức chứa `W`, đặt `dp[c]` là giá trị lớn nhất có thể đạt được với sức chứa `c` sau khi xét một số vật.

Khi xử lý một vật, công thức một chiều là:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i).
\]

Để mỗi vật chỉ được dùng tối đa một lần, duyệt sức chứa giảm dần:

```text
for each item i:
    for c from W down to w[i]:
        dp[c] = max(dp[c], dp[c - w[i]] + v[i])
```

Khi `c` giảm dần, `dp[c-wᵢ]` vẫn là giá trị từ lượt vật trước, chưa bị cập nhật bởi chính vật `i`. Nếu duyệt `c` tăng dần, giá trị mới có thể được dùng lại ở ô lớn hơn trong cùng lượt, dẫn đến một vật được chọn nhiều lần. Khi đó, thuật toán giải một biến thể ba lô không giới hạn số lần dùng vật, không còn là bài toán 0/1.

Ví dụ này cho thấy tối ưu không gian bằng cách ghi đè bảng phải giữ đúng thứ tự phụ thuộc và ý nghĩa của từng lớp DP.

## 10. Khi nào nên chọn memoization?

Memoization thường là lựa chọn tốt khi:

- Trạng thái gốc chỉ phụ thuộc vào một phần nhỏ của miền trạng thái.
- Quan hệ chuyển được diễn đạt tự nhiên bằng đệ quy.
- Độ sâu đệ quy được giới hạn an toàn.
- Không cần tính trước mọi trạng thái để phục vụ nhiều truy vấn khác nhau.
- Muốn triển khai nhanh từ định nghĩa toán học rồi đo số trạng thái thực sự được thăm.

Ví dụ, trong tìm kiếm trên không gian trạng thái, một truy vấn có thể chỉ thăm một phần nhỏ của đồ thị. Lưu cache theo trạng thái giúp tránh giải lại các trạng thái đã gặp trong nhiều nhánh.

Memoization cần quản lý trạng thái chưa tính, đang tính và đã tính nếu đồ thị phụ thuộc có nguy cơ chứa chu trình. Với DP có thứ tự giảm nghiêm ngặt, trạng thái đang tính không thể quay lại chính nó qua một đường phụ thuộc; nếu có chu trình, cần phân tích riêng thay vì giả định cache thông thường sẽ giải quyết được.

## 11. Khi nào nên chọn tabulation?

Tabulation thường phù hợp khi:

- Cần hầu hết hoặc toàn bộ trạng thái trong một miền có cấu trúc rõ.
- Có thứ tự tính toán tự nhiên, chẳng hạn độ dài tiền tố hoặc kích thước tập con tăng dần.
- Muốn tránh ngăn xếp đệ quy hoặc độ sâu đệ quy lớn.
- Muốn tối ưu bộ nhớ bằng cách giữ lại một vài hàng, cột hoặc lớp trạng thái.
- Cần tính nhiều truy vấn trên cùng một bảng đã xây dựng.

Tabulation cũng hữu ích khi có thể sắp xếp các trạng thái theo thứ tự topo. Nếu đồ thị phụ thuộc thưa và được biểu diễn tường minh, có thể dùng thuật toán topo để tạo thứ tự, sau đó tính các trạng thái theo thứ tự đó.

## 12. Tính đúng đắn: cùng quan hệ chuyển, khác thứ tự thực thi

Để chứng minh một lời giải DP đúng, ta thường dùng quy nạp theo thứ tự phụ thuộc:

1. **Cơ sở:** các trạng thái cơ sở được gán đúng giá trị.
2. **Bước quy nạp:** giả sử các trạng thái phụ thuộc đã có giá trị đúng; chứng minh quan hệ chuyển tạo ra giá trị đúng cho trạng thái hiện tại.
3. **Bao phủ:** chứng minh trạng thái cần trả lời được tính, trực tiếp hoặc thông qua chuỗi phụ thuộc.

Với memoization, lập luận quy nạp đi theo thứ tự hoàn tất các lời gọi: một trạng thái chỉ được lưu sau khi các phụ thuộc đã trả kết quả. Với tabulation, thứ tự topo bảo đảm các phụ thuộc được tính trước trạng thái hiện tại.

Hai cách dùng cùng quan hệ chuyển và cùng trường hợp cơ sở sẽ cho cùng giá trị nếu chúng tính đúng các trạng thái cần thiết. Khác biệt nằm ở cách chọn trạng thái tiếp theo để tính.

## 13. Chu trình phụ thuộc và điều kiện dừng

Memoization không tự động giải được mọi hệ thức có vòng lặp phụ thuộc. Ví dụ, nếu `A` cần `B`, đồng thời `B` lại cần `A`, lời gọi đệ quy có thể quay lại trạng thái đang tính trước khi có kết quả để lưu. Một cache chỉ đánh dấu “đã hoàn tất” sẽ không ngăn được vòng lặp này.

Trong DP thông thường, ta xác định một đại lượng thứ tự hoặc hạng `rank(s)` sao cho mọi chuyển tiếp từ trạng thái `s` đến trạng thái phụ thuộc `s'` đều làm giảm hạng:

\[
rank(s')<rank(s).
\]

Vì hạng giảm và miền trạng thái có đáy, quá trình cuối cùng đến trạng thái cơ sở. Điều kiện này cũng chứng minh đồ thị phụ thuộc không có chu trình.

Nếu bài toán có chu trình tự nhiên, chẳng hạn đường đi ngắn nhất trên đồ thị có cạnh trọng số không âm hoặc hệ phương trình trạng thái, cần dùng thuật toán phù hợp như Dijkstra, Bellman–Ford, thuật toán điểm cố định hoặc phương pháp chuyên biệt. Không thể áp dụng tabulation theo một thứ tự topo nếu đồ thị phụ thuộc có chu trình.

## 14. Quy trình lựa chọn và triển khai

Khi thiết kế một lời giải quy hoạch động, hãy làm theo trình tự:

1. Định nghĩa trạng thái và giá trị cần tính.
2. Viết trường hợp cơ sở và quan hệ chuyển.
3. Liệt kê các trạng thái phụ thuộc của mỗi trạng thái.
4. Tìm thước đo giảm nghiêm ngặt hoặc dựng đồ thị phụ thuộc để kiểm tra chu trình.
5. Ước lượng tổng số trạng thái và số chuyển tiếp.
6. Ước lượng phần trạng thái có thể đạt tới từ truy vấn gốc.
7. Chọn memoization nếu muốn khám phá theo nhu cầu; chọn tabulation nếu có thứ tự tính ổn định và cần phần lớn bảng.
8. Kiểm tra độ sâu đệ quy, bộ nhớ cache, thứ tự vòng lặp và khả năng ghi đè trạng thái.
9. Chứng minh cơ sở, bước quy nạp và việc bao phủ trạng thái đích.
10. Phân tích thời gian và bộ nhớ theo số trạng thái, số chuyển tiếp và chi phí mỗi chuyển.

```mermaid
flowchart TD
    A[Định nghĩa trạng thái và quan hệ chuyển] --> B[Xác định các phụ thuộc]
    B --> C{Đồ thị phụ thuộc có chu trình?}
    C -->|Có| D[Xem xét thuật toán điểm cố định hoặc công cụ khác]
    C -->|Không| E[Ước lượng miền trạng thái]
    E --> F{Chỉ cần một phần nhỏ trạng thái?}
    F -->|Có| G[Memoization từ trạng thái gốc]
    F -->|Không| H[Tabulation theo thứ tự topo]
    G --> I[Kiểm tra cache và độ sâu đệ quy]
    H --> J[Kiểm tra thứ tự vòng lặp và cập nhật]
    I --> K[Chứng minh và phân tích chi phí]
    J --> K
    D --> K
```

## 15. Những lỗi thường gặp

- **Chỉ thêm cache nhưng không xác định trạng thái:** nếu khóa memo không chứa đủ thông tin ảnh hưởng kết quả, hai bài toán khác nhau có thể bị gộp nhầm.
- **Không lưu kết quả sau khi tính:** cùng một trạng thái có thể bị giải lại nhiều lần, khiến thời gian tăng theo cấp số nhân.
- **Dùng tabulation sai thứ tự:** một trạng thái có thể đọc phụ thuộc chưa được tính hoặc giá trị đã bị ghi đè.
- **Giả định memoization luôn dùng ít bộ nhớ:** bảng memo dày có thể chiếm toàn bộ miền trạng thái, kể cả phần không được thăm.
- **Bỏ qua ngăn xếp đệ quy:** memoization vẫn cần các khung lời gọi; độ sâu lớn có thể gây tràn ngăn xếp.
- **Đếm số trạng thái nhưng quên số chuyển tiếp:** một trạng thái có thể xét nhiều lựa chọn; thời gian phụ thuộc cả số chuyển tiếp.
- **Tối ưu bộ nhớ nhưng đổi nghĩa DP:** duyệt tăng thay vì giảm trong ba lô 0/1 có thể cho phép dùng lại một vật.
- **Dùng cache để xử lý chu trình mà không có trạng thái đang tính:** chu trình phụ thuộc có thể gây gọi lặp vô hạn.
- **So sánh hai cách chỉ bằng ký hiệu tiệm cận:** overhead hàm, cache, cấp phát và tính cục bộ bộ nhớ có thể làm thời gian thực tế khác nhau.

## 16. Danh sách kiểm tra

Trước khi chọn memoization hoặc tabulation, hãy tự hỏi:

- Trạng thái đã chứa đủ thông tin để xác định bài toán con chưa?
- Trường hợp cơ sở và quan hệ chuyển có đầy đủ không?
- Mỗi trạng thái phụ thuộc vào những trạng thái nào?
- Có một thước đo giảm nghiêm ngặt bảo đảm kết thúc không?
- Đồ thị phụ thuộc có phải DAG không?
- Có cần tính toàn bộ miền trạng thái hay chỉ phần đạt tới từ trạng thái gốc?
- Memoization có lưu được trạng thái thưa hay phải cấp phát bảng dày?
- Độ sâu đệ quy có vượt giới hạn ngăn xếp không?
- Thứ tự tabulation có đặt mọi phụ thuộc trước trạng thái sử dụng nó không?
- Nếu ghi đè bảng để tiết kiệm bộ nhớ, thứ tự cập nhật có giữ nguyên ngữ nghĩa không?
- Đã tính cả số trạng thái, số chuyển tiếp và chi phí của từng chuyển tiếp chưa?

Memoization và tabulation là hai cách thực thi cùng một mô hình phụ thuộc của quy hoạch động. Memoization khám phá trạng thái theo nhu cầu và lưu kết quả khi lời gọi hoàn tất; tabulation tính trạng thái theo thứ tự topo để mọi phụ thuộc đã sẵn sàng. Khi hiểu rõ đồ thị phụ thuộc, số trạng thái cần đến và thứ tự cập nhật, ta có thể chọn cách triển khai phù hợp mà vẫn bảo đảm tính đúng đắn và phân tích chính xác thời gian, bộ nhớ.
