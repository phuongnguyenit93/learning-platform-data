# Giới hạn khi bỏ qua nén, tiền đọc và đặc điểm thiết bị

Một phân tích thuật toán trong mô hình RAM thường đếm phép toán CPU và coi truy cập bộ nhớ là thao tác có chi phí hằng số. Giả định đó hữu ích để so sánh thuật toán ở mức trừu tượng, nhưng có thể bỏ qua phần lớn thời gian chạy khi dữ liệu lớn hơn bộ nhớ chính hoặc khi truy cập dữ liệu đi qua nhiều tầng lưu trữ.

Trong hệ thống thực tế, thời gian còn phụ thuộc vào số khối dữ liệu phải đọc/ghi, độ trễ thiết bị, băng thông, khả năng đọc trước (*prefetch/read-ahead*), mức độ nén và tính cục bộ của truy cập. Hai thuật toán cùng \(O(N)\) phép toán có thể khác nhau rất nhiều về thời gian thực tế nếu một thuật toán quét tuần tự còn thuật toán kia truy cập ngẫu nhiên.

Bài học này giới thiệu mô hình I/O ngoài bộ nhớ, phân tích quét và sắp xếp dữ liệu lớn, rồi giải thích khi nào nén và tiền đọc giúp ích hoặc gây thêm chi phí. Mục tiêu là xác định rõ phần chi phí nào bị bỏ qua khi chỉ đếm phép toán RAM.

## 1. Vì sao số phép toán RAM chưa đủ?

Giả sử thuật toán xử lý \(N\) bản ghi. Một phân tích RAM có thể kết luận:

\[
T_{\text{RAM}}(N)=O(N)
\]

Nhưng trong hệ thống thực, mỗi bản ghi có thể phải được lấy từ:

- Cache của CPU.
- Bộ nhớ chính (DRAM).
- SSD hoặc ổ đĩa cứng.
- Hệ thống lưu trữ mạng.

Các tầng này có dung lượng, độ trễ và băng thông khác nhau. Nếu dữ liệu không nằm trong cache hoặc RAM, CPU có thể phải chờ I/O lâu hơn nhiều so với thời gian thực hiện phép cộng hay so sánh.

Hai thuật toán đều duyệt \(N\) phần tử:

- Thuật toán A đọc một mảng liên tiếp, tận dụng cache và đọc trước.
- Thuật toán B đi theo con trỏ đến các vị trí rải rác, gây nhiều cache miss hoặc page fault.

Cả hai có thể là \(O(N)\) trong mô hình RAM, nhưng số lần chuyển khối dữ liệu và thời gian chờ rất khác nhau.

## 2. Mô hình I/O ngoài bộ nhớ

Mô hình I/O (*external-memory model*), còn gọi là mô hình DAM, mô tả hệ thống bằng hai tham số:

- \(M\): dung lượng bộ nhớ trong, tính theo số phần tử hoặc từ máy có thể giữ cùng lúc.
- \(B\): số phần tử được chuyển trong một khối I/O.

Dữ liệu nằm trên bộ nhớ ngoài. Một lần đọc hoặc ghi chuyển cả khối \(B\) phần tử giữa bộ nhớ ngoài và bộ nhớ trong. Chi phí chính được đếm bằng số lần chuyển khối, gọi là số I/O.

Giả sử:

\[
N\gg M\geq2B
\]

Thuật toán phải chia dữ liệu thành các phần vừa bộ nhớ trong, xử lý rồi chuyển tiếp.

### Quét tuần tự

Để đọc \(N\) phần tử liên tiếp, mỗi lần lấy một khối \(B\) phần tử. Số lần I/O là:

\[
\boxed{\Theta\left(1+\frac NB\right)}
\]

Số hạng 1 tính chi phí khởi động hoặc trường hợp dữ liệu nhỏ. Khi \(N\) lớn, cận chính là \(\Theta(N/B)\).

### Truy cập ngẫu nhiên

Nếu mỗi truy cập nằm ở một khối khác nhau, một thuật toán có thể cần gần \(N\) lần I/O thay vì \(N/B\). Việc đọc một phần tử trong khối nhưng không tận dụng các phần tử lân cận làm lãng phí băng thông đã trả cho cả khối.

Vì vậy, trong mô hình I/O, hai đại lượng khác nhau là:

- Số phần tử được xử lý.
- Số khối dữ liệu được chuyển.

Một thuật toán có ít phép toán hơn vẫn có thể chậm nếu tạo nhiều I/O ngẫu nhiên.

## 3. Quét, tìm kiếm và sắp xếp dữ liệu lớn

### Quét toàn bộ dữ liệu

Nếu cần tính tổng hoặc đếm mọi bản ghi, đọc tuần tự dữ liệu tốn:

\[
O\left(\frac NB\right)
\]

I/O. Đây là cận tối ưu tiệm cận nếu mọi bản ghi phải được đọc ít nhất một lần.

### Tìm kiếm nhị phân trên đĩa

Với mảng đã sắp xếp trên bộ nhớ ngoài, tìm kiếm nhị phân có \(O(\log N)\) lần truy cập vị trí. Nếu mỗi lần truy cập rơi vào một khối khác nhau, chi phí I/O có thể là:

\[
O(\log N)
\]

Mặc dù số lần so sánh ít, mỗi lần có thể phải đọc một khối mới.

### Cây B

Cây B (*B-tree*) tổ chức nhiều khóa trong một nút có kích thước gần một khối. Mỗi lần đi xuống cây có thể loại bỏ một hệ số \(B\) hoặc gần \(B\) ứng viên, nên chiều cao theo số mức I/O có thể là:

\[
O(\log_B N)
\]

Đây là lý do cấu trúc chỉ mục như B-tree phù hợp với cơ sở dữ liệu và lưu trữ ngoài bộ nhớ: nó giảm số lần truy cập khối, không chỉ số phép so sánh CPU.

## 4. Sắp xếp ngoài bộ nhớ

Khi dữ liệu không vừa RAM, sắp xếp trong RAM không thể áp dụng trực tiếp cho toàn bộ dữ liệu. External merge sort giải quyết bằng cách tạo các đoạn đã sắp xếp rồi trộn chúng.

Giả sử bộ nhớ trong chứa được \(M\) phần tử và mỗi khối chứa \(B\) phần tử.

### Tạo các run ban đầu

1. Đọc tối đa \(M\) phần tử vào RAM.
2. Sắp xếp đoạn này trong RAM.
3. Ghi đoạn đã sắp ra đĩa thành một run.
4. Lặp lại cho đến khi xử lý hết \(N\) phần tử.

Số run ban đầu xấp xỉ:

\[
\frac NM
\]

### Trộn nhiều run

Trong một lượt trộn, RAM giữ một khối đầu vào từ mỗi run và một khối đầu ra. Có thể trộn khoảng:

\[
\Theta\left(\frac MB\right)
\]

run cùng lúc, tùy phần bộ nhớ dành cho bộ đệm và cấu trúc trộn.

Sau mỗi lượt, số run giảm theo hệ số gần \(M/B\). Số lượt trộn là:

\[
\Theta\left(
\log_{M/B}\frac NB
\right)
\]

Mỗi lượt đọc và ghi toàn bộ dữ liệu, nên chi phí I/O tổng là:

\[
\boxed{
\Theta\left(
\frac NB
\left(1+\log_{M/B}\frac NB\right)
\right)
}
\]

Trong miền \(N\) lớn, thường viết gọn:

\[
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

Công thức này cho thấy kích thước RAM \(M\) và khối I/O \(B\) ảnh hưởng trực tiếp đến số lượt trộn. Nếu chỉ đếm số phép so sánh \(O(N\log N)\), ta chưa thấy được chi phí chuyển dữ liệu giữa các tầng lưu trữ.

## 5. Tính cục bộ không gian và thời gian

**Tính cục bộ** (*locality*) mô tả xu hướng thuật toán truy cập dữ liệu gần nhau về địa chỉ hoặc được dùng lại trong khoảng thời gian ngắn.

### Cục bộ không gian

Nếu chương trình đọc một địa chỉ, các địa chỉ gần đó có khả năng sớm được truy cập. Đọc một khối liên tiếp có thể đưa nhiều phần tử hữu ích vào cache cùng lúc.

Ví dụ:

~~~python
total = 0
for i in range(n):
    total += array[i]
~~~

Mảng lưu liên tiếp nên vòng lặp thường có cục bộ không gian tốt.

Ngược lại, duyệt danh sách liên kết:

~~~python
node = head
while node is not None:
    total += node.value
    node = node.next
~~~

có thể phải theo con trỏ đến các nút nằm rải rác trong bộ nhớ. Mỗi nút có thể nằm ở một cache line hoặc trang khác nhau.

### Cục bộ thời gian

Nếu một dữ liệu vừa được truy cập, nó có khả năng được truy cập lại sớm. Cache giữ dữ liệu đó để tránh phải lấy từ tầng chậm hơn.

Ví dụ, một bảng tra cứu nhỏ được dùng lặp lại có thể nằm trong cache. Một thuật toán tái sử dụng dữ liệu tốt thường giảm cache miss.

### Cache line và trang nhớ

CPU thường chuyển dữ liệu theo cache line; hệ điều hành và bộ nhớ ảo quản lý dữ liệu theo trang. Kích thước cụ thể phụ thuộc kiến trúc và cấu hình hệ thống.

Một truy cập ngẫu nhiên có thể gây:

- Cache miss.
- TLB miss.
- Page fault nếu trang chưa nằm trong RAM.
- I/O đọc trang từ bộ nhớ ngoài.

Các sự kiện này có thể chi phối thời gian chạy dù số phép toán số học không thay đổi.

## 6. Nén dữ liệu thay đổi chi phí I/O

Nén (*compression*) biểu diễn dữ liệu bằng ít byte hơn. Nếu dữ liệu thô có kích thước \(S\) byte và tỷ lệ nén là \(r\), với:

\[
r=\frac{\text{kích thước thô}}{\text{kích thước nén}}
\]

thì dữ liệu sau nén có kích thước xấp xỉ:

\[
S_c=\frac Sr
\]

Gọi \(B_{\text{byte}}\) là kích thước khối tính bằng byte. Nếu đọc tuần tự theo khối này, số khối cần chuyển giảm từ khoảng \(S/B_{\text{byte}}\) xuống:

\[
\frac{S}{rB_{\text{byte}}}
\]

Khi \(r>1\), số byte và số khối cần chuyển giảm. Nếu dữ liệu không nén được, \(r\) có thể gần 1 hoặc nhỏ hơn 1 do overhead; khi đó số byte truyền không giảm. Khi I/O là nút thắt và \(r\) đủ lớn, nén có thể giảm thời gian đọc và ghi đáng kể.

### Nhưng nén cũng có chi phí

Thuật toán phải:

- Nén trước khi ghi.
- Giải nén sau khi đọc.
- Quản lý chỉ mục hoặc điểm bắt đầu khối nén.
- Có thể giải nén thêm dữ liệu không trực tiếp cần dùng.

Gọi \(T_c\) là thời gian CPU để nén/giải nén, \(T_{io}\) là thời gian I/O. Nếu thực hiện tuần tự, tổng chi phí gần:

\[
T_{\text{total}}\approx T_c+T_{io}
\]

Nếu CPU và I/O được pipeline tốt, thời gian có thể gần:

\[
T_{\text{total}}\approx\max(T_c,T_{io})
\]

cộng chi phí khởi động và kết thúc. Vì vậy, nén có lợi khi phần I/O tiết kiệm được lớn hơn chi phí tính toán và quản lý bổ sung.

### Không phải dữ liệu nào cũng nén tốt

Một số dữ liệu có cấu trúc lặp lại và nén rất hiệu quả. Dữ liệu đã nén hoặc gần ngẫu nhiên có thể không giảm kích thước, thậm chí tăng nhẹ do header và metadata.

Không có bộ nén lossless nào bảo đảm rút ngắn mọi chuỗi đầu vào: số chuỗi ngắn hơn một độ dài cho trước ít hơn số chuỗi đầu vào có thể có cùng độ dài, nên một số chuỗi phải giữ nguyên hoặc dài hơn sau mã hóa. Với dữ liệu không thể nén, chi phí CPU có thể chỉ làm thuật toán chậm hơn.

### Nén và truy cập ngẫu nhiên

Nén theo khối độc lập thường hỗ trợ truy cập ngẫu nhiên tốt hơn nén một luồng dài. Nếu muốn đọc một bản ghi ở giữa luồng nén, có thể phải giải nén từ điểm bắt đầu trước đó.

Có thể dùng:

- Khối nén độc lập.
- Chỉ mục vị trí.
- Điểm checkpoint định kỳ.
- Mã hóa cho phép truy cập ngẫu nhiên.

Các cơ chế này tăng metadata hoặc giảm tỷ lệ nén, nhưng giảm chi phí tìm và giải nén dữ liệu cần thiết.

## 7. Tiền đọc và read-ahead

**Tiền đọc** (*prefetch/read-ahead*) là việc yêu cầu dữ liệu trước khi chương trình cần đến nó, dựa trên dự đoán truy cập tiếp theo.

Khi quét tuần tự, hệ thống có thể nhận ra mẫu truy cập và đọc trước các khối kế tiếp. CPU xử lý khối hiện tại trong khi thiết bị đang nạp khối tiếp theo.

### Ẩn độ trễ bằng pipeline

Gọi:

- \(L\): độ trễ của một yêu cầu I/O.
- \(W\): băng thông thiết bị, tính bằng byte/giây.
- \(B_{\text{byte}}\): kích thước một khối, tính bằng byte.
- \(q\): số yêu cầu khối có thể đang chờ đồng thời.

Để giữ thiết bị bận gần mức băng thông tối đa, lượng dữ liệu đang chờ có thể cần đạt gần tích băng thông-độ trễ:

\[
qB_{\text{byte}}\gtrsim WL
\]

Tương đương:

\[
q\gtrsim\frac{WL}{B_{\text{byte}}}
\]

Đây là quan hệ gần đúng để hiểu vì sao một yêu cầu nhỏ lẻ không khai thác hết băng thông của thiết bị có độ trễ cao. Hệ thống cần đủ yêu cầu đang chờ hoặc đủ khối được đọc trước để che thời gian chờ.

### Khi nào tiền đọc hữu ích?

- Quét file tuần tự.
- Đọc các trang tiếp theo của mảng lớn.
- Đọc trước các khối trong một luồng dữ liệu.
- Xử lý batch có thứ tự.

### Khi nào tiền đọc có thể gây lãng phí?

- Truy cập ngẫu nhiên khó dự đoán.
- Thuật toán dừng sớm nên nhiều khối đã đọc không được dùng.
- Dữ liệu đọc trước chiếm cache và đẩy dữ liệu hữu ích khác ra ngoài.
- Băng thông bị tiêu tốn cho dữ liệu không cần thiết.

Tiền đọc hiệu quả khi mẫu truy cập đủ ổn định để dự đoán. Nó không tự động cải thiện mọi thuật toán.

## 8. Đặc điểm thiết bị ảnh hưởng đến lựa chọn thuật toán

Các thiết bị lưu trữ không có cùng đặc tính. Cần phân biệt ít nhất ba đại lượng:

- **Độ trễ:** thời gian từ lúc gửi yêu cầu đến khi có dữ liệu.
- **Băng thông:** lượng dữ liệu có thể truyền trong một đơn vị thời gian.
- **Thông lượng IOPS:** số yêu cầu I/O hoàn thành trong một giây, thường quan trọng với truy cập khối nhỏ.

### Ổ đĩa cứng (HDD)

HDD có cơ cấu cơ học. Truy cập ngẫu nhiên có thể phải di chuyển đầu đọc và chờ đĩa quay đến vị trí cần thiết. Vì vậy, nhiều lần đọc nhỏ ở các vị trí rải rác thường tốn kém.

Quét tuần tự và gom các yêu cầu gần nhau thường tận dụng HDD tốt hơn.

### SSD và NVMe

SSD không có đầu đọc cơ học nên độ trễ truy cập ngẫu nhiên thường thấp hơn HDD. Thiết bị NVMe còn hỗ trợ nhiều hàng đợi và yêu cầu đồng thời.

Tuy nhiên, SSD vẫn có độ trễ, giới hạn băng thông, kích thước trang/khối nội bộ, chi phí quản lý và đặc điểm ghi riêng. Truy cập tuần tự và gom batch vẫn có thể giúp tăng hiệu quả.

### Bộ nhớ mạng

Truy cập qua mạng chịu thêm độ trễ truyền, xử lý giao thức và tranh chấp băng thông. Một thuật toán có thể giảm số byte truyền bằng nén hoặc gom nhiều yêu cầu thành một batch, nhưng việc gom batch cũng có thể tăng độ trễ chờ.

Không nên giả định “SSD nhanh nên I/O không còn quan trọng” hoặc “mọi lần đọc đều có cùng chi phí”. Thiết bị và workload quyết định mô hình phù hợp.

## 9. Mô hình thời gian kết hợp CPU và I/O

Một mô hình đơn giản tách các thành phần. Ở đây \(T_{\text{CPU}}\) là thời gian tính toán của thuật toán, chưa gồm nén/giải nén:

\[
T_{\text{total}}
=T_{\text{CPU}}+T_{\text{I/O}}+T_{\text{compression}}
\]

Mô hình cộng phù hợp khi các giai đoạn thực hiện tuần tự. Nếu CPU xử lý dữ liệu trong khi thiết bị tiếp tục đọc trước, các chi phí có thể chồng lấp. Khi pipeline tốt:

\[
T_{\text{total}}
\approx
\max(T_{\text{CPU}}+T_{\text{compression}},T_{\text{I/O}})
+T_{\text{startup}}
+T_{\text{flush}}
\]

Trong đó startup là thời gian khởi động pipeline, flush là thời gian xử lý phần dữ liệu còn lại khi kết thúc.

Với truy cập tuần tự:

\[
T_{\text{I/O}}
\approx L_{\text{startup}}+\frac{S}{W}
\]

với \(S\) là số byte truyền và \(W\) là băng thông hữu hiệu.

Với \(q\) yêu cầu ngẫu nhiên nhỏ không chồng lấp:

\[
T_{\text{I/O}}\approx qL
\]

Nếu có nhiều yêu cầu đồng thời, thời gian có thể giảm nhờ song song, nhưng bị giới hạn bởi IOPS, băng thông, độ sâu hàng đợi và tài nguyên thiết bị.

Đây là mô hình gần đúng để định hướng phân tích. Khi có cache, nén, pipeline hoặc nhiều thiết bị, cần đo và mô hình hóa cụ thể hơn.

## 10. Ví dụ: cùng O(N) nhưng khác số I/O

Giả sử có \(N\) bản ghi, mỗi bản ghi chiếm một đơn vị dữ liệu và một khối chứa \(B\) bản ghi.

### Thuật toán A: quét mảng liên tiếp

Đọc các phần tử theo thứ tự chỉ số:

\[
0,1,2,\ldots,N-1
\]

Số I/O gần:

\[
\Theta(N/B)
\]

Tính cục bộ không gian tốt, có thể dùng read-ahead.

### Thuật toán B: truy cập ngẫu nhiên

Đọc một phần tử ở mỗi khối khác nhau. Trong trường hợp xấu, số I/O có thể là:

\[
\Theta(N)
\]

Cả hai thuật toán có thể thực hiện \(O(N)\) phép toán CPU, nhưng thuật toán B chuyển nhiều khối hơn khoảng hệ số \(B\).

### Liên hệ với cấu trúc dữ liệu

Mảng liên tiếp thường hỗ trợ quét tuần tự tốt. Danh sách liên kết có thể phải theo con trỏ và gây cache miss. Cây B gom nhiều khóa trong một nút để mỗi lần đọc khối có thể phục vụ nhiều quyết định tìm kiếm.

Vì vậy, chọn cấu trúc dữ liệu cũng là chọn mẫu I/O và tính cục bộ.

## 11. Ví dụ: duyệt đồ thị lớn

Một đồ thị có \(V\) đỉnh và \(E\) cạnh có thể vừa không gian RAM hoặc vượt quá RAM.

Nếu dùng danh sách kề thông thường, BFS/DFS có độ phức tạp RAM \(O(V+E)\). Nhưng nếu danh sách kề của các đỉnh nằm rải rác trên đĩa, việc lấy láng giềng có thể gây nhiều I/O ngẫu nhiên.

Một số cách bố trí dữ liệu cải thiện locality:

- **CSR (Compressed Sparse Row):** lưu các láng giềng trong một mảng liên tiếp và một mảng offset theo đỉnh.
- Sắp xếp hoặc nhóm đỉnh theo vùng để tăng khả năng đọc tuần tự.
- Gom frontier thành batch trước khi truy cập láng giềng.
- Tiền xử lý chỉ mục để giảm số lần đọc ngẫu nhiên.

CSR giảm overhead con trỏ và hỗ trợ quét danh sách láng giềng liên tiếp. Tuy nhiên, thứ tự BFS vẫn có thể tạo truy cập không tuần tự giữa các vùng; hiệu quả phụ thuộc thứ tự đánh số đỉnh, cách phân vùng và thiết bị.

Một thuật toán đồ thị có thể tối ưu số phép xét cạnh nhưng vẫn bị giới hạn bởi số khối phải đọc.

## 12. Khi nào nén và tiền đọc làm thay đổi kết luận?

Một phân tích RAM có thể xếp hai thuật toán cùng \(O(N)\). Để chọn thuật toán thực tế, cần xem các yếu tố sau:

| Yếu tố | Có thể cải thiện | Có thể làm xấu đi |
|---|---|---|
| Nén | Giảm byte truyền, giảm I/O | Tăng CPU, khó truy cập ngẫu nhiên |
| Tiền đọc | Che độ trễ, tăng thông lượng tuần tự | Đọc thừa, chiếm cache và băng thông |
| Bố trí liên tiếp | Tăng cache locality, giảm số khối | Có thể tốn chi phí xây dựng hoặc cập nhật |
| Batch I/O | Giảm overhead từng yêu cầu | Tăng thời gian chờ gom batch |
| Nhiều yêu cầu đồng thời | Tận dụng hàng đợi thiết bị | Tranh chấp CPU, RAM và băng thông |

Không có tối ưu nào miễn phí. Một kỹ thuật có thể cải thiện một thành phần và làm tăng thành phần khác.

## 13. Quy trình phân tích thuật toán có I/O

Khi dữ liệu lớn hoặc nằm ngoài RAM, hãy phân tích theo trình tự:

1. Xác định \(N\), kích thước bản ghi và tổng số byte.
2. Xác định dung lượng RAM \(M\) và kích thước khối \(B\).
3. Đếm số lần đọc/ghi khối, không chỉ số phần tử được truy cập.
4. Phân biệt truy cập tuần tự với truy cập ngẫu nhiên.
5. Xem thuật toán có tận dụng cục bộ không gian và thời gian không.
6. Xác định dữ liệu có thể nén đến mức nào và chi phí CPU để nén/giải nén.
7. Kiểm tra khả năng read-ahead, prefetch và số yêu cầu I/O đồng thời.
8. Xác định thiết bị là HDD, SSD/NVMe, bộ nhớ mạng hay tầng lưu trữ khác.
9. Tính chi phí tiền xử lý, xây dựng chỉ mục và chuyển đổi định dạng.
10. Xem CPU và I/O có thể chồng lấp hay phải thực hiện tuần tự.
11. Đo trên thiết bị và dữ liệu đại diện; không suy ra hiệu năng thực tế chỉ từ bậc tiệm cận RAM.

Một báo cáo nên nêu cả số phép toán CPU, số I/O, số byte truyền và bộ nhớ đệm cần thiết nếu các đại lượng này ảnh hưởng đáng kể đến hiệu năng.

## 14. Những lỗi thường gặp

**Chỉ đếm phép toán CPU.** Thuật toán có thể bị giới hạn bởi thời gian chờ I/O.

**Coi mọi truy cập bộ nhớ có chi phí như nhau.** Cache, DRAM, SSD và mạng có độ trễ và băng thông khác nhau.

**Cho rằng một lần đọc một phần tử chỉ tốn một thao tác.** Thiết bị thường chuyển cả khối; truy cập ngẫu nhiên có thể gây lãng phí phần còn lại.

**Giả định dữ liệu luôn nén được.** Dữ liệu ngẫu nhiên hoặc đã nén có thể không giảm kích thước.

**Bỏ qua chi phí giải nén.** Giảm I/O có thể làm CPU trở thành nút thắt.

**Tiền đọc quá xa.** Đọc dữ liệu không dùng đến có thể chiếm RAM, cache và băng thông.

**Dùng read-ahead cho truy cập không dự đoán được.** Mẫu truy cập ngẫu nhiên hoặc pointer chasing có thể không hưởng lợi.

**Đánh giá thấp chi phí truy cập ngẫu nhiên trên HDD.** Nhiều yêu cầu nhỏ rải rác có thể chậm hơn quét tuần tự dù tổng byte ít.

**Cho rằng SSD loại bỏ mọi vấn đề I/O.** Độ trễ, IOPS, băng thông, hàng đợi và cách bố trí dữ liệu vẫn quan trọng.

**Bỏ qua chi phí xây dựng chỉ mục hoặc nén trước.** Tiền xử lý phải được tính vào nếu nó thuộc workload cần đo.

**Cộng thời gian CPU và I/O dù chúng chồng lấp.** Khi pipeline, cần phân biệt tổng công việc với thời gian tường.

## 15. Tự kiểm tra

**Câu 1.** Trong mô hình I/O, \(M\) và \(B\) biểu diễn điều gì?

**Gợi ý:** \(M\) là dung lượng bộ nhớ trong; \(B\) là số phần tử trong một khối chuyển giữa bộ nhớ trong và bộ nhớ ngoài.

**Câu 2.** Vì sao quét tuần tự \(N\) phần tử có thể chỉ cần \(\Theta(N/B)\) I/O?

**Gợi ý:** Mỗi lần chuyển khối mang về \(B\) phần tử liên tiếp.

**Câu 3.** Vì sao binary search trên đĩa có thể cần \(O(\log N)\) I/O, trong khi B-tree có thể giảm còn \(O(\log_B N)\)?

**Gợi ý:** Mỗi mức B-tree chứa nhiều khóa trong một khối, nên một lần đọc loại bỏ một hệ số gần \(B\) ứng viên.

**Câu 4.** Khi nào nén có thể làm thuật toán nhanh hơn?

**Gợi ý:** Khi số byte I/O tiết kiệm được lớn hơn chi phí CPU và quản lý để nén/giải nén.

**Câu 5.** Vì sao nén một luồng dài có thể làm truy cập ngẫu nhiên khó hơn?

**Gợi ý:** Muốn giải nén một vị trí giữa luồng có thể phải giải nén từ đầu hoặc từ checkpoint trước đó.

**Câu 6.** Quan hệ \(qB_{\text{byte}}\gtrsim WL\) giải thích điều gì?

**Gợi ý:** Cần đủ byte đang chờ để che độ trễ và giữ thiết bị hoạt động gần băng thông tối đa.

**Câu 7.** Vì sao hai thuật toán cùng \(O(N)\) có thể khác nhau rất nhiều về thời gian?

**Gợi ý:** Một thuật toán có thể quét liên tiếp và tận dụng cache; thuật toán kia truy cập ngẫu nhiên, gây nhiều I/O hoặc cache miss.

**Câu 8.** Vì sao CSR thường hỗ trợ duyệt đồ thị tốt hơn danh sách liên kết rải rác?

**Gợi ý:** CSR lưu các láng giềng trong vùng mảng liên tiếp, giảm overhead con trỏ và tăng locality không gian.

