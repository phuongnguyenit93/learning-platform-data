# Hằng đúng, hằng sai và tính thỏa được

Một công thức logic có thể đúng trong trường hợp này và sai trong trường hợp khác. Cũng có những công thức luôn đúng hoặc luôn sai, bất kể giá trị của các mệnh đề thành phần. Phân biệt các khả năng đó giúp ta kiểm tra quy tắc suy luận, phát hiện bộ ràng buộc mâu thuẫn và tìm cấu hình hợp lệ cho một hệ thống.

Ba khái niệm trọng tâm là **hằng đúng**, **hằng sai** và **thỏa được**. Chúng không chỉ mô tả giá trị đúng/sai của công thức tại một lần đánh giá; chúng nói về tập các phép gán chân lý được xét.

Bài học thuộc chương **Logic mệnh đề**, sử dụng logic cổ điển hai giá trị. Các công thức trong bài được tạo từ những biến mệnh đề đã có ý nghĩa và các phép phủ định, hội, tuyển, kéo theo, tương đương.

## 1. Từ một lần đánh giá đến mọi phép gán

### 1.1. Phép gán chân lý

Cho công thức có các biến mệnh đề p và q. Một **phép gán chân lý** chọn đúng hoặc sai cho mỗi biến:

```text
v₁: p đúng, q đúng
v₂: p đúng, q sai
v₃: p sai, q đúng
v₄: p sai, q sai
```

Với n biến mệnh đề phân biệt, có `2^n` phép gán. Mỗi biến có hai lựa chọn và mọi lần xuất hiện của cùng một biến phải nhận cùng giá trị trong một phép gán.

Ví dụ, trong `p ∧ ¬p`, không thể cho p ở bên trái đúng nhưng p bên trong phủ định sai. Đó là cùng một biến; phủ định mới là phép làm đổi giá trị.

### 1.2. Giá trị công thức phụ thuộc phép gán

Với `F = p ∧ q`:

| p | q | F |
|---|---|---|
| Đúng | Đúng | Đúng |
| Đúng | Sai | Sai |
| Sai | Đúng | Sai |
| Sai | Sai | Sai |

Câu “F đúng” cần được hiểu theo ngữ cảnh: đúng tại phép gán nào, hay đúng tại mọi phép gán? Hai khẳng định có mức bảo đảm khác nhau.

Ta có thể dùng `v(F)` để chỉ giá trị của F dưới phép gán v. Nếu `v(F)` đúng, ta nói v **thỏa** F hoặc v là một **mô hình** của F.

Ở đây “mô hình” là tên cho một phép gán làm công thức đúng, không nhất thiết là một mô hình phần mềm hoàn chỉnh.

## 2. Hằng đúng: đúng tại mọi phép gán

Một công thức là **hằng đúng**, còn gọi là tautology, nếu nó đúng dưới mọi phép gán chân lý của các biến xuất hiện trong công thức.

Ví dụ:

```text
p ∨ ¬p
```

| p | ¬p | p ∨ ¬p |
|---|---|---|
| Đúng | Sai | Đúng |
| Sai | Đúng | Đúng |

Công thức đúng ở cả hai trường hợp. Đây là một hằng đúng trong logic cổ điển.

Một ví dụ khác:

```text
p ⇒ p
```

Khi p đúng, hệ quả cũng đúng. Khi p sai, phép kéo theo vẫn đúng. Vì thế công thức đúng tại mọi phép gán.

### 2.1. Một lần đúng chưa đủ để là hằng đúng

`p ∧ q` đúng khi cả hai biến đúng, nhưng sai ở những hàng khác. Nó không phải hằng đúng.

Muốn chứng minh hằng đúng, cần kiểm tra toàn bộ các phép gán hoặc dùng một lập luận tổng quát, phép biến đổi tương đương hay quy tắc đã được thiết lập. Một ví dụ làm công thức đúng chỉ cho biết công thức có thể đúng.

### 2.2. Hằng đúng không phụ thuộc nội dung cụ thể của các biến

Trong công thức `p ∨ ¬p`, p có thể đại diện cho “dãy a rỗng” hoặc “n chia hết cho 4”, miễn là tại trường hợp đang xét p có giá trị chân lý hợp lệ. Cấu trúc công thức bảo đảm kết quả đúng.

Điều này khác với một khẳng định đúng nhờ tính chất chuyên biệt của số học hoặc của dữ liệu. Hằng đúng mệnh đề được xác định bởi cấu trúc các phép nối dưới mọi phép gán cho các biến trừu tượng.

## 3. Hằng sai: không phép gán nào làm đúng

Một công thức là **hằng sai**, hay contradiction, nếu nó sai dưới mọi phép gán chân lý.

Ví dụ:

```text
p ∧ ¬p
```

| p | ¬p | p ∧ ¬p |
|---|---|---|
| Đúng | Sai | Sai |
| Sai | Đúng | Sai |

Không thể đồng thời yêu cầu p đúng và phủ định của p đúng trong cùng một phép gán cổ điển.

### 3.1. Một lần sai chưa đủ để là hằng sai

`p ∧ q` sai trong ba hàng của bảng chân lý, nhưng vẫn đúng khi p và q cùng đúng. Vì thế nó không phải hằng sai.

Để kết luận một công thức hằng sai, cần loại được mọi khả năng làm nó đúng. Việc chưa tìm thấy một phép gán phù hợp trong vài lần thử chưa phải chứng minh không có phép gán nào.

### 3.2. Hằng sai khác với một mệnh đề cụ thể đang sai

Nếu p được diễn giải là “2 + 3 = 6”, p sai trong số học thông thường. Nhưng công thức chỉ gồm biến trừu tượng p không phải một hằng sai của logic mệnh đề: nó có thể nhận đúng trong một phép gán hình thức khác.

Ta cần tách:

- Giá trị của một khẳng định cụ thể theo cách diễn giải đã cố định.
- Tính chất của một công thức khi cho các biến mệnh đề trừu tượng chạy qua mọi phép gán.

Hằng đúng và hằng sai trong bài thuộc mức thứ hai.

## 4. Thỏa được: có ít nhất một phép gán làm đúng

Một công thức là **thỏa được**, hay satisfiable, nếu tồn tại ít nhất một phép gán chân lý làm nó đúng.

Ví dụ:

```text
F = p ∧ q
```

Phép gán p đúng, q đúng thỏa F. Vì thế F thỏa được, dù không hằng đúng.

Một công thức **không thỏa được**, hay unsatisfiable, nếu không có phép gán nào làm nó đúng. Trong logic hai giá trị, đó chính là một công thức hằng sai.

### 4.1. Hằng đúng cũng thỏa được

“Thỏa được” chỉ yêu cầu có ít nhất một mô hình. Hằng đúng có mọi phép gán là mô hình, nên tất nhiên thỏa được.

Vì vậy, không được chia công thức thành ba nhóm tách rời “hằng đúng, hằng sai, thỏa được”. Nhóm thỏa được bao gồm hằng đúng và cả những công thức có lúc đúng, có lúc sai.

### 4.2. Công thức có lúc đúng, có lúc sai

Một công thức **phụ thuộc phép gán**, còn gọi là contingent, có ít nhất một phép gán làm đúng và ít nhất một phép gán làm sai.

Ba loại tách rời bao phủ mọi công thức là:

| Loại | Có phép gán làm đúng? | Có phép gán làm sai? | Thỏa được? |
|---|---|---|---|
| Hằng đúng | Có, mọi phép gán | Không | Có |
| Hằng sai | Không | Có, mọi phép gán | Không |
| Phụ thuộc phép gán | Có | Có | Có |

Với công thức có biến mệnh đề, các phép gán luôn tồn tại. Nếu dùng các hằng logic `⊤` và `⊥`, chúng lần lượt biểu diễn giá trị luôn đúng và luôn sai; công thức không có biến vẫn được đánh giá theo các hằng và phép nối của nó.

### 4.3. “Không hằng đúng” không đồng nghĩa “hằng sai”

Để không hằng đúng, chỉ cần một hàng sai. Công thức vẫn có thể đúng ở các hàng khác.

Chẳng hạn `p ⇒ q` sai khi p đúng, q sai, nhưng đúng ở ba hàng còn lại. Nó không hằng đúng, không hằng sai và thỏa được.

## 5. Phân loại bằng bảng chân lý

Xét ba công thức:

```text
A = p ∨ ¬p
B = p ∧ ¬p
C = p ⇒ q
```

| p | q | A | B | C |
|---|---|---|---|---|
| Đúng | Đúng | Đúng | Sai | Đúng |
| Đúng | Sai | Đúng | Sai | Sai |
| Sai | Đúng | Đúng | Sai | Đúng |
| Sai | Sai | Đúng | Sai | Đúng |

Đọc cột kết quả:

- A toàn đúng: hằng đúng và thỏa được.
- B toàn sai: hằng sai và không thỏa được.
- C có cả đúng và sai: phụ thuộc phép gán và thỏa được.

### 5.1. Khi nào có thể dừng sớm?

| Câu hỏi | Chứng cứ đủ để trả lời ngay |
|---|---|
| Công thức có thỏa được không? | Tìm được một phép gán làm đúng ⇒ có |
| Công thức có hằng đúng không? | Tìm được một phép gán làm sai ⇒ không |
| Công thức có hằng sai không? | Tìm được một phép gán làm đúng ⇒ không |
| Công thức có phụ thuộc phép gán không? | Tìm được ít nhất một hàng đúng và một hàng sai ⇒ có |

Ngược lại, nếu dùng cách liệt kê trực tiếp, muốn chứng minh không thỏa được phải kiểm tra hết các phép gán và không có hàng đúng. Muốn chứng minh hằng đúng phải kiểm tra hết và không có hàng sai.

### 5.2. Bảng phải đầy đủ và nhất quán

Với n biến phân biệt, cần đủ `2^n` hàng nếu mục tiêu là liệt kê toàn bộ. Không nên đếm số lần chữ xuất hiện rồi coi mỗi lần là một biến độc lập.

Ví dụ `p ∧ (p ∨ q)` chỉ có hai biến p và q, nên có bốn phép gán, dù p xuất hiện hai lần.

Với 20 biến, có 1.048.576 phép gán. Bảng chân lý rất rõ về mặt nguyên tắc nhưng việc liệt kê có thể lớn. Các phương pháp suy luận và giải bài toán thỏa được giúp xử lý mà không nhất thiết viết ra toàn bộ bảng.

## 6. Dùng phủ định để chuyển câu hỏi

Phủ định đổi đúng thành sai và sai thành đúng, nên:

| Tính chất của F | Tính chất tương ứng của ¬F |
|---|---|
| F hằng đúng | ¬F không thỏa được |
| F không thỏa được | ¬F hằng đúng |
| F phụ thuộc phép gán | ¬F cũng phụ thuộc phép gán |
| F không hằng đúng | ¬F thỏa được |

Một hệ quả quan trọng:

```text
F hằng đúng ⇔ ¬F không thỏa được
```

Muốn kiểm tra một công thức có luôn đúng hay không, có thể thử tìm một phép gán làm phủ định của nó đúng. Nếu tìm được, đó là phản ví dụ cho tính hằng đúng. Nếu chứng minh không thể có, công thức gốc hằng đúng.

Ví dụ:

```text
F = p ∨ ¬p
¬F = ¬(p ∨ ¬p)
```

Phủ định này tương đương `¬p ∧ p`, không thỏa được. Vì thế F hằng đúng.

Khi dùng các phép biến đổi tương đương, cần bảo đảm chúng giữ giá trị trên mọi phép gán; chỉ một chiều suy ra chưa đủ để thay thế tùy ý trong quá trình phân loại.

## 7. Nhiều ràng buộc phải được thỏa cùng lúc

### 7.1. Một bộ ràng buộc là một phép hội

Nếu hệ thống có các ràng buộc `C₁, C₂, ..., C_k` và yêu cầu mọi ràng buộc cùng đúng, ta xét:

```text
F = C₁ ∧ C₂ ∧ ... ∧ C_k
```

Bộ ràng buộc thỏa được khi có một phép gán chung thỏa toàn bộ. Không được dùng một phép gán cho C₁, một phép gán khác cho C₂ rồi kết luận chúng có thể đồng thời được đáp ứng.

Ví dụ:

```text
C₁ = p
C₂ = ¬p
```

Mỗi ràng buộc riêng lẻ đều thỏa được. Nhưng `C₁ ∧ C₂` hằng sai. Hai yêu cầu riêng lẻ có thể hợp lý nhưng không tương thích khi áp dụng cùng lúc.

### 7.2. Ví dụ cấu hình tính năng

Đặt:

```text
F: Bật chế độ xử lý nhanh.
M: Có đủ bộ nhớ cho chế độ nhanh.
L: Bật chế độ ghi nhật ký chi tiết.
```

Một mô hình cấu hình giả định có các quy tắc:

```text
C₁: F ⇒ M
C₂: L ⇒ ¬F
C₃: F ∨ L
```

Ý nghĩa là chế độ nhanh cần đủ bộ nhớ, nhật ký chi tiết không được bật đồng thời với chế độ nhanh, và ít nhất một trong hai chế độ F hoặc L phải được bật. Đây là các quy tắc của mô hình minh họa, không phải quy luật chung của mọi hệ thống.

Ta cần tìm phép gán thỏa:

```text
C = (F ⇒ M) ∧ (L ⇒ ¬F) ∧ (F ∨ L)
```

Một mô hình là:

```text
F đúng, M đúng, L sai.
```

Kiểm tra từng ràng buộc:

- F đúng và M đúng nên C₁ đúng.
- L sai nên C₂ đúng.
- F đúng nên C₃ đúng.

Một mô hình khác là F sai, M sai, L đúng. Vì vậy cấu hình hợp lệ không nhất thiết duy nhất.

### 7.3. Thêm yêu cầu có thể làm bộ ràng buộc vô nghiệm

Nếu thêm hai yêu cầu:

```text
F phải đúng.
L phải đúng.
```

thì C₂ buộc ¬F đúng, mâu thuẫn với yêu cầu F đúng. Bộ mới không thỏa được.

Trong việc giải thích lỗi cấu hình, có thể chỉ ra nhóm yêu cầu đã đủ gây mâu thuẫn:

```text
F
L
L ⇒ ¬F
```

Những ràng buộc còn lại không cần tham gia để chứng minh nhóm này không thể cùng đúng. Việc nhận diện một nhóm mâu thuẫn giúp hiểu tại sao không tìm được cấu hình, thay vì chỉ báo “không có kết quả”.

## 8. Một ví dụ tìm mô hình bằng suy luận từng bước

Xét:

```text
G = (p ∨ q) ∧ (¬p ∨ r) ∧ ¬r
```

Muốn G đúng, mọi thành phần của phép hội phải đúng.

1. Từ `¬r`, r phải sai.
2. Khi r sai, để `¬p ∨ r` đúng thì ¬p phải đúng, tức p sai.
3. Khi p sai, để `p ∨ q` đúng thì q phải đúng.

Ta tìm được:

```text
p sai, q đúng, r sai.
```

Thế lại:

```text
(sai ∨ đúng) ∧ (đúng ∨ sai) ∧ đúng
= đúng ∧ đúng ∧ đúng
= đúng
```

Do đó G thỏa được. G không hằng đúng vì chẳng hạn r đúng làm `¬r` sai.

Nếu thêm yêu cầu `¬q`, bước 3 yêu cầu q đúng trong khi yêu cầu mới buộc q sai. Khi đó toàn bộ công thức không thỏa được.

Ví dụ này cho thấy có thể dùng các ràng buộc bắt buộc để thu hẹp phép gán. Nó không có nghĩa mọi công thức đều giải được chỉ bằng chuỗi suy luận đơn giản như vậy; đôi khi cần xét nhiều nhánh hoặc dùng phương pháp có hệ thống hơn.

## 9. Liên hệ với tương đương và suy luận đúng

### 9.1. Kiểm tra hai công thức có tương đương

Hai công thức A và B tương đương logic khi chúng có cùng giá trị ở mọi phép gán. Tương ứng:

```text
A tương đương B ⇔ (A ⇔ B) là hằng đúng
```

Ở vế phải, ký hiệu `⇔` bên trong công thức là phép tương đương hai chiều, đúng khi hai vế có cùng giá trị chân lý.

Một cách tìm phản ví dụ là tìm phép gán khiến A và B khác nhau:

```text
(A ∧ ¬B) ∨ (¬A ∧ B)
```

Nếu công thức này thỏa được, hai công thức không tương đương. Nếu nó không thỏa được, không có phép gán nào làm hai vế khác nhau.

### 9.2. Kiểm tra kết luận có được suy ra từ giả thiết

Giả sử các giả thiết là `H₁, ..., H_k`, kết luận là Q. Một phản ví dụ cho suy luận là một phép gán làm mọi giả thiết đúng nhưng Q sai:

```text
H₁ ∧ ... ∧ H_k ∧ ¬Q
```

Nếu công thức đó không thỏa được, không có phản ví dụ kiểu này và Q là hệ quả logic của các giả thiết.

Ví dụ với quy tắc khẳng định tiền đề:

```text
Giả thiết: p và p ⇒ q
Kết luận: q
```

Muốn bác bỏ cần thỏa:

```text
p ∧ (p ⇒ q) ∧ ¬q
```

p và ¬q cùng đúng làm `p ⇒ q` sai, nên không thể thỏa toàn bộ. Vì vậy suy luận hợp lệ.

### 9.3. Giả thiết mâu thuẫn cần được phát hiện riêng

Nếu bản thân các giả thiết không thỏa được, không có phép gán nào làm chúng đồng thời đúng. Khi đó cũng không có phản ví dụ “mọi giả thiết đúng, kết luận sai”, bất kể kết luận là gì.

Đây là một tính chất của hệ quả logic cổ điển, nhưng trong đặc tả phần mềm nó có thể chỉ ra một vấn đề: lớp đầu vào hoặc cấu hình hợp lệ đã bị làm rỗng. Vì vậy nên kiểm tra tính thỏa được của các giả thiết trước khi coi một bảo đảm là có ích cho những trường hợp thực tế.

## 10. Tính hằng đúng mệnh đề và các quan hệ từ miền cụ thể

Giả sử:

```text
p: n > 5
q: n > 0
n là số nguyên
```

Với mọi n nguyên, nếu p đúng thì q đúng nhờ quan hệ thứ tự số học. Nhưng công thức trừu tượng `p ⇒ q` không phải hằng đúng của logic mệnh đề, vì phép gán p đúng, q sai vẫn làm nó sai về mặt cấu trúc.

Điểm khác nhau là:

- Logic mệnh đề thuần túy cho p và q chạy qua mọi phép gán.
- Cách diễn giải số học này chỉ tạo ra một số kết hợp chân lý; không số nguyên n nào làm p đúng và q sai.

Nếu bài toán có những quan hệ nền giữa các biến mệnh đề, cần đưa chúng vào mô hình hoặc ghi rõ miền các trạng thái được xét. Không nên lặng lẽ dùng kiến thức ngoài công thức rồi gọi một công thức bất kỳ là hằng đúng mệnh đề.

Ngược lại, một bộ ràng buộc thỏa được ở mức các biến trừu tượng chưa chắc tương ứng một dữ liệu thực tế nếu còn các ràng buộc nền chưa được mô hình hóa. Chất lượng mô hình quyết định ý nghĩa của mô hình thỏa được mà ta tìm thấy.

## 11. Tính thỏa được trả lời điều gì và chưa trả lời điều gì?

Tính thỏa được trả lời câu hỏi tồn tại:

> Có ít nhất một phép gán làm tất cả yêu cầu đã mã hóa đúng hay không?

Nó chưa tự trả lời:

- Có bao nhiêu phép gán phù hợp?
- Phép gán phù hợp có duy nhất không?
- Phép gán nào có chi phí nhỏ nhất?
- Các ràng buộc đã mô tả đầy đủ yêu cầu thực tế chưa?
- Một chương trình cụ thể có thực hiện đúng phép gán hoặc hành vi đó không?

Ví dụ, tìm được một cấu hình tính năng hợp lệ chưa có nghĩa cấu hình đó dùng ít bộ nhớ nhất. Muốn tối ưu, phải bổ sung mục tiêu và phương pháp chọn giữa các mô hình hợp lệ.

Trong khoa học máy tính, bài toán tìm phép gán thỏa một công thức mệnh đề thường gọi là bài toán SAT. Các bộ giải SAT làm việc trên mô hình được mã hóa; một kết quả có ý nghĩa thực tế cần được đọc lại theo định nghĩa của các biến và ràng buộc ban đầu.

## 12. Bài tập tự kiểm tra

### Bài 1: Phân loại công thức

Phân loại mỗi công thức thành hằng đúng, hằng sai hoặc phụ thuộc phép gán. Đồng thời cho biết nó có thỏa được không.

```text
A. p ∨ ¬p
B. p ∧ ¬p
C. p ∧ q
D. p ⇒ q
E. (p ∧ q) ⇒ p
```

### Bài 2: Một mô hình có đủ không?

Tìm được một phép gán làm F đúng. Có thể kết luận F thỏa được không? Có thể kết luận F hằng đúng không? Cần thêm loại chứng cứ nào để khẳng định F phụ thuộc phép gán?

### Bài 3: Ràng buộc riêng và ràng buộc chung

Hai công thức p và ¬p đều thỏa được. Vì sao tập yêu cầu “p phải đúng và ¬p phải đúng” vẫn không thỏa được?

### Bài 4: Tìm phép gán

Tìm một phép gán thỏa:

```text
(p ∨ q) ∧ (¬p ∨ r) ∧ ¬r
```

Nếu thêm ¬q thì có còn mô hình không? Giải thích bằng các giá trị bị bắt buộc.

### Bài 5: Đổi câu hỏi bằng phủ định

Muốn kiểm tra F có hằng đúng hay không bằng cách xét ¬F, ta phải hỏi ¬F có tính chất nào? Nếu tìm được một mô hình của ¬F, kết luận gì về F?

### Bài 6: Hệ quả logic

Để kiểm tra từ các giả thiết p và `p ⇒ q` có suy ra q không, hãy viết công thức mô tả một phản ví dụ. Công thức đó thỏa được hay không?

## 13. Gợi ý lời giải

**Bài 1.** A hằng đúng và thỏa được. B hằng sai và không thỏa được. C phụ thuộc phép gán: đúng khi cả p và q đúng, sai ở những hàng còn lại, nên thỏa được. D phụ thuộc phép gán và thỏa được. E hằng đúng: nếu p và q cùng đúng thì p đúng; nếu tiền đề sai thì kéo theo vẫn đúng.

**Bài 2.** Một mô hình đủ để kết luận thỏa được nhưng chưa đủ để kết luận hằng đúng. Muốn khẳng định phụ thuộc phép gán, cần thêm ít nhất một phép gán làm F sai.

**Bài 3.** Mỗi công thức riêng dùng được một phép gán khác nhau. Khi yêu cầu đồng thời, cần một phép gán chung vừa làm p đúng vừa làm p sai, điều không thể xảy ra trong logic cổ điển hai giá trị.

**Bài 4.** ¬r buộc r sai; `¬p ∨ r` buộc p sai; `p ∨ q` buộc q đúng. Phép gán đó thỏa công thức. Thêm ¬q tạo yêu cầu q vừa đúng vừa sai, nên bộ mới không thỏa được.

**Bài 5.** Hỏi ¬F có không thỏa được hay không. Nếu ¬F không thỏa được thì F hằng đúng. Nếu tìm được một mô hình của ¬F, chính phép gán đó làm F sai, nên F không hằng đúng; chưa thể chỉ từ đó kết luận F hằng sai.

**Bài 6.** Công thức phản ví dụ là `p ∧ (p ⇒ q) ∧ ¬q`. Nó không thỏa được: p đúng và q sai làm phép kéo theo sai. Vì không có phép gán làm mọi giả thiết đúng mà kết luận sai, suy luận hợp lệ.

Hằng đúng đòi hỏi mọi phép gán đều thành công, còn thỏa được chỉ cần một phép gán phù hợp. Hằng sai loại mọi khả năng phù hợp. Giữ rõ các lượng từ “mọi”, “có ít nhất một” và “không có” giúp ta đọc đúng kết quả kiểm tra công thức, nhận ra mâu thuẫn và chuyển các câu hỏi về suy luận thành câu hỏi có hay không một mô hình phản ví dụ.
