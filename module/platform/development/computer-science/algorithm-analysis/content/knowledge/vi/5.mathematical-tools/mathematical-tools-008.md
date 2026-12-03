# Giai thừa, hệ số nhị thức và xấp xỉ Stirling

Trong phân tích thuật toán, nhiều bài toán đếm số cách chọn, sắp xếp hoặc tạo ra các cấu hình từ một tập gồm `n` phần tử. Số cấu hình có thể tăng rất nhanh: có `n!` cách sắp xếp `n` phần tử phân biệt, `2ⁿ` tập con của một tập `n` phần tử và `C(n, k)` cách chọn đúng `k` phần tử. Những con số này giúp mô tả kích thước không gian tìm kiếm, số trạng thái hoặc số trường hợp mà thuật toán phải xem xét.

Giai thừa và hệ số nhị thức là hai công cụ cơ bản để đếm các cấu hình đó. Xấp xỉ Stirling giúp hiểu tốc độ tăng của giai thừa và hệ số nhị thức khi `n` lớn, đồng thời cho phép biến các biểu thức rất lớn thành dạng logarit dễ phân tích hơn.

Trong mô-đun `COMPUTER_SCIENCE_ALGORITHM_ANALYSIS`, người học đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Các công thức trong bài này hỗ trợ phân tích thuật toán vét cạn, thuật toán tổ hợp, xác suất và giới hạn kích thước đầu vào có thể xử lý.

## 1. Giai thừa: đếm số cách sắp xếp

Với số nguyên không âm `n`, giai thừa của `n`, ký hiệu `n!`, là tích các số nguyên dương từ `1` đến `n`:

\[
n! = 1 \cdot 2 \cdot 3 \cdots n
\]

Quy ước:

\[
0! = 1
\]

Quy ước này phù hợp với cách đếm tổ hợp: có đúng một cách sắp xếp tập rỗng, đó là không thực hiện lựa chọn nào. Giai thừa cũng có định nghĩa đệ quy:

\[
n! = n \cdot (n-1)! \quad (n \geq 1)
\]

Ví dụ:

\[
5! = 5 \cdot 4 \cdot 3 \cdot 2 \cdot 1 = 120
\]

### Ý nghĩa tổ hợp

Giả sử có `n` đối tượng phân biệt và muốn sắp xếp tất cả chúng thành một hàng. Vị trí đầu tiên có `n` lựa chọn. Sau khi chọn, vị trí thứ hai còn `n - 1` lựa chọn, rồi `n - 2` lựa chọn cho vị trí tiếp theo. Nhân các số lựa chọn theo quy tắc nhân, ta được:

\[
n \cdot (n-1) \cdots 2 \cdot 1 = n!
\]

Vì thế, `n!` là số hoán vị của `n` đối tượng phân biệt. Nếu chỉ sắp xếp `k` đối tượng được chọn từ `n` đối tượng và thứ tự có ý nghĩa, số cách là:

\[
P(n,k) = \frac{n!}{(n-k)!}
\]

Ví dụ, chọn và xếp ba người trong số tám người vào ba vị trí khác nhau có:

\[
P(8,3) = 8 \cdot 7 \cdot 6 = 336
\]

### Giai thừa tăng rất nhanh

Một vài giá trị đầu tiên cho thấy tốc độ tăng:

| `n` | `n!` |
|---:|---:|
| 0 | 1 |
| 1 | 1 |
| 2 | 2 |
| 3 | 6 |
| 5 | 120 |
| 10 | 3.628.800 |
| 15 | 1.307.674.368.000 |
| 20 | 2.432.902.008.176.640.000 |

Mỗi khi tăng `n` thêm một đơn vị, giai thừa được nhân với `n + 1`. Do đó, không gian tìm kiếm gồm mọi hoán vị nhanh chóng trở nên quá lớn. Một thuật toán thử mọi thứ tự của `n` phần tử thường có số trường hợp tỷ lệ với `n!`, ngay cả khi mỗi trường hợp chỉ cần một lượng công việc đa thức.

## 2. Hệ số nhị thức: đếm số cách chọn

Hệ số nhị thức, đọc là “`n` chọn `k`”, ký hiệu:

\[
\binom{n}{k} = C(n,k) = \frac{n!}{k!(n-k)!}
\]

Với `0 ≤ k ≤ n`, đây là số tập con có đúng `k` phần tử được chọn từ tập gồm `n` phần tử phân biệt. Thứ tự chọn không quan trọng. Ví dụ, chọn ba thành viên từ một nhóm tám người có:

\[
\binom{8}{3} = \frac{8!}{3!5!} = 56
\]

Khác với hoán vị `P(n,k)`, hệ số nhị thức không phân biệt thứ tự của các phần tử được chọn. Với ba người A, B, C, các thứ tự ABC, ACB, BAC, BCA, CAB và CBA đều biểu diễn cùng một nhóm được chọn.

Nếu `k` nằm ngoài khoảng từ `0` đến `n`, ta có thể quy ước `C(n,k)=0`. Với `k=0` hoặc `k=n`, chỉ có một cách chọn: chọn tập rỗng hoặc chọn toàn bộ tập.

## 3. Các tính chất quan trọng của hệ số nhị thức

### Tính đối xứng

Chọn `k` phần tử tương đương với việc xác định `n-k` phần tử không được chọn. Vì vậy:

\[
\binom{n}{k} = \binom{n}{n-k}
\]

Tính chất này cho phép thay `k` bằng `min(k, n-k)` khi tính toán để giảm số bước.

### Quy tắc Pascal

Xét một phần tử được đánh dấu trong tập `n` phần tử. Một tập con có `k` phần tử hoặc chứa phần tử đó, hoặc không chứa nó. Nếu có chứa, ta chọn thêm `k-1` phần tử từ `n-1` phần tử còn lại; nếu không chứa, ta chọn `k` phần tử từ `n-1` phần tử. Do đó:

\[
\binom{n}{k} = \binom{n-1}{k-1} + \binom{n-1}{k}
\]

Đây là cơ sở của tam giác Pascal. Các giá trị ở hai cạnh bằng `1`, và mỗi giá trị bên trong bằng tổng hai giá trị ngay phía trên.

### Tổng các hệ số trong một hàng

Mỗi phần tử của tập `n` phần tử có hai trạng thái: được chọn hoặc không được chọn. Vì thế có `2ⁿ` tập con. Gom các tập con theo số phần tử được chọn, ta có:

\[
\sum_{k=0}^{n} \binom{n}{k} = 2^n
\]

Đồng nhất thức này cũng là khai triển nhị thức Newton của `(1 + 1)ⁿ`.

### Giá trị lớn nhất trong một hàng

Tỷ số giữa hai hệ số liên tiếp là:

\[
\frac{\binom{n}{k+1}}{\binom{n}{k}} = \frac{n-k}{k+1}
\]

Tỷ số lớn hơn hoặc bằng `1` khi `k` ở trước vùng giữa của hàng và nhỏ hơn hoặc bằng `1` sau vùng giữa. Vì vậy, hệ số lớn nhất nằm tại `k = ⌊n/2⌋` hoặc `k = ⌈n/2⌉`. Khi `n` chẵn, hai vị trí này trùng nhau.

## 4. Tính hệ số nhị thức mà không tạo các giai thừa rất lớn

Công thức dùng giai thừa rất thuận tiện để định nghĩa và chứng minh, nhưng tính riêng `n!`, `k!` và `(n-k)!` có thể tạo ra các số trung gian rất lớn. Trong chương trình, ta thường tận dụng tính đối xứng và công thức nhân từng bước.

Đặt `r = min(k, n-k)`. Có thể tính lần lượt:

\[
C(n,k) = \prod_{i=1}^{r} \frac{n-r+i}{i}
\]

Mã giả:

```python
def binomial(n, k):
    if k < 0 or k > n:
        return 0

    r = min(k, n - k)
    result = 1
    for i in range(1, r + 1):
        result = result * (n - r + i) // i
    return result
```

Ở mỗi bước, phép chia là chính xác theo số nguyên: sau bước `i`, giá trị bằng `C(n-r+i, i)`. Thuật toán thực hiện `r` vòng lặp, tức `O(min(k,n-k))` phép nhân chia theo mô hình đơn vị. Nếu các số trở nên rất lớn, chi phí thực hiện từng phép toán số nguyên cũng cần được tính theo độ dài bit.

Một cách khác là dùng quy tắc Pascal để xây dựng một phần tam giác Pascal. Nếu chỉ cần một hàng, có thể dùng mảng một chiều và cập nhật từ phải sang trái để không ghi đè giá trị của hàng trước:

```python
def binomial_row(n):
    row = [0] * (n + 1)
    row[0] = 1

    for i in range(1, n + 1):
        for k in range(i, 0, -1):
            row[k] += row[k - 1]

    return row
```

Thuật toán thực hiện `Θ(n²)` phép cộng và dùng `Θ(n)` ô nhớ. Cập nhật từ phải sang trái là điều cần thiết: nếu đi từ trái sang phải, `row[k-1]` có thể đã chứa giá trị mới của hàng hiện tại, làm sai quy tắc Pascal.

## 5. Xấp xỉ Stirling cho giai thừa

Khi `n` lớn, giá trị `n!` tăng quá nhanh để tiện tính trực tiếp hoặc ghi ra đầy đủ. Xấp xỉ Stirling mô tả giai thừa bằng một biểu thức đơn giản hơn:

\[
n! \sim \sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\quad \text{khi } n \to \infty
\]

Ký hiệu `a_n ∼ b_n` nghĩa là tỷ số `a_n/b_n` tiến tới `1` khi `n` tiến tới vô hạn. Phiên bản có thêm số hạng hiệu chỉnh là:

\[
n! = \sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\left(1 + \frac{1}{12n} + O\left(\frac{1}{n^2}\right)\right)
\]

Ở đây `e` là cơ số của logarit tự nhiên và `π` là hằng số pi. Số hạng `1/(12n)` giúp cải thiện độ chính xác khi `n` đủ lớn. Trong phân tích tiệm cận, biểu thức chính thường đã đủ để nhận ra tốc độ tăng.

### Dạng logarit

Lấy logarit tự nhiên hai vế của xấp xỉ Stirling:

\[
\ln(n!) = n\ln n - n + \frac{1}{2}\ln(2\pi n) + O\left(\frac{1}{n}\right)
\]

Do đó, số hạng chính là `n ln n`. Khi chỉ cần phân tích bậc tăng trưởng, ta thường viết:

\[
\ln(n!) = \Theta(n\log n)
\]

Đổi cơ số logarit chỉ nhân với một hằng số, nên `Θ(n log n)` không phụ thuộc việc dùng log cơ số 2 hay log tự nhiên.

Logarit đặc biệt hữu ích khi so sánh các số rất lớn. Thay vì tính trực tiếp tích của hàng nghìn số, ta cộng logarit của chúng. Ví dụ:

\[
\ln(n!) = \sum_{i=1}^{n} \ln i
\]

Cách biểu diễn này tránh tràn số khi chỉ cần so sánh độ lớn hoặc tính xác suất ở dạng log.

## 6. Dùng Stirling để xấp xỉ hệ số nhị thức

Thay các giai thừa trong công thức hệ số nhị thức bằng xấp xỉ Stirling, ta có thể ước lượng số cách chọn khi `n` lớn. Với `k = αn`, trong đó `0 < α < 1` và `α` không tiến sát hai đầu `0` hoặc `1`, ta có:

\[
\binom{n}{\alpha n} \approx
\frac{e^{nH(\alpha)}}{\sqrt{2\pi n\alpha(1-\alpha)}}
\]

Trong đó:

\[
H(\alpha) = -\alpha\ln\alpha - (1-\alpha)\ln(1-\alpha)
\]

Hàm `H(α)` thường được gọi là entropy nhị phân khi dùng logarit tự nhiên. Nó mô tả số mũ chi phối số cách chọn. Công thức xấp xỉ trên giả định `k` tăng tỷ lệ với `n`; nếu `k` cố định trong khi `n` tăng, cần dùng dạng xấp xỉ khác hoặc phân tích trực tiếp công thức tích.

### Hệ số nhị thức ở giữa hàng

Khi `n` chẵn, hệ số lớn nhất là `C(n, n/2)`. Đặt `α = 1/2` trong công thức Stirling, ta thu được:

\[
\binom{n}{n/2} \sim 2^n\sqrt{\frac{2}{\pi n}}
\]

Như vậy, số tập con có đúng một nửa số phần tử tăng gần theo `2ⁿ`, chỉ nhỏ hơn `2ⁿ` bởi một hệ số tỷ lệ với `1/√n`. Điều này giải thích vì sao việc liệt kê tất cả tập con hoặc các tập con có kích thước gần `n/2` trở nên tốn kém rất nhanh.

## 7. Giai thừa và hệ số nhị thức trong phân tích thuật toán

Các biểu thức tổ hợp thường xuất hiện khi thuật toán thử nhiều cấu hình.

| Không gian tìm kiếm | Số cấu hình | Ví dụ |
|---|---:|---|
| Mọi thứ tự của `n` phần tử phân biệt | `n!` | Thử mọi thứ tự ghé thăm `n` thành phố |
| Mọi tập con của `n` phần tử | `2ⁿ` | Chọn một tập con bất kỳ |
| Mọi tập con có đúng `k` phần tử | `C(n,k)` | Chọn `k` công việc từ `n` công việc |
| Mọi dãy gồm `k` phần tử khác nhau lấy từ `n` phần tử | `P(n,k)` | Gán `k` vị trí có thứ tự |

Nếu mỗi cấu hình cần `poly(n)` thời gian để kiểm tra, tổng thời gian có thể là `O(n! · poly(n))`, `O(2ⁿ · poly(n))` hoặc `O(C(n,k) · poly(n))`. Phần đa thức có thể nhỏ so với số cấu hình khi `n` tăng.

Stirling cho thấy:

\[
n! \approx \sqrt{2\pi n}\left(\frac{n}{e}\right)^n
\]

Vì cơ số `n/e` tăng theo `n`, giai thừa cuối cùng tăng nhanh hơn mọi hàm mũ có cơ số hằng số `c > 1`. Điều này giúp giải thích vì sao thuật toán vét cạn hoán vị thường chỉ dùng được cho đầu vào rất nhỏ.

Hệ số nhị thức cũng giúp phân tích thuật toán tìm kiếm theo số lượng lựa chọn. Nếu chỉ cần xét tập con có `k` phần tử, không gian tìm kiếm là `C(n,k)` thay vì `2ⁿ`. Khi `k` nhỏ so với `n`, sự khác biệt có thể rất lớn. Nhưng nếu `k` gần `n/2`, hệ số nhị thức lớn nhất gần `2ⁿ/√n`, nên việc giới hạn kích thước tập con chưa chắc làm bài toán dễ hơn nhiều.

## 8. Đếm cấu hình và xác suất

Giai thừa và hệ số nhị thức còn là nền tảng của xác suất rời rạc. Nếu chọn đều một tập con gồm `k` phần tử từ `n` phần tử, có `C(n,k)` kết quả đồng khả năng trong mô hình chọn đều. Xác suất một biến cố bằng số kết quả thuận lợi chia cho tổng số kết quả:

\[
P(A) = \frac{\text{số kết quả thuận lợi}}{\text{số kết quả có thể}}
\]

Ví dụ, trong một nhóm có 5 người được chọn từ 10 người, số nhóm có chứa một người cụ thể bằng `C(9,4)`, vì người đó đã được chọn và cần chọn thêm bốn người từ chín người còn lại. Tổng số nhóm là `C(10,5)`. Xác suất người đó có mặt là:

\[
P = \frac{\binom{9}{4}}{\binom{10}{5}} = \frac{1}{2}
\]

Trong phân tích thuật toán ngẫu nhiên, việc đếm số trường hợp có thể giúp xác định phân phối của số phép toán hoặc xác suất thuật toán gặp một cấu hình nhất định. Cần kiểm tra giả định đồng khả năng: nếu các kết quả không được sinh đều, không thể lấy tỷ lệ số cấu hình làm xác suất mà không điều chỉnh trọng số.

## 9. Tính toán số rất lớn và độ dài biểu diễn

Giai thừa và hệ số nhị thức có thể vượt xa miền của kiểu số nguyên máy thông thường. Nếu dùng kiểu số có độ rộng cố định, phép tính có thể tràn số và cho kết quả sai. Một số ngôn ngữ cung cấp số nguyên độ chính xác tùy ý; khi đó kết quả vẫn chính xác, nhưng phép toán không còn có chi phí hằng số theo số bit.

Từ Stirling, số bit cần để biểu diễn `n!` xấp xỉ logarit cơ số 2 của nó:

\[
\log_2(n!) = n\log_2 n - n\log_2 e + O(\log n)
\]

Do đó, `n!` cần `Θ(n log n)` bit để biểu diễn. Một thuật toán thực hiện `n` phép nhân để tính giai thừa có thể có `O(n)` phép nhân trong mô hình đơn vị, nhưng tổng chi phí bit còn phụ thuộc kích thước các toán hạng trung gian và thuật toán nhân số nguyên lớn.

Khi chỉ cần logarit của giai thừa, có thể dùng công thức Stirling hoặc hàm log-gamma của thư viện số học để tránh tạo số nguyên khổng lồ. Khi cần giá trị chính xác của hệ số nhị thức, nên dùng thuật toán số nguyên chính xác và giảm số bước bằng `min(k,n-k)`. Nếu chỉ cần xác suất rất nhỏ hoặc tích nhiều xác suất, tính trong miền log có thể tránh tràn dưới.

## 10. Những lỗi thường gặp

- **Nhầm hoán vị với tổ hợp:** `P(n,k)` tính cả thứ tự, còn `C(n,k)` không phân biệt thứ tự.
- **Quên quy ước `0! = 1`:** điều này làm sai các trường hợp biên của công thức tổ hợp.
- **Dùng Stirling như đẳng thức chính xác:** đây là xấp xỉ tiệm cận, phù hợp khi `n` lớn và cần ước lượng.
- **Áp dụng xấp xỉ hệ số nhị thức sai miền:** công thức với `k = αn` giả định `α` nằm trong khoảng bên trong `0` và `1`; trường hợp `k` cố định cần phân tích khác.
- **Bỏ qua kích thước bit:** số lần nhân không phản ánh đầy đủ chi phí khi các số trung gian ngày càng lớn.
- **Giả định mọi cấu hình đồng xác suất:** phép đếm chỉ chuyển thành xác suất trực tiếp khi mô hình chọn tạo ra các kết quả đồng khả năng.
- **Chỉ nhìn số mũ mà bỏ qua tham số:** `C(n,k)` có thể nhỏ hơn nhiều so với `2ⁿ` khi `k` nhỏ, nhưng gần `2ⁿ/√n` khi `k` ở giữa hàng.

Khi gặp biểu thức giai thừa hoặc hệ số nhị thức trong một bài toán, hãy xác định chính xác đang đếm hoán vị, tập con hay dãy có thứ tự. Sau đó dùng đồng nhất thức tổ hợp để đơn giản hóa biểu thức, dùng Stirling để hiểu tốc độ tăng khi `n` lớn và xét độ dài bit nếu chương trình phải tính các giá trị chính xác. Cách làm này giúp đánh giá đúng kích thước không gian tìm kiếm và chi phí tính toán thực tế.
