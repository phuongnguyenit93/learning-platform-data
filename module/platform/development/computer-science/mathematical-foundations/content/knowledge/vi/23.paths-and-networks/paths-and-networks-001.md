# Đường đi ngắn nhất và các giả thiết về trọng số

Trong module **Computer Science Mathematical Foundations**, đồ thị mô hình hóa mạng giao thông, mạng máy tính, quan hệ phụ thuộc và nhiều hệ thống có các lựa chọn di chuyển. Bài toán đường đi ngắn nhất tìm một hành trình từ đỉnh nguồn đến đỉnh đích sao cho tổng chi phí nhỏ nhất. Thuật toán phù hợp phụ thuộc trực tiếp vào giả thiết về trọng số cạnh: đồ thị không trọng số, trọng số không âm, có trọng số âm nhưng không có chu trình âm, hay có chu trình âm có thể ảnh hưởng đến đích.

## 1. Đồ thị có trọng số

Một đồ thị có trọng số được mô tả bởi:

```text
G = (V, E, w)
```

Trong đó `V` là tập đỉnh, `E` là tập cạnh hoặc cung, và `w` gán một số thực cho mỗi cạnh/cung. Với cạnh có hướng `(u,v)`, trọng số được viết `w(u,v)`. Với đồ thị vô hướng, trọng số của cạnh `{u,v}` không phụ thuộc chiều đi.

Trọng số có thể biểu diễn:

- Khoảng cách địa lý hoặc thời gian di chuyển.
- Chi phí tiền tệ, năng lượng hoặc mức tiêu thụ tài nguyên.
- Độ trễ truyền dữ liệu giữa các nút mạng.
- Một đại lượng cần tối thiểu hóa trong mô hình.

Không phải lúc nào trọng số cũng là khoảng cách vật lý. Khi xây dựng mô hình, cần nói rõ ý nghĩa và đơn vị của `w` để phép cộng trọng số có ý nghĩa.

## 2. Đường đi, hành trình và chi phí

Một hành trình từ `s` đến `t` là dãy đỉnh:

```text
P = (v₀, v₁, ..., vₖ)
v₀ = s, vₖ = t
```

trong đó mỗi cặp liên tiếp được nối bởi một cạnh hoặc cung hợp lệ. Nếu hành trình không lặp đỉnh, ta thường gọi là đường đi đơn. Khi cho phép lặp đỉnh hoặc cạnh, nó có thể đi qua chu trình và thường được gọi là walk hay hành trình.

**Độ dài theo số cạnh** của hành trình là `k`. **Chi phí có trọng số** là tổng trọng số các cạnh được đi qua:

```text
w(P) = Σᵢ₌₁ᵏ w(vᵢ₋₁, vᵢ)
```

Trong đồ thị không trọng số, mỗi cạnh được xem có chi phí `1`, nên chi phí bằng số cạnh. Trong đồ thị có trọng số, hành trình ít cạnh nhất chưa chắc có tổng chi phí nhỏ nhất.

Ví dụ:

```text
s → a → t: 2 cạnh, chi phí 4 + 7 = 11
s → b → c → t: 3 cạnh, chi phí 2 + 1 + 2 = 5
```

Hành trình thứ hai dài hơn theo số cạnh nhưng rẻ hơn theo trọng số. Vì vậy phải xác định đại lượng cần tối thiểu hóa trước khi chọn thuật toán.

## 3. Bài toán đường đi ngắn nhất

Cho đồ thị có trọng số `G`, nguồn `s` và đích `t`. Ta muốn tìm hành trình `P` từ `s` đến `t` sao cho `w(P)` nhỏ nhất.

Khoảng cách ngắn nhất được ký hiệu:

```text
δ(s,t) = min { w(P) | P là hành trình từ s đến t }
```

Nếu không tồn tại hành trình từ `s` đến `t`, ta đặt `δ(s,t)=∞`.

Trong đồ thị hữu hạn không có chu trình âm có thể nằm trên một hành trình từ `s` đến `t`, nếu có hành trình thì tồn tại một hành trình ngắn nhất. Nếu có chu trình âm đi tới được từ `s` và từ chu trình đó đi tiếp được tới `t`, ta có thể lặp chu trình để giảm chi phí không giới hạn; khi đó không tồn tại giá trị nhỏ nhất hữu hạn.

### 3.1. Bài toán một nguồn và mọi cặp

- **Một nguồn, một đích:** tìm `δ(s,t)` cho một cặp `s,t`.
- **Một nguồn, mọi đích:** tìm `δ(s,v)` với mọi `v∈V`.
- **Mọi cặp đỉnh:** tìm `δ(u,v)` cho mọi cặp `u,v∈V`.

Thuật toán và chi phí tính toán khác nhau tùy phạm vi yêu cầu. Nếu chỉ cần một nguồn, chạy thuật toán một nguồn thường hiệu quả hơn việc giải riêng mọi cặp.

## 4. Giả thiết về trọng số quyết định thuật toán

Không có một thuật toán đường đi ngắn nhất nào phù hợp cho mọi loại trọng số. Bảng sau tóm tắt các lựa chọn phổ biến:

| Điều kiện của đồ thị | Thuật toán thường dùng | Thời gian tiêu biểu |
|---|---|---:|
| Không trọng số hoặc mọi cạnh có cùng chi phí dương | BFS | `O(V+E)` |
| Trọng số không âm | Dijkstra | `O((V+E) log V)` với heap nhị phân và danh sách kề |
| Có trọng số âm, không có chu trình âm có thể đi tới từ nguồn | Bellman–Ford | `O(VE)` |
| Đồ thị có hướng không chu trình (DAG), trọng số có thể âm | Sắp xếp topo kết hợp thư giãn cạnh | `O(V+E)` |
| Mọi cặp đỉnh, đồ thị vừa phải | Floyd–Warshall | `O(V³)` |

Độ phức tạp còn phụ thuộc cấu trúc dữ liệu, cách biểu diễn đồ thị và yêu cầu đầu ra. Các giả thiết trong bảng là điều kiện quan trọng để thuật toán trả về kết quả đúng.

## 5. Đồ thị không trọng số: BFS

Khi mỗi cạnh có cùng chi phí dương, tối thiểu hóa tổng chi phí tương đương tối thiểu hóa số cạnh. **Breadth-First Search (BFS)** khám phá đồ thị theo từng lớp khoảng cách:

- Lớp `0`: nguồn `s`.
- Lớp `1`: các đỉnh cách `s` một cạnh.
- Lớp `2`: các đỉnh có đường đi ngắn nhất gồm hai cạnh.
- Tiếp tục theo thứ tự tăng dần số cạnh.

Vì hàng đợi xử lý đỉnh theo thứ tự được phát hiện, lần đầu BFS thăm một đỉnh là qua một đường đi có số cạnh nhỏ nhất.

### 5.1. Mã giả BFS

```text
BFS(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL

    dist[s] = 0
    queue = [s]

    while queue is not empty:
        u = queue.pop_front()
        for each neighbor v of u:
            if dist[v] == ∞:
                dist[v] = dist[u] + 1
                parent[v] = u
                queue.push_back(v)
```

`parent` lưu đỉnh đứng trước trên cây BFS. Có thể lần ngược từ đích về nguồn để khôi phục một đường đi ngắn nhất.

Với danh sách kề, BFS chạy trong `O(V+E)` thời gian và `O(V)` bộ nhớ phụ trợ. Trong đồ thị vô hướng, mỗi cạnh được xét tối đa hai lần.

## 6. Trọng số không âm: thuật toán Dijkstra

Thuật toán **Dijkstra** giải bài toán đường đi ngắn nhất từ một nguồn khi mọi trọng số cạnh đều không âm:

```text
w(e) ≥ 0 với mọi cạnh e
```

Ý tưởng là luôn chọn đỉnh chưa chốt có nhãn khoảng cách tạm thời nhỏ nhất. Khi chọn đỉnh `u`, thuật toán chốt khoảng cách của `u`, sau đó thử cải thiện khoảng cách đến các đỉnh kề bằng cách đi qua `u`.

### 6.1. Khởi tạo

```text
dist[s] = 0
dist[v] = ∞ với v ≠ s
parent[v] = NIL
```

`dist[v]` là chi phí tốt nhất đã biết từ nguồn đến `v`; `parent[v]` ghi nhận đỉnh trước `v` trên đường đi đang được chọn.

### 6.2. Thư giãn cạnh

Với cạnh `(u,v)` có trọng số `w(u,v)`, phép **thư giãn** (relaxation) kiểm tra xem đi qua `u` có cải thiện khoảng cách tới `v` hay không:

```text
if dist[u] + w(u,v) < dist[v]:
    dist[v] = dist[u] + w(u,v)
    parent[v] = u
```

Phép thư giãn chỉ cập nhật khi tìm được chi phí nhỏ hơn. Nếu hai hành trình có cùng chi phí, có thể giữ một đường đi bất kỳ hoặc lưu nhiều tiền nhiệm nếu cần liệt kê mọi đường đi ngắn nhất.

### 6.3. Mã giả Dijkstra

```text
DIJKSTRA(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL
    dist[s] = 0

    priority_queue = {(0, s)}

    while priority_queue is not empty:
        (d, u) = extract_min(priority_queue)
        if d != dist[u]:
            continue

        for each edge (u, v) with weight w:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                insert(priority_queue, (dist[v], v))
```

Trong cách cài đặt dùng hàng đợi ưu tiên có thể chứa nhiều bản ghi cho cùng một đỉnh, điều kiện `d != dist[u]` bỏ qua bản ghi cũ đã lỗi thời. Một cách cài đặt khác dùng thao tác decrease-key.

Với danh sách kề và heap nhị phân, độ phức tạp thường là `O((V+E) log V)`. Dùng mảng đơn giản để tìm đỉnh nhỏ nhất có thể dẫn đến `O(V²+E)`.

### 6.4. Vì sao Dijkstra cần trọng số không âm?

Khi Dijkstra chọn đỉnh chưa chốt `u` có nhãn nhỏ nhất, thuật toán dựa vào tính chất: đi tiếp qua các cạnh không âm không thể làm chi phí giảm xuống thấp hơn nhãn hiện tại theo cách khiến một đường vòng qua đỉnh chưa chốt cải thiện `u`.

Nếu có cạnh âm, một hành trình đi qua đỉnh chưa chốt có thể quay lại `u` với tổng chi phí thấp hơn. Khi đó việc chốt `u` quá sớm có thể sai.

Ví dụ:

```text
s → a : 2
s → b : 5
b → a : -10
a → t : 2
```

Dijkstra có thể chốt `a` với chi phí `2`, rồi chốt `t` với chi phí `4`. Nhưng hành trình:

```text
s → b → a → t
```

có chi phí `5 - 10 + 2 = -3`, nhỏ hơn `4`. Cạnh âm làm giả thiết chốt đỉnh của Dijkstra không còn đúng.

Vì thế, không được dùng Dijkstra cho đồ thị có cạnh âm chỉ vì đồ thị không có chu trình âm. Trong trường hợp có cạnh âm, hãy chọn thuật toán có giả thiết phù hợp như Bellman–Ford hoặc xử lý DAG theo thứ tự topo.

## 7. Trọng số âm: Bellman–Ford

**Bellman–Ford** tính đường đi ngắn nhất từ một nguồn trong đồ thị có thể có cạnh âm. Thuật toán yêu cầu không có chu trình âm đi tới được từ nguồn nếu muốn có khoảng cách hữu hạn cho các đỉnh chịu ảnh hưởng.

Thuật toán lặp thư giãn tất cả cạnh. Sau tối đa `|V|−1` lượt, mọi đường đi đơn từ nguồn có thể được xét, vì một đường đi đơn trong đồ thị có `|V|` đỉnh không thể chứa quá `|V|−1` cạnh.

### 7.1. Mã giả Bellman–Ford

```text
BELLMAN_FORD(G, s):
    for each vertex v:
        dist[v] = ∞
        parent[v] = NIL
    dist[s] = 0

    repeat |V| - 1 times:
        changed = false
        for each edge (u, v) with weight w:
            if dist[u] != ∞ and dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                parent[v] = u
                changed = true
        if not changed:
            break

    for each edge (u, v) with weight w:
        if dist[u] != ∞ and dist[u] + w < dist[v]:
            report reachable negative cycle
```

Điều kiện `dist[u] != ∞` bảo đảm không thư giãn từ một đỉnh chưa thể đi tới từ nguồn. Nếu vẫn có cạnh cải thiện sau `|V|−1` lượt, tồn tại chu trình âm đi tới được từ nguồn có thể ảnh hưởng đến các khoảng cách.

Độ phức tạp là `O(VE)` thời gian và `O(V)` bộ nhớ cho mảng khoảng cách, tiền nhiệm (không tính lưu đồ thị). Nếu dừng sớm khi không có cập nhật, một số đầu vào thực tế có thể được xử lý nhanh hơn.

### 7.2. Ví dụ chu trình âm

Xét:

```text
s → a : 1
a → b : 1
b → a : -3
b → t : 1
```

Chu trình `a → b → a` có tổng trọng số `1 + (-3) = -2`. Ta có thể đi từ `s` tới chu trình, lặp chu trình bao nhiêu lần tùy ý rồi đi tới `t`. Mỗi vòng lặp làm tổng chi phí giảm thêm `2`, nên không có giá trị nhỏ nhất hữu hạn cho hành trình từ `s` đến `t`.

Không phải mọi chu trình âm trong đồ thị đều ảnh hưởng đến mọi đích. Với cặp nguồn-đích cụ thể, chu trình âm gây vấn đề nếu nó đi tới được từ nguồn và từ chu trình có thể đi tiếp tới đích.

## 8. Đồ thị có hướng không chu trình: xử lý theo thứ tự topo

Một đồ thị có hướng không chu trình (DAG) không chứa chu trình có hướng. Trong DAG, ta có thể sắp xếp các đỉnh theo **thứ tự topo** sao cho mọi cung đi từ đỉnh đứng trước tới đỉnh đứng sau.

Điều này cho phép tính đường đi ngắn nhất bằng quy hoạch động theo thứ tự topo, kể cả khi có trọng số âm:

1. Tính một thứ tự topo của các đỉnh.
2. Khởi tạo `dist[s]=0`, các đỉnh khác bằng `∞`.
3. Duyệt từng đỉnh `u` theo thứ tự topo.
4. Thư giãn mọi cung đi ra từ `u`.

Vì mọi cung chỉ đi về phía sau trong thứ tự topo, khi xử lý `u`, mọi tiền nhiệm có thể dẫn đến `u` đã được xử lý. Không có chu trình nên không cần lặp thư giãn.

```text
DAG_SHORTEST_PATH(G, s):
    order = topological_sort(G)
    dist[s] = 0; dist[v] = ∞ for v ≠ s

    for u in order:
        if dist[u] != ∞:
            for each edge (u, v) with weight w:
                dist[v] = min(dist[v], dist[u] + w)
```

Thời gian là `O(V+E)` với danh sách kề và thuật toán sắp xếp topo tuyến tính. Đây là lựa chọn tốt khi bài toán tự nhiên có quan hệ trước-sau như lịch công việc, phụ thuộc tác vụ hoặc quy trình biên dịch.

## 9. Mọi cặp đỉnh: Floyd–Warshall

Thuật toán **Floyd–Warshall** tính khoảng cách ngắn nhất giữa mọi cặp đỉnh. Nó dùng quy hoạch động trên tập đỉnh trung gian được phép.

Đặt `D⁽ᵏ⁾[i][j]` là chi phí ngắn nhất từ `i` đến `j` chỉ dùng các đỉnh trong `{1,...,k}` làm đỉnh trung gian. Khi cho phép thêm đỉnh `k`, đường đi tốt nhất:

- Không đi qua `k`, giữ chi phí `D⁽ᵏ⁻¹⁾[i][j]`.
- Đi qua `k`, có chi phí `D⁽ᵏ⁻¹⁾[i][k] + D⁽ᵏ⁻¹⁾[k][j]`.

Công thức cập nhật:

```text
D[i][j] = min(D[i][j], D[i][k] + D[k][j])
```

Khởi tạo `D[i][i]=0`, `D[i][j]=w(i,j)` nếu có cạnh trực tiếp và `∞` nếu không có cạnh. Với cạnh song song, giữ trọng số nhỏ nhất.

```text
for k = 1..|V|:
    for i = 1..|V|:
        for j = 1..|V|:
            D[i][j] = min(D[i][j], D[i][k] + D[k][j])
```

Floyd–Warshall chạy trong `O(V³)` thời gian và `O(V²)` bộ nhớ. Thuật toán hỗ trợ cạnh âm, nhưng để có khoảng cách hữu hạn cho mọi cặp liên quan, đồ thị không được có chu trình âm. Sau khi chạy, nếu `D[v][v] < 0` với một đỉnh `v`, đồ thị có chu trình âm.

## 10. Ví dụ chọn thuật toán theo mô hình

Xét một mạng giao thông:

- Mỗi giao lộ là một đỉnh.
- Mỗi đoạn đường là một cạnh hoặc cung.
- Trọng số là thời gian di chuyển dự kiến.

Nếu mọi đoạn đường được coi có cùng thời gian, BFS tìm hành trình dùng ít đoạn nhất. Nếu mỗi đoạn có thời gian khác nhau nhưng không âm, Dijkstra phù hợp. Nếu mô hình cho phép một số cạnh có trọng số âm (chẳng hạn biểu diễn lợi ích hoặc phần thưởng bằng dấu âm) thì cần kiểm tra ý nghĩa của mô hình và dùng thuật toán xử lý cạnh âm.

Trong mạng phụ thuộc công việc:

- Đỉnh biểu diễn tác vụ.
- Cung `u→v` nghĩa là `u` phải hoàn tất trước `v`.
- Trọng số có thể biểu diễn thời lượng hoặc chi phí.

Nếu quan hệ phụ thuộc không có vòng lặp, đồ thị là DAG. Có thể dùng thứ tự topo để tính thời điểm sớm nhất hoặc đường đi dài nhất trong DAG; nếu đổi mục tiêu thành chi phí đường đi ngắn nhất, cùng cấu trúc topo cho phép dùng truy hồi tương ứng.

## 11. Khôi phục một đường đi ngắn nhất

Thuật toán thường lưu `parent[v]` khi cập nhật `dist[v]`. Để khôi phục đường đi từ `s` đến `t`:

1. Nếu `dist[t]=∞`, không có đường đi.
2. Bắt đầu từ `t`, lần theo `parent[t]`, rồi `parent[parent[t]]`, cho đến `s`.
3. Đảo ngược dãy thu được để có thứ tự từ nguồn tới đích.

Ví dụ nếu:

```text
parent[t] = c
parent[c] = b
parent[b] = s
```

thì đường đi được khôi phục là `s → b → c → t`.

Khi có nhiều đường đi cùng chi phí nhỏ nhất, một mảng `parent` thường chỉ giữ lại một đường. Muốn liệt kê tất cả, cần lưu tập tiền nhiệm thỏa `dist[u]+w(u,v)=dist[v]`; lưu ý các cạnh trọng số `0` có thể tạo chu trình trong đồ thị tiền nhiệm nếu có chu trình không tăng chi phí.

## 12. Đường đi ngắn nhất và chu trình

Trọng số chu trình là tổng trọng số các cạnh trên chu trình. Cần phân biệt:

- **Chu trình dương:** lặp chu trình làm tăng chi phí; thường không có ích khi tìm đường đi ngắn nhất.
- **Chu trình không âm:** lặp không làm giảm chi phí. Nếu một hành trình ngắn nhất lặp lại một chu trình như vậy, có thể bỏ chu trình để có hành trình không đắt hơn.
- **Chu trình âm:** lặp làm giảm chi phí. Nếu chu trình nằm trên một hành trình từ nguồn tới đích, chi phí có thể giảm không giới hạn.

Trong đồ thị vô hướng, nếu cho phép hành trình quay lại trên cùng cạnh, một cạnh âm có thể được đi qua lại để tạo một walk âm. Vì thế các mô hình đường đi ngắn nhất vô hướng tiêu chuẩn thường giả sử trọng số không âm.

Với đồ thị hữu hạn không có chu trình âm ảnh hưởng đến cặp nguồn-đích, một hành trình tối ưu có thể chọn không lặp đỉnh: nếu có chu trình trên hành trình, chu trình đó có trọng số không âm và có thể loại bỏ mà không tăng chi phí.

## 13. Chứng minh ngắn về tính đúng đắn của Dijkstra

Giả sử mọi cạnh có trọng số không âm. Dijkstra duy trì tập `S` các đỉnh đã chốt và nhãn `dist` cho các đỉnh.

**Bất biến:** với mọi `u∈S`, `dist[u]=δ(s,u)`.

Ban đầu `S` rỗng, nên bất biến đúng. Ở mỗi bước, chọn đỉnh `u` ngoài `S` có `dist[u]` nhỏ nhất. Giả sử ngược lại tồn tại đường đi từ `s` đến `u` có chi phí nhỏ hơn `dist[u]`. Trên đường đi tối ưu đó, xét đỉnh đầu tiên `y` chưa thuộc `S` và đỉnh ngay trước nó là `x∈S`.

Vì `x` đã được chốt, theo bất biến `dist[x]=δ(s,x)`. Khi xử lý `x`, cạnh `(x,y)` đã được thư giãn, nên:

```text
dist[y] ≤ δ(s,x) + w(x,y)
```

Vì mọi cạnh không âm, phần còn lại của đường đi tối ưu từ `y` tới `u` không thể làm tổng chi phí giảm. Do đó `dist[y]` không lớn hơn chi phí đường đi tối ưu tới `u`, nhỏ hơn `dist[u]`. Điều này mâu thuẫn với việc `u` là đỉnh chưa chốt có nhãn nhỏ nhất. Vậy `dist[u]` là khoảng cách tối ưu và bất biến tiếp tục đúng.

Giả thiết không âm được dùng ở bước so sánh phần còn lại của đường đi. Nếu có cạnh âm, lập luận này không còn hợp lệ.

## 14. Những lỗi thường gặp

1. **Nhầm số cạnh với tổng trọng số:** đường ít cạnh hơn có thể đắt hơn.
2. **Dùng BFS cho trọng số khác nhau:** BFS chỉ tối ưu số cạnh, trừ khi mọi cạnh có cùng chi phí.
3. **Dùng Dijkstra khi có cạnh âm:** việc chốt đỉnh có thể sai.
4. **Cho rằng không có chu trình âm là đủ để dùng Dijkstra:** Dijkstra vẫn yêu cầu mọi trọng số không âm.
5. **Bỏ qua chu trình âm:** nếu chu trình âm đi tới được từ nguồn và có thể đi tới đích, khoảng cách không có cận dưới hữu hạn.
6. **Thư giãn từ đỉnh chưa tới được:** phải kiểm tra `dist[u]` hữu hạn trước khi cộng trọng số.
7. **Quên điều kiện cơ sở:** luôn khởi tạo `dist[s]=0` và các đỉnh khác là `∞`.
8. **Nhầm đồ thị có hướng với vô hướng:** cung `u→v` không mặc nhiên cho phép đi `v→u`.
9. **Chỉ lưu khoảng cách mà không lưu tiền nhiệm:** nếu cần xuất hành trình, phải lưu và khôi phục `parent`.
10. **Không phân biệt một đường đi với mọi đường đi tối ưu:** một tiền nhiệm cho mỗi đỉnh thường chỉ khôi phục một nghiệm.
11. **Dùng thuật toán mọi cặp khi chỉ cần một nguồn:** có thể gây lãng phí thời gian và bộ nhớ.
12. **Không xác định ý nghĩa trọng số:** tổng trọng số chỉ có ý nghĩa khi các đơn vị và phép cộng phù hợp với mục tiêu mô hình.

## 15. Quy trình chọn và kiểm tra thuật toán

1. Xác định đỉnh nguồn, đích và đồ thị có hướng hay vô hướng.
2. Xác định trọng số là chi phí gì và có thể bằng `0`, âm hay chỉ dương.
3. Kiểm tra đồ thị có không trọng số, có phải DAG hay có chu trình.
4. Chọn BFS nếu tối ưu số cạnh với chi phí cạnh bằng nhau.
5. Chọn Dijkstra nếu mọi trọng số không âm.
6. Chọn Bellman–Ford nếu có trọng số âm và cần phát hiện chu trình âm đi tới được từ nguồn.
7. Chọn xử lý topo nếu đồ thị là DAG; cách này hỗ trợ cả trọng số âm.
8. Chọn Floyd–Warshall nếu cần mọi cặp và kích thước đồ thị phù hợp.
9. Kiểm tra các đỉnh không tới được, chu trình âm và trường hợp có nhiều đường đi cùng chi phí.
10. Nếu cần xuất đường đi, lưu tiền nhiệm và xác minh tổng trọng số của đường khôi phục bằng khoảng cách đã tính.

## 16. Tự kiểm tra

1. Chi phí của một hành trình có trọng số được tính thế nào? Đáp án: cộng trọng số của tất cả cạnh/cung trên hành trình.
2. Trong đồ thị không trọng số, thuật toán nào tìm đường đi ít cạnh nhất? BFS.
3. Điều kiện trọng số để Dijkstra bảo đảm đúng là gì? Mọi trọng số cạnh không âm.
4. Vì sao cạnh âm có thể làm Dijkstra sai? Một đường đi qua đỉnh chưa chốt có thể quay lại cải thiện một đỉnh đã chốt.
5. Thuật toán nào hỗ trợ cạnh âm và phát hiện chu trình âm đi tới được từ nguồn? Bellman–Ford.
6. Sau bao nhiêu lượt thư giãn Bellman–Ford là đủ nếu không có chu trình âm đi tới được? Tối đa `|V|−1` lượt.
7. DAG có thể có cạnh âm không? Có; thứ tự topo vẫn cho phép tính đường đi ngắn nhất trong `O(V+E)`.
8. Khi nào một chu trình âm làm khoảng cách từ `s` tới `t` không hữu hạn? Khi chu trình đi tới được từ `s` và từ chu trình có đường tới `t`.
9. Floyd–Warshall giải bài toán nào? Đường đi ngắn nhất cho mọi cặp đỉnh.
10. Mảng `parent` dùng để làm gì? Khôi phục một đường đi tương ứng với khoảng cách đã tính.

Đường đi ngắn nhất phụ thuộc vào cách định nghĩa chi phí và giả thiết về trọng số. BFS phù hợp với cạnh có chi phí bằng nhau; Dijkstra cần trọng số không âm; Bellman–Ford xử lý cạnh âm và phát hiện chu trình âm có thể đi tới từ nguồn; DAG cho phép xử lý theo thứ tự topo ngay cả khi có cạnh âm. Trước khi chọn thuật toán, hãy kiểm tra mô hình trọng số và khả năng tồn tại chu trình âm để bảo đảm kết quả có ý nghĩa.
