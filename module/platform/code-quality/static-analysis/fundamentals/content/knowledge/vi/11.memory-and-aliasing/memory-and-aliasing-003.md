# Phân tích points-to và tập đối tượng trừu tượng

Trong chương **Bộ nhớ và alias** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một câu hỏi thường gặp là: **hai biến tham chiếu trong Java có thể trỏ đến cùng một đối tượng hay không?** Câu hỏi tưởng đơn giản này ảnh hưởng trực tiếp đến cách bộ phân tích tĩnh đánh giá thao tác ghi field, thay đổi mảng, gọi phương thức ảo, rò rỉ tài nguyên và dòng dữ liệu không tin cậy đi đến API bảo mật.

**Points-to analysis** (phân tích tập đích tham chiếu) tìm một **xấp xỉ tập các đối tượng mà một biến hoặc biểu thức tham chiếu có thể trỏ tới**. Vì chương trình có thể tạo rất nhiều đối tượng khi chạy, bộ phân tích thường nhóm các đối tượng thực thành **đối tượng trừu tượng** (*abstract objects*) và theo dõi chúng trong **bộ nhớ trừu tượng** (*abstract heap*).

Bài này giải thích ý tưởng, phép tính, đánh đổi độ chính xác và cách sử dụng trong hệ sinh thái Java. Nó kết nối với mục tiêu chung của mô-đun: hiểu nguyên lý phân tích tĩnh mã nguồn/bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi/bảo mật, đọc cảnh báo và nhận diện *false positive* trước khi đưa công cụ vào IDE, build và CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **biến tham chiếu**, **đối tượng runtime**, **đối tượng trừu tượng**, **tập points-to** và **quan hệ alias**.
2. Diễn giải `PT(x)`, quan hệ *may-alias* và điều kiện để chứng minh *no-alias*; không đồng nhất giao tập points-to với alias chắc chắn.
3. Tính tập points-to đơn giản qua `new`, phép gán, đọc/ghi field và điểm hợp nhất luồng điều khiển.
4. Hiểu **allocation-site abstraction**, **field sensitivity**, **flow sensitivity** và **context sensitivity** ảnh hưởng kết quả ra sao.
5. Phân biệt **strong update** với **weak update** và giải thích vì sao một abstract object có thể đại diện nhiều đối tượng runtime.
6. Liên hệ points-to với call graph, phân tích liên phương thức, nullness, taint và cảnh báo bảo mật.
7. Đọc một kết quả points-to trong bối cảnh các giả định và giới hạn mô hình.

## 2. Bắt đầu từ tham chiếu Java và alias

Xem chương trình có thể chạy:

~~~java
public class AliasBasics {
    static final class Box {
        int value;

        Box(int value) {
            this.value = value;
        }
    }

    public static void main(String[] args) {
        Box first = new Box(1);
        Box second = first;
        second.value = 7;

        System.out.println(first.value);    // 7
        System.out.println(first == second); // true

        second = new Box(9);
        System.out.println(first.value);    // 7
        System.out.println(first == second); // false
    }
}
~~~

Ban đầu, `first` giữ tham chiếu đến đối tượng được tạo ở `new Box(1)`. Lệnh `second = first` sao chép **giá trị tham chiếu**; hai biến đang trỏ đến cùng một đối tượng. Vì vậy, `second.value = 7` thay đổi trạng thái đối tượng mà `first` quan sát được. Sau `second = new Box(9)`, hai biến tham chiếu đến hai đối tượng khác nhau.

Khái niệm **alias** có nghĩa là hai biểu thức/vị trí tham chiếu có thể chỉ tới **cùng một vị trí bộ nhớ hoặc đối tượng**. Trong Java, alias có thể tồn tại giữa biến cục bộ, field, phần tử mảng, tham số và giá trị trả về.

Sơ đồ tại thời điểm ngay sau `second = first`:

~~~mermaid
flowchart LR
    A["first"] --> O["Box#1: value = 7"]
    B["second"] --> O
~~~

Sơ đồ sau `second = new Box(9)`:

~~~mermaid
flowchart LR
    A["first"] --> O1["Box#1: value = 7"]
    B["second"] --> O2["Box#2: value = 9"]
~~~

**Lưu ý:** Trong Java, phép `==` trên hai tham chiếu đối tượng so sánh **đồng nhất tham chiếu**, không so sánh nội dung field. Đây là sự khác biệt so với `equals` của các lớp có định nghĩa so sánh giá trị.

### 2.1. Java truyền tham số theo giá trị

~~~java
static void mutate(Box box) {
    box.value = 10;           // tác động tới đối tượng được chia sẻ
}

static void rebind(Box box) {
    box = new Box(99);        // chỉ gán lại biến tham số cục bộ
}
~~~

Java **pass-by-value**, kể cả với tham số kiểu tham chiếu: phương thức nhận bản sao giá trị tham chiếu. Sửa `box.value` có thể ảnh hưởng caller; gán lại biến `box` không làm biến caller đổi đối tượng. Points-to analysis giúp mô hình hóa phần **cùng trỏ đến heap object nào**, nhưng không thay đổi quy tắc pass-by-value.

## 3. Đối tượng thực và đối tượng trừu tượng

Một ứng dụng có thể tạo không giới hạn số **lần cấp phát động** qua vòng lặp hoặc qua những lần gọi phương thức. Một bộ phân tích tĩnh hữu hạn không thể gán mã nhận diện riêng cho mọi đối tượng runtime trong mọi lần chạy.

Ví dụ:

~~~java
static void createMany(int count) {
    for (int i = 0; i < count; i++) {
        StringBuilder builder = new StringBuilder();
        builder.append(i);
    }
}
~~~

Cùng một biểu thức `new StringBuilder()` có thể được thực thi nhiều lần, sinh nhiều đối tượng phân biệt nhau. **Allocation-site abstraction** đại diện các đối tượng được tạo tại **một vị trí cấp phát trong mã** bằng cùng một nhãn trừu tượng, ví dụ `O_builder`.

Nói cách khác:

~~~text
Runtime:
    lần 1: new tại site S -> đối tượng thực r1
    lần 2: new tại site S -> đối tượng thực r2
    lần 3: new tại site S -> đối tượng thực r3

Abstract heap:
    site S -> đối tượng trừu tượng O_S
    O_S đại diện {r1, r2, r3, ...}
~~~

Từ **“đối tượng trừu tượng”** không có nghĩa đây là một đối tượng Java có thể đọc bằng debugger. Nó là **phần tử trong mô hình phân tích**, có thể đại diện một hoặc nhiều đối tượng thực.

Một số phân tích dùng cách nhóm khác: theo **allocation site + call context**, theo kiểu lớp, theo đường tạo đối tượng (*object sensitivity*), hoặc theo những miền hình dạng heap phức tạp hơn. **Tập đối tượng trừu tượng do chiến lược phân tích quyết định**, không phải danh sách các đối tượng runtime thực tế.

### 3.1. Vì sao một đối tượng trừu tượng có thể gây nhầm lẫn?

~~~java
StringBuilder first = null;
StringBuilder last = null;

for (int i = 0; i < 2; i++) {
    StringBuilder current = new StringBuilder(); // cùng site S
    if (i == 0) {
        first = current;
    }
    last = current;
}
System.out.println(first == last); // false
~~~

Hai đối tượng runtime khác nhau được tạo ở **cùng một site S** ở hai lần lặp. Trong phân tích không phân biệt từng lần cấp phát, `PT(first) = {O_S}` và `PT(last) = {O_S}`. Tập giao không rỗng, nhưng trong chương trình cụ thể này `first` và `last` **không alias tại điểm so sánh**.

Đây là lý do **singleton points-to theo abstract site không đủ để chứng minh must-alias** khi site có thể tạo nhiều đối tượng runtime.

## 4. Tập points-to là gì?

Ta thường ký hiệu:

\[
PT(x) \subseteq O
\]

Trong đó `O` là tập **đối tượng trừu tượng**, còn `PT(x)` là tập các đối tượng mà tham chiếu `x` **có thể** trỏ đến trong phạm vi phân tích.

Ví dụ:

~~~java
class Node { }

static void choose(boolean flag) {
    Node a = new Node(); // site A
    Node b = new Node(); // site B
    Node x;

    if (flag) {
        x = a;
    } else {
        x = b;
    }
    use(x);
}
~~~

Giả sử mô hình cấp phát site cho:

~~~text
PT(a) = {O_A}
PT(b) = {O_B}

Trên nhánh true:
    PT(x) = {O_A}
Trên nhánh false:
    PT(x) = {O_B}

Sau điểm hợp nhất:
    PT(x) = {O_A, O_B}
~~~

Ở `use(x)`, không biết `flag` nhận giá trị nào, nên bộ phân tích giữ **cả hai khả năng**. Trong **một lần thực thi** của phương thức, `x` chỉ nhận một tham chiếu; việc tập có hai phần tử không có nghĩa `x` cùng lúc trỏ vào hai đối tượng.

### 4.1. Quan hệ may-alias, no-alias và must-alias

Giả sử `PT(x)` và `PT(y)` được tính bảo thủ:

- **No-alias:** nếu `PT(x) ∩ PT(y) = ∅`, bộ phân tích có thể kết luận `x` và `y` **không cùng trỏ tới một đối tượng heap không-null** trong phạm vi mô hình sound.
- **May-alias:** nếu `PT(x) ∩ PT(y) ≠ ∅`, có **khả năng theo xấp xỉ trừu tượng** rằng hai biểu thức alias; kết luận này có thể là báo dư vì hai abstract object trùng nhãn không đồng nghĩa cùng runtime object.
- **Must-alias:** đòi bằng chứng mạnh hơn rằng trên **mọi trạng thái runtime được xét tại điểm đó**, hai biểu thức chỉ **cùng đúng một đối tượng** (hoặc cùng vị trí bộ nhớ theo định nghĩa lvalue đang dùng). Không suy ra chỉ từ giao tập không rỗng, thậm chí không chỉ từ hai tập singleton theo allocation-site abstraction.

Bảng minh họa:

| Tập points-to | Kết luận thường an toàn | Điều **không** thể tự kết luận |
|---|---|---|
| `PT(x)={O_A}`, `PT(y)={O_B}`, `A≠B` | Không alias với cùng đối tượng heap | Không suy luận về đồng nhất giá trị của hai đối tượng |
| `PT(x)={O_A}`, `PT(y)={O_A,O_B}` | Có thể alias | Chắc chắn alias |
| `PT(x)=PT(y)={O_S}` | Có thể alias | Chắc chắn alias nếu `O_S` đại diện nhiều đối tượng thực |
| `PT(x)={O_A,O_B}`, `PT(y)={O_B,O_C}` | Có thể alias qua `O_B` | Hai biến có thể trỏ cùng lúc vào mọi phần tử |
| `PT(x)=∅` | Không có đích heap đã mô hình hóa | `x` chắc chắn là `null` |

**Quan trọng với `null`:** `null` **không phải một đối tượng heap**. Một bộ phân tích có thể theo dõi nullness tách biệt: ví dụ `PT(x)={O_A}` nhưng `x` vẫn **có thể null** trên đường khác. Tập rỗng cũng có thể do mã không tới được hoặc phân tích chưa biết gì, tùy cách diễn giải `⊥`/“unknown”; không được tự kết luận tập rỗng luôn là `null`.

## 5. Abstract heap và field

Tập `PT(x)` mô tả **biến tham chiếu tới đối tượng nào**. Muốn biết `x.next` trỏ đi đâu, bộ phân tích cần mô hình các **trường của đối tượng trừu tượng**.

Đặt:

\[
HEAP(o, f) = \text{tập đích có thể chứa trong field } f \text{ của } o
\]

Ở đây `o` là một abstract object và `f` là tên/định danh field đã phân giải về mặt ngữ nghĩa.

Ví dụ:

~~~java
class Node {
    Node next;
}

static void link() {
    Node root = new Node();  // site R
    Node child = new Node(); // site C
    root.next = child;
    Node copy = root.next;
    use(copy);
}
~~~

Một mô hình đơn giản:

~~~text
PT(root)  = {O_R}
PT(child) = {O_C}
HEAP(O_R, next) = {O_C}
PT(copy)  = {O_C}
~~~

Sơ đồ:

~~~mermaid
flowchart LR
    R["root"] --> OR["O_R"]
    OR -->|next| OC["O_C"]
    C["child"] --> OC
    P["copy"] --> OC
~~~

Nếu các đối tượng có nhiều field, mô hình sẽ theo dõi từng field hoặc gộp các field, tùy **field sensitivity**.

### 5.1. Field sensitivity và field insensitivity

- **Field-sensitive:** phân biệt `obj.left` và `obj.right`; dữ liệu qua `left` không tự động đi sang `right`.
- **Field-insensitive:** gom nhiều hoặc tất cả field của một đối tượng; nhanh và đơn giản hơn nhưng dễ gán các đối tượng cùng tập đích dù chỉ liên quan tới field khác nhau.

~~~java
class Pair {
    Object left;
    Object right;
}

Pair pair = new Pair();
pair.left = new StringBuilder();
pair.right = new Object();
~~~

Nếu phân tích **field-insensitive**, có thể gộp đích của `left` và `right` vào một “field chung”, khiến các cảnh báo về alias hoặc taint bị quá rộng. Field-sensitive cho phép giữ riêng hai tập, nhưng vẫn phụ thuộc độ chính xác của các abstract object và điều kiện đường chạy.

### 5.2. Phần tử mảng

~~~java
Object[] items = new Object[2];
items[0] = new StringBuilder();
items[1] = new Object();
~~~

Một phân tích có thể:

1. Gom mọi phần tử của một mảng vào một **array-element abstraction**: đơn giản nhưng dễ nhầm `items[0]` và `items[1]`.
2. Phân biệt phần tử với chỉ số hằng đã biết: chính xác hơn nhưng chi phí lớn hơn.
3. Kết hợp interval/index analysis để xác định tập chỉ số có thể truy cập.

Tập points-to của `items` mô tả **đối tượng mảng**; dữ liệu ở `items[i]` cần thêm mô hình **nội dung phần tử**. Không được đồng nhất hai cấp này.

## 6. Quy tắc truyền points-to cơ bản

Có thể bắt đầu bằng một dạng phân tích **flow-insensitive, inclusion-based** (kiểu Andersen đơn giản). Mọi ràng buộc được giải đồng thời cho toàn phương thức/chương trình được xét. Giả định các câu lệnh sau có kiểu tham chiếu thích hợp:

| Câu lệnh | Ràng buộc points-to đơn giản |
|---|---|
| `x = new T();` tại site S | `O_S ∈ PT(x)` |
| `x = y;` | `PT(y) ⊆ PT(x)` |
| `x = y.f;` | Với mỗi `o∈PT(y)`: `HEAP(o,f) ⊆ PT(x)` |
| `x.f = y;` | Với mỗi `o∈PT(x)`: `PT(y) ⊆ HEAP(o,f)` |
| `x = (T)y;` | Thường có thể lọc `PT(y)` theo các kiểu runtime tương thích với `T` | 
| `x = factory();` | Cần thông tin return/summary/đích gọi của `factory` | 

Ví dụ:

~~~java
class Box {
    Box child;
}

Box a = new Box(); // site A
Box b = new Box(); // site B
Box alias = a;
alias.child = b;
Box result = a.child;
~~~

Trong mô hình trên:

~~~text
PT(a)      = {O_A}
PT(b)      = {O_B}
PT(alias)  ⊇ PT(a) = {O_A}

HEAP(O_A, child) ⊇ PT(b) = {O_B}
PT(result) ⊇ HEAP(O_A, child) = {O_B}
~~~

Các ràng buộc được giải đến khi không còn tập nào thay đổi. Dấu `⊆` là **ràng buộc bao hàm**, vì công cụ có thể tìm thêm đích từ các câu lệnh khác hoặc phương thức khác.

**Cần phân biệt:** trong cách flow-insensitive này, `x = y` **thêm ràng buộc** chứ không xóa các đích trước đó của `x`. Nó không diễn tả giá trị tham chiếu chính xác sau từng câu lệnh. Muốn nói “sau `x = y`, biến `x` chỉ còn trỏ tới `PT(y)` ở đường này”, phải dùng phân tích **flow-sensitive** cùng ngữ nghĩa cập nhật thích hợp.

## 7. Ví dụ Java chạy được: solver points-to tối giản

Chương trình sau mô phỏng một tập ràng buộc `alloc`, `copy`, `store-field`, `load-field` bằng thuật toán lặp đến **điểm cố định**. Nó **không đọc hay biên dịch** mã Java đầu vào; các lệnh được cung cấp thủ công để tập trung vào nguyên tắc.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

public class TinyPointsTo {
    static final class Op {
        final String kind;
        final String left;
        final String right;
        final String field;

        Op(String kind, String left, String right, String field) {
            this.kind = kind;
            this.left = left;
            this.right = right;
            this.field = field;
        }
    }

    private final Map<String, Set<String>> pointsTo = new HashMap<>();
    private final Map<String, Set<String>> heap = new HashMap<>();
    private final List<Op> operations = new ArrayList<>();

    static String location(String object, String field) {
        return object + "." + field;
    }

    void alloc(String target, String site) {
        operations.add(new Op("alloc", target, site, null));
    }

    void copy(String target, String source) {
        operations.add(new Op("copy", target, source, null));
    }

    void store(String owner, String field, String source) {
        operations.add(new Op("store", owner, source, field));
    }

    void load(String target, String owner, String field) {
        operations.add(new Op("load", target, owner, field));
    }

    Set<String> read(Map<String, Set<String>> map, String key) {
        return map.getOrDefault(key, Set.of());
    }

    boolean addAll(Map<String, Set<String>> map,
                   String key, Set<String> values) {
        return map.computeIfAbsent(key, k -> new HashSet<>())
                  .addAll(values);
    }

    void solve() {
        boolean changed;
        do {
            changed = false;

            for (Op op : operations) {
                switch (op.kind) {
                    case "alloc":
                        changed |= addAll(
                            pointsTo, op.left, Set.of(op.right));
                        break;

                    case "copy":
                        changed |= addAll(
                            pointsTo, op.left,
                            read(pointsTo, op.right));
                        break;

                    case "store":
                        for (String owner : read(pointsTo, op.left)) {
                            changed |= addAll(
                                heap,
                                location(owner, op.field),
                                read(pointsTo, op.right));
                        }
                        break;

                    case "load":
                        for (String owner : read(pointsTo, op.right)) {
                            changed |= addAll(
                                pointsTo,
                                op.left,
                                read(heap, location(owner, op.field)));
                        }
                        break;

                    default:
                        throw new IllegalStateException(op.kind);
                }
            }
        } while (changed);
    }

    void show(String variable) {
        System.out.println(variable + " -> "
            + new TreeSet<>(read(pointsTo, variable)));
    }

    public static void main(String[] args) {
        TinyPointsTo analysis = new TinyPointsTo();

        analysis.alloc("a", "O_A");
        analysis.alloc("b", "O_B");
        analysis.copy("c", "a");
        analysis.copy("d", "a");
        analysis.store("c", "child", "b");
        analysis.load("e", "d", "child");

        analysis.solve();
        analysis.show("a");
        analysis.show("b");
        analysis.show("c");
        analysis.show("d");
        analysis.show("e");
    }
}
~~~

Biên dịch và chạy với **JDK 11+**:

~~~bash
javac TinyPointsTo.java
java TinyPointsTo
~~~

Kết quả dự kiến:

~~~text
a -> [O_A]
b -> [O_B]
c -> [O_A]
d -> [O_A]
e -> [O_B]
~~~

**Diễn giải:** `c` và `d` đều có thể trỏ tới `O_A`; ghi `c.child = b` làm `HEAP(O_A,child)` chứa `O_B`. Sau đó `e = d.child` lấy được `O_B`.

Giới hạn của ví dụ:

- **Flow-insensitive:** không theo dõi thời điểm gán, thứ tự lệnh, nhánh hay đường ngoại lệ.
- **Field-sensitive theo tên field**, nhưng không phân biệt ngữ cảnh và không xử lý array.
- **Monotone may-analysis:** chỉ thêm phần tử vào tập; không có phép xóa và không suy luận must-alias.
- **Không mô hình `null`, kiểu, cast, class hierarchy hoặc dispatch**.
- Đối với đồ thị hữu hạn với số biến/site/field hữu hạn và chỉ thêm phần tử, solver sẽ đạt điểm cố định; đây là minh họa, không phải bộ points-to production.

Đoạn mã giúp quan sát cơ chế giải ràng buộc. Trong ứng dụng thực, tool còn phải chuyển AST/bytecode thành các constraint và xử lý phương thức/libraries.

## 8. Flow sensitivity: thời điểm câu lệnh có ảnh hưởng gì?

Một phân tích **flow-insensitive** xem các ràng buộc trên toàn vùng phân tích mà không phân biệt “trước/sau” từng lệnh. Vì vậy:

~~~java
Box a = new Box(); // O_A
Box b = new Box(); // O_B
Box x = a;
x = b;
use(x);
~~~

Phân tích flow-insensitive có thể cho `PT(x) = {O_A,O_B}`. Trong khi đó, **ngay tại lời gọi `use(x)` trong đoạn mã tuần tự này**, phân tích flow-sensitive có thể suy ra `PT(x) = {O_B}`, vì phép gán `x = b` đã thay giá trị cũ.

### 8.1. Tại điểm hợp nhất CFG

~~~java
Box x;
if (flag) {
    x = new Box(); // O_A
} else {
    x = new Box(); // O_B
}
use(x);
~~~

Ngay cả phân tích flow-sensitive cũng phải **join** hai trạng thái ở sau `if/else`:

\[
PT_{\mathrm{after}}(x)
=
PT_{\mathrm{true}}(x)\cup PT_{\mathrm{false}}(x)
=
\{O_A,O_B\}
\]

Một tập có hai site lúc này hợp lý vì không biết nhánh nào đã chạy. **Flow-sensitive không đồng nghĩa path-sensitive**: nếu muốn giữ tương quan giữa `flag` và `x` tại các điều kiện về sau, cần thêm thông tin đường đi.

### 8.2. Strong update đối với biến cục bộ

Khi `x` là một biến tham chiếu cục bộ, phép `x = b` cập nhật **ô biến `x`** ở thời điểm đang xét. Trong mô hình flow-sensitive, có thể dùng:

~~~text
PT_after(x) = PT_before(b)
~~~

Đây là một **strong update** trên vị trí biến cục bộ (thay thế trạng thái cũ). Nó không nói gì trực tiếp về field trên heap. Các field có thể alias phức tạp hơn, do chúng thuộc đối tượng có thể được tham chiếu bằng nhiều biến.

## 9. Strong update và weak update trên heap

Xem:

~~~java
class Holder {
    Object payload;
}

static void update(Holder target, Object value) {
    target.payload = value;
}
~~~

Tại vị trí `target.payload = value`, ta muốn cập nhật abstract heap cho field `payload`. Có hai tình huống:

**Strong update:** có đủ bằng chứng rằng lệnh ghi ảnh hưởng tới **chính một vị trí bộ nhớ trừu tượng đại diện chính xác một vị trí cụ thể duy nhất trong mọi trạng thái đang xét**; khi đó có thể thay thế giá trị field cũ:

~~~text
HEAP_after(O, payload) = PT(value)
~~~

**Weak update:** nếu `target` có thể trỏ tới nhiều đối tượng, hoặc một abstract object đại diện nhiều đối tượng thực, lệnh chỉ sửa **một đối tượng thực** tại mỗi lần thực thi. Xóa toàn bộ các giá trị field cũ của abstract object có thể loại bỏ giá trị còn tồn tại ở đối tượng khác. Khi đó cần giữ hợp:

~~~text
HEAP_after(O, payload)
    = HEAP_before(O, payload) ∪ PT(value)
~~~

### 9.1. Ví dụ cần weak update

~~~java
class Cell {
    String value;
}

static void updateOne(Cell[] cells) {
    for (int i = 0; i < cells.length; i++) {
        Cell c = new Cell();  // cùng allocation site S
        c.value = "old";
        cells[i] = c;
    }

    cells[0].value = "new";
    System.out.println(cells[1].value);
}
~~~

Nếu độ dài `cells` ít nhất 2 và hai phần tử khác nhau được tạo qua `new` trong vòng lặp, đối tượng thứ nhất được ghi `"new"`, còn đối tượng thứ hai vẫn có `"old"`.

Một mô hình allocation-site có thể gộp nhiều đối tượng `Cell` thành `O_S`. Nếu **strong update** `HEAP(O_S,value) = {"new"}`, bộ phân tích sẽ **bỏ mất `"old"`** ở những đối tượng còn lại. Với weak update, tập phải giữ cả `"old"` và `"new"`.

**Một tập `PT(cells[0]) = {O_S}` là singleton abstract object, nhưng không chứng minh chỉ có một đối tượng runtime ở site S.** Vì vậy, nó không tự cấp quyền strong update.

### 9.2. Khi nào strong update có thể hợp lệ?

Một bộ phân tích có thể thực hiện strong update nếu nó chứng minh đủ điều kiện, chẳng hạn:

- Đối tượng thuộc một **singleton abstract location** thực sự chỉ biểu diễn **một** vị trí cụ thể ở thời điểm phân tích;
- Vị trí ghi được xác định duy nhất trong mọi trạng thái khả thi;
- Không có tình huống heap summary hoặc alias chưa giải quyết khiến xóa giá trị cũ mất tính bảo thủ;
- Ngữ nghĩa thực thi và mô hình đồng thời (nếu có) cho phép giả định trạng thái ấy không bị tác động không được xét.

Các bộ phân tích khác nhau dùng điều kiện khác nhau. Với heap abstraction theo allocation site, **weak update thường cần thiết hơn** so với biến cục bộ.

### 9.3. Field write và taint

Nếu một field chứa dữ liệu đã kiểm tra an toàn, nhưng một alias khác ghi dữ liệu không tin cậy vào field, việc bỏ qua alias sẽ gây **false negative** trong phân tích bảo mật. Ngược lại, weak update trên một abstract site đại diện nhiều đối tượng có thể giữ taint “ảo”, gây **false positive**. Đây là đánh đổi cần được hiểu khi đọc cảnh báo.

## 10. Context sensitivity và object sensitivity

Một phương thức có thể được gọi nhiều lần từ nhiều vị trí hoặc trên nhiều đối tượng receiver. Nếu không phân biệt các ngữ cảnh, phân tích có thể gộp các đối tượng hoàn toàn khác nhau.

~~~java
static class Box {
    Object payload;
}

static Box makeBox(Object input) {
    Box box = new Box();  // cùng allocation site M
    box.payload = input;
    return box;
}

static void demo() {
    Box first = makeBox("clean");
    Box second = makeBox(new Object());
}
~~~

Với allocation-site abstraction **không phân biệt ngữ cảnh**, cả `first` và `second` có thể trỏ tới `O_M`, dù hai lần gọi tạo hai đối tượng runtime khác nhau. Nếu trường `payload` được hợp nhất, hai luồng dữ liệu cũng có thể bị trộn.

### 10.1. Phân biệt các trục độ chính xác

| Thuộc tính | Câu hỏi | Ví dụ |
|---|---|---|
| **Flow-sensitive** | Có phân biệt trạng thái trước/sau mỗi câu lệnh? | `x=a; x=b` tại cuối trỏ `b` |
| **Context-sensitive** | Có phân biệt các lần gọi cùng một method? | `makeBox` từ site 1 và site 2 |
| **Object-sensitive** | Ngữ cảnh được chuyên biệt hóa theo receiver/đối tượng nào? | Các lời gọi của cùng method trên receiver khác nhau |
| **Field-sensitive** | Có tách các field của object? | `obj.left` khác `obj.right` |
| **Array-sensitive** | Có phân biệt các phần tử mảng? | `items[0]` và `items[1]` |
| **Path-sensitive** | Có giữ các điều kiện tương quan giữa các nhánh? | `if(flag) x=a; else x=b` rồi kiểm tra lại `flag` |
| **Heap-sensitive** | Abstract heap phân biệt các đối tượng theo đặc điểm nào? | Allocation site, context, kiểu hoặc vùng cấp phát |

Một phân tích có thể flow-insensitive nhưng context-sensitive; hoặc flow-sensitive và field-sensitive nhưng context-insensitive. Không có một cờ “chính xác” duy nhất.

### 10.2. Đánh đổi khi tăng context

Phân biệt context giúp giảm gộp sai các lần cấp phát, return và field effect. Nhưng số ngữ cảnh có thể tăng mạnh với chuỗi gọi dài, đệ quy và nhiều lớp/receiver; bộ phân tích thường giới hạn độ sâu context, tái sử dụng summary hoặc chọn **context phù hợp** với câu hỏi.

**Context-sensitive không tự loại mọi false positive.** Nếu nhiều đối tượng tạo trong một vòng lặp ở cùng một allocation site và cùng ngữ cảnh, chúng vẫn có thể bị gộp.

## 11. Điểm cố định và thuật toán lan truyền constraints

Phân tích points-to thường cần giải một hệ ràng buộc phụ thuộc lẫn nhau:

~~~java
Node x = new Node();
Node y = x;
Node z = y;
~~~

Tập `PT(x)` được truyền sang `PT(y)`, rồi sang `PT(z)`. Trong chương trình lớn, các quan hệ có thể chứa chu trình:

~~~java
Node a = new Node();
Node b = new Node();
a.next = b;
b.next = a;
~~~

Hệ ràng buộc có thể được giải bằng thuật toán **worklist**:

1. Khởi tạo tập `PT` cho mỗi biến và tập đích của mỗi field trừu tượng.
2. Thêm các đích từ câu lệnh cấp phát đã xác định.
3. Khi tập `PT(x)` hoặc `HEAP(o,f)` tăng, cập nhật các ràng buộc phụ thuộc.
4. Lặp cho đến khi không có phần tử mới nào được thêm: đạt **điểm cố định**.
5. Dùng kết quả cho alias queries, heap reads, call graph hoặc analysis downstream.

Với một **tập biến, site và field hữu hạn** cùng quy tắc chỉ hợp thêm đích (monotone), chuỗi tập tăng chỉ có hữu hạn bước thêm trước khi ổn định. Nhiều phân tích points-to quy mô lớn tối ưu bằng worklist, quan hệ bao hàm, indexing, BDD hoặc cấu trúc chuyên dụng; không nhất thiết dùng widening như các miền số học vô hạn.

**Điểm cố định của mô hình không đồng nghĩa mô hình hoàn hảo.** Nó cho biết các constraint đã ổn định, không khẳng định kết quả points-to bằng đúng những đối tượng runtime trong mọi lần chạy.

## 12. Points-to và lời gọi phương thức ảo

Points-to có vai trò quan trọng trong việc xây **call graph** cho Java.

~~~java
interface Processor {
    void process();
}

class FastProcessor implements Processor {
    public void process() {
        System.out.println("fast");
    }
}

class SafeProcessor implements Processor {
    public void process() {
        System.out.println("safe");
    }
}

class Runner {
    static void run(boolean safeMode) {
        Processor p;
        if (safeMode) {
            p = new SafeProcessor();
        } else {
            p = new FastProcessor();
        }
        p.process();
    }
}
~~~

Ở lời gọi `p.process()`:

- **Kiểu tĩnh** của `p` là `Processor`; compiler biết chữ ký phương thức interface.
- **Kiểu runtime** của receiver có thể là `SafeProcessor` hoặc `FastProcessor`.
- Một phân tích points-to có thể cho `PT(p)={O_SafeProcessor,O_FastProcessor}`.
- Call graph có thể thêm cạnh từ call site đến cả **hai triển khai** của `process()`.

~~~mermaid
flowchart TD
    C["Call site: p.process()"] --> P{"PT(p)?"}
    P -->|O_Safe| S["SafeProcessor.process()"]
    P -->|O_Fast| F["FastProcessor.process()"]
~~~

Nếu dùng **Class Hierarchy Analysis (CHA)** mà không có thông tin points-to chính xác, bộ phân tích có thể phải xét nhiều lớp con hợp lệ hơn. **Rapid Type Analysis (RTA)**, points-to/points-to-based call graph và các kỹ thuật khác dùng mức thông tin khác nhau để thu hẹp đích gọi.

### 12.1. Hệ quả liên phương thức

Sự phụ thuộc là hai chiều:

- Points-to giúp xác định **callee** của lời gọi động.
- Summary/tác dụng phụ của callee làm thay đổi **heap và points-to** ở caller.
- Kết quả mới có thể mở thêm đích gọi, dẫn đến cần tính lại summary hoặc constraints.

Vì vậy, một số bộ phân tích xây call graph và points-to **đồng thời đến điểm cố định**, thay vì làm một lần rồi giả định không đổi.

### 12.2. Không có một đích runtime chắc chắn

Nếu `PT(p)` chứa hai kiểu receiver, không có nghĩa cả hai phương thức đều được chạy trong **một lần** gọi `p.process()`. Call graph bảo thủ ghi **những đích có thể xảy ra**; đường thực tế còn phụ thuộc giá trị của `safeMode` và các điều kiện khác.

## 13. Truyền tham chiếu qua lời gọi và method summary

Xét:

~~~java
class Holder {
    Object value;
}

static void assign(Holder target, Object input) {
    target.value = input;
}

static Object read(Holder target) {
    return target.value;
}

static void execute() {
    Holder original = new Holder();
    Holder alias = original;
    Object payload = new Object();

    assign(alias, payload);
    Object result = read(original);
    use(result);
}
~~~

Phân tích **nội phương thức** riêng `execute` nếu không biết tác động của `assign`/`read` sẽ khó kết luận `result` liên quan đến `payload`. Phân tích **liên phương thức** cần ánh xạ:

~~~text
Caller actual alias    -> assign formal target
Caller actual payload  -> assign formal input
assign writes target.value
Caller actual original -> read formal target
read returns target.value
Caller result          <- read return
~~~

Vì `alias` và `original` trỏ tới cùng đối tượng, field write ở `assign` được nhìn thấy qua `read(original)`.

Một **method summary** có thể diễn đạt:

~~~text
assign(target, input):
    mayWrite(HEAP(PT(target), "value"), PT(input))

read(target):
    returnPointsTo ⊇ HEAP(PT(target), "value")
~~~

Đây là ký pháp **minh họa**, không phải API chuẩn. Trong triển khai, cần phân biệt strong/weak update, điều kiện null, ngoại lệ và loại field. Một summary thiếu side effect của `assign` có thể bỏ sót đường dữ liệu liên phương thức.

## 14. Points-to và phân tích bảo mật: nguồn, heap, sink

Một trong những lý do points-to quan trọng là **taint analysis**: theo dõi dữ liệu không tin cậy đi qua biến, field, mảng và lời gọi tới API nhạy cảm.

Giả sử tham số `untrustedName` được caller cung cấp từ một nguồn không tin cậy:

~~~java
import java.sql.Connection;
import java.sql.SQLException;
import java.sql.Statement;

class RequestBox {
    String name;
}

class Repository {
    static void saveName(RequestBox request, String name) {
        request.name = name;
    }

    static void query(Connection connection, RequestBox request)
            throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + request.name + "'";

        try (Statement statement = connection.createStatement()) {
            try (var rows = statement.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}

class Controller {
    static void handle(Connection db, String untrustedName)
            throws SQLException {
        RequestBox original = new RequestBox();
        RequestBox alias = original;

        Repository.saveName(alias, untrustedName);
        Repository.query(db, original);
    }
}
~~~

### 14.1. Đường dữ liệu đi qua alias

~~~mermaid
flowchart TD
    S["Source: untrustedName"] --> A["saveName(alias, untrustedName)"]
    A --> H["HEAP(O_RequestBox, name) = tainted"]
    H --> B["query(db, original)"]
    B --> Q["sql = constant + original.name"]
    Q --> K["Sink: Statement.executeQuery(sql)"]
~~~

Bộ phân tích cần xác nhận:

1. **Nguồn dữ liệu:** `untrustedName` thực sự nhận dữ liệu không tin cậy; **tên biến** không tự chứng minh nguồn taint.
2. **Alias của tham số:** `alias` và `original` có thể trỏ cùng một `RequestBox`.
3. **Tác dụng phụ liên phương thức:** `saveName` ghi `request.name`; đây là **heap write**, không phải giá trị trả về.
4. **Đọc field:** `query` đọc `original.name`, có thể lấy dữ liệu đã được ghi qua alias.
5. **Lan truyền qua phép nối chuỗi:** giá trị đi vào chuỗi SQL.
6. **Đích API:** `java.sql.Statement.executeQuery(String)` nhận câu SQL đã ghép.
7. **Điều kiện thực thi:** đường qua các call site và sink có khả thi theo CFG/call graph không?

Nếu points-to bỏ sót quan hệ alias, công cụ có thể **bỏ sót SQL injection (false negative)**. Nếu nhiều đối tượng khác nhau bị gộp vào một abstract site, công cụ có thể báo taint dù dữ liệu sạch và bẩn ở hai đối tượng runtime riêng biệt (**false positive**).

### 14.2. Cách sửa đúng

Cách phòng tránh nguy cơ SQL injection ở vị trí giá trị là dùng **`PreparedStatement`**, placeholder `?` và bind dữ liệu:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;

class SafeRepository {
    static void query(Connection db, RequestBox request)
            throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, request.name);
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Việc bind tham số làm giá trị được truyền như **dữ liệu SQL**, thay vì nối nó thành cú pháp SQL. Không thể dùng placeholder `?` để thay thế tùy tiện tên bảng/cột; với SQL động có cấu trúc, cần danh sách định danh được phép hoặc thiết kế lại truy vấn.

**Points-to không tự phát hiện SQL injection.** Nó cung cấp thông tin alias/heap cho các phép phân tích dữ liệu và ngữ nghĩa khác. Để kết luận nguy cơ, vẫn cần source, sink, phép truyền taint, mô hình sanitizer và đường chạy khả thi.

## 15. Points-to hỗ trợ những quy tắc khác

### 15.1. Rò rỉ tài nguyên

~~~java
InputStream stream = openStream();
InputStream alias = stream;
closeIfNeeded(alias);
~~~

Muốn biết tài nguyên có được đóng hay không, công cụ cần hiểu `stream` và `alias` có thể cùng tham chiếu đến một resource. Nó còn cần **summary của `closeIfNeeded`**, phân tích exception paths, quyền sở hữu tài nguyên và trạng thái open/closed. Points-to một mình không chứng minh tài nguyên được đóng trên mọi đường.

### 15.2. Đột biến collection và iterator

~~~java
List<String> a = new ArrayList<>();
List<String> b = a;
b.add("x");
System.out.println(a.size()); // 1
~~~

Nếu phân tích thay đổi state của collection mà không nhận ra `a` và `b` alias, kết quả suy luận kích thước có thể sai. Ngược lại, hai danh sách khác nhau không được gộp quá mức nếu rule cần biết collection nào bị thay đổi.

### 15.3. Nullness và dereference

~~~java
Holder h = getHolder();
h.value.toString();
~~~

Points-to của `h` giúp biết **đối tượng nào** có thể được truy cập. Nhưng để phát hiện `NullPointerException`, còn phải xét:

- `h` có thể `null` không?
- `h.value` có thể `null` không?
- Trên đường điều khiển hiện tại đã có guard đủ mạnh chưa?
- Một alias có thể ghi `null` vào `value` giữa guard và lời gọi không?

**Nullness và points-to bổ sung cho nhau**, nhưng là hai loại thông tin khác nhau.

### 15.4. Concurrency và data race

Nếu hai thread có thể ghi cùng một field của **cùng đối tượng**, alias/points-to giúp phát hiện **đối tượng có thể được chia sẻ**. Nhưng muốn kết luận race, phải xét **happens-before**, synchronization, atomicity, thứ tự truy cập và mô hình luồng. Hai biến may-alias không đủ chứng minh có data race.

## 16. Những giới hạn dễ tạo false positive hoặc false negative

| Nguyên nhân | Nguy cơ kết luận sai | Cách xem xét |
|---|---|---|
| **Allocation-site abstraction gộp nhiều đối tượng** | May-alias giả, weak-update làm taint lan rộng | Context/object sensitivity; xem site trong vòng lặp |
| **Flow-insensitive** | Giữ cả giá trị trước/sau phép gán | Phân tích flow-sensitive ở đoạn cần thiết |
| **Field-insensitive** | Trộn dữ liệu `left` và `right` | Dùng field sensitivity |
| **Array-insensitive** | Trộn phần tử `[0]` và `[1]` | Tách chỉ số khi khả thi |
| **Không theo dõi heap writes trong callee** | Bỏ sót dữ liệu qua alias | Method summary liên phương thức |
| **Dynamic dispatch chưa đầy đủ** | Bỏ sót hoặc thêm quá nhiều callee | Kiểu, points-to receiver, call graph |
| **Reflection, JNI, native code, proxy** | Thiếu side effect/đích cấp phát | Mô hình thư viện, framework và điểm mở rộng |
| **Thiếu classpath/JDK đúng** | Giải sai loại field, kiểu, overload hoặc API | Đồng bộ với build |
| **Đồng thời/concurrency không được mô hình hóa** | Tưởng heap không thể thay đổi trong khi thread khác ghi | Mô hình memory/happens-before phù hợp |
| **Nhầm `PT=∅` với `null`** | Bỏ sót hoặc báo sai NullPointerException | Theo dõi nullness riêng, hiểu ý nghĩa bottom/unknown |
| **Strong update khi abstract object không đơn nhất** | Mất giá trị có thể tồn tại, false negative | Kiểm tra điều kiện uniqueness và dùng weak update khi cần |

### 16.1. Soundness trước độ chính xác

Một phân tích **may-points-to sound** nhằm bao phủ **mọi đối tượng runtime thực tế có thể được tham chiếu** (theo phạm vi và giả định đã công bố). Tập trừu tượng được phép lớn hơn tập cần thiết, nên có thể tạo *false positive*. Nhưng tự loại đích chỉ vì trông không phổ biến, không có chứng minh, sẽ dẫn tới *false negative* và mất soundness.

Mức độ chính xác cao hơn thường cần nhiều thời gian, bộ nhớ và thông tin chương trình hơn. Vì thế, kết quả của points-to analysis nên được đọc **cùng cấu hình và giả định**.

## 17. Đọc cảnh báo có đường alias

Giả sử một bộ phân tích phát cảnh báo minh họa:

~~~text
POTENTIAL_SQL_INJECTION at Repository.query(...)
Source: Controller.handle parameter untrustedName
Trace:
  saveName(alias, untrustedName)
  alias -> O_RequestBox
  original -> O_RequestBox
  write O_RequestBox.name
  read original.name
  concatenate SQL
  Statement.executeQuery(String)
~~~

Khi triage, hãy hỏi:

1. **Nguồn có tin cậy không?** `untrustedName` đến từ request/user input hay một hằng đã kiểm soát?
2. **Hai biến có alias thật trong bối cảnh này không?** Nếu `alias = original` trước lời gọi và không bị gán lại, bằng chứng mạnh. Nếu chỉ cùng `O_S` từ site trong vòng lặp, có thể là alias giả.
3. **Heap object có được trừu tượng hóa quá rộng không?** Có phải nhiều instance bị gộp thành một site?
4. **Ghi field có xảy ra trước đọc field trên cùng đường không?** Cần xét CFG, ngoại lệ, return sớm và thời điểm gán.
5. **Strong/weak update có phù hợp không?** Nếu gộp sai field, có thể làm mất hoặc sinh thêm taint.
6. **Call graph có đúng callee không?** Có overload, override, proxy hay framework làm thay đổi đích?
7. **Sink và biện pháp xử lý có đúng không?** Gọi `PreparedStatement.executeQuery()` với binding tham số khác việc ghép chuỗi đưa vào `Statement.executeQuery(String)`.
8. **Giới hạn công cụ là gì?** Có phân biệt flow/context/field/path không? Thiếu dependency hoặc mô hình thư viện có ảnh hưởng không?

Với một cảnh báo may-alias, nên diễn đạt **“có thể”** trừ khi có chứng minh must-alias hoặc đường dữ liệu cụ thể. Một cảnh báo có đường alias được giải thích rõ thường dễ review hơn lời nhắc chung chung “sensitive data may leak”.

## 18. Tích hợp points-to vào IDE, build, CI

Có thể triển khai một quy trình kiểm tra chất lượng Java theo các bước:

1. **Chọn câu hỏi cụ thể:** taint qua field, resource leak, dynamic dispatch hay side-effect analysis? Mỗi bài toán có yêu cầu points-to khác nhau.
2. **Xác định phạm vi và precision budget:** phân tích nội hay liên phương thức, flow-sensitive hay không, field-sensitive tới đâu, context sensitivity bao nhiêu?
3. **Đảm bảo môi trường đúng:** source level, JDK, classpath, bytecode, dependencies, annotation processing và các mô hình thư viện/phản xạ cần thiết.
4. **Chuẩn bị các tình huống kiểm thử rule:** hai biến chắc chắn alias; hai allocation site khác; hai đối tượng từ cùng site qua vòng lặp; alias qua tham số; alias qua field/mảng; call graph đa hình.
5. **Phản hồi trong IDE:** ưu tiên phân tích vừa đủ nhanh. Nếu mã đang gõ dở hoặc thiếu classpath, không được diễn giải tập points-to thiếu thông tin như bằng chứng no-alias.
6. **Kiểm tra trong build/CI:** chạy ruleset tái lập, quản lý thời gian/bộ nhớ và baseline, báo vị trí nguồn/đường chứng cứ khi công cụ hỗ trợ.
7. **Review cảnh báo:** kiểm tra alias, đường gọi, kiểu API và phép truyền giá trị trước khi sửa lỗi hoặc suppression hẹp.

Một số công cụ Java như **PMD**, **Error Prone**, **SpotBugs** và các hệ phân tích bảo mật sử dụng các kỹ thuật AST, bytecode, CFG, data-flow và heap analysis ở mức độ khác nhau. **Không mặc định tất cả đều có cùng thuật toán points-to hoặc cấu hình context sensitivity**; cần đối chiếu năng lực thực tế của phiên bản/rule được dùng.

## 19. Bài tập thực hành

### Bài 1 — Alias tại các thời điểm

~~~java
Box a = new Box();
Box b = a;
Box c = new Box();

b = c;
use(a, b, c);
~~~

**Hỏi:** Ngay tại `use`, những cặp biến nào chắc chắn alias trong luồng tuần tự này? Một phân tích flow-insensitive có thể cho tập `PT(b)` nào?

### Bài 2 — Hai đối tượng tại cùng allocation site

~~~java
Box first = null;
Box second = null;

for (int i = 0; i < 2; i++) {
    Box x = new Box(); // S
    if (i == 0) first = x;
    if (i == 1) second = x;
}
~~~

**Hỏi:** `PT(first) = PT(second) = {O_S}` có chứng minh `first == second` không? Vì sao?

### Bài 3 — Tính points-to của field

~~~java
Node a = new Node(); // A
Node b = new Node(); // B
Node c = a;
c.next = b;
Node d = a.next;
~~~

**Hỏi:** Tính `PT(c)`, `HEAP(O_A,next)` và `PT(d)` trong mô hình field-sensitive đơn giản.

### Bài 4 — Strong/weak update

Một abstract object `O_S` đại diện nhiều `Cell` được tạo ở cùng site S trong vòng lặp. Ban đầu `HEAP(O_S,value)={"old"}`. Một lệnh chỉ ghi field `value="new"` của **một** đối tượng runtime được đại diện bởi `O_S`.

**Hỏi:** Sau lệnh ghi, nên dùng strong update hay weak update? Tập kết quả là gì?

### Bài 5 — Đích gọi phương thức ảo

~~~java
interface Job { void run(); }
class EmailJob implements Job { public void run() {} }
class BatchJob implements Job { public void run() {} }

Job j;
if (sendEmail) {
    j = new EmailJob(); // E
} else {
    j = new BatchJob(); // B
}
j.run();
~~~

**Hỏi:** Points-to và call graph nên chứa những đích nào tại `j.run()`? Có phải hai phương thức `run` cùng được gọi trong một lần chạy?

### Bài 6 — Taint qua alias

~~~java
class Data { String text; }

static void fill(Data target, String input) {
    target.text = input;
}

static String fetch(Data source) {
    return source.text;
}

Data left = new Data();
Data right = left;
fill(right, requestInput);
String value = fetch(left);
~~~

**Hỏi:** Nếu `requestInput` là tainted, giá trị `value` có thể mang taint không? Cần những thông tin interprocedural nào để chứng minh đường truyền?

### Bài 7 — Phân biệt nullness với points-to

Một biến `x` có `PT(x) = {O_A}` nhưng ở một nhánh khác nó được gán `null`.

**Hỏi:** Có thể kết luận `x` luôn khác null không? Cần mô hình hóa điều gì thêm?

### Bài 8 — Flow-insensitive false positive

~~~java
Object a = new Object(); // A
Object b = new Object(); // B
Object x = a;
x = b;
check(x == a);
~~~

**Hỏi:** Một phân tích flow-insensitive có thể coi phép so sánh `x==a` là khả thi không? Phân tích flow-sensitive có thể kết luận gì trong đoạn mã tuần tự?

### Gợi ý đáp án

1. Tại `use`, `b` và `c` cùng tham chiếu đối tượng tạo ở site C; `a` trỏ đối tượng ở site A. Phân tích flow-insensitive có thể giữ `PT(b)={O_A,O_C}` vì không phân biệt lần gán cũ và mới.
2. **Không**. Site S được thực thi hai lần tạo hai đối tượng runtime khác nhau. `O_S` là phần tử trừu tượng đại diện cả hai; giao tập points-to chỉ dẫn tới may-alias theo xấp xỉ.
3. `PT(c)={O_A}`, `HEAP(O_A,next)={O_B}`, `PT(d)={O_B}`.
4. Dùng **weak update** để không xóa giá trị của những đối tượng khác cùng abstract site. Kết quả là `{"old","new"}`, giả định miền lưu các giá trị chuỗi ở mức này.
5. `PT(j)={O_E,O_B}`. Call graph chứa đích `EmailJob.run` và `BatchJob.run`. Mỗi lần chạy chỉ một đối tượng nhận được chọn ở đoạn này.
6. **Có**, `value` có thể tainted. Cần ánh xạ actual–formal giữa caller và `fill`/`fetch`, points-to chứng minh `left`/`right` cùng đối tượng, mô hình `Data.text` và summary heap write/read.
7. **Không**. `null` không phải đối tượng heap và có thể cần trạng thái nullness riêng; `PT(x)={O_A}` chưa loại khả năng `null`.
8. Một phân tích flow-insensitive có thể giữ `O_A` trong `PT(x)` nên coi `x==a` khả thi. Với thứ tự gán và không có thao tác khác, flow-sensitive có thể biết `x` chỉ trỏ `O_B` tại `check`, trong khi `a` trỏ `O_A`, nên so sánh sai.

## 20. Ghi nhớ

- **Points-to analysis** tính tập các **đối tượng trừu tượng** mà tham chiếu có thể trỏ đến; đó là **xấp xỉ may-analysis**, không phải danh sách chính xác các đối tượng runtime.
- **Allocation-site abstraction** giúp phân tích hữu hạn nhưng có thể gộp nhiều đối tượng runtime được tạo tại cùng một biểu thức `new`.
- **Tập points-to giao nhau cho biết có khả năng alias theo mô hình; không chứng minh must-alias**. Tập rời nhau có thể chứng minh no-alias nếu mô hình sound và đầy đủ với các đối tượng đang xét.
- **Abstract heap** chứa thông tin về field và phần tử mảng. Ghi qua một alias có thể ảnh hưởng dữ liệu đọc qua alias khác.
- **Strong update** chỉ hợp lệ khi chứng minh vị trí ghi đủ chính xác và duy nhất; **weak update** giữ giá trị cũ cùng giá trị mới khi abstract object có thể đại diện nhiều vị trí thực.
- **Flow, context, field, array, path sensitivity** là các trục độc lập quyết định độ chính xác và chi phí.
- Points-to hỗ trợ **call graph, interprocedural data flow, taint, nullness và resource analysis**, nhưng không thay thế phân tích ngữ nghĩa, điều khiển hoặc mô hình thư viện.
- Khi đọc cảnh báo Java, hãy xem **đường đi giữa biến, abstract object, field, call site và sink**, đồng thời kiểm tra abstract object có đang gộp các đối tượng runtime khác nhau hay không.

**Câu hỏi trọng tâm:** “Các tham chiếu này **có thể** cùng đi tới đối tượng nào, bộ phân tích đang **gộp những đối tượng thực nào** vào một abstract object, và việc gộp ấy có làm thông tin ghi/đọc hoặc cảnh báo thay đổi ra sao?”
