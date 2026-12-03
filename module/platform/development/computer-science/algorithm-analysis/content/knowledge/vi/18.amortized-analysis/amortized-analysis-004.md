# Bộ đếm nhị phân và tổng số lần lật bit

Một bộ đếm nhị phân tăng giá trị bằng cách cộng `1` vào biểu diễn nhị phân hiện tại. Phần lớn lần tăng chỉ lật một bit thấp nhất từ `0` thành `1`. Nhưng khi các bit thấp đều là `1`, phép tăng phải lật chúng về `0` rồi lật bit `0` đầu tiên tiếp theo thành `1`. Vì vậy, một lần tăng riêng lẻ có thể lật nhiều bit, thậm chí `Θ(log n)` bit khi bộ đếm gần một lũy thừa của hai.

Nếu chỉ nhìn trường hợp xấu nhất của một thao tác rồi nhân với số lần tăng, ta nhận được cận `O(n log n)`. Cận này đúng nhưng lỏng. Khi đếm tổng số lần lật của từng vị trí bit trong `n` lần tăng từ `0`, ta thấy bit thấp lật thường xuyên, còn bit cao lật ngày càng ít. Tổng số lần lật chính xác là `2n - s₂(n)`, trong đó `s₂(n)` là số bit `1` trong biểu diễn nhị phân của `n`. Do đó, `n` lần tăng chỉ tốn `Θ(n)` lần lật bit, tương ứng chi phí khấu hao `O(1)` cho mỗi lần tăng.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích chuỗi thao tác bằng ký pháp tiệm cận và phương pháp khấu hao. Bài học này dùng bộ đếm nhị phân để minh họa ba cách chứng minh cùng một cận: phân tích tổng hợp (aggregate), phương pháp ghi công (accounting) và phương pháp thế năng (potential). Qua đó, ta phân biệt chi phí worst-case của một thao tác với chi phí khấu hao trung bình trên cả chuỗi.

## 1. Cách bộ đếm nhị phân hoạt động

Ta biểu diễn bộ đếm bằng các bit, từ bit thấp nhất ở bên phải hoặc bên trái tùy quy ước. Trong bài này, để tiện mô tả, bit vị trí `0` là bit thấp nhất, có trọng số `2⁰`; bit vị trí `1` có trọng số `2¹`, v.v.

Để tăng bộ đếm thêm `1`:

1. Bắt đầu từ bit thấp nhất.
2. Nếu bit hiện tại là `1`, lật nó thành `0` và tiếp tục sang bit cao hơn (carry).
3. Gặp bit `0` đầu tiên thì lật thành `1` rồi dừng.

Ví dụ, tăng từ `0111` lên `1000` phải lật cả bốn bit:

```text
Trước:  0 1 1 1
Sau:    1 0 0 0
        ^ ^ ^ ^
        4 bit thay đổi
```

Trong khi đó, tăng từ `1000` lên `1001` chỉ lật một bit:

```text
Trước:  1 0 0 0
Sau:    1 0 0 1
              ^
        1 bit thay đổi
```

Số lần lật trong một thao tác phụ thuộc số bit `1` liên tiếp ở cuối biểu diễn trước khi tăng. Nếu có `r` bit `1` liên tiếp ở cuối, thao tác lật `r` bit đó về `0` và lật bit `0` kế tiếp thành `1`, tổng cộng `r+1` lần.

## 2. Cận worst-case của một lần tăng

Sau `n` lần tăng từ `0`, bộ đếm phải biểu diễn được giá trị `n`, nên cần `Θ(log n)` bit (với `n≥1`). Một lần tăng có thể gặp trường hợp tất cả các bit thấp đang là `1`, chẳng hạn:

\[
0111\ldots111\;\longrightarrow\;1000\ldots000
\]

Khi đó, số bit bị lật tỷ lệ với số bit của bộ đếm. Vì vậy, cận worst-case của một thao tác tăng là:

\[
T_{one}(n)=O(\log n)
\]

Cận này đạt được ở các thời điểm bộ đếm chuyển từ `2^k-1` sang `2^k`, khi có `k+1` bit thay đổi. Do đó, worst-case của một lần tăng là `Θ(log n)` nếu xét bộ đếm có đủ độ rộng cho các giá trị đến cỡ `n`.

Nếu có `n` lần tăng và ta nhân cận worst-case này với `n`, ta được:

\[
O(n\log n)
\]

Đây là một cận trên hợp lệ, nhưng nó giả định mọi lần tăng đều có thể lật số bit tối đa. Trên thực tế, các lần tăng đắt như vậy hiếm hơn nhiều so với các lần chỉ lật một bit. Phân tích khấu hao xét tổng chi phí của cả chuỗi để khai thác sự khác biệt này.

## 3. Phân tích tổng hợp: đếm số lần lật của từng bit

Xét `n` lần tăng bắt đầu từ bộ đếm `0`. Ta đếm riêng số lần mỗi bit vị trí `k` bị lật.

Bit `0` thay đổi ở mọi lần tăng: `0→1`, rồi `1→0`, luân phiên qua mỗi bước. Vì vậy, trong `n` lần tăng, bit `0` lật đúng `n` lần.

Bit `1` chỉ lật khi bit thấp hơn nó (bit `0`) đang là `1`, tức cứ hai lần tăng thì nó lật một lần. Số lần lật là `⌊n/2⌋`.

Tương tự, bit `2` lật mỗi bốn lần tăng, nên số lần lật là `⌊n/4⌋`. Tổng quát, bit vị trí `k` lật mỗi `2^k` lần tăng:

\[
F_k(n)=\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Do đó, tổng số lần lật của tất cả các bit là:

\[
F(n)=\sum_{k=0}^{\lfloor\log_2 n\rfloor}
      \left\lfloor\frac{n}{2^k}\right\rfloor
\]

Các số hạng tiếp theo bằng `0`, nên có thể kéo tổng đến vô hạn mà không đổi kết quả:

\[
F(n)=\sum_{k=0}^{\infty}\left\lfloor\frac{n}{2^k}\right\rfloor
\]

Bỏ phần lấy sàn để lấy cận trên:

\[
F(n)\leq n+\frac n2+\frac n4+\cdots=2n
\]

Đây là cấp số nhân có công bội `1/2`. Mặt khác, bit thấp nhất lật đúng `n` lần, nên `F(n)≥n`. Kết hợp hai cận:

\[
n\leq F(n)\leq 2n
\quad\Longrightarrow\quad
F(n)=\Theta(n)
\]

Vì vậy, tổng chi phí của `n` lần tăng là tuyến tính và chi phí trung bình trên mỗi lần tăng trong chuỗi là hằng số.

## 4. Công thức chính xác: 2n trừ số bit 1 của n

Có thể rút gọn tổng số lần lật thành một biểu thức chính xác. Gọi `s₂(n)` là số bit `1` trong biểu diễn nhị phân của `n` (popcount). Khi đó:

\[
\boxed{F(n)=2n-s_2(n)}
\]

Để thấy công thức này, viết biểu diễn nhị phân của `n`:

\[
n=\sum_{j=0}^{q}b_j2^j,\qquad b_j\in\{0,1\}
\]

Ta có:

\[
\begin{aligned}
F(n)
&=\sum_{k\geq0}\left\lfloor\frac{n}{2^k}\right\rfloor\\
&=\sum_{k\geq0}\sum_{j\geq k}b_j2^{j-k}\\
&=\sum_{j\geq0}b_j\sum_{k=0}^{j}2^{j-k}\\
&=\sum_{j\geq0}b_j(2^{j+1}-1)\\
&=2\sum_{j\geq0}b_j2^j-\sum_{j\geq0}b_j\\
&=2n-s_2(n)
\end{aligned}
\]

Vì `1≤s₂(n)≤⌊log₂ n⌋+1` với `n≥1`, công thức cũng cho thấy trực tiếp `F(n)=Θ(n)`.

## 5. Ví dụ đếm từng bit với 13 lần tăng

Ta thực hiện 13 lần tăng từ `0` đến `13`. Biểu diễn nhị phân cuối là:

```text
13 = 1101₂
```

Số lần lật theo từng vị trí bit:

| Vị trí bit `k` | Chu kỳ lật | Số lần lật `⌊13/2^k⌋` |
|---:|---:|---:|
| 0 | Mỗi lần tăng | 13 |
| 1 | Mỗi 2 lần tăng | 6 |
| 2 | Mỗi 4 lần tăng | 3 |
| 3 | Mỗi 8 lần tăng | 1 |
| **Tổng** | | **23** |

Kiểm tra bằng công thức chính xác:

\[
F(13)=2\cdot13-s_2(1101_2)=26-3=23
\]

Trung bình có `23/13`, nhỏ hơn `2` lần lật trên mỗi lần tăng. Dù một lần tăng có thể lật bốn bit trong ví dụ này, toàn bộ 13 lần tăng chỉ tạo ra 23 lần lật, thấp hơn nhiều so với cận thô `13 × 4`.

## 6. Phương pháp ghi công: mỗi lần tăng trả trước hai đơn vị

Phân tích tổng hợp đếm trực tiếp toàn bộ số lần lật. Phương pháp ghi công (accounting method) đưa ra một cách nhìn khác: mỗi thao tác được thu một khoản phí khấu hao, có thể lớn hơn chi phí thực tế của nó. Phần dư được giữ làm tín dụng để trả cho các thao tác đắt hơn về sau.

Với mỗi lần tăng, ta thu `2` đơn vị tín dụng:

- Một đơn vị trả cho lần lật bit `0` đầu tiên từ `0` thành `1` trong thao tác hiện tại.
- Một đơn vị còn lại được đặt làm tín dụng trên bit vừa chuyển thành `1`.

Khi một bit `1` bị lật về `0` ở lần tăng sau, ta dùng tín dụng đã đặt trên bit đó để trả cho lần lật. Mỗi bit được chuyển thành `1` sẽ nhận đúng một tín dụng và bit đó chỉ cần khoản tín dụng này khi nó chuyển về `0`.

Do mỗi lần tăng thu `2` đơn vị, sau `n` lần tăng tổng khoản phí thu là `2n`. Tín dụng luôn không âm và đủ trả cho mọi lần lật, nên tổng chi phí thực tế không vượt quá `2n`:

\[
F(n)\leq2n
\]

Do đó, chi phí khấu hao của mỗi lần tăng là `O(1)`. Phương pháp ghi công làm rõ lý do các lần tăng rẻ có thể tích lũy tín dụng để trả cho lần tăng có nhiều bit lật.

## 7. Phương pháp thế năng: chọn số bit 1 làm thế năng

Phương pháp thế năng (potential method) mô hình hóa tín dụng bằng một hàm thế năng của trạng thái cấu trúc dữ liệu. Với bộ đếm nhị phân, chọn:

\[
\Phi(D)=\text{số bit 1 trong bộ đếm }D
\]

Thế năng luôn không âm. Nó tăng khi một bit `0` được bật thành `1`, và giảm khi các bit `1` bị tắt trong quá trình truyền carry.

Giả sử một lần tăng gặp `r` bit `1` liên tiếp ở cuối:

- Chi phí thực tế là `c=r+1` lần lật.
- `r` bit `1` trở thành `0`, làm thế năng giảm `r`.
- Một bit `0` trở thành `1`, làm thế năng tăng `1`.

Do đó, độ thay đổi thế năng là:

\[
\Delta\Phi=1-r
\]

Chi phí khấu hao của thao tác:

\[
\hat c=c+\Delta\Phi
       =(r+1)+(1-r)=2
\]

Mỗi lần tăng có chi phí khấu hao đúng bằng `2`, không phụ thuộc số bit `1` liên tiếp mà thao tác phải lật.

Với `n` thao tác, tổng chi phí thực tế `C` và tổng chi phí khấu hao `\hat C` liên hệ:

\[
\hat C=C+\Phi(D_n)-\Phi(D_0)
\]

Suy ra:

\[
C=\hat C+\Phi(D_0)-\Phi(D_n)
\]

Nếu bắt đầu từ `0`, `Φ(D₀)=0`; vì `Φ(D_n)≥0` và `\hat C=2n`, ta có:

\[
C\leq2n
\]

Đây chính là cận tổng hợp đã tìm được. Thế năng đóng vai trò tín dụng: những lần tăng chỉ bật một bit làm thế năng tăng, tạo khoản dự trữ; lần tăng có nhiều carry làm thế năng giảm và dùng khoản dự trữ đó.

## 8. Mã giả và cách đếm chi phí

Một bộ đếm có thể được cài đặt bằng mảng bit theo thứ tự từ bit thấp nhất:

```python
def increment(bits):
    flips = 0
    i = 0

    while bits[i] == 1:
        bits[i] = 0
        flips += 1
        i += 1

    bits[i] = 1
    flips += 1
    return flips
```

Mã giả giả định `bits` có đủ chỗ cho giá trị sau khi tăng. Nếu dùng mảng có độ rộng cố định, cần xử lý trường hợp tràn riêng; nếu dùng biểu diễn mở rộng, có thể thêm bit cao khi cần.

Một phiên bản kiểm tra tổng số lần lật cho `n` lần tăng:

```python
def count_flips(n):
    width = max(1, n.bit_length())
    bits = [0] * width
    total = 0

    for _ in range(n):
        i = 0
        while i < width and bits[i] == 1:
            bits[i] = 0
            total += 1
            i += 1

        if i == width:
            raise OverflowError("counter width is too small")

        bits[i] = 1
        total += 1

    return total
```

Với `width = n.bit_length()`, bộ đếm đủ chỗ biểu diễn mọi giá trị từ `0` đến `n`, nên không tràn trong `n` lần tăng bắt đầu từ `0`. Tổng số lần lật mà mã đếm được bằng `2n-s₂(n)` với `n≥0` (quy ước `s₂(0)=0`).

Trong phân tích thuật toán, ta thường xem mỗi lần ghi một bit là một thao tác đơn vị. Nếu bộ đếm được đóng gói trong một từ máy có kích thước cố định và CPU cung cấp phép tăng nguyên thủy, mô hình máy có thể xem một lệnh tăng là `O(1)`. Bài học này dùng mô hình bit để phân tích chi phí cập nhật từng bit và minh họa phân tích khấu hao.

## 9. Khấu hao không phải kỳ vọng

Kết luận “mỗi lần tăng có chi phí khấu hao `O(1)`” không có nghĩa mỗi lần tăng thực tế chỉ lật `O(1)` bit. Một lần tăng tại thời điểm bộ đếm chuyển từ `2^k-1` sang `2^k` vẫn lật `k+1` bit, tức `Θ(log n)` bit khi xét các giá trị đến cỡ `n`.

Khấu hao là bảo đảm về tổng chi phí của mọi chuỗi thao tác hợp lệ. Nó không cần giả định xác suất hoặc phân phối đầu vào. Ngược lại, chi phí kỳ vọng lấy trung bình theo một nguồn ngẫu nhiên được nêu rõ, chẳng hạn các lựa chọn ngẫu nhiên của thuật toán.

| Khái niệm | Ý nghĩa với bộ đếm nhị phân |
|---|---|
| Worst-case một thao tác | Có thể lật `Θ(log n)` bit |
| Tổng chi phí `n` lần tăng | `Θ(n)` lần lật bit |
| Chi phí khấu hao mỗi lần tăng | `O(1)` trên mọi chuỗi tăng từ trạng thái ban đầu đã xác định |
| Chi phí kỳ vọng | Không cần dùng để chứng minh kết quả này vì thao tác tăng là tất định |

Nếu chỉ lấy tổng `Θ(n)` chia cho `n`, ta có trung bình thực nghiệm trên chuỗi cụ thể. Phân tích khấu hao mạnh hơn ở chỗ chứng minh cận tổng cho toàn bộ chuỗi, không dựa vào việc các thao tác được lấy ngẫu nhiên.

## 10. Điều kiện và biến thể cần lưu ý

### Trạng thái bắt đầu

Các công thức chính xác ở trên giả sử bộ đếm bắt đầu từ `0`. Nếu bắt đầu từ một giá trị `x` khác, số bit `1` ban đầu có thể tạo ra tín dụng hoặc thế năng ban đầu. Với phương pháp thế năng:

\[
C\leq\hat C+\Phi(D_0)
\]

vì thế năng cuối không âm. Cận tổng khi đó cần cộng thêm thế năng ban đầu.

### Độ rộng cố định và tràn số

Nếu bộ đếm chỉ có `w` bit và thực hiện phép tăng modulo `2^w`, bit cao hơn không tồn tại. Khi tăng từ `2^w-1` về `0`, cả `w` bit đều lật từ `1` về `0`, nhưng không có bit thứ `w` để bật lên. Tổng số lần lật trong `n` thao tác khi đó là:

\[
F_w(n)=\sum_{k=0}^{w-1}\left\lfloor\frac{n}{2^k}\right\rfloor
\]

miễn là mỗi phép tăng được hiểu là phép cộng modulo `2^w`. Công thức `2n-s₂(n)` cho bộ đếm không giới hạn hoặc bộ đếm có đủ bit để biểu diễn mọi giá trị từ `0` đến `n` mà không tràn.

### Các thao tác khác ngoài INCREMENT

Nếu chuỗi còn có thao tác đặt lại bộ đếm về `0`, xóa bit hoặc thay đổi giá trị tùy ý, chứng minh trên không tự động áp dụng. Các thao tác đó có thể tiêu thụ hoặc làm mất thế năng; cần đưa chúng vào mô hình chi phí và chứng minh lại cận cho chuỗi thao tác được phép.

## 11. Khi nào dùng từng phương pháp khấu hao?

Ba phương pháp thường cho cùng một kết luận nhưng giúp nhìn bài toán từ các góc độ khác nhau:

| Phương pháp | Cách làm | Phù hợp khi |
|---|---|---|
| Tổng hợp (aggregate) | Tính trực tiếp tổng chi phí của `n` thao tác | Có thể đếm số lần mỗi thành phần được thực hiện, như từng bit lật |
| Ghi công (accounting) | Thu phí khấu hao và giữ tín dụng cho thao tác tương lai | Có thể chỉ rõ khoản dự trữ được gắn với đối tượng hoặc trạng thái |
| Thế năng (potential) | Định nghĩa `Φ` và tính `ĉ=c+ΔΦ` | Có đại lượng trạng thái phản ánh công việc đã tích lũy hoặc phần cấu trúc đã được cải thiện |

Với bộ đếm nhị phân:

- Phân tích tổng hợp cho công thức chính xác `2n-s₂(n)`.
- Ghi công giải thích mỗi bit `1` đang giữ một tín dụng để trả cho lần lật về `0`.
- Thế năng chọn số bit `1` và cho chi phí khấu hao đúng bằng `2` mỗi lần tăng.

## 12. Những lỗi thường gặp

- **Nhân worst-case của một lần tăng với `n`:** tạo cận `O(n log n)` lỏng vì không phải thao tác nào cũng lật nhiều bit.
- **Cho rằng mỗi lần tăng đều có chi phí hằng số:** có những lần tăng lật `Θ(log n)` bit.
- **Gọi chi phí khấu hao là expected:** chứng minh khấu hao không dựa trên xác suất.
- **Đếm số lần bit được bật nhưng quên số lần bị tắt:** mỗi lần lật gồm cả chuyển `0→1` và `1→0`.
- **Bỏ qua bit cao:** bit cao lật ít lần nhưng vẫn phải được tính; tổng của chúng tạo thành cấp số nhân giảm.
- **Dùng thế năng âm:** thế năng chuẩn cần không âm hoặc phải xử lý cận dưới của nó trong chứng minh tổng.
- **Không tính thế năng ban đầu:** nếu trạng thái ban đầu không phải `0`, cần cộng phần thế năng ban đầu vào cận tổng.
- **Bỏ qua tràn số:** công thức bộ đếm đủ rộng khác với bộ đếm modulo có độ rộng cố định.
- **Nhầm tổng cấp phát với số thao tác:** trong mô hình bit, ta đang đếm số lần lật bit; mô hình phần cứng có thể có đơn vị chi phí khác.

Bộ đếm nhị phân cho thấy một thao tác riêng lẻ có thể đắt nhưng cả chuỗi vẫn rẻ. Mỗi lần tăng có worst-case `Θ(log n)` lần lật, song bit thấp lật thường xuyên và bit cao lật thưa dần. Tổng hợp cho `2n-s₂(n)=Θ(n)` lần lật sau `n` lần tăng; ghi công và thế năng đều chứng minh cận trên `2n`. Vì thế, chi phí khấu hao của thao tác tăng là `O(1)`, dù không phải mọi thao tác riêng lẻ đều có chi phí hằng số.
