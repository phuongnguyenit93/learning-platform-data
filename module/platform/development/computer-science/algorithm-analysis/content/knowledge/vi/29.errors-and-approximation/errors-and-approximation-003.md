# Sai số cộng khác với sai số nhân

Khi một thuật toán trả về giá trị xấp xỉ `x̂` cho giá trị đúng `x`, ta cần nói rõ sai lệch được đo theo thang nào. **Sai số cộng** (*additive error*) giới hạn độ chênh tuyệt đối `|x̂-x|`. **Sai số nhân** (*multiplicative error*) giới hạn độ chênh tương đối theo độ lớn của giá trị đúng, thường viết `|x̂-x|≤ε|x|` khi `x≠0`.

Hai bảo đảm này trả lời những câu hỏi khác nhau. Sai số cộng phù hợp khi một lượng sai lệch cố định có ý nghĩa, chẳng hạn sai số vị trí không quá một milimét. Sai số nhân phù hợp khi chất lượng cần giữ theo tỷ lệ, chẳng hạn sai số không quá một phần trăm bất kể đại lượng ở thang lớn hay nhỏ. Một sai số cộng nhỏ có thể rất lớn theo tỷ lệ đối với giá trị gần `0`; một sai số nhân lại không xác định khi giá trị đúng bằng `0`.

Bài học này định nghĩa hai loại sai số, so sánh bằng ví dụ, phân tích cách sai số cộng và sai số nhân truyền qua phép cộng/nhân, rồi liên hệ với làm tròn số thực và bảo đảm xấp xỉ của thuật toán tối ưu. Ta cũng xem xét cách chọn dung sai hỗn hợp khi dữ liệu có nhiều thang độ lớn.

## 1. Giá trị đúng và giá trị xấp xỉ

Gọi `x` là giá trị đúng theo đặc tả toán học và `x̂` là kết quả thuật toán trả về. Sai số có dấu là:

\[
e=\hat{x}-x.
\]

Sai số có dấu cho biết kết quả cao hơn hay thấp hơn giá trị đúng. Khi chỉ quan tâm độ lớn sai lệch, ta dùng:

\[
|e|=|\hat{x}-x|.
\]

Ví dụ, nếu giá trị đúng là `12.5` và thuật toán trả về `12.48`, sai số có dấu là `-0.02` và sai số tuyệt đối là `0.02`.

Trước khi đưa ra một bảo đảm sai số, cần xác định:

- `x` là giá trị đúng nào: kết quả toán học, kết quả đo hay nghiệm tối ưu.
- `x̂` được biểu diễn trong đơn vị nào.
- Sai số được đo theo độ chênh tuyệt đối, tỷ lệ hay một thước đo khác.
- Bảo đảm đúng với mọi đầu vào, theo phân phối xác suất hay trong một miền đầu vào giới hạn.

## 2. Sai số cộng (additive error)

Sai số cộng giới hạn độ chênh tuyệt đối giữa kết quả xấp xỉ và giá trị đúng. Với dung sai `ε≥0`:

\[
\boxed{|\hat{x}-x|\le\epsilon.}
\]

Điều này tương đương:

\[
x-\epsilon\le\hat{x}\le x+\epsilon.
\]

Khoảng cho phép có độ rộng `2ε`, không phụ thuộc vào độ lớn của `x`.

### 2.1. Ví dụ đo khoảng cách

Một cảm biến đo khoảng cách có sai số tuyệt đối không quá `0.5 mm`:

\[
|\hat{x}-x|\le0.5\text{ mm}.
\]

Nếu vật ở cách cảm biến `10 m`, mức sai lệch này rất nhỏ so với khoảng cách. Nếu vật chỉ cách `0.2 mm`, cùng một dung sai có thể lớn hơn chính giá trị cần đo.

### 2.2. Khi nào sai số cộng phù hợp?

Sai số cộng thường phù hợp khi:

- Đơn vị đo có ý nghĩa trực tiếp, như mét, giây hoặc độ C.
- Yêu cầu là không vượt một độ lệch cố định.
- Giá trị đúng có thể bằng `0` hoặc gần `0`.
- Ứng dụng có ngưỡng dung sai tuyệt đối, chẳng hạn vị trí không lệch quá `1 cm`.

Sai số cộng không tự bảo đảm độ chính xác tương đối. Với giá trị rất lớn, cùng một `ε` có thể gần như không đáng kể; với giá trị rất nhỏ, nó có thể quá lớn.

## 3. Sai số nhân (multiplicative error)

Với `x≠0`, sai số tương đối là:

\[
\boxed{e_{rel}=\frac{|\hat{x}-x|}{|x|}.}
\]

Sai số nhân giới hạn sai số tương đối:

\[
\boxed{|\hat{x}-x|\le\epsilon|x|.}
\]

Nếu `x>0` và `0≤ε<1`, ta có:

\[
(1-\epsilon)x\le\hat{x}\le(1+\epsilon)x.
\]

Nói cách khác, kết quả xấp xỉ nằm trong khoảng tỷ lệ quanh giá trị đúng. Khi `ε=0.01`, sai lệch không quá `1%` giá trị đúng.

### 3.1. Ví dụ sai số một phần trăm

Giả sử thuật toán ước lượng một dung lượng với sai số tương đối không quá `1%`:

\[
|\hat{x}-x|\le0.01|x|.
\]

Nếu `x=1000`, sai số tuyệt đối cho phép là `10`. Nếu `x=0.1`, sai số tuyệt đối cho phép chỉ là `0.001`. Dung sai thay đổi theo thang giá trị nhưng tỷ lệ sai lệch được giữ cố định.

### 3.2. Khi nào sai số nhân phù hợp?

Sai số nhân phù hợp khi:

- Chất lượng cần được đánh giá theo tỷ lệ phần trăm.
- Giá trị có thể thay đổi qua nhiều bậc độ lớn.
- Một sai lệch `1` có ý nghĩa khác nhau tùy giá trị nền.
- Ta muốn bảo đảm kết quả xấp xỉ nằm trong một hệ số gần giá trị đúng.

Ví dụ thường gặp là ước lượng số lượng lớn, khoảng cách, năng lượng, chi phí hoặc giá trị mục tiêu không âm.

## 4. Hai loại sai số không thể thay thế nhau

Giả sử `x=1000` và `x̂=1000.5`:

\[
|\hat{x}-x|=0.5,
\qquad
e_{rel}=0.0005=0.05\%.
\]

Sai số cộng là `0.5`; sai số nhân là `0.05%`.

Nếu `x=0.01` và `x̂=0.51`:

\[
|\hat{x}-x|=0.5,
\qquad
e_{rel}=50=5000\%.
\]

Cùng sai số cộng `0.5` nhưng sai số tương đối rất khác.

| Giá trị đúng `x` | Giá trị xấp xỉ `x̂` | Sai số cộng | Sai số tương đối |
|---:|---:|---:|---:|
| `1000` | `1000.5` | `0.5` | `0.05%` |
| `0.01` | `0.51` | `0.5` | `5000%` |
| `0` | `0.5` | `0.5` | Không xác định |

Vì vậy, một phát biểu “sai số nhỏ hơn `0.5`” chưa đủ để biết kết quả có tốt hay không nếu chưa biết thang giá trị và tiêu chí ứng dụng.

## 5. Quan hệ giữa sai số cộng và sai số nhân

Nếu biết `x≠0` và có cận sai số cộng:

\[
|\hat{x}-x|\le\epsilon_a,
\]

thì sai số tương đối bị chặn bởi:

\[
e_{rel}\le\frac{\epsilon_a}{|x|}.
\]

Ngược lại, nếu có cận sai số nhân:

\[
|\hat{x}-x|\le\epsilon_r|x|,
\]

thì có cận sai số cộng phụ thuộc `x`:

\[
|\hat{x}-x|\le\epsilon_r|x|.
\]

Do đó:

- Cận cộng cho cận nhân khi biết giá trị đúng không quá gần `0`.
- Cận nhân cho cận cộng nếu ta biết giới hạn trên của `|x|`.
- Không thể suy ra một cận nhân hữu ích từ cận cộng cố định nếu `x` có thể tiến sát `0`.

## 6. Giá trị đúng bằng 0 và vùng gần 0

Sai số tương đối:

\[
\frac{|\hat{x}-x|}{|x|}
\]

không xác định khi `x=0`. Khi `x` rất nhỏ, mẫu số nhỏ khiến sai số tương đối rất lớn ngay cả khi sai số tuyệt đối nhỏ.

Ví dụ, nếu `x=10^{-12}` và `x̂=2\cdot10^{-12}`, sai số tuyệt đối là `10^{-12}` nhưng sai số tương đối là `100%`.

Trong những trường hợp này, nên dùng một trong các cách:

- Đặt cận sai số cộng.
- Dùng dung sai hỗn hợp gồm phần tuyệt đối và phần tương đối.
- Đổi thang đo hoặc biểu diễn đại lượng nếu điều đó phù hợp với bài toán.

Một tiêu chí thực tế thường dùng là:

\[
\boxed{|\hat{x}-x|\le\epsilon_{abs}+\epsilon_{rel}|x|.}
\]

Khi `x` gần `0`, thành phần `ε_abs` chi phối. Khi `|x|` lớn, thành phần `ε_rel|x|` chi phối. Cần chọn hai dung sai theo yêu cầu ứng dụng, không dùng một cặp mặc định cho mọi bài toán.

## 7. Sai số cộng khi cộng nhiều giá trị

Giả sử mỗi giá trị `x_i` được xấp xỉ bởi `x̂_i` và:

\[
|\hat{x}_i-x_i|\le\epsilon_i.
\]

Nếu cộng các giá trị xấp xỉ:

\[
\hat{S}=\sum_{i=1}^{n}\hat{x}_i,
\qquad
S=\sum_{i=1}^{n}x_i,
\]

thì bất đẳng thức tam giác cho:

\[
\begin{aligned}
|\hat{S}-S|
&=\left|\sum_{i=1}^{n}(\hat{x}_i-x_i)\right|\\
&\le\sum_{i=1}^{n}|\hat{x}_i-x_i|\\
&\le\boxed{\sum_{i=1}^{n}\epsilon_i}.
\end{aligned}
\]

Với cùng dung sai `ε` cho mỗi phần tử:

\[
|\hat{S}-S|\le n\epsilon.
\]

Đây là cận cộng: các sai số cùng dấu có thể cộng dồn. Nếu có thông tin về dấu, tính độc lập hoặc tính chất thống kê của sai số, ta có thể chứng minh cận tốt hơn, nhưng không được tự giả định các sai số triệt tiêu nhau.

### 7.1. Ví dụ

Một chương trình cộng `100` số đo, mỗi số có sai số tuyệt đối không quá `0.01`. Cận tổng quát cho sai số tổng là:

\[
|\hat{S}-S|\le100\cdot0.01=1.
\]

Nếu ứng dụng yêu cầu sai số tổng không quá `0.1`, ta cần giảm sai số từng số đo, dùng thông tin bổ sung về sai số hoặc thay đổi cách tính.

## 8. Sai số nhân khi nhân các giá trị

Giả sử các giá trị xấp xỉ có dạng:

\[
\hat{x}=x(1+\delta_x),
\qquad
\hat{y}=y(1+\delta_y),
\]

với:

\[
|\delta_x|\le\epsilon_x,
\qquad
|\delta_y|\le\epsilon_y.
\]

Khi nhân:

\[
\hat{x}\hat{y}
=xy(1+\delta_x)(1+\delta_y).
\]

Sai số tương đối của tích là:

\[
\begin{aligned}
\frac{|\hat{x}\hat{y}-xy|}{|xy|}
&=|\delta_x+\delta_y+\delta_x\delta_y|\\
&\le\epsilon_x+\epsilon_y+\epsilon_x\epsilon_y.
\end{aligned}
\]

Vì vậy:

\[
\boxed{e_{rel,product}\le\epsilon_x+\epsilon_y+\epsilon_x\epsilon_y.}
\]

Với các sai số nhỏ, tích `ε_xε_y` thường nhỏ hơn hai thành phần bậc nhất, nên có thể dùng trực giác gần đúng `ε_x+ε_y`. Nhưng khi cần chứng minh cận, phải giữ số hạng tích hoặc chứng minh nó có thể bỏ qua.

### 8.1. Nhiều thừa số

Nếu:

\[
\hat{x}_i=x_i(1+\delta_i),\qquad |\delta_i|\le\epsilon_i,
\]

thì:

\[
\frac{\prod_i\hat{x}_i}{\prod_i x_i}
=\prod_i(1+\delta_i).
\]

Với `ε_i<1`, cận trên cho độ lớn sai lệch tương đối có thể suy ra từ:

\[
\left|\prod_{i=1}^{n}(1+\delta_i)-1\right|
\le\prod_{i=1}^{n}(1+\epsilon_i)-1.
\]

Nếu mọi `ε_i=ε`, cận là `(1+ε)^n-1`. Với `ε` nhỏ và `nε` không quá lớn, biểu thức này xấp xỉ `nε`; sai số nhân có thể tăng theo số phép nhân.

## 9. Phép trừ và hiện tượng triệt tiêu

Phép trừ có thể biến sai số đầu vào nhỏ thành sai số tương đối lớn của kết quả. Xét:

\[
z=x-y.
\]

Nếu `x` và `y` gần nhau, `z` rất nhỏ so với từng toán hạng. Một sai lệch nhỏ trong `x` hoặc `y` có thể chiếm tỷ lệ lớn so với `z`.

Ví dụ:

\[
x=1000.01,\qquad y=1000.00,
\qquad z=0.01.
\]

Nếu các toán hạng được lưu với sai số tuyệt đối cỡ `0.01`, kết quả `z` có thể bị sai hoàn toàn hoặc có sai số tương đối rất lớn.

Đây là hiện tượng triệt tiêu (*cancellation*). Nó không có nghĩa mọi phép trừ đều không ổn định; vấn đề xuất hiện khi hai giá trị gần nhau và kết quả đúng nhỏ so với các toán hạng.

Với sai số cộng đầu vào `|Δx|≤ε_x`, `|Δy|≤ε_y`, sai số tuyệt đối của hiệu bị chặn bởi:

\[
|(x+\Delta x)-(y+\Delta y)-(x-y)|
\le\epsilon_x+\epsilon_y.
\]

Nhưng sai số tương đối của hiệu có cận:

\[
e_{rel}\le\frac{\epsilon_x+\epsilon_y}{|x-y|},
\]

và có thể rất lớn khi `|x-y|` nhỏ.

## 10. Sai số làm tròn trong số học dấu phẩy động

Máy tính biểu diễn số thực bằng số bit hữu hạn. Trong mô hình dấu phẩy động chuẩn, với một phép toán cơ bản `op` và kết quả không tràn/không rơi vào vùng dưới chuẩn, ta thường dùng mô hình:

\[
fl(a\ op\ b)=(a\ op\ b)(1+\delta),
\qquad |\delta|\le u,
\]

trong đó `u` là unit roundoff, phụ thuộc định dạng số và quy tắc làm tròn.

Mô hình này biểu diễn sai số nhân cục bộ của một phép toán. Sau nhiều phép toán, sai số có thể tích lũy. Với `k` phép toán liên tiếp và `ku<1`, một hệ số thường dùng là:

\[
\gamma_k=\frac{ku}{1-ku}.
\]

Trong các phân tích phù hợp, `γ_k` giúp chặn sai số tương đối tích lũy. Cần kiểm tra điều kiện áp dụng, vì tràn số, underflow, phép toán đặc biệt hoặc triệt tiêu có thể làm mô hình đơn giản không còn đủ.

### 10.1. Cộng nhiều số trong dấu phẩy động

Khi cộng tuần tự `n` số, sai số làm tròn của từng phép cộng có thể tích lũy. Một dạng cận tuyệt đối thường gặp trong mô hình chuẩn là:

\[
|fl(\sum_{i=1}^{n}x_i)-\sum_{i=1}^{n}x_i|
\le\gamma_{n-1}\sum_{i=1}^{n}|x_i|.
\]

Nếu tổng đúng gần `0` do các số dương và âm triệt tiêu, sai số tương đối so với tổng có thể rất lớn dù cận tuyệt đối vẫn nhỏ so với tổng độ lớn các số hạng.

## 11. Sai số của thuật toán và độ nhạy của bài toán

Kết quả tính toán có thể sai do hai nguồn khác nhau:

- **Độ nhạy của bài toán:** thay đổi nhỏ ở dữ liệu đầu vào làm kết quả đúng thay đổi nhiều.
- **Độ ổn định của thuật toán:** các phép tính nội bộ có khuếch đại sai số quá mức hay không.

Một bài toán nhạy có thể khó giải chính xác ngay cả với thuật toán ổn định. Một thuật toán không ổn định có thể cho kết quả kém dù bài toán gốc không quá nhạy.

Trong phân tích số, số điều kiện (*condition number*) thường mô tả độ nhạy. Sai số tiến (*forward error*) đo độ chênh giữa kết quả tính được và kết quả đúng; sai số lùi (*backward error*) hỏi kết quả tính được có phải nghiệm chính xác của một bài toán hơi nhiễu hay không.

Hai khái niệm này giúp giải thích vì sao sai số cộng/nhân của các phép toán riêng lẻ chưa đủ để kết luận chất lượng cuối cùng: còn phải xét cấu trúc bài toán và cách thuật toán kết hợp các phép toán.

## 12. Sai số trong thuật toán xấp xỉ tối ưu

Trong thuật toán xấp xỉ, `x` có thể là giá trị tối ưu `OPT`, còn `x̂` là giá trị mục tiêu của nghiệm thuật toán tìm được. Với bài toán tối thiểu hóa và `OPT>0`, bảo đảm nhân thường có dạng:

\[
\boxed{OPT\le ALG\le(1+\epsilon)OPT.}
\]

Nghiệm trả về không tốt hơn tối ưu, nhưng chi phí không vượt quá `1+ε` lần tối ưu.

Với bài toán tối đa hóa có giá trị không âm, một dạng bảo đảm thường dùng là:

\[
\boxed{ALG\ge(1-\epsilon)OPT.}
\]

Đây là bảo đảm nhân vì chất lượng được đo theo tỷ lệ với `OPT`.

### 12.1. Bảo đảm cộng

Một thuật toán xấp xỉ cũng có thể đưa ra bảo đảm cộng. Với bài toán tối thiểu hóa:

\[
ALG\le OPT+\epsilon.
\]

Sai lệch tuyệt đối không vượt `ε`, nhưng tỷ lệ `ALG/OPT` có thể rất lớn nếu `OPT` gần `0`.

### 12.2. Ví dụ

Giả sử một bài toán tối thiểu hóa có `OPT=1000`:

- Bảo đảm nhân `1.05` cho phép `ALG≤1050`.
- Bảo đảm cộng `5` cũng cho `ALG≤1005`.

Nếu `OPT=0.01`:

- Bảo đảm nhân `1.05` cho phép `ALG≤0.0105`.
- Bảo đảm cộng `5` chỉ cho `ALG≤5.01`, có thể quá lỏng.

Vì vậy, với mục tiêu không âm có thể rất nhỏ, bảo đảm nhân thường có ý nghĩa hơn; với bài toán mà một sai lệch tuyệt đối cố định được chấp nhận, bảo đảm cộng có thể phù hợp hơn.

## 13. Kết hợp sai số cộng và nhân

Trong nhiều ứng dụng, ta cần dung sai hỗn hợp:

\[
|\hat{x}-x|\le\epsilon_{abs}+\epsilon_{rel}|x|.
\]

Phần cộng xử lý vùng gần `0`; phần nhân xử lý các giá trị có độ lớn lớn. Cách này hữu ích khi dữ liệu có nhiều bậc độ lớn hoặc kết quả có thể đổi dấu.

Ví dụ, nếu:

\[
\epsilon_{abs}=10^{-8},\qquad
\epsilon_{rel}=10^{-5},
\]

thì với `x=1000`, dung sai là xấp xỉ `0.01000001`; với `x=10^{-10}`, dung sai gần `10^{-8}`. Phần tuyệt đối bảo đảm vùng nhỏ không bị đánh giá bằng một tỷ lệ không ổn định.

Khi dùng tiêu chí hỗn hợp, cần ghi rõ hai tham số, đơn vị của `ε_abs` và cách chọn `ε_rel`. Không nên gọi chung là “sai số 1%” nếu vẫn có một thành phần tuyệt đối đáng kể.

## 14. Chọn loại sai số cho bài toán

| Tình huống | Bảo đảm phù hợp | Lý do |
|---|---|---|
| Vị trí không lệch quá `1 mm` | Cộng | Đơn vị tuyệt đối có ý nghĩa |
| Ước lượng giá trị thay đổi từ `0.001` đến `10^9` | Nhân hoặc hỗn hợp | Cần giữ chất lượng theo tỷ lệ |
| Kết quả đúng có thể bằng `0` | Cộng hoặc hỗn hợp | Sai số tương đối không xác định tại `0` |
| Chi phí nghiệm không quá `1.1×OPT` | Nhân | Bảo đảm theo tỷ lệ với tối ưu |
| Tổng nhiều phép đo có dung sai tuyệt đối | Cộng | Sai số từng thành phần có thể cộng dồn |
| Tích của nhiều giá trị gần đúng | Nhân | Sai số tương đối kết hợp theo tích các hệ số |

Lựa chọn đúng phụ thuộc vào ý nghĩa của đại lượng và yêu cầu người dùng, không chỉ phụ thuộc vào thuật toán.

## 15. Những lỗi thường gặp

- **Dùng sai số tuyệt đối để kết luận độ chính xác tương đối:** Cùng một sai số cộng có ý nghĩa khác nhau ở các thang giá trị.
- **Dùng sai số tương đối khi giá trị đúng bằng `0`:** Mẫu số bằng `0`; cần dùng sai số cộng hoặc tiêu chí hỗn hợp.
- **Cộng sai số nhân như thể chúng luôn cộng chính xác:** Khi nhân nhiều giá trị, hệ số sai số kết hợp theo tích `(1+δ_i)`.
- **Bỏ qua số hạng tích:** Với hai sai số nhân, cận có `ε_x+ε_y+ε_xε_y`; chỉ bỏ số hạng cuối khi đã chứng minh nó nhỏ.
- **Cho rằng sai số phép toán nhỏ luôn tạo kết quả tương đối chính xác:** Triệt tiêu có thể làm sai số tương đối của kết quả tăng mạnh.
- **Nhầm sai số đầu vào với sai số thuật toán:** Dữ liệu đã nhiễu và phép tính làm tròn là hai nguồn sai lệch khác nhau.
- **Nhầm sai số xấp xỉ với sai số dấu phẩy động:** Một thuật toán có thể chủ ý trả về nghiệm gần đúng dù các phép toán được thực hiện chính xác.
- **Không nêu loại bảo đảm của thuật toán xấp xỉ:** Cần nói rõ `ALG≤(1+ε)OPT`, `ALG≥(1-ε)OPT` hay `ALG≤OPT+ε`.
- **Bỏ qua đơn vị của dung sai cộng:** `0.01` mét khác `0.01` giây hoặc `0.01` đơn vị tiền.
- **Chọn dung sai hỗn hợp mà không giải thích:** Cả `ε_abs` và `ε_rel` phải phản ánh yêu cầu ứng dụng.

## 16. Quy trình phân tích sai số

Khi đánh giá một thuật toán trả về kết quả xấp xỉ, hãy thực hiện:

1. Xác định giá trị đúng `x` và kết quả tính được `x̂`.
2. Chọn thước đo: sai số cộng, sai số nhân hay dung sai hỗn hợp.
3. Kiểm tra `x` có thể bằng `0` hoặc rất gần `0` hay không.
4. Xác định sai số đến từ dữ liệu đầu vào, làm tròn hay thuật toán xấp xỉ.
5. Khi kết hợp phép cộng, dùng bất đẳng thức tam giác để chặn sai số cộng dồn.
6. Khi kết hợp phép nhân, biểu diễn mỗi giá trị dưới dạng `x(1+δ)` và nhân các hệ số sai số.
7. Kiểm tra triệt tiêu và độ nhạy của bài toán.
8. Với bài toán tối ưu, xác định bảo đảm cộng hoặc nhân theo `OPT`.
9. Nêu rõ giả định số học, miền giá trị và trường hợp tràn/underflow nếu có.
10. Diễn giải cận theo đơn vị và mức sai lệch mà ứng dụng thực sự chấp nhận.

## 17. Kết luận

Sai số cộng giới hạn độ chênh tuyệt đối `|x̂-x|`, còn sai số nhân giới hạn độ chênh theo tỷ lệ `|x̂-x|/|x|`. Sai số cộng phù hợp với dung sai có đơn vị cố định và vẫn dùng được khi giá trị đúng bằng `0`. Sai số nhân phù hợp khi cần giữ chất lượng theo tỷ lệ trên nhiều thang độ lớn, nhưng không xác định tại `0`.

Khi cộng các giá trị gần đúng, cận sai số tuyệt đối có thể cộng dồn theo tổng các dung sai. Khi nhân các giá trị gần đúng, các hệ số sai số nhân kết hợp theo tích `(1+δ_i)`. Phép trừ hai giá trị gần nhau có thể gây triệt tiêu và làm sai số tương đối của kết quả tăng lớn. Trong thuật toán xấp xỉ, cần phân biệt bảo đảm cộng `ALG≤OPT+ε` với bảo đảm nhân như `ALG≤(1+ε)OPT`.

Để chọn và chứng minh một bảo đảm sai số đúng, phải xác định giá trị nền, đơn vị, miền giá trị và cách sai số truyền qua các phép toán. Một tiêu chí hỗn hợp `ε_abs+ε_rel|x|` thường hữu ích khi kết quả có thể rất nhỏ hoặc trải trên nhiều bậc độ lớn.
