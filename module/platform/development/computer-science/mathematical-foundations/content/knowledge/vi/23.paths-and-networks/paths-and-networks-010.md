# Định lý luồng cực đại–lát cắt cực tiểu

Trong **Computer Science Mathematical Foundations**, các mạng có khả năng truyền tải giới hạn xuất hiện trong định tuyến dữ liệu, cấp nước, phân phối hàng hóa, ghép cặp và lập lịch. Ta cần biết lượng hàng hoặc dữ liệu lớn nhất có thể chuyển từ một điểm nguồn đến một điểm đích khi mỗi kết nối có dung lượng hữu hạn. Mô hình phù hợp là **mạng luồng** (flow network).

Một mạng luồng là đồ thị có hướng có gắn dung lượng cho từng cung. Một **luồng khả thi** mô tả lượng đi qua các cung mà không vượt dung lượng và bảo toàn luồng tại các nút trung gian. **Định lý luồng cực đại–lát cắt cực tiểu** khẳng định rằng giá trị luồng lớn nhất từ nguồn đến đích bằng dung lượng của lát cắt nhỏ nhất phân tách nguồn và đích.

Định lý tạo ra mối liên hệ giữa hai bài toán tưởng như khác nhau: tìm cách đẩy nhiều luồng nhất qua mạng và tìm tập kết nối có tổng dung lượng nhỏ nhất mà nếu cắt bỏ sẽ ngăn mọi luồng từ nguồn đến đích. Bài học xây dựng các khái niệm này, giải thích mạng dư và đường tăng luồng, chứng minh định lý, rồi áp dụng vào thuật toán Ford–Fulkerson, Edmonds–Karp và các bài toán ghép cặp.

## 1. Mạng luồng và dung lượng

Một **mạng luồng** (flow network) là đồ thị có hướng:

\[
G=(V,E)
\]

kèm theo:

- Đỉnh nguồn \(s\in V\), nơi luồng bắt đầu.
- Đỉnh đích \(t\in V\), nơi luồng kết thúc, với \(s\ne t\).
- Hàm dung lượng \(c:E\rightarrow\mathbb{R}_{\geq0}\), gán cho mỗi cung một dung lượng hữu hạn, không âm.

Dung lượng \(c(u,v)\) là lượng tối đa có thể truyền qua cung \(u\rightarrow v\). Đơn vị có thể là lít mỗi giây, gói dữ liệu mỗi giây, tấn mỗi ngày hoặc một đơn vị tài nguyên khác.

Mạng luồng thường giả định có hữu hạn đỉnh và cung. Nếu có nhiều cung riêng biệt nối cùng một cặp đỉnh, cần giữ chúng như các cung riêng hoặc gộp dung lượng theo cách phù hợp với mô hình.

### Ví dụ: mạng truyền hàng

Một kho hàng \(s\) chuyển hàng đến điểm nhận \(t\) qua hai trạm trung chuyển \(a,b\):

```mermaid
flowchart LR
    S["Nguồn s"] -->|"3"| A["Trạm a"]
    S -->|"2"| B["Trạm b"]
    A -->|"1"| B
    A -->|"2"| T["Đích t"]
    B -->|"3"| T
```

Các con số trên cung là dung lượng. Ví dụ, cung \(s\rightarrow a\) chuyển tối đa 3 đơn vị; cung \(b\rightarrow t\) chuyển tối đa 3 đơn vị.

## 2. Luồng khả thi

Một **luồng** (flow) là hàm \(f:E\rightarrow\mathbb{R}_{\geq0}\), trong đó \(f(u,v)\) là lượng thực sự đi qua cung \(u\rightarrow v\).

Luồng phải thỏa hai nhóm ràng buộc.

### Ràng buộc dung lượng

Với mọi cung:

\[
\boxed{0\leq f(u,v)\leq c(u,v)}.
\]

Luồng không âm và không vượt dung lượng của cung.

### Bảo toàn luồng

Với mọi đỉnh trung gian \(v\ne s,t\):

\[
\boxed{
\sum_{u:(u,v)\in E}f(u,v)
=
\sum_{w:(v,w)\in E}f(v,w)
}.
\]

Tổng luồng đi vào bằng tổng luồng đi ra. Nút trung gian không tự sinh hoặc làm mất luồng.

Nguồn \(s\) có thể phát luồng nhiều hơn lượng đi vào; đích \(t\) có thể nhận luồng nhiều hơn lượng đi ra. Ta thường không cho phép luồng đi vào nguồn hoặc đi ra khỏi đích trong mô hình chuẩn; nếu mạng có các cung như vậy, chúng không làm tăng giá trị luồng và có thể được xử lý riêng.

## 3. Giá trị của luồng

**Giá trị luồng** (flow value), ký hiệu \(|f|\), là lượng luồng ròng rời khỏi nguồn:

\[
\boxed{
|f|=
\sum_{v:(s,v)\in E}f(s,v)
-
\sum_{u:(u,s)\in E}f(u,s)
}.
\]

Theo bảo toàn luồng, giá trị này cũng bằng lượng luồng ròng đi vào đích:

\[
|f|=
\sum_{u:(u,t)\in E}f(u,t)
-
\sum_{v:(t,v)\in E}f(t,v).
\]

Trong mạng chuẩn không có cung đi vào nguồn hoặc đi ra khỏi đích, các số hạng thứ hai bằng 0. Khi đó giá trị luồng đơn giản là tổng luồng trên các cung rời nguồn, đồng thời bằng tổng luồng đi vào đích.

Bài toán **luồng cực đại** (maximum flow) yêu cầu tìm luồng khả thi có giá trị lớn nhất.

## 4. Lát cắt nguồn–đích

Một **lát cắt s–t** (s–t cut) là cách phân hoạch tập đỉnh thành hai tập rời nhau \(S,T\) sao cho:

\[
S\cup T=V,\qquad S\cap T=\varnothing,
\]

và:

\[
s\in S,\qquad t\in T.
\]

Các cung đi từ \(S\) sang \(T\) là những cung bị cắt theo chiều ra khỏi phía nguồn. **Dung lượng lát cắt** là tổng dung lượng của các cung này:

\[
\boxed{
c(S,T)=
\sum_{\substack{u\in S,\ v\in T\\(u,v)\in E}}
c(u,v)
}.
\]

Chỉ tính các cung có hướng từ \(S\) sang \(T\). Cung đi từ \(T\) về \(S\) không được cộng vào dung lượng lát cắt theo định nghĩa này.

### Ví dụ

Trong mạng ở phần 1, chọn:

\[
S=\{s,a,b\},\qquad T=\{t\}.
\]

Các cung từ \(S\) sang \(T\) là \(a\rightarrow t\) có dung lượng 2 và \(b\rightarrow t\) có dung lượng 3. Vì vậy:

\[
c(S,T)=2+3=5.
\]

Một lát cắt có dung lượng nhỏ giới hạn lượng luồng có thể đi từ nguồn sang đích.

## 5. Mọi luồng đều bị chặn bởi mọi lát cắt

Với một luồng khả thi \(f\) và một lát cắt \((S,T)\), ta có:

\[
\boxed{|f|\leq c(S,T)}.
\]

Đây là **bất đẳng thức luồng–lát cắt** (flow–cut inequality), đôi khi được gọi là tính yếu đối ngẫu giữa luồng và lát cắt.

### Giải thích

Cộng phương trình bảo toàn luồng của tất cả đỉnh trong \(S\), ngoại trừ nguồn. Các luồng nội bộ giữa hai đỉnh đều thuộc \(S\) triệt tiêu theo hai chiều vào và ra. Phần còn lại là:

\[
|f|=
\sum_{\substack{u\in S,v\in T}}f(u,v)
-
\sum_{\substack{u\in T,v\in S}}f(u,v).
\]

Vì luồng không âm:

\[
|f|
\leq
\sum_{\substack{u\in S,v\in T}}f(u,v).
\]

Và vì mỗi cung không vượt dung lượng:

\[
\sum_{\substack{u\in S,v\in T}}f(u,v)
\leq
\sum_{\substack{u\in S,v\in T}}c(u,v)
=c(S,T).
\]

Do đó:

\[
|f|\leq c(S,T).
\]

Hệ quả: giá trị của mọi luồng khả thi không thể vượt dung lượng của bất kỳ lát cắt nguồn–đích nào. Đặc biệt:

\[
\text{giá trị luồng cực đại}
\leq
\text{dung lượng lát cắt cực tiểu}.
\]

Định lý luồng cực đại–lát cắt cực tiểu cho biết hai vế thực ra bằng nhau.

## 6. Mạng dư và khả năng điều chỉnh luồng

Để tăng giá trị luồng, ta cần biết còn có thể gửi thêm bao nhiêu qua mỗi cung và có thể hoàn tác một phần luồng đã gửi hay không. Ta dùng **mạng dư** (residual network).

Với một cung gốc \(u\rightarrow v\), dung lượng dư theo chiều thuận là:

\[
\boxed{c_f(u,v)=c(u,v)-f(u,v)}.
\]

Nếu còn dung lượng chưa dùng, ta có thể gửi thêm luồng theo chiều \(u\rightarrow v\).

Mạng dư cũng có cung ngược \(v\rightarrow u\) với dung lượng dư:

\[
\boxed{c_f(v,u)=f(u,v)}.
\]

Cung ngược biểu diễn khả năng giảm luồng đã gửi trên cung gốc \(u\rightarrow v\). Nó cho phép thuật toán điều chỉnh quyết định trước đó để tìm cách phân phối luồng tốt hơn.

Cần phân biệt cung ngược dư với cung gốc thật sự có chiều ngược lại. Nếu mạng ban đầu có cả \(u\rightarrow v\) và \(v\rightarrow u\), cần lưu thông tin dư riêng cho từng cung gốc hoặc dùng cấu trúc cạnh dư có chỉ số cạnh ngược để không trộn lẫn hai ý nghĩa.

Một cung dư chỉ tồn tại khi dung lượng dư dương.

## 7. Đường tăng luồng và nút thắt cổ chai

Một **đường tăng luồng** (augmenting path) là đường đi từ \(s\) đến \(t\) trong mạng dư, chỉ đi qua các cung có dung lượng dư dương.

Với đường tăng luồng \(P\), lượng có thể tăng thêm bị giới hạn bởi dung lượng dư nhỏ nhất trên đường. Giá trị này gọi là **nút thắt cổ chai** (bottleneck capacity):

\[
\boxed{
\Delta=\min_{e\in P}c_f(e)
}.
\]

Ta tăng luồng thêm \(\Delta\) trên các cung dư thuận và giảm luồng tương ứng trên các cung dư ngược. Sau khi cập nhật, các ràng buộc dung lượng và bảo toàn luồng vẫn được giữ.

### Ví dụ

Giả sử đường tăng luồng:

\[
s\rightarrow a\rightarrow b\rightarrow t
\]

có dung lượng dư lần lượt là 3, 1 và 4. Nút thắt cổ chai là:

\[
\Delta=\min(3,1,4)=1.
\]

Ta chỉ có thể tăng thêm 1 đơn vị trên toàn bộ đường này, vì cung \(a\rightarrow b\) là giới hạn.

## 8. Thuật toán Ford–Fulkerson

Thuật toán **Ford–Fulkerson** lặp lại việc tìm đường tăng luồng trong mạng dư:

1. Khởi tạo luồng bằng 0 trên mọi cung.
2. Tạo mạng dư tương ứng với luồng hiện tại.
3. Tìm một đường tăng luồng từ \(s\) đến \(t\).
4. Tính nút thắt cổ chai \(\Delta\).
5. Cập nhật luồng theo đường đó.
6. Lặp lại đến khi không còn đường tăng luồng.

Khi không còn đường tăng luồng, luồng hiện tại là cực đại. Kết luận này được giải thích bằng định lý ở phần sau.

Ford–Fulkerson là một khuôn khổ thuật toán; cách tìm đường tăng luồng có thể khác nhau. Nếu chọn đường tùy ý, thời gian chạy có thể phụ thuộc mạnh vào thứ tự lựa chọn.

### Dung lượng nguyên

Nếu tất cả dung lượng là số nguyên, bắt đầu từ luồng 0 và mỗi lần tăng theo nút thắt cổ chai nguyên, mọi luồng sau mỗi vòng lặp vẫn nguyên. Mỗi lần tăng làm giá trị luồng tăng ít nhất 1.

Nếu giá trị luồng cực đại là \(F\), thuật toán thực hiện không quá \(F\) lần tăng. Với cách tìm một đường trong \(O(|E|)\), ta có chặn thời gian \(O(|E|F)\). Đây là chặn giả đa thức: \(F\) có thể rất lớn so với số bit cần để mã hóa dung lượng.

Với dung lượng thực tùy ý, cách chọn đường tăng có thể khiến Ford–Fulkerson không kết thúc trong một số trường hợp. Dùng BFS như Edmonds–Karp cho bảo đảm thời gian đa thức.

## 9. Edmonds–Karp: chọn đường tăng ngắn nhất

**Edmonds–Karp** là biến thể Ford–Fulkerson luôn tìm đường tăng có ít cung nhất trong mạng dư bằng BFS.

Vì BFS chọn đường ngắn nhất theo số cạnh, số lần một cung trở thành nút thắt cổ chai bị giới hạn. Phân tích chuẩn cho thời gian:

\[
\boxed{O(|V||E|^2)}.
\]

Độ phức tạp này không phụ thuộc vào giá trị số của dung lượng, nên là thời gian đa thức theo kích thước đồ thị.

Với mạng thưa, danh sách kề và cấu trúc cạnh dư giúp lưu trữ hiệu quả. Một cạnh dư thường lưu:

- Đỉnh đích.
- Dung lượng dư hiện tại.
- Chỉ số cạnh ngược trong danh sách của đỉnh đích.

Cấu trúc này hỗ trợ cập nhật dung lượng thuận và ngược trong thời gian hằng cho mỗi cạnh trên đường tăng.

## 10. Chứng minh định lý luồng cực đại–lát cắt cực tiểu

**Định lý:** Trong một mạng luồng hữu hạn với dung lượng hữu hạn, không âm trên các cung, giá trị của luồng cực đại bằng dung lượng của lát cắt nguồn–đích cực tiểu:

\[
\boxed{
\max_f |f|=\min_{(S,T)}c(S,T)
}.
\]

### Chiều thứ nhất

Theo bất đẳng thức luồng–lát cắt, với mọi luồng khả thi \(f\) và mọi lát cắt \((S,T)\):

\[
|f|\leq c(S,T).
\]

Do đó, giá trị luồng cực đại không thể lớn hơn dung lượng lát cắt cực tiểu.

### Chiều còn lại

Xét một luồng cực đại \(f\). Khi luồng đã cực đại, không còn đường tăng luồng từ \(s\) đến \(t\) trong mạng dư; nếu còn, ta có thể tăng luồng theo đường đó, trái với tính cực đại.

Gọi \(S\) là tập tất cả đỉnh có thể đi đến từ \(s\) bằng các cung dư có dung lượng dương. Đặt:

\[
T=V\setminus S.
\]

Ta có \(s\in S\). Vì không còn đường tăng luồng đến \(t\), nên \(t\notin S\). Do đó \((S,T)\) là một lát cắt s–t.

Xét các cung gốc đi từ \(S\) sang \(T\). Nếu một cung như vậy chưa bão hòa, nó còn dung lượng dư dương và cho phép đi từ một đỉnh trong \(S\) sang một đỉnh trong \(T\), mâu thuẫn với định nghĩa \(S\). Vì thế mọi cung từ \(S\) sang \(T\) đều bão hòa:

\[
f(u,v)=c(u,v).
\]

Xét các cung gốc đi từ \(T\) sang \(S\). Nếu một cung như vậy mang luồng dương, cung dư ngược của nó sẽ đi từ \(S\) sang \(T\) với dung lượng dương. Điều này cũng mâu thuẫn với định nghĩa \(S\). Vì thế:

\[
f(u,v)=0
\quad\text{với mọi cung }u\in T,v\in S.
\]

Dùng công thức luồng ròng qua lát cắt:

\[
\begin{aligned}
|f|
&=\sum_{\substack{u\in S,v\in T}}f(u,v)
-\sum_{\substack{u\in T,v\in S}}f(u,v)\\
&=\sum_{\substack{u\in S,v\in T}}c(u,v)\\
&=c(S,T).
\end{aligned}
\]

Ta đã tìm được một lát cắt có dung lượng đúng bằng giá trị luồng cực đại. Kết hợp với bất đẳng thức ở chiều thứ nhất, suy ra:

\[
\max_f |f|=\min_{(S,T)}c(S,T).
\]

Định lý được chứng minh.

## 11. Ví dụ đầy đủ: luồng cực đại bằng 5

Xét mạng ở phần 1:

- \(s\rightarrow a\): dung lượng 3.
- \(s\rightarrow b\): dung lượng 2.
- \(a\rightarrow b\): dung lượng 1.
- \(a\rightarrow t\): dung lượng 2.
- \(b\rightarrow t\): dung lượng 3.

Ta có thể gửi luồng theo ba đường:

| Đường tăng | Lượng gửi |
|---|---:|
| \(s\rightarrow a\rightarrow t\) | 2 |
| \(s\rightarrow b\rightarrow t\) | 2 |
| \(s\rightarrow a\rightarrow b\rightarrow t\) | 1 |
| **Tổng** | **5** |

Luồng cuối cùng trên từng cung:

| Cung | Dung lượng | Luồng |
|---|---:|---:|
| \(s\rightarrow a\) | 3 | 3 |
| \(s\rightarrow b\) | 2 | 2 |
| \(a\rightarrow b\) | 1 | 1 |
| \(a\rightarrow t\) | 2 | 2 |
| \(b\rightarrow t\) | 3 | 3 |

Mọi cung đều thỏa ràng buộc dung lượng. Tại a, luồng vào là 3 và luồng ra là \(2+1=3\). Tại b, luồng vào là \(2+1=3\), bằng luồng ra là 3. Vì vậy, đây là luồng khả thi có giá trị 5.

Chọn lát cắt:

\[
S=\{s,a,b\},\qquad T=\{t\}.
\]

Dung lượng lát cắt:

\[
c(S,T)=c(a,t)+c(b,t)=2+3=5.
\]

Ta có luồng khả thi giá trị 5 và lát cắt dung lượng 5. Theo bất đẳng thức luồng–lát cắt, không luồng nào có thể vượt 5. Vì vậy, luồng đang xét là cực đại và lát cắt đang xét là cực tiểu.

## 12. Tìm lát cắt cực tiểu từ mạng dư

Sau khi thuật toán luồng cực đại kết thúc, ta có thể tìm một lát cắt cực tiểu bằng BFS hoặc DFS trên mạng dư:

1. Bắt đầu từ nguồn \(s\).
2. Chỉ đi qua các cung dư có dung lượng dương.
3. Gọi \(S\) là tập đỉnh đã thăm.
4. Đặt \(T=V\setminus S\).
5. Lấy các cung gốc từ \(S\) sang \(T\); chúng tạo thành lát cắt cực tiểu.

Các cung từ \(S\) sang \(T\) đều bão hòa. Không có luồng dương đi từ \(T\) về \(S\). Vì vậy, dung lượng lát cắt bằng giá trị luồng cực đại.

Cách này không chỉ trả về một con số luồng cực đại mà còn cung cấp chứng cứ tối ưu dưới dạng lát cắt.

## 13. Cài đặt Edmonds–Karp bằng Python

Cài đặt dưới đây dùng danh sách kề với cạnh dư có chỉ số cạnh ngược. Mỗi cạnh gốc có một cạnh dư ngược riêng, nên việc cập nhật luồng không làm lẫn các cung song song hoặc cung gốc ngược chiều.

```python
from collections import deque


def add_edge(graph, u, v, capacity):
    if capacity < 0:
        raise ValueError("Capacity must be non-negative")

    forward = [v, capacity, len(graph[v])]
    reverse = [u, 0, len(graph[u])]

    graph[u].append(forward)
    graph[v].append(reverse)


def edmonds_karp(graph, source, sink):
    max_flow = 0
    n = len(graph)

    while True:
        parent = [None] * n
        parent[source] = (-1, -1)
        queue = deque([source])

        while queue and parent[sink] is None:
            u = queue.popleft()

            for edge_index, edge in enumerate(graph[u]):
                v, residual_capacity, reverse_index = edge

                if residual_capacity > 0 and parent[v] is None:
                    parent[v] = (u, edge_index)
                    queue.append(v)

                    if v == sink:
                        break

        if parent[sink] is None:
            break

        bottleneck = float("inf")
        v = sink

        while v != source:
            u, edge_index = parent[v]
            bottleneck = min(
                bottleneck,
                graph[u][edge_index][1]
            )
            v = u

        v = sink

        while v != source:
            u, edge_index = parent[v]
            edge = graph[u][edge_index]
            reverse_index = edge[2]

            edge[1] -= bottleneck
            graph[v][reverse_index][1] += bottleneck
            v = u

        max_flow += bottleneck

    return max_flow


# Dinh danh bang chi so: s=0, a=1, b=2, t=3
graph = [[] for _ in range(4)]

add_edge(graph, 0, 1, 3)
add_edge(graph, 0, 2, 2)
add_edge(graph, 1, 2, 1)
add_edge(graph, 1, 3, 2)
add_edge(graph, 2, 3, 3)

print(edmonds_karp(graph, 0, 3))  # 5
```

Hàm thay đổi trực tiếp dung lượng dư trong cấu trúc `graph`. Nếu cần chạy lại trên cùng mạng ban đầu, hãy dựng lại mạng hoặc tạo bản sao sâu của cấu trúc cạnh dư trước khi gọi hàm.

Cài đặt minh họa giá trị luồng cực đại. Để khôi phục luồng trên từng cung gốc, có thể lưu tham chiếu hoặc chỉ số của cạnh thuận và suy ra luồng hiện tại từ dung lượng dư của cạnh ngược tương ứng.

## 14. Ứng dụng: ghép cặp hai phía

Một **đồ thị hai phía** (bipartite graph) có tập đỉnh chia thành hai nhóm \(L\) và \(R\), trong đó mọi cạnh nối một đỉnh ở \(L\) với một đỉnh ở \(R\).

Bài toán ghép cặp cực đại (maximum bipartite matching) tìm số cặp lớn nhất sao cho mỗi đỉnh chỉ xuất hiện trong nhiều nhất một cặp.

Ta chuyển bài toán thành mạng luồng:

- Thêm nguồn \(s\), nối đến mỗi đỉnh \(u\in L\) bằng cung dung lượng 1.
- Với mỗi cạnh tương thích \(u\in L,v\in R\), thêm cung \(u\rightarrow v\) dung lượng 1.
- Nối mỗi đỉnh \(v\in R\) đến đích \(t\) bằng cung dung lượng 1.

Mỗi đơn vị luồng trên đường \(s\rightarrow u\rightarrow v\rightarrow t\) biểu diễn một cặp được ghép. Dung lượng 1 bảo đảm mỗi người hoặc tài nguyên chỉ được ghép một lần.

Vì dung lượng nguyên, tồn tại luồng cực đại nguyên; mỗi cung giữa hai phía có luồng 0 hoặc 1. Do đó, giá trị luồng cực đại bằng kích thước ghép cặp cực đại.

Ứng dụng:

- Ghép sinh viên vào đề tài hoặc vị trí thực tập.
- Ghép nhân viên với ca làm phù hợp.
- Ghép công việc với máy có khả năng thực hiện.
- Ghép người dùng với tài nguyên có giới hạn.

## 15. Ứng dụng: đường đi rời cạnh và định lý Menger

Nếu đặt dung lượng 1 cho mỗi cung, luồng nguyên có thể phân rã thành các đường đi đơn vị từ nguồn đến đích cùng một số chu trình. Bỏ qua các chu trình, giá trị luồng cho biết số đường đi có thể chọn sao cho không dùng chung cung.

Định lý luồng cực đại–lát cắt cực tiểu khi đó dẫn đến kết quả quan trọng: số đường đi có hướng rời cạnh lớn nhất từ \(s\) đến \(t\) bằng số cung ít nhất cần loại bỏ để ngăn mọi đường đi từ \(s\) đến \(t\), với cách hiểu rời cạnh và lát cắt phù hợp.

Đây là một dạng của **định lý Menger**. Kết quả giúp đánh giá độ dự phòng của mạng: nếu phải loại bỏ nhiều kết nối mới làm mạng mất khả năng đi từ nguồn đến đích, mạng có khả năng chịu lỗi tốt hơn theo tiêu chí đó.

## 16. Mô hình hóa bài toán thực tế thành mạng luồng

Khi chuyển một bài toán thành mạng luồng, hãy xác định rõ:

1. **Nguồn:** nơi tài nguyên hoặc dữ liệu bắt đầu.
2. **Đích:** nơi tài nguyên cần đến.
3. **Nút trung gian:** các trạm, công đoạn, người hoặc trạng thái trung chuyển.
4. **Cung:** một bước truyền hoặc quan hệ có chiều.
5. **Dung lượng:** giới hạn tối đa trên mỗi bước.
6. **Bảo toàn:** các nút trung gian không tự tạo hoặc mất tài nguyên.
7. **Mục tiêu:** tối đa hóa lượng chuyển từ nguồn đến đích.

Không phải bài toán phân phối nào cũng phù hợp trực tiếp với một mạng luồng đơn giản. Nếu một nút có giới hạn tổng lượng xử lý trên tất cả các cung vào hoặc ra, cần biểu diễn giới hạn nút bằng cách tách nút thành hai đỉnh và nối chúng bằng một cung có dung lượng giới hạn. Nếu có chi phí cho mỗi đơn vị luồng, bài toán có thể cần mô hình luồng chi phí cực tiểu.

## 17. Những lỗi thường gặp

| Lỗi | Cách hiểu đúng |
|---|---|
| Cho luồng vượt dung lượng cung | Mọi cung phải thỏa \(0\leq f(e)\leq c(e)\). |
| Không bảo toàn luồng ở nút trung gian | Tổng vào phải bằng tổng ra tại mọi nút khác nguồn và đích. |
| Cộng cả cung từ \(T\) sang \(S\) vào dung lượng lát cắt | Dung lượng lát cắt chỉ cộng cung gốc có hướng từ \(S\) sang \(T\). |
| Nghĩ cung dư ngược là kết nối có sẵn trong mạng gốc | Cung dư ngược biểu diễn khả năng hủy luồng đã gửi. |
| Không cập nhật dung lượng dư ngược | Cập nhật cả hai chiều để thuật toán có thể điều chỉnh luồng trước đó. |
| Dùng đường đi không có dung lượng dư dương | Đường tăng luồng chỉ gồm cung dư có dung lượng dương. |
| Chọn lượng tăng lớn hơn nút thắt cổ chai | Mức tăng tối đa là dung lượng dư nhỏ nhất trên đường. |
| Kết luận cực đại chỉ vì đã tìm được một luồng lớn | Cần không còn đường tăng hoặc có lát cắt cùng dung lượng để chứng minh tối ưu. |
| Cho rằng Ford–Fulkerson luôn có thời gian đa thức | Với cách chọn đường tùy ý, thời gian có thể phụ thuộc giá trị dung lượng; Edmonds–Karp có chặn \(O(VE^2)\). |
| Nhầm luồng cực đại với đường đi ngắn nhất | Luồng cực đại tối đa hóa tổng lượng truyền; đường đi ngắn nhất tối thiểu hóa chi phí hoặc độ dài của một lộ trình. |
| Nhầm ghép cặp cực đại với ghép cặp có tổng trọng số tối ưu | Mạng luồng cơ bản giải bài toán số cặp tối đa; tối ưu trọng số cần mô hình min-cost flow hoặc thuật toán khác. |

## 18. Tự kiểm tra

**Câu 1.** Mạng luồng gồm những thành phần nào?

**Gợi ý:** Đồ thị có hướng, nguồn, đích và hàm dung lượng không âm trên các cung.

**Câu 2.** Luồng khả thi phải thỏa những điều kiện nào?

**Gợi ý:** Không vượt dung lượng và bảo toàn luồng ở mọi đỉnh trung gian.

**Câu 3.** Dung lượng của lát cắt \((S,T)\) được tính từ những cung nào?

**Gợi ý:** Chỉ các cung gốc có hướng từ \(S\) sang \(T\).

**Câu 4.** Cung dư ngược có ý nghĩa gì?

**Gợi ý:** Nó cho phép giảm lượng luồng đã gửi trên cung gốc theo chiều ngược lại.

**Câu 5.** Nút thắt cổ chai của một đường tăng luồng là gì?

**Gợi ý:** Dung lượng dư nhỏ nhất trên các cung của đường đó.

**Câu 6.** Phát biểu định lý luồng cực đại–lát cắt cực tiểu.

**Gợi ý:** Giá trị luồng cực đại bằng dung lượng lát cắt s–t nhỏ nhất.

**Câu 7.** Vì sao không còn đường tăng luồng chứng minh luồng hiện tại là cực đại?

**Gợi ý:** Tập đỉnh còn đi tới được từ nguồn trong mạng dư tạo thành một lát cắt có dung lượng đúng bằng giá trị luồng hiện tại.

**Câu 8.** Vì sao bài toán ghép cặp hai phía có thể chuyển thành bài toán luồng?

**Gợi ý:** Mỗi đường đơn vị từ nguồn qua một đỉnh trái, một đỉnh phải rồi đến đích biểu diễn một cặp; dung lượng 1 giới hạn mỗi đỉnh chỉ được ghép một lần.

## 19. Kết nối với các chủ đề tiếp theo

Định lý luồng cực đại–lát cắt cực tiểu nối một bài toán tối ưu luồng với một chứng cứ cấu trúc về giới hạn của mạng. Luồng khả thi mô tả cách phân phối tài nguyên; lát cắt mô tả nút thắt giới hạn mọi phương án; mạng dư cho phép thuật toán tìm và điều chỉnh luồng cho đến khi đạt tối ưu.

Trong khoa học máy tính, định lý là nền tảng cho ghép cặp hai phía, phân tích độ tin cậy mạng, định tuyến và các bài toán phân phối tài nguyên. Khi giải một bài toán, hãy xác định nguồn, đích, cung, dung lượng và điều kiện bảo toàn trước; sau đó dùng đường tăng luồng để tìm nghiệm và lát cắt để chứng minh nghiệm tối ưu.