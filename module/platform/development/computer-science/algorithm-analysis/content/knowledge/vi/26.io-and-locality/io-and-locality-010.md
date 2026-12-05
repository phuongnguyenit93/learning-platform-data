# Phân biệt số phép toán RAM với số lần truy cập thiết bị

Khi phân tích một thuật toán, ta thường đếm số phép toán như so sánh, cộng, nhân hoặc truy cập mảng. Cách đếm này hữu ích khi dữ liệu nằm trong bộ nhớ trong và chi phí của một thao tác cơ bản được mô hình hóa là hằng số. Nhưng với dữ liệu lớn hơn RAM, thời gian đọc hoặc ghi dữ liệu từ thiết bị lưu trữ có thể chi phối toàn bộ chương trình. Khi đó, số phép toán RAM không đủ để mô tả hiệu năng.

Một thuật toán có thể thực hiện ít phép tính nhưng truy cập dữ liệu theo vị trí rời rạc, khiến hệ thống phải chờ nhiều lần đọc khối. Một thuật toán khác có thể làm thêm phép tính trên mỗi phần tử nhưng đọc dữ liệu tuần tự theo từng khối lớn, nhờ vậy giảm mạnh số lần truyền dữ liệu. Hai thuật toán có thứ tự tăng trưởng giống nhau về phép toán RAM vẫn có thể khác nhau đáng kể về I/O.

Trong mô hình I/O hoặc external-memory, dữ liệu được lưu ở bộ nhớ ngoài và được truyền giữa bộ nhớ ngoài với bộ nhớ trong theo từng khối. Ta thường ký hiệu N là số phần tử dữ liệu, M là dung lượng bộ nhớ trong tính theo số phần tử, và B là số phần tử trong một khối truyền. Một lần đọc hoặc ghi một khối được tính là một phép I/O. Khi N lớn hơn M, số phép I/O có thể là thước đo quan trọng hơn số phép toán CPU.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **I/O và tính cục bộ** và tập trung phân biệt số phép toán RAM với số lần truy cập thiết bị.

Sau bài học, bạn có thể:

- Giải thích vì sao số phép toán RAM không phản ánh đầy đủ chi phí khi dữ liệu nằm ngoài bộ nhớ trong.
- Mô tả mô hình I/O với N, M và B.
- Tính số lần truyền khối của một lượt quét dữ liệu.
- So sánh truy cập tuần tự với truy cập ngẫu nhiên.
- Phân tích tìm kiếm, sắp xếp và xử lý ma trận theo số phép toán và số I/O.
- Giải thích vai trò của locality, buffering, blocking và cấu trúc dữ liệu ngoài bộ nhớ.
- Đọc và sử dụng các cận I/O cơ bản trong điều kiện áp dụng phù hợp.
- Phân biệt số lần I/O, lượng byte truyền, độ trễ và thời gian thực tế.
- Thiết kế benchmark đo cả CPU, bộ nhớ và I/O.
- Chọn thuật toán phù hợp với phân cấp bộ nhớ và kích thước dữ liệu.

## 1. Hai câu hỏi chi phí khác nhau

Phân tích thuật toán cần bắt đầu bằng câu hỏi: ta đang đo loại công việc nào?

### 1.1. Số phép toán RAM

Trong mô hình RAM, ta thường giả định dữ liệu có thể truy cập trực tiếp trong bộ nhớ trong và các thao tác cơ bản như đọc một ô mảng, ghi một ô, so sánh hoặc phép toán số học trên từ máy có chi phí O(1).

Ví dụ, duyệt một mảng n phần tử:

    total = 0
    for i = 0 to n - 1:
        total = total + A[i]

Thuật toán thực hiện O(n) lần đọc phần tử, O(n) phép cộng và O(n) lần cập nhật chỉ số. Vì vậy thời gian RAM là O(n).

Mô hình này hữu ích khi:
- Mảng vừa trong RAM.
- Truy cập bộ nhớ có chi phí tương đối đồng đều ở mức trừu tượng.
- Ta muốn so sánh số phép tính hoặc số thao tác trên dữ liệu đã ở trong bộ nhớ.

### 1.2. Số phép I/O

Khi dữ liệu nằm trên đĩa, SSD, hệ thống tệp từ xa hoặc một tầng lưu trữ khác, dữ liệu thường được truyền theo khối. Hệ thống không đọc từng phần tử riêng lẻ từ thiết bị; nó chuyển một khối gồm nhiều phần tử vào bộ nhớ trong.

Một lượt quét tuần tự N phần tử cần xấp xỉ:

\[
\left\lceil\frac{N}{B}\right\rceil
\]

lần đọc khối, nếu mỗi khối chứa B phần tử và dữ liệu được bố trí liên tục.

Do đó, thuật toán có thể cần:
- O(N) phép toán RAM.
- O(N/B) phép I/O.

Hai con số mô tả hai tài nguyên khác nhau.

### 1.3. Một ví dụ trực giác

Giả sử có một tệp gồm một tỷ bản ghi và RAM chỉ giữ được một phần nhỏ. Nếu đọc từng bản ghi bằng một yêu cầu ngẫu nhiên riêng, chương trình có thể phát sinh rất nhiều lượt truy cập. Nếu đọc tuần tự theo các khối lớn, một lần I/O mang về nhiều bản ghi để xử lý liên tiếp.

Trong cả hai trường hợp, chương trình vẫn có thể kiểm tra cùng một số lượng bản ghi và thực hiện cùng O(N) phép so sánh. Khác biệt nằm ở cách dữ liệu được chuyển qua phân cấp bộ nhớ.

### 1.4. Không nên gộp mọi chi phí vào một con số

Một phân tích đầy đủ có thể cần nhiều đại lượng:

| Đại lượng | Ý nghĩa |
|---|---|
| RAM operations | Số phép tính và thao tác dữ liệu trong bộ nhớ trong |
| I/O operations | Số lần truyền khối giữa hai tầng bộ nhớ |
| Bytes transferred | Tổng lượng byte đọc hoặc ghi |
| Latency | Thời gian chờ cho một yêu cầu hoặc một lần truyền |
| Throughput | Lượng dữ liệu xử lý trong một đơn vị thời gian |
| CPU time | Thời gian bộ xử lý thực sự chạy |
| Wall-clock time | Thời gian thực tế từ đầu đến cuối |
| Peak memory | Bộ nhớ sử dụng lớn nhất |

Một thuật toán có ít I/O chưa chắc luôn có thời gian tường thấp nhất nếu mỗi lần I/O rất chậm, truyền nhiều byte hoặc có nhiều bước tuần tự phụ thuộc nhau.

## 2. Mô hình I/O: N, M và B

Mô hình I/O cơ bản chia bộ nhớ thành hai tầng:

- **Bộ nhớ trong:** dung lượng M phần tử, truy cập nhanh và có thể thao tác trực tiếp.
- **Bộ nhớ ngoài:** chứa dữ liệu lớn hơn, truy cập qua các lần truyền khối.
- **Khối:** đơn vị truyền dữ liệu, chứa B phần tử liên tiếp.

Một phép I/O đọc hoặc ghi một khối B phần tử được tính là một đơn vị chi phí.

### 2.1. Các tham số

| Ký hiệu | Ý nghĩa | Đơn vị |
|---|---|---|
| N | Số phần tử dữ liệu cần xử lý | Phần tử |
| M | Số phần tử có thể chứa trong RAM | Phần tử |
| B | Số phần tử trong một khối I/O | Phần tử |
| N/B | Số khối dữ liệu xấp xỉ | Khối |
| M/B | Số khối có thể giữ trong RAM | Khối |

Thông thường giả định M lớn hơn hoặc bằng B, vì bộ nhớ trong phải chứa ít nhất một khối. Các cận sắp xếp ngoài bộ nhớ thường còn cần điều kiện M/B đủ lớn để thực hiện trộn nhiều luồng hiệu quả.

### 2.2. Phép I/O là gì?

Một lần đọc một khối từ bộ nhớ ngoài vào RAM là một phép I/O. Một lần ghi một khối từ RAM ra bộ nhớ ngoài cũng là một phép I/O.

Nếu thuật toán đọc một khối, sửa đổi nội dung trong RAM rồi ghi lại khối đó, ta thường tính một lần đọc và một lần ghi. Nếu khối đã có trong RAM do lần truy cập trước, mô hình lý tưởng có thể không tính lần đọc lại đó; trong hệ thống thực, điều này phụ thuộc cache và chính sách ghi.

### 2.3. Vì sao tính theo khối?

Thiết bị lưu trữ và hệ thống bộ nhớ thường truyền dữ liệu theo đơn vị lớn hơn một phần tử. Đọc một khối có thể mang về nhiều phần tử lân cận với chi phí tăng thêm thấp hơn nhiều so với phát sinh một yêu cầu độc lập cho từng phần tử.

Mô hình khối phản ánh lợi ích của truy cập tuần tự và tính cục bộ.

### 2.4. Ví dụ quét dữ liệu

Giả sử N = 1.000.000 phần tử và mỗi khối chứa B = 1.000 phần tử. Một lượt đọc tuần tự cần:

\[
\frac{N}{B}=1.000
\]

lần đọc khối, nếu N chia hết cho B.

Thuật toán có thể thực hiện một triệu phép kiểm tra trong RAM nhưng chỉ cần khoảng một nghìn lần đọc khối.

Nếu phải đọc toàn bộ dữ liệu rồi ghi toàn bộ kết quả, chi phí I/O tối thiểu theo cách quét tuần tự là khoảng:

\[
\frac{N}{B}+\frac{N}{B}
=2\frac{N}{B}
\]

lần truyền khối, bỏ qua phần đầu/cuối và metadata.

## 3. Cận I/O của một lượt quét

Nếu thuật toán phải đọc N phần tử nằm trên bộ nhớ ngoài, một lượt quét tuần tự cần:

\[
\boxed{\Theta\left(\frac{N}{B}\right)\text{ I/O}}
\]

với giả định dữ liệu được lưu liên tục và mỗi lần truyền mang về B phần tử.

### 3.1. Cận dưới đọc dữ liệu

Nếu mọi phần tử đều có thể ảnh hưởng đến đáp án và thuật toán phải đọc chúng, nó phải chuyển đủ N phần tử vào RAM. Mỗi phép I/O chỉ mang về tối đa B phần tử, nên cần ít nhất:

\[
\Omega\left(\frac{N}{B}\right)
\]

lần đọc khối.

Đây là cận dưới theo mô hình truyền khối cho bài toán cần quan sát toàn bộ dữ liệu. Nếu bài toán cho phép dừng sớm hoặc có chỉ mục giúp bỏ qua phần lớn dữ liệu, giả định đọc tất cả không còn đúng.

### 3.2. Đếm cả đọc và ghi

Với thao tác biến đổi toàn bộ tệp, cần tính cả đọc đầu vào và ghi đầu ra. Một lượt đọc cộng một lượt ghi thường cần khoảng \(2N/B\) I/O.

Không nên chỉ ghi “một lượt quét” mà không nói đó là lượt đọc, lượt ghi hay cả hai.

### 3.3. Một lượt quét và nhiều lượt quét

Nếu thuật toán cần quét dữ liệu p lần, chi phí tuần tự có thể là:

\[
O\left(p\frac{N}{B}\right)
\]

Nếu p là hằng số, số I/O vẫn là O(N/B). Nếu p tăng theo N, chi phí có thể lớn hơn đáng kể.

Ví dụ, thuật toán lặp lại toàn bộ tệp N lần có thể cần O(N²/B) lần I/O, dù mỗi lượt chỉ thực hiện O(N) thao tác RAM.

### 3.4. Streaming

Trong thuật toán streaming, dữ liệu được đọc tuần tự và thuật toán giữ một trạng thái nhỏ trong RAM. Một lượt streaming có thể chỉ cần O(N/B) lần I/O và O(1) hoặc O(s) bộ nhớ trạng thái, tùy bài toán.

Tuy nhiên, một lượt quét không có nghĩa bài toán luôn giải được chính xác với bộ nhớ nhỏ. Cần xem lượng thông tin tối thiểu phải giữ giữa các phần dữ liệu.

## 4. Truy cập tuần tự và truy cập ngẫu nhiên

Hai thuật toán có cùng số phần tử được truy cập vẫn có thể có số I/O và thời gian thực tế khác nhau.

### 4.1. Truy cập tuần tự

Truy cập tuần tự đọc các phần tử theo thứ tự gần nhau trong bộ nhớ:

    for i = 0 to N - 1:
        process(A[i])

Khi mảng được lưu liên tục, hệ thống có thể đọc trước một khối và sử dụng nhiều phần tử trong khối đó. Một lượt quét cần O(N/B) lần truyền khối.

### 4.2. Truy cập ngẫu nhiên

Nếu mỗi truy vấn chọn một vị trí khó dự đoán:

    for each index i in query_indices:
        process(A[i])

các truy vấn có thể rơi vào những khối khác nhau. Nếu mỗi truy vấn gây một lần tải khối và không có lần nào tái sử dụng khối trong cache, q truy vấn có thể cần O(q) I/O.

Nếu q truy vấn phân bố trên N phần tử và nhiều truy vấn cùng rơi vào một khối, số I/O thực tế có thể thấp hơn q. Vì vậy, phải xem phân phối truy vấn và khả năng tái sử dụng khối.

### 4.3. Tính cục bộ không gian

Locality không gian là việc các địa chỉ gần nhau có xu hướng được truy cập trong cùng khoảng thời gian. Khi một phần tử được đọc, các phần tử lân cận thường được nạp cùng khối hoặc cache line.

Mảng liên tục thường tận dụng tốt tính cục bộ không gian. Cấu trúc dữ liệu có nhiều con trỏ và đối tượng phân tán có thể gây truy cập rời rạc.

### 4.4. Tính cục bộ thời gian

Locality thời gian là việc dữ liệu vừa được truy cập có khả năng được truy cập lại sớm. Nếu khối vẫn còn trong cache hoặc RAM, lần truy cập tiếp theo có thể không cần đọc từ tầng lưu trữ chậm hơn.

Thuật toán có thể cải thiện hiệu năng bằng cách:
- Tái sử dụng dữ liệu trước khi thay thế khối.
- Xử lý từng vùng dữ liệu hoàn chỉnh.
- Giảm số lần quay lại tệp.
- Dùng cấu trúc dữ liệu phù hợp với mẫu truy cập.

### 4.5. Ví dụ so sánh

| Cách truy cập | Số phần tử xử lý | I/O trong trường hợp bất lợi | Đặc điểm |
|---|---:|---:|---|
| Quét tuần tự | N | \(\Theta(N/B)\) | Mỗi khối mang nhiều phần tử được dùng |
| Truy cập ngẫu nhiên không tái sử dụng | q | Có thể \(\Theta(q)\) | Mỗi truy vấn có thể cần một khối riêng |
| Truy cập ngẫu nhiên có cache hit | q | Có thể thấp hơn q | Phụ thuộc phân phối và cache |
| Quét lặp p lần | pN | \(\Theta(pN/B)\) | Dữ liệu được đọc lại nhiều lượt |

Số phép toán RAM có thể giống nhau, nhưng cách sắp xếp truy cập quyết định lượng dữ liệu phải di chuyển.

## 5. Tìm kiếm: RAM và I/O

Tìm kiếm nhị phân trên mảng đã sắp xếp có O(log N) phép so sánh trong RAM. Nhưng nếu mảng nằm trên đĩa, mỗi lần truy cập một vị trí xa có thể gây một lần đọc khối.

### 5.1. Tìm kiếm nhị phân trên tệp

Tìm kiếm nhị phân liên tục chọn giữa trái và phải. Mỗi bước truy cập một vị trí ở khoảng giữa vùng tìm kiếm. Nếu các vị trí nằm trong những khối khác nhau và không được cache, số I/O có thể là O(log N).

Mặc dù số phép so sánh là O(log N), thuật toán có thể thực hiện gần một lần đọc khối cho mỗi mức.

### 5.2. B-tree

B-tree tổ chức nhiều khóa trong một nút có kích thước gần một khối hoặc một số ít khối. Mỗi lần đọc nút mang về nhiều khóa và nhiều con trỏ con.

Nếu một nút có thể chứa khoảng B khóa hoặc con trỏ theo mô hình đơn giản, chiều cao cây có thể là:

\[
O(\log_B N)
\]

Một truy vấn tìm kiếm cần số I/O theo chiều cao:

\[
O(\log_B N)
\]

Điều này thường ít hơn O(log N) lần đọc khối của tìm kiếm nhị phân trên bố trí không phù hợp.

### 5.3. Vì sao B-tree giảm I/O?

Một nút chứa nhiều khóa, nên một lần đọc khối cung cấp thông tin để loại bỏ nhiều nhánh tìm kiếm. Thay vì giảm không gian tìm kiếm theo hệ số 2 ở mỗi lần đọc, B-tree có thể giảm theo hệ số liên quan đến số nhánh của một nút.

B-tree được thiết kế để phù hợp với tầng lưu trữ truyền khối, đặc biệt khi dữ liệu không vừa RAM.

### 5.4. Tìm kiếm trong RAM và trong bộ nhớ ngoài

Nếu toàn bộ mảng đã nằm trong RAM, tìm kiếm nhị phân O(log N) có thể là lựa chọn tốt. Nếu dữ liệu nằm ngoài RAM và có nhiều truy vấn, chỉ mục dạng B-tree hoặc cấu trúc tương tự có thể giảm số lần I/O.

Cấu trúc chỉ mục cần chi phí xây dựng, cập nhật và lưu trữ. Khi dữ liệu thay đổi thường xuyên, các chi phí này phải được tính.

## 6. Sắp xếp: số phép so sánh và số I/O

Sắp xếp là ví dụ rõ ràng cho việc hai mô hình chi phí dẫn đến hai cách đánh giá khác nhau.

Trong RAM, sắp xếp so sánh có thể cần O(N log N) phép so sánh. Nếu dữ liệu không vừa RAM, thuật toán còn phải đọc và ghi các khối.

### 6.1. Merge sort trong RAM

Merge sort chia mảng thành hai nửa, sắp xếp đệ quy rồi trộn. Trong RAM, thời gian là O(N log N), và bộ nhớ phụ thường là O(N).

### 6.2. External merge sort

Khi N lớn hơn M, có thể sắp xếp ngoài bộ nhớ theo các giai đoạn:

1. Đọc một đoạn có tối đa M phần tử vào RAM.
2. Sắp xếp đoạn đó trong RAM.
3. Ghi đoạn đã sắp xếp ra tệp thành một run.
4. Lặp lại cho đến khi toàn bộ dữ liệu được chia thành các run.
5. Trộn nhiều run cùng lúc bằng các buffer trong RAM.
6. Lặp các lượt trộn cho đến khi chỉ còn một run đã sắp xếp.

### 6.3. Số run ban đầu

Nếu RAM chứa M phần tử, số run ban đầu xấp xỉ:

\[
R=\left\lceil\frac{N}{M}\right\rceil
\]

Mỗi run có thể được tạo bằng một lượt đọc và một lượt ghi trên phần dữ liệu tương ứng. Chi phí I/O của giai đoạn tạo run ở bậc:

\[
O\left(\frac{N}{B}\right)
\]

cho đọc và cùng bậc cho ghi.

### 6.4. Trộn nhiều run

Nếu RAM giữ được khoảng M/B buffer khối, ta có thể trộn khoảng M/B run cùng lúc, dành một buffer đầu vào cho mỗi run và một buffer đầu ra.

Số lượt trộn có bậc:

\[
O\left(\log_{M/B}\frac{N}{B}\right)
\]

Mỗi lượt đọc và ghi toàn bộ dữ liệu, cần O(N/B) I/O.

Vì vậy, external merge sort có cận:

\[
\boxed{
O\left(
\frac{N}{B}
\left(1+\log_{M/B}\frac{N}{B}\right)
\right)
}
\]

Trong miền N lớn hơn M và các tham số phù hợp, thường viết gọn:

\[
O\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

### 6.5. Cận dưới sắp xếp I/O

Trong mô hình external-memory comparison sorting chuẩn, với các điều kiện tham số phù hợp, cận dưới số lần truyền khối có dạng:

\[
\boxed{
\Omega\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
}
\]

Cận này áp dụng cho sắp xếp so sánh trong mô hình I/O, khi dữ liệu lớn hơn RAM và các khối được truyền giữa hai tầng bộ nhớ theo giả định của mô hình.

Nó không phải cận dưới số phép so sánh RAM. Nó giới hạn số lần truyền khối cần thiết trong mô hình ngoài bộ nhớ.

### 6.6. Hai cột chi phí cho cùng thuật toán

| Thước đo | External merge sort |
|---|---|
| RAM comparisons | Cùng bậc O(N log N) cho sắp xếp so sánh |
| RAM work | Bao gồm so sánh, di chuyển và trộn phần tử |
| I/O | \(O((N/B)\log_{M/B}(N/B))\) |
| RAM usage | O(M) phần tử theo cấu hình |
| Temporary storage | Có thể cần O(N) dữ liệu trung gian trên bộ nhớ ngoài |

Một thuật toán có thể tối ưu I/O mà vẫn thực hiện O(N log N) phép so sánh.

## 7. Blocking và xử lý theo khối

Blocking là kỹ thuật chia dữ liệu thành các vùng vừa bộ nhớ nhanh, xử lý vùng đó trước khi chuyển sang vùng tiếp theo.

### 7.1. Ý tưởng

Thay vì đọc một phần tử, xử lý một phần tử rồi chuyển sang một vị trí xa, ta:
- Nạp một khối hoặc tile.
- Thực hiện nhiều phép tính trên dữ liệu đang ở RAM/cache.
- Ghi kết quả hoặc chuyển sang khối kế tiếp.

Mục tiêu là tăng số phép tính hữu ích trên mỗi lần truyền dữ liệu.

### 7.2. Ví dụ nhân ma trận

Nhân hai ma trận vuông kích thước N x N bằng thuật toán ba vòng lặp thực hiện O(N³) phép nhân/cộng. Nếu duyệt theo thứ tự không phù hợp với bố trí hàng/cột, chương trình có thể liên tục nạp các vùng dữ liệu xa nhau.

Blocking chia ma trận thành các tile. Một tile của A, một tile của B và một tile tích lũy C được giữ trong bộ nhớ nhanh đủ lâu để tái sử dụng nhiều lần.

Với mô hình external-memory lý tưởng và điều kiện bộ nhớ đủ lớn để chứa các tile, thuật toán nhân ma trận cổ điển được blocking có thể đạt số I/O ở bậc:

\[
O\left(\frac{N^3}{B\sqrt M}+\frac{N^2}{B}\right)
\]

cho ma trận dày, với giả định mô hình và kích thước tile phù hợp. Thành phần \(N^2/B\) phản ánh ít nhất việc đọc/ghi ma trận ở dạng khối; thành phần đầu phản ánh truyền dữ liệu cần thiết cho phép tính.

Không nên dùng công thức này nếu bài toán thưa, dữ liệu nén, kích thước ma trận khác nhau hoặc mô hình lưu trữ không thỏa giả định.

### 7.3. Chọn kích thước tile

Tile quá nhỏ làm tăng số lần chuyển vùng dữ liệu và overhead vòng lặp. Tile quá lớn không vừa cache hoặc RAM và gây thay thế dữ liệu.

Kích thước phù hợp phụ thuộc:
- Dung lượng cache hoặc RAM dành cho tile.
- Kích thước phần tử.
- Số ma trận cần giữ đồng thời.
- Bố trí hàng/cột.
- Chính sách cache và vectorization của phần cứng.

### 7.4. Blocking có thay đổi số phép toán không?

Thông thường blocking không thay đổi số phép toán số học tiệm cận của thuật toán. Nó thay đổi thứ tự truy cập và số lần dữ liệu phải được nạp lại.

Đây là một ví dụ điển hình: cùng O(N³) phép toán RAM, nhưng số I/O và thời gian thực tế có thể khác nhiều.

## 8. Buffering và số luồng trộn

Buffer là vùng RAM dùng để giữ tạm dữ liệu được đọc hoặc chuẩn bị ghi.

### 8.1. Buffer đầu vào

Khi đọc một luồng dữ liệu tuần tự, buffer giữ một khối trong RAM. Chương trình lấy từng bản ghi từ buffer trước khi yêu cầu khối tiếp theo.

### 8.2. Buffer đầu ra

Khi ghi, chương trình tích lũy dữ liệu trong buffer rồi ghi thành khối. Ghi từng phần tử riêng lẻ có thể tạo nhiều yêu cầu nhỏ và overhead cao.

### 8.3. Trộn nhiều luồng

Khi trộn k run, ta cần buffer cho mỗi run đầu vào và một buffer đầu ra. Nếu mỗi buffer có B phần tử, bộ nhớ buffer xấp xỉ:

\[
(k+1)B
\]

phần tử.

Do tổng dung lượng buffer không vượt quá M, số run trộn đồng thời có bậc M/B.

### 8.4. Buffer lớn không phải luôn tốt hơn

Buffer lớn có thể giảm số lần gọi I/O nhỏ, nhưng chiếm RAM và có thể làm giảm số luồng có thể trộn đồng thời. Cần cân bằng:
- Kích thước khối thiết bị.
- Số luồng.
- Dung lượng RAM.
- Chi phí cấp phát và sao chép.
- Mức độ song song của I/O.

## 9. Cache, RAM, SSD và đĩa: nhiều tầng I/O

Máy tính hiện đại có nhiều tầng bộ nhớ: thanh ghi, cache L1/L2/L3, RAM, SSD, đĩa cứng và lưu trữ từ xa. Mỗi tầng có dung lượng, độ trễ và băng thông khác nhau.

### 9.1. Cùng một nguyên tắc, nhiều kích thước khối

Cache CPU truyền dữ liệu theo cache line. Thiết bị lưu trữ và hệ thống tệp có đơn vị khối hoặc trang riêng. Một chương trình có thể có locality tốt ở tầng cache nhưng vẫn phát sinh I/O ngoài bộ nhớ lớn.

Khi phân tích, cần xác định tầng nào đang được mô hình hóa và B đại diện cho kích thước khối ở tầng đó.

### 9.2. Cache miss và block transfer

Trong mô hình cache, một cache miss có thể khiến cả cache line được nạp từ tầng thấp hơn. Trong mô hình external-memory, một lần I/O truyền khối giữa RAM và bộ nhớ ngoài.

Hai khái niệm có liên quan nhưng không nhất thiết đồng nhất:
- Cache line có kích thước do kiến trúc CPU quy định.
- Page có kích thước do hệ điều hành/quản lý bộ nhớ quy định.
- Block của thiết bị có thể có kích thước khác.
- Một lần đọc logic của chương trình có thể được phục vụ từ cache mà không phát sinh truy cập thiết bị.

### 9.3. Tầng lưu trữ từ xa

Nếu dữ liệu nằm trên mạng hoặc dịch vụ lưu trữ từ xa, một yêu cầu có thể chịu độ trễ mạng, giới hạn thông lượng, retry và chi phí giao thức. Khi đó cần mở rộng mô hình để tính:
- Số request.
- Số byte truyền.
- Round-trip latency.
- Băng thông.
- Số kết nối và mức song song.
- Chi phí retry hoặc lỗi.

Không thể dùng một con số I/O khối đơn giản để mô tả mọi hệ thống phân tán.

## 10. Cấu trúc dữ liệu ngoài bộ nhớ

Cấu trúc dữ liệu ảnh hưởng trực tiếp đến số lần I/O vì nó quyết định dữ liệu được bố trí và truy cập ra sao.

### 10.1. Mảng đã sắp xếp

Mảng liên tục hỗ trợ quét tuần tự hiệu quả. Một đoạn N phần tử liên tiếp cần O(N/B) lần đọc khối.

Tìm kiếm nhị phân trên mảng có thể cần nhiều lần truy cập ở các vị trí khác nhau; nếu nhiều truy vấn, một chỉ mục phù hợp có thể tốt hơn.

### 10.2. B-tree

B-tree lưu nhiều khóa trong mỗi nút, thường thiết kế kích thước nút tương thích với page hoặc block. Tìm kiếm, chèn và xóa đi theo một đường từ gốc đến lá, với số lần I/O tỷ lệ chiều cao cây.

Chiều cao O(log_B N) trong mô hình có fan-out tỷ lệ B.

### 10.3. Hashing ngoài bộ nhớ

Bảng băm có thể hỗ trợ tra cứu trung bình tốt, nhưng cần xử lý bucket và overflow trên đĩa. Nếu một bucket không vừa RAM hoặc phân phối hash lệch, số I/O có thể tăng.

Các cấu trúc hashing ngoài bộ nhớ thường tổ chức bucket thành các trang/khối và tối ưu số lần truy cập cho thao tác tra cứu.

### 10.4. Log-structured và ghi tuần tự

Một số hệ thống tối ưu ghi bằng cách nối dữ liệu tuần tự vào log rồi hợp nhất các run theo thời gian. Điều này giảm ghi ngẫu nhiên nhưng có thể tạo chi phí compaction hoặc merge.

Khi đánh giá, phải tính cả:
- Ghi dữ liệu mới.
- Đọc/ghi trong quá trình hợp nhất.
- Chi phí dọn dẹp.
- Độ trễ truy vấn.
- Dung lượng tạm thời.

## 11. Phân tích thuật toán theo cả RAM và I/O

Một cách trình bày hữu ích là tạo hai cột chi phí cho từng giai đoạn.

### 11.1. Ví dụ quét và lọc tệp

Bài toán: đọc N bản ghi, giữ lại các bản ghi thỏa điều kiện và ghi kết quả.

Thuật toán:
1. Đọc tuần tự từng khối.
2. Kiểm tra từng bản ghi trong RAM.
3. Đưa bản ghi phù hợp vào buffer đầu ra.
4. Ghi buffer khi đầy.

Phân tích:
- Số lần kiểm tra: O(N).
- RAM work: O(N) nếu kiểm tra mỗi bản ghi trong O(1).
- I/O đọc: O(N/B).
- I/O ghi: O(K/B) nếu K bản ghi được giữ lại và ghi tuần tự.
- Bộ nhớ: O(B) hoặc O(M) tùy số buffer.

Nếu chỉ có một phần nhỏ dữ liệu được giữ, số I/O ghi có thể thấp hơn số I/O đọc.

### 11.2. Ví dụ join hai tệp đã sắp xếp

Nếu hai tệp đã sắp xếp theo cùng khóa, có thể dùng merge join:
- Đọc mỗi tệp tuần tự.
- So sánh khóa hiện tại.
- Tiến con trỏ ở tệp có khóa nhỏ hơn.
- Ghi các cặp khớp.

Nếu mỗi tệp có N và K bản ghi, số I/O đọc ở bậc O((N+K)/B), cộng I/O ghi kết quả.

Một nested-loop join có thể lặp lại việc quét một tệp cho từng bản ghi của tệp kia, dẫn đến I/O rất lớn nếu không có index hoặc buffer đủ lớn.

### 11.3. Ví dụ thuật toán có RAM work tốt nhưng I/O xấu

Một thuật toán có thể dùng hash map trong RAM và xử lý từng bản ghi. Nếu hash map lớn hơn RAM, các truy cập có thể gây page fault hoặc I/O ngẫu nhiên. Khi đó, cận O(N) thao tác hash trong RAM không phản ánh chi phí khi cấu trúc tràn ra đĩa.

Cần phân tích cấu trúc dữ liệu trong tầng lưu trữ thực tế, không chỉ giả định mọi ô hash map đều nằm trong RAM.

## 12. Cận dưới và giới hạn của mô hình I/O

Cận dưới I/O cho biết một bài toán cần ít nhất bao nhiêu lần truyền khối trong mô hình đã xác định.

### 12.1. Cận dưới quét

Nếu phải đọc mọi phần tử N và mỗi lần I/O mang về B phần tử, cần ít nhất:

\[
\Omega(N/B)
\]

lần đọc khối.

### 12.2. Cận dưới sắp xếp

Trong mô hình external-memory comparison sorting chuẩn, cận dưới có dạng:

\[
\Omega\left(
\frac{N}{B}\log_{M/B}\frac{N}{B}
\right)
\]

với điều kiện tham số phù hợp.

Cận này phản ánh số lần truyền khối cần thiết để phân biệt và sắp xếp dữ liệu trong mô hình so sánh ngoài bộ nhớ.

### 12.3. Cận dưới tìm kiếm

Với dữ liệu đã sắp xếp và cấu trúc dạng B-tree có fan-out tỷ lệ B, chiều cao có bậc log_B N. Một truy vấn tìm kiếm trên cấu trúc này cần số I/O tỷ lệ với chiều cao trong trường hợp xấu nhất, trừ khi một phần đường đi đã có trong cache.

### 12.4. Cận dưới phụ thuộc giả định

Cần nêu:
- Dữ liệu đầu vào có thể được đọc bao nhiêu phần tử mỗi lần.
- RAM chứa được bao nhiêu phần tử.
- Có được phép so sánh hay dùng phép toán khác.
- Có chỉ mục hoặc tiền xử lý hay không.
- Đầu ra có phải ghi ra ngoài bộ nhớ không.
- Đo trường hợp xấu nhất, kỳ vọng hay amortized.

Không được lấy cận I/O của sắp xếp so sánh áp dụng cho thuật toán radix hoặc mô hình có phép toán trên khóa nếu chứng minh không bao phủ các thao tác đó.

## 13. Đánh đổi CPU và I/O

Một thuật toán có thể chủ động dùng thêm CPU để giảm I/O.

### 13.1. Tính toán trên dữ liệu đã nạp

Khi một khối đã ở RAM, thực hiện thêm nhiều phép tính trên các phần tử trong khối thường rẻ hơn việc phải đọc lại khối từ thiết bị.

Ví dụ, thay vì đọc một khối nhiều lần cho nhiều phép kiểm tra, ta có thể thực hiện tất cả các kiểm tra cần thiết trong một lần nạp.

### 13.2. Nén dữ liệu

Nén có thể giảm số byte phải đọc/ghi, nhưng cần CPU để giải nén và có thể tăng bộ nhớ tạm.

Tổng thời gian phụ thuộc:
- Tỷ lệ nén.
- Tốc độ đọc thiết bị.
- Tốc độ giải nén.
- Mức song song.
- Khả năng truy cập ngẫu nhiên vào dữ liệu nén.

Nén không luôn giảm số phép I/O nếu khối được định nghĩa theo số phần tử thay vì số byte; cần xác định đúng đơn vị truyền.

### 13.3. Tiền xử lý và chỉ mục

Xây dựng chỉ mục tốn CPU và I/O, nhưng giảm số lần đọc khi truy vấn. Nếu có q truy vấn, tổng chi phí là:

\[
T_{\text{total}}=
T_{\text{build}}+
qT_{\text{query}}
\]

Tương tự, số I/O tổng phải cộng chi phí xây dựng, cập nhật và truy vấn. Chỉ mục có lợi khi tiết kiệm truy cập đủ nhiều để bù chi phí tạo và duy trì.

### 13.4. Khi nào thêm CPU là lựa chọn tốt?

Nếu thiết bị lưu trữ là nút thắt và CPU còn rảnh, thêm phép tính trong RAM có thể tăng hiệu năng tổng thể. Nếu CPU đã bão hòa hoặc dữ liệu không có locality, cùng chiến lược có thể không có lợi.

Cần đo cả CPU utilization, I/O wait, throughput và độ trễ.

## 14. Song song hóa I/O

I/O có thể được thực hiện bất đồng bộ hoặc song song để chồng lấp thời gian chờ với tính toán.

### 14.1. Double buffering

Trong khi CPU xử lý buffer A, hệ thống có thể đọc khối tiếp theo vào buffer B. Sau đó hai buffer đổi vai trò.

Cách này chồng lấp đọc và tính toán, nhưng cần đủ RAM cho cả hai buffer và điều phối đồng bộ chính xác.

### 14.2. Nhiều yêu cầu I/O đồng thời

Với SSD hoặc lưu trữ mạng, nhiều yêu cầu đang chờ có thể tăng throughput bằng cách tận dụng queue depth. Tuy nhiên:
- Số request không đồng nghĩa số byte.
- Quá nhiều request có thể tăng độ trễ.
- Truy cập ngẫu nhiên và tuần tự có đặc tính khác nhau.
- Thiết bị có giới hạn queue và băng thông.

### 14.3. Tổng I/O và thời gian tường

Nếu hai lần đọc độc lập, thời gian tường có thể được giảm bằng thực hiện đồng thời, nhưng tổng số byte và số phép I/O vẫn không đổi.

Cần phân biệt:
- Tổng work/I/O của hệ thống.
- Thời gian hoàn thành khi chạy song song.
- Số yêu cầu đồng thời.
- Băng thông và giới hạn thiết bị.

### 14.4. Song song có thể làm locality xấu đi

Nhiều worker cùng truy cập các vùng dữ liệu rời rạc có thể gây tranh chấp cache, tăng số lần đọc hoặc làm giảm hiệu quả truy cập tuần tự. Chia công việc theo các vùng liên tục và gán worker ổn định có thể cải thiện locality.

## 15. Đo thực nghiệm chi phí I/O

Benchmark cần được thiết kế để tách CPU work và I/O work.

### 15.1. Các số liệu nên ghi

- N: số bản ghi hoặc phần tử.
- B: kích thước khối hoặc page được dùng trong phân tích.
- Số lần đọc và ghi logic.
- Số byte đọc và ghi thực tế.
- Số cache miss hoặc page fault nếu công cụ hỗ trợ.
- CPU time.
- Wall-clock time.
- I/O wait.
- Throughput.
- Peak memory.
- Số lượt quét dữ liệu.
- Số lần truy cập ngẫu nhiên.

### 15.2. Cold cache và warm cache

Chạy lần đầu có thể đọc dữ liệu từ thiết bị; chạy lần sau có thể lấy phần lớn dữ liệu từ page cache của hệ điều hành.

Cần xác định benchmark đo:
- Cold-cache behavior.
- Warm-cache behavior.
- Hệ thống hỗn hợp trong vận hành thực tế.

Không được so sánh hai thuật toán nếu một thuật toán được chạy với dữ liệu đã cache còn thuật toán kia phải đọc từ thiết bị mà không ghi rõ.

### 15.3. Dữ liệu và bố trí

Dùng nhiều mẫu:
- Dữ liệu liên tục.
- Dữ liệu phân mảnh.
- Truy cập tuần tự.
- Truy cập ngẫu nhiên.
- Dữ liệu vừa RAM.
- Dữ liệu lớn hơn RAM.
- Tệp có bản ghi kích thước cố định và biến đổi.

Ghi lại cách sinh dữ liệu và seed để có thể tái lập.

### 15.4. Đo theo giai đoạn

Với external merge sort, đo riêng:
- Tạo run ban đầu.
- Mỗi lượt merge.
- Đọc và ghi tệp tạm.
- Sắp xếp trong RAM.
- Thời gian chờ I/O.
- Tổng thời gian và bộ nhớ.

Điều này giúp xác định giai đoạn nào là nút thắt.

### 15.5. Đừng nhầm số request với số I/O vật lý

Hệ điều hành, runtime, driver và thiết bị có thể gộp, tách, cache hoặc sắp xếp lại các request. Số lần gọi read() trong ứng dụng không nhất thiết bằng số lần truyền khối vật lý.

Khi báo cáo, phân biệt:
- Logical read/write calls.
- Block/page requests.
- Bytes transferred.
- Physical device operations nếu có công cụ đo đáng tin cậy.

## 16. Quy trình phân tích một thuật toán có dữ liệu ngoài RAM

Khi dữ liệu có thể lớn hơn bộ nhớ trong, hãy làm theo trình tự:

1. **Xác định kích thước dữ liệu N.** Đếm phần tử, bản ghi hoặc byte.
2. **Xác định dung lượng RAM M.** Phần bộ nhớ thực sự dành cho thuật toán.
3. **Xác định kích thước khối B.** Page, block hoặc cache line tùy tầng đang xét.
4. **Đếm RAM work.** So sánh, phép tính, truy cập mảng và xử lý từng bản ghi.
5. **Đếm I/O.** Mỗi lượt đọc/ghi truyền bao nhiêu khối?
6. **Xác định mẫu truy cập.** Tuần tự, ngẫu nhiên, theo khối hay theo cây?
7. **Xét locality.** Dữ liệu gần nhau có được dùng cùng lúc không? Dữ liệu vừa đọc có được tái sử dụng không?
8. **Tính buffer.** Có bao nhiêu luồng và mỗi luồng cần bao nhiêu bộ nhớ?
9. **Tính dữ liệu tạm.** Thuật toán có ghi run, chỉ mục hoặc kết quả trung gian ra đĩa không?
10. **Tách đọc và ghi.** Không gộp mọi thao tác thành một lượt không rõ nghĩa.
11. **Xét song song.** Các request có độc lập và có thể chồng lấp không?
12. **Đối chiếu cận dưới.** Bài toán có cận I/O nào trong cùng mô hình không?
13. **Benchmark theo tầng.** Đo cold/warm cache, bytes, request, CPU và wall time.
14. **Báo cáo giả định.** Nêu rõ mô hình, đơn vị chi phí và giới hạn hệ thống.

## 17. Ví dụ tổng hợp: chọn thuật toán cho một tệp lớn

Giả sử có một tệp N bản ghi, cần:
- Lọc bản ghi theo điều kiện.
- Sắp xếp bản ghi theo khóa.
- Trả lời nhiều truy vấn tìm khóa.

Có thể xem xét ba giai đoạn.

### 17.1. Lọc

Quét tuần tự toàn bộ tệp:
- RAM work: O(N).
- I/O đọc: O(N/B).
- I/O ghi kết quả: O(K/B), với K là số bản ghi được giữ.

Đây thường là cách phù hợp nếu mọi bản ghi đều cần được kiểm tra.

### 17.2. Sắp xếp

Nếu dữ liệu lọc vừa RAM, có thể dùng thuật toán sắp xếp trong RAM. Nếu không vừa, external merge sort tạo run và trộn nhiều lượt.

Cần tính:
- RAM work trong từng run và merge.
- Số lượt đọc/ghi toàn bộ dữ liệu.
- Dung lượng tệp tạm.
- Số I/O theo M và B.

### 17.3. Truy vấn

Nếu chỉ có một vài truy vấn, quét tệp hoặc tìm kiếm trên tệp đã sắp xếp có thể đủ. Nếu có nhiều truy vấn, xây dựng B-tree hoặc chỉ mục có thể giảm số lần truy cập.

Tổng chi phí phải bao gồm:
- Tạo chỉ mục.
- Lưu và cập nhật chỉ mục.
- Số I/O mỗi truy vấn.
- Tỷ lệ truy vấn cache hit.
- Chi phí khi dữ liệu thay đổi.

### 17.4. So sánh tổng thể

| Giai đoạn | RAM work | I/O chính |
|---|---|---|
| Lọc tuần tự | O(N) | O(N/B) đọc, O(K/B) ghi |
| Sắp xếp trong RAM | O(K log K) | Đọc/ghi dữ liệu nếu phải nạp và xuất |
| External merge sort | O(K log K) ở mức so sánh | \(O((K/B)\log_{M/B}(K/B))\) |
| Tìm kiếm bằng B-tree | O(log_B K) nút được xét | O(log_B K) đọc khối trong trường hợp xấu nhất |
| Quét để tìm từng truy vấn | O(K) mỗi truy vấn | O(K/B) mỗi truy vấn |

Bảng chỉ là mô hình bậc tăng trưởng. Hệ thống thực còn chịu ảnh hưởng của cache, kích thước bản ghi, nén, phân mảnh và phần cứng.

## 18. Những lỗi thường gặp

### 18.1. Đồng nhất O(N) phép toán với O(N) I/O

Một lượt quét N phần tử liên tục thường cần O(N/B) lần truyền khối, không phải một I/O cho mỗi phần tử. Ngược lại, truy cập ngẫu nhiên có thể cần gần một I/O cho mỗi truy vấn.

### 18.2. Bỏ qua ghi dữ liệu

Một thuật toán tạo kết quả hoặc run tạm phải ghi dữ liệu. Chỉ đếm lượt đọc sẽ đánh giá thiếu chi phí.

### 18.3. Giả định mọi dữ liệu vừa RAM

Nếu cấu trúc dữ liệu vượt RAM, các truy cập có thể gây page fault hoặc I/O. Cận RAM đơn giản không mô tả đầy đủ.

### 18.4. Nhầm cache hit với I/O thiết bị

Một lần truy cập mảng có thể được phục vụ từ CPU cache hoặc page cache. Số thao tác logic của ứng dụng không bằng số lần thiết bị được truy cập.

### 18.5. Dùng cận sắp xếp RAM cho mô hình I/O

O(N log N) phép so sánh không cho biết trực tiếp số lần truyền khối. Cần phân tích riêng cận I/O.

### 18.6. Bỏ qua kích thước buffer

Một thuật toán trộn k luồng cần buffer cho từng luồng. Nếu buffer chiếm hết M, không còn chỗ cho dữ liệu và cấu trúc điều khiển khác.

### 18.7. So sánh benchmark không cùng trạng thái cache

Một chương trình warm-cache và một chương trình cold-cache không thể so trực tiếp thời gian mà không giải thích điều kiện.

### 18.8. Chỉ báo cáo số request

Số request có thể khác số byte và số thao tác vật lý. Cần báo cáo cả số request logic, byte và số liệu thiết bị nếu có.

## 19. Bài tập tự kiểm tra

### Bài 1: Một lượt quét

Một tệp có N = 2.400.000 bản ghi, mỗi khối chứa B = 4.000 bản ghi. Một lượt đọc tuần tự cần bao nhiêu lần đọc khối?

**Đáp án tham khảo:**

\[
N/B=600
\]

Cần 600 lần đọc khối nếu dữ liệu chia hết theo B.

### Bài 2: Đọc và ghi

Nếu thuật toán đọc toàn bộ N phần tử rồi ghi toàn bộ N phần tử ra một tệp mới, số I/O tuần tự ở bậc nào?

**Đáp án tham khảo:**

\[
\Theta(N/B)
\]

cho đọc và cùng bậc cho ghi, tổng khoảng \(2N/B\) lần truyền khối.

### Bài 3: Truy cập ngẫu nhiên

Có q truy vấn ngẫu nhiên, mỗi truy vấn rơi vào một khối khác nhau và không có cache reuse. Số I/O có thể là bao nhiêu?

**Đáp án tham khảo:** \(\Theta(q)\), vì mỗi truy vấn cần nạp một khối riêng.

### Bài 4: B-tree

Vì sao B-tree có thể giảm số I/O so với tìm kiếm nhị phân trên một tệp lớn?

**Đáp án tham khảo:** Một nút chứa nhiều khóa và con trỏ, nên mỗi lần đọc khối có thể giảm không gian tìm kiếm theo hệ số lớn hơn 2. Chiều cao cây có bậc \(O(\log_B N)\).

### Bài 5: External merge sort

Trong external merge sort, nếu RAM giữ được M phần tử và khối có B phần tử, có thể trộn đồng thời khoảng bao nhiêu run khi dành một buffer cho mỗi run?

**Đáp án tham khảo:** Bậc \(M/B\) run, sau khi dành thêm buffer đầu ra và phần bộ nhớ phụ phù hợp.

### Bài 6: Cận sắp xếp I/O

Cận dưới I/O của external-memory comparison sorting có dạng nào?

**Đáp án tham khảo:**

\[
\Omega\left(\frac{N}{B}\log_{M/B}\frac{N}{B}\right)
\]

trong điều kiện tham số chuẩn của mô hình.

### Bài 7: Blocking

Blocking ma trận thường giảm loại chi phí nào?

**Đáp án tham khảo:** Nó cải thiện locality và giảm số lần truyền dữ liệu giữa các tầng bộ nhớ bằng cách tái sử dụng tile đã nạp. Số phép toán số học tiệm cận có thể giữ nguyên.

### Bài 8: RAM work và I/O

Hai thuật toán đều thực hiện O(N) phép kiểm tra. Một thuật toán quét tuần tự, thuật toán kia truy cập ngẫu nhiên mỗi phần tử. Chúng có nhất thiết cùng số I/O không?

**Đáp án tham khảo:** Không. Quét tuần tự thường cần O(N/B) I/O; truy cập ngẫu nhiên không tái sử dụng có thể cần O(N) I/O.

### Bài 9: Buffer

Nếu trộn k luồng với một buffer B phần tử cho mỗi luồng và một buffer đầu ra cùng kích thước, bộ nhớ buffer cần bao nhiêu?

**Đáp án tham khảo:**

\[
(k+1)B
\]

phần tử.

### Bài 10: Benchmark

Vì sao phải đo cả cold cache và warm cache?

**Đáp án tham khảo:** Cold cache có thể cần đọc dữ liệu từ tầng lưu trữ chậm; warm cache có thể phục vụ từ RAM/page cache. Hai trạng thái có thời gian và số I/O vật lý khác nhau.

### Bài 11: Tiền xử lý

Một chỉ mục tốn nhiều I/O để xây dựng nhưng giảm I/O mỗi truy vấn. Cần tính đại lượng tổng nào?

**Đáp án tham khảo:**

\[
I/O_{\text{total}}=
I/O_{\text{build}}+
q\cdot I/O_{\text{query}}
\]

cùng chi phí cập nhật chỉ mục nếu dữ liệu thay đổi.

### Bài 12: Cận dưới quét

Nếu mọi phần tử đều có thể ảnh hưởng đến đáp án, tại sao cần \(\Omega(N/B)\) lần đọc khối?

**Đáp án tham khảo:** Thuật toán phải quan sát N phần tử và mỗi lần đọc chỉ mang về tối đa B phần tử, nên cần ít nhất N/B lần đọc.

## 20. Ghi nhớ

Số phép toán RAM và số lần truy cập thiết bị đo hai loại chi phí khác nhau. Mô hình RAM thường đếm thao tác trên dữ liệu đã nằm trong bộ nhớ trong; mô hình I/O đếm số lần truyền khối giữa bộ nhớ ngoài và RAM. Với N phần tử và khối B phần tử, một lượt quét tuần tự cần \(\Theta(N/B)\) I/O nếu phải đọc toàn bộ dữ liệu.

Locality không gian và thời gian giúp tận dụng dữ liệu đã nạp. Truy cập tuần tự, buffering và blocking có thể giảm số lần truyền dữ liệu; truy cập ngẫu nhiên có thể gây nhiều lần nạp khối. B-tree giảm số I/O tìm kiếm nhờ lưu nhiều khóa trong một nút. External merge sort dùng các run và trộn nhiều luồng, đạt cận I/O bậc \((N/B)\log_{M/B}(N/B)\) trong mô hình và điều kiện thích hợp.

Khi phân tích thuật toán ngoài bộ nhớ, hãy báo cáo riêng RAM work, I/O đọc, I/O ghi, byte truyền, bộ nhớ, số lượt quét và thời gian thực tế. Đừng lấy số phép so sánh làm đại diện cho số lần truy cập thiết bị. Một thuật toán có thể làm thêm phép tính trong RAM nhưng nhanh hơn toàn hệ thống nhờ giảm I/O.

Cuối cùng, mọi cận I/O đều gắn với mô hình, kích thước khối, dung lượng RAM, loại thao tác và giả định đầu vào. Benchmark cần ghi rõ trạng thái cache, cấu hình thiết bị, dữ liệu và các giai đoạn đọc/ghi. Phân tích đúng cả RAM và I/O giúp lựa chọn thuật toán phù hợp khi dữ liệu lớn hơn bộ nhớ trong.
