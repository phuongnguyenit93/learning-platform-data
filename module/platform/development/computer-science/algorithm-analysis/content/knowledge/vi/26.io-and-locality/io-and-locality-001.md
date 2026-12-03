# Truyền dữ liệu vào–ra (I/O) giữa các tầng bộ nhớ

Một thuật toán có thể thực hiện ít phép tính nhưng vẫn chạy chậm nếu phải liên tục chuyển dữ liệu giữa các tầng bộ nhớ. Khi dữ liệu lớn hơn bộ nhớ chính, thời gian chờ đọc và ghi khối dữ liệu từ thiết bị lưu trữ có thể lấn át thời gian CPU. Ngay cả khi dữ liệu nằm trong RAM, cách truy cập không tận dụng cache cũng có thể tạo nhiều lần nạp dữ liệu không cần thiết.

Phân tích độ phức tạp truyền thống thường đếm phép toán trên mô hình RAM và xem truy cập một từ nhớ là \(O(1)\). Mô hình đó hữu ích, nhưng che khuất chi phí di chuyển dữ liệu. Phân tích I/O bổ sung một thước đo: số lần truyền khối dữ liệu giữa hai tầng bộ nhớ.

Bài học này trình bày hệ phân cấp bộ nhớ, mô hình I/O ngoài bộ nhớ, chi phí quét/tìm kiếm/sắp xếp, tính cục bộ không gian và thời gian, bộ đệm và kỹ thuật tổ chức dữ liệu để giảm truyền dữ liệu. Mục tiêu là đánh giá thuật toán theo cả công việc CPU lẫn lượng dữ liệu phải di chuyển.

## 1. Vì sao cần phân tích I/O?

CPU thường xử lý dữ liệu nhanh hơn tốc độ mà dữ liệu có thể được đưa từ tầng lưu trữ xa. Một thuật toán xử lý hàng tỷ bản ghi có thể dành phần lớn thời gian để đọc, ghi hoặc chờ dữ liệu thay vì tính toán.

Ví dụ, hai chương trình cùng duyệt \(N\) phần tử:

- Chương trình thứ nhất đọc tuần tự các phần tử liền kề.
- Chương trình thứ hai nhảy ngẫu nhiên giữa các vị trí cách xa nhau.

Cả hai có thể thực hiện \(O(N)\) phép tính, nhưng số lần nạp cache line hoặc đọc khối đĩa có thể khác rất lớn. Vì vậy, cùng một bậc thời gian RAM không bảo đảm cùng hiệu năng thực tế.

Phân tích I/O đặc biệt hữu ích khi dữ liệu lớn hơn RAM và phải xử lý trên SSD hoặc đĩa, khi thuật toán làm việc với cơ sở dữ liệu hoặc tệp lớn, khi truy cập bộ nhớ có mẫu không tuần tự, hoặc khi nhiều luồng tranh chấp băng thông bộ nhớ.

## 2. Hệ phân cấp bộ nhớ

Máy tính thường có nhiều tầng bộ nhớ. Tầng gần CPU có dung lượng nhỏ và tốc độ cao; tầng xa CPU có dung lượng lớn hơn nhưng độ trễ truy cập cao hơn.

| Tầng | Vai trò | Đặc điểm điển hình |
|---|---|---|
| Thanh ghi CPU | Giữ toán hạng đang xử lý | Rất nhỏ, rất nhanh |
| Cache L1/L2/L3 | Giữ các cache line được dùng gần đây | Nhanh hơn RAM, dung lượng giới hạn |
| RAM | Giữ chương trình và dữ liệu đang hoạt động | Dung lượng lớn hơn cache, độ trễ cao hơn |
| SSD/NVMe | Lưu dữ liệu bền vững | Dung lượng lớn, truy cập theo khối |
| HDD hoặc lưu trữ từ xa | Lưu trữ dung lượng lớn | Độ trễ và chi phí truyền cao hơn |

Tên gọi, dung lượng và độ trễ cụ thể phụ thuộc kiến trúc máy. Điều quan trọng trong phân tích là mỗi tầng có đơn vị truyền dữ liệu và chi phí truy cập riêng.

Một yêu cầu đọc từ chương trình có thể được phục vụ ngay ở cache hoặc RAM, hoặc cần đọc từ thiết bị lưu trữ. Vì vậy, số lệnh đọc logic không nhất thiết bằng số lần truy cập thiết bị vật lý.

## 3. Đọc dữ liệu theo khối

Các tầng bộ nhớ thường truyền dữ liệu theo đơn vị khối thay vì một phần tử độc lập. Khi CPU cần một địa chỉ, cache có thể nạp cả cache line chứa địa chỉ đó. Khi hệ thống đọc tệp từ đĩa, hệ điều hành thường làm việc với page hoặc block có kích thước cố định.

Nếu một khối chứa \(B\) phần tử liên tiếp, một lần truyền khối có thể đưa \(B\) phần tử vào tầng nhanh. Thuật toán truy cập các phần tử kế tiếp trong khối có thể sử dụng dữ liệu đã nạp mà không cần một lần truyền mới.

Điều này tạo ra hai loại chi phí khác nhau:

- **Chi phí truy cập phần tử:** số lần thuật toán yêu cầu đọc hoặc ghi một phần tử.
- **Chi phí truyền khối:** số lần một khối dữ liệu phải đi qua ranh giới giữa hai tầng bộ nhớ.

Phân tích I/O chủ yếu đếm loại chi phí thứ hai.

## 4. Mô hình I/O ngoài bộ nhớ

Mô hình I/O (còn gọi là external-memory model hoặc mô hình DAM) mô tả việc xử lý dữ liệu lớn hơn bộ nhớ trong.

Các tham số thường dùng:

- \(N\): số phần tử của dữ liệu.
- \(M\): số phần tử có thể chứa đồng thời trong bộ nhớ trong.
- \(B\): số phần tử được truyền trong một khối I/O.

Một lần I/O chuyển một khối gồm tối đa \(B\) phần tử giữa bộ nhớ ngoài và bộ nhớ trong. Thuật toán có thể thực hiện tùy ý nhiều phép tính trên dữ liệu đang nằm trong bộ nhớ trong; các phép tính đó không được tính vào số I/O.

Trong mô hình này, một lần đọc khối và một lần ghi khối đều được tính là một lần I/O. Một số phân tích tách riêng số lần đọc và số lần ghi nếu chi phí hai chiều khác nhau.

Mô hình thường giả định bộ nhớ trong có thể giữ ít nhất một số khối, chẳng hạn \(M\geq 2B\). Những cận chặt hơn có thể cần giả định bổ sung về quan hệ giữa \(M\) và \(B\).

Mô hình I/O đơn giản hóa nhiều chi tiết phần cứng, nhưng giúp so sánh thuật toán theo lượng dữ liệu phải chuyển qua ranh giới bộ nhớ.

## 5. Chi phí quét tuần tự

Giả sử cần đọc \(N\) phần tử nằm liên tiếp. Mỗi khối chứa \(B\) phần tử. Số khối cần đọc là:

\[
\left\lceil\frac NB\right\rceil
\]

Do đó, số lần I/O để quét tuần tự là:

\[
\boxed{\operatorname{Scan}(N)=\Theta\left(1+\frac NB\right)}
\]

Nếu \(N\) chia hết cho \(B\), ta đọc đúng \(N/B\) khối. Nếu \(N<B\), chỉ cần một khối có chứa dữ liệu.

Một lượt quét có thể thực hiện \(O(N)\) phép tính CPU nhưng chỉ cần \(O(N/B)\) lần truyền khối. Đây là lý do các thuật toán xử lý theo luồng hoặc duyệt tuần tự thường hiệu quả trên dữ liệu lớn.

Ví dụ, với \(N=10^9\) bản ghi và mỗi khối chứa \(B=10^4\) bản ghi, một lượt quét cần khoảng \(10^5\) lần truyền khối, thay vì \(10^9\) lần nếu giả định mỗi bản ghi là một lần I/O riêng biệt.

## 6. Tìm kiếm và cấu trúc dữ liệu theo khối

Tìm kiếm nhị phân trên mảng đã sắp xếp cần \(O(\log N)\) phép so sánh trong mô hình RAM. Nhưng nếu mỗi bước nhảy đến một vị trí ở xa, nó có thể gây một lần nạp khối mới. Cận I/O đơn giản có thể lên đến \(O(\log N)\).

Cấu trúc B-tree được thiết kế để tận dụng kích thước khối. Mỗi nút chứa nhiều khóa và con trỏ, sao cho một nút gần bằng một block. Nhờ đó, một lần đọc nút có thể loại bỏ nhiều nhánh tìm kiếm.

Nếu mỗi nút có fan-out \(\Theta(B)\), chiều cao cây cân bằng có bậc:

\[
\Theta(\log_B N)
\]

Vì vậy, tìm kiếm trong B-tree có chi phí:

\[
O(\log_B N)
\]

lần I/O, dưới giả định mỗi nút được lưu gọn trong một khối và cây được duy trì cân bằng.

Điểm khác biệt là B-tree giảm số lần chuyển khối bằng cách tăng lượng thông tin được xử lý trong mỗi nút. Nó không nhất thiết giảm số phép so sánh tổng thể theo cùng tỷ lệ, nhưng giảm số lần phải chờ dữ liệu từ tầng ngoài.

## 7. Sắp xếp ngoài bộ nhớ

Khi \(N\) phần tử lớn hơn \(M\), không thể nạp toàn bộ dữ liệu vào RAM rồi dùng một thuật toán sắp xếp trong bộ nhớ. External merge sort giải quyết bằng cách tạo các run đã sắp xếp và trộn chúng theo nhiều lượt.

Một quy trình điển hình:

1. Đọc từng đoạn tối đa \(M\) phần tử vào RAM.
2. Sắp xếp đoạn đó trong RAM.
3. Ghi đoạn đã sắp xếp thành một run ra bộ nhớ ngoài.
4. Trộn nhiều run cùng lúc bằng bộ đệm đầu vào và đầu ra.
5. Lặp lại cho đến khi chỉ còn một run.

Nếu bộ nhớ trong giữ được khoảng \(M/B\) bộ đệm khối, một lượt trộn có thể kết hợp khoảng \(\Theta(M/B)\) run. Số lượt trộn có bậc:

\[
\Theta\left(\log_{M/B}\frac NB\right)
\]

Mỗi lượt đọc và ghi toàn bộ dữ liệu, nên số I/O của external merge sort có dạng:

\[
\boxed{
O\left(\frac NB\left(1+\log_{M/B}\frac NB\right)\right)
}
\]

Trong mô hình so sánh ngoài bộ nhớ chuẩn, cận dưới cho sắp xếp cũng có dạng:

\[
\Omega\left(\frac NB\log_{M/B}\frac NB\right)
\]

dưới các giả định chuẩn về \(M,B,N\). Vì vậy external merge sort đạt tối ưu tiệm cận về số lần I/O trong mô hình đó.

Số I/O không phải toàn bộ thời gian chạy: còn có so sánh, quản lý bộ đệm, cấp phát và chi phí CPU. Tuy nhiên, với dữ liệu rất lớn, giảm số lượt đọc/ghi toàn bộ tập dữ liệu thường tạo khác biệt đáng kể.

## 8. Tính cục bộ không gian

Tính cục bộ không gian (spatial locality) là xu hướng một chương trình truy cập các địa chỉ gần nhau trong một khoảng thời gian ngắn.

Khi một cache line hoặc block được nạp, các phần tử lân cận đã có sẵn trong tầng nhanh. Nếu chương trình tiếp tục sử dụng chúng, nó khai thác được dữ liệu đã truyền.

Ví dụ, duyệt một mảng liên tục:

    for i = 0 to n - 1:
        total += A[i]

Nếu mỗi cache line chứa nhiều phần tử A liên tiếp, một lần nạp line phục vụ nhiều vòng lặp. Truy cập tuần tự cũng giúp hệ điều hành và phần cứng dự đoán trước các block tiếp theo.

Ngược lại, nếu mỗi bước truy cập một vị trí cách xa, một cache line có thể chỉ được dùng một lần rồi bị thay thế. Lượng dữ liệu truyền trên mỗi phần tử hữu ích khi đó tăng lên.

## 9. Tính cục bộ thời gian

Tính cục bộ thời gian (temporal locality) là xu hướng một địa chỉ đã được truy cập gần đây có khả năng được truy cập lại trong tương lai gần.

Ví dụ:

- Một biến tổng được cập nhật liên tục trong vòng lặp.
- Một phần tử hoặc nút đồ thị được nhiều bước xử lý dùng lại.
- Một bảng tra nhỏ được truy cập lặp lại.
- Một tile ma trận được dùng trong nhiều phép tính trước khi bị loại khỏi cache.

Nếu dữ liệu còn nằm trong cache khi được truy cập lại, hệ thống tránh phải nạp lại từ tầng xa hơn.

Một thuật toán có thể cải thiện temporal locality bằng cách giữ dữ liệu đang dùng trong một vùng làm việc nhỏ, tái sử dụng trước khi chuyển sang vùng khác, hoặc gom các thao tác trên cùng dữ liệu thành một đợt.

## 10. Ví dụ: duyệt ma trận theo hàng và theo cột

Giả sử ma trận \(A\) có kích thước \(n\times n\) và được lưu theo thứ tự hàng (row-major). Các phần tử \(A[i][0], A[i][1],\ldots,A[i][n-1]\) nằm liên tiếp trong bộ nhớ.

Duyệt theo hàng:

    for i = 0 to n - 1:
        for j = 0 to n - 1:
            process(A[i][j])

Duyệt theo cột:

    for j = 0 to n - 1:
        for i = 0 to n - 1:
            process(A[i][j])

Cả hai cách đều xử lý \(n^2\) phần tử và có \(O(n^2)\) phép tính. Nhưng cách duyệt theo hàng tận dụng locality không gian: khi nạp một cache line, vòng lặp tiếp theo sử dụng các phần tử kế bên.

Cách duyệt theo cột nhảy qua một khoảng cách xấp xỉ \(n\) phần tử giữa hai lần truy cập liên tiếp. Khi \(n\) lớn hơn số phần tử trong cache line và working set không nằm trong cache, mỗi truy cập có thể gây thêm cache miss.

Do đó, hai chương trình có cùng số phép tính nhưng có thể có số lần truyền dữ liệu rất khác. Kết quả cụ thể phụ thuộc kích thước ma trận, kích thước cache line, dung lượng cache và chính sách thay thế.

## 11. Blocking và tiling

Blocking (hay tiling) chia dữ liệu thành các vùng nhỏ để một vùng có thể nằm trong cache hoặc bộ nhớ trong trong suốt một giai đoạn tính toán.

Thay vì xử lý toàn bộ ma trận theo từng hàng hoặc cột, thuật toán xử lý từng tile \(b\times b\):

    for ii = 0 to n - 1 step b:
        for jj = 0 to n - 1 step b:
            for i = ii to min(ii + b, n) - 1:
                for j = jj to min(jj + b, n) - 1:
                    process(A[i][j])

Tile được chọn đủ nhỏ để dữ liệu cần dùng cùng lúc vừa với tầng nhớ mục tiêu. Khi tile còn trong cache, nhiều phép tính có thể tái sử dụng các phần tử mà không phải nạp lại.

Với phép nhân ma trận, blocking cho phép tái sử dụng tile của hai ma trận đầu vào và tile kết quả. Trong mô hình I/O lý tưởng cho ma trận vuông dày, một thuật toán nhân ma trận cổ điển dạng blocked có thể đạt cận:

\[
O\left(\frac{n^3}{B\sqrt M}+\frac{n^2}{B}\right)
\]

dưới các giả định chuẩn, chẳng hạn bộ nhớ đủ lớn so với block để chứa các tile cần thiết. Công thức cho thấy bộ nhớ trong lớn hơn giúp tái sử dụng nhiều dữ liệu hơn cho mỗi lần truyền.

Blocking cũng áp dụng cho xử lý ảnh, nhân tensor, phép join, phân tích dữ liệu cột và nhiều phép toán trên mảng lớn.

## 12. Bộ đệm và truy cập theo lô

Bộ đệm (buffer) gom nhiều thao tác đọc hoặc ghi nhỏ thành những lần truyền lớn hơn.

Nếu chương trình ghi từng bản ghi nhỏ, mỗi thao tác có thể tạo chi phí gọi hệ thống, đồng bộ hoặc cập nhật metadata. Bộ đệm giữ dữ liệu tạm thời trong RAM rồi ghi thành khối khi đủ lớn hoặc khi cần flush.

Các kỹ thuật thường dùng:

- Đọc trước (read-ahead/prefetch) các block kế tiếp khi mẫu truy cập tuần tự.
- Ghi theo lô (batched writes) thay vì ghi từng phần tử.
- Dùng nhiều buffer để một buffer được xử lý trong khi buffer khác đang đọc.
- Sắp xếp truy vấn theo block hoặc trang để giảm truy cập ngẫu nhiên.
- Giữ các dữ liệu được tái sử dụng trong cache hoặc buffer pool.

Bộ đệm làm giảm chi phí cố định trên mỗi thao tác và tăng khả năng truyền tuần tự. Nhưng buffer quá lớn có thể chiếm hết RAM, làm giảm không gian cho dữ liệu khác hoặc gây áp lực bộ nhớ.

## 13. Chi phí I/O trong hệ thống cơ sở dữ liệu

Cơ sở dữ liệu thường lưu dữ liệu theo page. Một truy vấn có thể cần đọc nhiều page từ buffer pool hoặc thiết bị lưu trữ.

Ví dụ, truy vấn quét toàn bộ bảng có \(N\) bản ghi và page chứa \(B\) bản ghi cần khoảng \(O(N/B)\) lần đọc page nếu dữ liệu nằm tuần tự.

Một truy vấn dùng chỉ mục B-tree có thể truy cập một số page theo đường đi từ gốc đến lá, với chi phí tìm kiếm cỡ \(O(\log_B N)\) lần I/O, rồi đọc các page chứa kết quả.

Nếu truy vấn trả về phần lớn bảng, quét tuần tự đôi khi rẻ hơn truy cập chỉ mục rồi nhảy giữa nhiều page. Đây là lý do bộ tối ưu truy vấn cân nhắc tỷ lệ bản ghi được chọn, độ chọn lọc (selectivity), thứ tự dữ liệu và chi phí I/O ước lượng.

Trong hệ thống thực tế, dữ liệu có thể đã nằm trong RAM hoặc page cache. Một truy vấn “đọc từ tệp” không nhất thiết gây truy cập SSD trong mọi lần chạy. Khi đo hiệu năng, cần phân biệt cache nóng và cache lạnh.

## 14. Locality trong đồ thị và cấu trúc dữ liệu

Đồ thị thường tạo mẫu truy cập ít tuần tự hơn mảng. Khi BFS hoặc DFS đi từ đỉnh này sang đỉnh khác, thuật toán đọc danh sách kề, trạng thái thăm và thông tin đỉnh. Nếu các cấu trúc được phân tán khắp bộ nhớ, cache miss có thể cao.

Một số cách cải thiện locality:

- Lưu danh sách kề trong mảng liên tục thay vì cấp phát một node riêng cho mỗi cạnh.
- Dùng CSR (Compressed Sparse Row) để lưu toàn bộ láng giềng trong các vùng liên tiếp.
- Đánh lại số đỉnh để các đỉnh thường truy cập gần nhau trong bộ nhớ.
- Gom dữ liệu đỉnh và metadata được dùng cùng nhau vào cùng vùng nhớ.
- Xử lý một nhóm đỉnh hoặc cạnh theo lô.

CSR thường dùng hai mảng chính: mảng offset lưu vị trí bắt đầu danh sách kề của mỗi đỉnh và mảng neighbors lưu các đỉnh kề liên tiếp. Khi duyệt láng giềng của một đỉnh, thuật toán đọc một đoạn liên tục trong neighbors, cải thiện spatial locality.

Việc đổi thứ tự đỉnh có thể giúp một số đồ thị nhưng không có thứ tự tối ưu cho mọi mẫu truy vấn. Cần đánh giá trên cấu trúc và workload thực tế.

## 15. Cache-aware và cache-oblivious algorithms

**Cache-aware algorithm** biết một số tham số của tầng nhớ, chẳng hạn dung lượng cache \(M\) và kích thước block \(B\), rồi chọn kích thước tile hoặc buffer dựa trên các tham số đó.

Ưu điểm là có thể điều chỉnh trực tiếp cho phần cứng. Nhược điểm là một cấu hình tối ưu cho cache hoặc thiết bị này có thể không phù hợp với tầng nhớ khác.

**Cache-oblivious algorithm** không dùng trực tiếp giá trị \(M\) và \(B\) trong mã thuật toán. Nó thường chia bài toán đệ quy thành các phần nhỏ hơn. Phân tích chứng minh rằng khi một phần con đủ nhỏ để vừa tầng nhớ, các thao tác của nó được hưởng locality; cùng cấu trúc đệ quy có thể tận dụng nhiều tầng cache.

Một số thuật toán cache-oblivious đạt cận I/O tối ưu hoặc gần tối ưu trong mô hình ideal-cache với giả định phù hợp, thường gồm điều kiện tall-cache như \(M=\Omega(B^2)\). Đây là bảo đảm trong mô hình phân tích; hiệu năng thực tế còn phụ thuộc cách cài đặt, stack, alignment và phần cứng.

## 16. Mô hình hóa tổng chi phí

Một thuật toán có thể được đánh giá bằng nhiều đại lượng:

- \(W(N)\): số phép toán CPU.
- \(Q(N;M,B)\): số lần truyền khối I/O.
- \(S(N)\): bộ nhớ phụ.
- \(P(N)\): số trang hoặc cache line được truy cập, nếu cần đo ở một tầng cụ thể.

Một mô hình thời gian đơn giản có thể viết:

\[
T\approx \alpha W+\beta Q
\]

Trong đó \(\alpha\) là chi phí trung bình cho phép tính và \(\beta\) là chi phí trung bình cho một lần truyền khối. Đây chỉ là mô hình gần đúng: CPU và I/O có thể chồng lấp, chi phí mỗi lần I/O không cố định và cache hit không có chi phí như cache miss.

Khi so sánh hai thuật toán, không nên chỉ chọn thuật toán có ít phép tính hơn. Một thuật toán có nhiều phép toán CPU nhưng truy cập tuần tự có thể nhanh hơn thuật toán ít phép toán nhưng liên tục chờ dữ liệu.

Cũng cần ghi rõ đang đếm I/O ở ranh giới nào: cache–RAM, RAM–SSD, hay RAM–máy chủ từ xa. Mỗi ranh giới có kích thước block và chi phí khác nhau.

## 17. Đo lường I/O trong thực nghiệm

Khi benchmark, cần thiết kế phép đo để phản ánh đúng tầng nhớ và mẫu truy cập.

Một quy trình cơ bản:

1. Chọn dữ liệu đủ lớn để kiểm tra tầng nhớ mục tiêu.
2. Đo riêng thời gian CPU, thời gian chờ I/O và throughput nếu công cụ hỗ trợ.
3. Thử cả truy cập tuần tự lẫn truy cập ngẫu nhiên.
4. Phân biệt lần chạy cache lạnh với cache nóng.
5. Ghi lại kích thước block, page, cache line và cấu hình bộ nhớ nếu biết.
6. Lặp nhiều lần và báo cáo phân vị hoặc độ phân tán, không chỉ một số đo.
7. Kiểm tra hệ điều hành có read-ahead, page cache hoặc buffering làm thay đổi mẫu truy cập không.
8. Đảm bảo hai thuật toán xử lý cùng dữ liệu và cùng yêu cầu đầu ra.

Một benchmark chỉ chạy trên dữ liệu vừa cache có thể đánh giá sai thuật toán dành cho dữ liệu ngoài bộ nhớ. Ngược lại, xóa cache giữa mọi lần chạy có thể tạo điều kiện không giống workload sản xuất.

## 18. Những lỗi thường gặp khi phân tích I/O

**Đếm mỗi phần tử là một lần I/O.** Phần cứng và hệ điều hành truyền dữ liệu theo block/page; cần dùng đúng đơn vị.

**Chỉ đếm phép toán CPU.** Hai thuật toán cùng \(O(N)\) có thể khác nhau rất lớn về cache miss và số lần truyền khối.

**Bỏ qua kích thước block.** Cận I/O phụ thuộc \(B\); không thể so sánh hai kết quả nếu đơn vị block khác nhau mà không quy đổi.

**Không tính ghi dữ liệu.** Một lượt đọc và một lượt ghi đều có thể tốn I/O. Thuật toán tạo tệp trung gian cần tính các lượt ghi và đọc lại.

**Giả định dữ liệu luôn nằm trong RAM.** Nếu \(N>M\), thuật toán phải quản lý luồng dữ liệu ngoài bộ nhớ.

**Truy cập ngẫu nhiên không được mô hình hóa.** Nhảy giữa các page có thể gây nhiều lần I/O hoặc cache miss hơn quét tuần tự.

**Bỏ qua locality.** Cùng số phép tính nhưng cách bố trí và thứ tự truy cập khác nhau có thể tạo hiệu năng khác nhau.

**Dùng benchmark cache nóng để kết luận về đĩa.** Phải ghi rõ dữ liệu được phục vụ từ cache, RAM hay thiết bị lưu trữ.

**Coi mô hình I/O là mô phỏng chính xác mọi phần cứng.** Đây là mô hình trừu tượng để so sánh thuật toán; thời gian thực tế còn có hàng đợi, song song hóa, cache nhiều cấp và chi phí hệ điều hành.

## 19. Quy trình thiết kế thuật toán giảm I/O

1. **Xác định dữ liệu và tầng nhớ.** Đo \(N\), dung lượng RAM \(M\), kích thước block \(B\) hoặc page tương ứng.
2. **Chọn đơn vị truyền.** Xác định một lần I/O hoặc cache miss được tính tại ranh giới nào.
3. **Ước lượng số lượt quét.** Mỗi lượt tuần tự qua \(N\) phần tử tốn khoảng \(N/B\) lần truyền khối.
4. **Tìm mẫu truy cập.** Xác định truy cập tuần tự, theo stride, ngẫu nhiên hay tái sử dụng.
5. **Tăng tính cục bộ.** Sắp xếp dữ liệu liên tục, gom thao tác và tái sử dụng block đã nạp.
6. **Dùng blocking khi phù hợp.** Chia dữ liệu thành tile vừa với tầng nhớ mục tiêu.
7. **Dùng cấu trúc theo block.** Với tìm kiếm hoặc cập nhật dữ liệu lớn, cân nhắc B-tree, CSR, buffer pool hoặc cấu trúc tương tự.
8. **Gom thao tác I/O.** Dùng đọc trước, ghi theo lô và nhiều buffer nếu workload phù hợp.
9. **Tính cả đọc lẫn ghi.** Bao gồm tệp trung gian, kết quả và chi phí flush.
10. **Báo cáo đồng thời CPU và I/O.** Không kết luận chỉ từ một thước đo nếu workload bị giới hạn bởi tầng nhớ khác.

## 20. Bài tập tự luyện

1. Giải thích vì sao quét tuần tự \(N\) phần tử với block chứa \(B\) phần tử cần \(\Theta(1+N/B)\) lần I/O.
2. Trong mô hình I/O, \(M\) và \(B\) đại diện cho điều gì? Vì sao cần phân biệt hai tham số?
3. Vì sao B-tree có thể tìm kiếm với \(O(\log_B N)\) lần I/O trong khi tìm kiếm nhị phân trên mảng có thể cần \(O(\log N)\) lần truy cập block?
4. Mô tả các giai đoạn của external merge sort và giải thích vì sao mỗi lượt trộn đọc/ghi toàn bộ dữ liệu.
5. Phân biệt spatial locality và temporal locality bằng ví dụ mảng.
6. Với ma trận row-major, vì sao duyệt theo hàng thường tận dụng cache tốt hơn duyệt theo cột?
7. Blocking giúp cải thiện locality như thế nào trong phép nhân ma trận?
8. Vì sao CSR có thể cải thiện locality khi duyệt đồ thị thưa?
9. Phân biệt cache-aware và cache-oblivious algorithm. Giả định nào thường xuất hiện trong phân tích cache-oblivious?
10. Một thuật toán giảm số phép toán CPU nhưng tăng số lần đọc/ghi block. Cần những thông tin nào để quyết định nó nhanh hơn trong thực tế?

Phân tích I/O bổ sung cho phân tích RAM bằng cách đếm số lần dữ liệu phải chuyển giữa các tầng bộ nhớ. Mô hình ngoài bộ nhớ dùng \(M\) và \(B\) để mô tả dung lượng bộ nhớ trong và kích thước block; quét tuần tự cần \(\Theta(1+N/B)\) lần I/O, còn tìm kiếm và sắp xếp có thể tận dụng cấu trúc theo block để giảm truyền dữ liệu. Tính cục bộ không gian, tính cục bộ thời gian, blocking và buffering giúp tăng lượng công việc hữu ích trên mỗi block được nạp. Khi đánh giá thuật toán, cần xem xét cả phép tính CPU, số lần đọc/ghi và mẫu truy cập dữ liệu.
