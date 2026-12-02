# Đọc phát biểu có nhiều giả thiết và ràng buộc

Một phát biểu toán học thường không chỉ có công thức chính. Nó còn chứa miền của các biến, điều kiện tồn tại, giới hạn giá trị, quan hệ giữa các đối tượng và kết luận chỉ được bảo đảm khi những điều đó cùng đúng.

Trong khoa học máy tính, một đặc tả như “tìm phần tử trong dãy đã sắp xếp” có thể ngầm chứa nhiều câu hỏi: dãy có được rỗng không, có phần tử trùng không, đánh số từ đâu, khi không tìm thấy trả gì và kết quả có phải lần xuất hiện đầu tiên không? Đọc thiếu một điều kiện có thể khiến ta chọn sai thuật toán hoặc chứng minh một hành vi mà đặc tả không hề bảo đảm.

Bài học thuộc chương **Ngôn ngữ toán học**, cung cấp một quy trình đọc các phát biểu có nhiều giả thiết và ràng buộc. Mục tiêu là chuyển câu dài thành cấu trúc rõ ràng để biết điều gì được cho, điều gì phải kiểm tra và điều gì cần chứng minh.

## 1. Tách một phát biểu thành các lớp thông tin

Xét phát biểu:

> Cho a là dãy hữu hạn n số thực, với n ≥ 1. Giả sử mỗi phần tử của a nằm trong đoạn từ 0 đến M, trong đó M là một số thực không âm. Khi đó trung bình số học của a cũng nằm trong đoạn từ 0 đến M.

Có thể tách thành:

| Lớp thông tin | Nội dung |
|---|---|
| Đối tượng | Dãy a, độ dài n, giới hạn M |
| Miền | Các phần tử của a là số thực; n là số nguyên; M là số thực |
| Quan hệ định nghĩa | n là độ dài của a |
| Ràng buộc | n ≥ 1, M ≥ 0, mỗi phần tử thỏa 0 ≤ a_i ≤ M |
| Kết luận | 0 ≤ mean(a) ≤ M |

Câu cuối không đứng riêng. Nó được khẳng định trong ngữ cảnh những đối tượng và giả thiết phía trước.

Một cách ghi cấu trúc là:

```text
Đối với các đối tượng có miền đã nêu:
    nếu H₁, H₂, ..., H_k cùng đúng
    thì kết luận C đúng.
```

Đọc phát biểu theo các lớp này giúp tránh việc chỉ nhớ “trung bình nằm trong một đoạn” rồi áp dụng cho dữ liệu không thỏa giới hạn.

## 2. Miền, định nghĩa và giả thiết không có cùng vai trò

### 2.1. Miền cho biết ta đang xét loại đối tượng nào

Các câu như “n là số nguyên không âm”, “a là một dãy hữu hạn” hoặc “x là một đỉnh của đồ thị G” xác định vũ trụ đang xét.

Miền có thể được viết bằng ký hiệu:

```text
n ∈ ℤ
x ∈ V
a: I_n → ℝ
```

Trong dòng cuối, `I_n = {i ∈ ℤ | 0 ≤ i < n}` là miền chỉ số của dãy đánh số từ 0.

Một kết luận đúng với số nguyên có thể không đúng với số thực. Một phép toán có nghĩa trên dãy không rỗng có thể chưa được định nghĩa cho dãy rỗng. Vì vậy miền là phần của ý nghĩa, không phải thông tin phụ có thể bỏ qua.

### 2.2. Định nghĩa tạo quan hệ phụ thuộc

Nếu đã có:

```text
n = length(a)
```

thì n không phải một đầu vào được chọn độc lập với a. Khi a cố định, độ dài n đã được xác định.

Tương tự:

```text
s = tổng các phần tử của a
m = s / n
```

là các quan hệ định nghĩa. Muốn định nghĩa m theo cách này còn cần `n ≠ 0`.

Khi tạo ví dụ để kiểm tra phát biểu, phải giữ các phụ thuộc. Không thể chọn a có ba phần tử nhưng tùy ý đặt n bằng 5 nếu n đã được định nghĩa là độ dài của a.

### 2.3. Giả thiết giới hạn các trường hợp được bảo đảm

Giả thiết như “a đã sắp xếp không giảm” hoặc “đồ thị liên thông” thường chọn ra một lớp đối tượng hẹp hơn trong miền ban đầu.

Với phát biểu:

```text
Nếu a đã sắp xếp và q xuất hiện trong a thì thao tác trả một vị trí chứa q.
```

ta phải xác định cả hai điều kiện trong vế nếu. Phát biểu này tự nó chưa nói thao tác làm gì khi q không xuất hiện hoặc khi a chưa sắp xếp.

Nếu cần một hợp đồng đầy đủ cho các trường hợp đó, phải bổ sung. Không nên suy ra hành vi ngoài giả thiết chỉ từ tên thao tác.

## 3. Đọc đúng các từ nối logic

### 3.1. “Và” yêu cầu mọi điều kiện cùng đúng

Nếu giả thiết là:

```text
H₁ và H₂ và H₃
```

thì phải thỏa cả ba. Ký hiệu thường dùng là `H₁ ∧ H₂ ∧ H₃`.

Ví dụ, với một chỉ số dãy:

```text
i là số nguyên và 0 ≤ i và i < n
```

Chỉ biết `i < n` chưa đủ vì i có thể âm. Chỉ biết `0 ≤ i ≤ n` cũng chưa đủ vì giá trị i bằng n không phải chỉ số phần tử hợp lệ của dãy đánh số từ 0.

### 3.2. “Hoặc” cần phân biệt bao gồm và loại trừ

Trong logic toán học, `A ∨ B` thường có nghĩa ít nhất một điều kiện đúng, cho phép cả hai cùng đúng.

Ví dụ:

```text
x ∈ A hoặc x ∈ B
```

không loại trường hợp x thuộc cả hai tập. Nếu yêu cầu đúng một điều kiện, cần nói rõ “chỉ một trong hai” hoặc thêm điều kiện loại trừ trường hợp cả hai cùng xảy ra.

Khi đọc câu dài có cả “và” lẫn “hoặc”, nên thêm ngoặc:

```text
(A và B) hoặc C
A và (B hoặc C)
```

Hai cấu trúc này khác nhau. Chẳng hạn A sai và C đúng làm dòng thứ nhất đúng nhưng dòng thứ hai sai.

### 3.3. Điều kiện cần và điều kiện đủ có hướng

Với phát biểu `A ⇒ B`:

- A là điều kiện đủ để có B.
- B là điều kiện cần để có A.

Ví dụ, một số nguyên chia hết cho 4 thì là số chẵn. Chia hết cho 4 đủ để suy ra chẵn; chẵn là cần nhưng chưa đủ để suy ra chia hết cho 4.

Các cách diễn đạt dễ nhầm:

| Cách viết bằng lời | Hướng logic |
|---|---|
| A nếu B | B ⇒ A |
| A chỉ nếu B | A ⇒ B |
| Nếu A thì B | A ⇒ B |
| A khi và chỉ khi B | A ⇔ B, gồm cả hai chiều |

Không nên tự đổi “nếu” thành “khi và chỉ khi”. Một thuật toán được bảo đảm đúng khi dữ liệu thỏa một tính chất không có nghĩa tính chất đó là điều kiện tối thiểu hoặc là điều kiện cần để thuật toán đúng ở mọi trường hợp riêng lẻ.

### 3.4. Phủ định phải tác động đúng phần

“Không đồng thời có A và B” nghĩa là không được để cả hai cùng đúng; nó không bắt buộc cả hai đều sai.

Tương tự:

- “Không phải mọi phần tử đều dương” cho phép có phần tử dương, nhưng đòi hỏi ít nhất một phần tử không dương khi phát biểu được hiểu trên miền tương ứng.
- “Mọi phần tử đều không dương” yêu cầu từng phần tử đều không dương.

Hai câu khác nhau. Khi một phát biểu chứa “không”, hãy xác định chính xác điều kiện hoặc lượng từ nằm trong phạm vi phủ định.

## 4. Đọc lượng từ và sự phụ thuộc giữa các lựa chọn

### 4.1. “Với mọi” khác “tồn tại”

Hai dạng cơ bản:

```text
∀x ∈ D, P(x): mọi x trong D đều thỏa P
∃x ∈ D, P(x): có ít nhất một x trong D thỏa P
```

Để bác bỏ một phát biểu “với mọi”, chỉ cần một phản ví dụ thuộc đúng miền và thỏa các giả thiết mà làm kết luận sai. Để xác nhận một phát biểu “tồn tại”, cần chỉ ra hoặc lập luận được sự tồn tại của ít nhất một đối tượng phù hợp.

Thử vài ví dụ đúng không chứng minh được một phát biểu trên toàn miền nếu miền còn nhiều trường hợp chưa xét.

### 4.2. Thứ tự lượng từ có thể thay đổi ý nghĩa

Cho T là tập tác vụ, W là tập người xử lý và `Handles(w, t)` nghĩa là w xử lý t.

```text
∀t ∈ T, ∃w ∈ W: Handles(w, t)
```

có nghĩa mỗi tác vụ có ít nhất một người xử lý. Người được chọn có thể phụ thuộc vào tác vụ.

Trong khi đó:

```text
∃w ∈ W, ∀t ∈ T: Handles(w, t)
```

đòi hỏi có một người xử lý mọi tác vụ. Một lựa chọn w phải dùng được cho toàn bộ T.

Ví dụ, An chỉ xử lý t₁ và Bình chỉ xử lý t₂. Mỗi tác vụ có người xử lý nhưng không có một người xử lý cả hai. Phát biểu thứ nhất không đủ để suy ra phát biểu thứ hai.

Khi đọc một chuỗi lượng từ, hãy hỏi: đối tượng được chọn ở bước này có được phép phụ thuộc vào những gì đã chọn ở bước trước không?

### 4.3. Tồn tại không tự kèm duy nhất hay khác nhau

“Mỗi tác vụ có một người xử lý” có thể được người đọc hiểu theo nhiều mức. Để chính xác, cần phân biệt:

- Mỗi tác vụ có ít nhất một người xử lý.
- Mỗi tác vụ có đúng một người xử lý.
- Hai tác vụ khác nhau phải có người xử lý khác nhau.

Ba điều kiện không tương đương. Tính duy nhất cần được nói rõ, chẳng hạn nếu w₁ và w₂ cùng xử lý một tác vụ thì `w₁ = w₂`. Yêu cầu người xử lý khác nhau giữa các tác vụ lại là một ràng buộc bổ sung.

### 4.4. Miền rỗng có thể làm phát biểu phổ quát đúng

Nếu T rỗng, câu “mọi tác vụ trong T đều có thuộc tính P” đúng theo quy ước logic phổ quát: không có phần tử nào để vi phạm P. Nhưng câu “tồn tại một tác vụ trong T có P” sai.

Vì vậy, nếu kết luận cần chọn ra một phần tử, cần kiểm tra giả thiết có bảo đảm miền liên quan không rỗng hay không. Không thể dùng một phát biểu về “mọi phần tử” để mặc nhiên suy ra có phần tử tồn tại.

## 5. Giả thiết có nhất quán và có đủ để phép toán có nghĩa không?

### 5.1. Tìm một trường hợp thỏa toàn bộ giả thiết

Trước khi suy luận sâu, nên thử xây dựng một đối tượng thỏa các giả thiết cùng lúc. Ví dụ:

```text
n là số nguyên
n ≥ 0
n < 0
```

không có trường hợp nào thỏa cả ba. Một phát biểu điều kiện với tiền đề bất khả thi không đưa ra bảo đảm hữu ích cho một đầu vào thực tế nào trong lớp đó.

Trong logic cổ điển, một kéo theo có tiền đề sai được xem là đúng. Nhưng điều này không có nghĩa mô hình nghiệp vụ hợp lý hoặc một chương trình đã xử lý được một trường hợp hợp lệ. Đối với đặc tả, việc phát hiện miền đầu vào bị làm rỗng ngoài ý muốn là rất quan trọng.

### 5.2. Phép toán phải được bảo vệ bằng điều kiện thích hợp

Xét câu:

> Với dãy a có độ dài n ≥ 0, trung bình của a bằng tổng các phần tử chia n.

Nếu trung bình được định nghĩa bằng phép chia số thực thông thường, trường hợp `n = 0` gây vấn đề. Cần đổi miền sang `n ≥ 1` hoặc mô tả riêng kết quả của dãy rỗng.

Tương tự:

- Dùng `a_i` cần có i là chỉ số hợp lệ.
- Dùng `1/x` cần có `x ≠ 0`.
- Dùng căn bậc hai thực cần biểu thức dưới căn không âm.
- Chọn phần tử lớn nhất của một tập hữu hạn theo thứ tự số thường cần tập không rỗng.

Đọc nhiều giả thiết không chỉ là kiểm tra chúng có đúng hay không. Ta còn phải xem chúng có đủ để mọi đối tượng và biểu thức trong kết luận được xác định hay không.

### 5.3. Giả thiết có thể dư nhưng không được tùy tiện bỏ

Một số giả thiết có thể được suy ra từ các giả thiết khác. Ví dụ, nếu dãy có ít nhất một phần tử và mọi phần tử thỏa `0 ≤ a_i ≤ M`, thì tự các điều kiện đó đã kéo theo `M ≥ 0`.

Tuy nhiên, việc một giả thiết có vẻ dư không đủ để xóa nó. Cần lập luận được nó được suy ra hoặc kết luận vẫn đúng trên miền mở rộng. Đôi khi người viết giữ một điều kiện để thể hiện ý nghĩa mô hình hoặc giúp đọc dễ hơn.

Phân tích sự cần thiết của từng giả thiết là một bước sâu hơn việc đọc. Trước tiên phải hiểu phát biểu như nó đã được viết.

## 6. Ví dụ đầy đủ: đọc đặc tả tìm kiếm trên dãy đã sắp xếp

Xét đặc tả sau:

> Cho a là dãy n số nguyên, n là số nguyên không âm. Dãy được đánh số từ 0 và sắp xếp không giảm. Với q là một số nguyên, thao tác tìm kiếm trả về r. Nếu q xuất hiện trong a, r là một chỉ số chứa q; nếu q không xuất hiện, r bằng −1. Khi có nhiều lần xuất hiện, có thể trả bất kỳ một chỉ số phù hợp nào.

### 6.1. Lập bảng đối tượng và miền

| Ký hiệu | Ý nghĩa | Miền hoặc quan hệ |
|---|---|---|
| a | Dãy đầu vào | Dãy hữu hạn số nguyên |
| n | Độ dài | `n = length(a)`, n ≥ 0 |
| I_n | Tập chỉ số phần tử | `{i ∈ ℤ | 0 ≤ i < n}` |
| q | Giá trị cần tìm | Số nguyên |
| r | Kết quả | `r ∈ I_n ∪ {−1}` |

Quy ước đánh số và giá trị −1 là phần của hợp đồng. Không được dùng −1 để truy cập một phần tử theo miền chỉ số này.

### 6.2. Viết giả thiết sắp xếp

“Không giảm” có thể diễn đạt:

```text
Với mọi i, j ∈ I_n:
    nếu i < j thì a_i ≤ a_j.
```

Điều kiện dùng `≤`, cho phép các giá trị trùng nhau. Nó khác với “tăng nghiêm ngặt”, vốn yêu cầu `a_i < a_j` khi i nhỏ hơn j.

Với dãy rỗng hoặc một phần tử, không tồn tại cặp chỉ số i nhỏ hơn j để vi phạm điều kiện, nên giả thiết không giảm vẫn được đáp ứng.

### 6.3. Tách các hậu điều kiện

Có thể mô tả kết quả bằng:

```text
r ∈ I_n ∪ {−1}

Nếu r ∈ I_n thì a_r = q.

r = −1 khi và chỉ khi không tồn tại i ∈ I_n sao cho a_i = q.
```

Các phần bảo đảm những điều khác nhau:

- Dòng đầu ngăn trả một chỉ số ngoài miền hoặc một mã kết quả tùy tiện.
- Dòng thứ hai ngăn báo tìm thấy ở vị trí chứa giá trị khác q.
- Dòng cuối ngăn báo không tìm thấy khi q thực ra có mặt, đồng thời xác định kết quả khi q vắng mặt.

Nếu chỉ có điều kiện “r hợp lệ thì a_r bằng q”, một chương trình luôn trả −1 vẫn có thể không vi phạm câu đó. Vì thế cần đọc cả nhánh thành công lẫn nhánh không tìm thấy.

### 6.4. Kiểm tra các trường hợp biên

| Đầu vào | Điều cần suy ra từ đặc tả |
|---|---|
| a rỗng | Không có chỉ số chứa q, nên r = −1 |
| a có một phần tử bằng q | r = 0 |
| a có một phần tử khác q | r = −1 |
| a = (2, 4, 4, 9), q = 4 | r có thể bằng 1 hoặc 2 |
| a = (2, 4, 4, 9), q = 7 | r = −1 |

Không được thêm yêu cầu “trả chỉ số đầu tiên” vì đặc tả cho phép bất kỳ lần xuất hiện nào. Ngược lại, nếu sản phẩm cần lần đầu tiên, phải bổ sung điều kiện không có vị trí nhỏ hơn r chứa q.

### 6.5. Phân biệt đọc đặc tả với chọn thuật toán

Đặc tả trên chưa nói phải dùng tìm kiếm tuyến tính hay tìm kiếm nhị phân. Nó nêu lớp đầu vào và hành vi cần bảo đảm. Một thuật toán cụ thể cần được chứng minh đáp ứng hành vi đó dưới các giả thiết.

Nếu một phương pháp dựa vào tính sắp xếp, không thể bỏ giả thiết sắp xếp khi đưa ra bảo đảm chung. Một lần chạy trên dãy chưa sắp xếp mà vẫn tình cờ trả đúng không chứng minh được phương pháp đúng trên mọi dãy chưa sắp xếp.

## 7. Nhận diện tiền điều kiện, bất biến và hậu điều kiện

Trong mô hình một thao tác thay đổi trạng thái, nhiều ràng buộc có thể xuất hiện ở những thời điểm khác nhau.

| Loại điều kiện | Khi nào cần đúng? | Ví dụ |
|---|---|---|
| Tiền điều kiện | Trước một thao tác được bảo đảm thành công | Bộ đệm còn chỗ để thêm |
| Bất biến | Trong mọi trạng thái hợp lệ liên quan | Số phần tử không vượt sức chứa |
| Hậu điều kiện | Sau khi thao tác thành công | Phần tử mới đã được thêm |
| Điều kiện giữ nguyên | Liên hệ trạng thái trước và sau | Các phần tử cũ không bị đổi |

Xét một tập dữ liệu S thuộc miền U, với sức chứa K. Ta muốn thêm một phần tử mới x:

```text
Bất biến:
    S ⊆ U
    S hữu hạn
    |S| ≤ K

Tiền điều kiện bổ sung cho thao tác:
    x ∈ U
    x ∉ S
    |S| < K

Trạng thái sau:
    S' = S ∪ {x}
```

Ở đây `|S|` là số phần tử của S. Điều kiện x chưa thuộc S cần thiết nếu muốn kết luận số phần tử tăng đúng một. Nếu bỏ điều kiện đó, phép hợp vẫn có nghĩa nhưng có thể giữ nguyên số phần tử.

Sức chứa “không vượt K” là bất biến. Điều kiện “nhỏ hơn K” là điều kiện mạnh hơn để cho phép thêm một phần tử mới. Không nên nhầm việc trạng thái hiện tại hợp lệ với việc mọi thao tác đều được phép thực hiện.

Phương trình `S' = S ∪ {x}` còn nói những phần tử cũ được giữ. Hậu điều kiện chỉ viết `x ∈ S'` sẽ chưa đủ, vì một thao tác xóa hết S rồi chỉ giữ x cũng làm câu đó đúng.

## 8. Theo dõi giả thiết trong một lập luận ngắn

Quay lại phát biểu về trung bình. Ta có:

```text
n ≥ 1
0 ≤ a_i ≤ M với mọi i từ 0 đến n − 1
mean(a) = (a₀ + ... + a_(n−1)) / n
```

Từ giới hạn của từng phần tử, cộng các bất đẳng thức cho:

```text
0 ≤ a₀ + ... + a_(n−1) ≤ nM
```

Chia cho n dương để giữ chiều:

```text
0 ≤ mean(a) ≤ M
```

Ta thấy vai trò của các giả thiết:

- Giới hạn từng phần tử được dùng khi cộng các bất đẳng thức.
- Dãy hữu hạn cho phép dùng tổng hữu hạn theo cách đang viết.
- n dương làm phép chia có nghĩa và bảo toàn chiều bất đẳng thức.
- n là độ dài bảo đảm tổng có đúng n số hạng.

Nếu bỏ giới hạn trên, dãy `(100)` với M bằng 10 làm kết luận sai. Nếu bỏ giới hạn dưới, dãy `(−1)` với M bằng 10 làm trung bình âm. Nếu cho dãy rỗng mà không đổi định nghĩa, kết luận chứa một biểu thức chưa được xác định theo công thức này.

Ba tình huống sau khi bỏ giả thiết không giống nhau: có thể tạo phản ví dụ, tạo biểu thức không xác định hoặc không thay đổi kết luận vì giả thiết vốn dư. Việc đọc rõ cấu trúc giúp phân biệt chúng.

## 9. Quy trình đọc một phát biểu dài

Có thể ghi chú theo trình tự sau:

1. **Khoanh đối tượng và ký hiệu.** Tạo bảng tên, ý nghĩa, miền và sự phụ thuộc.
2. **Đánh dấu lượng từ.** Ai được chọn trước, ai có thể phụ thuộc vào ai, có yêu cầu tồn tại hay duy nhất không?
3. **Tách các điều kiện bằng ngoặc hoặc danh sách.** Xác định “và”, “hoặc”, phủ định và hướng của “nếu”.
4. **Kiểm tra điều kiện xác định.** Mọi phép chia, chỉ số, căn hoặc lựa chọn phần tử đều có cơ sở không?
5. **Viết riêng kết luận.** Đừng lẫn điều phải chứng minh với điều được cho.
6. **Thử một trường hợp hợp lệ.** Bảo đảm các giả thiết có thể cùng được đáp ứng.
7. **Thử trường hợp biên và ngoại lệ.** Miền rỗng, một phần tử, trùng giá trị, chạm giới hạn, không có kết quả.
8. **Nêu lại phát biểu bằng lời của mình.** Giữ nguyên miền, hướng logic và mức bảo đảm.

Một mẫu ghi chú hữu ích:

```text
Đối tượng:
Miền và định nghĩa:
Giả thiết đồng thời:
Các nhánh hoặc ngoại lệ:
Kết luận:
Điều phát biểu chưa bảo đảm:
```

Mục cuối giúp tránh tự thêm những tính chất hấp dẫn nhưng chưa được nêu, chẳng hạn kết quả là duy nhất, là đầu tiên, là tối ưu hoặc vẫn đúng ngoài miền giả thiết.

## 10. Những lỗi đọc thường gặp

| Lỗi | Cách khắc phục |
|---|---|
| Chỉ nhớ kết luận, bỏ điều kiện đi kèm | Ghi kết luận cạnh danh sách giả thiết |
| Đảo “nếu” với “chỉ nếu” | Viết lại bằng mũi tên và kiểm tra hướng |
| Thấy “tồn tại” rồi tự hiểu là duy nhất | Tìm yêu cầu duy nhất được nêu rõ |
| Đổi thứ tự “mọi” và “có một” | Theo dõi sự phụ thuộc của từng lựa chọn |
| Coi mọi biến là đầu vào độc lập | Ghi các định nghĩa như n = length(a) |
| Không xét miền rỗng | Kiểm tra riêng tồn tại và phổ quát |
| Dùng đối tượng vi phạm giả thiết làm phản ví dụ | Kiểm tra toàn bộ giả thiết trước khi bác bỏ |
| Cho rằng giả thiết không đúng thì kết luận chắc chắn sai | Phát biểu kéo theo thường chỉ không đưa ra bảo đảm ở trường hợp đó |
| Thêm hành vi mà tên thuật toán gợi ý | Đọc hậu điều kiện cụ thể của kết quả |

Để bác bỏ mệnh đề “nếu H thì C”, phản ví dụ phải làm H đúng và C sai. Một trường hợp H sai nhưng C sai không bác bỏ được mệnh đề đó.

## 11. Bài tập tự kiểm tra

### Bài 1: Tách các phần

Đọc phát biểu:

> Cho a là dãy n số nguyên không âm, n ≥ 1. Nếu tổng các phần tử của a bằng 0 thì mọi phần tử của a đều bằng 0.

Liệt kê đối tượng, miền, giả thiết và kết luận. Dãy `(−1, 1)` có phải phản ví dụ không? Vì sao?

### Bài 2: Hướng của điều kiện

Viết bằng mũi tên hai câu:

1. Một số nguyên chia hết cho 4 chỉ nếu nó là số chẵn.
2. Một số nguyên là số chẵn nếu nó chia hết cho 4.

Hai câu này có cùng hướng logic không? Có câu nào khẳng định mọi số chẵn đều chia hết cho 4 không?

### Bài 3: Thứ tự lượng từ

Cho hai tác vụ t₁, t₂ và hai người An, Bình. An chỉ xử lý t₁, Bình chỉ xử lý t₂. Kiểm tra hai phát biểu:

```text
A. Mọi tác vụ có ít nhất một người xử lý.
B. Có một người xử lý mọi tác vụ.
```

Nêu phát biểu nào đúng, phát biểu nào sai.

### Bài 4: Đọc mức bảo đảm của tìm kiếm

Theo đặc tả ở phần 6, với `a = (1, 3, 3, 8)` và q bằng 3, các kết quả 1, 2, −1 và 3 có hợp lệ không? Có được yêu cầu chương trình luôn trả 1 chỉ dựa trên đặc tả đó không?

### Bài 5: Trạng thái hợp lệ và thao tác được phép

Cho S là tập hữu hạn có 5 phần tử, K bằng 5 và `S ⊆ U`. Trạng thái có thỏa bất biến ở phần 7 không? Thao tác thêm một phần tử mới có thỏa tiền điều kiện không?

### Bài 6: Miền rỗng

T rỗng. Hai câu “mọi phần tử của T đều có thuộc tính P” và “có một phần tử của T có thuộc tính P” có giá trị đúng/sai thế nào theo logic đang dùng? Cần bổ sung điều gì nếu một bước sau muốn chọn một phần tử của T?

## 12. Gợi ý lời giải

**Bài 1.** Đối tượng là dãy a và độ dài n, với n phụ thuộc a. Miền của mỗi phần tử là số nguyên không âm; n là số nguyên dương. Giả thiết bổ sung là tổng bằng 0. Kết luận là mọi phần tử bằng 0. Dãy `(−1, 1)` không phải phản ví dụ vì có phần tử âm, vi phạm giả thiết về miền phần tử.

**Bài 2.** Cả hai câu đều có hướng “chia hết cho 4 ⇒ chẵn”. Không câu nào khẳng định chiều ngược. Số 2 là ví dụ cho thấy chẵn không đủ để chia hết cho 4.

**Bài 3.** A đúng vì có thể chọn An cho t₁ và Bình cho t₂. B sai vì không một người nào xử lý cả hai tác vụ. Người chứng kiến sự tồn tại trong A được phép phụ thuộc vào tác vụ.

**Bài 4.** Kết quả 1 và 2 đều hợp lệ vì là chỉ số chứa 3. Kết quả −1 sai vì q có xuất hiện. Kết quả 3 là chỉ số hợp lệ nhưng chứa 8, nên cũng sai. Không thể yêu cầu luôn trả 1 nếu chưa bổ sung điều kiện lấy lần xuất hiện đầu tiên.

**Bài 5.** Trạng thái thỏa `|S| ≤ K` vì hai vế cùng bằng 5, đồng thời S đã hữu hạn và thuộc U. Nhưng thao tác thêm phần tử mới đòi hỏi `|S| < K`, nên không được bảo đảm thành công trong trạng thái này.

**Bài 6.** Phát biểu phổ quát đúng vì không có phần tử vi phạm; phát biểu tồn tại sai. Muốn chọn một phần tử, cần có giả thiết hoặc kết quả đã chứng minh rằng T không rỗng. Tính đúng của một phát biểu phổ quát trên T không tự bảo đảm điều đó.

Đọc một phát biểu dài là quá trình làm rõ cấu trúc của nó: đối tượng nào đang được xét, chúng liên hệ ra sao, các điều kiện kết hợp theo cách nào và kết luận được bảo đảm trong phạm vi nào. Khi cấu trúc ấy đã rõ, việc tìm ví dụ, chọn thuật toán và xây dựng chứng minh có một điểm tựa chính xác.
