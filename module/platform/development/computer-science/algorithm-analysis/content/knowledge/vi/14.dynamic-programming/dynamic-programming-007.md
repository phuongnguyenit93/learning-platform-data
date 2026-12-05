# Đệ quy có ghi nhớ so với tính bảng theo thứ tự phụ thuộc

Khi đã định nghĩa được trạng thái và công thức chuyển của một bài toán quy hoạch động, ta vẫn cần chọn cách tính các trạng thái. Hai cách phổ biến là **đệ quy có ghi nhớ** (top-down với memoization) và **tính bảng từ dưới lên** (bottom-up với tabulation). Cả hai có thể giải cùng một hệ thức truy hồi và cho cùng kết quả, nhưng khác nhau ở cách tìm trạng thái cần tính, thứ tự đánh giá phụ thuộc và cách sử dụng bộ nhớ.

Đệ quy có ghi nhớ bắt đầu từ trạng thái cần trả lời, gọi tiếp các trạng thái phụ thuộc và lưu kết quả để không tính lại. Tính bảng xác định một thứ tự sao cho mọi trạng thái phụ thuộc được tính trước, rồi lần lượt điền kết quả. Điểm quyết định không phải tên gọi hay hình dạng mảng, mà là quan hệ phụ thuộc giữa các trạng thái.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích cả tính đúng đắn, thời gian, bộ nhớ và khả năng mở rộng của thuật toán. Bài học này xây dựng hai cách triển khai từ cùng một mô hình trạng thái, biểu diễn quan hệ phụ thuộc bằng đồ thị không chu trình, so sánh số trạng thái được tính, chi phí ngăn xếp và khả năng nén bộ nhớ, rồi đưa ra tiêu chí chọn phương pháp phù hợp.

## 1. Cùng một bài toán con, hai cách đánh giá

Giả sử bài toán có các trạng thái \(s\in S\). Giá trị tại một trạng thái được xác định từ một số trạng thái phụ thuộc:

\[
dp[s]=F_s(dp[p_1],dp[p_2],\ldots,dp[p_k]),
\]

trong đó \(p_1,\ldots,p_k\) là các trạng thái cần có kết quả trước khi tính \(s\).

Hai cách triển khai khác nhau ở cách đi qua tập trạng thái:

- **Top-down:** bắt đầu từ trạng thái đích cần trả lời; khi tính một trạng thái, gọi đệ quy các trạng thái phụ thuộc; lưu kết quả sau khi tính xong.
- **Bottom-up:** bắt đầu từ các trạng thái cơ sở; chọn thứ tự đánh giá để mọi trạng thái phụ thuộc đã có kết quả; điền bảng đến trạng thái cần trả lời.

Nếu dùng cùng định nghĩa trạng thái, cùng điều kiện cơ sở và cùng công thức chuyển, hai phương pháp chỉ khác thứ tự và phạm vi trạng thái được đánh giá. Khi cả hai tính cùng các trạng thái, tổng số công việc chuyển tiếp thường có cùng bậc tiệm cận.

## 2. Đồ thị phụ thuộc của quy hoạch động

Ta có thể mô hình hóa các trạng thái thành một đồ thị có hướng:

- Mỗi đỉnh là một trạng thái.
- Có cạnh từ trạng thái \(s\) đến trạng thái \(p\) nếu tính \(dp[s]\) cần kết quả \(dp[p]\).

Để tính DP theo thứ tự thông thường, đồ thị phụ thuộc phải không có chu trình. Khi đó nó là một đồ thị có hướng không chu trình (DAG). Một thứ tự hợp lệ là thứ tự mà mọi trạng thái phụ thuộc của một đỉnh được xử lý trước đỉnh đó.

Ví dụ, nếu:

\[
dp[3]=dp[1]+dp[2],\qquad
dp[2]=dp[0]+1,\qquad
dp[1]=dp[0]+1,
\]

thì trạng thái 3 phụ thuộc vào 1 và 2; cả 1 và 2 phụ thuộc vào 0. Một thứ tự hợp lệ là:

~~~text
0, 1, 2, 3
~~~

Thứ tự 0, 2, 1, 3 cũng hợp lệ. Không bắt buộc các trạng thái độc lập phải có một thứ tự duy nhất.

Điều quan trọng là không được tính trạng thái 3 trước khi cả 1 và 2 đã có kết quả. Với một DP trên chỉ số, thứ tự tăng dần thường đúng; với DP trên tập con, cây, đồ thị hoặc khoảng, thứ tự có thể phức tạp hơn.

## 3. Đệ quy có ghi nhớ (top-down)

Top-down mô tả trực tiếp cách chia bài toán thành các bài toán con. Khi hàm được gọi với một trạng thái:

1. Kiểm tra trạng thái có phải cơ sở hay không.
2. Kiểm tra kết quả đã được lưu chưa.
3. Nếu chưa, tính các trạng thái phụ thuộc.
4. Kết hợp kết quả, lưu lại và trả về.

Mẫu tổng quát:

~~~text
solve(state):
    if state is a base state:
        return baseValue(state)

    if memo contains state:
        return memo[state]

    answer = combine(
        solve(dependency1(state)),
        solve(dependency2(state)),
        ...
    )

    memo[state] = answer
    return answer
~~~

Bộ nhớ ghi nhớ thường dùng mảng nếu trạng thái có chỉ số nhỏ, cố định; dùng bảng băm nếu trạng thái là bộ nhiều thành phần hoặc không gian ứng viên thưa. Khóa của bộ nhớ phải nhận diện đúng trạng thái: hai trạng thái khác nhau không được vô tình dùng chung một khóa.

## 4. Vì sao phải lưu kết quả?

Nếu không ghi nhớ, nhiều lời gọi có thể tính lại cùng một trạng thái. Ví dụ Fibonacci đệ quy trực tiếp:

~~~text
fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Lời gọi fib(n - 2) xuất hiện trong nhiều nhánh. Cây lời gọi có nhiều nhánh trùng lặp, khiến số lời gọi tăng theo hàm mũ.

Thêm bộ nhớ ghi nhớ:

~~~text
fib(n):
    if n <= 1:
        return n

    if memo[n] is known:
        return memo[n]

    memo[n] = fib(n - 1) + fib(n - 2)
    return memo[n]
~~~

Mỗi chỉ số \(0,\ldots,n\) chỉ cần tính một lần. Những lần gọi sau chỉ đọc lại kết quả đã lưu. Thời gian giảm xuống \(O(n)\), bộ nhớ ghi nhớ là \(O(n)\).

Ghi nhớ chỉ loại bỏ việc tính lặp lại cùng trạng thái. Nếu một trạng thái có hàng nghìn chuyển tiếp khác nhau, chi phí xét các chuyển tiếp đó vẫn phải được tính.

## 5. Tính bảng từ dưới lên (bottom-up)

Bottom-up không chờ một lời gọi yêu cầu trạng thái. Ta xác định trước thứ tự hợp lệ và tính lần lượt:

~~~text
initialize all base states

for state in dependency order:
    dp[state] = combine(
        dp[dependency1(state)],
        dp[dependency2(state)],
        ...
    )

return dp[target]
~~~

Với Fibonacci, thứ tự tự nhiên là tăng dần theo chỉ số:

~~~text
fib(n):
    if n <= 1:
        return n

    dp[0] = 0
    dp[1] = 1

    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

Khi tính trạng thái \(i\), hai trạng thái \(i-1\) và \(i-2\) đã có kết quả. Không cần đệ quy hoặc kiểm tra cache ở mỗi lần gọi.

## 6. Thứ tự tính phải xuất phát từ quan hệ phụ thuộc

Không phải lúc nào chỉ số nhỏ hơn cũng là trạng thái phụ thuộc. Ta cần suy ra thứ tự từ công thức chuyển.

Một số ví dụ:

| Dạng trạng thái | Phụ thuộc thường gặp | Thứ tự bottom-up gợi ý |
|---|---|---|
| Tiền tố | \(dp[i]\) phụ thuộc \(dp[j]\) với \(j<i\) | Tăng dần \(i\) |
| Hậu tố | \(dp[i]\) phụ thuộc \(dp[j]\) với \(j>i\) | Giảm dần \(i\) |
| Khoảng | \(dp[l][r]\) phụ thuộc các khoảng con ngắn hơn | Tăng độ dài khoảng |
| Tập con | \(dp[mask]\) phụ thuộc mặt nạ có ít phần tử hơn | Tăng số bit bật |
| Đồ thị DAG | Trạng thái phụ thuộc nằm trước theo cạnh | Thứ tự tô-pô |

Ví dụ với DP khoảng:

\[
dp[l][r]\text{ phụ thuộc }dp[l][k]\text{ và }dp[k+1][r].
\]

Hai khoảng con có độ dài nhỏ hơn khoảng \([l,r]\). Vì vậy, ta có thể duyệt độ dài khoảng từ 1 tăng dần, rồi duyệt các điểm bắt đầu \(l\).

Nếu chọn thứ tự sai, thuật toán có thể đọc một ô chưa được tính, hoặc dùng giá trị mặc định mà không nhận ra lỗi.

## 7. Ví dụ chung: Fibonacci bằng hai phương pháp

Định nghĩa trạng thái:

\[
dp[i]=F(i).
\]

Điều kiện cơ sở:

\[
dp[0]=0,\qquad dp[1]=1.
\]

Chuyển tiếp:

\[
dp[i]=dp[i-1]+dp[i-2],\qquad i\ge2.
\]

### 7.1. Top-down

~~~text
fib(i):
    if i <= 1:
        return i
    if memo[i] is known:
        return memo[i]
    memo[i] = fib(i - 1) + fib(i - 2)
    return memo[i]
~~~

Nếu lời gọi ban đầu là fib(n), thuật toán đi từ \(n\) xuống các trạng thái phụ thuộc. Mỗi trạng thái được tính một lần và sau đó được tái sử dụng.

### 7.2. Bottom-up

~~~text
fib(n):
    dp[0] = 0
    dp[1] = 1
    for i = 2 to n:
        dp[i] = dp[i - 1] + dp[i - 2]
    return dp[n]
~~~

Thuật toán đi từ trạng thái cơ sở đến trạng thái cần trả lời.

### 7.3. So sánh

| Thuộc tính | Top-down có ghi nhớ | Bottom-up |
|---|---|---|
| Điểm bắt đầu | Trạng thái cần trả lời | Trạng thái cơ sở |
| Cách tìm phụ thuộc | Gọi đệ quy | Duyệt theo thứ tự đã chọn |
| Tránh tính lặp | Cache theo trạng thái | Mỗi ô được điền theo thứ tự |
| Trạng thái được tính | Các trạng thái đạt tới từ lời gọi đầu | Thường là toàn bộ miền bảng đã duyệt |
| Bộ nhớ phụ | Cache và ngăn xếp gọi hàm | Bảng DP và biến lặp |
| Rủi ro thường gặp | Đệ quy quá sâu, khóa cache sai | Thứ tự duyệt không hợp lệ |

Với Fibonacci, mọi trạng thái từ 0 đến \(n\) đều cần thiết, nên cả hai đều có thời gian \(O(n)\). Bottom-up có thể dùng hai biến thay cho bảng để giảm bộ nhớ xuống \(O(1)\).

## 8. Khi top-down chỉ tính một phần không gian trạng thái

Giả sử một bài toán có rất nhiều trạng thái ứng viên nhưng câu trả lời chỉ phụ thuộc vào một vùng nhỏ. Top-down có ghi nhớ chỉ đi theo các phụ thuộc thực sự phát sinh từ trạng thái đích.

Ví dụ, trong bài toán đường đi trên lưới có nhiều ô bị chặn, ta chỉ cần biết đường đi từ ô xuất phát đến ô đích. Nếu một số vùng không thể tham gia bất kỳ đường đi hợp lệ nào đến đích, top-down có thể không gọi các trạng thái ở vùng đó.

Bottom-up dùng hai vòng lặp qua toàn bộ lưới có thể vẫn xử lý các ô không cần thiết, trừ khi ta chủ động xác định vùng hợp lệ hoặc dùng cấu trúc thưa.

Gọi:

- \(V\) là tổng số trạng thái ứng viên.
- \(V_r\) là số trạng thái thực sự đạt tới từ trạng thái bắt đầu.
- \(E_r\) là tổng số chuyển tiếp được xét trong các trạng thái đạt tới.

Top-down thường có chi phí tỷ lệ với \(V_r+E_r\), cộng chi phí xử lý cục bộ. Bottom-up bảng đầy đủ thường có chi phí tỷ lệ với \(V+E\). Khi \(V_r\ll V\), top-down có thể tiết kiệm đáng kể.

Điều này không đảm bảo top-down luôn nhanh hơn: đệ quy, tra cứu bảng băm và cấp phát từng mục có thể có hằng số lớn hơn vòng lặp tuyến tính trên mảng liên tục.

## 9. Khi bottom-up có lợi thế

Bottom-up thường phù hợp khi:

- Hầu hết trạng thái trong miền đều cần tính.
- Có một thứ tự đơn giản, rõ ràng.
- Độ sâu đệ quy có thể rất lớn.
- Muốn kiểm soát chính xác thứ tự truy cập bộ nhớ.
- Có thể nén bảng xuống một hoặc vài lớp trạng thái.
- Cần tránh chi phí gọi hàm và tra cứu cache ở từng trạng thái.

Ví dụ Fibonacci không cần ngăn xếp đệ quy. Một vòng lặp tăng dần vừa tính đúng thứ tự phụ thuộc vừa dùng bộ nhớ hằng số.

Trong DP trên lưới, duyệt từng hàng và từng cột thường tạo truy cập bộ nhớ tuần tự, có lợi cho cache. Trong DP khoảng, duyệt theo độ dài khoảng giúp mọi khoảng con đã có kết quả trước khi xử lý khoảng lớn hơn.

## 10. Top-down và bottom-up có cùng độ phức tạp hay không?

Nếu cả hai phương pháp tính cùng tập \(V\) trạng thái và xét cùng \(E\) chuyển tiếp, mỗi trạng thái và chuyển tiếp có chi phí hằng số, thì cả hai thường có:

\[
T=O(V+E).
\]

Với DP mà mỗi trạng thái xét tối đa \(K\) lựa chọn:

\[
T=O(VK).
\]

Tuy nhiên, hai phương pháp có thể khác số trạng thái được tính:

- Top-down chỉ tính trạng thái đạt tới từ truy vấn ban đầu.
- Bottom-up bảng đầy đủ thường tính mọi trạng thái trong miền đã duyệt.

Vì vậy, không nên nói một phương pháp luôn có độ phức tạp thấp hơn phương pháp kia. Phải đếm số trạng thái và chuyển tiếp thực tế của từng cách cài đặt.

Ngoài số phép toán, hằng số thực thi cũng khác nhau. Top-down có chi phí gọi hàm, kiểm tra cache và quản lý ngăn xếp. Bottom-up có chi phí khởi tạo bảng và có thể tính nhiều ô không cần thiết.

## 11. Bộ nhớ của top-down

Top-down thường sử dụng hai vùng nhớ:

1. Bộ nhớ ghi nhớ chứa kết quả các trạng thái đã tính.
2. Ngăn xếp lời gọi chứa các trạng thái đang chờ tính xong các trạng thái phụ thuộc.

Nếu có \(V_r\) trạng thái được ghi nhớ và độ sâu đệ quy lớn nhất là \(D\), bộ nhớ thường có dạng:

\[
S=O(V_r+D).
\]

Trong trường hợp xấu nhất, \(D\) có thể tỷ lệ với \(V_r\). Ví dụ, truy hồi giảm từng đơn vị từ \(n\) xuống 0 có độ sâu \(O(n)\).

Một DP có số trạng thái không quá lớn vẫn có thể gây tràn ngăn xếp nếu chuỗi phụ thuộc quá sâu. Giới hạn ngăn xếp phụ thuộc ngôn ngữ, runtime và môi trường chạy; không nên giả định đệ quy sâu tùy ý luôn an toàn.

## 12. Bộ nhớ của bottom-up và nén bảng

Bottom-up thường lưu bảng kết quả cho các trạng thái đã tính. Nếu có \(V\) trạng thái, bộ nhớ bảng là \(O(V)\). Nhưng nếu một lớp chỉ phụ thuộc một số lớp trước đó, có thể giữ lại các lớp cần thiết thay vì toàn bộ bảng.

Ví dụ Fibonacci:

~~~text
fib(n):
    if n == 0:
        return 0
    previous2 = 0
    previous1 = 1
    for i = 2 to n:
        current = previous1 + previous2
        previous2 = previous1
        previous1 = current
    return previous1
~~~

Ta chỉ cần hai giá trị gần nhất, nên bộ nhớ phụ là \(O(1)\).

Với DP lưới, nếu mỗi ô chỉ phụ thuộc ô phía trên và bên trái, có thể lưu một hàng hoặc một mảng một chiều. Khi nén, phải xác định rõ mỗi vị trí đang đại diện cho hàng hiện tại hay hàng trước; cập nhật sai thứ tự có thể ghi đè giá trị còn cần.

Nén bảng không phải lúc nào cũng giữ được khả năng truy vết. Nếu cần khôi phục toàn bộ đường đi hoặc tập lựa chọn, có thể phải lưu thêm quyết định hoặc tính lại một phần kết quả.

## 13. Ví dụ: đường đi trong DAG

Cho đồ thị có hướng không chu trình, một đỉnh nguồn \(s\) và đỉnh đích \(t\). Ta cần đếm số đường đi từ \(s\) đến mỗi đỉnh.

Định nghĩa:

\[
dp[v]=\text{số đường đi từ }s\text{ đến }v.
\]

Điều kiện cơ sở:

\[
dp[s]=1.
\]

Với mỗi đỉnh \(v\ne s\):

\[
dp[v]=\sum_{(u,v)\in E}dp[u].
\]

### 13.1. Bottom-up theo thứ tự tô-pô

Ta sắp xếp các đỉnh theo thứ tự tô-pô. Khi xử lý \(u\), cộng số đường đi đến \(u\) vào mọi đỉnh kề \(v\):

~~~text
for each vertex v:
    dp[v] = 0
dp[s] = 1

for u in topological order:
    for each edge u -> v:
        dp[v] += dp[u]
~~~

Mọi cạnh đi từ đỉnh đứng trước đến đỉnh đứng sau trong thứ tự tô-pô, nên khi cập nhật \(v\), các đóng góp từ tiền nhiệm sẽ được xử lý trước khi \(v\) được lấy làm nguồn cập nhật tiếp.

### 13.2. Top-down từ đỉnh đích

Có thể định nghĩa một hàm đệ quy đếm số đường đi từ \(v\) đến \(t\):

\[
ways(t)=1,\qquad
ways(v)=\sum_{v\to u}ways(u).
\]

Ghi nhớ kết quả theo đỉnh để tránh tính lặp. Cách này chỉ thăm các đỉnh có thể đi tới đích từ những trạng thái được gọi.

Hai cách dùng hai hướng định nghĩa trạng thái khác nhau nhưng đều dựa trên DAG. Cần thống nhất chiều cạnh, trạng thái cơ sở và ý nghĩa của số đường đi.

## 14. Ví dụ: ba lô 0/1 với top-down và bottom-up

Có \(n\) món, trọng lượng \(w_i\), giá trị \(v_i\), sức chứa \(W\). Định nghĩa:

\[
dp[i][c]=\text{giá trị lớn nhất khi xét }i\text{ món đầu và sức chứa }c.
\]

Top-down có thể dùng hàm:

~~~text
solve(i, c):
    if i == 0:
        return 0

    if memo[i][c] is known:
        return memo[i][c]

    answer = solve(i - 1, c)
    if weight[i] <= c:
        answer = max(
            answer,
            value[i] + solve(i - 1, c - weight[i])
        )

    memo[i][c] = answer
    return answer
~~~

Trạng thái \((i,c)\) chỉ phụ thuộc các trạng thái có chỉ số món nhỏ hơn, nên đệ quy tiến về cơ sở \(i=0\).

Bottom-up tính theo \(i\) tăng dần:

~~~text
for c = 0 to W:
    dp[0][c] = 0

for i = 1 to n:
    for c = 0 to W:
        dp[i][c] = dp[i - 1][c]
        if weight[i] <= c:
            dp[i][c] = max(
                dp[i][c],
                value[i] + dp[i - 1][c - weight[i]]
            )
~~~

Cả hai có tối đa \((n+1)(W+1)\) trạng thái và số lựa chọn hằng số ở mỗi trạng thái, nên thời gian \(O(nW)\). Top-down có thể không thăm mọi cặp \((i,c)\); bottom-up dạng bảng thường điền toàn bộ. Bottom-up có thể nén xuống \(O(W)\) bộ nhớ nếu duyệt sức chứa giảm, trong khi top-down thường cần cache các trạng thái đã thăm.

## 15. Trạng thái có phụ thuộc vòng hay không?

Hai phương pháp cơ bản đều dựa trên việc trạng thái phụ thuộc vào các trạng thái có thể tính trước. Nếu đồ thị phụ thuộc có chu trình, thứ tự tô-pô không tồn tại và lời gọi đệ quy có thể quay lại trạng thái đang tính.

Ví dụ, nếu:

\[
dp[a]\text{ phụ thuộc }dp[b],\qquad
dp[b]\text{ phụ thuộc }dp[a],
\]

thì chỉ áp dụng memoization thông thường sẽ không giải quyết được chu trình. Một bộ nhớ ghi nhớ thường chỉ đánh dấu kết quả sau khi tính xong; nếu đánh dấu quá muộn, lời gọi có thể lặp vô hạn.

Một số bài toán có chu trình được giải bằng cách:

- Chuyển mô hình để tạo thứ tự giảm theo một thước đo.
- Dùng thuật toán đường đi ngắn nhất phù hợp, như Bellman–Ford, với số vòng lặp có giới hạn.
- Dùng quy hoạch động trên thành phần liên thông mạnh sau khi co đồ thị.
- Giải hệ phương trình hoặc bài toán điểm bất động khi mô hình toán học cho phép.

Đó là các kỹ thuật bổ sung. Không nên giả định mọi công thức có tên DP đều tự động tạo thành DAG; phải kiểm tra quan hệ phụ thuộc trước.

## 16. Tính đúng đắn của top-down

Có thể chứng minh top-down có ghi nhớ đúng bằng quy nạp trên quan hệ phụ thuộc:

1. Các trạng thái cơ sở trả về đúng theo định nghĩa bài toán con.
2. Giả sử các trạng thái phụ thuộc được giải đúng.
3. Công thức chuyển kết hợp các giá trị phụ thuộc để tạo đúng giá trị của trạng thái hiện tại.
4. Kết quả được lưu lại không thay đổi ý nghĩa của trạng thái; những lần gọi sau nhận đúng giá trị đã chứng minh.

Để quy nạp có cơ sở, cần một thước đo giảm hoặc một DAG hữu hạn. Nếu có thể đi qua chu trình vô hạn, lập luận “các trạng thái nhỏ hơn đã đúng” chưa được bảo đảm.

## 17. Tính đúng đắn của bottom-up

Với bottom-up, ta chứng minh theo thứ tự tính:

1. Trạng thái đầu tiên trong thứ tự là cơ sở hoặc có mọi phụ thuộc đã biết.
2. Giả sử mọi trạng thái đứng trước đã được tính đúng.
3. Vì thứ tự hợp lệ, tất cả phụ thuộc của trạng thái hiện tại đều đứng trước nó.
4. Công thức chuyển dùng các kết quả đúng đó nên tính được giá trị đúng cho trạng thái hiện tại.
5. Lặp lại lập luận cho đến trạng thái đích.

Đây là quy nạp theo vị trí trong thứ tự tô-pô, không nhất thiết là quy nạp theo chỉ số số học. Với DP trên khoảng hoặc tập con, thứ tự quy nạp là độ dài khoảng hoặc số phần tử của tập.

## 18. Chọn top-down hay bottom-up?

| Tình huống | Thường thuận tiện hơn | Lý do |
|---|---|---|
| Chỉ một phần nhỏ trạng thái có thể đạt tới | Top-down | Chỉ tính trạng thái được yêu cầu |
| Có truy hồi tự nhiên, dễ viết theo lời gọi | Top-down | Gần với định nghĩa bài toán con |
| Độ sâu phụ thuộc có thể rất lớn | Bottom-up | Tránh ngăn xếp đệ quy sâu |
| Hầu hết trạng thái đều cần tính | Bottom-up | Duyệt bảng tuần tự, ít chi phí cache |
| Có thể nén theo lớp phụ thuộc | Bottom-up | Dễ kiểm soát thời điểm ghi đè |
| Thứ tự tính phức tạp nhưng phụ thuộc dễ liệt kê | Top-down | Lời gọi tự đi theo các phụ thuộc |
| Cần kiểm soát truy cập bộ nhớ | Bottom-up | Thứ tự duyệt có thể tối ưu cho cache |

Đây là tiêu chí thực hành, không phải quy tắc tuyệt đối. Một bài toán có thể được triển khai tốt theo cả hai cách. Hãy cân nhắc số trạng thái đạt tới, độ sâu, cấu trúc phụ thuộc, giới hạn bộ nhớ và đặc điểm ngôn ngữ.

## 19. Các chi phí triển khai cần tính thêm

Khi so sánh hai cách, ngoài số phép chuyển tiếp còn cần tính:

- **Top-down:** chi phí gọi hàm, kiểm tra cache, tạo khóa, băm hoặc so sánh khóa, cấp phát mục mới và quản lý ngăn xếp.
- **Bottom-up:** chi phí khởi tạo bảng, duyệt các ô không cần thiết, tính chỉ số và truy cập bộ nhớ theo thứ tự.
- **Cả hai:** kích thước giá trị lưu, số lần cập nhật, chi phí số học trên số lớn, cấp phát dữ liệu truy vết và lượng dữ liệu đầu vào.

Nếu mỗi giá trị DP là một số nguyên có độ dài tăng theo \(n\), phép cộng không còn nhất thiết là \(O(1)\). Nếu giá trị là một chuỗi hoặc cấu trúc lớn, sao chép và so sánh giá trị cũng có thể chi phối thời gian.

Vì vậy, công thức \(O(V+E)\) giả định mỗi trạng thái và chuyển tiếp có chi phí hằng số. Khi giả định đó không đúng, phải nhân hoặc cộng chi phí thực tế của thao tác.

## 20. Kiểm tra thực nghiệm hai cách triển khai

Khi cả top-down và bottom-up đều đúng, benchmark có thể giúp chọn cách phù hợp với workload cụ thể. Một phép so sánh công bằng nên:

1. Dùng cùng định nghĩa trạng thái và cùng dữ liệu đầu vào.
2. Xác nhận hai cách trả cùng kết quả.
3. Đo riêng thời gian khởi tạo bảng hoặc cache nếu phần đó nằm trong workload thực.
4. Thử nhiều kích thước đầu vào và nhiều mật độ trạng thái đạt tới.
5. Ghi số trạng thái được tính, số chuyển tiếp, bộ nhớ cực đại và độ sâu đệ quy.
6. Dùng cùng điều kiện runtime, cấu hình biên dịch và trạng thái cache khi so sánh.
7. Lặp lại phép đo và báo trung vị hoặc phân vị, không chỉ một lần chạy.

Nếu top-down nhanh hơn khi chỉ một vùng nhỏ đạt tới nhưng chậm hơn khi hầu hết trạng thái đều được thăm, điều đó phù hợp với sự khác nhau về số trạng thái và chi phí quản lý. Benchmark giải thích hiệu năng triển khai; chứng minh độ phức tạp vẫn phải dựa trên mô hình trạng thái và chuyển tiếp.

## 21. Những lỗi thường gặp

- **Cho rằng top-down luôn ít trạng thái hơn.** Nếu mọi trạng thái đều được gọi, nó vẫn phải tính gần như toàn bộ bảng và còn chịu chi phí đệ quy.
- **Cho rằng bottom-up luôn cần tính toàn bộ không gian.** Có thể giới hạn miền duyệt hoặc dùng cấu trúc thưa nếu xác định được trạng thái cần thiết.
- **Chọn thứ tự theo thói quen thay vì theo phụ thuộc.** Chỉ số tăng dần không đúng cho mọi DP.
- **Nhầm thứ tự tô-pô với thứ tự duy nhất.** Một DAG có thể có nhiều thứ tự hợp lệ.
- **Bỏ qua độ sâu ngăn xếp.** Số trạng thái ít không đảm bảo chuỗi đệ quy nông.
- **Ghi nhớ kết quả quá muộn hoặc sai khóa.** Có thể dẫn đến tính lặp hoặc đệ quy không kết thúc khi có chu trình.
- **Nén bảng mà không xét hướng cập nhật.** Ghi đè có thể làm chuyển tiếp dùng kết quả của lượt hiện tại thay vì lượt trước.
- **So sánh benchmark không cùng điều kiện.** Chi phí khởi tạo, cache và cấp phát có thể làm kết luận sai lệch.
- **Đánh đồng số trạng thái với số phép toán.** Một trạng thái có thể có nhiều chuyển tiếp hoặc thao tác xử lý rất đắt.
- **Dùng DP trên đồ thị có chu trình mà không có phương pháp xử lý chu trình.** Quan hệ phụ thuộc phải có cơ sở tính toán hợp lệ.

## 22. Tự kiểm tra

**Câu 1.** Điểm khác nhau cốt lõi giữa top-down có ghi nhớ và bottom-up là gì?

**Đáp án:** Top-down bắt đầu từ trạng thái cần trả lời và đệ quy theo phụ thuộc; bottom-up tính từ cơ sở theo một thứ tự mà mọi phụ thuộc đã được xử lý.

**Câu 2.** Vì sao Fibonacci có ghi nhớ chỉ cần \(O(n)\) thời gian?

**Đáp án:** Có \(O(n)\) trạng thái chỉ số và mỗi trạng thái được tính một lần; mỗi trạng thái có số chuyển tiếp hằng số.

**Câu 3.** Khi nào top-down có thể tiết kiệm công việc hơn bottom-up?

**Đáp án:** Khi chỉ một phần nhỏ của không gian ứng viên đạt tới từ trạng thái ban đầu, top-down chỉ tính các trạng thái được gọi.

**Câu 4.** Điều kiện để tính bảng theo thứ tự tô-pô là gì?

**Đáp án:** Đồ thị phụ thuộc phải là DAG; thứ tự tô-pô bảo đảm mọi trạng thái phụ thuộc đứng trước trạng thái cần nó.

**Câu 5.** Vì sao một truy hồi đệ quy có thể gây tràn ngăn xếp dù số trạng thái chỉ là \(O(n)\)?

**Đáp án:** Độ sâu chuỗi lời gọi có thể là \(O(n)\), khiến có nhiều khung ngăn xếp tồn tại đồng thời.

**Câu 6.** Khi nén DP ba lô 0/1 xuống một chiều, vì sao phải duyệt sức chứa giảm dần?

**Đáp án:** Để giá trị ở sức chứa nhỏ hơn chưa bị cập nhật bằng chính món hiện tại; nhờ đó mỗi món chỉ được chọn tối đa một lần.

---

Top-down có ghi nhớ và bottom-up là hai cách đánh giá cùng một mô hình trạng thái. Top-down đi theo các phụ thuộc từ trạng thái cần trả lời và có thể bỏ qua phần lớn không gian không đạt tới; bottom-up dựa vào một thứ tự hợp lệ để tính lần lượt, thường thuận tiện cho việc tránh đệ quy và nén bộ nhớ. Hãy bắt đầu từ đồ thị phụ thuộc, đếm trạng thái và chuyển tiếp thực sự được xử lý, rồi cân nhắc độ sâu ngăn xếp, bộ nhớ, chi phí truy cập và workload trước khi chọn cách triển khai.
