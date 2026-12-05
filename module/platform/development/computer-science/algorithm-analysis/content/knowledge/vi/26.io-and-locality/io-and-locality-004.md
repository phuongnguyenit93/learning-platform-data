# Cận I/O cho sắp xếp và giả định của mô hình

*Chương: I/O và tính cục bộ*

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian chạy của thuật toán có thể bị chi phối bởi việc chuyển dữ liệu giữa bộ nhớ trong và thiết bị lưu trữ. Một thuật toán thực hiện ít phép so sánh vẫn có thể chậm nếu liên tục đọc các vị trí rời rạc hoặc phải chuyển cùng một dữ liệu qua nhiều lượt. Vì vậy, ngoài số phép toán CPU, ta cần đếm số lần truyền khối dữ liệu (I/O).

Trong mô hình bộ nhớ ngoài (external-memory model), ký hiệu:

- \(N\): số bản ghi cần xử lý.
- \(M\): số bản ghi có thể chứa đồng thời trong bộ nhớ trong.
- \(B\): số bản ghi được chuyển trong một khối I/O.

Một lần I/O đọc hoặc ghi một khối gồm tối đa \(B\) bản ghi. Với \(M\ge 2B\), dữ liệu nằm ngoài bộ nhớ và cần được sắp xếp theo thứ tự, cận I/O của sắp xếp so sánh trong mô hình chuẩn là:

\[
\boxed{
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

Biểu thức này giả định đầu vào đủ lớn so với bộ nhớ, khóa tùy ý và thuật toán thuộc mô hình sắp xếp so sánh/indivisibility. Cận đạt được bằng external multiway mergesort. Nếu dữ liệu đã nằm trong bộ nhớ, khóa là số nguyên có miền hữu hạn và có thể dùng radix/distribution sort, hoặc mô hình có nhiều đĩa song song, kết quả cần được điều chỉnh theo giả định tương ứng.

Bài học thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào. Cận I/O cho sắp xếp cho thấy hiệu quả thuật toán phụ thuộc cả số lần chuyển khối và cách dữ liệu được bố trí, truy cập.

## 1. Vì sao cần một mô hình I/O riêng?

Trong phân tích RAM, ta thường đếm phép toán trên dữ liệu đã có thể truy cập trong bộ nhớ. Giả định này không phù hợp khi tập dữ liệu lớn hơn RAM:

- Một phép so sánh hai khóa có thể rất rẻ.
- Đọc một khối từ SSD, đĩa hoặc mạng có độ trễ và băng thông hữu hạn.
- Truy cập ngẫu nhiên có thể kém hiệu quả hơn đọc tuần tự.
- Dữ liệu phải được chuyển theo khối, không phải từng phần tử độc lập với chi phí bằng nhau.

Mô hình I/O tách chi phí chuyển dữ liệu khỏi chi phí tính toán bên trong bộ nhớ. Điều này giúp so sánh các thuật toán xử lý cơ sở dữ liệu, tệp lớn, đồ thị ngoài bộ nhớ và các tập dữ liệu không vừa RAM.

Ví dụ, hai thuật toán đều đọc và xử lý \(N\) bản ghi:

- Thuật toán A đọc tuần tự từng khối, xử lý toàn bộ bản ghi trong khối rồi chuyển sang khối kế tiếp.
- Thuật toán B đọc một bản ghi, nhảy đến một vị trí xa, đọc bản ghi khác, rồi lặp lại.

Cả hai có thể thực hiện số phép tính tương tự, nhưng số lần truy cập khối và hiệu quả locality có thể rất khác.

## 2. Mô hình external-memory cơ bản

Mô hình hai tầng gồm:

1. **Bộ nhớ trong:** dung lượng \(M\) bản ghi, truy cập nhanh; thuật toán có thể tính toán trên dữ liệu đang nằm ở đây.
2. **Bộ nhớ ngoài:** chứa dữ liệu lớn; dữ liệu được truyền giữa hai tầng theo các khối \(B\) bản ghi.

Một lần I/O là một lần:

- Đọc một khối từ bộ nhớ ngoài vào bộ nhớ trong; hoặc
- Ghi một khối từ bộ nhớ trong ra bộ nhớ ngoài.

Trong mô hình cơ bản, chi phí được đo bằng số lần chuyển khối. Các phép tính CPU trên dữ liệu đang ở RAM thường không được tính trong chỉ số I/O, nhưng vẫn có thể được phân tích riêng.

Thông thường ta giả định:

\[
M\ge 2B,
\]

để bộ nhớ trong có thể giữ ít nhất một số khối dữ liệu cùng lúc. Trong sắp xếp nhiều đường, cần thêm không gian cho các bộ đệm đầu vào và bộ đệm đầu ra; vì vậy số luồng có thể trộn là một hằng số nhân của \(M/B\).

## 3. Kích thước được đo bằng bản ghi hay byte?

Các công thức chuẩn thường đo \(N\), \(M\), \(B\) theo số bản ghi có kích thước cố định. Nếu mỗi bản ghi dài \(r\) byte và một khối có \(B_{\mathrm{byte}}\) byte, số bản ghi trong một khối xấp xỉ:

\[
B=\left\lfloor\frac{B_{\mathrm{byte}}}{r}\right\rfloor.
\]

Với bản ghi có độ dài biến đổi, nên chuyển sang đo tổng kích thước dữ liệu:

- \(S\): tổng số byte của đầu vào.
- \(M_{\mathrm{byte}}\): dung lượng bộ nhớ trong tính bằng byte.
- \(B_{\mathrm{byte}}\): kích thước khối tính bằng byte.

Khi đó số khối cần quét xấp xỉ:

\[
\left\lceil\frac{S}{B_{\mathrm{byte}}}\right\rceil.
\]

Không nên dùng công thức theo số bản ghi cố định mà không giải thích cách xử lý bản ghi dài, khóa lớn hoặc bản ghi có con trỏ đến dữ liệu ngoài.

## 4. Chi phí quét dữ liệu

Nếu cần đọc tuần tự \(N\) bản ghi nằm trên bộ nhớ ngoài, mỗi lần đọc chuyển \(B\) bản ghi, số lần đọc khối là:

\[
\left\lceil\frac NB\right\rceil.
\]

Do đó, chi phí I/O của một lần quét:

\[
\boxed{
\operatorname{Scan}(N)
=\Theta\left(1+\frac NB\right).
}
\]

Với \(N\) lớn hơn \(B\), thường viết gọn:

\[
\operatorname{Scan}(N)=\Theta(N/B).
\]

Nếu thuật toán cần ghi một kết quả có \(N\) bản ghi ra tệp mới, chi phí ghi cũng là \(\Theta(N/B)\). Một thao tác đọc tuần tự và ghi tuần tự vì thế cần khoảng \(2N/B\) lần chuyển khối, bỏ qua các hằng số và chi phí khởi động.

Đây là cận cơ bản cho các thuật toán xử lý ngoài bộ nhớ: mọi thuật toán phải xem toàn bộ dữ liệu ít nhất cần chi phí quét nếu kết quả phụ thuộc vào tất cả bản ghi.

## 5. Bài toán sắp xếp ngoài bộ nhớ

Cho \(N\) bản ghi có khóa cần sắp xếp tăng dần. Ban đầu dữ liệu nằm trên bộ nhớ ngoài; kết quả phải là một dãy đã sắp xếp được lưu lại trên bộ nhớ ngoài.

Ta muốn giảm số lượt chuyển khối. Không thể giữ tất cả \(N\) bản ghi trong RAM nếu \(N>M\). Một cách làm là:

1. Đọc từng đoạn vừa bộ nhớ.
2. Sắp xếp đoạn đó trong RAM.
3. Ghi đoạn đã sắp xếp thành một run.
4. Trộn nhiều run thành run lớn hơn.
5. Lặp lại cho đến khi chỉ còn một run đã sắp xếp.

Thuật toán này là external multiway mergesort. Nó tận dụng việc một khối I/O mang theo \(B\) bản ghi và bộ nhớ trong có thể giữ nhiều bộ đệm cùng lúc.

## 6. Tạo các run ban đầu

Chia \(N\) bản ghi thành các đoạn, mỗi đoạn tối đa \(M\) bản ghi. Số run ban đầu:

\[
R_0=\left\lceil\frac NM\right\rceil.
\]

Với mỗi đoạn:

1. Đọc tối đa \(M\) bản ghi, cần khoảng \(M/B\) lần đọc khối.
2. Sắp xếp đoạn trong bộ nhớ trong.
3. Ghi đoạn đã sắp xếp ra bộ nhớ ngoài, cần khoảng \(M/B\) lần ghi khối.

Trên toàn bộ dữ liệu, số lần đọc để tạo run là \(\Theta(N/B)\), và số lần ghi run cũng là \(\Theta(N/B)\). Tổng chi phí tạo run:

\[
\boxed{\Theta(N/B).}
\]

Chi phí CPU để sắp xếp các đoạn trong RAM có thể được tính riêng. Nếu dùng comparison sort, tổng số phép so sánh nội bộ có cận \(O(N\log M)\), nhưng đây không phải số lần I/O.

## 7. Trộn nhiều run cùng lúc

Giả sử bộ nhớ trong có thể giữ một khối đầu vào cho mỗi run và một khối đầu ra. Khi đó số run có thể trộn đồng thời là:

\[
d=\Theta(M/B).
\]

Giá trị \(d\) gọi là fan-in của phép trộn. Trong triển khai cụ thể, ta phải dành chỗ cho cấu trúc heap hoặc bộ chọn, thông tin bản ghi và các vùng đệm; do đó thường chọn:

\[
d\le \frac MB-c
\]

cho một hằng số \(c\) phù hợp, nhưng về tiệm cận \(d=\Theta(M/B)\).

Một lượt trộn nhóm tối đa \(d\) run:

- Đọc tuần tự từng khối từ các run nguồn.
- Dùng khóa đầu mỗi bộ đệm để chọn bản ghi nhỏ nhất tiếp theo.
- Ghi bản ghi đó vào bộ đệm đầu ra.
- Khi bộ đệm đầy, ghi cả khối ra bộ nhớ ngoài.

Mỗi bản ghi được đọc và ghi một lần trong lượt trộn. Vì vậy, một lượt trộn toàn bộ dữ liệu tốn:

\[
\Theta(N/B)
\]

lần I/O, nếu đọc và ghi đều được tính.

## 8. Số lượt trộn

Ban đầu có:

\[
R_0=\left\lceil\frac NM\right\rceil
\]

run. Mỗi lượt trộn nhóm tối đa \(d\) run thành một run mới. Sau một lượt, số run giảm xấp xỉ hệ số \(d\):

\[
R_1\le\left\lceil\frac{R_0}{d}\right\rceil.
\]

Sau \(p\) lượt, số run không vượt khoảng:

\[
\left\lceil\frac{R_0}{d^p}\right\rceil.
\]

Muốn còn một run, cần:

\[
d^p\ge R_0.
\]

Do đó:

\[
p=\left\lceil\log_d R_0\right\rceil
=\left\lceil\log_{\Theta(M/B)}(N/M)\right\rceil
\]

trong cách viết bỏ qua các hệ số hằng.

Vì \(d=\Theta(M/B)\), số lượt trộn có bậc:

\[
O\left(1+\log_{M/B}\frac NM\right).
\]

## 9. Cận I/O của multiway mergesort

Giai đoạn tạo run tốn \(\Theta(N/B)\) I/O. Mỗi lượt trộn tốn \(\Theta(N/B)\) I/O. Với \(p\) lượt trộn:

\[
T_{\mathrm{IO}}(N)
=\Theta\left(\frac NB(1+p)\right).
\]

Thay số lượt trộn:

\[
T_{\mathrm{IO}}(N)
=\Theta\left(
\frac NB\left(
1+\log_{M/B}\frac NM
\right)
\right).
\]

Vì:

\[
\log_{M/B}\frac NB
=\log_{M/B}\frac NM
+\log_{M/B}\frac MB
=\log_{M/B}\frac NM+1,
\]

ta có dạng chuẩn:

\[
\boxed{
\operatorname{Sort}(N)
=O\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

Trong mô hình sắp xếp so sánh ngoài bộ nhớ chuẩn, đây là cận trên tối ưu tiệm cận và khớp với cận dưới:

\[
\boxed{
\operatorname{Sort}(N)
=\Theta\left(
\frac NB\log_{M/B}\frac NB
\right).
}
\]

Biểu thức này áp dụng trong miền \(N\) đủ lớn so với \(M\), với \(M/B\) lớn hơn một hằng số. Nếu \(N\le M\), chỉ cần đọc dữ liệu vào RAM và sắp xếp nội bộ; nếu phải ghi kết quả ra ngoài, chi phí I/O là \(\Theta(N/B)\).

## 10. Cận dưới I/O cho sắp xếp

Trong mô hình so sánh/indivisibility, các khóa là những đối tượng tùy ý; thuật toán không thể khai thác trực tiếp biểu diễn bit của khóa để sắp xếp bằng radix hoặc counting sort. Đầu ra phải đặt \(N\) bản ghi theo thứ tự khóa.

Cận dưới kinh điển cho sắp xếp ngoài bộ nhớ là:

\[
\boxed{
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

block transfers, trong miền \(N\) lớn hơn bộ nhớ và \(M\ge 2B\) theo các giả định chuẩn.

Ý nghĩa của cận này:

- \(\Omega(N/B)\) là chi phí tối thiểu để đọc dữ liệu và ghi kết quả.
- Khi \(N\) lớn hơn nhiều so với \(M\), một lần quét là chưa đủ để sắp xếp.
- Mỗi lượt xử lý chỉ có thể kết hợp một số lượng run bị giới hạn bởi dung lượng bộ nhớ và kích thước khối.
- Số lượt cần thiết tăng theo logarit cơ số \(M/B\) của tỷ lệ kích thước dữ liệu so với khối/bộ nhớ.

Chứng minh tổng quát dùng lập luận đếm hoán vị và giới hạn số thứ tự có thể phân biệt sau một số lần chuyển khối trong mô hình comparison/indivisibility. Trực giác nhiều lượt trộn giải thích vì sao biểu thức logarit xuất hiện; nó không thay thế chứng minh tổng quát cho mọi thuật toán sắp xếp.

## 11. So sánh với cận dưới sắp xếp trong RAM

Trong mô hình comparison sort nội bộ, sắp xếp \(N\) khóa phân biệt cần:

\[
\Omega(N\log N)
\]

phép so sánh trong trường hợp xấu nhất.

Trong mô hình I/O, cận dưới là:

\[
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

lần chuyển khối.

Hai cận đo hai tài nguyên khác nhau:

- Cận RAM đếm phép so sánh hoặc phép toán CPU.
- Cận I/O đếm số khối dữ liệu đi qua ranh giới bộ nhớ trong/ngoài.

Một thuật toán có thể đạt cận I/O tối ưu nhưng vẫn thực hiện nhiều phép tính CPU. Ngược lại, một thuật toán dùng ít phép so sánh có thể có locality kém và phát sinh quá nhiều lần I/O.

Không được so sánh trực tiếp hai biểu thức như thể chúng cùng đơn vị.

## 12. Ví dụ tính số lượt trộn

Giả sử:

\[
N=10^9,\qquad M=10^6,\qquad B=10^3
\]

bản ghi.

Số run ban đầu:

\[
R_0=\left\lceil\frac{10^9}{10^6}\right\rceil=1000.
\]

Fan-in lý tưởng theo tỷ lệ bộ nhớ/khối:

\[
\frac MB=\frac{10^6}{10^3}=1000.
\]

Với một hằng số phần bộ nhớ dành cho bộ đệm đầu ra và cấu trúc chọn, fan-in thực tế có thể thấp hơn 1000 một chút. Ở mức tiệm cận, nó vẫn là \(\Theta(1000)\). Trong ví dụ lý tưởng, một lượt trộn có thể gộp toàn bộ 1000 run thành một run cuối.

Số khối của dữ liệu:

\[
\frac NB=\frac{10^9}{10^3}=10^6.
\]

Tạo run đọc khoảng \(10^6\) khối và ghi khoảng \(10^6\) khối. Lượt trộn cuối cũng đọc và ghi khoảng \(10^6\) khối. Tổng cộng xấp xỉ \(4\cdot10^6\) lần chuyển khối, bỏ qua các chi phí nhỏ và phần làm tròn.

Ví dụ cho thấy thuật toán không cần nạp toàn bộ \(10^9\) bản ghi vào RAM; nó dùng các đoạn vừa bộ nhớ và nhiều bộ đệm để trộn tuần tự.

## 13. Vai trò của tính cục bộ

Tính cục bộ (locality) mô tả xu hướng truy cập dữ liệu gần nhau về thời gian hoặc vị trí:

- **Locality theo không gian:** khi đọc một vị trí, các vị trí lân cận cũng có khả năng được dùng.
- **Locality theo thời gian:** dữ liệu vừa dùng có khả năng được dùng lại sớm.

I/O theo khối khai thác locality theo không gian. Khi đọc một khối gồm \(B\) bản ghi, thuật toán nhận được nhiều bản ghi trong một lần chuyển. Nếu xử lý hết khối trước khi đọc khối tiếp theo, chi phí chuyển khối được phân bổ trên nhiều bản ghi.

Multiway merge có locality tốt vì đọc tuần tự từng run và ghi tuần tự run đầu ra. Nó không cần nhảy tùy ý giữa các vị trí đĩa cho từng bản ghi.

## 14. Bộ đệm và fan-in

Để trộn \(d\) run, thuật toán thường cấp:

- Một bộ đệm đầu vào cho mỗi run, kích thước một khối \(B\).
- Một bộ đệm đầu ra kích thước \(B\).
- Vùng nhớ cho heap hoặc cấu trúc chọn phần tử nhỏ nhất.

Phần bộ đệm đầu vào cần khoảng \(dB\) bản ghi. Vì tổng bộ nhớ là \(M\), ta có:

\[
dB+B+O(d)\le M
\]

trong một cách triển khai đơn giản, bỏ qua chi tiết kích thước khóa và con trỏ. Suy ra:

\[
d=O(M/B).
\]

Với cách phân bổ hợp lý, có thể đạt \(d=\Theta(M/B)\). Fan-in càng lớn, số lượt trộn càng ít, nhưng mỗi run có bộ đệm nhỏ hơn hoặc cấu trúc chọn phức tạp hơn. Đây là đánh đổi giữa số luồng trộn và khả năng giữ dữ liệu trong RAM.

## 15. Tại sao đọc tuần tự thường tốt hơn truy cập ngẫu nhiên?

Trong mô hình I/O lý tưởng, mỗi lần chuyển một khối có cùng chi phí bất kể vị trí. Trên thiết bị thực:

- Đọc tuần tự thường tận dụng băng thông cao.
- Truy cập ngẫu nhiên trên đĩa cơ có thể phát sinh seek và độ trễ quay.
- SSD không có seek cơ học, nhưng truy cập ngẫu nhiên nhỏ vẫn có thể chịu chi phí lệnh, độ trễ và khuếch đại ghi.
- Hệ thống tệp, cache và bộ điều khiển có thể gộp hoặc sắp lịch yêu cầu I/O.

Do đó, cùng số byte được đọc, một mẫu truy cập tuần tự có thể nhanh hơn nhiều mẫu truy cập ngẫu nhiên nhỏ. Mô hình block-transfer ghi nhận số khối, nhưng không mô tả đầy đủ độ trễ seek, hàng đợi, song song thiết bị hoặc trạng thái cache.

## 16. Giả định về khóa và mô hình so sánh

Cận dưới sắp xếp nêu trên áp dụng cho mô hình comparison/indivisibility:

- Khóa là các giá trị tùy ý.
- Thuật toán chỉ học thứ tự tương đối thông qua phép so sánh.
- Bản ghi được xem như đơn vị không thể tùy ý tách thành các bit để khai thác cấu trúc.
- Đầu ra phải sắp xếp đúng theo thứ tự khóa.

Nếu khóa là số nguyên \(w\) bit và miền giá trị bị giới hạn, thuật toán có thể dùng radix sort, counting sort hoặc các kỹ thuật phân phối. Khi đó, cận dưới comparison-based không nhất thiết áp dụng.

Việc dùng một mô hình mạnh hơn không làm cận dưới sai; nó chỉ thay đổi lớp thuật toán được phép và do đó thay đổi bài toán chứng minh.

## 17. Sắp xếp số nguyên và radix sort ngoài bộ nhớ

Radix sort xử lý khóa theo từng nhóm bit hoặc chữ số. Nếu khóa có \(w\) bit và mỗi lượt xử lý \(r\) bit, số lượt phân phối là khoảng:

\[
\left\lceil\frac wr\right\rceil.
\]

Trong mỗi lượt, thuật toán phân phối bản ghi vào các bucket theo chữ số hiện tại rồi gom các bucket lại. Nếu mỗi lượt đọc và ghi toàn bộ dữ liệu tuần tự, chi phí I/O có dạng:

\[
O\left(
\frac NB\left\lceil\frac wr\right\rceil
\right)
\]

trong một thiết kế có thể quản lý bucket và bộ đệm phù hợp. Chi phí bộ nhớ cho bucket, số lượng bucket, phân phối lệch và cách gom dữ liệu cần được tính riêng.

Với \(w\) cố định và \(r\) được chọn phù hợp, số lượt có thể là hằng số theo \(N\). Điều này không mâu thuẫn với cận sắp xếp so sánh vì radix sort khai thác biểu diễn số nguyên thay vì chỉ so sánh khóa.

## 18. Bản ghi lớn và khóa tách rời

Nếu bản ghi có kích thước lớn, việc chuyển toàn bộ bản ghi mỗi lần so sánh có thể lãng phí I/O. Một cách tổ chức là:

1. Đọc khóa và con trỏ hoặc định danh bản ghi.
2. Sắp xếp các cặp khóa/định danh trong bộ nhớ.
3. Sau khi có thứ tự, truy xuất bản ghi đầy đủ hoặc tạo chỉ mục thứ tự.

Cách này giảm lượng dữ liệu phải chuyển trong giai đoạn sắp xếp, nhưng có thể phát sinh truy cập ngẫu nhiên khi lấy lại bản ghi gốc. Nếu yêu cầu xuất toàn bộ bản ghi theo thứ tự, cần tính chi phí đọc lại và ghi đầu ra.

Do đó, cận theo số bản ghi chỉ phù hợp khi kích thước bản ghi cố định hoặc được giới hạn. Với bản ghi biến độ dài, phải phân tích theo byte hoặc theo kích thước khóa và payload riêng.

## 19. Dữ liệu đã có thứ tự từng phần

Nếu đầu vào đã được chia thành \(R\) run tăng dần, thuật toán không cần tạo run ban đầu bằng cách sắp xếp từng đoạn. Nó có thể trộn trực tiếp.

Với fan-in \(d=\Theta(M/B)\), số lượt trộn còn:

\[
O(\log_d R).
\]

Chi phí I/O:

\[
O\left(\frac NB(1+\log_{M/B}R)\right).
\]

Nếu \(R=1\), dữ liệu đã được sắp xếp; có thể chỉ cần quét để đọc hoặc ghi theo yêu cầu. Nếu \(R\) nhỏ, số lượt trộn giảm so với trường hợp dữ liệu hoàn toàn chưa có thứ tự.

Đây là ví dụ về độ phức tạp nhạy theo cấu trúc đầu vào. Cận worst-case vẫn cần xét trường hợp số run lớn nhất có thể.

## 20. Sắp xếp ổn định và khóa trùng

Sắp xếp ổn định giữ nguyên thứ tự tương đối của các bản ghi có khóa bằng nhau. Để đạt tính ổn định khi trộn, có thể:

- Dùng thứ tự ưu tiên run hoặc vị trí gốc khi khóa bằng nhau.
- Gắn chỉ số đầu vào vào khóa so sánh như một thành phần phụ.

Trong mô hình so sánh, việc thêm quy tắc phá hòa thường không làm thay đổi bậc tiệm cận của số lần I/O. Tuy nhiên, chỉ số gốc có thể làm tăng kích thước khóa hoặc bộ nhớ một lượng phụ thuộc \(\log N\) bit.

Nếu bản ghi có khóa trùng, cận dưới sắp xếp vẫn thường được phát biểu cho trường hợp xấu nhất với các khóa phân biệt. Một thuật toán đúng cho mọi đầu vào phải xử lý được cả trường hợp phân biệt đó; việc có khóa trùng trong một số đầu vào không làm giảm cận worst-case.

## 21. Bộ nhớ đệm, cache và mô hình cache-oblivious

Mô hình I/O cổ điển giả định thuật toán biết \(M\) và \(B\) để chọn kích thước run và fan-in. Trong hệ thống có nhiều tầng cache, một thuật toán có thể cần hoạt động tốt ở nhiều cặp dung lượng/khối khác nhau.

Thuật toán cache-oblivious không nhận \(M,B\) làm tham số tường minh trong mã nguồn. Nó tổ chức truy cập đệ quy hoặc theo cấu trúc phân cấp sao cho có locality tốt trên nhiều mức bộ nhớ.

Khi phân tích cache-oblivious, ta vẫn có thể đánh giá số lần chuyển khối theo từng cặp \(M,B\), nhưng chứng minh phải chỉ ra thuật toán đạt cận cho các mức bộ nhớ tương ứng dưới những giả định cụ thể.

Không nên đồng nhất:

- External-memory algorithm: thường biết \(M,B\) và tối ưu I/O theo chúng.
- Cache-oblivious algorithm: không cần biết trước \(M,B\), nhưng được phân tích bằng mô hình chuyển khối.
- Cache-aware implementation: có thể điều chỉnh tham số theo cache hoặc thiết bị cụ thể.

## 22. Một đĩa, nhiều đĩa và I/O song song

Mô hình cơ bản thường giả định một luồng I/O hoặc một thiết bị. Nếu có \(P\) đĩa độc lập và mỗi đĩa chuyển một khối trong một vòng I/O, hệ thống có thể chuyển tối đa \(PB\) bản ghi song song trong điều kiện phân phối dữ liệu và lịch truy cập phù hợp.

Điều này có thể giảm thời gian I/O, nhưng không tự động giảm tổng số byte cần truyền. Cần phân biệt:

- Tổng số block transfers trên mọi thiết bị.
- Số vòng I/O song song.
- Khả năng cân bằng dữ liệu giữa các đĩa.
- Chi phí đồng bộ và hợp nhất kết quả.

Nếu dữ liệu bị dồn vào một đĩa, các đĩa còn lại có thể nhàn rỗi và lợi ích song song giảm. Cận trong mô hình nhiều đĩa vì vậy cần nêu rõ giả định phân phối và khả năng truy cập đồng thời.

## 23. Các giả định làm thay đổi cận

| Giả định | Hệ quả đối với phân tích |
|---|---|
| \(N\le M\) | Dữ liệu vừa RAM; nếu đầu vào ở ngoài, chỉ cần đọc vào rồi sắp xếp nội bộ và có thể ghi kết quả |
| \(N\gg M\) | Cần nhiều lượt xử lý ngoài bộ nhớ |
| Khóa tùy ý, chỉ so sánh | Cận comparison-based sorting áp dụng |
| Khóa số nguyên miền nhỏ | Radix/counting/distribution sort có thể vượt cận so sánh |
| Bản ghi kích thước cố định | Có thể đo \(N,M,B\) theo số bản ghi |
| Bản ghi biến độ dài | Nên đo tổng byte và số khối thực tế |
| Đầu ra phải lưu tường minh | Phải tính cả I/O ghi kết quả |
| Đầu ra chỉ là chỉ mục hoặc thứ tự tham chiếu | Có thể ghi ít dữ liệu hơn nhưng phải tính chi phí truy xuất sau đó |
| Một thiết bị I/O | Độ trễ và thông lượng theo một luồng/thiết bị |
| Nhiều thiết bị song song | Phải mô hình hóa tổng work và số vòng I/O song song |
| Cache lạnh | Dữ liệu cần được nạp từ tầng ngoài |
| Cache nóng | Một phần dữ liệu có thể đã nằm trong cache, làm số I/O quan sát được giảm |

Một cận chỉ có ý nghĩa khi mô hình và giả định được công bố. Hai kết quả dùng mô hình khác nhau không thể so sánh chỉ bằng cách nhìn vào số mũ.

## 24. Cận I/O không phải thời gian thực thi đầy đủ

Mô hình I/O đếm block transfers, không trực tiếp đo:

- Số phép so sánh trong RAM.
- Chi phí tính hash hoặc giải mã.
- Thời gian seek hoặc độ trễ thiết bị chi tiết.
- Cấp phát bộ nhớ và garbage collection.
- Đồng bộ luồng và tranh chấp khóa.
- Nén/giải nén dữ liệu.

Một thuật toán có cận I/O tốt vẫn có thể chậm nếu CPU thực hiện quá nhiều công việc hoặc dữ liệu cần giải mã tốn kém. Ngược lại, thuật toán có nhiều phép tính CPU nhưng đọc tuần tự hiệu quả có thể tận dụng băng thông tốt.

Khi đánh giá hệ thống, nên báo ít nhất:

1. Số lần đọc khối.
2. Số lần ghi khối.
3. Tổng byte đọc/ghi.
4. Thời gian CPU.
5. Thời gian I/O và thời gian chờ.
6. Bộ nhớ trong và số bộ đệm.

## 25. Đo thực nghiệm cận I/O

Để so sánh hai thuật toán sắp xếp ngoài bộ nhớ, cần kiểm soát:

- Cùng tập dữ liệu và cùng kích thước bản ghi.
- Cùng thứ tự khóa hoặc cùng phân phối khóa.
- Cùng giới hạn RAM và kích thước buffer.
- Cùng thiết bị lưu trữ và định dạng tệp.
- Cùng trạng thái cache nếu có thể.
- Cùng yêu cầu ổn định hay không ổn định.
- Cùng yêu cầu ghi kết quả ra đĩa hay chỉ trả vị trí.

Nên đo riêng:

- Số lượt quét dữ liệu.
- Số block transfers đọc và ghi.
- Tổng byte truyền.
- CPU time và wall-clock time.
- Tốc độ tuần tự và tỷ lệ truy cập ngẫu nhiên.
- Bộ nhớ đỉnh và số buffer đang hoạt động.

Một benchmark chỉ ghi wall-clock time không giải thích được thuật toán chậm do I/O, CPU hay cache. Đếm I/O giúp kiểm tra mô hình, nhưng thời gian thực tế còn phụ thuộc phần cứng và hệ điều hành.

## 26. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng \(O(N\log N)\) phép so sánh làm cận I/O | Hai đại lượng đo tài nguyên khác nhau | Báo riêng comparison count và block transfers |
| Quên chia cho \(B\) khi đếm quét | Một I/O chuyển cả khối | Dùng \(\Theta(N/B)\) cho scan |
| Giả định có thể trộn vô hạn run | Bộ nhớ chỉ giữ hữu hạn buffer | Chặn fan-in bởi \(\Theta(M/B)\) |
| Chỉ tính lượt trộn mà quên tạo run ban đầu | Bỏ chi phí đọc và ghi các đoạn đã sắp xếp | Tính run generation và mọi merge pass |
| Bỏ I/O ghi kết quả cuối | Kết quả tường minh phải được lưu hoặc truyền | Tính cả đọc và ghi |
| Áp dụng cận comparison sort cho radix sort | Radix khai thác biểu diễn khóa | Nêu rõ lớp thuật toán và giả định khóa |
| Đếm bản ghi khi kích thước bản ghi biến đổi | Một bản ghi có thể chiếm nhiều khối | Phân tích theo byte hoặc tổng độ dài |
| Coi mọi truy cập khối có cùng latency trên thiết bị thật | Bỏ qua seek, cache, queue và băng thông | Phân biệt mô hình I/O trừu tượng với benchmark |
| Bỏ chi phí CPU vì chỉ quan tâm I/O | Thuật toán vẫn có thể bị CPU-bound | Báo cả I/O và CPU |
| So sánh kết quả từ cache nóng với cache lạnh | Số I/O vật lý khác nhau | Chuẩn hóa trạng thái cache hoặc báo riêng |
| Coi nhiều đĩa luôn tăng tốc tuyến tính | Có thể mất cân bằng hoặc nghẽn đồng bộ | Nêu giả định phân phối và đo song song |

## 27. Quy trình phân tích cận I/O cho sắp xếp

Khi phân tích một thuật toán sắp xếp ngoài bộ nhớ:

1. **Xác định đầu vào.** Có \(N\) bản ghi hay \(S\) byte?
2. **Chọn mô hình.** Bộ nhớ trong \(M\), khối \(B\), số thiết bị và cách đếm I/O.
3. **Nêu giả định khóa.** Khóa tùy ý theo comparison model hay số nguyên có miền hữu hạn?
4. **Nêu yêu cầu đầu ra.** Kết quả phải được ghi ra ngoài hay chỉ trả thứ tự tham chiếu?
5. **Tính số run ban đầu.** Thường là \(\lceil N/M\rceil\).
6. **Tính fan-in.** Bộ nhớ cho phép trộn bao nhiêu run đồng thời, thường \(\Theta(M/B)\)?
7. **Tính số lượt.** Dùng logarit cơ số fan-in.
8. **Tính I/O mỗi lượt.** Đọc và ghi toàn bộ dữ liệu theo khối.
9. **Cộng run generation.** Không bỏ lượt đọc/ghi ban đầu.
10. **Đối chiếu cận dưới.** So sánh với \(\Omega((N/B)\log_{M/B}(N/B))\) khi giả định áp dụng.
11. **Phân tích tài nguyên khác.** CPU, bộ nhớ, locality và thời gian thực.
12. **Công bố giới hạn.** Nêu trường hợp \(N\le M\), khóa số nguyên, bản ghi biến độ dài, cache và nhiều thiết bị.

## 28. Bài tập tự kiểm tra

### Bài 1

Trong mô hình I/O, một lần chuyển khối đọc \(B\) bản ghi. Quét tuần tự \(N\) bản ghi cần bao nhiêu lần đọc khối?

**Đáp án:**

\[
\Theta\left(1+\frac NB\right),
\]

và với \(N\) lớn hơn \(B\), viết gọn là \(\Theta(N/B)\).

### Bài 2

Vì sao external mergesort có thể trộn khoảng \(\Theta(M/B)\) run cùng lúc?

**Đáp án:** Mỗi run cần một buffer đầu vào kích thước \(B\), và cần thêm buffer đầu ra cùng vùng nhớ phụ. Tổng bộ nhớ \(M\) vì vậy chỉ hỗ trợ số buffer đầu vào tỷ lệ với \(M/B\).

### Bài 3

Nếu có \(R_0\) run ban đầu và fan-in \(d\), cần khoảng bao nhiêu lượt trộn?

**Đáp án:**

\[
\left\lceil\log_d R_0\right\rceil.
\]

### Bài 4

Cận I/O sắp xếp so sánh ngoài bộ nhớ trong miền \(N\) lớn hơn \(M\) là gì?

**Đáp án:**

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right).
\]

### Bài 5

Cận \(\Omega((N/B)\log_{M/B}(N/B))\) có áp dụng trực tiếp cho mọi radix sort không?

**Đáp án:** Không. Cận này thuộc mô hình comparison/indivisibility với khóa tùy ý. Radix sort khai thác biểu diễn số nguyên và miền khóa nên cần phân tích theo giả định khác.

### Bài 6

Vì sao thuật toán có số phép so sánh nhỏ vẫn có thể có nhiều I/O?

**Đáp án:** Vì các phép so sánh có thể truy cập dữ liệu ở các khối khác nhau, gây nhiều lần chuyển khối hoặc locality kém. Comparison count không đo block transfers.

### Bài 7

Nếu \(N\le M\), dữ liệu nằm trên đĩa và kết quả đã sắp xếp phải được ghi ra đĩa, cận I/O là bao nhiêu?

**Đáp án:** Đọc dữ liệu vào RAM và ghi kết quả cần \(\Theta(N/B)\) I/O; phần sắp xếp nội bộ không tạo thêm lượt chuyển khối theo mô hình đơn giản.

## 29. Kết luận

Cận I/O cho sắp xếp mô tả lượng dữ liệu tối thiểu phải chuyển giữa bộ nhớ trong và bộ nhớ ngoài khi sắp xếp các khóa tùy ý. Với \(N\) bản ghi, bộ nhớ trong chứa \(M\) bản ghi và mỗi khối chứa \(B\) bản ghi, sắp xếp so sánh ngoài bộ nhớ cần:

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right)
\]

lần chuyển khối trong miền dữ liệu lớn hơn bộ nhớ và theo các giả định chuẩn của mô hình. External multiway mergesort đạt cận này bằng cách tạo các run vừa RAM rồi trộn khoảng \(\Theta(M/B)\) run mỗi lượt.

Cận trên và cận dưới phụ thuộc vào mô hình: kích thước bản ghi, dung lượng RAM, kích thước khối, loại khóa, cách mã hóa, yêu cầu đầu ra và số thiết bị. Mô hình I/O không thay thế phân tích CPU hoặc benchmark trên phần cứng thật. Khi công bố kết quả, hãy nêu rõ giả định, tách block transfers khỏi phép so sánh, và giải thích locality cùng cách tổ chức buffer để người đọc có thể đánh giá đúng thuật toán.
