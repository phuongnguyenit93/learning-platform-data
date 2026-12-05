# Đếm chi phí theo số đỉnh V và số cạnh E

Khi phân tích thuật toán trên đồ thị, chỉ dùng một biến \(n\) để mô tả kích thước đầu vào thường không đủ. Một đồ thị có thể có rất nhiều đỉnh nhưng chỉ có ít cạnh, hoặc có số cạnh gần cực đại. Hai đồ thị cùng số đỉnh \(V\) nhưng khác số cạnh \(E\) có thể khiến cùng một thuật toán thực hiện số phép toán rất khác nhau.

Vì vậy, độ phức tạp của thuật toán đồ thị thường được biểu diễn theo cả \(V\) và \(E\), trong đó \(V\) là số đỉnh và \(E\) là số cạnh. Với biểu diễn danh sách kề, duyệt toàn bộ đồ thị thường có chi phí \(O(V+E)\). Với ma trận kề, việc quét láng giềng của một đỉnh cần \(O(V)\), nên duyệt toàn bộ đồ thị thường là \(O(V^2)\). Khác biệt này xuất phát từ cách biểu diễn và cách thuật toán truy cập dữ liệu.

Trong module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**, mục tiêu là phân tích thời gian và bộ nhớ dựa trên quy mô đầu vào, mô hình thao tác và cách tổ chức dữ liệu. Bài học này xác định \(V\) và \(E\), đếm chi phí theo biểu diễn danh sách kề, ma trận kề và danh sách cạnh, phân tích BFS/DFS, phân biệt đồ thị thưa và dày, đồng thời chỉ ra cách viết cận chặt chẽ cho thuật toán đồ thị.

## 1. Hai tham số kích thước của đồ thị

Một đồ thị thường được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh; số đỉnh là \(|V|\).
- \(E\) là tập cạnh; số cạnh là \(|E|\).

Trong phân tích độ phức tạp, để gọn, ta thường viết \(V\) thay cho \(|V|\) và \(E\) thay cho \(|E|\). Khi cần tránh nhầm tập hợp với số lượng, có thể viết \(n_V=|V|\) và \(m_E=|E|\).

Ví dụ, một mạng có 1.000 thiết bị và 1.500 liên kết có:

\[
V=1000,\qquad E=1500.
\]

Một mạng khác có cùng 1.000 thiết bị nhưng gần như mọi cặp thiết bị đều kết nối sẽ có số cạnh lớn hơn rất nhiều. Cùng một số đỉnh không đồng nghĩa cùng lượng dữ liệu cạnh.

Trong đồ thị có hướng, cạnh là cặp có thứ tự \((u,v)\). Trong đồ thị vô hướng, cạnh nối hai đỉnh và không phân biệt chiều. Sự khác biệt này ảnh hưởng cách lưu cạnh và các hằng số khi đếm, nhưng các cận tổng quát thường vẫn được viết theo \(V\) và \(E\).

## 2. Giới hạn số cạnh theo số đỉnh

Với đồ thị đơn, không có khuyên và không có cạnh song song:

- Đồ thị vô hướng có tối đa:

\[
E_{\max}=\frac{V(V-1)}{2}.
\]

- Đồ thị có hướng có tối đa:

\[
E_{\max}=V(V-1).
\]

Nếu cho phép khuyên, giới hạn thay đổi. Nếu cho phép cạnh song song, số cạnh có thể lớn hơn mọi hàm bậc hai cố định theo \(V\), vì số cạnh phụ thuộc cả số lần lặp cạnh trong dữ liệu.

Với đồ thị đơn, ta luôn có:

\[
E=O(V^2).
\]

Điều này hữu ích khi so sánh \(O(V+E)\) với \(O(V^2)\). Tuy nhiên, không nên tự động thay \(O(V+E)\) bằng \(O(V^2)\) nếu muốn thể hiện lợi thế trên đồ thị thưa. Biểu thức \(O(V+E)\) giữ được thông tin rằng thuật toán chỉ tỷ lệ với kích thước biểu diễn thực tế.

## 3. Đồ thị thưa và đồ thị dày

Đồ thị **thưa** (sparse) có số cạnh nhỏ so với \(V^2\). Nhiều ứng dụng có \(E=O(V)\), chẳng hạn mạng đường bộ, cây, hoặc đồ thị có số liên kết trung bình bị giới hạn.

Đồ thị **dày** (dense) có số cạnh tiến gần \(V^2\). Khi đó, nhiều cặp đỉnh có cạnh nối với nhau.

Ví dụ:

| Loại đồ thị | Số đỉnh | Số cạnh minh họa | Đặc điểm |
|---|---:|---:|---|
| Cây liên thông | \(V\) | \(V-1\) | Rất thưa |
| Đồ thị có bậc trung bình hằng số | \(V\) | \(O(V)\) | Thưa |
| Đồ thị gần đầy đủ vô hướng | \(V\) | \(\Theta(V^2)\) | Dày |
| Đồ thị đơn đầy đủ vô hướng | \(V\) | \(V(V-1)/2\) | Dày nhất |

Khi dữ liệu thưa, thuật toán \(O(V+E)\) có thể gần tuyến tính theo \(V\). Khi dữ liệu dày với \(E=\Theta(V^2)\), cận này trở thành \(O(V^2)\). Phân tích theo hai tham số giúp thấy rõ cả hai chế độ.

## 4. Biểu diễn đồ thị bằng danh sách kề

Danh sách kề lưu, với mỗi đỉnh \(u\), danh sách các đỉnh kề với \(u\). Với đồ thị có hướng, danh sách thường chứa các đỉnh \(v\) sao cho có cạnh \(u\to v\). Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) được lưu ở cả danh sách của \(u\) và \(v\).

Ví dụ đồ thị vô hướng:

~~~text
0 -- 1
|    |
2 -- 3
~~~

Danh sách kề:

~~~text
adj[0] = [1, 2]
adj[1] = [0, 3]
adj[2] = [0, 3]
adj[3] = [1, 2]
~~~

Mỗi đỉnh có một danh sách, nên việc tạo cấu trúc rỗng cho toàn bộ đỉnh cần \(O(V)\) thao tác. Mỗi cạnh vô hướng được ghi hai lần, còn mỗi cạnh có hướng được ghi một lần. Vì vậy tổng số phần tử trong các danh sách kề là:

- Đồ thị vô hướng: \(2E\).
- Đồ thị có hướng: \(E\).

Tổng bộ nhớ cho danh sách kề là \(O(V+E)\), chưa kể chi phí cố định của đối tượng danh sách hoặc con trỏ trong một ngôn ngữ cụ thể.

## 5. Biểu diễn bằng ma trận kề

Ma trận kề là mảng hai chiều \(A\) kích thước \(V\times V\). Với đồ thị không trọng số:

\[
A[u][v]=
\begin{cases}
1,&\text{nếu có cạnh }u\to v,\\
0,&\text{nếu không có cạnh.}
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
A[u][v]=A[v][u].
\]

Ma trận luôn có \(V^2\) ô, kể cả khi đồ thị có rất ít cạnh. Do đó bộ nhớ là:

\[
S_{\mathrm{matrix}}(V)=O(V^2).
\]

Kiểm tra có cạnh từ \(u\) đến \(v\) chỉ cần đọc một ô, nên thời gian là \(O(1)\). Tuy nhiên, liệt kê toàn bộ láng giềng của \(u\) phải quét cả hàng gồm \(V\) ô, tốn \(O(V)\), kể cả khi \(u\) chỉ có một láng giềng.

## 6. Biểu diễn bằng danh sách cạnh

Danh sách cạnh lưu trực tiếp từng cạnh, chẳng hạn mỗi bản ghi chứa hai đầu mút \((u,v)\), và có thể thêm trọng số \(w\).

~~~text
edges = [
    (0, 1),
    (0, 2),
    (1, 3),
    (2, 3)
]
~~~

Nếu chỉ lưu các cạnh, bộ nhớ là \(O(E)\). Nếu cần thêm thông tin cho mọi đỉnh như nhãn, trạng thái đã thăm hoặc khoảng cách, phải cộng thêm \(O(V)\), thành \(O(V+E)\).

Danh sách cạnh thuận tiện khi thuật toán xử lý từng cạnh một, ví dụ sắp xếp cạnh theo trọng số trong Kruskal. Nhưng nếu cần tìm tất cả láng giềng của một đỉnh, phải quét danh sách cạnh hoặc xây thêm chỉ mục; một lần quét toàn bộ danh sách tốn \(O(E)\).

## 7. So sánh chi phí của ba biểu diễn

| Thao tác | Danh sách kề | Ma trận kề | Danh sách cạnh |
|---|---:|---:|---:|
| Bộ nhớ | \(O(V+E)\) | \(O(V^2)\) | \(O(E)\), hoặc \(O(V+E)\) nếu kèm dữ liệu đỉnh |
| Kiểm tra cạnh \(u\to v\) | \(O(\deg(u))\) nếu tìm tuyến tính | \(O(1)\) | \(O(E)\) nếu quét |
| Liệt kê láng giềng của \(u\) | \(O(\deg(u))\) | \(O(V)\) | \(O(E)\) nếu quét |
| Duyệt tất cả cạnh | \(O(V+E)\) khi quét mọi danh sách | \(O(V^2)\) | \(O(E)\) |
| Thêm một cạnh | Thường \(O(1)\) nếu thêm cuối danh sách | \(O(1)\) để ghi một ô | \(O(1)\) nếu thêm cuối |

Ở đây \(\deg(u)\) là bậc của đỉnh \(u\); với danh sách các cạnh đi ra trong đồ thị có hướng, đó là bậc ra. Nếu danh sách kề cần bảo đảm không có cạnh trùng, thao tác thêm có thể phải tìm xem cạnh đã tồn tại hay chưa, làm tăng chi phí. Nếu cần giữ danh sách có thứ tự, việc chèn có thể cần thêm thời gian.

Không có biểu diễn nào tốt nhất cho mọi thao tác. Cần chọn theo kiểu truy vấn thường xuyên, mật độ cạnh và yêu cầu bộ nhớ.

## 8. Đếm tổng số phần tử khi duyệt danh sách kề

Xét vòng lặp:

~~~text
for u = 0 to V - 1:
    for v in adj[u]:
        process(u, v)
~~~

Vòng ngoài chạy \(V\) lần. Vòng trong chạy \(\deg(u)\) lần với từng đỉnh \(u\). Tổng số lần xử lý là:

\[
\sum_{u\in V}\deg(u).
\]

Với đồ thị có hướng, tổng bậc ra bằng số cạnh:

\[
\sum_{u\in V}\deg^+(u)=E.
\]

Với đồ thị vô hướng, mỗi cạnh đóng góp 1 vào bậc của mỗi đầu mút, nên:

\[
\sum_{u\in V}\deg(u)=2E.
\]

Do đó tổng số lần vòng trong chạy là \(E\) với đồ thị có hướng hoặc \(2E\) với đồ thị vô hướng. Cả hai đều là \(O(E)\). Cộng vòng ngoài \(O(V)\), ta có:

\[
T(V,E)=O(V+E).
\]

Đây là phép đếm cơ bản đứng sau nhiều thuật toán duyệt đồ thị.

## 9. Định lý bắt tay và tổng bậc

Với đồ thị vô hướng, tổng bậc của mọi đỉnh bằng hai lần số cạnh:

\[
\sum_{v\in V}\deg(v)=2E.
\]

Lý do: mỗi cạnh có đúng hai đầu mút và đóng góp một đơn vị bậc cho mỗi đầu mút. Nếu có khuyên, quy ước thông thường tính khuyên đóng góp hai vào bậc của đỉnh đó, nên đẳng thức vẫn giữ.

Với đồ thị có hướng:

\[
\sum_{v\in V}\deg^+(v)=E,\qquad
\sum_{v\in V}\deg^-(v)=E.
\]

Mỗi cạnh có một đầu nguồn và một đầu đích. Vì vậy tổng bậc ra và tổng bậc vào đều bằng số cạnh.

Các đẳng thức này giúp kiểm tra cài đặt:

- Với đồ thị vô hướng, tổng độ dài các danh sách kề phải bằng \(2E\).
- Với đồ thị có hướng, tổng độ dài các danh sách kề theo chiều ra phải bằng \(E\).
- Nếu số lượng không khớp, có thể đã bỏ sót cạnh, thêm trùng hoặc lưu sai hướng.

## 10. BFS với danh sách kề

Tìm kiếm theo chiều rộng (BFS) bắt đầu từ một đỉnh nguồn, đưa đỉnh vào hàng đợi, rồi lần lượt thăm các láng giềng chưa được đánh dấu.

~~~text
BFS(adj, source):
    for u = 0 to V - 1:
        visited[u] = false

    visited[source] = true
    queue.push(source)

    while queue is not empty:
        u = queue.pop_front()

        for v in adj[u]:
            if not visited[v]:
                visited[v] = true
                queue.push(v)
~~~

Ta đếm chi phí:

1. Khởi tạo mảng visited: \(O(V)\).
2. Mỗi đỉnh được đánh dấu và đưa vào hàng đợi tối đa một lần: tổng \(O(V)\).
3. Khi lấy một đỉnh \(u\), thuật toán quét danh sách kề của \(u\).
4. Nếu chạy BFS trên toàn bộ thành phần liên thông được thăm, tổng số mục danh sách kề được quét là \(O(E)\) cho đồ thị có hướng hoặc \(O(2E)\) cho đồ thị vô hướng.

Vì vậy:

\[
T_{\mathrm{BFS}}(V,E)=O(V+E).
\]

Bộ nhớ phụ gồm mảng đánh dấu và hàng đợi, tối đa \(O(V)\), ngoài bộ nhớ lưu đồ thị.

## 11. BFS chỉ từ một nguồn và BFS trên toàn đồ thị

Nếu BFS bắt đầu từ một nguồn duy nhất, thuật toán chỉ thăm các đỉnh có thể đi tới từ nguồn. Gọi \(V_r\) là số đỉnh được thăm và \(E_r\) là số mục cạnh được quét từ các đỉnh đó. Chi phí thực tế có thể mô tả:

\[
O(V+V_r+E_r)
\]

nếu vẫn khởi tạo mảng visited cho tất cả \(V\) đỉnh. Nếu dùng cấu trúc đánh dấu theo thế hệ hoặc một cơ chế khởi tạo lười, phần khởi tạo có thể thay đổi, nhưng cần tính chi phí của cơ chế đó.

Với đồ thị vô hướng, nếu muốn tìm mọi thành phần liên thông, ta chạy BFS từ mỗi đỉnh chưa được thăm:

~~~text
for u = 0 to V - 1:
    if not visited[u]:
        BFS_FROM(u)
~~~

Mỗi đỉnh chỉ trở thành nguồn một lần và mỗi danh sách kề được quét một lần. Tổng thời gian vẫn là \(O(V+E)\). Vòng ngoài \(V\) lần không tạo ra hệ số \(V\) cho mỗi BFS, vì các lần BFS sau bỏ qua đỉnh đã thăm. Với đồ thị có hướng, cách quét này tạo một rừng duyệt theo khả năng đi tới; nó không tự động tìm các thành phần liên thông mạnh. Muốn tìm thành phần liên thông mạnh cần thuật toán phù hợp như Kosaraju hoặc Tarjan.

## 12. DFS với danh sách kề

Tìm kiếm theo chiều sâu (DFS) đi sâu qua các láng giềng chưa thăm trước khi quay lui:

~~~text
DFS(u):
    visited[u] = true
    for v in adj[u]:
        if not visited[v]:
            DFS(v)

for u = 0 to V - 1:
    if not visited[u]:
        DFS(u)
~~~

Mỗi đỉnh được thăm tối đa một lần. Mỗi danh sách kề được quét một lần khi đỉnh tương ứng được xử lý. Do đó:

\[
T_{\mathrm{DFS}}(V,E)=O(V+E).
\]

Bộ nhớ phụ gồm mảng visited \(O(V)\), cùng ngăn xếp đệ quy. Độ sâu đệ quy có thể lên đến \(O(V)\) trong trường hợp đồ thị là một đường đi. Nếu dùng DFS lặp với ngăn xếp tường minh, bộ nhớ ngăn xếp cũng có thể là \(O(V)\).

Đối với đồ thị vô hướng, cần đánh dấu đỉnh trước khi đệ quy sang láng giềng để tránh đi qua lại vô hạn giữa hai đầu của cùng một cạnh.

## 13. Vì sao BFS/DFS trên ma trận kề là \(O(V^2)\)?

Trong ma trận kề, để tìm láng giềng của một đỉnh \(u\), ta phải kiểm tra cả hàng:

~~~text
for v = 0 to V - 1:
    if matrix[u][v] == 1:
        process(v)
~~~

Mỗi đỉnh được lấy ra khỏi hàng đợi hoặc ngăn xếp tối đa một lần. Nhưng mỗi lần xử lý đỉnh, thuật toán quét \(V\) ô. Tổng số đỉnh được xử lý tối đa \(V\), nên:

\[
T(V)=O(V\cdot V)=O(V^2).
\]

Chi phí này không phụ thuộc trực tiếp vào số cạnh. Ngay cả khi đồ thị chỉ có một cạnh, thuật toán vẫn có thể quét \(V\) ô cho mỗi đỉnh được thăm.

Với đồ thị đơn dày, \(E=\Theta(V^2)\), nên \(O(V^2)\) và \(O(V+E)\) cùng bậc. Với đồ thị thưa, \(E=O(V)\), danh sách kề có thể giúp giảm từ \(O(V^2)\) xuống \(O(V)\).

## 14. Đếm chi phí theo từng thành phần

Một thuật toán đồ thị thường gồm nhiều phần:

| Thành phần | Chi phí thường gặp |
|---|---:|
| Khởi tạo danh sách cho \(V\) đỉnh | \(O(V)\) |
| Đọc \(E\) cạnh và thêm vào danh sách kề | \(O(E)\) nếu thêm cuối là hằng số |
| Khởi tạo mảng visited hoặc distance | \(O(V)\) |
| Quét mọi mục danh sách kề | \(O(E)\) hoặc \(O(2E)\) |
| Xử lý mỗi đỉnh một lượng hằng số | \(O(V)\) |
| Xử lý mỗi cạnh một lượng hằng số | \(O(E)\) |

Nếu các phần được thực hiện tuần tự, tổng thời gian là tổng các thành phần:

\[
O(V)+O(E)+O(V)+O(E)=O(V+E).
\]

Không nên nhân các phần tuần tự với nhau. Chỉ dùng phép nhân khi một phần công việc được lặp lại cho từng phần tử của vòng ngoài hoặc cho mỗi trạng thái tương ứng.

Ví dụ, nếu với mỗi đỉnh ta quét toàn bộ danh sách cạnh, chi phí là \(O(VE)\). Nhưng nếu ta chỉ quét danh sách kề riêng của đỉnh đó, tổng trên tất cả đỉnh là \(O(E)\), không phải \(O(VE)\).

## 15. Đếm chi phí theo V và E trong các thuật toán khác

Nhiều thuật toán đồ thị có cận tự nhiên theo hai tham số:

| Thuật toán hoặc thao tác | Cấu trúc thường dùng | Thời gian điển hình |
|---|---|---:|
| BFS/DFS | Danh sách kề | \(O(V+E)\) |
| Kiểm tra mọi cặp đỉnh | Ma trận hoặc hai vòng lặp | \(O(V^2)\) |
| Dijkstra với heap nhị phân có decrease-key và danh sách kề | Danh sách kề + heap | \(O((V+E)\log V)\) |
| Bellman–Ford | Danh sách cạnh | \(O(VE)\) |
| Kruskal | Danh sách cạnh + cấu trúc DSU | \(O(V+E\log E)\), gồm khởi tạo DSU và sắp xếp cạnh |
| Floyd–Warshall | Ma trận khoảng cách | \(O(V^3)\) |

Các cận phụ thuộc giả định về cấu trúc dữ liệu, cách cài đặt và điều kiện đầu vào. Dijkstra dùng heap nhị phân có thao tác decrease-key và vị trí phần tử thường có cận \(O((V+E)\log V)\); cách dùng heap cho phép bản ghi trùng có thể có cận khác, thường được viết theo \(\log E\) cho số bản ghi được đẩy. Kruskal còn cần \(O(V)\) để khởi tạo DSU, ngoài chi phí sắp xếp cạnh và các phép hợp nhất.

Điểm chung là thuật toán phải làm một lượng công việc theo đỉnh, theo cạnh hoặc theo cặp/bộ ba đỉnh. Chọn biến kích thước phù hợp giúp đếm chính xác hơn.

## 16. Bellman–Ford: vì sao có tích VE?

Bellman–Ford tìm đường đi ngắn nhất từ nguồn trong đồ thị có trọng số, cho phép cạnh âm. Sau tối đa \(V-1\) vòng nới lỏng, ta có thể quét thêm một lần để kiểm tra xem còn cạnh nào nới lỏng được hay không; nếu có, một chu trình âm có thể đạt tới đang ảnh hưởng kết quả.

~~~text
dist[source] = 0
dist[other vertices] = infinity

repeat V - 1 times:
    for each edge (u, v, w):
        if dist[u] + w < dist[v]:
            dist[v] = dist[u] + w
~~~

Mỗi vòng quét \(E\) cạnh, và có tối đa \(V-1\) vòng. Do đó:

\[
T(V,E)=O(VE).
\]

Nếu dừng sớm khi một vòng không có cập nhật, nhiều đầu vào có thể chạy nhanh hơn, nhưng worst-case vẫn \(O(VE)\). Mảng khoảng cách dùng \(O(V)\) bộ nhớ; danh sách cạnh dùng \(O(E)\), nên tổng bộ nhớ thường là \(O(V+E)\).

Đây là ví dụ điển hình của thuật toán mà chi phí không chỉ là \(O(V+E)\): mỗi cạnh có thể được xử lý lặp lại qua nhiều vòng.

## 17. Floyd–Warshall: chi phí theo bộ ba đỉnh

Floyd–Warshall tính khoảng cách ngắn nhất giữa mọi cặp đỉnh. Công thức cập nhật:

\[
d[i][j]=\min(d[i][j],d[i][k]+d[k][j])
\]

cho từng đỉnh trung gian \(k\).

Mã giả:

~~~text
for k = 0 to V - 1:
    for i = 0 to V - 1:
        for j = 0 to V - 1:
            d[i][j] = min(d[i][j], d[i][k] + d[k][j])
~~~

Ba vòng lặp đều chạy \(V\) lần, nên thời gian là:

\[
T(V)=O(V^3).
\]

Ma trận khoảng cách lưu \(V^2\) giá trị, nên bộ nhớ là \(O(V^2)\). Số cạnh ban đầu \(E\) ảnh hưởng cách khởi tạo ma trận, nhưng phần ba vòng lặp chính vẫn phụ thuộc \(V^3\), kể cả khi đồ thị ban đầu thưa.

## 18. Khi nào O(V+E) có thể viết thành O(V) hoặc O(V²)?

Với đồ thị thưa có \(E=O(V)\):

\[
O(V+E)=O(V).
\]

Ví dụ cây có \(E=V-1\), nên BFS hoặc DFS trên danh sách kề chạy \(O(V)\).

Với đồ thị đơn dày có \(E=\Theta(V^2)\):

\[
O(V+E)=O(V^2).
\]

Trong trường hợp đó, danh sách kề vẫn có thể không gian \(O(V^2)\), cùng bậc với ma trận. Tuy nhiên, ma trận có thể thuận tiện hơn nếu thuật toán thường xuyên kiểm tra cạnh giữa hai đỉnh bất kỳ.

Khi viết kết quả tổng quát, nên giữ \(O(V+E)\). Chỉ thay bằng \(O(V)\) khi giả định \(E=O(V)\) được nêu rõ; chỉ thay bằng \(O(V^2)\) khi giả định đồ thị đơn hoặc một giới hạn tương ứng về số cạnh được xác định.

## 19. Đồ thị vô hướng và hệ số hai trong danh sách kề

Với đồ thị vô hướng, mỗi cạnh \(\{u,v\}\) thường được lưu:

~~~text
adj[u].append(v)
adj[v].append(u)
~~~

Vì vậy tổng số mục trong danh sách kề là \(2E\). Nếu thuật toán quét mọi danh sách, số lần nhìn thấy mỗi cạnh là hai. Tuy nhiên:

\[
O(V+2E)=O(V+E).
\]

Hệ số hai bị bỏ qua trong ký pháp tiệm cận, nhưng vẫn hữu ích khi ước lượng bộ nhớ và số lần xử lý thực tế.

Một số thuật toán có thể xử lý cạnh vô hướng một lần bằng cách lưu mã cạnh hoặc chỉ xử lý khi \(u<v\). Khi đó cần bảo đảm không bỏ sót cạnh và xử lý đúng khuyên hoặc cạnh song song nếu mô hình cho phép.

## 20. Đồ thị có hướng và bậc vào, bậc ra

Trong đồ thị có hướng, danh sách kề thường lưu các cạnh đi ra từ đỉnh:

\[
adj[u]=\{v:(u,v)\in E\}.
\]

Tổng độ dài các danh sách bằng \(E\). Nếu cần duyệt các cạnh đi vào một đỉnh, có thể xây thêm danh sách kề ngược; khi đó lưu hai hướng cần khoảng \(2E\) mục.

Một BFS từ nguồn theo chiều cạnh chỉ thăm các đỉnh có thể đạt tới theo hướng đó. Với đồ thị có hướng không liên thông mạnh, một số đỉnh có thể không được thăm. Nếu cần xử lý mọi đỉnh, ta phải lặp qua toàn bộ \(V\) đỉnh và khởi chạy tìm kiếm từ mỗi đỉnh chưa được thăm.

## 21. Cạnh song song, khuyên và trọng số

Các giả định về đồ thị ảnh hưởng cách đếm:

- **Cạnh song song:** nhiều cạnh có cùng cặp đầu mút. Danh sách cạnh lưu từng cạnh; danh sách kề có thể lưu nhiều lần cùng láng giềng. Khi duyệt, thuật toán có thể xử lý từng bản ghi cạnh.
- **Khuyên:** cạnh nối một đỉnh với chính nó. Trong danh sách kề, khuyên có thể xuất hiện một hoặc hai lần tùy quy ước lưu đồ thị vô hướng; cần nhất quán khi đếm bậc.
- **Trọng số:** mỗi cạnh có thêm trường trọng số. Số mục cạnh không đổi, nhưng kích thước bộ nhớ mỗi mục tăng.

Nếu cho phép cạnh song song không giới hạn, không thể suy ra \(E=O(V^2)\) chỉ từ \(V\). Khi đó phải xem \(E\) là tham số độc lập. Với đồ thị đơn, giới hạn bậc hai mới áp dụng.

## 22. Chi phí đọc dữ liệu đầu vào

Nếu đầu vào liệt kê \(V\) đỉnh và \(E\) cạnh, việc đọc danh sách cạnh cần ít nhất \(O(V+E)\) thời gian theo số bản ghi. Xây danh sách kề bằng cách thêm mỗi cạnh vào một hoặc hai danh sách cũng tốn \(O(V+E)\), giả sử thêm cuối có chi phí hằng số khấu hao.

Nếu mỗi đỉnh có nhãn chuỗi hoặc mỗi cạnh có trọng số nhiều chữ số, chi phí đọc còn phụ thuộc tổng độ dài dữ liệu đầu vào. Mô hình \(O(V+E)\) xem mỗi bản ghi có kích thước cố định hoặc mỗi trường có thể đọc trong thời gian hằng số.

Nếu cần nén nhãn đỉnh tùy ý thành chỉ số \(0,\ldots,V-1\), việc xây bảng ánh xạ có thể tốn thời gian và bộ nhớ phụ. Không nên bỏ qua bước này nếu nó nằm trong phần xử lý mà ứng dụng phải thực hiện.

## 23. Chi phí khởi tạo mảng và đánh dấu

Nhiều thuật toán đồ thị cần các mảng:

- visited để đánh dấu đỉnh đã thăm.
- parent để lưu cha trong cây tìm kiếm.
- dist để lưu khoảng cách.
- indegree để lưu bậc vào.

Khởi tạo một mảng có \(V\) phần tử thường tốn \(O(V)\) thời gian và \(O(V)\) bộ nhớ. Nếu thuật toán chỉ xử lý một thành phần nhỏ nhưng vẫn đặt toàn bộ visited về false, chi phí khởi tạo \(O(V)\) vẫn tồn tại.

Một kỹ thuật dùng nhãn thế hệ (timestamp) có thể tránh xóa toàn bộ mảng giữa nhiều truy vấn: lưu số lần chạy gần nhất mà đỉnh được đánh dấu. Khi đó cần tính chi phí khởi tạo ban đầu, cập nhật nhãn và xử lý tràn bộ đếm. Không thể tự động bỏ \(O(V)\) nếu cài đặt vẫn tạo mới hoặc xóa mảng cho mỗi truy vấn.

## 24. Bộ nhớ tổng thể của thuật toán đồ thị

Khi tính bộ nhớ, cần tách:

1. **Biểu diễn đồ thị:** danh sách kề \(O(V+E)\), ma trận \(O(V^2)\), hoặc danh sách cạnh \(O(E)\).
2. **Mảng phụ theo đỉnh:** visited, parent, distance, color hoặc indegree thường là \(O(V)\).
3. **Cấu trúc phụ theo cạnh:** heap, danh sách cạnh đã sắp xếp hoặc dữ liệu cạnh bổ sung có thể là \(O(E)\).
4. **Ngăn xếp hoặc hàng đợi:** BFS/DFS có thể lưu đến \(O(V)\) đỉnh.
5. **Kết quả:** cây BFS, danh sách thành phần, đường đi hoặc bảng khoảng cách có kích thước riêng.

Ví dụ BFS dùng danh sách kề:

\[
S(V,E)=O(V+E)+O(V)+O(V)=O(V+E).
\]

Nếu dùng ma trận kề, tổng bộ nhớ vẫn bị chi phối bởi \(O(V^2)\):

\[
S(V,E)=O(V^2)+O(V)=O(V^2).
\]

Không nên chỉ báo bộ nhớ phụ của hàng đợi mà quên tính biểu diễn đồ thị nếu câu hỏi yêu cầu tổng bộ nhớ chương trình.

## 25. Chọn biểu diễn theo workload

Hãy xem xét thao tác nào xuất hiện thường xuyên:

- Nếu thường xuyên duyệt láng giềng và đồ thị thưa, danh sách kề thường tiết kiệm.
- Nếu thường xuyên kiểm tra có cạnh giữa hai đỉnh bất kỳ và đồ thị dày, ma trận kề có thể phù hợp.
- Nếu thuật toán chủ yếu sắp xếp hoặc quét cạnh, danh sách cạnh thường đơn giản.
- Nếu cần cả truy vấn láng giềng lẫn xử lý cạnh, có thể duy trì nhiều biểu diễn, nhưng phải tính bộ nhớ và chi phí cập nhật đồng bộ.

Ví dụ một hệ thống có \(V=10^6\) đỉnh và \(E=3\cdot10^6\) cạnh. Danh sách kề cần số mục tỷ lệ vài triệu cạnh, trong khi ma trận cần \(10^{12}\) ô. Chênh lệch này có thể quyết định việc thuật toán có thể chạy trong giới hạn bộ nhớ hay không.

Ngược lại, với \(V=2.000\) và đồ thị gần đầy đủ, ma trận có thể cho kiểm tra cạnh nhanh và truy cập tuần tự thuận tiện. Quyết định cần dựa trên cả \(V\), \(E\), thao tác và giới hạn hệ thống.

## 26. Viết cận thời gian chính xác hơn

Khi phân tích một thuật toán, nên bắt đầu bằng đếm thao tác thay vì lập tức rút gọn:

\[
T(V,E)=aV+bE+c
\]

với \(a,b,c\) là các hằng số không âm trong mô hình chi phí phù hợp. Khi \(V\) và \(E\) cùng tăng, ta có:

\[
T(V,E)=O(V+E).
\]

Nếu thuật toán thực sự phải khởi tạo mọi đỉnh và quét mọi cạnh, trong mô hình tổng quát nó có cận chặt:

\[
T(V,E)=\Theta(V+E).
\]

Nhưng một thuật toán chỉ bắt đầu từ một nguồn và dừng khi tìm thấy đích có thể không thăm mọi đỉnh hoặc cạnh. Khi đó cận theo kích thước toàn đồ thị thường là \(O(V+E)\), nhưng thời gian thực tế phụ thuộc phần được thăm. Không nên khẳng định \(\Theta(V+E)\) nếu không chứng minh thuật toán luôn xử lý một lượng dữ liệu tỷ lệ với cả hai tham số.

## 27. Khi V và E thay đổi không cùng tốc độ

Biểu thức hai tham số giúp tránh giả định sai về quan hệ giữa số đỉnh và số cạnh.

Ví dụ:

- Nếu \(E=V-1\), thì \(V+E=\Theta(V)\).
- Nếu \(E=V\log V\), thì \(V+E=\Theta(V\log V)\).
- Nếu \(E=V^{3/2}\), thì \(V+E=\Theta(V^{3/2})\).
- Nếu \(E=\Theta(V^2)\), thì \(V+E=\Theta(V^2)\).

Khi một bài toán cho biết đồ thị là cây, đồ thị có bậc tối đa hằng số, hoặc đồ thị đơn đầy đủ, ta có thể dùng quan hệ đó để rút gọn. Nếu không có giả định, hãy giữ cả \(V\) và \(E\).

## 28. Cách tránh đếm cạnh nhiều lần

Khi duyệt danh sách kề của đồ thị vô hướng, mỗi cạnh xuất hiện ở hai danh sách. Nếu chỉ cần đếm số lần kiểm tra láng giềng, tổng là \(2E\). Nếu muốn xử lý mỗi cạnh đúng một lần, có thể dùng:

~~~text
for u = 0 to V - 1:
    for v in adj[u]:
        if u < v:
            processUndirectedEdge(u, v)
~~~

Điều kiện \(u<v\) chọn đúng một hướng biểu diễn cho mỗi cạnh giữa hai đỉnh khác nhau. Với khuyên, cạnh có \(u=v\), nên phải quyết định quy ước xử lý riêng. Với cạnh song song, điều kiện vẫn giữ từng bản ghi nếu danh sách kề lưu riêng từng cạnh.

Một cách khác là gán ID cho mỗi cạnh và dùng mảng đánh dấu cạnh đã xử lý. Cách đó thêm \(O(E)\) bộ nhớ và chi phí đánh dấu. Khi phân tích, cần nêu rõ thuật toán xử lý mỗi mục kề hay mỗi cạnh logic.

## 29. Ví dụ hoàn chỉnh: BFS trên hai đồ thị có cùng V

Giả sử hai đồ thị đều có \(V=100.000\) đỉnh:

- Đồ thị A có \(E=150.000\) cạnh.
- Đồ thị B có \(E=6.000.000.000\) cạnh theo mô hình dữ liệu cho phép số cạnh lớn.

Với BFS dùng danh sách kề, số thao tác tỷ lệ:

\[
O(V+E).
\]

Đồ thị A có quy mô công việc theo \(V+E=250.000\). Đồ thị B có lượng mục cạnh lớn hơn nhiều và BFS phải quét các cạnh tương ứng nếu duyệt toàn bộ đồ thị.

Nếu đồ thị là đơn vô hướng, trường hợp B không thể có số cạnh lớn như vậy với \(V=100.000\), vì số cạnh tối đa là \(V(V-1)/2=4.999.950.000\). Ví dụ này nhấn mạnh rằng phải kiểm tra giả định về cạnh song song. Trong đồ thị đơn, ta có thể dùng giới hạn bậc hai; trong đa đồ thị, \(E\) là tham số độc lập.

## 30. Những lỗi thường gặp

- **Chỉ dùng \(V\) để mô tả mọi đồ thị.** Hai đồ thị cùng số đỉnh có thể khác rất nhiều cạnh.
- **Viết BFS danh sách kề là \(O(V^2)\).** Nếu quét đúng các danh sách kề, tổng mục được xử lý là \(O(E)\), nên cận là \(O(V+E)\).
- **Viết BFS ma trận là \(O(V+E)\) mà không có cách bỏ qua ô 0.** Quét mỗi hàng vẫn tốn \(V\) ô cho mỗi đỉnh được xử lý.
- **Quên khởi tạo mảng theo đỉnh.** Mảng visited hoặc distance có thể thêm \(O(V)\) thời gian và bộ nhớ.
- **Nhân \(V\) với \(E\) khi chỉ duyệt tổng danh sách kề một lần.** Tổng độ dài danh sách là \(E\) hoặc \(2E\), không phải \(VE\).
- **Quên hệ số hai của đồ thị vô hướng.** Mỗi cạnh thường được lưu ở hai danh sách, dù bậc tiệm cận không đổi.
- **Giả định \(E=O(V^2)\) với mọi loại đồ thị.** Điều này đúng cho đồ thị đơn, không đúng nếu cho phép cạnh song song không giới hạn.
- **Nhầm tổng số đỉnh được thăm với số đỉnh được cấp phát.** BFS từ một nguồn có thể thăm một thành phần nhỏ nhưng vẫn khởi tạo mảng toàn cục.
- **Không phân biệt thời gian và bộ nhớ.** Danh sách kề có thể \(O(V+E)\) bộ nhớ, ma trận \(O(V^2)\), dù cả hai biểu diễn cùng một đồ thị.
- **Bỏ qua chi phí của phép xử lý cạnh.** Nếu mỗi cạnh thực hiện một phép sắp xếp hoặc thao tác đắt hơn hằng số, phải cộng chi phí tương ứng.
- **Khẳng định cận chặt khi thuật toán có thể dừng sớm.** \(O(V+E)\) là cận trên tổng quát; \(\Theta(V+E)\) cần chứng minh lượng công việc tối thiểu tương ứng.

## 31. Quy trình phân tích thuật toán đồ thị

Với một thuật toán đồ thị, hãy thực hiện lần lượt:

1. Xác định đồ thị có hướng hay vô hướng.
2. Xác định có cho phép khuyên, cạnh song song và trọng số hay không.
3. Gọi \(V\) là số đỉnh và \(E\) là số cạnh; nêu quan hệ giữa chúng nếu có.
4. Xác định biểu diễn: danh sách kề, ma trận kề hay danh sách cạnh.
5. Đếm chi phí khởi tạo dữ liệu theo đỉnh.
6. Đếm số lần mỗi đỉnh được thăm hoặc xử lý.
7. Đếm tổng số mục cạnh được quét; với đồ thị vô hướng, kiểm tra hệ số hai.
8. Xác định mỗi cạnh được xử lý một lần hay lặp qua nhiều vòng.
9. Tính chi phí của hàng đợi, ngăn xếp, heap hoặc mảng phụ.
10. Cộng các phần tuần tự và nhân các phần lặp lồng nhau đúng cách.
11. Viết cận theo \(V,E\) trước; chỉ rút gọn khi có giả định rõ.
12. Phân biệt cận trên tổng quát, cận chặt và chi phí thực tế trên phần đồ thị được thăm.

## 32. Tự kiểm tra

**Câu 1.** Vì sao cần dùng cả \(V\) và \(E\) để mô tả kích thước đồ thị?

**Đáp án:** Số đỉnh cho biết số thực thể, còn số cạnh cho biết số quan hệ. Hai đồ thị cùng \(V\) có thể có mật độ cạnh rất khác, dẫn đến lượng dữ liệu và công việc khác nhau.

**Câu 2.** Tổng độ dài các danh sách kề của đồ thị vô hướng là bao nhiêu?

**Đáp án:** \(2E\), vì mỗi cạnh có hai đầu mút và được lưu trong danh sách kề của cả hai đầu.

**Câu 3.** Vì sao BFS với danh sách kề có thời gian \(O(V+E)\)?

**Đáp án:** Mỗi đỉnh được đưa vào hàng đợi tối đa một lần, tạo \(O(V)\) công việc; tổng số mục kề được quét là \(O(E)\) hoặc \(O(2E)\).

**Câu 4.** Vì sao BFS với ma trận kề thường có thời gian \(O(V^2)\)?

**Đáp án:** Mỗi đỉnh được xử lý phải quét một hàng có \(V\) ô để tìm láng giềng; có tối đa \(V\) đỉnh được xử lý.

**Câu 5.** Khi nào có thể rút gọn \(O(V+E)\) thành \(O(V)\)?

**Đáp án:** Khi có giả định \(E=O(V)\), chẳng hạn đồ thị có bậc trung bình bị chặn bởi hằng số hoặc đồ thị là cây.

**Câu 6.** Vì sao Bellman–Ford có cận \(O(VE)\)?

**Đáp án:** Thuật toán quét toàn bộ \(E\) cạnh trong tối đa \(V-1\) vòng, nên số lượt xử lý cạnh là \(O(VE)\).

---

Khi phân tích thuật toán đồ thị, hãy giữ riêng số đỉnh \(V\) và số cạnh \(E\) cho đến khi biết rõ giả định về mật độ hoặc loại đồ thị. Danh sách kề cho phép quét đúng các cạnh nên BFS và DFS thường có thời gian \(O(V+E)\); ma trận kề phải quét \(V\) ô cho mỗi đỉnh nên các phép duyệt thường là \(O(V^2)\). Bộ nhớ cũng phụ thuộc biểu diễn: danh sách kề \(O(V+E)\), ma trận \(O(V^2)\), danh sách cạnh \(O(E)\) ngoài dữ liệu theo đỉnh. Hãy đếm riêng khởi tạo, xử lý đỉnh, xử lý cạnh và cấu trúc phụ để đưa ra cận đúng với mô hình thuật toán.
