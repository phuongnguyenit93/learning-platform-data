# Quy tắc biến đổi các cận và ý nghĩa của hằng số

Khi phân tích tốc độ tăng trưởng của một hàm, ta thường bỏ qua những hệ số cố định và các phần nhỏ hơn khi đầu vào đủ lớn. Ví dụ, `3n²+7n+4` có cùng bậc tăng trưởng với `n²`; `log₂ n` và `ln n` cũng có cùng bậc tăng trưởng. Tuy nhiên, không phải mọi phép thay đổi đều vô hại: thay `n` bằng `2n` trong hàm đa thức chỉ làm thay đổi hệ số, nhưng trong hàm mũ `2ⁿ`, thay `n` bằng `2n` tạo ra `4ⁿ`, một tốc độ tăng trưởng khác.

Để biến đổi cận một cách đúng đắn, ta cần hiểu vai trò của hai hằng số trong ký hiệu tiệm cận: hằng số nhân `c` và ngưỡng `n₀`. Chúng cho phép bỏ qua một đoạn đầu hữu hạn của hàm và so sánh tốc độ tăng trưởng từ một điểm đủ lớn trở đi. Bài học này thuộc chương **Tăng trưởng hàm** của module **COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS**, nơi các cận tiệm cận được dùng để mô tả mức tăng của số phép toán và tài nguyên thuật toán.

Sau bài học, bạn có thể:

- Giải thích ý nghĩa của hằng số nhân và ngưỡng trong O, Ω và Θ.
- Chọn hoặc điều chỉnh hằng số cận mà không làm thay đổi kết luận tiệm cận.
- Dùng các bất đẳng thức để chứng minh một hàm bị chặn trên, chặn dưới hoặc bị kẹp giữa hai hàm.
- Nhận biết các phép biến đổi hợp lệ như bỏ hệ số cố định, đổi cơ số logarit và dịch đầu vào một lượng cố định.
- Phân biệt thay đổi đầu vào theo hệ số cố định đối với đa thức, logarit và hàm mũ.
- Tránh các lỗi như bỏ ngưỡng, để hằng số phụ thuộc vào n hoặc loại bỏ một hạng không phải bậc thấp hơn.

## 1. Nhắc lại định nghĩa cận tiệm cận

Trong bài này, các hàm được xét là không âm từ một ngưỡng nào đó trở đi. Với hai hàm `f(n)` và `g(n)`, ta giả sử `g(n)>0` khi n đủ lớn.

### Cận trên Big-O

Ta nói:

\[
f(n)=O(g(n))
\]

nếu tồn tại các hằng số `c>0` và số nguyên `n₀` sao cho:

\[
\boxed{0\le f(n)\le c\,g(n)\quad\text{với mọi }n\ge n_0.}
\]

Ý nghĩa: từ một ngưỡng đủ lớn, f không vượt quá một bội cố định của g.

### Cận dưới Big-Omega

Ta nói:

\[
f(n)=\Omega(g(n))
\]

nếu tồn tại `c>0` và `n₀` sao cho:

\[
\boxed{0\le c\,g(n)\le f(n)\quad\text{với mọi }n\ge n_0.}
\]

Ý nghĩa: từ một ngưỡng đủ lớn, f ít nhất bằng một bội cố định của g.

### Cận chặt Big-Theta

Ta nói:

\[
f(n)=\Theta(g(n))
\]

nếu tồn tại hai hằng số `c₁,c₂>0` và `n₀` sao cho:

\[
\boxed{0\le c_1g(n)\le f(n)\le c_2g(n)\quad\text{với mọi }n\ge n_0.}
\]

Ý nghĩa: f và g tăng trưởng cùng bậc, vì f vừa bị chặn dưới vừa bị chặn trên bởi các bội cố định của g.

| Ký hiệu | Điều cần chứng minh | Vai trò của hằng số |
|---|---|---|
| `O(g)` | `f(n)≤c g(n)` khi n đủ lớn | c là hệ số chặn trên |
| `Ω(g)` | `f(n)≥c g(n)` khi n đủ lớn | c là hệ số chặn dưới |
| `Θ(g)` | `c₁g(n)≤f(n)≤c₂g(n)` khi n đủ lớn | Hai hệ số kẹp f ở cả hai phía |

Điểm quan trọng là các bất đẳng thức chỉ cần đúng từ `n₀` trở đi. Một số giá trị nhỏ của n có thể không thỏa mà vẫn không ảnh hưởng đến kết luận tiệm cận.

## 2. Hằng số nhân c và ngưỡng n₀ có ý nghĩa gì?

Trong định nghĩa Big-O, hai hằng số có vai trò khác nhau:

- `c` điều chỉnh độ cao của hàm chặn. Chọn c lớn hơn sẽ làm cận trên rộng hơn.
- `n₀` xác định điểm bắt đầu mà từ đó bất đẳng thức phải đúng liên tục với mọi n lớn hơn hoặc bằng nó.

Hai hằng số này phải cố định đối với bài toán đang xét. Chúng có thể phụ thuộc vào các tham số được xem là cố định, nhưng không được thay đổi theo n.

### Ví dụ: chứng minh `3n²+7n+4=O(n²)`

Với `n≥1`, ta có:

\[
7n\le7n^2,\qquad4\le4n^2.
\]

Do đó:

\[
3n^2+7n+4\le3n^2+7n^2+4n^2=14n^2.
\]

Chọn `c=14` và `n₀=1`. Theo định nghĩa:

\[
3n^2+7n+4=O(n^2).
\]

Ta không cần tìm c nhỏ nhất. Bất kỳ cận trên hợp lệ nào cũng đủ để chứng minh Big-O.

### Ví dụ: chứng minh cùng hàm thuộc Θ(n²)

Với `n≥1`, các hạng `7n` và 4 không âm nên:

\[
3n^2\le3n^2+7n+4.
\]

Kết hợp với cận trên vừa chứng minh:

\[
3n^2\le3n^2+7n+4\le14n^2.
\]

Chọn `c₁=3`, `c₂=14`, `n₀=1`. Vậy:

\[
\boxed{3n^2+7n+4=\Theta(n^2).}
\]

### Có thể tăng c hoặc n₀ không?

Nếu `f(n)≤c g(n)` đúng với mọi `n≥n₀`, thì:

- Với mọi `C≥c`, bất đẳng thức `f(n)≤C g(n)` cũng đúng từ n₀ trở đi.
- Với mọi `N≥n₀`, bất đẳng thức vẫn đúng khi chỉ xét `n≥N`.

Vì vậy, cận trên có thể được nới rộng bằng cách tăng hệ số hoặc tăng ngưỡng. Đối với cận dưới, nếu `f(n)≥c g(n)` thì thay c bằng một hằng số dương nhỏ hơn hoặc bằng c vẫn giữ được cận dưới; tăng c có thể làm bất đẳng thức sai.

Với Θ, có thể tăng `c₂`, giảm `c₁` hoặc tăng `n₀` mà vẫn giữ được cận chặt, miễn các hằng số vẫn dương và thứ tự hai cận được duy trì.

## 3. Hằng số không cần tối ưu

Ký hiệu tiệm cận mô tả bậc tăng trưởng, không nhằm tìm hệ số tốt nhất. Chẳng hạn, nếu đã chứng minh:

\[
f(n)\le14n^2\quad(n\ge1),
\]

thì cũng có thể kết luận:

\[
f(n)=O(20n^2),\quad f(n)=O(100n^2).
\]

Những cận này kém chặt hơn về hệ số nhưng vẫn đúng. Trong chứng minh Big-O, chọn c đơn giản thường tốt hơn việc cố tìm c nhỏ nhất.

Tương tự, nếu `f(n)≥3n²` với mọi `n≥1`, thì cũng có thể dùng `f(n)≥n²` để chứng minh `f(n)=Ω(n²)`. Cận dưới yếu hơn vẫn hợp lệ.

### Hằng số phải độc lập với n

Không được chọn `c=n` để làm bất đẳng thức đúng, vì c trong định nghĩa phải là một hằng số cố định. Ví dụ, biểu thức:

\[
n^2\le n\cdot n
\]

đúng với mọi n, nhưng nó không chứng minh `n²=O(n)` vì hệ số ở đây chính là n và tăng theo đầu vào. Thực tế:

\[
n^2\notin O(n),
\]

vì không tồn tại một hằng số c cố định sao cho `n²≤cn` với mọi n đủ lớn.

Chia hai vế cho n dương cho thấy điều kiện đó tương đương `n≤c`; không thể đúng với mọi n không bị chặn.

## 4. Bỏ hệ số nhân cố định

Với hằng số `a>0`:

\[
\boxed{a\,g(n)=\Theta(g(n)).}
\]

Thật vậy, chọn `c₁=c₂=a` và bất kỳ ngưỡng phù hợp nào. Vì vậy:

\[
5n^2=\Theta(n^2),\qquad
0.01n^3=\Theta(n^3),\qquad
1000n=\Theta(n).
\]

Khi phân tích thuật toán, hệ số cố định thường phụ thuộc số phép toán thực hiện trong mỗi lượt. Ký hiệu Θ bỏ qua khác biệt về hệ số này để tập trung vào xu hướng tăng khi kích thước đầu vào lớn.

### Hệ số 0 là trường hợp khác

Không thể dùng quy tắc trên với `a=0` để kết luận `0=Θ(g(n))` cho một hàm g dương. Hàm 0 không có cận dưới dương theo g. Do đó điều kiện `a>0` là thiết yếu.

## 5. Bỏ các hạng bậc thấp hơn

Với đa thức có hệ số dẫn đầu dương:

\[
f(n)=a_dn^d+a_{d-1}n^{d-1}+\cdots+a_1n+a_0,
\qquad a_d>0,
\]

ta có:

\[
\boxed{f(n)=\Theta(n^d).}
\]

Khi n đủ lớn, hạng `n^d` tăng nhanh hơn các hạng có số mũ nhỏ hơn. Các hệ số và hạng bậc thấp chỉ làm thay đổi cận nhân và ngưỡng.

Ví dụ:

\[
6n^4+2n^3+9n+20=\Theta(n^4).
\]

Đây không phải là phép xóa hạng trong một đẳng thức đại số. Hai biểu thức không bằng nhau; chúng chỉ có cùng bậc tăng trưởng theo Θ.

### Khi nào không được bỏ một hạng?

Không thể bỏ một hạng nếu nó có bậc tăng trưởng bằng hoặc cao hơn hạng đang giữ. Ví dụ:

\[
n^3+5n^4=\Theta(n^4),
\]

không phải Θ(n³), vì `5n⁴` tăng nhanh hơn. Nếu hệ số dẫn đầu bằng 0, phải xác định lại hạng có bậc cao nhất thực sự khác 0.

Với các hàm không âm, tổng của hai hàm có bậc khác nhau thường có cùng bậc với hàm lớn hơn. Chẳng hạn:

\[
n^2+n\log n+n=\Theta(n^2).
\]

## 6. Cộng các hàm và chọn hạng tăng nhanh nhất

Nếu f và g không âm từ một ngưỡng trở đi, ta có quy tắc:

\[
\boxed{f(n)+g(n)=\Theta(\max\{f(n),g(n)\})}
\]

khi biểu thức `max` được hiểu theo giá trị tại từng n. Lý do:

\[
\max(f,g)\le f+g\le2\max(f,g).
\]

Vì 1 và 2 là hằng số dương, tổng có cùng bậc với hàm lớn hơn.

Ví dụ:

\[
T(n)=4n^3+9n^2+20n+7.
\]

Hạng `n³` tăng nhanh nhất, nên:

\[
T(n)=\Theta(n^3).
\]

Quy tắc này hữu ích khi cộng chi phí của các đoạn chương trình chạy tuần tự. Nếu các hàm có thể âm và triệt tiêu nhau, không thể áp dụng trực tiếp bất đẳng thức trên; trong phân tích thời gian chạy, chi phí thường không âm.

## 7. Đổi cơ số logarit

Với hai cơ số cố định a,b thỏa `a>0`, `a≠1`, `b>0`, `b≠1`, ta có công thức đổi cơ số:

\[
\log_a n=\frac{\log_b n}{\log_b a}.
\]

Vì `1/log_b(a)` là một hằng số khác 0, nên với các cơ số lớn hơn 1 thường dùng trong phân tích thuật toán:

\[
\boxed{\log_a n=\Theta(\log_b n).}
\]

Do đó:

\[
\log_2 n=\Theta(\log_{10}n)=\Theta(\ln n).
\]

Khác biệt về cơ số chỉ tạo ra một hệ số nhân cố định. Khi viết độ phức tạp tiệm cận, ta thường viết `Θ(log n)` mà không ghi cơ số.

Điều kiện cơ số phải cố định. Nếu cơ số hoặc tham số của logarit thay đổi theo n, không được tự động áp dụng quy tắc đổi cơ số như thể hệ số là hằng số.

## 8. Dịch đầu vào một lượng cố định

Với các hàm tăng trưởng thông dụng và hằng số d cố định, dịch đầu vào từ n thành `n+d` thường không thay đổi bậc tăng trưởng, miễn biểu thức được xác định và dương khi n đủ lớn.

Ví dụ với đa thức bậc d:

\[
(n+5)^3=n^3+15n^2+75n+125=\Theta(n^3).
\]

Tương tự:

\[
\log(n+5)=\Theta(\log n),
\]

và với cơ số mũ cố định `a>1`:

\[
a^{n+5}=a^5a^n=\Theta(a^n).
\]

Một dịch chuyển cố định chỉ ảnh hưởng đến một hệ số hoặc các hạng bậc thấp đối với những lớp hàm này. Đây không phải quy tắc đúng cho mọi hàm tăng trưởng. Chẳng hạn:

\[
(n+1)!=(n+1)n!,
\]

nên `(n+1)!` không thuộc `Θ(n!)`: tỷ số `(n+1)!/n!=n+1` không bị chặn bởi một hằng số. Vì vậy, khi dịch đầu vào, phải xét loại hàm cụ thể.

### Ngưỡng mới sau khi dịch

Nếu một bất đẳng thức chỉ đúng khi `n≥n₀`, sau khi thay biến `m=n+d`, cần bảo đảm m vẫn nằm trong miền đã chứng minh. Ví dụ, nếu `m≥m₀` và d cố định thì chọn n đủ lớn sao cho `n+d≥m₀`. Không được bỏ qua miền xác định khi dịch đầu vào.

## 9. Nhân đầu vào với một hằng số: đa thức và logarit

Với hằng số `a>0` cố định:

### Đối với đa thức

\[
(an)^d=a^dn^d.
\]

Vì `a^d` là hằng số dương:

\[
\boxed{(an)^d=\Theta(n^d).}
\]

Ví dụ:

\[
(4n)^3=64n^3=\Theta(n^3).
\]

### Đối với logarit

\[
\log(an)=\log n+\log a.
\]

`log a` là hằng số, nên:

\[
\boxed{\log(an)=\Theta(\log n).}
\]

Ví dụ `log(10n)=log n+1` nếu dùng log cơ số 10; hạng cộng 1 không làm thay đổi bậc tăng trưởng.

### Đối với hàm mũ

Không được áp dụng cùng kết luận cho hàm mũ. Với `a>1` và hằng số nhân đầu vào k nguyên dương:

\[
a^{kn}=(a^k)^n.
\]

Đây là hàm mũ có cơ số `a^k`, lớn hơn a khi k>1. Ví dụ:

\[
2^{2n}=4^n,
\]

và `4ⁿ` không thuộc `Θ(2ⁿ)`, vì tỷ số `4ⁿ/2ⁿ=2ⁿ` không bị chặn bởi một hằng số.

Vì vậy, phải xét loại hàm trước khi kết luận phép thay n bằng kn có bảo toàn bậc tăng trưởng hay không.

## 10. Làm tròn xuống, làm tròn lên và cận nguyên

Trong thuật toán, số vòng lặp thường là số nguyên nên cận có thể chứa hàm sàn `⌊x⌋` hoặc hàm trần `⌈x⌉`.

Với hằng số `k>0` cố định:

\[
\left\lfloor\frac nk\right\rfloor=\Theta(n),
\qquad
\left\lceil\frac nk\right\rceil=\Theta(n).
\]

Chẳng hạn, với `n≥2`:

\[
\frac n3\le\left\lfloor\frac n2\right\rfloor\le\frac n2.
\]

Do đó `⌊n/2⌋=Θ(n)`. Một vòng lặp chạy `⌊n/2⌋` lượt vẫn có số lượt tuyến tính theo n.

Khi dùng cận nguyên, có thể nới lỏng thành bất đẳng thức dễ xử lý. Ví dụ, `⌈n/2⌉≤n` với n dương. Nhưng cần giữ cận đủ chặt ở phía cần chứng minh; một cận trên quá rộng có thể không đủ để suy ra Θ.

## 11. Kết hợp các quy tắc để chứng minh cận

Các phép biến đổi thường được dùng cùng nhau. Xét:

\[
T(n)=5(n+2)^2+3n\log_2 n+8.
\]

Khai triển:

\[
T(n)=5n^2+20n+20+3n\log_2 n+8.
\]

Với `n≥1`, ta có `log₂ n≤n`, `n≤n²` và `1≤n²`. Vì vậy:

\[
\begin{aligned}
T(n)&=5n^2+20n+20+3n\log_2n+8\\
&\le5n^2+20n^2+20n^2+3n^2+8n^2\\
&=56n^2.
\end{aligned}
\]

Hạng bậc hai cũng tạo cận dưới vì:

\[
T(n)\ge5n^2.
\]

Kết hợp hai phía, chọn `c₁=5`, `c₂=56` và `n₀=1`. Vì vậy:

\[
\boxed{T(n)=\Theta(n^2).}
\]

Ta không cần tìm hằng số tối ưu; chỉ cần chọn các hằng số cố định và một ngưỡng đủ lớn để bất đẳng thức đúng.

### Tính bắc cầu của cận

Nếu:

\[
f(n)=O(g(n)),\qquad g(n)=O(h(n)),
\]

thì:

\[
f(n)=O(h(n)).
\]

Thật vậy, nếu `f(n)≤c₁g(n)` từ `n₁` và `g(n)≤c₂h(n)` từ `n₂`, thì:

\[
f(n)\le c_1c_2h(n)
\]

với mọi `n≥max(n₁,n₂)`. Hệ số mới là tích hai hằng số và ngưỡng mới là ngưỡng lớn hơn.

Tương tự, quan hệ Θ có tính bắc cầu. Có thể dùng các cận trung gian đơn giản để tránh chứng minh trực tiếp một bất đẳng thức phức tạp.

## 12. Các phép biến đổi không hợp lệ nếu thiếu điều kiện

| Phép biến đổi | Có bảo toàn bậc không? | Lý do |
|---|---|---|
| Nhân đầu ra với hằng số dương | Có | Chỉ đổi hệ số |
| Cộng hằng số vào hàm đa thức tăng vô hạn | Có cùng bậc với hạng trội | Hằng số là hạng bậc thấp |
| Đổi cơ số log cố định lớn hơn 1 | Có | Công thức đổi cơ số tạo hệ số cố định |
| Thay n bằng `n+d` với d cố định | Có với các lớp hàm thông dụng nêu trong bài | Chỉ dịch điểm bắt đầu |
| Thay n bằng `kn` trong đa thức, k dương cố định | Có | `(kn)^d=k^dn^d` |
| Thay n bằng `kn` trong `aⁿ`, k>1 | Không nói chung | Cơ số hiệu dụng thành `a^k` |
| Nhân đầu ra với n | Không nói chung | Hệ số không còn cố định |
| Chọn c phụ thuộc n | Không hợp lệ | Vi phạm định nghĩa cận tiệm cận |

### Phản ví dụ: nhân đầu ra với n

Ta có `f(n)=n²=Θ(n²)`. Nếu nhân đầu ra với n, ta nhận được `n³`, không còn Θ(n²). Vì n tăng không giới hạn, nó không phải một hệ số cố định có thể hấp thụ.

### Phản ví dụ: bỏ hạng trội

Với `f(n)=n⁴+n³`, ta có `f(n)=Θ(n⁴)`, không phải Θ(n³). Việc giữ hạng bậc thấp hơn sẽ tạo cận không đủ lớn khi n tăng.

## 13. Hằng số trong phân tích thuật toán

Khi phân tích thời gian chạy, ta thường viết:

\[
T(n)=O(n^2)
\]

thay vì ghi một công thức chi tiết cho từng phép toán. Hằng số c trong Big-O có thể gộp chi phí của:

- Số phép toán cố định trong thân vòng lặp.
- Chi phí gọi hàm hoặc truy cập cấu trúc dữ liệu nếu bị chặn bởi hằng số.
- Các hệ số do số nhánh hoặc số câu lệnh cố định.

Ngưỡng n₀ cho biết từ kích thước đầu vào nào cận đã chọn bắt đầu có hiệu lực. Đối với đầu vào nhỏ, thuật toán có thể chịu chi phí khởi tạo hoặc nhánh đặc biệt khiến công thức tiệm cận chưa phản ánh chính xác.

Ví dụ, nếu:

\[
T(n)=12n^2+50n+100,
\]

thì `T(n)=Θ(n²)`. Hệ số 12 và các hạng còn lại ảnh hưởng thời gian thực tế; Θ chỉ nói rằng khi n tăng đủ lớn, thời gian chạy tỷ lệ với n² trong phạm vi hai hằng số dương.

Nếu so sánh hai thuật toán có cùng bậc Θ, ký hiệu này không đủ để xác định thuật toán nào chạy nhanh hơn trên kích thước đầu vào thực tế. Khi đó cần xem hệ số, chi phí bộ nhớ, cách truy cập dữ liệu và kích thước đầu vào dự kiến.

## 14. Quy trình chọn hằng số và chứng minh cận

Khi cần chứng minh một hàm thuộc O, Ω hoặc Θ, hãy làm theo quy trình:

1. **Xác định miền:** n là số tự nhiên dương hay có miền bắt đầu khác? Hàm có không âm và g có dương khi n đủ lớn không?
2. **Tìm hạng trội:** với đa thức, chọn bậc cao nhất; với tổng các chi phí không âm, xét thành phần tăng nhanh nhất.
3. **Viết bất đẳng thức:** dùng điều kiện như `n≥1`, `n≥n₀` để chặn các hạng còn lại.
4. **Chọn c:** chọn một hằng số dương đơn giản đủ lớn cho cận trên hoặc đủ nhỏ cho cận dưới.
5. **Chọn n₀:** lấy ngưỡng mà từ đó tất cả bất đẳng thức trung gian đều đúng.
6. **Kiểm tra tính cố định:** xác nhận c không phụ thuộc n và n₀ là một giá trị cố định.
7. **Kết luận:** dùng một cận cho O hoặc Ω; dùng cả hai phía cho Θ.
8. **Kiểm tra phép biến đổi:** nếu đã đổi cơ số, dịch hoặc co giãn đầu vào, xác nhận điều kiện của quy tắc tương ứng.

Ví dụ, để chứng minh `4n²+3n=Θ(n²)`, với `n≥1`:

\[
4n^2\le4n^2+3n\le7n^2.
\]

Chọn `c₁=4`, `c₂=7`, `n₀=1`. Cả hai cận đều có hệ số cố định và đúng từ ngưỡng đó.

## 15. Bài tập tự kiểm tra

**Bài 1 – Chọn hằng số.** Chứng minh `5n²+4n+9=O(n²)` bằng cách tìm một cặp `(c,n₀)` đơn giản. Không cần tìm c nhỏ nhất.

**Bài 2 – Cận chặt.** Chứng minh `5n²+4n+9=Θ(n²)` bằng hai bất đẳng thức. Nêu rõ c₁, c₂ và n₀.

**Bài 3 – Hằng số phụ thuộc n.** Một lời giải viết `n²≤n·n` rồi kết luận `n²=O(n)`. Giải thích lỗi nằm ở đâu và chứng minh kết luận đúng hoặc sai bằng định nghĩa.

**Bài 4 – Đổi cơ số logarit.** Dùng công thức đổi cơ số để chứng minh `log₂ n=Θ(ln n)`. Hệ số nhân giữa hai hàm là bao nhiêu?

**Bài 5 – Dịch đầu vào.** Xác định bậc tăng trưởng của `(n+4)^3+2(n+4)^2`. Giải thích vì sao dịch đầu vào một hằng số không đổi bậc của đa thức.

**Bài 6 – Co giãn đầu vào.** So sánh `n^4` với `(3n)^4`, rồi so sánh `2^n` với `2^(3n)`. Cặp nào có cùng bậc Θ? Giải thích.

**Bài 7 – Hàm sàn.** Chứng minh `⌊n/3⌋=Θ(n)` với n đủ lớn bằng hai cận tuyến tính.

**Bài 8 – Hạng trội.** Tìm bậc Θ của `7n^5+2n^3 log n+100n²+9`. Giải thích vì sao các hạng còn lại không làm thay đổi kết luận.

**Bài tập tổng hợp:** Một thuật toán có thời gian chạy:

\[
T(n)=8(n+3)^2+5n\log_2(4n)+12n+30.
\]

Hãy khai triển hoặc biến đổi từng thành phần, xác định hạng trội, chứng minh `T(n)=Θ(n²)` bằng một cặp cận cụ thể và một ngưỡng n₀. Sau đó giải thích điều gì thay đổi nếu phần đầu được thay bằng `8·2^(2n)`.

Các hằng số trong ký hiệu tiệm cận là công cụ để chứng minh một bất đẳng thức đúng từ một ngưỡng cố định trở đi. Có thể nới cận bằng cách chọn hệ số phù hợp và bỏ qua một đoạn đầu hữu hạn, nhưng không được để hệ số phụ thuộc vào n. Trước khi bỏ hạng, đổi cơ số hoặc thay đầu vào, hãy xác định loại hàm và kiểm tra phép biến đổi có thật sự chỉ tạo ra một hệ số cố định hay không.
