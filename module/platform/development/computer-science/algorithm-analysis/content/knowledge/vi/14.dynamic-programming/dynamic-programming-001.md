# Không gian trạng thái và ý nghĩa của một trạng thái

Quy hoạch động (Dynamic Programming, DP) giải một bài toán bằng cách chia nó thành các bài toán con, lưu kết quả của những bài toán con đã giải và tái sử dụng khi cần. Để làm được điều đó, ta phải xác định **trạng thái**: một mô tả đủ chính xác về bài toán con đang được xét. Tập hợp tất cả trạng thái hợp lệ tạo thành **không gian trạng thái**.

Thiết kế trạng thái là bước quan trọng nhất khi xây dựng lời giải quy hoạch động. Nếu trạng thái thiếu thông tin, ta có thể gộp hai tình huống thực chất khác nhau và tạo ra công thức chuyển sai. Nếu trạng thái chứa quá nhiều thông tin, số trạng thái có thể tăng mạnh, khiến thời gian và bộ nhớ vượt quá khả năng cho phép.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc xác định đúng trạng thái giúp phân tích số lượng bài toán con, số chuyển tiếp và lượng bộ nhớ cần lưu. Bài học này tập trung vào ý nghĩa của một trạng thái, cách mô tả không gian trạng thái và cách kiểm tra xem một thiết kế trạng thái có đủ thông tin để giải bài toán hay không.

## 1. Trạng thái trong quy hoạch động là gì?

Một trạng thái là một mô tả có cấu trúc của một bài toán con hoặc một tình huống trung gian. Nó thường được biểu diễn bằng một hay nhiều biến chỉ số, tài nguyên hoặc đặc điểm của quá trình đã thực hiện.

Ví dụ:

- \(dp[i]\): kết quả tối ưu khi chỉ xét \(i\) phần tử đầu tiên.
- \(dp[i][w]\): kết quả tối ưu khi xét \(i\) món đồ với giới hạn sức chứa \(w\).
- \(dp[i][j]\): kết quả khi xét hai tiền tố có độ dài \(i\) và \(j\).
- \(dp[v]\): chi phí tốt nhất để đến đỉnh \(v\), nếu thông tin hiện tại của bài toán chỉ cần được xác định bằng đỉnh đó.
- \(dp[mask]\): kết quả cho tập phần tử đã được chọn, biểu diễn bằng bitmask.

Một trạng thái không chỉ là tên một ô trong mảng. Nó phải có **ý nghĩa toán học rõ ràng**. Chẳng hạn, khi viết \(dp[i][w]\), cần nói chính xác đó là giá trị lớn nhất với sức chứa đúng bằng \(w\), sức chứa không vượt quá \(w\), hay một đại lượng khác.

Nếu không định nghĩa ý nghĩa, ta không thể biết công thức chuyển nào đúng, trạng thái nào là cơ sở và trạng thái nào chứa đáp án cuối cùng.

### Trạng thái và giá trị của trạng thái

Cần phân biệt ba khái niệm:

- **Trạng thái:** mô tả bài toán con, ví dụ cặp \((i,w)\).
- **Giá trị trạng thái:** kết quả được tính cho bài toán con đó, ví dụ \(dp[i][w]=17\).
- **Không gian trạng thái:** tập hợp tất cả các trạng thái có thể xuất hiện, ví dụ \(\{(i,w)\mid 0\leq i\leq n,\ 0\leq w\leq W\}\).

Trạng thái xác định câu hỏi cần trả lời; giá trị trạng thái là câu trả lời cho câu hỏi đó.

## 2. Không gian trạng thái là tập hợp những gì?

Không gian trạng thái là tập hợp các mô tả bài toán con mà thuật toán có thể cần giải. Có thể ký hiệu tập đó là \(S\).

Ví dụ, nếu trạng thái được biểu diễn bằng \(dp[i]\) với \(0\leq i\leq n\), thì:

\[
S=\{0,1,2,\ldots,n\}
\]

và số trạng thái là:

\[
|S|=n+1
\]

Nếu trạng thái có hai chỉ số \(i,w\), với \(0\leq i\leq n\) và \(0\leq w\leq W\), thì:

\[
S=\{(i,w)\mid 0\leq i\leq n,\ 0\leq w\leq W\}
\]

Số trạng thái tối đa là:

\[
|S|=(n+1)(W+1)
\]

Không gian trạng thái có thể là một tập con của tích các miền chỉ số. Không phải mọi tổ hợp chỉ số đều nhất thiết hợp lệ hoặc có thể đạt tới.

### Một trạng thái có thể được biểu diễn bằng nhiều thành phần

Tùy bài toán, trạng thái có thể chứa:

- Vị trí hiện tại trong dãy hoặc chuỗi.
- Số lượng phần tử đã xét.
- Tài nguyên còn lại như sức chứa, thời gian hoặc ngân sách.
- Quyết định gần nhất, nếu nó ảnh hưởng đến các quyết định tiếp theo.
- Tập phần tử đã chọn, thường biểu diễn bằng bitmask.
- Số bước, số cạnh hoặc số lần chuyển đã sử dụng.
- Một đặc điểm của cấu hình hiện tại, chẳng hạn trạng thái của một tập con.

Không phải cứ có nhiều dữ liệu trong quá trình chạy thì tất cả đều phải đưa vào trạng thái. Chỉ những thông tin cần thiết để xác định bài toán con và các lựa chọn tương lai mới nên được giữ lại.

## 3. Ý nghĩa trạng thái phải đủ để quyết định phần còn lại

Một trạng thái tốt lưu lại đủ thông tin để tính phần còn lại của bài toán mà không cần biết toàn bộ lịch sử đã dẫn đến trạng thái đó.

Có thể hiểu bằng nguyên tắc sau:

> Nếu hai cách đi đến cùng một trạng thái có cùng những thông tin được lưu, thì phần bài toán còn lại phải có cùng tập lựa chọn và cùng cách tính chi phí hoặc giá trị tương lai.

Đây là tính **đủ thông tin** của trạng thái. Nó tương tự nguyên tắc Markov: tương lai được mô tả bằng trạng thái hiện tại, không cần khôi phục toàn bộ quá khứ.

Ví dụ, khi tính đường đi ngắn nhất trong đồ thị không phụ thuộc thời gian, trạng thái chỉ là đỉnh hiện tại có thể đủ nếu chi phí tương lai chỉ phụ thuộc vào đỉnh đó. Nhưng nếu chi phí của cạnh tiếp theo phụ thuộc vào cạnh vừa đi qua, chỉ lưu đỉnh có thể không đủ; trạng thái cần bổ sung thông tin về cạnh trước hoặc hướng di chuyển.

### Ví dụ: chọn phần tử không kề nhau

Cho dãy \(a_1,a_2,\ldots,a_n\). Cần chọn một tập phần tử sao cho không có hai phần tử được chọn ở vị trí liên tiếp, đồng thời tổng giá trị lớn nhất.

Đặt:

\[
dp[i]=\text{tổng lớn nhất có thể đạt được khi xét }i\text{ phần tử đầu}
\]

Khi xét phần tử thứ \(i\), ta có hai lựa chọn:

1. Không chọn \(a_i\): kết quả tốt nhất là \(dp[i-1]\).
2. Chọn \(a_i\): không được chọn \(a_{i-1}\), nên kết quả tốt nhất là \(dp[i-2]+a_i\).

Công thức:

\[
dp[i]=\max(dp[i-1],dp[i-2]+a_i)
\]

Trạng thái \(i\) đủ thông tin vì mọi quyết định trước đó đã được tóm tắt thành giá trị tối ưu của tiền tố. Ta không cần lưu toàn bộ danh sách phần tử đã chọn để tính giá trị tối ưu.

Điều kiện cơ sở có thể là:

\[
dp[0]=0,\qquad dp[1]=\max(0,a_1)
\]

Nếu mọi \(a_i\) đều không âm, \(dp[1]=a_1\). Nếu có thể có giá trị âm và cho phép không chọn phần tử nào, công thức dùng \(\max(0,a_1)\) phù hợp hơn.

## 4. Thiết kế trạng thái cho bài toán ba lô 0/1

Cho \(n\) món đồ. Món thứ \(i\) có trọng lượng dương \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa tối đa \(W\). Mỗi món chỉ được chọn một lần. Mục tiêu là tối đa hóa tổng giá trị mà không vượt quá sức chứa.

Một thiết kế trạng thái phổ biến:

\[
dp[i][w]=
\text{giá trị lớn nhất có thể đạt được khi xét }i\text{ món đầu,}
\]
\[
\text{với tổng trọng lượng không vượt quá }w
\]

Ý nghĩa này nói rõ hai thông tin:

- \(i\): phạm vi món đồ đã được phép xét.
- \(w\): giới hạn trọng lượng dành cho các món đó.

Không gian trạng thái:

\[
S=\{(i,w)\mid 0\leq i\leq n,\ 0\leq w\leq W\}
\]

Số trạng thái tối đa là \((n+1)(W+1)\).

### Công thức chuyển

Khi xét món thứ \(i\), có hai khả năng:

- Bỏ món \(i\): giữ kết quả \(dp[i-1][w]\).
- Chọn món \(i\), nếu \(w_i\leq w\): cộng giá trị \(v_i\) với kết quả của \(i-1\) món trước trong sức chứa còn lại \(w-w_i\).

Do đó:

\[
dp[i][w]=
\begin{cases}
dp[i-1][w], & w_i>w\\
\max(dp[i-1][w],\ v_i+dp[i-1][w-w_i]), & w_i\leq w
\end{cases}
\]

Điều kiện cơ sở:

\[
dp[0][w]=0,\qquad dp[i][0]=0
\]

Đáp án là:

\[
dp[n][W]
\]

### Mã giả

~~~python
def knapsack_01(weights, values, capacity):
    n = len(weights)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        wi = weights[i - 1]
        vi = values[i - 1]

        for w in range(capacity + 1):
            dp[i][w] = dp[i - 1][w]

            if wi <= w:
                dp[i][w] = max(
                    dp[i][w],
                    vi + dp[i - 1][w - wi]
                )

    return dp[n][capacity]
~~~

Đoạn mã dùng chỉ số Python bắt đầu từ 0, vì vậy món thứ \(i\) trong công thức tương ứng với phần tử **weights[i - 1]** và **values[i - 1]**.

### Vì sao ý nghĩa trạng thái quan trọng?

Nếu định nghĩa \(dp[i][w]\) là giá trị lớn nhất với trọng lượng **đúng bằng** \(w\), điều kiện cơ sở và trạng thái không thể đạt tới sẽ khác. Khi đó không được khởi tạo tất cả ô bằng 0, vì điều đó ngầm cho rằng mọi trọng lượng đều có thể tạo ra giá trị 0.

Với định nghĩa “không vượt quá \(w\)”, khởi tạo 0 cho mọi \(dp[0][w]\) là hợp lý nếu không có món đồ nào được xét: giá trị tốt nhất là 0 với mọi giới hạn sức chứa không âm.

Cùng một mảng hai chiều có thể mang ý nghĩa khác nhau. Công thức chuyển chỉ đúng khi nó nhất quán với định nghĩa trạng thái.

## 5. Ví dụ trạng thái cho bài toán dãy con chung dài nhất

Cho hai chuỗi \(X\) và \(Y\), có độ dài lần lượt là \(n\) và \(m\). Cần tìm độ dài dãy con chung dài nhất (Longest Common Subsequence, LCS).

Đặt:

\[
dp[i][j]=\text{độ dài LCS của hai tiền tố }X[1..i]\text{ và }Y[1..j]
\]

Trạng thái \((i,j)\) biểu diễn hai tiền tố đang xét. Nó không lưu toàn bộ dãy con; nó lưu giá trị tối ưu của bài toán con.

Điều kiện cơ sở:

\[
dp[0][j]=0,\qquad dp[i][0]=0
\]

Nếu ký tự cuối của hai tiền tố bằng nhau:

\[
dp[i][j]=dp[i-1][j-1]+1
\]

Nếu khác nhau:

\[
dp[i][j]=\max(dp[i-1][j],dp[i][j-1])
\]

Kết quả là \(dp[n][m]\).

~~~python
def lcs_length(x, y):
    n, m = len(x), len(y)
    dp = [[0] * (m + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        for j in range(1, m + 1):
            if x[i - 1] == y[j - 1]:
                dp[i][j] = dp[i - 1][j - 1] + 1
            else:
                dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

    return dp[n][m]
~~~

Không gian trạng thái có \((n+1)(m+1)\) trạng thái. Mỗi trạng thái được tính trong thời gian hằng số, nên thời gian là \(O(nm)\) và bộ nhớ bảng là \(O(nm)\).

Ví dụ LCS cho thấy trạng thái nhiều chiều thường mô tả nhiều tiền tố hoặc nhiều đối tượng cùng lúc. Mỗi chỉ số phải có ý nghĩa rõ ràng để công thức chuyển không nhầm lẫn giữa phần tử và vị trí.

## 6. Trạng thái, chuyển tiếp và đáp án là ba thành phần khác nhau

Khi mô tả một bài toán quy hoạch động, nên tách ba câu hỏi:

1. **Trạng thái là gì?** Nó mô tả bài toán con hoặc tình huống nào?
2. **Chuyển tiếp như thế nào?** Từ trạng thái nào có thể tạo ra trạng thái nào, và giá trị được tính ra sao?
3. **Đáp án nằm ở đâu?** Một trạng thái cụ thể, một phép lấy cực đại/cực tiểu trên nhiều trạng thái, hay một phép tổng hợp?

Ví dụ trong bài toán ba lô:

- Trạng thái: \((i,w)\).
- Chuyển tiếp: bỏ món \(i\) hoặc chọn món \(i\).
- Đáp án: \(dp[n][W]\).

Trong bài toán đường đi ngắn nhất có thể có nhiều đích hợp lệ. Khi đó đáp án có thể là giá trị ở một trạng thái đích cụ thể hoặc giá trị nhỏ nhất trong một tập trạng thái đích.

Không nên mặc định đáp án luôn là ô cuối cùng của bảng. Nó phụ thuộc vào cách định nghĩa trạng thái và yêu cầu bài toán.

## 7. Không gian trạng thái và đồ thị phụ thuộc

Có thể xem các trạng thái là các đỉnh của một đồ thị phụ thuộc. Một cạnh từ trạng thái \(u\) đến trạng thái \(v\) biểu diễn việc tính \(v\) cần kết quả của \(u\).

Ví dụ với LCS, trạng thái \((i,j)\) phụ thuộc vào một hoặc hai trạng thái có chỉ số nhỏ hơn:

- \((i-1,j-1)\),
- \((i-1,j)\),
- \((i,j-1)\).

Vì các chỉ số giảm, ta không thể đi theo cạnh phụ thuộc rồi quay lại trạng thái cũ. Đồ thị phụ thuộc là đồ thị có hướng không chu trình (DAG). Do đó, có thể tính các trạng thái theo thứ tự tăng dần của \(i,j\).

Một thứ tự tính hợp lệ phải bảo đảm mọi trạng thái mà công thức hiện tại cần đã được tính trước.

### Top-down và bottom-up

Hai cách triển khai phổ biến tương ứng với hai cách duyệt không gian trạng thái.

**Top-down (đệ quy có ghi nhớ):**

- Bắt đầu từ trạng thái chứa đáp án.
- Đệ quy gọi các trạng thái phụ thuộc.
- Lưu kết quả để không tính lại.
- Chỉ tính các trạng thái thực sự được truy cập.

**Bottom-up (lập bảng):**

- Bắt đầu từ các trạng thái cơ sở.
- Chọn thứ tự sao cho trạng thái phụ thuộc đã có kết quả.
- Tính dần đến trạng thái chứa đáp án.
- Có thể tính cả những trạng thái không cần đến nếu miền bảng được duyệt toàn bộ.

Ví dụ top-down cho Fibonacci:

~~~python
def fib(n):
    memo = {0: 0, 1: 1}

    def solve(i):
        if i not in memo:
            memo[i] = solve(i - 1) + solve(i - 2)
        return memo[i]

    return solve(n)
~~~

Ở đây, trạng thái là chỉ số \(i\), giá trị là \(F_i\). Với một lần gọi fib(n), các trạng thái từ 0 đến \(n\) được tính tối đa một lần. Bộ nhớ memo là \(O(n)\), và độ sâu ngăn xếp cũng là \(O(n)\).

## 8. Đếm số trạng thái trước khi chọn cấu trúc lưu trữ

Số lượng trạng thái là một yếu tố quan trọng khi đánh giá độ phức tạp của DP. Nếu mỗi trạng thái được tính một lần và mỗi trạng thái có số chuyển tiếp bị chặn bởi một hằng số, thời gian thường tỷ lệ với số trạng thái.

Tuy nhiên, nếu mỗi trạng thái phải duyệt qua nhiều lựa chọn, chi phí chuyển tiếp cũng cần được tính.

Một cách viết tổng quát:

\[
T_{\mathrm{DP}}=
O\left(
|S|+\sum_{s\in S}\text{chi phí chuyển tiếp tại }s
\right)
\]

Nếu mỗi trạng thái có tối đa \(d\) chuyển tiếp và mỗi chuyển tiếp tốn thời gian hằng số:

\[
T_{\mathrm{DP}}=O(|S|d)
\]

Bộ nhớ lưu toàn bộ bảng thường là \(O(|S|)\), chưa tính dữ liệu đầu vào hoặc cấu trúc phụ trợ.

### Ví dụ số trạng thái

| Kiểu trạng thái | Miền chỉ số | Số trạng thái tối đa |
|---|---|---:|
| Một chiều \(dp[i]\) | \(0\leq i\leq n\) | \(n+1\) |
| Hai chiều \(dp[i][j]\) | \(0\leq i\leq n,\ 0\leq j\leq m\) | \((n+1)(m+1)\) |
| Ba chiều \(dp[i][j][k]\) | \(0\leq i\leq n,\ 0\leq j\leq m,\ 0\leq k\leq q\) | \((n+1)(m+1)(q+1)\) |
| Bitmask trên \(n\) phần tử | \(mask\in[0,2^n-1]\) | \(2^n\) |
| Bitmask và vị trí cuối | \((mask,v)\) | Tối đa \(n2^n\) |

Bảng này cho thấy thêm một chiều trạng thái có thể làm bộ nhớ tăng theo tích của miền chỉ số. Một trạng thái bitmask có thể dẫn đến không gian trạng thái theo hàm mũ, dù mỗi chuyển tiếp riêng lẻ khá đơn giản.

## 9. Trạng thái hợp lệ, không thể đạt tới và giá trị vô cực

Không phải mọi tổ hợp chỉ số trong miền hình chữ nhật đều có thể đạt tới. Ví dụ, một trạng thái có thể vi phạm ràng buộc trọng lượng, số bước hoặc quan hệ thứ tự.

Cần phân biệt:

- **Trạng thái hợp lệ:** được phép theo định nghĩa bài toán.
- **Trạng thái có thể đạt tới:** tồn tại một chuỗi chuyển tiếp từ trạng thái cơ sở để đi đến nó.
- **Trạng thái không thể đạt tới:** không có cách nào tạo ra nó từ các trạng thái cơ sở.

Với bài toán tối thiểu hóa, có thể dùng \(+\infty\) để biểu diễn trạng thái không thể đạt tới. Với bài toán tối đa hóa, có thể dùng \(-\infty\), hoặc một giá trị đánh dấu riêng. Với bài toán đếm, trạng thái không thể đạt tới thường có số cách bằng 0.

Không nên dùng 0 làm giá trị mặc định cho mọi trạng thái trong bài toán tối thiểu hóa nếu 0 có thể là một kết quả hợp lệ. Giá trị khởi tạo phải phản ánh đúng ngữ nghĩa của trạng thái.

### Ví dụ: đường đi có đúng số cạnh

Đặt:

\[
dp[k][v]=\text{độ dài ngắn nhất của đường đi từ }s\text{ đến }v
\]
\[
\text{sử dụng đúng }k\text{ cạnh}
\]

Nếu không có đường đi thỏa mãn, trạng thái là \(+\infty\). Trạng thái này khác với \(dp[k][v]=0\), vốn có thể biểu diễn một đường đi độ dài 0.

Công thức chuyển theo cạnh \((u,v)\) có trọng số \(w(u,v)\):

\[
dp[k][v]=\min_{(u,v)\in E}
\left(dp[k-1][u]+w(u,v)\right)
\]

Nếu không có cạnh đi vào \(v\), giá trị nhỏ nhất trên tập rỗng được hiểu là \(+\infty\).

Điều kiện cơ sở:

\[
dp[0][s]=0,\qquad dp[0][v]=+\infty\ (v\neq s)
\]

Ở đây, chỉ số \(k\) là cần thiết vì cùng một đỉnh \(v\) nhưng số cạnh đã dùng khác nhau có thể dẫn đến các lựa chọn tương lai khác nhau khi giới hạn số cạnh.

## 10. Cách kiểm tra một thiết kế trạng thái có đủ tốt không

Có thể kiểm tra thiết kế bằng các câu hỏi:

1. **Trạng thái mô tả bài toán con nào?** Viết thành một câu có đủ phạm vi và điều kiện.
2. **Mỗi biến chỉ số có ý nghĩa gì?** Tránh chỉ ghi \(dp[i][j]\) mà không giải thích \(i,j\).
3. **Thông tin nào của quá khứ ảnh hưởng đến tương lai?** Đưa các thông tin đó vào trạng thái nếu chúng làm thay đổi lựa chọn hoặc chi phí tiếp theo.
4. **Có gộp hai tình huống khác nhau không?** Nếu cùng một trạng thái nhưng tập lựa chọn tương lai khác nhau, trạng thái có thể thiếu thông tin.
5. **Có biến nào thừa không?** Nếu một biến có thể suy ra từ các biến khác hoặc không ảnh hưởng đến chuyển tiếp, có thể loại bỏ.
6. **Các chuyển tiếp có dẫn về trạng thái nhỏ hơn không?** Cần có thứ tự tính hợp lệ hoặc một cách xử lý chu trình được chứng minh.
7. **Đáp án được lấy từ đâu?** Xác định trạng thái đích hoặc phép tổng hợp.
8. **Số trạng thái có khả thi không?** Tính tích các miền chỉ số và chi phí chuyển tiếp trước khi cài đặt.

### Dấu hiệu trạng thái thiếu thông tin

Giả sử bài toán yêu cầu tìm đường đi có tổng chi phí nhỏ nhất, nhưng không được đi qua cùng một đỉnh hai lần. Nếu chỉ dùng \(dp[v]\) là chi phí tốt nhất để đến \(v\), ta đã bỏ qua tập đỉnh đã đi qua. Hai đường đi đến cùng \(v\) có thể có tập đỉnh khác nhau, dẫn đến những lựa chọn tiếp theo khác nhau.

Trong một số bài toán, cần dùng trạng thái \((mask,v)\), trong đó mask biểu diễn tập đỉnh đã thăm và \(v\) là đỉnh hiện tại. Cách này đủ thông tin hơn nhưng có thể tạo ra tối đa \(O(n2^n)\) trạng thái.

Ví dụ này cho thấy trạng thái đầy đủ có thể làm không gian tăng mạnh. Thiết kế DP luôn là sự cân bằng giữa tính đủ thông tin và số lượng trạng thái có thể xử lý.

## 11. Rút gọn bộ nhớ sau khi đã xác định trạng thái

Sau khi định nghĩa trạng thái và quan hệ phụ thuộc, ta có thể xem những giá trị nào cần giữ lại.

Ví dụ trong bài toán ba lô 0/1, công thức của hàng \(i\) chỉ phụ thuộc vào hàng \(i-1\). Vì vậy, không nhất thiết phải lưu toàn bộ bảng hai chiều nếu chỉ cần giá trị tối ưu cuối cùng.

Có thể dùng mảng một chiều:

~~~python
def knapsack_01_1d(weights, values, capacity):
    dp = [0] * (capacity + 1)

    for wi, vi in zip(weights, values):
        for w in range(capacity, wi - 1, -1):
            dp[w] = max(dp[w], dp[w - wi] + vi)

    return dp[capacity]
~~~

Vòng lặp sức chứa chạy giảm dần để bảo đảm trạng thái **dp[w - wi]** vẫn thuộc hàng của các món trước, nhờ đó mỗi món chỉ được dùng một lần. Nếu duyệt tăng dần, trạng thái vừa cập nhật có thể bị dùng lại trong cùng lượt, biến bài toán thành ba lô không giới hạn.

Rút gọn bộ nhớ không thay đổi ý nghĩa toán học của trạng thái, nhưng thay đổi cách lưu các giá trị và thứ tự cập nhật. Nếu cần truy vết chính xác tập món đã chọn, có thể phải lưu thêm thông tin quyết định hoặc dùng cách tái dựng khác.

## 12. Không gian trạng thái và truy vết nghiệm

Giá trị tối ưu ở trạng thái đích chỉ cho biết độ lớn của đáp án. Nhiều bài toán còn yêu cầu khôi phục lựa chọn đã tạo ra đáp án đó.

Có hai cách phổ biến:

- Lưu quyết định hoặc trạng thái tiền nhiệm cho mỗi trạng thái.
- Sau khi tính xong bảng, đi ngược từ trạng thái đích theo công thức chuyển để tìm các lựa chọn đã dùng.

Ví dụ với ba lô 0/1, nếu:

\[
dp[i][w]=dp[i-1][w]
\]

thì có thể suy ra món \(i\) không được chọn trong một nghiệm tối ưu tương ứng. Nếu:

\[
dp[i][w]=v_i+dp[i-1][w-w_i]
\]

thì món \(i\) có thể được chọn và ta truy ngược về \((i-1,w-w_i)\). Nếu hai nhánh bằng nhau, có thể tồn tại nhiều nghiệm tối ưu; cần quy định cách chọn hoặc liệt kê tất cả tùy yêu cầu.

Việc lưu thông tin truy vết làm tăng bộ nhớ. Vì vậy, khi thiết kế trạng thái, hãy xác định ngay từ đầu bài toán chỉ cần giá trị tối ưu hay cần cả cấu hình nghiệm.

## 13. Top-down và bottom-up có cùng không gian trạng thái không?

Về mặt toán học, hai cách triển khai có thể dùng cùng một định nghĩa trạng thái và cùng công thức chuyển. Khác biệt nằm ở cách duyệt và số trạng thái thực sự được tính.

- Top-down bắt đầu từ trạng thái đích và chỉ khám phá những trạng thái cần thiết.
- Bottom-up thường duyệt theo một miền trạng thái được xác định trước, nên có thể tính cả những trạng thái không cần để trả lời một truy vấn cụ thể.

Nếu chỉ một phần nhỏ không gian trạng thái có thể được truy cập, top-down có thể tiết kiệm công việc. Nhưng nó có thêm chi phí lời gọi đệ quy, bộ nhớ memo và độ sâu ngăn xếp.

Nếu hầu hết trạng thái đều cần thiết, bottom-up thường có thứ tự truy cập rõ ràng và tránh overhead đệ quy.

Dù dùng cách nào, định nghĩa trạng thái phải giữ nguyên. Không nên thay đổi ngữ nghĩa trạng thái chỉ để phù hợp với cách cài đặt.

## 14. Những nhầm lẫn thường gặp

- **Chỉ đặt tên cho mảng mà không định nghĩa trạng thái:** \(dp[i][j]\) không có ý nghĩa nếu chưa nói rõ bài toán con.
- **Nhầm trạng thái với giá trị trạng thái:** \((i,w)\) là mô tả bài toán con; \(dp[i][w]\) là kết quả của nó.
- **Thiếu thông tin quá khứ cần thiết:** hai tình huống được gộp vào một trạng thái có thể có các lựa chọn tương lai khác nhau.
- **Đưa quá nhiều thông tin vào trạng thái:** số chiều và số trạng thái có thể tăng theo hàm mũ.
- **Nhầm miền trạng thái với tập trạng thái đạt tới:** có ô trong bảng hợp lệ về chỉ số nhưng không thể đạt tới từ điều kiện cơ sở.
- **Không phân biệt sức chứa đúng bằng với không vượt quá:** hai cách định nghĩa trạng thái dẫn đến khởi tạo và chuyển tiếp khác nhau.
- **Dùng giá trị mặc định không phù hợp:** 0, \(+\infty\), \(-\infty\) hoặc giá trị đánh dấu phải khớp với ý nghĩa bài toán.
- **Không xác định trạng thái đích:** đáp án có thể là một ô, một tập ô hoặc phép tổng hợp trên nhiều trạng thái.
- **Đếm số trạng thái nhưng quên chi phí chuyển tiếp:** mỗi trạng thái có thể phải duyệt nhiều lựa chọn.
- **Rút gọn bộ nhớ sai thứ tự:** cập nhật mảng một chiều theo chiều không phù hợp có thể làm một quyết định được sử dụng nhiều lần ngoài ý muốn.
- **Bỏ qua truy vết:** lưu giá trị tối ưu không tự động cho biết các quyết định tạo ra nghiệm.

## 15. Quy trình thiết kế trạng thái cho một bài toán DP

Khi bắt đầu một bài toán quy hoạch động, có thể thực hiện theo trình tự:

1. **Xác định quyết định và ràng buộc:** người giải được chọn gì, có giới hạn tài nguyên hoặc thứ tự nào?
2. **Chia bài toán thành bài toán con:** thử dùng tiền tố, hậu tố, tập con, vị trí hiện tại hoặc số bước đã dùng.
3. **Viết ý nghĩa trạng thái bằng lời:** nêu rõ đối tượng, phạm vi dữ liệu và đại lượng cần tối ưu hoặc đếm.
4. **Kiểm tra tính đủ thông tin:** các lựa chọn tương lai có thể được xác định chỉ từ trạng thái này không?
5. **Xác định miền trạng thái:** liệt kê các giá trị hợp lệ của từng biến và tính số trạng thái.
6. **Xây dựng chuyển tiếp:** mô tả các lựa chọn để đi từ trạng thái nhỏ hơn đến trạng thái hiện tại, hoặc ngược lại.
7. **Xác định trạng thái cơ sở:** xử lý trường hợp không còn phần tử, không còn tài nguyên hoặc đã đạt đích.
8. **Xác định đáp án:** chỉ rõ trạng thái nào hoặc phép tổng hợp nào trả lời bài toán gốc.
9. **Kiểm tra thứ tự phụ thuộc:** bảo đảm có thể tính các trạng thái theo thứ tự hợp lệ.
10. **Đánh giá chi phí:** tính số trạng thái, số chuyển tiếp và bộ nhớ lưu trữ; sau đó mới cân nhắc tối ưu không gian.

Một định nghĩa trạng thái tốt thường có thể đọc thành một câu tự nhiên. Nếu phải giải thích dài dòng vì sao hai chỉ số có mặt, có thể trạng thái chưa được thiết kế rõ.

## 16. Tự kiểm tra

**Câu 1.** Trạng thái trong quy hoạch động biểu diễn điều gì?

Đáp án: một bài toán con hoặc tình huống trung gian được mô tả đủ để xác định kết quả cần tính và các phụ thuộc liên quan.

**Câu 2.** Không gian trạng thái của \(dp[i][w]\), với \(0\leq i\leq n\), \(0\leq w\leq W\), có tối đa bao nhiêu trạng thái?

Đáp án: \((n+1)(W+1)\).

**Câu 3.** Vì sao cần mô tả ý nghĩa của \(dp[i][w]\) là sức chứa “không vượt quá \(w\)” hay “đúng bằng \(w\)”?

Đáp án: vì hai định nghĩa dẫn đến điều kiện cơ sở, trạng thái không thể đạt tới và công thức chuyển khác nhau.

**Câu 4.** Nếu hai lịch sử khác nhau được gộp vào cùng một trạng thái, điều gì phải đúng để việc gộp là hợp lệ?

Đáp án: phần lựa chọn và chi phí hoặc giá trị tương lai phải được xác định đầy đủ bởi trạng thái; lịch sử đã bỏ qua không được làm thay đổi bài toán còn lại.

**Câu 5.** Vì sao LCS cần trạng thái hai chiều \(dp[i][j]\)?

Đáp án: bài toán con phụ thuộc đồng thời vào độ dài tiền tố của cả hai chuỗi.

**Câu 6.** Với bài toán ba lô 0/1, vì sao mảng một chiều phải duyệt sức chứa giảm dần?

Đáp án: để trạng thái của món hiện tại không bị dùng lại trong cùng lượt cập nhật, bảo đảm mỗi món chỉ được chọn tối đa một lần.

**Câu 7.** Nếu một DP có \(N\) trạng thái và mỗi trạng thái có tối đa \(d\) chuyển tiếp, thời gian thường có cận nào khi mỗi chuyển tiếp tốn \(O(1)\)?

Đáp án: \(O(Nd)\).

**Câu 8.** Top-down có nhất thiết tính mọi trạng thái trong không gian trạng thái không?

Đáp án: không. Nó thường chỉ tính những trạng thái được gọi từ trạng thái đích.

## 17. Kết nối không gian trạng thái với phân tích thuật toán

Không gian trạng thái quyết định quy mô của một lời giải quy hoạch động. Ý nghĩa của từng trạng thái quyết định liệu công thức chuyển có đúng hay không; số trạng thái và số chuyển tiếp quyết định thời gian; số giá trị phải giữ đồng thời quyết định bộ nhớ.

Khi xây dựng DP, hãy bắt đầu bằng một câu mô tả chính xác cho mỗi trạng thái. Sau đó kiểm tra thông tin đó có đủ để quyết định phần còn lại, xác định miền chỉ số, trạng thái cơ sở, chuyển tiếp và đáp án. Chỉ khi cấu trúc đã đúng mới tối ưu cách lưu trữ hoặc thứ tự tính. Cách làm này giúp tránh cả hai lỗi phổ biến: trạng thái thiếu thông tin dẫn đến kết quả sai và trạng thái quá lớn dẫn đến thuật toán không khả thi.

