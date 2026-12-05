# Đồ thị theo số đỉnh, số cạnh và độ dài trọng số

Khi phân tích một thuật toán trên đồ thị, chỉ dùng một biến \(n\) để biểu diễn kích thước đầu vào thường không đủ. Một đồ thị có thể có rất nhiều đỉnh nhưng ít cạnh, hoặc có số cạnh gần đạt cực đại. Nếu đồ thị có trọng số, độ dài mã hóa của trọng số còn ảnh hưởng đến lượng dữ liệu cần đọc và chi phí của phép tính trên trọng số.

Vì vậy, ta thường mô tả quy mô đồ thị bằng ít nhất ba đại lượng:

- \(V\): số đỉnh (vertices).
- \(E\): số cạnh (edges).
- \(B\): số bit cần để biểu diễn một trọng số, thường lấy giá trị lớn nhất trên các trọng số đầu vào.

Môn **Computer Science Algorithm Analysis** nghiên cứu tính đúng đắn, thời gian và bộ nhớ của thuật toán theo quy mô đầu vào. Với đồ thị, việc tách \(V\), \(E\) và độ dài trọng số giúp ta chọn mô hình phù hợp, so sánh đồ thị thưa với đồ thị dày, và tránh đánh giá thấp chi phí khi số học trên các số lớn.

Bài học này trình bày cách xác định kích thước đồ thị, cách biểu diễn đồ thị ảnh hưởng đến chi phí, cách tính độ dài mã hóa của trọng số và cách đọc các biểu thức độ phức tạp có nhiều tham số.

## 1. Vì sao kích thước đồ thị cần nhiều tham số?

Một đồ thị được mô tả bởi tập đỉnh và tập cạnh:

\[
G=(V_G,E_G).
\]

Trong bài học, để gọn ký hiệu, ta dùng \(V=|V_G|\) và \(E=|E_G|\) lần lượt chỉ số đỉnh và số cạnh.

Hai đồ thị có cùng số đỉnh vẫn có thể có cấu trúc rất khác nhau. Ví dụ, với \(V=1000\):

- Một đồ thị có khoảng \(1000\) cạnh là đồ thị thưa.
- Một đồ thị có hàng trăm nghìn cạnh có thể là đồ thị dày.
- Một đồ thị có trọng số nhỏ từ \(0\) đến \(10\) có thể được xử lý khác một đồ thị có trọng số nguyên hàng trăm chữ số.

Do đó, một biểu thức như \(O(V^2)\) hoặc \(O(V+E)\) chứa nhiều thông tin hơn một biểu thức chỉ viết \(O(n)\).

### 1.1. Số đỉnh và số cạnh

Với đồ thị đơn vô hướng không có khuyên, mỗi cặp đỉnh khác nhau có thể tạo nhiều nhất một cạnh. Vì vậy:

\[
0\leq E\leq \frac{V(V-1)}{2}.
\]

Với đồ thị đơn có hướng không có khuyên:

\[
0\leq E\leq V(V-1).
\]

Nếu cho phép khuyên hoặc cạnh song song, giới hạn này thay đổi và cần nêu rõ quy ước của bài toán.

Một đồ thị được gọi là:

- **Thưa** nếu số cạnh tăng gần tuyến tính theo số đỉnh, chẳng hạn \(E=O(V)\).
- **Dày** nếu số cạnh tăng gần bậc hai, chẳng hạn \(E=\Theta(V^2)\).

Đây là cách mô tả tương đối. Một đồ thị có \(E=O(V)\) vẫn có thể có nhiều đỉnh cô lập; điều quan trọng là quan hệ tăng trưởng giữa \(E\) và \(V\).

### 1.2. Đồ thị có trọng số

Trong đồ thị có trọng số, mỗi cạnh \(e\) có thêm một giá trị \(w(e)\), chẳng hạn khoảng cách, chi phí, thời gian hoặc dung lượng.

Ta cần biết:

- Trọng số có thể âm hay không?
- Trọng số là số nguyên, số thực hay số hữu tỉ?
- Có giới hạn trên hoặc dưới cho trị tuyệt đối của trọng số không?
- Trọng số được mã hóa bằng bao nhiêu bit?
- Thuật toán có thực hiện cộng, trừ, so sánh hoặc nhân các trọng số không?

Các điều kiện này ảnh hưởng đến tính đúng đắn của thuật toán và chi phí tính toán. Ví dụ, Dijkstra yêu cầu trọng số cạnh không âm; Bellman–Ford có thể xử lý cạnh âm nhưng cần phát hiện chu trình âm có thể đi tới từ nguồn.

## 2. Biểu diễn đồ thị và chi phí lưu trữ

Cùng một đồ thị có thể được lưu bằng ma trận kề, danh sách kề hoặc danh sách cạnh. Cách biểu diễn quyết định bộ nhớ cần dùng và chi phí duyệt các cạnh.

### 2.1. Ma trận kề

Với \(V\) đỉnh, ma trận kề có \(V\times V\) ô. Ô tại hàng \(u\), cột \(v\) biểu thị có cạnh từ \(u\) đến \(v\) hay không. Với đồ thị có trọng số, ô có thể lưu trọng số thay vì giá trị đúng/sai.

~~~text
Ví dụ đồ thị vô hướng:

      1 ----- 2
      |       |
      |       |
      3 ----- 4

Ma trận kề:

      1  2  3  4
   1  0  1  1  0
   2  1  0  0  1
   3  1  0  0  1
   4  0  1  1  0
~~~

Ma trận kề có các đặc điểm:

- Bộ nhớ \(O(V^2)\), bất kể đồ thị có ít hay nhiều cạnh.
- Kiểm tra có cạnh giữa hai đỉnh cụ thể trong \(O(1)\).
- Liệt kê toàn bộ hàng xóm của một đỉnh cần \(O(V)\).
- Duyệt toàn bộ đồ thị bằng cách quét ma trận thường cần \(O(V^2)\).

Nếu lưu trọng số nguyên có tối đa \(B\) bit trong mỗi ô, ma trận có thể cần đến \(O(V^2B)\) bit, chưa tính phần đánh dấu ô không có cạnh. Cận \(O(V^2)\) ở trên đếm số ô hoặc số từ lưu trữ khi mỗi ô có kích thước cố định.

Ma trận phù hợp khi đồ thị dày hoặc khi thuật toán thường xuyên hỏi trực tiếp liệu hai đỉnh có nối với nhau hay không.

### 2.2. Danh sách kề

Danh sách kề lưu các hàng xóm của từng đỉnh. Với đồ thị vô hướng, mỗi cạnh thường xuất hiện trong danh sách của cả hai đầu mút. Với đồ thị có hướng, cạnh \(u\to v\) thường chỉ xuất hiện trong danh sách đi ra của \(u\).

~~~text
1: 2, 3
2: 1, 4
3: 1, 4
4: 2, 3
~~~

Danh sách kề có các đặc điểm:

- Bộ nhớ \(O(V+E)\) với cách lưu thông dụng.
- Duyệt hàng xóm của đỉnh \(u\) tốn \(O(\deg(u))\).
- Duyệt tất cả các cạnh bằng cách đi qua danh sách kề tốn \(O(V+E)\).
- Kiểm tra có một cạnh cụ thể hay không có thể cần tìm trong danh sách của một đỉnh, nên không mặc nhiên là \(O(1)\).

Với đồ thị vô hướng, tổng bậc của các đỉnh bằng \(2E\):

\[
\sum_{v\in V_G}\deg(v)=2E.
\]

Với đồ thị có hướng, tổng bậc ra bằng \(E\), và tổng bậc vào cũng bằng \(E\). Đây là lý do duyệt tất cả danh sách kề chỉ cần thời gian tuyến tính theo \(V+E\).

### 2.3. Danh sách cạnh

Danh sách cạnh lưu từng cạnh dưới dạng cặp đầu mút \((u,v)\), hoặc bộ ba \((u,v,w)\) nếu có trọng số.

~~~text
u  v  weight
1  2   12
1  3    7
2  4    5
3  4    9
~~~

Danh sách cạnh thường cần \(O(V+E)\) bộ nhớ nếu lưu cả thông tin về số đỉnh và các cạnh. Nó thuận tiện cho thuật toán cần quét hoặc sắp xếp cạnh, chẳng hạn Kruskal. Tuy nhiên, để lấy nhanh toàn bộ hàng xóm của một đỉnh, có thể phải quét danh sách cạnh hoặc xây dựng thêm cấu trúc chỉ mục.

### 2.4. So sánh các cách biểu diễn

| Biểu diễn | Bộ nhớ điển hình | Kiểm tra cạnh \(u\to v\) | Duyệt hàng xóm của \(u\) | Phù hợp |
|---|---:|---:|---:|---|
| Ma trận kề | \(O(V^2)\) | \(O(1)\) | \(O(V)\) | Đồ thị dày, cần kiểm tra cạnh thường xuyên |
| Danh sách kề | \(O(V+E)\) | Tối đa \(O(\deg(u))\) nếu tìm tuần tự | \(O(\deg(u))\) | Đồ thị thưa, BFS, DFS |
| Danh sách cạnh | \(O(V+E)\) | \(O(E)\) nếu quét tuần tự | Có thể \(O(E)\) nếu chưa lập chỉ mục | Sắp xếp hoặc xử lý từng cạnh |

Các mức trên là mức điển hình cho cấu trúc lưu trữ cơ bản. Có thể kết hợp thêm bảng băm hoặc cấu trúc chỉ mục để cải thiện một thao tác, nhưng khi đó cần tính cả bộ nhớ và chi phí duy trì cấu trúc bổ sung.

## 3. Đọc các biểu thức \(O(V+E)\) và \(O(V^2)\)

Xét BFS hoặc DFS trên đồ thị được lưu bằng danh sách kề. Thuật toán đánh dấu mỗi đỉnh đã thăm và duyệt các cạnh đi ra từ đỉnh đó. Mỗi đỉnh được đưa vào hàng đợi hoặc ngăn xếp tối đa một số lần hằng số; mỗi cạnh trong danh sách kề được xét một số lần hằng số.

Do đó, thời gian là:

\[
O(V+E).
\]

Bộ nhớ phụ có thể là \(O(V)\) cho mảng đánh dấu và hàng đợi/ngăn xếp, chưa tính bộ nhớ lưu đồ thị. Nếu tính cả biểu diễn danh sách kề, tổng bộ nhớ là \(O(V+E)\).

Nếu dùng ma trận kề, để tìm các hàng xóm của một đỉnh, thuật toán phải quét cả một hàng gồm \(V\) ô. Quét cho tất cả \(V\) đỉnh dẫn đến:

\[
O(V^2)
\]

thời gian, ngay cả khi đồ thị rất thưa.

### Ví dụ với đồ thị thưa và dày

Giả sử \(V=10\,000\).

- Nếu \(E\) xấp xỉ \(20\,000\), thì \(V+E\) cùng bậc \(V\). Danh sách kề cho phép BFS/DFS xử lý khoảng tuyến tính theo kích thước đồ thị.
- Nếu \(E\) xấp xỉ \(V^2/4\), thì \(V+E=\Theta(V^2)\). Lợi thế về bậc tăng trưởng của danh sách kề so với ma trận không còn rõ, và ma trận có thể thuận tiện cho truy cập cạnh trực tiếp.

Không nên thay \(E\) bằng \(V^2\) trong mọi bài toán. Hãy giữ biểu thức theo cả hai tham số cho đến khi đề bài cho biết đồ thị thưa, dày hoặc có một quan hệ cụ thể giữa \(V\) và \(E\).

## 4. Độ dài mã hóa của trọng số

Số cạnh cho biết có bao nhiêu trọng số, nhưng chưa cho biết mỗi trọng số chiếm bao nhiêu bit. Hai đồ thị có cùng \(V\) và \(E\) vẫn có thể có kích thước tệp đầu vào rất khác nhau nếu trọng số có độ dài mã hóa khác nhau.

### 4.1. Số bit của một trọng số nguyên

Với trọng số nguyên \(w\), độ dài biểu diễn nhị phân phụ thuộc vào trị tuyệt đối của nó. Một cách mô tả gần đúng là:

\[
b(w)=\Theta\bigl(1+\log_2(|w|+1)\bigr),
\]

trong đó phần hằng số bao gồm dấu và quy ước mã hóa.

Nếu mọi trọng số có trị tuyệt đối không vượt quá \(W\), ta có thể đặt:

\[
B=\Theta\bigl(1+\log_2(W+1)\bigr).
\]

Khi đó, mỗi trọng số cần \(O(B)\) bit theo một biểu diễn nhị phân thông dụng.

Ví dụ:

- Trọng số trong khoảng \(0\) đến \(255\) cần tối đa 8 bit để biểu diễn phần giá trị không dấu.
- Trọng số có trị tuyệt đối cỡ \(10^{12}\) cần khoảng 40 bit cho phần độ lớn.
- Trọng số có trị tuyệt đối cỡ \(2^{100}\) cần khoảng 101 bit cho phần độ lớn.

Điểm cần nhớ là giá trị số có thể rất lớn dù số bit biểu diễn nó chỉ tăng theo logarit của giá trị đó.

### 4.2. Kích thước đầu vào của danh sách cạnh có trọng số

Giả sử đỉnh được đánh số từ \(1\) đến \(V\), cạnh được lưu bằng hai mã đỉnh và một trọng số nguyên. Mỗi mã đỉnh cần \(O(\log V)\) bit. Nếu trọng số cạnh \(e\) cần \(b_e\) bit, tổng số bit của danh sách cạnh có dạng:

\[
L=O\left(\log V+\log E+
E\log V+\sum_{e\in E_G} b_e\right).
\]

Các hạng \(\log V\) và \(\log E\) biểu diễn phần thông tin kích thước đồ thị; mỗi cạnh cần mã hóa hai đầu mút, còn trọng số có độ dài riêng. Các dấu phân cách và thông tin định dạng có thể thêm một lượng chi phí phụ cùng bậc với số trường được lưu.

Nếu tất cả trọng số cần không quá \(B\) bit, ta có cận đơn giản:

\[
L=O\bigl(\log V+\log E+E(\log V+B)\bigr).
\]

Nếu nhãn đỉnh là chuỗi tùy ý thay vì số nguyên từ \(1\) đến \(V\), phải cộng thêm tổng độ dài mã hóa của các nhãn. Không thể giả định mọi nhãn chỉ tốn \(O(\log V)\) bit nếu định dạng đầu vào không bảo đảm điều đó.

### 4.3. Độ dài trọng số khác với giá trị trọng số

Giả sử một thuật toán có thời gian \(O(EW)\), trong đó \(W\) là giá trị trọng số lớn nhất. Nếu trọng số được mã hóa nhị phân bằng \(B\) bit, \(W\) có thể cỡ \(2^B\). Khi đó, thời gian đa thức theo \(W\) có thể là thời gian mũ theo \(B\).

Đây là nguồn gốc của khái niệm **thời gian giả đa thức** (pseudo-polynomial): thuật toán đa thức theo giá trị số của tham số nhưng không nhất thiết đa thức theo độ dài mã hóa của tham số đó.

Vì vậy, khi đọc độ phức tạp có chứa \(W\), hãy hỏi \(W\) là giá trị số hay \(B\) là số bit dùng để biểu diễn nó.

## 5. Mô hình phép toán đơn vị và mô hình bit

Một thuật toán trên đồ thị có trọng số thường thực hiện phép so sánh, cộng hoặc cập nhật khoảng cách. Chi phí của các thao tác này phụ thuộc cách ta mô hình hóa số học.

### 5.1. Mô hình phép toán đơn vị

Trong mô hình phép toán đơn vị (unit-cost), mỗi phép cộng, so sánh hoặc thao tác cơ bản trên một số được xem là có chi phí \(O(1)\), miễn là giá trị nằm trong kiểu số mà mô hình cho phép xử lý bằng một đơn vị máy.

Mô hình này tiện lợi khi:

- Trọng số nằm trong miền số nguyên có độ rộng cố định của máy.
- Ta muốn so sánh cấu trúc thuật toán và số lượng thao tác.
- Chi phí xử lý từng số không thay đổi đáng kể theo kích thước biểu diễn.

Trong mô hình RAM hoặc word-RAM, một từ máy có độ rộng \(w\) bit. Nếu các số cần xử lý vừa trong một số hằng từ máy và phép toán trên từ được xem là hằng số, ta có thể dùng mô hình này. Cần nêu giả thiết về \(w\) nếu kích thước dữ liệu tăng theo đầu vào.

### 5.2. Mô hình bit

Trong mô hình bit, chi phí được tính theo số thao tác trên từng bit. Cộng hai số nguyên \(b\) bit bằng thuật toán thông thường cần \(O(b)\) thao tác bit; so sánh hai số cũng có cận \(O(b)\). Nhân số nguyên có chi phí phụ thuộc thuật toán nhân được dùng.

Nếu trọng số có tối đa \(B\) bit, một đường đi đơn trong đồ thị có tối đa \(V-1\) cạnh. Tổng trọng số của đường đi có thể cần khoảng:

\[
O(B+\log V)
\]

bit để biểu diễn, bởi cộng tối đa \(V-1\) số có độ lớn không quá cỡ \(2^B\) làm tăng số bit thêm nhiều nhất cỡ \(\log V\).

Vì thế, một phép cộng hoặc so sánh khoảng cách trong thuật toán đường đi ngắn nhất có thể tốn \(O(B+\log V)\) thao tác bit theo phép tính số nguyên thông thường.

### 5.3. Ví dụ về cùng một thuật toán dưới hai mô hình

Giả sử thuật toán thực hiện \(K\) phép cộng và so sánh trên các số có tối đa \(D\) bit.

- Theo mô hình phép toán đơn vị, phần số học được tính là \(O(K)\).
- Theo mô hình bit, nếu mỗi phép toán số học cần \(O(D)\) thao tác bit, phần chi phí số học là \(O(KD)\).

Hai biểu thức không mâu thuẫn. Chúng trả lời hai câu hỏi khác nhau về tài nguyên. Khi trọng số có độ rộng cố định, \(D\) là hằng số và hai cách phân tích thường cho cùng bậc theo \(V,E\). Khi độ dài trọng số tăng theo đầu vào, hệ số \(D\) không còn là hằng số và cần được giữ trong biểu thức.

## 6. Ví dụ phân tích thuật toán trên đồ thị có trọng số

### 6.1. BFS và DFS trên đồ thị không trọng số

BFS và DFS không cần cộng trọng số cạnh. Với danh sách kề, chúng có thời gian:

\[
O(V+E)
\]

và bộ nhớ phụ \(O(V)\), chưa tính biểu diễn đồ thị. Nếu chuyển sang ma trận kề, thời gian duyệt thường là \(O(V^2)\).

Trong trường hợp này, độ dài trọng số không phải tham số vì thuật toán không dùng trọng số. Nếu đầu vào có trường trọng số nhưng thuật toán bỏ qua trường đó, việc đọc tệp vẫn phải đọc các bit cần thiết để phân tích cú pháp, nhưng số học trên trọng số không tham gia vào phần xử lý đồ thị.

### 6.2. Dijkstra với trọng số không âm

Dijkstra tìm đường đi ngắn nhất từ một nguồn trong đồ thị có trọng số không âm. Với danh sách kề và hàng đợi ưu tiên dùng heap nhị phân, một cận thường dùng cho số thao tác là:

\[
O((V+E)\log V).
\]

Đây là cận theo mô hình phép toán đơn vị: các phép cộng và so sánh khoảng cách được xem là hằng số.

Nếu trọng số nguyên có tối đa \(B\) bit, khoảng cách hữu hạn tốt nhất có thể được biểu diễn bằng \(O(B+\log V)\) bit khi đường đi được chọn là đường đi đơn. Khi tính cả chi phí bit cho các phép cộng và so sánh khóa của hàng đợi, có thể dùng cận thô:

\[
O\bigl((V+E)\log V\,(B+\log V)\bigr)
\]

cho phần xử lý số học và so sánh khoảng cách theo mô hình bit đơn giản. Cận thực tế phụ thuộc cách cài đặt heap, cách lưu số lớn và chi phí cập nhật khóa.

Nếu trọng số là số thực dấu phẩy động có độ rộng cố định, mô hình word-RAM thường xem phép toán là hằng số, nhưng sai số làm tròn có thể ảnh hưởng tính đúng đắn số học. Nếu trọng số là phân số chính xác, độ dài tử số và mẫu số có thể tăng trong quá trình tính toán; phải phân tích kích thước các số trung gian thay vì chỉ đếm số phép cộng.

### 6.3. Bellman–Ford và cạnh âm

Bellman–Ford xử lý được cạnh âm và có thể phát hiện chu trình âm có thể đi tới từ nguồn. Thuật toán thực hiện tối đa \(V-1\) lượt quét cạnh, sau đó có thể quét thêm một lượt để kiểm tra chu trình âm.

Với danh sách cạnh, số phép thư giãn là \(O(VE)\). Theo mô hình phép toán đơn vị, thời gian là:

\[
O(VE).
\]

Nếu trọng số nguyên có tối đa \(B\) bit và ta tính chi phí phép cộng, so sánh theo mô hình bit, độ dài khoảng cách trong các lượt thư giãn cần được tính vào chi phí. Với các số có độ dài \(O(B+\log V)\) trong mô hình đầu vào chuẩn, cận đơn giản cho phần số học là:

\[
O\bigl(VE(B+\log V)\bigr).
\]

Cần lưu ý rằng nếu có chu trình âm đi tới, bài toán đường đi ngắn nhất không có giá trị hữu hạn cho những đỉnh bị ảnh hưởng. Thuật toán phải phát hiện tình huống đó thay vì tiếp tục coi mọi nhãn khoảng cách là kết quả cuối cùng.

### 6.4. Đọc bảng độ phức tạp đúng cách

| Thuật toán | Cấu trúc biểu diễn thường dùng | Cận thao tác tiêu biểu | Tham số cần chú ý |
|---|---|---:|---|
| BFS / DFS | Danh sách kề | \(O(V+E)\) | \(V,E\) |
| BFS / DFS | Ma trận kề | \(O(V^2)\) | \(V\), kể cả khi \(E\) nhỏ |
| Dijkstra với heap nhị phân | Danh sách kề | \(O((V+E)\log V)\) | \(V,E\), và độ dài số nếu tính bit |
| Bellman–Ford | Danh sách cạnh | \(O(VE)\) | \(V,E\), và độ dài số nếu tính bit |
| Kruskal | Danh sách cạnh và cấu trúc hợp nhất | \(O(E\log E)\) | \(E\), chi phí so sánh trọng số |

Các cận trong bảng là số thao tác theo mô hình thông dụng, không tự động bao gồm chi phí đọc tệp, cấp phát bộ nhớ hoặc số bit của trọng số. Với Kruskal, nếu trọng số dài \(B\) bit, các phép so sánh khi sắp xếp cạnh cũng có chi phí phụ thuộc \(B\) trong mô hình bit.

## 7. Cách chọn biểu diễn theo quy mô đồ thị

Không có một cách biểu diễn tối ưu cho mọi đồ thị. Hãy xét số đỉnh, số cạnh và thao tác mà thuật toán cần thực hiện.

### Khi đồ thị thưa

Nếu \(E=O(V)\), danh sách kề thường tiết kiệm bộ nhớ hơn ma trận kề:

\[
O(V+E)=O(V)
\quad\text{so với}\quad
O(V^2).
\]

BFS, DFS, Dijkstra với heap và nhiều thuật toán duyệt đồ thị thường dùng danh sách kề.

### Khi đồ thị dày

Nếu \(E=\Theta(V^2)\), ma trận kề cũng cần \(O(V^2)\) bộ nhớ, cùng bậc với số cạnh. Khi cần kiểm tra cạnh liên tục, phép truy cập \(O(1)\) của ma trận có thể hữu ích.

### Khi thuật toán xử lý cạnh theo thứ tự trọng số

Nếu cần sắp xếp tất cả cạnh theo trọng số, danh sách cạnh là cách biểu diễn thuận tiện. Kruskal là ví dụ: sắp xếp cạnh theo trọng số rồi lần lượt thêm cạnh nếu không tạo chu trình.

### Khi trọng số dài hoặc có miền giá trị đặc biệt

Nếu trọng số là số nguyên nhỏ trong một miền giới hạn, có thể dùng các cấu trúc như mảng đếm hoặc hàng đợi theo nhóm trọng số. Nếu trọng số rất lớn hoặc có độ dài tùy ý, cần tính cả chi phí bit của phép so sánh và số học.

Một quyết định thực tế thường dựa trên cả ba yếu tố:

1. Mật độ đồ thị, thể hiện qua quan hệ giữa \(V\) và \(E\).
2. Loại thao tác chính, chẳng hạn duyệt hàng xóm, kiểm tra cạnh hay sắp xếp cạnh.
3. Độ dài mã hóa và kiểu số của trọng số.

## 8. Những lỗi thường gặp khi phân tích kích thước đồ thị

**Chỉ dùng \(V\) làm kích thước đầu vào.** Hai đồ thị có cùng số đỉnh nhưng số cạnh khác nhau có thể tạo ra lượng công việc rất khác. Hãy giữ cả \(V\) và \(E\) khi thuật toán duyệt hoặc xử lý cạnh.

**Nhầm đồ thị đơn với đa đồ thị.** Giới hạn \(E\leq V(V-1)/2\) chỉ đúng cho đồ thị đơn vô hướng không có khuyên. Nếu có cạnh song song hoặc khuyên, phải dùng giả thiết khác.

**Quên tính đỉnh cô lập.** Dù một đỉnh không có cạnh, thuật toán vẫn có thể phải khởi tạo trạng thái và kiểm tra đỉnh đó. Vì vậy, thời gian duyệt thường có thành phần \(O(V)\), không chỉ \(O(E)\).

**Dùng danh sách kề nhưng ghi \(O(V^2)\) theo thói quen.** Với danh sách kề, BFS/DFS có thể chạy \(O(V+E)\). Cần phân tích theo cách biểu diễn thực tế.

**Coi trọng số là hằng số mà không nêu giả thiết.** Nếu trọng số có độ dài tùy ý, cộng và so sánh không nhất thiết là \(O(1)\). Hãy nêu rõ mô hình phép toán đơn vị hay mô hình bit.

**Dùng giá trị trọng số thay cho độ dài mã hóa.** Một thuật toán \(O(W)\) theo giá trị \(W\) có thể không đa thức theo số bit \(\log W\). Hãy phân biệt độ lớn số học và số bit đầu vào.

**Quên trọng số có thể ảnh hưởng đến tính đúng đắn.** Dijkstra yêu cầu trọng số không âm; thuật toán xử lý cạnh âm phải dùng phương pháp phù hợp và xét chu trình âm.

**So sánh độ phức tạp mà bỏ qua đầu ra và giả thiết.** Một cận chỉ có ý nghĩa trong bài toán, mô hình số học, cách biểu diễn và điều kiện đầu vào đã xác định.

## 9. Quy trình phân tích một bài toán đồ thị

Khi gặp bài toán đồ thị, hãy dùng trình tự sau để không bỏ sót tham số quan trọng:

1. **Xác định loại đồ thị:** có hướng hay vô hướng, đơn hay đa đồ thị, có khuyên hay không.
2. **Đếm kích thước:** xác định \(V\), \(E\), đồ thị thưa hay dày và các ràng buộc giữa hai đại lượng.
3. **Xác định trọng số:** kiểu dữ liệu, dấu, miền giá trị và số bit cần để mã hóa.
4. **Chọn biểu diễn:** ma trận kề, danh sách kề hay danh sách cạnh dựa trên thao tác chính.
5. **Xác định tài nguyên:** thời gian, bộ nhớ, số phép so sánh, số phép toán số học hoặc I/O.
6. **Chọn mô hình số học:** phép toán đơn vị, word-RAM hay mô hình bit.
7. **Lập cận:** viết biểu thức theo \(V,E,B\) khi cần, rồi mới thay quan hệ cụ thể của đầu vào.
8. **Kiểm tra trường hợp biên:** đồ thị rỗng, một đỉnh, nhiều đỉnh cô lập, không có cạnh, cạnh song song hoặc chu trình âm nếu bài toán cho phép.

Ví dụ, nếu đầu vào là đồ thị thưa có trọng số nguyên không âm tối đa \(B\) bit và cần tìm đường đi ngắn nhất từ một nguồn, ta có thể chọn danh sách kề và Dijkstra với heap nhị phân. Khi báo cáo, hãy nêu cận thao tác \(O((V+E)\log V)\) và nói rõ đây là mô hình phép toán đơn vị; nếu cần đánh giá theo bit, bổ sung chi phí số học theo độ dài khoảng cách.

## 10. Bài tập tự kiểm tra

### Bài 1 — Đồ thị thưa và dày

Một đồ thị đơn vô hướng có \(V=5000\) đỉnh. Hãy nêu giới hạn lớn nhất của \(E\). Nếu đồ thị có \(E=2V\), nên cân nhắc biểu diễn nào cho BFS và vì sao?

**Gợi ý:** Với đồ thị đơn vô hướng không khuyên, \(E\leq V(V-1)/2\). Danh sách kề thường tiết kiệm bộ nhớ cho đồ thị thưa và cho phép duyệt trong \(O(V+E)\).

### Bài 2 — Phân tích BFS

Vì sao BFS trên danh sách kề có thời gian \(O(V+E)\), nhưng BFS trên ma trận kề thường có thời gian \(O(V^2)\)?

**Gợi ý:** Danh sách kề chỉ duyệt các cạnh hiện có; ma trận kề phải quét \(V\) ô cho mỗi đỉnh.

### Bài 3 — Độ dài trọng số

Trọng số nguyên không âm có giá trị tối đa \(W=2^{80}-1\). Cần khoảng bao nhiêu bit để lưu một trọng số? Nếu một đường đi có tối đa \(V-1\) cạnh, vì sao số bit của tổng trọng số có thể lớn hơn số bit của từng cạnh?

**Gợi ý:** Trọng số cần 80 bit cho phần giá trị. Cộng nhiều số có thể cần thêm khoảng \(\log_2 V\) bit.

### Bài 4 — Mô hình phép toán

Một thuật toán thực hiện \(O(VE)\) phép cộng và so sánh trên các số có tối đa \(D\) bit. Hãy viết cận chi phí theo mô hình phép toán đơn vị và mô hình bit nếu mỗi phép toán số học tốn \(O(D)\) thao tác bit.

**Gợi ý:** Hai cận tương ứng là \(O(VE)\) và \(O(VED)\).

### Bài 5 — Trọng số và Dijkstra

Vì sao Dijkstra không áp dụng trực tiếp cho đồ thị có cạnh âm? Nếu trọng số là số nguyên không âm có tối đa \(B\) bit, yếu tố nào cần bổ sung khi chuyển từ cận phép toán sang cận bit?

**Gợi ý:** Cạnh âm phá vỡ lập luận rằng một đỉnh đã được chốt với khoảng cách nhỏ nhất thì không cần cải thiện nữa. Cận bit phải tính độ dài các giá trị khoảng cách và chi phí cộng, so sánh chúng.

### Bài 6 — Độ phức tạp giả đa thức

Một thuật toán có thời gian \(O(EW)\), trong đó \(W\) là giá trị số lớn nhất của trọng số. Vì sao không thể chỉ từ biểu thức đó kết luận thuật toán chạy đa thức theo kích thước mã hóa đầu vào?

**Gợi ý:** Nếu \(W\) được lưu bằng nhị phân, số bit chỉ cỡ \(\log W\). Giá trị \(W\) có thể tăng theo hàm mũ của số bit.

## 11. Tiêu chí hoàn thành bài học

Bạn đã nắm được cách phân tích quy mô đồ thị theo số đỉnh, số cạnh và độ dài trọng số khi có thể:

- Xác định rõ \(V\), \(E\), loại đồ thị và các giới hạn giữa chúng.
- Phân biệt đồ thị thưa với đồ thị dày và giải thích ảnh hưởng đến biểu diễn.
- So sánh bộ nhớ và chi phí thao tác của ma trận kề, danh sách kề và danh sách cạnh.
- Giải thích vì sao BFS/DFS có cận \(O(V+E)\) trên danh sách kề.
- Ước lượng số bit cần để mã hóa trọng số và toàn bộ danh sách cạnh.
- Phân biệt giá trị số của trọng số với độ dài biểu diễn nhị phân.
- Phân biệt mô hình phép toán đơn vị với mô hình bit.
- Đọc được cận thuật toán đồ thị có trọng số và nêu giả thiết về dấu, độ dài trọng số và cấu trúc dữ liệu.
- Nhận ra khi nào cần tính thêm chi phí I/O, bộ nhớ hoặc số học trên số lớn.

Khi phân tích đồ thị, hãy giữ riêng số đỉnh, số cạnh và độ dài mã hóa của trọng số cho đến khi có đủ giả thiết để rút gọn. Cách làm này giúp biểu thức độ phức tạp phản ánh đúng cấu trúc dữ liệu và mô hình tính toán, đồng thời tránh nhầm một thuật toán đa thức theo giá trị số với thuật toán đa thức theo kích thước mã hóa đầu vào.
