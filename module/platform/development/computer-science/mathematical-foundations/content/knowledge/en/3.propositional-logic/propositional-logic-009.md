# Dạng chuẩn hội, dạng chuẩn tuyển và chuyển đổi công thức

Cùng một điều kiện logic có thể được viết bằng nhiều công thức tương đương. Một số cách viết làm rõ những yêu cầu phải cùng được đáp ứng; một số cách viết làm rõ những trường hợp đủ để điều kiện thành công. Hai dạng thường dùng là **dạng chuẩn hội** và **dạng chuẩn tuyển**.

Trong khoa học máy tính, các dạng này giúp tổ chức bộ ràng buộc, kiểm tra tính thỏa được, so sánh điều kiện và chuẩn bị dữ liệu cho các phương pháp xử lý logic. Chuyển về dạng chuẩn là một bài toán về cấu trúc công thức; nó không đồng nghĩa đã tối giản công thức hoặc đã giải xong bài toán thỏa được.

Bài học thuộc chương **Logic mệnh đề**, trình bày định nghĩa, quy trình chuyển đổi bằng tương đương logic, cách xây dựng từ bảng chân lý và những giới hạn cần chú ý khi công thức lớn.

## 1. Literal, mệnh đề tuyển và hạng hội

### 1.1. Literal là đơn vị cơ bản

Một **literal** là một biến mệnh đề hoặc phủ định trực tiếp của một biến mệnh đề:

```text
p, q, r, ¬p, ¬q, ¬r
```

Ví dụ:

| Cách viết | Là literal? | Lý do |
|---|---|---|
| p | Có | Một biến mệnh đề |
| ¬p | Có | Phủ định trực tiếp một biến |
| p ∨ q | Không | Có phép nối giữa hai literal |
| ¬(p ∨ q) | Không | Phủ định một công thức ghép |
| ¬¬p | Chưa ở dạng literal như đang viết | Có thể rút gọn tương đương thành p |

Khi xét công thức có đúng dạng chuẩn hay chưa, ta nhìn cấu trúc hiện tại. Một công thức có thể dễ chuyển thành dạng chuẩn nhưng chưa có dạng đó ở cách viết ban đầu.

### 1.2. Mệnh đề tuyển và hạng hội

Một **mệnh đề tuyển**, hay clause, là phép “hoặc” của các literal:

```text
p ∨ ¬q ∨ r
```

Một **hạng hội**, hay term, là phép “và” của các literal:

```text
p ∧ ¬q ∧ r
```

Một literal đơn lẻ có thể được xem vừa là mệnh đề tuyển một literal, vừa là hạng hội một literal. Chẳng hạn p không cần thêm phép nối giả tạo để được đưa vào các định nghĩa bên dưới.

Trong bài, các mệnh đề tuyển hoặc hạng hội ban đầu có thể chứa literal lặp hay một cặp đối lập. Ta sẽ xử lý chúng bằng các quy tắc rút gọn sau khi xác định cấu trúc.

## 2. Dạng chuẩn hội: hội của các tuyển

Một công thức ở **dạng chuẩn hội**, viết tắt CNF từ Conjunctive Normal Form, nếu nó là phép hội của các mệnh đề tuyển:

```text
C₁ ∧ C₂ ∧ ... ∧ C_k
```

Mỗi `C_i` là một phép tuyển các literal.

Ví dụ:

```text
(p ∨ ¬q) ∧ (r ∨ q ∨ ¬s) ∧ p
```

Công thức có ba mệnh đề tuyển. Mệnh đề cuối chỉ có một literal p.

Cách đọc CNF:

> Phải thỏa mọi mệnh đề tuyển; trong mỗi mệnh đề tuyển, chỉ cần ít nhất một literal đúng.

Ví dụ trên đòi hỏi:

- p hoặc ¬q đúng.
- r hoặc q hoặc ¬s đúng.
- p đúng.

Không được chọn một mệnh đề tuyển đúng rồi bỏ qua các mệnh đề còn lại, vì phép nối bên ngoài là “và”.

### 2.1. Một phép tuyển đơn cũng là CNF

```text
p ∨ q ∨ ¬r
```

là CNF có một mệnh đề tuyển. Tương tự, một phép hội toàn các literal như `p ∧ q` là CNF gồm hai mệnh đề tuyển một literal.

Định nghĩa không yêu cầu mỗi mệnh đề tuyển có cùng số literal, cũng không yêu cầu mọi biến phải xuất hiện trong từng mệnh đề.

## 3. Dạng chuẩn tuyển: tuyển của các hội

Một công thức ở **dạng chuẩn tuyển**, viết tắt DNF từ Disjunctive Normal Form, nếu nó là phép tuyển của các hạng hội:

```text
T₁ ∨ T₂ ∨ ... ∨ T_m
```

Mỗi `T_i` là một phép hội các literal.

Ví dụ:

```text
(p ∧ q) ∨ (¬p ∧ r) ∨ ¬s
```

Cách đọc DNF:

> Chỉ cần ít nhất một hạng hội đúng; để một hạng hội đúng, mọi literal bên trong nó phải đúng.

DNF liệt kê các trường hợp đủ làm toàn bộ công thức đúng. CNF liệt kê các yêu cầu mà mọi phương án đúng đều phải đáp ứng.

### 3.1. Dạng chuẩn không nhất thiết là duy nhất

Ví dụ:

```text
p
p ∨ (p ∧ q)
```

đều là DNF và tương đương với nhau. Dạng thứ hai dài hơn nhưng vẫn thỏa cấu trúc định nghĩa.

Tương tự, `p ∧ (p ∨ q)` là một CNF tương đương p. “Đã ở dạng chuẩn” không có nghĩa “không thể rút gọn thêm”.

### 3.2. Có công thức thuộc cả hai dạng

Một literal p là cả CNF và DNF. `p ∨ q` là CNF có một mệnh đề tuyển, đồng thời là DNF có hai hạng hội đơn. `p ∧ q` cũng thuộc cả hai theo cách nhóm tương ứng.

Vì vậy, không nên coi nhãn CNF và DNF là hai nhóm luôn tách rời.

## 4. Những tương đương cần dùng khi chuyển đổi

Ta dùng `≡` để chỉ hai công thức có cùng giá trị chân lý trên mọi phép gán.

### 4.1. Loại kéo theo và tương đương hai chiều

```text
A ⇒ B ≡ ¬A ∨ B

A ⇔ B ≡ (¬A ∨ B) ∧ (¬B ∨ A)
```

Ở đây A và B có thể là công thức ghép. Nếu xuất hiện trong nhiều vị trí, phải giữ nguyên ý nghĩa của chúng ở từng lần thay thế.

Cũng có thể dùng:

```text
A ⇔ B ≡ (A ∧ B) ∨ (¬A ∧ ¬B)
```

Hai lựa chọn tương đương nhưng có thể phù hợp với đích CNF hoặc DNF khác nhau.

### 4.2. Đẩy phủ định vào đến biến

```text
¬¬A ≡ A
¬(A ∧ B) ≡ ¬A ∨ ¬B
¬(A ∨ B) ≡ ¬A ∧ ¬B
```

Hai công thức cuối là các quy tắc De Morgan. Khi đi qua dấu phủ định, “và” và “hoặc” đổi cho nhau, đồng thời mỗi thành phần cũng bị phủ định.

Sau bước này, phủ định chỉ đứng ngay trước biến mệnh đề. Công thức có cấu trúc đó thường được gọi là **dạng chuẩn phủ định**, NNF. NNF là một bước trung gian hữu ích nhưng chưa chắc đã là CNF hay DNF.

### 4.3. Phân phối đúng hướng

Để tạo CNF, dùng phép tuyển phân phối qua phép hội:

```text
A ∨ (B ∧ C) ≡ (A ∨ B) ∧ (A ∨ C)
```

Để tạo DNF, dùng phép hội phân phối qua phép tuyển:

```text
A ∧ (B ∨ C) ≡ (A ∧ B) ∨ (A ∧ C)
```

Nhờ giao hoán, có thể áp dụng khi phần ghép ở bên trái thay vì bên phải. Nhờ kết hợp, có thể bỏ bớt dấu ngoặc giữa các phép nối cùng loại.

Không được đổi tùy ý:

```text
A ∨ (B ∧ C)
```

thành `(A ∨ B) ∧ C`. Phần A phải được kết hợp với cả B lẫn C trong bước phân phối đúng.

## 5. Một quy trình chuyển đổi có thể dùng lại

1. **Xác định công thức và dấu ngoặc.** Phải biết phép nối nào là phép nối ngoài cùng.
2. **Loại `⇒` và `⇔`.** Đưa về các phép `¬`, `∧`, `∨`.
3. **Đẩy phủ định xuống literal.** Dùng De Morgan và phủ định kép.
4. **Chọn đích CNF hoặc DNF.** Dùng đúng hướng phân phối cho đích đó.
5. **Nhóm lại và rút gọn.** Loại lặp, hằng đúng/hằng sai và phần bị hấp thụ khi có thể.
6. **Kiểm tra tương đương.** Với công thức nhỏ, so bảng chân lý hoặc tìm một phép gán làm hai công thức khác nhau.

Viết mỗi bước là một tương đương giúp theo dõi tính đúng đắn. Chỉ chứng minh công thức trước suy ra công thức sau chưa đủ để kết luận chúng có cùng tập mô hình.

## 6. Ví dụ chuyển một công thức sang cả hai dạng

Xét:

```text
F = ¬(p ⇒ q) ∨ (r ∧ s)
```

### 6.1. Loại kéo theo và đẩy phủ định

```text
F ≡ ¬(¬p ∨ q) ∨ (r ∧ s)
  ≡ (p ∧ ¬q) ∨ (r ∧ s)
```

Kết quả đã là DNF: tuyển của hai hạng hội.

Cách đọc:

```text
Hoặc p đúng và q sai,
hoặc r đúng và s đúng.
```

Hai trường hợp có thể đồng thời xảy ra; phép “hoặc” ở đây không loại trường hợp cả hai hạng cùng đúng.

### 6.2. Phân phối để tạo CNF

Từ DNF vừa có:

```text
(p ∧ ¬q) ∨ (r ∧ s)
```

phân phối với r và s:

```text
≡ [(p ∧ ¬q) ∨ r] ∧ [(p ∧ ¬q) ∨ s]
```

Tiếp tục phân phối từng ngoặc:

```text
≡ (p ∨ r) ∧ (¬q ∨ r) ∧ (p ∨ s) ∧ (¬q ∨ s)
```

Đây là CNF có bốn mệnh đề tuyển.

Hai dạng nhìn khác nhau nhưng cùng đúng trên chính những phép gán làm công thức gốc đúng. Chẳng hạn p đúng, q sai làm hạng thứ nhất của DNF đúng, đồng thời cũng làm đủ bốn mệnh đề của CNF đúng bất kể r và s.

### 6.3. Vì sao có bốn mệnh đề?

Ta có hai literal trong hạng thứ nhất và hai literal trong hạng thứ hai. Phân phối tạo các tổ hợp lấy một literal từ mỗi hạng:

```text
p với r
¬q với r
p với s
¬q với s
```

Việc công thức dài hơn sau chuyển đổi là bình thường. Một dạng thuận tiện cho cách xử lý này có thể dài hơn dạng thuận tiện cho cách xử lý khác.

## 7. Ví dụ chuyển từ CNF sang DNF

Xét:

```text
G = (p ∨ q) ∧ (¬p ∨ r)
```

Đây đã là CNF. Để tạo DNF, phân phối:

```text
G ≡ (p ∧ ¬p) ∨ (p ∧ r) ∨ (q ∧ ¬p) ∨ (q ∧ r)
```

Hạng `p ∧ ¬p` luôn sai, nên loại khỏi phép tuyển:

```text
G ≡ (p ∧ r) ∨ (¬p ∧ q) ∨ (q ∧ r)
```

Kết quả là một DNF hợp lệ. Chưa cần tìm dạng ngắn nhất để hoàn thành yêu cầu chuyển đổi.

Một phép gán làm G đúng phải thỏa cả hai ngoặc của CNF. Trong DNF, nó phải rơi vào ít nhất một trong những trường hợp hạng hội đã liệt kê. Hai cách đọc bổ sung cho nhau.

## 8. Rút gọn mà vẫn giữ ý nghĩa

Một số quy tắc hữu ích:

```text
A ∨ A ≡ A
A ∧ A ≡ A
A ∨ ¬A ≡ ⊤
A ∧ ¬A ≡ ⊥
A ∧ ⊤ ≡ A
A ∨ ⊥ ≡ A
A ∨ (A ∧ B) ≡ A
A ∧ (A ∨ B) ≡ A
```

`⊤` là hằng đúng, `⊥` là hằng sai.

### 8.1. Loại cả mệnh đề tuyển hoặc hạng hội khi phù hợp

Trong CNF:

```text
(p ∨ ¬p ∨ q) ∧ C
```

ngoặc đầu hằng đúng, nên toàn bộ tương đương C. Ta loại cả mệnh đề tuyển hằng đúng, không phải chỉ xóa p và ¬p rồi giữ q.

Trong DNF:

```text
(p ∧ ¬p ∧ q) ∨ T
```

hạng đầu hằng sai, nên toàn bộ tương đương T. Ta loại cả hạng hội mâu thuẫn.

### 8.2. Hấp thụ các phần mạnh hoặc yếu hơn

Ví dụ CNF:

```text
(p ∨ q) ∧ (p ∨ q ∨ r) ≡ p ∨ q
```

Khi `p ∨ q` đúng, mệnh đề dài hơn tự đúng. Giữ mệnh đề dài hơn không tạo thêm ràng buộc.

Ví dụ DNF:

```text
(p ∧ q) ∨ (p ∧ q ∧ r) ≡ p ∧ q
```

Trường hợp dài hơn đã nằm trong trường hợp ngắn hơn. Nó không tạo thêm mô hình cho phép tuyển.

Các quy tắc này có thể giúp giảm công thức, nhưng bài toán tìm dạng nhỏ nhất là một mục tiêu riêng. Không nên gọi một kết quả “tối giản” chỉ vì đã áp dụng vài phép rút gọn.

### 8.3. Trường hợp hằng đúng và hằng sai

Một bảng chân lý toàn đúng hoặc toàn sai cần cách biểu diễn tương ứng. Ta có thể dùng trực tiếp `⊤` và `⊥` như các dạng đặc biệt.

Nếu dùng quy ước về phép nối rỗng:

- Hội của không mệnh đề nào được hiểu là `⊤`.
- Tuyển của không hạng nào được hiểu là `⊥`.

Một mệnh đề tuyển rỗng có giá trị sai; vì thế CNF chứa một mệnh đề tuyển rỗng là không thỏa được. Một hạng hội rỗng có giá trị đúng; vì thế DNF chứa một hạng như vậy là hằng đúng. Nếu một công cụ dùng các trường hợp rỗng, phải đọc đúng quy ước của nó.

## 9. Dạng đầy đủ từ bảng chân lý

CNF và DNF thông thường không yêu cầu mọi biến xuất hiện ở từng thành phần. **Dạng đầy đủ**, thường gọi là dạng chính tắc trong ngữ cảnh này, bổ sung yêu cầu mỗi hạng hoặc mệnh đề chứa mỗi biến đúng một lần, dưới dạng khẳng định hoặc phủ định.

### 9.1. Xây DNF đầy đủ từ các hàng đúng

Với mỗi hàng làm công thức đúng:

- Biến nhận đúng thì lấy literal khẳng định.
- Biến nhận sai thì lấy literal phủ định.
- Hội tất cả literal để tạo một hạng đúng chính xác ở hàng đó.

Sau đó tuyển các hạng.

Ví dụ `H = p ⇒ q`:

| p | q | H | Hạng cho hàng đúng |
|---|---|---|---|
| Đúng | Đúng | Đúng | p ∧ q |
| Đúng | Sai | Sai | Không lấy |
| Sai | Đúng | Đúng | ¬p ∧ q |
| Sai | Sai | Đúng | ¬p ∧ ¬q |

DNF đầy đủ là:

```text
H ≡ (p ∧ q) ∨ (¬p ∧ q) ∨ (¬p ∧ ¬q)
```

Mỗi hạng chọn đúng một hàng của bảng, nên phép tuyển chọn đúng toàn bộ các hàng H đúng.

### 9.2. Xây CNF đầy đủ từ các hàng sai

Với mỗi hàng làm công thức sai, tạo một mệnh đề tuyển sai chính xác ở hàng đó:

- Biến nhận đúng thì lấy literal phủ định, để literal đó sai tại hàng.
- Biến nhận sai thì lấy literal khẳng định, cũng để literal sai tại hàng.
- Tuyển các literal rồi hội các mệnh đề tạo được.

Trong bảng trên, chỉ hàng p đúng, q sai làm H sai. Mệnh đề tuyển tương ứng là:

```text
¬p ∨ q
```

Đây chính là CNF đầy đủ của H đối với tập biến `{p, q}`.

Dấu literal trong cách dựng CNF ngược với cách dựng DNF. DNF cần hạng đúng ở hàng được chọn; CNF cần mệnh đề sai ở hàng cần loại.

### 9.3. Vì sao luôn có thể tìm một dạng chuẩn tương đương?

Với hữu hạn biến mệnh đề, bảng chân lý có hữu hạn hàng. Ta có thể liệt kê mọi hàng đúng để tạo DNF hoặc mọi hàng sai để tạo CNF. Các trường hợp không có hàng đúng hay không có hàng sai được xử lý bằng `⊥` và `⊤` hoặc quy ước phép nối rỗng.

Cách dựng này chứng minh sự tồn tại của các dạng chuẩn, nhưng không bảo đảm công thức tạo ra ngắn hay thuận tiện để tính toán.

## 10. Kích thước có thể tăng rất nhanh

Xét họ công thức:

```text
(a₁ ∧ b₁) ∨ (a₂ ∧ b₂) ∨ ... ∨ (a_k ∧ b_k)
```

Giả sử các biến được ghi là phân biệt. Công thức ban đầu có k hạng hội. Phân phối trực tiếp để tạo CNF sẽ tạo các mệnh đề bằng cách chọn một literal từ mỗi cặp, nên có `2^k` tổ hợp được tạo ra theo cách này.

Theo chiều ngược lại:

```text
(a₁ ∨ b₁) ∧ (a₂ ∨ b₂) ∧ ... ∧ (a_k ∨ b_k)
```

phân phối trực tiếp sang DNF cũng tạo `2^k` hạng.

Do đó, một quy trình đúng về logic vẫn có thể tạo ra đầu ra rất lớn. Không nên coi chuyển đổi bằng phân phối là một thao tác luôn rẻ chỉ vì các quy tắc riêng lẻ đơn giản.

Với bài toán nhỏ, viết rõ từng bước giúp học và kiểm tra. Với bài toán lớn, cần chọn biểu diễn và phương pháp phù hợp với mục tiêu xử lý.

## 11. Phân biệt tương đương với bảo toàn tính thỏa được

### 11.1. Chuyển đổi bằng các luật trên giữ cùng tập mô hình

Nếu chỉ dùng các phép tương đương trên cùng các biến, công thức trước và sau có cùng giá trị trên mọi phép gán. Đây là yêu cầu mạnh hơn việc cả hai chỉ cùng có hoặc cùng không có mô hình.

Trong một số cách mã hóa để kiểm tra thỏa được, ta giới thiệu **biến phụ** để tránh khai triển lớn. Khi đó phải nói rõ quan hệ giữa công thức mới và cũ.

### 11.2. Ví dụ giới thiệu một biến phụ

Xét:

```text
F = (p ∧ q) ∨ r
```

Đưa vào biến mới z với ý nghĩa `z ⇔ (p ∧ q)`. Công thức mới gồm yêu cầu `z ∨ r` và các ràng buộc định nghĩa z. Chúng có thể viết ở CNF:

```text
G = (z ∨ r)
    ∧ (¬z ∨ p)
    ∧ (¬z ∨ q)
    ∧ (z ∨ ¬p ∨ ¬q)
```

Ba mệnh đề cuối buộc z bằng đúng giá trị `p ∧ q`:

- z đúng thì cả p và q phải đúng.
- p và q cùng đúng thì z phải đúng.

Với mỗi phép gán cho p, q, r, F đúng khi và chỉ khi có một giá trị z làm G đúng. Do đó F và G cùng có mô hình hoặc cùng không có mô hình khi được xét với quan hệ mở rộng này.

Nhưng không được nói G và F có cùng giá trị với mọi phép gán tùy ý cho cả p, q, r, z. Ví dụ, p và q đúng, r sai làm F đúng; nếu tùy ý đặt z sai thì G sai.

Biến phụ giúp mã hóa quan hệ, nhưng giá trị của nó bị ràng buộc. Khi mục tiêu là chuyển đổi tương đương trực tiếp trên các biến gốc, không thể thêm hoặc bỏ các biến ấy mà không giải thích.

## 12. Dùng dạng nào cho câu hỏi nào?

| Mục tiêu đọc hoặc xử lý | Cách nhìn hữu ích |
|---|---|
| Liệt kê những yêu cầu phải cùng đáp ứng | CNF |
| Liệt kê những trường hợp đủ làm điều kiện đúng | DNF |
| Dựng công thức từ các hàng đúng của bảng | DNF đầy đủ |
| Loại những hàng sai của bảng | CNF đầy đủ |
| Chuẩn bị bộ ràng buộc cho phương pháp xử lý theo clause | CNF với quy ước mã hóa rõ ràng |
| Tìm một điều kiện hiển thị dễ hiểu cho người đọc | Chọn dạng theo ý nghĩa và độ dài thực tế |

DNF cho phép kiểm tra tính thỏa được bằng cách xem có hạng nào không chứa mâu thuẫn giữa một biến và phủ định của chính nó hay không, vì chỉ cần một hạng đúng. Với CNF, các mệnh đề tuyển phải thỏa đồng thời, nên những lựa chọn literal có thể tương tác giữa các mệnh đề. Việc từng mệnh đề riêng có thể đúng chưa đủ bảo đảm toàn bộ CNF thỏa được.

Không có dạng nào tự động tốt nhất cho mọi nhiệm vụ. Cấu trúc và kích thước của công thức, cùng mục tiêu kiểm tra, quyết định cách biểu diễn phù hợp.

## 13. Bài tập tự kiểm tra

### Bài 1: Nhận diện cấu trúc

Cho biết công thức nào đã là CNF, DNF hoặc cả hai ở cách viết hiện tại:

```text
A. (p ∨ q) ∧ r
B. (p ∧ q) ∨ ¬r
C. p ∨ ¬q
D. ¬(p ∨ q)
```

### Bài 2: Chuyển đổi đơn giản

Chuyển `p ⇒ (q ∧ r)` sang CNF bằng các phép tương đương. Sau đó viết một DNF tương đương.

### Bài 3: Đẩy phủ định

Chuyển `¬[(p ∨ q) ∧ r]` về dạng phủ định chỉ đứng trước biến. Kết quả đã là CNF hoặc DNF chưa?

### Bài 4: Rút gọn đúng phần

Rút gọn:

```text
A. (p ∨ ¬p ∨ q) ∧ r
B. (p ∧ ¬p ∧ q) ∨ r
```

Vì sao không được chỉ xóa p và ¬p rồi giữ q trong ngoặc?

### Bài 5: Dạng đầy đủ

Với hai biến p, q, công thức H đúng ở đúng hai hàng p đúng, q sai và p sai, q đúng. Viết DNF đầy đủ từ hai hàng đúng và CNF đầy đủ từ hai hàng sai.

### Bài 6: Biến phụ

Trong ví dụ phần 11, nếu p đúng, q đúng, r sai thì phải chọn z thế nào để G đúng? Nếu chọn z khác, điều đó có làm F sai không? Giải thích vì sao hai công thức không tương đương trực tiếp trên mọi phép gán bốn biến.

## 14. Gợi ý lời giải

**Bài 1.** A là CNF, chưa là DNF theo cấu trúc đang viết. B là DNF, chưa là CNF. C thuộc cả hai: một mệnh đề tuyển hoặc tuyển của hai hạng đơn. D chưa ở cả hai dạng vì phủ định đứng trước một công thức ghép; sau De Morgan nó tương đương `¬p ∧ ¬q`, thuộc cả CNF và DNF.

**Bài 2.** `p ⇒ (q ∧ r) ≡ ¬p ∨ (q ∧ r)`. Đây là một DNF nếu xem ¬p là hạng đơn. Phân phối cho CNF `(¬p ∨ q) ∧ (¬p ∨ r)`.

**Bài 3.** `¬[(p ∨ q) ∧ r] ≡ ¬(p ∨ q) ∨ ¬r ≡ (¬p ∧ ¬q) ∨ ¬r`. Đây là DNF. CNF tương đương là `(¬p ∨ ¬r) ∧ (¬q ∨ ¬r)`.

**Bài 4.** A tương đương r vì ngoặc đầu luôn đúng. B tương đương r vì hạng đầu luôn sai. Chỉ xóa hai literal đối lập sẽ thay ngoặc đầu thành q, làm mất tính hằng đúng hoặc hằng sai của toàn bộ thành phần đó và có thể đổi giá trị công thức.

**Bài 5.** DNF đầy đủ là `(p ∧ ¬q) ∨ (¬p ∧ q)`. Hai hàng sai là cùng đúng và cùng sai, nên CNF đầy đủ là `(¬p ∨ ¬q) ∧ (p ∨ q)`. Mỗi mệnh đề CNF loại đúng một trong hai hàng sai.

**Bài 6.** Phải chọn z đúng vì p và q cùng đúng. Chọn z sai làm G sai nhưng không thay giá trị F, vì F không chứa z. Quan hệ cần dùng là phép gán của các biến gốc có thể được mở rộng bằng một giá trị z phù hợp, không phải mọi giá trị z tùy ý đều cho cùng kết quả.

CNF tổ chức công thức thành các yêu cầu đồng thời, còn DNF tổ chức thành các trường hợp có thể chấp nhận. Chuyển đổi có kiểm soát cho phép thay đổi cách nhìn mà giữ ý nghĩa, đồng thời buộc ta theo dõi kích thước công thức và loại bảo đảm đang bảo toàn: cùng giá trị ở mọi phép gán hay chỉ cùng khả năng có một phép gán thỏa được.
