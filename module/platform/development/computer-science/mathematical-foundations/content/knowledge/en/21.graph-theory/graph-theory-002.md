# Đồ thị vô hướng, có hướng và có trọng số

Một đồ thị mô tả các đối tượng và những quan hệ nối chúng. Tuy nhiên, một quan hệ hai chiều, một quan hệ một chiều và một quan hệ mang chi phí là những thông tin khác nhau. Chọn sai loại đồ thị có thể khiến chương trình cho phép đi theo chiều không tồn tại, làm mất chi phí hoặc hiểu sai ý nghĩa của một đường đi.

Trong chương **Lý thuyết đồ thị**, bài này phân biệt ba khái niệm nền tảng: vô hướng, có hướng và có trọng số. Trọng tâm là định nghĩa chính xác mô hình, đọc ký hiệu, biểu diễn dữ liệu và liên hệ giả thiết toán học với cách xử lý của thuật toán.

## 1. Đồ thị gồm đỉnh và cạnh

Một đồ thị được ký hiệu:

\[
G=(V,E),
\]

trong đó:

- \(V\) là tập đỉnh, biểu diễn các đối tượng.
- \(E\) là tập cạnh, biểu diễn các quan hệ trực tiếp.

Đặt:

\[
n=|V|,
\qquad m=|E|.
\]

Trong bài này, trừ khi nói rõ khác đi, đồ thị là hữu hạn và **đơn**: không có cạnh khuyên nối một đỉnh với chính nó, không có nhiều cạnh trùng cùng một cặp đầu mút theo quy ước của loại đồ thị.

Ví dụ, với một mạng máy tính:

- Đỉnh có thể là các máy.
- Cạnh có thể là kết nối trực tiếp.
- Hướng có thể thể hiện chiều được phép truyền.
- Trọng số có thể thể hiện độ trễ hoặc chi phí truyền.

Cần xác định ý nghĩa của cạnh trước khi suy ra đồ thị có hướng hay không. Việc hai máy cùng tồn tại trong một hệ thống không tự tạo ra cạnh giữa chúng.

## 2. Đồ thị vô hướng

### 2.1. Định nghĩa

Trong đồ thị vô hướng đơn, mỗi cạnh là một tập gồm hai đỉnh khác nhau:

\[
\{u,v\},\qquad u,v\in V,\quad u\ne v.
\]

Do tập hợp không xét thứ tự:

\[
\{u,v\}=\{v,u\}.
\]

Vì vậy, cạnh nối \(u\) với \(v\) không có chiều ưu tiên. Khi cạnh biểu diễn khả năng di chuyển, nó cho phép đi theo cả hai chiều.

Ta có thể viết:

\[
E\subseteq\{\{u,v\}:u,v\in V,\ u\ne v\}.
\]

### 2.2. Ví dụ

Cho:

\[
V=\{A,B,C,D\},
\]

\[
E=\{\{A,B\},\{A,C\},\{B,C\},\{B,D\},\{C,D\}\}.
\]

```mermaid
graph LR
    A --- B
    A --- C
    B --- C
    B --- D
    C --- D
```

Nếu cạnh biểu diễn một đường đi hai chiều, có thể đi trực tiếp từ A đến B và từ B đến A. Đây là hai chiều đi qua **cùng một cạnh**, không phải hai cạnh khác nhau trong tập \(E\).

### 2.3. Khi nào nên dùng?

Đồ thị vô hướng phù hợp khi quan hệ được mô hình hóa có tính đối xứng, chẳng hạn:

- Hai người là bạn của nhau trong mô hình tình bạn hai chiều.
- Hai đỉnh được nối bởi một liên kết cho phép đi hai chiều với cùng thông tin cạnh.
- Hai công việc không được thực hiện cùng lúc vì xung đột lẫn nhau.

Tính đối xứng phải là một phần của mô hình. Nếu “A theo dõi B” không kéo theo “B theo dõi A”, quan hệ theo dõi không nên được biểu diễn bằng cạnh vô hướng.

## 3. Đồ thị có hướng

### 3.1. Định nghĩa

Trong đồ thị có hướng, mỗi cạnh có thứ tự đầu–cuối:

\[
(u,v),
\]

thường viết:

\[
u\to v.
\]

\(u\) là đỉnh xuất phát, \(v\) là đỉnh kết thúc. Với quy ước đồ thị đơn không có khuyên:

\[
E\subseteq\{(u,v)\in V\times V:u\ne v\}.
\]

Nói chung:

\[
(u,v)\ne(v,u).
\]

Có cạnh \(u\to v\) không bảo đảm có cạnh \(v\to u\). Nếu cả hai có mặt, chúng là hai cạnh có hướng khác nhau.

### 3.2. Ví dụ

Cho:

\[
E=\{(A,B),(A,C),(C,B),(B,D),(C,D)\}.
\]

```mermaid
flowchart LR
    A --> B
    A --> C
    C --> B
    B --> D
    C --> D
```

Trong đồ thị này:

- Có thể đi trực tiếp từ C đến B.
- Không có cạnh trực tiếp từ B đến C.
- Có thể đi từ A đến D qua B hoặc C.
- Không thể đi từ D đến A, vì D không có cạnh đi ra.

Nếu bỏ đầu mũi tên, ta đã tạo một đồ thị khác và có thể làm xuất hiện những đường đi không tồn tại trong mô hình ban đầu.

### 3.3. Chiều cạnh phải được diễn giải nhất quán

Ví dụ, với phụ thuộc công việc, có ít nhất hai quy ước có thể dùng:

- \(A\to B\) nghĩa là A phải hoàn thành trước B.
- \(A\to B\) nghĩa là A phụ thuộc vào B.

Hai quy ước cho chiều ngược nhau. Cả hai có thể được mô hình hóa, nhưng thuật toán và cách đọc kết quả phải sử dụng cùng một quy ước đã công bố.

Đầu mũi tên tự nó chưa giải thích ý nghĩa nghiệp vụ của quan hệ.

## 4. Trọng số là một chiều thông tin độc lập

### 4.1. Định nghĩa

Một đồ thị có trọng số có thêm hàm:

\[
w:E\to\mathbb R,
\]

hoặc một miền giá trị phù hợp khác, gán giá trị cho mỗi cạnh.

Trọng số có thể mô tả:

- Khoảng cách.
- Thời gian.
- Chi phí.
- Dung lượng.
- Mức độ tương đồng hoặc một đại lượng được định nghĩa rõ.

Một đồ thị có thể vừa vô hướng vừa có trọng số, hoặc vừa có hướng vừa có trọng số. Vì thế, “có trọng số” không phải loại đối lập với “có hướng”.

| Hướng của cạnh | Không có trọng số | Có trọng số |
|---|---|---|
| Vô hướng | Quan hệ hai chiều, không gán chi phí cạnh | Quan hệ hai chiều, mỗi cạnh mang một trọng số |
| Có hướng | Quan hệ theo chiều mũi tên | Quan hệ có chiều, mỗi cạnh mang trọng số riêng |

### 4.2. Đồ thị vô hướng có trọng số

Dùng đồ thị vô hướng ở trên và đặt:

\[
w(\{A,B\})=4,
\quad w(\{A,C\})=1,
\quad w(\{B,C\})=2,
\]

\[
w(\{B,D\})=1,
\quad w(\{C,D\})=5.
\]

```mermaid
graph LR
    A ---|4| B
    A ---|1| C
    B ---|2| C
    B ---|1| D
    C ---|5| D
```

Nếu trọng số là chi phí đi qua cạnh, cạnh A–B có chi phí 4 theo cả hai chiều vì đó là cùng một cạnh với một trọng số.

Nếu thực tế chi phí từ A đến B khác chi phí từ B đến A, một cạnh vô hướng có một trọng số không đủ mô tả thông tin đó. Có thể dùng hai cạnh có hướng với hai trọng số riêng.

### 4.3. Đồ thị có hướng có trọng số

Ta có thể gán:

\[
w(A,B)=4,\quad w(A,C)=1,\quad w(C,B)=2,
\]

\[
w(B,D)=1,\quad w(C,D)=5.
\]

```mermaid
flowchart LR
    A -->|4| B
    A -->|1| C
    C -->|2| B
    B -->|1| D
    C -->|5| D
```

Nếu thêm cạnh \(B\to C\), trọng số của nó không bắt buộc bằng \(w(C,B)\). Hai cạnh là hai phần tử khác nhau của \(E\).

## 5. Không có cạnh khác với cạnh trọng số 0

Một cạnh có trọng số 0 vẫn là một cạnh. Nó có thể biểu diễn một bước chuyển miễn phí hoặc một quan hệ có chi phí bằng 0.

Do đó, không nên dùng giá trị 0 để đánh dấu “không có cạnh” nếu mô hình cho phép cạnh trọng số 0 mà không có thêm thông tin phân biệt.

Ví dụ:

\[
w(A,B)=0
\]

nghĩa là cạnh A đến B tồn tại với trọng số 0, không có nghĩa là hai đỉnh không kề nhau.

Trong một ma trận trọng số, có thể dùng ký hiệu riêng như `—`, một giá trị vắng mặt hoặc một cấu trúc lưu trạng thái tồn tại. Nếu dùng một số đặc biệt làm dấu vắng mặt, phải bảo đảm nó không bị nhầm với trọng số hợp lệ và được xử lý đúng trong các phép toán.

Một nhãn như “đường Nguyễn Huệ” hoặc “liên kết số 17” chỉ là thông tin nhận diện. Nó không tự trở thành trọng số nếu chưa được dùng như một đại lượng trong bài toán.

## 6. Bậc của đỉnh và số cạnh

### 6.1. Bậc trong đồ thị vô hướng

Bậc của đỉnh \(v\), ký hiệu \(\deg(v)\), là số cạnh kề với \(v\) trong đồ thị đơn vô hướng.

Với ví dụ có năm cạnh:

\[
\deg(A)=2,\quad\deg(B)=3,\quad\deg(C)=3,\quad\deg(D)=2.
\]

Mỗi cạnh có hai đầu, nên:

\[
\boxed{\sum_{v\in V}\deg(v)=2|E|.}
\]

Ở ví dụ:

\[
2+3+3+2=10=2\cdot5.
\]

Trọng số không làm thay đổi bậc thông thường. Một cạnh trọng số 100 vẫn chỉ đóng góp 1 vào bậc ở mỗi đầu. Nếu cần tổng trọng số cạnh kề, đó là một đại lượng khác và phải được định nghĩa riêng.

### 6.2. Bậc vào và bậc ra trong đồ thị có hướng

Với đỉnh \(v\):

- \(\deg^-(v)\): số cạnh đi vào \(v\).
- \(\deg^+(v)\): số cạnh đi ra khỏi \(v\).

Mỗi cạnh có đúng một đầu vào và một đầu ra, nên:

\[
\boxed{\sum_{v\in V}\deg^-(v)=|E|,}
\]

\[
\boxed{\sum_{v\in V}\deg^+(v)=|E|.}
\]

Trong ví dụ có hướng:

| Đỉnh | Bậc vào | Bậc ra |
|---|---:|---:|
| A | 0 | 2 |
| B | 2 | 1 |
| C | 1 | 2 |
| D | 2 | 0 |
| Tổng | 5 | 5 |

Một đỉnh có bậc ra bằng 0 vẫn có thể có cạnh đi vào. Nó không nhất thiết là đỉnh cô lập.

### 6.3. Giới hạn số cạnh của đồ thị đơn

Với \(n\) đỉnh, không có khuyên và không có cạnh song song:

- Đồ thị vô hướng có tối đa \(\binom n2=n(n-1)/2\) cạnh.
- Đồ thị có hướng có tối đa \(n(n-1)\) cạnh.

Ở trường hợp có hướng, mỗi cặp đỉnh khác nhau có thể đóng góp hai cạnh ngược chiều. Các giới hạn này không thay đổi chỉ vì gán thêm trọng số.

## 7. Đường đi, chiều đi và tổng trọng số

Trong các ví dụ dưới đây, một đường đi được viết bằng dãy đỉnh liên tiếp và không lặp đỉnh.

Với đồ thị vô hướng, hai đỉnh liên tiếp phải được nối bởi cạnh. Với đồ thị có hướng, phải có cạnh đúng chiều:

\[
v_0\to v_1\to\cdots\to v_k.
\]

Số cạnh của đường đi là \(k\). Nếu trọng số biểu diễn chi phí cộng được, tổng chi phí là:

\[
\boxed{w(P)=\sum_{i=0}^{k-1}w(v_i,v_{i+1}).}
\]

Ở đồ thị vô hướng, ký hiệu trọng số được hiểu trên cạnh không có thứ tự tương ứng.

### 7.1. Ít cạnh nhất chưa chắc ít chi phí nhất

Trong ví dụ có trọng số:

| Đường từ A đến D | Số cạnh | Tổng trọng số |
|---|---:|---:|
| A–B–D | 2 | \(4+1=5\) |
| A–C–D | 2 | \(1+5=6\) |
| A–C–B–D | 3 | \(1+2+1=4\) |

Đường ba cạnh có tổng trọng số nhỏ hơn hai đường hai cạnh.

Vì vậy, bài toán “ít bước nhất” và “ít chi phí nhất” là hai bài toán khác nhau khi các cạnh có trọng số không đồng đều.

### 7.2. Ý nghĩa trọng số quyết định cách tổng hợp

Không phải mọi trọng số đều được cộng dọc đường đi.

- Với thời gian hoặc chi phí cộng dồn, ta thường cộng các trọng số.
- Với dung lượng truyền của một tuyến, khả năng chịu tải có thể bị giới hạn bởi cạnh có dung lượng nhỏ nhất.
- Với một mô hình xác suất, cách tổng hợp còn phụ thuộc các giả thiết của mô hình.

Trước khi tối ưu một đường đi, phải định nghĩa rõ giá trị của đường đi được tính như thế nào. Chỉ nói “đồ thị có trọng số” chưa xác định đầy đủ mục tiêu tối ưu.

## 8. Trọng số và giả thiết thuật toán

Trong mô hình đếm số bước, có thể xem mỗi cạnh có trọng số 1. Khi đó tổng trọng số của đường đi bằng số cạnh.

Một số liên hệ cơ bản:

- Tìm đường ít cạnh nhất trong đồ thị không trọng số có thể dùng tìm kiếm theo chiều rộng.
- Nếu mọi cạnh có cùng trọng số dương, tối thiểu số cạnh cũng tối thiểu tổng trọng số.
- Thuật toán Dijkstra cho bài toán tổng trọng số ngắn nhất yêu cầu các trọng số cạnh không âm theo mô hình chuẩn của thuật toán.
- Nếu có trọng số âm, phải chọn phương pháp có giả thiết phù hợp và kiểm tra các điều kiện liên quan đến chu trình âm.

Nếu bài toán cho phép đi lặp đỉnh hoặc cạnh và có một chu trình tổng trọng số âm nằm trên một tuyến từ nguồn đến đích, có thể đi quanh chu trình nhiều lần để làm tổng chi phí giảm không giới hạn. Khi đó không có một giá trị nhỏ nhất hữu hạn theo cách hiểu này.

Nếu bài toán chỉ cho phép đường đi không lặp đỉnh, đó là một ràng buộc khác; không được lấy kết luận về việc lặp chu trình áp dụng nguyên trạng.

Việc xác định hướng, miền trọng số và quy tắc đường đi phải đi trước bước chọn thuật toán.

## 9. Biểu diễn đồ thị trong bộ nhớ

### 9.1. Danh sách cạnh

Lưu mỗi cạnh bằng một bản ghi:

```text
(from, to)
```

hoặc với trọng số:

```text
(from, to, weight)
```

Với đồ thị vô hướng, có thể quy ước chỉ lưu một lần cho mỗi cạnh, chẳng hạn đầu mút có chỉ số nhỏ hơn đứng trước. Thứ tự trong bản ghi khi đó chỉ là quy ước lưu trữ, không biến cạnh thành có hướng.

Danh sách cạnh thuận tiện khi cần duyệt mọi cạnh. Nó không tự cung cấp cách tìm nhanh toàn bộ hàng xóm của một đỉnh nếu không có cấu trúc hỗ trợ.

### 9.2. Danh sách kề

Mỗi đỉnh có một danh sách các đỉnh có thể đi tới trực tiếp, kèm trọng số nếu có.

Với đồ thị có hướng, cạnh \(u\to v\) được lưu trong danh sách đi ra của \(u\).

Với đồ thị vô hướng, cạnh \(\{u,v\}\) thường được lưu thành hai mục kề:

```text
u: ... (v, weight)
v: ... (u, weight)
```

Đây là hai mục lưu trữ của **một cạnh toán học**. Nếu cộng độ dài mọi danh sách kề của đồ thị vô hướng, ta được \(2m\), không phải \(m\).

Danh sách kề dùng \(O(n+m)\) không gian theo số bản ghi đỉnh và cạnh; hệ số 2 ở đồ thị vô hướng không làm đổi bậc tăng trưởng này.

### 9.3. Ma trận kề hoặc ma trận trọng số

Đánh số các đỉnh từ 0 đến \(n-1\), rồi dùng một ma trận \(n\times n\).

Với ma trận kề không trọng số:

\[
M_{uv}=\begin{cases}
1,&\text{có cạnh từ }u\text{ đến }v,\\
0,&\text{không có cạnh tương ứng}.
\end{cases}
\]

Với đồ thị vô hướng, ma trận đối xứng:

\[
M_{uv}=M_{vu}.
\]

Một đồ thị có hướng cũng có thể tình cờ có ma trận đối xứng khi mọi cạnh đều có cạnh ngược chiều tương ứng. Vì vậy, tính đối xứng của dữ liệu chưa đủ để biết người thiết kế muốn mô hình hóa một cạnh vô hướng hay hai cạnh có hướng.

Ma trận trọng số cho ví dụ vô hướng, dùng `—` để chỉ không có cạnh:

| | A | B | C | D |
|---|---:|---:|---:|---:|
| A | — | 4 | 1 | — |
| B | 4 | — | 2 | 1 |
| C | 1 | 2 | — | 5 |
| D | — | 1 | 5 | — |

Ma trận này mô tả cạnh trực tiếp, không phải ma trận khoảng cách ngắn nhất giữa mọi cặp đỉnh.

### 9.4. So sánh các cách lưu

| Cách lưu | Không gian cấu trúc | Kiểm tra một cạnh | Duyệt hàng xóm |
|---|---|---|---|
| Danh sách cạnh thuần | \(O(n+m)\), nếu lưu cả danh sách đỉnh | Có thể phải duyệt \(O(m)\) cạnh | Có thể phải duyệt \(O(m)\) cạnh |
| Danh sách kề thuần | \(O(n+m)\) | Duyệt danh sách của đỉnh xuất phát | Theo số mục kề của đỉnh |
| Ma trận | \(O(n^2)\) | Một ô, \(O(1)\) | Quét một hàng, \(O(n)\) |

Các đánh giá trên giả định dùng danh sách thuần và mỗi bản ghi có kích thước cố định. Dùng thêm cấu trúc tra cứu có thể thay đổi chi phí thao tác.

## 10. Một ví dụ Java thể hiện quy tắc thêm cạnh

Đoạn mã sau biểu diễn đồ thị đơn bằng danh sách kề, gán trọng số nguyên cho cạnh. Nó từ chối khuyên và cạnh trùng theo hướng đang dùng.

```java
import java.util.ArrayList;
import java.util.List;

public final class Graph {
    public static final class Edge {
        public final int to;
        public final long weight;

        public Edge(int to, long weight) {
            this.to = to;
            this.weight = weight;
        }
    }

    private final boolean directed;
    private final List<List<Edge>> adjacency;

    public Graph(int vertexCount, boolean directed) {
        if (vertexCount < 0) {
            throw new IllegalArgumentException("So dinh phai khong am");
        }
        this.directed = directed;
        this.adjacency = new ArrayList<>(vertexCount);
        for (int i = 0; i < vertexCount; i++) {
            adjacency.add(new ArrayList<>());
        }
    }

    public void addEdge(int from, int to, long weight) {
        checkVertex(from);
        checkVertex(to);
        if (from == to) {
            throw new IllegalArgumentException("Khong cho phep canh khuyen");
        }
        for (Edge edge : adjacency.get(from)) {
            if (edge.to == to) {
                throw new IllegalArgumentException("Canh da ton tai");
            }
        }

        adjacency.get(from).add(new Edge(to, weight));
        if (!directed) {
            adjacency.get(to).add(new Edge(from, weight));
        }
    }

    public List<Edge> neighbors(int vertex) {
        checkVertex(vertex);
        return new ArrayList<>(adjacency.get(vertex));
    }

    private void checkVertex(int vertex) {
        if (vertex < 0 || vertex >= adjacency.size()) {
            throw new IllegalArgumentException("Chi so dinh khong hop le");
        }
    }
}
```

Ví dụ:

```java
Graph undirected = new Graph(3, false);
undirected.addEdge(0, 1, 4); // Tạo mục kề 0 -> 1 và 1 -> 0.

Graph directed = new Graph(3, true);
directed.addEdge(0, 1, 4);   // Chỉ tạo mục kề 0 -> 1.
directed.addEdge(1, 0, 7);   // Một cạnh khác, có thể có trọng số khác.
```

Mã cho phép trọng số 0 hoặc âm vì đó là miền giá trị của biểu diễn. Điều này không có nghĩa mọi thuật toán đường đi đều dùng được trên mọi dữ liệu được lưu trong cấu trúc.

Nếu bài toán không có trọng số, có thể dùng giá trị 1 như một cách lưu thống nhất khi mục tiêu liên quan đến số cạnh.

## 11. Khuyên và cạnh song song là các mở rộng riêng

Ngoài ba thuộc tính đang học, còn có các lựa chọn mô hình khác:

- **Khuyên:** cạnh nối một đỉnh với chính nó.
- **Cạnh song song:** nhiều cạnh khác nhau có cùng đầu mút và cùng hướng nếu có hướng.

Chẳng hạn, hai tuyến vận chuyển khác nhau cùng đi từ A đến B có thể cần hai cạnh riêng nếu phải giữ danh tính tuyến. Khi đó tập cạnh không thể chỉ được mô tả bằng một tập các cặp đầu mút duy nhất; mỗi cạnh cần danh tính hoặc bản ghi riêng.

Nếu cho phép khuyên trong đồ thị vô hướng, một khuyên đóng góp 2 vào bậc của đỉnh theo quy ước chuẩn. Trong đồ thị có hướng, một khuyên đóng góp 1 vào bậc vào và 1 vào bậc ra.

Bài này dùng đồ thị đơn ở các ví dụ chính và trong đoạn mã. Muốn dùng đa đồ thị hoặc khuyên, cần thay đổi cả định nghĩa dữ liệu lẫn các điều kiện kiểm tra tương ứng.

## 12. Những lỗi mô hình hóa thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Lưu thêm cạnh ngược cho quan hệ một chiều | Tạo đường đi không có thật | Chỉ thêm chiều được mô hình cho phép |
| Chỉ lưu một mục kề cho cạnh vô hướng rồi duyệt như đồ thị có hướng | Bỏ mất khả năng đi chiều ngược lại | Lưu hai mục kề hoặc xử lý hai đầu ở cách biểu diễn khác |
| Coi hai mục kề là hai cạnh vô hướng | Đếm cạnh gấp đôi | Phân biệt cạnh toán học với bản ghi lưu trữ |
| Dùng 0 đồng thời làm trọng số hợp lệ và dấu không có cạnh | Mất thông tin tồn tại cạnh | Dùng dấu vắng mặt riêng |
| Coi đồ thị có trọng số là loại tách biệt với đồ thị có hướng | Không mô tả đủ mô hình | Xác định độc lập hướng và trọng số |
| Chọn đường ít cạnh rồi gọi là rẻ nhất | Có thể bỏ đường nhiều cạnh nhưng tổng trọng số nhỏ hơn | Xác định mục tiêu tối ưu |
| Cộng băng thông của các cạnh như cộng độ dài | Có thể sai ý nghĩa đại lượng | Định nghĩa cách tính giá trị tuyến |
| Dùng thuật toán mà không kiểm tra dấu trọng số | Có thể vi phạm giả thiết đúng đắn | Kiểm tra miền trọng số trước |

## 13. Bài tập tự luyện có lời giải

### Bài 1. Chọn mô hình

Một hệ thống ghi nhận người dùng A theo dõi người dùng B. Có nên tự tạo luôn cạnh B đến A không?

**Lời giải:** không. Theo dõi là quan hệ có hướng; A theo dõi B chưa bảo đảm chiều ngược lại. Chỉ thêm cạnh ngược nếu dữ liệu ghi nhận quan hệ đó.

### Bài 2. Đếm cạnh và mục kề

Một đồ thị đơn vô hướng có 8 cạnh. Nếu lưu bằng danh sách kề với mỗi cạnh xuất hiện ở cả hai đầu, có tổng cộng bao nhiêu mục kề?

**Lời giải:** có \(2\cdot8=16\) mục kề. Số cạnh toán học vẫn là 8.

### Bài 3. Bậc có hướng

Cho các cạnh \(A\to B\), \(B\to A\), \(A\to C\). Tính bậc vào và bậc ra của A.

**Lời giải:** A có hai cạnh ra, đến B và C, và một cạnh vào, từ B. Vì vậy:

\[
\deg^+(A)=2,\qquad\deg^-(A)=1.
\]

### Bài 4. Trọng số khác nhau theo chiều

Thời gian từ A đến B là 5 phút, từ B đến A là 8 phút. Một cạnh vô hướng trọng số 5 có mô tả đủ không?

**Lời giải:** không. Có thể dùng hai cạnh có hướng \(A\to B\) trọng số 5 và \(B\to A\) trọng số 8. Một cạnh vô hướng với một giá trị không lưu được cả hai chi phí khác nhau.

### Bài 5. Cạnh trọng số 0

Trong ma trận trọng số, ô A–B bằng 0. Có thể kết luận không có cạnh không?

**Lời giải:** chỉ khi quy ước lưu trữ nói rõ 0 là dấu không có cạnh và cấm trọng số 0. Trong một mô hình cho phép trọng số 0, cần dấu tồn tại cạnh riêng hoặc dấu vắng mặt khác.

### Bài 6. Ít bước và ít chi phí

Có cạnh A–D trọng số 10, A–B trọng số 2 và B–D trọng số 3. Đường nào có ít cạnh nhất, đường nào có tổng trọng số nhỏ nhất?

**Lời giải:** A–D có ít cạnh nhất, chỉ một cạnh. A–B–D có tổng trọng số \(2+3=5\), nhỏ hơn 10, nên rẻ hơn theo mục tiêu tổng trọng số.

## 14. Các ý cần ghi nhớ

- Cạnh vô hướng là một cặp đầu mút không có thứ tự; cạnh có hướng có đầu xuất phát và đầu kết thúc.
- Trọng số là thuộc tính độc lập với hướng của cạnh.
- Với cạnh vô hướng có một trọng số, thông tin cạnh được dùng chung cho hai chiều; chi phí bất đối xứng cần mô hình phù hợp hơn.
- Không có cạnh khác với có cạnh trọng số 0.
- Tổng bậc của đồ thị vô hướng bằng \(2m\); tổng bậc vào và tổng bậc ra của đồ thị có hướng đều bằng \(m\).
- Đường ít cạnh nhất chưa chắc có tổng trọng số nhỏ nhất.
- Biểu diễn dữ liệu, ý nghĩa trọng số và giả thiết thuật toán phải thống nhất với mô hình đồ thị đã chọn.