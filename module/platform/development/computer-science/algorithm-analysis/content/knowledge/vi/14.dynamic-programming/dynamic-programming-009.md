# Nén chiều, mảng cuộn và điều kiện không mất dữ liệu cần dùng

Quy hoạch động thường được trình bày bằng một bảng nhiều chiều, trong đó mỗi ô lưu kết quả của một trạng thái con. Bảng đầy đủ giúp nhìn rõ quan hệ phụ thuộc và thuận tiện truy vết, nhưng thuật toán có thể chỉ cần một phần nhỏ các ô đã tính tại cùng một thời điểm. Nếu một giá trị sẽ không được dùng lại sau khi chuyển sang lớp trạng thái tiếp theo, ta có thể giải phóng hoặc ghi đè nó. Kỹ thuật này được gọi là **nén chiều**; cách triển khai phổ biến là dùng hai hàng luân phiên hoặc cập nhật trực tiếp trên một mảng.

Điều kiện quan trọng nhất là giữ lại mọi giá trị còn có thể được dùng trong tương lai. Thứ tự duyệt và thứ tự cập nhật quyết định điều kiện đó có được thỏa mãn hay không. Một vòng lặp sai chiều có thể vô tình đọc giá trị vừa cập nhật, làm thay đổi bài toán từ chọn mỗi phần tử một lần thành được chọn lặp lại nhiều lần.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích bộ nhớ bổ sung cho phân tích thời gian để đánh giá khả năng mở rộng của thuật toán. Bài này dùng đồ thị phụ thuộc và vòng đời giá trị để giải thích khi nào có thể nén bảng DP, cách chọn số hàng cần giữ, và cách bảo toàn dữ liệu cũ khi cập nhật tại chỗ. Các ví dụ gồm ba lô 0/1, dãy con chung dài nhất và đếm đường đi trên lưới.

## 1. Bảng DP đầy đủ và các giá trị còn cần dùng

Giả sử trạng thái có hai chỉ số `dp[i][j]`. Chỉ số `i` biểu diễn lớp xử lý, chẳng hạn số phần tử đã xét; `j` biểu diễn tài nguyên hoặc trạng thái phụ, chẳng hạn sức chứa ba lô. Một truy hồi thường có dạng:

\[
dp[i][j] = F(dp[i-1][j], dp[i-1][j-1], \ldots).
\]

Nếu mọi trạng thái ở lớp `i` chỉ phụ thuộc vào lớp `i-1`, sau khi tính xong toàn bộ lớp `i`, lớp `i-1` có thể không còn cần thiết. Thay vì lưu cả bảng có `n+1` hàng và `W+1` cột, ta chỉ cần hai hàng:

\[
\text{previous}[0..W],\qquad
\text{current}[0..W].
\]

Sau mỗi lớp, đổi vai trò hai hàng. Bộ nhớ giảm từ `O(nW)` xuống `O(W)`, trong khi số phép tính thường vẫn là `O(nW)`.

Muốn nén sâu hơn xuống một hàng, ta phải xác định cách cập nhật từng ô sao cho những giá trị của lớp cũ chưa được đọc vẫn còn nguyên. Khi đó, cùng một mảng chứa đồng thời một phần dữ liệu cũ và một phần dữ liệu mới. Điều này chỉ an toàn nếu thứ tự duyệt bảo toàn các phụ thuộc.

## 2. Vòng đời giá trị và biên dữ liệu đang sống

Có thể xem mỗi ô DP như một giá trị được tạo ra tại một thời điểm, được dùng bởi một số trạng thái sau đó, rồi hết cần thiết. Khoảng thời gian từ lúc tạo đến lần sử dụng cuối cùng là **vòng đời** của giá trị.

- Một giá trị còn cần cho ít nhất một phép chuyển trạng thái chưa thực hiện phải được giữ lại.
- Khi mọi trạng thái phụ thuộc vào nó đã được tính, giá trị có thể được ghi đè hoặc giải phóng.
- Tập các giá trị còn sống tại một thời điểm tạo thành biên dữ liệu (frontier) của quá trình tính toán.

Đỉnh bộ nhớ phụ trợ phụ thuộc vào số giá trị cùng còn sống, không nhất thiết phụ thuộc tổng số ô của bảng. Nén chiều là việc chọn lịch tính toán sao cho biên dữ liệu nhỏ, đồng thời không xóa một giá trị trước lần dùng cuối.

Một cách kiểm tra thực tế là lập danh sách cho mỗi phép chuyển trạng thái: nó đọc những ô nào, ghi ô nào, và mỗi ô cũ được đọc lần cuối ở bước nào. Chỉ sau khi xác định được các lần dùng cuối mới quyết định có thể ghi đè tại chỗ hay cần giữ thêm một hàng hoặc một biến tạm.

## 3. Hai hàng cuộn: lựa chọn dễ kiểm tra

Nếu lớp mới chỉ phụ thuộc lớp trước, hai hàng cuộn thường là cách triển khai rõ ràng nhất:

```python
previous = [base_value] * (width + 1)
current = [base_value] * (width + 1)

for i in range(1, number_of_layers + 1):
    for j in range(width + 1):
        current[j] = transition(i, j, previous)

    previous, current = current, previous

answer = previous[target]
```

Sau khi tính xong một hàng, phép đổi chỗ làm hàng vừa tính trở thành `previous`. Hàng cũ được tái sử dụng ở vòng tiếp theo. Nếu mỗi ô có kích thước hằng số, bộ nhớ phụ trợ là `O(width)`.

Trước khi dùng mẫu này, cần chắc rằng mỗi ô của hàng mới không phụ thuộc vào một ô khác của chính hàng mới. Nếu có phụ thuộc cùng hàng, ví dụ `dp[i][j]` dùng `dp[i][j-1]`, ta phải tính các ô theo thứ tự phù hợp hoặc dùng một mảng cập nhật tại chỗ.

Nếu truy hồi phụ thuộc hai lớp trước, chẳng hạn `dp[i]` cần cả `dp[i-1]` và `dp[i-2]`, phải giữ ba hàng hoặc hai hàng cũ cùng một hàng mới. Số hàng cần giữ được quyết định bởi khoảng cách phụ thuộc theo chiều `i`, không phải luôn luôn là hai.

## 4. Một hàng tại chỗ: thứ tự cập nhật là một phần của thuật toán

Khi mỗi ô mới phụ thuộc vào một số ô cũ và có thể sắp xếp thứ tự duyệt để đọc chúng trước khi ghi đè, ta có thể dùng một mảng duy nhất. Trong mảng này:

- Một số vị trí chưa cập nhật vẫn đại diện cho lớp cũ.
- Các vị trí đã cập nhật đại diện cho lớp mới.
- Vòng lặp phải duy trì ranh giới giữa hai vùng đó.

Ví dụ, nếu `new[j]` cần giá trị cũ ở `old[j]` và giá trị mới vừa tính ở `new[j-1]`, ta duyệt `j` tăng dần. Trước khi ghi `dp[j]`, ô `dp[j]` vẫn là giá trị cũ; còn `dp[j-1]` đã là giá trị mới. Nếu truy hồi cần giá trị cũ ở `old[j-1]`, ta phải lưu nó vào biến tạm trước khi ghi đè.

Ngược lại, nếu `new[j]` cần giá trị cũ ở `old[j-1]`, ta có thể phải duyệt giảm dần để `dp[j-1]` chưa bị ghi đè. Không có quy tắc “luôn duyệt tăng” hay “luôn duyệt giảm” cho mọi DP; chiều duyệt được suy ra từ quan hệ phụ thuộc.

## 5. Ví dụ: ba lô 0/1 cần duyệt sức chứa giảm dần

Cho `n` món đồ, món thứ `i` có trọng lượng `w[i]` và giá trị `v[i]`. Mỗi món chỉ được chọn tối đa một lần. Đặt `dp[i][c]` là giá trị lớn nhất có thể đạt với `i` món đầu và sức chứa không vượt quá `c`.

Truy hồi:

\[
dp[i][c]=\max\left(dp[i-1][c],\;
dp[i-1][c-w_i]+v_i\right)
\]

khi `c ≥ wᵢ`; nếu `c < wᵢ` thì chỉ có phương án không chọn món `i`:

\[
dp[i][c]=dp[i-1][c].
\]

Mỗi hàng mới chỉ cần hàng trước, nên có thể nén xuống một mảng `dp[c]`. Nhưng khi cập nhật tại chỗ, phải duyệt sức chứa từ lớn xuống nhỏ:

```python
def knapsack_01(weights, values, capacity):
    dp = [0] * (capacity + 1)

    for weight, value in zip(weights, values):
        for c in range(capacity, weight - 1, -1):
            dp[c] = max(dp[c], dp[c - weight] + value)

    return dp[capacity]
```

Khi đang cập nhật `dp[c]`, chỉ số `c-weight` nhỏ hơn `c`. Vì ta duyệt giảm dần, vị trí `dp[c-weight]` chưa được cập nhật trong lượt xử lý món hiện tại; nó vẫn là kết quả của hàng trước. Nhờ vậy, mỗi món chỉ được dùng một lần.

### Vì sao duyệt tăng dần lại sai?

Giả sử chỉ có một món trọng lượng 2, giá trị 3 và sức chứa 4. Nếu duyệt `c` tăng dần:

1. Tại `c=2`, ta đặt `dp[2]=3`.
2. Tại `c=4`, biểu thức `dp[4-2]+3` đọc `dp[2]=3` vừa được cập nhật.
3. Kết quả `dp[4]=6` tương đương chọn cùng món hai lần.

Đó là truy hồi của bài toán ba lô không giới hạn (unbounded knapsack), không phải ba lô 0/1. Vì vậy, thứ tự vòng lặp không chỉ ảnh hưởng hiệu năng mà còn quyết định ý nghĩa của phép chuyển trạng thái.

Với `n` món và sức chứa `W`, thời gian vẫn là `O(nW)`, bộ nhớ phụ trợ giảm từ `O(nW)` xuống `O(W)`. Đây là độ phức tạp giả đa thức theo `W`; nếu `W` được mã hóa bằng số bit, `W` có thể lớn theo cấp số mũ của độ dài biểu diễn.

## 6. Ví dụ: LCS dùng một hàng và một biến đường chéo

Cho hai chuỗi `A` và `B`, độ dài lần lượt `m` và `n`. `dp[i][j]` là độ dài dãy con chung dài nhất của `A[0..i-1]` và `B[0..j-1]`.

Truy hồi:

\[
dp[i][j]=
\begin{cases}
dp[i-1][j-1]+1, & A[i-1]=B[j-1],\\
\max(dp[i-1][j],dp[i][j-1]), & A[i-1]\ne B[j-1].
\end{cases}
\]

Một cách an toàn là dùng hai hàng, vì hàng mới chỉ phụ thuộc hàng trước và ô bên trái của chính hàng mới. Có thể nén tiếp xuống một hàng bằng biến `diagonal` để giữ giá trị cũ ở cột trước:

```python
def lcs_length(a, b):
    # Mảng có độ dài theo chuỗi b.
    if len(b) > len(a):
        a, b = b, a

    dp = [0] * (len(b) + 1)

    for x in a:
        diagonal = 0  # giá trị cũ dp[j-1]
        for j, y in enumerate(b, start=1):
            above = dp[j]  # giá trị cũ dp[i-1][j]

            if x == y:
                dp[j] = diagonal + 1
            else:
                dp[j] = max(dp[j], dp[j - 1])

            diagonal = above

    return dp[len(b)]
```

Trước khi cập nhật `dp[j]`:

- `dp[j]` vẫn là giá trị từ hàng trước (phía trên).
- `dp[j-1]` đã là giá trị của hàng hiện tại (bên trái).
- `diagonal` giữ giá trị cũ của ô chéo trên trái.

Sau khi cập nhật, `above` được đưa vào `diagonal` để dùng ở cột tiếp theo. Nhờ vậy, ba phụ thuộc cần thiết đều có mặt đúng thời điểm. Thời gian là `O(mn)`; bộ nhớ phụ trợ là `O(min(m,n))` do đặt chuỗi ngắn hơn làm chiều mảng.

Nếu cần khôi phục chính dãy con LCS chứ không chỉ độ dài, một hàng cuối cùng không chứa đủ thông tin để truy vết trực tiếp. Có thể lưu bảng quyết định, dùng thuật toán chia để trị như Hirschberg để khôi phục với bộ nhớ tuyến tính, hoặc chấp nhận tính toán lại một phần. Nén bộ nhớ cho giá trị tối ưu không tự động bảo toàn đường đi tạo ra giá trị đó.

## 7. Ví dụ: đếm đường đi trên lưới bằng một hàng

Trên lưới `m × n`, giả sử chỉ được đi sang phải hoặc đi xuống. Đặt `dp[i][j]` là số đường đi từ ô đầu đến ô `(i,j)`, nếu ô không bị chặn. Truy hồi ở ô thông thường:

\[
dp[i][j]=dp[i-1][j]+dp[i][j-1].
\]

Khi duyệt từng hàng từ trên xuống và từng cột từ trái sang phải, ta có thể dùng một mảng:

```python
def count_paths(blocked):
    rows = len(blocked)
    cols = len(blocked[0]) if rows else 0
    if rows == 0 or cols == 0:
        return 0

    dp = [0] * cols
    dp[0] = 0 if blocked[0][0] else 1

    for i in range(rows):
        for j in range(cols):
            if blocked[i][j]:
                dp[j] = 0
            elif j > 0:
                dp[j] += dp[j - 1]

    return dp[-1]
```

Khi xử lý ô `(i,j)`, `dp[j]` trước khi cập nhật là số đường từ ô phía trên (hàng cũ); `dp[j-1]` đã là số đường từ ô bên trái (hàng hiện tại). Vì vậy, phép cộng tại chỗ đúng với truy hồi. Nếu ô bị chặn, đặt `dp[j]=0` để ngăn mọi đường đi qua ô đó.

Thời gian là `O(mn)` và bộ nhớ phụ trợ là `O(n)`. Nếu quan hệ phụ thuộc đối xứng theo hai chiều và có thể truy cập dữ liệu tương ứng, có thể đổi vai trò hàng/cột để mảng dùng chiều nhỏ hơn. Cần kiểm tra đặc tả và cách lưu lưới trước khi hoán đổi.

## 8. Chọn số hàng cần giữ theo độ xa của phụ thuộc

Nén xuống một hàng không phải lúc nào cũng khả thi. Nếu `dp[i][j]` phụ thuộc vào `dp[i-2][j]`, ta phải giữ ít nhất hai lớp cũ khi đang tính lớp mới. Dùng ba hàng cuộn: hai hàng chứa lớp `i-2` và `i-1`, hàng còn lại làm vùng đệm cho lớp `i`.

```python
row_im2, row_im1 = initial_row(), initial_row()
buffer = allocate_row()

for i in range(2, layers):
    for j in range(width):
        buffer[j] = transition(row_im1, row_im2, j)

    row_im2, row_im1, buffer = row_im1, buffer, row_im2
```

Với truy hồi phụ thuộc `d` lớp gần nhất, một bộ đệm vòng gồm `d+1` hàng thường đủ, miễn là phép chuyển trạng thái không cần giá trị cũ đã bị ghi đè trong cùng lớp. Nếu phụ thuộc trải rộng hoặc không đều, phải xác định tập giá trị còn sống thay vì chỉ đếm khoảng cách chỉ số.

## 9. Khi nào nén chiều làm mất khả năng truy vết?

Nhiều bài toán chỉ yêu cầu giá trị tối ưu cuối cùng, ví dụ độ dài LCS hoặc giá trị lớn nhất của ba lô. Khi đó, các trạng thái trung gian có thể bị bỏ sau lần sử dụng cuối. Nhưng nếu cần biết chính xác lựa chọn nào tạo ra đáp án, thông tin quyết định có thể đã bị ghi đè.

Các lựa chọn thiết kế gồm:

- **Giữ bảng đầy đủ:** dễ truy vết và kiểm tra, đổi lại dùng `O(nW)` hoặc `O(mn)` bộ nhớ.
- **Lưu bảng quyết định riêng:** chỉ giữ lựa chọn hoặc hướng đi cần để khôi phục; bộ nhớ vẫn có thể lớn theo số trạng thái.
- **Dùng chia để trị:** tính các biên cần thiết rồi chia bài toán để khôi phục lời giải, như Hirschberg cho LCS.
- **Tính lại khi truy vết:** tiết kiệm bộ nhớ nhưng có thể tăng thời gian đáng kể.
- **Checkpointing:** lưu một số lớp trung gian, sau đó tính lại các đoạn ở giữa để cân bằng thời gian và bộ nhớ.

Vì vậy, trước khi nén bảng, phải xác định đầu ra yêu cầu là giá trị tối ưu, một trạng thái cuối, hay toàn bộ chuỗi quyết định. Một tối ưu bộ nhớ chỉ hợp lệ khi vẫn giữ được mọi thông tin cần cho đầu ra.

## 10. Những lỗi thường gặp

**Nén bảng chỉ vì truy hồi có vẻ dùng ít hàng.** Cần kiểm tra mọi phụ thuộc, kể cả phụ thuộc chéo và phụ thuộc trong cùng hàng.

**Duyệt sai chiều.** Ba lô 0/1 cần duyệt sức chứa giảm dần; duyệt tăng dần vô tình cho phép dùng lại món hiện tại.

**Ghi đè trước lần đọc cuối.** Một ô cũ có thể còn cần cho ô khác ở cùng lớp hoặc lớp sau. Nếu không giữ bản cũ, kết quả sẽ sai.

**Quên khởi tạo vùng đệm.** Hàng cuộn tái sử dụng có thể chứa dữ liệu từ nhiều vòng trước. Mọi ô cần ghi lại phải được gán giá trị mới trước khi được đọc.

**Xoay nhầm vai trò các hàng.** Cần xác định sau mỗi vòng hàng nào là `i-1`, `i-2` và vùng đệm. Đặt tên theo vai trò giúp tránh dùng nhầm lớp.

**Cho rằng nén chiều luôn giảm thời gian.** Nén chiều chủ yếu giảm bộ nhớ; số phép chuyển trạng thái thường không đổi. Một số cách tiết kiệm bộ nhớ bằng tính lại còn làm thời gian tăng.

**Không tính chi phí truy vết.** Mảng một chiều có thể đủ để lấy giá trị tối ưu nhưng không đủ để khôi phục lựa chọn. Đầu ra yêu cầu phải quyết định chiến lược lưu dữ liệu.

**Tối ưu sai chiều.** Có thể chọn chiều nhỏ hơn làm mảng nếu quan hệ truy hồi cho phép, nhưng hoán đổi hai trục mà không kiểm tra ý nghĩa trạng thái có thể thay đổi phụ thuộc.

## 11. Quy trình kiểm tra điều kiện nén chiều

Khi muốn thay bảng DP bằng mảng cuộn hoặc mảng tại chỗ, hãy thực hiện các bước:

1. **Viết truy hồi rõ ràng:** liệt kê chính xác mọi trạng thái mà `dp[i][j]` đọc.
2. **Vẽ phụ thuộc:** phân biệt ô thuộc lớp trước, lớp hiện tại và các lớp xa hơn.
3. **Xác định lần dùng cuối:** với mỗi ô cũ, tìm phép chuyển trạng thái cuối cùng cần nó.
4. **Chọn cấu trúc lưu:** một hàng, hai hàng, `d+1` hàng hoặc một bộ đệm vòng tùy khoảng phụ thuộc.
5. **Chọn thứ tự duyệt:** tăng hoặc giảm sao cho mọi giá trị nguồn vẫn là giá trị đúng tại thời điểm đọc.
6. **Lưu biến tạm nếu cần:** giữ giá trị đường chéo hoặc ô cũ trước khi ghi đè.
7. **Kiểm tra trường hợp biên:** hàng đầu, cột đầu, trạng thái không hợp lệ, dữ liệu rỗng và vùng đệm tái sử dụng.
8. **Xác định yêu cầu truy vết:** nếu cần khôi phục lời giải, thiết kế thêm bảng quyết định, checkpoint hoặc tính lại.
9. **So sánh độ phức tạp:** ghi riêng thời gian, bộ nhớ phụ trợ và bộ nhớ đầu ra.

Nén chiều là kết quả của việc hiểu vòng đời và thứ tự phụ thuộc của các trạng thái. Ta chỉ được bỏ một giá trị sau lần sử dụng cuối cùng; nếu ghi đè sớm hơn, thuật toán có thể giải một truy hồi khác với bài toán ban đầu. Khi phân tích đúng biên dữ liệu còn sống và chọn thứ tự cập nhật phù hợp, có thể giảm đáng kể bộ nhớ mà vẫn giữ nguyên kết quả và thời gian tính toán tiệm cận.
