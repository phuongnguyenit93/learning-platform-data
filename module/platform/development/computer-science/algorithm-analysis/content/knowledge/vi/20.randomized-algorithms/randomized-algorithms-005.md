# Truy hồi kỳ vọng cho phân hoạch ngẫu nhiên

Trong thuật toán phân hoạch ngẫu nhiên, kích thước các bài toán con không được cố định trước mà phụ thuộc vào kết quả của một lựa chọn ngẫu nhiên, chẳng hạn vị trí chốt (pivot) trong QuickSort. Vì vậy, không thể mô tả thời gian chạy chỉ bằng một truy hồi xác định như `T(n)=T(n/2)+T(n/2)+Θ(n)`. Ta cần lấy kỳ vọng trên các kết quả ngẫu nhiên có thể xảy ra.

Với QuickSort chọn pivot đều ngẫu nhiên, pivot có xác suất như nhau để rơi vào từng hạng trong dãy. Nếu pivot đứng ở hạng `r`, hai bài toán con có kích thước `r-1` và `n-r`. Dùng quy tắc kỳ vọng toàn phần, ta thu được một truy hồi kỳ vọng là trung bình của các kích thước phân hoạch. Giải truy hồi cho thấy thời gian kỳ vọng là `Θ(n log n)`, dù trường hợp xấu nhất vẫn có thể là `Θ(n²)`.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, phân tích thuật toán ngẫu nhiên cần nêu rõ biến ngẫu nhiên, phân phối lựa chọn và đại lượng đang lấy kỳ vọng. Bài này xây dựng truy hồi cho QuickSort ngẫu nhiên, giải truy hồi theo hiệu hai phương trình liên tiếp, dẫn xuất số phép so sánh kỳ vọng chính xác và phân biệt bảo đảm kỳ vọng với bảo đảm xấu nhất.

## 1. Mô hình phân hoạch ngẫu nhiên

Xét QuickSort trên `n` khóa phân biệt. Ở mỗi lời gọi đệ quy:

1. Chọn một phần tử làm pivot, đều ngẫu nhiên trong `n` phần tử hiện tại.
2. Phân hoạch các phần tử còn lại thành nhóm nhỏ hơn và lớn hơn pivot.
3. Đặt pivot vào vị trí cuối cùng của nó.
4. Gọi đệ quy trên hai đoạn nằm hai phía pivot.

Giả sử phép phân hoạch tốn `Θ(n)` thời gian và pivot được chọn độc lập, đều ngẫu nhiên trong đoạn hiện tại. Nếu pivot có hạng `r` trong thứ tự tăng dần, với `1 ≤ r ≤ n`, hai bài toán con có kích thước:

\[
r-1\quad\text{và}\quad n-r.
\]

Vì pivot đều ngẫu nhiên, mỗi hạng `r` có xác suất `1/n`. Kích thước hai bài toán con vì thế là biến ngẫu nhiên, không phải luôn bằng `n/2`.

Giả định khóa phân biệt giúp mô tả hạng pivot duy nhất. Nếu có khóa trùng, cần xác định quy tắc phân hoạch và cách xử lý nhóm bằng pivot; phân tích có thể thay đổi, đặc biệt nếu dùng phân hoạch ba nhánh.

## 2. Xây dựng truy hồi bằng kỳ vọng có điều kiện

Gọi `T(n)` là thời gian chạy ngẫu nhiên của QuickSort trên `n` phần tử và:

\[
E_n=\mathbb{E}[T(n)].
\]

Gọi `R` là hạng của pivot được chọn. Theo quy tắc kỳ vọng toàn phần:

\[
\mathbb{E}[T(n)]
= \sum_{r=1}^{n}\Pr(R=r)
\,\mathbb{E}[T(n)\mid R=r].
\]

Vì `Pr(R=r)=1/n`, và khi biết pivot có hạng `r`, hai kích thước con là `r-1` và `n-r`, ta có:

\[
E_n=\frac{1}{n}\sum_{r=1}^{n}
\left(E_{r-1}+E_{n-r}+cn\right).
\]

trong đó `cn` biểu diễn chi phí phân hoạch tuyến tính ở lời gọi hiện tại; `c` là hằng số dương trong mô hình chi phí đơn giản. Truy hồi này áp dụng với `n ≥ 2`; các trường hợp `n=0` và `n=1` được xử lý bằng điều kiện cơ sở.

Rút gọn hai tổng bằng cách đổi chỉ số, mỗi kích thước từ `0` đến `n-1` xuất hiện đúng một lần trong mỗi tổng:

\[
\boxed{E_n=cn+\frac{2}{n}\sum_{k=0}^{n-1}E_k.}
\]

Với điều kiện cơ sở `E_0=E_1=Θ(1)` hoặc chọn bằng 0 trong mô hình chỉ đếm công việc phân hoạch, đây là truy hồi kỳ vọng cần giải. Điểm khác biệt so với truy hồi chia đôi là mọi kích thước con đều có thể xảy ra, với xác suất được phản ánh trong tổng.

## 3. Vì sao không thay kích thước con bằng `n/2`?

Một lỗi thường gặp là cho rằng pivot ngẫu nhiên sẽ luôn chia mảng gần đôi, rồi viết:

\[
E_n=2E_{n/2}+cn.
\]

Truy hồi này mô tả một thuật toán mà mỗi lần chia có kích thước gần bằng nhau, không mô tả QuickSort với pivot đều ngẫu nhiên. Pivot ngẫu nhiên có thể rơi vào đầu hoặc cuối đoạn; các lần chia rất lệch vẫn có xác suất dương.

Đúng là những phân hoạch cân bằng thường có lợi cho chiều sâu cây đệ quy, nhưng kỳ vọng phải tính trên tất cả các hạng pivot. Công thức trung bình:

\[
E_n=cn+\frac{1}{n}\sum_{r=1}^{n}
(E_{r-1}+E_{n-r}),
\]

giữ lại cả trường hợp cân bằng lẫn trường hợp lệch. Việc lấy kỳ vọng không đồng nghĩa với thay biến ngẫu nhiên bằng giá trị trung bình của nó trong một hàm đệ quy phi tuyến.

## 4. Giải truy hồi kỳ vọng bằng cách trừ hai phương trình

Ta bắt đầu từ:

\[
E_n=cn+\frac{2}{n}\sum_{k=0}^{n-1}E_k.
\tag{1}
\]

Nhân hai vế với `n`:

\[
nE_n=cn^2+2\sum_{k=0}^{n-1}E_k.
\tag{2}
\]

Viết phương trình tương ứng cho `n-1`:

\[
(n-1)E_{n-1}
=c(n-1)^2+2\sum_{k=0}^{n-2}E_k.
\tag{3}
\]

Lấy (2) trừ (3), với `n ≥ 3`. Hai tổng chỉ khác nhau ở số hạng cuối `E_{n-1}`:

\[
nE_n-(n-1)E_{n-1}
=c(2n-1)+2E_{n-1}.
\]

Sắp xếp lại:

\[
nE_n=(n+1)E_{n-1}+c(2n-1),
\]

hay:

\[
E_n=\left(1+\frac{1}{n}\right)E_{n-1}
+c\left(2-\frac{1}{n}\right).
\]

Chia hai vế cho `n+1`:

\[
\frac{E_n}{n+1}
=\frac{E_{n-1}}{n}+c\frac{2n-1}{n(n+1)}.
\]


Phân tích phân số:

\[
\frac{2n-1}{n(n+1)}
=-\frac{1}{n}+\frac{3}{n+1}.
\]

Khi cộng từ một hằng số cơ sở đến `n`, tổng các số hạng bên phải có bậc `Θ(\log n)` vì nó là tổ hợp của các tổng điều hòa. Do đó:

\[
\frac{E_n}{n+1}=Θ(\log n)
\quad\Longrightarrow\quad
\boxed{E_n=Θ(n\log n).}
\]

Như vậy, thời gian kỳ vọng của QuickSort ngẫu nhiên là `Θ(n log n)` khi chi phí phân hoạch tuyến tính và pivot được chọn đều ngẫu nhiên.

## 5. Truy hồi số phép so sánh và công thức chính xác

Ta có thể phân tích một đại lượng cụ thể hơn: số phép so sánh giữa pivot và các phần tử còn lại. Gọi `C_n` là số phép so sánh kỳ vọng khi sắp xếp `n` khóa phân biệt.

Trong một lời gọi với `n` phần tử, pivot được so sánh với `n-1` phần tử còn lại. Nếu pivot có hạng `r`, hai đoạn con có kích thước `r-1` và `n-r`. Vì thế:

\[
C_0=C_1=0,
\]

\[
C_n=(n-1)+\frac{1}{n}\sum_{r=1}^{n}
(C_{r-1}+C_{n-r}).
\]

Rút gọn:

\[
C_n=(n-1)+\frac{2}{n}\sum_{k=0}^{n-1}C_k.
\tag{4}
\]

Nhân (4) với `n`, rồi trừ phương trình ở `n-1`, ta được:

\[
nC_n=(n+1)C_{n-1}+2(n-1).
\]

Chia cho `n(n+1)` và cộng dồn:

\[
\frac{C_n}{n+1}
=\frac{C_{n-1}}{n}+\frac{2(n-1)}{n(n+1)}.
\]


Ta có:

\[
\frac{2(n-1)}{n(n+1)}
=-\frac{2}{n}+\frac{4}{n+1}.
\]

Với số điều hòa `H_n=1+1/2+\cdots+1/n`, cộng các số hạng và dùng `C_0=C_1=0`, thu được công thức:

\[
\boxed{C_n=2(n+1)H_n-4n.}
\]

Do `H_n=\ln n+Θ(1)`, suy ra:

\[
C_n=2n\ln n+Θ(n)=Θ(n\log n).
\]

Công thức chính xác này đếm phép so sánh trong mô hình phân hoạch chuẩn. Thời gian thực tế còn bao gồm đổi chỗ, truy cập bộ nhớ, chọn pivot và chi phí gọi hàm; các thao tác này vẫn cho cùng bậc `Θ(n log n)` trong mô hình thông thường.

## 6. Diễn giải bằng xác suất hai khóa được so sánh

Một cách nhìn khác giúp hiểu công thức `2(n+1)H_n-4n` là xét từng cặp khóa. Gọi các khóa sau khi sắp xếp là `z_1<z_2<...<z_n`. Với `i<j`, hai khóa `z_i` và `z_j` được so sánh khi nào?

Trong QuickSort ngẫu nhiên, hai khóa này được so sánh nếu một trong hai được chọn làm pivot đầu tiên trong đoạn gồm các khóa có hạng từ `i` đến `j`. Nếu một khóa ở giữa được chọn trước, hai khóa `z_i` và `z_j` rơi vào hai đoạn khác nhau và sẽ không còn được so sánh với nhau.

Trong đoạn đó có `j-i+1` khóa, và mỗi khóa có xác suất như nhau được chọn làm pivot đầu tiên. Vì hai đầu mút là `z_i` và `z_j`, xác suất cặp này được so sánh là:

\[
\Pr(X_{ij}=1)=\frac{2}{j-i+1}.
\]

Gọi `X_{ij}` là biến chỉ báo bằng 1 nếu cặp `(i,j)` được so sánh, bằng 0 nếu không. Tổng số phép so sánh:

\[
C=\sum_{1\le i<j\le n}X_{ij}.
\]

Theo tính tuyến tính của kỳ vọng, không cần các biến chỉ báo độc lập:

\[
\mathbb{E}[C]
= \sum_{1\le i<j\le n}\mathbb{E}[X_{ij}]
= \sum_{1\le i<j\le n}\frac{2}{j-i+1}.
\]

Đổi biến theo khoảng cách `d=j-i`, ta thu được:

\[
\mathbb{E}[C]
=2\sum_{d=1}^{n-1}\frac{n-d}{d+1}
=2(n+1)H_n-4n.
\]

Cách chứng minh này cho thấy vì sao kỳ vọng có bậc `n log n`: các cặp cách nhau một khoảng `d` đóng góp xác suất tỷ lệ nghịch với `d+1`, tạo ra tổng điều hòa.

## 7. Ví dụ với năm phần tử

Với `n=5`, pivot đầu tiên có thể có hạng 1, 2, 3, 4 hoặc 5, mỗi trường hợp xác suất `1/5`.

| Hạng pivot `r` | Kích thước trái | Kích thước phải |
|---:|---:|---:|
| 1 | 0 | 4 |
| 2 | 1 | 3 |
| 3 | 2 | 2 |
| 4 | 3 | 1 |
| 5 | 4 | 0 |

Vì vậy:

\[
E_5=5c+\frac{1}{5}\big(
E_0+E_4+E_1+E_3+E_2+E_2+E_3+E_1+E_4+E_0
\big).
\]


Nhóm các cặp đối xứng:

\[
E_5=5c+\frac{2}{5}(E_0+E_1+E_2+E_3+E_4).
\]

Truy hồi này lấy trung bình chi phí của năm cách phân hoạch có thể xảy ra. Trường hợp pivot ở giữa tạo hai đoạn cân bằng; pivot ở hai đầu tạo một đoạn rỗng và một đoạn gần kích thước `n`. Tất cả đều có trọng số xác suất như nhau.

## 8. Tổng quát hóa khi xác suất chọn pivot không đều

Giả sử pivot có hạng `r` với xác suất `p_r`, trong đó:

\[
p_r\ge0,\qquad \sum_{r=1}^{n}p_r=1.
\]

Khi đó truy hồi tổng quát là:

\[
E_n=cn+\sum_{r=1}^{n}p_r
\left(E_{r-1}+E_{n-r}\right).
\]

Nếu `p_r=1/n`, ta thu lại truy hồi của pivot đều ngẫu nhiên. Nếu phân phối thiên về các hạng gần giữa, các bài toán con thường cân bằng hơn; nếu thiên về hai đầu, cây đệ quy có thể sâu hơn. Tuy nhiên, chỉ nhìn kỳ vọng hạng pivot chưa đủ để kết luận độ phức tạp; phải phân tích toàn bộ phân phối và truy hồi tương ứng.

Việc chọn pivot bằng cách lấy mẫu vài phần tử rồi chọn trung vị mẫu tạo ra một phân phối hạng khác với phân phối đều. Phân tích đúng phải dùng xác suất pivot có từng hạng, không được tiếp tục giả định `1/n` nếu thuật toán đã thay đổi chính sách chọn pivot.

## 9. Kỳ vọng không phải bảo đảm xấu nhất

QuickSort ngẫu nhiên có thời gian kỳ vọng `Θ(n log n)`, nhưng một chuỗi lựa chọn pivot bất lợi vẫn có thể tạo ra phân hoạch kích thước `0` và `n-1` liên tiếp. Khi đó truy hồi chi phí có dạng:

\[
W_n=W_{n-1}+Θ(n),
\]

và tổng thời gian là `Θ(n²)`. Ngẫu nhiên hóa làm cho chuỗi lựa chọn bất lợi khó xảy ra theo mô hình xác suất, chứ không loại bỏ khả năng đó.

Cần phân biệt:

- **Worst-case theo mọi lựa chọn ngẫu nhiên:** thời gian lớn nhất có thể xảy ra vẫn là `Θ(n²)`.
- **Expected time:** kỳ vọng thời gian trên các lựa chọn pivot ngẫu nhiên là `Θ(n log n)` cho mọi đầu vào cố định có khóa phân biệt.
- **High-probability bound:** một phát biểu xác suất rằng thời gian không vượt một ngưỡng với xác suất ít nhất `1-δ`; nó mô tả phần đuôi của phân phối thời gian mà chỉ kỳ vọng không thể hiện và cần chứng minh riêng.

Một kỳ vọng nhỏ không tự động cho ta một cận xác suất cao. Ví dụ, bất đẳng thức Markov có thể chuyển kỳ vọng thành một cận xác suất thô, nhưng để có đuôi xác suất tốt hơn thường cần phân tích sâu hơn về biến ngẫu nhiên hoặc cấu trúc cây đệ quy.

## 10. Các giả định cần nêu trong truy hồi kỳ vọng

Khi xây dựng truy hồi cho phân hoạch ngẫu nhiên, cần xác định:

1. **Nguồn ngẫu nhiên:** pivot được chọn đều từ các phần tử hiện tại hay theo một phân phối khác.
2. **Tính độc lập:** lựa chọn pivot ở các lời gọi có tuân theo chính sách ngẫu nhiên mới và độc lập có điều kiện với lịch sử hay không.
3. **Chi phí phân hoạch:** mỗi lời gọi có thật sự tốn `Θ(n)` hay còn phụ thuộc dữ liệu và cách cài đặt.
4. **Kích thước bài toán con:** xác định chính xác theo hạng pivot và quy tắc xử lý khóa trùng.
5. **Đại lượng lấy kỳ vọng:** thời gian, số phép so sánh, số lần đổi chỗ hay chiều sâu đệ quy là các biến ngẫu nhiên khác nhau.
6. **Điều kiện cơ sở:** nêu chi phí cho kích thước 0, 1 hoặc ngưỡng chuyển sang thuật toán khác.

Nếu một thuật toán dùng ngẫu nhiên nhưng đầu vào cũng ngẫu nhiên, cần nói rõ kỳ vọng được lấy trên nguồn ngẫu nhiên nào. Có thể lấy kỳ vọng theo pivot với đầu vào cố định, theo dữ liệu đầu vào, hoặc đồng thời theo cả hai nguồn.

## 11. Những lỗi thường gặp

**Thay hai kích thước con bằng `n/2`.** Pivot đều ngẫu nhiên không bảo đảm mỗi lần phân hoạch cân bằng; phải cộng theo mọi hạng pivot.

**Quên xác suất `1/n`.** Truy hồi phải là trung bình có trọng số theo xác suất từng kết quả, không phải tổng không trọng số.

**Lấy kỳ vọng của hàm bằng hàm tại kỳ vọng.** Với truy hồi phi tuyến, nói chung `E[f(X)]` không bằng `f(E[X])`; cần điều kiện hóa theo biến ngẫu nhiên.

**Dùng cùng ký hiệu cho thời gian và số phép so sánh.** Hai đại lượng có thể có truy hồi tương tự nhưng hằng số và chi phí phụ khác nhau; phải định nghĩa biến đang phân tích.

**Kết luận worst-case là `Θ(n log n)`.** Đây là thời gian kỳ vọng; trường hợp xấu nhất theo chuỗi pivot vẫn là `Θ(n²)`.

**Bỏ qua khóa trùng.** Quy tắc phân hoạch hai nhánh có thể tạo ra những đoạn mất cân bằng khi nhiều khóa bằng nhau; cần nêu giả định hoặc dùng phân hoạch ba nhánh.

**Giả định mọi lần chọn pivot đều độc lập vô điều kiện.** Trong lời gọi đệ quy, tập phần tử còn lại phụ thuộc vào các phân hoạch trước. Có thể dùng tính ngẫu nhiên có điều kiện theo trạng thái hiện tại; không nên khẳng định độc lập vô điều kiện khi chưa chứng minh.

## 12. Quy trình xây dựng và giải truy hồi kỳ vọng

Khi phân tích một thuật toán phân hoạch ngẫu nhiên, hãy thực hiện:

1. **Định nghĩa biến ngẫu nhiên:** ví dụ `T(n)` là thời gian hoặc `C_n` là số phép so sánh.
2. **Liệt kê kết quả ngẫu nhiên:** xác định các hạng pivot hoặc kích thước phân hoạch có thể xảy ra.
3. **Tính xác suất:** viết `p_r` cho xác suất mỗi kết quả, kiểm tra tổng xác suất bằng 1.
4. **Điều kiện hóa:** viết chi phí kỳ vọng khi đã biết kết quả phân hoạch.
5. **Lấy kỳ vọng toàn phần:** cộng các chi phí có điều kiện theo xác suất.
6. **Rút gọn truy hồi:** đổi chỉ số hoặc ghép các tổng đối xứng khi phù hợp.
7. **Giải truy hồi:** có thể trừ hai phương trình liên tiếp, dùng tổng điều hòa, cây đệ quy hoặc quy nạp.
8. **Nêu loại bảo đảm:** phân biệt kỳ vọng, worst-case và cận xác suất cao.
9. **Kiểm tra giả định:** xác nhận chi phí phân hoạch, khóa trùng, cách chọn pivot và điều kiện cơ sở.

Truy hồi kỳ vọng cho phân hoạch ngẫu nhiên phải phản ánh phân phối của kích thước bài toán con. Với QuickSort chọn pivot đều, mỗi hạng pivot có xác suất `1/n`, dẫn đến truy hồi `E_n=cn+(2/n)ΣE_k` và nghiệm `Θ(n log n)`. Cách làm này là mẫu chung: xác định kết quả ngẫu nhiên, điều kiện hóa theo kết quả, lấy kỳ vọng toàn phần rồi giải truy hồi; đồng thời luôn giữ riêng kỳ vọng và trường hợp xấu nhất.
