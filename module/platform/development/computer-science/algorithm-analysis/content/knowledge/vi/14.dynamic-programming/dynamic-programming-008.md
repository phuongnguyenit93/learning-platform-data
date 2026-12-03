# Bộ nhớ bảng kết quả và ngăn xếp lời gọi

Quy hoạch động (Dynamic Programming — DP) lưu kết quả của các bài toán con để có thể dùng lại thay vì tính đi tính lại. Khi cài đặt DP theo kiểu đệ quy có ghi nhớ (top-down memoization), chương trình thường sử dụng đồng thời hai vùng bộ nhớ có vai trò khác nhau:

- **Bảng kết quả (memo table):** lưu kết quả của các trạng thái đã tính để những lời gọi sau có thể tra cứu.
- **Ngăn xếp lời gọi (call stack):** lưu trạng thái tạm thời của những lời gọi hàm chưa hoàn tất, chẳng hạn tham số, biến cục bộ và vị trí tiếp tục sau khi lời gọi con trả về.

Bảng kết quả có thể giữ dữ liệu trong suốt quá trình chạy, còn các khung ngăn xếp được thêm vào khi gọi hàm và được tháo ra khi hàm trả về. Vì vậy, khi phân tích bộ nhớ, phải tính riêng số trạng thái được lưu và số lời gọi có thể đang hoạt động đồng thời.

Bài học này so sánh bộ nhớ của memoization và quy hoạch động từ dưới lên (bottom-up tabulation), chỉ ra cách ước lượng bảng và stack, rồi xem xét các kỹ thuật giảm bộ nhớ mà vẫn giữ được kết quả cần thiết.

## 1. Hai vùng bộ nhớ có vòng đời khác nhau

Một lời gọi đệ quy thường tạo một **stack frame**. Khung này chứa thông tin cần để tiếp tục lời gọi sau khi các lời gọi con hoàn tất. Tùy ngôn ngữ và môi trường chạy, nó có thể chứa:

- Tham số và biến cục bộ.
- Địa chỉ hoặc thông tin quay về.
- Giá trị tạm được giữ qua lời gọi con.
- Thông tin quản lý lời gọi và dữ liệu thực thi khác.

Khi hàm gọi một hàm con, khung của hàm cha vẫn còn trên stack vì nó chưa hoàn tất. Khung con được đặt phía trên. Khi hàm con trả về, khung con được giải phóng và hàm cha tiếp tục.

Ngược lại, bảng memo lưu kết quả theo khóa trạng thái. Khi một trạng thái đã được tính, kết quả thường vẫn còn trong bảng cho đến khi bảng bị giải phóng hoặc chương trình kết thúc.

Có thể hình dung:

~~~text
Memo table — tồn tại qua nhiều lời gọi
+----------------------+
| state A -> result A  |
| state B -> result B  |
| state C -> result C  |
| ...                  |
+----------------------+

Call stack — chỉ giữ các lời gọi chưa hoàn tất
+----------------------+
| frame: solve(C)      |  <- đỉnh stack
+----------------------+
| frame: solve(B)      |
+----------------------+
| frame: solve(A)      |
+----------------------+
~~~

Bảng kết quả trả lời câu hỏi “đã tính những trạng thái nào và kết quả là gì?”. Stack trả lời câu hỏi “những lời gọi nào đang chờ hoàn tất?”. Hai vùng có thể cùng tăng theo \(n\), nhưng chúng biểu diễn hai loại trạng thái khác nhau.

## 2. Mô hình tổng bộ nhớ

Gọi:

- \(V\) là số trạng thái DP được lưu kết quả.
- \(B\) là dung lượng trung bình cần cho một mục trong bảng, gồm khóa và giá trị nếu dùng cấu trúc tra cứu.
- \(D\) là số khung lời gọi tối đa cùng hoạt động.
- \(F\) là dung lượng trung bình của một stack frame.
- \(S_{\mathrm{other}}\) là bộ nhớ phụ khác như mảng tạm, hàng đợi hoặc cấu trúc dữ liệu.

Một mô hình ước lượng là:

\[
S_{\mathrm{total}}
=
S_{\mathrm{memo}}+
S_{\mathrm{stack}}+
S_{\mathrm{other}}.
\]

Trong đó:

\[
S_{\mathrm{memo}}=O(VB),
\qquad
S_{\mathrm{stack}}=O(DF).
\]

Nếu mỗi mục bảng và mỗi khung có kích thước \(O(1)\), ta thường viết:

\[
\boxed{S_{\mathrm{total}}=O(V+D+S_{\mathrm{other}}).}
\]

Trong phân tích tiệm cận theo mô hình từ (word-RAM), các số nguyên, chỉ số và giá trị DP có kích thước một từ máy được xem là \(O(1)\). Nếu giá trị lưu là số nguyên rất lớn, chuỗi hoặc đối tượng có kích thước tăng theo đầu vào, phải tính thêm số bit hoặc dung lượng thực tế của mỗi mục.

Cũng cần phân biệt **số trạng thái có thể có** với **số trạng thái thực sự được tính**. Bảng mảng hai chiều có thể cấp phát đủ mọi ô, trong khi memoization bằng từ điển thường chỉ tạo mục cho trạng thái được truy cập. Khi đó, số mục thực tế có thể nhỏ hơn nhiều so với miền trạng thái đầy đủ.

## 3. Bảng kết quả phụ thuộc vào số trạng thái

Giả sử DP có trạng thái một chiều \(dp[i]\) với \(0\le i\le n\). Nếu mỗi trạng thái lưu một giá trị kích thước hằng số, bảng cần:

\[
S_{\mathrm{memo}}=\Theta(n).
\]

Nếu trạng thái có hai chỉ số \(dp[i][j]\), với \(0\le i\le n\) và \(0\le j\le m\), bảng đầy đủ có:

\[
(n+1)(m+1)=\Theta(nm)
\]

ô, nên bộ nhớ là \(\Theta(nm)\) khi mỗi ô có kích thước hằng số.

Một số ví dụ thường gặp:

| Kiểu trạng thái | Số ô tối đa | Bộ nhớ bảng |
|---|---:|---:|
| \(dp[i]\), \(0\le i\le n\) | \(n+1\) | \(O(n)\) |
| \(dp[i][j]\), \(0\le i\le n,0\le j\le m\) | \((n+1)(m+1)\) | \(O(nm)\) |
| \(dp[v]\) trên đồ thị \(V\) đỉnh | \(V\) | \(O(V)\) |
| Memo hóa chỉ các trạng thái đạt tới | \(V_{\mathrm{reachable}}\) | \(O(V_{\mathrm{reachable}})\) mục |

Nếu bảng được cấp phát dày, các trạng thái không đạt tới vẫn chiếm ô nhớ. Nếu dùng cấu trúc thưa, chỉ các trạng thái được lưu mới chiếm mục dữ liệu, nhưng mỗi mục có thể cần thêm chi phí quản lý khóa, con trỏ và vùng cấp phát.

## 4. Ngăn xếp phụ thuộc vào độ sâu, không phụ thuộc tổng số lời gọi

Gọi \(D\) là độ sâu lớn nhất của chuỗi lời gọi đang hoạt động. Trong thực thi đệ quy tuần tự, stack chỉ giữ các lời gọi chưa trả về trên đường đi hiện tại. Những nhánh đã hoàn tất được tháo khỏi stack.

Nếu mỗi khung có kích thước \(O(1)\), ta có:

\[
S_{\mathrm{stack}}=O(D).
\]

Không được thay \(D\) bằng tổng số lần hàm được gọi trong toàn bộ quá trình. Một thuật toán có thể tạo ra rất nhiều lời gọi theo thời gian nhưng chỉ giữ một đường đi lời gọi tại mỗi thời điểm.

Ví dụ Fibonacci đệ quy trực tiếp tạo số lời gọi tăng theo hàm mũ, nhưng độ sâu của một nhánh chỉ là \(O(n)\). Với thực thi tuần tự và mỗi khung \(O(1)\), stack space chỉ là \(O(n)\).

Nếu một lời gọi tạo ra hai nhánh và thực hiện chúng lần lượt, nhánh thứ hai chỉ bắt đầu sau khi nhánh thứ nhất trả về. Vì thế, độ sâu stack phụ thuộc nhánh đang hoạt động sâu nhất, không phải tổng số lời gọi của cả hai nhánh. Nếu các nhánh được khởi chạy đồng thời, phải phân tích riêng số tác vụ và khung còn được runtime giữ lại.

Nếu mỗi khung giữ một mảng hoặc dữ liệu cục bộ phụ thuộc kích thước, cần cộng dung lượng các khung cùng tồn tại thay vì chỉ đếm số khung:

\[
S_{\mathrm{stack}}
=
O\left(
\max_{\text{đường gọi hoạt động}}
\sum_{f}\operatorname{size}(f)
\right).
\]

Vì vậy, độ sâu là yếu tố chính khi khung có kích thước hằng số; nếu khung lớn hoặc thay đổi theo mức đệ quy, phải phân tích cả nội dung từng khung.

## 5. Ví dụ: Fibonacci với memoization

Xét Fibonacci dạng đệ quy có ghi nhớ:

~~~python
from functools import cache

@cache
def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)
~~~

Nếu gọi hàm với đối số \(n\ge0\), các trạng thái khác nhau là:

\[
fib(0),fib(1),\ldots,fib(n).
\]

Mỗi trạng thái được tính một lần; những lần gọi sau lấy kết quả đã lưu. Do đó:

\[
V=n+1,\qquad S_{\mathrm{memo}}=O(n).
\]

Để tính trạng thái \(fib(n)\), nhánh đầu tiên có thể đi qua:

\[
fib(n)\to fib(n-1)\to\cdots\to fib(1).
\]

Số khung đồng thời lớn nhất có bậc \(n\), nên:

\[
D=O(n),\qquad S_{\mathrm{stack}}=O(n).
\]

Tổng bộ nhớ phụ là:

\[
S_{\mathrm{total}}=O(n)+O(n)=O(n).
\]

Thời gian tính các trạng thái là \(O(n)\) nếu thao tác tra cứu và lưu trong cache có chi phí kỳ vọng \(O(1)\) và phép cộng được xem là thao tác hằng số.

Điều đáng chú ý: memoization loại bỏ phần lớn công việc lặp của Fibonacci trực tiếp, nhưng không loại bỏ độ sâu đệ quy. Bảng kết quả và stack đều có thể dùng \(O(n)\) bộ nhớ.

## 6. So sánh top-down memoization và bottom-up tabulation

Hai cách triển khai DP có thể tính cùng một tập trạng thái nhưng dùng bộ nhớ khác nhau.

**Top-down memoization:**

1. Bắt đầu từ trạng thái cần trả lời.
2. Gọi đệ quy đến các trạng thái tiên quyết.
3. Khi một trạng thái được tính xong, lưu kết quả vào memo.
4. Nếu trạng thái đã có trong memo, trả về ngay kết quả đã lưu.

Bộ nhớ thường gồm bảng memo và stack. Nếu chỉ một phần miền trạng thái có thể đạt tới, cách top-down có thể tránh cấp phát và tính các trạng thái không cần thiết.

**Bottom-up tabulation:**

1. Xác định thứ tự mà trạng thái tiên quyết được tính trước.
2. Khởi tạo các trạng thái cơ sở.
3. Duyệt theo thứ tự đó và điền bảng.
4. Trả về trạng thái đích.

Cách bottom-up thường không cần stack đệ quy. Tuy nhiên, nó có thể cấp phát cả bảng trạng thái, kể cả một số trạng thái không cần cho truy vấn cụ thể.

| Tiêu chí | Top-down memoization | Bottom-up tabulation |
|---|---|---|
| Cách duyệt | Theo lời gọi từ trạng thái đích | Theo thứ tự tính đã chọn |
| Lưu kết quả | Bảng memo hoặc cache | Bảng DP |
| Stack đệ quy | Có, phụ thuộc độ sâu | Thường không |
| Trạng thái không đạt tới | Có thể không được tính/lưu | Có thể vẫn được cấp phát và tính |
| Rủi ro bộ nhớ | Bảng cộng stack; độ sâu có thể lớn | Bảng có thể lớn, nhưng tránh stack đệ quy |
| Thuận lợi | Tự nhiên khi quan hệ đệ quy rõ và trạng thái đạt tới thưa | Dễ kiểm soát thứ tự, tránh giới hạn stack |

Không có cách nào luôn dùng ít bộ nhớ hơn. Cần xét số trạng thái thực tế, độ sâu phụ thuộc, cấu trúc bảng và yêu cầu khôi phục nghiệm.

## 7. Ví dụ: Fibonacci bottom-up và tối ưu bộ nhớ

Bản bottom-up lưu toàn bộ dãy:

~~~python
def fib_table(n):
    if n <= 1:
        return n

    dp = [0] * (n + 1)
    dp[1] = 1

    for i in range(2, n + 1):
        dp[i] = dp[i - 1] + dp[i - 2]

    return dp[n]
~~~

Bảng có \(n+1\) phần tử:

\[
S_{\mathrm{table}}=O(n).
\]

Vòng lặp không tạo lời gọi đệ quy, nên stack phụ do thuật toán dùng là \(O(1)\). Tổng bộ nhớ phụ vẫn là \(O(n)\).

Nhưng công thức chỉ cần hai giá trị trước đó. Ta có thể giữ hai biến:

~~~python
def fib_rolling(n):
    if n <= 1:
        return n

    prev, curr = 0, 1
    for _ in range(2, n + 1):
        prev, curr = curr, prev + curr

    return curr
~~~

Lúc này:

\[
S_{\mathrm{table}}=O(1),
\qquad
S_{\mathrm{stack}}=O(1).
\]

Thời gian vẫn \(O(n)\), nhưng bộ nhớ phụ giảm còn \(O(1)\). Kỹ thuật này chỉ đúng vì khi tính \(F(i)\), các giá trị cũ hơn \(F(i-2)\) không còn cần thiết.

## 8. Ví dụ: LCS cần bảng lớn nhưng không cần stack đệ quy

Bài toán dãy con chung dài nhất (Longest Common Subsequence — LCS) giữa hai chuỗi độ dài \(m\) và \(n\) có thể dùng trạng thái \(dp[i][j]\), biểu diễn độ dài LCS của hai tiền tố tương ứng.

Một công thức bottom-up phổ biến:

\[
dp[i][j]=
\begin{cases}
0,&i=0\text{ hoặc }j=0,\\
dp[i-1][j-1]+1,&x_i=y_j,\\
\max(dp[i-1][j],dp[i][j-1]),&x_i\ne y_j.
\end{cases}
\]

Có \((m+1)(n+1)\) trạng thái. Nếu lưu toàn bộ bảng:

\[
S_{\mathrm{table}}=O(mn).
\]

Vì triển khai bằng vòng lặp, không có stack đệ quy tăng theo kích thước đầu vào; stack phụ của vòng lặp là \(O(1)\) nếu tính các biến chỉ số và biến tạm.

Tuy nhiên, nếu chỉ cần độ dài LCS, mỗi hàng chỉ phụ thuộc hàng trước và ô bên trái trong hàng hiện tại. Có thể dùng hai hàng:

\[
S_{\mathrm{table}}=O(\min(m,n))
\]

bằng cách chọn chiều ngắn hơn làm số cột.

Nếu cần khôi phục chính chuỗi con chung, chỉ giữ hai hàng có thể không đủ thông tin để truy vết trực tiếp. Có thể lưu bảng đầy đủ, lưu hướng lựa chọn, hoặc dùng thuật toán chia để trị như Hirschberg để khôi phục nghiệm với bộ nhớ tuyến tính theo chiều ngắn hơn, đổi lại cách triển khai phức tạp hơn.

Ví dụ này cho thấy yêu cầu đầu ra ảnh hưởng đến bộ nhớ. Chỉ tính giá trị tối ưu có thể cần ít bộ nhớ hơn việc phải khôi phục cấu trúc nghiệm.

## 9. Tối ưu bảng bằng rolling array và thứ tự cập nhật

Nhiều công thức DP chỉ phụ thuộc một vài hàng hoặc cột trước đó. Nếu các trạng thái cũ không còn cần sau khi tính lớp mới, ta có thể tái sử dụng vùng nhớ.

Với DP phụ thuộc hai hàng liên tiếp:

~~~python
prev = [base_value] * width
curr = [base_value] * width

for i in range(1, height):
    for j in range(width):
        curr[j] = combine(prev, curr, i, j)

    prev, curr = curr, prev
~~~

Hai mảng có tổng \(O(width)\) ô thay vì bảng \(O(height \cdot width)\) ô.

Với bài toán ba lô 0/1, công thức:

\[
dp[i][w]
=
\max\bigl(dp[i-1][w],
dp[i-1][w-weight_i]+value_i\bigr)
\]

chỉ cần hàng trước. Có thể nén còn một mảng:

~~~python
dp = [0] * (capacity + 1)

for weight, value in items:
    for w in range(capacity, weight - 1, -1):
        dp[w] = max(dp[w], dp[w - weight] + value)
~~~

Duyệt dung lượng theo chiều giảm là điều quan trọng. Nó bảo đảm trạng thái ở vế phải vẫn thuộc lượt xử lý món đồ trước, nên mỗi món chỉ được dùng tối đa một lần. Nếu duyệt tăng, giá trị vừa cập nhật có thể được dùng lại ngay trong cùng lượt, làm thay đổi bài toán thành dạng cho phép dùng một món nhiều lần.

Rolling array giảm bộ nhớ nhưng có thể làm mất thông tin truy vết. Trước khi nén, hãy xác định chính xác những hàng, cột hoặc trạng thái cũ nào còn được công thức tương lai sử dụng.

## 10. Memoization thưa và chi phí của cấu trúc lưu trữ

Một miền trạng thái có thể rất lớn nhưng chỉ một phần nhỏ được truy cập từ trạng thái đích. Ví dụ, trạng thái có dạng \(dp[i][j]\) với \(O(n^2)\) cặp chỉ số, nhưng điều kiện của bài toán chỉ dẫn đến một tập nhỏ các cặp.

Nếu dùng bảng mảng cấp phát đầy đủ, bộ nhớ là \(O(n^2)\), bất kể bao nhiêu ô được dùng. Nếu dùng từ điển hoặc hash map để lưu các trạng thái đã tính, số mục có thể chỉ là \(V_{\mathrm{reachable}}\):

\[
S_{\mathrm{memo}}=O(V_{\mathrm{reachable}})
\]

khi mỗi mục có kích thước hằng số theo mô hình từ máy.

Đổi lại, cấu trúc thưa có chi phí quản lý cao hơn mảng liên tục: khóa, hash, con trỏ, metadata và cấp phát từng mục. Vì vậy:

- Mảng thường tiết kiệm chi phí trên mỗi trạng thái và có truy cập tuần tự tốt.
- Hash map linh hoạt khi trạng thái đạt tới thưa hoặc khóa không ánh xạ thuận tiện vào chỉ số liên tục.
- Tập trạng thái đạt tới có thể phụ thuộc đầu vào cụ thể; cần nêu rõ đang phân tích trường hợp nào.

Memoization thưa không tự động bảo đảm bộ nhớ nhỏ. Nếu mọi trạng thái đều đạt tới, số mục vẫn có thể bằng toàn bộ miền trạng thái, cộng thêm overhead của cấu trúc tra cứu.

## 11. Khôi phục nghiệm cần giữ lại thông tin nào?

Một số bài toán chỉ yêu cầu giá trị tối ưu, ví dụ độ dài LCS hoặc giá trị lớn nhất của ba lô. Bài toán khác yêu cầu cả đường đi, tập phần tử được chọn hoặc chuỗi thao tác tạo ra kết quả.

Để khôi phục nghiệm, có thể cần:

- Lưu bảng DP đầy đủ để lần ngược các trạng thái.
- Lưu một mảng cha hoặc quyết định tại mỗi trạng thái.
- Lưu một số checkpoint rồi tính lại các đoạn khi truy vết.
- Dùng phương pháp chia để trị để khôi phục nghiệm với bộ nhớ nhỏ hơn.

Ví dụ, nếu mỗi trạng thái lưu thêm một lựa chọn cha có kích thước hằng số, bộ nhớ vẫn là \(O(V)\), nhưng hệ số hằng số tăng. Nếu lưu toàn bộ bảng và mảng cha, phải cộng cả hai phần; chúng có thể cùng bậc \(O(V)\).

Không nên tuyên bố đã giảm bộ nhớ xuống \(O(1)\) chỉ vì giá trị DP được tính bằng vài biến nếu yêu cầu đầu ra vẫn cần truy vết toàn bộ nghiệm và thông tin truy vết chưa được tính vào phân tích.

## 12. Độ sâu đệ quy, giới hạn runtime và đệ quy đuôi

Một thuật toán top-down có thể cần độ sâu đệ quy \(D=\Theta(n)\) hoặc lớn hơn. Dù bảng memo chỉ cần \(O(V)\), stack vẫn có thể chạm giới hạn của ngôn ngữ hoặc môi trường chạy.

Ví dụ, một truy hồi tuyến tính:

\[
T(n)=T(n-1)+O(1)
\]

có độ sâu \(\Theta(n)\). Với đầu vào lớn, phiên bản đệ quy có thể tràn stack dù số trạng thái cần lưu không quá lớn.

Đệ quy đuôi có thể cho phép runtime tái sử dụng khung lời gọi, nhưng không phải ngôn ngữ hay trình thông dịch nào cũng bảo đảm tối ưu hóa lời gọi đuôi. Khi phân tích chương trình cụ thể, chỉ được tính stack \(O(1)\) nếu môi trường thực thi thật sự áp dụng tối ưu hóa đó.

Nếu cần tránh rủi ro giới hạn stack, có thể chuyển sang bottom-up hoặc dùng stack tường minh. Stack tường minh vẫn dùng bộ nhớ; nó chỉ giúp chương trình kiểm soát cấu trúc và vòng đời của các mục thay vì dựa vào call stack của runtime.

## 13. Quy trình phân tích bộ nhớ cho một bài toán DP

Khi đánh giá bộ nhớ, hãy thực hiện theo trình tự:

1. **Xác định miền trạng thái.** Mỗi trạng thái có bao nhiêu chỉ số và mỗi chỉ số có miền giá trị nào?
2. **Đếm trạng thái được lưu.** Bảng đầy đủ có bao nhiêu ô; memoization thực tế đạt tới bao nhiêu trạng thái?
3. **Ước lượng kích thước mỗi mục.** Giá trị, khóa và metadata có kích thước hằng số hay tăng theo đầu vào?
4. **Tính độ sâu lời gọi.** Tìm đường phụ thuộc dài nhất có thể đang hoạt động đồng thời.
5. **Ước lượng kích thước stack frame.** Xem biến cục bộ hoặc dữ liệu tạm có phụ thuộc kích thước hay không.
6. **Cộng bộ nhớ phụ khác.** Bao gồm hàng đợi, đồ thị, mảng tạm, bảng cha và dữ liệu khôi phục nghiệm.
7. **Kiểm tra khả năng nén.** Xác định công thức chỉ cần bao nhiêu lớp trạng thái trước đó.
8. **Kiểm tra yêu cầu đầu ra.** Nếu cần khôi phục nghiệm, tính cả thông tin truy vết hoặc chi phí tính lại.
9. **Nêu rõ mô hình.** Phân biệt auxiliary space với bộ nhớ đầu vào, bộ nhớ do runtime quản lý và dung lượng bit của giá trị lớn.

Có thể tóm tắt bằng công thức:

\[
S_{\mathrm{DP}}
=
S_{\mathrm{table}}
+
S_{\mathrm{stack}}
+
S_{\mathrm{auxiliary}}.
\]

Với top-down memoization, thường có:

\[
S_{\mathrm{DP}}=O(V+D)
\]

nếu mỗi mục bảng và mỗi stack frame có kích thước hằng số. Với bottom-up, stack đệ quy thường không xuất hiện, nhưng bảng có thể cần \(O(V)\) hoặc ít hơn nếu nén được các lớp trạng thái.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Bảng memo và call stack là cùng một vùng nhớ. | Memo lưu kết quả trạng thái; stack lưu các lời gọi chưa hoàn tất. |
| Có \(V\) trạng thái thì stack space là \(O(V)\). | Stack phụ thuộc độ sâu lời gọi \(D\), không phải tổng số trạng thái hay tổng số lần gọi. |
| Memoization loại bỏ toàn bộ bộ nhớ đệ quy. | Nó tránh tính lại trạng thái nhưng các lời gọi vẫn tạo stack frame. |
| Bottom-up luôn dùng ít bộ nhớ hơn top-down. | Bottom-up có thể cấp phát cả bảng; top-down có thể chỉ lưu trạng thái đạt tới, nhưng lại có stack. |
| Nén bảng luôn giữ được khả năng truy vết. | Rolling array có thể xóa thông tin cần để khôi phục nghiệm. |
| Chỉ tính số ô bảng, bỏ qua kích thước giá trị. | Số nguyên lớn, chuỗi hoặc đối tượng có thể chiếm bộ nhớ tăng theo đầu vào. |
| Đệ quy nhiều nhánh làm stack tăng bằng tổng số lời gọi. | Trong thực thi tuần tự, stack peak theo đường gọi sâu nhất; các nhánh đã hoàn tất được giải phóng. |
| Đệ quy đuôi luôn dùng stack \(O(1)\). | Chỉ đúng khi runtime hoặc trình biên dịch thực hiện tối ưu hóa lời gọi đuôi. |
| Memoization thưa luôn nhỏ hơn bảng mảng. | Nếu hầu hết trạng thái đều đạt tới, hash map có thể tốn thêm overhead đáng kể. |

Khi phân tích bộ nhớ của DP, hãy đếm riêng số kết quả cần lưu và số lời gọi chưa hoàn tất. Bảng memo phản ánh số trạng thái được ghi nhớ; call stack phản ánh độ sâu của đường phụ thuộc đang được xử lý. Bottom-up có thể bỏ stack đệ quy, còn rolling array có thể giảm bảng nếu các trạng thái cũ không còn cần. Lựa chọn cuối cùng phải giữ đủ thông tin cho giá trị đầu ra và yêu cầu khôi phục nghiệm của bài toán.
