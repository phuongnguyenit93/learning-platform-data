# Tổng chi phí khi các mức bằng nhau, tăng dần hoặc giảm dần

Khi giải một hệ thức truy hồi bằng cây đệ quy, ta chia tổng thời gian chạy thành chi phí ở từng mức của cây. Một mức có thể chứa nhiều lời gọi, và mỗi lời gọi có thể có chi phí khác nhau tùy kích thước bài toán con. Vì vậy, điều cần cộng là **tổng chi phí của tất cả nút ở cùng một mức**, không chỉ chi phí của một nút đại diện.

Sau khi tính tổng chi phí theo mức, ta thường nhận ra một trong ba dạng: chi phí các mức gần bằng nhau, giảm dần theo cấp số nhân hoặc tăng dần theo cấp số nhân. Dạng phân bố này cho biết tổng chi phí được quyết định bởi tất cả các mức, mức gốc hay các mức gần lá. Đây là cách nhìn trực quan để hiểu nhiều kết quả của định lý Master.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học dùng hệ thức truy hồi, cây đệ quy và ký pháp tiệm cận để đánh giá thời gian và bộ nhớ theo kích thước đầu vào. Bài học này trình bày cách tính tổng chi phí từng mức, cách nhận biết ba dạng phân bố và những điều cần kiểm tra trước khi kết luận độ phức tạp.

## 1. Tách cây đệ quy thành các mức

Xét hệ thức chia đều:

\[
T(n)=aT(n/b)+f(n)
\]

với `a ≥ 1` là số bài toán con ở mỗi lời gọi, `b > 1` là hệ số giảm kích thước, và `f(n)` là chi phí ngoài đệ quy tại một nút có kích thước `n`. Để đơn giản, giả sử `n` là lũy thừa của `b` và các bài toán con có kích thước bằng nhau. Khi đó cây có các mức:

- Mức `0`: có `1` nút, kích thước `n`.
- Mức `1`: có `a` nút, mỗi nút kích thước `n/b`.
- Mức `2`: có `a²` nút, mỗi nút kích thước `n/b²`.
- Mức `i`: có `a^i` nút, mỗi nút kích thước `n/b^i`.

Sau khoảng `L = log_b n` lần chia, kích thước mỗi bài toán con còn bằng `1` và ta đến các lá.

**Chi phí ở mức `i` = số nút ở mức `i` × chi phí ngoài đệ quy của một nút.**

Do đó, tổng chi phí ngoài đệ quy ở mức `i` là:

\[
C_i = a^i f\left(\frac{n}{b^i}\right)
\]

Tổng thời gian chạy được tính bằng tổng chi phí ngoài đệ quy ở các mức trong, cộng chi phí của các lá:

\[
T(n)=\sum_{i=0}^{L-1} C_i + C_{leaf}
\]

Nếu mỗi lá có chi phí hằng số, số lá là `a^L`, nên `C_leaf = Θ(a^L)`. Vì `L = log_b n`, ta có:

\[
a^L = a^{\log_b n}=n^{\log_b a}
\]

Khi phân tích, không được quên chi phí lá. Có trường hợp tổng các mức trong giảm dần, nhưng số lá vẫn cần được so sánh với phần chi phí đó.

## 2. Phân biệt chi phí một nút và chi phí cả mức

Giả sử một mức có `a^i` nút và mỗi nút tốn `f(n/b^i)`. Chi phí của một nút có thể giảm qua từng mức, nhưng tổng chi phí cả mức vẫn có thể giữ nguyên hoặc tăng nếu số nút tăng đủ nhanh.

Ví dụ với merge sort, một nút ở mức `i` chỉ xử lý khoảng `n/2^i` phần tử, nên chi phí trộn tại một nút giảm dần theo mức. Nhưng số nút tăng thành `2^i`. Nhân hai yếu tố này:

\[
C_i=2^i\cdot\Theta(n/2^i)=\Theta(n)
\]

Tổng chi phí của mỗi mức là tuyến tính và gần như bằng nhau. Nếu chỉ quan sát chi phí của một nút, ta có thể bỏ sót việc số nút tăng lên ở các mức sâu hơn.

## 3. Trường hợp thứ nhất: chi phí các mức bằng nhau

Khi tổng chi phí ở mỗi mức đều cùng bậc `g(n)`, và cây có `Θ(log n)` mức, tổng chi phí là:

\[
T(n)=\Theta(g(n)\log n)
\]

Đây là trường hợp thường gặp khi công việc ở mỗi mức vừa đủ bù cho số nút tăng lên.

### Ví dụ: merge sort

Merge sort chia bài toán thành hai bài toán con có kích thước `n/2`, sau đó trộn hai kết quả với chi phí tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n),\qquad T(1)=\Theta(1)
\]

Ở mức `i`:

- Có `2^i` nút.
- Mỗi nút xử lý `n/2^i` phần tử.
- Chi phí ngoài đệ quy mỗi nút là `Θ(n/2^i)`.

Vì vậy:

\[
C_i=2^i\cdot\Theta(n/2^i)=\Theta(n)
\]

Có khoảng `log₂ n` mức trong. Tổng chi phí các mức trong là:

\[
\sum_{i=0}^{\log_2 n-1}\Theta(n)=\Theta(n\log n)
\]

Các lá có tổng chi phí `Θ(n)` nên không làm thay đổi bậc tổng. Kết luận:

\[
T(n)=\Theta(n\log n)
\]

### Trực giác

Ở mức trên, chỉ có ít bài toán con nhưng mỗi bài toán lớn. Ở mức dưới, có nhiều bài toán con nhưng mỗi bài toán nhỏ. Với merge sort, hai hiệu ứng cân bằng nhau, khiến tổng công việc ở mỗi mức giữ nguyên bậc tuyến tính.

## 4. Trường hợp thứ hai: chi phí các mức giảm dần

Nếu tổng chi phí của mỗi mức giảm theo một cấp số nhân, mức gốc và một số mức gần gốc thường chiếm phần lớn tổng. Tổng một cấp số nhân giảm được chặn bởi một hằng số nhân với số hạng đầu:

\[
g(n)+g(n)r+g(n)r^2+\cdots=\Theta(g(n))
\]

khi `0 < r < 1` và số mức đủ lớn. Nếu chi phí lá nhỏ hơn hoặc cùng bậc, tổng vẫn bị chi phối bởi mức đầu.

### Ví dụ: chi phí ngoài đệ quy bậc hai

Xét:

\[
T(n)=2T(n/2)+\Theta(n^2),\qquad T(1)=\Theta(1)
\]

Ở mức `i`, có `2^i` nút, mỗi nút có kích thước `n/2^i`. Chi phí ngoài đệ quy của một nút là `Θ((n/2^i)^2)`. Tổng chi phí mức:

\[
C_i=2^i\cdot\Theta\left((n/2^i)^2\right)
    =\Theta\left(\frac{n^2}{2^i}\right)
\]

Các mức lần lượt có chi phí:

\[
\Theta(n^2),\quad \Theta(n^2/2),\quad
\Theta(n^2/4),\quad \ldots
\]

Tổng các mức trong là một cấp số nhân giảm:

\[
\sum_{i=0}^{\log_2 n-1}\Theta(n^2/2^i)=\Theta(n^2)
\]

Số lá là `n`, mỗi lá có chi phí hằng số, nên tổng chi phí lá là `Θ(n)`. Nó nhỏ hơn `Θ(n²)`. Vì vậy:

\[
T(n)=\Theta(n^2)
\]

### Trực giác

Ở mức gốc, thuật toán thực hiện một lượng công việc rất lớn. Khi chia nhỏ, chi phí ngoài đệ quy của từng nút giảm nhanh hơn tốc độ số nút tăng. Các mức sâu hơn đóng góp ngày càng ít, nên tổng bị chi phối bởi một số mức đầu.

## 5. Trường hợp thứ ba: chi phí các mức tăng dần

Nếu tổng chi phí mỗi mức tăng theo một cấp số nhân, các mức gần lá thường chiếm phần lớn tổng. Với cấp số nhân có công bội `r > 1`:

\[
g(n)+g(n)r+\cdots+g(n)r^{L-1}
    =\Theta(g(n)r^{L-1})
\]

Tổng được quyết định bởi số hạng cuối, tức mức ngay trước lá. Chi phí các lá cũng phải được tính và thường cùng bậc với mức cuối.

### Ví dụ: bốn bài toán con, mỗi bài toán giảm một nửa

Xét:

\[
T(n)=4T(n/2)+\Theta(n),\qquad T(1)=\Theta(1)
\]

Ở mức `i`, có `4^i` nút, mỗi nút có kích thước `n/2^i` và chi phí ngoài đệ quy `Θ(n/2^i)`. Tổng chi phí mức là:

\[
C_i=4^i\cdot\Theta(n/2^i)=\Theta(n\,2^i)
\]

Các mức có chi phí:

\[
\Theta(n),\quad \Theta(2n),\quad
\Theta(4n),\quad \ldots
\]

Với `L = log₂ n`, mức cuối trước lá có chi phí:

\[
C_{L-1}=\Theta(n\,2^{L-1})=\Theta(n^2)
\]

Tổng các mức trong là cấp số nhân tăng, nên có bậc `Θ(n²)`. Số lá là:

\[
4^L=4^{\log_2 n}=n^2
\]

Mỗi lá tốn `Θ(1)`, do đó tổng chi phí lá cũng là `Θ(n²)`. Kết luận:

\[
T(n)=\Theta(n^2)
\]

### Trực giác

Ở mỗi mức, số bài toán con tăng nhanh hơn mức giảm chi phí của từng bài toán. Vì thế tổng chi phí cả mức lớn dần. Phần lớn công việc nằm ở các mức sâu, nơi có rất nhiều bài toán con nhỏ.

## 6. Nhận biết ba trường hợp bằng một công thức

Với hệ thức:

\[
T(n)=aT(n/b)+\Theta(n^d)
\]

chi phí mức `i` là:

\[
C_i=\Theta\left(a^i(n/b^i)^d\right)
    =\Theta\left(n^d(a/b^d)^i\right)
\]

Đặt `p = log_b a`. Khi đó `a = b^p`, nên công bội giữa hai mức liên tiếp là:

\[
r=\frac{a}{b^d}=b^{p-d}
\]

So sánh `d` với `p`:

| Điều kiện | Công bội `r` | Chi phí mức | Tổng chi phí điển hình |
|---|---:|---|---|
| `d = p` | `r = 1` | Bằng nhau | `Θ(n^p log n)` |
| `d > p` | `r < 1` | Giảm dần | `Θ(n^d)` |
| `d < p` | `r > 1` | Tăng dần | `Θ(n^p)` |

Đây chính là trực giác của ba trường hợp cơ bản trong định lý Master cho dạng truy hồi cân bằng với chi phí ngoài đệ quy đa thức. Khi áp dụng định lý cho hàm `f(n)` tổng quát, cần kiểm tra thêm các điều kiện của định lý, đặc biệt ở trường hợp chi phí ngoài đệ quy lớn hơn `n^p`.

## 7. Một ví dụ có chi phí mức tăng nhưng không tăng theo cấp số nhân

Không phải mọi dãy chi phí mức đều là cấp số nhân. Ví dụ, xét với `n` là lũy thừa của `2`:

\[
T(n)=T(n/2)+\Theta\left(\frac{1}{\log_2 n}\right),
\qquad T(1)=\Theta(1)
\]

Mỗi lời gọi chỉ tạo một bài toán con. Ở mức `i`, kích thước là `n/2^i`, nên chi phí mức là:

\[
C_i=\Theta\left(\frac{1}{\log_2(n/2^i)}\right)
    =\Theta\left(\frac{1}{\log_2 n-i}\right)
\]

Chi phí tăng dần khi tiến về lá. Đặt `L = log₂ n`, tổng chi phí các mức trong có dạng:

\[
\sum_{i=0}^{L-1}\frac{1}{L-i}
 =\sum_{j=1}^{L}\frac{1}{j}
 =\Theta(\log L)
 =\Theta(\log\log n)
\]

Thêm chi phí lá `Θ(1)` không làm thay đổi kết quả. Ví dụ này cho thấy khi chi phí mức không tạo cấp số nhân, ta cần tính tổng tương ứng, thay vì mặc định dùng kết luận “mức đầu” hoặc “mức cuối”.

## 8. Bảng so sánh ba dạng phân bố

| Dạng chi phí mức | Hình dạng tổng quát | Mức chi phối tổng | Cách cộng |
|---|---|---|---|
| Gần bằng nhau | `g, g, g, ..., g` | Tất cả các mức | `Θ(g × số mức)` |
| Giảm hình học | `g, gr, gr², ...`, `0 < r < 1` | Các mức đầu | `Θ(g)` |
| Tăng hình học | `g, gr, gr², ...`, `r > 1` | Các mức cuối | `Θ(g r^{L-1})` |

Số mức thường là `Θ(log n)` trong cây chia kích thước theo một tỷ lệ cố định. Tuy nhiên, nếu mỗi bước chỉ giảm kích thước đi một lượng hằng số, độ sâu có thể là `Θ(n)`. Khi đó, phải tính lại số mức và tổng chi phí; không thể tự động dùng `log n`.

## 9. Không quên chi phí của lá

Khi kết thúc phân tích các mức trong, cần tính số lá và chi phí ở mỗi lá. Với cây có `a` bài toán con tại mỗi nút và độ sâu `L`, số lá là `a^L` nếu mọi nhánh có cùng độ sâu và không dừng sớm.

Ví dụ, trong merge sort, số lá là `n`, mỗi lá tương ứng một phần tử và có chi phí hằng số. Tổng chi phí lá là `Θ(n)`, nhỏ hơn `Θ(n log n)` của các mức trộn.

Trong ví dụ `T(n)=4T(n/2)+n`, số lá là `n²`, nên chi phí lá cùng bậc với tổng các mức trong. Nếu bỏ qua lá, ta vẫn tình cờ nhận được đúng bậc trong ví dụ này, nhưng đó không phải lý do hợp lệ để bỏ chúng khỏi phép phân tích.

Nếu các nhánh dừng ở độ sâu khác nhau hoặc kích thước bài toán con không đều, số lá và chi phí lá có thể khác nhau. Khi đó, phải cộng chi phí trên cây thực tế hoặc dùng một cận phù hợp cho số nút và độ sâu.

## 10. Khi cây đệ quy không cân bằng

Công thức `C_i = a^i f(n/b^i)` dựa trên giả định mỗi mức có `a^i` nút cùng kích thước `n/b^i`. Với cây không cân bằng, các nút cùng mức có thể có kích thước khác nhau, và số nút cũng có thể thay đổi theo nhánh.

Khi đó, tổng chi phí mức `i` phải được viết:

\[
C_i=\sum_{v\in level(i)} f(size(v))
\]

Ví dụ quicksort có thể tạo hai nhánh kích thước `k` và `n-k-1`. Nếu phân hoạch cân bằng, các mức có xu hướng có tổng chi phí gần nhau và thời gian là `Θ(n log n)`. Nếu phân hoạch lệch liên tục, cây gần như một chuỗi và tổng chi phí là `Θ(n²)`.

Do đó, ba dạng phân bố chi phí mức là công cụ phân tích hữu ích, nhưng phải tính đúng kích thước và số nút thực tế ở từng mức trước khi phân loại.

## 11. Quy trình giải hệ thức bằng tổng chi phí mức

Khi giải một hệ thức truy hồi bằng cây đệ quy, hãy làm theo các bước:

1. **Viết hệ thức và trường hợp cơ sở.** Xác định số bài toán con, kích thước con và chi phí ngoài đệ quy.
2. **Xác định số nút ở mức `i`.** Với cây chia đều, đây thường là `a^i`.
3. **Xác định kích thước một nút ở mức `i`.** Với chia theo tỷ lệ `1/b`, kích thước là `n/b^i`.
4. **Tính chi phí một nút.** Thay kích thước mức hiện tại vào `f(n)`.
5. **Tính tổng chi phí mức.** Nhân chi phí một nút với số nút hoặc cộng trực tiếp nếu các nút không đồng đều.
6. **Xác định số mức.** Tìm độ sâu đến khi kích thước chạm trường hợp cơ sở.
7. **Cộng các mức.** Kiểm tra chi phí bằng nhau, giảm dần, tăng dần hay theo dạng khác; dùng tổng phù hợp.
8. **Cộng chi phí lá.** So sánh với tổng chi phí các mức trong và giữ lại phần chi phối.
9. **Nêu giả định.** Ghi rõ điều kiện chia đều, kích thước đầu vào, mô hình chi phí và trường hợp phân tích.

## 12. Những lỗi thường gặp

- **Chỉ tính chi phí một nút:** cần nhân với số nút ở mức đó để có tổng chi phí mức.
- **Nhầm chi phí nút với chi phí mức:** chi phí mỗi nút có thể giảm trong khi tổng chi phí mức vẫn bằng nhau hoặc tăng.
- **Quên số mức:** nếu các mức bằng nhau, số mức là thừa số quan trọng trong tổng.
- **Cộng cấp số nhân sai chiều:** dãy giảm bị chi phối bởi số hạng đầu; dãy tăng bị chi phối bởi số hạng cuối.
- **Bỏ qua lá:** số lá có thể nhỏ hơn, bằng hoặc lớn hơn tổng chi phí các mức trong.
- **Dùng công thức cây cân bằng cho cây lệch:** khi kích thước con khác nhau, phải cộng theo các nút thực tế.
- **Áp dụng Master thiếu điều kiện:** ba trường hợp so sánh đa thức là trực giác cho dạng chuẩn; hàm ngoài đệ quy tổng quát cần thỏa các điều kiện kỹ thuật tương ứng.

Khi đã xác định được tổng chi phí ở từng mức, việc giải nhiều hệ thức truy hồi trở thành bài toán cộng một dãy số. Nếu các mức bằng nhau, nhân chi phí một mức với số mức; nếu giảm theo hình học, tổng thường do các mức đầu quyết định; nếu tăng theo hình học, các mức gần lá thường chi phối. Luôn tính cả chi phí lá và kiểm tra cấu trúc cây trước khi đưa ra kết luận tiệm cận.
