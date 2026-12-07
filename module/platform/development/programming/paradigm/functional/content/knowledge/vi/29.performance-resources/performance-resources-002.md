# Chia sẻ cấu trúc và chi phí giữ nhiều phiên bản dữ liệu

Trong lập trình hàm, thay vì sửa một cấu trúc dữ liệu đang tồn tại, ta thường tạo **phiên bản mới** và giữ nguyên phiên bản cũ. Ý tưởng này giúp kiểm soát tác dụng phụ, hỗ trợ undo/redo, tạo snapshot và cho phép nhiều phần của chương trình đọc cùng dữ liệu mà không sợ một thao tác sửa tại chỗ làm thay đổi kết quả. Tuy nhiên, nếu mỗi lần thay đổi đều **sao chép toàn bộ** danh sách, cây hoặc bản đồ, bộ nhớ và thời gian có thể tăng nhanh.

**Structural sharing — chia sẻ cấu trúc** giải quyết một phần vấn đề: **phiên bản mới dùng lại những phần bất biến không thay đổi của phiên bản cũ**, chỉ tạo các node mới cho phần cần thay đổi. Các cấu trúc như danh sách liên kết bất biến, cây cập nhật bằng *path copying*, persistent vector hoặc persistent map có thể chia sẻ lượng lớn dữ liệu giữa nhiều phiên bản.

Nhưng «có chia sẻ» không đồng nghĩa «gần như không tốn bộ nhớ». Nếu giữ rất nhiều root phiên bản, các node cũ còn được tham chiếu **không thể được thu hồi**. Việc truy cập nhiều node nhỏ cũng có thể làm giảm tính cục bộ của cache, tăng số object và tạo áp lực cho garbage collector. Bài học tập trung vào **đánh đổi thực tế** này.

Bài thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**. Chúng ta kết nối dữ liệu bất biến, pure function, suy luận về tác dụng phụ và các cấu trúc dữ liệu persistent với chi phí thời gian, bộ nhớ, vòng đời tài nguyên và khả năng chạy đồng thời.

> **Phạm vi:** Ví dụ sử dụng Java 17 trở lên để minh họa bằng `record` và `sealed interface`. Một vài cấu trúc được xây giản lược nhằm giải thích cơ chế, **không phải triển khai production tối ưu**. Các ước lượng độ phức tạp luôn kèm điều kiện; không mặc định mọi cây nhị phân đều cân bằng hoặc mọi thao tác chia sẻ đều là \(O(1)\).

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **persistent data structure** là gì và vì sao «persistent» trong ngữ cảnh này **không có nghĩa tự lưu xuống đĩa**.
2. Phân biệt **aliasing**, **shallow copy**, **full copy**, **structural sharing**, **copy-on-write** và **bất biến sâu**.
3. Viết ví dụ Java về **danh sách bất biến chia sẻ phần đuôi** và **cây tìm kiếm sao chép đường đi**.
4. Ước lượng chi phí tạo phiên bản theo kích thước \(n\), số phiên bản \(m\), chiều cao cây \(h\) và số node thay đổi.
5. Hiểu nguyên lý persistent vector dạng cây phân nhánh rộng, persistent map dựa trên trie/hash và những điều kiện khiến việc chia sẻ kém hiệu quả.
6. Giải thích **reachability**, thời gian sống của root và chi phí giữ undo history, cache hoặc snapshot.
7. Nhận biết khác biệt giữa `List.copyOf`, `Collections.unmodifiableList`, `subList` và một persistent collection thật sự.
8. Tận dụng chia sẻ cấu trúc cho snapshot đọc đồng thời, nhưng tránh alias mutable và các side effect trong thao tác cập nhật có thể thử lại.
9. Thiết kế benchmark/kiểm thử bảo vệ **giá trị các phiên bản cũ**, lượng cấp phát, bộ nhớ giữ lại và yêu cầu hiệu năng thực.

## 2. «Persistent» nghĩa là giữ được phiên bản cũ

Một cấu trúc dữ liệu **persistent** cho phép thao tác cập nhật tạo ra cấu trúc mới, **không phá hủy khả năng sử dụng những phiên bản trước đó**.

~~~text
Phiên bản v0: [A, B, C]
Thao tác: thay B bằng X

Phiên bản v0: [A, B, C]  (vẫn đọc được)
Phiên bản v1: [A, X, C]  (giá trị mới)
~~~

Điều này khác với mutation tại chỗ:

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> current = new ArrayList<>(List.of("A", "B", "C"));
List<String> old = current; // Hai tên trỏ tới cùng một object.

current.set(1, "X");

System.out.println(old);     // [A, X, C]
System.out.println(current); // [A, X, C]
~~~

`old` ở đây **không phải bản snapshot**. Nó chỉ là một **alias** (tham chiếu khác) tới đối tượng mutable đang được sửa.

Một persistent data structure cần bảo đảm giá trị logic của phiên bản cũ vẫn ổn định sau khi tạo phiên bản mới. Tính chất ấy hữu ích cho lập luận kiểu:

\[
\operatorname{update}(v_0,\Delta)=v_1,\qquad
\operatorname{observe}(v_0)\text{ không thay đổi}.
\]

### Đừng nhầm persistence với độ bền lưu trữ

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Persistent data structure** | Phiên bản cũ còn dùng được sau phép cập nhật |
| **Durable storage / persistence layer** | Dữ liệu được lưu qua lần tắt/chạy lại chương trình, tùy hợp đồng lưu trữ |
| **Snapshot** | Một trạng thái được quan sát tại thời điểm logic xác định |
| **Version history** | Tập root hoặc metadata cho phép quay lại nhiều trạng thái |

Giữ root của một persistent tree trong RAM **không tự ghi nó xuống database**. Ngược lại, một database có thể giữ nhiều bản ghi lịch sử mà không dùng chung node trong RAM theo cách một persistent tree làm.

## 3. Ba chiến lược cập nhật: sửa tại chỗ, sao chép hết, chia sẻ

Giả sử một danh sách có \(n\) phần tử và ta cần thay đúng một phần tử:

| Chiến lược | Phiên bản cũ còn nguyên? | Công việc điển hình | Đặc điểm |
|---|---|---|---|
| **Mutation tại chỗ** | Không, nếu chỉ giữ cùng object | Có thể \(O(1)\) cho truy cập mảng theo chỉ số | Ít cấp phát nhưng phải quản lý alias và đồng thời |
| **Full copy rồi sửa** | Có, khi phần tử/đầu vào được bảo vệ phù hợp | \(O(n)\) sao chép tham chiếu/phần tử | Đơn giản, chi phí tăng theo kích thước |
| **Structural sharing** | Có, nếu các node được chia sẻ thật sự bất biến | Phụ thuộc cấu trúc và số node phải thay | Tiết kiệm phần không đổi nhưng thêm indirection và metadata |

~~~text
Không chia sẻ:
v0 -> [A][B][C][D][E]
v1 -> [A][B][X][D][E]  (cấp phát lại toàn cấu trúc)

Có chia sẻ (minh họa quan hệ DAG):
v0 -> root0 --- phần A/B
             \-- phần C/D/E
v1 -> root1 --- phần A/B (dùng chung)
             \-- phần X/D/E (chỉ một đường dẫn mới)
~~~

**Chi phí chính xác không đến từ chữ «immutable».** Nó phụ thuộc cách biểu diễn dữ liệu, loại thao tác, độ cân bằng/cấu trúc cây, kích thước phần tử và số phiên bản được giữ.

## 4. Structural sharing là một đồ thị tham chiếu

Một cấu trúc bất biến có thể được xem như **đồ thị các node**. Các phiên bản khác nhau giữ những **root** khác nhau, nhưng nhiều root có thể dẫn tới cùng các node bên dưới.

~~~mermaid
flowchart TB
    V0["Phiên bản v0"] --> R0["Root cũ"]
    V1["Phiên bản v1"] --> R1["Root mới"]
    R0 --> L0["Nhánh trái cũ"]
    R1 --> L1["Nhánh trái mới"]
    R0 --> SH["Nhánh phải bất biến"]
    R1 --> SH
    L0 --> LEAF0["Giá trị B"]
    L1 --> LEAF1["Giá trị X"]
~~~

Trong sơ đồ, **nhánh phải** chỉ có **một instance** nhưng cả hai phiên bản cùng dùng. Điều này an toàn khi:

1. Các node được chia sẻ **không thể bị sửa** sau khi công bố.
2. Các giá trị thành phần không chứa mutable alias làm thay đổi ý nghĩa snapshot.
3. Quá trình tạo phiên bản mới không sửa những node thuộc phiên bản cũ.

Khái niệm quan trọng là **đồ thị có thể đi tới từ root** (*reachability*), không phải số biến Java đặt tên cho dữ liệu.

## 5. Tại sao chia sẻ node an toàn hơn chia sẻ mutable object?

Hai phiên bản cùng trỏ đến một node **bất biến** không gây xung đột:

~~~java
record Note(String text) {}

Note shared = new Note("Giữ nguyên");
Note leftVersion = shared;
Note rightVersion = shared;

System.out.println(leftVersion == rightVersion); // true
~~~

Vì `String` là kiểu bất biến và record này không có đường sửa `text`, cả hai tên cùng quan sát một giá trị ổn định.

Ngược lại:

~~~java
import java.util.ArrayList;
import java.util.List;

record BadNote(List<String> tags) {}

List<String> tags = new ArrayList<>(List.of("A"));
BadNote oldVersion = new BadNote(tags);
BadNote newVersion = new BadNote(tags);

tags.add("B");

System.out.println(oldVersion.tags()); // [A, B]
System.out.println(newVersion.tags()); // [A, B]
~~~

Record chỉ làm **tham chiếu field không thể được gán lại**, chứ không đóng băng đối tượng `ArrayList` được tham chiếu. Cùng chia sẻ mutable object có thể phá cả hai snapshot.

**Quy tắc:** Chia sẻ cấu trúc persistent chỉ đáng tin cậy khi **toàn bộ phần được dùng chung có ngữ nghĩa bất biến phù hợp**.

## 6. Ví dụ đơn giản nhất: danh sách bất biến chia sẻ phần đuôi

Một danh sách liên kết bất biến có thể biểu diễn bằng hai trường hợp: rỗng (`Nil`) và một phần tử có đuôi (`Cons`).

~~~java
import java.util.Objects;

public final class PersistentConsDemo {
    private PersistentConsDemo() {}

    sealed interface PList<T> permits Nil, Cons {}

    record Nil<T>() implements PList<T> {}

    record Cons<T>(T head, PList<T> tail) implements PList<T> {
        Cons {
            Objects.requireNonNull(head, "head");
            Objects.requireNonNull(tail, "tail");
        }
    }

    static <T> Cons<T> prepend(T head, PList<T> tail) {
        return new Cons<>(head, tail);
    }

    public static void main(String[] args) {
        PList<String> v0 = new Nil<>();
        Cons<String> v1 = prepend("A", v0); // [A]
        Cons<String> v2 = prepend("B", v1); // [B, A]
        Cons<String> v3 = prepend("C", v1); // [C, A]

        System.out.println(v2.head());       // B
        System.out.println(v3.head());       // C
        System.out.println(v2.tail() == v1); // true
        System.out.println(v3.tail() == v1); // true
    }
}
~~~

Ở đây:

- `v1` đại diện `[A]`.
- `v2` thêm `B` ở đầu nhưng **dùng lại `v1` làm đuôi**.
- `v3` tạo một nhánh khác từ `v1`, không sửa `v1` hay `v2`.
- Mỗi lần `prepend` cấp phát đúng một `Cons` mới, không cần sao chép toàn bộ đuôi.

~~~text
v2 ──> [B] ──┐
             ├──> [A] ──> Nil
v3 ──> [C] ──┘      ^
                    |
                   v1
~~~

Trong ví dụ này, `head` là `String` bất biến. Nếu phần tử là object mutable, việc chia sẻ danh sách bất biến **không tự bất biến hóa phần tử**.

## 7. Độ phức tạp của danh sách liên kết persistent

| Thao tác trên danh sách `Cons` | Chi phí điển hình | Giải thích |
|---|---:|---|
| `prepend(x, xs)` | \(O(1)\) thời gian, \(O(1)\) node mới | Dùng lại toàn bộ đuôi |
| Lấy `head` hoặc `tail` | \(O(1)\) | Đọc trường node đầu |
| Tìm phần tử theo vị trí \(i\) | \(O(i)\) | Phải lần theo liên kết |
| Duyệt \(n\) phần tử | \(O(n)\) | Mỗi node được duyệt |
| Append một phần tử, giữ nguyên cấu trúc cũ | \(O(n)\) trong biểu diễn đơn giản | Phải dựng lại đường liên kết từ đầu tới cuối |
| Thay phần tử vị trí \(i\) | \(O(i)\) node mới, nếu cập nhật bằng path copying | Sao chép tiền tố tới node cần thay |

Một danh sách bất biến **rất mạnh cho prepend, tail và chia sẻ phần đuôi**, nhưng không tự là lựa chọn tối ưu cho truy cập ngẫu nhiên hoặc append liên tục.

Ví dụ, nếu thêm \(m\) phần tử **ở đầu** của một danh sách đã có \(n\) node và giữ tất cả phiên bản, chi phí thêm chỉ khoảng \(m\) node mới, **không phải \(m\cdot n\) node**.

Nhưng nếu liên tục **append vào cuối** và mỗi lần phải copy toàn bộ chuỗi liên kết, tổng cấp phát có thể tăng theo \(O(mn+m^2)\). Vì thế, **thao tác** quan trọng không kém **tên cấu trúc dữ liệu**.

## 8. Danh sách persistent không có nghĩa mọi phép biến đổi đều chia sẻ

Một phép như `filter` có thể phải tạo nhiều node mới nếu các phần tử bị loại nằm rải rác. Một phép `map` thay đổi giá trị của **mọi phần tử** có thể không còn phần nào phù hợp để dùng chung.

~~~text
v0: [A, B, C, D, E]
v1: [A, X, C, D, E]  -> có thể chia sẻ đoạn [C,D,E].

map mỗi phần tử qua f:
v2: [f(A), f(B), f(C), f(D), f(E)]
-> Có thể phải tạo dữ liệu/node mới cho hầu hết phần tử.
~~~

Không nên biến «persistent» thành lời hứa rằng **mọi cập nhật đều chỉ cấp phát vài byte**.

### Hai kiểu kết quả có thể quan sát

- **Chia sẻ toàn bộ node không đổi:** có ích khi thao tác chỉ ảnh hưởng một đoạn nhỏ.
- **Giữ cấu trúc logic nhưng tạo node mới:** có thể cần khi phép biến đổi phụ thuộc hoặc thay đổi nhiều thành phần.

Chúng ta cần phân tích **số node thực sự bị thay đổi** và cấu trúc tham chiếu của implementation, thay vì đoán từ việc phương thức trả một instance mới.

## 9. Cây tìm kiếm bất biến: sao chép đường đi

Giả sử một cây tìm kiếm nhị phân giữ cặp `key → value`. Khi cập nhật một key, ta có thể:

1. Tìm đường đi từ root tới node chứa key.
2. Dựng một node mới cho vị trí thay đổi.
3. Dựng lại **các node tổ tiên trên đường đi**, trỏ tới nhánh mới.
4. **Dùng lại mọi nhánh không đổi** bằng chính tham chiếu cũ.

~~~mermaid
flowchart TD
    OLD["Root cũ: 10"] --> OLDL["5: B"]
    OLD --> SHARED["15: C (dùng chung)"]
    NEW["Root mới: 10"] --> NEWL["5: B2"]
    NEW --> SHARED
~~~

Với một cây **cân bằng**, chiều cao \(h=O(\log n)\), nên một cập nhật điểm kiểu này có thể cấp phát \(O(\log n)\) node. **Cây tìm kiếm nhị phân đơn giản không cân bằng** có trường hợp xấu nhất \(h=O(n)\).

## 10. Cài đặt Java: cây tìm kiếm path copying

Ví dụ sau **không sửa node cũ**, và nếu cập nhật không làm đổi giá trị thì trả lại chính root ban đầu để tránh cấp phát:

~~~java
import java.util.Objects;
import java.util.Optional;

public final class PersistentTreeDemo {
    private PersistentTreeDemo() {}

    record Node(int key, String value, Node left, Node right) {
        Node {
            Objects.requireNonNull(value, "value");
        }
    }

    static Node put(Node root, int key, String value) {
        Objects.requireNonNull(value, "value");

        if (root == null) {
            return new Node(key, value, null, null);
        }

        if (key == root.key()) {
            if (root.value().equals(value)) {
                return root; // Không có thay đổi logic.
            }
            return new Node(key, value, root.left(), root.right());
        }

        if (key < root.key()) {
            Node newLeft = put(root.left(), key, value);
            if (newLeft == root.left()) {
                return root;
            }
            return new Node(
                root.key(), root.value(), newLeft, root.right()
            );
        }

        Node newRight = put(root.right(), key, value);
        if (newRight == root.right()) {
            return root;
        }
        return new Node(
            root.key(), root.value(), root.left(), newRight
        );
    }

    static Optional<String> get(Node root, int key) {
        Node current = root;
        while (current != null) {
            if (key == current.key()) {
                return Optional.of(current.value());
            }
            current = key < current.key()
                ? current.left()
                : current.right();
        }
        return Optional.empty();
    }

    public static void main(String[] args) {
        Node v0 = null;
        Node v1 = put(v0, 10, "A");
        Node v2 = put(v1, 5, "B");
        Node v3 = put(v2, 15, "C");

        Node v4 = put(v3, 5, "B2");

        System.out.println(get(v3, 5)); // Optional[B]
        System.out.println(get(v4, 5)); // Optional[B2]
        System.out.println(v3.right() == v4.right()); // true
        System.out.println(v3.left() == v4.left());   // false
        System.out.println(v3 == v4);                 // false

        Node same = put(v4, 5, "B2");
        System.out.println(same == v4); // true, tối ưu của ví dụ.
    }
}
~~~

### Bằng cách nào phiên bản cũ còn nguyên?

`put(v3, 5, "B2")` không gọi setter và không gán vào `v3.left`. Nó dựng một node mới cho key `5`, dựng một root mới cho key `10` và **dùng lại** node `15` ở nhánh phải. `v3` vẫn trỏ tới root ban đầu.

Trong ví dụ, đường đi cần thay dài 2 node, nên chỉ cần dựng lại **hai node**. Các khóa và giá trị dùng `int`/`String` bất biến; nếu `value` là một đối tượng mutable, cần đánh giá thêm tính bất biến sâu.

## 11. Bất biến và độ phức tạp của cây path copying

Giả sử:

- Có \(n\) node.
- Chiều cao cây là \(h\).
- Mỗi cập nhật thay một khóa hoặc thêm một khóa.

Với implementation trên:

- **Tìm key:** \(O(h)\) thời gian.
- **Tạo phiên bản cập nhật:** \(O(h)\) thời gian, tối đa \(O(h+1)\) node mới cho đường đi.
- **Giữ lại phiên bản cũ:** chỉ cần giữ một tham chiếu root cũ, tức \(O(1)\) metadata root (chưa kể nội dung vẫn sống).
- **Đọc dữ liệu cũ:** duyệt từ root cũ, không phụ thuộc việc phiên bản mới đã được tạo.

**Bất biến:** với mỗi node:

\[
\forall x\in left,\quad x.key<node.key,
\qquad
\forall y\in right,\quad y.key>node.key.
\]

Khi `put` giữ bất biến cho cây con và dựng lại parent với các liên kết hợp lệ, bất biến được bảo toàn. Bởi không sửa node cũ, bản cũ cũng giữ nguyên.

### Giới hạn của cây demo

Nếu insert khóa tăng dần `1,2,3,...`, cây có thể thành chuỗi một nhánh với \(h\approx n\). Khi ấy chi phí cập nhật là \(O(n)\), và đệ quy sâu có nguy cơ `StackOverflowError`.

Một persistent balanced tree cần thêm thuật toán cân bằng (AVL/red-black/treap hoặc cấu trúc phù hợp), làm việc hơn ví dụ demo. Chỉ khi có **bảo đảm chiều cao \(O(\log n)\)** mới được khẳng định cập nhật điểm là \(O(\log n)\) trong trường hợp xấu nhất tương ứng.

## 12. Ước lượng chi phí của nhiều phiên bản

Giả sử phiên bản đầu có \(n\) node và ta thực hiện \(m\) cập nhật điểm, giữ lại **mọi root phiên bản**.

**Chiến lược sao chép toàn bộ:** nếu mỗi cập nhật sao chép khoảng \(n\) node, số node sống có thể xấp xỉ:

\[
M_{\text{full}}\in\Theta(n(m+1)).
\]

**Chiến lược path copying trên cây có chiều cao \(h\):** nếu mỗi cập nhật chỉ tạo \(O(h)\) node và không xây lại các nhánh khác, số node **phân biệt** có thể được giữ qua mọi root là:

\[
M_{\text{shared}}\in O(n+mh).
\]

Với cây được bảo đảm cân bằng, \(h=O(\log n)\), suy ra:

\[
M_{\text{shared}}\in O(n+m\log n).
\]

Đây là **ước lượng về số node** trong một tình huống cụ thể, **không** phải kích thước byte thực tế hay định lý cho mọi persistent collection. Nó bỏ qua object headers, kích thước payload, arrays trong node, metadata root và overhead của bộ nhớ quản lý.

### Ví dụ xấp xỉ dễ hình dung

Giả sử \(n=1\,000\,000\) node, đường đi cập nhật khoảng 20 node và \(m=1\,000\) phiên bản cập nhật:

- Full copy: có thể tạo khoảng **1 tỷ** node/ô tham chiếu bản sao qua những lần cập nhật.
- Path copying: có thể tạo thêm khoảng **20.000** node mới bên cạnh **1 triệu** node của phiên bản ban đầu.

Mức chênh lệch rất lớn **nếu giả định mỗi lần cập nhật chỉ ảnh hưởng một đường đi** và tất cả phiên bản đều được giữ. Không được nhân thẳng số node với một kích thước byte cố định khi chưa biết JVM, biểu diễn và các object payload.

## 13. Persistent vector: cây phân nhánh rộng

Danh sách liên kết cho phép `prepend` rẻ, nhưng truy cập theo chỉ số phải duyệt tiền tố. Một **persistent vector** thường dùng cây phân nhánh rộng, ví dụ mỗi node có tối đa \(b=32\) nhánh, để có chiều cao nhỏ.

~~~text
Root
 ├── Node [0..31]
 │    ├── Block chứa nhiều phần tử
 │    └── ...
 ├── Node [32..63]
 └── ...

Đổi phần tử tại một vị trí:
  - Sao chép các node trên đường root → block chứa vị trí đó.
  - Dùng lại toàn bộ những nhánh bên cạnh.
~~~

Với một cây có chiều cao khoảng \(\log_b n\):

- **Đọc theo chỉ số:** thường \(O(\log_b n)\).
- **Cập nhật điểm persistent:** thường sao chép \(O(\log_b n)\) node trên một đường đi.
- **Thêm vào cuối:** có thể có tính chất gần amortized \(O(1)\) cho một số thiết kế có vùng đệm đuôi, hoặc \(O(\log_b n)\) tùy biến thể và thao tác.

**Đếm bytes cho đúng:** nếu mỗi node có mảng chứa \(b\) tham chiếu, việc sao chép một node có thể sao chép mảng đó. Chi phí cập nhật theo số tham chiếu có dạng xấp xỉ \(O(b\log_b n)\) với thiết kế sao chép đầy đủ từng node; coi \(b\) là hằng số thì vẫn thuộc \(O(\log_b n)\).

Cây phân nhánh rộng giảm chiều cao nhưng mỗi node lớn hơn. Đây là một **đánh đổi giữa độ sâu truy cập, kích thước node và cache locality**, không phải khả năng chạy trong bộ nhớ miễn phí.

## 14. Persistent map và hash trie

Một số persistent map dùng **hash-array mapped trie (HAMT)** hoặc biến thể tương tự. Key được hash, các nhóm bit hash điều hướng qua các tầng trie, và khi cập nhật chỉ một vài node trên đường key được sao chép.

~~~text
Hash(key) -> các nhóm bit
        root
       / |  \
   nhánh khác (dùng chung)
        |
   node cần sao chép
        |
   bucket/key mới
~~~

Tính chất thực tế phụ thuộc:

- **Chất lượng hash:** collision có thể làm tăng công việc.
- **Hợp đồng equals/hashCode:** key phải có cách xác định tương đương ổn định.
- **Số nhánh mỗi tầng, bitmap, array và compression:** ảnh hưởng cấp phát/copy.
- **Thao tác:** update, remove, bulk operation, traversal có chi phí khác nhau.

Không nên khẳng định mọi persistent map có worst-case \(O(1)\) chỉ vì trie nông trên bộ dữ liệu mẫu. Có thể có dữ liệu hash collision, payload lớn hoặc thuật toán duy trì thêm metadata.

### Key mutable làm hỏng ngữ nghĩa map

Ngay cả khi node HAMT bất biến, nếu key mutable đổi `hashCode`/`equals` sau khi được đưa vào map, việc tìm kiếm có thể hỏng. **Bất biến cấu trúc chưa đủ** khi các key/value chứa trạng thái mutable có thể ảnh hưởng tới phép so hoặc hash.

## 15. Full copy trong Java: đơn giản nhưng có chi phí

Với `ArrayList`, một cách tạo version là copy rồi sửa:

~~~java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> replaced(
    List<T> original,
    int index,
    T newValue
) {
    List<T> copy = new ArrayList<>(original);
    copy.set(index, newValue);
    return List.copyOf(copy);
}

List<String> v0 = List.of("A", "B", "C");
List<String> v1 = replaced(v0, 1, "X");

System.out.println(v0); // [A, B, C]
System.out.println(v1); // [A, X, C]
~~~

**Phân tích:**

- `new ArrayList<>(original)` sao chép các tham chiếu phần tử, thường \(O(n)\) thời gian và bộ nhớ.
- `copy.set` cập nhật phần tử của bản sao.
- `List.copyOf(copy)` tạo kết quả không sửa được, nhưng cũng có thể cần một lần copy cấu trúc nữa; implementation và điều kiện đầu vào ảnh hưởng cách tối ưu.
- Giá trị trong `List` **không được deep-copy**.

Với danh sách nhỏ hoặc khi chỉ cần vài snapshot, cách viết này có thể **rõ hơn và đủ nhanh** so với đưa vào một persistent vector phức tạp. Chọn cấu trúc dựa trên thao tác và phép đo thực tế, không dựa trên khẩu hiệu «copy là xấu».

## 16. Phân biệt ba API List dễ nhầm

~~~java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

List<String> source = new ArrayList<>(List.of("A", "B"));

List<String> liveView =
    Collections.unmodifiableList(source);

List<String> snapshot = List.copyOf(source);

source.set(0, "X");

System.out.println(liveView); // [X, B]
System.out.println(snapshot); // [A, B]
~~~

| API/chiến lược | Cho phép sửa qua reference trả về? | Có tự tách khỏi mutation cấu trúc của nguồn? | Persistent sharing? |
|---|---|---|---|
| `Collections.unmodifiableList(source)` | Không qua wrapper | **Không**: là view của backing list | Không phải cấu trúc persistent |
| `List.copyOf(source)` | Không | Có về cấu trúc khi nguồn mutable được copy | Không cam kết path-copy giữa các phiên bản |
| `List.of(...)` | Không | Tạo list unmodifiable từ các phần tử | Không phải API cập nhật persistent |
| `Stream.toList()` | Không (Java 16+) | Trả một list kết quả từ pipeline | Không cam kết các phiên bản chia sẻ node |
| Persistent vector/map chuyên dụng | Phụ thuộc hợp đồng; thường immutable | Có khi phần tử và node immutable | Có thể dùng path copying và chia sẻ |

`List.copyOf` cũng có thể **không tạo bản sao mới khi đầu vào đã là unmodifiable list**, tùy điều kiện và implementation. Vì vậy, đừng dùng `v1 != v2` làm bằng chứng rằng `copyOf` đã cấp phát hoặc không cấp phát.

Các danh sách ở trên đều cần kiểm **độ bất biến của phần tử**. Một list không thể `add` nhưng chứa object mutable vẫn cho phép thay đổi trạng thái phần tử từ nơi khác.

## 17. subList: một view nhỏ có thể giữ nguồn lớn

`List.subList(from, to)` thường tạo **view** lên một đoạn của list gốc, không phải bản copy riêng. Với `ArrayList`, sublist còn tham chiếu tới backing list/array.

~~~java
import java.util.ArrayList;
import java.util.List;

List<String> huge = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    huge.add("item-" + i);
}

List<String> view = huge.subList(10, 11);
List<String> detached = List.copyOf(view);
~~~

Nếu một cache chỉ giữ `view` và bạn bỏ biến `huge`, **backing list vẫn có thể còn được giữ trong bộ nhớ** vì `view` tham chiếu tới nó. `detached` là bản snapshot nhỏ về cấu trúc; nếu chỉ giữ `detached` và không còn root khác tới `huge`, backing array lớn có thể trở nên không còn reachable.

**Cẩn trọng:** `subList` thường yêu cầu backing list không bị sửa cấu trúc ngoài view theo những cách làm mất hợp đồng. Nó **không** phải công cụ tạo snapshot bất biến.

Đây là dạng **giữ tài nguyên lâu hơn mong đợi do một tham chiếu nhỏ**, gần với vấn đề version history giữ root cũ.

## 18. Copy-on-write có giống structural sharing?

**Copy-on-write (COW)** là chiến lược trì hoãn việc sao chép đến khi xuất hiện một phép ghi. Nó có nhiều dạng:

- Sao chép **toàn bộ mảng** khi sửa (ví dụ mô hình của một số collection phục vụ đọc nhiều/ghi ít).
- Sao chép **node hoặc đường đi** trong cấu trúc bất biến.
- Sao chép một vùng/buffer khi quyền sở hữu không còn độc quyền.

**Persistent structural sharing** nhấn mạnh giữ **nhiều phiên bản đọc được đồng thời**, với các phần bất biến có thể được dùng chung.

Hai ý tưởng **có giao nhau** nhưng không đồng nhất:

~~~text
Full-array copy-on-write:
v0 -> array0 [A,B,C,D]
v1 -> array1 [A,X,C,D]  (copy cả mảng)

Persistent path copying:
v0 -> root0 -> các nhánh
v1 -> root1 -> một đường mới + các nhánh cũ
~~~

Ví dụ `CopyOnWriteArrayList` phù hợp với một số workload **đọc nhiều, ghi ít**, vì mỗi phép sửa có thể copy mảng bên dưới. Nó cho snapshot-style iteration theo hợp đồng của API, nhưng không có nghĩa mỗi phép update tự đạt \(O(\log n)\) như một persistent tree cân bằng.

## 19. Bất biến sâu và sao chép phòng vệ

Giả sử phiên bản mới chỉ thay một node cây, nhưng mọi node dùng chung cùng một `List<String>` mutable:

~~~java
import java.util.ArrayList;
import java.util.List;

record UnsafeDocument(String id, List<String> lines) {}

List<String> lines = new ArrayList<>(List.of("A"));
UnsafeDocument v0 = new UnsafeDocument("doc", lines);
UnsafeDocument v1 = new UnsafeDocument("doc", lines);

lines.add("B");

System.out.println(v0.lines()); // [A, B]
System.out.println(v1.lines()); // [A, B]
~~~

Tạo một record mới chưa bảo đảm snapshot logic. Có thể sửa:

~~~java
import java.util.Objects;

record Document(String id, List<String> lines) {
    Document {
        Objects.requireNonNull(id, "id");
        lines = List.copyOf(
            Objects.requireNonNull(lines, "lines")
        );
    }
}
~~~

Vì `String` bất biến, `Document` trên có cấu trúc nội dung ổn định (giả định ID/lines không null). Nhưng:

~~~java
record MutableItem(StringBuilder content) {}
~~~

`StringBuilder` vẫn mutable dù nằm trong record. Nếu các phiên bản chia sẻ nó, thay đổi nội dung sẽ ảnh hưởng mọi nơi. Cần chuyển thành `String`, sao chép sâu đối tượng hoặc áp dụng ownership/freeze protocol thích hợp.

**Hiệu năng và độ đúng phải được cân bằng:** deep copy mọi phần tử có thể phá lợi thế của structural sharing; tốt hơn là **thiết kế value objects thực sự bất biến** để cho phép chia sẻ an toàn.

## 20. Phiên bản là root; root quyết định vòng đời dữ liệu

Một persistent structure không tự giữ lại mọi phiên bản. **Ứng dụng** quyết định root nào vẫn còn reachable.

~~~text
history -> [root0, root1, root2, root3]
current ----------------------> root3

Các node reachable từ bất kỳ root nào
vẫn được coi là đang sử dụng.
~~~

Nếu xóa tham chiếu tới `root0` nhưng một cache, closure, listener hoặc snapshot khác còn giữ nó, các node riêng của phiên bản ấy có thể **vẫn chưa được thu hồi**.

Nếu không còn tham chiếu mạnh tới một node và nó không reachable từ các root khác, **garbage collector có thể giải phóng nó**. Việc giải phóng không nhất thiết xảy ra ngay tại thời điểm biến ra khỏi scope.

Phân biệt:

- **Allocated bytes:** tổng số byte từng được cấp phát qua các update.
- **Live/retained bytes:** byte vẫn reachable từ các root hiện tại.
- **Peak heap:** mức heap lớn nhất trong khoảng đo, có thể gồm đối tượng chưa được GC.
- **GC pressure:** chi phí thu gom các node tạm và những phiên bản đã bị bỏ.

Structural sharing có thể giúp giảm **retained memory** khi giữ nhiều phiên bản và mỗi update nhỏ, nhưng các phép cập nhật vẫn tạo allocation; GC và cache không tự biến mất.

## 21. Giữ phiên bản để undo/redo là quản lý tài nguyên

Giả sử ứng dụng chỉnh sửa tài liệu lưu một root mới sau mỗi lần người dùng sửa. Nếu giữ mọi root mãi mãi, lịch sử tăng theo thời gian và **mọi node còn reachable từ bất kỳ root nào** đều có thể sống tiếp.

~~~text
Sửa lần 1 -> root1
Sửa lần 2 -> root2
Sửa lần 3 -> root3
...
Sửa lần m -> rootm

history giữ root1..rootm:
    các node reachable qua bất kỳ root nào vẫn còn sống.
~~~

Giữ nhiều phiên bản hữu ích để:

- Undo/redo mà không tái tính toán toàn bộ trạng thái.
- Đọc snapshot ổn định khi writer đang tạo phiên bản mới.
- So sánh phiên bản, lập báo cáo theo revision, thử một nhánh thay đổi.

Đổi lại, hệ thống cần chính sách **retention** rõ:

- Giữ tối đa bao nhiêu phiên bản và trong bao lâu?
- Phiên bản nào đang được request hoặc người dùng **ghim**?
- Lịch sử cần nằm trên RAM hay phải lưu bền vững ra storage?
- Khi user tạo nhánh mới sau undo, xử lý nhánh redo cũ thế nào?
- Khi tốc độ cập nhật cao, ngân sách heap và allocation là bao nhiêu?

Một list root nhỏ về số byte tham chiếu **có thể gián tiếp giữ một đồ thị node rất lớn**. Không nên nghĩ «chỉ lưu vài reference» nghĩa là bộ nhớ gần như bằng không.

## 22. Bounded history: giới hạn số root

Ví dụ quản lý số phiên bản root bằng một deque, không phụ thuộc nội dung là tree hay vector:

~~~java
import java.util.ArrayDeque;
import java.util.Objects;

final class BoundedHistory<T> {
    private final int limit;
    private final ArrayDeque<T> roots = new ArrayDeque<>();

    BoundedHistory(int limit) {
        if (limit < 1) {
            throw new IllegalArgumentException("limit must be positive");
        }
        this.limit = limit;
    }

    void remember(T root) {
        roots.addLast(Objects.requireNonNull(root, "root"));
        while (roots.size() > limit) {
            roots.removeFirst();
        }
    }

    T latest() {
        return roots.getLast();
    }

    int retainedVersionCount() {
        return roots.size();
    }
}
~~~

Ứng dụng có thể lưu một object `Version(revision, root)` không null, ngay cả khi cây tương ứng rỗng. Khi `removeFirst` loại một root:

1. Những node còn được root khác dùng chung **vẫn sống**.
2. Node không còn reachable từ bất kỳ root mạnh nào **đủ điều kiện** để GC thu hồi.
3. **Không có bảo đảm** node được giải phóng ngay thời điểm bỏ reference.

`BoundedHistory` là ví dụ **không thread-safe khi có nhiều writer**; nó cần một owner hoặc cơ chế đồng bộ nếu chia sẻ.

### Giới hạn root khác giới hạn byte

Hai phiên bản có thể khác nhau chỉ một node hoặc khác gần như mọi node. Giữ tối đa 50 root **không** tự bảo đảm tiêu thụ dưới 50 MB. Cần theo dõi retained heap, payload và những phiên bản được request/caches giữ ngoài history.

## 23. Undo/redo có thể phân nhánh

Một persistent history không bắt buộc là đường thẳng:

~~~text
             v0
              |
             v1
            /  \
          v2    v3
          |
          v4
~~~

Từ `v1`, thao tác sửa A tạo `v2`; thao tác sửa B tạo `v3`. Hai nhánh có thể chia sẻ rất nhiều node của `v1`.

**Nhưng**:

- Chia sẻ node **không tự giải quyết xung đột** khi merge hai thay đổi cùng key.
- Snapshot RAM không snapshot trạng thái bên ngoài như file, HTTP response hoặc database transaction.
- Undo dữ liệu trong RAM **không tự hoàn tác** một email đã gửi hoặc khoản tiền đã thu.
- Bỏ một nhánh version có thể giải phóng node riêng của nhánh ấy, nhưng những nhánh chung còn được giữ lại.

Structural sharing hỗ trợ **lịch sử dữ liệu**, không thay thế transaction, event sourcing hay chính sách bù trừ I/O.

## 24. Những nơi vô tình ghim phiên bản cũ

Ngay cả khi ứng dụng chỉ công bố root mới nhất, bản cũ có thể còn sống bởi:

- Lịch sử undo hoặc cache không có eviction.
- Closure, listener hoặc callback giữ root cũ.
- Request dài hạn đọc một snapshot.
- Task queue/`CompletableFuture` chưa hoàn tất.
- Thread-local hoặc state của service sống rất lâu.
- `subList`/view giữ backing collection lớn.
- Một root nhỏ tham chiếu tới payload hoặc object graph lớn.

~~~java
import java.util.function.Supplier;

// Minh họa closure giữ một tham chiếu ngoài phạm vi gọi:
final Object capturedSnapshot = new Object();
Supplier<Object> referenceHolder = () -> capturedSnapshot;
~~~

Trong ứng dụng thật, `capturedSnapshot` có thể là một root persistent với hàng triệu node. Biến cục bộ đã thoát scope không chứng minh đồ thị đã hết reachable nếu closure vẫn sống.

Khi nghi ngờ retention, cần tìm **GC roots và đường tham chiếu** tới các node, không chỉ đếm số object:

- Ai đang giữ những root cũ?
- Các nhánh dùng chung còn được giữ vì root nào?
- Payload nào lớn hơn nhiều so với node liên kết?
- Cache hoặc task nào giữ version ngoài thời gian cần thiết?

**Retained size** của một root có thể lớn hơn rất nhiều **shallow size** của chính object root. Heap dump, JFR và công cụ heap profiling có thể hỗ trợ trả lời.

## 25. Structural sharing giúp snapshot đọc đồng thời

Một lợi ích lớn của dữ liệu bất biến persistent là **nhiều reader có thể giữ snapshot khác nhau mà không khóa từng thao tác đọc**, khi node được chia sẻ thực sự bất biến và được công bố an toàn.

~~~text
Reader A -> root v3 ----------> các node bất biến
Reader B -> root v3 ----------> các node bất biến
Writer   -> tạo root v4 từ v3  (không sửa root v3)
Writer   -> công bố root v4
Reader C -> root v4
~~~

Reader A đã lấy `v3` có thể tiếp tục dùng phiên bản ấy dù writer đã công bố `v4`.

Hai điều kiện **riêng biệt**:

1. **Immutability:** không có mutable node/element bị sửa qua alias.
2. **Safe publication:** root được chia sẻ bằng cơ chế phù hợp Java Memory Model.

`record` và `final` có các bảo đảm về field được khởi tạo đúng, nhưng không biến một biến thường được ghi/đọc giữa nhiều thread thành cơ chế đồng bộ. Một lựa chọn là `AtomicReference<Root>`.

## 26. AtomicReference: công bố root mới

Đoạn sau đặt **trong `PersistentTreeDemo` ở mục 10**, nên có thể gọi trực tiếp `Node`, `put` và `get`:

~~~java
import java.util.concurrent.atomic.AtomicReference;

Node initial = put(put(put(null, 10, "A"), 5, "B"), 15, "C");
AtomicReference<Node> current = new AtomicReference<>(initial);

// Reader lấy một snapshot nhất quán:
Node snapshot = current.get();

// Writer tạo root mới rồi công bố atomically:
current.updateAndGet(root -> put(root, 5, "B2"));

System.out.println(get(snapshot, 5));      // Optional[B]
System.out.println(get(current.get(), 5)); // Optional[B2]
~~~

`put` chỉ dựng node mới, không mutate old root. `AtomicReference` cung cấp thao tác đọc và cập nhật reference với ngữ nghĩa đồng bộ phù hợp. Reader giữ local `snapshot` có thể đọc phiên bản cũ; trong khi writer tiến hành cập nhật, những node được chia sẻ vẫn ổn định.

**Không được tự suy** rằng hai writer sửa cùng key đã có chính sách hòa giải conflict, các hiệu ứng I/O khác trở thành atomic, hay hệ thống chạy nhanh hơn thiết kế có khóa.

### Đặt root và revision trong cùng một object

~~~java
record Version(long revision, PersistentTreeDemo.Node root) {}

AtomicReference<Version> state =
    new AtomicReference<>(new Version(1L, initial));

state.updateAndGet(previous -> new Version(
    Math.addExact(previous.revision(), 1L),
    PersistentTreeDemo.put(previous.root(), 5, "B3")
));
~~~

Phiên bản mới có root và revision được công bố cùng nhau qua reference. Cần xác định hành vi khi revision tràn và policy cho nhiều writer cạnh tranh.

## 27. Bẫy CAS retry: update function có thể chạy lại

`AtomicReference.updateAndGet` có thể gọi hàm cập nhật **nhiều lần** khi contention khiến CAS thất bại.

~~~java
// KHÔNG NÊN:
// current.updateAndGet(oldRoot -> {
//     paymentGateway.charge(); // Có thể được gọi lại!
//     return put(oldRoot, 5, "B2");
// });
~~~

Thiết kế an toàn:

- Callback CAS tính ứng viên root mới bằng **hàm thuần** hoặc mutation cục bộ không quan sát được.
- Không gửi email, thu tiền hoặc ghi DB **bên trong** callback có thể retry.
- Sau khi update thành công, tầng điều phối xử lý hiệu ứng theo giao thức riêng.
- Nếu cần exactly-once/idempotency, dùng transaction/outbox/idempotency key tương ứng; CAS của dữ liệu RAM **không tự bảo đảm I/O exactly-once**.

Đây là chỗ pure functions và structural sharing phối hợp tự nhiên: việc tính lại một root mới không phá phiên bản cũ hoặc lặp lại side effect.

## 28. Lazy computation khác persistence

Stream và lazy evaluation **trì hoãn xử lý**, không tự tạo ra nhiều phiên bản của một persistent collection:

~~~java
import java.util.List;
import java.util.stream.Stream;

List<Integer> source = List.of(1, 2, 3);

Stream<Integer> pipeline = source.stream()
    .map(n -> n * 2);

List<Integer> realized = pipeline.toList();

System.out.println(realized); // [2, 4, 6]
~~~

| Khía cạnh | Lazy pipeline/Stream | Persistent structure |
|---|---|---|
| Mối quan tâm chính | **Khi nào** tính toán xảy ra | **Phiên bản nào** và phần cấu trúc được dùng chung |
| Kết quả | Thường chỉ xuất hiện khi terminal chạy | Mỗi update tạo root mới |
| Dùng lại | Stream thông thường chỉ tiêu thụ một lần | Phiên bản cũ vẫn có thể đọc lại |
| Chia sẻ giữa versions | Không phải bảo đảm API | Thường là chiến lược triển khai |
| Rủi ro retention | Closure/nguồn lười giữ tham chiếu, handle I/O | Root/history giữ node và payload |

Một pipeline lười cũng có thể giữ nguồn hoặc resource lâu hơn mong đợi. Với `Files.lines` vẫn phải sử dụng `try-with-resources` đúng vòng đời. **Lazy không đồng nghĩa persistent**, cũng không tự bảo đảm sử dụng ít bộ nhớ.

## 29. Mutable builder cục bộ có thể đi cùng phong cách hàm

Nếu phải nhập một triệu phần tử mới rồi chỉ cần **một kết quả bất biến cuối**, việc tạo một triệu version persistent có thể tạo nhiều object trung gian không cần thiết.

~~~java
import java.util.ArrayList;
import java.util.List;

static List<String> normalizeBatch(List<String> input) {
    List<String> builder = new ArrayList<>(input.size());

    for (String item : input) {
        builder.add(item.trim());
    }

    return List.copyOf(builder);
}
~~~

`builder` mutable **chỉ trong phạm vi hàm**, không bị lộ cho người gọi. Khi input ổn định và phép chuẩn hóa thuần, toàn bộ hàm có thể được suy luận như một phép biến đổi dữ liệu thuần.

Một số thư viện persistent có **transient/builder API** để tối ưu batch updates: giữ quyền sở hữu mutable trong giai đoạn xây dựng, rồi **freeze** thành phiên bản bất biến. Cần theo hợp đồng của thư viện, bảo đảm không có reference mutable còn truy cập được vào các node đã công bố.

**Bài học:** không cần cấm mutation cục bộ. Điều quan trọng là ranh giới bất biến và ownership sau khi tạo version cuối.

## 30. Workload quyết định lợi ích chia sẻ cấu trúc

~~~text
Workload A: 10 triệu phần tử, mỗi phiên bản sửa đúng một khóa.
  -> Chia sẻ cấu trúc thường có lợi.

Workload B: 1000 phần tử, mỗi lần thay tất cả phần tử.
  -> Ít dữ liệu không đổi; full rebuild có thể đơn giản hơn.

Workload C: 100.000 phần tử, chỉ giữ 2 phiên bản.
  -> Full copy có thể chấp nhận được; cần đo.

Workload D: 100.000 phần tử, giữ 100.000 root lịch sử.
  -> Cần retention/GC/storage strategy chặt chẽ.
~~~

Nếu cần thực hiện \(k\) update trên cùng một phiên bản cuối, gọi `put` liên tiếp có thể dựng lại các đường đi **chồng lặp**. Bulk update hoặc transient builder có thể giảm công việc copy lặp nếu implementation hỗ trợ.

Các biến quan trọng:

- \(n\): số phần tử/node.
- \(m\): số phiên bản giữ lại.
- \(k\): số thay đổi trong một phiên bản/batch.
- \(h\): chiều cao và mức cân bằng của cây.
- \(b\): độ phân nhánh/kích thước node.
- \(p\): kích thước, tính bất biến và khả năng chia sẻ của payload.
- \(q\): tỷ lệ đọc/ghi và phân phối thao tác.

Không có cấu trúc bất biến nào **luôn tối ưu** với mọi tổ hợp trên.

## 31. Cache locality, pointer chasing và boxing

Chia sẻ nhiều node nhỏ thường tạo thêm **indirection** khi đọc:

~~~text
Mảng liên tục:
[A][B][C][D][E]  -> duyệt tuần tự thuận lợi cho CPU cache.

Cây / danh sách node rời rạc:
root -> node -> node -> leaf
             \-> node -> leaf
~~~

Hậu quả có thể gồm:

- **Pointer chasing:** CPU phải lần theo nhiều tham chiếu trước khi đến dữ liệu.
- **Object header/alignment:** một node Java riêng có overhead tùy layout JVM.
- **Cache miss:** các node có thể ở những vùng heap không liên tục.
- **Boxing:** cấu trúc generic dùng `Integer` có thể thêm object so với `int[]`.
- **GC pressure:** nhiều node nhỏ làm tăng số object phải theo dõi/thu gom.
- **Allocation pressure:** path copying vẫn tạo node mới mỗi lần update.

Ngược lại, persistent vector phân nhánh rộng có thể giảm số tầng và giúp tính cục bộ tốt hơn danh sách liên kết đơn, phụ thuộc implementation.

**Không đánh giá bằng Big-O một mình.** Hai cấu trúc đều \(O(\log n)\) có thể khác đáng kể về thời gian thực, allocation, cache miss và throughput.

## 32. Snapshot node không đồng nghĩa snapshot payload

Giả sử một node giữ tham chiếu tới payload lớn:

~~~java
record UnsafePayload(byte[] bytes) {}

record VersionedItem(String id, UnsafePayload payload) {}
~~~

Nếu phiên bản cũ giữ `VersionedItem`, mảng `byte[]` có thể còn sống dù bản mới không còn dùng nó. Mặt khác, `UnsafePayload` **không bất biến sâu**: người dùng có thể sửa nội dung mảng qua `bytes()`, thay đổi dữ liệu của mọi phiên bản cùng chia sẻ.

Một mẫu bảo vệ bằng copy:

~~~java
import java.util.Arrays;
import java.util.Objects;

final class SafePayload {
    private final byte[] bytes;

    SafePayload(byte[] input) {
        Objects.requireNonNull(input, "input");
        this.bytes = Arrays.copyOf(input, input.length);
    }

    byte[] copyBytes() {
        return Arrays.copyOf(bytes, bytes.length);
    }

    int size() {
        return bytes.length;
    }
}
~~~

Giải pháp này trả chi phí copy **khi nhận và xuất mảng**. Với payload lớn cần chia sẻ thực sự, có thể thiết kế một abstraction immutable và ownership/freeze rõ hơn.

Trước khi quyết định, hãy hỏi:

1. Ai có quyền sửa byte?
2. Có API nào rò tham chiếu mutable không?
3. Một version giữ bao nhiêu payload, và payload được dùng chung giữa version nào?
4. Deep-copy mọi payload có phá lợi ích structural sharing không?
5. Có thực sự cần giữ payload cũ trong RAM, hay chỉ cần reference tới storage được quản lý riêng?

**Structural sharing của node không tự giải quyết ownership của phần tử mà node chứa.**

## 33. Diff hai phiên bản nhờ identity của nhánh bất biến

Khi hai phiên bản dùng chung đúng một subtree, thuật toán diff có thể bỏ qua subtree đó:

~~~java
// Ví dụ khái niệm, với Node bất biến và path copying:
// if (oldSubtree == newSubtree) {
//     return; // Nhánh này là cùng object, không có thay đổi.
// }
// Nếu khác reference, tiếp tục so key, value và các con.
~~~

Điều kiện dùng shortcut:

- Node và payload **không bị mutate** sau khi công bố.
- Cấu trúc có sharing được bảo toàn trong quá trình update.
- `==` chỉ là cách **nhận ra nhánh chắc chắn giống nhau**.

**Chiều ngược lại không đúng:** `oldSubtree != newSubtree` không chứng minh dữ liệu khác, vì hai node có thể là các bản copy bằng giá trị.

Diff theo identity có thể rất hiệu quả khi update chỉ thay vài đường đi, hỗ trợ incremental computation và cache. Nhưng không nên dựa vào **reference identity** làm luật đúng đắn phổ quát cho mọi thư viện persistent.

## 34. Đo thời gian cùng bộ nhớ theo hai kịch bản

Khi chọn full copy hay structural sharing, phép đo cần đúng **cùng hợp đồng dữ liệu** và gần workload thực:

| Phép đo | Ý nghĩa |
|---|---|
| **Update latency** | Một thay đổi/batch tốn bao nhiêu thời gian? |
| **Read latency** | Tìm key/truy cập index và duyệt tuần tự nhanh không? |
| **Allocation rate** | Mỗi giây cấp phát bao nhiêu byte? |
| **Live/retained heap** | Giữ \(m\) root chiếm bao nhiêu dữ liệu còn reachable? |
| **Peak heap** | Có giai đoạn đồng thời giữ bản cũ và bản mới rất lớn không? |
| **GC pause/CPU** | Garbage collector phải xử lý bao nhiêu node? |
| **Undo/redo/diff cost** | Thao tác tận dụng version history được lợi bao nhiêu? |
| **CAS contention** | Nhiều writer có gây retry và allocation ứng viên bị bỏ không? |

### Kịch bản A: chỉ giữ bản mới nhất

Tạo \(m\) update, sau mỗi update bỏ root trước. Các node cũ không được chia sẻ bởi root mới có thể hết reachable và được GC. **Chi phí live heap** khác trường hợp giữ mọi phiên bản, dù tổng allocation vẫn có thể cao.

### Kịch bản B: giữ toàn bộ lịch sử

Giữ tất cả \(m\) root cùng sống rồi đo retained heap, không chỉ thời gian cập nhật. Đây là nơi chia sẻ cấu trúc thường có lợi rõ nhất nếu mỗi update đổi ít dữ liệu.

### Công cụ và kỷ luật đo

- Dùng **JMH** cho microbenchmark có warm-up, tránh kết luận từ một lần `System.nanoTime()`.
- Dùng **JFR/GC profiler/heap dump** cho allocation, retained size, GC.
- Thử nhiều \(n,m,k\), tỷ lệ đọc–ghi, phân phối key và mức contention.
- Buộc benchmark **sử dụng kết quả** để tránh JIT loại bỏ phép tính không quan sát.
- So sánh những implementation **cùng ngữ nghĩa snapshot và bất biến**, không so một bản mutable làm lộ alias với một bản bảo vệ đầy đủ rồi quy mọi chênh lệch cho structural sharing.

Đừng suy kích thước byte của node chỉ bằng số field: object header, padding, compressed references và layout JVM có thể khác nhau.

## 35. Case study: cấu hình ứng dụng nhiều phiên bản

Một hệ thống cần:

1. Mỗi request đọc cấu hình **ổn định trong suốt thời gian xử lý**.
2. Admin cập nhật một key mà không sửa dữ liệu request cũ đang đọc.
3. Giữ một số revision để rollback.
4. Không giữ vô hạn revision trong RAM.

Thiết kế có thể là:

~~~text
Admin nhận root v12
    -> tạo v13 bằng hàm update thuần
    -> validate invariant của v13
    -> công bố v13 bằng AtomicReference
    -> lưu v13 vào history theo policy đã giới hạn

Request R1 đã giữ root v12 -> đọc nhất quán theo v12.
Request R2 bắt đầu sau công bố -> nhận root v13.
~~~

### Mô hình revision

Đoạn dưới dùng `PersistentTreeDemo` của mục 10; `initial` được khởi tạo như trong mục 26:

~~~java
record ConfigVersion(long number, PersistentTreeDemo.Node root) {}

java.util.concurrent.atomic.AtomicReference<ConfigVersion> published =
    new java.util.concurrent.atomic.AtomicReference<>(
        new ConfigVersion(12L, initial)
    );

ConfigVersion snapshot = published.get();

published.updateAndGet(previous -> new ConfigVersion(
    Math.addExact(previous.number(), 1L),
    PersistentTreeDemo.put(
        previous.root(), 5, "new-config"
    )
));

System.out.println(
    PersistentTreeDemo.get(snapshot.root(), 5)
); // Đọc giá trị thuộc revision 12.
~~~

Ví dụ giả định các kiểu nằm cùng package hoặc phạm vi truy cập thích hợp.

### Những ràng buộc cần thêm trong production

- **Đọc root một lần ở đầu request.** Nếu gọi `published.get()` trước từng field, có thể đọc hai field từ hai revision khác nhau.
- **Validate trước khi publish**, không để lộ cấu trúc đang dựng dở.
- **Định nghĩa conflict policy** khi hai admin cập nhật cùng key.
- **Giới hạn retention** và xác định tác vụ nào được ghim snapshot.
- **Đồng bộ published + history** nếu cần một trạng thái giao dịch nhất quán giữa cả hai: hai container riêng không tự thành một transaction.
- **Lưu bền vững** nếu cần sống qua restart; công bố root trong RAM không tự cập nhật DB/disk.
- **Theo dõi failed CAS/retry**, vì contention có thể tạo nhiều root ứng viên không được công bố.

Một snapshot bất biến đơn tiến trình không thay thế cơ chế nhất quán **phân tán**, audit hoặc transaction trên tài nguyên bên ngoài.

## 36. Ví dụ tính toán: 10.000 phiên bản

Giả sử một cây cân bằng lý tưởng có khoảng \(n=65\,536\) node, mỗi cập nhật thay một khóa. Chiều cao nhị phân xấp xỉ:

\[
h\approx\log_2(65\,536)=16.
\]

Giữ \(m=10\,000\) phiên bản cập nhật bên cạnh phiên bản gốc:

**Full copy mỗi lần:**

\[
\text{số node sao chép xấp xỉ }
65\,536\times10\,000
=655\,360\,000.
\]

**Path copying mỗi lần:**

\[
\text{node mới xấp xỉ }
16\times10\,000=160\,000,
\]

cộng khoảng 65.536 node ban đầu và 10.001 root/metadata.

Các số này **lý tưởng hóa**: chưa tính balancing, kích thước payload, metadata, node arrays, cùng-key update, phiên bản bị loại hoặc GC. Chúng minh họa **độ chênh cấp phát**, không phải một dự báo bộ nhớ byte chính xác.

### Khi kết luận có thể đảo ngược

Với 200 phần tử, chỉ giữ 2 phiên bản và phải đọc tuần tự hàng triệu lần, một mảng liền bộ nhớ hoặc `ArrayList` kèm một lần copy **có thể dễ đọc và nhanh hơn** nhiều node persistent.

**Đơn giản và tính cục bộ dữ liệu cũng là lợi ích đáng đo**, không nên tối ưu cho nhiều phiên bản mà ứng dụng không hề cần.

## 37. Ma trận đánh đổi

| Mục tiêu | Full copy | Persistent structural sharing |
|---|---|---|
| Cài đặt dễ hiểu | Thường đơn giản | Cần cấu trúc/thuật toán phù hợp |
| Cập nhật một key ở cấu trúc lớn | Có thể \(O(n)\) | Có thể \(O(\log n)\) với cây cân bằng |
| Giữ nhiều phiên bản gần giống nhau | Tốn nhiều bản sao | Thường tiết kiệm node |
| Truy cập tuần tự | Mảng/list có thể có cache locality tốt | Có thể nhiều indirection |
| Truy cập index | Mảng \(O(1)\) | Tùy cấu trúc, vector dạng trie thường nông |
| Số object nhỏ | Có thể ít object nếu dùng mảng | Có thể nhiều node và metadata |
| Snapshot giữa reader | An toàn nếu copy và payload ổn định | Thuận lợi với node bất biến và safe publication |
| Undo/redo | Giữ nhiều bản copy | Giữ root và chia sẻ nhánh |
| Bulk update lớn | Build/copy một lần có thể tốt | Cần batch/transient để tránh copy nhiều lần |
| Quản lý bộ nhớ | Dễ ước lượng theo bản sao | Phụ thuộc DAG, lịch sử và payload |

**Sự đơn giản cũng là tài nguyên.** Một implementation ít lỗi, đủ nhanh và dễ kiểm thử có thể đáng chọn hơn một cấu trúc persistent phức tạp nhưng không tạo lợi ích thực tế.

## 38. Kiểm thử thuộc tính của phiên bản bất biến

Với phép:

\[
v_1=\operatorname{update}(v_0,k,x),
\]

ta muốn:

1. **Old version preservation:** `get(v0,k)` không đổi sau update.
2. **New value correctness:** `get(v1,k)==x` khi update hợp lệ.
3. **Other keys preserved:** với `j != k`, `get(v1,j)==get(v0,j)`.
4. **Repeatability:** cùng input và update cho cùng kết quả logic.
5. **No-op update:** cập nhật bằng giá trị đang có giữ nguyên kết quả.
6. **Structural sharing (implementation-specific):** nhánh không đổi có thể giữ reference cũ.

~~~java
// Đặt trong PersistentTreeDemo, dùng Node/put/get ở mục 10.
static void verifyUpdate() {
    Node oldRoot = put(
        put(put(null, 10, "A"), 5, "B"),
        15, "C"
    );

    Node newRoot = put(oldRoot, 5, "B2");

    assert get(oldRoot, 5).orElseThrow().equals("B");
    assert get(newRoot, 5).orElseThrow().equals("B2");
    assert get(oldRoot, 15).equals(get(newRoot, 15));
    assert oldRoot.right() == newRoot.right();
    assert oldRoot.left() != newRoot.left();
    assert put(newRoot, 5, "B2") == newRoot;
}
~~~

Hai phép kiểm `==` trong ví dụ là cam kết của **implementation path-copying do ta kiểm soát**, không phải luật bắt mọi thư viện persistent phải chia sẻ cùng hình thức.

### Property-based testing nhiều phiên bản

Sinh một chuỗi update \((k_1,x_1),\ldots,(k_m,x_m)\), giữ mọi root:

~~~text
v0
v1 = put(v0, k1, x1)
v2 = put(v1, k2, x2)
...
vm = put(vm-1, km, xm)
~~~

Với từng \(v_i\), so nội dung với một **reference model** độc lập, chẳng hạn `HashMap` được copy và cập nhật ở mỗi bước. Đừng dùng chính `put` làm cả implementation lẫn oracle.

Sinh cả:

- Cây rỗng, một key, nhiều key, key mới.
- Cập nhật cùng key nhiều lần.
- Cập nhật không thay đổi giá trị.
- Khóa âm/dương và min/max `int`.
- Dãy khóa đã sắp tăng gây cây demo không cân bằng.
- Payload mutable bị cố tình thay đổi để kiểm ranh giới invariant.

## 39. Kiểm thử bộ nhớ khác kiểm thử giá trị

Property test xác nhận dữ liệu đúng **không chứng minh cấu trúc tiết kiệm bộ nhớ**.

Để kiểm retention:

1. Giữ \(m\) root, đo live heap sau giai đoạn chạy ổn định.
2. Chỉ giữ root mới nhất, để các bản cũ hết reachable theo thiết kế và đo lại.
3. So có/không có undo history.
4. Thử cache/request giữ snapshot lâu.
5. Đo allocation rate, GC hoạt động và peak heap.
6. Đưa payload lớn vào workload, không chỉ node chứa số nguyên nhỏ.

Không dựa vào một phép `System.gc()` và một số đo đơn lẻ để kết luận leak: GC không có hợp đồng thu hồi ngay đúng thời điểm gọi.

**Kiểm thử semantics** và **profiling tài nguyên** bổ sung cho nhau; cần cả hai khi đưa persistent structures vào hệ thống lớn.

## 40. Những phản mẫu phổ biến

| Phản mẫu | Nguy cơ | Cách cải thiện |
|---|---|---|
| `old=current` rồi mutate `current` | Alias, không phải snapshot | Copy hoặc version bất biến |
| Giữ mọi root vô hạn | Retained graph tăng | Bounded history, eviction, giám sát |
| Coi record tự làm list/array bất biến | Mutable components vẫn đổi | Value objects, defensive/deep copy |
| Coi `unmodifiableList` như snapshot | View thấy backing list đổi | `List.copyOf` hoặc persistent structure |
| Giữ `subList` bé của list khổng lồ | View có thể giữ backing array | Snapshot tách rời khi cần |
| Tuyên bố mọi persistent update \(O(1)\) | Phụ thuộc cấu trúc và thao tác | Phân tích \(h,k,n\) |
| Coi BST không cân bằng luôn \(O(\log n)\) | Có thể suy biến | Cân bằng nếu cần |
| Key mutable trong map | Hash/equality có thể thay đổi | Key bất biến, hash ổn định |
| Sửa node shared tại chỗ | Phá version cũ | Path copying |
| I/O trong callback CAS | Hàm có thể bị gọi nhiều lần | Tách effect và idempotency |
| Coi undo RAM là rollback thanh toán | I/O bên ngoài không tự đảo | Transaction/compensation |
| Coi ít node hơn là luôn nhanh hơn | Cache miss, GC, boxing | Benchmark workload thực |
| Chỉ đo update latency | Bỏ sót retained heap | Đo allocation và live memory |
| Deep-copy mọi payload đã bất biến | Mất lợi ích chia sẻ | Tận dụng value object an toàn |
| Coi Stream lười là snapshot version | Single-use, không giữ persistent state | Tách laziness khỏi persistence |

## 41. Bài tập vận dụng

**Bài 1 — Persistent nghĩa là gì?** Vì sao persistent data structure không đồng nghĩa với lưu dữ liệu xuống file/database? Nêu trường hợp chỉ dùng RAM.

**Bài 2 — Alias.** Với `List<String> old = current; current.set(0,"X");`, `old` có còn là phiên bản cũ không? Vì sao?

**Bài 3 — Full copy.** Một danh sách có \(n\) phần tử, mỗi update giữ bản cũ và làm `new ArrayList<>(previous)`. Ước lượng số ô tham chiếu giữ lại sau \(m\) bản sao.

**Bài 4 — Cons list.** Cho `v1=[A]`, `v2=prepend(B,v1)`, `v3=prepend(C,v1)`. Vẽ các node và chỉ ra phần được chia sẻ. Vì sao prepend là \(O(1)\)?

**Bài 5 — Append.** Vì sao append vào cuối danh sách liên kết bất biến đơn có thể cần sao chép \(O(n)\) node dù prepend chỉ \(O(1)\)?

**Bài 6 — Path copying.** Cây BST có root `10`, trái `5`, phải `15`. Khi đổi value của `5`, những node nào được tạo lại, node nào dùng chung?

**Bài 7 — Cây suy biến.** Insert khóa 1..100.000 theo thứ tự tăng vào BST không cân bằng. Chiều cao và chi phí put có thể lên tới bậc nào?

**Bài 8 — Bộ nhớ phiên bản.** Với \(n=1\,000\,000\), \(m=1\,000\), \(h=20\), so ước lượng số node full copy và path copying khi giữ mọi phiên bản.

**Bài 9 — Persistent vector.** Vì sao branching factor 32 tạo cây thường nông hơn cây nhị phân? Sao chép một node mảng 32 tham chiếu tốn gì?

**Bài 10 — Copy và view.** Phân biệt `Collections.unmodifiableList(source)` với `List.copyOf(source)` khi nguồn mutable thay đổi.

**Bài 11 — subList retention.** Vì sao giữ sublist một phần tử của `ArrayList` rất lớn có thể giữ nhiều bộ nhớ? Cách tách?

**Bài 12 — Bất biến sâu.** `record Snapshot(List<StringBuilder> values)` có an toàn để chia sẻ giữa nhiều version không? `List.copyOf` đã đủ chưa?

**Bài 13 — GC roots.** Nếu xóa root `v0` khỏi history, mọi node của `v0` có bị thu hồi ngay không? Những trường hợp nào khiến chúng vẫn sống?

**Bài 14 — Undo/redo.** Ứng dụng cần tối đa 50 lần undo và có request giữ snapshot lâu. Hãy đề xuất retention policy.

**Bài 15 — CAS.** Vì sao `AtomicReference.updateAndGet(root -> put(root,...))` phù hợp với update thuần nhưng không nên đặt lệnh thanh toán trong callback?

**Bài 16 — Snapshot request.** Vì sao request cần đọc hai field từ một revision nên lấy root một lần thay vì `published.get()` riêng trước mỗi field?

**Bài 17 — Lazy vs persistent.** `source.stream().map(f)` có tự tạo một cấu trúc persistent với nhiều version sau khi `map` không?

**Bài 18 — Builder.** Khi nhập một triệu record và chỉ cần kết quả cuối, tại sao builder mutable cục bộ có thể hợp lý hơn việc tạo một triệu version trung gian?

**Bài 19 — Diff bằng identity.** Khi `oldSubtree==newSubtree` trên cây path-copy bất biến, biết gì? Khi khác reference có suy ra dữ liệu khác không?

**Bài 20 — Benchmark.** Thiết kế hai benchmark full copy vs structural sharing: một chỉ giữ latest root, một giữ mọi root. Liệt kê bốn phép đo.

### Gợi ý đáp án

1. Persistent chỉ yêu cầu version cũ còn đọc được sau update; có thể giữ nhiều root trong RAM mà không ghi bền vững.
2. Không. `old` và `current` chỉ là hai alias trỏ cùng object, sửa qua một tên tác động lên cả hai.
3. Xấp xỉ \(O(mn)\) ô tham chiếu của các bản sao được giữ, cộng dữ liệu ban đầu; số byte phụ thuộc implementation.
4. `v2=[B]->v1=[A]` và `v3=[C]->v1=[A]` dùng chung tail `v1`. Prepend chỉ tạo một node và trỏ đến tail cũ.
5. Vì không được sửa `tail` của node cũ; muốn nối cuối phải dựng lại đường liên kết từ đầu tới cuối hoặc chọn cấu trúc khác.
6. Tạo node mới cho `5` và root `10`; dùng lại node `15`.
7. \(h=O(n)\), put ở cuối có thể \(O(n)\), đệ quy sâu còn có nguy cơ stack overflow.
8. Full copy có khoảng \(10^9\) node/ô bản sao; path copying khoảng \(10^6+1000\times20=1\,020\,000\) node phân biệt theo mô hình, chưa tính metadata/payload.
9. \(\log_{32} n\) thường nhỏ hơn \(\log_2 n\); copy node mảng có thể phải sao chép tới 32 reference một tầng.
10. `unmodifiableList` là view phản ánh mutation của backing list; `List.copyOf` snapshot cấu trúc nguồn mutable. Cả hai đều không deep-copy phần tử.
11. Sublist có thể giữ backing list/array lớn. Khi cần độc lập, tạo `List.copyOf(sublist)` và bỏ view.
12. Không. `StringBuilder` vẫn mutable; `List.copyOf` chỉ bảo vệ cấu trúc, cần snapshot mỗi phần tử thành `String` hoặc deep immutable object.
13. Không ngay. Node còn sống nếu reachable qua root khác, cache, closure hoặc request; GC thu hồi theo lịch khi đủ điều kiện.
14. Giữ bounded history 50 root cho undo, quản lý riêng snapshot request đang ghim, theo dõi live heap và thời gian tồn tại của request.
15. CAS có thể retry/gọi callback nhiều lần. Update thuần tính lại root an toàn, thanh toán có thể bị lặp dù chỉ một CAS thành công.
16. Gọi `get()` nhiều lần có thể đọc hai revision khác nhau nếu writer công bố giữa chừng; giữ một root để đọc nhất quán.
17. Không. Stream là pipeline lười, thường dùng một lần và không cam kết lưu giữ các version/structural sharing.
18. Builder mutable cục bộ có thể tạo kết quả một lần, tránh cấp phát những cấu trúc trung gian không cần giữ, rồi freeze an toàn.
19. Cùng reference trên node bất biến nghĩa là cùng nội dung nhánh; khác reference **không** chứng minh khác giá trị vì có thể là hai copy giống nhau.
20. So hai policy với cùng input/update, đo update latency, read latency, allocation rate, retained/peak heap, GC, throughput và contention.

## 42. Checklist chọn chiến lược phiên bản dữ liệu

1. **Yêu cầu:** Có thật sự cần đọc nhiều phiên bản cùng lúc, hay chỉ cần bản mới nhất?
2. **Thao tác chính:** Prepend, append, point update, bulk update, tìm kiếm hay duyệt tuần tự?
3. **Cấu trúc:** Linked list, balanced tree, trie/vector hay mảng liền phù hợp?
4. **Độ phức tạp:** Đã nói rõ \(n,h,k,m\) thay vì tuyên bố mọi update là \(O(1)\) chưa?
5. **Bất biến sâu:** Node, key và payload được dùng chung có thật sự không thể bị sửa qua alias không?
6. **Snapshot:** Có đang nhầm alias, `unmodifiableList` hoặc `subList` với snapshot độc lập không?
7. **Ownership:** Ai tạo root, ai được giữ root cũ và khi nào release?
8. **Retention:** Có giới hạn undo/cache/snapshot theo số phiên bản hoặc ngân sách byte?
9. **GC:** Biết root nào giữ retained graph và mức allocation/peak heap ra sao chưa?
10. **Concurrency:** Root được safe-publication, reader có giữ snapshot nhất quán không?
11. **CAS retry:** Callback cập nhật có thuần và an toàn khi chạy lại không?
12. **Nghiệp vụ:** Có nhầm structural sharing với transaction, merge conflict hoặc rollback I/O không?
13. **Lazy:** Stream/closure có giữ nguồn hay tài nguyên quá lâu không?
14. **Batch:** Có thể dùng builder/transient rồi freeze đúng ownership không?
15. **Diff:** Có thể tận dụng nhánh shared nhưng không xem `==` là hợp đồng giá trị cho mọi cấu trúc không?
16. **Hiệu năng:** Đã đo update, read, allocation, retained heap, GC và locality trên workload thực?
17. **Độ đơn giản:** Một bản copy \(O(n)\) nhỏ và hiếm có dễ bảo trì hơn không?
18. **Kiểm thử:** Phiên bản cũ, phiên bản mới, nhánh không đổi, update no-op và các trường hợp biên đều đúng?

**Tổng kết:** **Structural sharing** cho phép nhiều phiên bản dữ liệu bất biến dùng chung những node không đổi, tránh sao chép toàn bộ ở mỗi cập nhật. Với danh sách liên kết bất biến, `prepend` có thể dùng lại toàn bộ tail trong \(O(1)\); với cây được cân bằng, path copying có thể chỉ tạo khoảng \(O(\log n)\) node mỗi cập nhật điểm; persistent vector/map tận dụng cây phân nhánh rộng và hash trie để chia sẻ ở quy mô lớn. **Tuy nhiên, mỗi root còn sống có thể giữ cả đồ thị node và payload lớn**, khiến retained memory, allocation, cache locality và GC phải được quản lý. Hiểu vòng đời phiên bản, giới hạn lịch sử, bảo vệ bất biến sâu và đo đúng workload mới biến persistent structures thành lựa chọn hiệu quả — thay vì chỉ đổi mutation thành nhiều bản sao tốn tài nguyên.
