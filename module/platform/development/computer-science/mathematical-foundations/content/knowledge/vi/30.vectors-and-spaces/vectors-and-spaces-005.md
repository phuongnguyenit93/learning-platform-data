# Tổ hợp tuyến tính và không gian sinh

Trong module **Computer Science Mathematical Foundations**, vectơ và không gian vectơ cung cấp cách biểu diễn dữ liệu, trạng thái, tín hiệu và các phép biến đổi tuyến tính. Hai khái niệm nền tảng là **tổ hợp tuyến tính** và **không gian sinh**. Tổ hợp tuyến tính cho biết cách kết hợp một số vectơ bằng các hệ số; không gian sinh gồm tất cả vectơ có thể tạo ra theo cách đó. Khái niệm này liên hệ trực tiếp với hệ phương trình tuyến tính, không gian cột, hạng ma trận và việc xác định một tập vectơ có đủ để biểu diễn mọi phần tử của không gian hay không.

## 1. Không gian vectơ và hệ số

Để nói về tổ hợp tuyến tính, trước hết cần một không gian vectơ `V` trên một trường hệ số `F`. Trong các ví dụ cơ bản, `F` thường là `ℝ` hoặc `ℂ`.

Một không gian vectơ có hai phép toán:

- Cộng vectơ: với `u,v∈V`, tổng `u+v` cũng thuộc `V`.
- Nhân vô hướng: với `a∈F` và `v∈V`, tích `av` cũng thuộc `V`.

Các phép toán phải thỏa những tiên đề như tính kết hợp, giao hoán của phép cộng, tồn tại vectơ không, vectơ đối và các quy tắc phân phối. Nhờ các tiên đề này, ta có thể cộng nhiều vectơ và nhân chúng với các hệ số theo cách nhất quán.

Ví dụ về không gian vectơ:

- `ℝ²`, `ℝ³` và tổng quát là `ℝⁿ` với phép toán theo từng tọa độ.
- Tập các đa thức thực có bậc không vượt quá `d`.
- Tập các ma trận `m×n` trên `ℝ`.
- Tập các hàm từ một miền xác định tới `ℝ`, nếu phép cộng và nhân vô hướng được định nghĩa theo từng giá trị.

Trường hệ số là một phần của mô hình. Khi nói một tập vectơ sinh ra một không gian, các hệ số được phép lấy từ trường đã chọn.

## 2. Tổ hợp tuyến tính

Cho các vectơ `v₁,v₂,...,vₖ` trong không gian vectơ `V` trên trường `F`. Một **tổ hợp tuyến tính** của chúng là vectơ có dạng:

```text
u = a₁v₁ + a₂v₂ + ... + aₖvₖ
```

trong đó `a₁,...,aₖ∈F` là các hệ số vô hướng.

Mỗi hệ số cho biết vectơ tương ứng đóng góp bao nhiêu vào kết quả. Hệ số có thể dương, âm hoặc bằng `0`; vì vậy tổ hợp tuyến tính cho phép cộng, trừ và co giãn các vectơ.

### 2.1. Ví dụ trong ℝ²

Cho:

```text
v₁ = (1, 2)
v₂ = (2, 1)
```

Vectơ `u=(4,5)` là tổ hợp tuyến tính của `v₁,v₂` vì:

```text
u = 2v₁ + 1v₂
  = 2(1,2) + (2,1)
  = (2,4) + (2,1)
  = (4,5)
```

Ngược lại, để kiểm tra một vectơ có phải tổ hợp tuyến tính của các vectơ đã cho hay không, ta đặt các hệ số chưa biết rồi giải hệ phương trình.

### 2.2. Ví dụ không thể biểu diễn

Cho `v₁=(1,2)` và `v₂=(2,4)`. Mọi tổ hợp tuyến tính có dạng:

```text
a(1,2) + b(2,4)
= (a+2b, 2a+4b)
= (t, 2t)
```

với `t=a+2b`. Vì vậy mọi vectơ tạo được đều có tọa độ thứ hai bằng hai lần tọa độ thứ nhất. Vectơ `(3,5)` không thể có dạng `(t,2t)`, nên không phải tổ hợp tuyến tính của `v₁,v₂`.

Trong khi đó `(3,6)` có thể biểu diễn, chẳng hạn:

```text
(3,6) = 3(1,2) + 0(2,4)
```

## 3. Không gian sinh

Với tập vectơ `S={v₁,...,vₖ}`, **không gian sinh** (span) của `S`, ký hiệu `span(S)` hoặc `⟨S⟩`, là tập tất cả các tổ hợp tuyến tính của các vectơ trong `S`:

```text
span(v₁,...,vₖ)
= {a₁v₁ + ... + aₖvₖ | a₁,...,aₖ∈F}
```

Do đó, một vectơ `u` thuộc không gian sinh khi và chỉ khi tồn tại các hệ số `a₁,...,aₖ` sao cho:

```text
u = a₁v₁ + ... + aₖvₖ
```

Nếu `u∈span(S)`, ta nói `u` được sinh bởi `S`, hoặc `S` biểu diễn được `u`.

Với tập vô hạn `S`, mỗi tổ hợp tuyến tính vẫn chỉ sử dụng hữu hạn vectơ của `S`. Không gian sinh không tự động bao gồm các tổng vô hạn; muốn xét tổng vô hạn cần có thêm cấu trúc như chuẩn, khoảng cách và điều kiện hội tụ.

## 4. Vì sao không gian sinh là một không gian con?

Với mọi tập vectơ `S⊆V`, `span(S)` là không gian con của `V`.

Ta kiểm tra ba điều kiện:

1. **Chứa vectơ không:** chọn tất cả hệ số bằng `0`, ta được vectơ không. Vì vậy `0∈span(S)`.
2. **Đóng dưới phép cộng:** nếu `u=Σᵢaᵢvᵢ` và `w=Σᵢbᵢvᵢ`, thì:

```text
u+w = Σᵢ(aᵢ+bᵢ)vᵢ
```

Đây vẫn là một tổ hợp tuyến tính của các vectơ trong `S`.

3. **Đóng dưới nhân vô hướng:** với `c∈F`:

```text
cu = cΣᵢaᵢvᵢ = Σᵢ(caᵢ)vᵢ
```

Đây cũng là một tổ hợp tuyến tính của `S`.

Vì vậy `span(S)` là một không gian con. Đây là không gian con nhỏ nhất chứa mọi vectơ trong `S`: bất kỳ không gian con nào chứa `S` đều phải chứa tất cả tổ hợp tuyến tính của `S`.

## 5. Hình học của không gian sinh

Trong `ℝ²` và `ℝ³`, không gian sinh có thể hình dung bằng hình học:

| Tập sinh | Không gian sinh điển hình |
|---|---|
| Không có vectơ nào | `{0}` |
| Một vectơ khác `0` trong `ℝ²` | Một đường thẳng qua gốc tọa độ |
| Hai vectơ không cùng phương trong `ℝ²` | Toàn bộ mặt phẳng `ℝ²` |
| Hai vectơ không cùng phương trong `ℝ³` | Một mặt phẳng qua gốc tọa độ |
| Ba vectơ độc lập tuyến tính trong `ℝ³` | Toàn bộ `ℝ³` |

Không gian sinh luôn đi qua gốc tọa độ vì nó luôn chứa vectơ không. Một đường thẳng hoặc mặt phẳng không đi qua gốc thường là không gian affine, không phải không gian con tuyến tính.

### 5.1. Sinh một đường thẳng

Cho `v=(2,-1,3)∈ℝ³`. Khi đó:

```text
span(v) = {t(2,-1,3) | t∈ℝ}
```

Đây là đường thẳng qua gốc có hướng `v`. Mọi vectơ trên đường thẳng có dạng `(2t,-t,3t)`.

### 5.2. Sinh một mặt phẳng trong ℝ³

Cho:

```text
u = (1,0,1)
v = (0,1,1)
```

Mọi tổ hợp tuyến tính có dạng:

```text
au+bv = (a,b,a+b)
```

Vì vậy:

```text
span(u,v) = {(x,y,z)∈ℝ³ | z=x+y}
```

Đây là mặt phẳng qua gốc tọa độ có phương trình `z=x+y`.

## 6. Ví dụ không gian sinh trong đa thức

Xét không gian `P₂` gồm các đa thức thực có bậc không vượt quá `2`. Tập:

```text
S = {1, x, x²}
```

sinh ra toàn bộ `P₂`, vì mọi đa thức `p(x)=a+bx+cx²` đều có thể viết:

```text
p(x) = a·1 + b·x + c·x²
```

Ví dụ:

```text
2 - 3x + 5x² = 2·1 - 3·x + 5·x²
```

Như vậy `span(1,x,x²)=P₂`. Ví dụ này cho thấy không gian sinh không chỉ áp dụng cho vectơ hình học; đa thức cũng là phần tử của một không gian vectơ.

## 7. Kiểm tra một vectơ có thuộc không gian sinh hay không

Cho các vectơ `v₁,...,vₖ` và vectơ mục tiêu `b`. Ta cần giải:

```text
a₁v₁ + ... + aₖvₖ = b
```

Đặt các vectơ `vᵢ` làm cột của ma trận `A`:

```text
A = [v₁ v₂ ... vₖ]
a = (a₁,...,aₖ)ᵀ
```

Khi đó điều kiện trở thành hệ phương trình tuyến tính:

```text
Aa = b
```

Vì vậy:

- `b∈span(v₁,...,vₖ)` khi và chỉ khi hệ `Aa=b` có ít nhất một nghiệm.
- Nếu hệ vô nghiệm, `b` không thuộc không gian sinh.
- Nếu hệ có nhiều nghiệm, có thể có nhiều cách biểu diễn cùng một vectơ.

### 7.1. Ví dụ giải hệ

Cho hai cột:

```text
v₁ = (1,2)
v₂ = (2,1)
b  = (4,5)
```

Ta cần tìm `a₁,a₂` sao cho:

```text
a₁ + 2a₂ = 4
2a₁ + a₂ = 5
```

Giải hệ được `a₁=2`, `a₂=1`, nên:

```text
b = 2v₁ + v₂
```

Hai vectơ `v₁,v₂` không cùng phương, nên chúng sinh toàn bộ `ℝ²`; vì vậy mọi vectơ trong `ℝ²` đều có thể biểu diễn theo chúng.

## 8. Ma trận, không gian cột và hạng

Với ma trận `A∈F^{m×n}`, gọi các cột là `a₁,...,aₙ`. **Không gian cột** của `A` là:

```text
Col(A) = span(a₁,...,aₙ)
```

Đây là tập tất cả các vectơ có dạng `Ax`, với `x∈Fⁿ`:

```text
Col(A) = {Ax | x∈Fⁿ}
```

Hệ `Ax=b` có nghiệm khi và chỉ khi `b∈Col(A)`. Vì thế không gian cột mô tả chính xác mọi vế phải mà hệ phương trình có thể giải được.

**Hạng cột** của ma trận là số chiều của không gian cột:

```text
rank(A) = dim(Col(A))
```

Hạng cho biết số hướng độc lập tối đa mà các cột tạo ra. Nó không nhất thiết bằng số cột, vì một số cột có thể là tổ hợp tuyến tính của các cột còn lại.

### 8.1. Ví dụ ma trận có cột phụ thuộc

Xét:

```text
A = [1  2]
    [2  4]
```

Cột thứ hai bằng hai lần cột thứ nhất. Do đó:

```text
Col(A) = span((1,2))
rank(A) = 1
```

Hệ `Ax=b` chỉ có nghiệm nếu `b` nằm trên đường thẳng `y=2x`. Chẳng hạn `(3,6)` thuộc không gian cột, còn `(3,5)` thì không.

## 9. Tập sinh có thể dư thừa

Một tập sinh không cần phải độc lập tuyến tính. Tập có thể chứa vectơ thừa mà vẫn sinh ra cùng một không gian.

Ví dụ trong `ℝ²`:

```text
v₁ = (1,0)
v₂ = (0,1)
v₃ = (1,1) = v₁+v₂
```

Cả ba vectơ sinh ra `ℝ²`, nhưng `v₃` không bổ sung hướng mới. Có thể bỏ `v₃` mà không làm thay đổi không gian sinh:

```text
span(v₁,v₂,v₃) = span(v₁,v₂) = ℝ²
```

Ngược lại, nếu bỏ `v₁` hoặc `v₂`, hai vectơ còn lại chỉ sinh một đường thẳng. Vectơ thừa có thể loại bỏ để thu được một tập sinh gọn hơn.

## 10. Tập sinh và độc lập tuyến tính

Các vectơ `v₁,...,vₖ` **độc lập tuyến tính** nếu phương trình:

```text
a₁v₁ + ... + aₖvₖ = 0
```

chỉ có nghiệm:

```text
a₁ = a₂ = ... = aₖ = 0
```

Nếu tồn tại một nghiệm với ít nhất một hệ số khác `0`, các vectơ phụ thuộc tuyến tính. Khi đó ít nhất một vectơ có thể biểu diễn thành tổ hợp tuyến tính của các vectơ còn lại.

Trong không gian hữu hạn chiều, một tập sinh tối tiểu (không thể bỏ bất kỳ vectơ nào mà vẫn sinh cùng không gian) là một cơ sở. Một cơ sở vừa sinh toàn bộ không gian vừa độc lập tuyến tính.

Ví dụ, `((1,0),(0,1))` là cơ sở chuẩn của `ℝ²`. Hai vectơ sinh toàn bộ mặt phẳng và không vectơ nào là bội của vectơ kia.

## 11. Quan hệ giữa số vectơ sinh và số chiều

Giả sử `V` có số chiều hữu hạn `n`.

- Mọi tập gồm nhiều hơn `n` vectơ trong `V` đều phụ thuộc tuyến tính.
- Một tập gồm ít hơn `n` vectơ không thể sinh toàn bộ `V`.
- Một tập gồm đúng `n` vectơ sinh `V` khi và chỉ khi nó độc lập tuyến tính.

Do đó, trong `ℝⁿ`, cần ít nhất `n` vectơ để sinh toàn bộ không gian. Nếu có đúng `n` vectơ và chúng độc lập tuyến tính, chúng tạo thành một cơ sở.

Không nên kết luận một tập gồm `n` vectơ chắc chắn sinh `ℝⁿ`; phải kiểm tra độc lập tuyến tính hoặc hạng của ma trận cột.

## 12. Không gian sinh phụ thuộc vào trường hệ số

Không gian sinh được xác định không chỉ bởi các vectơ mà còn bởi trường hệ số.

Ví dụ, xem các vectơ `(1,0)` và `(0,1)` trong `ℝ²`:

- Nếu hệ số lấy từ `ℝ`, chúng sinh toàn bộ `ℝ²`.
- Nếu hệ số chỉ lấy từ `ℚ`, các tổ hợp có tọa độ hữu tỉ; không gian sinh là `ℚ²`, không phải toàn bộ `ℝ²`.

Vì vậy khi phát biểu `span(S)`, cần hiểu rõ không gian vectơ đang xét và trường hệ số. Trong các bài toán hình học phổ thông, trường thường là `ℝ`; trong một số ứng dụng đại số hoặc mã hóa, trường hữu hạn cũng có thể được dùng.

## 13. Ứng dụng trong khoa học máy tính

**Giải hệ tuyến tính:** một hệ `Ax=b` giải được chính xác khi `b` thuộc không gian cột của `A`. Hạng ma trận giúp xác định các ràng buộc độc lập và tính tương thích của hệ.

**Biểu diễn dữ liệu:** các vectơ đặc trưng có thể tạo thành một tập sinh cho không gian biểu diễn. Nếu một đặc trưng là tổ hợp tuyến tính của các đặc trưng khác, nó có thể không bổ sung thông tin tuyến tính mới.

**Đồ họa máy tính:** vị trí, hướng và phép biến đổi trong không gian 2D/3D thường được biểu diễn bằng tổ hợp tuyến tính của các vectơ cơ sở.

**Học máy:** các phép biến đổi tuyến tính, mô hình tuyến tính và phân tích thành phần chính dựa trên việc biểu diễn vectơ trong không gian sinh bởi các hướng được chọn.

**Xử lý tín hiệu:** tín hiệu rời rạc hữu hạn có thể được biểu diễn bằng tổ hợp tuyến tính của các tín hiệu cơ sở; hệ số biểu diễn mức đóng góp của từng thành phần.

**Nén và giảm chiều:** nếu dữ liệu gần nằm trong một không gian con có số chiều nhỏ, ta có thể xấp xỉ dữ liệu bằng tổ hợp tuyến tính của một số ít hướng cơ sở. Chất lượng xấp xỉ phụ thuộc sai số cho phép và phương pháp chọn hướng.

## 14. Phân biệt không gian sinh với bao lồi và tổ hợp affine

Không gian sinh dùng các hệ số tùy ý trong trường, nên cho phép hệ số âm và tổng hệ số không cần bằng `1`.

**Tổ hợp affine** có dạng:

```text
u = a₁v₁ + ... + aₖvₖ
a₁ + ... + aₖ = 1
```

**Tổ hợp lồi** là tổ hợp affine với điều kiện mạnh hơn:

```text
aᵢ ≥ 0 với mọi i
Σᵢ aᵢ = 1
```

Bao lồi của một tập gồm tất cả tổ hợp lồi của các phần tử trong tập. Bao lồi thường tạo vùng nằm giữa các điểm, còn không gian sinh là một không gian con đi qua gốc.

Ví dụ, `span((1,0))` là toàn bộ trục hoành, gồm cả các điểm ở hai hướng và gốc. Bao lồi của hai điểm `(1,0)` và `(3,0)` chỉ là đoạn thẳng nối hai điểm đó.

## 15. Quy trình tìm không gian sinh và kiểm tra biểu diễn

1. Xác định không gian vectơ `V` và trường hệ số `F`.
2. Viết các vectơ sinh thành cột của ma trận `A`.
3. Muốn tìm một tổ hợp tuyến tính, chọn các hệ số và tính tổng có trọng số.
4. Muốn kiểm tra `b` có thuộc không gian sinh, giải hệ `Ax=b`.
5. Nếu hệ có nghiệm, một nghiệm cho biết hệ số biểu diễn `b`.
6. Nếu hệ vô nghiệm, kết luận `b` không thuộc không gian sinh.
7. Muốn xác định số chiều của không gian sinh, tính hạng ma trận cột.
8. Muốn kiểm tra một vectơ sinh có dư thừa, xem nó có là tổ hợp tuyến tính của các vectơ còn lại không.
9. Nếu cần một cơ sở, chọn một tập cột độc lập tuyến tính có cùng không gian cột.
10. Kiểm tra lại bằng cách so sánh không gian sinh trước và sau khi bỏ các vectơ phụ thuộc.

## 16. Những lỗi thường gặp

1. **Nhầm tổ hợp tuyến tính với phép cộng đơn thuần:** mỗi vectơ có thể được nhân với một hệ số bất kỳ.
2. **Quên trường hệ số:** hệ số phải thuộc trường đã dùng để định nghĩa không gian vectơ.
3. **Nghĩ không gian sinh chỉ gồm các vectơ ban đầu:** nó gồm tất cả tổ hợp tuyến tính của chúng.
4. **Cho rằng tập sinh phải độc lập tuyến tính:** tập sinh có thể dư thừa.
5. **Cho rằng số vectơ bằng số chiều:** chỉ đúng khi tập vectơ độc lập và sinh không gian tương ứng.
6. **Nhầm đường thẳng affine với không gian con:** không gian con phải chứa gốc tọa độ.
7. **Dùng tổ hợp lồi thay cho tổ hợp tuyến tính:** tổ hợp lồi yêu cầu hệ số không âm và tổng hệ số bằng `1`.
8. **Kết luận `b` thuộc span chỉ từ số phương trình:** phải kiểm tra hệ `Ax=b` có nghiệm.
9. **Bỏ sót cột phụ thuộc khi tính hạng:** số cột có thể lớn hơn số chiều không gian cột.
10. **Nhầm số nghiệm của `Ax=b` với việc có thuộc không gian sinh hay không:** chỉ cần có ít nhất một nghiệm để `b` thuộc không gian cột.
11. **Dùng tổng vô hạn trong định nghĩa span cơ bản:** tổ hợp tuyến tính thông thường chỉ gồm hữu hạn số hạng khác `0`.
12. **Cho rằng mọi tập ít hơn `n` vectơ đều độc lập:** tập có ít hơn `n` vectơ vẫn có thể phụ thuộc, chỉ là không thể sinh toàn bộ không gian `n` chiều.

## 17. Tự kiểm tra

1. Tổ hợp tuyến tính của `v₁,...,vₖ` có dạng gì? Đáp án: `a₁v₁+...+aₖvₖ` với các hệ số thuộc trường.
2. Không gian sinh `span(S)` gồm những gì? Tất cả tổ hợp tuyến tính hữu hạn của các vectơ trong `S`.
3. Vì sao `span(S)` luôn chứa vectơ không? Chọn mọi hệ số bằng `0`.
4. Vì sao `span(S)` là không gian con? Nó chứa vectơ không và đóng dưới cộng vectơ, nhân vô hướng.
5. Điều kiện để `b` thuộc `span(v₁,...,vₖ)` là gì? Hệ `a₁v₁+...+aₖvₖ=b` có nghiệm.
6. Không gian cột của ma trận `A` là gì? Tập tất cả tổ hợp tuyến tính của các cột, tương đương `{Ax}`.
7. Hạng ma trận biểu diễn điều gì? Số chiều của không gian cột.
8. Tập sinh có thể chứa vectơ phụ thuộc không? Có; vectơ phụ thuộc có thể là dư thừa.
9. Trong `ℝ³`, một vectơ khác không sinh ra hình gì? Một đường thẳng qua gốc.
10. Trong `ℝ³`, hai vectơ độc lập tuyến tính sinh ra không gian nào? Một mặt phẳng qua gốc.
11. Khi nào một tập gồm đúng `n` vectơ sinh không gian `n` chiều? Khi và chỉ khi các vectơ độc lập tuyến tính.
12. Không gian sinh trên `ℚ` có nhất thiết bằng không gian sinh trên `ℝ` không? Không; trường hệ số làm thay đổi tập tổ hợp được phép.
13. Tổ hợp lồi khác tổ hợp tuyến tính ở điều kiện nào? Hệ số phải không âm và tổng bằng `1`.
14. Một hệ `Ax=b` có nghiệm có ý nghĩa gì về không gian sinh? `b` thuộc không gian cột của `A`.

Tổ hợp tuyến tính mô tả cách kết hợp các vectơ bằng hệ số vô hướng; không gian sinh gom tất cả kết quả có thể tạo ra từ những tổ hợp đó. Không gian sinh luôn là không gian con nhỏ nhất chứa tập vectơ ban đầu. Khi chuyển sang ma trận, bài toán biểu diễn trở thành giải `Ax=b`, còn số chiều của không gian sinh được đo bằng hạng. Đây là cầu nối quan trọng giữa đại số tuyến tính, biểu diễn dữ liệu và các thuật toán trong khoa học máy tính.
