# Chi phí tra cứu bộ nhớ đệm bằng mảng, bảng băm hoặc cây

Quy hoạch động thường gặp lại cùng một trạng thái con nếu ta không lưu kết quả đã tính. Kỹ thuật ghi nhớ (*memoization*) lưu kết quả của mỗi trạng thái vào một bộ nhớ đệm để những lần gặp lại chỉ cần tra cứu và trả về. Trong bài này, “cache” là bảng lưu kết quả trạng thái của thuật toán; ta phân tích chi phí cấu trúc dữ liệu dùng để quản lý bảng đó. Chi phí tra cứu vì vậy trở thành một phần của độ phức tạp thuật toán. Ta có thể lưu cache bằng mảng, bảng băm hoặc cây tìm kiếm; mỗi cấu trúc có thời gian truy cập, bộ nhớ và điều kiện sử dụng khác nhau.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, việc đánh giá thuật toán cần tính cả số trạng thái, số lần chuyển giữa các trạng thái và chi phí quản lý dữ liệu. Bài học này phân tích cách chọn cấu trúc lưu cache, cách tính chi phí tra cứu và ghi kết quả, cùng tác động của lựa chọn đó đến thời gian và bộ nhớ của chương trình quy hoạch động.

## 1. Cache trong quy hoạch động dùng để làm gì?

Một bài toán quy hoạch động được mô tả bằng các **trạng thái**. Mỗi trạng thái biểu diễn một bài toán con, chẳng hạn:

- `F(i)`: giá trị Fibonacci tại chỉ số `i`.
- `D(i,j)`: chi phí biến đổi hai tiền tố có độ dài `i` và `j`.
- `DP(mask, v)`: chi phí tốt nhất khi đã thăm tập đỉnh `mask` và đang ở đỉnh `v`.
- `best(i, capacity)`: giá trị tối ưu khi xét `i` vật phẩm với sức chứa còn lại `capacity`.

Khi dùng memoization, thuật toán thực hiện các bước:

1. Tạo khóa đại diện cho trạng thái cần giải.
2. Tra cứu khóa trong cache.
3. Nếu đã có kết quả, trả về ngay.
4. Nếu chưa có, tính kết quả từ các trạng thái con.
5. Lưu kết quả vào cache rồi trả về.

Mỗi thao tác tra cứu và ghi có chi phí. Nếu một thuật toán có nhiều trạng thái nhưng mỗi lần truy cập cache lại tốn `O(log K)` thay vì `O(1)`, chi phí quản lý có thể làm tăng bậc thời gian tổng thể. Trong đó `K` là số trạng thái khác nhau được lưu.

## 2. Mô hình chi phí của một lần tra cứu

Với một trạng thái `s`, thao tác cache thường gồm hai trường hợp:

- **Cache hit:** Khóa đã tồn tại; lấy kết quả đã lưu.
- **Cache miss:** Khóa chưa tồn tại; tính trạng thái rồi chèn kết quả vào cache.

Mã giả tổng quát:

```text
SOLVE(state):
    key = MAKE_KEY(state)

    if cache contains key:
        return cache[key]

    value = COMPUTE_FROM_CHILD_STATES(state)
    cache[key] = value
    return value
```

Khi phân tích, cần tính riêng:

- `C_key`: chi phí tạo khóa hoặc chuẩn hóa trạng thái.
- `C_lookup(K)`: chi phí tra cứu trong cache có `K` phần tử.
- `C_compute(s)`: chi phí tính trạng thái khi cache miss, chưa kể các lời gọi con.
- `C_insert(K)`: chi phí chèn hoặc cập nhật kết quả.

Không phải mọi trạng thái đều được tính lại khi gặp cache hit. Tuy nhiên, mỗi lần gọi hàm vẫn có thể phải tạo khóa và tra cứu. Vì vậy, tổng số lần tra cứu có thể lớn hơn số trạng thái phân biệt.

## 3. Lưu cache bằng mảng

Mảng phù hợp khi mỗi trạng thái có thể ánh xạ trực tiếp sang một chỉ số nguyên trong một miền giới hạn. Nếu khóa là số nguyên từ `0` đến `U-1`, ta có thể lưu kết quả ở `cache[key]`.

### 3.1. Tra cứu theo chỉ số trực tiếp

```text
cache = array of U entries, initially UNCOMPUTED

SOLVE(i):
    if cache[i] is not UNCOMPUTED:
        return cache[i]

    value = COMPUTE(i)
    cache[i] = value
    return value
```

Giá trị đánh dấu `UNCOMPUTED` phải phân biệt được với mọi kết quả hợp lệ. Nếu mọi giá trị đều có thể xuất hiện, dùng thêm một mảng Boolean `computed` hoặc một cách biểu diễn trạng thái chưa tính riêng.

Trong mô hình mảng truy cập ngẫu nhiên, đọc hoặc ghi một phần tử theo chỉ số có chi phí `Θ(1)` ở trường hợp xấu nhất. Do đó:

\[
C_{lookup}(U)=\Theta(1),\qquad C_{insert}(U)=\Theta(1).
\]

Đổi lại, mảng cần `Θ(U)` ô nhớ, kể cả khi chỉ một phần nhỏ các trạng thái được dùng. Nếu `U` là cận trên của miền khóa và mọi trạng thái đều có thể xuất hiện, đây là lựa chọn đơn giản và hiệu quả.

### 3.2. Trạng thái nhiều chiều

Với trạng thái `D(i,j)` có `0≤i≤n` và `0≤j≤m`, có thể dùng mảng hai chiều:

```text
cache = array[(n + 1)][(m + 1)]
value = cache[i][j]
```

Tra cứu một ô vẫn là `Θ(1)`. Mảng cần `Θ(nm)` ô. Với `d` tham số có miền kích thước lần lượt `U₁,...,U_d`, mảng nhiều chiều có thể cần:

\[
\Theta\left(\prod_{i=1}^{d}U_i\right)
\]

ô nhớ. Số chiều tăng hoặc miền giá trị rộng có thể làm lượng bộ nhớ tăng rất nhanh.

### 3.3. Mảng đặc và miền khóa thưa

Giả sử khóa có thể nhận giá trị từ `0` đến `10^9`, nhưng thuật toán chỉ gặp `K=1000` trạng thái. Mảng trực tiếp theo khóa sẽ cần tới `10^9+1` ô, trong khi chỉ có 1000 ô thực sự chứa kết quả. Phần lớn bộ nhớ bị bỏ trống.

Mảng phù hợp nhất khi miền khóa nhỏ và tương đối đặc (*dense*). Nếu miền khóa rất rộng hoặc thưa (*sparse*), bảng băm hoặc cây thường tiết kiệm bộ nhớ hơn vì chỉ lưu những trạng thái đã xuất hiện.

### 3.4. Mảng đã sắp xếp không giống mảng chỉ số trực tiếp

Nếu khóa không ánh xạ trực tiếp được vào chỉ số nhưng ta lưu các cặp `(key, value)` trong một mảng đã sắp xếp, có thể dùng tìm kiếm nhị phân:

\[
C_{lookup}(K)=O(\log K).
\]

Tuy nhiên, chèn một phần tử vào giữa mảng liên tục có thể phải dịch chuyển `Θ(K)` phần tử, nên chi phí chèn là `O(K)` trong trường hợp xấu nhất. Nếu chỉ tra cứu sau khi xây dựng và không cần chèn thường xuyên, mảng đã sắp xếp có thể là lựa chọn phù hợp. Với memoization trực tuyến, chi phí chèn cần được tính.

## 4. Lưu cache bằng bảng băm

Bảng băm (*hash table*) ánh xạ khóa sang một vị trí trong bảng thông qua hàm băm. Khóa có thể là số nguyên, chuỗi hoặc bộ nhiều thành phần, miễn là có cách băm và so sánh bằng nhất quán.

### 4.1. Chi phí trung bình kỳ vọng

Trong điều kiện hàm băm phân bố khóa đủ đều và hệ số tải (*load factor*) được kiểm soát, tra cứu, chèn và cập nhật bảng băm thường có chi phí kỳ vọng:

\[
C_{lookup}(K)=O(1)\text{ kỳ vọng},\qquad
C_{insert}(K)=O(1)\text{ kỳ vọng khấu hao}.
\]

Đây là chi phí kỳ vọng hoặc trung bình theo giả định về phân bố khóa và hành vi hàm băm; nó không phải bảo đảm `O(1)` cho mọi đầu vào. Khi có va chạm (*collision*), nhiều khóa cùng ánh xạ vào một vùng hoặc một chuỗi xử lý. Nếu các khóa va chạm tập trung, thời gian tra cứu có thể tăng.

### 4.2. Cận xấu nhất

Với cách xử lý va chạm bằng chaining, nếu toàn bộ `K` khóa rơi vào cùng một bucket, tra cứu một khóa có thể phải duyệt `Θ(K)` phần tử. Một số cách triển khai có cơ chế cây hóa bucket hoặc giới hạn khác, nhưng không thể mặc định mọi bảng băm đều có cận xấu nhất `O(1)`.

Vì vậy, khi dùng bảng băm cho phân tích thuật toán, cần ghi rõ kết luận là kỳ vọng hay xấu nhất. Nếu bài toán yêu cầu bảo đảm xấu nhất và không có giả định về hàm băm, cây tìm kiếm cân bằng có thể cho cận chắc chắn hơn.

### 4.3. Hệ số tải và mở rộng bảng

Hệ số tải thường được định nghĩa:

\[
\alpha=\frac{K}{M},
\]

trong đó `K` là số khóa đang lưu và `M` là số bucket hoặc vị trí của bảng. Khi `α` quá lớn, va chạm tăng và thao tác có thể chậm hơn. Bảng thường mở rộng khi số phần tử vượt một ngưỡng, rồi băm lại (*rehash*) các khóa vào vùng mới.

Một lần rehash có thể tốn `Θ(K)` thời gian, nhưng nếu dung lượng tăng theo cấp số nhân và việc mở rộng xảy ra không thường xuyên, chi phí chèn được phân bổ trên nhiều lần thao tác có thể là `O(1)` khấu hao, bên cạnh giả định kỳ vọng về va chạm. Vì vậy, cận `O(1)` kỳ vọng cho chèn thường được hiểu là cận kỳ vọng khấu hao khi bảng có thể tự mở rộng. Cần phân biệt:

- **Kỳ vọng:** Phụ thuộc mô hình phân bố khóa hoặc hàm băm.
- **Khấu hao:** Phân bổ chi phí của những lần mở rộng đắt đỏ qua một chuỗi thao tác.

Hai loại phân tích này trả lời hai câu hỏi khác nhau.

### 4.4. Chi phí tạo khóa và băm khóa

Nếu khóa là một số nguyên hoặc bộ có số thành phần cố định, chi phí tạo và băm khóa thường được xem là `Θ(1)` trong mô hình word-RAM. Nếu khóa là chuỗi dài `L`, tính mã băm từ đầu có thể cần `Θ(L)` thời gian; so sánh hai chuỗi cũng có thể tốn tới `Θ(L)`.

Với trạng thái như `(i,j,mask)`, chi phí tạo khóa phụ thuộc số thành phần và biểu diễn `mask`. Nếu số chiều cố định và mỗi thành phần vừa trong một từ, có thể xem chi phí hằng. Nếu khóa chứa một bitset dài hoặc một chuỗi dài theo đầu vào, cần cộng chi phí xử lý khóa vào mô hình.

## 5. Lưu cache bằng cây tìm kiếm

Cây tìm kiếm lưu các cặp khóa-kết quả theo thứ tự. Khi cây được cân bằng, chiều cao tỷ lệ với `log K`, vì vậy tìm kiếm, chèn và cập nhật có cận xấu nhất:

\[
C_{lookup}(K)=O(\log K),\qquad
C_{insert}(K)=O(\log K).
\]

Các cây cân bằng như AVL hoặc red-black tree duy trì chiều cao logarithmic bằng các phép quay và tái cân bằng. Bộ nhớ lưu `K` nút là `Θ(K)`, kèm con trỏ và metadata cho từng nút.

### 5.1. Cây không cân bằng

Một cây tìm kiếm nhị phân thông thường có thể bị lệch thành một chuỗi nếu khóa được chèn theo thứ tự tăng dần. Khi đó chiều cao `h` có thể bằng `K-1`, và chi phí tra cứu trở thành:

\[
O(h)=O(K).
\]

Do đó, muốn bảo đảm `O(log K)` trong trường hợp xấu nhất, phải dùng cấu trúc tự cân bằng hoặc có một chứng minh khác về chiều cao cây. Không nên gọi chung mọi cây tìm kiếm là `O(log K)`.

### 5.2. Khi cần thứ tự khóa

Ưu điểm quan trọng của cây là giữ được thứ tự khóa. Ngoài tra cứu chính xác, cây có thể hỗ trợ:

- Tìm khóa nhỏ nhất hoặc lớn nhất.
- Tìm phần tử kế tiếp hoặc trước đó.
- Duyệt các khóa trong một khoảng.
- Truy vấn tiền tố hoặc phạm vi khi kiểu khóa và cấu trúc cây hỗ trợ.

Với cây cân bằng, tìm điểm bắt đầu của khoảng và duyệt `r` kết quả có thể thực hiện trong `O(log K+r)` thời gian.

Bảng băm thường không cung cấp thứ tự này một cách tự nhiên. Nếu thuật toán quy hoạch động cần xử lý hoặc truy vấn các trạng thái theo thứ tự, chi phí `O(log K)` của cây có thể đáng đổi lấy khả năng đó.

## 6. So sánh ba cách lưu cache

Gọi `U` là số khóa có thể biểu diễn trong miền chỉ số trực tiếp và `K` là số khóa thực tế được lưu.

| Cấu trúc | Tra cứu | Chèn/cập nhật | Bộ nhớ | Đặc điểm |
|---|---|---|---|---|
| Mảng chỉ số trực tiếp | `Θ(1)` worst-case | `Θ(1)` nếu ô đã cấp phát | `Θ(U)` | Rất phù hợp với miền khóa nhỏ, đặc |
| Bảng băm | `O(1)` kỳ vọng; `O(K)` worst-case trong mô hình va chạm thông thường | `O(1)` kỳ vọng khấu hao; có rehash | `Θ(K)` theo số khóa và bucket | Phù hợp khóa thưa hoặc tổng quát; không giữ thứ tự |
| Cây cân bằng | `O(log K)` worst-case | `O(log K)` worst-case | `Θ(K)` | Giữ thứ tự và hỗ trợ truy vấn theo khoảng |
| Mảng đã sắp xếp | `O(log K)` | `O(K)` worst-case khi chèn | `Θ(K)` | Hợp với dữ liệu ít thay đổi, tra cứu nhiều |

Các cận trong bảng giả định thao tác phần tử hoặc khóa có chi phí hằng số. Nếu khóa dài, cần cộng chi phí tạo, băm hoặc so sánh khóa. Với bảng băm, `O(1)` là kỳ vọng theo giả định đã nêu; với cây cân bằng, `O(log K)` là cận xấu nhất theo số nút.

## 7. Tác động đến tổng thời gian của quy hoạch động

Chỉ biết chi phí một lần tra cứu chưa đủ để tính thời gian toàn thuật toán. Ta cần đếm số lần truy cập cache và số trạng thái phân biệt.

Đặt:

- `K`: số trạng thái phân biệt thực sự được tính và lưu.
- `Q`: tổng số lần gọi cần kiểm tra cache, gồm cả hit và miss.
- `E`: số cạnh chuyển trạng thái hoặc số yêu cầu gọi trạng thái con.
- `C(s)`: chi phí tính trạng thái `s` ngoài tra cứu cache và lời gọi con.
- `L(K)`: chi phí tra cứu một khóa.
- `I(K)`: chi phí chèn kết quả cho một trạng thái mới.

Một mô hình tổng quát là:

\[
T=O\left(Q\,L(K)+\sum_{s\in S}C(s)+K\,I(K)\right),
\]

trong đó `S` là tập `K` trạng thái được tính. Chi phí tạo khóa và xử lý kết quả cần được cộng thêm nếu không phải hằng số. Công thức này tính các lần tra cứu trên đường đi thực thi; chi phí khởi tạo toàn bộ mảng hoặc cấp phát cấu trúc ban đầu cần cộng riêng nếu có.

Nếu mỗi trạng thái có số trạng thái con bị chặn bởi một hằng số, thường `Q=O(K)`. Nếu mỗi trạng thái có nhiều chuyển tiếp, `Q` có thể tỷ lệ với tổng số cạnh `E` trong đồ thị trạng thái. Khi đó:

- Mảng trực tiếp: chi phí quản lý cache `O(Q+K)` sau khi cấp phát bảng.
- Bảng băm: chi phí quản lý kỳ vọng `O(Q+K)` theo giả định băm và tải.
- Cây cân bằng: chi phí quản lý `O((Q+K)log K)` trong trường hợp xấu nhất.

Phần tính toán `C(s)` có thể lớn hơn chi phí tra cứu. Tuy nhiên, nếu mỗi trạng thái chỉ làm một lượng công việc nhỏ, chênh lệch giữa `O(1)` và `O(log K)` có thể quyết định bậc thời gian tổng thể.

## 8. Ví dụ: memoization cho Fibonacci

Xét định nghĩa:

\[
F(0)=0,\qquad F(1)=1,
\]

và:

\[
F(n)=F(n-1)+F(n-2),\qquad n\ge2.
\]

Phiên bản memoization:

```text
FIB(n):
    if cache contains n:
        return cache[n]

    if n <= 1:
        value = n
    else:
        value = FIB(n - 1) + FIB(n - 2)

    cache[n] = value
    return value
```

Giả sử `cache` ban đầu rỗng và mọi giá trị tính được, kể cả hai trường hợp cơ sở, đều được lưu.

Có `K=n+1` trạng thái từ `0` đến `n`. Mỗi trạng thái, kể cả hai trạng thái cơ sở, được lưu sau lần tính đầu tiên. Mỗi trạng thái được tính tối đa một lần, và số lần gọi/tra cứu có bậc `O(n)`.

- Với mảng `cache[0..n]`, mỗi tra cứu và ghi là `Θ(1)`; tổng thời gian là `Θ(n)` trong mô hình phép cộng số nguyên có chi phí hằng.
- Với bảng băm, tổng thời gian kỳ vọng là `Θ(n)` nếu khóa nguyên có băm và so sánh hằng số, hệ số tải được kiểm soát.
- Với cây cân bằng, mỗi tra cứu và chèn là `O(log n)`; tổng chi phí quản lý là `O(n log n)`.

Các cận trên giả định phép cộng và lưu giá trị Fibonacci có chi phí `Θ(1)` theo mô hình số nguyên một từ. Nếu số nguyên có độ dài tùy ý, `F(i)` có `Θ(i)` bit. Phép cộng ở trạng thái `i` có thể cần `Θ(i)` thao tác bit, nên tổng chi phí cộng cho `i=1,...,n` là `Θ(n²)` bit operations. Nếu cache lưu mọi giá trị `F(0),...,F(n)`, tổng dung lượng các giá trị cũng là `Θ(n²)` bit. Đệ quy top-down còn dùng ngăn xếp sâu `Θ(n)` khung; nếu mỗi khung có kích thước hằng số từ, phần ngăn xếp là `Θ(n)` từ, ngoài bộ nhớ dành cho các số nguyên lớn.

## 9. Ví dụ: quy hoạch động trên hai chuỗi

Khoảng cách chỉnh sửa giữa hai chuỗi độ dài `n` và `m` có thể dùng trạng thái `D(i,j)`, biểu diễn chi phí biến đổi `i` ký tự đầu của chuỗi thứ nhất thành `j` ký tự đầu của chuỗi thứ hai. Mỗi trạng thái phụ thuộc tối đa ba trạng thái:

\[
D(i,j)=\min\begin{cases}
D(i-1,j)+1,\\
D(i,j-1)+1,\\
D(i-1,j-1)+cost(i,j).
\end{cases}
\]

Các điều kiện biên là `D(i,0)=i` và `D(0,j)=j`, tương ứng với việc xóa hoặc chèn khi một tiền tố rỗng. Với khoảng cách chỉnh sửa chuẩn, `cost(i,j)=0` nếu hai ký tự đang xét giống nhau và bằng `1` nếu chúng khác nhau.

Có tối đa `(n+1)(m+1)=Θ(nm)` trạng thái và mỗi trạng thái có số chuyển tiếp hằng số. Vì vậy, `Q=Θ(nm)`.

- **Mảng hai chiều:** Tra cứu `D(i,j)` trong `Θ(1)`, thời gian `Θ(nm)` và bộ nhớ `Θ(nm)`.
- **Bảng băm:** Nếu chỉ một phần nhỏ trạng thái được chạm tới, có thể chỉ lưu `K` trạng thái thực sự cần; thời gian quản lý kỳ vọng `O(Q+K)`, bộ nhớ `Θ(K)`.
- **Cây cân bằng:** Lưu `K` trạng thái thưa với tra cứu `O(log K)`, nên chi phí quản lý có thể là `O(Q log K)`.

Với phiên bản tính đầy đủ mọi trạng thái, mảng thường có lợi thế nhờ truy cập trực tiếp và bố trí liên tục. Nếu không gian trạng thái rất lớn nhưng chỉ một phần nhỏ có thể đạt tới, cache thưa bằng bảng băm hoặc cây có thể tiết kiệm bộ nhớ.

## 10. Chọn cấu trúc theo đặc điểm trạng thái

### 10.1. Chọn mảng khi miền trạng thái nhỏ và đặc

Mảng thường là lựa chọn tốt khi:

- Khóa là chỉ số nguyên hoặc có thể ánh xạ sang chỉ số nguyên.
- Cận trên miền trạng thái đã biết và không quá lớn.
- Phần lớn ô có khả năng được dùng.
- Cần truy cập nhanh, đơn giản và có bố trí bộ nhớ liên tục.

Ví dụ: Fibonacci, bài toán ba lô với sức chứa vừa phải, bảng khoảng cách chỉnh sửa hoặc DP trên lưới kích thước đã biết.

### 10.2. Chọn bảng băm khi trạng thái thưa hoặc khóa phức tạp

Bảng băm phù hợp khi:

- Không gian trạng thái tiềm năng rất lớn.
- Chỉ một phần nhỏ trạng thái thực sự được truy cập.
- Khóa là bộ nhiều thành phần, chuỗi hoặc đối tượng có thể băm.
- Không cần duyệt trạng thái theo thứ tự.

Ví dụ: tìm kiếm trạng thái trong bài toán trò chơi, DP trên mặt nạ bit với tập trạng thái đạt được thưa, hoặc trạng thái có tham số không nằm trong miền chỉ số nhỏ.

### 10.3. Chọn cây khi cần thứ tự hoặc cận xấu nhất ổn định

Cây cân bằng phù hợp khi:

- Cần tra cứu theo khoảng hoặc tìm khóa gần nhất.
- Cần duyệt các trạng thái theo thứ tự.
- Muốn có cận `O(log K)` cho tra cứu và chèn trong trường hợp xấu nhất.
- Số trạng thái không quá lớn đến mức chi phí con trỏ và nút trở thành vấn đề đáng kể.

Nếu chỉ cần kiểm tra một khóa có tồn tại hay không và không cần thứ tự, bảng băm thường có chi phí kỳ vọng thấp hơn.

### 10.4. Nén tọa độ để dùng mảng cho khóa thưa

Nếu biết trước danh sách `K` khóa khác nhau nhưng giá trị khóa rất lớn, có thể sắp xếp và nén tọa độ (*coordinate compression*):

1. Thu thập các khóa có thể xuất hiện.
2. Sắp xếp và loại trùng.
3. Gán mỗi khóa một chỉ số từ `0` đến `K-1`.
4. Dùng mảng `cache[0..K-1]` để lưu kết quả.

Chi phí tiền xử lý thường là `O(K log K)`. Sau khi có danh sách khóa đã sắp xếp, tìm hạng bằng tìm kiếm nhị phân tốn `O(log K)`; nếu xây thêm bảng băm ánh xạ khóa sang hạng, tra cứu có thể là `O(1)` kỳ vọng. Nén tọa độ tiết kiệm vùng nhớ mảng nhưng không tự động làm chi phí tìm khóa bằng hằng số; phải tính chi phí ánh xạ.

## 11. Bộ nhớ và chi phí khởi tạo cache

Tra cứu `O(1)` không có nghĩa toàn bộ cấu trúc mảng miễn phí. Nếu tạo và khởi tạo `U` ô trước khi tính, chi phí khởi tạo là `Θ(U)` thời gian và bộ nhớ `Θ(U)`. Với một miền trạng thái rất lớn nhưng chỉ có `K` trạng thái thực sự cần, khoản khởi tạo này có thể lấn át công việc tính toán.

Với bảng băm hoặc cây, bộ nhớ thường tỷ lệ với số khóa đã lưu `K`, cộng phần dung lượng dự phòng hoặc metadata. Bảng băm có thể giữ nhiều bucket rỗng để kiểm soát hệ số tải; cây có thêm con trỏ, màu hoặc thông tin cân bằng. Vì thế, dù cả hai có bộ nhớ `Θ(K)`, hệ số bộ nhớ thực tế có thể khác đáng kể.

Nếu kết quả cache có kích thước thay đổi theo trạng thái, chẳng hạn mỗi khóa lưu một chuỗi hoặc một tập con, không gian không chỉ là `Θ(K)` khóa. Cần cộng kích thước toàn bộ giá trị:

\[
S_{cache}=\Theta\left(\sum_{s\in S}(size(key_s)+size(value_s))\right)
\]

và phần cấu trúc quản lý tương ứng.

## 12. Cache có giới hạn dung lượng và việc loại bỏ kết quả

Một số hệ thống chỉ giữ tối đa `M` kết quả gần đây. Khi cache đầy, một chính sách như LRU (*Least Recently Used*) có thể loại bỏ trạng thái ít được dùng gần đây nhất. Điều này làm giảm bộ nhớ xuống `O(M)`, nhưng có thể khiến thuật toán phải tính lại trạng thái đã bị loại.

Nếu thuật toán quy hoạch động dựa vào giả định mỗi trạng thái chỉ được tính một lần, việc loại bỏ tùy tiện có thể làm mất bảo đảm thời gian đã phân tích. Kết quả vẫn có thể đúng nếu tính lại trạng thái luôn cho cùng kết quả, nhưng tổng thời gian có thể tăng mạnh do tính lặp lại. Khi cần bảo đảm mỗi trạng thái chỉ tính một lần, phải giữ cache đủ lâu hoặc dùng lịch tính toán bottom-up để giải phóng những trạng thái không còn cần thiết một cách có chứng minh.

## 13. Những lỗi thường gặp

- **Cho rằng mọi cache đều tra cứu `O(1)`:** Chỉ mảng trực tiếp có cận hằng theo mô hình phù hợp; bảng băm thường là kỳ vọng; cây cân bằng là `O(log K)`.
- **Bỏ qua miền khóa:** Mảng có thể lãng phí `Θ(U)` ô khi chỉ có `K` trạng thái thưa.
- **Không tính khởi tạo mảng:** Khởi tạo toàn bộ bảng có thể tốn `Θ(U)` thời gian.
- **Bỏ qua va chạm bảng băm:** Cận xấu nhất có thể lớn hơn nhiều so với kỳ vọng.
- **Nhầm chi phí kỳ vọng với khấu hao:** Rehash là chi phí đắt theo từng lần nhưng có thể được phân bổ; va chạm là vấn đề khác.
- **Gọi cây bất kỳ là cây cân bằng:** Cây lệch có thể có tra cứu `O(K)`.
- **Không tính chi phí tạo và so sánh khóa:** Khóa chuỗi hoặc bitset dài không nhất thiết có thao tác hằng số.
- **Chỉ đếm số trạng thái mà quên số lần tra cứu:** Một trạng thái có thể được yêu cầu từ nhiều trạng thái cha.
- **Không cộng chi phí chèn:** Cache miss thường dẫn đến một thao tác ghi kết quả.
- **Quên chi phí bộ nhớ của giá trị:** Một khóa có thể lưu kết quả lớn hơn một ô vô hướng.
- **Dùng cache có loại bỏ nhưng vẫn khẳng định mỗi trạng thái tính một lần:** Trạng thái bị loại có thể phải tính lại.
- **So sánh cấu trúc khác giả định:** Cần thống nhất miền khóa, số trạng thái, số lần truy cập và yêu cầu thứ tự.

## 14. Quy trình phân tích và lựa chọn

Khi thiết kế cache cho một thuật toán quy hoạch động, hãy làm theo các bước:

1. Xác định đầy đủ các tham số tạo nên một trạng thái và cách chuẩn hóa khóa.
2. Ước lượng số trạng thái tiềm năng `U` và số trạng thái thực sự đạt tới `K`.
3. Đếm tổng số yêu cầu tra cứu `Q` hoặc số chuyển tiếp `E`.
4. Kiểm tra khóa có thể ánh xạ trực tiếp vào mảng hay không.
5. Nếu dùng bảng băm, nêu giả định về hàm băm, va chạm và hệ số tải; ghi rõ cận kỳ vọng và cận xấu nhất.
6. Nếu dùng cây, xác nhận cây có tự cân bằng và có cần thứ tự khóa hay truy vấn khoảng không.
7. Tính chi phí khởi tạo, tra cứu, chèn, tạo khóa và tính trạng thái.
8. Tính bộ nhớ cho khóa, giá trị, bucket/nút, bảng và ngăn xếp đệ quy.
9. Cộng chi phí cache vào tổng chi phí của các chuyển trạng thái.
10. Nếu dùng cache giới hạn, đánh giá số lần tính lại do loại bỏ kết quả.

## 15. Kết luận

Chi phí tra cứu cache là một phần của thời gian chạy quy hoạch động. Mảng chỉ số trực tiếp cho truy cập `Θ(1)` và phù hợp với miền trạng thái nhỏ, đặc, nhưng cần bộ nhớ theo toàn bộ miền. Bảng băm thường cho tra cứu `O(1)` kỳ vọng và chèn `O(1)` kỳ vọng khấu hao, phù hợp khóa tổng quát hoặc trạng thái thưa, nhưng phải xét va chạm, hệ số tải và chi phí rehash. Cây tìm kiếm cân bằng cho cận `O(log K)` trong trường hợp xấu nhất và giữ thứ tự khóa, đổi lại có thêm chi phí quản lý nút.

Khi chọn cấu trúc, hãy nhìn vào số trạng thái phân biệt, số lần tra cứu, kích thước miền khóa và yêu cầu truy vấn. Để phân tích tổng thời gian, cần cộng chi phí tạo khóa, tra cứu, tính trạng thái và chèn kết quả; để phân tích bộ nhớ, cần tính cả khóa, giá trị và phần cấu trúc phụ. Một lựa chọn cache phù hợp giúp quy hoạch động tránh tính lặp mà vẫn giữ chi phí thời gian và bộ nhớ trong giới hạn dự kiến.
