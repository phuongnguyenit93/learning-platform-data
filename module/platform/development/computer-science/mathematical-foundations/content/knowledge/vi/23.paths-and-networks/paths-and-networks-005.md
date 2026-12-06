# Đồ thị có hướng không chu trình và thứ tự tô-pô

Trong nhiều hệ thống, một công việc chỉ được thực hiện sau khi các công việc phụ thuộc vào nó đã hoàn tất. Ví dụ, một tác vụ xây dựng phần mềm phải chờ các thư viện cần thiết, một môn học có thể yêu cầu hoàn thành môn tiên quyết, hoặc một bước xử lý dữ liệu phải chờ dữ liệu đầu vào. Những ràng buộc trước–sau như vậy có thể được mô hình hóa bằng **đồ thị có hướng không chu trình**.

Một thứ tự tô-pô của đồ thị là cách sắp xếp các đỉnh sao cho mọi cung đều đi từ đỉnh đứng trước đến đỉnh đứng sau. Nó biến các quan hệ phụ thuộc thành một lịch thực hiện hợp lệ. Nếu đồ thị có chu trình có hướng, không tồn tại thứ tự nào thỏa mãn tất cả các ràng buộc.

## 1. Đồ thị có hướng và chu trình

Một đồ thị có hướng được ký hiệu \(G=(V,E)\), trong đó:

- \(V\) là tập đỉnh, mỗi đỉnh biểu diễn một đối tượng hoặc một công việc.
- \(E\subseteq V\times V\) là tập cung có hướng. Cung \((u,v)\), viết \(u\to v\), biểu thị quan hệ từ \(u\) đến \(v\).

Một **đường đi có hướng** là dãy đỉnh mà mỗi cặp đỉnh liên tiếp được nối bởi một cung theo đúng chiều. Một **chu trình có hướng** là đường đi có hướng bắt đầu và kết thúc tại cùng một đỉnh, với ít nhất một cung.

Ví dụ, các cung:

\[
A\to B,\quad B\to C,\quad C\to A
\]

tạo thành một chu trình có hướng. Nếu quan hệ cung biểu thị “phải làm trước”, ba điều kiện này yêu cầu A trước B, B trước C và C trước A. Không có thứ tự tuyến tính nào đáp ứng được cả ba.

Một đồ thị có hướng không chứa chu trình có hướng được gọi là **DAG** (*Directed Acyclic Graph*). DAG có thể có nhiều đỉnh và nhiều nhánh, nhưng không có cách nào đi theo chiều các cung rồi quay trở lại đỉnh đã xuất phát.

Lưu ý rằng DAG vẫn có thể chứa nhiều đường đi khác nhau giữa hai đỉnh. Điều bị cấm là chu trình có hướng, không phải mọi dạng lặp đường đi hay mọi kết nối.

## 2. Thứ tự tô-pô là gì?

Cho DAG \(G=(V,E)\) có \(n\) đỉnh. Một **thứ tự tô-pô** (*topological ordering*) là một dãy:

\[
v_1,v_2,\ldots,v_n
\]

chứa mỗi đỉnh đúng một lần và thỏa mãn:

\[
\boxed{
(u,v)\in E
\Longrightarrow
\operatorname{pos}(u)<\operatorname{pos}(v)
}
\]

Trong đó \(\operatorname{pos}(v)\) là vị trí của đỉnh \(v\) trong dãy. Nói cách khác, nếu có cung \(u\to v\), thì \(u\) phải xuất hiện trước \(v\).

### Ví dụ

Xét đồ thị có các đỉnh \(A,B,C,D,E\) và các cung:

\[
A\to C,\quad B\to C,\quad B\to D,\quad
C\to E,\quad D\to E.
\]

Có thể biểu diễn cấu trúc phụ thuộc như sau:

~~~text
  A       B
   \     / \
    v   v   v
      C     D
       \   /
         v
         E
~~~

Một thứ tự tô-pô hợp lệ là:

\[
A,B,C,D,E.
\]

Một thứ tự khác cũng hợp lệ:

\[
B,A,D,C,E.
\]

Cả hai đều đặt A và B trước C, B trước D, đồng thời đặt C và D trước E. Việc đổi vị trí của hai công việc độc lập không vi phạm ràng buộc.

Thứ tự tô-pô không nhất thiết duy nhất. Một DAG có thể có một thứ tự duy nhất hoặc nhiều thứ tự khác nhau, tùy cấu trúc các quan hệ phụ thuộc.

## 3. Mối liên hệ với quan hệ thứ tự bộ phận

Trong một DAG, ta có thể định nghĩa quan hệ \(u\prec v\) nếu tồn tại đường đi có hướng từ \(u\) đến \(v\). Quan hệ này có tính:

- **Phi phản xạ:** không có đường đi có hướng độ dài dương từ một đỉnh về chính nó, vì điều đó tạo thành chu trình.
- **Bắc cầu:** nếu có đường đi từ \(u\) đến \(v\), và từ \(v\) đến \(w\), thì ghép hai đường đi tạo thành đường đi từ \(u\) đến \(w\).

Do đó, quan hệ đạt tới của DAG là một **thứ tự bộ phận nghiêm ngặt**. Hai đỉnh có thể không so sánh được nếu không có đường đi theo chiều nào giữa chúng. Ví dụ, hai công việc độc lập có thể được thực hiện theo hai thứ tự khác nhau.

Một thứ tự tô-pô sắp xếp tất cả các đỉnh thành một dãy tuyến tính mà vẫn giữ nguyên mọi quan hệ trước–sau. Trong ngôn ngữ của lý thuyết thứ tự, nó là một **mở rộng tuyến tính** (*linear extension*) của thứ tự bộ phận.

Thứ tự tô-pô chỉ bắt buộc bảo toàn các quan hệ do đường đi tạo ra. Nếu có đường đi \(A\to B\to C\), thì A phải trước C ngay cả khi không có cung trực tiếp \(A\to C\).

## 4. Tại sao mọi DAG đều có thứ tự tô-pô?

Một tính chất quan trọng là:

\[
\boxed{
G\text{ có thứ tự tô-pô}
\iff
G\text{ không có chu trình có hướng}
}
\]

Ta chứng minh hai chiều.

### Nếu có thứ tự tô-pô thì không có chu trình

Giả sử tồn tại một thứ tự tô-pô. Với mọi cung \(u\to v\), vị trí của \(u\) nhỏ hơn vị trí của \(v\).

Nếu có chu trình:

\[
v_1\to v_2\to\cdots\to v_k\to v_1,
\]

thì thứ tự tô-pô phải thỏa mãn:

\[
\operatorname{pos}(v_1)
<
\operatorname{pos}(v_2)
<\cdots<
\operatorname{pos}(v_k)
<
\operatorname{pos}(v_1).
\]

Điều này đòi hỏi một số nguyên nhỏ hơn chính nó, mâu thuẫn. Vì vậy đồ thị không thể có chu trình.

### Nếu không có chu trình thì có thứ tự tô-pô

Trước hết, ta chứng minh một DAG hữu hạn khác rỗng luôn có ít nhất một đỉnh có bậc vào bằng 0, gọi là **đỉnh nguồn**.

Giả sử ngược lại mọi đỉnh đều có ít nhất một cung đi vào. Bắt đầu từ một đỉnh bất kỳ, liên tục chọn một đỉnh đứng ngay trước nó theo chiều cung. Vì đồ thị hữu hạn, quá trình này cuối cùng phải gặp lại một đỉnh đã xuất hiện. Đoạn lặp tạo thành chu trình có hướng, trái với giả thiết DAG.

Vậy luôn tồn tại một đỉnh nguồn. Đặt đỉnh đó ở đầu thứ tự, xóa nó cùng các cung đi ra, rồi xét đồ thị còn lại. Đồ thị còn lại vẫn không có chu trình, nên nếu chưa rỗng, nó cũng có một đỉnh nguồn. Lặp lại cho đến khi hết đỉnh sẽ tạo ra một thứ tự tô-pô.

Lập luận này vừa chứng minh sự tồn tại, vừa là cơ sở của thuật toán Kahn.

## 5. Thuật toán Kahn: loại dần các đỉnh nguồn

Thuật toán Kahn xây dựng thứ tự tô-pô bằng cách liên tục chọn một đỉnh có bậc vào bằng 0.

**Bậc vào** của đỉnh \(v\), ký hiệu \(\deg^-(v)\), là số cung đi vào \(v\). Khi loại bỏ một đỉnh nguồn, ta cũng loại bỏ các cung đi ra từ nó. Vì vậy bậc vào của các đỉnh kề sau có thể giảm.

### Các bước thực hiện

1. Tính bậc vào ban đầu của mọi đỉnh.
2. Đưa tất cả đỉnh có bậc vào bằng 0 vào một hàng đợi.
3. Lấy một đỉnh \(u\) khỏi hàng đợi và thêm \(u\) vào kết quả.
4. Với mỗi cung \(u\to v\), giảm bậc vào còn lại của \(v\) đi 1. Nếu bậc vào của \(v\) trở thành 0, đưa \(v\) vào hàng đợi.
5. Tiếp tục cho đến khi hàng đợi rỗng.
6. Nếu kết quả chứa đủ \(n\) đỉnh, đó là thứ tự tô-pô. Nếu còn đỉnh chưa được lấy, đồ thị có chu trình có hướng.

### Mã Python

~~~python
from collections import deque


def topological_sort(vertices, edges):
    adjacency = {vertex: [] for vertex in vertices}
    indegree = {vertex: 0 for vertex in vertices}

    for source, target in edges:
        adjacency[source].append(target)
        indegree[target] += 1

    queue = deque(
        vertex for vertex in vertices if indegree[vertex] == 0
    )
    order = []

    while queue:
        vertex = queue.popleft()
        order.append(vertex)

        for neighbor in adjacency[vertex]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)

    if len(order) != len(vertices):
        return None  # The graph contains a directed cycle.

    return order


vertices = ["A", "B", "C", "D", "E"]
edges = [
    ("A", "C"),
    ("B", "C"),
    ("B", "D"),
    ("C", "E"),
    ("D", "E"),
]

print(topological_sort(vertices, edges))
~~~

Kết quả có thể là ['A', 'B', 'C', 'D', 'E'] hoặc một thứ tự tô-pô hợp lệ khác, tùy thứ tự đỉnh được đưa vào hàng đợi.

### Vì sao thuật toán đúng?

Khi một đỉnh \(u\) được lấy khỏi hàng đợi, bậc vào còn lại của nó bằng 0. Điều đó có nghĩa mọi đỉnh có cung đi vào \(u\) đã được xử lý trước đó. Do đó, đặt \(u\) tiếp theo trong kết quả không vi phạm bất kỳ cung nào đi vào \(u\).

Mỗi cung đi ra \(u\) hướng đến một đỉnh chưa được xử lý, vì cung đó vẫn đang đóng góp vào bậc vào còn lại của đỉnh đích. Khi loại cung này, ta giảm bậc vào của đỉnh đích. Một đỉnh chỉ được đưa vào hàng đợi khi mọi tiền nhiệm của nó đã được xử lý. Vì vậy mọi cung luôn đi từ vị trí trước đến vị trí sau.

Nếu hàng đợi rỗng khi vẫn còn đỉnh chưa xử lý, mỗi đỉnh còn lại có bậc vào còn lại ít nhất bằng 1. Theo lập luận hữu hạn ở phần chứng minh tồn tại, phần đồ thị còn lại chứa chu trình. Vì thế điều kiện *len(order) != len(vertices)* phát hiện được chu trình.

### Độ phức tạp

Với danh sách kề:

- Tính bậc vào cần \(O(V+E)\) thời gian.
- Mỗi đỉnh được đưa vào và lấy ra khỏi hàng đợi nhiều nhất một lần.
- Mỗi cung được duyệt và cập nhật đúng một lần.

Tổng thời gian là:

\[
\boxed{O(V+E)}
\]

Không gian lưu danh sách kề, bậc vào, hàng đợi và kết quả là \(O(V+E)\).

## 6. Thuật toán DFS: sắp xếp theo thời điểm kết thúc

Một cách khác để tạo thứ tự tô-pô là dùng tìm kiếm theo chiều sâu (DFS). Khi DFS kết thúc xử lý một đỉnh, ta thêm đỉnh đó vào danh sách. Sau khi duyệt toàn bộ đồ thị, đảo ngược danh sách thời điểm kết thúc để nhận thứ tự tô-pô.

Trong DFS, có thể phân biệt ba trạng thái:

- **Chưa thăm:** đỉnh chưa được phát hiện.
- **Đang thăm:** đỉnh đang nằm trên ngăn xếp đệ quy.
- **Đã hoàn tất:** đã duyệt xong mọi đỉnh kề theo chiều cung.

Nếu khi duyệt gặp một cung từ đỉnh hiện tại đến một đỉnh đang thăm, cung đó là cung ngược về tổ tiên trong ngăn xếp DFS. Nó chứng tỏ có chu trình có hướng.

### Mã Python

~~~python
def topological_sort_dfs(vertices, edges):
    adjacency = {vertex: [] for vertex in vertices}
    for source, target in edges:
        adjacency[source].append(target)

    # 0 = unvisited, 1 = visiting, 2 = finished
    state = {vertex: 0 for vertex in vertices}
    finished = []

    def dfs(vertex):
        state[vertex] = 1

        for neighbor in adjacency[vertex]:
            if state[neighbor] == 1:
                return False
            if state[neighbor] == 0 and not dfs(neighbor):
                return False

        state[vertex] = 2
        finished.append(vertex)
        return True

    for vertex in vertices:
        if state[vertex] == 0 and not dfs(vertex):
            return None

    finished.reverse()
    return finished
~~~

Nếu đồ thị không có chu trình, thứ tự kết thúc đảo ngược là thứ tự tô-pô. Nếu phát hiện cung đến một đỉnh đang thăm, hàm trả về None để báo đồ thị có chu trình.

### Vì sao đảo ngược thời điểm kết thúc cho kết quả đúng?

Xét một cung \(u\to v\) trong DAG:

- Nếu DFS chưa thăm \(v\) khi duyệt cung này, DFS sẽ đi từ \(u\) sang \(v\). Đỉnh \(v\) hoàn tất trước \(u\), nên \(v\) xuất hiện trước \(u\) trong danh sách hoàn tất.
- Nếu \(v\) đã hoàn tất, nó vốn đã đứng trước \(u\) trong danh sách hoàn tất.
- Trường hợp \(v\) đang thăm sẽ tạo chu trình, không thể xảy ra trong DAG.

Vì vậy với mọi cung \(u\to v\), \(v\) hoàn tất trước \(u\). Đảo ngược danh sách hoàn tất sẽ đặt \(u\) trước \(v\), đúng yêu cầu của thứ tự tô-pô.

Thuật toán DFS cũng có thời gian \(O(V+E)\) và không gian \(O(V+E)\) khi lưu danh sách kề cùng trạng thái và ngăn xếp. Với đồ thị có thể rất sâu, nên dùng DFS lặp hoặc chú ý giới hạn đệ quy của môi trường.

## 7. Một DAG có thể có bao nhiêu thứ tự tô-pô?

Thứ tự tô-pô không nhất thiết duy nhất. Nếu ở một bước của thuật toán Kahn có nhiều hơn một đỉnh nguồn, ta có thể chọn bất kỳ đỉnh nào trong số đó. Những lựa chọn khác nhau có thể dẫn đến các thứ tự hợp lệ khác nhau.

Ví dụ, với hai đỉnh A và B không có cung nối giữa chúng, cả:

\[
A,B
\qquad\text{và}\qquad
B,A
\]

đều là thứ tự tô-pô.

Ngược lại, một DAG có thứ tự tô-pô duy nhất khi và chỉ khi trong quá trình Kahn, ở mọi bước trước khi kết thúc chỉ có đúng một đỉnh có bậc vào còn lại bằng 0. Nếu tại một bước có hai đỉnh nguồn, ta có thể chọn một trong hai trước, tạo ra ít nhất hai thứ tự hợp lệ.

Một cách kiểm tra tương đương sau khi đã có thứ tự tô-pô \(v_1,\ldots,v_n\) là xem có cung \(v_i\to v_{i+1}\) cho mọi \(i=1,\ldots,n-1\) hay không. Nếu có đầy đủ các cung liên tiếp này, thứ tự là duy nhất. Nếu thiếu một cung liên tiếp, hai đỉnh tương ứng có thể đổi chỗ mà vẫn giữ các ràng buộc, nên thứ tự không duy nhất.

Nếu cần chọn thứ tự có tính ổn định, chẳng hạn ưu tiên tên tác vụ theo thứ tự từ điển, có thể dùng hàng đợi ưu tiên thay cho hàng đợi thông thường. Khi đó mỗi thao tác lấy đỉnh có chi phí \(O(\log V)\), và tổng thời gian là \(O((V+E)\log V)\). Quy tắc ưu tiên tạo ra một thứ tự xác định trong số nhiều thứ tự tô-pô có thể có.

## 8. Tìm đường đi dài nhất trên DAG

Trên đồ thị tổng quát, bài toán tìm đường đi đơn dài nhất rất khó. Với DAG, ta có thể giải bằng quy hoạch động theo thứ tự tô-pô vì mọi tiền nhiệm của một đỉnh đều được xử lý trước đỉnh đó.

Giả sử mỗi cung \(u\to v\) có trọng số \(w(u,v)\). Gọi \(d(v)\) là trọng số lớn nhất của đường đi từ một đỉnh nguồn đến \(v\). Khởi tạo \(d(v)=-\infty\) cho mọi đỉnh, sau đó đặt:

\[
d(v)=0\quad\text{cho mọi đỉnh nguồn}.
\]

Theo thứ tự tô-pô, với mỗi cung \(u\to v\), cập nhật:

\[
\boxed{
d(v)=\max\left(d(v),d(u)+w(u,v)\right)
}.
\]

Nếu cần lưu đường đi, lưu thêm đỉnh tiền nhiệm mỗi khi giá trị \(d(v)\) được cải thiện. Khi duyệt xong, giá trị lớn nhất trong các \(d(v)\) là trọng số đường đi dài nhất bắt đầu từ một nguồn. Với thời gian xử lý mỗi tác vụ, mô hình này được dùng để tìm đường găng (*critical path*) trong một dự án có các công việc phụ thuộc.

Nếu đồ thị không có trọng số, có thể gán trọng số 1 cho mỗi cung để tìm đường đi có nhiều cạnh nhất. Với các tác vụ có thời lượng gắn với đỉnh thay vì cung, ta có thể đặt thời lượng của tác vụ vào công thức cập nhật tương ứng.

Do mỗi đỉnh và mỗi cung chỉ cần xử lý một số lần hằng định theo thứ tự tô-pô, thuật toán quy hoạch động này chạy trong \(O(V+E)\) thời gian sau khi đã có thứ tự tô-pô.

## 9. Ứng dụng của DAG và thứ tự tô-pô

### Lập lịch công việc

Mỗi đỉnh là một công việc; cung \(u\to v\) có nghĩa là phải hoàn thành \(u\) trước khi bắt đầu \(v\). Thứ tự tô-pô tạo ra một thứ tự thực hiện hợp lệ. Các công việc không có quan hệ phụ thuộc trực tiếp hoặc gián tiếp có thể được cân nhắc thực hiện song song nếu tài nguyên cho phép.

### Xây dựng phần mềm

Một gói phần mềm phụ thuộc vào các thư viện khác. Nếu thư viện A phải được xây dựng trước gói B, ta thêm cung \(A\to B\). Trình xây dựng có thể dùng thứ tự tô-pô để quyết định thứ tự biên dịch hoặc đóng gói. Nếu xuất hiện chu trình phụ thuộc, hệ thống cần xử lý vòng phụ thuộc trước khi có thể xây dựng theo quy trình này.

### Tiên quyết môn học

Mỗi môn học là một đỉnh. Cung \(X\to Y\) biểu thị phải hoàn thành môn X trước môn Y. Thứ tự tô-pô đưa ra một lộ trình học hợp lệ. Nếu có chu trình, các điều kiện tiên quyết tự mâu thuẫn.

### Xử lý dữ liệu

Các bước trong một pipeline có thể phụ thuộc vào đầu ra của những bước trước. DAG biểu diễn luồng dữ liệu; thứ tự tô-pô xác định trình tự kích hoạt các bước khi đầu vào cần thiết đã sẵn sàng.

## 10. Lỗi thường gặp và cách kiểm tra

- **Đảo chiều cung:** nếu \(u\to v\) nghĩa là u phải trước v, thứ tự phải đặt u trước v. Diễn giải ngược sẽ tạo lịch sai.
- **Cho rằng mọi DAG chỉ có một thứ tự:** nhiều DAG có nhiều thứ tự tô-pô do các đỉnh độc lập có thể hoán đổi.
- **Coi có thứ tự tô-pô là đủ để chứng minh không có chu trình mà không kiểm tra mọi cung:** cần xác minh mọi cung đều đi từ vị trí nhỏ đến vị trí lớn.
- **Quên cập nhật bậc vào:** trong thuật toán Kahn, mỗi cung bị loại phải làm giảm bậc vào của đỉnh đích đúng một lần.
- **Chỉ xử lý một thành phần liên thông:** đồ thị có thể có nhiều thành phần. Kahn phải đưa tất cả đỉnh nguồn ban đầu vào hàng đợi; DFS phải khởi chạy từ mọi đỉnh chưa thăm.
- **Không phát hiện phần đồ thị còn lại:** nếu Kahn kết thúc mà số đỉnh được lấy ra nhỏ hơn tổng số đỉnh, đồ thị chứa chu trình.
- **Nhầm walk với thứ tự tô-pô:** thứ tự tô-pô là một hoán vị của tất cả đỉnh và bảo toàn hướng mọi cung, không phải một đường đi qua các đỉnh.

Khi kiểm tra kết quả, có thể lập bảng vị trí của từng đỉnh và duyệt từng cung \(u\to v\). Kết quả hợp lệ khi:

\[
\operatorname{pos}(u)<\operatorname{pos}(v)
\quad\text{với mọi }(u,v)\in E.
\]

Phép kiểm tra này tốn \(O(V+E)\) nếu đã có ánh xạ từ đỉnh sang vị trí.

## 11. Bài tập tự kiểm tra

**Bài 1.** Đồ thị có các cung \(A\to C\), \(B\to C\), \(C\to D\). Hãy nêu một thứ tự tô-pô.

**Đáp án:** Có thể chọn \(A,B,C,D\). Thứ tự \(B,A,C,D\) cũng hợp lệ.

**Bài 2.** Đồ thị có các cung \(A\to B\), \(B\to C\), \(C\to A\). Đồ thị có thứ tự tô-pô không? Giải thích.

**Đáp án:** Không. Ba cung tạo chu trình A → B → C → A; thứ tự sẽ phải đặt A trước B, B trước C và C trước A, điều không thể xảy ra.

**Bài 3.** Trong thuật toán Kahn, nếu hàng đợi rỗng nhưng còn 2 đỉnh chưa được xử lý thì có thể kết luận điều gì?

**Đáp án:** Đồ thị có chu trình có hướng. Các đỉnh còn lại không thể được loại bỏ bằng quy tắc chọn đỉnh có bậc vào còn lại bằng 0.

**Bài 4.** Một đồ thị có 6 đỉnh và 7 cung, được lưu bằng danh sách kề. Độ phức tạp thời gian của thuật toán Kahn là bao nhiêu?

**Đáp án:** \(O(V+E)=O(6+7)\), tổng quát là tuyến tính theo số đỉnh cộng số cung.

**Bài 5.** Nếu trong một bước của thuật toán Kahn có ba đỉnh nguồn, điều đó cho biết gì về tính duy nhất của thứ tự tô-pô?

**Đáp án:** Thứ tự tô-pô không duy nhất. Có thể chọn các đỉnh nguồn theo những thứ tự khác nhau mà vẫn thỏa mãn mọi cung.

**Bài 6.** Một dự án có các công việc A, B, C, D với các phụ thuộc \(A\to C\), \(B\to C\), \(C\to D\). Nếu thời lượng mỗi công việc lần lượt là 2, 3, 4 và 1 ngày, đường phụ thuộc dài nhất có tổng thời lượng bao nhiêu?

**Đáp án:** Có hai chuỗi chính A → C → D với tổng \(2+4+1=7\) ngày và B → C → D với tổng \(3+4+1=8\) ngày. Đường găng là B → C → D, dài 8 ngày.

Khi mô hình hóa quan hệ trước–sau, hãy xác định rõ chiều của từng cung, kiểm tra chu trình và tạo thứ tự tô-pô. Cách làm này cho phép lập lịch hợp lệ, phát hiện phụ thuộc mâu thuẫn và làm nền tảng cho các thuật toán quy hoạch động trên DAG.
