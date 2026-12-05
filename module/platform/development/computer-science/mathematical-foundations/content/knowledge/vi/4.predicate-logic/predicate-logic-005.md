# Phủ định phát biểu có lượng từ

Trong module **Computer Science Mathematical Foundations**, logic vị từ giúp diễn đạt các thuộc tính của đối tượng và mối quan hệ giữa chúng. Khi đặc tả dữ liệu hoặc chứng minh một thuật toán, ta thường gặp những câu như “mọi phần tử đều hợp lệ” hay “tồn tại một đường đi thỏa điều kiện”. Để kiểm tra một phát biểu như vậy, cần biết cách phủ định chính xác các lượng từ phổ quát và tồn tại. Quy tắc cốt lõi là: phủ định lượng từ phổ quát thành lượng từ tồn tại, phủ định lượng từ tồn tại thành lượng từ phổ quát, đồng thời phủ định mệnh đề bên trong.

## 1. Lượng từ và miền xác định

Logic mệnh đề xem một câu như một đơn vị đúng hoặc sai. Logic vị từ đi xa hơn bằng cách mô tả thuộc tính của một biến. Ví dụ, `Even(x)` có thể biểu thị “x là số chẵn”. Khi chưa biết `x` là số nào, `Even(x)` là một **vị từ**; khi thay một giá trị cụ thể vào, ta nhận được một mệnh đề có giá trị chân lý.

Hai lượng từ cơ bản:

- **Lượng từ phổ quát `∀`**: đọc là “với mọi” hoặc “tất cả”. `∀x P(x)` khẳng định `P(x)` đúng với mọi `x` trong miền đang xét.
- **Lượng từ tồn tại `∃`**: đọc là “tồn tại ít nhất một”. `∃x P(x)` khẳng định có ít nhất một `x` trong miền khiến `P(x)` đúng.

**Miền xác định** là tập các giá trị mà biến được phép nhận. Cùng một biểu thức có thể đổi giá trị chân lý khi đổi miền. Chẳng hạn, `∃x (x² = 2)` sai trên miền số nguyên nhưng đúng trên miền số thực.

Ví dụ, đặt miền `D = {1, 2, 3, 4}` và `P(x): x > 2`. Khi đó:

```text
∀x ∈ D, P(x)     Sai
∃x ∈ D, P(x)     Đúng
```

Phát biểu phổ quát sai vì `1` và `2` không lớn hơn `2`. Phát biểu tồn tại đúng vì có các phần tử `3` và `4` thỏa điều kiện.

## 2. Phủ định lượng từ phổ quát

Phủ định của câu “mọi đối tượng đều có tính chất P” là “có ít nhất một đối tượng không có tính chất P”. Ký hiệu:

```text
¬(∀x ∈ D, P(x))  ⇔  ∃x ∈ D, ¬P(x)
```

Để bác bỏ một phát biểu dạng `∀`, chỉ cần tìm **một phản ví dụ** trong đúng miền xác định. Phản ví dụ phải thỏa điều kiện miền nhưng làm vị từ bên trong sai.

Ví dụ:

- Phát biểu: “Mọi số nguyên đều không âm.”
- Phủ định: “Tồn tại một số nguyên âm.”

```text
¬(∀n ∈ ℤ, n ≥ 0)
⇔ ∃n ∈ ℤ, n < 0
```

Số `n = -1` là phản ví dụ cho phát biểu ban đầu.

Ví dụ về tập hợp: “Mọi phần tử của `A` đều thuộc `B`” có thể viết `∀x ∈ A, x ∈ B`. Phủ định của nó là `∃x ∈ A, x ∉ B`. Đây chính là cách diễn đạt rằng `A` không phải tập con của `B`.

```text
¬(A ⊆ B)
⇔ ¬(∀x ∈ A, x ∈ B)
⇔ ∃x ∈ A, x ∉ B
```

Không nên phủ định câu “mọi phần tử đều thỏa P” thành “mọi phần tử đều không thỏa P”. Cách viết thứ hai mạnh hơn nhiều: nó khẳng định không có phần tử nào thỏa P, trong khi phủ định ban đầu chỉ cần một phần tử không thỏa P.

## 3. Phủ định lượng từ tồn tại

Phủ định của câu “có ít nhất một đối tượng có tính chất P” là “mọi đối tượng đều không có tính chất P”. Ký hiệu:

```text
¬(∃x ∈ D, P(x))  ⇔  ∀x ∈ D, ¬P(x)
```

Muốn chứng minh một phát biểu tồn tại sai, ta phải chứng minh không có đối tượng nào trong miền thỏa vị từ. Một vài lần thử không tìm thấy kết quả chưa đủ để chứng minh điều đó.

Ví dụ:

- Phát biểu: “Tồn tại số nguyên `n` sao cho `n² = -1`.”
- Phủ định: “Với mọi số nguyên `n`, `n² ≠ -1`.”

```text
¬(∃n ∈ ℤ, n² = -1)
⇔ ∀n ∈ ℤ, n² ≠ -1
```

Vì bình phương của một số nguyên luôn không âm, phát biểu phủ định là đúng.

Ví dụ trong kiểm tra dữ liệu:

- Phát biểu: “Có ít nhất một bản ghi bị lỗi.”
- Phủ định: “Tất cả bản ghi đều không bị lỗi.”

```text
¬(∃r ∈ Records, Invalid(r))
⇔ ∀r ∈ Records, ¬Invalid(r)
```

## 4. Hai quy tắc De Morgan cho lượng từ

Hai quy tắc trên thường được gọi là luật De Morgan cho lượng từ:

| Phát biểu ban đầu | Phủ định tương đương |
|---|---|
| `∀x ∈ D, P(x)` | `∃x ∈ D, ¬P(x)` |
| `∃x ∈ D, P(x)` | `∀x ∈ D, ¬P(x)` |

Có thể ghi nhớ bằng hai bước:

1. Đổi lượng từ: `∀` thành `∃`, hoặc `∃` thành `∀`.
2. Phủ định toàn bộ vị từ bên trong lượng từ.

Phạm vi miền `D` được giữ nguyên. Ta chỉ thay cách khẳng định về số lượng đối tượng và phủ định điều kiện của từng đối tượng.

### 4.1. Bảng chân trị theo ý nghĩa

Với miền hữu hạn `D = {a, b, c}`, phát biểu `∀x ∈ D, P(x)` đúng khi cả `P(a)`, `P(b)`, `P(c)` đều đúng. Phủ định của nó đúng khi ít nhất một trong ba vị từ sai. Tương tự, `∃x ∈ D, P(x)` đúng khi ít nhất một vị từ đúng; phủ định của nó đúng khi cả ba đều sai.

| `P(a)` | `P(b)` | `P(c)` | `∀x∈D P(x)` | `∃x∈D P(x)` |
|---|---|---|---|---|
| T | T | T | T | T |
| T | T | F | F | T |
| T | F | T | F | T |
| T | F | F | F | T |
| F | T | T | F | T |
| F | T | F | F | T |
| F | F | T | F | T |
| F | F | F | F | F |

Với miền hữu hạn, có thể hiểu lượng từ phổ quát như phép hội của tất cả trường hợp, còn lượng từ tồn tại như phép tuyển của tất cả trường hợp. Phủ định một phép hội tạo thành phép tuyển các phủ định; phủ định một phép tuyển tạo thành phép hội các phủ định.

### 4.2. Miền rỗng

Trong logic cổ điển, `∀x ∈ ∅, P(x)` được xem là đúng vì không có phần tử nào của miền rỗng vi phạm điều kiện. Ngược lại, `∃x ∈ ∅, P(x)` sai vì không có phần tử nào làm chứng cho sự tồn tại. Hai quy tắc phủ định vẫn đúng trên miền rỗng:

```text
¬(∀x ∈ ∅, P(x))  ⇔  ∃x ∈ ∅, ¬P(x)   (Sai ⇔ Sai)
¬(∃x ∈ ∅, P(x))  ⇔  ∀x ∈ ∅, ¬P(x)   (Đúng ⇔ Đúng)
```

Điều này hữu ích khi viết định nghĩa tổng quát cho thuật toán hoặc cấu trúc dữ liệu có thể rỗng.

## 5. Lượng từ có điều kiện hoặc bị giới hạn

Trong toán học, ta thường viết lượng từ trên một tập con hoặc kèm điều kiện. Cần giữ đúng cấu trúc logic khi phủ định.

Phát biểu “mọi `x` thuộc `A` đều có tính chất `P(x)`” là:

```text
∀x ∈ A, P(x)
```

Cách khai triển trên miền tổng quát có thể viết:

```text
∀x (x ∈ A ⇒ P(x))
```

Phủ định là:

```text
∃x (x ∈ A ∧ ¬P(x))
```

Hay viết gọn là `∃x ∈ A, ¬P(x)`. Lý do là để trở thành phản ví dụ, `x` vừa phải thuộc `A`, vừa phải không thỏa `P`.

Ngược lại, phát biểu “tồn tại `x` thuộc `A` thỏa `P(x)`” là:

```text
∃x (x ∈ A ∧ P(x))
```

Phủ định của nó là:

```text
∀x (x ∈ A ⇒ ¬P(x))
```

Hay `∀x ∈ A, ¬P(x)`. Không được đổi điều kiện miền thành một phép hội hoặc phép kéo theo tùy ý; phải bám sát ý nghĩa của lượng từ bị giới hạn.

Ví dụ, phát biểu “mọi người dùng đã kích hoạt đều có địa chỉ email hợp lệ” có thể viết:

```text
∀u ∈ Users, Activated(u) ⇒ ValidEmail(u)
```

Phủ định:

```text
∃u ∈ Users, Activated(u) ∧ ¬ValidEmail(u)
```

Nghĩa là có ít nhất một người dùng trong hệ thống đã kích hoạt nhưng email không hợp lệ. Một người dùng chưa kích hoạt không phải phản ví dụ, vì họ không thỏa điều kiện áp dụng ban đầu.

## 6. Phủ định lượng từ lồng nhau

Một phát biểu có thể chứa nhiều lượng từ. Khi phủ định, áp dụng quy tắc từ ngoài vào trong: đổi từng lượng từ và phủ định vị từ cuối cùng.

Ví dụ tổng quát:

```text
¬(∀x ∈ X, ∃y ∈ Y, R(x, y))
⇔ ∃x ∈ X, ¬(∃y ∈ Y, R(x, y))
⇔ ∃x ∈ X, ∀y ∈ Y, ¬R(x, y)
```

Phát biểu ban đầu có nghĩa “với mỗi `x`, có ít nhất một `y` liên hệ với `x`”. Phủ định có nghĩa “có một `x` không liên hệ với bất kỳ `y` nào”.

Ví dụ trong hệ thống phân quyền:

- Ban đầu: “Mỗi người dùng đều có ít nhất một quyền.”
- Phủ định: “Có một người dùng không có quyền nào.”

```text
∀u ∈ Users, ∃p ∈ Permissions, HasPermission(u, p)
```

Phủ định:

```text
∃u ∈ Users, ∀p ∈ Permissions, ¬HasPermission(u, p)
```

### 6.1. Thứ tự lượng từ rất quan trọng

Hai phát biểu sau không có cùng ý nghĩa:

```text
∀x ∈ X, ∃y ∈ Y, R(x, y)
∃y ∈ Y, ∀x ∈ X, R(x, y)
```

Phát biểu thứ nhất cho phép mỗi `x` có một `y` khác nhau. Phát biểu thứ hai yêu cầu có một `y` duy nhất được chọn để thỏa mãn quan hệ với mọi `x`. Vì thế không được hoán đổi thứ tự lượng từ khi biến đổi.

Ví dụ, “mỗi sinh viên có một môn học yêu thích” không đồng nghĩa với “có một môn học mà mọi sinh viên đều yêu thích”.

## 7. Các bước phủ định một phát biểu

Khi gặp một câu dài, hãy chuyển nó thành công thức trước khi phủ định:

1. Xác định miền của từng biến. Nếu miền không được nêu rõ, ghi lại giả thiết hoặc hỏi xem biến được phép nhận những giá trị nào.
2. Tách câu thành các vị từ và quan hệ logic như `∧`, `∨`, `⇒`.
3. Đặt dấu phủ định trước toàn bộ phát biểu.
4. Đổi từng lượng từ theo quy tắc `¬∀ ⇔ ∃¬` và `¬∃ ⇔ ∀¬`.
5. Phủ định vị từ và các phép logic bên trong bằng những luật tương đương phù hợp.
6. Đọc lại kết quả bằng lời và kiểm tra xem nó mô tả đúng trường hợp làm phát biểu ban đầu sai hay không.

Ví dụ:

```text
P: Mọi số nguyên chẵn đều chia hết cho 2.
```

Viết bằng ký hiệu:

```text
∀n ∈ ℤ, Even(n) ⇒ DivisibleBy2(n)
```

Phủ định:

```text
∃n ∈ ℤ, ¬(Even(n) ⇒ DivisibleBy2(n))
⇔ ∃n ∈ ℤ, Even(n) ∧ ¬DivisibleBy2(n)
```

Đây là câu “tồn tại một số nguyên chẵn không chia hết cho 2”. Do định nghĩa số chẵn, không có số như vậy; vì thế phủ định sai và phát biểu ban đầu đúng.

## 8. Ứng dụng trong khoa học máy tính

**Kiểm tra bất biến và điều kiện dữ liệu.** Một yêu cầu như “mọi phần tử trong danh sách đều không null” có dạng phổ quát. Phủ định của nó là “có ít nhất một phần tử null”. Đây là điều kiện hữu ích để tạo ca kiểm thử âm hoặc tìm dữ liệu vi phạm.

```text
∀x ∈ Items, x ≠ null
```

Phủ định:

```text
∃x ∈ Items, x = null
```

**Đặc tả quyền truy cập.** Yêu cầu “mọi tài khoản quản trị đều bật xác thực đa yếu tố” có thể viết:

```text
∀a ∈ Accounts, Admin(a) ⇒ MFAEnabled(a)
```

Phủ định là có một tài khoản vừa là quản trị viên vừa chưa bật MFA:

```text
∃a ∈ Accounts, Admin(a) ∧ ¬MFAEnabled(a)
```

**Kiểm tra thuật toán tìm kiếm.** Phát biểu “thuật toán trả về một phần tử thỏa điều kiện nếu phần tử đó tồn tại” thường được tách thành các mệnh đề tồn tại và phổ quát. Khi kiểm tra lỗi, phủ định giúp chỉ rõ một trường hợp cần tìm: có dữ liệu thỏa điều kiện nhưng thuật toán không trả về nó, hoặc thuật toán trả về phần tử không thỏa điều kiện.

**Đặc tả quan hệ và đồ thị.** “Mọi đỉnh đều có đường đi đến đỉnh đích” có dạng phổ quát trên tập đỉnh. Phủ định là “tồn tại một đỉnh không có đường đi đến đích”. Cách diễn đạt này giúp xác định phản ví dụ cho tính liên thông hoặc tính đạt được.

## 9. Những lỗi thường gặp

1. **Không đổi lượng từ:** `¬∀x P(x)` không tương đương `∀x ¬P(x)`; phải đổi thành `∃x ¬P(x)`.
2. **Không phủ định vị từ:** `¬∃x P(x)` phải thành `∀x ¬P(x)`, không phải `∀x P(x)`.
3. **Đổi sai miền:** khi phủ định, miền của biến vẫn giữ nguyên. Không được tìm phản ví dụ ngoài miền.
4. **Nhầm một phản ví dụ với mọi phản ví dụ:** phủ định câu phổ quát chỉ cần một trường hợp vi phạm; nó không khẳng định mọi trường hợp đều vi phạm.
5. **Bỏ điều kiện giới hạn:** phủ định “mọi người dùng đã kích hoạt đều hợp lệ” phải tìm người dùng đã kích hoạt và không hợp lệ; người dùng chưa kích hoạt không đủ làm phản ví dụ.
6. **Hoán đổi lượng từ lồng nhau:** `∀x∃y` và `∃y∀x` nói về những yêu cầu khác nhau.
7. **Dùng thử nghiệm hữu hạn để kết luận phổ quát:** kiểm tra nhiều đầu vào có thể tìm ra phản ví dụ, nhưng không chứng minh một mệnh đề đúng với mọi giá trị nếu miền vô hạn.

## 10. Tự kiểm tra

1. Phủ định của `∀x ∈ A, P(x)` là gì? Đáp án: `∃x ∈ A, ¬P(x)`.
2. Phủ định của `∃x ∈ A, P(x)` là gì? Đáp án: `∀x ∈ A, ¬P(x)`.
3. Phủ định của “mọi bản ghi đều hợp lệ” là gì? Đáp án: “có ít nhất một bản ghi không hợp lệ”.
4. Phủ định của “có một người dùng sở hữu mọi quyền” là gì? Đáp án: “với mọi người dùng, tồn tại ít nhất một quyền mà người đó không sở hữu”.
5. Vì sao một người dùng chưa kích hoạt không bác bỏ câu “mọi người dùng đã kích hoạt đều có email hợp lệ”? Vì điều kiện ban đầu chỉ áp dụng cho người dùng đã kích hoạt.
6. Phủ định của `∀x∈X ∃y∈Y R(x,y)` là gì? Đáp án: `∃x∈X ∀y∈Y ¬R(x,y)`.

Khi phủ định phát biểu có lượng từ, hãy giữ nguyên miền xác định, đổi lượng từ và phủ định điều kiện bên trong. Với phát biểu lồng nhau, thực hiện từng lớp theo đúng thứ tự. Kết quả nên được đọc lại bằng lời để chắc chắn rằng nó mô tả chính xác một phản ví dụ hoặc sự vắng mặt của mọi trường hợp thỏa mãn.
