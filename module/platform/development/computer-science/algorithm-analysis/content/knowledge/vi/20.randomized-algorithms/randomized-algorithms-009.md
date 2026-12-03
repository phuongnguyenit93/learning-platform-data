# Thuật toán thử lại và chi phí theo xác suất thành công

Một thuật toán ngẫu nhiên đôi khi tạo ra một ứng viên rồi kiểm tra ứng viên đó. Nếu ứng viên không đạt điều kiện, thuật toán thử lại bằng lựa chọn ngẫu nhiên mới. Cách thiết kế này xuất hiện trong rejection sampling, tìm cấu hình thỏa ràng buộc, sinh chứng cứ và một số thuật toán Las Vegas. Chi phí của một lần thử có thể nhỏ, nhưng số lần thử phụ thuộc vào xác suất thành công.

Nếu mỗi lần thử độc lập và có xác suất thành công cố định `p>0`, số lần thử đến thành công đầu tiên tuân theo phân phối hình học. Kỳ vọng số lần thử là `1/p`; vì vậy, nếu mỗi lần thử tốn `Θ(c)` thời gian thì thời gian kỳ vọng là `Θ(c/p)`. Nếu xác suất thành công nhỏ, việc thử lại có thể làm chi phí tăng mạnh. Nếu xác suất thành công thay đổi theo lịch sử hoặc các lần thử phụ thuộc nhau, không thể mặc định dùng công thức hình học.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thời gian và độ tin cậy của thuật toán ngẫu nhiên theo xác suất thành công, chi phí mỗi lần thử và điều kiện dừng. Bài học này xây dựng mô hình thử lại, tính kỳ vọng và xác suất chưa thành công sau một số lần hữu hạn, mở rộng sang chi phí khác nhau giữa lần thành công và thất bại, rồi nêu các điều kiện để kết luận thuật toán kết thúc.

## 1. Mô hình một lần thử

Giữ đầu vào `x` cố định. Mỗi lần thử sử dụng một lựa chọn ngẫu nhiên mới và có hai kết quả:

- **Thành công:** tìm được ứng viên hợp lệ hoặc đạt điều kiện dừng đã định nghĩa.
- **Thất bại:** ứng viên không hợp lệ hoặc bước thử không giải quyết được bài toán; thuật toán bắt đầu lần thử tiếp theo.

Gọi `p` là xác suất thành công trong một lần thử. Trong mô hình cơ bản, ta giả định:

1. `p` không đổi giữa các lần thử.
2. Kết quả của các lần thử độc lập.
3. Sau thất bại, thuật toán có thể thử lại với nguồn ngẫu nhiên mới và trạng thái tương đương.
4. `p>0`.

Gọi `N` là số lần thử cho đến và bao gồm lần thành công đầu tiên. Khi đó:

\[
P(N=k)=(1-p)^{k-1}p,\qquad k=1,2,\ldots
\]

Đây là phân phối hình học theo quy ước đếm số lần thử, bao gồm lần thành công.

## 2. Kỳ vọng số lần thử là 1/p

Có thể tính kỳ vọng trực tiếp từ phân phối hình học:

\[
\mathbb{E}[N]
 =\sum_{k=1}^{\infty}k(1-p)^{k-1}p
 =\frac{1}{p}
\]

Một cách suy luận ngắn hơn dùng tính chất không nhớ của các lần thử. Gọi `E=E[N]`. Ta luôn phải thực hiện một lần thử đầu tiên. Với xác suất `1-p`, lần thử đầu thất bại và quá trình còn lại có cùng phân phối như lúc bắt đầu:

\[
E=1+(1-p)E
\]

Chuyển vế:

\[
pE=1\quad\Longrightarrow\quad\boxed{E=\frac1p}
\]

Nếu `p=1`, thuật toán luôn thành công ngay và `E[N]=1`. Khi `p` tiến gần `0`, số lần thử kỳ vọng tăng không giới hạn. Nếu `p=0`, không có lần thử nào thành công và vòng lặp thử lại không kết thúc.

Số lần thất bại trước lần thành công là `N-1`, nên:

\[
\mathbb{E}[N-1]=\frac{1-p}{p}
\]

## 3. Xác suất thành công sau k lần thử

Thuật toán chưa thành công sau `k` lần nếu cả `k` lần đều thất bại. Với các lần thử độc lập và xác suất thành công mỗi lần bằng `p`:

\[
P(N>k)=(1-p)^k
\]

Do đó, xác suất có ít nhất một lần thành công trong `k` lần thử là:

\[
\boxed{P(N\leq k)=1-(1-p)^k}
\]

Xác suất thất bại giảm theo cấp số nhân khi tăng số lần thử. Tuy nhiên, với mọi `k` hữu hạn và `0<p<1`, xác suất thất bại `(1-p)^k` vẫn dương. Vì vậy, giới hạn số lần thử tạo ra một thuật toán có thể trả về “chưa tìm thấy”, chứ không bảo đảm chắc chắn thành công trong mọi lần chạy.

### Chọn số lần thử để đạt xác suất mục tiêu

Muốn xác suất thất bại sau `k` lần không vượt quá `δ`, ta cần:

\[
(1-p)^k\leq\delta
\]

Với `0<p<1` và `0<δ<1`, lấy logarit:

\[
k\geq\frac{\ln\delta}{\ln(1-p)}
\]

Vì `ln(1-p)<0`, chiều bất đẳng thức được xử lý đúng khi chia cho số âm; số lần thử nguyên nhỏ nhất là:

\[
\boxed{k=\left\lceil\frac{\ln\delta}{\ln(1-p)}\right\rceil}
\]

Khi `p` nhỏ, có xấp xỉ `ln(1-p)≈-p`, nên:

\[
k\approx\frac{1}{p}\ln\frac1\delta
\]

Đây là cận hữu ích khi muốn chọn số lần thử để đạt độ tin cậy cao với xác suất thất bại tối đa `δ`.

### Ví dụ số

Giả sử mỗi lần thử thành công với xác suất `p=0.2`. Kỳ vọng số lần thử đến thành công là:

\[
\mathbb{E}[N]=\frac1{0.2}=5
\]

Sau `14` lần thử, xác suất chưa thành công là:

\[
0.8^{14}\approx0.04398
\]

Vì vậy, xác suất thành công ít nhất một lần là khoảng `95.6%`. Con số `5` là kỳ vọng số lần thử, không có nghĩa thuật toán luôn kết thúc sau năm lần.

## 4. Chi phí kỳ vọng khi mỗi lần thử có cùng chi phí

Giả sử mỗi lần thử tốn thời gian `c`, không phụ thuộc kết quả. Tổng thời gian là `T=cN`, nên:

\[
\mathbb{E}[T]=c\mathbb{E}[N]=\boxed{\frac{c}{p}}
\]

Nếu `c=Θ(g(n))` và xác suất thành công là `p(n)`, thời gian kỳ vọng có dạng:

\[
\mathbb{E}[T(n)]=\Theta\left(\frac{g(n)}{p(n)}\right)
\]

Ví dụ:

| Chi phí mỗi lần thử `c(n)` | Xác suất thành công `p(n)` | Thời gian kỳ vọng |
|---|---|---|
| `Θ(1)` | `Θ(1)` | `Θ(1)` |
| `Θ(n)` | `Θ(1)` | `Θ(n)` |
| `Θ(n)` | `Θ(1/n)` | `Θ(n²)` |
| `Θ(log n)` | `Θ(1/log n)` | `Θ(log² n)` |

Không thể đánh giá thuật toán chỉ bằng chi phí một lần thử. Một bước thử `O(1)` nhưng chỉ thành công với xác suất `1/n` sẽ cần thời gian kỳ vọng `Θ(n)`.

## 5. Chi phí thất bại và thành công có thể khác nhau

Trong nhiều thuật toán, một lần thử thất bại có thể dừng sớm, còn lần thử thành công phải thực hiện thêm bước xác minh hoặc hoàn tất kết quả. Gọi:

- `c_f` là chi phí của một lần thử thất bại.
- `c_s` là chi phí của lần thử thành công.
- `p` là xác suất thành công của mỗi lần thử độc lập.

Số lần thất bại kỳ vọng là `(1-p)/p`. Vì vậy, nếu mọi lần thất bại tốn `c_f` và lần thành công cuối tốn `c_s`, tổng chi phí kỳ vọng là:

\[
\boxed{\mathbb{E}[T]
 =\frac{1-p}{p}c_f+c_s}
\]

Nếu có thêm chi phí khởi tạo `c_0` chỉ trả một lần, ta cộng thêm `c_0`:

\[
\mathbb{E}[T]=c_0+\frac{1-p}{p}c_f+c_s
\]

### Ví dụ

Một thuật toán sinh ứng viên tốn `3` đơn vị thời gian. Nếu ứng viên không hợp lệ, kiểm tra thất bại thêm `1` đơn vị; nếu hợp lệ, bước xác minh cuối tốn `4` đơn vị. Khi đó `c_f=4`, `c_s=7` (gồm sinh ứng viên và xác minh thành công). Với `p=1/5`:

\[
\mathbb{E}[T]=\frac{4/5}{1/5}\cdot4+7
           =4\cdot4+7=23
\]

Nếu dùng một chi phí cố định cho mọi lần thử, cần bảo đảm chi phí đó đã bao gồm đúng các thao tác tương ứng. Không nên cộng bước sinh ứng viên hai lần khi đã gộp nó vào `c_f` và `c_s`.

## 6. Công thức tổng quát khi chi phí và kết quả cùng ngẫu nhiên

Giả sử mỗi lần thử độc lập và có cùng phân phối. Gọi `C` là chi phí của một lần thử, có thể phụ thuộc vào việc lần thử đó thành công hay thất bại. Gọi `T` là tổng chi phí đến khi thành công.

Ta luôn trả chi phí `C` cho lần thử đầu. Nếu lần đầu thất bại, xác suất là `1-p` và quá trình còn lại độc lập, có kỳ vọng chi phí `E[T]` như ban đầu. Vì vậy:

\[
\mathbb{E}[T]=\mathbb{E}[C]+(1-p)\mathbb{E}[T]
\]

Suy ra:

\[
\boxed{\mathbb{E}[T]=\frac{\mathbb{E}[C]}{p}}
\]

Ở đây `E[C]` là chi phí trung bình của một lần thử chưa biết kết quả, bao gồm cả trường hợp thành công và thất bại. Công thức vẫn đúng khi chi phí của một lần thử tương quan với kết quả của chính lần thử đó, miễn các cặp (chi phí, kết quả) giữa các lần thử độc lập và cùng phân phối.

Nếu chi phí thất bại và thành công là hằng số có điều kiện, ta có:

\[
\mathbb{E}[C]=(1-p)c_f+pc_s
\]

Thay vào:

\[
\mathbb{E}[T]
 =\frac{(1-p)c_f+pc_s}{p}
 =\frac{1-p}{p}c_f+c_s
\]

Kết quả trùng với cách đếm số lần thất bại và một lần thành công cuối cùng.

## 7. Ví dụ thực tế: rejection sampling

Giả sử cần sinh một số nguyên đều trong đoạn `0` đến `N-1`, nhưng nguồn ngẫu nhiên cung cấp số nguyên đều trong đoạn `0` đến `2^b-1`, với:

\[
b=\lceil\log_2N\rceil
\]

Ta có thể lấy mẫu `X` từ miền nguồn. Nếu `X<N`, chấp nhận; nếu `X≥N`, loại bỏ và thử lại:

```python
import secrets

def uniform_below(n):
    if n <= 0:
        raise ValueError("n must be positive")
    if n == 1:
        return 0

    bits = (n - 1).bit_length()
    while True:
        x = secrets.randbits(bits)
        if x < n:
            return x
```

Mỗi mẫu đều trên `2^b` giá trị. Xác suất chấp nhận là:

\[
p=\frac{N}{2^b}
\]

Với `N>1` và `b=ceil(log₂N)`, ta có `2^{b-1}<N≤2^b`, nên:

\[
\frac12<p\leq1
\]

Số lần lấy mẫu kỳ vọng là:

\[
\mathbb{E}[N_{trials}]=\frac{2^b}{N}<2
\]

Mỗi giá trị trong `0,...,N-1` có cùng xác suất được sinh ra ở một lần thử. Khi điều kiện chấp nhận được thỏa, phân phối có điều kiện của giá trị được chấp nhận là đều trên đoạn đích. Vì vậy, thuật toán vừa chính xác về phân phối vừa có số lần thử kỳ vọng nhỏ hơn `2`.

Ví dụ này cho thấy thử lại không nhất thiết làm thuật toán chậm: nếu xác suất thành công được chặn dưới bởi một hằng số dương, chi phí kỳ vọng chỉ lớn hơn chi phí một lần thử một hệ số hằng số.

## 8. Xác suất thành công phụ thuộc đầu vào

Trong thuật toán, xác suất thành công thường phụ thuộc đầu vào `x`. Ta nên viết `p(x)` thay vì một hằng số chung. Khi đó:

\[
\mathbb{E}[N\mid x]=\frac{1}{p(x)}
\]

Nếu muốn bảo đảm thời gian kỳ vọng trong trường hợp xấu nhất cho mọi đầu vào có kích thước `n`, cần một cận dưới đồng đều:

\[
\forall x\in I_n:\quad p(x)\geq p_{min}(n)>0
\]

Khi chi phí mỗi lần thử không vượt quá `c(n)`, ta có:

\[
\max_{x\in I_n}\mathbb{E}[T(x)]
 =O\left(\frac{c(n)}{p_{min}(n)}\right)
\]

Biết xác suất trung bình theo một phân phối đầu vào không đủ để kết luận cận worst-case expected time. Có thể có một số đầu vào mà `p(x)` rất nhỏ, khiến thời gian kỳ vọng trên những đầu vào đó rất lớn.

## 9. Khi xác suất thành công thay đổi theo lần thử

Nếu xác suất thành công ở lần `i` là `p_i` và các kết quả thử độc lập, xác suất thất bại trong `k` lần đầu là:

\[
P(N>k)=\prod_{i=1}^{k}(1-p_i)
\]

Kỳ vọng số lần thử có thể tính bằng tổng xác suất còn phải thực hiện lần tiếp theo:

\[
\mathbb{E}[N]
 =\sum_{k=0}^{\infty}P(N>k)
 =1+(1-p_1)+(1-p_1)(1-p_2)+\cdots
\]

Nếu `p_i≥p_min>0` cho mọi lần thử và mọi lịch sử thất bại có thể có, xác suất còn chạy sau `k` lần không vượt `(1-p_min)^k`. Do đó:

\[
\mathbb{E}[N]\leq\sum_{k=0}^{\infty}(1-p_{min})^k
 =\frac1{p_{min}}
\]

Kết luận này còn đúng trong mô hình thích nghi nếu xác suất thành công có điều kiện ở mỗi lần thử, sau mọi lịch sử chưa thành công, luôn ít nhất `p_min`. Khi đó không cần giả định các biến kết quả độc lập vô điều kiện; cận xác suất được chứng minh tuần tự bằng xác suất có điều kiện.

Nếu xác suất thành công có thể tiến về `0` theo số lần thử hoặc theo lịch sử, cần đánh giá trực tiếp chuỗi xác suất sống sót. Chỉ biết mỗi lần thử có xác suất thành công dương riêng lẻ chưa chắc đủ để bảo đảm kỳ vọng số lần thử hữu hạn.

## 10. Khi các lần thử phụ thuộc nhau

Công thức hình học `P(N>k)=(1-p)^k` đòi hỏi xác suất thất bại ở mỗi bước, có điều kiện theo các lần trước, vẫn bằng `1-p`. Nếu kết quả trước thay đổi trạng thái hoặc tập lựa chọn, các lần thử có thể phụ thuộc.

Trong trường hợp tổng quát, dùng xác suất có điều kiện:

\[
P(N>k)=\prod_{i=1}^{k}
P(\text{lần }i\text{ thất bại}\mid
  \text{các lần }1,\ldots,i-1\text{ thất bại})
\]

Nếu mọi xác suất thành công có điều kiện đều ít nhất `p_min`, ta vẫn có:

\[
P(N>k)\leq(1-p_{min})^k
\]

và `E[N]≤1/p_min`. Nếu không có cận dưới như vậy, phải phân tích riêng. Ví dụ, một thuật toán chọn ứng viên nhưng không đặt lại trạng thái sau thất bại có thể liên tục quay lại cùng vùng không có lời giải; các lần thử tiếp theo không còn tương đương lần đầu.

Một cách khắc phục là khôi phục trạng thái, lấy seed mới hoặc thiết kế phép thử sao cho sau mỗi thất bại, điều kiện xác suất thành công vẫn được bảo đảm. Việc reset cũng có chi phí và cần đưa vào `c_i`.

## 11. Giới hạn số lần thử và ngân sách thời gian

Một thuật toán có thể giới hạn tối đa `k` lần thử để tránh thời gian chạy không bị chặn. Khi đó, thuật toán trả về thành công nếu tìm được ứng viên trong `k` lần; nếu không, trả về trạng thái thất bại hoặc chưa xác định.

Với chi phí mỗi lần thử cố định `c`, số lần thử thực hiện là `min(N,k)`. Kỳ vọng:

\[
\mathbb{E}[\min(N,k)]
 =\sum_{i=1}^{k}P(N\geq i)
 =\sum_{i=0}^{k-1}(1-p)^i
 =\frac{1-(1-p)^k}{p}
\]

Vì vậy:

\[
\mathbb{E}[T_k]
 =c\frac{1-(1-p)^k}{p}
\]

Xác suất thuật toán trả về “không thành công trong ngân sách” là `(1-p)^k`. Ta có một đánh đổi rõ ràng:

- Tăng `k` làm xác suất không tìm được lời giải giảm.
- Tăng `k` cũng làm thời gian và số tài nguyên tối đa tăng.
- Với `k` hữu hạn, thuật toán có thời gian tối đa bị chặn nếu chi phí mỗi lần thử cũng có cận.

Đây là lựa chọn phù hợp khi hệ thống cần giới hạn độ trễ, nhưng kết quả không còn là bảo đảm chắc chắn tìm được lời giải.

## 12. Thử lại và bảo đảm đúng đắn

Thử lại an toàn nhất khi thuật toán có thể xác định chắc chắn một lần thử thành công hay thất bại. Ví dụ, nó sinh một ứng viên rồi kiểm tra ứng viên bằng bộ xác minh tất định. Nếu xác minh thành công, thuật toán trả về chứng cứ hợp lệ; nếu thất bại, nó thử lại.

Nếu bộ xác minh có thể chấp nhận nhầm ứng viên sai, lặp lại không tự động cải thiện tính đúng đắn. Ngược lại, nếu mỗi lần thử có xác suất dương tạo ra một câu trả lời sai nhưng được chấp nhận, xác suất cuối cùng chấp nhận sai có thể tăng theo số lần thử. Vì vậy, cần phân biệt:

- **Thất bại có thể phát hiện:** thuật toán biết ứng viên không hợp lệ và thử lại.
- **Lỗi không phát hiện:** thuật toán có thể chấp nhận kết quả sai.
- **Thành công được chứng nhận:** có bộ kiểm tra bảo đảm kết quả trả về thỏa điều kiện bài toán.

Một thuật toán Las Vegas thường luôn trả kết quả đúng nhưng thời gian ngẫu nhiên. Một thuật toán Monte Carlo có thời gian được chặn nhưng có xác suất trả lời sai. Vòng lặp “thử đến khi verifier chấp nhận” có thể tạo thuật toán Las Vegas nếu verifier không chấp nhận sai và xác suất thành công dương trên mọi đầu vào hợp lệ.

## 13. Điều kiện kết thúc: chắc chắn, gần chắc chắn và kỳ vọng hữu hạn

Ba phát biểu sau khác nhau:

1. **Có giới hạn số lần thử:** thuật toán dừng sau tối đa `k` lần, nhưng có thể trả về thất bại.
2. **Kết thúc gần chắc chắn (almost surely):** xác suất thuật toán không bao giờ thành công bằng `0`.
3. **Kỳ vọng thời gian hữu hạn:** `E[T]<∞`.

Trong mô hình hình học với `p>0`, ta có:

\[
P(N=\infty)=\lim_{k\to\infty}(1-p)^k=0
\]

Do đó thuật toán kết thúc gần chắc chắn. Đồng thời `E[N]=1/p<∞`, nên số lần thử kỳ vọng hữu hạn. Tuy nhiên, không có cận hữu hạn cố định cho số lần thử trong mọi lần chạy: với mọi `k`, xác suất cần nhiều hơn `k` lần vẫn là `(1-p)^k>0` nếu `p<1`.

Một quá trình có thể kết thúc gần chắc chắn nhưng kỳ vọng thời gian vẫn vô hạn nếu đuôi phân phối giảm đủ chậm. Vì vậy, chỉ chứng minh xác suất cuối cùng kết thúc bằng `1` chưa đủ để kết luận thời gian kỳ vọng hữu hạn.

## 14. Quy trình phân tích một thuật toán thử lại

Khi gặp vòng lặp thử đến khi thành công, hãy làm theo các bước:

1. **Định nghĩa thành công.** Điều kiện nào khiến thuật toán dừng và trả kết quả?
2. **Cố định đầu vào.** Xác suất đang xét áp dụng cho một đầu vào hay lấy trung bình trên phân phối đầu vào?
3. **Tính xác suất thành công.** Gọi `p` hoặc `p_i`; xác định phân phối và điều kiện của từng lần thử.
4. **Kiểm tra độc lập hoặc xác suất có điều kiện.** Không dùng phân phối hình học nếu kết quả trước làm thay đổi xác suất bước sau mà chưa chứng minh điều kiện thích hợp.
5. **Đo chi phí một lần thử.** Tách chi phí khởi tạo, tạo ứng viên, kiểm tra thất bại và hoàn tất thành công.
6. **Tính số lần thử kỳ vọng.** Dùng `1/p` trong mô hình hình học hoặc tổng xác suất sống sót trong mô hình tổng quát.
7. **Tính thời gian kỳ vọng.** Kết hợp chi phí với số lần thử; nếu chi phí tương quan với kết quả, dùng `E[C]/p` khi các lần thử độc lập cùng phân phối.
8. **Kiểm tra xác suất đuôi và ngân sách.** Nếu cần giới hạn độ trễ, chọn `k` theo xác suất thất bại tối đa `δ`.
9. **Chứng minh tính đúng đắn.** Xác minh thuật toán không chấp nhận kết quả sai và có xác suất thành công dương.

## 15. Những lỗi thường gặp

- **Chỉ tính chi phí một lần thử:** phải nhân với số lần thử kỳ vọng hoặc tính tổng chi phí theo từng lần.
- **Dùng `1/p` khi `p` thay đổi:** công thức hình học chỉ áp dụng khi xác suất thành công có điều kiện giữ cố định; nếu không, phải dùng xác suất sống sót.
- **Giả định các lần thử độc lập mà không kiểm tra reset:** trạng thái còn lại sau thất bại có thể làm thay đổi phân phối.
- **Nhầm kỳ vọng với giới hạn số lần thử:** `E[N]=5` không bảo đảm mọi lần chạy dừng sau năm lần.
- **Bỏ qua chi phí thành công khác chi phí thất bại:** cần tính số lần thất bại kỳ vọng và một lần thành công cuối.
- **Lấy xác suất trung bình trên đầu vào để kết luận worst-case:** cần cận dưới `p_min` cho mọi đầu vào thuộc phạm vi bảo đảm.
- **Cho rằng kết thúc gần chắc chắn đồng nghĩa có kỳ vọng hữu hạn:** cần kiểm tra đuôi phân phối.
- **Lặp lại một phép kiểm tra có thể chấp nhận sai:** số lần lặp có thể làm xác suất chấp nhận sai tăng.
- **Không tính chi phí reset hoặc lấy seed mới:** thao tác chuẩn bị lại cũng thuộc chi phí mỗi vòng.

Với các lần thử độc lập có xác suất thành công cố định `p`, số lần thử đến thành công có kỳ vọng `1/p`, và xác suất chưa thành công sau `k` lần là `(1-p)^k`. Nếu chi phí một lần thử là `c`, thời gian kỳ vọng là `c/p`; nếu chi phí thành công và thất bại khác nhau, phải tính riêng hai loại. Khi xác suất thay đổi hoặc các lần thử phụ thuộc, hãy dùng xác suất có điều kiện và tổng xác suất còn phải thử. Cuối cùng, cần chứng minh cả xác suất thành công dương lẫn khả năng kiểm tra kết quả để bảo đảm thuật toán dừng và trả lời đúng theo yêu cầu.
