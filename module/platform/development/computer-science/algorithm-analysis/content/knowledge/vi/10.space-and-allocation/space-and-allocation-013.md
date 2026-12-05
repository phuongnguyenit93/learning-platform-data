# Chi phí biểu diễn một phần tử khi kích thước giá trị không cố định

Trong nhiều bài toán cơ bản, ta giả định mỗi phần tử chiếm một từ máy có kích thước cố định. Khi đó, một mảng \(n\) phần tử thường cần \(O(n)\) bộ nhớ và phép toán trên một phần tử có thể được xem là \(O(1)\). Giả định này hữu ích, nhưng không đúng với mọi loại dữ liệu. Một số nguyên có thể tăng lên hàng triệu bit; một chuỗi có thể dài từ vài byte đến nhiều megabyte; một bản ghi có thể chứa danh sách hoặc trường văn bản có độ dài thay đổi.

Khi kích thước biểu diễn của một phần tử không cố định, không gian và thời gian cần được phân tích theo **độ dài biểu diễn thực tế**. Chỉ đếm số phần tử \(n\) có thể che khuất phần lớn chi phí. Hai mảng cùng có một nghìn phần tử nhưng một mảng chứa số nguyên 32 bit, còn mảng kia chứa chuỗi dài biến thiên, có thể có nhu cầu bộ nhớ và chi phí xử lý rất khác nhau.

Bài học thuộc chương **Không gian và cấp phát** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Trong bài này, ta tập trung xác định kích thước biểu diễn của một phần tử, cộng kích thước của nhiều phần tử và phân tích chi phí thao tác trên dữ liệu có độ dài thay đổi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt mô hình từ máy có kích thước cố định với mô hình phân tích theo bit.
- Ước lượng độ dài biểu diễn của số nguyên lớn và chuỗi.
- Tính bộ nhớ của tập hợp phần tử có kích thước không đồng nhất.
- Phân tích chi phí so sánh, cộng, nhân, băm và sao chép phần tử có độ dài biến thiên.
- Chọn biến kích thước phù hợp: số phần tử, số bit, số byte hoặc tổng độ dài dữ liệu.
- Nhận biết khi một thuật toán đa thức theo giá trị số trở thành giả đa thức theo độ dài đầu vào.
- Báo cáo rõ giả định về mã hóa, biểu diễn và đơn vị đo.

## 1. Vì sao không thể luôn xem mỗi phần tử là một đơn vị cố định?

Giả sử một thuật toán nhận danh sách \(A\) gồm \(n\) phần tử. Nếu mỗi phần tử có kích thước cố định \(w\) byte, phần dữ liệu thô cần:

\[
S(A)=wn=\Theta(n)
\]

Nhưng nếu phần tử thứ \(i\) có độ dài biểu diễn \(b_i\) bit, tổng kích thước dữ liệu là:

\[
B(A)=\sum_{i=1}^{n}b_i
\]

Số byte tối thiểu để lưu các bit này xấp xỉ:

\[
\left\lceil\frac{\sum_{i=1}^{n}b_i}{8}\right\rceil
\]

chưa tính metadata, con trỏ, căn chỉnh bộ nhớ và phần dung lượng dự phòng của bộ cấp phát.

Nếu độ dài mỗi phần tử khác nhau, không thể suy ra tổng bộ nhớ chỉ từ \(n\). Ta cần thêm một trong các đại lượng:

- \(b_i\): độ dài biểu diễn của phần tử thứ \(i\).
- \(b_{\max}=\max_i b_i\): độ dài lớn nhất của một phần tử.
- \(B=\sum_i b_i\): tổng độ dài biểu diễn của toàn bộ phần tử.

Từ đó có các cận:

\[
B\leq n b_{\max}
\]

Nếu mọi phần tử có độ dài không quá \(L\), bộ nhớ dữ liệu là \(O(nL)\). Nếu đã biết tổng độ dài \(B\), cách viết \(O(B)\) mô tả trực tiếp hơn lượng dữ liệu cần lưu.

## 2. Hai mô hình tính toán: từ máy và theo bit

### Mô hình RAM với từ máy cố định

Trong mô hình RAM đơn giản, ta giả định một từ máy có thể chứa số nguyên trong một miền giới hạn và các thao tác cơ bản trên từ máy có chi phí hằng số. Với từ máy \(w\) bit:

- Một số nguyên nằm trong miền biểu diễn của một từ có thể được lưu trong \(O(1)\) từ.
- Truy cập một từ hoặc cộng hai số nguyên vừa trong từ thường được xem là \(O(1)\).
- Một mảng \(n\) số nguyên từ máy cần \(O(n)\) từ.

Mô hình này phù hợp khi dữ liệu thực sự bị giới hạn bởi kiểu số cố định, chẳng hạn số nguyên 32 bit hoặc 64 bit, và thuật toán không cần xử lý giá trị vượt miền đó.

### Mô hình theo bit

Khi số nguyên có thể dài tùy ý, một giá trị có thể cần nhiều từ máy. Khi đó, ta phân tích theo số bit của biểu diễn.

Với số nguyên dương \(x\), số bit trong biểu diễn nhị phân không dấu là:

\[
b(x)=\lfloor\log_2 x\rfloor+1
\]

Với số nguyên có dấu, dấu và quy ước mã hóa có thể thêm một lượng bit hoặc metadata; về bậc tăng trưởng, độ dài vẫn là:

\[
b(x)=\Theta(1+\log_2(|x|+1))
\]

Số 0 cũng cần ít nhất một đơn vị biểu diễn, vì vậy biểu thức có hằng số cộng thêm để tránh độ dài bằng 0.

Một số nguyên có \(b\) bit cần \(O(b)\) bit lưu trữ, tương đương \(O(b/w)\) từ máy nếu mỗi từ có \(w\) bit. Phép cộng hai số nguyên \(b\) bit không còn là thao tác hằng số trong mô hình theo bit; thuật toán cộng cơ bản cần \(O(b)\) thao tác bit.

### Chọn mô hình phù hợp

| Loại dữ liệu và giả định | Mô hình thường phù hợp |
| --- | --- |
| Số nguyên luôn nằm trong kiểu 32 hoặc 64 bit | RAM theo từ máy |
| Số nguyên tùy ý, có thể tăng độ dài | Phân tích theo bit |
| Chuỗi có độ dài biến thiên | Số byte hoặc số ký tự/code point, nêu rõ đơn vị |
| Tệp lớn và xử lý theo khối | Mô hình I/O và số byte/khối |
| Bản ghi gồm nhiều trường có độ dài khác nhau | Tổng độ dài biểu diễn của các trường |

Không có một mô hình duy nhất phù hợp cho mọi bài toán. Điều quan trọng là nêu rõ mô hình trước khi đưa ra kết luận về thời gian hoặc bộ nhớ.

## 3. Biểu diễn số nguyên lớn

### Độ dài biểu diễn tăng theo logarit của giá trị

Một số nguyên dương \(x\) có \(b\) bit khi:

\[
2^{b-1}\leq x<2^b
\]

Do đó, số bit tăng theo logarit của giá trị số. Ví dụ, tăng giá trị từ \(x\) lên khoảng \(2x\) thường chỉ làm độ dài biểu diễn tăng thêm xấp xỉ một bit, trong khi tăng số bit từ \(b\) lên \(2b\) cho phép biểu diễn giá trị lớn hơn theo cấp số mũ.

Điều này tạo ra hai biến kích thước khác nhau:

- \(x\): giá trị số được biểu diễn.
- \(b=\Theta(\log x)\): độ dài biểu diễn của giá trị.

Không được thay thế \(x\) và \(b\) cho nhau khi phân tích.

### Ví dụ: lưu trữ các số có cùng số bit

Giả sử có \(n\) số nguyên, mỗi số có không quá \(b\) bit. Phần dữ liệu số cần:

\[
S(n,b)=O(nb)\text{ bit}
\]

Nếu dùng từ máy \(w\) bit, cận tương ứng là:

\[
O\left(n\left\lceil\frac bw\right\rceil\right)
\text{ từ máy}
\]

Nếu độ dài mỗi số khác nhau, gọi \(b_i\) là số bit của số thứ \(i\), tổng phần dữ liệu là \(O(\sum_i b_i)\) bit.

### Các thao tác số học

Với hai số nguyên có tối đa \(b\) bit:

- So sánh có thể cần xem tối đa \(O(b)\) bit trong trường hợp xấu nhất.
- Cộng và trừ bằng thuật toán cơ bản cần \(O(b)\) thao tác bit.
- Nhân kiểu phổ thông cần \(O(b^2)\) thao tác bit; các thuật toán nhân nhanh có thể cải thiện cận này.
- Chia số nguyên lớn cũng có chi phí phụ thuộc độ dài toán hạng và thuật toán chia được dùng.

Các cận này mô tả số thao tác bit trong những mô hình tương ứng. Thư viện số nguyên lớn có thể dùng nhiều thuật toán khác nhau tùy kích thước toán hạng.

## 4. Chuỗi và mã hóa văn bản

Một chuỗi không nhất thiết có số byte bằng số ký tự mà người dùng nhìn thấy. Trước khi phân tích, cần xác định đơn vị độ dài.

Các đại lượng thường gặp:

- Số byte: lượng dữ liệu được mã hóa và lưu trữ.
- Số đơn vị mã (code unit): đơn vị cơ bản của một dạng mã hóa như UTF-16.
- Số code point: số điểm mã Unicode.
- Số grapheme cluster: số đơn vị ký tự mà người dùng thường cảm nhận được.

Các đại lượng này không luôn bằng nhau.

### UTF-8 và độ dài byte

Trong UTF-8, một code point được mã hóa bằng một đến bốn byte. Vì vậy, chuỗi có \(L\) code point có thể có số byte \(B_s\) khác \(L\), với:

\[
L\leq B_s\leq4L
\]

cho chuỗi văn bản Unicode hợp lệ được mã hóa UTF-8, nếu \(L\) đếm code point. Một số ký tự hiển thị có thể được tạo từ nhiều code point kết hợp, nên số grapheme cluster còn có thể khác.

Nếu thuật toán quét từng byte, thời gian thường được mô tả theo \(B_s\). Nếu thuật toán xử lý từng code point, nó phải giải mã chuỗi và thường có chi phí tuyến tính theo số byte hoặc số code point tùy cách cài đặt. Nếu thao tác trên grapheme cluster, việc phân đoạn có thể cần xử lý thêm quy tắc Unicode.

### Sao chép chuỗi

Sao chép một chuỗi dài \(B_s\) byte thường cần \(O(B_s)\) thời gian và \(O(B_s)\) bộ nhớ mới nếu tạo bản sao độc lập. Truyền tham chiếu đến chuỗi có thể chỉ cần \(O(1)\) bộ nhớ tham số, nhưng không làm giảm lượng bộ nhớ mà chuỗi gốc đang chiếm.

Ví dụ, nếu vòng lặp sao chép từng chuỗi trong danh sách:

~~~text
for s in strings:
    copy = clone(s)
    consume(copy)
~~~

với độ dài byte của chuỗi thứ \(i\) là \(B_i\), tổng lượng byte được sao chép là:

\[
\Theta\left(\sum_{i=1}^{n}B_i\right)
\]

Nếu mỗi bản sao được giải phóng trước lượt tiếp theo, bộ nhớ tạm đỉnh có thể là \(O(\max_i B_i)\). Nếu giữ mọi bản sao, bộ nhớ có thể là \(O(\sum_i B_i)\).

## 5. Tổng kích thước của tập phần tử biến thiên

Gọi \(b_i\) là độ dài biểu diễn của phần tử thứ \(i\). Khi lưu \(n\) phần tử, tổng phần dữ liệu là:

\[
B=\sum_{i=1}^{n}b_i
\]

Nếu mỗi phần tử còn cần metadata cố định \(h\) byte và \(B\) đang được đo bằng bit, tổng bộ nhớ tính theo byte gần với:

\[
S=h n+\Theta(B/8)
\]

Trong phân tích tiệm cận, metadata \(O(n)\) có thể nhỏ hơn tổng dữ liệu nếu \(B\) lớn, nhưng không nên bỏ qua khi các phần tử rất ngắn.

### Ví dụ: danh sách tên người dùng

Giả sử hệ thống lưu \(n\) tên người dùng. Độ dài byte tên thứ \(i\) là \(L_i\). Bộ nhớ dữ liệu chuỗi là:

\[
S_{\mathrm{strings}}=\Theta\left(\sum_{i=1}^{n}L_i\right)
\]

Nếu mỗi chuỗi được lưu như một đối tượng riêng, còn có metadata và con trỏ cho từng chuỗi, thường tạo thêm \(O(n)\) overhead. Nếu dùng một vùng byte liên tục cùng bảng offset, metadata cũng có thể được tổ chức theo \(O(n)\).

Nếu biết mỗi tên có tối đa \(L_{\max}\) byte, ta có cận trên:

\[
S=O(nL_{\max}+n)
\]

Nếu biết tổng độ dài thực tế \(B=\sum_iL_i\), cách viết \(O(B+n)\) phản ánh dữ liệu sát hơn.

### Ví dụ: ma trận số nguyên lớn

Một ma trận có \(r\) hàng và \(c\) cột, trong đó phần tử ở ô \((i,j)\) có \(b_{ij}\) bit. Tổng dữ liệu là:

\[
B=\sum_{i=1}^{r}\sum_{j=1}^{c}b_{ij}
\]

Nếu mọi phần tử có không quá \(b\) bit, bộ nhớ dữ liệu là \(O(rcb)\) bit. Nếu mỗi phần tử nằm trong kiểu số cố định, \(b\) bị chặn bởi hằng số và ta có thể rút gọn thành \(O(rc)\) từ máy.

## 6. Chi phí thao tác trên phần tử có độ dài biến thiên

Khi một thao tác đọc hoặc xử lý toàn bộ phần tử, chi phí thường phụ thuộc độ dài biểu diễn của nó.

### So sánh

So sánh hai số nguyên lớn có thể kiểm tra độ dài trước, sau đó so sánh các bit từ vị trí quan trọng nhất. Trong trường hợp xấu nhất, hai số có cùng độ dài và nhiều bit đầu giống nhau, nên cần xem đến \(O(b)\) bit.

So sánh hai chuỗi theo thứ tự từ điển thường dừng ở vị trí khác nhau đầu tiên. Nếu tiền tố chung có độ dài \(p\) byte hoặc đơn vị so sánh, chi phí có thể là \(O(p+1)\); trường hợp xấu nhất là \(O(\min(B_1,B_2))\), hoặc cần xem toàn bộ chuỗi ngắn hơn nếu một chuỗi là tiền tố của chuỗi kia.

Vì vậy, một phép so sánh không nhất thiết là \(O(1)\) khi khóa có độ dài không giới hạn.

### Băm

Tính hash của một chuỗi hoặc số nguyên lớn thường phải đọc biểu diễn của nó. Nếu chưa có hash lưu sẵn, thời gian tính hash thường là \(O(B_s)\) cho chuỗi \(B_s\) byte hoặc \(O(b)\) cho số nguyên \(b\) bit.

Một bảng băm có thể có số lần truy cập bucket kỳ vọng \(O(1)\), nhưng tổng chi phí truy vấn khóa biến độ dài còn phải tính thời gian băm và so sánh khóa. Với khóa dài \(L\), một truy vấn thường có phần chi phí ít nhất tỷ lệ với lượng dữ liệu khóa phải đọc, trừ khi dùng hash hoặc metadata đã được tính trước và được lưu lại.

### Sao chép và chuyển đổi

Nếu thao tác tạo bản sao độc lập của một phần tử, chi phí thời gian và bộ nhớ thường tỷ lệ với độ dài biểu diễn. Chuyển đổi từ chuỗi sang số, giải mã văn bản hoặc chuẩn hóa Unicode cũng cần đọc dữ liệu đầu vào và có chi phí theo độ dài.

### Cộng và nhân số nguyên lớn

Với hai toán hạng có tối đa \(b\) bit:

- Cộng/trừ theo từng bit có thời gian \(O(b)\).
- Nhân theo thuật toán phổ thông có thời gian \(O(b^2)\).
- Các thuật toán nhân nhanh giảm số phép toán khi \(b\) lớn, nhưng chi phí vẫn phụ thuộc \(b\).

Không nên lấy mô hình phép toán số học hằng số của RAM từ máy để áp dụng trực tiếp cho số nguyên có độ dài tùy ý.

## 7. Vòng lặp trên dữ liệu có độ dài biến thiên

Xét danh sách \(n\) chuỗi. Vòng lặp sau kiểm tra từng byte:

~~~text
for s in strings:
    for each byte in s:
        inspect(byte)
~~~

Gọi \(B_i\) là số byte của chuỗi thứ \(i\). Số thao tác tổng cộng là:

\[
T=\Theta\left(\sum_{i=1}^{n}B_i\right)
\]

Đặt \(B=\sum_i B_i\) là tổng số byte của tất cả chuỗi, ta có \(T=\Theta(B)\). Nếu chỉ dùng \(n\) để mô tả đầu vào, kết luận sẽ thiếu thông tin về độ dài dữ liệu.

### Mỗi phần tử có thêm chi phí cố định

Nếu mỗi chuỗi còn cần một thao tác khởi tạo hoặc kiểm tra hằng số, tổng có dạng:

\[
T(n)=\Theta\left(n+\sum_{i=1}^{n}B_i\right)
=\Theta(n+B)
\]

Thành phần \(n\) quan trọng khi nhiều phần tử rỗng hoặc rất ngắn. Chẳng hạn, một triệu chuỗi rỗng vẫn có chi phí duyệt một triệu phần tử và metadata, dù tổng số byte nội dung bằng 0.

### Giới hạn độ dài tối đa

Nếu mỗi phần tử có độ dài không quá \(L_{\max}\), ta có:

\[
B=\sum_{i=1}^{n}B_i\leq nL_{\max}
\]

Do đó, thời gian xử lý toàn bộ dữ liệu có cận \(O(nL_{\max})\). Nếu \(L_{\max}\) là hằng số cố định của ứng dụng, biểu thức rút gọn thành \(O(n)\). Nếu \(L_{\max}\) tăng theo đầu vào, không được bỏ tham số này.

## 8. Sắp xếp khóa có độ dài khác nhau

Một thuật toán sắp xếp so sánh thực hiện \(O(n\log n)\) lần so sánh trong các trường hợp phù hợp. Nếu mỗi khóa có độ dài biến thiên, mỗi lần so sánh có thể không hằng số.

Gọi \(L_{\max}\) là độ dài lớn nhất của một khóa theo đơn vị đang xét. Một cận thô cho sắp xếp so sánh là:

\[
O(n\log n\cdot L_{\max})
\]

vì mỗi phép so sánh có thể phải đọc đến \(L_{\max}\) đơn vị. Cận này có thể lỏng: nhiều cặp khóa khác nhau sớm, hoặc các tiền tố được tái sử dụng trong cấu trúc dữ liệu chuyên biệt.

Nếu tổng độ dài của tất cả khóa là \(B\), một số thuật toán sắp xếp chuỗi có thể khai thác tiền tố chung để có cận theo tổng số ký tự hoặc byte đã xử lý, nhưng kết quả phụ thuộc thuật toán và giả định về bảng chữ cái, cách truy cập và dữ liệu.

Điểm quan trọng là:

- \(O(n\log n)\) có thể đếm số phép so sánh.
- Thời gian thực tế còn phụ thuộc lượng dữ liệu được đọc trong các phép so sánh.
- Bộ nhớ có thể phụ thuộc cả số khóa và tổng độ dài khóa, cũng như bộ đệm hoặc bản sao được tạo.

## 9. Bản ghi có nhiều trường độ dài biến thiên

Một bản ghi có thể chứa số nguyên, chuỗi, danh sách con và trường tùy chọn. Gọi kích thước biểu diễn của bản ghi thứ \(i\) là:

\[
R_i=h_i+\sum_{j=1}^{k_i}b_{ij}
\]

trong đó \(h_i\) là metadata cố định hoặc phần header, còn \(b_{ij}\) là độ dài biểu diễn của trường thứ \(j\).

Với \(n\) bản ghi, tổng dữ liệu có dạng:

\[
B_R=\sum_{i=1}^{n}R_i
\]

Nếu thuật toán duyệt và đọc mọi trường đúng một lần, thời gian thường ít nhất tỷ lệ với tổng lượng dữ liệu phải đọc:

\[
T=\Omega(B_R)
\]

và có thể là \(\Theta(n+B_R)\) nếu mỗi bản ghi còn cần chi phí cố định để điều phối. Nếu thuật toán chỉ đọc một số trường được chọn, cần tính tổng độ dài của những trường thực sự được truy cập thay vì toàn bộ bản ghi.

### Ví dụ: xử lý đơn hàng

Một đơn hàng có mã đơn, thông tin khách hàng, danh sách mặt hàng và ghi chú tự do. Mã đơn có độ dài cố định, nhưng ghi chú và số lượng mặt hàng thay đổi. Nếu chỉ đếm số đơn hàng \(n\), ta bỏ qua lượng dữ liệu tăng theo số mặt hàng và độ dài ghi chú.

Có thể mô tả đầu vào bằng các tham số:

- \(n\): số đơn hàng.
- \(m\): tổng số dòng mặt hàng trong tất cả đơn.
- \(B_{\mathrm{note}}\): tổng số byte của các ghi chú.

Nếu thuật toán kiểm tra từng dòng hàng và quét toàn bộ ghi chú, thời gian có thể có dạng \(O(n+m+B_{\mathrm{note}})\), tùy chi phí xử lý từng trường. Đây là mô hình hữu ích hơn một biểu thức chỉ theo \(n\).

## 10. Kích thước giá trị và độ phức tạp giả đa thức

Một thuật toán có thể đa thức theo giá trị số \(W\), nhưng không đa thức theo độ dài biểu diễn của \(W\). Hiện tượng này thường xuất hiện trong thuật toán quy hoạch động dùng một giá trị số làm chỉ số mảng.

### Ví dụ: quy hoạch động theo tổng trọng lượng

Giả sử có \(n\) vật, mỗi vật có trọng lượng nguyên dương \(w_i\), và ba lô có sức chứa \(W\). Một cách quy hoạch động có thể dùng bảng kích thước \(O(nW)\) và thời gian \(O(nW)\).

Nếu đầu vào mã hóa \(W\) bằng nhị phân, độ dài biểu diễn của nó chỉ là:

\[
b=\Theta(\log W)
\]

Do đó \(O(nW)\) là đa thức theo giá trị \(W\), nhưng có thể tăng theo hàm mũ theo số bit \(b\), vì \(W\) có thể xấp xỉ \(2^b\).

Một thuật toán có thời gian đa thức theo giá trị số nhưng không đa thức theo độ dài mã hóa thường được gọi là **giả đa thức (pseudo-polynomial)**.

### Vì sao phân biệt này quan trọng?

Nếu sức chứa \(W=10^6\), bảng \(O(nW)\) có thể đã lớn. Nhưng nếu \(W\) được biểu diễn bằng vài chục bit, kích thước đầu vào theo bit vẫn nhỏ. Một thuật toán \(O(nW)\) không tự động là thuật toán thời gian đa thức theo kích thước đầu vào trong định nghĩa độ phức tạp thông dụng.

Khi đánh giá thuật toán số:

1. Xác định biến là giá trị số hay số bit.
2. Xác định đầu vào mã hóa nhị phân, đơn phân hay dạng khác.
3. Viết độ phức tạp theo cả giá trị và độ dài biểu diễn khi cần.
4. Không gọi thuật toán là đa thức theo kích thước đầu vào nếu chỉ chứng minh đa thức theo giá trị số.

## 11. Mã hóa và chi phí lưu trữ thực tế

Độ dài bit hoặc byte của nội dung chưa phải toàn bộ bộ nhớ mà chương trình sử dụng. Cách biểu diễn trong ngôn ngữ và bộ cấp phát có thể thêm phần quản lý.

### Đối tượng và con trỏ

Một chuỗi hoặc số nguyên lớn được lưu như đối tượng riêng có thể cần:

- Header mô tả kiểu, độ dài hoặc trạng thái đối tượng.
- Con trỏ hoặc tham chiếu từ cấu trúc chứa nó.
- Vùng dữ liệu chứa byte hoặc limb của số nguyên.
- Padding để căn chỉnh theo yêu cầu của bộ xử lý.
- Metadata của bộ cấp phát.

Nếu mỗi phần tử có overhead cố định \(h\) byte và nội dung có độ dài \(B_i\), tổng bộ nhớ của \(n\) đối tượng có dạng gần:

\[
S=\Theta\left(nh+\sum_{i=1}^{n}B_i\right)
\]

Khi phần tử rất ngắn, thành phần \(nh\) có thể chiếm tỷ lệ đáng kể. Khi nội dung rất dài, tổng byte dữ liệu có thể chi phối.

### Dung lượng dự phòng

Một buffer có capacity lớn hơn length. Nếu chuỗi có 80 byte nội dung nhưng vùng đệm cấp phát 128 byte, bộ nhớ được cấp phát cho nội dung là 128 byte cộng metadata, dù độ dài logic chỉ là 80 byte.

Với cấu trúc tăng dung lượng theo hệ số cố định, capacity thường không vượt quá một hằng số nhân với length sau khi đã có dữ liệu. Vì vậy, bậc tiệm cận vẫn tuyến tính theo số byte nội dung, nhưng hệ số sử dụng bộ nhớ có thể khác đáng kể.

### Nén và biểu diễn thưa

Nếu dữ liệu có cấu trúc lặp lại, mã hóa nén có thể giảm số byte cần lưu. Tuy nhiên:

- Kích thước nén phụ thuộc nội dung, không chỉ số phần tử.
- Nén và giải nén tiêu tốn thời gian.
- Dữ liệu ngẫu nhiên hoặc khó nén có thể không giảm kích thước.
- Cấu trúc chỉ lưu các giá trị khác 0 có thể tiết kiệm bộ nhớ cho ma trận thưa, nhưng cần lưu chỉ số và metadata.

Khi phân tích, hãy dùng kích thước của biểu diễn mà thuật toán thực sự nhận hoặc tạo ra.

## 12. Chi phí I/O theo tổng kích thước dữ liệu

Với dữ liệu có độ dài biến thiên, số bản ghi không đủ để dự đoán lượng I/O. Một tệp gồm \(n\) dòng ngắn có thể nhỏ hơn nhiều so với tệp gồm \(n\) dòng chứa văn bản dài.

Gọi \(B\) là tổng số byte cần đọc. Nếu thiết bị hoặc mô hình I/O truyền mỗi lần một khối \(M\) byte, số lần truyền khối tuần tự có bậc:

\[
\Theta\left(\left\lceil\frac{B}{M}\right\rceil\right)
\]

Nếu thuật toán đọc từng bản ghi và mỗi bản ghi có kích thước biến thiên \(R_i\), tổng byte là:

\[
B=\sum_{i=1}^{n}R_i
\]

Trong thực tế, số lần gọi hệ thống có thể khác số lần truyền khối vật lý do buffering, cache và read-ahead. Khi phân tích I/O, cần nói rõ đang đếm byte, block transfer hay system call.

### Đọc toàn bộ so với xử lý theo luồng

**Đọc toàn bộ dữ liệu vào bộ nhớ:**

~~~text
data = read_entire_file()
for record in parse(data):
    process(record)
~~~

Nếu tệp có \(B\) byte, bộ nhớ cho nội dung đọc vào là \(O(B)\), có thể còn cần thêm bộ nhớ cho các đối tượng được phân tích.

**Xử lý từng khối hoặc từng bản ghi:**

~~~text
while record = read_next_record():
    process(record)
~~~

Nếu mỗi bản ghi được xử lý rồi giải phóng và chỉ giữ một buffer kích thước \(M\), bộ nhớ tạm có thể là \(O(M+R_{\max})\), trong đó \(R_{\max}\) là kích thước bản ghi lớn nhất đang xử lý. Nếu một bản ghi riêng lẻ có thể rất lớn, buffer hoặc parser vẫn cần xử lý được trường hợp đó.

Streaming giảm nhu cầu giữ toàn bộ dữ liệu, nhưng không làm biến mất chi phí phải đọc và xử lý tổng \(B\) byte.

## 13. Đo bộ nhớ và thời gian cho dữ liệu biến độ dài

Benchmark trên dữ liệu có phần tử dài ngắn khác nhau cần mô tả nhiều đại lượng hơn số phần tử.

Nên ghi lại:

- Số phần tử \(n\).
- Tổng số byte hoặc bit \(B\).
- Độ dài trung bình và độ dài lớn nhất.
- Phân bố độ dài, chẳng hạn phần vị p50, p95 và p99.
- Kiểu mã hóa và cách biểu diễn trong bộ nhớ.
- Có tính chi phí parse, decode, copy hoặc serialize hay không.
- Bộ nhớ đỉnh, tổng byte cấp phát và thời gian đồng hồ.

Hai tập dữ liệu có cùng \(n\) nhưng khác \(B\) có thể cho thời gian và bộ nhớ rất khác nhau. Nếu chỉ báo cáo \(n\), người đọc không thể tái tạo hoặc giải thích kết quả.

### Thiết kế phép đo

1. Tạo dữ liệu với nhiều kích thước tổng \(B\), không chỉ nhiều số phần tử \(n\).
2. Bao gồm cả phần tử ngắn, dài và trường hợp phân bố lệch.
3. Giữ cùng nội dung logic khi so sánh các cách mã hóa hoặc cấu trúc dữ liệu.
4. Đo riêng parse/decode, xử lý lõi và serialize nếu muốn biết nguồn chi phí.
5. Đo bộ nhớ đỉnh để bắt được lúc bản sao hoặc buffer tồn tại đồng thời.
6. Lặp lại phép đo và báo cáo cách tổng hợp kết quả.
7. Ghi phiên bản thư viện, runtime và kiểu số/chuỗi đang dùng.

Kết quả thực nghiệm bổ sung cho phân tích lý thuyết. Nếu thời gian tỷ lệ với tổng byte \(B\) trên miền dữ liệu thử nghiệm, đó là bằng chứng phù hợp với xử lý tuyến tính theo lượng dữ liệu đã đọc; nó không chứng minh cận cho mọi đầu vào.

## 14. Quy trình phân tích phần tử có kích thước biến thiên

Khi gặp cấu trúc chứa phần tử không có kích thước cố định, hãy thực hiện:

1. Xác định kiểu dữ liệu và cách mã hóa thực tế.
2. Chọn đơn vị độ dài: bit, byte, code unit, code point hay số trường.
3. Đặt \(b_i\) hoặc \(B_i\) cho độ dài phần tử thứ \(i\).
4. Tính tổng độ dài \(B=\sum_i b_i\) và độ dài lớn nhất nếu cần.
5. Cộng metadata, con trỏ và dung lượng dự phòng theo mô hình lưu trữ.
6. Xác định thao tác đọc toàn bộ phần tử hay chỉ truy cập một phần.
7. Tính chi phí so sánh, băm, sao chép, chuyển đổi và số học theo độ dài biểu diễn.
8. Với vòng lặp, cộng chi phí theo từng phần tử thay vì chỉ đếm \(n\).
9. Với số nguyên, phân biệt giá trị số với số bit; kiểm tra khả năng xuất hiện thuật toán giả đa thức.
10. Nêu rõ mô hình từ máy, mô hình theo bit hoặc mô hình I/O.
11. Nếu đánh giá triển khai, benchmark trên dữ liệu có phân bố độ dài đại diện và báo cáo cả \(n\) lẫn \(B\).

## 15. Những lỗi thường gặp

- **Chỉ đếm số phần tử:** bỏ qua việc một phần tử có thể chiếm vài byte hoặc hàng triệu bit.
- **Đồng nhất giá trị số với độ dài biểu diễn:** giá trị \(x\) có độ dài nhị phân \(\Theta(\log x)\), không phải \(\Theta(x)\).
- **Dùng mô hình RAM cho số nguyên tùy ý:** phép cộng, so sánh và nhân số nguyên lớn có chi phí theo số bit.
- **Đồng nhất số ký tự với số byte:** mã hóa Unicode có thể dùng nhiều byte cho một code point.
- **Chỉ tính nội dung mà quên overhead:** đối tượng, con trỏ, padding và capacity cũng dùng bộ nhớ.
- **Cho rằng hash table luôn tra cứu \(O(1)\) theo thời gian thực:** băm và so sánh khóa dài có chi phí theo độ dài khóa.
- **Chỉ dùng độ dài trung bình:** một số phần tử rất dài có thể chi phối bộ nhớ đỉnh hoặc độ trễ đuôi.
- **Bỏ tổng kích thước dữ liệu:** hai bộ dữ liệu cùng \(n\) có thể khác nhau nhiều về tổng byte \(B\).
- **Nhầm đa thức theo giá trị với đa thức theo input length:** thuật toán giả đa thức có thể tăng theo hàm mũ theo số bit.
- **Bỏ qua parse, decode và serialize:** các bước chuyển đổi có thể tốn thời gian tuyến tính theo toàn bộ dữ liệu.
- **Cho rằng streaming không phụ thuộc kích thước dữ liệu:** streaming giảm bộ nhớ giữ đồng thời, nhưng tổng thời gian đọc vẫn phụ thuộc tổng byte.

## Kết luận

Khi kích thước biểu diễn của một phần tử không cố định, số phần tử \(n\) không còn đủ để mô tả chi phí. Với phần tử thứ \(i\) có độ dài \(b_i\), tổng lượng dữ liệu phụ thuộc \(B=\sum_i b_i\); các thao tác đọc, so sánh, băm, sao chép và số học cũng có thể phụ thuộc độ dài này. Mô hình RAM theo từ máy phù hợp với giá trị bị giới hạn trong từ cố định, còn dữ liệu có độ dài tùy ý cần phân tích theo bit, byte hoặc tổng kích thước mã hóa.

Một đánh giá đầy đủ phải tính cả nội dung, metadata, bản sao, dung lượng dự phòng và bộ đệm; đồng thời phân biệt giá trị số với độ dài biểu diễn. Với dữ liệu lớn hoặc biến thiên, hãy báo cáo cả số phần tử lẫn tổng kích thước dữ liệu, chọn mô hình chi phí phù hợp và đo thực nghiệm trên phân bố độ dài đại diện. Điều đó giúp dự đoán đúng hơn thời gian, bộ nhớ và khả năng mở rộng của thuật toán.
