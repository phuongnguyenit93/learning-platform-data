# Radix sort theo số lượt, cơ số và độ dài khóa

Radix sort sắp xếp dữ liệu bằng cách xử lý từng chữ số hoặc từng nhóm bit của khóa. Thay vì so sánh trực tiếp mọi cặp phần tử, thuật toán phân loại phần tử theo một phần nhỏ của khóa, lặp lại qua nhiều lượt cho đến khi đã xử lý hết các vị trí cần thiết.

Ba yếu tố quyết định chi phí của radix sort là:

- \(n\): số phần tử cần sắp xếp.
- \(r\): cơ số, tức số giá trị có thể có của một chữ số.
- \(d\): số chữ số hoặc số lượt cần xử lý để biểu diễn khóa.

Nếu mỗi lượt dùng một thuật toán phân loại ổn định có thời gian \(\Theta(n+r)\), tổng thời gian của radix sort LSD là:

\[
\boxed{T(n,d,r)=\Theta(d(n+r)).}
\]

Bộ nhớ phụ thường là:

\[
\boxed{S(n,r)=\Theta(n+r).}
\]

Vì vậy, radix sort có thể chạy tuyến tính theo \(n\) khi số lượt và cơ số được giữ phù hợp. Tuy nhiên, nếu khóa dài hoặc cơ số quá lớn, số lượt và chi phí mỗi lượt đều tăng. Không thể kết luận radix sort luôn là \(O(n)\) mà không nêu độ dài khóa và cơ số.

Bài học thuộc môn **Computer Science Algorithm Analysis**, nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Ta sẽ mô hình hóa radix sort theo số lượt, cơ số và độ dài khóa; giải thích vai trò của tính ổn định; phân tích cách chọn cơ số; áp dụng cho số nguyên và chuỗi; rồi so sánh với các thuật toán sắp xếp dựa trên so sánh.

Sau bài học, bạn có thể:

- Giải thích nguyên lý radix sort và phân biệt LSD với MSD.
- Xác định số lượt từ độ dài khóa và cơ số.
- Lập cận thời gian \(\Theta(d(n+r))\) và bộ nhớ \(\Theta(n+r)\) cho radix sort LSD dùng counting sort ổn định.
- Giải thích vì sao mỗi lượt LSD phải ổn định.
- Chứng minh tính đúng đắn bằng bất biến sau từng lượt.
- Phân tích ảnh hưởng của việc tăng hoặc giảm cơ số.
- Áp dụng radix sort cho số nguyên, khóa nhị phân, chuỗi và bản ghi có khóa.
- Nêu rõ giả thiết về kích thước khóa, phép trích chữ số và chi phí sao chép dữ liệu.

## 1. Nguyên lý của radix sort

Một khóa được xem như một dãy chữ số trong một cơ số \(r\). Mỗi chữ số nhận một trong \(r\) giá trị:

\[
0,1,\ldots,r-1.
\]

Ví dụ, số \(4725\) trong hệ thập phân có bốn chữ số:

\[
4,\ 7,\ 2,\ 5.
\]

Trong hệ nhị phân, cùng một giá trị được biểu diễn bằng các bit \(0\) và \(1\). Trong hệ cơ số \(256\), mỗi chữ số có thể tương ứng với một byte.

Radix sort phân loại phần tử theo các chữ số của khóa. Sau khi xử lý đủ vị trí, thứ tự theo từng chữ số kết hợp lại thành thứ tự của toàn bộ khóa.

### Hai hướng xử lý chính

- **LSD radix sort (Least Significant Digit):** xử lý từ chữ số ít quan trọng nhất đến chữ số quan trọng nhất, thường là từ phải sang trái.
- **MSD radix sort (Most Significant Digit):** xử lý từ chữ số quan trọng nhất đến chữ số ít quan trọng nhất, thường là từ trái sang phải, rồi tiếp tục đệ quy hoặc phân loại trong từng nhóm.

LSD thường dùng một phép phân loại ổn định cho mỗi lượt. MSD chia dữ liệu thành các nhóm theo tiền tố; có thể dừng sớm ở nhóm có khóa đã phân biệt hoặc đã hết chữ số.

Bài học này tập trung vào LSD radix sort dùng counting sort ổn định, vì dạng này cho công thức thời gian rõ ràng theo \(n\), \(r\) và \(d\).

## 2. Các tham số quyết định độ phức tạp

Gọi:

- \(n\): số khóa.
- \(r\): cơ số của mỗi chữ số.
- \(d\): số chữ số cần xử lý.
- \(U\): giá trị khóa lớn nhất, nếu khóa là số nguyên không âm.
- \(B\): số bit cần để biểu diễn khóa, nếu dùng nhóm bit.

Nếu khóa là số nguyên trong đoạn \([0,U]\), số chữ số trong cơ số \(r\) là:

\[
\boxed{
d=\left\lceil\log_r(U+1)\right\rceil.
}
\]

Nếu tất cả khóa đều bằng \(0\), không cần thực hiện lượt phân loại nào; trong các phân tích thông thường ta giả sử \(U\geq1\).

Nếu khóa có độ dài cố định \(B\) bit và mỗi lượt xử lý \(b\) bit, cơ số là:

\[
r=2^b
\]

và số lượt là:

\[
\boxed{
d=\left\lceil\frac{B}{b}\right\rceil.
}
\]

Nếu khóa là chuỗi có độ dài cố định \(L\) trên bảng chữ cái gồm \(\sigma\) ký hiệu, có thể xem mỗi ký tự là một chữ số với cơ số:

\[
r=\sigma,\qquad d=L.
\]

Cần phân biệt độ dài khóa với số phần tử. Hai bộ dữ liệu có cùng \(n\) nhưng khóa dài khác nhau có thể cần số lượt radix sort khác nhau.

## 3. Một lượt phân loại ổn định tốn bao nhiêu?

LSD radix sort thường dùng counting sort ổn định để sắp xếp theo một chữ số. Giả sử mỗi khóa có chữ số hiện tại nằm trong khoảng \(0\) đến \(r-1\).

Một lượt counting sort ổn định có thể thực hiện như sau:

1. Khởi tạo mảng đếm gồm \(r\) phần tử.
2. Đếm số lần xuất hiện của từng chữ số.
3. Tính tổng tích lũy để xác định đoạn đích của mỗi chữ số.
4. Duyệt đầu vào theo thứ tự phù hợp và đặt từng phần tử vào vị trí đích.
5. Trả về mảng đã được sắp xếp ổn định theo chữ số hiện tại.

### Chi phí từng bước

| Bước | Công việc | Thời gian |
|---|---|---:|
| Khởi tạo bộ đếm | Đặt \(r\) ô đếm về \(0\) | \(\Theta(r)\) |
| Đếm chữ số | Đọc \(n\) phần tử | \(\Theta(n)\) |
| Tính tổng tích lũy | Duyệt mảng đếm | \(\Theta(r)\) |
| Ghi đầu ra | Đặt \(n\) phần tử vào mảng kết quả | \(\Theta(n)\) |

Tổng thời gian một lượt là:

\[
\boxed{T_{\mathrm{pass}}(n,r)=\Theta(n+r).}
\]

Nếu dùng một mảng đầu ra dài \(n\) và mảng đếm dài \(r\), bộ nhớ phụ là:

\[
\boxed{S_{\mathrm{pass}}(n,r)=\Theta(n+r).}
\]

Mảng đầu ra có thể được tái sử dụng qua các lượt, thay vì cấp phát mới ở mỗi lượt. Việc tái sử dụng giảm số lần cấp phát nhưng không làm thay đổi cận bộ nhớ tiệm cận.

## 4. Vì sao LSD cần phân loại ổn định?

Một thuật toán sắp xếp ổn định giữ nguyên thứ tự tương đối của các phần tử có cùng khóa phân loại.

Trong LSD radix sort, mỗi lượt xử lý một chữ số nhưng phải bảo toàn thứ tự đã được thiết lập bởi các chữ số ít quan trọng hơn ở những lượt trước.

Ví dụ, xét hai số:

\[
21,\qquad 22.
\]

Sau lượt hàng đơn vị, \(21\) đứng trước \(22\) vì chữ số đơn vị \(1\) nhỏ hơn \(2\). Ở lượt hàng chục, cả hai đều có chữ số \(2\). Lượt này phải ổn định để giữ \(21\) trước \(22\). Nếu phép phân loại hàng chục đảo thứ tự hai phần tử cùng chữ số, kết quả cuối có thể thành \(22,21\) và sai.

Tương tự, ở mỗi lượt, các phần tử có cùng chữ số hiện tại phải giữ thứ tự theo những chữ số ít quan trọng hơn đã xử lý trước đó.

### Bất biến sau mỗi lượt

Sau khi xử lý \(k\) chữ số ít quan trọng nhất, dãy phải được sắp xếp theo giá trị của \(k\) chữ số cuối.

- **Cơ sở:** trước lượt đầu tiên, không có chữ số nào được xét; bất biến đúng một cách hiển nhiên.
- **Bước quy nạp:** giả sử dãy đã được sắp xếp theo \(k\) chữ số cuối. Lượt tiếp theo phân loại ổn định theo chữ số thứ \(k+1\). Các phần tử có cùng chữ số mới giữ nguyên thứ tự theo \(k\) chữ số trước đó. Vì vậy, dãy sau lượt mới được sắp xếp theo \(k+1\) chữ số cuối.
- **Kết thúc:** sau \(d\) lượt, mọi chữ số của khóa đã được xét. Dãy được sắp xếp theo toàn bộ khóa.

Đây là lý do tính ổn định không chỉ là một thuộc tính phụ. Nó là điều kiện bảo đảm tính đúng đắn của cách xây dựng LSD.

## 5. Công thức thời gian và bộ nhớ của LSD radix sort

Mỗi lượt có thời gian \(\Theta(n+r)\). Có \(d\) lượt, nên:

\[
T(n,d,r)
=
d\cdot\Theta(n+r).
\]

Do đó:

\[
\boxed{T(n,d,r)=\Theta(d(n+r)).}
\]

Bộ nhớ phụ gồm mảng kết quả kích thước \(n\) và bộ đếm kích thước \(r\):

\[
\boxed{S(n,r)=\Theta(n+r).}
\]

Công thức trên giả định:

- Trích chữ số của mỗi khóa có chi phí \(\Theta(1)\).
- Mỗi phần tử có kích thước biểu diễn cố định hoặc được di chuyển bằng tham chiếu.
- Counting sort ổn định có thời gian \(\Theta(n+r)\).
- Cơ số \(r\) và số lượt \(d\) được xác định từ biểu diễn khóa.
- Không tính chi phí I/O hoặc cấp phát ngoài mô hình đã nêu.

Nếu khóa là số nguyên độ chính xác tùy ý, thao tác lấy chữ số có thể không còn là hằng số. Khi đó cần bổ sung chi phí xử lý bit hoặc số lớn.

### Khi nào radix sort là tuyến tính?

Nếu \(d\) và \(r\) là các hằng số độc lập với \(n\), thì:

\[
T(n,d,r)=\Theta(n).
\]

Nhưng nếu độ dài khóa tăng theo \(n\), số lượt có thể tăng. Chẳng hạn, nếu khóa có \(B=\Theta(\log n)\) bit và mỗi lượt xử lý một số bit cố định, thì \(d=\Theta(\log n)\), dẫn đến:

\[
T(n)=\Theta(n\log n)
\]

khi \(r\) là hằng số.

Vì vậy, phát biểu “radix sort chạy tuyến tính” chỉ đúng dưới giả thiết thích hợp về độ dài khóa và cơ số.

## 6. Ví dụ: sắp xếp số nguyên thập phân

Xét dãy:

\[
170,\ 45,\ 75,\ 90,\ 802,\ 24,\ 2,\ 66.
\]

Dùng LSD radix sort với cơ số \(r=10\). Khóa lớn nhất là \(802\), nên cần:

\[
d=\lceil\log_{10}(803)\rceil=3
\]

lượt: hàng đơn vị, hàng chục và hàng trăm.

### Lượt 1 — Hàng đơn vị

Chữ số cuối lần lượt là:

\[
0,\ 5,\ 5,\ 0,\ 2,\ 4,\ 2,\ 6.
\]

Sau khi phân loại ổn định:

\[
170,\ 90,\ 802,\ 2,\ 24,\ 45,\ 75,\ 66.
\]

### Lượt 2 — Hàng chục

Xét chữ số hàng chục của dãy vừa thu được:

\[
7,\ 9,\ 0,\ 0,\ 2,\ 4,\ 7,\ 6.
\]

Sau khi phân loại ổn định:

\[
802,\ 2,\ 24,\ 45,\ 66,\ 170,\ 75,\ 90.
\]

Lưu ý rằng thứ tự của \(170\) và \(75\) trong nhóm hàng chục bằng \(7\) vẫn giữ theo thứ tự đã có từ lượt trước.

### Lượt 3 — Hàng trăm

Chữ số hàng trăm tương ứng:

\[
8,\ 0,\ 0,\ 0,\ 0,\ 1,\ 0,\ 0.
\]

Sau lượt cuối:

\[
\boxed{
2,\ 24,\ 45,\ 66,\ 75,\ 90,\ 170,\ 802.
}
\]

Dãy đã được sắp xếp tăng dần. Mỗi lượt xử lý toàn bộ \(n=8\) phần tử và mảng đếm có \(r=10\) ô.

## 7. Cơ số lớn và cơ số nhỏ

Cơ số \(r\) ảnh hưởng đồng thời đến số lượt và chi phí của một lượt.

Với khóa trong khoảng \([0,U]\):

\[
d=\left\lceil\log_r(U+1)\right\rceil.
\]

Tăng \(r\) làm số lượt \(d\) giảm. Nhưng mỗi lượt phải khởi tạo và xử lý mảng đếm có \(r\) phần tử, nên chi phí \(\Theta(n+r)\) tăng theo \(r\).

### Cơ số nhỏ

Ưu điểm:

- Mảng đếm nhỏ.
- Ít bộ nhớ cho bộ đếm.
- Chi phí khởi tạo mỗi lượt thấp.

Nhược điểm:

- Cần nhiều lượt hơn.
- Phải quét toàn bộ dữ liệu nhiều lần.
- Có thể tăng chi phí đọc và ghi dữ liệu.

### Cơ số lớn

Ưu điểm:

- Ít lượt hơn.
- Mỗi lượt xử lý nhiều bit hoặc nhiều chữ số hơn.
- Có thể giảm số lần quét dữ liệu.

Nhược điểm:

- Mảng đếm lớn hơn.
- Khởi tạo và quét bộ đếm tốn thời gian.
- Bộ nhớ phụ tăng.
- Có thể gây áp lực lên cache nếu bộ đếm quá lớn.

### Ví dụ với khóa 32 bit

Giả sử khóa có \(B=32\) bit.

- Mỗi lượt xử lý \(b=4\) bit: \(r=16\), \(d=8\).
- Mỗi lượt xử lý \(b=8\) bit: \(r=256\), \(d=4\).
- Mỗi lượt xử lý \(b=16\) bit: \(r=65536\), \(d=2\).

Số lượt giảm khi nhóm bit rộng hơn, nhưng mảng đếm tăng từ \(16\) lên \(256\), rồi \(65536\) ô. Cơ số tốt phụ thuộc kích thước dữ liệu, bộ nhớ khả dụng, chi phí truy cập và cách triển khai.

## 8. Chọn số bit mỗi lượt

Với khóa có \(B\) bit và mỗi lượt xử lý \(b\) bit:

\[
r=2^b,\qquad
d=\left\lceil\frac{B}{b}\right\rceil.
\]

Thời gian xấp xỉ:

\[
T(n,B,b)
=
\Theta\left(
\left\lceil\frac{B}{b}\right\rceil
(n+2^b)
\right).
\]

Bộ nhớ phụ:

\[
S(n,b)=\Theta(n+2^b).
\]

Nếu \(b\) quá nhỏ, số lượt nhiều. Nếu \(b\) quá lớn, bộ đếm lớn và có thể không còn nằm trong cache. Trong thực tế, người triển khai thường chọn \(b\) để cân bằng số lượt, kích thước bộ đếm và đặc tính phần cứng.

Không có một giá trị \(b\) tối ưu cho mọi \(n\), mọi độ dài khóa và mọi máy tính. Cần phân tích mô hình trước, sau đó đo thực nghiệm với dữ liệu đại diện.

### Khi \(r\) phụ thuộc \(n\)

Nếu chọn \(r=\Theta(n)\), chi phí một lượt là \(\Theta(n)\), nhưng số lượt có thể giảm xuống:

\[
d=\Theta\left(\frac{\log U}{\log n}\right).
\]

Khi đó, thời gian có thể là:

\[
T(n)=
\Theta\left(
n\frac{\log U}{\log n}
\right)
\]

trong mô hình phù hợp. Tuy nhiên, bộ đếm cần \(\Theta(n)\) ô và có thể làm tăng đáng kể bộ nhớ. Việc tăng cơ số không miễn phí.

## 9. Radix sort cho khóa nhị phân

Với khóa nhị phân, mỗi bit là một chữ số trong cơ số \(2\). Nếu khóa có \(B\) bit:

\[
r=2,\qquad d=B.
\]

Mỗi lượt phân loại theo một bit có thể dùng một bộ đếm nhỏ hoặc phân hoạch ổn định thành hai nhóm. Thời gian tổng quát:

\[
T(n,B)=\Theta(Bn)
\]

nếu mỗi lượt xử lý \(n\) phần tử và chi phí bộ đếm là hằng số.

Nếu thay vì một bit, ta xử lý \(b\) bit mỗi lượt, cơ số là \(2^b\), số lượt giảm còn \(\lceil B/b\rceil\). Đây là cách radix sort thường được triển khai cho số nguyên máy.

### Khóa có độ dài cố định

Nếu mọi khóa có cùng \(B\) bit, các lượt có thể dùng cùng một mặt nạ và phép dịch. Mỗi phần tử có chi phí trích chữ số hằng số trong mô hình số nguyên máy.

### Khóa có độ dài thay đổi

Nếu số nguyên có độ dài bit khác nhau, có thể:

- Chuẩn hóa về độ dài lớn nhất bằng cách thêm các bit \(0\) ở phía trước.
- Dùng số lượt theo độ dài khóa lớn nhất.
- Dùng MSD để xử lý các tiền tố và dừng sớm ở nhóm đã phân biệt.

Nếu chuẩn hóa, cần tính chi phí tạo biểu diễn hoặc xử lý khóa có độ dài thay đổi.

## 10. Radix sort cho chuỗi và khóa có độ dài biến đổi

Với chuỗi trên bảng chữ cái có \(\sigma\) ký hiệu, mỗi ký tự có thể được xem là một chữ số trong cơ số \(\sigma\).

Nếu mọi chuỗi có cùng độ dài \(L\), LSD xử lý từ ký tự cuối về ký tự đầu. Mỗi lượt dùng counting sort ổn định theo ký tự hiện tại.

Số lượt:

\[
d=L.
\]

Thời gian:

\[
T(n,L,\sigma)=\Theta(L(n+\sigma)).
\]

Bộ nhớ phụ:

\[
S(n,\sigma)=\Theta(n+\sigma).
\]

### Chuỗi có độ dài khác nhau

Để LSD xử lý đúng thứ tự từ điển, cần xác định cách biểu diễn phần ký tự bị thiếu. Một cách là đệm bên trái bằng ký hiệu đặc biệt nhỏ hơn mọi ký tự hợp lệ, rồi xử lý từ phải sang trái.

Ví dụ, nếu ký hiệu kết thúc nhỏ hơn mọi chữ cái, chuỗi ngắn hơn sẽ đứng trước chuỗi dài hơn khi chuỗi ngắn là tiền tố của chuỗi dài.

Nếu độ dài lớn nhất là \(L_{\max}\), cách đệm và xử lý đầy đủ có thể cần:

\[
O(L_{\max}(n+\sigma))
\]

thời gian.

### MSD cho chuỗi

MSD xử lý ký tự đầu tiên trước, chia chuỗi thành các nhóm theo ký tự đó, rồi tiếp tục trong từng nhóm. Thuật toán có thể dừng khi một nhóm chỉ còn một khóa hoặc tất cả khóa trong nhóm đã hết ký tự.

MSD có thể tiết kiệm công việc trên dữ liệu có tiền tố phân biệt sớm, nhưng chi phí phụ thuộc phân bố độ dài và tiền tố. Không nên áp dụng nguyên xi công thức LSD cho mọi cách cài đặt MSD.

## 11. Sắp xếp bản ghi theo khóa

Radix sort không chỉ sắp xếp số nguyên. Mỗi phần tử có thể là một bản ghi chứa nhiều trường, trong đó một trường là khóa cần sắp xếp.

Ví dụ, bản ghi nhân viên có:

- Mã nhân viên.
- Họ tên.
- Ngày vào làm.
- Mức lương.

Ta có thể sắp xếp theo mã nhân viên bằng cách áp dụng radix sort lên các chữ số của trường mã, đồng thời di chuyển toàn bộ bản ghi hoặc chỉ di chuyển chỉ số/tham chiếu đến bản ghi.

Nếu mỗi bản ghi có kích thước \(R\) byte và phải sao chép toàn bộ bản ghi trong mỗi lượt, chi phí di chuyển dữ liệu có thể là:

\[
\Theta(dnR).
\]

Nếu chỉ di chuyển tham chiếu hoặc chỉ số có kích thước từ máy, phần di chuyển có thể giảm xuống \(\Theta(dn)\), nhưng cần thêm bước truy cập bản ghi gốc.

Khi khóa trùng nhau, tính ổn định giúp giữ nguyên thứ tự tương đối của các bản ghi có cùng khóa. Điều này quan trọng khi một phép sắp xếp trước đó đã thiết lập thứ tự theo tiêu chí phụ.

## 12. Số nguyên có dấu và thứ tự khóa

Radix sort thường được mô tả trước hết cho số nguyên không âm. Với số nguyên có dấu, cần ánh xạ biểu diễn sao cho thứ tự từ điển của các chữ số tương ứng với thứ tự số học.

Với số nguyên có dấu biểu diễn theo bù hai và độ rộng cố định, một cách thường dùng là đảo bit dấu trong biểu diễn khóa trước khi radix sort. Phép biến đổi này đưa các số âm về nửa dưới và số không âm về nửa trên theo thứ tự không dấu, đồng thời giữ thứ tự bên trong mỗi nhóm.

Một cách khác là tách số âm và không âm:

1. Phân loại hai nhóm.
2. Sắp xếp nhóm không âm theo thứ tự tăng.
3. Sắp xếp độ lớn các số âm theo thứ tự giảm.
4. Ghép nhóm âm trước nhóm không âm.

Nếu dùng cách tách nhóm, cần chú ý trường hợp giá trị nhỏ nhất của kiểu số có độ lớn tuyệt đối không biểu diễn được trong cùng kiểu có dấu. Có thể dùng kiểu rộng hơn hoặc phép biến đổi bit an toàn.

Không được bỏ qua dấu nếu khóa có cả số âm, vì radix sort theo các chữ số không dấu có thể cho kết quả sai theo thứ tự số học.

## 13. LSD và MSD: lựa chọn theo cấu trúc khóa

| Đặc điểm | LSD | MSD |
|---|---|---|
| Hướng xử lý | Từ chữ số ít quan trọng đến quan trọng | Từ chữ số quan trọng đến ít quan trọng |
| Cơ chế phổ biến | Lặp qua mọi vị trí, mỗi lượt ổn định | Chia thành nhóm theo chữ số rồi xử lý nhóm |
| Điều kiện quan trọng | Mỗi lượt phải ổn định | Cần xử lý đúng các nhóm và tiền tố |
| Độ dài khóa cố định | Phù hợp, số lượt thường xác định trước | Phù hợp |
| Độ dài khóa biến đổi | Cần đệm hoặc quy tắc ký hiệu kết thúc | Có thể dừng sớm khi nhóm đã phân biệt |
| Cấu trúc thực thi | Thường lặp, dễ phân tích theo \(d\) lượt | Thường đệ quy hoặc dùng hàng đợi nhóm |

LSD thuận tiện khi khóa có độ dài cố định và có thể trích chữ số theo vị trí. MSD hữu ích khi khóa có độ dài biến đổi hoặc có nhiều tiền tố khác nhau.

Với MSD, thời gian còn phụ thuộc số nhóm thực sự được tạo, kích thước các nhóm và chi phí khởi tạo bucket. Hãy phân tích theo cấu trúc khóa cụ thể thay vì gán một công thức duy nhất cho mọi biến thể.

## 14. So sánh với sắp xếp dựa trên so sánh

Các thuật toán như merge sort, heap sort và quicksort dựa trên phép so sánh giữa các khóa. Trong mô hình so sánh, có cận dưới \(\Omega(n\log n)\) cho sắp xếp tổng quát các khóa phân biệt.

Radix sort không mâu thuẫn với cận dưới đó vì nó khai thác biểu diễn khóa. Thuật toán không chỉ hỏi khóa nào nhỏ hơn khóa nào; nó đọc từng chữ số hoặc nhóm bit và phân loại theo miền giá trị hữu hạn.

| Thuật toán | Mô hình chính | Thời gian điển hình |
|---|---|---:|
| Merge sort | So sánh | \(\Theta(n\log n)\) |
| Heap sort | So sánh | \(\Theta(n\log n)\) |
| Quicksort | So sánh | Trung bình \(\Theta(n\log n)\), xấu nhất \(\Theta(n^2)\) |
| LSD radix sort | Phân loại theo chữ số | \(\Theta(d(n+r))\) |

Radix sort có lợi khi:

- Khóa có biểu diễn hữu hạn hoặc độ dài vừa phải.
- Có thể trích chữ số với chi phí thấp.
- Cơ số không quá lớn so với dữ liệu.
- Có đủ bộ nhớ phụ cho các lượt phân loại ổn định.

Sắp xếp dựa trên so sánh có thể phù hợp hơn khi khóa là đối tượng phức tạp, thứ tự được định nghĩa bởi hàm so sánh đắt hoặc độ dài biểu diễn lớn và không thuận tiện để phân loại theo chữ số.

## 15. Phân tích chi phí bộ nhớ chi tiết

Một lượt LSD radix sort dùng counting sort thường cần:

- Mảng đầu vào dài \(n\).
- Mảng đầu ra dài \(n\).
- Mảng đếm dài \(r\).
- Một số biến điều khiển có kích thước hằng số.

Nếu đầu vào và đầu ra được cấp phát riêng, bộ nhớ phụ là:

\[
S(n,r)=\Theta(n+r).
\]

Nếu dùng mảng đầu vào và đầu ra luân phiên qua các lượt, có thể tránh tạo mảng mới ở mỗi lượt. Tuy nhiên, vẫn cần vùng chứa kết quả có kích thước \(n\).

Nếu phần tử là bản ghi lớn, bộ nhớ mảng đầu ra có thể là \(\Theta(nR)\) byte. Nếu mảng chỉ chứa tham chiếu, phần nội dung bản ghi được giữ ở vùng khác và cần tính riêng.

Mảng đếm có \(r\) phần tử. Khi \(r\) tăng rất lớn, nó có thể trở thành phần chi phối bộ nhớ, ngay cả khi \(n\) không lớn.

### Bộ nhớ và cache

Mảng đếm nhỏ có thể nằm trong cache, giúp truy cập nhanh. Khi \(r\) lớn, bộ đếm có thể vượt cache và các lần cập nhật ngẫu nhiên gây nhiều lần truy cập bộ nhớ chậm. Đây là một lý do thực tế để không chọn cơ số lớn chỉ nhằm giảm số lượt.

Phân tích tiệm cận mô tả số thao tác và dung lượng; đo thực nghiệm giúp đánh giá ảnh hưởng của cache, allocator và băng thông bộ nhớ.

## 16. Cách tính độ phức tạp từ độ dài khóa

Một cách trình bày rõ ràng là giữ các tham số \(n,d,r\) trong biểu thức:

\[
T(n,d,r)=\Theta(d(n+r)).
\]

Sau đó thay \(d\) theo dạng khóa.

### Số nguyên không âm trong \([0,U]\)

\[
d=\left\lceil\log_r(U+1)\right\rceil.
\]

Suy ra:

\[
T(n,U,r)
=
\Theta\left(
(n+r)\left\lceil\log_r(U+1)\right\rceil
\right).
\]

### Khóa \(B\) bit, mỗi lượt xử lý \(b\) bit

\[
r=2^b,\qquad
d=\left\lceil\frac{B}{b}\right\rceil.
\]

Do đó:

\[
T(n,B,b)
=
\Theta\left(
(n+2^b)\left\lceil\frac{B}{b}\right\rceil
\right).
\]

### Chuỗi dài \(L\) trên bảng chữ cái \(\sigma\)

\[
r=\sigma,\qquad d=L.
\]

Vì vậy:

\[
T(n,L,\sigma)=\Theta(L(n+\sigma)).
\]

Các công thức trên giả định mỗi lượt trích chữ số và di chuyển phần tử có chi phí hằng số. Nếu khóa hoặc bản ghi có kích thước lớn, cần thêm chi phí đọc, ghi hoặc sao chép tương ứng.

## 17. Những điều kiện cài đặt ảnh hưởng kết quả

### Trích chữ số

Với số nguyên máy, chữ số ở vị trí \(k\) có thể được trích bằng phép chia, lấy dư hoặc dịch bit và mặt nạ. Trong mô hình RAM, các thao tác này thường được xem là \(\Theta(1)\).

Với số nguyên lớn, phép trích một nhóm bit có thể phụ thuộc số từ cần truy cập và cách lưu số. Không nên mặc định chi phí hằng số khi độ dài khóa không cố định.

### Tái sử dụng bộ đếm

Mảng đếm phải được đặt lại trước mỗi lượt. Chi phí đặt lại \(r\) ô là \(\Theta(r)\), đã nằm trong cận \(\Theta(n+r)\).

Nếu chỉ đặt lại những ô từng được dùng, có thể giảm công việc thực tế trong trường hợp số chữ số xuất hiện ít, nhưng cần lưu danh sách các bucket đã dùng và phân tích chi phí quản lý.

### Tính ổn định

Counting sort ổn định thường duyệt đầu vào từ phải sang trái khi dùng vị trí kết thúc tích lũy. Nếu thay đổi thứ tự duyệt, cần kiểm tra lại tính ổn định.

### Tràn số và kiểu dữ liệu

Khi tính lũy thừa của cơ số, mặt nạ bit hoặc vị trí chữ số, cần tránh tràn số. Với khóa có độ rộng cố định, hãy xác định chính xác số bit và cách xử lý chữ số cuối cùng nếu \(B\) không chia hết cho \(b\).

### Dữ liệu trùng khóa

Radix sort vẫn sắp xếp đúng khi có khóa trùng nhau. Tính ổn định còn giúp giữ thứ tự ban đầu giữa các bản ghi cùng khóa.

## 18. Quy trình phân tích radix sort

Khi đánh giá radix sort cho một bài toán, hãy làm theo các bước:

1. **Xác định khóa:** khóa là số nguyên, chuỗi hay trường của một bản ghi?
2. **Xác định miền giá trị:** với số nguyên, tìm \(U\) hoặc độ rộng bit \(B\); với chuỗi, tìm bảng chữ cái và độ dài tối đa.
3. **Chọn cơ số:** xác định \(r\), hoặc số bit \(b\) mỗi lượt.
4. **Tính số lượt:** dùng \(d=\lceil\log_r(U+1)\rceil\), \(d=\lceil B/b\rceil\) hoặc độ dài chuỗi.
5. **Chọn biến thể:** LSD hay MSD; nếu dùng LSD, bảo đảm phép phân loại từng lượt ổn định.
6. **Tính chi phí một lượt:** thường là \(\Theta(n+r)\) với counting sort ổn định.
7. **Nhân với số lượt:** suy ra \(\Theta(d(n+r))\).
8. **Tính bộ nhớ:** tính mảng đầu ra, bộ đếm và cách lưu bản ghi.
9. **Kiểm tra kiểu khóa:** xử lý số âm, độ dài biến đổi, ký tự kết thúc và tràn số.
10. **Nêu mô hình:** xác định giả thiết về chi phí trích chữ số, di chuyển dữ liệu và truy cập bộ nhớ.

### Mẫu báo cáo

“Có \(n\) khóa số nguyên không âm, mỗi khóa nằm trong đoạn \([0,U]\). Chọn radix \(r\), mỗi lượt dùng counting sort ổn định với thời gian \(\Theta(n+r)\). Số lượt là \(d=\lceil\log_r(U+1)\rceil\). Do đó thời gian là \(\Theta((n+r)\lceil\log_r(U+1)\rceil)\), bộ nhớ phụ là \(\Theta(n+r)\). Kết luận giả định phép trích chữ số và di chuyển một phần tử có chi phí hằng số.”

## 19. Những lỗi thường gặp

**Chỉ ghi radix sort là \(O(n)\).** Kết luận này bỏ qua số lượt và cơ số. Phải giữ \(d\) và \(r\) trong công thức trước khi thay giả thiết.

**Nhầm cơ số với số lượt.** Cơ số \(r\) là số giá trị mỗi chữ số có thể nhận; số lượt \(d\) là số chữ số cần xử lý. Tăng cơ số thường giảm số lượt nhưng tăng chi phí mỗi lượt.

**Dùng counting sort không ổn định trong LSD.** Việc đó có thể phá thứ tự của các chữ số đã xử lý. Từng lượt LSD phải giữ thứ tự tương đối của phần tử có cùng chữ số hiện tại.

**Quên chi phí khởi tạo bộ đếm.** Mảng đếm có \(r\) ô, nên một lượt tốn \(\Theta(n+r)\), không chỉ \(\Theta(n)\).

**Bỏ qua độ dài khóa.** Khóa \(B\) bit với mỗi lượt xử lý \(b\) bit cần \(\lceil B/b\rceil\) lượt. Nếu \(B\) tăng theo \(n\), thời gian không còn tuyến tính chỉ theo \(n\).

**Chọn cơ số quá lớn.** Số lượt giảm nhưng bộ đếm có thể chiếm nhiều bộ nhớ và gây truy cập cache kém hiệu quả.

**Xử lý số âm như số không dấu.** Thứ tự biểu diễn không dấu của số bù hai không trùng thứ tự số học có dấu. Cần biến đổi khóa hoặc tách nhóm.

**Không quy định ký hiệu đệm cho chuỗi biến độ dài.** Khi dùng LSD, cách xử lý vị trí thiếu phải bảo toàn thứ tự từ điển, đặc biệt khi một chuỗi là tiền tố của chuỗi khác.

**Chỉ di chuyển khóa mà bỏ quên bản ghi.** Nếu sắp xếp bản ghi theo một trường, phải di chuyển bản ghi hoặc tham chiếu tương ứng để giữ dữ liệu gắn với khóa.

**Nhầm cận dưới sắp xếp so sánh với radix sort.** Cận \(\Omega(n\log n)\) áp dụng cho mô hình chỉ so sánh khóa. Radix sort khai thác biểu diễn chữ số hoặc bit, nên dùng một mô hình tính toán khác.

## 20. Bài tập tự kiểm tra

### Bài 1 — Tính số lượt

Có các số nguyên không âm trong đoạn \([0,9999]\). Dùng radix sort cơ số \(10\). Cần bao nhiêu lượt?

**Đáp án:** \(d=\lceil\log_{10}(10000)\rceil=4\) lượt.

### Bài 2 — Độ phức tạp tổng quát

Một lượt counting sort ổn định tốn \(\Theta(n+r)\). Radix sort cần \(d\) lượt. Hãy viết thời gian và bộ nhớ phụ.

**Đáp án:** Thời gian \(\Theta(d(n+r))\), bộ nhớ phụ \(\Theta(n+r)\).

### Bài 3 — Nhóm bit

Khóa có \(64\) bit. Mỗi lượt xử lý \(8\) bit. Hãy xác định cơ số và số lượt.

**Đáp án:** \(r=2^8=256\), \(d=64/8=8\) lượt.

### Bài 4 — Ổn định

Vì sao LSD radix sort cần dùng counting sort ổn định ở từng lượt?

**Đáp án:** Để giữ thứ tự đã được thiết lập bởi các chữ số ít quan trọng hơn. Nhờ đó, sau mỗi lượt, dãy được sắp xếp theo thêm một chữ số mà không phá kết quả trước.

### Bài 5 — Chọn cơ số

Với khóa \(32\) bit, so sánh hai lựa chọn: xử lý \(4\) bit mỗi lượt và \(8\) bit mỗi lượt. Nêu đánh đổi chính.

**Đáp án:** \(4\) bit cho \(r=16,d=8\); \(8\) bit cho \(r=256,d=4\). Lựa chọn thứ hai giảm số lượt nhưng cần bộ đếm lớn hơn.

### Bài 6 — Chuỗi

Có \(n\) chuỗi cùng độ dài \(L\), trên bảng chữ cái gồm \(\sigma\) ký hiệu. Dùng LSD theo từng ký tự. Hãy xác định thời gian.

**Đáp án:** Mỗi lượt tốn \(\Theta(n+\sigma)\), có \(L\) lượt, nên thời gian \(\Theta(L(n+\sigma))\).

### Bài 7 — Độ dài khóa tăng

Một thuật toán radix sort xử lý một bit mỗi lượt. Khóa có \(B=\Theta(\log n)\) bit. Với \(r=2\), thời gian là bao nhiêu?

**Đáp án:** Có \(\Theta(\log n)\) lượt, mỗi lượt \(\Theta(n)\), nên thời gian \(\Theta(n\log n)\).

### Bài 8 — Khóa có dấu

Vì sao radix sort theo biểu diễn không dấu trực tiếp có thể sắp xếp sai số nguyên có dấu? Nêu một cách xử lý.

**Đáp án:** Thứ tự không dấu của biểu diễn bù hai đặt các số âm sau nhóm số không âm. Có thể đảo bit dấu trước khi radix sort hoặc tách hai nhóm âm và không âm rồi ghép theo đúng thứ tự.

### Bài 9 — Tính đúng đắn LSD

Phát biểu bất biến sau \(k\) lượt LSD và giải thích bước quy nạp.

**Đáp án:** Sau \(k\) lượt, dãy được sắp xếp theo \(k\) chữ số ít quan trọng nhất. Lượt tiếp theo phân loại ổn định theo chữ số kế tiếp, nên giữ thứ tự của \(k\) chữ số trước và tạo thứ tự đúng theo \(k+1\) chữ số.

### Bài 10 — So sánh mô hình

Vì sao radix sort không vi phạm cận dưới \(\Omega(n\log n)\) của sắp xếp dựa trên so sánh?

**Đáp án:** Radix sort khai thác biểu diễn khóa theo chữ số hoặc bit, không giới hạn ở phép so sánh cặp khóa. Cận dưới so sánh không áp dụng trực tiếp cho mô hình này.

## 21. Tiêu chí hoàn thành bài học

Bạn đã nắm được radix sort theo số lượt, cơ số và độ dài khóa khi có thể:

- Mô tả radix sort bằng các lượt phân loại theo chữ số.
- Phân biệt LSD và MSD.
- Xác định \(n\), \(r\) và \(d\) trong một bài toán cụ thể.
- Tính số lượt cho khóa số nguyên trong đoạn \([0,U]\).
- Tính số lượt cho khóa \(B\) bit khi mỗi lượt xử lý \(b\) bit.
- Giải thích vì sao counting sort ổn định là cần thiết cho LSD.
- Chứng minh bất biến sắp xếp sau từng lượt.
- Suy ra thời gian \(\Theta(d(n+r))\) và bộ nhớ \(\Theta(n+r)\).
- Phân tích đánh đổi khi tăng hoặc giảm cơ số.
- Áp dụng cho số nguyên, chuỗi và bản ghi có khóa.
- Xử lý khóa âm, độ dài biến đổi và giả thiết về biểu diễn.
- Phân biệt radix sort với sắp xếp dựa trên so sánh và cận dưới tương ứng.

Radix sort khai thác cấu trúc biểu diễn của khóa để sắp xếp qua nhiều lượt phân loại. Số lượt phụ thuộc độ dài khóa và cơ số; chi phí mỗi lượt phụ thuộc số phần tử và số giá trị chữ số có thể xuất hiện. Khi giữ rõ ba tham số \(n\), \(d\), \(r\), đồng thời bảo đảm tính ổn định của từng lượt LSD, ta có thể đánh giá đúng thời gian, bộ nhớ và điều kiện để radix sort có lợi so với các thuật toán sắp xếp dựa trên so sánh.
