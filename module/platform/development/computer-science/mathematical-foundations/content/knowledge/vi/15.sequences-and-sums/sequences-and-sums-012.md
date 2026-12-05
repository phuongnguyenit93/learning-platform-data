# Kiểm tra công thức bằng trường hợp biên và quy nạp

Trong chương **Dãy và tổng**, bài học này hướng dẫn cách kiểm tra một công thức dự đoán cho dãy số hoặc tổng hữu hạn. Trước hết, ta xác định chính xác miền chỉ số, quy ước đánh số và các trường hợp biên như chỉ số đầu tiên hoặc tổng rỗng. Sau đó, ta dùng quy nạp toán học để chứng minh công thức đúng với mọi chỉ số thuộc miền đã nêu. Kiểm tra trường hợp biên giúp phát hiện lỗi sớm; quy nạp cung cấp lập luận tổng quát.

Bài học thuộc mô-đun `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`. Mô-đun xây nền tảng toán học cho khoa học máy tính qua logic, tập hợp, quan hệ, hàm, chứng minh, quy nạp và toán rời rạc; đồng thời rèn khả năng lập luận về tính đúng đắn, phân tích tăng trưởng thuật toán và mô hình hóa vấn đề bằng ký hiệu, cấu trúc toán học. Việc kiểm tra công thức dãy và tổng bằng trường hợp biên cùng quy nạp giúp xác nhận công thức đóng, phân tích thuật toán lặp và chứng minh các bất biến theo kích thước đầu vào.

Sau bài học, người học có thể:

- Xác định miền chỉ số và quy ước đánh số trước khi kiểm tra một công thức.
- Kiểm tra các trường hợp biên như `n=0`, `n=1`, chỉ số bắt đầu và tổng rỗng.
- Phân biệt kiểm tra bằng ví dụ với chứng minh cho mọi chỉ số.
- Viết mệnh đề quy nạp phù hợp với công thức dãy hoặc tổng.
- Chứng minh công thức bằng bước cơ sở và bước quy nạp.
- Dùng giả thiết quy nạp để chuyển từ `n` sang `n+1`.
- Kiểm tra công thức của dãy xác định bằng truy hồi và tổng có cận phụ thuộc vào `n`.
- Phát hiện lỗi do lệch chỉ số, thiếu trường hợp đặc biệt hoặc dùng công thức ngoài miền xác định.

## 1. Vì sao cần kiểm tra trường hợp biên?

Một công thức thường được suy ra từ vài giá trị đầu tiên, từ quan sát một mẫu số hoặc từ việc biến đổi một biểu thức. Trước khi chứng minh, hãy thử các đầu vào nhỏ nhất và những giá trị đặc biệt mà định nghĩa cho phép.

Với một dãy `a₀,a₁,a₂,...`, các giá trị đầu thường là `a₀`, `a₁`, `a₂`. Nếu dãy được đánh số từ 1 thì các giá trị đầu là `a₁`, `a₂`, `a₃`. Hai quy ước này không thể tự ý thay thế cho nhau.

Với tổng:

\[
S_n=\sum_{k=1}^{n}a_k,
\]

ta cần xác định `n` có được phép bằng 0 không. Theo quy ước tổng rỗng, nếu cận trên nhỏ hơn cận dưới thì tổng bằng 0. Vì vậy:

\[
S_0=\sum_{k=1}^{0}a_k=0.
\]

Đây thường là trường hợp biên quan trọng để kiểm tra công thức đóng.

Một công thức có thể đúng với các giá trị đầu nhưng sai về sau. Chẳng hạn, hai biểu thức:

\[
F(n)=\frac{n(n+1)}2
\]

và

\[
G(n)=\frac{n(n+1)}2+
\frac{n(n-1)(n-2)}6
\]

cho cùng kết quả tại `n=0`, `n=1`, `n=2`, nhưng khác nhau tại `n=3`. Do đó kiểm tra một số hữu hạn ví dụ chỉ giúp tìm lỗi, không chứng minh công thức đúng với mọi `n`.

## 2. Xác định rõ mệnh đề cần chứng minh

Trước khi thay số hoặc viết quy nạp, hãy chuyển công thức thành một mệnh đề có miền xác định rõ ràng.

Ví dụ, phát biểu:

\[
1+2+\cdots+n=\frac{n(n+1)}2
\]

chưa nói rõ `n` thuộc tập nào và có bắt đầu từ 0 hay không. Ta có thể viết chính xác:

\[
P(n):\quad
\sum_{k=1}^{n}k=\frac{n(n+1)}2,
\qquad n\in\mathbb N_0.
\]

Ở đây `ℕ₀={0,1,2,...}` và tổng khi `n=0` được hiểu là tổng rỗng bằng 0.

Nếu bài toán chỉ định `n≥1`, bước cơ sở phải bắt đầu tại `n=1`. Nếu miền là `n≥0`, bước cơ sở phải kiểm tra `n=0`. Không thể chứng minh cho một miền bằng cách bắt đầu ở một chỉ số khác mà không có lập luận bổ sung.

Với công thức có tham số, cần ghi cả điều kiện của tham số. Ví dụ:

\[
1+r+r^2+\cdots+r^{n-1}
=\frac{r^n-1}{r-1}
\]

chỉ dùng dạng phân thức khi `r≠1`. Trường hợp `r=1` phải được xử lý riêng vì mẫu số bằng 0.

## 3. Quy nạp toán học: cấu trúc chứng minh

Giả sử cần chứng minh mệnh đề `P(n)` đúng với mọi số nguyên `n≥n₀`. Nguyên lý quy nạp toán học gồm hai phần:

1. **Bước cơ sở:** chứng minh `P(n₀)` đúng.
2. **Bước quy nạp:** lấy một số nguyên tùy ý `k≥n₀`, giả sử `P(k)` đúng và chứng minh `P(k+1)` đúng.

Khi cả hai phần đều hoàn tất, ta kết luận `P(n)` đúng với mọi `n≥n₀`.

Sơ đồ lập luận:

```mermaid
flowchart TD
    A[Chọn chỉ số bắt đầu n₀] --> B[Chứng minh P(n₀)]
    B --> C{Bước cơ sở đúng?}
    C -- Không --> D[Kiểm tra lại công thức hoặc miền chỉ số]
    C -- Có --> E[Giả sử P(k) đúng với k tùy ý]
    E --> F[Chứng minh P(k+1)]
    F --> G{Bước quy nạp đúng?}
    G -- Không --> H[Tìm liên hệ giữa trường hợp k và k+1]
    G -- Có --> I[Kết luận P(n) đúng với mọi n ≥ n₀]
```

Điểm quan trọng là trong bước quy nạp, `k` phải là một chỉ số tùy ý trong miền, không phải chỉ một giá trị cụ thể. Ta được phép dùng giả thiết `P(k)`, nhưng không được giả sử sẵn điều cần chứng minh `P(k+1)`.

## 4. Kiểm tra trường hợp biên trước khi quy nạp

Với một công thức dãy hoặc tổng, có thể dùng danh sách kiểm tra sau:

| Trường hợp | Câu hỏi cần kiểm tra |
|---|---|
| Chỉ số đầu tiên | Công thức có khớp với giá trị ban đầu của dãy không? |
| `n=0` | Miền có cho phép 0 không? Nếu là tổng, tổng rỗng được xử lý thế nào? |
| `n=1` | Cận tổng có bao gồm số hạng đầu tiên đúng một lần không? |
| Chỉ số bắt đầu khác 0 | Công thức có bị lệch một đơn vị do dùng `a₀` thay cho `a₁` không? |
| Tham số đặc biệt | Có trường hợp làm mẫu số bằng 0 hoặc thay đổi định nghĩa không? |
| Cận tổng | Cận trên là `n`, `n−1` hay một biểu thức khác? |
| Giá trị âm | Miền có bao gồm số nguyên âm không, và công thức có được chứng minh trên miền đó không? |

Không phải công thức nào cũng cần kiểm tra mọi hàng trong bảng. Mục tiêu là xác định các trường hợp mà định nghĩa, biểu thức hoặc cách lập luận có thể thay đổi.

## 5. Ví dụ 1: chứng minh tổng các số tự nhiên đầu tiên

Ta cần chứng minh:

\[
\boxed{1+2+\cdots+n=\frac{n(n+1)}2}
\]

với mọi `n≥0`, trong đó tổng rỗng bằng 0.

Đặt:

\[
P(n):\quad\sum_{k=1}^{n}k=\frac{n(n+1)}2.
\]

### Bước cơ sở

Với `n=0`:

\[
\sum_{k=1}^{0}k=0
\]

và:

\[
\frac{0(0+1)}2=0.
\]

Hai vế bằng nhau, nên `P(0)` đúng.

### Bước quy nạp

Giả sử `P(k)` đúng với một `k≥0`, tức:

\[
\sum_{i=1}^{k}i=\frac{k(k+1)}2.
\]

Ta cần chứng minh:

\[
\sum_{i=1}^{k+1}i
=\frac{(k+1)(k+2)}2.
\]

Tách số hạng cuối:

\[
\begin{aligned}
\sum_{i=1}^{k+1}i
&=\left(\sum_{i=1}^{k}i\right)+(k+1)\\
&=\frac{k(k+1)}2+(k+1)\\
&=\frac{k(k+1)+2(k+1)}2\\
&=\frac{(k+1)(k+2)}2.
\end{aligned}
\]

Đây chính là công thức cần chứng minh ở `k+1`. Theo nguyên lý quy nạp, công thức đúng với mọi `n≥0`.

### Kiểm tra vài giá trị đầu

| `n` | Tổng trực tiếp | `n(n+1)/2` |
|---:|---:|---:|
| 0 | 0 | 0 |
| 1 | 1 | 1 |
| 2 | 1+2=3 | 3 |
| 3 | 1+2+3=6 | 6 |
| 4 | 1+2+3+4=10 | 10 |

Bảng giúp kiểm tra phép tính và cách đánh chỉ số. Chứng minh quy nạp mới bảo đảm kết quả đúng với mọi chỉ số trong miền.

## 6. Ví dụ 2: tổng các số lẻ đầu tiên

Ta dự đoán:

\[
1+3+5+\cdots+(2n-1)=n^2.
\]

Phát biểu chính xác:

\[
P(n):\quad\sum_{k=1}^{n}(2k-1)=n^2,
\qquad n\ge0.
\]

### Bước cơ sở

Với `n=0`, tổng rỗng bằng 0 và `0²=0`, nên `P(0)` đúng.

### Bước quy nạp

Giả sử:

\[
\sum_{k=1}^{m}(2k-1)=m^2.
\]

Khi thêm số lẻ tiếp theo `2(m+1)-1=2m+1`, ta có:

\[
\begin{aligned}
\sum_{k=1}^{m+1}(2k-1)
&=\sum_{k=1}^{m}(2k-1)+(2m+1)\\
&=m^2+2m+1\\
&=(m+1)^2.
\end{aligned}
\]

Vậy `P(m+1)` đúng. Suy ra:

\[
\boxed{\sum_{k=1}^{n}(2k-1)=n^2\quad\text{với mọi }n\ge0.}
\]

Ví dụ này cho thấy cấu trúc thường gặp khi chứng minh công thức tổng: tổng tại `n+1` bằng tổng tại `n` cộng thêm số hạng mới.

## 7. Ví dụ 3: tổng cấp số nhân và trường hợp đặc biệt

Với `r` là số thực và `n≥1`, công thức tổng cấp số nhân là:

\[
1+r+r^2+\cdots+r^{n-1}
=\frac{r^n-1}{r-1},\qquad r\ne1.
\]

Ta cần kiểm tra điều kiện `r≠1` trước khi dùng công thức. Nếu `r=1`, vế trái bằng `n`, còn vế phải không xác định do chia cho 0. Công thức đầy đủ phải tách hai trường hợp:

\[
\sum_{k=0}^{n-1}r^k=
\begin{cases}
n,&r=1,\\
\dfrac{r^n-1}{r-1},&r\ne1.
\end{cases}
\]

### Chứng minh trường hợp `r≠1`

Đặt:

\[
P(n):\quad\sum_{k=0}^{n-1}r^k=\frac{r^n-1}{r-1}.
\]

**Cơ sở `n=1`:**

\[
\sum_{k=0}^{0}r^k=1
\]

và:

\[
\frac{r^1-1}{r-1}=1.
\]

**Bước quy nạp:** giả sử công thức đúng với `n`:

\[
\sum_{k=0}^{n-1}r^k=\frac{r^n-1}{r-1}.
\]

Khi đó:

\[
\begin{aligned}
\sum_{k=0}^{n}r^k
&=\sum_{k=0}^{n-1}r^k+r^n\\
&=\frac{r^n-1}{r-1}+r^n\\
&=\frac{r^n-1+r^n(r-1)}{r-1}\\
&=\frac{r^{n+1}-1}{r-1}.
\end{aligned}
\]

Vậy công thức đúng với `n+1`; theo quy nạp, nó đúng với mọi `n≥1` khi `r≠1`.

Với `r=1`, tổng có đúng `n` số hạng đều bằng 1 nên bằng `n`. Trường hợp này được xác nhận trực tiếp hoặc chứng minh bằng quy nạp riêng.

## 8. Công thức dãy xác định bằng truy hồi

Một dãy có thể được cho bởi giá trị ban đầu và quy tắc tạo phần tử kế tiếp. Chẳng hạn:

\[
a_0=2,\qquad a_{n+1}=a_n+3.
\]

Ta dự đoán công thức đóng:

\[
a_n=2+3n.
\]

Đặt `P(n): aₙ=2+3n`.

**Cơ sở:** với `n=0`, `a₀=2=2+3·0`.

**Bước quy nạp:** giả sử `aₖ=2+3k`. Theo quy tắc truy hồi:

\[
\begin{aligned}
a_{k+1}
&=a_k+3\\
&=(2+3k)+3\\
&=2+3(k+1).
\end{aligned}
\]

Vậy công thức đóng đúng với mọi `n≥0`.

Khi chứng minh công thức cho dãy truy hồi, cần dùng đúng quy tắc tạo phần tử kế tiếp và đúng giá trị ban đầu. Nếu truy hồi phụ thuộc vào hai phần tử trước đó, như dãy Fibonacci, bước cơ sở thường phải kiểm tra hai giá trị đầu và bước quy nạp phải sử dụng đủ các giả thiết cần thiết.

## 9. Khi nào cần quy nạp mạnh?

Quy nạp thông thường giả sử `P(k)` để chứng minh `P(k+1)`. Trong một số truy hồi, phần tử tiếp theo phụ thuộc vào nhiều phần tử trước, hoặc cần dùng một trường hợp nhỏ hơn `k` không nhất thiết là `k`.

**Quy nạp mạnh** cho phép giả sử:

\[
P(n_0),P(n_0+1),\ldots,P(k)
\]

đều đúng, rồi chứng minh `P(k+1)`.

Ví dụ, dãy Fibonacci được định nghĩa:

\[
F_0=0,\qquad F_1=1,
\]

\[
F_{n+2}=F_{n+1}+F_n.
\]

Để chứng minh một công thức cho `Fₙ`, cần xử lý cả hai giá trị ban đầu `F₀`, `F₁`. Bước quy nạp có thể dùng hai giả thiết liên tiếp `P(k)` và `P(k+1)` để chứng minh `P(k+2)`. Đây là dạng quy nạp hai bước; cũng có thể diễn đạt bằng quy nạp mạnh.

Không nên chỉ kiểm tra `P(0)` rồi chuyển thẳng sang `P(1)` nếu định nghĩa truy hồi cần hai giá trị trước đó. Số lượng trường hợp cơ sở phải phù hợp với cách xác định dãy.

## 10. Tổng có cận dưới khác 1

Một lỗi phổ biến là thay đổi cận dưới của tổng nhưng vẫn giữ công thức dành cho tổng bắt đầu từ 1.

Ví dụ:

\[
\sum_{k=0}^{n}k
=\sum_{k=1}^{n}k
=\frac{n(n+1)}2,
\]

vì số hạng đầu `k=0` bằng 0.

Nhưng với tổng các bình phương:

\[
\sum_{k=0}^{n}k^2
=\sum_{k=1}^{n}k^2,
\]

cũng bằng công thức:

\[
\frac{n(n+1)(2n+1)}6,
\]

do số hạng `0²` bằng 0. Nếu cận dưới là 2, ta phải trừ các số hạng bị bỏ đi:

\[
\sum_{k=2}^{n}k^2
=\frac{n(n+1)(2n+1)}6-1.
\]

Ở đây `n≥2`; miền chỉ số này bảo đảm tổng có ít nhất một số hạng và công thức được dùng đúng phạm vi.

Việc kiểm tra `n` nhỏ nhất hợp lệ thường phát hiện ngay sai lệch do cận tổng.

## 11. Cách kiểm tra một công thức tổng theo cấu trúc `Sₙ₊₁=Sₙ+aₙ₊₁`

Với tổng:

\[
S_n=\sum_{k=m}^{n}a_k,
\]

nếu `n≥m`, ta có quan hệ:

\[
S_{n+1}=S_n+a_{n+1}.
\]

Đây là cầu nối trực tiếp giữa bước quy nạp và định nghĩa tổng. Nếu công thức dự đoán là `Sₙ=F(n)`, ta cần kiểm tra:

1. `F(m−1)` có bằng 0 nếu cho phép tổng rỗng trước số hạng đầu không?
2. Công thức có đúng tại chỉ số cơ sở đầu tiên không?
3. Có đẳng thức `F(n+1)=F(n)+aₙ₊₁` không?

Nếu ba điều kiện này được chứng minh, công thức tổng được xác nhận cho toàn bộ miền chỉ số tương ứng.

### Ví dụ cấu trúc

Giả sử dự đoán:

\[
S_n=\sum_{k=1}^{n}a_k=F(n).
\]

Ta tính:

\[
S_{n+1}=S_n+a_{n+1}=F(n)+a_{n+1}.
\]

Nếu biến đổi được vế phải thành `F(n+1)`, bước quy nạp hoàn tất. Cách làm này thường ngắn hơn việc biến đổi toàn bộ tổng từ đầu ở mỗi bước.

## 12. Trường hợp biên và điều kiện xác định của biểu thức

Không phải mọi công thức đều được xác định với mọi số nguyên. Trước khi chứng minh, hãy kiểm tra các phép toán xuất hiện trong biểu thức.

- Mẫu số phải khác 0.
- Căn bậc hai trong số thực yêu cầu biểu thức dưới căn không âm.
- Logarit thực yêu cầu đối số dương và cơ số hợp lệ.
- Giai thừa `n!` theo định nghĩa thông thường yêu cầu `n` là số nguyên không âm.
- Số mũ âm có thể yêu cầu cơ số khác 0.
- Tổng rỗng phải được quy ước rõ ràng nếu miền chỉ số có thể làm cận trên nhỏ hơn cận dưới.

Ví dụ, biểu thức:

\[
\frac{n^2-1}{n-1}
\]

không xác định tại `n=1`, dù có thể rút gọn thành `n+1` khi `n≠1`. Nếu công thức dự đoán cần đúng tại `n=1`, không thể dùng phép rút gọn để bỏ qua điểm bị loại khỏi miền xác định. Cần quay lại biểu thức gốc hoặc định nghĩa riêng giá trị tại điểm đó.

## 13. Kiểm tra bằng tính toán và giới hạn của việc thử nghiệm

Với một công thức phức tạp, có thể viết chương trình tính trực tiếp một số giá trị đầu để so sánh hai vế. Cách này hữu ích để:

- Phát hiện lỗi đánh chỉ số.
- Phát hiện thiếu trường hợp `n=0` hoặc `n=1`.
- Kiểm tra phép biến đổi đại số và kết quả tính toán.
- Tìm phản ví dụ cho một công thức sai.

Ví dụ mã giả:

```text
for n from 0 to N:
    direct = compute_sum_from_definition(n)
    predicted = formula(n)
    assert direct == predicted
```

Nếu chương trình tìm được một `n` làm hai vế khác nhau, công thức đã bị bác bỏ. Nhưng nếu mọi giá trị thử đều bằng nhau, kết luận chỉ đúng trong phạm vi các giá trị đã kiểm tra. Không có `N` hữu hạn cố định nào thay thế được chứng minh quy nạp cho một miền vô hạn.

Với số nguyên lớn hoặc phép tính dấu phẩy động, cần lưu ý tràn số và sai số làm tròn. Một kiểm tra máy tính có thể báo hai kết quả khác nhau do sai số biểu diễn, hoặc báo bằng nhau do độ chính xác hạn chế; vì vậy kết quả thử nghiệm không thay thế lập luận đại số chính xác.

## 14. Các lỗi thường gặp khi chứng minh bằng quy nạp

| Lỗi | Vì sao sai hoặc chưa đủ? | Cách khắc phục |
|---|---|---|
| Không ghi miền của `n` | Không biết cần chứng minh từ chỉ số nào | Nêu rõ `n≥n₀` hoặc `n∈ℕ₀` |
| Chọn sai bước cơ sở | Công thức có thể không đúng tại chỉ số bắt đầu | Kiểm tra định nghĩa và giá trị đầu tiên hợp lệ |
| Chỉ thử vài giá trị rồi kết luận | Ví dụ hữu hạn không bao phủ miền vô hạn | Dùng bước quy nạp để chứng minh tổng quát |
| Giả sử luôn điều cần chứng minh | Bước quy nạp trở thành lập luận vòng tròn | Chỉ giả sử `P(k)`, sau đó suy ra `P(k+1)` |
| Không dùng giả thiết quy nạp | Không tạo được liên hệ giữa trường hợp `k` và `k+1` | Tách số hạng mới hoặc dùng truy hồi để đưa `P(k)` vào |
| Quên số hạng mới của tổng | Công thức tại `n+1` bị thiếu `aₙ₊₁` | Viết `Sₙ₊₁=Sₙ+aₙ₊₁` trước khi biến đổi |
| Dùng một cơ sở cho truy hồi nhiều bước | Chưa đủ dữ liệu ban đầu để bắt đầu quy nạp | Kiểm tra đủ số trường hợp cơ sở theo truy hồi |
| Bỏ qua tham số đặc biệt | Công thức có thể chứa mẫu bằng 0 hoặc biểu thức không xác định | Tách trường hợp tham số và nêu điều kiện |
| Nhầm `∑ₖ₌₀ⁿ` với `∑ₖ₌₁ⁿ` | Có thể thừa hoặc thiếu số hạng đầu | Viết rõ cận và kiểm tra tổng nhỏ nhất |

## 15. Quy trình kiểm tra và chứng minh một công thức

Khi nhận một công thức cho dãy hoặc tổng, hãy thực hiện theo trình tự:

1. **Viết lại phát biểu:** nêu công thức bằng ký hiệu rõ ràng.
2. **Xác định miền:** ghi tập chỉ số, chỉ số bắt đầu và điều kiện của tham số.
3. **Kiểm tra điều kiện xác định:** tìm mẫu số, căn, logarit, giai thừa hoặc phép toán có thể không hợp lệ.
4. **Kiểm tra trường hợp biên:** thử chỉ số đầu tiên, `n=0` nếu hợp lệ, `n=1` và các tham số đặc biệt.
5. **Đặt mệnh đề `P(n)`:** toàn bộ đẳng thức cần chứng minh phải nằm trong mệnh đề.
6. **Chứng minh bước cơ sở:** thay đúng chỉ số đầu tiên và so sánh hai vế.
7. **Giả sử `P(k)`:** ghi rõ giả thiết quy nạp với `k` tùy ý trong miền.
8. **Chứng minh `P(k+1)`:** tách số hạng mới hoặc dùng quan hệ truy hồi, rồi áp dụng giả thiết quy nạp.
9. **Kết luận đúng miền:** phát biểu kết quả cho mọi chỉ số đã nêu, không mở rộng miền ngoài phạm vi chứng minh.
10. **Đối chiếu bằng tính toán nếu cần:** dùng các giá trị nhỏ để phát hiện lỗi trình bày, nhưng giữ chứng minh làm căn cứ kết luận.

Trước khi hoàn tất, tự hỏi:

- Công thức bắt đầu tại `n=0`, `n=1` hay một chỉ số khác?
- Tổng rỗng hoặc số hạng đầu tiên được xử lý đúng chưa?
- Có tham số làm thay đổi công thức hoặc khiến biểu thức không xác định không?
- Bước quy nạp có thật sự dùng giả thiết `P(k)` và suy ra `P(k+1)` không?
- Nếu truy hồi cần nhiều giá trị trước, đã kiểm tra đủ trường hợp cơ sở chưa?
- Kết luận có giới hạn đúng trong miền đã chứng minh không?

## 16. Ghi nhớ

- Kiểm tra trường hợp biên giúp phát hiện lỗi về chỉ số, cận tổng, điều kiện xác định và tham số đặc biệt.
- Kiểm tra hữu hạn ví dụ không chứng minh một công thức đúng với mọi chỉ số.
- Quy nạp gồm bước cơ sở và bước quy nạp từ `P(k)` đến `P(k+1)`.
- Bước cơ sở phải khớp với chỉ số nhỏ nhất trong miền xác định.
- Với tổng, quan hệ `Sₙ₊₁=Sₙ+aₙ₊₁` thường là chìa khóa của bước quy nạp.
- Với dãy truy hồi nhiều bước, có thể cần nhiều trường hợp cơ sở hoặc quy nạp mạnh.
- Công thức có tham số đặc biệt, chẳng hạn cấp số nhân tại `r=1`, cần được tách trường hợp.
- Kết luận quy nạp chỉ áp dụng trên miền đã nêu và đã chứng minh.
