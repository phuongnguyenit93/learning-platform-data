# Xác suất của hợp, giao và biến cố đối

Trong module **Computer Science Mathematical Foundations**, xác suất cung cấp ngôn ngữ để mô tả sự không chắc chắn trong thuật toán ngẫu nhiên, mô phỏng, truyền dữ liệu và phân tích kết quả. Ba phép toán tập hợp quan trọng nhất trên biến cố là **hợp**, **giao** và **phần bù**. Chúng lần lượt mô tả “ít nhất một biến cố xảy ra”, “cả hai biến cố cùng xảy ra” và “biến cố đang xét không xảy ra”. Hiểu đúng quan hệ giữa ba phép toán này giúp tính xác suất mà không đếm trùng hoặc bỏ sót kết quả.

## 1. Không gian mẫu và biến cố

Một phép thử ngẫu nhiên có thể cho nhiều kết quả. **Không gian mẫu** `Ω` là tập hợp tất cả kết quả có thể xảy ra. Một **biến cố** là một tập con của không gian mẫu:

```text
A ⊆ Ω
```

Biến cố `A` xảy ra khi kết quả của phép thử thuộc `A`. Ví dụ khi gieo một xúc xắc cân đối sáu mặt:

```text
Ω = {1, 2, 3, 4, 5, 6}
A = {2, 4, 6}  (xuất hiện mặt chẵn)
B = {4, 5, 6}  (xuất hiện số lớn hơn 3)
```

Nếu mọi kết quả sơ cấp có khả năng như nhau, xác suất của biến cố `A` là:

```text
P(A) = |A| / |Ω|
```

Với xúc xắc cân đối, `P(A)=3/6=1/2`. Công thức đếm này chỉ áp dụng trực tiếp khi không gian mẫu hữu hạn và các kết quả sơ cấp đồng khả năng. Trong mô hình tổng quát, xác suất được gán theo các tiên đề xác suất.

## 2. Ba phép toán trên biến cố

Vì biến cố là tập con của `Ω`, ta có thể dùng các phép toán tập hợp để kết hợp biến cố.

### 2.1. Hợp: ít nhất một biến cố xảy ra

Hợp của hai biến cố `A` và `B` là:

```text
A ∪ B = {ω ∈ Ω | ω ∈ A hoặc ω ∈ B}
```

`A ∪ B` xảy ra khi `A` xảy ra, hoặc `B` xảy ra, hoặc cả hai cùng xảy ra. Từ “hoặc” ở đây là **hoặc bao hàm** (inclusive OR), không loại trừ trường hợp cả hai cùng đúng.

Với ví dụ xúc xắc:

```text
A = {2, 4, 6}
B = {4, 5, 6}
A ∪ B = {2, 4, 5, 6}
```

Hợp có bốn kết quả, nên `P(A∪B)=4/6=2/3`.

### 2.2. Giao: cả hai biến cố cùng xảy ra

Giao của hai biến cố là:

```text
A ∩ B = {ω ∈ Ω | ω ∈ A và ω ∈ B}
```

`A ∩ B` xảy ra khi kết quả thuộc đồng thời cả `A` và `B`.

Trong ví dụ:

```text
A ∩ B = {4, 6}
```

Vì vậy `P(A∩B)=2/6=1/3`.

### 2.3. Biến cố đối: biến cố không xảy ra

Biến cố đối của `A`, ký hiệu `Aᶜ` hoặc `Ā`, gồm mọi kết quả trong `Ω` không thuộc `A`:

```text
Aᶜ = Ω \ A = {ω ∈ Ω | ω ∉ A}
```

Trong ví dụ xúc xắc:

```text
Aᶜ = {1, 3, 5}
P(Aᶜ) = 3/6 = 1/2
```

`A` và `Aᶜ` không thể cùng xảy ra và một trong hai chắc chắn xảy ra. Vì thế chúng phân hoạch không gian mẫu.

## 3. Các tiên đề xác suất và hệ quả cơ bản

Một hàm xác suất `P` gán cho mỗi biến cố một số trong đoạn `[0,1]` và thỏa các tiên đề Kolmogorov:

1. **Không âm:** `P(A) ≥ 0` với mọi biến cố `A`.
2. **Chuẩn hóa:** `P(Ω)=1`.
3. **Cộng tính đếm được:** nếu `A₁,A₂,...` đôi một rời nhau thì:

```text
P(⋃ᵢ Aᵢ) = Σᵢ P(Aᵢ)
```

Từ các tiên đề này suy ra:

```text
P(∅) = 0
0 ≤ P(A) ≤ 1
```

Với `Aᶜ` là biến cố đối của `A`, hai biến cố `A` và `Aᶜ` rời nhau và hợp của chúng bằng `Ω`. Do đó:

```text
P(A) + P(Aᶜ) = P(Ω) = 1
```

Suy ra công thức xác suất biến cố đối:

```text
P(Aᶜ) = 1 - P(A)
```

Công thức này thường giúp tính một biến cố phức tạp bằng cách xét trường hợp ngược lại đơn giản hơn.

## 4. Công thức xác suất của hợp hai biến cố

Khi cộng `P(A)` và `P(B)`, mọi kết quả thuộc giao `A∩B` bị tính hai lần. Để sửa việc đếm trùng, ta trừ xác suất của giao một lần:

```text
P(A ∪ B) = P(A) + P(B) - P(A ∩ B)
```

Đây là **công thức cộng xác suất** hay nguyên lý bao hàm và loại trừ cho hai biến cố.

### 4.1. Chứng minh bằng phân hoạch

Ta có thể viết hợp thành hai phần rời nhau:

```text
A ∪ B = A ⊔ (B \ A)
```

Vì hai phần rời nhau:

```text
P(A ∪ B) = P(A) + P(B \ A)
```

Mặt khác:

```text
B = (B \ A) ⊔ (A ∩ B)
P(B) = P(B \ A) + P(A ∩ B)
```

Suy ra `P(B\A)=P(B)-P(A∩B)`. Thay vào biểu thức của hợp, ta nhận được:

```text
P(A ∪ B) = P(A) + P(B) - P(A ∩ B)
```

### 4.2. Ví dụ xúc xắc

Với `A={2,4,6}` và `B={4,5,6}`:

```text
P(A) = 3/6
P(B) = 3/6
P(A ∩ B) = 2/6

P(A ∪ B) = 3/6 + 3/6 - 2/6
         = 4/6
         = 2/3
```

Nếu cộng trực tiếp `3/6+3/6`, kết quả `1` là sai vì hai kết quả `4` và `6` đã bị đếm hai lần.

## 5. Hai biến cố xung khắc

Hai biến cố `A` và `B` **xung khắc** (mutually exclusive) nếu chúng không thể cùng xảy ra:

```text
A ∩ B = ∅
```

Khi đó `P(A∩B)=0`, nên công thức hợp rút gọn thành:

```text
P(A ∪ B) = P(A) + P(B)
```

Ví dụ trong một lần gieo xúc xắc:

- `A`: ra mặt `1`.
- `B`: ra mặt `6`.

Hai biến cố xung khắc, do đó xác suất ra `1` hoặc `6` là `1/6+1/6=1/3`.

Không được nhầm **xung khắc** với **độc lập**. Xung khắc nói rằng hai biến cố không thể cùng xảy ra; độc lập nói rằng việc biết một biến cố xảy ra không làm thay đổi xác suất của biến cố kia. Hai biến cố có xác suất dương mà xung khắc thì không độc lập.

## 6. Công thức của giao và xác suất có điều kiện

Từ công thức xác suất có điều kiện, nếu `P(B)>0`:

```text
P(A | B) = P(A ∩ B) / P(B)
```

Ta suy ra:

```text
P(A ∩ B) = P(A | B) P(B)
```

Tương tự, nếu `P(A)>0`:

```text
P(A ∩ B) = P(B | A) P(A)
```

Đây là cách tính xác suất giao khi biết thông tin về một biến cố đã xảy ra.

### 6.1. Ví dụ rút bài

Rút ngẫu nhiên một lá từ bộ bài chuẩn 52 lá. Gọi:

- `A`: lá rút được là chất cơ.
- `B`: lá rút được là quân K.

Có 13 lá cơ, 4 quân K và chỉ có một lá vừa là cơ vừa là K (K cơ):

```text
P(A) = 13/52
P(B) = 4/52
P(A ∩ B) = 1/52

P(A ∪ B) = 13/52 + 4/52 - 1/52
         = 16/52
         = 4/13
```

Ví dụ này minh họa việc trừ phần giao khi hai đặc điểm có thể cùng xuất hiện trên một kết quả.

## 7. Biến cố độc lập và công thức giao

Hai biến cố `A` và `B` độc lập nếu:

```text
P(A ∩ B) = P(A)P(B)
```

Khi đó công thức hợp trở thành:

```text
P(A ∪ B) = P(A) + P(B) - P(A)P(B)
```

Ví dụ tung hai đồng xu công bằng độc lập. Gọi `A` là lần tung thứ nhất ra ngửa và `B` là lần thứ hai ra ngửa:

```text
P(A) = 1/2
P(B) = 1/2
P(A ∩ B) = 1/4
P(A ∪ B) = 1/2 + 1/2 - 1/4 = 3/4
```

Độc lập không có nghĩa là xung khắc. Trong ví dụ, cả hai lần tung đều có thể ra ngửa, nên giao có xác suất `1/4` khác `0`.

## 8. Công thức hợp ba biến cố

Với ba biến cố `A`, `B`, `C`, nếu cộng riêng xác suất của từng biến cố, phần giao đôi bị đếm hai lần; phần giao cả ba bị đếm ba lần. Ta trừ các giao từng đôi, rồi cộng lại giao ba:

```text
P(A ∪ B ∪ C)
= P(A) + P(B) + P(C)
  - P(A ∩ B) - P(A ∩ C) - P(B ∩ C)
  + P(A ∩ B ∩ C)
```

Đây là nguyên lý bao hàm và loại trừ cho ba tập. Dấu cộng cuối cùng sửa việc phần giao ba đã bị trừ quá nhiều lần.

Với nhiều biến cố hơn, dấu cộng và trừ luân phiên theo kích thước giao:

- Cộng xác suất từng biến cố.
- Trừ tổng xác suất các giao của từng cặp.
- Cộng tổng xác suất các giao của từng bộ ba.
- Tiếp tục luân phiên đến giao của tất cả biến cố.

## 9. Định luật De Morgan cho biến cố

Các quy tắc De Morgan trong lý thuyết tập hợp áp dụng trực tiếp cho biến cố:

```text
(A ∪ B)ᶜ = Aᶜ ∩ Bᶜ
(A ∩ B)ᶜ = Aᶜ ∪ Bᶜ
```

Diễn giải:

- “Không xảy ra `A` hoặc `B`” (tức không có biến cố nào trong hai biến cố xảy ra) tương đương “`A` không xảy ra và `B` không xảy ra”.
- “Không phải cả `A` và `B` cùng xảy ra” tương đương “ít nhất một trong hai biến cố không xảy ra”.

Kết hợp với công thức biến cố đối:

```text
P((A ∪ B)ᶜ) = 1 - P(A ∪ B)
P((A ∩ B)ᶜ) = 1 - P(A ∩ B)
```

Ví dụ, xác suất có ít nhất một trong hai hệ thống dự phòng hoạt động có thể tính bằng `1` trừ xác suất cả hai đều hỏng, nếu biến cố “hỏng” được mô hình hóa chính xác.

## 10. Tính đơn điệu và các cận xác suất

Nếu `A⊆B`, thì mỗi kết quả làm `A` xảy ra cũng làm `B` xảy ra. Do đó:

```text
P(A) ≤ P(B)
```

Vì `A⊆A∪B` và `B⊆A∪B`, ta có:

```text
P(A) ≤ P(A∪B)
P(B) ≤ P(A∪B)
```

Với giao:

```text
P(A∩B) ≤ P(A)
P(A∩B) ≤ P(B)
```

Từ công thức hợp và tính không âm của xác suất giao:

```text
P(A∪B) ≤ P(A) + P(B)
```

Đây là cận hợp (union bound) cho hai biến cố. Với `n` biến cố:

```text
P(⋃ᵢ₌₁ⁿ Aᵢ) ≤ Σᵢ₌₁ⁿ P(Aᵢ)
```

Cận này có thể không chặt vì nó bỏ qua phần giao. Nó đặc biệt hữu ích khi cần một giới hạn trên đơn giản cho xác suất ít nhất một lỗi xảy ra.

## 11. Ví dụ ứng dụng trong hệ thống máy tính

Giả sử một yêu cầu được gửi qua hai máy chủ dự phòng. Gọi:

- `A`: máy chủ thứ nhất bị lỗi trong khoảng thời gian xét.
- `B`: máy chủ thứ hai bị lỗi trong cùng khoảng thời gian.

Sự kiện hệ thống mất dịch vụ khi cả hai máy chủ cùng lỗi là `A∩B`. Nếu hai lỗi độc lập và mỗi máy chủ có xác suất lỗi `p`, ta có:

```text
P(A ∩ B) = p²
```

Xác suất ít nhất một máy chủ lỗi là:

```text
P(A ∪ B) = p + p - p² = 2p - p²
```

Xác suất cả hai máy chủ đều hoạt động là biến cố đối của `A∪B`:

```text
P((A ∪ B)ᶜ) = 1 - (2p - p²)
             = (1-p)²
```

Trong thực tế, giả thiết độc lập có thể không đúng nếu hai máy chủ dùng chung nguồn điện, cùng vùng mạng hoặc cùng một dịch vụ nền. Khi có lỗi nguyên nhân chung, cần mô hình hóa sự phụ thuộc thay vì mặc định nhân xác suất.

## 12. Ví dụ tính xác suất “ít nhất một” bằng biến cố đối

Tung một đồng xu công bằng `n` lần độc lập. Xác suất có ít nhất một lần xuất hiện mặt ngửa có thể tính bằng cách lấy biến cố đối:

- `A`: có ít nhất một lần ngửa.
- `Aᶜ`: cả `n` lần đều sấp.

Do các lần tung độc lập:

```text
P(Aᶜ) = (1/2)ⁿ
P(A) = 1 - (1/2)ⁿ
```

Với `n=4`:

```text
P(A) = 1 - 1/16 = 15/16
```

Đếm trực tiếp các chuỗi có ít nhất một bit `1` cũng được, nhưng biến cố đối thường ngắn gọn hơn vì chỉ có một chuỗi toàn bit `0`.

## 13. Phân biệt hợp, giao, phần bù và độc lập

| Khái niệm | Ký hiệu | Ý nghĩa |
|---|---|---|
| Hợp | `A∪B` | Ít nhất một trong hai biến cố xảy ra |
| Giao | `A∩B` | Cả hai biến cố cùng xảy ra |
| Biến cố đối | `Aᶜ` | `A` không xảy ra |
| Xung khắc | `A∩B=∅` | Hai biến cố không thể cùng xảy ra |
| Độc lập | `P(A∩B)=P(A)P(B)` | Việc xảy ra của biến cố này không làm thay đổi xác suất biến cố kia |

Ba phép toán hợp, giao và phần bù là phép toán trên tập hợp biến cố. Xung khắc và độc lập là các quan hệ khác nhau giữa biến cố. Không thể suy ra độc lập chỉ từ việc hai biến cố có vẻ không liên quan trong mô tả; cần kiểm tra điều kiện xác suất.

## 14. Quy trình giải bài tập

1. Xác định không gian mẫu và biến cố cần tính.
2. Viết biến cố bằng ký hiệu tập hợp: hợp, giao hoặc phần bù.
3. Vẽ sơ đồ Venn hoặc phân hoạch không gian mẫu nếu việc đếm giao nhau dễ gây nhầm lẫn.
4. Nếu dùng công thức đếm `|A|/|Ω|`, kiểm tra các kết quả sơ cấp có đồng khả năng không.
5. Với hợp hai biến cố, dùng `P(A)+P(B)-P(A∩B)`.
6. Với biến cố đối, dùng `1-P(A)`.
7. Với giao, xem có xác suất có điều kiện hoặc giả thiết độc lập hay không.
8. Nếu các biến cố xung khắc, xác nhận giao rỗng trước khi cộng xác suất trực tiếp.
9. Kiểm tra kết quả nằm trong `[0,1]` và thỏa các cận như `P(A∩B)≤P(A)`.
10. Nêu rõ giả thiết mô hình, nhất là tính đồng khả năng và độc lập.

## 15. Những lỗi thường gặp

1. **Coi “A hoặc B” là loại trừ nhau:** trong xác suất, hợp thường bao gồm cả trường hợp cả hai cùng xảy ra.
2. **Cộng xác suất mà không trừ phần giao:** dẫn đến đếm trùng.
3. **Nhầm giao với hợp:** giao yêu cầu cả hai biến cố xảy ra; hợp chỉ cần ít nhất một.
4. **Quên không gian mẫu khi lấy phần bù:** `Aᶜ` luôn được hiểu tương đối với `Ω` đang xét.
5. **Dùng `P(Aᶜ)=1-P(A)` nhưng không xác định biến cố đối:** cần mô tả rõ trường hợp “không A”.
6. **Nhầm xung khắc với độc lập:** xung khắc nghĩa là giao rỗng; độc lập nghĩa là xác suất giao bằng tích xác suất.
7. **Dùng `P(A∩B)=P(A)P(B)` khi chưa có độc lập:** công thức này chỉ đúng khi hai biến cố độc lập.
8. **Dùng công thức số kết quả thuận lợi chia tổng số kết quả khi không đồng khả năng:** phải dùng phân bố xác suất phù hợp.
9. **Bỏ sót giao ba khi dùng bao hàm và loại trừ:** với ba biến cố, phải cộng lại `P(A∩B∩C)` sau khi trừ các giao đôi.
10. **Cho rằng tổng xác suất hợp luôn bằng tổng riêng:** điều này chỉ đúng khi các biến cố đôi một xung khắc.
11. **Mặc định các lỗi hệ thống độc lập:** nguyên nhân chung có thể làm xác suất lỗi phụ thuộc nhau.
12. **Không kiểm tra miền giá trị:** xác suất cuối cùng phải nằm từ `0` đến `1`.

## 16. Tự kiểm tra

1. `A∪B` có nghĩa là gì? Đáp án: ít nhất một trong hai biến cố xảy ra, kể cả trường hợp cả hai cùng xảy ra.
2. `A∩B` có nghĩa là gì? Đáp án: cả `A` và `B` cùng xảy ra.
3. Biến cố đối `Aᶜ` là gì? Đáp án: mọi kết quả trong `Ω` không thuộc `A`.
4. Công thức xác suất biến cố đối là gì? Đáp án: `P(Aᶜ)=1-P(A)`.
5. Công thức hợp hai biến cố là gì? Đáp án: `P(A∪B)=P(A)+P(B)-P(A∩B)`.
6. Khi nào có thể cộng trực tiếp `P(A)+P(B)`? Khi `A∩B=∅`.
7. Hai biến cố độc lập có nhất thiết xung khắc không? Không; độc lập cho phép giao có xác suất dương.
8. Nếu `A⊆B`, quan hệ xác suất nào đúng? `P(A)≤P(B)`.
9. Nếu hai biến cố độc lập, công thức giao là gì? `P(A∩B)=P(A)P(B)`.
10. Vì sao tính “ít nhất một lần xảy ra” thường dùng biến cố đối? Vì biến cố “không lần nào xảy ra” có thể dễ tính hơn.
11. Trong công thức hợp ba biến cố, vì sao phải cộng lại giao của cả ba? Vì sau khi trừ các giao từng đôi, phần giao ba đã bị trừ quá mức.
12. Cận hợp cho nhiều biến cố phát biểu điều gì? `P(⋃ᵢ Aᵢ)≤ΣᵢP(Aᵢ)`.

Hợp, giao và phần bù giúp chuyển những phát biểu bằng lời thành phép toán chính xác trên biến cố. Khi tính hợp, hãy trừ phần giao để tránh đếm trùng; khi tính biến cố đối, lấy `1` trừ xác suất biến cố ban đầu; khi tính giao, chỉ nhân hai xác suất nếu đã chứng minh hoặc được giả thiết rằng các biến cố độc lập. Những kiểm tra này là nền tảng để xây dựng mô hình xác suất đáng tin cậy trong toán rời rạc và khoa học máy tính.
