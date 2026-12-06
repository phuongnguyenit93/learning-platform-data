# Kruskal với chi phí sắp xếp cạnh và hợp nhất tập hợp

Thuật toán Kruskal tìm cây khung nhỏ nhất (Minimum Spanning Tree, MST) của một đồ thị vô hướng có trọng số. Thuật toán sắp xếp các cạnh theo trọng số tăng dần, sau đó lần lượt thêm cạnh nhẹ nhất nếu cạnh đó không tạo chu trình. Cấu trúc tập hợp rời nhau (Disjoint Set Union, DSU hay Union-Find) giúp kiểm tra nhanh hai đầu cạnh đã nằm trong cùng thành phần hay chưa.

Phân tích Kruskal cần tách hai phần chi phí chính: sắp xếp \(m\) cạnh và thực hiện các thao tác tìm/hợp tập hợp trên \(V\) đỉnh. Với sắp xếp so sánh, phần sắp xếp thường tốn \(O(m\log m)\); DSU dùng hợp theo hạng hoặc kích thước kết hợp nén đường đi có tổng chi phí khấu hao \(O((V+m)\alpha(V))\). Vì vậy, cận thời gian tổng quát là \(O(V+m\log m+(V+m)\alpha(V))\). Trong nhiều đồ thị đơn, chi phí sắp xếp chi phối.

Bài học này thuộc chương **Đồ thị và biểu diễn** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào điều kiện áp dụng Kruskal, chứng minh lựa chọn cạnh an toàn, vai trò của DSU và cách cộng chi phí sắp xếp, hợp nhất, bộ nhớ và I/O.

## 1. Bài toán cây khung nhỏ nhất

Cho đồ thị vô hướng liên thông có trọng số:

\[
G=(V,E),
\]

trong đó \(V\) là tập đỉnh, \(E\) là tập cạnh và mỗi cạnh \(e\) có trọng số \(w(e)\). Đặt:

\[
|V|=V,\qquad |E|=m.
\]

Một **cây khung** là đồ thị con chứa tất cả đỉnh của \(G\), liên thông và không có chu trình. Mọi cây có \(V\) đỉnh đều có đúng \(V-1\) cạnh. Cây khung nhỏ nhất là cây khung có tổng trọng số cạnh nhỏ nhất:

\[
W(T)=\sum_{e\in T}w(e).
\]

Mục tiêu của Kruskal là tìm một cây khung \(T\) sao cho:

\[
W(T)=\min_{T'\text{ là cây khung của }G}W(T').
\]

Trọng số có thể âm, bằng nhau hoặc dương. Kruskal vẫn đúng với trọng số âm vì thuật toán chỉ dựa vào thứ tự trọng số và tính chất chu trình, không yêu cầu trọng số không âm.

Nếu đồ thị không liên thông, không tồn tại cây khung chứa tất cả đỉnh. Khi đó Kruskal tạo **rừng khung nhỏ nhất** (Minimum Spanning Forest): một cây khung nhỏ nhất cho mỗi thành phần liên thông của đồ thị.

## 2. Ý tưởng tham lam của Kruskal

Kruskal xây dựng một rừng gồm các cạnh đã chọn. Ban đầu mỗi đỉnh là một thành phần riêng và chưa có cạnh nào được chọn.

Thuật toán xử lý các cạnh theo thứ tự trọng số không giảm:

1. Xét cạnh nhẹ nhất chưa xử lý.
2. Nếu hai đầu cạnh thuộc hai thành phần khác nhau, thêm cạnh vào rừng.
3. Nếu hai đầu cạnh đã thuộc cùng thành phần, bỏ cạnh vì thêm nó sẽ tạo chu trình.
4. Tiếp tục cho đến khi đã chọn \(V-1\) cạnh trong đồ thị liên thông, hoặc đã xử lý hết cạnh.

Ví dụ, nếu cạnh \((u,v)\) nối hai thành phần khác nhau, việc thêm cạnh này làm hai thành phần nhập thành một thành phần lớn hơn mà không tạo chu trình. Nếu \(u\) và \(v\) đã liên thông trong rừng hiện tại, tồn tại một đường đi giữa chúng; thêm \((u,v)\) sẽ tạo chu trình.

Điểm quan trọng là Kruskal không chọn cạnh chỉ vì nó nhẹ. Cạnh phải đồng thời nối hai thành phần hiện tại khác nhau.

## 3. Mã giả của Kruskal

Giả sử mỗi cạnh được biểu diễn bởi bộ \((u,v,w)\), trong đó \(u,v\) là hai đầu và \(w\) là trọng số.

~~~text
KRUSKAL(V, E):
    for each vertex v in V:
        MAKE-SET(v)

    sort E by nondecreasing weight
    F = empty set
    total_weight = 0

    for each edge (u, v, w) in sorted E:
        if UNION(u, v):
            add (u, v, w) to F
            total_weight = total_weight + w

            if size(F) == V - 1:
                break

    return F, total_weight
~~~

Trong mã giả, UNION(u, v) thực hiện hai lần FIND. Nó trả về true nếu hai đầu thuộc hai tập khác nhau và đã hợp nhất chúng; trả về false nếu chúng đã cùng tập.

Điều kiện dừng khi có \(V-1\) cạnh chỉ đủ để kết luận đã có cây khung nếu đồ thị liên thông. Nếu đồ thị không liên thông, vòng lặp sẽ kết thúc khi hết cạnh và kết quả là rừng khung nhỏ nhất.

Với \(V=0\) hoặc đồ thị không có cạnh, cần xử lý quy ước đầu vào riêng. Trong bài toán đồ thị thông thường có ít nhất một đỉnh, cây khung của một đồ thị chỉ có một đỉnh có 0 cạnh.

## 4. DSU kiểm tra chu trình như thế nào?

DSU duy trì phân hoạch các đỉnh thành những tập rời nhau. Mỗi tập tương ứng với một thành phần liên thông trong rừng cạnh đã chọn.

Hai thao tác chính:

- FIND(x): trả về đại diện của tập chứa x.
- UNION(x, y): hợp hai tập nếu chúng khác nhau; trả về trạng thái có hợp thành công hay không.

Khi xét cạnh \((u,v)\):

\[
FIND(u)=FIND(v)
\]

nếu và chỉ nếu \(u,v\) đã liên thông bằng các cạnh được chọn. Vì vậy:

- Hai đại diện khác nhau: thêm cạnh là an toàn, không tạo chu trình.
- Hai đại diện bằng nhau: bỏ cạnh, vì đã có đường đi giữa hai đầu.

DSU thường được cài bằng mảng cha, hợp theo hạng hoặc kích thước và nén đường đi. Với \(V\) đỉnh và \(m\) cạnh, tổng chi phí DSU của Kruskal là:

\[
O((V+m)\alpha(V)),
\]

trong đó \(\alpha\) là hàm Ackermann ngược. Đây là cận khấu hao cho cả chuỗi thao tác, không phải khẳng định mỗi lần FIND riêng lẻ luôn có thời gian \(O(\alpha(V))\).

## 5. Cài đặt DSU dùng hợp theo kích thước

Khởi tạo mỗi đỉnh thành một tập riêng:

~~~text
MAKE-SET(x):
    parent[x] = x
    size[x] = 1
~~~

Tìm đại diện và nén đường đi:

~~~text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
~~~

Hợp theo kích thước:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return false

    if size[rx] < size[ry]:
        swap(rx, ry)

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
    return true
~~~

Mỗi lần hợp, gốc của cây nhỏ hơn được nối vào gốc của cây lớn hơn. Nếu hai đỉnh đã cùng tập, hàm trả về false và không thay đổi cấu trúc.

Hợp theo kích thước bảo đảm chiều cao \(O(\log V)\) ngay cả khi chưa nén đường đi: mỗi lần độ sâu của một đỉnh tăng, kích thước tập chứa nó ít nhất tăng gấp đôi. Nén đường đi làm các đường tìm đại diện tiếp theo ngắn hơn. Kết hợp hai kỹ thuật cho tổng chi phí khấu hao \(O((V+m)\alpha(V))\).

Có thể thay size bằng rank. Không cần lưu cả hai nếu chỉ dùng một quy tắc hợp.

## 6. Ví dụ từng bước

Xét đồ thị có 5 đỉnh và các cạnh:

| Cạnh | Trọng số |
|---|---:|
| \((1,2)\) | 1 |
| \((2,3)\) | 2 |
| \((1,3)\) | 3 |
| \((3,4)\) | 4 |
| \((4,5)\) | 5 |
| \((2,5)\) | 7 |
| \((1,5)\) | 8 |

Các cạnh đã được liệt kê theo trọng số tăng dần. Ban đầu có năm tập:

~~~text
{1}  {2}  {3}  {4}  {5}
~~~

Xử lý lần lượt:

| Cạnh | Hai đầu cùng tập? | Quyết định | Số cạnh được chọn |
|---|---|---|---:|
| \((1,2)\), trọng số 1 | Không | Chọn | 1 |
| \((2,3)\), trọng số 2 | Không | Chọn | 2 |
| \((1,3)\), trọng số 3 | Có | Bỏ vì tạo chu trình | 2 |
| \((3,4)\), trọng số 4 | Không | Chọn | 3 |
| \((4,5)\), trọng số 5 | Không | Chọn | 4 |

Khi đã chọn \(V-1=4\) cạnh, thuật toán dừng. Cây thu được gồm:

\[
T=\{(1,2),(2,3),(3,4),(4,5)\}
\]

và tổng trọng số:

\[
W(T)=1+2+4+5=12.
\]

Cạnh \((1,3)\) bị bỏ vì tại thời điểm xét đã có đường \(1\to2\to3\). Thêm cạnh đó sẽ tạo chu trình \(1-2-3-1\).

## 7. Chứng minh tính đúng đắn: rừng luôn không có chu trình

Ta chứng minh bất biến:

> Sau mỗi bước, tập cạnh được chọn tạo thành một rừng, tức không chứa chu trình.

**Khởi tạo:** ban đầu chưa có cạnh, nên đồ thị con không có chu trình.

**Duy trì:** một cạnh \((u,v)\) chỉ được chọn khi FIND(u) khác FIND(v). Khi đó \(u\) và \(v\) thuộc hai thành phần khác nhau, nên chưa có đường đi giữa chúng trong rừng hiện tại. Thêm cạnh nối hai thành phần không thể tạo chu trình.

Nếu hai đầu cùng tập, thuật toán bỏ cạnh nên cấu trúc không thay đổi.

Vì vậy, sau mọi bước, các cạnh đã chọn luôn tạo thành một rừng.

Khi đồ thị liên thông và thuật toán chọn đủ \(V-1\) cạnh, rừng có một thành phần chứa tất cả đỉnh. Một rừng liên thông là cây, nên kết quả là cây khung.

## 8. Chứng minh tối ưu bằng tính chất lát cắt

Một **lát cắt** chia tập đỉnh thành hai phần không rỗng \(S\) và \(V\setminus S\). Một cạnh băng qua lát cắt nếu một đầu nằm trong \(S\), đầu còn lại nằm ngoài \(S\).

**Tính chất cạnh nhẹ nhất qua lát cắt:** nếu một cạnh \(e\) có trọng số nhỏ nhất trong số các cạnh băng qua một lát cắt, thì tồn tại một cây khung nhỏ nhất chứa \(e\). Nếu trọng số nhỏ nhất là duy nhất, cạnh đó thuộc mọi cây khung nhỏ nhất.

Ta áp dụng tính chất này cho mỗi cạnh Kruskal chọn. Tại thời điểm xét cạnh \(e=(u,v)\), hai đầu thuộc hai thành phần khác nhau của rừng hiện tại. Xét lát cắt có một phía là toàn bộ đỉnh trong thành phần của \(u\), phía còn lại chứa các thành phần khác, trong đó có \(v\).

Vì các cạnh được xét theo thứ tự không giảm, mọi cạnh nhẹ hơn \(e\) đã được xử lý. Một cạnh nhẹ hơn băng qua lát cắt này không thể đã bị bỏ vì hai đầu cùng thành phần: các thành phần DSU chỉ hợp nhất, không tách ra, nên nếu hai đầu từng cùng thành phần thì chúng vẫn cùng thành phần hiện tại. Do đó không có cạnh nhẹ hơn nào băng qua lát cắt hiện tại.

Vậy \(e\) là cạnh nhẹ nhất băng qua lát cắt đã chọn và là một cạnh an toàn: có thể thêm \(e\) mà vẫn còn ít nhất một cây khung nhỏ nhất chứa toàn bộ các cạnh đã chọn.

Theo quy nạp, mọi cạnh được Kruskal chọn đều an toàn. Khi đồ thị liên thông và đã có \(V-1\) cạnh, kết quả là cây khung nhỏ nhất.

Nếu có nhiều cạnh cùng trọng số nhỏ nhất, có thể có nhiều cây khung nhỏ nhất. Kruskal vẫn đúng; thứ tự xử lý các cạnh bằng trọng số có thể quyết định cây cụ thể được trả về.

## 9. Vì sao sắp xếp cạnh là phần chi phí lớn?

Gọi \(m=|E|\) là số cạnh. Kruskal chuẩn cần xử lý cạnh theo trọng số không giảm. Nếu dùng thuật toán sắp xếp so sánh như heapsort hoặc mergesort, thời gian sắp xếp là:

\[
T_{\mathrm{sort}}(m)=O(m\log m).
\]

Đây là chi phí trên danh sách cạnh, không phải trên số đỉnh. Nếu đồ thị có nhiều cạnh hơn nhiều so với số đỉnh, thay \(m\) bằng \(V\) trong biểu thức này sẽ cho cận sai.

Sau khi sắp xếp, thuật toán duyệt danh sách cạnh một lần. Mỗi cạnh gây tối đa hai lần FIND bên trong UNION, cộng một số thao tác hằng số để nối gốc và thêm cạnh vào kết quả.

Do đó:

\[
T_{\mathrm{DSU}}(V,m)=O((V+m)\alpha(V)).
\]

Chi phí \(O(V)\) là khởi tạo DSU; chi phí theo \(m\) đến từ các lần kiểm tra và hợp thành phần.

## 10. Tổng hợp truy hồi thời gian

Có thể tách thời gian Kruskal thành ba phần:

### 10.1. Khởi tạo

Tạo một tập cho mỗi đỉnh:

\[
T_{\mathrm{init}}(V)=O(V).
\]

### 10.2. Sắp xếp cạnh

Sắp xếp \(m\) cạnh theo trọng số:

\[
T_{\mathrm{sort}}(m)=O(m\log m)
\]

với sắp xếp so sánh hiệu quả.

### 10.3. Duyệt cạnh và thao tác DSU

Có tối đa \(m\) lần gọi UNION; mỗi lần gọi hai lần FIND. Với hợp theo rank/kích thước và nén đường đi, tổng chi phí khấu hao:

\[
T_{\mathrm{DSU}}(V,m)=O((V+m)\alpha(V)).
\]

### 10.4. Tổng thời gian

Cộng các thành phần:

\[
\boxed{
T_{\mathrm{Kruskal}}(V,m)
=O\bigl(V+m\log m+(V+m)\alpha(V)\bigr).
}
\]

Đây là cận tổng quát cho cách cài đặt dùng sắp xếp so sánh và DSU tối ưu thông dụng. Nếu trọng số có chi phí so sánh \(C_w\) thay vì hằng số, phần sắp xếp cần nhân thêm chi phí so sánh tương ứng:

\[
O(m\log m\cdot C_w).
\]

Nếu cạnh được lưu theo bản ghi lớn, chi phí di chuyển bản ghi trong sắp xếp cũng có thể đáng kể. Có thể sắp xếp mảng chỉ số hoặc con trỏ đến cạnh để giảm sao chép dữ liệu lớn, nhưng khi đó cần tính chi phí truy cập gián tiếp.

## 11. Khi nào phần sắp xếp chi phối?

Với \(m\) đủ lớn, \(\alpha(V)\) tăng rất chậm so với \(\log m\). Vì vậy, trong mô hình RAM thông thường, phần \(m\log m\) thường lớn hơn phần thao tác DSU.

Đối với đồ thị đơn:

\[
m\leq\frac{V(V-1)}2=O(V^2).
\]

Suy ra:

\[
\log m=O(\log V).
\]

Khi đồ thị liên thông có \(V\geq2\), \(m\geq V-1\), nên cận thường được viết gọn:

\[
T_{\mathrm{Kruskal}}=O(m\log V).
\]

Việc viết gọn này dựa trên giả thiết đồ thị đơn và liên thông. Với đa đồ thị có nhiều cạnh song song, \(m\) có thể lớn hơn \(V^2\), nên nên giữ \(\log m\) trong biểu thức tổng quát.

Nếu đồ thị có rất nhiều đỉnh cô lập, \(V\) có thể lớn trong khi \(m\) nhỏ. Khi đó chi phí khởi tạo \(O(V)\) không thể bị bỏ qua.

## 12. Phân tích theo đồ thị thưa và đồ thị dày

Một đồ thị **thưa** có số cạnh gần tuyến tính theo số đỉnh, chẳng hạn \(m=O(V)\). Khi đó:

\[
T_{\mathrm{sort}}=O(V\log V),
\]

và tổng thời gian Kruskal là \(O(V\log V)\) trong mô hình chuẩn.

Một đồ thị **dày** có số cạnh gần \(V^2\). Khi đó:

\[
m=\Theta(V^2),
\qquad
T_{\mathrm{sort}}=O(V^2\log V).
\]

Phần sắp xếp cạnh có thể rất tốn kém vì phải xử lý số lượng cạnh bậc hai. Với đồ thị dày được biểu diễn bằng ma trận kề, thuật toán Prim có cách cài đặt \(O(V^2)\), có thể phù hợp hơn. Với biểu diễn danh sách cạnh và hàng đợi ưu tiên, Prim có cận khác; lựa chọn thuật toán phụ thuộc cách biểu diễn và mật độ đồ thị.

| Loại đồ thị | Quan hệ số cạnh | Cận Kruskal thường dùng |
|---|---:|---:|
| Thưa | \(m=O(V)\) | \(O(V\log V)\) |
| Dày, đồ thị đơn | \(m=\Theta(V^2)\) | \(O(V^2\log V)\) |
| Tổng quát, có thể nhiều cạnh song song | \(m\) độc lập với \(V^2\) | \(O(V+m\log m+(V+m)\alpha(V))\) |

## 13. Dừng sớm và số thao tác DSU

Nếu đồ thị liên thông, Kruskal dừng ngay sau khi chọn \(V-1\) cạnh. Khi đó không cần gọi DSU cho các cạnh còn lại.

Tuy nhiên, thuật toán chuẩn vẫn phải sắp xếp toàn bộ danh sách cạnh trước khi duyệt, nên chi phí sắp xếp vẫn là \(O(m\log m)\). Dừng sớm làm giảm số thao tác DSU thực tế nhưng không loại bỏ chi phí sắp xếp đã thực hiện.

Nếu đồ thị không liên thông, không thể đạt \(V-1\) cạnh. Thuật toán phải xét hết các cạnh để hoàn thành rừng khung nhỏ nhất.

Gọi \(r\) là số thành phần liên thông của đồ thị. Rừng khung nhỏ nhất có:

\[
V-r
\]

cạnh. Với đồ thị liên thông, \(r=1\) và số cạnh là \(V-1\).

## 14. Xử lý cạnh trùng, cạnh song song và khuyên

Kruskal có thể xử lý:

- **Cạnh song song:** nhiều cạnh nối cùng một cặp đỉnh. Thuật toán xét cạnh có trọng số nhỏ trước; các cạnh sau có thể bị bỏ nếu hai đầu đã liên thông.
- **Cạnh khuyên:** cạnh nối một đỉnh với chính nó. Hai đầu chắc chắn cùng DSU set, nên UNION trả về false và cạnh bị bỏ.
- **Trọng số bằng nhau:** thứ tự giữa các cạnh bằng trọng số có thể tùy ý hoặc dùng thêm mã cạnh làm tiêu chí phụ. Cây kết quả có thể khác nhưng vẫn tối ưu.
- **Trọng số âm:** vẫn hợp lệ; sắp xếp tăng dần và tính chất lát cắt không yêu cầu trọng số không âm.

Nếu cần kết quả xác định giữa các lần chạy, có thể sắp xếp theo bộ khóa \((w,id)\), trong đó id là mã cạnh duy nhất. Quy tắc phụ này chỉ quyết định thứ tự giữa các cạnh cùng trọng số.

## 15. Cận dưới và giới hạn của lập luận sắp xếp

Với cách cài đặt Kruskal chuẩn, sắp xếp so sánh \(m\) trọng số tốn \(O(m\log m)\) trong trường hợp xấu nhất. Mô hình so sánh có cận dưới \(\Omega(m\log m)\) để sắp xếp hoàn toàn \(m\) khóa phân biệt.

Tuy nhiên, không nên suy ra rằng mọi thuật toán tìm cây khung nhỏ nhất đều cần sắp xếp đầy đủ mọi cạnh hoặc đều có cận dưới \(\Omega(m\log m)\). Kruskal chọn một thứ tự xử lý cụ thể và trả chi phí cho việc sắp xếp đó. Các thuật toán MST khác có thể tổ chức công việc khác, và các giả định về miền trọng số hoặc mô hình tính toán cũng có thể thay đổi lựa chọn.

Nếu trọng số là số nguyên trong miền nhỏ, có thể dùng counting sort hoặc radix sort để sắp xếp nhanh hơn sắp xếp so sánh trong những điều kiện phù hợp. Khi đó phải tính chi phí phụ thuộc kích thước miền giá trị và biểu diễn trọng số.

## 16. Bộ nhớ của Kruskal

Với biểu diễn danh sách cạnh:

- Danh sách cạnh cần \(O(m)\) bộ nhớ.
- Mảng parent cần \(O(V)\).
- Mảng rank hoặc size cần \(O(V)\).
- Danh sách kết quả cần tối đa \(O(V)\) cạnh nếu đồ thị liên thông; với rừng khung cũng không quá \(V-1\) cạnh.

Tổng bộ nhớ:

\[
S(V,m)=O(V+m).
\]

Nếu sắp xếp tại chỗ, thuật toán sắp xếp có thể chỉ cần bộ nhớ phụ nhỏ hoặc \(O(\log m)\), tùy thuật toán cụ thể. Nếu dùng mergesort trên danh sách cạnh, bộ nhớ phụ thường là \(O(m)\). Vì vậy, khi báo cáo bộ nhớ cần nêu thuật toán sắp xếp được dùng và liệu danh sách kết quả có được lưu riêng hay không.

Nếu đồ thị đầu vào đã nằm trong bộ nhớ và danh sách cạnh được phép thay đổi thứ tự, có thể sắp xếp trực tiếp. Nếu cần giữ nguyên đầu vào, phải tạo bản sao hoặc sắp xếp chỉ số cạnh; bản sao làm tăng bộ nhớ lên \(O(m)\).

## 17. Chi phí I/O khi danh sách cạnh lớn

Khi \(m\) quá lớn để chứa toàn bộ cạnh trong RAM, sắp xếp cạnh trở thành bài toán ngoài bộ nhớ. Chi phí không chỉ là số phép so sánh mà còn là số khối đọc và ghi.

Trong mô hình I/O:

- \(B\) là số bản ghi có thể truyền trong một khối.
- \(M\) là dung lượng bộ nhớ chính tính theo số bản ghi.
- Một lần đọc hoặc ghi một khối được tính là một phép I/O.

Sắp xếp ngoài bộ nhớ bằng kỹ thuật phân đoạn và trộn nhiều lượt có cận I/O thường được biểu diễn:

\[
\operatorname{Sort}(m)
=\Theta\left(
\frac mB\log_{M/B}\frac mB
\right)
\]

trong mô hình chuẩn với \(M\) đủ lớn so với \(B\). Đây là cận số lần truyền khối, không phải cận thời gian CPU.

Sau khi sắp xếp, Kruskal đọc cạnh theo thứ tự. Nếu các mảng DSU vừa RAM, thao tác cha/rank/size thường ở bộ nhớ chính. Nếu DSU cũng không vừa RAM, các truy cập cha có thể ngẫu nhiên và gây I/O khó dự đoán; cần thiết kế thuật toán đồ thị ngoài bộ nhớ hoặc tổ chức dữ liệu theo khối.

Với dữ liệu lớn, việc đọc tuần tự cạnh sau sắp xếp thường có tính cục bộ tốt. Chi phí DSU trên các mảng nhỏ hơn thường không chi phối I/O, nhưng không được giả định điều đó nếu số đỉnh rất lớn.

## 18. So sánh Kruskal với Prim

Cả Kruskal và Prim đều tìm cây khung nhỏ nhất, nhưng tổ chức công việc khác nhau:

| Tiêu chí | Kruskal | Prim |
|---|---|---|
| Đơn vị lựa chọn | Cạnh nhẹ nhất chưa xét | Cạnh nhẹ nhất nối cây hiện tại với đỉnh ngoài cây |
| Cấu trúc hỗ trợ | DSU | Hàng đợi ưu tiên hoặc mảng khóa |
| Chi phí nổi bật | Sắp xếp cạnh | Cập nhật và lấy khóa nhỏ nhất |
| Biểu diễn thuận lợi | Danh sách cạnh | Danh sách kề hoặc ma trận kề |
| Cận phổ biến | \(O(m\log m)\) cộng DSU | \(O(m\log V)\) với heap nhị phân; \(O(V^2)\) với ma trận |

Kruskal thường phù hợp với đồ thị thưa có danh sách cạnh sẵn. Prim với ma trận kề có thể phù hợp với đồ thị dày. Không có một thuật toán luôn tốt nhất cho mọi cách biểu diễn và mọi mật độ.

## 19. Ví dụ tính tổng chi phí

Giả sử đồ thị có:

\[
V=10^5,\qquad m=3\cdot10^5.
\]

Đây là đồ thị thưa vì \(m=O(V)\). Các thành phần chi phí có bậc:

- Khởi tạo DSU: \(O(10^5)\).
- Sắp xếp cạnh: \(O(3\cdot10^5\log(3\cdot10^5))\).
- DSU: \(O((10^5+3\cdot10^5)\alpha(10^5))\).

Trong thực tế, \(\alpha(10^5)\) rất nhỏ. Sắp xếp cạnh thường chi phối số phép toán. Tuy nhiên, thời gian thực còn phụ thuộc cách lưu cạnh, bộ nhớ đệm, so sánh trọng số và số lần hoán đổi.

Nếu đồ thị có \(V=10^5\) nhưng \(m=10^8\), phần sắp xếp tăng mạnh và bộ nhớ lưu danh sách cạnh có thể trở thành vấn đề. Khi đó cần xem xét thuật toán khác, biểu diễn dữ liệu ngoài bộ nhớ hoặc tận dụng miền trọng số nếu có.

## 20. Phân tích thời gian khi trọng số có chi phí so sánh khác nhau

Mô hình đơn giản xem mỗi phép so sánh trọng số là \(O(1)\). Điều này hợp lý với số nguyên hoặc số thực có độ rộng cố định trong mô hình RAM.

Nếu trọng số là chuỗi, số nguyên lớn hoặc đối tượng có phép so sánh phức tạp, gọi \(C_w\) là chi phí so sánh hai trọng số. Khi đó:

\[
T_{\mathrm{sort}}=O(m\log m\cdot C_w).
\]

DSU không so sánh trọng số; nó chỉ xử lý chỉ số đỉnh và con trỏ cha. Do đó tổng thời gian có thể viết:

\[
O\left(
m\log m\cdot C_w
+(V+m)\alpha(V)
+V
\right).
\]

Nếu di chuyển toàn bộ bản ghi cạnh có kích thước \(s\) byte trong quá trình sắp xếp, chi phí băng thông bộ nhớ cũng phụ thuộc \(s\). Sắp xếp các chỉ số cạnh thay vì bản ghi có thể giảm lượng dữ liệu di chuyển, nhưng thêm truy cập gián tiếp khi so sánh.

## 21. Song song hóa và giới hạn phụ thuộc

Sắp xếp cạnh có các thuật toán song song, nhưng phần duyệt cạnh của Kruskal có phụ thuộc trạng thái DSU:

- Quyết định chọn hay bỏ một cạnh phụ thuộc các phép hợp trước đó.
- Hai cạnh khác nhau có thể cùng tác động đến các thành phần, nên thực hiện UNION đồng thời cần đồng bộ để bảo toàn tính đúng đắn.
- Sắp xếp song song không tự động làm toàn bộ Kruskal song song.

Một triển khai song song cần dùng thuật toán MST song song hoặc thiết kế xử lý theo lô có chứng minh riêng. Không thể đơn giản chạy các UNION không khóa trên cùng mảng cha và giả định kết quả tương đương với thứ tự Kruskal tuần tự.

Vì vậy, cận tuần tự \(O(m\log m+(V+m)\alpha(V))\) không trực tiếp mô tả thời gian chạy song song. Khi phân tích song song cần tách tổng công việc, độ sâu phụ thuộc và chi phí đồng bộ.

## 22. Quy trình phân tích một cài đặt Kruskal

Khi giải bài toán hoặc đọc mã nguồn Kruskal, hãy thực hiện:

1. **Xác định loại đồ thị:** vô hướng, có trọng số; liên thông hay có thể không liên thông; có cạnh song song hoặc khuyên không?
2. **Xác định đầu ra:** cây khung nhỏ nhất hay rừng khung nhỏ nhất?
3. **Đếm kích thước:** \(V\) đỉnh và \(m\) cạnh.
4. **Xác định cách sắp xếp:** so sánh, counting sort, radix sort hay thứ tự cạnh đã có sẵn.
5. **Tính chi phí sắp xếp:** không thay \(m\) bằng \(V\) nếu chưa có quan hệ giữa chúng.
6. **Kiểm tra DSU:** có hợp theo rank/kích thước và nén đường đi không?
7. **Đếm thao tác DSU:** tối đa \(m\) lần hợp, mỗi lần gọi hai lần tìm gốc.
8. **Cộng khởi tạo:** tạo tập riêng cho \(V\) đỉnh tốn \(O(V)\).
9. **Xem điều kiện dừng:** \(V-1\) cạnh chỉ đạt được nếu đồ thị liên thông.
10. **Tính bộ nhớ:** danh sách cạnh, DSU, kết quả và vùng phụ của sắp xếp.
11. **Xét I/O:** danh sách cạnh và DSU có vừa RAM không?
12. **Đối chiếu thuật toán khác:** với đồ thị dày hoặc biểu diễn ma trận, so sánh với Prim.

## 23. Những lỗi thường gặp

- **Chọn cạnh nhẹ nhất mà không kiểm tra chu trình:** có thể tạo đồ thị con không phải cây.
- **Dùng DSU nhưng quên gọi FIND trước khi hợp:** cần so sánh đại diện, không so sánh trực tiếp hai đỉnh.
- **Bỏ chi phí sắp xếp:** đây thường là thành phần chi phối của Kruskal.
- **Viết \(O(V\log V)\) cho mọi đồ thị:** số lượng cạnh là \(m\); cận sắp xếp đúng là \(O(m\log m)\).
- **Quên chi phí khởi tạo DSU:** nếu có nhiều đỉnh cô lập, \(O(V)\) vẫn đáng kể dù \(m\) nhỏ.
- **Nhầm cây khung với rừng khung:** đồ thị không liên thông không thể có cây khung chứa tất cả đỉnh.
- **Dừng sau \(V-1\) cạnh mà không xét giả thiết liên thông:** điều kiện này chỉ xác nhận một cây khung khi đồ thị liên thông.
- **Gọi \(O(\alpha(V))\) là cận xấu nhất của từng FIND:** đây là cận khấu hao cho cả chuỗi khi dùng cả hợp theo rank/size và nén đường đi.
- **Cho rằng mọi thuật toán MST đều phải sắp xếp toàn bộ cạnh:** đó là đặc điểm của cách cài Kruskal chuẩn, không phải kết luận tổng quát cho mọi thuật toán MST.
- **Bỏ qua cạnh bằng trọng số:** nhiều MST có thể cùng tồn tại; thứ tự phá hòa có thể đổi cây kết quả nhưng không làm mất tính tối ưu.
- **Không tính bộ nhớ sắp xếp:** mergesort, heapsort và sắp xếp chỉ số có yêu cầu bộ nhớ phụ khác nhau.
- **Đồng thời hóa UNION tùy tiện:** các thao tác DSU có phụ thuộc và cần đồng bộ hoặc thuật toán song song có chứng minh riêng.

## 24. Tự kiểm tra

**Câu 1.** Kruskal chọn cạnh theo thứ tự nào?

**Đáp án:** Theo trọng số không giảm, từ cạnh nhẹ nhất đến nặng hơn.

**Câu 2.** Vì sao Kruskal bỏ cạnh nếu hai đầu đã thuộc cùng DSU set?

**Đáp án:** Hai đầu đã có đường đi trong rừng hiện tại; thêm cạnh sẽ tạo chu trình.

**Câu 3.** Khi đồ thị liên thông có \(V\) đỉnh, cây khung có bao nhiêu cạnh?

**Đáp án:** \(V-1\) cạnh.

**Câu 4.** Chi phí sắp xếp \(m\) cạnh bằng sắp xếp so sánh hiệu quả là bao nhiêu?

**Đáp án:** \(O(m\log m)\).

**Câu 5.** Vì sao tổng chi phí DSU trong Kruskal có dạng \(O((V+m)\alpha(V))\)?

**Đáp án:** Có \(O(V)\) thao tác khởi tạo và tối đa \(O(m)\) lần hợp, mỗi lần hợp thực hiện số hằng lần FIND; hợp theo rank/size kết hợp nén đường đi có chi phí khấu hao \(O(\alpha(V))\) mỗi thao tác.

**Câu 6.** Tổng thời gian tổng quát của Kruskal với sắp xếp so sánh và DSU tối ưu là gì?

**Đáp án:** \(O(V+m\log m+(V+m)\alpha(V))\).

**Câu 7.** Nếu đồ thị không liên thông, Kruskal trả về gì?

**Đáp án:** Rừng khung nhỏ nhất gồm một cây khung cho mỗi thành phần liên thông.

**Câu 8.** Vì sao không thể kết luận mọi thuật toán MST cần \(O(m\log m)\)?

**Đáp án:** Cận đó là chi phí sắp xếp so sánh trong cách cài Kruskal chuẩn. Thuật toán MST khác có thể tổ chức công việc khác hoặc tận dụng giả thiết về trọng số và biểu diễn dữ liệu.

## Kết luận

Kruskal sắp xếp các cạnh theo trọng số tăng dần rồi chỉ chọn cạnh nối hai thành phần khác nhau. DSU kiểm tra điều kiện này bằng đại diện tập hợp; hợp theo rank hoặc kích thước kết hợp nén đường đi giúp tổng chi phí thao tác là \(O((V+m)\alpha(V))\). Với sắp xếp so sánh, tổng thời gian là \(O(V+m\log m+(V+m)\alpha(V))\), thường được rút gọn thành \(O(m\log V)\) cho đồ thị đơn, liên thông. Cần phân biệt cây khung với rừng khung, cận sắp xếp với cận DSU, và chi phí RAM với chi phí I/O. Chứng minh tính đúng đắn dựa trên việc rừng không tạo chu trình và tính chất cạnh nhẹ nhất qua lát cắt; nhờ đó mọi cạnh được chọn đều an toàn và kết quả cuối là cây khung nhỏ nhất khi đồ thị liên thông.
