# Chi phí khôi phục lời giải bên cạnh chỉ tính giá trị tối ưu

Quy hoạch động thường được giới thiệu qua việc tính một giá trị tối ưu: chi phí nhỏ nhất, lợi nhuận lớn nhất, độ dài dài nhất hoặc số cách hợp lệ. Nhưng trong nhiều bài toán thực tế, chỉ biết giá trị tối ưu là chưa đủ. Ta còn cần biết phải chọn những công việc nào, đi qua những đỉnh nào, ghép các đoạn ra sao hoặc thực hiện chuỗi quyết định nào để đạt được giá trị đó. Việc dựng lại một phương án cụ thể từ bảng quy hoạch động được gọi là **khôi phục lời giải** (solution reconstruction).

Khôi phục lời giải có chi phí thời gian và bộ nhớ riêng. Ta có thể lưu lại quyết định tốt nhất ở mỗi trạng thái, giữ bảng giá trị để truy vết ngược, hoặc tính lại một phần trạng thái khi cần. Mỗi cách tạo ra một đánh đổi khác nhau giữa bộ nhớ lưu trữ, thời gian tính lại và độ dài đầu ra.

Bài học này thuộc chương **Quy hoạch động** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung phân biệt chi phí tính giá trị tối ưu với chi phí khôi phục phương án, cách lưu quyết định và truy vết, cùng các phương án giảm bộ nhớ khi không thể giữ toàn bộ bảng.

## 1. Giá trị tối ưu và lời giải cụ thể là hai đầu ra khác nhau

Xét một bài toán tối ưu. Với mỗi trạng thái \(s\), quy hoạch động tính một giá trị:

\[
V(s)=\text{giá trị tối ưu của bài toán con tại trạng thái }s.
\]

Giá trị này có thể là:

- Chi phí nhỏ nhất để đi từ một điểm đến trạng thái \(s\).
- Lợi nhuận lớn nhất có thể đạt được với một số tài nguyên cho trước.
- Độ dài của dãy con chung dài nhất.
- Số phép toán ít nhất để biến đổi một chuỗi thành chuỗi khác.
- Giá trị lớn nhất của một phương án chia để trị hoặc một lịch công việc.

Nhưng giá trị \(V(s)\) thường không cho biết trực tiếp lựa chọn nào tạo ra nó. Nếu một trạng thái có nhiều phương án chuyển tiếp, ta cần xác định ít nhất một phương án đạt cực trị:

\[
\operatorname{choice}(s)
\in\arg\min_{a\in A(s)} C(s,a)
\]

hoặc:

\[
\operatorname{choice}(s)
\in\arg\max_{a\in A(s)} C(s,a),
\]

trong đó \(A(s)\) là tập lựa chọn hợp lệ từ trạng thái \(s\), còn \(C(s,a)\) là giá trị ứng viên khi chọn hành động \(a\), bao gồm giá trị của các trạng thái con.

**Tính giá trị tối ưu** trả lời câu hỏi: kết quả tốt nhất là bao nhiêu?

**Khôi phục lời giải** trả lời câu hỏi: cần chọn những gì để đạt kết quả đó?

Ví dụ, một thuật toán ba lô có thể tính được tổng giá trị lớn nhất là 42. Để sử dụng kết quả, ta còn cần biết những món đồ nào tạo ra tổng giá trị 42 và tổng trọng lượng không vượt sức chứa.

## 2. Mô hình trạng thái và quyết định

Một quy hoạch động thường có bốn thành phần:

1. **Trạng thái:** mô tả đầy đủ phần thông tin cần thiết để giải bài toán con.
2. **Giá trị DP:** giá trị tối ưu gắn với trạng thái.
3. **Chuyển trạng thái:** các hành động hoặc trạng thái con có thể được chọn.
4. **Điều kiện cơ sở:** trạng thái có lời giải trực tiếp, không cần phân rã tiếp.

Để khôi phục lời giải, ta bổ sung thông tin về quyết định đã tạo ra giá trị tối ưu. Có thể lưu:

- Hành động được chọn tại trạng thái.
- Chỉ số của trạng thái cha hoặc trạng thái con được chọn.
- Điểm chia tối ưu, chẳng hạn vị trí \(k\) chia một đoạn thành hai đoạn.
- Một mã lựa chọn đủ để tái tạo bước tiếp theo.

Thông tin này thường được gọi là **bảng quyết định**, **bảng truy vết**, **mảng cha** hoặc **con trỏ tiền nhiệm** (parent/predecessor).

Không nhất thiết phải lưu toàn bộ lời giải tại mỗi trạng thái. Ta chỉ cần lưu đủ thông tin để đi tiếp đến những trạng thái nhỏ hơn và cuối cùng tạo được phương án hoàn chỉnh.

## 3. Quy trình khôi phục lời giải

Một quy trình phổ biến gồm hai giai đoạn.

**Giai đoạn tính DP:**

- Tính giá trị tối ưu cho các trạng thái theo thứ tự phụ thuộc.
- Khi xét các lựa chọn, xác định lựa chọn nào đạt giá trị tối ưu.
- Lưu lựa chọn đó hoặc giữ đủ bảng giá trị để xác định lại lựa chọn sau này.

**Giai đoạn truy vết:**

- Bắt đầu từ trạng thái biểu diễn bài toán gốc hoặc trạng thái kết thúc tối ưu.
- Đọc quyết định đã lưu ở trạng thái hiện tại.
- Ghi nhận hành động hoặc phần tử được chọn.
- Chuyển đến trạng thái con tương ứng.
- Lặp lại cho đến khi gặp trạng thái cơ sở.
- Đảo thứ tự kết quả nếu truy vết đi từ cuối về đầu.

Mã giả tổng quát:

~~~text
compute_dp():
    for state in dependency_order:
        best_value = initial_value
        best_choice = NONE

        for action in valid_actions(state):
            candidate = value_of(action, state)
            if candidate improves best_value:
                best_value = candidate
                best_choice = action

        dp[state] = best_value
        choice[state] = best_choice

reconstruct(start_state):
    result = empty_sequence
    state = start_state

    while state is not a base state:
        action = choice[state]
        append action to result
        state = next_state(state, action)

    return result
~~~

Trong một số bài toán, truy vết bắt đầu từ trạng thái cuối cùng, chẳng hạn \(dp[n][W]\), rồi đi ngược về trạng thái cơ sở. Trong bài toán đường đi, ta thường bắt đầu từ đích và lần theo mảng cha về nguồn.

Hướng truy vết phụ thuộc cách định nghĩa trạng thái và chuyển trạng thái. Điều quan trọng là mỗi bước phải theo đúng một quyết định tối ưu đã được chứng minh trong giai đoạn tính DP.

## 4. Chi phí bổ sung khi lưu quyết định

Giả sử có \(S\) trạng thái DP. Nếu mỗi trạng thái lưu một quyết định có kích thước hằng số, bảng quyết định cần:

\[
O(S)
\]

bộ nhớ bổ sung.

Nếu bảng giá trị DP cũng cần \(O(S)\), tổng bộ nhớ thường vẫn là \(O(S)\) theo bậc tiệm cận, nhưng hằng số có thể tăng đáng kể do phải giữ cả giá trị và quyết định.

Ví dụ:

| Thành phần | Dung lượng |
|---|---:|
| Bảng giá trị DP | \(O(S)\) |
| Một lựa chọn cho mỗi trạng thái | \(O(S)\) |
| Bộ đệm lưu lời giải được dựng | \(O(L)\) |
| Ngăn xếp truy vết đệ quy, nếu dùng | \(O(H)\) |

Ở đây \(L\) là số bước hoặc số phần tử của lời giải đầu ra, còn \(H\) là độ sâu của thủ tục truy vết đệ quy. Không phải bài toán nào cũng cần cả bốn vùng nhớ; cần nêu rõ vùng nào được tính là bộ nhớ phụ.

Thời gian khôi phục thường phụ thuộc số quyết định được lần theo. Nếu mỗi bước truy vết có chi phí \(O(1)\) và lời giải gồm \(L\) bước:

\[
T_{\mathrm{reconstruct}}=O(L).
\]

Nếu cần tạo chuỗi, danh sách hoặc cấu trúc kết quả có \(L\) phần tử, riêng việc ghi đầu ra đã cần \(\Omega(L)\) thời gian. Do đó, cận \(O(L)\) là tối ưu theo kích thước đầu ra khi mỗi phần tử được tạo trong thời gian hằng số.

## 5. Lưu lựa chọn tốt nhất hay tính lại từ bảng giá trị?

Có hai cách phổ biến để truy vết.

### 5.1. Lưu lựa chọn ngay khi tính trạng thái

Khi tìm được giá trị tốt nhất cho trạng thái \(s\), lưu lựa chọn tương ứng:

~~~text
if candidate < best:
    best = candidate
    choice[state] = action
~~~

Ưu điểm:

- Truy vết nhanh vì mỗi trạng thái có sẵn lựa chọn.
- Không phải đánh giá lại các chuyển trạng thái.
- Có thể chỉ cần giữ bảng quyết định nếu bảng giá trị không còn cần sau khi tính xong, tùy thuật toán.

Chi phí:

- Cần bộ nhớ cho lựa chọn ở các trạng thái.
- Nếu số lựa chọn lớn hoặc mỗi lựa chọn cần dữ liệu dài, dung lượng lưu có thể không còn là hằng số mỗi trạng thái.
- Phải xử lý nhất quán trường hợp nhiều lựa chọn cùng đạt tối ưu.

### 5.2. Tính lại quyết định khi truy vết

Nếu vẫn giữ bảng giá trị DP, có thể xem lại các lựa chọn hợp lệ và tìm lựa chọn thỏa phương trình truy hồi:

~~~text
reconstruct(state):
    while state is not base:
        for action in valid_actions(state):
            if candidate_value(action, state) == dp[state]:
                choose action
                state = next_state(state, action)
                break
~~~

Ưu điểm:

- Không cần lưu riêng một bảng quyết định.
- Có thể tiết kiệm bộ nhớ nếu bảng DP vốn đã được giữ.

Nhược điểm:

- Phải kiểm tra lại các lựa chọn ở mỗi trạng thái truy vết.
- Cần bảo đảm phép so sánh đúng, nhất là khi giá trị là số thực.
- Nếu bảng DP đã bị nén hoặc xóa, có thể không đủ thông tin để kiểm tra lựa chọn.

Gọi \(d(s)\) là số lựa chọn cần kiểm tra ở trạng thái \(s\). Nếu truy vết đi qua tập trạng thái \(P\), thời gian tìm lại quyết định có cận:

\[
O\left(\sum_{s\in P}d(s)\right).
\]

Nếu số lựa chọn mỗi trạng thái bị chặn bởi hằng số, chi phí này là \(O(L)\). Nếu mỗi trạng thái có rất nhiều lựa chọn, việc quét lại có thể đáng kể hơn.

## 6. Ví dụ 1: khôi phục tập món đồ trong bài toán ba lô 0/1

Cho \(n\) món đồ. Món \(i\) có trọng lượng \(w_i\) và giá trị \(v_i\). Ba lô có sức chứa \(W\). Mỗi món chỉ được chọn tối đa một lần.

Đặt:

\[
dp[i][c]
=\text{giá trị lớn nhất dùng các món }1,\ldots,i
\text{ với sức chứa }c.
\]

Với trọng lượng và giá trị không âm, truy hồi là:

\[
dp[i][c]=
\begin{cases}
dp[i-1][c], & w_i>c,\\
\max(dp[i-1][c],\ dp[i-1][c-w_i]+v_i), & w_i\leq c.
\end{cases}
\]

Điều kiện cơ sở:

\[
dp[0][c]=0.
\]

Ta tính bảng theo \(i\) tăng dần và \(c\) từ 0 đến \(W\). Có \(O(nW)\) trạng thái, mỗi trạng thái xét tối đa hai lựa chọn, nên:

\[
T_{\mathrm{value}}=O(nW).
\]

### 6.1. Khôi phục bằng cách so sánh hai lựa chọn

Sau khi tính xong, giá trị tối ưu là \(dp[n][W]\). Bắt đầu từ \(i=n\), \(c=W\):

~~~text
selected = empty list
i = n
c = W

while i > 0:
    if dp[i][c] == dp[i - 1][c]:
        # Có thể bỏ món i mà vẫn giữ giá trị tối ưu
        i = i - 1
    else:
        # Món i được chọn trong phương án tối ưu đã xác định
        append i to selected
        c = c - w[i]
        i = i - 1

reverse(selected)
~~~

Khi hai lựa chọn cùng đạt giá trị tối ưu, điều kiện bằng nhau ở trên chọn bỏ món \(i\). Đây là một cách phá hòa hợp lệ; kết quả có thể khác một phương án tối ưu khác nhưng vẫn đạt giá trị tối ưu.

Mỗi vòng lặp giảm \(i\) một đơn vị, nên có tối đa \(n\) bước:

\[
T_{\mathrm{reconstruct}}=O(n).
\]

Đảo danh sách đã chọn tốn \(O(k)\), trong đó \(k\leq n\), nên tổng thời gian khôi phục vẫn là \(O(n)\). Nếu phải xuất danh sách \(k\) món, thời gian ghi đầu ra cũng là \(O(k)\).

### 6.2. Lưu bảng quyết định

Thay vì so sánh lại các giá trị, ta có thể lưu:

\[
take[i][c]=
\begin{cases}
1,&\text{nếu chọn món }i\text{ trong phương án tối ưu},\\
0,&\text{nếu bỏ món }i.
\end{cases}
\]

Khi tính:

~~~text
skip = dp[i - 1][c]
take_value = -infinity
if w[i] <= c:
    take_value = dp[i - 1][c - w[i]] + v[i]

if take_value > skip:
    dp[i][c] = take_value
    take[i][c] = true
else:
    dp[i][c] = skip
    take[i][c] = false
~~~

Khi truy vết, đọc mảng take; nếu đúng thì thêm món \(i\) và giảm sức chứa đi \(w_i\). Sau đó giảm \(i\) trong mọi trường hợp.

Bảng take có \(O(nW)\) ô, mỗi ô chỉ cần một bit hoặc một đơn vị lưu trữ tương ứng. Chi phí tính giá trị vẫn là \(O(nW)\), thời gian khôi phục là \(O(n)\), còn bộ nhớ tăng thêm \(O(nW)\).

### 6.3. Nếu chỉ dùng mảng một chiều thì sao?

Để tính giá trị ba lô 0/1, ta có thể dùng mảng:

\[
dp[c],\qquad 0\leq c\leq W,
\]

và duyệt \(c\) giảm dần cho từng món. Bộ nhớ giá trị giảm từ \(O(nW)\) xuống \(O(W)\).

Nhưng sau khi cập nhật xong một món, mảng một chiều không còn giữ riêng các hàng \(dp[i-1][c]\). Vì vậy, không thể dùng cách truy vết hai chiều ở trên nếu không lưu thêm thông tin.

Các lựa chọn gồm:

- Lưu bảng quyết định take, vẫn tốn \(O(nW)\) bộ nhớ cho truy vết.
- Giữ lại các hàng DP cần thiết, làm bộ nhớ lớn hơn cách chỉ lưu một hàng.
- Tính lại các đoạn của DP trong lúc truy vết, đổi thời gian lấy bộ nhớ.
- Dùng kỹ thuật chia để trị hoặc checkpoint nếu bài toán và cấu trúc truy hồi hỗ trợ.

Điểm quan trọng: tối ưu bộ nhớ cho **giá trị** không tự động giữ lại đủ thông tin để khôi phục **lời giải**.

## 7. Ví dụ 2: khôi phục dãy con chung dài nhất (LCS)

Cho hai chuỗi \(X\) độ dài \(m\) và \(Y\) độ dài \(n\). LCS là dãy con chung có độ dài lớn nhất; các ký tự trong dãy con giữ nguyên thứ tự nhưng không nhất thiết liên tiếp.

Đặt:

\[
dp[i][j]=LCS(X[1..i],Y[1..j]).
\]

Truy hồi:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1,&X_i=Y_j,\\
\max(dp[i-1][j],dp[i][j-1]),&X_i\ne Y_j.
\end{cases}
\]

Điều kiện cơ sở:

\[
dp[0][j]=dp[i][0]=0.
\]

Có \(O(mn)\) trạng thái, mỗi trạng thái tính trong \(O(1)\), nên thời gian tính độ dài LCS là \(O(mn)\). Giá trị tối ưu là \(dp[m][n]\).

### 7.1. Truy vết từ ô cuối

Bắt đầu tại \((i,j)=(m,n)\):

- Nếu \(X_i=Y_j\), ký tự đó thuộc một LCS tối ưu; ghi nhận nó rồi chuyển đến \((i-1,j-1)\).
- Nếu \(X_i\ne Y_j\), so sánh \(dp[i-1][j]\) và \(dp[i][j-1]\). Đi về ô có giá trị lớn hơn.
- Nếu hai ô bằng nhau, có thể chọn một trong hai hướng; cả hai đều có thể dẫn đến một LCS tối ưu.
- Dừng khi \(i=0\) hoặc \(j=0\).

Mã giả:

~~~text
i = m
j = n
answer = empty sequence

while i > 0 and j > 0:
    if X[i] == Y[j]:
        append X[i] to answer
        i = i - 1
        j = j - 1
    else if dp[i - 1][j] > dp[i][j - 1]:
        i = i - 1
    else:
        j = j - 1

reverse(answer)
~~~

Mỗi bước giảm ít nhất một chỉ số, nên có không quá \(m+n\) bước:

\[
T_{\mathrm{reconstruct}}=O(m+n).
\]

Độ dài LCS không vượt quá \(\min(m,n)\), do đó việc lưu và đảo kết quả tốn \(O(\min(m,n))\) bộ nhớ. Tổng thời gian tính giá trị và khôi phục vẫn là \(O(mn)\), nhưng khôi phục có bậc nhỏ hơn phần tính bảng khi \(m,n\) lớn.

### 7.2. Nếu chỉ lưu hai hàng để tính độ dài

Ta có thể tính LCS length bằng hai hàng DP liên tiếp, dùng \(O(\min(m,n))\) bộ nhớ thay vì \(O(mn)\). Tuy nhiên, khi chỉ còn hai hàng cuối, các ô cũ cần cho truy vết đã bị ghi đè.

Muốn khôi phục dãy con, có thể:

- Giữ toàn bộ bảng dp.
- Lưu thêm quyết định hoặc thông tin cần thiết cho từng ô.
- Dùng thuật toán chia để trị như Hirschberg: tính các hàng tiến và lùi để tìm điểm chia tối ưu, rồi đệ quy khôi phục hai nửa.

Hirschberg khôi phục được một LCS với thời gian \(O(mn)\) và bộ nhớ phụ tuyến tính theo độ dài chuỗi ngắn hơn, ngoài vùng lưu đầu ra và chi phí ngăn xếp đệ quy. Kỹ thuật này tiết kiệm bộ nhớ bảng nhưng cần tính lại các hàng DP ở những bài toán con.

## 8. Ví dụ 3: khôi phục cách đặt ngoặc tối ưu trong nhân chuỗi ma trận

Cho \(n\) ma trận \(A_1,\ldots,A_n\), trong đó kích thước tương thích để nhân theo thứ tự. Phép nhân ma trận có tính kết hợp, nên nhiều cách đặt ngoặc cho cùng một tích có thể có chi phí khác nhau.

Đặt:

\[
m[i][j]=\text{chi phí nhân tối thiểu cho }A_i\cdots A_j.
\]

Nếu kích thước các ma trận được mô tả bởi \(p_0,p_1,\ldots,p_n\), truy hồi là:

\[
m[i][j]=
\min_{i\leq k<j}
\left(
m[i][k]+m[k+1][j]+p_{i-1}p_kp_j
\right).
\]

Điều kiện cơ sở:

\[
m[i][i]=0.
\]

Ta lưu thêm:

\[
split[i][j]
=\text{vị trí }k\text{ đạt chi phí nhỏ nhất}.
\]

Khi khôi phục, dùng split để dựng cây biểu thức:

~~~text
build(i, j):
    if i == j:
        return "A" + i

    k = split[i][j]
    left = build(i, k)
    right = build(k + 1, j)
    return "(" + left + " x " + right + ")"
~~~

Việc tính bảng có \(O(n^2)\) trạng thái và mỗi trạng thái thử \(O(n)\) điểm chia:

\[
T_{\mathrm{value}}=O(n^3).
\]

Bảng split có \(O(n^2)\) phần tử. Cây biểu thức cuối có \(n\) lá và \(n-1\) nút nhân, nên dựng cây hoặc chuỗi đặt ngoặc cần \(O(n)\) thời gian nếu mỗi nút được tạo trong thời gian hằng số và đầu ra được nối bằng cấu trúc phù hợp.

Ví dụ này minh họa rằng quyết định cần lưu không nhất thiết là một hành động đơn giản như chọn/bỏ. Nó có thể là một điểm chia, một cạnh cha hoặc một chỉ số chuyển trạng thái.

## 9. Khôi phục đường đi ngắn nhất trong đồ thị có hướng không chu trình

Một bài toán đường đi cũng có thể được biểu diễn bằng quy hoạch động. Với đồ thị có hướng không chu trình (DAG), ta có thể duyệt các đỉnh theo thứ tự topo. Đặt:

\[
dist[v]=\text{độ dài đường đi ngắn nhất từ nguồn }s\text{ đến }v.
\]

Khi xét cạnh \(u\to v\) có trọng số \(w(u,v)\), nếu:

\[
dist[u]+w(u,v)<dist[v],
\]

ta cập nhật:

\[
dist[v]=dist[u]+w(u,v),
\qquad parent[v]=u.
\]

Mảng parent lưu đỉnh đứng ngay trước \(v\) trên đường đi tốt nhất được ghi nhận.

Sau khi xử lý các đỉnh theo thứ tự topo, nếu đích \(t\) có đường đi, truy vết:

~~~text
path = empty list
v = t

while v != NONE:
    append v to path
    if v == s:
        break
    v = parent[v]

reverse(path)
~~~

Nếu đường đi có \(L\) đỉnh, thời gian truy vết là \(O(L)\), còn mảng cha dùng \(O(V)\) bộ nhớ cho \(V\) đỉnh. Thời gian tính khoảng cách bằng duyệt topo và xét cạnh là \(O(V+E)\), với \(E\) là số cạnh.

Đồ thị DAG bảo đảm các cạnh đi theo thứ tự topo nên đường truy vết không tạo chu trình. Với bài toán có chu trình, cần thiết kế quy tắc cập nhật cha để bảo đảm chuỗi cha kết thúc và không tạo vòng lặp.

## 10. Công thức chi phí tổng quát

Gọi:

- \(S\): số trạng thái được tính.
- \(E\): tổng số chuyển trạng thái được xét trong giai đoạn tính DP.
- \(P\): tập trạng thái được đi qua khi khôi phục một lời giải.
- \(d(s)\): số lựa chọn phải kiểm tra tại trạng thái \(s\) nếu không lưu sẵn quyết định.
- \(L\): kích thước đầu ra được tạo.

Nếu mỗi trạng thái được tính bằng cách xét mọi chuyển tiếp và mỗi chuyển tiếp có chi phí hằng số:

\[
T_{\mathrm{DP}}=O(S+E).
\]

Nếu lưu quyết định tốt nhất cho mỗi trạng thái và mỗi bước truy vết tốn \(O(1)\):

\[
T_{\mathrm{reconstruct}}=O(|P|+L).
\]

Trong nhiều bài toán, mỗi bước truy vết tạo một phần tử đầu ra, nên \(|P|=O(L)\), và có thể viết:

\[
T_{\mathrm{reconstruct}}=O(L).
\]

Nếu không lưu quyết định mà phải quét các lựa chọn để tìm lại:

\[
T_{\mathrm{reconstruct}}
=O\left(\sum_{s\in P}d(s)+L\right).
\]

Bộ nhớ bổ sung khi lưu một lựa chọn có kích thước hằng số cho mỗi trạng thái là \(O(S)\). Nếu một trạng thái cần lưu danh sách nhiều lựa chọn, dung lượng phụ thuộc tổng số lựa chọn được giữ.

Tổng thời gian:

\[
T_{\mathrm{total}}
=T_{\mathrm{DP}}+T_{\mathrm{reconstruct}}.
\]

Nếu \(T_{\mathrm{DP}}\) lớn hơn nhiều \(L\), phần khôi phục có thể không đổi bậc thời gian tổng. Dù vậy, nó vẫn cần được tính và có thể làm tăng đáng kể bộ nhớ.

## 11. Đầu ra có thể quyết định cận dưới

Giả sử thuật toán phải trả về một dãy gồm \(L\) phần tử. Trong mô hình mỗi lần ghi một phần tử tốn \(O(1)\), riêng việc tạo đầu ra cần:

\[
\Omega(L)
\]

thời gian.

Do đó, một thủ tục khôi phục \(O(L)\) là tối ưu theo kích thước đầu ra. Không thể kỳ vọng khôi phục một đường đi dài \(L\) trong thời gian \(o(L)\) nếu phải xuất từng đỉnh.

Nếu chỉ cần giá trị tối ưu, thuật toán có thể không cần tạo đầu ra dài. Ví dụ, tính độ dài LCS chỉ trả về một số nguyên; khôi phục chuỗi LCS phải tạo tối đa \(\min(m,n)\) ký tự.

Khi so sánh hai thuật toán, cần thống nhất yêu cầu đầu ra. Một thuật toán trả về giá trị tối ưu và một thuật toán trả về cả phương án không thực hiện cùng một nhiệm vụ.

## 12. Lưu một quyết định hay lưu toàn bộ lời giải tại mỗi trạng thái?

Một cách cài đặt dễ viết nhưng có thể tốn kém là lưu toàn bộ phương án tốt nhất trong mỗi ô DP. Ví dụ, tại mỗi trạng thái ba lô, ta sao chép danh sách món đồ đang chọn để tạo danh sách mới.

Nếu có \(S\) trạng thái và mỗi lời giải trung gian dài tối đa \(L\), cách lưu bản sao có thể tốn đến:

\[
O(SL)
\]

bộ nhớ, và thời gian sao chép cũng có thể tăng tương ứng.

Thông thường nên lưu một mã quyết định hoặc một con trỏ đến trạng thái trước đó:

~~~text
choice[state] = selected_action
~~~

hoặc:

~~~text
parent[state] = predecessor_state
~~~

Sau khi DP hoàn tất, chỉ dựng lời giải một lần bằng cách lần theo các con trỏ. Cách này thường giảm bộ nhớ từ lưu nhiều bản sao lời giải xuống \(O(S)\) cho bảng quyết định, cộng \(O(L)\) cho đầu ra.

Nếu trạng thái có thể có nhiều tiền nhiệm tối ưu và yêu cầu chỉ cần **một** lời giải, lưu một tiền nhiệm đủ. Nếu cần **tất cả** lời giải tối ưu, phải lưu hoặc tái tạo toàn bộ các nhánh tối ưu; số lời giải có thể tăng theo hàm mũ.

## 13. Xử lý nhiều phương án cùng tối ưu

Một trạng thái có thể có nhiều lựa chọn đạt cùng giá trị tối ưu. Ví dụ:

\[
dp[s]=\min(dp[s_1]+c_1,\ dp[s_2]+c_2).
\]

Nếu hai vế bằng nhau, cả hai chuyển tiếp đều hợp lệ trong một lời giải tối ưu.

Có ba yêu cầu thường gặp:

1. **Trả về bất kỳ một lời giải tối ưu:** lưu một lựa chọn đạt tối ưu; nếu hòa, chọn theo một quy tắc cố định.
2. **Trả về lời giải tối ưu theo tiêu chí phụ:** bổ sung quy tắc phá hòa, chẳng hạn ít phần tử hơn, thứ tự từ điển nhỏ hơn hoặc ưu tiên một hành động.
3. **Liệt kê mọi lời giải tối ưu:** lưu hoặc tái tạo tất cả chuyển tiếp đạt tối ưu và duyệt toàn bộ đồ thị các lựa chọn tối ưu.

Trường hợp thứ ba có thể có đầu ra rất lớn. Nếu có \(K\) lời giải, thời gian liệt kê ít nhất là \(\Omega(K)\), chưa kể kích thước của từng lời giải. Một bảng quyết định chỉ giữ một lựa chọn không đáp ứng yêu cầu liệt kê tất cả.

Khi có số thực, so sánh bằng chính xác có thể không phù hợp do sai số dấu phẩy động. Có thể cần số học chính xác, số nguyên đã co giãn, hoặc một ngưỡng sai số được xác định rõ. Quy tắc so sánh trong truy vết phải nhất quán với quy tắc dùng khi tính DP.

## 14. Giảm bộ nhớ bằng truy vết chia để trị

Một số bài toán có thể khôi phục lời giải mà không giữ toàn bộ bảng DP. Ý tưởng chung:

1. Chia bài toán ban đầu thành hai phần.
2. Tính thông tin DP từ đầu đến một đường biên.
3. Tính thông tin DP từ cuối về đường biên đó.
4. Kết hợp hai kết quả để xác định điểm chia nằm trên một lời giải tối ưu.
5. Đệ quy khôi phục lời giải ở hai phần.

Hirschberg cho LCS là ví dụ. Thay vì giữ toàn bộ bảng \(m\times n\), thuật toán dùng các hàng DP tiến và lùi để tìm vị trí chia. Sau đó giải hai bài toán con. Thời gian vẫn \(O(mn)\), nhưng bộ nhớ phụ giảm xuống tuyến tính theo chiều dài chuỗi ngắn hơn, ngoài đầu ra và ngăn xếp đệ quy.

Kỹ thuật này có ích khi:

- Bảng DP hai chiều quá lớn để giữ trong RAM.
- Công thức có thể tính giá trị trên một đường biên với bộ nhớ nhỏ.
- Có thể tìm điểm chia tối ưu bằng cách kết hợp kết quả từ hai phía.

Không phải mọi bài toán DP đều có phép chia phù hợp. Muốn áp dụng, cần chứng minh điểm chia được chọn nằm trên ít nhất một lời giải tối ưu.

## 15. Checkpoint và tính lại một phần

Một phương án khác là lưu các mốc thay vì lưu quyết định ở mọi trạng thái. Ví dụ, trong DP theo từng lớp:

- Lưu bảng giá trị tại một số lớp cách nhau \(q\) bước.
- Khi cần khôi phục một đoạn, tính lại các lớp ở giữa từ checkpoint gần nhất.
- Dựng quyết định trong đoạn đó rồi tiếp tục sang đoạn trước.

Nếu số lớp là \(n\), lưu một checkpoint mỗi \(q\) lớp có thể giảm số bảng phải giữ, nhưng cần thêm thời gian tính lại. Chi phí chính xác phụ thuộc kích thước mỗi lớp, số checkpoint và số lần tái tính.

Đánh đổi tổng quát:

| Cách làm | Bộ nhớ quyết định | Thời gian khôi phục |
|---|---:|---:|
| Lưu quyết định mọi trạng thái | \(O(S)\) | Thường \(O(L)\) |
| Giữ bảng giá trị và suy ra lựa chọn | Không cần bảng quyết định riêng | Có thêm chi phí quét lựa chọn |
| Checkpoint và tính lại | Thấp hơn lưu mọi trạng thái, tùy khoảng cách checkpoint | Tăng do tính lại |
| Chia để trị khôi phục | Có thể giảm bộ nhớ bảng | Thường cần tính lại các phần DP |

Không có một lựa chọn luôn tốt nhất. Cần cân nhắc giới hạn RAM, thời gian cho phép, chi phí truy cập dữ liệu và độ phức tạp của việc chứng minh khôi phục đúng.

## 16. Tính đúng đắn của thủ tục khôi phục

Một thủ tục khôi phục đúng cần bảo đảm ba thuộc tính.

**Quyết định tối ưu:** với mỗi trạng thái được truy vết, quyết định lưu phải đạt giá trị tối ưu theo phương trình truy hồi của trạng thái đó.

**Tiến triển:** sau mỗi bước, thủ tục phải chuyển đến trạng thái nhỏ hơn theo một thứ tự tốt, hoặc tiến về một trạng thái cơ sở. Điều này bảo đảm quá trình kết thúc.

**Tính nhất quán:** các quyết định liên tiếp phải tạo thành một phương án hợp lệ. Ví dụ, trong ba lô 0/1, khi chọn món \(i\), trạng thái tiếp theo phải giảm sức chứa và giảm chỉ số món; không được chọn lại cùng món.

Có thể chứng minh bằng quy nạp theo trạng thái:

1. Ở trạng thái cơ sở, lời giải rỗng hoặc lời giải trực tiếp là hợp lệ và tối ưu.
2. Giả sử thủ tục khôi phục đúng cho các trạng thái con nhỏ hơn.
3. Quyết định lưu tại trạng thái hiện tại đạt tối ưu theo truy hồi.
4. Ghép quyết định đó với lời giải tối ưu đã khôi phục từ trạng thái con tạo ra một lời giải hợp lệ, có giá trị đúng bằng giá trị DP.

Vì vậy lời giải được dựng là tối ưu.

## 17. Bảo đảm truy vết kết thúc

Một lỗi nghiêm trọng là bảng cha hoặc bảng quyết định tạo thành chu trình. Khi đó truy vết có thể lặp vô hạn.

Để tránh lỗi:

- Thiết kế chuyển trạng thái sao cho mỗi bước giảm một chỉ số, giảm kích thước bài toán hoặc đi theo thứ tự topo.
- Không cập nhật tiền nhiệm theo cách tạo chu trình trong đồ thị trạng thái.
- Xác định rõ trạng thái cơ sở và điều kiện dừng của vòng truy vết.
- Có thể đặt giới hạn số bước theo số trạng thái hoặc số lớp làm kiểm tra phòng vệ trong chương trình thực tế.

Trong DP theo thứ tự chỉ số, ví dụ \(dp[i][j]\) phụ thuộc vào các ô có chỉ số nhỏ hơn, truy vết thường giảm \(i\), \(j\) hoặc cả hai. Trong DAG, truy vết theo parent đi ngược thứ tự topo nên không thể quay lại một đỉnh đã đứng sau chính nó.

Nếu nhiều lựa chọn cùng tối ưu, mọi lựa chọn được lưu phải vẫn tiến về trạng thái nhỏ hơn. Không được chọn một chuyển tiếp chỉ vì giá trị bằng nhau nếu chuyển tiếp đó không bảo đảm kết thúc.

## 18. Chi phí I/O và lưu quyết định ngoài bộ nhớ

Khi số trạng thái rất lớn, bảng quyết định có thể không vừa RAM. Khi đó, chi phí lưu và đọc quyết định có thể trở thành một phần đáng kể của thời gian.

Nếu mỗi bản ghi quyết định có kích thước \(r\) byte và có \(S\) trạng thái, dung lượng thô là:

\[
S\cdot r\text{ byte}.
\]

Nếu dữ liệu được đọc theo khối kích thước \(B\), số lần đọc khối tối thiểu phụ thuộc cách bố trí và thứ tự truy vết. Truy vết ngược có thể đọc các ô theo thứ tự không tuần tự, gây nhiều lần truy cập ngẫu nhiên.

Một số cách giảm chi phí:

- Lưu quyết định ở dạng mã nhỏ, chẳng hạn một bit cho chọn/bỏ hoặc vài bit cho hướng đi.
- Bố trí các quyết định theo thứ tự truy vết thường dùng.
- Gom dữ liệu theo khối và giữ các khối gần nhau trong bộ đệm.
- Dùng checkpoint để giảm lượng dữ liệu phải ghi và đọc.
- Cân nhắc tính lại khi chi phí CPU thấp hơn chi phí I/O ngẫu nhiên.

Mô hình RAM có thể xem truy cập một ô là \(O(1)\), nhưng mô hình I/O phải tính số khối đọc/ghi. Hai mô hình trả lời hai câu hỏi hiệu năng khác nhau.

## 19. Đo thực nghiệm chi phí khôi phục

Khi đánh giá một cài đặt DP, nên đo riêng giai đoạn tính giá trị và giai đoạn khôi phục:

- Thời gian xây dựng bảng giá trị.
- Thời gian tạo bảng quyết định.
- Thời gian truy vết.
- Số trạng thái được đi qua khi khôi phục.
- Độ dài đầu ra.
- Bộ nhớ cực đại của bảng giá trị, bảng quyết định và vùng kết quả.
- Số byte đọc/ghi nếu quyết định được lưu ngoài RAM.

Nên chạy nhiều kích thước đầu vào và ghi nhận xu hướng. Ví dụ, nếu số trạng thái tăng gấp bốn khi mỗi chiều tăng gấp đôi, thời gian tính bảng \(O(mn)\) có thể tăng gần bốn lần; trong khi độ dài đường truy vết chỉ tăng theo \(m+n\).

Đo đạc có thể bị ảnh hưởng bởi cấp phát bộ nhớ, cache, bộ thu gom rác, cách nối chuỗi và lưu trữ đầu ra. Nếu nối chuỗi bằng cách tạo bản sao mới ở mỗi bước, tổng chi phí có thể cao hơn tuyến tính. Dùng bộ đệm hoặc cấu trúc danh sách rồi chuyển đổi một lần giúp phản ánh gần hơn chi phí \(O(L)\) dự kiến.

## 20. Bảng tổng hợp các ví dụ

| Bài toán | Chi phí tính giá trị | Thông tin khôi phục | Thời gian khôi phục điển hình |
|---|---:|---|---:|
| Ba lô 0/1 | \(O(nW)\) | Bảng DP hoặc quyết định chọn/bỏ | \(O(n)\) |
| LCS | \(O(mn)\) | Bảng DP hoặc hướng truy vết | \(O(m+n)\) |
| Nhân chuỗi ma trận | \(O(n^3)\) | Điểm chia split[i][j] | \(O(n)\) để dựng cây/đặt ngoặc |
| Đường đi ngắn nhất trên DAG | \(O(V+E)\) | Mảng tiền nhiệm parent | \(O(L)\) |

Các cận trên giả định mỗi lần đọc quyết định hoặc tiền nhiệm có chi phí hằng số và đầu ra được tạo hiệu quả. Bộ nhớ bảng DP và quyết định phải được cộng riêng.

## 21. Quy trình lựa chọn cách khôi phục

Khi thiết kế một thuật toán quy hoạch động, hãy thực hiện theo trình tự:

1. **Xác định đầu ra:** bài toán chỉ cần giá trị tối ưu, một lời giải tối ưu hay tất cả lời giải tối ưu?
2. **Xác định trạng thái kết thúc:** ô DP hoặc trạng thái nào biểu diễn bài toán gốc?
3. **Xác định quyết định tối ưu:** mỗi trạng thái cần lưu hành động, tiền nhiệm hay điểm chia nào?
4. **Chọn cách lưu:** lưu quyết định riêng, suy ra từ bảng giá trị, hoặc dùng checkpoint/chia để trị.
5. **Kiểm tra tiến triển:** mỗi bước truy vết phải tiến về trạng thái cơ sở.
6. **Tính thời gian khôi phục:** đếm số trạng thái được đi qua, số lựa chọn phải quét và chi phí tạo đầu ra.
7. **Tính bộ nhớ:** cộng bảng DP, bảng quyết định, vùng kết quả và stack truy vết.
8. **Xử lý trường hợp hòa:** xác định cần một phương án bất kỳ, phương án theo tiêu chí phụ hay toàn bộ phương án.
9. **Kiểm tra tính đúng đắn:** chứng minh các quyết định lưu đạt tối ưu và ghép thành phương án hợp lệ.
10. **Đo khi cần:** đo riêng thời gian tính bảng, truy vết, cấp phát và I/O.

## 22. Những lỗi thường gặp

- **Cho rằng giá trị tối ưu chính là lời giải:** một con số như chi phí nhỏ nhất không chỉ ra chuỗi hành động đạt được nó.
- **Lưu toàn bộ lời giải ở mọi trạng thái:** sao chép danh sách hoặc chuỗi trong mỗi ô có thể làm bộ nhớ và thời gian tăng rất lớn.
- **Nén bảng DP rồi vẫn mong truy vết trực tiếp:** các hàng hoặc trạng thái cũ có thể đã bị ghi đè.
- **Không lưu quyết định và cũng không giữ đủ giá trị:** khi đó không thể xác định lại bước tối ưu.
- **Bỏ qua trường hợp hòa:** một lựa chọn bất kỳ có thể đủ cho một lời giải tối ưu, nhưng không đủ nếu yêu cầu liệt kê tất cả hoặc ưu tiên tiêu chí phụ.
- **Đếm thiếu chi phí đầu ra:** tạo \(L\) phần tử cần ít nhất \(\Omega(L)\) thời gian trong mô hình thông thường.
- **Dùng phép so sánh số thực không nhất quán:** truy vết có thể không nhận ra chuyển tiếp đã tạo giá trị DP do sai số.
- **Tạo chu trình trong bảng tiền nhiệm:** truy vết không kết thúc nếu các con trỏ quay lại trạng thái đã đi qua.
- **Nhầm thời gian khôi phục với thời gian tính DP:** hai giai đoạn có số trạng thái và chi phí khác nhau.
- **Không tính I/O:** bảng quyết định lớn có thể làm truy vết bị giới hạn bởi đọc/ghi thay vì số phép toán CPU.

## 23. Tự kiểm tra

**Câu 1.** Tính giá trị tối ưu khác khôi phục lời giải ở điểm nào?

**Đáp án:** Tính giá trị tối ưu tìm ra con số tốt nhất của bài toán; khôi phục lời giải dựng lại các hành động, phần tử hoặc đường đi tạo ra con số đó.

**Câu 2.** Nếu có \(S\) trạng thái và mỗi trạng thái lưu một lựa chọn kích thước hằng số, bảng quyết định cần bao nhiêu bộ nhớ?

**Đáp án:** \(O(S)\), vì mỗi trạng thái lưu một lượng thông tin hằng số.

**Câu 3.** Nếu lời giải có \(L\) bước và mỗi bước truy vết mất \(O(1)\), thời gian khôi phục là bao nhiêu?

**Đáp án:** \(O(L)\), chưa kể chi phí đầu ra nếu đầu ra có cấu trúc khác cần chuyển đổi.

**Câu 4.** Trong ba lô 0/1, tại sao khi truy vết phải giảm chỉ số món \(i\) sau mỗi bước?

**Đáp án:** Vì trạng thái \(dp[i][c]\) chỉ xét các món từ 1 đến \(i\). Giảm \(i\) bảo đảm không xét lại món đã quyết định và cuối cùng đến hàng cơ sở.

**Câu 5.** Vì sao hai hàng DP đủ tính độ dài LCS nhưng không đủ để truy vết trực tiếp một LCS?

**Đáp án:** Hai hàng chỉ giữ giá trị cần cho lần tính kế tiếp; các ô ở những hàng cũ đã bị ghi đè, trong khi truy vết cần biết hướng đi qua bảng trước đó.

**Câu 6.** Nếu nhiều chuyển tiếp cùng đạt giá trị tối ưu và chỉ cần một lời giải tối ưu, phải làm gì?

**Đáp án:** Có thể lưu một chuyển tiếp đạt tối ưu theo quy tắc phá hòa cố định. Nếu cần tất cả lời giải, phải giữ hoặc tái tạo tất cả chuyển tiếp tối ưu.

**Câu 7.** Khi nào lưu quyết định riêng có lợi hơn suy ra quyết định từ bảng DP?

**Đáp án:** Khi việc quét lại nhiều lựa chọn tốn kém hoặc bảng giá trị sẽ bị giải phóng; lưu quyết định giúp truy vết nhanh và trực tiếp, đổi lại cần bộ nhớ bổ sung.

**Câu 8.** Tại sao thủ tục truy vết phải bảo đảm mỗi bước tiến về trạng thái cơ sở?

**Đáp án:** Để tránh lặp vô hạn hoặc chu trình trong bảng tiền nhiệm, đồng thời chứng minh lời giải được dựng hoàn tất.

## Kết luận

Quy hoạch động có thể tính được giá trị tối ưu mà chưa tạo ra phương án cụ thể. Muốn khôi phục lời giải, ta cần lưu quyết định, tiền nhiệm hoặc giữ đủ bảng giá trị để suy ra chuyển tiếp tối ưu khi truy vết. Nếu có \(S\) trạng thái và mỗi trạng thái lưu một quyết định hằng số, bộ nhớ quyết định là \(O(S)\); nếu lời giải có \(L\) bước, truy vết thường tốn \(O(L)\) thời gian khi mỗi bước được xác định trong \(O(1)\). Bài toán ba lô, LCS, nhân chuỗi ma trận và đường đi ngắn nhất cho thấy cách lưu thông tin khác nhau tùy cấu trúc trạng thái. Khi cần giảm bộ nhớ, có thể dùng tính lại, checkpoint hoặc chia để trị, nhưng phải tính phần thời gian bổ sung. Luôn phân biệt thời gian tính giá trị, thời gian khôi phục, bộ nhớ bảng và chi phí tạo đầu ra để đánh giá đầy đủ thuật toán.
