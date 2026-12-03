# So sánh f(n) với n^(log_b a)

Với một hệ thức truy hồi chia đều, định lý Master giúp xác định thời gian chạy bằng cách so sánh chi phí ngoài đệ quy `f(n)` với một hàm chuẩn `n^(log_b a)`. Hàm chuẩn này không phải một biểu thức tùy chọn: nó xuất phát từ tổng số bài toán con ở mức lá của cây đệ quy. Quan hệ giữa hai hàm cho biết công việc chủ yếu nằm ở các mức gần gốc, phân bố đều qua nhiều mức hay tập trung ở các mức gần lá.

Phép so sánh này là trọng tâm của ba trường hợp cơ bản trong định lý Master. Tuy nhiên, cần kiểm tra dạng hệ thức, khoảng cách tăng trưởng và điều kiện kỹ thuật trước khi áp dụng. Nếu `f(n)` chỉ khác hàm chuẩn bởi một thừa số logarit, hoặc tăng không đều, có thể cần dùng dạng mở rộng của định lý hay tự cộng chi phí theo cây đệ quy.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học phân tích thời gian và bộ nhớ theo quy mô đầu vào bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi và cây đệ quy. Bài học này giải thích cách xác định hàm chuẩn `n^(log_b a)`, cách so sánh với `f(n)` và cách nhận biết khi nào mỗi trường hợp của định lý Master áp dụng.

## 1. Dạng hệ thức mà định lý Master giải quyết

Dạng chuẩn của hệ thức là:

\[
T(n)=aT(n/b)+f(n)
\]

Trong đó:

- `a ≥ 1` là số bài toán con được tạo ra ở mỗi lời gọi.
- `b > 1` là hệ số giảm kích thước; mỗi bài toán con có kích thước `n/b`.
- `f(n)` là tổng chi phí ngoài đệ quy tại một lời gọi có kích thước `n`, chẳng hạn chia dữ liệu, kết hợp kết quả hoặc quét đầu vào.
- `T(1)=Θ(1)` là một điều kiện cơ sở thường dùng.

Để trình bày đơn giản, ta giả sử `n` là lũy thừa của `b` và các bài toán con có kích thước bằng nhau. Các phiên bản dùng `floor`, `ceil` hoặc kích thước cơ sở khác thường giữ nguyên bậc tiệm cận nếu sai khác làm tròn không thay đổi cấu trúc tăng trưởng.

Định lý Master không áp dụng trực tiếp cho mọi hệ thức truy hồi. Chẳng hạn `T(n)=T(n-1)+n` không có dạng `aT(n/b)+f(n)` với một tỷ lệ chia cố định `b>1`. Hệ thức có các bài toán con kích thước khác nhau cũng cần kiểm tra hoặc dùng phương pháp khác.

## 2. Vì sao phải so sánh với n^(log_b a)?

Đặt:

\[
p=\log_b a
\qquad\text{và}\qquad
n^p=n^{\log_b a}
\]

Ở mức `i` của cây đệ quy:

- Có `a^i` nút.
- Mỗi nút có kích thước `n/b^i`.
- Mỗi nút thực hiện chi phí ngoài đệ quy `f(n/b^i)`.

Vì vậy, tổng chi phí ngoài đệ quy ở mức `i` là:

\[
C_i=a^i f(n/b^i)
\]

Sau khoảng `L=log_b n` mức chia, kích thước mỗi bài toán con còn bằng hằng số. Số lá là:

\[
a^L=a^{\log_b n}=n^{\log_b a}=n^p
\]

Nếu mỗi lá tốn `Θ(1)`, tổng chi phí tại các lá là `Θ(n^p)`. Do đó, `n^p` biểu diễn bậc tổng chi phí ở đáy cây. So sánh `f(n)` với `n^p` giúp ta biết chi phí tại gốc và các mức trên lớn hay nhỏ so với lượng công việc tích lũy ở các lá.

Đây là lý do `n^(log_b a)` đóng vai trò mốc so sánh trong định lý Master.

## 3. Trường hợp 1: f(n) nhỏ hơn n^p theo một khoảng cách đa thức

Điều kiện:

\[
f(n)=O(n^{p-\varepsilon})
\]

với một hằng số `ε > 0`. Khi đó:

\[
T(n)=\Theta(n^p)
\]

Chi phí ngoài đệ quy tại gốc nhỏ hơn `n^p` ít nhất một lũy thừa dương của `n`. Trong cây đệ quy, tổng chi phí mức tăng dần khi đi xuống; các lá hoặc các mức gần lá chi phối tổng.

### Ví dụ 1: hai bài toán con, chi phí hằng số

Xét:

\[
T(n)=2T(n/2)+\Theta(1)
\]

Ta có `a=2`, `b=2`, nên:

\[
p=\log_2 2=1,\qquad n^p=n
\]

Vì `f(n)=Θ(1)=O(n^{1-1})`, điều kiện trường hợp 1 thỏa mãn với `ε=1`. Do đó:

\[
T(n)=\Theta(n)
\]

Trực giác từ cây: mỗi nút tốn hằng số, số nút tăng gấp đôi ở mỗi mức, và có `n` lá. Tổng số nút của cây đầy đủ là `Θ(n)`, nên tổng công việc cũng là `Θ(n)`.

### Ví dụ 2: ba bài toán con, mỗi bài toán bằng một nửa

Xét:

\[
T(n)=3T(n/2)+\Theta(n)
\]

Ta có `p=log₂ 3`, xấp xỉ `1,585`. Chi phí ngoài đệ quy là `Θ(n)`, nhỏ hơn `n^p` một khoảng cách đa thức vì có thể chọn `ε=log₂3-1 > 0`. Trường hợp 1 cho:

\[
T(n)=\Theta(n^{\log_2 3})
\]

Trong ví dụ này, số lá `n^(log₂3)` lớn hơn tổng chi phí phân hoạch ở các mức trên.

## 4. Trường hợp 2: f(n) cùng bậc với n^p

Điều kiện cơ bản:

\[
f(n)=\Theta(n^p)
\]

Khi đó:

\[
T(n)=\Theta(n^p\log n)
\]

Ở mỗi mức `i`:

\[
C_i=a^i\Theta((n/b^i)^p)
\]

Vì `a=b^p`, ta có:

\[
C_i=\Theta(n^p)
\]

Tổng chi phí của mỗi mức đều cùng bậc `n^p`. Có `Θ(log n)` mức, nên tổng là `Θ(n^p log n)`. Chi phí các mức được cộng lại, không có một mức đơn lẻ nào chi phối hoàn toàn.

### Ví dụ: merge sort

Hệ thức truy hồi của merge sort là:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Ta có `a=2`, `b=2`, `p=1`, do đó `n^p=n`. Chi phí ngoài đệ quy `f(n)=Θ(n)` cùng bậc với hàm chuẩn. Áp dụng trường hợp 2:

\[
T(n)=\Theta(n\log n)
\]

Ở mỗi mức, số lượng phần tử được trộn tổng cộng là `n`, nên tổng chi phí mức là `Θ(n)`. Có `Θ(log n)` mức trộn.

## 5. Trường hợp 3: f(n) lớn hơn n^p theo một khoảng cách đa thức

Điều kiện tăng trưởng:

\[
f(n)=\Omega(n^{p+\varepsilon})
\]

với một hằng số `ε > 0`. Ngoài ra, cần điều kiện đều đặn (regularity condition): tồn tại hằng số `c < 1` sao cho với `n` đủ lớn:

\[
a f(n/b)\leq c f(n)
\]

Khi cả hai điều kiện thỏa mãn:

\[
T(n)=\Theta(f(n))
\]

Chi phí ngoài đệ quy ở gốc lớn hơn tổng chi phí của các bài toán con theo một tỷ lệ đủ mạnh. Điều kiện đều đặn bảo đảm tổng chi phí ở các mức sâu hơn giảm đủ nhanh so với mức trước; do đó, chi phí gần gốc chi phối tổng.

### Ví dụ: chi phí ngoài đệ quy bậc hai

Xét:

\[
T(n)=2T(n/2)+\Theta(n^2)
\]

Ta có `p=1`, nên `n^p=n`. Vì `f(n)=Θ(n²)`, có thể chọn `ε=1` để thỏa điều kiện lớn hơn theo khoảng cách đa thức.

Kiểm tra điều kiện đều đặn với `f(n)=n²`:

\[
2f(n/2)=2(n/2)^2=\frac{n^2}{2}
\]

Chọn `c=1/2 < 1`, ta có `2f(n/2)≤cf(n)`. Do đó trường hợp 3 áp dụng và:

\[
T(n)=\Theta(n^2)
\]

### Vì sao phải có điều kiện đều đặn?

Chỉ biết `f(n)` lớn hơn `n^p` chưa đủ để kết luận tổng bị chi phối bởi gốc. Một hàm có thể dao động mạnh giữa các kích thước, khiến chi phí ở một số mức con không giảm theo tỷ lệ cần thiết. Điều kiện đều đặn loại trừ một số hành vi như vậy và bảo đảm có thể chặn tổng chi phí các nhánh con bằng một phần cố định của chi phí gốc.

Với các hàm đa thức thông thường `f(n)=Θ(n^{p+ε})`, điều kiện đều đặn thường được thỏa mãn. Nhưng khi `f(n)` có dạng bất thường hoặc dao động, cần kiểm tra trực tiếp thay vì mặc định.

## 6. Bảng tóm tắt ba trường hợp

Với `p=log_b a`:

| Quan hệ giữa `f(n)` và `n^p` | Điều kiện bổ sung | Kết quả |
|---|---|---|
| `f(n)=O(n^{p-ε})` với `ε>0` | Không cần điều kiện regularity riêng trong trường hợp chuẩn | `Θ(n^p)` |
| `f(n)=Θ(n^p)` | Không cần điều kiện regularity riêng trong trường hợp chuẩn | `Θ(n^p log n)` |
| `f(n)=Ω(n^{p+ε})` với `ε>0` | Cần `a f(n/b)≤c f(n)` với `c<1` từ một ngưỡng đủ lớn | `Θ(f(n))` |

Điểm phân biệt quan trọng là “nhỏ hơn” hoặc “lớn hơn” phải có khoảng cách đa thức `n^ε` trong hai trường hợp 1 và 3. Chỉ có `f(n)=o(n^p)` hoặc `f(n)=ω(n^p)` nói chung vẫn chưa đủ để áp dụng trực tiếp hai trường hợp đó.

## 7. Quy trình so sánh trong một bài toán mới

Khi gặp hệ thức `T(n)=aT(n/b)+f(n)`, hãy làm theo các bước:

1. **Kiểm tra dạng truy hồi.** Xác nhận số bài toán con `a` và tỷ lệ kích thước `1/b` là cố định, với `a≥1`, `b>1`.
2. **Tính số mũ chuẩn.** Tính `p=log_b a` và viết hàm chuẩn `n^p`.
3. **Xác định `f(n)`.** Chỉ tính chi phí ngoài đệ quy của một lời gọi, tránh bỏ sót hoặc đếm trùng công việc.
4. **So sánh tốc độ tăng.** Kiểm tra `f(n)` nhỏ hơn `n^p` theo một lũy thừa, cùng bậc, hay lớn hơn theo một lũy thừa.
5. **Kiểm tra điều kiện regularity nếu dùng trường hợp 3.** Tìm `c<1` sao cho `a f(n/b)≤c f(n)` với `n` đủ lớn.
6. **Chọn kết luận.** Dùng đúng trường hợp của định lý, đồng thời giữ nguyên các giả định về kích thước và trường hợp phân tích.
7. **Nếu không khớp, đổi công cụ.** Vẽ cây đệ quy, cộng chi phí từng mức, dùng phép thế hoặc một dạng mở rộng phù hợp.

## 8. Những trường hợp so sánh đơn giản chưa đủ

### f(n) chỉ khác n^p bởi logarit

Xét:

\[
T(n)=2T(n/2)+\Theta(n\log n)
\]

Ở đây `p=1` và `f(n)=Θ(n log n)`. Hàm `f(n)` lớn hơn `n` nhưng không lớn hơn theo một khoảng cách đa thức `n^ε` nào. Vì thế, trường hợp 3 cơ bản không áp dụng. Dạng mở rộng của trường hợp 2 cho:

\[
T(n)=\Theta(n\log^2 n)
\]

Tổng quát hơn, nếu `f(n)=Θ(n^p log^k n)` với `k≥0`, dạng mở rộng quen thuộc cho kết quả:

\[
T(n)=\Theta(n^p\log^{k+1}n)
\]

### f(n) nhỏ hơn n^p nhưng không có khoảng cách đa thức

Xét:

\[
T(n)=2T(n/2)+\Theta(n/\log n)
\]

Ta có `p=1`, nhưng `n/log n` không phải `O(n^{1-ε})` với bất kỳ hằng số `ε>0` nào. Vì vậy, trường hợp 1 cơ bản không áp dụng.

Với `n` là lũy thừa của `2`, tổng chi phí mức `i` có dạng:

\[
C_i=2^i\cdot\Theta\left(\frac{n/2^i}{\log_2(n/2^i)}\right)
   =\Theta\left(\frac{n}{\log_2 n-i}\right)
\]

Đặt `L=log₂ n`, tổng chi phí các mức trong tỷ lệ với:

\[
n\sum_{j=1}^{L}\frac{1}{j}
 =\Theta(n\log L)
 =\Theta(n\log\log n)
\]

Chi phí lá `Θ(n)` nhỏ hơn bậc này, nên `T(n)=Θ(n log log n)`. Ví dụ này cho thấy khi không có khoảng cách đa thức, cây đệ quy có thể là cách giải thích trực tiếp hơn.

## 9. Các giới hạn cần nhớ khi dùng định lý Master

- **Kích thước con phải có dạng chia theo tỷ lệ cố định:** định lý chuẩn không xử lý trực tiếp `T(n)=T(n-1)+f(n)`.
- **Số bài toán con `a` phải cố định:** nếu số nhánh thay đổi theo `n` hoặc dữ liệu, cần lập mô hình khác.
- **Chi phí `f(n)` phải được xác định đúng:** đây là chi phí tại một nút, không phải tổng chi phí của cả mức.
- **Trường hợp 1 và 3 cần khoảng cách đa thức:** chỉ khác nhau bởi logarit thường rơi ngoài ba trường hợp cơ bản.
- **Trường hợp 3 cần regularity:** không bỏ qua điều kiện `a f(n/b)≤c f(n)`.
- **Phải tính chi phí cơ sở:** kết luận dựa trên giả định chi phí ở lá và cách chia bài toán.
- **Không dùng kết quả ngoài mô hình:** nếu thao tác số học có chi phí phụ thuộc số bit, hoặc I/O chi phối thời gian, mô hình `f(n)` cần phản ánh các chi phí đó.

Khi so sánh `f(n)` với `n^(log_b a)`, hãy nhớ rằng hàm chuẩn biểu diễn tổng số lá của cây đệ quy trong mô hình chia đều. Nếu `f(n)` nhỏ hơn đủ mạnh, các lá chi phối; nếu cùng bậc, nhiều mức đóng góp tương đương; nếu lớn hơn đủ mạnh và thỏa điều kiện đều đặn, mức gốc chi phối. Nếu hai hàm chỉ khác nhau bởi logarit hoặc có dạng tăng trưởng không chuẩn, hãy quay lại tổng chi phí từng mức hoặc dùng một mở rộng thích hợp thay vì ép hệ thức vào một trường hợp không thỏa điều kiện.
