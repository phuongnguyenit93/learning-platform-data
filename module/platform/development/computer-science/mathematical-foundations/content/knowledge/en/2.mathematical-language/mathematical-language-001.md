# Biến, hằng, tham số và miền giá trị

Một công thức như `f(x) = ax + b` chỉ có ý nghĩa đầy đủ khi ta biết x, a và b đại diện cho điều gì, những giá trị nào được phép dùng và đại lượng nào được giữ cố định trong lúc xem xét. Các chữ cái tự chúng chưa nói hết điều đó.

Trong khoa học máy tính, cùng một vấn đề xuất hiện khi ta mô tả đầu vào của thuật toán, điều kiện hợp lệ của dữ liệu, kích thước mảng, ngưỡng cấu hình hoặc trạng thái trước và sau một thao tác. Việc ghi rõ **biến**, **hằng**, **tham số** và **miền giá trị** giúp chuyển một ý tưởng bằng lời thành một đặc tả có thể kiểm tra và lập luận.

Bài học thuộc chương **Ngôn ngữ toán học**, xây dựng cách đọc và viết các công thức dùng trong logic, tập hợp, hàm, chứng minh và phân tích thuật toán. Mục tiêu không phải đoán vai trò từ hình dạng của chữ cái, mà là xác định vai trò ấy từ ngữ cảnh và định nghĩa.

## 1. Đọc một công thức bằng những câu hỏi đúng

Xét mô hình chi phí:

```text
C(q) = rq + b
```

Ta có thể đặt ngữ cảnh như sau:

- q là số yêu cầu xử lý trong một kỳ, nhận giá trị nguyên không âm.
- r là đơn giá cho một yêu cầu, được giữ cố định khi xét một gói dịch vụ.
- b là phí cơ bản của gói dịch vụ, cũng được giữ cố định.
- C(q) là tổng chi phí theo mô hình, gồm phí cơ bản ngay cả khi q bằng 0.

Khi đó q đóng vai trò biến đầu vào, r và b đóng vai trò tham số của gói. Nếu chọn `r = 2` và `b = 10`, ta được một hàm cụ thể:

```text
C(q) = 2q + 10
C(3) = 16
```

Không có định nghĩa đi kèm, biểu thức `rq + b` chưa cho biết q có được âm hay không, r có thay đổi theo từng yêu cầu không hoặc các đại lượng có đơn vị gì.

Khi gặp một công thức, nên hỏi:

1. Mỗi ký hiệu đại diện cho loại đối tượng nào?
2. Nó được phép nhận những giá trị nào?
3. Trong câu hỏi hiện tại, nó thay đổi hay được giữ cố định?
4. Nó có phụ thuộc vào đại lượng khác không?
5. Công thức được xét trong phạm vi nào và có điều kiện gì?

## 2. Biến: một ký hiệu có thể đại diện cho các giá trị khác nhau

### 2.1. Biến không nhất thiết là số chưa biết cần giải

Một **biến** là ký hiệu được dùng để đại diện cho một phần tử trong miền đang xét. Tùy ngữ cảnh, biến có thể đóng những vai trò khác nhau:

| Ngữ cảnh | Ví dụ | Vai trò của biến |
|---|---|---|
| Giải phương trình | `2x + 1 = 7` | Giá trị cần tìm |
| Định nghĩa hàm | `f(x) = x²` | Đầu vào có thể thay đổi |
| Phát biểu điều kiện | `n ≥ 0` | Đối tượng cần kiểm tra |
| Mô tả thuật toán | `i` là chỉ số đang duyệt | Thành phần trạng thái thay đổi theo bước |
| Phát biểu tổng quát | Với mọi số nguyên n, n + 1 là số nguyên | Đối tượng tùy ý trong miền |

Vì vậy, đọc mọi chữ cái như một “ẩn số cần giải” sẽ làm mất nhiều cách sử dụng quan trọng của toán học.

Biến cũng có thể đại diện cho một chuỗi, tập hợp, hàm hoặc đồ thị. Ví dụ:

```text
s là một chuỗi ký tự
A là một tập số nguyên
G là một đồ thị
f là một hàm từ số nguyên đến số nguyên
```

Không có yêu cầu biến toán học phải là số.

### 2.2. Biến cần đi cùng miền

Ký hiệu:

```text
x ∈ ℤ
```

đọc là “x thuộc tập số nguyên”. Nó nói rằng x được xét trong miền số nguyên. Nếu đổi thành `x ∈ ℝ`, x được phép là số thực, bao gồm cả các giá trị như 1/2.

Phương trình `2x = 1` minh họa sự khác biệt:

- Trong miền số nguyên, không có nghiệm.
- Trong miền số thực, có nghiệm `x = 1/2`.

Không thể xác định đầy đủ tập nghiệm nếu chưa biết miền đang xét.

### 2.3. Giá trị của biến và tên biến là hai thứ khác nhau

Trong `f(x) = x²`, chữ x là tên ký hiệu cho đầu vào. Có thể đổi nhất quán thành:

```text
f(t) = t²
```

Hàm được mô tả vẫn như cũ. Nhưng khi thay x bằng một giá trị cụ thể, ta đang làm việc khác:

```text
f(3) = 3² = 9
```

Đổi tên ký hiệu không làm thay đổi quan hệ toán học nếu thực hiện đúng phạm vi. Thế một giá trị vào biến là chọn một trường hợp cụ thể của quan hệ đó.

## 3. Hằng: điều được giữ cố định trong ngữ cảnh

### 3.1. Hằng số cụ thể và ký hiệu cho giá trị cố định

Các giá trị như 0, 1 và 10 là những hằng số cụ thể trong các miền số quen thuộc. Ta cũng có thể dùng một chữ cái cho một giá trị cố định:

```text
Cho c = 5. Xét f(x) = x + c.
```

Trong ngữ cảnh này, c luôn có giá trị 5 còn x là đầu vào thay đổi.

Một giá trị cố định không nhất thiết đã được viết ra bằng số cụ thể:

```text
Cho c là một số thực cố định. Xét f(x) = x + c.
```

Ta chưa biết c bằng bao nhiêu, nhưng trong lúc xét một hàm cụ thể, c không thay đổi. “Chưa biết giá trị” và “được phép thay đổi trong phép xét hiện tại” là hai ý khác nhau.

### 3.2. “Cố định nhưng tùy ý” trong lập luận

Một chứng minh có thể bắt đầu:

> Lấy n là một số nguyên không âm bất kỳ và giữ n cố định trong phần lập luận sau.

Điều này không có nghĩa n là một hằng số đặc biệt của toàn bộ toán học. Ta chọn một phần tử tùy ý của miền và lập luận mà không dùng một tính chất riêng như `n = 7`. Nếu kết luận đúng với lựa chọn tùy ý đó dưới các giả thiết đã nêu, ta có thể tiến tới một phát biểu tổng quát phù hợp.

Trong phân tích thuật toán, câu “với n cố định, xét mọi đầu vào có độ dài n” cũng dùng ý tưởng này. Độ dài được giữ cố định khi so sánh các đầu vào cùng kích thước; sau đó ta có thể thay n để xem chi phí tăng trưởng thế nào.

### 3.3. Quy ước tên không thay thế định nghĩa

Người viết thường dùng `x, y` cho biến, `a, b, c` cho hệ số và chữ hoa cho hằng cấu hình. Đó chỉ là thói quen.

```text
K có thể là tham số sức chứa.
C có thể là hàm chi phí.
c có thể là biến đếm trong một ngữ cảnh khác.
```

Vai trò phải được xác định bằng câu mô tả, khai báo miền và phạm vi sử dụng. Không nên suy ra “chữ hoa luôn là hằng” hoặc “a luôn cố định”.

## 4. Tham số: chọn một thành viên của một họ mô hình

### 4.1. Tham số và biến đầu vào khác nhau về vai trò

Xét họ hàm:

```text
f_a(x) = ax
```

Ta có thể chọn:

```text
a = 2 → f₂(x) = 2x
a = 5 → f₅(x) = 5x
```

a là **tham số** dùng để chọn một hàm trong họ. Sau khi chọn a, x tiếp tục thay đổi để tạo các đầu ra của hàm đó.

Tham số thường được giữ cố định trong một lần xét nhưng có thể thay đổi giữa các cấu hình, các mô hình hoặc các lần chạy. Do đó, nó vừa có thể xem là một giá trị cố định ở phạm vi hẹp, vừa là đại lượng thay đổi khi xét cả họ mô hình.

### 4.2. Cùng một công thức có thể có cách nhìn khác

Với `F(a, x) = ax`, nếu cả a và x được xem là đầu vào thì F là một hàm hai biến. Nếu giữ a cố định rồi chỉ thay x, ta có hàm một biến `f_a`.

Hai cách nhìn đều hợp lệ. Chúng trả lời những câu hỏi khác nhau:

- Giữ a, thay x: đầu ra thay đổi theo đầu vào của một mô hình cụ thể ra sao?
- Giữ x, thay a: mô hình nhạy thế nào với tham số?
- Thay cả a và x: toàn bộ quan hệ hai đầu vào có đặc điểm gì?

“Biến” và “tham số” không phải hai loại ký hiệu có ranh giới tuyệt đối. Sự phân biệt phụ thuộc vào điều đang được giữ cố định trong câu hỏi.

### 4.3. Ví dụ trong thuật toán và cấu hình

Xét một bộ đệm có sức chứa K và đang chứa n phần tử:

```text
K ∈ ℤ, K > 0
n ∈ ℤ, 0 ≤ n ≤ K
```

K có thể là tham số cấu hình của bộ đệm; n là trạng thái hiện tại. Trong một lần hoạt động không thay đổi sức chứa, K được giữ cố định còn n thay đổi khi thêm hoặc lấy phần tử.

Nếu phân tích nhiều bộ đệm có sức chứa khác nhau, K lại là đại lượng thay đổi giữa các trường hợp. Một giá trị có thể là tham số trong phân tích và là đầu vào cấu hình của chương trình.

Trong lập trình, từ “tham số” còn chỉ tên xuất hiện trong khai báo hàm. Khái niệm đó có liên hệ với việc nhận đầu vào, nhưng không đồng nhất hoàn toàn với vai trò tham số trong mô hình toán. Một tham số hàm của chương trình có thể đại diện cho biến dữ liệu, cấu hình hoặc đối tượng cố định tùy cách sử dụng.

## 5. Miền giá trị: những giá trị nào được phép dùng?

### 5.1. Ghi miền bằng tập hợp

Miền của một biến là tập các giá trị mà biến được phép nhận trong ngữ cảnh đang xét. Một số miền thường dùng:

| Ký hiệu hoặc cách ghi | Ý nghĩa |
|---|---|
| `ℤ` | Tập số nguyên |
| `ℝ` | Tập số thực |
| `{0, 1, 2, ...}` | Tập số nguyên không âm |
| `{1, 2, 3, ...}` | Tập số nguyên dương |
| `{true, false}` | Hai giá trị logic |
| `{đỏ, xanh, vàng}` | Một tập trạng thái được liệt kê |

Ký hiệu `ℕ` cho số tự nhiên có những quy ước khác nhau về việc bao gồm 0. Khi 0 có ảnh hưởng đến kết quả, nên nói rõ quy ước hoặc dùng cách ghi không mơ hồ như “số nguyên không âm”. Trong bài này, khi cần phân biệt ta viết trực tiếp tập hoặc điều kiện.

Miền có thể được nêu bằng một tính chất:

```text
D = {x ∈ ℝ | x ≥ 0}
```

Đọc là “D là tập các số thực x sao cho x lớn hơn hoặc bằng 0”. Dấu `|` ở đây có nghĩa “sao cho”, không phải phép chia hay giá trị tuyệt đối.

### 5.2. Miền có thể phụ thuộc tham số

Với bộ đệm sức chứa K, miền của n là:

```text
D_K = {n ∈ ℤ | 0 ≤ n ≤ K}
```

Khi `K = 3`, miền này là `{0, 1, 2, 3}`. Khi thay K, tập giá trị hợp lệ của n cũng thay đổi.

Nếu a là một dãy có độ dài n và đánh chỉ số từ 0, miền chỉ số hợp lệ là:

```text
I_n = {i ∈ ℤ | 0 ≤ i < n}
```

Khi n bằng 0, miền chỉ số là tập rỗng: không có vị trí hợp lệ. Cách ghi điều kiện này giúp diễn đạt chính xác cả trường hợp dãy rỗng.

Các biến cũng có thể phụ thuộc nhau. Nếu đã định nghĩa `n = length(a)`, n không còn là một giá trị độc lập tùy chọn khi a đã cố định. Thay a có thể làm n thay đổi theo.

### 5.3. Kiểu dữ liệu và miền nghiệp vụ

Một kiểu dữ liệu thường xác định một miền biểu diễn, nhưng chưa chắc đủ để xác định miền hợp lệ của bài toán.

Ví dụ, “số phần tử” có thể được lưu bằng kiểu số nguyên. Miền nghiệp vụ của nó thường không cho phép số âm. Nếu có sức chứa K, miền còn bị giới hạn bởi `n ≤ K`.

Ta có ba lớp cần phân biệt:

```text
Loại đại lượng: số nguyên
Điều kiện bài toán: 0 ≤ n ≤ K
Biểu diễn máy tính: kiểu số nguyên hữu hạn cụ thể
```

Số nguyên toán học không có giới hạn trên cố định. Một kiểu số nguyên với số bit cố định chỉ biểu diễn được hữu hạn giá trị. Khi suy luận về chương trình, cần biết công thức đang dùng số nguyên toán học hay giá trị máy tính và có thể xảy ra vượt miền biểu diễn hay không.

### 5.4. Đơn vị là một phần của ý nghĩa

Hai biến cùng nhận số thực nhưng có thể không thay thế cho nhau nếu khác đại lượng:

```text
t: thời gian theo giây
r: tốc độ theo MB/giây
D = rt: lượng dữ liệu theo MB
```

Nếu một đầu vào t được đo bằng mili giây nhưng công thức hiểu là giây, điều kiện “t là số thực không âm” vẫn chưa ngăn được lỗi. Miền số cần đi cùng ý nghĩa và đơn vị khi bài toán có đại lượng đo lường.

## 6. Phân biệt miền của biến, miền xác định, tập đích và tập giá trị

Trong tiếng Việt, cụm “miền giá trị” đôi khi được dùng để chỉ các giá trị được phép của một biến, đôi khi lại chỉ các đầu ra đạt được của một hàm. Cần nêu rõ đang nói đến khái niệm nào.

### 6.1. Ba tập gắn với một hàm

Khi viết:

```text
f: D → C
```

ta có:

- **Miền xác định D:** các đầu vào mà hàm nhận.
- **Tập đích C:** tập chứa đầu ra theo khai báo của hàm.
- **Tập giá trị f(D):** các đầu ra thật sự nhận được khi đầu vào chạy qua D.

Theo định nghĩa của một hàm toàn phần từ D đến C, mỗi đầu vào thuộc D phải có đúng một đầu ra thuộc C. Tập giá trị là một tập con của tập đích:

```text
f(D) = {f(x) | x ∈ D}
f(D) ⊆ C
```

Ví dụ:

```text
f: ℝ → ℝ
f(x) = x²
```

Miền xác định và tập đích đều là `ℝ`, nhưng tập giá trị chỉ là các số thực không âm. Giá trị −1 thuộc tập đích đã khai báo nhưng không có đầu vào thực nào để `f(x) = −1`.

Nếu đổi miền xác định thành số nguyên, tập giá trị trở thành các bình phương của số nguyên: `{0, 1, 4, 9, ...}`. Cùng quy tắc x² nhưng đổi miền sẽ đổi các đầu ra đạt được.

### 6.2. Công thức có thể áp đặt điều kiện xác định

Xét công thức thực:

```text
h(x) = sqrt(x + 1) / (x − 2)
```

Để biểu thức có nghĩa trong số thực:

- Căn bậc hai yêu cầu `x + 1 ≥ 0`.
- Mẫu số yêu cầu `x − 2 ≠ 0`.

Kết hợp lại:

```text
x ≥ −1 và x ≠ 2
```

Đây là miền xác định lớn nhất trong số thực cho công thức theo cách hiểu thông thường của căn bậc hai. Người xây dựng mô hình vẫn có thể chủ động chỉ xét một miền nhỏ hơn, chẳng hạn `0 ≤ x < 2`, nếu bài toán yêu cầu.

Không nên gán tùy tiện một giá trị cho biểu thức ngoài miền. Chẳng hạn `1/0` không bằng 0 trong số thực. Nếu chương trình cần xử lý đầu vào đó, phải định nghĩa một nhánh lỗi hoặc một loại kết quả thích hợp; không coi nó là phép chia số thực bình thường.

### 6.3. Miền không chỉ đến từ phép tính

Biểu thức `age + 1` có nghĩa với số âm về mặt đại số, nhưng biến age dùng cho tuổi có thể bị mô hình giới hạn là số nguyên không âm. Tương tự, `n/2` có nghĩa với nhiều số thực, nhưng n là số phần tử thì vẫn cần điều kiện nguyên không âm.

Miền hợp lệ thường là phần giao của:

1. Điều kiện do loại đối tượng quyết định.
2. Điều kiện để các phép toán có nghĩa.
3. Điều kiện do bài toán hoặc nghiệp vụ đặt ra.

Một công thức tự nó không thay thế được toàn bộ ba nhóm điều kiện này.

## 7. Phạm vi và việc thế giá trị

### 7.1. Phạm vi cho biết một ký hiệu có nghĩa ở đâu

Hai phần lập luận riêng có thể cùng dùng chữ n mà không nói đến cùng một đối tượng. Trong một công thức lớn, một số ký hiệu chỉ có nghĩa bên trong phần được ràng buộc bởi toán tử.

Ví dụ:

```text
S(n) = ∑ từ i = 1 đến n của i²
```

i là chỉ số chạy trong tổng. Ta có thể đổi tên nhất quán thành j:

```text
S(n) = ∑ từ j = 1 đến n của j²
```

Hai tổng có cùng ý nghĩa. i hoặc j là biến được ràng buộc bởi ký hiệu tổng, còn n quyết định giới hạn của tổng. Không thể tùy tiện thay n bằng i hoặc thay một phần các lần xuất hiện của chỉ số mà không kiểm tra phạm vi.

Tương tự, trong câu “với mọi x thuộc D, P(x)”, lượng từ “với mọi” ràng buộc x trong phát biểu tương ứng. Phạm vi ký hiệu giúp ta biết đang nói về một giá trị được truyền từ bên ngoài hay một đối tượng được xét bên trong biểu thức.

### 7.2. Thế giá trị phải nhất quán và đúng miền

Với:

```text
p(x) = x² − 2x
```

thay x bằng 3 nghĩa là thay tất cả các lần xuất hiện liên quan:

```text
p(3) = 3² − 2 × 3 = 3
```

Nếu thay x bằng `t + 1`, cần dùng dấu ngoặc:

```text
p(t + 1) = (t + 1)² − 2(t + 1)
```

Bỏ ngoặc có thể tạo biểu thức khác. Trước khi thế, còn phải kiểm tra giá trị thay vào thuộc miền đang xét. Nếu h chỉ nhận số nguyên, việc thế `x = 1/2` không phải đánh giá một đầu vào hợp lệ của h, dù công thức số học riêng lẻ có thể vẫn tính được.

### 7.3. Biểu thức và mệnh đề khác nhau

`x + 1` là một biểu thức tạo ra giá trị khi x được xác định. `x + 1 > 3` là một điều kiện phụ thuộc x; nó chưa có một giá trị đúng/sai cố định nếu chưa biết x hoặc chưa có lượng từ thích hợp.

Ví dụ:

```text
x = 5 → x + 1 > 3 là đúng
x = 0 → x + 1 > 3 là sai
```

Một câu tổng quát như “với mọi số nguyên x, x + 1 > 3” lại là một phát biểu có thể đánh giá: nó sai vì có phản ví dụ x bằng 0. Phân biệt biểu thức, điều kiện có biến và phát biểu đầy đủ là bước đầu để đọc logic chính xác.

## 8. Biến toán học và biến trong chương trình

### 8.1. Dấu bằng mô tả quan hệ, phép gán mô tả thay đổi

Trong toán học thông thường, `x = x + 1` là một phương trình; trên số nguyên hoặc số thực nó không có nghiệm. Nó không có nghĩa “tăng x lên một”.

Trong một số ngôn ngữ lập trình, dòng tương tự lại dùng dấu `=` làm phép gán. Khi mô tả thuật toán bằng toán học, ta có thể tránh nhầm bằng hai cách:

```text
x := x + 1
```

trong mã giả, hoặc:

```text
x' = x + 1
```

trong mô hình trạng thái. Ở cách thứ hai, x là giá trị trước, x' là giá trị sau. Dấu phẩy trên chỉ vai trò trạng thái trong ngữ cảnh này, không phải đạo hàm.

### 8.2. Giá trị mới phải tiếp tục thuộc miền hợp lệ

Với bộ đệm sức chứa K, bất biến là:

```text
n ∈ ℤ và 0 ≤ n ≤ K
```

Muốn thêm một phần tử bằng cách đặt `n' = n + 1`, cần tiền điều kiện:

```text
n < K
```

Từ đó suy ra `n + 1 ≤ K` và `n + 1 ≥ 0`, nên n' vẫn thuộc miền hợp lệ. Nếu chỉ biết `n ≤ K`, trường hợp `n = K` sẽ làm n' vượt sức chứa.

Ví dụ này cho thấy khai báo miền không chỉ giúp đọc công thức. Nó tạo cơ sở để tìm điều kiện đầu vào và chứng minh thao tác giữ trạng thái hợp lệ.

### 8.3. Hằng trong ngôn ngữ lập trình cần đọc theo quy tắc cụ thể

Một chương trình có thể có biến không được phép gán lại, tham chiếu đến đối tượng có thể thay đổi hoặc giá trị được tính lúc chạy rồi giữ nguyên. Các quy tắc này phụ thuộc ngôn ngữ và loại dữ liệu.

Trong mô hình toán, nói “K được giữ cố định” chỉ nêu giả thiết của phần lập luận. Để phần mềm thật đáp ứng giả thiết đó, thiết kế và cơ chế cài đặt phải bảo đảm không có thay đổi trái với mô hình trong phạm vi đang xét.

Không nên chỉ nhìn tên `MAX_SIZE` rồi mặc nhiên kết luận giá trị của nó không bao giờ thay đổi, cũng không nên coi mọi đối tượng được tham chiếu bởi một tên cố định là có trạng thái bất biến.

## 9. Một ví dụ đặc tả đầy đủ: trung bình của một dãy

Ta muốn mô tả phép tính trung bình số học của một dãy hữu hạn các số thực.

### 9.1. Khai báo đối tượng và phụ thuộc

```text
a = (a₀, a₁, ..., a_(n−1)) là một dãy số thực
n = length(a)
n là số nguyên dương
```

Vì yêu cầu n dương, miền đầu vào không bao gồm dãy rỗng. Mỗi chỉ số i dùng để truy cập a phải là số nguyên thỏa `0 ≤ i < n`.

### 9.2. Định nghĩa kết quả

```text
mean(a) = (a₀ + a₁ + ... + a_(n−1)) / n
```

Các vai trò được phân biệt như sau:

| Ký hiệu | Vai trò |
|---|---|
| a | Đầu vào là một dãy |
| n | Độ dài suy ra từ a, được giữ cố định trong một lần tính |
| i | Chỉ số khi diễn đạt quá trình duyệt hoặc tổng |
| 0 và 1 | Các hằng số dùng trong điều kiện và chỉ số |
| mean(a) | Kết quả số thực |

Khi xét nhiều đầu vào, n có thể thay đổi. Khi chứng minh cho một đầu vào cố định, n được giữ cố định. Không có mâu thuẫn giữa hai cách nhìn vì phạm vi khác nhau.

### 9.3. Trường hợp biên cần được nói rõ

Nếu a rỗng thì `n = 0` và công thức yêu cầu chia cho 0. Có thể chọn hợp đồng “không nhận dãy rỗng”, như trên, hoặc thiết kế một kiểu kết quả biểu thị không có trung bình. Nếu chọn trả về một giá trị quy ước, phải nói rõ quy ước đó và xem nó có phù hợp mục đích hay không.

Không nên âm thầm trả 0 rồi xem đó là hệ quả của công thức trung bình. Với dãy `(0)`, trung bình thật sự bằng 0; với dãy rỗng, vấn đề là thiếu dữ liệu theo định nghĩa hiện tại. Hai trường hợp có ý nghĩa khác nhau.

Nếu chương trình dùng số hữu hạn trong máy tính, còn cần xét sai số hoặc giới hạn biểu diễn của tổng. Đặc tả bằng số thực giúp định nghĩa kết quả toán học; việc cài đặt cần làm rõ mức phù hợp với đặc tả đó.

## 10. Những lỗi thường gặp và cách tự kiểm tra

| Lỗi | Ví dụ hoặc hệ quả | Cách kiểm tra |
|---|---|---|
| Không nêu miền | Không biết `2x = 1` có nghiệm hay không | Ghi x thuộc tập nào trước khi giải |
| Coi tham số là cố định trong mọi ngữ cảnh | Không phân biệt một hàm với cả họ hàm | Nói rõ đang giữ đại lượng nào cố định |
| Đoán vai trò từ tên chữ | Mặc nhiên xem a là hằng | Đọc khai báo và phạm vi |
| Nhầm miền xác định với tập giá trị | Gọi toàn bộ số thực là đầu ra của x² | Liệt kê riêng đầu vào, tập đích và đầu ra đạt được |
| Bỏ trường hợp biên | Dãy rỗng dẫn đến chia cho 0 | Thử n bằng 0, bằng 1 và sát giới hạn |
| Coi các biến phụ thuộc là độc lập | Cho n khác độ dài của a | Ghi quan hệ định nghĩa như `n = length(a)` |
| Thế biểu thức thiếu ngoặc | Thay x bằng t + 1 làm sai thứ tự phép tính | Thay nhất quán và giữ cấu trúc bằng ngoặc |
| Nhầm phép gán với đẳng thức | Dùng `x = x + 1` như phương trình | Dùng mã giả rõ quy ước hoặc phân biệt trạng thái trước/sau |
| Bỏ đơn vị và giới hạn biểu diễn | Trộn giây với mili giây, bỏ qua tràn số | Ghi đơn vị và miền biểu diễn khi cần |

Miền còn có thể làm thay đổi tính đúng/sai của một phát biểu. Chẳng hạn:

```text
x² ≥ x
```

đúng với mọi số nguyên x: số nguyên hoặc không lớn hơn 0, hoặc không nhỏ hơn 1, và ở hai trường hợp đó `x(x − 1) ≥ 0`. Nhưng phát biểu không đúng với mọi số thực; `x = 1/2` cho `1/4 < 1/2`. Bỏ miền khỏi một câu tổng quát có thể làm mất ngay thông tin quyết định.

## 11. Bài tập tự kiểm tra

### Bài 1: Xác định vai trò

Cho họ hàm:

```text
f_t(x) = tx² + c
c = 2
t là số thực dương
x là số thực
```

Trong lúc xét một thành viên cụ thể của họ, x, t và c đóng vai trò gì? Nếu thay đổi t để so sánh các thành viên, vai trò của t được hiểu thế nào?

### Bài 2: Tìm miền xác định

Tìm miền xác định lớn nhất trong số thực của:

```text
h(x) = sqrt(x + 1) / (x − 2)
```

Hãy viết riêng từng điều kiện trước khi kết hợp.

### Bài 3: Phân biệt ba tập của hàm

Cho:

```text
D = {−2, −1, 0, 1, 2}
g: D → ℝ
g(x) = x²
```

Nêu miền xác định, tập đích và tập giá trị. Giá trị 2 thuộc những tập nào trong ba tập đó?

### Bài 4: Kiểm tra điều kiện cập nhật

Một bộ đệm có `K = 1`, hiện có `n = 1`. Trạng thái hiện tại có hợp lệ không? Phép thêm phần tử bằng `n' = n + 1` có được phép theo đặc tả `n < K` không? Phân biệt hai câu hỏi này.

### Bài 5: Phạm vi chỉ số

Xét tổng:

```text
S(n, a) = ∑ từ k = 1 đến n của (k + a)
```

Giả sử n là số nguyên dương và a là số thực. Ký hiệu nào là chỉ số bị ràng buộc bởi tổng? Có thể đổi tên nó thành j như thế nào? Vì sao không được chỉ đổi k ở giới hạn tổng nhưng giữ k trong biểu thức cộng?

## 12. Gợi ý lời giải

**Bài 1.** x là biến đầu vào, t là tham số chọn một thành viên của họ, c là giá trị cố định bằng 2. Khi so sánh nhiều thành viên, t được phép thay đổi trong miền số thực dương. Trong một thành viên cụ thể, t được giữ cố định còn x thay đổi. Nếu coi cả t và x là đầu vào, cũng có thể mô tả bằng một hàm hai biến.

**Bài 2.** Điều kiện căn bậc hai là `x + 1 ≥ 0`, tức `x ≥ −1`. Điều kiện mẫu khác 0 là `x ≠ 2`. Miền cần tìm là `{x ∈ ℝ | x ≥ −1 và x ≠ 2}`.

**Bài 3.** Miền xác định là D, tập đích là `ℝ`, tập giá trị là `{0, 1, 4}`. Giá trị 2 thuộc D và thuộc tập đích, nhưng không thuộc tập giá trị: không có phần tử nào của D có bình phương bằng 2. Việc một số vừa là đầu vào vừa thuộc tập đích không bắt buộc nó phải xuất hiện như một đầu ra.

**Bài 4.** Trạng thái hiện tại hợp lệ vì `0 ≤ 1 ≤ 1`. Nhưng nó không thỏa tiền điều kiện thêm vì `1 < 1` là sai. Nếu vẫn tăng n, kết quả 2 sẽ nằm ngoài miền hợp lệ `{0, 1}`. Một trạng thái hợp lệ không có nghĩa mọi thao tác đều được phép thực hiện tại trạng thái đó.

**Bài 5.** k là chỉ số bị ràng buộc. Đổi tên nhất quán cho:

```text
S(n, a) = ∑ từ j = 1 đến n của (j + a)
```

n và a là các đại lượng từ bên ngoài quyết định giá trị tổng. Nếu chỉ đổi k ở giới hạn thành j nhưng vẫn giữ `(k + a)`, j không còn được dùng trong số hạng, còn k không được tổng ràng buộc theo cách cũ; đó là một biểu thức khác hoặc một biểu thức chưa được xác định đủ ngữ cảnh.

Một mô tả toán học rõ ràng cần cho người đọc biết ký hiệu đang đại diện cho điều gì, được phép nhận những giá trị nào và được giữ cố định ở phạm vi nào. Khi những điều này đã rõ, ta có thể viết điều kiện logic, định nghĩa hàm, tìm phản ví dụ và chứng minh hành vi của thuật toán mà không phải dựa vào những giả định ngầm về các chữ cái.
