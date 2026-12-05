# Phân rã LU và giải nhiều hệ với cùng ma trận

Trong module **Computer Science Mathematical Foundations**, phân rã ma trận giúp biến một bài toán tuyến tính thành các bước có cấu trúc, dễ giải và dễ tái sử dụng. **Phân rã LU** biểu diễn ma trận hệ số thành tích của một ma trận tam giác dưới và một ma trận tam giác trên. Sau khi phân rã một lần, ta có thể giải nhiều hệ có cùng ma trận hệ số nhưng khác vế phải chỉ bằng các phép thế tiến và thế lùi. Đây là cách làm hiệu quả trong mô phỏng, tối ưu hóa, xử lý dữ liệu và các bài toán khoa học cần giải nhiều hệ tuyến tính.

## 1. Bài toán hệ tuyến tính

Xét hệ tuyến tính:

```text
A x = b
```

Trong đó:

- `A∈ℝ^{n×n}` là ma trận hệ số.
- `x∈ℝⁿ` là vectơ ẩn cần tìm.
- `b∈ℝⁿ` là vectơ vế phải đã biết.

Nếu `A` khả nghịch, hệ có nghiệm duy nhất `x=A⁻¹b`. Tuy nhiên, trong tính toán số, ta thường không tính ma trận nghịch đảo một cách tường minh. Ta dùng các phép biến đổi và phân rã để giải hệ trực tiếp, thường chính xác hơn và ít tốn công hơn.

Trong nhiều ứng dụng, ma trận `A` được giữ nguyên nhưng vế phải thay đổi:

```text
A x₁ = b₁
A x₂ = b₂
...
A xₖ = bₖ
```

Ví dụ, một mô hình mạng có cùng cấu trúc liên kết nhưng nhiều nguồn tải khác nhau; hoặc một bài toán mô phỏng cần giải cùng toán tử với nhiều điều kiện biên. Nếu phân rã `A` riêng cho từng vế phải, ta lặp lại phần tính toán tốn kém. Phân rã LU cho phép tái sử dụng kết quả.

## 2. Ý tưởng của phân rã LU

Phân rã LU tìm hai ma trận:

- `L` (lower triangular): ma trận tam giác dưới, các phần tử phía trên đường chéo chính bằng `0`.
- `U` (upper triangular): ma trận tam giác trên, các phần tử phía dưới đường chéo chính bằng `0`.

Ta muốn viết:

```text
A = L U
```

Với quy ước Doolittle thường dùng, đường chéo của `L` gồm toàn số `1`. Khi đó các hệ số khử Gauss được lưu trong `L`, còn phần ma trận sau khử nằm trong `U`.

Ví dụ dạng tổng quát:

```text
L = [1    0    0 ]
    [l₂₁  1    0 ]
    [l₃₁  l₃₂  1 ]

U = [u₁₁  u₁₂  u₁₃]
    [0    u₂₂  u₂₃]
    [0    0    u₃₃]
```

Phân rã LU có thể được xem là cách lưu lại quá trình khử Gauss: các phần tử dùng để khử bên dưới pivot được lưu vào `L`, trong khi ma trận tam giác trên cuối cùng là `U`.

## 3. Từ khử Gauss đến hai hệ tam giác

Giả sử `A=LU`. Hệ ban đầu:

```text
A x = b
```

trở thành:

```text
L U x = b
```

Đặt biến trung gian `y=Ux`. Ta giải theo hai bước:

```text
L y = b       (thế tiến)
U x = y       (thế lùi)
```

Vì `L` tam giác dưới, ta lần lượt tìm các thành phần của `y` từ trên xuống. Vì `U` tam giác trên, ta lần lượt tìm các thành phần của `x` từ dưới lên.

Điểm quan trọng là `L` và `U` chỉ phụ thuộc vào `A`, không phụ thuộc vào `b`. Khi thay vế phải, ta giữ nguyên phân rã và chỉ giải lại hai hệ tam giác.

## 4. Thế tiến với ma trận tam giác dưới

Cho `L` là ma trận tam giác dưới khả nghịch. Hệ `Ly=b` được giải lần lượt:

```text
y₁ = b₁/l₁₁

yᵢ = (bᵢ - Σⱼ₌₁ⁱ⁻¹ lᵢⱼ yⱼ) / lᵢᵢ
```

Với phân rã Doolittle, `lᵢᵢ=1`, nên công thức đơn giản thành:

```text
yᵢ = bᵢ - Σⱼ₌₁ⁱ⁻¹ lᵢⱼ yⱼ
```

Ta tính `y₁` trước, rồi dùng nó để tính `y₂`, tiếp tục cho tới `yₙ`. Đây là **thế tiến** (forward substitution).

## 5. Thế lùi với ma trận tam giác trên

Sau khi tìm được `y`, ta giải `Ux=y` từ hàng cuối lên:

```text
xₙ = yₙ/uₙₙ

xᵢ = (yᵢ - Σⱼ₌ᵢ₊₁ⁿ uᵢⱼ xⱼ) / uᵢᵢ
```

Ta tìm `xₙ` trước, sau đó `xₙ₋₁`, rồi tiếp tục cho đến `x₁`. Đây là **thế lùi** (back substitution).

Cả thế tiến và thế lùi đều cần khoảng `O(n²)` phép toán với ma trận đặc kích thước `n×n`, thấp hơn bậc chi phí `O(n³)` của phân rã LU.

## 6. Ví dụ đầy đủ: phân rã LU một ma trận 3×3

Xét ma trận:

```text
A = [ 2   1   1 ]
    [ 4  -6   0 ]
    [-2   7   2 ]
```

Ta thực hiện khử Gauss không đổi hàng.

**Bước 1.** Pivot đầu tiên là `2`. Các hệ số khử:

```text
l₂₁ = 4/2 = 2
l₃₁ = -2/2 = -1
```

Khử các phần tử dưới pivot đầu tiên:

```text
R₂ ← R₂ - 2R₁ = [0, -8, -2]
R₃ ← R₃ + R₁  = [0,  8,  3]
```

**Bước 2.** Pivot thứ hai là `-8`. Hệ số khử:

```text
l₃₂ = 8/(-8) = -1
```

Khử phần tử còn lại dưới pivot:

```text
R₃ ← R₃ - (-1)R₂
   = R₃ + R₂
   = [0, 0, 1]
```

Ma trận tam giác trên thu được:

```text
U = [ 2   1   1 ]
    [ 0  -8  -2 ]
    [ 0   0   1 ]
```

Các hệ số khử được đưa vào ma trận `L`, với đường chéo bằng `1`:

```text
L = [ 1   0   0 ]
    [ 2   1   0 ]
    [-1  -1   1 ]
```

Vậy:

```text
A = L U
```

Kiểm tra phép nhân:

```text
L U = [ 2   1   1 ]
      [ 4  -6   0 ]
      [-2   7   2 ]
    = A
```

Phân rã được xác nhận đúng.

## 7. Giải hệ thứ nhất bằng phân rã đã có

Với ma trận `A` ở ví dụ trên, xét:

```text
A x₁ = b₁

b₁ = [ 5 ]
     [-2 ]
     [ 9 ]
```

Vì `A=LU`, trước tiên giải `Ly₁=b₁`:

```text
[ 1   0   0 ][y₁₁]   [ 5 ]
[ 2   1   0 ][y₁₂] = [-2 ]
[-1  -1   1 ][y₁₃]   [ 9 ]
```

Thế tiến:

```text
y₁₁ = 5
2y₁₁ + y₁₂ = -2  ⇒  y₁₂ = -12
-y₁₁ - y₁₂ + y₁₃ = 9  ⇒  y₁₃ = 2
```

Do đó:

```text
y₁ = [  5 ]
     [-12 ]
     [  2 ]
```

Tiếp theo giải `Ux₁=y₁`:

```text
  x₁₃ = 2
 -8x₁₂ - 2x₁₃ = -12  ⇒  x₁₂ = 1
 2x₁₁ + x₁₂ + x₁₃ = 5  ⇒  x₁₁ = 1
```

Nghiệm là:

```text
x₁ = [1]
     [1]
     [2]
```

Kiểm tra trực tiếp:

```text
A x₁ = [2·1 + 1·1 + 1·2]   [ 5 ]
       [4·1 - 6·1 + 0·2] = [-2 ]
       [-2·1 + 7·1 + 2·2] [ 9 ]
```

Kết quả bằng `b₁`.

## 8. Giải nhiều hệ với cùng ma trận

Giả sử ta cần giải `k` hệ có cùng ma trận `A`:

```text
A x₁ = b₁
A x₂ = b₂
...
A xₖ = bₖ
```

Đặt các vectơ vế phải thành các cột của ma trận `B`, và các nghiệm thành các cột của ma trận `X`:

```text
B = [b₁ b₂ ... bₖ]
X = [x₁ x₂ ... xₖ]
```

Khi đó tất cả hệ được viết gọn:

```text
A X = B
```

Phân rã `A=LU` một lần:

```text
L U X = B
```

Đặt `Y=UX`. Ta giải hai hệ ma trận tam giác:

```text
L Y = B
U X = Y
```

Mỗi cột của `Y` là nghiệm của một hệ thế tiến với vế phải tương ứng; mỗi cột của `X` là nghiệm sau thế lùi. Các hệ có thể được xử lý đồng thời theo nhiều cột.

Đây là lợi ích chính của phân rã LU: chi phí phân rã chỉ trả một lần, sau đó mỗi vế phải mới chỉ cần hai phép giải tam giác.

## 9. Ví dụ hai vế phải dùng chung L và U

Tiếp tục dùng:

```text
L = [ 1   0   0 ]
    [ 2   1   0 ]
    [-1  -1   1 ]

U = [ 2   1   1 ]
    [ 0  -8  -2 ]
    [ 0   0   1 ]
```

Ta đã giải vế phải thứ nhất `b₁=(5,-2,9)ᵀ` và thu được `x₁=(1,1,2)ᵀ`. Bây giờ xét vế phải thứ hai:

```text
b₂ = [1]
     [0]
     [3]
```

**Thế tiến:** giải `Ly₂=b₂`:

```text
y₂₁ = 1
2y₂₁ + y₂₂ = 0  ⇒  y₂₂ = -2
-y₂₁ - y₂₂ + y₂₃ = 3  ⇒  y₂₃ = 2
```

Do đó:

```text
y₂ = [ 1]
     [-2]
     [ 2]
```

**Thế lùi:** giải `Ux₂=y₂`:

```text
x₂₃ = 2
-8x₂₂ - 2·2 = -2  ⇒  x₂₂ = -1/4
2x₂₁ + (-1/4) + 2 = 1  ⇒  x₂₁ = -3/8
```

Vậy:

```text
x₂ = [-3/8]
     [-1/4]
     [  2 ]
```

Kiểm tra:

```text
A x₂ = [1]
       [0]
       [3] = b₂
```

Ta đã giải hệ thứ hai mà không phân rã lại `A`.

## 10. Viết nhiều vế phải thành một phép giải ma trận

Với hai vế phải ở trên, đặt:

```text
B = [ 5   1 ]
    [-2   0 ]
    [ 9   3 ]
```

Thế tiến cho toàn bộ ma trận:

```text
L Y = B

Y = [  5    1 ]
    [-12   -2 ]
    [  2    2 ]
```

Thế lùi:

```text
U X = Y

X = [ 1   -3/8 ]
    [ 1   -1/4 ]
    [ 2     2  ]
```

Mỗi cột của `X` là nghiệm ứng với cột tương ứng của `B`. Việc viết dưới dạng ma trận làm rõ rằng cùng một phân rã `L,U` được dùng cho tất cả vế phải.

## 11. Phân rã LU có đổi hàng: PA = LU

Không phải lúc nào khử Gauss cũng có thể tiếp tục mà không đổi hàng. Nếu pivot hiện tại bằng `0`, phép chia để tính hệ số khử không xác định, dù ma trận ban đầu vẫn có thể khả nghịch.

Ví dụ:

```text
A = [0  2  1]
    [1  1  0]
    [2  0  1]
```

Pivot đầu tiên bằng `0`, nhưng ma trận không suy biến. Ta cần đổi hàng để đưa một phần tử khác `0` lên vị trí pivot.

Với **partial pivoting** (chọn pivot từng phần), ở mỗi cột ta chọn phần tử có trị tuyệt đối lớn nhất trong phần cột chưa khử, rồi đổi hàng tương ứng lên vị trí pivot. Phân rã thường được viết:

```text
P A = L U
```

Trong đó `P` là ma trận hoán vị biểu diễn các phép đổi hàng. Khi giải hệ gốc `Ax=b`, ta phải áp dụng cùng hoán vị lên vế phải:

```text
P A x = P b
L U x = P b
```

Vì vậy quy trình trở thành:

```text
L y = P b
U x = y
```

Không được quên hoán vị `P` khi giải; dùng `b` thay cho `Pb` sẽ giải một hệ khác.

### 11.1. Ví dụ phân rã có pivot

Với ma trận `A` ở trên, đổi hàng thứ nhất và hàng thứ ba:

```text
P A = [2  0  1]
      [1  1  0]
      [0  2  1]
```

Một phân rã tương ứng là:

```text
L = [1    0  0]
    [1/2  1  0]
    [0    2  1]

U = [2  0   1 ]
    [0  1  -1/2]
    [0  0   2 ]
```

Ta có `PA=LU`. Khi giải hệ, vế phải cũng được hoán vị theo `P` trước khi thế tiến.

## 12. Các cách quy ước phân rã

Phân rã LU không chỉ có một quy ước đặt đường chéo:

| Quy ước | Dạng thường gặp |
|---|---|
| Doolittle | `A=LU`, đường chéo `L` bằng `1` |
| Crout | `A=LU`, đường chéo `U` bằng `1` |

Các quy ước phân bổ hệ số giữa `L` và `U` khác nhau nhưng vẫn biểu diễn cùng ý tưởng. Khi đọc kết quả từ phần mềm hoặc tài liệu, cần kiểm tra quy ước đang dùng.

Trong thực hành, nhiều thư viện dùng phân rã có hoán vị hàng. Giao diện có thể trả về `P,L,U`, hoặc trả về một mảng lưu gộp các phần tử của `L` và `U` cùng vector hoán vị.

## 13. Điều kiện tồn tại và pivot

Phân rã không đổi hàng `A=LU` với `L` có đường chéo đơn vị tồn tại theo quy trình khử Gauss nếu các pivot cần chia đều khác `0`. Một điều kiện đủ quen thuộc là mọi định thức con chính đầu tiên của `A` đều khác `0`.

Ma trận khả nghịch chưa chắc có phân rã LU không đổi hàng theo đúng thứ tự ban đầu. Ví dụ ma trận có pivot đầu tiên bằng `0` có thể vẫn khả nghịch; đổi hàng giúp xử lý trường hợp đó.

Với partial pivoting, ta tìm phân rã `PA=LU` cho ma trận khả nghịch trong số học chính xác, với các pivot khác `0`. Nếu ma trận suy biến hoặc gần suy biến, thuật toán có thể phát hiện pivot bằng `0` hoặc rất nhỏ; khi đó cần xem xét hạng, tính tương thích của hệ và độ ổn định số.

## 14. Chi phí tính toán và lợi ích tái sử dụng

Với ma trận đặc `n×n`, chi phí bậc lớn của phân rã LU là `O(n³)`. Cụ thể, một phép phân rã Doolittle không pivot có chi phí xấp xỉ `2n³/3` phép toán số học ở bậc dẫn đầu.

Mỗi lần giải một hệ tam giác với một vế phải cần `O(n²)` phép toán. Với `k` vế phải, chi phí giải hai hệ tam giác có bậc `O(n²k)`.

Do đó:

| Cách làm | Chi phí bậc lớn |
|---|---:|
| Phân rã lại cho từng vế phải | `O(kn³)` |
| Phân rã một lần, giải `k` vế phải | `O(n³ + kn²)` |

Khi `k` lớn, phần tiết kiệm rất đáng kể. Lợi ích tăng lên khi cùng một ma trận được dùng qua nhiều bước thời gian hoặc nhiều kịch bản mô phỏng.

Phân rã LU cũng tránh việc tạo tường minh `A⁻¹`. Để tính `A⁻¹` về mặt số học, ta có thể giải `AX=I`, tức vẫn dùng một phân rã và nhiều vế phải là các cột của ma trận đơn vị.

## 15. Mã giả phân rã LU với partial pivoting

Mã giả sau minh họa Doolittle với pivot từng phần. `U` bắt đầu là bản sao của `A`, `L` bắt đầu là ma trận đơn vị và `P` lưu hoán vị hàng.

```text
LU_PartialPivot(A):
    U = copy(A)
    L = identity(n)
    P = identity(n)

    for k = 1 .. n:
        p = argmax(i = k .. n) |U[i,k]|

        if U[p,k] is numerically zero:
            report singular or rank-deficient matrix

        swap rows k and p in U
        swap rows k and p in P
        swap L[k,1..k-1] with L[p,1..k-1]

        for i = k+1 .. n:
            L[i,k] = U[i,k] / U[k,k]
            U[i,k..n] = U[i,k..n] - L[i,k] * U[k,k..n]

    return P, L, U
```

Khi đổi hàng ở bước `k`, cần đổi cả các hệ số đã lưu trong những cột trước của `L` (từ `1` đến `k−1`). Nếu chỉ đổi hàng trong `U` mà quên phần đã tính của `L`, đẳng thức `PA=LU` sẽ không còn đúng.

Ngưỡng kiểm tra pivot trong tính toán dấu phẩy động cần được chọn theo thang đo dữ liệu và độ chính xác máy; so sánh với đúng số `0` có thể không đủ để phát hiện pivot quá nhỏ.

## 16. Mã giả giải nhiều vế phải

Sau khi đã có `P,L,U`, ta giải `AX=B` bằng:

```text
SolveWithLU(P, L, U, B):
    PB = P * B
    Y = forward_substitution(L, PB)
    X = backward_substitution(U, Y)
    return X
```

Trong đó `B` có thể là một vectơ hoặc ma trận nhiều cột. Nếu là ma trận, các phép thế được thực hiện trên từng cột hoặc theo phép toán ma trận khối.

Không cần nhân tường minh `L⁻¹` hoặc `U⁻¹`. Thế tiến và thế lùi là cách tính hiệu quả để giải các hệ tam giác.

## 17. Độ ổn định số và điều kiện bài toán

Partial pivoting thường cải thiện độ ổn định so với khử Gauss không đổi hàng vì tránh chia cho pivot quá nhỏ khi còn lựa chọn pivot lớn hơn trong cột. Tuy nhiên, nó không bảo đảm mọi bài toán đều cho nghiệm chính xác tuyệt đối.

Cần phân biệt hai vấn đề:

- **Điều kiện của bài toán:** ma trận `A` có nhạy với nhiễu trong dữ liệu hay không. Ma trận có số điều kiện lớn có thể khiến sai số nhỏ ở đầu vào tạo ra thay đổi lớn ở nghiệm.
- **Độ ổn định của thuật toán:** cách tính LU có khuếch đại sai số làm tròn nhiều hay không. Pivoting là kỹ thuật giúp kiểm soát rủi ro này.

Một phân rã được tính ổn định không thể loại bỏ tính kém điều kiện vốn có của bài toán. Trong ứng dụng, nên kiểm tra phần dư:

```text
r = b - A x
```

và có thể dùng phần dư tương đối:

```text
||b-Ax|| / (||A||·||x|| + ||b||)
```

Phần dư nhỏ cho biết nghiệm gần thỏa hệ đã nhập, nhưng nếu `A` kém điều kiện thì nghiệm vẫn có thể nhạy với dữ liệu ban đầu.

## 18. Ma trận thưa và fill-in

Trong một số ứng dụng như mô phỏng lưới, mạng hoặc phương pháp phần tử hữu hạn, ma trận `A` có nhiều phần tử bằng `0`. Đây là ma trận **thưa** (sparse matrix).

Phân rã LU có thể tạo ra các phần tử khác `0` ở vị trí ban đầu bằng `0`; hiện tượng này gọi là **fill-in**. Fill-in làm tăng bộ nhớ và chi phí tính toán.

Với ma trận thưa, thuật toán thường dùng thứ tự hoán vị hàng/cột để giảm fill-in, ví dụ các chiến lược minimum degree hoặc nested dissection. Các phương pháp này bổ sung mục tiêu tối ưu cấu trúc thưa bên cạnh việc chọn pivot số học.

## 19. Khi nào nên dùng phân rã LU?

Phân rã LU phù hợp khi:

- Cần giải nhiều hệ với cùng ma trận hệ số `A` nhưng nhiều vế phải.
- Ma trận là ma trận vuông và có thể phân rã với pivot phù hợp.
- Cần giải hệ lặp đi lặp lại trong mô phỏng hoặc tối ưu hóa.
- Muốn tránh tính nghịch đảo tường minh.
- Cần một cấu trúc trung gian để giải nhiều vế phải hoặc tính định thức.

LU không phải lựa chọn duy nhất cho mọi hệ. Với ma trận đối xứng xác định dương, phân rã Cholesky thường tiết kiệm hơn. Với ma trận rất lớn và thưa, phương pháp lặp có thể phù hợp hơn. Nếu ma trận suy biến hoặc gần suy biến, phân rã QR hoặc SVD có thể hữu ích hơn cho phân tích hạng và bài toán bình phương tối thiểu.

## 20. Các đại lượng có thể suy ra từ LU

Với phân rã `PA=LU`, `P` là ma trận hoán vị, `L` tam giác dưới có đường chéo đơn vị và `U` tam giác trên. Vì `det(L)=1` và `det(P)=±1`:

```text
det(P) det(A) = det(L) det(U)
det(A) = det(P) det(U)
```

Do đó định thức của `A` có thể tính từ tích các phần tử đường chéo của `U`, kết hợp dấu hoán vị. Trong số học dấu phẩy động, không nên nhân trực tiếp nhiều số nhỏ/lớn nếu mục tiêu là tránh tràn hoặc hụt số; có thể dùng log trị tuyệt đối và theo dõi dấu.

LU cũng giúp giải nhiều hệ, kiểm tra tính khả nghịch qua các pivot, và tính một số đại lượng liên quan đến ma trận mà không cần lặp lại khử Gauss từ đầu.

## 21. Những lỗi thường gặp

1. **Nhầm thứ tự tích:** với quy ước `PA=LU`, hệ được biến đổi thành `LUx=Pb`.
2. **Quên hoán vị vế phải:** phải giải `Ly=Pb`, không phải `Ly=b`, khi `P` khác ma trận đơn vị.
3. **Phân rã lại cho mỗi vế phải:** nếu `A` không đổi, hãy tái sử dụng `L,U`.
4. **Tính nghịch đảo tường minh để giải hệ:** thường nên dùng phân rã và thế tam giác.
5. **Nhầm thế tiến với thế lùi:** ma trận tam giác dưới giải từ trên xuống; ma trận tam giác trên giải từ dưới lên.
6. **Quên đường chéo:** công thức thế phải chia cho `lᵢᵢ` hoặc `uᵢᵢ`; phân rã Doolittle có `lᵢᵢ=1`.
7. **Cho rằng mọi ma trận khả nghịch đều có LU không đổi hàng theo thứ tự ban đầu:** pivot bằng `0` có thể buộc phải đổi hàng.
8. **Đổi hàng trong `U` nhưng không đổi phần đã tính của `L`:** khi pivoting, phải hoán đổi các cột trước của `L` tương ứng.
9. **Coi pivot rất nhỏ là an toàn:** phép chia cho pivot nhỏ có thể khuếch đại sai số làm tròn.
10. **Đánh đồng ổn định thuật toán với điều kiện bài toán:** pivoting không sửa được ma trận vốn kém điều kiện.
11. **Nghĩ LU luôn rẻ cho mọi ma trận thưa:** fill-in có thể làm phân rã trở nên tốn kém.
12. **Coi phần dư nhỏ là bảo đảm nghiệm chính xác:** độ nhạy của bài toán còn phụ thuộc số điều kiện của `A`.
13. **Nhầm `A=LU` với `PA=LU`:** phải ghi rõ có hoán vị hay không.

## 22. Quy trình giải nhiều hệ có cùng ma trận

1. Xác định ma trận hệ số `A` có thực sự giống nhau giữa các hệ hay không.
2. Kiểm tra kích thước và cấu trúc của `A`; chọn LU có pivoting nếu cần.
3. Tính một lần `P,L,U` sao cho `PA=LU`.
4. Với mỗi vế phải mới `bⱼ`, tính `Pbⱼ` bằng cùng hoán vị.
5. Giải `Lyⱼ=Pbⱼ` bằng thế tiến.
6. Giải `Uxⱼ=yⱼ` bằng thế lùi.
7. Nếu có nhiều vế phải, ghép chúng thành ma trận `B` và giải `LY=PB`, `UX=Y`.
8. Kiểm tra phần dư `bⱼ-Axⱼ` cho từng nghiệm.
9. Tái sử dụng `P,L,U` cho mọi vế phải tiếp theo khi `A` không đổi.
10. Nếu `A` thay đổi, đánh giá lại việc phân rã; không dùng kết quả LU cũ cho ma trận mới.

## 23. Tự kiểm tra

1. Phân rã LU viết ma trận `A` thành dạng nào? Đáp án: `A=LU`, hoặc `PA=LU` khi có hoán vị hàng.
2. `L` và `U` có cấu trúc gì? `L` tam giác dưới, `U` tam giác trên.
3. Trong quy ước Doolittle, đường chéo của `L` bằng gì? Bằng `1`.
4. Nếu `A=LU`, hệ `Ax=b` được giải qua hai hệ nào? `Ly=b` rồi `Ux=y`.
5. Thế tiến thực hiện theo chiều nào? Từ hàng đầu xuống hàng cuối.
6. Thế lùi thực hiện theo chiều nào? Từ hàng cuối lên hàng đầu.
7. Nếu `PA=LU`, vế phải cần biến đổi thành gì? `Pb`.
8. Vì sao có thể tái sử dụng LU cho nhiều hệ? Vì `L,U` phụ thuộc vào `A`, không phụ thuộc vào vế phải.
9. Hệ nhiều vế phải viết gọn thế nào? `AX=B`.
10. Sau phân rã, hệ ma trận được giải qua hai bước nào? `LY=PB`, rồi `UX=Y`.
11. Chi phí phân rã LU cho ma trận đặc là bậc nào? `O(n³)`.
12. Chi phí giải với một vế phải sau khi có LU là bậc nào? `O(n²)`.
13. Vì sao cần pivoting? Để tránh pivot bằng `0` hoặc quá nhỏ và cải thiện độ ổn định số.
14. Partial pivoting chọn pivot ra sao? Chọn phần tử có trị tuyệt đối lớn nhất trong phần cột chưa khử.
15. Vì sao phải đổi phần đã tính của `L` khi hoán vị hàng? Để giữ đúng đẳng thức `PA=LU`.
16. Phân rã LU có giải quyết được mọi vấn đề kém điều kiện không? Không; pivoting hỗ trợ ổn định thuật toán nhưng không loại bỏ độ nhạy vốn có của bài toán.

Phân rã LU biến một hệ tuyến tính thành hai hệ tam giác có thể giải bằng thế tiến và thế lùi. Khi cần nhiều nghiệm cho cùng ma trận hệ số, hãy phân rã một lần rồi gom các vế phải thành ma trận `B`; giải `LY=PB` và `UX=Y` để nhận tất cả nghiệm. Việc tái sử dụng phân rã giảm đáng kể chi phí, còn pivoting, kiểm tra phần dư và đánh giá điều kiện ma trận giúp kiểm soát độ tin cậy của kết quả số.
