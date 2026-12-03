# Đặc tả đầu vào, đầu ra và điều kiện hợp lệ

Trong chương **Đặc tả và tính đúng**, ta mô tả một bài toán bằng cách xác định dữ liệu nào được đưa vào, kết quả nào phải được tạo ra và những điều kiện nào khiến một trường hợp đầu vào được xem là hợp lệ. Bản mô tả đó được gọi là **đặc tả bài toán** (*problem specification*). Đặc tả là căn cứ để thiết kế thuật toán, chứng minh tính đúng đắn và xác định chính xác phạm vi đầu vào khi phân tích thời gian và bộ nhớ.

Bài học thuộc module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`. Module này nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán thông qua ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Vì vậy, một đặc tả tốt cần cho biết cả ý nghĩa của dữ liệu lẫn quy mô của dữ liệu. Nếu chưa xác định rõ đầu vào hợp lệ và kích thước của nó, ta khó có thể kết luận thuật toán giải đúng bài toán nào hoặc so sánh chi phí của các cách giải.

## 1. Đặc tả mô tả điều gì?

Có thể xem một thuật toán như một quy trình nhận đầu vào và tạo ra đầu ra. Đặc tả xác định mối quan hệ mà đầu ra phải thỏa mãn đối với đầu vào. Nó trả lời ba câu hỏi:

- **Đầu vào là gì?** Dữ liệu gồm những tham số nào, có kiểu và cấu trúc ra sao?
- **Đầu vào nào hợp lệ?** Các tham số phải thỏa mãn giới hạn hoặc quan hệ nào trước khi thuật toán được áp dụng?
- **Đầu ra cần thỏa mãn điều gì?** Kết quả có kiểu gì và phải liên hệ với đầu vào như thế nào?

Ví dụ, yêu cầu “tìm kiếm một số trong mảng” chưa phải là đặc tả đầy đủ. Ta cần biết mảng có được sắp xếp hay không, có thể rỗng không, kết quả trả về là giá trị hay vị trí, và khi có nhiều phần tử bằng giá trị cần tìm thì vị trí nào được chọn.

Đặc tả tập trung vào yêu cầu của bài toán, độc lập với cách cài đặt. Cùng một đặc tả có thể được đáp ứng bằng nhiều thuật toán khác nhau. Chẳng hạn, tìm kiếm trong mảng có thể dùng tìm kiếm tuyến tính hoặc tìm kiếm nhị phân nếu mảng đã được sắp xếp. Đặc tả cho phép ta đánh giá các cách giải trên cùng một tiêu chuẩn.

## 2. Đặc tả đầu vào

Đặc tả đầu vào liệt kê dữ liệu mà thuật toán được phép nhận và ý nghĩa của từng thành phần. Với mỗi tham số, nên nêu rõ các khía cạnh sau:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Tên và ý nghĩa | Tham số biểu diễn thông tin gì? | `A` là dãy số cần xử lý |
| Kiểu dữ liệu | Giá trị thuộc kiểu nào? | Số nguyên, số thực, chuỗi, đồ thị |
| Cấu trúc | Dữ liệu có dạng nào? | Mảng một chiều, ma trận, danh sách cạnh |
| Kích thước | Dữ liệu có bao nhiêu phần tử hoặc thành phần? | `n = len(A)` |
| Giới hạn | Giá trị nhỏ nhất, lớn nhất là bao nhiêu? | `0 ≤ n ≤ 10^6` |
| Ý nghĩa và quan hệ | Các phần tử có ràng buộc gì? | Mảng tăng không giảm, trọng số không âm |
| Quy ước | Đánh chỉ số, đơn vị hoặc cách biểu diễn ra sao? | Chỉ số bắt đầu từ `0`, khoảng thời gian tính bằng giây |

Các điều kiện về cấu trúc và quan hệ thường quan trọng không kém kiểu dữ liệu. Hai đầu vào cùng có kiểu “mảng số nguyên” có thể đòi hỏi những thuật toán rất khác nhau nếu một mảng đã được sắp xếp còn mảng kia không có thứ tự.

### 2.1. Miền đầu vào và tiền điều kiện

Gọi `x` là toàn bộ đầu vào. **Miền đầu vào hợp lệ** là tập hợp các giá trị mà bài toán cho phép thuật toán xử lý. Ta có thể mô tả miền này bằng một vị từ `P(x)`, gọi là **tiền điều kiện** (*precondition*):

\[
P(x) = \text{“đầu vào }x\text{ thỏa mãn mọi điều kiện hợp lệ”}.
\]

Khi `P(x)` đúng, đầu vào thuộc miền hợp lệ. Khi `P(x)` sai, đầu vào nằm ngoài phạm vi mà đặc tả cam kết thuật toán phải giải quyết, trừ khi đặc tả có quy định riêng về cách xử lý trường hợp không hợp lệ.

Ví dụ, với bài toán tính căn bậc hai thực trong miền số thực, tiền điều kiện có thể là `x ≥ 0`. Với bài toán tìm kiếm nhị phân, tiền điều kiện cần yêu cầu dãy đầu vào đã được sắp xếp theo thứ tự mà thuật toán sử dụng.

Tiền điều kiện nên được viết thành những mệnh đề có thể kiểm tra hoặc chứng minh. Cụm từ “mảng có kích thước hợp lý” không xác định được miền hợp lệ. Có thể thay bằng `0 ≤ n ≤ 10^6` nếu đó là giới hạn của bài toán.

### 2.2. Điều kiện hợp lệ khác với kiểm tra dữ liệu

Điều kiện hợp lệ là một phần của định nghĩa bài toán. Việc cài đặt có kiểm tra điều kiện đó lúc chạy hay không là quyết định triển khai.

Ví dụ, nếu đặc tả tìm kiếm nhị phân yêu cầu mảng đã sắp xếp, một lời gọi với mảng chưa sắp xếp là đầu vào không hợp lệ. Một chương trình có thể kiểm tra thứ tự của mảng rồi báo lỗi, nhưng phép kiểm tra này tốn thời gian tuyến tính. Một chương trình khác có thể giả định người gọi đã bảo đảm điều kiện. Cả hai cách triển khai đều cần được đánh giá dựa trên cùng đặc tả và quy ước xử lý lỗi đã công bố.

Không nên âm thầm coi đầu vào sai là đầu vào hợp lệ. Nếu thuật toán phải hỗ trợ cả dữ liệu không hợp lệ, đặc tả cần bổ sung hành vi tương ứng, chẳng hạn trả về mã lỗi, phát sinh ngoại lệ hoặc từ chối yêu cầu.

## 3. Đặc tả đầu ra

Đặc tả đầu ra xác định hình thức và ý nghĩa của kết quả. Một mô tả đầy đủ thường nêu:

- Kiểu dữ liệu và cấu trúc của kết quả.
- Quan hệ mà kết quả phải thỏa mãn với đầu vào.
- Kết quả khi bài toán có nhiều lời giải hợp lệ.
- Kết quả khi không tồn tại lời giải.
- Các tác động phụ nếu thuật toán thay đổi dữ liệu đầu vào hoặc trạng thái bên ngoài.

Điều kiện đầu ra thường được biểu diễn bằng **hậu điều kiện** (*postcondition*) `Q(x, y)`, trong đó `x` là đầu vào và `y` là kết quả:

\[
Q(x,y) = \text{“kết quả }y\text{ đáp ứng yêu cầu của bài toán đối với }x\text{”}.
\]

Ví dụ, với bài toán tìm giá trị lớn nhất trong mảng không rỗng, chỉ nói “trả về số lớn nhất” có thể hiểu được, nhưng có thể viết chính xác hơn: `y` phải là một phần tử của mảng và không có phần tử nào lớn hơn `y`.

Đầu ra không nhất thiết là một giá trị duy nhất. Bài toán sắp xếp có thể chấp nhận bất kỳ hoán vị nào của đầu vào mà các phần tử được xếp theo thứ tự không giảm. Bài toán tìm kiếm có thể chấp nhận một trong nhiều vị trí nếu giá trị xuất hiện nhiều lần. Khi yêu cầu một kết quả cụ thể, chẳng hạn vị trí xuất hiện đầu tiên, đặc tả phải nói rõ điều đó.

Với thuật toán sửa đổi trực tiếp dữ liệu, đầu ra có thể là trạng thái sau khi thực hiện thay vì một giá trị trả về. Khi ấy, hậu điều kiện cần mô tả trạng thái mới và những thuộc tính phải được bảo toàn, ví dụ mảng đã được sắp xếp và vẫn chứa đúng các phần tử ban đầu.

## 4. Hợp đồng tiền điều kiện và hậu điều kiện

Một đặc tả có thể được viết thành hợp đồng gồm tiền điều kiện và hậu điều kiện:

\[
\{P(x)\}\quad A\quad\{Q(x,y)\}
\]

Trong đó:

- `P(x)` mô tả điều kiện phải đúng trước khi chạy thuật toán `A`.
- `A` là thuật toán hoặc chương trình được xem xét.
- `Q(x, y)` mô tả điều kiện phải đúng đối với đầu ra sau khi thuật toán hoàn tất.

Về tính đúng đắn, yêu cầu cốt lõi là: với mọi đầu vào hợp lệ, nếu thuật toán kết thúc thì đầu ra phải thỏa mãn hậu điều kiện.

\[
\forall x,\quad P(x) \Rightarrow Q(x,A(x)).
\]

Biểu thức này thể hiện tính đúng đắn từng phần (*partial correctness*): thuật toán không tạo ra kết quả sai khi nó kết thúc trên đầu vào hợp lệ. Để có tính đúng đắn toàn phần (*total correctness*), ta còn phải chứng minh thuật toán luôn kết thúc với mọi đầu vào hợp lệ.

Phân biệt hai yêu cầu này rất quan trọng. Một thuật toán có thể duy trì một kết quả trung gian luôn đúng nhưng lặp vô hạn và không bao giờ trả kết quả. Khi đó, điều kiện về giá trị đầu ra có thể được bảo toàn, nhưng bài toán vẫn chưa được giải xong.

## 5. Ví dụ xây dựng đặc tả

### 5.1. Tìm giá trị lớn nhất trong mảng

**Bài toán:** Cho một mảng số nguyên, tìm giá trị lớn nhất.

**Đầu vào:** Mảng `A` gồm `n` số nguyên, với `n ≥ 1`. Ký hiệu các phần tử là `A[0], A[1], ..., A[n-1]`.

**Điều kiện hợp lệ:** Mảng phải có ít nhất một phần tử; mỗi phần tử là số nguyên nằm trong miền giá trị mà kiểu dữ liệu được chọn có thể biểu diễn.

**Đầu ra:** Số nguyên `m` là giá trị lớn nhất trong `A`.

**Hậu điều kiện:**

\[
m \in A \quad\land\quad \forall i\in\{0,\ldots,n-1\},\;m\ge A[i].
\]

Một cách diễn đạt tương đương là `m` phải xuất hiện trong mảng và lớn hơn hoặc bằng mọi phần tử khác. Điều kiện `n ≥ 1` bảo đảm luôn tồn tại giá trị lớn nhất. Nếu muốn hỗ trợ mảng rỗng, đặc tả phải quy định thêm, chẳng hạn trả về một giá trị tùy chọn hoặc báo rằng không có kết quả.

Kích thước đầu vào tự nhiên cho bài toán này là `n`, số phần tử của mảng. Khi phân tích thuật toán, ta có thể xem số phép so sánh và lượng bộ nhớ phụ thuộc vào `n`.

### 5.2. Tìm kiếm nhị phân

**Bài toán:** Cho một mảng đã sắp xếp và một giá trị đích `t`, xác định `t` có xuất hiện trong mảng hay không.

**Đầu vào:** Mảng số nguyên `A` có `n ≥ 0` phần tử và số nguyên `t`.

**Điều kiện hợp lệ:** Mảng được sắp xếp theo thứ tự không giảm:

\[
\forall i\in\{0,\ldots,n-2\},\quad A[i]\le A[i+1].
\]

**Đầu ra:** Số nguyên `r`. Nếu tìm thấy `t`, `r` là một chỉ số hợp lệ của phần tử bằng `t`; nếu không tìm thấy, `r = -1`.

**Hậu điều kiện:**

\[
r=-1 \iff \nexists i\in\{0,\ldots,n-1\}: A[i]=t,
\]

và nếu `r ≠ -1` thì:

\[
0\le r<n \quad\land\quad A[r]=t.
\]

Đặc tả này cho phép trả về bất kỳ vị trí nào chứa `t`. Nếu bài toán yêu cầu vị trí đầu tiên hoặc cuối cùng, hậu điều kiện phải được bổ sung, ví dụ vị trí đầu tiên cần thỏa mãn `r = 0` hoặc `A[r-1] ≠ t`.

Điều kiện mảng đã sắp xếp là thiết yếu đối với tìm kiếm nhị phân. Nếu bỏ điều kiện này, việc chia đôi phạm vi tìm kiếm không còn bảo đảm loại bỏ được nửa không chứa giá trị cần tìm. Với `n = 0`, mảng rỗng vẫn hợp lệ và kết quả phải là `-1`.

### 5.3. Đường đi ngắn nhất từ một đỉnh

**Bài toán:** Cho đồ thị có trọng số và một đỉnh nguồn, tìm khoảng cách ngắn nhất từ nguồn đến mọi đỉnh.

**Đầu vào:** Đồ thị `G = (V, E)`, hàm trọng số cạnh `w: E → ℝ`, và đỉnh nguồn `s`.

**Điều kiện hợp lệ:** `s ∈ V`; mọi trọng số cạnh không âm, tức `w(e) ≥ 0` với mọi `e ∈ E`. Đặc tả cũng cần nói rõ đồ thị là có hướng hay vô hướng và cách biểu diễn các cạnh.

**Đầu ra:** Hàm khoảng cách `d` trên các đỉnh. Với mỗi `v ∈ V`, `d[v]` là độ dài đường đi ngắn nhất từ `s` đến `v`; nếu không có đường đi, `d[v] = ∞`.

**Hậu điều kiện:** `d[s] = 0`; với mỗi đỉnh có thể đi tới từ `s`, `d[v]` bằng tổng trọng số nhỏ nhất của một đường đi từ `s` đến `v`; các đỉnh không thể đi tới có khoảng cách vô hạn.

Điều kiện trọng số không âm là một phần của đặc tả nếu ta chọn thuật toán Dijkstra. Nếu cho phép cạnh có trọng số âm, phải chọn thuật toán phù hợp và quy định thêm cách xử lý chu trình âm. Ví dụ này cho thấy miền đầu vào ảnh hưởng trực tiếp đến những thuật toán có thể dùng để giải bài toán.

## 6. Đặc tả giúp phân tích độ phức tạp như thế nào?

Phân tích thuật toán cần một thước đo kích thước đầu vào. Đặc tả đầu vào cho biết nên đo đại lượng nào và các ràng buộc nào được phép dùng trong lập luận.

| Loại đầu vào | Thước đo thường dùng | Ví dụ |
|---|---|---|
| Mảng hoặc chuỗi | `n`: số phần tử hoặc ký tự | Tìm kiếm, sắp xếp |
| Đồ thị | `V`: số đỉnh, `E`: số cạnh | Duyệt đồ thị, đường đi ngắn nhất |
| Ma trận | `r`, `c`: số hàng và số cột | Nhân ma trận, tìm phần tử |
| Số nguyên lớn | `b`: số bit cần để biểu diễn | Số học chính xác, thuật toán trên số lớn |
| Dữ liệu ngoài bộ nhớ | Số khối hoặc lần truyền dữ liệu | Sắp xếp ngoài, xử lý tệp lớn |

Không phải lúc nào giá trị số cũng là thước đo kích thước phù hợp. Với một số nguyên dương `N`, độ dài biểu diễn nhị phân của nó xấp xỉ `⌊log₂ N⌋ + 1` bit. Vì vậy, thuật toán chạy theo giá trị `N` có thể có thời gian đa thức theo `N` nhưng tăng theo hàm mũ theo số bit đầu vào. Khi phân tích thuật toán trên số lớn, cần phân biệt giá trị số với độ dài biểu diễn của số.

Một cách hình thức, nếu `|x|` biểu diễn kích thước đầu vào, thời gian chạy trong trường hợp xấu nhất ở kích thước `n` có thể được mô tả bởi:

\[
T_A(n)=\max_{\substack{x\text{ hợp lệ}\\|x|=n}} T_A(x).
\]

Tập đầu vào hợp lệ trong phép lấy cực đại phải tuân theo tiền điều kiện. Ví dụ, khi phân tích tìm kiếm nhị phân, ta chỉ xét các mảng đã sắp xếp. Đặc tả càng rõ thì biến kích thước và phạm vi phân tích càng ít mơ hồ.

Đặc tả cũng có thể giới hạn miền giá trị hoặc cấu trúc đầu vào để ảnh hưởng đến chi phí. Chẳng hạn, nếu các khóa là số nguyên nằm trong một khoảng nhỏ đã biết, một số thuật toán sắp xếp không dựa hoàn toàn vào so sánh có thể phù hợp. Nếu dữ liệu nằm trên đĩa, số lần đọc và ghi khối có thể quan trọng hơn số phép toán trong bộ nhớ. Những lựa chọn này cần xuất phát từ đặc điểm đầu vào đã được nêu trong đặc tả.

## 7. Những điểm thường bị bỏ sót

Khi viết đặc tả, hãy chú ý các trường hợp sau:

1. **Đầu vào rỗng:** Mảng, chuỗi, tập đỉnh hoặc danh sách có được phép rỗng không? Nếu được, đầu ra là gì?
2. **Giới hạn biên:** Giá trị bằng `0`, giá trị âm, giá trị lớn nhất hoặc nhỏ nhất có hợp lệ không?
3. **Phần tử trùng lặp:** Có cho phép trùng không? Nếu có nhiều kết quả, thuật toán được trả về kết quả bất kỳ hay phải chọn theo quy tắc?
4. **Thứ tự dữ liệu:** Dữ liệu đã sắp xếp tăng, giảm hay không có thứ tự? Có bảo đảm tính duy nhất không?
5. **Chỉ số và khoảng:** Chỉ số bắt đầu từ `0` hay `1`? Khoảng được hiểu là đóng hay nửa mở?
6. **Tràn số và độ chính xác:** Kết quả có thể vượt miền biểu diễn của kiểu số không? Phép tính số thực cần độ chính xác nào?
7. **Trường hợp không có lời giải:** Trả về `-1`, giá trị tùy chọn, danh sách rỗng hay báo lỗi?
8. **Tác động phụ:** Thuật toán có được phép sửa đổi đầu vào, ghi tệp hoặc thay đổi trạng thái dùng chung không?
9. **Đơn vị và quy ước:** Giá trị thời gian tính bằng giây hay mili giây? Đồ thị có hướng hay vô hướng? Trọng số có thể âm không?

Các trường hợp này không phải lúc nào cũng cần được liệt kê riêng nếu chúng đã được bao hàm rõ trong điều kiện tổng quát. Tuy nhiên, người viết đặc tả phải bảo đảm người triển khai và người kiểm tra hiểu chúng theo cùng một cách.

## 8. Quy trình viết và kiểm tra đặc tả

Có thể dùng quy trình sau khi nhận một đề bài bằng ngôn ngữ tự nhiên:

1. **Xác định mục tiêu:** Viết một câu mô tả chính xác thông tin cần tìm, tính toán hoặc biến đổi.
2. **Liệt kê đầu vào:** Ghi tên, ý nghĩa, kiểu, cấu trúc và kích thước của từng tham số.
3. **Xác định miền hợp lệ:** Viết rõ giới hạn và quan hệ giữa các thành phần bằng điều kiện có thể kiểm tra.
4. **Mô tả đầu ra:** Nêu kiểu kết quả, định dạng và thuộc tính mà kết quả phải thỏa mãn.
5. **Quy định trường hợp biên:** Làm rõ đầu vào rỗng, trùng lặp, không có lời giải và dữ liệu ngoài giới hạn.
6. **Chọn thước đo kích thước:** Xác định `n`, `V`, `E`, độ dài bit hoặc số khối I/O phù hợp với loại dữ liệu.
7. **Đọc lại như người triển khai:** Kiểm tra xem có thể viết một chương trình đáp ứng đặc tả mà không phải tự đoán quy ước nào không.

Một đặc tả đạt yêu cầu khi người thiết kế thuật toán, người cài đặt và người kiểm thử đều có thể xác định cùng một miền đầu vào và cùng một tiêu chuẩn để đánh giá đầu ra. Những cụm từ mơ hồ như “nhanh nhất”, “hợp lý”, “gần đúng” hoặc “kết quả phù hợp” cần được thay bằng điều kiện cụ thể, hoặc được định nghĩa rõ nếu chúng là yêu cầu có chủ đích.

## 9. Kết luận

Đặc tả đầu vào xác định dữ liệu và miền hợp lệ; đặc tả đầu ra xác định kết quả cần đạt; tiền điều kiện và hậu điều kiện kết nối hai phần đó thành một hợp đồng có thể kiểm tra. Hợp đồng này là nền tảng để chứng minh tính đúng đắn và xác định đúng tập trường hợp cần phân tích.

Khi đánh giá thời gian, bộ nhớ, chi phí I/O hoặc hiệu năng thực nghiệm, hãy luôn quay lại đặc tả để biết kích thước đầu vào được đo như thế nào và những ràng buộc nào được phép giả định. Một thuật toán chỉ có thể được đánh giá chính xác khi bài toán mà nó cần giải đã được mô tả chính xác.
