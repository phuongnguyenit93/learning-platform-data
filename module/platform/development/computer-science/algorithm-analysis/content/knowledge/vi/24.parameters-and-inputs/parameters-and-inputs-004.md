# Số giá trị phân biệt, mức trùng khóa và phân bố tần suất

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Tham số và dữ liệu**. Kích thước đầu vào n thường chưa đủ để mô tả chi phí của một thuật toán. Hai mảng có cùng n phần tử có thể rất khác nhau: mảng thứ nhất chứa toàn giá trị khác nhau, mảng thứ hai chỉ chứa một vài giá trị lặp lại hàng nghìn lần. Các thuật toán sắp xếp, tìm kiếm, đếm tần suất, loại trùng và băm có thể phản ứng khác nhau trước hai cấu trúc dữ liệu đó.

Ta bổ sung các tham số:

- **d:** số giá trị phân biệt trong đầu vào.
- **f_i:** số lần xuất hiện của giá trị phân biệt thứ i.
- **f_max:** tần suất lớn nhất của một giá trị.
- **n−d:** số phần tử dư do trùng lặp, tính sau một bản đại diện cho mỗi giá trị.
- **H:** entropy thực nghiệm của phân bố tần suất.
- **q:** số đoạn liên tiếp (run) có giá trị bằng nhau trong thứ tự đầu vào.

Các tham số này mô tả những khía cạnh khác nhau. Chỉ biết d chưa đủ để biết mức tập trung của tần suất; chỉ biết tần suất cũng chưa mô tả thứ tự phần tử trong mảng. Phân tích tốt cần xác định tham số nào thực sự ảnh hưởng đến thuật toán và không thay thế một giả định bằng một tham số khác.

## 1. Mô hình đầu vào: số phần tử và số giá trị phân biệt

Xét một dãy đầu vào:

\[
A=(a_1,a_2,\ldots,a_n)
\]

Giả sử n ≥ 1. Gọi tập các giá trị khác nhau xuất hiện trong A là:

\[
V(A)=\{v_1,v_2,\ldots,v_d\}
\]

Khi đó:

\[
1\leq d\leq n
\]

Số d là **cardinality** của tập giá trị trong đầu vào, tức số giá trị phân biệt thực sự xuất hiện.

Với mỗi giá trị v_i, định nghĩa tần suất:

\[
f_i=\left|\{j:a_j=v_i\}\right|
\]

Mỗi f_i là số nguyên dương và:

\[
\boxed{\sum_{i=1}^{d}f_i=n}
\]

Ta có thể sắp các tần suất theo thứ tự giảm dần:

\[
f_1\geq f_2\geq\cdots\geq f_d\geq1
\]

Thứ tự này chỉ phục vụ mô tả phân bố; chỉ số i không nhất thiết là thứ tự giá trị khóa.

### 1.1. Hai trường hợp biên

**Tất cả giá trị đều khác nhau:**

\[
d=n,\qquad f_i=1\ \text{với mọi i}
\]

Không có khóa trùng. Đây là trường hợp đầu vào có số giá trị phân biệt lớn nhất.

**Tất cả giá trị đều bằng nhau:**

\[
d=1,\qquad f_1=n
\]

Mọi phần tử cùng một khóa. Đây là trường hợp trùng lặp cực đại.

Giữa hai đầu mút là nhiều phân bố khác nhau. Ví dụ n = 10 có thể có d = 3 với tần suất (6, 3, 1), (4, 4, 2) hoặc (8, 1, 1). Cả ba đều có cùng n và d nhưng mức tập trung khác nhau.

### 1.2. Tỷ lệ giá trị phân biệt

Với n > 0, định nghĩa tỷ lệ giá trị phân biệt:

\[
\rho=\frac dn
\]

Ta có \(1/n\leq\rho\leq1\).

- \(\rho=1\): mọi phần tử khác nhau.
- \(\rho\) gần 1: ít trùng lặp.
- \(\rho\) nhỏ: nhiều phần tử lặp lại.
- \(\rho=1/n\): mọi phần tử bằng nhau.

Tỷ lệ trùng lặp theo cách đếm phần tử dư là:

\[
\frac{n-d}{n}=1-\rho
\]

Cần nói rõ cách định nghĩa “tỷ lệ trùng”. Đại lượng trên đếm số bản sao dư sau khi giữ một đại diện cho mỗi giá trị; nó không phải xác suất một cặp vị trí bất kỳ có cùng giá trị.

### 1.3. Số phần tử dư do trùng lặp

Nếu giữ một bản đại diện của mỗi giá trị phân biệt, số phần tử còn lại là:

\[
D=n-d
\]

D là số phần tử dư. Nó bằng 0 khi tất cả giá trị khác nhau và bằng n−1 khi mọi phần tử bằng nhau.

D có ích khi ước lượng số bản ghi có thể loại bỏ trong một bước deduplication, nhưng không cho biết bản sao tập trung ở một khóa hay phân bố đều trên nhiều khóa.

## 2. Mô tả mức tập trung của phân bố tần suất

Số giá trị phân biệt d cho biết có bao nhiêu khóa khác nhau, nhưng không cho biết mỗi khóa xuất hiện bao nhiêu lần. Ta cần thêm các thống kê của vector tần suất.

### 2.1. Tần suất lớn nhất

Định nghĩa:

\[
f_{\max}=\max_{1\leq i\leq d}f_i
\]

f_max cho biết một giá trị phổ biến nhất xuất hiện bao nhiêu lần.

- Nếu \(f_{\max}=1\), tất cả giá trị đều khác nhau.
- Nếu \(f_{\max}\) gần n, một khóa chiếm phần lớn đầu vào.
- Nếu \(f_{\max}\) gần n/d, phân bố có xu hướng cân bằng.

Tuy nhiên, f_max một mình cũng chưa mô tả toàn bộ phân bố. Hai đầu vào có cùng n, d và f_max vẫn có thể phân bổ phần tần suất còn lại khác nhau.

### 2.2. Số cặp vị trí có giá trị bằng nhau

Với một giá trị xuất hiện f_i lần, số cặp vị trí cùng mang giá trị đó là:

\[
\binom{f_i}{2}=\frac{f_i(f_i-1)}2
\]

Cộng qua mọi giá trị:

\[
\boxed{
P_{\mathrm{equal}}=\sum_{i=1}^{d}\binom{f_i}{2}
}
\]

Đây là số cặp vị trí trong mảng có khóa bằng nhau.

Nếu chọn ngẫu nhiên một cặp vị trí khác nhau trong n vị trí, xác suất hai giá trị bằng nhau là:

\[
P(\text{hai vị trí có cùng giá trị})
=\frac{P_{\mathrm{equal}}}{\binom n2}
\]

với n ≥ 2.

Đại lượng này phản ánh mức trùng lặp theo cặp. Nó tăng nhanh khi một vài khóa có tần suất lớn.

### 2.3. Tổng bình phương tần suất

Đặt:

\[
S_2=\sum_{i=1}^{d}f_i^2
\]

Vì \(f_i^2=f_i+2\binom{f_i}{2}\), nên:

\[
\boxed{S_2=n+2P_{\mathrm{equal}}}
\]

S₂ có thể dùng để phân tích số cặp cùng khóa, một số cấu trúc bucket và các phép tính xác suất. Nó nhạy với những khóa xuất hiện rất nhiều lần vì bình phương làm trọng số của tần suất lớn tăng mạnh.

### 2.4. Entropy thực nghiệm

Đặt:

\[
p_i=\frac{f_i}{n}
\]

Đây là tỷ lệ xuất hiện thực nghiệm của giá trị v_i. Entropy Shannon theo log cơ số 2:

\[
\boxed{
H=-\sum_{i=1}^{d}p_i\log_2p_i
}
\]

Entropy đo mức phân tán của xác suất trên các giá trị:

- Nếu mọi giá trị đều khác nhau, mỗi \(p_i=1/n\), nên \(H=\log_2n\).
- Nếu mọi phần tử bằng nhau, chỉ có một giá trị với p₁ = 1, nên H = 0.
- Với d giá trị, \(0\leq H\leq\log_2d\).
- Với d cố định, entropy đạt cực đại khi các tần suất cân bằng nhất có thể.

Entropy hữu ích khi chi phí liên quan đến độ bất định hoặc mã hóa theo tần suất. Nó không thay thế d, f_max hay S₂; các đại lượng này đo các khía cạnh khác nhau.

### 2.5. Số giá trị hiệu dụng

Có thể định nghĩa số giá trị hiệu dụng theo entropy:

\[
d_{\mathrm{eff}}=2^H
\]

Ta có \(1\leq d_{\mathrm{eff}}\leq d\). Khi tần suất cân bằng, d_eff gần d; khi một vài giá trị chiếm ưu thế, d_eff nhỏ hơn d.

Đây là một cách tóm tắt mức phân tán, không phải số lượng khóa phân biệt thực tế. d vẫn là số giá trị duy nhất chính xác.

## 3. Cùng n và d nhưng phân bố khác nhau

Xét hai mảng có n = 12 và d = 4.

| Thống kê | Phân bố A | Phân bố B |
|---|---:|---:|
| Tần suất | (3, 3, 3, 3) | (9, 1, 1, 1) |
| Số giá trị phân biệt d | 4 | 4 |
| Tần suất lớn nhất | 3 | 9 |
| Số phần tử dư n−d | 8 | 8 |
| Số cặp bằng nhau | 12 | 36 |
| Entropy (bit, xấp xỉ) | 2,000 | 1,208 |

Hai đầu vào có cùng kích thước, cùng số khóa phân biệt và cùng số phần tử dư. Nhưng phân bố B tập trung nhiều hơn vào một khóa.

Với phân bố A:

\[
P_{\mathrm{equal}}
=4\binom32=12
\]

Với phân bố B:

\[
P_{\mathrm{equal}}
=\binom92+3\binom12=36
\]

Nếu một thuật toán có chi phí phụ thuộc số cặp khóa trùng, f_max hoặc mức tập trung, chỉ biết n và d sẽ không đủ để dự đoán chi phí.

### 3.1. Ví dụ cực trị

Với n và d cố định, tần suất cân bằng nhất có thể được tạo bằng cách chia n thành d phần gần bằng nhau. Phân bố tập trung nhất có một khóa xuất hiện n−d+1 lần và mỗi khóa còn lại xuất hiện một lần:

\[
(n-d+1,1,1,\ldots,1)
\]

Phân bố cân bằng làm giảm tổng bình phương tần suất và số cặp bằng nhau; phân bố tập trung làm các đại lượng này lớn hơn.

### 3.2. Vì sao cần nhiều tham số?

Mỗi tham số trả lời một câu hỏi khác nhau:

| Tham số | Câu hỏi |
|---|---|
| n | Có bao nhiêu phần tử? |
| d | Có bao nhiêu giá trị khác nhau? |
| n−d | Có bao nhiêu bản sao dư? |
| f_max | Một khóa xuất hiện nhiều nhất bao nhiêu lần? |
| \(P_{\mathrm{equal}}\) | Có bao nhiêu cặp vị trí cùng khóa? |
| S₂ | Mức tập trung theo bình phương tần suất ra sao? |
| H | Phân bố tần suất có độ bất định bao nhiêu? |
| q | Các giá trị bằng nhau được gom thành bao nhiêu đoạn liên tiếp? |

Không phải thuật toán nào cũng cần tất cả tham số. Hãy chọn đại lượng gắn với cơ chế chi phí của thuật toán.

## 4. Tần suất không mô tả thứ tự xuất hiện

Vector tần suất bỏ qua thứ tự phần tử. Hai dãy có cùng tần suất cho từng giá trị nhưng có thể có thứ tự rất khác nhau.

Ví dụ:

- Dãy A: 1, 1, 1, 2, 2, 2.
- Dãy B: 1, 2, 1, 2, 1, 2.

Cả hai có n = 6, d = 2 và tần suất (3,3). Nhưng dãy A có hai đoạn giá trị liên tiếp, còn dãy B có sáu đoạn.

### 4.1. Số run liên tiếp

Một run là một đoạn liên tiếp cực đại mà mọi phần tử có cùng giá trị. Gọi q là số run trong dãy.

Ví dụ:

- Dãy 1,1,1,2,2,2 có q = 2.
- Dãy 1,2,1,2,1,2 có q = 6.
- Dãy 5,5,5,5 có q = 1.

Với d giá trị phân biệt:

\[
d\leq q\leq n
\]

Mỗi giá trị xuất hiện ít nhất một run, nhưng một giá trị có thể xuất hiện ở nhiều run nếu các lần xuất hiện bị ngắt bởi giá trị khác.

### 4.2. Run và thuật toán xử lý dữ liệu đã sắp xếp

Nếu đầu vào đã được sắp xếp theo khóa, các phần tử bằng nhau nằm liền nhau và q = d. Khi đó có thể đếm tần suất bằng một lượt quét qua các run.

Nếu đầu vào chưa sắp xếp, cùng histogram có thể có q lớn đến n. Thuật toán nén run trực tiếp không thể gom các giá trị giống nhau nằm xa nhau nếu chưa sắp xếp hoặc dùng cấu trúc phụ.

### 4.3. Thứ tự có thể ảnh hưởng thời gian

Một thuật toán tìm kiếm tuyến tính dừng ở lần xuất hiện đầu tiên. Nếu khóa cần tìm xuất hiện nhiều lần, vị trí của lần xuất hiện đầu tiên phụ thuộc thứ tự, không chỉ tần suất.

Một thuật toán sắp xếp thích nghi có thể tận dụng các run đã có sẵn. Vì vậy, phân tích dữ liệu nên tách:
- Thống kê giá trị: n, d, f_i, H.
- Thống kê thứ tự: q, số nghịch thế hoặc mức gần sắp xếp, nếu thuật toán phụ thuộc thứ tự.

## 5. Tác động đến thuật toán sắp xếp

Số giá trị phân biệt và mức trùng lặp có thể ảnh hưởng đáng kể đến cách sắp xếp xử lý các phần tử bằng nhau.

### 5.1. Comparison sort tổng quát

Cận dưới Ω(n log n) cho sắp xếp bằng so sánh là cận worst-case trên lớp đầu vào tổng quát có n khóa phân biệt. Nếu bài toán hoặc workload có nhiều khóa trùng, cấu trúc đầu vào khác đi; không nên tự động áp dụng kết luận cho một phiên bản bài toán đã bổ sung giả định về số giá trị phân biệt mà chưa phân tích lại.

Merge Sort vẫn có thời gian O(n log n) cho n phần tử, bất kể có khóa trùng. Cách trộn ổn định có thể giữ thứ tự tương đối của các phần tử bằng nhau. Chi phí cơ bản của nó vẫn phụ thuộc n, dù đầu ra có thể chứa ít giá trị khác nhau.

### 5.2. Quicksort hai vùng và khóa trùng

Một phân hoạch hai vùng có thể đặt các phần tử nhỏ hơn pivot về một phía và các phần tử lớn hơn hoặc bằng pivot về phía còn lại. Nếu tất cả phần tử bằng nhau và quy tắc phân hoạch luôn đưa chúng về cùng một phía, hai bài toán con có thể có kích thước n−1 và 0.

Truy hồi khi đó có dạng:

\[
T(n)=T(n-1)+\Theta(n)
\]

và tổng thời gian là Θ(n²). Chọn pivot ngẫu nhiên không tự giải quyết tình huống nếu mọi giá trị đều bằng nhau và quy tắc phân hoạch vẫn xử lý tất cả như một phía.

### 5.3. Quicksort ba vùng

Phân hoạch ba vùng chia đoạn thành:

- Nhỏ hơn pivot.
- Bằng pivot.
- Lớn hơn pivot.

Chỉ hai vùng nhỏ hơn và lớn hơn được gọi đệ quy; vùng bằng pivot đã ở đúng vị trí tương đối và không cần xử lý tiếp.

Với mảng gồm toàn giá trị bằng nhau, một lượt phân hoạch Θ(n) tạo ra vùng bằng pivot có n phần tử và hai vùng đệ quy rỗng. Thuật toán kết thúc sau Θ(n) công việc.

Với nhiều giá trị trùng, cách phân hoạch này tránh lặp lại việc chia nhỏ một nhóm khóa bằng nhau. Chi phí tổng thể còn phụ thuộc thứ tự chọn pivot và phân bố các nhóm; không nên suy ra một công thức thời gian chỉ từ d mà bỏ qua cách cài đặt.

### 5.4. Sắp xếp theo tần suất

Nếu mục tiêu là nhóm các giá trị giống nhau hoặc xuất mỗi khóa cùng số lần xuất hiện, có thể:
1. Quét n phần tử và đếm tần suất.
2. Sắp xếp d khóa phân biệt theo thứ tự yêu cầu.
3. Xuất từng khóa f_i lần nếu cần tạo lại dãy đã sắp xếp.

Với bảng tần suất băm có kỳ vọng O(1) cho mỗi cập nhật, bước đếm kỳ vọng O(n); sắp xếp các khóa phân biệt bằng so sánh tốn O(d log d); xuất kết quả tốn O(n). Tổng kỳ vọng:

\[
O(n+d\log d)
\]

Đây là một chiến lược phù hợp khi d nhỏ hơn nhiều n và cấu trúc khóa hỗ trợ bảng tần suất. Nếu không có bảng băm phù hợp hoặc cần worst-case bảo đảm, chi phí cập nhật có thể khác.

## 6. Tác động đến tìm kiếm

Trong tìm kiếm tuyến tính trên dãy chưa sắp xếp, tần suất của khóa và thứ tự xuất hiện cùng quyết định số phép kiểm tra.

### 6.1. Khóa xuất hiện nhiều lần

Nếu khóa x xuất hiện f lần trong một hoán vị ngẫu nhiên đều của n phần tử, vị trí xuất hiện đầu tiên là vị trí nhỏ nhất trong f vị trí của x.

Kỳ vọng vị trí nhỏ nhất là:

\[
\boxed{\mathbb E[\text{vị trí đầu tiên của }x]
=\frac{n+1}{f+1}}
\]

Công thức giả định thứ tự của các phần tử là hoán vị ngẫu nhiên và tìm kiếm dừng ở lần xuất hiện đầu tiên. Khi f tăng, kỳ vọng số phép kiểm tra giảm.

Nếu dãy có thứ tự cố định, không thể chỉ dùng f để biết vị trí đầu tiên; khóa có thể xuất hiện ngay đầu hoặc rất gần cuối.

### 6.2. Phân bố truy vấn cũng quan trọng

Gọi q_i là xác suất truy vấn tìm giá trị v_i, và q_abs là xác suất truy vấn một giá trị không tồn tại. Nếu dãy được hoán vị ngẫu nhiên, số phép kiểm tra kỳ vọng của tìm kiếm tuyến tính có thể viết:

\[
\mathbb E[C]
=\sum_{i=1}^{d}q_i\frac{n+1}{f_i+1}
+q_{\mathrm{abs}}n
\]

với:

\[
q_{\mathrm{abs}}+\sum_iq_i=1
\]

Nếu truy vấn ưu tiên các khóa có tần suất cao, tìm kiếm tuyến tính có thể dừng sớm hơn. Nếu truy vấn chủ yếu là khóa hiếm hoặc không tồn tại, chi phí tăng.

Cần phân biệt phân bố tần suất trong dữ liệu với phân bố truy vấn. Hai phân bố này có thể giống hoặc khác nhau.

### 6.3. Tìm kiếm nhị phân và khóa trùng

Trong mảng đã sắp xếp, tìm kiếm nhị phân vẫn cần O(log n) phép so sánh để tìm một vị trí phù hợp. Nếu cần vị trí đầu tiên hoặc cuối cùng của một khóa trùng, có thể dùng biến thể tìm biên với O(log n) phép so sánh.

Nếu chỉ cần tìm trong tập d giá trị phân biệt đã được tách riêng, có thể tìm trên cấu trúc chứa d khóa rồi tra tần suất tương ứng. Nhưng chi phí xây dựng cấu trúc đó phải được tính hoặc phân bổ theo số truy vấn.

## 7. Tác động đến đếm tần suất, loại trùng và từ điển

Khi d nhỏ hơn nhiều n, nhiều bài toán có thể được giải bằng cách xử lý mỗi giá trị phân biệt một lần và lưu số lần xuất hiện.

### 7.1. Bảng tần suất bằng hash map

Mã giả:

~~~text
COUNT-FREQUENCIES(A):
    count = empty map

    for x in A:
        if x is in count:
            count[x] = count[x] + 1
        else:
            count[x] = 1

    return count
~~~

Có n lần cập nhật và d khóa khác nhau trong map. Với hash map có thời gian cập nhật kỳ vọng O(1), tổng thời gian kỳ vọng là O(n), bộ nhớ cho các mục khóa và bộ đếm là O(d).

Cần phân biệt:
- Mỗi phần tử đầu vào vẫn được đọc và xử lý, nên thời gian không thể nhỏ hơn Ω(n) nếu đầu vào được cung cấp tường minh.
- Bộ nhớ của bảng phụ thuộc số khóa phân biệt d.
- Bảo đảm kỳ vọng của hash map phụ thuộc giả định về hàm băm và phân bố khóa.

### 7.2. Bảng tần suất bằng cây tìm kiếm cân bằng

Nếu dùng cây tìm kiếm cân bằng để lưu d khóa, mỗi lần cập nhật có chi phí O(log(d+1)) trong worst-case. Xử lý n phần tử có tổng:

\[
O(n\log(d+1))
\]

Bộ nhớ là O(d). Dùng \(\log(d+1)\) giúp biểu thức có nghĩa và phản ánh chi phí hằng số khi d = 1.

### 7.3. Miền giá trị nhỏ đã biết

Nếu khóa là số nguyên trong miền [0,k−1], có thể dùng mảng đếm kích thước k:

- Khởi tạo mảng đếm: O(k).
- Duyệt n phần tử và tăng bộ đếm: O(n).
- Bộ nhớ: O(k).

Tổng thời gian O(n+k). Khi k nhỏ hoặc k = O(n), cách này có thể hiệu quả. Nếu miền giá trị rất lớn nhưng d nhỏ, mảng k phần tử có thể lãng phí bộ nhớ; bảng băm hoặc cây tìm kiếm thường phù hợp hơn.

### 7.4. Loại trùng (deduplication)

Nếu chỉ cần mỗi giá trị xuất hiện một lần:
- Hash set có thể xử lý n phần tử trong O(n) kỳ vọng và lưu O(d) khóa.
- Cây cân bằng có thể xử lý trong O(n log(d+1)) worst-case.
- Sắp xếp rồi quét có thời gian O(n log n) với comparison sort và O(1) hoặc O(n) bộ nhớ phụ tùy thuật toán.

Nếu cần giữ thứ tự xuất hiện đầu tiên, cấu trúc dữ liệu phải lưu thêm thông tin thứ tự. Nếu cần giữ mọi bản sao và thứ tự tương đối, bài toán khác với chỉ lấy tập giá trị.

### 7.5. Gom nhóm theo khóa

Các hệ thống xử lý dữ liệu thường cần group-by: gom mọi bản ghi có cùng khóa vào một nhóm. Số nhóm là d, số bản ghi là n.

Thời gian xử lý toàn bộ bản ghi thường có cận dưới Ω(n) vì mỗi bản ghi phải được đọc. Bộ nhớ cho danh sách nhóm hoặc bảng tổng hợp thường phụ thuộc d; bộ nhớ lưu toàn bộ thành viên của các nhóm có thể vẫn phụ thuộc n.

Không nên kết luận bộ nhớ O(d) nếu mỗi nhóm còn giữ lại mọi bản ghi gốc. Cần nói rõ cấu trúc lưu tần suất hay lưu danh sách thành viên.

## 8. Phân biệt khóa trùng và va chạm băm

Hai khái niệm này thường bị nhầm.

### 8.1. Khóa trùng

Hai vị trí i và j là khóa trùng nếu:

\[
a_i=a_j
\]

Chúng biểu diễn cùng một giá trị logic. Trong bảng tần suất, hai bản ghi này thường cập nhật cùng một mục.

### 8.2. Va chạm băm giữa khóa khác nhau

Với hàm băm h, hai khóa x và y khác nhau có thể va chạm nếu:

\[
x\neq y,\qquad h(x)=h(y)
\]

Đây là va chạm băm. Hai khóa vẫn là hai giá trị phân biệt, nhưng được ánh xạ vào cùng bucket hoặc vị trí băm.

Nếu g_b là số khóa phân biệt được ánh xạ vào bucket b, số cặp khóa phân biệt va chạm trong các bucket là:

\[
P_{\mathrm{hash}}
=\sum_b\binom{g_b}{2}
\]

Công thức này đếm cặp khóa phân biệt cùng bucket. Nó khác:

\[
P_{\mathrm{equal}}=\sum_i\binom{f_i}{2}
\]

là số cặp vị trí có cùng giá trị đầu vào.

### 8.3. Ví dụ

Giả sử đầu vào là dãy: A, A, B, C, C.

Có n = 5, d = 3 và tần suất A:2, B:1, C:2. Số cặp vị trí khóa bằng nhau:

\[
P_{\mathrm{equal}}=\binom22+\binom12+\binom22=2
\]

Giả sử hàm băm ánh xạ A và B vào bucket 0, còn C vào bucket 1. Có hai khóa phân biệt A và B va chạm trong bucket 0:

\[
P_{\mathrm{hash}}=\binom22+\binom12=1
\]

Hai số 2 và 1 đo hai hiện tượng khác nhau. Một khóa xuất hiện nhiều lần không tự động tạo ra va chạm giữa các khóa phân biệt.

### 8.4. Ảnh hưởng đến hash map

Hash map xử lý bản ghi trùng khóa bằng cách tìm đúng mục và cập nhật giá trị, ví dụ tăng bộ đếm. Va chạm giữa khóa phân biệt buộc cấu trúc phải phân biệt chúng bằng so sánh hoặc cơ chế xử lý va chạm.

Vì vậy, khi đo hiệu năng hash map, cần tách:
- Số lần cập nhật khóa đã tồn tại.
- Số lần chèn khóa mới.
- Số va chạm giữa khóa phân biệt.
- Độ dài chuỗi hoặc probe sequence trong bucket.
- Chi phí so sánh khóa và tính hàm băm.

## 9. Phân tích thời gian và bộ nhớ theo nhiều tham số

Thay vì chỉ viết T(n), có thể mô tả chi phí theo nhiều tham số:

\[
T=T(n,d,f_{\max},H,q,\ldots)
\]

Không phải lúc nào cũng cần tất cả. Chọn tham số theo nguyên nhân chi phối chi phí.

### 9.1. Ví dụ các dạng chi phí

| Công việc | Một dạng cận thường gặp | Tham số quan trọng |
|---|---|---|
| Đọc toàn bộ đầu vào | Ω(n) | n |
| Tạo bảng tần suất bằng hash map | O(n) kỳ vọng | n, d, giả định hash |
| Tạo bảng tần suất bằng cây cân bằng | O(n log(d+1)) | n, d |
| Lưu một mục cho mỗi khóa | O(d) bộ nhớ | d |
| Sắp xếp d khóa phân biệt | O(d log d) so sánh | d |
| Xuất lại n phần tử | Ω(n) thao tác xuất | n |
| Đếm cặp bằng nhau từ tần suất | O(d) sau khi có f_i | d |
| Tính số cặp vị trí bằng nhau từ histogram | \(\sum_i\binom{f_i}{2}\) | vector tần suất |

Các biểu thức này mô tả các bước hoặc giả định cụ thể. Ví dụ, O(n) kỳ vọng của hash map không phải worst-case vô điều kiện cho mọi cách chọn hàm băm.

### 9.2. Khi nào có thể thay n bằng d?

Nếu một bước chỉ xử lý các giá trị phân biệt đã được trích xuất, chi phí của bước đó có thể phụ thuộc d thay vì n. Ví dụ, sắp xếp danh sách khóa duy nhất có chi phí O(d log d).

Nhưng để tạo danh sách duy nhất từ đầu vào tường minh, thuật toán vẫn cần đọc n phần tử. Tổng quy trình thường có dạng:

\[
O(n)+O(d\log d)
\]

Không được thay toàn bộ n bằng d nếu vẫn phải đọc mọi phần tử.

### 9.3. Thời gian và bộ nhớ có thể phụ thuộc tham số khác nhau

Một bảng tần suất cần O(d) mục lưu trữ, nhưng thời gian xây dựng phải xử lý n bản ghi. Vì vậy:

\[
T(n,d)=O(n)\ \text{(kỳ vọng, với hash map phù hợp)}
\]

trong khi:

\[
S(n,d)=O(d)
\]

Nếu cần lưu danh sách mọi phần tử trong từng nhóm, bộ nhớ lại là O(n). Cùng một thuật toán có thể có tham số chi phối khác nhau cho thời gian và không gian.

### 9.4. Phân tích worst-case trên mọi đầu vào kích thước n

Nếu không có giả định nào về số giá trị phân biệt, d có thể bằng n. Khi lấy worst-case trên mọi đầu vào kích thước n, phải xét miền d hợp lệ và phân bố tần suất bất lợi.

Ví dụ, một thuật toán có thời gian O(n log(d+1)) sẽ có worst-case O(n log n) vì d ≤ n. Nhưng với workload có d nhỏ, biểu thức theo d cung cấp thông tin chi tiết hơn.

## 10. Thiết kế benchmark theo mức trùng khóa

Một benchmark chỉ thay đổi n có thể bỏ lỡ tác động của dữ liệu. Để đo thuật toán nhạy với trùng lặp, cần kiểm soát cả n, d và hình dạng tần suất.

### 10.1. Các họ dữ liệu nên có

| Họ dữ liệu | Đặc điểm | Điều cần quan sát |
|---|---|---|
| Tất cả khác nhau | d = n, mọi f_i = 1 | Trường hợp không trùng |
| Tất cả bằng nhau | d = 1, f₁ = n | Nhóm trùng cực đại |
| Tần suất cân bằng | f_i gần n/d | Nhiều nhóm có kích thước gần nhau |
| Một khóa chiếm ưu thế | f_max gần n | Mức tập trung cao |
| Zipf hoặc phân bố lệch | Một số khóa phổ biến, nhiều khóa hiếm | Hiệu ứng đuôi dài |
| Cùng histogram, thứ tự khác | Giữ nguyên f_i nhưng thay thứ tự | Độ nhạy với run và vị trí |
| Đầu vào đã sắp xếp theo khóa | q = d | Khả năng tận dụng run |
| Đầu vào xen kẽ | q có thể gần n | Ít run liên tiếp |

Khi so sánh, giữ các yếu tố khác ổn định và thay một tham số tại một thời điểm nếu có thể.

### 10.2. Các chỉ số cần ghi

Ngoài n và thời gian chạy, nên ghi:
- d và tỷ lệ d/n.
- f_max và histogram tần suất.
- Số cặp bằng nhau hoặc S₂.
- Entropy H nếu mức phân tán quan trọng.
- Số run q nếu thuật toán khai thác thứ tự.
- Số phép so sánh, số lần cập nhật map, số probe hoặc số lần cấp phát.
- Bộ nhớ đỉnh và bộ nhớ phụ.
- Số lần đọc/ghi nếu dữ liệu lớn hơn RAM.

Các chỉ số này giúp giải thích tại sao hai bộ dữ liệu cùng n có thời gian khác nhau.

### 10.3. Đo cả tiền xử lý

Nếu benchmark xây dựng bảng tần suất trước rồi mới chạy thuật toán, phải nói rõ có tính chi phí tiền xử lý hay không.

Hai cách báo cáo có ý nghĩa khác nhau:

- **Chi phí truy vấn:** không tính bước xây dựng chỉ mục, phù hợp khi chỉ mục đã tồn tại và được dùng cho nhiều truy vấn.
- **Chi phí toàn quy trình:** tính cả việc đọc dữ liệu, xây dựng cấu trúc, xử lý và xuất kết quả.

Không nên so sánh một thuật toán được tính cả tiền xử lý với thuật toán khác đã loại bỏ phần đó.

### 10.4. Lặp lại và phân bố thời gian

Thời gian đo chịu ảnh hưởng của cache, bộ cấp phát, runtime và tải hệ thống. Nên chạy nhiều lần, báo cáo trung vị hoặc phân vị phù hợp, đồng thời giữ cùng môi trường và cấu hình.

Nếu thuật toán ngẫu nhiên, cần ghi seed hoặc phân bố seed; không nên chỉ chọn một lần chạy thuận lợi. Benchmark bổ sung cho phân tích lý thuyết, không thay thế chứng minh cận.

## 11. Ví dụ tổng hợp: chọn cấu trúc dữ liệu theo n và d

Giả sử cần đọc n bản ghi, gom theo khóa và tính tổng giá trị cho từng khóa. Có d khóa phân biệt.

### 11.1. Hash map

Mỗi bản ghi thực hiện một lần băm, tìm mục và cập nhật tổng. Với hash map có hiệu năng kỳ vọng O(1) cho mỗi thao tác:

\[
T_{\mathrm{hash}}=O(n)\ \text{kỳ vọng}
\]

Bộ nhớ:

\[
S_{\mathrm{hash}}=O(d)
\]

Cách này phù hợp khi d lớn nhưng vẫn có thể lưu trong bộ nhớ, hoặc khi cần cập nhật theo khóa trực tuyến.

### 11.2. Cây tìm kiếm cân bằng

Mỗi bản ghi tìm hoặc chèn khóa trong cây có tối đa d nút:

\[
T_{\mathrm{tree}}=O(n\log(d+1))
\]

Bộ nhớ O(d). Cây có bảo đảm worst-case tốt hơn hash map trong mô hình so sánh, nhưng thường có hằng số và chi phí con trỏ lớn hơn.

### 11.3. Mảng đếm khi miền khóa nhỏ

Nếu khóa là số nguyên trong miền [0,k−1]:

\[
T_{\mathrm{array}}=O(n+k),\qquad
S_{\mathrm{array}}=O(k)
\]

Nếu k nhỏ hơn nhiều so với không gian khóa có thể có, đây có thể là lựa chọn hiệu quả. Nếu k rất lớn nhưng d nhỏ, mảng đếm có thể tốn bộ nhớ không cần thiết.

### 11.4. Cách chọn

- n nhỏ: chi phí khởi tạo có thể quan trọng hơn khác biệt tiệm cận.
- d nhỏ, miền khóa rộng: hash map hoặc cây cân bằng thường tiết kiệm bộ nhớ hơn mảng miền đầy đủ.
- k nhỏ đã biết: mảng đếm đơn giản và có locality tốt.
- Cần thứ tự khóa: cây hoặc bước sắp xếp d khóa phân biệt có thể phù hợp.
- Cần worst-case bảo đảm: cân nhắc cây cân bằng thay vì chỉ dựa vào kỳ vọng của hash map.
- Cần giữ mọi bản ghi: bộ nhớ không chỉ phụ thuộc d mà còn phụ thuộc n.

Không có một cấu trúc tốt nhất cho mọi n, d và yêu cầu truy vấn. Quyết định cần dựa trên mô hình chi phí và workload.

## 12. Những lỗi thường gặp

**Chỉ dùng n để mô tả mọi đầu vào.** Hai dữ liệu cùng n nhưng d và tần suất khác nhau có thể tạo chi phí khác nhau.

**Nhầm d với n−d.** d là số khóa phân biệt; n−d là số bản sao dư sau khi giữ một đại diện cho mỗi khóa.

**Cho rằng cùng n và d thì phân bố giống nhau.** Tần suất (3,3,3,3) và (9,1,1,1) có cùng n,d nhưng độ tập trung khác nhau.

**Dùng f_max thay cho toàn bộ histogram.** Một tần suất cực đại không cho biết phần còn lại phân bố thế nào.

**Nhầm khóa trùng với va chạm băm.** Hai bản ghi cùng khóa là một giá trị logic; hai khóa khác nhau cùng bucket mới là va chạm băm.

**Bỏ qua thứ tự đầu vào.** Histogram không cho biết các giá trị bằng nhau có nằm cạnh nhau hay không; q có thể ảnh hưởng thuật toán thích nghi.

**Khẳng định mọi thuật toán đều nhanh hơn khi có nhiều khóa trùng.** Tác động phụ thuộc cấu trúc thuật toán. Một Quicksort hai vùng có thể xử lý tệ dữ liệu toàn bằng nhau.

**Thay n bằng d ở mọi chỗ.** Việc đọc n phần tử vẫn cần Ω(n) thao tác nếu đầu vào được cung cấp tường minh.

**Quên chi phí xuất kết quả.** Nếu phải xuất lại n bản ghi, riêng đầu ra đã cần Ω(n) thao tác.

**Gọi O(n) của hash map là worst-case vô điều kiện.** Cận thường là kỳ vọng dưới giả định hàm băm và phân bố phù hợp.

**Dùng entropy thay cho số khóa phân biệt.** \(2^H\) là số giá trị hiệu dụng, không phải cardinality chính xác d.

**Không tách chi phí tiền xử lý và truy vấn.** Một chỉ mục có thể giúp truy vấn nhanh nhưng chi phí xây dựng vẫn phải được tính ở cấp toàn quy trình.

**Benchmark chỉ có dữ liệu ngẫu nhiên đều.** Dữ liệu lệch, khóa nóng, tất cả khác nhau và tất cả bằng nhau có thể làm lộ hành vi khác.

## 13. Quy trình phân tích một đầu vào có khóa trùng

Khi phân tích thuật toán trên dữ liệu có thể chứa giá trị lặp lại:

1. **Định nghĩa n:** số phần tử hoặc bản ghi đầu vào.
2. **Định nghĩa d:** số giá trị phân biệt thực sự xuất hiện.
3. **Lập histogram:** xác định f_i và kiểm tra \(\sum_i f_i=n\).
4. **Tính f_max:** tìm khóa xuất hiện nhiều nhất.
5. **Tính số phần tử dư:** n−d.
6. **Nếu cần phân tích cặp:** tính \(\sum_i\binom{f_i}{2}\).
7. **Nếu cần mức phân tán:** tính entropy H hoặc một thống kê phù hợp.
8. **Nếu thuật toán nhạy với thứ tự:** đo số run q hoặc mức gần sắp xếp.
9. **Xác định thao tác chính:** so sánh, băm, cập nhật, xuất, cấp phát hay I/O.
10. **Viết độ phức tạp theo tham số:** chẳng hạn T(n,d) và S(d), kèm giả định.
11. **Tách worst-case và expected:** đặc biệt với hash map hoặc thuật toán ngẫu nhiên.
12. **Kiểm tra đầu ra và tiền xử lý:** không bỏ qua chi phí đọc, xây cấu trúc và xuất dữ liệu.
13. **Thiết kế benchmark:** thay đổi n, d, độ lệch tần suất và thứ tự một cách có kiểm soát.
14. **Báo cáo phạm vi:** nêu rõ giả định miền khóa, phân bố và mô hình tính toán.

### 13.1. Mẫu báo cáo

Một báo cáo có thể ghi:

- Kích thước: n = ...
- Số khóa phân biệt: d = ...
- Tỷ lệ d/n: ...
- Tần suất lớn nhất: f_max = ...
- Số cặp vị trí cùng khóa: ...
- Entropy thực nghiệm: ...
- Số run liên tiếp: q = ...
- Mô hình: worst-case / expected / average-case.
- Thời gian: ...
- Bộ nhớ phụ: ...
- Chi phí tiền xử lý và xuất: ...
- Giả định: miền khóa, thứ tự, hàm băm, nguồn ngẫu nhiên.

Mẫu này giúp người đọc hiểu dữ liệu nào tạo ra kết quả đo và có thể tái lập phép so sánh.

## 14. Bài tập tự kiểm tra

**Bài 1.** Với dãy có n phần tử và d giá trị phân biệt, n và d thỏa điều kiện nào?

**Bài 2.** Một dãy có n = 12 và tần suất (3,3,3,3). Tính d, n−d và f_max.

**Bài 3.** Với tần suất (9,1,1,1), tính số cặp vị trí có giá trị bằng nhau.

**Bài 4.** Chứng minh \(S_2=n+2P_{\mathrm{equal}}\).

**Bài 5.** Entropy thực nghiệm đạt giá trị lớn nhất khi nào với d cố định?

**Bài 6.** Hai dãy có cùng histogram nhưng khác thứ tự. Tham số nào có thể mô tả số đoạn giá trị bằng nhau liên tiếp?

**Bài 7.** Vì sao không thể thay n bằng d khi tính chi phí đọc toàn bộ đầu vào?

**Bài 8.** Một bảng tần suất dùng hash map có thời gian kỳ vọng O(n) và bộ nhớ O(d). Giải thích vai trò của từng tham số.

**Bài 9.** Phân biệt khóa trùng và va chạm băm giữa hai khóa phân biệt.

**Bài 10.** Vì sao Quicksort hai vùng có thể chạy Θ(n²) trên dữ liệu toàn khóa bằng nhau?

**Bài 11.** Với dãy có tần suất f của khóa x và thứ tự là hoán vị ngẫu nhiên, kỳ vọng vị trí xuất hiện đầu tiên của x là bao nhiêu?

**Bài 12.** Vì sao benchmark cần có cả phân bố cân bằng, lệch và dữ liệu có cùng histogram nhưng thứ tự khác nhau?

### Gợi ý đáp án

1. \(1\leq d\leq n\), nếu n ≥ 1.
2. d = 4, n−d = 8, f_max = 3.
3. \(\binom92+3\binom12=36\).
4. Vì \(f_i^2=f_i+f_i(f_i-1)=f_i+2\binom{f_i}{2}\). Cộng theo i và dùng \(\sum_i f_i=n\).
5. Khi tần suất cân bằng nhất có thể, tức các p_i gần 1/d.
6. Số run q.
7. Đầu vào tường minh có n phần tử; thuật toán phải đọc từng phần tử ít nhất một lần nếu cần xử lý tất cả.
8. n quyết định số lần cập nhật; d quyết định số mục khóa khác nhau cần lưu.
9. Khóa trùng có cùng giá trị logic; va chạm băm xảy ra khi hai khóa khác nhau có cùng giá trị hash hoặc bucket.
10. Nếu mọi phần tử bằng pivot và phân hoạch đưa chúng về cùng một phía, mỗi bước chỉ loại một phần tử khỏi lời gọi tiếp theo, tạo \(T(n)=T(n-1)+\Theta(n)\).
11. \((n+1)/(f+1)\), với giả định thứ tự là hoán vị ngẫu nhiên và tìm kiếm dừng ở lần xuất hiện đầu tiên.
12. Vì thời gian có thể phụ thuộc mức tập trung tần suất và thứ tự run, không chỉ n và d.

## Kết luận

Số phần tử n chưa mô tả đầy đủ cấu trúc của dữ liệu có khóa trùng. Số giá trị phân biệt d, vector tần suất f_i, f_max, số cặp bằng nhau, entropy và số run bổ sung những thông tin khác nhau về cardinality, mức tập trung và thứ tự.

Các tham số này giúp giải thích vì sao bảng tần suất có bộ nhớ O(d) nhưng vẫn phải đọc O(n) phần tử, vì sao Quicksort ba vùng xử lý nhóm khóa bằng nhau tốt hơn một số phân hoạch hai vùng, và vì sao hiệu năng hash map phải tách khóa trùng khỏi va chạm giữa khóa phân biệt. Khi phân tích hoặc benchmark, hãy nêu rõ n, d, phân bố tần suất, thứ tự dữ liệu, mô hình chi phí và phần tiền xử lý được tính. Chỉ dùng những tham số thực sự gắn với cơ chế của thuật toán để có kết luận vừa chính xác vừa hữu ích.
