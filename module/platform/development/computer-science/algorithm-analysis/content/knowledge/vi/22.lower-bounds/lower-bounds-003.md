# Cận đọc dữ liệu và cận ghi kết quả

Một thuật toán thường phải đọc dữ liệu đầu vào trước khi tính toán và ghi kết quả ra một vùng lưu trữ hoặc luồng đầu ra. Nếu kết quả phụ thuộc vào mọi phần tử đầu vào, thuật toán không thể bỏ qua tùy ý một phần tử mà vẫn bảo đảm đúng với mọi đầu vào hợp lệ. Tương tự, nếu phải xuất ra một kết quả tường minh gồm `m` phần tử, ít nhất `m` phần tử đó phải được ghi hoặc truyền ra ngoài.

Những quan sát này tạo ra các cận dưới đơn giản nhưng quan trọng: cận đọc dữ liệu và cận ghi kết quả. Chúng thường cho `Ω(n)` thao tác đọc khi có `n` phần tử đầu vào đều có thể ảnh hưởng đến kết quả, và `Ω(m)` thao tác ghi khi đầu ra tường minh có `m` phần tử. Trong mô hình I/O ngoài bộ nhớ, nếu mỗi khối chứa `B` phần tử, các cận tương ứng thường là `Ω(n/B)` lần đọc khối và `Ω(m/B)` lần ghi khối.

Bài học này giải thích khi nào các cận đó đúng, chứng minh bằng lập luận đối thủ và các đầu vào không thể phân biệt, đồng thời phân biệt số phần tử được đọc/ghi với thời gian CPU. Ta cũng xem xét các ngoại lệ như tìm kiếm trên mảng đã sắp xếp, đầu ra nén, xử lý tại chỗ và mô hình bộ nhớ ngoài.

## 1. Mô hình đầu vào và đầu ra

Giả sử thuật toán nhận một đầu vào `x` gồm `n` phần tử:

\[
x=(x_1,x_2,\ldots,x_n).
\]

Thuật toán phải tạo ra một kết quả `y` gồm `m` phần tử:

\[
y=(y_1,y_2,\ldots,y_m).
\]

Trong mô hình truy cập mảng, một lần đọc một ô đầu vào hoặc một lần ghi một ô đầu ra được xem là một thao tác cơ bản. Ta phân biệt:

- `R(n)`: số lần đọc phần tử đầu vào.
- `W(m)`: số lần ghi phần tử đầu ra.
- `C(n)`: số thao tác tính toán như so sánh, cộng hoặc cập nhật.
- `T(n)`: tổng thời gian theo mô hình đang xét.

Một mô hình đơn giản có thể viết:

\[
T(n)=\Theta(R(n)+W(m)+C(n)),
\]

nếu mỗi thao tác đọc, ghi và tính toán có chi phí hằng số và các chi phí được cộng tuần tự. Trong thực tế, truy cập bộ nhớ, truyền dữ liệu và tính toán có thể có chi phí khác nhau; khi đó cần dùng mô hình chi tiết hơn.

Điểm cốt lõi của cận đọc/ghi là xác định lượng dữ liệu mà bài toán bắt buộc phải quan sát hoặc xuất ra, bất kể thuật toán tổ chức các phép tính bên trong ra sao.

## 2. Cận đọc dữ liệu: khi mọi phần tử đều có thể ảnh hưởng

Giả sử đầu ra có thể thay đổi nếu thay đổi bất kỳ phần tử đầu vào nào. Khi đó, trong worst-case, thuật toán phải kiểm tra mọi phần tử.

Ví dụ, tính tổng:

\[
S=\sum_{i=1}^{n}x_i.
\]

Nếu thuật toán không đọc một phần tử `x_j`, ta có thể thay `x_j` bằng một giá trị khác mà mọi dữ liệu thuật toán đã đọc vẫn giữ nguyên, nhưng tổng đúng sẽ thay đổi. Thuật toán không thể phân biệt hai đầu vào đó, nên không thể trả lời đúng cho cả hai.

Do đó:

\[
\boxed{R(n)=\Omega(n)}.
\]

Đây là cận dưới cho số lần đọc phần tử đầu vào. Nó không phụ thuộc vào việc phép cộng có được thực hiện song song hay không; thuật toán vẫn phải thu thập thông tin về tất cả `n` giá trị nếu không có thông tin tóm tắt từ trước.

### 2.1. Chứng minh bằng hai đầu vào không thể phân biệt

Giả sử có một thuật toán đọc ít hơn `n` phần tử trên một đầu vào nào đó. Khi đó tồn tại ít nhất một vị trí `j` chưa được đọc.

Xây dựng hai đầu vào:

\[
x=(x_1,\ldots,x_j,\ldots,x_n),
\]

\[
x'=(x_1,\ldots,x'_j,\ldots,x_n),\qquad x'_j\ne x_j.
\]

Hai đầu vào giống nhau ở mọi vị trí đã được thuật toán đọc. Vì thuật toán không đọc vị trí `j`, toàn bộ quan sát của nó trên `x` và `x'` giống nhau; do đó nó phải đưa ra cùng kết quả.

Nhưng với bài toán tổng, hai kết quả đúng khác nhau:

\[
\sum_i x_i\ne\sum_i x'_i.
\]

Thuật toán sẽ sai trên ít nhất một đầu vào. Mâu thuẫn với giả định thuật toán đúng cho mọi đầu vào hợp lệ. Vì vậy, nó phải đọc mọi phần tử trong worst-case.

## 3. Cận đọc trong các bài toán cụ thể

### 3.1. Tìm phần tử lớn nhất

Cho mảng `A[1..n]`, cần tìm giá trị lớn nhất:

\[
M=\max_{1\le i\le n}A[i].
\]

Nếu bỏ qua một vị trí `j`, đối thủ có thể đặt một giá trị rất lớn tại `A[j]` mà không làm thay đổi những giá trị đã được quan sát. Thuật toán không thể biết `A[j]` có phải cực đại hay không.

Vì thế, phải đọc cả `n` phần tử:

\[
R(n)=\Omega(n).
\]

Thuật toán quét tuyến tính đọc mỗi phần tử một lần, nên đạt cận đọc `Θ(n)`. Nếu chỉ xét số phép so sánh giữa các khóa, còn có cận dưới `n-1` phép so sánh để tìm cực đại; đó là một cận khác, dù cùng bậc tuyến tính.

### 3.2. Tính tổng hoặc trung bình

Tổng và trung bình đều phụ thuộc vào mọi giá trị đầu vào. Nếu một phần tử không được đọc, đối thủ có thể thay đổi phần tử đó để thay đổi kết quả.

Do đó, cả hai bài toán đều có cận đọc `Ω(n)`. Thuật toán tính tổng bằng một lượt quét đạt `Θ(n)` thời gian trong mô hình RAM.

### 3.3. Kiểm tra mọi phần tử thỏa một điều kiện

Xét bài toán kiểm tra:

\[
\forall i\in\{1,\ldots,n\},\quad A[i]\ge0.
\]

Nếu thuật toán chưa đọc một vị trí, đối thủ có thể đặt giá trị âm tại vị trí đó trong khi giữ nguyên mọi phần tử đã đọc. Để kết luận “tất cả đều không âm” trong worst-case, thuật toán phải đọc đủ `n` phần tử.

Nếu tìm thấy một phần tử âm sớm, thuật toán có thể dừng ngay. Vì vậy best-case có thể là `Θ(1)`, nhưng worst-case vẫn là `Θ(n)`.

### 3.4. Tìm kiếm trong mảng chưa sắp xếp

Nếu khóa cần tìm không tồn tại, thuật toán phải kiểm tra toàn bộ mảng để chứng minh không có phần tử nào bằng khóa đó. Nếu chỉ bỏ qua một vị trí, đối thủ có thể đặt khóa cần tìm tại vị trí chưa đọc.

Vì vậy, tìm kiếm tuyến tính trong mảng chưa sắp xếp có cận đọc worst-case `Ω(n)`, và thuật toán quét tuần tự đạt `Θ(n)`.

## 4. Cận đọc không phải lúc nào cũng là `Ω(n)`

Điều kiện “mọi phần tử đều có thể ảnh hưởng đến kết quả” rất quan trọng. Có những bài toán cho phép bỏ qua nhiều phần tử nhờ cấu trúc đầu vào hoặc thông tin đã có.

### 4.1. Tìm kiếm nhị phân trên mảng đã sắp xếp

Nếu đầu vào đã được bảo đảm sắp xếp, ta có thể dùng tìm kiếm nhị phân. Mỗi lần đọc phần tử giữa, thuật toán loại bỏ khoảng một nửa miền tìm kiếm.

Số lần đọc là:

\[
R(n)=O(\log n).
\]

Với mô hình tìm kiếm khóa trong mảng đã sắp xếp bằng truy cập ngẫu nhiên, cận dưới worst-case là `Ω(log n)` phép kiểm tra/đọc vị trí trong mô hình so sánh phù hợp. Vì vậy tìm kiếm nhị phân đạt `Θ(log n)`.

Không có mâu thuẫn với cận `Ω(n)` của tìm kiếm tuyến tính: giả định đầu vào đã sắp xếp cung cấp thông tin cấu trúc bổ sung, cho phép suy ra nhiều vị trí mà không cần đọc chúng.

### 4.2. Đầu vào có bản tóm tắt đáng tin cậy

Nếu đầu vào đi kèm một chỉ mục, tổng tiền tính trước, cây tìm kiếm hoặc cấu trúc dữ liệu đã xây dựng, thuật toán có thể dùng thông tin đó thay vì đọc mọi phần tử gốc. Chi phí xây dựng và cập nhật bản tóm tắt phải được tính ở giai đoạn khác.

Ví dụ, một bảng băm có thể hỗ trợ tra cứu kỳ vọng `O(1)` sau khi đã được xây dựng. Điều đó không chứng minh rằng xây dựng bảng từ `n` phần tử đầu vào không cần đọc chúng; giai đoạn xây dựng vẫn phải xử lý dữ liệu cần lưu.

### 4.3. Bài toán chỉ phụ thuộc một phần đầu vào

Nếu đầu ra được định nghĩa chỉ dựa trên một tiền tố, một mẫu hoặc một tập con phần tử đã chỉ định, thuật toán có thể không cần đọc phần còn lại. Cận đọc phải xuất phát từ đặc tả bài toán, không thể áp dụng `Ω(n)` một cách máy móc cho mọi đầu vào có `n` phần tử.

## 5. Cận ghi kết quả theo kích thước đầu ra

Giả sử thuật toán phải xuất ra một dãy tường minh gồm `m` phần tử:

\[
y=(y_1,y_2,\ldots,y_m).
\]

Nếu mỗi phần tử đầu ra cần được ghi hoặc truyền ra ngoài ít nhất một lần, số lần ghi tối thiểu là:

\[
\boxed{W(m)=\Omega(m)}.
\]

Đây là cận theo kích thước đầu ra. Nó đúng ngay cả khi tính toán để xác định các phần tử rất rẻ: thuật toán vẫn phải phát ra `m` phần tử tường minh.

Ví dụ:

- Sao chép một mảng `n` phần tử sang mảng khác cần `Ω(n)` lần ghi.
- In `m` bản ghi ra tệp cần ít nhất `Ω(m)` thao tác ghi bản ghi, nếu mỗi bản ghi được xuất như một đơn vị.
- Sinh một dãy kết quả có `m` số cần ít nhất `Ω(m)` lần xuất số trong mô hình đầu ra tường minh.

Nếu kích thước đầu ra là `m(n)`, cận ghi được viết `Ω(m(n))`, không nhất thiết là `Ω(n)`.

## 6. Chứng minh cận ghi bằng kích thước đầu ra

Giả sử đầu ra yêu cầu `m` vị trí hoặc bản ghi riêng biệt. Nếu thuật toán chỉ ghi ít hơn `m` đơn vị đầu ra, sẽ có ít nhất một đơn vị không được phát ra.

Trong mô hình mà người nhận chỉ quan sát những gì thuật toán ghi, kết quả tường minh chưa đầy đủ. Người nhận không thể khôi phục vị trí bị thiếu nếu đặc tả không cho phép suy ra nó từ một quy tắc nén hoặc biểu diễn ngầm.

Vì vậy, khi yêu cầu đầu ra là dãy tường minh, mọi thuật toán đúng cần ít nhất `m` thao tác xuất phần tử:

\[
W(m)\ge m
\]

theo đơn vị một phần tử mỗi lần ghi, và do đó `W(m)=Ω(m)`.

Nếu một thao tác ghi có thể xuất nhiều phần tử cùng lúc, số lần gọi hàm ghi có thể ít hơn `m`; khi đó phải đo lượng dữ liệu hoặc số từ được ghi, không nên đồng nhất số lần gọi API với số phần tử đầu ra.

## 7. Ví dụ: sao chép và biến đổi một dãy

Cho đầu vào `A` có `n` phần tử và yêu cầu tạo đầu ra:

\[
B[i]=f(A[i]),\qquad 1\le i\le n.
\]

Nếu mỗi `B[i]` cần được xuất tường minh:

- Mỗi `A[i]` có thể ảnh hưởng đến `B[i]`, nên cần `Ω(n)` lần đọc trong worst-case.
- Có `n` giá trị đầu ra, nên cần `Ω(n)` lần ghi.

Một thuật toán quét tuần tự:

```text
TRANSFORM(A, n):
    for i = 1 to n:
        x = read A[i]
        write f(x) to output[i]
```

thực hiện `n` lần đọc và `n` lần ghi. Nếu `f` có chi phí `Θ(1)` mỗi phần tử, tổng thời gian là `Θ(n)`, khớp với hai cận tuyến tính.

## 8. Kết hợp cận đọc và cận ghi

Nếu một bài toán bắt buộc đọc `n` phần tử đầu vào và xuất `m` phần tử đầu ra tường minh, ta có:

\[
R(n)=\Omega(n),\qquad W(m)=\Omega(m).
\]

Trong mô hình RAM tuần tự, nếu mỗi thao tác đọc và ghi có chi phí hằng số, tổng số thao tác I/O bị chặn dưới bởi:

\[
\boxed{R(n)+W(m)=\Omega(n+m)}.
\]

Vì thế tổng thời gian cũng có cận dưới `Ω(n+m)` nếu mỗi thao tác I/O phải được thực hiện tuần tự với chi phí hằng số dương. Cận này có thể chưa phải cận mạnh nhất: các phép so sánh hoặc tính toán khác có thể tạo ra cận lớn hơn.

Ví dụ, sắp xếp `n` phần tử và xuất toàn bộ dãy đã sắp xếp cần ít nhất `Ω(n)` lần đọc và `Ω(n)` lần ghi, nên có cận I/O tuyến tính. Trong mô hình comparison sort, còn có cận dưới `Ω(n log n)` phép so sánh; cận đọc/ghi không thay thế cận so sánh.

## 9. Cận dưới trong mô hình bộ nhớ ngoài

Khi dữ liệu lớn hơn bộ nhớ chính, việc đọc và ghi được tính theo khối (*block*). Giả sử:

- Mỗi khối chứa `B` phần tử hoặc từ.
- Đầu vào có `n` phần tử.
- Đầu ra tường minh có `m` phần tử.

Nếu phải đọc toàn bộ đầu vào, cần ít nhất:

\[
\left\lceil\frac nB\right\rceil
\]

lần đọc khối. Nếu phải ghi toàn bộ đầu ra, cần ít nhất:

\[
\left\lceil\frac mB\right\rceil
\]

lần ghi khối.

Vì vậy, số lần chuyển khối I/O có cận dưới:

\[
\boxed{\Omega\left(\frac nB+\frac mB\right)}.
\]

Biểu thức tiệm cận bỏ qua phần làm tròn và các trường hợp kích thước nhỏ. Cận này chỉ tính lượng dữ liệu bắt buộc phải truyền; thuật toán có thể cần thêm I/O để phân hoạch, sắp xếp hoặc truy cập dữ liệu nhiều lượt.

### 9.1. Phân biệt số phần tử và số khối

Nếu một lần đọc khối đưa `B` phần tử vào bộ nhớ, không nên kết luận cần `n` lần I/O chỉ vì có `n` phần tử. Cận trong mô hình khối là `Ω(n/B)` lần đọc khối.

Ngược lại, nếu bài toán yêu cầu phát ra `m` phần tử nhưng mỗi lần ghi chỉ nhận một phần tử, số lần gọi ghi có thể là `m`; nếu bộ đệm gom `B` phần tử mỗi lần, số lần ghi khối là khoảng `m/B`.

### 9.2. Cận đọc/ghi chỉ là một phần của cận I/O

Với bài toán sắp xếp ngoài bộ nhớ, thuật toán có thể phải đọc và ghi dữ liệu qua nhiều lượt để trộn các run. Cận đọc/ghi cơ bản `Ω(n/B)` là đúng nhưng không đủ mạnh để mô tả chi phí sắp xếp. Một cận I/O mạnh hơn phải tính cả nhu cầu tổ chức lại thứ tự dữ liệu và dung lượng bộ nhớ chính.

## 10. Phân biệt cận đọc/ghi với cận so sánh

Các cận dưới đo những tài nguyên khác nhau:

| Loại cận | Đếm gì? | Ví dụ |
|---|---|---|
| Cận đọc | Số phần tử hoặc khối đầu vào phải quan sát | Tính tổng cần đọc `n` giá trị |
| Cận ghi | Số phần tử hoặc khối đầu ra phải xuất | In dãy `m` phần tử cần ghi `m` phần tử |
| Cận so sánh | Số lần so sánh giữa các khóa | Comparison sorting cần `Ω(n log n)` so sánh |
| Cận tính toán | Số phép toán số học hoặc thao tác RAM | Một số bài toán cần nhiều phép toán ngoài đọc/ghi |

Một thuật toán có thể đạt cận đọc và ghi nhưng vẫn còn xa tối ưu vì phải thực hiện nhiều phép tính. Ngược lại, một cận so sánh mạnh hơn có thể chi phối tổng thời gian ngay cả khi số lần đọc và ghi chỉ tuyến tính.

## 11. Ví dụ: tìm cực đại và xuất giá trị

Cho `n` số nguyên phân biệt, cần tìm phần tử lớn nhất và xuất một giá trị duy nhất.

Để xác định cực đại, trong worst-case phải đọc tất cả `n` phần tử:

\[
R(n)=\Omega(n).
\]

Đầu ra chỉ có một giá trị, nên cận ghi là:

\[
W(1)=\Omega(1).
\]

Thuật toán quét mảng giữ biến `best`, so sánh từng giá trị với `best`, rồi ghi cực đại một lần. Thời gian là `Θ(n)`. Cận đọc tuyến tính chi phối.

Nếu thay yêu cầu thành xuất toàn bộ các phần tử theo thứ tự tăng dần, kích thước đầu ra là `m=n`. Khi đó cận ghi tăng lên `Ω(n)`, và bài toán sắp xếp còn có cận so sánh `Ω(n log n)` trong mô hình comparison sort.

## 12. Đầu ra nén hoặc biểu diễn ngầm

Cận `Ω(m)` giả định đầu ra phải được xuất tường minh gồm `m` đơn vị. Nếu đặc tả cho phép biểu diễn nén, số đơn vị ghi có thể nhỏ hơn.

Ví dụ, dãy:

```text
[7, 7, 7, 7, 7, 7, 7, 7]
```

có thể được biểu diễn tường minh bằng tám số, hoặc nén thành cặp `(7, 8)` nếu định dạng đầu ra cho phép biểu diễn “giá trị 7 lặp tám lần”. Khi đó kích thước biểu diễn có thể là `O(1)` thay vì `Θ(8)` đơn vị.

Tương tự, một kết quả có thể được biểu diễn bằng con trỏ tới cấu trúc đã tồn tại, một công thức hoặc một iterator. Khi dùng biểu diễn ngầm, cận ghi phải dựa trên kích thước biểu diễn thực tế và yêu cầu của người nhận.

Không được dùng lập luận “đầu ra có `m` phần tử nên cần `Ω(m)` lần ghi” nếu đặc tả cho phép nén hoặc chia sẻ dữ liệu đã có.

## 13. Đầu ra tại chỗ và số lần ghi bộ nhớ

Nếu thuật toán sắp xếp mảng tại chỗ, đầu ra nằm ngay trong vùng nhớ đầu vào. Khi đó cần phân biệt:

- Số phần tử đầu ra phải được biểu diễn.
- Số ô bộ nhớ thực sự bị ghi.
- Số lần gọi thao tác ghi.

Một đầu vào đã sắp xếp có thể được xác nhận mà không cần đổi chỗ phần tử. Do đó không thể khẳng định mọi lần chạy của mọi thuật toán in-place phải ghi `n` ô. Tuy nhiên, trong worst-case, một hoán vị bất lợi có thể buộc thuật toán phải thay đổi nhiều vị trí; cận số lần ghi cần được chứng minh theo bài toán và mô hình thao tác cụ thể.

Nếu đầu ra phải được ghi sang một tệp hoặc một vùng riêng biệt, cận `Ω(m)` phần tử đầu ra vẫn áp dụng cho việc xuất tường minh.

## 14. Cận đọc trong xử lý luồng và thuật toán một lượt

Trong mô hình luồng (*streaming*), dữ liệu đến tuần tự và thuật toán có thể chỉ giữ một lượng bộ nhớ nhỏ. Nếu kết quả phụ thuộc vào mọi phần tử, thuật toán vẫn phải quan sát tất cả `n` phần tử, nên số lần đọc là `Ω(n)`.

Streaming có thể giảm bộ nhớ xuống `O(1)` hoặc `O(polylog n)` cho một số bài toán, nhưng không tự làm mất cận đọc. Ví dụ, tính tổng có thể dùng một biến tích lũy:

```text
sum = 0
for each x in stream:
    sum = sum + x
write sum
```

Thuật toán đọc `n` giá trị, giữ một lượng trạng thái hằng số và ghi một kết quả. Nó đạt cận đọc `Θ(n)` với bộ nhớ phụ `Θ(1)`.

Nếu chỉ cần ước lượng một đại lượng và chấp nhận sai số xác suất, thuật toán lấy mẫu có thể đọc ít hơn `n` phần tử. Khi đó đặc tả đã thay đổi: kết quả là ước lượng với một bảo đảm xác suất, không phải kết quả chính xác cho mọi đầu vào.

## 15. Cận dưới và phép đo thực nghiệm

Cận đọc/ghi hữu ích khi đánh giá một thuật toán có tiến gần mức tối thiểu cần thiết hay không.

Ví dụ, nếu bài toán bắt buộc đọc `n` phần tử và ghi `n` phần tử, một thuật toán chạy `Θ(n)` đã đạt đúng bậc I/O tối thiểu trong mô hình RAM. Nếu thuật toán đọc cùng dữ liệu nhiều lần, có thể có cơ hội giảm số lượt quét.

Trong đo thực nghiệm, nên ghi riêng:

- Số phần tử đầu vào được đọc.
- Số byte hoặc khối dữ liệu đọc.
- Số phần tử/byte được ghi.
- Số lần quét dữ liệu.
- Số phép tính và so sánh.
- Thời gian CPU, thời gian chờ I/O và tổng thời gian thực tế.

Một thuật toán có số phép tính `O(n)` nhưng đọc dữ liệu nhiều lần từ đĩa có thể chậm hơn thuật toán thực hiện nhiều phép tính hơn nhưng đọc tuần tự một lần. Cận I/O giúp giải thích khác biệt này.

## 16. Quy trình chứng minh cận đọc và cận ghi

Khi cần chứng minh cận dưới cho một bài toán, hãy thực hiện:

1. Xác định chính xác đầu vào có `n` phần tử nào và đầu ra có `m` phần tử nào.
2. Xác định mỗi phần tử đầu vào có thể ảnh hưởng đến kết quả hay không.
3. Nếu muốn chứng minh cận đọc, giả sử thuật toán bỏ qua một vị trí và xây dựng hai đầu vào không thể phân biệt nhưng có kết quả khác nhau.
4. Suy ra thuật toán đúng trong worst-case phải đọc đủ các vị trí cần thiết.
5. Nếu muốn chứng minh cận ghi, xác định đầu ra có phải biểu diễn tường minh hay được phép nén/biểu diễn ngầm.
6. Đếm số đơn vị đầu ra bắt buộc phải truyền ra ngoài.
7. Nếu dùng mô hình bộ nhớ ngoài, đổi số phần tử thành số khối bằng kích thước khối `B`.
8. Tách cận đọc/ghi khỏi cận so sánh và cận tính toán.
9. Nêu rõ các giả định như đầu vào không có chỉ mục, đầu ra không nén và dữ liệu không được tóm tắt từ trước.

## 17. Những lỗi thường gặp

- **Khẳng định mọi bài toán với `n` phần tử đều cần đọc `Ω(n)`:** Chỉ đúng khi mọi phần tử có thể ảnh hưởng đến kết quả trong mô hình đã nêu.
- **Bỏ qua thông tin đầu vào đã sắp xếp hoặc chỉ mục có sẵn:** Cấu trúc bổ sung có thể cho phép đọc ít hơn.
- **Nhầm số phần tử với số lần I/O khối:** Trong mô hình khối, một lần đọc có thể mang về `B` phần tử.
- **Khẳng định đầu ra `m` phần tử luôn cần `m` lần gọi ghi:** Một lệnh ghi có thể xuất nhiều phần tử; phải xác định đơn vị đo.
- **Bỏ qua đầu ra nén hoặc biểu diễn ngầm:** Cận ghi phụ thuộc định dạng đầu ra được yêu cầu.
- **Đồng nhất kích thước đầu ra với số lần ghi trong thuật toán in-place:** Kết quả có thể nằm trong vùng nhớ đầu vào và không phải mọi ô đều cần ghi ở mọi lần chạy.
- **Cho rằng cận đọc/ghi đã chứng minh thuật toán tối ưu:** Các phép so sánh hoặc tính toán khác có thể tạo cận mạnh hơn.
- **Không phân biệt best-case và worst-case:** Tìm kiếm có thể dừng sớm khi tìm thấy khóa, nhưng trường hợp không tồn tại vẫn phải quét hết mảng chưa sắp xếp.
- **Quên chi phí xây dựng chỉ mục:** Tra cứu nhanh sau tiền xử lý không làm biến mất chi phí đọc và xây dựng ban đầu.
- **Dùng cận I/O mà không nêu kích thước khối:** Cần xác định `B` và đơn vị truyền dữ liệu.

## 18. Kết luận

Cận đọc dữ liệu cho biết lượng thông tin đầu vào tối thiểu mà thuật toán phải quan sát. Nếu mọi phần tử trong `n` phần tử đều có thể ảnh hưởng đến kết quả, lập luận hai đầu vào không thể phân biệt cho thấy thuật toán đúng trong worst-case phải đọc `Ω(n)` phần tử. Cận ghi cho biết lượng đầu ra tường minh tối thiểu phải được phát ra: với `m` phần tử, cần `Ω(m)` đơn vị ghi theo mô hình một phần tử mỗi lần.

Trong mô hình bộ nhớ ngoài với khối `B` phần tử, các cận cơ bản trở thành `Ω(n/B)` lần đọc khối và `Ω(m/B)` lần ghi khối. Các cận này phụ thuộc vào đặc tả đầu vào/đầu ra: dữ liệu có thể được bỏ qua nếu không ảnh hưởng kết quả, và đầu ra nén hoặc tại chỗ có thể thay đổi số đơn vị ghi. Khi phân tích thuật toán, hãy phát biểu rõ mô hình, đơn vị đo và giả định trước khi dùng cận đọc/ghi để đánh giá hiệu năng.
