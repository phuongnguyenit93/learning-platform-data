# Lỗi bỏ qua vòng duyệt chuyển trạng thái hoặc dữ liệu không đạt tới

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Quy hoạch động**. Một chương trình quy hoạch động có thể có công thức truy hồi đúng nhưng vẫn trả kết quả sai vì vòng lặp không duyệt đủ các chuyển hợp lệ, hoặc vì chương trình xử lý một trạng thái không thể đạt tới như thể trạng thái đó đã có giá trị hợp lệ. Hai lỗi này thường xuất hiện cùng nhau: vòng duyệt bỏ sót một tiền nhiệm khiến kết quả tốt nhất không được xét; ngược lại, khởi tạo sai trạng thái không đạt tới có thể tạo ra một chuyển giả và làm kết quả trông có vẻ hợp lệ.

Để tránh lỗi, cần xem quy hoạch động như một phép tính trên đồ thị trạng thái. Ta phải xác định đúng các trạng thái, liệt kê đầy đủ các cạnh chuyển, chỉ sử dụng giá trị tiền nhiệm đã được tính và phân biệt rõ trạng thái có lời giải với trạng thái chưa có lời giải.

## 1. Mô hình trạng thái và chuyển trạng thái

Một bài toán quy hoạch động có thể biểu diễn bằng đồ thị có hướng:

\[
G=(\mathcal S,\mathcal E)
\]

Trong đó:

- \(\mathcal S\) là tập trạng thái.
- \(\mathcal E\) là tập chuyển hợp lệ giữa các trạng thái.
- Các trạng thái cơ sở chứa giá trị ban đầu đã biết.
- Giá trị của một trạng thái được tính từ các trạng thái tiền nhiệm theo quy tắc của bài toán.

Với bài toán tối thiểu hóa, một dạng chuyển thường gặp là:

\[
dp[v]=\min_{(u,v)\in\mathcal E}
\{dp[u]+w(u,v)\}
\]

Với bài toán tối đa hóa:

\[
dp[v]=\max_{(u,v)\in\mathcal E}
\{dp[u]+w(u,v)\}
\]

Các công thức này còn cần điều kiện cơ sở và cách xử lý khi không có tiền nhiệm hợp lệ. Nếu một trạng thái không thể đạt tới từ trạng thái cơ sở, nó không có một giá trị tối ưu hữu hạn theo nghĩa thông thường.

### 1.1. Vòng duyệt chuyển có nhiệm vụ gì?

Vòng duyệt chuyển là phần mã liệt kê các lựa chọn hoặc tiền nhiệm được phép. Ví dụ:

~~~text
for each state v in valid_order:
    for each predecessor u of v:
        candidate = dp[u] + weight(u, v)
        dp[v] = min(dp[v], candidate)
~~~

Vòng trong phải xét mọi tiền nhiệm hợp lệ mà công thức truy hồi yêu cầu. Nếu chỉ xét một phần, thuật toán đang giải một bài toán khác: nó tối ưu trên tập chuyển bị thu hẹp.

Một công thức viết bằng ký hiệu min hoặc max có thể che giấu một vòng lặp lớn. Chẳng hạn:

\[
dp[i]=\min_{0\leq j<i}\{dp[j]+cost(j,i)\}
\]

nghĩa là phải xét mọi j trong miền hợp lệ, trừ khi có một chứng minh hoặc cấu trúc dữ liệu cho phép thay thế phép duyệt đầy đủ.

### 1.2. Trạng thái đạt tới và trạng thái không đạt tới

Một trạng thái v đạt tới nếu tồn tại một chuỗi chuyển hợp lệ từ ít nhất một trạng thái cơ sở đến v.

Nếu không có chuỗi như vậy, trạng thái không đạt tới. Giá trị của nó phụ thuộc bài toán:

- Với bài toán đường đi ngắn nhất, giá trị thường là \(+\infty\).
- Với bài toán đường đi dài nhất, giá trị thường là \(-\infty\).
- Với bài toán đếm số cách, số cách là 0.
- Với bài toán khả đạt, giá trị là false.

Không thể dùng một giá trị số bất kỳ như 0 cho mọi loại bài toán. Giá trị khởi tạo phải là phần tử trung hòa phù hợp với phép kết hợp của truy hồi.

### 1.3. Ba việc phải đúng cùng lúc

Một lời giải DP cần bảo đảm:

1. **Đầy đủ chuyển:** mọi cách hợp lệ để đi vào trạng thái đều được xem xét.
2. **Đúng khả đạt:** chỉ dùng trạng thái tiền nhiệm có giá trị hợp lệ; trạng thái không đạt tới không tạo ra ứng viên giả.
3. **Đúng thứ tự:** trước khi dùng một trạng thái tiền nhiệm, giá trị của nó đã được tính đúng.

Thiếu bất kỳ điều kiện nào cũng có thể làm sai kết quả dù công thức tổng quát nhìn có vẻ hợp lý.

## 2. Lỗi bỏ qua một phần vòng duyệt chuyển

Xét bài toán tìm chi phí nhỏ nhất để đi từ trạng thái 0 đến trạng thái X. Ta có các bước nhảy thuộc tập C; từ x có thể chuyển đến x+c nếu không vượt X, với chi phí mỗi bước là 1.

Định nghĩa:

\[
dp[x]=\text{số bước ít nhất để đạt tổng }x
\]

Công thức:

\[
dp[0]=0
\]

\[
dp[x]=\min_{\substack{c\in C\\c\leq x}}
(dp[x-c]+1)
\]

Để tính dp[x], phải xét mọi c hợp lệ trong tập C.

Giả sử \(C=\{1,3,4\}\), X = 6. Lời giải tối ưu là 3 + 3, cần 2 bước. Nếu vòng lặp chỉ xét c = 1 và c = 4, thuật toán không bao giờ xét chuyển từ 3 đến 6 bằng bước nhảy 3. Nó có thể trả về một kết quả lớn hơn hoặc kết luận sai rằng trạng thái không đạt tới, tùy cách cài đặt.

~~~text
MIN-STEPS(C, X):
    dp[0] = 0
    for x = 1 to X:
        dp[x] = INF
        for each c in C:
            if c <= x:
                dp[x] = min(dp[x], dp[x - c] + 1)
    return dp[X]
~~~

Vòng lặp trên biểu diễn đúng tập chuyển, nhưng cần bổ sung kiểm tra dp[x-c] có đạt tới trước khi cộng. Phiên bản an toàn được trình bày ở phần sau.

### 2.1. Vì sao bỏ một chuyển có thể làm sai cả các trạng thái sau?

Giá trị dp[x] có thể được dùng để tính nhiều trạng thái lớn hơn x. Nếu một chuyển tốt bị bỏ sót tại x, sai số không chỉ nằm ở một ô:

- dp[x] có thể lớn hơn giá trị tối ưu.
- Các trạng thái phụ thuộc vào x có thể tiếp tục nhận giá trị sai.
- Một kết quả cuối cùng có thể sai dù trạng thái cuối vẫn xét đủ các chuyển trực tiếp.

Vì vậy, kiểm tra riêng vòng lặp của trạng thái đích là chưa đủ. Cần xác nhận mọi trạng thái trung gian đều được tính từ đầy đủ tiền nhiệm.

### 2.2. Cận thời gian phải dựa trên vòng lặp thực tế

Nếu có X+1 trạng thái và mỗi trạng thái xét tối đa K bước nhảy, cận thời gian là:

\[
O(XK)
\]

Nếu một phiên bản mã chỉ xét một phần các bước nhảy, thời gian chạy có thể thấp hơn nhưng kết quả không còn giải bài toán đã định nghĩa. Phân tích độ phức tạp không thay thế kiểm chứng tính đầy đủ của chuyển trạng thái.

## 3. Ví dụ: đường đi ngắn nhất trên DAG

Cho đồ thị có hướng không chu trình (DAG), có trọng số trên cạnh. Ta cần tìm đường đi ngắn nhất từ nguồn s đến các đỉnh có thể đạt tới.

Đặt:

\[
dist[v]=\text{chi phí đường đi ngắn nhất từ s đến v}
\]

Khởi tạo:

\[
dist[s]=0,\qquad dist[v]=+\infty\quad(v\ne s)
\]

Duyệt các đỉnh theo thứ tự topo. Với mỗi đỉnh u, phải xét mọi cạnh đi ra \(u\to v\):

\[
dist[v]=\min(dist[v],dist[u]+w(u,v))
\]

Mã giả:

~~~text
DAG-SHORTEST-PATH(G, s):
    for each vertex v:
        dist[v] = INF
    dist[s] = 0

    for each vertex u in topological_order(G):
        if dist[u] == INF:
            continue

        for each edge (u, v, weight) leaving u:
            dist[v] = min(dist[v], dist[u] + weight)

    return dist
~~~

Điều kiện dist[u] bằng INF ngăn việc mở rộng một đỉnh không đạt tới. Vòng trong duyệt toàn bộ cạnh đi ra u, nên không bỏ sót đường đi có thể cải thiện dist[v].

### 3.1. Ví dụ cụ thể

Xét các cạnh:

| Cạnh | Trọng số |
|---|---:|
| s → a | 2 |
| s → b | 10 |
| a → b | 3 |
| b → t | 1 |
| a → t | 9 |

Một thứ tự topo hợp lệ là s, a, b, t.

- Từ s: dist[a] = 2, dist[b] = 10.
- Từ a: xét cả hai cạnh đi ra; dist[b] được cải thiện thành 5, dist[t] thành 11.
- Từ b: dist[t] được cải thiện thành 6.
- Kết quả: đường ngắn nhất đến t có chi phí 6.

Nếu vòng lặp tại a chỉ xét cạnh a → t mà bỏ qua a → b, trạng thái b giữ giá trị 10. Khi xử lý b, dist[t] thành 11. Kết quả sai vì đường s → a → b → t có chi phí 6 đã bị bỏ qua từ sớm.

### 3.2. Tại sao cần thứ tự topo?

Nếu xử lý b trước a trong ví dụ trên, b có thể được mở rộng với dist[b] = 10 trước khi đường tốt hơn qua a được phát hiện. Nếu sau đó không quay lại xử lý b, cải thiện dist[b] không lan truyền đến t.

Thứ tự topo bảo đảm mọi tiền nhiệm u của v được xử lý trước v. Vì đồ thị không có chu trình, tồn tại thứ tự như vậy.

Với đồ thị có chu trình, không thể dùng lập luận một lượt topo này. Cần chọn thuật toán phù hợp với cấu trúc chu trình và trọng số, chẳng hạn Bellman–Ford cho đường đi ngắn nhất có cạnh âm trong phạm vi điều kiện của thuật toán. Không được bỏ qua các lượt relax cần thiết chỉ vì một vòng duyệt đã chạy qua mọi đỉnh một lần.

## 4. Dữ liệu không đạt tới: khởi tạo sai làm sinh lời giải giả

Một lỗi nghiêm trọng là khởi tạo mọi trạng thái bằng 0 rồi coi 0 là một kết quả hợp lệ. Điều này chỉ đúng với một số bài toán và một số trạng thái cơ sở cụ thể.

Với bài toán tối thiểu hóa, nếu mọi dp[v] ban đầu bằng 0, thuật toán có thể coi mọi trạng thái đều đã đạt tới với chi phí 0. Các chuyển từ trạng thái không có đường đi có thể tạo ra ứng viên giả.

### 4.1. Ví dụ coin change

Cho các đồng xu có mệnh giá \(C=\{4,6\}\). Hỏi có thể tạo tổng X bằng các đồng xu này không, hoặc cần ít đồng nhất là bao nhiêu.

Với X = 5, không có cách tạo tổng 5.

Định nghĩa dp[x] là số đồng ít nhất để tạo tổng x. Khởi tạo đúng:

\[
dp[0]=0
\]

\[
dp[x]=+\infty\quad(x>0)
\]

Chuyển:

\[
dp[x]=\min_{\substack{c\in C\\c\leq x\\dp[x-c]<\infty}}
(dp[x-c]+1)
\]

Nếu khởi tạo mọi dp[x] = 0, dp[5] sẽ vẫn là 0 dù không có cách tạo tổng 5. Kết quả này không chỉ sai về số lượng đồng; nó còn nhầm lẫn “không thể tạo” với “tạo được mà không cần đồng nào”.

### 4.2. Phần tử trung hòa phụ thuộc phép tối ưu

| Loại bài toán | Giá trị khởi tạo cho trạng thái không đạt tới |
|---|---|
| Tối thiểu hóa chi phí | \(+\infty\) |
| Tối đa hóa điểm hoặc trọng số | \(-\infty\) |
| Đếm số cách | 0 |
| Kiểm tra khả đạt | false |
| Tìm giá trị lớn nhất trên tập lựa chọn | \(-\infty\) trước khi xét lựa chọn |
| Tìm giá trị nhỏ nhất trên tập lựa chọn | \(+\infty\) trước khi xét lựa chọn |

Các trạng thái cơ sở phải được gán giá trị riêng theo định nghĩa bài toán. Không nên thay tất cả bằng phần tử trung hòa rồi quên gán trạng thái bắt đầu.

## 5. Tránh cộng hoặc kết hợp với trạng thái không đạt tới

Ngay cả khi đã khởi tạo bằng INF, vẫn cần kiểm tra trước khi tính ứng viên. Trong mô hình số nguyên có giới hạn, biểu thức INF + w có thể tràn số hoặc biến thành một giá trị âm rất nhỏ.

Phiên bản an toàn:

~~~text
for each state v in valid_order:
    for each predecessor u of v:
        if dp[u] == INF:
            continue

        candidate = dp[u] + cost(u, v)
        dp[v] = min(dp[v], candidate)
~~~

Đối với bài toán tối đa hóa, kiểm tra trạng thái tiền nhiệm bằng âm vô cực. Với bài toán đếm, trạng thái có 0 cách thường không tạo đóng góp, nhưng phép nhân hoặc phép cộng vẫn phải tuân theo công thức đếm cụ thể.

### 5.1. INF là giá trị biểu diễn, không phải vô cực toán học

Trong cài đặt, INF thường là một hằng số hữu hạn được chọn đủ lớn. Cần bảo đảm:

- Mọi kết quả hợp lệ nằm trong miền nhỏ hơn INF.
- Phép cộng với chi phí cạnh hoặc trọng số không gây tràn.
- Không dùng INF như một giá trị hợp lệ để tiếp tục chuyển.
- Phép so sánh và kiểu dữ liệu có miền đủ rộng.

Nếu không thể chọn một sentinel an toàn, dùng cặp dữ liệu gồm cờ khả đạt và giá trị:

~~~text
reachable[v] = false
value[v] = arbitrary_initial_value
~~~

Khi cập nhật, chỉ tạo ứng viên từ u nếu reachable[u] là true. Cách này tách rõ trạng thái khả đạt khỏi giá trị số.

### 5.2. Không nhầm giá trị 0 với trạng thái chưa tính

Trong memoization, giá trị 0 có thể là đáp án hợp lệ. Ví dụ, số cách tạo tổng 0 là 1 trong nhiều bài toán đếm, còn giá trị tối đa có thể bằng 0 khi không chọn phần tử nào.

Nếu dùng điều kiện memo[state] khác 0 để kiểm tra đã tính, trạng thái có đáp án 0 sẽ bị tính lại nhiều lần. Điều này có thể làm thời gian tăng mạnh và gây đệ quy lặp không cần thiết.

Hãy lưu trạng thái tính riêng:

~~~text
if computed[state]:
    return memo[state]

memo[state] = solve_dependencies(state)
computed[state] = true
return memo[state]
~~~

Nếu bài toán có phụ thuộc chu trình, có thể cần ba trạng thái: chưa thăm, đang tính và đã tính xong. Cờ đang tính giúp phát hiện chu trình phụ thuộc ngoài dự kiến.

## 6. Phân biệt chưa tính với không thể đạt tới

Hai khái niệm này khác nhau:

- **Chưa tính:** thuật toán chưa thực hiện phép tính cho trạng thái.
- **Không đạt tới:** theo cấu trúc bài toán, không có chuỗi chuyển hợp lệ từ trạng thái cơ sở đến trạng thái đó.
- **Đã tính và đạt tới:** có giá trị hợp lệ.
- **Đã tính và không đạt tới:** kết luận trạng thái không có lời giải.

Nếu dùng một giá trị sentinel duy nhất cho cả “chưa tính” và “không đạt tới”, thuật toán có thể không phân biệt được cần tính hay cần trả kết quả không khả thi.

Một cách biểu diễn rõ ràng:

| Trạng thái memo | Ý nghĩa |
|---|---|
| UNSEEN | Chưa yêu cầu tính |
| COMPUTING | Đang tính; gặp lại có thể báo chu trình |
| DONE_REACHABLE | Đã tính và có lời giải |
| DONE_UNREACHABLE | Đã tính và kết luận không có lời giải |

Trong một DP trên DAG, trạng thái COMPUTING thường không xuất hiện nếu thứ tự và quan hệ phụ thuộc đúng. Trong đệ quy có memo, cờ này hữu ích để phát hiện một chu trình không được mô hình hóa.

### 6.1. Mã giả top-down có memo và khả đạt

~~~text
SOLVE(state):
    if status[state] == DONE_REACHABLE:
        return memo[state]

    if status[state] == DONE_UNREACHABLE:
        return UNREACHABLE

    if status[state] == COMPUTING:
        report dependency cycle

    status[state] = COMPUTING
    best = IDENTITY_FOR_MIN

    for each valid predecessor p of state:
        result = SOLVE(p)

        if result is reachable:
            best = min(best, result.value + transition_cost(p, state))

    if no valid candidate was found:
        status[state] = DONE_UNREACHABLE
        return UNREACHABLE

    memo[state] = best
    status[state] = DONE_REACHABLE
    return best
~~~

Mã giả dùng bài toán tối thiểu hóa để minh họa. Với bài toán tối đa hóa hoặc đếm số cách, phép kết hợp và giá trị đồng nhất cần thay đổi. Một trạng thái cơ sở phải được xử lý riêng và đánh dấu DONE_REACHABLE với giá trị cơ sở tương ứng.

## 7. Lỗi thứ tự vòng lặp làm thay đổi tập chuyển được phép

Có những thuật toán có cùng số trạng thái và cùng công thức nhìn bề ngoài, nhưng hướng duyệt vòng lặp quyết định một trạng thái có thể dùng lại dữ liệu vừa cập nhật hay không.

### 7.1. Ba lô 0/1: phải duyệt sức chứa giảm dần

Với n món đồ, mỗi món chỉ được chọn tối đa một lần. Dùng mảng một chiều:

~~~text
for each item i:
    for capacity c = W down to weight[i]:
        dp[c] = max(
            dp[c],
            dp[c - weight[i]] + value[i]
        )
~~~

Duyệt c giảm dần để khi cập nhật dp[c], ô dp[c - weight[i]] vẫn đại diện cho kết quả trước khi xét món i. Như vậy món i không bị dùng lại trong cùng lượt.

Nếu duyệt c tăng dần:

~~~text
for each item i:
    for capacity c = weight[i] to W:
        dp[c] = max(
            dp[c],
            dp[c - weight[i]] + value[i]
        )
~~~

thì dp[c - weight[i]] có thể đã được cập nhật bằng chính món i. Món đó có thể bị chọn nhiều lần, khiến bài toán vô tình trở thành ba lô không giới hạn.

Đây là lỗi thứ tự vòng lặp: mọi ô vẫn được duyệt, nhưng giá trị tiền nhiệm được đọc không còn thuộc lớp trạng thái mà công thức 0/1 yêu cầu.

### 7.2. Đổi thứ tự có thể đúng với bài toán khác

Trong bài toán đổi tiền không giới hạn, nếu dùng một đồng xu nhiều lần, cách duyệt tăng dần theo tổng có thể phù hợp:

~~~text
dp[0] = 0
for x = 1 to X:
    for each coin c:
        if c <= x and dp[x - c] is reachable:
            dp[x] = min(dp[x], dp[x - c] + 1)
~~~

Ở đây, dp[x-c] nhỏ hơn x nên đã được tính trong thứ tự tăng dần; việc tái sử dụng một mệnh giá là đúng theo mô hình bài toán.

Vì thế, không có quy tắc chung rằng vòng lặp luôn phải tăng hoặc luôn phải giảm. Hướng duyệt phải xuất phát từ ý nghĩa trạng thái và việc một lựa chọn được phép sử dụng bao nhiêu lần.

### 7.3. LCS: cần thứ tự phụ thuộc đúng

Với LCS, dp[i][j] phụ thuộc dp[i-1][j], dp[i][j-1] và dp[i-1][j-1]. Duyệt i tăng và j tăng bảo đảm các ô tiền nhiệm đã có giá trị.

Nếu duyệt ngược cả hai chiều mà không thay đổi công thức hoặc cách lưu, chương trình có thể đọc các ô chưa được tính hoặc giá trị mặc định. Vòng lặp vẫn chạy đủ số lần nhưng thứ tự không tôn trọng đồ thị phụ thuộc.

## 8. Khi nào dữ liệu không đạt tới nên bị bỏ qua?

Trong một DP top-down, chỉ các trạng thái đạt tới từ trạng thái ban đầu mới được gọi. Trong bottom-up, có thể có nhiều trạng thái trong bảng không thể đạt tới. Ta có thể bỏ qua chúng nếu đã chứng minh không có đường chuyển hợp lệ từ trạng thái cơ sở.

Ví dụ, bài toán đường đi trên lưới có chướng ngại vật. Một ô bị chặn không thể được đi vào. Các ô nằm sau một bức tường kín cũng có thể không đạt tới từ điểm xuất phát.

Cách cài đặt an toàn:

- Đánh dấu ô bị chặn là không hợp lệ.
- Khởi tạo các ô còn lại theo phần tử trung hòa phù hợp.
- Chỉ cập nhật từ tiền nhiệm hợp lệ và đạt tới.
- Không coi giá trị mặc định của ô chưa đạt tới là một đường đi có chi phí.

### 8.1. Cắt tỉa trạng thái phải bảo toàn mọi lời giải tối ưu

Một thuật toán có thể bỏ qua trạng thái nếu có chứng minh rằng trạng thái đó không thể ảnh hưởng đến đáp án. Ví dụ, trong một số bài toán tối ưu, một trạng thái bị trội bởi trạng thái khác có thể được loại bỏ.

Nhưng không được cắt tỉa chỉ vì giá trị hiện tại “có vẻ không tốt”. Cần chứng minh rằng mọi phần mở rộng của trạng thái bị loại đều không thể tạo ra nghiệm tốt hơn nghiệm đang giữ.

Cắt tỉa không đúng có thể giống lỗi bỏ qua chuyển: nó làm mất một nhánh hợp lệ trong không gian tìm kiếm.

### 8.2. Trạng thái không đạt tới trong DP đếm

Với bài toán đếm số cách, giá trị 0 thường vừa là giá trị hợp lệ của một trạng thái đã tính vừa là phần tử trung hòa khi cộng số cách. Nếu chỉ dùng dp[state] = 0, ta không biết trạng thái đó chưa được tính hay đã tính và có 0 cách.

Nếu việc phân biệt này ảnh hưởng đến memoization, lưu thêm cờ computed. Nếu bottom-up duyệt toàn bộ bảng theo thứ tự đầy đủ, giá trị 0 có thể đủ cho phép cộng, nhưng vẫn phải bảo đảm mọi phụ thuộc đã được xử lý.

false## 10. Chứng minh tính đúng đắn: đầy đủ, hợp lệ và thứ tự

Một chứng minh DP đáng tin cậy nên có các phần sau.

### 10.1. Cơ sở

Chứng minh các trạng thái cơ sở được khởi tạo đúng theo định nghĩa. Không gán giá trị hữu hạn cho trạng thái không thể đạt tới nếu bài toán yêu cầu phân biệt nó.

### 10.2. Tính đầy đủ của chuyển

Với một trạng thái v, chứng minh mọi lời giải hợp lệ kết thúc tại v đều phải đi qua ít nhất một tiền nhiệm thuộc tập Pred(v) đã liệt kê.

Nếu công thức tối ưu lấy min hoặc max, chứng minh tập tiền nhiệm được duyệt chứa tiền nhiệm của một lời giải tối ưu.

### 10.3. Tính hợp lệ của chuyển

Chứng minh mỗi chuyển được xét đều tuân thủ ràng buộc bài toán. Ví dụ:

- Không vượt sức chứa.
- Không dùng một món nhiều hơn số lần cho phép.
- Không đi qua ô bị chặn.
- Không vi phạm thứ tự hoặc điều kiện tiền tố.
- Không đi vào trạng thái không tồn tại.

### 10.4. Thứ tự tính

Chứng minh mỗi trạng thái tiền nhiệm đã có giá trị đúng trước khi được dùng. Với DP trên DAG, thứ tự topo đáp ứng điều kiện này. Với bảng chỉ số, thường có thể chứng minh bằng thứ tự tăng hoặc giảm của một hay nhiều chỉ số.

### 10.5. Quy nạp

Giả sử mọi trạng thái tiền nhiệm được tính đúng. Vì vòng duyệt xét đầy đủ và chỉ xét chuyển hợp lệ, phép min/max hoặc phép tổng sẽ tạo ra giá trị đúng cho trạng thái hiện tại. Kết hợp với cơ sở, suy ra mọi trạng thái được tính theo thứ tự đều đúng.

### 10.6. Trạng thái không đạt tới

Nếu không có tiền nhiệm đạt tới, thuật toán phải giữ trạng thái ở dạng không đạt tới. Cần chứng minh không có chuyển hợp lệ nào từ trạng thái đạt tới bị bỏ sót; nếu không, kết luận không đạt tới là sai.

## 11. Bộ kiểm thử nhỏ để phát hiện lỗi

Các ví dụ nhỏ có thể làm lộ lỗi vòng duyệt và khả đạt trước khi thử dữ liệu lớn. Nên xây dựng các trường hợp nhắm vào từng giả định.

### 11.1. Chỉ có một đường đạt tới

Tạo đầu vào mà chỉ một chuỗi chuyển duy nhất dẫn đến đáp án. Nếu vòng duyệt bỏ một loại chuyển, thuật toán sẽ không tìm thấy nghiệm.

### 11.2. Nhiều đường, trong đó đường tối ưu không trực tiếp

Dùng đồ thị có đường tốt nhất qua nhiều trạng thái trung gian và một cạnh trực tiếp đắt hơn. Trường hợp này phát hiện việc không lan truyền cải thiện qua các trạng thái.

### 11.3. Trạng thái không đạt tới

Tạo một trạng thái bị cô lập hoặc một tổng không thể tạo thành. Kiểm tra thuật toán trả về INF, false, 0 cách hoặc một kết quả “không tồn tại” phù hợp, thay vì giá trị mặc định hữu hạn.

### 11.4. Trạng thái có giá trị bằng 0

Nếu 0 là đáp án hợp lệ, kiểm tra memoization không nhầm nó với trạng thái chưa tính. Đây là lỗi thường gặp khi dùng 0 làm sentinel.

### 11.5. Chuyển nằm đúng ở biên

Kiểm tra lựa chọn ở chỉ số 0, chỉ số n, sức chứa bằng đúng trọng lượng, tổng bằng đúng mục tiêu hoặc đoạn có độ dài tối thiểu.

### 11.6. Trường hợp có nhiều tiền nhiệm

Tạo một trạng thái có nhiều đường đi đến. Bảo đảm vòng duyệt xét tất cả tiền nhiệm và cập nhật min/max đúng, không dừng sau ứng viên đầu tiên nếu chưa có điều kiện chứng minh.

### 11.7. Kiểm tra chéo với vét cạn

Với n nhỏ, có thể viết một thuật toán vét cạn đơn giản độc lập để tính đáp án. So sánh kết quả DP trên nhiều đầu vào nhỏ, bao gồm cả trường hợp không có nghiệm. Vét cạn không thay thế chứng minh, nhưng rất hữu ích để tìm lỗi triển khai.

## 12. Ảnh hưởng đến độ phức tạp thời gian và bộ nhớ

Bỏ qua một vòng duyệt có thể khiến chương trình chạy nhanh hơn, nhưng đó không phải tối ưu hợp lệ nếu làm mất chuyển cần thiết. Ngược lại, duyệt cả các trạng thái không đạt tới có thể làm chương trình tốn thêm thời gian mà không đóng góp vào đáp án.

Gọi S là số trạng thái trong bảng và E là số chuyển hợp lệ:

- DP duyệt bảng dày và mọi chuyển: thường \(O(S+E)\) nếu mỗi chuyển O(1).
- DP top-down có memo: thường \(O(R+E_R)\), với R là số trạng thái đạt tới và E_R là số chuyển được mở rộng từ các trạng thái đó.
- DP duyệt mọi tổ hợp ứng viên dù không đạt tới: có thể tốn theo miền bảng tối đa thay vì phần thực sự cần.
- DP dùng cấu trúc dữ liệu để gộp hoặc tối ưu chuyển: cần cộng chi phí cập nhật và truy vấn của cấu trúc đó.

### 12.1. Bảng dày và biểu diễn thưa

Nếu miền trạng thái có kích thước S nhưng chỉ R trạng thái đạt tới, với R nhỏ hơn S nhiều, một bảng băm hoặc từ điển có thể tiết kiệm bộ nhớ. Tuy nhiên, tra cứu và lưu khóa có overhead; trong mô hình RAM, tra cứu băm thường được giả định O(1) kỳ vọng, không phải bảo đảm xấu nhất tuyệt đối cho mọi cách triển khai.

Bảng dày có lợi khi hầu hết trạng thái đều được dùng và truy cập theo chỉ số liên tục. Bảng thưa phù hợp khi không gian trạng thái lớn nhưng số trạng thái đạt tới nhỏ.

### 12.2. Không được bỏ trạng thái chỉ để giảm bộ nhớ

Nếu trạng thái có thể ảnh hưởng đến nghiệm tối ưu, xóa nó khỏi bảng có thể làm mất thông tin cần cho các trạng thái sau. Chỉ có thể loại trạng thái khi chứng minh được:

- Nó không thể đạt tới.
- Nó bị trội bởi trạng thái khác theo một quan hệ bảo toàn kết quả.
- Giá trị của nó có thể được tái tạo từ dữ liệu vẫn còn lưu.
- Phần thông tin đó không còn được bất kỳ chuyển tương lai nào cần đến.

Nén bộ nhớ là thay đổi cách lưu thông tin. Nó phải bảo toàn mọi giá trị cần cho các chuyển chưa được xử lý.

## 13. Những lỗi thường gặp

**Chỉ duyệt một vài tiền nhiệm.** Công thức min hoặc max có thể yêu cầu xét toàn bộ một miền lựa chọn. Bỏ một ứng viên hợp lệ có thể làm mất nghiệm tối ưu.

**Khởi tạo tất cả trạng thái bằng 0.** Với bài toán tối thiểu hoặc tối đa, 0 thường không phải giá trị biểu diễn cho trạng thái không đạt tới.

**Cộng trọng số vào INF.** Phép cộng sentinel có thể tràn số hoặc tạo ứng viên giả. Hãy kiểm tra khả đạt trước khi kết hợp.

**Dùng 0 làm cờ chưa tính.** Nếu giá trị 0 là đáp án hợp lệ, trạng thái sẽ bị tính lặp hoặc nhận diện sai. Lưu cờ computed riêng.

**Duyệt sai chiều.** Ba lô 0/1 duyệt sức chứa giảm dần; duyệt tăng dần có thể dùng lại món trong cùng lượt. Hướng duyệt khác nhau có thể biểu diễn một bài toán khác.

**Xử lý trạng thái trước tiền nhiệm.** Vòng lặp đủ số lần nhưng không theo thứ tự topo có thể đọc giá trị chưa được cập nhật.

**Cắt tỉa theo trực giác.** Bỏ trạng thái vì giá trị tạm thời có vẻ kém có thể loại mất một phần mở rộng tốt hơn. Cần chứng minh quan hệ trội hoặc cận.

**Không phân biệt chưa tính và không đạt tới.** Một trạng thái đã được tính và kết luận vô nghiệm không giống trạng thái chưa được yêu cầu tính.

**Đếm số trạng thái mà quên số chuyển.** Một trạng thái có thể xét O(n) lựa chọn. Tổng thời gian có thể là O(n²) dù số trạng thái chỉ O(n).

**Dùng kết quả test để thay chứng minh.** Test có thể tìm phản ví dụ nhưng không chứng minh vòng duyệt bao phủ mọi chuyển hợp lệ.

## 14. Quy trình rà soát một cài đặt quy hoạch động

Khi một lời giải DP trả kết quả sai hoặc có độ phức tạp bất thường, hãy rà soát theo thứ tự:

1. **Viết lại định nghĩa trạng thái:** nêu rõ trạng thái biểu diễn điều gì và khi nào nó đạt tới.
2. **Liệt kê trạng thái cơ sở:** gán đúng giá trị cho từng trạng thái bắt đầu.
3. **Viết tập tiền nhiệm:** xác định mọi trạng thái có thể chuyển vào trạng thái hiện tại.
4. **Đối chiếu vòng lặp:** kiểm tra biên dưới, biên trên, điều kiện lọc và hướng duyệt có bao phủ tập tiền nhiệm không.
5. **Kiểm tra khả đạt:** trước khi dùng giá trị tiền nhiệm, xác nhận nó có lời giải.
6. **Tách cờ tính toán:** phân biệt chưa tính, đang tính, đã tính có lời giải và đã tính không có lời giải.
7. **Kiểm tra thứ tự:** bảo đảm mọi phụ thuộc được tính trước hoặc đã được memo hóa.
8. **Kiểm tra phép kết hợp:** min, max, cộng số cách hay phép logic phải dùng phần tử trung hòa đúng.
9. **Kiểm tra kiểu số:** sentinel, tràn số, độ rộng số nguyên và giá trị hợp lệ.
10. **Đếm trạng thái và chuyển:** so sánh số vòng lặp thực tế với cận thời gian dự kiến.
11. **Thử trường hợp biên:** trạng thái không đạt tới, đáp án 0, nhiều tiền nhiệm và lựa chọn nằm ở biên.
12. **So sánh với vét cạn trên đầu vào nhỏ:** tìm phản ví dụ và xác định chuyển bị bỏ hoặc trạng thái giả.

### 14.1. Mẫu bảng rà soát

| Thành phần | Câu hỏi kiểm tra | Dấu hiệu lỗi |
|---|---|---|
| Trạng thái cơ sở | Giá trị có đúng định nghĩa không? | Mọi trạng thái ban đầu đều bị gán cùng một giá trị |
| Tập chuyển | Đã liệt kê mọi lựa chọn hợp lệ chưa? | Vòng lặp chỉ xét một phần miền |
| Khả đạt | Tiền nhiệm có thực sự có lời giải không? | INF hoặc giá trị mặc định được dùng như số hữu hạn |
| Thứ tự | Tiền nhiệm đã được tính chưa? | Đọc ô chưa cập nhật |
| Memo | Đã tính khác với chưa tính được phân biệt chưa? | Đáp án 0 bị tính lặp |
| Tối ưu | Trạng thái bị loại có bị trội thật không? | Cắt tỉa chỉ dựa vào trực giác |
| Độ phức tạp | Tổng số chuyển đã được đếm chưa? | Chỉ nhân số trạng thái với một chi phí giả định |

## 15. Bài tập tự kiểm tra

**Bài 1.** Một DP tối thiểu hóa có trạng thái x và các chuyển từ x−c với mọi c thuộc tập C. Vì sao chỉ xét một mệnh giá trong C có thể làm sai kết quả?

**Bài 2.** Với bài toán coin change có C = {4, 6}, vì sao trạng thái x = 5 phải được xem là không đạt tới?

**Bài 3.** Trong bài toán đường đi ngắn nhất trên DAG, vì sao phải bỏ qua đỉnh u nếu dist[u] = INF trước khi relax cạnh đi ra?

**Bài 4.** Một DP dùng 0 để biểu diễn trạng thái chưa tính, nhưng đáp án hợp lệ của một số trạng thái cũng bằng 0. Hãy nêu cách sửa.

**Bài 5.** Vì sao duyệt sức chứa tăng dần trong phiên bản mảng một chiều của ba lô 0/1 có thể biến bài toán thành ba lô không giới hạn?

**Bài 6.** Một trạng thái có 20 tiền nhiệm hợp lệ nhưng vòng lặp chỉ duyệt 19. Điều kiện nào có thể cho phép bỏ tiền nhiệm còn lại mà vẫn đúng?

**Bài 7.** Vì sao top-down có memo thường không cần tính trạng thái không đạt tới từ trạng thái ban đầu, trong khi bottom-up có thể duyệt cả bảng?

**Bài 8.** Một DP có S trạng thái và E chuyển. Mỗi chuyển O(1). Hãy viết cận thời gian phù hợp khi duyệt danh sách cạnh chuyển.

**Bài 9.** Nếu một trạng thái bị loại vì “giá trị hiện tại kém”, cần chứng minh điều gì trước khi chấp nhận cắt tỉa?

**Bài 10.** Phân biệt trạng thái UNSEEN và DONE_UNREACHABLE trong memoization.

### Gợi ý đáp án

1. Nghiệm tối ưu có thể dùng mệnh giá bị bỏ qua. Khi đó vòng lặp không xét đầy đủ tập chuyển theo công thức truy hồi.
2. Không có tổ hợp 4 và 6 nào cộng thành 5. Với bài toán tối thiểu số đồng, dp[5] phải giữ giá trị INF hoặc cờ không đạt tới.
3. INF biểu diễn không có đường đi từ nguồn. Relax từ nó có thể tạo ứng viên giả hoặc gây tràn số khi cộng trọng số.
4. Dùng một mảng cờ computed riêng hoặc trạng thái memo nhiều giá trị; không suy ra đã tính chỉ từ giá trị dp bằng 0.
5. Giá trị dp[c - w_i] có thể đã chứa đóng góp của món i trong cùng lượt, nên món đó có thể được sử dụng lặp lại.
6. Chỉ khi có chứng minh tiền nhiệm đó không thể cải thiện kết quả, bị trội bởi ứng viên khác hoặc đã được gộp tương đương mà không mất nghiệm.
7. Top-down chỉ gọi các phụ thuộc từ trạng thái gốc nên các trạng thái không có đường gọi không được yêu cầu. Bottom-up thường duyệt một miền bảng cố định, kể cả ô không cần thiết.
8. \(O(S+E)\), nếu mỗi trạng thái và mỗi chuyển được xử lý trong thời gian hằng số.
9. Phải chứng minh mọi phần mở rộng của trạng thái bị loại không thể tạo ra nghiệm tốt hơn hoặc không thể ảnh hưởng đáp án; chỉ so sánh giá trị hiện tại là chưa đủ.
10. UNSEEN nghĩa là chưa thực hiện phép tính. DONE_UNREACHABLE nghĩa là đã tính và chứng minh không có lời giải đến trạng thái đó.

## Kết luận

Một lời giải quy hoạch động chỉ đúng khi vòng duyệt xét đầy đủ các chuyển cần thiết, giá trị tiền nhiệm được dùng đúng thứ tự và trạng thái không đạt tới không bị coi là một kết quả hợp lệ. Bỏ sót một chuyển có thể làm mất nghiệm tối ưu; khởi tạo hoặc kết hợp sai trạng thái không đạt tới có thể tạo ra nghiệm giả.

Hãy mô hình hóa DP bằng đồ thị trạng thái, xác định rõ cơ sở, tiền nhiệm, thứ tự và phần tử trung hòa. Trong mã, phân biệt chưa tính với không đạt tới, kiểm tra sentinel trước phép toán và chọn hướng vòng lặp theo ngữ nghĩa của bài toán. Cuối cùng, đếm cả trạng thái lẫn chuyển để kiểm tra độ phức tạp, rồi dùng các trường hợp biên và vét cạn nhỏ để tìm lỗi triển khai.
