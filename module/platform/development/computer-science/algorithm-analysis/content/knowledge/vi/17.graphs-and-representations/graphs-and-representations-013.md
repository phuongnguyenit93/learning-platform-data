# Phân biệt đồ thị thưa, đồ thị dày và việc thay E bằng V²

Trong mô-đun COMPUTER_SCIENCE_ALGORITHM_ANALYSIS, ta phân tích tính đúng đắn, thời gian và bộ nhớ của thuật toán bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất. Nội dung còn bao gồm cận dưới, độ phức tạp, thuật toán song song, chi phí I/O và đo thực nghiệm để đánh giá giải pháp theo quy mô đầu vào.

Bài học này thuộc chương **Đồ thị và biểu diễn**. Khi phân tích thuật toán đồ thị, ta thường thấy cận thời gian có dạng \(O(V+E)\), \(O(E\log V)\) hoặc \(O(V^2)\). Trong đó V là số đỉnh và E là số cạnh. Vì một đồ thị đơn có tối đa bậc hai số cạnh theo V, đôi khi ta thay E bằng \(V^2\) để có một cận chỉ phụ thuộc V.

Phép thay này hợp lệ trong một số mô hình, nhưng có thể làm mất thông tin quan trọng. Với đồ thị thưa, E nhỏ hơn V² rất nhiều; viết \(O(V^2)\) có thể là một cận trên đúng nhưng lỏng. Với đồ thị dày, E có thể cùng bậc V², khi đó thay E bằng V² thường phản ánh đúng bậc tăng trưởng. Với đa đồ thị có cạnh song song không bị giới hạn, E thậm chí có thể lớn hơn V², nên không được dùng giới hạn của đồ thị đơn.

Mục tiêu của bài học là nhận diện mật độ đồ thị, xác định giới hạn hợp lệ của E, và biết khi nào việc thay E bằng V² giữ nguyên bậc tiệm cận hoặc làm cận trở nên quá lỏng.

## 1. Hai tham số độc lập: số đỉnh và số cạnh

Một đồ thị được biểu diễn bởi:

\[
G=(V,E)
\]

Trong phân tích độ phức tạp, thường dùng:

- \(n=|V|\): số đỉnh.
- \(m=|E|\): số cạnh.

Ta sẽ dùng n và m trong công thức để tránh nhầm tập đỉnh V với số lượng đỉnh. Khi trình bày theo quy ước quen thuộc, có thể viết lại n thành V và m thành E.

Hai tham số n và m mô tả những khía cạnh khác nhau:

- n cho biết số đối tượng đỉnh mà thuật toán có thể phải khởi tạo, thăm hoặc lưu.
- m cho biết số liên kết mà thuật toán có thể phải đọc, duyệt, sắp xếp hoặc cập nhật.

Không thể suy ra chính xác m chỉ từ n nếu chưa biết loại đồ thị. Với cùng n đỉnh, một đồ thị có thể không có cạnh, là một cây chỉ có n−1 cạnh, hoặc có gần n² cạnh.

### 1.1. Cận số cạnh của đồ thị đơn vô hướng

Đồ thị đơn vô hướng không có khuyên và không có cạnh song song. Mỗi cạnh nối một cặp đỉnh khác nhau, và thứ tự hai đầu mút không quan trọng.

Số cặp đỉnh khác nhau là:

\[
\binom n2=\frac{n(n-1)}2
\]

Vì vậy:

\[
0\leq m\leq\frac{n(n-1)}2
\]

Suy ra:

\[
m=O(n^2)
\]

Đây là cơ sở cho phép thay m bằng \(O(n^2)\) trong một cận trên của thuật toán trên đồ thị đơn vô hướng.

### 1.2. Cận số cạnh của đồ thị đơn có hướng

Với đồ thị đơn có hướng không có khuyên, mỗi cặp có thứ tự \((u,v)\), u khác v, có thể là một cạnh. Có n lựa chọn cho u và n−1 lựa chọn cho v:

\[
m\leq n(n-1)
\]

Do đó m vẫn là O(n²), chỉ khác hệ số tối đa so với đồ thị vô hướng.

Nếu cho phép khuyên, có thể có thêm n cạnh từ một đỉnh đến chính nó. Bậc tiệm cận vẫn O(n²).

### 1.3. Khi giới hạn m = O(n²) không còn đúng

Trong đa đồ thị, nhiều cạnh song song có thể nối cùng một cặp đỉnh. Nếu số cạnh song song không bị chặn, m không có cận O(n²) chỉ dựa trên n.

Ví dụ, một đồ thị có hai đỉnh nhưng có một triệu cạnh song song giữa chúng có n = 2 và m = 1.000.000. Vì vậy, trước khi thay m bằng n², phải xác nhận giả định về đồ thị đơn hoặc một giới hạn số cạnh song song.

Đồ thị có trọng số vẫn có thể là đồ thị đơn hoặc đa đồ thị. Trọng số không làm thay đổi giới hạn số cặp đỉnh; điều quyết định là có cho phép cạnh song song, khuyên hay không.

## 2. Mật độ đồ thị

Mật độ đo tỷ lệ giữa số cạnh hiện có và số cạnh tối đa có thể có trong một mô hình đồ thị.

Với đồ thị đơn vô hướng không có khuyên, mật độ là:

\[
\rho=\frac{m}{\binom n2}
=\frac{2m}{n(n-1)}
\]

Với đồ thị đơn có hướng không có khuyên:

\[
\rho=\frac{m}{n(n-1)}
\]

Với n đủ lớn, \(\rho\) nằm trong khoảng từ 0 đến 1. Mật độ gần 0 cho thấy đồ thị thưa; mật độ gần 1 cho thấy đồ thị dày.

### 2.1. Thưa và dày là khái niệm theo quy mô

Không có một ngưỡng số học duy nhất được mọi tài liệu sử dụng để phân chia đồ thị thưa và đồ thị dày. Cách phân loại thường dựa trên tốc độ tăng của m so với n².

Một số mô hình phổ biến:

- Đồ thị thưa: \(m=O(n)\), hoặc rộng hơn là \(m=o(n^2)\).
- Đồ thị dày: \(m=\Theta(n^2)\).
- Đồ thị có mật độ trung gian: chẳng hạn \(m=\Theta(n^{3/2})\) hoặc \(m=\Theta(n\log n)\).

Một số tài liệu dùng từ “thưa” cho mọi họ đồ thị có m nhỏ hơn nhiều n², trong khi tài liệu khác dành nó cho m tuyến tính hoặc gần tuyến tính. Khi phân tích, nên nêu công thức m theo n thay vì chỉ ghi nhãn thưa hoặc dày.

### 2.2. Ví dụ các họ đồ thị thưa

**Đường đi:** có n đỉnh và n−1 cạnh. Mỗi đỉnh trong có bậc 2, hai đầu mút có bậc 1.

\[
m=n-1=\Theta(n)
\]

**Cây:** cây vô hướng liên thông có n đỉnh luôn có n−1 cạnh.

\[
m=n-1
\]

**Đồ thị có bậc bị chặn:** nếu mọi đỉnh có bậc không vượt quá một hằng số d, tổng bậc không vượt dn. Theo định lý bắt tay:

\[
2m=\sum_v\deg(v)\leq dn
\]

nên \(m=O(n)\).

**Đồ thị phẳng đơn:** với n đủ lớn, số cạnh không vượt quá \(3n-6\). Vì vậy m = O(n). Đây là một ví dụ quan trọng về cấu trúc đặc biệt tạo ra cận tuyến tính cho số cạnh.

### 2.3. Ví dụ các họ đồ thị dày

**Đồ thị đầy đủ vô hướng:** mọi cặp đỉnh khác nhau đều được nối:

\[
m=\frac{n(n-1)}2=\Theta(n^2)
\]

**Đồ thị hai phía đầy đủ:** chia đỉnh thành hai nhóm kích thước a và b, nối mọi đỉnh nhóm thứ nhất với mọi đỉnh nhóm thứ hai. Khi a và b gần n/2:

\[
m=ab=\Theta(n^2)
\]

**Đồ thị có hướng đầy đủ không khuyên:** mỗi cặp đỉnh có cả hai hướng cạnh:

\[
m=n(n-1)=\Theta(n^2)
\]

Những ví dụ này cho thấy đồ thị dày có thể chứa một số lượng cạnh cùng bậc với số cặp đỉnh.

## 3. Khi nào có thể thay E bằng V²?

Giả sử một thuật toán trên đồ thị đơn có cận thời gian:

\[
T(n,m)=O(n+m)
\]

Vì \(m=O(n^2)\), ta suy ra:

\[
T(n,m)=O(n+n^2)=O(n^2)
\]

Đây là phép thay hợp lệ để thu được một cận trên chỉ theo n.

Nhưng cần phân biệt ba phát biểu:

1. \(O(n+m)\) là cận tổng quát theo cả số đỉnh và số cạnh.
2. \(O(n^2)\) là cận trên suy ra cho đồ thị đơn bất kỳ.
3. \(\Theta(n^2)\) chỉ đúng nếu có thêm điều kiện hoặc chứng minh rằng thời gian thực sự cùng bậc n² trong họ đầu vào đang xét.

Không được đổi một cận O thành cận Θ chỉ vì đã thay m bằng n².

### 3.1. Với đồ thị thưa, phép thay có thể rất lỏng

Nếu \(m=O(n)\), thì:

\[
O(n+m)=O(n)
\]

Viết lại thành O(n²) vẫn đúng nhưng không mô tả tốt tốc độ tăng. Cận O(n²) có thể khiến người đọc nghĩ thuật toán tốn thời gian bậc hai dù thực tế chỉ cần tuyến tính trên họ đồ thị đó.

Ví dụ, BFS trên cây có n đỉnh và n−1 cạnh:

\[
T(n,m)=O(n+m)=O(2n)=O(n)
\]

Nếu chỉ ghi O(n²), ta đã bỏ mất lợi thế cấu trúc của cây.

### 3.2. Với đồ thị dày, hai cách viết có thể cùng bậc

Nếu:

\[
m=\Theta(n^2)
\]

thì:

\[
n+m=\Theta(n^2)
\]

Với thuật toán thực sự duyệt toàn bộ đỉnh và cạnh một số lần hằng số, thời gian O(n+m) thường là Θ(n²) trên họ đồ thị dày.

Ở đây, thay m bằng n² giúp diễn đạt cận theo một tham số duy nhất mà không làm mất bậc tăng trưởng.

### 3.3. Không thay E bằng V² trong mọi biểu thức một cách máy móc

Xét:

\[
T(n,m)=O(m\log n)
\]

Dùng m = O(n²), ta có:

\[
T(n,m)=O(n^2\log n)
\]

Phép thay hợp lệ cho đồ thị đơn. Nhưng nếu họ đồ thị có m = O(n), cận tốt hơn là O(n log n).

Tương tự, nếu thuật toán dùng O(m) bộ nhớ để lưu cạnh, ta có thể suy ra O(n²) bộ nhớ trên đồ thị đơn, nhưng kết luận này không cho biết bộ nhớ thực tế của đồ thị thưa.

Nếu biểu thức chứa m ở mẫu số, trong điều kiện ràng buộc hoặc trong một hàm không đơn điệu, không được thay m bằng n² mà chưa kiểm tra phép biến đổi có bảo toàn cận hay không. Quy tắc an toàn là dùng bất đẳng thức m ≤ n(n−1)/2 hoặc m ≤ n(n−1), rồi biến đổi biểu thức một cách rõ ràng.

## 4. So sánh cùng một thuật toán trên đồ thị thưa và dày

Xét BFS hoặc DFS duyệt toàn bộ đồ thị bằng danh sách kề. Mỗi đỉnh được xử lý một số lần hằng số; mỗi cạnh được xét một số lần hằng số. Cận thời gian:

\[
T(n,m)=O(n+m)
\]

### 4.1. Trường hợp đồ thị thưa

Nếu m = O(n):

\[
T(n,m)=O(n)
\]

Số cạnh không làm tăng bậc vượt quá số đỉnh. Bộ nhớ danh sách kề cũng O(n).

### 4.2. Trường hợp đồ thị dày

Nếu m = Θ(n²):

\[
T(n,m)=O(n^2)
\]

Thuật toán phải xử lý một lượng cạnh bậc hai. Bộ nhớ danh sách kề cũng Θ(n²), vì có Θ(n²) mục cạnh.

### 4.3. Bảng so sánh

| Họ đồ thị | Số cạnh m | BFS/DFS với danh sách kề | Bộ nhớ danh sách kề |
|---|---:|---:|---:|
| Cây hoặc đường đi | \(\Theta(n)\) | \(\Theta(n)\) | \(\Theta(n)\) |
| Bậc bị chặn | \(O(n)\) | \(O(n)\) | \(O(n)\) |
| Trung gian | \(\Theta(n^{3/2})\) | \(O(n^{3/2})\) | \(\Theta(n^{3/2})\) |
| Dày | \(\Theta(n^2)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |
| Đầy đủ | \(\Theta(n^2)\) | \(\Theta(n^2)\) | \(\Theta(n^2)\) |

Bảng giả định cần duyệt toàn bộ đồ thị và danh sách kề lưu mỗi cạnh một số lần hằng số. Nếu chỉ tìm từ một nguồn và chỉ một thành phần nhỏ đạt tới, thời gian mở rộng phụ thuộc số đỉnh và cạnh trong phần đạt tới, cộng chi phí khởi tạo toàn cục nếu có.

### 4.4. Một cận trên không nói rằng mọi đồ thị đều đạt cận

O(n²) cho BFS trên đồ thị đơn là đúng vì m không vượt O(n²). Nhưng trên cây, thuật toán không đột nhiên phải thực hiện n² thao tác. Cận trên chỉ nói rằng thời gian không vượt một hằng số nhân n²; nó không khẳng định mọi đầu vào cần lượng công việc đó.

Để mô tả một họ đồ thị, hãy thay m bằng quan hệ thực tế của họ đó. Để mô tả trường hợp xấu nhất trên tất cả đồ thị đơn n đỉnh, xét trường hợp có thể có Θ(n²) cạnh.

## 5. Từ danh sách kề đến ma trận kề: E biến mất khỏi công thức như thế nào?

Danh sách kề lưu các cạnh hiện có, nên bộ nhớ là:

\[
O(n+m)
\]

Ma trận kề cấp phát một ô cho mỗi cặp đỉnh, nên bộ nhớ là:

\[
\Theta(n^2)
\]

Với danh sách kề, duyệt láng giềng của u tốn Θ(deg(u)). Cộng trên tất cả đỉnh:

\[
\sum_{u\in V}\deg(u)=
\begin{cases}
2m,&\text{đồ thị vô hướng}\\
m,&\text{tổng bậc ra của đồ thị có hướng}
\end{cases}
\]

Do đó, duyệt toàn bộ danh sách kề tốn O(n+m).

Với ma trận kề, để liệt kê láng giềng của u, ta quét n ô trên hàng u. Nếu duyệt mọi đỉnh, tổng số ô được kiểm tra là n²:

\[
T_{\mathrm{matrix}}(n)=\Theta(n^2)
\]

Ở đây E không xuất hiện trong cận vì số ô phải quét không phụ thuộc số cạnh hiện có. Ngay cả đồ thị không có cạnh, cách duyệt ma trận chuẩn vẫn kiểm tra n² ô nếu quét mọi hàng.

### 5.1. Đồ thị thưa

Với m = O(n), danh sách kề cho phép duyệt toàn đồ thị trong O(n), còn ma trận vẫn cần Θ(n²) thời gian quét và Θ(n²) bộ nhớ.

Đây là trường hợp thay E bằng V² làm mất lợi ích quan trọng nhất của biểu diễn thưa.

### 5.2. Đồ thị dày

Với m = Θ(n²), danh sách kề và ma trận đều có cận thời gian bậc hai khi duyệt toàn đồ thị. Ma trận có lợi thế kiểm tra cạnh u → v trực tiếp O(1), trong khi danh sách kề cần tìm trong danh sách của u nếu không có chỉ mục phụ.

Vì vậy, trên đồ thị dày, hai cách có thể cùng bậc tiệm cận nhưng vẫn khác về hằng số, locality bộ nhớ và chi phí thao tác.

### 5.3. Ma trận bit

Nếu chỉ cần biểu diễn cạnh có/không, ma trận có thể được nén bằng bitset. Khi đó số bit là n², tương đương O(n²) bit hoặc O(n²/w) từ máy với word size w.

Bitset có thể quét nhiều cặp đỉnh trong một thao tác từ máy, nhưng số bit cần lưu vẫn tăng bậc hai. Nó không biến một ma trận đặc thành danh sách cạnh thưa.

## 6. Ví dụ: Kruskal và chi phí phụ thuộc số cạnh

Kruskal tìm cây khung nhỏ nhất bằng cách sắp xếp các cạnh theo trọng số, sau đó xét cạnh theo thứ tự tăng và thêm cạnh nếu nó không tạo chu trình.

Một cận thường gặp:

\[
T(n,m)=O(m\log m + m\alpha(n))
\]

Trong đó \(\alpha(n)\) là hàm Ackermann nghịch đảo xuất hiện trong phân tích cấu trúc disjoint-set union với nén đường đi và union by rank/size. Hạng tử sắp xếp thường chi phối, nên có thể viết:

\[
T(n,m)=O(m\log m)
\]

với m đủ lớn và các giả định triển khai chuẩn.

### 6.1. Đồ thị thưa

Nếu m = O(n), thì:

\[
O(m\log m)=O(n\log n)
\]

Nếu đồ thị là cây, m = n−1. Kruskal vẫn phải sắp xếp các cạnh nếu đầu vào không được sắp sẵn, nên thời gian O(n log n) theo cận sắp xếp tổng quát. Với một số cấu trúc đặc biệt hoặc cạnh đã có thứ tự, chi phí có thể khác.

### 6.2. Đồ thị dày

Nếu m = Θ(n²), thì \(\log m=\Theta(\log n)\). Vì vậy:

\[
O(m\log m)=O(n^2\log n)
\]

Thay m bằng n² là phù hợp với họ đồ thị dày. Nhưng trên đồ thị thưa, ghi O(n² log n) sẽ che khuất sự khác biệt giữa n cạnh và n² cạnh.

### 6.3. Không quên bước tạo danh sách cạnh

Nếu đầu vào được lưu dưới dạng ma trận kề, để tạo danh sách các cạnh cho Kruskal phải quét n² ô. Khi đó tổng thời gian còn bao gồm O(n²) để trích xuất cạnh.

Nếu đầu vào đã là danh sách cạnh, bước này không cần thiết. Phân tích phải bao gồm chi phí chuyển đổi biểu diễn nếu chương trình thực sự thực hiện nó.

## 7. Ví dụ: Dijkstra và lựa chọn cấu trúc theo mật độ

Dijkstra tìm đường đi ngắn nhất từ một nguồn trong đồ thị có trọng số không âm. Cận thời gian phụ thuộc cách lưu đồ thị và cấu trúc dữ liệu chọn đỉnh có khoảng cách nhỏ nhất.

### 7.1. Danh sách kề và heap nhị phân

Một cách cài đặt phổ biến có cận:

\[
O((n+m)\log n)
\]

hoặc được viết O(m log n) khi đồ thị liên thông và m đủ lớn so với n. Với đồ thị thưa m = O(n), cận là O(n log n).

Với đồ thị dày m = Θ(n²), cận này trở thành O(n² log n). Đây là cận của cách dùng heap và danh sách cạnh, không phải cận tốt nhất có thể cho mọi biểu diễn.

### 7.2. Ma trận kề và chọn đỉnh bằng quét

Nếu lưu ma trận kề và mỗi lượt quét tất cả đỉnh chưa cố định để tìm đỉnh có khoảng cách nhỏ nhất, ta có thể đạt:

\[
O(n^2)
\]

Cách này có thể cạnh tranh trên đồ thị dày vì việc quét n² ô cùng bậc số cạnh. Trên đồ thị thưa, nó lãng phí nhiều phép kiểm tra ô không có cạnh.

### 7.3. Không thể thay E mà quên cấu trúc dữ liệu

Hai cài đặt Dijkstra có thể dùng cùng công thức toán học nhưng cận thời gian khác nhau. Cần nêu:

- Đồ thị được lưu bằng danh sách hay ma trận.
- Hàng đợi ưu tiên là heap, mảng hay cấu trúc khác.
- Có bao nhiêu lần cập nhật khóa.
- Đồ thị thưa hay dày.
- Có cần chuyển đổi đầu vào trước khi chạy không.

Chỉ ghi “Dijkstra là O(n²)” hoặc “Dijkstra là O(m log n)” mà không nói phiên bản cài đặt có thể gây hiểu nhầm.

## 8. Cận theo m và cận theo n trả lời hai câu hỏi khác nhau

Khi viết độ phức tạp, giữ cả n và m thường cung cấp thông tin tốt hơn.

Ví dụ:

\[
O(n+m)
\]

cho biết chi phí tăng theo số đỉnh và số cạnh. Từ đây có thể suy ra:

- Với m = O(n), thời gian O(n).
- Với m = Θ(n log n), thời gian O(n log n).
- Với m = Θ(n²), thời gian O(n²).

Nếu chỉ ghi O(n²), ta chỉ còn một cận tổng quát cho đồ thị đơn. Không thể đọc ra thuật toán chạy thế nào trên cây, đồ thị phẳng hoặc đồ thị có bậc bị chặn.

### 8.1. Khi nào nên báo cáo cả hai dạng?

Nên báo cáo cả cận theo n,m và cận chuyên biệt theo họ đồ thị khi:

- Đầu vào có nhiều mật độ khác nhau.
- Thuật toán được dùng trên cây, đồ thị phẳng hoặc đồ thị có bậc bị chặn.
- So sánh danh sách kề với ma trận kề.
- Đánh giá khả năng mở rộng theo số cạnh.
- Cần phân biệt workload thưa và dày.

Ví dụ cách trình bày tốt:

“BFS với danh sách kề chạy trong O(V+E). Với họ đồ thị có E=O(V), thời gian là O(V); với đồ thị dày E=Θ(V²), thời gian là Θ(V²) khi duyệt toàn bộ đồ thị.”

Cách viết này vừa giữ cận tổng quát vừa giải thích điều kiện để đạt từng bậc.

### 8.2. Không dùng V và E như hai biến phụ thuộc tùy ý

Trong một đồ thị đơn, E bị giới hạn bởi V². Nhưng khi so sánh các họ đầu vào, quan hệ giữa hai tham số có thể khác nhau. Khi phân tích theo hai biến, biểu thức O(V+E) cho phép xem chúng độc lập trong miền hợp lệ; khi chuyên biệt hóa, thay E bằng quan hệ đã chứng minh của họ đồ thị.

## 9. Cận dưới và kích thước đầu vào

Số đỉnh và số cạnh cũng liên quan đến lượng dữ liệu phải đọc.

Nếu đầu vào được cung cấp dưới dạng danh sách cạnh tường minh, việc đọc n đỉnh và m cạnh cần ít nhất Ω(n+m) thao tác đọc trong mô hình mỗi mục có kích thước cố định, nếu thuật toán phải tiếp nhận toàn bộ đầu vào.

Với BFS/DFS trên danh sách kề, O(n+m) vì thế phù hợp với kích thước biểu diễn: thuật toán xử lý mỗi đỉnh và mỗi mục cạnh một số lần hằng số.

Nếu đầu vào được cung cấp dưới dạng ma trận, chỉ riêng việc đọc ma trận đặc có thể cần Ω(n²) ô, ngay cả khi số cạnh thực tế nhỏ. Đây là cận dưới theo định dạng đầu vào, không phải do bản chất đồ thị bắt buộc phải có n² cạnh.

### 9.1. Kích thước mã hóa và trọng số

Nếu trọng số cạnh là số nguyên lớn có B bit, việc đọc, lưu và so sánh trọng số có thể phụ thuộc B. Mô hình RAM thường giả định một từ máy chứa giá trị cần xử lý, nhưng nếu trọng số vượt kích thước từ máy, phân tích bit cần tính chi phí số học và lưu trữ lớn hơn.

Tương tự, danh sách kề O(V+E) là số mục; tổng số byte còn phụ thuộc kích thước mỗi mục, kiểu chỉ số đỉnh, trọng số và metadata.

### 9.2. Cận đầu vào không đồng nghĩa cận của mọi truy vấn

Nếu ứng dụng chỉ hỏi một truy vấn trên một phần nhỏ đồ thị, có thể không cần đọc hoặc duyệt toàn bộ cấu trúc trong một lần chạy. Cận Ω(V+E) chỉ áp dụng khi thuật toán phải tiếp nhận hoặc kiểm tra toàn bộ biểu diễn liên quan.

Hãy xác định rõ bài toán yêu cầu xây dựng toàn bộ đồ thị, duyệt thành phần liên thông, hay trả lời một truy vấn cục bộ.

## 10. Đồ thị thưa trong các họ có cấu trúc

Một số bài toán đảm bảo đồ thị có cấu trúc giúp giới hạn E. Khi biết cấu trúc đó, ta nên dùng cận chuyên biệt thay vì chỉ dùng m ≤ O(n²).

### 10.1. Cây

Cây liên thông có n−1 cạnh. BFS hoặc DFS trên cây bằng danh sách kề chạy O(n). Không cần cận O(n²).

### 10.2. Đồ thị phẳng

Đồ thị phẳng đơn có m ≤ 3n−6 với n ≥ 3. Nhiều thuật toán O(n+m) trên đồ thị phẳng vì thế có thời gian O(n).

Nếu thuật toán phụ thuộc m log n, cận trở thành O(n log n).

### 10.3. Đồ thị bậc bị chặn

Nếu mọi đỉnh có bậc không vượt d, với d là hằng số:

\[
m=O(n)
\]

Duyệt láng giềng toàn đồ thị bằng danh sách kề là O(n). Đây là mô hình xuất hiện trong mạng lưới, lưới không gian chiều cố định và một số cấu trúc tương tác cục bộ.

### 10.4. Đồ thị hai phía đầy đủ

Với hai phía kích thước a và b, số cạnh tối đa giữa hai phía là ab. Khi a và b cân bằng, ab đạt bậc Θ(n²). Đây là một ví dụ dày dù không phải mọi cặp đỉnh đều có cạnh: các cạnh chỉ nối hai phía.

Không nên định nghĩa đồ thị dày bằng “có mọi cạnh có thể có” theo nghĩa đồ thị đầy đủ; chỉ cần số cạnh cùng bậc n².

## 11. Khi nào dùng ký hiệu O(V²) là lựa chọn phù hợp?

Có những tình huống O(V²) là cách viết tốt:

- Thuật toán quét ma trận kề.
- Thuật toán có vòng lặp qua mọi cặp đỉnh.
- Phân tích worst-case trên đồ thị đơn khi E có thể là Θ(V²).
- Đồ thị đầu vào được bảo đảm dày.
- Cần một cận trên chỉ theo V cho một API không công khai tham số E.

Nhưng khi thuật toán có thể tận dụng đồ thị thưa, hãy giữ E trong công thức. Viết O(V²) cho một thuật toán O(V+E) có thể đúng nhưng làm người đọc mất khả năng đánh giá hiệu năng theo mật độ.

### 11.1. Một quy tắc biến đổi an toàn

Với đồ thị đơn:

\[
E\leq cV^2
\]

với một hằng số c phù hợp. Nếu f(V,E) tăng theo E trên miền đang xét và thuật toán có cận O(f(V,E)), có thể thế cV² để thu được cận trên theo V.

Ví dụ:

\[
O(V+E)\subseteq O(V^2)
\]

\[
O(E\log V)\subseteq O(V^2\log V)
\]

Nhưng đây là phép mở rộng cận trên. Nó không chứng minh rằng thời gian thật sự đạt các cận mới.

### 11.2. Khi biểu thức không đơn điệu

Nếu một công thức có dạng phụ thuộc nghịch đảo E, chẳng hạn \(V^2/E\), thay E bằng V² có thể làm giá trị nhỏ đi và không tạo cận trên đúng. Phải dùng giới hạn dưới hoặc trên phù hợp với hướng đơn điệu.

Tương tự, nếu m xuất hiện trong điều kiện như m ≥ V−1 của đồ thị liên thông, cần giữ điều kiện đó khi biến đổi. Không thể chỉ thay một ký hiệu mà bỏ các giả định của bài toán.

## 12. Phân tích thực nghiệm theo mật độ

Benchmark thuật toán đồ thị nên thay đổi cả V và m. Nếu chỉ tăng V mà không kiểm soát m, ta không biết thời gian tăng do thêm đỉnh, thêm cạnh hay cả hai.

Có thể xây dựng các nhóm dữ liệu:

- Cây: m = n−1.
- Đồ thị bậc bị chặn: m = Θ(n).
- Đồ thị ngẫu nhiên thưa: m tăng tuyến tính hoặc n log n.
- Đồ thị mật độ trung gian: m = Θ(n^{3/2}).
- Đồ thị dày: m = Θ(n²).
- Đồ thị đầy đủ: m gần giới hạn tối đa.

Giữ cùng n rồi tăng mật độ giúp quan sát chi phí theo số cạnh. Giữ cùng mật độ rồi tăng n giúp quan sát tốc độ tăng theo quy mô đỉnh.

### 12.1. Đo cả xây dựng và xử lý

Khi so sánh danh sách kề và ma trận, nên đo riêng:

1. Thời gian xây dựng biểu diễn.
2. Bộ nhớ sau khi xây dựng.
3. Thời gian duyệt láng giềng hoặc chạy thuật toán.
4. Thời gian kiểm tra cạnh ngẫu nhiên.
5. Thời gian cập nhật thêm/xóa cạnh.
6. Chi phí giải phóng cấu trúc nếu nó đáng kể trong ứng dụng.

Ma trận có thể cần Θ(V²) thời gian khởi tạo để điền giá trị mặc định. Nếu benchmark chỉ đo BFS sau khi ma trận đã được tạo miễn phí, kết quả không phản ánh tổng chi phí vòng đời.

### 12.2. Kiểm soát phân bố bậc

Hai đồ thị có cùng V và E vẫn có thể có phân bố bậc khác nhau:

- Một đồ thị có bậc gần đều.
- Một đồ thị có một vài đỉnh hub bậc rất lớn.
- Một đồ thị gồm nhiều thành phần nhỏ.
- Một đồ thị có một thành phần lớn và nhiều đỉnh cô lập.

Phân bố bậc ảnh hưởng truy vấn cục bộ, cache, song song hóa và số đỉnh đạt tới từ nguồn. Khi đo, nên lưu thêm bậc trung bình, bậc lớn nhất và số thành phần liên thông.

### 12.3. Đừng suy ra độ phức tạp chỉ từ thời gian đo

Benchmark hữu ích để phát hiện hằng số lớn, cấp phát, cache miss và hành vi thực tế. Nhưng một số lượng mẫu hữu hạn không chứng minh cận tiệm cận. Phân tích lý thuyết và đo thực nghiệm bổ sung cho nhau: lý thuyết giải thích xu hướng theo n,m; thực nghiệm kiểm tra hệ thống cụ thể.

## 13. Những lỗi thường gặp

**Thay E bằng V² rồi gọi đó là cận chặt.** Phép thay thường chỉ tạo cận trên cho đồ thị đơn. Muốn kết luận Θ(V²), cần một họ đầu vào và lập luận có cận dưới tương ứng.

**Quên điều kiện đồ thị đơn.** Đa đồ thị có cạnh song song không bị giới hạn có thể có E lớn hơn V². Phải nêu mô hình trước khi dùng giới hạn số cạnh.

**Gọi mọi đồ thị có E nhỏ hơn V² là thưa mà không định lượng.** Hãy nêu E = O(V), E = O(V log V) hoặc E = o(V²) theo ngữ cảnh.

**Dùng O(V²) cho BFS trên cây.** Cận đó đúng nhưng quá lỏng; cây có E = V−1 nên BFS danh sách kề là O(V).

**Giả định đồ thị dày chỉ vì V lớn.** Số đỉnh lớn không tự nói lên số cạnh. Phải xét E hoặc mật độ.

**Bỏ qua biểu diễn đầu vào.** Một ma trận đặc có thể cần Θ(V²) thao tác đọc dù đồ thị chỉ có ít cạnh; danh sách cạnh tường minh có kích thước O(V+E).

**So sánh thuật toán mà bỏ qua cấu trúc dữ liệu.** Dijkstra với heap và danh sách kề có cận khác với Dijkstra dùng ma trận và quét tuyến tính.

**Dùng cận m tối đa cho đa đồ thị.** Giới hạn \(V(V-1)/2\) hoặc \(V(V-1)\) không tính số cạnh song song tùy ý.

**Nhầm số cạnh với tổng bậc.** Đồ thị vô hướng lưu mỗi cạnh trong hai danh sách láng giềng, nên tổng số mục là 2E; đồ thị có hướng lưu cạnh đi ra tổng cộng E mục.

**Quên hệ số và đơn vị trong ước lượng bộ nhớ.** O(V²) ô có thể là một bit, một byte hoặc một số nguyên 8 byte; bậc tiệm cận giống nhau nhưng dung lượng thực tế khác lớn.

**Dùng benchmark một mật độ để kết luận cho mọi mật độ.** Cần đo cả đồ thị thưa, trung gian và dày nếu ứng dụng có thể gặp tất cả các loại.

## 14. Quy trình phân tích theo mật độ

Khi gặp một thuật toán đồ thị, hãy thực hiện:

1. **Nêu mô hình đồ thị:** đơn hay đa đồ thị, có hướng hay vô hướng, có khuyên không.
2. **Đặt tham số:** n là số đỉnh, m là số cạnh.
3. **Xác định giới hạn m:** với đồ thị đơn vô hướng không khuyên, m ≤ n(n−1)/2; với đồ thị đơn có hướng không khuyên, m ≤ n(n−1).
4. **Xác định họ đầu vào:** cây, bậc bị chặn, phẳng, thưa tổng quát, trung gian hay dày.
5. **Viết cận hai tham số:** giữ n và m trong công thức ban đầu.
6. **Thay quan hệ m theo n:** chỉ sau khi có giả định hoặc chứng minh về mật độ.
7. **Kiểm tra hướng đơn điệu:** bảo đảm phép thay tạo cận trên hoặc dưới đúng chiều.
8. **Phân biệt O với Θ:** cận trên tổng quát không tự tạo cận chặt.
9. **Tính cả biểu diễn:** danh sách kề O(n+m), ma trận Θ(n²).
10. **Xét thao tác chủ đạo:** duyệt cạnh, kiểm tra cạnh, cập nhật hoặc quét mọi cặp đỉnh.
11. **Benchmark nhiều mật độ:** kiểm soát n, m và phân bố bậc.
12. **Báo cáo giả định:** ghi rõ loại đồ thị, cấu trúc dữ liệu và mô hình chi phí.

### 14.1. Bảng quyết định nhanh

| Dữ kiện về đồ thị | Thay m bằng | Ví dụ cận O(n+m) |
|---|---:|---:|
| Cây | n−1 | O(n) |
| Bậc bị chặn | O(n) | O(n) |
| Đồ thị phẳng đơn | O(n) | O(n) |
| Mật độ trung gian m = Θ(n^{3/2}) | n^{3/2} | O(n^{3/2}) |
| Đồ thị dày m = Θ(n²) | n² | O(n²) |
| Đồ thị đơn bất kỳ, chỉ biết giới hạn tối đa | O(n²) | O(n²) |
| Đa đồ thị không giới hạn cạnh song song | Không có cận chỉ theo n | Giữ m trong công thức |

## 15. Bài tập tự kiểm tra

**Bài 1.** Một đồ thị đơn vô hướng có n đỉnh, không có khuyên. Hãy xác định số cạnh tối đa.

**Bài 2.** Vì sao một cây có n đỉnh là đồ thị thưa và BFS bằng danh sách kề chạy O(n)?

**Bài 3.** Thuật toán có thời gian O(n+m). Nếu chỉ biết đồ thị đơn, có thể suy ra cận nào chỉ theo n?

**Bài 4.** Nếu m = Θ(n²), biểu thức O(n+m) rút gọn thành cận nào?

**Bài 5.** Một họ đồ thị có m = Θ(n^{3/2}). Vì sao ghi O(n²) cho thuật toán O(n+m) là đúng nhưng lỏng?

**Bài 6.** Tại sao không thể dùng m = O(n²) cho một đa đồ thị có số cạnh song song không bị chặn?

**Bài 7.** BFS dùng ma trận kề có thời gian Θ(n²) khi duyệt toàn bộ đồ thị ngay cả khi đồ thị không có cạnh. Giải thích.

**Bài 8.** Một thuật toán có thời gian O(m log n). Hãy suy ra cận theo n cho đồ thị đơn dày m = Θ(n²).

**Bài 9.** Vì sao hai đồ thị có cùng n và m vẫn có thể cho thời gian đo khác nhau?

**Bài 10.** Khi nào nên giữ cả n và m trong kết quả thay vì chỉ ghi n?

**Bài 11.** Đồ thị đơn có hướng không khuyên có tối đa bao nhiêu cạnh?

**Bài 12.** Một benchmark chỉ đo đồ thị thưa. Vì sao chưa đủ để kết luận hiệu năng trên đồ thị dày?

### Gợi ý đáp án

1. Có một cạnh cho mỗi cặp đỉnh khác nhau, nên \(m_{\max}=\binom n2=n(n-1)/2\).
2. Cây có đúng n−1 cạnh. BFS xử lý n đỉnh và quét tổng cộng 2(n−1) mục láng giềng trong danh sách kề, nên O(n).
3. Vì m = O(n²), suy ra O(n²). Đây là cận trên tổng quát cho đồ thị đơn.
4. O(n²), vì n² chi phối n.
5. Cận thực tế theo họ đồ thị là O(n^{3/2}); O(n²) vẫn là cận trên nhưng không phản ánh tốc độ tăng tốt nhất có thể suy ra.
6. Có thể thêm tùy ý nhiều cạnh song song giữa cùng một cặp đỉnh, nên m không bị chặn bởi số cặp đỉnh.
7. Ma trận có n² ô. Khi mở rộng mỗi đỉnh, BFS quét cả hàng n ô để tìm láng giềng; nếu duyệt mọi đỉnh, tổng là n² lần kiểm tra.
8. Với m = Θ(n²), \(\log m=\Theta(\log n)\), nên O(m log n) = O(n² log n).
9. Phân bố bậc, số thành phần, cache locality, vị trí các cạnh và số đỉnh đạt tới có thể khác nhau.
10. Khi thuật toán phụ thuộc trực tiếp số cạnh, khi mật độ thay đổi hoặc khi muốn so sánh đồ thị thưa và dày.
11. Mỗi cặp có thứ tự u khác v có thể tạo một cạnh, nên tối đa n(n−1).
12. Đồ thị dày có số cạnh cùng bậc n²; số lần duyệt, bộ nhớ và cache behavior có thể khác hẳn. Cần benchmark riêng mật độ dày.

## Kết luận

Đồ thị thưa và đồ thị dày khác nhau ở tốc độ tăng của số cạnh m so với bình phương số đỉnh n. Với đồ thị đơn, m = O(n²), nên một cận có chứa m có thể được viết lại chỉ theo n. Tuy nhiên, thay m bằng n² thường chỉ tạo cận trên tổng quát; trên cây, đồ thị phẳng hoặc đồ thị bậc bị chặn, cận theo m có thể cho kết quả tuyến tính tốt hơn nhiều.

Hãy giữ n và m trong công thức ban đầu, xác định mô hình đồ thị và mật độ, rồi mới thay m bằng quan hệ phù hợp. Kiểm tra giả định đồ thị đơn trước khi dùng giới hạn n², phân biệt cận O với cận Θ và tính cả chi phí biểu diễn. Cách phân tích này giúp đánh giá đúng thuật toán trên đồ thị thưa, trung gian và dày, đồng thời tránh làm mất thông tin khi rút gọn độ phức tạp.
