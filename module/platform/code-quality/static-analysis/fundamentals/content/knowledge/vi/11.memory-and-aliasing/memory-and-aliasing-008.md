# Đối tượng thoát khỏi phạm vi và tác động lên suy luận

Khi viết Java, ta thường tạo đối tượng trong một phương thức và giả định rằng nó chỉ được dùng ở đó:

~~~java
static int calculate() {
    Cell cell = new Cell(5);
    cell.value = 8;
    return cell.value;
}
~~~

Trong ví dụ trên, nếu `Cell` là lớp dữ liệu đơn giản, đối tượng không bị trả ra ngoài và không được đưa vào bất kỳ nơi nào khác giữ tham chiếu đến nó, việc suy luận khá dễ: sau phép gán, `cell.value` bằng `8`. Nhưng chuyện sẽ khác nếu phương thức **trả về đối tượng**, **gán tham chiếu vào một field có thể tồn tại lâu hơn**, **truyền đối tượng cho lời gọi chưa rõ hiệu ứng** hoặc **đưa nó vào một callback được lưu lại**.

Những tình huống đó liên quan đến **escape analysis** (*phân tích đối tượng thoát khỏi phạm vi*): xác định một đối tượng hoặc tham chiếu có thể trở nên truy cập được ở đâu ngoài phạm vi đang xét. Kết quả escape analysis kết hợp với **alias/points-to analysis** (*phân tích các tham chiếu có thể trỏ tới cùng đối tượng*) để quyết định một phép gán có thể ảnh hưởng đến giá trị đọc ở vị trí khác hay không.

Bài học thuộc chương **Bộ nhớ và alias** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu tác động của escape lên suy luận luồng dữ liệu, heap, phân tích liên phương thức, các cảnh báo nullness/taint/tài nguyên, và lý do cùng một đoạn mã có thể cho kết quả khác nhau giữa các công cụ Java trong IDE, build và CI.

## 1. Trước hết: biến tham chiếu không phải đối tượng

Java phân biệt **biến tham chiếu** (reference variable) và **đối tượng trên heap theo mô hình ngôn ngữ**. Hai biến có thể giữ cùng một giá trị tham chiếu:

~~~java
final class Cell {
    int value;

    Cell(int value) {
        this.value = value;
    }
}

static int aliasExample() {
    Cell first = new Cell(5);
    Cell second = first;

    second.value = 10;
    return first.value; // 10
}
~~~

Ở đây `first` và `second` **alias** nhau: cả hai cùng trỏ tới đối tượng do `new Cell(5)` tạo ra. Gán `second.value = 10` thay đổi field của **đối tượng chung**, nên `first.value` cũng là `10`.

~~~mermaid
flowchart TD
    F["Biến first"] --> O["Đối tượng Cell#1"]
    S["Biến second"] --> O
    O --> V["field value = 10"]
~~~

Một phép gán tham chiếu có hai dạng với ý nghĩa khác nhau:

~~~java
Cell a = new Cell(1);
Cell b = a;

b.value = 2;     // Sửa đối tượng chung: a.value trở thành 2
b = new Cell(3); // Chỉ thay đổi biến b: a vẫn trỏ đối tượng cũ
~~~

Java **truyền tham số theo giá trị**. Khi truyền một reference vào phương thức, giá trị tham chiếu được sao chép. Phương thức có thể thay đổi field của đối tượng chung, nhưng gán lại chính tham số của nó không tự làm biến tham chiếu ở caller đổi sang đối tượng khác.

## 2. Escape nghĩa là gì?

Một đối tượng **escape khỏi phạm vi phân tích** khi nó có thể được một ngữ cảnh bên ngoài phạm vi đó truy cập thông qua một tham chiếu hoặc một đường đi qua các đối tượng khác.

Với phạm vi là **một phương thức**, các tình huống thường gặp gồm:

- Đối tượng được **trả về** cho caller.
- Tham chiếu được ghi vào **field** của một đối tượng có thể truy cập từ bên ngoài.
- Tham chiếu được ghi vào **static field** có thời gian sống và khả năng truy cập rộng hơn.
- Đối tượng được truyền cho một **callee** mà callee có thể giữ lại hoặc công bố nó.
- Đối tượng bị **capture** trong lambda/callback được lưu lại hoặc gửi cho thành phần khác.
- Tham chiếu được đưa vào cấu trúc chứa (mảng, collection, object graph), rồi **cấu trúc chứa escape**.
- Đối tượng dạng `Throwable` có thể thoát qua một đường `throw` tới bộ xử lý ngoại lệ ở caller.

**Điểm rất quan trọng:** Một biến cục bộ **hết phạm vi** không đồng nghĩa đối tượng mà nó từng trỏ tới **bị hủy**. Nếu đối tượng vẫn được tham chiếu từ nơi khác, nó còn có thể truy cập được sau khi phương thức kết thúc.

### Phạm vi escape được chọn ảnh hưởng kết luận

| Mức xem xét | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Không thoát khỏi phương thức** (*no method escape*) | Có ai ngoài lời gọi hiện tại nhận được đối tượng không? | Đối tượng chỉ được tạo, đọc và bỏ trong phương thức. |
| **Thoát khỏi phương thức** (*method escape*) | Caller hoặc một nơi khác có thể tiếp tục giữ đối tượng không? | `return cell;` |
| **Thoát khỏi thread** (*thread escape*) | Đối tượng có thể được thread khác truy cập không? | Ghi vào trạng thái dùng chung rồi thread khác đọc; truyền qua tác vụ chạy ở thread khác. |
| **Thoát gián tiếp** (*transitive escape*) | Đối tượng có thể được truy cập qua object graph đã escape không? | Trả về `List<Cell>` chứa `cell`. |

**Method escape không tự động là thread escape.** Một phương thức trả đối tượng cho caller cùng thread đã làm đối tượng thoát khỏi phương thức, nhưng chưa chứng minh có truy cập liên thread. Ngược lại, một đối tượng được capture bởi tác vụ thực thi trên thread khác có thể thoát khỏi phạm vi thread.

## 3. Bốn ví dụ trực quan về escape

### 3.1. Đối tượng không escape

~~~java
static int localOnly() {
    Cell cell = new Cell(2);
    cell.value += 3;
    return cell.value; // Trả int, không trả tham chiếu Cell
}
~~~

Kết quả là `5`. Đối tượng `Cell` không được trả về hay ghi vào nơi nào lưu giữ tham chiếu tới nó; trong mô hình đoạn mã này, nó không escape khỏi phương thức.

Trả về **giá trị nguyên lấy từ field** khác với trả về **tham chiếu tới đối tượng chứa field**.

### 3.2. Thoát qua giá trị trả về

~~~java
static Cell makeCell() {
    Cell cell = new Cell(2);
    return cell;
}

static void caller() {
    Cell received = makeCell();
    received.value = 99;
}
~~~

`cell` là biến cục bộ của `makeCell`, nhưng đối tượng `Cell` vẫn được caller giữ và sửa sau khi `makeCell` đã trả về. Do đó đối tượng **method-escape** khỏi `makeCell`.

### 3.3. Thoát qua static field

~~~java
final class Registry {
    static Cell latest;

    static void publish() {
        Cell cell = new Cell(7);
        latest = cell;
    }
}
~~~

Đối tượng `Cell` được truy cập từ nơi khác qua `Registry.latest`. Đây là một dạng công bố tham chiếu vào trạng thái có phạm vi rộng hơn (*publication*).

Tuy nhiên, **việc ghi static field không chứng minh có hai thread cùng truy cập**. Nó tạo một kênh để đối tượng *có thể* được truy cập rộng hơn; muốn kết luận có race, còn cần xét thời gian và các hoạt động thread thực tế.

### 3.4. Thoát gián tiếp qua collection

~~~java
static java.util.List<Cell> createCells() {
    Cell cell = new Cell(4);
    java.util.List<Cell> result = new java.util.ArrayList<>();
    result.add(cell);
    return result;
}
~~~

`cell` không được trả về trực tiếp. Nhưng `result` chứa tham chiếu tới `cell`, rồi chính `result` được trả về. Caller có thể dùng `result.get(0)` để lấy `cell`. Vì vậy `cell` **escape gián tiếp**.

~~~mermaid
flowchart LR
    C["Caller nhận result"] --> L["List result"]
    L --> O["Cell#1"]
    O --> V["value = 4"]
~~~

Không phải mọi trường hợp thêm đối tượng vào collection đều làm nó escape. Nếu collection chỉ tồn tại cục bộ và không rò tham chiếu ra ngoài, các phần tử cũng có thể vẫn được xem là không escape khỏi phạm vi phương thức.

## 4. Tại sao escape làm thay đổi suy luận luồng dữ liệu?

Khi đối tượng không escape và mọi lời gọi liên quan đều được mô hình hóa rõ, bộ phân tích có thể có bằng chứng mạnh về field của nó:

~~~java
static int exactValue() {
    Cell cell = new Cell(1);
    Cell alias = cell;
    alias.value = 6;
    return cell.value; // 6
}
~~~

Bộ phân tích phải biết `alias` trỏ cùng đối tượng với `cell`. Sau đó, nếu chứng minh không có thao tác nào khác thay đổi `value`, nó có thể kết luận `cell.value == 6`.

Nhưng nếu tham chiếu được truyền qua lời gọi chưa biết hiệu ứng:

~~~java
static int afterCallback(java.util.function.Consumer<Cell> action) {
    Cell cell = new Cell(1);
    action.accept(cell); // Callee có thể đọc, ghi field hoặc lưu reference
    return cell.value;
}
~~~

Giả sử `action` khác `null`. Hai cách gọi hợp lệ:

~~~java
int a = afterCallback(c -> {});            // 1
int b = afterCallback(c -> c.value = 9);  // 9
~~~

Nếu chưa biết đối tượng thực tế của `action` hoặc code bên trong `accept`, **không thể kết luận giá trị trả về luôn bằng 1**. Callee có thể sửa field ngay trong lời gọi; thậm chí nó có thể lưu tham chiếu vào một cấu trúc có thời gian sống dài hơn.

Vì vậy, một phân tích **bảo thủ** có thể ghi trạng thái `cell.value` sau lời gọi là **unknown** hoặc một tập giá trị rộng hơn, tùy miền trừu tượng.

**Phân biệt hai sự kiện:**

1. **Escape:** đối tượng có thể được truy cập từ ngoài phạm vi đang xét.
2. **Mutation:** có thao tác thực sự sửa trạng thái đối tượng.

Escape **không tự nó gây mutation**. Nếu chỉ `return cell` và không có sửa đổi nào trước điểm đọc, bộ phân tích vẫn có thể suy ra giá trị chính xác. Điều làm thông tin phải mở rộng là **khả năng xuất hiện hiệu ứng chưa biết hoặc những đường ghi khác**.

## 5. Points-to analysis: đối tượng nào có thể bị ảnh hưởng?

**Points-to analysis** xấp xỉ tập đối tượng hoặc vị trí cấp phát mà mỗi biến tham chiếu có thể trỏ tới. Ví dụ:

~~~java
static int choose(boolean flag) {
    Cell a = new Cell(1);   // O1
    Cell b = new Cell(2);   // O2
    Cell target = flag ? a : b;

    target.value = 7;
    return a.value;
}
~~~

Theo giá trị `flag`:

- Nếu `flag == true`, `target` alias `a`; gán `target.value = 7` làm `a.value == 7`.
- Nếu `flag == false`, `target` alias `b`; gán chỉ làm `b.value == 7`, còn `a.value == 1`.

Kết quả phương thức là `7` hoặc `1` tùy tham số, **không** luôn là `7`.

Một points-to graph trừu tượng:

~~~mermaid
flowchart TD
    A["a"] --> O1["O1: new Cell(1)"]
    B["b"] --> O2["O2: new Cell(2)"]
    T["target"] --> O1
    T --> O2
~~~

Tại điểm gán, tập `pointsTo(target) = {O1, O2}` khi gộp cả hai nhánh. Bộ phân tích không thể mặc định ghi vào đúng `O1` trong mọi đường. Tùy mức phân biệt đường đi, nó phải tính phép cập nhật lên từng đối tượng khả dĩ.

### May-alias và must-alias

| Quan hệ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Must-alias** | Hai tham chiếu chắc chắn chỉ cùng một đối tượng ở điểm đang xét | `Cell b = a;` và chưa gán lại |
| **May-alias** | Có ít nhất một đường hợp lệ khiến chúng trỏ cùng đối tượng | `target = flag ? a : b;` |
| **No-alias** | Có bằng chứng hai tham chiếu không thể chỉ cùng đối tượng | Hai đối tượng vừa cấp phát độc lập, chưa bị gộp qua phép truyền |

Trong phân tích liên phương thức, tham số cũng có thể alias nhau:

~~~java
static void setBoth(Cell a, Cell b) {
    a.value = 1;
    b.value = 2;
}
~~~

Nếu caller truyền **cùng một đối tượng** cho `a` và `b`, giá trị cuối cùng là `2` do phép gán thứ hai ghi đè. Nếu truyền hai đối tượng khác nhau, `a.value == 1` và `b.value == 2`. Không được suy từ **hai tên tham số** rằng luôn có hai đối tượng độc lập.

## 6. Strong update và weak update

Một quyết định kỹ thuật quan trọng trong phân tích heap là phân biệt **strong update** và **weak update**.

- **Strong update:** loại trạng thái cũ của một vị trí bộ nhớ trừu tượng và thay bằng trạng thái mới khi đã đủ bằng chứng phép ghi nhắm tới **đúng vị trí đó**.
- **Weak update:** giữ cả khả năng cũ và mới khi phép ghi có thể chạm tới nhiều vị trí hoặc mô hình chưa biết chính xác đối tượng đích.

Với miền tập giá trị đơn giản:

~~~text
Trước ghi:  O1.value ∈ {1}
Ghi chắc chắn O1.value = 7
Sau strong update: O1.value ∈ {7}

Trước ghi:  O1.value ∈ {1}
Ghi có thể vào O1 hoặc O2
Sau weak update cho O1: O1.value ∈ {1, 7}
~~~

Trong `choose(flag)`, nếu bộ phân tích không tách hai nhánh, phép gán `target.value = 7` là **may-write** lên `O1` và `O2`. Đối với `O1`, kết quả bảo thủ là `{1, 7}`, không phải chỉ `{7}`.

**Không được đánh đồng “object không escape” với “luôn được strong update”.** Để strong update an toàn còn cần bằng chứng về **tính đơn nhất của vị trí trừu tượng và khả năng alias**, kể cả khi một allocation site có thể đại diện cho nhiều đối tượng concrete trong vòng lặp hoặc qua nhiều lần gọi.

Ngược lại, một đối tượng đã escape nhưng tại một điểm chương trình vẫn có thể được strong update nếu phân tích chứng minh chính xác vị trí bị ghi và loại trừ các yếu tố liên quan. Escape là một tín hiệu ảnh hưởng độ chính xác, **không phải quy tắc thay thế duy nhất**.

## 7. Escape và phân tích liên phương thức

Một lời gọi phương thức có thể **giữ** tham chiếu, **thay đổi field** hoặc **trả một alias** về caller.

~~~java
final class Holder {
    private Cell saved;

    void save(Cell cell) {
        this.saved = cell;
    }

    Cell get() {
        return saved;
    }
}
~~~

Khi gọi:

~~~java
Holder holder = new Holder();
Cell local = new Cell(3);
holder.save(local);
Cell again = holder.get();
again.value = 11;
// local.value cũng là 11
~~~

`local` đã escape khỏi phạm vi của lời gọi `save` nếu `holder` có thể được truy cập sau đó. `again` và `local` cùng tham chiếu đối tượng, nên một ghi ở caller sau có thể ảnh hưởng mọi alias.

Một bộ phân tích liên phương thức hữu ích thường cần **method summary**:

| Hiệu ứng của callee | Thông tin cần lưu |
| --- | --- |
| Có giữ reference hay không? | Tham số có bị ghi vào field/static field/callback? |
| Có sửa heap hay không? | Field nào có thể bị ghi, trên đối tượng nào? |
| Có trả alias hay đối tượng mới? | Return có thể cùng đối tượng với tham số? |
| Có ném exception? | Những đường nào có thể bỏ qua phần code sau lời gọi? |
| Có gọi callback? | Callback nhận đối tượng nào, có thể giữ hoặc sửa nó? |

Một summary lý tưởng có thể nói `Holder.save(cell)` ghi tham chiếu `cell` vào `this.saved`, còn `Holder.get()` trả về alias của `this.saved`. Nếu thiếu summary và không có thân phương thức, công cụ có thể phải giả định hiệu ứng rộng hơn, tùy mục tiêu và chính sách soundness.

### Truyền cho callee không nhất thiết là escape

~~~java
static int inspect(Cell cell) {
    return cell.value; // Chỉ đọc
}

static int useLocally() {
    Cell cell = new Cell(5);
    return inspect(cell);
}
~~~

Nếu công cụ thấy được thân `inspect` và chứng minh nó không lưu reference, thì chỉ **truyền tham số** chưa làm `cell` escape khỏi `useLocally`. Điều kiện này thay đổi nếu `inspect` là lời gọi ngoài phạm vi hoặc callback có thể giữ reference.

Vì vậy phát biểu “hễ truyền object làm đối số là object escape” là **quá mạnh**.

## 8. Escape qua lambda, callback và thread khác

### 8.1. Capture trong lambda

~~~java
static Runnable createTask() {
    Cell cell = new Cell(1);

    return () -> {
        System.out.println(cell.value);
    };
}
~~~

Lambda capture tham chiếu `cell`. Phương thức `createTask` trả về `Runnable` chứa hành vi có thể đọc `cell` sau đó, vì vậy đối tượng `Cell` **escape gián tiếp thông qua closure/lambda**.

Điểm đáng chú ý: biến cục bộ `cell` tuân theo quy tắc *effectively final* vì reference không bị gán lại; nhưng object `Cell` vẫn mutable. Một caller có thể giữ `Runnable` lâu hơn vòng đời của lời gọi `createTask`.

### 8.2. Executor có thể làm đối tượng được truy cập từ thread khác

~~~java
static void submit(java.util.concurrent.Executor executor) {
    Cell cell = new Cell(1);

    executor.execute(() -> System.out.println(cell.value));
    cell.value = 2;
}
~~~

Đối tượng được capture và chuyển qua `executor.execute`. Việc thực thi thực tế tùy implementation: có executor chạy ngay trong thread gọi, có executor chạy thread khác hoặc từ chối tác vụ. **Không được tự suy luận chắc chắn callback luôn chạy bất đồng bộ.**

Nếu task thật sự chạy ở thread khác, cần xem **thread escape**, quan hệ *happens-before*, đồng bộ và khả năng data race. Trong ví dụ có `cell.value = 2` sau khi submit, không có đủ căn cứ để bảo đảm mọi lần in sẽ thấy `2`.

### 8.3. Thread.start và việc công bố đối tượng

~~~java
static void startWorker() {
    Cell cell = new Cell(1);

    Thread worker = new Thread(() -> System.out.println(cell.value));
    worker.start();

    cell.value = 2;
}
~~~

`Thread.start()` tạo đường thực thi trên thread khác. Việc `cell` được capture làm nó có khả năng được đọc từ thread mới. Quy tắc Java Memory Model thiết lập quan hệ *happens-before* từ các hành động trước `start()` đến thread mới; phép ghi `cell.value = 2` **sau** `start()` không tự được sắp thứ tự trước lần đọc của thread kia. Cần đồng bộ phù hợp nếu yêu cầu giá trị xác định.

**Thread escape không phải bằng chứng mặc định có race**. Muốn kết luận race còn cần các truy cập xung đột, thứ tự đồng bộ và khả năng đồng thời. Một đối tượng được chia sẻ nhưng chỉ đọc bất biến hoặc được đồng bộ đúng có thể an toàn.

## 9. Thoát `this` trong constructor

Escape có thể xảy ra ngay khi đối tượng **chưa hoàn tất khởi tạo**.

~~~java
final class EarlyPublish {
    static EarlyPublish shared;
    int ready;

    EarlyPublish() {
        shared = this; // Công bố tham chiếu khi constructor chưa kết thúc
        ready = 42;
    }
}
~~~

Sau phép gán `shared = this`, một thành phần khác có đường lấy tham chiếu đến đối tượng. Nếu thread khác đọc `shared` và `ready` mà không có đồng bộ thích hợp, nó có thể quan sát trạng thái chưa hoàn tất hoặc hành vi không như mong đợi.

Mẫu này thường được gọi là **this-escape**. Đây là dấu hiệu để kiểm tra thiết kế khởi tạo và công bố an toàn (*safe publication*), không phải bằng chứng rằng chương trình chắc chắn gặp lỗi trên mọi lần chạy. Thứ tự nhìn thấy các phép ghi phụ thuộc đồng bộ và Java Memory Model.

Một biến thể khác là gọi phương thức instance có thể bị override từ constructor: trong một số tình huống, lớp con có thể quan sát đối tượng trước khi phần khởi tạo lớp con hoàn tất. Đó là vấn đề liên quan đến dispatch và khởi tạo, nhưng không nên mặc định mọi lời gọi nội bộ trong constructor đều làm reference escape ra ngoài.

## 10. Escape tác động gì đến nullness, taint và tài nguyên?

### 10.1. Nullness sau lời gọi có hiệu ứng chưa biết

~~~java
static void process(Cell cell,
                    java.util.function.Consumer<Cell> action) {
    cell.value = 1;
    action.accept(cell);
    int result = cell.value;
}
~~~

Nếu chỉ xét field `int value` thì không có vấn đề `null` ở field này; nhưng phép phân tích giá trị **không thể tự coi `result == 1`** khi `action` có thể sửa `cell.value`.

Với field reference:

~~~java
final class Record {
    String name;
}

static int nameLength(Record record,
                      java.util.function.Consumer<Record> hook) {
    record.name = "guest";
    hook.accept(record);
    return record.name.length();
}
~~~

Nếu hook có thể đặt `record.name = null`, `nameLength` có thể ném NPE sau khi hook trả về. Ngược lại, nếu contract/hành vi của hook đã được chứng minh không sửa `name`, cảnh báo tại `length()` có thể được loại bỏ.

### 10.2. Taint qua object được giữ lại

~~~java
final class RequestData {
    String query;
}

static void registerRequest(Service service, String userInput) {
    RequestData data = new RequestData();
    data.query = userInput;
    service.retain(data);
}
~~~

`Service` là kiểu ứng dụng giả định có phương thức `retain`. Nếu `userInput` có thể đến từ request chưa tin cậy và `retain` lưu `data` để sử dụng sau, thông tin **tainted** cần đi qua quan hệ:

~~~text
userInput → data.query → service giữ data → lần đọc sau → sink
~~~

Nếu phân tích chỉ theo dõi `userInput` trong phạm vi `registerRequest` rồi bỏ thông tin khi hàm kết thúc, nó có thể **bỏ sót** đường đến sink. Tuy nhiên, việc một object chứa input không tin cậy **không tự động** chứng minh có SQL injection: phải có lời gọi sink nguy hiểm, đường truyền dữ liệu và quy tắc source/sink tương ứng.

### 10.3. Tài nguyên và ownership

~~~java
static java.io.InputStream openStream(java.nio.file.Path path)
        throws java.io.IOException {
    return java.nio.file.Files.newInputStream(path);
}
~~~

Tham chiếu tài nguyên được trả cho caller; trách nhiệm đóng tài nguyên thường được chuyển cho code nhận kết quả theo contract API. Một luật phát hiện rò rỉ tài nguyên **không nên** mặc định coi mọi `return stream` là leak tại callee, nếu API thiết kế rõ rằng caller chịu trách nhiệm đóng.

Ở chiều ngược lại, nếu phương thức mở stream rồi lưu vào một field hoặc callback, công cụ cần theo dõi **ai sở hữu** và **đường nào đóng** tài nguyên, kể cả ngoại lệ. Escape analysis kết hợp với *typestate* (`OPEN`, `CLOSED`, `MAYBE_OPEN`) và phân tích luồng điều khiển mới có thể đưa ra kết luận phù hợp.

## 11. Escape analysis trong compiler khác gì phân tích lỗi?

Thuật ngữ **escape analysis** còn thường xuất hiện khi bàn về JVM JIT compiler và tối ưu hóa hiệu năng.

Một trình biên dịch có thể chứng minh đối tượng không escape và dùng thông tin đó để cân nhắc:

- **Scalar replacement:** thay đối tượng trung gian bằng các giá trị riêng lẻ nếu có thể giữ nguyên ngữ nghĩa quan sát được.
- **Allocation elimination:** loại bỏ một số cấp phát vật lý không cần thiết sau tối ưu hóa.
- **Lock optimization:** tối ưu các thao tác đồng bộ trong những điều kiện được chứng minh an toàn.

**Không được suy ra rằng đối tượng Java không escape thì chắc chắn được cấp phát trên stack.** Vị trí cấp phát vật lý và tối ưu hóa là chi tiết implementation/JIT, phụ thuộc chương trình, phiên bản JVM, profiling và điều kiện runtime. Java vẫn mô tả đối tượng và tham chiếu theo ngữ nghĩa ngôn ngữ, dù máy ảo có thể tối ưu cách triển khai.

| Mục tiêu | Câu hỏi chính | Ví dụ lợi ích |
| --- | --- | --- |
| **Phân tích tĩnh phát hiện lỗi** | Ai có thể truy cập/sửa đối tượng ở điểm này? | Xác định NPE, taint, tài nguyên bị rò hoặc cảnh báo giả |
| **Phân tích interprocedural/heap** | Tham chiếu đi qua field, return, callback và thread thế nào? | Tạo summary, points-to graph và effect analysis |
| **Compiler/JIT optimization** | Có thể loại bớt allocation/copy/lock mà vẫn giữ hành vi không? | Giảm chi phí runtime nếu chứng minh được |

Hai mục tiêu sử dụng khái niệm escape có liên quan, nhưng không được dùng kết luận từ một công cụ phân tích lỗi để khẳng định một JVM cụ thể đã thực hiện một tối ưu hóa nhất định.

## 12. Vì sao escape analysis thường chỉ cho xấp xỉ?

Công cụ không phải lúc nào cũng có đầy đủ mã hoặc trạng thái runtime:

- **Interface và đa hình:** `action.accept(cell)` có thể dispatch đến nhiều implementation.
- **Reflection, dynamic proxy và dependency injection:** đối tượng có thể được lưu hoặc truy cập qua đường khó thấy trong call graph.
- **Native code và thư viện không có thân:** thiếu summary về field writes hoặc object retention.
- **Collection và heap phức tạp:** nhiều đối tượng có thể nằm trong cùng cấu trúc, được truy cập qua alias khác nhau.
- **Callback và bất đồng bộ:** object có thể được dùng về sau hoặc thread khác.
- **Vòng lặp:** một allocation site có thể tương ứng nhiều object concrete khác nhau; việc gộp theo site có thể tạo false alias.
- **Concurrency và shared mutable state:** trạng thái có thể thay đổi giữa các điểm nếu có truy cập được phép từ thread khác.
- **Giới hạn tài nguyên:** phân tích nhạy ngữ cảnh, nhạy đường đi và heap chi tiết làm tăng thời gian/bộ nhớ.

Một phép phân tích **may-escape** bảo thủ có thể đánh dấu đối tượng là *có thể escape* khi không chứng minh được nó ở lại cục bộ. Cách làm này giảm nguy cơ bỏ sót hiệu ứng nhưng có thể khiến bộ phân tích khó kết luận chính xác giá trị field, từ đó tăng **false positive**.

Ngược lại, nếu giả định một lời gọi ngoài là không lưu tham chiếu trong khi thực tế có giữ, công cụ có thể **bỏ sót** đường dữ liệu hoặc thay đổi field trong các lượt sử dụng sau.

## 13. Ví dụ so sánh hai cách mô hình hóa

Xét:

~~~java
static int readAfterHook(java.util.function.Consumer<Cell> hook) {
    Cell cell = new Cell(5);
    hook.accept(cell);
    return cell.value;
}
~~~

Giả sử `hook` được caller truyền hợp lệ và không ném exception trên những đường bình thường được phân tích.

**Cách A — Có summary chính xác:** Công cụ biết tại call site cụ thể rằng `hook` chỉ đọc `cell.value`, không lưu reference và không ghi field. Kết quả có thể được xác định là `5`.

**Cách B — Callee không rõ:** Công cụ không biết `hook` có thể sửa hay lưu `cell` hay không. Nó cần đưa thêm khả năng vào mô hình, nên không được khẳng định `cell.value == 5` sau `accept`.

Cả hai cách tiếp cận có thể dựa vào cùng một CFG nội phương thức. Khác biệt nằm ở **mô hình lời gọi, points-to/alias và hiệu ứng trên heap**.

| Trạng thái tại `return` | Có model hook chỉ đọc | Không rõ implementation của hook |
| --- | --- | --- |
| `cell` chắc chắn được tạo trong phương thức? | Có | Có |
| `cell` có bị ghi qua hook? | Không, theo summary | Có thể |
| `cell` có được hook lưu lại? | Không, theo summary | Có thể |
| `cell.value` chắc chắn bằng `5`? | Có | Không đủ bằng chứng |
| Hành động phân tích phù hợp | Giữ giá trị chính xác | Dùng xấp xỉ bảo thủ, kiểm tra thêm target/summary |

Đây là ví dụ vì sao phân tích nhiều ngữ cảnh hoặc thêm model thư viện có thể cải thiện chất lượng finding mà không cần thay đổi chính mã đang kiểm tra.

## 14. Quy trình đọc cảnh báo có liên quan đến object escape

Khi công cụ IDE, build hoặc CI báo nguy cơ ở field hoặc tại lời gọi:

1. **Xác định đối tượng concrete/abstract được nhắc đến:** nó được cấp phát ở đâu, biến nào đang trỏ đến?
2. **Vẽ points-to/alias đơn giản:** có biến, tham số, field hay phần tử collection nào khác cùng trỏ tới đối tượng không?
3. **Tìm điểm escape:** return, ghi field/static, truyền tới callee có thể giữ lại, callback capture, thread publication hoặc object graph được trả ra ngoài.
4. **Tách escape khỏi mutation:** có bằng chứng đối tượng được **sửa**, hay chỉ biết nó **có thể được truy cập** ở nơi khác?
5. **Kiểm tra summary/call graph:** công cụ có biết mọi implementation của callback/interface không, có mô hình đúng hiệu ứng heap không?
6. **Xem luồng bình thường và ngoại lệ:** tài nguyên hoặc đối tượng có thể được sử dụng sau `return`, `throw` hoặc nhánh dọn dẹp không?
7. **Đánh giá độ chính xác:** cảnh báo dựa vào must-alias hay chỉ may-alias; strong update có bị thay bằng weak update không?
8. **Đối chiếu môi trường:** phiên bản Java, classpath, thư viện, framework, phiên bản analyzer và cấu hình model giữa IDE/CI có trùng nhau không?
9. **Kiểm chứng và sửa:** dùng test hoặc tracing để kiểm tra đường thực thi, sửa contract/ownership hoặc luồng trạng thái; chỉ suppress finding khi có bằng chứng hợp lý.

Một kết luận "object escapes" **không phải** là báo lỗi tự thân. Nó chỉ nói về khả năng tham chiếu hoặc object graph được truy cập từ ngoài phạm vi, từ đó thay đổi những gì bộ phân tích có thể chứng minh.

## 15. Ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Biến local ra khỏi scope thì object cũng biến mất.” | Object có thể còn được giữ qua return, field, collection hoặc callback. |
| “Trả `cell.value` cũng làm `cell` escape.” | Trả `int` chỉ truyền giá trị nguyên; không tự trả tham chiếu `Cell`. |
| “Truyền object vào hàm là chắc chắn escape.” | Nếu callee chỉ đọc và không giữ tham chiếu, object có thể vẫn không escape. |
| “Method escape đồng nghĩa thread escape.” | Caller ở cùng thread cũng có thể giữ object; cần bằng chứng truy cập liên thread. |
| “Object escape thì field chắc chắn đã đổi.” | Escape chỉ là khả năng truy cập; mutation là sự kiện riêng. |
| “Object không escape thì mọi phép ghi đều strong update.” | Còn phải xem may-alias, tính đơn nhất và độ chính xác abstraction. |
| “Hai biến tham số luôn trỏ hai object khác nhau.” | Caller có thể truyền cùng một instance cho cả hai. |
| “Callback luôn chạy async.” | Phụ thuộc API/executor; có thể chạy đồng bộ hoặc bị từ chối. |
| “Escape analysis đồng nghĩa cấp phát object lên stack.” | Đó không phải bảo đảm ngôn ngữ Java hoặc mọi JVM. |
| “Không có cảnh báo nghĩa là không có đường thoát nguy hiểm.” | Tool có thể thiếu model, classpath, callback hoặc đường ngoại lệ. |

## 16. Bài tập tự kiểm tra kèm đáp án

### Bài 1: reference được trả ra ngoài

~~~java
static Cell build() {
    Cell c = new Cell(3);
    return c;
}
~~~

**Hỏi:** `c` là biến local. Đối tượng có escape khỏi phương thức không?

**Đáp án:** Có. Caller nhận tham chiếu đến chính đối tượng qua `return c` và có thể dùng nó sau khi `build` kết thúc.

### Bài 2: object graph

~~~java
static java.util.List<Cell> makeList() {
    Cell c = new Cell(4);
    var items = new java.util.ArrayList<Cell>();
    items.add(c);
    return items;
}
~~~

**Hỏi:** `c` có escape dù không `return c` trực tiếp không?

**Đáp án:** Có. Caller nhận `items` và có thể truy cập `c` qua phần tử của collection. Đây là escape gián tiếp.

### Bài 3: alias và phép ghi

~~~java
Cell a = new Cell(1);
Cell b = a;
b.value = 5;
int x = a.value;
~~~

**Hỏi:** `x` bằng bao nhiêu?

**Đáp án:** `5`. `a` và `b` must-alias cùng đối tượng; phép ghi qua `b` được thấy khi đọc qua `a`.

### Bài 4: may-alias

~~~java
Cell a = new Cell(1);
Cell b = new Cell(2);
Cell selected = flag ? a : b;
selected.value = 9;
return a.value;
~~~

**Hỏi:** Kết quả có thể là gì?

**Đáp án:** `9` nếu `flag` đúng, `1` nếu `flag` sai. Phân tích không nhạy đường đi có thể phải giữ tập `{1, 9}` cho `a.value`.

### Bài 5: hook không rõ hiệu ứng

~~~java
Cell c = new Cell(2);
action.accept(c);
int after = c.value;
~~~

**Hỏi:** Không biết implementation của `action`, có thể chứng minh `after == 2` không?

**Đáp án:** Không, trừ khi có contract hoặc summary phù hợp. Callback có thể thay đổi `c.value` hoặc có tác dụng phụ khác.

### Bài 6: method escape hay thread escape?

~~~java
static Cell newItem() {
    return new Cell(7);
}
Cell item = newItem();
System.out.println(item.value);
~~~

**Hỏi:** Có bằng chứng `Cell` thoát khỏi thread không?

**Đáp án:** Không. Đối tượng thoát khỏi `newItem` qua return, nhưng đoạn mã không đưa tham chiếu sang thread khác.

### Bài 7: Runnable capture

~~~java
static Runnable task() {
    Cell c = new Cell(7);
    return () -> System.out.println(c.value);
}
~~~

**Hỏi:** `c` có escape không?

**Đáp án:** Có. Runnable trả về giữ hành vi đọc object và có thể được gọi sau khi phương thức tạo nó kết thúc. Chỉ từ ví dụ này chưa biết Runnable chạy ở thread nào.

### Bài 8: phân biệt escape analysis với NPE

**Hỏi:** Một analyzer báo rằng `record` có thể escape vào `Service.retain`. Có thể kết luận ngay rằng `record.name.length()` sẽ ném NPE không?

**Đáp án:** Không. Cần chứng minh `name` có thể bằng `null` trên một đường tới điểm dùng. Escape có thể làm việc suy luận khó hơn, nhưng không phải bằng chứng field đã biến thành `null`.

### Bài 9: quản lý tài nguyên

**Hỏi:** Một phương thức mở `InputStream` và trả stream về cho caller. Đây có chắc chắn là leak không?

**Đáp án:** Không. Việc trả đối tượng có thể là hợp đồng chuyển giao quyền sở hữu; cần xét caller, tài liệu API và đường đóng tài nguyên, kể cả ngoại lệ.

## 17. Ghi nhớ

**Escape analysis** cho biết một đối tượng có thể được truy cập ngoài phạm vi đang xét; **alias/points-to analysis** cho biết những biến và vị trí bộ nhớ nào có thể chỉ cùng đối tượng. Hai phép phân tích phối hợp giúp xác định ảnh hưởng của phép gán, lựa chọn strong/weak update, mô hình hiệu ứng lời gọi và giữ trạng thái heap khi object đi qua return, field, collection, callback hoặc thread.

Escape **khác** mutation, method escape **khác** thread escape, và cả hai **không tự động** quyết định một cảnh báo là đúng hay sai. Muốn suy luận đáng tin cậy cần thêm CFG, luồng dữ liệu, summary thư viện, điều kiện nhánh, ngoại lệ và ngữ nghĩa Java Memory Model khi có chia sẻ giữa các thread.

Khi gặp một finding Java trong IDE, build hoặc CI, hãy hỏi: **“Đối tượng này có thể đi tới đâu, ai có thể giữ hoặc sửa nó, và công cụ có bằng chứng đủ mạnh để khẳng định field còn giá trị nào tại điểm dùng?”** Đó là nền tảng để kiểm tra nullness, taint, tài nguyên và nhận diện false positive trong phân tích tĩnh.
