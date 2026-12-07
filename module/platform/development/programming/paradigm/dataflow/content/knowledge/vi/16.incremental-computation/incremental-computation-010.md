# Đồ thị phụ thuộc động và cập nhật cấu trúc tính toán

Trong một pipeline dataflow, một kết quả thường được tạo từ nhiều kết quả trung gian. Khi input thay đổi, hệ thống có thể tính lại toàn bộ pipeline, nhưng cách đó lãng phí nếu chỉ một nhánh nhỏ bị ảnh hưởng. **Tính toán gia tăng (incremental computation)** giữ lại kết quả đã tính và chỉ cập nhật phần phụ thuộc vào dữ liệu thay đổi.

Khó khăn tăng lên khi quan hệ phụ thuộc không cố định. Một công thức có thể đọc nguồn A hoặc nguồn B tùy điều kiện; một truy vấn có thể thêm hoặc bỏ nhánh join theo cấu hình; một workflow có thể tạo node mới khi phát hiện thêm công việc. Khi đó, hệ thống phải cập nhật cả giá trị lẫn cấu trúc đồ thị phụ thuộc.

Bài thuộc chương **Tính toán gia tăng** của module **DATAFLOW_PROGRAMMING**. Nội dung trình bày cách biểu diễn dependency graph, phát hiện phụ thuộc động, theo dõi các node được đọc, tháo và thêm cạnh, đánh dấu invalidation, tính lại affected subgraph, kiểm tra chu trình, quản lý cache/version và phối hợp cập nhật đồ thị với scheduler. Ví dụ Java 17 minh họa một đồ thị có nhánh điều kiện tự thay đổi cạnh khi selector đổi.

## 1. Mô hình đồ thị phụ thuộc

Một phép tính có thể được biểu diễn thành node; cạnh thể hiện node nào cần kết quả của node nào.

Nếu node C dùng kết quả của A và B, ta có:

~~~mermaid
flowchart LR
    A["A: nguồn"] --> C["C: phép tính"]
    B["B: nguồn"] --> C
    C --> D["D: kết quả"]
~~~

Có hai cách diễn đạt hướng cạnh. Trong bài này, cạnh A → C nghĩa là **C phụ thuộc vào A**. Khi A thay đổi, C có thể cần được tính lại.

Một node thường lưu:
- `id`: định danh ổn định.
- `compute`: hàm tạo giá trị từ các dependency.
- `dependencies`: tập node mà nó đọc.
- `dependents`: tập node đang đọc kết quả của nó.
- `value`: kết quả được cache.
- `version`: phiên bản giá trị hoặc lần cập nhật.
- `dirty`: kết quả hiện tại có còn hợp lệ không.

Đồ thị thường cần là DAG (*directed acyclic graph*) để có thứ tự tính toán rõ ràng. Nếu có chu trình, ví dụ A phụ thuộc B và B phụ thuộc A, hệ thống cần một semantics riêng như fixed-point iteration; nếu không hỗ trợ, phải phát hiện và từ chối chu trình.

### 1.1. Dependency graph tĩnh

Trong đồ thị tĩnh, tập cạnh không đổi trong suốt vòng đời tính toán. Ví dụ:

~~~text
price ─┐
       ├─> subtotal ─> tax ─> total
qty ───┘
~~~

Khi `qty` đổi:
1. Đánh dấu `subtotal` bị ảnh hưởng.
2. Đánh dấu `tax` và `total` bị ảnh hưởng.
3. Tính lại theo thứ tự phụ thuộc.
4. Giữ nguyên các nhánh không liên quan.

### 1.2. Dependency graph động

Trong đồ thị động, tập cạnh có thể thay đổi theo dữ liệu, cấu hình hoặc trạng thái thực thi.

Ví dụ node `selectedPrice` đọc giá từ một nguồn được chọn:

~~~text
if region == "north":
    selectedPrice = northPrice
else:
    selectedPrice = southPrice
~~~

Khi `region` đổi từ `north` sang `south`, dependency của `selectedPrice` cũng đổi:
- Bỏ cạnh `northPrice → selectedPrice`.
- Thêm cạnh `southPrice → selectedPrice`.
- Giữ cạnh `region → selectedPrice`.

Nếu chỉ cập nhật giá trị mà không cập nhật cạnh, một thay đổi tiếp theo ở `southPrice` có thể không làm `selectedPrice` bị invalidated; hoặc một thay đổi ở `northPrice` vẫn kích hoạt tính toán thừa.

## 2. Vì sao cấu trúc phụ thuộc cần thay đổi?

Dependency động xuất hiện trong nhiều tình huống:

- **Nhánh điều kiện:** công thức chỉ đọc một nhánh theo feature flag, loại tài khoản hoặc cấu hình.
- **Truy vấn động:** filter, join hoặc projection được thêm/bỏ theo yêu cầu.
- **Build graph:** thay đổi source file làm thay đổi tập module hoặc target cần build.
- **Workflow:** một task tạo thêm task con sau khi nhận kết quả trung gian.
- **Reactive UI:** component chỉ subscribe tới dữ liệu mà nhánh hiển thị hiện tại cần.
- **Incremental analysis:** rule engine phát hiện thêm hoặc bỏ rule phụ thuộc.
- **Data lineage:** một phép biến đổi thay nguồn dữ liệu hoặc schema đầu vào.

Ví dụ một báo cáo có hai cách tính:
- Chế độ `basic`: chỉ đọc doanh thu.
- Chế độ `detailed`: đọc doanh thu, chiết khấu và chi phí vận chuyển.

Khi chuyển từ basic sang detailed, graph phải thêm hai dependency. Khi chuyển ngược lại, graph cần tháo chúng để các thay đổi ở hai nguồn đó không còn làm báo cáo basic bị tính lại.

## 3. Phân biệt thay đổi giá trị và thay đổi cấu trúc

Hai loại thay đổi có thể xảy ra riêng hoặc đồng thời.

| Loại thay đổi | Ví dụ | Hành động |
| --- | --- | --- |
| Value change | Giá sản phẩm đổi từ 10 lên 12 | Invalidate các dependent hiện tại |
| Dependency change | Công thức chuyển từ đọc A sang đọc B | Tháo cạnh A, thêm cạnh B |
| Formula change | Thay công thức tính thuế | Đánh dấu node và downstream dirty |
| Node lifecycle change | Thêm hoặc bỏ một bước workflow | Cập nhật node, cạnh và trạng thái liên quan |
| Schema/type change | Output đổi kiểu hoặc contract | Kiểm tra tương thích và có thể rebuild downstream |

Value change không nhất thiết làm cấu trúc graph đổi. Dependency change có thể giữ nguyên output hiện tại nhưng vẫn phải cập nhật cạnh để những thay đổi sau được truyền đúng.

Ví dụ `selectedPrice` đổi dependency từ A sang B, nhưng A và B hiện có cùng giá trị 100. Output vẫn là 100; tuy nhiên, cạnh A phải được tháo và cạnh B phải được thêm. Nếu không, graph sẽ phản ứng sai với input ở lần tiếp theo.

## 4. Theo dõi dependency bằng cách quan sát lần đọc

Một cách phổ biến để xây graph động là ghi nhận node nào được đọc trong lúc một computation chạy.

Thay vì yêu cầu người viết công thức khai báo thủ công mọi cạnh, runtime cung cấp một đối tượng `Reader`:

~~~text
compute(reader):
    mode = reader.get("mode")

    if mode == "basic":
        return reader.get("revenue")

    return reader.get("revenue")
         - reader.get("discount")
         + reader.get("shipping")
~~~

Mỗi lời gọi `reader.get(id)`:
1. Ghi `id` vào tập dependency được quan sát của lần tính hiện tại.
2. Đảm bảo node đó có giá trị hợp lệ.
3. Trả giá trị cho computation.

Khi computation hoàn tất thành công, runtime so sánh tập dependency mới với tập cũ:

~~~mermaid
flowchart TD
    A["Bắt đầu tính node N"] --> B["Tạo observedDependencies rỗng"]
    B --> C["Formula gọi reader.get(X)"]
    C --> D["Ghi X vào observedDependencies"]
    D --> E["Tính xong formula"]
    E --> F["So sánh dependencies cũ/mới"]
    F --> G["Tháo cạnh không còn dùng"]
    G --> H["Thêm cạnh mới"]
    H --> I["Commit giá trị và graph mới"]
~~~

Chỉ những dependency thực sự được đọc trong lần tính thành công mới được giữ lại. Nhánh điều kiện không chạy sẽ không tạo cạnh.

Formula nên thuần (pure) và có kết quả xác định theo các dependency đã đọc. Runtime có thể chạy lại formula nhiều lần do invalidation, retry hoặc phục hồi; nếu formula gửi email, ghi database hay thực hiện side effect trực tiếp, các thao tác đó có thể lặp. Hãy đưa side effect sang một stage riêng có idempotency key hoặc transaction phù hợp.

### 4.1. Đọc có điều kiện

Giả sử công thức là:

~~~text
if enabled:
    return sourceA
else:
    return sourceB
~~~

Khi `enabled=true`, dependency là `{enabled, sourceA}`. Khi `enabled=false`, dependency mới là `{enabled, sourceB}`.

Đây là điểm cốt lõi của dynamic dependency tracking: **đồ thị phản ánh đường thực thi thực tế của computation**, không chỉ danh sách input có thể tồn tại.

### 4.2. Đọc lồng nhau

Nếu node A đọc B và B đọc C, A phụ thuộc trực tiếp vào B; nó không nhất thiết phải có cạnh trực tiếp tới C. Thay đổi C làm B bị invalidated, sau đó A bị invalidated qua cạnh B → A.

Giữ cạnh trực tiếp đúng theo quan hệ đọc giúp graph dễ giải thích, dễ debug và tránh thêm các cạnh bắc cầu không cần thiết.

## 5. Invalidation và recomputation

Khi một nguồn thay đổi, runtime thường không tính lại ngay mọi node. Nó đánh dấu các node downstream là dirty.

### 5.1. Invalidation

Từ node thay đổi, đi theo các cạnh dependents và đánh dấu mọi node có thể bị ảnh hưởng:

~~~text
invalidate(source):
    queue = dependents(source)

    while queue is not empty:
        node = queue.removeFirst()

        if node is not dirty:
            node.dirty = true
            queue.addAll(dependents(node))
~~~

Nếu graph có V node và E cạnh, một lần duyệt affected subgraph có chi phí O(Va + Ea), trong đó Va/Ea là số node/cạnh thực sự bị ảnh hưởng. Chi phí có thể nhỏ hơn nhiều so với duyệt toàn graph.

### 5.2. Recomputation

Khi downstream yêu cầu giá trị, runtime tính lại node dirty theo thứ tự dependency:

~~~text
evaluate(node):
    if node is clean:
        return cachedValue

    for dependency in node.dependencies:
        evaluate(dependency)

    newValue = node.compute(reader)
    commit(newValue)
    mark node clean

    if newValue changed:
        invalidate dependents(node)

    return newValue
~~~

Đây là mô hình lazy recomputation: thay đổi chỉ đánh dấu dirty; computation diễn ra khi kết quả được yêu cầu. Một scheduler khác có thể chủ động tính lại ngay sau invalidation để giảm latency ở lần đọc tiếp theo.

### 5.3. Invalidate không đồng nghĩa phải tính lại

Một node dirty chỉ có nghĩa cache hiện tại không còn được tin cậy. Khi evaluate:
- Nếu output thay đổi, downstream cần được invalidated.
- Nếu output không đổi, downstream có thể tiếp tục dùng cache.
- Nếu dependency thay đổi nhưng output giữ nguyên, graph vẫn phải cập nhật cạnh mới.

Việc so sánh output cần semantics rõ. Với object lớn, có thể dùng equality, content hash hoặc version từ nguồn; không nên dựa vào identity reference nếu object mutable.

## 6. Cập nhật cạnh an toàn

Giả sử dependency cũ của node N là `{mode, northPrice}` và dependency mới là `{mode, southPrice}`.

Ta tính:
- `removed = oldDependencies - newDependencies`.
- `added = newDependencies - oldDependencies`.
- `retained = oldDependencies ∩ newDependencies`.

Sau đó:
1. Xác minh các node mới tồn tại và có thể đọc.
2. Kiểm tra thay đổi không tạo chu trình.
3. Gỡ N khỏi `dependents` của các node bị bỏ.
4. Thêm N vào `dependents` của node mới.
5. Thay tập dependency của N.
6. Commit output và trạng thái sạch.

Không nên tháo toàn bộ cạnh cũ trước khi computation mới thành công. Nếu computation lỗi giữa chừng, graph cũ vẫn là mô tả hợp lệ của output/cache cũ; runtime có thể giữ node dirty và thử lại sau.

### 6.1. Commit graph và value như một đơn vị

Trong runtime đơn luồng, có thể thực hiện cập nhật cạnh và giá trị trong cùng một critical section. Trong runtime đa luồng, cần đảm bảo reader không quan sát một graph ở trạng thái nửa cũ nửa mới.

Các cách thường dùng:
- Lock quanh graph mutation và commit.
- Copy-on-write graph snapshot rồi publish atomically.
- Graph epoch/version và optimistic validation.
- Transaction hoặc checkpoint barrier cho state và topology.

Cách chọn phụ thuộc kích thước graph, số lần cập nhật và yêu cầu latency.

## 7. Phát hiện chu trình khi dependency thay đổi

Một graph vốn là DAG có thể trở thành cyclic sau khi formula hoặc nhánh điều kiện thay đổi.

Ví dụ ban đầu:
- A phụ thuộc B.
- B phụ thuộc C.

Nếu công thức C được sửa để đọc A, graph trở thành A → B → C → A.

~~~mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> C["C"]
    C --> A
~~~

Khi đánh giá đệ quy, runtime có thể giữ tập node đang nằm trên call stack. Nếu một node xuất hiện lần thứ hai trước khi lần đánh giá trước hoàn tất, đã phát hiện cycle.

Các cách khác:
- Kiểm tra đường đi từ dependency mới tới node đang cập nhật trước khi thêm cạnh.
- Chạy DFS/Tarjan để phát hiện strongly connected components.
- Từ chối graph mutation nếu tạo cycle.

Nếu hệ thống hỗ trợ fixed-point computation, chu trình có thể có semantics hợp lệ, nhưng cần định nghĩa lattice, monotonicity, convergence và giới hạn iteration. Không nên mặc định mọi cycle đều có thể giải quyết bằng cách lặp.

## 8. Topological scheduling và affected subgraph

Sau invalidation, scheduler cần tính lại node theo thứ tự dependency. Nếu A và B độc lập, chúng có thể chạy song song; C chỉ chạy sau khi cả hai sẵn sàng.

~~~mermaid
flowchart TD
    A["A dirty"] --> C["C dirty"]
    B["B dirty"] --> C
    C --> D["D dirty"]
    A --> X["Có thể tính song song"]
    B --> X
~~~

Một scheduler có thể:
1. Xác định tập dirty node cần thiết cho output đang được yêu cầu.
2. Lấy các node có dependency đã sạch hoặc đã hoàn tất.
3. Đưa chúng vào ready queue.
4. Chạy các node độc lập song song.
5. Khi một node hoàn tất, cập nhật indegree/ready state của dependent.
6. Dừng khi target sạch hoặc gặp lỗi.

Nếu graph động thay đổi trong lúc scheduler đang chạy, ready queue cần gắn graph epoch. Task được lập lịch theo epoch cũ có thể cần hủy hoặc kiểm tra lại trước khi commit.

## 9. Cache và version của node

Cache chỉ hợp lệ nếu mọi dependency liên quan vẫn ở phiên bản mà computation đã đọc.

Một node có thể lưu:
- Output value.
- Node version.
- Version của từng dependency tại thời điểm tính.
- Graph epoch hoặc formula version.
- Timestamp/checkpoint nếu cần.

Một cách xác thực:

~~~text
cacheValid(node):
    for dependency in node.dependencies:
        if dependency.version != node.observedVersion[dependency]:
            return false

    return node.formulaVersion == node.cachedFormulaVersion
~~~

Dirty flag giúp invalidation nhanh; dependency versions giúp phát hiện thay đổi bị bỏ sót hoặc xác thực khi dùng snapshot. Có thể kết hợp cả hai.

### 9.1. Output bằng nhau nhưng dependency khác nhau

Nếu node chuyển từ đọc A sang B và cả hai cho cùng giá trị, downstream không nhất thiết cần chạy lại. Tuy vậy:
- Dependency edge phải đổi.
- Observed dependency version phải được cập nhật.
- Cache cần ghi nhận graph/formula revision mới.
- Lần thay đổi tiếp theo ở B phải invalidated node.

Đây là lý do không thể chỉ so sánh output rồi bỏ qua topology update.

### 9.2. Mutable value và cache sai

Nếu node trả một object mutable rồi object bị sửa tại chỗ, equality có thể không phát hiện output đã đổi. Nên ưu tiên immutable value, defensive copy hoặc version/hash được quản lý rõ ràng.

## 10. Ví dụ Java 17: đồ thị tự ghi nhận và thay dependency

Ví dụ sau xây một graph đơn giản:
- `mode` quyết định đọc `left` hay `right`.
- `selected` ghi nhận dependency thực tế qua `Reader`.
- `total` phụ thuộc vào `selected`.
- Khi mode đổi, graph tháo cạnh cũ và thêm cạnh mới.
- Khi source không còn là dependency, thay đổi ở source đó không invalidated nhánh này.

Ví dụ chạy trong một JVM và tuần tự hóa graph mutation bằng `synchronized`. Nó minh họa thuật toán, không phải engine phân tán hoàn chỉnh.

~~~java
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class DynamicIncrementalGraph {
    @FunctionalInterface
    public interface Reader {
        int get(String nodeId);
    }

    @FunctionalInterface
    public interface Formula {
        int compute(Reader reader);
    }

    private static final class Node {
        final String id;
        Formula formula; // null nghĩa là source node
        final Set<String> dependencies = new LinkedHashSet<>();
        final Set<String> dependents = new LinkedHashSet<>();
        int value;
        boolean initialized;
        boolean dirty;
        long version;

        Node(String id, Formula formula) {
            this.id = id;
            this.formula = formula;
        }
    }

    private final Map<String, Node> nodes = new LinkedHashMap<>();

    public synchronized void addSource(String id, int initialValue) {
        ensureAbsent(id);
        Node node = new Node(id, null);
        node.value = initialValue;
        node.initialized = true;
        node.version = 1;
        nodes.put(id, node);
    }

    public synchronized void addComputed(String id, Formula formula) {
        ensureAbsent(id);
        Node node = new Node(id, Objects.requireNonNull(formula));
        node.dirty = true;
        nodes.put(id, node);
    }

    public synchronized void replaceFormula(String id, Formula formula) {
        Node node = requireNode(id);
        if (node.formula == null) {
            throw new IllegalArgumentException(id + " is a source");
        }
        node.formula = Objects.requireNonNull(formula);
        node.dirty = true;
        invalidateDependents(id);
    }

    public synchronized void setSource(String id, int newValue) {
        Node node = requireNode(id);
        if (node.formula != null) {
            throw new IllegalArgumentException(id + " is computed");
        }

        if (!node.initialized || node.value != newValue) {
            node.value = newValue;
            node.initialized = true;
            node.version++;
            invalidateDependents(id);
        }
    }

    public synchronized int get(String id) {
        return evaluate(id, new LinkedHashSet<>());
    }

    public synchronized Set<String> dependenciesOf(String id) {
        return Set.copyOf(requireNode(id).dependencies);
    }

    private int evaluate(String id, Set<String> visiting) {
        Node node = requireNode(id);

        if (node.initialized && !node.dirty) {
            return node.value;
        }

        if (!visiting.add(id)) {
            throw new IllegalStateException(
                "Dependency cycle detected at " + id
            );
        }

        try {
            if (node.formula == null) {
                if (!node.initialized) {
                    throw new IllegalStateException(
                        "Source has no value: " + id
                    );
                }
                node.dirty = false;
                return node.value;
            }

            Set<String> observed = new LinkedHashSet<>();
            int nextValue = node.formula.compute(dependencyId -> {
                observed.add(dependencyId);
                return evaluate(dependencyId, visiting);
            });

            // Chỉ thay cạnh sau khi formula hoàn tất thành công.
            for (String oldDependency :
                    new ArrayList<>(node.dependencies)) {
                if (!observed.contains(oldDependency)) {
                    requireNode(oldDependency).dependents.remove(id);
                }
            }

            for (String newDependency : observed) {
                requireNode(newDependency).dependents.add(id);
            }

            node.dependencies.clear();
            node.dependencies.addAll(observed);

            boolean changed =
                !node.initialized || node.value != nextValue;

            node.value = nextValue;
            node.initialized = true;
            node.dirty = false;

            if (changed) {
                node.version++;
                invalidateDependents(id);
            }

            return node.value;
        } finally {
            visiting.remove(id);
        }
    }

    private void invalidateDependents(String id) {
        ArrayDeque<String> queue =
            new ArrayDeque<>(requireNode(id).dependents);
        Set<String> visited = new HashSet<>();

        while (!queue.isEmpty()) {
            String dependentId = queue.removeFirst();
            if (!visited.add(dependentId)) {
                continue;
            }

            Node dependent = requireNode(dependentId);
            dependent.dirty = true;
            queue.addAll(dependent.dependents);
        }
    }

    private void ensureAbsent(String id) {
        if (nodes.containsKey(id)) {
            throw new IllegalArgumentException(
                "Duplicate node: " + id
            );
        }
    }

    private Node requireNode(String id) {
        Node node = nodes.get(id);
        if (node == null) {
            throw new IllegalArgumentException(
                "Unknown node: " + id
            );
        }
        return node;
    }

    public static void main(String[] args) {
        DynamicIncrementalGraph graph =
            new DynamicIncrementalGraph();

        graph.addSource("mode", 0);
        graph.addSource("left", 10);
        graph.addSource("right", 20);

        graph.addComputed("selected", reader ->
            reader.get("mode") == 0
                ? reader.get("left")
                : reader.get("right")
        );

        graph.addComputed("total", reader ->
            Math.multiplyExact(reader.get("selected"), 2)
        );

        System.out.println("initial=" + graph.get("total"));
        graph.setSource("left", 11);
        System.out.println("after left update=" + graph.get("total"));

        graph.setSource("mode", 1);
        System.out.println("after mode switch=" + graph.get("total"));
        System.out.println(
            "selected dependencies=" + graph.dependenciesOf("selected")
        );

        // left không còn là dependency của selected.
        graph.setSource("left", 12);
        System.out.println("after unused left update=" + graph.get("total"));

        graph.setSource("right", 21);
        System.out.println("after right update=" + graph.get("total"));
    }
}
~~~

Output:

~~~text
initial=20
after left update=22
after mode switch=40
selected dependencies=[mode, right]
after unused left update=40
after right update=42
~~~

### 10.1. Điều gì xảy ra khi mode đổi?

Ban đầu:
- `selected` đọc `mode` và `left`.
- `total` đọc `selected`.

Sau khi `mode=1`:
1. `mode` invalidates `selected`.
2. `selected` chạy lại và đọc `mode`, `right`.
3. Runtime tháo cạnh `left → selected`.
4. Runtime thêm cạnh `right → selected`.
5. `selected` đổi giá trị từ 11 thành 20.
6. `total` bị invalidated và tính lại thành 40.

Khi `left` đổi từ 11 thành 12, `selected` không còn phụ thuộc vào `left`, nên `total` vẫn sạch và giữ giá trị 40. Khi `right` đổi thành 21, graph invalidates `selected` và `total`, kết quả mới là 42.

### 10.2. Giới hạn của ví dụ

- Giá trị node là `int`; production thường cần generic type, error value và schema.
- `synchronized` đơn giản hóa concurrency bằng cách khóa graph trong lúc computation chạy; formula chậm có thể chặn các update khác.
- Cycle detection dùng call stack khi evaluate; graph lớn hoặc cập nhật hàng loạt có thể cần thuật toán kiểm tra topology riêng.
- Nếu formula ném exception, cạnh cũ được giữ và node vẫn dirty; runtime cần retry hoặc báo lỗi theo policy.
- Ví dụ chưa có remove node, persistence, distributed ownership, cancellation hoặc scheduler song song.
- `version` là minh họa; hệ thống thực cần xác định version thay đổi theo output, topology, formula hay graph epoch.

## 11. Cập nhật node và công thức khi graph đang chạy

Dependency tracking qua lần đọc xử lý được việc một formula chuyển nhánh. Nhưng một runtime còn có thể cần thêm, bỏ hoặc thay formula.

### 11.1. Thay formula

Khi công thức của node đổi:
1. Tăng `formulaVersion`.
2. Đánh dấu node dirty.
3. Invalidate downstream.
4. Chạy formula mới.
5. Ghi nhận dependency mới.
6. Chỉ publish output sau khi tính thành công.

Không nên xóa cache và cạnh cũ ngay khi bắt đầu compile/prepare formula mới. Nếu formula mới lỗi, runtime vẫn cần biết trạng thái trước đó để rollback hoặc giữ graph ở trạng thái failed rõ ràng.

### 11.2. Thêm node

Khi thêm node:
- Cấp ID duy nhất.
- Xác định owner/partition nếu chạy phân tán.
- Kiểm tra dependency mà formula có thể đọc.
- Đăng ký node vào graph epoch mới.
- Chỉ cho dependent quan sát node sau khi node được publish hợp lệ.

### 11.3. Xóa node

Không nên xóa node đang có dependent mà không xử lý các cạnh còn lại. Có thể:
- Từ chối xóa khi còn dependent.
- Cascade invalidation và đánh dấu dependent lỗi.
- Thay node bằng tombstone hoặc fallback value.
- Cập nhật công thức dependent trước rồi mới xóa.

Chọn policy theo semantics của ứng dụng. Một node nguồn bị xóa có thể làm cả nhánh downstream không còn giá trị.

## 12. Graph epoch và snapshot nhất quán

Trong môi trường concurrent, computation có thể bắt đầu trên graph cũ rồi hoàn tất sau khi graph đã đổi. Nếu publish output mà không kiểm tra, kết quả cũ có thể ghi đè kết quả mới.

Một cách là gắn `graphEpoch`:
- Mỗi lần thay đổi cấu trúc graph, tăng epoch.
- Task ghi lại epoch lúc bắt đầu.
- Khi hoàn tất, so sánh epoch hiện tại với epoch lúc bắt đầu.
- Nếu khác, kiểm tra dependency versions hoặc bỏ kết quả và chạy lại.

~~~text
start:
    epoch = graph.currentEpoch
    dependencyVersions = snapshotVersions(node.dependencies)
    result = compute(snapshot)

commit:
    if epoch changed or dependencies changed:
        discard result
        reschedule node
    else:
        publish result
~~~

Không nhất thiết mọi thay đổi ở graph đều làm mọi computation phải chạy lại. Dependency version validation có thể cho phép commit nếu thay đổi nằm ngoài affected subgraph. Nhưng quy tắc validation phải rõ và tránh ABA: giá trị đổi A → B → A vẫn có thể mang version mới dù output quay về giá trị ban đầu.

## 13. Tính toán gia tăng trong môi trường phân tán

Khi graph trải trên nhiều worker, cần quản lý cả dependency và ownership.

### 13.1. Partition và ownership

Có thể phân partition theo node, key hoặc subgraph. Mỗi node state cần có một owner có thẩm quyền cập nhật. Nếu hai worker cùng publish output của node, revision và dependency edges có thể bị ghi đè.

### 13.2. Gửi invalidation qua network

Một node thay đổi có thể phát invalidation message tới dependent ở worker khác. Message nên mang:
- Node ID.
- Node version mới.
- Graph epoch.
- Change ID hoặc event ID.
- Partition/owner metadata.

Dependent có thể nhận duplicate hoặc message đảo thứ tự. Vì vậy cần version để bỏ invalidation cũ và cơ chế retry nếu message bị mất.

### 13.3. Recompute từ snapshot

Nếu worker đọc dependency ở nhiều thời điểm khác nhau, computation có thể kết hợp giá trị không thuộc cùng một snapshot. Ví dụ A đã là version 5 nhưng B vẫn là version 4 trong khi một transaction cập nhật cả hai.

Nếu nghiệp vụ cần consistency, dùng snapshot isolation, version vector, barrier hoặc checkpoint epoch. Nếu chỉ cần eventual consistency, phải chấp nhận và quan sát khoảng thời gian kết quả chưa hội tụ.

### 13.4. Phục hồi graph sau crash

State phục hồi có thể cần:
- Node values và versions.
- Dependency edges hoặc thông tin đủ để tái tạo chúng.
- Formula/schema version.
- Dirty/invalidation state.
- Graph epoch.
- Checkpoint của scheduler và task đang chạy.

Có thể persist cạnh trực tiếp hoặc khôi phục bằng cách replay/đánh giá formula để quan sát lại dependency. Re-evaluation giúp tránh lưu topology cũ, nhưng có thể tốn thời gian và cần input snapshot tương thích.

## 14. Lỗi và rollback khi cập nhật graph

Một lần recompute có thể thất bại vì:
- Dependency không tồn tại.
- Formula ném exception.
- Cycle mới xuất hiện.
- Schema/type không tương thích.
- Timeout hoặc cancellation.
- Worker mất ownership.
- Dependency đổi trong lúc computation chạy.

Một transaction cập nhật node nên có các giai đoạn:
1. Đọc snapshot dependency.
2. Tính output và tập dependency mới ở vùng tạm.
3. Kiểm tra graph constraints.
4. Xác thực dependency version/epoch.
5. Commit cạnh và output.
6. Phát invalidation tới downstream.

Nếu bước 2–4 thất bại, không publish một nửa graph mới. Giữ node dirty hoặc chuyển sang trạng thái failed để caller quyết định retry, fallback hay fail workflow.

## 15. Độ phức tạp và tối ưu

Gọi V là số node và E là số cạnh.

- Lưu graph bằng adjacency list: O(V + E).
- Invalidate affected subgraph: O(Va + Ea).
- Evaluate một node: phụ thuộc số dependency và chi phí formula.
- Topological sort toàn graph: O(V + E).
- Kiểm tra cycle bằng DFS: O(V + E) cho toàn graph; có thể tối ưu nếu chỉ kiểm tra cạnh mới.
- Rewire một node: O(d_old + d_new) với số dependency cũ/mới.

Các kỹ thuật tối ưu:
- Chỉ invalidate dependent khi output/version thực sự đổi.
- Batch nhiều source updates rồi invalidate hợp nhất.
- Cache dependency read set.
- Dùng topological index để phát hiện một số cạnh có thể tạo cycle.
- Dùng immutable graph snapshot hoặc copy-on-write cho read-heavy workload.
- Giới hạn fan-out và kích thước affected subgraph.
- Debounce nhiều thay đổi liên tiếp cùng một node.
- Ưu tiên recompute target đang được yêu cầu thay vì toàn bộ dirty graph.

### 15.1. Khi nào incremental computation không có lợi?

Nếu gần như mọi input đều thay đổi trong mỗi vòng, affected subgraph có thể gần bằng toàn graph. Chi phí tracking, version và invalidation khi đó có thể lớn hơn tính lại từ đầu.

Nên đo:
- Tỷ lệ node bị invalidated trên tổng node.
- Số node thực sự recomputed.
- Cache hit rate.
- Chi phí cập nhật topology.
- Thời gian chờ dependency.
- Tỷ lệ computation bị discard do epoch/version đổi.

## 16. Kiểm thử đồ thị phụ thuộc động

Các tình huống nên kiểm thử:

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Nhánh A được chọn rồi chuyển sang B | Cạnh A bị tháo, cạnh B được thêm |
| A và B có cùng output | Output giữ nguyên nhưng dependency vẫn đổi |
| Nguồn cũ thay đổi sau khi tháo cạnh | Không invalidate nhánh không còn đọc nguồn đó |
| Nguồn mới thay đổi | Node và downstream được invalidate |
| Formula ném exception | Không publish dependency set nửa chừng |
| Formula tạo chu trình | Runtime phát hiện và từ chối hoặc xử lý theo fixed-point policy |
| Nhiều source đổi cùng lúc | Invalidation không bị mất hoặc nhân lên vô ích |
| Formula đổi khi task đang chạy | Kết quả epoch cũ không ghi đè graph mới |
| Dependency bị xóa | Dependent được xử lý theo delete policy |
| Duplicate invalidation message | Version giúp xử lý idempotent |
| Worker mất ownership | Worker cũ không publish kết quả |
| Restart sau graph mutation | Topology và cache phục hồi nhất quán |

Một số bất biến quan trọng:
- Mỗi cạnh được lưu phải tương ứng với dependency hợp lệ.
- Mỗi dependency phải có reverse edge tương ứng trong `dependents`.
- Không có cycle nếu runtime chỉ hỗ trợ DAG.
- Node clean phải có output hợp lệ cho dependency/formula version hiện tại.
- Thay đổi ở node không còn là dependency không được làm nhánh đó recompute.
- Kết quả từ graph epoch cũ không được ghi đè kết quả mới hơn.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ cập nhật giá trị, không cập nhật cạnh | Invalidation sau này thiếu hoặc thừa | Theo dõi dependency trong mỗi lần evaluate |
| Giữ cạnh của mọi nhánh có thể chạy | Tính lại nhiều node không liên quan | Ghi nhận các dependency thực sự được đọc |
| Xóa cạnh cũ trước khi formula mới thành công | Graph mất tính nhất quán khi computation lỗi | Stage dependency set rồi commit sau |
| Chỉ so sánh output để quyết định graph có đổi không | Bỏ sót thay đổi topology khi output bằng nhau | So sánh và commit dependency set riêng |
| Không kiểm tra cycle khi thêm cạnh | Scheduler có thể lặp vô hạn | DFS/call-stack detection hoặc fixed-point semantics |
| Recompute toàn graph cho mọi input | Tốn CPU và tăng latency | Invalidate affected subgraph |
| Publish kết quả task cũ sau graph update | Cache bị ghi đè ngược | Graph epoch và dependency version validation |
| Dùng object mutable trong cache | Không phát hiện thay đổi nội dung | Immutable value hoặc version/hash |
| Cho nhiều worker cùng sở hữu một node | Lost update và cạnh không nhất quán | Ownership và atomic commit |
| Persist output mà quên dependency topology | Phục hồi sai invalidation | Persist edge/version hoặc tái tạo có kiểm soát |

## 18. Bài tập tự luyện

**Bài 1 — Xác định dependency động.**

Formula chọn `northPrice` khi `region=north`, ngược lại chọn `southPrice`. Hãy viết tập dependency trong hai trường hợp.

*Gợi ý:* `{region, northPrice}` và `{region, southPrice}`.

**Bài 2 — Invalidation.**

Graph có A → C, B → C, C → D và X → Y. Nếu A đổi, node nào cần dirty?

*Gợi ý:* C và D. X/Y không liên quan.

**Bài 3 — Output không đổi.**

Node N chuyển từ đọc A sang B; cả hai đang có giá trị 100. Vì sao vẫn phải cập nhật cạnh?

*Gợi ý:* Lần thay đổi sau ở B phải invalidate N; thay đổi ở A không còn được truyền tới N.

**Bài 4 — Chu trình.**

A phụ thuộc B, B phụ thuộc C. Nếu formula của C bắt đầu đọc A, điều gì cần xảy ra?

*Gợi ý:* Phát hiện cycle trước khi commit graph mới; từ chối mutation hoặc dùng fixed-point semantics đã được thiết kế rõ.

**Bài 5 — Lazy recomputation.**

Một source đổi nhưng không ai đọc output downstream. Runtime có cần tính lại ngay tất cả node không?

*Gợi ý:* Không nhất thiết. Có thể đánh dấu dirty rồi tính lại khi output được yêu cầu, nếu latency contract cho phép.

**Bài 6 — Graph epoch.**

Một task bắt đầu ở epoch 10, graph đổi lên epoch 11 trước khi task hoàn tất. Vì sao không nên publish vô điều kiện kết quả của task?

*Gợi ý:* Task có thể đã dùng dependency hoặc formula cũ. Cần validate dependency versions/epoch rồi commit hoặc reschedule.

**Bài 7 — Dependency bị bỏ.**

Node N từng đọc A và B. Sau một lần evaluate, nó chỉ đọc A. Cần thay đổi reverse edge nào?

*Gợi ý:* Xóa N khỏi `B.dependents`, giữ N trong `A.dependents` và thay dependency set của N.

## Kết luận

**Đồ thị phụ thuộc động** cho phép cấu trúc tính toán thay đổi theo dữ liệu, điều kiện và workflow. Runtime theo dõi các node thực sự được đọc, so sánh dependency set sau mỗi lần evaluate thành công, tháo cạnh cũ và thêm cạnh mới. Khi input thay đổi, invalidation chỉ lan qua affected subgraph; scheduler tính lại node cần thiết theo thứ tự phụ thuộc.

Để graph luôn đúng, cần tách value change khỏi topology change, commit dependency edges cùng output theo một ranh giới nhất quán, phát hiện cycle, quản lý cache/version và loại kết quả được tính trên graph epoch cũ. Trong môi trường phân tán, ownership, snapshot consistency, idempotent invalidation và recovery của topology cũng quan trọng như phục hồi giá trị. Java 17 minh họa cách quan sát dependency bằng Reader; production engine cần mở rộng thêm persistence, concurrency control, scheduling và policy lỗi phù hợp.
