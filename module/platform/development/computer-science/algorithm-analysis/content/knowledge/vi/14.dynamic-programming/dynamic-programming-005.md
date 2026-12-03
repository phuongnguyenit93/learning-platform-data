# Ghi nhớ kết quả và bảo đảm mỗi trạng thái chỉ được tính hữu ích một lần

Một thuật toán đệ quy có thể giải cùng một bài toán con nhiều lần. Chẳng hạn, khi tính Fibonacci theo công thức \(F(n)=F(n-1)+F(n-2)\), lời gọi tính \(F(n-2)\) xuất hiện trực tiếp ở một nhánh và lại xuất hiện bên trong lời gọi tính \(F(n-1)\). Những phép tính lặp lại này làm số lời gọi tăng rất nhanh dù chỉ có một số lượng nhỏ giá trị Fibonacci khác nhau cần tìm.

Quy hoạch động khắc phục vấn đề bằng cách nhận diện các bài toán con trùng nhau, lưu kết quả của mỗi trạng thái sau lần tính đầu tiên và dùng lại kết quả đó ở những lần gặp sau. Cách làm này gọi là **ghi nhớ kết quả** (memoization). Để đạt hiệu quả, ta cần định nghĩa trạng thái chính xác, tạo khóa lưu trữ duy nhất cho mỗi trạng thái và bảo đảm các phụ thuộc được giải theo một thứ tự hợp lệ.

## 1. Trạng thái là gì?

Một trạng thái (state) mô tả đầy đủ một bài toán con mà thuật toán cần giải. Trạng thái thường được biểu diễn bằng một hoặc nhiều tham số.

Ví dụ:

- \(F(i)\): giá trị Fibonacci tại vị trí \(i\).
- \(D(i,j)\): chi phí nhỏ nhất để xử lý hai tiền tố có độ dài \(i\) và \(j\).
- \(W(i,c)\): giá trị tốt nhất có thể đạt được khi xét \(i\) món đồ với sức chứa còn lại \(c\).
- \(P(r,c)\): số cách đi đến ô hàng \(r\), cột \(c\) trong một bảng.

Một định nghĩa trạng thái tốt phải chứa mọi thông tin có thể làm thay đổi kết quả của bài toán con. Nếu hai lời gọi có cùng khóa trạng thái nhưng thực tế cần trả về kết quả khác nhau do một tham số bị bỏ sót, memoization sẽ dùng nhầm kết quả.

Chẳng hạn, nếu kết quả phụ thuộc cả vị trí hiện tại và số tài nguyên còn lại, chỉ dùng vị trí làm khóa là không đủ. Trạng thái phải chứa cả hai:

\[
S=(\text{position},\text{remaining})
\]

Ngược lại, không nên đưa vào trạng thái những thông tin không ảnh hưởng đến kết quả, vì điều đó tạo ra nhiều khóa khác nhau cho cùng một bài toán con và làm giảm khả năng dùng lại kết quả.

## 2. Bài toán con trùng lặp và ý tưởng ghi nhớ

Một bài toán có cấu trúc quy hoạch động thường có hai đặc điểm:

1. **Bài toán con trùng lặp:** quá trình giải có thể yêu cầu cùng một trạng thái từ nhiều đường đi khác nhau.
2. **Cấu trúc con phù hợp:** kết quả bài toán lớn có thể được xây dựng từ kết quả của các trạng thái nhỏ hơn.

Memoization lưu kết quả theo trạng thái. Khi thuật toán gặp một trạng thái:

- Nếu trạng thái đã có kết quả trong bộ nhớ đệm, trả về kết quả đó ngay.
- Nếu chưa có, giải các trạng thái phụ thuộc, kết hợp kết quả, lưu lại rồi trả về.

Nhờ vậy, mỗi trạng thái được tính đầy đủ một lần trong một lần chạy tuần tự với bộ nhớ đệm không bị xóa. Các lần gặp lại chỉ tra cứu và lấy kết quả đã lưu.

Điều này không có nghĩa hàm chỉ được gọi một lần cho mỗi trạng thái. Hàm có thể được gọi nhiều lần, nhưng sau lần tính đầu tiên, những lần gọi tiếp theo chỉ thực hiện tra cứu. Cũng cần phân biệt số lần tính trạng thái với số cạnh phụ thuộc được duyệt: một trạng thái có thể có nhiều trạng thái con và mỗi quan hệ phụ thuộc vẫn cần được xử lý.

## 3. Mẫu thuật toán đệ quy có memoization

Một mẫu tổng quát có thể viết như sau:

    function solve(state):
        if memo contains state:
            return memo[state]

        if state is a base case:
            result = base_value(state)
            memo[state] = result
            return result

        result = combine(
            solve(child_1(state)),
            solve(child_2(state)),
            ...
        )

        memo[state] = result
        return result

Trong đó:

- state là khóa đại diện cho bài toán con.
- Trường hợp cơ sở trả lời trực tiếp mà không cần phân rã thêm.
- memo lưu kết quả đã tính.
- child_i(state) xác định các trạng thái phụ thuộc.
- combine ghép các kết quả con theo quy tắc của bài toán.

Điều kiện quan trọng là các lời gọi con phải tiến đến trường hợp cơ sở. Thông thường ta chứng minh điều này bằng một đại lượng giảm nghiêm ngặt, chẳng hạn chỉ số \(i\), tổng số phần tử còn lại hoặc tổng tài nguyên còn lại.

## 4. Ví dụ: Fibonacci từ đệ quy ngây thơ đến memoization

Định nghĩa Fibonacci:

\[
F(0)=0,\qquad F(1)=1
\]

và với \(n\geq2\):

\[
F(n)=F(n-1)+F(n-2)
\]

### Đệ quy không ghi nhớ

    function fib(n):
        if n <= 1:
            return n
        return fib(n - 1) + fib(n - 2)

Nhiều nhánh cùng yêu cầu các giá trị như \(F(n-2)\), \(F(n-3)\), nên cùng một trạng thái bị tính lại. Số lời gọi tăng theo hàm mũ; một cận thường dùng là \(O(2^n)\).

### Đệ quy có ghi nhớ

    memo = {0: 0, 1: 1}

    function fib(n):
        if memo contains n:
            return memo[n]

        value = fib(n - 1) + fib(n - 2)
        memo[n] = value
        return value

Khi tính fib(n), thuật toán chỉ cần các trạng thái \(0,1,\ldots,n\). Hai trạng thái cơ sở được nạp sẵn; mỗi trạng thái lớn hơn 1 được tính một lần, lưu lại, và các lần gọi sau chỉ tra cứu trong memo.

Có \(n+1\) trạng thái và mỗi trạng thái có tối đa hai phụ thuộc. Nếu tra cứu, cộng và lưu một kết quả có chi phí hằng số, ta có:

\[
T(n)=\Theta(n)
\]

Bộ nhớ lưu kết quả là \(\Theta(n)\). Độ sâu lời gọi đệ quy lớn nhất cũng là \(\Theta(n)\), nên stack đệ quy cần thêm \(\Theta(n)\) bộ nhớ trong cách cài đặt này.

### Cài đặt lặp

    function fib_iterative(n):
        if n <= 1:
            return n

        previous = 0
        current = 1
        for i = 2 to n:
            next_value = previous + current
            previous = current
            current = next_value
        return current

Cách lặp chỉ giữ hai giá trị trước đó, nên thời gian \(\Theta(n)\) và bộ nhớ phụ \(\Theta(1)\), nếu chỉ cần giá trị cuối. Ví dụ này cho thấy memoization loại bỏ phép tính lặp; sau đó có thể tiếp tục tối ưu bộ nhớ bằng cách chỉ giữ những trạng thái còn cần dùng.

## 5. Bảo đảm mỗi trạng thái được tính một lần

Để bảo đảm tính một lần, cần giữ một số bất biến:

**Khóa trạng thái đầy đủ.** Hai bài toán con chỉ dùng chung một mục memo nếu chúng thực sự tương đương và luôn có cùng kết quả.

**Kiểm tra bộ nhớ đệm trước khi tính.** Việc kiểm tra phải diễn ra trước các lời gọi con, nếu không thuật toán vẫn có thể giải lại toàn bộ cây lời gọi.

**Chỉ lưu kết quả đã hoàn tất.** Chỉ ghi kết quả vào memo sau khi các phụ thuộc đã được giải và phép kết hợp đã hoàn thành.

**Không xóa kết quả còn cần dùng.** Nếu bộ nhớ đệm bị xóa hoặc loại bỏ mục cũ, trạng thái đó có thể phải tính lại.

**Dùng cách kiểm tra sự tồn tại chính xác.** Giá trị hợp lệ có thể là 0, false, chuỗi rỗng hoặc null tùy bài toán. Không nên dùng một phép kiểm tra đúng/sai đơn giản nếu nó nhầm “chưa lưu” với “đã lưu kết quả bằng giá trị rỗng”.

Ví dụ, cách kiểm tra sau có thể sai nếu kết quả bằng 0:

    if memo[state]:
        return memo[state]

Nên kiểm tra khóa có tồn tại hay không:

    if memo contains state:
        return memo[state]

Hoặc dùng một dấu hiệu riêng như NOT_COMPUTED mà không trùng với bất kỳ kết quả hợp lệ nào.

## 6. Phân tích thời gian theo số trạng thái và số phụ thuộc

Gọi:

- \(S\) là tập các trạng thái có thể đạt tới từ trạng thái ban đầu.
- \(V=|S|\) là số trạng thái có thể đạt tới.
- \(E\) là tổng số quan hệ phụ thuộc được duyệt giữa các trạng thái.

Nếu mỗi trạng thái được tính một lần, mỗi lần tra cứu memo có chi phí hằng số trung bình và mỗi quan hệ phụ thuộc được xử lý với chi phí hằng số, tổng thời gian là:

\[
T=O(V+E)
\]

Đây là cách nhìn qua đồ thị trạng thái: mỗi trạng thái là một đỉnh, mỗi quan hệ “cần kết quả trạng thái con” là một cạnh có hướng. Thuật toán duyệt các trạng thái đạt tới và xử lý các cạnh phụ thuộc của chúng.

Nếu mỗi trạng thái \(s\) có chi phí cục bộ \(c(s)\), và mỗi cạnh phụ thuộc có chi phí \(w(e)\), mô hình tổng quát hơn là:

\[
T=O\left(
\sum_{s\in S}c(s)+
\sum_{e\in E}w(e)
\right)
\]

Ví dụ, nếu có \(n\) trạng thái và mỗi trạng thái xét tối đa hai trạng thái con, thì \(V=O(n)\), \(E=O(n)\), nên thời gian là \(O(n)\). Nếu mỗi trạng thái phải duyệt \(n\) lựa chọn, số cạnh có thể lên đến \(O(n^2)\); memoization không tự làm phần chuyển trạng thái này thành tuyến tính.

Do đó, phát biểu “mỗi trạng thái chỉ tính một lần” chưa đủ để kết luận thuật toán có thời gian \(O(V)\). Cần tính cả số chuyển tiếp, chi phí tạo khóa, tra cứu, kết hợp và xử lý dữ liệu ở mỗi trạng thái.

## 7. Ví dụ: đếm đường đi trên lưới

Cho một lưới có \(r\) hàng và \(c\) cột. Từ ô \((i,j)\), chỉ được đi xuống hoặc sang phải. Một số ô có thể là chướng ngại vật. Ta cần đếm số đường đi từ ô trên cùng bên trái đến ô dưới cùng bên phải.

Định nghĩa trạng thái:

\[
P(i,j)=\text{số đường đi từ }(i,j)\text{ đến }(r,c)
\]

Nếu ô hiện tại là chướng ngại vật, không có đường đi:

\[
P(i,j)=0
\]

Nếu đang ở đích:

\[
P(r,c)=1
\]

Với ô còn lại:

\[
P(i,j)=P(i+1,j)+P(i,j+1)
\]

Trong đó chỉ cộng những ô con còn nằm trong lưới.

### Memoization từ đích

    memo = empty_map()

    function paths(i, j):
        if outside_grid(i, j):
            return 0
        if blocked(i, j):
            return 0
        if i == r and j == c:
            return 1

        state = (i, j)
        if memo contains state:
            return memo[state]

        result = paths(i + 1, j) + paths(i, j + 1)
        memo[state] = result
        return result

Mỗi ô có thể là một trạng thái, nên có tối đa \(rc\) trạng thái. Mỗi trạng thái có tối đa hai cạnh phụ thuộc. Vì vậy, nếu phép cộng và tra cứu có chi phí hằng số:

\[
T(r,c)=O(rc)
\]

Bộ nhớ memo là \(O(rc)\). Độ sâu đệ quy lớn nhất không vượt quá \(r+c-1\), vì mỗi bước làm tăng một trong hai tọa độ và không thể đi ngược lại. Do đó stack có cận \(O(r+c)\).

Nếu lưới có nhiều chướng ngại vật hoặc chỉ một vùng nhỏ có thể đi tới đích, cách ghi nhớ từ trên xuống có thể chỉ tính những trạng thái thực sự được yêu cầu. Tuy nhiên, trong trường hợp xấu nhất vẫn có thể đạt đến mọi ô.

## 8. Ghi nhớ từ trên xuống và lập bảng từ dưới lên

Memoization thường được gọi là cách tiếp cận **từ trên xuống** (top-down): bắt đầu ở trạng thái cần trả lời, rồi đệ quy đến các trạng thái phụ thuộc. **Lập bảng từ dưới lên** (tabulation) giải các trạng thái theo thứ tự sao cho mọi trạng thái con cần thiết đã có kết quả.

Với Fibonacci:

| Tiêu chí | Memoization | Tabulation |
|---|---|---|
| Cách bắt đầu | Gọi trạng thái \(F(n)\) | Khởi tạo \(F(0),F(1)\) |
| Thứ tự tính | Theo nhu cầu của lời gọi | Theo thứ tự chỉ số tăng dần |
| Trạng thái không cần đến | Có thể không tính | Thường vẫn điền các ô trong bảng đã chọn |
| Stack đệ quy | Có thể cần | Không cần đệ quy |
| Bộ nhớ | Memo lưu các trạng thái đã tính | Bảng lưu các trạng thái được lập |

Tabulation cho Fibonacci:

    function fib_table(n):
        if n <= 1:
            return n

        dp[0] = 0
        dp[1] = 1
        for i = 2 to n:
            dp[i] = dp[i - 1] + dp[i - 2]
        return dp[n]

Cả hai cách đều tính mỗi trạng thái trong bảng một lần. Khác biệt nằm ở thứ tự duyệt, trạng thái nào được tính và cách quản lý stack. Có thể tối ưu tabulation xuống hai biến như ví dụ trước nếu chỉ cần kết quả cuối.

## 9. Đồ thị trạng thái và thứ tự phụ thuộc

Có thể mô hình hóa quy hoạch động bằng một đồ thị có hướng:

- Mỗi đỉnh đại diện cho một trạng thái.
- Cạnh \(s\to t\) biểu thị trạng thái \(s\) cần kết quả của trạng thái \(t\).
- Các đỉnh cơ sở có kết quả được xác định trực tiếp.

Trong quy hoạch động thông thường, quan hệ phụ thuộc phải có thứ tự giải hợp lệ. Một cách phổ biến là mỗi chuyển tiếp làm giảm một đại lượng đo tiến độ, như số phần tử còn lại hoặc tổng chỉ số. Khi đó đồ thị phụ thuộc không có chu trình và có thể được sắp xếp theo thứ tự tô pô.

Memoization không tự giải quyết một chu trình phụ thuộc. Nếu solve(A) gọi solve(B) và solve(B) lại gọi solve(A) trước khi trạng thái A được lưu kết quả, đệ quy có thể lặp vô hạn. Với đồ thị có chu trình, cần mô hình hóa bài toán khác, dùng thuật toán đồ thị thích hợp hoặc có cơ chế trạng thái đang xử lý nếu mục tiêu chỉ là phát hiện chu trình.

Một cách cài đặt có thể lưu ba trạng thái:

- UNSEEN: chưa bắt đầu tính.
- IN_PROGRESS: đang tính và chưa có kết quả hoàn chỉnh.
- DONE: đã tính xong và có kết quả trong memo.

Nếu gặp lại một trạng thái IN_PROGRESS, ta phát hiện một chu trình trong đường phụ thuộc hiện tại. Việc phát hiện này giúp báo lỗi hoặc chuyển sang thuật toán xử lý chu trình phù hợp; không được trả về một giá trị giả như thể trạng thái đã hoàn tất.

## 10. Chọn khóa memo chính xác

Khóa memo phải xác định duy nhất bài toán con. Với trạng thái một chiều, khóa có thể là một số nguyên. Với trạng thái nhiều chiều, khóa có thể là bộ giá trị:

\[
K=(i,j,k)
\]

Ví dụ, trong bài toán ba tham số, nếu kết quả phụ thuộc vị trí \(i\), tài nguyên \(j\) và chế độ \(k\), cả ba thành phần phải có trong khóa.

Một số lỗi thiết kế khóa thường gặp:

- Bỏ sót tham số ảnh hưởng kết quả.
- Dùng đối tượng có thể thay đổi làm khóa, khiến giá trị băm hoặc phép so sánh thay đổi sau khi lưu.
- Chuẩn hóa hai trạng thái khác nhau thành cùng một khóa.
- Tạo khóa chuỗi theo cách nhập nhằng, chẳng hạn nối các số mà không có dấu phân cách.
- Dùng dữ liệu toàn cục thay đổi theo thời gian nhưng không đưa phiên bản hoặc trạng thái liên quan vào khóa.

Nếu trạng thái có nhiều chiều nhưng miền giá trị nhỏ và liên tục, mảng nhiều chiều có thể tra cứu nhanh và tiết kiệm chi phí tạo khóa. Nếu trạng thái thưa hoặc chỉ một phần nhỏ được đạt tới, bảng băm thường thuận tiện hơn.

## 11. Giá trị được ghi nhớ phải có thể dùng lại an toàn

Memoization giả định kết quả của một trạng thái ổn định trong phạm vi lần chạy đang xét. Nếu hàm phụ thuộc vào dữ liệu bên ngoài thay đổi, thời gian hệ thống, số ngẫu nhiên hoặc trạng thái toàn cục, cùng một khóa có thể cho kết quả khác nhau ở hai lần gọi.

Ví dụ, một hàm có dạng:

    function solve(i):
        return data[i] + global_offset

Nếu global_offset thay đổi giữa các lần gọi nhưng khóa chỉ là i, kết quả lưu trước đó có thể không còn đúng. Có hai cách xử lý:

- Đưa mọi thông tin ảnh hưởng kết quả vào trạng thái hoặc khóa.
- Giới hạn thời gian sống của memo sao cho dữ liệu bên ngoài không thay đổi trong suốt thời gian dùng kết quả.

Hàm được memoize nên có hành vi xác định theo trạng thái. Các thao tác phụ như ghi log, gửi thông điệp, cập nhật bộ đếm hoặc sửa dữ liệu có thể không được lặp lại khi trả về từ cache. Nếu các tác dụng phụ là một phần bắt buộc của thuật toán, không thể thay lời gọi bằng kết quả đã lưu mà không điều chỉnh thiết kế.

Nếu kết quả là một đối tượng có thể thay đổi, cần chú ý aliasing: nhiều lời gọi có thể nhận cùng tham chiếu đến một đối tượng trong memo. Việc một bên sửa đối tượng có thể làm thay đổi kết quả mà bên khác sử dụng. Có thể lưu giá trị bất biến, sao chép khi trả về hoặc quản lý quyền sửa đổi rõ ràng.

## 12. Phân tích bộ nhớ của memoization

Nếu có \(V\) trạng thái được lưu và mỗi kết quả cùng khóa chiếm dung lượng bị chặn bởi hằng số, bảng memo dùng \(O(V)\) bộ nhớ. Nhưng trong thực tế, cần xét thêm:

- Kích thước khóa và giá trị lưu.
- Cấu trúc dữ liệu của bảng băm hoặc mảng.
- Các đối tượng được giữ tham chiếu từ kết quả.
- Stack đệ quy lớn nhất.
- Các bảng hoặc mảng phụ khác của thuật toán.

Nếu mỗi trạng thái lưu kết quả kích thước \(q(s)\), bộ nhớ memo có thể được mô tả:

\[
M_{\text{memo}}=
O\left(\sum_{s\in S}q(s)\right)
\]

Trong cách memoization đệ quy, tổng bộ nhớ phụ còn bao gồm stack:

\[
M_{\text{aux}}=
M_{\text{memo}}+M_{\text{stack}}+M_{\text{other}}
\]

Ví dụ Fibonacci lưu \(n+1\) số nên có \(O(n)\) mục memo; stack sâu \(O(n)\). Nếu chỉ cần kết quả cuối, tabulation với hai biến có thể giảm bộ nhớ phụ xuống \(O(1)\).

## 13. Memoization khi có giới hạn bộ nhớ đệm

Cam kết “mỗi trạng thái chỉ tính một lần” dựa trên việc kết quả vẫn còn trong bộ nhớ đệm cho đến khi các lần dùng lại kết thúc. Nếu dùng cache có giới hạn dung lượng và loại bỏ mục cũ (chẳng hạn LRU), một trạng thái đã bị loại có thể phải tính lại.

Khi đó, memoization vẫn có thể giảm công việc đáng kể, nhưng không còn bảo đảm mỗi trạng thái chỉ được tính đúng một lần. Cần cân nhắc:

- Bộ nhớ cần thiết để giữ toàn bộ trạng thái đạt tới.
- Chi phí tính lại nếu một mục bị loại.
- Tần suất và thứ tự truy cập trạng thái.
- Khả năng tính theo thứ tự để giải phóng các kết quả không còn cần.

Tabulation đôi khi giúp giảm bộ nhớ bằng cách chỉ giữ một vài lớp trạng thái trước đó. Ví dụ, nếu trạng thái hàng \(i\) chỉ phụ thuộc hàng \(i-1\), có thể dùng hai hàng thay vì lưu toàn bộ bảng. Việc tối ưu này chỉ hợp lệ khi không cần truy xuất lại những trạng thái cũ cho các bước sau.

## 14. Memoization và thực thi đồng thời

Trong một chương trình tuần tự, kiểm tra cache, tính trạng thái và lưu kết quả theo trình tự thường đủ để bảo đảm một trạng thái được tính một lần. Trong môi trường đa luồng, hai luồng có thể cùng kiểm tra một khóa chưa tồn tại rồi cùng bắt đầu tính trạng thái đó.

Nếu yêu cầu tránh tính trùng trong môi trường đồng thời, cần cơ chế đồng bộ phù hợp, chẳng hạn:

- Khóa theo từng trạng thái.
- Lưu một đối tượng tương lai hoặc promise để các luồng cùng chờ một phép tính.
- Đưa trạng thái vào hàng đợi duy nhất để một worker xử lý.

Cơ chế này cần xử lý cả lỗi và hủy tác vụ để trạng thái không bị kẹt ở IN_PROGRESS. Đồng bộ cũng có chi phí; khi phân tích hiệu năng song song, phải tính cả tranh chấp khóa, thời gian chờ và truyền thông.

## 15. Quy trình thiết kế một bài toán có memoization

Khi chuyển một thuật toán đệ quy sang quy hoạch động có ghi nhớ, hãy thực hiện:

1. **Xác định bài toán con:** viết rõ đầu vào nào xác định một lời gọi.
2. **Thiết kế trạng thái:** giữ đủ tham số ảnh hưởng kết quả, loại bỏ tham số dư thừa.
3. **Viết quan hệ chuyển:** xác định các trạng thái con và cách kết hợp kết quả.
4. **Xác định trường hợp cơ sở:** bảo đảm mọi đường phụ thuộc đều đi đến trạng thái đã biết.
5. **Chọn cấu trúc memo:** mảng nếu miền trạng thái dày và có chỉ số phù hợp; bảng băm nếu trạng thái thưa hoặc nhiều chiều.
6. **Kiểm tra cache trước khi tính:** phân biệt rõ chưa có kết quả với kết quả hợp lệ bằng 0 hoặc giá trị rỗng.
7. **Lưu sau khi tính hoàn tất:** không đánh dấu một trạng thái là DONE trước khi các phụ thuộc đã được giải.
8. **Đếm trạng thái và chuyển tiếp:** ước lượng \(V\), \(E\), chi phí mỗi trạng thái và mỗi cạnh.
9. **Tính bộ nhớ:** cộng memo, stack, dữ liệu phụ và kích thước thực của giá trị.
10. **Kiểm tra tính ổn định:** bảo đảm kết quả chỉ phụ thuộc trạng thái và không bị tác dụng phụ làm sai khi dùng lại.
11. **So sánh với tabulation:** nếu cần giảm stack hoặc bộ nhớ, tìm thứ tự lặp và các lớp trạng thái có thể nén.

## 16. Những lỗi thường gặp

**Định nghĩa trạng thái thiếu tham số.** Hai bài toán con khác nhau bị gộp chung, dẫn đến trả về kết quả sai.

**Lưu kết quả sau khi tính nhưng quên kiểm tra trước khi gọi đệ quy.** Cây lời gọi vẫn được mở rộng như cách đệ quy ngây thơ.

**Dùng giá trị kết quả để kiểm tra cache.** Kết quả bằng 0 hoặc false có thể bị hiểu nhầm là chưa tính.

**Cho rằng số trạng thái quyết định toàn bộ thời gian.** Mỗi trạng thái có thể có rất nhiều chuyển tiếp hoặc phép xử lý cục bộ tốn kém.

**Không có đại lượng giảm hoặc thứ tự phụ thuộc hợp lệ.** Các trạng thái có thể gọi vòng lại nhau trước khi được lưu hoàn chỉnh.

**Nhầm số lần gọi với số lần tính.** Hàm có thể được gọi nhiều lần cho cùng trạng thái; memoization giảm số lần tính đầy đủ chứ không loại bỏ mọi lần tra cứu.

**Dùng cache có giới hạn nhưng vẫn khẳng định mỗi trạng thái tính một lần.** Mục bị loại có thể được tính lại.

**Memoize hàm có tác dụng phụ hoặc kết quả thay đổi theo biến ngoài.** Dùng lại giá trị cũ có thể làm sai hành vi chương trình.

## 17. Bài tập tự kiểm tra

**Bài 1.** Trong Fibonacci có memoization, những trạng thái nào có thể được tính khi yêu cầu \(F(6)\)?

Đáp án: \(F(0),F(1),\ldots,F(6)\). Có 7 trạng thái; mỗi trạng thái được tính tối đa một lần nếu memo giữ kết quả.

**Bài 2.** Nếu có \(V\) trạng thái đạt tới và mỗi trạng thái có tối đa 3 chuyển tiếp, mỗi chuyển tiếp xử lý trong thời gian hằng số, thời gian là bao nhiêu?

Đáp án: \(O(V+E)\), với \(E\leq3V\), nên \(O(V)\).

**Bài 3.** Một trạng thái có kết quả hợp lệ bằng 0. Vì sao kiểm tra sự thật của giá trị lưu có thể sai?

Đáp án: Vì giá trị 0 có thể bị xem như dấu hiệu chưa lưu. Cần kiểm tra sự tồn tại của khóa hoặc dùng một sentinel riêng.

**Bài 4.** Trong bài toán đường đi trên lưới \(r\times c\), có tối đa bao nhiêu trạng thái và bao nhiêu chuyển tiếp?

Đáp án: Tối đa \(rc\) trạng thái. Mỗi trạng thái có tối đa hai chuyển tiếp, nên tổng số chuyển tiếp là \(O(rc)\).

**Bài 5.** Một hàm đệ quy có memo nhưng hai lời gọi đồng thời cùng gặp một khóa chưa có trong cache. Có thể xảy ra điều gì?

Đáp án: Cả hai có thể cùng tính trạng thái đó. Muốn tránh tính trùng trong môi trường đồng thời cần đồng bộ hoặc cơ chế chia sẻ một phép tính đang diễn ra.

## 18. Kết luận

Memoization giúp quy hoạch động tránh giải lại những bài toán con trùng lặp. Khi trạng thái được định nghĩa đầy đủ, mỗi trạng thái đạt tới được lưu sau lần tính đầu tiên và cache không bị xóa, các lần gặp sau chỉ cần tra cứu kết quả. Với chi phí tra cứu và chuyển tiếp hằng số, thời gian thường được phân tích theo số trạng thái và số quan hệ phụ thuộc: \(O(V+E)\).

Để bảo đảm kết quả đúng và hiệu quả, cần kiểm tra khóa trạng thái, trường hợp cơ sở, thứ tự phụ thuộc, cách nhận biết mục cache và bộ nhớ cực đại. Memoization là một cách tổ chức việc giải bài toán con; tabulation là lựa chọn thay thế khi cần kiểm soát thứ tự tính, tránh stack đệ quy hoặc giảm lượng bộ nhớ phải giữ.
