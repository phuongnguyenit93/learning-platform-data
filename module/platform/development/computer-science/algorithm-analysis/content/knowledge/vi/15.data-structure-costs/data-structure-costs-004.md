# Bảng băm: chi phí băm khóa, hệ số tải và va chạm

Bảng băm (hash table) lưu các cặp khóa–giá trị và hỗ trợ tìm kiếm, chèn, xóa rất nhanh trong nhiều tình huống. Khi phân tích thuật toán, thao tác trên bảng băm thường được mô tả có thời gian kỳ vọng \(O(1)\). Tuy nhiên, kết luận này dựa trên những giả định cụ thể: hàm băm phân phối khóa đủ đều, hệ số tải được kiểm soát, chi phí tính mã băm của khóa không tăng theo kích thước dữ liệu, và cách xử lý va chạm hoạt động hiệu quả.

Muốn phân tích chính xác, cần tách ít nhất ba chi phí: tính mã băm từ khóa, dò vị trí hoặc chuỗi chứa khóa, và so sánh khóa để xác nhận đúng phần tử. Với khóa là chuỗi dài \(L\) ký tự, riêng việc đọc toàn bộ khóa để tính hash có thể tốn \(O(L)\). Với bảng có \(n\) phần tử và \(m\) vị trí chứa, hệ số tải \(\alpha=n/m\) ảnh hưởng đến số phần tử phải kiểm tra hoặc số lần thăm dò. Khi nhiều khóa va chạm, thao tác có thể chậm hơn đáng kể, thậm chí đạt \(O(n)\) trong trường hợp xấu nhất.

Bài học thuộc chương **Chi phí cấu trúc dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài này tập trung vào chi phí băm khóa, hệ số tải, va chạm và sự khác nhau giữa thời gian kỳ vọng, trường hợp xấu nhất và chi phí khấu hao.

## 1. Mô hình bảng băm

Một bảng băm gồm:

- **Tập khóa:** các khóa dùng để xác định phần tử, ví dụ mã người dùng, tên tệp hoặc chuỗi định danh.
- **Hàm băm** \(h(k)\): chuyển khóa \(k\) thành một giá trị số nguyên trong miền băm.
- **Phép ánh xạ vào bảng:** chuyển giá trị băm thành vị trí hợp lệ, thường bằng phép lấy dư theo dung lượng bảng \(m\).
- **Cơ chế xử lý va chạm:** xác định cách lưu nhiều khóa cùng ánh xạ đến một vị trí.

Nếu bảng có \(m\) vị trí, chỉ số ban đầu thường có dạng:

\[
i=h(k)\bmod m.
\]

Hai khóa khác nhau có thể có cùng giá trị băm hoặc cùng chỉ số bảng. Đây là **va chạm** (collision). Va chạm là điều không thể tránh khỏi khi miền khóa lớn hơn miền vị trí hữu hạn; mục tiêu của hàm băm và cơ chế xử lý va chạm là phân phối và xử lý chúng hiệu quả.

### 1.1. Các thao tác chính

- **Tìm kiếm:** xác định khóa có tồn tại hay không và lấy giá trị tương ứng.
- **Chèn:** thêm cặp khóa–giá trị mới hoặc cập nhật giá trị nếu khóa đã tồn tại, tùy đặc tả.
- **Xóa:** loại bỏ một khóa và duy trì cấu trúc để các thao tác sau vẫn tìm kiếm đúng.
- **Duyệt:** thăm tất cả phần tử đang được lưu; thường tốn \(\Theta(n)\), không phải \(O(1)\).

Một thao tác tìm kiếm trung bình nhanh không có nghĩa mọi thao tác trên bảng băm đều hằng số. Duyệt toàn bộ bảng vẫn cần thăm các phần tử; cấp phát hoặc xây lại bảng cũng có thể tốn thời gian tuyến tính.

## 2. Tách chi phí tính hash khỏi chi phí dò tìm

Một mô hình hữu ích cho thao tác tìm kiếm khóa \(k\) là:

\[
T_{\text{lookup}}(k)
=
H(k)+P(n,m)+E(k),
\]

trong đó:

- \(H(k)\): chi phí tính mã băm của khóa.
- \(P(n,m)\): chi phí tìm vị trí hoặc thăm dò các ô có thể chứa khóa.
- \(E(k)\): chi phí so sánh khóa để xác nhận phần tử.

Nếu khóa có kích thước cố định và hàm băm đọc một số từ máy cố định, \(H(k)=O(1)\). Nhưng với khóa là chuỗi dài \(L\), hàm băm thông thường phải đọc các ký tự để tạo mã băm, nên:

\[
H(k)=O(L).
\]

Do đó, kể cả khi số lần dò bảng là kỳ vọng \(O(1)\), thời gian tìm kiếm vẫn có thể là \(O(L)\) theo độ dài khóa.

### 2.1. Ví dụ: khóa chuỗi

Giả sử hệ thống lưu \(n\) địa chỉ email. Một truy vấn cần tìm địa chỉ dài \(L\) ký tự.

Quy trình có thể gồm:

1. Đọc \(L\) ký tự và tính mã băm: \(O(L)\).
2. Tính chỉ số trong bảng: \(O(1)\) với phép toán số nguyên có độ rộng cố định.
3. Kiểm tra một số khóa trong bucket hoặc các vị trí thăm dò.
4. So sánh chuỗi ứng viên với khóa truy vấn.

Nếu số ứng viên kỳ vọng là hằng số, nhưng mỗi phép so sánh chuỗi có thể tốn \(O(L)\), cận xấu nhất đơn giản cho phần so sánh là \(O(L)\) với số ứng viên hằng số. Nếu có \(\Theta(n)\) va chạm, phần so sánh có thể tốn \(O(nL)\) trong trường hợp mọi so sánh phải đọc gần hết chuỗi.

Vì vậy, câu “hash table lookup là \(O(1)\)” thường ngầm giả định khóa có kích thước cố định, chi phí hash và so sánh được xem là hằng số, và số lần dò kỳ vọng được giữ ở mức hằng số.

### 2.2. So sánh khóa có thể dừng sớm

So sánh hai chuỗi thường dừng ở ký tự khác nhau đầu tiên. Trong dữ liệu thực tế, thời gian trung bình có thể nhỏ hơn \(O(L)\), nhưng phân tích bảo đảm cần dùng cận xấu nhất nếu không có giả định về phân bố tiền tố.

Một số cách giảm chi phí:

- Chuẩn hóa khóa một lần nếu nhiều thao tác dùng cùng khóa.
- Lưu độ dài hoặc metadata để loại nhanh các khóa chắc chắn khác nhau.
- Lưu mã băm cùng phần tử để tránh so sánh đầy đủ khi hash khác nhau.
- Chỉ so sánh khóa đầy đủ khi mã băm và vị trí đều phù hợp.

Mã băm giống nhau không chứng minh hai khóa bằng nhau. Vẫn phải kiểm tra khóa gốc để bảo đảm tính đúng đắn.

## 3. Hệ số tải

Gọi:

- \(n\): số phần tử đang được lưu.
- \(m\): dung lượng bảng, tức số bucket hoặc số ô.
- \(\alpha\): hệ số tải (load factor).

Định nghĩa:

\[
\alpha=\frac{n}{m}.
\]

Hệ số tải mô tả mức độ lấp đầy trung bình của bảng. Cách diễn giải phụ thuộc cơ chế xử lý va chạm.

- Với **chaining** (danh sách liên kết hoặc bucket chứa nhiều phần tử), \(\alpha\) có thể lớn hơn 1.
- Với **open addressing** (địa chỉ mở), mỗi ô chỉ chứa tối đa một phần tử đang chiếm chỗ, nên thường phải có \(\alpha<1\) để còn ô trống cho chèn.

Ví dụ, nếu có \(n=900\) phần tử và \(m=1200\) bucket:

\[
\alpha=\frac{900}{1200}=0.75.
\]

Trong chaining, \(\alpha=0.75\) có nghĩa số phần tử trung bình mỗi bucket là 0.75 dưới phân bố đều. Trong open addressing, nó có nghĩa 75% số ô đang chứa phần tử, còn 25% ô trống nếu chưa tính tombstone.

### 3.1. Hệ số tải không cho biết mọi bucket đều như nhau

Một bảng có \(\alpha=0.75\) không có nghĩa mỗi bucket chứa đúng 0.75 phần tử. Có bucket rỗng, bucket có một phần tử và bucket có nhiều phần tử. Hệ số tải là giá trị trung bình; hiệu năng còn phụ thuộc phân bố cụ thể.

Nếu hàm băm phân phối đều, chiều dài bucket thường được kiểm soát tốt. Nếu hàm băm kém hoặc dữ liệu có cấu trúc gây tập trung, nhiều khóa có thể dồn vào một số bucket dù hệ số tải toàn bảng thấp.

## 4. Chaining: xử lý va chạm bằng bucket

Trong chaining, mỗi vị trí của bảng trỏ đến một danh sách hoặc cấu trúc chứa tất cả phần tử được ánh xạ vào bucket đó.

Ví dụ:

~~~text
bucket 0:  key A -> key F
bucket 1:  empty
bucket 2:  key C
bucket 3:  key B -> key D -> key E
...
~~~

Tìm kiếm khóa \(k\):

1. Tính bucket \(i=h(k)\bmod m\).
2. Duyệt các phần tử trong bucket \(i\).
3. So sánh khóa từng phần tử.
4. Trả kết quả khi tìm thấy hoặc kết luận không tồn tại khi hết bucket.

### 4.1. Thời gian kỳ vọng

Giả sử hàm băm phân phối khóa đều và độc lập đủ tốt giữa \(m\) bucket. Số phần tử kỳ vọng trong một bucket là:

\[
\mathbb{E}[X]=\frac{n}{m}=\alpha.
\]

Vì vậy, số phần tử cần kiểm tra trong một bucket có kỳ vọng \(O(1+\alpha)\), trong đó số hạng 1 tính chi phí tính vị trí và kiểm tra bucket.

Nếu \(\alpha=O(1)\), tìm kiếm, chèn và xóa có thời gian kỳ vọng \(O(1)\) khi chi phí hash và so sánh khóa được xem là hằng số.

Nếu \(m\) cố định còn \(n\) tăng, \(\alpha\) tăng theo \(n\). Khi đó, thời gian kỳ vọng theo mô hình chaining có thể tăng thành:

\[
O(1+\alpha)=O(1+n/m).
\]

### 4.2. Trường hợp xấu nhất

Nếu mọi khóa cùng rơi vào một bucket, bucket đó có \(n\) phần tử. Tìm kiếm hoặc xóa cần duyệt tối đa \(n\) phần tử:

\[
T_{\text{worst}}(n)=O(n)
\]

bỏ qua chi phí xử lý khóa.

Do đó, thời gian kỳ vọng \(O(1)\) không phải bảo đảm trường hợp xấu nhất. Muốn có bảo đảm mạnh hơn, cần giả định về hàm băm, dữ liệu hoặc dùng cấu trúc có cận xấu nhất phù hợp.

### 4.3. Bộ nhớ

Chaining cần:

- \(O(m)\) vị trí bucket.
- \(O(n)\) nút hoặc phần tử lưu trữ.
- Metadata và con trỏ phụ thuộc cách cài đặt.

Tổng bộ nhớ thường là:

\[
S(n,m)=O(m+n).
\]

Nếu mỗi bucket dùng một danh sách cấp phát động, mỗi nút có thể mang chi phí con trỏ và cấp phát. Mảng bucket có thể chiếm nhiều bộ nhớ khi \(m\) lớn, kể cả khi bảng còn thưa.

## 5. Open addressing: tìm vị trí khác khi va chạm

Trong open addressing, mọi phần tử được lưu trực tiếp trong mảng bảng. Nếu vị trí ban đầu đã bị chiếm, thuật toán thử các vị trí tiếp theo theo một chuỗi thăm dò.

Một hàm thăm dò có dạng:

\[
p(k,i),
\]

trong đó \(i=0,1,2,\ldots\) là số lần thử. Vị trí được kiểm tra là:

\[
(h(k)+p(k,i))\bmod m.
\]

Tìm kiếm dừng khi:

- Tìm thấy khóa.
- Gặp một ô trống thực sự chứng minh khóa chưa được chèn vào chuỗi thăm dò.
- Đã thăm đủ số vị trí cho phép.

### 5.1. Linear probing

Linear probing thử lần lượt các ô kế tiếp:

\[
p(k,i)=i.
\]

Mã giả:

~~~text
FIND(table, key):
    start = HASH(key) mod capacity

    for step = 0 to capacity - 1:
        index = (start + step) mod capacity

        if table[index] is EMPTY:
            return NOT_FOUND

        if table[index].key == key:
            return table[index].value

    return NOT_FOUND
~~~

Cách này đơn giản và có tính cục bộ bộ nhớ tốt, vì các ô liên tiếp thường nằm gần nhau trong RAM. Tuy nhiên, nó có thể tạo **primary clustering**: các cụm ô đã chiếm chỗ ngày càng dài, khiến nhiều khóa khác nhau phải thăm cùng một vùng.

Khi hệ số tải tiến gần 1, số lần thăm dò kỳ vọng có thể tăng mạnh. Vì vậy, open addressing thường cần ngưỡng tải thấp hơn 1 và phải resize trước khi bảng gần đầy.

### 5.2. Quadratic probing

Quadratic probing dùng bước thăm dò tăng theo bình phương, ví dụ:

\[
p(k,i)=c_1i+c_2i^2.
\]

Cách này giảm hiện tượng các khóa có cùng vị trí ban đầu đi theo đúng một chuỗi liên tiếp. Tuy nhiên, cần chọn tham số và dung lượng bảng sao cho chuỗi thăm dò có thể tiếp cận đủ vị trí cần thiết. Nếu chọn không phù hợp, một số ô trống có thể không được thăm dù bảng chưa đầy.

### 5.3. Double hashing

Double hashing dùng một hàm băm thứ hai để xác định bước nhảy:

\[
p(k,i)=i\,h_2(k).
\]

Bước nhảy phụ thuộc khóa giúp giảm một số dạng clustering. Cần bảo đảm bước nhảy tương thích với dung lượng bảng; với bảng có kích thước nguyên tố, bước nhảy khác 0 theo modulo thường giúp chuỗi thăm dò có thể đi qua mọi ô.

Không có phương pháp thăm dò nào tự động loại bỏ mọi va chạm. Các phương pháp khác nhau ở cách phân tán chuỗi thăm dò và chi phí truy cập.

## 6. Hệ số tải ảnh hưởng đến open addressing

Trong open addressing, hệ số tải là tỷ lệ ô đang chứa phần tử:

\[
\alpha=\frac{n}{m},\qquad 0\le\alpha<1.
\]

Khi \(\alpha\) nhỏ, nhiều ô trống, chuỗi thăm dò thường kết thúc nhanh. Khi \(\alpha\) tiến gần 1, ô trống trở nên hiếm và tìm kiếm không thành công có thể phải kiểm tra nhiều vị trí.

Ví dụ:

| Hệ số tải | Số ô trống theo tỷ lệ | Nhận xét |
|---:|---:|---|
| 0.25 | 75% | Còn nhiều không gian trống |
| 0.50 | 50% | Một nửa bảng đang trống |
| 0.75 | 25% | Cần theo dõi độ dài chuỗi thăm dò |
| 0.90 | 10% | Tìm kiếm thất bại có thể tốn nhiều lần thử |
| 0.99 | 1% | Nguy cơ thăm dò dài và khó chèn |

Bảng này chỉ mô tả tỷ lệ ô trống, không phải công thức thời gian chính xác. Số lần thử thực tế còn phụ thuộc kiểu probing, phân bố khóa, clustering và tombstone.

### 6.1. Vì sao bảng gần đầy chậm?

Giả sử một truy vấn không tìm thấy khóa. Trong open addressing, thuật toán phải gặp một ô trống hợp lệ để biết khóa không nằm trong chuỗi thăm dò. Nếu chỉ còn ít ô trống, truy vấn có thể đi qua một đoạn dài trước khi gặp ô trống.

Một thao tác chèn cũng cần tìm ô trống. Khi bảng gần đầy, số lần thử tăng, và nếu bảng đã đầy thì phải resize hoặc báo không thể chèn.

Vì vậy, việc giữ \(\alpha\) dưới một ngưỡng cố định là một phần của thiết kế độ phức tạp, không chỉ là lựa chọn dung lượng tùy ý.

## 7. Xóa phần tử và tombstone

Trong open addressing, không thể luôn biến ô đã xóa thành ô trống thông thường.

Giả sử các khóa A, B và C có cùng vị trí ban đầu và được lưu tại các ô liên tiếp. Nếu xóa B rồi đánh dấu ô của B là EMPTY, một truy vấn tìm C có thể dừng tại ô đó và kết luận sai rằng C không tồn tại, dù C nằm ở vị trí kế tiếp.

Cách xử lý phổ biến là dùng **tombstone** (dấu đã xóa):

- EMPTY: ô chưa từng được sử dụng trong chuỗi hiện tại; có thể dừng tìm kiếm.
- OCCUPIED: ô đang chứa phần tử.
- DELETED: ô từng chứa phần tử nhưng đã xóa; tìm kiếm phải tiếp tục qua ô này.

Khi chèn, tombstone có thể được tái sử dụng sau khi kiểm tra không có khóa trùng ở phía sau trong chuỗi thăm dò.

### 7.1. Tombstone làm thay đổi hệ số tải hiệu dụng

Gọi:

- \(n\): số phần tử đang sống.
- \(t\): số tombstone.
- \(m\): tổng số ô.

Tỷ lệ phần tử đang sống là \(n/m\), nhưng mức độ lấp đầy ảnh hưởng đến việc tìm ô trống còn phụ thuộc cả tombstone:

\[
\alpha_{\text{effective}}=\frac{n+t}{m}.
\]

Nếu xóa nhiều phần tử nhưng không dọn tombstone, bảng có thể chậm dù số phần tử đang sống nhỏ. Cần có cơ chế tái xây dựng bảng để loại bỏ dấu đã xóa và phân phối lại các khóa.

## 8. Resize và rehash

Khi hệ số tải vượt ngưỡng, bảng thường tăng dung lượng. Một chiến lược phổ biến là tăng gấp đôi:

\[
m_{\text{new}}=2m_{\text{old}}.
\]

Sau khi cấp phát bảng mới, mọi khóa phải được băm và chèn lại theo dung lượng mới. Không thể chỉ sao chép nguyên vị trí cũ vì phép lấy dư theo dung lượng đã thay đổi.

Quá trình này gọi là **rehash**.

### 8.1. Chi phí của một lần resize

Nếu có \(n\) phần tử, rehash phải xử lý từng phần tử ít nhất một lần. Với giả định tính hash và chèn lại mỗi khóa có chi phí hằng số, thời gian là:

\[
T_{\text{rehash}}(n)=O(n).
\]

Một lần chèn thông thường có thể tốn \(O(1)\) kỳ vọng, nhưng đúng lần chèn kích hoạt resize có thể tốn \(O(n)\).

Đây là lý do cần phân biệt:

- Thời gian của một thao tác riêng lẻ.
- Thời gian kỳ vọng dưới phân bố khóa.
- Thời gian khấu hao trên một chuỗi thao tác.

### 8.2. Phân tích khấu hao khi tăng gấp đôi

Giả sử dung lượng bắt đầu từ một hằng số và tăng gấp đôi mỗi khi bảng đạt ngưỡng tải. Các lần rehash xảy ra khi số phần tử đạt các mức gần:

\[
1,2,4,8,\ldots,2^j.
\]

Tổng số phần tử được di chuyển qua tất cả lần rehash đến kích thước \(n\) bị chặn bởi:

\[
1+2+4+\cdots+2^j<2^{j+1}=O(n).
\]

Ngoài chi phí di chuyển, mỗi lần chèn thông thường cần \(O(1)\) công việc kỳ vọng. Với \(n\) lần chèn, tổng công việc là \(O(n)\), nên chi phí khấu hao trung bình mỗi lần chèn là:

\[
O(1).
\]

Điều này không có nghĩa mọi lần chèn đều mất \(O(1)\). Một lần chèn kích hoạt resize vẫn có thể tốn \(O(n)\); kết quả khấu hao nói rằng tổng chi phí của cả chuỗi \(n\) lần chèn là \(O(n)\).

### 8.3. Resize theo ngưỡng tải

Giả sử bảng tăng gấp đôi khi \(\alpha>\alpha_{\max}\), trong đó \(\alpha_{\max}\) là một hằng số được chọn bởi cài đặt.

Với chaining, ngưỡng có thể cho phép \(\alpha\) gần hoặc lớn hơn 1 tùy chi phí bộ nhớ và hiệu năng mong muốn. Với open addressing, ngưỡng phải nhỏ hơn 1 để còn ô trống và tránh probing quá dài.

Không có một ngưỡng tải duy nhất tối ưu cho mọi ứng dụng. Ngưỡng phụ thuộc cơ chế va chạm, kích thước khóa, chi phí bộ nhớ và mục tiêu thời gian.

## 9. Expected, worst-case và amortized là ba khái niệm khác nhau

Bảng băm thường được mô tả bằng ba loại phân tích:

| Loại phân tích | Câu hỏi | Ví dụ kết luận |
|---|---|---|
| Kỳ vọng (expected) | Với giả định về phân bố khóa hoặc hàm băm, chi phí trung bình theo xác suất là bao nhiêu? | Tra cứu chaining \(O(1+\alpha)\) kỳ vọng |
| Trường hợp xấu nhất (worst-case) | Một đầu vào hoặc trạng thái bất lợi nhất có thể làm thao tác tốn bao nhiêu? | Va chạm dồn một bucket có thể khiến tra cứu \(O(n)\) |
| Khấu hao (amortized) | Tổng chi phí của một chuỗi thao tác được phân bổ ra sao? | Chèn có resize tăng gấp đôi có chi phí khấu hao \(O(1)\) dưới các giả định phù hợp |

Expected và amortized không thay thế nhau.

- Expected phân tích sự không chắc chắn do phân bố khóa hoặc lựa chọn hàm băm.
- Amortized phân tích chuỗi thao tác, kể cả khi không có xác suất.
- Worst-case xét một trạng thái hoặc đầu vào bất lợi nhất.

Một thao tác chèn có thể có thời gian kỳ vọng \(O(1)\) do va chạm được kiểm soát, chi phí khấu hao \(O(1)\) do resize, nhưng vẫn có một lần chèn riêng lẻ tốn \(O(n)\).

## 10. Chất lượng hàm băm

Một hàm băm tốt cần đáp ứng một số yêu cầu.

### 10.1. Tính nhất quán

Nếu hai khóa bằng nhau theo định nghĩa của cấu trúc dữ liệu, chúng phải có cùng mã băm:

\[
k_1=k_2\implies h(k_1)=h(k_2).
\]

Nếu điều này không đúng, bảng có thể không tìm thấy khóa đã lưu dù truy vấn dùng khóa tương đương.

Chiều ngược lại không bắt buộc:

\[
h(k_1)=h(k_2)
\centernot\implies k_1=k_2.
\]

Hai khóa khác nhau có thể va chạm; cấu trúc phải kiểm tra khóa thực tế.

### 10.2. Phân phối đủ đều

Hàm băm nên phân phối các khóa có thể xuất hiện vào các bucket hoặc chuỗi thăm dò một cách đủ đều. Nếu một mẫu khóa phổ biến luôn ánh xạ vào một vùng, độ dài chuỗi có thể tăng.

Không nên chỉ kiểm tra hàm băm trên vài khóa mẫu. Cần xem xét phân bố của dữ liệu thực tế, bao gồm khóa có tiền tố chung, số nguyên có cấu trúc hoặc dữ liệu do người dùng kiểm soát.

### 10.3. Chi phí tính toán hợp lý

Một hàm băm đọc toàn bộ chuỗi dài \(L\) thường có chi phí \(O(L)\). Một hàm băm phức tạp hơn có thể cải thiện phân phối nhưng tăng chi phí CPU.

Thiết kế cần cân bằng:

- Chất lượng phân phối.
- Chi phí tính hash.
- Chi phí so sánh khóa.
- Chi phí xử lý va chạm.
- Yêu cầu chống dữ liệu đối kháng.

### 10.4. Không dùng mã băm làm định danh duy nhất

Mã băm có miền hữu hạn nên không thể đại diện duy nhất cho mọi khóa tùy ý. Không được lưu hoặc so sánh chỉ bằng mã băm nếu yêu cầu đúng đắn cần phân biệt khóa gốc.

Hash có thể dùng để chọn bucket hoặc lọc ứng viên, nhưng phải có phép so sánh khóa thực tế khi cần xác nhận bằng nhau.

## 11. Va chạm và dữ liệu đối kháng

Nếu người dùng có thể chủ động chọn khóa, họ có thể tìm hoặc tạo nhiều khóa cùng bucket. Khi đó, một bảng băm có hiệu năng kỳ vọng tốt trên dữ liệu thông thường có thể bị làm chậm đáng kể.

Với chaining, nếu nhiều khóa cùng bucket, thao tác có thể phải duyệt chuỗi dài \(O(n)\). Với open addressing, các chuỗi thăm dò dài có thể làm nhiều thao tác chậm cùng lúc.

Các biện pháp giảm rủi ro:

- Dùng hàm băm có seed bí mật hoặc hàm băm chống va chạm có chủ đích phù hợp với môi trường.
- Giới hạn kích thước khóa đầu vào.
- Giới hạn số phần tử hoặc tốc độ gửi yêu cầu khi phù hợp.
- Theo dõi độ dài bucket và số lần thăm dò bất thường.
- Resize hoặc tái băm khi phát hiện phân bố xấu.
- Chuyển sang cấu trúc có bảo đảm xấu nhất phù hợp nếu cần.

Không phải mọi hàm băm mật mã đều phù hợp làm hash table hash vì chi phí tính toán có thể cao. Cần chọn theo mô hình đe dọa và yêu cầu hiệu năng.

## 12. Phân tích tổng thời gian một chuỗi thao tác

Giả sử có:

- \(q\) lần tìm kiếm.
- \(u\) lần chèn.
- \(d\) lần xóa.
- \(n\) phần tử tối đa.
- \(L\) là độ dài khóa lớn nhất hoặc độ dài cần đọc để tính hash.

Nếu hệ số tải được giữ ở mức hằng số, hash và so sánh khóa tốn \(O(L)\), và giả định phân phối đủ đều, thời gian kỳ vọng cho các thao tác cơ bản có thể được mô hình hóa:

\[
T_{\text{expected}}
=
O((q+u+d)L+nL).
\]

Số hạng \(nL\) tính chi phí rehash tổng cộng trong một chuỗi chèn tăng dung lượng theo cấp số nhân, khi mỗi khóa được đọc lại để tính hash trong thời gian \(O(L)\). Nếu cài đặt lưu sẵn mã băm và có thể tái sử dụng nó khi rehash, chi phí di chuyển có thể thấp hơn; khi đó phải mô hình hóa riêng chi phí tính lại hash và chi phí chuyển phần tử.

Nếu khóa có kích thước cố định, \(L=O(1)\), mô hình rút gọn thành:

\[
T_{\text{expected}}=O(q+u+d+n).
\]

Đây là tổng thời gian kỳ vọng của chuỗi thao tác trong mô hình đã nêu. Nếu không có giả định phân phối khóa, không thể tự động áp dụng cận này cho mọi đầu vào.

### 12.1. Tách phần hash, probing và equality

Một cách viết chi tiết hơn cho một thao tác:

\[
T(k)=H(k)+N_{\text{probe}}\cdot C_{\text{probe}}
+N_{\text{eq}}\cdot C_{\text{eq}},
\]

trong đó:

- \(N_{\text{probe}}\): số bucket hoặc ô được thăm.
- \(C_{\text{probe}}\): chi phí đọc và kiểm tra trạng thái một ô.
- \(N_{\text{eq}}\): số phép so sánh khóa.
- \(C_{\text{eq}}\): chi phí một phép so sánh.

Cách phân rã này hữu ích khi benchmark. Nếu số lần probe thấp nhưng hash chuỗi dài, hash computation có thể chi phối. Nếu hash rẻ nhưng có clustering, số probe mới là nút thắt.

## 13. Bộ nhớ và chi phí cache CPU

Chaining thường cần con trỏ và các nút có thể nằm rải rác trong heap. Điều này có thể tạo nhiều lần truy cập bộ nhớ không liên tục và cache miss.

Open addressing lưu phần tử trong mảng liên tục, thường có tính cục bộ không gian tốt hơn. Tuy nhiên, khi hệ số tải cao, một thao tác có thể thăm nhiều ô liên tiếp hoặc nhiều vùng theo chuỗi probing.

Hai bảng có cùng \(O(n)\) bộ nhớ vẫn có thể có thời gian thực tế khác nhau do:

- Số lần cấp phát.
- Kích thước metadata mỗi phần tử.
- Cache locality.
- Số lần truy cập con trỏ.
- Tỷ lệ cache hit/miss.
- Kích thước bảng so với cache CPU.

Vì vậy, ký hiệu tiệm cận nên được kết hợp với phép đo thực nghiệm khi chọn giữa chaining và open addressing.

## 14. Duyệt bảng và xây dựng chỉ mục

Tìm kiếm một khóa có thể kỳ vọng \(O(1)\), nhưng duyệt toàn bộ bảng vẫn cần:

\[
\Theta(n)
\]

để thăm \(n\) phần tử đang lưu.

Nếu duyệt toàn bộ m bucket thay vì chỉ phần tử có dữ liệu, chi phí có thể là \(O(m+n)\) với chaining hoặc \(O(m)\) khi quét toàn bộ mảng open addressing. Khi \(\alpha\) rất thấp, quét toàn bộ dung lượng lớn có thể tốn đáng kể so với số phần tử thực.

Nếu cần xuất tất cả phần tử, cận dưới là \(\Omega(n)\) vì ít nhất phải ghi ra \(n\) phần tử. Bảng băm không thể biến thao tác xuất toàn bộ thành \(O(1)\).

## 15. So sánh chaining và open addressing

| Tiêu chí | Chaining | Open addressing |
|---|---|---|
| Vị trí lưu | Bucket chứa danh sách hoặc cấu trúc phụ | Phần tử nằm trực tiếp trong mảng |
| Hệ số tải | Có thể lớn hơn 1 | Phải nhỏ hơn 1 |
| Va chạm | Nhiều phần tử cùng bucket | Thăm dò vị trí khác |
| Thời gian kỳ vọng | \(O(1+\alpha)\) nếu phân phối đều | Phụ thuộc \(\alpha\) và kiểu probing |
| Trường hợp xấu nhất | \(O(n)\) khi một bucket quá dài | Có thể thăm dò \(O(m)\) ô |
| Xóa | Thường xóa nút khỏi bucket | Cần tombstone hoặc cơ chế tương đương |
| Bộ nhớ | Bucket + nút + con trỏ | Mảng có chỗ trống |
| Tính cục bộ cache | Có thể kém do con trỏ rải rác | Thường tốt hơn do mảng liên tục |
| Resize | Phân phối lại phần tử vào bucket mới | Rehash toàn bộ phần tử vào bảng mới |

Không thể kết luận một phương pháp luôn nhanh hơn. Chaining có thể phù hợp khi số phần tử biến động mạnh hoặc cần xóa đơn giản. Open addressing có thể tiết kiệm cấp phát và tăng tính cục bộ, nhưng nhạy hơn với hệ số tải và tombstone.

## 16. Quy trình phân tích một bảng băm

Khi phân tích hoặc chọn bảng băm cho một thuật toán, hãy trả lời:

1. **Khóa có kích thước cố định hay biến đổi?** Nếu là chuỗi hoặc đối tượng lớn, tính chi phí hash theo độ dài khóa.
2. **Hàm băm có giả định phân phối nào?** Nêu rõ uniform hashing hoặc giả định phù hợp.
3. **Cơ chế va chạm là gì?** Chaining, linear probing, quadratic probing hay double hashing?
4. **Dung lượng bảng là bao nhiêu?** Tính hệ số tải \(\alpha=n/m\).
5. **Ngưỡng resize là gì?** Xác định lúc nào bảng tăng dung lượng.
6. **Có rehash không?** Tính chi phí một lần và tổng chi phí theo chuỗi thao tác.
7. **Có xóa không?** Với open addressing, tính tombstone vào mức chiếm dụng hiệu dụng.
8. **Cần cận nào?** Phân biệt expected, worst-case và amortized.
9. **Bộ nhớ phụ ra sao?** Tính bucket, nút, mảng, con trỏ và metadata.
10. **Có dữ liệu đối kháng không?** Xem xét nguy cơ nhiều khóa va chạm và lựa chọn hàm băm phù hợp.
11. **Đo thực nghiệm thế nào?** Ghi số probe, độ dài bucket, thời gian hash, thời gian so sánh và bộ nhớ đỉnh.

## 17. Những sai lầm thường gặp

- **Khẳng định mọi thao tác hash đều \(O(1)\).** Cần nêu giả định về phân phối, hệ số tải và kích thước khóa.
- **Bỏ qua chi phí tính hash.** Khóa chuỗi dài \(L\) thường cần \(O(L)\) để đọc và băm.
- **Coi mã băm là duy nhất.** Khác khóa có thể va chạm; phải so sánh khóa gốc.
- **Nhầm hệ số tải với tỷ lệ bucket có dữ liệu.** \(\alpha\) là số phần tử trên số bucket trung bình, không mô tả phân bố từng bucket.
- **Để open addressing đầy bảng.** Khi \(\alpha\) tiến gần 1, probing có thể rất dài; khi đầy, chèn cần resize.
- **Xóa thành EMPTY trong open addressing.** Có thể làm truy vấn dừng sớm và bỏ sót khóa nằm phía sau.
- **Bỏ qua tombstone.** Tombstone làm giảm số ô trống hiệu dụng và có thể kéo dài probing.
- **Nhầm expected với amortized.** Một bên dựa vào xác suất, bên kia phân bổ chi phí trên chuỗi thao tác.
- **Cho rằng resize làm mọi lần chèn \(O(n)\).** Một lần resize có thể tốn \(O(n)\), nhưng tăng gấp đôi cho chi phí khấu hao \(O(1)\) mỗi lần chèn trong mô hình phù hợp.
- **Không tính chi phí rehash của khóa dài.** Nếu mỗi khóa tốn \(O(L)\) để tính lại hash, phải tính thêm chi phí đó.
- **Đánh giá hàm băm chỉ bằng vài khóa mẫu.** Dữ liệu có cấu trúc hoặc đối kháng có thể tạo phân bố khác.
- **Dùng benchmark một lần để kết luận.** Cần tăng kích thước, lặp phép đo và ghi lại hệ số tải, phân bố khóa cùng môi trường.

## 18. Bài tập tự kiểm tra

1. Một bảng có \(n=1500\) phần tử và \(m=2000\) bucket. Hệ số tải là bao nhiêu?
2. Vì sao chaining có thể có \(\alpha>1\), còn open addressing cần \(\alpha<1\)?
3. Nếu khóa là chuỗi dài \(L\), chi phí tính hash thường là bao nhiêu?
4. Với chaining và phân phối đều, chiều dài bucket kỳ vọng có bậc nào?
5. Vì sao chaining vẫn có trường hợp xấu nhất \(O(n)\)?
6. Linear probing có thể gặp hiện tượng clustering nào?
7. Vì sao open addressing cần tombstone khi xóa phần tử?
8. Nếu có \(n\) lần chèn và dung lượng tăng gấp đôi, vì sao tổng chi phí rehash là \(O(n)\)?
9. Phân biệt thời gian expected \(O(1)\) và amortized \(O(1)\) trong bảng băm.
10. Một bảng open addressing có \(n\) phần tử sống, \(t\) tombstone và \(m\) ô. Hệ số tải hiệu dụng là gì?

**Đáp án gợi ý**

1. \(\alpha=1500/2000=0.75\).
2. Chaining cho phép một bucket chứa nhiều phần tử; open addressing chỉ lưu tối đa một phần tử trong mỗi ô nên phải còn ô trống.
3. \(O(L)\) nếu hàm băm phải đọc toàn bộ chuỗi.
4. \(O(\alpha)=O(n/m)\) phần tử mỗi bucket theo kỳ vọng dưới giả định phân phối đều.
5. Nếu mọi khóa cùng ánh xạ vào một bucket, phải duyệt chuỗi có \(n\) phần tử.
6. Primary clustering: các đoạn ô liên tiếp đã chiếm chỗ kéo dài và thu hút thêm probing.
7. Nếu đánh dấu ô đã xóa là EMPTY, tìm kiếm có thể dừng trước một khóa đã được đặt ở vị trí sau trong chuỗi thăm dò.
8. Các lần di chuyển có kích thước gần \(1,2,4,\ldots\); tổng cấp số nhân nhỏ hơn một hằng số nhân \(n\).
9. Expected dựa trên mô hình xác suất về khóa/hàm băm; amortized phân bổ tổng chi phí của chuỗi thao tác, chẳng hạn các lần resize.
10. \(\alpha_{\text{effective}}=(n+t)/m\).

## 19. Ghi nhớ

Hiệu năng bảng băm phụ thuộc vào chi phí tính hash, chi phí so sánh khóa, cơ chế xử lý va chạm và hệ số tải. Với chaining, số phần tử kỳ vọng trong một bucket là \(\alpha=n/m\) khi phân phối đều; với open addressing, bảng cần giữ ô trống và hiệu năng giảm khi hệ số tải tiến gần 1. Va chạm có thể làm thao tác đạt \(O(n)\) trong trường hợp xấu nhất.

Khi bảng tăng dung lượng theo cấp số nhân, một lần rehash có thể tốn \(O(n)\), nhưng tổng chi phí rehash của một chuỗi chèn là \(O(n)\), nên chi phí khấu hao mỗi lần chèn là \(O(1)\) trong mô hình phù hợp. Hãy luôn tách expected, worst-case và amortized; đồng thời tính chi phí khóa dài, tombstone, bộ nhớ và truy cập cache thay vì chỉ ghi chung rằng thao tác hash là hằng số.
