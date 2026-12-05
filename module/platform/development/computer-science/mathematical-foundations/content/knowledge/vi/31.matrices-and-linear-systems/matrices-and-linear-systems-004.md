# Hợp thành ánh xạ và phép nhân ma trận

Trong module **Computer Science Mathematical Foundations**, ma trận biểu diễn các phép biến đổi tuyến tính trên vectơ, còn hợp thành ánh xạ mô tả việc thực hiện nhiều phép biến đổi theo thứ tự. Phép nhân ma trận được xây dựng để biểu diễn chính xác thao tác hợp thành đó. Khi nắm được mối liên hệ này, ta có thể chuyển một chuỗi thao tác hình học, phép biến đổi dữ liệu hoặc bước tính toán thành một phép nhân ma trận duy nhất, đồng thời kiểm tra đúng thứ tự, kích thước và tính chất của phép biến đổi.

## 1. Ánh xạ và hợp thành ánh xạ

Một ánh xạ (hàm) `f: A → B` gán cho mỗi phần tử `a∈A` đúng một phần tử `f(a)∈B`. Tập `A` là miền xác định, còn `B` là đối miền. Ảnh của `f` là tập các giá trị thực sự được ánh xạ tới trong `B`.

Cho hai ánh xạ:

```text
f: A → B
g: B → C
```

Ta có thể thực hiện `f` trước để đưa một phần tử từ `A` sang `B`, sau đó thực hiện `g` để đưa kết quả từ `B` sang `C`. Ánh xạ kết hợp được gọi là **hợp thành**:

```text
g ∘ f: A → C
(g ∘ f)(a) = g(f(a))
```

Ký hiệu `g∘f` được đọc là “g hợp thành f”. Thứ tự viết từ trái sang phải có thể gây nhầm: khi tính giá trị, ta áp dụng ánh xạ bên phải trước, tức `f` trước rồi `g`.

### 1.1. Ví dụ với hàm số

Cho:

```text
f(x) = 2x + 1
g(y) = y²
```

Khi đó:

```text
(g ∘ f)(x) = g(2x+1) = (2x+1)²
```

Ngược lại:

```text
(f ∘ g)(x) = f(x²) = 2x²+1
```

Hai kết quả khác nhau. Vì vậy hợp thành ánh xạ nói chung **không có tính giao hoán**:

```text
g ∘ f ≠ f ∘ g
```

Điều kiện để hợp thành có nghĩa là đối miền của ánh xạ thực hiện trước phải tương thích với miền xác định của ánh xạ tiếp theo. Không thể tùy ý đảo thứ tự nếu các kiểu đầu vào và đầu ra không khớp.

## 2. Hợp thành có tính kết hợp

Cho ba ánh xạ có miền và đối miền tương thích:

```text
f: A → B
g: B → C
h: C → D
```

Với mọi `a∈A`:

```text
((h ∘ g) ∘ f)(a)
= (h ∘ g)(f(a))
= h(g(f(a)))
```

và:

```text
(h ∘ (g ∘ f))(a)
= h((g ∘ f)(a))
= h(g(f(a)))
```

Do hai biểu thức cho cùng kết quả với mọi `a`, ta có:

```text
(h ∘ g) ∘ f = h ∘ (g ∘ f)
```

Hợp thành ánh xạ có tính **kết hợp**. Ta có thể bỏ bớt dấu ngoặc khi hợp thành một dãy ánh xạ, nhưng vẫn phải giữ đúng thứ tự các ánh xạ.

## 3. Ánh xạ đồng nhất

Với một tập `A`, ánh xạ đồng nhất `id_A: A→A` được định nghĩa:

```text
id_A(a) = a
```

Ánh xạ đồng nhất giữ nguyên mọi phần tử. Với `f:A→B`, ta có:

```text
f ∘ id_A = f
id_B ∘ f = f
```

Đồng nhất đóng vai trò phần tử đơn vị của phép hợp thành. Nó tương ứng với ma trận đơn vị khi biểu diễn các ánh xạ tuyến tính bằng ma trận.

## 4. Ánh xạ tuyến tính

Phép nhân ma trận biểu diễn hợp thành một cách trực tiếp khi các ánh xạ là **tuyến tính**.

Cho hai không gian vectơ `V,W` trên cùng trường hệ số `F`. Ánh xạ `T:V→W` là tuyến tính nếu với mọi `u,v∈V` và `a,b∈F`:

```text
T(au+bv) = aT(u)+bT(v)
```

Điều này tương đương với hai điều kiện:

```text
T(u+v) = T(u)+T(v)
T(av) = aT(v)
```

Ánh xạ tuyến tính bảo toàn phép cộng vectơ và phép nhân vô hướng. Đặc biệt, nó luôn biến vectơ không thành vectơ không:

```text
T(0_V) = 0_W
```

Ví dụ trong `ℝ²`, phép biến đổi:

```text
T(x,y) = (2x+y, 3y)
```

là tuyến tính vì mỗi tọa độ đầu ra là tổ hợp tuyến tính của tọa độ đầu vào.

Ngược lại, `F(x,y)=(x+1,y)` không tuyến tính vì `F(0,0)=(1,0)≠(0,0)`.

## 5. Biểu diễn ánh xạ tuyến tính bằng ma trận

Trong không gian `ℝⁿ`, một vectơ được viết dưới dạng cột. Mọi ánh xạ tuyến tính `T:ℝⁿ→ℝᵐ` đều có thể biểu diễn bởi một ma trận `A∈ℝ^{m×n}` sao cho:

```text
T(x) = Ax
```

Nếu:

```text
A = [a₁₁ ... a₁ₙ]
    [...      ...]
    [aₘ₁ ... aₘₙ]
```

và `x=(x₁,...,xₙ)ᵀ`, thì tọa độ thứ `i` của `T(x)` là:

```text
(Ax)ᵢ = Σⱼ₌₁ⁿ aᵢⱼ xⱼ
```

Mỗi cột của `A` là ảnh của một vectơ cơ sở chuẩn. Nếu `eⱼ` là vectơ có tọa độ `1` tại vị trí `j` và `0` ở các vị trí khác, thì:

```text
A = [T(e₁) T(e₂) ... T(eₙ)]
```

Vì một ánh xạ tuyến tính được xác định hoàn toàn bởi ảnh của các vectơ cơ sở, các cột của ma trận chứa đủ thông tin để tính ảnh của mọi vectơ.

### 5.1. Ví dụ

Cho:

```text
T(x,y) = (2x+y, x-3y)
```

Ta có:

```text
T(1,0) = (2,1)
T(0,1) = (1,-3)
```

Do đó ma trận biểu diễn `T` theo cơ sở chuẩn là:

```text
A = [ 2   1 ]
    [ 1  -3 ]
```

Với `x=(4,2)ᵀ`:

```text
Ax = [ 2   1 ] [4] = [10]
     [ 1  -3 ] [2]   [-2]
```

và đúng với công thức trực tiếp:

```text
T(4,2) = (2·4+2, 4-3·2) = (10,-2)
```

## 6. Phép nhân ma trận

Cho ma trận `A` kích thước `m×n` và ma trận `B` kích thước `n×p`. Tích `AB` được xác định và có kích thước `m×p`.

Phần kích thước ở giữa phải khớp:

```text
(m×n)(n×p) = (m×p)
```

Phần tử ở hàng `i`, cột `j` của tích `C=AB` được tính bằng tích vô hướng giữa hàng `i` của `A` và cột `j` của `B`:

```text
cᵢⱼ = Σₖ₌₁ⁿ aᵢₖ bₖⱼ
```

Ta nhân từng cặp phần tử cùng vị trí trong hàng và cột, rồi cộng các tích lại.

### 6.1. Ví dụ nhân ma trận

Cho:

```text
A = [1  2]
    [3  4]

B = [2  0]
    [1  5]
```

Khi đó:

```text
AB = [1·2+2·1   1·0+2·5]
     [3·2+4·1   3·0+4·5]

   = [4  10]
     [10 20]
```

Ví dụ, phần tử ở hàng `2`, cột `1` là `3·2+4·1=10`.

### 6.2. Nhân ma trận chữ nhật

Cho `A` kích thước `2×3` và `B` kích thước `3×2`:

```text
A = [1  0  2]
    [−1 3  1]

B = [3  1]
    [2  1]
    [1  0]
```

Ta có:

```text
AB = [1·3+0·2+2·1   1·1+0·1+2·0]
     [−1·3+3·2+1·1  −1·1+3·1+1·0]

   = [5  1]
     [4  2]
```

Kết quả có kích thước `2×2`. Ma trận `BA` cũng xác định và có kích thước `3×3`; nói chung `AB` và `BA` thậm chí có kích thước khác nhau.

## 7. Vì sao phép nhân ma trận biểu diễn hợp thành?

Đây là mối liên hệ quan trọng nhất của bài học.

Giả sử có ba không gian vectơ hữu hạn chiều:

```text
U = ℝⁿ
V = ℝᵐ
W = ℝᵖ
```

Cho hai ánh xạ tuyến tính:

```text
T: U → V
S: V → W
```

Chọn quy ước vectơ cột và cơ sở cố định. Gọi:

- `A∈ℝ^{m×n}` là ma trận biểu diễn `T`.
- `B∈ℝ^{p×m}` là ma trận biểu diễn `S`.

Khi áp dụng `T` trước, ta có:

```text
[T(x)] = Ax
```

Sau đó áp dụng `S`:

```text
[S(T(x))] = B(Ax)
               = (BA)x
```

Vì vậy ma trận biểu diễn ánh xạ hợp thành `S∘T` là:

```text
[S ∘ T] = BA
```

**Thứ tự cần nhớ:** `T` thực hiện trước, `S` thực hiện sau, nên ma trận của `S` nằm bên trái ma trận của `T`.

### 7.1. Sơ đồ thứ tự

```text
x ∈ U  --T / A-->  T(x) ∈ V  --S / B-->  S(T(x)) ∈ W

Toàn bộ phép biến đổi: x ↦ BAx
```

Ma trận bên phải tác động lên vectơ trước. Đây là lý do thứ tự tích ma trận có vẻ ngược với thứ tự đọc tên các ánh xạ trong `S∘T`.

## 8. Ví dụ hợp thành hai phép biến đổi trong ℝ²

Xét phép biến đổi thứ nhất:

```text
T(x,y) = (x+2y, y)
A = [1  2]
    [0  1]
```

Tiếp theo là phép hoán đổi hai tọa độ:

```text
S(u,v) = (v,u)
B = [0  1]
    [1  0]
```

Ta thực hiện `T` trước rồi `S`. Ma trận hợp thành là:

```text
BA = [0  1] [1  2] = [0  1]
     [1  0] [0  1]   [1  2]
```

Do đó:

```text
(S ∘ T)(x,y) = (y, x+2y)
```

Kiểm tra với `(x,y)=(1,3)`:

```text
T(1,3) = (7,3)
S(7,3) = (3,7)
BA [1,3]ᵀ = [3,7]ᵀ
```

Kết quả khớp giữa cách tính tuần tự và cách dùng tích ma trận.

## 9. Thứ tự nhân làm thay đổi kết quả

Với hai ma trận vuông cùng kích thước, cả `AB` và `BA` đều có thể xác định, nhưng thường không bằng nhau.

Trong ví dụ trên:

```text
BA = [0  1]
     [1  2]

AB = [2  1]
     [1  0]
```

Vì `AB≠BA`, hai thứ tự biến đổi khác nhau. Một phép hoán đổi tọa độ trước khi trượt/shear không tương đương với trượt trước rồi mới hoán đổi.

Phép nhân ma trận **không giao hoán** nói chung:

```text
AB ≠ BA
```

Thậm chí một trong hai tích có thể không xác định nếu kích thước không tương thích.

## 10. Ma trận đơn vị và ánh xạ đồng nhất

Ma trận đơn vị `Iₙ` kích thước `n×n` có `1` trên đường chéo chính và `0` ở các vị trí khác:

```text
Iₙ = [1 0 ... 0]
     [0 1 ... 0]
     [...     ...]
     [0 0 ... 1]
```

Với mọi ma trận `A` có kích thước tương thích:

```text
Iₘ A = A
A Iₙ = A
```

Ma trận đơn vị biểu diễn ánh xạ đồng nhất trên không gian tọa độ. Vì vậy nó là phần tử đơn vị của phép nhân ma trận vuông cùng kích thước.

## 11. Tính kết hợp của phép nhân ma trận

Với các kích thước tương thích:

```text
(AB)C = A(BC)
```

Điều này tương ứng với tính kết hợp của hợp thành ánh xạ. Nếu `A`, `B`, `C` biểu diễn các ánh xạ tuyến tính theo thứ tự áp dụng, cả hai cách đặt ngoặc đều mô tả cùng một chuỗi biến đổi.

Ta có thể hiểu bằng công thức phần tử. Nếu `A` kích thước `m×n`, `B` kích thước `n×p`, `C` kích thước `p×q`, thì phần tử `(i,j)` của `(AB)C` là:

```text
Σₖ₌₁ᵖ (Σₗ₌₁ⁿ aᵢₗ bₗₖ)cₖⱼ
= Σₗ₌₁ⁿ Σₖ₌₁ᵖ aᵢₗ bₗₖ cₖⱼ
```

Đổi thứ tự nhóm tổng hữu hạn, ta thu được phần tử `(i,j)` của `A(BC)`. Do đó hai tích bằng nhau.

Tính kết hợp cho phép tính một chuỗi phép biến đổi theo nhóm thuận tiện, nhưng không cho phép đổi thứ tự các ma trận.

## 12. Các tính chất đại số khác

Với các ma trận có kích thước phù hợp:

**Tính phân phối:**

```text
A(B+C) = AB + AC
(A+B)C = AC + BC
```

**Tính tương thích với nhân vô hướng:**

```text
c(AB) = (cA)B = A(cB)
```

**Tính kết hợp với vectơ:**

```text
A(Bx) = (AB)x
```

Đẳng thức cuối cho thấy ta có thể lần lượt áp dụng hai ma trận lên vectơ hoặc nhân hai ma trận trước rồi áp dụng tích lên vectơ; kết quả giống nhau.

Phép nhân ma trận không có tính triệt tiêu trong mọi trường hợp: từ `AB=AC` không phải lúc nào cũng suy ra `B=C`, vì `A` có thể không khả nghịch hoặc có hạng không đầy đủ.

## 13. Hợp thành giữ tính tuyến tính

Nếu `T:U→V` và `S:V→W` đều tuyến tính, thì `S∘T:U→W` cũng tuyến tính.

Với `u,v∈U` và `a,b∈F`:

```text
(S∘T)(au+bv)
= S(T(au+bv))
= S(aT(u)+bT(v))
= aS(T(u))+bS(T(v))
= a(S∘T)(u)+b(S∘T)(v)
```

Vì vậy hợp thành của các ánh xạ tuyến tính vẫn có thể biểu diễn bằng một ma trận. Đây là cơ sở để ghép nhiều lớp biến đổi tuyến tính trong đồ họa, xử lý tín hiệu và mô hình học máy.

## 14. Cơ sở và ma trận biểu diễn

Ma trận của một ánh xạ tuyến tính phụ thuộc vào cơ sở được chọn ở miền và đối miền. Nếu đổi cơ sở, ma trận tọa độ có thể thay đổi dù ánh xạ hình học vẫn là cùng một ánh xạ.

Cho `T:U→V`, cơ sở của `U` là `𝓑=(u₁,...,uₙ)` và cơ sở của `V` là `𝓒=(v₁,...,vₘ)`. Ma trận biểu diễn `[T]_{𝓒←𝓑}` có cột thứ `j` là tọa độ của `T(uⱼ)` theo cơ sở `𝓒`.

```text
[T(x)]_𝓒 = [T]_{𝓒←𝓑} [x]_𝓑
```

Với `T:U→V` và `S:V→W`, nếu dùng cùng cơ sở `𝓒` ở không gian trung gian `V`, ta có:

```text
[S∘T]_{𝓓←𝓑}
= [S]_{𝓓←𝓒} [T]_{𝓒←𝓑}
```

Cơ sở trung gian phải tương thích: ma trận của `T` tạo tọa độ theo `𝓒`, đúng với cơ sở đầu vào mà ma trận của `S` đang sử dụng.

## 15. Ma trận nghịch đảo và ánh xạ ngược

Một ánh xạ `T:V→V` có ánh xạ ngược `T⁻¹` nếu `T` là song ánh. Khi đó:

```text
T⁻¹ ∘ T = id_V
T ∘ T⁻¹ = id_V
```

Với ma trận vuông `A`, nếu tồn tại `A⁻¹` sao cho:

```text
A⁻¹A = AA⁻¹ = I
```

thì `A` khả nghịch và biểu diễn một ánh xạ tuyến tính khả nghịch trong cơ sở đang xét.

Nếu `A` và `B` khả nghịch, tích `AB` cũng khả nghịch và:

```text
(AB)⁻¹ = B⁻¹A⁻¹
```

Thứ tự nghịch đảo bị đảo ngược. Điều này phù hợp với việc muốn hoàn tác một chuỗi biến đổi, ta phải đảo ngược từng bước theo thứ tự ngược lại.

Không phải ma trận vuông nào cũng khả nghịch. Nếu các cột phụ thuộc tuyến tính, ma trận không thể có nghịch đảo hai phía.

## 16. Chuỗi nhiều phép biến đổi

Giả sử một vectơ đi qua ba phép biến đổi tuyến tính:

```text
T₁: U₀ → U₁, ma trận A₁
T₂: U₁ → U₂, ma trận A₂
T₃: U₂ → U₃, ma trận A₃
```

Khi áp dụng `T₁` trước, sau đó `T₂`, rồi `T₃`, kết quả là:

```text
x₁ = A₁x
x₂ = A₂x₁ = A₂A₁x
x₃ = A₃x₂ = A₃A₂A₁x
```

Ma trận của toàn bộ chuỗi là:

```text
A₃A₂A₁
```

Ma trận bên phải nhất luôn tác động trước. Nếu đổi thứ tự các bước, tích ma trận và kết quả thường thay đổi.

### 16.1. Biểu diễn phép affine bằng tọa độ thuần nhất

Xét ánh xạ affine `F:ℝⁿ→ℝⁿ` có dạng `F(x)=Ax+b`, trong đó `A∈ℝ^{n×n}` và `b∈ℝⁿ`. Đây không phải ánh xạ tuyến tính nếu `b≠0`. Có thể biểu diễn phép affine bằng tọa độ thuần nhất bằng cách mở rộng vectơ:

```text
x̃ = [x]
     [1]
```

và ma trận khối:

```text
M = [A  b]
    [0  1]
```

Khi đó:

```text
M x̃ = [Ax+b]
       [  1  ]
```

Trong tọa độ thuần nhất, phép affine có thể được xử lý bằng phép nhân ma trận trong không gian có thêm một tọa độ. Đây là kỹ thuật thường dùng trong đồ họa máy tính.

## 17. Ứng dụng trong khoa học máy tính

**Đồ họa máy tính:** một điểm có thể lần lượt được quay, co giãn, phản xạ và biến đổi tọa độ. Tích ma trận tổng hợp chuỗi phép biến đổi thành một ma trận duy nhất; thứ tự nhân phản ánh thứ tự thao tác.

**Mạng nơ-ron:** một lớp tuyến tính biến vectơ đầu vào thành `Wx+b`. Nhiều lớp tuyến tính liên tiếp có thể hợp thành thành một phép biến đổi tuyến tính duy nhất nếu không có hàm kích hoạt phi tuyến ở giữa. Hàm kích hoạt làm mô hình tổng thể không còn là một phép biến đổi tuyến tính đơn giản.

**Xử lý ảnh và tín hiệu:** bộ lọc tuyến tính, phép biến đổi cơ sở và các phép chiếu có thể được biểu diễn bằng ma trận. Hợp thành nhiều bước giúp phân tích toàn bộ pipeline.

**Đồ thị và hệ chuyển trạng thái:** ma trận có thể biểu diễn một phép cập nhật trạng thái tuyến tính; nhân ma trận nhiều lần mô tả nhiều bước cập nhật liên tiếp.

**Giải hệ tuyến tính:** ma trận biểu diễn các phép biến đổi của hệ. Hợp thành và nghịch đảo giúp hiểu cách biến đổi tọa độ và giải các hệ có cấu trúc.

**Tự động hóa và robot:** các phép biến đổi tọa độ giữa hệ quy chiếu của cảm biến, khớp robot và môi trường được hợp thành để tính vị trí cuối cùng.

## 18. Quy trình chuyển hợp thành thành phép nhân ma trận

1. Viết rõ từng ánh xạ và miền/đối miền của nó.
2. Xác định thứ tự thực hiện; ánh xạ bên phải trong ký hiệu hợp thành được áp dụng trước.
3. Kiểm tra các ánh xạ có tuyến tính không. Nếu không, không thể mặc định dùng một ma trận tuyến tính thông thường.
4. Chọn cơ sở cho từng không gian và ghi rõ cơ sở ở miền, đối miền.
5. Lập ma trận biểu diễn mỗi ánh xạ theo các cơ sở tương ứng.
6. Kiểm tra kích thước ma trận trung gian khớp với số chiều không gian ở giữa.
7. Nhân ma trận theo thứ tự ngược với thứ tự áp dụng: bước cuối nằm bên trái.
8. Kiểm tra kết quả bằng cách áp dụng tuần tự lên một vectơ thử.
9. Nếu có phép affine, cân nhắc tọa độ thuần nhất hoặc tách phần tịnh tiến.
10. Nếu cần đảo ngược chuỗi, kiểm tra khả nghịch và đảo thứ tự các ma trận nghịch đảo.

## 19. Những lỗi thường gặp

1. **Đảo thứ tự hợp thành:** `(g∘f)(x)=g(f(x))`, nên `f` thực hiện trước.
2. **Nhân ma trận sai thứ tự:** với cột tọa độ, nếu `T` có ma trận `A` rồi `S` có ma trận `B`, tích hợp thành là `BA`.
3. **Bỏ qua kích thước:** `A(m×n)B(n×p)` mới xác định và cho kết quả `m×p`.
4. **Coi nhân ma trận có tính giao hoán:** nói chung `AB≠BA`.
5. **Nhầm kết hợp với giao hoán:** `(AB)C=A(BC)` không có nghĩa được phép đổi vị trí các ma trận.
6. **Dùng ma trận tuyến tính cho phép tịnh tiến:** ánh xạ `x↦Ax+b` với `b≠0` không tuyến tính trong tọa độ thông thường.
7. **Quên cơ sở:** ma trận biểu diễn phụ thuộc vào cơ sở miền và đối miền.
8. **Ghép hai ma trận không cùng cơ sở trung gian:** tọa độ đầu ra của ma trận bên phải phải phù hợp với tọa độ đầu vào của ma trận bên trái.
9. **Nghĩ mọi ánh xạ đều có ma trận tuyến tính:** ma trận thông thường biểu diễn ánh xạ tuyến tính; hàm phi tuyến cần mô hình khác hoặc biểu diễn mở rộng.
10. **Cho rằng mọi ma trận vuông đều có nghịch đảo:** cần điều kiện khả nghịch, tương đương hạng đầy đủ trong trường hợp vuông.
11. **Đảo sai thứ tự khi tìm nghịch đảo tích:** `(AB)⁻¹=B⁻¹A⁻¹`.
12. **Không kiểm tra bằng vectơ thử:** một phép tính tuần tự đơn giản có thể phát hiện lỗi thứ tự hoặc lỗi nhân.

## 20. Tự kiểm tra

1. Hợp thành `g∘f` được tính theo thứ tự nào? Đáp án: áp dụng `f` trước rồi áp dụng `g`.
2. Điều kiện cơ bản để `g∘f` xác định là gì? Đối miền của `f` phải tương thích với miền xác định của `g`.
3. Hợp thành ánh xạ có tính kết hợp không? Có.
4. Hợp thành ánh xạ có giao hoán không? Nói chung không.
5. Ánh xạ đồng nhất `id_A` làm gì? Giữ nguyên mọi phần tử của `A`.
6. Ánh xạ `T:ℝⁿ→ℝᵐ` tuyến tính được biểu diễn bằng ma trận kích thước nào? `m×n`.
7. Nếu `A` có kích thước `m×n`, `B` có kích thước `n×p`, `AB` có kích thước nào? `m×p`.
8. Phần tử `(i,j)` của `AB` được tính thế nào? `Σₖ aᵢₖbₖⱼ`.
9. Nếu `T` có ma trận `A` và `S` có ma trận `B`, ma trận của `S∘T` là gì? `BA`.
10. Vì sao ma trận bên phải tác động trước? Vì với vectơ cột, `BAx=B(Ax)`.
11. Ma trận đơn vị biểu diễn ánh xạ nào? Ánh xạ đồng nhất.
12. Phép nhân ma trận có tính kết hợp không? Có, `(AB)C=A(BC)` khi kích thước tương thích.
13. Phép nhân ma trận có tính giao hoán không? Không nói chung.
14. Hợp thành của hai ánh xạ tuyến tính có tuyến tính không? Có.
15. Nghịch đảo của tích `AB` là gì khi cả hai khả nghịch? `B⁻¹A⁻¹`.
16. Phép tịnh tiến `x↦x+b` có tuyến tính không nếu `b≠0`? Không; có thể biểu diễn affine bằng tọa độ thuần nhất.

Hợp thành ánh xạ mô tả việc nối đầu ra của bước này vào đầu vào của bước tiếp theo. Với vectơ cột và các ma trận biểu diễn ánh xạ tuyến tính theo cơ sở tương thích, hợp thành `S∘T` được biểu diễn bằng tích `BA`: ma trận bên phải tác động trước. Hãy kiểm tra miền/đối miền, kích thước và cơ sở trước khi nhân, giữ nguyên thứ tự phép biến đổi, rồi đối chiếu bằng cách áp dụng tuần tự lên một vectơ để xác nhận kết quả.
