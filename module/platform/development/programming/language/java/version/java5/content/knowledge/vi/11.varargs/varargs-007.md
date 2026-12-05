# Varargs và lựa chọn phương thức nạp chồng

**Varargs** (variable-length arguments) được bổ sung vào Java 5 để cho phép truyền số lượng đối số linh hoạt vào một phương thức. Java 5 cũng giới thiệu autoboxing/unboxing, nên khi viết **overloading** (nạp chồng phương thức), một lời gọi đôi khi đồng thời phù hợp với nhiều phiên bản nhận giá trị nguyên thủy, wrapper, mảng hoặc varargs. Kết quả được quyết định bởi quy tắc của trình biên dịch, không phải bằng cách đoán “phiên bản trông giống đối số nhất”.

Ví dụ một API ghi log có thể nhận một thông điệp, một tập thông điệp hoặc các tùy chọn bổ sung. Nếu các overload được thiết kế thiếu rõ ràng, lời gọi có `null`, mảng, hoặc không có đối số có thể chọn phương thức bất ngờ hay không biên dịch được.

**Mục tiêu bài học:** hiểu varargs được biểu diễn thành mảng, biết Java ưu tiên các overload theo từng giai đoạn, dự đoán được hành vi với primitive/wrapper, mảng và `null`, đồng thời thiết kế API nạp chồng dễ sử dụng trong Java hiện đại. Bài chỉ sử dụng các cơ chế còn hữu ích hiện nay; các ví dụ chủ yếu dùng cú pháp Java 5 trở lên.

## 1. Varargs thực chất là tham số mảng

Khai báo:

```java
static int sum(int... values) {
    int total = 0;
    for (int value : values) {
        total += value;
    }
    return total;
}
```

Có thể gọi theo những cách sau:

```java
sum();                          // 0
sum(10);                        // 10
sum(10, 20, 30);                // 60
sum(new int[] {10, 20, 30});    // 60
```

Trong thân phương thức, `values` có kiểu `int[]`. Dấu `...` chỉ cho phép trình biên dịch **đóng gói các đối số bổ sung thành một mảng** tại lời gọi varargs. Người gọi cũng có thể truyền sẵn một mảng tương thích.

Hai khai báo sau có cùng dạng tham số sau khi biên dịch:

```java
static void printAll(String... messages) { }
// Tương đương về kiểu tham số:
// static void printAll(String[] messages) { }
```

Vì vậy **không thể** cùng khai báo `printAll(String...)` và `printAll(String[])` trong một lớp: trình biên dịch báo trùng chữ ký phương thức. Khác biệt là phương thức khai báo bằng `...` cho phép cú pháp gọi số lượng đối số thay đổi.

Các ràng buộc cú pháp:

- Một phương thức có tối đa **một tham số varargs**.
- Tham số varargs phải ở **cuối danh sách tham số**: `void log(String tag, Object... args)` hợp lệ.
- Không thể khai báo `void log(Object... args, String tag)` hoặc `void log(String... a, Integer... b)`.
- Mảng được tạo cho lời gọi varargs có thể rỗng; không cần truyền ít nhất một phần tử.

Một phương thức có varargs vẫn có thể được gọi theo **dạng arity cố định** khi đối số cuối là mảng tương thích. Phân biệt điều này là chìa khóa để hiểu overloading.

## 2. Quy tắc Java chọn overload: ba giai đoạn

Đối với một lời gọi phương thức nạp chồng, trình biên dịch xác định những phương thức có thể áp dụng dựa trên **tên phương thức, kiểu tĩnh của các đối số và ngữ cảnh lời gọi**. Tóm tắt quy trình lựa chọn áp dụng cho ví dụ thông thường:

| Giai đoạn | Trình biên dịch xét | Có thể chuyển đổi như thế nào? |
| --- | --- | --- |
| **1. Fixed arity, strict invocation** | Các phương thức áp dụng khi số đối số khớp số tham số; varargs được nhìn như tham số mảng | Cho phép các chuyển đổi chặt như widening primitive (`int` → `long`), widening reference (`String` → `Object`), không boxing/unboxing |
| **2. Fixed arity, loose invocation** | Chỉ xét nếu giai đoạn 1 không có phương thức phù hợp | Cho phép thêm boxing, unboxing và một số chuyển đổi liên quan |
| **3. Variable arity** | Chỉ xét nếu cả giai đoạn 1 và 2 đều không có phương thức phù hợp | Cho phép trải các đối số cuối vào tham số varargs, có thể kèm chuyển đổi kiểu phù hợp |

Tại **giai đoạn đầu tiên có ứng viên hợp lệ**, Java chọn phương thức **cụ thể nhất** (most specific) trong các ứng viên của giai đoạn đó. Nếu không tìm được duy nhất một ứng viên phù hợp nhất, lời gọi có thể **mơ hồ và gây lỗi biên dịch**. Trình biên dịch không chuyển sang giai đoạn sau để “giải hòa”.

Đây là thứ tự ưu tiên theo **giai đoạn áp dụng**, không phải bảng xếp hạng toàn cục của từng phép chuyển đổi. Đặc biệt, một phương thức khai báo bằng varargs vẫn có thể được chọn ngay ở giai đoạn 1 hoặc 2 nếu lời gọi truyền một mảng phù hợp.

### Ví dụ 1: Widening được xét trước boxing

```java
class ChooseExample {
    static void choose(long value) {
        System.out.println("long");
    }

    static void choose(Integer value) {
        System.out.println("Integer");
    }

    static void choose(int... values) {
        System.out.println("int...");
    }

    public static void main(String[] args) {
        choose(7);                   // long
        choose(Integer.valueOf(7));  // Integer
        choose();                    // int...
        choose(7, 8);                // int...
    }
}
```

Giải thích từng lời gọi:

1. `choose(7)`: đối số là `int`. `choose(long)` chấp nhận widening `int` → `long` ở giai đoạn 1. `choose(Integer)` cần boxing, còn `choose(int...)` cần đóng gói varargs. Kết quả: **`long`**.
2. `choose(Integer.valueOf(7))`: đối số tĩnh là `Integer`. Overload `choose(Integer)` khớp trực tiếp ở giai đoạn 1. Kết quả: **`Integer`**.
3. `choose()`: các overload fixed arity đều cần một đối số; chỉ `choose(int...)` nhận không đối số ở giai đoạn 3.
4. `choose(7, 8)`: chỉ overload varargs nhận được hai đối số.

Chú ý: `Integer` không được “ưu ái” hơn `long` chỉ vì giá trị `7` được viết là một literal số nguyên.

### Ví dụ 2: Phương thức một tham số thường thắng lời gọi một đối số

```java
class CountExample {
    static void count(int value) {
        System.out.println("one: " + value);
    }

    static void count(int... values) {
        System.out.println("many: " + values.length);
    }

    public static void main(String[] args) {
        count(5);                // one: 5
        count();                 // many: 0
        count(5, 6);             // many: 2
        count(new int[] {5});    // many: 1
    }
}
```

Với `count(5)`, overload `count(int)` áp dụng ở giai đoạn 1; overload `count(int...)` không phù hợp theo dạng fixed arity vì `int` không phải `int[]`. Vì vậy, giai đoạn 3 không được xét. Với `count(new int[] {5})`, chỉ overload varargs nhận được mảng `int[]`, và lời gọi này áp dụng **dưới dạng fixed arity**, không cần tạo thêm mảng để gói một phần tử.

Không nên hiểu quy tắc thành “phương thức có dấu `...` luôn được ưu tiên thấp hơn mọi phương thức khác”. Quan trọng là **cách phương thức đó áp dụng cho chính lời gọi đang xét**.

## 3. Varargs có thể được chọn ngay như overload nhận mảng

Xét hai overload:

```java
class MessageExample {
    static void send(Object message) {
        System.out.println("single object");
    }

    static void send(Object... messages) {
        System.out.println("array: " + messages.length);
    }

    public static void main(String[] args) {
        send("hello");                           // single object
        send("hello", "world");                  // array: 2
        send(new Object[] {"hello", "world"});   // array: 2
        send((Object) new String[] {"a", "b"});   // single object
    }
}
```

Lý do:

- `send("hello")`: `String` có thể chuyển thành `Object` ngay ở giai đoạn 1; chưa cần dùng varargs. Overload một `Object` được chọn.
- `send("hello", "world")`: hai đối số chỉ phù hợp với dạng variable arity của `Object...`.
- `send(new Object[] {...})`: đối số có kiểu `Object[]`, đúng với tham số mảng của `Object...`; overload này áp dụng ở giai đoạn 1 và cụ thể hơn `send(Object)` vì `Object[]` là kiểu con của `Object`.
- `send((Object) new String[] {...})`: ép kiểu thành `Object` khiến overload một `Object` được chọn. Bản thân mảng `String[]` trở thành **một đối tượng duy nhất** trong lời gọi này.

Như vậy, khi chuyển tiếp mảng cho một API varargs, cần xác định muốn **truyền từng phần tử của mảng** hay **truyền cả mảng như một đối số**.

### Chuyển tiếp mảng và cú pháp ép kiểu

```java
static void accept(Object... values) {
    System.out.println(values.length);
}

static void forward(Object[] values) {
    accept(values);          // Chuyển tiếp toàn bộ phần tử, không lồng mảng
    accept((Object) values); // Một phần tử: chính đối tượng mảng
    accept(new Object[] {values}); // Cũng là một phần tử
}
```

Ví dụ, `forward(new Object[] {"A", "B"})` lần lượt in `2`, `1`, `1`. `accept(values)` sử dụng mảng có sẵn ở dạng fixed arity; `accept((Object) values)` tạo một mảng varargs có đúng một phần tử chứa tham chiếu đến `values`.

Trong code review, dấu ép kiểu `(Object)` tại lời gọi varargs thường mang ý nghĩa rõ ràng là **không trải mảng thành các phần tử**.

## 4. Lời gọi `null`: mảng null hay một phần tử null?

`null` là trường hợp đặc biệt vì nó có thể chuyển thành **bất kỳ kiểu tham chiếu** nào. Với varargs, cùng một chữ `null` có thể đại diện cho mảng `null` hoặc một phần tử `null` tùy ngữ cảnh và ép kiểu.

Tiếp tục với overload `send(Object)` và `send(Object...)`:

```java
class NullExample {
    static void send(Object value) {
        System.out.println("object");
    }

    static void send(Object... values) {
        System.out.println(values == null ? "null array" : values.length);
    }

    public static void main(String[] args) {
        send(null);             // null array
        send((Object) null);    // object
        send((Object[]) null);  // null array
        send(new Object[] {null}); // 1
    }
}
```

Ở `send(null)`, cả `Object` và `Object[]` đều là tham số tham chiếu áp dụng được trong giai đoạn 1. `Object[]` cụ thể hơn `Object` nên Java chọn `send(Object...)` **theo dạng nhận mảng**, và tham số `values` là `null`. Trình biên dịch Java thường đưa ra cảnh báo về *non-varargs call for last parameter* và đề xuất ép kiểu để nói rõ ý định.

Sự khác biệt:

| Biểu thức | Overload được chọn | Giá trị quan sát trong phương thức |
| --- | --- | --- |
| `send(null)` | `send(Object...)` | `values == null` |
| `send((Object) null)` | `send(Object)` | `value == null` |
| `send((Object[]) null)` | `send(Object...)` | `values == null` |
| `send(new Object[] {null})` | `send(Object...)` | Mảng dài 1, phần tử đầu là `null` |
| `send()` | `send(Object...)` | Mảng dài 0 |

Nếu trong phương thức varargs có `values.length` mà `values == null`, chương trình sẽ ném `NullPointerException`. **Varargs không bảo đảm mảng tham số luôn khác `null`.** Với API do mình thiết kế, có thể từ chối đầu vào `null` bằng `Objects.requireNonNull(values)`, hoặc xác định hành vi khác theo hợp đồng. Khi gọi API, hãy dùng ép kiểu hoặc mảng tường minh để tránh hiểu nhầm.

## 5. Hai overload varargs có thể mơ hồ

Xét hai overload không có quan hệ kiểu con:

```java
class AmbiguousExample {
    static void process(String... values) {
        System.out.println("String...: " + values.length);
    }

    static void process(Integer... values) {
        System.out.println("Integer...: " + values.length);
    }

    public static void main(String[] args) {
        process("x");                     // String...: 1
        process(42);                      // Integer...: 1
        process(new String[0]);           // String...: 0
        process((Integer[]) null);        // chọn Integer..., mảng null
        process((String) null);           // chọn String..., mảng dài 1

        // process();    // LỖI BIÊN DỊCH: mơ hồ giữa hai overload
        // process(null); // LỖI BIÊN DỊCH: cả String[] và Integer[] nhận null
    }
}
```

Với `process()`, cả `String...` và `Integer...` đều áp dụng theo variable arity; không có overload cụ thể nhất duy nhất. Với `process(null)`, cả `String[]` và `Integer[]` đều nhận `null` theo dạng fixed arity; hai kiểu mảng không có quan hệ kiểu con với nhau. Kết quả là **lỗi ngay lúc biên dịch**, không phải lỗi khi chạy.

Có thể làm rõ ý định:

```java
process(new String[0]);        // Nhóm String, không phần tử
process(new Integer[0]);       // Nhóm Integer, không phần tử
process((String[]) null);      // Nhóm String, mảng null
process((Integer[]) null);     // Nhóm Integer, mảng null
```

Trong API công khai, có nhiều overload varargs cho các kiểu không liên quan khiến những lời gọi rỗng hoặc `null` khó sử dụng. Thường nên chọn **tên phương thức khác nhau** hoặc cung cấp một mô hình đối số rõ ràng hơn.

### Một ví dụ mơ hồ không liên quan đến varargs

```java
static void display(String text) { }
static void display(Integer number) { }

// display(null); // LỖI BIÊN DỊCH: String và Integer không kiểu nào cụ thể hơn

display((String) null); // Chọn overload nhận String
```

Điều này cho thấy `null` và nạp chồng vốn đã cần cẩn trọng; varargs bổ sung thêm tình huống mảng và phần tử khiến kết quả khó đoán hơn.

## 6. Kết hợp boxing, unboxing, widening và varargs

Java 5 mang đến cả varargs và autoboxing, nên các overload có thể tạo ra nhiều ứng viên ở các giai đoạn khác nhau.

### 6.1. Widening primitive được xét trước boxing

```java
static void select(long n) {
    System.out.println("long");
}

static void select(Integer n) {
    System.out.println("Integer");
}

select(5);                  // long
select(Integer.valueOf(5)); // Integer
```

Với `select(5)`, trình biên dịch chọn widening `int` → `long` ở giai đoạn 1 thay vì boxing `int` → `Integer` ở giai đoạn 2.

### 6.2. Boxing/unboxing theo fixed arity được xét trước variable arity

```java
static void record(Integer value) {
    System.out.println("boxed single");
}

static void record(long... values) {
    System.out.println("varargs: " + values.length);
}

record(10);         // boxed single
record(10L, 20L);   // varargs: 2
```

`record(10)` không có phương thức phù hợp theo giai đoạn 1: `record(Integer)` cần boxing và `record(long...)` chưa nhận `int` theo dạng mảng `long[]`. Giai đoạn 2 cho phép `record(Integer)`; vì thế **không chuyển tới giai đoạn 3** dù `int` có thể widening thành `long` để đưa vào varargs.

### 6.3. Kiểu tĩnh tại vị trí gọi mới là căn cứ chọn overload

```java
static void inspect(Object value) {
    System.out.println("Object");
}

static void inspect(String value) {
    System.out.println("String");
}

Object text = "hello";
inspect(text);            // Object
inspect((String) text);   // String
```

Mặc dù đối tượng thật là `String`, biến `text` được khai báo là `Object`. Overload được chọn trong thời gian **biên dịch** dựa trên kiểu tĩnh; JVM chỉ thực hiện dispatch động cho việc **override** của chữ ký đã chọn (nếu có). Không được nhầm overload resolution với runtime polymorphism.

## 7. Thiết kế API overloading với varargs

Những overload như sau tuy ngắn nhưng có thể khiến API khó dự đoán:

```java
static void publish(Object item) { }
static void publish(Object... items) { }
```

Lời gọi truyền một chuỗi đi vào `publish(Object)`; truyền mảng `Object[]` đi vào `publish(Object...)`; truyền `null` cũng đi vào `publish(Object...)`. Người sử dụng API phải biết quy tắc chi tiết mới hiểu chính xác chương trình.

Một thiết kế rõ hơn là tách ý nghĩa:

```java
static void publishOne(Object item) {
    // Xử lý một đối tượng.
}

static void publishAll(Object... items) {
    // Xử lý không hoặc nhiều đối tượng.
}
```

Hoặc có thể cung cấp một overload nhận `Collection` khi dữ liệu vốn đã ở dạng tập hợp:

```java
static void publishAll(java.util.Collection<?> items) {
    // Xử lý collection theo hợp đồng của ứng dụng.
}
```

`Collection<?>` là kiểu phù hợp nếu API nhận sẵn dữ liệu động và không cần cú pháp varargs. Tuy nhiên, `Collection` không đồng nghĩa với varargs: nó có đặc tính riêng về thứ tự, tính thay đổi, null và cấu trúc lưu trữ, nên cần mô tả hợp đồng rõ ràng.

### Nguyên tắc thiết kế đáng áp dụng

1. **Tách nghĩa “một” và “nhiều”** khi hai hành vi khác nhau; tên rõ nghĩa giúp loại bỏ tình huống chọn overload khó đoán.
2. Nếu cần cả phiên bản cố định và varargs, kiểm tra các lời gọi **0 đối số, 1 đối số, nhiều đối số, mảng, `null`, primitive, wrapper**.
3. Tránh tạo nhiều overload varargs với kiểu phần tử không liên quan nếu lời gọi rỗng hoặc `null` có thể xảy ra.
4. Không giả định `null` sẽ được đóng gói thành một phần tử; khi cần, truyền `new Object[] {null}` hoặc ép kiểu tường minh.
5. Xem overload resolution là **quy tắc compile time**; thay kiểu khai báo của biến có thể làm đổi phương thức được gọi.
6. Với API công khai, cân nhắc tác động tương thích mã nguồn: thêm một overload mới có thể khiến lời gọi trước đây hợp lệ trở nên **mơ hồ** khi biên dịch lại.

### Khi nào varargs là lựa chọn tốt?

Varargs phù hợp với helper nhận danh sách nhỏ các giá trị cùng ý nghĩa, ví dụ tạo điều kiện tìm kiếm, truyền các trường cần hiển thị, hay truyền các đối số định dạng. Nó ít phù hợp khi mỗi đối số mang ý nghĩa khác nhau hoặc khi cần phân biệt rõ phần tử null với mảng null.

Ví dụ:

```java
static boolean hasAnyPrefix(String text, String... prefixes) {
    java.util.Objects.requireNonNull(text, "text");
    java.util.Objects.requireNonNull(prefixes, "prefixes");

    for (String prefix : prefixes) {
        java.util.Objects.requireNonNull(prefix, "prefix");
        if (text.startsWith(prefix)) {
            return true;
        }
    }
    return false;
}

hasAnyPrefix("service-error", "api-", "service-"); // true
hasAnyPrefix("service-error");                     // false
```

API này không cần overload nạp chồng: một phương thức varargs đã thể hiện rõ ý nghĩa “không hoặc nhiều tiền tố”, bao gồm cách xử lý tập rỗng. Nếu không muốn chấp nhận tập rỗng, kiểm tra `prefixes.length` trong phương thức và ném ngoại lệ có thông điệp rõ ràng.

## 8. Lưu ý với generic varargs trong Java hiện đại

Một tham số kiểu `List<String>...` về bản chất là **mảng của một kiểu generic**, có nguy cơ *heap pollution* nếu phương thức ghi phần tử khác kiểu vào mảng qua một tham chiếu không an toàn. Trình biên dịch có thể phát ra cảnh báo về generic varargs.

Ví dụ **không an toàn**, chỉ để nhận biết lỗi:

```java
// Không áp dụng cách làm này trong mã sản phẩm:
static void unsafe(java.util.List<String>... groups) {
    Object[] array = groups;
    array[0] = java.util.List.of(123); // List<Integer> vào vị trí List<String>

    String value = groups[0].get(0);
    // Có thể ném ClassCastException khi lấy giá trị.
}
```

Nếu thực sự cần generic varargs, phương thức nên chỉ đọc các tham số, không sửa hoặc làm lộ mảng tham số. Chẳng hạn:

```java
@SafeVarargs
static <T> java.util.List<T> flatten(
        java.util.List<? extends T>... groups) {
    java.util.List<T> result = new java.util.ArrayList<>();
    for (java.util.List<? extends T> group : groups) {
        result.addAll(group);
    }
    return result;
}
```

`@SafeVarargs` là cam kết của tác giả rằng cách dùng generic varargs an toàn, **không tự sửa lỗi trong phương thức**. Chỉ dùng khi đã xác minh không có thao tác gây heap pollution; nó được hỗ trợ cho các loại phương thức/constructor đủ điều kiện (ví dụ phương thức `static` hoặc `final`; từ Java 9 còn cho phép `private` instance methods). `List.of` trong ví dụ đầu là API Java 9; `@SafeVarargs` có từ Java 7. Đây là các kiến thức bổ trợ hiện đại cho tính năng varargs từ Java 5.

Khi không cần số lượng đối số linh hoạt ở vị trí gọi, nhận `List<T>` trực tiếp thường giảm nhu cầu sử dụng mảng generic và làm API dễ kiểm soát hơn.

## 9. Bài tập dự đoán overload

### Bài 1: Một đối số, nhiều đối số, mảng

```java
static void log(String message) {
    System.out.println("single");
}

static void log(String... messages) {
    System.out.println("many:" + messages.length);
}

log("A");
log("A", "B");
log(new String[] {"A"});
log();
```

**Đáp án theo thứ tự:** `single`, `many:2`, `many:1`, `many:0`. Ở lời gọi truyền mảng, overload `String...` được áp dụng dưới dạng fixed arity.

### Bài 2: Boxing và varargs

```java
static void pick(long value) {
    System.out.println("long");
}

static void pick(Integer value) {
    System.out.println("Integer");
}

static void pick(int... values) {
    System.out.println("int...");
}

pick(3);
pick(Integer.valueOf(3));
pick(3, 4);
```

**Đáp án:** `long`, `Integer`, `int...`. Giai đoạn widening primitive được xét trước boxing; varargs variable arity chỉ được xét sau khi không tìm được ứng viên dạng fixed arity.

### Bài 3: Lời gọi nào không biên dịch?

```java
static void execute(String... jobs) { }
static void execute(Integer... ids) { }

// execute();         // (A)
// execute(null);     // (B)
execute("daily");     // (C)
execute((String[]) null); // (D)
```

**Đáp án:** (A) và (B) mơ hồ. (C) chọn `String...` với một phần tử. (D) chọn `String...` ở dạng truyền mảng `null`; thân phương thức phải xử lý nếu muốn cho phép mảng null.

### Bài 4: Phân biệt một phần tử với một mảng

```java
static void info(Object... args) {
    System.out.println(args == null ? "null-array" : args.length);
}

Object[] values = {"A", "B"};
info(values);
info((Object) values);
info((Object[]) null);
info((Object) null);
```

**Đáp án:** `2`, `1`, `null-array`, `1`. Với `info((Object) null)`, đây là lời gọi varargs một phần tử có giá trị null (không phải mảng null) vì không có overload nhận `Object`.

## 10. Ghi nhớ

- `T...` là cách khai báo một tham số `T[]` với cú pháp gọi varargs; không thể nạp chồng riêng `f(T[])` và `f(T...)`.
- Java thử **fixed arity không boxing**, rồi **fixed arity có boxing/unboxing**, cuối cùng mới thử **variable arity**. Khi đã có ứng viên hợp lệ ở một giai đoạn, không xét các giai đoạn sau.
- Trong giai đoạn đã chọn, phương thức cụ thể nhất quyết định kết quả; hai ứng viên không so sánh được có thể khiến lời gọi **mơ hồ**.
- Một phương thức khai báo `...` có thể được chọn như **phương thức nhận mảng** ngay từ giai đoạn fixed arity.
- `null` có thể là **mảng null**, **đối tượng null** hoặc **phần tử null**; dùng ép kiểu hoặc mảng tường minh khi cần.
- Với API dùng nhiều overload, ưu tiên tên và hợp đồng rõ ràng; tránh phụ thuộc vào tình huống lựa chọn phương thức quá tinh vi.
