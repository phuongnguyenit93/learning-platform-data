# Thứ tự đánh giá, tác dụng phụ và ngoại lệ

Một chương trình Java có thể viết tất cả thao tác trong **một biểu thức** nhưng các thao tác đó không nhất thiết xảy ra cùng lúc. Ngôn ngữ quy định **biểu thức con nào được đánh giá trước**, **khi nào trạng thái thay đổi**, **điều kiện nào làm bỏ qua phần còn lại** và **đường đi nào được thực hiện nếu có ngoại lệ**. Ba yếu tố này là một phần của *ngữ nghĩa chương trình* mà công cụ phân tích tĩnh phải bảo toàn.

Trong chương **Kiểu và ngữ nghĩa** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài học tập trung vào quy tắc của Java và mối liên hệ với phân tích mã nguồn/bytecode, CFG, luồng dữ liệu và diễn giải trừu tượng. Hiểu đúng thứ tự đánh giá giúp ta phát hiện dereference của null, tác dụng phụ không mong muốn, tài nguyên bị bỏ quên và luồng dữ liệu nguy hiểm; đồng thời biết khi nào một cảnh báo là false positive.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Dự đoán thứ tự đánh giá toán hạng và đối số trong Java, kể cả khi có `++`, gán và lời gọi hàm.
2. Phân biệt biểu thức **có tác dụng phụ**, biểu thức **có thể ném ngoại lệ** và biểu thức không thay đổi trạng thái quan sát được.
3. Giải thích vì sao `&&`, `||`, toán tử ba ngôi và ngoại lệ làm một số biểu thức con **không được thực hiện**.
4. Vẽ đường đi bình thường và đường đi ngoại lệ trên CFG; giữ trạng thái đã thay đổi trước khi ngoại lệ xảy ra.
5. Đánh giá cảnh báo nullness, dữ liệu bẩn (*taint*), xử lý ngoại lệ trong source, bytecode, IDE, build và CI.

## 1. Thứ tự đánh giá được Java xác định

Trong một luồng thực thi thông thường, Java quy định rõ thứ tự đánh giá biểu thức. Đặc biệt, **toán hạng của phần lớn toán tử được đánh giá từ trái sang phải**; đối số gọi phương thức cũng được đánh giá từ trái sang phải. Kết quả của toán hạng bên trái được xác định trước khi bắt đầu đánh giá toán hạng bên phải, kể cả nếu toán hạng trái có tác dụng phụ.

```java
class OrderDemo {
    static int mark(String label, int result) {
        System.out.print(label + " ");
        return result;
    }

    static int compute() {
        return mark("trai", 2) + mark("phai", 3);
    }
}
```

Gọi `compute()` in `trai phai ` và trả `5`. `mark("phai", 3)` không thể chạy trước `mark("trai", 2)` trong việc đánh giá biểu thức Java đó. Trình biên dịch có thể tối ưu hóa cách triển khai, nhưng hành vi quan sát được phải phù hợp với ngữ nghĩa Java.

### 1.1. Những quy tắc cần nhớ

| Cấu trúc | Điều được đánh giá | Phần có thể bị bỏ qua |
|---|---|---|
| `left() + right()` | Trái trước, rồi phải, sau đó tính tổng | `right()` nếu `left()` ném ngoại lệ |
| `receiver().method(arg1(), arg2())` | Biểu thức receiver trước, các đối số từ trái sang phải, rồi thực hiện lời gọi | Các đối số tiếp theo nếu một bước trước ném ngoại lệ |
| `array()[index()]` | Biểu thức tham chiếu mảng trước, biểu thức chỉ số sau; tiếp theo là các kiểm tra truy cập mảng | Bước sau một ngoại lệ ở bước trước |
| `condition() && check()` | Điều kiện trước, `check()` chỉ khi điều kiện đúng | Toán hạng phải nếu trái là `false` |
| `condition() || fallback()` | Điều kiện trước, `fallback()` chỉ khi điều kiện sai | Toán hạng phải nếu trái là `true` |
| `condition() ? yes() : no()` | Điều kiện trước, sau đó **đúng một** nhánh | Nhánh không được chọn |
| `left() & right()` với boolean | Đánh giá cả hai toán hạng từ trái sang phải trong đường đi bình thường | Chỉ bị ngắt nếu toán hạng trước ném ngoại lệ |

Khi gặp một biểu thức lồng nhau, hãy áp dụng quy tắc **đệ quy**: ví dụ `a() + b(c(), d())` đánh giá `a()` trước; tiếp theo xác định receiver của `b` nếu có, rồi `c()`, `d()`, rồi chạy `b(...)` và cộng kết quả. Không được suy luận rằng mọi lời gọi đều độc lập và có thể hoán đổi tùy ý.

### 1.2. Đối số của phương thức có thứ tự xác định

```java
static int counter = 0;

static void printTwo(int a, int b) {
    System.out.println(a + ", " + b);
}

static void example() {
    printTwo(counter++, counter); // In: 0, 1
    // counter hiện là 1
}
```

Đối số thứ nhất dùng giá trị **trước tăng** của `counter` là `0` và tăng `counter` thành `1`. Chỉ sau đó đối số thứ hai mới đọc `counter`, nên nhận `1`. Đây là hành vi **xác định** trong Java, dù việc viết nhiều tác dụng phụ trong một lời gọi thường làm mã khó đọc.

Một chi tiết cần biết khi phân tích ngoại lệ: đối với lời gọi **instance method** thông thường, receiver được đánh giá trước các đối số; việc receiver là `null` dẫn tới `NullPointerException` khi thực hiện lời gọi **sau khi các biểu thức đối số đã được đánh giá thành công**.

```java
class NullReceiverDemo {
    static class Service { void accept(int n) {} }

    static Service receiver() {
        System.out.print("receiver ");
        return null;
    }

    static int argument() {
        System.out.print("argument ");
        return 7;
    }

    static void run() {
        receiver().accept(argument());
        // In "receiver argument " trước khi ném NullPointerException.
    }
}
```

Vì vậy, công cụ không nên luôn đặt cạnh ném `NullPointerException` ngay khi vừa tính ra receiver null mà chưa xét tác dụng phụ của các đối số. Với các dạng gọi đặc biệt, truy cập field, truy cập mảng hoặc phép gán, điểm kiểm tra lỗi phải theo **quy tắc riêng của cấu trúc tương ứng**.

## 2. Tác dụng phụ thay đổi trạng thái chương trình

Một biểu thức có **tác dụng phụ** (*side effect*) nếu khi đánh giá nó tạo ra thay đổi quan sát được, chẳng hạn gán biến/field, cập nhật đối tượng, tăng bộ đếm, ghi file, gửi yêu cầu hoặc xuất log. Bản thân việc trả giá trị không phải tác dụng phụ. Một lời gọi phương thức có thể vừa trả giá trị, vừa sửa trạng thái và vừa ném ngoại lệ.

| Biểu thức | Giá trị trả về | Tác dụng phụ quan trọng |
|---|---|---|
| `x++` | Giá trị `x` **trước** khi tăng | Ghi lại `x + 1` vào `x` |
| `++x` | Giá trị `x` **sau** khi tăng | Ghi lại `x + 1` vào `x` |
| `list.add(item)` | `boolean` theo hợp đồng `List.add` | Thay đổi nội dung collection nếu thành công |
| `account.balance = 0` | Giá trị được gán theo kiểu của phép gán | Thay đổi field của đối tượng |
| `user.getName()` | Tùy cách cài đặt | Có thể chỉ đọc, cũng có thể cache/lazy-load/log/throw; không được tự giả định thuần khiết |
| `text.length()` với `text` không null là `String` | Độ dài chuỗi | Không thay đổi `String` nhưng vẫn cần xét receiver null |

### 2.1. Phân biệt hậu tố và tiền tố

```java
int x = 1;
int result = x++ + ++x;
// Bước 1: x++ trả 1, sau đó x trở thành 2.
// Bước 2: ++x tăng x thành 3 và trả 3.
// Bước 3: result = 1 + 3 = 4.
// Cuối cùng: x == 3, result == 4.
```

Java không coi hai tác dụng phụ trên `x` là hành vi không xác định. Thứ tự trái sang phải cho phép xác định kết quả; tuy nhiên nên viết tách thành nhiều câu lệnh trong mã sản phẩm để người đọc dễ kiểm chứng.

### 2.2. Phép gán phức hợp đánh giá vế trái một lần

```java
int[] numbers = {10, 20};
int i = 0;
numbers[i++] += 5;

// numbers[0] == 15
// numbers[1] == 20
// i == 1
```

Với `+=`, Java đánh giá biểu thức xác định vị trí lưu trữ của vế trái một lần. Phân tích tĩnh không được biến máy móc `numbers[i++] += 5` thành `numbers[i++] = numbers[i++] + 5`, vì biến đổi đó làm `i` tăng **hai lần** và có thể ghi vào phần tử sai. Ngoài thứ tự đánh giá, phép gán còn phải xét chuyển kiểu và khả năng ngoại lệ khi truy cập mảng hay unboxing.

### 2.3. Tác dụng phụ không đồng nghĩa với lỗi

Ghi log hoặc tăng biến đếm trong biểu thức có thể hợp lệ. Điều quan trọng khi đánh giá chất lượng mã là **tác dụng phụ có bị che giấu**, có thể bị bỏ qua do short-circuit, có thể xảy ra trước ngoại lệ, và có phá vỡ giả định của bước phân tích tiếp theo hay không. Một rule kiểu “tránh cập nhật nhiều biến trong cùng biểu thức” là khuyến cáo về khả năng đọc và bảo trì; cảnh báo dereference null hay mất dữ liệu lại cần bằng chứng về đường đi thực thi.

## 3. Short-circuit làm thay đổi đường đi thực thi

Toán tử `&&` và `||` không đánh giá toán hạng phải nếu kết quả đã được xác định từ toán hạng trái. Ngược lại, `&` và `|` **với toán hạng boolean** đánh giá cả hai phía trên đường đi bình thường. Toán tử `?:` chỉ thực hiện một trong hai nhánh kết quả.

```java
static boolean safe(String text) {
    return text != null && text.length() > 3;
}

static boolean unsafe(String text) {
    return text != null & text.length() > 3;
}
```

Khi `text == null`, `safe` trả `false` mà không gọi `length()`. `unsafe` vẫn đánh giá `text.length()` và ném `NullPointerException`. Một bộ phân tích chỉ đọc thấy mẫu `text != null` trong cả hai hàm sẽ bỏ sót lỗi nếu không dựng đúng thứ tự điều khiển.

Ví dụ điều kiện ba ngôi:

```java
String displayed = source == null ? "(empty)" : source.trim();
```

Trong đường đi `source == null`, lệnh `source.trim()` không xảy ra. `trim()` chỉ chạy ở nhánh đã biết `source != null`. Các kiểu kết quả của biểu thức ba ngôi được xác định theo luật kiểu Java; điều đó **không làm cả hai nhánh chạy**.

Sơ đồ luồng điều khiển đơn giản của `text != null && text.length() > 3`:

```text
                  [B0: text != null]
                       /      \
                  false        true
                    |           |
          [B2: kết quả false] [B1: text.length() > 3]
                    |           |
                    +-----+-----+
                          |
                      [B3: return]
```

Nhánh dẫn tới `length()` mang thông tin trừu tượng `text = NON_NULL`; nhánh còn lại **không gọi** `length()`. Đây là cơ sở của *nullness analysis* có xét đường đi (*path-sensitive analysis*).

## 4. Ngoại lệ ngắt đánh giá và bảo toàn tác dụng phụ đã xảy ra

Khi một biểu thức con ném ngoại lệ, các phần đánh giá còn lại của biểu thức bao ngoài **không được thực hiện bình thường**. Ngoại lệ chuyển điều khiển sang `catch`, `finally` hoặc người gọi phù hợp. Các thay đổi đã thực hiện **trước lúc ném ngoại lệ** không tự động được hoàn tác.

```java
class PartialEffectDemo {
    static int calls = 0;

    static int first() {
        calls++;
        return 10;
    }

    static int second() {
        throw new IllegalStateException("failure");
    }

    static void run() {
        try {
            int sum = first() + second();
            System.out.println(sum); // Không chạy.
        } catch (IllegalStateException ex) {
            System.out.println(calls); // In 1.
        }
    }
}
```

`first()` tăng `calls` trước khi `second()` ném ngoại lệ. `sum` không nhận kết quả hoàn chỉnh và `println(sum)` không chạy. Nhưng `calls == 1` vẫn là sự thật khi vào `catch`. Nếu `first()` ghi file hoặc cập nhật cơ sở dữ liệu, Java **không tự rollback** các tác dụng đó chỉ vì sau đó có ngoại lệ. Transaction và cơ chế bù trừ là trách nhiệm riêng của ứng dụng.

### 4.1. Thứ tự quyết định ngoại lệ nào xuất hiện trước

```java
int value = left() / right();
```

Java đánh giá `left()` trước rồi `right()`. Nếu `left()` ném ngoại lệ, `right()` không chạy; nếu `right()` ném ngoại lệ, phép chia chưa diễn ra. Với phép chia **số nguyên**, nếu hai toán hạng đã được tính thành công nhưng mẫu số bằng `0`, phép chia ném `ArithmeticException`. Với phép chia số thực, chia cho `0.0` tuân theo IEEE 754 và **không** tự ném `ArithmeticException` kiểu phép chia nguyên. Công cụ phải biết kiểu toán hạng để suy luận chính xác.

Tương tự, dereference null, chỉ số mảng vượt giới hạn, unboxing từ reference null, ép kiểu không hợp lệ và lời gọi thư viện có thể tạo **điểm ném ngoại lệ ngầm định** (*implicit throw sites*) ngay cả khi source không có từ khóa `throw`.

### 4.2. Phân biệt checked và unchecked exceptions

Java yêu cầu xử lý hoặc khai báo nhiều **checked exceptions** ngay khi biên dịch. `RuntimeException` và `Error` là unchecked; những lỗi như `NullPointerException`, `ArithmeticException` hay `ArrayIndexOutOfBoundsException` có thể xuất hiện mà không được liệt kê trong `throws`.

Từ góc nhìn phân tích tĩnh, danh sách `throws` giúp mô hình hóa một phần luồng ngoại lệ nhưng **không bao phủ mọi khả năng bất thường**, đặc biệt khi có dereference null hoặc dependency không rõ hành vi. Công cụ cần cân bằng giữa mô hình chính xác và số lượng cạnh ngoại lệ quá lớn.

## 5. `try`, `catch`, `finally` và tài nguyên

Khi có `try`/`catch`, ngoại lệ không nhất thiết làm phương thức kết thúc: chương trình có thể vào handler rồi tiếp tục chạy. `finally` thường thực hiện khi rời `try` hoặc `catch`, kể cả khi đang chuẩn bị `return` hay ném ngoại lệ. Có những trường hợp đặc biệt như JVM chấm dứt đột ngột thì `finally` không được bảo đảm chạy.

```java
static int returnValue() {
    int x = 1;
    try {
        return x;
    } finally {
        x = 2;
    }
}
// returnValue() trả 1: biểu thức return đã được tính trước finally.
```

Nếu `finally` **ném ngoại lệ khác** hoặc có `return`, nó có thể thay thế lý do hoàn tất trước đó, làm mất ngoại lệ ban đầu hoặc thay đổi kết quả `return`. Đặt `return` trong `finally` vì vậy dễ che giấu lỗi và thường bị công cụ chất lượng mã cảnh báo.

### 5.1. Thứ tự đóng tài nguyên và suppressed exceptions

```java
try (InputStream first = openFirst();
     InputStream second = openSecond()) {
    process(first, second);
}
```

Trong *try-with-resources*, biểu thức khởi tạo tài nguyên được đánh giá theo thứ tự khai báo; tài nguyên đã khởi tạo thành công được đóng theo **thứ tự ngược lại** (`second` rồi `first`). Nếu thân `try` ném ngoại lệ và `close()` cũng ném, ngoại lệ lúc đóng thường được gắn vào ngoại lệ chính dưới dạng **suppressed exception**. Công cụ phân tích tài nguyên cần xét cả đường đi bình thường, đường đi thất bại khi mở tài nguyên thứ hai, ngoại lệ trong thân và ngoại lệ khi đóng.

Các lời gọi `openFirst`, `openSecond`, `process` ở trên là **hàm minh họa**; hành vi ném ngoại lệ cụ thể phụ thuộc vào cài đặt. Điểm quan trọng là quy tắc ngôn ngữ phải được giữ khi dựng CFG/IR cho `try-with-resources`.

## 6. Từ source và bytecode đến CFG có cạnh ngoại lệ

Xét ví dụ có thể chạy nếu đặt trong một lớp Java phù hợp:

```java
static final java.util.List<String> EVENTS = new java.util.ArrayList<>();

static String normalize(String raw) {
    EVENTS.add("start");
    String cleaned = raw.trim();
    EVENTS.add("normalized");
    return cleaned;
}
```

Trong đường đi `raw == null`, giả sử lời gọi `EVENTS.add("start")` hoàn tất bình thường, danh sách đã chứa `"start"` **trước khi** `raw.trim()` ném `NullPointerException`. `"normalized"` không được thêm. Với `raw` khác null và các lời gọi chạy bình thường, cả hai sự kiện được thêm. Nếu bộ phân tích bỏ qua cạnh ngoại lệ từ `trim()`, nó có thể kết luận sai rằng `"normalized"` luôn được ghi.

Sơ đồ CFG đơn giản hóa:

```text
    [B0: EVENTS.add("start")]
             |
             v
    [B1: cleaned = raw.trim()]
          /              \
    bình thường        NPE (raw null)
        |                  |
        v                  v
    [B2: add("normalized")]  [E: ngoại lệ thoát]
        |
        v
    [B3: return cleaned]
```

Sơ đồ tập trung vào `trim()`: một CFG đầy đủ hơn có thể bổ sung cạnh ngoại lệ từ `EVENTS.add`, từ các lời gọi có thể thất bại và từ các thao tác ngầm định khác. **Cạnh thường** dẫn đến lệnh tiếp theo; **cạnh ngoại lệ** dẫn tới handler phù hợp hoặc điểm thoát khỏi phương thức.

### 6.1. Bytecode mang thông tin nào?

Bytecode JVM biểu diễn thứ tự bằng các lệnh tải giá trị, gọi phương thức, nhánh điều kiện và cập nhật trạng thái. Một số lệnh thường gặp:

| Lệnh hoặc cấu trúc JVM | Ý nghĩa đối với phân tích |
|---|---|
| `invokevirtual`, `invokestatic`, `invokeinterface`, `invokespecial` | Điểm gọi phương thức; có thể có tác dụng phụ hoặc ném ngoại lệ; cần mô hình thân/summary của callee |
| `getfield`, `putfield`, `getstatic`, `putstatic` | Đọc/ghi bộ nhớ của đối tượng hoặc lớp; có thể ảnh hưởng trạng thái liên hàm |
| `iinc`, `istore`, `aload`... | Cập nhật/đọc local slot; phải giữ thứ tự các thao tác |
| `ifnull`, `ifnonnull`, `ifeq`, `goto` | Đường đi điều kiện; hỗ trợ xây nhánh và thu hẹp trạng thái |
| `athrow` | Ném ngoại lệ tường minh trên JVM |
| Exception table trong Code attribute | Ánh xạ những khoảng instruction tới handler; hỗ trợ dựng cạnh `catch`/`finally` |

Lệnh `athrow` không liệt kê **mọi** ngoại lệ có thể xảy ra. Ví dụ `invokevirtual` có thể dẫn tới `NullPointerException` nếu receiver null, `idiv` có thể ném `ArithmeticException`, `aaload` có thể ném ngoại lệ khi mảng null hoặc chỉ số sai. Phân tích bytecode phải mô hình cả **ngoại lệ ngầm định**; exception table xác định handler nào nhận ngoại lệ, chứ không phải danh sách đầy đủ các điểm có thể ném.

Có thể quan sát mã biên dịch với JDK:

```bash
javac -g Example.java
javap -c -l -p Example
```

Tên class thực tế phải trùng file Java bạn chọn. Các nhãn và instruction cụ thể phụ thuộc vào compiler và phiên bản JDK. Khi phân tích `finally` hoặc *try-with-resources*, bytecode có thể chứa nhiều đoạn mã được sinh để giữ hành vi nguồn, nên công cụ không thể suy luận đơn giản rằng mỗi dòng Java tương ứng đúng một lệnh JVM.

## 7. Phân tích luồng dữ liệu phải theo dõi cả trạng thái và ngoại lệ

Một bộ phân tích bằng **diễn giải trừu tượng** (*abstract interpretation*) thay giá trị cụ thể bằng trạng thái như `NULL`, `NON_NULL`, `MAYBE_NULL` và tính trạng thái sau mỗi lệnh. Với tác dụng phụ và ngoại lệ, trạng thái cần được cập nhật **theo thứ tự** và phân luồng theo kết quả hoàn tất bình thường hoặc ném ngoại lệ.

Ví dụ:

```java
static int attempts;

static void execute(String raw) {
    try {
        attempts++;
        String name = raw.trim();
        save(name);
    } catch (NullPointerException ex) {
        report(attempts);
    }
}
```

Các hàm `save` và `report` ở đây chỉ là API minh họa. Nếu `raw == null`, `attempts++` đã thực thi trước ngoại lệ do `trim()`; handler đọc giá trị `attempts` **đã tăng**. Dù analyzer chỉ lưu trạng thái trừu tượng (ví dụ “đã tăng ít nhất một lần trong lần gọi này”), nó không được chuyển sang `catch` với trạng thái trước `attempts++`.

Một mô hình luồng dữ liệu có thể diễn đạt:

```text
S0 = { raw: MAYBE_NULL, attempts: N }

attempts++:
  S1 = { raw: MAYBE_NULL, attempts: N+1 }

raw.trim():
  normal  -> S2 = { raw: NON_NULL, attempts: N+1, name: NON_NULL }
  NPE     -> SE = { raw: NULL,     attempts: N+1 }

normal -> save(name)
NPE    -> catch -> report(attempts)
```

Đây là **mô hình minh họa** có giả định `attempts++` hoàn tất bình thường và không có tác động đồng thời từ luồng khác. Trình phân tích thực tế còn phải xét alias, field/heap, các lệnh có khả năng ném ngoại lệ, `save()` có thể thất bại và độ chính xác của phân tích liên hàm.

### 7.1. Summary liên hàm cần ghi nhận tác dụng phụ và ngoại lệ

Nếu analyzer không mở được thân phương thức thư viện, chỉ biết tên `sanitize()` hoặc `validate()` thì chưa đủ để kết luận chúng thuần khiết, luôn trả về hoặc không bao giờ ném ngoại lệ. Summary hữu ích thường chứa:

- **Đầu vào/đầu ra:** tham số nào có thể null, giá trị trả về có thể null, kết quả có liên hệ với input hay không.
- **Hiệu ứng lên trạng thái:** field/heap có thể bị sửa, resource mở/đóng, nguồn/đích taint; hiệu ứng có thể xảy ra trước khi ném ngoại lệ.
- **Luồng ngoại lệ:** loại ngoại lệ có thể xảy ra và điều kiện xảy ra, nếu có bằng chứng; những nhánh không thể hoàn tất bình thường.
- **Quan hệ điều kiện:** đường đi nào dẫn tới trạng thái đầu ra hoặc tác dụng phụ nào.

Khi không có dependency hoặc summary phù hợp, công cụ phải dùng giả định bảo thủ. Vì vậy, khác biệt classpath, JDK, phiên bản analyzer hoặc cấu hình rule giữa IDE và CI có thể dẫn đến cảnh báo khác nhau dù source không đổi.

### 7.2. Taint và nhánh ngoại lệ: dữ liệu chưa chắc được làm sạch

Đoạn mã sau minh họa một lỗi suy luận phổ biến:

```java
String outgoing = requestValue; // Input chưa tin cậy
try {
    outgoing = sanitize(requestValue); // Có thể ném IllegalArgumentException
} catch (IllegalArgumentException ex) {
    log(ex);                      // Không thay outgoing
}
sendToSensitiveSink(outgoing);
```

`sanitize`, `log` và `sendToSensitiveSink` là API giả định; mức độ nguy hiểm thực tế còn phụ thuộc sink và hợp đồng hàm. Nếu `sanitize` **hoàn tất bình thường** và có hợp đồng làm sạch đúng cho sink, `outgoing` có thể an toàn. Nhưng nếu `sanitize` ném trước khi phép gán hoàn tất, `outgoing` **vẫn giữ giá trị chưa làm sạch**; nhánh `catch` dẫn tới sink. Một công cụ taint bỏ qua cạnh ngoại lệ sẽ có nguy cơ **bỏ sót lỗi bảo mật**. Cách sửa phụ thuộc yêu cầu nghiệp vụ: chẳng hạn dừng xử lý khi làm sạch thất bại, hoặc dùng dữ liệu dự phòng được kiểm chứng an toàn.

## 8. Đọc và đánh giá cảnh báo trong công cụ phân tích tĩnh

| Cảnh báo | Cần kiểm tra thứ tự/ngữ nghĩa nào? | Sai lầm dễ gặp |
|---|---|---|
| Possible null dereference | Điều kiện `&&`, `||`, `?:`, trạng thái receiver ở đúng nhánh | Thấy `!= null` trong cùng biểu thức rồi kết luận mọi lời gọi đều an toàn |
| Side effect in expression | `++`, phép gán, lời gọi impure; thứ tự đánh giá đối số | Gộp nhiều lần đọc/ghi thành một hoặc cho phép đổi thứ tự tùy ý |
| Resource leak | Các điểm `open`, `close`, return/throw, `finally`, try-with-resources | Chỉ xét đường hoàn tất bình thường mà bỏ nhánh ngoại lệ |
| Unhandled exception | Điểm ném tường minh/ngầm định, handler phù hợp | Dựa duy nhất vào từ khóa `throw` hay danh sách `throws` |
| Taint reaches sink | Hàm làm sạch có thể thất bại không, dữ liệu nào còn tồn tại sau `catch` | Coi sanitizer luôn thành công nên mặc định loại bỏ taint |
| Dead/unreachable branch | Điều kiện nào được đánh giá và nhánh nào có thể bỏ qua | Coi `&&` giống `&`, hoặc không xét phương thức luôn ném ngoại lệ |

Một quy trình điều tra thực tế:

1. **Xác định biểu thức báo lỗi:** ghi rõ nguồn dữ liệu và kiểu các toán hạng; các phép toán có thể khác nhau với `int`, `double`, reference hoặc boolean.
2. **Tách từng bước đánh giá:** viết thứ tự receiver, đối số, phép gán và lời gọi. Đánh dấu điểm thay đổi field, mảng, collection hoặc trạng thái bên ngoài.
3. **Vẽ các nhánh bị bỏ qua:** `&&`, `||`, `?:`, `if`, `return`, `throw`; ghi điều kiện đúng/sai gắn với từng đường.
4. **Nối các cạnh ngoại lệ:** xác định lệnh có thể ném, handler đón nhận, tác dụng phụ trước điểm ném và trạng thái khi vào `catch`/`finally`.
5. **Xem chứng cứ cảnh báo:** công cụ dùng AST, bytecode hay IR? Có model thư viện, classpath, debug line mapping và phân tích liên hàm đầy đủ không?
6. **Quyết định cách xử lý:** sửa khi đường lỗi khả thi; nếu là false positive, ghi chứng cứ về đường đi/kiểu/hợp đồng khiến lỗi không thể xảy ra và cân nhắc cải thiện model trước khi suppress.

Lưu ý, một cảnh báo `NullPointerException` do chưa suy luận đủ short-circuit có thể là false positive; còn bỏ qua trạng thái sau ngoại lệ ở `catch` có thể tạo false negative. **Không thể đánh giá chất lượng analyzer chỉ bằng số lượng cảnh báo**; cần kiểm tra tính khả thi của đường đi và giả định mà công cụ sử dụng.

## 9. Những giới hạn cần hiểu khi suy luận tĩnh

Phân tích **path-sensitive** có thể lọc bỏ các đường đi không khả thi, nhưng chi phí tăng khi số nhánh và vòng lặp lớn. Phân tích **flow-sensitive** phân biệt trạng thái ở từng điểm chương trình; phân tích **interprocedural** cần mô hình lời gọi qua nhiều phương thức. Để hội tụ, nhiều bộ phân tích dùng phép nối (*join*), mở rộng (*widening*) hoặc tóm tắt trạng thái, khiến kết quả an toàn theo mô hình nhưng kém chính xác.

Thứ tự đánh giá trong **một luồng Java** không đồng nghĩa với bảo đảm một luồng khác sẽ nhìn thấy cập nhật theo thứ tự đó. Với dữ liệu chia sẻ thiếu đồng bộ, còn phải xét **Java Memory Model**, quan hệ *happens-before* và data race. Bài này tập trung vào ngữ nghĩa của một đường thực thi đơn luồng; phân tích đồng thời cần mô hình bổ sung, không thể lấy `left-to-right` làm chứng minh thread-safety.

Ngoài ra, bytecode do compiler sinh có thể khác hình dạng source nhưng phải giữ hành vi Java quan sát được theo các bảo đảm của ngôn ngữ. Công cụ nên dựng CFG/IR dựa vào semantics của bytecode thực tế, sau đó liên hệ về vị trí source bằng metadata phù hợp để tạo thông báo có ích trong IDE hoặc CI.

## 10. Bài tập tự kiểm tra

**Bài 1 — Thứ tự và tăng biến.** Xác định kết quả:

```java
int x = 2;
int y = x++ + ++x;
System.out.println(x + " " + y);
```

**Bài 2 — Điều kiện an toàn.** So sánh hai biểu thức khi `ref == null`:

```java
ref != null && ref.isValid()
ref != null & ref.isValid()
```

**Bài 3 — Tác dụng phụ trước ngoại lệ.** Giả sử `events.add(...)` hoàn tất bình thường, `raw == null` và `normalize(raw)` chạy theo code ở mục 6. Có bao nhiêu phần tử được thêm vào `EVENTS` và đó là phần tử nào?

**Bài 4 — Điểm ngắt của phép gán.** Trong đoạn taint ở mục 7.2, nếu `sanitize(requestValue)` ném `IllegalArgumentException`, phép gán cho `outgoing` đã hoàn tất chưa? Đường đi sau `catch` có thể chuyển dữ liệu chưa làm sạch tới sink không?

**Bài 5 — Kiểm tra mô hình bytecode.** Một công cụ chỉ tạo cạnh ngoại lệ tại lệnh `athrow` nhưng không có cạnh từ `invokevirtual`, `idiv` hoặc `aaload`. Hãy nêu hai loại cảnh báo mà công cụ có thể bỏ sót và vì sao.

### Gợi ý đáp án

- **Bài 1:** `x++` trả `2` rồi `x = 3`; `++x` tăng lên `4` và trả `4`; tổng `y = 6`. Kết quả in `4 6`.
- **Bài 2:** `&&` trả `false`, không gọi `isValid()`; `&` đánh giá cả vế phải và sẽ ném `NullPointerException` khi gọi instance method trên null.
- **Bài 3:** chỉ thêm `"start"`; `raw.trim()` ném ngoại lệ trước lời gọi thêm `"normalized"`.
- **Bài 4:** chưa. Với phép gán bình thường, vế phải phải đánh giá xong mới gán; `outgoing` vẫn là input chưa làm sạch. Nếu `catch` tiếp tục xuống sink, đường đi nguy hiểm vẫn có thể xảy ra.
- **Bài 5:** có thể bỏ sót null dereference và chia số nguyên cho 0; cũng có thể phân tích sai resource leak hoặc trạng thái trong `catch` vì không đi theo ngoại lệ phát sinh từ lời gọi và truy cập mảng.

**Ghi nhớ:** phân tích tĩnh Java phải giữ được **thứ tự đánh giá**, **tác dụng phụ đã xảy ra** và **đường đi bất thường do ngoại lệ**. AST biểu diễn cấu trúc nguồn, bytecode thể hiện các lệnh và handler đã biên dịch, còn CFG/IR cùng luồng dữ liệu giúp liên kết chúng thành bằng chứng lỗi có thể kiểm tra. Phát hiện đúng hay sai một cảnh báo thường phụ thuộc vào chi tiết thứ tự và trạng thái này, chứ không chỉ vào việc nhìn thấy một phương thức hoặc tên biến trong code.
