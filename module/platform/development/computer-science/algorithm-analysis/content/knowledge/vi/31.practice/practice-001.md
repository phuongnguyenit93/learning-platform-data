# Quy trình đọc mã, xác định tham số và chọn mô hình chi phí

Phân tích độ phức tạp của một chương trình bắt đầu từ mã và kết thúc ở một mô hình toán học có thể giải thích được. Ta cần hiểu chương trình thực sự làm gì, xác định kích thước đầu vào nào chi phối công việc, đếm những thao tác có ý nghĩa, rồi chọn mô hình chi phí phù hợp với môi trường thực thi. Nếu bỏ qua một bước, kết quả dễ sai: lấy số dòng làm thời gian chạy, chỉ dùng n dù đầu vào có nhiều chiều, giả định mọi phép toán đều tốn O(1), hoặc dùng mô hình RAM cho một thuật toán bị giới hạn bởi I/O.

Một quy trình tốt không chỉ cho ra một ký hiệu như O(n log n). Nó còn nêu rõ n là gì, những tham số nào được giữ độc lập, trường hợp đầu vào nào đang xét, phép toán nào được tính, bộ nhớ nào được đo và giả định nào làm cho kết luận đúng. Cùng một đoạn mã có thể có nhiều mô hình hợp lệ: thời gian RAM, độ phức tạp theo số bit, số lần đọc khối dữ liệu, work và span trong môi trường song song, hoặc thời gian thực nghiệm trên một cấu hình cụ thể.

Bài học này xây dựng một quy trình đọc mã có thể áp dụng cho vòng lặp, đệ quy, cấu trúc dữ liệu và chương trình xử lý dữ liệu. Ta sẽ đi từ ngữ nghĩa và tham số đầu vào đến phép đếm thao tác, sau đó lựa chọn mô hình RAM, bit, I/O, khấu hao, xác suất hoặc song song. Các ví dụ minh họa cách phân tích một lượt duyệt, vòng lặp lồng nhau, hai con trỏ, sắp xếp rồi truy vấn, BFS và thuật toán đệ quy.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, ta phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm. Bài học thuộc chương **Thực hành tổng hợp** và tập trung vào quy trình đọc mã, xác định tham số và chọn mô hình chi phí.

Sau bài học, bạn có thể:

- Đọc mã theo luồng điều khiển và luồng dữ liệu trước khi đếm thao tác.
- Phát biểu đầu vào, đầu ra, điều kiện hợp lệ và bất biến cần giữ.
- Xác định một hay nhiều tham số kích thước như n, m, V, E, q hoặc số bit.
- Phân biệt kích thước dữ liệu, giá trị số học và độ dài biểu diễn của chúng.
- Đếm số lần thực hiện vòng lặp, lời gọi hàm và thao tác cấu trúc dữ liệu.
- Phân tích vòng lặp lồng nhau, vòng lặp phụ thuộc và vòng lặp có điều kiện dừng.
- Lập hệ thức truy hồi cho lời gọi đệ quy và xác định độ sâu ngăn xếp.
- Chọn mô hình RAM, bit, I/O, khấu hao, xác suất hoặc song song theo câu hỏi.
- Phân tích thời gian, bộ nhớ phụ và lượng dữ liệu truyền riêng biệt.
- Kiểm tra kết quả bằng cận trên, cận dưới và đo thực nghiệm phù hợp.

## 1. Quy trình tổng quát: từ mã đến mô hình

Một quy trình phân tích có thể chia thành tám bước. Các bước này không phải thủ tục máy móc; chúng giúp bảo đảm kết luận gắn với đúng chương trình và đúng câu hỏi.

1. Xác định nhiệm vụ của chương trình và hợp đồng đầu vào/đầu ra.
2. Xác định các tham số biểu diễn kích thước và cấu trúc dữ liệu.
3. Đọc luồng điều khiển: điều kiện, vòng lặp, đệ quy, nhánh và thoát sớm.
4. Đọc luồng dữ liệu: biến nào thay đổi, cấu trúc nào được truy cập, dữ liệu nào được sao chép.
5. Chọn phép toán cơ sở và mô hình chi phí.
6. Lập biểu thức đếm hoặc hệ thức truy hồi cho thời gian và bộ nhớ.
7. Rút gọn tiệm cận, nêu trường hợp và giả định.
8. Kiểm tra bằng cận, ví dụ biên và thực nghiệm nếu cần.

### 1.1. Trả lời câu hỏi trước khi đếm

Trước khi xem một vòng lặp có bao nhiêu lần chạy, hãy trả lời:
- Chương trình giải bài toán nào?
- Đầu vào có dạng gì?
- Đầu ra cần tạo ra là gì?
- Có điều kiện hợp lệ nào được giả định?
- Chương trình có thể dừng sớm không?
- Có trạng thái nào được giữ giữa nhiều lần gọi không?
- Đang phân tích một lần chạy, một chuỗi thao tác hay toàn bộ vòng đời dữ liệu?

Ví dụ, một hàm tìm kiếm có thể được gọi một lần trên mảng đã sắp xếp, hoặc được gọi một triệu lần sau khi chương trình phải xây chỉ mục. Hai tình huống có chi phí tổng khác nhau.

### 1.2. Không bắt đầu bằng số dòng mã

Số dòng mã không đo lượng công việc:
- Một dòng có thể gọi hàm sắp xếp O(n log n).
- Một dòng có thể duyệt toàn bộ đồ thị.
- Một biểu thức có thể nhân hai số nguyên rất lớn.
- Một vòng lặp ngắn có thể thực hiện hàng triệu lần.
- Một dòng ghi tệp có thể chờ thiết bị lưu trữ.

Đơn vị phân tích là các thao tác và phụ thuộc của chúng, không phải số dòng.

### 1.3. Tách đúng đắn khỏi chi phí

Trước tiên cần hiểu chương trình có thực hiện đúng nhiệm vụ không. Sau đó mới phân tích chi phí của đường thực thi.

Một chương trình sai có thể chạy rất nhanh. Một chương trình đúng có thể có độ phức tạp cao. Hai câu hỏi cần được kiểm tra riêng, dù việc chứng minh đúng đắn thường cung cấp bất biến hữu ích cho phân tích.

## 2. Đọc hợp đồng và ngữ nghĩa của mã

### 2.1. Đầu vào và đầu ra

Ghi lại:
- Kiểu và số lượng đối tượng đầu vào.
- Miền giá trị hợp lệ.
- Có cho phép đầu vào rỗng không.
- Có phần tử trùng lặp không.
- Có thứ tự sẵn hay không.
- Đầu ra có kích thước phụ thuộc đầu vào không.
- Có yêu cầu ổn định, chính xác hoặc thứ tự cụ thể không.

Ví dụ, với một đồ thị G=(V,E), kích thước không chỉ là số đỉnh V mà còn có số cạnh E. Một thuật toán duyệt danh sách kề thường phụ thuộc cả hai.

### 2.2. Điều kiện tiền xử lý

Một hàm có thể giả định dữ liệu đã được sắp xếp, đồ thị đã được kiểm tra, hoặc chỉ mục đã được xây dựng. Hãy xác định điều kiện đó được bảo đảm ở đâu.

Nếu hàm chỉ được gọi sau tiền xử lý, có thể phân tích riêng:
- Chi phí tiền xử lý.
- Chi phí mỗi lần gọi.
- Tổng chi phí khi gọi q lần.

Không được âm thầm bỏ qua tiền xử lý nếu nó được thực hiện trong cùng quy trình ứng dụng.

### 2.3. Bất biến và trạng thái

Bất biến giúp hiểu số lần thao tác:
- Con trỏ trái luôn nhỏ hơn hoặc bằng con trỏ phải.
- Hàng đợi BFS chứa các đỉnh đã phát hiện nhưng chưa xử lý.
- Heap luôn thỏa tính chất heap.
- Mảng đã xử lý có một tiền tố được sắp xếp.
- Biến đếm luôn bằng số phần tử đã thỏa điều kiện.

Bất biến cũng giúp chứng minh vòng lặp tiến triển và không chạy vô hạn.

### 2.4. Tác dụng phụ

Ghi lại các thao tác:
- Cấp phát hoặc giải phóng bộ nhớ.
- Sao chép mảng hoặc chuỗi.
- Đọc/ghi tệp.
- Truy cập mạng.
- Khóa và đồng bộ.
- Cập nhật cấu trúc dữ liệu.
- Gọi thư viện bên ngoài.

Các tác dụng phụ có thể quyết định mô hình chi phí. Một lệnh gọi hàm thư viện không phải mặc nhiên là O(1); cần biết hợp đồng hoặc phân tích triển khai nếu nó quan trọng.

## 3. Xác định tham số kích thước

Tham số là những đại lượng mô tả quy mô đầu vào hoặc công việc. Một bài toán có thể cần nhiều tham số độc lập.

### 3.1. Các tham số thường gặp

| Bài toán hoặc cấu trúc | Tham số gợi ý | Ý nghĩa |
|---|---|---|
| Mảng, danh sách | n | Số phần tử |
| Hai chuỗi | n, m | Độ dài từng chuỗi |
| Ma trận | r, c | Số hàng và số cột |
| Đồ thị | V, E | Số đỉnh và số cạnh |
| Cây | n, h | Số nút và chiều cao |
| Truy vấn trên cấu trúc | n, q | Kích thước dữ liệu và số truy vấn |
| Bảng băm | n, capacity, load factor | Số khóa, dung lượng và hệ số tải |
| Số nguyên lớn | b hoặc L | Số bit hoặc số chữ số |
| Văn bản | N, alphabet | Độ dài và kích thước bảng ký tự |
| Tác vụ song song | W, S, P | Work, span và số bộ xử lý |
| Xử lý ngoài bộ nhớ | N, B, M | Số phần tử, kích thước khối và bộ nhớ trong |

Không nên ép mọi bài toán vào một tham số n nếu điều đó làm mất thông tin quan trọng.

### 3.2. Một tham số hay nhiều tham số?

Giả sử thuật toán so sánh hai mảng có độ dài n và m. Thời gian có thể là:

\[
T(n,m)=O(n+m)
\]

Nếu chỉ đặt N=n+m, ta có thể viết O(N), nhưng biểu thức hai tham số cho biết rõ phần đóng góp của từng mảng.

Với đồ thị, O(V+E) thể hiện chi phí tăng theo cả đỉnh và cạnh. Viết O(V²) có thể là một cận hợp lệ trong đồ thị đơn vì E=O(V²), nhưng có thể quá lỏng đối với đồ thị thưa.

### 3.3. Tham số độc lập và quan hệ giữa chúng

Cần ghi quan hệ cấu trúc:
- Đồ thị đơn có E=O(V²).
- Cây có n nút có đúng n−1 cạnh nếu là cây không rỗng.
- Mảng có n phần tử và mỗi phần tử có độ dài biến thiên có thể cần thêm tham số L.
- Một chuỗi có N ký tự nhưng bảng chữ cái có kích thước \(\sigma\).

Nếu rút gọn bằng quan hệ giữa tham số, hãy nêu giả định đó.

### 3.4. Giá trị số không đồng nghĩa kích thước biểu diễn

Một biến x có giá trị rất lớn không nhất thiết được lưu bằng một từ máy cố định. Trong mô hình số nguyên tùy ý, chi phí phụ thuộc số bit:

\[
b=\lceil\log_2(|x|+1)\rceil
\]

Đọc hoặc cộng hai số có b bit có chi phí tăng theo b trong mô hình bit. Nếu coi mọi phép toán số học là O(1), ta đang dùng giả định RAM từ máy có giới hạn từ, không phải mô hình bit tổng quát.

### 3.5. Đầu ra cũng có kích thước

Nếu thuật toán phải in hoặc tạo ra k phần tử, chỉ riêng việc ghi đầu ra đã cần ít nhất \(\Omega(k)\) thao tác trong mô hình tính toán tuần tự thông thường. Không được báo thời gian nhỏ hơn chi phí cần thiết để xuất kết quả mà không giải thích đầu ra được biểu diễn ngầm hoặc trì hoãn.

## 4. Đọc luồng điều khiển

Sau khi xác định tham số, hãy lần theo mọi đường thực thi có thể.

### 4.1. Lệnh tuần tự

Nếu hai đoạn A và B chạy lần lượt, tổng thời gian là:

\[
T(n)=T_A(n)+T_B(n)
\]

Trong ký hiệu tiệm cận, nếu cả hai đều không âm:

\[
O(f(n))+O(g(n))=O(f(n)+g(n))
\]

Với các hàm tăng trưởng thông dụng, số hạng lớn nhất thường chi phối, nhưng cần giữ các tham số độc lập nếu chúng không thể so sánh.

### 4.2. Nhánh điều kiện

Với cấu trúc if/else, phân tích các nhánh:
- Best-case có thể đi nhánh rẻ.
- Worst-case lấy nhánh có chi phí lớn nhất có thể xảy ra.
- Average-case cần phân phối xác suất cho từng nhánh.

Nếu điều kiện chỉ đọc một phần tử, chi phí kiểm tra có thể O(1) trong mô hình RAM. Nhưng nếu điều kiện so sánh hai chuỗi hoặc hai số nguyên lớn, chi phí có thể phụ thuộc độ dài.

### 4.3. Thoát sớm

Các lệnh break, return hoặc exception có thể làm số vòng lặp thay đổi theo đầu vào.

Ví dụ, tìm phần tử đầu tiên thỏa điều kiện:
- Best-case: phần tử đầu tiên thỏa, chỉ kiểm tra một phần tử.
- Worst-case: không có phần tử thỏa, kiểm tra toàn bộ n phần tử.
- Average-case: phụ thuộc xác suất và vị trí phần tử đầu tiên thỏa.

Không thể gán một con số duy nhất nếu chưa nêu trường hợp.

### 4.4. Vòng lặp phụ thuộc dữ liệu

Một vòng while có điều kiện dựa trên giá trị đang thay đổi. Hãy xác định:
- Biến điều khiển bắt đầu ở đâu.
- Mỗi vòng thay đổi biến thế nào.
- Đại lượng nào tiến gần điều kiện dừng.
- Có thể chứng minh số vòng bị chặn không.
- Có trường hợp không dừng không.

Một vòng lặp không có tiến triển được chứng minh có thể không có cận thời gian hữu hạn.

## 5. Đếm thao tác cơ sở

### 5.1. Chọn đơn vị đếm

Trong mô hình RAM đơn giản, có thể đếm:
- Phép gán.
- Phép cộng, trừ, nhân, chia.
- So sánh.
- Truy cập phần tử mảng.
- Đọc/ghi biến.
- Nhảy và kiểm tra điều kiện.

Không nhất thiết phải đếm mọi lệnh máy. Chọn một tập thao tác nhất quán đủ để phân tích bậc tăng trưởng.

### 5.2. Chi phí hằng số

Nếu một câu lệnh thực hiện số thao tác cố định không phụ thuộc n, chi phí là O(1) trong mô hình đang dùng.

Ví dụ, truy cập A[i] là O(1) trong mô hình RAM khi i là chỉ số từ máy và mảng hỗ trợ truy cập ngẫu nhiên. Nếu A là danh sách liên kết, truy cập phần tử thứ i có thể là O(i).

### 5.3. Hàm đếm chính xác

Có thể viết:

\[
T(n)=c_0+c_1n
\]

hoặc:

\[
T(n)=c_0+c_1n+c_2n^2
\]

Các hằng số phụ thuộc chi phí từng thao tác. Khi chỉ cần bậc tiệm cận, ta rút gọn thành O(n) hoặc O(n²). Khi benchmark và so sánh hằng số thực tế, các hệ số có thể vẫn quan trọng.

### 5.4. Chi phí thư viện

Không xem hàm thư viện là hộp đen O(1) nếu nó xử lý một tập dữ liệu. Ví dụ:
- Sort thường O(n log n) theo mô hình so sánh và thư viện cụ thể.
- Copy mảng n phần tử là O(n).
- Tìm kiếm trong hash table thường kỳ vọng O(1), nhưng worst-case có thể O(n).
- Nối chuỗi có thể sao chép toàn bộ chuỗi hiện tại.

Nếu thư viện có bảo đảm chính thức, dùng bảo đảm đó và ghi rõ điều kiện.

## 6. Phân tích vòng lặp đơn

### 6.1. Vòng lặp chạy n lần

    count = 0
    for i = 0 to n - 1:
        count = count + 1

Mỗi vòng có chi phí hằng số. Có n vòng nên:

\[
T(n)=c_0+c_1n=\Theta(n)
\]

### 6.2. Bước nhảy cố định

    for i = 0; i < n; i += 3:
        process(i)

Số lần lặp xấp xỉ n/3, do đó:

\[
T(n)=\Theta(n)
\]

Hệ số 1/3 bị bỏ qua trong ký hiệu Theta.

### 6.3. Bước nhảy theo cấp số nhân

    i = 1
    while i < n:
        process(i)
        i = 2 * i

Sau k vòng, i=2^k. Dừng khi \(2^k\geq n\), nên k xấp xỉ \(\log_2 n\):

\[
T(n)=\Theta(\log n)
\]

### 6.4. Giảm một đơn vị

    i = n
    while i > 0:
        process(i)
        i = i - 1

Vòng lặp chạy n lần:

\[
T(n)=\Theta(n)
\]

### 6.5. Chia đôi mỗi vòng

    while n > 1:
        n = floor(n / 2)

Sau k vòng, kích thước xấp xỉ n/2^k. Dừng khi n/2^k≤1, do đó k=Theta(log n).

### 6.6. Đừng chỉ nhìn biểu thức cập nhật

Nếu vòng lặp cập nhật i=i+1 nhưng điều kiện phụ thuộc dữ liệu, số vòng không nhất thiết n. Ví dụ tìm kiếm tuần tự có thể return sớm; vòng while duyệt danh sách có thể phụ thuộc số nút thực tế. Hãy xác định biến nào kiểm soát điều kiện dừng.

## 7. Phân tích vòng lặp lồng nhau

### 7.1. Hai vòng độc lập

    for i = 1 to n:
        for j = 1 to n:
            work()

Vòng trong chạy n lần cho mỗi i, và vòng ngoài có n giá trị:

\[
T(n)=n\cdot n=\Theta(n^2)
\]

### 7.2. Giới hạn phụ thuộc i

    for i = 1 to n:
        for j = 1 to i:
            work()

Tổng số lần thực hiện:

\[
T(n)=\sum_{i=1}^{n}i
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Không được đếm vòng trong luôn n lần; giới hạn thực tế phụ thuộc i.

### 7.3. Miền tam giác ngược

    for i = 1 to n:
        for j = i to n:
            work()

Tổng số lần:

\[
T(n)=\sum_{i=1}^{n}(n-i+1)
=\frac{n(n+1)}{2}
=\Theta(n^2)
\]

Hai vòng có giới hạn khác nhau nhưng cùng bậc.

### 7.4. Ba vòng lồng nhau

Nếu mỗi vòng chạy độc lập n lần, tổng số lần thao tác là n³, do đó Theta(n³). Nếu giới hạn phụ thuộc lẫn nhau, phải lập tổng ba chiều thay vì nhân n³ một cách máy móc.

### 7.5. Vòng trong logarit

    for i = 1 to n:
        j = 1
        while j < n:
            work()
            j = 2 * j

Vòng ngoài có n lượt, mỗi lượt vòng trong có Theta(log n) lượt:

\[
T(n)=\Theta(n\log n)
\]

### 7.6. Cộng hay nhân?

Các đoạn chạy tuần tự thường cộng chi phí. Vòng lặp lồng nhau thường nhân số lượt lặp nếu số lượt độc lập; nếu giới hạn phụ thuộc nhau, dùng tổng. Đây là hai phép đếm khác nhau.

## 8. Vòng lặp hai con trỏ và phân tích tổng số bước

Một đoạn mã có hai vòng hoặc hai con trỏ không nhất thiết là O(n²).

### 8.1. Mỗi con trỏ chỉ tiến về phía trước

    left = 0
    right = n - 1

    while left < right:
        if condition(left, right):
            left = left + 1
        else:
            right = right - 1

Mỗi vòng ít nhất một con trỏ tăng hoặc giảm để tiến gần nhau. left tăng tối đa n lần; right giảm tối đa n lần. Tổng số lần dịch chuyển bị chặn bởi O(n), nên vòng while là O(n), nếu condition có chi phí O(1).

### 8.2. Chứng minh bằng thế năng đơn giản

Đặt khoảng cách:

\[
\Phi=right-left
\]

Mỗi vòng giảm \(\Phi\) ít nhất 1. Ban đầu \(\Phi\leq n-1\), và \(\Phi\) không âm. Vì vậy số vòng không vượt quá n−1.

### 8.3. Điều kiện quan trọng

Nếu một vòng không dịch chuyển con trỏ, lập luận trên không còn đúng. Cần kiểm tra mọi nhánh đều làm giảm khoảng cách hoặc có một đại lượng tiến triển tương tự.

### 8.4. Phân tích nhiều lần quét

Một thuật toán có ba lượt quét tuần tự qua mảng vẫn là O(n), vì tổng là 3n. Không được nhân thành n³ chỉ vì có ba vòng lặp xuất hiện trong mã.

## 9. Vòng lặp có điều kiện dừng phức tạp

### 9.1. Tìm kiếm tuần tự

    for i = 0 to n - 1:
        if A[i] == target:
            return i
    return NOT_FOUND

- Best-case: Theta(1).
- Worst-case: Theta(n).
- Average-case: phụ thuộc xác suất mục tiêu xuất hiện và vị trí của nó.

Nếu mục tiêu có xác suất xuất hiện đồng đều tại mỗi vị trí và chắc chắn tồn tại, số kiểm tra kỳ vọng là (n+1)/2, vẫn là Theta(n).

### 9.2. Vòng while trừ theo giá trị

    while x > 0:
        x = x - 1

Số vòng phụ thuộc giá trị số x, không phải độ dài biểu diễn của x. Nếu x được nhập bằng b bit, giá trị có thể lên tới khoảng 2^b, nên số vòng có thể là Theta(2^b). Đây là ví dụ cho thấy phải phân biệt giá trị và kích thước đầu vào theo bit.

### 9.3. Vòng while chia cho hằng số

    while x > 1:
        x = floor(x / 2)

Số vòng Theta(log x), tương đương O(b) nếu x có b bit.

### 9.4. Chứng minh vòng lặp dừng

Hãy tìm một đại lượng nguyên không âm:
- Giảm nghiêm ngặt mỗi vòng.
- Có giá trị ban đầu bị chặn.
- Không thể giảm vô hạn.

Đại lượng này vừa chứng minh kết thúc, vừa cho cận số vòng.

## 10. Đọc lời gọi hàm và cấu trúc dữ liệu

### 10.1. Hàm trợ giúp

Khi gặp lời gọi helper, hãy:
1. Xác định đầu vào của helper.
2. Tìm chi phí theo kích thước tham số.
3. Xác định helper được gọi bao nhiêu lần.
4. Cộng hoặc nhân chi phí theo cấu trúc gọi.

Nếu helper được gọi n lần và mỗi lần O(log n), tổng có thể là O(n log n).

### 10.2. Mảng và danh sách liên kết

| Thao tác | Mảng truy cập ngẫu nhiên | Danh sách liên kết |
|---|---:|---:|
| Đọc phần tử theo chỉ số | O(1) | O(n) nếu phải đi từ đầu |
| Duyệt toàn bộ | O(n) | O(n) |
| Chèn đầu danh sách | Có thể O(n) nếu phải dịch | O(1) nếu đã có nút đầu |
| Chèn cuối | O(1) khấu hao với mảng động | O(1) nếu giữ con trỏ cuối |
| Tìm giá trị | O(n) | O(n) |

Không thể phân tích một câu lệnh truy cập chỉ dựa vào cú pháp; phải biết cấu trúc dữ liệu.

### 10.3. Cây tìm kiếm

Với cây tìm kiếm nhị phân:
- Nếu cây cân bằng, chiều cao O(log n).
- Nếu cây lệch thành một đường, chiều cao O(n).
- Tìm kiếm, chèn và xóa thường phụ thuộc chiều cao.

Nếu cấu trúc tự cân bằng và bảo đảm chiều cao logarit, có thể dùng cận đó. Với cây nhị phân không cân bằng, worst-case không phải O(log n).

### 10.4. Hash table

Tìm kiếm hoặc chèn trong bảng băm thường có thời gian kỳ vọng O(1) dưới giả định hàm băm và phân bố khóa phù hợp. Worst-case có thể O(n) nếu nhiều khóa rơi vào cùng bucket hoặc cơ chế xử lý va chạm suy biến.

Phải ghi rõ đang dùng expected-time hay worst-case.

### 10.5. Heap

Trên binary heap có n phần tử:
- Xem phần tử lớn nhất/nhỏ nhất ở gốc thường O(1).
- Thêm phần tử O(log n).
- Lấy phần tử gốc rồi khôi phục heap O(log n).
- Xây heap từ mảng có thể O(n), không nhất thiết O(n log n).

Không nên suy ra chi phí build heap bằng cách nhân n lần chi phí chèn nếu thuật toán xây heap dùng phương pháp bottom-up.

## 11. Phân tích đệ quy bằng hệ thức truy hồi

### 11.1. Xác định lời gọi

Với mỗi lời gọi đệ quy, ghi:
- Có bao nhiêu lời gọi con?
- Kích thước từng lời gọi?
- Công việc ngoài lời gọi con?
- Điều kiện dừng?
- Có nhánh nào không được gọi tùy dữ liệu?

Ví dụ:

    function solve(n):
        if n <= 1:
            return constant
        a = solve(floor(n / 2))
        b = solve(ceil(n / 2))
        combine(a, b, n)

Nếu combine tốn Theta(n), ta có dạng:

\[
T(n)=T(\lfloor n/2\rfloor)+T(\lceil n/2\rceil)+\Theta(n)
\]

### 11.2. Một lời gọi giảm một đơn vị

    function f(n):
        if n <= 0:
            return
        f(n - 1)
        work()

Truy hồi:

\[
T(n)=T(n-1)+\Theta(1)
\]

Có n mức, nên T(n)=Theta(n). Độ sâu ngăn xếp cũng Theta(n).

### 11.3. Một lời gọi chia đôi

    function search(A, low, high):
        if low > high:
            return NOT_FOUND
        mid = floor((low + high) / 2)
        if A[mid] == target:
            return mid
        if target < A[mid]:
            return search(A, low, mid - 1)
        return search(A, mid + 1, high)

Mỗi bước giữ lại một nửa miền tìm kiếm và làm công việc hằng số:

\[
T(n)=T(n/2)+\Theta(1)
\]

Suy ra T(n)=Theta(log n). Độ sâu ngăn xếp cũng Theta(log n).

### 11.4. Hai lời gọi chia đôi

Nếu có hai lời gọi kích thước n/2 và công việc ngoài đệ quy Theta(n):

\[
T(n)=2T(n/2)+\Theta(n)
\]

Với các giả định chuẩn, nghiệm là Theta(n log n). Cần kiểm tra trường hợp cơ sở và làm tròn khi áp dụng cho n bất kỳ.

### 11.5. Cây đệ quy

Cây giúp đếm:
- Chi phí mỗi nút.
- Số nút ở mỗi mức.
- Tổng chi phí mỗi mức.
- Số mức.
- Chi phí lá.

Sau khi dự đoán, có thể chứng minh bằng định lý phù hợp hoặc phép thế/ quy nạp.

### 11.6. Độ sâu không bằng tổng số lời gọi

Một cây đệ quy có thể có độ sâu logarit nhưng số nút là tuyến tính hoặc lớn hơn. Độ sâu chủ yếu giúp phân tích stack space; tổng công việc phải đếm tất cả nút và công việc tại mỗi nút.

## 12. Chọn mô hình chi phí RAM

Mô hình RAM đơn giản giả định các thao tác cơ bản trên từ máy có chi phí hằng số.

### 12.1. Khi nào dùng RAM?

Phù hợp khi:
- Dữ liệu nằm trong bộ nhớ chính.
- Các giá trị vừa trong từ máy.
- Phép toán cơ bản được coi có chi phí O(1).
- Mục tiêu là so sánh số thao tác theo kích thước dữ liệu.

### 12.2. Giả định phải nêu

Một phân tích RAM thường giả định:
- Truy cập ô nhớ theo địa chỉ là O(1).
- Phép cộng, so sánh và thao tác từ máy là O(1).
- Số lượng ô nhớ và chỉ số nằm trong miền có thể biểu diễn.
- Mô hình không mô tả chi tiết cache, TLB hoặc băng thông.

Đây là mô hình trừu tượng hữu ích, không phải mô tả hoàn chỉnh của CPU.

### 12.3. Khi RAM chưa đủ

Nếu chương trình thao tác với số nguyên tùy ý, tệp lớn hơn RAM, hoặc chi phí truyền dữ liệu là nút thắt, cần thêm mô hình bit hoặc I/O.

Nếu chương trình chạy song song, RAM tuần tự không cho biết số worker có thể khai thác hoặc chi phí đồng bộ.

## 13. Chọn mô hình độ phức tạp theo bit

### 13.1. Độ dài biểu diễn

Với số nguyên x, kích thước đầu vào liên quan đến số bit:

\[
b=\Theta(\log(|x|+1))
\]

Nếu x có b bit, phép cộng hai số có thể cần O(b) bit thao tác trong mô hình bit; phép nhân thông thường có thể cần O(b²), còn các thuật toán nhanh hơn có cận khác.

### 13.2. Ví dụ vòng lặp theo giá trị

    for i = 1 to x:
        constant_work()

Nếu x được mã hóa nhị phân bằng b bit, vòng lặp có thể chạy tới 2^b lần. Thời gian đa thức theo giá trị x không đồng nghĩa đa thức theo độ dài đầu vào b.

### 13.3. Số nguyên lớn trong thuật toán số học

Khi nhân hai số lớn, không nên tự động tính mỗi phép nhân là O(1). Nếu mỗi số có b bit, chi phí phụ thuộc thuật toán nhân và có thể chi phối toàn bộ truy hồi.

### 13.4. Pseudopolynomial time

Một thuật toán có thời gian đa thức theo giá trị số nguyên nhưng mũ theo độ dài bit có thể là giả đa thức (pseudopolynomial). Ví dụ, một quy hoạch động có thời gian O(nW) với W là giá trị dung lượng có thể không đa thức theo số bit log W.

Khi đọc một kết quả độ phức tạp, hãy kiểm tra tham số là giá trị số hay kích thước biểu diễn.

## 14. Chọn mô hình I/O và bộ nhớ ngoài

### 14.1. Khi dữ liệu không vừa RAM

Với dữ liệu rất lớn, thời gian truyền khối giữa bộ nhớ ngoài và RAM có thể chi phối số phép toán CPU.

Một mô hình external-memory thường dùng:
- N: số phần tử dữ liệu.
- B: số phần tử trong một block I/O.
- M: dung lượng bộ nhớ trong tính theo số phần tử.

### 14.2. Đếm block I/O

Thay vì chỉ đếm phép so sánh, đếm số lần đọc/ghi block. Một thuật toán quét tuần tự N phần tử có thể cần Theta(N/B) lần chuyển block trong mô hình lý tưởng.

### 14.3. Ví dụ sắp xếp ngoài bộ nhớ

Sắp xếp ngoài bộ nhớ thường dùng các lượt:
1. Đọc từng phần dữ liệu vừa RAM và sắp xếp thành các run.
2. Ghi các run ra bộ nhớ ngoài.
3. Trộn nhiều run theo block.
4. Lặp đến khi có một run cuối.

Chi phí I/O phụ thuộc N, B, M và số lượt trộn. Một cận I/O không thể suy ra chỉ từ số phép so sánh CPU.

### 14.4. Phân biệt đọc logic và đọc vật lý

Một lần đọc trong mã không nhất thiết gây một lần đọc thiết bị:
- Dữ liệu có thể ở page cache.
- Bộ đệm có thể gộp nhiều yêu cầu.
- Runtime có thể đọc trước.
- Hệ thống có thể thực hiện I/O bất đồng bộ.

Cần nêu mô hình hoặc đo đúng tầng cần quan tâm.

## 15. Phân tích bộ nhớ và không gian

Thời gian và bộ nhớ là hai đại lượng khác nhau. Đọc mã cần xác định dữ liệu nào đang tồn tại đồng thời.

### 15.1. Bộ nhớ đầu vào và bộ nhớ phụ

- Input space: bộ nhớ dùng để lưu đầu vào.
- Auxiliary space: bộ nhớ phụ thuật toán dùng ngoài đầu vào, theo quy ước của bài toán.
- Output space: bộ nhớ cần để lưu kết quả.

Một số tài liệu gộp output vào auxiliary space; khi báo cáo phải nêu quy ước.

### 15.2. Đếm các cấu trúc

Ghi kích thước:
- Mảng phụ n phần tử: O(n).
- Bảng đánh dấu theo V đỉnh: O(V).
- Danh sách kề: O(V+E).
- Bảng băm n khóa: O(n) dung lượng kỳ vọng hoặc theo cấu hình.
- Stack đệ quy độ sâu h: O(h) frame, nếu mỗi frame dùng bộ nhớ hằng số.

### 15.3. Bộ nhớ đỉnh

Nếu chương trình cấp phát, giữ và giải phóng dữ liệu theo thời gian, tổng số byte đã cấp phát không bằng bộ nhớ cực đại đồng thời.

Peak memory phụ thuộc tập đối tượng còn sống tại cùng thời điểm. Hai mảng kích thước n được dùng lần lượt có thể cần O(n) bộ nhớ đỉnh; nếu cả hai tồn tại cùng lúc có thể cần khoảng 2n phần tử, vẫn là O(n) nhưng hằng số khác.

### 15.4. Đệ quy và stack

Độ sâu đệ quy h với frame O(1) cho stack O(h). Nếu mỗi frame giữ một mảng kích thước phụ thuộc n, tổng stack space phải cộng kích thước của các frame đang sống.

Không được lấy số lời gọi tổng cộng làm stack space; nhiều lời gọi có thể đã kết thúc trước khi nhánh khác được xử lý.

### 15.5. Sao chép và cấp phát

Một biểu thức tạo bản sao toàn bộ mảng có thể tốn O(n) thời gian và O(n) bộ nhớ. Một lời gọi hàm có vẻ ngắn vẫn có thể tạo bản sao ngầm nếu ngôn ngữ hoặc API truyền theo giá trị.

## 16. Khấu hao và chuỗi thao tác

Một thao tác riêng lẻ có thể đắt, nhưng chuỗi thao tác có chi phí trung bình thấp.

### 16.1. Mảng động

Khi mảng đầy, tăng dung lượng và sao chép n phần tử có thể tốn O(n) cho một lần append. Nhưng nếu dung lượng tăng theo hệ số cố định lớn hơn 1, tổng chi phí sao chép qua m thao tác là O(m).

Vì vậy append có chi phí O(1) khấu hao (amortized), dù một thao tác riêng lẻ vẫn có thể O(n).

### 16.2. Ba cách phân tích khấu hao

- Aggregate method: tính tổng chi phí của m thao tác rồi chia cho m.
- Accounting method: gán phí khấu hao cho từng thao tác và lưu phần tín dụng.
- Potential method: dùng hàm thế năng để theo dõi công việc tích lũy.

### 16.3. Khi nào dùng?

Dùng phân tích khấu hao khi:
- Cấu trúc có trạng thái giữa các thao tác.
- Một thao tác đắt làm thay đổi trạng thái để nhiều thao tác sau rẻ hơn.
- Cần bảo đảm chi phí trung bình trên mọi chuỗi thao tác, không dựa vào phân phối xác suất.

Khấu hao không đồng nghĩa với average-case. Nó là bảo đảm trên chuỗi thao tác theo mô hình và trạng thái ban đầu đã nêu.

## 17. Phân tích xác suất và kỳ vọng

### 17.1. Khi đầu vào ngẫu nhiên

Nếu thuật toán hoặc đầu vào có tính ngẫu nhiên, chi phí có thể là biến ngẫu nhiên. Average-case cần nêu phân phối đầu vào; randomized algorithm cần nêu biến ngẫu nhiên do thuật toán tạo ra.

### 17.2. Expected time

Một kết quả expected O(f(n)) thường có nghĩa kỳ vọng thời gian theo nguồn ngẫu nhiên đã xác định được chặn bởi một hằng số nhân f(n).

Không thể nói “trung bình O(n)” nếu chưa nói trung bình theo phân phối nào.

### 17.3. Worst-case vẫn có thể lớn

Một thuật toán có expected O(n) có thể có một số đầu vào hoặc kết quả ngẫu nhiên tốn O(n²). Cần tách:
- Worst-case deterministic.
- Expected over input distribution.
- Expected over algorithm randomness.
- High-probability bound.

### 17.4. Ví dụ hash table

Thời gian tìm kiếm kỳ vọng gần O(1) khi hàm băm phân phối khóa phù hợp và hệ số tải được kiểm soát. Nếu tất cả khóa va chạm vào cùng bucket, worst-case có thể O(n).

Mô hình xác suất phải nói rõ giả định về khóa, hàm băm và đối thủ.

## 18. Phân tích song song

### 18.1. Work và span

- Work W là tổng lượng công việc của tất cả thao tác.
- Span S là độ dài đường phụ thuộc dài nhất.

Với P bộ xử lý:

\[
T_P\geq\max(W/P,S)
\]

Đây là cận dưới lý tưởng. Thời gian thực tế còn có chi phí lập lịch, đồng bộ, giao tiếp và tranh chấp.

### 18.2. Đọc phụ thuộc trước khi đếm worker

Một vòng lặp có n lần lặp chưa chắc có thể chạy song song nếu lần i phụ thuộc kết quả lần i−1. Ngược lại, nếu các lần lặp độc lập, có thể phân chia work, nhưng phải tính chi phí hợp nhất và truy cập bộ nhớ.

### 18.3. Speedup và efficiency

\[
Speedup(P)=T_1/T_P
\]

\[
Efficiency(P)=Speedup(P)/P
\]

Khi benchmark, phải đo cùng phạm vi cho T1 và TP, bao gồm đồng bộ hoàn tất nếu đo thời gian thực thi song song.

### 18.4. Phân tích tranh chấp

Nếu nhiều worker cập nhật cùng bộ đếm, khóa hoặc hàng đợi, chi phí có thể tuần tự hóa. Local aggregation và reduction có thể giảm tranh chấp, nhưng bước hợp nhất vẫn cần được tính.

## 19. Các ví dụ phân tích hoàn chỉnh

### 19.1. Ví dụ A: tìm giá trị lớn nhất

Mã giả:

    function maximum(A):
        best = A[0]
        for i = 1 to n - 1:
            if A[i] > best:
                best = A[i]
        return best

**Tham số:** n là số phần tử; giả sử n≥1.

**Phép toán cơ sở:** mỗi vòng thực hiện một so sánh và tối đa một phép gán.

**Số vòng:** n−1.

**Thời gian:**

\[
T(n)=c_0+c_1(n-1)=\Theta(n)
\]

**Bộ nhớ phụ:** một biến best và chỉ số i, nên O(1).

**Cận dưới:** trong mô hình so sánh, thuật toán tìm maximum phải xem mọi phần tử trong worst-case; nếu bỏ qua một phần tử chưa đọc, phần tử đó có thể lớn hơn mọi phần tử đã thấy. Vì vậy cần Omega(n) phép so sánh trong worst-case.

Kết luận: thời gian Theta(n), bộ nhớ phụ O(1).

### 19.2. Ví dụ B: cặp phần tử có tổng bằng mục tiêu

Cách vét cạn:

    for i = 0 to n - 1:
        for j = i + 1 to n - 1:
            if A[i] + A[j] == target:
                return (i, j)
    return NOT_FOUND

**Tham số:** n phần tử.

**Số cặp:** mỗi cặp chỉ số i<j được xét một lần:

\[
\sum_{i=0}^{n-1}(n-i-1)=\frac{n(n-1)}{2}
\]

**Worst-case:** không có cặp phù hợp hoặc chỉ tìm thấy ở cuối; thời gian Theta(n²).

**Best-case:** cặp đầu tiên được kiểm tra đã phù hợp; thời gian Theta(1).

**Bộ nhớ phụ:** O(1), nếu phép cộng và so sánh là O(1) trong mô hình RAM.

Nếu dùng hash set để cải thiện thời gian kỳ vọng O(n), phải phân tích thêm bộ nhớ O(n) và giả định hash.

### 19.3. Ví dụ C: hai con trỏ trên mảng đã sắp xếp

    left = 0
    right = n - 1
    while left < right:
        s = A[left] + A[right]
        if s == target:
            return true
        if s < target:
            left = left + 1
        else:
            right = right - 1
    return false

**Tham số:** n.

**Bất biến:** mọi cặp đã loại không thể tạo tổng mục tiêu theo thứ tự mảng.

**Số bước:** mỗi vòng giảm khoảng cách right−left ít nhất một, ban đầu không quá n−1. Có O(n) vòng.

**Thời gian:** O(n), và worst-case Omega(n) vì có thể phải quét gần hết mảng; do đó Theta(n).

**Bộ nhớ phụ:** O(1).

Điều kiện mảng đã sắp xếp là tiền đề đúng đắn. Nếu phải sắp xếp mảng trước, tổng chi phí là O(n log n)+O(n)=O(n log n). Nếu mảng đã được sắp xếp sẵn và tái sử dụng cho q truy vấn, cần cộng chi phí xây dựng một lần và q lần quét.

### 19.4. Ví dụ D: sắp xếp rồi tìm kiếm nhiều lần

Giả sử cần trả lời q truy vấn tìm kiếm trên cùng một mảng n phần tử.

Chiến lược:
1. Sắp xếp mảng một lần.
2. Với mỗi truy vấn, dùng tìm kiếm nhị phân.

Chi phí:
- Sắp xếp: O(n log n).
- Một truy vấn: O(log n).
- q truy vấn: O(q log n).

Tổng:

\[
T(n,q)=O(n\log n+q\log n)
\]

Nếu mảng đã được sắp xếp từ trước, chi phí phần truy vấn là O(q log n). Nếu chỉ có một truy vấn và đầu vào chưa sắp xếp, sắp xếp trước có thể không phải lựa chọn tốt nhất; tìm kiếm tuyến tính O(n) có thể rẻ hơn.

### 19.5. Ví dụ E: BFS trên đồ thị

Với biểu diễn danh sách kề:

    queue = [source]
    mark source visited

    while queue not empty:
        u = queue.pop_front()
        for v in adjacency[u]:
            if not visited[v]:
                mark v visited
                queue.push_back(v)

**Tham số:** V đỉnh, E cạnh.

Mỗi đỉnh được đưa vào hàng đợi tối đa một lần. Mỗi danh sách kề được quét một lần. Với đồ thị vô hướng, mỗi cạnh xuất hiện trong danh sách kề của hai đầu mút; tổng số mục kề là 2E.

**Thời gian:** O(V+E).

**Bộ nhớ:** visited O(V), queue O(V), danh sách kề đầu vào O(V+E) nếu tính cả biểu diễn đồ thị.

Nếu dùng ma trận kề, mỗi lần xử lý một đỉnh có thể quét V ô, tổng O(V²). Mô hình biểu diễn ảnh hưởng trực tiếp đến kết quả.

### 19.6. Ví dụ F: merge sort

Mỗi lời gọi chia mảng thành hai nửa, sắp xếp đệ quy và trộn tuyến tính:

\[
T(n)=2T(n/2)+\Theta(n)
\]

Theo cây đệ quy:
- Mỗi mức có tổng công việc Theta(n).
- Số mức Theta(log n).
- Tổng work Theta(n log n).

Bộ nhớ phụ cho mảng trộn thường O(n); độ sâu stack O(log n). Nếu triển khai sao chép mảng ở mỗi mức theo cách khác, cần kiểm tra peak memory thực tế.

### 19.7. Ví dụ G: số nguyên lớn

Một hàm lặp b lần để cộng hoặc xử lý từng bit có thời gian O(b). Nếu đầu vào là số x có b=Theta(log x) bit, có thể viết O(log x) theo giá trị hoặc O(b) theo kích thước biểu diễn.

Nếu vòng lặp chạy x lần, thời gian O(x) là giả đa thức theo biểu diễn nhị phân b, vì x có thể tăng theo hàm mũ của b.

## 20. Rút gọn kết quả và phát biểu giả định

### 20.1. Giữ biểu thức trước khi rút gọn

Ví dụ:

\[
T(n)=3n^2+7n+12
\]

Sau đó mới kết luận Theta(n²). Giữ biểu thức giúp phát hiện số hạng bị bỏ sót và giải thích vì sao một số hạng chi phối.

### 20.2. Dùng O, Omega và Theta đúng nghĩa

- O(g(n)): cận trên tiệm cận.
- Omega(g(n)): cận dưới tiệm cận.
- Theta(g(n)): cận chặt khi có cả hai phía.

Nếu chỉ có cận trên, không được kết luận Theta.

### 20.3. Worst-case, best-case và average-case

Mỗi kết luận cần gắn với trường hợp:
- Worst-case lấy đầu vào làm chi phí lớn nhất trong miền.
- Best-case lấy đầu vào thuận lợi nhất.
- Average-case lấy kỳ vọng theo một phân phối đã xác định.

Không dùng từ “trung bình” mà không nêu phân phối.

### 20.4. Các tham số không thể so sánh

Với T(n,m)=O(n+m), không thể luôn bỏ m hoặc n nếu chưa có quan hệ giữa chúng. Chỉ rút gọn khi có giả định như m≤n, m=Theta(n), hoặc m=O(n²).

### 20.5. Nêu mô hình

Một kết luận đầy đủ có thể viết:

> Trong mô hình RAM với phép toán số nguyên từ máy có chi phí O(1), thuật toán duyệt danh sách kề có thời gian worst-case O(V+E), bộ nhớ phụ O(V), không tính bộ nhớ lưu đồ thị đầu vào.

Phát biểu này rõ hơn câu “thuật toán là O(n)”.

## 21. Kiểm tra chéo bằng đo thực nghiệm

Phân tích lý thuyết và benchmark bổ trợ nhau nhưng không thay thế nhau.

### 21.1. Chọn dữ liệu theo tham số

Nếu lý thuyết phụ thuộc n và m, benchmark nên thay đổi cả hai theo các miền có ý nghĩa. Nếu chỉ thay n nhưng m cố định, ta chưa quan sát được ảnh hưởng của m.

### 21.2. Đo đúng phạm vi

Tách tạo dữ liệu, tiền xử lý, phần lõi, xác minh và xuất kết quả. Nếu ứng dụng quan tâm end-to-end, đo thêm một phép đo bao gồm tất cả giai đoạn thực tế.

### 21.3. Dùng nhiều kích thước

Đo nhiều n để quan sát xu hướng, nhưng không kỳ vọng tỷ lệ thời gian sẽ khớp ngay với hàm tiệm cận ở kích thước nhỏ. Hằng số, cache, cấp phát và giới hạn phần cứng ảnh hưởng mạnh ở miền đầu vào nhỏ.

### 21.4. Không suy ra chứng minh từ benchmark

Nếu thời gian tăng gần gấp bốn khi n tăng gấp đôi, đó là bằng chứng thực nghiệm phù hợp với bậc hai trên các mẫu đã đo, không phải chứng minh worst-case Theta(n²).

### 21.5. Ghi cấu hình và thống kê

Ghi:
- Kích thước và phân bố input.
- Seed.
- CPU, RAM, hệ điều hành.
- Compiler/runtime và cờ tối ưu.
- Warm-up, cache và số lần lặp.
- Trung vị, phân vị và độ biến động.
- Phạm vi thời gian đo.

## 22. Những lỗi phân tích thường gặp

### 22.1. Dùng n cho mọi đầu vào

Một đồ thị có cả V và E; một hệ thống có n bản ghi và q truy vấn; một số nguyên lớn có độ dài bit b. Bỏ tham số có thể che mất yếu tố chi phối.

### 22.2. Nhầm giá trị với độ dài biểu diễn

Vòng lặp chạy x lần không phải đa thức theo số bit của x nếu x được mã hóa nhị phân. Hãy kiểm tra mô hình bit.

### 22.3. Nhân số vòng lặp mà không xét giới hạn

Hai vòng lồng nhau có thể có tổng tam giác, vòng while có thể chỉ chạy log n, và hai con trỏ có thể cùng tiến tối đa n bước. Hãy lập tổng hoặc chứng minh số bước.

### 22.4. Bỏ qua chi phí hàm thư viện

Một lệnh gọi sort, copy, hash hoặc serialize có thể xử lý toàn bộ dữ liệu. Tra cứu hợp đồng chi phí hoặc phân tích nó.

### 22.5. Bỏ qua làm tròn và trường hợp cơ sở

Truy hồi có floor/ceil, điều kiện dừng và kích thước nhỏ cần được xử lý rõ. Không áp dụng công thức chia đều khi chưa chứng minh.

### 22.6. Nhầm độ sâu đệ quy với tổng công việc

Độ sâu cho biết số frame tối đa trên một nhánh. Tổng công việc cần tính mọi nút của cây đệ quy.

### 22.7. Nhầm khấu hao với kỳ vọng

Khấu hao bảo đảm chi phí trung bình trên chuỗi thao tác theo trạng thái và phương pháp phân tích. Kỳ vọng phụ thuộc phân phối xác suất.

### 22.8. Dùng RAM cho bài toán I/O-bound

Một phép quét O(N) trong RAM và một phép quét tệp O(N/B) block I/O mô tả hai loại tài nguyên khác nhau. Ghi rõ đại lượng đang đếm.

### 22.9. Bỏ qua chi phí hợp nhất song song

Work của các worker không phải toàn bộ thời gian chạy. Cần tính span, đồng bộ, giao tiếp và bước reduction.

### 22.10. Kết luận Theta từ một cận

O(n²) không đủ chứng minh Theta(n²). Cần cận dưới tương ứng.

## 23. Bảng quyết định chọn mô hình

| Câu hỏi hoặc đặc điểm | Mô hình phù hợp | Đại lượng chính |
|---|---|---|
| Dữ liệu vừa RAM, phép toán từ máy | RAM | Số thao tác, thời gian |
| Số nguyên có rất nhiều bit | Bit complexity | Số bit và chi phí phép toán |
| Dữ liệu lớn hơn RAM | I/O hoặc external-memory | Số block đọc/ghi |
| Nhiều thao tác trên cấu trúc có trạng thái | Amortized | Tổng chi phí chuỗi thao tác |
| Đầu vào hoặc thuật toán ngẫu nhiên | Probabilistic | Kỳ vọng, xác suất, tail bound |
| Nhiều worker hoặc bộ xử lý | Parallel | Work, span, speedup, communication |
| Cần hiệu năng trên máy cụ thể | Empirical | Wall time, CPU time, throughput, memory |

Có thể cần nhiều mô hình cùng lúc. Ví dụ, thuật toán song song xử lý số nguyên lớn từ tệp có thể chịu cả chi phí bit, I/O và span. Hãy tách các nguồn chi phí rồi xác định nguồn nào chi phối trong phạm vi đang nghiên cứu.

## 24. Checklist đọc mã và lập mô hình

Trước khi nộp một phân tích, hãy kiểm tra các câu hỏi sau.

**Ngữ nghĩa**
- Đầu vào và đầu ra là gì?
- Điều kiện hợp lệ và trường hợp biên là gì?
- Có tiền xử lý hoặc trạng thái từ lần gọi trước không?
- Có tác dụng phụ hoặc lời gọi thư viện quan trọng không?

**Tham số**
- n đại diện cho điều gì?
- Có m, V, E, q, b, B hoặc tham số khác không?
- Các tham số có quan hệ nào?
- Kích thước biểu diễn có khác giá trị số không?

**Luồng điều khiển**
- Mỗi vòng lặp chạy bao nhiêu lần?
- Giới hạn vòng trong phụ thuộc biến nào?
- Có break, return hoặc nhánh phụ thuộc dữ liệu không?
- Mọi vòng while có chứng minh tiến triển và kết thúc không?

**Đệ quy và cấu trúc**
- Có bao nhiêu lời gọi con và kích thước từng lời gọi?
- Công việc ngoài đệ quy là gì?
- Độ sâu stack là bao nhiêu?
- Chi phí của thao tác cấu trúc dữ liệu là gì?

**Mô hình**
- RAM, bit, I/O, khấu hao, xác suất hay song song?
- Đang đếm thời gian, bộ nhớ, block I/O hay work?
- Worst-case, best-case, average-case hay kỳ vọng?
- Có giả định nào cần ghi rõ?

**Kết quả**
- Đã giữ biểu thức đếm trước khi rút gọn chưa?
- Đã chứng minh cả cận trên và cận dưới nếu kết luận Theta chưa?
- Đã tách input/output space và auxiliary space chưa?
- Benchmark có cùng ranh giới và cùng workload không?

## 25. Bài tập tự kiểm tra

### Bài 1: Xác định tham số

Một thuật toán xử lý hai chuỗi có độ dài n và m. Nên biểu diễn thời gian bằng một hay hai tham số?

**Đáp án tham khảo:** Dùng T(n,m) nếu hai độ dài độc lập; chỉ rút gọn thành một tham số khi nêu rõ quan hệ giữa chúng.

### Bài 2: Đếm vòng lặp

Một vòng lặp tăng i từ 0 đến n−1, mỗi lượt thực hiện công việc hằng số. Thời gian là gì?

**Đáp án tham khảo:** Theta(n).

### Bài 3: Vòng lặp nhân đôi

Một biến bắt đầu từ 1 và nhân đôi mỗi lượt đến khi đạt ít nhất n. Số lượt là bao nhiêu?

**Đáp án tham khảo:** Theta(log n), vì sau k lượt giá trị là 2^k.

### Bài 4: Tổng tam giác

Hai vòng lặp có i từ 1 đến n và j từ 1 đến i. Tổng số lần gọi work là bao nhiêu?

**Đáp án tham khảo:** \(n(n+1)/2\), nên Theta(n²).

### Bài 5: Hai con trỏ

Hai con trỏ bắt đầu ở hai đầu mảng và mỗi vòng ít nhất một con trỏ tiến vào trong. Vì sao tổng số vòng là O(n)?

**Đáp án tham khảo:** Khoảng cách giữa hai con trỏ giảm ít nhất một mỗi vòng và ban đầu không quá n−1.

### Bài 6: Tìm kiếm tuần tự

Tìm phần tử đầu tiên thỏa điều kiện có best-case và worst-case nào?

**Đáp án tham khảo:** Best-case Theta(1), worst-case Theta(n); average-case phụ thuộc phân phối vị trí hoặc xác suất xuất hiện.

### Bài 7: Đồ thị

BFS dùng danh sách kề có thời gian nào?

**Đáp án tham khảo:** O(V+E), vì mỗi đỉnh được xử lý một lần và tổng số mục kề được quét là O(E).

### Bài 8: Ma trận kề

BFS dùng ma trận kề có thể tốn O(V²) vì sao?

**Đáp án tham khảo:** Khi xử lý mỗi đỉnh, thuật toán có thể quét V ô để tìm láng giềng; làm vậy cho V đỉnh tạo O(V²).

### Bài 9: Truy hồi

Một thuật toán gọi một bài toán con kích thước n−1 và làm O(1) công việc ngoài đệ quy. Thời gian là bao nhiêu?

**Đáp án tham khảo:** T(n)=T(n−1)+O(1), có nghiệm O(n); nếu mỗi bước thật sự cần thiết thì Theta(n).

### Bài 10: Độ sâu stack

Tìm kiếm nhị phân đệ quy có độ sâu stack bao nhiêu?

**Đáp án tham khảo:** O(log n), vì kích thước miền tìm kiếm giảm một nửa mỗi lời gọi.

### Bài 11: Giá trị và bit

Một vòng lặp chạy x lần, x được nhập dưới dạng nhị phân có b bit. Cận theo b là gì?

**Đáp án tham khảo:** x có thể tới khoảng 2^b, nên thời gian có thể O(2^b), không phải đa thức theo b.

### Bài 12: Mảng động

Một append có thể tốn O(n) khi phải mở rộng mảng. Vì sao append vẫn O(1) khấu hao với chiến lược tăng dung lượng hình học?

**Đáp án tham khảo:** Tổng số phần tử được sao chép qua m lần mở rộng là O(m); cộng m thao tác ghi mới cho tổng O(m), nên chi phí khấu hao mỗi thao tác O(1).

### Bài 13: Hash table

Tại sao tìm kiếm hash table cần nêu expected hay worst-case?

**Đáp án tham khảo:** Dưới giả định phân phối khóa phù hợp, thời gian kỳ vọng có thể O(1); va chạm tập trung có thể khiến worst-case O(n).

### Bài 14: Chọn mô hình

Một chương trình sắp xếp tệp lớn hơn RAM. Chỉ đếm phép so sánh có đủ không?

**Đáp án tham khảo:** Không. Cần mô hình I/O để đếm block đọc/ghi; thời gian truyền dữ liệu có thể chi phối.

### Bài 15: Song song

Một vòng lặp có n lần lặp độc lập. Work là O(n), nhưng điều đó có đủ để kết luận thời gian trên P lõi là O(n/P) không?

**Đáp án tham khảo:** Chưa. Cần xét span, overhead lập lịch, đồng bộ, giao tiếp, tranh chấp và giới hạn bộ nhớ.

### Bài 16: Theta

Đã chứng minh T(n)=O(n log n). Có thể kết luận Theta(n log n) không?

**Đáp án tham khảo:** Chưa. Cần thêm cận dưới Omega(n log n).

### Bài 17: Nhiều truy vấn

Một chỉ mục mất O(n log n) để xây dựng và mỗi truy vấn mất O(log n). Tổng chi phí q truy vấn là gì?

**Đáp án tham khảo:** O(n log n + q log n), nếu chỉ mục được xây một lần và tái sử dụng.

### Bài 18: Phân phối

Một benchmark dùng dữ liệu ngẫu nhiên đều cho thấy thời gian trung bình thấp. Có thể gọi đó là average-case tổng quát không?

**Đáp án tham khảo:** Không, trừ khi phân phối đều đó chính là mô hình average-case được định nghĩa. Cần ghi rõ phân phối và miền đầu vào.

## 26. Ghi nhớ

Đọc mã để phân tích độ phức tạp là quá trình chuyển ngữ nghĩa chương trình thành một mô hình chi phí có giả định rõ ràng. Trước khi đếm, hãy hiểu đầu vào, đầu ra, điều kiện hợp lệ, trạng thái, cấu trúc dữ liệu và các thao tác thư viện. Sau đó xác định tất cả tham số cần thiết: n, m, V, E, q, độ dài bit hoặc kích thước block.

Với luồng điều khiển, đếm số vòng theo giới hạn thực tế, lập tổng cho vòng lặp phụ thuộc nhau và chứng minh đại lượng tiến triển cho vòng while. Với đệ quy, xác định số lời gọi, kích thước bài toán con, công việc ngoài đệ quy, trường hợp cơ sở và độ sâu stack. Không nhầm độ sâu với tổng số nút của cây đệ quy.

Chọn mô hình RAM khi phép toán từ máy và dữ liệu trong bộ nhớ là phù hợp; mô hình bit khi số nguyên lớn; mô hình I/O khi dữ liệu ngoài bộ nhớ; phân tích khấu hao cho chuỗi thao tác có trạng thái; mô hình xác suất khi có phân phối hoặc ngẫu nhiên; và work/span khi chương trình chạy song song. Có thể cần kết hợp nhiều mô hình.

Cuối cùng, giữ biểu thức chi phí và giả định trước khi rút gọn, phân biệt worst-case, best-case và average-case, tách thời gian khỏi bộ nhớ, và dùng benchmark để kiểm tra xu hướng trên workload cụ thể. Một kết luận tốt không chỉ nói O(n log n), mà còn nói rõ n là gì, đang đếm tài nguyên nào, trong mô hình nào và vì sao các bước trong mã tạo ra cận đó.
