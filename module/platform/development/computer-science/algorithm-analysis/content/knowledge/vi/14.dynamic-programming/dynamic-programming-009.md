# Nén chiều, mảng cuộn và điều kiện không mất dữ liệu cần dùng

Quy hoạch động thường được trình bày bằng một bảng nhiều chiều. Mỗi ô lưu kết quả của một trạng thái, còn công thức chuyển trạng thái xác định ô đó từ một số ô đã tính trước. Bảng đầy đủ giúp nhìn rõ quan hệ phụ thuộc và thuận tiện truy vết lời giải, nhưng có thể chiếm nhiều bộ nhớ hơn mức cần thiết để tính giá trị cuối cùng.

**Nén chiều** là kỹ thuật giảm bộ nhớ bằng cách chỉ giữ lại những lớp trạng thái còn có thể được dùng trong tương lai. **Mảng cuộn** là cách triển khai phổ biến: thay vì lưu tất cả các hàng hoặc lớp, ta luân phiên tái sử dụng một số mảng nhỏ. Trong một số bài toán, có thể nén nhiều hơn nữa xuống một mảng duy nhất hoặc vài biến vô hướng.

Điều kiện quan trọng là không được ghi đè lên một giá trị trước khi mọi trạng thái còn cần nó đã sử dụng xong. Vì vậy, thứ tự duyệt khi cập nhật tại chỗ là một phần của chứng minh đúng đắn. Cùng một công thức quy hoạch động có thể cần duyệt giảm dần trong bài toán ba lô 0/1 nhưng duyệt tăng dần trong bài toán ba lô không giới hạn.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ mô hình hóa phụ thuộc giữa các trạng thái, xác định vùng dữ liệu còn sống, xây dựng mảng cuộn, chứng minh thứ tự cập nhật, và áp dụng vào bài toán đường đi trên lưới, ba lô, tổng tập con, LCS và khoảng cách chỉnh sửa.

Sau bài học, bạn có thể:

- Giải thích vì sao bảng DP đầy đủ đôi khi lưu nhiều trạng thái không còn cần thiết.
- Xác định lớp trạng thái trước đó mà lớp hiện tại phụ thuộc vào.
- Nén bảng hai chiều thành hai hàng hoặc một hàng.
- Chọn đúng chiều duyệt để tránh sử dụng nhầm giá trị đã cập nhật.
- Phân biệt cập nhật 0/1 với cập nhật cho phép dùng một phần tử nhiều lần.
- Nén các chiều của DP nhiều lớp bằng bộ đệm vòng.
- Phân tích bộ nhớ khi cần truy vết lại lời giải.
- Chứng minh rằng việc nén không làm thay đổi giá trị tối ưu hoặc kết quả đếm.

## 1. Vì sao có thể nén bảng quy hoạch động?

Một bảng DP có thể lưu mọi trạng thái đã tính, nhưng không phải mọi trạng thái đều cần tồn tại đến cuối thuật toán.

Xét quy hoạch động theo tiền tố:

\[
dp[i]=\text{kết quả của bài toán trên }i\text{ phần tử đầu}.
\]

Nếu công thức chỉ cần \(dp[i-1]\), để tính \(dp[i]\), ta không cần giữ toàn bộ các giá trị \(dp[0],\ldots,dp[i-2]\). Sau khi đã tính \(dp[i]\), giá trị cũ có thể được loại bỏ nếu không còn được dùng cho mục đích nào khác.

Ví dụ Fibonacci:

\[
F_i=F_{i-1}+F_{i-2}.
\]

Một bảng lưu toàn bộ \(F_0,\ldots,F_n\) cần \(O(n)\) ô. Nhưng khi tính \(F_i\), ta chỉ cần hai giá trị liền trước. Có thể dùng ba biến:

~~~text
prev2 = 0
prev1 = 1

for i = 2 to n:
    current = prev1 + prev2
    prev2 = prev1
    prev1 = current

return F_n
~~~

Bộ nhớ phụ giảm còn \(O(1)\), trong khi thời gian vẫn là \(O(n)\).

### Bộ nhớ của bảng và bộ nhớ cần thiết

Khi phân tích một thuật toán DP, hãy tách:

- **Số trạng thái:** tổng số ô cần tính.
- **Số trạng thái còn sống:** số ô cần giữ đồng thời để tính các trạng thái tiếp theo.
- **Bộ nhớ truy vết:** dữ liệu cần để dựng lại một nghiệm cụ thể.
- **Bộ nhớ đầu vào và đầu ra:** có được tính vào bộ nhớ phụ hay không tùy quy ước.

Nén chiều thường giảm số trạng thái được giữ đồng thời, không làm giảm số trạng thái phải tính. Vì vậy, thời gian có thể giữ nguyên trong khi bộ nhớ giảm.

## 2. Quan hệ phụ thuộc quyết định vùng dữ liệu cần giữ

Mỗi trạng thái DP phụ thuộc vào một số trạng thái khác. Ta có thể biểu diễn các phụ thuộc này bằng một đồ thị có hướng không chu trình (DAG): cạnh từ trạng thái được dùng đến trạng thái cần nó.

Một thứ tự tính hợp lệ phải bảo đảm mọi trạng thái tiền nhiệm đã có giá trị trước khi trạng thái hiện tại được tính.

Để nén bộ nhớ, ta quan tâm đến những trạng thái đã tính nhưng vẫn có cạnh đi đến một trạng thái chưa tính. Chúng là các giá trị còn sống.

### Ví dụ phụ thuộc theo hàng

Giả sử:

\[
dp[i][j]
=
\max(dp[i-1][j],dp[i][j-1])+w(i,j).
\]

Ô hiện tại cần:

- Ô ngay phía trên ở hàng \(i-1\).
- Ô bên trái ở hàng \(i\).

Nếu ta tính từ trái sang phải trong một hàng, các ô của hàng trước vẫn cần được giữ để đọc giá trị phía trên, còn các ô bên trái của hàng hiện tại đã được cập nhật.

Vì vậy, chỉ cần:

- Một mảng lưu hàng trước.
- Một mảng lưu hàng hiện tại.

Sau khi tính xong hàng hiện tại, hai mảng có thể đổi vai trò.

### Nguyên tắc vùng sống

Một giá trị cũ chỉ được xóa hoặc ghi đè khi:

1. Tất cả trạng thái cần giá trị đó đã được tính.
2. Không còn bước truy vết hoặc đầu ra nào cần giá trị đó.
3. Giá trị mới ghi vào vị trí đó không làm sai một phụ thuộc chưa được xử lý.

Đây là điều kiện cốt lõi của nén chiều. Việc bảng có nhiều hàng không tự động có nghĩa là có thể bỏ các hàng cũ; phải đọc công thức chuyển trạng thái để xác định chính xác.

## 3. Nén hai hàng bằng mảng cuộn

Xét công thức:

\[
dp[i][j]=F(dp[i-1][j_1],dp[i-1][j_2],\ldots).
\]

Nếu mọi trạng thái ở hàng \(i\) chỉ phụ thuộc vào hàng \(i-1\), ta có thể dùng hai hàng:

- prev lưu hàng \(i-1\).
- cur lưu hàng \(i\).

Sau khi tính xong cur, đổi vai trò hai mảng.

~~~text
prev = initial_row

for i = 1 to n:
    for j = 0 to m:
        cur[j] = transition(prev, j)

    swap(prev, cur)

return prev
~~~

Nếu cần các giá trị ở hàng hiện tại trong công thức, ta dùng cur[j] hoặc cur[j-1] theo thứ tự đã chọn. Nếu công thức chỉ dùng hàng trước, mỗi ô cur[j] có thể được tính độc lập sau khi prev hoàn chỉnh.

### Tại sao không cần lưu tất cả các hàng?

Sau khi hàng \(i\) được tính, nếu mọi hàng tương lai chỉ tham chiếu hàng gần nhất, các hàng \(0,\ldots,i-1\) không còn cần thiết. Mảng prev đã chứa đủ thông tin để tiếp tục.

Nếu có phụ thuộc vào hai hàng trước, hai mảng không đủ. Nếu phụ thuộc vào ba hàng trước, cần giữ ba lớp cũ hoặc một bộ đệm vòng có số lớp thích hợp.

### Bộ đệm vòng

Giả sử trạng thái lớp \(i\) cần các lớp:

\[
i-1,\ i-2,\ldots,i-r.
\]

Ta có thể dùng \(r+1\) mảng và ánh xạ lớp \(i\) vào vị trí:

\[
slot(i)=i\bmod(r+1).
\]

Khi ghi lớp mới, vị trí đó tương ứng với lớp \(i-r-1\), đã cũ hơn tất cả lớp còn cần. Tuy nhiên, phải bảo đảm không ghi đè lớp cũ trước khi tính xong mọi ô của lớp hiện tại nếu các chuyển trạng thái trong cùng lớp còn tham chiếu nó.

Ví dụ:

~~~text
buffer = r + 1 arrays

for i = 0 to n:
    current_slot = i mod (r + 1)
    compute layer i using layers i-1 ... i-r
    store result in buffer[current_slot]
~~~

Cần xử lý riêng các lớp cơ sở và chỉ số âm. Bộ đệm vòng là cách quản lý bộ nhớ, không tự động bảo đảm đúng; ánh xạ chỉ số và thời điểm ghi phải khớp với phụ thuộc.

## 4. Nén một hàng: cập nhật tại chỗ

Nếu trạng thái hai chiều chỉ phụ thuộc vào hàng trước và một số ô đã tính trong hàng hiện tại, có thể chỉ dùng một mảng. Tuy nhiên, cùng một ô mảng sẽ lần lượt đại diện cho hai giá trị khác nhau:

- Giá trị cũ thuộc hàng trước.
- Giá trị mới thuộc hàng hiện tại.

Thứ tự duyệt quyết định giá trị nào đang có trong ô khi ta đọc nó.

### Ví dụ tổng quát

Giả sử:

\[
dp[i][j]=F(dp[i-1][j],dp[i][j-1]).
\]

Khi tính hàng \(i\), ta cần:

- dp[j] cũ để đại diện \(dp[i-1][j]\).
- dp[j-1] mới để đại diện \(dp[i][j-1]\).

Nếu duyệt \(j\) tăng dần:

- dp[j-1] đã được cập nhật thành giá trị hàng hiện tại.
- dp[j] chưa được cập nhật, vẫn là giá trị hàng trước.

Do đó, có thể cập nhật trực tiếp:

~~~text
for i = 1 to n:
    for j = 1 to m:
        dp[j] = F(dp[j], dp[j - 1])
~~~

Cách viết chỉ đúng khi công thức và thứ tự duyệt thực sự có quan hệ phụ thuộc như trên. Nếu công thức cần giá trị cũ của dp[j-1], duyệt tăng dần sẽ sai.

### Quy tắc đọc giá trị cũ và mới

| Ô cần dùng | Ý nghĩa trong mảng một hàng | Cách bảo đảm |
|---|---|---|
| dp[j] trước khi cập nhật | Hàng trước, cùng cột | Đọc trước khi ghi dp[j] |
| dp[j-1] sau khi cập nhật | Hàng hiện tại, cột trước | Duyệt cột tăng dần |
| dp[j-1] trước khi cập nhật | Hàng trước, cột trước | Lưu biến đường chéo trước |
| dp[j+1] chưa cập nhật | Hàng hiện tại, cột sau | Có thể cần duyệt giảm dần |

Hãy viết rõ trạng thái cũ và trạng thái mới trong chứng minh. Không nên chỉ nói “dùng một mảng là được” mà không nêu thứ tự.

## 5. Ví dụ: số đường đi trên lưới

Cho lưới có \(R\) hàng và \(C\) cột. Từ ô trên cùng bên trái, chỉ được đi sang phải hoặc đi xuống. Một số ô có thể bị chặn. Hãy đếm số đường đi đến ô dưới cùng bên phải.

Đặt:

\[
dp[i][j]=\text{số đường đi đến ô }(i,j).
\]

Nếu ô không bị chặn và không phải ô xuất phát:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1].
\]

Ô đầu có một đường đi rỗng đến chính nó nếu không bị chặn. Ô bị chặn có giá trị \(0\).

### Bảng đầy đủ

Với lưới không có vật cản, bảng bắt đầu như sau:

\[
\begin{array}{c|cccc}
 &0&1&2&3\\ \hline
0&1&1&1&1\\
1&1&2&3&4\\
2&1&3&6&10
\end{array}
\]

Mỗi ô là tổng của ô phía trên và bên trái. Bảng đầy đủ cần \(O(RC)\) bộ nhớ.

### Nén thành một hàng

Ta dùng dp[j]:

- Trước khi cập nhật cột j, dp[j] là số đường từ hàng trước.
- dp[j-1] đã được cập nhật trong hàng hiện tại.
- Vì vậy, cập nhật dp[j] bằng dp[j] + dp[j-1].

~~~text
dp = array(C, 0)

if start is not blocked:
    dp[0] = 1

for i = 0 to R - 1:
    for j = 0 to C - 1:
        if cell(i, j) is blocked:
            dp[j] = 0
        else if j > 0:
            dp[j] = dp[j] + dp[j - 1]

return dp[C - 1]
~~~

Tại cột \(0\), không cộng gì vì không có ô bên trái. Giá trị dp[0] giữ số đường đi từ phía trên, trừ khi ô bị chặn. Nếu ô xuất phát bị chặn, dp[0] khởi tạo bằng \(0\) và toàn bộ kết quả là \(0\).

Bộ nhớ giảm từ:

\[
O(RC)\quad\text{xuống}\quad O(C).
\]

Thời gian vẫn là \(O(RC)\).

### Chứng minh bất biến

Trước khi xử lý hàng \(i\), dp[j] lưu \(dp[i-1][j]\). Khi đang xử lý cột \(j\):

- dp[j] vẫn là giá trị từ hàng trước.
- dp[j-1] đã là giá trị mới của hàng hiện tại.
- Tổng của chúng đúng bằng số đường đến ô hiện tại nếu ô không bị chặn.

Sau khi cập nhật, dp[j] lưu \(dp[i][j]\). Bất biến được duy trì từ trái sang phải. Khi kết thúc hàng, toàn bộ dp lưu hàng hiện tại, sẵn sàng cho hàng tiếp theo.

## 6. Ví dụ: bài toán ba lô 0/1

Có \(n\) món đồ. Món thứ \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Mỗi món chỉ được chọn tối đa một lần. Ba lô có sức chứa \(W\). Mục tiêu là tối đa hóa tổng giá trị mà không vượt quá sức chứa.

Đặt:

\[
dp[i][c]
=
\text{giá trị lớn nhất dùng các món }1,\ldots,i
\text{ với sức chứa }c.
\]

Với món thứ \(i\):

\[
dp[i][c]
=
\max\left(
dp[i-1][c],
dp[i-1][c-w_i]+v_i
\right)
\]

nếu \(c\geq w_i\). Nếu \(c<w_i\), ta không thể chọn món:

\[
dp[i][c]=dp[i-1][c].
\]

Bảng hai chiều cần \(O(nW)\) bộ nhớ. Nhưng hàng hiện tại chỉ cần hàng trước, nên có thể dùng một mảng.

### Cập nhật giảm dần

~~~text
dp = array(W + 1, 0)

for each item (weight, value):
    for c = W down to weight:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

Ta phải duyệt sức chứa giảm dần.

Khi đang cập nhật c từ lớn xuống nhỏ, vị trí c-weight nhỏ hơn c chưa được cập nhật trong lượt xử lý món hiện tại. Vì vậy, dp[c-weight] vẫn là giá trị của hàng trước, tương ứng với việc chưa dùng món hiện tại. Điều này giữ đúng ràng buộc mỗi món chỉ được dùng một lần.

### Điều gì xảy ra nếu duyệt tăng dần?

Nếu duyệt c từ nhỏ lên lớn, dp[c-weight] có thể đã được cập nhật bằng chính món hiện tại. Khi dùng nó để cập nhật dp[c], ta có thể chọn cùng một món nhiều lần.

Ví dụ có một món trọng lượng \(2\), giá trị \(3\), sức chứa \(4\):

- Với duyệt tăng, dp[2] có thể trở thành \(3\).
- Sau đó dp[4] đọc dp[2] mới và trở thành \(6\).
- Thuật toán đã dùng món đó hai lần, trái với bài toán 0/1.

Vì thế, chiều duyệt không phải chi tiết tối ưu hiệu năng; nó bảo đảm ý nghĩa của trạng thái.

### Độ phức tạp

- Thời gian: \(O(nW)\).
- Bảng đầy đủ: \(O(nW)\) bộ nhớ.
- Một mảng: \(O(W)\) bộ nhớ phụ.

Đây là độ phức tạp giả đa thức theo sức chứa số nguyên \(W\), vì \(W\) có thể cần số bit \(\Theta(\log W)\) để biểu diễn.

## 7. Đối chiếu: ba lô không giới hạn

Trong bài toán ba lô không giới hạn (unbounded knapsack), mỗi món có thể được chọn nhiều lần. Công thức vẫn có dạng:

\[
dp[c]=\max(dp[c],dp[c-w_i]+v_i).
\]

Nhưng lần này ta muốn dp[c-w_i] đã bao gồm khả năng dùng món i trong lời giải hiện tại. Vì vậy, phải duyệt sức chứa tăng dần.

~~~text
dp = array(W + 1, 0)

for each item (weight, value):
    for c = weight to W:
        dp[c] = max(dp[c], dp[c - weight] + value)

return dp[W]
~~~

Khi c tăng dần, dp[c-weight] đã được cập nhật trong lượt xử lý món hiện tại, cho phép sử dụng thêm một bản sao của món đó.

### Bảng so sánh chiều duyệt

| Bài toán | Ý nghĩa chuyển trạng thái | Chiều duyệt sức chứa |
|---|---|---|
| Ba lô 0/1 | Mỗi món dùng tối đa một lần | Giảm dần |
| Ba lô không giới hạn | Một món có thể dùng nhiều lần | Tăng dần |
| Tổng tập con 0/1 | Mỗi số chỉ dùng một lần | Giảm dần |
| Đổi tiền không giới hạn | Mỗi đồng tiền có thể dùng nhiều lần | Thường tăng dần theo từng loại, tùy định nghĩa trạng thái |

Nếu có món trọng lượng \(0\) trong bài toán không giới hạn với giá trị dương, giá trị tối ưu có thể không bị chặn. Bài toán thường giả định trọng lượng dương. Luôn kiểm tra điều kiện của đề trước khi áp dụng mẫu cập nhật.

## 8. Ví dụ: bài toán tổng tập con

Cho các số nguyên dương \(x_1,\ldots,x_n\) và mục tiêu \(S\). Hỏi có tập con nào có tổng đúng bằng \(S\) không?

Đặt:

\[
dp[s]=\text{true}
\]

nếu có thể tạo tổng s từ các phần tử đã xét.

Khởi tạo:

\[
dp[0]=\text{true},
\qquad
dp[s]=\text{false}\text{ với }s>0.
\]

Khi xử lý phần tử \(x\), cập nhật:

\[
dp[s]\leftarrow dp[s]\lor dp[s-x].
\]

Duyệt s giảm dần:

~~~text
dp = array(S + 1, false)
dp[0] = true

for x in numbers:
    for s = S down to x:
        dp[s] = dp[s] or dp[s - x]

return dp[S]
~~~

Duyệt giảm dần bảo đảm dp[s-x] vẫn là trạng thái trước khi xét phần tử x. Nếu duyệt tăng dần, một phần tử có thể được dùng nhiều lần trong cùng lượt, biến bài toán thành một dạng không giới hạn.

Độ phức tạp:

- Thời gian \(O(nS)\).
- Bộ nhớ bảng hai chiều \(O(nS)\).
- Bộ nhớ nén một chiều \(O(S)\).

### Bất biến của mảng

Sau khi xử lý \(i\) phần tử đầu, dp[s] biểu thị khả năng tạo tổng s từ đúng một tập con của các phần tử đó. Khi xử lý phần tử tiếp theo, mọi cập nhật đọc trạng thái của \(i\) phần tử trước, nhờ duyệt giảm dần. Vì vậy, bất biến được giữ.

## 9. Ví dụ: dãy con chung dài nhất (LCS)

Cho hai chuỗi A có độ dài n và B có độ dài m. LCS là dãy con chung dài nhất, không cần liên tiếp nhưng giữ thứ tự ký tự.

Đặt:

\[
L[i][j]
=
\text{độ dài LCS của }A[0..i-1]\text{ và }B[0..j-1].
\]

Công thức:

\[
L[i][j]=
\begin{cases}
0 & i=0\text{ hoặc }j=0,\\
L[i-1][j-1]+1 & A[i-1]=B[j-1],\\
\max(L[i-1][j],L[i][j-1]) & \text{ngược lại}.
\end{cases}
\]

Bảng đầy đủ cần \(O(nm)\) bộ nhớ và thời gian.

### Nén thành hai hàng

Hàng hiện tại chỉ cần:

- Giá trị hàng trước ở cột j.
- Giá trị hàng trước ở cột j-1.
- Giá trị hàng hiện tại ở cột j-1.

Do đó, dùng prev và cur:

~~~text
prev = array(m + 1, 0)
cur = array(m + 1, 0)

for i = 1 to n:
    cur[0] = 0

    for j = 1 to m:
        if A[i - 1] == B[j - 1]:
            cur[j] = prev[j - 1] + 1
        else:
            cur[j] = max(prev[j], cur[j - 1])

    swap(prev, cur)

return prev[m]
~~~

Sau mỗi hàng, prev chứa hàng vừa hoàn thành. Hàng cur sẽ được ghi lại ở lượt kế tiếp.

Bộ nhớ giảm còn:

\[
O(m)
\]

và thời gian vẫn là:

\[
O(nm).
\]

Ta có thể chọn chuỗi ngắn hơn làm chiều m để giảm bộ nhớ xuống \(O(\min(n,m))\), vì độ dài LCS không thay đổi khi đổi vai trò hai chuỗi.

### Nén tiếp thành một hàng

Có thể dùng một mảng và một biến giữ đường chéo cũ:

~~~text
dp = array(m + 1, 0)

for i = 1 to n:
    diagonal = dp[0]

    for j = 1 to m:
        old_up = dp[j]

        if A[i - 1] == B[j - 1]:
            dp[j] = diagonal + 1
        else:
            dp[j] = max(dp[j], dp[j - 1])

        diagonal = old_up

return dp[m]
~~~

Trước khi cập nhật dp[j]:

- dp[j] vẫn là giá trị hàng trước ở cột j.
- dp[j-1] đã là giá trị hàng hiện tại ở cột j-1.
- diagonal lưu giá trị hàng trước ở cột j-1.

Sau khi cập nhật, old_up được lưu vào diagonal để dùng ở cột kế tiếp.

Đây là ví dụ điển hình cho thấy nén một hàng đòi hỏi bảo toàn một giá trị phụ thuộc cũ mà nếu ghi đè trực tiếp sẽ bị mất.

## 10. Ví dụ: khoảng cách chỉnh sửa

Khoảng cách Levenshtein giữa hai chuỗi là số phép chèn, xóa và thay thế tối thiểu để biến chuỗi này thành chuỗi kia.

Đặt:

\[
D[i][j]
=
\text{khoảng cách giữa }A[0..i-1]\text{ và }B[0..j-1].
\]

Điều kiện cơ sở:

\[
D[i][0]=i,\qquad D[0][j]=j.
\]

Gọi:

\[
cost=
\begin{cases}
0 & A[i-1]=B[j-1],\\
1 & A[i-1]\neq B[j-1].
\end{cases}
\]

Chuyển trạng thái:

\[
D[i][j]=
\min
\begin{cases}
D[i-1][j]+1 & \text{xóa},\\
D[i][j-1]+1 & \text{chèn},\\
D[i-1][j-1]+cost & \text{thay thế hoặc giữ}.
\end{cases}
\]

### Hai hàng

Mỗi hàng chỉ phụ thuộc hàng trước và ô bên trái trong hàng hiện tại:

~~~text
prev = array(m + 1)
cur = array(m + 1)

for j = 0 to m:
    prev[j] = j

for i = 1 to n:
    cur[0] = i

    for j = 1 to m:
        cost = 0 if A[i - 1] == B[j - 1] else 1

        cur[j] = min(
            prev[j] + 1,
            cur[j - 1] + 1,
            prev[j - 1] + cost
        )

    swap(prev, cur)

return prev[m]
~~~

Bộ nhớ là \(O(m)\), thời gian là \(O(nm)\).

Vì khoảng cách chỉnh sửa đối xứng, ta có thể đổi vai trò hai chuỗi để m là độ dài ngắn hơn, từ đó đạt:

\[
O(\min(n,m))
\]

bộ nhớ phụ.

### Một hàng với biến đường chéo

Có thể giảm thêm bộ nhớ bằng cách giữ giá trị chéo cũ:

~~~text
dp = array(m + 1)
for j = 0 to m:
    dp[j] = j

for i = 1 to n:
    diagonal = dp[0]
    dp[0] = i

    for j = 1 to m:
        old_up = dp[j]
        cost = 0 if A[i - 1] == B[j - 1] else 1

        dp[j] = min(
            old_up + 1,
            dp[j - 1] + 1,
            diagonal + cost
        )

        diagonal = old_up

return dp[m]
~~~

Trước khi ghi dp[j], ta lưu old_up để dùng ở cột tiếp theo. diagonal giữ dp[i-1][j-1]. dp[j-1] đã là giá trị mới của hàng hiện tại.

## 11. Chọn chiều nén để giảm bộ nhớ

Không phải lúc nào cũng nên nén theo hàng. Có thể chọn chiều nào có độ dài nhỏ hơn hoặc chiều nào có ít lớp phụ thuộc hơn.

Với DP trên hai chuỗi độ dài n và m:

- Nếu n rất lớn, m nhỏ, dùng m làm chiều mảng.
- Nếu thuật toán đối xứng theo hai chuỗi, có thể hoán đổi vai trò đầu vào.
- Nếu công thức không đối xứng, phải kiểm tra việc hoán đổi có làm thay đổi ý nghĩa chuyển trạng thái không.

Với DP trên lưới R x C, có thể lưu một hàng dài C hoặc một cột dài R. Chọn chiều ngắn hơn có thể giảm bộ nhớ từ \(O(\max(R,C))\) xuống \(O(\min(R,C))\), nhưng cần chuyển đúng hướng phụ thuộc và điều kiện biên.

### Không được hoán đổi tùy tiện

Ví dụ, một bài toán có trạng thái dp[i][j] mà i biểu diễn số món đã xét, j biểu diễn sức chứa. Đổi hai chiều có thể làm công thức chuyển trạng thái hoặc ý nghĩa của thứ tự xét món thay đổi. Hãy xác định ý nghĩa của từng chiều trước khi tối ưu.

## 12. Nén DP nhiều chiều

Một số bài toán có trạng thái ba chiều:

\[
dp[i][j][k].
\]

Nếu công thức chỉ phụ thuộc vào lớp i hiện tại và một số lớp i trước đó, ta có thể nén chiều i.

Ví dụ:

\[
dp[i][j][k]
=
F(dp[i-1][j][k],dp[i-2][j][k],dp[i][j-1][k]).
\]

Vì công thức cần hai lớp trước theo i, ta cần giữ ít nhất hai lớp cũ cùng với lớp đang ghi, hoặc một bộ đệm vòng đủ lớn. Nếu còn phụ thuộc vào các ô trong lớp hiện tại, thứ tự duyệt j,k cũng phải phù hợp.

### Quy tắc tổng quát

Nếu lớp i phụ thuộc vào tối đa r lớp trước theo chiều i, và các lớp cũ không còn cần sau khi lớp mới được tính, có thể dùng \(r+1\) lớp lưu trữ.

Bộ nhớ đầy đủ có thể là:

\[
O(NJK),
\]

trong khi bộ đệm cuộn cần:

\[
O((r+1)JK).
\]

Nếu r là hằng số, bộ nhớ giảm từ \(O(NJK)\) xuống \(O(JK)\).

### Ví dụ: truy hồi bậc hai theo lớp

\[
dp[i][j]
=
dp[i-1][j]+dp[i-2][j]+w(i,j).
\]

Dùng hai mảng prev1 và prev2:

~~~text
prev2 = base_layer_before_previous
prev1 = first_layer

for i = 2 to n:
    current = array(m + 1)

    for j = 0 to m:
        current[j] = prev1[j] + prev2[j] + w(i, j)

    prev2 = prev1
    prev1 = current

return prev1
~~~

Nếu có phụ thuộc cùng lớp, cần bổ sung thứ tự cập nhật thích hợp. Ví dụ này chỉ minh họa trường hợp mỗi ô lớp mới dùng hai lớp cũ cùng cột.

## 13. Nén chiều và truy vết lời giải

Một bảng DP đầy đủ thường cho phép truy vết để tìm ra lựa chọn tạo nên kết quả tối ưu. Khi chỉ giữ một hoặc hai hàng, các trạng thái trước đó có thể đã bị ghi đè.

Vì vậy, cần phân biệt hai yêu cầu:

1. **Chỉ cần giá trị tối ưu:** nén chiều thường đủ.
2. **Cần dựng lại một nghiệm tối ưu cụ thể:** phải lưu thêm thông tin hoặc dùng một kỹ thuật truy vết khác.

### Ví dụ: ba lô 0/1

Mảng một chiều dp[c] cho biết giá trị tối ưu ở sức chứa c, nhưng không lưu trực tiếp món nào đã được chọn. Có thể:

- Lưu bảng quyết định chọn/không chọn cho từng món và sức chứa.
- Lưu một bit hoặc chỉ số tiền nhiệm cho các trạng thái cần truy vết.
- Dùng chia để trị để dựng nghiệm bằng cách tính lại các phần DP, như ý tưởng trong thuật toán Hirschberg cho LCS.
- Chấp nhận tính lại một số trạng thái để giảm bộ nhớ.

Mỗi cách có đánh đổi khác nhau giữa thời gian, bộ nhớ và độ phức tạp cài đặt.

### Lưu quyết định có thể vẫn tốn nhiều bộ nhớ

Nếu lưu một bit quyết định cho mỗi trạng thái của bài toán ba lô, bộ nhớ truy vết vẫn có thể là \(O(nW)\) bit, dù giá trị DP chỉ dùng \(O(W)\) số nguyên. Đây vẫn có thể là một cải thiện đáng kể nếu mỗi số nguyên chiếm nhiều bit, nhưng không còn là \(O(W)\) bit tổng thể.

Cần báo cáo riêng bộ nhớ của giá trị DP và bộ nhớ dùng để dựng lại nghiệm.

## 14. Nén chiều có làm giảm thời gian không?

Nén chiều chủ yếu là tối ưu bộ nhớ. Trong các ví dụ trên, mỗi trạng thái vẫn được tính một lần, nên thời gian thường giữ nguyên.

| Bài toán | Bảng đầy đủ | Bộ nhớ nén | Thời gian |
|---|---:|---:|---:|
| Đường đi trên lưới R x C | \(O(RC)\) | \(O(C)\) | \(O(RC)\) |
| Ba lô 0/1 | \(O(nW)\) | \(O(W)\) | \(O(nW)\) |
| Tổng tập con | \(O(nS)\) | \(O(S)\) | \(O(nS)\) |
| LCS | \(O(nm)\) | \(O(\min(n,m))\) cho giá trị | \(O(nm)\) |
| Khoảng cách chỉnh sửa | \(O(nm)\) | \(O(\min(n,m))\) cho giá trị | \(O(nm)\) |

Nén có thể cải thiện hiệu năng thực tế do:

- Dữ liệu nhỏ hơn nên có khả năng nằm trong cache.
- Ít cấp phát và khởi tạo mảng hơn.
- Giảm áp lực bộ nhớ và nguy cơ phân trang.
- Giảm lượng dữ liệu phải ghi ra bộ nhớ chính.

Nhưng cũng có thể có chi phí bổ sung do đổi mảng, sao chép hoặc thao tác modulo trong bộ đệm vòng. Cần đo thực nghiệm nếu muốn kết luận về tốc độ trên một hệ thống cụ thể.

## 15. Các trường hợp không thể nén trực tiếp

Không phải mọi DP đều chỉ cần một vài hàng.

### 15.1. Trạng thái tương lai cần nhiều lớp cũ

Nếu dp[i] phụ thuộc vào dp[i-1], dp[i-3] và dp[i-7], phải giữ đủ các lớp còn cần. Có thể dùng bộ đệm vòng kích thước lớn hơn, nhưng không thể chỉ giữ một hàng gần nhất.

### 15.2. Chuyển trạng thái phụ thuộc toàn bộ tiền tố

Nếu dp[i] cần tổng hoặc cực trị của tất cả trạng thái trước đó, có thể phải lưu cấu trúc tổng hợp như prefix sum, Fenwick tree hoặc segment tree. Nén chiều không có nghĩa là xóa mọi dữ liệu cũ; có thể thay bằng một cấu trúc tóm tắt đủ để trả lời truy vấn.

### 15.3. Cần dựng lại toàn bộ đường đi

Nếu phải xuất ra toàn bộ chuỗi lựa chọn hoặc đường đi, thông tin tiền nhiệm có thể cần được lưu. Có thể dùng kỹ thuật tái tính, chia để trị hoặc lưu quyết định gọn hơn, nhưng không được xóa thông tin cần thiết rồi giả định vẫn truy vết được.

### 15.4. Các trạng thái được dùng lại không theo thứ tự đơn giản

Một số DP trên đồ thị hoặc tập con có thứ tự trạng thái phức tạp. Nếu trạng thái cũ có thể được tham chiếu rất lâu sau đó, mảng cuộn theo một chiều tuyến tính có thể không đủ. Cần phân tích đồ thị phụ thuộc và thời điểm sử dụng cuối cùng.

## 16. Chứng minh tính đúng đắn sau khi nén

Một cách chứng minh dễ kiểm tra là dùng bất biến vòng lặp.

Bất biến mô tả ý nghĩa của từng vị trí mảng trước và sau mỗi lần cập nhật. Để chứng minh, cần ba phần:

1. **Khởi tạo:** mảng ban đầu biểu diễn đúng các trạng thái cơ sở.
2. **Duy trì:** nếu bất biến đúng trước một bước, thứ tự cập nhật và công thức chuyển trạng thái làm nó đúng sau bước đó.
3. **Kết thúc:** khi vòng lặp dừng, vị trí trả về chứa đúng trạng thái mục tiêu.

### Mẫu chứng minh cho mảng một hàng

Giả sử dp[i][j] chỉ phụ thuộc dp[i-1][j], dp[i][j-1] và dp[i-1][j-1]. Ta duyệt j tăng dần và dùng biến diagonal.

Trước khi cập nhật cột j:

- dp[j] là dp[i-1][j].
- dp[j-1] là dp[i][j-1].
- diagonal là dp[i-1][j-1].

Ba giá trị này đúng là ba tiền nhiệm cần cho công thức. Sau khi tính, dp[j] trở thành dp[i][j]. Ta gán old_up vào diagonal để chuẩn bị cho cột j+1.

Do đó, bất biến được duy trì ở mỗi cột. Khi hết hàng, dp[j] biểu diễn toàn bộ hàng i. Lặp qua mọi hàng, kết quả cuối cùng đúng.

### Chứng minh chiều duyệt ba lô 0/1

Bất biến trước khi xử lý món i: dp[c] là giá trị tối ưu dùng các món trước i với sức chứa c.

Khi duyệt c giảm dần, dp[c-w_i] chưa được cập nhật trong lượt món i vì c-w_i<c và vị trí nhỏ hơn chưa đến lượt. Vì vậy, nó vẫn đại diện cho lời giải không dùng món i. Công thức chọn hoặc bỏ món i là chính xác. Sau khi xử lý hết c, dp biểu diễn lời giải tối ưu dùng các món đến i.

Nếu duyệt tăng dần, dp[c-w_i] có thể đã bao gồm món i, nên bất biến không còn đúng cho bài toán 0/1.

## 17. Quy trình thiết kế nén chiều

Khi muốn giảm bộ nhớ một bảng DP, hãy thực hiện theo thứ tự:

1. **Viết trạng thái đầy đủ:** xác định ý nghĩa dp[i][j] hoặc dp[i][j][k].
2. **Viết công thức chuyển trạng thái:** liệt kê mọi trạng thái tiền nhiệm.
3. **Xác định thứ tự tính:** trạng thái nào được tính trước, trạng thái nào sau?
4. **Xác định thời điểm dùng cuối:** một giá trị cũ còn được trạng thái nào trong tương lai tham chiếu?
5. **Chọn số lớp cần giữ:** một hàng, hai hàng, r lớp hoặc bộ đệm vòng.
6. **Chọn chiều duyệt:** tăng hay giảm để phân biệt giá trị cũ và mới.
7. **Lưu biến phụ nếu cần:** giá trị đường chéo, giá trị trước khi ghi đè hoặc trạng thái biên.
8. **Khởi tạo chính xác:** bảo đảm các ô cơ sở và ô không hợp lệ có giá trị đúng.
9. **Viết bất biến:** nêu rõ mỗi ô mảng đại diện cho trạng thái nào tại thời điểm hiện tại.
10. **Kiểm tra trường hợp nhỏ:** kích thước bằng 0, 1, vật cản, trọng lượng vượt sức chứa và các biên.
11. **Tách truy vết:** nếu cần nghiệm cụ thể, quyết định lưu tiền nhiệm hoặc tính lại.
12. **Phân tích tài nguyên:** báo cáo thời gian, bộ nhớ DP, bộ nhớ truy vết và bộ nhớ đầu vào riêng.

## 18. Những lỗi thường gặp

**Nén chỉ vì muốn giảm bộ nhớ mà chưa đọc công thức.** Nếu một trạng thái tương lai còn dùng giá trị cũ, xóa hoặc ghi đè sớm sẽ làm sai kết quả.

**Dùng sai chiều duyệt.** Ba lô 0/1 cần duyệt giảm dần để không dùng một món nhiều lần; ba lô không giới hạn thường cần duyệt tăng dần để cho phép tái sử dụng.

**Quên lưu giá trị đường chéo.** LCS và khoảng cách chỉnh sửa cần dp[i-1][j-1]. Nếu ghi đè dp[j-1] trước khi dùng giá trị cũ, phải giữ nó trong một biến riêng.

**Khởi tạo sai hàng hoặc cột biên.** Giá trị cơ sở thường quyết định toàn bộ kết quả. Nén chiều không làm thay đổi ý nghĩa của các điều kiện biên.

**Không xóa trạng thái tại ô bị chặn.** Trong DP đường đi, một ô chặn phải đặt dp[j]=0. Nếu giữ giá trị cũ, đường đi có thể đi xuyên qua vật cản.

**Dùng hai hàng dù công thức cần nhiều lớp trước.** Số lớp cần giữ phải dựa trên độ trễ lớn nhất theo chiều được nén.

**Cho rằng nén chiều luôn giữ khả năng truy vết.** Mảng giá trị cuối cùng thường không chứa đủ thông tin để dựng lại nghiệm. Cần quyết định rõ đầu ra yêu cầu gì.

**Hoán đổi hai chiều tùy tiện.** Chỉ đổi vai trò hàng và cột khi công thức, điều kiện biên và ý nghĩa bài toán cho phép.

**Đồng nhất bộ nhớ DP với tổng bộ nhớ.** Mảng đầu vào, mảng truy vết, cấu trúc dữ liệu và stack đệ quy có thể vẫn chiếm bộ nhớ đáng kể.

**Đánh giá sai độ phức tạp thời gian.** Nén một bảng \(n\times m\) thành một hàng không làm số trạng thái cần tính giảm từ \(nm\) xuống m; thời gian thường vẫn \(O(nm)\).

## 19. Bài tập tự kiểm tra

### Bài 1 — Fibonacci

Một thuật toán tính Fibonacci bằng truy hồi \(F_i=F_{i-1}+F_{i-2}\). Cần giữ bao nhiêu giá trị trước để tính giá trị tiếp theo? Bộ nhớ phụ là bao nhiêu?

**Đáp án:** Chỉ cần hai giá trị trước và một biến tạm để cập nhật. Bộ nhớ phụ \(\Theta(1)\).

### Bài 2 — Đường đi trên lưới

Với:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1],
\]

hãy giải thích vì sao có thể dùng một mảng và phải duyệt cột theo chiều nào.

**Đáp án:** Duyệt tăng dần. dp[j] chưa cập nhật là giá trị phía trên; dp[j-1] đã cập nhật là giá trị bên trái.

### Bài 3 — Ba lô 0/1

Một món có trọng lượng 3 và giá trị 5, sức chứa W=6. Vì sao duyệt tăng dần có thể tạo ra giá trị 10 dù chỉ có một món?

**Đáp án:** dp[3] được cập nhật thành 5 rồi dp[6] đọc dp[3] mới và cộng thêm cùng món một lần nữa. Duyệt giảm dần tránh việc này.

### Bài 4 — Ba lô không giới hạn

Vì sao bài toán ba lô không giới hạn dùng chiều duyệt tăng dần?

**Đáp án:** Để dp[c-w] có thể đã bao gồm món hiện tại, cho phép sử dụng món đó nhiều lần.

### Bài 5 — Tổng tập con

Viết giả mã nén một chiều cho bài toán tổng tập con 0/1. Giải thích chiều duyệt.

**Đáp án:** Khởi tạo dp[0]=true, các ô khác false; với mỗi x, duyệt s từ S giảm xuống x và cập nhật dp[s] = dp[s] OR dp[s-x]. Duyệt giảm để mỗi phần tử chỉ được dùng một lần.

### Bài 6 — LCS một hàng

Khi nén LCS thành một mảng, biến diagonal đại diện cho trạng thái nào trước khi cập nhật dp[j]?

**Đáp án:** diagonal đại diện dp[i-1][j-1], tức giá trị đường chéo của hàng trước. Sau khi đọc dp[j] cũ vào old_up, gán old_up cho diagonal ở bước kế tiếp.

### Bài 7 — Hai hàng hay một hàng?

Khoảng cách chỉnh sửa có thể tính bằng hai hàng. Nêu ba trạng thái tiền nhiệm của dp[i][j] và cách lưu nếu chỉ dùng một hàng.

**Đáp án:** Cần trên dp[i-1][j], trái dp[i][j-1], chéo dp[i-1][j-1]. Một hàng dùng dp[j] cũ, dp[j-1] mới và biến diagonal lưu giá trị chéo cũ.

### Bài 8 — DP ba lớp

Một trạng thái dp[i][j] phụ thuộc dp[i-1][j] và dp[i-3][j]. Cần giữ bao nhiêu lớp nếu dùng bộ đệm vòng theo chiều i?

**Đáp án:** Cần bốn vị trí lớp để giữ các độ trễ 1 và 3 cùng lớp hiện tại: \(r+1=3+1=4\). Phải bảo đảm không ghi đè lớp i-3 trước khi dùng xong.

### Bài 9 — Truy vết

Một bài toán yêu cầu không chỉ giá trị tối ưu mà còn danh sách phần tử được chọn. Vì sao mảng DP nén có thể chưa đủ?

**Đáp án:** Các trạng thái cũ đã bị ghi đè, nên không còn biết lựa chọn nào tạo ra giá trị tối ưu. Cần lưu quyết định, tiền nhiệm hoặc dùng thuật toán tái tính để dựng nghiệm.

### Bài 10 — Phân tích tài nguyên

Một DP có n hàng, m cột, mỗi ô tính trong thời gian hằng số. Nếu nén thành một hàng, hãy nêu thời gian và bộ nhớ phụ, chưa tính dữ liệu đầu vào.

**Đáp án:** Vẫn tính \(nm\) ô nên thời gian \(O(nm)\); mảng nén có m+1 phần tử nên bộ nhớ phụ \(O(m)\).

## 20. Tiêu chí hoàn thành bài học

Bạn đã nắm được nén chiều và mảng cuộn khi có thể:

- Đọc công thức chuyển trạng thái để xác định các giá trị còn sống.
- Chọn số hàng hoặc lớp cần giữ dựa trên độ trễ phụ thuộc.
- Dùng hai hàng và đổi vai trò sau mỗi lớp.
- Cập nhật một hàng với thứ tự tăng hoặc giảm phù hợp.
- Giải thích bằng bất biến ý nghĩa của giá trị cũ và giá trị mới.
- Nén đúng DP đường đi trên lưới.
- Phân biệt chiều duyệt của ba lô 0/1 và ba lô không giới hạn.
- Nén bài toán tổng tập con, LCS và khoảng cách chỉnh sửa.
- Dùng biến phụ để bảo toàn giá trị đường chéo.
- Dùng bộ đệm vòng khi truy hồi cần nhiều lớp trước.
- Phân biệt lưu giá trị tối ưu với lưu thông tin truy vết.
- Báo cáo riêng thời gian, bộ nhớ DP, bộ nhớ truy vết và các vùng nhớ khác.

Nén chiều thành công khi mọi trạng thái tương lai vẫn nhận đúng các giá trị tiền nhiệm mà công thức chuyển trạng thái yêu cầu. Mảng cuộn giữ một số lớp còn sống; cập nhật tại chỗ tái sử dụng cùng một ô cho giá trị cũ và mới, nên chiều duyệt và các biến phụ phải được chứng minh bằng bất biến. Khi làm rõ phụ thuộc, thời điểm dùng cuối và yêu cầu truy vết, ta có thể giảm đáng kể bộ nhớ mà vẫn giữ nguyên kết quả và thời gian tính toán của quy hoạch động.
