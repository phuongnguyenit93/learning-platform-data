# Các tham số n, m, k và lý do không luôn gộp thành một biến

Khi phân tích một thuật toán, ta thường ký hiệu kích thước đầu vào bằng `n`. Ký hiệu này thuận tiện khi dữ liệu có một chiều chính, chẳng hạn một mảng gồm `n` phần tử. Nhưng nhiều bài toán có nhiều thành phần độc lập: đồ thị có số đỉnh và số cạnh; ma trận có số hàng và số cột; dữ liệu có số bản ghi và số loại giá trị; hoặc một chương trình xử lý nhiều truy vấn trên cùng một cấu trúc. Trong các trường hợp đó, dùng thêm `m`, `k` giúp mô tả đúng lượng công việc mà thuật toán phải thực hiện.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích thời gian và bộ nhớ cần gắn với quy mô thực tế của đầu vào. Một biểu thức như `O(n + m)` hoặc `O(nm + k)` cho biết chi phí thay đổi theo từng thành phần. Nếu gộp mọi kích thước thành một biến mà không nêu quan hệ giữa chúng, ta có thể che mất trường hợp dữ liệu thưa, dữ liệu lệch kích thước hoặc số truy vấn tăng độc lập.

## 1. Kích thước đầu vào không phải lúc nào cũng chỉ có một chiều

`n`, `m` và `k` là các tên biến thường dùng để biểu diễn những đại lượng kích thước khác nhau. Chúng không có ý nghĩa cố định cho mọi bài toán. Điều quan trọng là định nghĩa từng tham số ngay khi bắt đầu phân tích.

| Ký hiệu | Một số cách dùng thường gặp | Câu hỏi cần làm rõ |
|---|---|---|
| `n` | Số phần tử, số bản ghi, số đỉnh, độ dài chuỗi | Có bao nhiêu đơn vị dữ liệu chính? |
| `m` | Số cạnh, số cột, số phần tử của tập thứ hai, số phép nối | Thành phần dữ liệu thứ hai có quy mô bao nhiêu? |
| `k` | Số truy vấn, số loại/ký hiệu, số nhóm, số chiều phụ | Có bao nhiêu lựa chọn, truy vấn hoặc đơn vị bổ sung cần xử lý? |

Không nên suy ra ý nghĩa của `m` hoặc `k` chỉ từ tên biến. Trong một bài toán đồ thị, `m` thường là số cạnh; trong một bài toán ma trận, `m` có thể là số cột; trong bài toán thống kê, `k` có thể là số nhóm giá trị. Hãy định nghĩa chúng theo đặc tả và giữ nguyên ý nghĩa trong toàn bộ lập luận.

## 2. Cách viết độ phức tạp với nhiều tham số

Khi có nhiều kích thước độc lập, thời gian có thể được biểu diễn bằng hàm nhiều biến:

\[
T(n,m,k) = O(f(n,m,k)).
\]

Điều này nói rằng chi phí bị chặn tiệm cận theo biểu thức của cả ba tham số trong miền đầu vào đang xét. Ví dụ:

- `O(n + m)`: xử lý tuyến tính theo hai thành phần dữ liệu.
- `O(nm)`: mỗi đơn vị của thành phần thứ nhất có thể cần xử lý cùng mọi đơn vị của thành phần thứ hai.
- `O(n + m + k)`: thực hiện một lượng công việc tuyến tính trên từng thành phần.
- `O(k(n + m))`: thực hiện một lượt xử lý có chi phí `O(n + m)` cho mỗi truy vấn.

Biểu thức phải phản ánh cấu trúc thao tác của thuật toán. Nếu có hai vòng lặp lồng nhau, một vòng chạy `n` lượt và vòng còn lại chạy `m` lượt cho mỗi lượt ngoài, tổng số lượt là `nm`. Không thể thay `nm` bằng `n + m` chỉ vì cả hai tham số đều mô tả kích thước đầu vào.

Khi các tham số có quan hệ ràng buộc, có thể rút gọn biểu thức để mô tả một miền dữ liệu cụ thể. Nhưng quan hệ đó phải được nêu rõ, chẳng hạn `m ≤ n`, `k = O(n)` hoặc `m = Θ(n²)`. Nếu không có ràng buộc, hãy giữ các tham số riêng biệt.

## 3. Ví dụ 1: đồ thị có số đỉnh và số cạnh

Một đồ thị có `n` đỉnh và `m` cạnh. Số đỉnh mô tả số đối tượng; số cạnh mô tả số quan hệ giữa các đối tượng. Hai đại lượng này có thể tăng theo những tốc độ khác nhau.

Với danh sách kề, mỗi đỉnh có một danh sách các đỉnh kề. Duyệt BFS hoặc DFS từ một đỉnh sẽ đánh dấu và xử lý mỗi đỉnh tối đa một số lần hằng số, đồng thời xem xét các cạnh trong danh sách kề. Vì vậy, khi duyệt toàn bộ đồ thị, thời gian là:

\[
T(n,m) = O(n+m).
\]

Bộ nhớ để lưu danh sách kề cũng có bậc `O(n + m)` đối với cách biểu diễn thông thường. Ta giữ riêng `n` và `m` vì có nhiều trường hợp:

- **Đồ thị thưa:** số cạnh gần tỷ lệ với số đỉnh, chẳng hạn `m = O(n)`. Khi đó `O(n + m)` rút gọn thành `O(n)`.
- **Đồ thị dày:** số cạnh có thể tăng theo bình phương số đỉnh. Với đồ thị đơn vô hướng, `m ≤ n(n - 1)/2`; nếu `m = Θ(n²)`, chi phí duyệt là `Θ(n²)`.

Nếu chỉ viết `O(n²)`, ta có một cận đúng cho đồ thị đơn vô hướng nhưng không thể hiện rõ lợi ích của danh sách kề trên đồ thị thưa. Nếu chỉ viết `O(n)`, ta có thể đánh giá thấp chi phí khi số cạnh lớn. `O(n + m)` giữ được thông tin cần thiết trong cả hai miền.

## 4. Ví dụ 2: ma trận chữ nhật có số hàng và số cột

Cho ma trận `A` có `n` hàng và `m` cột. Nếu cần đọc hoặc xử lý mọi ô, số ô là `nm`, nên một phép duyệt đầy đủ có thời gian:

\[
T(n,m) = \Theta(nm).
\]

Ví dụ tính tổng ma trận:

```python
def matrix_sum(matrix, n, m):
    total = 0
    for i in range(n):
        for j in range(m):
            total += matrix[i][j]
    return total
```

Nếu ma trận vuông và `n = m`, ta có thể viết chi phí là `Θ(n²)`. Nhưng nếu ma trận chữ nhật có 10 hàng và một triệu cột, số ô là 10 triệu; mô hình `n²` với `n` được hiểu là số hàng sẽ hoàn toàn không mô tả đúng quy mô. Nếu đổi tên một tham số để gọi tổng số ô là `N = nm`, ta có thể viết `Θ(N)`, nhưng khi đó `N` phải được định nghĩa là số ô, không còn là số hàng hay số cột.

Ví dụ này cho thấy việc gộp tham số đôi khi hợp lý nếu ta tạo một đại lượng tổng hợp có ý nghĩa rõ ràng. Việc gộp không hợp lý nếu khiến người đọc không biết kích thước từng chiều hoặc che mất ảnh hưởng của một chiều cụ thể.

## 5. Ví dụ 3: số phần tử và số loại giá trị

Giả sử có `n` bản ghi, mỗi bản ghi thuộc một trong `k` loại. Ta muốn đếm số bản ghi của từng loại. Có thể tạo mảng đếm gồm `k` ô, khởi tạo tất cả về 0, rồi duyệt `n` bản ghi và tăng bộ đếm tương ứng.

```python
def count_categories(items, k):
    counts = [0] * k
    for category in items:
        counts[category] += 1
    return counts
```

Nếu chỉ số loại nằm trong khoảng từ `0` đến `k - 1`, việc tạo mảng đếm cần `O(k)` thời gian và bộ nhớ; duyệt các bản ghi cần `O(n)` thời gian. Tổng chi phí là:

\[
T(n,k) = O(n+k), \qquad S_{\text{aux}}(k) = O(k).
\]

Nếu `k ≤ n`, biểu thức thời gian có thể rút gọn thành `O(n)`. Nhưng nếu `k` lớn hơn nhiều so với `n`, phần khởi tạo mảng đếm và bộ nhớ dành cho các loại có thể chi phối. Ví dụ chỉ có 100 bản ghi nhưng miền loại có một tỷ giá trị thì tạo mảng một tỷ bộ đếm là lựa chọn rất tốn kém. Khi đó, cấu trúc thưa như bảng băm chỉ lưu các loại thực sự xuất hiện có thể phù hợp hơn; chi phí kỳ vọng phụ thuộc số loại phân biệt thực tế.

Điều kiện `k ≤ n` là một giả định về miền dữ liệu, không phải chân lý chung. Nếu không được bảo đảm trong đặc tả, không thể tự ý bỏ `k` khỏi biểu thức.

## 6. Ví dụ 4: kích thước dữ liệu và số truy vấn

Một hệ thống có thể xây dựng cấu trúc từ `n` bản ghi rồi trả lời `k` truy vấn. Nếu mỗi truy vấn cần quét toàn bộ `n` bản ghi, tổng thời gian là `O(kn)`. Nếu tiền xử lý tạo chỉ mục tốn `O(n)` và mỗi truy vấn sau đó tốn `O(log n)`, tổng thời gian có thể là:

\[
T(n,k) = O(n + k\log n).
\]

Hai biểu thức mô tả hai chiến lược khác nhau. Khi chỉ có một truy vấn (`k = 1`), chi phí xây dựng chỉ mục có thể không đáng so với quét trực tiếp. Khi có nhiều truy vấn, chi phí tiền xử lý có thể được phân bổ qua nhiều lần sử dụng.

Ví dụ, nếu mỗi truy vấn là tìm một khóa trong mảng đã sắp xếp, tìm kiếm nhị phân tốn `O(log n)` cho một truy vấn, nên `k` truy vấn tốn `O(k log n)`. Nếu cần sắp xếp mảng trước và nó chưa được sắp xếp, phải cộng thêm `O(n log n)` cho bước chuẩn bị. Bỏ qua `k` sẽ khiến phân tích không phản ánh tổng số yêu cầu mà hệ thống phải xử lý.

## 7. Khi nào có thể rút gọn nhiều tham số?

Có thể rút gọn biểu thức khi đặc tả hoặc cấu trúc dữ liệu cung cấp quan hệ chắc chắn giữa các tham số. Một số ví dụ:

| Quan hệ đã biết | Biểu thức ban đầu | Cách rút gọn hợp lệ |
|---|---|---|
| `m = O(n)` | `O(n + m)` | `O(n)` |
| `k = O(n)` | `O(n + k)` | `O(n)` |
| `m = Θ(n²)` | `O(n + m)` | `O(n²)` |
| `k` là hằng số độc lập với đầu vào | `O(n + k)` | `O(n)` |
| Không có quan hệ đã biết | `O(n + m + k)` | Giữ nguyên cả ba tham số |

Khi rút gọn, cần phân biệt cận trên tổng quát với cận chặt trong một miền dữ liệu. Chẳng hạn, với đồ thị đơn vô hướng, `m = O(n²)` nên `O(n + m)` cũng thuộc `O(n²)`. Tuy nhiên, `O(n + m)` cung cấp thông tin tốt hơn trên đồ thị thưa. Viết cận rộng hơn có thể đúng về mặt toán học nhưng làm mất thông tin hữu ích cho việc chọn cấu trúc dữ liệu hoặc dự đoán hiệu năng.

Không được suy ra `m = O(n)` chỉ vì một ví dụ thử nghiệm có ít cạnh. Ràng buộc phải đến từ định nghĩa bài toán, giới hạn đầu vào hoặc điều kiện được bảo đảm bởi hệ thống.

## 8. Tích, tổng và quan hệ lồng nhau giữa các tham số

Các tham số có thể xuất hiện trong biểu thức theo nhiều cách:

- **Tổng `n + m`:** hai nhóm dữ liệu được xử lý riêng, mỗi nhóm một lượt. Ví dụ duyệt đỉnh và cạnh trong danh sách kề.
- **Tích `nm`:** mỗi phần tử của nhóm thứ nhất kết hợp với mỗi phần tử của nhóm thứ hai. Ví dụ duyệt mọi ô trong ma trận `n × m`.
- **Tích với truy vấn `k(n + m)`:** mỗi truy vấn thực hiện một thao tác duyệt có chi phí tuyến tính theo hai thành phần.
- **Tổng có số hạng chuẩn bị `n log n + k log n`:** một lần sắp xếp hoặc xây dựng cấu trúc, sau đó nhiều truy vấn.

Một lỗi phổ biến là chỉ nhìn vào số vòng lặp mà không xác định giới hạn của từng vòng. Ví dụ:

```text
for i = 1 to n
    for j = 1 to m
        process(i, j)
```

Thân trong chạy `m` lần cho mỗi giá trị `i`, và vòng ngoài chạy `n` lần. Tổng số lần gọi `process` là `nm`. Nếu vòng trong chạy `k` lần thay vì `m`, chi phí là `nk`. Nếu số lượt vòng trong thay đổi theo `i`, cần cộng số lượt thực tế của từng lần ngoài thay vì nhân hai giới hạn cố định một cách máy móc.

## 9. Tham số kích thước và cách mã hóa dữ liệu

Số phần tử không phải lúc nào cũng phản ánh lượng thông tin phải xử lý. Một đầu vào gồm `n` số nguyên có thể có chi phí khác nhau tùy số bit cần biểu diễn mỗi số. Nếu mọi giá trị nằm trong một từ máy có độ dài cố định `w` bit, mô hình RAM thường xem phép cộng, so sánh hoặc truy cập một từ là thao tác thời gian hằng số.

Nếu số nguyên có độ dài tùy ý, cần đưa độ dài bit vào mô hình. Gọi `b` là số bit tối đa của một giá trị. Cộng hai số nguyên `b` bit theo thuật toán thông thường cần `O(b)` thao tác bit; nhân theo thuật toán phổ thông cần `O(b²)` thao tác bit. Khi đó, phân tích chỉ theo số lượng phần tử `n` là chưa đủ nếu `b` cũng tăng theo đầu vào.

Tương tự, với chuỗi có `n` ký tự, nếu mỗi ký tự được mã hóa bằng số byte biến thiên, kích thước tệp có thể lớn hơn `n`. Một thuật toán duyệt từng ký tự có thể là `O(n)` theo số ký tự, nhưng chi phí đọc dữ liệu còn phụ thuộc số byte và quy trình giải mã. Cần ghi rõ đang phân tích theo số phần tử, số ký tự, số byte hay số bit.

Điều này đặc biệt quan trọng khi so sánh mô hình RAM với mô hình bit. Mô hình RAM phù hợp để phân tích thuật toán trên dữ liệu có kích thước từ máy; mô hình bit cần thiết khi độ dài biểu diễn số có thể tăng đáng kể và chi phí một phép toán phụ thuộc vào độ dài đó.

## 10. Chọn bộ tham số phù hợp cho một bài toán mới

Khi bắt đầu phân tích, hãy mô tả đầu vào bằng danh sách các thành phần thay vì lập tức gán một biến `n` cho tất cả. Với mỗi tham số, hãy ghi tên đại lượng, đơn vị đo và giới hạn hoặc quan hệ đã biết. Sau đó xem từng thao tác của thuật toán phụ thuộc vào tham số nào.

Một quy trình thực hành:

1. **Liệt kê thành phần đầu vào:** số bản ghi, số cạnh, số hàng, số cột, số loại, số truy vấn hoặc độ dài bit.
2. **Định nghĩa tham số:** ghi rõ `n`, `m`, `k` đại diện cho đại lượng nào và đo bằng đơn vị gì.
3. **Ghi ràng buộc:** xác định các quan hệ như `m ≤ n²`, `k ≤ n` hoặc không có quan hệ được bảo đảm.
4. **Đếm chi phí theo từng tham số:** phân tích vòng lặp, đệ quy, truy cập dữ liệu và bước tiền xử lý.
5. **Tách thời gian và bộ nhớ:** một tham số có thể ảnh hưởng đến thời gian, bộ nhớ hoặc cả hai theo cách khác nhau.
6. **Rút gọn có điều kiện:** chỉ thay biểu thức nhiều biến bằng một biến khi đã định nghĩa biến tổng hợp hoặc chứng minh được quan hệ giữa các tham số.
7. **Kiểm tra bằng các trường hợp biên:** thử dữ liệu thưa/dày, ma trận rất rộng hoặc rất cao, miền giá trị lớn, và số truy vấn ít/nhiều.

Ví dụ, với đồ thị có `n` đỉnh, `m` cạnh và `k` truy vấn BFS độc lập, nếu mỗi truy vấn duyệt toàn bộ đồ thị thì tổng thời gian là `O(k(n + m))`. Nếu chỉ có một truy vấn, đặt `k = 1` cho kết quả `O(n + m)`. Nếu đồ thị thưa với `m = O(n)`, biểu thức tiếp tục rút gọn thành `O(kn)`. Mỗi lần rút gọn đều dựa trên một giả định được nêu rõ.

Việc giữ riêng các tham số giúp mô hình phản ánh đúng nhiều hình dạng đầu vào, làm rõ giới hạn của thuật toán và hỗ trợ chọn cấu trúc dữ liệu. Một biểu thức nhiều biến không làm phân tích phức tạp hơn một cách không cần thiết; nó giữ lại thông tin mà một biến duy nhất có thể che khuất.
