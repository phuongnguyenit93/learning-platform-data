# Tính đơn điệu và điều kiện hội tụ trong mô hình phù hợp

Trong dataflow, một toán tử thường nhận dữ liệu hoặc trạng thái hiện tại, tính ra thông tin mới rồi chuyển kết quả tới các toán tử phụ thuộc. Với pipeline có vòng lặp, nhiều worker hoặc cập nhật gia tăng, một câu hỏi quan trọng xuất hiện: **khi nào thông tin mới chỉ bổ sung kết quả, khi nào nó có thể làm thay đổi hoặc rút lại kết quả cũ, và điều kiện nào bảo đảm quá trình tính toán cuối cùng ổn định?**

Tính đơn điệu (monotonicity) mô tả cách kết quả thay đổi khi thông tin đầu vào tăng lên theo một thứ tự đã định nghĩa. Trong các mô hình phù hợp, toán tử đơn điệu kết hợp với miền trạng thái có cấu trúc thứ tự và lịch thực thi công bằng cho phép tính toán lặp tiến tới một điểm cố định (fixed point). Nếu miền trạng thái có chiều cao hữu hạn, quá trình lặp có thể dừng sau hữu hạn lần cập nhật. Với miền vô hạn hoặc dữ liệu thay đổi liên tục, cần thêm điều kiện hội tụ, giới hạn, xấp xỉ hoặc chính sách kết thúc.

Bài thuộc chương **Tính toán gia tăng** của module DATAFLOW_PROGRAMMING. Nội dung trình bày partial order, lattice, monotone function, least fixed point, worklist, chu trình dataflow, hội tụ bất đồng bộ, giới hạn của phép phủ định và xóa dữ liệu, widening và ví dụ Java 17.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích tính đơn điệu dựa trên một quan hệ thứ tự phù hợp với thông tin của bài toán.
2. Phân biệt partial order, lattice, join và bottom element.
3. Mô tả cách lặp một hàm đơn điệu để tìm least fixed point.
4. Nêu điều kiện để quá trình lặp dừng hữu hạn hoặc hội tụ tới một giới hạn.
5. Thiết kế worklist để truyền các thay đổi qua đồ thị có chu trình.
6. Giải thích vì sao thứ tự cập nhật và lịch thực thi công bằng quan trọng với hội tụ.
7. Phân biệt phép tính đơn điệu với phép tính cần retraction, negation hoặc dữ liệu đã đóng.
8. Giải thích join-semilattice và cách hợp nhất cập nhật phân tán theo hướng hội tụ.
9. Nhận diện miền trạng thái có chuỗi tăng vô hạn và vai trò của widening.
10. Viết ví dụ Java 17 cho tính reachability theo fixed point và hợp nhất bộ đếm đơn điệu.

## 2. Thứ tự trên thông tin và tính đơn điệu

### 2.1. Quan hệ thứ tự không nhất thiết là thứ tự số học

Để nói một kết quả “tăng lên”, trước hết phải xác định **tăng theo nghĩa nào**. Với dữ liệu, thứ tự thường biểu diễn mức độ thông tin mà hệ thống đã biết.

Ví dụ, hai tập sự kiện:

- `A = {E1, E2}`
- `B = {E1, E2, E3}`

Nếu dùng quan hệ bao hàm tập hợp, ta có `A ⊆ B`: B chứa ít nhất toàn bộ thông tin của A và có thêm E3. Đây là một cách mô hình hóa trạng thái tăng thêm thông tin.

Một quan hệ `≤` trên tập S là partial order nếu thỏa ba tính chất:

1. **Phản xạ:** `a ≤ a`.
2. **Phản đối xứng:** nếu `a ≤ b` và `b ≤ a` thì `a = b`.
3. **Bắc cầu:** nếu `a ≤ b` và `b ≤ c` thì `a ≤ c`.

Partial order cho phép có hai trạng thái không so sánh được. Chẳng hạn `{E1}` và `{E2}` không chứa nhau; cả hai có thể cùng là thông tin riêng biệt và cần được hợp nhất.

### 2.2. Ví dụ về thứ tự thông tin

| Miền trạng thái | Quan hệ thứ tự | Ý nghĩa “lớn hơn” |
| --- | --- | --- |
| Tập sự kiện | Bao hàm `⊆` | Có thêm sự kiện |
| Tập node đã biết reachable | Bao hàm `⊆` | Biết thêm node có thể tới được |
| Bộ đếm tăng dần | `≤` theo giá trị | Số lượng đã quan sát tăng |
| Bản đồ key → tập fact | So sánh từng key bằng bao hàm | Có thêm fact cho một hoặc nhiều key |
| Lattice trạng thái phân tán | Quan hệ lattice | Trạng thái chứa ít nhất thông tin của trạng thái trước |

Không nên mặc định mọi giá trị lớn hơn về mặt số học đều có nghĩa là “nhiều thông tin hơn”. Ví dụ, số dư tài khoản giảm từ 100 xuống 50 là thay đổi nghiệp vụ, không phải mất thông tin. Cần định nghĩa thứ tự theo ngữ nghĩa của state.

### 2.3. Bottom, top và join

Trong một miền có cấu trúc lattice:

- `⊥` (bottom) là trạng thái ít thông tin nhất.
- `⊤` (top) là trạng thái chứa thông tin tối đa theo miền đã định nghĩa.
- `a ⊔ b` (join) là cận trên nhỏ nhất của a và b: trạng thái hợp nhất chứa thông tin của cả hai.

Với lattice là tập con của một tập vũ trụ:
- `⊥ = ∅`.
- `a ⊔ b = a ∪ b`.
- `⊤` là toàn bộ tập vũ trụ.

~~~mermaid
flowchart TD
    TOP["Top: {A, B, C}"]
    AB["{A, B}"]
    AC["{A, C}"]
    BC["{B, C}"]
    A["{A}"]
    B["{B}"]
    C["{C}"]
    BOT["Bottom: empty set"]
    BOT --> A
    BOT --> B
    BOT --> C
    A --> AB
    B --> AB
    A --> AC
    C --> AC
    B --> BC
    C --> BC
    AB --> TOP
    AC --> TOP
    BC --> TOP
~~~

Join hữu ích khi nhiều nhánh cùng tạo thông tin và cần hợp nhất mà không làm mất kết quả của nhánh khác.

## 3. Định nghĩa tính đơn điệu

Một hàm `f: S → S` là đơn điệu nếu:

\[
a \le b \Rightarrow f(a) \le f(b)
\]

Nói cách khác, nếu đầu vào có thêm thông tin theo quan hệ thứ tự đã chọn, đầu ra không được mất đi thông tin đã suy ra trước đó.

### 3.1. Ví dụ đơn điệu

Giả sử đầu vào là tập các cạnh của một đồ thị. Hàm `reachable(E)` trả về tập node có thể đi tới từ node A.

Khi thêm cạnh mới vào E, tập node reachable có thể tăng hoặc giữ nguyên; một node đã reachable không tự nhiên biến thành unreachable nếu cạnh cũ không bị xóa.

Do đó, với thứ tự bao hàm:

\[
E_1 \subseteq E_2
\Rightarrow
reachable(E_1) \subseteq reachable(E_2)
\]

Đây là phép tính đơn điệu trên dữ liệu cạnh chỉ được thêm.

### 3.2. Ví dụ không đơn điệu

Giả sử query trả về các khách hàng chưa có đơn hàng:

`Customers MINUS CustomersWithOrders`

Khi thêm một đơn hàng mới, khách hàng trước đó nằm trong kết quả có thể bị loại ra. Kết quả cũ không còn là tập con của kết quả mới. Với thứ tự bao hàm thông thường, phép tính này không đơn điệu.

Một ví dụ khác là top-3 sản phẩm bán chạy. Khi có sản phẩm mới vượt qua vị trí thứ ba, một sản phẩm cũ bị loại khỏi kết quả.

### 3.3. Đơn điệu phụ thuộc vào miền và thứ tự đã chọn

Cùng một phép toán có thể đơn điệu trong một mô hình và không đơn điệu trong mô hình khác. Ví dụ, phép `max` đơn điệu theo thứ tự số học thông thường vì khi tập đầu vào chỉ tăng, giá trị lớn nhất không giảm. Phép `min` lại không đơn điệu theo thứ tự số học đó, nhưng có thể được mô hình hóa bằng một thứ tự đảo chiều phù hợp.

Vì vậy, không thể kết luận “phép cộng đơn điệu” hay “phép trừ không đơn điệu” mà không nói rõ:
- Đối tượng nào được sắp thứ tự?
- Quan hệ `≤` biểu diễn điều gì?
- Đầu vào được phép thêm, sửa hay xóa?
- Kết quả được so sánh theo tập, giá trị, version hay mức thông tin?

## 4. Tính toán gia tăng và least fixed point

Trong một đồ thị dataflow có chu trình, một node có thể nhận kết quả từ node khác rồi cập nhật trạng thái của chính nó. Quá trình lặp tiếp tục cho tới khi không còn thay đổi cần truyền.

Cho hàm chuyển trạng thái `F` trên lattice L. Ta bắt đầu từ bottom và lặp:

\[
x_0 = \bot
\]

\[
x_{n+1} = F(x_n)
\]

Một trạng thái `x*` là fixed point nếu:

\[
F(x^*) = x^*
\]

**Least fixed point (LFP)** là fixed point nhỏ nhất theo quan hệ thứ tự; nó biểu diễn lượng thông tin tối thiểu cần có để thỏa toàn bộ các quy tắc suy luận.

### 4.1. Vì sao dãy lặp tăng dần?

Nếu bottom là phần tử nhỏ nhất, `x0 ≤ F(x0)` luôn đúng. Khi F đơn điệu, từ `xn ≤ xn+1` suy ra:

\[
F(x_n) \le F(x_{n+1})
\]

Tức là:

\[
x_{n+1} \le x_{n+2}
\]

Vì vậy, dãy lặp bắt đầu từ bottom là một chuỗi không giảm. Trong mô hình thông tin, mỗi bước bổ sung hoặc giữ nguyên kết quả đã biết.

### 4.2. Điều kiện dừng

Trong triển khai thực tế, thuật toán thường dừng khi:
- Không có state nào thay đổi sau một vòng xử lý.
- Worklist không còn node cần chạy.
- Không còn delta/fact mới cần truyền.
- Giá trị mới bằng giá trị cũ theo equality của miền trạng thái.

Dừng do “không có thay đổi” chỉ có ý nghĩa nếu mọi công việc cần thiết đã được xử lý và lịch thực thi bảo đảm không bỏ đói node.

### 4.3. Ví dụ đơn điệu chưa chắc dừng hữu hạn

Xét miền số tự nhiên và hàm:

\[
F(n) = n + 1
\]

F đơn điệu theo thứ tự số học, nhưng lặp từ 0 tạo ra `0, 1, 2, 3, ...`; không có fixed point hữu hạn và thuật toán không dừng.

Điều này cho thấy **tính đơn điệu không tự bảo đảm termination**. Cần thêm điều kiện về miền trạng thái hoặc quy tắc chuyển trạng thái.

## 5. Điều kiện hội tụ và termination

Có một số điều kiện phổ biến giúp chứng minh quá trình tính toán lặp ổn định.

### 5.1. Miền trạng thái có chiều cao hữu hạn

Một lattice có finite height nếu không tồn tại chuỗi tăng nghiêm ngặt vô hạn:

\[
x_0 < x_1 < x_2 < \dots
\]

Nếu:
- Miền trạng thái có chiều cao hữu hạn.
- F đơn điệu.
- Quá trình lặp bắt đầu từ bottom.
- Mỗi bước áp dụng F đúng theo mô hình.

Thì chuỗi tăng dần không thể tiếp tục mãi; cuối cùng sẽ đạt một trạng thái ổn định.

Ví dụ reachability trên đồ thị hữu hạn có V node: chỉ có hữu hạn cặp `(source, reachableNode)`. Mỗi cặp chỉ được thêm một lần, nên số fact mới bị giới hạn.

### 5.2. Miền vô hạn nhưng có giới hạn trên

Một miền có thể có vô hạn phần tử nhưng dãy cập nhật vẫn có thể hội tụ nếu có giới hạn trên và điều kiện thích hợp. Trong các mô hình miền đầy đủ (complete partial order), khái niệm continuity giúp bảo đảm kết quả của phép lặp có quan hệ với giới hạn của chuỗi xấp xỉ.

Định lý Kleene cho biết với một hàm omega-continuous trên một CPO có bottom, least fixed point có thể thu được bằng supremum của các lần lặp từ bottom:

\[
lfp(F) = \bigsqcup_{n \ge 0} F^n(\bot)
\]

Supremum là cận trên nhỏ nhất của toàn bộ chuỗi xấp xỉ. Trong thực thi, chuỗi có thể tiến tới giới hạn mà không đạt đúng giá trị cuối sau hữu hạn bước.

### 5.3. Phân biệt hội tụ toán học và dừng thực thi

| Khái niệm | Ý nghĩa |
| --- | --- |
| Fixed point | Áp dụng hàm chuyển trạng thái không làm thay đổi state |
| Finite termination | Thuật toán đạt điều kiện dừng sau hữu hạn bước |
| Convergence | Dãy trạng thái tiến tới một giới hạn |
| Quiescence | Không còn công việc đang chạy hoặc đang chờ trong mô hình runtime |
| Deadlock | Các tác vụ không tiến triển vì đang chờ điều kiện không thể thỏa |
| Timeout | Hết thời gian chờ; không chứng minh đã hội tụ |

Ví dụ phép lặp số thực có thể tiến gần fixed point với sai số ngày càng nhỏ nhưng không bao giờ bằng chính xác trong số bước hữu hạn. Hệ thống số thường dùng epsilon:

\[
|x_{n+1} - x_n| < \varepsilon
\]

Đây là tiêu chí dừng xấp xỉ. Cần chọn epsilon theo sai số nghiệp vụ cho phép; không nên coi nó là bằng chứng state đã đạt fixed point chính xác.

## 6. Worklist và truyền thay đổi trong đồ thị có chu trình

Một cách triển khai phổ biến là worklist: chỉ đưa node vào hàng đợi khi input của nó thay đổi. Khi node chạy, nó tính delta và truyền thông tin mới tới successor.

~~~mermaid
flowchart TD
    I["Initial facts"] --> Q["Worklist"]
    Q --> N["Evaluate one node"]
    N --> D{"Did output change?"}
    D -->|"No"| Q
    D -->|"Yes"| S["Propagate delta to successors"]
    S --> Q
    Q --> E{"Worklist empty?"}
    E -->|"No"| N
    E -->|"Yes"| F["Fixed point reached"]
~~~

Quy trình tổng quát:

1. Khởi tạo state với bottom hoặc các fact ban đầu.
2. Đưa node chịu ảnh hưởng của input ban đầu vào worklist.
3. Lấy một node ra và đánh giá hàm chuyển trạng thái.
4. Nếu output thay đổi, cập nhật state và đưa successor vào worklist.
5. Tiếp tục đến khi worklist rỗng.

### 6.1. Vì sao không cần chạy lại toàn graph?

Nếu một node không nhận thêm thông tin, việc chạy lại node đó có thể không tạo kết quả mới. Worklist chỉ đánh thức các node bị ảnh hưởng, nhờ đó tránh quét lại toàn bộ graph ở mỗi vòng.

Đây là nền tảng của nhiều thuật toán dataflow analysis, dependency propagation và incremental computation.

### 6.2. Chu trình không nhất thiết gây vô hạn

Một chu trình A → B → C → A có thể hội tụ nếu:
- Các cập nhật chỉ tăng theo một lattice.
- Mỗi node chỉ bổ sung thông tin hữu hạn.
- Không có rule tạo thông tin mới vô hạn.
- Worklist xử lý công bằng.

Ví dụ truyền tập node reachable qua chu trình sẽ dừng khi mọi node reachable đã được thêm. Nếu operator tạo số mới tăng mãi hoặc liên tục sinh event mới, chu trình có thể không dừng.

## 7. Ví dụ Datalog: truy vấn đệ quy đơn điệu

Giả sử có các fact cạnh của đồ thị:

~~~text
edge(A, B)
edge(B, C)
edge(C, D)
~~~

Ta định nghĩa quan hệ reachable:

~~~text
reachable(x, y) :- edge(x, y).
reachable(x, z) :- reachable(x, y), edge(y, z).
~~~

Rule thứ nhất tạo reachable trực tiếp. Rule thứ hai mở rộng quan hệ bằng cách nối một đường đi đã biết với một cạnh tiếp theo.

Khi thêm cạnh mới, hệ thống có thể suy ra thêm reachable fact. Nếu dữ liệu chỉ được bổ sung và không xóa, tập reachable tăng theo bao hàm. Việc đánh giá lặp các rule tới khi không có fact mới sẽ tạo least fixed point.

~~~mermaid
flowchart LR
    E["edge facts"] --> R["Reachability rules"]
    R --> F["reachable facts"]
    F --> R
    F --> O["Query result"]
~~~

### 7.1. Tính đơn điệu của truy vấn

Nếu input edge relation tăng theo bao hàm, output reachable relation cũng tăng hoặc giữ nguyên. Một kết quả đã suy ra vẫn đúng khi có thêm cạnh; cạnh mới có thể tạo thêm đường đi.

Tuy nhiên, nếu truy vấn có phủ định như “node không có đường tới D”, thêm cạnh mới có thể làm node đó không còn thỏa điều kiện. Truy vấn có negation thường cần biết input đã đầy đủ tới một ranh giới nào đó hoặc cần hỗ trợ retraction.

## 8. Hội tụ bất đồng bộ và hợp nhất phân tán

Trong hệ thống phân tán, nhiều replica có thể nhận cập nhật ở thời điểm và thứ tự khác nhau. Nếu cập nhật được mô hình hóa bằng join trên một join-semilattice, các replica có thể hợp nhất state mà không phụ thuộc thứ tự nhận, miễn là đáp ứng điều kiện giao nhận.

Một phép join tốt có ba tính chất:

- **Giao hoán:** `a ⊔ b = b ⊔ a`.
- **Kết hợp:** `(a ⊔ b) ⊔ c = a ⊔ (b ⊔ c)`.
- **Lũy đẳng:** `a ⊔ a = a`.

Nhờ lũy đẳng, gửi lại cùng một cập nhật không làm state thay đổi thêm. Nhờ giao hoán và kết hợp, các replica có thể nhận cập nhật theo thứ tự khác nhau rồi vẫn hội tụ về cùng kết quả join.

### 8.1. Điều kiện hội tụ trong thực thi phân tán

Một mô hình hội tụ bất đồng bộ thường cần:

1. State có quan hệ thứ tự và join được định nghĩa.
2. Mỗi cập nhật chỉ làm state tiến lên theo thứ tự đó.
3. Các replica hợp nhất bằng join, không ghi đè tùy tiện bằng bản cũ.
4. Cập nhật được truyền tới các replica liên quan cuối cùng (eventual delivery).
5. Scheduler công bằng: công việc đang chờ không bị bỏ đói mãi.
6. Có giới hạn về số cập nhật hoặc miền state có điều kiện hội tụ phù hợp.
7. Không có thao tác ngoài mô hình làm xóa hoặc đảo ngược thông tin mà không được biểu diễn.

Đây là cơ sở của nhiều cấu trúc dữ liệu replicated CRDT dạng state-based. Lưu ý, hội tụ của state không tự bảo đảm side effect bên ngoài được thực hiện đúng một lần; email, thanh toán hoặc ghi database vẫn cần idempotency và transaction phù hợp.

### 8.2. Ví dụ join-semilattice cho bộ đếm tăng

Một G-Counter lưu một component cho mỗi replica. Replica chỉ tăng component do mình sở hữu; merge lấy giá trị lớn nhất theo từng component; giá trị tổng là tổng các component.

~~~java
import java.util.HashMap;
import java.util.Map;

public record GCounter(Map<String, Long> components) {
    public GCounter {
        components = Map.copyOf(components);
    }

    public GCounter increment(String replicaId) {
        Map<String, Long> next = new HashMap<>(components);
        next.merge(replicaId, 1L, Long::sum);
        return new GCounter(next);
    }

    public GCounter merge(GCounter other) {
        Map<String, Long> merged = new HashMap<>(components);
        other.components().forEach((replica, value) ->
            merged.merge(replica, value, Math::max)
        );
        return new GCounter(merged);
    }

    public long value() {
        return components.values().stream()
            .mapToLong(Long::longValue)
            .sum();
    }

    public static void main(String[] args) {
        GCounter replicaA = new GCounter(Map.of())
            .increment("A")
            .increment("A");

        GCounter replicaB = new GCounter(Map.of())
            .increment("B");

        GCounter merged = replicaA.merge(replicaB);

        System.out.println(merged.value()); // 3
        System.out.println(merged.merge(replicaA).value()); // 3
    }
}
~~~

Nếu replica A và B nhận state của nhau, merge cho kết quả tổng 3. Merge lần nữa không làm tăng tổng, vì phép max theo component là idempotent.

**Giả định quan trọng:** mỗi replica ID có một writer logic duy nhất, hoặc các writer dùng component ID riêng. Nếu hai process độc lập cùng tăng component `A` từ cùng một bản cũ rồi merge bằng max, một lần tăng có thể bị mất. Hệ thống thực tế cần định danh component/actor phù hợp và cơ chế lưu trữ bền vững.

## 9. Khi phép tính không đơn điệu

Không phải mọi bài toán đều có thể biểu diễn bằng cập nhật chỉ thêm thông tin.

### 9.1. Negation và absence

Truy vấn “khách hàng chưa có đơn hàng” phụ thuộc vào việc không tồn tại một fact. Khi đơn hàng mới xuất hiện, kết quả trước đó phải bị rút lại.

Muốn xử lý chính xác, hệ thống thường cần:
- Chờ nguồn hoặc partition được đánh dấu hoàn tất trong một epoch/window.
- Dùng watermark/frontier để xác định phạm vi dữ liệu đã đủ tiến triển.
- Phát retraction/correction khi fact cũ không còn đúng.
- Tính lại phần kết quả bị ảnh hưởng.

### 9.2. Retraction và dữ liệu bị xóa

Nếu nguồn cho phép xóa hoặc sửa event, trạng thái không chỉ tăng. Một mô hình incremental có thể biểu diễn thay đổi bằng delta dương/âm, ví dụ `+1` khi thêm và `-1` khi xóa.

Cách này cho phép cập nhật gia tăng, nhưng không còn đơn điệu theo lattice tập hợp chỉ thêm. Hệ thống phải quản lý version, thứ tự, duplicate và đảm bảo tổng delta nhất quán.

### 9.3. Count, min, max và top-k

- **Count trên append-only input:** số đếm không giảm, có thể đơn điệu theo thứ tự số học. Nhưng kết quả cuối chỉ được chốt khi biết phạm vi input đã hoàn tất.
- **Count có delete/correction:** số đếm có thể giảm, nên không đơn điệu theo thứ tự số học thông thường.
- **Max trên append-only input:** giá trị max không giảm.
- **Min trên append-only input:** giá trị min không tăng theo thứ tự số học thông thường.
- **Top-k:** một phần tử mới có thể đẩy phần tử cũ ra khỏi tập kết quả; query top-k không đơn điệu theo bao hàm tập hợp.

Điều quan trọng là phân biệt “giá trị hiện tại có thể tính gia tăng” với “mọi kết quả đã phát đều bất biến”. Một phép tổng hợp có thể cập nhật nhanh nhưng vẫn cần correction hoặc chờ ranh giới hoàn tất để xác nhận kết quả cuối.

## 10. Xử lý mô hình có chuỗi tăng vô hạn

Với miền trạng thái có chiều cao vô hạn, thuật toán lặp đơn điệu có thể tiếp tục mãi. Một kỹ thuật trong phân tích tĩnh là **widening**: thay chuỗi tăng chi tiết bằng một xấp xỉ lớn hơn để đạt ổn định sau hữu hạn bước.

Ví dụ phân tích khoảng giá trị của biến:
- Ban đầu: `[0, 0]`.
- Sau một vòng: `[0, 1]`.
- Tiếp theo: `[0, 2]`.
- Sau nhiều vòng: `[0, 3]`, `[0, 4]`, ...

Nếu vòng lặp có thể tăng không giới hạn, widening có thể nâng cận trên lên `+∞` thay vì tiếp tục mở rộng từng số.

~~~text
Exact ascending sequence:
[0, 0] → [0, 1] → [0, 2] → [0, 3] → ...

After widening:
[0, 0] → [0, 1] → [0, +∞] → stable
~~~

Widening giúp termination nhưng có thể mất độ chính xác. **Narrowing** đôi khi được áp dụng sau đó để tinh chỉnh xấp xỉ, nhưng vẫn phải giữ tính an toàn của kết quả phân tích.

### 10.1. Chọn kỹ thuật theo mục tiêu

| Mục tiêu | Kỹ thuật |
| --- | --- |
| Muốn kết quả chính xác trên miền hữu hạn | Worklist tới khi không còn thay đổi |
| Miền vô hạn nhưng có supremum và continuity | Lặp tới giới hạn theo semantics mô hình |
| Cần dừng hữu hạn trong phân tích tĩnh | Widening, có thể kết hợp narrowing |
| Cần dừng theo thời gian thực | Deadline/iteration cap, chấp nhận kết quả gần đúng hoặc incomplete rõ ràng |
| Dữ liệu đến liên tục không có điểm cuối | Phát kết quả gia tăng; không chờ fixed point toàn cục nếu nguồn vẫn sinh thông tin |

Không nên gọi timeout là hội tụ. Nếu dừng do iteration cap hoặc deadline, cần đánh dấu kết quả là xấp xỉ/chưa hoàn tất.

## 11. Java 17: tìm reachability bằng worklist tới fixed point

Ví dụ sau tính tập node reachable từ một node nguồn. Mỗi node giữ tập nguồn có thể đi tới nó. Khi một node có thêm fact, các fact đó được truyền sang successor. Vì graph hữu hạn và fact chỉ được thêm, quá trình đạt fixed point.

~~~java
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class MonotoneReachability {
    static Map<String, Set<String>> solve(
            Set<String> nodes,
            Map<String, Set<String>> edges,
            String source) {
        Map<String, Set<String>> facts = new HashMap<>();

        for (String node : nodes) {
            facts.put(node, new HashSet<>());
        }

        if (!facts.containsKey(source)) {
            throw new IllegalArgumentException("Unknown source: " + source);
        }

        ArrayDeque<String> worklist = new ArrayDeque<>();
        facts.get(source).add(source);
        worklist.addLast(source);

        while (!worklist.isEmpty()) {
            String current = worklist.removeFirst();
            Set<String> currentFacts = Set.copyOf(facts.get(current));

            for (String next : edges.getOrDefault(current, Set.of())) {
                Set<String> nextFacts = facts.get(next);
                if (nextFacts == null) {
                    throw new IllegalArgumentException("Unknown node: " + next);
                }

                if (nextFacts.addAll(currentFacts)) {
                    worklist.addLast(next);
                }
            }
        }

        Map<String, Set<String>> result = new HashMap<>();
        facts.forEach((node, origins) ->
            result.put(node, Set.copyOf(origins))
        );
        return Map.copyOf(result);
    }

    public static void main(String[] args) {
        Set<String> nodes = Set.of("A", "B", "C", "D", "E");
        Map<String, Set<String>> edges = Map.of(
            "A", Set.of("B"),
            "B", Set.of("C"),
            "C", Set.of("A", "D"),
            "D", Set.of(),
            "E", Set.of()
        );

        Map<String, Set<String>> facts = solve(nodes, edges, "A");

        Set<String> reachable = new TreeSet<>();
        facts.forEach((node, origins) -> {
            if (origins.contains("A")) {
                reachable.add(node);
            }
        });

        System.out.println(reachable); // [A, B, C, D]
    }
}
~~~

### 11.1. Vì sao thuật toán dừng?

- Mỗi fact có dạng `(origin, node)`.
- Với một nguồn cố định, mỗi node chỉ có thể nhận fact A tối đa một lần.
- Có hữu hạn node và cạnh.
- Worklist chỉ được bổ sung khi một tập fact tăng thực sự.
- Khi không còn fact mới, worklist rỗng và graph đã đạt fixed point.

Trong ví dụ, chu trình `A → B → C → A` không làm thuật toán chạy vô hạn vì việc thêm lại fact A vào tập của A không thay đổi state.

### 11.2. Mở rộng sang nhiều nguồn

Có thể khởi tạo nhiều origin trong các node khác nhau. Mỗi node lưu tập nguồn có thể tới nó; thuật toán truyền tập này qua cạnh cho đến khi không có thay đổi. Kết quả là quan hệ reachability cho tất cả cặp node, với số fact tối đa là `|V| × |V|`.

## 12. Các điều kiện thực thi cần có để hội tụ

Một hàm đơn điệu và miền hữu hạn vẫn có thể không đạt fixed point trong một runtime sai nếu node bị bỏ đói hoặc message bị mất.

Các điều kiện thực thi quan trọng:

1. **Fair scheduling:** mọi node có input mới cuối cùng phải được chạy.
2. **Reliable propagation:** thay đổi cần thiết được chuyển tới successor; nếu mất message, cần retry hoặc cơ chế khôi phục.
3. **No stale overwrite:** cập nhật cũ không được ghi đè state đã tiến xa hơn.
4. **Idempotent merge:** xử lý lại cùng một delta không tạo thêm thông tin sai.
5. **No hidden mutation:** operator không sửa state ngoài lattice mà không phát tín hiệu thay đổi.
6. **Finite work or bounded chain:** có giới hạn cập nhật hoặc điều kiện hội tụ thích hợp.
7. **Clear termination detection:** runtime phân biệt worklist rỗng với message đang bay hoặc producer vẫn có thể tạo việc mới.

### 12.1. Quiescence trong distributed graph

Trong một hệ thống phân tán, queue tại một worker rỗng chưa đủ chứng minh toàn graph đã ổn định. Có thể còn message đang truyền giữa worker hoặc một node khác đang tính toán.

Cần xác định:
- Không còn message in-flight.
- Không còn worker đang xử lý delta.
- Không còn nguồn hoặc timer có thể phát thêm công việc cho epoch hiện tại.
- Các cập nhật đã được truyền tới các replica/node cần nhận.

Chỉ khi các điều kiện này thỏa theo giao thức runtime, hệ thống mới có thể tuyên bố epoch đã quiescent hoặc fixed point đã đạt.

## 13. Lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Worklist không bao giờ rỗng | Miền trạng thái có chuỗi tăng vô hạn | Giới hạn miền, widening hoặc điều kiện dừng |
| State dao động giữa hai giá trị | Có cập nhật không đơn điệu hoặc ghi đè | Định nghĩa lattice, dùng join và version |
| Replica không hội tụ | Merge không giao hoán/kết hợp/lũy đẳng | Dùng join-semilattice phù hợp |
| Kết quả cũ bị rút lại | Query có negation hoặc retraction | Dùng frontier/epoch, correction hoặc incremental differential |
| Graph báo xong quá sớm | Chỉ kiểm tra queue cục bộ | Phát hiện message in-flight và worker active |
| Một node không được chạy lại | Scheduler không công bằng | Đảm bảo fair worklist scheduling |
| Lặp vô hạn do cycle | Rule liên tục sinh fact mới | Phân tích miền fact và giới hạn nguồn phát sinh |
| Kết quả gần đúng bị coi là chính xác | Dừng do timeout/epsilon nhưng không gắn trạng thái | Công bố tolerance và trạng thái incomplete/approximate |
| Cập nhật phân tán bị mất | Nhiều writer dùng chung component ID | Một writer/component hoặc ID riêng cho từng actor |

## 14. Bài tập thực hành

Một hệ thống phân tích phụ thuộc dịch vụ có các cạnh:

~~~text
API → AUTH
AUTH → USER
USER → DB
DB → CACHE
CACHE → API
API → LOG
~~~

Mỗi cạnh biểu diễn một dịch vụ có thể gọi dịch vụ tiếp theo. Hệ thống cần tính các node reachable từ `API`.

Yêu cầu:

1. Xác định partial order phù hợp cho tập node reachable.
2. Chỉ ra bottom, join và một trạng thái trung gian sau khi xử lý cạnh `API → AUTH`.
3. Mô tả các lần truyền fact qua chu trình `API → AUTH → USER → DB → CACHE → API`.
4. Giải thích vì sao chu trình vẫn hội tụ khi chỉ thêm node reachable trong graph hữu hạn.
5. Nếu thêm cạnh `LOG → ALERT`, kết quả reachable thay đổi thế nào?
6. Nếu truy vấn là “dịch vụ không reachable từ API”, vì sao kết quả có thể bị rút lại khi thêm cạnh mới?
7. Nêu điều kiện để một worklist phân tán đạt quiescence.
8. Với miền số tự nhiên và hàm `F(n)=n+1`, vì sao tính đơn điệu chưa đủ bảo đảm dừng?
9. Giải thích widening có thể làm chuỗi khoảng giá trị ổn định nhanh hơn như thế nào.
10. Nếu hai replica cùng tăng một G-Counter, vì sao merge componentwise max có thể hội tụ dù nhận update khác thứ tự?

### Gợi ý đối chiếu

- Dùng thứ tự bao hàm trên tập node reachable; bottom là tập rỗng, join là phép hợp.
- Sau khi xử lý cạnh đầu tiên, tập reachable có thể là `{API, AUTH}` nếu khởi tạo node nguồn là reachable.
- Chu trình chỉ thêm fact đã có hoặc fact mới; mỗi node chỉ được thêm hữu hạn lần.
- Thêm cạnh `LOG → ALERT` chỉ làm ALERT reachable nếu LOG đã reachable từ API.
- Phủ định phụ thuộc vào việc một fact không tồn tại; cạnh mới có thể làm kết luận cũ sai.
- Quiescence cần không còn delta/message in-flight, worker active hoặc nguồn có thể phát việc mới trong epoch.
- `F(n)=n+1` tạo chuỗi tăng vô hạn nên không đạt fixed point hữu hạn.
- Widening thay chuỗi tăng chi tiết bằng một xấp xỉ bao quát, ví dụ cận trên `+∞`.
- Join componentwise max có tính giao hoán, kết hợp và lũy đẳng; cần component ID có writer rõ ràng để không mất increment.

## 15. Ghi nhớ

- Tính đơn điệu luôn được định nghĩa tương đối với một partial order thể hiện ý nghĩa của trạng thái.
- Lattice cung cấp bottom, join và cấu trúc để hợp nhất thông tin.
- Hàm đơn điệu bắt đầu từ bottom tạo chuỗi trạng thái không giảm; least fixed point là trạng thái ổn định nhỏ nhất thỏa các quy tắc.
- Finite-height lattice giúp bảo đảm dừng hữu hạn khi worklist được xử lý đúng; miền vô hạn cần continuity, widening hoặc điều kiện dừng khác.
- Worklist chỉ đánh thức node khi có thay đổi giúp tính toán gia tăng trên graph có chu trình.
- Hội tụ phân tán cần cập nhật đơn điệu, merge có tính giao hoán/kết hợp/lũy đẳng, truyền dữ liệu cuối cùng và scheduler công bằng.
- Negation, deletion, retraction và top-k có thể làm kết quả cũ mất hiệu lực; cần epoch, frontier hoặc correction.
- Timeout và queue rỗng cục bộ không tự chứng minh fixed point hoặc quiescence.
- Widening đổi một phần độ chính xác lấy khả năng kết thúc hữu hạn; kết quả xấp xỉ cần được đánh dấu rõ.

Khi thiết kế tính toán gia tăng, hãy xác định **thứ tự biểu diễn thông tin, phép cập nhật có chỉ tiến lên hay không, miền trạng thái có chuỗi tăng vô hạn không và runtime có bảo đảm xử lý hết thay đổi hay không**. Bốn câu hỏi này là nền tảng để chứng minh tính đúng đắn và hội tụ của một dataflow có vòng lặp hoặc chạy phân tán.
