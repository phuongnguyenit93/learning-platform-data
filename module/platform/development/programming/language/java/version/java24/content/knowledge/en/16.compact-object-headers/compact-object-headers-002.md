# Mark word, class pointer, alignment và kích thước object header

## 1. Vấn đề cần giải quyết và trạng thái cập nhật

Mỗi đối tượng Java được HotSpot cấp phát trên heap đều có phần **object header** chứa metadata để JVM biết đối tượng thuộc lớp nào, quản lý `synchronized`, nhận diện identity hash code và hỗ trợ garbage collector (GC). Trước Compact Object Headers, trên HotSpot 64-bit với compressed class pointers, header của object thông thường gồm **8 byte mark word + 4 byte class pointer = 12 byte**. Nếu chưa nén class pointer, header có thể là **16 byte**.

Với ứng dụng tạo hàng triệu đối tượng nhỏ, phần metadata lặp lại trên từng đối tượng là chi phí đáng kể. **Compact Object Headers (COH)** gói metadata cần thiết vào **một word 64-bit (8 byte)**, giúp giảm footprint, tăng mật độ dữ liệu trong cache CPU và có thể giảm công việc GC. Đây là thay đổi **bố cục bộ nhớ trong HotSpot**, không đòi hỏi sửa mã nguồn Java hay thay đổi contract của `Object`.

Bài học thuộc chương **Object header nhỏ gọn** của module `JAVA_VERSION_JAVA24`, tập trung đúng bốn khái niệm: **mark word**, **class pointer**, **alignment** và **kích thước object header**. Đặc biệt, một header giảm từ 12 xuống 8 byte **không có nghĩa mỗi object trên heap đều nhỏ đi đúng 4 byte**; alignment có thể làm object tiết kiệm 0 hoặc 8 byte trong những ví dụ cụ thể.

### Trạng thái hiện hành theo JDK (đối chiếu 29/11/2026)

| Phiên bản | JEP và mức độ hoàn thiện | Mặc định trên HotSpot 64-bit | Cách sử dụng phù hợp |
| --- | --- | --- | --- |
| **JDK 24** | [JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450) | **Tắt** | Chỉ bật khi đánh giá tính năng bằng `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders`. |
| **JDK 25 LTS** | [JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): **product/final** | **Tắt** | Có thể bật bằng `-XX:+UseCompactObjectHeaders`, không cần unlock experimental. |
| **JDK 26** | Tính năng product tiếp tục được hỗ trợ | **Tắt** | Bật khi có phép đo và kiểm thử tương thích; không dùng cú pháp experimental cũ. |
| **JDK 27** | [JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534) | **Bật** | Thông thường **không cần tham số nào**; có thể tạm so sánh/rollback bằng `-XX:-UseCompactObjectHeaders`. |

**Lưu ý quan trọng:** JDK 27 đã bật compact headers mặc định. Nhiều bài viết về Java 24–25 vẫn hướng dẫn phải bật thủ công, nhưng đây **không phải yêu cầu mặc định của JDK 27**. Flag tắt `UseCompactObjectHeaders` trên JDK 27 hiện còn dùng được, song Oracle đã thông báo **có kế hoạch deprecate/remove trong tương lai**; không thiết kế hệ thống mới phụ thuộc lâu dài vào legacy layout. JDK 27 cũng đã đưa tùy chọn `UseCompressedClassPointers` vào trạng thái **obsolete**; xem mục 10.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả metadata của **mark word** và vai trò của **class/klass pointer**.
2. Hiểu cách HotSpot thu gọn một header 96-bit hoặc 128-bit thành **64 bit**.
3. Tính **shallow object size** với alignment/padding và giải thích vì sao tiết kiệm không đồng đều.
4. Phân biệt **ordinary object**, **array header**, **instance fields**, **reference fields** và **metaspace**.
5. Bật/tắt hoặc kiểm tra `UseCompactObjectHeaders` đúng trên JDK 24, 25–26, 27.
6. Kiểm chứng bằng Java Object Layout (JOL), `jcmd GC.class_histogram` và A/B benchmark thay vì suy luận chỉ từ số byte header.
7. Tránh phụ thuộc byte offset/bitfield nội bộ khi viết library, agent hay mã JNI/FFM.

## 2. Một Java object nằm trong bộ nhớ như thế nào?

Ở mức mô hình hóa, một object thông thường trên heap có các phần:

```text
+--------------------------+
| Object header            |  Metadata của JVM
+--------------------------+
| Instance fields          |  int, long, references, ...
+--------------------------+
| Internal padding/gaps    |  Có thể có do căn chỉnh từng field
+--------------------------+
| Object-end padding       |  Làm tròn kích thước object theo alignment
+--------------------------+
```

**Header không phải là dữ liệu field do lập trình viên khai báo**, nhưng cũng không phải metadata ở `Class<?>`. Mỗi object có một header của riêng mình. `Klass` metadata của lớp nằm ở vùng quản lý VM (thường là **metaspace**), còn header của object giữ một **tham chiếu/encoding** để tìm metadata đó.

Đối với **mảng**, HotSpot còn phải lưu **array length**. Vì thế array header thông thường trong trường hợp 64-bit có thể gồm mark word, class pointer và thêm 4 byte length; compact layout vẫn cần độ dài mảng, không có nghĩa array header chỉ còn 8 byte.

Ba từ nên phân biệt:

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Header size** | Kích thước metadata ở đầu đối tượng; legacy thường 12 byte, compact 8 byte trên HotSpot 64-bit dùng compressed class pointers. |
| **Shallow size** | Kích thước **chính đối tượng** trong heap: header + fields/array elements + padding. Không tính kích thước các object mà reference trỏ tới. |
| **Retained size** | Dung lượng có thể được giải phóng nếu loại bỏ một object cùng mọi object chỉ còn reachable qua nó; phụ thuộc **đồ thị tham chiếu**, không suy trực tiếp từ header. |

Ví dụ một `ArrayList<Point>` có thể có **một `ArrayList` object, một backing `Object[]` và nhiều `Point` objects**. Giảm header của `Point` có thể hữu ích nhiều hơn việc giảm header của `ArrayList` nếu có hàng triệu `Point`.

## 3. Mark word: 8 byte chứa trạng thái vòng đời object

**Mark word** trong HotSpot 64-bit truyền thống là một word **64-bit** chứa nhiều thông tin runtime. Tùy thời điểm và trạng thái object, các bit có thể được dùng/diễn giải khác nhau:

| Loại metadata | Dùng để làm gì? | Điều cần hiểu |
| --- | --- | --- |
| **Identity hash code** | Nhận diện hash theo identity, liên quan đến `System.identityHashCode(object)` và `Object.hashCode()` mặc định. | Hash identity **không phải khóa duy nhất**, không phải địa chỉ heap bất biến, có thể chỉ được hình thành khi cần. |
| **Lock state/tag bits** | Mã hóa trạng thái khóa monitor/lightweight locking. | `synchronized` vẫn đúng trên compact headers; JVM thay đổi cách quản lý bên trong, không thay đổi ngữ nghĩa Java. |
| **GC age** | Lưu tuổi theo số lần/đợt sống sót của đối tượng trong các collector theo thế hệ. | Không phải thời gian sống tính bằng giây; là metadata GC. |
| **GC forwarding indicator** | Hỗ trợ xác định đối tượng khi GC chuyển vị trí hoặc dùng forwarding metadata. | JVM phải bảo toàn khả năng xác định class khi object được GC/khóa. |
| **Reserved bits** | Dự trữ cho các định hướng VM trong tương lai, gồm Project Valhalla. | Không phải bit ứng dụng được tự ý sử dụng. |

### 3.1. Identity hash code không phải `hashCode()` nghiệp vụ

```java
final class Order {
    private final String id;

    Order(String id) {
        this.id = id;
    }

    @Override
    public int hashCode() {
        return id.hashCode(); // hash theo giá trị, không phải identity hash
    }
}
```

- `order.hashCode()` ở đây tính từ `id`, không đồng nghĩa với dữ liệu lưu trong mark word.
- `System.identityHashCode(order)` yêu cầu hash theo identity, không gọi cách override của `Order`.
- Compact headers **không làm đổi** hợp đồng của `equals`, `hashCode` hay `System.identityHashCode`. Khi debug bộ nhớ, không được dựa vào identity hash code như một pointer hoặc định danh duy nhất xuyên các lần chạy.

### 3.2. Thay đổi mark word không có nghĩa thay đổi concurrency contract

Cách HotSpot ghi lock bits và tổ chức monitor là chi tiết runtime. `synchronized(lock)`, `wait` và `notifyAll` vẫn tuân theo Java Memory Model. Compact headers **không loại bỏ monitor**, cũng không tự chữa deadlock/contended locks.

JDK 24 còn có một cải tiến **khác** là [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491). JEP 491 giải quyết pinning do monitor đối với virtual threads; **không nên nhầm nó với JEP 450**, dù hai cơ chế đều tác động tới HotSpot và liên quan đến đồng bộ.

## 4. Class pointer: object phải biết lớp của chính mình

Trong HotSpot truyền thống, header tách hai vùng:

```text
Legacy object header, HotSpot 64-bit, compressed class pointers:
+---------------------------+-------------------------+
| Mark word: 8 byte         | Klass pointer: 4 byte   |
+---------------------------+-------------------------+
                 Tổng: 12 byte (96 bit)

Legacy object header, nếu class pointer không nén:
+---------------------------+-------------------------+
| Mark word: 8 byte         | Klass pointer: 8 byte   |
+---------------------------+-------------------------+
                 Tổng: 16 byte (128 bit)
```

**Klass pointer** là một giá trị do VM mã hóa để truy cập metadata của lớp tại runtime. Nó cần thiết cho những thao tác như kiểm tra kiểu, dispatch phương thức, đọc thông tin lớp và quét object theo layout phù hợp.

Trên HotSpot 64-bit, class pointer thường được nén:

- **Narrow Klass** truyền thống lưu encoding **32-bit** (4 byte), không phải con trỏ máy 64-bit đầy đủ.
- VM có cơ chế giải mã encoding thành địa chỉ `Klass` trong vùng metadata.
- Đây là khái niệm **khác** với **compressed ordinary object pointers (compressed oops)**: compressed oops tác động đến các **reference trong fields/arrays**, không phải class pointer trong header.
- Việc **nén class pointer** không làm biến mất `Class<?>` objects trong chương trình và không giảm kích thước metadata lớp theo cùng tỉ lệ.

Tại sao vẫn có khoảng trống để nén tiếp? Mark word kiểu cũ có những bit không cần dùng thường xuyên. Compact headers tận dụng khoảng trống đó và **thay cách mã hóa class pointer** từ khoảng 32 bit xuống còn **22 bit** trong word chung.

## 5. Compact 64-bit header: mark word và class pointer thành một

Khi bật Compact Object Headers, HotSpot giữ metadata class **bên trong cùng một mark word 64-bit**. Không còn một vùng `klass` riêng 4 byte sau mark word đối với object thường.

### 5.1. Sơ đồ bit của một compact header trên HotSpot 64-bit

```text
Các bit từ cao (63) đến thấp (0)

+------------+------------------+------------+---------+------------+----------+
| klass 22 b | identity hash 31 | reserve 4  | age 4   | self-fwd 1 | lock 2   |
+------------+------------------+------------+---------+------------+----------+

        22          31                4         4           1           2
                         Tổng: 64 bit = 8 byte
```

| Trường bit | Bề rộng | Chức năng |
| --- | ---: | --- |
| `klass` | **22 bit** | Compressed class pointer để tìm metadata kiểu. |
| `hash` | **31 bit** | Identity hash code, không bị rút bớt so với encoding này của mark word. |
| `reserve` | **4 bit** | Không gian để dành cho các hướng phát triển VM, đặc biệt Valhalla. |
| `age` | **4 bit** | Độ tuổi object phục vụ GC. |
| `self-fwd` | **1 bit** | Dấu trạng thái liên quan forwarding trong GC. |
| `lock` | **2 bit** | Tag trạng thái khóa/monitor. |
| **Tổng** | **64 bit** | Tất cả nằm trong **một word 8 byte**. |

Biểu đồ này phản ánh cách biểu diễn trong **HotSpot/JEP 450–534**, không phải một cam kết về vị trí bit trong **Java Language Specification**. Không nên viết Java app/JNI code giả định các vị trí bit trên sẽ giữ nguyên vĩnh viễn.

### 5.2. Vì sao thu hẹp `klass` xuống 22 bit?

22 bit cho phép khoảng **2²² = 4.194.304** mã có thể biểu diễn. Cơ chế mã hóa class pointer được thay đổi để phù hợp với không gian này, và implementation có giới hạn liên quan đến số lớp mà JVM có thể nạp với compact headers. Đây là một **ràng buộc vận hành thực sự** với ứng dụng tạo cực nhiều class động; không phải vấn đề của hầu hết ứng dụng doanh nghiệp thông thường.

**Không hiểu nhầm:** 22 bit **không phải** địa chỉ metadata trong hệ thống 64-bit bị “cắt mất 42 bit” một cách tùy tiện. Đây là **encoded pointer**, JVM giải mã bằng cơ chế nội bộ. Cũng không có nghĩa mọi ứng dụng Java được phép giả định 4 triệu class là quota chuẩn của Java SE.

### 5.3. Hash, locking và GC vẫn phải hoạt động

Bởi class pointer đã nằm bên trong mark word, thao tác khóa và GC **không được ghi đè bừa toàn bộ word rồi làm mất `klass`**. HotSpot đã điều chỉnh cách xử lý lightweight locking, monitor inflation và forwarding để những metadata cần thiết vẫn có thể được truy cập.

Kết quả mong muốn là **bảo toàn semantics Java**:

- `synchronized` vẫn bảo vệ critical section.
- `System.identityHashCode` vẫn ổn định với cùng object trong vòng đời đó.
- GC vẫn di chuyển, quét và truy cập đúng metadata lớp.
- `instanceof`, reflection, virtual method dispatch vẫn hoạt động.
- Ứng dụng không cần biết object đang dùng legacy hay compact header.

Đây là lợi ích kiến trúc: JVM giảm chi phí metadata mà không buộc lập trình viên tái cấu trúc các lớp để nhận về tính đúng tương đương.

## 6. Alignment: vì sao header giảm 4 byte mà object có thể giảm 0 hoặc 8 byte?

**Alignment** là yêu cầu kích thước/địa chỉ object phù hợp một ranh giới byte. Trên nhiều cấu hình **HotSpot 64-bit**, `ObjectAlignmentInBytes` thường là **8 byte**, dù có thể thay đổi theo JVM flags và nền tảng.

Nếu biết tổng số byte header + fields + các khoảng đệm bên trong, có thể mô hình hóa:

```text
shallowSize = alignUp(headerBytes + fieldsBytes + internalPaddingBytes,
                      objectAlignmentBytes)

alignUp(n, a) = ((n + a - 1) / a) * a    (với n, a là số nguyên dương)
```

Đây là **mô hình minh họa**. HotSpot có thể sắp xếp lại field và thêm padding để đảm bảo alignment từng loại field, kế thừa superclass và các yêu cầu VM khác. Cần đo layout thực tế thay vì áp dụng công thức một cách mù quáng với mọi class.

### 6.1. Bốn ví dụ ở cấu hình alignment 8 byte

Giả sử HotSpot 64-bit, compressed class pointers trước khi bật, trường `int` có kích thước 4 byte, và layout field phù hợp ví dụ:

| Kiểu object | Tổng trước alignment (legacy) | Shallow size legacy | Tổng trước alignment (compact) | Shallow size compact | Tiết kiệm/object |
| --- | ---: | ---: | ---: | ---: | ---: |
| `new Object()` (không có fields) | 12 | **16** | 8 | **8** | **8 B** |
| `class OneInt { int x; }` | 12 + 4 = 16 | **16** | 8 + 4 = 12 | **16** | **0 B** |
| `class Pair { int x, y; }` | 12 + 8 = 20 | **24** | 8 + 8 = 16 | **16** | **8 B** |
| Một object có fields 12 B sắp được liên tiếp | 12 + 12 = 24 | **24** | 8 + 12 = 20 | **24** | **0 B** |

Đây là câu trả lời cho một ngộ nhận phổ biến:

> **Giảm header 4 byte không đồng nghĩa giảm shallow size 4 byte.** Vì làm tròn tới bội số 8, một vài object giảm **8 byte**, vài object **không giảm byte nào**, và kết quả của class phức tạp còn phụ thuộc cách HotSpot đặt các fields.

Nếu có 1 triệu object `Pair` như ví dụ, chỉ riêng shallow size của chúng thay đổi từ xấp xỉ **24 MB xuống 16 MB**, giảm **8 MB**. Nhưng toàn bộ heap còn có mảng chứa reference, metadata, các object khác, live set, fragmentation, allocation behavior và GC overhead; **không được suy rằng ứng dụng giảm toàn heap đúng 8 MB** nếu chưa đo.

### 6.2. Padding có thể xuất hiện ở cả giữa fields

Ví dụ:

```java
final class MixedFields {
    byte status;
    long total;
    int count;
}
```

Đừng tính đơn giản `1 + 8 + 4` rồi gắn từng field vào offset theo **thứ tự khai báo**. HotSpot có thể sắp đặt fields để đáp ứng alignment và khai thác khoảng trống. Khi header giảm, offset field và gaps có thể thay đổi. Do đó:

- **Source order không phải cam kết memory layout**.
- Kích thước kiểu nguyên thủy là cơ sở, nhưng **field offset** là quyết định của VM.
- `ObjectAlignmentInBytes=16` (nếu cấu hình được trên JVM cụ thể) có thể cho kết quả khác so với 8.
- Một lớp có nhiều kế thừa/field reference có layout phức tạp hơn bảng minh họa.

**Không hardcode “field đầu tiên luôn ở byte 12”**; nó sai khi compact header mặc định trên JDK 27.

### 6.3. Object header và CPU cache line

Object nhỏ hơn có thể tăng số object nằm vừa trong một trang nhớ hoặc cache line, cải thiện **data locality**, giảm số byte GC phải di chuyển/quét. Nhưng tốc độ xử lý không tăng đúng tỉ lệ phần trăm byte giảm: vẫn còn chi phí truy cập tham chiếu, branch, cache misses, GC policy, contention và logic ứng dụng.

Với mảng lớn chứa dữ liệu nguyên thủy, phần header chỉ chiếm một phần rất nhỏ; ảnh hưởng của compact headers có thể ít hơn nhiều so với ứng dụng giữ hàng triệu node nhỏ.

## 7. Array header, array length và compressed ordinary references

Mảng là đối tượng đặc biệt có trường **length** do JVM quản lý và vùng elements ngay sau phần metadata.

```text
Legacy int[] (HotSpot 64-bit, compressed klass):
  mark (8 B) + klass (4 B) + length (4 B) + int elements + padding
             = 16 B trước khi tính elements

Compact int[]:
  compact header (8 B) + length (4 B) + int elements + padding
             = 12 B trước khi tính elements
```

Giả sử alignment 8 byte:

| Ví dụ mảng | Legacy | Compact | Diễn giải |
| --- | ---: | ---: | --- |
| `new int[0]` | 16 B | 16 B | Header cùng length tiết kiệm 4 B nhưng bị padding bù lại. |
| `new int[3]` | 32 B | 24 B | Legacy: 16 + 12 = 28 → 32; compact: 12 + 12 = 24. |
| `new int[1_000_000]` | Xấp xỉ 4 MB + header | Xấp xỉ 4 MB + header | Tiết kiệm vài byte trên một mảng lớn ít ý nghĩa so với payload. |

**Không áp đặt** các con số này cho mọi VM, mọi alignment hoặc mọi loại mảng. `byte[]`, `Object[]`, `long[]` có kích thước element khác nhau; `Object[]` còn phụ thuộc ordinary reference width (compressed oops).

Phân biệt hai loại nén:

1. **Compressed class pointer**: cách object header trỏ đến metadata `Klass`; compact headers gói encoding còn **22 bit** vào mark word.
2. **Compressed oops**: cách **một trường tham chiếu đến object khác** hoặc một element `Object[]` được lưu; có thể là **4 byte thay vì 8 byte** tùy cấu hình HotSpot. Compact headers không đồng nghĩa với việc thay đổi cơ chế nén ordinary references này.

Ví dụ `Node { Node next; int value; }` có cả **header**, **reference field** và **int field**. Muốn biết node giảm bao nhiêu phải xét tất cả field offsets, ordinary reference compression và alignment.

## 8. Tương tác với `synchronized`, identity hash và garbage collection

Một câu hỏi thực tế: “Bớt byte trong mark word có làm hỏng monitor hoặc GC không?” Theo hợp đồng của tính năng, **không**. JVM thay đổi nội bộ để tương thích semantics cũ.

### 8.1. Ví dụ tính đúng vẫn không đổi

Tệp **`HeaderSemanticsDemo.java`** dưới đây dùng **chỉ Java SE API**; chạy được có hoặc không có compact headers:

```java
import java.util.concurrent.atomic.AtomicInteger;

public final class HeaderSemanticsDemo {
    private static final Object LOCK = new Object();
    private static final AtomicInteger events = new AtomicInteger();

    public static void main(String[] args) {
        Object identity = new Object();
        int before = System.identityHashCode(identity);

        synchronized (LOCK) {
            events.incrementAndGet();
            int inside = System.identityHashCode(identity);
            if (inside != before) {
                throw new AssertionError("identity hash changed");
            }
        }

        int after = System.identityHashCode(identity);
        if (before != after || events.get() != 1) {
            throw new AssertionError("unexpected behavior");
        }

        System.out.println("Identity stable: " + (before == after));
        System.out.println("Events: " + events.get());
    }
}
```

Kết quả mong đợi trên các JDK hỗ trợ:

```text
Identity stable: true
Events: 1
```

Ví dụ không đo kích thước header; nó chỉ minh họa **semantics chương trình không cần thay đổi**. `AtomicInteger` cũng không cần thiết khi mọi cập nhật đều được bảo vệ dưới cùng monitor, nhưng được dùng làm ví dụ quan sát dễ đọc. Trong chương trình phức tạp, giữ một giao thức đồng bộ rõ ràng là điều thiết yếu.

### 8.2. GC vẫn cần tuổi object và loại object

GC thế hệ sử dụng metadata như object age để điều phối promotion; collectors di chuyển object có cơ chế forwarding. Compact header **không xóa** yêu cầu phân loại object theo class, tính heap oop size hay xác định trường tham chiếu để quét.

Mức cải thiện **GC pause**, throughput và CPU sẽ khác theo collector và workload. JEP 519 ghi nhận các thử nghiệm giảm heap usage/CPU ở một số cấu hình SPECjbb và JSON parsing, nhưng **không phải lời hứa 20% heap hay 8% CPU cho mọi ứng dụng**. Cần benchmark trên chính GC được triển khai: G1, ZGC hoặc collector tương ứng.

### 8.3. Các điểm cần kiểm thử thêm

- Mã có nhiều `synchronized` và `System.identityHashCode` trên object sống lâu.
- Ứng dụng dùng GC có nhu cầu di chuyển đối tượng thường xuyên, với nhiều object nhỏ.
- Công cụ agent, profiler, heap analyzer, JNI hoặc JVMTI từng tự phân tích raw object header.
- Công cụ đo size dựa vào offsets, có giả định header legacy là 12 B.
- Framework tạo rất nhiều class động: proxy, bytecode generation, hot reload và custom class loader.

Việc JDK 27 bật compact headers mặc định **không có nghĩa** phải chuyển sang `ReentrantLock`, sửa `equals`/`hashCode`, đổi GC hoặc tắt virtual threads.

## 9. Cờ JVM đúng phiên bản: JDK 24, 25–26 và 27

### 9.1. Java 24: experimental và opt-in

JEP 450 thử nghiệm COH; dùng lệnh:

```bash
java -XX:+UnlockExperimentalVMOptions \
     -XX:+UseCompactObjectHeaders \
     -jar app.jar
```

Dấu `\` dùng để nối dòng trong shell kiểu Linux/macOS; trên Windows PowerShell, dùng **một dòng**:

```text
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

**Không dùng `--enable-preview`**: tính năng này là thay đổi HotSpot **experimental flag**, không phải preview Java language/API. Nếu không bật flag, layout mặc định JDK 24 vẫn là kiểu legacy.

Để đối chiếu, chạy cùng JDK và cùng bản app:

```bash
java -jar app.jar
java -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders -jar app.jar
```

### 9.2. Java 25 LTS và Java 26: product/final, nhưng opt-in

Từ JEP 519, `UseCompactObjectHeaders` là **product option** và không còn yêu cầu `UnlockExperimentalVMOptions`:

```bash
# Baseline mặc định JDK 25/26 (headers chưa compact).
java -jar app.jar

# Bật compact headers để đo.
java -XX:+UseCompactObjectHeaders -jar app.jar
```

JDK 25 là LTS và COH đã **final**, nhưng **mặc định vẫn tắt** (JDK 26 cũng vậy). Khi học về Java 25, đừng nói tính năng “preview” hoặc “experimental” và cũng đừng khẳng định nó mặc định bật.

### 9.3. Java 27: compact headers mặc định được bật

```bash
# Bình thường: Compact Object Headers đã bật.
java -jar app.jar

# Chỉ khi cần A/B test, chẩn đoán hoặc rollback tạm.
java -XX:-UseCompactObjectHeaders -jar app.jar
```

`-XX:-UseCompactObjectHeaders` là **đường thoát tạm thời** cho các môi trường còn công cụ giả định object header cũ. Vì Oracle định hướng bỏ tùy chọn tắt trong bản tương lai, hãy sửa tool/agent để không phụ thuộc header legacy thay vì bắt ứng dụng giữ cờ này mãi.

**CDS archives:** JDK 25 trở lên có các biến thể CDS archive hỗ trợ compact headers; JDK 27 mặc định sử dụng những archive phù hợp với COH. Không cần tự chọn file `classes_coh.jsa` chỉ để sử dụng tính năng thông thường. Khi có AOT cache/CDS archive tự tạo, cần đánh giá tương thích và tạo lại theo JDK/VM configuration phù hợp.

### 9.4. Kiểm tra flag trong runtime thật

Lệnh:

```bash
java -XX:+PrintFlagsFinal -version
```

Tìm `UseCompactObjectHeaders` trong kết quả:

```text
# Ví dụ dạng output, không cam kết vị trí/cú pháp dòng cụ thể:
bool UseCompactObjectHeaders = true  {product} {default}
```

Trên Linux/macOS có thể lọc bằng:

```bash
java -XX:+PrintFlagsFinal -version 2>&1 | grep UseCompactObjectHeaders
```

Trên Windows PowerShell:

```powershell
java -XX:+PrintFlagsFinal -version 2>&1 | Select-String UseCompactObjectHeaders
```

**Đối chiếu với JVM chạy production**, không chỉ `java` nằm trong `PATH` của máy phát triển. Với container/CI, kiểm tra version và flags ngay bên trong runtime image thực tế.

### 9.5. Không dùng hướng dẫn `UseCompressedClassPointers` lỗi thời trên JDK 27

Từ JDK 27, `UseCompressedClassPointers` đã thành **obsolete**. Ví dụ `-XX:-UseCompressedClassPointers` không còn là cách hợp lệ để “so sánh header 16 byte” với JDK 27: HotSpot sẽ báo cảnh báo bỏ qua flag; class pointers được nén theo thiết kế hiện hành.

Thay vì dùng cờ cũ, đối chiếu:

- JDK 27 **compact ON mặc định**: `java -jar app.jar`.
- JDK 27 **compact OFF tạm thời**: `java -XX:-UseCompactObjectHeaders -jar app.jar`.

Không áp dụng mẹo tắt compressed class pointers từ bài viết về JDK 21 hoặc JDK 24 cho môi trường JDK 27.

## 10. Đo thực tế bằng `jcmd GC.class_histogram` và JOL

Chỉ nhìn thấy flag `UseCompactObjectHeaders=true` chưa đủ để kết luận workload giảm heap. Nên có hai lớp kiểm tra:

1. **Layout/size:** trên JVM và cấu hình đang dùng, class cụ thể có shallow size bao nhiêu?
2. **Workload:** toàn ứng dụng có thực sự giảm live heap, allocation rate hoặc GC work không? Có ảnh hưởng throughput/latency không?

### 10.1. Ví dụ Java độc lập để quan sát nhiều object cùng loại

Lưu tệp **`HeaderHistogramDemo.java`** trong môi trường học tập:

```java
public final class HeaderHistogramDemo {
    private static final class Pair {
        final int x;
        final int y;

        Pair(int x, int y) {
            this.x = x;
            this.y = y;
        }
    }

    // Giữ tham chiếu mạnh: các object không bị GC thu hồi
    // trước khi jcmd đếm histogram.
    private static volatile Pair[] keep;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0
                ? 700_000
                : Integer.parseInt(args[0]);

        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        Pair[] pairs = new Pair[count];
        for (int i = 0; i < count; i++) {
            pairs[i] = new Pair(i, i + 1);
        }

        keep = pairs; // Giữ toàn bộ object sống
        long checksum = (long) keep[0].x + keep[count - 1].y;

        System.out.println("PID: " + ProcessHandle.current().pid());
        System.out.println("Instances: " + count);
        System.out.println("Checksum: " + checksum);

        // Cửa sổ để mở terminal thứ hai và đo histogram.
        Thread.sleep(60_000);
    }
}
```

Biên dịch bằng JDK 24+:

```bash
javac --release 24 HeaderHistogramDemo.java
```

Ở **JDK 27**, mở terminal A và chạy:

```bash
# Lần A: compact headers mặc định.
java -cp . HeaderHistogramDemo 700000

# Sau khi quan sát xong, chạy lần B trong tiến trình MỚI:
java -XX:-UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
```

Trong lúc từng tiến trình đang chạy, mở terminal B, thay `<PID>` bằng PID in ra:

```bash
jcmd <PID> GC.class_histogram
```

Tìm lớp **`HeaderHistogramDemo$Pair`** trong kết quả. Lệnh trả về bảng có **`#instances`** và **`#bytes`**; lấy `#bytes / #instances` cho class Pair để ước lượng **shallow bytes mỗi object**.

Với **HotSpot 64-bit, alignment 8 byte** và cách đặt hai `int` thông dụng, kỳ vọng:

```text
                  Compact ON       Compact OFF
Pair instances    700000           700000
Pair size         16 B             24 B
Pair bytes        11200000         16800000
```

Đây là **giá trị minh họa kỳ vọng**, không phải kết quả đã chạy trên máy của bạn. Nó không bao gồm mảng `Pair[]`, class metadata hoặc overhead của ứng dụng. `GC.class_histogram` có thể gây dừng/thao tác GC tốn thời gian; **không dùng không kiểm soát trên production đang phục vụ tải lớn**.

Ở **JDK 25/26**, chạy A/B bằng:

```bash
java -XX:+UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
java -XX:-UseCompactObjectHeaders -cp . HeaderHistogramDemo 700000
```

Ở **JDK 24**, lệnh bật phải thêm `-XX:+UnlockExperimentalVMOptions` trước `-XX:+UseCompactObjectHeaders`; chạy trong môi trường thử nghiệm, không coi là cấu hình production lâu dài.

### 10.2. Đo object layout bằng JOL

[OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/) là công cụ chuyên dụng để quan sát layout/footprint của các object và field. JOL **không phải API Java SE có sẵn trong mọi JDK**; cần lấy bản JOL tương thích từ nguồn đáng tin cậy.

Ví dụ khi đã cấu hình dependency `org.openjdk.jol:jol-core` phù hợp:

```java
import org.openjdk.jol.info.ClassLayout;

public final class JolLayoutDemo {
    static class OneInt {
        int value;
    }

    static class Pair {
        int x;
        int y;
    }

    public static void main(String[] args) {
        System.out.println(ClassLayout.parseClass(Object.class).toPrintable());
        System.out.println(ClassLayout.parseClass(OneInt.class).toPrintable());
        System.out.println(ClassLayout.parseClass(Pair.class).toPrintable());
    }
}
```

Chạy hai lần dưới cùng JVM/JDK với compact ON/OFF; quan sát **instance size**, offsets của fields, header và padding. Một số bản JOL cũ hoặc môi trường hạn chế attach/JVMTI có thể không phân tích đúng layout mới hoặc dùng cơ chế ước lượng. **Cập nhật JOL**, kiểm tra các cảnh báo của tool và đối chiếu với histogram/JVM.

Để phân tích arrays, dùng `ClassLayout.parseInstance(new int[3]).toPrintable()` nếu phiên bản JOL hỗ trợ trường hợp đó.

### 10.3. Histogram đo một class, còn heap cần nhiều hơn

Một class `Pair` có thể giảm mạnh nhưng ứng dụng thực tế có các loại object sau:

- `Integer` hoặc object một `int`: có thể **không giảm shallow size** vì padding.
- Object có hai `int`, một `long` hoặc nhiều node nhỏ: thường có cơ hội giảm rõ.
- Mảng nguyên thủy rất lớn: hiệu quả từ header nhỏ hơn không đáng kể trên mỗi byte dữ liệu.
- Đồ thị có nhiều reference fields: lợi ích phụ thuộc compressed oops, field packing và distribution.
- Custom GC/heap configuration khác: cần kiểm chứng lại.

Đánh giá bằng **JFR**, `-Xlog:gc*`, class histogram trong môi trường thử nghiệm, allocation profiler, used heap sau GC và memory footprint của process. **RSS** có thể không giảm ngay theo live bytes vì heap commit/reserve và chính sách GC.

## 11. Tối ưu bộ nhớ không đồng nghĩa với mọi hoạt động nhanh hơn

Compact Object Headers thường mang đến lợi ích lớn nhất cho ứng dụng có nhiều **object nhỏ và sống đủ lâu** để chiếm live heap, chẳng hạn các node đồ thị, object nghiệp vụ có ít fields, record, request models hoặc dữ liệu ORM.

Bảng quyết định:

| Workload | Kỳ vọng | Cần đo |
| --- | --- | --- |
| Hàng triệu object nhỏ có layout hưởng lợi | Giảm shallow bytes, tăng heap density và có thể giảm GC work | Class histogram, live set, số lần/độ dài pause GC, throughput. |
| Một vài mảng `byte[]`/`int[]` khổng lồ | Header chỉ là một tỷ lệ nhỏ của tổng dữ liệu | Heap footprint thực, memory bandwidth, GC. |
| Object một field `int` | Padding có thể triệt tiêu toàn bộ phần header tiết kiệm | JOL trước/sau, số lượng instances. |
| Mã thường xuyên `identityHashCode`/monitor | Semantics phải giữ nguyên; performance phụ thuộc implementation/JVM | Correctness tests, lock contention, p95/p99, CPU. |
| Agent/JNI/library dựa vào field offset hardcoded | Có rủi ro không tương thích khi layout thay đổi | Smoke tests, instrumentation, native crash monitoring. |
| Ứng dụng có rất nhiều lớp động | Rủi ro giới hạn số class được encode | Class loading metrics, JFR, stress tests. |

Vì tính năng thay đổi low-level representation, các thư viện dùng **`Unsafe`/JVMTI/native agents** cần được xem xét kỹ hơn mã Java thông thường. Mã Java chỉ truy cập field/array qua API hợp lệ thường không cần thay đổi.

**Không coi benchmark của JEP 519 là SLA chung.** Một vài thí nghiệm cho thấy giảm live heap hoặc CPU đáng kể, nhưng con số thực phụ thuộc tỷ lệ object được hưởng lợi, alignment, GC, hardware và workload. Trong nhiều ứng dụng, lợi ích hiệu năng nhỏ hơn nhiễu benchmark nếu chỉ chạy vài vòng.

## 12. Kịch bản nâng cấp JDK 25 → JDK 27: thay đổi default có ý nghĩa vận hành

Một dịch vụ dùng **JDK 25 LTS** có thể đã thử `-XX:+UseCompactObjectHeaders` hoặc chưa bật. Khi chuyển sang **JDK 27**, compact headers được bật mặc định, vì vậy ngay cả **khi source code không đổi**, object footprint và layout có thể thay đổi.

### 12.1. Checklist nâng cấp

1. **Ghi nhận baseline**: JDK vendor/build, GC, `ObjectAlignmentInBytes`, heap sizing, module/agent options và cờ `UseCompactObjectHeaders` trước nâng cấp.
2. **Kiểm tra dependency native/agent**: serializer zero-copy, profiler, APM, JNI/JVMTI, thư viện dùng Unsafe field offsets, class layout tool, heap reader.
3. **Đo A/B trên cùng JDK 27**: mặc định ON, tạm OFF bằng `-XX:-UseCompactObjectHeaders` để cô lập riêng hiệu ứng COH trong điều kiện có thể.
4. **Kiểm thử tính đúng**: serialization, deserialization, synchronization, identity hashing, dynamic class loading và GC stress.
5. **Đo hiệu năng thực**: live heap, allocation rate, GC pause, CPU, throughput, startup và latency percentiles. Một bản JDK nâng cấp có nhiều cải tiến khác, nên tách ảnh hưởng COH khỏi thay đổi GC/JIT.
6. **Đánh giá class loading**: ứng dụng sinh nhiều proxy/lambda/classes động cần test trên workload sát thực.
7. **Cập nhật runbook**: ghi chú JDK 27 compact ON mặc định, warning của `UseCompressedClassPointers` cũ và thời hạn hỗ trợ của cờ tắt.
8. **Chuẩn bị rollback**: nếu một native agent lỗi vì header cũ, sửa/nâng agent là ưu tiên. `-XX:-UseCompactObjectHeaders` chỉ là biện pháp tạm thời còn hỗ trợ trên JDK 27.
9. **Kiểm tra CDS/AOT**: khi runtime/image/flags thay đổi, tạo lại những cache ứng dụng phụ thuộc JDK và xác minh startup.
10. **Thông báo metric**: giảm committed/live heap có thể giúp tăng density, nhưng không tự động làm giảm `-Xmx` hoặc chi phí vận hành nếu sizing không thay đổi.

### 12.2. Tại sao không ép sản phẩm chạy JDK 24 experimental?

JDK 24 hữu ích để hiểu **JEP 450** và cơ chế thiết kế object header. Nhưng nó là non-LTS, bản COH của JDK 24 còn **experimental**. Với sản phẩm hiện đại muốn hưởng lợi từ compact headers, có thể chọn **JDK 25 LTS** (tính năng final, opt-in) hoặc **JDK 27** (tính năng final, default ON) theo chính sách cập nhật, hỗ trợ, kiểm thử và vận hành của doanh nghiệp.

Không sao chép nguyên script `-XX:+UnlockExperimentalVMOptions` của JDK 24 sang JDK 25/27 chỉ vì một bài hướng dẫn cũ; cờ unlock không còn là điều kiện cho COH ở những bản đó.

## 13. Những ngộ nhận cần loại bỏ

| Ngộ nhận | Giải thích đúng |
| --- | --- |
| “Mark word biến mất trong compact header.” | **Không**. Mark word 64-bit vẫn tồn tại, nhưng **chứa cả compressed `klass` pointer**. |
| “Compact chỉ rút mark word 8 byte xuống 4 byte.” | **Sai**. Toàn bộ header thành **một word 8 byte**, thay vì mark 8 + klass 4/8. |
| “Class pointer là `Object` reference thông thường.” | **Sai**. Nó là encoded pointer tới VM `Klass` metadata, khác compressed oops trong fields. |
| “Header giảm 4 byte nên mọi instance giảm đúng 4 byte.” | **Sai**. Padding/alignment có thể khiến một object tiết kiệm **0 hoặc 8 byte**, hoặc kết quả khác theo layout. |
| “`new Object()` với legacy header 12 byte chiếm 12 byte trên heap.” | **Sai**. Với alignment 8 B, shallow size thường **16 B**; compact có thể **8 B**. |
| “Một object với một `int` chắc chắn nhỏ hơn khi compact.” | Không nhất thiết; `12 + 4 = 16` và `alignUp(8 + 4, 8) = 16`. |
| “Mọi array header compact chỉ còn 8 byte.” | **Sai**. Array vẫn có metadata **length**, thường thêm 4 byte trước elements. |
| “`hashCode()` override được lưu trong mark word.” | Mark word liên quan **identity hash**, không phải giá trị tùy ý từ method override. |
| “COH thay đổi `equals`, `synchronized` hoặc memory visibility.” | Không. Tính năng thay đổi VM implementation, giữ nguyên semantics Java. |
| “Compact headers là preview trong JDK 25.” | **Sai**. Đã là **product/final** qua JEP 519, nhưng chưa bật mặc định. |
| “Phải thêm `-XX:+UseCompactObjectHeaders` trên JDK 27.” | **Không**. JEP 534 đã bật mặc định. |
| “Dùng `-XX:-UseCompressedClassPointers` để chuyển về layout cũ trên JDK 27.” | **Sai**. Cờ này đã **obsolete**; dùng `-XX:-UseCompactObjectHeaders` để thử legacy layout còn được hỗ trợ. |
| “Có thể giữ mã đọc header bằng `Unsafe` và offset 12 cố định.” | Không. Layout là chi tiết HotSpot; offset phải được lấy/giải thích đúng theo runtime, tránh hardcode. |
| “Giảm header bảo đảm tiết kiệm 20% memory cho mọi service.” | Không; cần đo object distribution, padding, live heap, allocation và GC. |
| “Bật COH là tối ưu giống AOT, không cần JVM nữa.” | Không; COH tối ưu **bố cục object heap**; AOT class loading/linking tối ưu **startup**, là cơ chế khác. |

## 14. Bài tập, bộ kiểm thử và nguồn chính thức

### 14.1. Bài tập thực hành

1. Vẽ lại layout **legacy 96-bit** và **compact 64-bit**; ghi bề rộng của `klass`, hash, reserved, age, self-forward, lock bits.
2. Dùng alignment 8 B, tính shallow size của object không fields, object có 1 `int`, object có 2 `int`, và `int[3]`. So sánh với bảng trong bài rồi kiểm chứng bằng JOL.
3. Đổi thử `ObjectAlignmentInBytes` trên JVM thử nghiệm (nếu hỗ trợ), giải thích vì sao kết quả thay đổi mà header vẫn 8/12 B.
4. Chạy `HeaderHistogramDemo` trên JDK 27 mặc định và `-XX:-UseCompactObjectHeaders`. So sánh `#bytes/#instances` của `Pair`, giải thích vì sao tổng heap không giảm đúng bằng số byte của Pair.
5. Chạy cùng demo trên JDK 24 **experimental** và JDK 25 **product**. Ghi rõ những flag khác nhau; không xem cú pháp JDK 24 là hướng dẫn triển khai hiện hành.
6. Tạo class có `int`, `long`, `Object` reference và một `byte`, đo offsets trên JOL. Không giả định field order từ source là field order trong heap.
7. So sánh `System.identityHashCode` và `Object.hashCode()` override trong một class, giải thích loại metadata nào có thể liên quan mark word.
8. Chạy `jcmd GC.class_histogram` trên process có hàng triệu tiny objects nhưng **không** trên production đang chịu tải, ghi thời gian và tác động đo đạc.
9. Thiết kế ma trận test cho service JDK 25 → 27 gồm serializer, native agent, virtual threads, monitor, GC và class loading.
10. Nếu memory footprint không giảm khi bật compact, đưa ra ít nhất ba giả thuyết có thể kiểm chứng: distribution objects, padding/alignment, large arrays, ordinary ref compression, GC sizing hoặc instrumentation.

### 14.2. Kiểm tra kỹ thuật trước khi công nhận cải thiện

- [ ] Xác nhận JVM thực sự là **HotSpot 64-bit** hỗ trợ tùy chọn COH.
- [ ] Xác nhận **JDK build** và trạng thái flag, không chỉ đọc tài liệu của bản khác.
- [ ] So sánh **cùng workload, cùng JDK**, một lần ON một lần OFF khi cần A/B.
- [ ] Hiểu rõ layout class và array, alignment, compressed oops và field gaps.
- [ ] Kiểm tra **class histogram/JOL**, không lấy riêng “giảm header 4 B” làm kết quả.
- [ ] Đo **live heap, used heap after GC, CPU/GC, latency và throughput** với mẫu đủ lớn.
- [ ] Đảm bảo Java agents/native libraries không hardcode offsets hoặc diễn giải mark word cũ.
- [ ] Khi upgrade JDK, xem cờ `UseCompressedClassPointers` đã obsolete trên JDK 27.
- [ ] Kiểm tra đúng semantics `synchronized` và identity hash, không dựa vào layout để suy kết quả.
- [ ] Không phụ thuộc vĩnh viễn vào cờ `-XX:-UseCompactObjectHeaders` như một hợp đồng Java SE.

### 14.3. Tài liệu đối chiếu chính thức

- [OpenJDK JEP 450 — Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): thiết kế **JDK 24**, sự khác biệt giữa mark word, klass pointer và compact layout.
- [OpenJDK JEP 519 — Compact Object Headers](https://openjdk.org/jeps/519): thành **product/final** từ **JDK 25**, đánh giá tương thích và kết quả đo.
- [OpenJDK JEP 534 — Compact Object Headers by Default](https://openjdk.org/jeps/534): **JDK 27 bật mặc định**, trạng thái lựa chọn legacy.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): xác nhận chuyển từ experimental sang product.
- [Oracle — Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): mặc định compact, mục tiêu giảm header 96 xuống 64 bit.
- [Oracle — Consolidated JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27all-relnotes.html): `UseCompactObjectHeaders` bật mặc định và `UseCompressedClassPointers` obsolete.
- [Oracle — JDK 25 GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): cách bật và giới hạn số class.
- [Oracle — JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25all-relnotes.html): product flag nhưng mặc định tắt và hỗ trợ CDS archives cho COH.
- [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/): mốc bật mặc định và tác động runtime.
- [Inside Java — Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/): diễn giải kết quả benchmark và phạm vi ảnh hưởng thực tế.
- [OpenJDK Java Object Layout (JOL)](https://openjdk.org/projects/code-tools/jol/): đo shallow size, layout và padding.
- [Oracle — `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `GC.class_histogram` để quan sát heap objects.
- [OpenJDK Project Lilliput](https://openjdk.org/projects/lilliput/): bối cảnh tối ưu object headers của HotSpot.

**Ghi nhớ:** **Mark word** giữ trạng thái identity hash, lock, GC age và forwarding; **klass pointer** giúp HotSpot tìm metadata lớp. Compact Object Headers kết hợp chúng vào **một header 64-bit (8 byte)** với **22-bit compressed klass pointer**, thay cho legacy **12 byte** (hoặc 16 byte không nén). Kích thước **object thực tế** còn phụ thuộc **fields, array length, internal padding và alignment** — vì vậy không thể lấy mức giảm header làm mức tiết kiệm của mọi instance. **JDK 24/JEP 450 là experimental**, **JDK 25/JEP 519 đã final nhưng opt-in**, và **JDK 27/JEP 534 bật compact mặc định**. Hãy đo bằng JOL, histogram, GC và A/B benchmark trên runtime đích, đồng thời tránh hardcode bố cục HotSpot hoặc phụ thuộc cờ legacy đã/chuẩn bị bị loại bỏ.

