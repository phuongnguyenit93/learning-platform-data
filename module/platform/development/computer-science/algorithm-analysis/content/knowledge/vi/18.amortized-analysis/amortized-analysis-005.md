# Ngăn xếp có thao tác lấy nhiều phần tử (multipop) và đếm vòng đời phần tử

Một ngăn xếp (*stack*) thường cung cấp hai thao tác `push` và `pop`: thêm một phần tử lên đỉnh hoặc lấy một phần tử ở đỉnh. Ta có thể mở rộng giao diện bằng thao tác `multipop(k)`, lấy liên tiếp tối đa `k` phần tử trong một lần gọi. Một lần `multipop` có thể lấy nhiều phần tử nên chi phí worst-case của riêng thao tác đó là tuyến tính theo kích thước stack. Tuy nhiên, tổng chi phí của một chuỗi thao tác vẫn chỉ tuyến tính theo số thao tác và số phần tử được đưa vào stack.

Lý do nằm ở vòng đời của mỗi phần tử: một phần tử chỉ được `push` vào stack một lần và chỉ có thể bị lấy ra một lần. Khi một phần tử đã bị `pop`, nó không thể bị lấy lần thứ hai. Vì thế, dù một lần `multipop` có thể tốn nhiều bước, tổng số bước lấy phần tử trên toàn bộ chuỗi bị chặn bởi tổng số lần thêm phần tử trước đó. Đây là một ví dụ điển hình cho phân tích khấu hao (*amortized analysis*): ta đánh giá chi phí trung bình trên một chuỗi thao tác bất kỳ, không dựa vào xác suất đầu vào.

## 1. Stack và thao tác multipop

Stack tuân theo nguyên tắc LIFO (*Last In, First Out*): phần tử được thêm gần nhất sẽ được lấy ra trước. Giả sử stack ban đầu rỗng.

Các thao tác cơ bản:

- `push(x)`: thêm phần tử `x` lên đỉnh stack.
- `pop()`: lấy và loại bỏ phần tử ở đỉnh; nếu stack rỗng thì thao tác không lấy được phần tử.
- `multipop(k)`: lấy tối đa `k` phần tử ở đỉnh; dừng khi đã lấy `k` phần tử hoặc stack trở thành rỗng.
- `isEmpty()`: kiểm tra stack có rỗng không.

Với `k` là số nguyên không âm, nếu stack đang có `s` phần tử thì số phần tử thực sự bị lấy là:

\[
t=\min(k,s).
\]

Do đó, `multipop(k)` có chi phí tỷ lệ với `min(k,s)`, cộng một lượng overhead hằng số cho việc gọi hàm và kiểm tra điều kiện.

### 1.1. Mã giả

```text
MULTIPOP(S, k):
    while not S.isEmpty() and k > 0:
        S.pop()
        k = k - 1
```

Nếu stack có ít hơn `k` phần tử, vòng lặp chỉ lấy đến khi stack rỗng. Thuật toán không cố lấy thêm từ một stack rỗng.

Một cách cài đặt tương đương có thể trả về danh sách các phần tử đã lấy:

```text
MULTIPOP(S, k):
    removed = empty list
    while not S.isEmpty() and k > 0:
        append S.pop() to removed
        k = k - 1
    return removed
```

Nếu cần tính cả chi phí tạo danh sách kết quả, việc thêm `t` phần tử vào `removed` cũng là `Θ(t)` trong mô hình mảng động với chi phí khấu hao cho mỗi lần append, hoặc `Θ(t)` nếu dùng danh sách liên kết và thêm ở đầu/cuối phù hợp. Bậc chi phí của thao tác vẫn tỷ lệ với số phần tử được lấy.

## 2. Chi phí của từng thao tác

Gọi `s` là kích thước stack tại thời điểm thao tác bắt đầu.

| Thao tác | Số phần tử bị thay đổi | Chi phí worst-case |
|---|---:|---:|
| `push(x)` | 1 phần tử được thêm | `Θ(1)` |
| `pop()` khi stack không rỗng | 1 phần tử bị lấy | `Θ(1)` |
| `pop()` khi stack rỗng | 0 phần tử | `Θ(1)` để kiểm tra và trả về trạng thái rỗng |
| `multipop(k)` | `min(k,s)` phần tử | `Θ(1+min(k,s))` |

Nếu bỏ qua overhead cố định của lời gọi và chỉ đếm thao tác trên từng phần tử, chi phí `multipop(k)` là `Θ(min(k,s))`. Khi `k` và `s` đều có thể lớn theo `n`, một lần gọi có thể tốn `Θ(n)`.

Điều đó chưa cho biết chi phí của cả chương trình. Để phân tích một chuỗi thao tác, ta phải xét số lần mỗi phần tử được thêm và bị lấy trong toàn bộ vòng đời của nó.

## 3. Đếm vòng đời của một phần tử

Xét một phần tử `x` được thêm vào stack bằng `push(x)`. Sau đó có ba khả năng:

1. `x` vẫn còn trong stack khi chuỗi thao tác kết thúc.
2. `x` bị lấy ra bởi một thao tác `pop()`.
3. `x` bị lấy ra trong một lần `multipop(k)`.

Không có khả năng `x` bị lấy ra hai lần. Khi đã rời khỏi stack, nó không còn là phần tử của stack và chỉ có thể xuất hiện lại nếu chương trình thực hiện một lần `push` mới.

Ta có thể hình dung vòng đời:

```text
          push(x)
              |
              v
        +-----------+
        |  In stack |
        +-----------+
          |       |
        pop     multipop
          |       |
          +---+---+
              |
              v
        +-----------+
        |  Removed  |
        +-----------+
```

Mỗi phần tử đi qua trạng thái “được thêm” tối đa một lần và trạng thái “bị lấy” tối đa một lần. Đây là cơ sở để đếm tổng chi phí thay vì cộng cận worst-case của `multipop` cho mọi lần gọi.

## 4. Phân tích tổng hợp bằng cách đếm số lần lấy

Giả sử stack ban đầu rỗng và có một chuỗi gồm `m` thao tác, trong đó có `P` thao tác `push`. Gọi `R` là tổng số phần tử bị lấy ra bởi tất cả thao tác `pop` và `multipop`.

Vì mỗi phần tử bị lấy phải được thêm trước đó, và mỗi lần `push` chỉ thêm một phần tử, ta có:

\[
R\le P.
\]

Nếu tính một đơn vị chi phí cho mỗi lần thêm hoặc lấy phần tử, tổng chi phí phần tử là:

\[
P+R\le 2P.
\]

Ngoài ra, mỗi lời gọi thao tác có overhead hằng số để kiểm tra điều kiện, cập nhật biến hoặc trả về. Có `m` lời gọi, nên tổng overhead là `O(m)`. Do đó:

\[
T(m)=O(m+P)=O(m).
\]

Vì `P≤m`, tổng thời gian của mọi chuỗi `m` thao tác là `O(m)`. Chi phí khấu hao trên mỗi thao tác là:

\[
\frac{T(m)}m=O(1).
\]

Kết luận này đúng với mọi chuỗi thao tác hợp lệ, không phụ thuộc vào việc các lần `multipop` xảy ra ở đâu hay lấy bao nhiêu phần tử.

### 4.1. Nếu stack không rỗng ban đầu

Nếu ban đầu stack có `s_0` phần tử, các phần tử bị lấy có thể đến từ stack ban đầu hoặc từ những lần `push` trong chuỗi. Khi đó:

\[
R\le s_0+P.
\]

Tổng chi phí là:

\[
T(m)=O(m+s_0+P)=O(m+s_0).
\]

Nếu `s₀` là hằng số hoặc không lớn hơn bậc của `m`, ta vẫn có cận `O(m)`. Nếu `s₀` có thể lớn độc lập với số thao tác, phải giữ số hạng `s₀` trong cận tổng.

## 5. Ví dụ một multipop đắt nhưng chuỗi vẫn tuyến tính

Giả sử thực hiện:

```text
push(A)
push(B)
push(C)
push(D)
push(E)
multipop(5)
```

Năm lần `push` thêm năm phần tử. Một lần `multipop(5)` lấy cả năm phần tử. Nếu tính chi phí theo số phần tử, tổng là:

\[
5+5=10=\Theta(5).
\]

`multipop` riêng lẻ tốn `Θ(5)`, nhưng không thể lặp lại một `multipop(5)` lấy đủ năm phần tử trên cùng stack nếu không có thêm các lần push. Muốn lấy thêm phần tử, chương trình phải thêm phần tử mới trước.

Với `n` phần tử được push, tổng số phần tử có thể bị lấy trong mọi lần `pop` và `multipop` không vượt quá `n`. Vì vậy, tổng chi phí vẫn là `O(n)`.

## 6. Ví dụ chuỗi thao tác có nhiều multipop

Xét chuỗi:

```text
push(1)
push(2)
push(3)
multipop(2)
push(4)
push(5)
multipop(10)
pop()
```

Theo dõi kích thước stack:

| Bước | Thao tác | Phần tử được thêm/lấy | Kích thước sau thao tác |
|---:|---|---|---:|
| 1 | `push(1)` | Thêm `1` | 1 |
| 2 | `push(2)` | Thêm `2` | 2 |
| 3 | `push(3)` | Thêm `3` | 3 |
| 4 | `multipop(2)` | Lấy `3`, `2` | 1 |
| 5 | `push(4)` | Thêm `4` | 2 |
| 6 | `push(5)` | Thêm `5` | 3 |
| 7 | `multipop(10)` | Lấy `5`, `4`, `1`; stack rỗng trước khi đủ 10 | 0 |
| 8 | `pop()` | Không lấy phần tử; stack rỗng | 0 |

Có năm lần push và tổng cộng năm phần tử bị lấy. Lần `multipop(10)` chỉ lấy ba phần tử vì stack chỉ có ba phần tử. Lần `pop()` cuối chỉ kiểm tra stack rỗng và trả về mà không lấy phần tử.

Tổng chi phí phần tử là `5+5=10`; cộng overhead hằng số của tám lời gọi vẫn là `Θ(8+10)=Θ(8)`. Ví dụ cho thấy tham số `k` không phải số phần tử chắc chắn bị lấy; số thực tế bị chặn bởi kích thước stack.

## 7. Chứng minh bằng phương pháp tổng hợp

Phương pháp tổng hợp (*aggregate analysis*) tính trực tiếp tổng chi phí của một chuỗi thao tác bất kỳ.

Giả sử stack ban đầu rỗng và chuỗi có `m` thao tác. Gọi:

- `P`: số lần `push`.
- `Q`: số lần `pop` thường.
- `M`: số lần `multipop`.
- `r_j`: số phần tử thực sự bị lấy trong lần `multipop` thứ `j`.
- `R`: tổng số phần tử bị lấy, bằng số lần `pop` thành công cộng `Σ r_j`.

Mỗi phần tử được thêm chỉ có thể bị lấy một lần, nên:

\[
Q+\sum_{j=1}^{M}r_j\le P.
\]

Nếu mỗi `push` và mỗi lần lấy một phần tử có chi phí hằng số, tổng chi phí phần tử là:

\[
T_{elements}=c_pP+c_r\left(Q+\sum_{j=1}^{M}r_j\right)
=O(P).
\]

Nếu mỗi lời gọi có thêm overhead hằng số `c_0`, tổng overhead là `c_0m`. Vì `P≤m`:

\[
T(m)=O(P+m)=O(m).
\]

Do đó, chi phí khấu hao trung bình trên mỗi thao tác là `O(1)`. Chứng minh không cần biết phân bố xác suất của `k`, cũng không cần giả định `multipop` thường lấy ít phần tử.

## 8. Phương pháp kế toán (accounting method)

Phương pháp kế toán gán một khoản phí khấu hao cho mỗi thao tác. Một phần khoản phí trả cho công việc hiện tại; phần còn lại được lưu thành tín dụng (*credit*) để thanh toán công việc trong tương lai.

Với stack, có thể tính:

- Mỗi `push` bị tính phí khấu hao `2` đơn vị.
- Một đơn vị trả cho việc thêm phần tử hiện tại.
- Một đơn vị được gắn với phần tử vừa thêm như tín dụng dự trữ.
- Khi phần tử bị lấy bởi `pop` hoặc `multipop`, dùng tín dụng đó để trả cho thao tác lấy.

Mỗi phần tử chỉ được push một lần và pop tối đa một lần, nên tín dụng dành cho phần tử không bị sử dụng quá một lần. Tín dụng không âm tại mọi thời điểm: một phần tử chỉ có thể bị lấy sau khi nó đã được thêm và nhận tín dụng.

Nếu tính overhead hằng số cho mỗi lần gọi `pop` hoặc `multipop`, ta cộng thêm một khoản phí hằng số cho mỗi lời gọi. Phần tín dụng theo phần tử vẫn đủ thanh toán mọi thao tác lấy phần tử. Tổng phí khấu hao của chuỗi `m` thao tác là `O(m)`, nên tổng chi phí thực tế cũng là `O(m)`.

Phương pháp kế toán nhấn mạnh ý tưởng “mỗi lần thêm trả trước cho lần lấy có thể xảy ra sau này”. Một lần `multipop` lấy nhiều phần tử sử dụng nhiều tín dụng đã tích lũy từ các lần push trước.

## 9. Phương pháp thế năng (potential method)

Phương pháp thế năng mô hình hóa phần công việc đã được “dự trữ” trong trạng thái cấu trúc dữ liệu bằng một hàm thế năng `Φ`.

Với stack, chọn thế năng bằng kích thước stack:

\[
\boxed{\Phi(S)=|S|}.
\]

Thế năng luôn không âm và tăng một đơn vị khi thêm phần tử, giảm một đơn vị khi lấy một phần tử.

Chi phí khấu hao của thao tác thứ `i` được định nghĩa:

\[
\hat c_i=c_i+\Phi_i-\Phi_{i-1},
\]

trong đó:

- `c_i` là chi phí thực tế của thao tác.
- `Φ_(i-1)` là thế năng trước thao tác.
- `Φ_i` là thế năng sau thao tác.

### 9.1. `push`

Một `push` thực hiện một thao tác thêm phần tử, nên lấy `c_i=1`. Kích thước stack tăng một:

\[
\Delta\Phi=+1.
\]

Chi phí khấu hao:

\[
\hat c_{push}=1+1=2.
\]

### 9.2. `pop`

Với stack không rỗng, `pop` lấy một phần tử, nên `c_i=1` và thế năng giảm một:

\[
\Delta\Phi=-1.
\]

Chi phí khấu hao:

\[
\hat c_{pop}=1-1=0.
\]

Nếu `pop` trên stack rỗng, không có phần tử bị lấy, thế năng không đổi và chi phí thực tế chỉ là overhead hằng số; chi phí khấu hao vẫn `O(1)`.

### 9.3. `multipop(k)`

Giả sử stack có `s` phần tử và thao tác lấy `t=min(k,s)` phần tử. Chi phí theo số phần tử là `c_i=t`; thế năng giảm `t`:

\[
\Delta\Phi=-t.
\]

Chi phí khấu hao:

\[
\hat c_{multipop}=t-t=0.
\]

Nếu tính thêm overhead hằng số `c₀` cho lời gọi, ta có:

\[
\hat c_{multipop}=c_0+t-t=c_0=\Theta(1).
\]

Như vậy, chi phí khấu hao của cả `push`, `pop` và `multipop` đều là `O(1)`.

### 9.4. Cộng chi phí khấu hao trên cả chuỗi

Với `m` thao tác:

\[
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=\sum_{i=1}^{m}c_i+\Phi_m-\Phi_0\\
&=T(m)+\Phi_m-\Phi_0.
\end{aligned}
\]

Suy ra:

\[
T(m)=\sum_{i=1}^{m}\hat c_i+\Phi_0-\Phi_m.
\]

Vì `Φ_m≥0`, ta có:

\[
T(m)\le\sum_{i=1}^{m}\hat c_i+\Phi_0.
\]

Nếu stack ban đầu rỗng thì `Φ₀=0`. Mỗi chi phí khấu hao là `O(1)`, nên tổng chi phí thực tế là `O(m)`.

## 10. Vì sao multipop worst-case tuyến tính nhưng amortized hằng số?

Hai phát biểu này nói về hai phạm vi khác nhau:

- **Worst-case của một thao tác:** Một lần `multipop(k)` có thể lấy hết `n` phần tử, nên tốn `Θ(n)`.
- **Amortized trên chuỗi thao tác:** Để có `n` phần tử cần có `n` lần push trước đó; những phần tử ấy không thể bị lấy lần thứ hai. Tổng số lần lấy qua mọi thao tác bị chặn bởi `n`.

Do đó, không có mâu thuẫn khi một thao tác riêng lẻ tốn tuyến tính nhưng chi phí khấu hao của một thao tác là hằng số. Chi phí lớn đã được “trả trước” bởi các thao tác thêm phần tử và không thể lặp lại vô hạn trên cùng phần tử.

Amortized analysis cũng không phải average-case analysis:

| Phân tích | Trung bình theo điều gì? | Cần giả định xác suất? |
|---|---|---|
| Worst-case | Đầu vào hoặc chuỗi thao tác bất lợi nhất | Không |
| Average-case | Phân phối xác suất của đầu vào | Có |
| Amortized | Tổng chi phí trên mọi chuỗi thao tác hợp lệ | Không |

Kết luận khấu hao `O(1)` cho stack đúng với mọi chuỗi thao tác hợp lệ, kể cả chuỗi được chọn có chủ ý để gọi `multipop` thật lớn.

## 11. Cận chặt cho một chuỗi thao tác

Nếu chuỗi có `m` lời gọi và mỗi lời gọi có overhead hằng số, tổng chi phí là `O(m)`. Đây cũng là cận chặt `Ω(m)` nếu mỗi lời gọi phải thực hiện ít nhất một bước kiểm tra hoặc điều khiển. Vì vậy, trong mô hình tính cả overhead:

\[
T(m)=\Theta(m).
\]

Nếu chỉ đếm số thao tác trên phần tử và cho phép `multipop(0)` hoặc thao tác không làm gì có chi phí bằng `0`, không phải chuỗi nào cũng có cận dưới `Ω(m)` cho phần công việc phần tử. Khi đó kết luận tổng quát an toàn là `O(m)`; cận dưới phụ thuộc số thao tác thực sự làm việc.

Nếu có `P` lần push và `R` lần lấy phần tử thành công, chi phí theo phần tử là `Θ(P+R)`, với `R≤P` khi stack ban đầu rỗng. Do đó:

\[
T_{elements}=\Theta(P+R)=O(P).
\]

Đây là cách phát biểu chi tiết hơn khi số lần gọi và số thao tác thực sự thay đổi phần tử không giống nhau.

## 12. Những điều kiện làm thay đổi mô hình

Kết quả trên dựa vào giả định mỗi phần tử được thêm và lấy theo các thao tác stack chuẩn. Một số thay đổi cần phân tích riêng:

- **Stack ban đầu không rỗng:** Cộng thêm `s₀` phần tử có thể bị lấy từ trạng thái ban đầu.
- **Thao tác xóa tùy ý:** Nếu có thể xóa một phần tử nhiều lần hoặc xóa rồi khôi phục mà không tính là push, lập luận vòng đời cần được sửa theo giao diện mới.
- **Sao chép phần tử lớn:** Nếu mỗi `push` hoặc `pop` sao chép một đối tượng kích thước `b`, chi phí có thể phụ thuộc `b`; kết luận hằng số chỉ đúng khi thao tác phần tử có chi phí hằng số hoặc chỉ chuyển tham chiếu.
- **Giải phóng bộ nhớ:** Nếu bộ cấp phát/thu hồi có chi phí không hằng hoặc cần xử lý tài nguyên, phải cộng khoản chi phí đó.
- **Stack có giới hạn dung lượng:** `push` có thể thất bại khi đầy; phân tích cần nêu rõ hành vi này.
- **Lấy nhiều phần tử trả về một mảng mới:** Việc tạo và điền kết quả tốn ít nhất `Θ(t)` cho `t` phần tử, nhưng vẫn được tính vào tổng vòng đời và không làm tăng bậc tổng trên chuỗi.

## 13. Ứng dụng của multipop và vòng đời phần tử

Thao tác lấy nhiều phần tử xuất hiện trong nhiều thuật toán và cấu trúc:

- **Xử lý dấu ngoặc:** Có thể loại bỏ nhiều ký hiệu hoặc trạng thái không còn phù hợp khỏi stack.
- **Quay lui:** Khi một nhánh tìm kiếm thất bại, có thể lấy ra nhiều trạng thái đã đẩy vào stack.
- **Duy trì cấu trúc đơn điệu:** Một phần tử mới có thể khiến nhiều phần tử ở đỉnh stack không còn hữu ích; ta pop liên tiếp chúng trước khi push phần tử mới.
- **Phân tích cú pháp:** Một thao tác có thể rút gọn nhiều ký hiệu hoặc mục trên stack theo quy tắc.
- **Xử lý sự kiện:** Có thể loại bỏ một nhóm phần tử đã hết hiệu lực ở đỉnh cấu trúc.

Trong các trường hợp này, một vòng lặp `while` có thể lấy nhiều phần tử trong một lần gọi. Nếu mỗi phần tử chỉ được thêm một lần và loại bỏ tối đa một lần, tổng số lần loại bỏ vẫn bị chặn bởi tổng số lần thêm.

## 14. Ví dụ: stack đơn điệu trong bài toán phần tử lớn hơn kế tiếp

Cho dãy `A`. Ta muốn tìm với mỗi vị trí `i` phần tử đầu tiên ở bên phải có giá trị lớn hơn `A[i]`. Một stack đơn điệu có thể lưu chỉ số của các phần tử chưa tìm được câu trả lời.

```text
NEXT-GREATER(A, n):
    S = empty stack
    answer = array[n]

    for i = 0 to n - 1:
        while not S.isEmpty() and A[S.top()] < A[i]:
            j = S.pop()
            answer[j] = A[i]

        S.push(i)

    while not S.isEmpty():
        j = S.pop()
        answer[j] = NONE

    return answer
```

Vòng `while` bên trong có thể pop nhiều chỉ số khi gặp một phần tử lớn. Một lần lặp ngoài không nhất thiết chỉ pop một phần tử; tuy nhiên:

- Mỗi chỉ số được push đúng một lần.
- Mỗi chỉ số bị pop tối đa một lần.
- Tổng số lần push là `n`.
- Tổng số lần pop trong cả hai vòng `while` không vượt quá `n`.

Vì vậy tổng số thao tác stack là `O(n)`, dù có những lượt `i` thực hiện nhiều lần pop. Cộng thêm một lần duyệt dãy và ghi kết quả, toàn thuật toán có thời gian `O(n)` và bộ nhớ phụ `O(n)`.

Ví dụ với:

```text
A = [2, 1, 3, 2, 4]
```

- Khi gặp `3`, stack pop các chỉ số của `1` và `2` nếu chúng còn ở đỉnh theo thứ tự phù hợp.
- Khi gặp `4`, stack có thể pop nhiều chỉ số còn lại.
- Cuối cùng, các chỉ số còn trong stack không có phần tử lớn hơn ở bên phải.

Đây là ứng dụng trực tiếp của việc đếm vòng đời phần tử: một chỉ số rời stack tối đa một lần, nên tổng số lần pop là tuyến tính.

## 15. Những lỗi thường gặp

- **Lấy worst-case của `multipop` làm chi phí của mọi lần gọi:** Một lần có thể tốn `Θ(n)`, nhưng không thể lấy lại cùng phần tử nhiều lần nếu không push lại.
- **Cộng `O(n)` cho mỗi multipop rồi nhân số lần gọi:** Cận đó bỏ qua việc kích thước stack giảm sau mỗi lần lấy.
- **Quên rằng multipop lấy tối đa `k` phần tử:** Số thực tế là `min(k,s)`.
- **Không tính trạng thái ban đầu:** Nếu stack có sẵn `s₀` phần tử, tổng số phần tử có thể bị lấy tăng thêm tối đa `s₀`.
- **Nhầm amortized với average-case:** Phân tích khấu hao không cần phân phối xác suất.
- **Cho rằng mọi thao tác riêng lẻ đều `O(1)` worst-case:** `multipop` vẫn có thể tốn `Θ(n)` trong một lần gọi.
- **Bỏ overhead mỗi lời gọi khi cần cận chặt theo số thao tác:** Có thể cộng thêm `O(m)` cho `m` lần gọi.
- **Dùng lập luận vòng đời cho cấu trúc có xóa/khôi phục tùy ý:** Phải kiểm tra mỗi phần tử có thể được thêm và lấy bao nhiêu lần theo đúng giao diện.
- **Quên chi phí của phần tử lớn:** Sao chép một đối tượng dài không nhất thiết là `Θ(1)`.
- **Không phân biệt số lần push với số lần pop thành công:** Phần tử còn lại ở stack cuối chuỗi đã được thêm nhưng chưa bị lấy.

## 16. Quy trình phân tích một cấu trúc có thao tác lấy nhiều phần tử

Khi gặp thao tác như `multipop`, `removeMany` hoặc một vòng `while` loại bỏ liên tiếp phần tử, hãy thực hiện:

1. Xác định trạng thái ban đầu và số phần tử có sẵn.
2. Mô tả số phần tử thực sự bị lấy trong một lần gọi, chẳng hạn `min(k,s)`.
3. Đếm số lần một phần tử có thể được thêm vào cấu trúc.
4. Đếm số lần một phần tử có thể bị loại bỏ trong toàn bộ vòng đời.
5. Chặn tổng số lần loại bỏ bằng tổng số lần thêm cộng kích thước ban đầu.
6. Cộng chi phí tạo, thêm, lấy và overhead của các lời gọi.
7. Tính tổng trên toàn chuỗi thao tác trước khi kết luận chi phí khấu hao.
8. Nếu dùng phương pháp kế toán hoặc thế năng, xác định tín dụng hoặc hàm thế năng không âm.
9. Phân biệt cận worst-case của một thao tác với cận amortized trên chuỗi.
10. Nêu giả định về chi phí thao tác trên phần tử và kích thước dữ liệu được lưu.

## 17. Kết luận

`multipop(k)` có thể lấy tối đa `k` phần tử và có chi phí worst-case `Θ(min(k,s))`, trong đó `s` là kích thước stack khi bắt đầu thao tác. Dù một lần gọi có thể lấy nhiều phần tử, mỗi phần tử chỉ được thêm một lần và bị lấy tối đa một lần trong vòng đời của nó. Với stack ban đầu rỗng, nếu có `P` lần push thì tổng số phần tử bị lấy không vượt quá `P`; cộng overhead của `m` lời gọi, tổng thời gian là `O(m)` và chi phí khấu hao mỗi thao tác là `O(1)`.

Phương pháp tổng hợp chứng minh bằng cách đếm số lần push và pop; phương pháp kế toán gắn một tín dụng với mỗi phần tử khi push; phương pháp thế năng chọn `Φ(S)=|S|` để bù chi phí lấy phần tử bằng mức giảm thế năng. Cả ba cách đều thể hiện cùng một nguyên tắc: phân tích vòng đời phần tử cho phép đánh giá đúng tổng công việc của chuỗi thao tác, thay vì nhân cận worst-case của một lần `multipop` cho mọi lần gọi.
