# Ký hiệu tiệm cận với nhiều tham số

Nhiều thuật toán xử lý đầu vào có hơn một kích thước độc lập. Một thuật toán trên đồ thị phụ thuộc vào số đỉnh \(V\) và số cạnh \(E\); thuật toán trên ma trận chữ nhật phụ thuộc vào số hàng \(n\) và số cột \(m\); một dịch vụ tìm kiếm có thể phụ thuộc vào số bản ghi \(n\) và số truy vấn \(q\). Nếu gộp tất cả thành một biến mà không nêu quan hệ giữa chúng, ta có thể làm mất thông tin quan trọng về chi phí.

Ký hiệu tiệm cận với nhiều tham số cho phép mô tả thời gian và bộ nhớ theo từng đại lượng độc lập. Bài học này trình bày cách đọc và chứng minh các cận \(O\), \(\Omega\), \(\Theta\), \(o\), \(\omega\) cho hàm nhiều biến; cách xác định miền đầu vào hợp lệ; và cách rút gọn biểu thức khi có quan hệ đã biết giữa các tham số.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, mục tiêu là đánh giá thuật toán theo quy mô dữ liệu thực tế. Việc giữ riêng các tham số như \(V,E,n,m,q\) giúp ta nhận ra thuật toán tốn chi phí ở phần nào, so sánh dữ liệu thưa với dữ liệu dày, và tránh kết luận sai khi một tham số tăng nhanh hơn tham số còn lại.

## 1. Vì sao cần nhiều tham số?

Kích thước đầu vào không phải lúc nào cũng được mô tả đầy đủ bằng một số \(n\). Một thể hiện bài toán có thể chứa nhiều thành phần mà kích thước thay đổi độc lập.

| Bài toán hoặc cấu trúc | Các tham số thường dùng | Ý nghĩa |
|---|---|---|
| Đồ thị | \(V,E\) | Số đỉnh và số cạnh |
| Ma trận chữ nhật | \(n,m\) | Số hàng và số cột |
| Tìm kiếm nhiều truy vấn | \(n,q\) | Số phần tử dữ liệu và số truy vấn |
| Chuỗi có độ dài thay đổi | \(n,L\) | Số chuỗi và độ dài tối đa hoặc tổng độ dài |
| Dữ liệu nén | \(m,N\) | Kích thước biểu diễn nén và kích thước sau giải nén |
| Thuật toán trên số lớn | \(n,b\) | Số toán hạng và số bit mỗi toán hạng |

Ví dụ, hai đồ thị có cùng \(V=10.000\) đỉnh nhưng số cạnh có thể rất khác. Một đồ thị thưa có số cạnh tỷ lệ với \(V\), trong khi đồ thị dày có thể có số cạnh tỷ lệ với \(V^2\). Nếu chỉ ghi chi phí theo \(V\), ta không còn thấy sự khác biệt này.

Tương tự, ma trận \(100\times 10.000\) và ma trận \(1.000\times 1.000\) có cùng số ô nhưng hình dạng khác nhau. Với một phép toán xử lý theo từng hàng hoặc từng cột, việc giữ riêng \(n\) và \(m\) có thể giúp mô tả chính xác hơn.

## 2. Hàm chi phí nhiều biến

Với một tham số, ta thường viết \(T(n)\). Khi có hai tham số độc lập, ta viết:

\[
T(n,m)
\]

Với ba tham số:

\[
T(n,m,q)
\]

Mỗi tham số mô tả một khía cạnh của đầu vào. Hàm chi phí nhận một bộ giá trị tham số và trả về số thao tác, thời gian hoặc lượng bộ nhớ theo mô hình đang xét.

Ví dụ:

\[
T(n,m)=3nm+4n+2m+7
\]

Biểu thức này có thể mô tả một thuật toán cần xử lý mọi cặp giữa \(n\) phần tử và \(m\) phần tử, đồng thời thực hiện thêm hai lượt duyệt tuyến tính.

Khi phân tích, cần giữ nguyên các biến cho đến khi biết quan hệ giữa chúng. Không tự thay \(m=n\), \(m\leq n\) hoặc \(m=O(n)\) nếu đề bài và cấu trúc dữ liệu không bảo đảm điều đó.

### Tham số độc lập và tham số có ràng buộc

Hai tham số có thể độc lập, hoặc có quan hệ do định nghĩa bài toán.

- Với ma trận chữ nhật, \(n\) và \(m\) thường có thể thay đổi độc lập.
- Với đồ thị đơn vô hướng có \(V\) đỉnh, số cạnh thỏa \(0\leq E\leq V(V-1)/2\).
- Với cây có \(V\) đỉnh, số cạnh luôn là \(E=V-1\).
- Với \(q\) truy vấn trên tập dữ liệu có \(n\) phần tử, không có ràng buộc tổng quát nào buộc \(q\) phải bằng hoặc nhỏ hơn \(n\).

Miền các bộ tham số có thể xuất hiện được gọi là miền đầu vào hợp lệ. Các kết luận tiệm cận phải đúng trên miền này. Nếu bỏ qua ràng buộc, ta có thể chứng minh một cận yếu hơn cần thiết hoặc dùng một phép rút gọn không hợp lệ.

## 3. Định nghĩa \(O\), \(\Omega\), \(\Theta\) cho hai tham số

Giả sử \(f(n,m)\) và \(g(n,m)\) không âm trên miền đầu vào đang xét. Ta nói:

\[
f(n,m)=O(g(n,m))
\]

nếu tồn tại các hằng số \(C>0\), \(n_0\), \(m_0\) sao cho:

\[
0\leq f(n,m)\leq Cg(n,m)
\]

với mọi cặp \((n,m)\) hợp lệ thỏa \(n\geq n_0\) và \(m\geq m_0\).

Điểm quan trọng là **một hằng số \(C\) phải dùng chung cho mọi cặp tham số trong miền đang xét**. \(C\) không được tăng theo \(n\) hoặc \(m\).

Tương tự:

\[
f(n,m)=\Omega(g(n,m))
\]

nếu tồn tại \(c>0\), \(n_0\), \(m_0\) sao cho:

\[
f(n,m)\geq cg(n,m)
\]

trên phần miền hợp lệ tương ứng.

Ta có:

\[
f(n,m)=\Theta(g(n,m))
\]

khi đồng thời \(f(n,m)=O(g(n,m))\) và \(f(n,m)=\Omega(g(n,m))\). Khi đó, hai hàm có cùng bậc tăng trưởng trên miền tham số đang xét.

Các định nghĩa này mở rộng trực tiếp từ một biến sang nhiều biến. Sự khác biệt nằm ở việc phải nêu rõ miền đầu vào và cách các tham số được phép tăng.

Định nghĩa với các ngưỡng riêng \(n_0,m_0\) ở trên dùng cách hiểu **cả hai tham số cùng đủ lớn**: ta xét mọi cặp hợp lệ nằm trong miền \(n\geq n_0,\ m\geq m_0\). Nếu muốn bao gồm cả trường hợp một tham số vẫn nhỏ trong khi tham số khác tăng, có thể chọn miền theo tổng kích thước, chẳng hạn yêu cầu \(n+m\geq N_0\), rồi phát biểu cận trên cho mọi cặp hợp lệ trong miền đó. Đây là hai cách xét khác nhau; cần nói rõ cách nào đang dùng.

Một lựa chọn khác là cố định một tham số, ví dụ \(m=m^\star\), rồi cho \(n\) tăng. Khi đó ta đang phân tích một lát cắt của hàm nhiều biến; hằng số trong cận theo \(n\) có thể phụ thuộc vào \(m^\star\). Không được tự động chuyển kết quả trên lát cắt này thành cận đồng nhất cho mọi \(m\).

### Ví dụ chứng minh một cận hai biến

Xét:

\[
f(n,m)=3nm+4n+2m+7
\]

Trên miền \(n,m\geq 1\), ta có:

\[
n\leq nm,\qquad m\leq nm,\qquad 1\leq nm
\]

Do đó:

\[
f(n,m)\leq 3nm+4nm+2nm+7nm=16nm
\]

Mặt khác:

\[
f(n,m)\geq 3nm
\]

Vì vậy:

\[
f(n,m)=\Theta(nm),\qquad n,m\geq 1
\]

Kết luận này phụ thuộc vào miền \(n,m\geq 1\). Nếu cho phép \(m=0\), biểu thức trở thành \(4n+7\), trong khi \(nm=0\), nên không thể dùng cận \(\Theta(nm)\) trên toàn miền có \(m=0\).

## 4. Ký hiệu \(o\) và \(\omega\) trong nhiều biến

Ngoài cận trên, cận dưới và cận chặt, ta còn dùng các quan hệ tiệm cận chặt:

\[
f(n,m)=o(g(n,m))
\]

nếu \(g(n,m)>0\) trên phần miền đủ lớn và tỉ số \(f(n,m)/g(n,m)\) tiến về 0 khi các tham số tăng theo miền đang xét. Với quy ước cả hai tham số cùng tăng, điều này có nghĩa là với mọi \(\varepsilon>0\), tồn tại \(n_0,m_0\) sao cho \(f(n,m)/g(n,m)<\varepsilon\) trên mọi cặp hợp lệ có \(n\geq n_0\), \(m\geq m_0\).

Tương tự, nếu \(g(n,m)>0\) trên phần miền đủ lớn:

\[
f(n,m)=\omega(g(n,m))
\]

nếu tỉ số \(f(n,m)/g(n,m)\) tiến đến \(+\infty\).

Ví dụ, với \(n,m\geq 1\), đặt:

\[
f(n,m)=n+m,\qquad g(n,m)=nm
\]

Ta có:

\[
\frac{n+m}{nm}=\frac{1}{n}+\frac{1}{m}
\]

Nếu cả \(n\) và \(m\) cùng tiến tới vô hạn, tỉ số tiến về 0. Vì vậy:

\[
n+m=o(nm)
\]

trên miền mà cả hai tham số cùng tăng không giới hạn.

Tuy nhiên, nếu chỉ \(n\to\infty\) còn \(m=1\), tỉ số trở thành \(1+1/n\), tiến về 1 chứ không tiến về 0. Điều này cho thấy một phát biểu về giới hạn nhiều biến phải nói rõ hướng hoặc miền mà các tham số tiến tới vô hạn.

## 5. Không được để hằng số phụ thuộc vào tham số chưa cố định

Một lỗi thường gặp là phân tích từng tham số riêng lẻ rồi dùng kết quả đó như một cận đồng nhất.

Xét:

\[
f(n,m)=mn
\]

Nếu giữ \(m\) cố định, ta có thể viết \(f(n,m)=O(n)\), với hằng số ẩn bằng \(m\). Nhưng nếu \(m\) cũng được phép tăng tùy ý, không tồn tại một hằng số \(C\) cố định sao cho:

\[
mn\leq Cn
\]

với mọi \(m\). Muốn bất đẳng thức đúng, cần \(m\leq C\), tức phải có giới hạn trên cố định cho \(m\).

Vì vậy, trên miền \(n,m\geq 1\), cách mô tả đồng nhất là:

\[
f(n,m)=\Theta(nm)
\]

Ta có thể viết \(O(n)\) theo \(n\) khi nói rõ \(m\) được giữ cố định, hoặc khi biết \(m\) bị chặn bởi một hằng số. Nếu không, cận đó bỏ sót một phần quan trọng của quy mô đầu vào.

### Ba cách phát biểu cần phân biệt

- **Cận đồng nhất nhiều biến:** một hằng số dùng được cho mọi giá trị tham số hợp lệ đủ lớn.
- **Cận khi cố định một tham số:** hằng số có thể phụ thuộc vào giá trị tham số được giữ cố định.
- **Cận theo một quan hệ tăng trưởng:** tham số được ràng buộc, chẳng hạn \(m\leq n\) hoặc \(m=n^2\), và kết quả được xét trên miền đó.

Khi viết báo cáo, nên nêu rõ đang dùng cách hiểu nào.

## 6. Giữ riêng tham số khi đếm vòng lặp

Cách trực tiếp nhất để tạo hàm nhiều biến là đếm số lần thực hiện từng vòng lặp.

### Hai vòng lặp độc lập

~~~python
def separate_loops(n, m):
    total = 0

    for i in range(n):
        total += 1

    for j in range(m):
        total += 1

    return total
~~~

Vòng đầu thực hiện \(n\) lần, vòng sau thực hiện \(m\) lần. Tổng số thao tác là:

\[
T(n,m)=c_1n+c_2m+c_0
\]

với các hằng số dương. Trên miền \(n,m\geq 1\):

\[
T(n,m)=\Theta(n+m)
\]

Không thể rút gọn thành \(\Theta(n)\) nếu không có giả định \(m=O(n)\). Nếu \(m\) lớn hơn \(n\) rất nhiều, vòng thứ hai có thể chi phối.

### Hai vòng lặp lồng nhau

~~~python
def nested_loops(n, m):
    total = 0

    for i in range(n):
        for j in range(m):
            total += 1

    return total
~~~

Vòng trong chạy \(m\) lần cho mỗi lượt của vòng ngoài. Tổng số lượt là:

\[
T(n,m)=\Theta(nm)
\]

Nếu \(n=100\) và \(m=10.000\), thuật toán thực hiện số thao tác tỷ lệ với một triệu. Nếu đổi thành \(n=10.000\), \(m=100\), tích vẫn bằng một triệu. Nhưng hai kích thước riêng vẫn quan trọng nếu chi phí mỗi lượt hoặc cách lưu dữ liệu phụ thuộc vào một chiều cụ thể.

### Vòng lặp có phần việc tuyến tính và phần việc theo cặp

~~~python
def mixed_work(n, m):
    total = 0

    for i in range(n):
        total += 1

    for i in range(n):
        for j in range(m):
            total += 1

    return total
~~~

Ta có:

\[
T(n,m)=\Theta(n+nm)
\]

Nếu \(m\geq 1\), thì \(n\leq nm\), nên biểu thức rút gọn thành \(\Theta(nm)\). Nếu \(m\) có thể bằng 0, phần \(n\) vẫn tồn tại và không thể bỏ đi. Đây là ví dụ cho thấy điều kiện trên tham số quyết định phép rút gọn.

## 7. Ví dụ đồ thị: số đỉnh và số cạnh

Đồ thị là ví dụ điển hình của phân tích nhiều tham số. Gọi:

- \(V\): số đỉnh.
- \(E\): số cạnh.

Với biểu diễn danh sách kề, duyệt BFS hoặc DFS toàn bộ đồ thị cần khởi tạo/đánh dấu các đỉnh và duyệt các danh sách cạnh. Thời gian là:

Ví dụ mã dưới đây giả sử cấu trúc danh sách kề có một mục cho mọi đỉnh, kể cả đỉnh cô lập.

\[
T(V,E)=O(V+E)
\]

Nếu duyệt toàn bộ đồ thị, khởi tạo mảng trạng thái thường tốn \(\Theta(V)\), còn mỗi cạnh được xem xét một số lần hằng số, nên tổng thời gian là \(\Theta(V+E)\) theo cách cài đặt phổ biến.

~~~python
from collections import deque

def bfs_all(adjacency):
    visited = set()
    order = []

    for start in adjacency:
        if start in visited:
            continue

        queue = deque([start])
        visited.add(start)

        while queue:
            vertex = queue.popleft()
            order.append(vertex)

            for neighbor in adjacency[vertex]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)

    return order
~~~

Nếu chỉ chạy BFS từ một đỉnh nguồn, số đỉnh và cạnh thực sự được thăm có thể nhỏ hơn toàn đồ thị. Cận chính xác hơn có thể viết theo \(V_r,E_r\), là số đỉnh và cạnh trong phần được duyệt; cận trên đơn giản vẫn là \(O(V+E)\).

### Vì sao không chỉ viết \(O(V^2)\)?

Với đồ thị đơn, \(E=O(V^2)\), nên:

\[
V+E=O(V^2)
\]

Cụ thể, thời gian BFS \(O(V+E)\) cũng có cận trên \(O(V^2)\) trên miền đồ thị đơn. Cận \(O(V^2)\) đúng nhưng có thể quá thô. Với đồ thị thưa có \(E=O(V)\), BFS theo danh sách kề chạy tuyến tính theo \(V\), trong khi \(V^2\) lớn hơn nhiều. Giữ riêng \(E\) thể hiện được lợi thế của biểu diễn danh sách kề.

Với biểu diễn ma trận kề, để tìm các đỉnh kề của một đỉnh, thuật toán phải quét cả hàng gồm \(V\) ô. Khi duyệt \(V\) đỉnh, thời gian thường là:

\[
T(V,E)=\Theta(V^2)
\]

trong mô hình quét ma trận, kể cả khi đồ thị có ít cạnh. Do đó, cấu trúc dữ liệu và cách biểu diễn ảnh hưởng trực tiếp đến hàm chi phí nhiều tham số.

### Ràng buộc giữa \(V\) và \(E\)

Với đồ thị đơn vô hướng:

\[
0\leq E\leq \frac{V(V-1)}{2}
\]

Với cây:

\[
E=V-1
\]

Với đồ thị liên thông đơn vô hướng có ít nhất hai đỉnh:

\[
V-1\leq E\leq \frac{V(V-1)}{2}
\]

Trên miền cây, \(V+E=\Theta(V)\). Trên miền đồ thị liên thông, \(V+E=\Theta(E)\). Nhưng với đồ thị tổng quát có thể có nhiều đỉnh cô lập, không thể mặc định \(V=O(E)\).

## 8. Ví dụ ma trận chữ nhật: số hàng và số cột

Xét ma trận \(A\) có \(n\) hàng và \(m\) cột. Số phần tử là \(nm\). Nếu thuật toán đọc hoặc xử lý mỗi ô đúng một lần, thời gian là:

\[
T(n,m)=\Theta(nm)
\]

và nếu lưu toàn bộ ma trận, bộ nhớ cần \(\Theta(nm)\) phần tử.

~~~python
def sum_matrix(matrix, n, m):
    total = 0

    for row in range(n):
        for col in range(m):
            total += matrix[row][col]

    return total
~~~

Không nên tự giả định ma trận vuông. Nếu \(n=m\), ta có thể thay \(nm\) bằng \(n^2\). Nếu ma trận có 20 hàng và 1.000.000 cột, dùng \(n^2\) sẽ mô tả sai quy mô công việc.

Nếu chỉ biết \(n\leq m\), ta có thể dùng quan hệ đó để suy ra:

\[
nm\leq m^2
\]

và do đó \(O(nm)\) cũng là \(O(m^2)\). Nhưng \(O(nm)\) vẫn là mô tả chi tiết hơn vì nó giữ lại kích thước thực của cả hai chiều.

## 9. Ví dụ tiền xử lý và nhiều truy vấn

Một hệ thống có \(n\) bản ghi và nhận \(q\) truy vấn. Giả sử ta xây dựng bảng băm từ các bản ghi một lần, rồi mỗi truy vấn tra cứu một khóa. Với giả định thời gian kỳ vọng hằng số cho thao tác bảng băm:

\[
T(n,q)=O(n+q)
\]

Phần \(n\) là chi phí xây dựng chỉ mục, phần \(q\) là chi phí phục vụ các truy vấn.

Nếu dùng tìm kiếm tuyến tính cho từng truy vấn, thời gian có thể là:

\[
T(n,q)=O(nq)
\]

Hai công thức mô tả hai chiến lược khác nhau. Nếu chỉ viết theo \(n\), ta không thấy chi phí tăng theo số truy vấn. Nếu chỉ viết theo \(q\), ta không thấy chi phí xây dựng chỉ mục.

Nếu \(q\leq n\), có thể suy ra \(n+q=O(n)\). Nếu \(q\) lớn hơn \(n\) nhiều lần, cận \(O(n+q)\) cho thấy phần phục vụ truy vấn chi phối. Việc rút gọn chỉ hợp lệ khi điều kiện về \(q\) được bảo đảm.

## 10. Rút gọn biểu thức khi biết quan hệ giữa các tham số

Giữ riêng tham số là bước đầu. Sau đó, nếu bài toán có ràng buộc đã biết, ta có thể rút gọn để đưa ra cận phù hợp hơn.

| Quan hệ đã biết | Phép rút gọn có thể dùng | Ví dụ |
|---|---|---|
| \(m=O(n)\) | \(n+m=O(n)\) | Số truy vấn không vượt quá một bội số của số bản ghi |
| \(n=O(m)\) | \(n+m=O(m)\) | Số hàng không lớn hơn một bội số của số cột |
| \(m=\Theta(n)\) | \(nm=\Theta(n^2)\) | Ma trận có hai chiều cùng bậc |
| \(m=O(n^2)\) | \(n+m=O(n^2)\) | Đồ thị đơn có \(E=O(V^2)\) |
| \(m=n-1\) | \(n+m=\Theta(n)\) | Số cạnh của cây |
| \(m=n^2\) | \(nm=n^3\) | Một thuật toán lồng vòng theo hai kích thước có quan hệ này |

Các quan hệ phải xuất phát từ định nghĩa bài toán, ràng buộc đầu vào hoặc một giả định được công bố. Không được dùng một quan hệ thường gặp như thể nó luôn đúng.

### Cùng một hàm, các đường tăng khác nhau

Xét:

\[
T(n,m)=nm+n+m
\]

Trên miền \(n,m\geq 1\), ta có \(T(n,m)=\Theta(nm)\). Nhưng khi xét các cách tăng cụ thể:

- Nếu \(m=1\), thì \(T(n,1)=2n+1=\Theta(n)\).
- Nếu \(m=n\), thì \(T(n,n)=n^2+2n=\Theta(n^2)\).
- Nếu \(m=n^2\), thì \(T(n,n^2)=n^3+n^2+n=\Theta(n^3)\).

Các kết quả theo đường tăng không mâu thuẫn với cận nhiều biến. Chúng mô tả hành vi của cùng hàm trên các họ đầu vào cụ thể.

## 11. So sánh hai thuật toán với nhiều tham số

Khi so sánh hai thuật toán, cần dùng cùng các tham số và cùng miền đầu vào.

Giả sử:

\[
T_A(n,m)=5(n+m)
\]

\[
T_B(n,m)=nm
\]

Thuật toán A có thời gian tuyến tính theo tổng hai kích thước. Thuật toán B xử lý mọi cặp giữa hai tập.

- Nếu \(n=m=t\), A là \(\Theta(t)\), B là \(\Theta(t^2)\).
- Nếu \(n=t\), \(m=1\), cả hai là \(\Theta(t)\).
- Nếu \(n=1\), \(m=t\), cả hai cũng là \(\Theta(t)\).
- Nếu \(n,m\) đều lớn, tích \(nm\) tăng nhanh hơn tổng \(n+m\).

Không có một kết luận duy nhất về mọi đường tăng nếu chỉ nói thuật toán nào “nhanh hơn” mà không nêu cách các tham số thay đổi. Có thể kết luận B có cận tăng trưởng cao hơn trên miền cả \(n,m\to\infty\), nhưng ở những miền một tham số bị chặn, hai thuật toán có thể cùng bậc.

### So sánh theo miền sử dụng

Trong ứng dụng, miền dữ liệu thường có đặc điểm cụ thể. Ví dụ:

- Đồ thị mạng xã hội có thể rất lớn nhưng tương đối thưa.
- Một ma trận đặc trưng có thể có số cột lớn hơn nhiều số hàng.
- Một hệ thống truy vấn có thể nhận \(q\) lớn hơn nhiều số bản ghi do dữ liệu được tra cứu lặp lại.

Phân tích nên phản ánh miền sử dụng đó. Nếu không có thông tin về miền, giữ biểu thức nhiều biến là cách trình bày an toàn và giàu thông tin hơn.

## 12. Cận trên, cận dưới và trường hợp phân tích

Ký hiệu tiệm cận với nhiều tham số vẫn phải gắn với loại phân tích đang thực hiện.

- **Trường hợp xấu nhất:** lấy chi phí lớn nhất trên mọi đầu vào hợp lệ có các tham số đã cho.
- **Trường hợp tốt nhất:** lấy chi phí nhỏ nhất trong nhóm đầu vào tương ứng.
- **Trường hợp trung bình:** lấy kỳ vọng theo một phân phối đầu vào đã xác định.
- **Chi phí khấu hao:** đánh giá tổng chi phí của một chuỗi thao tác và phân bổ cho mỗi thao tác.

Ví dụ, một thuật toán có thể có cận xấu nhất \(O(nm)\), nhưng nếu một điều kiện cho phép dừng sớm, trường hợp tốt nhất có thể là \(O(n+m)\). Khi viết \(T(n,m)\), cần nói rõ đó là hàm thời gian xấu nhất, kỳ vọng hay một đại lượng khác.

Với thuật toán ngẫu nhiên, nếu thời gian kỳ vọng được viết \(O(n+m)\), cần nêu kỳ vọng lấy theo lựa chọn ngẫu nhiên nào hoặc theo phân phối đầu vào nào. Không nên bỏ qua giả định xác suất chỉ vì biểu thức có nhiều tham số.

## 13. Bộ nhớ với nhiều tham số

Phân tích bộ nhớ cũng có thể phụ thuộc nhiều kích thước.

Ví dụ, một thuật toán tạo ma trận kết quả \(n\times m\) cần:

\[
S(n,m)=\Theta(nm)
\]

Nếu thuật toán chỉ giữ một hàng tạm thời có \(m\) phần tử, bộ nhớ phụ có thể là \(O(m)\). Nếu đổi hướng duyệt để giữ một cột tạm thời, bộ nhớ có thể là \(O(n)\), tùy thuộc vào phép tính và cách tổ chức dữ liệu.

Với đồ thị danh sách kề, bộ nhớ lưu đồ thị thường là \(O(V+E)\). Với ma trận kề, bộ nhớ là \(O(V^2)\). Hai cách biểu diễn có thể lưu cùng một đồ thị nhưng có mức sử dụng bộ nhớ khác nhau, đặc biệt khi đồ thị thưa.

Khi báo cáo không gian, hãy ghi rõ:

- Tổng bộ nhớ hay bộ nhớ phụ.
- Có tính vùng chứa đầu vào hay không.
- Mỗi tham số đại diện cho dữ liệu nào.
- Có tính ngăn xếp đệ quy, bộ đệm, bảng băm và cấu trúc phụ trợ không.

## 14. Quy trình phân tích một thuật toán nhiều tham số

Có thể dùng quy trình sau cho mỗi bài toán:

1. **Liệt kê kích thước độc lập:** ghi rõ số phần tử, số cạnh, số truy vấn, số hàng, số cột, độ dài chuỗi hoặc số bit.
2. **Xác định miền hợp lệ:** nêu các tham số có thể thay đổi độc lập và các ràng buộc giữa chúng.
3. **Đếm thao tác theo từng tham số:** phân tích vòng lặp, lời gọi hàm, truy cập cấu trúc dữ liệu và phép toán.
4. **Viết hàm chi phí nhiều biến:** giữ các tham số riêng, chẳng hạn \(T(V,E)\) hoặc \(T(n,m,q)\).
5. **Chọn loại cận:** xác định đang cần cận trên, cận dưới, cận chặt, trường hợp xấu nhất hay kỳ vọng.
6. **Chứng minh trên miền đã nêu:** dùng một hằng số không phụ thuộc vào các tham số đang tăng.
7. **Rút gọn có điều kiện:** chỉ thay \(m\) bằng \(n\), hoặc gộp \(n+m\), khi có quan hệ đã được bảo đảm.
8. **Diễn giải theo dữ liệu thực tế:** chỉ ra tham số nào có thể chi phối và điều gì xảy ra khi dữ liệu thưa, dày, rộng hoặc nhiều truy vấn.

Một báo cáo tốt có thể viết:

> Với đồ thị có \(V\) đỉnh và \(E\) cạnh, thuật toán dùng danh sách kề và duyệt toàn bộ các thành phần liên thông. Mỗi đỉnh được đưa vào hàng đợi tối đa một lần và mỗi danh sách cạnh được quét một số lần hằng số. Do đó thời gian là \(O(V+E)\), bộ nhớ phụ là \(O(V)\) cho trạng thái duyệt và hàng đợi. Cận thời gian được giữ theo cả hai tham số vì đồ thị có thể thưa hoặc dày.

## 15. Những nhầm lẫn thường gặp

- **Gộp tham số quá sớm:** thay \(n,m\) bằng một biến khi chưa có quan hệ giữa chúng có thể che mất cấu trúc chi phí.
- **Cho rằng \(m\leq n\) luôn đúng:** chỉ dùng quan hệ này nếu đề bài hoặc cấu trúc dữ liệu bảo đảm.
- **Để hằng số phụ thuộc vào tham số:** một cận đúng khi cố định \(m\) chưa chắc là cận đồng nhất khi \(m\) cũng tăng.
- **Nhầm cận đúng với cận chặt:** BFS \(O(V^2)\) là đúng trong một số mô hình nhưng thường kém thông tin hơn \(O(V+E)\) với danh sách kề.
- **Không nêu miền tham số:** kết luận \(\Theta(nm)\) có thể sai nếu một tham số được phép bằng 0 hoặc miền dữ liệu có ràng buộc khác.
- **So sánh hai thuật toán trên các giả định khác nhau:** phải giữ cùng cách đo kích thước đầu vào và cùng miền hợp lệ.
- **Chỉ xét thời gian:** bộ nhớ cũng có thể phụ thuộc riêng vào từng tham số và ảnh hưởng đến khả năng mở rộng.
- **Nhầm cận theo một đường tăng với cận nhiều biến:** kết quả khi \(m=n\) không tự động đúng cho mọi cặp \(n,m\).

## 16. Tự kiểm tra

**Câu 1.** Một thuật toán có hai vòng lặp độc lập, một vòng chạy \(n\) lần và vòng kia chạy \(m\) lần. Độ phức tạp là gì?

Đáp án: \(\Theta(n+m)\), nếu mỗi lượt có chi phí hằng số.

**Câu 2.** Hai vòng lặp lồng nhau, vòng ngoài chạy \(n\) lần và vòng trong chạy \(m\) lần. Độ phức tạp là gì?

Đáp án: \(\Theta(nm)\), nếu phần thân mỗi lượt có chi phí hằng số.

**Câu 3.** Có thể kết luận \(n+m=\Theta(n)\) không?

Đáp án: chỉ khi có thêm giả định như \(m=O(n)\). Nếu \(n,m\) độc lập, kết luận này không đúng trên toàn miền.

**Câu 4.** BFS trên đồ thị dùng danh sách kề có cận thời gian nào theo số đỉnh và số cạnh?

Đáp án: \(O(V+E)\) cho một lượt duyệt toàn bộ đồ thị; nếu phân tích chính xác số phần được thăm, có thể dùng \(O(V_r+E_r)\).

**Câu 5.** Nếu \(f(n,m)=mn\), có thể viết \(O(n)\) không?

Đáp án: có khi giữ \(m\) cố định, với hằng số phụ thuộc \(m\). Không thể dùng một hằng số chung cho mọi \(m\) không bị chặn. Cận đồng nhất là \(\Theta(nm)\).

**Câu 6.** Với \(T(n,m)=nm+n+m\), nếu \(m=n^2\), thời gian theo \(n\) là bao nhiêu?

Đáp án: \(T(n,n^2)=n^3+n^2+n=\Theta(n^3)\).

**Câu 7.** Vì sao \(O(V+E)\) thường có ích hơn \(O(V^2)\) cho BFS trên danh sách kề?

Đáp án: \(O(V+E)\) phản ánh được số cạnh thực tế. Với đồ thị thưa, \(E\) gần tuyến tính theo \(V\), nên cận này thể hiện chi phí nhỏ hơn nhiều so với \(V^2\).

## 17. Kết nối ký hiệu nhiều tham số với mục tiêu phân tích thuật toán

Ký hiệu tiệm cận với nhiều tham số giúp mô tả đúng hình dạng của đầu vào và nguồn phát sinh chi phí. \(V\) và \(E\) cho biết đồ thị có bao nhiêu đỉnh và cạnh; \(n\) và \(m\) cho biết ma trận rộng hay cao; \(n\) và \(q\) cho biết chi phí chuẩn bị dữ liệu và phục vụ truy vấn. Giữ các tham số riêng cho đến khi có ràng buộc rõ ràng giúp kết luận vừa chính xác vừa hữu ích khi quy mô dữ liệu thay đổi.

Khi phân tích, hãy luôn công bố miền tham số, loại cận và giả định về cách các kích thước tăng. Một biểu thức như \(O(nm)\) chỉ có ý nghĩa đầy đủ khi người đọc biết \(n,m\) đại diện cho gì và chúng có thể thay đổi như thế nào. Nhờ đó, kết quả phân tích có thể được dùng để so sánh thuật toán, chọn cấu trúc dữ liệu và dự đoán hành vi trên những dạng đầu vào khác nhau.

