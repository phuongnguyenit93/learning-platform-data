# Xác định kích thước đầu vào từ cách biểu diễn

Khi phân tích thuật toán, ký hiệu \(n\) thường được dùng để chỉ kích thước đầu vào. Tuy nhiên, \(n\) không phải lúc nào cũng là giá trị số xuất hiện trong dữ liệu, cũng không phải lúc nào cũng là số phần tử. Kích thước phải được xác định từ **cách đối tượng được biểu diễn và mã hóa**. Một số nguyên rất lớn có thể chỉ cần vài chục bit để lưu trữ; một danh sách có ít phần tử nhưng mỗi phần tử là số nguyên hàng triệu bit có thể tạo ra đầu vào rất lớn.

Việc chọn sai thước đo có thể làm sai lệch kết luận về hiệu quả thuật toán. Một vòng lặp chạy \(N\) lần có thể là tuyến tính theo giá trị \(N\), nhưng tăng theo hàm mũ theo số bit dùng để mã hóa \(N\) trong hệ nhị phân. Tương tự, một đồ thị có thể được lưu bằng ma trận kề hoặc danh sách kề, khiến kích thước dữ liệu và chi phí duyệt cạnh khác nhau. Vì vậy, trước khi viết \(O(n)\), \(O(n\log n)\) hay \(O(2^n)\), cần nói rõ \(n\) đo đại lượng nào.

## 1. Kích thước đầu vào là độ dài của biểu diễn

Một đối tượng toán học có thể có nhiều cách biểu diễn. Máy tính nhận và xử lý một chuỗi ký hiệu hữu hạn, chẳng hạn các bit, byte hoặc ký tự. Ta gọi chuỗi đó là **mã hóa** của đầu vào.

Nếu \(\operatorname{enc}(x)\) là mã hóa của đối tượng \(x\), kích thước theo bit có thể được định nghĩa là:

\[
L(x)=|\operatorname{enc}(x)|
\]

Trong đó \(|\cdot|\) là số bit của chuỗi mã hóa. Với văn bản, ta có thể đếm ký tự hoặc byte nếu quy ước mã hóa được nêu rõ. Với dữ liệu có cấu trúc, kích thước có thể được biểu diễn bằng một hoặc nhiều tham số như số phần tử, số đỉnh, số cạnh, số bit của mỗi giá trị hoặc tổng độ dài mã hóa.

Trong một số mô hình phân tích thuật toán, người ta dùng số phần tử \(n\) làm kích thước. Cách làm này hợp lý khi mỗi phần tử có kích thước cố định hoặc khi chi phí xử lý một phần tử được giả định là hằng số. Nếu các phần tử có độ dài thay đổi đáng kể, chỉ số lượng phần tử có thể không mô tả đủ khối lượng dữ liệu.

Ví dụ, hai mảng đều có 100 phần tử:

- Mảng thứ nhất chứa 100 số nguyên 32 bit.
- Mảng thứ hai chứa 100 số nguyên có độ dài từ vài bit đến hàng triệu bit.

Hai mảng có cùng số phần tử nhưng tổng số bit rất khác nhau. Nếu thuật toán chỉ so sánh các số máy 32 bit, mô hình RAM đơn giản có thể xem mỗi phép so sánh là \(O(1)\). Nếu thuật toán phải so sánh các số nguyên độ dài tùy ý, chi phí so sánh phụ thuộc vào số bit của chúng.

Một phân tích tốt cần ghi rõ thước đo đang dùng và điều kiện khiến thước đo đó phù hợp.

## 2. Giá trị số và số bit dùng để biểu diễn

Một trong những nhầm lẫn phổ biến là đồng nhất giá trị của một số nguyên với kích thước biểu diễn của nó.

### 2.1. Số nguyên trong hệ nhị phân

Một số nguyên dương \(N\) được biểu diễn trong hệ nhị phân bằng một chuỗi bit. Số bit cần để biểu diễn \(N\) là:

\[
b(N)=\lfloor \log_2 N \rfloor+1,\qquad N\geq 1
\]

Số 0 cần ít nhất một bit theo quy ước thông dụng. Dấu của số nguyên có thể cần thêm một bit hoặc được xử lý bằng một quy tắc mã hóa khác; phần bổ sung này không làm thay đổi bậc tăng tiệm cận.

Từ công thức trên, ta có:

\[
b(N)=\Theta(\log N)
\]

Điều đó có nghĩa là khi giá trị \(N\) tăng gấp đôi, số bit chỉ tăng thêm xấp xỉ một bit. Chẳng hạn, số 1.000.000 có giá trị một triệu nhưng chỉ cần 20 bit để biểu diễn ở dạng nhị phân không dấu.

Vì vậy, nếu một thuật toán thực hiện \(N\) bước, chi phí \(O(N)\) là tuyến tính theo giá trị \(N\). Khi đầu vào là biểu diễn nhị phân của \(N\), ta có \(N\) tăng theo cấp số mũ của độ dài bit \(b\), nên chi phí đó có thể là \(O(2^b)\).

### 2.2. Biểu diễn unary và binary

Một số nguyên dương có thể được mã hóa bằng hai cách khác nhau:

- **Unary:** biểu diễn \(N\) bằng \(N\) ký hiệu, chẳng hạn \(N=5\) được viết thành chuỗi gồm năm ký hiệu 1.
- **Binary:** biểu diễn \(N\) bằng các bit, chẳng hạn \(N=5\) được viết thành chuỗi 101.

| Giá trị \(N\) | Độ dài unary | Độ dài binary |
|---:|---:|---:|
| 5 | 5 ký hiệu | 3 bit |
| 16 | 16 ký hiệu | 5 bit |
| 1.000 | 1.000 ký hiệu | 10 bit |
| 1.000.000 | 1.000.000 ký hiệu | 20 bit |

Bảng cho thấy cùng một giá trị có thể có độ dài biểu diễn khác nhau rất lớn. Thuật toán chạy \(O(N)\) là đa thức theo độ dài unary, vì độ dài mã hóa tỷ lệ với \(N\). Với đầu vào binary, \(N\) có thể xấp xỉ \(2^b\), nên \(O(N)\) là hàm mũ theo độ dài bit.

### 2.3. Độ phức tạp giả đa thức

Một thuật toán có thời gian đa thức theo giá trị số của tham số nhưng không đa thức theo độ dài mã hóa nhị phân của tham số thường được gọi là có **độ phức tạp giả đa thức** (*pseudo-polynomial time*).

Ví dụ, một thuật toán quy hoạch động cho bài toán ba lô có thể chạy trong \(O(nW)\), với \(n\) là số vật và \(W\) là sức chứa nguyên. Nếu \(W\) được mã hóa bằng \(b=\Theta(\log W)\) bit, thì thời gian phụ thuộc vào giá trị \(W\), có thể tăng theo cấp số mũ của \(b\). Vì vậy, \(O(nW)\) là đa thức theo \(n\) và \(W\), nhưng chưa chắc là đa thức theo tổng độ dài bit của đầu vào.

Điều này rất quan trọng khi đánh giá độ khó của bài toán. Chỉ nhìn thấy công thức có dạng đa thức theo một con số chưa đủ để kết luận thuật toán chạy trong thời gian đa thức theo kích thước đầu vào thực sự.

## 3. Xác định kích thước theo từng kiểu dữ liệu

Mỗi kiểu dữ liệu có cách mô tả kích thước phù hợp. Cần phân biệt số lượng thành phần với độ dài biểu diễn của từng thành phần.

### 3.1. Chuỗi ký tự

Với chuỗi có \(m\) ký tự thuộc một bảng chữ cái cố định, có thể dùng \(m\) làm kích thước nếu mỗi ký tự được mã hóa bằng số bit cố định hoặc bị chặn bởi một hằng số.

Nếu mã hóa có độ dài biến đổi, số ký tự và số byte có thể khác nhau. Ví dụ, một ký tự Unicode trong UTF-8 có thể dùng số byte khác nhau tùy mã điểm. Khi thuật toán xử lý byte, cần quan tâm đến số byte; khi thuật toán xử lý ký tự theo ngữ nghĩa Unicode, cần phân biệt số ký tự với số byte và tính chi phí giải mã nếu có.

Với hai chuỗi có độ dài lần lượt \(m\) và \(n\), nhiều thuật toán so sánh, ghép hoặc tìm mẫu có chi phí phụ thuộc vào cả hai tham số. Không nên gộp chúng thành một \(n\) duy nhất nếu điều đó làm mất thông tin về kích thước tương đối.

### 3.2. Mảng và danh sách

Với mảng có \(n\) phần tử, nếu mỗi phần tử có độ dài cố định \(w\) bit, kích thước dữ liệu là:

\[
L=\Theta(nw)
\]

Nếu \(w\) là hằng số, ta thường viết \(L=\Theta(n)\). Nếu mỗi phần tử \(a_i\) có độ dài thay đổi \(b_i\), tổng độ dài biểu diễn gần với:

\[
L=\Theta\left(n+\sum_{i=1}^{n}b_i\right)
\]

Số hạng \(n\) đại diện cho thông tin phân cách hoặc cấu trúc lưu trữ cần thiết; chi tiết chính xác phụ thuộc định dạng mã hóa.

Với danh sách liên kết, ngoài nội dung phần tử còn có các con trỏ hoặc tham chiếu liên kết nút. Trong mô hình máy tính cố định, mỗi con trỏ có độ rộng bị chặn nên phần chi phí này thường tỷ lệ với số nút. Nếu phân tích trên một mô hình khác hoặc mã hóa để truyền qua mạng, cần tính phần thông tin liên kết theo định dạng thực tế.

### 3.3. Ma trận

Một ma trận có \(r\) hàng và \(c\) cột chứa \(rc\) ô. Nếu mỗi ô có độ dài cố định \(w\) bit, kích thước dữ liệu là:

\[
L=\Theta(rcw)
\]

Khi \(w\) là hằng số, kích thước thường được viết là \(\Theta(rc)\). Với ma trận vuông \(n\times n\), số ô là \(n^2\), do đó chỉ riêng dữ liệu ma trận đã có kích thước \(\Theta(n^2)\) trong mô hình ô cố định.

Nếu ma trận thưa, phần lớn ô bằng 0, lưu toàn bộ ma trận có thể lãng phí. Một biểu diễn thưa chỉ lưu các ô khác 0 cùng tọa độ của chúng; khi đó kích thước phụ thuộc số ô khác 0 và độ dài tọa độ. Hai cách biểu diễn cùng một ma trận có thể có kích thước rất khác nhau.

### 3.4. Đồ thị

Đồ thị thường được mô tả bằng hai tham số:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Khi phân tích thuật toán đồ thị, viết \(O(V+E)\) thường hữu ích hơn việc gộp mọi thứ vào một \(n\), vì số cạnh có thể biến đổi độc lập với số đỉnh.

Cách biểu diễn đồ thị ảnh hưởng trực tiếp đến kích thước đầu vào:

**Ma trận kề.** Với đồ thị có \(V\) đỉnh, ma trận kề có \(V^2\) ô. Với đồ thị vô hướng, ma trận có tính đối xứng nhưng cách lưu trữ trực tiếp vẫn thường cần không gian \(\Theta(V^2)\). Nếu mỗi ô là một bit biểu thị có cạnh hay không, số bit chính tỷ lệ với \(V^2\).

**Danh sách kề.** Mỗi đỉnh lưu danh sách các đỉnh kề. Cấu trúc có số mục tỷ lệ với \(V+E\) đối với đồ thị vô hướng nếu mỗi cạnh được lưu ở hai đầu mút, bỏ qua hệ số hằng. Trong biểu diễn bit thực tế, mỗi mã định danh đỉnh có thể cần \(\Theta(\log V)\) bit; do đó tổng độ dài còn phụ thuộc cách mã hóa chỉ số và các dấu phân cách.

**Danh sách cạnh.** Lưu từng cặp đỉnh tạo thành một cạnh. Số bản ghi tỷ lệ với \(E\), cộng thông tin về \(V\) và định dạng. Mỗi đầu mút cần được mã hóa, thường bằng một chỉ số có độ dài phụ thuộc \(V\).

Với đồ thị thưa, danh sách kề hoặc danh sách cạnh thường tiết kiệm hơn ma trận kề. Với đồ thị dày, chênh lệch không gian có thể nhỏ hơn. Khi phân tích BFS hoặc DFS, \(O(V+E)\) thường gắn với biểu diễn danh sách kề; nếu dùng ma trận kề và quét toàn bộ hàng để tìm láng giềng, thời gian có thể là \(O(V^2)\).

## 4. Dùng nhiều tham số để mô tả đầu vào

Một tham số duy nhất đôi khi không đủ. Cách mô hình hóa tốt là chọn các tham số thể hiện những thành phần có ảnh hưởng độc lập đến chi phí.

| Loại đầu vào | Tham số thường dùng | Ý nghĩa |
|---|---|---|
| Mảng số nguyên | \(n,b\) hoặc \(n,L\) | Số phần tử, số bit mỗi phần tử hoặc tổng độ dài bit |
| Hai chuỗi | \(m,n\) | Độ dài của từng chuỗi |
| Ma trận | \(r,c\) | Số hàng và số cột |
| Đồ thị | \(V,E\) | Số đỉnh và số cạnh |
| Cây | \(V\), chiều cao \(h\) | Số nút và chiều cao cây |
| Số nguyên lớn | \(b\) | Số bit dùng để biểu diễn giá trị |
| Tập các số lớn | \(n,b_{\max}\) hoặc \(L\) | Số phần tử, độ dài lớn nhất hoặc tổng độ dài biểu diễn |

Khi dùng nhiều tham số, biểu thức chi phí có thể là \(O(V+E)\), \(O(mn)\), \(O(n b)\) hoặc một hàm của nhiều đại lượng. Không nên tự thay \(E\) bằng \(V^2\) trừ khi đang xét đồ thị dày hoặc có giả định cụ thể về quan hệ giữa hai tham số.

Cũng cần phân biệt **kích thước cấu trúc** và **kích thước mã hóa**. Trong mô hình thuật toán đồ thị, ta thường đếm \(V\) và \(E\). Trong mô hình bit, nếu nhãn đỉnh là các số nguyên lớn hoặc cạnh mang trọng số có độ dài tùy ý, tổng số bit còn bao gồm phần biểu diễn nhãn và trọng số.

## 5. Cách biểu diễn làm thay đổi chi phí xử lý

Cùng một đối tượng có thể có nhiều cách biểu diễn. Cách biểu diễn ảnh hưởng đến lượng dữ liệu phải đọc, cấu trúc truy cập và thao tác mà thuật toán thực hiện.

Xét một đồ thị có \(V\) đỉnh và \(E\) cạnh:

- Với ma trận kề, kiểm tra hai đỉnh có kề nhau hay không có thể thực hiện trong \(O(1)\), nhưng duyệt tất cả láng giềng của một đỉnh thường phải quét \(V\) ô.
- Với danh sách kề, duyệt láng giềng chỉ đi qua các cạnh được lưu ở đỉnh đó, nhưng kiểm tra một cặp đỉnh có kề nhau hay không có thể cần tìm trong danh sách.
- Chuyển từ danh sách cạnh sang ma trận kề cần khởi tạo và điền ma trận, có chi phí liên quan đến \(V^2+E\).

Vì thế, khi so sánh hai thuật toán, phải xét chúng đang nhận đầu vào ở dạng nào. Nếu một thuật toán cần chuyển đổi biểu diễn trước khi chạy, chi phí chuyển đổi cũng thuộc tổng chi phí của giải pháp, trừ khi dữ liệu đã có sẵn ở dạng cần thiết và việc chuẩn bị nằm ngoài phạm vi đo đã công bố.

Một ví dụ khác là số nguyên lớn. Nếu số được lưu dưới dạng chuỗi thập phân, thuật toán có thể cần chuyển chuỗi thành dạng nhị phân hoặc cấu trúc số nguyên trước khi tính toán. Chi phí phân tích cần tính đến bước chuyển đổi nếu đó là một phần của quy trình xử lý đầu vào.

## 6. Kích thước bit và chi phí phép toán số học

Trong mô hình RAM đơn giản, phép cộng hoặc nhân hai số thường được giả định có chi phí \(O(1)\). Giả định này phù hợp với số nguyên máy có độ rộng cố định. Với số nguyên độ dài tùy ý, chi phí phụ thuộc số bit.

Gọi \(b\) là số bit của mỗi toán hạng:

- So sánh hai số có thể cần xem đến \(O(b)\) bit trong trường hợp xấu nhất.
- Cộng hai số có độ dài \(b\) bit cần xử lý các bit và nhớ, nên có chi phí \(O(b)\).
- Nhân theo thuật toán phổ thông cần khoảng \(O(b^2)\) phép toán bit.
- Các thuật toán nhân nhanh có thể giảm chi phí tiệm cận, nhưng vẫn phụ thuộc độ dài bit.

Nếu một thuật toán thực hiện \(n\) phép cộng trên các số có tối đa \(b\) bit, chi phí bit có thể là \(O(nb)\), trong khi mô hình RAM coi mỗi phép cộng là \(O(1)\) sẽ ghi nhận \(O(n)\). Cả hai biểu thức có thể đúng trong mô hình tương ứng; chúng trả lời hai câu hỏi khác nhau.

Đây là lý do cần nêu rõ đang phân tích theo số phép toán trên số máy hay theo số thao tác bit. Với bài toán số học trên số lớn, độ dài bit thường là tham số thiết yếu.

## 7. Chi phí đọc đầu vào và tạo đầu ra

Một thuật toán không thể xử lý thông tin mà nó chưa đọc. Nếu đầu vào là một chuỗi \(L\) bit và kết quả phụ thuộc vào mọi bit, trong trường hợp tổng quát thuật toán phải xem xét lượng thông tin tỷ lệ với \(L\). Điều này tạo ra cận dưới \(\Omega(L)\) cho những bài toán cần đọc toàn bộ đầu vào trong mô hình thích hợp.

Ví dụ, tính chẵn lẻ của một chuỗi bit phụ thuộc vào mọi bit: nếu thuật toán bỏ qua một vị trí, có thể thay đổi riêng bit đó để đảo kết quả mà thuật toán không nhận ra sự khác biệt. Do đó, trong mô hình truy cập tuần tự hoặc truy vấn bit, cần đọc đủ các vị trí liên quan.

Đầu ra cũng có thể lớn. Nếu thuật toán phải in tất cả các hoán vị của \(n\) phần tử, số kết quả là \(n!\). Chỉ riêng việc xuất các kết quả đã cần thời gian ít nhất tỷ lệ với độ dài đầu ra. Khi phân tích thuật toán sinh kết quả, nên phân biệt thời gian tính toán với thời gian bắt buộc để ghi đầu ra.

Một thuật toán có thời gian \(O(n)\) theo số phần tử nhưng đầu ra có kích thước lớn hơn nhiều có thể không khả thi nếu không tính chi phí xuất dữ liệu. Cần xác định rõ đầu ra được lưu, in, truyền hay chỉ đếm.

## 8. Ví dụ xác định kích thước đầu vào

### 8.1. Đếm từ 1 đến một số nguyên được mã hóa nhị phân

Đầu vào là số nguyên dương \(N\), được mã hóa bằng \(b=\lfloor\log_2 N\rfloor+1\) bit. Thuật toán thực hiện một phép lặp cho mỗi giá trị từ 1 đến \(N\).

Số vòng lặp là \(N\), nên thời gian theo giá trị là \(O(N)\). Vì \(N\) có thể xấp xỉ \(2^b\), thời gian theo độ dài bit có thể là \(O(2^b)\). Nếu chỉ nhìn vào biểu thức \(O(N)\) mà quên cách mã hóa nhị phân, ta có thể đánh giá sai khả năng mở rộng của thuật toán.

### 8.2. Duyệt đồ thị bằng BFS

Với đồ thị được lưu bằng danh sách kề, BFS đưa mỗi đỉnh vào hàng đợi tối đa một lần và xét các mục trong danh sách kề. Thời gian là:

\[
O(V+E)
\]

Nếu đồ thị được lưu bằng ma trận kề, khi xử lý một đỉnh, thuật toán phải quét một hàng gồm \(V\) ô để tìm láng giềng. Lặp lại cho \(V\) đỉnh dẫn đến thời gian \(O(V^2)\). Khác biệt xuất phát từ cấu trúc biểu diễn và cách thuật toán truy cập dữ liệu.

### 8.3. Sắp xếp số nguyên có độ dài cố định

Giả sử có \(n\) số nguyên, mỗi số dùng \(b\) bit. Các thuật toán như mergesort bảo đảm \(O(n\log n)\) phép so sánh trong trường hợp xấu nhất. Nếu so sánh hai số có chi phí \(O(b)\), tổng chi phí bit tương ứng có thể là:

\[
O(nb\log n)
\]

Nếu \(b\) là hằng số, biểu thức rút gọn thành \(O(n\log n)\). Nếu độ dài số tăng cùng quy mô đầu vào, bỏ qua \(b\) có thể đánh giá thấp chi phí.

## 9. Quy trình xác định kích thước đầu vào

Trước khi phân tích độ phức tạp, hãy thực hiện các bước sau:

1. **Xác định đối tượng đầu vào.** Đó là số nguyên, chuỗi, mảng, ma trận, đồ thị, cây, tập hợp hay cấu trúc kết hợp?
2. **Mô tả cách mã hóa.** Dữ liệu dùng bit cố định, số nguyên nhị phân, văn bản, ma trận kề, danh sách kề hay một định dạng khác?
3. **Đếm thành phần và độ dài biểu diễn.** Ghi số phần tử, số đỉnh/cạnh, số byte hoặc tổng số bit cần thiết.
4. **Chọn tham số kích thước.** Dùng \(n\), \(V,E\), \(m,n\), \(b\), \(L\) hoặc nhiều tham số khi cần.
5. **Nêu mô hình chi phí.** Phép toán trên số máy có được tính \(O(1)\) không? Có cần tính chi phí bit, I/O, truy cập bộ nhớ hoặc chuyển đổi biểu diễn không?
6. **Đếm thao tác theo các tham số đã chọn.** Chỉ sau khi định nghĩa tham số mới viết cận thời gian và bộ nhớ.
7. **Kiểm tra cách diễn giải.** Xác nhận kết luận là đa thức theo độ dài mã hóa hay chỉ theo giá trị số, số phần tử hoặc một tham số cấu trúc.

Khi trình bày kết quả, hãy viết rõ một câu như: “Gọi \(b\) là số bit của số nguyên \(N\); thuật toán thực hiện \(O(N)\) vòng lặp, tương ứng có thể là thời gian mũ theo \(b\) khi \(N\) được mã hóa nhị phân.” Câu này cho biết cả đại lượng được đếm lẫn ý nghĩa của kết quả.

## 10. Những nhầm lẫn thường gặp

- **Dùng giá trị số làm kích thước mã hóa.** Số nguyên \(N\) có độ dài nhị phân \(\Theta(\log N)\), không phải \(\Theta(N)\).
- **Mặc định mỗi phần tử có kích thước cố định.** Điều này chỉ phù hợp khi định dạng hoặc mô hình cho phép giả định như vậy.
- **Chỉ đếm số đỉnh mà bỏ qua số cạnh.** Với đồ thị, \(V\) và \(E\) có thể ảnh hưởng độc lập đến chi phí.
- **Coi mọi biểu diễn của cùng một cấu trúc có chi phí như nhau.** Ma trận kề, danh sách kề và danh sách cạnh có kích thước và thao tác truy cập khác nhau.
- **Dùng mô hình RAM cho số nguyên tùy ý mà không nêu giới hạn.** Phép toán trên số lớn có chi phí phụ thuộc độ dài bit.
- **Bỏ qua chi phí chuyển đổi và đọc dữ liệu.** Chuyển định dạng, giải mã hoặc tải dữ liệu có thể là phần đáng kể của tổng thời gian.
- **Kết luận thuật toán đa thức chỉ từ một tham số giá trị.** Cần so sánh với tổng độ dài mã hóa của đầu vào.

## 11. Bài tập tự luyện

1. Một số nguyên dương \(N\) được mã hóa bằng hệ nhị phân. Hãy biểu diễn số bit cần thiết theo \(N\), rồi giải thích vì sao thuật toán chạy \(O(N)\) có thể là hàm mũ theo kích thước đầu vào.
2. Một đồ thị có \(V\) đỉnh và \(E\) cạnh được lưu bằng ma trận kề. Hãy xác định kích thước ma trận và so sánh với danh sách kề khi đồ thị thưa.
3. Một mảng chứa \(n\) số nguyên, mỗi số có tối đa \(b\) bit. Hãy ước lượng tổng số bit đầu vào và chi phí bit của \(n\) phép cộng.
4. Một chuỗi Unicode có \(m\) ký tự. Vì sao số ký tự có thể khác số byte? Khi thuật toán duyệt byte, cần chọn tham số nào?
5. Một thuật toán quy hoạch động chạy \(O(nW)\), trong đó \(W\) là một số nguyên được mã hóa nhị phân. Hãy giải thích khi nào đây là thời gian giả đa thức.
6. Hai chương trình xử lý cùng một đồ thị, một chương trình dùng ma trận kề và chương trình kia dùng danh sách kề. Hãy nêu những chi phí cần tính khi so sánh công bằng.

Xác định đúng kích thước đầu vào là bước đầu tiên của mọi phân tích hiệu quả. Khi gắn tham số với cách biểu diễn thực tế, ta mới có thể diễn giải chính xác cận tiệm cận, phân biệt thời gian đa thức với giả đa thức, và nhận ra chi phí do số lượng phần tử, độ dài bit, cấu trúc dữ liệu hoặc I/O gây ra.
