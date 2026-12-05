# Chi phí tra cứu bộ nhớ đệm bằng mảng, bảng băm hoặc cây

Quy hoạch động tránh tính lại cùng một trạng thái bằng cách lưu kết quả đã tính. Trong cách ghi nhớ kết quả đệ quy (memoization), mỗi lời gọi trước hết tra cứu khóa trạng thái trong bộ nhớ đệm; nếu đã có kết quả thì trả về ngay, còn nếu chưa có thì giải các trạng thái con, tính kết quả rồi lưu lại. Trong cách lập bảng từ dưới lên (tabulation), thuật toán cũng đọc và ghi các ô trạng thái, chỉ khác ở thứ tự tính toán.

Chi phí tra cứu vì vậy là một phần của thời gian chạy. Một trạng thái có thể chỉ được tính một lần nhưng được tra cứu nhiều lần từ các trạng thái khác. Nếu tra cứu bằng chỉ số mảng, thao tác thường có chi phí hằng số. Nếu dùng bảng băm, chi phí kỳ vọng thường là hằng số theo các giả định về hàm băm và tải bảng. Nếu dùng cây tìm kiếm cân bằng, mỗi lần tra cứu thường tốn thời gian logarit theo số khóa đang lưu. Lựa chọn cấu trúc dữ liệu có thể làm thay đổi cận thời gian, bộ nhớ và cả tính đơn giản của việc biểu diễn trạng thái.

Bài học thuộc chương **Quy hoạch động** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần đánh giá thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất, đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta tập trung vào chi phí tra cứu bộ nhớ đệm bằng mảng, bảng băm và cây. Sau bài học, người học có thể:

- Giải thích vì sao chi phí tra cứu trạng thái ảnh hưởng đến độ phức tạp của quy hoạch động.
- Phân tích chi phí truy cập trực tiếp bằng mảng.
- Phân biệt chi phí kỳ vọng và trường hợp xấu nhất của bảng băm.
- Xác định cận tra cứu bằng cây tìm kiếm cân bằng và cây không cân bằng.
- Chọn cấu trúc lưu cache theo miền trạng thái dày, thưa và yêu cầu thứ tự.
- Tính tổng thời gian từ số trạng thái, số lần chuyển trạng thái và chi phí mỗi lần tra cứu.
- Phân tích bộ nhớ lưu trạng thái, khóa, kết quả và chi phí khởi tạo.

## 1. Bộ nhớ đệm trong quy hoạch động

Một bài toán quy hoạch động thường có thể biểu diễn bằng:

- **Trạng thái:** mô tả phần bài toán cần giải, chẳng hạn vị trí, số tài nguyên còn lại hoặc một tập tham số.
- **Chuyển trạng thái:** cách tính kết quả của trạng thái hiện tại từ một số trạng thái nhỏ hơn.
- **Giá trị trạng thái:** kết quả đã tính, như chi phí nhỏ nhất, số cách hoặc giá trị lớn nhất.
- **Điều kiện cơ sở:** giá trị của các trạng thái nhỏ nhất.

Trong memoization, bộ nhớ đệm ánh xạ khóa trạng thái sang giá trị đã tính. Mã giả tổng quát:

~~~text
DP(state):
    if state is a base state:
        return base_value(state)

    if cache contains state:
        return cached value

    answer = combine(DP(next_state) for each transition)
    store answer under state
    return answer
~~~

Mỗi lần kiểm tra xem cache có chứa trạng thái hoặc lấy giá trị theo khóa là một thao tác tra cứu. Phép gán kết quả là thao tác ghi hoặc cập nhật. Nếu cùng một trạng thái được yêu cầu từ nhiều nhánh, tra cứu giúp phát hiện kết quả đã có và tránh giải lại trạng thái đó.

Tabulation thường dùng mảng hoặc bảng có chỉ số xác định:

~~~text
dp[0] = base_value
for state in increasing_order:
    dp[state] = combine(dp[predecessor] for each predecessor)
~~~

Mặc dù không có bước kiểm tra cache như trong đệ quy, mỗi lần đọc một ô trạng thái vẫn là một lần truy cập cấu trúc lưu trữ. Vì vậy, phân tích chi phí tra cứu áp dụng cho cả hai cách triển khai.

## 2. Mô hình chi phí và số lần truy cập

Gọi:

- \(S\): số trạng thái phân biệt thực sự được tính hoặc lưu.
- \(Q\): tổng số lần tra cứu khóa, bao gồm cả lần tìm thấy và không tìm thấy.
- \(U\): số lần ghi hoặc cập nhật kết quả.
- \(L(S)\): cận chi phí của một lần tra cứu khi cấu trúc đang lưu tối đa \(S\) khóa.
- \(W(S)\): cận chi phí của một lần ghi hoặc cập nhật.

Một mô hình tổng quát cho phần chi phí quản lý cache là:

\[
T_{\text{cache}}=O(Q\,L(S)+U\,W(S))
\]

Ngoài ra còn có chi phí tính toán tại mỗi trạng thái và chi phí duyệt các chuyển trạng thái. Nếu mỗi trạng thái có tối đa \(d\) chuyển, tổng số lần yêu cầu trạng thái con thường không vượt quá \(dS\), cộng các lần gọi ban đầu hoặc truy cập khác. Khi đó \(Q=O(dS)\).

Nếu \(d\) là hằng số, số lần tra cứu là \(O(S)\). Nhưng kết luận tổng thời gian là \(O(S)\) chỉ đúng khi chi phí mỗi lần tra cứu và ghi cũng là \(O(1)\) theo mô hình đang dùng. Nếu mỗi lần tra cứu tốn \(O(\log S)\), tổng phần tra cứu có thể là \(O(S\log S)\).

Trong phần tiếp theo, ta giả sử các giá trị trạng thái và kết quả có kích thước cố định để tập trung vào chi phí cấu trúc dữ liệu. Nếu khóa hoặc kết quả có độ dài biến đổi, cần tính thêm chi phí xử lý chúng.

## 3. Tra cứu trực tiếp bằng mảng

Nếu trạng thái có thể ánh xạ trực tiếp sang một chỉ số nguyên trong một miền liên tục, mảng là lựa chọn tự nhiên:

~~~text
if known[state]:
    return dp[state]

answer = solve_subproblems(state)
dp[state] = answer
known[state] = true
return answer
~~~

Trong mô hình RAM với chỉ số nằm trong giới hạn hợp lệ, đọc hoặc ghi một ô mảng có chi phí \(O(1)\). Do đó:

\[
L_{\text{array}}(S)=O(1),\qquad
W_{\text{array}}(S)=O(1)
\]

Đây là truy cập trực tiếp: địa chỉ ô được tính từ địa chỉ đầu mảng và độ lệch của chỉ số.

### 3.1. Ví dụ: dãy Fibonacci

Xét:

\[
F(0)=0,\quad F(1)=1,\quad
F(n)=F(n-1)+F(n-2)
\]

Memoization dùng mảng:

~~~text
Fib(n):
    if n <= 1:
        return n
    if known[n]:
        return dp[n]
    dp[n] = Fib(n - 1) + Fib(n - 2)
    known[n] = true
    return dp[n]
~~~

Các trạng thái cần tính là \(0,1,\ldots,n\), nên có \(S=n+1\) trạng thái. Mỗi trạng thái không phải cơ sở thực hiện hai lần tra cứu trạng thái con, một lần ghi kết quả và một số phép toán hằng số. Vì vậy:

\[
Q=O(n),\quad U=O(n)
\]

Với truy cập mảng \(O(1)\), tổng thời gian là:

\[
T(n)=O(n)
\]

Bộ nhớ cache là \(O(n)\), ngoài ra còn có ngăn xếp đệ quy \(O(n)\) trong cách cài đặt đệ quy trực tiếp. Nếu dùng vòng lặp từ dưới lên, có thể chỉ giữ hai giá trị gần nhất và giảm bộ nhớ phụ xuống \(O(1)\).

### 3.2. Ánh xạ trạng thái nhiều chiều

Một trạng thái có thể gồm nhiều tham số, chẳng hạn \(dp[i][j]\). Nếu:

\[
0\leq i\leq n,\qquad 0\leq j\leq W
\]

ta có thể dùng mảng hai chiều kích thước \((n+1)\times(W+1)\). Truy cập một ô có chi phí \(O(1)\) khi số chiều cố định.

Nếu cần biểu diễn bằng mảng một chiều, có thể ánh xạ:

\[
\operatorname{index}(i,j)=i(W+1)+j
\]

Mỗi cặp \((i,j)\) có một chỉ số riêng trong đoạn từ 0 đến \((n+1)(W+1)-1\). Phép nhân và cộng số nguyên có chi phí hằng số trong mô hình RAM với từ máy đủ rộng.

Với \(k\) chiều có giới hạn \(N_1,\ldots,N_k\), số ô tối đa là:

\[
N_{\text{cells}}=\prod_{i=1}^{k}N_i
\]

Truy cập vẫn \(O(1)\) nếu \(k\) cố định, nhưng bộ nhớ có thể rất lớn. Mảng nhanh khi miền trạng thái đủ nhỏ và đủ dày; tốc độ truy cập không làm biến mất chi phí cấp phát toàn bộ miền.

### 3.3. Chi phí khởi tạo mảng

Truy cập một ô là \(O(1)\), nhưng khởi tạo cả mảng \(N\) ô thường tốn \(O(N)\) thời gian và \(O(N)\) bộ nhớ. Nếu thuật toán chỉ chạm vào một phần nhỏ các ô, việc khởi tạo toàn bộ miền có thể chiếm phần lớn công việc.

Một số kỹ thuật như mảng đánh dấu thế hệ (generation array) cho phép phân biệt ô đã được tính trong lần chạy hiện tại mà không phải xóa toàn bộ mảng ở mỗi truy vấn. Tuy nhiên, chúng cần thêm bộ nhớ cho dấu và cần xử lý đúng trường hợp bộ đếm thế hệ tràn.

## 4. Tra cứu bằng bảng băm

Khi khóa trạng thái không phải một chỉ số liên tục, bảng băm (hash table) cho phép lưu ánh xạ khóa–giá trị. Hàm băm chuyển khóa thành một giá trị dùng để xác định vị trí hoặc nhóm chứa mục dữ liệu.

~~~text
if cache.contains(key):
    return cache.lookup(key)

answer = solve_subproblems(key)
cache.insert(key, answer)
return answer
~~~

Với hàm băm phân bố tốt, tải bảng được kiểm soát và các khóa được xử lý theo giả định thông thường, chi phí tra cứu kỳ vọng là:

\[
L_{\text{hash, expected}}(S)=O(1)
\]

Chi phí chèn hoặc cập nhật cũng thường là \(O(1)\) kỳ vọng hoặc khấu hao, tùy cách triển khai. Vì thế, nếu \(Q,U=O(S)\), phần quản lý cache có kỳ vọng \(O(S)\).

### 4.1. Va chạm và trường hợp xấu nhất

Hai khóa khác nhau có thể cho cùng giá trị băm. Đây gọi là va chạm (collision). Cấu trúc bảng phải xử lý va chạm, chẳng hạn bằng danh sách liên kết trong từng ô (chaining) hoặc dò tìm các vị trí khác (open addressing).

Nếu nhiều khóa tập trung vào cùng một vùng, một lần tra cứu có thể phải kiểm tra nhiều mục. Với bảng băm không có bảo đảm chống trường hợp xấu nhất, chi phí tra cứu có thể lên đến:

\[
L_{\text{hash, worst}}(S)=O(S)
\]

Do đó, kết luận \(O(1)\) của bảng băm là cận kỳ vọng dưới giả định về phân bố khóa và tải bảng, không phải bảo đảm trường hợp xấu nhất cho mọi đầu vào.

Một số hệ thống dùng hàm băm ngẫu nhiên hóa hoặc chiến lược chống đầu vào đối kháng để cải thiện bảo đảm. Khi phân tích, phải nêu rõ mô hình: hàm băm cố định, hàm băm ngẫu nhiên, giả định phân bố đều hay giả định đầu vào không đối kháng.

### 4.2. Hệ số tải và mở rộng bảng

Hệ số tải thường được định nghĩa:

\[
\alpha=\frac{\text{số khóa đang lưu}}{\text{số ô hoặc bucket}}
\]

Khi hệ số tải quá cao, va chạm thường tăng và hiệu năng tra cứu giảm. Bảng băm động có thể cấp phát bảng lớn hơn và phân phối lại các khóa khi vượt ngưỡng tải.

Một lần mở rộng có thể tốn \(O(S)\) để chuyển các khóa. Nếu dung lượng tăng theo cấp số nhân, chi phí chuyển dữ liệu qua nhiều lần chèn thường có thể được phân tích khấu hao thành \(O(1)\) cho mỗi lần chèn. Tuy nhiên, điều này không có nghĩa mọi lần chèn đều có thời gian hằng số: lần gây mở rộng vẫn có thể tốn tuyến tính.

Với bài toán chỉ tra cứu sau khi cache đã được xây dựng, chi phí mở rộng có thể không xuất hiện trong giai đoạn đọc. Nếu các lần tính trạng thái vừa tra cứu vừa chèn, cần tính cả chi phí xây dựng và mở rộng bảng.

### 4.3. Khóa trạng thái phải có quy tắc băm và so sánh nhất quán

Nếu trạng thái là bộ \((i,j)\), hàm băm cần kết hợp cả hai thành phần. Nếu hai trạng thái khác nhau nhưng bị xem là bằng nhau do hàm so sánh sai, cache có thể trả nhầm kết quả và làm thuật toán sai tính đúng đắn.

Một khóa dùng trong bảng băm cần thỏa các nguyên tắc:

- Hai khóa bằng nhau phải có cùng giá trị băm.
- So sánh bằng nhau phải phản ánh đúng việc hai trạng thái có cùng ý nghĩa hay không.
- Các thành phần của khóa không nên bị thay đổi sau khi đã đưa vào bảng.
- Cách mã hóa không được làm mất thông tin trạng thái.

Ví dụ, ghép hai số nguyên thành chuỗi bằng cách nối trực tiếp có thể gây nhập nhằng: cặp \((1,23)\) và \((12,3)\) đều thành chuỗi 123. Cần có dấu phân cách không nhập nhằng, mã hóa độ dài hoặc một phép ghép số học có miền giá trị được kiểm soát.

## 5. Tra cứu bằng cây tìm kiếm

Một cây tìm kiếm lưu các khóa theo thứ tự. Khi tra cứu khóa \(k\), thuật toán so sánh \(k\) với khóa tại nút hiện tại rồi đi sang cây con trái hoặc phải. Số phép so sánh phụ thuộc chiều cao cây.

Với cây tìm kiếm cân bằng, chiều cao là \(O(\log S)\), nên:

\[
L_{\text{balanced tree}}(S)=O(\log S)
\]

Chèn, xóa và cập nhật cũng thường có cận \(O(\log S)\) trong các cây cân bằng có hỗ trợ các thao tác đó.

Các cấu trúc như cây đỏ–đen hoặc AVL duy trì chiều cao cân bằng sau khi cập nhật. Một cây tìm kiếm nhị phân thông thường không tự cân bằng có thể bị lệch thành một đường:

\[
L_{\text{unbalanced tree, worst}}(S)=O(S)
\]

Vì vậy, khi nói tra cứu bằng cây có chi phí logarit, cần nói rõ đó là cây tìm kiếm được cân bằng hoặc có bảo đảm chiều cao tương ứng.

### 5.1. Vì sao dùng cây nếu bảng băm thường nhanh hơn?

Cây tìm kiếm có một số ưu điểm:

- Khóa được duy trì theo thứ tự.
- Có thể tìm khóa nhỏ nhất, lớn nhất hoặc phần tử kế tiếp.
- Hỗ trợ truy vấn khoảng và duyệt khóa theo thứ tự.
- Cận \(O(\log S)\) có thể được bảo đảm trong trường hợp xấu nhất với cây cân bằng.
- Không phụ thuộc vào chất lượng phân bố của hàm băm theo cùng cách như bảng băm thông thường.

Nếu quy hoạch động cần truy vấn các trạng thái trong một khoảng, tìm trạng thái gần nhất hoặc duyệt các khóa có thứ tự, cây có thể phù hợp hơn bảng băm dù một lần tìm kiếm thường có hệ số chi phí lớn hơn.

### 5.2. Chi phí so sánh khóa

Phân tích \(O(\log S)\) thường giả sử một phép so sánh hai khóa có chi phí \(O(1)\). Nếu khóa là chuỗi dài \(L\), một phép so sánh có thể tốn \(O(L)\) trong trường hợp phải đọc nhiều ký tự. Khi đó tra cứu cây cân bằng có cận:

\[
O(L\log S)
\]

Tương tự, tính giá trị băm của chuỗi dài \(L\) thường tốn \(O(L)\). Vì vậy bảng băm không nhất thiết có chi phí thực tế \(O(1)\) theo độ dài khóa; cận kỳ vọng \(O(1)\) thường được hiểu sau khi đã tính hoặc có sẵn giá trị băm và giả định chi phí so sánh khóa hằng số.

## 6. So sánh ba cách lưu cache

Giả sử có \(S\) trạng thái phân biệt, khóa và giá trị có kích thước cố định, số lần tra cứu là \(Q\), số lần ghi là \(U\).

| Cấu trúc | Tra cứu | Ghi/cập nhật | Bảo đảm chính | Bộ nhớ điển hình |
|---|---|---|---|---|
| Mảng trực tiếp | \(O(1)\) | \(O(1)\) | Trường hợp xấu nhất trong mô hình RAM | \(O(N)\) ô của miền chỉ số |
| Bảng băm | \(O(1)\) kỳ vọng | \(O(1)\) kỳ vọng/khấu hao | Phụ thuộc hàm băm, va chạm và tải bảng | \(O(S)\) theo số khóa, có thêm dung lượng dự phòng |
| Cây tìm kiếm cân bằng | \(O(\log S)\) | \(O(\log S)\) | Cận xấu nhất logarit | \(O(S)\) nút |
| Cây tìm kiếm không cân bằng | \(O(h)\), xấu nhất \(O(S)\) | \(O(h)\), xấu nhất \(O(S)\) | Phụ thuộc chiều cao thực tế | \(O(S)\) nút |

Từ đó, phần thời gian quản lý cache có thể ước lượng:

\[
T_{\text{array}}=O(Q+U)
\]

\[
T_{\text{hash}}=O(Q+U)\quad\text{kỳ vọng}
\]

\[
T_{\text{tree}}=O((Q+U)\log S)
\]

Các biểu thức trên chưa tính chi phí khởi tạo mảng, tính hàm băm, so sánh khóa có độ dài biến đổi, cấp phát nút hoặc công việc chuyển trạng thái.

## 7. Miền trạng thái dày: mảng thường là lựa chọn phù hợp

Một miền trạng thái được gọi là dày khi phần lớn các trạng thái có thể được truy cập đều có khả năng xuất hiện trong quá trình tính toán. Ví dụ, bài toán đường đi trên lưới \(n\times m\) có trạng thái:

\[
dp[i][j]=\text{số đường đi đến ô }(i,j)
\]

với \(0\leq i<n\), \(0\leq j<m\). Nếu mỗi ô đều được xét, ta có \(S=nm\) trạng thái và có thể dùng mảng hai chiều:

~~~text
for i = 0 to n - 1:
    for j = 0 to m - 1:
        if i == 0 and j == 0:
            dp[i][j] = 1
        else:
            from_top = dp[i - 1][j] if i > 0 else 0
            from_left = dp[i][j - 1] if j > 0 else 0
            dp[i][j] = from_top + from_left
~~~

Mỗi ô đọc tối đa hai ô trước đó và ghi một lần. Truy cập mảng là \(O(1)\), nên:

\[
T(n,m)=O(nm),\qquad M(n,m)=O(nm)
\]

Nếu chỉ cần giữ hàng hiện tại và hàng trước, có thể giảm bộ nhớ xuống \(O(m)\) khi thứ tự duyệt cho phép. Dù vậy, mảng toàn phần thường đơn giản, có tính cục bộ bộ nhớ tốt và dễ kiểm tra.

## 8. Miền trạng thái thưa: bảng băm có thể tiết kiệm bộ nhớ

Một miền trạng thái có thể rất lớn nhưng chỉ một phần nhỏ trạng thái thực sự đạt được. Ví dụ, trong một bài toán tìm đường trên đồ thị lớn, chỉ một tập nhỏ các đỉnh có thể được đi tới từ nguồn. Nếu cấp phát mảng cho toàn bộ đỉnh và toàn bộ tổ hợp tham số, phần lớn ô có thể không bao giờ được dùng.

Gọi \(N\) là số trạng thái có thể mã hóa trong toàn miền và \(S\) là số trạng thái thực sự được thăm, với \(S\ll N\). So sánh:

- Mảng trực tiếp thường cần \(O(N)\) ô, kể cả khi chỉ dùng \(S\) ô.
- Bảng băm thường cần \(O(S)\) mục dữ liệu, cộng dung lượng dự phòng.
- Cây cân bằng cũng cần \(O(S)\) nút và cho phép duyệt trạng thái theo thứ tự.

Với bảng băm có tra cứu kỳ vọng \(O(1)\), tổng chi phí cache có thể là \(O(Q+U)\) kỳ vọng. Cây cân bằng cho cận \(O((Q+U)\log S)\), đổi lại có thứ tự và cận xấu nhất rõ ràng.

Tuy nhiên, “thưa” không tự động có nghĩa bảng băm tốt hơn. Nếu khóa phức tạp, chi phí băm lớn hoặc số trạng thái thực tế gần bằng toàn miền, mảng có thể nhanh và gọn hơn. Cần so sánh cả số trạng thái dự kiến, chi phí khởi tạo và hành vi truy cập.

## 9. Ví dụ: bài toán tổng con với miền tổng lớn

Cho các số nguyên dương \(a_1,\ldots,a_n\). Ta muốn biết có thể chọn một tập con có tổng bằng \(s\) hay không. Một trạng thái thường dùng là:

\[
DP(i,s)=
\begin{cases}
\text{true},&\text{có thể đạt tổng }s\text{ từ }i\text{ phần tử đầu}\\
\text{false},&\text{ngược lại}
\end{cases}
\]

Chuyển trạng thái:

\[
DP(i,s)=DP(i-1,s)\lor DP(i-1,s-a_i)
\]

với nhánh thứ hai chỉ hợp lệ khi \(s\geq a_i\).

Điều kiện cơ sở là \(DP(0,0)=\text{true}\) và \(DP(0,s)=\text{false}\) với \(s>0\): không chọn phần tử nào thì chỉ đạt được tổng 0.

Nếu tổng mục tiêu \(W\) vừa phải, mảng Boolean kích thước \((n+1)(W+1)\) cho truy cập \(O(1)\) và bộ nhớ \(O(nW)\). Mỗi trạng thái có tối đa hai chuyển, nên thời gian là \(O(nW)\).

Nếu \(W\) rất lớn nhưng chỉ có ít tổng trung gian thực sự xuất hiện, có thể dùng bảng băm với khóa là cặp \((i,s)\), hoặc một ánh xạ từ \(s\) đến giá trị cho từng lớp \(i\). Khi đó bộ nhớ phụ thuộc số trạng thái đạt được \(S\), không phải toàn bộ \(nW\). Tra cứu kỳ vọng \(O(1)\), nhưng có thêm chi phí tạo khóa và băm.

Ví dụ này minh họa một quyết định thiết kế:

- Miền nhỏ và dày: mảng thường có lợi.
- Miền lớn và thưa: bảng băm có thể tiết kiệm nhiều ô.
- Cần duyệt các tổng theo thứ tự hoặc truy vấn khoảng: cây cân bằng có thể thuận tiện.

Kết quả đúng của quy hoạch động không đổi theo cấu trúc lưu cache, miễn là mỗi khóa đại diện đúng một trạng thái và các thao tác đọc/ghi tuân thủ cùng quy tắc chuyển trạng thái.

## 10. Chi phí tổng thể của memoization

Giả sử thuật toán có \(S\) trạng thái phân biệt. Mỗi trạng thái khi được tính lần đầu:

1. Tra cứu để xem kết quả đã có chưa.
2. Duyệt tối đa \(d\) chuyển trạng thái.
3. Tra cứu các trạng thái con.
4. Kết hợp các giá trị.
5. Ghi kết quả vào cache.

Nếu chi phí kết hợp và xử lý mỗi chuyển là \(O(1)\), số lần tra cứu là \(O(dS)\), số lần ghi là \(O(S)\). Với cấu trúc có chi phí tra cứu \(L(S)\) và ghi \(W(S)\):

\[
T(S)=O(Sd\,L(S)+S\,W(S)+Sd)
\]

Nếu \(d=O(1)\), ta có:

- Mảng: \(O(S)\) sau khi đã tính chi phí cấp phát hoặc khởi tạo miền.
- Bảng băm: \(O(S)\) kỳ vọng, với giả định băm phù hợp.
- Cây cân bằng: \(O(S\log S)\).

Nếu mỗi trạng thái có \(d(S)\) chuyển, phải giữ tham số này:

\[
T(S)=O(Sd(S)L(S)+S W(S))
\]

Không nên chỉ đếm số trạng thái mà bỏ qua số cạnh chuyển trạng thái. Một đồ thị trạng thái có \(S\) nút nhưng rất nhiều chuyển có thể tốn nhiều thời gian để duyệt các chuyển, ngay cả khi tra cứu cache là hằng số.

## 11. Memoization không loại bỏ mọi chi phí lặp

Cache ngăn việc tính lại kết quả của một trạng thái đã hoàn thành, nhưng không có nghĩa mọi công việc liên quan đến trạng thái chỉ xảy ra một lần.

Ví dụ, một trạng thái có thể được yêu cầu từ hàng nghìn trạng thái cha. Mỗi lần yêu cầu vẫn cần tra cứu khóa. Nếu dùng cây cân bằng, tất cả những lần tra cứu này đều có thể tốn \(O(\log S)\). Cache tránh tính lại phép kết hợp đắt tiền nhưng không xóa chi phí truy cập.

Ngoài ra:

- Tạo khóa mới cho mỗi lần gọi có thể tốn thời gian và cấp phát bộ nhớ.
- Băm một bộ khóa hoặc chuỗi dài có thể tốn thời gian theo độ dài khóa.
- So sánh hai khóa trong cây có thể tốn thời gian theo số thành phần.
- Sao chép giá trị kết quả lớn có thể chi phối chi phí dù tra cứu khóa là \(O(1)\).

Do đó, mô hình đầy đủ có thể cần thêm \(C_{\text{key}}\), \(C_{\text{combine}}\) và \(C_{\text{copy}}\):

\[
T=O\left(
Q(L(S)+C_{\text{key}})+
U(W(S)+C_{\text{copy}})+
\sum_{\text{state}}C_{\text{combine}}
\right)
\]

Đây là lý do cùng một cấu trúc cache có thể hoạt động rất khác nhau khi khóa là số nguyên nhỏ so với khóa là chuỗi dài hoặc cấu trúc phức tạp.

## 12. Bảo đảm đúng đắn của khóa cache

Một cache chỉ đúng nếu khóa phân biệt chính xác các trạng thái có ý nghĩa khác nhau. Nếu hai trạng thái khác nhau bị ánh xạ thành cùng khóa, kết quả của trạng thái này có thể được trả cho trạng thái kia.

Ví dụ, một bài toán có trạng thái \((i,\text{remaining},\text{mode})\). Nếu chỉ dùng \(i\) làm khóa mà bỏ remaining và mode, hai trạng thái có cùng vị trí nhưng khác tài nguyên còn lại hoặc khác chế độ có thể bị gộp nhầm.

Một thiết kế khóa cần bảo đảm:

- **Đầy đủ:** chứa mọi thành phần ảnh hưởng đến kết quả trạng thái.
- **Ổn định:** cùng một trạng thái luôn tạo cùng khóa trong suốt thời gian lưu.
- **Không nhập nhằng:** hai trạng thái khác nhau không bị mã hóa thành cùng một khóa.
- **Có thể so sánh:** cấu trúc dữ liệu có thể xác định khóa bằng nhau hoặc thứ tự giữa chúng.

Va chạm băm không làm sai kết quả nếu bảng băm vẫn kiểm tra khóa thực sự bằng nhau trước khi trả giá trị. Va chạm chỉ làm tăng chi phí. Ngược lại, một phép mã hóa khóa mất thông tin có thể gây lỗi đúng đắn, dù bảng băm hoạt động hoàn hảo.

## 13. Trạng thái chưa tính, đang tính và đã tính

Trong đệ quy có chu trình hoặc đồ thị trạng thái tổng quát, chỉ lưu giá trị sau khi tính xong có thể chưa đủ để phát hiện lời gọi quay lại chính trạng thái đang được xử lý.

Một cache có thể cần ba trạng thái:

| Trạng thái đánh dấu | Ý nghĩa | Hành động khi tra cứu |
|---|---|---|
| Chưa thăm | Chưa bắt đầu tính | Bắt đầu giải trạng thái |
| Đang tính | Lời gọi hiện tại chưa hoàn tất | Phát hiện phụ thuộc vòng hoặc xử lý theo quy tắc bài toán |
| Đã tính | Có kết quả hoàn chỉnh | Trả về kết quả đã lưu |

Với quy hoạch động trên một thứ tự phụ thuộc không chu trình, chẳng hạn mỗi trạng thái con có chỉ số nhỏ hơn, trạng thái đang tính thường không được gặp lại qua một đường phụ thuộc hợp lệ. Với đồ thị có chu trình, cần phân tích riêng tính dừng và ngữ nghĩa của chu trình; memoization đơn giản không tự giải quyết được nó.

Giá trị Boolean false cũng có thể là kết quả hợp lệ. Không nên dùng riêng false để biểu thị “chưa tính”, vì như vậy không phân biệt được trạng thái đã tính cho kết quả sai với trạng thái chưa được xử lý. Có thể dùng mảng known riêng, giá trị đặc biệt không nằm trong miền kết quả, hoặc một kiểu dữ liệu biểu diễn rõ ba trạng thái.

## 14. Cây cân bằng, thứ tự trạng thái và truy vấn khoảng

Một số bài quy hoạch động cần tìm trạng thái tốt nhất trong một khoảng khóa, thay vì chỉ tìm đúng một khóa. Ví dụ, thuật toán có thể cần giá trị lớn nhất trong các trạng thái có tham số \(x\) nằm trong đoạn \([l,r]\).

Mảng có thể hỗ trợ truy cập trực tiếp nếu miền chỉ số nhỏ; nếu cần truy vấn khoảng, có thể kết hợp với cấu trúc chuyên dụng như cây phân đoạn. Cây tìm kiếm cân bằng hỗ trợ tìm phần tử kế cận, duyệt khóa theo thứ tự và một số truy vấn có cận logarit, nhưng truy vấn tổng hợp có thể cần thông tin bổ sung ở mỗi nút.

Không nên nhầm một cây tìm kiếm cân bằng đơn giản với cây phân đoạn hoặc cây Fenwick. Cây tìm kiếm cung cấp thứ tự khóa; cây phân đoạn và Fenwick lưu thông tin tổng hợp trên đoạn hoặc tiền tố. Nếu bài toán cần truy vấn tổng, cực trị hoặc phép gộp trên khoảng, cấu trúc phải được chọn theo phép toán cần hỗ trợ.

Trong trường hợp chỉ cần tra cứu chính xác một trạng thái và không cần thứ tự, bảng băm thường là lựa chọn tự nhiên cho miền thưa. Nếu cần cận xấu nhất và truy vấn có thứ tự, cây cân bằng phù hợp hơn.

## 15. Ảnh hưởng của tính cục bộ bộ nhớ và chi phí thực tế

Hai cấu trúc có cùng bậc thời gian lý thuyết vẫn có thể có thời gian thực tế khác nhau:

- Mảng lưu các phần tử liên tiếp hoặc gần nhau, thường có tính cục bộ bộ nhớ tốt.
- Bảng băm có thể truy cập vị trí phân tán và cần xử lý va chạm.
- Cây tìm kiếm thường đi qua nhiều nút được cấp phát riêng, có thể gây nhiều lần truy cập bộ nhớ không liên tiếp.

Các yếu tố này ảnh hưởng đến cache CPU, số lần nạp dữ liệu và chi phí cấp phát. Ký pháp \(O(1)\) hoặc \(O(\log S)\) không mô tả đầy đủ độ trễ bộ nhớ hay hệ số hằng.

Khi đo thực nghiệm, nên ghi lại:

- Số trạng thái được tính và số lần tra cứu.
- Tỉ lệ cache hit và cache miss.
- Kích thước bảng, số khóa và hệ số tải.
- Độ dài hoặc kích thước khóa.
- Thời gian khởi tạo, cấp phát và mở rộng cấu trúc.
- Bộ nhớ đỉnh và số byte lưu cho mỗi trạng thái.
- Phiên bản cấu trúc dữ liệu, môi trường chạy và kích thước đầu vào.

Để so sánh công bằng, dùng cùng tập trạng thái, cùng quy tắc chuyển và cùng cách tính kết quả. Đo riêng thời gian khởi tạo và thời gian truy cập có thể giúp xác định phần chi phí nào chi phối.

## 16. Cách lựa chọn cấu trúc cache

Có thể dùng các câu hỏi sau để lựa chọn:

**Miền trạng thái có chỉ số nguyên nhỏ và liên tục không?** Nếu có, mảng thường cho truy cập nhanh và đơn giản. Cần kiểm tra tổng số ô có vừa bộ nhớ không.

**Chỉ một phần nhỏ miền trạng thái có thể đạt được?** Bảng băm hoặc cây có thể tránh cấp phát các ô không dùng. Ước lượng số trạng thái thực sự \(S\), không chỉ kích thước toàn miền \(N\).

**Có cần thứ tự khóa hoặc truy vấn khoảng không?** Cây cân bằng hoặc cấu trúc truy vấn đoạn có thể phù hợp hơn bảng băm.

**Có yêu cầu cận trường hợp xấu nhất không?** Mảng trực tiếp và cây cân bằng có cận tra cứu rõ ràng trong mô hình tương ứng. Bảng băm thông thường chủ yếu cho cận kỳ vọng.

**Khóa có đắt để băm hoặc so sánh không?** Cân nhắc mã hóa khóa một lần, dùng chỉ số nguyên gọn hoặc lưu giá trị băm đã tính nếu tính đúng đắn và vòng đời khóa cho phép.

**Có cần duyệt hoặc xóa trạng thái theo thứ tự không?** Cây có thể hỗ trợ thao tác này thuận tiện hơn. Nếu chỉ tra cứu chính xác và cập nhật, bảng băm thường đơn giản hơn.

Không có cấu trúc tốt nhất trong mọi bài toán. Quyết định phụ thuộc mật độ trạng thái, số lần truy cập, chi phí khóa, yêu cầu bảo đảm và giới hạn bộ nhớ.

## 17. Ví dụ so sánh ba cấu trúc trên cùng một tập trạng thái

Giả sử một bài toán có \(S=100\,000\) trạng thái phân biệt. Mỗi trạng thái có tối đa 3 chuyển, và mỗi chuyển cần tra cứu một trạng thái con. Khi đó số lần tra cứu có cận \(Q=O(3S)=O(S)\), số lần ghi là \(U=O(S)\).

- **Mảng:** nếu miền trạng thái có đúng khoảng 100.000 chỉ số hợp lệ, phần truy cập và ghi là \(O(S)\), nhưng cần cấp phát và có thể khởi tạo toàn bộ miền.
- **Bảng băm:** nếu chỉ lưu trạng thái được thăm, bộ nhớ theo \(S\) khóa và thời gian truy cập kỳ vọng \(O(S)\) cho toàn bộ lần chạy. Cần tính chi phí băm, va chạm và mở rộng.
- **Cây cân bằng:** mỗi lần tra cứu hoặc ghi có cận \(O(\log S)\), nên phần quản lý cache có cận \(O(S\log S)\). Đổi lại, khóa được duy trì theo thứ tự và cận không phụ thuộc phân bố băm.

Với \(S=100\,000\), \(\log_2 S\) xấp xỉ 17. Con số này gợi ý số mức so sánh của cây cân bằng, nhưng không phải dự đoán thời gian thực chính xác: mỗi mức còn có chi phí nạp nút, so sánh khóa và nhánh điều khiển. Bảng băm có thể cần ít bước trung bình hơn, nhưng hiệu năng phụ thuộc tải và chất lượng hàm băm.

Ví dụ này không kết luận cấu trúc nào luôn nhanh hơn. Nó cho thấy cận tiệm cận và các chi phí phụ phải được xem cùng nhau.

## 18. Quy trình phân tích chi phí tra cứu cache

Khi phân tích một thuật toán quy hoạch động, hãy thực hiện:

1. Xác định đầy đủ các thành phần tạo nên một trạng thái.
2. Đếm hoặc chặn số trạng thái phân biệt \(S\).
3. Đếm số lần một trạng thái được yêu cầu, tức số lần tra cứu \(Q\).
4. Đếm số lần ghi hoặc cập nhật \(U\).
5. Xác định cấu trúc lưu cache và cận tra cứu, ghi tương ứng.
6. Tính chi phí khởi tạo, mở rộng, tạo khóa, băm và so sánh nếu đáng kể.
7. Tính bộ nhớ cho số khóa, giá trị, dấu đã tính và dung lượng dự phòng.
8. Cộng chi phí duyệt chuyển trạng thái và tính toán giá trị.
9. Phân biệt cận kỳ vọng với cận trường hợp xấu nhất.
10. Kiểm tra bằng đo thực nghiệm khi cần so sánh các lựa chọn triển khai.

Một biểu thức tổng quát hữu ích là:

\[
T=O(Q\,L(S)+U\,W(S)+C_{\text{transitions}}+C_{\text{init}})
\]

Trong đó \(C_{\text{transitions}}\) là chi phí duyệt và xử lý các chuyển trạng thái, còn \(C_{\text{init}}\) là chi phí khởi tạo cấu trúc lưu trữ. Biểu thức này giúp tránh việc kết luận độ phức tạp chỉ từ số trạng thái.

## 19. Những lỗi thường gặp

- **Cho rằng memoization làm mọi thao tác thành \(O(1)\).** Cache chỉ tránh tính lại trạng thái; tra cứu vẫn có chi phí.
- **Đồng nhất số trạng thái với số lần tra cứu.** Một trạng thái có thể được yêu cầu từ nhiều trạng thái cha.
- **Gọi bảng băm là \(O(1)\) trong mọi trường hợp.** Cận thông thường là kỳ vọng và phụ thuộc giả định về va chạm, hàm băm và hệ số tải.
- **Gọi mọi cây tìm kiếm là \(O(\log S)\).** Cây không cân bằng có thể cao đến \(S\).
- **Bỏ qua chi phí khởi tạo mảng.** Truy cập từng ô \(O(1)\) không có nghĩa cấp phát và khởi tạo toàn bảng là \(O(1)\).
- **Cấp phát mảng cho miền rất thưa.** Bộ nhớ có thể tỷ lệ với toàn bộ miền \(N\) thay vì số trạng thái thực \(S\).
- **Dùng khóa thiếu thành phần.** Hai trạng thái khác nhau có thể bị gộp và trả về kết quả sai.
- **Bỏ qua chi phí băm hoặc so sánh khóa dài.** \(O(1)\) thường giả định khóa có kích thước cố định.
- **Dùng giá trị kết quả làm dấu chưa tính.** Một kết quả hợp lệ có thể trùng giá trị đánh dấu.
- **Quên chi phí mở rộng bảng băm.** Một lần chèn có thể tốn \(O(S)\), dù chi phí chèn khấu hao có thể là \(O(1)\).
- **Chỉ đo thời gian mà không đo bộ nhớ.** Một cấu trúc có thể nhanh hơn nhưng tốn nhiều dung lượng hoặc cấp phát nhiều đối tượng.

## 20. Bài tập tự luyện

**Bài 1.** Một thuật toán quy hoạch động có \(S\) trạng thái. Mỗi trạng thái thực hiện tối đa 4 lần tra cứu trạng thái con và ghi kết quả một lần. Nếu dùng mảng với truy cập \(O(1)\), hãy cho cận thời gian của phần quản lý cache, bỏ qua chi phí tính giá trị.

**Gợi ý đáp án:** Có \(Q=O(4S)=O(S)\) lần tra cứu và \(U=O(S)\) lần ghi. Mỗi thao tác \(O(1)\), nên phần quản lý cache là \(O(S)\), chưa tính khởi tạo mảng nếu miền có nhiều ô chưa dùng.

**Bài 2.** Cùng bài toán trên dùng cây tìm kiếm cân bằng. Cận phần quản lý cache thay đổi thế nào?

**Gợi ý đáp án:** Mỗi lần tra cứu và ghi có cận \(O(\log S)\). Với \(O(S)\) thao tác, tổng là \(O(S\log S)\). Cây cung cấp cận trường hợp xấu nhất logarit và duy trì thứ tự khóa.

**Bài 3.** Một miền có \(N=10^8\) trạng thái có thể có, nhưng chỉ \(S=10^4\) trạng thái được thăm. Vì sao bảng băm có thể tiết kiệm bộ nhớ so với mảng trực tiếp? Nêu một hạn chế của lựa chọn đó.

**Gợi ý đáp án:** Mảng cần không gian tỷ lệ với \(N\), còn bảng băm chỉ lưu các khóa đã thăm nên bộ nhớ theo \(S\) cộng dung lượng dự phòng. Hạn chế là tra cứu chỉ có cận kỳ vọng \(O(1)\) trong mô hình thông thường; va chạm hoặc khóa đắt để băm có thể làm tăng chi phí.

**Bài 4.** Trạng thái DP là bộ \((i,j,\text{mode})\). Một lập trình viên chỉ dùng \(i\) làm khóa cache. Hãy giải thích lỗi có thể xảy ra.

**Gợi ý đáp án:** Hai trạng thái có cùng \(i\) nhưng khác \(j\) hoặc mode có thể có kết quả khác nhau. Dùng riêng \(i\) làm khóa khiến cache gộp các trạng thái không tương đương và có thể trả kết quả sai. Khóa phải chứa mọi thành phần ảnh hưởng đến giá trị trạng thái.

## Kết luận

Chi phí tra cứu bộ nhớ đệm là một thành phần thực sự của độ phức tạp quy hoạch động. Mảng cho truy cập trực tiếp \(O(1)\) khi trạng thái ánh xạ được vào miền chỉ số nhỏ; bảng băm cho tra cứu \(O(1)\) kỳ vọng khi hàm băm và tải bảng phù hợp; cây tìm kiếm cân bằng cho cận \(O(\log S)\) và hỗ trợ thứ tự khóa. Để chọn đúng cấu trúc, cần đếm cả số trạng thái lẫn số lần tra cứu, xét mật độ miền, kích thước khóa, chi phí khởi tạo và bộ nhớ. Một cache chỉ bảo đảm tính đúng đắn khi khóa mã hóa đầy đủ trạng thái và phân biệt chính xác các trường hợp có kết quả khác nhau.
