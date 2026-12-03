# Lỗi bỏ qua vòng duyệt chuyển trạng thái hoặc dữ liệu không đạt tới

Trong quy hoạch động, một trạng thái thường có nhiều cách chuyển đến hoặc chuyển đi. Thuật toán phải xét đầy đủ các chuyển tiếp hợp lệ để không bỏ sót một lời giải tốt hơn. Đồng thời, không phải mọi trạng thái trong miền chỉ số đều có thể đạt tới từ trạng thái ban đầu. Nếu xử lý một trạng thái không thể đạt tới như thể nó có giá trị hợp lệ, chương trình có thể tạo ra kết quả giả.

Hai lỗi này thường xuất hiện cùng nhau: vòng lặp duyệt chuyển tiếp bị thiếu hoặc có điều kiện dừng sai; trạng thái không đạt tới lại được khởi tạo bằng một giá trị có vẻ hợp lệ. Để tránh chúng, cần mô hình hóa rõ tập trạng thái, tập chuyển tiếp, trạng thái khởi đầu và điều kiện đạt tới.

## 1. Trạng thái và chuyển trạng thái

Một mô hình quy hoạch động cần xác định:

- **Trạng thái:** biểu diễn một bài toán con cụ thể.
- **Trạng thái khởi đầu:** trạng thái hoặc tập trạng thái mà lời giải bắt đầu từ đó.
- **Chuyển tiếp hợp lệ:** những trạng thái có thể được đi tới từ một trạng thái hiện tại.
- **Điều kiện cơ sở:** trạng thái có lời giải trực tiếp.
- **Thứ tự tính:** bảo đảm giá trị của các trạng thái phụ thuộc đã sẵn sàng trước khi được sử dụng.

Có thể biểu diễn các trạng thái và chuyển tiếp bằng một đồ thị có hướng. Mỗi đỉnh là một trạng thái; cạnh \(u\to v\) biểu diễn rằng thuật toán có thể chuyển từ \(u\) sang \(v\). Trong nhiều bài toán quy hoạch động, đồ thị này là DAG (đồ thị có hướng không chu trình), vì mỗi chuyển tiếp làm tiến triển một tham số như chỉ số, số vật đã xét hoặc lượng tài nguyên đã sử dụng.

Gọi \(\mathcal S\) là miền trạng thái có thể có và \(\mathcal R\subseteq\mathcal S\) là tập trạng thái đạt tới từ trạng thái khởi đầu bằng các chuyển tiếp hợp lệ. Nói chung:

\[
|\mathcal R|\leq|\mathcal S|
\]

Một bảng có thể chứa nhiều ô hơn số trạng thái thực sự cần xử lý. Phân biệt hai tập này giúp tránh tính sai độ phức tạp và tránh sử dụng giá trị của trạng thái không có đường đi hợp lệ.

## 2. Vòng duyệt chuyển trạng thái có vai trò gì?

Giả sử trạng thái \(s\) có tập lựa chọn hợp lệ \(\mathrm{Next}(s)\). Một bước quy hoạch động thường cập nhật trạng thái đích bằng cách kết hợp giá trị hiện tại với mọi chuyển tiếp hợp lệ:

\[
dp[v]\gets
\operatorname{combine}\big(dp[v],dp[u],w(u,v)\big)
\]

Vòng duyệt phải xét toàn bộ các chuyển tiếp mà công thức trạng thái yêu cầu.

Pseudocode tổng quát:

    for each state u in processingOrder:
        if u is unreachable:
            continue

        for each valid transition (u, v):
            candidate = extend(dp[u], cost(u, v))
            dp[v] = combine(dp[v], candidate)

Vòng lặp trong là nơi thuật toán xét các lựa chọn. Nếu bỏ qua vòng này, chỉ xét một phần lựa chọn, đặt sai cận vòng lặp hoặc thoát sớm, kết quả có thể không còn tối ưu hoặc thậm chí không tìm được lời giải dù lời giải tồn tại.

### 2.1. Bỏ sót một chuyển tiếp có thể bỏ sót lời giải tối ưu

Giả sử một trạng thái \(u\) có ba cách chuyển đến \(v_1,v_2,v_3\). Nếu vòng lặp chỉ xét \(v_1,v_2\), lời giải tốt nhất đi qua \(v_3\) sẽ không bao giờ được ghi nhận.

Một số nguyên nhân thường gặp:

- Vòng lặp dùng cận trên thiếu một giá trị, chẳng hạn dừng trước lựa chọn cuối.
- Chỉ xét một nhánh trong công thức có nhiều trường hợp.
- Dùng lệnh break khi chỉ một lựa chọn không hợp lệ, dù các lựa chọn sau vẫn có thể hợp lệ.
- Dùng lệnh continue sai vị trí khiến cả một nhóm chuyển tiếp bị bỏ qua.
- Cập nhật trạng thái đích trước khi duyệt hết các nguồn có thể đi tới nó.
- Duyệt theo thứ tự không phù hợp, khiến một trạng thái được xử lý trước khi các giá trị phụ thuộc đã hoàn tất.

Cần phân biệt break và continue. Continue bỏ qua phần còn lại của lượt hiện tại rồi chuyển sang ứng viên kế tiếp. Break kết thúc toàn bộ vòng lặp hiện tại. Chỉ dùng break khi đã chứng minh mọi ứng viên tiếp theo cũng không thể tạo ra chuyển tiếp hợp lệ.

### 2.2. Phải duyệt đúng miền lựa chọn

Ví dụ, một trạng thái biểu diễn tổng \(x\) trong bài toán đổi tiền có thể thử từng đồng tiền \(c\) thỏa \(c\leq x\). Vòng lặp phải xét tất cả mệnh giá hợp lệ:

    for each coin c:
        if c <= x:
            update state x from state x - c

Nếu vòng lặp dừng ở một phần danh sách mệnh giá hoặc bỏ qua một mệnh giá có thể dùng, thuật toán có thể báo không có cách đổi hoặc trả số đồng nhiều hơn tối ưu.

Cận vòng lặp phải xuất phát từ định nghĩa chuyển trạng thái. Không nên chọn cận chỉ vì nó làm mã ngắn hơn hoặc vì một ví dụ thử nghiệm nhỏ vẫn cho kết quả đúng.

## 3. Trạng thái không đạt tới là gì?

Một trạng thái không đạt tới là trạng thái thuộc miền mô hình nhưng không có chuỗi chuyển tiếp hợp lệ từ bất kỳ trạng thái khởi đầu nào đến nó.

Ví dụ, xét bài toán đường đi trên đồ thị. Ta cần tìm đường đi từ đỉnh nguồn \(s\). Một đỉnh \(v\) có thể tồn tại trong đồ thị nhưng không có đường đi từ \(s\) đến \(v\). Đỉnh đó là không đạt tới trong truy vấn hiện tại.

Trong quy hoạch động cũng có thể gặp các tình huống:

- Một ô của bảng nằm ngoài miền trạng thái hợp lệ theo ràng buộc.
- Một ô hợp lệ về chỉ số nhưng không thể được sinh ra từ trạng thái khởi đầu.
- Một trạng thái có thể đạt tới về mặt cấu trúc nhưng chưa được tính tại thời điểm đang xét.
- Một trạng thái đã được tính và xác định là không có lời giải hợp lệ.

Các tình huống này không giống nhau. Đặc biệt, **chưa được tính** không đồng nghĩa với **không đạt tới**. Nếu dùng cùng một giá trị đánh dấu cho cả hai mà không có cờ trạng thái riêng, memoization có thể bỏ qua việc tính cần thiết hoặc lặp lại không cần thiết.

### 3.1. Ba trạng thái cần phân biệt trong memoization

Một cách quản lý rõ ràng là dùng ba trạng thái:

| Trạng thái đánh dấu | Ý nghĩa |
|---|---|
| UNVISITED | Chưa tính trạng thái này |
| VISITING | Đang tính, hữu ích để phát hiện chu trình trong mô hình cần DAG |
| DONE | Đã tính xong; kết quả có thể hợp lệ hoặc không thể đạt tới |

Kết quả của trạng thái DONE có thể là một giá trị đặc biệt biểu diễn không có lời giải. Không được dùng riêng giá trị số 0 để biểu diễn chưa tính nếu 0 cũng là một kết quả hợp lệ.

Trong đồ thị phụ thuộc là DAG, trạng thái VISITING không nên được gặp lại qua một đường đi tạo chu trình. Nếu gặp, có thể mô hình chuyển tiếp không phải DAG hoặc thuật toán đang xử lý sai giả định về thứ tự.

## 4. Dùng giá trị khởi tạo phù hợp cho trạng thái không đạt tới

Giá trị khởi tạo phải phù hợp với phép tối ưu.

### 4.1. Bài toán tối thiểu hóa

Nếu cần tìm chi phí nhỏ nhất, có thể khởi tạo:

\[
dp[v]=+\infty,\quad v\ne source
\]

cho mọi trạng thái chưa có đường đi. Trạng thái nguồn có chi phí 0:

\[
dp[source]=0
\]

Khi có đường đi mới, cập nhật:

\[
dp[v]=\min(dp[v],dp[u]+w(u,v))
\]

Tuy nhiên, phải kiểm tra \(dp[u]\) khác \(+\infty\) trước khi cộng. Trong chương trình số nguyên, cộng một giá trị lớn giả lập vô cực có thể gây tràn số.

### 4.2. Bài toán tối đa hóa

Nếu cần tìm giá trị lớn nhất, có thể khởi tạo:

\[
dp[v]=-\infty,\quad v\text{ chưa đạt tới}
\]

và đặt giá trị cơ sở thích hợp cho trạng thái khởi đầu. Khi có một ứng viên hợp lệ:

\[
dp[v]=\max(dp[v],dp[u]+w(u,v))
\]

Nếu khởi tạo mọi trạng thái bằng 0, chương trình có thể coi một trạng thái không đạt tới như một trạng thái có giá trị 0. Điều này đặc biệt nguy hiểm khi bài toán cho phép giá trị âm hoặc yêu cầu phân biệt không có đường đi với đường đi có chi phí 0.

### 4.3. Bài toán tồn tại hoặc đếm cách

Với bài toán kiểm tra có tồn tại cách đạt tổng \(x\) hay không, trạng thái thường là boolean:

\[
reachable[0]=true
\]

Các trạng thái còn lại ban đầu là false. Chỉ khi có một chuyển tiếp từ trạng thái đã đạt tới thì mới đánh dấu trạng thái đích là true.

Với bài toán đếm số cách, 0 có ý nghĩa tự nhiên là chưa có cách nào được ghi nhận. Nhưng cần xác định rõ trạng thái cơ sở, ví dụ có đúng một cách tạo tổng 0 bằng cách không chọn phần tử nào. Khi đó:

\[
ways[0]=1
\]

và các trạng thái khác khởi tạo bằng 0. Không nên nhầm 0 cách với trạng thái chưa được tính trong memoization; hai khái niệm này cần được phân biệt bằng cờ hoặc cấu trúc lưu riêng.

## 5. Ví dụ: đổi tiền với trạng thái không đạt tới

Cho tập mệnh giá nguyên dương \(C=\{c_1,c_2,\ldots,c_k\}\). Cần tìm số đồng ít nhất để tạo tổng nguyên không âm \(x\), giả sử mỗi mệnh giá được dùng không giới hạn.

Định nghĩa:

\[
dp[x]=\text{số đồng ít nhất để tạo tổng }x
\]

Trạng thái cơ sở:

\[
dp[0]=0
\]

Các trạng thái khác ban đầu là vô cực vì chưa biết cách tạo tổng đó. Chuyển trạng thái:

\[
dp[x]=\min_{\substack{c\in C,\ c\leq x\\dp[x-c]<+\infty}}
\left(dp[x-c]+1\right)
\]

Nếu không có mệnh giá nào tạo ra một trạng thái tiền nhiệm đạt tới, giữ \(dp[x]=+\infty\).

Chỉ được dùng ứng viên \(x-c\) nếu trạng thái đó đạt tới.

Pseudocode:

    dp[0] = 0
    for x from 1 to target:
        dp[x] = INF

        for each coin c:
            if c <= x and dp[x - c] != INF:
                dp[x] = min(dp[x], dp[x - c] + 1)

Nếu mệnh giá là \(\{4,6\}\), các tổng 1, 2, 3, 5, 7 không đạt tới. Nếu chương trình khởi tạo tất cả \(dp[x]=0\), nó sẽ coi những tổng này như đã tạo được với 0 đồng. Nếu chương trình tính INF+1 mà không kiểm tra, có thể xảy ra tràn số hoặc tạo ra một giá trị giả.

Có \(X+1\) trạng thái tiềm năng cho tổng từ 0 đến \(X\). Mỗi trạng thái xét tối đa \(k\) mệnh giá, mỗi chuyển tiếp tốn \(O(1)\). Vì vậy cận thời gian của cách duyệt bảng là:

\[
O(Xk)
\]

Một số trạng thái không đạt tới vẫn được vòng lặp bottom-up kiểm tra. Nếu dùng top-down có ghi nhớ bắt đầu từ trạng thái đích, chương trình chỉ thăm các trạng thái phụ thuộc đạt tới. Thời gian thực tế của top-down phụ thuộc số trạng thái và chuyển tiếp thực sự được duyệt.

## 6. Ví dụ: đường đi dài nhất trên DAG

Cho đồ thị có hướng không chu trình \(G=(V,E)\), trọng số cạnh \(w(u,v)\), và đỉnh nguồn \(s\). Cần tìm đường đi có tổng trọng số lớn nhất từ \(s\) đến từng đỉnh có thể đạt tới.

Khởi tạo:

\[
dp[s]=0
\]

\[
dp[v]=-\infty,\quad v\ne s
\]

Duyệt các đỉnh theo thứ tự tô-pô. Với mỗi đỉnh \(u\), nếu \(dp[u]\ne-\infty\), duyệt mọi cạnh đi ra:

\[
dp[v]=\max(dp[v],dp[u]+w(u,v))
\]

Pseudocode:

    compute a topological order of G
    dp[v] = -INF for every vertex v
    dp[source] = 0

    for u in topologicalOrder:
        if dp[u] == -INF:
            continue

        for each edge (u, v) leaving u:
            dp[v] = max(dp[v], dp[u] + weight(u, v))

Đỉnh không đạt tới từ nguồn vẫn nằm trong thứ tự tô-pô, nhưng bị bỏ qua vì giá trị là \(-\infty\). Việc bỏ qua ở đây là đúng: không có đường đi hợp lệ để mở rộng từ đỉnh đó.

Nếu bỏ điều kiện kiểm tra và dùng một giá trị khởi tạo 0, thuật toán có thể tạo đường đi bắt đầu từ một đỉnh không liên quan đến nguồn, dẫn đến kết quả sai.

### 6.1. Vì sao phải duyệt đúng thứ tự?

Một đỉnh chỉ được xử lý sau khi mọi đỉnh có cạnh đi vào nó đã có cơ hội cập nhật giá trị. Thứ tự tô-pô bảo đảm điều đó trong DAG.

Nếu duyệt tùy ý, một đỉnh có thể được xử lý trước khi nhận được giá trị tốt nhất từ các tiền nhiệm. Khi đó, các cạnh đi ra của nó được mở rộng bằng giá trị cũ, và nếu không có cơ chế xử lý lại thì kết quả có thể sai.

Với thứ tự tô-pô, mỗi đỉnh được xử lý một lần và mỗi cạnh được xét một lần. Thời gian là:

\[
O(|V|+|E|)
\]

Không gian lưu đồ thị và mảng \(dp\) là \(O(|V|+|E|)\), trong đó \(O(|V|)\) dành cho giá trị trạng thái và thứ tự tô-pô.

## 7. Top-down và bottom-up xử lý trạng thái không đạt tới khác nhau ra sao?

### 7.1. Top-down với memoization

Top-down bắt đầu từ trạng thái đích cần tính và lần theo các phụ thuộc. Nếu một trạng thái không thể được gọi đến từ trạng thái ban đầu, nó thường không được tính.

Ưu điểm là tránh xử lý những vùng không cần thiết của miền trạng thái. Tuy nhiên, cần đánh dấu riêng trạng thái chưa tính và trạng thái đã tính nhưng không có lời giải.

Một cách thiết kế:

    function solve(s):
        if s is a base state:
            return baseValue(s)

        if status[s] == DONE:
            return memo[s]

        if status[s] == VISITING:
            handleUnexpectedCycle()

        status[s] = VISITING
        answer = baseOrNeutralValue

        for each valid transition from s:
            candidate = solve(dependency)
            answer = combine(answer, candidate)

        memo[s] = answer
        status[s] = DONE
        return answer

Nếu đồ thị phụ thuộc có chu trình, cần xác định bài toán có cho phép chu trình hay không và dùng thuật toán phù hợp. Không thể mặc nhiên áp dụng memoization đệ quy như với DAG.

### 7.2. Bottom-up với bảng

Bottom-up thường điền các ô theo thứ tự đã chọn. Nó có thể duyệt cả trạng thái không đạt tới, nhưng phải dùng giá trị khởi tạo biểu diễn đúng trạng thái chưa có lời giải.

Ưu điểm là không cần stack đệ quy và dễ dự đoán số ô được duyệt. Nhược điểm là có thể làm việc thừa nếu miền trạng thái lớn nhưng chỉ một phần nhỏ đạt tới.

### 7.3. So sánh

| Khía cạnh | Top-down có ghi nhớ | Bottom-up |
|---|---|---|
| Phạm vi thường xử lý | Trạng thái đạt tới từ truy vấn | Miền trạng thái được vòng lặp duyệt |
| Trạng thái không đạt tới | Thường không được gọi | Có thể được duyệt nhưng phải giữ giá trị không khả thi |
| Phân biệt chưa tính | Cần cờ hoặc sentinel riêng | Thường khởi tạo bảng trước khi điền |
| Thứ tự | Theo lời gọi phụ thuộc | Theo thứ tự vòng lặp/tô-pô |
| Rủi ro phổ biến | Nhầm chưa tính với không có lời giải | Dùng giá trị mặc định như kết quả hợp lệ |

Không có cách nào luôn tốt hơn. Cần chọn dựa trên mật độ trạng thái đạt tới, chi phí quản lý và độ sâu đệ quy.

## 8. Cách kiểm tra vòng duyệt có bỏ sót chuyển tiếp hay không

Một cách kiểm tra hiệu quả là quay lại định nghĩa toán học của trạng thái.

Với mỗi trạng thái \(s\):

1. Liệt kê tất cả lựa chọn theo đề bài.
2. Chuyển mỗi lựa chọn thành một trạng thái phụ thuộc hoặc trạng thái kế tiếp.
3. Loại các lựa chọn vi phạm ràng buộc.
4. Xác định chính xác miền mà vòng lặp phải duyệt.
5. So sánh từng nhánh trong công thức với từng nhánh trong mã.
6. Kiểm tra cận vòng lặp ở giá trị nhỏ nhất và lớn nhất.
7. Kiểm tra việc bỏ qua một ứng viên có ảnh hưởng đến các ứng viên sau hay không.

Ví dụ, nếu công thức có hai trường hợp “chọn” và “không chọn”, mã phải xét cả hai khi cả hai đều hợp lệ. Nếu có \(k\) lựa chọn, vòng lặp phải duyệt đủ \(k\) lựa chọn hợp lệ, không phải chỉ lựa chọn đầu tiên hoặc một mẫu đại diện.

### 8.1. Bất biến vòng lặp

Có thể dùng bất biến để lập luận vòng lặp đúng. Ví dụ, sau khi đã duyệt \(j\) lựa chọn đầu tiên, giá trị \(dp[v]\) phải là kết quả tốt nhất trong số các cách đi đến \(v\) sử dụng những lựa chọn đã duyệt.

Khi kết thúc vòng lặp, mọi lựa chọn hợp lệ đã được xét, nên \(dp[v]\) là kết quả tốt nhất trên toàn bộ tập lựa chọn.

Nếu vòng lặp dừng sớm, bất biến chỉ chứng minh kết quả tốt nhất trên phần đã duyệt, không chứng minh tối ưu trên toàn bộ bài toán.

## 9. Phân tích độ phức tạp khi có trạng thái không đạt tới

Gọi:

- \(S\): tổng số trạng thái tiềm năng.
- \(R\): số trạng thái thực sự được xử lý; với top-down, đây thường là số trạng thái đạt tới từ trạng thái truy vấn khi lần theo các phụ thuộc.
- \(d(s)\): số chuyển tiếp được xét từ trạng thái \(s\).
- \(E_R=\sum_{s\in R}d(s)\): tổng số chuyển tiếp được duyệt từ các trạng thái đã xử lý.

Nếu mỗi chuyển tiếp tốn \(O(1)\), top-down có memoization thường có thời gian:

\[
O(R+E_R)
\]

Nếu mỗi trạng thái có tối đa \(D\) chuyển tiếp:

\[
O(RD)
\]

Bottom-up có thể duyệt toàn bộ \(S\) trạng thái và toàn bộ các ứng viên chuyển tiếp tương ứng. Khi đó, cần dùng số trạng thái và số chuyển tiếp đã thực sự quét, có thể lớn hơn \(R\) và \(E_R\).

Nếu mỗi trạng thái được lưu một giá trị kích thước cố định, bộ nhớ bảng thường là \(O(S)\) nếu cấp phát toàn bảng, hoặc \(O(R)\) nếu dùng cấu trúc thưa chỉ lưu trạng thái đã đạt tới. Top-down còn cần stack tỷ lệ với độ sâu phụ thuộc lớn nhất.

Không nên lấy \(R\) làm số trạng thái trong phân tích bottom-up nếu mã vẫn duyệt mọi ô. Ngược lại, không cần tính các trạng thái không bao giờ được tạo ra trong top-down nếu chúng không được xử lý.

## 10. Những lỗi thường gặp và cách sửa

**Bỏ sót một nhánh chuyển trạng thái.** Đối chiếu công thức với mã và bảo đảm mọi lựa chọn hợp lệ đều có mặt trong vòng duyệt.

**Dùng cận vòng lặp sai.** Kiểm tra các trường hợp biên như chỉ có một lựa chọn, lựa chọn cuối cùng hoặc miền rỗng.

**Dùng break thay cho continue.** Chỉ thoát vòng lặp khi đã chứng minh không còn ứng viên sau nào hợp lệ.

**Khởi tạo trạng thái tối thiểu hóa bằng 0.** Dùng \(+\infty\) cho trạng thái chưa đạt tới và kiểm tra trước khi cộng.

**Khởi tạo trạng thái tối đa hóa bằng 0.** Dùng \(-\infty\) nếu giá trị hợp lệ có thể âm và cần phân biệt không có đường đi.

**Nhầm chưa tính với không đạt tới.** Dùng cờ UNVISITED/DONE hoặc cấu trúc tương đương, không dựa vào một giá trị có thể là đáp án hợp lệ.

**Duyệt sai thứ tự phụ thuộc.** Với DP trên DAG, dùng thứ tự tô-pô hoặc chứng minh thứ tự vòng lặp phù hợp.

**Đếm sai độ phức tạp.** Phân biệt trạng thái tiềm năng, trạng thái đạt tới và trạng thái thật sự được vòng lặp duyệt.

**Không kiểm tra tràn số với vô cực giả lập.** Chọn sentinel an toàn và kiểm tra trước phép cộng hoặc nhân.

## 11. Quy trình phân tích và sửa lỗi

Khi nghi ngờ thuật toán bỏ qua chuyển tiếp hoặc xử lý dữ liệu không đạt tới, hãy làm theo trình tự:

1. **Viết lại định nghĩa trạng thái.** Nêu rõ mỗi tham số và miền giá trị.
2. **Xác định trạng thái khởi đầu.** Chỉ rõ trạng thái nào có giá trị cơ sở hợp lệ.
3. **Liệt kê chuyển tiếp đầy đủ.** Với mỗi trạng thái, ghi tất cả lựa chọn và điều kiện hợp lệ.
4. **Xác định trạng thái đạt tới.** Tìm các trạng thái có thể đi đến từ trạng thái khởi đầu.
5. **Chọn biểu diễn không đạt tới.** Dùng boolean, \(+\infty\), \(-\infty\) hoặc giá trị tùy bài toán.
6. **Tách chưa tính và không có lời giải.** Dùng cờ trạng thái riêng trong memoization khi cần.
7. **Kiểm tra vòng lặp.** Đối chiếu cận, nhánh điều kiện, break, continue và thứ tự cập nhật.
8. **Kiểm tra thứ tự xử lý.** Bảo đảm các phụ thuộc có kết quả trước khi trạng thái hiện tại dùng chúng.
9. **Tính độ phức tạp theo công việc thực tế.** Đếm trạng thái và chuyển tiếp được duyệt, không chỉ đếm kích thước bảng.
10. **Thử các trường hợp biên.** Có đường đi, không có đường đi, chỉ một chuyển tiếp, nhiều lựa chọn, miền rỗng và giá trị âm nếu được phép.

## 12. Bài tập tự luyện

1. Trong bài toán đổi tiền với mệnh giá \(\{4,6\}\), những tổng nào từ 0 đến 7 không đạt tới? Vì sao cần kiểm tra trạng thái trước khi cộng 1?
2. Một trạng thái có 5 chuyển tiếp hợp lệ, nhưng vòng lặp chỉ duyệt 4 lựa chọn. Hãy mô tả dạng lỗi kết quả có thể xuất hiện.
3. Một bài toán tối đa hóa khởi tạo mọi trạng thái bằng 0. Hãy tạo ví dụ có trọng số âm khiến kết quả sai và đề xuất cách khởi tạo.
4. Trong DP trên DAG, vì sao một đỉnh không đạt tới từ nguồn vẫn có thể xuất hiện trong thứ tự tô-pô?
5. Giải thích sự khác nhau giữa UNVISITED, VISITING, DONE và trạng thái DONE nhưng không có lời giải.
6. Một bảng có \(S\) trạng thái tiềm năng nhưng chỉ \(R\) trạng thái đạt tới. So sánh cách tính thời gian top-down với bottom-up.
7. Khi nào break có thể bỏ sót chuyển tiếp hợp lệ? Hãy nêu điều kiện cần chứng minh trước khi dùng.
8. Với một vòng lặp duyệt các lựa chọn, hãy viết một bất biến mô tả ý nghĩa của kết quả sau khi đã xét \(j\) lựa chọn đầu tiên.

Trong quy hoạch động, tính đúng đắn phụ thuộc vào việc duyệt đủ mọi chuyển tiếp hợp lệ và xử lý đúng các trạng thái không đạt tới. Vòng lặp phải phản ánh đầy đủ công thức chuyển; giá trị khởi tạo phải phân biệt rõ chưa có lời giải với một kết quả hợp lệ. Khi mô hình hóa tập trạng thái, kiểm tra đường đi từ trạng thái khởi đầu và đếm đúng công việc thực tế, ta tránh được cả lỗi bỏ sót lời giải lẫn việc tạo ra kết quả từ dữ liệu không thể đạt tới.
