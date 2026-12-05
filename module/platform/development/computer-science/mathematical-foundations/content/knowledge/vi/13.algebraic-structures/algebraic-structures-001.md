# Phép toán hai ngôi, tính đóng và các tính chất cơ bản

Trong module **Computer Science Mathematical Foundations**, cấu trúc đại số giúp mô tả các phép toán trên tập hợp bằng những quy tắc chính xác. Khi thiết kế hoặc phân tích một phép tính, ta cần biết phép toán có luôn tạo ra kết quả nằm trong tập đang xét hay không, thứ tự toán hạng có ảnh hưởng không, cách nhóm phép tính có làm đổi kết quả không, và có phần tử đặc biệt nào đóng vai trò đơn vị hoặc nghịch đảo không. Những câu hỏi này bắt đầu từ khái niệm **phép toán hai ngôi** và **tính đóng**.

## 1. Phép toán hai ngôi

Cho `S` là một tập hợp. Một **phép toán hai ngôi** trên `S` là một hàm:

```text
*: S × S → S
```

Với mỗi cặp có thứ tự `(a, b) ∈ S × S`, phép toán gán đúng một kết quả `a * b ∈ S`.

Ba điểm cần chú ý:

- Phép toán nhận **hai toán hạng** thuộc `S`.
- Cặp `(a, b)` có thứ tự; nói chung `a * b` có thể khác `b * a`.
- Kết quả phải thuộc `S`; yêu cầu này chính là tính đóng của phép toán trên `S`.

Ký hiệu `*` chỉ là tên đại diện cho phép toán. Trong các ví dụ, phép toán có thể là `+`, `×`, `max`, phép hợp tập hợp, phép giao tập hợp hoặc phép hợp thành hàm.

Ví dụ, phép cộng số nguyên là phép toán hai ngôi trên `ℤ`:

```text
+: ℤ × ℤ → ℤ
(a, b) ↦ a + b
```

Với mọi hai số nguyên `a`, `b`, tổng `a + b` vẫn là số nguyên.

## 2. Tính đóng

Một tập `S` **đóng đối với phép toán** `*` nếu:

```text
∀a, b ∈ S, a * b ∈ S
```

Nói cách khác, thực hiện phép toán trên hai phần tử thuộc `S` không tạo ra kết quả nằm ngoài `S`.

Tính đóng luôn gắn với cả tập đang xét lẫn phép toán. Một phép toán có thể đóng trên tập này nhưng không đóng trên tập khác.

### 2.1. Ví dụ đóng và không đóng

| Tập `S` | Phép toán | Đóng trên `S`? | Lý do |
|---|---|---:|---|
| `ℤ` | Cộng `+` | Có | Tổng hai số nguyên là số nguyên |
| `ℤ` | Trừ `−` | Có | Hiệu hai số nguyên là số nguyên |
| `ℕ₀ = {0,1,2,...}` | Trừ `−` | Không | `2 − 5 = −3` không thuộc `ℕ₀` |
| `ℤ` | Chia `÷` | Không | `1 ÷ 2` không phải số nguyên; chia cho `0` còn không xác định |
| `ℚ` | Nhân `×` | Có | Tích hai số hữu tỉ là số hữu tỉ |
| `ℚ \ {0}` | Chia `÷` | Có | Mẫu số khác `0`; thương của hai số hữu tỉ khác `0` vẫn hữu tỉ và khác `0` |

Ở dòng cuối, tập `ℚ \ {0}` loại số `0`, nên phép chia có nghĩa với mọi cặp phần tử và kết quả vẫn khác `0`. Vì vậy phép chia thực sự là phép toán hai ngôi trên tập này.

Ngược lại, phép chia trên toàn bộ `ℚ` không phải phép toán hai ngôi vì cặp có phần tử thứ hai bằng `0` không có kết quả.

### 2.2. Tính đóng của tập con

Giả sử `S` nằm trong một tập lớn hơn `U`, nơi phép toán `*` đã được xác định. Tập con `S` đóng đối với `*` nếu kết quả của hai phần tử trong `S` vẫn thuộc `S`.

Ví dụ, tập số nguyên chẵn:

```text
2ℤ = {2k | k ∈ ℤ}
```

đóng đối với phép cộng vì nếu `a = 2m` và `b = 2n`, thì:

```text
a + b = 2m + 2n = 2(m + n) ∈ 2ℤ
```

Tập số nguyên lẻ không đóng đối với phép cộng: tổng của hai số lẻ là số chẵn. Nhưng tập số nguyên lẻ đóng đối với phép nhân vì tích hai số lẻ vẫn lẻ.

### 2.3. Cách chứng minh tính đóng

Để chứng minh `S` đóng đối với `*`, hãy:

1. Lấy hai phần tử tùy ý `a, b ∈ S`.
2. Dùng định nghĩa của `S` và phép toán để biểu diễn `a * b`.
3. Chứng minh kết quả thỏa định nghĩa của `S`.

Để bác bỏ tính đóng, chỉ cần tìm một cặp `a, b ∈ S` sao cho `a * b ∉ S` hoặc phép toán không xác định trên cặp đó.

## 3. Tính giao hoán

Phép toán `*` trên `S` có tính **giao hoán** nếu:

```text
∀a, b ∈ S, a * b = b * a
```

Đổi thứ tự hai toán hạng không làm thay đổi kết quả.

Ví dụ:

- Phép cộng số nguyên giao hoán: `a + b = b + a`.
- Phép nhân số thực giao hoán: `ab = ba`.
- Phép trừ không giao hoán nói chung: `7 − 2 = 5`, còn `2 − 7 = −5`.
- Phép hợp và giao tập hợp giao hoán: `A ∪ B = B ∪ A`, `A ∩ B = B ∩ A`.

Giao hoán không phải điều kiện bắt buộc của phép toán hai ngôi. Phép nhân ma trận thường không giao hoán: có thể `AB ≠ BA`, thậm chí một trong hai tích có thể không xác định nếu kích thước ma trận không tương thích.

## 4. Tính kết hợp

Phép toán `*` có tính **kết hợp** nếu:

```text
∀a, b, c ∈ S, (a * b) * c = a * (b * c)
```

Thay đổi cách đặt dấu ngoặc khi kết hợp ba toán hạng không làm đổi kết quả. Tính kết hợp cho phép nhóm một chuỗi phép toán mà không phải thay đổi thứ tự các toán hạng.

Ví dụ:

- Phép cộng kết hợp: `(a + b) + c = a + (b + c)`.
- Phép nhân kết hợp: `(ab)c = a(bc)`.
- Phép trừ không kết hợp: `(9 − 5) − 2 = 2`, còn `9 − (5 − 2) = 6`.
- Phép hợp thành hàm kết hợp: `(h ∘ g) ∘ f = h ∘ (g ∘ f)` khi các miền và đối miền tương thích.

**Kết hợp không đồng nghĩa với giao hoán.** Phép nhân ma trận có tính kết hợp khi kích thước phù hợp, nhưng không giao hoán nói chung. Phép trừ có thể thực hiện trên số nguyên và đóng, nhưng không kết hợp.

## 5. Phần tử đơn vị

Phần tử `e ∈ S` là **phần tử đơn vị** của phép toán `*` nếu với mọi `a ∈ S`:

```text
e * a = a  và  a * e = a
```

Đây là đơn vị hai phía. Phép toán không giao hoán nên cần kiểm tra cả hai đẳng thức; chỉ có một phía chưa đủ.

Ví dụ:

| Phép toán | Tập | Phần tử đơn vị |
|---|---|---|
| Cộng `+` | `ℤ` | `0`, vì `0+a=a+0=a` |
| Nhân `×` | `ℤ` | `1`, vì `1a=a1=a` |
| Hợp `∪` | Tập các tập con của `U` | `∅`, vì `A∪∅=∅∪A=A` |
| Giao `∩` | Tập các tập con của `U` | `U`, vì `A∩U=U∩A=A` |
| Nối chuỗi | Các chuỗi trên bảng chữ cái | Chuỗi rỗng `ε` |

Phần tử đơn vị nếu tồn tại thì duy nhất. Thật vậy, nếu `e` và `e'` đều là đơn vị thì:

```text
e = e * e' = e'
```

Do đó `e = e'`.

## 6. Phần tử nghịch đảo

Giả sử phép toán có phần tử đơn vị `e`. Phần tử `b ∈ S` là **nghịch đảo hai phía** của `a ∈ S` nếu:

```text
a * b = e  và  b * a = e
```

Trong phép cộng, người ta thường gọi `b` là phần tử đối của `a`; trong phép nhân, thường gọi là nghịch đảo nhân.

Ví dụ:

- Trong `(ℤ, +)`, phần tử đối của `a` là `−a`, vì `a + (−a) = (−a) + a = 0`.
- Trong `(ℚ \ {0}, ×)`, nghịch đảo nhân của `a` là `1/a`.
- Trong `(ℤ, ×)`, không phải phần tử nào cũng có nghịch đảo thuộc `ℤ`; chẳng hạn `2` không có số nguyên `b` sao cho `2b = 1`.

Với một phép toán không giao hoán, cần kiểm tra cả nghịch đảo trái và nghịch đảo phải. Trong cấu trúc nhóm, tính kết hợp bảo đảm nghịch đảo hai phía là duy nhất.

## 7. Phần tử hấp thụ và tính lũy đẳng

### 7.1. Phần tử hấp thụ

Phần tử `z ∈ S` là **hấp thụ** nếu:

```text
z * a = z  và  a * z = z
```

Ví dụ, `0` là phần tử hấp thụ của phép nhân trên số nguyên vì `0a = a0 = 0`. Tập rỗng là phần tử hấp thụ của phép giao trên họ tập con của `U`, vì `A ∩ ∅ = ∅`.

### 7.2. Tính lũy đẳng

Phép toán có tính **lũy đẳng** nếu:

```text
∀a ∈ S, a * a = a
```

Ví dụ, phép hợp và phép giao đều lũy đẳng: `A ∪ A = A` và `A ∩ A = A`. Phép cộng trên số nguyên không lũy đẳng nói chung vì `a + a` không luôn bằng `a`.

Tính lũy đẳng thường hữu ích khi một thao tác có thể được lặp lại mà không làm thay đổi kết quả sau lần đầu, chẳng hạn hợp nhất một tập quyền với chính nó hoặc áp dụng lại một phép chuẩn hóa đã đạt trạng thái ổn định.

## 8. Tính phân phối giữa hai phép toán

Khi một tập có hai phép toán, ta có thể xem xét tính **phân phối**. Phép `*` phân phối đối với phép `+` nếu thỏa cả hai đẳng thức tương ứng:

```text
a * (b + c) = (a * b) + (a * c)
(b + c) * a = (b * a) + (c * a)
```

Trong cấu trúc không giao hoán, cần phân biệt phân phối trái và phân phối phải; không thể tự động suy ra một phía từ phía còn lại.

Ví dụ trên số nguyên, phép nhân phân phối đối với phép cộng:

```text
3 × (4 + 5) = 3 × 4 + 3 × 5
27 = 12 + 15
```

Với tập hợp, giao phân phối đối với hợp và hợp phân phối đối với giao:

```text
A ∩ (B ∪ C) = (A ∩ B) ∪ (A ∩ C)
A ∪ (B ∩ C) = (A ∪ B) ∩ (A ∪ C)
```

Luật phân phối là nền tảng cho việc biến đổi biểu thức đại số, biểu thức Boolean và các truy vấn tập hợp.

## 9. Bảng tổng hợp các tính chất

Với phép toán hai ngôi `*` trên `S`, các tính chất cơ bản có thể tóm tắt:

| Tính chất | Điều kiện |
|---|---|
| Đóng | `a,b∈S ⇒ a*b∈S` |
| Giao hoán | `a*b=b*a` |
| Kết hợp | `(a*b)*c=a*(b*c)` |
| Đơn vị | `e*a=a*e=a` |
| Nghịch đảo | `a*b=b*a=e` với phần tử `b` phù hợp |
| Hấp thụ | `z*a=a*z=z` |
| Lũy đẳng | `a*a=a` |
| Phân phối | Một phép toán phân phối trái/phải đối với phép toán khác |

Không phải phép toán nào cũng có tất cả các tính chất. Khi mô tả một cấu trúc đại số, ta nêu chính xác những tính chất được thỏa mãn thay vì mặc định chúng luôn đúng.

## 10. Từ phép toán đến cấu trúc đại số

Một số cấu trúc đại số được định nghĩa bằng cách kết hợp các tính chất của phép toán:

- **Nửa nhóm (semigroup):** tập không rỗng cùng một phép toán hai ngôi có tính kết hợp.
- **Monoid:** nửa nhóm có thêm phần tử đơn vị.
- **Nhóm (group):** monoid mà mọi phần tử đều có nghịch đảo hai phía.
- **Nhóm giao hoán (Abelian group):** nhóm có thêm tính giao hoán.

Ví dụ:

| Cấu trúc | Phép toán | Tính chất chính |
|---|---|---|
| `(ℤ, +)` | Cộng | Kết hợp, giao hoán, đơn vị `0`, mọi phần tử có đối |
| `(ℕ₀, +)` | Cộng | Kết hợp, giao hoán, đơn vị `0`; không phải nhóm vì phần tử dương không có đối trong `ℕ₀` |
| `(ℤ, ×)` | Nhân | Kết hợp, giao hoán, đơn vị `1`; không phải nhóm vì không phải mọi phần tử có nghịch đảo trong `ℤ` |
| Chuỗi trên bảng chữ cái | Nối chuỗi | Kết hợp, đơn vị là chuỗi rỗng; không giao hoán nói chung |

Những cấu trúc này cho phép ta suy luận về phép toán dựa trên các tiên đề, không cần xét riêng từng giá trị.

## 11. Ví dụ phân tích một phép toán cụ thể

Xét tập `S = ℤ` với phép toán:

```text
a * b = a + b + 1
```

Ta kiểm tra các tính chất:

**Đóng:** với `a, b ∈ ℤ`, `a + b + 1 ∈ ℤ`, nên phép toán đóng.

**Giao hoán:**

```text
a * b = a + b + 1 = b + a + 1 = b * a
```

**Kết hợp:**

```text
(a * b) * c
= (a + b + 1) + c + 1
= a + b + c + 2

a * (b * c)
= a + (b + c + 1) + 1
= a + b + c + 2
```

Hai vế bằng nhau, nên phép toán kết hợp.

**Đơn vị:** tìm `e` sao cho `a * e = a`:

```text
a + e + 1 = a
e = -1
```

Kiểm tra phía còn lại: `e * a = -1 + a + 1 = a`. Vậy đơn vị là `−1`.

**Nghịch đảo:** với `a`, cần tìm `b` sao cho:

```text
a * b = -1
a + b + 1 = -1
b = -a - 2
```

`b` là số nguyên với mọi `a ∈ ℤ`; do phép toán giao hoán, đây cũng là nghịch đảo phía còn lại. Vì vậy cấu trúc này là một nhóm giao hoán.

Ví dụ này cho thấy một phép toán có hình thức khác phép cộng thông thường vẫn có thể tạo thành một nhóm nếu thỏa các tiên đề tương ứng.

## 12. Ứng dụng trong khoa học máy tính

**Phép hợp nhất tập quyền.** Hợp `∪` đóng trên tập các tập con của một tập nền, có tính giao hoán, kết hợp và lũy đẳng; tập rỗng là đơn vị. Các tính chất này giúp gộp quyền từ nhiều vai trò mà không phụ thuộc thứ tự gộp.

**Nối chuỗi và ghép luồng dữ liệu.** Nối chuỗi đóng trên tập mọi chuỗi, kết hợp và có chuỗi rỗng làm đơn vị, nhưng không giao hoán. Vì phép toán kết hợp, một chuỗi có thể được chia thành nhiều phần và ghép theo nhóm khác nhau mà vẫn giữ nguyên kết quả.

**Ma trận và biến đổi tuyến tính.** Cộng ma trận cùng kích thước tạo thành nhóm giao hoán; nhân ma trận vuông có tính kết hợp và có ma trận đơn vị. Phép nhân ma trận không giao hoán nói chung, nên thứ tự áp dụng các phép biến đổi có ý nghĩa.

**Biểu thức Boolean.** Phép AND và OR đều giao hoán, kết hợp và lũy đẳng. Chúng phân phối đối với nhau và có các phần tử đơn vị khác nhau: `true` là đơn vị của AND, `false` là đơn vị của OR.

**Thiết kế API và xử lý dữ liệu.** Khi một phép gộp được chứng minh có tính kết hợp, hệ thống có thể chia dữ liệu thành các lô, tính kết quả từng lô rồi gộp lại. Nếu phép toán còn giao hoán, thứ tự xử lý các lô cũng có thể thay đổi mà không làm đổi kết quả. Tính đóng bảo đảm kết quả trung gian vẫn thuộc kiểu hoặc miền dữ liệu dự kiến.

## 13. Cách kiểm tra một phép toán

Khi được cho tập `S` và một quy tắc `*`, hãy kiểm tra theo trình tự:

1. **Xác định miền:** phép toán có được định nghĩa cho mọi cặp trong `S × S` không?
2. **Kiểm tra tính đóng:** kết quả có luôn thuộc `S` không?
3. **Kiểm tra giao hoán:** so sánh `a*b` với `b*a` cho hai phần tử tùy ý.
4. **Kiểm tra kết hợp:** khai triển `(a*b)*c` và `a*(b*c)`.
5. **Tìm đơn vị:** giải đồng thời `e*a=a` và `a*e=a` với mọi `a`.
6. **Tìm nghịch đảo:** sau khi xác định đơn vị `e`, giải `a*b=e` và `b*a=e`.
7. **Kiểm tra tính chất bổ sung:** hấp thụ, lũy đẳng, phân phối hoặc khử nếu bài toán yêu cầu.

Để bác bỏ một tính chất phổ quát, chỉ cần một phản ví dụ. Để chứng minh, cần lập luận cho phần tử tùy ý trong miền.

## 14. Những lỗi thường gặp

1. **Chỉ kiểm tra vài cặp phần tử rồi kết luận đóng:** ví dụ hữu hạn không thay thế được chứng minh với mọi cặp.
2. **Quên phép toán phải được định nghĩa trên mọi cặp:** phép chia trên `ℚ` không phải phép toán hai ngôi vì chia cho `0` không xác định.
3. **Nhầm đóng với giao hoán hoặc kết hợp:** đây là các tính chất độc lập; phép trừ trên `ℤ` đóng nhưng không giao hoán và không kết hợp.
4. **Chỉ kiểm tra đơn vị một phía:** trong phép toán không giao hoán, cần xác nhận cả `e*a=a` lẫn `a*e=a`.
5. **Cho rằng mọi phần tử đều có nghịch đảo:** điều này chỉ được yêu cầu trong nhóm, không phải mọi monoid.
6. **Nhầm phần tử đơn vị với phần tử hấp thụ:** đơn vị không làm đổi phần tử; hấp thụ làm kết quả trở thành chính nó.
7. **Coi kết hợp đồng nghĩa giao hoán:** kết hợp đổi cách đặt ngoặc, còn giao hoán đổi thứ tự toán hạng.
8. **Bỏ qua tập đang xét:** phép toán có thể đóng trên `ℤ` nhưng không đóng trên `ℕ₀`; mọi kết luận phải nêu rõ miền.

## 15. Tự kiểm tra

1. Phép toán hai ngôi trên `S` có dạng hàm nào? Đáp án: `*: S × S → S`.
2. Tính đóng yêu cầu điều gì? Đáp án: với mọi `a,b ∈ S`, kết quả `a*b` cũng thuộc `S`.
3. Phép trừ có đóng trên `ℤ` không? Có; hiệu của hai số nguyên vẫn là số nguyên.
4. Phép trừ có đóng trên `ℕ₀` không? Không; ví dụ `2−5=−3` nằm ngoài `ℕ₀`.
5. Giao hoán và kết hợp khác nhau thế nào? Giao hoán đổi thứ tự toán hạng; kết hợp đổi cách đặt ngoặc.
6. Phần tử đơn vị phải thỏa những đẳng thức nào? `e*a=a` và `a*e=a` với mọi `a`.
7. Vì sao `(ℤ, ×)` không phải nhóm? Vì các số nguyên như `2` không có nghịch đảo nhân thuộc `ℤ`.
8. Nối chuỗi có giao hoán không? Không nói chung, vì `"ab" + "c"` khác `"c" + "ab"`.
9. Nếu một phép gộp có tính kết hợp, điều đó hữu ích gì? Có thể chia dữ liệu thành các nhóm, tính từng nhóm rồi gộp mà không phụ thuộc cách đặt ngoặc.

Phép toán hai ngôi là nền tảng để xây dựng cấu trúc đại số. Hãy bắt đầu bằng việc xác định tập và kiểm tra tính đóng, sau đó mới xét giao hoán, kết hợp, đơn vị, nghịch đảo và các tính chất khác. Khi biết chính xác những quy tắc nào đúng, ta có thể biến đổi biểu thức, tổ chức phép tính và thiết kế thuật toán một cách có cơ sở.
