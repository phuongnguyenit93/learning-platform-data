# Kruskal với chi phí sắp xếp cạnh và hợp nhất tập hợp

Kruskal là thuật toán tham lam tìm cây khung nhỏ nhất (Minimum Spanning Tree — MST) của đồ thị vô hướng có trọng số. Thuật toán sắp xếp các cạnh theo trọng số tăng dần, rồi lần lượt chọn cạnh nhẹ nhất chưa tạo chu trình với những cạnh đã chọn. Để kiểm tra hai đầu mút đã thuộc cùng một thành phần liên thông hay chưa, Kruskal dùng cấu trúc hợp nhất tập hợp rời nhau (Disjoint Set Union — DSU), còn gọi là Union-Find.

Thời gian chạy có hai phần chính: **sắp xếp \(E\) cạnh** và **xử lý các cạnh bằng DSU**. Với sắp xếp so sánh, phần đầu tốn \(O(E\log E)\); với nén đường đi và hợp nhất theo kích thước hoặc hạng, phần DSU tốn gần tuyến tính, thường được mô tả bằng hàm Ackermann ngược \(\alpha(V)\). Vì vậy, sắp xếp cạnh thường là thành phần chi phối thời gian của Kruskal.

Bài học này trình bày cách hoạt động, lý do thuật toán đúng, cách DSU hỗ trợ phát hiện chu trình, cách tính chi phí và những trường hợp đặc biệt như đồ thị rời rạc, cạnh âm, cạnh trùng và khuyên.

## 1. Bài toán cây khung nhỏ nhất

Xét đồ thị vô hướng có trọng số:

\[
G=(V,E,w),
\]

trong đó \(V\) là tập đỉnh, \(E\) là tập cạnh và \(w(e)\) là trọng số của cạnh \(e\).

Một **cây khung** của đồ thị liên thông là tập cạnh thỏa mãn:

- Kết nối tất cả \(V\) đỉnh.
- Không chứa chu trình.
- Có đúng \(V-1\) cạnh.

Cây khung nhỏ nhất là cây khung có tổng trọng số nhỏ nhất:

\[
w(T)=\sum_{e\in T}w(e).
\]

Mục tiêu của MST là kết nối tất cả đỉnh với tổng chi phí cạnh nhỏ nhất. Đây là bài toán khác với đường đi ngắn nhất: MST tối thiểu hóa tổng trọng số của toàn bộ cây, còn đường đi ngắn nhất tối thiểu hóa chi phí trên một đường đi cụ thể từ nguồn đến đích.

Nếu đồ thị không liên thông, không tồn tại cây khung kết nối tất cả các đỉnh. Khi đó, phiên bản Kruskal tạo **rừng khung nhỏ nhất** (Minimum Spanning Forest — MSF), gồm một cây nhỏ nhất cho mỗi thành phần liên thông.

Kruskal áp dụng cho đồ thị vô hướng. Bài toán cây khung có hướng có cấu trúc và thuật toán khác.

## 2. Ý tưởng tham lam của Kruskal

Kruskal xét các cạnh theo thứ tự trọng số không giảm. Với mỗi cạnh \((u,v)\):

1. Nếu \(u\) và \(v\) đang thuộc hai thành phần khác nhau, chọn cạnh đó để nối hai thành phần.
2. Nếu \(u\) và \(v\) đã thuộc cùng một thành phần, bỏ qua cạnh đó vì thêm nó sẽ tạo chu trình.
3. Tiếp tục cho đến khi đã chọn \(V-1\) cạnh trong đồ thị liên thông, hoặc đã xét hết cạnh trong đồ thị bất kỳ.

Việc chọn cạnh nhẹ nhất có thể không tạo chu trình là quyết định tham lam. DSU cho phép kiểm tra điều kiện này nhanh mà không cần duyệt lại đường đi giữa hai đỉnh sau mỗi lần chọn cạnh.

Ví dụ trực giác: nếu hai nhóm đỉnh hiện chưa nối với nhau, cạnh nhẹ nhất nối hai nhóm là một ứng viên an toàn để mở rộng rừng hiện tại. Nếu hai đầu mút đã nối được bằng các cạnh đã chọn, thêm cạnh mới sẽ khép kín một chu trình và không cần thiết cho cây khung.

## 3. Ví dụ nhỏ từng bước

Xét đồ thị có sáu đỉnh \(0,1,2,3,4,5\) và các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \((0,1)\) | 4 |
| \((0,2)\) | 4 |
| \((1,2)\) | 2 |
| \((1,3)\) | 5 |
| \((2,3)\) | 5 |
| \((2,4)\) | 11 |
| \((3,4)\) | 2 |
| \((3,5)\) | 6 |
| \((4,5)\) | 1 |

Sau khi sắp xếp tăng dần:

| Thứ tự | Cạnh | Trọng số | Quyết định |
|---:|---|---:|---|
| 1 | \((4,5)\) | 1 | Chọn |
| 2 | \((1,2)\) | 2 | Chọn |
| 3 | \((3,4)\) | 2 | Chọn |
| 4 | \((0,1)\) | 4 | Chọn |
| 5 | \((0,2)\) | 4 | Bỏ qua: hai đầu mút đã liên thông |
| 6 | \((1,3)\) | 5 | Chọn |
| 7 | \((2,3)\) | 5 | Có thể dừng vì đã đủ \(V-1=5\) cạnh |
| 8 | \((3,5)\) | 6 | Không cần xét |
| 9 | \((2,4)\) | 11 | Không cần xét |

Các cạnh được chọn là:

\[
T=\{(4,5),(1,2),(3,4),(0,1),(1,3)\}.
\]

Tổng trọng số:

\[
w(T)=1+2+2+4+5=14.
\]

Có sáu đỉnh và năm cạnh được chọn; rừng hiện tại đã trở thành một cây kết nối tất cả đỉnh. Cạnh \((0,2)\) bị bỏ qua vì các đỉnh 0 và 2 đã được nối qua đường \(0-1-2\). Nếu thêm cạnh này, ta sẽ tạo chu trình.

Khi có nhiều cạnh cùng trọng số, thứ tự giữa chúng có thể làm cây MST cụ thể thay đổi. Tuy nhiên, nếu thuật toán luôn chọn cạnh an toàn theo quy tắc Kruskal, tổng trọng số tối ưu vẫn không đổi.

## 4. Sắp xếp cạnh là bước đầu tiên

Giả sử đồ thị có \(V\) đỉnh và \(E\) cạnh. Kruskal cần xử lý cạnh theo trọng số tăng dần, nên thường tạo một danh sách cạnh rồi sắp xếp:

~~~python
edges.sort(key=lambda edge: edge[2])
~~~

Nếu dùng thuật toán sắp xếp so sánh có bảo đảm \(O(E\log E)\), chi phí sắp xếp là:

\[
\boxed{T_{\mathrm{sort}}(E)=O(E\log E).}
\]

Đây là chi phí theo số cạnh, không phải số đỉnh. Một đồ thị có ít đỉnh nhưng rất nhiều cạnh vẫn có thể tốn đáng kể thời gian sắp xếp.

Với đồ thị đơn vô hướng:

\[
E\le\frac{V(V-1)}2=O(V^2).
\]

Do đó:

\[
\log E=O(\log V)
\]

khi \(E\) đủ lớn, và thường viết chi phí sắp xếp là \(O(E\log V)\). Tuy nhiên, \(O(E\log E)\) là cách biểu diễn trực tiếp và vẫn phù hợp khi đồ thị cho phép cạnh song song với số cạnh không bị giới hạn bởi \(V^2\).

Nếu danh sách cạnh đã được sắp xếp sẵn theo trọng số, bước sắp xếp có thể được bỏ qua. Đây là giả định đầu vào đặc biệt và cần được nêu rõ khi phân tích.

## 5. Vì sao cần Disjoint Set Union?

Trong quá trình Kruskal, các cạnh đã chọn luôn tạo thành một rừng: mỗi thành phần là một cây. Để quyết định có chọn cạnh \((u,v)\) hay không, ta cần biết hai đỉnh có đang nằm trong cùng một cây hay không.

DSU duy trì một phân hoạch các đỉnh thành những tập rời nhau. Mỗi tập tương ứng với một thành phần liên thông của rừng cạnh đã chọn.

DSU cung cấp hai thao tác chính:

- **find(x):** tìm đại diện (root) của tập chứa \(x\).
- **union(a, b):** hợp nhất hai tập chứa \(a\) và \(b\), nếu chúng khác nhau.

Nếu:

\[
find(u)=find(v),
\]

thì hai đầu mút đã thuộc cùng thành phần. Thêm cạnh \((u,v)\) sẽ tạo chu trình, nên Kruskal bỏ qua cạnh đó.

Nếu:

\[
find(u)\ne find(v),
\]

thì cạnh nối hai thành phần khác nhau. Kruskal chọn cạnh và hợp nhất hai tập.

DSU chỉ theo dõi thành phần liên thông của các cạnh đã chọn. Nó không cần lưu toàn bộ đường đi hoặc cây con bên trong mỗi thành phần để trả lời câu hỏi hai đỉnh có cùng thành phần hay không.

## 6. Cài đặt DSU bằng mảng cha

Cách đơn giản nhất là dùng mảng **parent**, trong đó parent[x] là nút cha của \(x\). Một gốc là nút tự làm cha:

\[
parent[x]=x.
\]

Khởi tạo:

~~~python
parent = list(range(n))
~~~

Một phiên bản find chưa tối ưu đi theo các nút cha đến gốc:

~~~python
def find(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Hợp nhất hai tập bằng cách nối gốc của tập này vào gốc của tập kia:

~~~python
def union(a, b):
    root_a = find(a)
    root_b = find(b)

    if root_a == root_b:
        return False

    parent[root_b] = root_a
    return True
~~~

Cách cơ bản đúng về mặt logic, nhưng nếu luôn nối cây này vào cây kia theo một hướng bất lợi, cấu trúc có thể trở thành một chuỗi. Khi đó, một lần find có thể mất \(O(V)\) thời gian.

Để DSU chạy nhanh ổn định, ta kết hợp hai kỹ thuật: nén đường đi và hợp nhất theo kích thước hoặc hạng.

## 7. Nén đường đi trong thao tác find

Nén đường đi (path compression) làm phẳng đường đi từ nút đang tìm đến gốc. Khi gọi find(x), sau khi tìm được gốc, ta gán cha của các nút trên đường đi trực tiếp về gốc.

Cài đặt đệ quy:

~~~python
def find(x):
    if parent[x] != x:
        parent[x] = find(parent[x])
    return parent[x]
~~~

Ví dụ trước khi nén:

~~~text
8 -> 6 -> 4 -> 1
             root
~~~

Sau find(8), các nút trên đường đi có thể trỏ trực tiếp về 1:

~~~text
8 ----+
6 ----+----> 1
4 ----+
~~~

Những lần find tiếp theo trên các nút này sẽ ít bước hơn. Nén đường đi không thay đổi tập mà mỗi nút thuộc về; nó chỉ thay đổi hình dạng cây đại diện bên trong DSU.

Nếu chỉ dùng nén đường đi mà không kiểm soát cách hợp nhất, vẫn có thể tạo cấu trúc sâu trong một số chuỗi thao tác. Vì vậy, ta kết hợp thêm union by size hoặc union by rank.

## 8. Hợp nhất theo kích thước hoặc hạng

**Union by size** lưu kích thước của mỗi cây gốc. Khi hợp nhất hai tập, gắn gốc của cây nhỏ hơn vào gốc của cây lớn hơn:

~~~python
def union(a, b):
    root_a = find(a)
    root_b = find(b)

    if root_a == root_b:
        return False

    if size[root_a] < size[root_b]:
        root_a, root_b = root_b, root_a

    parent[root_b] = root_a
    size[root_a] += size[root_b]
    return True
~~~

**Union by rank** lưu một ước lượng về chiều cao cây. Gốc có rank thấp hơn được gắn vào gốc có rank cao hơn; nếu hai rank bằng nhau, chọn một gốc làm cha và tăng rank của nó.

Hai kỹ thuật có cùng mục tiêu: hạn chế cây đại diện tăng chiều cao không cần thiết. Khi kết hợp với path compression, chuỗi thao tác find và union có chi phí khấu hao gần hằng số.

Với \(V\) phần tử, hàm Ackermann ngược \(\alpha(V)\) tăng cực kỳ chậm. Tổng thời gian cho một chuỗi \(q\) thao tác DSU với hai tối ưu thường được chặn bởi:

\[
O((V+q)\alpha(V)).
\]

Trong Kruskal, có \(O(E)\) lần gọi find và union, nên phần DSU có cận:

\[
\boxed{T_{\mathrm{DSU}}=O((V+E)\alpha(V)).}
\]

Nhiều tài liệu viết ngắn gọn phần xử lý cạnh là \(O(E\alpha(V))\), cộng thêm \(O(V)\) cho khởi tạo các tập.

## 9. Cài đặt Kruskal hoàn chỉnh bằng Python

Đoạn mã sau giả sử edges chứa mỗi cạnh vô hướng đúng một lần dưới dạng (weight, u, v). Các đỉnh được đánh số từ 0 đến n - 1.

~~~python
def kruskal(n, edges):
    parent = list(range(n))
    size = [1] * n

    def find(x):
        if parent[x] != x:
            parent[x] = find(parent[x])
        return parent[x]

    def union(a, b):
        root_a = find(a)
        root_b = find(b)

        if root_a == root_b:
            return False

        if size[root_a] < size[root_b]:
            root_a, root_b = root_b, root_a

        parent[root_b] = root_a
        size[root_a] += size[root_b]
        return True

    edges = sorted(edges)
    chosen = []
    total_weight = 0

    for weight, u, v in edges:
        if union(u, v):
            chosen.append((u, v, weight))
            total_weight += weight

            if len(chosen) == n - 1:
                break

    return chosen, total_weight
~~~

Giải thích các phần:

- parent khởi tạo mỗi đỉnh thành một tập riêng.
- size lưu số đỉnh trong cây đại diện, dùng cho union by size.
- find tìm gốc và nén đường đi.
- union trả về False nếu hai đầu mút đã cùng tập; nếu khác tập, nó hợp nhất và trả về True.
- sorted(edges) sắp xếp cạnh theo trọng số tăng dần vì tuple có trọng số ở vị trí đầu.
- Chỉ khi union thành công, cạnh mới được thêm vào kết quả.
- Với đồ thị liên thông, khi chọn đủ n - 1 cạnh, thuật toán dừng sớm.

Nếu đồ thị không liên thông, số cạnh được chọn sẽ nhỏ hơn n - 1; vòng lặp sẽ xét hết danh sách và trả về rừng khung nhỏ nhất. Khi đó, kết quả không phải cây nối tất cả đỉnh.

## 10. Vì sao Kruskal đúng?

Tính đúng của Kruskal dựa trên tính chất lát cắt (cut property) của cây khung nhỏ nhất.

Một lát cắt chia tập đỉnh thành hai phía \(S\) và \(V\setminus S\). Một cạnh **băng qua lát cắt** nếu một đầu mút nằm trong \(S\), đầu còn lại nằm ngoài \(S\).

Tính chất lát cắt phát biểu: nếu một cạnh có trọng số nhỏ nhất trong số các cạnh băng qua một lát cắt, thì tồn tại một MST chứa cạnh đó. Nếu cạnh nhỏ nhất là duy nhất, mọi MST đều phải chứa cạnh đó.

Trong Kruskal, khi xét cạnh \(e=(u,v)\) nối hai thành phần DSU khác nhau, hãy lấy \(S\) là tập đỉnh của thành phần chứa \(u\). Vì hai thành phần khác nhau, \(e\) băng qua lát cắt \((S,V\setminus S)\). Không có cạnh đã chọn nào băng qua lát cắt này, vì các cạnh đã chọn chỉ nối các đỉnh bên trong từng thành phần hiện tại.

Ta cần thấy \(e\) là cạnh nhẹ nhất băng qua lát cắt. Nếu tồn tại cạnh \(f\) nhẹ hơn \(e\) băng qua lát cắt này, Kruskal đã xét \(f\) trước \(e\). Tại thời điểm xét \(f\), hai đầu mút của nó phải thuộc hai thành phần khác nhau; nếu đã cùng thành phần thì chúng vẫn sẽ cùng thành phần về sau, mâu thuẫn với việc \(f\) băng qua ranh giới của thành phần hiện tại. Vì thế \(f\) đã phải được chọn và hai phía đã được nối, cũng mâu thuẫn với việc \(e\) hiện nối hai thành phần khác nhau. Do đó \(e\) là cạnh nhẹ nhất băng qua lát cắt.

Theo tính chất lát cắt, \(e\) là cạnh an toàn: ta có thể chọn \(e\) mà vẫn còn ít nhất một MST chứa tất cả cạnh đã chọn. Lặp lại lập luận này cho mỗi cạnh được chọn. Khi đồ thị liên thông và có \(V-1\) cạnh không tạo chu trình, kết quả là một cây khung; vì mọi bước đều giữ khả năng mở rộng thành MST, cây cuối cùng là MST.

Một cách nhìn tương đương là lập luận đổi cạnh: nếu một MST chưa chứa \(e\), thêm \(e\) vào MST tạo đúng một chu trình. Trên đường đi trong cây giữa \(u\) và \(v\), có một cạnh \(f\) băng qua lát cắt vừa xét. Vì \(e\) nhẹ nhất qua lát cắt nên \(w(e)\le w(f)\). Thay \(f\) bằng \(e\) tạo cây khung không nặng hơn, nên vẫn có một MST chứa \(e\).

## 11. Vì sao DSU bỏ qua đúng các cạnh tạo chu trình?

Trước khi xét cạnh mới, các cạnh được chọn tạo thành một rừng. Trong một rừng, hai đỉnh thuộc cùng thành phần khi và chỉ khi đã có đúng một đường đi giữa chúng.

Nếu find(u) == find(v), đã tồn tại đường đi từ \(u\) đến \(v\) bằng các cạnh được chọn. Thêm cạnh \((u,v)\) sẽ tạo thêm một đường nối trực tiếp, khép kín một chu trình. Cạnh này không thể cần thiết cho cây khung hiện tại, nên Kruskal bỏ qua.

Nếu find(u) != find(v), hai đỉnh nằm trong hai thành phần khác nhau. Thêm cạnh nối chúng không thể tạo chu trình, vì trước đó không có đường đi giữa hai thành phần. Phép union gộp hai thành phần thành một thành phần mới.

Do đó, DSU thực hiện đúng phép kiểm tra mà Kruskal cần: chọn cạnh khi nó nối hai thành phần, bỏ cạnh khi nó nằm bên trong một thành phần.

## 12. Phân tích thời gian đầy đủ

Ký hiệu \(V\) là số đỉnh, \(E\) là số cạnh.

| Bước | Số thao tác | Chi phí |
|---|---:|---:|
| Khởi tạo DSU | \(V\) phần tử | \(O(V)\) |
| Sắp xếp cạnh | \(E\) cạnh | \(O(E\log E)\) |
| Quét danh sách cạnh | Tối đa \(E\) cạnh | \(O(E)\) vòng lặp |
| find và union | \(O(E)\) thao tác DSU | \(O((V+E)\alpha(V))\) tổng cộng |

Tổng thời gian:

\[
\boxed{
T(V,E)=O\left(
V+E\log E+(V+E)\alpha(V)
\right).
}
\]

Có thể tách cách viết thường dùng:

\[
T(V,E)=O(V+E\log E+E\alpha(V)).
\]

Phần sắp xếp thường chi phối vì \(\alpha(V)\) tăng rất chậm. Với đồ thị liên thông có ít nhất \(V-1\) cạnh, cận thường được rút gọn thành:

\[
\boxed{T(V,E)=O(E\log E).}
\]

Nếu đồ thị đơn, \(E=O(V^2)\), nên cũng thường viết \(O(E\log V)\) khi \(E\) đủ lớn. Không nên bỏ qua \(O(V)\) khởi tạo nếu xét đồ thị có rất nhiều đỉnh cô lập và rất ít cạnh.

### Vì sao không nhân \(E\) với \(V\)?

Một cách cài đặt ngây thơ có thể tìm đường giữa hai đầu mút bằng DFS/BFS trước mỗi lần thêm cạnh. Khi đó, mỗi cạnh có thể kéo theo một lần duyệt đồ thị và chi phí tăng đến \(O(E(V+E))\) trong cách làm trực tiếp. DSU tránh việc duyệt lại đường đi: nó chỉ truy cập các gốc đại diện và hợp nhất tập, nên chi phí khấu hao rất nhỏ.

## 13. Phân tích bộ nhớ

Kruskal thường lưu:

- Danh sách \(E\) cạnh để sắp xếp.
- Mảng parent gồm \(V\) phần tử.
- Mảng size hoặc rank gồm \(V\) phần tử.
- Danh sách kết quả có tối đa \(V-1\) cạnh trong trường hợp liên thông.

Do đó, bộ nhớ phụ tổng thể là:

\[
\boxed{S(V,E)=O(V+E).}
\]

Nếu sắp xếp tại chỗ trên danh sách cạnh, phần lưu cạnh vẫn là \(O(E)\); thuật toán sắp xếp có thể cần thêm bộ nhớ tạm tùy thư viện và phương pháp cài đặt. Nếu tạo một bản sao để sắp xếp, bản sao cũng cần \(O(E)\) bộ nhớ.

DSU chỉ cần \(O(V)\) bộ nhớ, nhỏ hơn hoặc bằng bộ nhớ danh sách cạnh trong nhiều đồ thị dày. Kruskal không cần ma trận kề; đầu vào dạng danh sách cạnh là biểu diễn tự nhiên nhất vì thuật toán phải sắp xếp cạnh.

## 14. Đồ thị rời rạc và rừng khung nhỏ nhất

Nếu đồ thị có \(c\) thành phần liên thông ban đầu, một rừng khung nhỏ nhất có:

\[
V-c
\]

cạnh được chọn, vì mỗi cây thành phần có \(V_i-1\) cạnh và tổng qua các thành phần là:

\[
\sum_{i=1}^{c}(V_i-1)=V-c.
\]

Kruskal không cần biết trước \(c\). Nó bắt đầu với \(V\) tập đơn; mỗi lần chọn cạnh, số thành phần DSU giảm một. Khi đã xét hết cạnh, các tập DSU chính là các thành phần liên thông của đồ thị đầu vào, và các cạnh được chọn tạo cây khung nhỏ nhất bên trong mỗi thành phần.

Với đồ thị liên thông, có thể dừng ngay khi chọn đủ \(V-1\) cạnh. Với đồ thị không liên thông, điều kiện này không đạt được; cần xét hết cạnh để hoàn tất rừng. Nếu biết trước số thành phần liên thông \(c\), có thể dừng khi đã chọn \(V-c\) cạnh, nhưng thông thường Kruskal không được cung cấp thông tin đó.

Các đỉnh cô lập không có cạnh vẫn là những thành phần riêng, và xuất hiện trong rừng dưới dạng cây chỉ có một đỉnh, không có cạnh.

## 15. Cạnh âm, cạnh trùng và khuyên

**Cạnh có trọng số âm:** Kruskal vẫn hoạt động. Thuật toán chỉ cần so sánh và sắp xếp trọng số tăng dần; không có giả định rằng trọng số phải không âm. Một cạnh âm có thể được chọn nếu nó nối hai thành phần khác nhau.

**Cạnh song song:** nhiều cạnh giữa cùng một cặp đỉnh có thể được giữ riêng trong danh sách. Thuật toán xét từng cạnh theo trọng số; cạnh nhẹ hơn có thể được chọn trước, cạnh nặng hơn thường bị bỏ qua sau khi hai đầu mút đã cùng thành phần. Nếu cạnh song song có trọng số bằng nhau, lựa chọn nào được chọn cũng có thể tạo ra một MST hợp lệ.

**Khuyên (self-loop):** cạnh \((u,u)\) luôn có hai đầu mút cùng một tập. find(u) == find(u) nên DSU bỏ qua cạnh đó. Khuyên không thể thuộc một cây khung vì nó tạo chu trình độ dài một.

**Trọng số bằng nhau:** có thể tồn tại nhiều MST khác nhau nhưng cùng tổng trọng số tối ưu. Sắp xếp ổn định hay không ổn định không ảnh hưởng đến tính tối ưu, miễn là cạnh được xử lý theo thứ tự trọng số không giảm và quy tắc DSU được tuân thủ.

## 16. Những lỗi cài đặt thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Sắp xếp cạnh theo thứ tự giảm dần | Không còn thực hiện lựa chọn cạnh nhẹ nhất trước | Sắp xếp tăng dần theo trọng số |
| Chọn cạnh mà không kiểm tra hai gốc | Có thể tạo chu trình | Chỉ chọn khi find(u) != find(v) |
| Gọi union nhưng không cập nhật gốc đúng cách | DSU phân hoạch sai | Chỉ gắn root này vào root kia |
| Quên path compression hoặc union by size/rank | DSU có thể chậm khi cây đại diện sâu | Dùng đồng thời hai kỹ thuật |
| Dừng sau \(V-1\) lần xét cạnh | Có thể chưa đủ cạnh được chọn | Dừng sau \(V-1\) cạnh được chấp nhận |
| Luôn giả định đồ thị liên thông | Bỏ sót việc trả về rừng hoặc báo không có MST | Kiểm tra số cạnh được chọn |
| Đưa cạnh vô hướng hai lần vào danh sách | Tốn công sắp xếp và có bản sao không cần thiết | Lưu mỗi cạnh một lần; giữ cạnh song song thực sự nếu có |
| Coi Kruskal là thuật toán đường đi ngắn nhất | Trả lời sai bài toán | Phân biệt MST với shortest path |

Một lỗi dừng phổ biến là viết điều kiện số cạnh đã chọn bằng \(n-1\) ngay sau mỗi lần xét cạnh, kể cả cạnh bị từ chối. Điều kiện phải kiểm tra sau khi union thành công và cạnh đã được thêm vào kết quả.

## 17. Khi nào Kruskal là lựa chọn phù hợp?

Kruskal đặc biệt tự nhiên khi đầu vào đã có danh sách cạnh hoặc khi số cạnh không quá lớn so với số đỉnh. Thuật toán xử lý trực tiếp danh sách cạnh, sắp xếp chúng rồi hợp nhất các thành phần.

Prim là một lựa chọn MST khác. Với danh sách kề và hàng đợi ưu tiên, Prim thường phù hợp khi bắt đầu từ một đỉnh và mở rộng cây theo các cạnh biên; hiệu năng phụ thuộc cấu trúc dữ liệu và mật độ đồ thị. Kruskal thường dễ triển khai khi cạnh đã được cung cấp thành danh sách.

Một số hướng chọn:

- **Kruskal:** thuận tiện khi có danh sách cạnh và cần xử lý các cạnh theo trọng số toàn cục.
- **Prim với heap:** phù hợp khi biểu diễn danh sách kề và mở rộng từ một nguồn.
- **Prim với ma trận:** có thể phù hợp với đồ thị dày, nơi \(E=\Theta(V^2)\).
- **DSU:** hữu ích trong nhiều bài toán ngoài MST, chẳng hạn kiểm tra kết nối động theo chuỗi phép hợp nhất.

Dù chọn thuật toán nào, cần xét cả biểu diễn đồ thị và cấu trúc dữ liệu đi kèm thay vì chỉ so sánh tên thuật toán.

## 18. Quy trình phân tích Kruskal

Khi phân tích hoặc triển khai Kruskal, hãy đi theo trình tự:

1. **Xác định bài toán:** đồ thị vô hướng có trọng số; cần MST hay rừng khung nhỏ nhất.
2. **Đếm \(V\) và \(E\):** ghi rõ đồ thị có liên thông hay không nếu đã biết.
3. **Chuẩn hóa danh sách cạnh:** mỗi cạnh vô hướng được biểu diễn đúng một lần; giữ các cạnh song song nếu chúng là dữ liệu hợp lệ.
4. **Tính chi phí sắp xếp:** \(O(E\log E)\) với sắp xếp so sánh.
5. **Khởi tạo DSU:** mỗi đỉnh là một tập riêng, tốn \(O(V)\).
6. **Xử lý cạnh theo thứ tự:** gọi find cho hai đầu mút; chỉ chọn khi hai gốc khác nhau.
7. **Hợp nhất bằng tối ưu DSU:** path compression kết hợp union by size hoặc rank.
8. **Kiểm tra điều kiện dừng:** đồ thị liên thông có thể dừng sau \(V-1\) cạnh được chọn; nếu không, xét hết cạnh.
9. **Xác định kết quả:** kiểm tra số cạnh được chọn và số thành phần để phân biệt MST với MSF.
10. **Cộng thời gian và bộ nhớ:** sắp xếp, DSU, danh sách cạnh, mảng cha/kích thước và danh sách kết quả.

Công thức tổng quát để báo cáo là:

\[
T(V,E)
=
O\left(E\log E+(V+E)\alpha(V)\right)
\]

với chi phí khởi tạo DSU đã được tính trong hạng thứ hai. Bộ nhớ:

\[
S(V,E)=O(V+E).
\]

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Kruskal chọn \(V-1\) cạnh nhẹ nhất trong đồ thị. | Thuật toán chọn cạnh nhẹ nhất tiếp theo chỉ khi nó nối hai thành phần khác nhau. |
| Sắp xếp cạnh là toàn bộ thuật toán. | Sau sắp xếp vẫn cần DSU để loại cạnh tạo chu trình và hợp nhất thành phần. |
| find chỉ cần tìm một đỉnh cha bất kỳ. | Phải tìm gốc đại diện của tập; hai gốc bằng nhau mới chứng tỏ cùng thành phần. |
| Mỗi lần union đều thành công. | Nếu hai đầu mút đã cùng tập, union phải từ chối để tránh chu trình. |
| DSU lưu đường đi giữa hai đỉnh. | DSU chỉ duy trì đại diện và quan hệ cùng tập; nó không phải cấu trúc truy vấn đường đi. |
| DSU có path compression luôn tốn \(O(1)\) trong mọi trường hợp. | Cận đúng là khấu hao \(O(\alpha(V))\) mỗi thao tác khi kết hợp union by size/rank. |
| Kruskal chỉ dùng được với trọng số dương. | Trọng số âm và bằng 0 vẫn hợp lệ; thuật toán dựa vào thứ tự trọng số. |
| Đồ thị rời rạc vẫn luôn có một MST duy nhất. | Không có cây khung toàn đồ thị; Kruskal tạo rừng khung nhỏ nhất. |
| Có nhiều cạnh cùng trọng số thì thuật toán sai. | Có thể có nhiều MST khác nhau nhưng cùng tổng trọng số tối ưu. |
| Kruskal và đường đi ngắn nhất giải cùng bài toán. | Kruskal tối thiểu hóa tổng trọng số cây khung; shortest path tối thiểu hóa chi phí đường đi. |

Kruskal kết hợp một quyết định tham lam đơn giản với DSU để xây dựng MST. Sắp xếp cạnh quyết định thứ tự xem xét; DSU xác định cạnh nào nối hai thành phần và cạnh nào tạo chu trình. Với sắp xếp so sánh và DSU có nén đường đi cùng hợp nhất theo kích thước hoặc hạng, thời gian thường được mô tả bởi \(O(E\log E)\) cho đồ thị liên thông, còn bộ nhớ là \(O(V+E)\). Khi phân tích, hãy tách riêng chi phí sắp xếp, số thao tác DSU, điều kiện dừng và trường hợp đồ thị không liên thông.
