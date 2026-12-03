# Chi phí trong thân vòng lặp không phải lúc nào cũng hằng số

Khi phân tích một vòng lặp, ta thường đếm số lần lặp rồi nhân với chi phí thực hiện thân vòng lặp. Phép nhân này chỉ cho kết quả đúng khi chi phí mỗi lần thực hiện được chặn bởi một hằng số trong mô hình tính toán đang dùng. Trên thực tế, thân vòng lặp có thể tìm kiếm trong danh sách, duyệt một chuỗi, sao chép mảng, sắp xếp dữ liệu hoặc gọi một hàm có chi phí phụ thuộc vào kích thước đầu vào.

Nếu lần lặp thứ `i` có chi phí `c_i`, tổng thời gian phải được tính bằng cách cộng chi phí của từng lần lặp. Khi `c_i` thay đổi theo `i` hoặc theo dữ liệu, tổng này có thể là `Θ(n log n)`, `Θ(n²)`, `Θ(n³)` hoặc một hàm khác, dù vòng lặp ngoài chỉ chạy `n` lần.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá thời gian và bộ nhớ bằng cách đếm thao tác, phân tích vòng lặp và dùng ký pháp tiệm cận. Bài học này tập trung vào cách đưa chi phí thực tế của thân vòng lặp vào mô hình, tính tổng khi chi phí thay đổi và lựa chọn mô hình phù hợp cho cấu trúc dữ liệu, chuỗi, số nguyên lớn và I/O.

## 1. Công thức tổng quát cho một vòng lặp

Xét vòng lặp chạy `n` lần:

```python
for i in range(n):
    work(i)
```

Gọi `c_i` là chi phí thực hiện `work(i)` ở lần lặp thứ `i`. Tổng chi phí của phần thân là:

\[
T_{body}(n)=\sum_{i=0}^{n-1}c_i
\]

Ngoài ra còn có chi phí khởi tạo, kiểm tra điều kiện và cập nhật biến đếm. Với vòng lặp chạy đủ `n` lần, phần điều khiển thường là `Θ(n)`. Vì vậy có thể viết:

\[
T(n)=\Theta(n)+\sum_{i=0}^{n-1}c_i
\]

Khi mỗi `c_i=Θ(1)`, tổng là `Θ(n)`. Khi `c_i` tăng theo chỉ số hoặc kích thước dữ liệu, phải tính tổng thay vì mặc định nhân `n` với một hằng số.

Một cách thực hành là viết rõ ba thành phần: số lần lặp, chi phí một lần thực hiện và tổng chi phí của tất cả lần thực hiện. Cách này cũng áp dụng cho vòng lặp lồng nhau, trong đó mỗi tổ hợp chỉ số có thể có chi phí khác nhau.

## 2. Chi phí thân tăng theo chỉ số vòng lặp

Giả sử chi phí lần lặp thứ `i` tỷ lệ với `i+1`:

```python
total = 0
for i in range(n):
    for _ in range(i + 1):
        total += 1
```

Vòng ngoài chạy `n` lần, nhưng thân có số thao tác lần lượt là `1, 2, 3, ..., n`. Tổng số thao tác:

\[
T(n)=\sum_{i=0}^{n-1}(i+1)
    =\frac{n(n+1)}{2}
    =\Theta(n^2)
\]

Nếu chỉ đếm vòng ngoài rồi kết luận `Θ(n)`, ta bỏ qua vòng lặp phụ thuộc `i` bên trong thân. Ví dụ này cũng cho thấy chi phí một lần lặp ngoài có thể thay đổi theo vị trí.

Các dạng tổng thường gặp:

| Chi phí lần lặp `c_i` | Tổng từ `i=1` đến `n` | Bậc tăng |
|---|---|---|
| `Θ(1)` | `Θ(n)` | Tuyến tính |
| `Θ(log i)` | `Θ(n log n)` | Tuyến tính nhân logarit |
| `Θ(i)` | `Θ(n²)` | Bậc hai |
| `Θ(i²)` | `Θ(n³)` | Bậc ba |
| `Θ(1/i)` | `Θ(log n)` | Logarit |

Khi dùng bảng này, cần xác định `c_i` thật sự là chi phí của lần lặp thứ `i`, không phải chỉ là kích thước đầu vào tổng thể.

## 3. Chi phí phụ thuộc kích thước dữ liệu được xử lý

Một vòng lặp có thể xử lý các phần tử có kích thước khác nhau. Ví dụ, nếu mỗi phần tử là một chuỗi và thao tác cần duyệt toàn bộ chuỗi, chi phí phụ thuộc độ dài chuỗi đó.

```python
total_chars = 0
for text in words:
    total_chars += len(text)
```

Gọi `L_i` là độ dài chuỗi thứ `i`. Nếu `len` trả về độ dài đã lưu sẵn trong metadata của chuỗi, mỗi lần gọi có thể là `O(1)`; khi đó vòng lặp tốn `Θ(n)`. Nhưng nếu thân phải duyệt từng ký tự để đếm, kiểm tra hoặc biến đổi nội dung, tổng chi phí là:

\[
T(n)=\Theta\left(\sum_{i=1}^{n}L_i\right)
\]

Nếu mọi chuỗi đều có độ dài `L`, kết quả là `Θ(nL)`. Nếu chỉ biết độ dài lớn nhất `L_{max}`, ta có cận trên `O(nL_{max})`. Khi độ dài khác nhau đáng kể, tổng `ΣL_i` mô tả chính xác hơn việc thay tất cả bằng một kích thước chung.

Nguyên tắc tương tự áp dụng cho tệp, bản ghi, danh sách lồng nhau, cây con hoặc các cấu trúc có kích thước biến đổi: hãy cộng lượng dữ liệu thực sự được xử lý.

## 4. Lời gọi hàm trong thân có thể có chi phí lớn

Một câu lệnh gọi hàm không mặc nhiên có chi phí `O(1)`. Cần xem hàm đó thực hiện bao nhiêu công việc.

### Tìm kiếm tuyến tính trong mỗi lần lặp

Giả sử có `q` truy vấn; với mỗi truy vấn, thuật toán tìm một giá trị trong danh sách `A` có `n` phần tử:

```python
for query in queries:
    if query in A:
        handle(query)
```

Với danh sách chưa sắp xếp, phép kiểm tra `query in A` có thể phải duyệt đến `n` phần tử. Trong trường hợp xấu nhất, mỗi truy vấn tốn `Θ(n)`, nên:

\[
T(q,n)=\Theta(qn)
\]

Nếu `q=n`, tổng thời gian là `Θ(n²)`, dù vòng lặp ngoài chỉ chạy `n` lần.

Nếu thay danh sách bằng tập băm, tra cứu thường có thời gian kỳ vọng `O(1)`, nên xây dựng tập và xử lý `q` truy vấn có thời gian kỳ vọng `O(n+q)`. Cận xấu nhất của tra cứu hash vẫn có thể lớn hơn; khi phát biểu kết quả cần ghi rõ đang dùng kỳ vọng hay trường hợp xấu nhất.

### Sắp xếp trong mỗi lần lặp

```python
for group in groups:
    group.sort()
```

Nếu có `q` nhóm và mỗi nhóm có tối đa `m` phần tử, việc sắp xếp một nhóm có chi phí `O(m log m)` trong mô hình so sánh thông thường. Tổng thời gian có cận:

\[
O(qm\log m)
\]

Nếu kích thước nhóm là `m_i`, mô tả chính xác hơn là:

\[
T=O\left(\sum_{i=1}^{q}m_i\log m_i\right)
\]

Không thể coi một lời gọi `sort()` là thao tác hằng số chỉ vì nó nằm trên một dòng mã.

## 5. Sao chép và nối dữ liệu trong thân vòng lặp

Một số thao tác tạo đối tượng mới và sao chép dữ liệu hiện có. Chi phí thường tỷ lệ với kích thước đối tượng.

Ví dụ, nối chuỗi trong vòng lặp:

```python
result = ""
for part in parts:
    result = result + part
```

Nếu mỗi lần nối phải tạo chuỗi mới và sao chép toàn bộ nội dung hiện có, lần nối thứ `i` có thể tốn thời gian tỷ lệ với độ dài kết quả tích lũy. Với `n` mảnh có độ dài hằng số, tổng số ký tự được sao chép có thể là:

\[
1+2+\cdots+n=\Theta(n^2)
\]

Trong trường hợp này, độ dài đầu ra chỉ là `Θ(n)`, nhưng cách xây dựng lặp bằng chuỗi bất biến có thể tạo chi phí sao chép `Θ(n²)`.

Một cách phù hợp hơn trong Python là gom các mảnh rồi nối một lần:

```python
result = "".join(parts)
```

Thao tác nối cuối cùng cần thời gian tỷ lệ với tổng độ dài đầu ra, thường là `Θ(L)` với `L` là tổng số ký tự. Nếu cần xây dựng dữ liệu lớn từng bước, hãy cân nhắc bộ đệm có thể mở rộng hoặc cấu trúc hỗ trợ thêm phần tử hiệu quả.

Tương tự, sao chép một danh sách có `k` phần tử thường tốn `Θ(k)`. Nếu mỗi lần lặp sao chép một danh sách ngày càng dài, tổng chi phí có thể trở thành bậc hai.

## 6. Ví dụ: vòng lặp lồng nhau với chi phí thân phụ thuộc chỉ số trong

Xét:

```python
for i in range(n):
    for j in range(n):
        process_prefix(j)
```

Giả sử `process_prefix(j)` duyệt `j+1` phần tử, nên chi phí của lời gọi là `Θ(j+1)`. Với mỗi giá trị `i`, tổng chi phí vòng trong là:

\[
\sum_{j=0}^{n-1}\Theta(j+1)=\Theta(n^2)
\]

Vòng ngoài chạy `n` lần và mỗi lần lặp có cùng tổng chi phí vòng trong. Vì vậy:

\[
T(n)=\sum_{i=0}^{n-1}\sum_{j=0}^{n-1}\Theta(j+1)
    =\Theta(n^3)
\]

Nếu chỉ đếm số cặp `(i,j)`, ta được `n²`, nhưng mỗi cặp không tốn hằng số. Cần nhân hoặc cộng thêm chi phí xử lý prefix để thu được `n³`.

Một dạng tổng quát hơn là:

\[
T(n)=\sum_{i=1}^{n}\sum_{j=1}^{m}c(i,j)
\]

Nếu `c(i,j)=Θ(g(i,j))`, phải đánh giá tổng hai lớp theo hàm `g`. Chỉ khi chi phí mỗi cặp được chặn bởi `Θ(1)` đồng đều mới có thể kết luận `Θ(nm)`.

## 7. Chi phí phép toán số học phụ thuộc độ dài bit

Trong mô hình RAM đơn giản, phép cộng và so sánh số nguyên thường được coi là `O(1)` nếu mỗi số vừa trong một từ máy. Với số nguyên độ chính xác tùy ý, số bit có thể tăng theo kích thước đầu vào, nên phép toán không còn có chi phí hằng số.

Giả sử vòng lặp thực hiện `n` lần cộng hai số có tối đa `B` bit. Phép cộng số nguyên lớn có thể cần `O(B)` thao tác bit, nên cận trên tổng là:

\[
T(n,B)=O(nB)
\]

Nếu `B=Θ(log n)`, tổng có cận `O(n log n)`. Cận cụ thể còn phụ thuộc kích thước toán hạng ở từng lần lặp và thuật toán số học được dùng.

Ví dụ, khi tính một giá trị Fibonacci rất lớn, số bit của kết quả tăng theo chỉ số. Đếm `n` phép cộng là chưa đủ nếu mục tiêu là phân tích theo bit; cần tính thêm chi phí cộng các số có độ dài tăng dần.

Vì vậy, khi phát biểu độ phức tạp, hãy ghi rõ mô hình từ máy hay mô hình bit. Cùng một đoạn mã có thể có `Θ(n)` phép toán số học trong mô hình từ máy nhưng tốn nhiều hơn `Θ(n)` thao tác bit.

## 8. Chi phí I/O trong thân vòng lặp

Đọc hoặc ghi dữ liệu cũng có chi phí phụ thuộc lượng dữ liệu. Ví dụ:

```python
for record in records:
    write_record(record)
```

Nếu có `n` bản ghi và tổng số byte được ghi là `B`, thời gian tối thiểu để truyền dữ liệu thường tỷ lệ với `B`, ngoài chi phí mở tệp, gọi hàm và hệ thống. Nếu kích thước mỗi bản ghi trung bình là `L`, tổng dữ liệu là xấp xỉ `nL` byte.

Trong phân tích I/O ngoài (external-memory model), chi phí thường được đo bằng số lần truyền khối dữ liệu giữa bộ nhớ ngoài và RAM. Một vòng lặp có `n` lần lặp không nhất thiết chỉ tốn `O(n)` I/O nếu mỗi lần truy cập gây một lần đọc/ghi khối riêng. Cần phân tích cách truy cập tuần tự, truy cập ngẫu nhiên, bộ đệm và kích thước khối.

Nếu thuật toán xuất ra `B` byte, riêng việc ghi toàn bộ đầu ra đã cần `Ω(B)` thời gian theo mô hình truyền dữ liệu có thông lượng hữu hạn. Không thể tối ưu phần tính toán xuống dưới mức đó nếu đầu ra bắt buộc vẫn có kích thước `B`.

## 9. Khi thân có chi phí khấu hao hoặc kỳ vọng

Không phải mọi thao tác riêng lẻ đều có một cận worst-case nhỏ. Ví dụ, thêm phần tử vào mảng động thường có chi phí `O(1)` khấu hao: phần lớn thao tác chỉ ghi vào ô trống, nhưng một số lần phải cấp phát mảng lớn hơn và sao chép các phần tử cũ.

Nếu vòng lặp thêm `n` phần tử vào mảng động, tổng chi phí của cả chuỗi thao tác là `O(n)`, dù có thao tác riêng lẻ tốn `Θ(n)`. Khi phân tích, không nên lấy cận xấu nhất của một thao tác nhân thẳng với `n` nếu cấu trúc dữ liệu có bảo đảm khấu hao tốt hơn.

Tương tự, tra cứu trong bảng băm thường có thời gian kỳ vọng `O(1)` theo giả định về hàm băm và phân bố khóa; cận xấu nhất có thể là `O(n)`. Nếu thân vòng lặp thực hiện `n` lần tra cứu, kết luận có thể là thời gian kỳ vọng `O(n)` nhưng cận xấu nhất `O(n²)`.

Khi thân vòng lặp dùng cấu trúc dữ liệu có bảo đảm khấu hao hoặc kỳ vọng, hãy cộng đúng loại chi phí tương ứng và nêu rõ giả định. Không trộn lẫn worst-case, amortized và expected time trong cùng một phát biểu mà không giải thích.

## 10. Cách lập tổng chi phí chính xác

Với một vòng lặp, có thể dùng quy trình:

1. **Xác định miền chỉ số.** Vòng lặp chạy từ đâu đến đâu và có bao nhiêu lần thực hiện thân?
2. **Xác định công việc trong thân.** Liệt kê lời gọi hàm, duyệt dữ liệu, sao chép, phép toán số học và I/O.
3. **Đặt chi phí cho lần lặp thứ `i`.** Gọi là `c_i`; nếu có nhiều chỉ số, dùng `c(i,j,...)`.
4. **Tính kích thước dữ liệu ở lần đó.** Ví dụ độ dài chuỗi, số phần tử danh sách, số bit hoặc số byte.
5. **Lập tổng.** Viết `Σ c_i` hoặc tổng nhiều lớp cho vòng lặp lồng nhau.
6. **Chọn cách đánh giá tổng.** Dùng cấp số cộng, cấp số nhân, tổng logarit, tổng điều hòa hoặc chặn bằng giá trị lớn nhất khi phù hợp.
7. **Nêu mô hình và trường hợp.** Phân biệt chi phí từ máy, bit, I/O; worst-case, average-case, expected hoặc amortized.

Một số tổng hữu ích:

\[
\sum_{i=1}^{n}1=\Theta(n),\qquad
\sum_{i=1}^{n}i=\Theta(n^2)
\]

\[
\sum_{i=1}^{n}i^2=\Theta(n^3),\qquad
\sum_{i=1}^{n}\log i=\Theta(n\log n)
\]

\[
\sum_{i=1}^{n}\frac{1}{i}=\Theta(\log n)
\]

Nếu không thể rút gọn tổng thành dạng quen thuộc, vẫn có thể giữ biểu thức tổng hoặc tìm cận trên và cận dưới đủ chặt.

## 11. Phân tích bộ nhớ riêng với thời gian

Thân vòng lặp tốn nhiều thời gian không nhất thiết dùng nhiều bộ nhớ. Một thao tác tìm kiếm tuyến tính có thể tốn `O(n)` thời gian nhưng chỉ dùng `O(1)` bộ nhớ phụ. Ngược lại, một lần lặp có thể tạo và giữ một mảng lớn, làm bộ nhớ tăng theo kích thước dữ liệu.

Khi phân tích bộ nhớ, hãy hỏi:

- Dữ liệu tạm có được tạo mới ở mỗi lần lặp không?
- Các đối tượng cũ có được giải phóng hay vẫn còn tham chiếu?
- Có lưu tất cả kết quả của các lần lặp hay chỉ giữ kết quả hiện tại?
- Có tạo bản sao của chuỗi, danh sách hoặc mảng không?
- Đầu ra có được tính vào bộ nhớ phụ không?

Ví dụ, nếu mỗi lần lặp tạo một danh sách `O(k)` phần tử rồi dùng xong và giải phóng trước lần kế tiếp, bộ nhớ cực đại có thể là `O(k)`, không phải `O(nk)`. Nếu giữ tất cả `n` danh sách cùng lúc, bộ nhớ có thể là `O(nk)`.

## 12. Những lỗi thường gặp

- **Mặc định thân vòng lặp là `O(1)`:** lời gọi hàm, tìm kiếm, sắp xếp, sao chép hoặc I/O có thể phụ thuộc kích thước dữ liệu.
- **Chỉ nhân số lần lặp với chi phí lớn nhất mà không xét tổng:** cận đó có thể đúng nhưng lỏng; tổng `Σc_i` thường cho kết quả chặt hơn.
- **Bỏ qua chi phí tăng theo chỉ số:** một thân có `Θ(i)` thao tác ở lần lặp thứ `i` tạo tổng `Θ(n²)`.
- **Đếm một dòng mã như một thao tác:** một phép nối chuỗi hoặc sao chép danh sách có thể duyệt nhiều phần tử.
- **Không phân biệt tham chiếu và bản sao:** gán tham chiếu có thể `O(1)`, còn sao chép nội dung có thể tỷ lệ với kích thước.
- **Coi số học lớn là hằng số:** cần mô hình bit khi số nguyên vượt kích thước từ máy.
- **Bỏ qua I/O:** lượng dữ liệu đọc/ghi có thể chi phối thời gian.
- **Nhầm worst-case với amortized hoặc expected:** cần giữ đúng loại bảo đảm của thao tác trong cấu trúc dữ liệu.
- **Suy ra bộ nhớ từ thời gian:** hai đại lượng cần được phân tích riêng.

Khi thân vòng lặp không có chi phí hằng số, hãy mô tả chi phí của từng lần thực hiện rồi cộng chúng trên toàn bộ miền chỉ số. Nếu chi phí phụ thuộc vào kích thước dữ liệu, độ dài bit hoặc lượng I/O, hãy đưa tham số đó vào mô hình. Cách làm này tránh đánh giá thấp thuật toán chỉ vì vòng lặp có ít tầng hoặc số lần lặp nhìn qua có vẻ tuyến tính.
