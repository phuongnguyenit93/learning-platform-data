# Xác suất có điều kiện và công thức kỳ vọng toàn phần

Khi phân tích một thuật toán có yếu tố ngẫu nhiên hoặc xử lý nhiều loại đầu vào, một giá trị trung bình chung thường chưa đủ để giải thích chi phí. Ta cần biết thuật toán chạy như thế nào **khi một điều kiện cụ thể đã xảy ra**, rồi kết hợp các trường hợp theo xác suất của chúng. Xác suất có điều kiện mô tả xác suất trong một nhóm trường hợp; kỳ vọng có điều kiện mô tả chi phí trung bình trong nhóm đó.

Công thức kỳ vọng toàn phần ghép các nhóm thành một kỳ vọng chung:

\[
\boxed{\mathbb{E}[X]=\sum_{i=1}^{m}\mathbb{E}[X\mid B_i]\,P(B_i)}
\]

Trong đó \(B_1,\ldots,B_m\) là một phân hoạch của không gian mẫu: các biến cố đôi một không giao nhau và hợp của chúng bao phủ mọi khả năng. Trong phân tích thuật toán, \(X\) có thể là số phép so sánh, số lần truy cập, số bước thực hiện hoặc thời gian chạy. Công thức này giúp chuyển từ chi phí trong từng trường hợp sang chi phí kỳ vọng của toàn bộ tải.

## 1. Xác suất có điều kiện

Cho hai biến cố \(A\) và \(B\), với \(P(B)>0\). Xác suất của \(A\) khi biết \(B\) đã xảy ra được định nghĩa:

\[
\boxed{P(A\mid B)=\frac{P(A\cap B)}{P(B)}}
\]

Ta chỉ xét những kết quả thuộc \(B\), sau đó tính tỷ lệ trong số đó cũng thuộc \(A\).

Ví dụ, một dịch vụ nhận 100 yêu cầu, trong đó 80 yêu cầu là truy vấn đọc và 20 yêu cầu là truy vấn ghi. Trong 80 truy vấn đọc, 60 truy vấn có dữ liệu nằm trong cache. Gọi:

- \(R\): yêu cầu là truy vấn đọc.
- \(H\): yêu cầu được cache hit.

Khi đó:

\[
P(H\mid R)=\frac{60}{80}=0{,}75
\]

Đây là xác suất cache hit trong nhóm truy vấn đọc. Nó khác với \(P(H)\), xác suất cache hit trong toàn bộ yêu cầu, vì nhóm truy vấn ghi có thể có hành vi khác.

### Phân biệt xác suất chung và xác suất có điều kiện

- \(P(A)\): xác suất biến cố \(A\) trong toàn bộ không gian mẫu.
- \(P(A\cap B)\): xác suất cả \(A\) và \(B\) cùng xảy ra.
- \(P(A\mid B)\): xác suất \(A\) trong nhóm đã biết \(B\) xảy ra.

Không được thay \(P(A\mid B)\) bằng \(P(A)\) nếu chưa có cơ sở cho rằng \(A\) và \(B\) độc lập.

## 2. Quy tắc nhân và quan hệ với tính độc lập

Từ định nghĩa xác suất có điều kiện:

\[
P(A\cap B)=P(A\mid B)P(B)
\]

Nếu \(P(A)>0\), cũng có:

\[
P(A\cap B)=P(B\mid A)P(A)
\]

Hai biểu thức này cho phép tính xác suất đồng thời theo thứ tự điều kiện hóa khác nhau.

Hai biến cố \(A\) và \(B\) độc lập khi:

\[
P(A\mid B)=P(A)
\]

với điều kiện các xác suất có nghĩa; tương đương \(P(A\cap B)=P(A)P(B)\). Độc lập là một giả định cần được xác minh từ mô hình hoặc dữ liệu. Ví dụ, cache hit có thể phụ thuộc loại yêu cầu, kích thước dữ liệu, thời điểm truy cập và các truy vấn trước đó.

## 3. Công thức xác suất toàn phần

Giả sử \(B_1,\ldots,B_m\) là các biến cố:

- Đôi một không giao nhau: \(B_i\cap B_j=\varnothing\) nếu \(i\ne j\).
- Bao phủ toàn bộ không gian mẫu: \(\bigcup_i B_i=\Omega\).
- Có xác suất dương để xác suất có điều kiện được xác định.

Khi đó, với mọi biến cố \(A\):

\[
\boxed{P(A)=\sum_{i=1}^{m}P(A\mid B_i)P(B_i)}
\]

Ta chia xác suất \(A\) thành các phần theo từng trường hợp \(B_i\). Mỗi phần là xác suất xảy ra trường hợp \(B_i\), nhân với xác suất \(A\) trong trường hợp đó.

### Ví dụ: xác suất cache hit của toàn hệ thống

Giả sử hệ thống có hai loại yêu cầu:

| Loại yêu cầu | Xác suất loại yêu cầu | Xác suất cache hit trong loại |
|---|---:|---:|
| Đọc | 0,8 | 0,75 |
| Ghi | 0,2 | 0,10 |

Gọi \(H\) là biến cố cache hit. Hai loại yêu cầu tạo thành một phân hoạch, do đó:

\[
\begin{aligned}
P(H)
&=P(H\mid R)P(R)+P(H\mid W)P(W)\\
&=0{,}75\cdot0{,}8+0{,}10\cdot0{,}2\\
&=0{,}62
\end{aligned}
\]

Xác suất cache hit chung là 0,62. Không thể chỉ lấy xác suất hit của truy vấn đọc làm xác suất hit của toàn hệ thống.

## 4. Kỳ vọng có điều kiện

Với biến ngẫu nhiên rời rạc \(X\), kỳ vọng có điều kiện khi biến cố \(B\) xảy ra là:

\[
\mathbb{E}[X\mid B]
=\sum_x x\,P(X=x\mid B)
\]

Đây là giá trị trung bình của \(X\) trong nhóm trường hợp thỏa \(B\). Nếu \(X\) là chi phí thuật toán, \(\mathbb{E}[X\mid B]\) cho biết số đơn vị công việc trung bình khi biết đầu vào hoặc trạng thái thuộc nhóm \(B\).

Ví dụ, khi biết một truy vấn là cache hit, thời gian phục vụ trung bình có thể là 2 ms; khi biết truy vấn là cache miss, thời gian trung bình có thể là 20 ms. Hai con số này là các kỳ vọng có điều kiện khác nhau.

Nếu \(B\) có xác suất bằng 0, biểu thức \(\mathbb{E}[X\mid B]\) theo định nghĩa cơ bản không xác định. Trong mô hình liên tục, kỳ vọng có điều kiện theo một giá trị cụ thể thường được định nghĩa thông qua mật độ có điều kiện hoặc phiên bản kỳ vọng có điều kiện tổng quát.

## 5. Công thức kỳ vọng toàn phần

Nếu \(B_1,\ldots,B_m\) là một phân hoạch của không gian mẫu và \(X\) có kỳ vọng hữu hạn, thì:

\[
\boxed{\mathbb{E}[X]
=\sum_{i=1}^{m}\mathbb{E}[X\mid B_i]P(B_i)}
\]

Để hiểu công thức, hãy xét từng nhóm:

1. Trong nhóm \(B_i\), chi phí trung bình là \(\mathbb{E}[X\mid B_i]\).
2. Nhóm đó chiếm tỷ lệ \(P(B_i)\) trong toàn bộ trường hợp.
3. Đóng góp của nhóm vào trung bình chung là tích của hai giá trị.
4. Cộng đóng góp của mọi nhóm sẽ thu được kỳ vọng trên toàn bộ không gian mẫu.

Đây là trung bình có trọng số. Trọng số phải là xác suất của chính nhóm đang xét; tổng các trọng số bằng 1.

### Ví dụ tính thời gian phục vụ

Một hệ thống có hai đường xử lý:

- Với xác suất 0,7, yêu cầu được phục vụ bằng cache và mất trung bình 3 ms.
- Với xác suất 0,3, yêu cầu phải đọc dữ liệu từ kho lưu trữ và mất trung bình 18 ms.

Gọi \(T\) là thời gian phục vụ. Kỳ vọng:

\[
\begin{aligned}
\mathbb{E}[T]
&=3\cdot0{,}7+18\cdot0{,}3\\
&=2{,}1+5{,}4\\
&=7{,}5\text{ ms}
\end{aligned}
\]

Thời gian trung bình là 7,5 ms theo mô hình xác suất đã cho. Kết quả này không có nghĩa mọi yêu cầu hoàn thành trong 7,5 ms, cũng không mô tả trực tiếp độ trễ p95 hay p99.

## 6. Áp dụng vào phân tích thời gian chạy thuật toán

Gọi \(T\) là biến ngẫu nhiên biểu diễn số phép toán hoặc thời gian chạy. Tính ngẫu nhiên có thể đến từ:

- **Đầu vào ngẫu nhiên:** dữ liệu được lấy từ một phân phối xác suất.
- **Lựa chọn ngẫu nhiên của thuật toán:** thuật toán tự tung đồng xu, chọn pivot hoặc lấy mẫu.
- **Cả hai nguồn:** đầu vào và quyết định bên trong thuật toán đều ngẫu nhiên.

Ta có thể điều kiện hóa theo loại đầu vào, trạng thái thực thi hoặc quyết định ngẫu nhiên đầu tiên. Sau khi tính chi phí kỳ vọng trong mỗi trường hợp, dùng công thức kỳ vọng toàn phần để ghép lại.

Ví dụ, nếu \(B_i\) mô tả lớp đầu vào thứ \(i\), thì:

\[
\mathbb{E}[T(n)]
=\sum_i P(B_i)\mathbb{E}[T(n)\mid B_i]
\]

Phải nêu rõ phân phối đầu vào hoặc cơ chế ngẫu nhiên của thuật toán. Không có một giá trị average-case duy nhất nếu chưa xác định mô hình xác suất.

## 7. Ví dụ: tìm kiếm tuyến tính khi truy vấn có thể thành công hoặc thất bại

Cho danh sách có \(n\) phần tử. Thuật toán tìm kiếm tuyến tính kiểm tra từ đầu đến cuối và dừng khi tìm thấy mục tiêu.

Gọi:

- \(H\): mục tiêu xuất hiện trong danh sách.
- \(\bar H\): mục tiêu không xuất hiện.
- \(C\): số phép so sánh.

Giả sử:

\[
P(H)=0{,}8,\qquad P(\bar H)=0{,}2
\]

Khi biết mục tiêu xuất hiện, giả sử vị trí xuất hiện đầu tiên phân bố đều. Khi đó:

\[
\mathbb{E}[C\mid H]=\frac{n+1}{2}
\]

Khi biết mục tiêu không xuất hiện, thuật toán phải quét hết danh sách:

\[
\mathbb{E}[C\mid\bar H]=n
\]

Áp dụng kỳ vọng toàn phần:

\[
\begin{aligned}
\mathbb{E}[C]
&=P(H)\mathbb{E}[C\mid H]
+P(\bar H)\mathbb{E}[C\mid\bar H]\\
&=0{,}8\frac{n+1}{2}+0{,}2n\\
&=0{,}6n+0{,}4
\end{aligned}
\]

Vì vậy, kỳ vọng số phép so sánh là \(\Theta(n)\). Công thức đã tính riêng chi phí khi tìm thấy và khi không tìm thấy, thay vì giả định mọi truy vấn đều thành công.

Nếu xác suất thành công hoặc phân phối vị trí thay đổi, cần thay các giá trị có điều kiện tương ứng rồi tính lại. Worst-case vẫn là \(n\) phép so sánh.

## 8. Điều kiện hóa theo kết quả của một bước ngẫu nhiên

Một thuật toán ngẫu nhiên có thể được phân tích bằng cách xét kết quả của bước ngẫu nhiên đầu tiên. Gọi \(R\) là kết quả của bước đó. Khi biết \(R=r\), phần công việc còn lại có thể trở thành một bài toán nhỏ hơn với chi phí kỳ vọng dễ mô tả.

Nếu \(R\) nhận các giá trị \(r_1,\ldots,r_m\), ta có:

\[
\mathbb{E}[T]
=\sum_{i=1}^{m}P(R=r_i)\mathbb{E}[T\mid R=r_i]
\]

Đây là cách thường dùng để thiết lập truy hồi cho thời gian kỳ vọng của thuật toán chia để trị ngẫu nhiên. Mấu chốt là xác định đầy đủ các kết quả có thể xảy ra của bước ngẫu nhiên và xác suất của chúng.

## 9. Ví dụ: kỳ vọng số phép so sánh của Randomized Quicksort

Giả sử các khóa đôi một khác nhau và pivot được chọn đều trong \(n\) phần tử. Sau khi phân hoạch, nếu pivot có hạng \(r+1\), hai bài toán con có kích thước \(r\) và \(n-1-r\), với \(r\) chạy từ 0 đến \(n-1\).

Gọi \(C_n\) là số phép so sánh của Randomized Quicksort và \(C_0=C_1=0\). Bước phân hoạch so sánh pivot với \(n-1\) phần tử còn lại. Điều kiện theo hạng pivot:

\[
\mathbb{E}[C_n\mid R=r]
=(n-1)+\mathbb{E}[C_r]+\mathbb{E}[C_{n-1-r}]
\]

Mỗi hạng pivot có xác suất \(1/n\). Theo công thức kỳ vọng toàn phần:

\[
\begin{aligned}
\mathbb{E}[C_n]
&=\frac1n\sum_{r=0}^{n-1}
\left(n-1+\mathbb{E}[C_r]
+\mathbb{E}[C_{n-1-r}]\right)\\
&=n-1+\frac{2}{n}\sum_{k=0}^{n-1}\mathbb{E}[C_k]
\end{aligned}
\]

Đây là truy hồi kỳ vọng cho số phép so sánh. Lời giải của nó là:

\[
\mathbb{E}[C_n]=2(n+1)H_n-4n
\]

trong đó:

\[
H_n=\sum_{k=1}^{n}\frac1k
\]

là số điều hòa thứ \(n\). Vì \(H_n=\ln n+O(1)\), ta có:

\[
\mathbb{E}[C_n]=\Theta(n\log n)
\]

Phân tích này cho thấy cách dùng kỳ vọng toàn phần: điều kiện hóa theo hạng pivot, tính chi phí hai lời gọi đệ quy, rồi lấy trung bình theo phân phối pivot. Kết quả là kỳ vọng trên lựa chọn pivot; nếu đầu vào cũng ngẫu nhiên, cần xác định thêm cách lấy trung bình theo đầu vào.

## 10. Điều kiện hóa theo lớp đầu vào và theo ngẫu nhiên của thuật toán

Hai nguồn ngẫu nhiên cần được tách bạch. Gọi \(I\) là lớp đầu vào và \(R\) là quyết định ngẫu nhiên của thuật toán. Khi đó có thể điều kiện hóa theo cả hai:

\[
\mathbb{E}[T]
=\sum_i P(I=i)\sum_r
P(R=r\mid I=i)\mathbb{E}[T\mid I=i,R=r]
\]

Biểu thức này nhấn mạnh rằng phân phối của quyết định ngẫu nhiên có thể phụ thuộc đầu vào. Ví dụ, thuật toán chọn ngẫu nhiên một phần tử trong mảng thì xác suất chọn mỗi vị trí có thể đều nhau, nhưng lớp đầu vào vẫn quyết định kích thước và cấu trúc của các bài toán con.

Khi thuật toán có tính ngẫu nhiên nhưng đầu vào được cố định, ta thường tính kỳ vọng theo các lựa chọn ngẫu nhiên của thuật toán. Khi phân tích average-case trên đầu vào, ta tính kỳ vọng theo phân phối đầu vào. Nếu cả hai cùng ngẫu nhiên, kỳ vọng phải lấy theo phân phối kết hợp hoặc dùng kỳ vọng lồng như công thức trên.

## 11. Định lý Bayes: đảo chiều điều kiện

Đôi khi ta biết xác suất một dấu hiệu xuất hiện trong từng nhóm, nhưng cần suy ra nhóm có khả năng thuộc về một yêu cầu đã quan sát. Định lý Bayes cho phép đảo chiều điều kiện:

\[
\boxed{P(B_i\mid A)
=\frac{P(A\mid B_i)P(B_i)}{P(A)}}
\]

Kết hợp với xác suất toàn phần:

\[
P(A)=\sum_jP(A\mid B_j)P(B_j)
\]

Bayes hữu ích khi diễn giải dữ liệu quan sát để cập nhật giả định về lớp đầu vào.

Ví dụ, nếu một yêu cầu có đặc điểm \(A\), ta muốn biết xác suất nó thuộc lớp \(B\). Cần cả:

- Tỷ lệ ban đầu \(P(B)\).
- Khả năng quan sát đặc điểm đó trong lớp \(P(A\mid B)\).
- Xác suất chung quan sát đặc điểm \(P(A)\).

Không thể suy ra \(P(B\mid A)\) chỉ từ \(P(A\mid B)\). Hai xác suất này thường khác nhau.

## 12. Vì sao phải chọn phân hoạch phù hợp?

Kỳ vọng toàn phần đúng với mọi phân hoạch hợp lệ, nhưng cách chia nhóm ảnh hưởng độ dễ tính toán và khả năng giải thích.

Một phân hoạch hữu ích nên:

- Bao phủ tất cả trường hợp có thể xảy ra.
- Không đếm một trường hợp ở nhiều nhóm.
- Có xác suất từng nhóm xác định được.
- Làm cho kỳ vọng có điều kiện trong từng nhóm dễ tính.
- Phản ánh yếu tố thực sự chi phối chi phí thuật toán.

Ví dụ, với một dịch vụ tìm kiếm, có thể phân nhóm theo cache hit/miss. Với thuật toán sắp xếp ngẫu nhiên, có thể phân nhóm theo hạng pivot. Với thuật toán đồ thị, có thể phân nhóm theo số cạnh hoặc cấu trúc thành phần liên thông nếu các đặc điểm đó ảnh hưởng số bước.

Không nhất thiết phải chia theo từng đầu vào riêng lẻ. Một phân hoạch quá chi tiết có thể làm phép tính dài mà không giúp hiểu thêm; một phân hoạch quá thô có thể che mất những khác biệt quan trọng về chi phí.

## 13. Kỳ vọng toàn phần không thay thế worst-case

Kỳ vọng là trung bình có trọng số theo mô hình xác suất. Nó không phải giới hạn cho mọi lần chạy.

Một thuật toán có thể có:

- Kỳ vọng nhỏ vì trường hợp rẻ xảy ra thường xuyên.
- Một số trường hợp hiếm nhưng chi phí rất lớn.
- Worst-case tăng nhanh theo kích thước đầu vào.

Ví dụ cache ở trên có thời gian trung bình 7,5 ms, nhưng một cache miss vẫn có thể mất 18 ms theo mô hình. Nếu yêu cầu hệ thống cần bảo đảm độ trễ tối đa, phải phân tích worst-case hoặc một phân vị phù hợp, không chỉ dùng kỳ vọng.

Tương tự, kết quả kỳ vọng \(\Theta(n\log n)\) của Randomized Quicksort không khẳng định mọi lần chọn pivot đều có chi phí đó. Một chuỗi lựa chọn pivot bất lợi vẫn có thể tạo ra thời gian \(\Theta(n^2)\).

## 14. Những lỗi thường gặp

**Nhầm \(P(A\mid B)\) với \(P(A)\).** Xác suất trong một nhóm có thể khác tỷ lệ của toàn bộ dữ liệu.

**Nhầm \(P(A\mid B)\) với \(P(B\mid A)\).** Đảo chiều điều kiện cần dùng định lý Bayes.

**Giả định độc lập mà không chứng minh.** Loại yêu cầu, kích thước đầu vào và trạng thái cache thường có tương quan.

**Chia nhóm không đầy đủ.** Nếu bỏ sót trường hợp, tổng xác suất các nhóm nhỏ hơn 1 và công thức kỳ vọng bị thiếu phần chi phí.

**Đếm trùng các nhóm.** Nếu hai nhóm giao nhau, một trường hợp có thể bị tính nhiều lần.

**Dùng xác suất của nhóm sai trọng số.** Mỗi kỳ vọng có điều kiện phải được nhân với xác suất của đúng biến cố điều kiện đó.

**Tính trung bình không điều kiện từ các trung bình nhóm bằng nhau.** Chỉ được lấy trung bình số học nếu các nhóm có xác suất bằng nhau; thông thường phải dùng trung bình có trọng số.

**Nhầm kỳ vọng theo đầu vào với kỳ vọng theo ngẫu nhiên thuật toán.** Cần nêu rõ nguồn ngẫu nhiên đang được lấy trung bình.

**Dùng kỳ vọng để tuyên bố bảo đảm worst-case hoặc p95.** Kỳ vọng không xác định trực tiếp các giới hạn đó.

**Bỏ qua chi phí ngoài số phép toán.** Nếu mục tiêu là thời gian thực tế, cần tính chi phí truy cập bộ nhớ, I/O, đồng bộ hoặc khởi tạo tương ứng trong từng nhóm.

## 15. Quy trình áp dụng công thức kỳ vọng toàn phần

Khi phân tích một thuật toán hoặc hệ thống có nhiều trường hợp, hãy thực hiện:

1. **Chọn đại lượng cần đo:** số phép so sánh, số lần truy cập, số thao tác hoặc thời gian chạy.
2. **Xác định nguồn ngẫu nhiên:** đầu vào, lựa chọn ngẫu nhiên trong thuật toán hay cả hai.
3. **Chọn biến cố điều kiện:** lớp đầu vào, nhánh thực thi, trạng thái cache, hạng pivot hoặc kết quả của bước ngẫu nhiên.
4. **Tạo phân hoạch:** các trường hợp phải đôi một loại trừ và bao phủ toàn bộ khả năng.
5. **Tính xác suất từng trường hợp:** bảo đảm các xác suất không bị nhầm với xác suất có điều kiện.
6. **Tính chi phí có điều kiện:** phân tích thuật toán trong từng nhóm.
7. **Ghép bằng kỳ vọng toàn phần:** nhân mỗi chi phí có điều kiện với xác suất nhóm và cộng lại.
8. **Rút gọn theo \(n\):** xác định bậc tăng trưởng khi kích thước đầu vào tăng.
9. **Đối chiếu worst-case:** báo riêng cận xấu nhất và các giả định xác suất.
10. **Kiểm tra mô hình:** phân phối có đại diện cho tải thực tế không, các nhóm có phụ thuộc nhau không và chi phí đo có phù hợp không?

## 16. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán có xác suất 0,6 chạy nhánh A với chi phí kỳ vọng 10 phép toán và xác suất 0,4 chạy nhánh B với chi phí kỳ vọng 25 phép toán. Kỳ vọng tổng là bao nhiêu?

Đáp án:

\[
\mathbb{E}[T]=0{,}6\cdot10+0{,}4\cdot25=16
\]

**Bài 2.** Một yêu cầu thuộc nhóm đọc với xác suất 0,75 và nhóm ghi với xác suất 0,25. Xác suất cache hit trong hai nhóm lần lượt là 0,8 và 0,2. Xác suất cache hit chung là bao nhiêu?

Đáp án:

\[
P(H)=0{,}8\cdot0{,}75+0{,}2\cdot0{,}25=0{,}65
\]

**Bài 3.** Tại sao không thể dùng \(P(A)\) thay cho \(P(A\mid B)\) khi tính chi phí trong một lớp đầu vào?

Đáp án: Vì \(P(A)\) tính trên toàn bộ không gian mẫu, còn \(P(A\mid B)\) chỉ tính trong nhóm đã biết \(B\) xảy ra. Hai giá trị chỉ bằng nhau khi có điều kiện độc lập phù hợp.

**Bài 4.** Trong tìm kiếm tuyến tính, xác suất tìm thấy là 0,9. Khi tìm thấy, vị trí đầu tiên phân bố đều; khi không tìm thấy, thuật toán quét hết \(n\) phần tử. Kỳ vọng số phép so sánh là gì?

Đáp án:

\[
\mathbb{E}[C]=0{,}9\frac{n+1}{2}+0{,}1n
=0{,}55n+0{,}45
\]

**Bài 5.** Randomized Quicksort chọn pivot đều trong \(n\) khóa khác nhau. Vì sao khi lập truy hồi kỳ vọng phải cộng theo mọi hạng pivot?

Đáp án: Vì kích thước hai bài toán con phụ thuộc hạng pivot. Hạng pivot tạo thành một phân hoạch với xác suất \(1/n\) cho mỗi hạng, nên kỳ vọng tổng phải là trung bình có trọng số của các chi phí có điều kiện.

**Bài 6.** Một thuật toán có kỳ vọng \(O(n)\). Có thể kết luận worst-case là \(O(n)\) không?

Đáp án: Không. Kỳ vọng nhỏ có thể cùng tồn tại với những trường hợp hiếm có chi phí lớn; cần phân tích worst-case riêng.

## 17. Kết luận

Xác suất có điều kiện giúp mô tả một biến cố hoặc chi phí trong một nhóm trường hợp đã biết. Công thức kỳ vọng toàn phần kết hợp các nhóm thành giá trị trung bình chung:

\[
\mathbb{E}[X]=\sum_i\mathbb{E}[X\mid B_i]P(B_i)
\]

Trong phân tích thuật toán, có thể điều kiện hóa theo lớp đầu vào, nhánh thực thi hoặc kết quả của một bước ngẫu nhiên. Cách làm này tạo ra các truy hồi kỳ vọng như trong Randomized Quicksort và giúp đánh giá tải có nhiều loại yêu cầu. Để kết luận chính xác, phải xác định rõ phân hoạch, xác suất từng nhóm, chi phí có điều kiện và nguồn ngẫu nhiên; đồng thời báo riêng worst-case vì kỳ vọng không phải bảo đảm cho từng lần chạy.
