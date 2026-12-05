# Khả năng mở rộng khi kích thước đầu vào tăng gấp đôi hoặc gấp mười

Một thuật toán có thể chạy rất nhanh với vài nghìn phần tử nhưng trở nên quá chậm khi dữ liệu tăng lên hàng triệu phần tử. Để dự đoán khả năng mở rộng, ta cần biết thời gian, bộ nhớ và lượng dữ liệu phải truyền thay đổi thế nào khi kích thước đầu vào tăng. Hai phép thử trực quan thường dùng là tăng kích thước lên gấp đôi và gấp mười.

Nếu một thuật toán có thời gian tuyến tính, tăng đầu vào gấp đôi thường làm công việc tăng xấp xỉ hai lần. Nếu thời gian bậc hai, cùng thay đổi đó có thể làm công việc tăng khoảng bốn lần. Với thuật toán hàm mũ, đầu vào chỉ tăng thêm một lượng cũng có thể làm thời gian tăng rất mạnh. Những quan hệ này giúp ta đánh giá quy mô dữ liệu mà một giải pháp có thể xử lý.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, việc đánh giá thuật toán kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất, cận dưới, tính toán song song, chi phí I/O và đo thực nghiệm. Bài học này tập trung vào phép so sánh khi đầu vào tăng theo một hệ số, cách suy ra hệ số tăng trưởng từ hàm chi phí, và giới hạn của việc dự đoán chỉ dựa trên ký pháp Big O.

## 1. Xác định chính xác kích thước đầu vào

Trước khi nói đầu vào tăng gấp đôi, cần xác định đại lượng nào đang tăng. Ký hiệu \(n\) thường được dùng cho kích thước đầu vào, nhưng \(n\) có thể là:

- Số phần tử trong một mảng hoặc danh sách.
- Số ký tự hoặc số byte của một chuỗi hay tệp.
- Số đỉnh \(V\), số cạnh \(E\) của một đồ thị.
- Số hàng, số cột của ma trận.
- Tổng số bit cần để mã hóa các số nguyên hoặc cấu trúc dữ liệu.
- Số bản ghi, số truy vấn hoặc số tác vụ cần xử lý.

Những đại lượng này không thể tự động thay thế cho nhau. Ví dụ, ma trận vuông có \(n\) hàng và \(n\) cột chứa \(n^2\) phần tử. Nếu ta tăng mỗi chiều lên gấp đôi, số phần tử tăng gấp bốn. Nếu \(n\) được định nghĩa là tổng số phần tử, tăng kích thước đầu vào gấp đôi lại có nghĩa ma trận có tổng số phần tử chỉ tăng hai lần.

Với đồ thị, số đỉnh tăng gấp đôi không nhất thiết làm số cạnh tăng gấp đôi. Đồ thị thưa có thể có \(E=\Theta(V)\), còn đồ thị dày có thể có \(E=\Theta(V^2)\). Vì thế, một thuật toán có thời gian \(O(V+E)\) sẽ có mức tăng khác nhau tùy cấu trúc đồ thị.

Trong bài học này, khi viết \(n\to kn\), ta giả sử \(n\) là tham số kích thước đã được định nghĩa rõ và mọi thuộc tính khác của đầu vào được mở rộng theo một quy tắc nhất quán.

## 2. Hệ số tăng trưởng khi đầu vào được nhân với \(k\)

Gọi \(T(n)\) là hàm thời gian hoặc một hàm chi phí khác khi kích thước đầu vào là \(n\). Nếu kích thước tăng từ \(n\) lên \(kn\), với \(k>1\), ta xét tỉ số:

\[
R_k(n)=\frac{T(kn)}{T(n)}.
\]

Tỉ số này cho biết chi phí mới lớn gấp bao nhiêu lần chi phí cũ theo mô hình đang xét.

- Tăng gấp đôi tương ứng với \(k=2\):

\[
R_2(n)=\frac{T(2n)}{T(n)}.
\]

- Tăng gấp mười tương ứng với \(k=10\):

\[
R_{10}(n)=\frac{T(10n)}{T(n)}.
\]

Nếu \(T(n)\) có một công thức tăng trưởng đủ đều, tỉ số trên cho phép dự đoán trực tiếp mức tăng chi phí. Trong các phần tiếp theo, ta trước hết so sánh những hàm đại diện thường gặp như \(n\), \(n^2\) và \(2^n\).

## 3. Hệ số tăng của các hàm chi phí phổ biến

Bảng dưới đây trình bày hệ số của các hàm đại diện khi thay \(n\) bằng \(2n\) hoặc \(10n\). Với các hàm có thêm thành phần bậc thấp, hệ số thường tiến gần các giá trị này khi \(n\) đủ lớn.

| Hàm đại diện \(T(n)\) | Khi đầu vào gấp đôi | Khi đầu vào gấp mười |
|---|---:|---:|
| \(1\) | \(1\) | \(1\) |
| \(\log n\) | \(1+\frac{\log 2}{\log n}\), tiến gần 1 | \(1+\frac{\log 10}{\log n}\), tiến gần 1 |
| \(n\) | \(2\) | \(10\) |
| \(n\log n\) | \(2\frac{\log(2n)}{\log n}\), tiến gần 2 | \(10\frac{\log(10n)}{\log n}\), tiến gần 10 |
| \(n^2\) | \(4\) | \(100\) |
| \(n^3\) | \(8\) | \(1000\) |
| \(n^p\) | \(2^p\) | \(10^p\) |
| \(2^n\) | \(2^n\) | \(2^{9n}\) |

Với hàng \(\log n\), cơ số logarit không ảnh hưởng đến tỉ số. Với \(n\log n\), hệ số tăng không đúng bằng 2 hoặc 10 ở kích thước hữu hạn, nhưng tiến gần các hệ số đó khi \(n\) lớn.

Các giá trị trong bảng là hệ số của **hàm đại diện**. Chỉ biết \(T(n)=O(n^2)\) chưa đủ để khẳng định khi đầu vào gấp đôi thì thời gian thực tế tăng đúng bốn lần. Big O chỉ cho cận trên. Muốn dự đoán tỉ số chính xác hơn, ta cần một mô hình chi phí cụ thể hoặc một kết quả chặt hơn cùng giả định về dạng tăng trưởng.

## 4. Thuật toán hằng số và logarit

### 4.1. Thời gian hằng số

Nếu \(T(n)=c\), với \(c>0\) không phụ thuộc \(n\), thì:

\[
\frac{T(kn)}{T(n)}=\frac{c}{c}=1.
\]

Theo mô hình lý tưởng, tăng đầu vào không làm số bước thay đổi. Ví dụ, đọc một phần tử tại một chỉ số đã biết trong mảng truy cập ngẫu nhiên có thể được xem là \(O(1)\) trong mô hình word-RAM.

Điều này không có nghĩa chương trình thực tế không chịu ảnh hưởng của kích thước dữ liệu. Nếu mảng quá lớn, truy cập có thể gây lỗi cache hoặc phân trang; nếu chỉ số cần tính từ một khóa dài, việc xử lý khóa có thể không còn là hằng số. Mô hình hằng số áp dụng cho thao tác được định nghĩa trong mô hình tính toán.

### 4.2. Thời gian logarit

Xét:

\[
T(n)=\log n.
\]

Khi đầu vào nhân với \(k\):

\[
\frac{T(kn)}{T(n)}
=\frac{\log(kn)}{\log n}
=1+\frac{\log k}{\log n}.
\]

Với \(k\) cố định, số hạng thứ hai tiến về 0. Do đó:

\[
\lim_{n\to\infty}\frac{\log(kn)}{\log n}=1.
\]

Nghĩa là tăng đầu vào gấp đôi hoặc gấp mười chỉ làm số bước logarit tăng thêm một lượng nhỏ tương đối khi \(n\) lớn. Đây là một lý do các thuật toán chia đôi không gian tìm kiếm, như tìm kiếm nhị phân, có khả năng mở rộng tốt theo số lần so sánh.

Tuy nhiên, tăng từ \(n=10\) lên \(10n=100\) vẫn có thể làm số bước tăng rõ rệt. Giới hạn mô tả xu hướng khi \(n\) lớn, không loại bỏ ảnh hưởng của kích thước hữu hạn.

## 5. Thuật toán tuyến tính và gần tuyến tính

### 5.1. Thời gian tuyến tính

Nếu:

\[
T(n)=cn,
\]

thì:

\[
\frac{T(kn)}{T(n)}
=\frac{ckn}{cn}=k.
\]

Vì vậy, đầu vào gấp đôi làm công việc tăng gấp đôi; đầu vào gấp mười làm công việc tăng gấp mười. Đây là mô hình thường gặp khi thuật toán phải đọc hoặc xử lý mỗi phần tử một số lần hằng số.

Ví dụ, quét một mảng để tính tổng cần một lượt qua \(n\) phần tử. Nếu số phần tử tăng từ 100.000 lên 200.000, số lượt xử lý phần tử tăng gấp đôi.

### 5.2. Thời gian \(n\log n\)

Với:

\[
T(n)=cn\log n,
\]

ta có:

\[
\frac{T(kn)}{T(n)}
=k\frac{\log(kn)}{\log n}
=k\left(1+\frac{\log k}{\log n}\right).
\]

Khi \(n\to\infty\), tỉ số tiến về \(k\). Vì vậy, với đầu vào đủ lớn, tăng gấp đôi làm công việc tăng gần hai lần; tăng gấp mười làm công việc tăng gần mười lần.

Ở kích thước hữu hạn, hệ số còn lớn hơn \(k\) do thừa số logarit tăng. Ví dụ, nếu \(n=1024\) và dùng logarit cơ số 2:

\[
\frac{T(2n)}{T(n)}
=2\frac{\log_2 2048}{\log_2 1024}
=2\cdot\frac{11}{10}=2.2.
\]

Khi tăng gấp mười:

\[
\frac{T(10n)}{T(n)}
=10\frac{\log_2 10240}{\log_2 1024}
\approx10\cdot1.332\approx13.32.
\]

Vì vậy, quy tắc “\(n\log n\) tăng gần tuyến tính” là một mô tả tiệm cận; ở kích thước cụ thể, cần tính cả thay đổi của logarit.

## 6. Thuật toán đa thức

Với hàm:

\[
T(n)=cn^p,\qquad p>0,
\]

hệ số tăng khi đầu vào nhân với \(k\) là:

\[
\frac{T(kn)}{T(n)}
=\frac{c(kn)^p}{cn^p}=k^p.
\]

Do đó:

- Bậc hai: gấp đôi đầu vào làm công việc tăng 4 lần; gấp mười làm tăng 100 lần.
- Bậc ba: gấp đôi làm tăng 8 lần; gấp mười làm tăng 1.000 lần.
- Bậc bốn: gấp đôi làm tăng 16 lần; gấp mười làm tăng 10.000 lần.

Đây là lý do bậc đa thức có ảnh hưởng lớn đến khả năng mở rộng. Một thuật toán \(O(n^3)\) có thể hoạt động tốt với dữ liệu nhỏ nhưng trở nên không khả thi khi đầu vào tăng nhiều lần.

### 6.1. Ví dụ: hai vòng lặp lồng nhau

Xét thuật toán duyệt mọi cặp phần tử:

~~~text
for i = 0 to n - 1:
    for j = 0 to n - 1:
        process(A[i], A[j])
~~~

Thân trong chạy \(n\) lần cho mỗi giá trị \(i\), và vòng ngoài chạy \(n\) lần. Tổng số lần xử lý là \(n^2\). Khi số phần tử tăng gấp đôi:

\[
\frac{(2n)^2}{n^2}=4.
\]

Khi số phần tử tăng gấp mười:

\[
\frac{(10n)^2}{n^2}=100.
\]

Nếu một lần xử lý mỗi cặp có chi phí hằng số, các hệ số này áp dụng trực tiếp cho số lần xử lý. Nếu thao tác bên trong còn phụ thuộc dữ liệu hoặc có chi phí biến đổi, cần nhân thêm chi phí đó vào mô hình.

### 6.2. Hàm có nhiều thành phần

Giả sử:

\[
T(n)=an^2+bn\log n+cn+d,
\]

với \(a>0\). Khi \(n\) đủ lớn, thành phần \(an^2\) chi phối và \(T(n)=\Theta(n^2)\). Tỉ số:

\[
\frac{T(kn)}{T(n)}
\]

sẽ tiến đến \(k^2\) nếu các thành phần còn lại có bậc thấp hơn. Nhưng ở kích thước vừa phải, hệ số \(b,c,d\) có thể ảnh hưởng đáng kể. Nếu \(a\) rất nhỏ và \(d\) lớn, điểm mà thành phần bậc hai chi phối có thể nằm ngoài quy mô dữ liệu thực tế.

Do đó, phân tích tiệm cận mô tả xu hướng dài hạn; dự đoán thực tế nên giữ lại các thành phần và hằng số quan trọng khi có số liệu phù hợp.

## 7. Thuật toán hàm mũ và giai thừa

### 7.1. Thời gian hàm mũ

Xét:

\[
T(n)=c a^n,\qquad a>1.
\]

Khi đầu vào tăng từ \(n\) lên \(kn\):

\[
\frac{T(kn)}{T(n)}
=\frac{ca^{kn}}{ca^n}
=a^{(k-1)n}.
\]

Với \(k=2\), hệ số là \(a^n\). Với \(k=10\), hệ số là \(a^{9n}\). Hệ số không phải một hằng số nhỏ như 2, 4 hoặc 10; nó tăng theo chính kích thước đầu vào.

Ví dụ, với \(T(n)=2^n\), tăng đầu vào từ \(n\) lên \(2n\) làm hàm đại diện tăng:

\[
\frac{2^{2n}}{2^n}=2^n.
\]

Chỉ cần tăng đầu vào thêm một lượng \(n\), số bước đã tăng theo một hệ số \(2^n\). Đây là dấu hiệu một thuật toán có thể mất khả năng mở rộng rất nhanh.

### 7.2. Thời gian giai thừa

Với \(T(n)=n!\), khi nhân kích thước lên \(k\) lần:

\[
\frac{T(kn)}{T(n)}
=\frac{(kn)!}{n!}
=(n+1)(n+2)\cdots(kn).
\]

Tích này có \((k-1)n\) thừa số. Với \(k>1\), mỗi thừa số nằm trong khoảng từ \(n+1\) đến \(kn\), nên:

\[
(n+1)^{(k-1)n}
\le \frac{(kn)!}{n!}
\le (kn)^{(k-1)n}.
\]

Hệ số tăng rất lớn. Các thuật toán liệt kê mọi hoán vị có thể có thời gian tỷ lệ với \(n!\), nên chỉ tăng nhẹ số đối tượng cũng có thể khiến số trường hợp phải xét bùng nổ.

## 8. Ví dụ số: dự đoán từ một thời gian đo ban đầu

Giả sử một chương trình mất 2 giây để xử lý \(n=100.000\) phần tử. Ta dùng các mô hình lý tưởng để ước lượng khi tăng kích thước.

| Mô hình thời gian | \(T(2n)/T(n)\) gần đúng | Thời gian ở \(2n\) | \(T(10n)/T(n)\) gần đúng | Thời gian ở \(10n\) |
|---|---:|---:|---:|---:|
| Tuyến tính \(n\) | 2 | 4 giây | 10 | 20 giây |
| \(n\log n\) | khoảng 2.12 | khoảng 4.24 giây | khoảng 12.00 | khoảng 24.00 giây |
| Bậc hai \(n^2\) | 4 | 8 giây | 100 | 200 giây |
| Bậc ba \(n^3\) | 8 | 16 giây | 1000 | 2000 giây |

Các số trong bảng giả định thời gian tuân theo đúng hàm đại diện, cùng hằng số chi phí và không có thay đổi về phần cứng, cache, bộ nhớ hay I/O. Chúng là phép ước lượng để hiểu xu hướng, không phải cam kết về thời gian chạy thực tế.

Nếu chương trình thực tế tăng từ 2 giây lên 5 giây khi đầu vào gấp đôi, có thể có chi phí bổ sung, thay đổi hành vi cache, hoặc mô hình thời gian không phải tuyến tính thuần. Cần đo nhiều kích thước và kiểm tra giả định trước khi kết luận.

## 9. Khả năng mở rộng của bộ nhớ

Khả năng mở rộng không chỉ liên quan đến thời gian. Bộ nhớ cũng có hàm theo kích thước đầu vào, ký hiệu \(S(n)\).

- \(S(n)=O(1)\): bộ nhớ phụ không tăng theo \(n\), theo mô hình đã chọn.
- \(S(n)=\Theta(n)\): dung lượng phụ tăng gấp đôi khi đầu vào tăng gấp đôi theo mô hình tuyến tính.
- \(S(n)=\Theta(n^2)\): dung lượng tăng gấp bốn khi đầu vào tăng gấp đôi theo mô hình bậc hai.

Ví dụ, thuật toán duyệt đồ thị bằng danh sách kề thường cần bộ nhớ tỷ lệ với \(V+E\). Nếu đồ thị thưa với \(E=\Theta(V)\), bộ nhớ tăng gần tuyến tính theo số đỉnh. Nếu lưu ma trận kề, bộ nhớ tỷ lệ với \(V^2\); tăng số đỉnh gấp đôi làm số ô ma trận tăng gấp bốn.

Cần phân biệt bộ nhớ phụ với tổng bộ nhớ. Một thuật toán có thể chỉ cần \(O(1)\) bộ nhớ phụ nhưng đầu vào vẫn chiếm \(O(n)\) hoặc \(O(n^2)\). Khi đánh giá khả năng chạy trên máy có RAM giới hạn, hãy tính cả dữ liệu đầu vào, cấu trúc trung gian, đầu ra và phần bộ nhớ của môi trường chạy.

## 10. Khả năng mở rộng của I/O và truyền dữ liệu

Nếu thuật toán phải đọc toàn bộ một tệp có \(N\) byte, lượng dữ liệu đọc ít nhất tỷ lệ với \(N\). Khi kích thước tệp tăng gấp đôi hoặc gấp mười, số byte phải đọc cũng tăng tương ứng.

Trong mô hình I/O theo khối, mỗi lần truyền chuyển được \(B\) byte. Số lần truyền tuần tự xấp xỉ:

\[
Q(N)=\left\lceil\frac{N}{B}\right\rceil.
\]

Khi \(N\) lớn hơn nhiều so với \(B\), tăng \(N\) gấp \(k\) lần làm số khối cần đọc tăng gần \(k\) lần. Tuy nhiên, truy cập ngẫu nhiên có thể làm số lần I/O tăng nhiều hơn lượng byte hữu ích, do mỗi lần truy cập chạm vào một khối khác nhau.

Với giao tiếp mạng, một mô hình đơn giản cho một thông điệp có \(M\) byte là:

\[
T_{\mathrm{msg}}\approx\alpha+\beta M,
\]

trong đó \(\alpha\) là độ trễ khởi tạo và \(\beta\) là thời gian truyền mỗi byte. Nếu tăng kích thước dữ liệu nhưng giữ số thông điệp không đổi, thành phần truyền dữ liệu tăng theo \(M\). Nếu số thông điệp cũng tăng, chi phí độ trễ có thể tăng thêm.

Vì vậy, khi đánh giá một thuật toán xử lý dữ liệu lớn, cần xem cả số phép toán CPU, dung lượng bộ nhớ, số byte đọc/ghi và kiểu truy cập. Một thuật toán có thời gian tính toán tuyến tính vẫn có thể chậm nếu nó thực hiện nhiều lượt quét tệp hoặc truy cập ngẫu nhiên gây I/O lớn.

## 11. Khả năng mở rộng trong tính toán song song

Khi có \(P\) bộ xử lý, thời gian song song không chỉ phụ thuộc vào tổng công việc \(W(n)\), mà còn phụ thuộc độ sâu hoặc đường găng \(D(n)\), chi phí giao tiếp và đồng bộ.

Một cận dưới lý tưởng thường dùng là:

\[
T_P(n)\ge
\max\left(\frac{W(n)}{P},D(n)\right).
\]

Nếu giữ \(P\) cố định và tăng đầu vào, tổng công việc vẫn tăng theo quy luật của thuật toán. Nếu tăng số bộ xử lý cùng với đầu vào, thời gian có thể được giữ ổn định trong một số mô hình lý tưởng, nhưng chỉ khi có đủ công việc song song và chi phí truyền dữ liệu không trở thành nút thắt.

Hai cách đánh giá thường gặp:

- **Strong scaling:** giữ nguyên một bài toán và tăng số bộ xử lý để xem thời gian giảm ra sao.
- **Weak scaling:** tăng kích thước bài toán cùng với số bộ xử lý, thường giữ lượng công việc trên mỗi bộ xử lý gần như cố định.

Khi đầu vào tăng gấp đôi hoặc gấp mười, cần nói rõ số bộ xử lý có thay đổi không. Nếu \(P\) cố định, ta đang đo ảnh hưởng của dữ liệu lớn hơn trên cùng tài nguyên tính toán. Nếu \(P\) cũng tăng, đó là một bài toán về khả năng mở rộng song song và giao tiếp.

## 12. Giới hạn của việc suy ra hệ số chỉ từ Big O

Big O là cận trên, không phải công thức chính xác. Nếu biết:

\[
T(n)=O(n^2),
\]

ta chỉ biết tồn tại một cận trên bậc hai. Hàm thực tế có thể là \(n\), \(n\log n\), \(n^2\), hoặc nhỏ hơn nữa. Vì vậy, không thể chỉ từ \(O(n^2)\) kết luận rằng tăng đầu vào gấp đôi sẽ làm thời gian tăng đúng bốn lần.

Ngay cả khi biết \(T(n)=\Theta(n^2)\), ta vẫn chỉ có hai cận theo các hệ số hằng số. Điều đó không tự bảo đảm giới hạn:

\[
\lim_{n\to\infty}\frac{T(2n)}{T(n)}=4.
\]

Ví dụ, một hàm có hệ số dao động theo \(n\) vẫn có thể thuộc \(\Theta(n^2)\) mà tỉ số trên không hội tụ. Muốn kết luận hệ số 4, ta cần giả định mạnh hơn, chẳng hạn \(T(n)\sim c n^2\) với \(c>0\), hoặc một mô hình chi phí có dạng đa thức xác định với thành phần bậc hai chi phối.

Do đó, hãy phân biệt:

- **Lớp tiệm cận:** cho biết cận tăng trưởng như \(O(n^2)\) hoặc \(\Theta(n^2)\).
- **Mô hình tăng trưởng:** một biểu thức cụ thể như \(an^2+bn+c\).
- **Mô hình đo thực nghiệm:** ước lượng dựa trên thời gian và tài nguyên đã đo ở các kích thước khác nhau.

Ba mức này bổ sung cho nhau, nhưng không thể thay thế lẫn nhau.

## 13. Đo thực nghiệm khi tăng gấp đôi và gấp mười

Để kiểm tra khả năng mở rộng của chương trình, ta có thể đo tại một dãy kích thước \(n,2n,4n,\ldots\), và nếu tài nguyên cho phép, thêm các mốc \(10n\).

Quy trình thực hiện:

1. **Cố định cách định nghĩa đầu vào.** Ghi rõ \(n\) là số phần tử, số byte, số đỉnh hay đại lượng nào.
2. **Giữ cấu trúc dữ liệu tương đương.** Nếu thử đồ thị, cần giữ mật độ hoặc quy luật sinh cạnh tương ứng; nếu thử chuỗi, cần giữ phân phối độ dài và bảng chữ cái.
3. **Đo nhiều kích thước.** Không suy ra quy luật từ chỉ hai điểm đo.
4. **Tách thời gian tính toán và I/O.** Ghi riêng thời gian đọc dữ liệu, xử lý và ghi kết quả nếu chúng có thể chi phối.
5. **Lặp lại phép đo.** Dùng nhiều lần chạy, thống kê trung vị hoặc phân vị phù hợp, và ghi nhận độ dao động.
6. **Theo dõi bộ nhớ.** Ghi bộ nhớ cực đại, lượng cấp phát và dấu hiệu phân trang hoặc hết RAM.
7. **Ghi điều kiện phần cứng.** Cùng máy, số luồng, cấu hình tối ưu, hệ điều hành và tải nền nếu muốn so sánh trực tiếp.
8. **Tính tỉ số đo được.** Với thời gian đo \(t(n)\), tính \(t(2n)/t(n)\) và \(t(10n)/t(n)\) khi có đủ dữ liệu.
9. **So sánh với mô hình.** Xem các tỉ số có tiến gần dự đoán hay không, rồi tìm nguyên nhân nếu khác biệt lớn.

Nếu đầu vào tăng gấp mười nhưng thời gian chỉ tăng gấp ba, có thể thuật toán không xử lý mọi phần tử trong mọi trường hợp, dữ liệu lớn hơn tận dụng cache tốt hơn, hoặc phần chi phí cố định đang chiếm tỷ trọng lớn ở lần đo đầu. Nếu thời gian tăng gấp ba mươi, có thể có chi phí siêu tuyến tính, I/O bổ sung hoặc thay đổi cấu trúc dữ liệu. Không nên kết luận ngay từ một tỉ số; cần kiểm tra đầu vào và lặp lại.

### 13.1. Dùng tỉ số đo để nhận diện xu hướng

Giả sử đo được:

| Kích thước | Thời gian |
|---:|---:|
| \(n\) | \(t_1\) |
| \(2n\) | \(t_2\) |
| \(4n\) | \(t_3\) |
| \(8n\) | \(t_4\) |

Ta tính:

\[
r_1=\frac{t_2}{t_1},\qquad
r_2=\frac{t_3}{t_2},\qquad
r_3=\frac{t_4}{t_3}.
\]

Nếu các tỉ số ổn định quanh 2, dữ liệu có thể phù hợp với xu hướng tuyến tính. Nếu ổn định quanh 4, xu hướng bậc hai có thể là một giả thuyết hợp lý. Nếu tỉ số tăng theo kích thước, có thể tồn tại thành phần tăng nhanh hơn tuyến tính hoặc một nút thắt xuất hiện khi vượt ngưỡng bộ nhớ đệm.

Đây là phương pháp nhận diện xu hướng, không phải chứng minh độ phức tạp. Một số lượng đo hữu hạn không thể thay thế phân tích thuật toán hoặc chứng minh cận.

## 14. Cách dùng kết quả để quyết định quy mô vận hành

Khi dự đoán liệu một giải pháp có xử lý được đầu vào lớn hơn hay không, hãy kết hợp ba loại thông tin:

- **Phân tích lý thuyết:** xác định hàm thời gian, bộ nhớ, I/O và các tham số chi phối.
- **Đo thực nghiệm:** xác định hằng số, ngưỡng hiệu năng và hành vi của hệ thống thật.
- **Giới hạn vận hành:** thời gian tối đa, RAM, băng thông, dung lượng lưu trữ và số bộ xử lý.

Ví dụ, nếu thuật toán có thời gian gần \(n^2\), dữ liệu tăng từ 100.000 lên 1.000.000 phần tử có thể làm số thao tác tăng khoảng 100 lần. Nếu thời gian ban đầu đã gần giới hạn cho phép, giải pháp khó đáp ứng quy mô mới dù máy tính nhanh hơn một chút. Có thể cần đổi thuật toán, giảm số cặp phải xét, dùng cấu trúc dữ liệu phù hợp hoặc xử lý theo lô.

Nếu thuật toán có thời gian gần \(n\log n\), tăng dữ liệu mười lần thường làm công việc tăng gần mười lần, cộng thêm phần tăng của logarit. Điều này thường dễ mở rộng hơn bậc hai, nhưng vẫn phải kiểm tra bộ nhớ và I/O vì dữ liệu lớn hơn có thể vượt RAM.

Không nên chỉ dựa vào thời gian. Một thuật toán tuyến tính có thể cần lưu toàn bộ đầu vào trong RAM; một thuật toán có bộ nhớ phụ nhỏ nhưng quét tệp nhiều lần có thể bị giới hạn bởi ổ đĩa. Khả năng mở rộng là kết quả tổng hợp của các tài nguyên cần thiết.

## 15. Những lỗi thường gặp

- **Không định nghĩa \(n\).** Tăng số hàng của ma trận khác với tăng tổng số phần tử; tăng số đỉnh của đồ thị khác với tăng số cạnh.
- **Xem hệ số tăng là một giá trị chính xác từ Big O.** Big O chỉ là cận trên; ngay cả \(\Theta\) cũng không bảo đảm tỉ số có giới hạn chính xác.
- **Bỏ qua thừa số logarit.** \(n\log n\) không tăng đúng \(k\) lần ở mọi kích thước hữu hạn khi \(n\) tăng \(k\) lần.
- **Dùng quy tắc tuyến tính cho dữ liệu có cấu trúc thay đổi.** Đồ thị có thể dày lên khi số đỉnh tăng, làm số cạnh tăng nhanh hơn.
- **Bỏ qua hằng số và chi phí cố định.** Ở kích thước nhỏ, khởi tạo và I/O có thể chi phối; ở kích thước lớn, thành phần tiệm cận mới thể hiện rõ.
- **Chỉ đo hai kích thước.** Hai điểm đo không đủ để nhận diện chắc chắn một quy luật tăng trưởng.
- **Không giữ điều kiện thử nghiệm nhất quán.** Thay đổi số luồng, dữ liệu, phần cứng hoặc cấu hình có thể làm tỉ số không còn so sánh trực tiếp.
- **Chỉ xem thời gian CPU.** Bộ nhớ, I/O, mạng và đồng bộ song song có thể trở thành nút thắt.
- **Nhầm tăng dữ liệu với tăng tài nguyên tính toán.** Nếu số bộ xử lý cũng tăng, cần phân biệt strong scaling và weak scaling.

## 16. Tự kiểm tra

**Câu 1.** Nếu \(T(n)=cn^2\), khi đầu vào tăng gấp đôi thì thời gian theo mô hình tăng bao nhiêu lần?

**Đáp án:** \(T(2n)/T(n)=c(2n)^2/(cn^2)=4\). Thời gian tăng bốn lần.

**Câu 2.** Nếu \(T(n)=cn\), khi đầu vào tăng gấp mười thì thời gian theo mô hình tăng bao nhiêu lần?

**Đáp án:** \(T(10n)/T(n)=10\). Thời gian tăng mười lần.

**Câu 3.** Với \(T(n)=n\log n\), hệ số tăng khi đầu vào nhân \(k\) là bao nhiêu?

**Đáp án:** \(k\log(kn)/\log n=k(1+\log k/\log n)\), tiến gần \(k\) khi \(n\) tăng lớn.

**Câu 4.** Vì sao không thể kết luận thời gian tăng đúng bốn lần khi biết thuật toán thuộc \(O(n^2)\)?

**Đáp án:** \(O(n^2)\) chỉ cho cận trên. Hàm thực tế có thể tăng tuyến tính, \(n\log n\) hoặc chậm hơn; cần mô hình chi phí cụ thể để tính tỉ số.

**Câu 5.** Một ma trận vuông tăng gấp đôi số hàng và số cột. Số phần tử thay đổi thế nào?

**Đáp án:** Từ \(n^2\) thành \((2n)^2=4n^2\), tức tăng gấp bốn.

**Câu 6.** Vì sao cần đo nhiều kích thước đầu vào thay vì chỉ đo \(n\) và \(2n\)?

**Đáp án:** Một cặp phép đo có thể bị ảnh hưởng bởi hằng số, cache, I/O hoặc nhiễu hệ thống. Nhiều kích thước giúp quan sát xu hướng và phát hiện ngưỡng thay đổi hiệu năng.

---

Để đánh giá khả năng mở rộng, trước hết hãy định nghĩa đúng kích thước đầu vào và xác định hàm tài nguyên cần quan sát. Sau đó tính tỉ số \(T(kn)/T(n)\) cho mô hình tăng trưởng phù hợp, phân biệt dự đoán tiệm cận với thời gian đo được, và kiểm tra đồng thời bộ nhớ, I/O cùng tài nguyên song song. Phép thử gấp đôi và gấp mười là cách trực quan để hiểu tác động của quy mô, nhưng kết luận đáng tin cậy cần kết hợp phân tích và thực nghiệm.
