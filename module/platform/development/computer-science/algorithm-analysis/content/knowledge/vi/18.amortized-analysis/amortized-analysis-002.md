# Phân biệt khấu hao với trung bình theo phân bố đầu vào

Một thao tác của cấu trúc dữ liệu có thể rất đắt trong một vài thời điểm nhưng rẻ ở hầu hết thời điểm khác. Ví dụ, thêm phần tử vào cuối mảng động thường chỉ ghi một ô, nhưng khi mảng hết chỗ, thư viện phải cấp phát vùng mới và sao chép tất cả phần tử cũ. Nếu chỉ nhìn lần thêm đắt nhất, ta thấy chi phí `O(n)`; nếu xét cả một chuỗi thao tác thêm, chi phí trung bình trên mỗi thao tác lại là `O(1)`.

Đây là ý tưởng của **phân tích khấu hao** (amortized analysis). Khấu hao chặn tổng chi phí của mọi chuỗi thao tác hợp lệ, kể cả khi chuỗi được chọn theo cách bất lợi nhất. Nó không cần giả định xác suất hoặc phân bố đầu vào. Ngược lại, **phân tích trường hợp trung bình** (average-case analysis) lấy kỳ vọng theo một phân bố xác suất được xác định trên tập đầu vào.

Hai khái niệm đều có thể dẫn đến một con số “trung bình trên mỗi thao tác”, nhưng câu hỏi toán học khác nhau. Khấu hao là bảo đảm trên chuỗi thao tác; average-case là kỳ vọng theo một mô hình xác suất. Bài học này làm rõ khác biệt đó, trình bày ba phương pháp chứng minh khấu hao và chỉ ra cách hai loại bảo đảm có thể cùng xuất hiện trong một cấu trúc dữ liệu.

## 1. Chi phí của một thao tác và chi phí của cả chuỗi

Giả sử cấu trúc dữ liệu nhận một chuỗi `σ` gồm `m` thao tác:

\[
\sigma=(op_1,op_2,\ldots,op_m).
\]

Gọi `c_i` là chi phí thực tế của thao tác thứ `i`, phụ thuộc trạng thái cấu trúc ngay trước thao tác đó. Tổng chi phí của chuỗi là:

\[
C(\sigma)=\sum_{i=1}^{m}c_i.
\]

Một thao tác riêng lẻ có thể có chi phí lớn. Điều cần quan tâm trong phân tích khấu hao là tổng chi phí của cả chuỗi và số thao tác trong chuỗi.

Nếu chứng minh được tồn tại các hằng số `a,b` sao cho với mọi chuỗi hợp lệ `σ` có `m` thao tác:

\[
C(\sigma)\le am+b,
\]

thì chi phí khấu hao trên mỗi thao tác là `O(1)`. Hằng số `b` có thể hấp thụ chi phí khởi tạo hoặc trạng thái ban đầu cố định.

Điểm quan trọng nằm ở cụm **với mọi chuỗi hợp lệ**. Ta không cần biết chuỗi nào phổ biến hơn, cũng không cần gán xác suất cho từng thao tác.

## 2. Phân tích khấu hao là gì?

Chi phí khấu hao của một thao tác là lượng chi phí được gán cho thao tác đó để bảo đảm tổng các chi phí đã gán chặn trên tổng chi phí thực tế của chuỗi.

Một phát biểu chuẩn là:

\[
\boxed{\sum_{i=1}^{m}c_i=O(m)}
\quad\text{với mọi chuỗi hợp lệ dài }m.
\]

Khi đó, ta nói cấu trúc dữ liệu có chi phí khấu hao `O(1)` cho mỗi thao tác trong chuỗi đang xét.

Điều này **không** nói rằng từng thao tác đều tốn `O(1)` trong trường hợp xấu nhất. Có thể tồn tại một thao tác `O(n)`, miễn là cấu trúc dữ liệu bảo đảm những thao tác đắt như vậy không xảy ra quá thường xuyên trong một chuỗi dài.

Ví dụ mảng động:

- Append thông thường: `O(1)`.
- Append làm tăng dung lượng và sao chép `n` phần tử: `O(n)`.
- Một chuỗi `m` lần append với chiến lược tăng dung lượng hình học: tổng `O(m)`, nên amortized `O(1)` mỗi lần.

## 3. Phân tích trường hợp trung bình là gì?

Phân tích trường hợp trung bình cần một phân bố xác suất `D_n` trên các đầu vào kích thước `n`. Nếu `T_A(x)` là thời gian chạy của thuật toán `A` trên đầu vào `x`, thời gian trung bình là:

\[
\boxed{T_{avg}(n)=\mathbb E_{x\sim D_n}[T_A(x)].}
\]

Kết quả phụ thuộc vào phân bố `D_n`. Nếu thay đổi phân bố, thời gian trung bình có thể thay đổi dù thuật toán không đổi.

Nếu thuật toán có ngẫu nhiên nội bộ, cần phân biệt nguồn ngẫu nhiên này với phân bố đầu vào. Với đầu vào cố định `x`, thời gian kỳ vọng của thuật toán ngẫu nhiên là:

\[
\mathbb E_R[T_A(x;R)],
\]

trong đó `R` là các lựa chọn ngẫu nhiên của thuật toán. Average-case theo phân bố đầu vào là:

\[
\mathbb E_{x\sim D_n}[T_A(x)].
\]

Nếu cả đầu vào lẫn thuật toán đều ngẫu nhiên, kỳ vọng có thể lấy trên cả hai nguồn:

\[
\mathbb E_{x\sim D_n, R}[T_A(x;R)].
\]

Những kỳ vọng này là phân tích xác suất. Chúng vẫn khác với khấu hao, vốn chặn tổng chi phí cho mọi chuỗi thao tác hợp lệ mà không cần phân bố.

Ví dụ, tìm kiếm tuyến tính trong mảng có `n` phần tử:

- Nếu khóa cần tìm nằm ở vị trí bất kỳ và mọi vị trí `1,...,n` có xác suất như nhau, số phép so sánh kỳ vọng là `(n+1)/2`.
- Nếu khóa luôn ở cuối mảng, thuật toán cần `n` phép so sánh.
- Nếu khóa không tồn tại, thuật toán cũng cần `n` phép so sánh.

Con số trung bình `(n+1)/2` dựa trên giả định mọi vị trí thành công là đồng xác suất. Nếu dữ liệu thực tế thường đặt khóa ở cuối hoặc thường không chứa khóa, mô hình đó không còn đại diện.

## 4. Khác biệt cốt lõi: chuỗi thao tác so với phân bố xác suất

| Tiêu chí | Phân tích khấu hao | Phân tích trường hợp trung bình |
| --- | --- | --- |
| Đối tượng phân tích | Một chuỗi thao tác hợp lệ | Một đầu vào hoặc chuỗi đầu vào ngẫu nhiên |
| Cơ sở kết luận | Tổng chi phí bị chặn cho mọi chuỗi | Kỳ vọng theo phân bố đã chọn |
| Có cần xác suất? | Không | Có |
| Đối thủ có thể chọn dữ liệu xấu? | Có thể chọn chuỗi thao tác bất lợi nhất | Bị giới hạn bởi phân bố xác suất |
| Một thao tác riêng lẻ | Có thể rất đắt | Có thể rất đắt |
| Ý nghĩa của `O(1)` | Chi phí khấu hao trên mỗi thao tác | Chi phí kỳ vọng trên mỗi thao tác/đầu vào theo mô hình |

Một cách nhớ:

- **Khấu hao:** “Dù chuỗi thao tác diễn ra theo cách nào, tổng chi phí vẫn bị chặn.”
- **Trung bình:** “Theo phân bố xác suất đã nêu, kỳ vọng chi phí là bao nhiêu?”

## 5. Vì sao tên gọi “trung bình” dễ gây nhầm?

Trong phân tích khấu hao, ta cũng thường chia tổng chi phí cho số thao tác:

\[
\frac{C(\sigma)}{m}.
\]

Đây đúng là trung bình số học của chi phí thực tế trong chuỗi `σ`. Nhưng nó không phải average-case theo nghĩa xác suất.

Sự khác biệt là lượng hóa:

**Khấu hao:**

\[
\max_{\sigma\in\Sigma_m}
\frac{C(\sigma)}{m}=O(1),
\]

trong đó `Σ_m` là tập mọi chuỗi thao tác hợp lệ dài `m`.

**Trung bình theo phân bố:**

\[
\mathbb E_{\sigma\sim D_m}
\left[\frac{C(\sigma)}{m}\right].
\]

Biểu thức thứ nhất xét chuỗi bất lợi nhất; biểu thức thứ hai lấy kỳ vọng theo phân bố `D_m`. Không có phân bố trong công thức khấu hao.

## 6. Ví dụ chính: append vào mảng động

Mảng động có một vùng nhớ liên tiếp với dung lượng `capacity`. Khi số phần tử `size` nhỏ hơn dung lượng, append chỉ ghi phần tử mới vào cuối. Khi `size=capacity`, cấu trúc cấp phát vùng lớn hơn, sao chép phần tử cũ rồi mới thêm phần tử mới.

Giả sử dung lượng bắt đầu là `1` và mỗi lần đầy thì tăng gấp đôi:

\[
1,2,4,8,16,\ldots
\]

Một lần append gây mở rộng có thể sao chép `1`, `2`, `4`, `8`, ... phần tử. Nếu thực hiện `m` lần append, tổng số phần tử được sao chép nhỏ hơn:

\[
1+2+4+\cdots+2^{k}<2^{k+1}.
\]

Với lần mở rộng cuối cùng, dung lượng cũ nhỏ hơn `m`, nên tổng số phần tử sao chép là nhỏ hơn `2m`. Ngoài ra có đúng `m` lần ghi phần tử mới. Tổng chi phí bị chặn bởi:

\[
C(m)<2m+m=3m.
\]

Do đó:

\[
\boxed{C(m)=O(m),\qquad C(m)/m=O(1).}
\]

Kết luận này đúng với mọi chuỗi append có độ dài `m`, không cần giả định giá trị được thêm là ngẫu nhiên hay có phân bố nào.

### Một lần append vẫn có thể tốn O(n)

Nếu mảng đang chứa `n` phần tử và đã đầy, lần append tiếp theo phải sao chép `n` phần tử sang vùng mới. Chi phí của lần gọi đó là `Θ(n)`.

Vì vậy, hai phát biểu sau cùng đúng:

- Worst-case của một lần append: `O(n)`.
- Amortized của append qua chuỗi thao tác: `O(1)` mỗi lần.

Không có mâu thuẫn vì chúng đo hai đại lượng khác nhau.

## 7. Ví dụ: stack với thao tác multipop

Xét stack hỗ trợ:

- `push(x)`: thêm một phần tử, chi phí `1`.
- `pop()`: lấy một phần tử khỏi đỉnh nếu stack không rỗng, chi phí `1`.
- `multipop(k)`: lấy tối đa `k` phần tử khỏi stack, chi phí bằng số phần tử thực sự bị lấy.

Một lần `multipop(k)` có thể tốn `O(k)`, và `k` có thể bằng `n`. Nhưng mỗi phần tử chỉ được push một lần và pop tối đa một lần. Trong chuỗi `m` thao tác, tổng số lần pop do cả `pop` và `multipop` thực hiện không thể vượt tổng số lần push cộng kích thước stack ban đầu.

Nếu stack ban đầu rỗng, gọi `P` là số lần push. Tổng số phần tử bị lấy ra không vượt `P`, nên:

\[
C(\sigma)\le P+P\le 2m.
\]

Vì vậy, tổng chi phí là `O(m)` và chi phí khấu hao mỗi thao tác là `O(1)`, dù một `multipop` riêng lẻ có thể tốn `Θ(n)`.

Ví dụ này cũng cho thấy tại sao không nên phân tích từng thao tác độc lập rồi nhân với `m`: làm vậy có thể cho cận `O(mn)` quá lỏng. Ta cần khai thác quan hệ giữa các thao tác trong chuỗi.

## 8. Ba phương pháp phân tích khấu hao

Ba kỹ thuật phổ biến là:

1. Phương pháp tổng hợp (aggregate method).
2. Phương pháp kế toán (accounting method).
3. Phương pháp thế năng (potential method).

Chúng là ba cách chứng minh cùng một loại kết luận. Có bài toán dễ giải bằng tổng chi phí; có bài toán dễ theo dõi tín dụng; có bài toán thuận tiện hơn khi gán thế năng cho trạng thái cấu trúc.

## 9. Phương pháp tổng hợp (Aggregate Method)

Phương pháp tổng hợp tính trực tiếp tổng chi phí thực tế của một chuỗi `m` thao tác. Nếu chứng minh được:

\[
C(\sigma)\le f(m)
\]

cho mọi chuỗi hợp lệ, thì chi phí khấu hao trung bình mỗi thao tác là:

\[
\frac{f(m)}{m}.
\]

### Ví dụ với stack

Với stack ban đầu rỗng, mỗi lần push tạo tối đa một phần tử mới; phần tử đó chỉ có thể bị lấy ra một lần. Vì vậy, tổng số lần push và số lần pop thực tế đều không vượt `m`:

\[
C(\sigma)\le m+m=2m.
\]

Suy ra amortized `O(1)` cho mỗi thao tác.

### Khi nào hữu ích?

Phương pháp tổng hợp phù hợp khi có thể đếm tổng số sự kiện trong cả chuỗi, chẳng hạn:

- Tổng số lần sao chép khi mảng tăng dung lượng.
- Tổng số lần một phần tử được đưa vào và lấy khỏi stack.
- Tổng số lần một con trỏ tiến qua một dãy mà không quay lại.

Ưu điểm là lời giải thường ngắn. Hạn chế là đôi khi khó phân bổ chi phí giữa các thao tác hoặc khó đếm trực tiếp tổng chi phí khi trạng thái có cấu trúc phức tạp.

## 10. Phương pháp kế toán (Accounting Method)

Phương pháp kế toán gán cho mỗi thao tác một **chi phí khấu hao**. Thao tác rẻ có thể trả nhiều hơn chi phí thực tế; phần dư được lưu thành tín dụng (credit) để trả cho thao tác đắt trong tương lai.

Quy tắc cần bảo đảm:

- Tín dụng không bao giờ âm.
- Mọi chi phí thực tế đều được thanh toán bằng chi phí khấu hao đã gán hoặc tín dụng tích lũy.
- Tổng chi phí khấu hao chặn trên tổng chi phí thực tế.

### Ví dụ với stack

Gán chi phí khấu hao:

- `push`: trả `2` đơn vị; dùng `1` để thực hiện push và lưu `1` tín dụng trên phần tử mới.
- `pop`: trả `0` đơn vị; dùng tín dụng `1` gắn với phần tử bị lấy ra để trả chi phí pop.
- `multipop(k)`: mỗi phần tử bị lấy ra dùng tín dụng của chính nó để trả chi phí pop.

Mỗi phần tử được push tạo đúng một tín dụng. Vì phần tử chỉ bị lấy ra tối đa một lần, tín dụng không bị dùng hai lần và số dư không âm.

Trong chuỗi `m` thao tác, tổng chi phí khấu hao không vượt `2` lần số push, do đó không vượt `2m`. Suy ra tổng chi phí thực tế `O(m)`.

### Khi nào hữu ích?

Phương pháp kế toán phù hợp khi ta có thể gắn một khoản dự trữ cụ thể với từng phần tử hoặc từng thành phần của cấu trúc. Nó giúp giải thích trực giác vì sao thao tác rẻ hôm nay “trả trước” cho thao tác đắt ngày mai.

## 11. Phương pháp thế năng (Potential Method)

Phương pháp thế năng gán cho toàn bộ trạng thái cấu trúc dữ liệu một số không âm gọi là thế năng `Φ(D)`. Thế năng biểu diễn lượng công việc hoặc tín dụng tiềm tàng đang tích lũy trong cấu trúc.

Gọi:

- `D_i` là trạng thái sau thao tác thứ `i`.
- `c_i` là chi phí thực tế của thao tác `i`.
- `Φ(D_i)` là thế năng của trạng thái sau thao tác `i`.

Định nghĩa chi phí khấu hao:

\[
\boxed{\hat c_i=c_i+\Phi(D_i)-\Phi(D_{i-1}).}
\]

Nếu:

\[
\Phi(D_i)\ge0\quad\text{và}\quad\Phi(D_0)=0,
\]

thì tổng chi phí thực tế không vượt tổng chi phí khấu hao:

\[
\begin{aligned}
\sum_{i=1}^{m}\hat c_i
&=\sum_{i=1}^{m}c_i
+\Phi(D_m)-\Phi(D_0)\\
&=\sum_{i=1}^{m}c_i+\Phi(D_m)\\
&\ge\sum_{i=1}^{m}c_i.
\end{aligned}
\]

Do đó, nếu chứng minh được `Σ ĉ_i=O(m)`, ta suy ra tổng chi phí thực tế là `O(m)`.

### Ví dụ với stack

Chọn thế năng là số phần tử hiện có trong stack:

\[
\Phi(D)=|D|.
\]

Với stack ban đầu rỗng, `Φ(D₀)=0`.

- **Push:** chi phí thực tế `c=1`; thế năng tăng `1`. Chi phí khấu hao là `1+1=2`.
- **Pop:** chi phí thực tế `c=1`; thế năng giảm `1`. Chi phí khấu hao là `1-1=0`.
- **Multipop lấy t phần tử:** chi phí thực tế `c=t`; thế năng giảm `t`. Chi phí khấu hao là `t-t=0`.

Mỗi thao tác có chi phí khấu hao không vượt `2`, nên tổng chi phí khấu hao không vượt `2m`. Vì thế năng luôn không âm, tổng chi phí thực tế cũng không vượt `2m`.

Phương pháp này tạo ra một chứng minh ngắn gọn mà không cần gắn tín dụng vào từng phần tử một cách tường minh.

## 12. So sánh ba phương pháp

| Phương pháp | Theo dõi điều gì? | Câu hỏi chính | Thích hợp khi |
| --- | --- | --- | --- |
| Tổng hợp | Tổng chi phí chuỗi | Tổng số lần một sự kiện có thể xảy ra là bao nhiêu? | Đếm trực tiếp được toàn bộ công việc |
| Kế toán | Tín dụng gắn với thao tác/phần tử | Thao tác rẻ có thể trả trước bao nhiêu cho tương lai? | Có thể lưu và sử dụng tín dụng rõ ràng |
| Thế năng | Một hàm trên trạng thái cấu trúc | Trạng thái tăng/giảm thế năng bao nhiêu sau mỗi thao tác? | Có thể mô tả trạng thái bằng một đại lượng tổng hợp |

Cả ba đều chứng minh cận tổng cho mọi chuỗi hợp lệ. Không phương pháp nào yêu cầu chọn một phân bố xác suất trên chuỗi thao tác.

## 13. Ví dụ average-case: tìm kiếm tuyến tính

Cho mảng có `n` phần tử khác nhau và tìm khóa `x`. Giả sử chắc chắn `x` xuất hiện và vị trí của nó được chọn đồng đều trong `n` vị trí.

Nếu `x` ở vị trí `i` (đánh số từ `1`), tìm kiếm tuyến tính thực hiện `i` phép so sánh. Số phép so sánh kỳ vọng là:

\[
\begin{aligned}
\mathbb E[C]
&=\frac1n\sum_{i=1}^{n}i\\
&=\frac1n\cdot\frac{n(n+1)}2\\
&=\boxed{\frac{n+1}{2}}.
\end{aligned}
\]

Do đó, average-case là `Θ(n)` theo phân bố vị trí đồng đều. Worst-case cũng là `Θ(n)` vì khóa có thể ở cuối mảng.

Nếu thay đổi phân bố, kết quả thay đổi. Ví dụ, nếu vị trí `1` có xác suất `1/2` và các vị trí còn lại chia đều xác suất `1/2`, kỳ vọng sẽ thấp hơn. Đây là một kết luận xác suất cụ thể, không phải bảo đảm khấu hao.

## 14. Đặt hai ví dụ cạnh nhau

| Đặc điểm | Append mảng động | Tìm kiếm tuyến tính |
| --- | --- | --- |
| Chi phí một lần | Có thể `Θ(n)` khi resize | Có thể `Θ(n)` khi khóa ở cuối hoặc không tồn tại |
| Kết quả được nêu | Amortized `O(1)` qua chuỗi append | Expected `(n+1)/2` theo vị trí đồng đều |
| Giả định cần | Chiến lược tăng dung lượng hình học | Phân bố xác suất của vị trí khóa |
| Đối thủ chọn trường hợp bất lợi | Cận khấu hao vẫn giữ cho mọi chuỗi append | Có thể chọn vị trí cuối, làm chi phí `n` |
| Có cần ngẫu nhiên? | Không | Có, trong mô hình average-case đã chọn |

Hai ví dụ đều có một thao tác đắt, nhưng cách lý giải khác nhau. Với mảng động, thao tác resize đắt vì cấu trúc chỉ thỉnh thoảng mới cần sao chép và tổng số lần sao chép bị chặn. Với tìm kiếm tuyến tính, số phép so sánh kỳ vọng phụ thuộc vị trí khóa được chọn theo phân bố.

## 15. Expected và amortized có thể cùng tồn tại

Expected và amortized không phải hai lựa chọn loại trừ nhau. Một cấu trúc dữ liệu có thể cần cả hai loại phân tích.

Ví dụ, bảng băm có thể dùng:

- Phân tích kỳ vọng để chặn số va chạm hoặc độ dài chuỗi bucket, dựa trên giả định về hàm băm hoặc phân phối khóa.
- Phân tích khấu hao để chặn tổng chi phí resize và rehash qua một chuỗi thao tác thêm.

Khi kết hợp, ta có thể nói một thao tác có chi phí **expected amortized** `O(1)` dưới các giả định đã nêu. Cần chỉ rõ phần nào đến từ kỳ vọng và phần nào đến từ khấu hao.

Ví dụ khái quát:

\[
\mathbb E\left[\sum_{i=1}^{m}c_i\right]=O(m)
\]

có thể được chứng minh bằng cách lấy kỳ vọng trên ngẫu nhiên của hàm băm, đồng thời dùng một cận khấu hao cho chi phí tăng dung lượng. Đây vẫn không phải worst-case `O(1)` cho từng thao tác.

## 16. Khi nào không được dùng lập luận khấu hao?

Không thể tuyên bố amortized `O(1)` chỉ vì benchmark cho thấy thời gian trung bình của nhiều lần chạy là hằng số. Muốn có bảo đảm khấu hao, phải chứng minh cận tổng cho mọi chuỗi hợp lệ theo mô hình.

Một số trường hợp cần thận trọng:

- **Phân bố dữ liệu là giả định bắt buộc:** nếu chi phí thấp chỉ khi khóa ngẫu nhiên, đó là expected analysis.
- **Chuỗi thao tác bị giới hạn:** nếu chứng minh chỉ đúng cho chuỗi append mà không có xóa, không được mở rộng sang API có cả insert và remove.
- **Trạng thái ban đầu:** cấu trúc đã có tín dụng hoặc dung lượng từ trước có thể cần một hằng số khởi tạo trong cận tổng.
- **Đối thủ thích nghi:** nếu có ngẫu nhiên nội bộ, cần xác định đối thủ chọn thao tác trước hay sau khi quan sát kết quả ngẫu nhiên.
- **Chi phí thao tác thay đổi theo kích thước dữ liệu:** cần dùng mô hình chi phí nhất quán, không giả định mọi phép so sánh, cấp phát hoặc sao chép đều hằng số.
- **Cấu trúc có thể bị reset hoặc sao chép:** cần đưa các thao tác này vào tập thao tác được phân tích; chúng có thể làm thay đổi thế năng hoặc phá vỡ cận nếu bị bỏ qua.

## 17. Cách đọc một tuyên bố độ phức tạp trong tài liệu

Khi tài liệu ghi một thao tác là `O(1)`, hãy xác định đó là:

1. **Worst-case `O(1)`:** mọi lần gọi đều bị chặn bởi hằng số trong mô hình.
2. **Expected `O(1)`:** kỳ vọng theo phân phối hoặc ngẫu nhiên được nêu là hằng số.
3. **Amortized `O(1)`:** tổng chi phí của mọi chuỗi thao tác dài `m` là `O(m)`.
4. **Expected amortized `O(1)`:** cận khấu hao còn cần lấy kỳ vọng theo nguồn ngẫu nhiên cụ thể.

Nếu tài liệu chỉ ghi `O(1)` mà không giải thích, cần xem phần hợp đồng API, mô tả cấu trúc dữ liệu hoặc chứng minh đi kèm. Không nên tự mặc định đó là worst-case.

## 18. Quy trình chọn cách phân tích

Khi gặp thao tác có chi phí thay đổi theo trạng thái, hãy làm theo các bước:

1. Xác định tập thao tác và trạng thái ban đầu.
2. Định nghĩa chi phí thực tế của từng thao tác.
3. Xác định câu hỏi cần trả lời là chi phí một lần, tổng chi phí chuỗi hay kỳ vọng theo dữ liệu.
4. Nếu muốn cận khấu hao, phát biểu rõ cận phải đúng với mọi chuỗi hợp lệ.
5. Thử đếm tổng công việc bằng phương pháp tổng hợp.
6. Nếu thao tác rẻ có thể tích lũy tín dụng, dùng phương pháp kế toán.
7. Nếu trạng thái có đại lượng tiềm năng tự nhiên, dùng phương pháp thế năng.
8. Nếu muốn average-case, xác định phân bố xác suất trước khi tính kỳ vọng.
9. Nếu có ngẫu nhiên nội bộ của thuật toán, tách nó khỏi phân bố đầu vào.
10. Nếu cả chi phí kỳ vọng và chi phí khấu hao đều xuất hiện, chứng minh riêng từng phần rồi kết hợp.

```mermaid
flowchart TD
    A[Xác định thao tác và chi phí thực tế] --> B{Cần cận cho mọi chuỗi thao tác?}
    B -->|Có| C[Phân tích khấu hao]
    C --> D{Có thể đếm tổng trực tiếp?}
    D -->|Có| E[Phương pháp tổng hợp]
    D -->|Không| F{Có thể gắn tín dụng?}
    F -->|Có| G[Phương pháp kế toán]
    F -->|Không| H[Phương pháp thế năng]
    B -->|Cần kỳ vọng| I[Xác định phân bố đầu vào hoặc nguồn ngẫu nhiên]
    I --> J[Tính kỳ vọng chi phí]
    E --> K[Nêu rõ loại bảo đảm]
    G --> K
    H --> K
    J --> K
```

## 19. Những lỗi thường gặp

- **Gọi amortized là average-case:** khấu hao không cần phân bố xác suất.
- **Chia tổng chi phí cho số thao tác rồi dừng lại:** phải chứng minh cận tổng đúng với mọi chuỗi hợp lệ.
- **Giả định mọi thao tác đều rẻ:** một thao tác riêng lẻ vẫn có thể `O(n)`.
- **Dùng xác suất ngầm:** nếu kết luận dựa vào dữ liệu ngẫu nhiên, phải công bố phân bố hoặc nguồn ngẫu nhiên.
- **Nhầm chi phí kỳ vọng của một thao tác với chi phí khấu hao:** hai đại lượng có thứ tự lượng hóa khác nhau.
- **Bỏ qua trạng thái ban đầu:** thế năng ban đầu khác `0` có thể tạo thêm một hạng trong cận tổng.
- **Chọn thế năng âm không kiểm soát:** để suy ra tổng thực tế bị chặn bởi tổng khấu hao, thường cần thế năng không âm và điều kiện ban đầu phù hợp.
- **Dùng cận cho sai tập thao tác:** chứng minh append-only không tự động áp dụng cho chuỗi có insert, delete hoặc shrink.
- **Gộp expected và amortized:** nếu cần cả hai, hãy nêu riêng nguồn ngẫu nhiên và lập luận khấu hao.
- **Nhầm benchmark với chứng minh:** thời gian trung bình đo được không chứng minh cận cho mọi chuỗi thao tác.

## 20. Danh sách kiểm tra

Trước khi viết kết luận về chi phí trung bình hoặc khấu hao, hãy tự hỏi:

- Đang phân tích một thao tác hay một chuỗi thao tác?
- Cận tổng có đúng với mọi chuỗi hợp lệ không?
- Có dùng phân bố xác suất nào không; nếu có, đã nêu rõ chưa?
- “Trung bình” đang là trung bình số học của một chuỗi hay kỳ vọng theo phân bố?
- Một thao tác riêng lẻ có thể đắt đến mức nào?
- Có thể chứng minh bằng aggregate, accounting hay potential method?
- Thế năng có không âm và trạng thái ban đầu có được xử lý đúng không?
- Tập thao tác được phép có khớp với phạm vi chứng minh không?
- Có nguồn ngẫu nhiên nội bộ cần tách riêng khỏi ngẫu nhiên của đầu vào không?
- Kết luận là worst-case, expected, amortized hay expected amortized?

Phân tích khấu hao không dự đoán thao tác nào sẽ xảy ra thường xuyên hơn. Nó chứng minh rằng cấu trúc dữ liệu không thể phải trả quá nhiều chi phí trên bất kỳ chuỗi thao tác hợp lệ nào. Phân tích trường hợp trung bình lại cần một phân bố xác suất để tính kỳ vọng. Khi phân biệt đúng hai cách đặt câu hỏi, ta có thể đọc chính xác các bảo đảm `O(1)` của mảng động, stack, bảng băm và các cấu trúc dữ liệu khác, đồng thời tránh biến một kết quả phụ thuộc giả định xác suất thành bảo đảm cho mọi trường hợp.
