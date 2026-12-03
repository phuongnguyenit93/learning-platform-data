# Từ mô tả bài toán đến tham số đầu vào và mô hình chi phí

Phân tích thuật toán bắt đầu trước khi đếm vòng lặp hay viết ký hiệu \(O\). Trước hết, cần hiểu chính xác bài toán đang yêu cầu điều gì, dữ liệu đầu vào có quy mô ra sao và phép tính nào được xem là tốn chi phí. Nếu mô hình hóa sai đầu vào hoặc chọn mô hình chi phí không phù hợp, kết quả phân tích có thể rất chính xác về mặt đại số nhưng lại không mô tả đúng chương trình thực tế.

Bài học này trình bày cách chuyển một mô tả bài toán thành đặc tả tính toán, xác định các tham số biểu diễn kích thước đầu vào và xây dựng mô hình chi phí để phân tích thời gian, bộ nhớ cũng như các tài nguyên khác.

## 1. Vì sao phải mô hình hóa bài toán?

Một mô tả tự nhiên thường nói về mục tiêu, chẳng hạn “tìm một phần tử trong danh sách”, “xác định đường đi giữa hai thành phố” hoặc “sắp xếp các hồ sơ theo ngày”. Những câu mô tả này chưa đủ để phân tích thuật toán. Ta còn cần biết:

- Dữ liệu nào được cung cấp và dữ liệu đó có dạng gì?
- Đầu ra cần trả về là gì? Có thể có nhiều đáp án đúng hay không?
- Những điều kiện nào phải đúng với đầu vào?
- Một bộ dữ liệu lớn được đo bằng đại lượng nào?
- Ta muốn đo thời gian, bộ nhớ, số lần truy cập dữ liệu hay một tài nguyên khác?
- Những thao tác nào được tính là một đơn vị chi phí?

Có thể xem quá trình phân tích là một chuỗi chuyển đổi:

1. Mô tả mục tiêu bằng ngôn ngữ tự nhiên.
2. Xác định đầu vào, đầu ra và các ràng buộc.
3. Chọn tham số mô tả kích thước dữ liệu.
4. Chọn mô hình tính toán và đơn vị chi phí.
5. Biểu diễn chi phí thành hàm theo các tham số.
6. Phân tích hàm chi phí khi quy mô đầu vào tăng.

Mỗi bước đều cần được giải thích. Không nên chọn ngay một công thức độ phức tạp trước khi biết biến trong công thức đại diện cho điều gì.

## 2. Chuyển mô tả tự nhiên thành đặc tả đầu vào và đầu ra

Một bài toán thuật toán có thể được mô tả bằng một hợp đồng gồm miền đầu vào hợp lệ và điều kiện mà đầu ra phải thỏa mãn.

### 2.1. Xác định đầu vào

Hãy liệt kê từng thành phần dữ liệu và kiểu của nó. Ví dụ, với bài toán tìm giá trị lớn nhất trong một dãy số:

- Đầu vào là một dãy số nguyên \(A\).
- Dãy có \(n\) phần tử.
- Nếu yêu cầu luôn có một phần tử lớn nhất, cần quy định \(n \geq 1\).
- Nếu dãy có thể rỗng, đặc tả phải quy định trường hợp đó được xử lý như thế nào.

Ràng buộc là một phần của bài toán. Giả định \(n \geq 1\) khi đề bài cho phép dãy rỗng có thể khiến thuật toán sai ngay cả khi phần vòng lặp được viết đúng.

### 2.2. Xác định đầu ra

Đầu ra có thể là một giá trị, một vị trí, một cấu trúc dữ liệu, một lời khẳng định đúng/sai hoặc một nghiệm tối ưu.

Với bài toán tìm phần tử lớn nhất, có ít nhất hai cách đặc tả đầu ra:

- Trả về giá trị lớn nhất trong dãy.
- Trả về chỉ số của một phần tử có giá trị lớn nhất.

Hai yêu cầu này khác nhau. Nếu trả về chỉ số, cần xác định chỉ số bắt đầu từ 0 hay 1. Nếu có nhiều phần tử cùng đạt cực đại, có thể chấp nhận bất kỳ chỉ số nào trong số đó hoặc yêu cầu chỉ số xuất hiện đầu tiên.

### 2.3. Viết điều kiện đúng

Điều kiện đúng mô tả mối quan hệ giữa đầu vào và đầu ra. Với dãy \(A\) không rỗng, một chỉ số \(i\) là đáp án hợp lệ nếu:

\[
0 \leq i < n
\]

và

\[
A[i] \geq A[j] \quad \text{với mọi } 0 \leq j < n.
\]

Điều kiện này giúp phân biệt rõ yêu cầu của bài toán với cách một thuật toán thực hiện nó. Một thuật toán có thể duyệt từ trái sang phải, dùng sắp xếp hoặc dùng cấu trúc dữ liệu khác; tất cả đều phải tạo ra đầu ra thỏa mãn cùng một điều kiện.

### 2.4. Tách yêu cầu khỏi cách cài đặt

Đặc tả bài toán nên mô tả dữ liệu và kết quả, không phụ thuộc vào một thuật toán cụ thể. Chẳng hạn, “tìm đường đi từ đỉnh \(s\) đến đỉnh \(t\)” là yêu cầu. “Dùng BFS trên danh sách kề” là một lựa chọn giải thuật và biểu diễn dữ liệu.

Việc tách hai phần này cho phép so sánh nhiều thuật toán trên cùng một bài toán. Khi thuật toán thay đổi, đặc tả đầu vào và đầu ra vẫn giữ nguyên.

## 3. Chọn tham số mô tả kích thước đầu vào

Kích thước đầu vào không phải lúc nào cũng là một con số duy nhất. Tham số phù hợp phụ thuộc vào cấu trúc dữ liệu và công việc mà thuật toán cần thực hiện.

| Dạng đầu vào | Tham số thường dùng | Ý nghĩa |
|---|---:|---|
| Dãy hoặc mảng | \(n\) | Số phần tử |
| Hai dãy | \(n, m\) | Số phần tử của từng dãy |
| Ma trận | \(r, c\) | Số hàng và số cột |
| Đồ thị | \(V, E\) | Số đỉnh và số cạnh |
| Chuỗi ký tự | \(n\) hoặc \(m,n\) | Độ dài chuỗi hoặc các chuỗi |
| Tập truy vấn | \(n, q\) | Kích thước dữ liệu và số truy vấn |
| Số nguyên lớn | \(b\) | Số bit cần để biểu diễn số |
| Cấu trúc cây | \(n, h\) | Số nút và chiều cao cây |

Ví dụ:

- Với thuật toán sắp xếp một dãy, \(n\) là số phần tử.
- Với thuật toán xử lý đồ thị, chỉ dùng số đỉnh \(V\) có thể bỏ sót ảnh hưởng của số cạnh \(E\).
- Với phép nhân ma trận kích thước \(r \times s\) và \(s \times c\), cả ba tham số \(r,s,c\) đều có thể ảnh hưởng đến số phép tính.
- Với hệ thống tìm kiếm có \(n\) bản ghi và \(q\) truy vấn, chi phí xây dựng chỉ mục và chi phí trả lời truy vấn cần được xem xét riêng.

### 3.1. Dùng nhiều tham số khi cần thiết

Nếu đầu vào có nhiều thành phần độc lập, hãy giữ các tham số riêng cho đến khi có lý do để gộp chúng. Ví dụ, thuật toán duyệt đồ thị bằng danh sách kề thường có chi phí tỷ lệ với \(V+E\). Viết thành \(O(V+E)\) thể hiện được cả quy mô đỉnh lẫn cạnh.

Nếu tự giả định đồ thị luôn thưa hoặc luôn dày, ta có thể thay \(E\) bằng một biểu thức theo \(V\), nhưng giả định đó phải xuất phát từ đặc tả hoặc miền dữ liệu đang nghiên cứu.

### 3.2. Phân biệt giá trị và độ dài biểu diễn

Một lỗi phổ biến là coi giá trị số nguyên cũng chính là kích thước đầu vào. Một số nguyên dương \(N\) được biểu diễn ở hệ nhị phân cần số bit xấp xỉ:

\[
b = \lfloor \log_2 N \rfloor + 1.
\]

Do đó, kích thước biểu diễn của \(N\) tăng theo \(\log N\), không tăng theo \(N\).

Sự khác biệt này rất quan trọng. Một thuật toán thực hiện \(N\) bước có thời gian \(O(N)\) theo giá trị số \(N\), nhưng nếu đầu vào chỉ là biểu diễn nhị phân của \(N\), số bước đó tăng theo hàm mũ của độ dài đầu vào \(b\), vì \(N\) có thể xấp xỉ \(2^b\).

Trong mô hình RAM với từ máy có kích thước cố định, người ta thường xem một số nguyên vừa một từ máy và các phép toán cơ bản trên nó có chi phí hằng số. Với số nguyên tùy ý lớn, phép cộng, nhân hoặc so sánh có thể cần chi phí phụ thuộc vào số bit. Khi phân tích số học chính xác, cần nói rõ đang dùng mô hình nào.

### 3.3. Tham số phải phản ánh phần dữ liệu thuật toán thực sự xử lý

Một chương trình có thể nhận một tệp lớn nhưng chỉ đọc một phần; ngược lại, một tham số nhỏ có thể quyết định số vòng lặp rất lớn. Vì vậy, cần phân biệt:

- Kích thước toàn bộ dữ liệu đầu vào.
- Kích thước phần dữ liệu được thuật toán truy cập.
- Số lượng thao tác hoặc truy vấn được yêu cầu.
- Các đặc trưng cấu trúc ảnh hưởng đến công việc, như số cạnh, chiều cao cây hoặc số phần tử phân biệt.

Một tham số tốt giúp giải thích vì sao chi phí tăng khi dữ liệu thay đổi.

## 4. Mô hình hóa cách biểu diễn dữ liệu

Cùng một dữ liệu logic có thể được lưu bằng nhiều cấu trúc khác nhau. Cách biểu diễn ảnh hưởng đến cả bộ nhớ và số thao tác cần thực hiện.

Xét đồ thị có \(V\) đỉnh và \(E\) cạnh:

- **Ma trận kề** dùng một ma trận \(V \times V\), cần \(\Theta(V^2)\) ô nhớ. Kiểm tra trực tiếp xem hai đỉnh có cạnh nối hay không mất thời gian hằng số trong mô hình truy cập mảng.
- **Danh sách kề** lưu các đỉnh kề của từng đỉnh, thường cần \(\Theta(V+E)\) bộ nhớ với đồ thị vô hướng hoặc có hướng theo cách lưu cạnh tương ứng. Duyệt các hàng xóm của một đỉnh cần thời gian tỷ lệ với số hàng xóm của đỉnh đó.

Nếu bài toán cần duyệt tất cả đỉnh và cạnh, danh sách kề thường cho phép thuật toán đạt chi phí \(O(V+E)\). Nếu bài toán thường xuyên kiểm tra sự tồn tại của cạnh giữa hai đỉnh, ma trận kề có thể thuận tiện hơn. Không có một biểu diễn tốt nhất cho mọi loại thao tác.

Vì vậy, khi lập mô hình chi phí, cần nêu cấu trúc dữ liệu đang giả định. Một biểu thức chi phí không thể được diễn giải đầy đủ nếu bỏ qua cách dữ liệu được lưu và truy cập.

## 5. Chọn mô hình chi phí

Mô hình chi phí quy định tài nguyên nào được đo và cách quy đổi hoạt động của thuật toán thành đơn vị chi phí.

### 5.1. Mô hình RAM đơn giản

Mô hình RAM (Random Access Machine) thường được dùng trong phân tích thuật toán cơ bản. Mô hình giả định máy có bộ nhớ truy cập ngẫu nhiên và một số thao tác trên một từ máy có chi phí hằng số, chẳng hạn:

- Gán một giá trị.
- So sánh hai giá trị vừa một từ máy.
- Cộng hoặc trừ các số vừa một từ máy.
- Đọc hoặc ghi một phần tử mảng theo chỉ số.
- Thực hiện phép toán logic cơ bản.

Mô hình này giúp tập trung vào số lượng thao tác thay vì phụ thuộc vào một bộ xử lý cụ thể. Tuy nhiên, nó là một phép trừu tượng. Phép nhân, phép chia, truy cập bộ nhớ ngoài hoặc xử lý số nguyên rất lớn có thể không có chi phí giống nhau trong mọi mô hình.

### 5.2. Đếm thao tác cơ bản

Khi dùng RAM đơn giản, hãy chọn thao tác đại diện cho công việc chính của thuật toán. Ví dụ:

- Tìm kiếm: số lần so sánh khóa.
- Sắp xếp: số lần so sánh và hoán đổi phần tử.
- Duyệt đồ thị: số lần thăm đỉnh và xét cạnh.
- Xử lý chuỗi: số lần so sánh ký tự.
- Nhân ma trận: số phép nhân và phép cộng.

Không nhất thiết phải đếm mọi lệnh máy. Ta cần một thước đo nhất quán, đủ để mô tả xu hướng tăng của chi phí. Nếu một thao tác có vai trò khác biệt rõ rệt, có thể theo dõi nó bằng một hàm riêng.

### 5.3. Mô hình có trọng số

Trong một mô hình chi tiết hơn, mỗi loại thao tác có thể có trọng số riêng. Nếu thuật toán thực hiện \(C_1\) phép so sánh, \(C_2\) phép truy cập bộ nhớ và \(C_3\) phép nhân, chi phí có thể được mô tả như sau:

\[
T = w_1 C_1 + w_2 C_2 + w_3 C_3,
\]

trong đó \(w_i\) là chi phí gán cho từng loại thao tác.

Mô hình có trọng số hữu ích khi cần phản ánh đặc điểm của phần cứng hoặc ứng dụng. Khi mục tiêu chỉ là phân tích tăng trưởng tiệm cận trên một mô hình đơn giản, các hằng số thường được gộp lại.

### 5.4. Các mô hình cho tài nguyên đặc thù

Không phải mọi thuật toán đều được mô tả đầy đủ bằng số phép toán CPU.

- **Mô hình I/O** đếm số lần chuyển khối dữ liệu giữa bộ nhớ ngoài và bộ nhớ trong. Mô hình này phù hợp với dữ liệu lớn hơn dung lượng RAM.
- **Mô hình song song** có thể phân tích tổng công việc và độ dài đường thực thi phụ thuộc lẫn nhau. Tổng công việc cho biết lượng tính toán, còn độ dài đường thực thi cho biết giới hạn thời gian lý tưởng khi có đủ bộ xử lý.
- **Mô hình bộ nhớ** có thể quan tâm đến số ô nhớ phụ trợ, số từ máy hoặc lượng byte cần cấp phát.
- **Mô hình thực nghiệm** đo thời gian chạy, bộ nhớ đỉnh, số lần đọc ghi hoặc các bộ đếm hiệu năng trên một môi trường cụ thể.

Chọn mô hình dựa trên câu hỏi cần trả lời. Nếu ứng dụng bị giới hạn bởi đọc ghi đĩa, chỉ đếm phép cộng và phép so sánh sẽ bỏ qua phần chi phí quyết định.

## 6. Xây dựng hàm chi phí

Sau khi xác định tham số và mô hình, biểu diễn chi phí của thuật toán thành hàm theo kích thước đầu vào.

Ký hiệu thường dùng:

- \(T(n)\): thời gian hoặc số thao tác theo kích thước đầu vào \(n\).
- \(S(n)\): lượng bộ nhớ cần dùng theo kích thước đầu vào \(n\).
- \(T(n,m)\): chi phí phụ thuộc vào hai tham số.
- \(T(V,E)\): chi phí phụ thuộc vào số đỉnh và số cạnh của đồ thị.

Một hàm chi phí có thể gồm chi phí cố định và chi phí tăng theo dữ liệu. Chẳng hạn, nếu thuật toán thực hiện một lần khởi tạo, sau đó duyệt qua \(n\) phần tử, ta có thể thu được:

\[
T(n) = c_0 + c_1 n
\]

với \(c_0,c_1\) là các hằng số phụ thuộc vào mô hình đếm. Khi phân tích tiệm cận, biểu thức này tăng tuyến tính theo \(n\), nên có độ phức tạp thời gian \(\Theta(n)\).

### 6.1. Ví dụ: tìm giá trị lớn nhất trong dãy

Giả sử đầu vào là dãy số nguyên không rỗng \(A[0 \ldots n-1]\). Thuật toán đặt phần tử đầu tiên làm giá trị lớn nhất tạm thời, rồi duyệt các phần tử còn lại. Mỗi phần tử được so sánh với giá trị lớn nhất hiện tại; nếu lớn hơn, thuật toán cập nhật kết quả.

Mã giả:

~~~text
maxValue = A[0]

for i = 1 to n - 1:
    if A[i] > maxValue:
        maxValue = A[i]

return maxValue
~~~

Với mô hình RAM đơn giản:

- Đọc phần tử đầu tiên: 1 lần.
- Đọc các phần tử còn lại: \(n-1\) lần.
- So sánh: chính xác \(n-1\) lần.
- Cập nhật giá trị lớn nhất: từ 0 đến \(n-1\) lần, tùy dữ liệu.
- Bộ nhớ phụ: một biến lưu giá trị lớn nhất và một biến chỉ số vòng lặp, tức là lượng bộ nhớ hằng số.

Nếu lấy số lần so sánh làm đơn vị chi phí chính, ta có:

\[
C(n) = n-1.
\]

Do đó, thời gian là \(\Theta(n)\), còn bộ nhớ phụ là \(\Theta(1)\). Kết quả này không phụ thuộc vào thứ tự các phần tử đối với số lần so sánh, dù số lần cập nhật có thể thay đổi.

Ví dụ cho thấy cần nêu rõ đang đếm thao tác nào. Nếu chỉ đếm số lần cập nhật, ta sẽ không mô tả được toàn bộ công việc của thuật toán.

### 6.2. Ví dụ: duyệt đồ thị

Cho đồ thị biểu diễn bằng danh sách kề. Một lần duyệt BFS hoặc DFS có thể đánh dấu mỗi đỉnh đã thăm và xét các cạnh trong danh sách kề.

Nếu mỗi đỉnh được đưa vào hàng đợi hoặc ngăn xếp tối đa một số lần hằng số và mỗi cạnh được xét một số lần hằng số, tổng công việc tỷ lệ với:

\[
T(V,E) = \Theta(V+E).
\]

Đối với đồ thị thưa, \(E\) có thể gần tỷ lệ với \(V\), khi đó chi phí gần tuyến tính theo số đỉnh. Đối với đồ thị dày, \(E\) có thể tăng theo \(V^2\), và thành phần xét cạnh chi phối chi phí.

Ví dụ này giải thích vì sao dùng riêng \(V\) làm kích thước đầu vào có thể gây hiểu nhầm.

## 7. Chọn trường hợp phân tích

Với cùng một kích thước \(n\), chi phí có thể thay đổi theo nội dung cụ thể của đầu vào. Vì vậy, cần xác định đang mô tả trường hợp nào.

- **Trường hợp tốt nhất** là chi phí nhỏ nhất trong các đầu vào hợp lệ có cùng kích thước.
- **Trường hợp xấu nhất** là chi phí lớn nhất trong các đầu vào hợp lệ có cùng kích thước.
- **Trường hợp trung bình** là chi phí trung bình theo một phân phối đầu vào được xác định.
- **Chi phí kỳ vọng** thường dùng khi thuật toán có yếu tố ngẫu nhiên hoặc khi đầu vào được mô hình hóa bằng một phân phối xác suất.

Ví dụ, tìm kiếm tuyến tính trên một dãy có thể kết thúc ngay ở phần tử đầu tiên nếu phần tử cần tìm nằm tại vị trí đó. Nếu phần tử ở cuối hoặc không xuất hiện, thuật toán có thể phải kiểm tra toàn bộ dãy. Do đó, số phép so sánh tốt nhất là hằng số, còn số phép so sánh xấu nhất tỷ lệ với \(n\).

Không thể gọi một kết quả là “trung bình” nếu chưa nói rõ trung bình trên những đầu vào nào và theo phân phối nào. Giả định mọi vị trí xuất hiện có xác suất như nhau là một giả định mô hình, không phải sự thật tự động đúng với mọi ứng dụng.

Phân tích khấu hao cũng cần được phân biệt với trung bình theo xác suất. Phân tích khấu hao giới hạn chi phí trung bình trên một chuỗi thao tác trong mọi chuỗi hợp lệ, kể cả khi không gán xác suất cho đầu vào.

## 8. Dùng ràng buộc để đánh giá mô hình

Ràng buộc đầu vào giúp xác định thuật toán nào có thể đáp ứng yêu cầu. Sau khi có hàm chi phí, hãy thay quy mô dữ liệu lớn nhất mà đề bài cho phép để ước lượng lượng công việc.

Ví dụ, nếu \(n = 100\,000\):

- Một thuật toán có số thao tác tỷ lệ với \(n\) thực hiện lượng công việc tăng tuyến tính.
- Một thuật toán có số thao tác tỷ lệ với \(n^2\) có thể cần khoảng \(10^{10}\) đơn vị thao tác theo mô hình đếm tương ứng.
- Một thuật toán có số thao tác tỷ lệ với \(n \log_2 n\) có mức tăng nhỏ hơn nhiều so với \(n^2\) ở quy mô này.

Các con số trên giúp sàng lọc lựa chọn, nhưng không phải cam kết thời gian chạy. Thời gian thực tế còn phụ thuộc vào hằng số, ngôn ngữ, trình biên dịch, phần cứng, cách truy cập bộ nhớ và đặc điểm dữ liệu.

Với bộ nhớ, hãy chuyển số phần tử thành lượng lưu trữ ước tính. Nếu mỗi phần tử dùng \(w\) byte và cần lưu \(n\) phần tử, vùng dữ liệu đó cần khoảng \(nw\) byte, chưa kể cấu trúc phụ, phần đệm và chi phí quản lý bộ nhớ.

## 9. Kết hợp phân tích lý thuyết với đo thực nghiệm

Phân tích lý thuyết cho biết chi phí tăng như thế nào khi kích thước đầu vào thay đổi theo mô hình đã chọn. Đo thực nghiệm cho biết chương trình cụ thể hoạt động ra sao trên môi trường cụ thể.

Một phép đo có ý nghĩa cần kiểm soát hoặc ghi lại:

- Cấu hình phần cứng và hệ điều hành.
- Phiên bản ngôn ngữ, trình biên dịch hoặc môi trường chạy.
- Cách tạo dữ liệu và phân phối dữ liệu thử nghiệm.
- Kích thước đầu vào được dùng trong từng lần đo.
- Thời gian chạy, bộ nhớ sử dụng và tài nguyên liên quan.
- Số lần lặp và cách tổng hợp kết quả.

Nên đo ở nhiều kích thước đầu vào. Một thuật toán có thể chạy nhanh trên dữ liệu nhỏ do chi phí khởi tạo thấp, nhưng tăng chậm hơn khi dữ liệu lớn. Ngược lại, một thuật toán có độ phức tạp tiệm cận tốt hơn vẫn có thể chậm ở quy mô nhỏ vì hằng số lớn.

Khi kết quả đo khác với dự đoán, hãy kiểm tra lại cả mô hình lẫn cách đo: tham số đầu vào đã phản ánh đúng dữ liệu chưa, thao tác tốn kém có bị bỏ qua không, dữ liệu có nằm trong bộ nhớ đệm không, và chương trình có thực hiện thêm công việc ngoài thuật toán đang nghiên cứu không.

## 10. Những lỗi mô hình hóa thường gặp

1. **Chọn tham số quá sơ sài.** Chỉ dùng số đỉnh \(V\) cho bài toán đồ thị mà bỏ qua số cạnh \(E\) có thể che khuất phần lớn công việc.
2. **Nhầm giá trị với kích thước biểu diễn.** Một số nguyên có giá trị rất lớn có thể chỉ chiếm ít bit hơn nhiều so với giá trị của nó.
3. **Không nêu giả định về đầu vào.** Thuật toán xử lý dãy rỗng khác với thuật toán được phép giả định dãy luôn có phần tử.
4. **Đếm dòng lệnh thay cho thao tác.** Một dòng có thể chứa nhiều phép tính; hai lệnh nhìn giống nhau cũng có thể có chi phí rất khác trong mô hình phần cứng.
5. **Bỏ qua cấu trúc dữ liệu.** Truy cập cạnh trong ma trận kề và danh sách kề có đặc điểm chi phí khác nhau.
6. **Gọi trung bình mà không nêu phân phối.** Kết quả trung bình chỉ có ý nghĩa khi xác định tập đầu vào và cách gán trọng số xác suất.
7. **Đồng nhất mô hình lý thuyết với thời gian chạy.** Ký hiệu tiệm cận mô tả tốc độ tăng, không trực tiếp cho biết số mili giây trên một máy cụ thể.
8. **Chỉ đo một kích thước đầu vào.** Một điểm đo không đủ để đánh giá xu hướng tăng của chi phí.

## 11. Quy trình kiểm tra trước khi phân tích

Trước khi tính độ phức tạp, hãy tự trả lời các câu hỏi sau:

- [ ] Đầu vào và đầu ra đã được mô tả rõ ràng chưa?
- [ ] Các điều kiện hợp lệ, trường hợp biên và quy tắc chọn đáp án đã được nêu chưa?
- [ ] Tham số kích thước có phản ánh mọi thành phần ảnh hưởng đến công việc không?
- [ ] Đã phân biệt giá trị dữ liệu với độ dài biểu diễn khi cần chưa?
- [ ] Cấu trúc biểu diễn dữ liệu đã được xác định chưa?
- [ ] Mô hình tính toán và đơn vị chi phí đã được nêu chưa?
- [ ] Đang phân tích thời gian, bộ nhớ, I/O hay tài nguyên nào khác?
- [ ] Trường hợp tốt nhất, xấu nhất, trung bình hoặc kỳ vọng đã được xác định rõ chưa?
- [ ] Hàm chi phí có thể giải thích được bằng các thao tác của thuật toán không?
- [ ] Các ràng buộc đầu vào có phù hợp với kết luận và lựa chọn thuật toán không?

Khi các câu trả lời đã rõ, việc phân tích vòng lặp, hệ thức truy hồi, ký pháp tiệm cận, phân tích khấu hao hoặc xác suất sẽ có nền tảng vững chắc. Mỗi kết quả độ phức tạp khi đó đều gắn với một bài toán, một cách biểu diễn dữ liệu, một tập tham số và một mô hình chi phí cụ thể.

