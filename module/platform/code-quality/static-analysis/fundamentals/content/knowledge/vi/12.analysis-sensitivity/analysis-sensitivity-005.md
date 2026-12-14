# Độ nhạy theo đối tượng (object sensitivity) ở mức khái niệm

Trong chương **Độ nhạy phân tích** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, ta tìm hiểu một lựa chọn thiết kế quan trọng khi phân tích chương trình hướng đối tượng: **có nên phân tích một phương thức chung cho mọi đối tượng nhận, hay phân biệt kết quả theo đối tượng đã nhận lời gọi?**

**Độ nhạy theo đối tượng** (*object sensitivity*) là một dạng **độ nhạy ngữ cảnh liên phương thức** (*interprocedural context sensitivity*). Ý tưởng cốt lõi là: khi phân tích một lời gọi phương thức instance của Java, công cụ có thể dùng **đối tượng nhận** (*receiver*, giá trị `this` ở trong callee) hoặc **lịch sử đối tượng nhận trừu tượng** để xác định **ngữ cảnh phân tích**. Nhờ vậy, thông tin của những đối tượng khác nhau không phải lúc nào cũng bị trộn vào cùng một trạng thái của phương thức.

Chủ đề có ích với phân tích tĩnh mã nguồn và bytecode Java, call graph, phân tích luồng dữ liệu, points-to, diễn giải trừu tượng, phát hiện `NullPointerException`, rò rỉ tài nguyên và truy vết dữ liệu không tin cậy. Tuy nhiên, object sensitivity **không phải phương thuốc tổng quát**: hiệu quả phụ thuộc vào cách xác định đối tượng trừu tượng, ngữ cảnh cấp phát heap và mục tiêu của từng rule.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **context sensitivity** là gì và vì sao cùng một phương thức Java có thể cần **nhiều ngữ cảnh** phân tích.
2. Phân biệt **context-insensitive**, **call-site-sensitive** và **object-sensitive** bằng ví dụ đơn giản.
3. Diễn giải ý tưởng **1-object sensitivity**, **2-object sensitivity** và **độ sâu k**, đồng thời biết rằng cách định nghĩa chính xác có thể khác nhau giữa các bộ phân tích.
4. Phân biệt **đối tượng runtime**, **đối tượng trừu tượng theo allocation site** và **ngữ cảnh receiver**.
5. Giải thích mối liên hệ giữa object sensitivity, **points-to**, **call graph**, **method summary**, **heap/field sensitivity** và **dynamic dispatch**.
6. Nhận diện lúc object sensitivity có thể giảm *false positive*, lúc nó không giúp, và đánh đổi với **thời gian/bộ nhớ**.
7. Đọc cảnh báo Java có đường gọi qua nhiều lớp, xác định xem sai lệch đến từ **gộp ngữ cảnh**, **gộp đối tượng**, **thiếu mô hình thư viện** hay **đường đi không khả thi**.

## 2. Tại sao cùng một phương thức cần nhiều ngữ cảnh?

Xem lớp Java sau:

~~~java
final class Box {
    private final String text;

    Box(String text) {
        this.text = text;
    }

    String read() {
        return text;
    }
}

class Example {
    void demo(String maybeNull) {
        Box fixedBox = new Box("fixed");   // site A
        Box unknownBox = new Box(maybeNull); // site B

        String fixed = fixedBox.read();
        String unknown = unknownBox.read();

        System.out.println(fixed.length());
        // unknown.length(); // có thể NullPointerException
    }
}
~~~

Ở hai lời gọi `fixedBox.read()` và `unknownBox.read()`:

- **Khai báo phương thức** được phân giải là cùng một `Box.read()`.
- **Đối tượng nhận** khác nhau: một đối tượng tạo tại site A, một đối tượng tạo tại site B.
- **Trạng thái field `text`** có thể khác: object A chắc chắn giữ chuỗi `"fixed"`, object B có thể giữ `null`.
- Giá trị trả về phụ thuộc **field của chính receiver**.

Nếu công cụ chỉ ghi một trạng thái chung cho `Box.read()` theo kiểu “return có thể null” và áp dụng nguyên trạng cho mọi lời gọi, nó có thể báo sai tại `fixed.length()`. Một phân tích biết rõ **đối tượng nhận tại từng call site** có thể chứng minh `fixed` khác null.

Nhưng cần một phân biệt quan trọng: **không phải cứ thấy công cụ phân tích đúng ví dụ này là chứng minh nó dùng object sensitivity**. Một phân tích context-insensitive **có mô hình heap field-sensitive, points-to tốt và summary quan hệ theo `this`** cũng có thể suy ra hai kết quả chính xác. Object sensitivity là **một trong các cơ chế** giúp tránh trộn thông tin, không phải điều kiện cần trong mọi tình huống.

### 2.1. Ngữ cảnh phân tích khác với đối tượng Java

Một lần thực thi thật có đối tượng `fixedBox` và `unknownBox` riêng biệt. Trong phân tích tĩnh:

- **Đối tượng runtime**: một instance Java được cấp phát trong lần chạy cụ thể.
- **Abstract object**: đại diện trừu tượng cho một hoặc nhiều instance runtime; thường ký hiệu theo **allocation site**.
- **Analysis context**: nhãn mà công cụ gắn vào một **bản phân tích phương thức**, ví dụ “`Box.read` khi `this` có thể trỏ đến abstract object A”.

Không có nghĩa công cụ sinh thêm phương thức Java hay bản sao đối tượng runtime. Nó chỉ giữ **nhiều trạng thái/summaries phân tích** cho cùng mã phương thức.

## 3. Context-insensitive và object-sensitive

### 3.1. Không phân biệt ngữ cảnh (context-insensitive)

Với một mô hình đơn giản, công cụ tạo **một** bản phân tích cho `Box.read()`:

~~~text
method: Box.read
context: duy nhất / global

Các receiver có thể gặp: O_A, O_B
Dữ kiện trả về gộp: NON_NULL ∪ MAYBE_NULL
Kết quả thô: MAYBE_NULL
~~~

Khi kết quả chung bị áp dụng không phân biệt từng receiver, cảnh báo tại `fixed.length()` có thể là *false positive*. Cách mô hình hóa chi tiết khác nhau giữa các công cụ; bảng trên chỉ minh họa việc gộp **những thông tin phụ thuộc receiver** quá sớm.

### 3.2. Phân biệt ngữ cảnh theo đối tượng (object-sensitive)

Ở cách nhìn 1-object-sensitive đơn giản, mỗi bản phân tích dùng một **nhãn abstract receiver**:

~~~text
(Box.read, receiver = O_A):
    this.text = NON_NULL
    return = NON_NULL

(Box.read, receiver = O_B):
    this.text = MAYBE_NULL
    return = MAYBE_NULL
~~~

Khi quay về caller:

~~~text
fixedBox.read()   -> summary/context O_A -> fixed NON_NULL
unknownBox.read() -> summary/context O_B -> unknown MAYBE_NULL
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    A["Caller: fixedBox.read()"] --> C1["Box.read @ O_A"]
    B["Caller: unknownBox.read()"] --> C2["Box.read @ O_B"]
    C1 --> R1["return NON_NULL"]
    C2 --> R2["return MAYBE_NULL"]
~~~

Thay vì trộn dữ liệu của A và B tại phương thức được gọi, ta có cơ hội giữ riêng những thông tin quan trọng. **Độ chính xác tăng khi nhãn receiver thực sự phân biệt các đối tượng mà rule quan tâm.**

## 4. Vai trò của `this` và dynamic dispatch

Trong một phương thức instance Java, `this` tham chiếu đến đối tượng nhận. Ví dụ:

~~~java
class Counter {
    private int count;

    Counter(int count) {
        this.count = count;
    }

    int current() {
        return this.count;
    }
}
~~~

Ở biểu thức `a.current()`, `a` là receiver; trong `current()`, `this` chỉ object mà `a` đã tham chiếu tới ở thời điểm gọi. Một phân tích object-sensitive có thể chuyên biệt hóa trạng thái của `this`.

Điều này gắn với **phân giải lời gọi ảo**:

~~~java
interface Handler {
    String handle(String input);
}

final class PassThrough implements Handler {
    public String handle(String input) {
        return input;
    }
}

final class ConstantHandler implements Handler {
    public String handle(String input) {
        return "constant";
    }
}
~~~

Nếu receiver `handler` có thể trỏ đến cả `PassThrough` lẫn `ConstantHandler`, bộ phân tích cần xét các **đích runtime khả dĩ**; static type `Handler` không đủ xác định triển khai.

**Points-to analysis** giúp xấp xỉ tập abstract receiver. Dùng kiểu runtime khả dĩ, bộ phân tích có thể thu hẹp call graph. Sau khi xác định các phương thức đích, **object sensitivity** có thể tiếp tục phân biệt các ngữ cảnh của từng phương thức theo receiver.

Không được đánh đồng ba câu hỏi:

1. **Lời gọi tham chiếu khai báo nào?** Phân giải overload, kiểu và symbol ở thời điểm biên dịch.
2. **Triển khai runtime nào có thể chạy?** Call graph, points-to và dynamic dispatch.
3. **Trong mỗi triển khai, thông tin ngữ cảnh nào được giữ riêng?** Object sensitivity hoặc một chiến lược context sensitivity khác.

## 5. Phân tích points-to cung cấp “đối tượng” nào?

Một phân tích points-to thường ký hiệu:

\[
PT(x) = \{o_1,o_2,\ldots\}
\]

Tập `PT(x)` là các **abstract objects** mà biểu thức tham chiếu `x` có thể trỏ đến. Công cụ thường chọn cách đặt tên abstract object theo **allocation site** (vị trí của `new` trong source/bytecode).

~~~java
class Item {
    void touch() { }
}

static void demo(boolean chooseA) {
    Item a = new Item(); // allocation site A
    Item b = new Item(); // allocation site B
    Item selected = chooseA ? a : b;
    selected.touch();
}
~~~

Một mô hình phân biệt hai site có thể cho:

~~~text
PT(a) = {O_A}
PT(b) = {O_B}
PT(selected) = {O_A, O_B}
~~~

Ở lời gọi `selected.touch()`, bộ phân tích có thể tạo các ngữ cảnh `Item.touch @ O_A` và `Item.touch @ O_B`. Đây là **hai khả năng** phân tích; trong một lần chạy, `selected` chỉ giữ **một tham chiếu**.

### 5.1. Một abstract object có thể đại diện nhiều instance

~~~java
static void repeat() {
    for (int i = 0; i < 100; i++) {
        Item item = new Item(); // luôn cùng allocation site S
        item.touch();
    }
}
~~~

Có thể có 100 đối tượng runtime `Item` khác nhau, nhưng allocation-site abstraction thông thường gộp chúng vào **một** `O_S`. Vì thế, 1-object-sensitive theo `O_S` chỉ có thể tạo **một context `Item.touch @ O_S`**.

**Giới hạn cốt lõi:** object sensitivity không phân biệt được những đối tượng đã bị **mô hình heap gộp chung** chỉ bằng cách tăng số lần xuất hiện của cùng một abstract receiver. Muốn tăng độ chính xác có thể cần **heap abstraction theo ngữ cảnh**, phân tích vùng cấp phát, đối tượng duy nhất, hoặc kỹ thuật khác.

### 5.2. Không suy ra must-alias từ cùng context

Hai biến có `PT(x)=PT(y)={O_S}` không chứng minh rằng chúng chắc chắn tham chiếu **cùng một đối tượng runtime**, vì `O_S` có thể đại diện nhiều instance khác nhau. Do đó, cùng object-sensitive context cũng không chứng minh `x == y` luôn đúng.

Khi đọc cảnh báo, cần phân biệt **“hai receiver có thể thuộc cùng abstract object”** với **“hai receiver chắc chắn là cùng instance”**.

## 6. Ý tưởng k-object sensitivity

Một bộ phân tích có thể dùng **một hoặc nhiều cấp lịch sử đối tượng nhận** để xác định context. Thường gặp cách gọi:

- **1-object-sensitive:** ngữ cảnh instance method được chọn theo **một abstract receiver hiện tại**.
- **2-object-sensitive:** ngữ cảnh có thể phân biệt thêm **một cấp lịch sử receiver/nguồn gốc ngữ cảnh**.
- **k-object-sensitive:** ghi nhớ tối đa `k` phần tử của chuỗi liên quan đến abstract receiver.

Ví dụ ký hiệu khái niệm:

~~~text
Context-insensitive:
    Worker.process @ []

1-object-sensitive:
    Worker.process @ [O_Worker]

2-object-sensitive:
    Worker.process @ [O_Worker, O_Parent]

k-object-sensitive:
    Worker.process @ [O_0, O_1, ..., O_(k-1)]
~~~

**Đây chỉ là ký pháp trực quan**, không phải công thức bắt buộc cho mọi implementation. Có nhiều biến thể về cách sinh context, chọn object allocation context, thứ tự phần tử, xử lý constructor, static methods và cắt độ sâu. Trong nghiên cứu points-to Java, object sensitivity thường gắn với **heap context** và **lịch sử receiver abstract**; các bản triển khai có thể phân biệt giữa *method context length* và *heap context length*.

### 6.1. Tại sao tăng k có thể có ích?

Giả sử chương trình có nhiều **Parent** đối tượng, mỗi Parent tạo một **Worker** trong constructor:

~~~java
final class Worker {
    private final String label;

    Worker(String label) {
        this.label = label;
    }

    String read() {
        return label;
    }
}

final class Parent {
    private final Worker worker;

    Parent(String label) {
        this.worker = new Worker(label); // allocation site W
    }

    String fetch() {
        return worker.read();
    }
}

class Example {
    void run(String maybeNull) {
        Parent safe = new Parent("safe");      // site P1
        Parent unknown = new Parent(maybeNull);// site P2

        String a = safe.fetch();
        String b = unknown.fetch();
    }
}
~~~

Nếu abstract heap **chỉ đặt tên Worker theo allocation site W** mà không kèm ngữ cảnh, hai Worker tạo khi gọi `new Parent(...)` ở hai vị trí khác nhau vẫn có thể bị gộp thành `O_W`. Khi đó, dù áp dụng 1-object sensitivity cho `Worker.read()`, receiver đều trỏ vào `O_W`, và giá trị `label` có thể bị trộn.

Một giải pháp là **context-sensitive heap abstraction**: biểu diễn đối tượng Worker dưới dạng đại diện có kèm ngữ cảnh cấp phát, chẳng hạn:

~~~text
Worker tạo tại W trong ngữ cảnh Parent P1 -> O_(W,P1)
Worker tạo tại W trong ngữ cảnh Parent P2 -> O_(W,P2)
~~~

Lúc này receiver của `Worker.read()` có thể được phân biệt thành hai abstract objects, giúp giữ riêng `"safe"` và `maybeNull`.

**Không kết luận rằng chỉ 2-object sensitivity mới giải được ví dụ này.** Một chiến lược 1-object-sensitive **kết hợp với heap context phù hợp** cũng có thể tách được hai Worker. Ngược lại, tăng method-context depth mà **không cải thiện heap abstraction** có thể vẫn giữ cùng `O_W` và không giúp ích.

### 6.2. Tăng k không luôn tạo thêm kiến thức

Nếu tất cả đường gọi đều bắt nguồn từ cùng một receiver abstract object hoặc các objects bị gộp chung ở allocation site, context dài hơn có thể chỉ lặp lại thông tin giống nhau. Thêm context nhưng không tăng khả năng phân biệt những trạng thái phù hợp với rule thì chỉ tăng chi phí.

## 7. Call-site sensitivity so với object sensitivity

Một chiến lược context phổ biến khác là **call-site sensitivity** (*call-string sensitivity*): phân biệt ngữ cảnh theo **vị trí các lời gọi** gần đây.

Xem:

~~~java
final class Echo {
    String echo(String text) {
        return text;
    }
}

class Demo {
    void run(String maybeNull) {
        Echo shared = new Echo();
        String a = shared.echo("fixed");  // call site C1
        String b = shared.echo(maybeNull); // call site C2
    }
}
~~~

Hai lời gọi dùng **cùng receiver `shared`**. Với 1-object sensitivity dựa trên receiver abstract object, cả hai thường nằm trong **cùng context `Echo.echo @ O_shared`**. Do đó, nếu bộ phân tích nội phương thức chỉ gộp trạng thái tham số, kết quả có thể bị trộn giữa `NON_NULL` và `MAYBE_NULL`.

Một phân tích **1-call-site-sensitive** có thể tạo hai context:

~~~text
Echo.echo @ [C1]
Echo.echo @ [C2]
~~~

Ở ví dụ này, call-site sensitivity trực tiếp phân biệt hai lời gọi dù receiver như nhau. Object sensitivity **không tự giải quyết việc hai lần gọi cùng instance nhận đối số khác nhau**.

Tuy nhiên, một **method summary tham số hóa** kiểu `return == argument` cũng có thể giữ kết quả chính xác tại hai call site mà không cần nhiều context. Cần đánh giá **đúng cơ chế cần thiết** thay vì mặc định độ sâu ngữ cảnh càng cao càng tốt.

### 7.1. Bảng so sánh nhanh

| Đặc điểm | Context-insensitive | Call-site-sensitive | Object-sensitive |
|---|---|---|---|
| Cách gắn ngữ cảnh | Không phân biệt caller/receiver | Theo một hoặc nhiều call site gần nhất | Theo receiver/chuỗi abstract receiver |
| Hai lời gọi **khác receiver** tới cùng method | Dễ bị gộp | Có thể tách nếu call site khác nhau | Có thể tách nếu receiver abstract phân biệt |
| Hai lời gọi **cùng receiver**, khác call site | Dễ bị gộp | Có thể tách | Không tự tách ở mức 1-object |
| Lời gọi qua nhiều lớp/instance | Dữ liệu dễ trộn | Giữ một phần chuỗi call site | Có thể tận dụng cấu trúc đối tượng sở hữu/cấp phát |
| Độ chính xác thực tế | Phụ thuộc heap, summary và miền dữ liệu | Phụ thuộc độ sâu và đường gọi | Phụ thuộc receiver points-to và heap context |
| Chi phí | Thường thấp hơn | Tăng theo số call contexts | Tăng theo số receiver contexts và heap contexts |

**Không có chiến lược nào thống trị trong mọi trường hợp.** Lựa chọn phụ thuộc phong cách chương trình, call graph, thư viện/framework, loại lỗi cần phát hiện và ngân sách phân tích.

## 8. Đừng nhầm object sensitivity với các loại sensitivity khác

Cần phân biệt rõ nhiều trục độ nhạy:

| Tên | Câu hỏi chính | Ví dụ |
|---|---|---|
| **Object sensitivity** | Cùng method được phân tích riêng theo receiver nào? | `accountA.read()` và `accountB.read()` |
| **Call-site sensitivity** | Lời gọi tới cùng method xuất phát từ vị trí nào? | `echo(x)` ở site C1/C2 |
| **Flow sensitivity** | Trạng thái trước/sau phép gán khác nhau không? | `x = a; x = b; use(x)` |
| **Path sensitivity** | Có giữ mối tương quan giữa các điều kiện nhánh không? | `if(flag) x=a; ... if(flag) ...` |
| **Field sensitivity** | Có tách các field khác nhau của một object không? | `user.name` so với `user.email` |
| **Array sensitivity** | Có phân biệt phần tử mảng theo chỉ số không? | `items[0]` so với `items[1]` |
| **Heap sensitivity** | Những runtime objects nào bị gộp vào một abstract object? | Site S, hoặc site S + context P |
| **Type sensitivity** | Ngữ cảnh liên quan đến kiểu của đối tượng nhận ra sao? | Phân biệt theo receiver type thay vì site |
| **Value sensitivity** | Có chuyên biệt hóa theo giá trị/tham số không? | `parse("123")` so với `parse(raw)` |

Chẳng hạn:

~~~java
Box x = new Box("a");
Box y = new Box("b");
Box z = x;
z = y;
use(z);
~~~

**Flow sensitivity** có thể xác định `z` tại `use(z)` đã được gán lại thành `y`. Object sensitivity không tự thay thế việc quan sát **thứ tự các phép gán trong caller**.

Với:

~~~java
if (flag) {
    x = first;
} else {
    x = second;
}

if (flag) {
    x.handle();
}
~~~

Nếu chỉ gộp hai đường ở lần rẽ nhánh đầu rồi quên tương quan với `flag`, bộ phân tích có thể giữ cả `first` và `second` tại lời gọi trong nhánh `flag == true`. Object sensitivity có thể phân tích riêng từng receiver **sau khi** call graph chứa chúng, nhưng không tự chứng minh receiver thứ hai là **không khả thi trên đường này**. Điều ấy thuộc về path sensitivity/điều kiện luồng.

## 9. Object sensitivity tương tác với points-to analysis như thế nào?

Trong phân tích tĩnh hướng đối tượng, **points-to** có thể dùng để biết receiver thuộc abstract objects nào. Object sensitivity lại có thể làm **points-to chính xác hơn** bằng việc tránh gộp kết quả giữa các context.

Quan hệ này đôi khi mang tính vòng:

~~~mermaid
flowchart TD
    A["Points-to: PT(receiver)"] --> B["Các đích gọi động khả dĩ"]
    B --> C["Phân tích callee theo object context"]
    C --> D["Return/heap effects theo context"]
    D --> E["Cập nhật points-to ở caller"]
    E --> A
~~~

Ví dụ:

~~~java
final class Bucket {
    Object value;

    Object get() {
        return value;
    }
}
~~~

Nếu công cụ có hai abstract receivers `O_A` và `O_B` với các field giá trị khác nhau, context-specific summaries của `get()` có thể giúp phân biệt **đích return** theo từng receiver. Nhưng nếu mô hình đã gộp `O_A` và `O_B` thành một abstract object, phương pháp này có thể không đủ.

### 9.1. Method summary theo context

Một cách biểu diễn summary minh họa:

~~~text
Summary Bucket.get @ O_A:
    returnPointsTo = HEAP(O_A, value)

Summary Bucket.get @ O_B:
    returnPointsTo = HEAP(O_B, value)
~~~

Nếu summary không giữ ràng buộc theo `this` và dùng một return points-to duy nhất cho mọi receiver, kết quả có thể quá rộng.

Một **summary quan hệ**, ví dụ `return = this.value`, áp dụng tại từng call site cũng có thể đủ chính xác mà không cần lưu nhiều summary riêng. Hai chiến lược đều có chỗ dùng; không nên nhầm **số bản summary** với **độ chính xác kết quả** một cách máy móc.

### 9.2. Object sensitivity và strong/weak update

Object sensitivity có thể giúp thu hẹp tập abstract objects bị ảnh hưởng bởi một field write:

~~~java
void setValue(String value) {
    this.value = value;
}
~~~

Nhưng **context riêng không tự cho phép strong update** trên abstract heap. Nếu một abstract receiver đại diện nhiều runtime objects, phép ghi field của một đối tượng có thể đòi **weak update** để bảo toàn những giá trị có thể nằm ở các đối tượng khác.

Cần có **bằng chứng vị trí bộ nhớ đủ đơn nhất** mới thực hiện strong update an toàn. Thêm context có thể giúp thu hẹp heap abstraction, nhưng điều kiện singleton runtime/strong update vẫn là câu hỏi riêng.

## 10. Ví dụ Java chạy được: khi nào receiver khác nhau tạo kết quả khác nhau?

Đoạn chương trình sau cho phép quan sát **hành vi runtime**, rồi dùng kết quả để bàn về mô hình phân tích. Nó không phải một công cụ points-to, nhưng đủ minh họa vấn đề cần object-sensitive contexts.

~~~java
public class ReceiverContextDemo {
    static final class Profile {
        private final String label;

        Profile(String label) {
            this.label = label;
        }

        String readLabel() {
            return label;
        }

        String echo(String input) {
            return input;
        }
    }

    public static void main(String[] args) {
        Profile safe = new Profile("known");
        Profile unknown = new Profile(null);

        String first = safe.readLabel();
        String second = unknown.readLabel();

        System.out.println("safe.length=" + first.length());
        System.out.println("unknownIsNull=" + (second == null));

        // Cùng receiver, nhưng hai call site mang input khác nhau:
        String a = safe.echo("hello");
        String b = safe.echo(null);

        System.out.println("echoA=" + a);
        System.out.println("echoBIsNull=" + (b == null));
    }
}
~~~

Chạy với JDK 11+:

~~~bash
javac ReceiverContextDemo.java
java ReceiverContextDemo
~~~

Kết quả:

~~~text
safe.length=5
unknownIsNull=true
echoA=hello
echoBIsNull=true
~~~

### 10.1. Cách giải thích bằng abstract context

Nếu công cụ phân biệt hai đối tượng được tạo ở **hai allocation sites riêng**, một mô hình object-sensitive có thể tạo:

~~~text
Profile.readLabel @ O_safe:
    this.label = NON_NULL
    return = NON_NULL

Profile.readLabel @ O_unknown:
    this.label = NULL
    return = NULL
~~~

Còn với `safe.echo("hello")` và `safe.echo(null)`, **receiver là cùng O_safe**. 1-object sensitivity không tự phân biệt hai lời gọi. Muốn giữ sự khác nhau của các đối số, có thể dùng:

- Summary quan hệ `return == input`;
- Context theo call site hoặc theo giá trị (nếu công cụ hỗ trợ);
- Phân tích caller đủ chính xác khi áp dụng summary tại từng lời gọi.

Một công cụ **flow- và field-sensitive** cũng có thể phân biệt `safe.label` và `unknown.label` mà không dùng nhiều method contexts. Ví dụ chỉ minh họa **cơ hội tăng độ chính xác** chứ không chứng minh một thuật toán cụ thể là bắt buộc.

## 11. Vì sao object sensitivity quan trọng với Java hướng đối tượng?

Trong hệ thống Java thực tế, nhiều thành phần được biểu diễn bằng **instance có state riêng**:

- Service và repository giữ dependency hoặc cấu hình;
- Client HTTP/DB giữ credentials, endpoint và trạng thái kết nối;
- Parser và validator giữ chế độ xử lý;
- Cache giữ dữ liệu phân vùng theo tenant hoặc user;
- Builder, stream, iterator và resource holder giữ trạng thái trong field;
- Handler và strategy triển khai một interface theo cách khác nhau.

Nếu cùng một phương thức instance được gọi trên các receiver khác nhau, kết quả có thể phụ thuộc **field của `this`** hoặc callee mà receiver đang giữ.

~~~java
final class ApiClient {
    private final String endpoint;

    ApiClient(String endpoint) {
        this.endpoint = endpoint;
    }

    String destination() {
        return endpoint;
    }
}
~~~

Khi có nhiều `ApiClient` giữ endpoint khác nhau, việc gộp mọi giá trị `endpoint` của tất cả receivers có thể khiến phân tích thấy những đường kết nối không tồn tại với một client cụ thể. Dùng context và heap abstraction phù hợp có thể hạn chế việc trộn thông tin.

**Không nên mặc định tên lớp `ApiClient` mang nghĩa an toàn hoặc không an toàn.** Quy tắc bảo mật phải dựa vào giá trị, hợp đồng API, dữ liệu nguồn và nơi sử dụng thực tế.

## 12. Ví dụ liên phương thức: receiver quyết định đường dữ liệu

Xét đoạn mã:

~~~java
interface Repository {
    String load();
}

final class FixedRepository implements Repository {
    public String load() {
        return "fixed";
    }
}

final class UnknownRepository implements Repository {
    private final String value;

    UnknownRepository(String value) {
        this.value = value;
    }

    public String load() {
        return value;
    }
}

final class UserService {
    private final Repository repository;

    UserService(Repository repository) {
        this.repository = repository;
    }

    String name() {
        return repository.load();
    }
}

class UseCase {
    void process(String maybeNull) {
        UserService safe = new UserService(new FixedRepository());
        UserService uncertain =
            new UserService(new UnknownRepository(maybeNull));

        String a = safe.name();
        String b = uncertain.name();

        System.out.println(a.length());
        // b.length(); // có thể NullPointerException
    }
}
~~~

Ở cả hai lời gọi `safe.name()` và `uncertain.name()`, khai báo phương thức là `UserService.name()`; nhưng:

- `safe` giữ `repository` là instance `FixedRepository`.
- `uncertain` giữ `repository` là instance `UnknownRepository`.
- Lời gọi ảo `repository.load()` có **tập đích khả dĩ** phụ thuộc `this.repository`.
- Kết quả `name()` phụ thuộc method `load()` ở đích runtime.

Một bộ phân tích liên phương thức có thể cần:

1. **Points-to receiver `UserService`** để phân biệt hai `this` trừu tượng.
2. **Abstract heap của field `repository`** để biết loại repository tương ứng.
3. **Call graph** cho `Repository.load()` để xác định các đích triển khai.
4. **Method summaries** của `load()` để theo dõi nullness của return.
5. **Trạng thái theo call site hoặc object context** đủ để không trộn các kết quả không liên quan.

Với độ chính xác tốt, công cụ có thể chứng minh `a != null` và giữ `b = MAYBE_NULL`.

### 12.1. Điều gì xảy ra nếu bộ phân tích gộp hai receiver?

Một mô hình thô có thể gom:

~~~text
UserService.name @ global:
    this.repository -> {FixedRepository, UnknownRepository}
    return -> MAYBE_NULL
~~~

Kết quả này là bảo thủ, nhưng nếu được áp dụng như trạng thái chung cho `a`, nó có thể gây cảnh báo sai ở `a.length()`. Dùng context và heap abstractions tốt hơn **có thể** hạn chế tình trạng ấy.

Tuy nhiên, nếu phân tích vốn giữ riêng heap `repository` ở hai `UserService` và summary `name()` đủ quan hệ, nó vẫn có thể ra kết quả đúng **mà không cần object-sensitive method cloning**. Đây là lý do cần đánh giá dựa trên **cơ chế gộp cụ thể** của tool.

## 13. Tương tác với source/bytecode và method symbols

Object sensitivity là một chiến lược **phân tích**, không phải đặc tính cú pháp trực tiếp của Java. Mã nguồn chứa:

- Biểu thức `receiver.method(arguments)`;
- Khai báo class/interface, method và field;
- Tham số, return, các thao tác `new`;
- Quan hệ kế thừa/override.

Bytecode JVM thể hiện lời gọi qua những chỉ thị như `invokevirtual`, `invokeinterface`, `invokespecial` hoặc `invokestatic`; các thao tác `new` tạo đối tượng; field reads/writes dùng các chỉ thị riêng. Bộ phân tích dựng CFG, call graph và points-to/abstract heap từ những thành phần này.

### 13.1. Vì sao không áp dụng giống nhau cho mọi method?

- **Instance method:** có receiver rõ ràng và `this` ở callee; phù hợp với ý tưởng object sensitivity.
- **Constructor:** làm việc trên receiver vừa được tạo và các object contexts liên quan; cách chọn context phụ thuộc solver.
- **Static method:** **không có receiver `this`**; một object-sensitive analysis phải dùng cách xử lý khác (ví dụ context kế thừa, call-site context hoặc ngữ cảnh rỗng), tùy framework.
- **Private/final method:** có thể đơn giản hóa dynamic dispatch; nhưng receiver state và heap vẫn có thể quyết định kết quả.
- **Reflection/proxy/lambda/DI:** thêm cơ chế gọi gián tiếp, có thể yêu cầu mô hình đặc biệt trước khi chọn abstract receivers đúng.

**Không suy ra receiver theo tên biến hiển thị** mà bỏ qua phân giải ký hiệu và điểm cấp phát. Hai biến khác tên có thể trỏ cùng object; hai biến cùng tên ở scope khác nhau có thể trỏ các objects khác nhau.

## 14. Object sensitivity giúp các quy tắc bảo mật khi nào?

### 14.1. Tránh trộn state của nhiều đối tượng xử lý dữ liệu

Giả sử mỗi instance `MessageProcessor` giữ một `Repository` khác nhau; một instance xử lý dữ liệu tin cậy, instance kia nhận đầu vào không tin cậy. Nếu các phương thức instance và field effects bị gộp quá sớm, taint có thể “lan” sang đối tượng thực tế không liên quan, tạo **false positive**.

Object-sensitive contexts kết hợp với heap abstraction phù hợp có thể giúp phân biệt:

~~~text
Processor O_clean:
    repository = R_clean
    input taint = CLEAN

Processor O_untrusted:
    repository = R_untrusted
    input taint = MAYBE_TAINTED
~~~

Nhưng cần thận trọng: **object sensitivity không tự tạo sanitizer** và không bảo đảm đường input đã an toàn. Nó chỉ giúp phân biệt các mối quan hệ giữa receiver, field, argument và callee.

### 14.2. Ví dụ JDBC: vẫn cần source → sink

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;

final class QueryService {
    private final Connection db;

    QueryService(Connection db) {
        this.db = db;
    }

    void unsafeSearch(String name) throws SQLException {
        String sql =
            "SELECT id FROM users WHERE name = '" + name + "'";

        try (Statement st = db.createStatement()) {
            try (var rows = st.executeQuery(sql)) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }

    void safeSearch(String name) throws SQLException {
        String sql = "SELECT id FROM users WHERE name = ?";

        try (PreparedStatement ps = db.prepareStatement(sql)) {
            ps.setString(1, name);
            try (var rows = ps.executeQuery()) {
                while (rows.next()) {
                    System.out.println(rows.getLong(1));
                }
            }
        }
    }
}
~~~

Nếu nguồn `name` là không tin cậy, nguy cơ SQL injection trong `unsafeSearch` đến từ **ghép giá trị vào chuỗi SQL** trước `Statement.executeQuery(String)`. `safeSearch` bind giá trị bằng `PreparedStatement.setString`.

Object sensitivity giúp phân biệt các instances `QueryService` hoặc dependencies nếu chúng khác nhau, nhưng **không tự phân loại hai phương thức thành an toàn/không an toàn**. Bộ phân tích bảo mật còn cần:

1. Định danh **nguồn (source)** dữ liệu không tin cậy.
2. Phân giải đúng **ký hiệu/overload API** và các callee có thể chạy.
3. Theo dõi taint qua đối số, return, heap/field và các lời gọi.
4. Xác định **sink** và biện pháp bảo vệ đúng theo ngữ nghĩa của API.
5. Xem tính khả thi của đường đi, ngoại lệ và điều kiện nhánh.
6. Đánh giá **summary thư viện** và các giới hạn của call graph/points-to.

Đừng nhầm “summary taint của một instance” với “chắc chắn mọi call site của instance đó nhận input cùng mức tin cậy”. Cùng receiver vẫn có thể xử lý nhiều input khác nhau theo thời gian.

## 15. Object sensitivity và luồng dữ liệu: ví dụ taint cùng receiver

~~~java
final class Copier {
    String copy(String input) {
        return input;
    }
}

class Example {
    void run(Copier copier, String untrusted) {
        String safe = copier.copy("constant");
        String risky = copier.copy(untrusted);
    }
}
~~~

Nếu `untrusted` là tainted, hai kết quả có trạng thái khác nhau tại các call sites. Cả hai lời gọi cùng **receiver** `copier`, nên **chỉ tăng độ nhạy theo object receiver** không nhất thiết tách riêng taint của `safe` và `risky`.

Một **summary quan hệ**:

~~~text
Copier.copy(input):
    return.taint = input.taint
~~~

áp dụng cho từng call site có thể cho kết quả chính xác. Đây là ví dụ quan trọng để tránh kỳ vọng sai rằng object sensitivity tự sửa mọi false positive liên phương thức.

### 15.1. Cần xem “cái gì đã bị gộp?”

Khi gặp cảnh báo có vẻ sai, xác định rõ:

- Có trộn **hai receiver khác nhau** không?
- Có trộn **hai call sites cùng receiver** không?
- Có trộn **hai heap instances cùng allocation site** không?
- Có trộn **hai đường điều kiện** không?
- Có trộn **hai field/array elements** không?

Object sensitivity trực tiếp nhắm đến **ngữ cảnh receiver**. Các dạng trộn khác có thể cần call-site, path, field, flow hoặc heap sensitivity, hoặc summary tốt hơn.

## 16. Chi phí và khả năng mở rộng

Trong chương trình lớn, một phương thức có thể được gọi qua rất nhiều receiver abstract objects. Mỗi context có thể kéo theo:

- Một bản trạng thái đầu vào/đầu ra;
- Các tập points-to riêng;
- Method summaries riêng hoặc chuyên biệt hóa;
- Nhiều call graph edges được xử lý theo context;
- Nhiều vòng cập nhật điểm cố định khi có recursion hoặc chu trình dependency.

Nếu tăng độ sâu `k`, số chuỗi receiver context có thể tăng nhanh theo số phần tử đối tượng trừu tượng khả dĩ, nhất là trong dependency injection, callback, framework, graph object sâu và code tạo nhiều đối tượng.

### 16.1. Chi phí không chỉ do giá trị k

Một bộ phân tích `k=2` với heap-context abstraction tinh vi có thể đắt hơn nhiều một bộ `k=2` dùng các chiến lược gộp mạnh. Thời gian còn phụ thuộc:

- Số allocation sites, methods, fields và call sites;
- Kiểu giải points-to (inclusion-based, unification-based, demand-driven);
- Worklist/solver và cách caching summaries;
- Ngưỡng resource budget, depth cap và cách xử lý thư viện;
- Tần suất tái phân tích khi mã thay đổi;
- Dữ liệu có cần phân tích liên thủ tục sâu và path sensitivity hay không.

Vì vậy, không thể đưa ra một hệ số “object-sensitive chậm hơn N lần” dùng chung cho mọi công cụ/dự án.

### 16.2. Khi nào nên tăng độ sâu?

Một tiêu chí thực dụng: tăng độ sâu chỉ khi **có bằng chứng rằng một context ngắn hơn đang gộp những đối tượng hoặc lời gọi mà rule cần phân biệt**. Nếu false positive xuất phát từ một chuỗi sanitization chưa mô hình hóa, tăng `k` chưa chắc tác động gì.

## 17. Đọc cảnh báo có thể chịu ảnh hưởng từ object sensitivity

Giả sử công cụ đưa ra cảnh báo giả định:

~~~text
POSSIBLE_NULL_DEREFERENCE
File: UseCase.java
Call: safe.name()
Resolved method: UserService.name()
Possible targets: FixedRepository.load(), UnknownRepository.load()
Return nullness: MAYBE_NULL
Dereference: a.length()
~~~

Cách đọc:

1. **Xác nhận đúng receiver:** `safe` là instance nào ở call site? `PT(safe)` có thể chứa những abstract objects nào?
2. **Xác nhận field points-to:** `safe.repository` có thật có thể trỏ đến `UnknownRepository` không, hay công cụ đã gộp hai `UserService`?
3. **Xác nhận context:** công cụ tạo context cho `UserService.name()` theo receiver nào? Có dùng context không? Heap context có tách được instances được tạo ở các site khác nhau không?
4. **Xác nhận call graph:** `repository.load()` đã được liên kết đến những đích runtime nào? Có lớp con, proxy hoặc reflection gây thêm đích không?
5. **Xác nhận summary:** `FixedRepository.load()` luôn trả `"fixed"`; `UnknownRepository.load()` có thể trả `null`. Có summary quan hệ hay chỉ gộp return toàn cục?
6. **Xem điều kiện đường đi:** cả hai đích có thật khả thi tại call site `safe.name()` không?
7. **Phân loại vấn đề:** nếu công cụ đưa đích của `uncertain` vào `safe` do gộp receiver, đó có thể là false positive do **context/heap abstraction**. Nếu `safe` thật sự có thể giữ repository chưa biết, cảnh báo có thể hợp lệ.

### 17.1. Mẫu phân tích nguyên nhân

| Triệu chứng | Nguyên nhân đáng kiểm tra | Hướng cải thiện |
|---|---|---|
| Mọi instance của cùng class trả chung trạng thái | Context-insensitive summary, heap bị gộp | Object context hoặc relational summary |
| Hai instance tạo từ cùng một `new` vẫn bị trộn | Allocation-site abstraction quá thô | Context-sensitive heap / phân vùng cấp phát |
| Hai call sites cùng receiver bị trộn | Object sensitivity không tách theo call site | Summary theo argument, call-site context |
| Hai đường `if/else` bị trộn sai | Path-insensitive | Tinh chỉnh điều kiện/trace partitioning |
| `obj.a` và `obj.b` gây lan taint lẫn nhau | Field-insensitive | Field-sensitive model |
| Gọi interface có đích lạ | Call graph quá rộng, thiếu kiểu receiver | Points-to, dispatch resolution và classpath |
| Một callback không được xét | Call graph thiếu cạnh | Mô hình framework/reflective calls |
| Phân tích an toàn giả sau ghi field | Strong update sai trên abstract heap gộp | Kiểm tra singleton và weak update |

**Mục tiêu triage** không phải bật tất cả loại sensitivity một cách mù quáng, mà là xác định **chính xác quan hệ thông tin nào đã bị gộp** khiến cảnh báo sai.

## 18. Thiết kế thí nghiệm đo lợi ích object sensitivity

Để so sánh hai chế độ phân tích trên cùng dự án Java, có thể thiết kế bài kiểm tra nhỏ:

**Mẫu A — khác receiver:** hai đối tượng ở hai allocation sites, một field chắc chắn non-null, một field có thể null; gọi cùng method trên hai receiver. Đây là mẫu thuận lợi để kiểm tra hiệu quả object context.

**Mẫu B — cùng receiver, khác đối số:** gọi cùng method hai lần với `"fixed"` và `null`; mục đích là chứng minh object sensitivity **không tự tách** hai call sites.

**Mẫu C — cùng allocation site, nhiều instance:** tạo hai đối tượng ở cùng `new` trong vòng lặp; kiểm tra abstract heap có gộp chúng không và một context dài hơn có thật giúp phân biệt không.

**Mẫu D — receiver có dependency:** hai service instances giữ hai repository khác nhau, rồi gọi `repository.load()`; kiểm tra call graph và kết quả return từng context.

**Mẫu E — security taint:** hai processor instances chỉ khác nguồn dữ liệu, nhưng cùng một processor có thể xử lý cả clean và tainted input; kiểm tra tool có giữ ranh giới chính xác giữa receiver state và argument state không.

Bảng chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Số cảnh báo đúng (*true positives*) | Vấn đề thực đã được xác minh |
| Số báo sai (*false positives*) | Cảnh báo không phản ánh lỗi theo ngữ cảnh |
| Số lỗi bị bỏ sót trong test có nhãn (*false negatives*) | Phân tích chưa phát hiện trường hợp nguy hiểm đã biết |
| Kích thước call graph | Số callee/edges được coi là khả dĩ |
| Số method contexts | Mức phân nhánh trạng thái phân tích |
| Số abstract heap objects | Mức độ phân vùng heap |
| CPU/bộ nhớ/thời gian CI | Chi phí khi tăng độ chính xác |
| Chất lượng chứng cứ | Có giải thích được receiver, field, call path, source/sink không? |

Kết quả chỉ có ý nghĩa khi dùng **cùng phiên bản công cụ, JDK, dependencies, ruleset và input**. Nếu tool thay đổi nhiều cấu hình cùng lúc, không thể quy hết thay đổi cảnh báo cho object sensitivity.

## 19. Đưa vào IDE, build và CI

Các bộ phân tích Java thường có mức độ hỗ trợ độ nhạy khác nhau, tùy kiến trúc và phiên bản. Không nên mặc định Checkstyle, PMD, Error Prone, SpotBugs hoặc một công cụ bảo mật cụ thể đều cung cấp nút “bật k-object sensitivity”.

Một quy trình hợp lý:

1. **Xác định nhu cầu của rule:** ví dụ phân biệt state của receiver khi theo dõi nullness hoặc taint qua lời gọi instance; nếu chỉ kiểm tra style AST, object sensitivity có thể không cần thiết.
2. **Xác định cấu hình phân tích thực có:** công cụ có hỗ trợ points-to, heap context, call graph, interprocedural summary, object sensitivity hoặc strategy khác tương đương không?
3. **Đồng bộ ngữ nghĩa Java:** dùng đúng JDK, source level, classpath, module path, bytecode và phiên bản dependency; khác nhau ở kiểu/override có thể đổi tập receiver/callee.
4. **Trong IDE:** ưu tiên phản hồi nhanh, phạm vi cục bộ hoặc summary cache. Với tệp đang sửa, có thể chưa phân giải đầy đủ receiver/field; không diễn giải thông tin thiếu như chứng minh no-alias hoặc an toàn.
5. **Trong build:** thực hiện phân tích với dependency đầy đủ, tập ruleset ổn định; đo số context và tài nguyên.
6. **Trong CI:** giới hạn thời gian/bộ nhớ, theo dõi false positives và xu hướng cảnh báo mới, lưu bằng chứng call path/receiver nếu công cụ hỗ trợ.
7. **Review kết quả:** nếu có báo sai, xác định do receiver, heap, call site hay path; ưu tiên sửa model/summaries hơn suppression tràn lan.
8. **Kiểm tra hồi quy:** mỗi khi tăng sensitivity, đối chiếu cả giảm false positives lẫn nguy cơ false negatives do sai ngữ nghĩa hoặc do giới hạn ngân sách.

Một chế độ nhạy hơn có thể **phân biệt thêm trạng thái** nhưng cũng có thể làm phân tích chậm, hết bộ nhớ hoặc bị cắt theo timeout. Kết quả trong CI phải được ghi nhận cùng mức độ hoàn thành của phân tích, không đánh đồng “không có cảnh báo” với “đã chứng minh an toàn” nếu tool không chạy đủ.

## 20. Bài tập tự kiểm tra

### Bài 1 — Hai receiver, một phương thức

~~~java
final class Holder {
    private final String content;

    Holder(String content) { this.content = content; }

    String get() { return content; }
}

Holder first = new Holder("ok"); // site A
Holder second = new Holder(null); // site B
String x = first.get();
String y = second.get();
~~~

**Hỏi:** 1-object sensitivity có thể tạo các context nào cho `Holder.get()`? Từ đó suy ra nullness của `x` và `y` ra sao nếu heap abstraction phân biệt site A/B?

### Bài 2 — Cùng receiver, hai call sites

~~~java
final class Identity {
    String pass(String input) { return input; }
}

Identity shared = new Identity();
String a = shared.pass("ok");
String b = shared.pass(null);
~~~

**Hỏi:** Vì sao 1-object sensitivity không tự giữ hai kết quả khác nhau? Hai cơ chế nào có thể giúp?

### Bài 3 — Allocation site trong vòng lặp

~~~java
Node first = null;
Node last = null;
for (int i = 0; i < 2; i++) {
    Node n = new Node(); // site S
    if (i == 0) first = n;
    last = n;
}
~~~

**Hỏi:** Nếu `PT(first) = PT(last) = {O_S}`, có thể kết luận `first == last` không? Tăng độ sâu object context mà không đổi heap abstraction có chắc giúp không?

### Bài 4 — Receiver có dependency

~~~java
interface Cache { String get(); }

class StaticCache implements Cache {
    public String get() { return "fixed"; }
}

class NullableCache implements Cache {
    public String get() { return null; }
}

class Service {
    final Cache cache;
    Service(Cache cache) { this.cache = cache; }
    String fetch() { return cache.get(); }
}
~~~

**Hỏi:** Nếu hai `Service` giữ hai `Cache` khác nhau, một phân tích phải kết hợp những thông tin nào để suy luận riêng `fetch()` theo từng receiver?

### Bài 5 — Chọn loại độ nhạy phù hợp

**Hỏi:** Hãy chỉ ra trục sensitivity chính trong từng trường hợp: (a) hai call sites khác nhau trên cùng receiver, (b) hai fields khác nhau của cùng object, (c) hai nhánh có điều kiện phụ thuộc một biến boolean, (d) hai lần gán liên tiếp vào một local, (e) cùng method trên hai abstract receivers khác nhau.

### Bài 6 — Call graph, points-to và return

~~~java
interface Converter { Object convert(Object x); }
class Keep implements Converter {
    public Object convert(Object x) { return x; }
}
class Replace implements Converter {
    public Object convert(Object x) { return new Object(); }
}
~~~

**Hỏi:** Một lời gọi `converter.convert(input)` với `PT(converter)={O_Keep,O_Replace}` cần những đích gọi nào? Object context giúp gì? Vì sao không thể khẳng định return luôn alias với input?

### Bài 7 — Heap context và độ sâu

**Hỏi:** Hai Parent instances được tạo từ hai site khác nhau, nhưng mỗi Parent tạo Worker tại **cùng một site trong constructor**. Nếu mọi Worker bị gộp thành `O_W`, tại sao việc chỉ kéo dài method context theo `O_W` có thể không ích gì? Cần cải thiện loại thông tin nào?

### Bài 8 — Triage false positive

Cảnh báo `NullPointerException` xuất hiện ở `fixed.length()`, trong khi mã nguồn cho thấy `fixed` lấy từ instance cố định có field được khởi tạo bằng chuỗi khác null. Log phân tích cho biết hai instance được gộp tại một abstract allocation site.

**Hỏi:** Bạn nên kiểm tra những điều gì trước khi bật object sensitivity mức cao hơn? Có đảm bảo tăng `k` sẽ sửa được cảnh báo không?

### Gợi ý đáp án

1. Có thể là `Holder.get @ O_A` và `Holder.get @ O_B`. Nếu trạng thái field được giữ riêng, `x` là `NON_NULL`, `y` là `NULL` trong ví dụ. Không cần giả định hai lời gọi chạy đồng thời.
2. Receiver đều là `O_shared`, nên 1-object context giống nhau. Có thể dùng **relational summary `return==argument`** hoặc **call-site sensitivity** (hoặc cơ chế chuyên biệt hóa theo đầu vào).
3. **Không**: một abstract object `O_S` có thể đại diện hai runtime objects được tạo ở hai vòng lặp. Chỉ tăng độ dài context khi mọi phần tử vẫn là `O_S` không bảo đảm tách chúng. Cần heap abstraction phù hợp nếu muốn phân biệt.
4. Cần **PT(this)**, field `this.cache`, đích runtime của `Cache.get()`, method summaries của các triển khai và chiến lược giữ riêng trạng thái theo receiver/heap.
5. (a) **Call-site sensitivity**; (b) **field sensitivity**; (c) **path sensitivity**; (d) **flow sensitivity**; (e) **object sensitivity**.
6. Cần xét cả `Keep.convert` và `Replace.convert` nếu cả hai đích khả dĩ. Object contexts có thể giữ riêng receiver state/tác động từng đích; kết quả `Keep` có thể alias input, còn `Replace` tạo object mới, nên không được khẳng định chung return alias input.
7. Đối tượng Worker vẫn có cùng `O_W`, nên method context dựa vào receiver chưa phân biệt được. Cần **context-sensitive heap allocation**, hoặc cách chia abstract heap phù hợp với nguồn gốc của Worker.
8. Xem allocation site, heap context, receiver points-to, field model, cách áp dụng summary, classpath, ràng buộc đường đi và lỗi của rule. **Không có bảo đảm** tăng `k` giúp nếu abstract heap vẫn gộp hai instances hoặc nếu false positive do nguyên nhân khác.

## 21. Tổng kết

**Object sensitivity** là cách **phân biệt các ngữ cảnh phân tích liên phương thức theo receiver/chuỗi receiver trừu tượng**. Nó đặc biệt hữu ích trong các chương trình Java mà hành vi phương thức phụ thuộc nhiều vào **state của từng instance**.

Những điểm cần nhớ:

- **Ngữ cảnh phân tích không phải đối tượng runtime.** Một abstract receiver có thể đại diện nhiều instance, nhất là khi chúng tạo tại cùng allocation site.
- **1-object sensitivity** theo receiver hiện tại và **k-object sensitivity** theo chuỗi context là các ý tưởng phổ biến, nhưng cách tính cụ thể còn phụ thuộc bộ phân tích và heap-context strategy.
- **Khác receiver** là cơ hội phân biệt. **Cùng receiver, khác call site** không tự được tách bởi object sensitivity.
- **Heap abstraction, points-to và call graph** quyết định dữ liệu receiver nào được nhìn thấy; object sensitivity có thể cải thiện lại những kết quả này qua phân tích liên phương thức.
- **Method summaries, call-site/path/flow/field sensitivity** có thể giải quyết những vấn đề mà object sensitivity không trực tiếp xử lý.
- **Tăng k** không mặc nhiên tăng chất lượng; chi phí cao hơn và kết quả thực phải được đo trên rule/corpus cụ thể.
- **Cảnh báo bảo mật** vẫn cần kiểm chứng source, sink, dữ liệu truyền qua field/argument/return, đường điều khiển và những giả định của công cụ.

Khi thấy hai lời gọi cùng phương thức Java nhưng phân tích gộp kết quả, hãy hỏi: **“Chúng dùng những receiver trừu tượng nào, receiver có bị heap abstraction gộp chung không, và vấn đề nằm ở context của phương thức hay ở một dạng sensitivity khác?”**
