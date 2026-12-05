# Bước cơ sở, giả thiết quy nạp và bước chuyển

Trong module **Computer Science Mathematical Foundations**, quy nạp toán học là phương pháp chứng minh một mệnh đề đúng với mọi số nguyên trong một miền liên tiếp, thường là mọi số tự nhiên từ một giá trị bắt đầu. Phương pháp này có ba thành phần gắn chặt với nhau: bước cơ sở, giả thiết quy nạp và bước chuyển. Hiểu đúng vai trò của từng phần giúp ta chứng minh công thức tổng, tính chất chia hết, cũng như tính đúng đắn của thuật toán đệ quy và vòng lặp.

## 1. Nguyên lý quy nạp toán học

Giả sử `P(n)` là một mệnh đề phụ thuộc vào số nguyên `n`, và ta muốn chứng minh `P(n)` đúng với mọi `n ≥ n₀`, trong đó `n₀` là số nguyên bắt đầu của miền xét. Nguyên lý quy nạp phát biểu rằng nếu thỏa mãn hai điều kiện:

1. **Bước cơ sở:** `P(n₀)` đúng.
2. **Bước chuyển:** với mọi số nguyên `k ≥ n₀`, nếu `P(k)` đúng thì `P(k + 1)` cũng đúng.

thì có thể kết luận:

```text
∀n ≥ n₀, P(n)
```

Ý tưởng có thể hình dung như một dãy mắt xích: bước cơ sở xác nhận mắt xích đầu tiên; bước chuyển bảo đảm mỗi mắt xích đúng kéo theo mắt xích kế tiếp cũng đúng. Vì vậy mọi mắt xích bắt đầu từ `n₀` đều đúng.

Điều kiện thứ hai thường được viết:

```text
∀k ≥ n₀, P(k) ⇒ P(k + 1)
```

Đây là một phát biểu tổng quát về mọi `k` trong miền. Ta không cần kiểm tra riêng từng số vô hạn; ta chứng minh một quy tắc chuyển tiếp áp dụng được cho một số nguyên tùy ý `k`.

## 2. Bước cơ sở

Bước cơ sở xác nhận mệnh đề đúng tại giá trị đầu tiên của miền cần chứng minh. Nếu miền bắt đầu từ `n₀ = 1`, ta kiểm tra `P(1)`. Nếu miền bắt đầu từ `n₀ = 0`, ta phải kiểm tra `P(0)`.

Ví dụ, muốn chứng minh công thức:

```text
1 + 2 + ... + n = n(n + 1) / 2
```

với mọi `n ≥ 1`, bước cơ sở là thay `n = 1`:

```text
Vế trái = 1
Vế phải = 1(1 + 1) / 2 = 1
```

Hai vế bằng nhau, nên `P(1)` đúng.

Không được bỏ qua bước cơ sở. Một quy tắc chuyển tiếp có thể đúng nhưng không bảo đảm mệnh đề đúng nếu điểm bắt đầu sai. Chẳng hạn, mệnh đề `P(n): n > 0` có tính chất “nếu `P(k)` thì `P(k + 1)`”, nhưng nếu xét miền bắt đầu từ `n₀ = 0`, bước cơ sở `P(0)` sai. Vì thế không thể kết luận `P(n)` đúng với mọi `n ≥ 0`.

### Chọn đúng điểm bắt đầu

Giá trị `n₀` phải khớp với miền mà đề bài yêu cầu và miền mà công thức có nghĩa. Một số lưu ý:

- Nếu đề bài nói “với mọi `n ≥ 1`”, kiểm tra `P(1)`.
- Nếu đề bài nói “với mọi `n ≥ 0`”, kiểm tra `P(0)`.
- Nếu công thức chỉ có nghĩa từ một giá trị nhất định, không được tự mở rộng kết luận về các giá trị nhỏ hơn.
- Nếu quan hệ truy hồi phụ thuộc vào hai giá trị trước, có thể cần hai hoặc nhiều trường hợp cơ sở.

## 3. Giả thiết quy nạp

Trong bước chuyển, ta chọn một số nguyên `k` tùy ý thuộc miền đang xét và **giả sử tạm thời** `P(k)` đúng. Giả sử này được gọi là **giả thiết quy nạp** (inductive hypothesis).

```text
Giả thiết quy nạp: P(k) đúng
```

Giả thiết quy nạp là điểm tựa để chứng minh `P(k + 1)`. Nó không phải kết luận cuối cùng, cũng không có nghĩa ta được giả sử điều cần chứng minh đúng với mọi số.

Ví dụ với công thức tổng:

```text
P(k): 1 + 2 + ... + k = k(k + 1) / 2
```

Trong bước chuyển, ta giả sử:

```text
1 + 2 + ... + k = k(k + 1) / 2
```

Ta cần dùng đẳng thức này để suy ra công thức tương ứng khi tổng có thêm số hạng `k + 1`.

### Phân biệt giả thiết quy nạp và điều cần chứng minh

- Giả thiết quy nạp nói về `k`: `P(k)`.
- Mục tiêu của bước chuyển nói về số kế tiếp: `P(k + 1)`.
- Kết luận của toàn bộ chứng minh nói về mọi `n ≥ n₀`.

Không được bắt đầu bước chuyển bằng cách giả sử `P(k + 1)` đúng, vì như vậy ta đã giả sử chính điều cần chứng minh ở bước đó.

## 4. Bước chuyển

Bước chuyển (inductive step) chứng minh rằng với một số nguyên `k` bất kỳ trong miền, mệnh đề `P(k)` kéo theo `P(k + 1)`:

```text
P(k) ⇒ P(k + 1)
```

Cách thực hiện thường gồm:

1. Chọn `k ≥ n₀` tùy ý.
2. Giả sử `P(k)` đúng.
3. Viết rõ `P(k + 1)` cần chứng minh.
4. Dùng giả thiết quy nạp, định nghĩa và các phép biến đổi hợp lệ để suy ra mục tiêu.
5. Kết luận `P(k + 1)` đúng.

Vì `k` được chọn tùy ý, ta đã chứng minh quy tắc chuyển tiếp đúng với mọi `k ≥ n₀`.

## 5. Ví dụ đầy đủ: chứng minh công thức tổng từ 1 đến n

Ta chứng minh với mọi số nguyên `n ≥ 1`:

```text
1 + 2 + ... + n = n(n + 1) / 2
```

Đặt:

```text
P(n): 1 + 2 + ... + n = n(n + 1) / 2
```

**Bước cơ sở:**

Với `n = 1`, vế trái bằng `1`; vế phải bằng `1(1 + 1)/2 = 1`. Vậy `P(1)` đúng.

**Giả thiết quy nạp:**

Chọn `k ≥ 1` tùy ý và giả sử `P(k)` đúng, nghĩa là:

```text
1 + 2 + ... + k = k(k + 1) / 2
```

**Bước chuyển:**

Ta cần chứng minh `P(k + 1)`:

```text
1 + 2 + ... + k + (k + 1)
= (k + 1)(k + 2) / 2
```

Từ giả thiết quy nạp:

```text
1 + 2 + ... + k + (k + 1)
= k(k + 1) / 2 + (k + 1)
= (k + 1)(k / 2 + 1)
= (k + 1)(k + 2) / 2
```

Đây chính là công thức cần chứng minh cho `k + 1`. Vậy `P(k) ⇒ P(k + 1)`.

**Kết luận:**

Vì `P(1)` đúng và `P(k) ⇒ P(k + 1)` đúng với mọi `k ≥ 1`, theo nguyên lý quy nạp toán học, công thức đúng với mọi số nguyên `n ≥ 1`.

## 6. Ví dụ khác: tổng n số lẻ đầu tiên

Ta chứng minh:

```text
1 + 3 + 5 + ... + (2n - 1) = n², với n ≥ 1
```

Đặt `P(n)` là đẳng thức trên.

**Bước cơ sở:** với `n = 1`, vế trái bằng `1` và vế phải bằng `1² = 1`. Do đó `P(1)` đúng.

**Giả thiết quy nạp:** giả sử với một `k ≥ 1` bất kỳ:

```text
1 + 3 + ... + (2k - 1) = k²
```

**Bước chuyển:** số hạng lẻ tiếp theo là `2(k + 1) - 1 = 2k + 1`. Khi cộng số hạng này vào tổng:

```text
1 + 3 + ... + (2k - 1) + (2k + 1)
= k² + 2k + 1       (theo giả thiết quy nạp)
= (k + 1)²
```

Vậy `P(k + 1)` đúng. Từ bước cơ sở và bước chuyển, đẳng thức đúng với mọi `n ≥ 1`.

Ví dụ này minh họa cách nhận ra phần thay đổi giữa `P(k)` và `P(k + 1)`: chỉ cần thêm đúng một số hạng mới.

## 7. Ví dụ về tính chia hết

Ta chứng minh `3^n - 1` là số chẵn với mọi số nguyên `n ≥ 0`.

Đặt `P(n): 3ⁿ - 1` chia hết cho `2`.

**Bước cơ sở:** với `n = 0`, `3⁰ - 1 = 0`, mà `0` chia hết cho `2`. Vậy `P(0)` đúng.

**Giả thiết quy nạp:** giả sử `P(k)` đúng, tức tồn tại số nguyên `m` sao cho:

```text
3^k - 1 = 2m
```

**Bước chuyển:**

```text
3^(k + 1) - 1
= 3 · 3^k - 1
= 3(3^k - 1) + 2
= 3 · 2m + 2
= 2(3m + 1)
```

Vì `3m + 1` là số nguyên, `3^(k + 1) - 1` chia hết cho `2`. Do đó `P(k + 1)` đúng.

Kết luận, `3^n - 1` là số chẵn với mọi `n ≥ 0`.

## 8. Vì sao ba thành phần phải đi cùng nhau?

Ba thành phần có chức năng khác nhau:

| Thành phần | Câu hỏi cần trả lời | Thiếu thành phần sẽ dẫn đến |
|---|---|---|
| Bước cơ sở | Mệnh đề đúng ở điểm bắt đầu chưa? | Không có điểm đầu để khởi động chuỗi suy luận |
| Giả thiết quy nạp | Ta được phép tạm giả sử điều gì ở `k`? | Không có điểm tựa rõ ràng để suy ra trường hợp kế tiếp |
| Bước chuyển | Từ `P(k)` có suy ra được `P(k + 1)` không? | Không bảo đảm mệnh đề tiếp tục đúng ở các giá trị sau |

Chỉ kiểm tra vài giá trị đầu không chứng minh được một mệnh đề trên miền vô hạn. Ngược lại, chỉ chứng minh bước chuyển mà bỏ bước cơ sở cũng không đủ. Kết luận quy nạp chỉ hợp lệ khi cả hai điều kiện của nguyên lý đều được xác nhận.

## 9. Quy nạp mạnh và nhiều bước cơ sở

Trong **quy nạp mạnh**, thay vì chỉ giả sử `P(k)` đúng, ta giả sử mọi trường hợp từ điểm bắt đầu đến `k` đều đúng:

```text
P(n₀), P(n₀ + 1), ..., P(k)
```

Sau đó dùng các giả thiết này để chứng minh `P(k + 1)`. Cách này hữu ích khi trường hợp kế tiếp phụ thuộc vào nhiều trường hợp trước đó, chẳng hạn chứng minh tính chất của dãy Fibonacci hoặc một số thuật toán phân rã bài toán.

Nếu bước chuyển cần hai giá trị trước, có thể phải chứng minh hai bước cơ sở liên tiếp, ví dụ `P(0)` và `P(1)`, rồi chứng minh từ `P(k)` và `P(k + 1)` suy ra `P(k + 2)`. Số bước cơ sở phải đủ để khởi động đúng quy tắc truy hồi.

Quy nạp mạnh và quy nạp đơn giản có sức mạnh tương đương về khả năng chứng minh các mệnh đề trên số tự nhiên, nhưng mỗi dạng có thể thuận tiện hơn cho một cấu trúc bài toán cụ thể.

## 10. Liên hệ với thuật toán và bất biến vòng lặp

Quy nạp xuất hiện tự nhiên khi phân tích thuật toán theo kích thước đầu vào hoặc số lần lặp.

**Thuật toán đệ quy:** để chứng minh một hàm đệ quy đúng, ta thường chứng minh trường hợp nhỏ nhất (base case), sau đó giả sử lời gọi với đầu vào nhỏ hơn đã đúng và chứng minh lời gọi hiện tại trả kết quả đúng. Cấu trúc này tương tự bước cơ sở và bước chuyển của quy nạp.

Ví dụ, với hàm tính giai thừa:

```java
long factorial(int n) {
    if (n == 0) return 1;
    return n * factorial(n - 1);
}
```

Ta có thể chứng minh hàm trả `n!` với mọi số nguyên `n ≥ 0`: trường hợp `n = 0` trả `1 = 0!`; với `n > 0`, giả sử lời gọi `factorial(n - 1)` trả `(n - 1)!`, thì hàm trả `n × (n - 1)! = n!`. Lập luận này cần thêm giả thiết rằng đầu vào hợp lệ và lời gọi đệ quy kết thúc.

**Vòng lặp:** bất biến vòng lặp là một mệnh đề cần đúng trước và sau mỗi lần lặp. Ta thường chứng minh:

1. Bất biến đúng trước lần lặp đầu tiên (khởi tạo).
2. Nếu bất biến đúng trước một lần lặp và điều kiện lặp cho phép thực hiện thân vòng lặp, nó vẫn đúng sau lần lặp đó (duy trì).
3. Khi vòng lặp kết thúc, kết hợp bất biến với điều kiện dừng để suy ra kết quả mong muốn.

Đây là cách dùng lập luận kiểu quy nạp theo số lần lặp. Bước khởi tạo tương ứng với bước cơ sở; bước duy trì tương ứng với bước chuyển. Cần phân biệt bất biến với điều kiện kết thúc: bất biến mô tả điều luôn giữ đúng, còn điều kiện kết thúc cho biết khi nào vòng lặp dừng.

## 11. Những lỗi thường gặp

1. **Chọn sai điểm bắt đầu:** chứng minh `P(1)` nhưng lại kết luận cho mọi `n ≥ 0`.
2. **Quên bước cơ sở:** có bước chuyển đúng vẫn chưa đủ để kết luận toàn bộ dãy mệnh đề đúng.
3. **Giả sử điều cần chứng minh:** trong bước chuyển, giả sử `P(k)` chứ không phải `P(k + 1)`.
4. **Không nêu rõ giả thiết quy nạp:** cần viết chính xác biểu thức `P(k)` đang được giả sử.
5. **Không chứng minh được bước chuyển tổng quát:** kiểm tra `k = 1`, `2`, `3` không thay thế được chứng minh với `k` tùy ý.
6. **Biến đổi sai số hạng kế tiếp:** khi chuyển từ `P(k)` sang `P(k + 1)`, phải xác định chính xác phần mới được thêm hoặc thay đổi.
7. **Bỏ qua điều kiện miền:** nếu `k ≥ n₀`, mọi phép chia, căn hoặc thao tác trong chứng minh phải hợp lệ trên miền đó.
8. **Thiếu trường hợp cơ sở cho truy hồi nhiều bước:** nếu `P(k + 2)` phụ thuộc vào cả `P(k)` và `P(k + 1)`, một trường hợp cơ sở thường không đủ.

## 12. Quy trình viết một chứng minh quy nạp

Trước khi viết, hãy xác định rõ:

- Mệnh đề `P(n)` cần chứng minh là gì?
- Miền của `n` bắt đầu từ giá trị nào?
- Công thức hoặc thuật toán thay đổi ra sao khi chuyển từ `k` sang `k + 1`?
- Bước chuyển cần giả thiết quy nạp nào?
- Có cần nhiều bước cơ sở hay quy nạp mạnh không?

Khi trình bày, nên dùng cấu trúc nhất quán:

```text
Đặt P(n) là ... với n ≥ n₀.

Bước cơ sở:
Kiểm tra P(n₀).

Giả thiết quy nạp:
Giả sử P(k) đúng với k ≥ n₀.

Bước chuyển:
Từ giả thiết quy nạp, chứng minh P(k + 1).

Kết luận:
Theo nguyên lý quy nạp, P(n) đúng với mọi n ≥ n₀.
```

## 13. Tự kiểm tra

1. Muốn chứng minh `P(n)` đúng với mọi `n ≥ 1`, bước cơ sở cần kiểm tra trường hợp nào? Đáp án: `P(1)`.
2. Trong bước chuyển, ta giả sử điều gì? Đáp án: `P(k)` đúng với một `k` tùy ý thuộc miền, rồi chứng minh `P(k + 1)`.
3. Vì sao không được giả sử `P(k + 1)` ngay từ đầu? Vì đó chính là điều cần chứng minh của bước chuyển.
4. Chứng minh bước chuyển nhưng bỏ bước cơ sở có đủ không? Không, vì không có trường hợp đầu tiên được xác nhận.
5. Nếu một dãy truy hồi cần hai giá trị trước để tính giá trị tiếp theo, cần lưu ý gì? Có thể cần hai bước cơ sở và giả thiết quy nạp đủ mạnh.
6. Bất biến vòng lặp liên hệ với quy nạp như thế nào? Khởi tạo tương ứng bước cơ sở; duy trì tương ứng bước chuyển qua mỗi lần lặp.

Quy nạp toán học là một khuôn mẫu chứng minh chặt chẽ: xác nhận trường hợp đầu, giả sử một trường hợp tùy ý đúng và chứng minh trường hợp kế tiếp cũng đúng. Khi viết đủ và đúng ba thành phần — bước cơ sở, giả thiết quy nạp, bước chuyển — ta có thể suy ra mệnh đề đúng trên toàn bộ miền số nguyên liên tiếp đã xác định.
