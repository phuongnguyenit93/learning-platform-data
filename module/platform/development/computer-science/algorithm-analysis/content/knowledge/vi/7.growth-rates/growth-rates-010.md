# Khả năng mở rộng khi kích thước đầu vào tăng gấp đôi hoặc gấp mười

Một thuật toán có thể chạy nhanh với vài nghìn phần tử nhưng trở nên quá chậm khi xử lý hàng triệu phần tử. Để đánh giá khả năng mở rộng (scalability), ta cần biết chi phí thay đổi thế nào khi kích thước đầu vào tăng. Một cách đặt câu hỏi cụ thể là: nếu dữ liệu tăng gấp đôi hoặc gấp mười, thời gian chạy và bộ nhớ sẽ tăng khoảng bao nhiêu lần?

Phân tích tiệm cận giúp dự báo xu hướng đó. Với hàm thời gian \(T(n)\), ta so sánh \(T(2n)\) với \(T(n)\), hoặc \(T(10n)\) với \(T(n)\). Kết quả phụ thuộc vào tốc độ tăng trưởng của thuật toán. Tuy nhiên, đây là dự báo theo mô hình: hằng số, cấu trúc dữ liệu, phân bố đầu vào, bộ nhớ đệm, I/O và phần cứng có thể làm thời gian đo được khác đi.

## 1. Khả năng mở rộng được hiểu như thế nào?

Gọi \(n\) là kích thước đầu vào và \(T(n)\) là thời gian chạy của thuật toán trên đầu vào có kích thước \(n\). Khả năng mở rộng theo kích thước dữ liệu mô tả cách thời gian và các tài nguyên khác thay đổi khi \(n\) tăng.

Ta có thể theo dõi nhiều đại lượng:

- **Thời gian chạy \(T(n)\):** thời gian CPU hoặc thời gian thực tế từ lúc bắt đầu đến khi có kết quả.
- **Bộ nhớ \(M(n)\):** lượng bộ nhớ cần thiết trong quá trình xử lý, thường quan tâm cả mức sử dụng cực đại.
- **Chi phí I/O:** số byte hoặc số khối phải đọc và ghi.
- **Chi phí truyền thông:** lượng dữ liệu và số thông điệp phải trao đổi trong hệ thống phân tán.
- **Thông lượng:** số yêu cầu hoặc đơn vị dữ liệu xử lý được trong một đơn vị thời gian.

Một thuật toán có khả năng mở rộng tốt khi chi phí tăng theo cách có thể dự đoán và vẫn nằm trong giới hạn tài nguyên của hệ thống ở quy mô mục tiêu. Khả năng mở rộng không chỉ là việc chương trình có chạy được với dữ liệu lớn hay không; nó còn liên quan đến thời gian đáp ứng, dung lượng bộ nhớ và chi phí vận hành.

## 2. Tỉ lệ chi phí khi đầu vào tăng theo hệ số k

Để so sánh trực tiếp, đặt \(k>1\) là hệ số tăng kích thước đầu vào. Tỉ lệ thời gian là:

\[
R_k(n)=\frac{T(kn)}{T(n)}
\]

Hai trường hợp thường dùng:

\[
R_2(n)=\frac{T(2n)}{T(n)},\qquad
R_{10}(n)=\frac{T(10n)}{T(n)}
\]

Nếu \(R_2(n)\approx2\), thời gian tăng gần gấp đôi khi dữ liệu tăng gấp đôi. Nếu \(R_2(n)\approx4\), thời gian tăng gần gấp bốn. Tương tự, \(R_{10}(n)\approx100\) nghĩa là dữ liệu tăng mười lần làm thời gian tăng khoảng một trăm lần.

Tỉ lệ này hữu ích hơn việc chỉ đọc tên lớp độ phức tạp, vì nó diễn đạt trực tiếp hệ quả của một thay đổi quy mô cụ thể. Tuy vậy, phải dùng cùng định nghĩa kích thước đầu vào, cùng mô hình chi phí và điều kiện dữ liệu khi so sánh.

## 3. Dự báo theo các tốc độ tăng trưởng phổ biến

Giả sử thời gian chạy được mô tả gần đúng bởi một trong các hàm đại diện dưới đây. Khi thay \(n\) bằng \(kn\), ta có:

| Hàm chi phí đại diện | Tỉ lệ \(T(kn)/T(n)\) | Khi dữ liệu tăng gấp đôi | Khi dữ liệu tăng gấp mười |
|---|---|---:|---:|
| \(1\) | \(1\) | 1 lần | 1 lần |
| \(\log n\) | \(\dfrac{\log(kn)}{\log n}=1+\dfrac{\log k}{\log n}\) | Gần 1 lần | Gần 1 lần |
| \(n\) | \(k\) | 2 lần | 10 lần |
| \(n\log n\) | \(k\left(1+\dfrac{\log k}{\log n}\right)\) | Hơi lớn hơn 2 lần | Hơi lớn hơn 10 lần |
| \(n^2\) | \(k^2\) | 4 lần | 100 lần |
| \(n^3\) | \(k^3\) | 8 lần | 1.000 lần |
| \(2^n\) | \(2^{(k-1)n}\) | \(2^n\) lần | \(2^{9n}\) lần |

Bảng dùng các hàm đại diện như \(n^2\), \(n\log n\) để minh họa tỉ lệ. Với một hàm chỉ được biết là \(\Theta(f(n))\), không phải lúc nào cũng suy ra được một tỉ lệ chính xác \(T(kn)/T(n)\), vì ký hiệu \(\Theta\) cho phép các hệ số và phần phụ khác nhau. Tỉ lệ trong bảng là dự báo khi mô hình chi phí gần với hàm đại diện tương ứng.

### Hằng số và logarit

Với hàm chi phí đúng bằng một hằng số \(T(n)=c\), tỉ lệ bằng 1. Một hàm logarit tăng chậm hơn nhiều: tăng dữ liệu gấp \(k\) lần chỉ cộng thêm \(\log k\) vào giá trị logarit:

\[
\frac{\log(kn)}{\log n}
=1+\frac{\log k}{\log n}
\]

Khi \(n\) lớn, phần \(\log k/\log n\) nhỏ dần. Do đó, tăng dữ liệu gấp mười không làm số bước của một thuật toán logarit tăng gấp mười; nó chỉ tăng thêm một lượng nhỏ.

### Tuyến tính

Nếu \(T(n)=cn\), với \(c>0\), thì:

\[
\frac{T(kn)}{T(n)}
=\frac{ckn}{cn}=k
\]

Đầu vào tăng gấp đôi làm thời gian tăng gấp đôi; đầu vào tăng gấp mười làm thời gian tăng gấp mười. Đây là dạng tăng trưởng dễ dự báo khi chi phí trên mỗi phần tử ổn định.

### Tuyến tính nhân logarit

Nếu \(T(n)=cn\log n\), thì:

\[
\frac{T(kn)}{T(n)}
=k\frac{\log(kn)}{\log n}
=k\left(1+\frac{\log k}{\log n}\right)
\]

Tỉ lệ lớn hơn \(k\), vì ngoài việc xử lý thêm \(k\) lần số phần tử, thuật toán còn có thêm một hệ số logarit. Khi \(n\) tăng rất lớn, tỉ lệ này tiến gần \(k\), nhưng ở quy mô hữu hạn vẫn có phần tăng thêm.

### Hàm bậc hai và bậc ba

Với \(T(n)=cn^p\), trong đó \(p\) là hằng số dương:

\[
\frac{T(kn)}{T(n)}
=\frac{c(kn)^p}{cn^p}=k^p
\]

Vì vậy, thuật toán bậc hai nhạy hơn nhiều với việc tăng đầu vào: tăng gấp đôi dữ liệu làm chi phí tăng gấp bốn; tăng gấp mười làm chi phí tăng gấp một trăm. Với thuật toán bậc ba, các hệ số tương ứng là 8 và 1.000.

## 4. Ví dụ số: tăng gấp đôi và gấp mười

Xét thuật toán có chi phí gần \(n\log_2 n\). Nếu \(n=1.024=2^{10}\), ta có:

\[
T(n)\propto1.024\cdot10
\]

Khi tăng gấp đôi:

\[
\frac{T(2n)}{T(n)}
=\frac{2n\log_2(2n)}{n\log_2 n}
=2\cdot\frac{11}{10}=2{,}2
\]

Khi tăng gấp mười, \(\log_2 10\approx3{,}322\):

\[
\frac{T(10n)}{T(n)}
=10\cdot\frac{10+\log_2 10}{10}
\approx13{,}32
\]

Như vậy, ở kích thước này, dữ liệu tăng gấp đôi làm chi phí tăng khoảng 2,2 lần; dữ liệu tăng gấp mười làm chi phí tăng khoảng 13,32 lần.

Nếu \(n=1.048.576=2^{20}\), các tỉ lệ là:

\[
R_2(n)=2\cdot\frac{21}{20}=2{,}05
\]

\[
R_{10}(n)=10\cdot\frac{20+\log_2 10}{20}
\approx11{,}66
\]

Khi quy mô ban đầu lớn hơn, tỉ lệ tiến gần 2 và 10. Đây là đặc điểm của \(n\log n\): hệ số tăng thêm do logarit trở nên tương đối nhỏ khi \(n\) đã rất lớn.

## 5. So sánh các thuật toán qua ví dụ thực tế

### Quét một mảng

Một thuật toán đọc từng phần tử đúng một lần có thời gian:

\[
T(n)=an+b
\]

Trong đó \(a\) là chi phí xử lý mỗi phần tử và \(b\) là chi phí khởi tạo. Khi \(n\) đủ lớn, phần \(an\) chi phối và tỉ lệ gần \(k\). Vì vậy, nếu tăng dữ liệu lên mười lần, có thể dự báo thời gian tăng gần mười lần, với điều kiện mỗi phần tử có kích thước và chi phí xử lý tương tự.

### So sánh mọi cặp phần tử

Một thuật toán kiểm tra tất cả các cặp khác nhau có số cặp:

\[
\frac{n(n-1)}{2}=\Theta(n^2)
\]

Khi tăng đầu vào gấp đôi, số cặp mới là:

\[
\frac{2n(2n-1)}{2}
=n(2n-1)
\]

Tỉ lệ chính xác so với số cặp ban đầu là:

\[
\frac{2n(2n-1)}{n(n-1)}
=\frac{2(2n-1)}{n-1}
\]

Khi \(n\) lớn, tỉ lệ tiến gần 4. Khi tăng đầu vào gấp mười, tỉ lệ tiến gần 100. Đây là lý do thuật toán so sánh mọi cặp có thể trở nên rất tốn kém khi số phần tử tăng.

### Sắp xếp bằng merge sort

Merge sort có thời gian \(\Theta(n\log n)\). Nó mở rộng tốt hơn thuật toán bậc hai khi \(n\) lớn, nhưng chi phí vẫn tăng nhanh hơn tuyến tính. Khi số lượng dữ liệu tăng gấp mười, cần dự trù mức tăng hơi lớn hơn mười lần theo mô hình \(n\log n\), như ví dụ số ở phần trước.

### Truy vấn nhị phân

Nếu dữ liệu đã được sắp xếp, một truy vấn binary search cần khoảng \(\log_2 n\) bước. Khi dữ liệu tăng gấp mười, số bước tăng thêm khoảng \(\log_2 10\approx3{,}322\) bước, chứ không tăng gấp mười. Nếu phải sắp xếp dữ liệu trước khi truy vấn, cần tính cả chi phí chuẩn bị dữ liệu.

## 6. Chi phí cố định và điểm mà dự báo tiệm cận bắt đầu hữu ích

Thời gian thực tế thường không chỉ có một thành phần tăng theo \(n\). Một mô hình đơn giản hơn là:

\[
T(n)=a f(n)+b
\]

Trong đó \(a f(n)\) là phần chi phí phụ thuộc dữ liệu, còn \(b\) là chi phí cố định như khởi động chương trình, đọc cấu hình hoặc thiết lập tài nguyên.

Khi \(n\) nhỏ, \(b\) có thể chiếm phần lớn thời gian. Khi \(n\) tăng, \(a f(n)\) dần chi phối. Vì vậy, tỉ lệ đo được ở đầu vào nhỏ có thể khác xa tỉ lệ tiệm cận.

Ví dụ, với \(T(n)=0{,}01n+5\) mili giây:

- Ở \(n=100\), thời gian là 6 ms.
- Ở \(n=200\), thời gian là 7 ms, chỉ tăng khoảng 1,17 lần.
- Ở \(n=1.000\), thời gian là 15 ms.
- Ở \(n=2.000\), thời gian là 25 ms, tăng khoảng 1,67 lần so với \(n=1.000\).

Phần chi phí tuyến tính đã tăng đúng gấp đôi khi \(n\) tăng gấp đôi, nhưng tổng thời gian chưa tăng gấp đôi vì phần cố định vẫn đáng kể. Khi \(n\) rất lớn so với \(b/a\), tỉ lệ tổng thời gian mới tiến gần 2.

Điều này cũng có nghĩa không nên dự báo năng lực hệ thống chỉ từ một phép đo ở đầu vào nhỏ. Cần đo ở nhiều quy mô để nhận ra phần chi phí cố định và phần tăng theo dữ liệu.

## 7. Khả năng mở rộng của bộ nhớ

Thời gian không phải tài nguyên duy nhất cần dự báo. Gọi \(M(n)\) là lượng bộ nhớ cực đại cần dùng.

| Mô hình bộ nhớ | Khi đầu vào tăng gấp đôi | Khi đầu vào tăng gấp mười |
|---|---:|---:|
| \(M(n)=\Theta(1)\) | Gần như không đổi | Gần như không đổi |
| \(M(n)=\Theta(n)\) | Khoảng 2 lần | Khoảng 10 lần |
| \(M(n)=\Theta(n^2)\) | Khoảng 4 lần | Khoảng 100 lần |

Ví dụ, một thuật toán duyệt mảng và chỉ giữ vài biến phụ có thể dùng \(O(1)\) bộ nhớ phụ. Một thuật toán tạo ma trận khoảng cách giữa mọi cặp đỉnh cần \(O(n^2)\) ô nhớ. Khi \(n\) tăng gấp mười, ma trận có thể cần khoảng một trăm lần dung lượng ban đầu.

Giới hạn bộ nhớ tạo ra các ngưỡng quan trọng. Khi dữ liệu vừa RAM, thuật toán có thể chạy ổn định; khi vượt RAM, hệ điều hành có thể phải phân trang hoặc chương trình phải dùng lưu trữ ngoài. Thời gian khi đó có thể tăng đột ngột thay vì theo một đường cong trơn.

## 8. Khi kích thước đầu vào có nhiều chiều

Một con số \(n\) không phải lúc nào cũng mô tả đầy đủ dữ liệu. Nếu mỗi bản ghi dài \(L\) byte và có \(n\) bản ghi, tổng dữ liệu có kích thước xấp xỉ \(N=nL\). Nếu cả số bản ghi và độ dài bản ghi cùng tăng, tổng chi phí có thể tăng nhanh hơn dự kiến khi chỉ nhìn vào \(n\).

Ví dụ:

- Số bản ghi tăng gấp đôi, độ dài mỗi bản ghi giữ nguyên: tổng byte tăng gấp đôi.
- Số bản ghi tăng gấp đôi, độ dài mỗi bản ghi cũng tăng gấp đôi: tổng byte tăng gấp bốn.
- Với đồ thị, số đỉnh \(V\) và số cạnh \(E\) có thể tăng theo các quy luật khác nhau; thuật toán \(O(V+E)\) phải được dự báo theo cả hai tham số.
- Với ma trận \(r\times c\), tăng cả hai chiều lên gấp đôi làm số ô tăng gấp bốn.

Do đó, khi nói “dữ liệu tăng gấp mười”, cần nêu rõ đại lượng nào tăng: số bản ghi, tổng số byte, số đỉnh, số cạnh, số chiều hay tất cả các chiều cùng lúc. Một dự báo đúng phải dùng đúng tham số mà thuật toán thực sự xử lý.

## 9. Vì sao thời gian đo có thể khác dự báo?

Phân tích tiệm cận mô tả xu hướng của số thao tác trong một mô hình. Thời gian thực tế còn phụ thuộc vào nhiều yếu tố:

**Hệ số hằng.** Hai thuật toán cùng \(\Theta(n)\) có thể có số thao tác trên mỗi phần tử rất khác nhau. Một thuật toán tuyến tính có nhiều lần cấp phát hoặc xử lý dữ liệu phức tạp có thể chậm hơn thuật toán khác.

**Cấu trúc và phân bố dữ liệu.** Thuật toán có thể dừng sớm khi tìm thấy kết quả, hoặc phải duyệt hết dữ liệu khi gặp trường hợp bất lợi. Dữ liệu có nhiều phần tử trùng lặp, đã sắp xếp hoặc có phân bố khác nhau có thể làm thay đổi thời gian.

**Cache và bộ nhớ.** Khi dữ liệu vượt kích thước cache, số cache miss có thể tăng. Khi vượt RAM, chi phí I/O và phân trang có thể chi phối thời gian.

**Cấp phát và thu gom bộ nhớ.** Đầu vào lớn có thể làm tăng số lần cấp phát, sao chép hoặc hoạt động của bộ thu gom rác. Những chi phí này đôi khi tạo ra các bước nhảy trong thời gian chạy.

**Song song và cạnh tranh tài nguyên.** Thêm dữ liệu có thể làm bộ xử lý, bộ nhớ hoặc thiết bị lưu trữ bận hơn. Số luồng lớn không bảo đảm thời gian giảm tương ứng nếu các luồng tranh chấp cùng tài nguyên.

**I/O và mạng.** Một lần đọc tuần tự và nhiều lần đọc ngẫu nhiên có thể có chi phí rất khác nhau dù tổng số byte tương đương. Trong hệ phân tán, số thông điệp, kích thước thông điệp và độ trễ mạng đều ảnh hưởng kết quả.

## 10. Phân biệt tăng kích thước dữ liệu với tăng số bộ xử lý

Tăng kích thước đầu vào và tăng số bộ xử lý là hai cách đặt câu hỏi về khả năng mở rộng khác nhau.

- **Mở rộng theo kích thước dữ liệu:** giữ môi trường tính toán tương tự và tăng \(n\), sau đó đo thời gian và bộ nhớ thay đổi ra sao.
- **Strong scaling:** giữ nguyên một khối lượng công việc, tăng số bộ xử lý và xem thời gian hoàn thành giảm thế nào.
- **Weak scaling:** tăng khối lượng công việc cùng với số bộ xử lý, rồi xem thời gian hoàn thành có được duy trì gần ổn định không.

Một thuật toán có độ phức tạp tuyến tính theo \(n\) chưa chắc có strong scaling tốt. Ngược lại, một chương trình có thể xử lý khối lượng dữ liệu lớn bằng cách thêm máy, nhưng vẫn có chi phí truyền thông tăng nhanh. Khi đánh giá hệ thống song song, cần xem cả tổng công việc, phần tuần tự, cân bằng tải và chi phí trao đổi dữ liệu.

## 11. Đo thực nghiệm khi dữ liệu tăng gấp đôi hoặc gấp mười

Phân tích lý thuyết nên được kiểm tra bằng phép đo có kiểm soát. Một quy trình thực nghiệm có thể gồm:

1. Chọn một bộ dữ liệu gốc kích thước \(n\), xác định rõ đơn vị đo.
2. Tạo các bộ dữ liệu cùng đặc điểm với kích thước \(2n\) và \(10n\).
3. Giữ nguyên phần cứng, phiên bản chương trình, cấu hình và cách đo.
4. Chạy nhiều lần ở mỗi kích thước; có thể khởi động làm nóng trước nếu môi trường cần JIT hoặc cache ổn định.
5. Ghi thời gian thực tế, CPU, bộ nhớ cực đại, I/O và lượng dữ liệu truyền nếu phù hợp.
6. Dùng trung vị hoặc thống kê phù hợp để giảm ảnh hưởng của các lần chạy bất thường.
7. Tính \(T(2n)/T(n)\) và \(T(10n)/T(n)\), sau đó so sánh với dự báo lý thuyết.

Ví dụ minh họa với số liệu giả định:

| Kích thước | Thời gian đo |
|---:|---:|
| 10.000 | 20 ms |
| 20.000 | 41 ms |
| 100.000 | 230 ms |

Tỉ lệ đo:

\[
\frac{T(20.000)}{T(10.000)}=2{,}05
\]

\[
\frac{T(100.000)}{T(10.000)}=11{,}5
\]

Các tỉ lệ này gần với tăng trưởng tuyến tính, nhưng lớn hơn một chút. Có thể do chi phí cố định, hệ số tăng theo kích thước, cache hoặc các yếu tố của môi trường đo. Đây là dữ liệu minh họa cách tính, không phải kết quả của một phép benchmark thực tế.

## 12. Ước lượng số mũ tăng trưởng từ số đo

Nếu thời gian gần với mô hình lũy thừa:

\[
T(n)\approx c n^p
\]

thì từ hai phép đo ở kích thước \(n\) và \(kn\), có thể ước lượng số mũ hiệu dụng:

\[
\hat p=\frac{\log(T(kn)/T(n))}{\log k}
\]

Nếu \(\hat p\) gần 1, dữ liệu đo có xu hướng tuyến tính; nếu gần 2, có xu hướng bậc hai. Với \(T(n)\approx n\log n\), số mũ hiệu dụng phụ thuộc quy mô \(n\) và tiến gần 1 khi \(n\) lớn.

Ước lượng này chỉ là công cụ chẩn đoán. Nếu thời gian có phần cố định lớn, có ngưỡng bộ nhớ, hoặc dữ liệu ở hai lần đo không cùng phân bố, \(\hat p\) có thể gây hiểu nhầm. Nên dùng nhiều kích thước đầu vào và xem đồ thị hoặc bảng tỉ lệ thay vì kết luận từ một cặp số đo.

## 13. Dùng dự báo để lập kế hoạch tài nguyên

Giả sử đã đo được thời gian \(t_0=T(n_0)\) ở quy mô \(n_0\), và có lý do để tin mô hình \(T(n)\approx cn^p\) phù hợp trong khoảng đang xét. Khi tăng đầu vào lên \(kn_0\), dự báo:

\[
T(kn_0)\approx t_0 k^p
\]

Ví dụ, nếu thuật toán có xu hướng tuyến tính và xử lý 1 triệu bản ghi trong 8 giây, mô hình đơn giản dự báo 10 triệu bản ghi cần khoảng 80 giây. Nếu thuật toán có xu hướng bậc hai, cùng mức tăng dữ liệu có thể làm thời gian tăng gần 100 lần, tức khoảng 800 giây.

Đây là dự báo sơ bộ. Trước khi dùng để cam kết năng lực hệ thống, cần kiểm tra:

- Bộ nhớ cực đại có vượt RAM không?
- Dữ liệu có giữ nguyên cấu trúc và độ dài phần tử không?
- Có ngưỡng I/O, cache, giới hạn kết nối hoặc giới hạn dịch vụ không?
- Thời gian đo có bao gồm đọc dữ liệu, khởi tạo và ghi kết quả không?
- Mô hình đã được kiểm tra ở nhiều kích thước gần quy mô mục tiêu chưa?

Nếu dự báo cho thấy thời gian hoặc bộ nhớ vượt ngân sách, có thể cần thay đổi thuật toán, cấu trúc dữ liệu, cách lưu trữ hoặc cách chia lô dữ liệu. Việc lựa chọn phải dựa trên tài nguyên thực sự bị giới hạn.

## 14. Quy trình đánh giá khả năng mở rộng

Khi nhận một thuật toán hoặc hệ thống cần xử lý dữ liệu lớn hơn, hãy thực hiện:

1. **Định nghĩa kích thước:** xác định \(n\) là số phần tử, số byte, số đỉnh hay đại lượng nào; thêm tham số nếu đầu vào có nhiều chiều.
2. **Lập mô hình chi phí:** xác định \(T(n)\), \(M(n)\), I/O và truyền thông nếu cần.
3. **Tính tỉ lệ lý thuyết:** dùng \(T(2n)/T(n)\) và \(T(10n)/T(n)\) để dự báo.
4. **Xác định phần cố định:** phân biệt chi phí khởi tạo với phần tăng theo dữ liệu.
5. **Đo ở nhiều quy mô:** dùng dữ liệu có cấu trúc và phân bố tương đương, đo lặp lại trong môi trường được kiểm soát.
6. **So sánh dự báo với thực tế:** tìm nguyên nhân nếu tỉ lệ đo khác đáng kể so với mô hình.
7. **Kiểm tra ngưỡng tài nguyên:** xem xét RAM, cache, I/O, mạng, giới hạn đồng thời và thời gian đáp ứng.
8. **Đưa ra quyết định:** xác định quy mô tối đa đáp ứng ngân sách hoặc chọn thuật toán phù hợp hơn.

Một báo cáo tốt cần nói rõ kích thước đầu vào, mô hình độ phức tạp, tỉ lệ dự báo, kết quả đo và giả định. Ví dụ: “Thuật toán quét dữ liệu có chi phí tuyến tính theo số bản ghi. Theo mô hình, tăng từ 1 triệu lên 10 triệu bản ghi làm phần xử lý tăng khoảng 10 lần. Thời gian đo có thể khác do chi phí cố định và I/O; cần xác nhận bằng benchmark trên dữ liệu cùng phân bố.”

## 15. Bài tập tự kiểm tra

**Bài 1.** Một thuật toán có thời gian \(T(n)=5n+20\). Khi \(n\) đủ lớn, nếu đầu vào tăng gấp đôi thì thời gian tăng gần bao nhiêu lần?

Đáp án: gần 2 lần, vì phần \(5n\) chi phối chi phí cố định 20.

**Bài 2.** Một thuật toán có thời gian \(T(n)=3n^2+2n\). Khi đầu vào tăng gấp mười, tỉ lệ thời gian tiệm cận là bao nhiêu?

Đáp án: \(10^2=100\) lần, vì số hạng bậc hai chi phối.

**Bài 3.** Một thuật toán có thời gian \(T(n)=n\log_2 n\). Với \(n=1.024\), nếu tăng đầu vào gấp đôi thì tỉ lệ chi phí là bao nhiêu?

\[
2\cdot\frac{\log_2(2.048)}{\log_2(1.024)}
=2\cdot\frac{11}{10}=2{,}2
\]

Đáp án: khoảng 2,2 lần.

**Bài 4.** Một thuật toán dùng ma trận \(n\times n\). Nếu \(n\) tăng gấp mười, số ô ma trận tăng bao nhiêu lần?

Đáp án: \(10^2=100\) lần.

**Bài 5.** Một phép đo cho thấy khi đầu vào tăng từ 20.000 lên 40.000, thời gian tăng từ 30 ms lên 61 ms. Tỉ lệ đo là bao nhiêu và có gần với mô hình tuyến tính không?

Đáp án: \(61/30\approx2{,}03\), gần với mức tăng gấp đôi của mô hình tuyến tính. Cần thêm các lần đo ở quy mô khác để xác nhận xu hướng.

## 16. Kết luận

Khi kích thước đầu vào tăng gấp \(k\) lần, tỉ lệ chi phí phụ thuộc vào hàm tăng trưởng. Với mô hình tuyến tính, chi phí tăng gần \(k\) lần; với mô hình \(n\log n\), tăng hơi lớn hơn \(k\) lần; với mô hình bậc hai, tăng gần \(k^2\) lần. Vì vậy, tăng dữ liệu gấp mười có thể chỉ làm công việc tuyến tính tăng khoảng mười lần, nhưng làm công việc bậc hai tăng khoảng một trăm lần.

Phân tích tiệm cận cho ta dự báo ban đầu. Đánh giá khả năng mở rộng trong hệ thống thực tế còn cần đo thời gian, bộ nhớ, I/O và truyền thông ở nhiều quy mô, đồng thời kiểm tra cấu trúc dữ liệu và các ngưỡng tài nguyên. Kết hợp hai cách nhìn giúp xác định thuật toán có đáp ứng được quy mô đầu vào dự kiến hay không.
