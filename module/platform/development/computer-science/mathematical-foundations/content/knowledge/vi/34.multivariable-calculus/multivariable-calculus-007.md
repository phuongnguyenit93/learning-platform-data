# Ma trận Jacobian của ánh xạ nhiều đầu ra

Trong module **Computer Science Mathematical Foundations**, giải tích nhiều biến mô tả cách một đầu vào gồm nhiều tọa độ làm thay đổi một hoặc nhiều đầu ra. Khi một ánh xạ nhận `n` biến đầu vào và trả về `m` giá trị, ta cần một cấu trúc ghi lại ảnh hưởng cục bộ của từng đầu vào lên từng đầu ra. **Ma trận Jacobian** làm đúng nhiệm vụ đó: nó sắp xếp tất cả đạo hàm riêng bậc nhất thành một ma trận `m×n`. Jacobian là công cụ trung tâm để tuyến tính hóa ánh xạ, áp dụng quy tắc dây chuyền, phân tích độ nhạy, tối ưu hóa nhiều biến và lan truyền gradient trong học máy.

## 1. Ánh xạ nhiều đầu ra

Xét một ánh xạ:

```text
f: ℝⁿ → ℝᵐ
```

Đầu vào là vectơ cột:

```text
x = (x₁, x₂, ..., xₙ)ᵀ
```

Đầu ra cũng là vectơ cột gồm `m` hàm thành phần:

```text
f(x) = (f₁(x), f₂(x), ..., fₘ(x))ᵀ
```

Mỗi thành phần `fᵢ` là một hàm vô hướng phụ thuộc vào các biến `x₁,...,xₙ`. Ví dụ, một chương trình nhận hai đặc trưng đầu vào như nhiệt độ và tải hệ thống, rồi trả về ba dự đoán như độ trễ, mức sử dụng CPU và xác suất lỗi. Khi đó `n=2`, `m=3`.

Ta giả sử các hàm thành phần có đạo hàm riêng tại điểm đang xét. Để có xấp xỉ tuyến tính tốt và áp dụng các định lý vi phân thông thường, ta thường yêu cầu ánh xạ khả vi; một điều kiện đủ quen thuộc là các đạo hàm riêng liên tục trong một lân cận của điểm.

## 2. Định nghĩa ma trận Jacobian

Ma trận Jacobian của `f` tại điểm `x` là ma trận gồm đạo hàm riêng của từng đầu ra theo từng đầu vào:

```text
             ∂f₁/∂x₁  ∂f₁/∂x₂  ...  ∂f₁/∂xₙ
             ∂f₂/∂x₁  ∂f₂/∂x₂  ...  ∂f₂/∂xₙ
J_f(x)  =    ...       ...      ...  ...
             ∂fₘ/∂x₁  ∂fₘ/∂x₂  ...  ∂fₘ/∂xₙ
```

Viết theo chỉ số:

```text
[J_f(x)]ᵢⱼ = ∂fᵢ/∂xⱼ
```

Quy ước trong bài này là **mỗi hàng ứng với một đầu ra, mỗi cột ứng với một đầu vào**. Vì vậy nếu `f:ℝⁿ→ℝᵐ`, Jacobian có `m` hàng và `n` cột:

```text
J_f(x) ∈ ℝᵐˣⁿ
```

Phần tử ở hàng `i`, cột `j` cho biết đầu ra thứ `i` thay đổi tức thời bao nhiêu khi chỉ thay đổi đầu vào thứ `j`, tại điểm đang xét.

### 2.1. Trường hợp một đầu ra

Nếu `m=1`, ánh xạ là hàm vô hướng:

```text
f: ℝⁿ → ℝ
```

Jacobian trở thành một ma trận một hàng:

```text
J_f(x) = [ ∂f/∂x₁  ∂f/∂x₂  ...  ∂f/∂xₙ ]
```

Nó là chuyển vị của gradient dạng vectơ cột thường dùng:

```text
∇f(x) = (∂f/∂x₁, ..., ∂f/∂xₙ)ᵀ
J_f(x) = ∇f(x)ᵀ
```

### 2.2. Trường hợp nhiều đầu ra

Nếu `m>1`, mỗi đầu ra có một gradient riêng. Jacobian xếp các gradient dạng hàng:

```text
J_f(x) = [ ∇f₁(x)ᵀ ]
         [ ∇f₂(x)ᵀ ]
         [    ...    ]
         [ ∇fₘ(x)ᵀ ]
```

Nhờ đó, một ma trận duy nhất mô tả độ nhạy của toàn bộ đầu ra đối với toàn bộ đầu vào.

## 3. Ví dụ: ánh xạ từ ℝ² sang ℝ²

Cho:

```text
f(x,y) = (f₁(x,y), f₂(x,y))
f₁(x,y) = x² + 3y
f₂(x,y) = xy
```

Tính các đạo hàm riêng:

```text
∂f₁/∂x = 2x       ∂f₁/∂y = 3
∂f₂/∂x = y        ∂f₂/∂y = x
```

Vì vậy:

```text
J_f(x,y) = [2x  3]
           [ y  x]
```

Tại điểm `(1,2)`:

```text
J_f(1,2) = [2  3]
           [2  1]
```

Ma trận cho biết tại điểm này, một thay đổi nhỏ `Δx` ở đầu vào thứ nhất và `Δy` ở đầu vào thứ hai làm hai đầu ra thay đổi gần đúng như thế nào:

```text
Δf₁ ≈ 2Δx + 3Δy
Δf₂ ≈ 2Δx + 1Δy
```

Đây là xấp xỉ cục bộ; với thay đổi lớn, các số hạng bậc cao có thể đáng kể.

## 4. Ví dụ: ánh xạ có nhiều đầu ra hơn đầu vào

Xét ánh xạ `f:ℝ²→ℝ³`:

```text
f(x,y) = (x²+y, xy, sin(x))
```

Ba hàm thành phần là:

```text
f₁(x,y)=x²+y
f₂(x,y)=xy
f₃(x,y)=sin(x)
```

Các đạo hàm riêng:

```text
∂f₁/∂x=2x      ∂f₁/∂y=1
∂f₂/∂x=y       ∂f₂/∂y=x
∂f₃/∂x=cos(x)  ∂f₃/∂y=0
```

Do đó:

```text
J_f(x,y) = [2x      1]
           [ y      x]
           [cos(x)  0]
```

Jacobian có kích thước `3×2`, đúng với hai biến đầu vào và ba đầu ra. Tại `(1,2)`:

```text
J_f(1,2) = [2      1]
           [2      1]
           [cos(1) 0]
```

Không cần Jacobian phải vuông. Với ánh xạ nhiều đầu ra, trường hợp chữ nhật là hoàn toàn bình thường.

## 5. Jacobian mô tả phép tuyến tính hóa

Giả sử `f:ℝⁿ→ℝᵐ` khả vi tại `x`. Với một nhiễu nhỏ `h∈ℝⁿ`, ta có xấp xỉ:

```text
f(x+h) ≈ f(x) + J_f(x)h
```

Phát biểu chính xác hơn:

```text
f(x+h) = f(x) + J_f(x)h + r(h)
||r(h)|| / ||h|| → 0 khi ||h|| → 0
```

`J_f(x)h` là phần biến thiên tuyến tính bậc nhất; `r(h)` là phần dư nhỏ hơn bậc nhất khi `h` tiến về vectơ không.

Vì thế Jacobian chính là ma trận của **đạo hàm toàn phần** (total derivative) theo cơ sở tọa độ chuẩn. Nó không chỉ tập hợp các đạo hàm riêng mà còn biểu diễn ánh xạ tuyến tính tốt nhất xấp xỉ sự thay đổi của `f` tại điểm.

### 5.1. Ví dụ xấp xỉ gần điểm

Với ánh xạ ở phần 3, tại `(1,2)` ta có:

```text
f(1,2) = (1²+3·2, 1·2) = (7,2)
J_f(1,2) = [2  3]
           [2  1]
```

Cho nhiễu đầu vào `h=(0.01,-0.02)ᵀ`. Xấp xỉ tuyến tính dự đoán:

```text
J_f(1,2)h = [2·0.01 + 3·(-0.02)]
            [2·0.01 + 1·(-0.02)]
          = [-0.04]
            [ 0.00]
```

Vậy:

```text
f(1.01,1.98) ≈ (7,2) + (-0.04,0)
             = (6.96,2)
```

Giá trị chính xác là:

```text
f₁(1.01,1.98) = 1.01² + 3·1.98 = 6.9601
f₂(1.01,1.98) = 1.01·1.98 = 1.9998
```

Xấp xỉ tuyến tính rất gần kết quả chính xác vì nhiễu nhỏ. Sai khác xuất hiện do các thành phần bậc cao bị bỏ qua.

## 6. Vi phân và quan hệ giữa các biến

Với mỗi đầu ra `fᵢ`, vi phân toàn phần tại `x` là:

```text
dfᵢ = (∂fᵢ/∂x₁)dx₁ + ... + (∂fᵢ/∂xₙ)dxₙ
```

Gom các vi phân thành vectơ cột:

```text
df = (df₁, ..., dfₘ)ᵀ
dx = (dx₁, ..., dxₙ)ᵀ
```

Ta có dạng ma trận:

```text
df = J_f(x) dx
```

Đẳng thức này biểu diễn phần thay đổi bậc nhất. Với biến thiên hữu hạn nhỏ, ta dùng `Δf≈J_f(x)Δx`; với vi phân, công thức là quan hệ tuyến tính giữa các vi phân.

## 7. Quy tắc dây chuyền cho ánh xạ nhiều biến

Ma trận Jacobian làm cho quy tắc dây chuyền trở thành phép nhân ma trận.

Cho hai ánh xạ khả vi:

```text
f: ℝⁿ → ℝᵐ
g: ℝᵐ → ℝᵖ
```

Hợp thành là:

```text
g∘f: ℝⁿ → ℝᵖ
```

Khi đó:

```text
J_(g∘f)(x) = J_g(f(x)) J_f(x)
```

Kích thước khớp tự nhiên:

```text
J_g(f(x)) : p×m
J_f(x)    : m×n
Tích      : p×n
```

Ma trận của ánh xạ ngoài `g` nằm bên trái, ma trận của ánh xạ trong `f` nằm bên phải vì `f` được áp dụng trước.

### 7.1. Ví dụ tính quy tắc dây chuyền

Đặt:

```text
f(x,y) = (u,v) = (x+y, xy)
g(u,v) = (u², u+3v)
h = g∘f
```

Jacobian của `f`:

```text
J_f(x,y) = [1  1]
           [y  x]
```

Jacobian của `g`:

```text
J_g(u,v) = [2u  0]
           [ 1  3]
```

Thay `u=x+y`, ta nhân:

```text
J_g(f(x,y))J_f(x,y)
= [2(x+y)  0] [1  1]
  [   1    3] [y  x]

= [2(x+y)       2(x+y)]
  [1+3y         1+3x ]
```

Do đó:

```text
J_h(x,y) = [2(x+y)  2(x+y)]
           [1+3y    1+3x ]
```

Kiểm tra bằng cách viết trực tiếp hợp thành:

```text
h(x,y) = ((x+y)², (x+y)+3xy)
```

Lấy đạo hàm riêng của hai thành phần cho đúng Jacobian vừa tìm được.

## 8. Đạo hàm theo hướng

Jacobian cho phép tính tốc độ thay đổi của mọi đầu ra theo một hướng đầu vào.

Cho vectơ hướng `v∈ℝⁿ`. Đạo hàm theo hướng của ánh xạ tại `x` là:

```text
Df(x)[v] = J_f(x)v
```

Nếu `v` là vectơ đơn vị, biểu thức cho tốc độ thay đổi khi di chuyển với tốc độ đơn vị theo hướng đó. Nếu `v` không phải vectơ đơn vị, kết quả còn phụ thuộc độ dài của `v`.

Với ánh xạ nhiều đầu ra, `J_f(x)v` là vectơ gồm đạo hàm theo hướng của từng thành phần:

```text
J_f(x)v = (Df₁(x)[v], ..., Dfₘ(x)[v])ᵀ
```

Ví dụ, nếu `J_f(1,2)=[[2,3],[2,1]]` và `v=(1,0)ᵀ`, thì:

```text
J_f(1,2)v = (2,2)ᵀ
```

Khi chỉ tăng đầu vào thứ nhất, hai đầu ra có tốc độ thay đổi tức thời bằng `2` tại điểm đang xét.

## 9. Hạng của Jacobian và số hướng biến thiên

Hạng ma trận Jacobian tại `x`, ký hiệu `rank(J_f(x))`, là số cột hoặc hàng độc lập tuyến tính tối đa. Nó cho biết đạo hàm tuyến tính có bao nhiêu hướng biến thiên đầu ra độc lập tại điểm đó.

Với `f:ℝⁿ→ℝᵐ`, ta luôn có:

```text
rank(J_f(x)) ≤ min(m,n)
```

Một số cách diễn giải:

- Nếu hạng bằng `n` (điều này chỉ có thể khi `m≥n`), đạo hàm không làm mất hướng đầu vào nào ở bậc nhất.
- Nếu hạng nhỏ hơn `n`, có hướng đầu vào khác không mà biến thiên đầu ra bậc nhất bằng `0`.
- Nếu hạng bằng `m` (chỉ có thể khi `n≥m`), đạo hàm có thể tạo ra mọi hướng đầu ra ở bậc nhất.

Đây là kết luận cục bộ về đạo hàm tại điểm; để suy ra cấu trúc toàn cục của ánh xạ cần thêm giả thiết.

### 9.1. Ví dụ mất một hướng

Cho:

```text
f(x,y) = (x+y, 2x+2y)
```

Jacobian không phụ thuộc điểm:

```text
J_f = [1  1]
      [2  2]
```

Hai hàng phụ thuộc tuyến tính nên hạng bằng `1`. Thực tế, đầu ra thứ hai luôn bằng hai lần đầu ra thứ nhất. Hai đầu ra chỉ chứa một hướng thông tin độc lập.

## 10. Jacobian vuông và định thức

Khi `m=n`, Jacobian là ma trận vuông và có thể tính định thức:

```text
det(J_f(x))
```

Định thức Jacobian mô tả hệ số co giãn thể tích có hướng của phép biến đổi tuyến tính hóa tại điểm:

- `|det(J_f(x))|>1`: thể tích nhỏ được phóng đại ở bậc nhất.
- `0<|det(J_f(x))|<1`: thể tích nhỏ bị co lại.
- `det(J_f(x))<0`: phép biến đổi tuyến tính hóa còn đảo hướng.
- `det(J_f(x))=0`: phép tuyến tính hóa làm sụp ít nhất một hướng, nên thể tích `n` chiều bị co về bậc thấp hơn.

Định thức không có ý nghĩa như trên đối với Jacobian chữ nhật. Trong trường hợp `m≠n`, ta dùng hạng và các đại lượng khác để mô tả biến thiên.

### 10.1. Định lý hàm ngược

Nếu `f:ℝⁿ→ℝⁿ` khả vi liên tục trong một lân cận của `x₀` và:

```text
det(J_f(x₀)) ≠ 0
```

thì định lý hàm ngược bảo đảm `f` có một hàm ngược khả vi trong các lân cận thích hợp quanh `x₀` và `f(x₀)`. Điều kiện định thức khác `0` là điều kiện đủ quan trọng để có khả nghịch cục bộ.

Nếu định thức bằng `0`, định lý này không kết luận được. Không thể chỉ từ `det(J_f(x₀))=0` mà khẳng định ánh xạ chắc chắn không có hàm ngược cục bộ; điều kiện của định lý có thể không thỏa dù ánh xạ vẫn khả nghịch theo nghĩa nào đó.

## 11. Jacobian của ánh xạ tuyến tính và affine

Nếu:

```text
f(x)=Ax
```

với ma trận cố định `A∈ℝᵐˣⁿ`, thì:

```text
J_f(x)=A
```

Jacobian không phụ thuộc `x`, vì đạo hàm của ánh xạ tuyến tính chính là ánh xạ đó.

Với ánh xạ affine:

```text
f(x)=Ax+b
```

Ta cũng có:

```text
J_f(x)=A
```

Vectơ tịnh tiến `b` làm thay đổi vị trí đầu ra nhưng không ảnh hưởng đến độ nhạy cục bộ.

Với ánh xạ phi tuyến, Jacobian thường phụ thuộc vào điểm `x`. Nó mô tả ma trận tuyến tính hóa khác nhau tại từng điểm.

## 12. Liên hệ với gradient và lan truyền ngược

Trong học máy, một mô hình có thể ánh xạ vectơ đặc trưng đầu vào thành vectơ dự đoán nhiều thành phần. Jacobian mô tả ảnh hưởng của mỗi đặc trưng lên từng đầu ra.

Giả sử:

```text
y=f(x),  x∈ℝⁿ, y∈ℝᵐ
J_f(x)∈ℝᵐˣⁿ
```

Nếu hàm mất mát `L` là hàm vô hướng của `y`, và gradient được viết dưới dạng vectơ cột, quy tắc dây chuyền cho:

```text
∇_x L = J_f(x)ᵀ ∇_y L
```

Chuyển vị xuất hiện do Jacobian theo quy ước của bài có hàng là đầu ra và cột là đầu vào. Công thức cho phép truyền gradient từ tầng sau về các biến đầu vào hoặc tham số của tầng trước.

Ví dụ, một tầng tuyến tính có `y=Wx+b`, với `W∈ℝᵐˣⁿ`, có Jacobian theo `x` bằng `W`. Khi truyền gradient:

```text
∇_x L = Wᵀ ∇_y L
```

Nếu tầng có hàm kích hoạt theo từng phần tử, Jacobian của hàm kích hoạt là ma trận đường chéo chứa đạo hàm tại từng đầu ra; các Jacobian được nhân theo thứ tự của quy tắc dây chuyền.

## 13. Ứng dụng trong mô hình hóa và kỹ thuật

**Độ nhạy nhiều đầu ra:** một hệ thống có nhiều chỉ số đầu ra có thể dùng Jacobian để biết biến đầu vào nào ảnh hưởng mạnh đến từng chỉ số. Điều này hỗ trợ phân tích nút thắt và chọn biến điều khiển.

**Robot và động học:** Jacobian liên hệ vận tốc của khớp với vận tốc tuyến tính/góc của đầu công tác. Nếu `q` là vectơ góc khớp và `p(q)` là vị trí đầu công tác, thì `ṗ≈J_p(q)q̇`.

**Tối ưu hóa:** khi cần cập nhật nhiều hàm ràng buộc hoặc nhiều đầu ra, Jacobian gom gradient của các hàm thành phần thành một ma trận, phục vụ phương pháp Newton, Gauss–Newton và các thuật toán tối ưu có ràng buộc.

**Lan truyền sai số:** với nhiễu đầu vào nhỏ có ma trận hiệp phương sai `Σ_x`, xấp xỉ tuyến tính cho ma trận hiệp phương sai đầu ra:

```text
Σ_y ≈ J_f(x) Σ_x J_f(x)ᵀ
```

Đây là phép xấp xỉ bậc nhất, phù hợp khi nhiễu nhỏ và ánh xạ có thể tuyến tính hóa tốt quanh điểm làm việc.

**Đổi biến trong tích phân nhiều chiều:** với phép đổi biến khả nghịch cục bộ giữa hai không gian cùng số chiều, trị tuyệt đối định thức Jacobian xuất hiện trong hệ số co giãn thể tích:

```text
dV_y = |det(J_f(x))| dV_x
```

Ở đây `dV_x` và `dV_y` là các phần tử thể tích trong hai hệ tọa độ; công thức mô tả hệ số đổi thể tích tại điểm `x`.

Công thức này cần điều kiện thích hợp về khả vi và khả nghịch; không áp dụng trực tiếp cho ánh xạ chữ nhật.

## 14. Kiểm tra Jacobian bằng sai phân hữu hạn

Khi triển khai một hàm nhiều đầu ra trong chương trình, có thể kiểm tra gần đúng từng cột Jacobian bằng sai phân hữu hạn trung tâm.

Gọi `eⱼ` là vectơ đơn vị theo tọa độ đầu vào thứ `j`. Khi `h` nhỏ:

```text
∂f/∂xⱼ ≈ [f(x+h eⱼ)-f(x-h eⱼ)]/(2h)
```

Vế phải là một vectơ `m` chiều, xấp xỉ cột thứ `j` của Jacobian. Lặp lại với `j=1,...,n` sẽ thu được ma trận `m×n`.

Mã giả:

```text
numerical_jacobian(f, x, h):
    y = f(x)
    m = length(y)
    n = length(x)
    J = zeros(m, n)

    for j = 1 .. n:
        e = zero_vector(n)
        e[j] = 1
        J[:, j] = (f(x + h*e) - f(x - h*e)) / (2*h)

    return J
```

Chọn `h` quá lớn làm sai số xấp xỉ tăng; chọn `h` quá nhỏ có thể khiến sai số làm tròn chi phối. Kiểm tra số chỉ là công cụ phát hiện lỗi, không thay thế chứng minh hoặc phân tích điều kiện của bài toán.

## 15. Quy trình lập ma trận Jacobian

1. Viết rõ ánh xạ `f:ℝⁿ→ℝᵐ` và liệt kê thứ tự các biến đầu vào.
2. Tách đầu ra thành các hàm thành phần `f₁,...,fₘ`.
3. Tính đạo hàm riêng `∂fᵢ/∂xⱼ` cho từng cặp đầu ra/đầu vào.
4. Đặt đạo hàm của cùng một đầu ra trên cùng một hàng.
5. Đặt đạo hàm theo cùng một biến đầu vào trong cùng một cột.
6. Kiểm tra kích thước kết quả là `m×n`.
7. Nếu cần Jacobian tại một điểm, thay tọa độ điểm vào sau khi lấy đạo hàm.
8. Nếu ánh xạ là hợp thành, áp dụng `J_(g∘f)(x)=J_g(f(x))J_f(x)` và kiểm tra kích thước trung gian.
9. Nếu cần độ nhạy theo hướng `v`, tính `J_f(x)v`.
10. Nếu Jacobian vuông và cần kiểm tra khả nghịch cục bộ, xem xét `det(J_f(x))` cùng các giả thiết của định lý hàm ngược.
11. Nếu kết quả được dùng trong chương trình số, có thể đối chiếu bằng sai phân hữu hạn với nhiều bước `h` hợp lý.

## 16. Những lỗi thường gặp

1. **Đảo kích thước Jacobian:** với `f:ℝⁿ→ℝᵐ`, ma trận theo quy ước ở đây có kích thước `m×n`.
2. **Đặt biến đầu vào thành hàng và đầu ra thành cột:** bài này dùng vectơ đầu vào/đầu ra dạng cột; hàng Jacobian ứng với đầu ra.
3. **Nhầm Jacobian với gradient:** gradient chuẩn của hàm vô hướng thường là vectơ cột; Jacobian của hàm vô hướng theo quy ước này là hàng.
4. **Chỉ lấy đạo hàm theo một biến:** phải tính đạo hàm của mọi đầu ra theo mọi đầu vào.
5. **Thay tọa độ điểm trước khi đạo hàm:** thường nên lấy đạo hàm biểu thức tổng quát rồi mới thay điểm để tránh mất thông tin phụ thuộc biến.
6. **Cho rằng tồn tại mọi đạo hàm riêng là đủ để khả vi:** cần kiểm tra khả vi; tính liên tục của các đạo hàm riêng trong lân cận là một điều kiện đủ quen thuộc.
7. **Dùng quy tắc dây chuyền sai thứ tự:** với `g∘f`, tích là `J_g(f(x))J_f(x)`.
8. **Bỏ đối số `f(x)` của Jacobian ngoài:** phải đánh giá `J_g` tại đầu ra của `f`.
9. **Coi Jacobian luôn vuông:** ánh xạ nhiều đầu ra thường có ma trận chữ nhật.
10. **Tính định thức cho ma trận chữ nhật:** định thức chỉ được định nghĩa cho ma trận vuông.
11. **Kết luận ánh xạ không khả nghịch chỉ vì định thức Jacobian bằng `0` tại một điểm:** định lý hàm ngược không áp dụng, nhưng điều đó chưa đủ kết luận không có nghịch đảo cục bộ.
12. **Nhầm xấp xỉ tuyến tính với giá trị chính xác:** công thức `f(x+h)≈f(x)+Jh` chỉ tốt khi `h` đủ nhỏ và phần dư bậc cao có thể bỏ qua.
13. **Quên chuyển vị trong lan truyền gradient:** với gradient cột và Jacobian `m×n`, công thức là `∇_xL=Jᵀ∇_yL`.
14. **Dùng sai thứ tự biến đầu vào:** đổi thứ tự cột đầu vào sẽ làm thay đổi cách diễn giải Jacobian.

## 17. Tự kiểm tra

1. Với `f:ℝⁿ→ℝᵐ`, kích thước Jacobian là gì? Đáp án: `m×n`.
2. Phần tử hàng `i`, cột `j` là gì? `∂fᵢ/∂xⱼ`.
3. Hàng thứ `i` mô tả điều gì? Độ nhạy của đầu ra thứ `i` theo tất cả đầu vào.
4. Nếu `f:ℝ³→ℝ²`, Jacobian có kích thước nào? `2×3`.
5. Nếu `f(x,y)=(x²+y,xy)`, Jacobian là gì? `[[2x,1],[y,x]]`.
6. Phép tuyến tính hóa tại `x` được viết thế nào? `f(x+h)≈f(x)+J_f(x)h`.
7. Vi phân toàn phần có dạng ma trận nào? `df=J_f(x)dx`.
8. Quy tắc dây chuyền cho `g∘f` là gì? `J_(g∘f)(x)=J_g(f(x))J_f(x)`.
9. Đạo hàm theo hướng `v` được tính thế nào? `Df(x)[v]=J_f(x)v`.
10. Hạng Jacobian bị chặn trên bởi gì? `min(m,n)`.
11. Khi nào có thể xét định thức Jacobian? Khi `m=n`.
12. Điều kiện `det(J_f(x₀))≠0` cho kết luận gì nếu `f` khả vi liên tục gần `x₀`? Ánh xạ có nghịch đảo khả vi cục bộ quanh điểm tương ứng.
13. Jacobian của ánh xạ affine `f(x)=Ax+b` là gì? `A`.
14. Nếu `y=f(x)` và `L=L(y)`, với gradient cột, gradient đầu vào là gì? `∇_xL=J_f(x)ᵀ∇_yL`.
15. Sai phân hữu hạn trung tâm xấp xỉ cột thứ `j` như thế nào? `[f(x+heⱼ)-f(x-heⱼ)]/(2h)`.

Ma trận Jacobian gom đạo hàm riêng của mọi đầu ra theo mọi đầu vào thành một phép biến đổi tuyến tính cục bộ. Kích thước của nó là số đầu ra nhân số đầu vào; phép nhân Jacobian tuân theo quy tắc dây chuyền và cho phép tính độ nhạy của ánh xạ hợp thành. Khi sử dụng, hãy cố định thứ tự biến, kiểm tra kích thước, phân biệt Jacobian với gradient và nhớ rằng xấp xỉ tuyến tính chỉ mô tả hành vi gần điểm đang xét.
