# Khoảng cách đồ thị và các tính chất của khoảng cách

Trong một mạng lưới, khoảng cách giữa hai điểm không nhất thiết là độ dài đường thẳng nối chúng. Một tuyến đường phải đi theo các liên kết có sẵn, vì vậy khoảng cách tự nhiên là độ dài của tuyến ngắn nhất. Trong lý thuyết đồ thị, khái niệm này được gọi là **khoảng cách đồ thị**.

Khoảng cách đồ thị giúp trả lời nhiều câu hỏi: hai đỉnh cách nhau bao nhiêu bước, cần ít nhất bao nhiêu liên kết để truyền thông tin, một đỉnh xa nhất khỏi các đỉnh khác bao nhiêu, hoặc vị trí nào có thể tiếp cận toàn mạng nhanh nhất. Các tính chất của khoảng cách cũng cho phép chứng minh những kết luận về mạng, xây dựng ma trận khoảng cách và chọn thuật toán tìm đường ngắn nhất.

Bài học định nghĩa khoảng cách trong đồ thị không trọng số và có trọng số, phân biệt trường hợp vô hướng và có hướng, chứng minh các tính chất cơ bản, giới thiệu độ lệch tâm, bán kính, đường kính và tâm đồ thị, rồi liên hệ với BFS, Dijkstra và các thuật toán đường đi ngắn nhất.

## 1. Độ dài đường đi và khoảng cách đồ thị

Cho đồ thị \(G=(V,E)\). Một đường đi từ \(u\) đến \(v\) là một dãy đỉnh liên tiếp kề nhau, bắt đầu ở \(u\) và kết thúc ở \(v\).

Trong đồ thị **không trọng số**, mỗi cạnh được xem có độ dài 1. Độ dài của một đường đi là số cạnh mà đường đi sử dụng.

Khoảng cách đồ thị giữa hai đỉnh \(u,v\), ký hiệu \(d(u,v)\), là độ dài nhỏ nhất trong tất cả các đường đi từ \(u\) đến \(v\):

\[
d(u,v)=\min\{|P|:P\text{ là đường đi từ }u\text{ đến }v\}
\]

Trong đó \(|P|\) là số cạnh của đường đi \(P\).

Nếu \(u=v\), đường đi tầm thường chỉ gồm đỉnh \(u\) có độ dài 0, do đó:

\[
d(u,u)=0
\]

Nếu không tồn tại đường đi từ \(u\) đến \(v\), ta quy ước:

\[
d(u,v)=\infty
\]

Một số tài liệu chỉ định nghĩa khoảng cách hữu hạn trên các cặp đỉnh liên thông. Cách dùng \(\infty\) giúp biểu diễn cả trường hợp không thể tiếp cận trong cùng một ký hiệu.

### Ví dụ đơn giản

Xét đồ thị:

~~~text
    A --- B --- C
     \         /
       --- D --
~~~

Giả sử các cạnh là \(AB,BC,AD,DC\). Khi đó:

- \(d(A,B)=1\), vì có cạnh trực tiếp \(AB\).
- \(d(A,C)=2\), qua \(A-B-C\) hoặc \(A-D-C\).
- \(d(B,D)=2\), qua \(B-A-D\) hoặc \(B-C-D\).

Ví dụ cho thấy khoảng cách là số cạnh ít nhất, không phải số đỉnh xuất hiện trong dãy.

## 2. Đồ thị có trọng số

Trong nhiều mạng thực tế, các liên kết có chi phí khác nhau. Một cạnh có thể biểu diễn:

- Khoảng cách địa lý hoặc thời gian di chuyển.
- Chi phí truyền dữ liệu.
- Mức phí, độ trễ hoặc năng lượng tiêu thụ.
- Chi phí kết nối giữa hai thành phần.

Khi đó đồ thị được gán trọng số cạnh \(w(e)\). Với đường đi:

\[
P=(v_0,e_1,v_1,\ldots,e_k,v_k)
\]

độ dài có trọng số là tổng trọng số các cạnh:

\[
\ell(P)=\sum_{i=1}^{k}w(e_i)
\]

Khoảng cách có trọng số được định nghĩa:

\[
\boxed{d(u,v)=\min_{P:u\leadsto v}\ell(P)}
\]

Nếu không có đường đi, khoảng cách bằng \(\infty\).

Trong phần lớn bài toán đường đi ngắn nhất cơ bản, ta giả sử trọng số không âm:

\[
w(e)\ge0
\]

Giả thiết này bảo đảm việc thêm một vòng lặp không thể làm giảm tổng chi phí của tuyến đường. Nếu có trọng số âm, cần dùng các thuật toán và điều kiện bổ sung; chu trình âm có thể khiến chi phí đường đi không bị chặn dưới.

### Ví dụ có trọng số

Xét mạng có các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \(AB\) | 2 |
| \(AC\) | 5 |
| \(BC\) | 1 |
| \(BD\) | 4 |
| \(CD\) | 2 |
| \(DE\) | 1 |
| \(CE\) | 6 |

Ta muốn tìm khoảng cách từ \(A\) đến \(D\). Có một số tuyến:

- \(A-B-D\): chi phí \(2+4=6\).
- \(A-C-D\): chi phí \(5+2=7\).
- \(A-B-C-D\): chi phí \(2+1+2=5\).

Do đó:

\[
d(A,D)=5
\]

Đường đi ngắn nhất là \(A-B-C-D\). Tuyến có ít cạnh hơn không nhất thiết có tổng trọng số nhỏ hơn; phải so sánh tổng chi phí.

## 3. Các tính chất cơ bản của khoảng cách

Với đồ thị vô hướng liên thông, không trọng số hoặc có trọng số cạnh dương, khoảng cách đồ thị thỏa bốn tính chất của một **metric** (khoảng cách metric).

Cho mọi \(u,v,w\in V\):

### 3.1. Không âm

\[
d(u,v)\ge0
\]

Độ dài đường đi là số cạnh không âm trong đồ thị không trọng số, hoặc tổng các trọng số không âm trong đồ thị có trọng số.

### 3.2. Đồng nhất

\[
d(u,v)=0\iff u=v
\]

Nếu \(u=v\), đường đi tầm thường có độ dài 0. Nếu \(u\ne v\), mọi đường đi từ \(u\) đến \(v\) phải sử dụng ít nhất một cạnh có độ dài dương, nên khoảng cách dương.

Trong đồ thị không trọng số, mỗi cạnh có độ dài 1 nên tính chất này luôn đúng trên các cặp đỉnh liên thông. Với đồ thị có trọng số, cần trọng số cạnh dương để bảo đảm hai đỉnh khác nhau có khoảng cách dương.

### 3.3. Đối xứng

Với đồ thị vô hướng:

\[
d(u,v)=d(v,u)
\]

Thật vậy, nếu \(P\) là đường đi từ \(u\) đến \(v\), đảo thứ tự các đỉnh của \(P\) ta được đường đi từ \(v\) đến \(u\) có cùng độ dài. Mỗi đường đi theo một chiều đều có đường đi ngược chiều tương ứng, nên hai giá trị nhỏ nhất bằng nhau.

Tính đối xứng không nhất thiết đúng trong đồ thị có hướng.

### 3.4. Bất đẳng thức tam giác

Với mọi \(u,v,w\):

\[
\boxed{d(u,w)\le d(u,v)+d(v,w)}
\]

Để đi từ \(u\) đến \(w\), ta có thể đi từ \(u\) đến \(v\) theo đường ngắn nhất rồi từ \(v\) đến \(w\) theo đường ngắn nhất. Nối hai đường đi này tạo thành một hành trình từ \(u\) đến \(w\), có tổng độ dài \(d(u,v)+d(v,w)\). Đường đi ngắn nhất không thể dài hơn hành trình vừa tạo, nên bất đẳng thức đúng.

Nếu hai đoạn nối nhau tạo ra một vòng lặp, ta có thể bỏ vòng lặp đó trong trường hợp trọng số không âm; việc bỏ vòng không làm tăng độ dài.

## 4. Khi nào khoảng cách đồ thị là metric?

Một metric trên tập \(V\) là hàm:

\[
d:V\times V\to\mathbb{R}_{\ge0}
\]

thỏa mãn:

1. \(d(u,v)\ge0\).
2. \(d(u,v)=0\) khi và chỉ khi \(u=v\).
3. \(d(u,v)=d(v,u)\).
4. \(d(u,w)\le d(u,v)+d(v,w)\).

Khoảng cách đường đi trong đồ thị vô hướng liên thông, với mỗi cạnh có trọng số dương, là một metric trên tập đỉnh.

### Đồ thị không liên thông

Nếu đồ thị không liên thông, có những cặp đỉnh không có đường đi. Khi đặt \(d(u,v)=\infty\), hàm khoảng cách không còn là metric nhận giá trị thực hữu hạn trên toàn bộ \(V\times V\).

Ta có thể:

- Xét riêng từng thành phần liên thông; khoảng cách trên mỗi thành phần là metric nếu trọng số cạnh dương.
- Dùng khoảng cách mở rộng nhận giá trị trong \([0,\infty]\), trong đó các cặp không liên thông có khoảng cách vô hạn.

Không nên thay \(\infty\) bằng 0 hoặc một số tùy ý, vì điều đó làm sai ý nghĩa của khoảng cách.

### Trọng số bằng 0

Nếu cho phép cạnh có trọng số 0, hai đỉnh khác nhau có thể có khoảng cách bằng 0. Khi đó tính đồng nhất theo metric bị vi phạm, dù các tính chất không âm, đối xứng và bất đẳng thức tam giác vẫn có thể giữ.

Hàm như vậy thường được gọi là **giả metric** (pseudometric). Có thể tạo một metric trên các lớp tương đương bằng cách gộp những đỉnh có khoảng cách 0 với nhau, nếu quan hệ khoảng cách 0 xác định các lớp thích hợp.

### Trọng số âm

Trọng số âm làm thay đổi đáng kể bài toán:

- Nếu có chu trình âm mà có thể đi tới rồi đi ra khỏi chu trình đó trên tuyến đang xét, ta có thể lặp chu trình để làm tổng trọng số giảm không giới hạn; khi đó không tồn tại khoảng cách nhỏ nhất hữu hạn.
- Nếu không có chu trình âm liên quan, đường đi ngắn nhất có thể vẫn được xác định, nhưng các thuật toán dùng giả thiết trọng số không âm như Dijkstra không còn bảo đảm đúng.

Vì vậy, khi dùng các tính chất metric và thuật toán đường đi ngắn nhất, phải nêu rõ giả thiết về hướng và trọng số.

## 5. Khoảng cách trong đồ thị có hướng

Trong đồ thị có hướng, một đường đi từ \(u\) đến \(v\) chỉ được dùng các cung đúng chiều. Ta định nghĩa:

\[
d(u,v)=\min\{\ell(P):P\text{ là đường đi có hướng từ }u\text{ đến }v\}
\]

Khoảng cách có hướng có thể không đối xứng:

\[
d(u,v)\ne d(v,u)
\]

Ví dụ, nếu chỉ có cung \(A\to B\) trọng số 1, thì:

\[
d(A,B)=1,\qquad d(B,A)=\infty
\]

Trong đồ thị có hướng với trọng số không âm, bất đẳng thức tam giác vẫn đúng khi các khoảng cách hữu hạn: nối đường đi từ \(u\) đến \(v\) với đường đi từ \(v\) đến \(w\) tạo ra một hành trình có hướng từ \(u\) đến \(w\).

Do thiếu tính đối xứng, khoảng cách có hướng thường không phải metric. Một cấu trúc chỉ thỏa không âm, đồng nhất và bất đẳng thức tam giác nhưng không yêu cầu đối xứng đôi khi được gọi là **quasi-metric**; thuật ngữ cụ thể tùy tài liệu.

## 6. Ma trận khoảng cách

Với đồ thị hữu hạn có \(n\) đỉnh \(v_1,\ldots,v_n\), ta có thể biểu diễn mọi khoảng cách bằng **ma trận khoảng cách**:

\[
D=(d(v_i,v_j))_{n\times n}
\]

Phần tử ở hàng \(i\), cột \(j\) là khoảng cách từ \(v_i\) đến \(v_j\).

Đối với đồ thị vô hướng, ma trận khoảng cách đối xứng:

\[
d(v_i,v_j)=d(v_j,v_i)
\]

Các phần tử trên đường chéo chính đều bằng 0. Với đồ thị không liên thông, một số phần tử ngoài đường chéo có thể bằng \(\infty\).

### Ví dụ ma trận khoảng cách

Với đồ thị có trọng số ở phần 2, các khoảng cách ngắn nhất là:

| Từ/đến | A | B | C | D | E |
|---|---:|---:|---:|---:|---:|
| **A** | 0 | 2 | 3 | 5 | 6 |
| **B** | 2 | 0 | 1 | 3 | 4 |
| **C** | 3 | 1 | 0 | 2 | 3 |
| **D** | 5 | 3 | 2 | 0 | 1 |
| **E** | 6 | 4 | 3 | 1 | 0 |

Chẳng hạn, \(d(B,E)=4\) theo đường đi \(B-C-D-E\), có trọng số \(1+2+1=4\). Ma trận đối xứng vì đồ thị vô hướng.

Ma trận khoảng cách hữu ích khi cần tra cứu nhiều cặp đỉnh, phân tích vị trí trung tâm hoặc so sánh cấu trúc mạng.

## 7. Độ lệch tâm, bán kính và đường kính

Khoảng cách giữa từng cặp đỉnh cho phép mô tả vị trí của một đỉnh so với toàn mạng.

### Độ lệch tâm

Với đồ thị hữu hạn liên thông, **độ lệch tâm** (eccentricity) của đỉnh \(v\) là khoảng cách lớn nhất từ \(v\) đến một đỉnh bất kỳ:

\[
\boxed{e(v)=\max_{u\in V}d(v,u)}
\]

Độ lệch tâm cho biết đỉnh \(v\) xa đỉnh khác nhất bao nhiêu. Trong đồ thị có trọng số, giá trị được tính theo tổng trọng số; trong đồ thị không trọng số, nó là số cạnh.

### Bán kính

**Bán kính** (radius) của đồ thị là độ lệch tâm nhỏ nhất:

\[
\boxed{\operatorname{rad}(G)=\min_{v\in V}e(v)}
\]

Bán kính đo khoảng cách xa nhất tốt nhất mà ta có thể đạt được nếu chọn một đỉnh làm vị trí trung tâm.

### Đường kính

**Đường kính** (diameter) là độ lệch tâm lớn nhất:

\[
\boxed{\operatorname{diam}(G)=\max_{v\in V}e(v)}
\]

Tương đương:

\[
\operatorname{diam}(G)=\max_{u,v\in V}d(u,v)
\]

Đường kính là khoảng cách lớn nhất giữa hai đỉnh trong đồ thị.

### Tâm và ngoại vi

- **Tâm đồ thị** (center) là tập các đỉnh có độ lệch tâm bằng bán kính.
- **Ngoại vi** (periphery) là tập các đỉnh có độ lệch tâm bằng đường kính.

Đồ thị có thể có nhiều đỉnh tâm hoặc nhiều đỉnh ngoại vi.

## 8. Ví dụ tính độ lệch tâm, bán kính và đường kính

Dùng ma trận khoảng cách ở phần 6:

| Đỉnh | Khoảng cách xa nhất | Độ lệch tâm |
|---|---|---:|
| A | \(d(A,E)=6\) | 6 |
| B | \(d(B,E)=4\) | 4 |
| C | \(d(C,A)=3\) hoặc \(d(C,E)=3\) | 3 |
| D | \(d(D,A)=5\) | 5 |
| E | \(d(E,A)=6\) | 6 |

Do đó:

\[
\operatorname{rad}(G)=\min\{6,4,3,5,6\}=3
\]

và:

\[
\operatorname{diam}(G)=\max\{6,4,3,5,6\}=6
\]

Tâm đồ thị chỉ gồm đỉnh \(C\), còn ngoại vi gồm \(A,E\).

Ta có bất đẳng thức tổng quát:

\[
\operatorname{rad}(G)\le\operatorname{diam}(G)
\le2\operatorname{rad}(G)
\]

Bất đẳng thức thứ hai có thể chứng minh như sau. Gọi \(c\) là một đỉnh tâm, nên \(e(c)=\operatorname{rad}(G)\). Với hai đỉnh bất kỳ \(u,v\), bất đẳng thức tam giác cho:

\[
d(u,v)\le d(u,c)+d(c,v)
\le2\operatorname{rad}(G)
\]

Lấy giá trị lớn nhất theo mọi \(u,v\), ta được:

\[
\operatorname{diam}(G)\le2\operatorname{rad}(G)
\]

## 9. Đặc điểm khoảng cách trong cây

Trong cây, giữa hai đỉnh bất kỳ có đúng một đường đi đơn. Vì vậy, khoảng cách giữa hai đỉnh bằng độ dài của đường đi duy nhất đó (hoặc tổng trọng số trên đường đi đó nếu cây có trọng số không âm).

Ví dụ:

~~~text
        A
       / \
      B   C
     /     \
    D       E
~~~

Trong cây này:

- \(d(D,B)=1\).
- \(d(D,A)=2\).
- \(d(D,E)=4\), theo đường đi \(D-B-A-C-E\).

Đỉnh \(A\) có độ lệch tâm 2; các đỉnh \(B,C\) có độ lệch tâm 3; các đỉnh \(D,E\) có độ lệch tâm 4. Do đó tâm là \(A\), bán kính bằng 2 và đường kính bằng 4.

Trong cây, một đường kính là đường đi dài nhất giữa hai đỉnh. Với cây không trọng số, tâm nằm ở giữa đường kính; tùy số cạnh trên đường kính, cây có thể có một tâm hoặc hai tâm kề nhau. Với cây có trọng số, vị trí tâm còn phụ thuộc độ dài các cạnh và có thể nằm bên trong một cạnh nếu cho phép chọn điểm trên cạnh.

## 10. Tìm khoảng cách bằng BFS

Với đồ thị không trọng số, thuật toán **BFS** (Breadth-First Search, tìm kiếm theo chiều rộng) tìm được khoảng cách ngắn nhất từ một đỉnh nguồn đến mọi đỉnh có thể tiếp cận.

BFS duyệt đồ thị theo từng lớp:

- Lớp 0 gồm đỉnh nguồn.
- Lớp 1 gồm các đỉnh kề nguồn.
- Lớp 2 gồm các đỉnh có khoảng cách đúng 2 cạnh đến nguồn.
- Các lớp tiếp theo được mở rộng theo thứ tự tăng dần khoảng cách.

Vì hàng đợi xử lý các đỉnh theo thứ tự được phát hiện, lần đầu BFS thăm một đỉnh chính là lúc tìm được khoảng cách ngắn nhất đến đỉnh đó trong đồ thị không trọng số.

~~~text
BFS(G, source):
    for each vertex v:
        distance[v] = infinity

    distance[source] = 0
    queue = [source]

    while queue is not empty:
        u = queue.pop_front()
        for each neighbor v of u:
            if distance[v] == infinity:
                distance[v] = distance[u] + 1
                parent[v] = u
                queue.push_back(v)

    return distance, parent
~~~

Nếu dùng danh sách kề, BFS chạy trong:

\[
O(|V|+|E|)
\]

thời gian. Mảng parent cho phép khôi phục một đường đi ngắn nhất bằng cách lần ngược từ đích về nguồn.

## 11. Tìm khoảng cách trong đồ thị có trọng số

### Dijkstra

Thuật toán Dijkstra tìm đường đi ngắn nhất từ một nguồn đến các đỉnh còn lại khi mọi trọng số cạnh không âm.

Ý tưởng là luôn chọn đỉnh chưa xử lý có khoảng cách tạm thời nhỏ nhất, sau đó thử cải thiện khoảng cách đến các đỉnh kề bằng phép nới lỏng (relaxation):

\[
d[v]\leftarrow\min(d[v],d[u]+w(u,v))
\]

Với hàng đợi ưu tiên và danh sách kề, cách cài đặt phổ biến có độ phức tạp:

\[
O((|V|+|E|)\log|V|)
\]

Không dùng Dijkstra khi có cạnh trọng số âm vì lựa chọn tham lam đỉnh có khoảng cách tạm thời nhỏ nhất có thể khóa một giá trị trước khi phát hiện đường đi rẻ hơn.

### Bellman–Ford

Bellman–Ford cho phép cạnh có trọng số âm và có thể phát hiện chu trình âm có thể tiếp cận từ nguồn. Thuật toán lặp nới lỏng các cạnh tối đa \(|V|-1\) lượt; nếu vẫn còn cạnh có thể nới lỏng sau đó, tồn tại chu trình âm có thể tiếp cận từ nguồn.

Độ phức tạp thời gian thường là:

\[
O(|V||E|)
\]

Nếu có chu trình âm tiếp cận được và có thể đi tới đích cần xét, khoảng cách đến đích không có giá trị nhỏ nhất hữu hạn.

### Floyd–Warshall

Nếu cần khoảng cách giữa mọi cặp đỉnh, thuật toán Floyd–Warshall dùng quy hoạch động để lần lượt cho phép các đỉnh trung gian:

\[
D_{ij}\leftarrow\min(D_{ij},D_{ik}+D_{kj})
\]

Độ phức tạp thời gian là \(O(|V|^3)\), bộ nhớ \(O(|V|^2)\). Thuật toán hỗ trợ cạnh âm nhưng không thể cho khoảng cách hữu hạn đúng nếu có chu trình âm; các giá trị đường chéo âm sau khi chạy có thể báo hiệu chu trình âm.

## 12. So sánh các thuật toán tìm khoảng cách

| Thuật toán | Loại đồ thị | Trọng số | Bài toán thường dùng |
|---|---|---|---|
| BFS | Có hướng hoặc vô hướng | Không trọng số / mọi cạnh cùng trọng số | Một nguồn đến nhiều đỉnh |
| Dijkstra | Có hướng hoặc vô hướng | Không âm | Một nguồn đến nhiều đỉnh |
| Bellman–Ford | Có hướng hoặc vô hướng | Có thể âm, không có chu trình âm ảnh hưởng | Một nguồn đến nhiều đỉnh, phát hiện chu trình âm |
| Floyd–Warshall | Có hướng hoặc vô hướng | Có thể âm, không có chu trình âm | Mọi cặp đỉnh |

Chọn thuật toán dựa trên cấu trúc đồ thị, dấu trọng số và số lượng nguồn/đích cần truy vấn. Không nên chọn thuật toán chỉ dựa vào tên bài toán “đường đi ngắn nhất”.

## 13. Ứng dụng của khoảng cách đồ thị

### Định tuyến và giao thông

Đỉnh biểu diễn giao lộ hoặc thiết bị, cạnh biểu diễn tuyến kết nối. Trọng số có thể là chiều dài, thời gian hoặc chi phí. Đường đi ngắn nhất giúp chọn tuyến có tổng chi phí thấp nhất theo đại lượng đã mô hình hóa.

### Mạng xã hội

Người dùng là đỉnh, quan hệ kết nối là cạnh. Khoảng cách giữa hai người là số liên kết ít nhất phải đi qua. Độ lệch tâm và tâm đồ thị có thể giúp phân tích mức độ gần trung tâm mạng.

### Mạng máy tính

Router hoặc máy chủ là đỉnh, liên kết là cạnh. Trọng số có thể biểu diễn độ trễ, chi phí hoặc mức tiêu thụ tài nguyên. Khoảng cách ngắn nhất theo trọng số hỗ trợ lựa chọn tuyến truyền.

### Phân tích cấu trúc dữ liệu

Trong cây hoặc đồ thị trạng thái, khoảng cách đo số bước chuyển tối thiểu giữa hai trạng thái. BFS tìm số bước ít nhất trong không gian trạng thái không trọng số; Dijkstra phù hợp khi mỗi bước có chi phí khác nhau nhưng không âm.

### Vị trí đặt dịch vụ

Nếu muốn chọn một đỉnh sao cho khoảng cách xa nhất đến mọi đỉnh khác là nhỏ nhất, ta tìm tâm đồ thị:

\[
\arg\min_{v\in V}\max_{u\in V}d(v,u)
\]

Đây là mô hình cơ bản cho việc đặt trung tâm dịch vụ, kho hàng hoặc điểm hỗ trợ sao cho khoảng cách tệ nhất được giảm thiểu.

## 14. Quy trình giải bài toán khoảng cách

Khi gặp một bài toán về khoảng cách đồ thị:

1. **Xác định loại đồ thị:** vô hướng hay có hướng; liên thông hay không.
2. **Xác định đại lượng đo:** số cạnh, chiều dài, thời gian, chi phí hay trọng số khác.
3. **Kiểm tra trọng số:** không trọng số, không âm hay có thể âm.
4. **Viết rõ định nghĩa khoảng cách:** giá trị nhỏ nhất trên mọi đường đi hợp lệ.
5. **Chọn thuật toán:** BFS, Dijkstra, Bellman–Ford hoặc Floyd–Warshall theo giả thiết và yêu cầu truy vấn.
6. **Tính khoảng cách:** ghi lại khoảng cách tạm thời và bước nới lỏng để tránh bỏ sót đường đi tốt hơn.
7. **Kiểm tra đường đi:** khôi phục đường đi tương ứng và cộng lại trọng số để xác minh.
8. **Nếu cần đặc trưng toàn đồ thị:** tính độ lệch tâm, bán kính, đường kính, tâm và ngoại vi.
9. **Kiểm tra tính chất:** đối xứng chỉ áp dụng cho đồ thị vô hướng; bất đẳng thức tam giác áp dụng khi các khoảng cách được xác định phù hợp.

## 15. Những lỗi thường gặp

- **Đếm số đỉnh thay vì số cạnh:** đường đi có \(k\) cạnh chứa \(k+1\) đỉnh, nên độ dài không phải số đỉnh.
- **Dùng tuyến có ít cạnh nhất trong đồ thị có trọng số:** khoảng cách phụ thuộc tổng trọng số, không chỉ số cạnh.
- **Giả định đồ thị có hướng đối xứng:** có thể đi được từ \(u\) đến \(v\) nhưng không đi ngược lại.
- **Xem khoảng cách vô hạn là một số hữu hạn:** \(\infty\) biểu thị không tồn tại đường đi.
- **Khẳng định metric khi có cạnh trọng số 0:** hai đỉnh khác nhau có thể có khoảng cách 0.
- **Dùng Dijkstra với trọng số âm:** điều kiện không âm là thiết yếu cho tính đúng đắn của thuật toán.
- **Bỏ qua chu trình âm:** có thể không tồn tại khoảng cách nhỏ nhất hữu hạn.
- **Nhầm bán kính với đường kính:** bán kính là độ lệch tâm nhỏ nhất; đường kính là độ lệch tâm lớn nhất.
- **Tìm tâm bằng bậc đỉnh lớn nhất:** tâm được xác định bởi khoảng cách xa nhất nhỏ nhất, không phải số cạnh kề trực tiếp.
- **Chỉ tính một số hàng của ma trận khi cần đường kính:** đường kính yêu cầu xét khoảng cách lớn nhất trên mọi cặp đỉnh.

## 16. Tự kiểm tra

**Bài 1.** Trong đồ thị không trọng số, một đường đi có 4 cạnh thì có độ dài bao nhiêu?

Độ dài bằng 4, bất kể dãy đó có 5 đỉnh hay một số lần lặp đỉnh trong hành trình.

**Bài 2.** Nếu \(d(A,B)=3\) và \(d(B,C)=4\), cận nào được suy ra cho \(d(A,C)\)?

Theo bất đẳng thức tam giác:

\[
d(A,C)\le d(A,B)+d(B,C)=7
\]

Đây là cận trên; khoảng cách thực tế có thể nhỏ hơn 7.

**Bài 3.** Vì sao trong đồ thị vô hướng có trọng số dương, \(d(u,v)=d(v,u)\)?

Vì đảo ngược một đường đi từ \(u\) đến \(v\) tạo ra đường đi từ \(v\) đến \(u\) có cùng tổng trọng số.

**Bài 4.** Đồ thị không liên thông có phải metric hữu hạn trên toàn bộ tập đỉnh không?

Không. Có cặp đỉnh không có đường đi nên khoảng cách là \(\infty\). Có thể xét metric riêng trên từng thành phần liên thông.

**Bài 5.** Với các độ lệch tâm \(e(A)=6,e(B)=4,e(C)=3,e(D)=5,e(E)=6\), bán kính và đường kính là bao nhiêu?

\[
\operatorname{rad}(G)=3,\qquad
\operatorname{diam}(G)=6
\]

Tâm là \(C\), ngoại vi là \(A,E\).

**Bài 6.** Chọn thuật toán nào để tìm khoảng cách từ một nguồn trong đồ thị không trọng số?

Dùng BFS, với thời gian \(O(|V|+|E|)\) khi biểu diễn bằng danh sách kề.

**Bài 7.** Khi nào Dijkstra có thể được dùng an toàn?

Khi mọi trọng số cạnh không âm. Nếu có trọng số âm, cần cân nhắc Bellman–Ford hoặc thuật toán phù hợp khác.

Khoảng cách đồ thị là độ dài nhỏ nhất của một đường đi hợp lệ giữa hai đỉnh. Trong đồ thị vô hướng liên thông với trọng số dương, nó tạo thành một metric nhờ tính không âm, đồng nhất, đối xứng và bất đẳng thức tam giác. Việc hiểu rõ các giả thiết về hướng, trọng số và liên thông giúp chọn đúng thuật toán, tính được các đặc trưng như bán kính và đường kính, đồng thời mô hình hóa chính xác chi phí tiếp cận trong mạng lưới.
