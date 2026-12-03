# Bucket sort và giả định phân bố dữ liệu

Bucket sort chia miền giá trị thành nhiều khoảng (*bucket*), phân phối từng phần tử vào bucket tương ứng, sắp xếp các phần tử bên trong mỗi bucket rồi nối các bucket theo thứ tự. Thuật toán có thể đạt thời gian kỳ vọng gần tuyến tính khi dữ liệu được phân bố tương đối đều trên miền đã chọn. Tuy nhiên, kết quả này phụ thuộc vào giả định phân bố: nếu phần lớn phần tử dồn vào một bucket, bước sắp xếp bên trong bucket có thể trở thành nút thắt và thời gian xấu nhất tăng lên bậc hai.

Trong module `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, ta phân tích thuật toán theo kích thước đầu vào, mô hình chi phí và trường hợp dữ liệu. Bài học này trình bày cách chia bucket, tính chi phí kỳ vọng và xấu nhất, hiểu vai trò của số bucket cùng phân bố dữ liệu, và chọn chiến lược sắp xếp bên trong phù hợp.

## 1. Ý tưởng của bucket sort

Giả sử có `n` giá trị số nằm trong một miền đã biết. Ta chia miền thành `m` khoảng không giao nhau theo thứ tự tăng dần. Mỗi phần tử được đưa vào bucket chứa giá trị của nó. Sau khi sắp xếp riêng từng bucket, ta nối nội dung bucket thứ `0`, `1`, ..., `m-1`.

Quy trình có bốn giai đoạn:

1. **Tạo bucket:** Khởi tạo `m` vùng chứa rỗng.
2. **Phân phối:** Duyệt `n` phần tử và thêm mỗi phần tử vào bucket phù hợp.
3. **Sắp xếp nội bộ:** Sắp xếp các phần tử trong từng bucket.
4. **Thu thập:** Nối các bucket theo thứ tự chỉ số để tạo dãy đã sắp xếp.

Nếu các bucket có kích thước nhỏ, tổng chi phí sắp xếp nội bộ có thể thấp. Nếu một bucket chứa gần như toàn bộ `n` phần tử, thuật toán sắp xếp nội bộ phải xử lý một bài toán lớn và lợi ích của việc chia bucket gần như biến mất.

## 2. Ánh xạ giá trị vào bucket

Trường hợp minh họa thường gặp là các giá trị thực `x` nằm trong đoạn `[0,1)`. Với `m` bucket có độ rộng bằng nhau, bucket của `x` được xác định bởi:

\[
index(x)=\lfloor mx\rfloor.
\]

Vì `0≤x<1`, chỉ số nằm trong `0,...,m-1`.

Ví dụ với `m=5`:

| Khoảng giá trị | Chỉ số bucket |
|---|---:|
| `[0,0.2)` | 0 |
| `[0.2,0.4)` | 1 |
| `[0.4,0.6)` | 2 |
| `[0.6,0.8)` | 3 |
| `[0.8,1)` | 4 |

Giá trị `0.37` vào bucket `1`; `0.81` vào bucket `4`; `0.20` vào bucket `1` vì đầu trái của khoảng được tính vào bucket đó.

### 2.1. Tránh chỉ số vượt miền

Nếu dữ liệu có thể chứa đúng `1`, công thức `floor(m*x)` trả về `m`, vượt chỉ số cuối. Cần xác định miền đầu vào chính xác. Có thể:

- Quy định dữ liệu thuộc `[0,1)`.
- Dùng miền đóng `[0,1]` và ánh xạ riêng giá trị `1` vào bucket cuối.
- Tổng quát hóa bằng cách chặn chỉ số trong `[0,m-1]` sau khi kiểm tra giá trị có hợp lệ.

Không nên âm thầm chặn các giá trị ngoài miền nếu việc đó làm thay đổi thứ tự hoặc ý nghĩa dữ liệu.

### 2.2. Miền tổng quát `[L,U)`

Với `L<U`, ta có thể chuẩn hóa giá trị về `[0,1)`:

\[
index(x)=\left\lfloor m\frac{x-L}{U-L}\right\rfloor.
\]

Phép ánh xạ này cần xử lý chính xác các biên `L`, `U`, sai số số thực và trường hợp `U-L` quá lớn hoặc quá nhỏ trong kiểu số đang dùng. Nếu miền là `[L,U]`, giá trị `U` cần được đưa vào bucket cuối.

Với số nguyên trong một miền hữu hạn, có thể dùng bucket theo khoảng nguyên. Nếu mọi giá trị là số nguyên trong `[L,U]` và chọn `m=U-L+1`, mỗi bucket chứa một giá trị; khi đó cách làm gần với counting sort. Bucket sort thường hữu ích hơn khi mỗi bucket chứa một khoảng giá trị và ta tận dụng phân bố để giữ số phần tử trong mỗi khoảng nhỏ.

## 3. Mã giả cơ bản

Một phiên bản bucket sort cho số thực trong `[0,1)`:

```text
BUCKET-SORT(A, n, m):
    create m empty buckets B[0 .. m - 1]

    for each x in A:
        if x < 0 or x >= 1:
            report invalid input
        k = floor(m * x)
        append x to B[k]

    for k = 0 to m - 1:
        sort B[k] using insertion sort

    output = empty array
    for k = 0 to m - 1:
        append all elements of B[k] to output

    return output
```

Việc kiểm tra miền đầu vào giúp bảo đảm chỉ số bucket hợp lệ. Nếu đầu vào đã được cam kết nằm trong `[0,1)`, bước kiểm tra có thể được lược bỏ trong cài đặt, nhưng giả định phải được ghi rõ.

Bucket sort không bắt buộc dùng insertion sort. Có thể chọn một thuật toán sắp xếp khác bên trong mỗi bucket. Lựa chọn đó ảnh hưởng trực tiếp đến cận xấu nhất và kỳ vọng của toàn thuật toán.

## 4. Phân tích chi phí tổng quát

Gọi `n_i` là số phần tử trong bucket thứ `i`, với:

\[
\sum_{i=0}^{m-1}n_i=n.
\]

Nếu tạo `m` bucket tốn `Θ(m)`, phân phối `n` phần tử tốn `Θ(n)`, và sắp xếp bucket `i` bằng insertion sort có chi phí `O(n_i^2)`, thì tổng thời gian có cận:

\[
T(n,m)=O\left(m+n+\sum_{i=0}^{m-1}n_i^2\right).
\]

Giai đoạn nối bucket cần `Θ(n+m)` nếu phải duyệt cả `m` bucket và sao chép `n` phần tử. Thành phần `m` đã được tính trong biểu thức tổng quát.

Biểu thức `Σ n_i²` cho thấy phân bố dữ liệu quyết định chi phí sắp xếp nội bộ. Tổng này nhỏ khi phần tử được trải đều; nó lớn khi nhiều phần tử tập trung vào một vài bucket.

## 5. Vì sao phân bố đều cho thời gian kỳ vọng gần tuyến tính?

Giả sử:

- Các phần tử được lấy độc lập từ phân bố đều trên `[0,1)`.
- Các bucket có độ rộng bằng nhau.
- Số bucket `m` được chọn cùng bậc với `n`.
- Mỗi bucket được sắp xếp bằng insertion sort.

Với phân bố đều, xác suất một phần tử rơi vào một bucket cụ thể là `1/m`. Số phần tử kỳ vọng trong mỗi bucket là:

\[
E[n_i]=\frac nm.
\]

Nếu chọn `m=n`, số phần tử kỳ vọng trong mỗi bucket là `1`. Tuy nhiên, chỉ biết số phần tử kỳ vọng không đủ để kết luận tổng chi phí sắp xếp. Ta cần tính kỳ vọng của tổng bình phương kích thước bucket.

### 5.1. Kỳ vọng của tổng bình phương kích thước

Ta có:

\[
\sum_{i=0}^{m-1}n_i^2
=n+2\sum_{i=0}^{m-1}\binom{n_i}{2}.
\]

Đẳng thức này đúng vì `n_i²=n_i+2·C(n_i,2)` và tổng `n_i` bằng `n`.

Với một cặp phần tử bất kỳ, xác suất cả hai rơi vào cùng một bucket là `1/m` dưới giả định phân bố đều độc lập. Có `C(n,2)` cặp, nên:

\[
E\left[\sum_i\binom{n_i}{2}\right]
=\binom n2\frac1m.
\]

Do đó:

\[
E\left[\sum_i n_i^2\right]
=n+\frac{n(n-1)}m.
\]

Suy ra thời gian kỳ vọng với insertion sort bên trong có cận:

\[
E[T(n,m)]=O\left(m+n+\frac{n^2}{m}\right).
\]

Khi `m=Θ(n)`, biểu thức trở thành `O(n)`. Phần tạo bucket, phân phối và thu thập đã có chi phí tuyến tính, nên bucket sort có thời gian kỳ vọng `Θ(n)` trong mô hình và giả định này.

### 5.2. Số bucket ảnh hưởng như thế nào?

Biểu thức:

\[
m+n+\frac{n^2}{m}
\]

cho thấy hai xu hướng:

- Tăng `m` làm chi phí tạo và duyệt bucket tăng.
- Tăng `m` làm số phần tử kỳ vọng trong mỗi bucket giảm, nhờ đó giảm chi phí sắp xếp nội bộ.

Trong mô hình đều đơn giản, chọn `m=Θ(n)` cân bằng hai phần và cho thời gian kỳ vọng tuyến tính. Nếu chọn `m` nhỏ hơn nhiều so với `n`, các bucket đông hơn và chi phí sắp xếp tăng. Nếu chọn `m` quá lớn, chi phí khởi tạo và duyệt nhiều bucket rỗng có thể chi phối.

## 6. Ví dụ cụ thể với dữ liệu đều

Giả sử có `n=8` giá trị trong `[0,1)`:

```text
A = [0.78, 0.12, 0.44, 0.91, 0.33, 0.57, 0.21, 0.68]
```

Chọn `m=4`, mỗi bucket có độ rộng `0.25`:

| Bucket | Khoảng | Phần tử sau phân phối |
|---:|---|---|
| 0 | `[0,0.25)` | `0.12, 0.21` |
| 1 | `[0.25,0.5)` | `0.44, 0.33` |
| 2 | `[0.5,0.75)` | `0.57, 0.68` |
| 3 | `[0.75,1)` | `0.78, 0.91` |

Sau khi sắp xếp từng bucket:

```text
B[0] = [0.12, 0.21]
B[1] = [0.33, 0.44]
B[2] = [0.57, 0.68]
B[3] = [0.78, 0.91]
```

Nối các bucket theo chỉ số tạo ra:

```text
[0.12, 0.21, 0.33, 0.44, 0.57, 0.68, 0.78, 0.91]
```

Vì mọi giá trị trong bucket có chỉ số nhỏ hơn đều không lớn hơn giá trị trong bucket có chỉ số lớn hơn, chỉ cần sắp xếp bên trong từng bucket rồi nối theo thứ tự là đủ.

## 7. Khi dữ liệu lệch: thời gian xấu nhất có thể là bậc hai

Bucket sort không bảo đảm dữ liệu luôn được phân bố đều. Nếu mọi phần tử cùng rơi vào một bucket, kích thước bucket đó bằng `n`:

\[
n_0=n,\qquad n_1=\cdots=n_{m-1}=0.
\]

Khi sắp xếp bucket lớn bằng insertion sort, chi phí có thể là:

\[
\Theta(n^2).
\]

Do đó, thời gian xấu nhất của phiên bản dùng insertion sort là:

\[
T_{worst}(n,m)=O(m+n+n^2).
\]

Nếu `m=O(n²)` hoặc `m=Θ(n)`, cận này là `O(n²)`; trong trường hợp tất cả phần tử nằm cùng bucket và insertion sort thực sự thực hiện bậc hai thao tác, thời gian là `Θ(n²)`.

Điều này không mâu thuẫn với thời gian kỳ vọng `Θ(n)` dưới phân bố đều. Hai kết luận dùng hai mô hình đầu vào khác nhau:

- **Kỳ vọng:** Lấy trung bình theo phân bố xác suất đã nêu.
- **Xấu nhất:** Xét đầu vào hợp lệ bất lợi nhất, bất kể nó có xác suất thấp hay không.

Không được trình bày thời gian kỳ vọng tuyến tính như một bảo đảm cho mọi đầu vào.

## 8. Phân bố không đều và xác suất bucket

Giả sử xác suất một phần tử rơi vào bucket `i` là `p_i`, với:

\[
\sum_{i=0}^{m-1}p_i=1.
\]

Nếu các phần tử được lấy độc lập theo cùng phân bố, số phần tử kỳ vọng trong bucket `i` là `np_i`. Với một cặp phần tử, xác suất cùng rơi vào bucket `i` là `p_i²`. Do đó:

\[
E\left[\sum_i n_i^2\right]
=n+n(n-1)\sum_i p_i^2.
\]

Với insertion sort, thời gian kỳ vọng có dạng:

\[
E[T]=O\left(m+n+n^2\sum_i p_i^2\right).
\]

Nếu phân bố đều, `p_i=1/m`, nên `Σp_i²=1/m` và ta thu lại công thức ở phần trước. Nếu xác suất tập trung vào một số ít bucket, tổng `Σp_i²` lớn hơn và chi phí kỳ vọng tăng.

### 8.1. Ví dụ: một bucket nhận phần lớn dữ liệu

Giả sử có một bucket nhận xác suất `0.8`, các bucket còn lại chia nhau `0.2`. Khi đó:

\[
\sum_i p_i^2\ge0.8^2=0.64.
\]

Thành phần kỳ vọng do các cặp cùng bucket có bậc `Θ(n²)`. Việc có nhiều bucket không giúp được nhiều nếu phân bố thực tế dồn phần lớn phần tử vào một vùng.

### 8.2. Biết phân bố có thể thiết kế ranh giới tốt hơn

Nếu phân bố dữ liệu đã biết, có thể chọn ranh giới bucket theo các phân vị (*quantiles*) để mỗi bucket có xác suất nhận phần tử gần bằng nhau. Mục tiêu là làm các `p_i` gần `1/m`, từ đó giảm `Σp_i²`.

Tuy nhiên, việc ước lượng phân bố và tìm ranh giới cũng có chi phí. Nếu phân bố thay đổi theo thời gian hoặc khác với mẫu dùng để thiết kế bucket, số phần tử thực tế có thể lệch mạnh. Một thiết kế tốt cần xét cả chi phí tiền xử lý, chi phí cập nhật ranh giới và tính đại diện của dữ liệu quan sát.

## 9. Chọn thuật toán sắp xếp bên trong bucket

Chi phí tổng thể phụ thuộc thuật toán dùng để sắp xếp mỗi bucket.

### 9.1. Insertion sort

Insertion sort đơn giản và hiệu quả khi mỗi bucket rất nhỏ hoặc gần như đã có thứ tự. Với bucket có `n_i` phần tử:

- Best-case: `Θ(n_i)` khi dữ liệu đã tăng dần.
- Worst-case: `Θ(n_i²)` khi dữ liệu ở thứ tự ngược.

Ưu điểm là không cần nhiều bộ nhớ phụ, dễ cài đặt và có thể ổn định nếu chỉ dịch phần tử có khóa lớn hơn khóa đang chèn.

### 9.2. Merge sort hoặc heap sort

Nếu cần bảo đảm cận `O(n_i log n_i)` cho mỗi bucket, có thể dùng merge sort hoặc heap sort. Khi đó:

\[
T(n)=O\left(m+n+\sum_i n_i\log n_i\right).
\]

Vì `n_i≤n`, ta có:

\[
\sum_i n_i\log n_i\le n\log n,
\]

nên tổng có cận `O(m+n log n)`. Cận này tránh trường hợp một bucket làm insertion sort mất bậc hai, nhưng cũng có thể làm mất lợi thế tuyến tính kỳ vọng của bucket sort khi các bucket nhỏ và phân bố tốt.

### 9.3. Dùng thuật toán thích nghi

Một cài đặt có thể dùng insertion sort cho bucket nhỏ và chuyển sang một thuật toán có cận xấu nhất tốt hơn khi bucket vượt ngưỡng. Cách này cân bằng hằng số thực tế và bảo đảm thời gian. Khi phân tích, phải tính chi phí của từng loại bucket và chi phí chuyển chiến lược; không thể giữ nguyên kết luận của phiên bản chỉ dùng insertion sort.

## 10. Ổn định và sắp xếp bản ghi

Nếu phần tử là bản ghi có khóa, bucket sort cần xác định có phải giữ thứ tự tương đối của các bản ghi có khóa bằng nhau hay không.

Ví dụ:

```text
[(0.4, "A"), (0.2, "B"), (0.4, "C")]
```

Nếu thuật toán ổn định, hai bản ghi khóa `0.4` phải xuất hiện theo thứ tự `A` trước `C` sau khi sắp xếp.

Để duy trì ổn định:

- Phân phối phần tử theo thứ tự xuất hiện trong đầu vào.
- Dùng thuật toán sắp xếp nội bộ ổn định.
- Thu thập bucket theo thứ tự tăng dần và giữ thứ tự trong bucket.

Insertion sort có thể ổn định nếu khi chèn chỉ dịch các phần tử có khóa lớn hơn, không dịch phần tử có khóa bằng nhau qua nhau. Merge sort cũng có thể được cài đặt ổn định bằng cách ưu tiên phần tử bên trái khi hai khóa bằng nhau. Heap sort thông thường không ổn định.

Nếu không yêu cầu ổn định, có thể chọn thuật toán nội bộ khác. Tính ổn định là thuộc tính của toàn bộ quy trình, không chỉ của thao tác phân phối bucket.

## 11. Bộ nhớ của bucket sort

Với `m` bucket và `n` phần tử, một cài đặt phổ biến cần:

- `Θ(m)` tham chiếu hoặc đối tượng bucket.
- `Θ(n)` chỗ chứa phần tử trong các bucket.
- Bộ nhớ phụ của thuật toán sắp xếp nội bộ.
- Có thể thêm `Θ(n)` cho mảng đầu ra nếu cần tạo kết quả riêng.

Do đó, bộ nhớ thường là `Θ(n+m)` ngoài đầu vào, cộng phần phụ trội của thuật toán sắp xếp nội bộ. Nếu dùng merge sort cho các bucket và giữ các vùng tạm, cần tính thêm bộ nhớ của các vùng đó.

Khi `m=Θ(n)`, bộ nhớ bucket và phần tử là `Θ(n)`. Khi `m` rất lớn so với `n`, việc tạo nhiều bucket rỗng có thể lãng phí bộ nhớ. Khi `m` quá nhỏ, bộ nhớ bucket giảm nhưng chi phí sắp xếp nội bộ tăng.

## 12. Chọn số bucket

Số bucket là một tham số thiết kế, không phải lúc nào cũng phải bằng `n`. Một số lựa chọn:

- `m=Θ(n)`: thường phù hợp với mô hình dữ liệu độc lập, phân bố đều và insertion sort nội bộ.
- `m<n`: giảm chi phí tạo bucket nhưng làm số phần tử kỳ vọng trong mỗi bucket tăng.
- `m>n`: có thể giảm va chạm bucket nhưng tăng số bucket rỗng và chi phí khởi tạo/duyệt.

Trong mô hình phân bố đều và insertion sort, cận kỳ vọng:

\[
O\left(m+n+\frac{n^2}{m}\right)
\]

đạt bậc tuyến tính khi `m=Θ(n)`. Trong thực tế, lựa chọn `m` còn phụ thuộc dung lượng bộ nhớ, chi phí cấp phát bucket, độ rộng miền và phân bố quan sát được.

Không nên tăng số bucket vô hạn để cố giảm kích thước mỗi bucket. Khi `m` quá lớn, chi phí tạo, khởi tạo và duyệt bucket rỗng có thể vượt lợi ích thu được.

## 13. Miền dữ liệu và biến thể triển khai

### 13.1. Dữ liệu âm hoặc miền số bất kỳ

Với dữ liệu trong `[L,U)`, chuẩn hóa theo công thức ở mục 2.2. Nếu dữ liệu chứa số âm, không thể dùng trực tiếp `floor(m*x)` của miền `[0,1)`; cần dịch và co giãn miền. Nếu miền không bị chặn hoặc có ngoại lệ rất lớn, cần một chiến lược phân vùng khác.

### 13.2. Giá trị trùng nhau

Các giá trị bằng nhau luôn được ánh xạ vào cùng một bucket nếu hàm ánh xạ xác định. Một bucket chứa nhiều giá trị trùng có thể được xử lý hiệu quả nếu thuật toán nội bộ nhận diện và gom nhóm giá trị bằng nhau; nhưng nếu vẫn dùng insertion sort theo cách thông thường, phân tích chi phí phụ thuộc thứ tự và cách so sánh.

### 13.3. Số thực và độ chính xác

Phép tính `floor(m*x)` có thể bị ảnh hưởng bởi biểu diễn số thực dấu phẩy động. Giá trị gần ranh giới có thể được ánh xạ sang bucket kề bên do sai số làm tròn. Điều này không nhất thiết làm sai thứ tự nếu ranh giới và so sánh khóa nhất quán, nhưng có thể làm thay đổi phân bố bucket.

Với yêu cầu chính xác cao, có thể dùng biểu diễn số nguyên đã chuẩn hóa, số thập phân chính xác hoặc hàm phân bucket được thiết kế theo miền dữ liệu. Cần bảo đảm mọi giá trị đều được ánh xạ vào một bucket hợp lệ và phép so sánh cuối cùng dùng cùng quy tắc thứ tự.

## 14. So sánh với counting sort và comparison sort

Bucket sort và counting sort đều khai thác thông tin về miền giá trị, nhưng cách sử dụng miền khác nhau:

- Counting sort đếm tần suất của từng giá trị rời rạc trong một miền nguyên hữu hạn.
- Bucket sort chia miền thành các khoảng; mỗi khoảng có thể chứa nhiều giá trị khác nhau và cần sắp xếp nội bộ.
- Comparison sort dựa trên so sánh giữa các phần tử và không cần giả định phân bố số học cụ thể.

Với dữ liệu phân bố phù hợp, bucket sort có thể đạt thời gian kỳ vọng `Θ(n)`. Nếu không có giả định phân bố, không thể coi cận này là bảo đảm chung. Một comparison sort như merge sort có cận `Θ(n log n)` trong worst-case và áp dụng rộng hơn cho khóa có thứ tự.

## 15. Ví dụ tính thời gian kỳ vọng và xấu nhất

Giả sử `n=1000`, `m=1000` và dữ liệu độc lập, phân bố đều trên `[0,1)`. Số phần tử kỳ vọng mỗi bucket là `1`. Theo công thức:

\[
E\left[\sum_i n_i^2\right]
=n+\frac{n(n-1)}m
=1000+999
=1999.
\]

Tổng chi phí sắp xếp nội bộ kỳ vọng có bậc tuyến tính theo `n`; cộng phân phối và thu thập vẫn cho thời gian kỳ vọng `Θ(n)`.

Ngược lại, nếu cả 1000 phần tử cùng rơi vào một bucket, insertion sort có thể thực hiện số phép so sánh và dịch chuyển tỷ lệ với:

\[
\frac{1000\cdot999}{2}=499500,
\]

trong khi các bucket còn lại rỗng. Với `n` tổng quát, số thao tác này là `Θ(n²)`. Một cận kỳ vọng tuyến tính không loại bỏ trường hợp xấu nhất đó.

## 16. Quy trình đánh giá bucket sort

Khi quyết định dùng bucket sort, hãy kiểm tra:

1. **Miền giá trị:** Có biết cận dưới, cận trên và quy tắc ánh xạ không?
2. **Độ rộng miền:** Các bucket có khoảng giá trị hợp lý không?
3. **Phân bố:** Dữ liệu có độc lập, gần đều hoặc có mật độ bị chặn không? Giả định dựa trên đặc tả hay chỉ là quan sát mẫu?
4. **Số bucket:** `m` có cân bằng chi phí khởi tạo và kích thước bucket không?
5. **Thuật toán nội bộ:** Dùng insertion sort, merge sort hay chiến lược thích nghi? Cận xấu nhất là gì?
6. **Ổn định:** Có cần giữ thứ tự của các bản ghi cùng khóa không?
7. **Bộ nhớ:** Có tính cả bucket rỗng, vùng chứa phần tử và mảng đầu ra không?
8. **Biên và số thực:** Có xử lý đúng giá trị bằng cận trên, giá trị âm và sai số không?
9. **Loại bảo đảm:** Kết luận là best-case, expected-case hay worst-case?
10. **Kiểm tra dữ liệu thực:** Đo phân bố bucket và kích thước bucket lớn nhất trên dữ liệu đại diện, đồng thời giữ một chiến lược an toàn khi phân bố lệch.

## 17. Những lỗi thường gặp

- **Khẳng định bucket sort luôn là `O(n)`:** Cận tuyến tính phụ thuộc phân bố và số bucket; worst-case có thể là `Θ(n²)` với insertion sort.
- **Chỉ nhìn số phần tử kỳ vọng mỗi bucket:** Cần phân tích `E[Σ n_i²]`, không chỉ `E[n_i]`.
- **Giả định dữ liệu đều mà không nêu rõ:** Nếu dữ liệu lệch, số phần tử trong bucket có thể tập trung.
- **Chọn `m=n` như quy tắc bắt buộc:** Đây là lựa chọn phù hợp với một số mô hình, không phải mọi phân bố.
- **Bỏ chi phí tạo và duyệt bucket:** Khi `m` lớn, chi phí `Θ(m)` có thể đáng kể.
- **Không kiểm tra cận trên miền:** `x=1` có thể tạo chỉ số `m` nếu dùng `floor(m*x)`.
- **Quên chi phí sắp xếp nội bộ:** Phân phối nhanh không bảo đảm tổng thời gian nhanh.
- **Dùng insertion sort cho bucket quá lớn mà không có phương án dự phòng:** Một bucket đông có thể tạo chi phí bậc hai.
- **Tuyên bố ổn định chỉ vì phân phối theo thứ tự đầu vào:** Thuật toán nội bộ cũng phải ổn định.
- **Bỏ qua bộ nhớ của bucket rỗng và đầu ra:** Số bucket ảnh hưởng bộ nhớ ngay cả khi ít phần tử được lưu.
- **Đồng nhất kỳ vọng với worst-case:** Hai kết luận dùng hai cách lượng hóa đầu vào khác nhau.

## 18. Kết luận

Bucket sort phân chia miền giá trị thành các khoảng, phân phối phần tử vào từng bucket, sắp xếp nội bộ rồi nối theo thứ tự bucket. Với dữ liệu độc lập và phân bố đều, chọn `m=Θ(n)` và dùng insertion sort có thể cho thời gian kỳ vọng `Θ(n)`, vì kỳ vọng của tổng bình phương kích thước bucket là `Θ(n)`. Tuy nhiên, nếu dữ liệu tập trung vào một bucket, phiên bản insertion sort có thể mất `Θ(n²)`.

Khi đánh giá bucket sort, cần nêu rõ miền giá trị, cách ánh xạ, số bucket, phân bố xác suất và thuật toán sắp xếp nội bộ. Hãy phân biệt thời gian kỳ vọng với cận xấu nhất, tính cả chi phí tạo bucket và bộ nhớ, đồng thời kiểm tra các giá trị biên. Bucket sort phù hợp khi có thông tin đáng tin cậy về miền và phân bố dữ liệu; nếu không có giả định đó, nên chọn hoặc bổ sung một chiến lược có bảo đảm xấu nhất rõ ràng.
