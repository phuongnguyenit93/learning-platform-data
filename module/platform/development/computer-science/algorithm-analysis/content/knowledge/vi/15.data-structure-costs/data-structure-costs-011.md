# DSU: hợp theo hạng, nén đường đi và chi phí cả chuỗi

Cấu trúc tập hợp rời nhau (Disjoint Set Union, DSU), còn gọi là Union-Find, duy trì một tập các phần tử được chia thành những nhóm không giao nhau. Cấu trúc hỗ trợ hai thao tác chính: tìm đại diện của nhóm chứa một phần tử và hợp nhất hai nhóm. Một cài đặt đơn giản có thể tạo ra cây rất sâu, khiến thao tác tìm đại diện tốn thời gian tuyến tính. Hai kỹ thuật **hợp theo hạng hoặc kích thước** và **nén đường đi** phối hợp với nhau để làm cho một chuỗi thao tác có chi phí khấu hao gần như hằng số trên mỗi thao tác.

Phân tích DSU là ví dụ quan trọng về phân tích khấu hao: một thao tác riêng lẻ vẫn có thể đi qua nhiều nút, nhưng các thao tác trước đó làm cấu trúc phẳng dần và khiến tổng chi phí của cả chuỗi rất nhỏ. Vì vậy, cần phân biệt thời gian xấu nhất của một thao tác, thời gian khấu hao theo một chuỗi thao tác cố định và thời gian kỳ vọng theo một phân phối ngẫu nhiên.

Bài học này thuộc chương **Chi phí cấu trúc dữ liệu** của module **COMPUTER_SCIENCE_ALGORITHM_ANALYSIS**. Module phân tích tính đúng đắn, thời gian và bộ nhớ bằng ký pháp tiệm cận, vòng lặp, hệ thức truy hồi, phân tích khấu hao và xác suất; đồng thời xét cận dưới, độ khó, thuật toán song song, chi phí vào/ra và đo thực nghiệm. Bài học tập trung vào bất biến của DSU, hợp theo hạng/kích thước, nén đường đi, định lý độ phức tạp cho cả chuỗi và cách áp dụng khi giải bài toán kết nối.

## 1. Bài toán tập hợp rời nhau

Giả sử có \(n\) phần tử. Ban đầu, mỗi phần tử thuộc một tập riêng. Qua thời gian, ta nhận các yêu cầu:

- Tìm xem hai phần tử có thuộc cùng một tập hay không.
- Hợp nhất tập chứa phần tử \(x\) với tập chứa phần tử \(y\).

DSU biểu diễn mỗi tập bằng một cây có gốc. Mỗi nút lưu con trỏ cha; gốc của cây là đại diện của tập và có cha trỏ đến chính nó.

Các thao tác chuẩn:

- **MAKE-SET(x):** tạo một tập chỉ chứa \(x\).
- **FIND(x):** trả về gốc của cây chứa \(x\).
- **UNION(x, y):** hợp nhất hai tập chứa \(x\) và \(y\), nếu chúng khác nhau.

Ví dụ, ban đầu:

~~~text
{1}  {2}  {3}  {4}  {5}  {6}
~~~

Sau **UNION(1, 2)** và **UNION(3, 4)**, có thể có:

~~~text
  1       3       5       6
  |       |
  2       4
~~~

Nếu tiếp tục **UNION(2, 3)**, hai nhóm đầu được hợp nhất:

~~~text
      1
    /   \
   2     3
         |
         4

  5       6
~~~

Hình dạng cụ thể phụ thuộc quy tắc chọn gốc khi hợp nhất. DSU chỉ cần bảo đảm mọi phần tử trong cùng một tập đi đến cùng một gốc.

## 2. Biểu diễn bằng mảng cha

Với các phần tử đánh số từ \(1\) đến \(n\), ta dùng mảng \(parent[1..n]\). Khởi tạo:

~~~text
MAKE-SET(x):
    parent[x] = x
~~~

Một phép tìm đại diện đi theo các con trỏ cha cho đến khi gặp gốc:

~~~text
FIND(x):
    while parent[x] != x:
        x = parent[x]
    return x
~~~

Để hợp hai tập, trước tiên tìm gốc của hai phần tử. Nếu hai gốc bằng nhau, chúng đã thuộc cùng một tập. Nếu khác nhau, nối một gốc vào gốc còn lại:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    parent[ry] = rx
~~~

Cách cài đặt này đúng về mặt phân hoạch: mọi nút trong cây của \(ry\) giờ đi theo cha đến \(rx\). Nhưng nếu luôn nối gốc thứ hai vào gốc thứ nhất mà không quan tâm kích thước hoặc chiều cao, cây có thể trở nên rất sâu.

## 3. Vì sao nối tùy ý có thể tạo cây cao?

Xét dãy hợp nhất làm gốc mới nối vào gốc cũ theo hướng tạo chuỗi:

~~~text
UNION(1, 2)
UNION(2, 3)
UNION(3, 4)
UNION(4, 5)
...
~~~

Tùy quy tắc nối gốc, cây có thể có dạng:

~~~text
1
|
2
|
3
|
4
|
5
|
...
~~~

Với \(n\) phần tử, chiều cao có thể là \(n-1\). Một lần **FIND** ở cuối chuỗi phải đi qua \(\Theta(n)\) con trỏ cha.

Nếu có \(m\) thao tác tìm trên các phần tử ở sâu, tổng thời gian có thể lên đến \(O(mn)\). Do đó, chỉ dùng mảng cha và nối gốc tùy ý chưa khai thác được cấu trúc của các tập.

## 4. Hợp theo kích thước (union by size)

Mỗi gốc lưu thêm kích thước của tập:

\[
size[root]=\text{số phần tử trong cây có gốc }root.
\]

Khởi tạo:

~~~text
MAKE-SET(x):
    parent[x] = x
    size[x] = 1
~~~

Khi hợp hai tập khác nhau, nối cây nhỏ hơn vào cây lớn hơn:

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if size[rx] < size[ry]:
        swap(rx, ry)

    parent[ry] = rx
    size[rx] = size[rx] + size[ry]
~~~

Chỉ kích thước tại gốc còn được dùng để quyết định lần hợp tiếp theo. Giá trị **size** ở một nút không còn là kích thước của cây con hiện tại sau khi nút đó trở thành nút không phải gốc; có thể bỏ qua hoặc không cập nhật nó.

### 4.1. Vì sao chiều cao chỉ là \(O(\log n)\)?

Xét một phần tử \(x\). Độ sâu của \(x\) chỉ tăng khi gốc của cây đang chứa \(x\) bị nối làm con của một gốc khác.

Theo quy tắc hợp theo kích thước, cây nhận \(x\) phải có kích thước ít nhất bằng cây bị nối vào. Vì vậy, sau khi hai cây được hợp:

\[
size_{\mathrm{mới}}\geq2\,size_{\mathrm{cũ}}.
\]

Mỗi lần độ sâu của \(x\) tăng, kích thước tập chứa \(x\) ít nhất tăng gấp đôi. Ban đầu kích thước là 1 và không thể vượt quá \(n\). Nếu \(d\) là số lần độ sâu tăng:

\[
2^d\leq n
\quad\Longrightarrow\quad
d\leq\log_2 n.
\]

Do đó, trước khi dùng nén đường đi, chiều cao cây được giới hạn:

\[
\boxed{h=O(\log n).}
\]

**FIND** cần \(O(\log n)\) thời gian trong trường hợp xấu nhất. Một phép **UNION** thực hiện hai lần **FIND** rồi nối gốc trong \(O(1)\), nên cũng có cận \(O(\log n)\).

## 5. Hợp theo hạng (union by rank)

Thay vì lưu kích thước, ta có thể lưu một đại lượng gọi là **hạng** (rank) tại mỗi gốc. Rank là cận trên phục vụ kiểm soát chiều cao, không nhất thiết bằng chiều cao thật của cây.

Khởi tạo:

~~~text
MAKE-SET(x):
    parent[x] = x
    rank[x] = 0
~~~

Khi hợp hai cây có gốc khác nhau:

- Gốc có rank nhỏ hơn được nối vào gốc có rank lớn hơn.
- Nếu hai rank bằng nhau, chọn một gốc làm cha và tăng rank của gốc đó lên 1.

~~~text
UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if rank[rx] < rank[ry]:
        swap(rx, ry)

    parent[ry] = rx

    if rank[rx] == rank[ry]:
        rank[rx] = rank[rx] + 1
~~~

Rank chỉ tăng khi hai cây có rank bằng nhau được hợp nhất. Rank của nút không phải gốc không còn được dùng để quyết định hợp; rank của nó được giữ nguyên.

### 5.1. Bất biến của rank

Với mỗi cạnh cha-con \(x\to parent[x]\), rank của cha lớn hơn rank của con:

\[
rank[parent[x]]>rank[x].
\]

Điều này đúng ngay sau khi hợp:

- Nếu rank hai gốc khác nhau, gốc rank thấp được nối dưới gốc rank cao.
- Nếu rank bằng nhau, rank của gốc được chọn làm cha tăng thêm 1.

Rank của một gốc có rank \(r\) đòi hỏi tập chứa gốc đó có ít nhất \(2^r\) phần tử. Chứng minh bằng quy nạp: rank 0 cần một phần tử; rank chỉ tăng khi hợp hai cây cùng rank \(r-1\), mỗi cây có ít nhất \(2^{r-1}\) phần tử, nên cây mới có ít nhất \(2^r\) phần tử.

Vì tập có tối đa \(n\) phần tử:

\[
2^{rank[root]}\leq n
\quad\Longrightarrow\quad
rank[root]\leq\lfloor\log_2n\rfloor.
\]

Rank tăng nghiêm ngặt trên mỗi đường từ nút lên gốc, nên chiều cao cây là \(O(\log n)\).

### 5.2. Rank không phải chiều cao hiện tại

Sau khi áp dụng nén đường đi, nhiều nút được nối trực tiếp đến gốc. Chiều cao thật có thể giảm mạnh, nhưng rank không giảm. Vì vậy, không được đọc **rank[x]** như chiều cao hiện tại của cây con gốc \(x\).

Rank là thông tin lịch sử có tính đơn điệu, được duy trì để chứng minh cận và chọn gốc khi hợp. Nén đường đi thay đổi liên kết cha nhưng không cần giảm rank.

## 6. Nén đường đi (path compression)

Hợp theo kích thước hoặc rank giới hạn chiều cao ở \(O(\log n)\). Nén đường đi làm cây phẳng dần trong quá trình tìm đại diện.

Phiên bản đệ quy:

~~~text
FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]
~~~

Nếu đường từ \(x\) đến gốc là:

~~~text
x -> a -> b -> root
~~~

sau **FIND(x)**, các nút trên đường được nối trực tiếp đến gốc:

~~~text
x ----\
a -----+--> root
b ----/
~~~

Nút gốc vẫn có cha trỏ đến chính nó. Việc gán cha cho các nút trên đường không thay đổi tập mà chúng thuộc về; nó chỉ rút ngắn đường đi trong các lần tìm sau.

### 6.1. Cài đặt lặp với hai lượt đi

Có thể nén đường đi mà không dùng đệ quy:

~~~text
FIND(x):
    root = x
    while parent[root] != root:
        root = parent[root]

    while parent[x] != x:
        next = parent[x]
        parent[x] = root
        x = next

    return root
~~~

Lượt đầu tìm gốc. Lượt thứ hai đi lại đường cũ và nối mỗi nút trực tiếp đến gốc. Biến **next** giữ cha cũ trước khi cập nhật, nhờ đó không làm mất phần đường còn lại.

### 6.2. Nén đường đi có làm thay đổi tính đúng đắn?

Không. Trước khi nén, một nút thuộc tập có gốc \(r\) nếu đi theo các con trỏ cha cuối cùng đến \(r\). Sau khi nén, nó vẫn trỏ đến chính \(r\). Đại diện không thay đổi, nên kết quả **FIND** không đổi.

Hơn nữa, việc thay một đường đi bằng cạnh trực tiếp đến gốc không thể tạo chu trình: gốc tự trỏ đến chính nó, còn các nút khác chỉ trỏ đến gốc.

## 7. Kết hợp hợp theo rank và nén đường đi

Hai kỹ thuật giải quyết hai khía cạnh bổ sung:

- Hợp theo rank hoặc kích thước ngăn cây mới trở nên quá sâu khi hợp.
- Nén đường đi rút ngắn các đường đã được duyệt trong thao tác **FIND**.

Khi kết hợp:

~~~text
MAKE-SET(x):
    parent[x] = x
    rank[x] = 0

FIND(x):
    if parent[x] != x:
        parent[x] = FIND(parent[x])
    return parent[x]

UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return

    if rank[rx] < rank[ry]:
        swap(rx, ry)

    parent[ry] = rx
    if rank[rx] == rank[ry]:
        rank[rx] = rank[rx] + 1
~~~

Có thể thay **rank** bằng **size** và nối cây nhỏ vào cây lớn. Không cần đồng thời lưu cả hai nếu chỉ dùng một tiêu chí hợp.

Trước khi nén đường đi, hợp theo rank bảo đảm độ sâu \(O(\log n)\). Nén đường đi làm các lần **FIND** tiếp theo nhanh hơn. Phân tích toàn chuỗi cho thấy hiệu quả mạnh hơn cận \(O(\log n)\) của từng thao tác.

## 8. Phân biệt thời gian một thao tác và chi phí cả chuỗi

Một lần **FIND** riêng lẻ vẫn có thể gặp đường đi dài \(O(\log n)\), kể cả khi cấu trúc dùng hợp theo rank và nén đường đi. Cận rất nhỏ của DSU được phát biểu theo **tổng chi phí của một chuỗi thao tác**, tức phân tích khấu hao.

Gọi:

- \(n\) là số phần tử được tạo bằng **MAKE-SET**.
- \(m\) là số thao tác **FIND** và **UNION** sau khởi tạo.

Với hợp theo rank (hoặc kích thước) kết hợp nén đường đi, định lý chuẩn cho biết tổng thời gian là:

\[
\boxed{O((n+m)\,\alpha(n))}
\]

theo một cách viết cận phổ biến. Có thể gặp các dạng chặt hơn dùng hàm Ackermann ngược hai tham số \(\alpha(m,n)\); các quy ước định nghĩa hàm có thể khác nhau, nhưng đều biểu diễn tốc độ tăng cực chậm.

Do đó, chi phí khấu hao trên mỗi thao tác là:

\[
O(\alpha(n)).
\]

Hàm \(\alpha(n)\) là hàm Ackermann ngược. Nó tăng chậm đến mức rất nhỏ với mọi kích thước dữ liệu có thể gặp trong thực tế. Tuy nhiên, về mặt lý thuyết nó không phải hằng số: không nên viết cận tiệm cận chính xác là \(O(1)\).

Không được diễn giải định lý này thành khẳng định rằng mọi lần **FIND** đều chắc chắn tốn \(O(\alpha(n))\) thời gian. Cận khấu hao áp dụng cho tổng chi phí của cả chuỗi, không phải cận xấu nhất độc lập cho từng thao tác.

## 9. Trực giác về hàm Ackermann ngược

Hàm Ackermann là một hàm tăng cực nhanh, nhanh hơn nhiều họ hàm lũy thừa lặp quen thuộc. Hàm Ackermann ngược \(\alpha(n)\) hỏi ngược lại: cần đi đến mức nào trong một hệ phân cấp tăng trưởng rất nhanh mới vượt qua \(n\)?

Vì hàm gốc tăng cực nhanh, hàm ngược tăng cực chậm. Trong phân tích DSU, hệ phân cấp Ackermann được dùng để chia các rank thành những vùng. Nén đường đi thường đưa nút lên cha có rank cao hơn; những lần đi qua các vùng rank thấp có thể được tính phí cho số lần tăng vùng hữu hạn. Số vùng cần xét được chặn bởi \(\alpha(n)\).

Đây là trực giác của chứng minh khấu hao. Chứng minh đầy đủ cần một cách phân nhóm rank và đếm số lần một nút có thể bị đi qua trong từng nhóm; chỉ nói rằng cây trở nên phẳng sau mỗi **FIND** là chưa đủ để chứng minh cận Ackermann ngược.

Trong sử dụng thuật toán, có thể nhớ ba mức:

| Cấu hình DSU | Cận thao tác hoặc chuỗi điển hình |
|---|---|
| Nối gốc tùy ý, không nén | Có thể \(O(n)\) cho một thao tác |
| Hợp theo rank/kích thước, không nén | \(O(\log n)\) cho mỗi thao tác |
| Hợp theo rank/kích thước và nén đường đi | \(O(\alpha(n))\) khấu hao mỗi thao tác trên cả chuỗi |

## 10. Phân tích khấu hao không phải phân tích xác suất

Hai khái niệm thường bị nhầm:

- **Phân tích khấu hao:** chứng minh tổng chi phí của mọi chuỗi thao tác hợp lệ bị chặn, kể cả khi chuỗi được chọn có chủ đích bất lợi. Không cần giả định đầu vào ngẫu nhiên.
- **Phân tích trung bình hoặc kỳ vọng:** lấy trung bình theo một phân phối xác suất trên đầu vào hoặc thao tác.

DSU với hợp theo rank và nén đường đi có bảo đảm khấu hao. Ta không cần giả sử các phần tử được hợp theo thứ tự ngẫu nhiên.

Một chuỗi thao tác có thể chứa một **FIND** tương đối đắt. Các thao tác trước đó và chính lần tìm này thay đổi cấu trúc, khiến nhiều lần tìm sau rẻ hơn. Phân tích khấu hao cộng chi phí của cả chuỗi để nắm bắt sự trao đổi đó.

## 11. Một cận đơn giản trước khi dùng định lý Ackermann

Với hợp theo rank hoặc kích thước, chiều cao cây không vượt quá \(O(\log n)\). Vì vậy, ngay cả khi chưa dùng phân tích nén đường đi:

\[
T_{\mathrm{FIND}}=O(\log n)
\]

trong trường hợp xấu nhất cho một thao tác. Một **UNION** gọi hai lần **FIND** nên cũng là \(O(\log n)\).

Với \(m\) thao tác:

\[
T_{\mathrm{sequence}}=O(m\log n)
\]

ngoài chi phí \(O(n)\) để tạo các tập ban đầu.

Đây là một cận hợp lệ nhưng chưa tận dụng lợi ích khấu hao của nén đường đi. Khi cả hai kỹ thuật được dùng, định lý cho cận tốt hơn:

\[
O((n+m)\alpha(n)).
\]

Việc trình bày cả hai cận giúp hiểu vì sao hợp theo rank quan trọng và vì sao chỉ nhìn chiều cao trước mỗi thao tác chưa phản ánh đầy đủ hiệu quả của nén đường đi.

## 12. Ví dụ chuỗi thao tác

Xét sáu phần tử \(1,\ldots,6\). Ta thực hiện:

~~~text
MAKE-SET(1), ..., MAKE-SET(6)
UNION(1, 2)
UNION(3, 4)
UNION(1, 3)
FIND(4)
UNION(5, 6)
UNION(1, 5)
FIND(2)
FIND(6)
~~~

Sau các phép hợp, mọi phần tử có thể thuộc cùng một tập. Kết quả đại diện của **FIND(2)** và **FIND(6)** phải giống nhau.

Khi **FIND(4)** đi qua một số nút trung gian, nén đường đi có thể nối **4** trực tiếp đến gốc. Một lần **FIND(6)** sau đó cũng có thể rút ngắn đường đi cho **6**. Nếu tiếp tục hỏi các phần tử này nhiều lần, độ sâu đường tìm thường rất nhỏ.

Điều cần lưu ý là đại diện cụ thể phụ thuộc thứ tự hợp và quy tắc phá hòa rank. Không nên giả định một phần tử cố định luôn là gốc; chỉ cần mọi phần tử trong cùng tập trả về cùng đại diện.

## 13. DSU trong thuật toán Kruskal

Thuật toán Kruskal tìm cây khung nhỏ nhất của đồ thị vô hướng có trọng số:

1. Sắp xếp các cạnh theo trọng số không giảm.
2. Ban đầu mỗi đỉnh là một tập riêng.
3. Duyệt từng cạnh \((u,v)\).
4. Nếu **FIND(u)** khác **FIND(v)**, thêm cạnh vào cây khung và gọi **UNION(u,v)**.
5. Dừng khi đã chọn \(V-1\) cạnh hoặc hết cạnh.

Mã giả:

~~~text
KRUSKAL(V, E):
    for each vertex v:
        MAKE-SET(v)

    sort E by nondecreasing weight
    result = empty set

    for each edge (u, v) in E:
        if FIND(u) != FIND(v):
            add (u, v) to result
            UNION(u, v)

    return result
~~~

Với \(V\) đỉnh và \(E\) cạnh:

- Khởi tạo DSU tốn \(O(V)\).
- Có tối đa \(O(E)\) lần tìm đại diện.
- Có tối đa \(V-1\) lần hợp thành công.
- DSU tốn \(O((V+E)\alpha(V))\) theo cận tổng quát.
- Sắp xếp cạnh tốn \(O(E\log E)\).

Vì vậy thời gian tổng thường được viết:

\[
O(E\log E+(V+E)\alpha(V)).
\]

Trong đồ thị đơn, \(\alpha(V)\) rất nhỏ và phần sắp xếp thường chi phối. Dù vậy, DSU vẫn cần được cài đúng để tránh làm các phép kiểm tra chu trình trở nên đắt.

## 14. DSU để đếm thành phần liên thông

Trong đồ thị vô hướng, ban đầu mỗi đỉnh là một thành phần riêng. Với mỗi cạnh \((u,v)\), hai đỉnh được nối nên ta thực hiện **UNION(u,v)**.

Sau khi xử lý mọi cạnh:

- Hai đỉnh \(u,v\) liên thông khi và chỉ khi **FIND(u) == FIND(v)**.
- Số thành phần liên thông bằng số gốc còn lại.

Có thể duy trì bộ đếm **components**:

~~~text
components = n

UNION(x, y):
    rx = FIND(x)
    ry = FIND(y)

    if rx == ry:
        return false

    link roots using rank or size
    components = components - 1
    return true
~~~

Chỉ giảm bộ đếm khi hai gốc khác nhau. Nếu gọi **UNION** trên hai phần tử đã cùng tập, số thành phần không đổi.

Với \(E\) cạnh, việc xây các thành phần liên thông dùng \(O((V+E)\alpha(V))\) thời gian và \(O(V)\) bộ nhớ cho DSU, ngoài bộ nhớ lưu đồ thị nếu cần.

## 15. DSU và bài toán tương đương

DSU cũng mô hình hóa quan hệ tương đương khi các thao tác chỉ hợp nhất lớp tương đương:

- Mỗi phần tử ban đầu thuộc một lớp riêng.
- Một yêu cầu tương đương giữa \(x\) và \(y\) làm hợp hai lớp nếu chúng khác nhau.
- **FIND** kiểm tra hai phần tử có cùng lớp hay không.

Ví dụ, trong một hệ thống gộp tài khoản theo các định danh được xác nhận là cùng chủ thể, DSU có thể duy trì các nhóm sau khi nhận từng quan hệ nối. Tuy nhiên, DSU chỉ biểu diễn phân hoạch hiện tại; nó không lưu đầy đủ lý do hoặc lịch sử quan hệ nếu ứng dụng cần truy vấn các thông tin đó.

## 16. Giới hạn của DSU

DSU chuẩn hỗ trợ hợp nhất các tập, nhưng không hỗ trợ tách một tập thành hai tập tùy ý.

Các thao tác được hỗ trợ hiệu quả:

- Tạo tập đơn.
- Tìm đại diện.
- Hợp hai tập.
- Kiểm tra hai phần tử có cùng tập.
- Đếm số tập nếu duy trì bộ đếm.

Các thao tác không được DSU chuẩn hỗ trợ trực tiếp:

- Xóa một phần tử khỏi tập mà vẫn giữ chính xác cấu trúc phân hoạch.
- Tách một tập đã hợp thành hai tập.
- Xóa một cạnh bất kỳ khỏi đồ thị động rồi cập nhật thành phần liên thông trong mọi trường hợp.
- Trả lời lịch sử các phép hợp nếu không lưu lịch sử riêng.

Nén đường đi còn làm thay đổi các con trỏ cha trong thao tác **FIND**. Điều này hoàn toàn hợp lệ với DSU thông thường, nhưng không phù hợp nếu ứng dụng cần duy trì một cây lịch sử bất biến hoặc hoàn tác thao tác. Khi cần rollback, thường dùng DSU không nén đường đi kết hợp hợp theo kích thước và một ngăn xếp ghi lại thay đổi.

## 17. DSU có rollback: đánh đổi giữa nén và hoàn tác

Trong một số bài toán xử lý truy vấn ngoại tuyến, ta cần hoàn tác các phép hợp sau khi rời một nhánh tìm kiếm. Nén đường đi sửa nhiều con trỏ cha trong một lần **FIND**, khiến việc ghi lại và hoàn tác mọi thay đổi phức tạp hơn.

Một biến thể rollback thường:

- Dùng hợp theo kích thước để giới hạn chiều cao \(O(\log n)\).
- Không dùng path compression.
- Trước mỗi thay đổi, ghi lại các giá trị cũ vào một ngăn xếp.
- Khi rollback, khôi phục các giá trị theo thứ tự ngược.

Với hợp theo kích thước mà không nén đường đi, mỗi thao tác **FIND** có cận \(O(\log n)\). Một lần hợp chỉ thay đổi số hằng trạng thái, nên có thể ghi lại các thay đổi trong \(O(1)\) bản ghi. Đổi lại, ta không đạt cận Ackermann ngược của DSU có nén đường đi.

Đây là ví dụ cho thấy tối ưu thời gian của một cấu trúc dữ liệu phải xét toàn bộ yêu cầu: nếu cần hoàn tác, kỹ thuật làm phẳng cây có thể không còn phù hợp.

## 18. Bộ nhớ của DSU

Với \(n\) phần tử, DSU chuẩn lưu:

- Mảng **parent**: \(O(n)\).
- Mảng **rank** hoặc **size**: \(O(n)\).
- Một số biến phụ và bộ đếm: \(O(1)\).

Tổng bộ nhớ:

\[
S(n)=O(n).
\]

Mỗi phần tử có đúng một nút trong rừng cây. Không cần lưu danh sách thành viên của từng tập để thực hiện **FIND** hoặc **UNION**.

Nếu dùng **FIND** đệ quy, ngăn xếp lời gọi có độ sâu tối đa \(O(\log n)\) khi kết hợp hợp theo rank hoặc kích thước. Phiên bản lặp tránh stack đệ quy, nhưng vẫn dùng \(O(n)\) bộ nhớ cho các mảng DSU.

## 19. Cận thời gian theo từng cấu hình

| Cấu hình | FIND xấu nhất cho một lần | Tổng chuỗi điển hình |
|---|---:|---:|
| Nối tùy ý, không nén | \(O(n)\) | Có thể \(O(mn)\) |
| Hợp theo kích thước/rank, không nén | \(O(\log n)\) | \(O(m\log n)\) |
| Hợp theo kích thước/rank và nén đường đi | \(O(\log n)\) là cận đơn giản cho một lần | \(O((n+m)\alpha(n))\) khấu hao |

Ở đây \(m\) là số thao tác **FIND** và **UNION**, chưa tính \(n\) lần **MAKE-SET**. Cận xấu nhất \(O(\log n)\) cho một lần trong cấu hình cuối là cận an toàn từ rank; định lý khấu hao cho tổng chuỗi chặt hơn.

## 20. Cách đọc một chuỗi thao tác khi phân tích

Khi đề bài cho một chuỗi DSU, hãy:

1. Đếm số phần tử được tạo.
2. Đếm số lần **FIND** được gọi trực tiếp và số lần phát sinh bên trong **UNION**.
3. Đếm số lần hợp thực sự thành công; **UNION** hai phần tử cùng tập không thay đổi cây.
4. Xác định có dùng hợp theo rank hay kích thước không.
5. Xác định **FIND** có nén đường đi không.
6. Chọn cận phù hợp: \(O(\log n)\) cho từng thao tác theo rank, hoặc \(O((n+m)\alpha(n))\) cho tổng chuỗi khi có cả hai kỹ thuật.
7. Cộng chi phí khởi tạo, sắp xếp hoặc xử lý dữ liệu bên ngoài DSU.
8. Báo cáo riêng bộ nhớ \(O(n)\).

Không nhân cận khấu hao \(O(\alpha(n))\) với một thao tác riêng lẻ rồi gọi đó là cận xấu nhất của thao tác. Cũng không bỏ các lần **FIND** ẩn bên trong **UNION**.

## 21. Đo thực nghiệm

Để quan sát tác động của hai kỹ thuật, có thể chạy cùng một chuỗi thao tác trên ba cài đặt:

1. Nối gốc tùy ý, không nén.
2. Hợp theo rank hoặc kích thước, không nén.
3. Hợp theo rank hoặc kích thước, có nén đường đi.

Nên ghi:

- Tổng số lần đọc **parent**.
- Số lần cập nhật **parent**.
- Chiều cao lớn nhất trước và sau các đợt **FIND**.
- Thời gian tổng của chuỗi.
- Số lần **UNION** không làm thay đổi cấu trúc vì hai phần tử đã cùng tập.

Thử các chuỗi hợp theo thứ tự tạo cây dài, các truy vấn lặp lại trên phần tử sâu và chuỗi ngẫu nhiên. Cùng số phần tử nhưng thứ tự thao tác khác nhau có thể tạo số lần nén và chi phí quan sát khác nhau.

Để phép đo có ý nghĩa, nên tách thời gian khởi tạo khỏi thời gian thao tác, chạy nhiều lần, và giữ cùng dữ liệu đầu vào giữa các phiên bản. Kết quả đo không thay thế định lý khấu hao: một bộ dữ liệu cụ thể không đại diện cho mọi chuỗi thao tác hợp lệ.

## 22. Quy trình chọn và cài DSU

Khi giải bài toán bằng DSU:

1. **Kiểm tra tính phù hợp:** bài toán có chỉ cần hợp nhất các nhóm và kiểm tra cùng nhóm hay cần tách/xóa?
2. **Xác định phần tử:** ánh xạ mỗi đối tượng về một chỉ số từ 1 đến \(n\).
3. **Khởi tạo:** đặt \(parent[x]=x\); đặt \(rank[x]=0\) hoặc \(size[x]=1\).
4. **Chọn quy tắc hợp:** dùng rank hoặc kích thước để nối cây nhỏ hơn dưới cây lớn hơn.
5. **Cài FIND:** nén đường đi nếu không cần rollback hoặc giữ lịch sử cây.
6. **Cài UNION:** luôn tìm gốc trước; nếu hai gốc bằng nhau thì không hợp lần nữa.
7. **Duy trì thông tin phụ:** số thành phần, kích thước tập hoặc dữ liệu gốc chỉ cập nhật tại gốc mới.
8. **Phân tích cả chuỗi:** tính số thao tác và dùng cận khấu hao khi có cả hai kỹ thuật.
9. **Kiểm tra đúng đắn:** bảo đảm mỗi phần tử có đúng một gốc và các phép hợp không làm mất phân hoạch.
10. **Kiểm tra trường hợp biên:** hợp một phần tử với chính nó, hợp hai phần tử đã cùng tập, phần tử chưa được tạo và chuỗi chỉ có MAKE-SET.

## 23. Những lỗi thường gặp

- **Chỉ dùng nén đường đi mà không có quy tắc hợp phù hợp:** không thể viện dẫn trực tiếp định lý chuẩn của cấu hình kết hợp rank/size và nén đường đi.
- **Nối gốc tùy ý:** cây có thể cao tuyến tính và **FIND** có thể tốn \(O(n)\).
- **Dùng rank như chiều cao thật:** rank không giảm sau nén, nên không còn bằng chiều cao hiện tại.
- **So sánh rank của phần tử bất kỳ:** quyết định hợp phải dùng rank của hai gốc do **FIND** trả về.
- **Cập nhật size ở nút không phải gốc:** chỉ kích thước tại gốc đại diện mới có ý nghĩa cho lần hợp tiếp theo.
- **Tăng rank khi hai rank khác nhau:** rank chỉ tăng khi hai gốc có rank bằng nhau và một gốc được nối dưới gốc kia.
- **Quên kiểm tra hai gốc đã bằng nhau:** hợp hai phần tử cùng tập không được nối gốc vào chính nó hoặc giảm sai bộ đếm thành phần.
- **Gọi \(O(\alpha(n))\) là cận xấu nhất cho từng thao tác:** đây là cận khấu hao của chuỗi, không phải cận riêng lẻ.
- **Nhầm khấu hao với kỳ vọng:** phân tích khấu hao không cần phân phối xác suất.
- **Dùng DSU chuẩn cho thao tác tách tập:** DSU không hỗ trợ trực tiếp xóa cạnh hoặc chia một tập thành các tập con.
- **Bỏ qua FIND bên trong UNION:** mỗi lần hợp thường thực hiện hai lần tìm đại diện.

## 24. Tự kiểm tra

**Câu 1.** DSU duy trì thông tin gì?

**Đáp án:** DSU duy trì một phân hoạch các phần tử thành các tập rời nhau, thường biểu diễn mỗi tập bằng một cây có gốc đại diện.

**Câu 2.** Hợp theo kích thước nối cây nào vào cây nào?

**Đáp án:** Nối gốc của cây nhỏ hơn làm con của gốc cây lớn hơn, rồi cộng kích thước tại gốc mới.

**Câu 3.** Vì sao hợp theo kích thước giới hạn chiều cao \(O(\log n)\)?

**Đáp án:** Mỗi lần độ sâu một phần tử tăng, kích thước tập chứa nó ít nhất tăng gấp đôi. Kích thước không vượt \(n\), nên độ sâu tăng tối đa \(\log_2 n\) lần.

**Câu 4.** Rank có phải chiều cao thật của cây sau nén đường đi không?

**Đáp án:** Không. Rank là cận trên lịch sử được dùng khi hợp; nén đường đi làm chiều cao thật giảm nhưng không giảm rank.

**Câu 5.** Nén đường đi thực hiện điều gì?

**Đáp án:** Khi tìm gốc, nó nối các nút trên đường tìm trực tiếp đến gốc, giữ nguyên đại diện nhưng làm các lần tìm sau ngắn hơn.

**Câu 6.** Cận \(O(\alpha(n))\) áp dụng cho đại lượng nào?

**Đáp án:** Đó là cận khấu hao trên mỗi thao tác trong một chuỗi khi kết hợp hợp theo rank/kích thước với nén đường đi; tổng thời gian có dạng \(O((n+m)\alpha(n))\).

**Câu 7.** Phân tích khấu hao khác phân tích kỳ vọng như thế nào?

**Đáp án:** Khấu hao chặn tổng chi phí cho chuỗi thao tác hợp lệ mà không cần xác suất; kỳ vọng lấy trung bình theo một phân phối xác suất.

**Câu 8.** Vì sao DSU chuẩn không thích hợp nếu cần xóa một cạnh bất kỳ và tách lại thành phần liên thông?

**Đáp án:** Các phép hợp đã làm mất thông tin cấu trúc cần để tách tập. DSU chuẩn hỗ trợ hợp nhất đơn điệu, không có phép chia tập tổng quát.

## Kết luận

DSU biểu diễn mỗi tập rời nhau bằng một cây có gốc đại diện. Hợp theo kích thước hoặc rank bảo đảm cây không quá sâu, với chiều cao \(O(\log n)\); nén đường đi làm phẳng các đường đã tìm và giúp những thao tác tiếp theo rẻ hơn. Khi kết hợp hai kỹ thuật, tổng chi phí của \(n\) lần khởi tạo và \(m\) thao tác **FIND/UNION** được chặn bởi \(O((n+m)\alpha(n))\), tức chi phí khấu hao gần như hằng số trên mỗi thao tác nhưng không phải \(O(1)\) chính xác. Phải phân biệt cận cho một thao tác với cận cho cả chuỗi, và phân tích khấu hao với kỳ vọng xác suất. DSU đặc biệt hữu ích cho Kruskal và thành phần liên thông, nhưng không hỗ trợ tách tập hoặc xóa cạnh tùy ý; khi cần rollback, thường phải đánh đổi nén đường đi để giữ lịch sử thay đổi đơn giản.
