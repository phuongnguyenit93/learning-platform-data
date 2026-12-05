# Minh hạng, đại hạng và các dạng biểu diễn chuẩn

Trong module **Computer Science Mathematical Foundations**, đại số Boolean mô tả các hàm nhận giá trị `0` hoặc `1` và là nền tảng để thiết kế mạch logic, bộ điều khiển và các biểu thức điều kiện trong chương trình. Một hàm Boolean có thể được biểu diễn bằng biểu thức, bảng chân trị hoặc mạch. **Minh hạng** (minterm) và **đại hạng** (maxterm) tạo ra cách biểu diễn chuẩn tắc: mỗi minh hạng tương ứng đúng một hàng có đầu ra `1`, còn mỗi đại hạng tương ứng đúng một hàng có đầu ra `0`. Từ đó ta xây dựng dạng tổng các tích và tích các tổng một cách có hệ thống.

## 1. Ôn tập phép toán Boolean

Biến Boolean chỉ nhận một trong hai giá trị `0` (sai) hoặc `1` (đúng). Ba phép toán cơ bản là:

| Phép toán | Ký hiệu | Ý nghĩa |
|---|---|---|
| NOT | `¬x` hoặc `x'` | Đảo giá trị của `x` |
| AND | `x ∧ y` hoặc `xy` | Bằng `1` khi cả hai đầu vào bằng `1` |
| OR | `x ∨ y` hoặc `x + y` | Bằng `1` khi ít nhất một đầu vào bằng `1` |

Trong bài này, dấu `+` biểu diễn OR, phép nhân hoặc viết liền biểu diễn AND, và dấu phẩy trên `x'` biểu diễn NOT. Vì vậy `x'y` có nghĩa là `¬x ∧ y`.

Một hàm Boolean `f` với `n` biến là ánh xạ:

```text
f: {0,1}^n → {0,1}
```

Với `n` biến, có `2^n` tổ hợp đầu vào và bảng chân trị có `2^n` hàng. Mỗi hàng là một phép gán cụ thể cho tất cả biến.

## 2. Literal, tích và tổng

**Literal** là một biến Boolean hoặc phần bù của biến đó. Ví dụ, với biến `x`, hai literal là `x` và `x'`.

**Tích các literal** là phép AND của một hoặc nhiều literal, ví dụ `x'yz`. Tích này bằng `1` khi tất cả literal trong tích đều bằng `1`.

**Tổng các literal** là phép OR của một hoặc nhiều literal, ví dụ `x + y' + z`. Tổng này bằng `0` khi tất cả literal trong tổng đều bằng `0`.

Trong biểu thức Boolean:

- Một tích được nối với các tích khác bằng OR tạo thành **tổng các tích** (sum of products, SOP).
- Một tổng được nối với các tổng khác bằng AND tạo thành **tích các tổng** (product of sums, POS).

Để biểu diễn chuẩn tắc, mỗi tích hoặc tổng sẽ chứa đúng một literal cho mỗi biến của hàm.

## 3. Minh hạng (minterm)

Với `n` biến Boolean `x₁, x₂, ..., xₙ`, một **minterm** là phép AND của đúng `n` literal, trong đó mỗi biến xuất hiện đúng một lần, ở dạng thuận hoặc dạng phủ định.

Ví dụ với ba biến `x, y, z`, các minh hạng có dạng như:

```text
x'y'z,  x'yz,  xy'z',  xyz
```

Mỗi minh hạng bằng `1` tại đúng một tổ hợp đầu vào và bằng `0` ở tất cả tổ hợp còn lại. Vì vậy với `n` biến có đúng `2^n` minh hạng.

### 3.1. Quy tắc tạo minh hạng từ một hàng

Để tạo minh hạng tương ứng với một hàng bảng chân trị:

- Nếu biến ở hàng đó bằng `1`, dùng literal thuận của biến.
- Nếu biến ở hàng đó bằng `0`, dùng literal phủ định của biến.
- Nối tất cả literal bằng AND.

Ví dụ, hàng `x=0, y=1, z=0` cho minh hạng:

```text
x' y z'
```

Chỉ tại hàng `010`, ta có `x'=1`, `y=1`, `z'=1`, nên tích bằng `1`. Ở bất kỳ hàng khác, ít nhất một literal sẽ bằng `0`.

### 3.2. Chỉ số minh hạng

Ta thường đánh số hàng bằng cách xem các giá trị biến theo thứ tự đã chọn là một số nhị phân. Với thứ tự biến `x, y, z`, hàng `010` có chỉ số nhị phân `010₂ = 2`, nên minh hạng tương ứng được ký hiệu `m₂`.

Với ba biến theo thứ tự `x, y, z`:

| Chỉ số `i` | Hàng `xyz` | Minh hạng `mᵢ` |
|---:|:---:|---|
| 0 | 000 | `x'y'z'` |
| 1 | 001 | `x'y'z` |
| 2 | 010 | `x'yz'` |
| 3 | 011 | `x'yz` |
| 4 | 100 | `xy'z'` |
| 5 | 101 | `xy'z` |
| 6 | 110 | `xyz'` |
| 7 | 111 | `xyz` |

Thứ tự biến phải được giữ nhất quán khi gán chỉ số. Nếu đổi thứ tự từ `xyz` sang `zyx`, chỉ số của cùng một phép gán có thể thay đổi.

## 4. Đại hạng (maxterm)

Với `n` biến Boolean, một **maxterm** là phép OR của đúng `n` literal, trong đó mỗi biến xuất hiện đúng một lần.

Mỗi đại hạng bằng `0` tại đúng một tổ hợp đầu vào và bằng `1` ở tất cả tổ hợp còn lại. Với `n` biến có đúng `2^n` đại hạng.

### 4.1. Quy tắc tạo đại hạng từ một hàng

Để tạo đại hạng bằng `0` tại một hàng cụ thể:

- Nếu biến ở hàng đó bằng `0`, dùng literal thuận của biến.
- Nếu biến ở hàng đó bằng `1`, dùng literal phủ định của biến.
- Nối các literal bằng OR.

Ví dụ, hàng `x=0, y=1, z=0` cho đại hạng:

```text
(x + y' + z)
```

Tại hàng `010`, cả ba literal đều bằng `0`, nên tổng bằng `0`. Ở mọi hàng khác, ít nhất một literal bằng `1`, nên tổng bằng `1`.

### 4.2. Chỉ số đại hạng

Đại hạng tương ứng hàng có chỉ số `i` được ký hiệu `Mᵢ`. Với thứ tự biến `x, y, z`:

| Chỉ số `i` | Hàng `xyz` | Đại hạng `Mᵢ` |
|---:|:---:|---|
| 0 | 000 | `(x + y + z)` |
| 1 | 001 | `(x + y + z')` |
| 2 | 010 | `(x + y' + z)` |
| 3 | 011 | `(x + y' + z')` |
| 4 | 100 | `(x' + y + z)` |
| 5 | 101 | `(x' + y + z')` |
| 6 | 110 | `(x' + y' + z)` |
| 7 | 111 | `(x' + y' + z')` |

Quy tắc chọn literal của đại hạng ngược với quy tắc của minh hạng: biến bằng `0` dùng dạng thuận, biến bằng `1` dùng dạng phủ định. Điều này bảo đảm tổng chỉ bằng `0` tại đúng hàng cần biểu diễn.

## 5. Quan hệ giữa minh hạng và đại hạng

Minh hạng `mᵢ` bằng `1` đúng tại hàng `i`; đại hạng `Mᵢ` bằng `0` đúng tại hàng `i`. Do đó hai biểu thức là phần bù của nhau:

```text
Mᵢ = (mᵢ)'
mᵢ = (Mᵢ)'
```

Ví dụ với hàng `010`:

```text
m₂ = x' y z'
M₂ = x + y' + z
```

Theo định luật De Morgan:

```text
(x' y z')' = x + y' + z
```

Vì vậy `M₂ = (m₂)'`.

## 6. Dạng tổng các minh hạng chuẩn tắc (canonical SOP)

Mọi hàm Boolean có thể được biểu diễn thành OR của tất cả minh hạng ứng với những hàng mà hàm nhận giá trị `1`. Dạng này gọi là **tổng các tích chuẩn tắc** (canonical sum of products).

Nếu `f` bằng `1` tại các hàng có chỉ số trong tập `I`, ta viết:

```text
f = Σ m(I) = Σ mᵢ, với i ∈ I
```

Ví dụ, nếu hàm ba biến bằng `1` tại các hàng `001`, `010` và `111`, ta có:

```text
f(x,y,z) = Σm(1, 2, 7)
         = m₁ + m₂ + m₇
         = x'y'z + x'yz' + xyz
```

Kiểm tra theo từng hàng:

- Hàng `001`: `m₁=1`, nên `f=1`.
- Hàng `010`: `m₂=1`, nên `f=1`.
- Hàng `111`: `m₇=1`, nên `f=1`.
- Mọi hàng khác: cả ba minh hạng đều bằng `0`, nên `f=0`.

### 6.1. Vì sao SOP chuẩn tắc luôn biểu diễn đúng hàm?

Với mỗi hàng mà `f=1`, minh hạng của hàng đó bằng `1`; do đó OR của các minh hạng này bằng `1` tại hàng ấy. Ở một hàng mà `f=0`, không minh hạng nào được chọn bằng `1`, vì mỗi minh hạng chỉ đúng tại hàng riêng của nó. Vì vậy OR bằng `0` tại hàng đó.

Do biểu thức và hàm có cùng giá trị trên mọi hàng, chúng tương đương.

## 7. Dạng tích các đại hạng chuẩn tắc (canonical POS)

Mọi hàm Boolean cũng có thể được biểu diễn thành AND của tất cả đại hạng ứng với những hàng mà hàm nhận giá trị `0`. Dạng này gọi là **tích các tổng chuẩn tắc** (canonical product of sums).

Nếu `f` bằng `0` tại các hàng có chỉ số trong tập `J`, ta viết:

```text
f = Π M(J) = Π Mⱼ, với j ∈ J
```

Với ví dụ ở phần trước, `f=1` tại các chỉ số `1, 2, 7`, nên `f=0` tại các chỉ số `0, 3, 4, 5, 6`. Do đó:

```text
f(x,y,z) = ΠM(0, 3, 4, 5, 6)
         = M₀ M₃ M₄ M₅ M₆
         = (x+y+z)
           (x+y'+z')
           (x'+y+z)
           (x'+y+z')
           (x'+y'+z)
```

Ở mỗi hàng mà `f=0`, đại hạng tương ứng bằng `0`, nên toàn bộ tích bằng `0`. Ở hàng mà `f=1`, tất cả đại hạng được chọn đều bằng `1`, nên tích bằng `1`.

### 7.1. Vì sao POS chuẩn tắc luôn biểu diễn đúng hàm?

Mỗi đại hạng `Mⱼ` chỉ bằng `0` tại hàng `j`. Vì vậy tại một hàng mà `f=0`, tích có thừa số tương ứng bằng `0`. Tại hàng mà `f=1`, không có đại hạng nào trong tích bằng `0`, nên mọi thừa số đều bằng `1` và tích bằng `1`.

Do đó POS chuẩn tắc có cùng bảng chân trị với hàm ban đầu.

## 8. Quy tắc chọn SOP hay POS từ bảng chân trị

Cho bảng chân trị của hàm `f`:

1. Liệt kê các hàng có đầu ra `1`; tạo minh hạng cho từng hàng; OR các minh hạng để được canonical SOP.
2. Liệt kê các hàng có đầu ra `0`; tạo đại hạng cho từng hàng; AND các đại hạng để được canonical POS.
3. Dùng cùng một thứ tự biến khi đánh chỉ số các hàng.
4. Kiểm tra biểu thức bằng cách thế từng hàng hoặc so sánh bảng chân trị.

SOP thuận tiện khi số hàng đầu ra `1` ít; POS thuận tiện khi số hàng đầu ra `0` ít. Tuy nhiên, dạng chuẩn tắc có thể dài vì mỗi hạng chứa tất cả biến, bất kể biểu thức có thể rút gọn hay không.

## 9. Ví dụ đầy đủ từ bảng chân trị

Xét hàm ba biến `f(x,y,z)` có bảng chân trị:

| `x` | `y` | `z` | `f` | Chỉ số |
|---:|---:|---:|---:|---:|
| 0 | 0 | 0 | 0 | 0 |
| 0 | 0 | 1 | 1 | 1 |
| 0 | 1 | 0 | 1 | 2 |
| 0 | 1 | 1 | 0 | 3 |
| 1 | 0 | 0 | 0 | 4 |
| 1 | 0 | 1 | 0 | 5 |
| 1 | 1 | 0 | 0 | 6 |
| 1 | 1 | 1 | 1 | 7 |

Các hàng đầu ra `1` có chỉ số `1, 2, 7`, nên:

```text
f = Σm(1, 2, 7)
  = x'y'z + x'yz' + xyz
```

Các hàng đầu ra `0` có chỉ số `0, 3, 4, 5, 6`, nên:

```text
f = ΠM(0, 3, 4, 5, 6)
  = (x+y+z)(x+y'+z')(x'+y+z)
    (x'+y+z')(x'+y'+z)
```

Hai biểu thức có hình thức khác nhau nhưng biểu diễn cùng một hàm Boolean. Một biểu thức là OR của các tích, biểu thức còn lại là AND của các tổng.

## 10. Dạng chuẩn tắc và dạng chuẩn rút gọn

Cần phân biệt **dạng chuẩn tắc đầy đủ** với dạng SOP/POS thông thường:

- Trong canonical SOP, mỗi tích (minterm) chứa đúng một literal cho mọi biến.
- Trong canonical POS, mỗi tổng (maxterm) chứa đúng một literal cho mọi biến.
- Trong SOP/POS rút gọn, một tích hoặc tổng có thể chỉ chứa một phần biến.

Ví dụ, với ba biến `x,y,z`:

```text
g = xy + z
```

`g` là một SOP nhưng không phải canonical SOP vì tích `xy` thiếu biến `z`, còn tích `z` thiếu biến `x` và `y`. Để đưa về canonical SOP, cần khai triển các hạng còn thiếu biến bằng các đẳng thức như `z = z(x + x')(y + y')`.

Ở ví dụ khác, với hai biến `x,y`, biểu thức `x'y + xy` là canonical SOP của hàm `f=y`; sau khi rút gọn thành `y`, ta có biểu thức ngắn hơn nhưng không còn ở dạng canonical SOP vì tích chỉ chứa một trong hai biến.

Dạng chuẩn tắc có tính xác định theo bảng chân trị và thứ tự biến đã chọn. Dạng rút gọn có thể ngắn hơn, nhưng có thể có nhiều biểu thức tương đương cùng biểu diễn một hàm.

## 11. Chuyển đổi giữa hai dạng chuẩn tắc

Một hàm có thể được chuyển từ canonical SOP sang canonical POS bằng cách xác định các hàng còn lại trong bảng chân trị:

- Chỉ số minterm được chọn là tập các hàng `f=1`.
- Chỉ số maxterm được chọn là tập các hàng `f=0`.
- Hai tập chỉ số này rời nhau và hợp của chúng là toàn bộ `{0,1,...,2^n−1}`.

Nếu:

```text
f = Σm(1, 2, 7)
```

với ba biến, thì các hàng còn lại là `0,3,4,5,6`, do đó:

```text
f = ΠM(0, 3, 4, 5, 6)
```

Hai tập chỉ số này luôn rời nhau và hợp lại thành toàn bộ `{0,1,...,2^n−1}`. Vì vậy, không thể dùng cùng một tập chỉ số cho cả canonical SOP và canonical POS của cùng một hàm.

## 12. Hàm hằng và trường hợp biên

Với `n` biến:

- Hàm hằng `0` có canonical SOP là tổng rỗng, quy ước bằng `0`; canonical POS là tích tất cả `2^n` đại hạng.
- Hàm hằng `1` có canonical SOP là tổng tất cả `2^n` minh hạng; canonical POS là tích rỗng, quy ước bằng `1`.

Quy ước tổng rỗng bằng `0` và tích rỗng bằng `1` phù hợp với vai trò phần tử đơn vị của OR và AND.

Nếu chỉ có một biến `x`, hai minh hạng là `x'`, `x`; hai đại hạng là `x`, `x'`. Các quy tắc tổng quát vẫn áp dụng bình thường.

## 13. Tối giản biểu thức sau khi có dạng chuẩn

Canonical SOP/POS bảo đảm biểu diễn đúng nhưng không nhất thiết tối giản. Để giảm số literal hoặc số cổng logic, ta có thể dùng các luật đại số Boolean hoặc bản đồ Karnaugh.

Một số luật thường dùng:

```text
x + 0 = x             x · 1 = x
x + 1 = 1             x · 0 = 0
x + x = x             x · x = x
x + x' = 1            x · x' = 0
x + xy = x            x(x + y) = x
```

Ví dụ:

```text
f = x'y + xy
  = y(x' + x)
  = y · 1
  = y
```

Phép rút gọn không làm thay đổi hàm, chỉ thay đổi cách biểu diễn. Khi thiết kế mạch, biểu thức ngắn hơn thường có thể giảm số cổng hoặc độ phức tạp, nhưng chi phí thực tế còn phụ thuộc thư viện cổng, độ trễ và yêu cầu thiết kế.

## 14. Ứng dụng trong khoa học máy tính

**Thiết kế mạch tổ hợp.** Mỗi hàm đầu ra của mạch có thể được mô tả bằng bảng chân trị, sau đó chuyển thành SOP hoặc POS để tạo sơ đồ cổng AND-OR hoặc OR-AND.

**Bộ giải mã và mạch chọn.** Một minterm nhận diện đúng một tổ hợp đầu vào, nên các minterm là cơ sở để xây dựng decoder và các tín hiệu chọn riêng biệt.

**Điều kiện trong chương trình.** Một biểu thức Boolean mô tả chính xác điều kiện nhánh. SOP thể hiện các trường hợp đủ để điều kiện đúng; POS thể hiện các ràng buộc mà từng nhóm điều kiện phải thỏa.

**Kiểm tra tương đương logic.** Hai biểu thức tương đương khi chúng có cùng bảng chân trị. Chuyển cả hai về dạng chuẩn tắc hoặc so sánh tập chỉ số minterm/maxterm là một cách kiểm tra có hệ thống.

**Sinh kiểm thử.** Các hàng làm hàm nhận `1` hoặc `0` cung cấp các bộ đầu vào cụ thể để kiểm thử mạch hay hàm điều kiện. Với nhiều biến, bảng chân trị có `2^n` hàng nên cần cân nhắc cách kiểm thử rút gọn hoặc phân hoạch tương đương.

## 15. Quy trình lập dạng chuẩn từ bảng chân trị

Thực hiện theo các bước:

1. Ghi rõ thứ tự biến, ví dụ `x,y,z`; thứ tự này quyết định chỉ số nhị phân.
2. Liệt kê tất cả `2^n` hàng theo thứ tự nhị phân tăng dần.
3. Đọc đầu ra `f` ở từng hàng.
4. Với mỗi hàng `f=1`, tạo minterm: bit `1` dùng biến thuận, bit `0` dùng biến phủ định.
5. OR tất cả minterm để có canonical SOP và ghi `Σm(...)`.
6. Với mỗi hàng `f=0`, tạo maxterm: bit `0` dùng biến thuận, bit `1` dùng biến phủ định.
7. AND tất cả maxterm để có canonical POS và ghi `ΠM(...)`.
8. Kiểm tra hai biểu thức cho kết quả đúng ở các hàng đại diện hoặc đối chiếu toàn bộ bảng chân trị.

## 16. Những lỗi thường gặp

1. **Đảo quy tắc literal của minterm:** minterm dùng biến thuận khi bit là `1`, biến phủ định khi bit là `0`.
2. **Đảo quy tắc literal của maxterm:** maxterm dùng biến thuận khi bit là `0`, biến phủ định khi bit là `1`.
3. **Nhầm hàng minterm với hàng maxterm:** `mᵢ` bằng `1` tại hàng `i`, còn `Mᵢ` bằng `0` tại hàng `i`.
4. **Dùng nhầm chỉ số:** chỉ số phụ thuộc thứ tự biến đã chọn; phải giữ thứ tự đó nhất quán.
5. **Nhầm Σ và Π:** canonical SOP lấy các hàng `f=1`; canonical POS lấy các hàng `f=0`.
6. **Gọi SOP bất kỳ là canonical SOP:** dạng chuẩn tắc đầy đủ yêu cầu mỗi tích có đủ một literal cho mọi biến.
7. **Cho rằng SOP và POS phải có cùng số hạng:** số minterm là số hàng `f=1`; số maxterm là số hàng `f=0`.
8. **Quên trường hợp hàm hằng:** tổng rỗng bằng `0`, tích rỗng bằng `1`.
9. **Cho rằng dạng chuẩn tắc luôn tối giản:** dạng chuẩn bảo đảm tính đầy đủ, không bảo đảm số literal hoặc số cổng ít nhất.

## 17. Tự kiểm tra

1. Với ba biến, có bao nhiêu minterm và maxterm? Đáp án: mỗi loại có `2^3 = 8`.
2. Minterm của hàng `x=1,y=0,z=1` là gì? Đáp án: `xy'z`.
3. Maxterm bằng `0` tại hàng `x=1,y=0,z=1` là gì? Đáp án: `(x' + y + z')`.
4. Hàm bằng `1` tại các hàng `0` và `3` có canonical SOP nào? Đáp án: `Σm(0,3) = x'y' + xy` với thứ tự biến `x,y`.
5. Canonical POS lấy các hàng đầu ra nào? Đáp án: các hàng có `f=0`.
6. Vì sao mỗi minterm chỉ đúng tại một hàng? Vì mỗi biến được chọn literal sao cho chỉ phép gán tương ứng làm tất cả literal bằng `1`.
7. Vì sao mỗi maxterm chỉ sai tại một hàng? Vì chỉ phép gán tương ứng làm mọi literal trong tổng bằng `0`.
8. Canonical SOP khác SOP rút gọn thế nào? Mỗi tích trong canonical SOP chứa đúng một literal cho mọi biến; SOP rút gọn có thể bỏ biến.
9. Dạng chuẩn tắc có nhất thiết là dạng tối giản không? Không; nó là biểu diễn đầy đủ theo bảng chân trị, còn tối giản là mục tiêu rút gọn riêng.

Minh hạng và đại hạng liên kết trực tiếp từng hàng của bảng chân trị với một biểu thức Boolean. Hãy nhớ minterm nhận giá trị `1` đúng tại hàng được đánh chỉ số, maxterm nhận giá trị `0` đúng tại hàng đó; từ hai quy tắc này, canonical SOP lấy các hàng đầu ra `1` còn canonical POS lấy các hàng đầu ra `0`. Đây là cách chuyển đổi có hệ thống giữa bảng chân trị và biểu thức logic.
