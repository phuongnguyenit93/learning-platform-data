# Mệnh đề, giá trị chân lý và phát biểu không phải mệnh đề

Logic mệnh đề bắt đầu từ những phát biểu có thể được đánh giá là đúng hoặc sai. Trước khi kết hợp điều kiện, lập bảng chân lý hay kiểm tra một lập luận, ta phải biết đơn vị đang sử dụng có thật sự là một **mệnh đề** hay không.

Trong khoa học máy tính, câu hỏi này xuất hiện khi viết điều kiện kiểm tra dữ liệu, mô tả trạng thái chương trình hoặc phát biểu tính đúng đắn của thuật toán. “Chỉ số i hợp lệ” có ý nghĩa khác với “hãy kiểm tra chỉ số i”; một công thức chứa biến chưa được xác định cũng khác với một khẳng định về trạng thái cụ thể.

Bài học này mở đầu chương **Logic mệnh đề**. Ta làm việc trong mô hình logic cổ điển hai giá trị: mỗi mệnh đề được diễn giải đầy đủ có đúng một trong hai giá trị chân lý, đúng hoặc sai. Mục tiêu là nhận diện mệnh đề và phân biệt tính đúng/sai với mức độ hiểu biết của người đọc.

## 1. Mệnh đề là gì?

Một **mệnh đề** là một phát biểu khẳng định có giá trị chân lý xác định trong ngữ cảnh đang xét. Trong logic hai giá trị của bài học, nó hoặc đúng hoặc sai.

Ví dụ:

| Phát biểu | Là mệnh đề? | Giá trị chân lý |
|---|---|---|
| 2 + 3 = 5 | Có | Đúng |
| 2 + 3 = 6 | Có | Sai |
| 7 là một số nguyên | Có | Đúng |
| Mọi số nguyên đều dương | Có | Sai |

Điểm quan trọng là **mệnh đề không bắt buộc phải đúng**. Câu “2 + 3 = 6” sai nhưng vẫn là mệnh đề vì nó đưa ra một khẳng định rõ ràng và có thể đánh giá là sai.

Ngược lại, một câu không phải mệnh đề không được xếp vào nhóm “mệnh đề sai” chỉ vì nó chưa có giá trị đúng/sai. Một câu hỏi hoặc mệnh lệnh có vai trò khác với một khẳng định.

### 1.1. Câu chữ và nội dung khẳng định

Mệnh đề là nội dung được khẳng định, không chỉ là hình thức câu chữ. Cùng một nội dung có thể được diễn đạt bằng lời hoặc ký hiệu:

```text
Năm nhỏ hơn tám.
5 < 8.
```

Trong ngữ cảnh số nguyên thông thường, hai cách diễn đạt truyền tải cùng một khẳng định.

Tuy nhiên, hai khẳng định cùng đúng chưa chắc có cùng nội dung. “2 là số chẵn” và “3 là số nguyên” đều đúng, nhưng nói về những tính chất và đối tượng khác nhau. Chỉ biết giá trị chân lý không khôi phục được toàn bộ ý nghĩa của câu.

### 1.2. Phải xác định phạm vi của mô hình

Bài học dùng logic cổ điển hai giá trị để tạo nền tảng cho việc lập luận. Trong những hệ thống khác, người ta có thể thiết kế thêm các giá trị hoặc cách diễn giải riêng cho sự thiếu thông tin. Điều đó không thay đổi quy ước đang dùng ở đây: “chưa biết” là tình trạng kiến thức, không phải giá trị chân lý thứ ba của một mệnh đề cổ điển.

Nhận rõ mô hình giúp ta không trộn các quy tắc của những hệ thống khác nhau khi đọc điều kiện và chứng minh.

## 2. Giá trị chân lý: đúng và sai

### 2.1. Ký hiệu thường dùng

Hai giá trị chân lý có thể được ghi:

| Giá trị | Các cách viết thường gặp |
|---|---|
| Đúng | True, T, đúng |
| Sai | False, F, sai |

Trong một số ngữ cảnh mã hóa, người viết dùng 1 và 0. Đó là quy ước biểu diễn; không nên mặc nhiên đồng nhất mọi phép toán trên số 0, 1 với phép toán logic nếu chưa định nghĩa.

Ta thường dùng các chữ `p, q, r` để đặt tên cho mệnh đề:

```text
p: 6 là số chẵn.
q: 6 là số âm.
```

Trong cách diễn giải này, p đúng còn q sai. Chữ p không tự nó có nghĩa “đúng”; ở ngữ cảnh khác p có thể đặt tên cho một mệnh đề sai.

### 2.2. Sai vẫn là một giá trị xác định

Câu “mọi số nguyên đều dương” là sai vì số 0 là số nguyên nhưng không dương. Đây là một phản ví dụ đủ để bác bỏ khẳng định phổ quát đó.

Ta có thể phân biệt ba nhận xét:

```text
“2 + 3 = 6” là một mệnh đề.
Mệnh đề đó có giá trị sai.
Ta biết nó sai bằng phép tính số học.
```

Nhận xét thứ nhất nói về loại phát biểu. Nhận xét thứ hai nói về chân lý. Nhận xét thứ ba nói về căn cứ để người đọc biết giá trị ấy. Không nên gộp cả ba thành một câu hỏi duy nhất.

## 3. Chưa biết đúng hay sai không có nghĩa không phải mệnh đề

### 3.1. Phân biệt sự thật với kiến thức của người quan sát

Giả sử một tấm thẻ đã được đặt úp, trên đó ghi đúng một số nguyên. Xét câu:

> Số trên tấm thẻ là số chẵn.

Nếu tấm thẻ và số trên nó đã được xác định, câu này có một giá trị chân lý theo số thật sự được ghi. Người chưa lật thẻ có thể chưa biết giá trị đó.

Việc thiếu thông tin của người quan sát không làm câu mất tính mệnh đề. Ngược lại, khi lật thẻ, kiến thức của người quan sát thay đổi; số trên thẻ không nhất thiết thay đổi.

### 3.2. Phân loại mệnh đề không đòi hỏi giải xong nó

Một phát biểu toán học có thể khó chứng minh hoặc khó bác bỏ. Độ khó không tự làm nó thành câu không phải mệnh đề. Điều cần xác định trước là phát biểu có ý nghĩa rõ, miền rõ và một khẳng định đúng/sai theo cách diễn giải đang dùng hay không.

Trong thực hành, nên ghi riêng:

```text
Loại: mệnh đề.
Giá trị: chưa được xác định trong phần làm việc hiện tại.
Cần thêm: dữ liệu, phép tính hoặc lập luận.
```

Cách ghi này trung thực hơn việc tự gán sai cho mọi điều chưa được kiểm chứng.

### 3.3. “Không có bằng chứng đúng” khác “có bằng chứng sai”

Nếu chưa kiểm tra một dãy đã sắp xếp hay chưa, ta chưa có căn cứ để kết luận nó đã sắp xếp. Nhưng cũng chưa có căn cứ để kết luận nó chưa sắp xếp.

Một trạng thái kiểm tra chưa hoàn tất không đồng nhất với kết quả kiểm tra sai. Trong thiết kế phần mềm, nếu cần phân biệt “chưa kiểm tra” và “đã kiểm tra nhưng không đạt”, dữ liệu trạng thái phải thể hiện được sự khác nhau đó. Đây là vấn đề mô hình hóa thông tin, không phải thay đổi giá trị chân lý của khẳng định về dãy đã được cố định.

## 4. Những phát biểu không phải mệnh đề

### 4.1. Câu hỏi

Ví dụ:

```text
Số 7 có chẵn không?
Dãy này có bao nhiêu phần tử?
```

Câu hỏi yêu cầu thông tin; bản thân nó không khẳng định một nội dung để được gán đúng hoặc sai. Câu trả lời có thể chứa một mệnh đề:

```text
7 không phải số chẵn.
Dãy đã chỉ định có 4 phần tử.
```

Không nên nhầm việc một câu hỏi có câu trả lời đúng với việc câu hỏi tự nó là mệnh đề đúng.

### 4.2. Mệnh lệnh, yêu cầu và lời khuyên

Ví dụ:

```text
Hãy sắp xếp dãy a.
Đọc phần tử tiếp theo.
Nên kiểm tra miền của biến trước khi tính.
```

Các câu này yêu cầu hoặc đề nghị một hành động. Chúng không trực tiếp khẳng định hành động đã diễn ra hay một trạng thái đang tồn tại.

So sánh:

| Câu | Vai trò |
|---|---|
| Hãy sắp xếp dãy a | Yêu cầu thực hiện hành động |
| Dãy a đã được sắp xếp không giảm | Khẳng định về trạng thái của a, nếu a đã xác định |
| Thuật toán này sắp xếp đúng mọi đầu vào thuộc miền D | Khẳng định tổng quát, nếu thuật toán và miền D đã xác định |

### 4.3. Biểu thức đứng riêng

Các cách viết:

```text
2 + 3
x²
length(a)
```

là biểu thức tạo giá trị khi được xác định đủ ngữ cảnh. Chúng không tự khẳng định một quan hệ đúng/sai.

Thêm quan hệ có thể tạo phát biểu:

```text
2 + 3 = 5
length(a) = 0
```

Dòng thứ hai còn cần xác định a. Một biểu thức có thể tính được không đồng nghĩa bản thân biểu thức là một câu khẳng định.

### 4.4. Câu chứa biến chưa được xác định

Xét:

```text
x + 1 = 3
```

Nếu chưa gán x và chưa có ngữ cảnh cố định x hoặc lượng từ ràng buộc nó, đây là một **điều kiện chứa biến**, thường gọi là công thức mở hoặc vị từ theo x. Nó đúng với một số giá trị và sai với những giá trị khác.

```text
x = 2 → điều kiện đúng
x = 0 → điều kiện sai
```

Vì vậy, trong ngữ cảnh chưa xác định x, không gán ngay một giá trị chân lý duy nhất cho toàn bộ cách viết đó.

Điều này không có nghĩa mọi câu có chữ cái đều không phải mệnh đề. Chữ cái có thể đã được gán giá trị, được cố định bởi ngữ cảnh hoặc được ràng buộc bởi lượng từ. Ta phải đọc cả phần khai báo, không chỉ nhìn một dòng công thức.

### 4.5. Phát biểu mơ hồ hoặc thiếu đối tượng tham chiếu

Ví dụ:

```text
Thuật toán này rất nhanh.
Dữ liệu đó lớn.
Phần tử này tốt hơn.
```

Nếu chưa biết thuật toán nào, thước đo tốc độ nào hoặc thế nào là “lớn”, ta chưa có một khẳng định toán học đủ rõ để gán giá trị theo mô hình đang xây dựng.

Không phải mọi từ ngữ đời thường đều bị loại khỏi logic. Ta có thể làm rõ:

```text
Trên đầu vào a đã chỉ định, số phép so sánh của thuật toán A không vượt 100.
Tệp F đã chỉ định có kích thước lớn hơn 10 MB theo quy ước đơn vị đang dùng.
```

Các tiêu chí và đối tượng cụ thể biến một mô tả mơ hồ thành một khẳng định có thể kiểm tra. Đối tượng có thể đã xác định dù người đọc chưa biết kết quả đo.

## 5. Vai trò của ngữ cảnh, miền và thời điểm

### 5.1. Miền thay đổi có thể làm chân lý thay đổi

So sánh:

```text
A. Tồn tại số nguyên x sao cho 2x = 1.
B. Tồn tại số thực x sao cho 2x = 1.
```

A sai còn B đúng. Cả hai đều là mệnh đề vì miền và lượng từ đã rõ. Khác biệt nằm ở tập đối tượng được phép chọn.

Tương tự, câu “mọi phần tử của a đều dương” cần biết dãy a cụ thể hoặc cần được đặt trong một phát biểu lượng hóa đầy đủ về các dãy.

### 5.2. Một câu có thể chưa đủ đứng riêng nhưng đủ trong đoạn văn

Xét đoạn:

```text
Cho n = 4.
Xét khẳng định: n là số chẵn.
```

Khẳng định thứ hai là mệnh đề đúng trong ngữ cảnh đó. Nếu bỏ dòng khai báo n mà không có thông tin thay thế, nó có thể trở thành điều kiện mở theo n.

Nếu ngữ cảnh đã cố định một số n nhưng chưa tiết lộ giá trị cho người đọc, “n là số chẵn” vẫn có chân lý theo giá trị đã cố định. Không cần n luôn được viết ra bằng một chữ số cụ thể; cần sự diễn giải đủ xác định.

### 5.3. Khẳng định về trạng thái cần cố định trạng thái đang xét

Câu “hàng đợi Q đang rỗng” có thể đúng ở một thời điểm và sai ở thời điểm khác. Điều đó không mâu thuẫn với mô hình hai giá trị: hai lần xét có thể nói về hai trạng thái khác nhau.

Ta có thể viết rõ:

```text
p: Trong trạng thái S₀, hàng đợi Q có 0 phần tử.
q: Trong trạng thái S₁, hàng đợi Q có 0 phần tử.
```

p và q là các khẳng định về những trạng thái đã chỉ định. Khi chương trình thay đổi trạng thái, điều kiện được đánh giá lại trên một đối tượng diễn giải khác.

Đây là lý do các đặc tả thường phân biệt trạng thái trước và sau thao tác thay vì nói chung chung “điều kiện đổi từ đúng thành sai” mà không nói dữ liệu đã thay đổi ra sao.

## 6. Từ điều kiện chứa biến đến mệnh đề

### 6.1. Gán giá trị hoặc cố định đối tượng

Cho điều kiện:

```text
P(x): x > 0, với x là số thực.
```

P(x) phụ thuộc x. Nhưng:

```text
P(3): 3 > 0, đúng.
P(−2): −2 > 0, sai.
```

đều là mệnh đề có giá trị chân lý xác định.

Trong một chương trình, điều kiện `x > 0` được đánh giá khi x đã có giá trị trong trạng thái hiện tại. Ở lần đánh giá đó, chương trình đang kiểm tra một trường hợp cụ thể của P.

### 6.2. Dùng lượng từ

Lượng từ cũng có thể biến một điều kiện chứa biến thành một phát biểu đầy đủ:

```text
∀x ∈ ℝ, x > 0
∃x ∈ ℝ, x > 0
```

Dòng đầu nói mọi số thực đều dương và là mệnh đề sai. Dòng sau nói tồn tại ít nhất một số thực dương và là mệnh đề đúng.

Ký hiệu:

- `∀` đọc là “với mọi”.
- `∃` đọc là “tồn tại”.

Ta chưa cần học toàn bộ quy tắc của logic vị từ để nhận ra điểm cơ bản: miền và cách ràng buộc biến quyết định nội dung khẳng định. Chỉ thêm một lượng từ khác đã có thể tạo một mệnh đề có giá trị chân lý khác.

### 6.3. Nếu còn biến tự do, phát biểu vẫn cần thêm ngữ cảnh

Ví dụ:

```text
∀x ∈ ℤ, x + y > x
```

x đã được lượng từ ràng buộc, nhưng y chưa được xác định. Tính đúng/sai còn phụ thuộc y. Với y bằng 1, khẳng định về mọi x là đúng; với y bằng 0, nó sai.

Không phải cứ xuất hiện “với mọi” hoặc “tồn tại” là toàn bộ công thức đã thành một mệnh đề độc lập với ngữ cảnh. Cần kiểm tra tất cả các biến còn lại.

## 7. Biểu thức không xác định không tự trở thành mệnh đề sai

### 7.1. Ví dụ phép chia cho 0

Trong số thực với phép chia thông thường, biểu thức `1/0` không được xác định. Vì vậy không nên coi:

```text
1/0 = 0
```

là một phép so sánh số thực bình thường rồi tự gán sai chỉ vì không tính được vế trái. Cách viết không tạo được một mệnh đề số học được diễn giải đầy đủ trong mô hình này.

Ta cần sửa miền, sửa biểu thức hoặc định nghĩa rõ một cơ chế khác. Không được âm thầm thêm giá trị mới vào số thực chỉ để hoàn tất phép đánh giá.

### 7.2. Ví dụ truy cập dãy

Cho a là dãy hai phần tử, đánh số từ 0. Chỉ số hợp lệ là 0 và 1. Biểu thức:

```text
a[2] = 7
```

không phải một khẳng định hợp lệ về giá trị phần tử trong mô hình dãy đó, vì `a[2]` chưa có nghĩa.

Một chương trình có thể phát sinh lỗi hoặc xử lý trường hợp này theo một hợp đồng cụ thể. Hành vi đó phải được mô tả riêng; nó không tự đồng nhất với một giá trị logic sai của phép so sánh toán học.

### 7.3. Phân biệt ba tình huống

| Tình huống | Ví dụ | Cách hiểu |
|---|---|---|
| Mệnh đề sai | 2 + 3 = 6 | Có ý nghĩa và có giá trị sai |
| Mệnh đề chưa được người đọc kiểm chứng | Số trên tấm thẻ đã cố định là chẵn | Có chân lý nhưng người đọc thiếu thông tin |
| Biểu thức chưa được định nghĩa trong mô hình | 1/0 = 0 trên số thực thông thường | Chưa thể đánh giá như phép so sánh số thực hợp lệ |

Phân biệt này giúp thiết kế điều kiện kiểm tra đầu vào: trước khi kiểm tra một tính chất của kết quả, phải bảo đảm phép tính tạo kết quả có nghĩa.

## 8. Ký hiệu mệnh đề và bước đầu kết hợp mệnh đề

### 8.1. Mỗi ký hiệu cần giữ một ý nghĩa nhất quán

Ví dụ:

```text
p: Độ dài của dãy a đã chỉ định bằng 0.
q: Dãy a đã chỉ định được sắp xếp không giảm.
```

Một khi đã đặt nghĩa, mọi lần xuất hiện của p trong phần lập luận phải nói về cùng khẳng định đó. Không được lúc đầu dùng p cho “dãy rỗng”, sau đó lặng lẽ dùng p cho “dãy có một phần tử”.

Khi làm việc với những chữ p, q trừu tượng, một phép gán chân lý cho biết chúng được xét là đúng hay sai trong trường hợp hình thức đang phân tích. Khi p đã gắn với một khẳng định cụ thể, giá trị phải phù hợp với cách diễn giải cụ thể đó; chẳng hạn không thể vừa giữ nghĩa “2 + 3 = 5” trong số học thông thường vừa coi nó sai.

### 8.2. Mệnh đề đơn và mệnh đề kết hợp

Ở mức phân tích đang xét, ta có thể lấy một khẳng định làm đơn vị cơ bản rồi kết hợp bằng các từ nối:

```text
p: 6 là số chẵn.
q: 6 là số dương.

p và q: 6 là số chẵn và 6 là số dương.
Không p: 6 không phải số chẵn.
```

Mệnh đề kết hợp cũng có giá trị chân lý dựa trên những mệnh đề thành phần và ý nghĩa của phép kết hợp. Các bài tiếp theo sẽ xét có hệ thống phủ định, hội, tuyển, kéo theo và bảng chân lý.

Ở đây chỉ cần nhớ: trước khi áp dụng phép logic, những thành phần phải là các mệnh đề được diễn giải phù hợp. Một câu hỏi không trở thành mệnh đề chỉ vì ta đặt chữ “và” trước nó.

### 8.3. Đừng dùng phép nối để che một điều kiện chưa có nghĩa

Giả sử muốn nói về nghịch đảo của x. Cách an toàn là nêu miền:

```text
Với x là số thực khác 0, xét khẳng định 1/x > 0.
```

Nếu x còn thay đổi, đây là điều kiện theo x trên miền đã xác định; nếu x đã cố định, nó cho một mệnh đề. Khi lập trình, thứ tự kiểm tra và quy tắc đánh giá biểu thức phải bảo đảm không tính `1/x` tại x bằng 0.

Logic mệnh đề cơ bản không tự giải quyết vấn đề của các hàm hoặc phép toán chưa xác định. Miền và cách diễn giải vẫn phải được thiết lập trước.

## 9. Một quy trình nhận diện mệnh đề

Có thể kiểm tra theo các bước sau:

1. **Xác định vai trò của câu.** Nó khẳng định, hỏi, yêu cầu hành động hay chỉ là một biểu thức?
2. **Xác định đối tượng tham chiếu.** Các từ “này”, “đó”, tên dãy hoặc thuật toán có được cố định không?
3. **Kiểm tra biến và miền.** Biến đã được gán, cố định hoặc lượng hóa đủ chưa?
4. **Kiểm tra điều kiện xác định.** Mọi phép toán và truy cập dữ liệu đều có nghĩa không?
5. **Kiểm tra tiêu chí.** Những từ như nhanh, lớn hoặc tốt đã có nghĩa đủ rõ trong mô hình chưa?
6. **Tách việc phân loại khỏi việc tìm chân lý.** Nếu câu đã là mệnh đề, ta có thể tiếp tục tính, đo hoặc chứng minh để biết đúng/sai.

Bảng ví dụ:

| Cách viết | Kết luận trong ngữ cảnh nêu ở đây |
|---|---|
| 9 là số chẵn | Mệnh đề sai |
| Hãy kiểm tra 9 có chẵn không | Yêu cầu, không phải mệnh đề |
| 9 có chẵn không? | Câu hỏi, không phải mệnh đề |
| x là số chẵn, chưa có ngữ cảnh cho x | Điều kiện mở theo x |
| Với mọi số nguyên x, x² ≥ 0 | Mệnh đề đúng |
| n là số chẵn, sau khi đã cho n = 8 | Mệnh đề đúng trong ngữ cảnh đó |
| 3 + 4 | Biểu thức số học |
| 1/0 = 0 trên số thực thông thường | Chưa có diễn giải phép chia hợp lệ |

Các câu tự tham chiếu có thể tạo nghịch lý, chẳng hạn một câu tự khẳng định chính nó sai. Chúng cần được xử lý bằng một phân tích về ngôn ngữ và ngữ nghĩa riêng. Không nên dùng những câu như vậy làm mệnh đề cơ bản trong mô hình hai giá trị nhập môn rồi gán chân lý một cách tùy tiện.

## 10. Bài tập tự kiểm tra

### Bài 1: Phân loại

Với từng câu, cho biết là mệnh đề, điều kiện chứa biến hay không phải câu khẳng định. Nếu là mệnh đề dễ xác định, nêu giá trị chân lý.

```text
A. 4 + 5 = 9.
B. 4 + 5 = 10.
C. Hãy tính 4 + 5.
D. x + 2 = 7, chưa có ngữ cảnh cho x.
E. Có tồn tại số nguyên âm không?
F. Tồn tại số nguyên âm.
```

### Bài 2: Chưa biết hay không có chân lý?

Một hộp đã được đóng kín và đã chứa một số lượng viên bi xác định. Người quan sát chưa biết số lượng. Câu “số viên bi trong hộp là số chẵn” có phải mệnh đề không? Việc mở hộp để đếm làm thay đổi điều gì nếu không thêm hay lấy bi ra?

### Bài 3: Cố định biến

Cho `P(x): x² = 4`, với x là số nguyên. Đánh giá `P(2)`, `P(−2)` và `P(3)`. Sau đó đánh giá hai mệnh đề “tồn tại số nguyên x sao cho P(x)” và “với mọi số nguyên x, P(x)”.

### Bài 4: Tìm biến còn chưa được xác định

Trong công thức:

```text
∀x ∈ ℤ, x + y = x
```

biến nào đã được lượng hóa, biến nào vẫn cần ngữ cảnh? Nếu cố định y bằng 0 thì khẳng định về mọi x đúng hay sai? Nếu y bằng 1 thì sao?

### Bài 5: Sửa phát biểu mơ hồ

Hãy sửa câu “dãy này lớn” thành một khẳng định toán học rõ ràng bằng cách xác định dãy, thước đo và ngưỡng. Có cần biết ngay câu đã sửa đúng hay sai mới được xem nó là mệnh đề không?

### Bài 6: Sai và không xác định

So sánh hai cách viết trong số thực thông thường:

```text
A. 1/2 = 0.
B. 1/0 = 0.
```

Vì sao không nên xếp cả hai vào cùng một loại “mệnh đề sai do kết quả phép chia không bằng 0”?

## 11. Gợi ý lời giải

**Bài 1.** A là mệnh đề đúng. B là mệnh đề sai. C là yêu cầu hành động. D là điều kiện chứa biến x chưa được xác định. E là câu hỏi. F là mệnh đề đúng, chẳng hạn −1 là một số nguyên âm.

**Bài 2.** Có, với giả thiết hộp và số lượng đã cố định, phát biểu có một giá trị chân lý theo số lượng thật. Đếm giúp thay đổi kiến thức của người quan sát; nếu không thay đổi số bi, nội dung sự thật về số lượng được giữ nguyên.

**Bài 3.** `P(2)` và `P(−2)` đúng; `P(3)` sai. Mệnh đề tồn tại đúng vì có thể chọn 2. Mệnh đề phổ quát sai vì 3 là một phản ví dụ.

**Bài 4.** x được lượng hóa, y chưa được xác định. Khi y bằng 0, khẳng định đúng với mọi số nguyên x. Khi y bằng 1, đẳng thức không đúng với bất kỳ số nguyên x nào, nên khẳng định phổ quát sai.

**Bài 5.** Một cách sửa là: “Dãy a đã chỉ định có hơn 100 phần tử.” Cần a đã được xác định và “số phần tử” là thước đo được chọn. Không cần người đọc đã biết độ dài để phân loại là mệnh đề; tính mệnh đề và việc biết chân lý là hai vấn đề khác nhau.

**Bài 6.** A là mệnh đề số học có nghĩa và sai vì 1/2 khác 0. Ở B, phép chia cho 0 không được định nghĩa trong mô hình số thực đang dùng, nên không thể xem nó là một phép so sánh số thực thông thường đã tính được rồi nhận giá trị sai. Cần giải quyết vấn đề miền trước khi đánh giá quan hệ.

Nhận diện mệnh đề giúp tách những khẳng định có thể lập luận khỏi câu hỏi, yêu cầu, biểu thức và điều kiện còn thiếu ngữ cảnh. Khi đối tượng, miền và cách diễn giải đã rõ, ta có thể đặt tên cho các mệnh đề, kết hợp chúng bằng phép logic và kiểm tra xem kết luận có được hỗ trợ bởi các giả thiết hay không.
