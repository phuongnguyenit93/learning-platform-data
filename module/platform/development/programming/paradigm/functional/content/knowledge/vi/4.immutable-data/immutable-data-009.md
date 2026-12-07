# Chi phí sao chép, chia sẻ cấu trúc và tuổi thọ phiên bản cũ

Một đối tượng bất biến không thể sửa tại chỗ, nên khi dữ liệu thay đổi, chương trình cần biểu diễn **một giá trị mới**. Điều đó đặt ra câu hỏi thực dụng: nếu một danh sách có một triệu phần tử mà chỉ sửa một phần tử, có phải sao chép một triệu phần tử cho mỗi lần cập nhật không? Và nếu nhiều phiên bản cùng tham chiếu những phần dữ liệu chung, vì sao giữ lại một phiên bản cũ đôi khi khiến heap tăng mãi?

Trong chương **Dữ liệu bất biến** của module **FUNCTIONAL_PROGRAMMING**, ta sẽ nghiên cứu chính những đánh đổi này: **chi phí sao chép**, **chia sẻ cấu trúc (structural sharing)**, **cấu trúc dữ liệu bền vững theo phiên bản (persistent data structures)** và **tuổi thọ của các phiên bản cũ**. Mục tiêu không phải khẳng định bất biến luôn nhanh hơn, mà là biết **đo đúng chi phí và chọn mô hình sở hữu dữ liệu phù hợp**.

Một sơ đồ khởi đầu:

~~~text
Mutable update:
  version A [a, b, c, d] --set(2,x)--> [a, b, x, d]
            ^ bị thay đổi tại chỗ; A không còn là ảnh chụp cũ.

Full-copy immutable update:
  version A [a, b, c, d]
  version B [a, b, x, d]  (một collection mới)

Structural-sharing immutable update:
  version A ---- root A ---+--- nhánh cũ 1
                          +--- nhánh cũ 2
  version B ---- root B ---+--- chia sẻ nhánh cũ 1
                          +--- nhánh mới 2
~~~

**Sau bài học, bạn có thể:**

- Phân biệt **mutable object**, **unmodifiable view**, **shallow immutable collection**, **deep immutable value**, **snapshot** và **persistent data structure**.
- Ước lượng chi phí thời gian, số object được cấp phát và bộ nhớ còn giữ của *full copy*, *path copying*, *copy-on-write* và *structural sharing*.
- Giải thích cách `cons` list, persistent tree, vector trie và HAMT giữ các nhánh **bất biến** chung giữa nhiều phiên bản.
- Phân tích đồ thị reference để xác định **vì sao phiên bản cũ vẫn sống**, khi nào GC có thể thu hồi và vì sao một cache hoặc iterator có thể giữ cả object graph.
- Dùng `AtomicReference` để công bố an toàn các **immutable snapshots** và hiểu giới hạn của compare-and-set, retry và version conflict.
- Xây một ví dụ **Java 17** hoàn chỉnh: cấu trúc *persistent segment tree* lưu số lượng tồn kho, mỗi cập nhật chỉ sao chép đường đi, các bản cũ giữ nguyên.
- Kiểm thử giá trị, chia sẻ nút, chi phí, nhiều phiên bản, concurrent updates và những tính chất tổng quát của cấu trúc bất biến.
- Đưa ra quyết định thiết kế có căn cứ: **khi nào dùng bản sao toàn bộ, khi nào dùng persistent collection, khi nào dùng mutable state có ranh giới, và khi nào cần chính sách dọn lịch sử**.

Trong bài, *persistent* có nghĩa **giữ được các phiên bản logic cũ sau khi cập nhật**, **không đồng nghĩa** dữ liệu tự được lưu xuống ổ đĩa hay sống qua lần khởi động lại JVM. Khái niệm này dễ bị nhầm với *database persistence*.

## 1. Bài toán giá trị mới: không sửa dữ liệu cũ

Giả sử một đơn hàng có các dòng:

~~~java
record Line(String sku, int quantity) {}

List<Line> before = List.of(
    new Line("JAVA", 2),
    new Line("FP", 1),
    new Line("BOOK", 3)
);
~~~

Ta muốn tăng số lượng `"FP"` lên 4 nhưng vẫn giữ `before` để tạo báo cáo đối chiếu. Với **immutable update**, lời gọi tạo một giá trị khác:

~~~java
List<Line> updated = new java.util.ArrayList<>(before);
updated.set(1, new Line("FP", 4));
List<Line> after = List.copyOf(updated);

System.out.println(before.get(1).quantity()); // 1
System.out.println(after.get(1).quantity());  // 4
~~~

Ở đây `Line` là record chỉ giữ `String` và `int`, đều không chứa mutable state có thể thay đổi từ bên ngoài. Việc tạo `after` không sửa `before`, nên một yêu cầu đã chụp `before` có thể tiếp tục tính theo số lượng cũ.

### 1.1. Lợi ích của nhiều phiên bản

Một giá trị bất biến có thể được:

- Truyền qua các bước `map`/`filter`/`fold` mà không lo hàm sau sửa lại dữ liệu đã kiểm tra.
- Chia sẻ giữa nhiều thread đang đọc, khi snapshot đã được **publish an toàn**.
- Ghi nhớ làm `undo`/`redo`, phục vụ optimistic UI hoặc mô phỏng *what-if*.
- Dùng làm input xác định cho pure function, test và memoization nếu key/value đủ bất biến.
- Giữ trong một transaction để đọc nhất quán theo một revision trong phạm vi giao thức thích hợp.

### 1.2. Chi phí không thể bỏ qua

Giá trị mới cần được tạo hoặc mô tả. Điều đó có thể đòi:

- Copy `n` references của một mảng hoặc `ArrayList`.
- Cấp phát nút mới trên đường cập nhật một cây.
- Tính lại hash, checksum hoặc metadata của nút mới.
- Giữ thêm các phiên bản cũ, làm các node cũ **không còn được GC thu hồi**.
- Tăng số object/indirection, gây áp lực cache CPU và GC.

Không có phương pháp nào “miễn phí”. Chia sẻ cấu trúc tối ưu **loại chi phí khác nhau** tùy đặc điểm truy cập và vòng đời version.

## 2. Bốn nghĩa thường bị trộn của “immutable”

| Khái niệm | Điều được bảo đảm | Điều không tự được bảo đảm |
| --- | --- | --- |
| **Mutable object** | Có thể sửa state qua API/alias | Giữ giá trị cũ sau thay đổi |
| **Unmodifiable view** | Người giữ view không sửa được qua view | Backing collection không đổi |
| **Shallow immutable snapshot** | Cấu trúc collection không sửa được và tách khỏi nguồn | Các phần tử mutable không đổi |
| **Deep immutable value** | Mọi thành phần có thể quan sát theo mô hình đều không đổi | Không phát sinh allocation/tốn bộ nhớ |
| **Persistent data structure** | Tạo version mới mà giữ version cũ hợp lệ | Tự lưu vào database, tự có retention/eviction |

**Unmodifiable** là hạn chế **API sửa đổi**; **immutable** là tính chất **giá trị không thay đổi** trong phạm vi quan sát; **persistent** là khả năng **tái sử dụng các phiên bản giá trị sau update**. Ba điều liên quan nhưng không đồng nhất.

### 2.1. Unmodifiable view vẫn có thể nhìn thấy dữ liệu nguồn đổi

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);

source.add("B");
System.out.println(view); // [A, B]
~~~

Caller không thể `view.add("C")`, nhưng view không phải snapshot độc lập. Nếu gọi nó là ảnh chụp bất biến rồi đưa vào một phép tính cần cùng input cho cùng output, ta đã giấu một phụ thuộc vào `source`.

### 2.2. `List.copyOf` chụp cấu trúc, không deep-copy element

~~~java
final class MutableItem {
    int quantity;
    MutableItem(int q) { this.quantity = q; }
}

MutableItem item = new MutableItem(2);
List<MutableItem> source = new ArrayList<>(List.of(item));
List<MutableItem> snapshot = List.copyOf(source);

source.clear();
System.out.println(snapshot.size()); // 1

item.quantity = 9;
System.out.println(snapshot.get(0).quantity); // 9
~~~

`List.copyOf` **cắt alias với cấu trúc list nguồn** khi cần, nhưng vẫn giữ reference đến các phần tử. Nếu phần tử là mutable object thì *snapshot theo giá trị của phần tử* chưa hình thành.

### 2.3. `record` không tự làm toàn bộ object graph bất biến

~~~java
record Cart(List<MutableItem> items) {}

Cart cart = new Cart(source);
~~~

`Cart.items()` trả reference tới List được truyền vào. Dù component record là final, caller có thể sửa object được tham chiếu. Muốn model thật sự ổn định, hãy dùng **immutable element** và defensive copy:

~~~java
record ItemValue(String sku, int quantity) {}

record SafeCart(List<ItemValue> items) {
    SafeCart {
        items = List.copyOf(items);
    }
}
~~~

Điều kiện cần: `ItemValue` chứa `String` và primitive bất biến; nếu sau này thêm `byte[]` hoặc nested mutable list, cần xét lại mức sâu của snapshot.

## 3. Chi phí sao chép đầy đủ

Xét một mảng có `n` phần tử và thao tác thay **một phần tử**:

~~~java
int[] original = {10, 20, 30, 40};
int[] next = original.clone();
next[2] = 99;
~~~

Với mảng primitive:

- Tạo mảng mới tốn \(O(n)\) thời gian copy.
- Dùng thêm \(O(n)\) bộ nhớ cho mảng mới.
- `original` vẫn nguyên, `next` độc lập về giá trị phần tử.

Với mảng **reference**, sao chép mảng thường chỉ sao chép các reference: không tự deep-copy object được chỉ tới.

### 3.1. Ví dụ bất biến bằng full copy

~~~java
static <T> List<T> withReplaced(
        List<T> input, int index, T value) {
    List<T> copy = new java.util.ArrayList<>(input);
    copy.set(index, value);
    return List.copyOf(copy);
}
~~~

Với `n` phần tử, mỗi lần replace ở vị trí bất kỳ cần \(O(n)\) để copy reference. Thao tác này rất dễ đọc, dễ kiểm, phù hợp với list nhỏ hoặc cập nhật thưa.

**Giới hạn:** `List.copyOf` từ chối null, và `withReplaced` không chụp sâu các phần tử mutable. Một `List<T>` chưa chắc đã biểu diễn một giá trị bất biến đủ mạnh để làm key cache hoặc chia sẻ concurrent.

### 3.2. Nếu giữ rất nhiều phiên bản đầy đủ

Giả sử có `v` phiên bản, mỗi phiên bản là mảng riêng `n` phần tử:

\[
\text{Bộ nhớ cho vùng phần tử}=\Theta(vn).
\]

Ví dụ minh họa chỉ tính **vùng reference**, giả sử reference 8 byte (kích thước thực phụ thuộc JVM và *compressed oops*):

~~~text
n = 1.000.000 entries
v = 100 versions
8 bytes / reference (giả định)

100 × 1.000.000 × 8
  = 800.000.000 bytes
  ≈ 763 MiB
~~~

Chưa tính header mảng, alignment, collection wrapper, metadata, phần tử object, GC và các cấu trúc khác. Đây là **ước lượng để hiểu xu thế**, không phải thông số bộ nhớ chính xác của một JVM cụ thể.

### 3.3. Nhưng full copy không phải lúc nào cũng tệ

Một `ArrayList` có layout lưu reference **liên tục**, thường thân thiện CPU cache khi duyệt và truy cập theo index. Các node cây riêng lẻ có nhiều object và pointer chasing. Với `n` nhỏ hoặc số lần update ít, full copy có thể **nhanh hơn** persistent tree dù có Big-O kém hơn.

**Bài học hiệu năng:** ưu tiên đo với workload thật, tránh suy luận “\(O(\log n)\) luôn nhanh hơn \(O(n)\)” khi `n` nhỏ, overhead cấp phát và locality chi phối.

## 4. Sao chép nông, sao chép sâu và bảo vệ ownership

Khi review chi phí sao chép, phải hỏi **“đang sao chép cái gì?”**.

~~~text
Original List ----------> Item A (mutable)
                      \-> Item B (mutable)

Shallow copy List ------> Item A (same reference)
                      \-> Item B (same reference)

Deep value snapshot ---> Item A' (immutable value)
                      \-> Item B' (immutable value)
~~~

### 4.1. Shallow copy có thể đủ

Với `List<String>` hoặc `List<record Line(String,int)>`, các phần tử đã bất biến, chỉ copy cấu trúc list là đủ để tạo value snapshot theo mô hình đó.

### 4.2. Deep copy không miễn phí

Nếu object graph có hàng triệu nút mutable, deep-copy toàn bộ có thể tốn rất nhiều thời gian và bộ nhớ, đôi khi phải xử lý **cycle**, **sharing** và identity. Copy không đúng có thể:

- Lặp vô hạn với cycle.
- Phá tương quan hai reference vốn chỉ tới cùng một object.
- Nhân đôi dữ liệu lớn không cần thiết.
- Giữ alias mutable ở một trường bị bỏ sót.

Một giải pháp thường tốt hơn là **chuẩn hóa mutable input thành kiểu giá trị** ở ranh giới I/O/validation, rồi chỉ làm việc với immutable values phía trong.

### 4.3. `List.copyOf` và `Stream.toList` có hợp đồng khác nhau

| API Java | Kết quả chính | Với null element | Ghi chú |
| --- | --- | --- | --- |
| `Collections.unmodifiableList(x)` | View không cho sửa qua view | Theo backing list | Backing list thay đổi vẫn nhìn thấy |
| `new ArrayList<>(x)` | Mutable shallow copy | Cho phép null | Caller vẫn sửa được |
| `List.copyOf(x)` | Unmodifiable snapshot theo cấu trúc | **Không cho null** | Có thể tái sử dụng collection unmodifiable đầu vào |
| `stream.toList()` | Unmodifiable List theo traversal | Có thể chứa null | Không deep-copy element |
| `Collectors.toList()` | Một List không được bảo đảm loại/mutability cụ thể | Phụ thuộc collector | Không nên dựa vào việc nó luôn là ArrayList |

`List.copyOf` **có thể** trả lại cùng một immutable collection đã có thay vì luôn cấp phát mới; hợp đồng không yêu cầu “copy vật lý mỗi lần”. Quan trọng là **ngữ nghĩa value snapshot**, không phải identity hay số object tạo ra.

## 5. Structural sharing: dùng lại phần chưa đổi

**Structural sharing** nghĩa là phiên bản mới và cũ có thể cùng tham chiếu tới **các node bất biến** chứa phần dữ liệu không thay đổi. Ta chỉ tạo node mới trên những đường/nhánh cần thay:

~~~text
Version 0:               Version 1:
     A                       A'
    / \                     /  \
   B   C                   B    C'
      / \                      /  \
     D   E                    D    E'

Chia sẻ: B, D (cùng object bất biến)
Mới: A', C', E'
Phiên bản cũ: A, C, E vẫn giữ nguyên.
~~~

Đây là **đồ thị có hướng không chu trình (DAG)**, không phải hai cây độc lập hoàn toàn: nhiều root có thể cùng trỏ đến một subtree.

### 5.1. Điều kiện đúng đắn quan trọng nhất

**Node được chia sẻ phải bất biến theo mọi đường quan sát được.** Nếu thread A sửa node B trong khi version 0 và version 1 cùng dùng B, cả hai version sẽ đổi giá trị.

~~~text
Không an toàn:
  oldRoot ----> shared MutableNode
  newRoot ----> shared MutableNode
                        |
                     node.value = 99

An toàn:
  oldRoot ----> immutable Node(value=10)
  newRoot ----> immutable Node(value=10)
  phần cần thay -> Node'(value=99) mới
~~~

### 5.2. Có thể chia sẻ dữ liệu mà không giữ mọi phiên bản

Giữ `latestRoot` không tự động có nghĩa giữ lại tất cả old roots. Khi không còn reference tới một phiên bản cũ, các node **chỉ thuộc riêng phiên bản đó** có thể trở thành đối tượng đủ điều kiện GC. Những node vẫn được root mới tham chiếu **phải tiếp tục sống** vì chúng là phần của dữ liệu hiện hành.

## 6. Ví dụ đơn giản: persistent singly-linked list

Một danh sách liên kết đơn bất biến có cấu trúc:

~~~java
record Cons<T>(T head, Cons<T> tail) {}
~~~

Để thêm đầu, chỉ tạo **một node**:

~~~java
Cons<Integer> old = new Cons<>(2, new Cons<>(3, null));
Cons<Integer> next = new Cons<>(1, old);

System.out.println(old.head());  // 2
System.out.println(next.head()); // 1
System.out.println(next.tail() == old); // true
~~~

`next` chia sẻ toàn bộ đuôi `old`. Nếu giá trị `T` cũng bất biến, một lần *prepend*:

- Thời gian \(O(1)\).
- Bộ nhớ tăng \(O(1)\) node.
- Cả hai version dùng được.

### 6.1. Không phải update nào cũng O(1)

Với singly-linked list, thay phần tử ở vị trí `k` thường phải **tạo lại prefix từ đầu tới k** để nối vào tail bất biến:

\[
\text{Thời gian } O(k),\qquad
\text{node mới }O(k).
\]

Nếu `k` gần cuối danh sách, chi phí vẫn là \(O(n)\). Chia sẻ cấu trúc **không tự làm mọi phép update nhanh**; cần chọn cấu trúc theo kiểu truy cập.

### 6.2. Với kiểu Java record, bảo vệ phần tử mutable

`Cons<List<String>>` vẫn có thể chứa một List mutable. Bản thân `Cons` có component reference final không làm sâu toàn bộ giá trị `head` trở thành immutable. Khi xây persistent collection tổng quát, hợp đồng **ownership của phần tử** phải được xác định riêng.

## 7. Persistent vector: cây nông với nhánh lớn

Một persistent vector thường dùng **cây có branching factor lớn**, ví dụ 32, thay vì danh sách liên kết. Index được chia thành các phần theo bit để đi qua từng tầng:

~~~text
                Root
       /         |         \
    Node       Node        Node
   / ... \    / ... \     / ... \
  chunks      chunks       chunks

set(index,value):
  tạo các node mới trên đường tới chunk của index,
  các node/chunk khác được chia sẻ.
~~~

Nếu mỗi node có tối đa \(b\) nhánh, chiều cao gần:

\[
h=\lceil\log_b n\rceil.
\]

Với `b=32`, chiều cao nhỏ ngay cả khi có nhiều phần tử. Một lần **random access** hoặc **set** trên persistent vector được thiết kế phù hợp thường dùng \(O(\log_b n)\) bước, và update path-copy khoảng \(O(\log_b n)\) node (mỗi node có thể chứa một mảng tham chiếu cố định cỡ `b`).

### 7.1. Đánh đổi về hằng số

Việc copy một node vector có thể copy **cả mảng 32 references**, không phải 1 reference. Vì vậy chi phí thực tế gần:

~~~text
O(b × log_b n) references copied per update
~~~

với `b` coi là hằng số. Thiết kế này giảm chiều cao và cải thiện locality so với cây nhị phân thuần túy, nhưng không có một branching factor tối ưu cho mọi JVM/workload.

### 7.2. Append, pop và tail optimization

Nhiều persistent vectors giữ một **tail chunk** để `append` thường nhanh, có đường xử lý riêng khi tail đầy. Độ phức tạp có thể được mô tả là *amortized* hoặc bounded theo thiết kế cụ thể. Không nên khẳng định mọi vector mọi thư viện đều có đúng một số lượng allocation cho mọi thao tác.

### 7.3. Nếu mục đích là duyệt liên tục rất lớn?

Một `int[]` hoặc primitive array có locality tốt hơn cây nhiều object. Khi đọc/scan là workload chủ yếu và hiếm update, **full-copy snapshot có thể hợp lý hơn**; cần benchmark trước khi chọn persistent vector chỉ vì bất biến là mục tiêu thiết kế.

## 8. Persistent map và HAMT

**Hash Array Mapped Trie (HAMT)** sử dụng các phần của hash để đi qua một trie nhiều nhánh. Thay đổi một key thường chỉ cần **path copying** các node trên đường đi tới entry của key ấy.

~~~text
hash(key) = 10101...
             | |
      mỗi nhóm bit chọn một nhánh trie
             |
             v
       node -> node -> entry

put(key, value):
  root' -> node' -> node' -> entry mới
             \--> các nhánh không đổi được chia sẻ.
~~~

Các implementation có thể dùng **bitmap-indexed nodes**, array ngắn và node loại đặc biệt để tiết kiệm bộ nhớ. Đây là một mẫu thiết kế, không phải một cấu trúc mặc định có sẵn với toàn bộ tính chất đó trong `java.util.HashMap`.

### 8.1. Chi phí theo bề rộng hash

Trong trường hợp hash phân bố tương đối tốt và trie có branching factor cố định, chiều sâu nhỏ, thao tác thường được mô tả gần \(O(\log_b n)\) hoặc gần hằng số thực dụng với hash có số bit cố định. Nhưng:

- **Hash collisions** có thể tạo bucket/nút collision cần tìm trong nhiều entry.
- `hashCode`/`equals` của key có thể tốn kém.
- Key mutable làm hash thay đổi sau insert thì cả map bất biến cũng không thể tự chữa lỗi equality/hash.
- Một số thao tác có thể phải rebuild node array hoặc xử lý bitmaps khác nhau.
- Iterator có thể giữ root và làm sống nhiều node.

Do đó không nên ghi “HAMT mọi trường hợp O(1) tuyệt đối” hoặc bỏ qua chi phí key.

### 8.2. Persistent map thích hợp khi nào?

Khi ứng dụng cần:

- Nhiều snapshots `key -> value` ở các thời điểm khác nhau.
- Update thường xuyên nhưng chỉ thay ít key mỗi lần.
- Chia sẻ các submap bất biến giữa version.
- Pure transformations và undo/redo.

Với tập dữ liệu nhỏ hay read-through cache đơn giản, `Map.copyOf(newHashMap)` vẫn có thể đủ tốt, ít lớp trừu tượng và dễ debug hơn.

## 9. Persistent tree: path copying và cân bằng

Một cây nhị phân tìm kiếm có node bất biến:

~~~java
record Node(int key, String value, Node left, Node right) {}
~~~

Khi thay giá trị một key, ta tạo **node mới ở key đó và mọi tổ tiên trên đường về root**, còn các nhánh không đi qua key được giữ nguyên:

~~~text
            oldRoot                    newRoot
            /    \                     /     \
           L      R                   L       R'
                 / \                         /  \
                A   B                       A    B'

   L và A chia sẻ; chỉ R', B' và newRoot được tạo mới.
~~~

Nếu cây cân bằng với \(n\) phần tử:

- `get`: \(O(\log n)\).
- `set`: \(O(\log n)\) thời gian và node mới cho đường đi.
- Giữ nhiều versions: thêm khoảng \(O(\log n)\) node **mỗi update**, bên cạnh bộ khung ban đầu \(O(n)\).

Nếu cây **không cân bằng**, chiều cao có thể \(O(n)\), và path copying mất \(O(n)\). Cần dùng AVL, Red-Black, treap hoặc cấu trúc chuyên biệt nếu yêu cầu bảo đảm theo trường hợp xấu.

### 9.1. Rotations không bắt buộc mutate node cũ

Persistent AVL/Red-Black tree có thể biểu diễn rotations bằng **node bất biến mới**, giữ nguyên những nhánh không đổi. Như vậy balance invariant và old-version guarantee vẫn đúng.

### 9.2. Tại sao chọn persistent segment tree trong bài thực hành?

Segment tree phù hợp khi:

- Số slot có chỉ số nguyên **cố định** (`0..n-1`).
- Mỗi slot giữ một quantity không âm.
- Cần `get`, `set`, `sum(range)` và `total`.
- Mỗi cập nhật chạm **một đường từ root tới leaf**.

Nó dễ chứng minh chi phí cập nhật \(O(\log n)\), dễ đếm số node được chia sẻ, và dễ mô phỏng việc nhiều người cùng đọc inventory snapshot.

Segment tree **không phải thay thế trực tiếp cho map có key tùy ý**. Nếu SKU xuất hiện, biến mất và không được gán index ổn định, có thể cần persistent map hoặc một lớp ánh xạ SKU -> index được version hóa.

## 10. Bảng chi phí so sánh theo workload

Đặt `n` là số phần tử đang có và `v` là số phiên bản cần giữ. Các con số sau là **độ phức tạp điển hình của mô hình**, không phải cam kết cho mọi thư viện/cấu hình.

| Cấu trúc/phép toán | Đọc index/key | Một thay đổi nhỏ | Bộ nhớ cho `v` versions giữ lại | Ghi chú |
| --- | --- | --- | --- | --- |
| Mutable array/list tại chỗ | \(O(1)\) index | \(O(1)\) | \(O(n)\) cho latest | Không tự giữ old version |
| Full-copy array/list | \(O(1)\) index | \(O(n)\) | \(O(vn)\) | Dễ hiểu, locality tốt |
| Persistent linked list, prepend | \(O(1)\) head | \(O(1)\) | \(O(n+v)\) cho `v` prepend | Random access \(O(n)\) |
| Persistent linked list, set tại `k` | \(O(k)\) | \(O(k)\) | Tùy các prefix được giữ | Đuôi sau `k` được chia sẻ |
| Balanced persistent tree | \(O(\log n)\) | \(O(\log n)\) | \(O(n+v\log n)\) | Chiều cao cần được khống chế |
| Persistent vector trie | \(O(\log_b n)\) | \(O(\log_b n)\) node | \(O(n+v\,b\log_b n)\) refs gần đúng | `b` là branching factor cố định |
| HAMT map | Theo hash/trie | Theo hash/trie | Phụ thuộc phân bố hash và versions | Cần tính key/hash/collisions |
| `CopyOnWriteArrayList` | \(O(1)\) index | \(O(n)\) copy backing array | Phụ thuộc iterator/snapshot cũ | Hợp lý cho rất nhiều đọc, ít ghi |

Ở bảng, \(O(n+v\log n)\) nghĩa là **một cấu trúc ban đầu** và tối đa \(v\) thay đổi path-copy trên cấu trúc cân bằng, với mỗi version còn được giữ. Nếu chỉ giữ latest, node cũ bị thay thế có thể được thu hồi, nên memory steady-state và allocation rate khác nhau.

### 10.1. So số lượng node bằng ví dụ n = 8

Một segment tree nhị phân đầy đủ gồm `8` lá có:

\[
2n-1=15\text{ node}.
\]

Khi thay 1 lá, có 3 cấp tổ tiên cộng chính lá, tạo **4 node mới**:

~~~text
Original version:
  15 nodes

New version (set 1 slot):
  4 new nodes
  11 existing nodes shared

If both roots retained:
  15 + 4 = 19 distinct nodes

If only latest root retained:
  15 nodes reachable from latest,
  replaced old-only nodes become GC-eligible.
~~~

Con số đúng cho cây cân bằng đầy đủ `n=8`; với `n` không phải lũy thừa của 2, chiều dài đường đi có thể chênh 1 cấp.

### 10.2. Chi phí thời gian và retention là hai phép đo khác nhau

Hai lệnh đều có thể cấp phát 4 node:

~~~text
Version 0 -> Version 1
Version 1 -> Version 2
~~~

Nhưng nếu chỉ giữ `Version 2`, các node chỉ còn thuộc version 0/1 không cần giữ nữa. Nếu lưu cả ba roots trong `history`, chúng có thể còn reachable. **Allocation rate không bằng retained heap.**

### 10.3. Đọc toàn bộ dữ liệu cũng có giá

Persistent tree truy cập index \(O(\log n)\) và nhiều pointer indirections. Nếu phải xuất hàng triệu phần tử thành một `List`, việc duyệt và materialize vẫn cần ít nhất \(O(n)\) thời gian và thường \(O(n)\) không gian đầu ra. Structural sharing giúp **cập nhật và giữ version**, không làm việc đọc hay serialize toàn bộ trở thành \(O(\log n)\).

## 11. Chia sẻ cấu trúc và bất biến sâu là một cặp điều kiện

Một đồ thị chia sẻ nhiều node chỉ an toàn khi **đường reference chia sẻ không mở ra mutable state có thể bị sửa ngoài ý muốn**.

Ví dụ lỗi:

~~~java
record Leaf(List<Integer> values) {}

List<Integer> source = new java.util.ArrayList<>(List.of(1, 2));
Leaf shared = new Leaf(source);
// Nhiều version cùng trỏ tới shared.
source.set(0, 99); // Mọi version nhìn thấy giá trị mới.
~~~

`Leaf` là record nhưng vẫn giữ `List` mutable. Cách sửa:

~~~java
record Leaf(List<Integer> values) {
    Leaf {
        values = List.copyOf(values);
    }
}
~~~

Với `Integer` immutable và nguồn **được chụp nhất quán**, node chia sẻ an toàn theo mô hình đó.

### 11.1. Không biến cache correctness thành chuyện tình cờ

Nếu `CacheKey` chứa `List<MutableOrderLine>`, hash/equality có thể đổi khi caller sửa Line. Một `ConcurrentHashMap` chỉ bảo vệ **thao tác cấu trúc của map**, không sửa được tính bất biến của key. Với persistent structure, mọi key/value cần có một hợp đồng equality/hash ổn định hoặc snapshot theo giá trị rõ.

### 11.2. Các reference ngoài cần được xem như root

Kể cả node được khai báo private, một API trả một mutable `List` lấy từ lá của cây sẽ rò alias. Đánh giá cấu trúc persistent cần xem toàn bộ **public API**, serialization, `iterator`, `subList`, `view`, lazy computation và các callback được trao reference nội bộ.

### 11.3. Đồng nhất tham chiếu khác đồng nhất giá trị

~~~java
record Point(int x, int y) {}

Point a = new Point(1, 2);
Point b = new Point(1, 2);

System.out.println(a.equals(b)); // true
System.out.println(a == b);      // false
~~~

Một persistent implementation có thể **tái sử dụng node có nội dung bằng nhau** hoặc **tạo node mới tương đương về giá trị**. Người sử dụng value API không nên dựa vào `==` cho domain equality. Tuy nhiên, code test bên trong cấu trúc có thể dùng `==` để **xác minh chia sẻ reference là một tối ưu cụ thể**, không dùng nó làm kết quả nghiệp vụ.

## 12. Phiên bản logic và thời điểm cập nhật

Một persistent collection có thể có:

~~~text
root_v0
   |
   +--- set(index=3,value=7) ---> root_v1
                                 |
                                 +--- set(index=5,value=4) ---> root_v2
~~~

Mỗi root là một **giá trị toàn bộ dataset ở một thời điểm logic**, không chỉ là một thay đổi nhỏ.

### 12.1. Version number và root reference

~~~java
record Snapshot(long revision, Object immutableRoot) {}
~~~

Đây là mô tả khái niệm. Một snapshot có thể mang `revision` để giao thức bên ngoài biết dữ liệu thuộc phiên bản nào. Nhưng **revision không thay thế node value**; cùng revision bị dùng lại cho hai nội dung khác nhau có thể gây lỗi cache, optimistic concurrency hoặc audit.

### 12.2. Snapshot không tự cập nhật

Nếu caller giữ `Snapshot v0`, nó sẽ tiếp tục thấy giá trị v0 kể cả khi hệ thống publish v1. Đó là **ưu điểm của bất biến** cho tính ổn định của một request. Nếu yêu cầu “luôn mới nhất”, caller phải **lấy snapshot mới** hoặc dùng một hợp đồng cập nhật rõ.

### 12.3. Read consistency và freshness là hai mục tiêu

- **Consistent snapshot:** một lần tính dùng các trường thuộc cùng một snapshot.
- **Freshness:** snapshot có mới nhất theo yêu cầu kinh doanh không?

Một snapshot bất biến có thể **nhất quán nhưng đã cũ**. Hệ thống vẫn cần chính sách khi nào request đọc revision mới và khi nào từ chối revision đã hết hiệu lực.

## 13. Tuổi thọ phiên bản cũ: GC nhìn đồ thị reachability

Garbage collector không quan tâm một biến tên là `oldVersion` hay `currentVersion`. Nó quan tâm object nào **còn reachable từ các GC roots** (thread stacks, static fields và những reference liên quan theo runtime).

~~~text
GC roots
  |
  +--> AtomicReference.current --> root_v2 --> node mới + node shared
  |
  +--> history[0] -----------> root_v0 --> node cũ + node shared
  |
  +--> history[1] -----------> root_v1 --> node cũ + node shared

  shared subtree được trỏ tới từ nhiều roots.
  old-only subtree vẫn sống nếu root cũ còn reachable.
~~~

### 13.1. Giữ một root có thể giữ cả đồ thị lớn

Một `List<Version>` history chỉ chứa **vài references tới root**, nhưng mỗi root có thể dẫn đến hàng nghìn hoặc hàng triệu node. **Không thể suy retained memory từ kích thước list history**.

### 13.2. Bỏ root mới có thể không thu hồi node shared

Nếu chỉ bỏ `root_v0` nhưng `root_v1` vẫn dùng một số node cũ, các node shared ấy không được thu hồi — và **không nên**: chúng vẫn là dữ liệu sống của v1.

Nếu loại bỏ tất cả root cũ, chỉ những node **không thể tới từ current root hoặc root khác** mới đủ điều kiện GC. GC thực tế thu hồi khi nào tùy collector, áp lực heap và thời điểm thu gom; không có cam kết xóa ngay lập tức sau `history.clear()`.

### 13.3. Thu hồi phiên bản cũ không làm cấu trúc hiện hành sai

Mỗi version là immutable; current root không phụ thuộc vào việc còn giữ root cũ. Khi không còn reference bên ngoài, JVM có thể giải phóng phần chỉ thuộc old versions mà không cần “undo” hay sửa node hiện hành.

### 13.4. Hai công thức để ước lượng

Với cây ban đầu `n` phần tử, mỗi update path-copy \(O(\log n)\):

~~~text
Only current root retained:
  live nodes ≈ O(n)
  allocation ≈ O(log n) mỗi update
  old replaced nodes có thể GC

All v historical roots retained:
  live distinct nodes có thể lên tới
  O(n + v log n)
  (trong mô hình update chỉ chạm một đường cân bằng)
~~~

Nếu mỗi version thay **hàng nghìn key** thay vì một key, số node mới/phiên bản tăng theo số đường bị tác động và phần giao nhau; không được áp dụng máy móc `v log n` cho mọi dạng bulk update.

## 14. Tại sao phiên bản cũ sống lâu ngoài dự tính?

Những “điểm giữ sống” phổ biến:

1. **Undo stack / timeline / event history** giữ root cũ không giới hạn.
2. **Cache** dùng version làm key hoặc lưu snapshot dưới value, không có eviction.
3. **Listener / callback closure** bắt biến `snapshot` và không được hủy đăng ký.
4. **Iterator hoặc lazy Stream** giữ reference tới collection/root cho tới khi không còn được sử dụng.
5. **Request dài, async task, future** giữ input snapshot trong khi chờ I/O.
6. **Test fixtures và debug tooling** giữ một collection versions lớn trên static field.
7. **Metrics/tag labels** vô tình giữ object hoặc chuỗi version cardinality cao.
8. **ThreadLocal** giữ snapshot qua nhiều request nếu không clear đúng vòng đời.

### 14.1. Ví dụ closure giữ cả root

~~~java
import java.util.function.Supplier;

static Supplier<Long> reader(Snapshot snapshot) {
    return () -> snapshot.revision();
}
~~~

Mặc dù lambda chỉ đọc `revision`, việc nó **capture cả object `snapshot`** có thể giữ root và toàn đồ thị của snapshot sống tùy cấu trúc object và tối ưu của JVM. Để giảm retained graph, capture **giá trị primitive** cần thiết:

~~~java
static Supplier<Long> leanReader(Snapshot snapshot) {
    long revision = snapshot.revision();
    return () -> revision;
}
~~~

Ví dụ minh họa về khả năng giữ reference; không suy đoán mọi JIT/implementation luôn có cùng hành vi cấp phát của lambda. Cốt lõi là **đồ thị reference mà API cho phép giữ**.

### 14.2. Iterator của một immutable snapshot có thể giữ tuổi thọ version

Một iterator cần truy cập dữ liệu của root đã được chọn. Nếu iterator còn reachable, root hoặc các node mà iterator giữ cũng có thể còn reachable. API lazy rất hữu ích cho FP, nhưng cần quản lý vòng đời, nhất là khi iterator gắn tới nhiều dữ liệu hoặc I/O.

### 14.3. `WeakReference` không thay retention policy

Một cache dùng weak references có thể để GC thu hồi object khi chỉ còn weak reference, nhưng:

- Thời điểm thu hồi không xác định.
- Value có thể biến mất giữa hai lần dùng.
- Không thay đổi tính đúng đắn của một transaction cần **giữ snapshot nhất quán** cho đến khi xử lý xong.

Với dữ liệu cần giữ `N` version gần nhất, một **chính sách retention rõ theo version/số lượng/tuổi** thường dễ kiểm soát hơn dựa hoàn toàn vào weak/soft references.

## 15. Publish snapshot bất biến trong hệ thống nhiều luồng

Chỉ tạo node `record` bất biến chưa đủ nếu **công bố reference sai cách**. Reader phải nhận một snapshot đã khởi tạo đầy đủ theo Java Memory Model.

Một giải pháp thực dụng:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<Version> current =
    new AtomicReference<>(initialVersion);

Version snapshot = current.get();
// snapshot được coi là một immutable root ổn định.
~~~

Nếu `Version`/node cấu trúc được xây dựng hoàn tất trước khi publish và không tiếp tục bị sửa, `AtomicReference` cho phép reader thấy **một reference nhất quán** tới root đã publish.

### 15.1. Multiple field mutable không tự là snapshot

~~~java
final class MutableState {
    volatile long revision;
    volatile long total;
}
~~~

Hai field `volatile` riêng không tự tạo **một cặp atomic** `(revision,total)`. Reader có thể thấy một trường từ một lần cập nhật và trường còn lại từ lần khác. Publish **một immutable record** giữ cả hai cùng root qua **một reference** giúp tránh trạng thái lai:

~~~java
record StateSnapshot(long revision, long total) {}

AtomicReference<StateSnapshot> state =
    new AtomicReference<>(new StateSnapshot(0, 0));
~~~

### 15.2. Compare-and-set (CAS) tránh lost updates ở reference root

Hai writer cùng đọc version 1:

~~~text
Thread A: base=v1 -> tính v2A
Thread B: base=v1 -> tính v2B
Thread A: CAS(v1,v2A) thành công
Thread B: CAS(v1,v2B) thất bại
Thread B: đọc lại v2A -> tính v3B -> CAS thành công
~~~

Nếu mỗi update là một **hàm thuần trên version đọc được**, retry có thể tính lại trên snapshot mới mà không rollback node cũ.

### 15.3. CAS không tự giải quyết xung đột nghiệp vụ

Một thao tác **`set(index, quantity)`** được retry có thể ghi một giá trị mới lên thay đổi của writer khác. Cấu trúc dữ liệu vẫn **thread-safe**, nhưng nếu yêu cầu “chỉ cập nhật khi version chưa đổi” thì cần API **expected revision** hoặc giao thức conflict riêng.

`CAS` chỉ đảm bảo thao tác thay root atomic theo reference; nó **không đảm bảo** mỗi quyết định nghiệp vụ của client dựa trên dữ liệu vẫn còn mới khi commit.

### 15.4. CAS retry có chi phí allocation

Mỗi attempt tạo một đường node mới \(O(\log n)\). Nếu CAS thất bại, đường node ấy không được publish và có thể trở thành garbage; thread phải xây lại trên root mới. Dưới contention cao, allocation và GC pressure có thể tăng mạnh dù trạng thái cuối cùng chỉ có một version mới cho mỗi commit.

Do đó “lock-free CAS luôn nhanh hơn lock” là một khẳng định sai. Nên đo **throughput, số retry, p99 latency và allocation rate** theo workload cụ thể.

## 16. Case study: hệ thống tồn kho với snapshot nhiều phiên bản

### 16.1. Bài toán và ranh giới

Một cửa hàng có `n` vị trí tồn kho, mỗi vị trí được đánh số từ `0` tới `n-1` và lưu **số lượng không âm**. Ví dụ mô hình này chưa lưu SKU; ánh xạ `SKU -> slot` được giả định là **ổn định trong phạm vi các version**.

API cần:

- `empty(n)`: tạo version 0, mọi slot có quantity 0.
- `at(version,index)`: đọc một slot ở **version cụ thể**.
- `set(version,index,quantity)`: trả version mới, **không sửa version cũ**.
- `rangeSum(version,from,to)`: tổng trên đoạn nửa mở `[from,to)`.
- `total(version)`: tổng mọi slot.
- `sharedNodes(old,new)`: **chẩn đoán** số node dùng chung bằng reference identity, không dùng làm domain API.
- `InventoryStore.snapshot()`: đọc version hiện tại an toàn giữa nhiều thread.
- `InventoryStore.update(...)`: cập nhật root bằng CAS, retry nếu thread khác commit trước.
- `InventoryStore.updateIfRevision(...)`: chỉ commit nếu revision hiện tại đúng như mong đợi.

Các mục tiêu thiết kế:

1. **Bất biến:** root và node là record với field final; không có API setter.
2. **Pure update:** `set(version,index,quantity)` trả Version mới, giữ Version input không đổi.
3. **Structural sharing:** chỉ node trên đường tới slot được đổi là mới.
4. **Tổng chính xác:** dùng `BigInteger` cho tổng, không overflow `long`.
5. **Cân bằng:** chia khoảng thành nửa trái/nửa phải nên chiều cao \(O(\log n)\).
6. **Snapshot-safe:** reader giữ một Version đã publish không bị writer sau đó sửa.
7. **Version lifetime tường minh:** `InventoryStore` chỉ giữ current; caller tự quyết định có giữ history hay không.

**Giới hạn chủ ý:** ví dụ chỉ triển khai `set` trên slot của tập cố định, không phải engine tồn kho production. Không có reservation, SKU mapping, transaction database, phân quyền, audit, idempotency hay khóa chặn xuất âm theo một giao dịch phức tạp.

### 16.2. Sơ đồ cây n = 8

~~~text
Range [0,8)                  sum toàn kho
             root
          /        \
      [0,4)        [4,8)
      /   \        /   \
   [0,2) [2,4)  [4,6) [6,8)
    / \    / \    / \    / \
    0  1   2  3   4  5   6  7

set slot 3:
  copy leaf 3
  copy [2,4)
  copy [0,4)
  copy root [0,8)
  những nhánh còn lại được chia sẻ.
~~~

Vì mỗi node lưu **tổng của khoảng con**, `total` chỉ cần đọc `root.sum`: \(O(1)\). `rangeSum` đi qua các nhánh giao với interval và có thể dùng luôn `sum` của subtree nằm hoàn toàn trong interval.

## 17. Mã Java 17 hoàn chỉnh: `PersistentInventoryDemo`

Đoạn dưới là **một tệp Java độc lập**. Nó chỉ sử dụng JDK 17; không cần thư viện persistent collection ngoài.

~~~java
import java.math.BigInteger;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

public final class PersistentInventoryDemo {

    // Cấu trúc nội bộ chỉ được tạo qua factory/update của class.
    // Node là một value object bất biến; null children biểu thị leaf.
    private record Node(BigInteger sum, Node left, Node right) {
        Node {
            Objects.requireNonNull(sum, "sum");
            if (sum.signum() < 0) {
                throw new IllegalArgumentException("Negative node sum");
            }
            if ((left == null) != (right == null)) {
                throw new IllegalArgumentException("Incomplete node");
            }
            if (left != null
                    && !sum.equals(left.sum().add(right.sum()))) {
                throw new IllegalArgumentException(
                    "Node does not reconcile"
                );
            }
        }
    }

    // Chỉ có một root reference cho toàn bộ snapshot.
    record Version(long revision, int size, Node root) {
        Version {
            if (revision < 0 || size <= 0 || root == null) {
                throw new IllegalArgumentException("Invalid Version");
            }
        }
    }

    // Xây cây cân bằng n lá với mọi quantity ban đầu bằng 0.
    private static Node build(int lo, int hi) {
        if (hi - lo == 1) {
            return new Node(BigInteger.ZERO, null, null);
        }
        int mid = lo + (hi - lo) / 2;
        Node left = build(lo, mid);
        Node right = build(mid, hi);
        return new Node(left.sum().add(right.sum()), left, right);
    }

    static Version empty(int size) {
        if (size <= 0 || size > 1_000_000) {
            throw new IllegalArgumentException(
                "Size outside demo limit"
            );
        }
        return new Version(0L, size, build(0, size));
    }

    private static void requireIndex(Version version, int index) {
        Objects.requireNonNull(version, "version");
        if (index < 0 || index >= version.size()) {
            throw new IndexOutOfBoundsException(index);
        }
    }

    // Đọc một leaf theo path từ root.
    private static BigInteger at(
            Node node, int lo, int hi, int index) {
        if (hi - lo == 1) {
            return node.sum();
        }
        int mid = lo + (hi - lo) / 2;
        return index < mid
            ? at(node.left(), lo, mid, index)
            : at(node.right(), mid, hi, index);
    }

    static BigInteger at(Version version, int index) {
        requireIndex(version, index);
        return at(version.root(), 0, version.size(), index);
    }

    // Path copying: chỉ thay một đường từ root đến leaf.
    private static Node setNode(
            Node node, int lo, int hi,
            int index, BigInteger newQuantity) {
        if (hi - lo == 1) {
            return node.sum().equals(newQuantity)
                ? node
                : new Node(newQuantity, null, null);
        }

        int mid = lo + (hi - lo) / 2;
        Node left = node.left();
        Node right = node.right();

        if (index < mid) {
            left = setNode(
                left, lo, mid, index, newQuantity
            );
        } else {
            right = setNode(
                right, mid, hi, index, newQuantity
            );
        }

        // Không thay đổi dữ liệu -> giữ nguyên cả subtree/root.
        if (left == node.left() && right == node.right()) {
            return node;
        }
        return new Node(left.sum().add(right.sum()), left, right);
    }

    // Pure update: không có global state, không sửa version cũ.
    static Version set(
            Version version, int index, BigInteger newQuantity) {
        requireIndex(version, index);
        Objects.requireNonNull(newQuantity, "newQuantity");
        if (newQuantity.signum() < 0) {
            throw new IllegalArgumentException("Negative quantity");
        }

        Node next = setNode(
            version.root(), 0, version.size(),
            index, newQuantity
        );

        // No-op: version identity và revision không đổi.
        if (next == version.root()) {
            return version;
        }

        return new Version(
            Math.addExact(version.revision(), 1L),
            version.size(),
            next
        );
    }

    static BigInteger total(Version version) {
        Objects.requireNonNull(version, "version");
        return version.root().sum();
    }

    private static BigInteger rangeSum(
            Node node,
            int lo, int hi,
            int from, int to) {
        if (to <= lo || hi <= from) {
            return BigInteger.ZERO;
        }
        if (from <= lo && hi <= to) {
            return node.sum();
        }
        int mid = lo + (hi - lo) / 2;
        return rangeSum(node.left(), lo, mid, from, to)
            .add(rangeSum(node.right(), mid, hi, from, to));
    }

    static BigInteger rangeSum(
            Version version, int from, int to) {
        Objects.requireNonNull(version, "version");
        if (from < 0 || from > to || to > version.size()) {
            throw new IndexOutOfBoundsException(
                "Invalid half-open range"
            );
        }
        return rangeSum(version.root(), 0, version.size(), from, to);
    }

    private static int countNodes(Node node) {
        if (node.left() == null) {
            return 1;
        }
        return 1 + countNodes(node.left())
            + countNodes(node.right());
    }

    static int countNodes(Version version) {
        Objects.requireNonNull(version, "version");
        return countNodes(version.root());
    }

    // Chỉ dùng identity để đo structural sharing,
    // không dùng để quyết định giá trị nghiệp vụ.
    private static int sharedNodes(Node a, Node b) {
        if (a == b) {
            return countNodes(a);
        }
        if (a.left() == null) {
            return 0;
        }
        return sharedNodes(a.left(), b.left())
            + sharedNodes(a.right(), b.right());
    }

    static int sharedNodes(Version a, Version b) {
        Objects.requireNonNull(a, "a");
        Objects.requireNonNull(b, "b");
        if (a.size() != b.size()) {
            throw new IllegalArgumentException(
                "Cannot compare different sizes"
            );
        }
        return sharedNodes(a.root(), b.root());
    }

    // Imperative shell: giữ reference tới root hiện hành.
    static final class InventoryStore {
        private final AtomicReference<Version> current;

        InventoryStore(int size) {
            current = new AtomicReference<>(empty(size));
        }

        Version snapshot() {
            return current.get();
        }

        // Retry dựa trên CURRENT snapshot, tránh lost update.
        Version update(int index, BigInteger newQuantity) {
            for (;;) {
                Version observed = current.get();
                Version proposed = set(
                    observed, index, newQuantity
                );
                if (proposed == observed) {
                    return observed;
                }
                if (current.compareAndSet(observed, proposed)) {
                    return proposed;
                }
                // Writer khác đã commit -> đọc lại và tính lại.
            }
        }

        // Optimistic protocol: caller phải biết đúng revision.
        // Nếu conflict, không tự ghi đè một quyết định từ snapshot cũ.
        Optional<Version> updateIfRevision(
                long expectedRevision,
                int index,
                BigInteger newQuantity) {
            Version observed = current.get();
            if (observed.revision() != expectedRevision) {
                return Optional.empty();
            }
            Version proposed = set(
                observed, index, newQuantity
            );
            return current.compareAndSet(observed, proposed)
                ? Optional.of(proposed)
                : Optional.empty();
        }
    }

    public static void main(String[] args) {
        Version v0 = empty(8);
        Version v1 = set(v0, 3, BigInteger.valueOf(7));
        Version v2 = set(v1, 5, BigInteger.valueOf(4));

        System.out.println(total(v0)); // 0
        System.out.println(total(v1)); // 7
        System.out.println(total(v2)); // 11

        System.out.println(at(v0, 3)); // 0
        System.out.println(at(v1, 3)); // 7
        System.out.println(at(v2, 5)); // 4
        System.out.println(rangeSum(v2, 3, 6)); // 11

        System.out.println(countNodes(v0)); // 15
        System.out.println(countNodes(v1)); // 15
        System.out.println(sharedNodes(v0, v1)); // 11
        System.out.println(sharedNodes(v1, v2)); // 11

        // Reader giữ một immutable snapshot trong lúc writer update.
        InventoryStore store = new InventoryStore(8);
        Version oldSnapshot = store.snapshot();
        Version committed = store.update(
            2, BigInteger.valueOf(9)
        );
        System.out.println(at(oldSnapshot, 2)); // 0
        System.out.println(at(committed, 2));   // 9

        System.out.println(
            store.updateIfRevision(
                oldSnapshot.revision(),
                4, BigInteger.ONE
            ).isPresent()
        ); // false: revision 0 đã cũ.
    }
}
~~~

### 17.1. Các giả thiết làm code trên đúng

- `BigInteger` là bất biến; không có setter cho `Node`/`Version`.
- `Node` là kiểu `private`; bên ngoài không thể thay thế root con hoặc tạo node sai qua API nghiệp vụ.
- Mỗi node internal giữ đúng `left.sum + right.sum`, leaf không có children.
- `size` cố định theo version, và `build` tạo một cây chia phạm vi từ 0 tới `size`.
- `setNode` **không sửa node input**; nó chỉ tạo node mới cho đường thay đổi.
- `set` với quantity không đổi trả lại version cũ, nên không làm tăng revision hay cấp phát node trên đường về root sau bước kiểm giá trị.
- Khi có thay đổi, revision tăng bằng `Math.addExact`: **không âm thầm quay vòng `long`**. Nếu đã tới `Long.MAX_VALUE`, API cần một chiến lược vòng đời/version khác, ví dụ epoch mới; ví dụ này không tự giải quyết giới hạn ấy.
- `rangeSum` không dùng một accumulator mutable global; kết quả được tính từ những node trong đúng `Version` được truyền vào.

### 17.2. Vì sao `countNodes` và `sharedNodes` không thuộc hot path?

Hai hàm này duyệt nhiều node để **quan sát cấu trúc**, có chi phí gần \(O(n)\) ở trường hợp phải đếm cả cây. Chúng dành cho demo/test, không được gọi sau mỗi đơn hàng hoặc mỗi lần cập nhật trong production.

**Chi phí chính của `set` vẫn \(O(\log n)\)** vì nó chỉ đi xuống và tạo mới đường chứa leaf cần sửa. Nếu lồng `countNodes` vào `set`, ta sẽ tự phá lợi ích hiệu năng muốn chứng minh.

### 17.3. Một bất biến phụ: phép gán lặp lại cùng giá trị

~~~java
Version v1 = set(v0, 3, BigInteger.valueOf(7));
Version same = set(v1, 3, BigInteger.valueOf(7));

System.out.println(same == v1); // true trong implementation này
~~~

Đây là **một tối ưu implementation** được test bằng identity, không phải lời hứa chung của mọi persistent collection. Hợp đồng nghiệp vụ quan trọng hơn: `same` và `v1` có **cùng giá trị tồn kho**, không tăng revision với thao tác không thay đổi ở ví dụ.

## 18. Diễn giải trace từng version và số node

Với `n=8`, cây có **15 node**:

~~~text
                         [0..8) sum=0
                       /             \
                 [0..4)=0          [4..8)=0
                 /     \          /       \
              [0..2) [2..4)     [4..6)   [6..8)
              /   \   /   \     /   \    /    \
             0    1  2    3   4     5   6     7
~~~

### 18.1. `v0 -> v1`: thay slot 3

~~~text
set(v0, 3, 7)

Tạo mới:
  leaf [3,4) với sum=7
  parent [2,4) với sum=7
  parent [0,4) với sum=7
  root [0,8) với sum=7

Chia sẻ:
  11 node không nằm trên đường thay đổi.

v0 vẫn giữ sum=0 cho mọi slot.
v1 đọc slot 3 = 7.
~~~

Số node phân biệt reachable từ hai root:

\[
15 + 4 = 19.
\]

Nếu giữ **chỉ root v1**, cây reachable từ root v1 vẫn gồm 15 node. Bốn node cũ bị thay thế trên path v0 **không còn reachable qua v1**; nếu không có root/reference khác, chúng trở thành GC-eligible.

### 18.2. `v1 -> v2`: thay slot 5

~~~text
set(v1, 5, 4)

Tạo mới:
  leaf [5,6) với sum=4
  parent [4,6) với sum=4
  parent [4,8) với sum=4
  root [0,8) với sum=11

Chia sẻ với v1:
  11 node.

v1 đọc slot 5 = 0.
v2 đọc slot 3 = 7, slot 5 = 4.
~~~

`v0`, `v1`, `v2` cùng tồn tại và đều đúng. Không có thao tác “restore dữ liệu trước update”; đơn giản là **giữ reference tới root tương ứng**.

### 18.3. Tập node của nhiều version và đếm không trùng

Đếm từng cây độc lập:

~~~text
v0: 15 nodes reachable
v1: 15 nodes reachable
v2: 15 nodes reachable
~~~

**Không được cộng 15+15+15 thành bộ nhớ node thực** khi nhiều node được chia sẻ. Trong trường hợp demo, mỗi update tạo 4 node mới và giữ các node cũ nên nếu giữ cả v0, v1, v2:

~~~text
Distinct nodes = 15 + 4 + 4 = 23.
~~~

Con số đó chưa gồm ba `Version` objects, các `BigInteger` cho sum, `AtomicReference`, header/alignment và các structures khác.

## 19. Độ phức tạp và giới hạn của ví dụ

| Phép toán | Thời gian | Tăng cấp phát/lưu trữ |
| --- | --- | --- |
| `empty(n)` | \(O(n)\) | \(O(n)\) node ban đầu |
| `at(version,index)` | \(O(\log n)\) | Không tạo node |
| `set(version,index,value)` | \(O(\log n)\) | \(O(\log n)\) node nếu giá trị thay đổi |
| `total(version)` | \(O(1)\) | Không tạo node |
| `rangeSum(version,a,b)` | \(O(\log n)\) với khoảng liên tục | Không tạo node; tạo `BigInteger` khi cộng |
| `countNodes(version)` | \(O(n)\) | Stack đệ quy \(O(\log n)\) |
| `sharedNodes(a,b)` | Tới \(O(n)\) | Stack \(O(\log n)\) |
| `InventoryStore.update` | \(O(\log n)\) **mỗi attempt** | Có thể nhiều attempt dưới contention |

Các độ phức tạp coi phép cộng/hash trên số nguyên có độ rộng cố định là chi phí hằng số. Với `BigInteger` rất lớn, **chi phí arithmetic phụ thuộc số chữ số/bit**, nên Big-O tính cả phép toán số lớn phải xét thêm kích thước operand.

### 19.1. Vì sao không dùng mảng cố định trực tiếp?

Mảng giúp `get` \(O(1)\) thay vì \(O(\log n)\); `set` tại chỗ \(O(1)\) nhưng mất version cũ. `clone` mảng cho version mới mất \(O(n)\). Persistent segment tree đổi **tốc độ random access lấy index** để đổi lấy **update copy ít hơn**, đồng thời hỗ trợ sum trên range qua metadata đã tính sẵn.

### 19.2. Chia sẻ cấu trúc không đồng nghĩa mọi write không tranh chấp

`set(v1,...)` trên một root bất biến có thể được tính đồng thời bởi nhiều thread **mà không sửa chung node**. Nhưng việc **commit một root hiện hành** trong `InventoryStore` cần CAS để tránh thay root không đồng bộ. Có thể tách:

~~~text
Pure calculation:
    set(baseVersion, index, value) -> nextVersion

Stateful publication:
    CAS(currentReference, baseVersion, nextVersion)
~~~

Đây là ranh giới **functional core / imperative shell** tự nhiên: tính giá trị mới là thuần, quyết định phiên bản nào trở thành hiện hành là effect.

### 19.3. Không có lưu trữ ổ đĩa

Sau khi process Java kết thúc, mọi node in-memory biến mất. Muốn lưu phiên bản bền vững qua restart, phải serialize snapshot hoặc thay đổi vào storage và có recovery/transaction/version protocol riêng. *Persistent data structure* không thay persistence layer.

### 19.4. `set` khác `addDelta` về semantics khi CAS retry

`set(index,7)` là **gán một giá trị tuyệt đối**; khi CAS fail rồi retry, kết quả cuối có thể ghi đè một gán khác tới cùng slot theo thứ tự commit.

`addDelta(index,+2)` là **biến đổi phụ thuộc giá trị hiện hành**; khi retry, phải lấy quantity mới nhất rồi cộng, không dùng kết quả tính từ stale version. Đồng thời phải kiểm số lượng không âm khi trừ.

Nếu client yêu cầu “chỉ gán 7 khi phiên bản còn là v3”, dùng `updateIfRevision(3,...)`, không dùng `update(...)` tự retry. **Cấu trúc bất biến bảo vệ snapshot; giao thức update bảo vệ ý nghĩa nghiệp vụ.**

## 20. JUnit Jupiter: kiểm invariant, chia sẻ và concurrent update

Lớp test dùng **JUnit Jupiter 5**, đặt cùng package với `PersistentInventoryDemo`. Đây là **mã kiểm thử minh họa** cho vòng QA tiếp theo; theo phạm vi STEP 4, bài chỉ được ghi Markdown và kiểm tra readback, **chưa chạy biên dịch/JUnit**.

### 20.1. Các thuộc tính muốn chứng minh

- Version cũ không đổi sau mọi thao tác `set` trên version khác.
- Một lần thay một leaf trong cây 8 slot tạo 4 node mới và giữ 11 node shared.
- Một lần set bằng giá trị cũ **không đổi root hoặc revision** trong implementation cụ thể.
- `total(v)` bằng tổng độc lập của `at(v,i)` trên mọi slot.
- `rangeSum(v,a,b)` bằng tổng các giá trị ở đúng đoạn `[a,b)`.
- `set` từ cùng base tạo **hai nhánh version** độc lập.
- Input âm, index sai và size sai bị từ chối.
- Nhiều writer cập nhật những slot khác nhau không làm mất update khi CAS retry.
- `updateIfRevision` từ chối stale write.
- Có thể lưu snapshot cũ và đọc đúng nó sau khi current đã đổi.

### 20.2. Bộ kiểm thử JUnit

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import org.junit.jupiter.api.Test;

class PersistentInventoryDemoTest {

    private static BigInteger n(long value) {
        return BigInteger.valueOf(value);
    }

    @Test
    void oldVersionsStayUnchanged() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var v2 = PersistentInventoryDemo.set(v1, 5, n(4));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(v0));
        assertEquals(n(7),
            PersistentInventoryDemo.total(v1));
        assertEquals(n(11),
            PersistentInventoryDemo.total(v2));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v0, 3));
        assertEquals(n(7),
            PersistentInventoryDemo.at(v1, 3));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v1, 5));
        assertEquals(n(4),
            PersistentInventoryDemo.at(v2, 5));
    }

    @Test
    void oneUpdateCopiesFourNodesInEightSlotTree() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));

        assertEquals(15, PersistentInventoryDemo.countNodes(v0));
        assertEquals(15, PersistentInventoryDemo.countNodes(v1));
        assertEquals(11,
            PersistentInventoryDemo.sharedNodes(v0, v1));
    }

    @Test
    void twoUpdatesShareUnchangedSubtrees() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var v2 = PersistentInventoryDemo.set(v1, 5, n(4));

        assertEquals(11,
            PersistentInventoryDemo.sharedNodes(v1, v2));
        assertEquals(n(11),
            PersistentInventoryDemo.rangeSum(v2, 3, 6));
    }

    @Test
    void identicalUpdateIsNoOp() {
        var v0 = PersistentInventoryDemo.empty(8);
        var v1 = PersistentInventoryDemo.set(v0, 3, n(7));
        var same = PersistentInventoryDemo.set(v1, 3, n(7));

        assertSame(v1, same);
        assertEquals(1, same.revision());
        assertEquals(15,
            PersistentInventoryDemo.sharedNodes(v1, same));
    }

    @Test
    void branchingFromOneBaseKeepsBothOutcomes() {
        var base = PersistentInventoryDemo.empty(8);
        var a = PersistentInventoryDemo.set(base, 0, n(10));
        var b = PersistentInventoryDemo.set(base, 7, n(20));

        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(base));
        assertEquals(n(10),
            PersistentInventoryDemo.total(a));
        assertEquals(n(20),
            PersistentInventoryDemo.total(b));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(a, 7));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(b, 0));
    }

    @Test
    void queryOverHalfOpenRangeIsExact() {
        var v = PersistentInventoryDemo.empty(5);
        v = PersistentInventoryDemo.set(v, 0, n(2));
        v = PersistentInventoryDemo.set(v, 2, n(7));
        v = PersistentInventoryDemo.set(v, 4, n(11));

        assertEquals(n(20),
            PersistentInventoryDemo.rangeSum(v, 0, 5));
        assertEquals(n(7),
            PersistentInventoryDemo.rangeSum(v, 1, 3));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.rangeSum(v, 3, 4));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.rangeSum(v, 2, 2));
    }

    @Test
    void singleSlotTreeWorks() {
        var v0 = PersistentInventoryDemo.empty(1);
        var v1 = PersistentInventoryDemo.set(v0, 0, n(42));

        assertEquals(1,
            PersistentInventoryDemo.countNodes(v0));
        assertEquals(0,
            PersistentInventoryDemo.sharedNodes(v0, v1));
        assertEquals(n(42),
            PersistentInventoryDemo.total(v1));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.total(v0));
    }

    @Test
    void invalidSizeIndexAndQuantityAreRejected() {
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.empty(0));
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.empty(1_000_001));

        var v = PersistentInventoryDemo.empty(8);
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.at(v, -1));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.at(v, 8));
        assertThrows(IllegalArgumentException.class,
            () -> PersistentInventoryDemo.set(v, 0, n(-1)));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.rangeSum(v, 5, 4));
        assertThrows(IndexOutOfBoundsException.class,
            () -> PersistentInventoryDemo.rangeSum(v, 0, 9));
    }

    @Test
    void quantityLargerThanLongIsExact() {
        var v0 = PersistentInventoryDemo.empty(3);
        BigInteger huge = BigInteger.TEN.pow(50);
        var v1 = PersistentInventoryDemo.set(v0, 1, huge);
        var v2 = PersistentInventoryDemo.set(v1, 2, huge);

        assertEquals(huge.multiply(n(2)),
            PersistentInventoryDemo.total(v2));
        assertEquals(huge,
            PersistentInventoryDemo.at(v1, 1));
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(v1, 2));
    }

    @Test
    void totalEqualsSumOfAllSlots() {
        var v = PersistentInventoryDemo.empty(16);
        for (int i = 0; i < 16; i++) {
            v = PersistentInventoryDemo.set(v, i, n(i * 3L));
        }

        BigInteger independent = BigInteger.ZERO;
        for (int i = 0; i < 16; i++) {
            independent = independent.add(
                PersistentInventoryDemo.at(v, i)
            );
        }

        assertEquals(independent,
            PersistentInventoryDemo.total(v));
        assertEquals(independent,
            PersistentInventoryDemo.rangeSum(v, 0, 16));
    }

    @Test
    void storePublishesNewVersionWithoutChangingSnapshot() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var old = store.snapshot();
        var committed = store.update(2, n(9));

        assertEquals(0, old.revision());
        assertEquals(1, committed.revision());
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(old, 2));
        assertEquals(n(9),
            PersistentInventoryDemo.at(committed, 2));
        assertEquals(n(9),
            PersistentInventoryDemo.at(store.snapshot(), 2));
    }

    @Test
    void staleExpectedRevisionIsRejected() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var old = store.snapshot();
        store.update(2, n(9));

        Optional<PersistentInventoryDemo.Version> rejected =
            store.updateIfRevision(
                old.revision(), 3, n(5)
            );

        assertTrue(rejected.isEmpty());
        assertEquals(1, store.snapshot().revision());
        assertEquals(BigInteger.ZERO,
            PersistentInventoryDemo.at(store.snapshot(), 3));
    }

    @Test
    void correctExpectedRevisionCanCommit() {
        var store =
            new PersistentInventoryDemo.InventoryStore(8);
        var expected = store.snapshot();
        var committed = store.updateIfRevision(
            expected.revision(), 6, n(12)
        );

        assertTrue(committed.isPresent());
        assertEquals(1, committed.orElseThrow().revision());
        assertEquals(n(12),
            PersistentInventoryDemo.at(store.snapshot(), 6));
    }

    @Test
    void concurrentDistinctSlotUpdatesDoNotGetLost()
            throws Exception {
        final int workers = 8;
        var store =
            new PersistentInventoryDemo.InventoryStore(workers);
        var initial = store.snapshot();
        var ready = new CountDownLatch(workers);
        var start = new CountDownLatch(1);
        ExecutorService pool =
            Executors.newFixedThreadPool(workers);

        try {
            List<Future<?>> jobs = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                final int index = i;
                jobs.add(pool.submit(() -> {
                    ready.countDown();
                    try {
                        start.await();
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new RuntimeException(e);
                    }
                    store.update(index, n(index + 1));
                }));
            }

            assertTrue(ready.await(30, TimeUnit.SECONDS));
            start.countDown();
            for (var job : jobs) {
                job.get(30, TimeUnit.SECONDS);
            }

            var latest = store.snapshot();
            assertEquals(8, latest.revision());
            assertEquals(n(36),
                PersistentInventoryDemo.total(latest));
            for (int i = 0; i < workers; i++) {
                assertEquals(n(i + 1),
                    PersistentInventoryDemo.at(latest, i));
            }
            // Reader giữ version 0 vẫn thấy toàn bộ 0.
            assertEquals(BigInteger.ZERO,
                PersistentInventoryDemo.total(initial));
        } finally {
            start.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

### 20.3. Vì sao test đa luồng cần latch?

Nếu tạo tám thread rồi thực hiện update tuần tự, một test có thể pass mà chưa thực sự kích hoạt **CAS contention**. Dùng `ready` để cả tám tác vụ tới vị trí chờ, sau đó `start` cho phép chúng bắt đầu gần nhau.

Nhưng **một test concurrency thành công không chứng minh mọi lịch chạy**. Các bảo đảm quan trọng đến từ thiết kế node bất biến, `AtomicReference.compareAndSet` và reasoning về retry. Stress tests và model checking có thể hỗ trợ phát hiện các race khác, nhưng không thay hợp đồng API.

### 20.4. Không thử bắt GC bằng assertion cứng

Một test như:

~~~java
// Không nên dùng như bằng chứng correctness ổn định:
// history.clear();
// System.gc();
// assertNull(weakReference.get());
~~~

không đáng tin vì `System.gc()` không bắt buộc collector thu hồi ngay hay chạy theo thời gian xác định. Thay vào đó, **chứng minh reachability bằng cấu trúc reference**, dùng profiler/heap dump cho retained memory, rồi benchmark allocation theo chính sách retention.

## 21. Property-based và metamorphic tests

Một vài fixture 8 slot chưa chứng minh đúng với `n=1`, `n=3`, `n=31`, `n=1023` hoặc những chuỗi update lặp lại. Property-based testing sinh **nhiều dãy thao tác** và so kết quả của persistent structure với **mô hình chuẩn độc lập**.

### 21.1. Reference model đơn giản

Trong test, dùng một `BigInteger[] expected` mutable làm oracle:

~~~text
for each operation set(index,quantity):
  expected[index] = quantity
  version = set(version,index,quantity)

for each i:
  assert at(version,i) == expected[i]

assert total(version) == sum(expected)
assert rangeSum(version,a,b) == sum(expected[a:b])
~~~

Đây là ví dụ tốt về **local mutable state trong test**: ta kiểm implementation persistent bằng một thuật toán dễ hiểu, **không phải gọi lại chính `set` để sinh expected**.

### 21.2. Kiểm cả old versions

~~~text
history.add(version)
expectedHistory.add(copy(expected))

for random previous revision r:
  assert at(history[r],i) == expectedHistory[r][i]
~~~

Nếu implementation vô tình sửa một node shared, **những snapshot cũ** có thể đổi; test này sẽ phát hiện. Một test chỉ so latest version không đủ để chứng minh persistence.

### 21.3. Phản ví dụ nhỏ quan trọng

Các property nên bao gồm:

- Set cùng giá trị hai lần: không đổi giá trị và không tăng revision trong implementation demo.
- Set slot 0 và slot cuối: bắt lỗi chia khoảng.
- Set thành 0 sau khi từng có số dương: old version không đổi.
- Đọc range rỗng `[k,k)` trả 0.
- Đọc toàn bộ `[0,n)` bằng total.
- Set trên version cũ tạo **nhánh mới**, không phá nhánh khác.
- Giá trị `BigInteger` vượt `long`: tổng vẫn chính xác.
- Chiều cao cây gần \(\log_2 n\) và số node tăng theo path.

### 21.4. Shrinking dãy thao tác

Nếu một chuỗi dài tạo ra lỗi, có thể rút về:

~~~text
n = 3
v0 = empty(3)
v1 = set(v0, 2, 7)
v2 = set(v1, 0, 4)
assert at(v0,2) == 0
~~~

Một phản ví dụ nhỏ với **hai cập nhật và một đọc old version** thường làm lộ bug node mutation rõ hơn log hàng triệu thao tác. Khi sinh dữ liệu, generator cần giữ `index` luôn nằm trong `[0,n)` và quantity không âm cho nhánh hợp lệ; lỗi input ngoài miền phải có test riêng.

### 21.5. Luật cập nhật theo giá trị

Nếu chỉ xét **giá trị tại các slot**:

~~~text
at(set(v,i,x), i) = x
at(set(v,i,x), j) = at(v,j) khi j != i
total(set(v,i,x))
  = total(v) - at(v,i) + x
~~~

Đây là các phương trình mạnh để kiểm path copying. Tuy nhiên, `Version` có field `revision`, nên:

~~~text
set(set(v,i,x), i,y)
~~~

và

~~~text
set(v,i,y)
~~~

**có thể có giá trị slot giống nhau nhưng revision khác**. Không được viết một property sai rằng **toàn bộ record `Version.equals` luôn bằng nhau** nếu lịch sử commit là một phần của metadata.

## 22. Đo hiệu năng: phân biệt copy cost, allocation và retained heap

Để kết luận persistent structure có lợi hơn full copy, cần đo **những yếu tố phù hợp với workload**, không chỉ nhìn thời gian của một lệnh đơn lẻ.

### 22.1. Bộ chỉ số cần thu thập

| Chỉ số | Mục đích |
| --- | --- |
| `get` latency | Cây có thêm pointer chasing bao nhiêu so với array? |
| `set` latency khi ít writer | Path copying tiết kiệm bao nhiêu copy? |
| `set` latency dưới contention | CAS retry tạo thêm bao nhiêu node? |
| Allocation bytes/update | Heap churn khi cập nhật |
| Retained bytes/version | Giữ history tăng heap thế nào? |
| Number of reachable nodes | Kiểm structural sharing theo mô hình |
| GC pause/throughput | Nhiều object nhỏ ảnh hưởng collector? |
| Range query latency | Metadata sum ở node có đáng chi phí cập nhật? |
| Snapshot lifetime p50/p95/p99 | Có request hoặc iterator giữ version quá lâu? |
| Cold vs hot cache locality | Dữ liệu nằm liền vùng nhớ hay phân tán? |

### 22.2. Đếm node không thay profiling byte

`countNodes(v)` và `sharedNodes(a,b)` trong ví dụ **không đo số byte**:

- Object header/alignment khác nhau theo JVM.
- Reference có thể dùng compressed oops hoặc độ rộng khác.
- `BigInteger` có thể lưu thêm mảng magnitude và metadata.
- Các object được tối ưu hóa/loại allocation trong điều kiện JIT phù hợp.
- GC giữ vùng heap dự trữ ngay cả sau khi object đã unreachable.

Khi cần phân tích heap thực tế, có thể sử dụng **Java Flight Recorder (JFR)**, Java Mission Control, async-profiler cho allocation (nếu môi trường hỗ trợ), hoặc heap dump và dominator tree. Các công cụ chỉ phản ánh một môi trường chạy cụ thể, không thay chứng minh cấu trúc thuật toán.

### 22.3. Microbenchmark phải có vòng đời phù hợp

Nếu benchmark làm một lần:

~~~java
long start = System.nanoTime();
var next = PersistentInventoryDemo.set(
    current, 3, BigInteger.ONE
);
long elapsed = System.nanoTime() - start;
~~~

thì kết quả bị ảnh hưởng bởi JIT warmup, CPU scaling, GC, allocation state và lựa chọn đo. Không đủ bằng chứng để so sánh thiết kế.

Với Java, **JMH** là lựa chọn phù hợp cho microbenchmark có warmup, fork, state và đo allocation. Một kịch bản so sánh nên:

~~~text
Benchmark A:
  full-copy List với n phần tử
  thay một index bất kỳ, giữ bản cũ

Benchmark B:
  persistent segment tree với n slot
  set cùng index và giá trị tương đương

Biến độc lập:
  n = 32, 1.024, 65.536, ...
  update index = đầu, giữa, cuối, phân bố ngẫu nhiên
  số version giữ = 1, 10, 1.000
  concurrency = 1, 4, 16 writers

Quan sát:
  ns/op; bytes/op; p95/p99; GC; retained heap
~~~

**Cần so cùng semantics.** Nếu benchmark A có full-copy array nhưng benchmark B phải tính sum/range còn A không, hoặc một bên có validation và bên kia không, kết quả sẽ gây hiểu nhầm. Nên tách **chi phí update**, **chi phí query** và **chi phí tính năng bổ sung**.

### 22.4. Đừng để compiler loại bỏ kết quả

Benchmark phải bảo đảm giá trị được sử dụng theo cách JMH hỗ trợ, ví dụ qua *Blackhole* hoặc state có liên quan. Nếu compiler có thể chứng minh output không cần dùng, phép tính có thể bị loại bỏ khiến số đo nhìn rất nhanh nhưng không phản ánh workload.

### 22.5. Theo dõi độ dài phiên bản

Với application có history, cần đo:

~~~text
current revision
number of retained versions
oldest retained revision
age of oldest snapshot held by active reader
number of inflight snapshot consumers
estimated shared/unique nodes
cache size and eviction rate
GC retained heap
~~~

Không nên ghi lại **toàn bộ root object** làm metric/tag chỉ để quan sát; chính instrumentation có thể giữ object graph hoặc làm cardinality metrics tăng quá mức.

## 23. Chính sách retention: giữ bao nhiêu phiên bản là đủ?

Một persistent data structure **hỗ trợ giữ phiên bản**, nhưng không tự quyết định nên giữ chúng bao lâu. Đó là **chính sách ứng dụng**.

### 23.1. Các lựa chọn phổ biến

| Chính sách | Khi phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| **Chỉ latest** | Dữ liệu đọc nhiều, không cần undo | Reader đang giữ old snapshot vẫn hợp lệ |
| **Giữ N versions gần nhất** | Undo/rollback giới hạn | Old version có thể bị client giữ lâu hơn |
| **Giữ theo TTL** | Audit ngắn hạn, cache snapshot | TTL không chứng minh transaction an toàn |
| **Giữ các checkpoints** | Recompute/replay lịch sử | Cần log/delta để xây lại giữa checkpoints |
| **Giữ theo quota bộ nhớ/weight** | Cấu trúc/version có kích thước khác nhau | Weight cần đo hoặc ước lượng thực tế |
| **Pin theo active readers** | Snapshot cần sống tới khi request kết thúc | Phải có lease/release hoặc lifecycle rõ |
| **Persistent storage với policy riêng** | Lịch sử audit pháp lý | Không được phụ thuộc vào GC của heap |

### 23.2. Ví dụ giữ tối đa 20 roots trong một history

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

final class BoundedHistory<V> {
    private final int limit;
    private final Deque<V> versions = new ArrayDeque<>();

    BoundedHistory(int limit) {
        if (limit <= 0) {
            throw new IllegalArgumentException("limit <= 0");
        }
        this.limit = limit;
    }

    synchronized void remember(V version) {
        java.util.Objects.requireNonNull(version, "version");
        versions.addLast(version);
        while (versions.size() > limit) {
            versions.removeFirst();
        }
    }

    synchronized java.util.List<V> snapshotHistory() {
        return java.util.List.copyOf(versions);
    }
}
~~~

`BoundedHistory` là một **wrapper mutable có ranh giới rõ**. Nó quản lý reference tới các root bất biến, không mutate dữ liệu bên trong từng root. `snapshotHistory()` trả một list không cho caller thay đổi cấu trúc.

### 23.3. Giới hạn N không phải giới hạn heap tuyệt đối

Giữ 20 roots có thể vẫn giữ rất nhiều node nếu mỗi root mang một bộ dữ liệu lớn. Và nếu caller đã nhận một root từ history, xóa root khỏi `Deque` **không làm root cũ biến mất**: caller còn giữ reference, nên các node reachable vẫn sống.

Do đó muốn giới hạn heap cần xét:

- Kích thước thực của root graph.
- Số lượng readers đang pin snapshot.
- Cache/listener/iterator giữ reference khác.
- Tốc độ cập nhật và số node cấp phát mỗi update.
- Chi phí của policy retention và quyền chủ động hủy references.

### 23.4. TTL không tự bảo đảm freshness

Giữ snapshot cũ trong 10 phút và cho request đọc nó là một quyết định consistency/freshness. Nếu dữ liệu tài chính phải phản ánh commit mới **ngay lập tức**, TTL không thay version protocol.

Nếu reader cần “as of revision R”, old snapshot vẫn hợp lệ dù hiện tại đã là `R+10`. Nếu reader cần “latest”, phải lấy `current.get()` tại thời điểm được quy định.

### 23.5. Long-running readers

Một reader có thể:

~~~text
T0: snapshot = store.snapshot()  // giữ revision 10
T1: writer cập nhật 100 lần      // current tới 110
T2: reader vẫn tính trên revision 10
T3: reader hoàn thành, reference hết sống
~~~

Đó là cơ chế gần **snapshot isolation** ở tầng dữ liệu immutable đơn giản, nhưng một transaction database còn có quy tắc commit, conflict, visibility và tập dữ liệu rộng hơn. Ứng dụng cần xác định:

- Deadline/timeout cho reader.
- Có được xử lý dữ liệu cũ tới khi kết thúc không?
- Có cần hủy/retry nếu quá stale?
- Khi nào release `Future`, iterator, context hoặc listener đang giữ snapshot?

## 24. Snapshot nhiều phiên bản, MVCC, event sourcing và database persistence

Các khái niệm liên quan nhưng **không đồng nghĩa**.

### 24.1. Persistent data structure

Một root mới là **một giá trị khác**, được xây bằng cách chia sẻ immutable nodes với root cũ. Chỉ các root còn reachable mới được giữ lại trong heap.

### 24.2. MVCC (Multi-Version Concurrency Control)

Một database có thể giữ nhiều phiên bản record để các transaction đọc **snapshot theo thời điểm logic**. Ngoài immutable values, MVCC còn cần:

- Visibility/transaction rules.
- Conflict detection và commit semantics.
- Vacuum/garbage collection hoặc version cleanup.
- Lịch sử thay đổi/row version có thể nằm trên storage, không chỉ heap.

Persistent tree in-memory có thể giúp mô hình hóa snapshot, nhưng **không tự trở thành một engine MVCC giao dịch đầy đủ**.

### 24.3. Event sourcing

Event sourcing lưu **dãy sự kiện** và có thể tái tạo state bằng fold:

~~~text
state0
  -- Event1 --> state1
  -- Event2 --> state2
  -- Event3 --> state3
~~~

Một hệ thống có thể dùng **persistent values làm các trạng thái trung gian**, nhưng event log là khái niệm khác: cần định nghĩa event schema, ordering, replay, idempotency và khả năng lưu lâu dài.

Nếu chỉ lưu root hiện hành mà không có event log, ta **không tự có lịch sử sự kiện**. Nếu chỉ lưu event log mà không có snapshot, replay nhiều sự kiện có thể tốn thời gian; checkpoint/snapshot là một tối ưu khác.

### 24.4. Database persistence

Việc serialize `Version` xuống file/DB cần:

- Schema và version của format.
- Quy tắc serialize node shared hay flatten dataset.
- Atomic commit và recovery khi crash.
- Giới hạn dữ liệu, quyền truy cập và retention pháp lý.

Không nên nhầm **node persistence ở tầng FP** với **durable storage**. Một process dùng persistent structure nhưng không ghi data ra đĩa vẫn mất toàn bộ state khi JVM dừng.

## 25. Compaction, rebuild và đường cong tăng bộ nhớ

Một persistent tree chỉ giữ current root **không cần “compaction” vì số lần đã cập nhật**: cấu trúc có đúng `n` leaf và số node toàn cây \(O(n)\) sau mỗi update, miễn thuật toán luôn bảo toàn dạng cây cân bằng.

**Compaction** cần xem xét trong các thiết kế khác:

- **Delta chains:** version mới chỉ lưu một danh sách sửa đổi chồng lên version trước, lookup phải đi qua rất nhiều delta.
- **Tombstones:** xóa logic để lại dấu khiến cấu trúc phình ra.
- **Sparse update logs:** nhiều bản ghi cập nhật không còn cần nhưng vẫn được giữ.
- **History/checkpoint:** ứng dụng giữ mọi root, event hoặc snapshot quá lâu.
- **Caches:** key/value không được evict, khiến memory tăng theo số lần input/version.

### 25.1. Delta chain vs path copying

~~~text
Delta-chain version:
  v100 -> delta100 -> v99 -> ... -> v0
  Đọc một key có thể phải kiểm nhiều delta.

Persistent balanced tree:
  v100 -> balanced root100
  Lookup đi theo chiều cao cây ~log n,
  không phải đi qua 100 version trước.
~~~

Path copying không tạo chain “đọc từ version cuối quay về version đầu” theo đúng nghĩa của delta log. Một phiên bản mới trỏ thẳng tới root của **toàn bộ cấu trúc hiện hành**, với những subtree cũ được chia sẻ.

### 25.2. Khi nào flatten/checkpoint?

Với delta chain, có thể định kỳ merge các delta thành một snapshot đầy đủ để giảm lookup cost. Với event log, có thể tạo checkpoint và replay từ checkpoint gần nhất.

Đánh đổi:

~~~text
Checkpoint thường xuyên:
  + Đọc/replay nhanh
  - Tốn bộ nhớ/storage và chi phí tạo snapshot

Checkpoint thưa:
  + Ghi ít hơn
  - Replay/lookup có thể chậm, giữ chain dài
~~~

Một thiết kế retention phải đo **toàn bộ vòng đời** (tạo, đọc, giữ, thu hồi), không chỉ chi phí một lần update.

### 25.3. Một snapshot giữ dữ liệu nhạy cảm lâu hơn dự kiến

Nếu một version cũ vẫn chứa thông tin cá nhân mà version mới đã xóa, structural sharing/version retention có thể khiến dữ liệu cũ còn reachable. Điều này ảnh hưởng đến chính sách **xóa dữ liệu, giới hạn thời gian lưu và quyền riêng tư**.

GC chỉ giải phóng những object không còn reachable; nó không phải cơ chế chứng minh dữ liệu đã bị xóa khỏi mọi cache, backup hay storage. Khi có yêu cầu xóa dữ liệu, cần kiểm **toàn bộ retention roots và hệ thống lưu trữ liên quan**, không chỉ gọi `history.clear()`.

## 26. Quy tắc chọn cấu trúc theo truy cập

| Workload | Phương án nên xem xét trước | Đánh đổi |
| --- | --- | --- |
| Vài chục phần tử, hiếm update | `List.copyOf` từ bản sao | Dễ hiểu; O(n) copy thường chấp nhận |
| Nhiều lần append/stack/undo | Persistent linked list | O(1) prepend, O(n) random index |
| Random index, nhiều immutable versions | Persistent vector trie | Path copying nông; overhead node/chunk |
| Map keys động, nhiều snapshots | HAMT/persistent map | Hash/equality/collisions, memory overhead |
| Điểm cập nhật và query tổng theo khoảng | Persistent segment tree | O(log n) update/range; index domain cố định |
| Range query hoặc thứ tự keys | Persistent balanced BST | Cần balancing, comparator contract |
| Cực nhiều đọc, rất ít ghi, thread-safe iteration | `CopyOnWriteArrayList` | Mỗi write copy array O(n) |
| Stream xử lý một lần, không cần history | Mutable buffer cục bộ rồi freeze | Ít cấu trúc phức tạp, chú ý alias |
| Dataset lớn, write-heavy, ít historical reads | Mutable index có transaction/lock | Có thể tiết kiệm allocation nhưng tăng concurrency complexity |
| Cần audit bền vững qua process | Database/event log + snapshots | Persistence/recovery và version protocol riêng |

**Nguyên tắc:** chọn dựa trên *đọc gì, sửa gì, giữ phiên bản bao lâu, ai còn giữ reference, và có yêu cầu nhất quán/hiệu năng nào*. Không chọn persistent collection chỉ vì từ “functional” trong tên module.

### 26.1. Functional core vẫn có thể dùng buffer mutable cục bộ

~~~java
static List<String> normalizedSnapshot(List<String> names) {
    List<String> local = new java.util.ArrayList<>();
    for (String name : names) {
        local.add(name.strip().toUpperCase(java.util.Locale.ROOT));
    }
    return List.copyOf(local);
}
~~~

Đây có thể là **hàm thuần theo giá trị** khi `names` ổn định, các phần tử `String` khác null và không có state ngoài. Mutation của `local` **không rò** và có thể hiệu quả hơn việc tạo một persistent list mới cho từng bước khi chỉ cần output cuối.

### 26.2. Khi cần giữ nhiều phiên bản đọc song song

Persistent collection kết hợp `AtomicReference<Version>` có thể giúp **readers không cần khóa cập nhật cho từng traversal**, vì mỗi reader giữ một root bất biến. Nhưng writer commit vẫn cần giao thức CAS/lock và phải xử lý conflict, contention, allocation retry.

### 26.3. Tránh dựa vào kiểu dữ liệu như phép màu

- `record` không sâu-bất-biến tự động.
- `List.copyOf` không atomic snapshot nếu nguồn bị mutate đồng thời không đồng bộ.
- `ConcurrentHashMap` không làm key/value mutable thành immutable.
- `AtomicReference` không tự giải quyết conflict nghiệp vụ.
- `WeakReference` không bảo đảm GC ngay lập tức.
- Persistent tree không tự lưu dữ liệu xuống DB.

Mỗi cấu trúc giải quyết **một lớp bài toán**; những lớp còn lại cần hợp đồng và test riêng.

## 27. Những ngộ nhận và lỗi thiết kế cần tránh

| Ngộ nhận hoặc sai lầm | Hậu quả | Cách hiểu/sửa đúng |
| --- | --- | --- |
| “Immutable nghĩa là không cấp phát object mới.” | Không dự toán heap/GC | Bất biến thường cần giá trị mới; đo allocation |
| “Mỗi update immutable bắt buộc full copy.” | Bỏ lỡ sharing | Persistent trees/vector tạo node mới trên path |
| “Structural sharing tự làm mọi update O(1).” | Chọn sai cấu trúc | Complexity tùy operation, chiều cao, branching |
| “Persistent đồng nghĩa dữ liệu được ghi xuống ổ đĩa.” | Mất dữ liệu khi process restart | Cần persistence/storage riêng |
| “`record` là deep immutable.” | Nested Map/List/array vẫn đổi | Defensive copy và immutable elements |
| “`Collections.unmodifiableList` là snapshot.” | View thấy backing list bị sửa | `List.copyOf` hoặc chuyển sang value snapshot |
| “`List.copyOf` luôn deep-copy phần tử.” | Mutation nested đổi output | Convert mutable element thành value object |
| “`List.copyOf` luôn cấp phát mảng mới.” | Đo allocation sai | API có thể tái sử dụng immutable collection |
| “Shallow copy của `byte[]` giữ nội dung cũ.” | Element mutable đổi | Clone array ở ownership boundary |
| “Mọi node chia sẻ đều an toàn vì node có field final.” | Giữ reference tới mutable child | Bất biến đủ sâu với model |
| “Giữ 10 roots chỉ tốn 10 references.” | Heap giữ hàng triệu node | Phân tích reachable object graph |
| “Chia sẻ cấu trúc nhân đôi toàn bộ cây cho mỗi version.” | Ước lượng memory quá cao | Đếm distinct nodes, shared subtrees |
| “Bỏ old root là GC ngay.” | Test/monitoring sai | Chỉ làm object GC-eligible; thời điểm tùy collector |
| “GC có thể dọn subtree vẫn được current root dùng.” | Hiểu sai sharing | Shared reachable nodes phải sống |
| “`history.clear()` xóa tất cả snapshots.” | Iterator/closure/request còn giữ | Kiểm các reference roots khác |
| “WeakReference là policy retention tin cậy.” | Version có thể biến mất tùy GC | Dùng giới hạn theo version/TTL/lease |
| “Một immutable snapshot luôn là dữ liệu mới nhất.” | Reader dùng revision cũ | Phân biệt consistency và freshness |
| “AtomicReference làm mọi cập nhật nghiệp vụ đúng.” | Last-writer-wins không mong muốn | Conflict/expectedRevision protocol |
| “CAS retry không tốn bộ nhớ.” | Heap churn dưới tranh chấp | Đo failed attempts và allocation |
| “CAS luôn nhanh hơn synchronized.” | Tối ưu nhầm dưới contention | Benchmark theo workload |
| “Một no-op set phải luôn tạo version mới.” | Mất sharing không cần thiết | API có thể giữ version khi value không đổi |
| “Một cây nhị phân luôn O(log n).” | BST lệch thành O(n) | Cần balance hoặc chia khoảng cố định |
| “Phần tử key có thể mutable vì map là persistent.” | `hashCode/equals` đổi | Key/value theo value semantics ổn định |
| “Duyệt toàn bộ persistent tree là O(log n).” | Dự toán sai xuất dữ liệu | Materialize/scan toàn bộ vẫn O(n) |
| “Node count bằng bytes heap.” | Dự toán sai object headers/BigInteger | Heap profiler/JFR và retained bytes |
| “Version retention không ảnh hưởng bảo mật.” | Dữ liệu đã xóa vẫn ở snapshot cũ | Xác định data lifecycle/retention toàn hệ thống |
| “Cần compaction sau mỗi 100 update của path-copy tree.” | Công việc thừa | Cây hiện hành giữ O(n) node nếu balance invariant |
| “Tự dùng `Stream.toList()` là snapshot atomic.” | Source concurrent mutation không nhất quán | Lock/transaction/publish snapshot đúng |
| “Một benchmark một lần chứng minh cấu trúc nào nhanh.” | Sai vì JIT/GC/locality | JMH + dữ liệu và số liệu thực tế |
| “Không được có mutable buffer khi theo FP.” | Allocation thừa hoặc code khó hiểu | Mutation cục bộ không rò có thể phù hợp |

### 27.1. Đặt câu hỏi đúng khi review

Thay vì chỉ hỏi “đã bất biến chưa?”, hãy hỏi:

> **Giá trị nào thực sự bất biến, những object nào được chia sẻ giữa phiên bản, ai còn giữ root cũ, và thay một giá trị phải cấp phát/giữ lại bao nhiêu dữ liệu?**

Chỉ cần trả lời bốn câu đó bằng object graph và invariant, nhiều lỗi về memory, concurrency và value semantics sẽ lộ rõ trước khi triển khai lớn.

## 28. Bài tập thực hành có lời giải

### Bài 1 — Giá trị mới từ một List

Một `List<String>` có 100 phần tử, dùng `new ArrayList<>(old)` rồi `set(50,...)` và `List.copyOf(...)`. Độ phức tạp copy?

**Lời giải:** \(O(n)\) thời gian và \(O(n)\) vùng reference mới, dù chỉ đổi một phần tử. Với 100 phần tử, chi phí có thể nhỏ và thiết kế này hoàn toàn hợp lý.

### Bài 2 — View khác snapshot

~~~java
List<String> source = new ArrayList<>(List.of("A"));
List<String> view = Collections.unmodifiableList(source);
source.add("B");
~~~

**Câu hỏi:** `view.size()` là bao nhiêu?

**Lời giải:** `2`, vì view phản ánh backing list. Nó không phải một snapshot bất biến độc lập với nguồn.

### Bài 3 — Cấu trúc copy nhưng phần tử mutable

~~~java
MutableItem item = new MutableItem(2);
List<MutableItem> copied = List.copyOf(List.of(item));
item.quantity = 9;
~~~

**Lời giải:** `copied.get(0).quantity` có thể là `9`. `List.copyOf` không deep-copy `item`. Muốn snapshot, tạo record `ItemValue(quantity)` từ nguồn dưới một giao thức nhất quán.

### Bài 4 — Record giữ byte array

~~~java
record Bytes(byte[] bytes) {}
~~~

**Câu hỏi:** Một `Bytes` có deep immutable không?

**Lời giải:** Không. Constructor giữ array reference; accessor còn trả lại array mutable. Cần clone khi nhận và clone khi trả, hoặc dùng một immutable bytes abstraction với hợp đồng không rò alias.

~~~java
record SafeBytes(byte[] bytes) {
    SafeBytes {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
~~~

**Giới hạn:** array trong record vẫn dùng `equals/hashCode` mặc định theo identity mảng, **không so nội dung byte-by-byte**. Nếu `SafeBytes` phải là **value object có equality theo nội dung**, cần override `equals/hashCode` dùng `Arrays.equals/hashCode`, hoặc dùng kiểu dữ liệu có value semantics thích hợp.

### Bài 5 — Chia sẻ đuôi list

Một persistent cons list có 10 node, thêm đầu một node mới. Có bao nhiêu node mới và bao nhiêu node shared?

**Lời giải:** Một node mới cho head, và 10 node cũ shared trong tail, giả sử phần tử bất biến. Prepend \(O(1)\).

### Bài 6 — Thay phần tử thứ k của linked list

Với persistent singly-linked list, thay phần tử ở vị trí `k` tính từ đầu. Vì sao không O(1)?

**Lời giải:** Cần tái tạo prefix từ head tới nút tại `k` rồi nối vào tail bất biến. Chi phí \(O(k+1)\) node mới; nếu `k` gần cuối thì gần \(O(n)\).

### Bài 7 — Persistent tree và path copying

Cây cân bằng có 8 lá, thay một lá. Có bao nhiêu node mới theo case study?

**Lời giải:** 4 node: leaf, hai nút tổ tiên trung gian và root. 11 trong 15 node cũ có thể được shared từ version mới.

### Bài 8 — Cây 8 slot giữ hai versions

`v0` có 15 node; `v1` tạo thêm 4 node và share 11. Nếu giữ cả v0/v1, có bao nhiêu **distinct nodes**?

**Lời giải:** \(15+4=19\), không phải \(15+15=30\).

### Bài 9 — Giữ ba versions

`v0 -> v1 -> v2`, mỗi update thay một slot trên cây 8 lá và tạo 4 node mới. Giữ tất cả ba roots. Tổng distinct node?

**Lời giải:** \(15+4+4=23\), giả sử mỗi update tạo path mới 4 node như ví dụ. Các node shared không đếm nhiều lần.

### Bài 10 — Chỉ giữ latest

Ứng dụng có `v2` hiện hành, bỏ mọi reference tới v0 và v1. Có cần “sửa lại” những node shared để GC thu hồi old version?

**Lời giải:** Không. Shared nodes còn trong v2 tiếp tục sống; old-only nodes đủ điều kiện GC khi không còn root/closure/iterator khác trỏ tới chúng. Collector không cần sửa v2.

### Bài 11 — Vì sao `List<Version>` nhỏ vẫn tốn bộ nhớ?

Một list 10 root references có thể giữ nhiều gigabyte dữ liệu không?

**Lời giải:** Có thể, vì mỗi root dẫn tới một **object graph** lớn. Retained heap cần đếm các object reachable, không chỉ kích thước container của roots.

### Bài 12 — Closure giữ phiên bản cũ

~~~java
Supplier<Long> s = () -> oldSnapshot.revision();
~~~

**Câu hỏi:** Khi biến `oldSnapshot` ở scope ngoài không còn được dùng trực tiếp, lambda có thể giữ snapshot sống không?

**Lời giải:** Có thể. Closure capture reference tới snapshot, giữ toàn bộ graph reachable. Nếu chỉ cần revision, capture `long revision = oldSnapshot.revision()` rồi lambda trả primitive đó, không capture object snapshot.

### Bài 13 — Iterator và retained nodes

Một iterator được tạo trên version v10 rồi cất trong field global. Có thể làm old snapshot chưa được GC dù history đã xóa v10 không?

**Lời giải:** Có thể, nếu iterator giữ root/subtree reference. Phải xem implementation cụ thể, quản lý iterator lifecycle và bỏ reference khi không dùng.

### Bài 14 — Kiểm bằng `System.gc()`

Vì sao không nên assert old version được thu hồi ngay sau `System.gc()`?

**Lời giải:** `System.gc()` không cam kết một kết quả thu gom cụ thể và thời điểm thu gom có thể khác giữa JVM/collector. Cần phân tích reachability, heap profiler và retention policy thay vì test dựa vào GC timing.

### Bài 15 — CAS và lost update

Hai thread cùng đọc v0, tính v1A và v1B rồi dùng `current.set(...)` không kiểm version. Có nguy cơ gì?

**Lời giải:** Writer cuối có thể ghi đè root của writer trước, mất update. `compareAndSet(v0,newVersion)` cho một thread thành công; thread kia phải retry từ current hoặc báo conflict.

### Bài 16 — CAS và xung đột nghiệp vụ

Client đọc quantity 5 ở revision 10, quyết định gán 7 nếu vẫn là 5. Trong lúc đó client khác gán 9 ở revision 11. Có nên dùng `update(index,7)` auto-retry không?

**Lời giải:** Không nếu yêu cầu là **chỉ sửa trên phiên bản đã đọc**. Dùng `updateIfRevision(10, index,7)` hoặc giao thức kiểm điều kiện trên giá trị hiện hành, trả conflict nếu revision đã đổi.

### Bài 17 — No-op set

Một slot đang là 7; tiếp tục `set(slot,7)` trong demo. Revision và root có thay không?

**Lời giải:** Không. `setNode` trả lại leaf cũ, các ancestor thấy child references không đổi và trả lại node cũ; `set` trả cùng Version object. Đây là lựa chọn implementation, không phải luật bắt buộc của mọi version model.

### Bài 18 — Range query

Một version có slot `[0, 0, 0, 7, 0, 4, 0, 0]`. `rangeSum(v,3,6)` là bao nhiêu?

**Lời giải:** `7+0+4 = 11` theo đoạn nửa mở `[3,6)`, bao gồm index 3,4,5 nhưng không có index 6.

### Bài 19 — Range rỗng

`rangeSum(v,4,4)` theo hợp đồng nửa mở bằng bao nhiêu?

**Lời giải:** `0`. Không có phần tử nào trong đoạn `[4,4)`.

### Bài 20 — Số lượng rất lớn

Hai slot có số lượng \(10^{50}\) mỗi slot. Vì sao dùng `BigInteger` cho tổng?

**Lời giải:** Tổng là \(2\times10^{50}\), vượt `long`; `BigInteger` giữ kết quả nguyên chính xác. Nhưng arithmetic và memory vẫn phụ thuộc số bit, nên hệ thống cần limit hợp lý.

### Bài 21 — Phiên bản cũ và mới

`v1=set(v0,3,7)`, `v2=set(v1,3,0)`. `v2` có cùng slot values với v0 không? Có bắt buộc `v2.equals(v0)` không?

**Lời giải:** Cùng slot values, nhưng revision khác (v2 revision 2, v0 revision 0), nên **không bắt buộc record equality bằng nhau**. Cần phân biệt trạng thái miền với metadata lịch sử.

### Bài 22 — Persistent vector

Với branching factor 32, chiều cao tăng theo đại lượng nào?

**Lời giải:** Khoảng \(O(\log_{32} n)\), không phải \(O(n)\). Mỗi update thường tạo bản mới của những node trên path, mỗi node có thể copy mảng nhánh kích thước cố định.

### Bài 23 — HAMT collisions

Tại sao `hashCode` phân bố xấu làm hiệu năng HAMT khác kỳ vọng?

**Lời giải:** Các key khác nhau có thể va chạm hash và phải xử lý collision node/bucket. `hashCode/equals` còn có chi phí riêng; không nên khẳng định mọi thao tác HAMT luôn O(1) bất kể input.

### Bài 24 — AVL vs BST không cân bằng

Path copying trên một BST chèn các key tăng dần mà không cân bằng có giữ set/get O(log n) không?

**Lời giải:** Không. Cây có thể lệch thành chain cao \(n\), khiến lookup/update O(n). Cần balancing hoặc cấu trúc phân đoạn đảm bảo chiều cao.

### Bài 25 — `CopyOnWriteArrayList`

Một `CopyOnWriteArrayList` có 100.000 phần tử, nhiều lượt đọc nhưng 1.000 lượt ghi mỗi giây. Có rủi ro gì?

**Lời giải:** Mỗi lần ghi thường copy backing array O(n), gây allocation/copy lớn; các iterator snapshot còn có thể giữ old arrays. Phải đo tỷ lệ đọc/ghi và cân nhắc persistent map/vector hoặc cấu trúc mutable đồng bộ khác.

### Bài 26 — Delta chain dài

Một version chứa `delta` và pointer tới previous version; sau 10.000 updates, lookup key có thể tốn bao nhiêu nếu phải dò về đầu?

**Lời giải:** Tới O(10.000) bước hoặc O(v) theo số delta. Có thể cần checkpoint/compaction. Persistent balanced tree path-copy **không có lookup cost tuyến tính theo số version** kiểu này.

### Bài 27 — Compaction trong path-copy segment tree

Chỉ giữ current root và mỗi update bảo toàn cây cân bằng với `n` leaves. Sau một triệu updates, current root có một triệu lần nhiều node hơn ban đầu không?

**Lời giải:** Không. Một root hiện hành vẫn dẫn tới `2n-1` node trong case study. Các node old-only có thể trở thành GC-eligible nếu không có reference khác. **Allocation cộng dồn** có thể lớn nhưng **live graph current** vẫn O(n).

### Bài 28 — Snapshot consistency vs freshness

Thread đọc snapshot revision 10 trong khi current đã là 11. Snapshot 10 có “bị hỏng” không?

**Lời giải:** Không; nó có thể hoàn toàn **nhất quán cho revision 10**. Nhưng nếu request yêu cầu giá trị mới nhất thì snapshot ấy **stale** theo hợp đồng freshness. Hai yêu cầu khác nhau.

### Bài 29 — Structural sharing và dữ liệu nhạy cảm

Version mới xóa một thông tin cá nhân, nhưng history vẫn giữ version cũ. Thông tin đó có tự được xóa khỏi heap không?

**Lời giải:** Không; old root giữ các node chứa dữ liệu cũ reachable. Cần chính sách retention, xóa/thu hồi root và đánh giá mọi cache, log, backup, storage liên quan. GC không bảo đảm xóa đồng bộ trên mọi bản sao dữ liệu.

### Bài 30 — Chọn cấu trúc cho một hệ thống

Ứng dụng có 200.000 key cấu hình, mỗi phút thay vài key; mỗi request cần giữ một snapshot nhất quán trong lúc xử lý. Nên cân nhắc phương án nào?

**Gợi ý lời giải:** Một **immutable snapshot theo version** được publish qua `AtomicReference`, với **persistent map/HAMT** hoặc một cấu trúc chia sẻ path có thể giảm full-copy mỗi update; caller lấy đúng một root cho request. Cần đo memory, hash cost, retention, reader lifetime và policy invalidation. Nếu cập nhật cực hiếm, `Map.copyOf` toàn bộ cũng có thể đủ đơn giản. Không có đáp án duy nhất trước benchmark và yêu cầu consistency.

## 29. Checklist thiết kế và review bất biến nhiều phiên bản

### 29.1. Ngữ nghĩa giá trị

1. **Dữ liệu nào phải thực sự bất biến?** Cấu trúc collection hay cả phần tử?
2. **Có `List`/Map/array mutable trong record hoặc node chia sẻ không?**
3. **Có alias qua getter, iterator hoặc callback không?**
4. **Có defensive copy ở cả input và output cần bảo vệ không?**
5. **Có xác định nghĩa equality theo value hay identity chưa?**
6. **Key/cache value có hash/equality ổn định trong vòng đời không?**
7. **Một update có giữ nguyên old version quan sát được không?**
8. **Có phân biệt update no-op với update thật trong version protocol không?**
9. **Một phiên bản là một root đủ dữ liệu hay chỉ một delta phụ thuộc lịch sử?**
10. **Có nhầm persistence trong FP với durable storage không?**

### 29.2. Chi phí thời gian và bộ nhớ

11. **Full copy tốn O(n) gì?** Copy values hay references?
12. **Structural sharing giữ những nhánh nào, tạo mới bao nhiêu node?**
13. **Chiều cao cây có bảo đảm O(log n) không?**
14. **Duyệt/serialize toàn dataset có chi phí O(n) được dự toán chưa?**
15. **Có tính overhead node, pointer chasing và CPU cache locality không?**
16. **Có tách allocation rate khỏi retained heap không?**
17. **Đã đo với kích thước dữ liệu, read/write ratio và concurrency thực chưa?**
18. **Có dùng JMH/profiler phù hợp thay một lần `nanoTime` không?**
19. **CAS fail có làm tăng allocation/GC đáng kể không?**
20. **Có tránh gọi hàm chẩn đoán O(n) trong hot path không?**

### 29.3. Tuổi thọ phiên bản

21. **Ai giữ root cũ?** History, cache, closure, iterator, future, ThreadLocal?
22. **Có giới hạn N/TTL/weight và điều kiện pin snapshot theo active readers không?**
23. **Loại old root khỏi history có đủ làm nó unreachable không?**
24. **Có hiểu GC timing không được bảo đảm tức thì không?**
25. **Có memory budget cho nhiều concurrent readers giữ versions cũ không?**
26. **Có dashboard chỉ số retained versions/oldest age/heap/GC không?**
27. **Có cần compaction nếu dữ liệu dùng delta chains hoặc tombstones không?**
28. **Có xử lý lifecycle của dữ liệu nhạy cảm trong old versions không?**
29. **Có tách in-memory version retention khỏi database backup/log retention không?**
30. **Có xác định khi nào old version được coi là hợp lệ cho request không?**

### 29.4. Concurrency và tính đúng đắn nghiệp vụ

31. **Node và phần tử được chia sẻ có được publish an toàn không?**
32. **Reader có lấy cùng một root cho toàn bộ phép tính không?**
33. **Writer có CAS/lock để tránh lost updates không?**
34. **Lỗi CAS có retry từ root mới và tính lại pure update không?**
35. **Có phân biệt `set` auto-retry với expected-version conflict không?**
36. **Có đảm bảo version không bị tái sử dụng hoặc overflow âm thầm không?**
37. **Có xử lý input sai như index ngoài miền, quantity âm, size quá lớn không?**
38. **Có test concurrent updates và old snapshot preservation không?**
39. **Có test branching từ cùng base version mà không sửa nhau không?**
40. **Có ghi rõ các thao tác effectful: publish, persist, audit, evict không?**

## 30. Tổng kết: bất biến hiệu quả là quản lý giá trị *và* vòng đời

**Dữ liệu bất biến** giúp pure functions và nhiều thread suy luận dễ hơn: một lần tính trên `Version v7` luôn đọc **cùng giá trị snapshot**, không bị writer khác sửa node đang dùng. Nhưng tính bất biến **không nói rằng tạo version mới không tốn CPU, bộ nhớ hay GC**.

~~~text
                  DỮ LIỆU BAN ĐẦU
                        |
                        v
                  IMMUTABLE ROOT v0
                        |
               set(index,newValue)
                        |
                        v
             PATH COPYING (O(log n))
              /                    \
       NEW NODES              SHARED NODES
              \                    /
               \                  /
                 IMMUTABLE ROOT v1
                        |
                        v
                SNAPSHOT READERS
               /                \
          reader v0           reader v1
               \                /
                \              /
                RETENTION POLICY
                who keeps roots?
                        |
                        v
              GC REACHABILITY
             old-only nodes may
             become collectable
~~~

**Full copy** có thể là lựa chọn sáng suốt cho list nhỏ và dữ liệu read-heavy; nó giữ implementation đơn giản và locality tốt. **Structural sharing** có thể giảm chi phí mỗi cập nhật từ \(O(n)\) xuống khoảng \(O(\log n)\) trên cây cân bằng, nhưng thêm indirection, allocation nhỏ lẻ và sự phức tạp về retention. **Tuổi thọ phiên bản cũ** phụ thuộc reference graph: history, cache, iterator, closure hoặc request dài có thể giữ những node old-only sống lâu hơn dự kiến.

Một thiết kế hoàn chỉnh phải đồng thời trả lời ba câu hỏi:

1. **Đúng về giá trị:** phiên bản cũ vẫn bất biến, phần tử được chia sẻ không có mutable alias.
2. **Đúng về chi phí:** đã đo copy work, allocation, retained heap, locality và contention.
3. **Đúng về vòng đời:** ai giữ root, khi nào release, snapshot nào được phép stale, và khi nào cần lưu bền vững hay dọn lịch sử.

**Nguyên tắc thực hành:** hãy lựa chọn cấu trúc dựa trên *hình dạng thao tác và số phiên bản thực sự cần giữ*, dùng chia sẻ cấu trúc cho những phần giá trị đã bất biến, publish root qua giao thức thread-safe, và đặt chính sách retention ở ranh giới quản lý state. Như vậy ta tận dụng được **lợi ích suy luận của Functional Programming** mà vẫn kiểm soát được **chi phí sao chép, tuổi thọ phiên bản cũ và tài nguyên thực tế của JVM**.
