# Độ nhạy theo trường (field sensitivity)

Một công cụ phân tích tĩnh Java có thể biết **hai biến trỏ đến cùng một đối tượng** nhưng vẫn phải trả lời câu hỏi khác: *giá trị được ghi vào trường nào của đối tượng ấy?* Nếu công cụ coi mọi trường (*field*) của một đối tượng là một ô nhớ chung, nó có thể làm lẫn dữ liệu của `userInput` với `safeQuery`, hoặc làm lẫn một trường `null` với trường khác chắc chắn không `null`. **Độ nhạy theo trường** (*field sensitivity*) là khả năng phân biệt các trường như vậy trong mô hình bộ nhớ của phép phân tích.

Bài học thuộc chương **Độ nhạy phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trong bối cảnh phân tích tĩnh mã nguồn và bytecode Java, field sensitivity ảnh hưởng trực tiếp đến cách công cụ suy luận luồng dữ liệu, nullness, diễn giải trừu tượng và quy tắc phát hiện lỗi/bảo mật. Nó cũng giải thích một số cảnh báo *false positive* và một số giới hạn khi đưa công cụ vào IDE, build và CI.

Sau bài học, bạn có thể:

- Phân biệt **field-sensitive** với **field-insensitive**, và hiểu vì sao đây là một lựa chọn biểu diễn **heap** chứ không chỉ là cách đọc tên biến.
- Diễn giải những thao tác `obj.field`, `obj.field = value`, `ClassName.staticField` theo quan hệ **đối tượng – trường – giá trị**.
- Kết hợp field sensitivity với alias/points-to, flow sensitivity và phân tích liên thủ tục để theo dõi một đường ghi–đọc.
- Giải thích vì sao gộp trường có thể làm xuất hiện false positive, còn cập nhật quá mạnh trong mô hình gộp có thể dẫn đến false negative.
- Nêu giới hạn đối với mảng, field kế thừa/bị che tên, reflection, concurrency và dữ liệu framework, rồi đánh giá cảnh báo Java dựa trên bằng chứng.

## 1. Một đối tượng có nhiều ô nhớ cần phân biệt

Xét một lớp Java đơn giản:

```java
final class CustomerInfo {
    String username;
    String trackingCode;
}

CustomerInfo info = new CustomerInfo();
info.username = null;
info.trackingCode = "ORDER-123";

int size = info.trackingCode.length(); // 9
```

Trong ví dụ trên, cả `username` và `trackingCode` đều có kiểu `String`, nhưng chúng là **hai trường khác nhau**. `username` chứa `null` không làm `trackingCode` trở thành `null`. Nếu không có thao tác thay đổi `trackingCode` ở giữa, lời gọi `length()` an toàn **về mặt receiver null**.

Ở mức bộ nhớ khái niệm:

```text
Tham chiếu info ──────► Đối tượng O1: CustomerInfo
                         ├── username     = null
                         └── trackingCode = "ORDER-123"
```

**Field-sensitive analysis** giữ được phân biệt hai vị trí `(O1, username)` và `(O1, trackingCode)`. Một **field-insensitive analysis** có thể gom hai trường thành một vị trí trừu tượng `(O1, *)`, nơi giá trị cần bao trùm cả `null` lẫn tham chiếu khác `null`. Nếu phân tích nullness bằng một lattice có `NULL`, `NON_NULL` và `MAYBE_NULL`, ô được gộp rất có thể trở thành `MAYBE_NULL`.

Kết quả:

| Cách mô hình | Trạng thái tại điểm đọc `trackingCode` | Kết luận có thể rút ra |
| --- | --- | --- |
| **Field-sensitive**, biết đối tượng và các phép gán đã xảy ra | `trackingCode = NON_NULL` | Không có NPE do `trackingCode` bằng null trên đường này |
| **Field-insensitive** theo đối tượng, gộp cả hai trường | Ô gộp có thể là `MAYBE_NULL` | Không loại trừ được NPE; có thể sinh cảnh báo thừa |

Đây là **ví dụ minh họa** một thiết kế field-insensitive. Không phải mọi analyzer field-insensitive đều cho cùng cảnh báo: một số sử dụng thông tin kiểu, quy tắc riêng hoặc suy luận cục bộ để giữ độ chính xác ở một số trường hợp.

### Biến tham chiếu, đối tượng và trường là ba khái niệm khác nhau

- `info`: biến cục bộ chứa **tham chiếu**.
- `O1`: đối tượng cụ thể được tạo bởi `new CustomerInfo()`.
- `username` và `trackingCode`: hai **vị trí lưu trữ thành viên** của cùng đối tượng.
- `info.trackingCode`: một **đường truy cập** (*access path*) gồm tham chiếu cơ sở và một trường.

Lệnh `info = new CustomerInfo()` thay **giá trị tham chiếu của biến** `info`. Lệnh `info.trackingCode = "X"` thay **nội dung một trường của đối tượng** mà `info` trỏ tới. Hai thao tác có tác động khác nhau đối với luồng dữ liệu.

## 2. Khái niệm chính xác: field sensitivity là thuộc tính của mô hình heap

Một mô hình heap trừu tượng có thể ánh xạ **đối tượng trừu tượng** và **trường** tới giá trị trừu tượng:

\[
H : Obj^\# \times Field \longrightarrow Value^\#
\]

Ký hiệu `#` nhắc rằng đây là đại diện trừu tượng, có thể gộp nhiều đối tượng hoặc nhiều giá trị runtime. Ví dụ:

```text
H(O1, username)     = NULL
H(O1, trackingCode) = NON_NULL
```

Đây là cách biểu diễn **field-sensitive**: tên/danh tính trường là một chiều của mô hình.

Một mô hình field-insensitive **gộp các trường** của mỗi đối tượng trừu tượng có thể viết:

\[
H_{\mathrm{FI}} : Obj^\# \longrightarrow Value^\#
\]

Ví dụ:

```text
H_FI(O1) = MAYBE_NULL
```

Mỗi lần ghi/đọc một field có thể tác động tới ô gộp đó. Một số phân tích còn gộp các field **trên nhiều đối tượng**, nhưng đó là thêm một lựa chọn về **độ nhạy đối tượng**; không nên nhầm với định nghĩa tối thiểu của field-insensitive.

**Một lưu ý thuật ngữ:** Field sensitivity không chỉ áp dụng khi các trường có **tên khác nhau**. Công cụ cần phân biệt **danh tính trường** được phân giải qua lớp khai báo và thông tin kiểu, nhất là khi các lớp hoặc cấp kế thừa có những trường trùng tên. Ngược lại, nếu analyzer chỉ trích xuất tên chuỗi `"value"` mà không biết trường nào, kết quả có thể thiếu chính xác ngay cả khi nó tự gọi là “field-aware”.

### Độ nhạy là lựa chọn về độ chính xác, không phải bảo đảm mọi thuộc tính đúng

Một công cụ field-sensitive có thể tách `O1.username` khỏi `O1.trackingCode`, nhưng vẫn không biết:

- `info` thực sự trỏ tới đối tượng nào nếu có nhiều đường gán.
- Một phương thức khác có sửa trường thông qua alias không.
- Trường có thể bị thay từ thread khác không.
- Framework hoặc reflection có gán trường sau khi tạo đối tượng không.
- Một đường điều khiển có khả thi hay không.

Field sensitivity giúp **tránh một loại gộp thông tin**, chứ không thay thế phân tích alias, CFG, luồng dữ liệu hay hợp đồng runtime.

## 3. Truy vấn load/store theo mô hình có phân biệt trường

Trong Java, **đọc trường** là *field load*; **ghi trường** là *field store*. Với:

```java
CustomerInfo info = new CustomerInfo();
info.username = "An";              // Store
String name = info.username;         // Load
```

Ta có thể diễn giải theo ba bước:

1. Xác định `Pts(info)`: tập các đối tượng trừu tượng mà `info` có thể trỏ tới.
2. Xác định chính xác field `CustomerInfo.username` được truy cập.
3. Đọc/ghi các ô `H(O, username)` tương ứng với những đối tượng `O` trong `Pts(info)`.

Giả mã cho **field-sensitive load** (chưa xét null/exception):

```text
load(base, field):
    result := BOTTOM
    for each object O in pointsTo(base):
        result := join(result, H[O, field])
    return result
```

Với **field-sensitive store**, cần biết thao tác ghi chắc chắn tác động đúng một vị trí hay chỉ có thể tác động một trong nhiều vị trí. Đây là điểm phân biệt **strong update** và **weak update** được giải thích ở phần sau.

Nếu chỉ giữ một ô gộp cho mỗi đối tượng, hai lời gọi `load(info, username)` và `load(info, trackingCode)` có thể cùng đọc `H_FI(O1)`, mặc dù Java thực tế đọc hai field khác nhau.

## 4. Ví dụ nullness: vì sao gộp trường tạo cảnh báo thừa?

Xét phương thức:

```java
final class Config {
    String optionalNote;
    String endpoint;
}

static int endpointLength() {
    Config config = new Config();
    config.optionalNote = null;
    config.endpoint = "/health";

    return config.endpoint.length();
}
```

Một đường suy luận field-sensitive:

```text
Sau new Config():
    H(O_config, optionalNote) = NULL     // Giá trị mặc định
    H(O_config, endpoint)     = NULL     // Giá trị mặc định

Sau config.optionalNote = null:
    H(O_config, optionalNote) = NULL
    H(O_config, endpoint)     = NULL

Sau config.endpoint = "/health":
    H(O_config, optionalNote) = NULL
    H(O_config, endpoint)     = NON_NULL

Tại config.endpoint.length():
    receiver = NON_NULL
```

Nếu công cụ gộp cả hai trường rồi dùng phép join bảo thủ, trạng thái của ô chung có thể là `MAYBE_NULL`. Điều này tạo điều kiện cho cảnh báo **possible null dereference**, dù theo các thao tác thực tế trong đoạn code, `endpoint` chắc chắn chứa chuỗi khác `null` tại điểm dùng.

Tuy nhiên, **không thể cứ thấy cảnh báo nullness là quy cho field-insensitivity**. Nếu có một hàm được gọi giữa phép gán và phép đọc mà công cụ không biết side effect, hoặc `config` có thể trỏ tới đối tượng khác, cảnh báo có thể dựa trên đường đi thực sự khả thi.

### Cách thiết kế test chứng minh khác biệt

Nếu muốn xác minh một cảnh báo liên quan tới field sensitivity:

1. Dùng **hai trường cùng kiểu** để giảm ảnh hưởng từ bộ lọc kiểu.
2. Ghi `null` vào trường A và giá trị non-null vào trường B.
3. Chỉ đọc B; kiểm tra có thao tác ghi/alias/call chen giữa không.
4. Thử tách trường A sang một đối tượng khác, hoặc loại bỏ trường A khỏi mẫu; quan sát báo cáo có đổi không.
5. Nếu công cụ cung cấp trace hoặc abstract state, xem lần đọc B có bị trộn thông tin từ A không.

Đây là cách kiểm tra một **giả thuyết về mô hình**; chưa phải vòng QA nội dung hay benchmark hiệu năng công cụ.

## 5. Mối quan hệ với alias analysis và points-to

**Field sensitivity** và **alias analysis** giải quyết hai câu hỏi khác nhau:

- **Alias/points-to:** `a` và `b` có thể trỏ **cùng đối tượng** không?
- **Field sensitivity:** trên một đối tượng, `fieldA` và `fieldB` có được theo dõi **tách biệt** không?

Xét:

```java
final class RecordState {
    int count;
    int limit;
}

RecordState first = new RecordState();
RecordState second = first;  // Alias cùng đối tượng

first.count = 5;
second.limit = 10;

System.out.println(first.limit);  // 10
System.out.println(second.count); // 5
```

Hai biến `first` và `second` **must alias** tại điểm truy cập. Nhưng hai field `count` và `limit` vẫn **khác nhau**. Mô hình cần hiểu rằng:

```text
Pts(first)  = {O1}
Pts(second) = {O1}

H(O1, count) = 5
H(O1, limit) = 10
```

Nếu công cụ hiểu alias nhưng gộp các field, nó có thể làm lẫn 5 và 10. Ngược lại, nếu công cụ biết trường nhưng **không phát hiện alias**, nó có thể tưởng `first.limit` chưa từng được ghi hoặc `second.count` chưa có giá trị 5.

### Cùng field nhưng khác đối tượng

```java
RecordState a = new RecordState();
RecordState b = new RecordState();

a.count = 5;
b.count = 10;

System.out.println(a.count); // 5
System.out.println(b.count); // 10
```

Cả hai truy cập đều là field `RecordState.count`, nhưng trên **hai đối tượng khác nhau**. Field sensitivity **một mình** chưa bảo đảm phân biệt `a.count` và `b.count`: cần đại diện đối tượng riêng biệt, hoặc ít nhất có một mô hình points-to phù hợp.

Bảng hai chiều:

| | **Giữ riêng danh tính đối tượng** | **Gộp nhiều đối tượng** |
| --- | --- | --- |
| **Field-sensitive** | Phân biệt `(O1,count)` và `(O2,count)`; phân biệt `count` với `limit` | Có thể phân biệt tên field nhưng làm lẫn giá trị `count` giữa các object |
| **Field-insensitive** | Có thể phân biệt hai object, nhưng mỗi object có một ô gộp field | Có thể gộp cả object lẫn field, thường rất thô |

**Điểm quan trọng:** “Field-sensitive” không đồng nghĩa “object-sensitive” theo nghĩa **context sensitivity dựa trên receiver object** trong phân tích liên thủ tục. Hai từ cùng có chữ *sensitive* nhưng mô tả hai lựa chọn mô hình khác nhau.

## 6. Strong update và weak update trên trường

Một phép ghi `obj.field = value` thường thay nội dung trường đó tại runtime. Trong phân tích trừu tượng, **không phải lúc nào** công cụ cũng được phép thay toàn bộ trạng thái cũ bằng trạng thái mới, vì `obj` có thể trỏ đến nhiều đối tượng hoặc một đối tượng trừu tượng đại diện nhiều đối tượng runtime.

### Strong update: biết chính xác ô sẽ được ghi

```java
RecordState state = new RecordState();
state.count = 1;
state.count = 7;
int result = state.count; // 7
```

Với mô hình phân biệt đối tượng vừa cấp phát và field `count`, không có alias/call can thiệp, analyzer có thể **strong update**:

```text
H(O1, count) = 1
H(O1, count) := 7  // Ghi đè chính xác giá trị cũ
load(O1, count) = 7
```

Dữ liệu cũ `1` bị thay thế ở cùng vị trí; nó không còn tới được điểm đọc sau cùng trên đường này.

### Weak update: có thể ghi một trong nhiều ô

```java
static int update(boolean flag) {
    RecordState first = new RecordState();
    RecordState second = new RecordState();
    first.count = 1;
    second.count = 2;

    RecordState selected = flag ? first : second;
    selected.count = 9;

    return first.count;
}
```

Khi chưa biết `flag`:

```text
Pts(selected) = {O1, O2}
```

Ở runtime, mỗi lần gọi chỉ ghi `count` của **một** trong hai đối tượng. Phân tích **path-insensitive** không được thay cả `H(O1,count)` và `H(O2,count)` bằng `9`. Nó cần giữ khả năng **được ghi hoặc không được ghi**:

```text
H(O1, count) ∈ {1, 9}
H(O2, count) ∈ {2, 9}
```

Đó là ví dụ của **weak update**, thường được xấp xỉ bằng phép join. Nếu công cụ giữ rời từng đường `flag`, nó có thể strong update trên **mỗi đường cụ thể** rồi hợp kết quả ở điểm nhập nhánh.

### Gộp trường làm weak update thô hơn

Ngay cả khi `Pts(obj)` chứa một đối tượng trừu tượng, mô hình **field-insensitive** có thể đại diện cả `obj.count` và `obj.limit` bằng một ô. Nếu công cụ ghi `obj.count = 9` rồi **xóa** hoàn toàn thông tin `limit` của ô gộp, nó có nguy cơ bỏ sót khả năng `limit` vẫn giữ giá trị cũ. Để bảo toàn *soundness* của mô hình gộp, thao tác ghi thường phải giữ lại những giá trị của **các field không được ghi**, dẫn tới weak update và suy luận thô hơn.

Một đối tượng trừu tượng cũng có thể đại diện nhiều object được tạo tại **cùng allocation site** trong vòng lặp. Khi đó `Pts(obj) = {O_loop}` không tự cho phép strong update: một nút `O_loop` duy nhất trong mô hình có thể chứa nhiều vị trí runtime. Điều kiện đủ cho strong update phải xét **độ chính xác về danh tính vị trí**, không chỉ độ dài tập points-to.

## 7. Field sensitivity khác những loại sensitivity còn lại

Tên gọi của các mức **độ nhạy phân tích** thể hiện thông tin nào được giữ riêng thay vì gộp.

| Loại độ nhạy | Câu hỏi phân biệt | Ví dụ mất độ chính xác nếu gộp |
| --- | --- | --- |
| **Field-sensitive** | Các trường `obj.a` và `obj.b` có khác nhau không? | `obj.a` tainted làm `obj.b` bị coi tainted |
| **Flow-sensitive** | Trạng thái tại **trước** và **sau** phép gán có khác nhau không? | Đã gán lại `obj.a` nhưng vẫn cho phép giá trị cũ ở mọi điểm |
| **Path-sensitive** | Nhánh `if` nào được đi qua, điều kiện nào đúng? | Giá trị chỉ tồn tại ở nhánh A bị ghép với điều kiện chỉ có ở nhánh B |
| **Context-sensitive** | Các lần gọi cùng một phương thức từ caller/receiver khác nhau có được phân biệt không? | Dữ liệu từ lần gọi này lẫn vào lần gọi khác |
| **Object/heap-sensitive** | Những đối tượng cấp phát hoặc ngữ cảnh đối tượng khác nhau có được phân biệt không? | `a.count` và `b.count` bị gộp dù `a != b` |
| **Index-sensitive** với mảng | `array[0]` và `array[1]` có được theo dõi riêng không? | Ghi vào `array[0]` làm ta tưởng `array[1]` đổi giá trị |

Các trục độ nhạy **có thể kết hợp**. Một analyzer có thể field-sensitive nhưng flow-insensitive; hoặc flow-sensitive mà gộp nhiều field vào cùng một ô. Không có quy tắc rằng bật field sensitivity sẽ tự động bật các loại khác.

### Ví dụ: field-sensitive nhưng không phân biệt đường đi

```java
final class Pair {
    String left;
    String right;
}

static String choose(boolean flag) {
    Pair pair = new Pair();
    if (flag) {
        pair.left = "L";
    } else {
        pair.right = "R";
    }
    return pair.left;
}
```

Phân tích có phân biệt field biết `left` khác `right`. Nhưng nếu chỉ giữ một trạng thái gộp sau `if`, nó vẫn phải thừa nhận `pair.left` có thể là `null` khi `flag == false` (mặc định của field mới tạo). Khi `return pair.left`, **null là kết quả hợp lệ của phương thức**, không phải một cảnh báo false positive tự động.

Nếu caller lập tức gọi `choose(flag).length()`, tồn tại đường `flag == false` làm NPE; field sensitivity không thể thay thế điều kiện nhánh. Ví dụ này nhấn mạnh việc **giữ riêng field không làm biến mất tính bất định của đường đi**.

## 8. Danh tính trường: cùng tên chưa chắc cùng field

Java cho phép các lớp khác nhau khai báo field cùng tên. Ở kế thừa, một field khai báo ở lớp con có thể **che** (*hide*) field cùng tên của lớp cha; truy cập field không dùng dispatch đa hình như lời gọi phương thức ảo.

```java
class Parent {
    int value = 1;
}

class Child extends Parent {
    int value = 2;
}

Child child = new Child();

System.out.println(child.value);           // 2: Child.value
System.out.println(((Parent) child).value); // 1: Parent.value
```

Cả hai thao tác ở đây dùng **cùng một đối tượng Child** tại runtime, nhưng truy cập **hai field khác nhau**: `Child.value` và `Parent.value`. Một mô hình chỉ dùng chuỗi tên `"value"` có thể làm lẫn chúng.

Trong mã nguồn, analyzer cần **symbol resolution** để xác định khai báo field. Ở bytecode Java, các lệnh truy cập field dùng **tham chiếu trường** có thông tin lớp, tên và descriptor, thay vì chỉ một tên đơn lẻ.

| Loại truy cập | Bytecode Java liên quan | Cần mô hình hóa |
| --- | --- | --- |
| Đọc instance field | `getfield` | Receiver object + field được phân giải |
| Ghi instance field | `putfield` | Receiver object + field được phân giải |
| Đọc static field | `getstatic` | Field tĩnh của lớp/kiểu khai báo |
| Ghi static field | `putstatic` | Field tĩnh của lớp/kiểu khai báo |

Bảng là mô tả khái niệm các instruction, không phải một dump bytecode cụ thể. Khi đọc bytecode thực, cần xét liên kết field reference, luật truy cập, class initialization, ngoại lệ và ý nghĩa stack của JVM.

### Static field không phải field riêng của từng instance

```java
final class Metrics {
    static int globalCount;
    int localCount;
}

Metrics a = new Metrics();
Metrics b = new Metrics();

a.localCount = 1;
b.localCount = 2;
Metrics.globalCount = 9;
```

Ở đây:

- `a.localCount` và `b.localCount` là **hai ô instance field** khác nhau, nếu `a` và `b` là hai object được tạo riêng.
- `Metrics.globalCount` là **một static field** theo danh tính lớp được nạp, không phải một bản sao riêng trong mỗi instance.

Phân tích field-sensitive cần giữ đúng sự phân biệt giữa instance và static; một mô hình quá ngây thơ như “mọi field được đánh địa chỉ bằng receiver object” sẽ không xử lý static field chính xác. Với môi trường có nhiều class loader hoặc những lớp tương ứng, danh tính class runtime và phạm vi phân tích cũng có thể quan trọng.

## 9. Trường lồng nhau, access path và alias

Đối tượng Java thường chứa tham chiếu tới đối tượng khác:

```java
final class Address {
    String city;
}

final class Customer {
    Address address;
    String displayName;
}

Address shared = new Address();
shared.city = "Huế";

Customer a = new Customer();
Customer b = new Customer();
a.address = shared;
b.address = shared;
a.displayName = "Lan";
b.displayName = "Minh";

b.address.city = "Đà Nẵng";

System.out.println(a.address.city); // Đà Nẵng
System.out.println(a.displayName);  // Lan
```

Trong ví dụ:

- `a` và `b` là hai đối tượng `Customer` khác nhau.
- `a.address` và `b.address` lại chứa **cùng tham chiếu** tới `Address`.
- `a.displayName` và `b.displayName` là hai instance field riêng của hai đối tượng `Customer`.
- `b.address.city = ...` ghi vào field `city` của **đối tượng `Address` dùng chung**, nên đọc qua `a.address.city` thấy giá trị mới.

Một mô hình field-sensitive nhưng **không hiểu alias của `address`** vẫn có thể thất bại. Mô hình cần theo đường:

```text
a ─► Customer O1 ──address──► Address O3 ──city──► "Đà Nẵng"
b ─► Customer O2 ──address──► Address O3

a.displayName = "Lan"
b.displayName = "Minh"
```

**Access-path sensitivity** có thể biểu diễn những đường như `a.address.city`; một biểu diễn heap theo đối tượng và field có thể đi qua nhiều bước load. Việc biểu diễn đường dài và alias trong heap có thể cần tóm tắt, giới hạn độ sâu hoặc phân tích points-to để tránh tăng chi phí không kiểm soát.

### `final` không làm toàn bộ đồ thị đối tượng bất biến

```java
final class User {
    final Address address;

    User(Address address) {
        this.address = address;
    }
}

Address address = new Address();
address.city = "Hà Nội";

User user = new User(address);
address.city = "Đà Lạt";

System.out.println(user.address.city); // Đà Lạt
```

`final` ngăn gán lại field `user.address` theo quy tắc khởi tạo hợp lệ, nhưng **không** khiến đối tượng `Address` được tham chiếu trở nên bất biến. Phân tích field-sensitive phải tách “field tham chiếu không đổi” và “các field trong đối tượng đích có thể đổi”.

## 10. Mảng và collection: field sensitivity chưa đủ

Mảng Java không được truy cập như các instance field có tên riêng cho từng phần tử. Hai tham chiếu cùng mảng, hai chỉ số khác nhau và điều kiện trên chỉ số đều ảnh hưởng đến nơi đọc–ghi:

```java
int[] numbers = {2, 4, 6};
int[] alias = numbers;

alias[0] = 10;
System.out.println(numbers[0]); // 10
System.out.println(numbers[1]); // 4
```

Để phân biệt `numbers[0]` với `numbers[1]`, analyzer cần một mức **index/array-element sensitivity** hoặc một mô hình nội dung mảng đủ chính xác. Field sensitivity của `obj.field` **không tự động** bảo đảm phân biệt hai phần tử mảng.

Tương tự, một `Map<String, String>` có thể lưu nhiều giá trị theo **key**; công cụ muốn biết `map.get("user")` khác `map.get("query")` cần mô hình thư viện hoặc độ nhạy theo key. Một `List` có các phần tử theo index; một `StringBuilder` thay đổi nội dung bên trong qua lời gọi `append`. Không nên coi tất cả các cấu trúc này như những field Java tường minh.

**Kết luận thực hành:** vấn đề “giữ riêng các phần dữ liệu khác nhau” rộng hơn field sensitivity; lựa chọn cụ thể phụ thuộc kiểu dữ liệu, thao tác API và mức chính xác cần thiết.

## 11. Ví dụ bảo mật: trường chứa input không làm mọi trường khác bị taint

Xét một ứng dụng web sử dụng hai trường kiểu `String`:

```java
final class QueryContext {
    String rawInput;
    String safeSql;
}

void execute(HttpServletRequest request, Connection connection)
        throws SQLException {
    QueryContext context = new QueryContext();

    context.rawInput = request.getParameter("q");
    context.safeSql = "SELECT COUNT(*) FROM users";

    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(context.safeSql)) {
        // Xử lý kết quả...
    }
}
```

Giả sử đầu vào HTTP được mô hình hóa là **tainted source**, còn literal SQL cố định được xem là không chịu ảnh hưởng từ request. Hai trường của `context` cùng là `String` nhưng có nguồn giá trị khác nhau:

```text
H(O_context, rawInput) = TAINTED
H(O_context, safeSql)  = UNTAINTED
```

Một mô hình **field-sensitive** có thể chứng minh đường dữ liệu từ `rawInput` **không truyền vào** `safeSql` trong đoạn code đã cho. Phép gọi `executeQuery(context.safeSql)` nhận một chuỗi cố định. Không có đường ghép input người dùng vào cấu trúc SQL ở đây.

Một mô hình field-insensitive có thể gộp cả hai trường `String` và thấy:

```text
H_FI(O_context) = MAYBE_TAINTED
```

Sau đó nó có thể báo **possible SQL injection** dù trường được truyền tới sink thực tế chứa chuỗi literal cố định. Đây là một **false positive tiềm năng do gộp field**, trong điều kiện không có alias/side effect khác thay đổi `safeSql`.

Ngược lại, nếu code thực sự là:

```java
context.safeSql =
        "SELECT * FROM users WHERE name = '" + context.rawInput + "'";
```

thì field-sensitive analysis **phải** truyền taint từ `rawInput` sang `safeSql` qua biểu thức nối chuỗi. Chỉ vì hai field tách biệt không có nghĩa giá trị không thể chảy từ field này sang field kia.

Trong ứng dụng thật, **không nên** dựng SQL từ input chưa tin cậy bằng cách nối chuỗi. Khi cần truyền giá trị, dùng parameterization thích hợp:

```java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, context.rawInput);
    try (ResultSet rows = statement.executeQuery()) {
        // Xử lý kết quả...
    }
}
```

**Bài học về chứng cứ:** Field sensitivity giúp xác định **trường nào mang dữ liệu tainted**, nhưng để kết luận nguy cơ SQL injection còn cần source–sink model, chuỗi thao tác, alias, điều kiện đường đi và hợp đồng API JDBC. Một cảnh báo chỉ có nghĩa “có thể” nếu đường tới sink chưa được xác nhận đầy đủ.

## 12. Field sensitivity ảnh hưởng false positive và false negative thế nào?

Một mô hình heap được xây dựng **sound nhưng thô** thường giữ nhiều khả năng hơn thực tế. Điều đó có thể làm tăng **false positive**:

- Hai trường `String` bị gộp nên trường an toàn bị coi có thể tainted.
- Một trường `nullable` làm trường khác bị coi có thể null.
- Ghi một field làm công cụ tưởng mọi field của object có thể đã thay đổi.

**False negative** có thể xuất hiện nếu mô hình gộp được cập nhật **không sound**, hoặc nếu analyzer bỏ sót side effect, alias, reflection, callback hay đường gọi framework. Ví dụ:

```java
final class RequestState {
    String raw;
    String finalQuery;
}
```

Giả sử công cụ gộp `raw` và `finalQuery` vào cùng một ô, rồi sau `finalQuery = "SELECT 1"` nó **strong update** ô chung thành `UNTAINTED`, trong khi `raw` vẫn giữ dữ liệu người dùng. Nếu một đường sau đó đọc `raw` để xây SQL nguy hiểm, việc xóa mất trạng thái taint có thể khiến engine không cảnh báo. **Đó là lỗi của cách cập nhật trên mô hình trừu tượng**, không phải hệ quả tất yếu rằng field-insensitive luôn gây false negative.

Muốn an toàn, một mô hình field-insensitive sound thường dùng cập nhật bảo thủ (ví dụ weak update), chấp nhận **mất độ chính xác**. Field sensitivity giúp giảm gộp trường, nhưng nó vẫn có thể gặp false negative nếu mô hình alias, ngoại lệ hoặc thư viện không đầy đủ.

### Độ nhạy không đồng nghĩa soundness

- **Precision:** có bao nhiêu cảnh báo thừa do mô hình bao quá rộng?
- **Soundness (trong phạm vi mô hình):** các hành vi thực sự liên quan có được bao phủ không?
- **Scalability:** phân tích có chạy được trên dự án và trong ngân sách CI không?

Một công cụ có độ nhạy cao có thể **chính xác hơn** nhưng chạy chậm hoặc hết ngân sách. Một công cụ ít nhạy có thể nhanh và sound trong mô hình của nó, nhưng cho nhiều false positive. Đừng xếp hạng công cụ chỉ dựa trên việc có chữ “field-sensitive” trong mô tả.

## 13. Bytecode, reflection và framework làm bài toán khó hơn

### Bytecode truy cập field bằng lệnh và ký hiệu đã được liên kết

Ở mã nguồn Java, analyzer có thể thấy `customer.address.city` là một chuỗi truy cập field qua AST. Trong bytecode, truy cập tương ứng thành chuỗi instruction như `getfield`, `putfield` và những thao tác trên operand stack. Công cụ đọc bytecode cần mô hình đúng **đối tượng receiver, trường được tham chiếu và đường đi dữ liệu qua stack**.

Tên trường giống nhau ở nhiều lớp không được coi tự động là một field. Ngược lại, field khác nhau trên cùng object phải được tách theo đúng danh tính nếu chọn field-sensitive.

### Reflection và mã được sinh

```java
Field field = target.getClass().getDeclaredField(fieldName);
field.setAccessible(true);
field.set(target, newValue);
```

Ở đây tên trường `fieldName` là dữ liệu runtime. Nếu analyzer không biết giá trị hoặc không mô hình hóa reflection, nó có thể không xác định chính xác field nào bị ghi. Cách xử lý bảo thủ có thể là **làm mất hiệu lực** (*havoc*) trạng thái của tập field khả dĩ, khiến nhiều giá trị trở thành unknown.

Một số framework dùng dependency injection, data binding, serialization/deserialization hoặc annotation processing để gán field mà code nguồn không có lệnh gán tường minh. Không được suy ra “field không bao giờ bị sửa” chỉ vì tìm trong cùng file không có `obj.field = ...`. Phân tích phải biết mã được sinh, cấu hình, callback, call graph và phạm vi thực thi.

### Đồng thời và shared mutable state

```java
final class SharedSettings {
    String host = "localhost";
    String token;
}
```

Nếu nhiều thread dùng chung `SharedSettings` và có thể ghi `host` hoặc `token`, một phân tích field-sensitive vẫn phải tính đến Java Memory Model và khả năng can thiệp. Field sensitivity giúp phân biệt **field nào** được sửa; nó không tự chứng minh các truy cập không xảy ra đồng thời, có visibility bảo đảm hoặc được đồng bộ hóa.

Các ví dụ tuyến tính ở bài này giả định không có đường can thiệp ngoài đoạn minh họa. Trong chương trình thực, cần xác định object có escape, thread khác có thể truy cập hay không, và có cơ chế đồng bộ thích hợp không.

## 14. Chi phí và lựa chọn độ nhạy

Field-sensitive analysis phải lưu/lan truyền nhiều thông tin hơn vì mỗi trường được theo dõi riêng. Nếu có `N` đối tượng trừu tượng và `F` trường phân biệt, một **mô hình bảng đặc** có thể có cỡ `N × F` ô, so với `N` ô khi mỗi đối tượng chỉ có một trạng thái field gộp. Đây là **mô hình minh họa**, không phải công thức chi phí cố định cho mọi engine: triển khai thực tế thường dùng cấu trúc thưa, chia sẻ trạng thái, tóm tắt heap hoặc chỉ theo dõi những field liên quan.

Lợi ích và chi phí thường phụ thuộc vào:

- **Số trường cùng kiểu / cùng vai trò:** nhiều trường `String` độc lập dễ bị trộn trong phân tích field-insensitive.
- **Số đối tượng và alias:** càng nhiều khả năng points-to, càng nhiều ô heap có thể được đọc/ghi.
- **Độ sâu truy cập:** `a.b.c.d` có thể đòi hỏi nhiều bước truy vết.
- **Đường gọi liên thủ tục:** summary có thể phải mô tả những field nào được đọc/ghi.
- **Reflection, dynamic binding, framework:** thiếu mô hình có thể làm mất lợi ích của field sensitivity.
- **Ngân sách độ trễ:** IDE ưu tiên phản hồi nhanh; phân tích bảo mật CI có thể chấp nhận chi phí cao hơn cho những vùng quan trọng.

Một chiến lược thực tế là chỉ áp phân tích sâu khi quy tắc cần **độ chính xác trên dữ liệu heap**, rồi dùng kết quả thô ban đầu để lọc ứng viên. Tuy nhiên, không thể tùy tiện áp mô hình thô làm bước tiền lọc mà **loại bỏ đường lỗi thật**, nếu mục tiêu là giữ soundness. Thiết kế phân tích nhiều pha phải đảm bảo những kết luận lọc an toàn theo mô hình tương ứng.

### So sánh khi nào đáng dùng

| Tình huống | Field sensitivity giúp gì? | Có thể vẫn cần gì thêm? |
| --- | --- | --- |
| Nhiều field nullable/nonnull trên cùng object | Tránh nhiễm trạng thái nullness giữa field | Phân tích đường đi và side effect |
| Trường input và trường query/sql trên cùng object | Phân biệt đường dữ liệu bảo mật | Taint propagation, API models, caller |
| Hai object cùng có field `status` | Giữ danh tính field, tránh gộp với field khác | Points-to / object partition |
| Chuỗi `customer.address.city` | Theo từng bước truy cập field | Alias/heap graph, giới hạn độ sâu |
| Ghi qua receiver có nhiều mục tiêu | Theo dõi ô field có khả năng bị sửa | Weak update, path sensitivity |
| Mảng hoặc Map chứa nhiều phần tử | Không đủ chỉ nhờ field sensitivity | Index/key sensitivity, library summaries |

## 15. Đọc cảnh báo trong IDE, build và CI

Khi một cảnh báo Java xuất hiện ở dòng `obj.safeField.length()` hoặc tại một sink bảo mật đọc `obj.field`, đừng kết luận ngay rằng **field sensitivity chưa đủ** hay **analyzer sai**. Hãy lần theo sự kiện và điều kiện:

1. **Xác định chính xác vị trí đọc:** `obj` là tham chiếu nào, `field` thuộc lớp nào, là instance hay static field?
2. **Xem đường ghi–đọc:** có những phép gán nào đến field đó, và chúng có tới được điểm đọc qua CFG không?
3. **Kiểm tra alias:** có tham chiếu khác trỏ cùng object và có thể ghi field ấy không?
4. **Phân biệt dữ liệu của field khác:** cảnh báo có đang gộp thông tin từ field cùng kiểu nhưng khác tên/danh tính không?
5. **Kiểm tra độ nhạy khác:** đường đi, thứ tự gán, caller/context và đối tượng có được phân biệt không?
6. **Xem ngoại lệ/mô hình ngoài mã:** reflection, generated code, dependency injection, callback, concurrency có thay trạng thái không?
7. **Tìm bằng chứng:** trace, source-to-sink path, test tái hiện, ví dụ tối giản hoặc kết quả so sánh khi đổi cấu hình.
8. **Quyết định:** sửa bug thực, cải thiện model, thêm test/hợp đồng, hoặc suppress cục bộ nếu có bằng chứng cảnh báo là false positive.

**Trong IDE**, truy theo định nghĩa field và các lệnh gán giúp dựng lại mô hình heap nhỏ. **Trong build/CI**, công cụ cần phân tích đúng source/bytecode và dependency; báo cáo nên lưu phiên bản Java, rule, cấu hình độ nhạy và đường witness. Các công cụ như PMD, SpotBugs, Error Prone hay các SAST engine chuyên sâu có mức phân tích heap khác nhau; **không mặc định** mọi công cụ đều cung cấp field-sensitive interprocedural analysis.

Khi một thay đổi cấu hình làm giảm số cảnh báo, cần kiểm tra nó có giảm **false positive** hay đang làm phân tích **bỏ sót đường dữ liệu**. Số lượng cảnh báo thấp không tự chứng minh độ chính xác cao.

## 16. Bài tập tự kiểm tra

### Bài 1: Hai field cùng kiểu

```java
final class Details {
    String optional;
    String required;
}

static int read() {
    Details d = new Details();
    d.optional = null;
    d.required = "READY";
    return d.required.length();
}
```

Vì sao mô hình field-insensitive có thể cảnh báo NPE? Mô hình field-sensitive kết luận gì nếu không có side effect khác?

### Bài 2: Alias và field sensitivity

```java
final class Counters {
    int success;
    int failure;
}

Counters a = new Counters();
Counters b = a;
a.success = 8;
b.failure = 3;
int x = b.success;
```

`x` bằng bao nhiêu? Mô hình phân tích phải biết ít nhất những thông tin nào để suy ra đúng?

### Bài 3: Cùng field, khác object

```java
Counters first = new Counters();
Counters second = new Counters();
first.success = 1;
second.success = 2;
```

Tại sao field sensitivity tự nó chưa đủ để kết luận `first.success == 1` và `second.success == 2`?

### Bài 4: Weak update

```java
Counters first = new Counters();
Counters second = new Counters();
first.success = 1;
second.success = 2;
Counters target = flag ? first : second;
target.success = 9;
```

Nếu `flag` chưa biết, tập giá trị có thể của `first.success` là gì? Vì sao không được cập nhật mạnh cả hai object trong mô hình gộp nhánh?

### Bài 5: Field hiding

Tại sao `((Parent) child).value` có thể khác `child.value`, dù hai biểu thức cùng tham chiếu đến **một** đối tượng `Child`? Điều này đặt ra yêu cầu gì cho cách định danh field?

### Bài 6: Bảo mật và mô hình quá thô

Một analyzer thấy `ctx.rawInput` có taint và báo lỗi tại `statement.executeQuery(ctx.safeSql)`, dù `ctx.safeSql` chỉ được gán chuỗi hằng trong đoạn mã được phân tích. Trước khi suppress, bạn cần loại trừ những nguyên nhân nào? Field sensitivity cải thiện tình huống ra sao?

### Gợi ý đáp án

1. Mô hình field-insensitive có thể gộp `optional = null` và `required = NON_NULL` vào một ô `MAYBE_NULL`, nên cảnh báo thừa. Field-sensitive giữ riêng `required`, thấy giá trị `"READY"` không null tại điểm gọi.
2. `x == 8`. Cần biết `a` và `b` alias cùng object, `success` và `failure` là hai field khác nhau, và không có ghi đè `success` trên đường tới lần đọc.
3. Vì hai phép truy cập cùng danh tính field `Counters.success` nhưng thuộc **hai đối tượng khác nhau**. Cần phân biệt `O_first` và `O_second` bằng points-to/heap abstraction và luồng gán.
4. `first.success` có thể là `1` hoặc `9`: nếu `flag` sai, lệnh ghi tác động lên `second`. Phân tích path-insensitive phải giữ cả khả năng được và không được ghi; strong update cả hai sẽ loại bỏ trạng thái thực.
5. Java cho phép field của lớp con che field cùng tên ở lớp cha; truy cập field được phân giải theo khai báo/kiểu biên dịch của biểu thức. Công cụ phải định danh theo **field symbol** chứ không chỉ tên chữ.
6. Kiểm tra alias, các phép ghi qua phương thức khác, reflection/framework, đường đi, source–sink model và khả năng giá trị `safeSql` thay đổi. Field sensitivity giúp giữ riêng ô `rawInput` và `safeSql`; không tự thay thế các bước kiểm tra còn lại.

**Ghi nhớ:** **Field sensitivity** cho phép phân tích tĩnh giữ riêng **các trường khác nhau của cùng một đối tượng**. Nó giúp tránh làm lẫn nullness, giá trị hằng và taint, nhưng chỉ hiệu quả khi kết hợp đúng với **points-to, alias, CFG, strong/weak update, phân giải ký hiệu và mô hình thư viện**. Khi đọc cảnh báo Java, hãy kiểm tra *đối tượng nào, trường nào, giá trị đến từ đâu và có đường ghi nào khác khả thi* trước khi kết luận lỗi hay false positive.
