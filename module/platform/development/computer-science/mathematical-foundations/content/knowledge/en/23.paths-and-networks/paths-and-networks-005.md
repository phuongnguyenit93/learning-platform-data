# Đồ thị có hướng không chu trình và thứ tự tô-pô

Một chương trình chỉ có thể chạy sau khi các thư viện mà nó sử dụng đã được biên dịch. Một học phần chỉ có thể được đăng ký sau các học phần tiên quyết. Một giá trị trong bảng tính chỉ có thể được tính sau những giá trị mà công thức của nó tham chiếu. Các tình huống này đều đặt ra cùng một câu hỏi toán học: **có thể sắp xếp các đối tượng sao cho mọi quan hệ phụ thuộc đều được tôn trọng hay không?**

Đồ thị có hướng không chu trình và thứ tự tô-pô cung cấp mô hình để trả lời câu hỏi đó. Chủ đề này nối kiến thức về đồ thị với quan hệ thứ tự, chứng minh tính đúng đắn và phân tích thuật toán; đồng thời tạo nền tảng cho xử lý đường đi trên các mạng phụ thuộc.

## 1. Mô hình hóa quan hệ phụ thuộc

Xét đồ thị có hướng hữu hạn \(G=(V,E)\), trong đó \(V\) là tập đỉnh và \(E\) là tập cạnh có hướng. Trong bài này, cạnh

\[
u\to v
\]

được hiểu là **\(u\) phải được xử lý trước \(v\)**. Đây là quy ước cần xác nhận ngay khi xây dựng mô hình: một số hệ thống lưu cạnh theo chiều “đối tượng đang phụ thuộc trỏ đến đối tượng được phụ thuộc”, ngược với quy ước của bài.

Một đường đi có hướng tuân theo chiều của tất cả các cạnh. Một chu trình có hướng quay về đỉnh xuất phát bằng ít nhất một cạnh; các đỉnh trung gian không lặp. Đồ thị có hướng không chu trình, viết tắt là **DAG** (*directed acyclic graph*), là đồ thị không chứa chu trình có hướng.

Ví dụ, một quy trình có sáu công việc:

| Đỉnh | Công việc | Điều kiện trực tiếp |
|---|---|---|
| A | Chuẩn bị dữ liệu | Không có |
| B | Chuẩn bị cấu hình | Không có |
| C | Huấn luyện mô hình | Sau A và B |
| D | Kiểm tra cấu hình | Sau B |
| E | Đánh giá kết quả | Sau C và D |
| F | Đóng gói kết quả | Sau E |

Các cạnh là:

\[
E=\{A\to C,\ B\to C,\ B\to D,\ C\to E,\ D\to E,\ E\to F\}.
\]

```mermaid
flowchart LR
    A["A: Dữ liệu"] --> C["C: Huấn luyện"]
    B["B: Cấu hình"] --> C
    B --> D["D: Kiểm tra"]
    C --> E["E: Đánh giá"]
    D --> E
    E --> F["F: Đóng gói"]
```

Đây là một DAG. Đồ thị không nhất thiết phải liên thông: nhiều nhóm công việc độc lập vẫn có thể thuộc cùng một DAG. Đỉnh cô lập cũng là một phần hợp lệ của mô hình.

Cần phân biệt chu trình có hướng với chu trình của đồ thị vô hướng thu được khi bỏ mũi tên. Chẳng hạn, \(A\to B\), \(A\to C\), \(B\to C\) tạo thành một tam giác nếu bỏ hướng nhưng không tạo ra chu trình có hướng. Đồ thị đó vẫn là DAG.

## 2. Định nghĩa thứ tự tô-pô

Một **thứ tự tô-pô** của \(G\) là một dãy chứa mỗi đỉnh đúng một lần:

\[
v_1,v_2,\ldots,v_n,
\qquad n=|V|,
\]

sao cho mọi cạnh đều đi từ một đỉnh đứng trước đến một đỉnh đứng sau. Nếu \(\operatorname{pos}(v)\) là vị trí của \(v\) trong dãy, điều kiện là:

\[
\forall (u,v)\in E,\qquad
\operatorname{pos}(u)<\operatorname{pos}(v).
\]

Với ví dụ trên, cả hai dãy sau đều hợp lệ:

```text
A, B, C, D, E, F
B, D, A, C, E, F
```

Dãy `A, C, B, D, E, F` không hợp lệ vì cạnh \(B\to C\) yêu cầu B đứng trước C.

Thứ tự tô-pô thường **không duy nhất**. Nếu hai công việc chưa bị ràng buộc thứ tự bởi đường đi có hướng, có thể có nhiều cách đặt chúng vào dãy. Thứ tự tô-pô chọn một thứ tự toàn phần phù hợp với các ràng buộc; nó không khẳng định mọi cặp công việc đều phụ thuộc nhau.

Một thứ tự tô-pô cũng không phải là một đường đi. Trong dãy `A, B, C, D, E, F`, không cần tồn tại cạnh \(A\to B\) hay \(C\to D\). Dãy này mô tả thứ tự xử lý toàn bộ các đỉnh, thay vì một hành trình đi dọc theo cạnh.

## 3. Vì sao có thứ tự tô-pô khi và chỉ khi đồ thị là DAG?

### 3.1. Có thứ tự tô-pô thì không có chu trình

Giả sử một thứ tự tô-pô tồn tại nhưng đồ thị có chu trình:

\[
v_1\to v_2\to\cdots\to v_k\to v_1.
\]

Điều kiện thứ tự tô-pô buộc:

\[
\operatorname{pos}(v_1)<\operatorname{pos}(v_2)<\cdots
<\operatorname{pos}(v_k)<\operatorname{pos}(v_1).
\]

Theo tính bắc cầu của quan hệ nhỏ hơn, ta có \(\operatorname{pos}(v_1)<\operatorname{pos}(v_1)\), một mâu thuẫn. Vì vậy, chu trình có hướng làm cho mọi cách sắp xếp đều thất bại.

### 3.2. Mọi DAG khác rỗng đều có đỉnh bậc vào bằng 0

**Bậc vào** của một đỉnh là số cạnh đi vào đỉnh đó. Đỉnh có bậc vào bằng 0 được gọi là đỉnh nguồn.

Giả sử một đồ thị hữu hạn khác rỗng không có đỉnh nguồn. Chọn một đỉnh bất kỳ. Vì nó có cạnh đi vào, ta chọn một đỉnh tiền nhiệm; rồi tiếp tục chọn tiền nhiệm của đỉnh vừa chọn.

Nếu không có đỉnh nguồn để dừng lại, quá trình này tiếp tục. Tập đỉnh hữu hạn nên cuối cùng phải gặp lại một đỉnh đã chọn. Các cạnh giữa hai lần gặp tạo thành một chu trình có hướng. Điều đó trái với giả thiết DAG.

Do đó, mọi DAG khác rỗng đều có ít nhất một đỉnh nguồn.

### 3.3. DAG luôn có thứ tự tô-pô

Ta có thể chứng minh bằng quy nạp theo số đỉnh:

- **Cơ sở:** đồ thị không có đỉnh có thứ tự tô-pô là dãy rỗng.
- **Bước quy nạp:** với DAG có \(n>0\) đỉnh, chọn một đỉnh nguồn \(s\). Xóa \(s\) và các cạnh kề với nó. Đồ thị còn lại vẫn không có chu trình, vì xóa đỉnh và cạnh không thể tạo thêm chu trình. Theo giả thiết quy nạp, đồ thị còn lại có thứ tự tô-pô. Đặt \(s\) trước dãy đó.

Không có cạnh nào từ đỉnh còn lại đi vào \(s\), nên dãy mới tôn trọng tất cả các cạnh. Ta thu được định lý:

\[
\boxed{G\text{ có thứ tự tô-pô}\iff G\text{ là DAG}.}
\]

Đây vừa là một kết quả cấu trúc, vừa là cơ sở để thiết kế thuật toán nhận diện chu trình.

## 4. Thuật toán Kahn: liên tục chọn công việc đã sẵn sàng

Ý tưởng của thuật toán Kahn đi thẳng từ chứng minh trên: chọn một đỉnh không còn tiền nhiệm chưa xử lý, đưa nó vào kết quả, rồi cập nhật những đỉnh mà nó mở khóa.

Gọi `indegree[v]` là bậc vào của \(v\) trong **đồ thị còn lại**, tức chỉ đếm các cạnh từ những đỉnh chưa được lấy ra.

### 4.1. Mã giả

```text
TOPOLOGICAL_ORDER(V, Adj):
    với mỗi đỉnh v trong V:
        indegree[v] = 0

    với mỗi đỉnh u trong V:
        với mỗi v trong Adj[u]:
            indegree[v] += 1

    Q = hàng đợi chứa mọi v có indegree[v] = 0
    order = dãy rỗng

    trong khi Q không rỗng:
        u = lấy phần tử đầu Q
        thêm u vào cuối order

        với mỗi v trong Adj[u]:
            indegree[v] -= 1
            nếu indegree[v] = 0:
                thêm v vào Q

    nếu số phần tử của order khác |V|:
        trả về "Có chu trình; không tồn tại thứ tự tô-pô"

    trả về order
```

`Adj[u]` liệt kê các đỉnh đích của các cạnh xuất phát từ \(u\). Không cần xóa cạnh thật khỏi danh sách kề: giảm bộ đếm bậc vào mô phỏng việc xóa cạnh.

### 4.2. Theo dõi ví dụ

Bậc vào ban đầu là:

| Đỉnh | A | B | C | D | E | F |
|---|---:|---:|---:|---:|---:|---:|
| Bậc vào | 0 | 0 | 2 | 1 | 2 | 1 |

Giả sử hàng đợi ban đầu là `[A, B]`, và khi xử lý B, danh sách kề xét C trước D:

| Đỉnh vừa lấy | Cập nhật bậc vào | Hàng đợi sau cập nhật | Kết quả hiện tại |
|---|---|---|---|
| A | C: 2 → 1 | `[B]` | A |
| B | C: 1 → 0; D: 1 → 0 | `[C, D]` | A, B |
| C | E: 2 → 1 | `[D]` | A, B, C |
| D | E: 1 → 0 | `[E]` | A, B, C, D |
| E | F: 1 → 0 | `[F]` | A, B, C, D, E |
| F | Không có cạnh đi ra | `[]` | A, B, C, D, E, F |

C chỉ trở nên sẵn sàng sau khi **cả A và B** đã được xử lý. Chỉ thấy một tiền nhiệm hoàn thành là chưa đủ.

### 4.3. Bất biến và tính đúng đắn

Bất biến quan trọng là:

> Với mỗi đỉnh chưa được đưa vào kết quả, `indegree[v]` bằng số cạnh đi vào nó từ các đỉnh chưa được đưa vào kết quả.

Bất biến đúng sau bước khởi tạo. Khi lấy \(u\), thuật toán giảm đúng một lần bộ đếm cho mỗi cạnh \(u\to v\), nên bất biến tiếp tục đúng.

Vì vậy, một đỉnh chỉ được lấy khi tất cả tiền nhiệm trực tiếp của nó đã xuất hiện trong kết quả. Mọi cạnh đều được tôn trọng. Nếu lấy đủ \(|V|\) đỉnh thì kết quả là một thứ tự tô-pô.

Nếu hàng đợi rỗng trong khi còn đỉnh, đồ thị còn lại không có đỉnh nguồn. Theo lập luận ở phần trước, đồ thị còn lại chứa chu trình. Thuật toán vì thế phát hiện được trường hợp không có lời giải.

### 4.4. Phần còn lại sau thất bại không chỉ gồm đỉnh trên chu trình

Xét:

```text
A → B → C → B
        C → D
```

Sau khi lấy A, các đỉnh B và C vẫn giữ nhau bằng chu trình; D cũng không thể được lấy vì còn phụ thuộc C. Tập đỉnh chưa xử lý là `{B, C, D}`, nhưng D không nằm trên chu trình nào trong ví dụ này.

Do đó, danh sách chưa xử lý chỉ cho biết những đỉnh bị chặn. Muốn chỉ rõ một chu trình để chẩn đoán lỗi phụ thuộc, cần bổ sung cách truy vết chu trình, chẳng hạn DFS với ba trạng thái.

### 4.5. Độ phức tạp

Với \(n=|V|\), \(m=|E|\) và biểu diễn bằng danh sách kề:

- Khởi tạo các bộ đếm và hàng đợi tốn \(O(n+m)\).
- Mỗi đỉnh được thêm và lấy khỏi hàng đợi nhiều nhất một lần.
- Mỗi cạnh được xét một lần trong vòng lặp xử lý.

Tổng thời gian là **\(O(n+m)\)**. Bộ nhớ phụ là \(O(n)\), ngoài dữ liệu đồ thị; nếu tính cả danh sách kề, tổng bộ nhớ là \(O(n+m)\).

Nếu cần luôn chọn đỉnh có tên hoặc mã nhỏ nhất trong số các đỉnh đang sẵn sàng, có thể thay hàng đợi bằng hàng đợi ưu tiên. Khi đó, thời gian là \(O(m+n\log n)\) với heap nhị phân. Đây là lựa chọn để kết quả có quy tắc ổn định, không phải điều kiện cần của thứ tự tô-pô.

## 5. Tạo thứ tự tô-pô bằng DFS

DFS cung cấp một cách tiếp cận khác. Với mỗi đỉnh, lưu một trong ba trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Trắng | Chưa bắt đầu thăm |
| Xám | Đang nằm trên chuỗi lời gọi DFS chưa hoàn tất |
| Đen | Đã xét xong tất cả cạnh đi ra |

Khi hoàn tất xử lý một đỉnh, thêm nó vào dãy `finished`. Nếu không phát hiện chu trình, đảo ngược dãy này để thu được thứ tự tô-pô.

```text
DFS(u):
    color[u] = XAM

    với mỗi v trong Adj[u]:
        nếu color[v] = XAM:
            báo có chu trình và dừng thuật toán
        nếu color[v] = TRANG:
            DFS(v)

    color[u] = DEN
    thêm u vào cuối finished

khởi tạo mọi đỉnh có màu TRANG
finished = dãy rỗng

với mỗi u trong V:
    nếu color[u] = TRANG:
        DFS(u)

nếu không có chu trình:
    trả về dãy đảo ngược của finished
```

### 5.1. Vì sao phải đảo thứ tự hoàn tất?

Xét cạnh \(u\to v\) trong một đồ thị không có chu trình:

- Nếu \(v\) còn trắng khi xét cạnh, DFS phải hoàn tất \(v\) trước khi hoàn tất \(u\).
- Nếu \(v\) đã đen, \(v\) cũng đã hoàn tất trước \(u\).
- \(v\) không thể xám, vì khi đó \(v\) là tổ tiên còn hoạt động của \(u\). Đường đi DFS từ \(v\) tới \(u\), cộng cạnh \(u\to v\), tạo thành chu trình.

Vậy thời điểm hoàn tất của \(u\) luôn lớn hơn của \(v\). Sắp theo thời điểm hoàn tất giảm dần đặt \(u\) trước \(v\), đúng yêu cầu.

### 5.2. Những chi tiết dễ nhầm

Chỉ dùng cờ “đã thăm” là chưa đủ để phát hiện chu trình có hướng. Cạnh đến một đỉnh đã hoàn tất có thể hoàn toàn hợp lệ; điều cần phát hiện là cạnh đến đỉnh đang xám.

Ngoài ra, phải bắt đầu DFS từ mọi đỉnh còn trắng. Một lần DFS từ một đỉnh bất kỳ có thể bỏ sót thành phần khác, kể cả một chu trình trong thành phần đó.

DFS cũng đạt \(O(n+m)\) thời gian với danh sách kề. Chuỗi lời gọi có thể dài \(O(n)\); khi triển khai với đồ thị lớn, có thể cần dùng ngăn xếp tường minh để tránh giới hạn ngăn xếp của môi trường chạy.

## 6. Khi nào thứ tự tô-pô là duy nhất?

Một DAG có thể có một hoặc nhiều thứ tự tô-pô. Trong thuật toán Kahn:

- Nếu tại mỗi bước, trước khi lấy đỉnh, chỉ có đúng một đỉnh sẵn sàng, toàn bộ thứ tự bị xác định bắt buộc.
- Nếu có bước xuất hiện ít nhất hai đỉnh sẵn sàng, có ít nhất hai thứ tự tô-pô khác nhau.

Để thấy ý thứ hai, gọi hai đỉnh sẵn sàng là \(u\) và \(v\). Trong đồ thị còn lại, cả hai đều có bậc vào bằng 0 nên không có cạnh giữa chúng. Ta có thể lấy \(u\) rồi \(v\), hoặc lấy \(v\) rồi \(u\). Sau khi xóa cả hai, đồ thị còn lại giống nhau và vẫn là DAG, nên đều có thể hoàn tất phần sau. Hai dãy kết quả khác nhau ở thứ tự của \(u\) và \(v\).

Ví dụ:

```text
A → B → C
```

chỉ có thứ tự `A, B, C`. Ngược lại:

```text
A → C
B → C
```

có hai thứ tự `A, B, C` và `B, A, C`.

Nhận xét này cũng cho thấy việc một lần chạy trả về một dãy xác định chưa chứng minh tính duy nhất: hàng đợi hoặc thứ tự duyệt danh sách kề có thể đã ngầm chọn một trong nhiều lời giải.

## 7. Liên hệ với quan hệ thứ tự bộ phận

Trên tập đỉnh của DAG, định nghĩa:

\[
u\preceq v
\iff
u=v\text{ hoặc tồn tại đường đi có hướng từ }u\text{ đến }v.
\]

Quan hệ này là một **thứ tự bộ phận**:

- **Phản xạ:** \(u\preceq u\) nhờ trường hợp \(u=v\).
- **Bắc cầu:** nếu đi được từ \(u\) tới \(v\), rồi từ \(v\) tới \(w\), thì đi được từ \(u\) tới \(w\).
- **Phản đối xứng:** nếu hai đỉnh khác nhau đi được đến nhau thì sẽ tồn tại chu trình có hướng, trái với giả thiết DAG.

Hai đỉnh có thể không so sánh được theo \(\preceq\). Chẳng hạn A và B trong ví dụ quy trình không có đường đi theo cả hai chiều.

Thứ tự tô-pô là một **mở rộng tuyến tính** của thứ tự bộ phận này: nó xếp tất cả các đỉnh thành một dãy nhưng vẫn giữ mọi quan hệ “phải đứng trước” đã có. Nếu có đường đi

\[
u=x_0\to x_1\to\cdots\to x_k=v,
\]

thì việc tôn trọng từng cạnh kéo theo \(\operatorname{pos}(u)<\operatorname{pos}(v)\). Vì thế, kiểm tra các cạnh trực tiếp là đủ; không cần bổ sung mọi cạnh biểu diễn phụ thuộc gián tiếp.

Một thứ tự tô-pô đặt \(u\) trước \(v\) chưa đủ để kết luận có đường đi từ \(u\) tới \(v\). Thứ tự toàn phần còn phải quyết định cách đặt những cặp vốn không so sánh được.

## 8. Dùng thứ tự tô-pô để tính trên mạng

Lợi ích của thứ tự tô-pô không dừng ở việc in ra một danh sách. Nó bảo đảm rằng khi xử lý một đỉnh, mọi giá trị từ các đỉnh tiền nhiệm đã được tính xong. Đây là cấu trúc tự nhiên cho quy hoạch động trên DAG.

### 8.1. Thời điểm hoàn tất sớm nhất

Giả sử mỗi công việc \(v\) có thời lượng \(d(v)\ge 0\), tất cả có thể bắt đầu từ thời điểm 0, và có đủ tài nguyên để thực hiện song song mọi công việc đã sẵn sàng. Đặt:

- \(ES(v)\): thời điểm bắt đầu sớm nhất;
- \(EF(v)\): thời điểm kết thúc sớm nhất.

Khi đó:

\[
ES(v)=
\begin{cases}
0,&\text{nếu }v\text{ không có tiền nhiệm},\\
\max\limits_{u\to v}EF(u),&\text{ngược lại},
\end{cases}
\]

\[
EF(v)=ES(v)+d(v).
\]

Duyệt theo một thứ tự tô-pô cho phép tính công thức này trong một lượt. Với các thời lượng sau:

| Công việc | Thời lượng | Bắt đầu sớm nhất | Kết thúc sớm nhất |
|---|---:|---:|---:|
| A | 2 | 0 | 2 |
| B | 3 | 0 | 3 |
| C | 4 | 3 | 7 |
| D | 2 | 3 | 5 |
| E | 1 | 7 | 8 |
| F | 2 | 8 | 10 |

C bắt đầu ở thời điểm \(\max(2,3)=3\), còn E bắt đầu ở thời điểm \(\max(7,5)=7\). Tổng thời gian hoàn tất là 10, bằng tổng thời lượng trên đường phụ thuộc \(B\to C\to E\to F\). Đây là một **đường găng** của mạng: sự chậm trễ trên đường này có thể làm chậm thời điểm kết thúc toàn bộ quy trình.

Thứ tự tô-pô chỉ giải quyết ràng buộc trước sau. Nếu chỉ có một máy thực hiện các công việc, hoặc hai công việc tranh chấp cùng tài nguyên, bài toán lập lịch còn có thêm ràng buộc mà mô hình trên chưa biểu diễn.

### 8.2. Đường đi ngắn nhất và dài nhất từ một nguồn

Với DAG có trọng số cạnh \(w(u,v)\), chọn nguồn \(s\). Để tìm khoảng cách ngắn nhất:

1. Khởi tạo \(dist[s]=0\), các đỉnh khác bằng \(+\infty\).
2. Duyệt các đỉnh theo thứ tự tô-pô.
3. Với mỗi cạnh \(u\to v\), nếu \(u\) đạt được từ \(s\), cập nhật:

\[
dist[v]\leftarrow\min\{dist[v],\ dist[u]+w(u,v)\}.
\]

Mọi đường tới \(v\) đều đi qua một tiền nhiệm đứng trước \(v\), nên khi đến lượt \(v\), các ứng viên đã được xét đầy đủ. Phương pháp vẫn đúng khi có trọng số âm, vì DAG không có chu trình để lặp vô hạn.

Để tìm đường dài nhất từ \(s\), khởi tạo các đỉnh khác bằng \(-\infty\) và thay `min` bằng `max`. Cần bỏ qua đỉnh chưa đạt được từ \(s\) trước khi thực hiện phép cộng.

Sau khi có thứ tự tô-pô, cả hai phép tính đều tốn \(O(n+m)\). Đây là lợi thế của cấu trúc không chu trình; không thể suy rộng thuật toán đường dài nhất này sang mọi đồ thị có hướng.

## 9. Những lỗi mô hình hóa và triển khai thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Đảo chiều cạnh phụ thuộc | Thu được thứ tự xử lý ngược với nghiệp vụ | Viết rõ ý nghĩa của \(u\to v\) trước khi tạo đồ thị |
| Chỉ lưu những đỉnh có cạnh đi ra | Bỏ sót đỉnh đích và đỉnh cô lập | Khai báo đầy đủ tập \(V\) |
| Thêm một đỉnh vào hàng đợi khi mới hoàn thành một tiền nhiệm | Xử lý đỉnh quá sớm | Chỉ thêm khi bậc vào còn lại bằng 0 |
| Không so sánh độ dài kết quả với \(|V|\) | Chấp nhận một phần kết quả dù có chu trình | Kiểm tra đã lấy đủ mọi đỉnh |
| Chỉ dùng cờ đã thăm trong DFS | Nhầm cạnh đến đỉnh đã hoàn tất với cạnh tạo chu trình | Phân biệt trắng, xám và đen |
| Cho rằng mọi đỉnh còn lại đều nằm trên chu trình | Báo sai vị trí lỗi | Phân biệt đỉnh trên chu trình với đỉnh bị chu trình chặn |
| Dùng thứ tự tô-pô như một lịch có thời gian | Bỏ qua thời lượng và giới hạn tài nguyên | Bổ sung mô hình thời gian, tài nguyên phù hợp |

Nếu dữ liệu cho phép cạnh lặp, cách đếm và giảm bậc vào phải nhất quán. Hoặc loại cạnh trùng trước khi tính, hoặc đếm từng bản sao và giảm đúng từng bản sao khi duyệt. Một cạnh tự nối \(v\to v\) chính là chu trình độ dài 1 và phải làm cho việc sắp xếp thất bại.

Không nên tự ý bỏ cạnh để “sửa” một chu trình phụ thuộc. Việc bỏ cạnh thay đổi bài toán; cần xác định ràng buộc nào bị nhập sai hoặc thiết kế nào phải được điều chỉnh.

## 10. Bài tập tự kiểm tra

### Bài 1: Tạo một thứ tự hợp lệ

Cho:

\[
V=\{P,Q,R,S,T\},\qquad
E=\{P\to R,\ Q\to R,\ R\to S\}.
\]

Hãy tìm một thứ tự tô-pô và giải thích vị trí của T.

**Gợi ý lời giải:** `P, Q, R, S, T` hợp lệ. T là đỉnh cô lập nên có thể được chèn ở bất kỳ vị trí nào. Ví dụ `T, Q, P, R, S` cũng hợp lệ. R phải đứng sau cả P và Q, còn S phải đứng sau R.

### Bài 2: Phát hiện chu trình

Thêm cạnh \(S\to Q\) vào đồ thị của Bài 1. Có còn thứ tự tô-pô không?

**Lời giải:** Không, vì có chu trình \(Q\to R\to S\to Q\). Dù P và T có thể được xử lý, Kahn sẽ không lấy đủ mọi đỉnh.

### Bài 3: Xác định tính duy nhất

Cho các cạnh \(X\to Y\), \(Y\to Z\), \(X\to Z\). Thứ tự tô-pô có duy nhất không? Nếu bỏ cạnh \(Y\to Z\) thì sao?

**Lời giải:** Ban đầu, thứ tự duy nhất là `X, Y, Z`. Sau khi bỏ \(Y\to Z\), cả Y và Z đều sẵn sàng ngay sau X, nên có hai thứ tự `X, Y, Z` và `X, Z, Y`.

### Bài 4: Kiểm tra một dãy có sẵn

Cho đồ thị và một dãy được cho là thứ tự tô-pô. Có nhất thiết phải chạy Kahn hoặc DFS để kiểm tra dãy đó không?

**Lời giải:** Không. Trước hết kiểm tra dãy có đúng mọi đỉnh, không thiếu và không lặp. Sau đó xây dựng bảng `pos` và kiểm tra \(pos[u]<pos[v]\) cho từng cạnh \(u\to v\). Với cấu trúc tra cứu phù hợp, việc kiểm tra mất \(O(n+m)\) thời gian.

### Bài 5: Tính giá trị theo phụ thuộc

Trong mạng công việc A đến F, nếu thời lượng D tăng từ 2 lên 6, thời điểm hoàn tất sớm nhất của F thay đổi thế nào?

**Lời giải:** B vẫn hoàn tất ở thời điểm 3, nên D hoàn tất ở thời điểm 9. E phải chờ cả C và D, bắt đầu tại \(\max(7,9)=9\), hoàn tất tại 10. F hoàn tất tại 12. Đường chi phối thời gian hoàn tất lúc này là \(B\to D\to E\to F\).

## 11. Các điểm cần ghi nhớ

DAG mô hình hóa các ràng buộc có hướng không quay vòng. Thứ tự tô-pô đưa mọi đỉnh vào một dãy sao cho tất cả cạnh đều hướng về phía sau trong dãy đó, và một thứ tự như vậy tồn tại đúng khi đồ thị không có chu trình có hướng.

Kahn thực hiện quá trình chọn đỉnh nguồn; DFS sử dụng thứ tự hoàn tất đảo ngược và phải phát hiện cạnh quay về đỉnh đang hoạt động. Cả hai đều chạy trong \(O(|V|+|E|)\) với danh sách kề.

Khi một thứ tự tô-pô đã có, các phép tính phụ thuộc có thể được thực hiện theo đúng trình tự: mọi tiền nhiệm được giải quyết trước khi tính đỉnh hiện tại. Điều này kết nối quan hệ thứ tự bộ phận, chứng minh bằng bất biến và quy nạp, cùng các thuật toán trên đường đi và mạng công việc.