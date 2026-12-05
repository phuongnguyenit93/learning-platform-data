# Chi phí đơn vị và khi nào giả định hằng số không còn phù hợp

*Chương: Mô hình tính chi phí*

Khi phân tích một thuật toán, ta thường nói một phép cộng, một phép so sánh hoặc một lần truy cập mảng có chi phí \(O(1)\). Cách đơn giản hóa này rất hữu ích: nó cho phép đếm số thao tác thay vì phải mô phỏng từng chu kỳ của bộ xử lý. Tuy nhiên, một thao tác chỉ có thể được xem là hằng số khi mô hình tính toán và kích thước dữ liệu bảo đảm chi phí của nó không tăng theo đầu vào.

Nếu một phép toán xử lý số nguyên có hàng triệu bit, so sánh hai chuỗi dài, đọc một khối dữ liệu từ đĩa hoặc gửi một thông điệp lớn qua mạng, chi phí của thao tác phụ thuộc vào lượng dữ liệu liên quan. Khi ấy, coi mỗi thao tác là một đơn vị hằng số có thể làm sai kết luận về tốc độ tăng trưởng của thuật toán.

Bài học này thuộc module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module đánh giá tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, phân tích vòng lặp, hệ thức truy hồi, khấu hao và xác suất; đồng thời xem xét cận dưới, độ khó, thuật toán song song, chi phí I/O và đo thực nghiệm. Hiểu rõ chi phí đơn vị giúp chọn mô hình phù hợp trước khi đếm thao tác và so sánh các giải pháp theo quy mô đầu vào.

## 1. Chi phí đơn vị là gì?

**Chi phí đơn vị** (unit cost) là quy ước gán một đơn vị chi phí cho mỗi thao tác nguyên thủy được mô hình coi là có thời gian hằng số. Ví dụ, trong một mô hình cơ bản, các thao tác sau có thể được tính là một đơn vị:

- Gán một giá trị vào biến.
- Cộng, trừ hoặc so sánh hai số nguyên nằm trong một từ máy.
- Đọc hoặc ghi một phần tử mảng qua chỉ số hợp lệ.
- Thực hiện một phép kiểm tra điều kiện đơn giản.
- Tính địa chỉ của một phần tử trong mảng có phần tử kích thước cố định.

Nếu thuật toán thực hiện \(k(n)\) thao tác nguyên thủy và mỗi thao tác được tính một đơn vị, tổng chi phí là:

\[
T(n)=k(n)
\]

Nếu mỗi loại thao tác có một trọng số cố định khác nhau, ta có mô hình chi phí có trọng số:

\[
T(n)=\sum_{i=1}^{m} c_i\,k_i(n)
\]

Trong đó \(k_i(n)\) là số lần thao tác loại \(i\) được thực hiện và \(c_i\) là chi phí cố định của loại thao tác đó. Khi các \(c_i\) không phụ thuộc \(n\), việc rút gọn tiệm cận thường vẫn dựa trên số lần thao tác tăng nhanh nhất.

Ví dụ, một vòng lặp thực hiện \(n\) lần, mỗi lần có một phép đọc mảng, một phép cộng và một phép tăng biến đếm. Nếu ba thao tác đều có chi phí hằng số, tổng thời gian có dạng:

\[
T(n)=c_0+n(c_1+c_2+c_3)=\Theta(n)
\]

Các hằng số \(c_i\) có thể khác nhau trên phần cứng thực tế. Ký pháp tiệm cận bỏ qua các hệ số cố định để mô tả xu hướng tăng khi \(n\) lớn.

## 2. Mô hình tính toán quyết định thao tác nào là hằng số

Không có danh sách thao tác hằng số đúng cho mọi mô hình. Một phép toán có thể là \(O(1)\) trong mô hình này nhưng cần \(O(n)\) trong mô hình khác vì mô hình dùng đơn vị đo hoặc giả thiết khác nhau.

### 2.1. Mô hình RAM với từ máy cố định

Trong mô hình RAM (Random Access Machine) thường dùng khi học phân tích thuật toán, máy có một tập từ nhớ. Một từ chứa được một số nguyên hoặc địa chỉ trong phạm vi đang xét. Các phép toán cơ bản trên một số cố định từ máy được giả định có chi phí hằng số.

Giả sử từ máy có \(w\) bit. Nếu các giá trị và địa chỉ được xử lý đều nằm trong phạm vi có thể biểu diễn bằng một số cố định từ, mô hình có thể xem các phép cộng, so sánh, gán và truy cập mảng là \(O(1)\). Một mảng gồm \(n\) phần tử kích thước cố định vì thế có thể được truy cập ngẫu nhiên trong thời gian hằng số theo mô hình này.

Đây là mô hình phù hợp với nhiều thuật toán xử lý số nguyên 32 bit hoặc 64 bit, chỉ số mảng và cấu trúc dữ liệu có kích thước phần tử cố định.

### 2.2. Mô hình chi phí theo bit

Nếu đầu vào có thể chứa số nguyên với số bit tăng theo kích thước bài toán, ta cần đếm chi phí theo số bit. Trong mô hình này, đọc, so sánh hoặc cộng một số có \(b\) bit có thể cần thời gian phụ thuộc \(b\).

Ví dụ:

- Cộng hai số nguyên \(b\) bit bằng thuật toán thông thường cần \(O(b)\) thời gian.
- So sánh hai số nguyên \(b\) bit trong trường hợp xấu nhất cần \(O(b)\) thời gian, vì có thể phải xét nhiều bit trước khi xác định số nào lớn hơn.
- Nhân hai số \(b\) bit bằng phương pháp nhân phổ thông cần \(O(b^2)\) phép toán bit; các thuật toán nhân nhanh có thể đạt cận tốt hơn.

Vì vậy, nếu kích thước dữ liệu được đo bằng số bit, không thể mặc nhiên tính một phép toán số học trên số nguyên tùy ý là \(O(1)\).

### 2.3. Mô hình bộ nhớ ngoài và I/O

Khi dữ liệu lớn hơn RAM, chi phí đọc và ghi khối dữ liệu có thể chi phối thời gian chạy. Mô hình bộ nhớ ngoài thường dùng:

- \(N\): số phần tử hoặc lượng dữ liệu cần xử lý.
- \(M\): dung lượng bộ nhớ trong có thể dùng.
- \(B\): số phần tử hoặc byte được truyền trong một khối I/O.

Một lần đọc một khối có thể được tính là một phép truyền khối, dù khối đó chứa nhiều phần tử. Khi đó, chi phí không chỉ là số phép toán CPU mà còn là số lần truyền khối giữa bộ nhớ trong và bộ nhớ ngoài.

Mô hình RAM, mô hình bit và mô hình I/O trả lời các câu hỏi khác nhau. Khi nêu độ phức tạp, cần nói rõ đang đếm thao tác nào và kích thước đầu vào được đo ra sao.

## 3. Đếm thao tác trong mô hình chi phí đơn vị

Để phân tích thời gian, trước hết hãy xác định thao tác nào được tính là nguyên thủy trong mô hình đã chọn. Sau đó đếm số lần thực hiện theo kích thước đầu vào.

### 3.1. Ví dụ: tính tổng mảng số nguyên cố định

~~~python
def tinh_tong(a):
    tong = 0
    for i in range(len(a)):
        tong = tong + a[i]
    return tong
~~~

Giả sử mảng có \(n\) số nguyên máy và mô hình xem phép đọc phần tử, phép cộng, phép gán, so sánh chỉ số và tăng chỉ số là chi phí hằng số.

- Khởi tạo biến tổng: một số cố định thao tác.
- Khởi tạo chỉ số: một số cố định thao tác.
- Thân vòng lặp: thực hiện \(n\) lần.
- Kiểm tra điều kiện vòng lặp: thực hiện \(n+1\) lần.
- Trả kết quả: một số cố định thao tác.

Do đó, có thể biểu diễn:

\[
T(n)=c_0+c_1n+c_2(n+1)=\Theta(n)
\]

Nếu chuyển sang mô hình số nguyên tùy ý, chi phí phép cộng có thể tăng theo độ dài bit của biến tổng. Khi đó, cần phân tích lại thao tác cộng thay vì giữ nguyên kết luận từ mô hình từ máy.

### 3.2. Ví dụ: hai vòng lặp lồng nhau

~~~python
def cap_nhat_ma_tran(n):
    for i in range(n):
        for j in range(n):
            xu_ly_o(i, j)
~~~

Nếu mỗi lần gọi hàm xử lý một ô có chi phí hằng số và hai vòng lặp đều chạy đủ \(n\) lần, thao tác xử lý ô được thực hiện \(n^2\) lần. Chi phí là:

\[
T(n)=c_0+c_1n+c_2n^2=\Theta(n^2)
\]

Kết luận này phụ thuộc vào giả thiết **xu_ly_o** có chi phí \(O(1)\). Nếu hàm đó so sánh hai chuỗi dài \(L\), hoặc tìm kiếm tuyến tính trong danh sách \(n\) phần tử, chi phí thân vòng lặp không còn hằng số. Khi ấy, tổng thời gian phải nhân thêm chi phí của thao tác bên trong.

### 3.3. Ví dụ: vòng lặp gọi phép xử lý có kích thước thay đổi

~~~python
def dem_ky_tu(chuoi):
    dem = 0
    for ky_tu in chuoi:
        if ky_tu == "a":
            dem += 1
    return dem
~~~

Nếu chuỗi có \(n\) ký tự và phép đọc một ký tự, so sánh ký tự, tăng biến đếm đều được coi là hằng số, thời gian là \(\Theta(n)\). Nếu mỗi lần lặp lại tính một biểu thức tạo bản sao toàn bộ chuỗi, chi phí có thể thành \(\Theta(n^2)\). Khi phân tích mã thực tế, cần biết ngữ nghĩa của từng thao tác trong ngôn ngữ và thư viện đang dùng.

## 4. Khi phép toán số học không còn là hằng số

Một giả định thường gặp là cộng, trừ, nhân và chia đều có chi phí \(O(1)\). Giả định này phù hợp khi toán hạng có kích thước cố định trong mô hình từ máy. Nó không phù hợp với số nguyên độ chính xác tùy ý hoặc số có độ dài tăng theo đầu vào.

### 4.1. Cộng và so sánh số nguyên lớn

Một số nguyên có \(b\) bit cần khoảng \(b\) bit để biểu diễn. Cộng hai số có độ dài tối đa \(b\) bit cần xử lý từ bit thấp đến bit cao và lan truyền số nhớ, nên thuật toán cộng thông thường có thời gian \(O(b)\).

So sánh hai số nguyên lớn có thể dừng sớm nếu độ dài hoặc các bit cao khác nhau. Tuy nhiên, trong trường hợp xấu nhất, hai số có nhiều bit đầu giống nhau và phải xét đến \(O(b)\) bit. Vì vậy cận xấu nhất là \(O(b)\).

Nếu cộng \(n\) số nguyên, mỗi số có tối đa \(b\) bit, tổng trung gian có thể cần đến \(b+\lceil\log_2 n\rceil\) bit. Với phép cộng thông thường, một cận đơn giản cho toàn bộ quá trình là:

\[
O\bigl(n(b+\log n)\bigr)
\]

Đây là cận theo số bit, giả sử biểu diễn số nguyên có độ dài tương ứng và không có giới hạn tràn số kiểu máy.

### 4.2. Nhân số nguyên lớn

Với hai số có \(b\) bit:

- Nhân theo phương pháp phổ thông cần \(O(b^2)\) phép toán bit.
- Các phương pháp chia để trị hoặc nhân nhanh có thể giảm số phép toán khi \(b\) rất lớn.

Do đó, một vòng lặp thực hiện \(n\) phép nhân không nhất thiết có thời gian \(\Theta(n)\). Nếu mỗi phép nhân xử lý số có độ dài \(b(n)\), thời gian có dạng \(O(n\cdot M(b(n)))\), trong đó \(M(b)\) biểu diễn chi phí nhân hai số \(b\) bit theo thuật toán số học đang dùng.

### 4.3. Lũy thừa và phép chia

Tính lũy thừa có thể tạo ra kết quả ngày càng dài. Ngay cả khi thuật toán dùng lũy thừa nhanh với \(O(\log e)\) phép nhân để tính \(a^e\), mỗi phép nhân có chi phí phụ thuộc độ dài bit của các toán hạng. Đếm số phép nhân thôi chưa đủ để biết tổng thời gian theo mô hình bit.

Tương tự, phép chia số nguyên lớn có chi phí phụ thuộc độ dài bit của số bị chia và số chia. Cần dùng mô hình số học phù hợp với kích thước toán hạng thay vì xem tất cả phép chia là một thao tác như nhau.

## 5. Chuỗi và dữ liệu có độ dài thay đổi

Chuỗi thường được xem là một đối tượng, nhưng nhiều thao tác trên chuỗi phải đọc hoặc tạo ra một số lượng ký tự phụ thuộc độ dài.

| Thao tác | Chi phí thường gặp | Điều kiện hoặc giả thiết |
|---|---:|---|
| Lấy độ dài chuỗi | \(O(1)\) | Độ dài được lưu sẵn trong đối tượng |
| Truy cập ký tự theo chỉ số | \(O(1)\) | Biểu diễn hỗ trợ truy cập ngẫu nhiên và ký tự có đơn vị lưu trữ cố định |
| Duyệt toàn bộ chuỗi dài \(L\) | \(O(L)\) | Mỗi ký tự được xử lý trong thời gian hằng số |
| Sao chép chuỗi dài \(L\) | \(O(L)\) | Phải ghi \(L\) ký tự vào vùng mới |
| So sánh hai chuỗi dài tối đa \(L\) | \(O(L)\) | Cận xấu nhất khi phải xét gần hết ký tự |
| Tính mã băm từ toàn bộ chuỗi | \(O(L)\) | Không có mã băm được lưu sẵn |

Ví dụ, kiểm tra một chuỗi có bằng chuỗi khác hay không có thể dừng ngay ở ký tự đầu tiên khác nhau. Nhưng nếu hai chuỗi giống nhau hoặc chỉ khác ở cuối, thuật toán phải kiểm tra gần hết nội dung. Vì vậy, cận xấu nhất phụ thuộc \(L\).

Nếu thuật toán sắp xếp \(n\) chuỗi có độ dài tối đa \(L\) bằng phép so sánh từ điển, số phép so sánh có thể là \(O(n\log n)\), nhưng mỗi phép so sánh có thể tốn \(O(L)\). Một cận đơn giản là \(O(nL\log n)\). Trong một số bài toán, có thể phân tích tinh hơn dựa trên tổng số ký tự được xét, nhưng không nên bỏ qua chi phí so sánh chuỗi.

## 6. Truy cập mảng, danh sách và cấu trúc dữ liệu

Không phải mọi thao tác trông giống nhau ở cấp độ mã nguồn đều có cùng chi phí.

### 6.1. Truy cập mảng

Trong mô hình RAM, nếu phần tử có kích thước cố định và địa chỉ được tính trực tiếp từ chỉ số, truy cập \(a[i]\) có chi phí \(O(1)\). Với mảng liên tục, địa chỉ phần tử thường được tính từ địa chỉ đầu, kích thước phần tử và chỉ số.

Tuy nhiên, nếu một phần tử là một đối tượng có độ dài thay đổi, việc lấy tham chiếu đến đối tượng có thể \(O(1)\), còn đọc, giải mã hoặc sao chép toàn bộ nội dung đối tượng có thể tốn thời gian tỷ lệ với kích thước của nó.

### 6.2. Danh sách liên kết

Với danh sách liên kết đơn, muốn lấy phần tử ở vị trí thứ \(i\), ta phải đi qua các nút trước đó. Truy cập theo chỉ số có thể tốn \(O(i)\), và cận xấu nhất là \(O(n)\). Việc lấy phần tử đầu danh sách thường là \(O(1)\).

Vì vậy, một vòng lặp dùng chỉ số trên mảng và một vòng lặp mô phỏng cùng cách truy cập trên danh sách liên kết có thể có chi phí khác nhau. Cần xác định cấu trúc dữ liệu thực tế.

### 6.3. Bảng băm và cây tìm kiếm

Tra cứu bảng băm thường được mô tả là \(O(1)\) kỳ vọng hoặc trung bình theo giả thiết phân phối băm phù hợp và tải bảng được kiểm soát. Nhưng:

- Tính mã băm cho khóa có thể tốn thời gian tỷ lệ với độ dài khóa.
- So sánh hai khóa có thể tốn thời gian tỷ lệ với kích thước khóa trong trường hợp xấu nhất.
- Va chạm nhiều có thể làm thao tác tra cứu chậm hơn, thậm chí \(O(n)\) trong trường hợp xấu với một số cách triển khai.

Với cây tìm kiếm cân bằng, số bước đi qua cây thường là \(O(\log n)\), nhưng mỗi phép so sánh khóa vẫn có thể phụ thuộc kích thước khóa. Nếu khóa là chuỗi dài \(L\), một cận đơn giản cho tìm kiếm là \(O(L\log n)\).

## 7. Cấp phát, sao chép và thao tác thư viện

Một lời gọi hàm thư viện có thể trông như một thao tác duy nhất trong mã nguồn, nhưng bên trong nó có thể thực hiện nhiều công việc.

Ví dụ:

- Nối hai chuỗi có thể phải cấp phát vùng mới và sao chép nội dung, nên chi phí phụ thuộc tổng độ dài chuỗi.
- Sao chép một mảng có \(n\) phần tử cần \(O(n)\) thời gian nếu phải ghi từng phần tử.
- Thêm phần tử vào mảng động thường có chi phí \(O(1)\) khấu hao trong một chuỗi thao tác, nhưng một lần mở rộng dung lượng có thể cần \(O(n)\) để cấp phát và sao chép.
- Sắp xếp thư viện có thể dùng \(O(n\log n)\) phép so sánh, và chi phí mỗi phép so sánh còn phụ thuộc kiểu dữ liệu.
- Phân tích cú pháp một tệp có \(N\) byte thường cần ít nhất \(O(N)\) thời gian để đọc hết dữ liệu; cấu trúc cú pháp tạo ra cũng cần bộ nhớ tương ứng.

Khi đọc mã, đừng chỉ đếm số dòng hoặc số lần gọi hàm. Hãy tìm hợp đồng và độ phức tạp của thao tác thư viện, cấu trúc dữ liệu, kiểu dữ liệu và cách quản lý bộ nhớ mà chương trình sử dụng.

## 8. Khi truy cập bộ nhớ không còn giống một thao tác đồng nhất

Mô hình RAM cơ bản xem truy cập một ô nhớ là chi phí hằng số. Trên máy thật, bộ nhớ có nhiều tầng:

- Thanh ghi và bộ nhớ đệm gần lõi xử lý có độ trễ thấp.
- Các mức cache lớn hơn có thể chậm hơn.
- RAM chính có độ trễ cao hơn cache.
- SSD và ổ đĩa có chi phí truy cập khác xa RAM.

Hai thuật toán cùng thực hiện \(O(n)\) phép đọc có thể có thời gian thực tế rất khác nhau. Một thuật toán quét mảng tuần tự thường tận dụng tính cục bộ không gian và cache tốt. Một thuật toán nhảy ngẫu nhiên giữa nhiều vị trí có thể gây nhiều cache miss.

Trong mô hình RAM, cả hai có thể vẫn được mô tả là \(O(n)\) lần truy cập. Nếu cần giải thích hiệu năng thực tế, có thể dùng mô hình cache hoặc mô hình I/O để tính số lần truyền khối, cache miss hoặc truy cập thiết bị ngoài.

Không nên thay đổi mô hình giữa chừng mà không nói rõ. Nếu một phân tích đếm mỗi truy cập RAM là một đơn vị, hãy giữ giả thiết đó trong toàn bộ lập luận. Nếu muốn mô hình hóa chi phí cache, cần định nghĩa thêm kích thước khối, dung lượng cache và chính sách truy cập.

## 9. Chi phí I/O và truyền dữ liệu

Đối với dữ liệu lớn, đọc hoặc ghi dữ liệu có thể tốn nhiều thời gian hơn các phép toán số học đơn giản. Một thao tác đọc một khối có chi phí phụ thuộc thiết bị, vị trí dữ liệu, kích thước khối và trạng thái hệ thống.

### 9.1. Mô hình truyền khối

Trong mô hình I/O, giả sử bộ nhớ trong có thể giữ \(M\) phần tử và mỗi lần truyền chuyển được \(B\) phần tử. Đọc tuần tự \(N\) phần tử cần khoảng:

\[
\Theta\left(\frac{N}{B}\right)
\]

lần truyền khối, nếu dữ liệu được bố trí liên tục và các khối được đọc tuần tự.

Nếu thuật toán đọc từng phần tử ở vị trí ngẫu nhiên và mỗi lần truy cập gây một lần nạp khối khác nhau, số lần truyền có thể lớn hơn nhiều. Vì vậy, số phép truy cập phần tử và số lần I/O khối là hai đại lượng khác nhau.

### 9.2. Mô hình độ trễ và băng thông

Đối với truyền dữ liệu qua mạng, một mô hình đơn giản thường dùng:

\[
T(m)=\alpha+\beta m
\]

Trong đó:

- \(m\) là lượng dữ liệu truyền.
- \(\alpha\) là chi phí độ trễ cố định của việc khởi tạo một lần truyền.
- \(\beta\) là chi phí trên mỗi đơn vị dữ liệu, liên quan đến băng thông.

Nếu gửi một thông điệp rất nhỏ, độ trễ \(\alpha\) có thể chi phối. Nếu gửi dữ liệu lớn, thành phần \(\beta m\) trở nên đáng kể. Vì vậy, gom nhiều dữ liệu thành ít thông điệp có thể giảm số lần trả chi phí độ trễ, nhưng có thể làm tăng bộ nhớ đệm hoặc thời gian chờ gom dữ liệu.

Đây là mô hình gần đúng để suy luận thuật toán phân tán; thời gian mạng thực tế còn chịu ảnh hưởng của tắc nghẽn, định tuyến, truyền lại và tải hệ thống.

## 10. Chi phí đồng bộ và thuật toán song song

Trong thuật toán song song, không thể luôn coi việc tạo tác vụ, khóa, chờ hoặc trao đổi kết quả là chi phí bằng không.

Một thao tác đồng bộ có thể gồm:

- Tạo và lập lịch một tác vụ.
- Chờ một luồng khác hoàn tất.
- Giành hoặc nhả khóa.
- Trao đổi dữ liệu giữa các worker.
- Đồng bộ tại một hàng rào (barrier).

Nếu thuật toán tạo \(p\) tác vụ nhưng mỗi tác vụ chỉ làm một lượng công việc rất nhỏ, chi phí lập lịch và đồng bộ có thể lớn hơn phần tính toán hữu ích. Một mô hình thời gian song song cần tính cả công việc \(W\), độ sâu phụ thuộc \(D\), số bộ xử lý \(P\) và chi phí điều phối thích hợp. Công thức lý tưởng như \(W/P\) chỉ là một cận tham khảo khi bỏ qua nhiều chi phí thực thi.

Tương tự, một phép cộng nguyên thủy có thể được xem là \(O(1)\), nhưng phép cộng kết quả trên nhiều worker có thể cần truyền dữ liệu và đồng bộ. Khi phân tích, hãy tách chi phí tính toán cục bộ khỏi chi phí giao tiếp.

## 11. Chi phí kỳ vọng, khấu hao và trường hợp xấu nhất

Một số thao tác không có chi phí hằng số trong mọi trường hợp, nhưng vẫn có thể có chi phí hằng số theo một thước đo khác.

### 11.1. Chi phí kỳ vọng

Tra cứu bảng băm có thể là \(O(1)\) kỳ vọng khi hàm băm phân bố khóa đủ tốt, hệ số tải được kiểm soát và khóa có kích thước cố định. Cần nêu rõ giả thiết về phân phối hoặc hành vi của hàm băm. Nếu khóa dài \(L\), việc tính mã băm có thể cần \(O(L)\) thời gian, dù số lần dò trung bình trong bảng là hằng số.

### 11.2. Chi phí khấu hao

Thêm phần tử vào mảng động thường có chi phí \(O(1)\) khấu hao trên một chuỗi thao tác. Một lần thêm có thể gây mở rộng và sao chép \(O(n)\) phần tử, nhưng các lần mở rộng thưa dần theo chiến lược tăng dung lượng hình học.

Chi phí khấu hao là cận cho tổng chi phí của một chuỗi thao tác, chia cho số thao tác. Nó không nói rằng từng thao tác riêng lẻ đều mất thời gian hằng số.

### 11.3. Trường hợp xấu nhất

Khi hệ thống có thể nhận đầu vào đối kháng hoặc dữ liệu có cấu trúc đặc biệt, cận kỳ vọng có thể không đủ. Ví dụ, một bảng băm có thể gặp nhiều va chạm; một thuật toán sắp xếp có thể gặp đầu vào khiến phân hoạch mất cân bằng; một phép so sánh chuỗi có thể phải đọc gần hết chuỗi.

Khi báo cáo, cần phân biệt rõ:

- Cận xấu nhất: chi phí lớn nhất trên đầu vào hợp lệ có kích thước đã cho.
- Cận trung bình: chi phí trung bình theo một phân phối đầu vào được xác định.
- Cận kỳ vọng: kỳ vọng theo lựa chọn ngẫu nhiên của thuật toán hoặc phân phối đã nêu.
- Cận khấu hao: chi phí trung bình trên một chuỗi thao tác, theo phương pháp phân tích khấu hao.

Không nên dùng từ “trung bình” chung chung nếu chưa nói rõ trung bình theo đối tượng nào.

## 12. Từ chi phí thao tác đến độ phức tạp tiệm cận

Sau khi chọn mô hình và xác định chi phí từng thao tác, ta xây dựng biểu thức thời gian. Ví dụ, một thuật toán thực hiện:

- \(n\) phép truy cập mảng.
- \(n\) phép cộng số nguyên máy.
- \(n\) phép so sánh điều kiện.
- Một số cố định thao tác khởi tạo.

Trong mô hình từ máy:

\[
T(n)=c_0+c_1n+c_2n+c_3n
=\Theta(n)
\]

Nếu thay mỗi phần tử bằng một số nguyên \(b\) bit và phép cộng tốn \(O(b)\), biểu thức có thể đổi thành:

\[
T(n,b)=O(nb)
\]

Nếu dữ liệu nằm trên đĩa và thuật toán đọc tuần tự, ngoài chi phí CPU còn có số lần truyền khối:

\[
I/O(N)=\Theta(N/B)
\]

Ba biểu thức này không cạnh tranh với nhau; chúng mô tả cùng một chương trình theo các mô hình và đại lượng khác nhau.

### Hệ số cố định và bậc tăng trưởng

Trong cùng một mô hình, nếu:

\[
T_1(n)=3n+20,\qquad T_2(n)=100n+5
\]

thì cả hai đều có độ phức tạp \(\Theta(n)\). Tuy nhiên, \(T_2\) có thể chậm hơn trên nhiều kích thước thực tế vì hệ số lớn. Ký pháp tiệm cận mô tả tốc độ tăng, không dự đoán chính xác thời gian chạy ở mọi kích thước.

Khi so sánh triển khai thực tế, hệ số, hằng số chi phí, cache, trình biên dịch và dữ liệu đầu vào có thể quan trọng. Khi chứng minh xu hướng tiệm cận, ta quan tâm bậc tăng trưởng và các giả thiết của mô hình.

## 13. Cách quyết định có thể xem một thao tác là hằng số hay không

Khi gặp một phép toán trong mã hoặc giả mã, hãy lần lượt đặt các câu hỏi:

1. **Kích thước toán hạng có bị giới hạn không?** Nếu số, chuỗi hoặc khóa có thể dài tùy theo đầu vào, chi phí có thể phụ thuộc độ dài.
2. **Thao tác có phải xử lý toàn bộ dữ liệu không?** Sao chép, băm, mã hóa, giải mã hoặc so sánh toàn bộ đối tượng thường phụ thuộc kích thước đối tượng.
3. **Cấu trúc dữ liệu có bảo đảm thao tác đó không?** Truy cập mảng thường là \(O(1)\), nhưng truy cập theo chỉ số trên danh sách liên kết là \(O(n)\).
4. **Có giả thiết xác suất hoặc khấu hao không?** Nếu có, cần nêu rõ đó là cận kỳ vọng, trung bình hay khấu hao; không gọi nó là cận xấu nhất.
5. **Dữ liệu có nằm trong RAM không?** Nếu phải đọc đĩa, truyền mạng hoặc trao đổi giữa worker, hãy tính thêm chi phí I/O hoặc giao tiếp.
6. **Có tạo bản sao hoặc cấp phát lại không?** Một lệnh duy nhất có thể sao chép nhiều phần tử hoặc mở rộng vùng nhớ.
7. **Mô hình đang dùng đo gì?** Số thao tác CPU, số bit, lần truy cập bộ nhớ, lần truyền khối hay thời gian thực tế?

Nếu câu trả lời cho thấy kích thước thao tác tăng theo đầu vào, hãy thay giả định \(O(1)\) bằng hàm chi phí phù hợp. Nếu thao tác thật sự xử lý một lượng dữ liệu bị chặn bởi hằng số độc lập với đầu vào, giả định hằng số có thể hợp lý.

## 14. Ví dụ tổng hợp: sắp xếp các chuỗi

Giả sử có \(n\) chuỗi, mỗi chuỗi dài tối đa \(L\), và cần sắp xếp chúng theo thứ tự từ điển.

Một phân tích sơ bộ cho thuật toán sắp xếp so sánh:

1. Có \(O(n\log n)\) phép so sánh chuỗi.
2. Một phép so sánh có cận xấu nhất \(O(L)\), nếu phải xét gần hết chuỗi.
3. Do đó, cận trên đơn giản cho thời gian là \(O(nL\log n)\).

Nếu mọi chuỗi có độ dài bị chặn bởi một hằng số cố định \(L_0\), phép so sánh có thể được xem là \(O(1)\) theo \(n\), và ta thu được \(O(n\log n)\). Nhưng nếu \(L\) tăng theo \(n\), không thể bỏ \(L\) khỏi biểu thức.

Giả sử sau đó thuật toán cần sao chép chuỗi vào một mảng kết quả. Việc sao chép toàn bộ nội dung có thể cần \(O(nL)\) thời gian và \(O(nL)\) bộ nhớ đầu ra. Nếu chỉ sắp xếp các tham chiếu đến chuỗi, phần hoán đổi tham chiếu có thể là \(O(1)\) mỗi lần, nhưng so sánh nội dung chuỗi vẫn phụ thuộc \(L\).

Ví dụ này minh họa ba loại chi phí cần tách: số lần so sánh, chi phí mỗi lần so sánh và chi phí sao chép dữ liệu.

## 15. Đo thực nghiệm và giới hạn của mô hình

Mô hình lý thuyết giúp giải thích xu hướng; đo thực nghiệm cho biết một triển khai cụ thể hoạt động thế nào trên máy và dữ liệu cụ thể.

Một quy trình đo có thể gồm:

1. Xác định mô hình lý thuyết và thao tác được xem là đơn vị.
2. Tạo bộ dữ liệu với kích thước tăng dần; nếu có chuỗi hoặc số nguyên lớn, tăng riêng cả số lượng phần tử và độ dài từng phần tử.
3. Đo thời gian hoặc số thao tác bằng công cụ phù hợp. Phân biệt thời gian CPU, thời gian đồng hồ thực, thời gian I/O và thời gian chờ.
4. Lặp lại phép đo trong điều kiện ổn định, ghi nhận cấu hình máy, runtime, phiên bản thư viện và cách tạo dữ liệu.
5. So sánh xu hướng với dự đoán tiệm cận; kiểm tra xem có chi phí ẩn như cấp phát, sao chép, cache miss hoặc I/O không.
6. Báo cáo cả mô hình, giả thiết và phạm vi đo, tránh kết luận vượt quá dữ liệu đã quan sát.

Ví dụ, nếu một thuật toán có thời gian gần tuyến tính khi số phần tử tăng nhưng thời gian tăng mạnh khi độ dài chuỗi tăng, có thể chi phí so sánh hoặc băm chuỗi là thành phần đáng kể. Nếu thời gian thay đổi lớn giữa truy cập tuần tự và ngẫu nhiên, mô hình RAM có thể chưa giải thích đầy đủ hành vi cache và bộ nhớ.

Đo thực nghiệm không thay thế chứng minh độ phức tạp. Một vài lần chạy không chứng minh cận tiệm cận cho mọi đầu vào. Ngược lại, mô hình lý thuyết cũng không dự đoán chính xác mọi hằng số và hiệu ứng phần cứng. Cần dùng hai cách tiếp cận để trả lời đúng câu hỏi đang đặt ra.

## 16. Bảng tham khảo nhanh

| Tình huống | Có thể dùng chi phí hằng số khi... | Cần mô hình chi tiết hơn khi... |
|---|---|---|
| Cộng số nguyên | Số nguyên vừa trong số cố định từ máy | Số nguyên có độ dài bit tăng theo đầu vào |
| Truy cập mảng | Phần tử có kích thước cố định, chỉ số hợp lệ | Cần giải mã hoặc sao chép đối tượng có kích thước thay đổi |
| So sánh khóa | Khóa có kích thước cố định | Khóa là chuỗi hoặc cấu trúc lớn |
| Tra cứu bảng băm | Phân tích kỳ vọng, khóa cố định và giả thiết băm được nêu | Khóa dài, va chạm xấu hoặc cần cận xấu nhất |
| Nối chuỗi | Độ dài hai chuỗi bị chặn bởi hằng số | Độ dài tăng theo đầu vào và phải sao chép nội dung |
| Thêm vào mảng động | Phân tích khấu hao trên chuỗi thao tác | Xét thời gian xấu nhất của một lần mở rộng |
| Đọc dữ liệu | Dữ liệu đã ở RAM và thao tác trên một từ | Đọc tệp, khối đĩa hoặc luồng mạng |
| Giao tiếp song song | Chỉ tính phép toán cục bộ trong mô hình lý tưởng | Có lập lịch, đồng bộ hoặc truyền dữ liệu giữa worker |
| Cấp phát đối tượng | Mô hình trừu tượng quy ước chi phí cố định | Cần tính kích thước, sao chép, thu gom rác hoặc áp lực bộ nhớ |

## 17. Bài tập tự kiểm tra

### Bài 1

Một thuật toán duyệt \(n\) số nguyên 64 bit và cộng chúng vào biến tổng 64 bit. Theo mô hình RAM từ máy, có thể xem phép cộng là hằng số không? Nếu thay bằng số nguyên độ chính xác tùy ý, điều gì thay đổi?

**Đáp án:** Với giả thiết mỗi số và tổng vừa trong một từ 64 bit, phép cộng được xem là \(O(1)\), nên một lượt duyệt có thời gian \(\Theta(n)\). Với số nguyên tùy ý, chi phí cộng phụ thuộc số bit của tổng trung gian; phải dùng mô hình bit và tính thêm độ dài toán hạng.

### Bài 2

Một vòng lặp chạy \(n\) lần. Mỗi lần so sánh hai chuỗi có độ dài tối đa \(L\). Cận trên đơn giản cho thời gian là bao nhiêu?

**Đáp án:** \(O(nL)\), vì có \(n\) phép so sánh và mỗi phép so sánh có thể cần \(O(L)\) thời gian trong trường hợp xấu nhất.

### Bài 3

Một thuật toán thực hiện \(n\) lần tra cứu bảng băm. Có thể kết luận thời gian là \(O(n)\) trong mọi trường hợp không?

**Đáp án:** Không. Có thể kết luận \(O(n)\) kỳ vọng nếu giả thiết băm phù hợp, hệ số tải được kiểm soát và khóa có kích thước cố định. Trường hợp va chạm xấu có thể khiến một lần tra cứu tốn \(O(n)\), làm cận tổng xấu nhất lớn hơn.

### Bài 4

Một chương trình đọc tuần tự tệp có \(N\) phần tử, mỗi khối chứa \(B\) phần tử. Theo mô hình I/O, số lần truyền khối có bậc nào?

**Đáp án:** \(\Theta(N/B)\), nếu các phần tử được bố trí tuần tự và mỗi lần đọc chuyển được một khối.

### Bài 5

Một lời gọi hàm thư viện có một dòng trong mã nguồn. Vì sao không thể tự động tính nó là \(O(1)\)?

**Đáp án:** Hàm có thể duyệt, sao chép, sắp xếp, băm hoặc cấp phát dữ liệu có kích thước phụ thuộc đầu vào. Cần xem hợp đồng và độ phức tạp của hàm, kiểu dữ liệu và cấu trúc mà nó thao tác.

## 18. Kết luận

Chi phí đơn vị là một giả định của mô hình tính toán, không phải thuộc tính mặc định của mọi câu lệnh. Trong mô hình RAM với từ máy cố định, nhiều phép toán trên giá trị có kích thước cố định có thể được tính là \(O(1)\). Khi kích thước số nguyên, chuỗi, khóa hoặc đối tượng tăng theo đầu vào, chi phí xử lý chúng có thể tăng theo số bit hoặc số phần tử. Khi dữ liệu đi qua cache, đĩa, mạng hoặc nhiều worker, cần tính thêm chi phí truy cập, truyền và đồng bộ phù hợp.

Một phân tích đáng tin cậy luôn nêu đơn vị đo, mô hình, kích thước đầu vào và giả thiết về từng thao tác. Sau đó mới đếm số lần thao tác, nhân với chi phí của chúng và rút gọn theo ký pháp tiệm cận. Nhờ vậy, kết luận không chỉ đúng trong một mô hình được chọn rõ ràng mà còn giúp nhận ra khi nào cần mô hình chi tiết hơn để đánh giá thuật toán trên dữ liệu thực tế.
