# Định lý cơ bản của giải tích

Trong module **Computer Science Mathematical Foundations**, giải tích một biến cung cấp ngôn ngữ để mô tả tốc độ thay đổi và lượng tích lũy. Đạo hàm đo tốc độ thay đổi tức thời; tích phân xác định đo tổng lượng tích lũy trên một khoảng. **Định lý cơ bản của giải tích** nối hai phép toán này: đạo hàm của hàm tích lũy trả lại hàm dưới dấu tích phân, còn tích phân xác định có thể được tính bằng hiệu giá trị của một nguyên hàm tại hai đầu mút. Nhờ định lý này, ta chuyển được một giới hạn tổng Riemann thành phép tính nguyên hàm, đồng thời dùng tích phân để khôi phục mức thay đổi từ tốc độ.

## 1. Hai phép toán: đạo hàm và tích phân

Cho hàm `f` mô tả một đại lượng thay đổi theo biến `x`.

**Đạo hàm** tại `x` mô tả tốc độ thay đổi tức thời của `f`:

```text
f'(x) = lim(h→0) [f(x+h)-f(x)]/h
```

Khi giới hạn tồn tại, `f'(x)` là hệ số góc của tiếp tuyến đồ thị và cho biết `f` thay đổi nhanh hay chậm tại điểm đó.

**Tích phân xác định** của `f` trên `[a,b]` mô tả lượng tích lũy có dấu:

```text
∫_a^b f(x) dx
```

Nếu `f(x)≥0`, tích phân có thể được hiểu là diện tích vùng nằm dưới đồ thị `y=f(x)` và phía trên trục hoành. Nếu `f` nhận cả giá trị âm, tích phân là diện tích có dấu: phần nằm trên trục hoành đóng góp dương, phần nằm dưới đóng góp âm.

Đạo hàm và tích phân thoạt nhìn trả lời hai câu hỏi khác nhau, nhưng định lý cơ bản của giải tích cho thấy chúng liên hệ chặt chẽ.

## 2. Tích phân xác định và tổng Riemann

Chia đoạn `[a,b]` thành các khoảng con nhỏ. Với phân hoạch:

```text
a = x₀ < x₁ < ... < xₙ = b
```

Chọn một điểm mẫu `ξᵢ∈[xᵢ₋₁,xᵢ]` trong mỗi khoảng và đặt `Δxᵢ=xᵢ−xᵢ₋₁`. Tổng Riemann là:

```text
Σᵢ₌₁ⁿ f(ξᵢ) Δxᵢ
```

Nếu giới hạn của các tổng này tồn tại khi độ dài khoảng con lớn nhất tiến về `0`, giới hạn đó là tích phân Riemann:

```text
∫_a^b f(x) dx = lim(||P||→0) Σᵢ f(ξᵢ) Δxᵢ
```

Trong đó `||P||=max Δxᵢ` là độ mịn của phân hoạch. Mọi hàm liên tục trên đoạn đóng `[a,b]` đều khả tích Riemann.

Ý tưởng hình học: mỗi số hạng `f(ξᵢ)Δxᵢ` xấp xỉ diện tích có dấu của một hình chữ nhật nhỏ. Cộng các hình chữ nhật rồi làm chúng ngày càng mỏng sẽ tiến tới tích phân.

## 3. Hàm tích lũy

Cho `f` liên tục trên một khoảng chứa `a` và `x`. Định nghĩa hàm tích lũy:

```text
A(x) = ∫_a^x f(t) dt
```

Biến `t` là biến tích phân giả; `x` là đầu mút thay đổi. Khi `x` tăng, ta cộng thêm lượng `f(t)` trên đoạn mới; khi `x` giảm, tích phân đổi hướng và mang dấu âm.

Ta có:

```text
A(a) = ∫_a^a f(t)dt = 0
A(x) - A(c) = ∫_c^x f(t)dt
```

Nếu `f` dương, `A(x)` tăng theo `x`. Nếu `f` âm, `A(x)` giảm. Nếu `f` đổi dấu, chiều thay đổi của `A` cũng đổi theo dấu của `f`.

Hàm tích lũy là cầu nối tự nhiên giữa tổng Riemann và đạo hàm: nó ghi lại tổng lượng `f` đã tích lũy từ mốc `a` đến vị trí `x`.

## 4. Định lý cơ bản của giải tích — Phần I

**Phát biểu.** Nếu `f` liên tục trên đoạn chứa `a` và `x`, và:

```text
A(x) = ∫_a^x f(t) dt
```

thì `A` khả vi và:

```text
A'(x) = f(x)
```

Nói cách khác, đạo hàm của hàm tích lũy bằng chính hàm đang được tích phân tại đầu mút.

Đây là **Phần I** của định lý cơ bản. Nó cho biết tích phân tạo ra một nguyên hàm của `f`.

### 4.1. Trực giác từ một khoảng rất nhỏ

Xét lượng tích lũy khi đầu mút thay đổi từ `x` sang `x+h`:

```text
A(x+h)-A(x) = ∫_x^{x+h} f(t)dt
```

Chia cho `h`:

```text
[A(x+h)-A(x)]/h = (1/h) ∫_x^{x+h} f(t)dt
```

Khi `h` rất nhỏ, `f(t)` trên khoảng từ `x` đến `x+h` gần bằng `f(x)`. Trung bình của `f` trên khoảng nhỏ đó vì vậy tiến tới `f(x)`. Lấy giới hạn `h→0` cho ta `A'(x)=f(x)`.

### 4.2. Chứng minh bằng định nghĩa đạo hàm

Ta có:

```text
A'(x) = lim(h→0) [A(x+h)-A(x)]/h
      = lim(h→0) (1/h)∫_x^{x+h} f(t)dt
```

Với `h>0`, do `f` liên tục, định lý giá trị trung bình cho tích phân bảo đảm tồn tại `c_h` nằm giữa `x` và `x+h` sao cho:

```text
(1/h)∫_x^{x+h} f(t)dt = f(c_h)
```

Khi `h→0`, điểm `c_h→x`. Tính liên tục của `f` cho `f(c_h)→f(x)`. Lập luận tương tự áp dụng khi `h<0`. Do đó:

```text
A'(x)=f(x)
```

Điều kiện liên tục là một giả thiết đủ đơn giản để bảo đảm kết luận. Trong các định lý tổng quát hơn, có thể dùng những điều kiện khả tích và tính liên tục yếu hơn tại điểm đang xét.

## 5. Ví dụ áp dụng Phần I

Xét:

```text
A(x) = ∫_2^x (3t² - 4t + 1) dt
```

Vì `f(t)=3t²−4t+1` liên tục, theo Phần I:

```text
A'(x) = 3x² - 4x + 1
```

Ta không cần tính tích phân trước rồi mới lấy đạo hàm. Định lý cho kết quả trực tiếp bằng cách thay biến tích phân `t` bằng đầu mút `x` trong hàm dưới dấu tích phân.

Một ví dụ khác:

```text
B(x) = ∫_0^x cos(t²) dt
B'(x) = cos(x²)
```

Mặc dù nguyên hàm của `cos(t²)` không có biểu thức sơ cấp quen thuộc, đạo hàm của hàm tích lũy vẫn được xác định đơn giản nhờ Phần I.

## 6. Định lý cơ bản của giải tích — Phần II

**Phát biểu.** Nếu `f` liên tục trên `[a,b]` và `F` là một nguyên hàm của `f` trên đoạn đó, nghĩa là:

```text
F'(x)=f(x)
```

thì:

```text
∫_a^b f(x) dx = F(b)-F(a)
```

Ta thường viết gọn:

```text
∫_a^b f(x) dx = [F(x)]_a^b
                         = F(b)-F(a)
```

Đây là **Phần II** của định lý cơ bản. Nó biến phép tính tích phân xác định thành việc tìm một nguyên hàm rồi lấy hiệu tại hai đầu mút.

Thứ tự rất quan trọng: giá trị tại đầu trên `b` trừ giá trị tại đầu dưới `a`.

### 6.1. Vì sao hiệu nguyên hàm cho tích phân?

Định nghĩa hàm tích lũy:

```text
A(x)=∫_a^x f(t)dt
```

Theo Phần I, `A'(x)=f(x)`. Mặt khác, theo giả thiết `F'(x)=f(x)`. Do đó:

```text
(F(x)-A(x))' = F'(x)-A'(x) = 0
```

Một hàm có đạo hàm bằng `0` trên một khoảng là hằng số. Vì `A(a)=0`, ta có:

```text
F(a)-A(a)=F(a)
```

nên `F(x)-A(x)=F(a)`, hay:

```text
A(x)=F(x)-F(a)
```

Thay `x=b`:

```text
∫_a^b f(t)dt = A(b) = F(b)-F(a)
```

Đó là chứng minh Phần II dựa trên Phần I và tính chất hàm có đạo hàm bằng `0`.

## 7. Ví dụ tính tích phân xác định bằng nguyên hàm

Xét:

```text
∫_0^2 (3x² - 4x + 1) dx
```

Một nguyên hàm là:

```text
F(x)=x³-2x²+x
```

Áp dụng Phần II:

```text
∫_0^2 (3x² - 4x + 1)dx
= F(2)-F(0)
= (8-8+2)-0
= 2
```

Kết quả `2` là diện tích có dấu. Hàm số có thể âm trên một phần khoảng nên giá trị tích phân không nhất thiết bằng tổng diện tích hình học giữa đồ thị và trục hoành.

### 7.1. Ví dụ với hàm mũ

```text
∫_0^1 e^(2x) dx
```

Nguyên hàm là `F(x)=e^(2x)/2`. Vì vậy:

```text
∫_0^1 e^(2x) dx
= [e^(2x)/2]_0^1
= (e²-1)/2
```

### 7.2. Ví dụ với hàm lượng giác

```text
∫_0^(π/2) cos(x) dx
= [sin(x)]_0^(π/2)
= 1-0
= 1
```

## 8. Nguyên hàm không duy nhất nhưng hiệu không đổi

Nếu `F'(x)=f(x)`, thì với mọi hằng số `C`, hàm `F(x)+C` cũng là nguyên hàm của `f`:

```text
(F(x)+C)'=f(x)
```

Nhưng khi tính hiệu tại hai đầu mút, hằng số triệt tiêu:

```text
(F(b)+C)-(F(a)+C)=F(b)-F(a)
```

Vì vậy Phần II không phụ thuộc vào việc chọn nguyên hàm nào. Ta không cần thêm hằng số tích phân khi tính tích phân xác định, miễn là dùng cùng một nguyên hàm ở hai đầu mút.

## 9. Tích phân có cận biến thiên và quy tắc dây chuyền

Phần I xử lý hàm tích lũy có cận trên là `x`. Nếu cận trên là một hàm `g(x)`, ta cần kết hợp định lý với quy tắc dây chuyền.

Đặt:

```text
G(x)=∫_a^{g(x)} f(t)dt
```

Nếu `f` liên tục và `g` khả vi, thì:

```text
G'(x)=f(g(x))g'(x)
```

Ta lấy giá trị của hàm dưới dấu tích phân tại cận trên, rồi nhân với đạo hàm của cận trên.

### 9.1. Ví dụ cận trên là x²

```text
G(x)=∫_1^{x²} cos(t)dt
```

Theo quy tắc dây chuyền:

```text
G'(x)=cos(x²)·2x
```

Không được bỏ thừa số `2x`; nó xuất hiện do cận trên là `x²`, không phải `x`.

### 9.2. Cả cận dưới và cận trên đều thay đổi

Nếu:

```text
H(x)=∫_{u(x)}^{v(x)} f(t)dt
```

với `f` liên tục và `u,v` khả vi, thì:

```text
H'(x)=f(v(x))v'(x)-f(u(x))u'(x)
```

Cận trên đóng góp dấu dương; cận dưới đóng góp dấu âm vì tăng cận dưới làm khoảng tích lũy ngắn đi.

Ví dụ:

```text
H(x)=∫_x^{x²} e^(t²)dt
H'(x)=e^(x⁴)·2x - e^(x²)·1
```

## 10. Tích phân có hướng và đổi thứ tự cận

Tích phân xác định thỏa:

```text
∫_a^a f(x)dx = 0
∫_a^b f(x)dx = -∫_b^a f(x)dx
```

Nếu `a<c<b`, tính cộng được:

```text
∫_a^b f(x)dx = ∫_a^c f(x)dx + ∫_c^b f(x)dx
```

Đây là tích phân có hướng. Nếu đổi thứ tự hai cận, dấu của tích phân đổi. Điều này phù hợp với hàm tích lũy: `A(x)=∫_a^x f(t)dt` sẽ âm khi `x<a` và `f` dương trên đoạn tương ứng.

## 11. Diện tích có dấu và diện tích hình học

Tích phân:

```text
∫_a^b f(x)dx
```

là diện tích có dấu giữa đồ thị và trục hoành. Nếu mục tiêu là tổng diện tích hình học, phải dùng giá trị tuyệt đối:

```text
Area = ∫_a^b |f(x)| dx
```

Nếu `f` đổi dấu tại các điểm `c₁,...,cₖ`, ta chia khoảng tại các điểm đó và đổi dấu những phần nằm dưới trục hoành.

Ví dụ, `f(x)=x−1` trên `[0,2]`:

```text
∫_0^2 (x-1)dx = [x²/2-x]_0^2 = 0
```

Tích phân bằng `0` vì phần diện tích âm trên `[0,1]` triệt tiêu phần diện tích dương trên `[1,2]`. Nhưng diện tích hình học là:

```text
∫_0^2 |x-1|dx = 1/2 + 1/2 = 1
```

## 12. Ứng dụng: tổng lượng thay đổi từ tốc độ

Giả sử `s(t)` là vị trí của một vật và `v(t)=s'(t)` là vận tốc. Theo Phần II:

```text
∫_a^b v(t)dt = s(b)-s(a)
```

Tích phân vận tốc cho **độ dời**, tức vị trí cuối trừ vị trí đầu. Nó không nhất thiết bằng quãng đường đã đi, vì vận tốc có thể âm khi vật chuyển động theo chiều ngược lại.

Quãng đường được tính bằng:

```text
Distance = ∫_a^b |v(t)|dt
```

Ví dụ, `v(t)=3t²−6t` trên `[0,3]`. Một nguyên hàm là `F(t)=t³−3t²`. Độ dời:

```text
∫_0^3 (3t²-6t)dt
= F(3)-F(0)
= 0
```

Vật trở lại vị trí ban đầu. Tuy nhiên `v(t)<0` trên `(0,2)` và `v(t)>0` trên `(2,3)`. Quãng đường là:

```text
Distance = -∫_0^2 v(t)dt + ∫_2^3 v(t)dt
         = -[F(2)-F(0)] + [F(3)-F(2)]
         = -(-4) + 4
         = 8
```

## 13. Ứng dụng: tốc độ xử lý và tổng công việc

Giả sử `r(t)` là tốc độ xử lý tác vụ, đo bằng số tác vụ trên giây. Tổng số tác vụ được xử lý từ thời điểm `a` đến `b` là:

```text
N(b)-N(a)=∫_a^b r(t)dt
```

Nếu tốc độ không đổi `r(t)=r₀`, ta thu được:

```text
Total = r₀(b-a)
```

Nếu tốc độ thay đổi theo tải hệ thống, tích phân cộng dồn toàn bộ đóng góp theo thời gian. Đạo hàm của tổng công việc tích lũy `N(t)` chính là tốc độ tức thời `r(t)`, trong điều kiện định lý áp dụng.

Đơn vị cũng giúp kiểm tra mô hình: `(tác vụ/giây) × giây = tác vụ`.

## 14. Ứng dụng: xác suất tích lũy từ mật độ

Nếu biến ngẫu nhiên liên tục có mật độ xác suất `f(x)`, xác suất nằm trong khoảng `[a,b]` là:

```text
P(a≤X≤b)=∫_a^b f(x)dx
```

Hàm phân phối tích lũy là:

```text
F(x)=P(X≤x)=∫_{-∞}^x f(t)dt
```

Nếu mật độ `f` liên tục tại `x`, Phần I cho:

```text
F'(x)=f(x)
```

Do đó mật độ là tốc độ tăng của xác suất tích lũy. Đây là một ứng dụng trực tiếp của mối liên hệ giữa đạo hàm và tích phân.

## 15. Tích phân suy rộng: cần kiểm tra hội tụ

Phần II ở dạng cơ bản áp dụng cho tích phân trên đoạn hữu hạn với hàm liên tục. Nếu cận vô hạn hoặc hàm không bị chặn tại một điểm, ta có **tích phân suy rộng** và phải định nghĩa bằng giới hạn.

Ví dụ:

```text
∫_1^∞ 1/x² dx
= lim_(b→∞) ∫_1^b 1/x² dx
= lim_(b→∞) [-1/x]_1^b
= 1
```

Tích phân hội tụ vì giới hạn hữu hạn. Với `∫_1^∞ 1/x dx`, ta nhận:

```text
lim_(b→∞) [ln(b)-ln(1)] = ∞
```

nên tích phân phân kỳ. Không được thay trực tiếp `∞` vào công thức nguyên hàm như thể đó là một số thực; phải viết giới hạn và kiểm tra giới hạn có hữu hạn hay không.

## 16. Điều kiện và giới hạn của định lý

Trong phiên bản cơ bản:

- Phần I: nếu `f` liên tục trên khoảng đang xét, hàm tích lũy `A(x)=∫_a^x f(t)dt` khả vi và `A'(x)=f(x)`.
- Phần II: nếu `f` liên tục trên `[a,b]` và `F'=f`, thì `∫_a^b f=F(b)-F(a)`.

Tính liên tục là điều kiện đủ dễ kiểm tra, không phải điều kiện yếu nhất có thể. Có những hàm gián đoạn vẫn khả tích và có thể áp dụng một dạng tổng quát của định lý; tuy nhiên, tại điểm gián đoạn, đạo hàm của hàm tích lũy có thể không bằng giá trị hàm tại điểm đó.

Nếu `f` chỉ khả tích Riemann, hàm tích lũy vẫn liên tục; đạo hàm của nó bằng `f(x)` tại các điểm mà `f` liên tục. Các phát biểu mạnh hơn thuộc phạm vi giải tích thực nâng cao.

## 17. Cách giải bài tập dùng định lý cơ bản

1. Xác định bài toán hỏi đạo hàm của hàm tích lũy hay giá trị tích phân xác định.
2. Nếu gặp `A(x)=∫_a^x f(t)dt`, dùng Phần I: `A'(x)=f(x)` khi các điều kiện phù hợp.
3. Nếu cận trên là `g(x)`, nhân thêm `g'(x)` theo quy tắc dây chuyền.
4. Nếu cả hai cận phụ thuộc `x`, dùng `f(v(x))v'(x)-f(u(x))u'(x)`.
5. Nếu cần tính `∫_a^b f(x)dx`, tìm một nguyên hàm `F` rồi tính `F(b)-F(a)`.
6. Kiểm tra dấu và thứ tự cận.
7. Phân biệt diện tích có dấu với diện tích hình học.
8. Với tích phân suy rộng, chuyển về giới hạn trước khi dùng công thức nguyên hàm.
9. Kiểm tra đơn vị và diễn giải kết quả theo đại lượng của bài toán.

## 18. Những lỗi thường gặp

1. **Đảo thứ tự đầu mút:** công thức là `F(b)-F(a)`, không phải `F(a)-F(b)`.
2. **Quên biến tích phân giả:** trong `∫_a^x f(t)dt`, biến `t` chạy trong tích phân; `x` là cận biến thiên.
3. **Quên quy tắc dây chuyền:** đạo hàm `∫_a^{g(x)}f(t)dt` là `f(g(x))g'(x)`.
4. **Sai dấu ở cận dưới:** cận dưới biến thiên đóng góp `-f(u(x))u'(x)`.
5. **Nhầm tích phân với diện tích hình học:** tích phân có dấu; diện tích hình học cần tích phân `|f|`.
6. **Cho rằng nguyên hàm là duy nhất:** mọi nguyên hàm trên một khoảng liên thông chỉ khác nhau một hằng số.
7. **Thêm hằng số C vào kết quả tích phân xác định:** hằng số triệt tiêu khi lấy hiệu hai đầu mút.
8. **Dùng định lý khi chưa kiểm tra điều kiện:** phiên bản cơ bản giả sử hàm liên tục trên khoảng hoặc đoạn tương ứng.
9. **Thay vô hạn như một số thực:** tích phân suy rộng phải được xử lý bằng giới hạn.
10. **Nhầm độ dời với quãng đường:** độ dời tích phân vận tốc có dấu; quãng đường tích phân trị tuyệt đối vận tốc.
11. **Nhầm đạo hàm của hàm tích lũy với nguyên hàm:** Phần I nói đạo hàm của `∫_a^x f` là `f(x)`.
12. **Bỏ qua đơn vị:** tích phân của tốc độ theo thời gian cho lượng tích lũy, không còn đơn vị tốc độ.

## 19. Tự kiểm tra

1. Định lý cơ bản Phần I phát biểu điều gì? Đáp án: nếu `f` liên tục và `A(x)=∫_a^x f(t)dt`, thì `A'(x)=f(x)`.
2. Phần II cho phép tính tích phân xác định như thế nào? `∫_a^b f(x)dx=F(b)-F(a)` với `F'=f`.
3. Vì sao biến `t` trong `∫_a^x f(t)dt` được gọi là biến giả? Vì nó chỉ là biến chạy trong tích phân; kết quả phụ thuộc vào cận `x`.
4. Nếu `A(x)=∫_3^x (t²+1)dt`, `A'(x)` bằng gì? `x²+1`.
5. Nếu `G(x)=∫_0^{x²} sin(t)dt`, `G'(x)` bằng gì? `2x sin(x²)`.
6. Nếu `H(x)=∫_x^{2x} f(t)dt`, `H'(x)` bằng gì khi `f` liên tục? `2f(2x)-f(x)`.
7. Một nguyên hàm của `2x` là gì? `x²+C`.
8. `∫_1^3 2x dx` bằng bao nhiêu? `[x²]_1^3=9-1=8`.
9. Tích phân có dấu của `x−1` trên `[0,2]` bằng bao nhiêu? `0`.
10. Diện tích hình học giữa `y=x−1` và trục hoành trên `[0,2]` bằng bao nhiêu? `1`.
11. Tích phân vận tốc cho đại lượng nào? Độ dời.
12. Muốn tính quãng đường từ vận tốc, cần tích phân hàm nào? `|v(t)|`.
13. Khi nào phải dùng giới hạn cho tích phân suy rộng? Khi cận vô hạn hoặc hàm không bị chặn tại điểm tích phân.
14. Vì sao có thể chọn bất kỳ nguyên hàm nào trong Phần II? Vì hai nguyên hàm chỉ khác nhau một hằng số và hằng số triệt tiêu trong hiệu.

Định lý cơ bản của giải tích nối hai phép toán cốt lõi: đạo hàm của lượng tích lũy trả lại tốc độ tức thời, còn tích phân xác định bằng hiệu của một nguyên hàm tại hai đầu mút. Khi áp dụng, hãy xác định đúng biến và cận, dùng quy tắc dây chuyền nếu cận thay đổi, giữ đúng dấu và kiểm tra điều kiện liên tục hoặc hội tụ. Nhờ đó, một tổng tích lũy được biểu diễn bằng tích phân có thể được tính và diễn giải bằng công cụ đạo hàm.
