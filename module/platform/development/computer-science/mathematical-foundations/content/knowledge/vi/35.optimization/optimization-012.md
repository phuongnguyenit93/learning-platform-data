# Phương pháp Newton và vai trò của độ cong

Phương pháp gradient dùng độ dốc để chọn hướng thay đổi. Phương pháp Newton dùng thêm độ cong để xác định cần đi xa bao nhiêu theo từng hướng. Sự bổ sung này có thể giúp hội tụ rất nhanh gần nghiệm, đặc biệt khi các hướng có thang độ cong khác nhau.

Đổi lại, Newton cần đạo hàm bậc hai và giải một hệ tuyến tính. Nếu độ cong không phù hợp hoặc điểm khởi tạo quá xa nghiệm, bước Newton có thể làm hàm mục tiêu tăng, đi ra ngoài miền xác định hoặc tiến đến một điểm dừng không phải cực tiểu.

Trong chương **Tối ưu hóa**, cần hiểu Newton như một phương pháp dựa trên mô hình cục bộ, có giả thiết và cơ chế kiểm soát, thay vì xem công thức cập nhật là một bảo đảm tối ưu toàn cục.

## 1. Bài toán và ký hiệu

Xét bài toán không có ràng buộc tường minh:

\[
\min_{x\in\mathbb R^n}f(x),
\]

với `f` khả vi hai lần trong vùng đang xét. Tại điểm `x`, đặt:

\[
g=\nabla f(x),
\qquad H=\nabla^2f(x).
\]

- `g` là gradient, biểu diễn thay đổi bậc nhất.
- `H` là Hessian, ma trận các đạo hàm riêng bậc hai.
- `d` là bước thay đổi dự kiến.

Nếu `f` có miền xác định nhỏ hơn toàn bộ `Rn`, chẳng hạn chứa `log(xi)`, mọi điểm thử vẫn phải nằm trong miền đó. Không có ràng buộc viết riêng không có nghĩa là được bỏ qua miền xác định của hàm.

## 2. Suy ra bước Newton từ mô hình bậc hai

Khai triển Taylor gần `x` cho mô hình:

\[
f(x+d)\approx q_x(d)
=f(x)+g^\top d+\frac12d^\top H d.
\]

Thay vì cực tiểu trực tiếp `f` trong toàn không gian, Newton cực tiểu mô hình bậc hai cục bộ này.

Đạo hàm theo `d`:

\[
\nabla_dq_x(d)=g+Hd.
\]

Nếu `H` xác định dương, mô hình lồi nghiêm ngặt và có nghiệm duy nhất thỏa:

\[
\boxed{Hd=-g}.
\]

Sau đó cập nhật:

\[
\boxed{x_{k+1}=x_k+d_k}.
\]

Trong một biến:

\[
d_k=-\frac{f'(x_k)}{f''(x_k)},
\qquad
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}.
\]

Độ dốc quyết định xu hướng thay đổi; độ cong điều chỉnh độ lớn bước đi. Cùng một độ dốc, độ cong lớn gợi ý một bước nhỏ hơn trong mô hình một biến có độ cong dương.

### Không cần tính nghịch đảo Hessian

Công thức thường được viết \(d=-H^{-1}g\), nhưng trong chương trình nên giải hệ `Hd = -g` bằng phương pháp phù hợp. Tạo toàn bộ nghịch đảo thường làm thêm công việc không cần thiết và không phải đường tính thuận lợi nhất về số học.

Nếu `H` xác định dương, phân rã Cholesky là một lựa chọn tự nhiên cho ma trận đặc. Ma trận thưa hoặc bài toán lớn có thể cần cách giải khác.

## 3. Newton tối ưu hóa liên hệ với Newton tìm nghiệm

Newton tìm nghiệm phương trình một biến `F(x) = 0` dùng:

\[
x_{k+1}=x_k-\frac{F(x_k)}{F'(x_k)}.
\]

Để tìm điểm dừng của `f`, đặt `F = f'`; công thức trở thành:

\[
x_{k+1}=x_k-\frac{f'(x_k)}{f''(x_k)}.
\]

Trong nhiều biến, đặt \(F(x)=\nabla f(x)\), Jacobi của `F` chính là Hessian của `f`.

Liên hệ này cũng chỉ ra giới hạn: giải \(\nabla f(x)=0\) là tìm **điểm dừng**, không tự phân biệt cực tiểu, cực đại hoặc điểm yên ngựa. Bài toán tối ưu cần thêm thông tin độ cong và cấu trúc của hàm.

## 4. Ví dụ: độ cong khác nhau theo các hướng

Xét:

\[
f(x_1,x_2)=\frac12(100x_1^2+x_2^2).
\]

Ta có:

\[
g=\begin{bmatrix}100x_1\\x_2\end{bmatrix},
\qquad
H=\begin{bmatrix}100&0\\0&1\end{bmatrix}.
\]

Bước Newton giải:

\[
\begin{bmatrix}100&0\\0&1\end{bmatrix}
\begin{bmatrix}d_1\\d_2\end{bmatrix}
=-\begin{bmatrix}100x_1\\x_2\end{bmatrix},
\]

nên:

\[
d_1=-x_1,
\qquad d_2=-x_2.
\]

Trong số học chính xác, một bước đầy đủ đưa mọi điểm khởi tạo về `(0, 0)`.

Ngược lại, gradient descent với bước cố định `α = 0.01` cho:

\[
x_{1,k+1}=0,
\qquad x_{2,k+1}=0.99x_{2,k}.
\]

Hướng thứ nhất cần bước nhỏ vì độ cong lớn; cùng kích thước bước đó làm hướng thứ hai tiến chậm. Newton điều chỉnh theo độ cong riêng của từng hướng thay vì dùng một hệ số chung cho mọi hướng.

### Trường hợp hàm bậc hai tổng quát

Với:

\[
f(x)=\frac12x^\top Ax-b^\top x+c,
\qquad A\succ0,
\]

gradient là `Ax - b`, Hessian là `A`. Bước Newton thỏa:

\[
Ad=b-Ax.
\]

Do đó `A(x + d) = b`: một bước đầy đủ đạt nghiệm tối ưu trong số học chính xác. Đây là tính chất đặc biệt của mô hình bậc hai, không phải số vòng lặp mặc định cho mọi hàm.

## 5. Khi nào bước Newton là hướng giảm?

Một hướng `d` là hướng giảm bậc nhất khi:

\[
g^\top d<0.
\]

Nếu `H` xác định dương và `g ≠ 0`, từ `Hd = -g`:

\[
g^\top d=-d^\top Hd<0.
\]

Như vậy, độ cong dương bảo đảm bước Newton là hướng giảm. Với hàm trơn, đi một bước **đủ nhỏ** theo hướng đó sẽ làm mục tiêu giảm.

Điều này chưa bảo đảm bước đầy đủ `α = 1` làm giảm mục tiêu. Hessian chỉ mô tả độ cong cục bộ; hàm thật có thể khác mô hình bậc hai đáng kể khi đi xa.

### Độ cong âm

Nếu tồn tại hướng `v` có:

\[
v^\top Hv<0,
\]

mô hình bậc hai có độ cong âm theo hướng đó. Khi `H` không xác định, nghiệm của `Hd = -g` không nhất thiết là điểm cực tiểu của mô hình và không nhất thiết là hướng giảm.

### Hessian suy biến

Nếu `H` suy biến, hệ Newton có thể không có nghiệm hoặc không có nghiệm duy nhất. Mô hình bậc hai cũng có thể không có cực tiểu hữu hạn. Chia cho một đạo hàm bậc hai bằng 0 trong một biến không phải một bước hợp lệ cần được “bỏ qua rồi tiếp tục”.

## 6. Ví dụ Newton tiến đến cực đại

Xét hàm không lồi:

\[
f(x)=\frac14x^4-\frac12x^2.
\]

Ta có:

\[
f'(x)=x^3-x,
\qquad f''(x)=3x^2-1.
\]

Các cực tiểu là `x = ±1`, trong khi `x = 0` là cực đại địa phương vì `f''(0) = -1`.

Tại `x = 0.1`:

\[
f'(0.1)=-0.099,
\qquad f''(0.1)=-0.97,
\]

nên:

\[
d=-\frac{-0.099}{-0.97}\approx-0.10206,
\qquad x_{\mathrm{new}}\approx-0.00206.
\]

Điểm mới gần cực đại `0` hơn. Giá trị hàm tăng từ khoảng `-0.004975` lên một giá trị âm rất gần 0.

Thật vậy, phép lặp Newton cho đạo hàm có dạng:

\[
x_{k+1}=\frac{2x_k^3}{3x_k^2-1},
\]

và ở đủ gần 0 nó có thể hội tụ về 0. Đây là việc giải đúng phương trình điểm dừng nhưng không đạt mục tiêu cực tiểu.

Kiểm tra `|gradient|` nhỏ rồi tuyên bố đã tìm cực tiểu là không đủ trong bài toán không lồi. Nếu Hessian có một hướng âm, điểm dừng đó chưa thỏa điều kiện cần bậc hai của một cực tiểu trơn.

## 7. Hàm lồi vẫn có thể cần giảm bước

Xét:

\[
f(x)=e^x-x.
\]

Ta có \(f''(x)=e^x>0\), nên hàm lồi nghiêm ngặt và có cực tiểu tại `x = 0`.

Bước Newton là:

\[
d=-\frac{e^x-1}{e^x}=e^{-x}-1.
\]

Nếu bắt đầu ở `x = -10`, bước đầy đủ có độ lớn khoảng `22025`, đưa điểm mới sang một giá trị dương rất lớn. Mô hình cục bộ không còn phản ánh hành vi của `e^x` trên một quãng đường như vậy; phép tính còn có thể tràn khi đánh giá hàm tại điểm mới.

Vậy tính lồi và Hessian dương không tự làm Newton bước đầy đủ hội tụ từ mọi điểm khởi tạo. Cần cơ chế kiểm soát bước để mở rộng vùng hoạt động đáng tin.

## 8. Newton giảm bước và tìm kiếm theo đường

Thay cập nhật đầy đủ bằng:

\[
x_{k+1}=x_k+\alpha_kd_k,
\qquad0<\alpha_k\le1.
\]

Một lựa chọn phổ biến là backtracking với điều kiện Armijo:

\[
f(x+\alpha d)
\le f(x)+c\alpha g^\top d,
\qquad0<c<1.
\]

Khi `gᵀd < 0`, vế phải yêu cầu một mức giảm liên quan đến dự đoán bậc nhất.

Quy trình:

1. Thử `α = 1`.
2. Nếu điểm thử ngoài miền, giá trị không hữu hạn hoặc chưa thỏa Armijo, giảm `α ← β α` với `0 < β < 1`.
3. Lặp đến khi chấp nhận hoặc chạm giới hạn của thuật toán.

Khi `f` đủ trơn và `d` thực sự là hướng giảm, các bước đủ nhỏ sẽ thỏa điều kiện giảm thích hợp. Nhưng nếu `gᵀd ≥ 0`, giảm `α` không biến hướng Newton đó thành hướng giảm bậc nhất. Cần xử lý hướng trước khi tìm kiếm theo đường.

Không nên để vòng backtracking chạy vô hạn. Nếu bước quá nhỏ, điểm không còn thay đổi do làm tròn hoặc hàm không đánh giá được, chương trình cần báo đình trệ hoặc thất bại của bước hiện tại.

## 9. Điều chỉnh Hessian và vai trò của vùng tin cậy

### 9.1. Dịch Hessian

Một cách tạo mô hình có độ cong dương là dùng:

\[
B=H+\lambda I,
\qquad Bd=-g,
\]

với `λ ≥ 0` được chọn đủ lớn để `B` xác định dương. Nếu biết trị riêng nhỏ nhất, điều kiện \(\lambda>-\lambda_{\min}(H)\) bảo đảm dương nghiêm ngặt khi cần dịch.

Không phải mọi `λ > 0` đều đủ: Hessian có trị riêng âm lớn về độ lớn vẫn cần dịch tương ứng. Trong thực hành có thể dùng phân rã sửa đổi hoặc tăng dịch đến khi kiểm tra độ cong phù hợp.

Khi `λ` rất lớn:

\[
d\approx-\frac1\lambda g,
\]

bước trở nên gần với gradient descent. Cơ chế này đánh đổi thông tin độ cong với sự thận trọng.

Một lựa chọn dự phòng đơn giản là dùng `d = -g` nếu bước tính được không hữu hạn hoặc không có tích vô hướng âm với gradient. Nó hỗ trợ hướng giảm nhưng không thay cho một phân tích hội tụ đầy đủ của toàn bộ phương pháp.

### 9.2. Vùng tin cậy

Thay vì chỉ điều chỉnh độ dài sau khi tìm hướng, phương pháp vùng tin cậy giải một bài toán mô hình:

\[
\min_d\;g^\top d+\frac12d^\top Hd
\quad\text{với}\quad\|d\|\le\Delta.
\]

Bán kính `Δ` giới hạn vùng mà mô hình được tin cậy. So sánh mức giảm thực của `f` với mức giảm mô hình giúp quyết định chấp nhận bước và tăng hoặc giảm bán kính.

Vùng tin cậy có thể xử lý độ cong âm một cách có cấu trúc. Đây là một phương pháp kiểm soát mô hình cục bộ, không chỉ là cắt ngắn tùy ý một vector bước.

## 10. Hội tụ bậc hai cần những giả thiết nào?

Một kết quả cục bộ điển hình yêu cầu:

- `x*` là điểm cực tiểu với \(\nabla f(x^*)=0\).
- Hessian tại `x*` xác định dương.
- Hessian thỏa tính trơn phù hợp, chẳng hạn Lipschitz trong một lân cận.
- Điểm khởi tạo đủ gần `x*`.
- Hệ Newton được giải đủ chính xác; xét bước đầy đủ trong vùng hội tụ.

Khi đó có thể đạt:

\[
\|x_{k+1}-x^*\|
\le C\|x_k-x^*\|^2
\]

cho các bước đủ gần nghiệm. Đây là **hội tụ bậc hai**. Khi sai số đã nhỏ, số chữ số đúng có thể tăng rất nhanh qua từng bước.

Điều này là kết quả cục bộ. Nó không nói số bước từ một điểm bất kỳ luôn nhỏ, cũng không nói một bước đắt là miễn phí.

### Hessian suy biến tại cực tiểu có thể chỉ cho hội tụ tuyến tính

Xét hàm lồi:

\[
f(x)=x^4.
\]

Với `x ≠ 0`, bước Newton cho:

\[
x_{k+1}=x_k-\frac{4x_k^3}{12x_k^2}
=\frac23x_k.
\]

Sai số chỉ giảm theo tỷ lệ `2/3`, tức hội tụ tuyến tính. Tại nghiệm `0`, Hessian bằng 0, nên giả thiết không suy biến cần cho kết quả bậc hai không thỏa.

Tên gọi “phương pháp bậc hai” vì dùng đạo hàm bậc hai không có nghĩa tốc độ hội tụ luôn bậc hai trên mọi hàm.

## 11. Độ cong cũng ảnh hưởng đến điều kiện số

Ngay cả khi Hessian xác định dương, các trị riêng chênh lệch lớn có thể làm hệ Newton nhạy. Khi đó, sai số trong gradient, Hessian hoặc phép giải hệ ảnh hưởng đáng kể đến bước.

Các lựa chọn có thể gồm:

- Co giãn biến theo thang có ý nghĩa.
- Tiền điều kiện cho phép giải hệ.
- Điều chỉnh Hessian khi cần.
- Tính đạo hàm hoặc phần dư của hệ bằng độ chính xác phù hợp.

Newton có một tính chất đẹp trong số học chính xác: với phép đổi biến tuyến tính khả nghịch `x = Tz`, bước Newton được biến đổi tương ứng giữa hai hệ tọa độ. Nhưng dung sai, số học hữu hạn, cách giải gần đúng và cơ chế kiểm soát bước trong chương trình vẫn có thể phụ thuộc thang đo.

Không nên dùng tính chất lý tưởng đó để bỏ qua điều kiện số của hệ thực sự phải giải.

## 12. Chi phí mỗi bước và các biến thể cho bài toán lớn

Với Hessian đặc kích thước `n × n`:

- Lưu Hessian cần \(O(n^2)\) bộ nhớ.
- Phân rã trực tiếp thường cần \(O(n^3)\) phép toán.
- Tính gradient và Hessian còn có chi phí phụ thuộc cấu trúc của `f`.

Do đó, ít vòng ngoài hơn chưa chắc có tổng thời gian nhỏ hơn.

Các biến thể thường cân nhắc:

| Phương pháp | Ý tưởng | Điều cần chú ý |
| --- | --- | --- |
| Newton chính xác | Dùng Hessian và giải hệ sát | Chi phí phân rã, điều kiện số |
| Newton không chính xác | Chỉ giải hệ đến một mức phần dư | Độ chính xác hệ con ảnh hưởng tốc độ hội tụ |
| Newton–CG | Dùng phép nhân Hessian–vector và giải lặp | Cần xử lý độ cong âm trong bài toán không lồi |
| Quasi-Newton | Cập nhật xấp xỉ độ cong từ lịch sử gradient | Không cần Hessian đầy đủ nhưng có giả thiết và chi phí riêng |
| Gradient | Dùng thông tin bậc nhất | Bước rẻ hơn, có thể tiến chậm khi thang độ cong chênh lệch |

Ở xa nghiệm, giải hệ Newton cực chính xác có thể lãng phí vì mô hình bậc hai chưa đủ chính xác. Ở gần nghiệm, giải hệ quá thô có thể làm mất tốc độ hội tụ nhanh. Tiêu chuẩn cho hệ con nên phù hợp với giai đoạn của thuật toán.

## 13. Một khung thuật toán có kiểm soát

```text
choose initial x inside the domain
for k from 0 to maxIterations - 1:
    evaluate f(x), gradient g, Hessian H
    check finite values

    if stopping criterion holds:
        inspect curvature as required
        return point with its verified status

    build a suitable positive definite model B
    solve B * d = -g
    if d is invalid or dot(g, d) >= 0:
        d = -g

    alpha = 1
    accepted = false
    for j from 0 to maxBacktracking - 1:
        trial = x + alpha * d
        if trial is in domain and Armijo condition holds:
            accepted = true
            break
        alpha = beta * alpha

    if not accepted:
        report step failure or stagnation
    x = trial

report iteration limit with current diagnostics
```

Đây là khung ý tưởng, chưa phải một thư viện tối ưu hóa hoàn chỉnh. Cách xây `B`, dung sai giải hệ, kiểm tra độ cong, miền xác định và điều kiện dừng đều là phần cần thiết của thiết kế.

Trong bài toán có ràng buộc, hệ Newton thường phải xuất phát từ điều kiện tối ưu tương ứng, chẳng hạn một hệ KKT hoặc một mô hình trong miền khả thi. Không thể chỉ áp dụng công thức không ràng buộc rồi làm tròn hoặc cắt các tọa độ một cách tùy ý.

## 14. Dừng và đọc kết quả đúng mức

Một số chỉ số hữu ích:

- Chuẩn gradient, với thang tuyệt đối hoặc tương đối được xác định.
- Độ dài bước thực sự `αd`.
- Mức giảm mục tiêu.
- Phần dư của hệ tuyến tính bên trong.
- Thông tin về độ cong khi bài toán không lồi.

Nếu `H` xác định dương, có thể định nghĩa bình phương Newton decrement:

\[
\lambda_N^2=g^\top H^{-1}g=-g^\top d.
\]

Tại bước Newton đầy đủ, mức giảm mà mô hình bậc hai dự đoán là:

\[
q_x(0)-q_x(d)=\frac12\lambda_N^2.
\]

Đại lượng này kết hợp độ dốc với độ cong. Việc dùng nó làm một cận chặt cho sai khác giá trị tối ưu của hàm thật cần thêm giả thiết; không được tự biến mức giảm mô hình thành chứng nhận tối ưu toàn cục cho hàm bất kỳ.

Một bước rất nhỏ chưa chắc là hội tụ: có thể do backtracking quá mạnh, hệ tuyến tính kém điều kiện hoặc làm tròn khiến tọa độ không thay đổi. Một gradient nhỏ trong hàm không lồi cũng chưa đủ để gọi kết quả là cực tiểu.

Báo cáo nên phân biệt: đạt tiêu chuẩn điểm dừng, đạt điều kiện cực tiểu địa phương phù hợp, có chứng nhận toàn cục nhờ tính lồi, đình trệ hoặc hết số vòng.

## 15. Bài tập tự kiểm tra

1. Suy ra bước Newton cho \(f(x)=\frac12ax^2-bx\) với `a > 0`. Vì sao một bước đầy đủ đạt nghiệm trong số học chính xác?
2. Với hàm \(\frac12(100x_1^2+x_2^2)\), theo dõi một bước gradient với `α = 0.01` và một bước Newton từ `(1, 1)`.
3. Tại `x = 0.1` của hàm \(x^4/4-x^2/2\), tính dấu của `f'(x)d`. Vì sao giảm kích thước bước không biến nó thành hướng giảm bậc nhất?
4. Nếu Hessian có trị riêng nhỏ nhất bằng `-5`, chọn `λ = 1` trong `H + λI` có đủ để xác định dương không? Cần điều kiện nào?
5. Giải thích tại sao `f(x) = x^4` không thỏa giả thiết Hessian xác định dương tại nghiệm và vì sao phép lặp chỉ hội tụ tuyến tính.
6. Một chương trình báo đã dừng vì `||step||` rất nhỏ nhưng gradient còn lớn. Hãy nêu các nguyên nhân có thể và thông tin cần kiểm tra.
7. Với bài toán hàng triệu biến, vì sao phép nhân Hessian–vector có thể hữu ích hơn tạo toàn bộ Hessian? Điều đó làm thay đổi chi phí nào?

Newton khai thác độ cong để chuyển một mô hình cục bộ thành bước đi thích nghi theo từng hướng. Khi giả thiết phù hợp và đã ở gần nghiệm, nó có thể rất nhanh. Để dùng đáng tin trong thực hành, cần gắn công thức với kiểm tra độ cong, kiểm soát bước, phép giải hệ ổn định và một kết luận dừng đúng phạm vi.