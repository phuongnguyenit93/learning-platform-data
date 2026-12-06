# I/O và tính cục bộ

## Các tham số N, M, B trong mô hình bộ nhớ ngoài

Khi dữ liệu lớn hơn bộ nhớ chính, chi phí truy cập dữ liệu có thể chi phối thời gian chạy của thuật toán. Mô hình bộ nhớ ngoài (external-memory model) mô tả chi phí này bằng ba tham số:

- \(N\): số phần tử dữ liệu của đầu vào.
- \(M\): dung lượng bộ nhớ trong, tính theo cùng đơn vị phần tử.
- \(B\): số phần tử được chuyển trong một khối I/O.

Bộ xử lý làm việc trên dữ liệu đang nằm trong bộ nhớ trong. Dữ liệu còn lại ở bộ nhớ ngoài, chẳng hạn đĩa hoặc một tầng lưu trữ chậm hơn. Mỗi thao tác I/O chuyển một khối gồm B phần tử giữa hai tầng. Vì vậy, thuật toán thường được đánh giá bằng số lần chuyển khối, thay vì chỉ đếm số phép toán CPU.

Với một lần quét tuần tự N phần tử, số lần chuyển khối là xấp xỉ \(N/B\). Với sắp xếp ngoài, bộ nhớ M quyết định có thể tạo và giữ bao nhiêu đoạn dữ liệu trong RAM, còn tỷ lệ \(M/B\) quyết định có thể trộn bao nhiêu đoạn trong một lượt. Trong mô hình so sánh chuẩn, cận I/O điển hình là:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

\[
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

Các biểu thức này giải thích vì sao thuật toán có ít phép tính vẫn có thể chậm nếu truy cập dữ liệu rời rạc, và vì sao đọc hoặc ghi theo khối liên tiếp thường hiệu quả hơn truy cập từng phần tử ngẫu nhiên.

Bài học thuộc chương **I/O và tính cục bộ** của module COMPUTER_SCIENCE_ALGORITHM_ANALYSIS. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời kết hợp cận dưới, độ khó tính toán, thuật toán song song, chi phí I/O và đo thực nghiệm. Mô hình bộ nhớ ngoài bổ sung một góc nhìn cần thiết: ngoài số phép toán, phải đo dữ liệu được chuyển giữa các tầng bộ nhớ và cách thuật toán tận dụng mỗi khối đã nạp.

Sau bài học, người học có thể:

- Định nghĩa N, M và B trong mô hình bộ nhớ ngoài.
- Phân biệt kích thước dữ liệu, dung lượng RAM và kích thước khối I/O.
- Giải thích vì sao chi phí được tính bằng số lần chuyển khối.
- Suy ra chi phí quét tuần tự \(\Theta(N/B)\).
- Giải thích vai trò của M/B trong trộn nhiều đường.
- Thiết lập số lượt trộn và cận I/O của sắp xếp ngoài.
- Hiểu cận \(\Theta((N/B)\log_{M/B}(N/B))\) trong mô hình so sánh.
- Phân biệt truy cập tuần tự, truy cập ngẫu nhiên và tính cục bộ.
- Phân tích tìm kiếm trên B-tree và truy vấn phạm vi.
- Nhận biết các giả định, đơn vị đo và giới hạn của mô hình.
- Đánh giá ảnh hưởng riêng của N, M và B đến hiệu năng.

## 1. Vì sao cần mô hình bộ nhớ ngoài?

Một máy tính có nhiều tầng lưu trữ với tốc độ và dung lượng khác nhau. Thanh ghi và cache gần bộ xử lý thường rất nhanh nhưng nhỏ; RAM lớn hơn; SSD và đĩa có dung lượng lớn hơn nhưng việc truy cập có chi phí cao hơn.

Nếu toàn bộ dữ liệu nằm trong RAM, thời gian CPU và truy cập bộ nhớ trong thường là trọng tâm. Nếu dữ liệu lớn hơn RAM, thuật toán phải liên tục nạp và ghi dữ liệu giữa các tầng. Lúc này, thời gian chờ I/O có thể lớn hơn thời gian tính toán.

Ví dụ:

- Phân tích nhật ký có hàng tỷ bản ghi.
- Sắp xếp một tệp lớn hơn RAM.
- Xây dựng chỉ mục cho cơ sở dữ liệu.
- Ghép nhiều tệp dữ liệu đã sắp xếp.
- Quét tập dữ liệu khoa học trên ổ lưu trữ.
- Xử lý đồ thị lớn không thể giữ toàn bộ trong bộ nhớ chính.

Mô hình bộ nhớ ngoài trừu tượng hóa phần cứng thành bộ nhớ trong và bộ nhớ ngoài, rồi tính số khối dữ liệu cần chuyển.

### 1.1. Mô hình hai tầng

Ta xét hai vùng:

1. **Bộ nhớ trong:** chứa tối đa M phần tử dữ liệu; CPU có thể thao tác trực tiếp trên dữ liệu tại đây.
2. **Bộ nhớ ngoài:** chứa toàn bộ dữ liệu lớn; dữ liệu được chuyển vào hoặc ra bộ nhớ trong theo từng khối.

Một lần I/O đọc hoặc ghi một khối gồm B phần tử liên tiếp. Thuật toán không thể thao tác trực tiếp trên một phần tử đang ở bộ nhớ ngoài nếu chưa nạp khối chứa phần tử đó vào bộ nhớ trong.

Sơ đồ khái niệm:

    Bộ nhớ ngoài
    [khối 0][khối 1][khối 2][khối 3] ...
          |       đọc/ghi B phần tử
          v
    +-----------------------------+
    |       Bộ nhớ trong           |
    |   dung lượng tối đa M phần tử|
    +-----------------------------+
                  |
                  v
               Bộ xử lý

Mô hình này không mô tả mọi chi tiết của SSD, đĩa, cache hoặc hệ điều hành. Nó tập trung vào lượng dữ liệu được chuyển giữa hai tầng.

### 1.2. Đơn vị của N, M và B phải nhất quán

Trong bài học này, N, M và B được tính theo cùng một đơn vị, thường là từ máy hoặc bản ghi có kích thước cố định.

- Nếu một phần tử là một từ 64 bit, N là số từ, M là số từ RAM dành cho thuật toán và B là số từ trong một khối.
- Nếu một bản ghi có kích thước cố định, có thể dùng bản ghi làm đơn vị.
- Nếu bản ghi có độ dài biến đổi, cần quy đổi thành tổng số từ hoặc byte được lưu và chuyển.

Không nên dùng N tính bằng byte nhưng M tính bằng số bản ghi, hoặc B tính bằng số trang, rồi thay trực tiếp vào công thức mà không quy đổi.

### 1.3. Giả định cơ bản

Trong trường hợp dữ liệu ngoài bộ nhớ, thường xét:

\[
B\le M\le N
\]

và bộ nhớ đủ chỗ cho ít nhất một vài bộ đệm khối, chẳng hạn \(M\ge 2B\). Điều kiện này cho phép thuật toán giữ một khối đầu vào và một khối đầu ra khi truyền dữ liệu.

Các cận tiệm cận thường bỏ qua làm tròn và dùng giả định N, M, B đủ lớn. Khi cần tính chính xác, số khối là \(\lceil N/B\rceil\), số đoạn dữ liệu là \(\lceil N/M\rceil\), và số lượt trộn phải được làm tròn lên.

## 2. Ba tham số N, M, B

Ba tham số mô tả ba khía cạnh khác nhau của cùng một bài toán.

| Tham số | Ý nghĩa | Câu hỏi mà nó trả lời |
|---|---|---|
| N | Tổng số phần tử dữ liệu | Dữ liệu lớn đến đâu? |
| M | Số phần tử có thể giữ trong bộ nhớ trong | Một lần có thể xử lý bao nhiêu dữ liệu trong RAM? |
| B | Số phần tử trong một khối truyền | Mỗi lần I/O chuyển được bao nhiêu dữ liệu? |

### 2.1. N — kích thước dữ liệu

N là số phần tử cần xử lý. Trong mô hình chuẩn, ta thường giả sử mỗi phần tử chiếm một từ và có kích thước cố định.

N ảnh hưởng đến tổng lượng dữ liệu phải đọc, ghi hoặc sắp xếp. Nếu tăng gấp đôi N trong khi M và B không đổi, một lần quét cần xấp xỉ gấp đôi số khối.

### 2.2. M — dung lượng bộ nhớ trong

M là số phần tử dữ liệu có thể cùng tồn tại trong RAM dành cho thuật toán. Nó quyết định:

- Có thể nạp bao nhiêu phần tử một lần.
- Kích thước mỗi đoạn được sắp xếp trong RAM.
- Có thể giữ bao nhiêu bộ đệm đầu vào khi trộn.
- Bao nhiêu nút hoặc khối của cấu trúc dữ liệu có thể được giữ lại.

M lớn hơn giúp giảm số lần phải quay lại bộ nhớ ngoài, vì thuật toán có thể xử lý các đoạn lớn hơn và trộn nhiều đoạn hơn trong một lượt.

M không nhất thiết bằng tổng RAM vật lý. Khi phân tích một chương trình, phải trừ phần bộ nhớ dành cho hệ điều hành, tiến trình khác, mã chương trình, cấu trúc phụ và vùng đệm không thuộc thuật toán.

### 2.3. B — kích thước khối I/O

B là số phần tử được chuyển trong một lần đọc hoặc ghi khối. Đây là đơn vị nhỏ nhất mà mô hình tính một lần I/O.

Nếu cần một phần tử, hệ thống thường phải nạp cả khối chứa nó. Nếu thuật toán tiếp tục dùng các phần tử liền kề trong khối, chi phí nạp khối được chia sẻ cho nhiều thao tác.

B lớn giúp một lần I/O mang theo nhiều phần tử hơn. Nhưng với M cố định, B lớn cũng làm giảm số khối có thể giữ đồng thời trong RAM, vì số bộ đệm khối xấp xỉ M/B.

### 2.4. Tỷ lệ M/B

Tỷ lệ:

\[
\boxed{M/B}
\]

cho biết có thể giữ khoảng bao nhiêu khối trong bộ nhớ trong.

Trong sắp xếp ngoài, nếu mỗi luồng đầu vào cần một bộ đệm B phần tử và cần thêm một bộ đệm đầu ra, số luồng có thể trộn đồng thời có bậc:

\[
f=\Theta(M/B)
\]

f được gọi là hệ số trộn (fan-in). Đây là vai trò quan trọng nhất của M/B trong cận I/O sắp xếp.

### 2.5. Tỷ lệ N/B và N/M

Hai tỷ lệ khác cũng thường xuất hiện:

\[
N/B
\]

là số khối cần thiết để chứa toàn bộ dữ liệu, bỏ qua làm tròn.

\[
N/M
\]

là số đoạn có kích thước M cần để chia dữ liệu thành các phần vừa RAM.

Tóm lại:

- N/B đo lượng dữ liệu tính theo khối.
- N/M đo số đoạn ban đầu.
- M/B đo số đoạn có thể trộn cùng lúc.

## 3. Đếm chi phí I/O

Một lần chuyển khối được tính là một I/O. Cả đọc và ghi đều được tính.

Ví dụ, nếu thuật toán đọc một khối rồi ghi một khối, nó thực hiện hai I/O. Nếu đọc N phần tử theo tuần tự, số lần đọc là \(\lceil N/B\rceil\). Nếu ghi lại toàn bộ N phần tử, cần thêm \(\lceil N/B\rceil\) lần ghi.

### 3.1. Không đếm mỗi phần tử thành một I/O

Giả sử B=1024. Một lần đọc khối có thể đưa 1024 phần tử vào RAM. Nếu thuật toán xử lý cả 1024 phần tử đó trước khi nạp khối tiếp theo, ta chỉ tính một I/O đọc.

Nếu đếm mỗi phần tử thành một lần I/O, ta đã bỏ qua lợi ích của truyền theo khối và không còn dùng mô hình bộ nhớ ngoài.

### 3.2. Số lần chuyển khối khi quét

Với N phần tử được lưu liên tiếp, số khối cần đọc là:

\[
\left\lceil\frac NB\right\rceil
\]

Do đó:

\[
\boxed{\operatorname{Scan}(N)=\Theta(1+N/B)}
\]

Khi N≥B, có thể viết gọn:

\[
\operatorname{Scan}(N)=\Theta(N/B)
\]

Nếu thuật toán đọc dữ liệu rồi ghi kết quả có cùng kích thước, tổng số I/O vẫn là \(\Theta(N/B)\), chỉ khác hằng số.

### 3.3. CPU time và I/O time

Một thuật toán có thể có:

- Thời gian CPU: số phép tính thực hiện trong RAM.
- Chi phí I/O: số khối đọc và ghi.
- Bộ nhớ trong: số phần tử cần giữ đồng thời.
- Bộ nhớ ngoài: dung lượng lưu trữ dữ liệu và kết quả.

Trong mô hình I/O cổ điển, ta tối ưu số lần chuyển khối. Chi phí CPU trong RAM thường được xem là thứ cấp hoặc được phân tích riêng.

Nếu một thuật toán thực hiện O(N) phép tính CPU nhưng cần O(N) I/O ngẫu nhiên, nó có thể chậm hơn thuật toán thực hiện nhiều phép tính hơn nhưng chỉ cần O(N/B) I/O tuần tự.

### 3.4. I/O đọc và ghi

Có thể tách:

\[
I/O_{\text{total}}=I/O_{\text{read}}+I/O_{\text{write}}
\]

Trong nhiều cận tiệm cận, hai loại được cộng chung vì đều là chuyển khối. Trong hệ thống thật, đọc và ghi có thể có tốc độ, độ trễ và chi phí khác nhau; khi cần, phải báo cáo riêng.

## 4. Quét tuần tự và tính cục bộ

Quét tuần tự đọc các khối theo thứ tự liên tiếp. Khi một khối được nạp, thuật toán sử dụng nhiều phần tử bên trong khối trước khi chuyển sang khối kế tiếp.

Ví dụ:

    for i = 0 .. N-1:
        process(A[i])

Nếu A được lưu liên tục và bộ đệm đọc được quản lý tốt, dữ liệu được nạp theo từng khối. Số lần đọc là \(\lceil N/B\rceil\), còn số phép xử lý trong RAM là O(N).

### 4.1. Tính cục bộ không gian

Tính cục bộ không gian (spatial locality) có nghĩa là khi truy cập một vị trí, thuật toán có xu hướng sớm truy cập các vị trí gần đó.

Một khối chứa B phần tử liền kề tận dụng tính cục bộ không gian: nạp một lần rồi dùng nhiều phần tử.

Ví dụ, duyệt một mảng theo thứ tự chỉ số thường có tính cục bộ không gian tốt. Truy cập các phần tử theo một hoán vị ngẫu nhiên có thể không tận dụng được các phần tử khác trong khối.

### 4.2. Tính cục bộ thời gian

Tính cục bộ thời gian (temporal locality) là khả năng sử dụng lại dữ liệu đã nạp trong một khoảng thời gian ngắn.

Nếu thuật toán đọc một khối, xử lý nhiều lần trên dữ liệu đó rồi mới chuyển sang khối khác, khối có thể vẫn nằm trong RAM hoặc cache. Nếu quay lại dữ liệu sau khi nó đã bị đẩy ra, hệ thống có thể phải nạp lại.

### 4.3. Truy cập ngẫu nhiên

Giả sử thuật toán cần đọc một phần tử ở mỗi khối khác nhau. Nếu mỗi truy cập rơi vào một khối chưa có trong RAM, N truy cập có thể cần O(N) I/O.

Ngược lại, quét N phần tử liên tiếp chỉ cần O(N/B) I/O.

Đây là khác biệt có thể tạo ra hệ số B về số lần chuyển khối. Vì vậy, cấu trúc dữ liệu và thứ tự truy cập thường quan trọng không kém số phép tính.

### 4.4. Ví dụ so sánh

| Cách truy cập | Mẫu truy cập | Số I/O điển hình |
|---|---|---:|
| Quét liên tiếp N phần tử | Dùng hầu hết phần tử trong mỗi khối | \(\Theta(N/B)\) |
| Lấy một phần tử từ mỗi khối khác nhau | Mỗi lần chỉ dùng một phần tử của khối | Có thể \(\Theta(N)\) |
| Đọc lại một khối còn nằm trong RAM | Tái sử dụng dữ liệu đã nạp | Có thể không phát sinh I/O mới |
| Đọc lại khối đã bị loại khỏi RAM | Phải nạp lại khối | Thêm một I/O hoặc nhiều hơn |

Các cận phụ thuộc vào mẫu truy cập, cách thay thế khối và dung lượng M.

## 5. Vì sao M quyết định cách chia dữ liệu?

Nếu N≤M, toàn bộ dữ liệu có thể được giữ trong bộ nhớ trong sau khi nạp. Thuật toán có thể thực hiện phần lớn công việc mà không cần trao đổi nhiều lần với bộ nhớ ngoài.

Nếu N>M, dữ liệu phải được chia thành nhiều đoạn. M quyết định kích thước tối đa của mỗi đoạn có thể xử lý trong RAM.

### 5.1. Chia dữ liệu thành các đoạn vừa bộ nhớ

Giả sử dữ liệu có N phần tử. Chia thành các đoạn, mỗi đoạn có tối đa M phần tử:

\[
R=\left\lceil\frac NM\right\rceil
\]

R là số đoạn ban đầu.

Nếu mỗi đoạn được xử lý hoàn toàn trong RAM, thuật toán chỉ cần nạp đoạn đó, thực hiện tính toán và ghi kết quả ra ngoài. Cách này là nền tảng của nhiều thuật toán ngoài bộ nhớ.

### 5.2. Tăng M làm giảm số đoạn

Khi N và B cố định, tăng M làm giảm N/M. Với sắp xếp ngoài, số đoạn ban đầu ít hơn và số luồng có thể trộn đồng thời cũng tăng.

Nếu M tăng đủ để chứa toàn bộ dữ liệu, ta có thể sắp xếp trong RAM sau một lần đọc dữ liệu và ghi kết quả.

### 5.3. Không phải toàn bộ M đều dành cho dữ liệu chính

Một thuật toán thực tế cần RAM cho:

- Bộ đệm đọc.
- Bộ đệm ghi.
- Cấu trúc chỉ mục.
- Biến và ngăn xếp.
- Dữ liệu tạm.
- Mã và trạng thái của thuật toán.

Do đó, nếu dung lượng RAM thực tế là M, phần dung lượng có thể dùng cho các luồng dữ liệu có thể thấp hơn M. Khi thiết lập fan-in, cần trừ các vùng dành cho đầu ra và cấu trúc phụ.

## 6. Sắp xếp ngoài bộ nhớ

Sắp xếp ngoài (external sorting) là bài toán sắp xếp N phần tử khi N có thể lớn hơn M. Một thuật toán chuẩn là sắp xếp trộn nhiều đường (multiway external merge sort).

Ý tưởng:

1. Chia dữ liệu thành các đoạn vừa RAM.
2. Sắp xếp từng đoạn trong bộ nhớ trong.
3. Ghi mỗi đoạn đã sắp xếp thành một run ở bộ nhớ ngoài.
4. Trộn nhiều run cùng lúc.
5. Lặp lại đến khi chỉ còn một run đã sắp xếp.

### 6.1. Tạo các run ban đầu

Mỗi run chứa tối đa M phần tử. Số run là:

\[
R=\left\lceil\frac NM\right\rceil
\]

Với mỗi run:

- Đọc tối đa M phần tử, tương ứng khoảng M/B khối.
- Sắp xếp trong RAM.
- Ghi run đã sắp xếp ra bộ nhớ ngoài.

Tổng dữ liệu được đọc và ghi một lần, nên giai đoạn tạo run tốn:

\[
O(N/B)
\]

I/O đọc và O(N/B) I/O ghi, tổng vẫn là O(N/B).

### 6.2. Trộn nhiều run

Giả sử ta có R run đã sắp xếp. Một lần trộn có thể lấy một khối từ mỗi run, đồng thời giữ một khối đầu ra.

Nếu dùng khoảng một khối B phần tử cho mỗi run và một khối đầu ra, số run có thể trộn cùng lúc là:

\[
f=\Theta(M/B)
\]

Ta gọi f là fan-in. Mỗi lần trộn gom tối đa f run thành một run lớn hơn, vẫn được sắp xếp.

Thuật toán dùng hàng đợi ưu tiên hoặc cấu trúc tương đương trong RAM để chọn phần tử nhỏ nhất tiếp theo trong các khối đầu vào. Khi một khối cạn, nạp khối kế tiếp của run tương ứng.

### 6.3. Số lượt trộn

Mỗi lượt trộn giảm số run đi khoảng một hệ số f. Từ R run ban đầu, số lượt cần thiết là:

\[
P=\left\lceil\log_f R\right\rceil
\]

Thay \(R\approx N/M\) và \(f\approx M/B\):

\[
P=
O\left(
\log_{M/B}(N/M)
\right)
\]

Nếu R≤1, không cần lượt trộn.

### 6.4. Chi phí mỗi lượt

Trong một lượt trộn, mỗi phần tử được đọc từ run đầu vào và ghi vào run đầu ra đúng một lần. Vì vậy, mỗi lượt cần:

- O(N/B) I/O đọc.
- O(N/B) I/O ghi.

Tổng chi phí một lượt là O(N/B).

Cộng giai đoạn tạo run và P lượt trộn:

\[
O\left(
\frac NB\left(1+\log_{M/B}(N/M)\right)
\right)
\]

Do:

\[
\log_{M/B}(N/B)
=
1+\log_{M/B}(N/M)
\]

ta thường viết cận chuẩn:

\[
\boxed{
\operatorname{Sort}(N)=
O\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

Trong mô hình so sánh ngoài bộ nhớ chuẩn, đây cũng là cận tối ưu tiệm cận:

\[
\boxed{
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
}
\]

Cận này được hiểu trong miền dữ liệu ngoài bộ nhớ, với các giả định chuẩn về kích thước khối và bộ nhớ. Các trường hợp N≤M hoặc các mô hình sắp xếp đặc biệt cần được diễn giải riêng.

### 6.5. Sơ đồ sắp xếp ngoài

    Tệp N phần tử
          |
          v
    Chia thành R = ceil(N/M) đoạn
          |
          v
    Sắp xếp từng đoạn trong RAM
          |
          v
    Ghi R run đã sắp xếp
          |
          v
    Trộn tối đa f = Theta(M/B) run mỗi lượt
          |
          v
    Lặp khoảng log_f(R) lượt
          |
          v
    Một run cuối cùng đã sắp xếp

### 6.6. Vì sao fan-in M/B quan trọng?

Nếu chỉ trộn hai run mỗi lượt, số lượt có thể là \(\Theta(\log R)\). Nếu trộn f run mỗi lượt, số lượt giảm còn \(\Theta(\log_f R)\).

M càng lớn so với B, càng có thể giữ nhiều khối đầu vào đồng thời, nên fan-in tăng và số lượt trộn giảm.

Tuy nhiên, fan-in quá lớn có thể làm bộ đệm mỗi luồng quá nhỏ hoặc gây chi phí quản lý. Mô hình lý thuyết giả định có thể phân chia M thành các bộ đệm thích hợp; triển khai thực tế cần chọn kích thước bộ đệm phù hợp với hệ thống.

## 7. Cận I/O của quét và sắp xếp

Hai cận thường dùng làm mốc:

\[
\boxed{\operatorname{Scan}(N)=\Theta(N/B)}
\]

\[
\boxed{\operatorname{Sort}(N)=
\Theta((N/B)\log_{M/B}(N/B))}
\]

### 7.1. Cận dưới cho quét

Nếu thuật toán phải đọc mọi phần tử và mỗi lần I/O chỉ chuyển B phần tử, cần ít nhất:

\[
\left\lceil N/B\right\rceil
\]

lần đọc. Vì vậy, \(\Omega(N/B)\) là cận dưới cho bài toán buộc phải kiểm tra toàn bộ dữ liệu.

Một thuật toán quét tuần tự đạt cận này, nên tối ưu tiệm cận về số I/O.

### 7.2. Cận dưới cho sắp xếp so sánh

Trong mô hình so sánh ngoài bộ nhớ, sắp xếp phải phân biệt nhiều hoán vị thứ tự của N phần tử. Một lần nạp khối và xử lý trong M phần tử RAM chỉ cho phép một lượng hữu hạn thông tin về thứ tự được xử lý trước khi cần chuyển dữ liệu tiếp.

Kết quả cận dưới chuẩn cho sắp xếp so sánh có dạng:

\[
\Omega\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

Sắp xếp trộn nhiều đường đạt cùng bậc, nên là tối ưu tiệm cận trong mô hình này.

Cận này áp dụng cho sắp xếp so sánh tổng quát. Nếu khóa là số nguyên trong miền nhỏ hoặc có cấu trúc đặc biệt, thuật toán không dựa trên so sánh có thể có cận khác.

### 7.3. Tại sao sắp xếp đắt hơn quét?

Quét chỉ cần đọc dữ liệu theo thứ tự, trong khi sắp xếp phải tổ chức lại thứ tự giữa các phần tử. Khi dữ liệu không vừa RAM, thuật toán phải tạo run và trộn nhiều lượt.

Hệ số:

\[
\log_{M/B}(N/B)
\]

mô tả số lượt xử lý dữ liệu theo khối cần thiết trong cận chuẩn. Khi M/B tăng, logarit theo cơ số lớn hơn và số lượt giảm.

## 8. Ví dụ tính các tỷ lệ N/M, N/B và M/B

Giả sử một tập dữ liệu có:

- \(N=1\,000\,000\,000\) phần tử.
- \(M=1\,000\,000\) phần tử có thể giữ trong RAM.
- \(B=1\,000\) phần tử mỗi khối.

Ta có:

\[
N/B=1\,000\,000
\]

tức khoảng một triệu khối dữ liệu.

\[
N/M=1\,000
\]

tức cần khoảng một nghìn run ban đầu nếu mỗi run chứa một triệu phần tử.

\[
M/B=1\,000
\]

tức RAM có thể giữ khoảng một nghìn bộ đệm khối, trước khi trừ phần dành cho đầu ra và cấu trúc phụ.

Với fan-in xấp xỉ 1000, một lượt trộn có thể gom khoảng 1000 run. Ví dụ này cho thấy M/B quyết định khả năng trộn, còn N/M quyết định số run ban đầu.

### 8.1. Nếu tăng M lên mười lần

Giữ N và B không đổi, nếu M tăng lên 10.000.000 phần tử:

- N/M giảm từ 1000 xuống 100 run.
- M/B tăng từ 1000 lên 10.000 bộ đệm khối theo mô hình lý tưởng.
- Số lượt trộn không tăng và thường giảm.
- Số khối phải đọc để quét toàn bộ N vẫn xấp xỉ N/B.

Tăng RAM cải thiện khả năng giữ và trộn dữ liệu, nhưng không thay đổi tổng số phần tử phải đọc trong một lần quét.

### 8.2. Nếu tăng B lên mười lần

Giữ N và M không đổi, nếu B tăng từ 1000 lên 10.000 phần tử:

- N/B giảm mười lần, nên số khối quét giảm.
- M/B giảm mười lần, nên số bộ đệm khối đồng thời giảm.
- Số lượt trộn có thể tăng vì fan-in nhỏ hơn.
- Lượng dữ liệu được chuyển mỗi lần I/O tăng.

Tác động tổng thể đến sắp xếp phụ thuộc đồng thời vào N/B và M/B. Không nên kết luận B càng lớn thì mọi thuật toán đều nhanh hơn mà không xét công thức I/O và đặc điểm thiết bị.

### 8.3. Nếu tăng N

Giữ M và B không đổi:

- Số khối N/B tăng tuyến tính.
- Số run N/M tăng tuyến tính.
- Số lượt trộn tăng theo logarit của số run.
- Chi phí quét tăng tuyến tính theo N/B.
- Chi phí sắp xếp tăng thêm hệ số số lượt trộn.

Đây là lý do sắp xếp ngoài có tốc độ tăng cao hơn một lần quét tuần tự.

## 9. Tìm kiếm và cấu trúc dữ liệu theo khối

Mô hình N, M, B cũng giải thích cách thiết kế cấu trúc dữ liệu để giảm I/O.

### 9.1. Tìm kiếm tuần tự

Nếu dữ liệu chưa được sắp xếp và cần kiểm tra mọi phần tử, tìm kiếm tuần tự có thể phải đọc:

\[
\Theta(N/B)
\]

khối trong trường hợp xấu nhất.

### 9.2. B-tree

B-tree tổ chức khóa thành các nút có kích thước gần một khối. Mỗi nút chứa nhiều khóa và con trỏ đến các nút con.

Nếu một nút chứa \(\Theta(B)\) khóa và con trỏ, hệ số phân nhánh có bậc B. Chiều cao cây có bậc:

\[
\Theta(\log_B N)
\]

Một tìm kiếm khóa đơn đi qua một nút ở mỗi mức, nên cần:

\[
O(\log_B N)
\]

I/O trong trường hợp xấu nhất, nếu các nút chưa được cache.

### 9.3. Truy vấn phạm vi

Giả sử cần lấy K phần tử liên tiếp theo thứ tự khóa sau khi tìm vị trí bắt đầu.

Chi phí gồm:

1. Đi xuống cây để tìm vị trí đầu: \(O(\log_B N)\) I/O.
2. Đọc các khối chứa K phần tử kết quả: \(O(K/B)\) I/O.

Do đó:

\[
\boxed{
O(\log_B N+K/B)
}
\]

Nếu kết quả rất lớn, thành phần K/B chi phối. Đây là lợi ích của việc lưu dữ liệu theo thứ tự và đọc tuần tự sau bước định vị ban đầu.

### 9.4. Cache các nút trên cao

Nếu các nút gần gốc của B-tree được giữ trong RAM, mỗi truy vấn không cần đọc lại chúng từ bộ nhớ ngoài. Mô hình cơ bản thường tính chiều cao đầy đủ để có cận đơn giản; hệ thống thực tế có thể giảm I/O nhờ cache.

M quyết định có thể giữ bao nhiêu nút thường dùng. B quyết định số khóa mỗi nút và độ phân nhánh.

## 10. Sắp xếp, quét và tìm kiếm: chọn thao tác theo mẫu dữ liệu

Các thao tác khác nhau có chi phí I/O khác nhau.

| Tác vụ | Cận I/O điển hình | Vai trò của tham số |
|---|---|---|
| Quét toàn bộ N phần tử | \(\Theta(N/B)\) | N quyết định lượng dữ liệu; B quyết định số khối |
| Sắp xếp ngoài | \(\Theta((N/B)\log_{M/B}(N/B))\) | M/B quyết định fan-in và số lượt |
| Tìm kiếm B-tree | \(O(\log_B N)\) | B quyết định hệ số phân nhánh |
| Truy vấn phạm vi K phần tử | \(O(\log_B N+K/B)\) | B gom nhiều phần tử kết quả vào mỗi khối |
| Đọc ngẫu nhiên nhiều khối | Có thể \(\Theta(N)\) I/O | Tính cục bộ và M ảnh hưởng số khối phải nạp lại |

Các cận là mô hình hóa điển hình. Cấu trúc dữ liệu, cache, kích thước bản ghi và thứ tự truy cập có thể làm thay đổi hằng số hoặc cận cho một tác vụ cụ thể.

## 11. Mô hình bộ nhớ ngoài và cache của CPU

Mô hình N, M, B ban đầu thường mô tả một tầng bộ nhớ ngoài, nhưng ý tưởng khối cũng xuất hiện ở cache CPU.

- N là lượng dữ liệu của thuật toán.
- M có thể là dung lượng cache hoặc bộ nhớ nhanh được xét.
- B là kích thước cache line hoặc khối truyền.

Nếu dữ liệu vừa trong cache, các lần truy cập sau có thể không phải đi đến RAM. Nếu thuật toán truy cập dữ liệu tuần tự, cache line được tận dụng tốt. Nếu truy cập ngẫu nhiên, mỗi cache line có thể chỉ cung cấp một phần tử cần thiết.

### 11.1. Nhiều tầng bộ nhớ

Máy tính thực tế có thể có nhiều tầng:

    Thanh ghi
       |
    Cache L1
       |
    Cache L2
       |
    Cache L3
       |
    RAM
       |
    SSD / đĩa

Mỗi tầng có dung lượng, kích thước khối và chi phí truy cập khác nhau. Có thể áp dụng ý tưởng của mô hình bộ nhớ ngoài cho từng cặp tầng, nhưng cần chọn M và B phù hợp với tầng đang phân tích.

### 11.2. Cache-aware

Thuật toán cache-aware biết kích thước M và B, rồi chọn kích thước khối, số luồng hoặc cấu trúc dữ liệu dựa trên các tham số này.

Ví dụ, sắp xếp ngoài chọn fan-in theo M/B để phân bổ bộ đệm cho các run.

### 11.3. Cache-oblivious

Thuật toán cache-oblivious không dùng trực tiếp giá trị M và B trong mã thuật toán. Nó được thiết kế sao cho có tính cục bộ tốt trên nhiều kích thước khối và dung lượng cache.

Một thuật toán cache-oblivious vẫn được phân tích bằng M và B; điểm khác là thuật toán không cần biết trước các giá trị đó để chạy.

## 12. Giới hạn và giả định của mô hình

Mô hình N, M, B rất hữu ích nhưng đơn giản hóa nhiều đặc điểm phần cứng.

### 12.1. I/O có chi phí đồng nhất

Mô hình cơ bản xem mỗi lần đọc hoặc ghi một khối có cùng chi phí. Thiết bị thật có thể có:

- Độ trễ khởi động khác nhau.
- Tốc độ truyền tuần tự và ngẫu nhiên khác nhau.
- Hàng đợi I/O và truy cập song song.
- Chi phí ghi, flush và đồng bộ khác nhau.

Vì vậy, hai thuật toán có cùng số I/O vẫn có thể có thời gian thực tế khác nhau.

### 12.2. Bỏ qua CPU trong bộ nhớ trong

Mô hình I/O cổ điển tập trung vào số khối chuyển. Một thuật toán có thể đạt cận I/O tối ưu nhưng thực hiện nhiều phép tính CPU hoặc dùng cấu trúc dữ liệu RAM phức tạp.

Nên báo cáo thêm thời gian CPU nếu phần tính toán trong RAM đáng kể.

### 12.3. Giả định phần tử có kích thước cố định

Nếu một bản ghi dài biến đổi, B không còn đơn giản là số bản ghi cố định mỗi khối. Cần quy đổi dữ liệu thành byte hoặc từ máy, rồi tính số khối theo kích thước thực tế.

### 12.4. Bộ nhớ dùng được có thể nhỏ hơn M

M là dung lượng bộ nhớ mà thuật toán thực sự có thể sử dụng. Nếu hệ điều hành, cache khác hoặc tiến trình khác chiếm RAM, dung lượng còn lại giảm. Điều này có thể làm fan-in thấp hơn và tăng số lượt trộn.

### 12.5. Điều kiện tall-cache

Một số thuật toán và cận trong mô hình bộ nhớ ngoài dùng giả định tall-cache:

\[
M=\Omega(B^2)
\]

Nghĩa là bộ nhớ trong đủ lớn so với bình phương kích thước khối. Giả định này giúp bảo đảm một số cấu trúc và thuật toán đạt cận tối ưu gọn hơn.

Không phải mọi kết quả I/O đều cần tall-cache. Khi sử dụng một định lý hoặc thuật toán cụ thể, phải kiểm tra đúng điều kiện của kết quả đó, thay vì tự động áp dụng giả định này cho mọi bài toán.

### 12.6. Dữ liệu có thể đã nằm trong RAM

Nếu đầu vào đã được nạp vào RAM trước khi bắt đầu đo, số I/O của phần thuật toán có thể không tính lần đọc ban đầu. Khi so sánh hai thuật toán, phải thống nhất phạm vi đo: có tính nạp dữ liệu, ghi kết quả và flush hay không.

## 13. Quy trình phân tích một thuật toán theo N, M, B

Khi đánh giá một thuật toán trên dữ liệu lớn, có thể thực hiện các bước sau:

1. **Xác định N.** Đếm số phần tử hoặc tổng số từ/byte cần xử lý.
2. **Xác định M.** Đo dung lượng bộ nhớ trong thực sự dành cho thuật toán.
3. **Xác định B.** Dùng kích thước khối truyền phù hợp với tầng bộ nhớ đang xét.
4. **Kiểm tra đơn vị.** Bảo đảm N, M và B dùng cùng đơn vị.
5. **Đếm số khối dữ liệu.** Tính xấp xỉ N/B.
6. **Mô tả thứ tự truy cập.** Xác định truy cập tuần tự, theo khối hay ngẫu nhiên.
7. **Xác định khả năng giữ dữ liệu.** Ước lượng bao nhiêu khối có thể cùng nằm trong RAM.
8. **Tính số lượt xử lý.** Với sắp xếp, tính số run N/M và fan-in M/B.
9. **Đếm đọc và ghi.** Tách hai loại nếu chúng có chi phí khác nhau.
10. **Phân tích CPU riêng.** Không gộp số phép tính CPU vào số I/O.
11. **Nêu giả định.** Chẳng hạn N≥M≥2B hoặc giả định tall-cache khi cần.
12. **Đối chiếu thực nghiệm.** Đo số khối, byte đọc/ghi, cache miss và thời gian thực tế.

## 14. Ví dụ phân tích một lượt quét và sắp xếp

Giả sử một ứng dụng phân tích N bản ghi nhật ký. Mỗi bản ghi được biểu diễn bằng một số cố định từ máy. RAM có thể chứa M bản ghi, và một khối I/O chứa B bản ghi.

### 14.1. Quét để đếm số bản ghi thỏa điều kiện

Thuật toán đọc từng khối, kiểm tra B bản ghi trong RAM rồi chuyển sang khối kế tiếp.

- Số khối đọc: \(\lceil N/B\rceil\).
- Số phép kiểm tra: N.
- Bộ nhớ phụ: một hoặc một vài khối.
- Chi phí I/O: \(\Theta(N/B)\).
- Chi phí CPU: O(N), nếu mỗi bản ghi kiểm tra trong thời gian hằng số.

### 14.2. Sắp xếp bản ghi theo thời gian

Nếu N>M, ta tạo khoảng \(\lceil N/M\rceil\) run. Mỗi run được sắp xếp trong RAM và ghi ra ngoài. Sau đó trộn tối đa khoảng \(\Theta(M/B)\) run trong một lượt.

Số lượt trộn:

\[
O\left(\log_{M/B}(N/M)\right)
\]

Tổng số I/O:

\[
O\left(
\frac NB
\left(1+\log_{M/B}(N/M)\right)
\right)
\]

Đây là chi phí cao hơn quét vì cần nhiều lượt đọc và ghi để sắp xếp thứ tự toàn cục.

### 14.3. Tìm tất cả bản ghi trong một khoảng thời gian

Nếu dữ liệu đã được sắp xếp và có chỉ mục B-tree:

- Tìm vị trí đầu khoảng bằng O(log_B N) I/O.
- Đọc các bản ghi liên tiếp trong khoảng K phần tử bằng O(K/B) I/O.

Tổng:

\[
O(\log_B N+K/B)
\]

Nếu K lớn, chi phí gần với một lần quét phần dữ liệu kết quả.

## 15. Những lỗi thường gặp

1. **Nhầm N với M.** N là lượng dữ liệu; M là dung lượng bộ nhớ trong.
2. **Nhầm M với B.** M là số phần tử có thể giữ trong RAM; B là số phần tử mỗi khối I/O.
3. **Không thống nhất đơn vị.** N tính bằng byte nhưng M và B tính bằng bản ghi sẽ làm công thức sai.
4. **Đếm mỗi phần tử thành một I/O.** Mô hình tính một lần chuyển cả khối B phần tử.
5. **Bỏ qua ghi dữ liệu.** Thuật toán tạo tệp kết quả phải tính cả I/O ghi.
6. **Cho rằng quét và sắp xếp có cùng chi phí.** Quét cần \(\Theta(N/B)\); sắp xếp ngoài cần thêm các lượt trộn.
7. **Không tính fan-in.** Số run trộn được cùng lúc phụ thuộc M/B.
8. **Dùng logarit sai cơ số.** Số lượt trộn phụ thuộc \(\log_{M/B}(N/M)\), không phải mặc nhiên \(\log_2 N\).
9. **Bỏ qua bộ đệm đầu ra.** Một phần M phải dành cho ghi kết quả và cấu trúc phụ.
10. **Cho rằng tăng B luôn cải thiện mọi thuật toán.** B lớn giảm số khối quét nhưng cũng giảm M/B nếu M không đổi.
11. **Cho rằng dữ liệu vừa RAM nghĩa là không có I/O.** Nếu tệp bắt đầu ở bộ nhớ ngoài, vẫn phải tính lần nạp đầu vào khi phạm vi đo bao gồm nó.
12. **Bỏ qua thứ tự truy cập.** Truy cập tuần tự tận dụng mỗi khối tốt hơn truy cập ngẫu nhiên.
13. **Nhầm I/O với thời gian CPU.** Số lần chuyển khối và số phép tính là hai đại lượng riêng.
14. **Áp dụng cận sắp xếp so sánh cho mọi miền khóa.** Thuật toán số nguyên hoặc miền khóa đặc biệt có thể dùng mô hình khác.
15. **Áp dụng tall-cache cho mọi kết quả.** Phải kiểm tra giả định cụ thể của định lý đang dùng.
16. **Không nêu phạm vi đo.** Cần nói rõ có tính nạp đầu vào, ghi đầu ra và cache warm-up hay không.

## 16. Bài tập tự kiểm tra

### Bài 1: Ý nghĩa tham số

Trong mô hình bộ nhớ ngoài, N, M và B lần lượt biểu thị gì?

**Đáp án:**

N là số phần tử dữ liệu; M là dung lượng bộ nhớ trong tính theo số phần tử; B là số phần tử được chuyển trong một khối I/O.

### Bài 2: Số khối khi quét

Một tệp có N=1.000.000 phần tử, mỗi khối chứa B=1.000 phần tử. Cần bao nhiêu lần đọc khối để quét toàn bộ tệp?

**Đáp án:**

\[
N/B=1.000.000/1.000=1.000
\]

Cần khoảng 1.000 lần đọc khối.

### Bài 3: Cận quét tuần tự

Vì sao quét tuần tự N phần tử có chi phí \(\Theta(N/B)\) I/O?

**Đáp án:**

Mỗi lần chuyển khối mang B phần tử. Cần khoảng N/B khối để đọc hết dữ liệu; thuật toán đọc từng khối một lần nên đạt cận này.

### Bài 4: Vai trò của M/B

Nếu M=1.000.000 phần tử và B=1.000 phần tử mỗi khối, có thể giữ khoảng bao nhiêu khối trong RAM?

**Đáp án:**

\[
M/B=1.000
\]

Khoảng 1.000 khối, trước khi trừ vùng dành cho đầu ra và cấu trúc phụ.

### Bài 5: Số run ban đầu

Một tệp có N phần tử, mỗi run chứa M phần tử. Có bao nhiêu run ban đầu?

**Đáp án:**

\[
R=\lceil N/M\rceil
\]

### Bài 6: Fan-in

Vì sao sắp xếp trộn nhiều đường có fan-in \(\Theta(M/B)\)?

**Đáp án:**

Mỗi run đầu vào cần một bộ đệm khoảng B phần tử; cần thêm bộ đệm đầu ra. Với M phần tử RAM, có thể duy trì số bộ đệm đầu vào có bậc M/B.

### Bài 7: Số lượt trộn

Có R run và mỗi lượt trộn tối đa f run. Số lượt cần thiết có bậc bao nhiêu?

**Đáp án:**

\[
\lceil\log_f R\rceil
\]

vì mỗi lượt giảm số run theo hệ số xấp xỉ f.

### Bài 8: Cận sắp xếp ngoài

Viết cận I/O chuẩn của sắp xếp so sánh N phần tử.

**Đáp án:**

\[
\Theta\left(\frac NB\log_{M/B}\frac NB\right)
\]

trong miền và giả định chuẩn của mô hình sắp xếp ngoài.

### Bài 9: Tác động tăng M

Giữ N và B cố định, tăng M ảnh hưởng thế nào đến sắp xếp ngoài?

**Đáp án:**

N/M giảm nên có ít run ban đầu hơn; M/B tăng nên có thể trộn nhiều run hơn mỗi lượt. Số lượt trộn thường giảm. Số khối cần quét toàn bộ N vẫn xấp xỉ N/B.

### Bài 10: Tác động tăng B

Giữ N và M cố định, tăng B có hai tác động nào?

**Đáp án:**

N/B giảm nên một lần quét cần ít khối hơn; M/B cũng giảm nên fan-in trộn có thể nhỏ hơn. Phải xét cả hai tác động khi đánh giá sắp xếp.

### Bài 11: Tính cục bộ không gian

Duyệt mảng liên tiếp tận dụng tính cục bộ nào?

**Đáp án:**

Tính cục bộ không gian: các phần tử gần nhau được sử dụng liên tiếp sau khi một khối chứa chúng được nạp.

### Bài 12: Tính cục bộ thời gian

Một thuật toán đọc khối dữ liệu và dùng lại khối đó nhiều lần trước khi chuyển sang khối khác tận dụng tính cục bộ nào?

**Đáp án:**

Tính cục bộ thời gian, vì dữ liệu vừa truy cập được tái sử dụng trong thời gian gần.

### Bài 13: Tìm kiếm B-tree

Nếu mỗi nút B-tree chứa \(\Theta(B)\) khóa và con trỏ, chiều cao có bậc nào?

**Đáp án:**

\[
\Theta(\log_B N)
\]

Một tìm kiếm khóa đơn cần O(log_B N) I/O nếu các nút chưa được cache.

### Bài 14: Truy vấn phạm vi

Sau khi định vị vị trí đầu bằng B-tree, cần xuất K phần tử liên tiếp. Cận I/O là gì?

**Đáp án:**

\[
O(\log_B N+K/B)
\]

Thành phần đầu là định vị; thành phần sau là đọc các khối chứa kết quả.

### Bài 15: Đơn vị không nhất quán

N được đo bằng byte, M bằng số bản ghi và B bằng số trang. Có thể thay trực tiếp vào N/B hoặc M/B không?

**Đáp án:**

Không. Phải quy đổi cả ba tham số về cùng đơn vị trước khi dùng công thức.

### Bài 16: Dữ liệu vừa RAM

Nếu N≤M nhưng dữ liệu ban đầu nằm trên đĩa, có thể bỏ qua mọi I/O không?

**Đáp án:**

Không. Nếu phạm vi đo tính từ lúc đọc tệp, vẫn cần nạp dữ liệu vào RAM và có thể cần ghi kết quả ra ngoài. Sau khi nạp, phần tính toán có thể không cần thêm I/O.

## 17. Kết luận về các tham số N, M, B trong mô hình bộ nhớ ngoài

Mô hình bộ nhớ ngoài dùng N để biểu diễn lượng dữ liệu, M để biểu diễn dung lượng bộ nhớ trong và B để biểu diễn số phần tử được chuyển trong một khối I/O. N/B là số khối của toàn bộ dữ liệu, N/M là số đoạn vừa bộ nhớ và M/B là số khối có thể giữ đồng thời, qua đó quyết định fan-in khi trộn.

Quét tuần tự tận dụng tính cục bộ không gian và cần \(\Theta(N/B)\) I/O. Sắp xếp ngoài chia dữ liệu thành các run vừa RAM rồi trộn nhiều đường, đạt cận chuẩn:

\[
\operatorname{Sort}(N)=
\Theta\left(
\frac NB\log_{M/B}\frac NB
\right)
\]

B-tree dùng các nút có kích thước theo khối để tìm kiếm trong \(O(\log_B N)\) I/O; truy vấn phạm vi K phần tử có cận \(O(\log_B N+K/B)\).

Khi phân tích hoặc triển khai thuật toán trên dữ liệu lớn, cần thống nhất đơn vị của ba tham số, tính cả đọc và ghi, xem xét thứ tự truy cập và dung lượng RAM thực sự dành cho bộ đệm. Mô hình N, M, B giúp giải thích vì sao cách tổ chức dữ liệu theo khối và tính cục bộ có thể quyết định hiệu năng ngay cả khi số phép toán CPU không đổi.

