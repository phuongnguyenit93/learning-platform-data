# Phân biệt số phép toán lý thuyết với thời gian đồng hồ

Khi phân tích một thuật toán, ta thường đếm số phép toán mà nó thực hiện theo kích thước đầu vào. Khi chạy chương trình, ta lại quan sát thời gian đồng hồ đã trôi qua từ lúc bắt đầu đến lúc kết thúc. Hai đại lượng này có liên quan, nhưng không giống nhau.

**Số phép toán lý thuyết** mô tả lượng công việc theo một mô hình tính toán đã chọn. **Thời gian đồng hồ (wall-clock time)** là thời gian thực tế người dùng phải chờ trong một lần chạy cụ thể, chịu ảnh hưởng của phần cứng, hệ điều hành, trình biên dịch, dữ liệu và môi trường thực thi. Đếm phép toán giúp hiểu cách chi phí tăng khi đầu vào lớn dần; đo thời gian giúp biết một chương trình cụ thể hoạt động ra sao trên một hệ thống cụ thể.

Bài học thuộc chương **Mô hình tính chi phí** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module nghiên cứu tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Để đánh giá giải pháp theo quy mô đầu vào, cần kết hợp mô hình chi phí trừu tượng với phép đo có kiểm soát.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt số phép toán, độ phức tạp tiệm cận, thời gian CPU và thời gian đồng hồ.
- Giải thích các giả định của mô hình RAM khi đếm thao tác.
- Xác định vì sao cùng một lớp độ phức tạp có thể cho thời gian chạy khác nhau.
- Nhận biết ảnh hưởng của hằng số, cache, bộ nhớ, I/O, trình biên dịch và hệ điều hành.
- Thiết kế phép đo thực nghiệm có thể lặp lại và so sánh công bằng.
- Kết hợp kết quả lý thuyết và kết quả đo để lựa chọn thuật toán.

## 1. Hai câu hỏi khác nhau

Khi nghiên cứu một thuật toán, ta có thể đặt hai câu hỏi:

1. **Khối lượng công việc tăng thế nào khi đầu vào lớn lên?** Đây là câu hỏi của phân tích lý thuyết. Ta chọn một mô hình tính toán, xác định thao tác cơ bản và đếm số lần thực hiện.
2. **Chương trình mất bao lâu trên máy đang chạy?** Đây là câu hỏi của đo thực nghiệm. Ta đo thời gian đã trôi qua trong một môi trường cụ thể.

Ví dụ, một thuật toán quét mảng \(n\) phần tử có thể thực hiện khoảng \(n\) lần kiểm tra. Ta mô tả số lần kiểm tra là \(\Theta(n)\). Nhưng kết luận đó không nói rằng chương trình sẽ chạy trong \(n\) mili giây, cũng không cho biết chính xác nó nhanh hơn chương trình khác bao nhiêu lần.

Một mô hình đơn giản có thể viết:

\[
C_A(n) = \text{số thao tác mà thuật toán } A \text{ thực hiện}
\]

Trong khi thời gian đồng hồ của một lần chạy có thể ký hiệu:

\[
W_A(x, E) = t_{\mathrm{end}} - t_{\mathrm{start}}
\]

Ở đây \(x\) là đầu vào cụ thể và \(E\) là môi trường thực thi, gồm máy tính, phần mềm, cấu hình và trạng thái hệ thống. \(C_A(n)\) thường là hàm lý thuyết theo kích thước đầu vào; \(W_A(x,E)\) là kết quả đo của một lần chạy cụ thể.

## 2. Đếm phép toán trong mô hình lý thuyết

### Chọn thao tác cơ bản

Phân tích thuật toán thường đếm những thao tác như:

- Phép gán hoặc cập nhật biến.
- Phép so sánh.
- Phép cộng, trừ, nhân hoặc chia.
- Truy cập một phần tử của mảng.
- Đọc hoặc ghi một trường dữ liệu.
- Gọi một thao tác trên cấu trúc dữ liệu.

Không phải bài toán nào cũng cần đếm mọi thao tác. Ta chọn thao tác phù hợp với câu hỏi đang nghiên cứu. Khi phân tích tìm kiếm, số phép so sánh thường là thước đo dễ hiểu. Khi phân tích sắp xếp bằng so sánh, số phép so sánh và số lần di chuyển phần tử có thể được xét riêng. Với thuật toán xử lý tệp lớn, số lần truyền khối I/O có thể quan trọng hơn số phép cộng.

Một phân tích tốt nêu rõ đang đếm thao tác nào. Cụm từ “thuật toán có \(n\) phép toán” có thể gây hiểu nhầm nếu thực ra ta chỉ đếm số lần lặp hoặc số phép so sánh.

### Mô hình RAM

Mô hình RAM (Random Access Machine) là một mô hình trừu tượng thường dùng để phân tích thuật toán tuần tự. Trong mô hình đơn giản, ta giả định:

- Máy có một tập thanh ghi hoặc ô nhớ có thể truy cập theo địa chỉ.
- Các thao tác cơ bản trên một từ máy, như cộng, so sánh hoặc đọc một ô nhớ, có chi phí hằng số.
- Các thao tác được thực hiện tuần tự, mỗi bước thực hiện một thao tác cơ bản.
- Chi phí của một thuật toán được ước lượng bằng tổng số thao tác cơ bản.

Giả định chi phí hằng số giúp ta tập trung vào cách số thao tác tăng theo đầu vào. Đây là một mô hình, không phải mô tả chính xác mọi chi tiết của CPU hiện đại.

Đặc biệt, giả định một số nguyên vừa trong một từ máy có thể không phù hợp với số nguyên có hàng triệu bit. Phép cộng hai số nguyên rất lớn cần thời gian phụ thuộc vào số bit của chúng. Khi độ dài biểu diễn dữ liệu là yếu tố quan trọng, cần dùng phân tích theo bit hoặc một mô hình chi tiết hơn.

### Đếm theo từng loại thao tác

Nếu thuật toán dùng nhiều loại thao tác, có thể lập bảng số lần thực hiện:

| Loại thao tác | Số lần thực hiện | Chi phí đơn vị trong mô hình |
| --- | ---: | ---: |
| Gán biến | \(N_a(n)\) | 1 |
| So sánh | \(N_c(n)\) | 1 |
| Truy cập mảng | \(N_m(n)\) | 1 |
| Phép toán số học | \(N_r(n)\) | 1 |

Trong mô hình gán cùng chi phí đơn vị, tổng số thao tác là:

\[
C_A(n) = N_a(n) + N_c(n) + N_m(n) + N_r(n)
\]

Ta cũng có thể dùng mô hình có trọng số:

\[
C_A(n) = \sum_i c_i N_i(n)
\]

trong đó \(c_i\) là trọng số quy ước cho loại thao tác thứ \(i\). Trọng số giúp mô hình phản ánh tốt hơn một số khác biệt, nhưng vẫn là giả định trừu tượng nếu chưa được hiệu chỉnh bằng dữ liệu của hệ thống thực tế.

### Ví dụ: một vòng lặp

~~~text
SUM(A, n):
    total = 0
    for i = 0 to n - 1:
        total = total + A[i]
    return total
~~~

Thân vòng lặp chạy \(n\) lần. Mỗi lần có một lần truy cập phần tử, một phép cộng và một phép gán. Nếu tính cả khởi tạo và trả về, số thao tác có dạng:

\[
C(n) = c_0 + c_1 n
\]

với \(c_0,c_1\) là các hằng số phụ thuộc quy ước đếm. Vì vậy:

\[
C(n) \in \Theta(n)
\]

Ta không cần biết chính xác từng hằng số để kết luận tốc độ tăng là tuyến tính. Nhưng nếu muốn dự đoán thời gian cho một kích thước cụ thể, các hằng số có thể quan trọng.

## 3. Độ phức tạp tiệm cận không phải thời gian tính bằng giây

Ký pháp \(O\), \(\Omega\) và \(\Theta\) mô tả quan hệ tăng trưởng của hàm chi phí khi kích thước đầu vào đủ lớn:

- \(O(f(n))\): cận trên tiệm cận.
- \(\Omega(f(n))\): cận dưới tiệm cận.
- \(\Theta(f(n))\): cận trên và cận dưới cùng bậc, tức cận chặt.

Ví dụ:

\[
T_1(n) = 5n + 20
\qquad
T_2(n) = 100n + 3
\]

Cả hai đều thuộc \(\Theta(n)\), nhưng hệ số và chi phí cố định khác nhau. Nếu \(n\) còn nhỏ, \(T_1\) có thể ít thao tác hơn. Nếu một thao tác trong thuật toán thứ nhất thực tế đắt hơn nhiều, thời gian đo có thể cho kết quả khác với phép đếm đơn giản.

Ký pháp tiệm cận thường bỏ qua:

- Hệ số hằng số.
- Các thành phần bậc thấp hơn.
- Chi phí khởi động hoặc chuẩn bị cố định.
- Khác biệt về chi phí giữa các loại thao tác.
- Đặc điểm của một bộ xử lý, hệ điều hành hoặc trình biên dịch cụ thể.

Do đó, \(\Theta(n)\) không có nghĩa hai chương trình chạy nhanh như nhau. Nó chỉ cho biết hai hàm chi phí có cùng tốc độ tăng tiệm cận theo biến \(n\) trong mô hình đã chọn.

### So sánh các lớp tăng trưởng

| Lớp chi phí | Ví dụ | Khi tăng gấp đôi \(n\), xu hướng tiệm cận |
| --- | --- | --- |
| \(\Theta(1)\) | Truy cập một ô mảng | Gần như không đổi |
| \(\Theta(\log n)\) | Tìm kiếm nhị phân | Tăng thêm một lượng nhỏ |
| \(\Theta(n)\) | Quét toàn bộ mảng | Gần gấp đôi |
| \(\Theta(n\log n)\) | Merge sort | Tăng hơn gấp đôi một chút |
| \(\Theta(n^2)\) | Xét mọi cặp phần tử | Gần gấp bốn |

Đây là xu hướng của hàm chi phí ở quy mô đủ lớn. Thời gian đồng hồ có thể chưa thể hiện rõ xu hướng đó trên dữ liệu nhỏ vì chi phí cố định, cache và nhiễu đo có thể chiếm tỷ trọng lớn.

## 4. Thời gian đồng hồ và thời gian CPU

### Thời gian đồng hồ

Thời gian đồng hồ là khoảng thời gian thực tế giữa hai mốc bắt đầu và kết thúc. Đây là thời gian người dùng chờ một thao tác hoàn thành. Nếu chương trình đợi ổ đĩa, mạng hoặc một tiến trình khác, thời gian chờ vẫn được tính.

Khi đo chương trình, nên dùng đồng hồ đơn điệu (monotonic clock) hoặc bộ đếm thời gian chuyên dụng của môi trường benchmark. Đồng hồ đơn điệu phù hợp để đo khoảng thời gian vì không bị thay đổi lùi hoặc tiến do đồng bộ giờ hệ thống.

### Thời gian CPU

Thời gian CPU đo lượng thời gian bộ xử lý đã dành để thực thi chương trình hoặc tiến trình. Nó có thể khác thời gian đồng hồ:

- Nếu chương trình chờ I/O trong khi CPU làm việc khác, thời gian đồng hồ tăng nhưng CPU time của chương trình có thể tăng rất ít.
- Nếu nhiều luồng chạy song song trên nhiều lõi, tổng CPU time cộng dồn của các luồng có thể lớn hơn thời gian đồng hồ.
- Nếu tiến trình bị hệ điều hành tạm dừng để nhường CPU cho tiến trình khác, thời gian đồng hồ vẫn trôi qua.

Vì vậy, khi báo cáo kết quả, hãy ghi rõ đang đo elapsed time, CPU time, thời gian xử lý một yêu cầu hay thông lượng của nhiều yêu cầu.

### Mô hình thời gian thực tế

Một cách hình dung đơn giản là:

\[
W \approx
\text{thời gian tính toán}
+ \text{thời gian chờ bộ nhớ}
+ \text{thời gian I/O}
+ \text{chi phí hệ thống}
\]

Các thành phần này có thể chồng lấp khi chương trình dùng bất đồng bộ hoặc song song, nên không phải lúc nào cũng cộng trực tiếp được. Công thức chỉ nhấn mạnh rằng thời gian đồng hồ phụ thuộc nhiều yếu tố ngoài số phép toán trừu tượng.

## 5. Vì sao một phép toán không luôn có cùng thời gian thực tế?

Trong mô hình lý thuyết, ta có thể xem nhiều thao tác là có chi phí hằng số. Trên máy tính thật, chi phí của chúng có thể khác nhau đáng kể.

### Bộ xử lý và tập lệnh

Phép cộng số nguyên nhỏ, phép chia, phép toán dấu phẩy động, phép mã hóa hoặc lời gọi hàm không nhất thiết có cùng độ trễ. Bộ xử lý cũng có thể thực hiện nhiều lệnh cùng lúc nếu chúng độc lập, dùng pipeline hoặc vector hóa.

Một trình biên dịch tối ưu có thể loại bỏ phép tính không ảnh hưởng đến kết quả, gộp nhiều thao tác, thay vòng lặp bằng lệnh vector hoặc sắp xếp lại lệnh trong giới hạn cho phép. Vì thế, số thao tác trong mã nguồn không nhất thiết bằng số lệnh máy được thực thi.

### Phân cấp bộ nhớ và cache

CPU truy cập dữ liệu nằm trong thanh ghi, cache và RAM với chi phí khác nhau. Truy cập tuần tự vào một mảng liên tục thường tận dụng cache và khả năng đọc trước của phần cứng. Truy cập các nút rời rạc trong danh sách liên kết có thể gây nhiều lần chờ bộ nhớ.

Hai thuật toán cùng thực hiện số lần truy cập logic tuyến tính có thể có thời gian khác nhau do tính cục bộ dữ liệu. Đây là một lý do khiến cấu trúc dữ liệu và cách bố trí bộ nhớ ảnh hưởng đến hiệu năng.

### Dự đoán nhánh và luồng điều khiển

CPU có thể dự đoán kết quả của câu lệnh rẽ nhánh để tiếp tục thực thi trước. Nếu dự đoán sai, một phần công việc đã thực hiện có thể phải loại bỏ và pipeline cần được nạp lại. Một vòng lặp có điều kiện dễ dự đoán có thể nhanh hơn vòng lặp có mẫu nhánh khó dự đoán, dù số lần lặp tương tự.

### Hệ điều hành và môi trường chạy

Thời gian đo còn chịu ảnh hưởng của:

- Tiến trình khác tranh chấp CPU, RAM, băng thông bộ nhớ hoặc thiết bị I/O.
- Lập lịch luồng và chuyển ngữ cảnh.
- Cấp phát và thu hồi bộ nhớ.
- Bộ gom rác của môi trường chạy nếu có.
- Biên dịch tại thời điểm chạy (JIT), tải thư viện và khởi tạo runtime.
- Chế độ tiết kiệm điện, giới hạn nhiệt và thay đổi tần số CPU.

### I/O và mạng

Đọc dữ liệu từ RAM, SSD, ổ đĩa từ hoặc dịch vụ mạng có độ trễ rất khác nhau. Một thuật toán có ít phép tính nhưng thực hiện nhiều truy cập mạng tuần tự có thể chậm hơn thuật toán tính toán nhiều hơn nhưng giữ dữ liệu trong bộ nhớ.

Nếu dữ liệu lớn hơn RAM, số lần đọc và ghi khối dữ liệu trở thành một phần quan trọng của mô hình chi phí. Trong trường hợp đó, đếm phép cộng hoặc phép so sánh đơn thuần chưa đủ để dự đoán thời gian.

## 6. Ví dụ: cùng lớp tiệm cận nhưng thời gian chạy khác nhau

### Quét mảng và duyệt danh sách liên kết

Cả hai cách duyệt \(n\) phần tử đều có thể thực hiện \(\Theta(n)\) bước:

- Mảng lưu phần tử liên tiếp trong bộ nhớ. Khi quét tuần tự, CPU thường tận dụng tốt cache và đọc trước.
- Danh sách liên kết lưu mỗi nút ở một vị trí có thể rời rạc. Muốn đến nút tiếp theo, chương trình phải đọc con trỏ của nút hiện tại; các lần truy cập có thể gây cache miss.

Về số phần tử cần thăm, cả hai đều tuyến tính. Về thời gian đồng hồ, cách quét mảng thường có lợi thế nhờ tính cục bộ bộ nhớ. Đây là khác biệt về chi phí thực tế của thao tác truy cập, không phải khác biệt về lớp tiệm cận.

### Thuật toán có chi phí chuẩn bị

Giả sử cần tìm một phần tử trong một tập dữ liệu:

- Quét tuyến tính không cần chuẩn bị, mỗi truy vấn tốn \(O(n)\).
- Xây dựng bảng băm cần thời gian và bộ nhớ chuẩn bị, sau đó truy vấn có thời gian kỳ vọng gần \(O(1)\) trong những giả định phù hợp.

Nếu chỉ có một truy vấn, thời gian xây dựng bảng băm có thể lớn hơn phần tiết kiệm được. Nếu có hàng nghìn truy vấn trên dữ liệu ít thay đổi, chi phí chuẩn bị có thể được phân bổ trên nhiều truy vấn.

Ta cần xác định đơn vị công việc đang so sánh: một truy vấn đơn lẻ hay toàn bộ vòng đời gồm chuẩn bị, truy vấn và cập nhật. Đếm phép toán phải bao gồm đúng các giai đoạn thuộc phạm vi đo.

## 7. Ví dụ: thuật toán tiệm cận tốt hơn chưa chắc nhanh hơn trên dữ liệu nhỏ

Insertion sort có thời gian xấu nhất \(\Theta(n^2)\), nhưng cài đặt đơn giản và ít chi phí phụ. Merge sort có thời gian \(\Theta(n\log n)\), nhưng cần chia bài toán, gọi đệ quy hoặc quản lý vùng nhớ tạm.

Với \(n\) nhỏ, chi phí cố định và hằng số của merge sort có thể khiến nó chạy lâu hơn insertion sort. Khi \(n\) tăng đủ lớn, thành phần bậc hai của insertion sort thường trở nên chi phối và merge sort có lợi thế.

Đây là lý do nhiều thư viện sắp xếp sử dụng thuật toán lai: dùng insertion sort cho các đoạn nhỏ và một thuật toán chia để trị hoặc thuật toán khác cho phần lớn dữ liệu. Ngưỡng chuyển đổi phụ thuộc ngôn ngữ, phần cứng và cài đặt, nên thường được xác định bằng đo thực nghiệm.

| Tiêu chí | Insertion sort | Merge sort |
| --- | --- | --- |
| Thời gian xấu nhất | \(\Theta(n^2)\) | \(\Theta(n\log n)\) |
| Bộ nhớ phụ điển hình | \(O(1)\) | \(O(n)\) với cách cài đặt phổ biến |
| Chi phí cố định | Thấp | Cao hơn do chia và trộn |
| Dữ liệu nhỏ | Có thể rất hiệu quả | Chi phí phụ có thể đáng kể |
| Dữ liệu lớn | Thường tăng chi phí nhanh | Có lợi thế tiệm cận |

Không nên rút ra một ngưỡng cụ thể chỉ từ bảng độ phức tạp. Ngưỡng thực tế phải được đo trên môi trường và dữ liệu mục tiêu.

## 8. Đo thời gian đồng hồ một cách có trách nhiệm

Một benchmark hữu ích cần mô tả rõ điều kiện đo. Quy trình sau giúp giảm sai lệch:

1. **Xác định câu hỏi:** đo thời gian một truy vấn, toàn bộ tác vụ, thông lượng hay độ trễ ở phân vị cao?
2. **Chọn đầu vào:** dùng nhiều kích thước và nhiều dạng dữ liệu, bao gồm trường hợp thường gặp và trường hợp biên.
3. **Xác định phạm vi:** quyết định có tính thời gian đọc dữ liệu, khởi tạo cấu trúc, cấp phát bộ nhớ và ghi kết quả hay không.
4. **Giữ môi trường nhất quán:** cùng máy, phiên bản chương trình, trình biên dịch, cấu hình và điều kiện chạy khi so sánh.
5. **Làm nóng khi cần:** với JIT, cache hoặc runtime có giai đoạn khởi tạo, chạy một số vòng làm nóng trước khi lấy mẫu.
6. **Đo bằng đồng hồ phù hợp:** dùng bộ đếm thời gian đơn điệu, có độ phân giải phù hợp với tác vụ.
7. **Lặp lại nhiều lần:** thu thập nhiều mẫu và báo cáo trung vị, phân vị hoặc khoảng biến thiên.
8. **Giảm nhiễu:** tránh chạy tác vụ nặng khác đồng thời, giữ nguồn điện và chế độ hiệu năng ổn định nếu có thể.
9. **Kiểm tra kết quả:** bảo đảm chương trình thật sự thực hiện công việc cần đo và kết quả không bị tối ưu loại bỏ.
10. **Công bố điều kiện:** ghi rõ phần cứng, phần mềm, kích thước đầu vào, số lần chạy và cách tổng hợp số liệu.

### Đo latency và throughput

Hai chỉ số thường dùng trong hệ thống phục vụ yêu cầu là:

- **Latency (độ trễ):** thời gian từ khi một yêu cầu bắt đầu đến khi yêu cầu đó hoàn thành.
- **Throughput (thông lượng):** số yêu cầu hoặc đơn vị công việc hoàn thành trong một đơn vị thời gian.

Một hệ thống có thể tăng throughput bằng cách xử lý nhiều yêu cầu song song nhưng làm latency của một số yêu cầu tăng do tranh chấp tài nguyên. Khi đánh giá, phải chọn chỉ số phù hợp với mục tiêu sử dụng.

### Trung vị và phân vị

Thời gian chạy có thể biến động giữa các lần đo. Trung bình số học nhạy với một số lần chạy bất thường. Trung vị cho biết mẫu ở giữa sau khi sắp xếp; phân vị 95 (p95) là ngưỡng mà khoảng 95% mẫu không vượt qua. Với dịch vụ trực tuyến, p95 hoặc p99 thường quan trọng vì người dùng chịu ảnh hưởng từ các yêu cầu chậm ở đuôi phân phối.

Không có một thống kê phù hợp cho mọi câu hỏi. Báo cáo nên nêu cách tổng hợp, số lượng mẫu và độ biến thiên, thay vì chỉ đưa ra một con số đẹp nhất.

## 9. Phân tích và benchmark bổ sung cho nhau

Phân tích lý thuyết và đo thực nghiệm trả lời những câu hỏi khác nhau:

| Phân tích lý thuyết | Đo thực nghiệm |
| --- | --- |
| Mô tả tốc độ tăng theo kích thước đầu vào | Đo thời gian trên một môi trường cụ thể |
| Có thể lập luận cho đầu vào lớn mà chưa cần chạy hết | Chỉ quan sát các đầu vào và lần chạy đã thử |
| Giúp phát hiện thuật toán tăng quá nhanh | Giúp đánh giá hằng số, cache, I/O và chi phí hệ thống |
| Phụ thuộc mô hình tính toán và giả định | Phụ thuộc phần cứng, phần mềm, dữ liệu và điều kiện đo |
| Không dự đoán chính xác mili giây | Không chứng minh cận tiệm cận hay độ khó của bài toán |

Ví dụ, nếu phép đo cho thấy thời gian gần gấp đôi khi \(n\) tăng gấp đôi, đó là dấu hiệu phù hợp với tăng trưởng tuyến tính trong vùng dữ liệu đã đo. Nhưng nó không chứng minh thuật toán có độ phức tạp \(\Theta(n)\). Một thuật toán bậc hai có thể trông gần tuyến tính trên một khoảng \(n\) nhỏ do chi phí cố định chi phối.

Ngược lại, nếu lý thuyết dự đoán \(O(n\log n)\) nhưng benchmark chậm, hãy kiểm tra hằng số, số lần cấp phát, cache miss, truy cập ngẫu nhiên, I/O, tranh chấp luồng và cách cài đặt. Kết quả đo bất thường có thể chỉ ra một nút thắt mà mô hình trừu tượng chưa tính đến.

## 10. Ví dụ phân tích và đo một phép tìm kiếm

Giả sử cần tìm giá trị \(x\) trong mảng có \(n\) phần tử.

### Phân tích số phép so sánh

Với tìm kiếm tuyến tính:

- Nếu \(x\) ở đầu mảng, có thể chỉ cần một phép so sánh.
- Nếu \(x\) ở cuối hoặc không tồn tại, cần đến \(n\) phép so sánh.
- Thời gian xấu nhất là \(\Theta(n)\).

Với tìm kiếm nhị phân trên mảng đã sắp xếp:

- Mỗi phép so sánh loại bỏ khoảng một nửa miền còn lại.
- Số phép so sánh tối đa tăng theo \(\log_2 n\).
- Thời gian xấu nhất là \(O(\log n)\).

Về mặt số phép so sánh, tìm kiếm nhị phân có tốc độ tăng tốt hơn khi \(n\) lớn. Tuy nhiên, hai thuật toán có tiền điều kiện khác nhau: tìm kiếm nhị phân cần dữ liệu có thứ tự.

### Đo thời gian đồng hồ

Để so sánh công bằng, cần tách thời gian sắp xếp mảng khỏi thời gian truy vấn nếu câu hỏi chỉ là tốc độ tìm kiếm trên mảng đã chuẩn bị. Nếu hệ thống thực tế phải nhận mảng chưa sắp xếp rồi mới tìm, thời gian sắp xếp phải được tính vào tổng chi phí.

Với \(n\) nhỏ, tìm kiếm tuyến tính có thể nhanh vì truy cập tuần tự và ít nhánh phức tạp. Với \(n\) lớn, số phép so sánh của nó tăng tuyến tính, trong khi tìm kiếm nhị phân tăng logarit. Thời gian đo cho biết điểm chuyển đổi trên hệ thống đang xét; phân tích tiệm cận giải thích vì sao tìm kiếm nhị phân có lợi thế khi quy mô tăng.

## 11. Những nhầm lẫn thường gặp

- **Đồng nhất một phép toán lý thuyết với một chu kỳ CPU:** mô hình RAM quy ước chi phí, còn CPU hiện đại có pipeline, cache, vector hóa và độ trễ khác nhau giữa các thao tác.
- **Cho rằng \(\Theta(n)\) nghĩa là chạy trong \(n\) giây:** ký pháp tiệm cận mô tả tốc độ tăng, không phải đơn vị thời gian.
- **So sánh hai thuật toán chỉ bằng Big-O:** hằng số, chi phí cố định, bộ nhớ và tính cục bộ dữ liệu có thể quyết định kết quả trên quy mô thực tế.
- **Bỏ qua chi phí chuẩn bị:** cấu trúc chỉ mục hoặc dữ liệu đã sắp xếp có thể giúp truy vấn nhanh nhưng cần tính chi phí xây dựng và cập nhật.
- **Đo một lần rồi kết luận:** một lần chạy có thể bị ảnh hưởng bởi cache, tiến trình nền hoặc khởi động runtime.
- **Chỉ đo thời gian CPU:** nếu chương trình chờ I/O hoặc mạng, thời gian đồng hồ có thể quan trọng hơn.
- **Chỉ đo thời gian đồng hồ:** khi nghiên cứu tính toán song song, CPU time, số bộ xử lý và mức sử dụng tài nguyên cũng có thể cần thiết.
- **Dùng benchmark để chứng minh độ phức tạp:** benchmark cung cấp bằng chứng thực nghiệm cho các trường hợp đã thử, không thay thế chứng minh toán học.
- **Đo phần khác với điều người dùng trải nghiệm:** nếu người dùng phải chờ cả đọc dữ liệu, xử lý và ghi kết quả, chỉ đo vòng lặp lõi sẽ không phản ánh độ trễ đầu cuối.

## 12. Quy trình đánh giá một thuật toán trong thực tế

Khi cần đánh giá một giải pháp, hãy kết hợp hai góc nhìn theo trình tự:

1. Mô tả bài toán, đầu vào hợp lệ và kích thước đầu vào.
2. Chứng minh thuật toán trả kết quả đúng và kết thúc.
3. Chọn mô hình tính toán phù hợp với môi trường: RAM, theo bit, I/O hoặc song song.
4. Xác định thao tác cơ bản và đếm số lần thực hiện.
5. Rút gọn hàm chi phí và nêu rõ cận tiệm cận, trường hợp đang xét.
6. Phân tích bộ nhớ và những tài nguyên có thể trở thành nút thắt.
7. Thiết kế benchmark với dữ liệu đại diện và phạm vi đo rõ ràng.
8. Lặp lại phép đo, báo cáo thống kê và điều kiện thực nghiệm.
9. Đối chiếu kết quả với mô hình, giải thích chênh lệch bằng hằng số hoặc đặc điểm hệ thống.
10. Chọn thuật toán dựa trên cả quy mô dự kiến, yêu cầu tài nguyên và mục tiêu vận hành.

## Kết luận

Số phép toán lý thuyết cho biết lượng công việc của thuật toán theo một mô hình tính toán. Thời gian đồng hồ cho biết người dùng phải chờ bao lâu trong một lần chạy trên môi trường cụ thể. Ký pháp tiệm cận giúp so sánh tốc độ tăng khi đầu vào lớn dần; benchmark giúp hiểu hằng số, chi phí hệ thống và hiệu năng của một cài đặt thực tế.

Không nên dùng một đại lượng để thay thế đại lượng kia. Một thuật toán có lớp tiệm cận tốt vẫn có thể chậm trên dữ liệu nhỏ do chi phí cố định; hai thuật toán cùng lớp tiệm cận vẫn có thể khác nhau đáng kể do cache, I/O và cách cài đặt. Phân tích đúng mô hình, đo đúng phạm vi và công bố điều kiện thực nghiệm giúp ta đưa ra lựa chọn có cơ sở cho quy mô đầu vào và môi trường triển khai cụ thể.
