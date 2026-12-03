# Số trạng thái có thể có khác với số trạng thái thực sự đạt tới

Khi thiết kế quy hoạch động, ta thường mô tả trạng thái bằng một bộ tham số rồi lập bảng cho mọi giá trị tham số trong một miền. Nhưng miền chỉ số của bảng không đồng nghĩa với số trạng thái có thể xuất hiện trong một lời giải hợp lệ. Một số tổ hợp tham số có thể không bao giờ đạt tới do ràng buộc của bài toán; một số trạng thái hợp lệ lại không cần được tính để trả lời truy vấn hiện tại.

Sự khác biệt này ảnh hưởng trực tiếp đến thời gian và bộ nhớ. Một cách cài đặt dùng bảng đặc có thể duyệt mọi ô trong miền trạng thái, kể cả ô không thể đạt tới. Một cách cài đặt thưa hoặc memoization có thể chỉ lưu các trạng thái thực sự cần thiết. Muốn dự đoán chi phí đúng, cần phân biệt miền trạng thái tiềm năng, trạng thái khả thi, trạng thái đạt tới và trạng thái thực sự được thuật toán tính.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Bài học này kết nối cách định nghĩa trạng thái trong quy hoạch động với đồ thị chuyển trạng thái, memoization và cách chọn biểu diễn đặc hoặc thưa để tránh tính những trạng thái không cần thiết.

## 1. Bốn khái niệm cần phân biệt

Giả sử một bài toán quy hoạch động mô tả trạng thái bằng bộ tham số `s`. Ta có thể phân biệt bốn tập:

1. **Miền trạng thái tiềm năng:** mọi bộ tham số nằm trong miền chỉ số mà ta có thể viết ra, chẳng hạn `0 ≤ i ≤ n` và `0 ≤ w ≤ W`.
2. **Trạng thái khả thi:** những bộ tham số tương ứng với một tình huống hợp lệ của bài toán, thỏa các ràng buộc logic hoặc vật lý.
3. **Trạng thái đạt tới:** những trạng thái có thể xuất hiện từ trạng thái khởi đầu thông qua một chuỗi chuyển tiếp hợp lệ.
4. **Trạng thái được tính hoặc được thăm:** những trạng thái mà cách cài đặt thực sự xử lý trong lần chạy để tạo ra kết quả.

Các tập này không nhất thiết trùng nhau. Trạng thái đạt tới luôn phải thuộc miền trạng thái được mô hình hóa và thỏa điều kiện hợp lệ, nhưng thuật toán có thể tính thêm một số trạng thái không thể đạt tới nếu nó duyệt toàn bộ bảng. Ngược lại, thuật toán top-down có thể chỉ tính những trạng thái cần cho kết quả yêu cầu, bỏ qua các trạng thái đạt tới khác.

Vì thuật ngữ “đạt tới” đôi khi được dùng theo hai chiều khác nhau, cần nêu rõ điểm bắt đầu và hướng chuyển tiếp. Trong bài này, **đạt tới theo bài toán** nghĩa là có thể xuất hiện từ trạng thái khởi đầu bằng các quyết định hợp lệ. **Được thăm khi tính DP top-down** nghĩa là trạng thái được gọi trong quá trình lần ngược các phụ thuộc từ trạng thái đích cần tính. Hai tập này liên quan nhưng không phải lúc nào cũng giống nhau.

## 2. Mô hình bằng đồ thị trạng thái

Có thể xem các trạng thái của một bài toán như các đỉnh trong một đồ thị có hướng:

- Mỗi đỉnh biểu diễn một trạng thái.
- Một cạnh `s → t` biểu diễn việc có thể chuyển từ trạng thái `s` sang trạng thái `t` bằng một quyết định hợp lệ.
- Các đỉnh khởi đầu biểu diễn trạng thái ban đầu của bài toán.
- Những đỉnh có thể đi đến từ trạng thái khởi đầu là các trạng thái đạt tới.

Nếu bài toán có một trạng thái đích, ta cũng có thể xây dựng đồ thị phụ thuộc theo chiều ngược: cạnh `s → t` biểu diễn việc tính `s` cần kết quả của `t`. Memoization top-down bắt đầu từ trạng thái đích và đi theo các cạnh phụ thuộc này.

Ví dụ, với bài toán đường đi trên lưới, trạng thái là vị trí `(i,j)`. Nếu chỉ được đi sang phải hoặc đi xuống, các chuyển tiếp là:

\[
(i,j)\rightarrow(i+1,j),\qquad (i,j)\rightarrow(i,j+1)
\]

Từ ô xuất phát `(0,0)`, không phải mọi ô trong ma trận đều đạt tới: ô có thể bị chặn bởi vật cản hoặc nằm ngoài các hướng di chuyển hợp lệ. Mặc dù bảng có thể có `r × c` ô, số trạng thái có thể xử lý theo đường đi hợp lệ chỉ bằng số ô thực sự đạt tới.

## 3. Ví dụ đồ thị: số đỉnh của đồ thị khác số đỉnh đi tới được

Xét đồ thị có tám đỉnh `A, B, C, D, E, F, G, H` và các cạnh có hướng:

```text
A -> B -> D -> E
A -> C -> D

F → G → H
```

Giả sử thuật toán bắt đầu từ `A`. Đồ thị có tám đỉnh, nhưng chỉ năm đỉnh `A, B, C, D, E` có thể đạt tới từ `A`. Ba đỉnh `F, G, H` thuộc một thành phần tách rời và không được duyệt khi chỉ tìm các đỉnh đi tới được từ `A`.

Nếu mục tiêu là duyệt vùng đi tới được, một thuật toán DFS hoặc BFS dùng tập `visited` có thể xử lý `V_r = 5` đỉnh và `E_r = 5` cạnh trong vùng đó. Chi phí duyệt phần đạt tới là `O(V_r + E_r)` khi chỉ khởi tạo và duyệt cấu trúc cần thiết. Nếu cài đặt khởi tạo một mảng đánh dấu có `V` phần tử trước khi bắt đầu, chi phí khởi tạo vẫn là `O(V)` dù chỉ có `V_r` đỉnh được thăm.

Ví dụ này nhắc ta phân biệt số đỉnh toàn đồ thị, số đỉnh đạt tới từ nguồn và số đỉnh mà cách cài đặt thực sự duyệt. Cùng một thuật toán có thể có chi phí khác nhau tùy cách biểu diễn và khởi tạo cấu trúc phụ.

## 4. Ví dụ quy hoạch động: bài toán ba lô theo tổng trọng lượng

Có `n` món đồ, món thứ `i` có trọng lượng `w_i` và giá trị `v_i`. Ta muốn chọn một tập món đồ có tổng trọng lượng không vượt quá sức chứa `W` và tối đa hóa tổng giá trị.

Một cách định nghĩa trạng thái là:

\[
dp[i][s] = \text{giá trị lớn nhất khi chọn trong } i
\text{ món đầu, có tổng trọng lượng đúng bằng } s
\]

Trạng thái có miền chỉ số:

\[
0\leq i\leq n,\qquad 0\leq s\leq W
\]

Do đó, bảng đặc có `(n+1)(W+1)` ô. Tuy nhiên, không phải mọi tổng trọng lượng `s` đều tạo được từ các món đã xét. Một trạng thái `(i,s)` chỉ khả thi nếu tồn tại một tập con của `i` món đầu có tổng trọng lượng đúng bằng `s`.

Khởi tạo:

\[
dp[0][0]=0
\]

Các trạng thái `dp[0][s]` với `s>0` là không thể đạt tới và được gán `-∞` hoặc một dấu hiệu riêng. Khi xét món có trọng lượng `w_i`, ta có hai lựa chọn: bỏ món hoặc lấy món nếu tổng trọng lượng mới không vượt `W`.

\[
dp[i][s]=\max\left(dp[i-1][s],\ dp[i-1][s-w_i]+v_i\right)
\]

Trong công thức, nhánh lấy món chỉ hợp lệ khi `s ≥ w_i` và trạng thái trước đó có thể đạt tới. Nếu một trạng thái trước đó là `-∞`, không được cộng giá trị món vào để biến một trạng thái không khả thi thành khả thi.

### Đếm trạng thái bằng một ví dụ nhỏ

Giả sử có bốn món với trọng lượng `[2, 3, 5, 7]` và sức chứa `W=10`. Bảng có:

\[
(4+1)(10+1)=55
\]

ô trạng thái tiềm năng. Nhưng các tổng trọng lượng đạt tới ở từng lớp `i` là:

| Số món đã xét `i` | Các tổng trọng lượng đạt tới `s` | Số trạng thái |
|---:|---|---:|
| 0 | `{0}` | 1 |
| 1 | `{0, 2}` | 2 |
| 2 | `{0, 2, 3, 5}` | 4 |
| 3 | `{0, 2, 3, 5, 7, 8, 10}` | 7 |
| 4 | `{0, 2, 3, 5, 7, 8, 9, 10}` | 8 |
| **Tổng** | | **22** |

Trong ví dụ này có 55 ô tiềm năng nhưng chỉ 22 trạng thái `(i,s)` khả thi và đạt tới. Nếu thuật toán duyệt toàn bộ bảng, nó vẫn kiểm tra 55 ô. Nếu dùng biểu diễn thưa, nó có thể chỉ giữ các tổng trọng lượng đạt tới ở mỗi lớp.

## 5. Cài đặt bảng đặc và biểu diễn thưa

### Bảng đặc

Bảng hai chiều thường được cấp phát đầy đủ theo miền chỉ số:

```python
dp = [[float("-inf")] * (W + 1) for _ in range(n + 1)]
dp[0][0] = 0

for i in range(1, n + 1):
    w = weights[i - 1]
    v = values[i - 1]
    for s in range(W + 1):
        dp[i][s] = dp[i - 1][s]
        if s >= w and dp[i - 1][s - w] != float("-inf"):
            dp[i][s] = max(dp[i][s], dp[i - 1][s - w] + v)
```

Cách này đơn giản và có thời gian `O(nW)`, bộ nhớ `O(nW)`. Nó xử lý mọi ô trong miền chỉ số, kể cả các tổng trọng lượng không thể tạo ra. Nếu chỉ cần giá trị tối ưu và không cần truy vết toàn bộ quyết định, có thể dùng hai hàng để giảm bộ nhớ xuống `O(W)`.

### Biểu diễn thưa

Có thể lưu riêng những tổng trọng lượng đạt tới bằng một từ điển ánh xạ tổng sang giá trị tốt nhất:

```python
states = {0: 0}

for w, v in zip(weights, values):
    next_states = dict(states)  # bỏ món hiện tại
    for total, best_value in states.items():
        new_total = total + w
        if new_total <= W:
            candidate = best_value + v
            old = next_states.get(new_total, float("-inf"))
            next_states[new_total] = max(old, candidate)
    states = next_states

answer = max(states.values())
```

Ở đây mỗi khóa là một tổng trọng lượng đạt tới sau khi xét một số món. Nếu có nhiều tập con tạo cùng tổng, chỉ cần giữ giá trị tốt nhất vì các tập đó tương đương đối với những bước tiếp theo của trạng thái đã định nghĩa.

Gọi `R_i` là tập tổng trọng lượng đạt tới sau khi xét `i` món. Mỗi trạng thái tạo tối đa hai trạng thái kế tiếp (bỏ hoặc lấy món), nên thời gian kỳ vọng của cách dùng từ điển có dạng:

\[
O\left(\sum_{i=0}^{n-1}|R_i|\right)
\]

với giả định thao tác từ điển có chi phí kỳ vọng `O(1)`. Bộ nhớ của phiên bản chỉ giữ lớp hiện tại và lớp kế tiếp là `O(max_i |R_i|)`. Nếu cần truy vết hoặc giữ mọi lớp để phục hồi lời giải, bộ nhớ có thể tăng lên `O(\sum_i |R_i|)`.

Biểu diễn thưa có lợi khi số tổng đạt tới nhỏ hơn nhiều so với `W+1`. Trong trường hợp mọi tổng từ `0` đến `W` đều đạt tới, số trạng thái thưa cũng gần bằng bảng đặc, và chi phí quản lý hash map có thể làm nó chậm hơn.

## 6. Miền trạng thái lớn không đồng nghĩa mọi trạng thái đều hợp lệ

Khi xác định miền trạng thái, thường ta dùng tích Descartes của các miền tham số. Nếu trạng thái là `(i,j,k)` với:

\[
0\leq i\leq n,\quad 0\leq j\leq m,\quad 0\leq k\leq K
\]

thì có `(n+1)(m+1)(K+1)` bộ chỉ số tiềm năng. Nhưng các ràng buộc có thể loại bỏ phần lớn tổ hợp. Ví dụ, nếu `k` là tổng tài nguyên đã dùng sau `i` bước và mỗi bước tiêu thụ ít nhất một đơn vị, trạng thái có `k>i·c_max` có thể không đạt tới. Nếu `k` là số lần chọn trong `i` phần tử, điều kiện `k≤i` loại bỏ các ô ở phía trên đường chéo của bảng.

Những ràng buộc này có thể giúp giảm miền cần duyệt. Thay vì chạy ba vòng lặp trên toàn bộ tích tham số, ta có thể giới hạn vòng lặp theo điều kiện khả thi hoặc sinh trạng thái từ các trạng thái trước đó.

Ví dụ, với trạng thái `(i,k)` biểu diễn chọn `k` phần tử trong `i` phần tử đầu, miền chỉ số hình chữ nhật có `(n+1)^2` ô nếu cả hai tham số chạy từ `0` đến `n`. Nhưng chỉ những cặp `0≤k≤i≤n` mới có ý nghĩa, với tổng số trạng thái:

\[
\sum_{i=0}^{n}(i+1)=\frac{(n+1)(n+2)}{2}=\Theta(n^2)
\]

Trong ví dụ này, số trạng thái khả thi vẫn là bậc hai nhưng gần bằng một nửa miền hình chữ nhật. Với nhiều tham số hoặc ràng buộc mạnh hơn, tỷ lệ trạng thái hợp lệ có thể nhỏ hơn nhiều.

## 7. Top-down và bottom-up có thể thăm các tập trạng thái khác nhau

**Top-down với memoization** bắt đầu từ trạng thái đích cần tính, rồi gọi đệ quy đến các trạng thái phụ thuộc. Nó chỉ tính những trạng thái cần thiết để giải trạng thái đích, trừ khi cách định nghĩa truy hồi dẫn đến những nhánh không cần thiết hoặc không loại được trạng thái bất khả thi.

**Bottom-up** thường duyệt bảng theo thứ tự đã chọn. Nếu dùng vòng lặp qua toàn bộ miền chỉ số, nó sẽ thăm mọi ô trong miền, kể cả những ô không thể đạt tới. Nhưng bottom-up cũng có thể được viết theo dạng thưa, chỉ sinh trạng thái mới từ các trạng thái hiện có.

Vì vậy, không nên kết luận rằng top-down luôn chỉ thăm trạng thái đạt tới hoặc bottom-up luôn thăm toàn bộ trạng thái. Đó là hệ quả của cách cài đặt cụ thể:

| Cách cài đặt | Tập trạng thái thường được xử lý | Điểm cần chú ý |
|---|---|---|
| Top-down, cache đầy đủ | Các trạng thái được gọi từ trạng thái đích và chưa có cache | Có thể gọi cả trạng thái không khả thi nếu thiếu kiểm tra |
| Bottom-up, bảng đặc | Mọi ô trong miền vòng lặp | Đơn giản, chi phí thường theo kích thước bảng |
| Bottom-up, sinh trạng thái thưa | Các trạng thái tạo được từ lớp trước | Có thể tiết kiệm khi miền đạt tới thưa |

Khi phân tích top-down, số trạng thái được tính thường là số trạng thái trong đồ thị phụ thuộc có thể đi đến từ truy vấn đích theo hướng phụ thuộc. Đây là khái niệm “cần để tính kết quả”, khác với “đạt tới từ trạng thái ban đầu” trong tiến trình của bài toán. Cần ghi rõ hướng đang xét để tránh đếm nhầm.

## 8. Đếm thời gian theo số trạng thái thực sự xử lý

Giả sử `S` là số trạng thái thực sự được tính mới và mỗi trạng thái có tối đa `d` chuyển tiếp. Nếu xử lý mỗi trạng thái và mỗi chuyển tiếp với chi phí hằng số, thời gian có dạng:

\[
T=O(Sd)
\]

Nếu số chuyển tiếp khác nhau giữa các trạng thái, đặt `E_S` là tổng số cạnh chuyển tiếp được xét. Khi đó:

\[
T=O(S+E_S)
\]

Đây là cách đếm tự nhiên cho một thuật toán duyệt đồ thị trạng thái hoặc memoization. Với bảng đặc có `N` ô và vòng lặp xét tất cả các ô, thời gian thường là `O(N+E_N)`, trong đó `E_N` là số chuyển tiếp được kiểm tra. Nếu mỗi ô kiểm tra một số hằng số chuyển tiếp, thời gian là `O(N)`.

Với bài toán ba lô, `N=(n+1)(W+1)` và mỗi trạng thái có tối đa hai chuyển tiếp. Bảng đặc có thời gian `O(nW)`. Cách thưa có thời gian kỳ vọng `O(Σ_i |R_i|)` khi tra cứu từ điển kỳ vọng hằng số. Trường hợp xấu, mỗi lớp có thể có tới `W+1` tổng khác nhau, nên thời gian vẫn có thể là `O(nW)`.

## 9. Đếm bộ nhớ: số trạng thái được lưu và kích thước mỗi trạng thái

Không gian nhớ không chỉ phụ thuộc số trạng thái mà còn phụ thuộc dữ liệu lưu trong mỗi trạng thái. Nếu có `S` trạng thái, mỗi trạng thái lưu một số nguyên có kích thước cố định và một số thông tin hằng số, bộ nhớ là `O(S)` từ máy. Nếu giá trị là số nguyên lớn, cần tính thêm số bit của giá trị.

Một số điểm cần phân biệt:

- **Bảng đặc:** thường cấp phát `Θ(N)` ô cho toàn miền, dù nhiều ô không bao giờ được dùng.
- **Memoization:** chỉ lưu các trạng thái được tính và cache chưa bị loại bỏ; bộ nhớ thường tỷ lệ với số trạng thái cache.
- **Hai lớp DP:** nếu trạng thái lớp hiện tại chỉ phụ thuộc lớp trước, có thể giải phóng các lớp cũ và giữ `O(max_i |R_i|)` trạng thái.
- **Truy vết lời giải:** nếu cần khôi phục các quyết định, có thể phải giữ thêm bảng cha hoặc quyết định, làm tăng bộ nhớ.
- **Cấu trúc chuyển tiếp:** danh sách phụ thuộc hoặc hàng đợi cũng chiếm bộ nhớ và cần được tính nếu chúng tồn tại đồng thời.

Một thuật toán có thể giảm số trạng thái được lưu nhưng tăng chi phí tra cứu hoặc tạo trạng thái. Cần so sánh tổng thời gian và bộ nhớ trong môi trường sử dụng, không chỉ số ô của bảng.

## 10. Cách giảm miền trạng thái một cách an toàn

Có một số kỹ thuật thường dùng để tránh xử lý những trạng thái không cần thiết:

1. **Suy ra ràng buộc khả thi.** Từ ý nghĩa tham số, tìm miền giá trị nhỏ nhất vẫn chứa mọi trạng thái hợp lệ.
2. **Khởi tạo trạng thái gốc chính xác.** Những trạng thái không thể đạt tới cần mang giá trị đánh dấu như `∞`, `-∞` hoặc `false`, tùy bài toán.
3. **Chỉ sinh chuyển tiếp hợp lệ.** Kiểm tra điều kiện trước khi thêm trạng thái kế tiếp.
4. **Dùng memoization khi chỉ cần một phần miền.** Bắt đầu từ trạng thái đích và chỉ tính các phụ thuộc cần thiết.
5. **Dùng cấu trúc thưa khi trạng thái đạt tới ít.** Hash map, set hoặc danh sách trạng thái có thể tránh cấp phát các ô không dùng.
6. **Nén chiều bảng khi có thể.** Nếu chỉ cần lớp trước, giữ hai lớp hoặc một mảng một chiều.

Mọi phép thu hẹp miền phải bảo toàn đáp án. Không được bỏ một trạng thái chỉ vì nó hiếm xuất hiện trong vài ví dụ. Cần chứng minh rằng trạng thái bị loại không thể được tạo bởi bất kỳ chuỗi quyết định hợp lệ nào, hoặc không thể ảnh hưởng đến trạng thái đích.

## 11. Những lỗi thường gặp

- **Đồng nhất miền chỉ số với trạng thái khả thi:** tích các miền tham số có thể chứa nhiều tổ hợp không hợp lệ.
- **Đồng nhất trạng thái khả thi với trạng thái đạt tới:** một trạng thái có ý nghĩa vẫn có thể không xuất hiện từ trạng thái khởi đầu cụ thể.
- **Đồng nhất trạng thái đạt tới với trạng thái được tính:** cách cài đặt có thể duyệt thêm ô không thể đạt tới hoặc chỉ tính phần cần cho truy vấn.
- **Nhầm chiều đạt tới và chiều phụ thuộc:** top-down lần ngược từ trạng thái đích, còn tiến trình bài toán đi xuôi từ trạng thái ban đầu.
- **Bỏ qua trạng thái không thể đạt tới trong bảng đặc:** vẫn phải tính chi phí vòng lặp nếu mã quét tất cả ô.
- **Dùng cache với khóa thiếu tham số:** hai tình huống khác nhau có thể bị gộp thành một trạng thái và tạo kết quả sai.
- **Cho rằng biểu diễn thưa luôn nhanh hơn:** hash map có overhead; khi gần như mọi trạng thái đều đạt tới, bảng đặc có thể hiệu quả hơn.
- **Chỉ đếm số trạng thái mà quên chuyển tiếp:** mỗi trạng thái có thể xét nhiều lựa chọn hoặc cạnh, làm tăng thời gian xử lý.

Khi phân tích một bài toán quy hoạch động, hãy bắt đầu bằng cách xác định miền trạng thái tiềm năng, sau đó áp dụng ràng buộc để tìm các trạng thái khả thi và xác định trạng thái nào thực sự đạt tới. Cuối cùng, xem cách cài đặt thăm và lưu những trạng thái nào. Số trạng thái được xử lý cùng số chuyển tiếp của chúng mới là cơ sở phù hợp để ước lượng thời gian; số trạng thái được lưu và kích thước dữ liệu mỗi trạng thái quyết định bộ nhớ.
