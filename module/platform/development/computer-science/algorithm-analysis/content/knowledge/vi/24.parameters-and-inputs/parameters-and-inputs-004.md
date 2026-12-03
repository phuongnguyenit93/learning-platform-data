# Số giá trị phân biệt, mức trùng khóa và phân bố tần suất

Hai bộ dữ liệu có cùng số phần tử \(n\) chưa chắc tạo ra cùng khối lượng công việc cho một thuật toán. Một bộ có thể chứa \(n\) khóa khác nhau; bộ còn lại có thể lặp đi lặp lại chỉ một vài khóa. Khi phân tích sắp xếp, tìm kiếm, đếm tần suất, loại trùng hoặc băm, cần mô tả thêm số giá trị phân biệt và cách các lần xuất hiện phân bố giữa chúng.

Các tham số này giúp giải thích vì sao hai đầu vào cùng kích thước có thể có hành vi rất khác nhau. Chúng cũng giúp xây dựng cận chặt hơn, chọn thuật toán phù hợp và tránh nhầm lẫn giữa khóa trùng nhau với va chạm băm.

## 1. Mô tả dữ liệu bằng số lần xuất hiện

Xét dãy đầu vào:

\[
A=(a_1,a_2,\ldots,a_n).
\]

Trong đó \(n\) là tổng số phần tử. Gọi \(u\) là số giá trị khóa phân biệt xuất hiện trong dãy:

\[
u=|\{a_i:1\le i\le n\}|.
\]

Ta luôn có:

\[
1\le u\le n
\]

khi \(n>0\). Nếu \(n=0\), quy ước \(u=0\).

Đánh số các giá trị phân biệt là \(v_1,v_2,\ldots,v_u\). Gọi \(f_i\) là tần suất của khóa \(v_i\):

\[
f_i=|\{j:a_j=v_i\}|.
\]

Mỗi tần suất là số nguyên dương và:

\[
\boxed{\sum_{i=1}^{u}f_i=n.}
\]

Vector:

\[
\mathbf f=(f_1,f_2,\ldots,f_u)
\]

được gọi là phân bố tần suất của các khóa. Với \(n>0\), khi cần so sánh hình dạng phân bố mà không phụ thuộc kích thước tuyệt đối, dùng xác suất thực nghiệm:

\[
p_i=\frac{f_i}{n},\qquad \sum_{i=1}^{u}p_i=1.
\]

Ví dụ:

~~~text
A = [4, 2, 4, 7, 2, 4, 7, 4]
~~~

Dãy có \(n=8\), ba giá trị phân biệt \(u=3\), và:

| Khóa | Tần suất |
|---:|---:|
| 2 | 2 |
| 4 | 4 |
| 7 | 2 |

Do đó, vector tần suất theo thứ tự khóa tăng dần là \((2,4,2)\).

## 2. Các tham số mô tả mức trùng khóa

Chỉ biết \(n\) và \(u\) đã cho biết mức độ đa dạng của dữ liệu, nhưng chưa mô tả khóa nào xuất hiện nhiều nhất. Có thể dùng thêm các đại lượng sau.

### Số lần xuất hiện dư do trùng lặp

Mỗi khóa phân biệt cần giữ một lần để đại diện cho tập giá trị. Số phần tử dư khi loại các lần lặp là:

\[
\boxed{D=n-u.}
\]

Tỷ lệ phần tử dư:

\[
\boxed{\rho=\frac{n-u}{n}=1-\frac un}
\]

khi \(n>0\). \(\rho=0\) nghĩa là mọi khóa đều phân biệt; \(\rho\) gần 1 nghĩa là phần lớn phần tử là lần xuất hiện lặp.

### Tần suất lớn nhất

Với \(n>0\), tần suất lớn nhất:

\[
\boxed{f_{\max}=\max_{1\le i\le u}f_i.}
\]

Đại lượng này cho biết một khóa đơn lẻ có thể chiếm bao nhiêu phần dữ liệu. Nếu \(f_{\max}=n\), toàn bộ đầu vào có cùng một khóa.

### Số cặp phần tử bằng khóa

Với mỗi khóa \(v_i\), có:

\[
\binom{f_i}{2}
\]

cặp vị trí cùng mang khóa đó. Tổng số cặp bằng khóa là:

\[
\boxed{
P_{\mathrm{dup}}=\sum_{i=1}^{u}\binom{f_i}{2}
=\frac12\left(\sum_{i=1}^{u}f_i^2-n\right).
}
\]

Đại lượng này phân biệt các phân bố có cùng \(n\) và \(u\). Một khóa xuất hiện rất nhiều lần tạo ra nhiều cặp trùng hơn so với phân bố tần suất cân bằng.

### Entropy thực nghiệm

Entropy của phân bố tần suất được định nghĩa:

\[
\boxed{
H(A)=-\sum_{i=1}^{u}p_i\log_2 p_i.
}
\]

Entropy đo mức độ phân tán của xác suất giữa các khóa:

- Nếu mọi phần tử cùng một khóa, \(H=0\).
- Nếu \(u\) khóa xuất hiện với tần suất bằng nhau, \(H=\log_2 u\).
- Nếu một số khóa chiếm phần lớn dữ liệu, entropy thấp hơn phân bố đều có cùng \(u\).

Entropy không thay thế vector tần suất và không cho biết thứ tự xuất hiện trong dãy. Nó là một đại lượng tóm tắt mức độ tập trung của phân bố.

## 3. Cùng n và u nhưng phân bố có thể rất khác

Xét hai dãy đều có \(n=12\) phần tử và \(u=4\) khóa phân biệt.

~~~text
A = [1,1,1, 2,2,2, 3,3,3, 4,4,4]
B = [1,1,1,1,1,1,1,1,1, 2,3,4]
~~~

Phân bố tần suất:

| Đại lượng | Dãy A | Dãy B |
|---|---:|---:|
| \(n\) | 12 | 12 |
| \(u\) | 4 | 4 |
| Tần suất | \((3,3,3,3)\) | \((9,1,1,1)\) |
| \(f_{\max}\) | 3 | 9 |
| \(D=n-u\) | 8 | 8 |
| \(P_{\mathrm{dup}}\) | 12 | 36 |
| Entropy | 2 bit | khoảng 1,208 bit |

Hai dãy có cùng số phần tử và số khóa phân biệt, nhưng dãy B tập trung mạnh vào khóa 1. Số cặp vị trí cùng khóa của B gấp ba lần A. Một thuật toán chỉ đếm \(n\) và \(u\) sẽ không nhìn thấy khác biệt về độ tập trung này.

## 4. Ảnh hưởng đến sắp xếp

Số giá trị phân biệt và tần suất có thể làm thay đổi số phép so sánh mà thuật toán cần thực hiện, đặc biệt khi thuật toán xử lý khóa bằng nhau một cách riêng biệt.

### Cận dưới sắp xếp khi biết đa tập khóa

Trong mô hình sắp xếp dựa trên so sánh, nếu mọi khóa phân biệt, có \(n!\) thứ tự đầu vào cần phân biệt. Với một đa tập khóa có tần suất \(f_1,\ldots,f_u\), số thứ tự khác nhau của các nhãn khóa là:

\[
M=\frac{n!}{\prod_{i=1}^{u}f_i!}.
\]

Một lá của cây quyết định có thể xử lý nhiều hoán vị chỉ khác nhau ở thứ tự giữa các bản ghi có cùng khóa, nhưng không thể gộp các thứ tự khóa khác nhau mà vẫn luôn đưa các khóa về đúng thứ tự. Vì thế, với họ đầu vào có đa tập khóa đã cố định, cây quyết định cần ít nhất \(M\) lá.

Nếu mỗi phép so sánh có tối đa \(b\) kết quả, chiều cao \(h\) phải thỏa:

\[
b^h\ge\frac{n!}{\prod_i f_i!}.
\]

Suy ra cận dưới:

\[
\boxed{
h\ge
\left\lceil
\log_b\frac{n!}{\prod_{i=1}^{u}f_i!}
\right\rceil.
}
\]

Với phép so sánh ba chiều thông thường, \(b=3\) vì kết quả có thể là nhỏ hơn, bằng hoặc lớn hơn. Nếu mọi khóa phân biệt, nhánh bằng không thể xảy ra và có thể dùng \(b=2\).

Khi mọi khóa khác nhau, \(f_i=1\), cận với \(b=2\) trở thành \(\lceil\log_2(n!)\rceil=\Omega(n\log n)\). Nếu mọi khóa bằng nhau, \(u=1\), \(f_1=n\), số thứ tự khóa phân biệt chỉ là 1 và cận đếm lá này bằng 0.

Đây là cận cho họ đầu vào có tần suất khóa cố định trong mô hình so sánh. Nếu thuật toán phải xử lý mọi đầu vào có thể có, trường hợp tất cả khóa phân biệt vẫn buộc cận xấu nhất tổng quát là \(\Omega(n\log n)\).

### Thuật toán ba nhánh cho khóa bằng nhau

Một biến thể Quick Sort dùng phân hoạch ba nhánh tách đoạn thành:

- Khóa nhỏ hơn pivot.
- Khóa bằng pivot.
- Khóa lớn hơn pivot.

Toàn bộ phần tử bằng pivot được xử lý cùng một lượt và không cần đệ quy riêng trên nhóm đó. Cách làm này tránh việc liên tục phân tách các bản sao của cùng một khóa như một số cài đặt phân hoạch hai nhánh.

Với biến thể chọn pivot đều ngẫu nhiên từ các phần tử trong đoạn hiện tại và dùng phép so sánh ba chiều, có thể phân tích số so sánh theo các nhóm khóa. Đánh số các khóa theo thứ tự tăng dần. Với hai nhóm \(i<j\), đặt:

\[
S_{ij}=\sum_{k=i}^{j}f_k.
\]

Hai nhóm này chỉ được so sánh nếu nhóm đầu tiên được chọn làm pivot trong khoảng hạng từ \(i\) đến \(j\) là nhóm \(i\) hoặc nhóm \(j\). Xác suất chọn nhóm \(i\) trước các nhóm trong khoảng là \(f_i/S_{ij}\); tương tự cho nhóm \(j\). Khi nhóm \(i\) làm pivot trước, nó được so sánh với \(f_j\) phần tử của nhóm \(j\); chiều ngược lại có \(f_i\) phép so sánh. Vì vậy số phép so sánh kỳ vọng giữa hai nhóm là:

\[
\frac{f_i}{S_{ij}}f_j+
\frac{f_j}{S_{ij}}f_i
=\frac{2f_if_j}{S_{ij}}.
\]

Các phép so sánh giữa những bản sao trong cùng một nhóm tốn tổng cộng \(n-u\). Do đó:

\[
\mathbb{E}[C]
=n-u+
2\sum_{1\le i<j\le u}
\frac{f_if_j}{\sum_{k=i}^{j}f_k}.
\]

Tổng này được chặn bởi \(O(n\log(u+1))\): với mỗi \(i\), đặt \(S_{ij}=\sum_{k=i}^{j}f_k\), ta có

\[
\sum_{j=i+1}^{u}\frac{f_j}{S_{ij}}
\le
\ln\frac{n}{f_i}.
\]

Vì thế:

\[
\mathbb{E}[C]
\le n-u+2\sum_i f_i\ln\frac{n}{f_i}
=n-u+2nH_{\mathrm{nat}}
\le O(n\log(u+1)),
\]

trong đó \(H_{\mathrm{nat}}=-\sum_i p_i\ln p_i\le\ln u\) là entropy dùng logarit tự nhiên. Khi \(u=1\), biểu thức cho \(n-1\) phép so sánh, tức một lượt phân hoạch \(O(n)\). Cận này dựa trên quy tắc chọn pivot và phân hoạch vừa nêu; không áp dụng tự động cho mọi biến thể Quick Sort.

### Sắp xếp ổn định

Nếu các phần tử là bản ghi và khóa có thể trùng nhau, sắp xếp ổn định giữ nguyên thứ tự tương đối ban đầu của các bản ghi có cùng khóa. Tần suất cho biết kích thước từng nhóm khóa, nhưng không cho biết thứ tự bản ghi bên trong nhóm. Vì thế, khi yêu cầu ổn định, không thể chỉ lưu một giá trị đại diện rồi bỏ các bản ghi còn lại nếu đầu ra cần giữ đầy đủ dữ liệu.

## 5. Ảnh hưởng đến đếm tần suất và loại trùng

Nhiều bài toán không cần giữ toàn bộ \(n\) lần xuất hiện mà chỉ cần một kết quả cho mỗi khóa phân biệt hoặc số lần xuất hiện của từng khóa.

### Đếm bằng bảng băm

Ta có thể duyệt dãy một lần và tăng bộ đếm tương ứng:

~~~python
def count_frequencies(values):
    freq = {}
    for value in values:
        freq[value] = freq.get(value, 0) + 1
    return freq
~~~

Với giả thiết thao tác bảng băm có thời gian kỳ vọng \(O(1)\), thời gian kỳ vọng là \(O(n)\), còn số mục lưu trữ là \(u\). Bộ nhớ cho bảng tần suất là \(O(u)\), không tính kích thước bản thân khóa và số bit của bộ đếm.

Nếu cần liệt kê các khóa theo thứ tự tăng dần, cần thêm bước sắp xếp \(u\) khóa, thường tốn \(O(u\log u)\) phép so sánh:

\[
O(n+u\log u)
\]

theo mô hình băm kỳ vọng và so sánh khóa hằng số.

### Loại trùng bằng sắp xếp

Một cách khác là sắp xếp toàn bộ \(n\) phần tử, rồi quét một lượt để giữ lại một phần tử ở mỗi nhóm khóa liên tiếp. Nếu dùng thuật toán sắp xếp so sánh \(O(n\log n)\), tổng thời gian vẫn là \(O(n\log n)\), còn bước quét là \(O(n)\).

Nếu chỉ cần các khóa phân biệt và có thể dùng bảng băm, thời gian kỳ vọng \(O(n)\) có thể phù hợp hơn. Nếu cần kết quả có thứ tự hoặc yêu cầu worst-case xác định, lựa chọn có thể khác.

### Bộ nhớ theo u

Khi chỉ lưu một mục cho mỗi khóa phân biệt, bộ nhớ số mục thường tỷ lệ với \(u\), không phải \(n\). Tuy nhiên, nếu cần giữ toàn bộ bản ghi gốc hoặc danh sách vị trí xuất hiện, bộ nhớ vẫn có thể là \(O(n)\).

## 6. Khóa trùng không đồng nghĩa với va chạm băm

Hai khái niệm này thường bị nhầm:

- **Trùng khóa:** hai phần tử có cùng giá trị khóa, tức \(a_i=a_j\).
- **Va chạm băm:** hai khóa khác nhau cho cùng giá trị băm hoặc cùng vị trí bucket.

Ví dụ, khóa 10 xuất hiện 100 lần là một khóa có tần suất 100. Nếu bảng băm lưu bộ đếm theo khóa, các lần xuất hiện đó cập nhật cùng một mục. Đây không phải 100 va chạm giữa các khóa khác nhau.

Ngược lại, khóa 10 và khóa 25 có thể khác nhau nhưng hàm băm ánh xạ cả hai vào cùng bucket. Đó là va chạm băm.

Khi phân tích bảng băm, cần xét riêng:

1. Số khóa phân biệt \(u\), quyết định số mục logic cần lưu.
2. Tổng số lần cập nhật \(n\), quyết định số thao tác đầu vào.
3. Phân bố khóa qua hàm băm, ảnh hưởng số va chạm giữa các khóa khác nhau.
4. Chính sách xử lý trùng khóa, chẳng hạn ghi đè, tăng bộ đếm hoặc lưu danh sách giá trị.

Một bảng băm có thể nhận rất nhiều bản ghi nhưng chỉ có ít khóa phân biệt. Nếu cập nhật tần suất theo khóa, số mục là \(u\), còn số lần cập nhật vẫn là \(n\).

## 7. Phân bố tần suất ảnh hưởng đến dữ liệu nén và truy vấn

Tần suất không chỉ ảnh hưởng số phép so sánh. Nó còn quyết định cách biểu diễn dữ liệu và chi phí xử lý truy vấn.

### Mã hóa theo tần suất

Trong mã hóa Huffman, ký hiệu xuất hiện nhiều được gán mã ngắn hơn, ký hiệu hiếm được gán mã dài hơn. Entropy:

\[
H=-\sum_i p_i\log_2p_i
\]

là cận dưới cho số bit trung bình trên mỗi ký hiệu trong các mã không mất thông tin với điều kiện mã hóa phù hợp. Phân bố càng lệch, entropy có thể càng thấp so với \(\log_2 u\), tạo cơ hội nén tốt hơn.

Entropy không trực tiếp xác định kích thước tệp cuối cùng: còn có chi phí lưu bảng mã, cấu trúc dữ liệu, phân khung và các ràng buộc của bộ mã.

### Truy vấn theo khóa phổ biến

Nếu một số khóa xuất hiện thường xuyên, hệ thống có thể gặp nhiều truy vấn lặp lại cùng khóa. Bộ nhớ đệm hoặc lưu sẵn kết quả cho khóa phổ biến có thể giảm chi phí trung bình của truy vấn. Tuy nhiên, nếu truy vấn có thể bị đối thủ chọn có chủ đích, cần đánh giá trường hợp xấu nhất và chi phí xử lý khóa hiếm riêng.

Phân bố tần suất của dữ liệu không nhất thiết giống phân bố tần suất truy vấn. Một khóa xuất hiện nhiều trong dữ liệu chưa chắc được truy vấn nhiều; hai phân bố này cần được đo và mô hình hóa riêng.

## 8. Thứ tự phần tử cũng quan trọng

Vector tần suất không lưu thứ tự xuất hiện. Hai dãy có cùng các khóa và tần suất có thể khiến thuật toán có hành vi khác nhau nếu thuật toán nhạy với thứ tự.

Ví dụ, insertion sort có số lần dịch chuyển liên hệ với số nghịch thế:

\[
I(A)=|\{(i,j):i<j,\ a_i>a_j\}|.
\]

Hai dãy có cùng tần suất khóa nhưng một dãy đã được sắp xếp và một dãy đảo thứ tự giữa các nhóm khóa có thể có số nghịch thế rất khác. Vì vậy, \(n,u,\mathbf f\) chưa đủ để xác định chi phí của mọi thuật toán.

Khi phân tích một thuật toán cụ thể, cần chọn đúng các tham số:

- Thuật toán xử lý từng lần xuất hiện: \(n\) là tham số chính.
- Thuật toán tạo một mục cho mỗi khóa: \(u\) có thể quyết định kích thước cấu trúc.
- Thuật toán nhạy với khóa phổ biến: \(f_{\max}\), \(P_{\mathrm{dup}}\) hoặc entropy có thể hữu ích.
- Thuật toán nhạy với thứ tự: cần thêm nghịch thế, số đoạn tăng hoặc một đại lượng mô tả thứ tự.

## 9. Ví dụ phân tích tổng hợp

Giả sử cần tạo bảng tần suất và sau đó in các khóa theo thứ tự tăng dần. Có \(n\) bản ghi, \(u\) khóa phân biệt và \(f_i\) là tần suất của khóa thứ \(i\).

Một cách thực hiện:

1. Duyệt \(n\) bản ghi, cập nhật bảng băm.
2. Thu được \(u\) khóa và tần suất.
3. Sắp xếp \(u\) khóa.
4. In mỗi khóa cùng tần suất.

Với giả thiết bảng băm có thời gian kỳ vọng \(O(1)\) cho mỗi cập nhật và so sánh khóa có chi phí hằng số:

\[
T(n,u)=O(n+u\log u).
\]

Nếu \(u\ll n\), chi phí sắp xếp bảng khóa có thể nhỏ hơn đáng kể so với sắp xếp toàn bộ \(n\) bản ghi. Nếu \(u=n\), cận trở thành \(O(n\log n)\). Nếu mọi bản ghi cùng khóa, \(u=1\), thời gian kỳ vọng là \(O(n)\) để đọc và đếm, rồi chỉ in một mục.

Đây là lợi ích của việc biểu diễn độ phức tạp theo nhiều tham số thay vì chỉ dùng \(n\).

## 10. Cách chọn tham số đầu vào

Khi một bài toán có khóa trùng, có thể lập mô hình bằng các đại lượng:

| Tham số | Ý nghĩa | Khi hữu ích |
|---|---|---|
| \(n\) | Tổng số phần tử | Chi phí đọc và xử lý từng lần xuất hiện |
| \(u\) | Số khóa phân biệt | Số mục logic, số nhóm khóa, số khóa cần sắp xếp |
| \(D=n-u\) | Số lần xuất hiện dư | Mức loại trùng cần thực hiện |
| \(\rho=1-u/n\), \(n>0\) | Tỷ lệ dư do trùng | So sánh mức trùng giữa các bộ dữ liệu |
| \(f_{\max}\), \(n>0\) | Tần suất lớn nhất | Độ tập trung vào một khóa |
| \(P_{\mathrm{dup}}=\sum_i\binom{f_i}{2}\) | Số cặp cùng khóa | Mức trùng theo cặp |
| \(H(A)\), \(n>0\) | Entropy tần suất | Độ phân tán và mô hình mã hóa/truy vấn |

Không phải thuật toán nào cũng cần mọi tham số. Hãy đưa vào mô hình những đại lượng thực sự ảnh hưởng đến số phép toán, bộ nhớ hoặc chi phí truy cập của thuật toán đang xét.

## 11. Những lỗi thường gặp

- **Chỉ dùng \(n\) mà bỏ qua \(u\):** thuật toán lưu một mục cho mỗi khóa có thể dùng bộ nhớ theo \(u\).
- **Cho rằng \(n,u\) xác định đầy đủ phân bố:** cùng \(n,u\) nhưng \(f_{\max}\), số cặp trùng và entropy có thể khác nhau.
- **Nhầm số phần tử dư với số cặp trùng:** \(n-u\) đếm số lần xuất hiện dư, còn \(\sum_i\binom{f_i}{2}\) đếm cặp vị trí cùng khóa.
- **Nhầm trùng khóa với va chạm băm:** hai khóa bằng nhau và hai khóa khác nhau rơi cùng bucket là hai hiện tượng khác nhau.
- **Coi entropy là mô tả toàn bộ dữ liệu:** entropy bỏ qua thứ tự xuất hiện và không xác định duy nhất vector tần suất.
- **Suy ra chi phí insertion sort chỉ từ tần suất:** cần biết thứ tự phần tử hoặc số nghịch thế.
- **Khẳng định sắp xếp luôn nhanh tuyến tính khi \(u\) nhỏ:** điều đó phụ thuộc thuật toán có khai thác nhóm khóa bằng nhau hay không.
- **Quên chi phí giữ bản ghi:** gộp tần suất giảm số mục khóa nhưng không loại bỏ nhu cầu lưu bản ghi nếu đầu ra yêu cầu đầy đủ.
- **Dùng phân bố dữ liệu thay cho phân bố truy vấn:** hai phân bố có thể khác nhau và cần được đo riêng.

Phân tích theo \(n\), \(u\) và phân bố tần suất giúp mô tả đầu vào chi tiết hơn. \(n\) đo số lần xuất hiện, \(u\) đo số khóa logic, còn vector tần suất, \(f_{\max}\), số cặp trùng và entropy mô tả mức độ tập trung. Chọn đúng tham số giúp giải thích chi phí sắp xếp, băm, đếm và loại trùng, đồng thời chỉ ra rõ giả thiết nào làm cho một cận độ phức tạp trở nên chặt hơn.
