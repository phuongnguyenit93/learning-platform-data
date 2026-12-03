# Biến cục bộ, cấu trúc phụ và bộ đệm tạm

Khi phân tích bộ nhớ của một thuật toán, không chỉ cần đếm những cấu trúc dữ liệu chính mà thuật toán tạo ra. Các biến cục bộ, vùng nhớ dùng để lưu trạng thái, ngăn xếp lời gọi đệ quy và bộ đệm tạm đều góp phần vào lượng bộ nhớ cần thiết trong lúc chạy. Một thuật toán có thể chỉ dùng vài biến vô hướng, nhưng cũng có thể tạo bản sao của toàn bộ đầu vào hoặc giữ nhiều cấu trúc phụ cùng lúc.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta đánh giá tính đúng đắn, thời gian và bộ nhớ theo quy mô đầu vào. Bài học này tập trung vào cách nhận diện và tính chi phí của biến cục bộ, cấu trúc phụ và bộ đệm tạm; phân biệt bộ nhớ phụ với dữ liệu đầu vào và đầu ra; đồng thời xét thời gian sống của các vùng nhớ để xác định lượng bộ nhớ cực đại mà thuật toán cần.

## 1. Bộ nhớ của thuật toán gồm những gì?

Khi một chương trình chạy, nó có thể dùng bộ nhớ cho nhiều mục đích:

- **Dữ liệu đầu vào:** Mảng, chuỗi, đồ thị hoặc bản ghi mà thuật toán nhận được.
- **Dữ liệu đầu ra:** Kết quả mà thuật toán tạo ra, chẳng hạn mảng đã sắp xếp, danh sách đường đi hoặc bảng kết quả.
- **Biến cục bộ:** Chỉ số vòng lặp, biến tích lũy, biến tạm và các tham số của lời gọi hàm.
- **Cấu trúc dữ liệu phụ:** Mảng đánh dấu, bảng băm, hàng đợi, ngăn xếp, bảng nhớ kết quả hoặc cây tìm kiếm được tạo trong quá trình xử lý.
- **Bộ đệm tạm:** Vùng nhớ dùng để gom dữ liệu, sao chép, chuyển đổi, trộn hoặc đọc ghi theo khối.
- **Ngăn xếp lời gọi:** Thông tin được lưu cho mỗi lời gọi hàm, đặc biệt quan trọng với đệ quy.

Để phân tích có ý nghĩa, cần công bố rõ phần nào được tính. Trong nhiều bài phân tích thuật toán, **bộ nhớ phụ** (*auxiliary space*) là bộ nhớ bổ sung ngoài đầu vào; một số quy ước còn loại trừ vùng nhớ dành riêng cho đầu ra. Khi so sánh hai thuật toán, phải dùng cùng quy ước.

Ta thường đo bộ nhớ bằng số từ máy (*words*) trong mô hình word-RAM hoặc bằng số bit/byte trong mô hình khác. Nếu một biến số nguyên vừa trong một từ, nó thường được tính là một từ. Nếu giá trị có độ dài thay đổi, cần tính số từ hoặc số bit thực sự cần để biểu diễn nó.

## 2. Bộ nhớ phụ và bộ nhớ tổng

Gọi `n` là kích thước đầu vào. Có thể tách lượng bộ nhớ thành:

\[
S_{total}(n)=S_{input}(n)+S_{output}(n)+S_{aux}(n),
\]

trong đó:

- `S_input(n)` là bộ nhớ lưu đầu vào.
- `S_output(n)` là bộ nhớ dành cho kết quả.
- `S_aux(n)` là bộ nhớ bổ sung mà thuật toán sử dụng.

Công thức trên giả định ba vùng được tính riêng. Nếu thuật toán sửa đầu vào tại chỗ, hoặc đầu ra dùng chung vùng nhớ với đầu vào, không cộng một vùng hai lần; hãy mô tả rõ vùng nhớ nào thực sự được cấp phát.

Trong một số bài toán, đầu vào được lưu sẵn và không tính vào không gian phụ. Trong bài toán khác, đầu ra là một phần quan trọng của yêu cầu và phải được tính vào tổng bộ nhớ. Không có một quy ước duy nhất phù hợp cho mọi mục đích; điều quan trọng là ghi rõ phạm vi.

Ví dụ, một thuật toán nhận mảng `A` có `n` phần tử và tạo mảng kết quả `B` có `n` phần tử. Nếu mỗi phần tử chiếm một từ:

- Bộ nhớ đầu vào là `Θ(n)` từ.
- Bộ nhớ đầu ra là `Θ(n)` từ.
- Nếu thuật toán chỉ dùng thêm vài biến vô hướng, bộ nhớ phụ là `Θ(1)` từ.
- Tổng bộ nhớ của cả ba vùng là `Θ(n)` từ.

Vì vậy, câu “thuật toán dùng `O(1)` bộ nhớ” chỉ chính xác khi nói rõ đó là bộ nhớ phụ, không tính mảng đầu vào và đầu ra.

## 3. Biến cục bộ

Biến cục bộ được khai báo hoặc tạo trong một hàm, một khối lệnh hoặc một lần gọi hàm. Các biến này thường lưu trạng thái trung gian và có thời gian sống gắn với phạm vi thực thi.

### 3.1. Một số lượng cố định biến vô hướng

Xét thuật toán tính tổng mảng:

```text
ARRAY-SUM(A, n):
    total = 0
    i = 0
    while i < n:
        total = total + A[i]
        i = i + 1
    return total
```

Ngoài mảng `A`, thuật toán chỉ cần hai biến `total` và `i`. Nếu mỗi biến vừa trong một từ máy, bộ nhớ phụ không tăng theo `n`:

\[
S_{aux}(n)=\Theta(1).
\]

Vòng lặp chạy `n` lần nên thời gian là `Θ(n)`, nhưng số biến vô hướng đang sống vẫn là một hằng số. Thời gian và bộ nhớ là hai đại lượng khác nhau; không thể suy ra bộ nhớ `Θ(n)` chỉ vì thuật toán duyệt `n` phần tử.

### 3.2. Số biến cố định không đồng nghĩa kích thước cố định

Một hàm có thể chỉ khai báo một biến nhưng biến đó tham chiếu đến một cấu trúc lớn:

```python
def duplicate_values(A):
    result = list(A)
    return result
```

Trong ví dụ này, tên biến `result` chỉ là một tham chiếu, nhưng thao tác tạo danh sách sao chép `n` phần tử cần `Θ(n)` bộ nhớ. Khi phân tích, phải tính vùng dữ liệu mà biến trỏ tới, không chỉ đếm số tên biến.

Tương tự, một biến số nguyên có thể chứa giá trị lớn tùy theo `n`. Trong word-RAM, nếu giả định giá trị vừa trong một từ thì biến đó có chi phí hằng số. Với số nguyên độ dài tùy ý, một giá trị có `b` bit cần `Θ(b)` bit hoặc `Θ(⌈b/w⌉)` từ máy.

### 3.3. Biến tạm và phép gán

Phép gán một biến vô hướng thường chỉ cần một lượng bộ nhớ hằng số. Tuy nhiên, biểu thức tạo ra dữ liệu mới có thể cấp phát vùng nhớ lớn:

```python
left = A[:mid]
right = A[mid:]
```

Trong Python, hai lát cắt danh sách tạo hai danh sách mới chứa các tham chiếu đến phần tử. Nếu `A` có `n` phần tử và chia gần đôi, hai danh sách này cùng cần tổng cộng `Θ(n)` vị trí tham chiếu. Nếu chỉ dùng chỉ số `lo`, `mid`, `hi` để biểu diễn các đoạn mà không sao chép, các biến chỉ số cần `Θ(1)` từ phụ.

Khi đọc mã nguồn, hãy phân biệt một biến mới chỉ lưu địa chỉ/tham chiếu với thao tác tạo bản sao dữ liệu. Hai cách viết có thể nhìn tương tự nhưng có chi phí bộ nhớ rất khác nhau.

## 4. Cấu trúc dữ liệu phụ

Cấu trúc phụ lưu thông tin cần thiết để thuật toán tiếp tục xử lý. Kích thước của chúng thường phụ thuộc vào số phần tử, số trạng thái hoặc số đối tượng mà thuật toán cần ghi nhớ.

| Cấu trúc phụ | Công dụng | Kích thước thường gặp |
|---|---|---|
| Mảng đánh dấu `visited` | Ghi nhận phần tử đã xử lý | `Θ(n)` phần tử |
| Bảng băm hoặc tập hợp | Tra cứu, loại trùng, ghi nhớ trạng thái | `Θ(k)` phần tử với `k` khóa được lưu |
| Hàng đợi | Lưu các phần tử đang chờ xử lý | Tối đa phụ thuộc số phần tử đang chờ |
| Ngăn xếp tường minh | Lưu trạng thái cần xử lý tiếp | Phụ thuộc số trạng thái trên ngăn xếp |
| Bảng quy hoạch động | Lưu kết quả bài toán con | Phụ thuộc số trạng thái |
| Mảng cha hoặc mảng khoảng cách | Lưu kết quả duyệt đồ thị | Thường `Θ(V)` phần tử |

Kích thước thực tế có thể thấp hơn giới hạn tối đa trên một số đầu vào. Khi phân tích trường hợp xấu nhất, ta dùng cận lớn nhất có thể đạt được trong miền đầu vào hợp lệ.

### 4.1. Mảng đánh dấu

Khi kiểm tra các phần tử đã xuất hiện, thuật toán có thể dùng mảng Boolean `seen` gồm `n` vị trí:

```text
seen = array of n false values
for x in A:
    if not seen[x]:
        seen[x] = true
```

Nếu miền giá trị cho phép ánh xạ mỗi khóa vào một chỉ số và cần đánh dấu toàn bộ `n` giá trị, cấu trúc `seen` dùng `Θ(n)` phần tử. Nếu miền khóa rất lớn hoặc thưa, bảng băm chỉ lưu những khóa thực sự xuất hiện có thể tiết kiệm bộ nhớ hơn, nhưng có chi phí phụ cho bảng và metadata.

### 4.2. Hàng đợi trong duyệt đồ thị

Trong BFS trên đồ thị có `V` đỉnh, thuật toán thường dùng:

- Mảng hoặc tập `visited` để đánh dấu đỉnh đã phát hiện.
- Hàng đợi chứa các đỉnh đang chờ mở rộng.
- Có thể thêm mảng `parent` hoặc `distance` để lưu kết quả.

Mỗi đỉnh được đưa vào hàng đợi tối đa một lần nếu đánh dấu khi phát hiện. Do đó, hàng đợi chứa tối đa `O(V)` đỉnh; `visited`, `parent` và `distance` cũng có kích thước `O(V)`. Nếu đồ thị đầu vào được lưu bằng danh sách kề và không tính vào bộ nhớ phụ, phần bộ nhớ phụ của BFS là `O(V)` từ, không kể cấu trúc kết quả nếu quy ước tách riêng.

### 4.3. Bảng quy hoạch động

Một thuật toán quy hoạch động có thể lưu kết quả cho nhiều trạng thái để tránh tính lại. Nếu có `n+1` trạng thái một chiều, bảng cần `Θ(n)` ô. Nếu có `n×m` trạng thái, bảng đầy đủ cần `Θ(nm)` ô.

Ví dụ, bài toán khoảng cách chỉnh sửa giữa hai chuỗi độ dài `n` và `m` thường dùng bảng `D` kích thước `(n+1)×(m+1)`, nên bộ nhớ bảng là `Θ(nm)`. Nếu chỉ cần hàng hiện tại và hàng trước, có thể giảm bộ nhớ xuống `Θ(min(n,m))` bằng cách xoay vai trò hai hàng, dù thời gian tính toán vẫn có bậc `Θ(nm)`.

## 5. Bộ đệm tạm

Bộ đệm (*buffer*) là vùng nhớ giữ dữ liệu trong thời gian ngắn để gom thao tác, chuyển đổi định dạng hoặc hỗ trợ xử lý theo khối. Bộ đệm thường giúp giảm số lần truy cập thiết bị, cải thiện tính tuần tự hoặc tách tốc độ giữa hai thành phần.

### 5.1. Bộ đệm có kích thước cố định

Nếu thuật toán luôn cấp phát một bộ đệm có `B` phần tử và `B` là hằng số không phụ thuộc vào `n`, bộ nhớ đệm là `Θ(1)` theo `n`:

```text
buffer = array of B items
while more input:
    read at most B items into buffer
    process buffered items
```

Khi `B` cố định, lượng bộ nhớ phụ không tăng theo kích thước toàn bộ luồng dữ liệu. Tuy nhiên, `B` có thể là một hằng số lớn và ảnh hưởng đến dung lượng tuyệt đối. Trong thực nghiệm, kích thước bộ đệm cũng có thể ảnh hưởng thông lượng và số lần I/O.

### 5.2. Bộ đệm tỷ lệ với kích thước đầu vào

Nếu thuật toán tạo bộ đệm chứa toàn bộ `n` phần tử, bộ nhớ đệm là `Θ(n)`. Ví dụ, khi sắp xếp trộn, thuật toán thường cần một vùng tạm đủ chứa các phần tử đang trộn. Với một mảng phụ dùng chung có kích thước `n`, bộ nhớ phụ là `Θ(n)`.

### 5.3. Xử lý theo lô

Một cách giảm bộ nhớ là chia dữ liệu thành các lô có kích thước `B`, xử lý từng lô rồi giải phóng hoặc ghi kết quả trước khi đọc lô tiếp theo. Nếu mỗi thời điểm chỉ giữ một lô và một số biến phụ, bộ nhớ tạm có thể là:

\[
S_{aux}(n)=\Theta(B).
\]

Nếu `B` cố định, bộ nhớ phụ là `Θ(1)` theo `n`. Nếu `B` được chọn bằng `√n`, bộ nhớ phụ là `Θ(√n)`. Việc chọn `B` tạo ra sự đánh đổi giữa bộ nhớ, số lần đọc ghi và hiệu quả xử lý.

### 5.4. Đọc luồng và bộ đệm mạng

Khi xử lý tệp lớn hoặc dữ liệu mạng, thuật toán có thể đọc từng khối thay vì nạp toàn bộ dữ liệu vào RAM. Nếu chỉ giữ bộ đệm đầu vào và đầu ra mỗi bộ `B` byte, lượng bộ nhớ bộ đệm là `Θ(B)`, không phụ thuộc trực tiếp vào tổng kích thước tệp.

Nếu chương trình đồng thời giữ một danh sách tất cả bản ghi đã đọc, bộ nhớ vẫn có thể tăng theo tổng số bản ghi. Vì vậy, chỉ dùng API đọc theo luồng chưa đủ để bảo đảm bộ nhớ hằng số; cần kiểm tra xem chương trình có tích lũy dữ liệu cũ hay không.

## 6. Thời gian sống và bộ nhớ cực đại

Không phải mọi vùng nhớ được cấp phát trong suốt chương trình đều tồn tại cùng lúc. Để phân tích bộ nhớ cần thiết, hãy xem xét **thời gian sống** (*lifetime*) của từng biến và cấu trúc.

Gọi `L(t)` là tập các vùng nhớ còn đang được sử dụng tại thời điểm `t`. Lượng bộ nhớ sống tại thời điểm đó là tổng kích thước các vùng trong tập. Bộ nhớ cực đại được mô tả bởi:

\[
S_{peak}(n)=\max_t\sum_{x\in L(t)}\operatorname{size}(x).
\]

Đây thường là đại lượng phù hợp khi hỏi thuật toán cần tối đa bao nhiêu bộ nhớ cùng lúc. Tổng lượng byte đã cấp phát trong toàn bộ thời gian chạy là một đại lượng khác; nó có thể lớn dù các vùng nhớ cũ đã được giải phóng trước khi vùng mới được tạo.

### 6.1. Hai vùng nhớ không sống đồng thời

Giả sử thuật toán lần lượt tạo hai mảng tạm, mỗi mảng có `n` phần tử, nhưng giải phóng mảng thứ nhất trước khi tạo mảng thứ hai. Đỉnh bộ nhớ tạm có thể là `Θ(n)`, không phải `Θ(2n)` theo bậc; cả hai cách viết đều là `Θ(n)`, nhưng việc phân tích thời gian sống giúp xác định lượng byte cực đại chính xác hơn.

### 6.2. Hai vùng nhớ cùng sống

Nếu thuật toán giữ đồng thời hai bản sao, mỗi bản sao có `n` phần tử, tổng bộ nhớ sống là `2n` phần tử, vẫn thuộc `Θ(n)`. Hệ số `2` không đổi bậc tiệm cận nhưng có thể quan trọng khi dung lượng RAM bị giới hạn.

### 6.3. Tổng cấp phát khác với bộ nhớ cực đại

Một thuật toán có thể tạo rồi giải phóng `n` bộ đệm, mỗi bộ đệm có `B` phần tử, theo trình tự. Tổng lượng cấp phát trong toàn bộ lần chạy có thể là `Θ(nB)`, trong khi bộ nhớ cực đại đồng thời chỉ là `Θ(B)` nếu mỗi bộ đệm cũ được giải phóng trước khi bộ đệm tiếp theo được tạo.

Tổng cấp phát vẫn có thể ảnh hưởng thời gian do chi phí cấp phát, thu gom rác hoặc phân mảnh bộ nhớ. Nhưng khi nói về không gian phụ cực đại, cần tập trung vào lượng dữ liệu còn sống cùng lúc.

## 7. Ngăn xếp lời gọi và biến cục bộ trong đệ quy

Mỗi lời gọi hàm có thể cần một khung ngăn xếp (*stack frame*) để lưu tham số, biến cục bộ, địa chỉ quay về và thông tin thực thi khác. Với đệ quy, nhiều khung có thể cùng tồn tại.

Nếu mỗi lời gọi dùng `Θ(1)` từ và độ sâu đệ quy là `d(n)`, bộ nhớ ngăn xếp là:

\[
S_{stack}(n)=\Theta(d(n)).
\]

Ví dụ:

- Đệ quy giảm `n` đi `1` ở mỗi lần gọi thường có độ sâu `Θ(n)`.
- Đệ quy chia đôi kích thước bài toán thường có độ sâu `Θ(log n)`.
- Duyệt cây có độ sâu phụ thuộc chiều cao cây `h`, nên ngăn xếp thường là `O(h)`.

### 7.1. Ví dụ giai thừa đệ quy

```text
FACTORIAL(n):
    if n <= 1:
        return 1
    return n * FACTORIAL(n - 1)
```

Có `Θ(n)` lời gọi đang chờ nhau trước khi đạt trường hợp cơ sở. Mỗi khung dùng một lượng bộ nhớ hằng số, nên bộ nhớ ngăn xếp là `Θ(n)`. Thuật toán lặp dùng một biến tích lũy có thể tính giai thừa với `Θ(1)` biến phụ theo mô hình số nguyên một từ; nếu số nguyên có độ dài tùy ý, phải cộng thêm bộ nhớ cho giá trị kết quả đang tăng số bit.

### 7.2. Đệ quy chia đôi

Một thuật toán giảm kích thước bài toán từ `n` xuống khoảng `n/2` sau mỗi lời gọi có độ sâu `Θ(log n)`. Nếu mỗi khung dùng `Θ(1)` từ, ngăn xếp là `Θ(log n)` từ.

Độ sâu cây đệ quy không đồng nhất với tổng số lời gọi. Merge sort có tổng cộng `Θ(n)` lời gọi nhưng độ sâu `Θ(log n)`. Nếu các nhánh đệ quy được thực hiện tuần tự và kết quả nhánh trước được giải phóng trước khi nhánh sau kết thúc, số khung đồng thời phụ thuộc độ sâu đường đi đang hoạt động, không phải tổng số nút của cây.

### 7.3. Đệ quy đuôi và tối ưu hóa

Một lời gọi đệ quy ở vị trí cuối cùng của hàm có thể là đệ quy đuôi (*tail recursion*). Một số ngôn ngữ hoặc trình biên dịch có thể tối ưu để tái sử dụng khung gọi, nhưng không phải môi trường nào cũng bảo đảm điều này. Khi phân tích thuật toán, chỉ tính bộ nhớ ngăn xếp `O(1)` cho đệ quy đuôi nếu mô hình hoặc môi trường thực thi cam kết tối ưu hóa đó; nếu không, dùng độ sâu lời gọi làm cận an toàn.

## 8. Ví dụ tổng hợp về bộ nhớ phụ

### 8.1. Đảo mảng tại chỗ

```text
REVERSE(A, n):
    left = 0
    right = n - 1
    while left < right:
        swap(A[left], A[right])
        left = left + 1
        right = right - 1
```

Thuật toán chỉ dùng hai chỉ số và một biến tạm cho phép hoán đổi. Nếu các giá trị nằm trong một từ, bộ nhớ phụ là `Θ(1)` từ. Mảng `A` được sửa trực tiếp và là dữ liệu đầu vào, nên không tính nó vào bộ nhớ phụ theo quy ước loại trừ đầu vào.

### 8.2. Tạo bản sao trước khi sắp xếp

```python
def sorted_copy(A):
    B = list(A)
    B.sort()
    return B
```

Danh sách `B` chứa `n` tham chiếu, nên riêng bản sao cần `Θ(n)` vị trí. Thuật toán sắp xếp còn có thể dùng bộ nhớ phụ riêng tùy cách cài đặt. Khi tính tổng bộ nhớ cực đại, cần xem `B` và các vùng nhớ bên trong thao tác sắp xếp có sống đồng thời hay không.

### 8.3. Merge sort với một mảng tạm dùng chung

Một cài đặt merge sort có thể cấp phát một mảng phụ `temp` kích thước `n` ngay từ đầu rồi tái sử dụng nó ở các bước trộn. Mảng `temp` dùng `Θ(n)` phần tử. Ngăn xếp đệ quy có độ sâu `Θ(log n)`. Tổng bộ nhớ phụ là:

\[
S_{aux}(n)=\Theta(n)+\Theta(\log n)=\Theta(n).
\]

Nếu cài đặt tạo bản sao các nửa ở từng lời gọi, phải xét thời gian sống của những bản sao đó để xác định đỉnh bộ nhớ; không nên áp dụng kết quả của phiên bản dùng chung bộ đệm cho mọi cài đặt.

### 8.4. Duyệt BFS

Với đồ thị có `V` đỉnh, một cài đặt BFS thông thường cần mảng `visited` và hàng đợi. Nếu lưu thêm `parent` và `distance`, mỗi cấu trúc có tối đa `O(V)` phần tử. Vì vậy, bộ nhớ phụ tổng thể vẫn là `O(V)` từ, ngoài biểu diễn đồ thị đầu vào. Hàng đợi có thể nhỏ hơn nhiều trên một đồ thị cụ thể, nhưng trong trường hợp xấu nhất có thể chứa `Θ(V)` đỉnh.

### 8.5. Xử lý tệp theo khối

Giả sử một tệp có `N` bản ghi và chương trình chỉ giữ một bộ đệm `B` bản ghi, xử lý xong rồi ghi kết quả trước khi đọc khối kế tiếp. Nếu không tích lũy các bản ghi đã xử lý, bộ nhớ phụ cho dữ liệu tạm là `Θ(B)`, không phải `Θ(N)`. Nếu chương trình lưu toàn bộ kết quả trong danh sách trước khi ghi, bộ nhớ đầu ra hoặc phụ sẽ tăng theo `N`.

## 9. Cách tính bộ nhớ trong chương trình thực tế

Khi đọc mã nguồn hoặc thiết kế thuật toán, hãy thực hiện các bước:

1. **Xác định phạm vi đo:** Có tính đầu vào, đầu ra, thư viện, runtime và bộ nhớ hệ thống không? Nếu chỉ phân tích thuật toán, hãy nêu rõ quy ước.
2. **Liệt kê biến cục bộ:** Phân biệt biến vô hướng với biến tham chiếu đến mảng, chuỗi hoặc đối tượng lớn.
3. **Liệt kê cấu trúc phụ:** Ghi kích thước tối đa và số lượng phần tử có thể được lưu.
4. **Tìm bộ đệm và bản sao:** Kiểm tra thao tác slicing, concatenation, chuyển đổi định dạng, serialization và các hàm thư viện có tạo vùng nhớ mới không.
5. **Tính ngăn xếp:** Xác định độ sâu đệ quy hoặc số khung lời gọi có thể cùng tồn tại.
6. **Xét thời gian sống:** Xác định những vùng nhớ nào được giữ đồng thời và vùng nào được giải phóng hoặc tái sử dụng.
7. **Cộng các thành phần:** Lấy tổng các vùng sống đồng thời; khi chỉ cần bậc tiệm cận, số hạng lớn nhất thường chi phối.
8. **Ghi đơn vị và giả định:** Nêu số từ, bit, byte, kích thước phần tử và cách tính đầu vào/đầu ra.

Một bảng kiểm kê có thể giúp tránh bỏ sót:

| Thành phần | Số lượng tối đa | Kích thước mỗi phần tử | Bộ nhớ tiệm cận |
|---|---:|---:|---:|
| Biến chỉ số và biến tích lũy | Hằng số | Một từ | `Θ(1)` |
| Mảng đánh dấu | `n` | Một bit hoặc một từ tùy cài đặt | `O(n)` bit hoặc từ |
| Hàng đợi | Tối đa `n` | Một tham chiếu hoặc chỉ số | `O(n)` từ |
| Bộ đệm | `B` | Một bản ghi hoặc phần tử | `O(B)` đơn vị phần tử |
| Ngăn xếp đệ quy | `d(n)` khung | `O(1)` từ mỗi khung | `O(d(n))` từ |

## 10. Những yếu tố triển khai có thể làm tăng bộ nhớ

Phân tích trừu tượng thường đếm số phần tử hoặc số từ. Chương trình thực tế có thể cần thêm dung lượng cho:

- **Metadata của đối tượng:** Con trỏ, bộ đếm tham chiếu, kiểu đối tượng và thông tin quản lý.
- **Dung lượng dự phòng:** Một số mảng động cấp phát nhiều chỗ hơn số phần tử hiện tại để giảm số lần mở rộng.
- **Căn chỉnh bộ nhớ:** Địa chỉ và kích thước vùng dữ liệu có thể được căn theo ranh giới nhất định.
- **Bộ nhớ đệm của thư viện:** Hàm đọc tệp, giải mã hoặc sắp xếp có thể tạo bộ đệm nội bộ.
- **Thu gom rác:** Đối tượng không còn được dùng có thể chưa được thu hồi ngay lập tức.
- **Bộ nhớ tạm của trình biên dịch hoặc runtime:** Một số phép toán có thể tạo đối tượng trung gian.

Những yếu tố này thường làm thay đổi hệ số hoặc dung lượng thực tế. Tuy nhiên, nếu chúng tạo ra số lượng đối tượng tỷ lệ với `n`, chúng cũng có thể ảnh hưởng đến bậc bộ nhớ. Vì thế, khi đo bộ nhớ thực nghiệm, cần phân biệt bộ nhớ của thuật toán với bộ nhớ của toàn bộ tiến trình và runtime.

## 11. Những nhầm lẫn thường gặp

- **Đếm số biến thay vì kích thước dữ liệu:** Một biến có thể tham chiếu đến một mảng lớn.
- **Cho rằng biến cục bộ luôn có `O(1)` bộ nhớ:** Chỉ đúng với số lượng cố định giá trị có kích thước cố định.
- **Bỏ qua bản sao ẩn:** Cắt lát, nối chuỗi hoặc chuyển đổi có thể cấp phát dữ liệu mới.
- **Coi bộ nhớ phụ và tổng bộ nhớ là một:** Cần nêu rõ có tính đầu vào và đầu ra không.
- **Đếm tổng cấp phát thay cho bộ nhớ cực đại:** Vùng nhớ đã giải phóng không nhất thiết còn chiếm bộ nhớ sống của thuật toán.
- **Bỏ qua ngăn xếp đệ quy:** Mỗi lời gọi có thể giữ biến và tham số cho đến khi lời gọi con trả về.
- **Giả định bộ đệm luôn là hằng số:** Nếu kích thước bộ đệm tăng theo `n`, bộ nhớ cũng tăng theo.
- **Cho rằng đọc theo luồng luôn dùng bộ nhớ hằng số:** Chương trình có thể vẫn tích lũy dữ liệu đã đọc.
- **Áp dụng kết quả cho một cách cài đặt khác:** Phiên bản dùng chung mảng tạm và phiên bản tạo nhiều bản sao có thể có đỉnh bộ nhớ khác nhau.

## 12. Kết luận

Biến cục bộ, cấu trúc phụ, bộ đệm tạm và ngăn xếp lời gọi đều góp phần vào bộ nhớ mà thuật toán sử dụng. Một số lượng cố định biến vô hướng thường chỉ cần `Θ(1)` từ, nhưng một biến tham chiếu đến bản sao mảng hoặc một cấu trúc phụ có thể cần `Θ(n)` hay nhiều hơn. Bộ đệm có thể là hằng số, tỷ lệ với kích thước đầu vào hoặc được chọn theo lô để cân bằng giữa bộ nhớ và I/O.

Khi tính không gian, hãy xác định rõ đầu vào và đầu ra có được tính không, đo kích thước của dữ liệu mà biến tham chiếu tới, xét các cấu trúc sống đồng thời và tính cả độ sâu đệ quy. Bộ nhớ cực đại phụ thuộc vào thời gian sống của các vùng cấp phát; tổng lượng cấp phát trong suốt lần chạy là một đại lượng khác. Những quy ước này giúp so sánh chính xác bộ nhớ phụ và hiểu vì sao các cách cài đặt cùng một thuật toán có thể cần lượng bộ nhớ thực tế khác nhau.
