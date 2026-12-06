# Tính liên thông và các thành phần liên thông

Trong lý thuyết đồ thị, tính liên thông mô tả khả năng đi từ một đỉnh đến một đỉnh khác bằng các cạnh. Một đồ thị vô hướng liên thông nếu mọi cặp đỉnh đều nối được với nhau bằng một đường đi. Nếu đồ thị không liên thông, tập đỉnh được chia thành các **thành phần liên thông**: những nhóm đỉnh nối được với nhau bên trong nhóm và không thể mở rộng nhóm mà vẫn giữ tính chất đó.

Khái niệm này xuất hiện trong nhiều mô hình khoa học máy tính: các máy chủ có thể liên lạc với nhau, các trang web nằm trong cùng một vùng kết nối, các ô ảnh thuộc cùng một vùng, hoặc các đỉnh của mạng phụ thuộc có thể tiếp cận nhau. Bài học thuộc module `COMPUTER_SCIENCE_MATHEMATICAL_FOUNDATIONS`, nơi lý thuyết đồ thị được dùng để mô hình hóa cấu trúc rời rạc và lập luận về thuật toán. Ta sẽ định nghĩa liên thông, chứng minh các thành phần tạo thành một phân hoạch, rồi tìm chúng bằng BFS, DFS và cấu trúc Disjoint Set Union.

## 1. Đồ thị vô hướng và đường đi

Một đồ thị vô hướng là cặp:

\[
G=(V,E),
\]

trong đó `V` là tập đỉnh và `E` là tập cạnh. Mỗi cạnh nối hai đỉnh và không có hướng, nên cạnh `{u,v}` cũng chính là cạnh `{v,u}`.

Một **đường đi** từ `u` đến `v` là một dãy đỉnh bắt đầu tại `u`, kết thúc tại `v`, sao cho hai đỉnh liên tiếp trong dãy được nối bởi một cạnh. Nếu tồn tại đường đi từ `u` đến `v`, ta nói `u` và `v` liên thông với nhau.

Một đường đi có thể có độ dài 0: mỗi đỉnh có đường đi từ chính nó đến nó. Đường đi không lặp đỉnh thường được gọi là đường đi đơn. Nếu một dãy đi qua cạnh hoặc đỉnh lặp lại, ta có thể loại bỏ các đoạn vòng lặp để thu được một đường đi đơn giữa hai đầu mút khi hai đầu mút nối được với nhau.

Ví dụ, với các cạnh:

\[
E=\{\{A,B\},\{B,C\},\{C,D\}\},
\]

ta có đường đi `A → B → C → D`, nên `A` và `D` liên thông. Không cần có cạnh trực tiếp `{A,D}`; chỉ cần tồn tại một chuỗi cạnh nối hai đỉnh.

## 2. Định nghĩa đồ thị liên thông

Đồ thị vô hướng `G=(V,E)` được gọi là **liên thông** nếu với mọi cặp đỉnh `u,v∈V`, tồn tại một đường đi từ `u` đến `v`.

Nếu có ít nhất một cặp đỉnh không nối được với nhau, đồ thị là **không liên thông**.

Ví dụ:

- Đồ thị có các đỉnh `A,B,C` và cạnh `AB,BC` là liên thông: có thể đi từ mọi đỉnh đến mọi đỉnh khác.
- Nếu thêm đỉnh `D` nhưng không có cạnh nối `D` với các đỉnh còn lại, đồ thị không liên thông.
- Một đỉnh cô lập, tức đỉnh không kề với cạnh nào, vẫn tạo thành một thành phần liên thông riêng.

Theo quy ước thông dụng, đồ thị chỉ có một đỉnh là liên thông vì đỉnh đó có đường đi độ dài 0 đến chính nó. Đồ thị rỗng không có đỉnh thường được xử lý riêng: điều kiện “mọi cặp đỉnh” đúng một cách hiển nhiên theo logic, nhưng trong nhiều tài liệu và API, người ta không gọi đồ thị rỗng là liên thông. Khi làm bài toán hoặc viết chương trình, cần nêu quy ước cho trường hợp `|V|=0`.

## 3. Quan hệ liên thông là một quan hệ tương đương

Trên tập đỉnh `V` của một đồ thị vô hướng, định nghĩa quan hệ:

\[
u\sim v\quad\Longleftrightarrow\quad
\text{có đường đi từ }u\text{ đến }v.
\]

Quan hệ này có ba tính chất.

**Phản xạ:** Với mọi đỉnh `u`, đường đi độ dài 0 nối `u` với chính nó. Do đó `u~u`.

**Đối xứng:** Nếu có đường đi từ `u` đến `v`, vì đồ thị vô hướng nên ta có thể đi ngược các cạnh trên đường đó để đi từ `v` đến `u`. Do đó `u~v` kéo theo `v~u`.

**Bắc cầu:** Nếu có đường đi từ `u` đến `v` và một đường đi từ `v` đến `w`, ghép hai đường đi tại `v` ta được một hành trình từ `u` đến `w`. Sau khi bỏ các vòng lặp nếu cần, ta có đường đi từ `u` đến `w`. Do đó `u~v` và `v~w` kéo theo `u~w`.

Vì quan hệ liên thông phản xạ, đối xứng và bắc cầu, nó là một **quan hệ tương đương**. Các lớp tương đương của quan hệ này chính là các thành phần liên thông.

Kết quả này giải thích vì sao các thành phần liên thông không chồng lấn và bao phủ toàn bộ tập đỉnh.

## 4. Thành phần liên thông

Một **thành phần liên thông** của đồ thị vô hướng là một tập đỉnh cực đại sao cho mọi cặp đỉnh trong tập đều liên thông với nhau. “Cực đại” có nghĩa là không thể thêm một đỉnh nào bên ngoài vào mà vẫn giữ tính liên thông của tập.

Tương đương, thành phần liên thông là một lớp tương đương của quan hệ `~` ở phần trước.

Ví dụ, xét:

\[
V=\{A,B,C,D,E,F,G\}
\]

và:

\[
E=\{\{A,B\},\{B,C\},\{D,E\},\{E,F\}\}.
\]

Các thành phần liên thông là:

\[
C_1=\{A,B,C\},\qquad
C_2=\{D,E,F\},\qquad
C_3=\{G\}.
\]

Đỉnh `G` đứng riêng nhưng vẫn là một thành phần. Không có đường đi từ một đỉnh thuộc `C₁` đến một đỉnh thuộc `C₂` hoặc `C₃`.

```text
A --- B --- C       D --- E --- F       G
      C1                  C2             C3
```

## 5. Các thành phần tạo thành một phân hoạch

Một phân hoạch của tập `V` là một họ các tập con khác rỗng, đôi một rời nhau và hợp của chúng bằng `V`.

Các thành phần liên thông `C₁,...,C_c` thỏa:

1. **Không rỗng:** mỗi thành phần chứa ít nhất một đỉnh.
2. **Đôi một rời nhau:** nếu hai thành phần có chung một đỉnh, tính bắc cầu của quan hệ liên thông khiến mọi đỉnh của chúng liên thông với nhau; do tính cực đại, chúng phải là cùng một thành phần.
3. **Bao phủ:** mỗi đỉnh liên thông với chính nó, nên thuộc lớp tương đương và do đó thuộc một thành phần.

Vì vậy:

\[
\boxed{V=C_1\mathbin{\dot\cup}C_2\mathbin{\dot\cup}\cdots\mathbin{\dot\cup}C_c.}
\]

Ký hiệu `\dot\cup` nhấn mạnh hợp rời nhau. Mỗi đỉnh thuộc đúng một thành phần liên thông.

Nếu đồ thị có `n>0` đỉnh và `c` thành phần, thì:

\[
1\le c\le n.
\]

- `c=1` khi và chỉ khi đồ thị liên thông.
- `c=n` khi và chỉ khi không có cạnh nối hai đỉnh khác nhau (đồ thị không có cạnh trong mô hình đồ thị đơn vô hướng).

Với đồ thị rỗng, ta có thể quy ước `c=0` thành phần.

## 6. Đếm thành phần bằng tìm kiếm theo chiều rộng (BFS)

BFS (*Breadth-First Search*) bắt đầu từ một đỉnh, lần lượt thăm các đỉnh kề chưa được thăm theo từng lớp khoảng cách. Trong đồ thị vô hướng, BFS từ `s` thăm chính xác mọi đỉnh liên thông với `s`.

Để tìm tất cả thành phần:

1. Đánh dấu mọi đỉnh là chưa thăm.
2. Duyệt các đỉnh theo thứ tự bất kỳ.
3. Nếu gặp một đỉnh chưa thăm, tăng số thành phần lên 1 và chạy BFS từ đỉnh đó.
4. Đánh dấu các đỉnh được BFS thăm; chúng thuộc cùng một thành phần.
5. Tiếp tục cho đến khi mọi đỉnh đã được thăm.

Mã giả:

```text
countComponents(G):
    visited[v] = false for every vertex v
    count = 0

    for each vertex s in V:
        if not visited[s]:
            count = count + 1
            BFS(s, visited)

    return count
```

Mỗi lần BFS được khởi chạy từ một đỉnh chưa thăm, nó khám phá toàn bộ thành phần chứa đỉnh đó. Không có đỉnh thuộc thành phần ấy bị bỏ lại cho lần khởi chạy sau.

### Cài đặt Java

Đoạn mã sau nhận danh sách kề của đồ thị vô hướng. Các đỉnh được đánh số từ `0` đến `n-1`; danh sách kề phải thể hiện cạnh vô hướng ở cả hai đầu.

```java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.List;
import java.util.Queue;

static List<List<Integer>> connectedComponents(
        List<List<Integer>> graph) {
    int n = graph.size();
    boolean[] visited = new boolean[n];
    List<List<Integer>> components = new ArrayList<>();

    for (int start = 0; start < n; start++) {
        if (visited[start]) {
            continue;
        }

        List<Integer> component = new ArrayList<>();
        Queue<Integer> queue = new ArrayDeque<>();
        visited[start] = true;
        queue.add(start);

        while (!queue.isEmpty()) {
            int u = queue.remove();
            component.add(u);

            for (int v : graph.get(u)) {
                if (!visited[v]) {
                    visited[v] = true;
                    queue.add(v);
                }
            }
        }

        components.add(component);
    }

    return components;
}
```

Hàm trả về danh sách các thành phần, mỗi thành phần là danh sách đỉnh. Nếu chỉ cần số lượng, có thể trả về `components.size()` hoặc tăng một biến đếm mỗi khi bắt đầu BFS. Với đồ thị rỗng, hàm trả về danh sách rỗng và số thành phần là 0.

## 7. Tìm thành phần bằng DFS

DFS (*Depth-First Search*) đi sâu theo một nhánh chưa thăm trước khi quay lui. Giống BFS, DFS từ một đỉnh trong đồ thị vô hướng thăm chính xác toàn bộ thành phần liên thông chứa đỉnh đó.

Mã giả dùng ngăn xếp:

```text
exploreDFS(start):
    stack.push(start)
    visited[start] = true

    while stack is not empty:
        u = stack.pop()
        add u to currentComponent

        for each neighbor v of u:
            if not visited[v]:
                visited[v] = true
                stack.push(v)
```

Sau đó dùng vòng lặp ngoài qua mọi đỉnh chưa thăm như BFS. Mỗi lần gọi DFS sẽ tạo ra một thành phần liên thông mới.

DFS đệ quy cũng có thể được dùng, nhưng với đồ thị có đường đi rất dài, độ sâu đệ quy có thể đạt `O(V)` và gây tràn ngăn xếp. Phiên bản dùng ngăn xếp tường minh hoặc BFS tránh phụ thuộc vào giới hạn ngăn xếp lời gọi của runtime.

### BFS và DFS có khác kết quả thành phần không?

Không. Thứ tự thăm đỉnh có thể khác, nhưng tập đỉnh trong mỗi thành phần là như nhau. BFS thuận tiện khi đồng thời cần khoảng cách ngắn nhất theo số cạnh trong đồ thị không trọng số; DFS thuận tiện cho nhiều bài toán cấu trúc như phát hiện cầu, điểm khớp và duyệt cấu trúc sâu.

## 8. Tính đúng đắn của thuật toán tìm thành phần

Ta cần chứng minh thuật toán không bỏ sót đỉnh, không gộp hai thành phần khác nhau và không tạo một thành phần bị chia nhỏ.

**Bất biến:** trước mỗi lượt của vòng lặp ngoài, mọi đỉnh đã đánh dấu `visited` thuộc một thành phần đã được khám phá hoàn chỉnh; các đỉnh chưa thăm chưa thuộc thành phần nào đã ghi nhận.

Khi bắt đầu BFS từ đỉnh chưa thăm `s`:

- Mọi đỉnh được thăm đều nối được với `s`, vì BFS chỉ chuyển từ một đỉnh đến một đỉnh kề. Do đó thuật toán không gộp hai thành phần khác nhau.
- Mọi đỉnh nối được với `s` đều được thăm. Thật vậy, xét một đường đi từ `s` đến đỉnh `v`. BFS bắt đầu từ `s`; nếu một đỉnh trên đường đi đã được thăm, khi xử lý nó, thuật toán xét đỉnh kế tiếp trên đường đi và đưa đỉnh đó vào hàng đợi nếu chưa thăm. Lặp lập luận dọc theo đường đi cho thấy `v` được thăm.

Vì vậy BFS thăm đúng toàn bộ thành phần chứa `s`. Đánh dấu `visited` ngăn thuật toán khám phá lại thành phần đó. Khi vòng lặp ngoài kết thúc, mọi đỉnh đã được thăm và mỗi thành phần được tạo đúng một lần. Thuật toán trả về chính xác các thành phần liên thông.

## 9. Độ phức tạp với danh sách kề

Gọi `V=|V|` là số đỉnh và `E=|E|` là số cạnh. Với danh sách kề của đồ thị vô hướng:

- Mỗi đỉnh được đưa vào hàng đợi hoặc ngăn xếp tối đa một lần.
- Mỗi đỉnh được lấy ra và xử lý tối đa một lần.
- Mỗi danh sách kề được duyệt một lần. Tổng số phần tử trong tất cả danh sách kề là `2E` nếu không tính các mục phụ khác.

Do đó thời gian chạy là:

\[
\boxed{O(V+E).}
\]

Mảng `visited` cần `O(V)` bộ nhớ. Hàng đợi hoặc ngăn xếp có thể chứa tối đa `O(V)` đỉnh; danh sách kết quả nếu lưu toàn bộ thành phần cũng cần `O(V)`. Nếu đồ thị đã được lưu trong danh sách kề, phần bộ nhớ phụ ngoài đồ thị là `O(V)`.

Với ma trận kề, để tìm các đỉnh kề của một đỉnh, thuật toán phải quét cả hàng có `V` phần tử. Khi xử lý toàn bộ đồ thị, thời gian thường là `O(V²)`, kể cả khi số cạnh ít. Vì vậy danh sách kề phù hợp hơn cho đồ thị thưa.

## 10. Rừng khung và số cạnh tối thiểu

Một **cây khung** của đồ thị liên thông là một đồ thị con chứa mọi đỉnh, liên thông và không có chu trình. Mọi đồ thị liên thông hữu hạn đều có cây khung: bắt đầu từ một đỉnh và giữ lại một cạnh mỗi khi cạnh đó đưa ta đến một đỉnh chưa được thăm.

Nếu đồ thị có `n` đỉnh và liên thông, cây khung có đúng `n-1` cạnh. Vì cây khung là đồ thị con, đồ thị ban đầu phải có ít nhất `n-1` cạnh:

\[
\boxed{G\text{ liên thông}\Rightarrow |E|\ge |V|-1.}
\]

Với đồ thị có `c` thành phần liên thông, mỗi thành phần có thể có một cây khung riêng. Hợp các cây đó là **rừng khung** (*spanning forest*) có:

\[
\boxed{|V|-c\text{ cạnh}.}
\]

Do đó:

\[
\boxed{|E|\ge |V|-c.}
\]

Đẳng thức xảy ra khi và chỉ khi mỗi thành phần là một cây, tức đồ thị là một rừng. Đây là một điều kiện cần để kiểm tra số cạnh và số thành phần, nhưng riêng bất đẳng thức không đủ chứng minh đồ thị liên thông.

## 11. Cầu và điểm khớp liên quan đến liên thông

Một cạnh `e` được gọi là **cầu** (*bridge*) nếu xóa cạnh đó làm tăng số thành phần liên thông của đồ thị. Một đỉnh `v` được gọi là **điểm khớp** (*articulation point* hoặc cut vertex) nếu xóa đỉnh đó cùng các cạnh kề làm tăng số thành phần liên thông của đồ thị. Với đồ thị liên thông, điều này có nghĩa đồ thị còn lại bị tách thành ít nhất hai thành phần.

Ví dụ, trong đường đi:

\[
A-B-C-D,
\]

cả ba cạnh đều là cầu; hai đỉnh `B` và `C` là điểm khớp. Nếu xóa cạnh `B-C`, đồ thị tách thành hai phần; nếu xóa đỉnh `B`, đỉnh `A` bị tách khỏi phần còn lại.

Ngược lại, một cạnh nằm trên chu trình không phải cầu vì có thể đi đường vòng qua các cạnh còn lại của chu trình. Cầu và điểm khớp giúp xác định các vị trí dễ làm mạng bị phân mảnh. Có thể tìm chúng bằng DFS và thời gian vào đỉnh cùng giá trị low-link trong `O(V+E)`.

## 12. Cập nhật liên thông bằng Disjoint Set Union

Khi đồ thị được xây dựng dần bằng cách thêm cạnh, có thể dùng cấu trúc **Disjoint Set Union** (DSU), còn gọi là Union-Find, để duy trì các thành phần liên thông.

DSU hỗ trợ hai thao tác chính:

- `find(x)`: tìm đại diện của tập chứa `x`.
- `union(a,b)`: hợp nhất hai tập chứa `a` và `b` nếu chúng khác nhau.

Ban đầu, mỗi đỉnh là một tập riêng, nên số thành phần bằng `V`. Khi thêm cạnh `{u,v}`:

1. Tìm đại diện `ru=find(u)` và `rv=find(v)`.
2. Nếu `ru≠rv`, hai thành phần được nối với nhau; hợp nhất chúng và giảm số thành phần đi 1.
3. Nếu `ru=rv`, hai đỉnh đã thuộc cùng thành phần; thêm cạnh không làm thay đổi số thành phần (cạnh đó tạo chu trình nếu là cạnh mới trong đồ thị đơn).

Với union by rank/size và path compression, chuỗi thao tác có thời gian khấu hao gần hằng số `O(α(V))` mỗi thao tác, trong đó `α` là hàm Ackermann nghịch đảo tăng cực chậm.

### Cài đặt DSU bằng Java

```java
class DSU {
    private final int[] parent;
    private final int[] size;
    private int components;

    DSU(int n) {
        parent = new int[n];
        size = new int[n];
        components = n;
        for (int i = 0; i < n; i++) {
            parent[i] = i;
            size[i] = 1;
        }
    }

    int find(int x) {
        if (parent[x] != x) {
            parent[x] = find(parent[x]);
        }
        return parent[x];
    }

    boolean union(int a, int b) {
        int ra = find(a);
        int rb = find(b);
        if (ra == rb) {
            return false;
        }

        if (size[ra] < size[rb]) {
            int temp = ra;
            ra = rb;
            rb = temp;
        }

        parent[rb] = ra;
        size[ra] += size[rb];
        components--;
        return true;
    }

    int componentCount() {
        return components;
    }
}
```

Ví dụ sử dụng:

```java
DSU dsu = new DSU(5);
dsu.union(0, 1);
dsu.union(1, 2);
dsu.union(3, 4);

System.out.println(dsu.componentCount()); // 2
```

Sau ba phép thêm cạnh, các thành phần là `{0,1,2}` và `{3,4}`, nên số thành phần bằng 2.

DSU phù hợp với chuỗi thao tác chỉ thêm cạnh. Cấu trúc cơ bản không xử lý trực tiếp việc xóa cạnh vì một phép xóa có thể tách một thành phần thành nhiều phần và không thể khôi phục bằng cách chỉ đổi một đại diện. Bài toán liên thông động có cả thêm và xóa cạnh cần cấu trúc hoặc thuật toán chuyên biệt.

## 13. Liên thông trong đồ thị có hướng

Với đồ thị có hướng, cạnh `(u,v)` chỉ cho phép đi từ `u` đến `v`; không thể tự động đi ngược lại. Vì vậy có hai khái niệm thường dùng.

### Liên thông yếu

Một đồ thị có hướng **liên thông yếu** nếu bỏ hướng của mọi cạnh thì đồ thị vô hướng thu được là liên thông. Các thành phần liên thông yếu là các thành phần của đồ thị vô hướng sau khi bỏ hướng.

### Liên thông mạnh

Một đồ thị có hướng **liên thông mạnh** nếu với mọi cặp đỉnh có thứ tự `u,v`, tồn tại đường đi có hướng từ `u` đến `v`. Vì điều kiện xét mọi cặp có thứ tự, điều này đồng nghĩa mỗi cặp đỉnh có thể đi tới nhau theo cả hai chiều.

Một **thành phần liên thông mạnh** (*strongly connected component*, SCC) là tập đỉnh cực đại mà mọi đỉnh trong tập đều đi tới được mọi đỉnh khác bằng đường đi có hướng.

Ví dụ, với các cạnh có hướng:

\[
A\to B,\quad B\to C,\quad C\to A,\quad C\to D,
\]

ba đỉnh `A,B,C` tạo thành một thành phần liên thông mạnh vì chúng đi tới nhau theo chu trình. Đỉnh `D` là một SCC riêng nếu không có đường đi có hướng quay lại từ `D` đến các đỉnh trước đó.

### Tìm thành phần liên thông mạnh

Hai thuật toán phổ biến là:

- **Kosaraju:** chạy DFS để lấy thứ tự kết thúc, đảo hướng tất cả cạnh, rồi DFS theo thứ tự kết thúc giảm dần. Thời gian `O(V+E)`.
- **Tarjan:** dùng một lượt DFS với chỉ số vào và low-link để xác định các SCC. Thời gian `O(V+E)`.

Không được dùng một lượt BFS/DFS thông thường trên đồ thị có hướng rồi xem các đỉnh được thăm là một SCC. Một lần tìm kiếm chỉ xác định tập đỉnh đi tới được từ điểm bắt đầu; SCC đòi hỏi khả năng đi tới lẫn nhau.

## 14. Ví dụ ứng dụng trong khoa học máy tính

### Mạng máy tính

Xem máy tính hoặc bộ định tuyến là đỉnh, đường truyền là cạnh. Các thành phần liên thông cho biết những nhóm thiết bị vẫn có đường truyền nối với nhau. Một đỉnh cô lập có thể biểu diễn thiết bị mất mọi kết nối trong mô hình.

### Phân vùng ảnh

Trong ảnh nhị phân, mỗi điểm ảnh được xem là một đỉnh. Nối hai điểm ảnh nếu chúng kề nhau theo quy tắc 4-neighbor hoặc 8-neighbor. Các thành phần liên thông là các vùng liền nhau cùng thuộc đối tượng. Việc chọn quy tắc kề sẽ làm thay đổi kết quả phân vùng.

### Nhóm người dùng hoặc thực thể

Trong mạng xã hội vô hướng, mỗi người là một đỉnh và quan hệ kết nối là cạnh. Thành phần liên thông biểu diễn các nhóm mà giữa mọi cặp thành viên đều tồn tại một chuỗi kết nối. Điều đó không có nghĩa mọi cặp đều kết nối trực tiếp.

### Phân tích phụ thuộc

Nếu bỏ hướng của các phụ thuộc, thành phần liên thông yếu cho biết các nhóm mô-đun có liên hệ trong cùng một mạng. Nếu hướng thể hiện quan hệ gọi hoặc phụ thuộc, SCC giúp phát hiện nhóm mô-đun phụ thuộc vòng lẫn nhau.

## 15. Những lỗi thường gặp

**Đồng nhất liên thông với có cạnh trực tiếp.** Hai đỉnh liên thông khi có đường đi, có thể qua nhiều đỉnh trung gian.

**Bỏ qua đỉnh cô lập.** Đỉnh không có cạnh vẫn là một thành phần liên thông gồm một đỉnh.

**Chạy BFS chỉ một lần rồi kết luận đã tìm hết thành phần.** Một BFS chỉ thăm thành phần chứa đỉnh bắt đầu. Muốn tìm tất cả thành phần, phải lặp qua mọi đỉnh chưa thăm.

**Đánh dấu visited quá muộn.** Nên đánh dấu ngay khi đưa đỉnh vào hàng đợi hoặc ngăn xếp để tránh thêm cùng một đỉnh nhiều lần từ các đỉnh kề khác nhau.

**Dùng danh sách kề không đối xứng cho đồ thị vô hướng.** Mỗi cạnh `{u,v}` phải xuất hiện trong danh sách kề của cả `u` và `v`, trừ khi cấu trúc lưu trữ có quy ước riêng và thuật toán xử lý tương ứng.

**Nhầm số thành phần với số cạnh.** Số thành phần phụ thuộc cấu trúc đường đi; bất đẳng thức `E≥V-c` là điều kiện cần, không đủ để suy ra chính xác `c` chỉ từ `V,E`.

**Dùng DSU cho thao tác xóa cạnh tùy ý.** DSU cơ bản hỗ trợ hợp nhất tập hiệu quả nhưng không hỗ trợ tách một tập sau khi xóa cạnh.

**Nhầm liên thông yếu và liên thông mạnh.** Với đồ thị có hướng, bỏ hướng chỉ kiểm tra liên thông yếu; liên thông mạnh yêu cầu có đường đi theo hướng giữa mọi cặp đỉnh.

**Cho rằng mọi thành phần có kích thước ít nhất hai.** Một đỉnh cô lập là thành phần hợp lệ.

## 16. Quy trình giải bài toán liên thông

1. **Xác định loại đồ thị:** vô hướng hay có hướng; đơn hay đa đồ thị; có đỉnh cô lập không.
2. **Chọn khái niệm:** liên thông thông thường, liên thông yếu hay liên thông mạnh.
3. **Chọn biểu diễn:** danh sách kề phù hợp cho đồ thị thưa; ma trận kề phù hợp khi cần kiểm tra cạnh nhanh và đồ thị dày.
4. **Chọn thuật toán:** BFS/DFS cho đồ thị tĩnh; DSU cho chuỗi thêm cạnh; Kosaraju/Tarjan cho SCC.
5. **Khởi tạo trạng thái:** mọi đỉnh chưa thăm hoặc mỗi đỉnh là một tập riêng.
6. **Duyệt toàn bộ đỉnh:** không dừng sau thành phần đầu tiên nếu yêu cầu là tìm tất cả thành phần.
7. **Kiểm tra kết quả:** mỗi đỉnh phải thuộc đúng một thành phần; các thành phần đôi một rời nhau và hợp bằng `V`.
8. **Phân tích độ phức tạp:** với danh sách kề, BFS/DFS toàn đồ thị là `O(V+E)`; DSU có chi phí khấu hao gần hằng số cho mỗi thao tác hợp nhất/tìm đại diện.

## 17. Tự kiểm tra

1. Định nghĩa một đồ thị vô hướng liên thông.
2. Vì sao quan hệ “có đường đi từ `u` đến `v`” là quan hệ tương đương trong đồ thị vô hướng?
3. Một đỉnh cô lập tạo ra bao nhiêu thành phần liên thông?
4. Cho `V={1,2,3,4,5,6}` và `E={{1,2},{2,3},{4,5}}`. Hãy liệt kê các thành phần liên thông.
5. Nếu đồ thị có `n>0` đỉnh và `c` thành phần, có ít nhất bao nhiêu cạnh?
6. Vì sao một lần BFS không đủ để tìm tất cả thành phần của đồ thị không liên thông?
7. Độ phức tạp BFS/DFS toàn đồ thị với danh sách kề là bao nhiêu?
8. DSU thay đổi số thành phần như thế nào khi thêm một cạnh nối hai thành phần khác nhau?
9. Phân biệt liên thông yếu và liên thông mạnh trong đồ thị có hướng.
10. Với các cạnh có hướng `A→B`, `B→C`, `C→A`, `C→D`, các SCC là gì?

**Gợi ý trả lời:**

1. Mọi cặp đỉnh đều có đường đi nối chúng.
2. Quan hệ phản xạ nhờ đường đi độ dài 0, đối xứng vì đảo chiều đường đi trong đồ thị vô hướng, và bắc cầu vì ghép hai đường đi.
3. Một thành phần gồm chính đỉnh cô lập đó.
4. `{1,2,3}`, `{4,5}`, `{6}`.
5. Ít nhất `n-c` cạnh, vì mỗi thành phần có `nᵢ` đỉnh cần ít nhất `nᵢ-1` cạnh để liên thông.
6. BFS chỉ thăm các đỉnh đi tới được từ điểm bắt đầu; những thành phần khác không có đường nối tới điểm đó.
7. `O(V+E)` vì mỗi đỉnh và mỗi mục trong danh sách kề được xử lý số lần hằng.
8. Giảm 1; nếu hai đầu cạnh đã cùng thành phần thì không đổi.
9. Liên thông yếu bỏ hướng cạnh rồi kiểm tra; liên thông mạnh yêu cầu có đường đi có hướng giữa mọi cặp đỉnh theo cả hai chiều.
10. `{A,B,C}` và `{D}`.

## Kết luận

Trong đồ thị vô hướng, hai đỉnh thuộc cùng một thành phần khi và chỉ khi có đường đi nối chúng. Quan hệ liên thông là quan hệ tương đương, nên các thành phần tạo thành một phân hoạch duy nhất của tập đỉnh; đỉnh cô lập tạo thành thành phần riêng. BFS hoặc DFS có thể tìm tất cả thành phần trong `O(V+E)` với danh sách kề, còn DSU duy trì các thành phần hiệu quả khi chỉ thêm cạnh. Với đồ thị có hướng, cần phân biệt liên thông yếu với liên thông mạnh và dùng thuật toán SCC như Kosaraju hoặc Tarjan. Các khái niệm này giúp mô hình hóa mạng, phân vùng dữ liệu và phân tích cấu trúc phụ thuộc trong khoa học máy tính.
