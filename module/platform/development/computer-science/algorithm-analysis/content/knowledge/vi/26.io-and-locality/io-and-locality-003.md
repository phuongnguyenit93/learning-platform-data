# Quét tuần tự và truy cập ngẫu nhiên nhìn từ số lần truyền khối

Khi dữ liệu lớn hơn bộ nhớ chính, thời gian chạy của thuật toán thường phụ thuộc mạnh vào cách dữ liệu được đọc từ bộ nhớ ngoài. Hai thuật toán có cùng số phép toán CPU có thể có thời gian thực tế rất khác nhau nếu một thuật toán đọc các phần tử liên tiếp còn thuật toán kia liên tục nhảy đến những vị trí xa nhau. Mô hình I/O đo chi phí này bằng số lần truyền khối giữa bộ nhớ ngoài và bộ nhớ trong.

Nếu một khối chứa \(B\) phần tử, quét tuần tự \(N\) phần tử liên tiếp cần khoảng \(N/B\) lần truyền khối. Truy cập ngẫu nhiên một phần tử ở mỗi vị trí có thể cần gần một lần truyền cho mỗi yêu cầu. Khi số yêu cầu lớn, khác biệt có thể xấp xỉ hệ số \(B\), chưa kể độ trễ định vị và tác động của cache. Vì vậy, tính cục bộ của dữ liệu là một phần quan trọng của phân tích thuật toán.

Bài học thuộc chương **I/O và tính cục bộ** của học phần phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán. Học phần kết hợp ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Sau bài học, người học có thể:

- Mô tả mô hình bộ nhớ ngoài với bộ nhớ trong \(M\) và khối truyền \(B\).
- Tính số lần truyền khối khi quét tuần tự một vùng dữ liệu.
- Ước lượng chi phí của các truy cập ngẫu nhiên và số khối phân biệt được chạm tới.
- Giải thích vai trò của cache, locality và bố trí dữ liệu.
- So sánh quét tuần tự với tìm kiếm hoặc truy vấn ngẫu nhiên.
- Phân tích lợi ích của gom nhóm và sắp xếp các yêu cầu truy cập.
- Đánh giá thuật toán theo cả CPU time, số I/O và độ trễ thực tế.

## 1. Vì sao cần mô hình I/O?

Trong mô hình RAM đơn giản, đọc một phần tử trong mảng thường được xem là thao tác có chi phí \(O(1)\). Giả định này phù hợp khi dữ liệu nằm trong bộ nhớ chính và thời gian truy cập được coi là đồng nhất.

Khi dữ liệu nằm trên SSD, đĩa cứng, hệ thống tệp từ xa hoặc thiết bị lưu trữ khác, một yêu cầu đọc nhỏ có thể khiến hệ thống phải truyền cả một khối dữ liệu. Chi phí để lấy khối đó có thể lớn hơn nhiều so với một phép cộng hoặc một phép so sánh trong CPU.

Ví dụ, một thuật toán xử lý một triệu bản ghi có thể:

- Đọc tuần tự toàn bộ tệp theo từng vùng liên tiếp.
- Đọc một triệu bản ghi bằng một triệu địa chỉ rải rác.

Cả hai cách đều xử lý một triệu bản ghi, nhưng số lần truy cập bộ nhớ ngoài có thể khác nhau rất lớn.

Mô hình I/O tách chi phí truyền dữ liệu khỏi số phép toán CPU để thấy rõ sự khác biệt này.

## 2. Mô hình bộ nhớ ngoài

Ta dùng hai tham số:

- \(M\): dung lượng bộ nhớ trong, tính theo số phần tử có thể giữ đồng thời.
- \(B\): kích thước một khối truyền, tính theo số phần tử liên tiếp trong khối.

Giả sử dữ liệu được lưu liên tục trong bộ nhớ ngoài. Khi thuật toán cần một phần tử, hệ thống chuyển cả khối chứa phần tử đó vào bộ nhớ trong. Một lần chuyển một khối giữa bộ nhớ ngoài và bộ nhớ trong được tính là một I/O.

Mô hình này thường được gọi là external-memory model hoặc mô hình I/O.

### 2.1. Các giả định cơ bản

Trong mô hình đơn giản:

- Bộ nhớ trong có thể giữ tối đa \(M\) phần tử.
- Mỗi lần đọc hoặc ghi truyền một khối gồm tối đa \(B\) phần tử.
- Dữ liệu trong bộ nhớ trong có thể được xử lý bằng CPU với chi phí RAM thông thường.
- Chi phí chính được đếm là số khối đọc hoặc ghi giữa hai cấp bộ nhớ.

Mô hình cơ bản thường giả định \(M\geq B\). Khi phân tích thuật toán cụ thể, cần nêu rõ dữ liệu được đọc, ghi hay cả hai.

### 2.2. Số khối của một tệp

Một tệp có \(N\) phần tử liên tiếp chiếm:

\[
D=\left\lceil\frac NB\right\rceil
\]

khối, giả sử mỗi khối chứa tối đa \(B\) phần tử.

Nếu \(N\) chia hết cho \(B\), có đúng \(N/B\) khối. Nếu không, khối cuối chỉ chứa phần tử còn lại.

Ví dụ, với \(N=10\,000\) phần tử và \(B=100\) phần tử mỗi khối:

\[
D=\left\lceil\frac{10\,000}{100}\right\rceil=100
\]

Tệp cần 100 khối để đọc toàn bộ.

## 3. Quét tuần tự

Quét tuần tự đọc các phần tử theo thứ tự địa chỉ tăng dần. Khi một khối được nạp vào bộ nhớ, thuật toán xử lý các phần tử trong khối đó rồi chuyển sang khối kế tiếp.

Mã giả:

~~~text
SEQUENTIAL-SCAN(file, N):
    open file
    while there are unread records:
        block = read next block
        for record in block:
            process(record)
    close file
~~~

Mỗi khối được đọc một lần. Với \(N\) phần tử liên tiếp:

\[
\boxed{
\operatorname{Scan}(N)=
\left\lceil\frac NB\right\rceil
=\Theta\left(1+\frac NB\right)
}
\]

Nếu \(N\) lớn hơn nhiều so với \(B\), thường viết gọn:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

Chi phí CPU để xử lý từng phần tử vẫn có thể là \(\Theta(N)\). Mô hình I/O chỉ nói rằng số lần truyền khối là \(\Theta(N/B)\).

### 3.1. Ví dụ

Một thuật toán tính tổng \(N=1\,000\,000\) số nguyên, với mỗi khối chứa \(B=4\,096\) số:

\[
\left\lceil\frac{1\,000\,000}{4\,096}\right\rceil
=245
\]

Thuật toán cần 245 lần đọc khối. CPU vẫn cộng một triệu số, nhưng chỉ có 245 lần chuyển khối theo mô hình.

### 3.2. Quét một đoạn con

Nếu cần đọc \(L\) phần tử liên tiếp bắt đầu tại một vị trí bất kỳ trong tệp, đoạn đó có thể cắt qua nhiều hơn \(\lceil L/B\rceil\) khối do điểm bắt đầu không trùng ranh giới khối.

Một cận trên đơn giản là:

\[
\left\lceil\frac LB\right\rceil+1
\]

khối. Số hạng cộng thêm 1 tính cho phần khối ở đầu đoạn. Nếu đoạn bắt đầu đúng ranh giới khối, chi phí là \(\lceil L/B\rceil\).

## 4. Truy cập ngẫu nhiên

Truy cập ngẫu nhiên (random access) xảy ra khi địa chỉ của phần tử tiếp theo không gần địa chỉ vừa truy cập. Ví dụ:

- Đọc một bản ghi theo chỉ số được lấy từ bảng tra cứu.
- Theo con trỏ từ nút này sang nút khác trong danh sách liên kết.
- Đọc các cạnh hoặc đỉnh được chọn từ một đồ thị lưu trên đĩa.
- Truy vấn các khóa nằm rải rác trong một tệp lớn.

Nếu mỗi yêu cầu chạm vào một khối chưa có trong bộ nhớ trong và không có tái sử dụng, \(q\) yêu cầu ngẫu nhiên có thể cần:

\[
\boxed{\operatorname{RandomIO}(q)=q}
\]

lần đọc khối.

Trong trường hợp xấu nhất, \(q\) yêu cầu có thể chạm \(q\) khối khác nhau. Nếu \(q=N\), chi phí có thể là \(N\) I/O, trong khi quét tuần tự cùng \(N\) phần tử chỉ cần khoảng \(N/B\) I/O.

### 4.1. So sánh cùng một lượng dữ liệu

Giả sử cần đọc \(N\) phần tử:

- Quét tuần tự: khoảng \(N/B\) lần truyền khối.
- Đọc ngẫu nhiên từng phần tử, mỗi phần tử ở một khối khác: \(N\) lần truyền khối.

Tỷ lệ số lần truyền:

\[
\frac{N}{N/B}=B
\]

Nếu \(B=256\), số lần truyền khối trong trường hợp ngẫu nhiên có thể lớn hơn khoảng 256 lần.

Đây là so sánh về số lần truyền khối. Trên thiết bị thật, tỷ lệ thời gian còn phụ thuộc độ trễ, hàng đợi, bộ điều khiển, cache và khả năng thực hiện I/O song song.

## 5. Nhiều yêu cầu ngẫu nhiên có thể chạm cùng một khối

Không phải mỗi yêu cầu ngẫu nhiên luôn cần một lần đọc khối mới. Nếu nhiều phần tử nằm trong cùng một khối, lần đọc đầu tiên có thể đưa cả khối vào cache hoặc bộ đệm. Những yêu cầu sau có thể được phục vụ từ bộ nhớ trong.

Giả sử tệp có \(D\) khối và mỗi yêu cầu chọn độc lập, đồng đều một trong \(D\) khối. Với \(q\) yêu cầu, kỳ vọng số khối phân biệt được chạm tới là:

\[
\boxed{
\mathbb E[U]
=D\left(1-\left(1-\frac1D\right)^q\right)
}
\]

Trong đó \(U\) là số khối phân biệt đã xuất hiện trong các yêu cầu.

### 5.1. Dẫn xuất công thức

Với mỗi khối \(j\), đặt biến chỉ báo:

\[
X_j=
\begin{cases}
1,&\text{nếu khối }j\text{ được yêu cầu ít nhất một lần}\\
0,&\text{nếu không}
\end{cases}
\]

Số khối phân biệt là:

\[
U=\sum_{j=1}^{D}X_j
\]

Xác suất một khối cụ thể không được chọn trong một yêu cầu là \(1-1/D\). Sau \(q\) yêu cầu độc lập:

\[
\Pr(X_j=0)=\left(1-\frac1D\right)^q
\]

Vì vậy:

\[
\mathbb E[X_j]
=1-\left(1-\frac1D\right)^q
\]

Theo tính tuyến tính của kỳ vọng:

\[
\mathbb E[U]
=\sum_{j=1}^{D}\mathbb E[X_j]
=D\left(1-\left(1-\frac1D\right)^q\right)
\]

Không cần giả định các biến chỉ báo \(X_j\) độc lập để cộng kỳ vọng.

### 5.2. Hai miền hành vi

Nếu \(q\ll D\), khai triển gần đúng cho:

\[
\mathbb E[U]\approx q
\]

Hầu hết yêu cầu chạm vào khối mới.

Nếu \(q\) lớn hơn nhiều so với \(D\), số khối phân biệt tiến gần \(D\). Khi mọi khối đã được đọc và còn nằm trong bộ nhớ, những yêu cầu lặp lại không cần truyền thêm khối.

Công thức này mô tả số khối phân biệt trong toàn bộ tập yêu cầu. Số I/O thực tế có thể lớn hơn nếu cache không đủ chỗ và một khối đã bị đẩy ra trước khi được yêu cầu lại.

## 6. Vai trò của bộ nhớ đệm và cache

Cache giữ lại các khối đã đọc để phục vụ những lần truy cập tiếp theo. Khi một yêu cầu nhắm tới khối đã có trong cache, đó là cache hit và không cần đọc khối từ cấp lưu trữ chậm hơn. Nếu khối chưa có, đó là cache miss và hệ thống phải nạp khối.

### 6.1. Working set

Working set là tập khối mà một giai đoạn thực thi sử dụng thường xuyên. Nếu working set có không quá \(C\) khối và cache có thể giữ \(C\) khối, sau giai đoạn nạp ban đầu, nhiều lần truy cập có thể trở thành cache hit.

Nếu working set lớn hơn cache, các khối có thể liên tục thay thế nhau. Thuật toán có thể đọc lại một khối nhiều lần dù tổng số khối phân biệt không lớn hơn quá nhiều.

### 6.2. Cache với truy cập đồng đều

Giả sử có \(D\) khối được truy cập độc lập và đồng đều, cache giữ \(C\) khối, với \(C<D\). Sau khi cache đã đầy và trong mô hình thay thế LRU, xác suất yêu cầu kế tiếp trúng một trong \(C\) khối đang giữ là:

\[
\Pr(\text{hit})=\frac CD
\]

Do đó xác suất miss là:

\[
\Pr(\text{miss})=1-\frac CD
\]

Với \(q\) yêu cầu sau giai đoạn làm nóng cache, số miss kỳ vọng là:

\[
q\left(1-\frac CD\right)
\]

trong mô hình truy cập độc lập đồng đều. Nếu phân bố truy cập lệch mạnh về một số khối nóng, tỷ lệ hit có thể cao hơn. Nếu truy cập theo mẫu phụ thuộc thời gian, cần mô hình riêng.

### 6.3. Cache không làm mọi truy cập ngẫu nhiên trở thành rẻ

Nếu mỗi yêu cầu chọn một khối mới và working set lớn hơn nhiều so với cache, tỷ lệ miss có thể gần 1. Cache giúp nhiều khi có tái sử dụng hoặc tính cục bộ; nó không thể tự tạo locality cho một chuỗi địa chỉ phân tán không lặp lại.

## 7. Tính cục bộ không gian và thời gian

Hai dạng locality thường được dùng để giải thích hiệu quả cache:

- **Locality không gian (spatial locality):** sau khi truy cập một địa chỉ, chương trình có khả năng truy cập các địa chỉ gần đó.
- **Locality thời gian (temporal locality):** chương trình có khả năng truy cập lại một địa chỉ hoặc khối vừa dùng trong khoảng thời gian gần.

Quét tuần tự có locality không gian cao: khi đọc một phần tử, các phần tử kế tiếp thường nằm trong cùng khối hoặc khối kế tiếp.

Vòng lặp xử lý lặp đi lặp lại một tập dữ liệu nhỏ có locality thời gian cao: các khối được giữ trong cache và tái sử dụng.

Một thuật toán truy cập con trỏ qua các nút phân tán trong bộ nhớ có thể có locality không gian thấp. Nếu các nút được truy cập lại, locality thời gian vẫn có thể giúp cache.

## 8. Bố trí dữ liệu ảnh hưởng số I/O

Cùng một cấu trúc logic có thể được lưu theo nhiều cách.

### 8.1. Mảng liên tục

Các phần tử của mảng nằm liên tiếp. Quét mảng tận dụng tốt mỗi khối được nạp vì có thể xử lý nhiều phần tử trong khối trước khi cần đọc khối kế tiếp.

### 8.2. Danh sách liên kết

Mỗi nút chứa con trỏ tới nút kế tiếp. Nếu các nút được cấp phát rải rác, việc đi qua danh sách có thể cần một lần nạp khối cho mỗi nút hoặc mỗi vài nút.

Nếu \(N\) nút nằm trên \(N\) khối khác nhau, duyệt danh sách có thể cần \(\Theta(N)\) I/O. Nếu các nút được cấp phát gần nhau, nhiều nút có thể cùng nằm trong một khối và số I/O giảm.

### 8.3. Mảng cấu trúc và mảng trường

Giả sử bản ghi gồm các trường id, timestamp, payload. Nếu một thuật toán chỉ quét timestamp, bố trí array-of-structures có thể đọc cả payload không cần thiết. Bố trí structure-of-arrays đặt các timestamp liên tiếp, giúp mỗi khối chứa nhiều giá trị mà thuật toán cần.

Việc chọn bố trí cần cân bằng các truy vấn khác nhau. Một cách lưu tốt cho quét một trường có thể kém phù hợp khi thường xuyên cần toàn bộ bản ghi.

## 9. Ví dụ: quét tệp so với tra cứu ngẫu nhiên

Giả sử một tệp có:

- \(N=10^8\) bản ghi.
- \(B=10^3\) bản ghi mỗi khối.
- \(D=10^5\) khối.

Nếu quét toàn bộ tệp:

\[
\operatorname{Scan}(N)=10^5\text{ I/O}
\]

Nếu cần đọc 100.000 bản ghi ngẫu nhiên, mỗi bản ghi ở một khối khác nhau và cache không có ích:

\[
\operatorname{RandomIO}(q)=10^5\text{ I/O}
\]

Hai cách có cùng số lần truyền khối trong ví dụ này, nhưng quét tuần tự đọc toàn bộ 100 triệu bản ghi, còn truy cập ngẫu nhiên chỉ lấy 100.000 bản ghi. Thời gian thực tế vẫn có thể khác vì quét tuần tự có mẫu truy cập liên tục và ít lần định vị hơn.

Nếu chỉ có \(q=1\,000\) yêu cầu ngẫu nhiên trên \(D=100\,000\) khối, số khối phân biệt kỳ vọng xấp xỉ 1.000. Quét toàn bộ tệp sẽ đọc nhiều khối hơn đáng kể. Trong trường hợp này, truy cập ngẫu nhiên có thể phù hợp hơn.

Không có quy tắc rằng quét tuần tự luôn tốt hơn. Cần so sánh số khối thực sự phải đọc, khả năng tái sử dụng, chi phí định vị và số phần tử cần xử lý.

## 10. Khi nào nên quét toàn bộ thay vì truy cập ngẫu nhiên?

Giả sử cần lấy \(q\) bản ghi từ tệp có \(D=\lceil N/B\rceil\) khối.

Một mô hình đơn giản:

- Truy cập ngẫu nhiên không có tái sử dụng: khoảng \(q\) lần đọc khối.
- Quét tuần tự toàn bộ: \(D\) lần đọc khối.

Nếu \(q\gg D\), quét toàn bộ có thể rẻ hơn về số I/O. Nếu \(q\ll D\), truy cập ngẫu nhiên có thể tránh đọc phần lớn dữ liệu.

Trong thực tế, cần điều chỉnh so sánh theo số khối phân biệt, cache hit, độ trễ định vị và việc các yêu cầu có thể được gom nhóm hay không.

## 11. Gom nhóm và sắp xếp yêu cầu truy cập

Giả sử ứng dụng cần đọc các bản ghi theo danh sách chỉ số ngẫu nhiên:

\[
q_1,q_2,\ldots,q_s
\]

Nếu thực hiện ngay theo thứ tự yêu cầu, hệ thống có thể nhảy qua lại giữa nhiều vùng của tệp.

Một chiến lược:

1. Tính số khối chứa từng yêu cầu.
2. Sắp xếp yêu cầu theo số khối.
3. Đọc từng khối một lần.
4. Trả các bản ghi theo yêu cầu.
5. Nếu phải giữ thứ tự đầu ra ban đầu, lưu chỉ số vị trí yêu cầu rồi sắp xếp lại hoặc ghi kết quả vào đúng vị trí.

Nếu danh sách yêu cầu vừa bộ nhớ, có thể sắp xếp trong RAM. Nếu lớn hơn bộ nhớ, cần tính chi phí sắp xếp ngoài (external sorting), thường có dạng:

\[
\operatorname{Sort}(s)
=\Theta\left(
\frac sB\log_{M/B}\frac sB
\right)
\]

trong mô hình I/O chuẩn, khi các tham số nằm trong miền áp dụng và bỏ qua các số hạng nhỏ.

Sau khi gom nhóm, số lần đọc dữ liệu chính có thể gần số khối phân biệt được yêu cầu, thay vì số yêu cầu. Tuy nhiên, lợi ích phải lớn hơn chi phí sắp xếp danh sách yêu cầu và khôi phục thứ tự đầu ra nếu cần.

## 12. Tìm kiếm nhị phân trên đĩa và B-tree

Một tệp đã sắp xếp có thể được tìm kiếm bằng binary search. Trên RAM, số lần so sánh là \(O(\log N)\). Nhưng nếu mỗi lần truy cập giữa mảng nằm ở một khối khác nhau, số I/O có thể là:

\[
O(\log_2 N)
\]

Mỗi bước có thể yêu cầu đọc một khối mới.

B-tree tận dụng một khối để lưu nhiều khóa và con trỏ. Mỗi nút có thể có bậc xấp xỉ \(B\) theo mô hình đơn giản, nên chiều cao cây là:

\[
O(\log_B N)
\]

Mỗi mức cần đọc một nút, thường tương ứng một I/O nếu nút không có trong cache. Vì vậy, tìm kiếm có cận:

\[
\boxed{O(\log_B N)\text{ I/O}}
\]

Đây là ví dụ về việc thiết kế cấu trúc dữ liệu theo kích thước khối thay vì chỉ tối ưu số phép so sánh trong RAM.

## 13. Quét tuần tự trong các thuật toán lớn

Nhiều thuật toán ngoài bộ nhớ cố gắng biến truy cập ngẫu nhiên thành các lượt quét lớn:

- Merge sort ngoài bộ nhớ tạo các run đã sắp xếp rồi trộn tuần tự.
- Join hai bảng đã sắp xếp có thể quét đồng thời hai đầu vào.
- Xử lý đồ thị theo tầng có thể gom các danh sách kề hoặc frontier thành vùng liên tục.
- Phân tích log thường quét tệp một lần và cập nhật trạng thái tổng hợp trong RAM.

Quét tuần tự thường hiệu quả vì mỗi khối được sử dụng gần như toàn bộ trước khi bị thay thế. Nếu thuật toán cần đọc cùng một tệp nhiều lượt, số I/O tăng theo số lượt:

\[
O\left(p\frac NB\right)
\]

với \(p\) lượt quét, bỏ qua số hạng khối đầu tiên và các chi phí phụ.

## 14. Chi phí I/O và chi phí CPU

Một mô hình tổng quát có thể tách:

\[
T_{\mathrm{total}}
=T_{\mathrm{CPU}}+T_{\mathrm{I/O}}
\]

Đây là cách viết khái niệm; khi I/O và CPU chồng lấp, thời gian thực tế không nhất thiết bằng tổng số học hai thành phần.

Một thuật toán có thể:

- Tốn nhiều CPU nhưng ít I/O.
- Tốn ít CPU nhưng nhiều I/O ngẫu nhiên.
- Dùng nhiều RAM để giảm số lần đọc lại.
- Dùng nhiều luồng I/O để che độ trễ thiết bị.

Trong mô hình I/O thuần túy, ta chỉ đếm số lần truyền khối. Khi đo trên hệ thống thật, nên ghi cả thời gian CPU, thời gian chờ I/O, số byte đọc/ghi, IOPS, độ trễ và tỷ lệ cache hit nếu có.

## 15. HDD, SSD và hệ thống lưu trữ từ xa

Mô hình truyền khối không mô tả mọi khác biệt phần cứng, nhưng giúp định hướng:

- **HDD:** truy cập ngẫu nhiên có thể tốn nhiều thời gian do đầu đọc phải định vị; quét tuần tự thường có lợi thế lớn.
- **SSD:** không có thời gian seek cơ học, nhưng truy cập ngẫu nhiên vẫn chịu chi phí trang, bộ điều khiển, hàng đợi và IOPS.
- **Lưu trữ mạng:** mỗi yêu cầu có thể chịu độ trễ mạng và chi phí giao thức; gom nhiều yêu cầu vào batch có thể giảm overhead.
- **Object storage:** đọc một vùng nhỏ có thể kéo theo request và đơn vị truyền tối thiểu lớn hơn; quét theo vùng thường hiệu quả hơn nhiều request nhỏ.

Vì vậy, không nên dùng một hệ số cố định để chuyển số I/O thành mili giây trên mọi thiết bị. Cần đo trên môi trường triển khai mục tiêu.

## 16. Bộ đệm và kích thước khối

Kích thước \(B\) ảnh hưởng số lần truyền:

\[
\operatorname{Scan}(N)=\left\lceil\frac NB\right\rceil
\]

Khi \(B\) tăng, số lần truyền khối cho một lượt quét giảm. Tuy nhiên, khối quá lớn có thể:

- Đọc nhiều dữ liệu không được sử dụng.
- Chiếm nhiều bộ nhớ đệm.
- Làm tăng độ trễ trước khi phần tử đầu tiên sẵn sàng.
- Giảm số yêu cầu độc lập có thể được xử lý đồng thời.

Một thuật toán ngoài bộ nhớ thường chọn kích thước buffer phù hợp với \(M\), \(B\) và cách truy cập. Nếu có nhiều luồng đọc, mỗi luồng cần buffer; tổng dung lượng buffer phải nằm trong ngân sách bộ nhớ trong.

## 17. Tính cục bộ trong cấu trúc dữ liệu

Một cấu trúc dữ liệu có thể được đánh giá theo số khối phải đọc cho các thao tác thường dùng:

| Cấu trúc hoặc cách bố trí | Mẫu truy cập | Tính cục bộ |
|---|---|---|
| Mảng liên tục | Quét theo chỉ số tăng | Không gian cao |
| Ma trận lưu theo hàng | Quét từng hàng | Không gian cao |
| Ma trận lưu theo hàng nhưng quét theo cột | Bước nhảy lớn giữa các hàng | Có thể thấp |
| Danh sách liên kết phân tán | Theo con trỏ | Thường thấp |
| B-tree | Đi qua nút chứa nhiều khóa | Giảm số mức I/O |
| Hash table ngoài bộ nhớ | Truy cập bucket theo khóa | Ngẫu nhiên, phụ thuộc phân bố và cache |

Ví dụ, với ma trận lưu theo hàng có \(R\) hàng và \(C\) cột, quét theo hàng đọc các phần tử liên tiếp. Quét theo cột có thể chạm một khối mới ở mỗi bước nếu khoảng cách giữa hai phần tử liên tiếp lớn hơn kích thước khối. Cùng \(RC\) phần tử nhưng số I/O có thể khác nhau.

## 18. Phân tích một thuật toán có truy cập hỗn hợp

Một thuật toán thực tế thường kết hợp quét và truy cập ngẫu nhiên. Ví dụ, xử lý \(N\) bản ghi tuần tự, nhưng với mỗi bản ghi cần tra cứu một mục trong bảng tham chiếu.

Một cận thô:

\[
T_{\mathrm{IO}}
=O\left(\frac NB+N\right)
=O(N)
\]

vì có thể có một truy cập ngẫu nhiên cho mỗi bản ghi. Cận này không cho thấy khả năng cache hoặc việc nhiều bản ghi cùng tra cứu một khối.

Nếu các khóa tra cứu được gom nhóm theo khối, số I/O tra cứu có thể giảm về số khối phân biệt được yêu cầu. Khi bảng tham chiếu có working set nằm trong RAM, sau lần nạp đầu, phần tra cứu có thể gần như không phát sinh thêm I/O.

Do đó, phân tích nên tách:

- I/O quét dữ liệu chính.
- I/O truy cập bảng tham chiếu.
- I/O ghi kết quả.
- Số khối được tái sử dụng trong cache.

## 19. Quy trình phân tích số lần truyền khối

Khi phân tích một thuật toán ngoài bộ nhớ, hãy thực hiện:

1. Xác định dữ liệu đầu vào có bao nhiêu phần tử \(N\).
2. Xác định kích thước khối \(B\) và dung lượng bộ nhớ \(M\).
3. Xác định vùng dữ liệu được lưu liên tục hay phân tán.
4. Liệt kê các lượt quét, truy cập ngẫu nhiên, đọc lặp và ghi.
5. Với mỗi lượt quét, tính số khối khoảng \(\lceil N/B\rceil\).
6. Với truy cập ngẫu nhiên, xác định số yêu cầu \(q\), số khối phân biệt và khả năng cache hit.
7. Tính chi phí của sắp xếp hoặc gom nhóm truy vấn nếu có.
8. Tách số I/O khỏi số phép toán CPU.
9. Xem xét working set có vừa bộ nhớ trong không.
10. Đối chiếu mô hình với benchmark trên thiết bị thật.

Không nên chỉ đếm số phần tử được xử lý. Cần đếm số khối được chuyển giữa các cấp bộ nhớ và xác định một khối có được tái sử dụng hay không.

## 20. Những lỗi thường gặp

- **Đồng nhất một lần đọc phần tử với một I/O.** Hệ thống thường truyền cả khối chứa phần tử đó.
- **Cho rằng mọi truy cập ngẫu nhiên cần một I/O mới.** Cache và nhiều yêu cầu cùng khối có thể giảm số lần đọc.
- **Cho rằng số khối phân biệt bằng số I/O trong mọi trường hợp.** Cache nhỏ có thể đẩy khối ra rồi phải nạp lại.
- **Bỏ qua chi phí CPU khi kết luận thời gian tổng thể.** Mô hình I/O chỉ đếm truyền khối.
- **Dùng \(\Theta(N/B)\) cho một chuỗi truy cập rải rác.** Cận này áp dụng cho vùng liên tiếp được quét, không phải mọi cách đọc \(N\) phần tử.
- **Quên khối đầu và khối cuối của đoạn con.** Điểm bắt đầu không thẳng ranh giới có thể cần thêm một khối.
- **Coi SSD không có vấn đề truy cập ngẫu nhiên.** SSD không có seek cơ học nhưng vẫn có overhead và giới hạn IOPS.
- **Không tính chi phí gom nhóm yêu cầu.** Sắp xếp hoặc batch truy vấn cũng tốn CPU, RAM hoặc I/O.
- **Không phân biệt số byte với số lần truyền khối.** Một khối cuối có thể chỉ chứa một phần dữ liệu nhưng vẫn tính một lần truyền.
- **Dùng kết quả mô hình làm thời gian thực tế chính xác.** Cần benchmark vì phần cứng, cache và tải hệ thống ảnh hưởng kết quả.

## 21. Bài tập tự luyện

**Bài 1.** Một tệp có \(N=2\,500\,000\) bản ghi, mỗi khối chứa \(B=5\,000\) bản ghi. Cần bao nhiêu I/O để quét toàn bộ tệp một lần?

**Gợi ý đáp án:**

\[
\left\lceil\frac{2\,500\,000}{5\,000}\right\rceil=500
\]

Vậy cần 500 lần đọc khối.

**Bài 2.** Một tệp có \(D=1\,000\) khối. Thực hiện \(q=100\) yêu cầu độc lập, mỗi yêu cầu chọn đều một khối. Viết công thức kỳ vọng số khối phân biệt được chạm tới và xấp xỉ giá trị.

**Gợi ý đáp án:**

\[
\mathbb E[U]
=1000\left(1-\left(1-\frac1{1000}\right)^{100}\right)
\]

Giá trị xấp xỉ 95,2 khối. Vì \(q\ll D\), kết quả gần 100 nhưng nhỏ hơn do một số yêu cầu trùng khối.

**Bài 3.** Một cache giữ \(C=200\) khối trong tập \(D=1\,000\) khối được truy cập độc lập đồng đều. Sau khi cache đầy, xác suất miss của yêu cầu tiếp theo theo mô hình là bao nhiêu?

**Gợi ý đáp án:**

\[
\Pr(\text{miss})=1-\frac{C}{D}
=1-\frac{200}{1000}=0,8
\]

Xác suất hit là 0,2.

**Bài 4.** Một tệp có \(N\) phần tử và khối chứa \(B\) phần tử. So sánh số I/O khi quét tuần tự toàn bộ với đọc từng phần tử ở \(N\) khối khác nhau.

**Gợi ý đáp án:** Quét tuần tự cần \(\lceil N/B\rceil=\Theta(N/B)\) I/O. Truy cập ngẫu nhiên đến \(N\) khối khác nhau cần \(N=\Theta(N)\) I/O nếu không có cache hoặc tái sử dụng. Tỷ lệ xấp xỉ \(B\).

## Kết luận

Mô hình I/O đo số lần truyền khối giữa bộ nhớ ngoài và bộ nhớ trong, với \(B\) phần tử trên một khối và \(M\) phần tử có thể giữ trong RAM. Quét tuần tự \(N\) phần tử cần \(\Theta(N/B)\) I/O vì mỗi khối được sử dụng liên tiếp; truy cập ngẫu nhiên có thể cần gần một I/O cho mỗi yêu cầu nếu các yêu cầu chạm các khối khác nhau. Cache và tính cục bộ thời gian giúp giảm số lần đọc lặp, còn tính cục bộ không gian giúp tận dụng phần dữ liệu nằm cạnh nhau trong cùng khối. Gom nhóm truy vấn, bố trí dữ liệu liên tục và cấu trúc như B-tree có thể giảm chi phí truyền khối. Khi đánh giá thuật toán, cần tách số I/O khỏi CPU time, tính cả chi phí cache, bộ đệm, ghi dữ liệu và đo trên phần cứng mục tiêu.
