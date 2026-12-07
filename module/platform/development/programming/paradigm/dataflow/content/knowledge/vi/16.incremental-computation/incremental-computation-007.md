# Phản hồi, tính toán đệ quy và điểm bất động

Một số bài toán dataflow không thể giải quyết chỉ bằng cách đưa dữ liệu đi qua một DAG rồi dừng. Kết quả của một bước có thể tạo ra dữ liệu mới cho chính bước đó hoặc cho một nhóm bước đã chạy trước. Ví dụ, để tìm tất cả các nút có thể đi tới từ một nút trong đồ thị, ta bắt đầu từ các cạnh đã biết, suy ra các đường đi dài hơn, rồi tiếp tục dùng những đường đi mới để suy ra thêm đường đi khác.

Cách tính này có cấu trúc **đệ quy**: kết quả hiện tại tham gia vào việc tạo kết quả tiếp theo. Khi không còn thông tin mới được sinh ra, phép tính đạt **điểm bất động (fixed point)**. Trong incremental computation, ta thường chỉ xử lý phần dữ liệu mới phát sinh ở mỗi vòng thay vì tính lại toàn bộ tập kết quả. Cách tiếp cận này được dùng trong truy vấn đệ quy, phân tích phụ thuộc, reachability, lan truyền quyền truy cập, build graph và nhiều phép tính trên đồ thị.

Bài này thuộc chương **Tính toán gia tăng** của module `DATAFLOW_PROGRAMMING`. Trọng tâm là semantics của fixed point, tính đơn điệu trên lattice, worklist, semi-naive evaluation bằng delta, điều kiện kết thúc, cập nhật insert/delete và cách hiện thực transitive closure bằng Java.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả một phép tính đệ quy bằng toán tử lặp `X_(n+1) = F(X_n)` và điều kiện fixed point `F(X*) = X*`.
2. Giải thích least fixed point trên lattice và vai trò của tính monotone.
3. Chuyển một vòng lặp đệ quy thành worklist hoặc feedback dataflow có kiểm soát.
4. Dùng delta/ semi-naive evaluation để tránh tính lại các tổ hợp dữ liệu cũ.
5. Xác định điều kiện kết thúc và nhận diện khi phép tính có thể không hội tụ.
6. Phân biệt cập nhật tăng đơn điệu (insertions) với xóa dữ liệu (deletions) cần retraction/provenance.
7. Hiện thực transitive closure và đo số vòng, delta size, chi phí cập nhật.

## 1. Từ feedback đến tính toán đệ quy

Một feedback loop trong dataflow chuyển output của vòng trước trở lại input của vòng sau. Khi nội dung token là một tập kết quả đã biết, mỗi vòng có thể mở rộng tập đó bằng các sự kiện suy ra mới.

Ví dụ, có các cạnh `A → B`, `B → C` và `C → D`. Nếu biết `A` đi tới `B`, và `B` đi tới `C`, ta suy ra `A` đi tới `C`. Dùng kết quả mới `A → C` cùng cạnh `C → D`, ta tiếp tục suy ra `A → D`.

```mermaid
flowchart TD
    E["Edge facts"] --> R["Known Reach facts"]
    R --> J["Join Reach(x,y) with Edge(y,z)"]
    J --> N["Derive new Reach(x,z)"]
    N --> U["Union into known facts"]
    U --> C{"Any new fact?"}
    C -->|"Yes"| R
    C -->|"No"| O["Fixed point: output closure"]
```

Đồ thị có chu trình ở cấp độ điều phối, nhưng từng vòng vẫn có thể tiến triển vì tập `Reach` tăng dần. Ta không cần gọi đệ quy hàm Java trên call stack cho từng đường đi; có thể dùng vòng lặp/worklist và token delta.

### Quy tắc đệ quy cho reachability

Có thể viết hai quy tắc dạng Datalog:

```text
Reach(x, y) :- Edge(x, y).
Reach(x, z) :- Reach(x, y), Edge(y, z).
```

Quy tắc thứ nhất tạo các đường đi trực tiếp. Quy tắc thứ hai mở rộng một đường đi đã biết bằng một cạnh tiếp theo. Khi không còn cặp `(x,z)` mới, quan hệ `Reach` đã chứa toàn bộ cặp có đường đi trong đồ thị.

Nếu ký hiệu `⋈` là phép nối theo điều kiện đỉnh cuối của đường đi bằng đỉnh đầu của cạnh, toán tử đóng có thể viết:

\[
F(R)=E\cup(R\Join E)
\]

Ta tìm `R*` sao cho `F(R*)=R*`, bắt đầu từ quan hệ nền `R₀=E` và lặp thêm các đường đi cho tới khi không còn cặp mới.

Đây là ví dụ về **đệ quy trên dữ liệu**: định nghĩa `Reach` tham chiếu chính `Reach`, nhưng quá trình tính được tổ chức thành các vòng lặp có tiến triển và điều kiện dừng.

### Đệ quy hàm và đệ quy dữ liệu

Đệ quy hàm thường gọi lại chính hàm với tham số nhỏ hơn hoặc khác đi, ví dụ `factorial(n - 1)`. Đệ quy dữ liệu mô tả một quan hệ phụ thuộc vòng: dữ liệu suy ra từ vòng trước được dùng để suy ra dữ liệu mới ở vòng sau. Hai cách có thể mô tả cùng một bài toán, nhưng đệ quy dữ liệu thường phù hợp hơn với xử lý tập lớn, phân tán, có thể song song hóa và cần incremental update.

## 2. Điểm bất động là gì?

Cho `X` là tập kết quả hiện có và `F` là hàm biến đổi tập đó. Ta lặp:

\[
X_{n+1}=F(X_n)
\]

Một tập `X*` là **điểm bất động** nếu:

\[
F(X^*)=X^*
\]

Nghĩa là áp dụng thêm một vòng tính không làm thay đổi kết quả. Với reachability, khi mọi đường đi có thể suy ra đã được thêm vào `Reach`, chạy quy tắc đệ quy lần nữa cũng không tạo cặp mới.

### Least fixed point

Một hàm có thể có nhiều fixed point. Trong truy vấn đệ quy, ta thường muốn **least fixed point** (điểm bất động nhỏ nhất theo thứ tự bao hàm): tập nhỏ nhất chứa các fact nền và đóng dưới mọi quy tắc suy diễn.

Với tập quan hệ, thứ tự tự nhiên là bao hàm tập hợp:

\[
X \sqsubseteq Y \iff X \subseteq Y
\]

Bottom (`⊥`) là tập rỗng. Với toán tử đóng `F(X)=E ∪ (X ⋈ E)`, ta có `F(∅)=E`, tức vòng đầu tạo các fact nền. Trên lattice hữu hạn chiều cao, lặp một hàm monotone từ bottom theo chuỗi tăng sẽ dừng tại least fixed point. Trên lattice tổng quát, least fixed point vẫn có thể tồn tại nhưng không nhất thiết đạt được sau hữu hạn vòng; cần thêm điều kiện như continuity hoặc một chiến lược xấp xỉ phù hợp.

### Lattice trực giác

Một lattice là miền giá trị có thứ tự từng phần, trong đó các phần tử có meet/join phù hợp. Với powerset lattice `P(U)`, mỗi phần tử là một tập con của universe `U`; join là hợp (`∪`), bottom là tập rỗng và thứ tự là `⊆`.

```mermaid
flowchart TD
    B["⊥ = ∅"] --> A["X₁: base facts"]
    A --> C["X₂: base + derived facts"]
    C --> D["X₃: more derived facts"]
    D --> F["X*: no new facts"]
```

Sơ đồ minh họa một chuỗi tăng. Mỗi vòng có thể giữ nguyên tập hoặc thêm thông tin; trong bài toán hữu hạn, chuỗi không thể tăng mãi nếu universe chỉ có hữu hạn fact.

### Monotone function

Hàm `F` monotone nếu:

\[
X \sqsubseteq Y \implies F(X) \sqsubseteq F(Y)
\]

Trực giác: thêm thông tin đầu vào không làm mất các kết quả mà trước đó có thể suy ra. Với các quy tắc Datalog dương như reachability ở trên, nếu có thêm edge/reach fact thì tập reach suy ra chỉ có thể giữ nguyên hoặc tăng.

Monotonicity là tính chất quan trọng để lặp từ bottom tiến tới least fixed point. Nó không đồng nghĩa mọi vòng lặp đều kết thúc trong thời gian hữu hạn; còn cần điều kiện về miền giá trị và chiều cao chuỗi tăng.

## 3. Điều kiện để lặp đạt least fixed point

Tính monotone giúp kết quả đi theo một chiều trong lattice, nhưng để biết quá trình có dừng hay không, cần xem miền giá trị và quy tắc cập nhật.

Với một powerset lattice hữu hạn, nếu mỗi vòng chỉ thêm fact mới và không xóa fact cũ, số lần thêm fact bị giới hạn bởi số phần tử của universe. Khi không còn fact mới, thuật toán dừng. Với reachability trên đồ thị có `V` đỉnh, tối đa có `|V|²` cặp có thứ tự `(source, destination)`.

Trong miền vô hạn hoặc lattice có chuỗi tăng vô hạn, monotonicity chưa đủ bảo đảm dừng sau hữu hạn vòng. Ví dụ miền số nguyên không âm với phép `x_(n+1)=x_n+1` luôn monotone nhưng không có fixed point hữu hạn. Một số phân tích tĩnh dùng **widening** để ép chuỗi hội tụ tới một xấp xỉ an toàn; một số thuật toán số dùng tolerance, residual và giới hạn vòng lặp.

### Các điều kiện cần kiểm tra

- **Miền giá trị:** số fact/state có hữu hạn không? Có chuỗi tăng vô hạn không?
- **Monotonicity:** thêm thông tin có thể làm kết quả cũ biến mất không?
- **Fairness:** mọi fact mới có cuối cùng được đưa vào xử lý không?
- **Progress:** mỗi vòng có tạo thêm thông tin, giảm một measure hoặc tiến gần điều kiện dừng không?
- **Resource bound:** memory, số vòng, thời gian và queue có giới hạn không?

Một runtime có thể không còn task đang chạy vì deadlock, không phải vì đã đạt fixed point. Vì vậy, điều kiện dừng phải dựa trên **không còn delta/work item chưa xử lý**, chứ không chỉ dựa trên queue tạm thời đang rỗng tại một thời điểm.

## 4. Worklist: chỉ xử lý phần còn việc

Cách đơn giản để tính fixed point là lặp lại toàn bộ quy tắc cho đến khi tập kết quả không đổi. Tuy nhiên, cách này có thể tính lại nhiều cặp đã xử lý ở các vòng trước. **Worklist algorithm** duy trì danh sách fact hoặc node vừa thay đổi; khi có thay đổi, chỉ kích hoạt các phép tính phụ thuộc vào thay đổi đó.

```mermaid
flowchart TD
    I["Seed worklist with base facts"] --> P{"Worklist empty?"}
    P -->|"No"| T["Take one pending item"]
    T --> R["Run dependent rules"]
    R --> N["Derive candidate facts"]
    N --> C{"Fact is new?"}
    C -->|"Yes"| S["Insert fact and enqueue dependents"]
    S --> P
    C -->|"No"| P
    P -->|"Yes"| F["Fixed point reached"]
```

Quy trình tổng quát:

1. Đưa các fact nền hoặc state ban đầu vào tập đã biết và worklist.
2. Lấy một item khỏi worklist.
3. Chạy các rule/operator bị ảnh hưởng bởi item đó.
4. Với mỗi kết quả suy ra, kiểm tra nó đã tồn tại chưa.
5. Chỉ khi là fact mới, thêm vào kết quả và đưa các phụ thuộc tương ứng vào worklist.
6. Khi worklist và mọi tác vụ đang in-flight đều đã hoàn tất, không còn fact mới, phép tính đạt fixed point.

### Vì sao cần deduplicate?

Một fact có thể được suy ra từ nhiều đường đi khác nhau. Nếu cứ enqueue lại fact đã biết, worklist có thể xử lý cùng một thông tin lặp vô hạn trong graph có chu trình. Tập `seen` hoặc cấu trúc tương đương giúp mỗi fact chỉ được đưa vào xử lý theo chính sách cần thiết một lần.

### Worklist trong graph dataflow

Với phân tích dữ liệu phụ thuộc giữa các node, một thay đổi ở node A có thể làm kết quả node B thay đổi, rồi B kích hoạt C. Worklist chỉ đưa các node downstream bị ảnh hưởng vào hàng đợi. Cách này thường dùng trong compiler dataflow analysis, dependency resolution và propagation.

## 5. Semi-naive evaluation: tính bằng delta

Với truy vấn đệ quy, một cách tối ưu quan trọng là **semi-naive evaluation**. Thay vì mỗi vòng join toàn bộ quan hệ đã biết với toàn bộ edge, ta chỉ dùng phần quan hệ mới phát sinh ở vòng trước để tạo ứng viên tiếp theo.

Đặt:

- `E`: tập cạnh đầu vào, không đổi trong phép tính.
- `R_i`: toàn bộ quan hệ reach đã biết sau vòng `i`.
- `ΔR_i`: các cặp reach mới được phát sinh ở vòng `i`.

Khởi tạo:

\[
R_0=E, \qquad \Delta R_0=E
\]

Với quy tắc `Reach(x,z) :- Reach(x,y), Edge(y,z)`, tính:

\[
\Delta R_{i+1} = (\Delta R_i \Join E) \setminus R_i
\]

\[
R_{i+1}=R_i \cup \Delta R_{i+1}
\]

Dừng khi `ΔR_(i+1)` rỗng. `ΔR_i ⋈ E` chỉ mở rộng các đường đi mới phát sinh ở vòng trước bằng một cạnh. Phép trừ `R_i` loại những cặp đã biết để delta chỉ chứa thông tin mới.

### Minh họa từng vòng

Cho các cạnh `A→B`, `B→C`, `C→D`:

| Vòng | Delta mới | Toàn bộ Reach sau vòng |
| ---: | --- | --- |
| 0 | `A→B`, `B→C`, `C→D` | `A→B`, `B→C`, `C→D` |
| 1 | `A→C`, `B→D` | Các cạnh trực tiếp và hai đường đi |
| 2 | `A→D` | Các đường đi có độ dài tới 3 |
| 3 | Rỗng | Không còn cặp mới; fixed point |

```mermaid
flowchart LR
    D0["ΔR₀: direct edges"] --> J1["Extend delta with E"]
    J1 --> D1["ΔR₁: paths of length 2"]
    D1 --> J2["Extend new delta with E"]
    J2 --> D2["ΔR₂: paths of length 3"]
    D2 --> J3["Next delta is empty"]
    J3 --> F["Stop at fixed point"]
```

Semi-naive không làm giảm số fact cuối cùng cần lưu nếu cần toàn bộ transitive closure. Nó giảm công việc lặp lại bằng cách tránh join lại mọi fact cũ ở mọi vòng. Với nhiều rule đệ quy, công thức delta phức tạp hơn: phải xét các vị trí quan hệ đệ quy được thay bằng delta sao cho mọi tổ hợp mới được sinh ra mà không lặp lại quá nhiều.

## 6. Ví dụ Java: transitive closure bằng delta

Đoạn Java 17 sau tính mọi cặp đỉnh `(source, destination)` có đường đi trong graph có hướng. Nó khởi tạo `known` bằng các cạnh trực tiếp, rồi chỉ mở rộng `delta` của vòng trước qua adjacency list. Cặp đã có trong `known` không được đưa vào delta mới.

```java
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;

public class IncrementalReachability {
    record Edge(String from, String to) {}
    record Pair(String from, String to) {}

    static Set<Pair> transitiveClosure(Set<Edge> edges) {
        Map<String, Set<String>> outgoing = new HashMap<>();
        Set<Pair> known = new HashSet<>();

        for (Edge edge : edges) {
            outgoing.computeIfAbsent(edge.from(), ignored -> new HashSet<>())
                    .add(edge.to());
            known.add(new Pair(edge.from(), edge.to()));
        }

        // Delta ban đầu là các quan hệ trực tiếp.
        Set<Pair> delta = new HashSet<>(known);

        while (!delta.isEmpty()) {
            Set<Pair> nextDelta = new HashSet<>();

            // Chỉ mở rộng các cặp mới ở vòng trước.
            for (Pair path : delta) {
                for (String nextNode : outgoing.getOrDefault(path.to(), Set.of())) {
                    Pair candidate = new Pair(path.from(), nextNode);
                    if (!known.contains(candidate)) {
                        nextDelta.add(candidate);
                    }
                }
            }

            known.addAll(nextDelta);
            delta = nextDelta;
        }

        return Set.copyOf(known);
    }

    public static void main(String[] args) {
        Set<Edge> edges = Set.of(
                new Edge("A", "B"),
                new Edge("B", "C"),
                new Edge("C", "D"),
                new Edge("D", "B"));

        Set<Pair> closure = transitiveClosure(edges);
        closure.stream()
                .map(pair -> pair.from() + " -> " + pair.to())
                .sorted()
                .forEach(System.out::println);
    }
}
```

Với graph trên, closure có các cặp như `A→B`, `A→C`, `A→D`, `B→B`, `C→C` và `D→D`. Các cặp tự đi tới chính nó xuất hiện vì có chu trình có độ dài dương; thuật toán **không** tự thêm `(v,v)` cho mọi đỉnh. Nếu bài toán yêu cầu reflexive transitive closure, cần thêm identity pair `(v,v)` cho mỗi đỉnh vào seed relation.

### Vì sao vòng lặp dừng?

Graph có hữu hạn đỉnh nên chỉ có tối đa `|V|²` cặp. Mỗi vòng chỉ thêm cặp chưa có; cặp đã biết không quay lại `nextDelta`. Khi không còn cặp mới, `delta` rỗng và vòng lặp kết thúc. Chu trình trong graph không gây lặp vô hạn vì tập kết quả được deduplicate.

### Vì sao đây là semi-naive?

Mỗi vòng chỉ duyệt các path trong `delta`, sau đó nối với cạnh đi ra từ `path.to()`. Cách làm này tránh mở rộng lại tất cả path cũ ở mọi vòng. Adjacency list cũng tránh quét toàn bộ edge set cho mỗi path. Đây vẫn là ví dụ nhỏ; graph rất lớn cần partition, indexing, memory strategy và scheduling phù hợp.

## 7. Cập nhật gia tăng khi input thay đổi

Tính closure từ đầu là phù hợp khi input chỉ được xử lý một lần. Nếu graph được cập nhật liên tục, ta có thể duy trì kết quả cũ và chỉ tính phần ảnh hưởng của thay đổi.

### Thêm một cạnh

Giả sử closure hiện tại đã được tính cho graph `G`, sau đó thêm cạnh mới `u→v`. Với reachability, mọi đường đi mới có thể được tạo bằng cách nối một đường đi cũ tới `u`, cạnh mới `u→v`, rồi một đường đi cũ từ `v` tới đích.

Đặt:

- `Pred(u) = {u} ∪ {x | Reach(x,u)}`: các đỉnh có thể đi tới `u`, gồm chính `u`.
- `Succ(v) = {v} ∪ {y | Reach(v,y)}`: các đỉnh có thể đi tới từ `v`, gồm chính `v`.

Các cặp mới ứng viên là tích Descartes `Pred(u) × Succ(v)`. Chỉ thêm những cặp chưa có trong closure. Công thức này cho một cạnh insertion đơn lẻ trong quan hệ reachability; khi thêm batch cạnh hoặc áp dụng nhiều loại rule, cần truyền delta qua các rule cho tới khi không còn fact mới.

```mermaid
flowchart LR
    P["Pred(u)"] --> X["New edge u → v"]
    X --> S["Succ(v)"]
    P --> C["Cross product"]
    S --> C
    C --> D["Candidate new reach pairs"]
    D --> U["Insert only unseen pairs"]
```

Nếu cạnh mới tạo chu trình, closure có thể thêm các cặp tự reach và nhiều cặp giữa các đỉnh trong chu trình. Công thức predecessor/successor bao gồm chính `u` và `v` để giữ trường hợp cạnh trực tiếp.

### Xóa một cạnh khó hơn thêm cạnh

Khi xóa edge, một cặp reach có thể vẫn còn đúng nhờ một đường đi thay thế. Ví dụ `A→D` được suy ra từ `A→B→D` và `A→C→D`; xóa `B→D` không có nghĩa `A→D` phải bị xóa nếu đường qua `C` vẫn tồn tại.

Vì vậy, chỉ xóa các cặp được suy ra từ cạnh vừa xóa có thể làm mất kết quả đúng; nhưng giữ tất cả cặp cũ lại có thể giữ kết quả không còn hợp lệ. Các kỹ thuật thường gặp gồm:

- **Derivation/provenance tracking:** lưu thông tin một fact được hỗ trợ bởi những rule/đường đi nào.
- **Support counts:** đếm số cách suy ra fact; chỉ xóa khi không còn support hợp lệ, nhưng cần tránh đếm vô hạn do chu trình hoặc định nghĩa semantics phù hợp.
- **DRed (Delete and Rederive):** over-delete các fact có thể bị ảnh hưởng, rồi suy diễn lại từ phần dữ liệu còn hợp lệ.
- **Recomputation theo vùng:** tính lại một partition/subgraph bị ảnh hưởng khi incremental deletion quá phức tạp.

Không phải mọi phép tính đều hỗ trợ deletion incremental đơn giản. Khi có negation, minimum, maximum, top-k hoặc aggregate, một thay đổi có thể làm kết quả cũ mất hiệu lực và cần retraction/recompute.

## 8. Monotone và non-monotone computation

Tính toán monotone chỉ thêm thông tin theo thứ tự lattice. Ví dụ positive reachability: thêm edge hoặc reach fact không làm một cặp reach đã đúng trở thành sai. Điều này thuận lợi cho fixed-point iteration và xử lý phân tán vì các kết quả mới có thể được hợp nhất bằng union.

Non-monotone computation có thể cần rút lại kết quả khi có thêm dữ liệu hoặc thay đổi input:

| Phép tính | Vì sao non-monotone hoặc khó duy trì? | Cách xử lý thường gặp |
| --- | --- | --- |
| Negation: `not Blocked(x)` | Khi `Blocked(x)` đến muộn, kết luận trước đó phải bị rút lại. | Stratification, completion signal hoặc truth maintenance. |
| `min` / `max` | Giá trị mới có thể thay thế cực trị đã phát trước đó. | Retraction/upsert, giữ ứng viên và hỗ trợ update. |
| Top-k | Một item mới tốt hơn có thể đẩy item cũ ra khỏi top-k. | Duy trì cấu trúc ứng viên và phát changelog. |
| Deletion | Fact suy ra có thể mất hiệu lực, nhưng có thể còn derivation khác. | Provenance, DRed hoặc recomputation. |
| Average | Thêm/xóa record làm tổng và số lượng thay đổi. | Duy trì cặp `(sum,count)` với delta có dấu. |

Với một aggregate như average, có thể duy trì `sum` và `count` thay vì lưu mọi giá trị; insertion thêm `( +value, +1 )`, deletion thêm `( -value, -1 )`. Nhưng nếu dữ liệu có duplicate, cần định danh hoặc multiplicity để biết chính xác bản ghi nào được xóa.

### Signed delta và retraction

Một số hệ thống incremental biểu diễn thay đổi bằng delta có trọng số dương/âm: `+1` thêm một fact, `-1` rút một fact. Khi đó sink hoặc downstream operator phải hiểu rằng kết quả có thể được sửa, không chỉ append. Cần đảm bảo trọng số/multiplicity không tạo trạng thái âm bất hợp lệ và các phép join/aggregate xử lý delta nhất quán.

## 9. Điều phối đệ quy trong graph và hệ phân tán

Một graph có feedback thường được tách thành các phần DAG và các **strongly connected components (SCC)**. Các node bên trong một SCC có thể phụ thuộc vòng lẫn nhau; node ở SCC khác có thể được sắp theo thứ tự topo của condensation graph. Cách nhìn này giúp xác định phần nào cần lặp tới fixed point và phần nào chỉ cần chạy một lượt.

### Synchronous rounds

Trong synchronous iteration, mỗi vòng đọc snapshot `X_n`, tính delta `ΔX_(n+1)`, rồi barrier hợp nhất kết quả thành `X_(n+1)`. Vòng sau chỉ bắt đầu sau khi mọi tác vụ của vòng hiện tại hoàn tất. Cách này dễ suy luận và debug, nhưng barrier có thể khiến worker nhanh phải chờ worker chậm.

### Asynchronous worklist

Trong asynchronous iteration, một node có thể xử lý ngay khi dependency liên quan đã cập nhật, không cần chờ toàn graph kết thúc một vòng. Với phép tính trên finite-height lattice, nếu mỗi cập nhật được hợp nhất theo hướng inflationary (`state := state ⊔ candidate`), mọi update cuối cùng đều được xử lý (fair scheduling) và không bỏ mất delta, thứ tự cập nhật có thể khác nhau nhưng vẫn tiến tới cùng least fixed point. Monotonicity của rule một mình chưa đủ nếu runtime cho phép ghi đè state theo thứ tự tùy ý. Với phép tính non-monotone hoặc có side effect phụ thuộc thứ tự, không thể tự động giả định điều này.

### Phát hiện termination trong hệ phân tán

Trong một process đơn, worklist rỗng và không có tác vụ in-flight có thể đủ để kết luận đã hết việc. Trong hệ phân tán, queue cục bộ rỗng chưa đủ: message có thể đang trên mạng hoặc một worker khác đang xử lý và sẽ phát thêm delta. Cần một cơ chế termination detection phối hợp để xác nhận:

- Không worker nào còn task đang chạy.
- Không queue cục bộ nào còn item chờ.
- Không message/delta nào đang in-flight.
- Không có nguồn ngoài nào còn được phép thêm input vào phép tính hiện tại.

Nếu thiếu một điều kiện, hệ thống có thể tuyên bố fixed point quá sớm và bỏ sót fact sẽ đến sau. Một watermark hoặc barrier có thể giúp chốt tiến độ trong một số hệ thống, nhưng phải theo đúng semantics của runtime.

### Checkpoint và phục hồi

Với phép tính dài, checkpoint có thể lưu `known`, delta/worklist, version của input và tiến độ xử lý. Khi phục hồi, cần khôi phục nhất quán state với offset/message đã xác nhận; nếu checkpoint lưu `known` nhưng mất delta chưa áp dụng, kết quả sẽ thiếu fact. Nếu phát lại delta đã áp dụng mà không deduplicate, có thể tạo công việc lặp hoặc side effect trùng.

## 10. Phân biệt fixed point với hội tụ số học

Hai khái niệm liên quan nhưng không đồng nhất:

| Fixed point trên tập/lattice | Hội tụ số học |
| --- | --- |
| Dừng khi `F(X) = X`, không có fact/state mới theo equality của miền dữ liệu. | Dừng khi sai số/residual nhỏ hơn tolerance hoặc đạt tiêu chí số học. |
| Thường dùng trong Datalog, reachability, compiler analysis và rule evaluation. | Thường dùng trong numerical solver, optimization và iterative approximation. |
| Có thể có điều kiện dừng chính xác nếu miền hữu hạn và thuật toán deduplicate. | Tolerance phụ thuộc scale, precision và điều kiện bài toán. |
| Monotone finite-height iteration có thể đảm bảo dừng hữu hạn. | Một phép lặp có thể hội tụ tiệm cận nhưng không bao giờ đạt equality chính xác. |

Với reachability, fixed point là không còn cặp đỉnh mới. Với Newton-Raphson, thuật toán thường dừng khi delta đủ nhỏ; đó là tiêu chí xấp xỉ số học, không phải equality chính xác của hai floating-point state.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không deduplicate fact mới | Chu trình làm worklist lặp lại cùng fact | Dùng set/identity hoặc multiplicity semantics được định nghĩa rõ. |
| Join toàn bộ quan hệ ở mọi vòng | Tính lại nhiều tổ hợp cũ, chi phí tăng | Dùng delta/semi-naive evaluation và index theo join key. |
| Cho rằng monotone luôn kết thúc | Miền vô hạn có thể tạo chuỗi tăng mãi | Kiểm tra finite height, widening hoặc giới hạn vận hành. |
| Coi queue rỗng cục bộ là fixed point toàn cục | Message đang in-flight có thể tạo fact mới sau đó | Dùng termination detection có phối hợp. |
| Xóa fact suy ra khi một derivation bị xóa | Có thể mất fact còn derivation khác hỗ trợ | Provenance, DRed hoặc recompute vùng bị ảnh hưởng. |
| Dùng negation trên dữ liệu chưa hoàn tất | Kết luận âm có thể bị đảo khi fact đến muộn | Completion signal, stratification hoặc retraction. |
| Cập nhật state mutable đồng thời | Lost update và kết quả phụ thuộc lịch thread | Immutable state, versioning hoặc partition ownership. |
| Retry delta không idempotent | Fact hoặc side effect bị áp dụng nhiều lần | Delta ID, checkpoint/offset và deduplication. |

## 12. Quy trình thiết kế phép tính đệ quy gia tăng

1. **Định nghĩa miền dữ liệu:** fact/state là gì, equality và thứ tự lattice được xác định ra sao?
2. **Viết quy tắc nền và quy tắc đệ quy:** chỉ rõ dependency vòng và join key.
3. **Chọn semantics:** set hay bag; có duplicate, negation, aggregate hoặc deletion không?
4. **Chọn seed/initial state:** dữ liệu ban đầu nào khởi động chu trình?
5. **Chọn evaluator:** synchronous rounds, worklist, semi-naive delta hoặc engine chuyên dụng.
6. **Chứng minh tiến triển/dừng:** monotonicity, finite height, fairness và termination detection.
7. **Định nghĩa incremental update:** insertions, deletions, retractions và provenance.
8. **Giới hạn tài nguyên:** số fact, queue, memory, iteration, deadline và checkpoint.
9. **Đo lường:** delta size, join cost, worklist depth, iteration count và thời gian tới fixed point.

### Metrics hữu ích

| Metric | Ý nghĩa |
| --- | --- |
| `fixedpoint_iterations_total{computation}` | Số vòng đã chạy. |
| `fixedpoint_delta_facts{computation}` | Số fact mới ở vòng hiện tại. |
| `fixedpoint_known_facts{computation}` | Kích thước tập kết quả đã biết. |
| `worklist_depth{computation}` | Số item đang chờ xử lý. |
| `worklist_processing_seconds{computation}` | Thời gian xử lý item hoặc batch worklist. |
| `incremental_retractions_total{computation}` | Số fact bị rút lại do update/delete. |
| `time_to_fixedpoint_seconds{computation}` | Thời gian từ seed/input version đến khi xác nhận fixed point. |

Giữ label ở tên phép tính, partition hoặc nhóm rule hữu hạn. Không dùng node ID, record ID hoặc nội dung fact có cardinality cao làm label metrics.

## 13. Bài tập tự kiểm tra

**Câu 1.** Với `F(X) = E ∪ (X ⋈ E)`, fixed point `X*` có ý nghĩa gì trong bài toán reachability?

**Đáp án:** `F(X*) = X*`: thêm một vòng mở rộng các đường đi bằng cạnh không tạo thêm cặp reach nào. `X*` là quan hệ reachability được đóng dưới quy tắc đệ quy.

**Câu 2.** Vì sao bắt đầu từ tập rỗng/fact nền và dùng rule monotone giúp tìm least fixed point?

**Đáp án:** Kết quả tăng theo thứ tự bao hàm; mỗi vòng chỉ thêm fact suy ra. Trên finite-height lattice, chuỗi tăng dừng và cho tập nhỏ nhất chứa seed facts, đóng dưới các rule.

**Câu 3.** Trong semi-naive evaluation, vì sao vòng sau chỉ mở rộng `ΔR_i` thay vì toàn bộ `R_i`?

**Đáp án:** Các fact cũ đã được dùng ở các vòng trước. Dùng delta tập trung vào thông tin mới, tránh tính lại nhiều join đã biết; kết quả ứng viên vẫn được lọc với `R_i` để chỉ giữ fact mới.

**Câu 4.** Một graph có 100 đỉnh. Có tối đa bao nhiêu cặp reach có thứ tự cần lưu trong transitive closure?

**Đáp án:** `100 × 100 = 10.000` cặp, kể cả các cặp `(v,v)` nếu graph có chu trình. Thuật toán chỉ thêm cặp tự reach khi có đường đi dương; reflexive closure cần thêm identity pairs riêng.

**Câu 5.** Vì sao xóa cạnh `B→D` không nhất thiết làm mất `Reach(A,D)`?

**Đáp án:** Có thể vẫn tồn tại đường thay thế `A→C→D`. Cần biết các derivation/support còn lại trước khi retract fact reachability.

**Câu 6.** Monotone function trên miền vô hạn có chắc chắn kết thúc sau hữu hạn vòng không?

**Đáp án:** Không. Monotonicity chỉ bảo đảm tính chất thứ tự; miền có thể có chuỗi tăng vô hạn. Cần finite-height, widening, giới hạn hoặc điều kiện hội tụ khác.

**Câu 7.** Trong hệ phân tán, tất cả queue cục bộ đều rỗng nhưng còn một message delta đang trên mạng. Có thể tuyên bố fixed point không?

**Đáp án:** Không. Message in-flight có thể tạo fact mới khi đến nơi. Cần termination detection xác nhận không còn task, queue hoặc message đang xử lý/truyền.

**Câu 8.** Một rule dùng `not Blocked(x)` trước khi nguồn `Blocked` hoàn tất. Vì sao kết quả có thể phải rút lại?

**Đáp án:** Một fact `Blocked(x)` đến muộn có thể làm kết luận phủ định trước đó không còn đúng. Cần completion signal, stratification hoặc cơ chế retraction/truth maintenance.

## Ghi nhớ

- **Đệ quy dữ liệu** dùng kết quả đã biết để suy ra thêm kết quả; feedback edge mang fact/state giữa các vòng.
- **Fixed point** đạt được khi `F(X*) = X*`; không còn fact mới được suy ra.
- **Least fixed point** là kết quả nhỏ nhất theo lattice chứa seed facts và đóng dưới các rule.
- **Monotonicity** giúp thông tin tăng theo thứ tự, nhưng chỉ finite-height (hoặc điều kiện hội tụ thích hợp) mới hỗ trợ bảo đảm kết thúc hữu hạn.
- **Worklist** xử lý các item bị ảnh hưởng; **semi-naive evaluation** chỉ join phần delta mới để giảm tính toán lặp.
- **Insertions** thường lan truyền đơn điệu; **deletions/negation/aggregate** có thể cần provenance, retraction, DRed hoặc recomputation.
- **Queue rỗng không luôn là fixed point** trong hệ phân tán; phải tính cả task và message in-flight.
- `known`, `delta`, version và checkpoint phải được khôi phục nhất quán để replay không mất hoặc nhân đôi cập nhật.

Khi thiết kế phép tính đệ quy, hãy xác định **miền lattice, seed facts, quy tắc tạo delta và điều kiện không còn việc**. Sau đó chọn worklist hoặc semi-naive evaluation phù hợp, đồng thời định nghĩa cách xử lý insertions, deletions và phục hồi. Như vậy vòng phản hồi có semantics rõ ràng và có thể mở rộng từ một process tới pipeline phân tán.
