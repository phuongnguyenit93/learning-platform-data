# Cực tiểu cục bộ, cực tiểu toàn cục và sự tồn tại nghiệm

Trong module **Computer Science Mathematical Foundations**, tối ưu hóa nghiên cứu cách chọn đầu vào để một hàm mục tiêu đạt giá trị nhỏ nhất hoặc lớn nhất. Các bài toán này xuất hiện khi giảm hàm mất mát trong học máy, phân bổ tài nguyên, lập lịch, định tuyến và điều chỉnh tham số hệ thống. Ba câu hỏi cần tách biệt là: một điểm có tối ưu trong vùng lân cận hay không, nó có tối ưu trên toàn bộ miền khả thi hay không, và liệu có điểm tối ưu nào thực sự tồn tại. Một thuật toán tìm được điểm dừng hoặc một giá trị rất nhỏ chưa tự động chứng minh rằng nghiệm toàn cục tồn tại hay đã được tìm thấy.

## 1. Bài toán tối ưu và miền khả thi

Cho hàm mục tiêu `f:D→ℝ`, trong đó `D⊆ℝⁿ` là miền khả thi. Bài toán cực tiểu hóa có dạng:

```text
minimize   f(x)
subject to x ∈ D
```

Ta gọi `x∈D` là một **điểm khả thi**. Giá trị `f(x)` là giá trị mục tiêu tại điểm đó. Tập `D` có thể là toàn bộ `ℝⁿ`, một miền bị giới hạn bởi bất đẳng thức, một mặt phẳng, một tập rời rạc hoặc một tập có cấu trúc khác.

Trong tối ưu hóa có ràng buộc, ta chỉ so sánh các điểm thuộc `D`. Một điểm có thể có giá trị nhỏ hơn ở ngoài `D`, nhưng điểm ngoài miền khả thi không phải nghiệm của bài toán.

Ví dụ, nếu `x` là số máy chủ được cấp cho một dịch vụ và tổng ngân sách chỉ cho phép `1≤x≤10`, thì miền khả thi là `D=[1,10]` (hoặc các số nguyên từ `1` đến `10` nếu số máy chủ phải nguyên). Hàm mục tiêu có thể là chi phí, độ trễ hoặc một tổ hợp của nhiều tiêu chí.

## 2. Cực tiểu toàn cục

Điểm `x*∈D` là **điểm cực tiểu toàn cục** (global minimizer) của `f` trên `D` nếu:

```text
f(x*) ≤ f(x)  với mọi x ∈ D
```

Nghĩa là không có điểm khả thi nào cho giá trị mục tiêu nhỏ hơn `x*`.

Giá trị `f(x*)` được gọi là **giá trị cực tiểu toàn cục** (global minimum value). Cần phân biệt điểm đạt cực tiểu và giá trị cực tiểu:

- `x*` là điểm đầu vào đạt nghiệm.
- `f(x*)` là giá trị nhỏ nhất của hàm.

Tập tất cả điểm cực tiểu toàn cục thường được ký hiệu:

```text
argmin_{x∈D} f(x)
```

Nếu có nhiều điểm cùng đạt giá trị nhỏ nhất, `argmin` chứa tất cả các điểm đó. Giá trị cực tiểu vẫn có thể là duy nhất dù điểm đạt nó không duy nhất.

## 3. Cực tiểu cục bộ

Điểm `x*∈D` là **cực tiểu cục bộ** (local minimizer) nếu tồn tại một bán kính `ε>0` sao cho:

```text
f(x*) ≤ f(x)
với mọi x ∈ D và ||x-x*|| < ε
```

Ta chỉ so sánh `x*` với các điểm khả thi đủ gần nó. Vì vậy, cực tiểu cục bộ không cần là điểm tốt nhất trên toàn miền.

Nếu bất đẳng thức nghiêm ngặt với mọi `x≠x*` đủ gần và thuộc `D`, ta gọi đó là **cực tiểu cục bộ nghiêm ngặt** (strict local minimizer). Tương tự, thay dấu `≤` bằng `<` trong định nghĩa toàn cục cho ta cực tiểu toàn cục nghiêm ngặt.

Trong bài toán có ràng buộc, lân cận luôn được xét tương đối với `D`. Một điểm ở biên có thể là cực tiểu cục bộ dù gradient không bằng không.

### 3.1. Ví dụ: cực tiểu cục bộ không phải cực tiểu toàn cục

Xét miền khả thi rời rạc thành hai đoạn:

```text
D = [-2,-1] ∪ [1,2]
f(x) = x
```

Trên thành phần `[1,2]`, điểm `x=1` là cực tiểu cục bộ tương đối với `D`: có thể chọn bán kính nhỏ hơn `2` để lân cận của `1` trong `D` chỉ chứa các điểm thuộc `[1,2]`, và mọi điểm đó đều có giá trị ít nhất `1`.

Tuy nhiên, trên thành phần `[-2,-1]`, điểm `x=-2` có giá trị `-2`, nhỏ hơn `f(1)=1`. Vì vậy `x=1` không phải cực tiểu toàn cục; cực tiểu toàn cục đạt tại `x=-2`.

Ví dụ này nhấn mạnh rằng “cục bộ” luôn phụ thuộc vào lân cận trong miền khả thi, còn “toàn cục” xét mọi điểm khả thi.

## 4. Infimum và minimum: giá trị nhỏ nhất có thể không được đạt

**Infimum** (cận dưới đúng) của tập giá trị `f(D)` là số lớn nhất trong tất cả các cận dưới của tập đó. Ký hiệu:

```text
inf_{x∈D} f(x)
```

Infimum là giới hạn dưới tốt nhất, nhưng chưa chắc có điểm nào đạt được. Một **minimum** chỉ tồn tại khi có `x*∈D` sao cho `f(x*)=inf f(D)`.

Ví dụ:

```text
D = (0,1)
f(x) = x²
```

Ta có `inf_{x∈D} f(x)=0`, vì các giá trị có thể tiến gần `0` tùy ý. Nhưng `x=0` không thuộc `D`, nên không có điểm đạt giá trị `0`. Bài toán không có cực tiểu toàn cục dù infimum hữu hạn.

Ngược lại, với `D=[0,1]` và cùng hàm `f(x)=x²`, điểm `x*=0` thuộc miền và đạt giá trị `0`; do đó minimum tồn tại.

Đây là khác biệt quan trọng trong tối ưu số: một dãy nghiệm có giá trị mục tiêu tiến gần infimum không bảo đảm có một nghiệm tối ưu trong miền.

## 5. Cực tiểu toàn cục và cục bộ trong đồ thị

Với hàm một biến, cực tiểu cục bộ thường xuất hiện ở đáy một “thung lũng” của đồ thị. Cực tiểu toàn cục là điểm thấp nhất trong toàn bộ miền.

```text
Giá trị f(x)
   ^
   |       __
   |  __  /  \       __
   | /  \/    \_____/  \
   |/                     \__
   +----------------------------> x
      đáy cục bộ       đáy thấp nhất
```

Một đồ thị có thể có nhiều đáy cục bộ với độ cao khác nhau. Các thuật toán dựa trên thông tin đạo hàm tại chỗ thường tìm được một điểm dừng hoặc một cực tiểu cục bộ; để kết luận toàn cục cần thêm cấu trúc như tính lồi, hoặc một chứng minh so sánh trên toàn miền.

## 6. Định lý giá trị lớn nhất và nhỏ nhất Weierstrass

Một điều kiện đủ cơ bản để bảo đảm cực tiểu và cực đại tồn tại là định lý Weierstrass.

**Định lý Weierstrass.** Nếu `D` là tập compact, không rỗng trong `ℝⁿ` và `f:D→ℝ` liên tục, thì tồn tại `x_min,x_max∈D` sao cho:

```text
f(x_min) ≤ f(x) ≤ f(x_max)
với mọi x ∈ D
```

Do đó hàm liên tục trên tập compact đạt cả giá trị nhỏ nhất lẫn giá trị lớn nhất.

Trong `ℝⁿ`, một tập compact tương đương với tập **đóng và bị chặn** (định lý Heine–Borel). Vì thế, một điều kiện dễ kiểm tra là:

- `D` không rỗng, đóng và bị chặn.
- `f` liên tục trên `D`.

Khi hai điều kiện này đúng, ta biết nghiệm toàn cục tồn tại, dù chưa biết nghiệm nằm ở đâu hoặc có thể tính bằng công thức nào.

### 6.1. Vì sao tính compact quan trọng?

Tập đóng chứa các điểm giới hạn của nó; tính bị chặn ngăn các điểm chạy ra vô hạn. Hai tính chất này giúp một dãy điểm khả thi có thể trích ra một dãy con hội tụ tới một điểm vẫn nằm trong miền.

Nếu `x_k` là dãy điểm mà `f(x_k)` tiến tới infimum, tính compact cho phép lấy dãy con hội tụ `x_{k_j}→x*∈D`. Tính liên tục suy ra:

```text
f(x*) = lim_j f(x_{k_j}) = inf_{x∈D} f(x)
```

Vì vậy `x*` đạt infimum và là cực tiểu toàn cục. Lập luận tương tự áp dụng cho supremum để chứng minh cực đại tồn tại.

## 7. Ví dụ áp dụng Weierstrass

Xét:

```text
f(x,y) = x² + 2y² - 2x + 4y
D = [0,2] × [-2,1]
```

Miền `D` là hình chữ nhật đóng và bị chặn, nên compact. Hàm `f` là đa thức, do đó liên tục. Theo Weierstrass, `f` đạt cả minimum và maximum trên `D`.

Ta có thể hoàn thành việc tìm cực tiểu bằng biến đổi bình phương:

```text
f(x,y) = (x-1)² + 2(y+1)² - 3
```

Điểm `(1,-1)` thuộc `D` và làm hai bình phương bằng `0`. Do đó:

```text
min_D f = -3, đạt duy nhất tại (1,-1)
```

Định lý bảo đảm sự tồn tại trước khi ta tìm được điểm cụ thể; phép biến đổi đại số cho biết nghiệm và giá trị tối ưu trong ví dụ này.

## 8. Điều gì có thể xảy ra khi miền không compact?

Điều kiện compact là đủ nhưng không phải cần. Nếu miền không compact, cực tiểu vẫn có thể tồn tại, nhưng ta không thể dùng trực tiếp định lý Weierstrass.

**Miền không đóng:**

```text
D = (0,1),  f(x)=x
```

Infimum là `0` nhưng không đạt được vì `0∉D`.

**Miền không bị chặn nhưng vẫn có nghiệm:**

```text
D = ℝ,  f(x)=x²
```

Miền không bị chặn, nhưng `x*=0` là cực tiểu toàn cục.

**Miền không bị chặn và không có cực tiểu:**

```text
D = ℝ,  f(x)=e^x
```

Ta có `inf f(D)=0`, nhưng `e^x>0` với mọi `x` hữu hạn; giá trị `0` chỉ được tiến tới khi `x→−∞`.

Như vậy, không compact không đồng nghĩa với không có nghiệm. Nó chỉ có nghĩa là điều kiện đủ đơn giản của Weierstrass không được thỏa; cần một lập luận khác hoặc một điều kiện bổ sung.

## 9. Tính cưỡng bức (coercivity) bảo đảm tồn tại trên miền đóng không bị chặn

Một công cụ quan trọng thay thế tính bị chặn của miền là **tính cưỡng bức**. Hàm `f:D→ℝ` được gọi là coercive trên `D⊆ℝⁿ` nếu:

```text
f(x) → +∞ khi ||x|| → ∞ và x∈D
```

Nói cách khác, giá trị hàm tăng không giới hạn khi điểm khả thi đi ra xa vô hạn.

**Mệnh đề.** Nếu `D` là tập đóng, không rỗng và `f` liên tục, coercive trên `D`, thì `f` đạt cực tiểu toàn cục trên `D`.

Ý tưởng chứng minh: chọn một điểm khả thi `x₀`. Vì `f` coercive, mọi điểm đủ xa đều có `f(x)>f(x₀)`. Do đó ta chỉ cần tìm cực tiểu trong một tập mức dưới:

```text
K = {x∈D | f(x)≤f(x₀)}
```

Tập `K` đóng vì `D` đóng và `f` liên tục; nó bị chặn vì `f` coercive; đồng thời không rỗng vì chứa `x₀`. Vậy `K` compact. Theo Weierstrass, `f` đạt cực tiểu trên `K`. Mọi điểm ngoài `K` có giá trị lớn hơn `f(x₀)`, nên điểm cực tiểu trên `K` cũng là cực tiểu toàn cục trên `D`.

### 9.1. Ví dụ hàm bình phương

Với:

```text
f(x)=x²+3x+5
D=ℝ
```

Khi `|x|→∞`, ta có `f(x)→∞`; hàm coercive. Hoàn thành bình phương:

```text
f(x)=(x+3/2)²+11/4
```

Vì vậy cực tiểu toàn cục đạt tại `x*=-3/2`, với giá trị `11/4`, dù miền `ℝ` không bị chặn.

## 10. Tính nửa liên tục dưới và phiên bản tổng quát

Tính liên tục của `f` là điều kiện đủ trong Weierstrass. Để bảo đảm cực tiểu, có thể nới lỏng thành **nửa liên tục dưới** (lower semicontinuity).

Hàm `f:D→ℝ∪{+∞}` nửa liên tục dưới tại `x` nếu với mọi dãy `x_k→x` trong `D`:

```text
f(x) ≤ lim inf_(k→∞) f(x_k)
```

Trực giác: khi tiến tới `x`, giới hạn dưới của các giá trị lân cận không thể nhỏ hơn giá trị tại `x`. Một hàm nửa liên tục dưới trên tập compact không rỗng, với giá trị không nhận `−∞` và có infimum hữu hạn, đạt infimum của nó.

Khái niệm này hữu ích khi hàm mục tiêu có gián đoạn kiểu nhảy lên hoặc khi ràng buộc được mô tả bằng hàm mở rộng nhận `+∞` bên ngoài miền khả thi.

Không nên thay nửa liên tục dưới bằng nửa liên tục trên khi đang chứng minh sự tồn tại của cực tiểu; hai khái niệm có vai trò đối ngẫu đối với cực tiểu và cực đại.

## 11. Điểm dừng và điều kiện đạo hàm bậc nhất

Điều kiện đạo hàm giúp tìm các ứng viên cực tiểu, nhưng cần phân biệt điều kiện cần và điều kiện đủ.

**Định lý Fermat (điều kiện cần bậc nhất).** Nếu `f` khả vi trên một lân cận mở của `x*` trong `ℝⁿ` và `x*` là cực tiểu cục bộ không ràng buộc, thì:

```text
∇f(x*) = 0
```

Điểm thỏa `∇f(x)=0` được gọi là **điểm dừng**. Mọi cực tiểu cục bộ nằm trong miền mở và khả vi đều là điểm dừng, nhưng không phải mọi điểm dừng đều là cực tiểu.

Ví dụ:

- `f(x)=x²` có điểm dừng `0`, là cực tiểu toàn cục.
- `f(x)=−x²` có điểm dừng `0`, là cực đại cục bộ.
- `f(x)=x³` có điểm dừng `0`, nhưng không phải cực tiểu hay cực đại.

Ở biên miền khả thi, gradient không nhất thiết bằng `0`. Ví dụ `f(x)=x` trên `[0,1]` đạt cực tiểu tại `x=0`, nhưng `f'(0)=1`.

## 12. Điều kiện đạo hàm bậc hai

Giả sử `f` có đạo hàm bậc hai liên tục gần điểm dừng `x*`. Ma trận Hessian là:

```text
∇²f(x*) = [∂²f/∂xᵢ∂xⱼ]ᵢⱼ
```

Đối với cực tiểu cục bộ trong miền mở:

- Nếu `x*` là cực tiểu cục bộ và Hessian tồn tại, Hessian phải nửa xác định dương (positive semidefinite, PSD).
- Nếu `∇f(x*)=0` và Hessian xác định dương (positive definite, PD), thì `x*` là cực tiểu cục bộ nghiêm ngặt.
- Nếu Hessian xác định âm, điểm dừng là cực đại cục bộ nghiêm ngặt.
- Nếu Hessian bất định, điểm dừng là điểm yên ngựa, không phải cực tiểu hay cực đại.

Nếu Hessian chỉ nửa xác định dương, phép kiểm tra bậc hai thường chưa đủ kết luận. Ví dụ `f(x)=x⁴` có Hessian tại `0` bằng `0`, nhưng `0` vẫn là cực tiểu nghiêm ngặt.

### 12.1. Ví dụ hai biến

Cho:

```text
f(x,y)=x²+3y²
```

Gradient và Hessian:

```text
∇f(x,y) = (2x, 6y)ᵀ
∇²f(x,y) = [2  0]
           [0  6]
```

Điểm dừng duy nhất là `(0,0)`. Hessian có hai trị riêng dương `2` và `6`, nên xác định dương. Điểm `(0,0)` là cực tiểu cục bộ nghiêm ngặt; đồng thời vì tổng hai bình phương không âm, đây còn là cực tiểu toàn cục.

## 13. Ràng buộc và cực tiểu trên biên

Với bài toán:

```text
minimize f(x)
subject to x∈D
```

điều kiện cực tiểu được xét tương đối trên `D`. Một điểm tối ưu có thể nằm trong phần trong của miền hoặc trên biên.

Ví dụ:

```text
f(x,y)=x²+y²
D={(x,y) | x≥1}
```

Điểm `(1,0)` là cực tiểu toàn cục trên `D`, vì mọi điểm khả thi có `x²+y²≥1`. Gradient tại đó là `(2,0)`, không bằng `0`; điểm nằm trên biên `x=1`.

Trong các bài toán ràng buộc trơn, điều kiện tối ưu thường được mô tả bằng gradient và các pháp tuyến của ràng buộc. Điều kiện Karush–Kuhn–Tucker (KKT) là một hệ điều kiện cần dưới các giả thiết chính quy phù hợp. Không thể áp dụng KKT một cách máy móc nếu điều kiện chính quy không thỏa; cũng cần phân biệt KKT là điều kiện cần hay đủ tùy cấu trúc lồi của bài toán.

## 14. Hàm lồi: cực tiểu cục bộ là cực tiểu toàn cục

Cho `C⊆ℝⁿ` là tập lồi. Hàm `f:C→ℝ` là **lồi** nếu với mọi `x,y∈C` và `λ∈[0,1]`:

```text
f(λx+(1-λ)y) ≤ λf(x)+(1-λ)f(y)
```

Đồ thị của hàm lồi nằm dưới hoặc trùng dây cung nối hai điểm bất kỳ trên đồ thị.

**Tính chất quan trọng.** Với hàm lồi trên tập lồi, mọi cực tiểu cục bộ đều là cực tiểu toàn cục.

Ý tưởng: giả sử `x*` là cực tiểu cục bộ nhưng tồn tại `y` có `f(y)<f(x*)`. Với `λ` đủ nhỏ và dương, điểm `z=λy+(1−λ)x*` nằm gần `x*`. Tính lồi cho:

```text
f(z) ≤ λf(y)+(1-λ)f(x*) < f(x*)
```

Điều này mâu thuẫn với tính cực tiểu cục bộ. Vì vậy không thể có điểm `y` tốt hơn; `x*` phải là cực tiểu toàn cục.

### 14.1. Lồi nghiêm ngặt và tính duy nhất

Hàm `f` **lồi nghiêm ngặt** nếu với `x≠y` và `λ∈(0,1)`:

```text
f(λx+(1-λ)y) < λf(x)+(1-λ)f(y)
```

Nếu một hàm lồi nghiêm ngặt đạt cực tiểu trên tập lồi, điểm cực tiểu đó là duy nhất. Nếu có hai điểm cực tiểu khác nhau, điểm nằm giữa chúng sẽ có giá trị nhỏ hơn giá trị cực tiểu, tạo mâu thuẫn.

Với hàm khả vi hai lần trên tập lồi mở, Hessian PSD ở mọi điểm là điều kiện đủ cho tính lồi; Hessian PD ở mọi điểm là điều kiện đủ cho tính lồi nghiêm ngặt trong các miền thích hợp. Điều kiện Hessian PD là một tiêu chuẩn mạnh; tính lồi nghiêm ngặt không nhất thiết đòi Hessian PD tại mọi điểm.

## 15. Lồi không tự động bảo đảm nghiệm tồn tại

Tính lồi giúp phân biệt cực tiểu cục bộ và toàn cục, nhưng không tự bảo đảm một điểm đạt minimum.

Ví dụ:

```text
D=(0,1)
f(x)=x²
```

Hàm lồi nghiêm ngặt trên miền lồi `D`, nhưng infimum bằng `0` và không đạt vì `0` không thuộc miền. Do đó bài toán không có minimizer.

Muốn có cả tính toàn cục và sự tồn tại, ta cần kết hợp cấu trúc lồi với điều kiện tồn tại phù hợp, chẳng hạn miền compact và hàm liên tục, hoặc miền đóng cùng hàm coercive.

## 16. Thuật toán tìm cực tiểu và giới hạn của kết luận

Gradient descent cập nhật:

```text
x_{k+1}=x_k-η_k∇f(x_k)
```

Trong đó `η_k>0` là learning rate hoặc bước đi. Với bài toán không ràng buộc, thuật toán thường hướng tới điểm có gradient nhỏ; với bài toán có ràng buộc, có thể cần phép chiếu hoặc một phương pháp xử lý ràng buộc khác.

Việc thuật toán hội tụ tới một điểm dừng không tự chứng minh điểm đó là cực tiểu toàn cục. Kết luận mạnh hơn cần giả thiết về hàm mục tiêu, bước đi và thuật toán.

- Với hàm lồi khả vi, điểm dừng là cực tiểu toàn cục.
- Với hàm lồi nghiêm ngặt, nếu cực tiểu tồn tại thì nó duy nhất.
- Với hàm không lồi, gradient descent có thể dừng tại cực tiểu cục bộ, điểm yên ngựa hoặc vùng gradient nhỏ.
- Với hàm coercive và liên tục trên miền đóng, có thể bảo đảm nghiệm toàn cục tồn tại; điều này không tự bảo đảm một thuật toán cụ thể tìm được nghiệm.

Trong tối ưu số, cũng cần phân biệt hội tụ của dãy điểm, hội tụ của giá trị mục tiêu và hội tụ tới nghiệm. Ba khái niệm này có liên quan nhưng không đồng nhất nếu thiếu giả thiết compact hoặc điều kiện chính quy.

## 17. Ví dụ tổng hợp: tối ưu hàm lồi trên đoạn đóng

Xét:

```text
f(x)=(x-3)²+2
D=[0,5]
```

Miền `D` compact và `f` liên tục, nên Weierstrass bảo đảm minimum tồn tại. Hàm lồi nghiêm ngặt vì `f''(x)=2>0`. Điểm dừng `f'(x)=2(x-3)=0` cho `x*=3`, thuộc `D`.

Giá trị:

```text
f(3)=2
```

Do hàm lồi, điểm dừng là cực tiểu toàn cục; do lồi nghiêm ngặt, nghiệm là duy nhất.

Nếu đổi miền thành `D=[0,2]`, điểm dừng `3` không khả thi. Hàm giảm trên `[0,2]`, nên cực tiểu đạt ở biên `x=2`, với `f(2)=3`. Điều này cho thấy cần xét cả biên khi miền bị ràng buộc.

## 18. Bảng phân biệt các khái niệm

| Khái niệm | So sánh trên miền nào? | Điều kiện/ý nghĩa |
|---|---|---|
| Cực tiểu cục bộ | Một lân cận của điểm, giao với `D` | Không có điểm gần hơn trong `D` cho giá trị nhỏ hơn |
| Cực tiểu toàn cục | Toàn bộ `D` | Không có điểm khả thi nào cho giá trị nhỏ hơn |
| Cực tiểu cục bộ nghiêm ngặt | Một lân cận | Mọi điểm lân cận khác đều có giá trị lớn hơn |
| Infimum | Tập giá trị `f(D)` | Cận dưới đúng, chưa chắc được đạt |
| Minimum | Tập giá trị `f(D)` | Infimum được đạt tại ít nhất một điểm trong `D` |
| Điểm dừng | Điểm trong miền mở, hàm khả vi | `∇f(x)=0`; chưa đủ kết luận cực tiểu |

## 19. Quy trình phân tích bài toán cực tiểu

1. Xác định hàm mục tiêu `f` và miền khả thi `D`.
2. Kiểm tra miền có không rỗng, đóng, bị chặn hoặc compact không.
3. Kiểm tra tính liên tục của `f` trên miền.
4. Nếu miền compact và hàm liên tục, kết luận minimum tồn tại theo Weierstrass.
5. Nếu miền đóng nhưng không bị chặn, kiểm tra tính coercive hoặc điều kiện compact của tập mức dưới.
6. Phân biệt infimum với minimum; kiểm tra điểm đạt cận dưới có thuộc `D` hay không.
7. Tìm ứng viên bên trong miền bằng điều kiện `∇f=0` nếu hàm khả vi.
8. Kiểm tra Hessian để phân loại điểm dừng khi các giả thiết bậc hai phù hợp.
9. Xét riêng các điểm biên và điều kiện ràng buộc.
10. Nếu hàm lồi trên miền lồi, dùng tính chất cực tiểu cục bộ là cực tiểu toàn cục.
11. Nếu hàm lồi nghiêm ngặt và nghiệm tồn tại, kết luận nghiệm duy nhất.
12. Kiểm tra giá trị mục tiêu tại tất cả ứng viên cần thiết và diễn giải nghiệm theo bài toán.

## 20. Những lỗi thường gặp

1. **Đồng nhất cực tiểu cục bộ với cực tiểu toàn cục:** điểm tốt nhất trong một lân cận có thể kém hơn điểm ở xa.
2. **Nhầm điểm cực tiểu với giá trị cực tiểu:** `x*` là điểm, `f(x*)` là giá trị.
3. **Nhầm infimum với minimum:** infimum có thể không được đạt nếu miền không chứa điểm giới hạn.
4. **Cho rằng mọi bài toán có hàm liên tục đều có nghiệm:** cần thêm điều kiện về miền, chẳng hạn compact.
5. **Cho rằng miền không compact thì không có nghiệm:** `x²` trên `ℝ` vẫn đạt cực tiểu tại `0`.
6. **Coi điều kiện `∇f=0` là đủ:** điểm dừng có thể là cực đại hoặc điểm yên ngựa.
7. **Bỏ qua biên miền khả thi:** nghiệm có ràng buộc thường nằm trên biên và gradient không nhất thiết bằng `0`.
8. **Cho rằng tính lồi tự bảo đảm tồn tại nghiệm:** hàm lồi trên miền mở vẫn có thể chỉ có infimum.
9. **Nhầm điều kiện đủ với điều kiện cần:** compact và liên tục là điều kiện đủ của Weierstrass, không phải điều kiện cần.
10. **Dùng KKT không kiểm tra điều kiện chính quy:** KKT cần các giả thiết phù hợp và vai trò cần/đủ phụ thuộc bài toán.
11. **Cho rằng thuật toán hội tụ là bằng chứng tối ưu toàn cục:** cần giả thiết về tính lồi hoặc một chứng minh khác.
12. **Bỏ qua tính coercive trên miền đóng:** đây là cách quan trọng để chứng minh tồn tại khi miền không bị chặn.

## 21. Tự kiểm tra

1. Cực tiểu toàn cục của `f` trên `D` được định nghĩa thế nào? Đáp án: `f(x*)≤f(x)` với mọi `x∈D`.
2. Cực tiểu cục bộ so sánh với những điểm nào? Các điểm khả thi trong một lân cận của `x*`.
3. `argmin` biểu diễn gì? Tập các điểm đạt giá trị cực tiểu.
4. Infimum có nhất thiết được đạt không? Không.
5. Với `f(x)=x²` trên `(0,1)`, infimum có phải minimum không? Không; infimum là `0` nhưng `0` không thuộc miền.
6. Định lý Weierstrass cần điều kiện cơ bản nào? Miền compact, không rỗng và hàm liên tục.
7. Một tập compact trong `ℝⁿ` có đặc điểm nào? Đóng và bị chặn.
8. Miền không bị chặn có thể vẫn có cực tiểu không? Có; ví dụ `x²` trên `ℝ`.
9. Tính coercive có ý nghĩa gì? Hàm tiến tới `+∞` khi chuẩn của điểm khả thi tiến tới vô hạn.
10. Điều kiện cần bậc nhất cho cực tiểu không ràng buộc trong miền mở là gì? `∇f(x*)=0`.
11. Hessian xác định dương tại điểm dừng cho kết luận gì? Cực tiểu cục bộ nghiêm ngặt.
12. Hessian nửa xác định dương có luôn đủ kết luận cực tiểu không? Không; phép kiểm tra bậc hai có thể không kết luận.
13. Với hàm lồi trên tập lồi, cực tiểu cục bộ có phải toàn cục không? Có.
14. Hàm lồi nghiêm ngặt có thể có hai điểm cực tiểu toàn cục khác nhau không? Không, nếu cực tiểu tồn tại.
15. Tính lồi có tự bảo đảm nghiệm tồn tại không? Không; cần thêm điều kiện tồn tại.
16. Vì sao nghiệm trên biên có thể không thỏa `∇f=0`? Điều kiện Fermat dạng này áp dụng cho điểm cực tiểu trong miền mở không ràng buộc.

Cực tiểu cục bộ chỉ so sánh các điểm khả thi gần nghiệm, còn cực tiểu toàn cục so sánh trên toàn miền. Infimum là cận dưới tốt nhất nhưng chỉ trở thành minimum khi có điểm đạt nó. Tính liên tục trên miền compact là điều kiện đủ kinh điển để nghiệm tồn tại; trên miền đóng không bị chặn, tính coercive có thể thay thế vai trò bị chặn. Tính lồi giúp nâng kết luận cục bộ thành toàn cục, nhưng bản thân nó không bảo đảm nghiệm được đạt. Khi phân tích một bài toán, hãy tách rõ tồn tại, tính tối ưu và phương pháp tìm nghiệm.
