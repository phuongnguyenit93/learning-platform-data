# Giới hạn của sơ đồ heap/stack đơn giản khi giải thích chương trình

Sơ đồ “biến cục bộ nằm trên stack, object nằm trên heap” là cách nhập môn hữu ích, nhưng nó chỉ mô tả một phần mô hình bộ nhớ của Java. Nếu dùng sơ đồ này như bản đồ chính xác về cách JVM lưu mọi giá trị, bạn có thể kết luận sai về vị trí object, vòng đời dữ liệu, chi phí cấp phát, garbage collection hoặc tính an toàn khi nhiều luồng cùng truy cập.

Đặc tả JVM (JVMS) định nghĩa các vùng dữ liệu runtime ở mức trừu tượng. JVM cụ thể như HotSpot có thể tổ chức chúng bằng các cấu trúc vật lý khác, rồi JIT còn có thể tối ưu khiến một số biến hoặc object không còn tồn tại theo hình dạng mà mã nguồn gợi ý. Ngoài heap và stack còn có method area, runtime constant pool, program counter, native memory, code cache và các vùng phục vụ GC.

Bài học này thuộc chương **Vùng nhớ runtime** của module RUNTIME_JVM_RUNTIME. Mục tiêu là biết sơ đồ heap/stack giải thích được điều gì, bỏ sót điều gì, và chọn công cụ phù hợp để kiểm chứng khi cần phân tích runtime thực tế.

Sau bài học, bạn có thể:

- Phân biệt mô hình runtime data areas trong JVMS với bố trí bộ nhớ của một JVM cụ thể.
- Giải thích frame, local variables, operand stack và reference ở mức bytecode.
- Nhận diện aliasing, object graph và sự khác nhau giữa phạm vi biến với vòng đời object.
- Giải thích vì sao JIT có thể inline, loại bỏ allocation hoặc scalar-replace object.
- Phân biệt Java heap với native memory và hiểu giới hạn của `-Xmx`.
- Hiểu vì sao sơ đồ heap/stack không mô tả đầy đủ GC reachability, Java Memory Model và hiệu năng.
- Chọn heap dump, thread dump, GC log, JFR, NMT hoặc JOL cho câu hỏi cần trả lời.

## 1. Sơ đồ heap/stack đơn giản có ích ở đâu?

Khi học Java, ta thường vẽ một stack frame chứa biến cục bộ và một heap chứa object. Ví dụ:

```java
class User {
    String name;
}

static void greet() {
    int count = 1;
    User user = new User();
    user.name = "An";
}
```

Một sơ đồ khái niệm có thể là:

```text
Thread stack                         Java heap
┌────────────────────────┐           ┌──────────────────────────┐
│ greet() frame          │           │ User object              │
│                        │           │ name ────────────────────┼──┐
│ count = 1              │           └──────────────────────────┘  │
│ user ─────────────────┼─────────────────────────────────────────┘
└────────────────────────┘                                         │
                                                                    ▼
                                                            String object "An"
```

Sơ đồ này hữu ích để giải thích một số ý tưởng ban đầu:

- Lời gọi phương thức tạo ngữ cảnh thực thi riêng cho lần gọi đó.
- Biến cục bộ có thể giữ giá trị primitive hoặc reference.
- Một reference có thể trỏ đến object được tạo trong heap.
- Object có thể chứa reference đến object khác, tạo thành một object graph.
- Nhiều reference có thể cùng trỏ đến một object.

Nhưng đây là **mô hình giảng dạy**, không phải ảnh chụp địa chỉ bộ nhớ thật. JVMS không yêu cầu mọi biến cục bộ phải nằm ở một vùng RAM vật lý gọi là stack, cũng không yêu cầu mọi object được tạo trong mã nguồn luôn có một block heap riêng còn tồn tại trong lúc chạy.

## 2. JVM định nghĩa các vùng dữ liệu runtime nào?

JVMS mô tả các runtime data areas để định nghĩa hành vi thực thi. Một số vùng được chia sẻ giữa các thread, một số gắn với từng thread.

```mermaid
flowchart TB
    subgraph Shared[Chia sẻ giữa các thread]
        H[Heap: objects và arrays]
        M[Method area: class metadata ở mức logic]
        C[Runtime constant pools]
    end
    subgraph T1[Thread A]
        P1[PC register]
        S1[JVM stack: frames]
        N1[Native method stack, nếu tách riêng]
    end
    subgraph T2[Thread B]
        P2[PC register]
        S2[JVM stack: frames]
        N2[Native method stack, nếu tách riêng]
    end
    S1 --> H
    S2 --> H
    M --> C
```

Đây là sơ đồ logic theo JVMS. Cách một JVM triển khai các vùng này, vị trí vật lý và cách tối ưu có thể khác nhau.

### 2.1. Heap

Heap là vùng dữ liệu runtime được chia sẻ giữa các thread, nơi JVMS mô tả việc cấp phát cho các class instance và array. Heap được quản lý bởi garbage collector hoặc cơ chế quản lý bộ nhớ của JVM cụ thể. Dung lượng heap có thể tăng/giảm trong giới hạn cấu hình và tài nguyên môi trường.

Heap không phải là “kho object bất biến”. Object được tạo, trở nên reachable hoặc unreachable, có thể được di chuyển bởi collector, và vùng nhớ của object đã chết có thể được tái sử dụng. Địa chỉ vật lý của object không phải một phần của hợp đồng Java.

### 2.2. JVM stack và frame

Mỗi thread có một JVM stack logic. Mỗi lần gọi phương thức, JVM tạo frame cho lần gọi đó. Frame có ba thành phần quan trọng trong mô hình JVMS:

- **Local variables array:** chứa tham số và biến cục bộ theo slot.
- **Operand stack:** nơi bytecode đẩy và lấy toán hạng khi thực hiện phép tính/lời gọi.
- **Run-time constant pool reference:** liên kết frame với constant pool của class hiện tại để hỗ trợ dynamic linking.

Frame tồn tại trong suốt lần gọi phương thức theo mô hình thực thi. Khi phương thức kết thúc bình thường hoặc bất thường, frame được loại khỏi stack logic. Nhưng không nên suy ra rằng toàn bộ dữ liệu tương ứng luôn nằm trong một block stack vật lý theo đúng hình vẽ; interpreter và JIT có thể dùng cách biểu diễn khác nhau.

### 2.3. PC register

Mỗi thread có PC register theo mô hình JVMS. Khi đang thực thi một phương thức Java, nó biểu diễn địa chỉ lệnh bytecode đang được thực hiện hoặc vị trí tương ứng. Khi thực thi native method, giá trị PC theo JVMS không được định nghĩa theo cùng cách.

PC register không phải một biến Java mà chương trình có thể đọc trực tiếp. Nó là một phần của trạng thái thực thi mà JVM quản lý.

### 2.4. Method area và runtime constant pool

Method area là vùng logic dùng để lưu cấu trúc theo class, chẳng hạn metadata về class, method, field, bytecode và runtime constant pool. Runtime constant pool là biểu diễn runtime của constant pool trong class file, gồm literal và symbolic references cần cho resolution.

JVMS không bắt buộc method area phải là một vùng RAM vật lý cụ thể. Trên HotSpot hiện đại, phần lớn class metadata được quản lý trong **Metaspace**, vốn sử dụng native memory; class metadata không đơn giản là một phần của Java heap. Một số dữ liệu liên quan đến class, chẳng hạn đối tượng `java.lang.Class` (class mirror), lại là object trên heap. Vì vậy, nói “mọi thông tin class nằm trong heap” hoặc “mọi thứ về class nằm trong Metaspace” đều quá đơn giản.

### 2.5. Native method stacks

JVMS mô tả native method stacks để hỗ trợ phương thức native. Một JVM có thể dùng stack native riêng, dùng chung cấu trúc với JVM stack hoặc không cần tách vùng theo cùng cách. Các chi tiết như kích thước stack nền tảng và cách cấp phát thread phụ thuộc implementation, hệ điều hành và cấu hình.

## 3. Biến cục bộ không đồng nghĩa với “giá trị luôn nằm trên stack”

Trong mã nguồn, biến cục bộ là tên gắn với giá trị trong phạm vi phương thức hoặc block. Ở mức bytecode, local variables array là cấu trúc của frame. Khi chạy interpreter, JVM có thể biểu diễn giá trị theo các slot của frame. Khi JIT biên dịch, giá trị có thể nằm trong CPU register, được tính lại khi cần hoặc bị loại bỏ nếu không còn cần thiết.

Ví dụ:

```java
static int add(int left, int right) {
    int result = left + right;
    return result;
}
```

Bytecode có thể dùng các lệnh load/store local variable và phép cộng. Nhưng mã máy tối ưu có thể chỉ cộng hai register rồi trả kết quả; không nhất thiết tạo một ô nhớ vật lý riêng cho `left`, `right` và `result`.

Một số điểm cần nhớ:

- Primitive local và reference local đều thuộc trạng thái frame ở mức logic.
- Primitive field nằm trong object hoặc class storage tương ứng, không phải cứ primitive là ở stack.
- Biến local có thể được giữ trong register hoặc bị tối ưu bỏ nếu compiler chứng minh được điều đó an toàn.
- Debugger có thể không hiển thị một local ở mọi vị trí trong mã đã JIT vì biến đã bị tối ưu hoặc không có vị trí vật lý ổn định.
- `long` và `double` chiếm hai slot liên tiếp trong mô hình local-variable array của JVMS, dù cách biểu diễn vật lý phụ thuộc implementation.

Vì vậy, câu “primitive nằm trên stack” không phải quy tắc đúng cho mọi primitive. Nơi lưu phụ thuộc biến đó là local, field, phần tử array, static field hay giá trị đã được tối ưu trong mã máy.

## 4. Reference không phải bản thân object

Với:

```java
User first = new User();
User second = first;
second.name = "Binh";
```

`first` và `second` là hai biến reference. Sau phép gán, cả hai biểu diễn cùng một tham chiếu đến cùng object. Thay đổi qua `second` được quan sát khi đọc qua `first`.

```text
Frame / local state                 Object graph
┌──────────────────────┐            ┌──────────────────────┐
│ first ───────────────┼───────────►│ User                 │
│ second ──────────────┼───────┐    │ name = "Binh"        │
└──────────────────────┘       └───►└──────────────────────┘
```

Hai reference có thể alias cùng object. Điều này quan trọng khi đọc code, phân tích mutation và tìm nguyên nhân data race.

### 4.1. Reference không phải địa chỉ được Java bảo đảm

Ở mức ngôn ngữ, reference là giá trị dùng để truy cập object. Java không cung cấp phép toán pointer arithmetic và không bảo đảm reference là địa chỉ native thô. JVM có thể dùng compressed ordinary object pointers (compressed oops), handle hoặc cơ chế nội bộ khác.

HotSpot trên một số cấu hình 64-bit có thể biểu diễn reference bằng compressed oops để giảm footprint. Cách bật, giới hạn heap áp dụng và giải mã phụ thuộc JVM, kiến trúc, kích thước heap và cấu hình. Không nên viết chương trình dựa trên giả định một reference luôn chiếm đúng 4 hoặc 8 byte.

### 4.2. Object graph có thể có nhiều đường tham chiếu

Một object có thể được giữ sống bởi nhiều đường tham chiếu: biến local của nhiều thread, field của object khác, static state, JNI global reference hoặc các GC root khác. Xóa một biến local không có nghĩa object lập tức trở thành unreachable nếu vẫn còn đường tham chiếu khác.

Ví dụ:

```java
static User cached;

static void createUser() {
    User local = new User();
    cached = local;
}
```

Sau khi `createUser()` trả về, frame và biến `local` không còn. Nhưng object `User` vẫn reachable qua `cached`, nên không thể được thu gom chỉ vì phương thức kết thúc.

## 5. Object layout thực tế không được sơ đồ Java bảo đảm

Sơ đồ thường vẽ object như một hộp có các field. Cách vẽ đó giúp hiểu quan hệ dữ liệu, nhưng không nói chính xác object chiếm bao nhiêu byte hoặc field nằm ở offset nào.

Trên HotSpot, một object thường có các thành phần như:

- **Object header:** chứa mark word và thông tin class pointer theo layout cụ thể.
- **Instance fields:** dữ liệu field của object, bao gồm cả field kế thừa theo cách JVM sắp xếp.
- **Padding/alignment:** byte đệm để đáp ứng yêu cầu căn chỉnh hoặc tối ưu layout.

Array còn có header và metadata về độ dài, sau đó là phần tử. Layout thực tế phụ thuộc JVM, phiên bản, kiến trúc CPU, compressed class pointers, alignment và các cờ runtime.

Ví dụ, hai class có cùng số field Java có thể có kích thước object khác nhau vì:

- Kiểu field khác nhau và yêu cầu căn chỉnh khác nhau.
- Object header khác nhau giữa các cấu hình.
- Field có thể được sắp xếp lại bởi JVM theo quy tắc implementation.
- Padding được thêm vào để căn chỉnh object.
- Compressed oops hoặc compressed class pointers làm thay đổi footprint.

Không dùng phép đếm “số field × số byte kiểu dữ liệu” để suy ra chính xác kích thước object. Nếu cần số liệu, đo trên đúng JVM và kiến trúc.

### 5.1. Dùng JOL để quan sát layout

Java Object Layout (JOL) là công cụ thư viện giúp quan sát object layout trên JVM thực tế. Ví dụ minh họa:

```java
import org.openjdk.jol.info.ClassLayout;

User user = new User();
System.out.println(ClassLayout.parseInstance(user).toPrintable());
```

JOL cho biết layout mà runtime đang dùng trong môi trường chạy phép đo. Kết quả có thể khác trên JDK khác, kiến trúc khác hoặc flags khác. Đây là quan sát implementation, không phải bảo đảm của ngôn ngữ Java hay JVMS.

## 6. JIT có thể làm object trong sơ đồ biến mất

Mã nguồn có thể tạo object, nhưng JIT không nhất thiết phải cấp phát một object vật lý nếu có thể chứng minh rằng việc tối ưu không làm thay đổi hành vi quan sát được.

Các kỹ thuật quan trọng:

- **Inlining:** thay lời gọi phương thức bằng phần thân phương thức tại điểm gọi, giúp tối ưu liên thủ tục.
- **Escape analysis:** phân tích object có thoát khỏi phạm vi sử dụng cục bộ hay không.
- **Scalar replacement:** nếu object không cần tồn tại như một identity riêng, JIT có thể thay object bằng các giá trị field độc lập.
- **Dead-code elimination:** loại bỏ phép tính hoặc allocation không ảnh hưởng kết quả quan sát được.
- **Lock elimination/coarsening:** trong một số trường hợp, JIT có thể loại bỏ hoặc gộp thao tác khóa khi chứng minh được an toàn.

Ví dụ:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

static int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
```

Trong một đường chạy được JIT tối ưu, `Point` có thể được scalar-replace: JVM giữ `x` và `y` như giá trị riêng, không cần cấp phát object `Point` đầy đủ trên heap. Đây là khả năng tối ưu, không phải cam kết rằng mọi object không escape đều được loại bỏ trong mọi phiên bản JVM.

### 6.1. Escape analysis không đồng nghĩa “object luôn được chuyển lên stack”

Một cách giải thích phổ biến nhưng sai là: “Nếu object không thoát khỏi phương thức, JVM sẽ cấp phát nó trên stack.” Với HotSpot, escape analysis thường giúp JIT loại bỏ allocation hoặc thay object bằng scalar values; không nên mặc định rằng object đã được chuyển thành một block trên stack.

Nếu object thoát khỏi phương thức:

```java
static Point create(int x, int y) {
    return new Point(x, y);
}
```

caller nhận reference nên object phải tiếp tục tồn tại theo ngữ nghĩa Java. Tuy nhiên, JIT vẫn có thể inline và tối ưu chuỗi sử dụng ở caller nếu chứng minh được object không cần identity vật lý ở ranh giới đó.

### 6.2. Tại sao heap dump có thể không phản ánh mọi `new`?

Heap dump chứa object đang tồn tại trong heap tại thời điểm dump theo cách runtime ghi nhận. Một allocation đã bị JIT loại bỏ hoặc scalar-replace sẽ không nhất thiết xuất hiện như một object riêng. Vì vậy, số lần gọi `new` trong mã nguồn không nhất thiết bằng số object quan sát được trong heap dump hoặc số allocation vật lý.

## 7. Allocation có thể đi qua TLAB

Trong HotSpot, một cách tối ưu cấp phát phổ biến là **Thread-Local Allocation Buffer (TLAB)**. TLAB là một vùng nhỏ bên trong Java heap được dành cho một thread. Khi thread tạo object nhỏ phù hợp, JVM có thể cấp phát bằng cách tăng con trỏ trong TLAB thay vì tranh chấp một cấu trúc cấp phát dùng chung.

Điểm quan trọng:

- TLAB không phải một heap riêng cho thread.
- Object được cấp phát trong TLAB vẫn là object thuộc Java heap và vẫn chịu quản lý của GC.
- Khi TLAB hết chỗ, thread có thể nhận TLAB mới hoặc đi qua đường cấp phát khác.
- Không phải mọi allocation đều dùng TLAB; object lớn hoặc một số trường hợp đặc biệt có thể dùng đường cấp phát khác.

Vì vậy, sơ đồ “heap dùng chung” vẫn đúng ở mức JVMS, nhưng không thể hiện các vùng cấp phát nhanh theo thread bên trong implementation.

## 8. Garbage collection không chỉ nhìn biến local

GC xác định object còn reachable hay không theo tập GC roots và đồ thị tham chiếu. Stack frame là một nguồn có thể chứa reference, nhưng không phải mọi reference xuất hiện trong mã nguồn đều là root tại mọi thời điểm.

Các nguồn GC roots thường gặp trong HotSpot gồm:

- Reference còn sống trong stack/register của các thread đang chạy.
- Static references và dữ liệu gắn với class loader còn sống.
- JNI global references và một số handle runtime.
- Các object/runtime structure được JVM giữ làm root, chẳng hạn monitor hoặc cấu trúc quản lý thread tùy trường hợp.
- Các tham chiếu trong compiled code được mô tả bằng metadata/stack maps tại safepoint.

Tập root chính xác và cách quét là chi tiết của collector/implementation. Không nên xem sơ đồ stack đơn giản là toàn bộ GC root graph.

### 8.1. Phạm vi biến và khả năng thu gom là hai chuyện khác nhau

```java
static Object retained;

static void work() {
    Object value = new Object();
    retained = value;
}
```

Khi `work()` trả về, biến `value` hết phạm vi và frame biến mất. Object vẫn reachable từ `retained` nên còn sống.

Ngược lại:

```java
static void work() {
    Object value = new Object();
    use(value);
    value = null;
}
```

Nếu không có đường tham chiếu nào khác, object có thể trở thành unreachable sau lần sử dụng cuối. Nhưng thời điểm GC thu gom không được bảo đảm trùng với lúc biến rời phạm vi hoặc lúc gán `null`.

JIT còn có thể xác định một reference local không còn được dùng trước khi kết thúc lexical scope. Do đó, một local có thể không còn là GC root dù biến vẫn nằm trong phạm vi mã nguồn. Đây là lý do stack trace/heap dump và debugger cần được hiểu theo thời điểm, safepoint và tối ưu runtime.

### 8.2. Các loại reference làm phức tạp object graph

Java có `SoftReference`, `WeakReference`, `PhantomReference` và `ReferenceQueue`. Chúng có ngữ nghĩa reachability và xử lý riêng, không giống strong reference thông thường.

- Strong reference giữ object reachable theo quy tắc thông thường.
- Weak reference không ngăn object bị thu gom khi chỉ còn weakly reachable.
- Soft reference có chính sách xử lý phụ thuộc memory pressure và implementation.
- Phantom reference hỗ trợ theo dõi sau khi object không còn reachable theo các quy tắc tương ứng; không dùng để truy cập lại object như strong reference.

Một sơ đồ chỉ vẽ mũi tên reference mà không ghi loại reference có thể khiến người đọc hiểu sai thời điểm object đủ điều kiện thu gom.

## 9. Heap không phải toàn bộ bộ nhớ của tiến trình Java

Một ứng dụng Java dùng cả Java heap và native memory. `-Xmx` chỉ đặt giới hạn tối đa cho Java heap; nó không giới hạn toàn bộ resident memory hoặc virtual memory của tiến trình.

Các vùng/nguồn bộ nhớ khác có thể gồm:

| Vùng/nguồn | Mục đích | Có nằm trong Java heap không? |
|---|---|---:|
| Metaspace trên HotSpot | Class metadata | Không; dùng native memory. |
| Thread stacks | Stack của platform threads | Thường là native memory do JVM/OS quản lý. |
| Code Cache | Mã máy do JIT biên dịch | Không; dùng vùng native memory riêng. |
| Direct ByteBuffer | Buffer dữ liệu ngoài heap | Payload nằm ngoài heap; wrapper object vẫn nằm trên heap. |
| JNI/native libraries | Bộ nhớ do mã native cấp phát | Không nhất thiết được GC quản lý trực tiếp. |
| GC structures | Remembered sets, mark bitmap, region metadata và cấu trúc collector | Phần lớn là native/internal memory tùy collector. |
| Class mirror | Đối tượng `java.lang.Class` đại diện class | Là object trên heap trong HotSpot. |

Vì vậy, tiến trình có thể bị hệ điều hành kết thúc do vượt giới hạn container hoặc cạn native memory dù Java heap chưa chạm `-Xmx`.

### 9.1. Ví dụ tổng thể về memory budget

Một cách ước lượng tư duy:

```text
Process memory / container limit
├── Java heap (bounded by -Xmx, plus commitment behavior)
├── Metaspace and class metadata
├── Code cache
├── Platform thread stacks
├── Direct buffers and other off-heap data
├── GC/JIT/JVM native structures
└── Native libraries, agents, allocator overhead and mappings
```

Đây không phải công thức cộng chính xác cho RSS: vùng reserve, commit, shared mappings và cách OS tính memory có thể khác. Nhưng nó cho thấy vì sao chỉ nhìn heap usage không đủ để giải thích memory của tiến trình.

### 9.2. `-Xmx`, `-Xms` và `-Xss` điều khiển gì?

| Tùy chọn | Phạm vi chính | Không nên suy ra |
|---|---|---|
| `-Xms` | Kích thước heap ban đầu/khởi tạo theo JVM. | Không phải tổng RAM mà tiến trình sẽ dùng. |
| `-Xmx` | Giới hạn heap tối đa của JVM. | Không phải giới hạn native memory hoặc RSS. |
| `-Xss` | Kích thước stack cho mỗi platform thread theo implementation. | Không phải kích thước Java heap hay một giới hạn đơn giản cho mọi virtual thread. |
| `-XX:MaxMetaspaceSize` | Giới hạn Metaspace trên HotSpot. | Không giới hạn toàn bộ native memory. |

Khi tạo nhiều platform threads, phần stack native có thể trở thành một phần đáng kể của memory budget. Số thread tối đa còn phụ thuộc OS limits, address space, stack reservation/commit và native memory.

## 10. Platform threads và virtual threads làm sơ đồ stack phức tạp hơn

Với platform thread, JVM thường gắn Java thread với một OS thread. Thread có trạng thái thực thi, PC và stack; stack native của OS/JVM có thể được cấp phát theo cấu hình.

Với virtual threads (được chuẩn hóa từ Java 21), hàng triệu task có thể được biểu diễn bằng virtual thread nhẹ hơn platform thread. Trong HotSpot, virtual thread được mount lên carrier platform thread khi chạy và có thể unmount khi bị park ở các điểm phù hợp. Stack của virtual thread được quản lý dưới dạng stack chunks trên heap thay vì dành một native stack cố định như platform thread.

Điều này cho thấy từ “stack” có thể chỉ cấu trúc thực thi logic chứ không nhất thiết là một vùng native memory cố định. Cần xác định loại thread và phiên bản JVM trước khi diễn giải memory footprint.

## 11. Sơ đồ heap/stack không mô tả Java Memory Model

Sơ đồ heap/stack thể hiện vị trí logic và tham chiếu, nhưng không mô tả đầy đủ cách các thread quan sát thay đổi dữ liệu. Java Memory Model (JMM) định nghĩa các quan hệ về visibility, ordering và happens-before.

Ví dụ:

```java
class Counter {
    int value;
}

Counter shared = new Counter();
```

Nếu hai thread cùng truy cập `shared.value` và có ít nhất một thao tác ghi, nhưng không có synchronization phù hợp, chương trình có thể có data race. Việc reference `shared` nằm trong local variable của mỗi thread không làm object trở thành riêng tư: cả hai local có thể trỏ đến cùng một object trên heap.

### 11.1. Local reference không bảo đảm object thread-confined

```java
static Counter shared;

static void startWork() {
    Counter local = new Counter();
    shared = local;
}
```

Ban đầu `local` là reference local, nhưng khi gán object vào `shared`, object có thể được thread khác truy cập. “Biến ở stack” không có nghĩa “object chỉ thuộc thread đó”.

### 11.2. Happens-before

Một số cơ chế tạo quan hệ happens-before gồm:

- Unlock một monitor happens-before lần lock tiếp theo trên cùng monitor.
- Ghi vào một `volatile` field happens-before lần đọc tiếp theo của cùng field theo quy tắc JMM.
- Các thao tác trước khi gọi `Thread.start()` happens-before các thao tác trong thread mới.
- Các thao tác trong thread happens-before thread khác hoàn tất join thành công trên thread đó.

Sơ đồ bộ nhớ đơn giản không cho biết các quan hệ này. Khi điều tra lỗi concurrency, cần đọc code synchronization, xác định data race và áp dụng JMM; không thể kết luận chỉ bằng việc vẽ các mũi tên heap.

## 12. Những gì sơ đồ đơn giản thường bỏ sót

| Cách vẽ đơn giản | Điều có thể bị bỏ sót hoặc hiểu sai |
|---|---|
| Primitive luôn nằm trên stack. | Primitive có thể là field, array element, static state hoặc register sau JIT. |
| Mỗi `new` tạo một hộp heap tồn tại rõ ràng. | JIT có thể loại bỏ allocation, inline hoặc scalar-replace object. |
| Object nằm ở heap với địa chỉ cố định. | GC có thể di chuyển object; reference không phải địa chỉ vật lý được Java bảo đảm. |
| Biến local ra khỏi scope thì object chết. | Object có thể còn reachable qua field, static state, thread khác hoặc JNI. |
| Mỗi thread chỉ có một stack đơn giản. | Có PC register, frames, native stack, TLAB; virtual threads có stack chunks theo implementation. |
| Heap là toàn bộ memory của Java process. | Metaspace, code cache, stacks, direct buffers và native libraries dùng memory ngoài heap. |
| Mũi tên reference nào cũng giống nhau. | Weak/soft/phantom references có semantics khác strong reference. |
| Hai thread có local variable riêng nên không tranh chấp dữ liệu. | Hai local references có thể cùng trỏ đến một object; JMM quyết định visibility/order. |
| Số byte object tính từ field types. | Header, alignment, padding, compressed references và field layout làm thay đổi footprint. |
| Heap dump hiển thị mọi object từng được tạo. | Heap dump chỉ phản ánh trạng thái heap tại thời điểm dump; allocation bị tối ưu bỏ không xuất hiện. |

## 13. Chọn công cụ theo câu hỏi cần trả lời

Không có một công cụ nào cho biết toàn bộ bộ nhớ JVM. Hãy bắt đầu từ câu hỏi.

| Câu hỏi | Công cụ phù hợp | Điều công cụ cho biết |
|---|---|---|
| Object nào đang chiếm heap? | Heap dump, `jcmd GC.class_histogram` | Class histogram, object graph, retained size và đường đến GC roots. |
| Vì sao một object chưa được thu gom? | Heap dump và dominator/retained-path analysis | Đường tham chiếu giữ object reachable. |
| Heap có đang đầy hoặc GC liên tục không? | GC log, `jcmd GC.heap_info`, JFR | Heap occupancy, pause, allocation/collection events và xu hướng. |
| Thread đang chờ hoặc giữ lock nào? | Thread dump, `jcmd Thread.print`, JFR | Stack trace, monitor/synchronizer và trạng thái thread tại thời điểm ghi nhận. |
| Native memory được phân bổ vào đâu? | Native Memory Tracking (NMT), `jcmd VM.native_memory` | Một số nhóm native allocation do HotSpot theo dõi. |
| Class nào được nạp/đang giữ loader? | `jcmd VM.classloaders`, class-loading log, JFR, heap dump | Class loader, số class và đường tham chiếu giữ loader. |
| Object layout thực tế là bao nhiêu byte? | JOL | Layout theo JVM/kiến trúc/flags đang chạy. |
| JIT có inline hoặc loại bỏ allocation không? | JFR, compiler log, assembly/disassembly tools | Thông tin biên dịch và tối ưu theo runtime; cần diễn giải theo phiên bản. |

### 13.1. Heap histogram và heap dump

```bash
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump /path/to/heap.hprof
```

Histogram cho biết số instance và tổng byte theo class theo cách công cụ cung cấp. Heap dump cho phép phân tích object graph, dominator và retained references. Heap dump có thể lớn, tốn I/O và có ảnh hưởng đến ứng dụng; hãy chọn thời điểm phù hợp.

Heap dump không phải công cụ đo native memory tổng thể. Nếu nghi ngờ direct buffer hoặc native allocation, cần thêm NMT, JFR hoặc công cụ hệ điều hành.

### 13.2. GC và JFR

Trên HotSpot, bật unified GC logging bằng:

```bash
java -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags -jar app.jar
```

JFR có thể ghi allocation, GC, thread park, lock contention, class loading và nhiều sự kiện khác tùy cấu hình. JFR thường hữu ích để liên hệ thời điểm allocation/GC với stack trace và hành vi thread.

### 13.3. Native Memory Tracking

Có thể bật NMT khi JVM khởi động:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Sau đó truy vấn:

```bash
jcmd <pid> VM.native_memory summary
```

NMT có overhead và chỉ theo dõi các nhóm native memory mà HotSpot instrument; nó không nhất thiết bao phủ mọi allocation từ thư viện native bên thứ ba hoặc mọi mapping do OS tạo. Nếu cần so sánh theo thời gian, có thể dùng baseline và summary.diff khi runtime hỗ trợ.

## 14. Bài thực hành: cùng một mã nguồn, nhiều cách nhìn bộ nhớ

Tạo chương trình:

```java
public class MemoryPicture {
    static Object retained;

    static final class Box {
        int value;
        Box(int value) {
            this.value = value;
        }
    }

    static int localOnly(int value) {
        Box box = new Box(value);
        return box.value + 1;
    }

    static void retain() {
        Box local = new Box(42);
        retained = local;
    }

    public static void main(String[] args) {
        System.out.println(localOnly(10));
        retain();
        System.out.println(((Box) retained).value);
    }
}
```

### Bước 1: Vẽ mô hình source-level

Vẽ frame của `localOnly()` có local `value` và reference `box`; object `Box` có field `value`. Đây là mô hình giúp hiểu reference và field.

### Bước 2: So sánh local-only với retained object

`localOnly()` không để lộ reference `box` ra ngoài. JIT có thể tối ưu allocation trong đường chạy nóng, nhưng điều này không được bảo đảm ở mọi lần chạy. `retain()` gán reference vào static field `retained`, nên object có một đường reachable từ static state sau khi frame kết thúc.

### Bước 3: Quan sát bytecode và runtime

```bash
javap -c -p MemoryPicture
```

Đọc các lệnh tạo object, truy cập field và gán static. Sau đó chạy ứng dụng với JFR hoặc công cụ allocation profiling để quan sát allocation thực tế. So sánh kết quả interpreter/warm-up với đường chạy đã JIT nếu môi trường cho phép.

### Bước 4: Quan sát heap

Chạy ứng dụng đủ lâu để attach bằng `jcmd`, lấy class histogram hoặc heap dump. Tìm `MemoryPicture$Box` và kiểm tra instance còn reachable qua static field `retained`.

### Bước 5: Quan sát native memory

Chạy lại với `-XX:NativeMemoryTracking=summary`, lấy `VM.native_memory summary`, rồi so sánh với heap usage. Không kỳ vọng tổng các nhóm NMT bằng RSS chính xác; hãy ghi rõ công cụ và cách đo.

### Bảng ghi nhận

| Quan sát | Mô hình source-level | Dữ liệu runtime cần kiểm chứng |
|---|---|---|
| `Box` trong `localOnly()` | Có lệnh `new Box(value)`. | JIT có thể giữ allocation hoặc tối ưu bỏ/scalar-replace. |
| `Box` trong `retain()` | Reference được gán vào static field. | Object còn reachable qua static state sau khi method trả về. |
| Local `box`/`local` | Biến nằm trong phạm vi method. | Có thể ở frame logic, register hoặc không còn được giữ sau tối ưu. |
| Heap usage | Sơ đồ có một object `Box`. | Heap dump chỉ cho biết object thực sự tồn tại tại thời điểm dump. |
| Process memory | Sơ đồ không thể hiện. | Cần đo heap, native memory, thread stacks, code cache và các nguồn khác. |

## 15. Cách vẽ sơ đồ bộ nhớ chính xác hơn

Khi dùng sơ đồ để giải thích một chương trình, hãy ghi rõ nó đang mô tả tầng nào.

### 15.1. Sơ đồ source-level

Mục tiêu: giải thích biến, aliasing, object graph và luồng dữ liệu. Hãy ghi nhãn “reference” thay vì “địa chỉ vật lý”, đánh dấu nhiều reference cùng trỏ đến object và phân biệt field với local.

### 15.2. Sơ đồ JVMS-level

Mục tiêu: giải thích PC register, JVM stack, frame, local variables, operand stack, method area, runtime constant pool và heap. Ghi rõ đây là các vùng logic của đặc tả, không phải layout HotSpot.

### 15.3. Sơ đồ implementation-level

Mục tiêu: phân tích HotSpot cụ thể. Ghi JDK build, hệ điều hành, kiến trúc, collector, flags, compressed oops, Metaspace, code cache, TLAB và loại thread. Dùng JOL, NMT, JFR, heap dump hoặc công cụ hệ điều hành để lấy dữ liệu.

### 15.4. Sơ đồ concurrency-level

Mục tiêu: giải thích tương tác nhiều thread. Vẽ object dùng chung, các reference từ từng thread, lock/volatile/atomic và quan hệ happens-before. Đừng dùng việc “biến nằm trên stack riêng” làm bằng chứng object không thể bị chia sẻ.

Một sơ đồ tốt nên có tiêu đề hoặc chú thích như:

- “Mô hình logic của một lần gọi phương thức”.
- “Object graph khái niệm, không theo tỷ lệ bộ nhớ”.
- “HotSpot JDK 21, 64-bit, G1, trạng thái sau khi warm-up”.
- “Các reference và quan hệ happens-before giữa hai thread”.

## 16. Những kết luận không nên rút ra chỉ từ sơ đồ

| Kết luận vội | Vì sao không đủ căn cứ |
|---|---|
| “Object này chắc chắn nằm trên heap vì mã có `new`.” | JIT có thể tối ưu allocation; cần quan sát allocation runtime. |
| “Biến đã ra khỏi scope nên object được GC.” | Object có thể còn reachable từ đường tham chiếu khác. |
| “Object có đúng kích thước bằng tổng các field.” | Còn header, alignment, padding và compressed references. |
| “Heap còn trống nên process không thể OOM.” | Native memory, Metaspace, direct buffer, thread creation hoặc container limit vẫn có thể cạn. |
| “Mỗi thread có local riêng nên dữ liệu an toàn.” | Local references có thể trỏ cùng object; JMM và synchronization mới quyết định visibility/order. |
| “Một thread tương ứng với một stack native cố định.” | Virtual threads và implementation cụ thể có mô hình stack khác. |
| “Heap dump không thấy object thì mã chưa từng tạo object.” | Object có thể đã được thu gom hoặc allocation bị tối ưu loại bỏ trước thời điểm dump. |
| “Đặt `-Xmx` là đủ để giới hạn memory container.” | `-Xmx` chỉ giới hạn Java heap, không phải toàn bộ process memory. |

## 17. Tự kiểm tra

**Tình huống 1:** Một phương thức tạo `User user = new User()` rồi trả về. Khi frame kết thúc, object có nhất thiết được GC không?

**Gợi ý:** Không. Nếu caller giữ reference trả về hoặc object được lưu ở nơi khác, nó vẫn reachable.

**Tình huống 2:** Một primitive `int` là field của object `Account`. Có thể nói nó nằm trên stack vì là primitive không?

**Gợi ý:** Không. Field thuộc layout của object; kiểu dữ liệu không quyết định biến luôn ở stack.

**Tình huống 3:** JIT tối ưu một object cục bộ bằng scalar replacement. Heap dump có nhất thiết chứa object đó không?

**Gợi ý:** Không. Có thể không có object vật lý riêng để xuất hiện trong heap dump.

**Tình huống 4:** Hai thread có local reference riêng nhưng cùng trỏ đến một `Map`. Có thể xảy ra data race không?

**Gợi ý:** Có. Object `Map` được chia sẻ; cần synchronization hoặc cấu trúc thread-safe theo đúng cách sử dụng.

**Tình huống 5:** Java heap mới dùng 60% `-Xmx` nhưng container bị OOMKilled. Nên xem những gì?

**Gợi ý:** Native memory, thread stacks, Metaspace, direct buffers, code cache, native libraries và container memory limit.

**Tình huống 6:** Có thể dùng heap dump để kết luận chính xác object chiếm bao nhiêu byte trên mọi JVM không?

**Gợi ý:** Không. Layout phụ thuộc implementation; dùng JOL trên đúng runtime để quan sát object layout cụ thể.

**Tình huống 7:** Gán `local = null` có bảo đảm GC chạy ngay không?

**Gợi ý:** Không. Nó chỉ loại bỏ một reference; object chỉ có thể được thu gom khi không còn đường strong-reachable phù hợp và GC quyết định thu gom.

## Kết luận

Sơ đồ heap/stack là công cụ giải thích tốt ở mức nhập môn, nhưng không phải bản đồ vật lý của JVM. JVMS định nghĩa các vùng dữ liệu logic; implementation quyết định cách tổ chức, cấp phát và tối ưu. Reference có thể alias, object có thể sống sau khi frame kết thúc, JIT có thể loại bỏ allocation, GC dựa trên reachability từ nhiều loại root, và process Java còn dùng nhiều nguồn native memory ngoài heap. Khi cần kết luận về footprint, allocation, GC hoặc concurrency, hãy xác định câu hỏi, tầng mô hình và phiên bản runtime rồi dùng heap dump, GC log, thread dump, JFR, NMT hoặc JOL để kiểm chứng.
