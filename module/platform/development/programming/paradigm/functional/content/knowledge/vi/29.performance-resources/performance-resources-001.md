# Đánh đổi giữa dữ liệu bất biến, sao chép và thay đổi cục bộ

Lập trình hàm đề cao **dữ liệu bất biến** (*immutable data*) vì một giá trị không thay đổi sau khi được tạo giúp suy luận, hợp thành và chia sẻ dữ liệu an toàn hơn. Tuy nhiên, trên một máy tính thật, mỗi phiên bản dữ liệu đều có chi phí: **bộ nhớ, cấp phát đối tượng, truy cập cache, sao chép, thu gom rác và thời gian CPU**. Nếu một chương trình tạo bản sao toàn bộ danh sách cho từng phần tử, chi phí có thể vượt xa một thuật toán tương đương dùng bộ đệm mutable cục bộ.

Vấn đề thiết kế không phải lựa chọn cực đoan giữa “mọi thứ đều bất biến” và “mọi thứ đều thay đổi được”. Câu hỏi hữu ích hơn là:

> **Điều gì cần bất biến ở ranh giới quan sát của chương trình, điều gì có thể thay đổi tạm thời bên trong một phép tính, và chi phí của từng lựa chọn được đo bằng cách nào?**

Ví dụ: một dịch vụ nhận danh sách giao dịch và tạo báo cáo tổng tiền. Ta có thể sao chép cả danh sách mỗi lần cộng một dòng, hoặc tích lũy kết quả trong một biến/bộ chứa **chỉ tồn tại trong lời gọi**, sau đó trả một **đối tượng kết quả bất biến**. Cả hai có thể đưa ra cùng một kết quả cho bên gọi, nhưng đặc tính hiệu năng khác nhau rất nhiều.

Bài này thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**. Ta tập trung vào đánh đổi giữa **immutability, copy, copy-on-write, structural sharing và local mutation**; kết nối chúng với **pure function, aliasing, persistent data structures, concurrency, GC, cache locality và benchmark**. Các ví dụ chủ yếu dùng **Java 17**, có nhắc đến Java Stream API và mô hình hiệu ứng của một chương trình hướng đối tượng.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt **bất biến của liên kết tham chiếu**, **bất biến nông**, **bất biến sâu** và **bất biến quan sát được**.
2. Nhận diện lỗi **aliasing** khi hai vị trí cùng trỏ tới một đối tượng mutable, kể cả khi trường tham chiếu được đánh dấu `final`.
3. So sánh `List.copyOf`, `Collections.unmodifiableList`, `new ArrayList<>(...)`, `Stream.toList()` và `Collectors.toList()` theo hợp đồng thực tế.
4. Giải thích **defensive copy**, **copy-on-write** và **structural sharing**; biết khi nào mỗi cách thích hợp.
5. Tính bậc độ phức tạp của việc **sao chép toàn bộ lặp lại** so với **tích lũy cục bộ một lần** và persistent data structures.
6. Tổ chức **thay đổi cục bộ không bị lộ** bên trong một hàm nhưng vẫn bảo toàn giao diện bất biến, dễ kiểm thử.
7. Phân biệt **thread safety** với **immutability**; nhận diện việc chia sẻ snapshot và công bố đối tượng an toàn.
8. Đánh giá chi phí bộ nhớ, allocation rate, GC, locality, boxing và cách biểu diễn dữ liệu trên JVM.
9. Thiết kế benchmark đáng tin cậy bằng **JMH**, không suy kết luận hiệu năng từ một phép đo đơn lẻ.
10. Lựa chọn chiến lược phù hợp với các mục tiêu **độ trễ, throughput, bộ nhớ, độ rõ ràng và độ an toàn**.

## 1. Định nghĩa trước khi tối ưu: “bất biến” là bất biến điều gì?

Trong Java, một biến `final` không được gán lại sau khi đã khởi tạo, nhưng đối tượng mà biến trỏ tới **có thể vẫn thay đổi**.

```java
import java.util.ArrayList;
import java.util.List;

class FinalReference {
    public static void main(String[] args) {
        final List<String> names = new ArrayList<>();
        names.add("An");
        names.add("Bình");

        // names = new ArrayList<>(); // Không biên dịch.
        System.out.println(names); // [An, Bình]
    }
}
```

Ở đây **liên kết tên `names` tới một danh sách** là cố định, còn chính danh sách vẫn mutable. Đây không phải bất biến dữ liệu theo nghĩa lập trình hàm.

### 1.1. Ba lớp bất biến

| Khái niệm | Điều được bảo đảm | Điều không được tự suy ra |
| --- | --- | --- |
| **Tham chiếu `final`** | Không gán lại field/biến sau khởi tạo theo quy tắc Java | Đối tượng được tham chiếu không đổi |
| **Bất biến nông (*shallow*)** | Không thay cấu trúc/field ở cấp đối tượng bao ngoài | Các đối tượng con có thể vẫn mutable |
| **Bất biến sâu (*deep*)** | Không có thay đổi quan sát được xuyên qua toàn bộ các thành phần được chia sẻ theo hợp đồng | Bất kỳ reference thông qua hệ thống bên ngoài cũng hoàn toàn không tác động tới I/O |

Ví dụ:

```java
import java.util.List;

record Item(String id, int quantity) {}

record Report(List<Item> items) {
    Report {
        items = List.copyOf(items);
    }
}
```

`Report` sao chép phòng vệ danh sách, `Item` chứa `String` và `int` nên không có mutable child trong mô hình ví dụ. Đối tượng này dễ được xem như **value object bất biến theo dữ liệu công khai**, miễn là `id` có hợp đồng hợp lệ. Nhưng nếu `Item` chứa `StringBuilder` hoặc `byte[]`, `List.copyOf` **không tự sao chép sâu** các giá trị bên trong.

### 1.2. Bất biến quan sát được (*observational immutability*)

Một implementation có thể dùng biến đếm, mảng đệm, `ArrayList` hoặc `HashMap` mutable bên trong, miễn là chúng **không bị chia sẻ ra ngoài trong thời gian đang sửa** và kết quả công khai không thay đổi sau khi được trả.

```text
Input bất biến
      |
      v
  Hàm xử lý
      |
      +-- mutable buffer cục bộ (chỉ hàm sở hữu)
      |      |
      |      +-- thêm / cập nhật / gộp tạm thời
      |
      v
 Snapshot bất biến được trả
```

Đây là cách cân bằng phổ biến trên JVM: **bảo vệ ranh giới quan sát được**, không bắt buộc loại bỏ mọi phép gán bên trong thuật toán. Tuy nhiên, không phải cứ “cục bộ” là tự động pure: nếu callback gọi API, sửa tham số đầu vào, truy cập static mutable state hoặc trả lại mutable alias, tác dụng phụ vẫn có thể lọt ra ngoài.

## 2. Aliasing: nguồn gốc của nhiều lỗi “không hề sửa dữ liệu”

*Aliasing* xảy ra khi nhiều biến/thành phần cùng tham chiếu đến **cùng đối tượng**. Sửa qua một alias có thể được quan sát qua alias khác.

```java
import java.util.ArrayList;
import java.util.List;

class AliasExample {
    public static void main(String[] args) {
        List<String> original =
            new ArrayList<>(List.of("A", "B"));

        List<String> alias = original;
        alias.add("C");

        System.out.println(original); // [A, B, C]
    }
}
```

Không cần đa luồng mới xảy ra lỗi. Chỉ cần hai phần code tin rằng mình có quyền độc lập với cùng một danh sách.

### 2.1. “Tạo wrapper không sửa được” có thể vẫn quan sát thay đổi

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

class UnmodifiableView {
    public static void main(String[] args) {
        List<String> base = new ArrayList<>(List.of("A"));
        List<String> view = Collections.unmodifiableList(base);

        // view.add("B"); // UnsupportedOperationException.
        base.add("B");

        System.out.println(view); // [A, B]
    }
}
```

`Collections.unmodifiableList(base)` trả **một view không cho phép sửa thông qua chính view**. Nó không tạo snapshot riêng; thay đổi từ alias `base` vẫn hiển thị. Do đó, một wrapper “unmodifiable” **không đủ để bảo đảm bất biến theo thời gian** nếu backing collection còn được nơi khác sửa.

### 2.2. Snapshot phòng vệ

```java
import java.util.ArrayList;
import java.util.List;

class DefensiveSnapshot {
    public static void main(String[] args) {
        List<String> base = new ArrayList<>(List.of("A"));
        List<String> snapshot = List.copyOf(base);

        base.add("B");

        System.out.println(snapshot); // [A]
        // snapshot.add("C"); // UnsupportedOperationException.
    }
}
```

`List.copyOf` tạo **danh sách không cho sửa** và không phản ánh thay đổi cấu trúc tiếp theo của danh sách nguồn mutable. Nó cũng từ chối phần tử `null`. JDK **có quyền tái sử dụng** một danh sách nguồn đã là loại unmodifiable phù hợp, vì vậy không nên giả định luôn có bản sao mới hoặc luôn có allocation.

## 3. Phân biệt các API sao chép và danh sách không sửa được

Cùng trả về một `List<T>` nhưng các API có hợp đồng khác nhau:

| API | Có thể sửa danh sách kết quả? | Có tạo snapshot cấu trúc độc lập? | Ghi chú |
| --- | --- | --- | --- |
| `new ArrayList<>(source)` | Có | Có, sao chép phần tử theo tham chiếu | Copy nông, hợp lý khi cần thao tác mutable |
| `List.copyOf(source)` | Không | Không phản ánh mutation cấu trúc của nguồn mutable | Từ chối `null`, có thể tái sử dụng nguồn unmodifiable |
| `Collections.unmodifiableList(source)` | Không qua view | **Không**, thường là view của nguồn | Nguồn mutable thay đổi thì view thấy |
| `source.stream().toList()` (Java 16+) | Không | Trả danh sách kết quả của Stream tại thời điểm tiêu thụ | `Stream.toList()` cho phép phần tử `null`; không bảo đảm deep immutable |
| `source.stream().collect(Collectors.toList())` | Không có cam kết mutability cụ thể | Thu dữ liệu từ Stream vào danh sách kết quả | Không cam kết implementation, thread safety hay serialization |
| `Collectors.toUnmodifiableList()` | Không | Danh sách kết quả unmodifiable | Không chấp nhận phần tử `null` |

**Lưu ý:** không thể từ một API `List<T>` mà suy ra kết quả **bất biến sâu**. Các API liệt kê ở trên chủ yếu nói về **khả năng sửa cấu trúc danh sách**, không tự sao chép các object con.

### 3.1. Một minh họa so sánh trong cùng chương trình

```java
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.stream.Collectors;

class ListChoices {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));

        List<String> mutableCopy = new ArrayList<>(source);
        List<String> immutableSnapshot = List.copyOf(source);
        List<String> liveView = Collections.unmodifiableList(source);
        List<String> streamResult = source.stream().toList();
        List<String> collectorResult =
            source.stream().collect(Collectors.toList());

        source.add("B");
        mutableCopy.add("local");

        System.out.println(source);           // [A, B]
        System.out.println(mutableCopy);      // [A, local]
        System.out.println(immutableSnapshot); // [A]
        System.out.println(liveView);         // [A, B]
        System.out.println(streamResult);     // [A]

        // collectorResult chứa dữ liệu tại thời điểm collect,
        // không bị source.add("B") tự động cập nhật.
        System.out.println(collectorResult);  // [A]
    }
}
```

Kiểm thử việc sửa được hay không phải dựa trên **hợp đồng API**, không trên implementation tình cờ thấy ở một phiên bản JDK. Ví dụ `Collectors.toList()` có thể trả `ArrayList` trong một runtime, nhưng tài liệu không hứa lúc nào cũng như vậy; nếu cần một `ArrayList` mutable, hãy chủ động dùng `toCollection(ArrayList::new)` hoặc `new ArrayList<>(...)`.

### 3.2. Copy nông và phần tử mutable

```java
import java.util.ArrayList;
import java.util.List;

class MutableNode {
    String label;

    MutableNode(String label) {
        this.label = label;
    }
}

class ShallowCopy {
    public static void main(String[] args) {
        MutableNode item = new MutableNode("A");
        List<MutableNode> source = new ArrayList<>(List.of(item));
        List<MutableNode> snapshot = List.copyOf(source);

        item.label = "B";

        System.out.println(snapshot.get(0).label); // B
    }
}
```

`List.copyOf` tách cấu trúc danh sách nhưng **giữ nguyên reference tới `MutableNode`**. Nếu muốn giá trị bất biến sâu, hãy:

- Dùng các đối tượng con đã bất biến, chẳng hạn record chỉ chứa `String`, primitive hoặc kiểu bất biến khác.
- Sao chép phòng vệ từng đối tượng con khi tạo snapshot nếu việc sao chép có định nghĩa rõ.
- Tránh lộ reference mutable từ getter hoặc method trả dữ liệu.
- Xác định **độ sâu bất biến cần thiết** từ hợp đồng, không mặc định deep-copy toàn bộ object graph.

## 4. Record không tự tạo bất biến sâu

Một Java `record` tạo các thành phần `private final`, accessor và các phương thức giá trị cơ bản, nhưng **không tự sao chép** mảng, danh sách hoặc đối tượng mutable được đưa vào.

### 4.1. Record chứa `List`

```java
import java.util.List;
import java.util.Objects;

record Team(String name, List<String> members) {
    Team {
        Objects.requireNonNull(name, "name");
        members = List.copyOf(members);
    }
}
```

Vì phần tử là `String` bất biến, `List.copyOf` đủ để bảo vệ cấu trúc danh sách trong mô hình này. Constructor compact thực hiện defensive snapshot trước khi gán field của record.

**Không đúng** nếu viết:

```java
// record Team(String name, List<String> members) {}
```

rồi tin rằng record đã tự ngăn nơi gọi sửa `members`.

### 4.2. Record chứa mảng: copy cả đầu vào lẫn đầu ra

```java
import java.util.Arrays;
import java.util.Objects;

record BinaryPayload(byte[] bytes) {
    BinaryPayload {
        bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }

    int size() {
        return bytes.length;
    }
}

class PayloadExample {
    public static void main(String[] args) {
        byte[] source = {1, 2, 3};
        BinaryPayload payload = new BinaryPayload(source);
        source[0] = 99;

        byte[] exposed = payload.bytes();
        exposed[1] = 88;

        System.out.println(payload.bytes()[0]); // 1
        System.out.println(payload.bytes()[1]); // 2
        System.out.println(payload.size());     // 3
    }
}
```

Sao chép ở constructor ngăn nơi gọi tiếp tục sửa buffer bên trong. Sao chép ở accessor ngăn nơi gọi sửa buffer nội bộ qua reference lấy được. **Đổi lại:** mỗi lần gọi `bytes()` cấp phát một mảng bản sao dài theo số byte; với payload lớn và getter được gọi nhiều, chi phí đáng kể.

Một đặc điểm khác cần biết: `record` tự sinh `equals`/`hashCode` dựa trên các component. Với component `byte[]`, semantics so sánh của array **không phải so từng byte theo nội dung** như `Arrays.equals`. Nếu domain đòi value equality theo nội dung mảng, cần tự định nghĩa `equals` và `hashCode` nhất quán, hoặc chọn kiểu biểu diễn khác có semantics phù hợp. Sao chép phòng vệ **không tự sửa** ngữ nghĩa so sánh của mảng.

### 4.3. Copy sâu có chi phí và ý nghĩa riêng

Với cấu trúc lồng nhau như `List<List<MutableNode>>`, “deep copy” cần định nghĩa **những lớp nào được sao chép và những alias nào phải được giữ/không giữ**. Với đồ thị có chu trình hoặc những đối tượng đại diện tài nguyên (socket, connection, lock), deep copy toàn bộ thường không có ý nghĩa.

Định nghĩa domain bằng **value object bất biến ở cấp thành phần** có thể hiệu quả và đáng tin cậy hơn việc tạo một bộ sao chép đồ thị tổng quát.

## 5. Mô hình chi phí: tạo bản sao không hề miễn phí

Giả sử một danh sách có \(n\) phần tử và ta muốn tạo danh sách chứa thêm một phần tử ở cuối. Với `ArrayList` thông thường:

```java
import java.util.ArrayList;
import java.util.List;

static <T> List<T> appended(List<T> original, T next) {
    List<T> result = new ArrayList<>(original);
    result.add(next);
    return List.copyOf(result);
}
```

Nếu chỉ xét độ lớn danh sách và phần tử được giữ theo **reference**, việc copy một `ArrayList` chứa \(n\) phần tử có chi phí **tuyến tính \(O(n)\)**. Sau đó `List.copyOf` có thể tạo thêm bản copy/biểu diễn unmodifiable. Tổng thời gian vẫn \(O(n)\), còn số lần cấp phát cụ thể tùy JVM/JDK.

\[
T_{\mathrm{copy}}(n) = O(n),\qquad
M_{\mathrm{copy}}(n) = O(n).
\]

Đây là **ước lượng bậc tăng trưởng** cho trường hợp copy toàn bộ danh sách chứa các reference; nó không phải số microsecond cố định và cũng không phải hợp đồng rằng một API luôn cấp phát đúng một array.

### 5.1. Tạo bản sao lặp trong vòng lặp có thể thành \(O(n^2)\)

```java
import java.util.List;
import java.util.ArrayList;

static List<Integer> inefficientRange(int count) {
    List<Integer> result = List.of();

    for (int i = 0; i < count; i++) {
        List<Integer> next = new ArrayList<>(result);
        next.add(i);
        result = List.copyOf(next);
    }

    return result;
}
```

Ở bước \(i\), chương trình sao chép khoảng \(i\) phần tử. Tổng số phần tử phải duyệt để copy xấp xỉ:

\[
0+1+2+\cdots+(n-1)
=\frac{n(n-1)}{2}
=O(n^2).
\]

Vì vậy, một vòng lặp tạo bản sao toàn bộ sau mỗi lần thêm có thể có chi phí **bậc hai** dù mỗi bước trông chỉ có hai dòng. Điều này **không chứng minh mọi cấu trúc persistent là nhanh hơn**, vì chi phí cấu trúc và hệ số hằng vẫn quan trọng; nó chỉ chỉ ra phản mẫu cụ thể với **copy toàn danh sách ở mỗi bước**.

### 5.2. Tạo một bộ đệm rồi freeze

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> efficientRange(int count) {
    if (count < 0) {
        throw new IllegalArgumentException("Negative count");
    }

    List<Integer> local = new ArrayList<>(count);
    for (int i = 0; i < count; i++) {
        local.add(i);
    }
    return List.copyOf(local);
}
```

Ở đây có **một bộ chứa mutable cục bộ**, mỗi lần `add` có chi phí trung bình amortized phù hợp và bước freeze là tuyến tính theo số phần tử. Tổng thể **\(O(n)\)** trong mô hình ArrayList với capacity hợp lý; bộ nhớ phụ là \(O(n)\) cho kết quả và các bộ đệm phục vụ xây dựng.

Điều khác biệt không nằm ở cú pháp `for` hay `Stream`. Nó nằm ở **số lần sao chép toàn bộ cấu trúc** và việc bộ chứa mutable **có bị lộ** cho bên ngoài khi đang xây dựng hay không.

## 6. Persistent data structures và structural sharing

Một **persistent data structure** là cấu trúc mà sau khi cập nhật, **phiên bản cũ vẫn dùng được**. Từ *persistent* trong ngữ cảnh này **không** có nghĩa tự động lưu xuống ổ đĩa.

Thay vì copy toàn bộ dữ liệu ở mỗi lần cập nhật, nhiều cấu trúc persistent dùng **structural sharing**: phiên bản mới chỉ tạo những nút cần đổi, còn phần lớn các nút không đổi được **chia sẻ** với phiên bản cũ.

### 6.1. Minh họa cây bất biến

Giả sử một cây tìm kiếm cân bằng gồm các nút bất biến:

```text
Phiên bản V1:

           [8]
         /     \
       [4]     [12]
      /   \    /   \
    [2]  [6] [10] [14]

Thêm khóa 11:

Phiên bản V2:

           [8']         <- nút mới
         /      \
       [4]      [12']   <- [4] được chia sẻ
               /    \
             [10']  [14] <- [14] được chia sẻ
                \
                [11]    <- nút mới
```

Ở cây bất biến có cân bằng, nếu đường đi từ gốc tới vị trí cập nhật dài khoảng \(O(\log n)\), việc tạo phiên bản mới có thể chỉ cấp phát **các nút trên đường đi đó**, thay vì \(O(n)\) phần tử. Tuy nhiên, còn chi phí tái cân bằng và các chiến lược implementation khác nhau.

### 6.2. Đánh đổi

| Thuộc tính | Copy toàn bộ danh sách | Persistent tree/vector có sharing |
| --- | --- | --- |
| Tạo phiên bản mới | Thường sao chép \(O(n)\) reference | Có thể chỉ sao chép đường đi/nút, ví dụ \(O(\log n)\) |
| Giữ phiên bản cũ | Có, nếu lưu lại bản copy | Có, chia sẻ phần cấu trúc không đổi |
| Truy cập theo chỉ số/khóa | Tùy loại collection, ArrayList truy cập chỉ số nhanh | Phụ thuộc cấu trúc: cây, trie, vector phân nhánh |
| Memory layout | Mảng liên tiếp có locality tốt | Nhiều nút/tham chiếu, có thể tăng pointer chasing |
| Giữ nhiều phiên bản | Mỗi bản copy có thể chiếm nhiều bộ nhớ | Tiết kiệm nếu có nhiều phần được chia sẻ |
| Khi bản cũ còn được giữ | Không có liên kết giữa các bản copy | Nút chung vẫn sống cho tới khi không phiên bản nào dùng |

**Không áp dụng một con số \(O(\log n)\) cho mọi persistent structure.** Persistent linked list thêm đầu có thể \(O(1)\) và chia sẻ tail; persistent balanced tree cập nhật thường \(O(\log n)\); persistent vector/trie có hệ số nhánh và chi phí khác. Phải đọc độ phức tạp và representation của loại collection cụ thể.

### 6.3. Java standard library không tự biến `List.copyOf` thành persistent vector

`List.copyOf(source)` cho một **snapshot danh sách không cho sửa**, không cung cấp API cập nhật persistent như `list.appended(x)` có structural sharing theo hợp đồng. Tương tự, `Map.copyOf` không hứa cập nhật theo path-copying.

Trong các hệ sinh thái Java có những thư viện collection persistent/immutable chuyên dụng. Nếu dùng chúng, cần đọc rõ API, chi phí iterator, cập nhật, lookup, thread safety, serializer và tương thích codebase, thay vì suy ra chỉ từ chữ “immutable”.

### 6.4. Sharing chỉ an toàn khi phần được chia sẻ không bị sửa

Nếu một nút cây được nhiều phiên bản dùng chung nhưng chứa **mảng mutable lộ ra ngoài**, một nơi gọi có thể sửa dữ liệu khiến cả phiên bản cũ và mới thay đổi. Structural sharing cần **bất biến thực sự của phần được chia sẻ** hoặc quyền sở hữu rất nghiêm ngặt.

Đây là mối quan hệ cốt lõi:

\[
\text{structural sharing an toàn}
\;\Rightarrow\;
\text{nút chia sẻ không bị mutation quan sát được}.
\]

## 7. Copy-on-write: sao chép khi ghi để bảo vệ snapshot

**Copy-on-write (COW)** là chiến lược trong đó dữ liệu có thể được **đọc qua phiên bản ổn định**, còn mỗi lần cập nhật tạo một phiên bản/cấu trúc mới hoặc sao chép phần cần cập nhật.

Trong Java, `CopyOnWriteArrayList` là ví dụ cụ thể: các thao tác thay đổi nội dung thường tạo **một mảng nền mới**; iterator quan sát một snapshot tại thời điểm nó được tạo và không phản ánh những cập nhật về sau.

```java
import java.util.Iterator;
import java.util.concurrent.CopyOnWriteArrayList;

class CopyOnWriteExample {
    public static void main(String[] args) {
        var listeners = new CopyOnWriteArrayList<String>();
        listeners.add("A");
        listeners.add("B");

        Iterator<String> snapshot = listeners.iterator();
        listeners.add("C");

        while (snapshot.hasNext()) {
            System.out.println(snapshot.next());
        }
        // A, B (không có C trong iterator snapshot).

        System.out.println(listeners); // [A, B, C]
    }
}
```

### 7.1. Khi COW hợp lý?

COW thường có lợi nếu **đọc rất nhiều, ghi rất ít**, dữ liệu không quá lớn và độc giả cần snapshot không bị ảnh hưởng bởi những lần cập nhật. Danh sách listener nhỏ, cấu hình thỉnh thoảng đổi hoặc bộ quy tắc đọc thường xuyên là những ví dụ cần xem xét.

Ngược lại, với danh sách lớn bị cập nhật liên tục, copy mảng khi mỗi lần ghi có thể gây:

- Allocation rate cao.
- Băng thông bộ nhớ tiêu hao cho copy.
- Lượng dữ liệu sống tạm lớn hơn khi iterator/snapshot cũ còn được giữ.
- Chi phí CPU không tương xứng với logic nghiệp vụ đơn giản.

**Không có quy tắc** “COW luôn nhanh hơn synchronized list”. Kết quả phụ thuộc tỷ lệ đọc/ghi, kích thước dữ liệu, độ dài reader và contention. Cần benchmark trên workload thật.

### 7.2. COW snapshot vẫn có thể là bất biến nông

Nếu phần tử của `CopyOnWriteArrayList` là một object mutable, iterator snapshot giữ **reference tới cùng object**. Sửa thuộc tính của object đó qua alias khác vẫn có thể được quan sát. COW bảo vệ **cấu trúc danh sách được thay đổi bằng phương thức của nó**, không deep-copy các phần tử.

## 8. Thay đổi cục bộ như một chi tiết triển khai của hàm

Một hàm có thể dùng **mutable local variables** mà vẫn giữ đặc tính **thuần theo hành vi quan sát được**: cùng đầu vào hợp lệ → cùng đầu ra và không làm thay đổi trạng thái mà bên gọi có thể quan sát.

### 8.1. Chọn và chuẩn hóa bằng buffer cục bộ

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

final class NormalizeNames {
    private NormalizeNames() {}

    static List<String> normalizedNonBlank(List<String> names) {
        Objects.requireNonNull(names, "names");
        List<String> result = new ArrayList<>(names.size());

        for (String name : names) {
            // Hợp đồng: phần tử không được null.
            Objects.requireNonNull(name, "name");
            String cleaned =
                name.strip().toLowerCase(Locale.ROOT);

            if (!cleaned.isEmpty()) {
                result.add(cleaned);
            }
        }

        return List.copyOf(result);
    }
}
```

Tính chất:

- Hàm không sửa `names` hay các `String` đầu vào.
- `result` là bộ chứa mutable **do hàm tự tạo**, không được trả ra trực tiếp.
- Đầu ra là một snapshot danh sách không cho sửa, các phần tử `String` bất biến.
- Với cùng danh sách đầu vào không bị thay đổi đồng thời, kết quả **xác định**.
- Chi phí xây dựng và đóng băng có bậc **tuyến tính** theo số phần tử, thay vì tạo bản sao toàn bộ ở từng bước.

Điều kiện **nguồn đầu vào không bị sửa đồng thời** quan trọng: nếu `names` là `ArrayList` đang bị thread khác cập nhật không đồng bộ, thì hàm không có bảo đảm snapshot nhất quán chỉ vì nó dùng các phép biến đổi không hiệu ứng.

### 8.2. So sánh Stream

```java
import java.util.List;
import java.util.Locale;

static List<String> normalizedNonBlankStream(List<String> names) {
    return names.stream()
        .map(name -> name.strip().toLowerCase(Locale.ROOT))
        .filter(value -> !value.isEmpty())
        .toList();
}
```

Phiên bản Stream cũng tạo đầu ra không cho sửa với `Stream.toList()` và không sửa đầu vào nếu callback stateless. **Không thể kết luận phiên bản nào nhanh hơn chỉ dựa trên cú pháp**. JVM có thể tối ưu hóa Stream, còn loop cho phép kiểm soát chi tiết allocation/bộ đệm; lựa chọn cần dựa vào độ rõ ràng và phép đo.

Đừng cố dùng `peek` hoặc `map` để sửa một danh sách ngoài pipeline chỉ vì muốn “tránh allocation”:

```java
// Phản mẫu: side effect ẩn trong mapper
// List<String> shared = new ArrayList<>();
// names.stream().map(name -> {
//     shared.add(name);
//     return name.strip();
// }).count();
```

Stream có **tính lười và các tối ưu được phép bỏ qua một số callback** trong trường hợp kết quả terminal không cần chúng. Nếu việc thêm vào `shared` có ý nghĩa nghiệp vụ, đừng giấu nó trong mapper.

## 9. Tích lũy cục bộ cho Map: cập nhật nhanh, snapshot rõ

Tổng hợp số lượng theo SKU là một ví dụ điển hình. Mỗi dòng hàng là một value object; kết quả mong muốn là **Map không cho sửa**.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

record Sale(String sku, long quantity) {
    Sale {
        Objects.requireNonNull(sku, "sku");
        if (sku.isBlank() || quantity < 0) {
            throw new IllegalArgumentException("Invalid sale");
        }
    }
}

final class SaleAggregation {
    private SaleAggregation() {}

    static Map<String, Long> quantitiesBySku(List<Sale> sales) {
        Objects.requireNonNull(sales, "sales");
        Map<String, Long> local = new HashMap<>();

        for (Sale sale : sales) {
            Objects.requireNonNull(sale, "sale");
            local.merge(
                sale.sku(),
                sale.quantity(),
                Math::addExact
            );
        }

        return Map.copyOf(local);
    }
}
```

Ví dụ:

```java
import java.util.List;
import java.util.Map;

Map<String, Long> totals = SaleAggregation.quantitiesBySku(
    List.of(
        new Sale("PEN", 2),
        new Sale("BOOK", 1),
        new Sale("PEN", 3)
    )
);

System.out.println(totals.get("PEN"));  // 5
System.out.println(totals.get("BOOK")); // 1
```

Ở đây `HashMap` mutable chỉ sống trong một lời gọi. `Map.copyOf` trả snapshot map không cho sửa; khóa `String` và giá trị `Long` có semantics bất biến phù hợp. `Math.addExact` tránh việc **tràn `long` bị che thành số lượng âm**; nếu có overflow, hàm thất bại và không trả báo cáo sai như một kết quả thành công.

Với hash map có phân bố khóa hợp lý, việc cộng từng mục thường có chi phí kỳ vọng gần hằng số mỗi mục, nên tổng thời gian kỳ vọng gần \(O(n)\) cộng chi phí snapshot. Nhưng đây là **đánh giá thuật toán**, không phải cam kết về worst-case hashing hay thời gian phản hồi cố định.

### 9.1. Có thể dùng Collector thay loop

```java
import java.util.List;
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

static Map<String, Long> quantitiesBySkuStream(
    List<Sale> sales
) {
    return sales.stream()
        .collect(Collectors.collectingAndThen(
            Collectors.toMap(
                Sale::sku,
                Sale::quantity,
                Math::addExact
            ),
            Map::copyOf
        ));
}
```

Đoạn Stream diễn đạt phép gộp qua `toMap` và dùng finisher đóng băng kết quả. Khi hoạt động tuần tự trên dữ liệu hợp lệ, kết quả có ý nghĩa giống loop. **Tách biệt lựa chọn cú pháp và lựa chọn mô hình chi phí:** một Collector có thể dùng mutation nội bộ có kiểm soát mà không khiến API công khai trở thành mutable.

### 9.2. Tại sao không dùng một shared `HashMap` ngoài pipeline song song?

```java
// Phản mẫu:
// Map<String, Long> shared = new HashMap<>();
// sales.parallelStream().forEach(sale ->
//     shared.merge(sale.sku(), sale.quantity(), Long::sum)
// );
```

`HashMap` không hỗ trợ cập nhật đồng thời không đồng bộ vào cùng instance. Đầu ra có thể bị mất cập nhật hoặc hỏng trạng thái. Nếu thật sự cần concurrent reduction, hãy dùng Collector được thiết kế cho nó, ví dụ `groupingByConcurrent` hoặc `toConcurrentMap`, và đánh giá contention theo số khóa. **Parallel Stream không tự làm local mutation thành thread-safe nếu bạn chia sẻ bộ chứa ra ngoài.**

## 10. Biên giới sở hữu: mutation cục bộ phải thật sự cục bộ

Một hàm chỉ tạo biến `local` chưa đủ để khẳng định bộ chứa thuộc riêng hàm đó. Nếu nó gán `local` bằng input mutable hoặc trả reference mutable ra ngoài, aliasing vẫn còn.

### 10.1. Sửa input là side effect

```java
import java.util.List;

static void unsafeNormalize(List<String> names) {
    names.replaceAll(String::strip); // Sửa danh sách bên gọi sở hữu!
}
```

Hàm này có hiệu ứng trên đối tượng đầu vào. Nó có thể phù hợp nếu hợp đồng rõ là **in-place update**, nhưng không được quảng bá như phép biến đổi thuần trả dữ liệu mới.

### 10.2. Trả mutable buffer làm lộ trạng thái

```java
import java.util.ArrayList;
import java.util.List;

static List<String> mutableResult(List<String> source) {
    List<String> local = new ArrayList<>(source);
    return local; // Sau khi trả, caller có quyền sửa danh sách.
}
```

Chính hàm này có thể vẫn cho kết quả xác định, nhưng nó **không đảm bảo hợp đồng bất biến đầu ra**. Nếu client giữ danh sách qua nhiều bước, các bước sau có thể quan sát sự sửa đổi. Giải pháp tùy domain: trả `List.copyOf(local)`, record chứa snapshot, hoặc chủ động công bố rằng API trả mutable collection do caller sở hữu.

### 10.3. Builder mutation: an toàn trong cửa sổ xây dựng

```text
Pha xây dựng (có quyền mutation):
  create -> append -> append -> validate

Ranh giới xuất bản (freeze/snapshot):
  build -> immutable value

Pha sử dụng:
  read/share/cache -> không sửa snapshot
```

Một **builder** cho phép tạo dần một kết quả phức tạp, rồi chuyển thành value object ở cuối. Builder **không nên trả trực tiếp mảng/danh sách mutable nội bộ** nếu kết quả cần bất biến; cần đóng băng, copy phòng vệ hoặc chuyển quyền sở hữu thật sự an toàn.

Nhiều thư viện persistent structures còn cung cấp **transient/builder API** để thực hiện hàng loạt cập nhật rồi “persistent” hóa. Chi phí có thể thấp hơn tạo một phiên bản persistent cho từng bước, nhưng hợp đồng của thư viện quyết định liệu builder có được dùng từ nhiều thread hay sau khi freeze nữa không.

## 11. Ước lượng chi phí bằng bậc phức tạp

Xem \(n\) là số phần tử nguồn và \(u\) là số lần cập nhật:

| Chiến lược | Chi phí cập nhật/batch điển hình | Đánh đổi |
| --- | --- | --- |
| Copy toàn `List` trước mỗi append | \(O(n)\) mỗi lần khi kích thước là \(n\); xây \(n\) phần tử thành \(O(n^2)\) | Mỗi trạng thái dễ giữ độc lập, copy nhiều |
| `ArrayList` mutable cục bộ + freeze một lần | Append amortized \(O(1)\), tổng xây \(O(n)\), freeze \(O(n)\) | Không được lộ buffer khi đang xây |
| Persistent linked list thêm đầu | \(O(1)\) nếu chia sẻ tail | Truy cập theo index có thể \(O(n)\) |
| Persistent balanced tree update | Thường \(O(\log n)\) trên cây cân bằng | Allocation theo path và pointer chasing |
| Persistent vector/trie | Phụ thuộc branching, thường cập nhật theo chiều cao cây | API/chi phí implementation đặc thù |
| `CopyOnWriteArrayList` ghi | Thường copy array tỷ lệ số phần tử hiện tại | Rất tốt cho nhiều đọc/ít ghi, đắt khi ghi nhiều |
| `HashMap` mutable cục bộ + `Map.copyOf` | Cập nhật kỳ vọng gần \(O(1)\), freeze \(O(n)\) | Không cho chia sẻ mutable map khi đang cập nhật |

Các bậc trên mô tả **hình dạng thuật toán**, không tính đủ cache miss, boxing, GC, contention, serialization hay độ phức tạp của đối tượng con. Hai thuật toán cùng \(O(n)\) vẫn có thể khác thời gian và bộ nhớ nhiều lần trên JVM.

### 11.1. Đếm số phần tử được copy thay vì đoán chi phí

Giả sử thêm \(n=10{,}000\) phần tử bằng chiến lược copy toàn sau mỗi append. Số reference đã duyệt để sao chép, nếu mỗi bước copy \(0\) đến \(n-1\), là:

\[
\frac{10{,}000\cdot9{,}999}{2}=49{,}995{,}000.
\]

Con số này **không phải số bytes allocated chính xác** vì phụ thuộc representation, headers, alignment, việc tái sử dụng/cấp phát và tối ưu JIT. Nó chỉ chứng minh **mô hình tạo bản copy nhiều lần** có quy mô công việc khác biệt đáng kể so với duyệt \(10{,}000\) phần tử một lần.

### 11.2. Bậc độ phức tạp chưa đủ để chọn thư viện

Một persistent vector được quảng cáo có cập nhật \(O(\log n)\) vẫn có thể chậm hơn `ArrayList` copy ở một tập dữ liệu **rất nhỏ** vì allocation nút, gián tiếp tham chiếu và mã trừu tượng. Ngược lại, khi giữ nhiều phiên bản lớn và cập nhật thường xuyên, sharing có thể giảm mạnh memory footprint.

**Chọn theo kích thước, tỷ lệ đọc/ghi, số phiên bản sống đồng thời và phép toán chủ đạo.** Nếu workload có nhiều lookup ngẫu nhiên, cấu trúc có độ sâu lớn và locality kém có thể là nút thắt; nếu chủ yếu append tuần tự rồi đọc tuần tự, buffer tuyến tính có thể hợp lý.

## 12. Memory, allocation rate và GC trên JVM

Ngay cả khi một thuật toán **đúng chức năng** và có độ phức tạp khá tốt, JVM vẫn phải xử lý:

- **Allocation:** tạo object, array, wrapper và nút cấu trúc.
- **Live set:** lượng dữ liệu còn được tham chiếu và chưa thể thu hồi.
- **GC work:** chi phí theo dõi, quét, di chuyển hoặc thu hồi object tùy collector JVM.
- **Memory bandwidth:** lượng dữ liệu đọc/ghi, ví dụ copy mảng lớn.
- **Cache locality:** việc dữ liệu có nằm gần nhau trong bộ nhớ hay phải đi theo nhiều reference.

### 12.1. Allocation nhiều chưa chắc luôn chậm, nhưng không miễn phí

JVM hiện đại có những tối ưu như TLAB, JIT compilation, escape analysis và một số khả năng loại bỏ cấp phát. Vì vậy không thể khẳng định **mỗi object nhỏ được tạo trong Java đều gây GC lớn**. Mặt khác, hàng triệu bản copy danh sách lớn có thể tạo allocation pressure và chi phí băng thông bộ nhớ không thể bỏ qua.

Khi đánh giá, cần phân biệt:

1. **Số allocation có thể xảy ra theo code**.
2. **Số allocation thực được JVM thực hiện** sau tối ưu.
3. **Ảnh hưởng thực đo được** tới throughput, latency và GC pause.

Không được đưa kết luận từ (1) trực tiếp thành tuyên bố hiệu năng của (3).

### 12.2. Giữ phiên bản cũ làm tăng live set

Một ứng dụng cache giữ 100 snapshot của một cấu trúc lớn sẽ khiến nhiều dữ liệu **chưa thể GC**. Với copy toàn, mỗi snapshot có thể sở hữu array riêng. Với structural sharing, nhiều snapshot có thể chung các nút; tuy nhiên, một phiên bản cũ nhỏ cũng có thể giữ các nút lớn vẫn còn được tham chiếu.

Do đó cần chính sách **vòng đời phiên bản**: giữ bao nhiêu snapshot, trong bao lâu, khi nào hủy tham chiếu, có cần lịch sử hay chỉ cần giá trị mới nhất.

### 12.3. Đừng quên dữ liệu ngoài heap

Một `ByteBuffer` trực tiếp, memory-mapped file, native buffer hoặc nguồn I/O có tài nguyên ngoài heap không được quản lý giống một `ArrayList` heap thông thường. Thay một mảng mutable bằng một “read-only view” **không tự bảo đảm** backing memory không bị sửa bởi alias khác và không tự giải quyết vòng đời tài nguyên native.

Quyền sở hữu, bảo đảm không sửa sau khi xuất bản và chính sách đóng/unmap tài nguyên cần được thiết kế riêng. Chủ đề “immutable” giải quyết semantics dữ liệu, không tự quản lý mọi tài nguyên hệ thống.

## 13. Locality, boxing và biểu diễn dữ liệu

Hiệu năng không chỉ là số phép toán. Hai bộ chứa có cùng \(n\) phần tử có thể khác lớn về cách truy cập RAM/cache.

### 13.1. Mảng primitive và danh sách wrapper

```java
int[] primitive = {1, 2, 3, 4};
java.util.List<Integer> boxed =
    java.util.List.of(1, 2, 3, 4);
```

`int[]` lưu các giá trị primitive liền kề trong một array; `List<Integer>` trừu tượng qua `Integer`, có thể kéo theo nhiều reference và boxing tùy representation/các tối ưu. Với hàng triệu số nguyên, sự khác biệt về bộ nhớ và locality có thể rất quan trọng.

Không có nghĩa **mảng primitive luôn là lựa chọn tốt nhất**: nó mutable, không có API persistent, và cần copy nếu muốn đảm bảo snapshot. Lựa chọn có thể là buffer primitive **mutable cục bộ**, sau đó xuất một kết quả thống kê bất biến thay vì trả cả mảng.

### 13.2. Dùng primitive streams khi chỉ cần tổng hợp

```java
import java.util.List;

List<Integer> values = List.of(1, 2, 3, 4);

int total = values.stream()
    .mapToInt(Integer::intValue)
    .sum();

System.out.println(total); // 10
```

`mapToInt` chuyển sang `IntStream` cho phần xử lý số nguyên primitive. Nó có thể tránh một số bước boxing/unboxing trong các phép toán trung gian. Nhưng nguồn `List<Integer>` đã chứa các wrapper; tối ưu nguồn/representation có thể quan trọng hơn một thay đổi riêng trong pipeline.

**Lưu ý miền số:** `IntStream.sum()` không có chính sách báo tràn; nếu tính tiền, kích thước dữ liệu lớn hoặc giá trị gần giới hạn kiểu số, phải dùng kiểu số và phép toán với hợp đồng overflow phù hợp.

### 13.3. Structural sharing và pointer chasing

Một persistent tree có thể giữ phiên bản cũ rất hiệu quả, nhưng truy cập một khóa cần đi qua nhiều nút và reference, không nhất thiết có locality tốt như duyệt `ArrayList` hoặc array nguyên thủy. Nếu workload chủ yếu đọc tuần tự hàng triệu phần tử một lần, **cấu trúc tuyến tính** có thể phù hợp hơn một cây với nhiều nút.

**Đừng nhầm** số lượng allocation thấp với truy cập CPU nhanh, hoặc độ phức tạp cập nhật thấp với latency truy vấn thấp. Cần đo đúng phép toán chủ đạo.

## 14. Bất biến và đồng thời: snapshot giúp đơn giản hóa chia sẻ dữ liệu

Một đối tượng bất biến đúng hợp đồng **không cần khóa để bảo vệ các phép đọc chỉ đọc dữ liệu ấy**, bởi không có writer nào được phép sửa object sau khi xuất bản. Điều này có thể làm đơn giản mô hình đồng thời:

```text
                       phiên bản S1
                     /      |      \
                 reader A reader B reader C
                        (chỉ đọc)

    writer chuẩn bị S2 riêng -> publish S2
                                  |
                              reader mới
```

Nhưng **bất biến dữ liệu** và **công bố tham chiếu an toàn** (*safe publication*) là hai câu hỏi khác nhau. Nếu một thread xây object rồi chuyển reference cho thread khác không có quy tắc đồng bộ thích hợp, việc quan sát nội dung ở thread khác có thể vi phạm kỳ vọng về visibility. Dùng cơ chế như `volatile`, `AtomicReference`, concurrent collections, khóa hoặc quy tắc publication được Java Memory Model bảo đảm.

### 14.1. `AtomicReference` cho phép xuất bản snapshot

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record FeatureRule(String key, boolean enabled) {
    FeatureRule {
        Objects.requireNonNull(key, "key");
    }
}

final class FeatureRuleBook {
    private final AtomicReference<List<FeatureRule>> current =
        new AtomicReference<>(List.of());

    List<FeatureRule> snapshot() {
        return current.get();
    }

    void addRule(FeatureRule rule) {
        Objects.requireNonNull(rule, "rule");
        current.updateAndGet(previous -> {
            List<FeatureRule> next = new ArrayList<>(previous);
            next.add(rule);
            return List.copyOf(next);
        });
    }
}
```

Điều gì xảy ra?

1. `current` luôn trỏ tới một danh sách **không cho sửa**, gồm các `FeatureRule` record với component không mutable.
2. Mỗi lần cập nhật tạo một **buffer cục bộ** mới từ snapshot cũ.
3. `List.copyOf` đóng băng danh sách mới trước khi publish.
4. `updateAndGet` dùng cơ chế cập nhật nguyên tử; nếu nhiều writer cạnh tranh, lambda có thể **được gọi lại** với phiên bản mới.
5. Reader gọi `snapshot()` nhận một phiên bản nhất quán ở cấp reference: trong khi nó đang dùng phiên bản cũ, writer có thể publish phiên bản mới mà không sửa dữ liệu cũ.

**Chú ý rất quan trọng:** vì `updateAndGet` có thể thực thi hàm cập nhật nhiều lần khi xảy ra tranh chấp, callback phải **không có side effect bên ngoài**. Không gửi email, không ghi log audit như một sự kiện “chỉ một lần”, không tăng bộ đếm nghiệp vụ trong callback rồi giả định chỉ chạy một lần.

### 14.2. Chạy thử mô hình snapshot

```java
import java.util.List;

class SnapshotExample {
    public static void main(String[] args) {
        FeatureRuleBook book = new FeatureRuleBook();

        List<FeatureRule> old = book.snapshot();
        book.addRule(new FeatureRule("new-ui", true));

        List<FeatureRule> current = book.snapshot();

        System.out.println(old.size());     // 0
        System.out.println(current.size()); // 1
        // old.add(...); // UnsupportedOperationException.
    }
}
```

Snapshot cũ và mới **khác phiên bản**, nhưng các reader không cần khóa quanh phép đọc cấu trúc riêng của từng snapshot. Tuy nhiên, bộ nhớ cho snapshot cũ chỉ có thể được thu hồi khi không còn reference giữ nó lại.

### 14.3. Đánh đổi hiệu năng của snapshot toàn danh sách

`FeatureRuleBook.addRule` copy toàn danh sách khi ghi. Nếu danh sách có \(n\) phần tử và có \(u\) lần thêm, tổng lượng copy tỷ lệ gần \(O(un)\) khi danh sách đã có kích thước quanh \(n\), và có thể thành \(O(u^2)\) nếu xây từ 0 bằng từng lần thêm. Mô hình phù hợp khi **reader nhiều, writer ít và danh sách vừa/nhỏ**; không phải cấu trúc tối ưu cho hàng triệu event được ghi mỗi giây.

Khi write-heavy, cân nhắc:

- Tạo **batch snapshot** sau nhiều thay đổi trong buffer riêng.
- Chuyển sang persistent structure có structural sharing.
- Dùng concurrent mutable collection với hợp đồng đồng bộ thích hợp.
- Thiết kế một **actor/worker sở hữu trạng thái**, đọc thông qua thông điệp/snapshot.

Không có giải pháp nào thay thế hoàn toàn việc hiểu **tỷ lệ đọc/ghi và nhu cầu nhất quán**.

## 15. Một snapshot không tự động là một transaction

Giả sử dữ liệu cấu hình gồm cả `rules` và `version`, nhưng hai trường nằm trong hai biến mutable riêng:

```java
// Phản mẫu nếu cập nhật từng trường không atomically:
// volatile List<FeatureRule> rules;
// volatile long version;
//
// Writer: rules = newRules; version++;
// Reader: đọc rules và version ở hai thời điểm khác nhau.
```

Một reader có thể thấy **rules của phiên bản mới nhưng version cũ**, hoặc ngược lại, tùy thứ tự và tranh chấp. Bất biến từng danh sách chưa giải quyết việc cập nhật **nhiều thành phần như một đơn vị**.

### 15.1. Gộp trạng thái liên quan trong một value object

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

record RuleSnapshot(long version, List<FeatureRule> rules) {
    RuleSnapshot {
        rules = List.copyOf(rules);
    }
}

final class VersionedRuleBook {
    private final AtomicReference<RuleSnapshot> state =
        new AtomicReference<>(
            new RuleSnapshot(0L, List.of())
        );

    RuleSnapshot snapshot() {
        return state.get();
    }

    void replace(List<FeatureRule> rules) {
        List<FeatureRule> validated = List.copyOf(rules);
        state.updateAndGet(old ->
            new RuleSnapshot(
                Math.addExact(old.version(), 1L),
                validated
            )
        );
    }
}
```

Vì `RuleSnapshot` gói **version và rules** thành một đối tượng và một tham chiếu nguyên tử được publish, reader nhìn thấy một cặp tương ứng. Một lần đọc `snapshot()` cho một trạng thái duy nhất.

**Giới hạn:** cơ chế này chỉ nguyên tử ở cấp tham chiếu JVM được quản lý. Nó **không** biến việc lưu vào database, gửi thông báo hoặc thay đổi file cùng lúc thành một transaction phân tán. Cần cơ chế nhất quán riêng cho các hiệu ứng bên ngoài.

### 15.2. Tránh mutation trong callback CAS

```java
// KHÔNG đưa side effect bắt buộc chỉ một lần vào updater:
// state.updateAndGet(old -> {
//     emailSender.send("updated"); // Có thể chạy hơn một lần!
//     return new RuleSnapshot(old.version() + 1, newRules);
// });
```

Hàm cập nhật trong `AtomicReference.updateAndGet` phải được viết để **có thể đánh giá lặp lại** mà không làm thay đổi thế giới bên ngoài. Khi commit đã thành công, nếu phải phát sự kiện, cần một cơ chế phù hợp với idempotency hoặc giao dịch/outbox của hệ thống.

### 15.3. Immutable snapshot chỉ giúp khi phần tử thực sự không đổi

Nếu `RuleSnapshot.rules` chứa các object mutable khác thay vì `FeatureRule` record bất biến, thì `List.copyOf` vẫn chỉ sao chép reference. Một thread có thể sửa object con thông qua alias, khiến snapshot “ổn định” về danh sách nhưng **không ổn định về giá trị của từng phần tử**. Luôn kiểm tra độ sâu bất biến cần thiết.

## 16. So sánh bốn chiến lược theo workload

Cùng là “cập nhật bảng cấu hình”, nhưng các workload khác nhau có thể dẫn tới cấu trúc khác nhau.

### 16.1. Nhiều đọc, rất ít ghi

Ví dụ: vài trăm quy tắc phân quyền được đọc rất nhiều lần, chỉ thay đổi khi quản trị viên cập nhật.

Phù hợp để xem xét:

- Snapshot bất biến được publish qua `AtomicReference` hoặc field `volatile`.
- `CopyOnWriteArrayList` nếu là danh sách listener/quy tắc nhỏ và API phù hợp.
- Reader không khóa khi đọc snapshot; writer chịu chi phí tạo phiên bản mới.

Điều kiện: không chứa object con mutable có thể sửa qua alias, và snapshot mới được publish an toàn.

### 16.2. Nhiều cập nhật, ít nhu cầu giữ phiên bản

Ví dụ: cộng số lượt xem theo từng SKU, vài triệu cập nhật trong một khoảng ngắn.

Nếu một worker duy nhất sở hữu state, `HashMap` mutable trong worker có thể đơn giản và hiệu quả. Nếu nhiều thread cần cập nhật, có thể cân nhắc concurrent map/atomic counter hoặc phân vùng dữ liệu theo worker, sau đó gộp. **Copy toàn map sau mỗi event** thường là phản mẫu chi phí cao.

### 16.3. Nhiều phiên bản đồng thời, cần rollback/undo

Ví dụ: trình biên tập có lịch sử thay đổi hoặc mô hình trạng thái giao diện với nhiều phiên bản còn được giữ.

Persistent data structures có structural sharing đáng cân nhắc: mỗi bước tạo phiên bản mới, phiên bản cũ vẫn hợp lệ, nhiều phần tử không đổi được chia sẻ. Tuy nhiên, phải đo:

- Số phiên bản được giữ.
- Độ sâu và số nút cấp phát khi update.
- Thao tác đọc chủ đạo.
- Chi phí serialization.
- Mức độ tương thích với Java APIs hiện có.

### 16.4. Xử lý một lô rồi xuất một kết quả

Ví dụ: đọc 500.000 dòng đơn hàng, tổng hợp số lượng theo SKU, sau đó xuất một report.

Thường đáng cân nhắc **mutable local accumulator** + **freeze một lần** hoặc giảm theo các partition với bộ chứa riêng. Nếu yêu cầu streaming, không nên bắt buộc nạp cả tập dữ liệu vào RAM chỉ để duy trì phong cách “immutable everywhere”.

| Workload | Ưu tiên thử trước | Rủi ro cần đo |
| --- | --- | --- |
| Read-heavy, write-rare | Snapshot/COW | Mỗi lần ghi copy nhiều, giữ phiên bản cũ |
| Write-heavy, một owner | Mutable local/owned state | Quyền sở hữu, thời điểm publish |
| Write-heavy, nhiều writer | Concurrent data structure / partition | Contention, tính đúng update |
| Nhiều phiên bản sống đồng thời | Persistent structure + sharing | Memory retained, pointer chasing |
| Batch transform một lần | Builder/buffer local rồi freeze | Peak memory, double buffering |
| Chuỗi số primitive rất lớn | Primitive array/stream phù hợp | Boxing, overflow, memory layout |

## 17. Case study: báo cáo giao dịch bất biến nhưng tránh copy mỗi lần cộng

Yêu cầu:

1. Nguồn là một danh sách giao dịch đã được decode và validate.
2. Tạo tổng tiền theo nhóm `category`.
3. Không sửa đầu vào, không cho caller sửa dữ liệu kết quả.
4. Nếu phép cộng tràn phạm vi `long`, báo lỗi thay vì trả số sai.
5. Kết quả không phụ thuộc vào thứ tự các giao dịch đối với các tổng **không âm và không tràn**.

### 17.1. Mô hình giá trị

```java
import java.util.Map;
import java.util.Objects;

record Transaction(String id, String category, long cents) {
    Transaction {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(category, "category");
        if (id.isBlank() || category.isBlank() || cents < 0) {
            throw new IllegalArgumentException(
                "Invalid transaction"
            );
        }
    }
}

record TransactionReport(
    Map<String, Long> totals,
    long grandTotalCents
) {
    TransactionReport {
        totals = Map.copyOf(totals);
        if (grandTotalCents < 0) {
            throw new IllegalArgumentException(
                "Negative grand total"
            );
        }
    }
}
```

Trong ví dụ, `Transaction` và `TransactionReport` dùng record với các component là primitive, `String` hoặc `Map<String,Long>` được copy phòng vệ. Vì cả `String` và `Long` bất biến, kết quả có semantics snapshot phù hợp.

### 17.2. Phần tính toán dùng state cục bộ

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

final class TransactionReports {
    private TransactionReports() {}

    static TransactionReport summarize(
        List<Transaction> transactions
    ) {
        Objects.requireNonNull(transactions, "transactions");

        Map<String, Long> local = new HashMap<>();
        long total = 0L;

        for (Transaction tx : transactions) {
            Objects.requireNonNull(tx, "transaction");
            local.merge(
                tx.category(),
                tx.cents(),
                Math::addExact
            );
            total = Math.addExact(total, tx.cents());
        }

        return new TransactionReport(local, total);
    }
}
```

Vì `TransactionReport` đã gọi `Map.copyOf` ở constructor, `TransactionReports.summarize` **không cần copy Map thêm lần nữa trước khi tạo record**. Trong trường hợp bình thường, nó dùng một Map mutable cục bộ trong thời gian tích lũy, sau đó tạo một snapshot output ở ranh giới.

**Hiệu ứng quan sát được:** hàm không sửa `transactions`, không ghi file/network và không trả map mutable. Với cùng đầu vào không đổi, hàm trả báo cáo cùng các số tổng hợp (thứ tự duyệt key của Map không được cam kết). Nếu có overflow, `Math.addExact` ném `ArithmeticException`; không trả kết quả sai như thành công.

### 17.3. Ví dụ chạy độc lập

Những khai báo ở mục 17.1 và 17.2 được đặt trong cùng package:

```java
import java.util.List;

class ReportDemo {
    public static void main(String[] args) {
        List<Transaction> source = List.of(
            new Transaction("T1", "BOOK", 1_500L),
            new Transaction("T2", "PEN", 200L),
            new Transaction("T3", "BOOK", 500L)
        );

        TransactionReport report =
            TransactionReports.summarize(source);

        System.out.println(report.totals().get("BOOK")); // 2000
        System.out.println(report.totals().get("PEN"));  // 200
        System.out.println(report.grandTotalCents());    // 2200
    }
}
```

### 17.4. Tính nhất quán dữ liệu nguồn vẫn là ranh giới riêng

Nếu một repository phát giao dịch theo Stream từ database và dữ liệu thay đổi trong lúc đọc, bản báo cáo có thể phản ánh **một tập giao dịch không nhất quán theo thời gian**. Immutable output chỉ bảo đảm **sau khi báo cáo được tạo, nó không bị sửa qua API**, không tự tạo snapshot transaction cho database.

Tầng điều phối cần xác định isolation, phân trang, versioning hoặc snapshot time; đồng thời phải xử lý vòng đời cursor/connection, các lần retry và lỗi giữa chừng. Không ngụy trang các lỗi nguồn thành danh sách giao dịch rỗng.

## 18. Benchmark đúng cách: đo chứ không đoán

Một câu hỏi phổ biến: “Dùng immutable data có chậm hơn mutable data không?” Không có đáp án cố định cho **mọi cấu trúc và workload**. Cần xác định:

- Đơn vị việc cần đo: **append một phần tử, xây n phần tử, lookup hay cập nhật k phiên bản**?
- Kích thước và phân bố dữ liệu: nhỏ/vừa/lớn, nhiều khóa trùng hay ít trùng?
- Số phiên bản còn giữ, tỷ lệ đọc/ghi và số thread.
- Mục tiêu tối ưu: **throughput, latency p99, allocation B/op, peak heap, GC pause hay CPU**?
- Kết quả có cùng **hợp đồng quan sát được** không? So sánh một kết quả mutable chia sẻ được với một snapshot bất biến đầy đủ có thể là so sánh không tương đương.

### 18.1. Không đo Java bằng một lần `System.nanoTime`

Phản mẫu đo đơn giản:

```java
long before = System.nanoTime();
List<Integer> result = inefficientRange(1_000);
long elapsed = System.nanoTime() - before;

System.out.println(elapsed);
```

Con số `elapsed` là một quan sát của **một lần chạy**, bị ảnh hưởng bởi:

- JVM/JIT warm-up và class loading.
- GC, OS scheduling và nhiệt độ CPU.
- Compiler optimization và dead-code elimination.
- Input được cache sẵn, branch prediction, CPU frequency scaling.
- Độ phân giải và overhead của phép đo.

Nó không đủ để kết luận một thiết kế nhanh hơn thiết kế kia. Với microbenchmark trên JVM, hãy cân nhắc **JMH**.

### 18.2. Khung benchmark JMH

Ví dụ này là **mẫu mã đo** và cần thêm dependency **JMH** trong dự án benchmark; nó **không** chạy độc lập chỉ với Java standard library:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(2)
public class ListBuildingBenchmark {
    @Param({"100", "1000"})
    public int size;

    @Benchmark
    public List<Integer> repeatedCopy() {
        List<Integer> result = List.of();
        for (int i = 0; i < size; i++) {
            List<Integer> next = new ArrayList<>(result);
            next.add(i);
            result = List.copyOf(next);
        }
        return result;
    }

    @Benchmark
    public List<Integer> localBuilderThenFreeze() {
        List<Integer> result = new ArrayList<>(size);
        for (int i = 0; i < size; i++) {
            result.add(i);
        }
        return List.copyOf(result);
    }
}
```

Hai benchmark trả cùng kiểu kết quả **List không cho sửa** theo hợp đồng và cùng nội dung khi đầu vào hợp lệ; sự khác biệt chính là chiến lược xây dựng. JMH tiêu thụ giá trị trả từ benchmark để giảm nguy cơ phép tính bị JVM loại bỏ vì không có người dùng. Khi chạy thật, cần cấu hình phù hợp môi trường và xem cả **GC profiler** (ví dụ tùy chọn JMH `-prof gc`) để quan sát allocation.

**Không tự điền số kết quả benchmark** nếu chưa thực sự chạy đo trong một môi trường đã được mô tả. Một bảng số tưởng tượng không giúp quyết định thiết kế đúng.

### 18.3. Tiêu chí đọc báo cáo benchmark

| Chỉ số | Nó giúp trả lời điều gì? | Lưu ý |
| --- | --- | --- |
| Average time/op | Một phép xử lý mất thời gian trung bình bao nhiêu? | Không tự đại diện p99 |
| Throughput | Bao nhiêu phép xử lý mỗi đơn vị thời gian? | Phụ thuộc số thread và workload |
| Allocation B/op | Mỗi phép xử lý tạo bao nhiêu byte heap? | Có thể thay theo JIT/JDK |
| GC count/time | Mức độ gây áp lực lên bộ gom rác? | Phụ thuộc GC và kích thước heap |
| Peak live heap | Dữ liệu sống cao nhất khi chạy? | Rất quan trọng khi giữ nhiều phiên bản |
| p95/p99 latency | Đuôi phân bố độ trễ trong ứng dụng? | Cần đo end-to-end, không chỉ microbenchmark |

### 18.4. Chọn baseline đúng

Một phép benchmark có ý nghĩa nên so sánh **cùng nghiệp vụ**:

- Cùng đầu vào, cùng điều kiện lọc và xử lý lỗi.
- Cùng semantics thứ tự và mutability của kết quả.
- Cùng điều kiện giữ/không giữ phiên bản cũ.
- Cùng loại tài nguyên, giới hạn thread và mức song song.
- Nếu cần production workload: lượng dữ liệu, hot key, cache hit rate, mutation rate đại diện.

Không công bằng khi so sánh một thuật toán bỏ qua defensive copy với một thuật toán bắt buộc tạo snapshot sâu, rồi gọi bản đầu “tối ưu hơn” nếu nó **không bảo vệ cùng bất biến**.

## 19. Thay đổi cục bộ và tác dụng phụ: ranh giới tinh tế

Lập trình hàm thường khuyến khích **referential transparency** — khả năng thay một biểu thức bằng giá trị của nó mà không đổi hành vi chương trình ở những bối cảnh hợp lệ. Một hàm dùng mutable local buffer có thể vẫn giữ đặc tính đó đối với **dữ liệu đầu vào và kết quả công khai**.

Ví dụ:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squares(List<Integer> source) {
    List<Integer> local = new ArrayList<>(source.size());
    for (int value : source) {
        local.add(Math.multiplyExact(value, value));
    }
    return List.copyOf(local);
}
```

Hàm trên không thay đổi `source`, không giao mutable list ra ngoài, và không phụ thuộc thời gian hay I/O. Với danh sách nguồn không bị thay đổi trong khi chạy, cùng đầu vào sẽ cho cùng kết quả hoặc cùng loại lỗi tính toán (nếu bình phương tràn `int`).

Ngược lại:

```java
import java.util.ArrayList;
import java.util.List;

static List<Integer> squaresWithAudit(
    List<Integer> source,
    List<String> externalAudit
) {
    List<Integer> local = new ArrayList<>();
    for (int value : source) {
        externalAudit.add("Processed: " + value);
        local.add(value * value);
    }
    return List.copyOf(local);
}
```

Tham số `externalAudit` là danh sách **bên gọi sở hữu**. Hàm sửa nó, nên có tác dụng phụ được quan sát bên ngoài; hàm không còn thuần theo nghĩa thông thường dù danh sách `local` được copy trước khi trả. Nếu audit bắt buộc, hãy điều phối nó ở một ranh giới hiệu ứng với contract rõ ràng thay vì giấu trong mapper/tính toán.

### 19.1. Phép giảm có hiệu ứng cục bộ không giống reducer thuần

```java
import java.util.List;

long total = List.of(1L, 2L, 3L)
    .stream()
    .reduce(0L, Math::addExact);
```

Ở đây `reduce` dùng giá trị tích lũy mới từ hàm `(a,b) → a+b`; không cần mutable state bên ngoài. Với lượng dữ liệu lớn hoặc phép biến đổi cần bộ chứa phức tạp, `collect` có thể dùng mutation **nội bộ, do Collector quản lý**. Không được tự tạo một `ArrayList` dùng chung rồi gọi `parallelStream().forEach(shared::add)`, bởi điều đó bỏ qua các quy tắc chia bộ chứa/gộp và an toàn luồng.

### 19.2. Tránh tối ưu bỏ qua hợp đồng lỗi

Để tiết kiệm copy, một hàm có thể chọn trả **chính input** khi không có phần tử nào cần sửa. Cách này chỉ hợp lệ nếu **input đã đáp ứng đầy đủ hợp đồng đầu ra**:

```java
// Không an toàn nếu source là mutable mà API hứa kết quả bất biến:
// if (noChangeNeeded) {
//     return source;
// }
```

Một `List` mutable có thể bị sửa sau khi trả; điều đó phá bất biến đầu ra. Nếu hợp đồng cho phép **trả immutable collection và chia sẻ khi thích hợp**, `List.copyOf(source)` là lựa chọn an toàn hơn theo API: nó có thể tái sử dụng nguồn unmodifiable phù hợp, nhưng vẫn bảo vệ khỏi sửa cấu trúc của nguồn mutable.

### 19.3. Sai một phần thì trả gì?

Giả sử hàm đang duyệt 100.000 giao dịch, xử lý được 70.000 bản ghi rồi gặp dữ liệu sai. Nếu code trả map tổng hợp đang xây dở như một “báo cáo hoàn tất”, bên gọi sẽ nhận dữ liệu **không toàn vẹn**. Cần một chính sách:

- **Fail-fast:** ném lỗi có nguyên nhân rõ, không publish báo cáo.
- **Validation tích lũy:** thu đủ lỗi rồi trả kiểu `Result<Errors,Report>` hoặc tương tự.
- **Partial result có chủ đích:** trả cấu trúc báo cáo chỉ rõ số bản ghi đã đọc, trạng thái incomplete, lỗi và giới hạn chính xác; không giả làm hoàn tất.

Với cả ba, mutation cục bộ có thể là implementation, nhưng việc **khi nào công bố snapshot** và **công bố có nghĩa gì** là một quyết định miền cần kiểm thử.

## 20. Bất biến không thay thế quyền sở hữu tài nguyên

Một cấu trúc dữ liệu bất biến có thể được chia sẻ dễ hơn, nhưng không đồng nghĩa mọi **tài nguyên hệ thống** đi cùng nó được chia sẻ vô hạn:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.io.IOException;
import java.util.List;
import java.util.stream.Stream;

final class FileSnapshots {
    static List<String> readLines(Path path) throws IOException {
        try (Stream<String> lines = Files.lines(path)) {
            return lines.toList();
        }
    }
}
```

Ở đây:

- `Files.lines` tạo nguồn lười cần đóng.
- `try-with-resources` đóng nguồn Stream/file ngay khi thoát scope bình thường hoặc do lỗi.
- `toList()` tạo danh sách kết quả không cho sửa qua API.
- Giá trị kết quả không phụ thuộc vào việc giữ một file stream đang mở sau khi hàm trả.

**Giới hạn:** list kết quả có thể rất lớn và tiêu tốn RAM; với file lớn, có thể cần xử lý streaming theo lô hoặc tổng hợp dần trong bộ chứa cục bộ rồi trả **một giá trị thống kê nhỏ**. Dữ liệu trên file cũng có thể thay đổi trong lúc đọc; việc chuyển thành List không tự cung cấp snapshot filesystem nhất quán.

### 20.1. Không giữ source mutable chỉ để tránh copy

Giữ `ByteBuffer`, iterator từ database hay một view trỏ tới bộ đệm dùng chung có thể tiết kiệm allocation trước mắt nhưng kéo dài **lifetime của tài nguyên/đối tượng**. Nếu dữ liệu cần sống sau khi cursor bị đóng hoặc sau khi buffer được tái sử dụng, bắt buộc xác định rõ **sao chép tối thiểu cần thiết** và quyền sở hữu.

Một API “zero-copy” có thể rất hữu ích trong một pipeline có lifetime và ownership được kiểm soát, nhưng thường **khó đảm bảo bất biến và an toàn hơn** nếu reference tùy ý được phát tán qua toàn ứng dụng.

### 20.2. Dữ liệu mutable không phải lúc nào cũng cấm chia sẻ

Nhiều API đồng thời như `ConcurrentHashMap`, queue có đồng bộ hoặc actor-owned state được thiết kế để thay đổi mà vẫn an toàn theo contract. Tuy nhiên, **an toàn đồng thời** không đồng nghĩa **pure**: kết quả đọc một map đang thay đổi có thể phụ thuộc vào thời điểm. Chọn mutable shared state khi nghiệp vụ thực sự cần nó, và mô tả rõ snapshot/version/consistency cần bảo đảm cho reader.

## 21. Đặt các quyết định vào đúng tầng thiết kế

Có thể chia ứng dụng thành ba lớp trách nhiệm:

```text
  Adapter / nguồn bên ngoài
  ---------------------------------
  đọc dữ liệu, validate, I/O, cursor
                 |
                 v
  Phần tính toán
  ---------------------------------
  hàm thuần, dữ liệu đầu vào bất biến
  có thể dùng mutable local accumulator
  nếu không lộ hiệu ứng hoặc alias
                 |
                 v
  Ranh giới công bố kết quả
  ---------------------------------
  snapshot/defensive copy/version
  thông tin lỗi/transaction hoàn chỉnh
                 |
                 v
         Reader / Cache / API
```

Một câu hỏi quan trọng là: **bất biến cần từ lúc nào?**

- Nếu toàn bộ thuật toán diễn ra bên trong một function/scope, có thể tích lũy bằng mutation cục bộ rồi freeze khi trả.
- Nếu nhiều phiên bản cần tồn tại **đồng thời trong lúc thuật toán diễn ra**, persistent data structures/structural sharing có thể thích hợp hơn.
- Nếu nhiều reader quan sát một snapshot trong khi một writer cập nhật hiếm khi, copy-on-write/publish snapshot có thể hợp lý.
- Nếu nhiều writer cập nhật liên tục, cần thiết kế ownership, concurrency control, data partitioning hoặc concurrent structures phù hợp.

### 21.1. Tối ưu không được đổi ngữ nghĩa

Ví dụ 1: một báo cáo xếp danh sách đơn **theo thời gian tạo**. Dùng `HashSet` để tiết kiệm chi phí xử lý trùng có thể phá thứ tự và cả thông tin về số bản ghi trùng nếu nghiệp vụ cần giữ chúng.

Ví dụ 2: một tính toán thuế cần số thập phân chính xác theo chính sách. Chuyển `BigDecimal` thành `double` để giảm allocation có thể tạo sai số ngoài ngưỡng cho phép.

Ví dụ 3: một kết quả API phải độc lập với mutation nguồn. Trả `Collections.unmodifiableList(source)` thay `List.copyOf(source)` có thể làm kết quả **thay đổi về sau** khi nguồn mutable được sửa.

**Hiệu năng chỉ có ý nghĩa sau khi giữ đúng hợp đồng.**

### 21.2. Dùng thêm bộ nhớ có thể làm hệ thống nhanh hơn

Không phải “ít allocation nhất” luôn tốt nhất. Chấp nhận một bản copy khi bước xuất bản snapshot có thể:

- Giảm thời gian giữ khóa của reader.
- Đơn giản hóa logic đồng thời và ngăn race.
- Tránh phân tích/chuẩn hóa lại dữ liệu nhiều lần.
- Cho phép cache kết quả một cách xác định.

Ngược lại, copy toàn bộ ở mỗi sự kiện có thể làm tăng latency, GC và peak heap. Đánh đổi cần được xem trong **toàn bộ hệ thống**, không chỉ tại một phương thức riêng.

## 22. Kiểm thử hợp đồng bất biến, aliasing và kết quả

### 22.1. Đầu vào không được thay đổi

```java
import java.util.ArrayList;
import java.util.List;

class SourceUnchangedTest {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(
            List.of("  An ", " BÌNH ", " ")
        );
        List<String> before = List.copyOf(source);

        List<String> normalized =
            NormalizeNames.normalizedNonBlank(source);

        if (!source.equals(before)) {
            throw new AssertionError("Source mutated");
        }
        if (!normalized.equals(List.of("an", "bình"))) {
            throw new AssertionError("Wrong normalized result");
        }
    }
}
```

Với đầu vào chỉ chứa `String`, việc so sánh snapshot bằng `List.copyOf` hợp lý. Với các phần tử mutable, so sánh danh sách nông có thể **không phát hiện** sửa đổi bên trong vì cả hai danh sách vẫn trỏ cùng object; khi đó cần deep snapshot, value objects bất biến hoặc test kiểm tra từng component.

### 22.2. Output không đổi khi input mutable thay đổi sau lời gọi

```java
import java.util.ArrayList;
import java.util.List;

class OutputIsolationTest {
    public static void main(String[] args) {
        List<String> source = new ArrayList<>(List.of("A"));
        List<String> output = List.copyOf(source);

        source.add("B");

        if (!output.equals(List.of("A"))) {
            throw new AssertionError("Output is not a snapshot");
        }

        try {
            output.add("C");
            throw new AssertionError("Output must reject mutation");
        } catch (UnsupportedOperationException expected) {
            // Đúng hợp đồng output.
        }
    }
}
```

### 22.3. Output bất biến sâu khi các phần tử mutable

```java
import java.util.List;

record SafeLabel(String text) {}

class NestedImmutabilityTest {
    public static void main(String[] args) {
        List<SafeLabel> labels =
            List.of(new SafeLabel("A"), new SafeLabel("B"));
        List<SafeLabel> snapshot = List.copyOf(labels);

        if (!snapshot.equals(labels)) {
            throw new AssertionError("Wrong values");
        }
    }
}
```

Với `SafeLabel` chỉ chứa `String`, không có mutable child cần deep-copy. Nhưng test trên **không chứng minh một cấu trúc bất kỳ sâu bất biến**; nó chỉ minh họa nên chọn kiểu thành phần có invariant rõ. Đối với `byte[]` hoặc object mutable, phải thử thay đổi dữ liệu qua alias từ constructor và accessor.

### 22.4. Kiểm thử lỗi overflow

```java
import java.util.List;

class OverflowTest {
    public static void main(String[] args) {
        List<Transaction> source = List.of(
            new Transaction("T1", "A", Long.MAX_VALUE),
            new Transaction("T2", "A", 1L)
        );

        try {
            TransactionReports.summarize(source);
            throw new AssertionError("Expected overflow");
        } catch (ArithmeticException expected) {
            // Không được trả một báo cáo tiền âm/tràn như thành công.
        }
    }
}
```

### 22.5. Kiểm thử snapshot trong môi trường nhiều writer

Với `FeatureRuleBook`, kiểm thử nên:

- Đọc snapshot cũ, cập nhật, kiểm tra snapshot cũ vẫn giữ giá trị ban đầu.
- Cho nhiều writer cập nhật cùng lúc và xác minh **không mất những thay đổi hợp lệ** theo contract.
- Kiểm tra `updateAndGet` callback không có side effect bên ngoài.
- Giữ số lượng bản snapshot cũ có kiểm soát để quan sát memory retention.
- Không chỉ chạy một lần rồi kết luận mọi lịch thực thi đều không có race.

### 22.6. Ma trận test cho các ranh giới

| Tình huống | Điều cần kiểm tra |
| --- | --- |
| Danh sách đầu vào mutable | Hàm không sửa source nếu hứa không sửa |
| Người gọi sửa source sau khi nhận output | Snapshot kết quả giữ nguyên |
| Người gọi sửa danh sách output | Bị từ chối nếu API hứa unmodifiable |
| Thành phần object con mutable | Không có alias làm “snapshot” đổi về sau |
| Record chứa array | Copy khi nhận và khi trả; nếu cần, equality theo nội dung |
| Source chứa `null` | `List.copyOf` từ chối; hàm cần quy tắc xử lý rõ |
| Danh sách rỗng | Trả kết quả rỗng đúng hợp đồng |
| Dữ liệu rất lớn | Không tạo quá nhiều bản copy hoặc vượt memory budget |
| Overflow tổng tiền | Báo lỗi thay vì số âm sai |
| Iterator của COW | Không thấy cập nhật cấu trúc sau khi tạo iterator |
| Snapshot nhiều version | Old/new value không bị sửa chéo |
| Nhiều writer cùng cập nhật | Không mất update theo contract CAS/concurrent structure |
| Input bị sửa đồng thời | Có contract/đồng bộ để có kết quả nhất quán |
| I/O lỗi giữa chừng | Không trả kết quả hoàn tất giả; đóng tài nguyên |

## 23. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`final List` là danh sách bất biến.” | `final` chỉ cố định reference, list bên trong có thể mutable. |
| “Record tự bảo đảm deep immutability.” | Record có thể chứa mảng/list/đối tượng mutable, cần defensive copy và invariant. |
| “`List.copyOf` deep-copy mọi phần tử.” | Nó chủ yếu copy cấu trúc và giữ reference tới phần tử. |
| “`Collections.unmodifiableList` luôn tạo snapshot.” | Nó thường là view lên backing list; source thay đổi thì view cũng phản ánh. |
| “`List.copyOf` lúc nào cũng cấp phát một array mới.” | Có thể tái sử dụng source unmodifiable thích hợp. |
| “`Stream.toList()` và `Collectors.toList()` hứa cùng mutability.” | `Stream.toList()` trả danh sách không cho sửa; `Collectors.toList()` không cam kết mutability. |
| “Immutable nghĩa là tuyệt đối không có phép gán hay mutable local.” | Có thể dùng mutation cục bộ nếu không lộ hiệu ứng/alias và kết quả vẫn đúng hợp đồng. |
| “Vì code tạo copy, mỗi lần thêm phần tử là \(O(1)\).” | Copy toàn `List` mỗi lần thêm là \(O(n)\) mỗi bước và có thể \(O(n^2)\) cho n lần xây. |
| “Persistent structure là cấu trúc lưu trên đĩa.” | Trong FP, persistent nghĩa là bản cũ vẫn có thể dùng sau update. |
| “Structural sharing không tốn bộ nhớ.” | Vẫn cấp phát nút mới và giữ nút chung sống khi có snapshot tham chiếu. |
| “Mọi persistent collection có update \(O(\log n)\).” | Phụ thuộc cấu trúc: list, tree, trie, vector có độ phức tạp khác nhau. |
| “Sharing mutable node luôn an toàn vì chỉ thêm một nhánh mới.” | Nếu nút chung bị sửa, các phiên bản khác có thể thay đổi theo. |
| “`CopyOnWriteArrayList` thích hợp mọi workload concurrent.” | COW tốt cho read-heavy/write-rare; ghi thường xuyên có chi phí copy cao. |
| “Concurrent collection có nghĩa là dữ liệu bất biến.” | Concurrent API cho phép mutation an toàn theo contract; giá trị có thể đổi theo thời gian. |
| “Snapshot immutable tự bảo đảm transaction database.” | Nó chỉ bảo vệ giá trị đã công bố; consistency của nguồn phải được thiết kế riêng. |
| “`AtomicReference.updateAndGet` callback chỉ chạy một lần.” | Có thể đánh giá lại khi CAS thất bại; callback phải tránh side effect bắt buộc một lần. |
| “Càng ít allocation thì chương trình luôn nhanh hơn.” | Cache locality, contention, GC, CPU và cách giữ phiên bản đều ảnh hưởng hiệu năng. |
| “Bất biến luôn chậm hơn mutation.” | Tùy workload; sharing, snapshot và giảm đồng bộ có thể đem lại lợi ích. |
| “Mutable luôn nhanh và đơn giản hơn persistent.” | Mutable shared state đòi synchronization, ownership và test concurrency, có thể tốn chi phí khác. |
| “JIT luôn loại bỏ mọi allocation ngắn hạn.” | Escape analysis chỉ tối ưu khi điều kiện phù hợp, không phải bảo đảm mọi JVM/workload. |
| “Test kết quả đúng một lần chứng minh không có race.” | Race có thể chỉ hiện ở lịch thực thi khác, cần thiết kế contract an toàn và kiểm thử cạnh tranh. |
| “Một lần `nanoTime` đủ kết luận hiệu năng.” | Cần JMH/benchmark đại diện, warm-up, fork và chỉ số phù hợp. |
| “Đọc file vào immutable List nghĩa là không tốn RAM.” | Bất biến về dữ liệu không thay đổi nhu cầu bộ nhớ cho toàn bộ nội dung file. |
| “Sao chép toàn đồ thị là cách đúng nhất để bất biến.” | Deep copy thường đắt, khó xử lý vòng đời tài nguyên và có thể không bảo toàn semantics alias/identity. |

## 24. Bài tập thực hành có lời giải

### Bài 1 — `final` có làm dữ liệu bất biến?

Cho:

```java
final List<String> names = new ArrayList<>();
names.add("A");
```

**Câu hỏi:** việc gọi `add` có hợp lệ? Dữ liệu có bất biến không?

**Đáp án:** `add` hợp lệ; `final` chỉ ngăn gán lại biến `names`, không ngăn sửa `ArrayList`. Muốn một snapshot danh sách không cho sửa, cần `List.copyOf(names)` hoặc một cấu trúc immutable phù hợp.

### Bài 2 — phân biệt unmodifiable view và snapshot

```java
List<String> original = new ArrayList<>(List.of("A"));
List<String> view =
    Collections.unmodifiableList(original);
List<String> snapshot = List.copyOf(original);

original.add("B");
```

**Câu hỏi:** `view` và `snapshot` chứa gì?

**Đáp án:** `view` phản ánh `[A,B]` vì trỏ tới backing list; `snapshot` giữ `[A]` vì tạo ảnh chụp cấu trúc độc lập với sửa đổi tiếp theo của nguồn mutable. Cả hai đều không cho sửa **qua chính kết quả**.

### Bài 3 — nhận diện shallow copy

```java
MutableNode node = new MutableNode("A");
List<MutableNode> snapshot = List.copyOf(List.of(node));
node.label = "C";
```

**Câu hỏi:** `snapshot.get(0).label` là gì?

**Đáp án:** `"C"`. `List.copyOf` giữ reference tới `MutableNode`, không copy sâu object con. Muốn không đổi về sau, dùng một `record` chứa `String` hoặc sao chép từng phần tử vào value object.

### Bài 4 — tính độ phức tạp khi copy toàn danh sách

Một vòng lặp thêm \(n\) phần tử. Ở lần thứ \(i\), nó tạo `new ArrayList<>(result)` với `result` đang chứa \(i\) phần tử rồi thêm phần tử mới. Tính bậc tổng số reference được sao chép.

**Đáp án:**

\[
\sum_{i=0}^{n-1} i=\frac{n(n-1)}{2}=O(n^2).
\]

Thay bằng một `ArrayList` cục bộ, thêm tất cả phần tử, rồi `List.copyOf` một lần cho phép xây danh sách với tổng công việc tuyến tính theo \(n\) trong mô hình ArrayList thông thường.

### Bài 5 — viết hàm trả danh sách bất biến

Cho `List<String> raw` gồm các tên không null. Hãy loại tên rỗng sau `strip` và trả kết quả không cho sửa; không được sửa `raw`.

**Đáp án gợi ý:**

```java
static List<String> cleaned(List<String> raw) {
    List<String> local = new ArrayList<>(raw.size());
    for (String text : raw) {
        String value = text.strip();
        if (!value.isEmpty()) {
            local.add(value);
        }
    }
    return List.copyOf(local);
}
```

Hàm sử dụng mutation cục bộ, không lộ buffer, kết quả có snapshot semantics cho cấu trúc danh sách. Nếu nguồn có thể chứa `null`, phải định nghĩa rõ sẽ từ chối hay chuẩn hóa, không âm thầm suy đoán.

### Bài 6 — record chứa mảng

```java
record Data(byte[] bytes) {}
```

**Câu hỏi:** vì sao không thể xem record này là bất biến sâu? Cần sửa gì?

**Đáp án:** caller có thể sửa array đưa vào constructor hoặc array lấy ra qua accessor. Cần copy ở cả hai biên:

```java
record Data(byte[] bytes) {
    Data {
        bytes = bytes.clone();
    }

    @Override
    public byte[] bytes() {
        return bytes.clone();
    }
}
```

Cần xử lý `null` tùy contract (ví dụ `Objects.requireNonNull`). Nếu cần value equality theo nội dung mảng, phải định nghĩa `equals`/`hashCode` nhất quán bằng `Arrays.equals`/`Arrays.hashCode` hoặc đổi representation.

### Bài 7 — mutable local có phải luôn không thuần?

```java
static int sum(int[] values) {
    int local = 0;
    for (int value : values) {
        local += value;
    }
    return local;
}
```

**Câu hỏi:** phép gán `local += value` có tự làm hàm không pure?

**Đáp án:** không. `local` là state riêng của lời gọi, không bị lộ; nếu mảng đầu vào không bị thay đổi trong lúc chạy, hàm trả kết quả xác định theo dữ liệu. Nhưng phép cộng `int` có thể tràn theo số học modulo của Java; nếu hợp đồng yêu cầu phát hiện overflow, thay bằng `Math.addExact` hoặc kiểu số phù hợp. Nếu thread khác sửa array đầu vào đồng thời, tính xác định không còn được bảo đảm.

### Bài 8 — tại sao `CopyOnWriteArrayList` không phải lựa chọn cho mọi tập dữ liệu?

Một hệ thống có danh sách một triệu phần tử và thêm liên tục hàng nghìn mục mỗi giây. Có nên mặc định dùng `CopyOnWriteArrayList` vì “thread-safe và dễ đọc”?

**Đáp án:** không mặc định. Mỗi thao tác ghi thường sao chép array lớn, gây allocation, băng thông bộ nhớ và memory retention. COW phù hợp hơn cho **read-heavy/write-rare**. Với write-heavy cần cân nhắc concurrent collections, partition, batch updates hoặc mô hình ownership khác rồi đo bằng workload thật.

### Bài 9 — chọn cấu trúc cho lịch sử undo

Một trình biên tập cần giữ 100 phiên bản của một cây tài liệu lớn, nhưng mỗi thao tác thường chỉ thay đổi một nhánh nhỏ. Nên xét chiến lược nào?

**Đáp án:** persistent tree hoặc cấu trúc có **structural sharing** đáng cân nhắc; nó có thể tái sử dụng hầu hết các nút bất biến giữa phiên bản cũ và mới. Phải đo cả allocation của các nút mới, memory retained khi giữ nhiều phiên bản, traversal locality và yêu cầu serialization.

### Bài 10 — lỗi do shared mutable Map trong parallel stream

```java
Map<String, Long> totals = new HashMap<>();

sales.parallelStream().forEach(sale ->
    totals.merge(sale.sku(), sale.quantity(), Long::sum)
);
```

**Câu hỏi:** lỗi thiết kế là gì? Nêu hai hướng sửa.

**Đáp án:** `HashMap` mutable bị nhiều thread cập nhật đồng thời, không có bảo đảm thread safety và có thể mất dữ liệu. Có thể (1) dùng Stream tuần tự và map cục bộ, freeze sau khi gộp; hoặc (2) dùng một Collector đúng hợp đồng concurrency, ví dụ `toConcurrentMap` với merge function phù hợp. Cần xét overflow và contention, không chỉ đổi kiểu Map.

### Bài 11 — snapshot với `AtomicReference`

Một class dùng `AtomicReference<List<FeatureRule>>` và `updateAndGet` để thêm rule. Vì sao không nên ghi audit event ngay trong lambda updater?

**Đáp án:** khi nhiều writer cạnh tranh, CAS có thể thất bại, làm hàm updater được đánh giá lại. Audit event có thể được ghi **nhiều lần** trong khi chỉ có một lần update cuối được publish. Lambda cần tránh side effect; đặt audit ở lớp điều phối với cơ chế ghi nhận/thực thi một lần đúng yêu cầu.

### Bài 12 — toàn vẹn của nhiều field

Một ứng dụng lưu `volatile List<Rule> rules` và `volatile long version` rồi cập nhật hai field riêng. Tại sao reader có thể thấy cặp không tương ứng?

**Đáp án:** vì hai lần ghi/đọc riêng **không phải một cập nhật nguyên tử của cả cặp**. Đặt cả hai vào một record bất biến `RuleSnapshot(version, rules)` rồi publish qua một `AtomicReference<RuleSnapshot>`; mỗi lần `get()` đọc một phiên bản nhất quán ở cấp đối tượng.

### Bài 13 — case báo cáo tiền bị tràn

```java
List<Transaction> source = List.of(
    new Transaction("A", "BOOK", Long.MAX_VALUE),
    new Transaction("B", "BOOK", 10L)
);
```

**Câu hỏi:** `TransactionReports.summarize(source)` nên trả một báo cáo số âm hay báo lỗi?

**Đáp án:** theo contract ở mục 17, phải **báo lỗi**; `Math.addExact` ném `ArithmeticException` khi tràn. Không được làm sai báo cáo chỉ để tiếp tục phép tính.

### Bài 14 — đo hiệu năng có công bằng không?

Benchmark A tạo `ArrayList` mutable và trả nó; benchmark B tạo `List.copyOf` snapshot và trả danh sách không cho sửa. A nhanh hơn. Có kết luận được “immutable luôn chậm hơn” không?

**Đáp án:** không. A và B **không có cùng hợp đồng**: mutable output khác immutable snapshot. Muốn đánh giá chiến lược xây dựng, cần so sánh các cách **cùng trả snapshot không cho sửa**, như repeated-copy vs local-builder-then-freeze, đồng thời kiểm tra phân bố input, allocation và GC.

### Bài 15 — đọc file lớn và memory budget

Ứng dụng đọc file hàng chục GB chỉ để đếm số dòng không rỗng. Có cần `Files.lines(path).toList()` để “giữ tính bất biến” không?

**Đáp án:** không. Có thể đọc Stream theo scope `try-with-resources` và dùng một phép tổng hợp:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

static long countNonBlank(Path path) throws IOException {
    try (Stream<String> lines = Files.lines(path)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
```

Kết quả là một `long` (giá trị bất biến theo ý nghĩa), không phải cả danh sách dòng, giúp tránh giữ nội dung file trong RAM. Nguồn vẫn phải đóng; lỗi đọc file cần được truyền/xử lý theo contract chứ không tự coi là file không có dòng.

### Bài 16 — structural sharing có bảo đảm deep immutable?

Hai phiên bản persistent vector chia sẻ các phần tử kiểu `MutableNode`. Một nơi sửa `node.label`. Có còn bảo đảm “phiên bản cũ không đổi” không?

**Đáp án:** về **cấu trúc vector** có thể vẫn đúng, nhưng **giá trị quan sát qua phần tử** thay đổi nếu hai phiên bản dùng chung một `MutableNode`. Structural sharing an toàn để giữ ngữ nghĩa bất biến sâu chỉ khi phần tử được chia sẻ không bị sửa quan sát được hoặc có cơ chế ownership nghiêm ngặt.

### Bài 17 — lựa chọn chiến lược theo workload

Chọn giữa snapshot/COW, mutable local accumulation và persistent data structure cho:

1. Danh sách 40 listener, mỗi phút đọc hàng nghìn lần, mỗi ngày thêm/xóa vài lần.
2. Hệ thống ingest 1 triệu event trong một lô, chỉ cần báo cáo cuối.
3. Lịch sử trạng thái của trình biên tập cần undo 200 bước, mỗi bước đổi một phần nhỏ.

**Đáp án:** (1) COW/snapshot là ứng viên tốt; (2) tích lũy mutable cục bộ rồi freeze một lần, hoặc phân vùng/gộp khi cần; (3) persistent structure với sharing là ứng viên tốt. Cả ba vẫn cần đánh giá kích thước thực, semantics, memory retention và benchmark.

## 25. Checklist thiết kế dữ liệu bất biến trong giới hạn tài nguyên

1. **Xác định giá trị nào cần bất biến ở ranh giới**: API, cache, sự kiện, dữ liệu được chia sẻ giữa thread hay phiên bản lịch sử?
2. **Phân biệt `final` với bất biến đối tượng**: field final không bảo vệ object con mutable.
3. **Xem xét độ sâu của bất biến**: list, map, record, array, object graph có alias nào còn sửa được không?
4. **Chọn snapshot thay vì live view khi cần ổn định theo thời gian**: `List.copyOf` khác `Collections.unmodifiableList`.
5. **Hiểu hợp đồng cụ thể của Java API**: `Stream.toList`, `Collectors.toList`, `List.copyOf` không tương đương hoàn toàn.
6. **Không deep-copy theo phản xạ**: chọn chính xác phần nào cần copy và phần nào là value object đã bất biến.
7. **Không copy toàn collection sau mỗi append** khi mục tiêu chỉ là xây kết quả cuối; kiểm tra nguy cơ \(O(n^2)\).
8. **Dùng mutable local buffer khi phù hợp**: không lộ reference đang được sửa và chỉ freeze một lần ở biên.
9. **Giữ quyền sở hữu rõ**: ai được sửa input, output, builder, backing array và object con?
10. **Nếu cần nhiều phiên bản, cân nhắc structural sharing** thay vì lặp full copy; xác minh độ phức tạp của loại cấu trúc cụ thể.
11. **Nếu nhiều đọc/ít ghi, cân nhắc COW/snapshot publication**, nhưng đo memory retention và chi phí khi ghi.
12. **Nếu nhiều ghi, cân nhắc owned mutable state/concurrent structures/batching** thay vì mỗi event tạo full snapshot.
13. **Không dùng mutable shared accumulator trong parallel stream** trừ khi API và chiến lược đồng bộ được thiết kế đúng.
14. **Dùng safe publication khi chia sẻ giữa thread**: `AtomicReference`, `volatile`, khóa hoặc cơ chế theo Java Memory Model.
15. **Không đặt side effect trong CAS updater**: lambda có thể bị đánh giá lại khi contention.
16. **Nhóm nhiều field cần nhất quán trong một snapshot object** nếu caller phải đọc chúng như một phiên bản nguyên tử.
17. **Quản lý phiên bản cũ**: cache/history/iterator có thể kéo dài live set và GC pressure.
18. **Đánh giá representation**: primitive arrays, boxing, locality, pointer chasing, bộ nhớ ngoài heap và quyền sở hữu.
19. **Không bỏ qua số học và lỗi dữ liệu**: xử lý overflow, `null`, kết quả dở dang và hợp đồng fail-fast/partial result.
20. **Không đồng nhất bất biến với I/O không chặn hay transaction**: nguồn dữ liệu, cursor/file và nhất quán ở hạ tầng cần chính sách riêng.
21. **Đo đúng workload bằng JMH hoặc phép đo ứng dụng phù hợp**: warm-up, fork, allocation, GC, throughput và tail latency.
22. **Chỉ so sánh các implementation có cùng semantics** về mutability, thứ tự, độ chính xác, xử lý lỗi và snapshot.
23. **Viết test cho aliasing, invariant và concurrency**: input không đổi, output không bị sửa, nested values, overflow và version consistency.
24. **Ưu tiên thiết kế dễ hiểu và đúng hợp đồng**: tối ưu chỉ sau khi có dữ liệu đo được và ràng buộc tài nguyên rõ ràng.

**Kết luận:** Dữ liệu bất biến giúp giảm aliasing, đơn giản hóa chia sẻ, kiểm thử và suy luận — nhưng **tạo bản sao toàn bộ ở mọi bước không phải cách duy nhất để đạt những lợi ích ấy**. Khi chỉ cần một kết quả cuối, **mutable local accumulator rồi tạo snapshot bất biến** thường là thiết kế cân bằng. Khi cần nhiều phiên bản sống đồng thời, **persistent data structures với structural sharing** có thể tiết kiệm copy; khi đọc nhiều và ghi hiếm, **copy-on-write** có thể thuận lợi. Mỗi phương án mang theo chi phí bộ nhớ, GC, truy cập cache, tài nguyên và đồng thời khác nhau. Hãy bảo toàn **hợp đồng quan sát được**, chọn cấu trúc theo **workload thực**, và dùng **benchmark cùng kiểm thử** để quyết định thay vì biến “immutable” hoặc “mutable” thành một khẩu hiệu tuyệt đối.
