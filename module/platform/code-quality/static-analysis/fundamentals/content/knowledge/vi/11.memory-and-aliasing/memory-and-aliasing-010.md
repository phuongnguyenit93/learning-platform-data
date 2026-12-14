# Ví dụ cảnh báo sai hoặc bỏ sót do mô hình bộ nhớ thiếu chính xác

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác biệt giữa **biến tham chiếu** và **đối tượng trên heap** trong Java, nhận biết hai tham chiếu có thể cùng trỏ tới một đối tượng (*alias*).
- Phân biệt **may-alias**, **must-alias**, tập đối tượng đích (*points-to set*) và khả năng hai đối tượng khác nhau bị gộp vào cùng một đối tượng trừu tượng.
- Dùng ví dụ Java để chứng minh **false positive** khi mô hình bộ nhớ bao phủ quá rộng và **false negative** khi công cụ bỏ sót quan hệ alias hoặc cập nhật trạng thái bộ nhớ không sound.
- Giải thích tác động của **field sensitivity**, **array/index sensitivity**, **flow sensitivity**, **context sensitivity** và **strong/weak update** đến cảnh báo.
- Nhận diện các trường hợp liên phương thức, trạng thái heap thoát ra ngoài (*escape*), tài nguyên, luồng dữ liệu bảo mật và đồng thời khiến việc suy luận bộ nhớ phức tạp.
- Kiểm tra một cảnh báo trong IDE, build hoặc CI bằng cách dựng **đồ thị đối tượng, đường đi khả thi, trạng thái trước/sau thao tác và ca tái hiện**, thay vì chỉ dựa vào tên rule.

Bài thuộc chương **Bộ nhớ và alias** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mô-đun giới thiệu phân tích tĩnh mã nguồn và bytecode Java: luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, phân biệt false positive với lỗi thật, và tích hợp công cụ vào IDE, build, CI.

**Thông điệp chính:** Một công cụ có thể theo dõi chính xác đường `if` và phép gán cho biến cục bộ nhưng vẫn cảnh báo sai hoặc bỏ sót lỗi nếu nó mô tả **đối tượng được tham chiếu** không đúng. Mô hình bộ nhớ là cầu nối giữa cú pháp `a.field` và trạng thái thực của đối tượng trên heap.

## 1. Cơ sở: tham chiếu khác đối tượng

Xét một lớp đơn giản:

```java
final class Box {
    String text;

    Box(String text) {
        this.text = text;
    }
}
```

Hai biến có thể trỏ tới cùng một đối tượng:

```java
static String sameObject() {
    Box a = new Box("ready");
    Box b = a;
    b.text = "changed";
    return a.text; // "changed"
}
```

Đồ thị tham chiếu sau `Box b = a`:

```text
     biến a ----+
                |
                v
             [Box #1]
                |
                +--- text = "ready"
                ^
                |
     biến b ----+
```

Lệnh `b.text = "changed"` thay đổi **trường trên đối tượng chung**, nên `a.text` cũng đọc giá trị mới. Đây là **alias**: hai tham chiếu chỉ tới cùng một định danh đối tượng.

Ngược lại:

```java
static String differentObjects() {
    Box a = new Box("first");
    Box b = new Box("second");
    a.text = null;
    return b.text; // "second"
}
```

Mỗi lần thực thi `new Box(...)` tạo một đối tượng riêng biệt. Việc sửa `a.text` không thay đổi `b.text` khi `a` và `b` trỏ tới **hai đối tượng khác nhau**.

### Gán lại tham chiếu không giống sửa đối tượng

```java
Box a = new Box("old");
Box b = a;
a = new Box("new");
String value = b.text; // "old"
```

Lệnh `a = new Box("new")` **đổi đối tượng mà biến `a` trỏ tới**, không ghi đè đối tượng cũ. `b` vẫn trỏ đến đối tượng ban đầu. Một bộ phân tích gộp “giá trị của biến” với “trường của đối tượng” có thể suy sai rằng `b.text` đổi theo `a`.

Trong Java, phép `a == b` trên hai tham chiếu đối tượng (khi kiểu cho phép so sánh) kiểm tra **đồng nhất tham chiếu**, không phải nội dung có bằng nhau theo `equals` hay không.

## 2. Ba lớp thông tin: biến, đối tượng trừu tượng và trường

Ở mức khái niệm, bộ phân tích có thể quản lý:

1. **Môi trường biến** `Env`: mỗi biến cục bộ đang có thể trỏ tới đối tượng nào hoặc `null`?
2. **Đồ thị heap trừu tượng** `Heap^\#`: những đối tượng/vị trí bộ nhớ nào được mô hình hóa?
3. **Trạng thái trường**: đối tượng trừu tượng nào có trường `text` bằng `null`, NON_NULL hay UNKNOWN?

Với Java, một cách ký hiệu là:

\[
\mathrm{Pt}(v)\subseteq H^\#\cup\{\mathrm{null}\},
\]

trong đó `Pt(v)` là **tập đích có thể được trỏ tới** (*points-to set*) của tham chiếu `v`, còn `H^\#` là tập định danh đối tượng trừu tượng.

Ví dụ:

```text
Pt(a) = {H1}
Pt(b) = {H1, H2}

Heap[H1, text] = NON_NULL
Heap[H2, text] = MAYBE_NULL
```

Từ đó có thể suy rằng `b.text` **có thể** bằng `null` nếu `b` thực sự trỏ tới một đối tượng trong `H2`. Nhưng kết luận còn phụ thuộc **mô hình trừu tượng có bao phủ đúng đối tượng runtime và quan hệ nhánh** hay không.

| Thuật ngữ | Ý nghĩa |
|---|---|
| **May-alias** | Hai tham chiếu **có thể** trỏ tới cùng một đối tượng trên ít nhất một trạng thái khả thi. |
| **Must-alias** | Hai tham chiếu **chắc chắn** trỏ tới cùng một đối tượng trên mọi trạng thái khả thi đang xét. |
| **No-alias / disjoint** | Hai tham chiếu chắc chắn không cùng trỏ tới một đối tượng trên các trạng thái đang xét. |
| **Points-to over-approximation** | Tập đích trừu tượng có thể chứa những khả năng thừa để không bỏ sót đối tượng thật. |
| **Heap abstraction** | Nhiều đối tượng runtime có thể được đại diện bằng **một** đối tượng trừu tượng. |

**Lưu ý cực kỳ quan trọng:** `Pt(a)\cap Pt(b)\ne\varnothing` theo một mô hình points-to bảo thủ thường chỉ đủ để nói **có khả năng alias**, không chứng minh chắc chắn alias. Ngay cả khi `Pt(a)=Pt(b)=\{H\}`, `H` có thể đại diện **nhiều đối tượng runtime khác nhau**, nên không được tự suy ra `a == b`.

## 3. False positive: hai đối tượng thật khác nhau bị gộp vào một đối tượng trừu tượng

Một phân tích thường dùng **allocation-site abstraction**: các đối tượng tạo ra từ cùng một vị trí `new` có thể được gộp dưới cùng một định danh trừu tượng. Đây là một cách xấp xỉ hữu ích nhưng có thể mất tính phân biệt.

Ví dụ tự chứa:

```java
final class Box {
    String text;
    Box(String text) { this.text = text; }
}

final class FactoryExample {
    static Box make() {
        return new Box("ready"); // Cùng một vị trí new.
    }

    static int safe() {
        Box left = make();
        Box right = make();
        left.text = null;
        return right.text.length(); // 5, không NPE.
    }
}
```

Hai lần gọi `make()` thực thi `new Box("ready")` **hai lần**, tạo **hai đối tượng runtime riêng**. `left.text = null` chỉ sửa đối tượng thứ nhất; `right.text` vẫn là `"ready"`. Vì thế `FactoryExample.safe()` trả `5` trong thực thi tuần tự này.

Nhưng nếu bộ phân tích gán cả hai đối tượng vào một site trừu tượng `H_make`:

```text
     runtime                         abstract heap

 left -> Box #1                       left --+
             text = null                    |
                                            v
 right -> Box #2                      [H_make]
             text = "ready"                 ^
                                            |
                                      right-+
```

Khi ghi `left.text = null`, một bộ phân tích bảo thủ biết `H_make` **có thể chứa đối tượng bị ghi và các đối tượng khác**. Nếu dùng **weak update** đúng cách, trường `H_make.text` có thể thành MAYBE_NULL. Khi đọc `right.text.length()`, nó không loại trừ được null và phát cảnh báo:

```text
Possible NullPointerException: right.text may be null.
```

Đây là **false positive** đối với ví dụ đã cho, vì mọi lần chạy thực đều tạo hai đối tượng riêng và `right.text` không bị tác động.

**Nguồn gốc sai lệch:** hai heap object runtime khác nhau bị **gộp**, dẫn tới **khả năng alias giả**. Cảnh báo bảo thủ có thể **sound** đối với miền phân tích nhưng **kém chính xác** (*imprecise*).

### Cách cải thiện

- Dùng phân tích nhạy theo **ngữ cảnh gọi** hoặc **đối tượng** để phân biệt các lần cấp phát có quan hệ với caller.
- Dùng **object cloning trong mô hình** hoặc allocation-site kết hợp context khi chi phí cho phép.
- Tinh chỉnh khi hai lần `new` được chứng minh tạo đối tượng khác nhau.
- Giữ cảnh báo ở mức “possible” nếu không đủ bằng chứng, thay vì coi đó là NPE chắc chắn.

Không phải mọi công cụ points-to đều có cùng kết quả với ví dụ này. Cảnh báo cụ thể phụ thuộc cách công cụ tạo abstract object và cập nhật heap.

## 4. False negative: bỏ sót alias thật làm mất cập nhật trường

Trường hợp đối nghịch nguy hiểm hơn:

```java
final class Box {
    String text;
    Box(String text) { this.text = text; }
}

final class AliasExample {
    static int actualCrash() {
        Box first = new Box("ready");
        Box second = first;
        first.text = null;
        return second.text.length(); // NullPointerException.
    }
}
```

Đường chạy thực:

```text
first  --+
         v
       [Box #1] --text--> "ready"
         ^
second -+

first.text = null
       [Box #1] --text--> null

second.text.length() -> NullPointerException
```

Phép gán `second = first` tạo **must-alias** trong đoạn thực thi đơn giản này, vì cả hai biến cùng giữ một tham chiếu và chưa bị gán lại. Mọi phép ghi `first.text` phải được phản ánh khi truy vấn `second.text`.

Nếu bộ phân tích giả định sai `first` và `second` là hai đối tượng độc lập, nó có thể giữ:

```text
first.text  = NULL
second.text = NON_NULL    // Sai vì đã bỏ mất alias.
```

Và bỏ qua cảnh báo NPE. Đó là **false negative** do mô hình bộ nhớ **không sound** đối với đường đi đang xét.

### Bài học đối xứng

| Sai lệch trong mô hình | Hệ quả thường gặp |
|---|---|
| Gộp **quá nhiều** đối tượng có thể trỏ tới | Tăng khả năng cảnh báo sai (*false positive*) |
| Bỏ qua một quan hệ alias **có thật** | Có thể bỏ sót dữ liệu, tác dụng phụ và lỗi (*false negative*) |
| Dùng phép ghi quá mạnh với đích chỉ **có thể** trỏ tới | Có thể loại sai trạng thái nguy hiểm (*false negative*) |
| Gộp heap quá rộng nhưng giữ mọi khả năng | Giảm precision, không nhất thiết mất soundness |

**Không được kết luận:** “cảnh báo sai luôn chứng minh công cụ có bug” hay “không có cảnh báo chứng minh chương trình an toàn”. Phải xét **đúng quy tắc, phạm vi và giả định mô hình**.

## 5. Field sensitivity: gộp hai trường khác tên dẫn đến cảnh báo sai

Xét một đối tượng có hai trường độc lập:

```java
final class Record {
    String primary;
    String backup;

    Record() {
        primary = null;
        backup = "safe";
    }
}

final class FieldExample {
    static int safeBackup() {
        Record record = new Record();
        return record.backup.length(); // 4.
    }
}
```

Mô hình **field-sensitive** theo dõi từng trường:

```text
Heap[record, primary] = NULL
Heap[record, backup]  = NON_NULL
```

Nó có thể chứng minh `record.backup.length()` an toàn về nullness trong ví dụ.

Ngược lại, một mô hình **field-insensitive** có thể gộp trạng thái của nhiều trường tham chiếu thành một ô chung:

```text
Heap[record, all-reference-fields] = MAYBE_NULL
```

Ô trừu tượng chung phải chứa cả khả năng null của `primary` lẫn non-null của `backup`, nên công cụ có thể phát cảnh báo NPE ở `backup.length()`. Đây là **false positive** nếu kết quả chỉ do việc gộp trường; `backup` thực tế luôn `"safe"` trong ca này.

### False negative khi ghi đè ô chung một cách không sound

```java
static int trulyUnsafe() {
    Record record = new Record();
    record.backup = "still safe";
    return record.primary.length(); // NullPointerException.
}
```

Nếu mô hình field-insensitive coi lần ghi `backup` là một **strong update** ghi NON_NULL cho toàn bộ ô trường chung, nó có thể suy sai rằng `primary` cũng NON_NULL và **bỏ sót NPE**. Một phép cập nhật mạnh như vậy không sound vì ghi vào `backup` không làm thay đổi `primary`.

Tuy nhiên **field-insensitive không tự động đồng nghĩa unsound**: một thiết kế bảo thủ dùng phép hợp khả năng và weak update có thể vẫn sound, đổi lại cảnh báo nhiều hơn.

## 6. Array/index sensitivity: phần tử khác nhau không phải cùng một vị trí

Các phần tử mảng là những vị trí bộ nhớ riêng biệt, nhưng một công cụ đơn giản có thể gộp mọi phần tử của một mảng vào một **summary cell**.

```java
static int safeArray() {
    String[] words = new String[2];
    words[0] = null;
    words[1] = "ok";
    return words[1].length(); // 2.
}
```

Mô hình phân biệt chỉ số:

```text
Array[words, 0] = NULL
Array[words, 1] = NON_NULL
```

Mô hình không phân biệt chỉ số:

```text
Array[words, *] = MAYBE_NULL
```

Ở mô hình thứ hai, lời đọc `words[1]` có thể bị xem là null dù trên thực tế mã gán hằng `"ok"` ngay trước đó. Một cảnh báo NPE tại `words[1].length()` do mất thông tin chỉ số là **false positive**.

### Trường hợp có lỗi thật

```java
static int unsafeArray() {
    String[] words = new String[2];
    words[0] = null;
    words[1] = "ok";
    return words[0].length(); // NullPointerException.
}
```

Nếu công cụ dùng một lần ghi NON_NULL ở `words[1]` để **xóa** khả năng null ở ô summary của cả mảng, nó có thể không báo lỗi tại `words[0]` — một **false negative**.

**Thực tế hơn:** với chỉ số không phải hằng, ví dụ `words[index]`, công cụ phải kết hợp thông tin phạm vi giá trị của `index` và các phần tử tương ứng. Ngoài nullness còn có `ArrayIndexOutOfBoundsException` nếu `index < 0` hoặc `index >= words.length`. Cần phân biệt **mô hình phần tử** và **phân tích giới hạn chỉ số**: đây là hai nguồn cảnh báo khác nhau.

## 7. Strong update và weak update: bao giờ được loại bỏ giá trị cũ?

Một **strong update** cho phép thay hoàn toàn trạng thái trừu tượng của vị trí bị ghi:

\[
H^\#[\ell] \leftarrow v^\#.
\]

Nó chỉ an toàn khi công cụ biết thao tác đang cập nhật **đúng một vị trí bộ nhớ cụ thể cần mô tả** trên các trạng thái liên quan, không phải một summary cell đại diện nhiều vị trí mà chỉ một số vị trí bị sửa.

Một **weak update** bảo toàn cả giá trị cũ và giá trị có thể được ghi:

\[
H^\#[\ell] \leftarrow H^\#[\ell]\sqcup v^\#.
\]

Với miền nullness:

```text
NULL join NON_NULL = MAYBE_NULL
```

### Ví dụ đích ghi chưa chắc là cùng đối tượng

```java
final class Box {
    String text;
    Box(String value) { text = value; }
}

static int mayAlias(boolean same) {
    Box a = new Box(null);
    Box b = same ? a : new Box("ready");
    b.text = "fixed";
    return a.text.length();
}
```

Xét hai đường đi:

| `same` | `b` trỏ đến | `b.text="fixed"` có sửa `a`? | Kết quả |
|---|---|---|---|
| `true` | Cùng đối tượng với `a` | Có | `a.text.length()` trả 5 |
| `false` | Đối tượng mới khác `a` | Không | Ném `NullPointerException` |

Nếu công cụ chỉ biết `b` **có thể alias `a`**, mà lại **strong update `a.text` thành NON_NULL** sau lệnh `b.text="fixed"`, nó loại mất nhánh `same==false` và có thể tạo **false negative**. Phân tích đúng có thể:

- giữ riêng hai nhánh (**path-sensitive**), hoặc
- dùng weak update thích hợp để giữ `a.text=MAYBE_NULL` tại điểm hợp nhánh.

### Điều kiện an toàn của strong update

Một tập points-to có đúng **một đối tượng trừu tượng** chưa đủ để cho phép strong update nếu đối tượng đó là **summary node** đại diện nhiều đối tượng runtime. Công cụ cần thêm bằng chứng như **định danh duy nhất**, mô hình allocation chính xác và quan hệ alias đúng trong phạm vi đang xét.

Đây là một trong những điểm quan trọng nhất khi đánh giá soundness của mô hình bộ nhớ: **ghi đè quá mạnh nguy hiểm hơn cảnh báo bảo thủ**, vì nó có thể xóa mất khả năng xảy ra lỗi thật.

## 8. Flow sensitivity và path sensitivity: cùng heap nhưng khác thời điểm

**Flow-sensitive analysis** phân biệt trạng thái **trước và sau các câu lệnh**. **Flow-insensitive analysis** thường gộp thông tin của các câu lệnh trên toàn phạm vi và không duy trì thứ tự trạng thái chi tiết.

```java
static int initializedLater() {
    Box box = new Box(null);
    box.text = "ready";
    return box.text.length(); // 5.
}
```

Một phân tích flow-sensitive có thể mô tả:

```text
Sau new Box(null):       box.text = NULL
Sau box.text="ready":    box.text = NON_NULL
Trước box.text.length(): box.text = NON_NULL
```

Một phân tích flow-insensitive bảo thủ có thể giữ cả NULL lẫn NON_NULL trong summary cho `box.text` và cảnh báo tại `length()`, dù chương trình rõ ràng gán giá trị an toàn trước khi đọc.

**Path sensitivity** lại phân biệt **nhánh nào được đi qua**. Ví dụ:

```java
static int guarded(boolean enabled) {
    Box box = new Box(null);
    if (enabled) {
        box.text = "ready";
    }
    if (enabled) {
        return box.text.length();
    }
    return 0;
}
```

Đường `enabled==true` gán `"ready"` rồi mới đọc; đường `enabled==false` không đọc. Mã an toàn về NPE của `box.text`. Nếu công cụ hợp các trạng thái sau `if` đầu rồi không giữ **tương quan của hai lần kiểm tra cùng biến `enabled`**, nó có thể cho phép một đường giả: “không gán nhưng vẫn vào `if` thứ hai”, và phát **false positive**.

Một CFG không tự loại đường không khả thi; phân tích có thể cần lưu điều kiện đường đi hoặc thông tin trừu tượng đủ mạnh để duy trì tương quan.

## 9. Context sensitivity và cùng vị trí cấp phát ở nhiều lời gọi

Hãy quay lại factory:

```java
static Box makeBox() {
    return new Box("ready");
}

static int independent() {
    Box first = makeBox();
    Box second = makeBox();
    first.text = null;
    return second.text.length();
}
```

Một mô hình chỉ theo dõi allocation site `new Box("ready")` trong `makeBox()` có thể không phân biệt hai lần gọi. **Context-sensitive** hoặc **object-sensitive analysis** đôi khi giúp giữ riêng những heap object gắn với ngữ cảnh gọi.

Tuy nhiên, **context sensitivity không mặc nhiên phân biệt mọi lần thực thi cùng một call site**. Nếu cùng một lời gọi `makeBox()` diễn ra qua nhiều lượt vòng lặp, một ngữ cảnh tĩnh vẫn có thể đại diện nhiều đối tượng runtime. Khi đánh giá công cụ, cần hỏi **dạng ngữ cảnh**, **độ sâu ngữ cảnh** và **phương pháp tóm tắt heap**, không chỉ nhìn một nhãn “context-sensitive”.

### False negative do summary liên phương thức bỏ qua cập nhật heap

```java
static void clear(Box target) {
    target.text = null;
}

static int missedEffect() {
    Box value = new Box("ready");
    clear(value);
    return value.text.length(); // NullPointerException.
}
```

Nếu summary của `clear` chỉ nói “trả về `void`” nhưng **không ghi nhận rằng nó có thể sửa `target.text`**, caller có thể giữ giá trị NON_NULL trước lời gọi và bỏ sót lỗi.

Một summary liên phương thức đủ dùng cho ví dụ cần ghi:

```text
clear(target):
    may-write field target.text
    postcondition: target.text == null
    normal return: void
```

Khi không có thân callee hoặc summary đáng tin, một bộ phân tích bảo thủ không nên giả định một lời gọi ngoài phạm vi **không có tác dụng phụ** trên các đối tượng mà callee có thể truy cập.

## 10. Escape analysis, constructor và đối tượng chia sẻ ra bên ngoài

Một đối tượng **escape** khi tham chiếu của nó có thể đi ra khỏi phạm vi đang phân tích, ví dụ:

- trả về từ phương thức;
- lưu vào trường của đối tượng khác hoặc biến `static`;
- truyền tới lời gọi có thể giữ lại tham chiếu;
- gửi tới callback, thread hoặc thành phần khác.

Ví dụ:

```java
final class Holder {
    final Box box;

    Holder() {
        box = new Box("initialized");
    }

    int size() {
        return box.text.length();
    }
}
```

Nếu công cụ **không theo dõi constructor** hoặc coi trường `box` ở mọi instance có thể chưa được khởi tạo, nó có thể báo NPE tại `box.text.length()`. Với một `Holder` đã được xây dựng thành công theo đúng mã này, `box` và `box.text` ban đầu non-null.

Tuy nhiên, trước khi đóng cảnh báo là false positive, cần kiểm tra xem có cơ chế ngoài mô hình như reflection, unsafe allocation, serialization đặc biệt hoặc cập nhật trường/đối tượng con có thể phá bất biến không. Ở ví dụ, `box` là `final` nhưng **`box.text` không final** và có thể đổi về `null` nếu một tham chiếu tới `box` bị lộ qua mã khác. Công cụ cần phân biệt **tính bất biến của tham chiếu** với **tính bất biến của đối tượng được tham chiếu**.

### Một ví dụ escape làm hỏng giả định “chỉ caller này biết đối tượng”

```java
final class Registry {
    static Box shared;

    static void publish(Box value) {
        shared = value;
    }
}

static int afterPublish() {
    Box local = new Box("ready");
    Registry.publish(local);
    return local.text.length();
}
```

Lời gọi `publish` khiến đối tượng có thể được truy cập qua `Registry.shared`. Trong lần chạy đơn luồng, không có mã khác chen vào, ví dụ vẫn trả `5`. Nhưng nếu chương trình có các đường gọi/luồng khác có thể thay đổi `Registry.shared.text` trước lần đọc, việc **mặc định không có alias ngoài `local`** sẽ không còn hợp lý.

**Escape không tự động chứng minh có lỗi hay cuộc đua dữ liệu.** Nó cho biết những giả định về **quyền sở hữu độc quyền, sự cô lập và phạm vi cập nhật** cần được xem xét kỹ hơn.

## 11. Đồng thời và Java Memory Model: kiểm tra rồi dùng có thể chưa đủ

Phân tích heap trong chương trình nhiều luồng cần xét thêm **lịch thực thi**, **tính nhìn thấy của ghi/đọc** và **quan hệ happens-before** theo Java Memory Model.

Ví dụ:

```java
final class SharedLabel {
    volatile String value = "ready";

    int lengthIfPresent() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }

    void clear() {
        value = null;
    }
}
```

Hai lần đọc `value` trong `lengthIfPresent()` là **hai thao tác riêng**. Một luồng có thể đọc NON_NULL trong `if`, sau đó luồng khác gọi `clear()`, rồi lần đọc tiếp theo nhận `null` và `length()` gây `NullPointerException`. `volatile` giúp thiết lập ngữ nghĩa nhìn thấy và thứ tự bộ nhớ theo JMM, **không biến cặp kiểm tra–sử dụng thành một thao tác nguyên tử**.

Một thay đổi cho riêng vấn đề này:

```java
int lengthIfPresent() {
    String snapshot = value;
    return snapshot == null ? 0 : snapshot.length();
}
```

Biến `snapshot` giữ **một tham chiếu cục bộ duy nhất**. Vì đối tượng `String` là bất biến, luồng khác gán lại `value` không làm `snapshot` trở thành `null`. Cách sửa tránh NPE do kiểm tra và đọc lại trường trong tình huống này.

Không nên tổng quát hóa “chụp tham chiếu một lần là đủ an toàn cho mọi đối tượng”: với đối tượng **có thể thay đổi nội dung**, luồng khác vẫn có thể sửa trạng thái bên trong, nên có thể cần đồng bộ hoặc thiết kế bất biến.

### False positive và false negative do bỏ qua concurrency

- Nếu ứng dụng thực tế **chỉ có một luồng** truy cập và không có callback bất ngờ, công cụ mô hình mọi thời điểm đều có thao tác ghi song song có thể cảnh báo dư.
- Nếu ứng dụng **nhiều luồng** nhưng công cụ giả định duy nhất một luồng và không mô hình hóa cập nhật từ luồng khác, nó có thể bỏ sót lỗi thật.

Trước khi kết luận, cần xem phạm vi và quy tắc công cụ có **hỗ trợ concurrency** hay chỉ phân tích heap trong một luồng.

## 12. Resource tracking: alias có thể làm cảnh báo rò rỉ tài nguyên sai

Một số analyzer theo dõi trạng thái **OPEN/CLOSED** của đối tượng tài nguyên qua các alias.

```java
final class TrackedResource implements AutoCloseable {
    boolean closed;

    @Override
    public void close() {
        closed = true;
    }
}

static boolean closedThroughAlias() {
    TrackedResource original = new TrackedResource();
    TrackedResource anotherName = original;
    anotherName.close();
    return original.closed; // true.
}
```

Sau `anotherName = original`, hai tên trỏ cùng đối tượng. Gọi `anotherName.close()` cập nhật trạng thái đối tượng để `original.closed` là `true`. Nếu công cụ theo dõi tài nguyên **theo tên biến riêng lẻ** mà bỏ alias, nó có thể đánh dấu `original` chưa được đóng và sinh **false positive** về rò rỉ.

> `TrackedResource` chỉ là đối tượng minh họa trạng thái, không đại diện một tài nguyên hệ điều hành thực. Đánh giá rò rỉ của file, socket hoặc connection còn cần mô hình **quyền sở hữu và nghĩa vụ đóng**.

### Bỏ sót tài nguyên chưa đóng khi gộp nhầm hai đối tượng

```java
static boolean oneRemainsOpen() {
    TrackedResource first = new TrackedResource();
    TrackedResource second = new TrackedResource();
    second.close();
    return first.closed; // false.
}
```

Nếu bộ phân tích gộp hai allocation thành cùng một đối tượng trừu tượng, rồi **strong update CLOSED cho cả hai** khi gọi `second.close()`, nó có thể kết luận sai rằng `first` cũng đã đóng. Đó là một hình thức **false negative** về trạng thái tài nguyên nếu coi việc đóng đối tượng thứ hai là đáp ứng nghĩa vụ đóng đối tượng thứ nhất.

Trong mã thật, hãy dùng `try-with-resources` khi thích hợp để biểu diễn sở hữu và đóng tài nguyên rõ ràng:

```java
try (java.io.InputStream input =
         new java.io.ByteArrayInputStream(new byte[] {1, 2, 3})) {
    int firstByte = input.read();
    System.out.println(firstByte);
}
```

Phân tích tài nguyên cần xét cả đường bình thường lẫn ngoại lệ và hiểu semantics của `close()`; không thể chỉ đếm số lần từ khóa `close` xuất hiện.

## 13. Taint và bảo mật: dữ liệu đi qua alias đến sink

Từ góc độ bảo mật, mất quan hệ alias có thể làm công cụ **mất dấu dữ liệu không tin cậy**.

```java
final class QueryData {
    String id;
}

static void unsafeLookup(
        String untrustedId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    QueryData first = new QueryData();
    QueryData alias = first;

    alias.id = untrustedId; // Dữ liệu không tin cậy ghi qua alias.
    String sql = "SELECT name FROM users WHERE id = '" + first.id + "'";

    try (java.sql.Statement statement = connection.createStatement();
         java.sql.ResultSet results = statement.executeQuery(sql)) {
        while (results.next()) {
            System.out.println(results.getString(1));
        }
    }
}
```

Giả sử `untrustedId` nhận giá trị từ HTTP request hoặc một nguồn ngoài không tin cậy. Vì `alias == first`, phép ghi `alias.id = untrustedId` làm `first.id` cũng chứa dữ liệu chưa tin cậy. Phép nối chuỗi SQL tạo nguy cơ **SQL injection** khi truy vấn được thực thi.

**False negative có thể xảy ra** nếu công cụ chỉ truyền nhãn *tainted* qua biến `alias.id`, nhưng không nhận ra `first.id` là **cùng một vị trí heap**. Nó có thể đánh dấu `sql` an toàn dù dữ liệu đã đi từ source đến sink.

Ngược lại, nếu công cụ coi hai đối tượng hoàn toàn khác nhau **có thể alias** khi thực tế không, nó có thể truyền nhãn tainted sang đối tượng không liên quan và tạo **false positive**.

### Cách sửa đúng với JDBC

```java
static void safeLookup(
        String untrustedId,
        java.sql.Connection connection
) throws java.sql.SQLException {
    String sql = "SELECT name FROM users WHERE id = ?";

    try (java.sql.PreparedStatement statement =
             connection.prepareStatement(sql)) {
        statement.setString(1, untrustedId);
        try (java.sql.ResultSet results = statement.executeQuery()) {
            while (results.next()) {
                System.out.println(results.getString(1));
            }
        }
    }
}
```

`PreparedStatement` với tham số ràng buộc thích hợp tách **giá trị dữ liệu** khỏi **cú pháp SQL** ở ví dụ này. Tuy nhiên, để phân tích tĩnh hiểu phép sửa là an toàn, công cụ phải có **mô hình thư viện JDBC/sink** phù hợp. Đừng giả định mọi phép nối hoặc mọi lời gọi thư viện đều là sanitizer.

## 14. Collection, map và hợp đồng thư viện: có dữ liệu không đồng nghĩa non-null

Không phải mọi cảnh báo quanh cấu trúc bộ nhớ là lỗi của phân tích alias. Một số trường hợp cảnh báo là **đúng** vì hợp đồng API cho phép trạng thái bất ngờ.

```java
static int mapValueLength(java.util.Map<String, String> values) {
    if (values.containsKey("name")) {
        return values.get("name").length();
    }
    return 0;
}
```

`containsKey("name") == true` không chứng minh `get("name") != null` với những implementation `Map` cho phép giá trị null, ví dụ `HashMap`:

```java
java.util.Map<String, String> values = new java.util.HashMap<>();
values.put("name", null);
mapValueLength(values); // NullPointerException.
```

Vì vậy, một cảnh báo NPE ở `values.get("name").length()` **không phải false positive chỉ vì đã kiểm tra `containsKey`**. Cần biết loại map, hợp đồng giá trị và có sửa đổi đồng thời hay không.

Mặt khác, với một danh sách không bị sửa giữa hai thao tác, `!list.isEmpty()` có thể là điều kiện hữu ích trước `list.get(0)`. Nếu một callee có thể xóa phần tử hoặc luồng khác sửa cấu trúc giữa kiểm tra và đọc, lập luận ấy không còn đủ. Công cụ cần mô hình **side effect**, alias của collection và giả định đồng thời.

## 15. Source vs bytecode: cách biểu diễn bộ nhớ có thể khác nhau

Phân tích tĩnh Java có thể bắt đầu từ **AST của mã nguồn** hoặc từ **bytecode JVM**. Hai mức biểu diễn đều cần suy luận heap:

| Mức phân tích | Thông tin thường quan sát | Rủi ro mô hình |
|---|---|---|
| **Mã nguồn Java** | Tên biến, biểu thức trường, class/interface, generic, nhánh, annotation | Thiếu source của thư viện, generated code hoặc đích gọi động |
| **Bytecode JVM** | `getfield`, `putfield`, `getstatic`, `putstatic`, lệnh mảng, `invoke*`, local slots | Một biến nguồn không luôn tương ứng một slot ổn định; kiểu và cấu trúc đã qua compiler |
| **IR/SSA** | Định nghĩa/giá trị trung gian, CFG, phép gộp và thao tác heap trừu tượng | Dễ nhầm cập nhật biến SSA với cập nhật đối tượng heap nếu không có mô hình memory |

Trong SSA, biến cục bộ được định nghĩa một lần theo quy ước IR, nhưng **trường của đối tượng vẫn là trạng thái bộ nhớ có thể thay đổi**. Chỉ chuyển locals sang SSA không tự giải quyết alias giữa `a.text` và `b.text`.

Một công cụ phân tích bytecode có thể giải được lời gọi hoặc truy cập trường khác với công cụ source-level, tùy classpath và mô hình, nhưng **cùng phải đối mặt với alias, allocation-site merging và side effect**.

### Liên phương thức và thư viện ngoài

Ví dụ:

```java
static int afterUnknownCall(Box value, java.util.function.Consumer<Box> action) {
    action.accept(value);
    return value.text.length();
}
```

Với `action` chưa biết, lời gọi `accept(value)` có thể thay đổi `value.text`. Nếu công cụ giả định lời gọi không có hiệu ứng, nó có thể **bỏ sót lỗi**. Nếu nó bảo thủ coi `value.text` có thể là bất cứ giá trị nào, nó có thể cảnh báo NPE **dù caller cụ thể sử dụng consumer không sửa đối tượng**.

Một phân tích **nhạy ngữ cảnh** hoặc summary đủ chính xác của consumer có thể giảm sai lệch; reflection, native code, dynamic proxy và framework callback khiến ranh giới bộ nhớ khó quan sát hơn.

## 16. Bài toán tổng hợp: xác định hai cảnh báo và hai kiểu sai lệch

Xét ví dụ sau (lớp `Box` như phần 1):

```java
static int analyze(boolean copy) {
    Box first = new Box("ok");
    Box second = copy ? first : new Box("new");

    first.text = null;

    if (copy) {
        return second.text.length();
    }
    return second.text.length();
}
```

Hai nhánh `return` trông giống nhau, nhưng **alias khác nhau**:

| `copy` | `second` | `first.text=null` tác động tới `second`? | Kết quả |
|---|---|---|---|
| `true` | Cùng đối tượng với `first` | Có | `NullPointerException` |
| `false` | Đối tượng `new Box("new")` riêng | Không | Trả 3 |

Giờ xét hai kết luận công cụ:

**Kết luận A:** “`second.text.length()` chắc chắn gây NPE trên mọi đường đi”. Sai với `copy=false` vì đối tượng thứ hai có `"new"`. Đây là kết luận quá mạnh; nếu được phát dưới dạng cảnh báo “**possible** NPE tại câu lệnh” thì cần hiểu rằng **có một đường thật gây lỗi**, không phải false positive.

**Kết luận B:** “`second.text.length()` luôn an toàn vì `second` được khởi tạo bằng chuỗi non-null”. Sai với `copy=true` vì `second` alias `first` rồi nhận tác động của lần ghi null. Nếu công cụ bỏ qua cảnh báo hoàn toàn do giả định đó, có thể là **false negative**.

Điểm quan trọng khi đánh giá alert: **cảnh báo ở cùng một dòng chưa chắc là false positive chỉ vì có một ca đầu vào chạy an toàn**. Muốn bác bỏ một cảnh báo “có thể xảy ra”, cần chứng minh **không có đường thực nào** khiến lỗi xuất hiện theo phạm vi đã nêu.

## 17. Quy trình điều tra cảnh báo do alias/heap trong IDE và CI

Khi gặp cảnh báo tại `target.field.method()`, hãy làm theo:

1. **Xác định đối tượng đích:** `target` có thể tham chiếu tới những đối tượng runtime nào? Có thể `null` không?
2. **Vẽ đồ thị tham chiếu nhỏ:** những biến, trường, phần tử mảng, collection và tham số nào có thể giữ cùng tham chiếu?
3. **Xem mọi phép ghi liên quan:** `obj.field=...`, lệnh gọi sửa đối tượng, thao tác mảng hoặc collection, callback, concurrent write.
4. **Phân biệt gán tham chiếu và ghi đối tượng:** `a=b`, `a=new ...` và `a.field=...` có hiệu ứng khác nhau.
5. **Xác định độ nhạy mô hình:** field-sensitive, array-sensitive, flow-sensitive, path-sensitive, context-sensitive và cách abstraction allocation site.
6. **Kiểm tra strong/weak update:** công cụ có xóa giá trị cũ ở vị trí thật sự duy nhất, hay xóa nhầm giá trị của nhiều đối tượng?
7. **Kiểm tra ranh giới:** callee, constructor, framework, JNI, reflection và dữ liệu từ ngoài phạm vi được mô hình như thế nào?
8. **Phân tích concurrency:** có luồng khác sửa đối tượng, trạng thái `volatile`, khóa và quan hệ happens-before không?
9. **Tái hiện và phân loại:** viết ca Java/JUnit cho đường nghi vấn, so sánh thực thi với tuyên bố cụ thể của rule.
10. **Sửa theo hợp đồng:** thêm kiểm tra null, đảm bảo sở hữu tài nguyên, dùng truy vấn tham số hóa hoặc làm rõ quyền sở hữu/độ bất biến. Không sửa chỉ để làm mất cảnh báo.

### Mẫu báo cáo chẩn đoán

```text
Rule / vị trí:       POSSIBLE_NULL_DEREFERENCE / Target.method
Scope:               phương thức, module, các callee đã phân tích
Đối tượng cụ thể:    A và B cùng đối tượng hay khác đối tượng?
Alias:               may-alias / must-alias / no-alias
Heap cell:           site/context + trường/chỉ số
Phép ghi:            thao tác nào có thể sửa ô bộ nhớ đó?
Phép đọc:            dòng gây cảnh báo đọc ô bộ nhớ nào?
Mô hình:             field/index/flow/context sensitivity; strong/weak
Đường đi:            điều kiện nhánh và lời gọi đã xảy ra
Phản ví dụ:          dữ liệu, trạng thái heap, môi trường JVM
Quan sát:            exception/giá trị khi chạy thật
Kết luận:            lỗi thật / false positive / chưa đủ chứng cứ
Hành động:           sửa mã, cải thiện mô hình hoặc ghi suppress có lý do
```

Trong **IDE**, công cụ thường đưa ra cảnh báo nhanh với mô hình giới hạn. Trong **build/CI**, có thể phân tích thêm bytecode, cập nhật method summaries và theo dõi caller/heap sâu hơn. Nên lưu **rule, phiên bản công cụ, classpath, cấu hình và ca tái hiện** khi một cảnh báo thay đổi giữa hai môi trường; khác kết quả có thể do phạm vi và precision, không nhất thiết do mã ứng dụng thay đổi.

## 18. Bài tập tự kiểm tra

Các đoạn code dưới đây độc lập về ý tưởng. Với `Box`, dùng khai báo từ phần 1; giả sử chạy tuần tự nếu đề bài không nói tới luồng khác. Hãy phân biệt **có lỗi runtime thật** với **cảnh báo do mô hình quá bảo thủ**.

### Bài A — Alias chắc chắn

```java
static int a() {
    Box first = new Box("ok");
    Box second = first;
    first.text = null;
    return second.text.length();
}
```

Hỏi: có NPE không? Công cụ bỏ qua `second=first` có thể gặp loại sai lệch nào?

### Bài B — Độc lập hai đối tượng

```java
static int b() {
    Box first = new Box("one");
    Box second = new Box("two");
    first.text = null;
    return second.text.length();
}
```

Hỏi: kết quả thực là gì? Nếu công cụ gộp hai đối tượng và báo NPE “có thể xảy ra”, đó là gì?

### Bài C — Mất độ chính xác của field

```java
static int c() {
    Record r = new Record();
    return r.backup.length();
}
```

Biết `primary=null` và `backup="safe"`. Mô hình field-insensitive có thể sai thế nào?

### Bài D — Mảng

```java
static int d() {
    String[] data = new String[2];
    data[0] = null;
    data[1] = "yes";
    return data[1].length();
}
```

Hỏi: kết quả thực và lý do một mô hình gộp mọi chỉ số có thể cảnh báo sai?

### Bài E — May-alias cần weak update

```java
static int e(boolean same) {
    Box a = new Box(null);
    Box b = same ? a : new Box("ok");
    b.text = "fixed";
    return a.text.length();
}
```

Hỏi: đầu vào nào gây lỗi? Vì sao strong update `a.text=NON_NULL` vô điều kiện là không sound?

### Bài F — Hai lần gọi cùng factory

```java
static Box make() {
    return new Box("ready");
}

static int f() {
    Box x = make();
    Box y = make();
    x.text = null;
    return y.text.length();
}
```

Hỏi: một allocation site có đại diện cho **một đối tượng runtime duy nhất** trong ví dụ không?

### Bài G — Check rồi use ở hai luồng

Một `volatile String label` được kiểm tra `if (label != null)` rồi gọi `label.length()`. Luồng khác có thể đặt `label=null` giữa hai lần đọc. `volatile` có làm thao tác kiểm tra và sử dụng trở thành nguyên tử không? Nêu cách sửa cho trường hợp `String`.

### Bài H — Resource qua alias

```java
static boolean h() {
    TrackedResource a = new TrackedResource();
    TrackedResource b = a;
    b.close();
    return a.closed;
}
```

Hỏi: kết quả và loại cảnh báo sai nếu công cụ theo dõi đóng tài nguyên chỉ theo tên biến?

### Bài I — Cảnh báo SQL xuyên trường

`QueryData a = new QueryData(); QueryData b = a; b.id = rawInput;`. Sau đó `a.id` được nối vào SQL rồi `executeQuery`. Nếu `rawInput` là dữ liệu không tin cậy, vì sao bỏ qua alias có thể gây false negative?

### Bài J — Đọc đúng ý nghĩa cảnh báo

Một phương thức có đầu vào `flag`; với `flag=true` gây NPE, còn `flag=false` chạy an toàn. Công cụ báo **“possible NPE”** ở dòng chung. Chạy thử riêng `flag=false` thấy không lỗi. Đã đủ kết luận cảnh báo là false positive chưa?

### Đáp án và giải thích

| Bài | Đáp án |
|---|---|
| **A** | **Có NPE**: `first` và `second` cùng trỏ một `Box`. Bỏ mất alias có thể tạo **false negative**. |
| **B** | Trả **3** vì `"two".length()==3`. Coi hai đối tượng riêng như một và báo possible NPE là **false positive** trong ví dụ. |
| **C** | `backup` thực tế non-null nên trả **4**; nếu gộp với `primary=null`, mô hình có thể cảnh báo dư NPE ở `backup.length()`. |
| **D** | Trả **3**; gộp phần tử 0 và 1 tạo trạng thái MAYBE_NULL tại phần tử 1, dẫn tới cảnh báo sai. |
| **E** | `same=false` gây NPE vì `a.text` vẫn null; `same=true` trả 5. Strong update vô điều kiện xóa sai nhánh `same=false`. |
| **F** | **Không**. Hai lần thực thi `new` ở cùng một dòng cấp phát **hai đối tượng runtime riêng**; abstract site đơn lẻ có thể đại diện cả hai. |
| **G** | **Không**. `volatile` không gom hai lần đọc thành một thao tác. Dùng `String snapshot=label;` rồi kiểm tra và đọc `snapshot` giúp tránh NPE do trường bị gán lại giữa hai lần đọc. |
| **H** | Trả **true**. Nếu analyzer không nhận ra `b` và `a` alias, nó có thể báo sai rằng `a` chưa được đóng. |
| **I** | Ghi qua `b.id` thực tế thay đổi `a.id`; mất alias có thể làm mất nhãn taint trước sink SQL, khiến bộ phân tích bỏ sót nguy cơ SQL injection. |
| **J** | **Chưa**. “Possible” chỉ cần **một đường đi có lỗi**. Nếu `flag=true` thật sự gây NPE, cảnh báo vẫn đúng dù một đường khác an toàn. |

## 19. Tổng kết: cách suy luận đúng trước khi gọi một cảnh báo là sai

Khi gặp vấn đề bộ nhớ, hãy tự đặt các câu hỏi:

- **Biến nào chứa tham chiếu, đối tượng runtime nào được tạo, trường nào bị sửa?**
- **Hai tên có must-alias, may-alias hay được chứng minh không alias?**
- **Một định danh đối tượng trừu tượng có đang đại diện nhiều đối tượng runtime không?**
- **Công cụ có phân biệt trường và chỉ số mảng không?**
- **Nó có nhớ đúng thứ tự ghi/đọc và điều kiện đường đi không?**
- **Cập nhật mạnh có thực sự hợp lệ, hay cần cập nhật yếu?**
- **Một callee, constructor, callback hoặc luồng khác có thể thay đổi heap không?**
- **Cảnh báo đang nói “có thể lỗi” hay “chắc chắn lỗi”? Đã có đường tái hiện không?**
- **Kết luận đúng trong phạm vi một phương thức có còn đúng khi xét module, thư viện và cả chương trình không?**

**Ghi nhớ:** **false positive** thường xuất hiện khi mô hình bộ nhớ **bao phủ dư** — chẳng hạn gộp hai đối tượng/trường/phần tử khác nhau hoặc mất tương quan giữa các nhánh. **False negative** có thể xuất hiện khi mô hình **bỏ sót alias, tác dụng phụ hoặc đường ghi thật**, hoặc strong update xóa mất trạng thái nguy hiểm. Việc đọc cảnh báo Java có chất lượng đòi so sánh **đường đi trên CFG, quan hệ tham chiếu trên heap và ngữ nghĩa cập nhật bộ nhớ**, rồi xác nhận bằng một ca chạy thực tế phù hợp với phạm vi phân tích.
