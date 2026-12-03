# Chi phí tìm kiếm theo trang trong cây B và B+

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian tìm kiếm không chỉ phụ thuộc số phép so sánh. Một lần đọc trang từ SSD hoặc đĩa có thể đắt hơn nhiều phép so sánh trong RAM. Vì vậy, cần phân tích số lần truy cập trang (*page I/O*) mà thuật toán thực hiện.

Cây B (*B-tree*) và cây B+ (*B+ tree*) được thiết kế cho mô hình này. Mỗi nút chứa nhiều khóa và có nhiều nhánh, nhờ đó chiều cao cây nhỏ hơn cây nhị phân. Chi phí tìm kiếm theo trang chủ yếu phụ thuộc số mức phải đi qua, số khóa có thể đặt trong một trang và cách bố trí các trang lá.

## 1. Mô hình bộ nhớ ngoài

Trong mô hình bộ nhớ ngoài (*external-memory model*), dữ liệu nằm trên thiết bị lưu trữ và được truyền vào RAM theo từng khối hoặc trang. Ta dùng:

- \(N\): số bản ghi hoặc khóa cần chỉ mục.
- \(P\): kích thước một trang tính theo byte.
- \(s\): số byte cần cho một khóa cùng thông tin con trỏ hoặc bản ghi liên quan.
- \(B\): số mục có thể lưu trong một trang, xấp xỉ \(P/s\).
- \(M\): dung lượng RAM tính theo số mục hoặc số trang có thể giữ.

Để đơn giản, giả sử:

\[
B=\Theta(P/s).
\]

Một lần chuyển một trang giữa thiết bị lưu trữ và RAM được tính là một đơn vị I/O. Phân tích này đếm số trang phải đọc hoặc ghi; nó không đếm từng phép so sánh CPU bên trong trang.

Trong bộ nhớ trong, tìm kiếm nhị phân trên \(N\) khóa đã sắp xếp cần \(O(\log N)\) phép so sánh. Nhưng nếu mỗi phép so sánh làm phát sinh một lần đọc trang riêng, số I/O có thể lớn. Cây B gom nhiều khóa vào cùng một trang để tận dụng mỗi lần đọc trang.

## 2. Cấu trúc của cây B

Cây B là cây tìm kiếm cân bằng nhiều nhánh. Mỗi nút trong lưu nhiều khóa đã sắp xếp và các con trỏ đến cây con. Với tham số nhánh tối đa \(F\):

- Một nút có nhiều nhất \(F\) con và \(F-1\) khóa.
- Một nút không phải gốc có số con tối thiểu xấp xỉ \(F/2\).
- Các lá nằm trên cùng một mức.
- Gốc có quy tắc riêng khi cây chỉ có một hoặc một vài khóa.

Trong cài đặt thực tế, \(F\) được chọn sao cho một nút vừa trong một trang:

\[
F=\Theta(B).
\]

Một nút có thể được đọc bằng một lần page I/O. Sau khi đọc, thuật toán tìm khóa trong mảng khóa của nút rồi chọn con tương ứng.

### Bất biến tìm kiếm

Giả sử một nút có các khóa:

\[
k_1<k_2<\cdots<k_r.
\]

Các con được sắp theo những khoảng khóa:

\[
(-\infty,k_1),\ (k_1,k_2),\ldots,(k_r,+\infty).
\]

Khi tìm khóa \(x\), thuật toán xác định khoảng chứa \(x\) rồi đi theo con tương ứng. Nếu \(x\) bằng một khóa trong nút, tìm kiếm kết thúc tại nút đó. Nếu đến lá mà không thấy khóa, khóa không có trong cây.

## 3. Chiều cao cây B

Gọi \(h\) là số mức từ gốc đến lá. Vì mỗi nút có tối đa \(F\) con, số nút ở mức \(i\) không vượt quá \(F^i\). Do đó, số lá tối đa tăng theo \(F^h\), và chiều cao cần ít nhất bậc:

\[
h=\Omega(\log_F N)
\]

để chứa \(N\) khóa.

Ở chiều ngược lại, mỗi nút trong (trừ gốc) có ít nhất xấp xỉ \(F/2\) con. Số nút tăng ít nhất theo cấp số nhân với cơ số \(F/2\), nên:

\[
h=O(\log_{F/2}N).
\]

Với \(F\) lớn và cố định theo cấu hình trang, \(\log_{F/2}N\) và \(\log_FN\) chỉ khác nhau bởi hằng số. Vì vậy:

\[
\boxed{h=\Theta(\log_F N)=\Theta(\log_B N).}
\]

Đây là lợi thế chính của cây B so với cây nhị phân: một trang chứa nhiều khóa và có thể dẫn đến nhiều cây con, làm giảm số trang phải đi qua.

## 4. Chi phí tìm kiếm một khóa trong cây B

Tìm kiếm bắt đầu ở gốc và đi xuống một nhánh duy nhất. Ở mỗi mức:

1. Đọc trang chứa nút hiện tại nếu trang chưa có trong RAM hoặc cache.
2. Tìm vị trí khóa hoặc khoảng khóa trong nút.
3. Nếu chưa tìm thấy và nút chưa phải lá, chọn con tiếp theo.
4. Dừng khi tìm thấy khóa hoặc đến lá.

Mỗi mức cần tối đa một lần đọc trang. Vì chiều cao là \(\Theta(\log_B N)\), số page I/O trong trường hợp xấu nhất là:

\[
\boxed{Q_{\mathrm{B-tree}}(N)=O(\log_B N).}
\]

Nếu tính cả việc đọc gốc và lá, số trang đọc thường xấp xỉ \(h+1\). Nếu gốc luôn nằm trong RAM, có thể giảm một lần I/O; bậc tiệm cận không đổi.

### Chi phí so sánh bên trong một trang

Một trang có tối đa \(F-1=\Theta(B)\) khóa. Có thể tìm khoảng khóa bằng:

- Tìm kiếm nhị phân: \(O(\log B)\) phép so sánh CPU.
- Quét tuyến tính: \(O(B)\) phép so sánh CPU.

Tìm kiếm nhị phân thường giảm số phép so sánh, còn quét tuyến tính có thể tận dụng bố trí liên tiếp và chi phí nhánh thấp trên một số phần cứng. Dù chọn cách nào, nếu toàn bộ khóa đã nằm trong trang vừa đọc, số page I/O của mức đó vẫn là một.

Vì vậy, nên phân biệt:

\[
\text{số page I/O}\quad\text{và}\quad\text{số phép so sánh CPU}.
\]

Hai đại lượng này đo hai loại chi phí khác nhau.

## 5. Cấu trúc của cây B+

Cây B+ có cấu trúc gần cây B nhưng tổ chức dữ liệu khác:

- Nút trong chủ yếu lưu khóa phân cách và con trỏ đến nút con.
- Các bản ghi hoặc con trỏ đến bản ghi được lưu ở các nút lá.
- Tất cả lá nằm cùng độ sâu.
- Các lá thường được nối với nhau theo thứ tự khóa.

Do nút trong chỉ lưu khóa phân cách và con trỏ, chúng có thể chứa nhiều nhánh. Các trang lá được đóng gói dày đặc để lưu dữ liệu.

Có thể hình dung:

~~~text
                 [ 20 | 40 ]
                /     |     \
        [5, 10, 15] [20,30] [40,50,60]
             <------ liên kết lá ------>
~~~

Trong ví dụ, nút gốc chỉ định khoảng khóa cần đi xuống. Các khóa dữ liệu nằm ở lá; sau khi tìm thấy vị trí bắt đầu, liên kết lá cho phép tiếp tục đọc các khóa kế tiếp theo thứ tự.

## 6. Chi phí tìm kiếm một khóa trong cây B+

Tìm kiếm một khóa cụ thể trong cây B+ đi qua các nút trong để chọn nhánh, rồi đọc trang lá chứa khóa hoặc khoảng khóa cần tìm.

Nếu \(F\) là số nhánh tối đa của nút trong và \(L\) là số bản ghi tối đa trong một trang lá, số trang lá là xấp xỉ:

\[
N_{\mathrm{leaf}}=\Theta(N/L).
\]

Chiều cao cây có bậc:

\[
h=\Theta(\log_F(N/L)).
\]

Với \(F,L=\Theta(B)\), ta có thể viết gọn:

\[
h=\Theta(\log_B N).
\]

Do đó, tìm một khóa trong cây B+ cần:

\[
\boxed{Q_{\mathrm{B+}}(N)=O(\log_B N)}
\]

page I/O trong trường hợp xấu nhất, cộng tối đa một lần đọc trang lá. Nếu gốc hoặc các nút trong phía trên thường xuyên được cache, số I/O thực tế có thể thấp hơn.

Khác biệt quan trọng là cây B có thể kết thúc khi gặp khóa trong một nút trong; cây B+ thường tiếp tục đến lá để tìm bản ghi. Cả hai vẫn có cùng bậc số trang đọc vì chiều cao cây có bậc \(\Theta(\log_B N)\).

## 7. Tìm kiếm theo khoảng trong cây B+

Một truy vấn khoảng yêu cầu lấy tất cả bản ghi có khóa trong đoạn:

\[
[l,r].
\]

Cây B+ xử lý truy vấn này theo hai giai đoạn:

1. Tìm lá chứa khóa đầu tiên không nhỏ hơn \(l\).
2. Đọc liên tiếp các lá kế tiếp qua con trỏ liên kết cho đến khi khóa vượt quá \(r\).

Gọi \(K\) là số bản ghi kết quả và \(L\) là số bản ghi trung bình trên một trang lá. Sau khi tìm trang bắt đầu, cần đọc khoảng \(K/L\) trang để lấy kết quả. Cận I/O:

\[
\boxed{
Q_{\mathrm{range}}(N,K)
=O\left(\log_B N+\frac{K}{L}\right).
}
\]

Nếu \(L=\Theta(B)\), có thể viết:

\[
Q_{\mathrm{range}}(N,K)
=O\left(\log_B N+\frac{K}{B}\right).
\]

Số hạng đầu là chi phí định vị điểm bắt đầu; số hạng sau là chi phí đọc các trang chứa kết quả. Khi \(K\) lớn, phần quét tuần tự thường chiếm ưu thế.

### Ví dụ

Giả sử mỗi trang lá chứa tối đa \(L=128\) bản ghi. Truy vấn trả về \(K=1.000\) bản ghi thì số trang lá cần đọc thêm xấp xỉ:

\[
\left\lceil\frac{1.000}{128}\right\rceil=8.
\]

Tổng I/O gồm chi phí đi từ gốc đến lá đầu tiên và khoảng 8 trang lá tiếp theo. Nếu các lá được nối theo thứ tự, không cần quay lại gốc cho từng bản ghi.

## 8. Vì sao liên kết lá tạo tính cục bộ?

Sau khi tìm được trang lá đầu tiên, các bản ghi kế tiếp theo thứ tự khóa thường nằm trong các trang lá liền kề theo logic. Cây B+ nối các lá với nhau nên truy vấn khoảng có thể tiếp tục tuần tự.

Điều này tận dụng:

- **Tính cục bộ không gian:** một trang chứa nhiều khóa gần nhau.
- **Tính cục bộ tuần tự:** trang tiếp theo của truy vấn khoảng được lấy qua liên kết lá.
- **Tái sử dụng trang:** nhiều truy vấn có thể dùng lại nút gốc và các nút trong thường xuyên truy cập.

Trong hệ thống lưu trữ, đọc tuần tự nhiều trang thường hiệu quả hơn thực hiện nhiều lần tìm kiếm ngẫu nhiên, dù số byte đọc có thể tương đương.

## 9. So sánh cây B và cây B+

| Đặc điểm | Cây B | Cây B+ |
|---|---|---|
| Nơi lưu bản ghi | Có thể ở nút trong hoặc lá | Tập trung ở lá |
| Khóa trong nút trong | Khóa dữ liệu và khóa phân cách | Chủ yếu là khóa phân cách |
| Tìm kiếm điểm | Có thể kết thúc ở nút trong hoặc lá | Thường đi đến lá |
| Liệt kê theo khoảng | Cần duyệt theo thứ tự cây | Duyệt qua các lá liên kết |
| Mật độ nhánh nội bộ | Phụ thuộc kích thước khóa và bản ghi | Thường cao do nút trong chỉ chứa khóa phân cách |
| I/O tìm kiếm điểm | \(O(\log_B N)\) | \(O(\log_B N)\) |
| I/O truy vấn khoảng | Có thể duyệt nhiều nút | \(O(\log_B N+K/B)\) với lá liên kết |

Cả hai cấu trúc đều cân bằng và có chi phí tìm kiếm theo trang logarithm. Cây B+ thường thuận tiện hơn cho chỉ mục cơ sở dữ liệu vì bản ghi nằm tập trung ở lá và truy vấn khoảng có tính tuần tự rõ ràng.

## 10. Ví dụ ước lượng chiều cao và I/O

Giả sử một chỉ mục có \(N=10^9\) khóa. Một trang nội bộ chứa tối đa \(F=256\) nhánh và một trang lá chứa \(L=128\) bản ghi.

Số trang lá xấp xỉ:

\[
\frac{10^9}{128}\approx7{,}812{,}500.
\]

Với fanout 256:

\[
256^2=65{,}536,\qquad
256^3=16{,}777{,}216.
\]

Vì vậy, khoảng ba tầng phân nhánh có thể bao phủ số trang lá này, chưa tính cách đếm gốc và lá theo quy ước chiều cao. Một lần tìm kiếm điểm cần khoảng vài page I/O, thay vì phải đọc hàng triệu trang.

Ước lượng này giả định các nút có mức lấp đầy đủ theo cấu hình. Trong dữ liệu thật, mức lấp đầy, kích thước khóa, con trỏ và bản ghi quyết định fanout thực tế.

## 11. Cache và chi phí thực tế

Cận \(O(\log_B N)\) thường mô tả trường hợp tìm kiếm lạnh (*cold lookup*), khi các trang trên đường đi chưa nằm trong RAM. Trong thực tế:

- Trang gốc thường được giữ trong cache.
- Các nút gần gốc có tần suất truy cập cao và có thể được cache.
- Nhiều truy vấn liên tiếp có thể dùng chung trang.
- Bộ đệm trang và bộ nhớ đệm của hệ điều hành có thể giảm số lần đọc thiết bị.

Nếu \(c\) mức đầu đã nằm trong cache, số page I/O lạnh còn lại có thể giảm từ \(h+1\) xuống khoảng \(h-c+1\). Cận xấu nhất theo kích thước dữ liệu vẫn là logarithm, nhưng độ trễ thực tế phụ thuộc tỷ lệ cache hit và đặc điểm thiết bị lưu trữ.

Không nên lấy số phép so sánh CPU làm đại diện trực tiếp cho độ trễ tìm kiếm trên đĩa. Một truy vấn chỉ thực hiện vài chục phép so sánh vẫn có thể chậm nếu cần nhiều lần đọc trang ngẫu nhiên.

## 12. Chọn kích thước trang và fanout

Tăng số khóa mỗi trang làm fanout lớn hơn và giảm chiều cao cây:

\[
h\approx\log_F N.
\]

Nhưng trang quá lớn có thể làm tăng:

- Lượng dữ liệu phải đọc dù chỉ cần một khóa.
- Chi phí tìm kiếm trong nút.
- Bộ nhớ cache bị chiếm bởi mỗi trang.
- Chi phí ghi lại trang khi cập nhật một khóa.

Do đó, kích thước trang là một tham số thiết kế. Cần cân bằng số I/O, chi phí CPU bên trong trang, mức sử dụng cache và đặc điểm truy vấn.

Khi khóa có độ dài thay đổi hoặc bản ghi có kích thước lớn, fanout không còn cố định. Phân tích nên dùng số mục thực tế trung bình hoặc cận nhỏ nhất của số nhánh mà một trang có thể chứa.

## 13. Quy trình phân tích chi phí tìm kiếm theo trang

Khi phân tích một cây B hoặc B+, có thể làm theo các bước:

1. Xác định số khóa \(N\), kích thước trang \(P\) và kích thước khóa/con trỏ/bản ghi.
2. Tính sức chứa trang và fanout \(F\) của nút trong.
3. Tính sức chứa \(L\) của trang lá, nếu cấu trúc có lá lưu bản ghi.
4. Dùng điều kiện cân bằng để ước lượng chiều cao \(h\).
5. Đếm số trang phải đọc cho một tìm kiếm điểm.
6. Với truy vấn khoảng, cộng số trang lá cần quét theo \(K/L\).
7. Tách page I/O khỏi số phép so sánh CPU trong một trang.
8. Nêu rõ giả thiết cache, mức lấp đầy và chi phí đọc lạnh hay đọc ấm.

## 14. Những lỗi thường gặp

- **Dùng \(O(\log N)\) phép so sánh làm cận I/O:** một trang chứa nhiều khóa, nên cần phân tích theo fanout \(B\).
- **Quên rằng một nút tương ứng với một trang:** chi phí đọc trang phát sinh khi nút chưa có trong RAM hoặc cache.
- **Coi fanout luôn bằng đúng \(B\):** kích thước khóa, con trỏ và mức lấp đầy làm thay đổi số nhánh thực tế.
- **Nhầm số I/O với số phép so sánh:** tìm trong một trang có thể cần \(O(\log B)\) hoặc \(O(B)\) so sánh nhưng vẫn chỉ đọc một trang.
- **Bỏ qua trang gốc được cache:** số I/O thực tế có thể thấp hơn cận lạnh một vài trang.
- **Dùng cận tìm kiếm điểm cho truy vấn khoảng:** truy vấn khoảng còn phải đọc các trang chứa \(K\) kết quả.
- **Bỏ qua liên kết lá của cây B+:** đây là cơ chế quan trọng giúp quét tuần tự với \(O(\log_B N+K/B)\) I/O.
- **Đánh đồng cây B và cây B+:** vị trí lưu bản ghi và cách duyệt theo khoảng khác nhau.
- **Bỏ qua mức lấp đầy:** cây có nút thưa sẽ có fanout hiệu dụng nhỏ và chiều cao lớn hơn.

Cây B và B+ giảm chi phí tìm kiếm trên dữ liệu lớn bằng cách đặt nhiều khóa trong một trang và dùng fanout cao để giảm chiều cao. Tìm kiếm một khóa cần \(O(\log_B N)\) page I/O; cây B+ còn hỗ trợ quét khoảng với \(O(\log_B N+K/B)\) I/O nhờ các lá liên kết. Khi phân tích hệ thống thực tế, cần tách chi phí đọc trang, so sánh CPU, cache và mức lấp đầy để đánh giá đúng hiệu năng.
