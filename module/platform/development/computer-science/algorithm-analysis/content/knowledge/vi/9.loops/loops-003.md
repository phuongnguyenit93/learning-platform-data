# Vòng lặp lồng nhau với số lần lặp độc lập

Khi một vòng lặp nằm bên trong một vòng lặp khác, số thao tác thường tăng theo tích số lần lặp của các vòng. Điều này đúng khi số lần lặp của vòng trong không phụ thuộc vào giá trị chỉ số của vòng ngoài. Ví dụ, nếu vòng ngoài chạy `n` lần và mỗi lần vòng trong đều chạy `m` lần, thân vòng trong được thực hiện `n × m` lần.

Để phân tích chính xác, cần phân biệt vòng lặp lồng nhau với các vòng lặp đặt nối tiếp nhau. Hai vòng nối tiếp có tổng số lần lặp xấp xỉ `n + m`; hai vòng lồng nhau có thể tạo ra `n × m` cặp chỉ số. Cũng cần phân biệt cận lặp độc lập với cận phụ thuộc như `j < i`, nơi số lần lặp của vòng trong thay đổi theo từng lần chạy của vòng ngoài.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thời gian và bộ nhớ bằng cách đếm thao tác theo kích thước đầu vào, phân tích vòng lặp và dùng ký pháp tiệm cận. Bài học này trình bày cách lập mô hình cho vòng lặp lồng nhau có số lần lặp độc lập, rút ra độ phức tạp theo nhiều tham số và nhận biết các điều kiện làm thay đổi kết quả.

## 1. Số lần lặp độc lập nghĩa là gì?

Trong bài này, hai vòng lặp có số lần lặp độc lập khi số lần chạy của vòng trong không phụ thuộc vào chỉ số hiện tại của vòng ngoài. Cận lặp của vòng trong có thể phụ thuộc vào kích thước đầu vào, nhưng phải giữ nguyên qua mọi lần lặp của vòng ngoài.

Ví dụ:

```python
for i in range(n):
    for j in range(m):
        process(i, j)
```

Vòng ngoài chạy `n` lần. Với mỗi giá trị `i`, vòng trong chạy đúng `m` lần vì cận `m` không thay đổi theo `i`. Do đó, mọi cặp chỉ số:

\[
(i,j)\in\{0,1,\ldots,n-1\}\times\{0,1,\ldots,m-1\}
\]

đều được duyệt đúng một lần. Số cặp là tích kích thước của hai tập:

\[
n\cdot m
\]

Ở đây, “độc lập” nói về quan hệ giữa cận lặp và chỉ số vòng ngoài, không phải giả định xác suất rằng hai biến ngẫu nhiên độc lập.

## 2. Tính tổng số lần thực hiện thân vòng lặp

Giả sử `n` và `m` là các số nguyên dương. Xét:

```python
count = 0
for i in range(n):
    for j in range(m):
        count += 1
```

Với mỗi `i`, câu lệnh `count += 1` chạy `m` lần. Có `n` giá trị của `i`, vì vậy tổng số lần chạy câu lệnh là:

\[
T_{body}(n,m)=\underbrace{m+m+\cdots+m}_{n\text{ lần}}=nm
\]

Nếu mỗi lần thực hiện thân vòng lặp tốn thời gian `Θ(1)`, phần công việc trong thân là `Θ(nm)`. Chi phí kiểm tra điều kiện và cập nhật chỉ số thêm một lượng cùng bậc hoặc nhỏ hơn. Với `n,m ≥ 1`, tổng thời gian là:

\[
T(n,m)=\Theta(nm)
\]

Nếu một tham số có thể bằng `0`, số lần thực hiện thân bằng `0`; có thể mô tả đầy đủ cả chi phí khởi tạo và kiểm tra bằng `O(1+n+nm)`. Kết luận `Θ(nm)` thường được phát biểu cho miền kích thước dương khi cả hai vòng thực sự được chạy.

### Bảng đếm theo từng lần lặp ngoài

| Chỉ số vòng ngoài `i` | Số lần chạy của vòng trong |
|---:|---:|
| 0 | `m` |
| 1 | `m` |
| 2 | `m` |
| `...` | `...` |
| `n-1` | `m` |
| **Tổng** | **`n × m`** |

Điều quan trọng là cộng số lần lặp của vòng trong qua tất cả các lần lặp ngoài. Vì mỗi lần đều có cùng số lần `m`, phép cộng trở thành phép nhân `n × m`.

## 3. Phân biệt vòng lặp lồng nhau và vòng lặp nối tiếp

Hai cấu trúc mã có thể có cùng hai cận `n` và `m`, nhưng số lần thực hiện khác nhau:

**Vòng lặp nối tiếp:**

```python
for i in range(n):
    work_a(i)

for j in range(m):
    work_b(j)
```

Tổng số lần gọi thân là `n + m`. Nếu mỗi thân có chi phí hằng số:

\[
T(n,m)=\Theta(n+m)
\]

**Vòng lặp lồng nhau:**

```python
for i in range(n):
    for j in range(m):
        work(i, j)
```

Thân trong chạy `n × m` lần, nên:

\[
T(n,m)=\Theta(nm)
\]

Ví dụ, với `n=m`, hai vòng nối tiếp có `Θ(n)` thao tác, còn hai vòng lồng nhau có `Θ(n²)` thao tác. Không thể xác định độ phức tạp chỉ bằng cách đếm số câu lệnh `for`; phải xem chúng được lồng nhau hay thực hiện tuần tự.

## 4. Ví dụ: duyệt mọi cặp phần tử của hai mảng

Cho mảng `A` có `n` phần tử và mảng `B` có `m` phần tử. Nếu cần xét mọi cặp `(A[i], B[j])`, ta có thể viết:

```python
for i in range(len(A)):
    for j in range(len(B)):
        compare(A[i], B[j])
```

Mỗi phần tử của `A` được ghép với tất cả phần tử của `B`. Số cặp cần xét là:

\[
|A|\cdot|B|=nm
\]

Nếu `compare` có chi phí hằng số, thời gian là `Θ(nm)`. Nếu so sánh xử lý chuỗi có độ dài tối đa `L`, chi phí mỗi lần so sánh có thể lên đến `O(L)`, và tổng thời gian có cận `O(nmL)`.

Ứng dụng tương tự xuất hiện khi tính khoảng cách giữa mọi điểm của hai tập, đối chiếu mọi bản ghi giữa hai bảng hoặc tạo tích Descartes của hai tập dữ liệu.

## 5. Ví dụ: duyệt từng ô của ma trận

Một ma trận có `n` hàng và `m` cột chứa `nm` ô. Duyệt tất cả ô thường dùng hai vòng lặp độc lập:

```python
for row in range(n):
    for col in range(m):
        visit(matrix[row][col])
```

Vòng trong luôn duyệt `m` cột, bất kể giá trị `row`. Tổng số ô được truy cập là `nm`, nên thời gian là `Θ(nm)` nếu mỗi lần truy cập và xử lý có chi phí hằng số.

Nếu ma trận vuông, `n=m`, ta có `Θ(n²)`. Nếu ma trận chữ nhật và `n` khác `m`, nên giữ cả hai tham số trong biểu thức `Θ(nm)` thay vì gộp thành `Θ(n²)` khi chưa có giả định về quan hệ giữa số hàng và số cột.

## 6. Mở rộng cho ba hoặc nhiều vòng lặp

Nếu có ba vòng lặp lồng nhau và mỗi cận không phụ thuộc vào chỉ số các vòng ngoài:

```python
for i in range(n):
    for j in range(m):
        for k in range(p):
            process(i, j, k)
```

Vòng trong cùng chạy `p` lần cho mỗi cặp `(i,j)`. Có `nm` cặp như vậy, nên tổng số lần thực hiện thân là:

\[
T_{body}(n,m,p)=nmp
\]

Nếu thân có chi phí hằng số, thời gian là `Θ(nmp)`. Với `q` vòng lặp lồng nhau có số lần lặp lần lượt là `n_1,n_2,\ldots,n_q`, tổng số tổ hợp chỉ số là:

\[
\prod_{r=1}^{q}n_r
\]

Ví dụ, ba vòng đều chạy `n` lần tạo `n³` bộ chỉ số. Số vòng lặp tăng thêm một tầng có thể làm bậc thời gian tăng thêm một thừa số `n` nếu các cận đều bằng `n`.

## 7. Giữ nhiều tham số kích thước khi cần

Không phải lúc nào các cận lặp cũng bằng nhau hoặc được xác định bởi một tham số. Nếu một thuật toán xử lý `n` khách hàng và `m` sản phẩm, số cặp khách hàng-sản phẩm là `nm`. Nếu thay `m` bằng `n` mà không có giả định, ta có thể mô tả sai quy mô thực tế.

Một số cách rút gọn thường gặp:

| Quan hệ giữa các cận | Thời gian khi thân là `Θ(1)` |
|---|---|
| `m = Θ(1)` | `Θ(n)` |
| `m = Θ(log n)` | `Θ(n log n)` |
| `m = Θ(n)` | `Θ(n²)` |
| `m = Θ(n²)` | `Θ(n³)` |
| Không có quan hệ đã biết giữa `n` và `m` | Giữ `Θ(nm)` |

Nếu cả hai tham số đều tăng nhưng với tốc độ khác nhau, giữ biểu thức nhiều biến là cách mô tả chính xác nhất. Chỉ thay `m` bằng `n` khi bài toán bảo đảm chúng cùng bậc hoặc cùng bằng một kích thước đầu vào.

## 8. Thân vòng lặp có chi phí không hằng số

Phép nhân số lần lặp chỉ cho biết số lần thực hiện thân. Muốn suy ra thời gian tổng, còn phải biết chi phí mỗi lần thực hiện.

Nếu lần thực hiện tại cặp `(i,j)` có chi phí `c(i,j)`, tổng thời gian của phần thân là:

\[
T_{body}(n,m)=\sum_{i=0}^{n-1}\sum_{j=0}^{m-1}c(i,j)
\]

Nếu mọi lần thực hiện có chi phí nằm trong khoảng `Θ(g(n,m))` đồng đều, tổng thời gian là:

\[
T_{body}(n,m)=\Theta(nm\,g(n,m))
\]

Ví dụ, nếu mỗi cặp gọi một hàm tìm kiếm tuyến tính trên mảng có `k` phần tử, chi phí mỗi lần là `Θ(k)`, nên tổng thời gian là `Θ(nmk)`. Nếu thân chỉ tăng một biến đếm hoặc đọc một phần tử mảng trong mô hình RAM, có thể xem chi phí mỗi lần là `Θ(1)`.

Khi chi phí phụ thuộc vị trí, hãy dùng tổng hai lớp hoặc chặn bằng chi phí nhỏ nhất/lớn nhất:

\[
nm\cdot c_{min}\leq T_{body}\leq nm\cdot c_{max}
\]

Các cận này hữu ích khi muốn chứng minh thời gian tuyến tính theo số cặp hoặc xác định trường hợp xấu nhất.

## 9. Khi cận vòng trong phụ thuộc chỉ số vòng ngoài

Một vòng lặp lồng nhau không nhất thiết có số lần lặp độc lập. Xét:

```python
for i in range(n):
    for j in range(i):
        process(i, j)
```

Vòng trong chạy `i` lần, không phải một số `m` cố định. Tổng số lần thực hiện là:

\[
T_{body}(n)=\sum_{i=0}^{n-1}i
           =\frac{n(n-1)}{2}
           =\Theta(n^2)
\]

Kết quả vẫn là bậc hai khi so với hai vòng độc lập có `n` lần mỗi vòng, nhưng cách chứng minh khác nhau. Với vòng độc lập, ta có `n` nhóm, mỗi nhóm `n` thao tác. Với vòng phụ thuộc, ta phải cộng dãy số lần lặp `0+1+...+(n-1)`.

Một ví dụ khác:

```python
for i in range(n):
    for j in range(i, n):
        process(i, j)
```

Số lần thực hiện là:

\[
\sum_{i=0}^{n-1}(n-i)=n+(n-1)+\cdots+1
 =\frac{n(n+1)}{2}=\Theta(n^2)
\]

Không nên áp dụng máy móc công thức `n × m` nếu cận vòng trong thay đổi theo `i`.

## 10. Điều kiện làm số lần thực hiện khác với tích dự kiến

Phân tích tích `nm` giả định mọi vòng trong đều chạy đủ `m` lần cho mỗi lần lặp ngoài. Một số cấu trúc làm thay đổi số lần thực hiện:

- **`break`:** vòng lặp trong có thể dừng sớm khi tìm thấy kết quả. Cận xấu nhất có thể vẫn là `nm`, nhưng trường hợp tốt nhất hoặc trung bình có thể nhỏ hơn.
- **`continue`:** bỏ qua phần còn lại của thân hiện tại nhưng không làm giảm số lần kiểm tra vòng lặp; cần xem thao tác nào được đếm.
- **Điều kiện dừng phụ thuộc dữ liệu:** số lần lặp có thể thay đổi theo nội dung đầu vào, cần phân tích tốt nhất, xấu nhất hoặc kỳ vọng.
- **Thay đổi cận trong vòng lặp:** nếu cận được cập nhật theo biến ngoài hoặc trạng thái, số lần lặp không còn độc lập.
- **Vòng lặp có thể không chạy:** nếu `n=0` hoặc `m=0`, không có lần thực hiện thân; cần xử lý điều kiện biên trong phát biểu chính xác.

Ví dụ tìm một cặp phần tử thỏa điều kiện có thể dừng ngay khi gặp cặp đầu tiên. Cận trên vẫn là `O(nm)`, nhưng không thể khẳng định mọi lần chạy đều thực hiện đúng `nm` lần. Nếu bài toán yêu cầu kiểm tra tất cả các cặp, số lần thực hiện mới đúng bằng tích.

## 11. Phân tích bộ nhớ của vòng lặp lồng nhau

Số lần lặp không trực tiếp quyết định bộ nhớ phụ. Hai vòng lặp có thể thực hiện `nm` thao tác nhưng chỉ dùng một vài biến đếm:

```python
count = 0
for i in range(n):
    for j in range(m):
        count += 1
```

Trong mô hình biến đếm và số nguyên có kích thước cố định, bộ nhớ phụ là `Θ(1)`. Ngược lại, nếu mỗi cặp `(i,j)` được lưu vào một danh sách, danh sách có thể chứa `nm` phần tử và cần `Θ(nm)` bộ nhớ.

Vì vậy, cần phân tích riêng:

- **Thời gian:** số lần thực hiện thân và chi phí mỗi lần.
- **Bộ nhớ phụ:** số biến, mảng, danh sách hoặc đối tượng được tạo và giữ đồng thời.
- **Đầu ra:** nếu bài toán yêu cầu xuất mọi cặp, bản thân đầu ra có thể cần `Θ(nm)` không gian; cần nêu rõ có tính đầu ra vào bộ nhớ phụ hay không.

## 12. Quy trình phân tích vòng lặp lồng nhau độc lập

Khi gặp nhiều vòng lặp lồng nhau, hãy thực hiện:

1. **Xác định cận từng vòng.** Ghi số lần lặp của mỗi vòng theo tham số đầu vào.
2. **Kiểm tra sự phụ thuộc.** Xem cận vòng trong có thay đổi theo chỉ số vòng ngoài không.
3. **Đếm số tổ hợp chỉ số.** Nếu các cận độc lập và mọi vòng chạy đủ, nhân số lần lặp của các tầng.
4. **Xác định chi phí thân.** Phép gán, phép so sánh, lời gọi hàm, sao chép hoặc I/O có thể có chi phí khác nhau.
5. **Cộng chi phí điều khiển.** Tính khởi tạo, kiểm tra và cập nhật chỉ số; thường không đổi bậc khi các vòng chạy đủ số lần.
6. **Giữ tham số cần thiết.** Dùng `Θ(nm)` nếu `n` và `m` khác nhau; chỉ rút gọn khi có quan hệ được bảo đảm.
7. **Xét điều kiện dừng sớm.** Nếu có `break` hoặc nhánh phụ thuộc dữ liệu, phân tích số lần thực hiện thực tế theo trường hợp.
8. **Phân tích bộ nhớ riêng.** Đừng suy ra bộ nhớ từ số lần lặp nếu thuật toán không lưu tất cả kết quả.

## 13. Những lỗi thường gặp

- **Cộng `n+m` cho hai vòng lồng nhau:** hai cận độc lập tạo tích `nm` lần thực hiện thân.
- **Nhân cho hai vòng nối tiếp:** các vòng nối tiếp có tổng số lần lặp, không phải tích.
- **Gộp `n` và `m` thành một biến mà không có giả định:** ma trận chữ nhật hoặc hai tập dữ liệu có thể có kích thước khác nhau.
- **Bỏ qua chi phí thân:** `nm` lần gọi một hàm có chi phí `k` có thể tạo tổng `nmk`.
- **Nhầm cận độc lập với cận phụ thuộc:** `range(m)` không phụ thuộc `i`, còn `range(i)` phụ thuộc `i`.
- **Coi mọi lần chạy đều đạt cận trên:** `break` hoặc điều kiện dữ liệu có thể khiến vòng trong dừng sớm.
- **Cho rằng thời gian `Θ(nm)` kéo theo bộ nhớ `Θ(nm)`:** bộ nhớ phụ có thể là hằng số nếu chỉ giữ biến đếm.
- **Bỏ qua trường hợp cận bằng không:** nếu một vòng không chạy, thân vòng lặp không được thực hiện.

Với vòng lặp lồng nhau có số lần lặp độc lập, mỗi tổ hợp chỉ số của các vòng đều được xét. Khi thân có chi phí hằng số, tổng thời gian bằng tích số lần lặp của các tầng. Nếu các vòng chạy nối tiếp, ta cộng; nếu cận trong phụ thuộc chỉ số ngoài, ta lập tổng theo từng lần lặp. Việc xác định đúng cấu trúc cận và chi phí thân là cơ sở để đưa ra kết luận tiệm cận chính xác.
