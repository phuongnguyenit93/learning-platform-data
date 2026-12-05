# Vành, miền nguyên và trường

Trong module **Computer Science Mathematical Foundations**, các cấu trúc đại số mô tả những phép toán có thể thực hiện trên dữ liệu và những quy tắc luôn được bảo toàn. Sau khi xét phép toán hai ngôi, tính đóng, kết hợp và phần tử đơn vị, ta có thể xây dựng các cấu trúc phong phú hơn: **vành**, **miền nguyên** và **trường**. Chúng là nền tảng cho số học modulo, đa thức, đại số tuyến tính, mã sửa lỗi và nhiều thuật toán mật mã.

## 1. Vành là gì?

Một **vành** (ring) là một tập `R` được trang bị hai phép toán, thường ký hiệu là cộng `+` và nhân `·`, thỏa mãn các tiên đề sau:

1. `(R, +)` là một nhóm giao hoán: phép cộng đóng, kết hợp, có phần tử không `0`, mọi phần tử có phần tử đối và phép cộng giao hoán.
2. Phép nhân đóng và có tính kết hợp: với mọi `a,b,c ∈ R`, `(ab)c = a(bc)`.
3. Phép nhân phân phối đối với phép cộng ở cả hai phía:

```text
a(b + c) = ab + ac
(a + b)c = ac + bc
```

Trong bài này, khi nói đến vành có đơn vị, ta ghi rõ phần tử `1` thỏa `1a = a1 = a` với mọi `a ∈ R`. Một số tài liệu đưa điều kiện có đơn vị vào ngay định nghĩa vành; một số tài liệu cho phép vành không có đơn vị. Ta sẽ phân biệt hai trường hợp để tránh nhầm lẫn.

Vành được gọi là **giao hoán** nếu phép nhân cũng giao hoán:

```text
ab = ba, với mọi a, b ∈ R
```

Không phải mọi vành đều có phép nhân giao hoán. Ví dụ, vành ma trận vuông có phép nhân kết hợp nhưng nói chung `AB ≠ BA`.

## 2. Các tính chất suy ra trong vành

Từ các tiên đề của vành, ta suy ra một số quy tắc quen thuộc:

- Phần tử không là duy nhất.
- Phần tử đối cộng của mỗi phần tử là duy nhất.
- `0a = a0 = 0` với mọi `a ∈ R`.
- `a(-b) = (-a)b = -(ab)`.
- `(-a)(-b) = ab`.

Ví dụ chứng minh `0a = 0`: do `0 + 0 = 0`, tính phân phối cho:

```text
0a = (0 + 0)a = 0a + 0a
```

Cộng phần tử đối của `0a` vào hai vế, ta được `0 = 0a`.

Nếu vành có đơn vị `1`, thì `(-1)a = -a`. Tuy nhiên, không được suy ra mọi phần tử khác `0` đều có nghịch đảo nhân; điều đó chỉ đúng trong trường hợp trường.

## 3. Ví dụ về vành

| Tập và phép toán | Loại cấu trúc | Giải thích |
|---|---|---|
| `(ℤ, +, ×)` | Vành giao hoán có đơn vị | Số nguyên đóng với cộng, trừ, nhân; đơn vị nhân là `1` |
| `(ℚ, +, ×)` | Vành giao hoán có đơn vị | Các số hữu tỉ đóng với hai phép toán và có đơn vị `1` |
| `(ℤₙ, +, ×)` với `n ≥ 2` | Vành giao hoán có đơn vị | Các lớp dư modulo `n` tạo thành vành với hai phép toán modulo |
| `R[x]` | Vành đa thức | Đa thức với hệ số trong vành `R`, cộng và nhân đa thức |
| `M₂(ℚ)` | Vành có đơn vị, không giao hoán | Ma trận vuông cấp 2 trên `ℚ`, cộng và nhân ma trận |

Vành số nguyên `(ℤ, +, ×)` là ví dụ quan trọng: phép nhân có đơn vị `1`, nhưng phần tử `2` không có nghịch đảo nhân trong `ℤ`, vì không có số nguyên `b` thỏa `2b = 1`.

## 4. Phần tử khả nghịch và ước của không

Hai khái niệm giúp phân biệt các loại vành là **phần tử khả nghịch** và **ước của không**.

### 4.1. Phần tử khả nghịch

Trong vành có đơn vị, phần tử `a` được gọi là **khả nghịch** (unit) nếu tồn tại `b ∈ R` sao cho:

```text
ab = ba = 1
```

`b` là nghịch đảo nhân của `a`, thường ký hiệu `a⁻¹`. Tập các phần tử khả nghịch được gọi là nhóm các đơn vị của vành.

Ví dụ:

- Trong `ℤ`, chỉ có `1` và `−1` là khả nghịch đối với phép nhân.
- Trong `ℚ`, mọi phần tử khác `0` đều khả nghịch.
- Trong `ℤ₈`, lớp dư `[3]` khả nghịch vì `[3][3] = [9] = [1]`.
- Trong `ℤ₈`, `[2]` không khả nghịch vì không có lớp dư `[b]` nào khiến `[2b] = [1]`.

### 4.2. Ước của không

Trong vành, phần tử `a ≠ 0` là **ước của không** nếu tồn tại `b ≠ 0` sao cho:

```text
ab = 0
```

Với vành không giao hoán, cần phân biệt ước của không bên trái và bên phải; ở đây ta tập trung vào vành giao hoán.

Ví dụ trong `ℤ₆`:

```text
[2] · [3] = [6] = [0] (mod 6)
```

`[2]` và `[3]` đều khác `[0]`, nhưng tích của chúng bằng `[0]`. Vì vậy chúng là các ước của không.

Ngược lại, trong `ℤ`, tích hai số nguyên khác `0` không thể bằng `0`. Do đó `ℤ` không có ước của không khác `0`.

### 4.3. Vì sao ước của không quan trọng?

Nếu một vành có ước của không, luật khử có thể thất bại. Từ `ab = ac`, ta không thể luôn kết luận `b = c`.

Trong `ℤ₆`, ta có:

```text
[2] · [1] = [2]
[2] · [4] = [8] = [2]
```

nhưng `[1] ≠ [4]`. Vì vậy không thể khử thừa số `[2]` trong phép nhân modulo `6`.

## 5. Miền nguyên

Trong quy ước của bài này, **miền nguyên** (integral domain) là một vành giao hoán có đơn vị `1 ≠ 0` và không có ước của không khác `0`.

Có thể viết điều kiện không có ước của không như sau:

```text
∀a, b ∈ R, ab = 0 ⇒ (a = 0 hoặc b = 0)
```

Đặc điểm này tương đương với luật khử trong miền nguyên:

```text
a ≠ 0 và ab = ac ⇒ b = c
```

**Chứng minh:** từ `ab = ac`, chuyển vế và dùng tính phân phối, ta có `a(b − c) = 0`. Vì `a ≠ 0` và miền nguyên không có ước của không, phải có `b − c = 0`, tức `b = c`.

Vành số nguyên `ℤ` là miền nguyên. Vành `ℤ₆` không phải miền nguyên vì `[2][3] = [0]` dù hai thừa số đều khác `0`.

Một số tài liệu định nghĩa miền nguyên mà không yêu cầu đơn vị nhân; bài này dùng quy ước phổ biến trong đại số hiện đại: miền nguyên là vành giao hoán có đơn vị khác `0` và không có ước của không.

## 6. Trường

Một **trường** (field) là một vành giao hoán có đơn vị `1 ≠ 0`, trong đó mọi phần tử khác `0` đều có nghịch đảo nhân.

Nói cách khác, nếu `F` là trường thì:

- `(F, +)` là nhóm giao hoán.
- `(F \ {0}, ×)` là nhóm giao hoán.
- Phép nhân phân phối đối với phép cộng.

Trong trường, phép chia cho phần tử khác `0` luôn thực hiện được:

```text
a / b = a · b⁻¹, với b ≠ 0
```

Không có phép chia cho `0`, vì `0` không có nghịch đảo nhân.

Ví dụ về trường:

- `ℚ`: trường số hữu tỉ.
- `ℝ`: trường số thực.
- `ℂ`: trường số phức.
- `ℤₚ` khi `p` là số nguyên tố: trường hữu hạn gồm `p` lớp dư.

`ℤ` là miền nguyên nhưng không phải trường vì `2` không có nghịch đảo nhân trong `ℤ`.

## 7. Quan hệ bao hàm giữa vành, miền nguyên và trường

Theo các quy ước đã chọn:

```text
Trường ⊂ Miền nguyên ⊂ Vành giao hoán có đơn vị
```

Mọi trường đều là miền nguyên vì nếu `ab = 0` và `a ≠ 0`, nhân hai vế với `a⁻¹` suy ra `b = 0`. Mọi miền nguyên đều là vành giao hoán có đơn vị theo định nghĩa.

Chiều ngược không luôn đúng:

- Không phải vành giao hoán có đơn vị nào cũng là miền nguyên: `ℤ₆` có ước của không.
- Không phải miền nguyên nào cũng là trường: `ℤ` không có nghịch đảo cho mọi phần tử khác `0`.

Ta có thể tóm tắt:

| Tính chất | Vành giao hoán có đơn vị | Miền nguyên | Trường |
|---|---:|---:|---:|
| Cộng tạo nhóm giao hoán | Có | Có | Có |
| Nhân kết hợp và giao hoán | Có | Có | Có |
| Có đơn vị `1 ≠ 0` | Có | Có | Có |
| Không có ước của không khác `0` | Không nhất thiết | Có | Có |
| Mọi phần tử khác `0` khả nghịch | Không nhất thiết | Không nhất thiết | Có |

## 8. Số học modulo và khi nào `ℤₙ` là trường

`ℤₙ` là tập các lớp dư modulo `n`, với phép cộng và nhân được thực hiện modulo `n`.

```text
[a] + [b] = [a + b]
[a] · [b] = [ab]
```

Với `n ≥ 2`, `ℤₙ` là vành giao hoán có đơn vị. Một lớp dư `[a]` có nghịch đảo nhân khi và chỉ khi:

```text
gcd(a, n) = 1
```

Do đó:

- Nếu `p` là số nguyên tố, mọi lớp dư khác `[0]` đều nguyên tố cùng nhau với `p`, nên đều có nghịch đảo. Vì vậy `ℤₚ` là trường.
- Nếu `n` là hợp số, tồn tại các số `a,b` nằm giữa `1` và `n−1` sao cho `n = ab`; khi đó `[a]` và `[b]` khác `[0]` nhưng `[a][b] = [0]`. Vì vậy `ℤₙ` có ước của không và không phải miền nguyên hay trường.

Vậy với `n ≥ 2`, `ℤₙ` là miền nguyên khi và chỉ khi `n` là số nguyên tố; tương đương, nó là trường khi và chỉ khi `n` là số nguyên tố.

### 8.1. Ví dụ trong `ℤ₇`

Vì `7` là số nguyên tố, mọi lớp dư khác `0` đều có nghịch đảo. Chẳng hạn:

```text
[3] · [5] = [15] = [1] (mod 7)
```

Vậy nghịch đảo của `[3]` modulo `7` là `[5]`.

### 8.2. Ví dụ trong `ℤ₈`

`8` là hợp số và:

```text
[2] · [4] = [8] = [0] (mod 8)
```

`[2]` và `[4]` đều khác `[0]`, nên `ℤ₈` có ước của không. Đồng thời `[2]` không có nghịch đảo nhân.

## 9. Đa thức trên vành và trường

Với một vành `R`, tập đa thức `R[x]` gồm các biểu thức hữu hạn dạng:

```text
a₀ + a₁x + a₂x² + ... + aₙxⁿ
```

trong đó các hệ số `aᵢ` thuộc `R`. Phép cộng đa thức được thực hiện theo hệ số cùng bậc; phép nhân dùng quy tắc phân phối và cộng các tích có cùng lũy thừa.

Nếu `R` là vành giao hoán có đơn vị thì `R[x]` cũng là vành giao hoán có đơn vị. Nếu `R` là miền nguyên thì `R[x]` là miền nguyên. Nếu `F` là trường thì `F[x]` là miền nguyên, nhưng nhìn chung không phải trường: đa thức `x` không có nghịch đảo là một đa thức trong `F[x]`, vì không tồn tại đa thức `g(x)` sao cho `xg(x) = 1`.

Ví dụ, `ℚ[x]` là miền nguyên nhưng không phải trường. Trong trường phân thức `ℚ(x)`, ta mở rộng để các phân thức như `1/x` cũng là phần tử khả nghịch.

## 10. Mọi miền nguyên hữu hạn đều là trường

Một kết quả hữu ích là: **mọi miền nguyên hữu hạn đều là trường**.

Giả sử `R` là miền nguyên hữu hạn và lấy một phần tử `a ≠ 0`. Xét hàm nhân với `a`:

```text
f: R → R
f(x) = ax
```

Hàm này đơn ánh. Thật vậy, nếu `f(x) = f(y)` thì `ax = ay`, tức `a(x − y) = 0`. Vì `a ≠ 0` và `R` không có ước của không, ta có `x − y = 0`, nên `x = y`.

Một hàm đơn ánh từ một tập hữu hạn vào chính nó cũng là toàn ánh. Do đó có một `x ∈ R` sao cho `f(x) = 1`, nghĩa là `ax = 1`. Vì vành giao hoán, `xa = 1` nữa. Vậy mọi phần tử khác `0` đều có nghịch đảo và `R` là trường.

Kết quả này giải thích vì sao mọi miền nguyên hữu hạn, chẳng hạn `ℤₚ` với `p` nguyên tố, đều là trường. Nó cũng cho thấy tính hữu hạn có thể biến điều kiện đơn ánh thành toàn ánh.

## 11. Ứng dụng trong khoa học máy tính

**Số học mật mã.** Các hệ mật mã dùng phép toán trên trường hữu hạn để thực hiện cộng, nhân và tìm nghịch đảo. Điều kiện mọi phần tử khác `0` có nghịch đảo giúp các phép biến đổi có thể đảo ngược và hỗ trợ xây dựng thuật toán.

**Mã sửa lỗi.** Nhiều mã khối và mã Reed–Solomon sử dụng đa thức trên trường hữu hạn. Các phép chia đa thức và giải hệ phương trình tuyến tính cần trường để mọi phần tử khác `0` đều có nghịch đảo.

**Đại số tuyến tính.** Không gian vector thường được xây dựng trên một trường như `ℚ`, `ℝ`, `ℂ` hoặc trường hữu hạn. Khả năng chia cho hệ số khác `0` giúp giải hệ tuyến tính và định nghĩa cơ sở, hạng, ma trận nghịch đảo.

**Tính toán modulo.** Việc phân biệt `ℤₙ` là trường hay chỉ là vành giúp dự đoán có thể khử thừa số, chia cho lớp dư khác `0` hoặc giải phương trình đồng dư hay không. Với modulo hợp số, không phải mọi lớp dư khác `0` đều khả nghịch.

## 12. Những lỗi thường gặp

1. **Cho rằng mọi vành đều có đơn vị:** có tài liệu cho phép vành không có đơn vị; cần đọc quy ước hoặc nêu rõ đang xét vành có đơn vị.
2. **Cho rằng phép nhân trong mọi vành giao hoán:** vành ma trận là ví dụ không giao hoán.
3. **Nhầm phần tử khác `0` với phần tử khả nghịch:** trong `ℤ`, số `2` khác `0` nhưng không có nghịch đảo nhân thuộc `ℤ`.
4. **Nhầm miền nguyên với trường:** miền nguyên không có ước của không, nhưng có thể thiếu nghịch đảo cho phần tử khác `0`.
5. **Coi `ℤₙ` luôn là trường:** điều này chỉ đúng khi `n` là số nguyên tố.
6. **Khử thừa số trong vành có ước của không:** từ `ab = ac` không thể kết luận `b = c` nếu chưa có điều kiện thích hợp.
7. **Cho rằng `F[x]` là trường khi `F` là trường:** `F[x]` là miền nguyên, nhưng đa thức `x` không có nghịch đảo đa thức.
8. **Quên điều kiện `1 ≠ 0`:** trường và miền nguyên theo quy ước bài này không phải vành chỉ có một phần tử với `0 = 1`.

## 13. Quy trình nhận diện cấu trúc

Khi được cho một tập với phép cộng và phép nhân, hãy kiểm tra theo thứ tự:

1. `(R,+)` có phải nhóm giao hoán không?
2. Phép nhân có đóng và kết hợp không?
3. Hai luật phân phối có đúng không? Nếu cần phân loại vành giao hoán, kiểm tra thêm `ab = ba`.
4. Có phần tử đơn vị `1` hay không? Nếu có, kiểm tra `1 ≠ 0`.
5. Có hai phần tử khác `0` nhân với nhau bằng `0` không? Nếu có, vành có ước của không.
6. Nếu vành giao hoán có đơn vị khác `0` và không có ước của không, đó là miền nguyên.
7. Nếu mọi phần tử khác `0` đều có nghịch đảo nhân, đó là trường.

Để chứng minh không có ước của không, cần lấy hai phần tử tùy ý và chứng minh tích bằng `0` buộc ít nhất một thừa số bằng `0`. Để bác bỏ, chỉ cần đưa ra một cặp ước của không khác `0`.

## 14. Tự kiểm tra

1. Một vành cần những phép toán và tính chất nào? Đáp án: phép cộng tạo nhóm giao hoán, phép nhân kết hợp và hai luật phân phối.
2. Vành giao hoán có bắt buộc có đơn vị theo mọi quy ước không? Không; một số tài liệu không yêu cầu đơn vị, nên cần nêu rõ quy ước.
3. Ước của không khác `0` là gì? Là phần tử `a ≠ 0` sao cho tồn tại `b ≠ 0` với `ab = 0`.
4. Vì sao `ℤ₆` không phải miền nguyên? Vì `[2][3] = [0]` trong khi `[2]` và `[3]` khác `[0]`.
5. Vì sao `ℤ` là miền nguyên nhưng không phải trường? Nó không có ước của không, nhưng `2` không có nghịch đảo nhân trong `ℤ`.
6. Khi nào `ℤₙ` là trường với `n ≥ 2`? Khi và chỉ khi `n` là số nguyên tố.
7. Vì sao miền nguyên cho phép khử thừa số khác `0`? Vì `a(b−c)=0` và `a≠0` buộc `b−c=0`.
8. Vì sao `F[x]` thường không phải trường? Vì đa thức `x` không có nghịch đảo thuộc `F[x]`.
9. Mọi miền nguyên hữu hạn có phải trường không? Có; phép nhân với một phần tử khác `0` là đơn ánh trên tập hữu hạn, nên toàn ánh và tạo ra nghịch đảo.

Vành, miền nguyên và trường được phân biệt chủ yếu bởi cấu trúc phép toán nhân. Vành cho phép cộng và nhân theo các tiên đề cơ bản; miền nguyên bổ sung tính không có ước của không; trường yêu cầu mọi phần tử khác `0` đều có nghịch đảo. Khi xác định đúng cấu trúc, ta biết được những phép biến đổi nào hợp lệ và có thể dùng công cụ đại số phù hợp trong thuật toán.
