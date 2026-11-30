# Vì sao số lần đọc trang có thể quan trọng hơn số phép so sánh

Khi dữ liệu nằm trọn trong RAM, ta thường đánh giá thuật toán bằng số phép so sánh, phép gán hoặc bước tính toán. Nhưng khi dữ liệu lớn hơn bộ nhớ chính và phải nằm trên SSD hoặc ổ đĩa, một thao tác đọc trang có thể tốn thời gian hơn rất nhiều phép so sánh trong CPU. Khi đó, câu hỏi quan trọng không chỉ là “cần bao nhiêu bước?” mà còn là “cần chuyển bao nhiêu trang dữ liệu giữa thiết bị lưu trữ và RAM, và các lần chuyển đó có tận dụng được tính tuần tự hay không?”.

Đây là lý do các cấu trúc dữ liệu ngoài bộ nhớ như B-tree và các thuật toán sắp xếp ngoài bộ nhớ được thiết kế để giảm số lần đọc/ghi trang. Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, việc chọn cấu trúc phù hợp luôn gắn với bất biến dữ liệu, thao tác cần hỗ trợ và chi phí thời gian, bộ nhớ. Khi dữ liệu không vừa RAM, số lần truyền trang trở thành một phần quan trọng của chi phí đó.

## 1. Hai bối cảnh chi phí khác nhau

### 1.1. Mô hình RAM

Trong mô hình RAM thông thường, ta giả định một phần tử có thể được truy cập trực tiếp trong bộ nhớ chính với chi phí gần như đồng nhất. Vì vậy, tìm kiếm nhị phân trên mảng đã sắp xếp có:

- \(O(\log N)\) phép so sánh.
- \(O(1)\) bộ nhớ phụ nếu cài đặt lặp.

Với dữ liệu nằm trong RAM, đây thường là một lựa chọn tốt cho truy vấn tìm một khóa.

### 1.2. Mô hình I/O ngoài bộ nhớ

Khi dữ liệu quá lớn để nằm trong RAM, hệ thống phải trao đổi dữ liệu theo từng khối. Khối dữ liệu được truyền thường gọi là **trang** (page) hoặc **block**. Mô hình I/O cơ bản dùng ba tham số:

| Ký hiệu | Ý nghĩa |
|---|---|
| \(N\) | Số phần tử của tập dữ liệu |
| \(M\) | Sức chứa của RAM hoặc bộ nhớ làm việc, đo bằng số phần tử |
| \(B\) | Số phần tử có thể chứa trong một trang dữ liệu |

Một lần chuyển một trang giữa bộ nhớ ngoài và RAM được tính là một **I/O**. Nếu dữ liệu có \(N\) phần tử được lưu liên tục, số trang cần đọc xấp xỉ:

\[
\left\lceil \frac{N}{B} \right\rceil.
\]

Mô hình này thường giả định \(N > M > B\), và các trang được căn chỉnh hợp lý. Thuật toán được đánh giá bằng số lần đọc/ghi trang, gọi là **độ phức tạp I/O** hoặc **I/O complexity**. Các phép tính trong RAM vẫn có chi phí, nhưng mô hình tập trung vào số lần chuyển khối vì đó thường là nút thắt của bài toán.

Thời gian thực tế có thể hình dung gần đúng bằng:

\[
T \approx I_{\text{random}}L_{\text{random}}
 + I_{\text{sequential}}L_{\text{sequential}}
 + \frac{\text{bytes transferred}}{\text{bandwidth}}
 + T_{\text{CPU}},
\]

trong đó \(I\) là số lần truy cập trang, \(L\) là chi phí khởi đầu của mỗi lần truy cập, còn \(T_{\text{CPU}}\) là thời gian xử lý trong RAM. Đây là mô hình giải thích, không phải công thức dự đoán chính xác cho mọi thiết bị. Bộ điều khiển lưu trữ, hệ điều hành, bộ đệm và tải hệ thống đều ảnh hưởng đến thời gian đo được.

Điểm quan trọng là một lần đọc ngẫu nhiên thường có chi phí khởi đầu đáng kể. Một lần đọc tuần tự có thể tận dụng việc thiết bị truyền nhiều trang liền nhau và cơ chế đọc trước (read-ahead). Vì vậy, cùng một số byte dữ liệu nhưng cách truy cập khác nhau có thể có thời gian rất khác.

## 2. Một trang chứa nhiều phần tử: vì sao điều đó thay đổi thuật toán?

Giả sử mỗi trang chứa \(B=256\) bản ghi. Khi đọc một trang, hệ thống đưa cả 256 bản ghi vào RAM. Nếu thuật toán chỉ dùng một bản ghi trong trang rồi nhảy đến một trang xa, phần lớn dữ liệu vừa đọc có thể không được tận dụng.

Ngược lại, nếu thuật toán xử lý liên tiếp nhiều bản ghi trong cùng trang trước khi chuyển sang trang kế tiếp, một lần I/O phục vụ được nhiều thao tác. Ta gọi đó là **tính cục bộ** (locality):

- **Cục bộ không gian:** các phần tử gần nhau được truy cập trong cùng một trang hoặc các trang liền kề.
- **Cục bộ thời gian:** một trang đã đọc có khả năng được dùng lại khi vẫn còn trong bộ đệm.

Một thuật toán tốt cho RAM chưa chắc tốt cho dữ liệu ngoài bộ nhớ. Thuật toán ngoài bộ nhớ thường tổ chức công việc thành các lượt đọc/ghi lớn, tuần tự, và cố gắng xử lý được nhiều dữ liệu mỗi lần trang được nạp.

## 3. Ví dụ: tìm kiếm nhị phân và B-tree

Giả sử có \(N=16\,000\,000\) khóa đã sắp xếp, mỗi trang chứa \(B=256\) khóa. Tập dữ liệu chiếm:

\[
\frac{16\,000\,000}{256}=62\,500\text{ trang}.
\]

### 3.1. Tìm kiếm nhị phân trên tệp phẳng

Tìm kiếm nhị phân cần khoảng:

\[
\lceil \log_2 N \rceil \approx 24
\]

phép so sánh. Nếu mảng nằm trên đĩa và các lần truy cập ở giữa đoạn tìm kiếm rơi vào những trang khác nhau, một truy vấn có thể cần gần 24 lần đọc trang ngẫu nhiên. Trong RAM, 24 phép so sánh là rất ít; trên thiết bị lưu trữ, 24 lần chờ trang có thể chi phối thời gian.

Một trang chứa nhiều khóa, nhưng tìm kiếm nhị phân trên tệp phẳng thường chỉ kiểm tra một khóa ở mỗi bước. Các khóa khác trong trang có thể không được dùng trong truy vấn đó.

### 3.2. B-tree gom nhiều khóa vào một nút

B-tree tận dụng kích thước trang bằng cách lưu nhiều khóa phân cách và con trỏ con trong cùng một nút. Một lần đọc nút có thể loại bỏ một phần lớn miền khóa. Nếu hệ số phân nhánh hiệu dụng là \(F\), chiều cao cây có bậc xấp xỉ:

\[
O(\log_F N).
\]

Ví dụ, nếu mỗi nút có thể dẫn đến khoảng 128 nhánh, ta có:

\[
\log_{128}(16\,000\,000) \approx 3.4.
\]

Do chiều cao là số nguyên, đường đi tìm kiếm cần khoảng 4 nút trong mô hình đơn giản. Mỗi nút nằm trong một trang, nên truy vấn có thể cần khoảng 4 lần đọc trang. Nút gốc hoặc các nút cấp cao thường được giữ trong bộ đệm, khiến số lần đọc thiết bị thực tế còn thấp hơn.

So sánh hai cách:

| Cách tổ chức | Số phép so sánh | I/O cho một truy vấn điểm (xấp xỉ) |
|---|---:|---:|
| Tìm kiếm nhị phân trên tệp phẳng | \(O(\log_2 N)\) | \(O(\log_2 N)\) lần đọc trang ngẫu nhiên |
| Tìm kiếm trong B-tree | \(O(\log N)\) tổng thể | \(O(\log_F N)\) lần đọc nút/trang |

B-tree không làm mất các phép so sánh; nó tổ chức chúng sao cho mỗi trang được đọc cung cấp nhiều thông tin hơn. Trong mỗi nút, CPU có thể dùng tìm kiếm nhị phân hoặc tìm kiếm tuyến tính trên các khóa đã nằm sẵn trong RAM. Số phép so sánh tổng thể vẫn có thể là \(O(\log N)\), nhưng số trang phải lấy từ bộ nhớ ngoài giảm nhờ hệ số phân nhánh lớn.

### 3.3. Khi nào quét tuần tự lại tốt hơn?

Nếu cần đọc và xử lý tất cả \(N\) bản ghi, quét tuần tự cần:

\[
\Theta(N/B)
\]

lần đọc trang, đồng thời thực hiện \(O(N)\) phép kiểm tra trong RAM. Với ví dụ trên, đó là 62.500 trang. Đây là nhiều trang hơn một truy vấn điểm bằng B-tree, nhưng quét tuần tự là cách hợp lý để xử lý toàn bộ dữ liệu: mọi bản ghi đều phải được xem xét ít nhất một lần.

Nếu cần trả về một đoạn liên tiếp gồm \(K\) bản ghi bắt đầu từ một khóa, B+ tree thường có chi phí:

\[
O(\log_F N + K/B)
\]

I/O: đi đến trang lá đầu tiên, rồi đọc các trang lá kế tiếp theo thứ tự. Ước lượng này giả định bản ghi nằm trong các trang lá hoặc được lưu gần nhau theo thứ tự khóa. Nếu lá chỉ chứa con trỏ đến các bản ghi phân tán ở nhiều trang dữ liệu, việc lấy bản ghi thật có thể phát sinh thêm I/O ngẫu nhiên. Vì thế B+ tree phù hợp với truy vấn theo khoảng, báo cáo theo thứ tự và duyệt dữ liệu có thứ tự, đặc biệt khi dữ liệu được tổ chức theo cùng thứ tự khóa.

Không nên so sánh trực tiếp “24 trang” với “62.500 trang” mà bỏ qua mục tiêu truy vấn. Một truy vấn điểm chỉ cần một kết quả; một lượt quét toàn bộ cần xem tất cả bản ghi. Thuật toán tốt là thuật toán phù hợp với lượng dữ liệu cần trả về và kiểu truy cập.

## 4. Quét tuần tự, truy cập ngẫu nhiên và bộ đệm

Hai thuật toán có thể đọc cùng một lượng dữ liệu nhưng có thời gian khác nhau:

- Quét tuần tự đọc trang 0, 1, 2, 3, ... theo thứ tự. Thiết bị và hệ điều hành thường có thể đọc trước nhiều trang.
- Truy cập ngẫu nhiên có thể nhảy từ trang 10 sang 50.000 rồi sang 700. Mỗi lần nhảy có thể cần một yêu cầu đọc riêng và làm giảm hiệu quả đọc trước.

Ví dụ, giả sử chương trình cần kiểm tra 1 triệu bản ghi. Nếu dữ liệu được lưu liên tục và chương trình xử lý lần lượt, nó có thể đọc từng trang một lần. Nếu danh sách liên kết lưu mỗi nút ở một vị trí rời rạc, việc đi theo con trỏ có thể gây một lần nạp trang cho mỗi nút hoặc mỗi nhóm nhỏ nút. Cả hai cách đều có thể thăm 1 triệu bản ghi, nhưng số trang được sử dụng hiệu quả và khả năng đọc trước rất khác nhau.

Trong hệ thống thực tế, không phải mọi thao tác đọc logic đều tạo ra I/O vật lý:

- Nếu trang đã có trong page cache của hệ điều hành hoặc buffer pool của cơ sở dữ liệu, thao tác đọc có thể được phục vụ từ RAM.
- Nếu chương trình vừa đọc một trang và tiếp tục dùng dữ liệu trong trang đó, không cần đọc lại thiết bị.
- Nếu hệ thống dự đoán đúng các trang tiếp theo, đọc trước có thể gộp nhiều truy cập tuần tự.
- Nếu bộ nhớ đệm quá nhỏ hoặc dữ liệu bị truy cập theo mẫu không có tính cục bộ, trang có thể bị đẩy ra trước khi được dùng lại.

Vì vậy, cần phân biệt số lần gọi thao tác đọc trong mã, số lần cache miss và số lần thiết bị thực sự phải đọc. Mô hình I/O trừu tượng thường đếm số lần chuyển khối giữa bộ nhớ ngoài và bộ nhớ làm việc; khi phân tích hệ thống thật, phải xác định tầng bộ đệm đang được đo.

## 5. Hệ quả khi lựa chọn cấu trúc dữ liệu

Khi dữ liệu lớn hơn RAM, cách bố trí dữ liệu có thể quan trọng ngang với thuật toán tìm kiếm.

### 5.1. Mảng đã sắp xếp

Mảng đã sắp xếp có ưu điểm lưu liên tục, tiết kiệm không gian và hỗ trợ quét tuần tự tốt. Tìm kiếm nhị phân có ít phép so sánh, nhưng truy cập các vị trí cách xa nhau có thể gây nhiều lần đọc trang ngẫu nhiên. Nếu cần truy vấn theo khoảng hoặc xử lý toàn bộ dữ liệu, việc đọc tuần tự các trang thường hiệu quả.

### 5.2. B-tree và B+ tree

B-tree lưu khóa và nhánh trong các nút có kích thước phù hợp với trang. B+ tree thường lưu bản ghi hoặc con trỏ bản ghi ở các nút lá, còn các nút trong lưu khóa phân cách; các lá có thể liên kết theo thứ tự. Thiết kế này giúp:

- Giảm chiều cao nhờ hệ số phân nhánh lớn.
- Giảm số trang phải đọc khi tìm kiếm một khóa.
- Duyệt các khóa liên tiếp bằng cách đọc các trang lá tuần tự.
- Hỗ trợ chèn và xóa bằng cách chia hoặc gộp nút, giữ các bất biến về thứ tự và mức cân bằng.

Đổi lại, cập nhật có thể phải ghi lại một số trang và duy trì cấu trúc cây. Kích thước khóa, con trỏ, bản ghi và mức lấp đầy nút ảnh hưởng đến hệ số phân nhánh thực tế.

### 5.3. Bảng băm ngoài bộ nhớ

Bảng băm có thể hỗ trợ tra cứu khóa trung bình nhanh, nhưng nếu mỗi lần tra cứu dẫn đến một bucket ở trang khác nhau thì nhiều truy vấn có thể tạo ra nhiều I/O ngẫu nhiên. Bảng băm mở rộng hoặc băm tuyến tính có thể chia dữ liệu thành các bucket và điều chỉnh cấu trúc khi bucket đầy. Các thiết kế này phù hợp với truy vấn bằng khóa bằng nhau; chúng thường không hỗ trợ truy vấn theo khoảng có thứ tự tốt như B+ tree.

### 5.4. Danh sách liên kết và bố trí tuần tự

Danh sách liên kết thuận tiện khi chèn/xóa nút đã biết vị trí, nhưng nếu các nút nằm rải rác trên thiết bị lưu trữ, duyệt danh sách có thể gây truy cập ngẫu nhiên liên tục. Với dữ liệu lớn, một mảng hoặc tệp tuần tự có thể tận dụng mỗi trang tốt hơn. Nếu cần cấu trúc liên kết, có thể gom nhiều bản ghi trong một trang và dùng chỉ số hoặc con trỏ theo trang để giảm số lần chuyển dữ liệu.

| Cấu trúc | Truy vấn phù hợp | Đặc điểm I/O cần lưu ý |
|---|---|---|
| Tệp/mảng tuần tự | Quét toàn bộ, xử lý theo lô | Ít I/O hơn nhờ đọc tuần tự, khoảng \(O(N/B)\) |
| Mảng đã sắp xếp | Tìm kiếm điểm, truy vấn khoảng | Binary search có thể tạo \(O(\log N)\) lần đọc trang ngẫu nhiên |
| B-tree/B+ tree | Tìm kiếm điểm và truy vấn khoảng | Khoảng \(O(\log_F N)\) I/O để đến khóa hoặc trang lá |
| Bảng băm ngoài bộ nhớ | Tra cứu bằng khóa bằng nhau | Có thể nhanh nếu bucket ít tràn trang; truy cập bucket thường ngẫu nhiên |
| Danh sách liên kết rời rạc | Chèn/xóa theo nút đã biết | Duyệt có thể kém vì phải nạp nhiều trang rời rạc |

Không có cấu trúc tốt nhất cho mọi loại truy vấn. Hãy bắt đầu từ mẫu truy cập: tìm một khóa, lấy một đoạn, quét toàn bộ, chèn/xóa thường xuyên hay kết hợp các thao tác.

## 6. Sắp xếp ngoài bộ nhớ: giảm số lượt đọc và ghi

Nếu \(N\) phần tử lớn hơn sức chứa RAM \(M\), không thể giữ toàn bộ dữ liệu trong bộ nhớ để dùng một thuật toán sắp xếp trong RAM. **External merge sort** giải quyết bằng cách chia công việc thành các lượt:

1. Đọc từng đoạn dữ liệu vừa RAM, sắp xếp đoạn đó trong RAM và ghi thành một run đã sắp xếp.
2. Đọc nhiều run cùng lúc, mỗi run có một bộ đệm đầu vào; dùng một hàng đợi ưu tiên trong RAM để chọn phần tử nhỏ nhất tiếp theo.
3. Ghi kết quả vào bộ đệm đầu ra và tuần tự ghi các trang đã đầy.
4. Lặp lại quá trình trộn cho đến khi chỉ còn một run đã sắp xếp.

Nếu RAM chứa \(M\) phần tử và mỗi trang chứa \(B\) phần tử, số run có thể tạo ban đầu xấp xỉ \(\lceil N/M \rceil\). Một lượt trộn có thể đọc khoảng \(M/B\) run cùng lúc, trừ chỗ cần dành cho bộ đệm đầu ra và cấu trúc điều khiển. Vì vậy, mỗi lượt trộn có thể giảm số run theo một hệ số lớn thay vì chỉ trộn hai run như merge sort đơn giản trong RAM.

Trong mô hình I/O chuẩn, chi phí sắp xếp ngoài bộ nhớ có dạng:

\[
\operatorname{Sort}(N)
= \Theta\!\left(
\frac{N}{B}\left(1+\log_{M/B}\frac{N}{B}\right)
\right)
\]

I/O, thường được viết gọn là:

\[
\operatorname{Sort}(N)
= \Theta\!\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right).
\]

Biểu thức này mô tả số lần chuyển trang trong mô hình lý tưởng với bộ đệm và cách trộn phù hợp. Nó cho thấy sức chứa RAM \(M\) có ảnh hưởng đến số lượt trộn: RAM càng lớn so với trang, càng nhiều run có thể được trộn cùng lúc, và số lượt đọc/ghi toàn bộ dữ liệu càng giảm.

Mỗi lượt trộn thường đọc và ghi gần như toàn bộ dữ liệu theo thứ tự. Điều này có thể nhanh hơn nhiều lần thực hiện các thao tác tìm kiếm ngẫu nhiên, dù tổng số phép so sánh trong RAM vẫn lớn. Thuật toán tối ưu I/O tổ chức công việc để mỗi trang được dùng hiệu quả trước khi bị thay thế.

## 7. Cách phân tích một thuật toán ngoài bộ nhớ

Khi đánh giá một giải pháp, có thể đi theo trình tự sau:

1. **Xác định dữ liệu:** có bao nhiêu bản ghi \(N\), kích thước mỗi bản ghi bao nhiêu byte, và một trang chứa được bao nhiêu bản ghi \(B\)?
2. **Xác định RAM dành cho tác vụ:** bộ nhớ làm việc \(M\) chứa được bao nhiêu trang hoặc bản ghi? Có phải chia sẻ với tiến trình khác hay không?
3. **Mô tả mẫu truy cập:** tuần tự, ngẫu nhiên, theo khoảng, theo khóa, hay lặp lại trên cùng một vùng?
4. **Đếm trang:** thuật toán đọc một trang bao nhiêu lần, ghi bao nhiêu lần, và có đọc lại trang đã dùng không?
5. **Đánh giá bộ đệm:** trang có thể được giữ lại trong RAM không? Có thể đọc trước hoặc gom nhiều yêu cầu thành một lượt không?
6. **Tính cả lượng dữ liệu kết quả:** nếu truy vấn trả về \(K\) bản ghi, ít nhất cũng phải chuyển lượng dữ liệu tương ứng với kết quả. Không thể kỳ vọng chi phí I/O nhỏ hơn lượng dữ liệu bắt buộc phải xuất ra.
7. **Đo trên hệ thống thật:** ghi nhận cache hit/miss, số byte đọc/ghi, độ trễ, thông lượng và thời gian CPU. Không suy ra thời gian thực tế chỉ từ số phép so sánh.

Ví dụ, nếu cần lọc mọi bản ghi trong tệp, một lượt quét tuần tự có chi phí khoảng \(N/B\) lần đọc trang. Dùng B-tree để tìm từng bản ghi riêng lẻ có thể tạo ra nhiều đường đi trên cây và nhiều lần đọc trang ngẫu nhiên. Dù B-tree tốt cho truy vấn chọn lọc, nó có thể không phải cách tốt nhất để xử lý toàn bộ dữ liệu.

## 8. Những nhầm lẫn thường gặp

- **“Ít phép so sánh hơn luôn nhanh hơn.”** Không đúng khi số phép so sánh ít hơn nhưng mỗi phép lại yêu cầu đọc một trang mới. Cần tính cả I/O và mẫu truy cập.
- **“Một lần đọc một bản ghi chỉ tốn một bản ghi.”** Thiết bị thường truyền cả trang. Nếu thuật toán chỉ dùng một phần tử trong trang, phần dữ liệu còn lại có thể bị lãng phí.
- **“Số lần đọc logic bằng số lần đọc đĩa.”** Trang có thể đã nằm trong cache, hoặc nhiều yêu cầu có thể được đọc trước/gộp lại. Cần nói rõ tầng nào đang được đếm.
- **“B-tree luôn nhanh hơn quét tuần tự.”** B-tree thường tốt cho tìm kiếm chọn lọc; quét tuần tự phù hợp khi phải đọc hầu hết hoặc toàn bộ bản ghi.
- **“Độ phức tạp I/O thay thế hoàn toàn độ phức tạp CPU.”** Mô hình I/O làm nổi bật chi phí truyền trang. Khi dữ liệu đã ở RAM, CPU, thuật toán nén, đồng bộ hóa và xử lý song song vẫn có thể là nút thắt.
- **“B là kích thước trang cố định cho mọi hệ thống.”** Kích thước trang và kích thước bản ghi phụ thuộc hệ thống lưu trữ, cơ sở dữ liệu và định dạng tệp. Phải dùng giá trị thực tế khi tính toán.

## 9. Ghi nhớ

Với dữ liệu nằm ngoài RAM, mỗi lần đọc hoặc ghi trang có thể đắt hơn nhiều phép so sánh trong CPU. Vì vậy, số phép so sánh không đủ để đánh giá thuật toán. Cần xem xét số lần chuyển trang, mức độ tuần tự hay ngẫu nhiên của truy cập, lượng dữ liệu được tận dụng trong mỗi trang và khả năng giữ trang trong bộ đệm.

Tìm kiếm nhị phân trên tệp phẳng có ít phép so sánh nhưng có thể tạo nhiều lần đọc trang ngẫu nhiên. B-tree giảm số trang phải đọc bằng cách đặt nhiều khóa và nhánh trong một nút phù hợp với trang. Quét tuần tự và external merge sort tận dụng truyền dữ liệu theo khối lớn, đặc biệt hiệu quả khi cần xử lý phần lớn hoặc toàn bộ tập dữ liệu.

Khi lựa chọn cấu trúc dữ liệu, hãy bắt đầu từ thao tác và mẫu truy cập thực tế. Với dữ liệu lớn, một cấu trúc có nhiều phép so sánh hơn nhưng tận dụng trang tốt hơn có thể hoàn thành công việc nhanh hơn vì nó giảm được chi phí truyền dữ liệu giữa bộ nhớ ngoài và RAM.
