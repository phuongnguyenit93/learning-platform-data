# Theo dõi phụ thuộc giữa dữ liệu đầu vào và kết quả

Trong dataflow, một kết quả thường được tạo từ nhiều đầu vào và kết quả trung gian. Khi một đầu vào thay đổi, hệ thống cần biết những kết quả nào bị ảnh hưởng để cập nhật chúng. Nếu tính lại toàn bộ pipeline sau mỗi thay đổi, công việc có thể rất tốn kém. Nếu chỉ cập nhật node nhận dữ liệu trực tiếp mà bỏ qua các node phụ thuộc phía sau, kết quả sẽ trở nên không nhất quán.

**Theo dõi phụ thuộc (dependency tracking)** là việc ghi nhận quan hệ giữa dữ liệu, phép tính và kết quả được tạo ra từ chúng. Nhờ quan hệ này, hệ thống có thể truyền thông tin thay đổi qua đồ thị, vô hiệu hóa kết quả cũ và chỉ tính lại phần cần thiết.

Bài học thuộc chương **Tính toán gia tăng** của module DATAFLOW_PROGRAMMING. Trọng tâm là mô hình hóa dependency graph, lưu quan hệ phụ thuộc thuận và ngược, phát hiện vùng bị ảnh hưởng, chọn thời điểm tính lại, xử lý dependency động và giữ tính nhất quán khi dữ liệu thay đổi liên tục hoặc được xử lý phân tán.

## 1. Vì sao phải theo dõi phụ thuộc?

Xét một phép tính tổng tiền hóa đơn:

~~~text
subtotal = price * quantity
tax      = subtotal * taxRate
total    = subtotal + tax
~~~

Kết quả total phụ thuộc vào subtotal và tax; subtotal phụ thuộc vào price và quantity; tax phụ thuộc vào subtotal và taxRate.

~~~mermaid
flowchart LR
    P["price"] --> S["subtotal"]
    Q["quantity"] --> S
    S --> T["tax"]
    R["taxRate"] --> T
    S --> O["total"]
    T --> O
~~~

Nếu price thay đổi, các kết quả subtotal, tax và total đều có thể thay đổi. quantity và taxRate không đổi, nhưng kết quả tax vẫn bị ảnh hưởng gián tiếp thông qua subtotal.

Nếu hệ thống không lưu quan hệ phụ thuộc, nó có thể phải:
- Tính lại mọi node trong đồ thị, kể cả nhánh không liên quan.
- Dựa vào mã ứng dụng để nhớ thủ công node nào cần cập nhật.
- Bỏ sót kết quả phụ thuộc gián tiếp.
- Giữ cache cũ sau khi input đã thay đổi.
- Không biết phải phát lại output nào cho downstream.

Dependency tracking cung cấp thông tin có cấu trúc để xử lý các tình huống này.

## 2. Dependency graph: node nào phụ thuộc vào node nào?

Một dependency graph thường là đồ thị có hướng. Nếu kết quả B cần giá trị A để tính, ta biểu diễn cạnh:

~~~text
A -> B
~~~

Cạnh đi theo hướng dữ liệu hoặc dependency: A là upstream, B là downstream. Một node có thể có nhiều dependency; một node đầu vào có thể ảnh hưởng đến nhiều kết quả.

Trong ví dụ hóa đơn:
- price -> subtotal
- quantity -> subtotal
- subtotal -> tax
- taxRate -> tax
- subtotal -> total
- tax -> total

Hai cách nhìn quan trọng:

**Dependency thuận (forward dependencies):** node cần những node nào để tính kết quả của nó? Ví dụ total cần subtotal và tax.

**Dependency ngược (reverse dependencies/dependents):** nếu node thay đổi, những node nào cần được xem xét lại? Ví dụ subtotal ảnh hưởng đến tax và total.

| Quan hệ | Câu hỏi | Cách dùng |
|---|---|---|
| Dependencies | Node này đọc dữ liệu từ đâu? | Tính toán theo thứ tự upstream trước |
| Dependents | Thay đổi node này ảnh hưởng tới ai? | Lan truyền invalidation/update |
| Transitive dependencies | Node này phụ thuộc gián tiếp vào những nguồn nào? | Phân tích nguồn gốc và phạm vi ảnh hưởng |
| Transitive dependents | Những kết quả nào có thể bị ảnh hưởng phía sau? | Chọn vùng cần tính lại |

Đồ thị thường được giữ dưới dạng adjacency list để duyệt hiệu quả. Mỗi node lưu tập dependency trực tiếp; một cấu trúc reverse index lưu các dependent trực tiếp.

## 3. Dependency trực tiếp và phụ thuộc bắc cầu

Giả sử:

~~~mermaid
flowchart LR
    A["A: input"] --> B["B: normalize"]
    B --> C["C: aggregate"]
    C --> D["D: report"]
    A --> E["E: audit"]
~~~

Các dependency trực tiếp:
- B phụ thuộc A.
- C phụ thuộc B.
- D phụ thuộc C.
- E phụ thuộc A.

Nếu A thay đổi, các dependent trực tiếp là B và E. Nhưng vùng ảnh hưởng bắc cầu còn có C và D qua chuỗi A → B → C → D.

Một hệ thống có thể lưu cạnh trực tiếp rồi duyệt đồ thị khi có thay đổi. Cách này tránh phải lưu mọi cặp phụ thuộc bắc cầu, vốn có thể làm metadata tăng mạnh. Với đồ thị rất lớn hoặc nhiều truy vấn ảnh hưởng lặp lại, có thể bổ sung reachability index hoặc cache vùng ảnh hưởng, nhưng phải cập nhật chúng khi topology đổi.

Không nên nhầm:
- **Direct dependent:** node nhận cạnh trực tiếp từ node thay đổi.
- **Transitive dependent:** node có đường đi từ node thay đổi tới nó.
- **Unrelated node:** không có đường phụ thuộc từ node thay đổi, nên không cần invalidation chỉ vì thay đổi đó.

## 4. Theo dõi thay đổi bằng reverse dependency index

Khi input thay đổi, hệ thống thường cần đi theo chiều ngược với chiều tính toán: từ nguồn thay đổi tới các kết quả downstream.

Một thuật toán invalidation cơ bản:

~~~text
invalidate(source):
    queue = dependents[source]
    visited = empty set

    while queue is not empty:
        node = queue.removeFirst()

        if node already in visited:
            continue

        add node to visited
        mark node DIRTY
        add dependents[node] to queue
~~~

Thuật toán dùng breadth-first traversal hoặc depth-first traversal đều được. Tập visited giúp tránh xử lý lặp node khi một kết quả có nhiều đường phụ thuộc từ cùng một nguồn.

Ví dụ subtotal có thể đi tới total trực tiếp và gián tiếp qua tax. Khi price thay đổi, total có thể được gặp từ hai đường. Nó chỉ cần được đánh dấu dirty một lần.

Độ phức tạp của một lần lan truyền invalidation thường là O(Va + Ea), với Va và Ea là số node và cạnh trong vùng bị ảnh hưởng. Đây là chi phí theo vùng ảnh hưởng, không nhất thiết theo toàn bộ đồ thị.

## 5. Invalidation và recomputation là hai bước khác nhau

Theo dõi phụ thuộc không bắt buộc phải tính lại ngay. Một kiến trúc phổ biến tách thành hai giai đoạn:

1. **Invalidate:** đánh dấu kết quả cũ không còn đáng tin vì một dependency đã thay đổi.
2. **Recompute:** khi kết quả được yêu cầu hoặc khi scheduler quyết định, tính lại từ dependency mới nhất.

~~~mermaid
flowchart TD
    I["Input changes"] --> V["Find reverse dependencies"]
    V --> D["Mark affected nodes DIRTY"]
    D --> Q{"Is result requested now?"}
    Q -->|Yes| R["Recompute upstream first"]
    Q -->|No| W["Keep dirty until needed"]
    R --> C["Cache new result"]
    C --> O["Publish updated output"]
~~~

Node có thể có các trạng thái:
- CLEAN: cache phản ánh các dependency hiện hành.
- DIRTY: một hoặc nhiều dependency đã thay đổi; cache không còn hợp lệ.
- COMPUTING: đang được tính lại.
- FAILED: lần tính gần nhất thất bại; chính sách retry hoặc giữ lỗi được áp dụng.

Tên trạng thái cụ thể phụ thuộc runtime. Điều quan trọng là không được trả cache cũ như thể nó vẫn sạch sau khi dependency đã thay đổi.

### Vì sao không xóa cache ngay?

Giữ cache cũ cùng cờ dirty có thể hữu ích:
- Có thể so sánh kết quả cũ và mới để phát delta.
- Có thể hiển thị stale value trong lúc tính lại nếu sản phẩm cho phép.
- Có thể kiểm tra output có thực sự đổi không.
- Có thể phục vụ rollback hoặc audit.

Nếu consumer yêu cầu dữ liệu nhất quán nghiêm ngặt, node dirty phải được tính lại trước khi trả kết quả. Nếu chấp nhận stale-while-revalidate, cần công bố rõ giá trị đang hiển thị có thể cũ.

## 6. Eager và lazy recomputation

Sau invalidation, scheduler có thể tính lại ngay hoặc đợi tới khi có nhu cầu.

| Chiến lược | Hành vi | Phù hợp khi |
|---|---|---|
| **Eager/push recomputation** | Thay đổi lan tới downstream và kích hoạt tính lại ngay | Dashboard cần cập nhật nhanh, output phải được phát liên tục |
| **Lazy/pull recomputation** | Đánh dấu dirty; chỉ tính khi consumer đọc hoặc yêu cầu | Nhiều thay đổi liên tiếp, chỉ một phần kết quả được truy cập |
| **Hybrid** | Tính ngay cho output quan trọng, trì hoãn nhánh ít ưu tiên | Có nhiều SLA hoặc chi phí tính toán khác nhau |

Ví dụ, nếu price thay đổi 10 lần trong 100 ms, eager recomputation có thể tính subtotal, tax và total 10 lần. Lazy recomputation có thể gộp các thay đổi và chỉ tính một lần khi consumer yêu cầu giá trị mới nhất.

Đổi lại, lazy có thể làm consumer đầu tiên phải chờ tính lại. Eager có thể tạo nhiều output và tải sink cao hơn. Chọn chiến lược theo SLA, chi phí tính toán và ngữ nghĩa output.

## 7. Tính lại có chọn lọc thay vì chạy lại toàn bộ đồ thị

Giả sử đồ thị có 10.000 node nhưng một input chỉ ảnh hưởng tới 20 node. Dependency tracking cho phép:
1. Tìm vùng dependent của input.
2. Đánh dấu 20 node đó dirty.
3. Giữ cache của các node độc lập.
4. Khi tính lại, duyệt dependencies của node đích theo thứ tự hợp lệ.
5. Chỉ chạy formula của node dirty; node clean có thể dùng cache.

Điều này giảm CPU và độ trễ khi thay đổi cục bộ. Tuy nhiên, hiệu quả phụ thuộc vào độ chính xác của dependency graph. Nếu một node khai báo thiếu dependency, kết quả có thể sai. Nếu khai báo dependency quá rộng, hệ thống vẫn đúng nhưng invalidation lan quá xa và giảm lợi ích incremental computation.

| Cách xử lý | Khi một input thay đổi | Chi phí |
|---|---|---|
| Recompute toàn bộ | Tính lại tất cả node | Đơn giản nhưng thường tốn kém |
| Recompute theo vùng ảnh hưởng | Tính lại các dependent bắc cầu | Cần dependency metadata |
| Recompute theo demand | Chỉ tính node dirty được yêu cầu và upstream cần thiết | Tiết kiệm khi nhiều output không được đọc |

## 8. Dependency phải đủ chi tiết để phát hiện thay đổi đúng

Độ hạt (granularity) của dependency quyết định phạm vi invalidation.

Ví dụ một node xử lý toàn bộ bảng orders:
- Nếu khai báo phụ thuộc vào cả bảng, bất kỳ row nào thay đổi cũng có thể làm node dirty.
- Nếu theo dõi từng partition, thay đổi một partition chỉ invalidates kết quả dùng partition đó.
- Nếu theo dõi theo key, có thể chỉ cập nhật aggregate của một tài khoản.

| Granularity | Ưu điểm | Đánh đổi |
|---|---|---|
| Toàn dataset | Metadata ít, dễ quản lý | Invalidation rộng |
| Partition/shard | Cân bằng giữa độ chính xác và chi phí | Cần mapping partition |
| Key/record | Cập nhật rất cục bộ | Metadata lớn, cardinality cao |
| Field/column | Hữu ích cho projection và query plan | Phải theo dõi schema và lineage chi tiết |

Không phải lúc nào dependency càng nhỏ càng tốt. Tracking từng record có thể tạo metadata và chi phí cập nhật lớn hơn phần tính toán tiết kiệm được. Cần chọn granularity phù hợp với kích thước dữ liệu và mô hình truy vấn.

## 9. Dynamic dependencies: dependency có thể thay đổi theo dữ liệu

Một phép tính có thể chỉ đọc một nhánh tùy theo input:

~~~text
if mode == "fixed":
    result = fixedRate * amount
else:
    result = marketRate * amount
~~~

Nếu mode là fixed, kết quả hiện tại phụ thuộc vào fixedRate, không nhất thiết phụ thuộc marketRate. Khi mode đổi sang market, tập dependency thực tế cũng đổi.

Có hai chiến lược:
- **Static over-approximation:** khai báo cả fixedRate và marketRate luôn là dependency. Đơn giản và an toàn, nhưng có thể invalidates thừa.
- **Dynamic dependency tracking:** ghi nhận những node thực sự được đọc trong lần tính gần nhất, rồi thay dependency set sau lần recompute.

Dynamic tracking giúp tính lại chính xác hơn nhưng phức tạp:
1. Bắt đầu một lần evaluate và tạo tập dependency mới.
2. Mỗi lần đọc node khác, ghi nhận cạnh.
3. Khi evaluate thành công, thay dependency set cũ bằng tập mới.
4. Cập nhật reverse index tương ứng.
5. Nếu dependency thay đổi trong lúc evaluate, kiểm tra version và chạy lại khi cần.

Phải giữ dependency cũ cho tới khi lần tính mới hoàn tất hợp lệ. Nếu xóa cạnh cũ quá sớm rồi phép tính thất bại, hệ thống có thể mất đường invalidation cần thiết.

## 10. Thay đổi topology và quản lý dependency graph

Dependency graph không chỉ thay đổi khi giá trị input đổi. Một cấu hình hoặc schema mới có thể thay đổi chính các cạnh.

Ví dụ, một báo cáo trước đây tính từ bảng A và B; phiên bản mới thêm bảng C. Khi thay topology:
- Cập nhật dependency set của node.
- Xóa reverse edge cũ không còn dùng.
- Thêm reverse edge mới.
- Đánh dấu node và downstream dirty.
- Kiểm tra chu trình nếu mô hình yêu cầu DAG.
- Cập nhật version topology để output không trộn lẫn giữa hai cấu hình.

Nếu node bị xóa, phải dọn cả cạnh đi vào và cạnh đi ra, cache, timer, subscription và state liên quan. Chỉ xóa node khỏi map chính có thể để lại reverse reference gây memory leak hoặc invalidation nhầm.

Một lần thay topology nên có ranh giới commit rõ ràng: consumer không nên nhìn thấy nửa graph cũ và nửa graph mới.

## 11. Chu trình và dependency graph không phải lúc nào cũng là DAG

Nhiều hệ thống incremental computation yêu cầu DAG để có thứ tự tính toán topo rõ ràng. Nhưng một số dataflow có feedback hoặc phép tính lặp có chu trình.

Ví dụ:

~~~mermaid
flowchart LR
    A["State k"] --> B["Transform"]
    B --> C["State k+1"]
    C -->|"Feedback"| A
~~~

Nếu graph có chu trình, invalidation traversal vẫn có thể kết thúc nhờ visited, nhưng recomputation theo đệ quy thông thường có thể lặp vô hạn hoặc gặp trạng thái không xác định.

Có ba cách xử lý phổ biến:
- **Cấm cycle:** validate graph khi đăng ký dependency và từ chối cấu hình tạo chu trình.
- **Tách feedback bằng iteration boundary/delay:** mỗi vòng sử dụng state hoặc token của vòng trước, tạo ranh giới phiên bản rõ.
- **Fixed-point evaluation:** lặp tính toán đến khi state hội tụ theo điều kiện dừng đã định nghĩa.

Không nên vô tình cho phép cycle trong một engine vốn giả định DAG. Nếu cần fixed point, phải xác định convergence, giới hạn iteration, tolerance, side effect và cách xử lý khi không hội tụ.

## 12. Versioning: biết kết quả được tính từ input nào

Đánh dấu dirty là hữu ích, nhưng trong môi trường đồng thời, một node có thể bị thay đổi dependency trong lúc đang tính.

Ví dụ:
1. total bắt đầu tính từ price version 4.
2. Trong lúc tính, price được cập nhật lên version 5.
3. Lần tính cũ hoàn tất sau đó.
4. Nếu kết quả cũ được ghi đè vào cache mà không kiểm tra version, cache có thể bị coi là mới dù dựa trên input cũ.

Một giải pháp là gắn version/generation:
- Mỗi input hoặc node có version tăng khi thay đổi.
- Lần evaluate ghi lại version của các dependency đã đọc.
- Trước khi commit kết quả, kiểm tra các version vẫn giống lúc bắt đầu.
- Nếu có dependency đổi, bỏ kết quả hoặc đánh dấu dirty lại và tính lại.

~~~text
start evaluation:
  capturedVersions = versions(dependencies)

compute result

before publish:
  if currentVersions != capturedVersions:
      discard result and retry
  else:
      publish result with capturedVersions
~~~

Version có thể là counter đơn điệu trong một process, epoch theo partition hoặc offset/sequence từ nguồn. Trong hệ phân tán, cần xác định phạm vi version và thứ tự commit; một số hệ thống dùng snapshot isolation hoặc transaction để bảo đảm tính nhất quán.

## 13. Dependency tracking trong hệ phân tán

Khi node nằm trên nhiều worker hoặc service, dependency metadata cũng có thể phân tán. Thay đổi một partition cần thông báo cho các operator downstream đang phụ thuộc vào partition đó.

Các vấn đề cần giải quyết:
- **Routing:** thông báo invalidation đi tới owner của dependent.
- **Ordering:** invalidation của version mới không bị ghi đè bởi thông báo cũ đến muộn.
- **Deduplication:** một node có nhiều đường phụ thuộc từ cùng nguồn chỉ cần xử lý một lần cho cùng version.
- **Failure recovery:** nếu worker downstream offline, invalidation phải được lưu hoặc tái dựng sau restart.
- **Topology version:** message phải gắn với phiên bản graph phù hợp.
- **Backpressure:** burst invalidation không được tạo queue không giới hạn.

Một cách triển khai là phát change event có sourceId, sourceVersion, partition và topologyVersion. Downstream dùng sequence/version để bỏ thông báo cũ và coalesce nhiều thay đổi thành lần recompute mới nhất nếu semantics cho phép.

Nếu cần bảo đảm không bỏ invalidation, có thể lưu change log bền vững hoặc dùng checkpoint kết hợp offset. Một tín hiệu invalidation bị mất có thể khiến cache cũ tồn tại vô thời hạn nếu không có cơ chế kiểm tra version bổ sung.

## 14. Incremental update bằng delta khác với invalidation rồi recompute

Dependency tracking trả lời câu hỏi “kết quả nào bị ảnh hưởng?”. Nó chưa quyết định cách cập nhật kết quả.

Hai hướng phổ biến:

**Invalidate + recompute:** đánh dấu node dirty rồi chạy lại công thức từ dữ liệu hiện tại. Đơn giản, phù hợp khi công thức có thể tính lại nhanh.

**Delta propagation:** truyền phần thay đổi qua graph và cập nhật kết quả bằng delta. Ví dụ tổng hiện tại là 100; một record mới có giá trị +5 thì tổng mới là 105 mà không cần quét toàn bộ input.

~~~text
oldTotal = 100
inputDelta = +5
newTotal = oldTotal + inputDelta = 105
~~~

Delta propagation có thể nhanh hơn, nhưng phải xử lý:
- Insert, update và delete.
- Duplicate/replay delta.
- Thứ tự delta.
- Retract khi dữ liệu cũ bị sửa.
- State cần giữ để đảo ngược một thay đổi.
- Sai số số học và phép tính không có inverse.

Với phép sum, delta khá đơn giản. Với min, nếu phần tử nhỏ nhất bị xóa, chỉ biết giá trị min cũ là không đủ để tìm min mới; cần giữ cấu trúc bổ trợ hoặc recompute.

Dependency tracking và delta propagation có thể được kết hợp: graph xác định node bị ảnh hưởng, delta chỉ rõ phần thay đổi cần truyền.

## 15. Ví dụ Java 17: theo dõi dependency và tính lại có chọn lọc

Ví dụ dưới đây xây một DAG nhỏ cho phép tính hóa đơn. Engine lưu dependency thuận, reverse dependency, cache và cờ dirty. Khi price đổi, nó đánh dấu các kết quả downstream bị ảnh hưởng; khi total được yêu cầu, chỉ các node dirty cần thiết mới được tính lại.

~~~java
import java.util.ArrayDeque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Set;
import java.util.function.Function;

public class DependencyTrackingDemo {
    static final class Engine {
        // Node -> các node mà nó cần để tính.
        private final Map<String, Set<String>> dependencies = new HashMap<>();

        // Node -> các node phụ thuộc vào nó.
        private final Map<String, Set<String>> dependents = new HashMap<>();

        private final Map<String, Double> values = new HashMap<>();
        private final Map<String, Function<Map<String, Double>, Double>>
                formulas = new HashMap<>();
        private final Set<String> dirty = new HashSet<>();
        private final Set<String> evaluating = new HashSet<>();

        void defineInput(String name, double value) {
            if (formulas.containsKey(name)) {
                throw new IllegalArgumentException(
                        name + " đã là computed node");
            }

            dependencies.putIfAbsent(name, new HashSet<>());
            Double oldValue = values.put(name, value);

            if (oldValue == null || Double.compare(oldValue, value) != 0) {
                invalidateDependents(name);
            }
        }

        void defineComputed(
                String name,
                Set<String> requiredInputs,
                Function<Map<String, Double>, Double> formula) {

            for (String dependency : requiredInputs) {
                if (!dependencies.containsKey(dependency)) {
                    throw new IllegalArgumentException(
                            "Dependency chưa được định nghĩa: " + dependency);
                }
            }

            // Gỡ reverse edges cũ trước khi thay dependency set.
            Set<String> oldDependencies =
                    dependencies.getOrDefault(name, Set.of());
            for (String oldDependency : oldDependencies) {
                Set<String> oldDependents = dependents.get(oldDependency);
                if (oldDependents != null) {
                    oldDependents.remove(name);
                }
            }

            Set<String> newDependencies = new HashSet<>(requiredInputs);
            dependencies.put(name, newDependencies);
            formulas.put(name, formula);

            for (String dependency : newDependencies) {
                dependents.computeIfAbsent(
                        dependency, ignored -> new HashSet<>()).add(name);
            }

            dirty.add(name);
            invalidateDependents(name);
        }

        void setInput(String name, double value) {
            if (formulas.containsKey(name)) {
                throw new IllegalArgumentException(
                        "Không thể set trực tiếp computed node: " + name);
            }
            defineInput(name, value);
        }

        private void invalidateDependents(String source) {
            var queue = new ArrayDeque<>(
                    dependents.getOrDefault(source, Set.of()));
            Set<String> visited = new HashSet<>();

            while (!queue.isEmpty()) {
                String current = queue.removeFirst();
                if (!visited.add(current)) {
                    continue;
                }

                if (formulas.containsKey(current)) {
                    dirty.add(current);
                }

                queue.addAll(
                        dependents.getOrDefault(current, Set.of()));
            }
        }

        double evaluate(String name) {
            Function<Map<String, Double>, Double> formula =
                    formulas.get(name);

            if (formula == null) {
                Double input = values.get(name);
                if (input == null) {
                    throw new IllegalArgumentException(
                            "Node chưa có giá trị: " + name);
                }
                return input;
            }

            if (!dirty.contains(name) && values.containsKey(name)) {
                return values.get(name);
            }

            if (!evaluating.add(name)) {
                throw new IllegalStateException(
                        "Phát hiện dependency cycle tại " + name);
            }

            try {
                Map<String, Double> inputValues = new HashMap<>();
                for (String dependency :
                        dependencies.getOrDefault(name, Set.of())) {
                    inputValues.put(dependency, evaluate(dependency));
                }

                double result = formula.apply(Map.copyOf(inputValues));
                values.put(name, result);
                dirty.remove(name);
                return result;
            } finally {
                evaluating.remove(name);
            }
        }
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        engine.defineInput("price", 10.0);
        engine.defineInput("quantity", 3.0);
        engine.defineInput("taxRate", 0.10);

        engine.defineComputed(
                "subtotal",
                Set.of("price", "quantity"),
                values -> {
                    double result =
                            values.get("price") * values.get("quantity");
                    System.out.println("compute subtotal = " + result);
                    return result;
                });

        engine.defineComputed(
                "tax",
                Set.of("subtotal", "taxRate"),
                values -> {
                    double result =
                            values.get("subtotal") * values.get("taxRate");
                    System.out.println("compute tax = " + result);
                    return result;
                });

        engine.defineComputed(
                "total",
                Set.of("subtotal", "tax"),
                values -> {
                    double result =
                            values.get("subtotal") + values.get("tax");
                    System.out.println("compute total = " + result);
                    return result;
                });

        System.out.println("total = " + engine.evaluate("total"));

        System.out.println("-- update price --");
        engine.setInput("price", 12.0);
        System.out.println("total = " + engine.evaluate("total"));

        // Không có dependency nào đổi: kết quả được lấy từ cache.
        System.out.println("total cached = " + engine.evaluate("total"));
    }
}
~~~

Lưu thành **DependencyTrackingDemo.java**, biên dịch bằng **javac DependencyTrackingDemo.java** rồi chạy **java DependencyTrackingDemo** (Java 17 trở lên). Output dự kiến:

~~~text
compute subtotal = 30.0
compute tax = 3.0
compute total = 33.0
total = 33.0
-- update price --
compute subtotal = 36.0
compute tax = 3.6
compute total = 39.6
total = 39.6
total cached = 39.6
~~~

**Cách đọc ví dụ:**

- dependencies lưu các upstream node mà một computed node cần.
- dependents là reverse index để tìm các node bị ảnh hưởng khi input đổi.
- dirty đánh dấu cache cần tính lại.
- invalidateDependents duyệt toàn bộ dependent bắc cầu và dùng visited để không đánh dấu lặp.
- evaluate tính upstream trước; computed node sạch được lấy từ cache.
- Khi price đổi từ 10 lên 12, subtotal, tax và total bị dirty. Khi yêu cầu total, chúng được tính lại theo thứ tự phụ thuộc.
- Lần gọi evaluate("total") tiếp theo không có thay đổi nên không chạy lại formula.

**Giới hạn:** ví dụ là engine DAG nhỏ, chạy tuần tự trong một JVM. Nó phát hiện cycle khi evaluate chứ chưa validate topology trước khi chạy; không có version chống race, transaction, persistence, dynamic dependency, delta propagation hoặc distributed invalidation. Cấu trúc HashMap và HashSet không được bảo vệ cho truy cập đồng thời. Runtime production cần đồng bộ graph mutation, version hóa kết quả và phối hợp checkpoint/commit với nguồn và sink.

## 16. Kiểm thử dependency tracking

Không chỉ kiểm tra giá trị cuối. Cần kiểm tra cả vùng invalidation và số lần recompute.

Các trường hợp nên có:

1. **Direct dependency:** đổi A phải đánh dấu B dirty nếu B phụ thuộc A.
2. **Transitive dependency:** đổi A phải đánh dấu C dirty qua A → B → C.
3. **Unrelated branch:** node D không liên quan không được tính lại.
4. **Multiple paths:** node phụ thuộc qua hai đường chỉ được invalidated một lần.
5. **No-op update:** set lại cùng giá trị không cần lan truyền thay đổi nếu semantics cho phép so sánh.
6. **Dependency replacement:** thay dependency set phải gỡ cạnh ngược cũ và thêm cạnh mới.
7. **Cycle:** graph DAG phải từ chối hoặc báo lỗi khi có chu trình.
8. **Failed recompute:** lỗi formula không được xóa dirty flag hoặc công bố cache mới giả.
9. **Concurrent update:** input đổi trong lúc evaluate không được để kết quả cũ trở thành cache sạch.
10. **Recovery:** sau restore, dependency metadata và cache version phải khớp state/input progress.

Có thể dùng counter trong formula để xác nhận một node chỉ chạy lại khi dirty. Với graph lớn, đo số node invalidated, số node recomputed, độ sâu propagation và thời gian từ input change tới output update.

## 17. Quan sát và vận hành dependency graph

Các chỉ số hữu ích:

| Metric | Ý nghĩa |
|---|---|
| Node/edge count | Kích thước graph |
| Dependency fan-out | Một nguồn ảnh hưởng bao nhiêu node trực tiếp |
| Transitive impact size | Một thay đổi có thể lan tới bao nhiêu node |
| Dirty node count | Số kết quả đang chờ tính lại |
| Recompute count/time | Khối lượng và chi phí tính lại |
| Cache hit ratio | Tỷ lệ kết quả dùng lại cache |
| Invalidation lag | Thời gian từ input change tới khi đánh dấu đủ downstream |
| Recompute lag | Thời gian từ dirty tới output mới |
| Cycle detection/errors | Topology không hợp lệ hoặc feedback chưa được mô hình hóa |
| Version conflict/retry | Input thay đổi trong lúc evaluate |
| Failed dependency notifications | Thông báo invalidation bị lỗi hoặc trễ |

Một node có fan-out rất lớn có thể tạo invalidation storm. Có thể coalesce nhiều thay đổi theo source/version, batch notification hoặc trì hoãn recompute, nhưng không được làm mất thay đổi cuối cùng cần thiết.

Cần cảnh báo graph growth bất thường. Dynamic topology có thể liên tục tạo node/cạnh mà không dọn dependency cũ, gây memory leak và tăng chi phí traversal.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ lưu dependency thuận | Khó tìm downstream bị ảnh hưởng | Duy trì reverse dependency index |
| Chỉ invalidates node trực tiếp | Kết quả bắc cầu vẫn stale | Duyệt toàn bộ transitive dependents |
| Không có visited set | Node nhiều đường phụ thuộc bị xử lý lặp | Deduplicate theo node/version |
| Dependency khai báo thiếu | Cache cũ không bị invalidated | Theo dõi mọi dữ liệu thực sự được đọc |
| Dependency khai báo quá rộng | Recompute nhiều hơn cần thiết | Chọn granularity phù hợp |
| Recompute toàn bộ sau mọi thay đổi | Tốn CPU và latency | Invalidate theo vùng ảnh hưởng |
| Recompute ngay sau từng thay đổi nhỏ | Tạo recompute storm | Coalesce, debounce hoặc lazy evaluation |
| Thay dependency nhưng không cập nhật reverse index | Invalidation đi theo topology cũ | Cập nhật hai chiều nguyên tử |
| Cycle không được kiểm soát | Evaluate đệ quy vô hạn hoặc không hội tụ | Validate DAG hoặc mô hình hóa feedback riêng |
| Kết quả cũ commit sau kết quả mới | Cache bị lùi version | Version check/CAS hoặc transaction |
| Mất invalidation khi worker offline | Cache downstream stale | Durable change log/checkpoint và replay |
| Coi invalidation là delta | Downstream áp dụng sai dữ liệu | Tách dirty signal khỏi delta payload |

## 19. Quy trình thiết kế dependency tracking

Khi xây một node hoặc runtime incremental, hãy xác định:

1. **Node identity:** dữ liệu, công thức, partition và version được định danh thế nào?
2. **Dependency direction:** cạnh biểu diễn upstream → downstream hay node → inputs?
3. **Reverse index:** cấu trúc nào tìm được dependent nhanh?
4. **Granularity:** dependency theo dataset, partition, key, record hay field?
5. **Invalidation:** thay đổi lan truyền ra sao và được deduplicate thế nào?
6. **Recompute policy:** eager, lazy hay hybrid?
7. **Cache semantics:** dirty có được đọc stale không; cache được commit khi nào?
8. **Dynamic topology:** dependency set thay đổi được cập nhật nguyên tử ra sao?
9. **Cycle policy:** cấm cycle, tách feedback hay dùng fixed-point?
10. **Versioning:** làm sao ngăn kết quả tính từ input cũ ghi đè kết quả mới?
11. **Distributed propagation:** notification được route, retry và replay thế nào?
12. **Delta semantics:** chỉ invalidates hay truyền delta insert/update/delete?
13. **Recovery:** graph metadata, cache và input progress được checkpoint thế nào?
14. **Observability:** đo impact size, dirty count, recompute lag và version conflict ra sao?

Một dependency graph đáng tin phải trả lời được hai câu hỏi: **kết quả này được tạo từ dữ liệu nào?** và **khi dữ liệu đó đổi, những kết quả nào phải được xem xét lại?**

## 20. Bài tập vận dụng

Một pipeline tính chỉ số vận hành có đồ thị:

~~~mermaid
flowchart LR
    A["cpuUsage"] --> C["healthScore"]
    B["errorRate"] --> C
    C --> D["alertLevel"]
    E["regionConfig"] --> D
    B --> F["errorReport"]
~~~

Trong đó:
- healthScore = 100 - cpuUsage * 0.4 - errorRate * 2
- alertLevel phụ thuộc healthScore và regionConfig.
- errorReport chỉ phụ thuộc errorRate.

**Câu hỏi:**

1. Nếu cpuUsage thay đổi, những node nào là direct và transitive dependents?
2. Nếu regionConfig thay đổi, có cần tính lại healthScore không?
3. Nếu errorRate thay đổi, những nhánh nào bị ảnh hưởng?
4. Vì sao cần reverse dependency index?
5. Nếu alertLevel được tính lại trong khi cpuUsage tiếp tục thay đổi, làm sao tránh công bố kết quả dựa trên version cũ?
6. Nếu regionConfig được đọc có điều kiện theo một nhánh, nên dùng static hay dynamic dependency tracking?
7. Nếu errorReport không được consumer yêu cầu, lazy recomputation có lợi gì?

**Đáp án gợi ý:**

1. Direct dependent là healthScore; transitive dependent là alertLevel.
2. Không. regionConfig chỉ ảnh hưởng alertLevel, không nằm trên đường dependency của healthScore.
3. healthScore, alertLevel và errorReport đều bị ảnh hưởng; alertLevel bị ảnh hưởng gián tiếp qua healthScore.
4. Nó cho phép đi từ nguồn thay đổi tới toàn bộ dependent mà không phải quét mọi node để tìm ai tham chiếu nguồn đó.
5. Ghi lại version dependency lúc bắt đầu evaluate; trước khi commit so sánh version hiện tại. Nếu đã đổi, bỏ kết quả cũ và tính lại.
6. Static dependency đơn giản nhưng có thể invalidates thừa; dynamic dependency chính xác hơn nhưng phải cập nhật cạnh an toàn sau lần evaluate thành công.
7. Node có thể chỉ được đánh dấu dirty và chưa tốn CPU cho tới khi consumer thực sự cần báo cáo.

### Ghi nhớ

**Dependency tracking cho biết một thay đổi ở đầu vào có thể ảnh hưởng đến những kết quả nào.** Lưu dependency thuận để tính upstream và reverse dependency để lan truyền invalidation downstream; đánh dấu dirty trước rồi chọn eager, lazy hoặc hybrid recomputation. Độ hạt dependency, dynamic topology, cycle policy và versioning quyết định độ chính xác. Trong hệ phân tán, invalidation cần được truyền bền vững và có thứ tự để không giữ cache cũ hoặc công bố kết quả tính từ input đã lỗi thời.
