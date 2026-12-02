# Lượng từ với mọi và lượng từ tồn tại

Điều kiện `x > 0` phụ thuộc vào giá trị x. Muốn nói về toàn bộ một miền hoặc khẳng định rằng có một giá trị phù hợp, ta cần **lượng từ**. Hai lượng từ cơ bản là **với mọi**, ký hiệu `∀`, và **tồn tại**, ký hiệu `∃`.

Trong khoa học máy tính, chúng xuất hiện trong những yêu cầu như “mọi chỉ số truy cập đều hợp lệ”, “có ít nhất một phần tử bằng khóa tìm kiếm” hoặc “mỗi đầu vào hợp lệ đều tạo kết quả đúng”. Lượng từ cho biết phạm vi của bảo đảm; đổi “mọi” thành “có một” có thể làm một đặc tả mạnh trở thành một điều kiện rất yếu.

Bài học thuộc chương **Logic vị từ**, xây dựng cách đọc, viết và kiểm tra các phát biểu lượng hóa. Ta dùng các lượng từ giới hạn trên những tập được nêu rõ; các tập giới hạn này có thể rỗng nếu không có giả thiết khác.

## 1. Từ vị từ đến phát biểu có lượng từ

Một **vị từ** mô tả một tính chất hoặc quan hệ phụ thuộc vào đối tượng. Ví dụ:

```text
P(x): x > 0
R(x, y): x < y
```

Nếu x được phép thay đổi, P(x) đúng với một số giá trị và sai với những giá trị khác. Có hai cách quen thuộc để tạo phát biểu có chân lý xác định:

- Cố định các biến bằng những đối tượng cụ thể.
- Dùng lượng từ để ràng buộc các biến trong phạm vi xác định.

Ví dụ:

```text
P(3): 3 > 0
∀x ∈ ℝ, P(x)
∃x ∈ ℝ, P(x)
```

Dòng đầu đúng. Dòng thứ hai nói mọi số thực đều dương và sai. Dòng thứ ba nói có ít nhất một số thực dương và đúng.

Lượng từ không thay thế định nghĩa của vị từ hay miền. Cần biết x chạy trong tập nào và P(x) có nghĩa gì trước khi đánh giá.

## 2. Lượng từ với mọi: bảo đảm cho từng phần tử

### 2.1. Cách đọc và ý nghĩa

```text
∀x ∈ D, P(x)
```

đọc là “với mọi x thuộc D, P(x) đúng”. Phát biểu đúng khi không có phần tử nào trong D vi phạm P.

Ví dụ:

```text
∀n ∈ ℤ, n² ≥ 0
```

nói bình phương của mọi số nguyên đều không âm. Để chứng minh, cần một lập luận áp dụng cho một số nguyên tùy ý, không chỉ thử vài số.

Nếu D hữu hạn, có thể kiểm tra từng phần tử. Với `D = {1, 2, 3}`:

```text
∀x ∈ D, P(x)
```

tương đương:

```text
P(1) ∧ P(2) ∧ P(3)
```

Mọi thành phần đều phải đúng.

### 2.2. Một phản ví dụ đủ để làm phát biểu sai

Xét:

```text
∀n ∈ ℤ, n > 0
```

Chọn n bằng 0. Nó thuộc đúng miền nhưng không thỏa `n > 0`, nên phát biểu phổ quát sai. Giá trị này là một **phản ví dụ**.

Phản ví dụ phải thuộc miền và thỏa các giả thiết liên quan. Muốn bác bỏ câu “mọi số nguyên dương đều lớn hơn hoặc bằng 1”, không thể dùng số 0 vì nó không thuộc miền số nguyên dương.

### 2.3. “Mọi” không có nghĩa “đa số”

Chín trăm chín mươi chín phần tử đúng và một phần tử sai vẫn làm phát biểu “mọi phần tử đều thỏa P” sai. Lượng từ phổ quát không biểu diễn tỷ lệ cao hay xác suất lớn.

Nếu yêu cầu thực tế là “ít nhất 99% phần tử đạt điều kiện”, cần một mô hình đếm hoặc xác suất phù hợp. Không thể thay bằng `∀` mà giữ nguyên ý nghĩa.

## 3. Lượng từ tồn tại: cần ít nhất một nhân chứng

### 3.1. Cách đọc và ý nghĩa

```text
∃x ∈ D, P(x)
```

đọc là “tồn tại ít nhất một x thuộc D sao cho P(x) đúng”. Một phần tử như vậy gọi là **nhân chứng**.

Ví dụ:

```text
∃n ∈ ℤ, n² = 4
```

đúng vì có thể chọn n bằng 2. Giá trị −2 cũng là một nhân chứng.

Để chứng minh tồn tại, chỉ ra một nhân chứng phù hợp thường là cách trực tiếp nhất. Cũng có những chứng minh tồn tại không đưa ra cách tính nhân chứng cụ thể; bản thân lượng từ chỉ khẳng định có đối tượng phù hợp.

### 3.2. Tồn tại không có nghĩa duy nhất

Phát biểu `∃n ∈ ℤ, n² = 4` đúng dù có hai nghiệm. Từ “tồn tại” không mặc nhiên yêu cầu đúng một đối tượng.

Nếu cần tính duy nhất, phải bổ sung điều kiện. Ký hiệu `∃!` thường được dùng cho “tồn tại duy nhất”, nhưng nó là yêu cầu mạnh hơn lượng từ tồn tại thông thường.

Tương tự, “có một phần tử thỏa P” theo nghĩa logic cũng không khẳng định các phần tử khác đều không thỏa P. Có thể mọi phần tử đều thỏa.

### 3.3. Một lần thử thất bại chưa bác bỏ sự tồn tại

Nếu kiểm tra n bằng 0 và thấy `n² ≠ 4`, ta chỉ biết 0 không phải nhân chứng. Không thể kết luận không có số nguyên nào có bình phương bằng 4.

Để chứng minh phát biểu tồn tại sai, phải loại được mọi đối tượng trong miền. Với miền hữu hạn, có thể kiểm tra đủ. Với miền vô hạn, thường cần lập luận tổng quát.

### 3.4. Trên miền hữu hạn, tồn tại là một phép tuyển

Với `D = {1, 2, 3}`:

```text
∃x ∈ D, P(x)
```

tương đương:

```text
P(1) ∨ P(2) ∨ P(3)
```

Chỉ cần một thành phần đúng. Như vậy, trên miền hữu hạn, hai lượng từ liên hệ trực tiếp với phép hội và phép tuyển của logic mệnh đề.

## 4. Miền lượng hóa quyết định chân lý

So sánh:

```text
A. ∃x ∈ ℤ, 2x = 1
B. ∃x ∈ ℝ, 2x = 1
```

A sai vì không có số nguyên nào bằng 1/2. B đúng với nhân chứng x bằng 1/2.

Một ví dụ khác:

```text
∀x ∈ {1, 2, 3}, x > 0
∀x ∈ {−1, 1, 2}, x > 0
```

Dòng đầu đúng, dòng sau sai vì −1 là phản ví dụ.

Khi một phát biểu lượng hóa có vẻ sai hoặc thiếu điều kiện, việc đầu tiên nên kiểm tra là miền. Đừng tự ngầm thu hẹp miền chỉ để câu trở nên đúng.

### 4.1. Giới hạn miền bằng điều kiện

Giả sử các biến đang chạy trong một miền nền U và D là tập con của U. Với các vị từ được diễn giải trên miền nền, ta có cách viết:

```text
∀x ∈ D, P(x)
≡ ∀x ∈ U, (x ∈ D ⇒ P(x))

∃x ∈ D, P(x)
≡ ∃x ∈ U, (x ∈ D ∧ P(x))
```

Hai lượng từ dùng phép nối khác nhau:

- Với mọi: chỉ yêu cầu P ở các phần tử thuộc D, nên dùng kéo theo.
- Tồn tại: nhân chứng phải vừa thuộc D vừa thỏa P, nên dùng phép hội.

Ví dụ:

```text
∀x ∈ ℤ, (x > 0 ⇒ x² > 0)
```

chỉ khẳng định bình phương dương cho các số nguyên dương. Những x không dương không phải trường hợp vi phạm của phát biểu này chỉ vì tiền đề sai.

### 4.2. Dùng kéo theo sai chỗ có thể tạo nhân chứng không mong muốn

Muốn nói “có số nguyên dương có bình phương bằng 4”, viết:

```text
∃x ∈ ℤ, (x > 0 ∧ x² = 4)
```

Nếu thay phép hội bằng kéo theo:

```text
∃x ∈ ℤ, (x > 0 ⇒ x² = 4)
```

thì x bằng 0 đã làm công thức bên trong đúng vì tiền đề sai. Nó không bảo đảm tìm được một số dương có tính chất mong muốn.

Ngược lại, viết `∀x ∈ ℤ, (x > 0 ∧ x² > 0)` sẽ yêu cầu mọi số nguyên đều dương, không còn là cách giới hạn phát biểu vào các số dương.

## 5. Phạm vi lượng từ và biến tự do

### 5.1. Dùng ngoặc để biết phần nào được lượng hóa

Trong:

```text
∀x ∈ D, (P(x) ∧ Q(x))
```

x được ràng buộc trong cả P(x) lẫn Q(x). Nếu viết một công thức dài, dấu ngoặc giúp tránh nhầm phần thuộc phạm vi lượng từ.

Tương tự:

```text
(∀x ∈ D, P(x)) ∧ Q(y)
```

chỉ lượng hóa phần P theo x. y trong Q(y) còn cần được gán, cố định hoặc lượng hóa ở nơi khác.

### 5.2. Có lượng từ chưa chắc đã hết biến tự do

Cho `D = {1, 2}` cố định, xét:

```text
∀x ∈ D, x ≤ y
```

x được lượng hóa nhưng y chưa được xác định. Với y bằng 2, khẳng định về mọi x đúng; với y bằng 0, nó sai.

Cần kiểm tra mọi biến, không chỉ biến đứng cạnh lượng từ. Một công thức có thể chứa lượng từ mà vẫn phụ thuộc vào tham số hoặc biến tự do từ ngữ cảnh.

### 5.3. Đổi tên biến bị ràng buộc

Hai cách viết:

```text
∀x ∈ D, P(x)
∀t ∈ D, P(t)
```

có cùng ý nghĩa nếu t là tên mới phù hợp và việc đổi được thực hiện nhất quán, không làm lẫn với một biến khác trong công thức.

Tên biến lượng hóa là ký hiệu cục bộ. Nó không chọn một phần tử đặc biệt chỉ vì được đặt tên x hay t.

## 6. Miền rỗng: phổ quát đúng, tồn tại sai

Nếu D rỗng:

```text
∀x ∈ D, P(x) là đúng.
∃x ∈ D, P(x) là sai.
```

Lý do:

- Không có phần tử nào của D để làm phản ví dụ cho phát biểu phổ quát.
- Không có phần tử nào để làm nhân chứng cho phát biểu tồn tại.

Đây là quy ước của lượng từ giới hạn trên tập rỗng. Nó tương ứng với phép hội rỗng có giá trị đúng và phép tuyển rỗng có giá trị sai.

### 6.1. Không được suy tồn tại chỉ từ phổ quát

Từ:

```text
∀x ∈ D, P(x)
```

không thể luôn suy ra `∃x ∈ D, P(x)`, vì D có thể rỗng. Nếu đã biết D không rỗng, ta có thể chọn một phần tử trong D rồi dùng tính phổ quát để có nhân chứng.

### 6.2. Ví dụ dãy rỗng

Với dãy a có độ dài n, đặt:

```text
I_n = {i ∈ ℤ | 0 ≤ i < n}
```

Khi n bằng 0, I_n rỗng. Câu “mọi phần tử của a đều không âm” đúng theo lượng từ phổ quát, nhưng câu “có một phần tử của a bằng 0” sai.

Điều này không nói dãy rỗng chứa một phần tử đặc biệt nào. Nó chỉ phản ánh hai yêu cầu logic khác nhau.

Nếu một thao tác cần lấy phần tử lớn nhất, chỉ giả thiết “mọi phần tử đều không âm” chưa đủ bảo đảm có phần tử để lấy. Cần thêm yêu cầu không rỗng hoặc một hợp đồng riêng cho trường hợp rỗng.

## 7. Phủ định lượng từ

Hai quy tắc cơ bản:

```text
¬(∀x ∈ D, P(x)) ≡ ∃x ∈ D, ¬P(x)
¬(∃x ∈ D, P(x)) ≡ ∀x ∈ D, ¬P(x)
```

Phủ định đổi “mọi” thành “có ít nhất một”, đổi “có ít nhất một” thành “mọi”, đồng thời phủ định tính chất bên trong.

### 7.1. “Không phải mọi” khác “mọi đều không”

Phủ định câu:

```text
Mọi phần tử của a đều dương.
```

là:

```text
Có ít nhất một phần tử của a không dương.
```

Nó không yêu cầu mọi phần tử đều không dương. Dãy `(2, 0, 5)` đã làm câu “mọi phần tử dương” sai vì có 0, dù các phần tử còn lại vẫn dương.

### 7.2. “Không tồn tại” là một bảo đảm phổ quát

Phủ định câu:

```text
Có một chỉ số i hợp lệ sao cho a_i = q.
```

là:

```text
Với mọi chỉ số i hợp lệ, a_i ≠ q.
```

Đây là ý nghĩa của kết quả “không tìm thấy” trong một đặc tả tìm kiếm đầy đủ. Nó yêu cầu loại được toàn bộ các vị trí, không chỉ nói vị trí vừa thử không khớp.

### 7.3. Các quy tắc vẫn đúng trên miền rỗng

Khi D rỗng, `∀x ∈ D, P(x)` đúng nên phủ định sai; `∃x ∈ D, ¬P(x)` cũng sai. Chiều còn lại tương tự.

Việc quy tắc phủ định hoạt động nhất quán là một lý do quan trọng để dùng quy ước phổ quát đúng và tồn tại sai trên tập rỗng.

## 8. Cách chứng minh và bác bỏ hai loại phát biểu

| Mục tiêu | Điều cần làm |
|---|---|
| Chứng minh `∀x ∈ D, P(x)` | Lập luận cho phần tử tùy ý hoặc kiểm tra đủ miền hữu hạn |
| Bác bỏ `∀x ∈ D, P(x)` | Tìm một x thuộc D với P(x) sai |
| Chứng minh `∃x ∈ D, P(x)` | Chỉ ra hoặc chứng minh có một nhân chứng phù hợp |
| Bác bỏ `∃x ∈ D, P(x)` | Chứng minh mọi x thuộc D đều không thỏa P |

### 8.1. Ví dụ chứng minh phổ quát

Phát biểu:

```text
∀n ∈ ℤ, n chẵn ⇒ n² chẵn
```

Lấy một số nguyên n tùy ý. Nếu n chẵn, có số nguyên k sao cho `n = 2k`. Khi đó:

```text
n² = 4k² = 2(2k²)
```

Vì `2k²` là số nguyên, n² chẵn. Lập luận không phụ thuộc vào một giá trị riêng của n, nên áp dụng cho mọi n trong miền.

### 8.2. Ví dụ nhân chứng tồn tại

Phát biểu:

```text
∃n ∈ ℤ, n > 10 và n chẵn
```

Chọn n bằng 12. Nó là số nguyên, lớn hơn 10 và chẵn, nên đáp ứng toàn bộ điều kiện. Chỉ cần một nhân chứng, không cần liệt kê mọi số chẵn lớn hơn 10.

### 8.3. Nhân chứng không được chọn tùy tiện khi chưa kiểm tra

Từ `∃x ∈ D, P(x)`, ta biết có một đối tượng phù hợp. Không được kết luận một phần tử cụ thể tùy ý, chẳng hạn 0, cũng thỏa P.

Trong một lập luận, có thể đặt tên mới cho một nhân chứng chưa biết và dùng các tính chất đã được bảo đảm. Nhưng không được gán thêm thuộc tính riêng của nó mà phát biểu tồn tại chưa cung cấp.

## 9. Khi có nhiều lượng từ, thứ tự lựa chọn quan trọng

Xét:

```text
∀n ∈ ℤ, ∃m ∈ ℤ, m > n
```

Phát biểu đúng: với mỗi n, có thể chọn `m = n + 1`. Giá trị m được phép phụ thuộc vào n.

Đổi thứ tự:

```text
∃m ∈ ℤ, ∀n ∈ ℤ, m > n
```

thì yêu cầu một số nguyên m lớn hơn mọi số nguyên n. Phát biểu sai: với bất kỳ m nào được chọn, lấy n bằng m thì điều kiện `m > n` không đúng.

Cách đọc theo bước:

- `∀n ∃m`: nhận một n bất kỳ, sau đó được chọn m phù hợp với n.
- `∃m ∀n`: phải chọn một m dùng được cho tất cả n.

Không nên đổi vị trí các lượng từ chỉ để câu thuận tai. Các bài về lượng từ lồng nhau sẽ phát triển đầy đủ hơn các quan hệ phụ thuộc này.

## 10. Lượng từ kết hợp với phép hội và phép tuyển

Một số cách tách là đúng:

```text
∀x ∈ D, (P(x) ∧ Q(x))
≡ (∀x ∈ D, P(x)) ∧ (∀x ∈ D, Q(x))

∃x ∈ D, (P(x) ∨ Q(x))
≡ (∃x ∈ D, P(x)) ∨ (∃x ∈ D, Q(x))
```

Nhưng không được phân phối mọi lượng từ qua mọi phép nối theo cùng một cách.

### 10.1. Hai tồn tại riêng có thể dùng hai nhân chứng khác nhau

Cho `D = {−1, 1}`, P(x) là `x > 0`, Q(x) là `x < 0`.

```text
(∃x ∈ D, P(x)) ∧ (∃x ∈ D, Q(x))
```

đúng, với hai nhân chứng 1 và −1. Nhưng:

```text
∃x ∈ D, (P(x) ∧ Q(x))
```

sai, vì cần cùng một x vừa dương vừa âm.

### 10.2. Mỗi phần tử thỏa một lựa chọn không có nghĩa có một lựa chọn chung cho mọi phần tử

Cho `D = {1, 2}`, P(x) là “x lẻ”, Q(x) là “x chẵn”. Ta có:

```text
∀x ∈ D, (P(x) ∨ Q(x))
```

đúng. Nhưng cả “mọi phần tử lẻ” và “mọi phần tử chẵn” đều sai, nên:

```text
(∀x ∈ D, P(x)) ∨ (∀x ∈ D, Q(x))
```

sai. Lựa chọn đúng có thể khác nhau theo phần tử đang xét.

## 11. Ứng dụng vào dữ liệu và đặc tả thuật toán

### 11.1. Tính chất của một dãy

Cho `a = (4, 0, 7)` đánh số từ 0, với `I_3 = {0, 1, 2}`:

| Phát biểu | Giá trị | Giải thích |
|---|---|---|
| `∀i ∈ I_3, a_i ≥ 0` | Đúng | Cả ba phần tử không âm |
| `∀i ∈ I_3, a_i > 0` | Sai | i = 1 là phản ví dụ |
| `∃i ∈ I_3, a_i = 0` | Đúng | i = 1 là nhân chứng |
| `∃i ∈ I_3, a_i < 0` | Sai | Đã xét đủ ba chỉ số, không có phần tử âm |

Ta lượng hóa trên chỉ số để giữ được thông tin vị trí và các lần xuất hiện lặp. Nếu chỉ quan tâm sự hiện diện của giá trị, có thể dùng một tập giá trị phù hợp; hai cách mô hình phục vụ những câu hỏi khác nhau.

### 11.2. Tìm kiếm

“Tìm thấy q” cần một chỉ số hợp lệ làm nhân chứng:

```text
∃i ∈ I_n, a_i = q
```

Một kết quả trả về chỉ số r phải chứng minh r thuộc I_n và `a_r = q`. Chỉ trả một số tùy ý không đủ làm nhân chứng.

“Không tìm thấy q” cần:

```text
∀i ∈ I_n, a_i ≠ q
```

Kết luận này mạnh hơn việc một vị trí vừa kiểm tra không chứa q. Thuật toán có thể dùng duyệt toàn bộ hoặc một lập luận khác dựa trên cấu trúc dữ liệu để loại các vị trí, nhưng phải bảo đảm kết luận trên toàn miền liên quan.

### 11.3. Tính đúng đắn trên mọi đầu vào

Một bảo đảm thuật toán thường có dạng:

```text
∀input ∈ D,
    Pre(input) ⇒ Post(input, result(input))
```

Đây là cách viết khi kết quả result(input) đã được xác định cho các đầu vào liên quan, chẳng hạn một thuật toán được giả thiết kết thúc trên miền đó. Nếu thuật toán có thể không kết thúc, cần diễn đạt rõ bảo đảm chỉ áp dụng khi kết thúc hoặc bổ sung yêu cầu kết thúc riêng.

Thử thành công một vài input chỉ tạo chứng cứ cho những trường hợp đó. Phát biểu với mọi yêu cầu một bảo đảm trên toàn lớp đầu vào đã nêu.

## 12. Kiểm tra lượng từ bằng thuật toán trên miền hữu hạn

Với tập D hữu hạn và một phép kiểm tra P được xác định, kết thúc trên từng phần tử, ta có thể mô phỏng trực tiếp hai lượng từ.

```text
function all(D, P):
    for each x in D:
        if not P(x):
            return false
    return true
```

Hàm trả sai ngay khi gặp phản ví dụ. Nếu duyệt hết mà không có phản ví dụ, trả đúng. Với D rỗng, nó trả đúng.

```text
function exists(D, P):
    for each x in D:
        if P(x):
            return true
    return false
```

Hàm trả đúng ngay khi gặp nhân chứng. Nếu duyệt hết mà không có, trả sai. Với D rỗng, nó trả sai.

Mỗi hàm kiểm tra P nhiều nhất bằng số phần tử của D. Nếu miền vô hạn, không thể mặc nhiên dùng việc đã duyệt một đoạn hữu hạn mà chưa thấy phản ví dụ để kết luận phổ quát, hoặc chưa thấy nhân chứng để kết luận không tồn tại. Khi đó cần thêm cấu trúc và lập luận phù hợp.

## 13. Những lỗi thường gặp

| Lỗi | Cách sửa |
|---|---|
| Không ghi miền | Nêu tập mà biến được phép chạy qua |
| Thử vài ví dụ rồi kết luận với mọi | Tìm lập luận tổng quát hoặc kiểm tra đủ miền hữu hạn |
| Một ứng viên thất bại rồi kết luận không tồn tại | Loại được toàn miền mới đủ |
| Coi tồn tại là duy nhất | Viết điều kiện duy nhất nếu cần |
| Dùng tồn tại cùng kéo theo để giới hạn miền | Dùng phép hội cho điều kiện của nhân chứng |
| Suy tồn tại từ phổ quát trên miền có thể rỗng | Bổ sung hoặc chứng minh miền không rỗng |
| Phủ định “mọi” thành “mọi đều không” | Đổi thành tồn tại một phản ví dụ |
| Đổi thứ tự lượng từ tùy ý | Theo dõi đối tượng nào được chọn trước và sự phụ thuộc |
| Có lượng từ rồi bỏ qua biến tự do khác | Kiểm tra toàn bộ biến và phạm vi |
| Hai nhân chứng riêng bị coi là cùng một | Dùng cùng biến trong một phép tồn tại nếu cần đồng thời |

## 14. Bài tập tự kiểm tra

### Bài 1: Đánh giá trên miền hữu hạn

Cho `D = {−2, 0, 3}`. Đánh giá:

```text
A. ∀x ∈ D, x ≥ 0
B. ∃x ∈ D, x ≥ 0
C. ∃x ∈ D, x² = 4
D. ∀x ∈ D, x² ≥ 0
```

Nêu nhân chứng hoặc phản ví dụ khi phù hợp.

### Bài 2: Viết bằng lượng từ

Với dãy a có n phần tử đánh số từ 0, viết:

1. Mọi phần tử đều bằng 0.
2. Có ít nhất một phần tử âm.
3. Không có phần tử nào bằng q.

### Bài 3: Phủ định

Phủ định hai câu bằng lượng từ:

```text
A. ∀x ∈ D, P(x)
B. ∃x ∈ D, (P(x) ∧ Q(x))
```

Đẩy phủ định của B vào đến các vị từ P và Q.

### Bài 4: Miền rỗng

Với D rỗng, đánh giá `∀x ∈ D, x = x` và `∃x ∈ D, x = x`. Từ câu thứ nhất có thể suy ra D có phần tử không?

### Bài 5: Điều kiện của nhân chứng

Muốn nói “có một số nguyên lớn hơn 5 và chẵn”, vì sao phải dùng:

```text
∃n ∈ ℤ, (n > 5 ∧ n chẵn)
```

thay vì thay phép hội bằng kéo theo? Tìm một nhân chứng không đúng ý định nhưng vẫn làm công thức kéo theo đúng.

### Bài 6: Thứ tự lượng từ

So sánh:

```text
A. ∀n ∈ ℤ, ∃m ∈ ℤ, m > n
B. ∃m ∈ ℤ, ∀n ∈ ℤ, m > n
```

Câu nào đúng? Ở A, m có được phụ thuộc n không?

## 15. Gợi ý lời giải

**Bài 1.** A sai, với phản ví dụ −2. B đúng, có thể chọn 0 hoặc 3. C đúng, nhân chứng −2. D đúng vì bình phương của từng số trong miền đều không âm.

**Bài 2.** Đặt `I_n = {i ∈ ℤ | 0 ≤ i < n}`. Các câu tương ứng là `∀i ∈ I_n, a_i = 0`; `∃i ∈ I_n, a_i < 0`; và `∀i ∈ I_n, a_i ≠ q`. Câu cuối cũng tương đương phủ định của `∃i ∈ I_n, a_i = q`.

**Bài 3.** Phủ định A là `∃x ∈ D, ¬P(x)`. Phủ định B là `∀x ∈ D, ¬(P(x) ∧ Q(x))`, tương đương `∀x ∈ D, (¬P(x) ∨ ¬Q(x))`.

**Bài 4.** Phát biểu phổ quát đúng, phát biểu tồn tại sai. Không thể suy D có phần tử từ một phát biểu phổ quát đúng trên D. Cần thông tin không rỗng riêng.

**Bài 5.** Nhân chứng phải đồng thời thỏa giới hạn lớn hơn 5 và tính chẵn, nên cần phép hội. Nếu dùng kéo theo, n bằng 1 làm tiền đề `n > 5` sai, khiến kéo theo đúng dù không thỏa yêu cầu số lớn hơn 5 và chẵn.

**Bài 6.** A đúng với lựa chọn `m = n + 1`, nên m được phép phụ thuộc vào n. B sai vì sau khi chọn bất kỳ m nào, có thể lấy n bằng m để làm `m > n` sai.

Lượng từ chỉ rõ bảo đảm áp dụng cho mọi đối tượng hay chỉ cần một nhân chứng. Khi miền, phạm vi và sự phụ thuộc của các biến được giữ rõ, ta có thể đọc đặc tả, tìm phản ví dụ và thiết kế lập luận phù hợp với đúng mức yêu cầu của phát biểu.
