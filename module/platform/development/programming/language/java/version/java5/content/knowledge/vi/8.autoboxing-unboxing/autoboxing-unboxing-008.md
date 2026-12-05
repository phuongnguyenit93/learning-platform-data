# Boxing trong lựa chọn phương thức nạp chồng

## 1. Vì sao boxing ảnh hưởng đến overload?

Khi một lớp có nhiều phương thức **cùng tên nhưng khác danh sách tham số** (*method overloading*), trình biên dịch Java phải chọn một khai báo phù hợp cho từng lời gọi. Từ Java 5, việc chuyển tự động giữa kiểu nguyên thủy và lớp bao (*autoboxing/unboxing*) tạo thêm những khả năng khớp tham số:

- **Boxing:** `int` → `Integer`, `long` → `Long`, `boolean` → `Boolean`, ...
- **Unboxing:** `Integer` → `int`, `Long` → `long`, `Boolean` → `boolean`, ...
- **Widening primitive:** `int` → `long`, `float` hoặc `double`.
- **Widening reference:** `Integer` → `Number` hoặc `Object`.

Ví dụ, nếu cùng tồn tại `calculate(long)` và `calculate(Integer)`, lời gọi `calculate(10)` sẽ chọn `calculate(long)`. Điều này dễ gây bất ngờ nếu chỉ nhìn vào việc `10` có thể được boxing thành `Integer`.

**Nguyên tắc cốt lõi:** Java chọn overload **tại thời điểm biên dịch**, dựa trên kiểu tĩnh của biểu thức đối số và các pha xét tính áp dụng của phương thức. Java không thử tất cả chuyển đổi rồi chọn phương thức có vẻ "gần kiểu nhất"; thứ tự các pha quyết định phương thức nào được xét trước. Cơ chế này vẫn được dùng trong Java hiện đại.

## 2. Ba pha chọn phương thức

Theo *Java Language Specification* (JLS, mục 15.12.2), khi tìm phương thức có thể gọi được, trình biên dịch xử lý lần lượt:

| Pha | Cho phép để khớp tham số | Chưa cho phép |
| --- | --- | --- |
| **1. Strict invocation** | Khớp kiểu trực tiếp; mở rộng kiểu nguyên thủy (`int` → `long`); mở rộng kiểu tham chiếu (`Integer` → `Number`/`Object`) và các chuyển đổi nghiêm ngặt khác theo JLS | Boxing, unboxing và truyền đối số bằng cách trải `varargs` |
| **2. Loose invocation** | Các chuyển đổi pha 1, cộng boxing, unboxing; boxing rồi mở rộng tham chiếu; unboxing rồi mở rộng nguyên thủy | Trải `varargs` |
| **3. Variable arity** | Gọi phương thức `T...` bằng số lượng đối số thay đổi, với các chuyển đổi hợp lệ cho từng phần tử | Chỉ xét nếu cả pha 1 và 2 không có ứng viên áp dụng được |

Ngay khi một pha tìm được ít nhất một phương thức áp dụng được, Java dừng việc tìm ở các pha sau và chọn **phương thức cụ thể nhất** (*most specific*) trong các ứng viên của pha đó. Nếu không xác định được duy nhất một phương thức cụ thể nhất, lời gọi có thể lỗi biên dịch vì mơ hồ (*ambiguous*).

Vì vậy, với `int` đầu vào, **mở rộng nguyên thủy thường thắng boxing**, còn với `Integer` đầu vào, **mở rộng tham chiếu có thể thắng unboxing**. Đây là kết quả của các pha xét overload, không phải một bảng xếp hạng cứng cho mọi chuyển đổi.

> Lưu ý: một phương thức khai báo `int...` vẫn có kiểu tham số `int[]` khi được xét theo *fixed arity*. Nếu truyền nguyên một mảng `int[]`, phương thức này có thể được chọn ngay ở pha 1; chỉ việc trải các đối số riêng lẻ thành phần tử mảng mới thuộc pha 3.

## 3. Ví dụ hoàn chỉnh: dự đoán kết quả trước khi chạy

Tạo tệp `BoxingOverloadDemo.java`:

```java
public class BoxingOverloadDemo {
    static String choose(long value) {
        return "long";
    }

    static String choose(Integer value) {
        return "Integer";
    }

    static String accept(Object value) {
        return "Object";
    }

    static String accept(int value) {
        return "int";
    }

    static String log(Integer value) {
        return "Integer";
    }

    static String log(int... values) {
        return "int...";
    }

    public static void main(String[] args) {
        int primitive = 7;
        Integer wrapper = Integer.valueOf(7);

        System.out.println(choose(primitive));    // long
        System.out.println(choose(wrapper));      // Integer

        System.out.println(accept(primitive));    // int
        System.out.println(accept(wrapper));      // Object

        System.out.println(log(primitive));       // Integer
        System.out.println(log(1, 2));            // int...
        System.out.println(log(new int[] {1}));   // int...
    }
}
```

Chạy bằng `javac BoxingOverloadDemo.java`, sau đó `java BoxingOverloadDemo`. Kết quả:

```text
long
Integer
int
Object
Integer
int...
int...
```

Giải thích từng trường hợp:

| Lời gọi | Phương thức được chọn | Vì sao? |
| --- | --- | --- |
| `choose(primitive)` với `int` | `choose(long)` | `int` → `long` hợp lệ ngay pha 1; `int` → `Integer` cần pha 2 |
| `choose(wrapper)` với `Integer` | `choose(Integer)` | Khớp trực tiếp pha 1; `Integer` → `long` cần unboxing và widening ở pha 2 |
| `accept(primitive)` | `accept(int)` | Khớp trực tiếp pha 1; để gọi `accept(Object)` phải boxing rồi mở rộng tham chiếu |
| `accept(wrapper)` | `accept(Object)` | `Integer` → `Object` là widening reference ở pha 1; `accept(int)` cần unboxing ở pha 2 |
| `log(primitive)` | `log(Integer)` | Boxing để gọi phương thức một tham số ở pha 2; `log(int...)` theo dạng trải đối số phải chờ pha 3 |
| `log(1, 2)` | `log(int...)` | Không có overload hai tham số áp dụng ở pha 1 hoặc 2; dùng `varargs` ở pha 3 |
| `log(new int[] {1})` | `log(int...)` | Đối số đã là `int[]`, khớp kiểu mảng ở pha 1, không cần trải `varargs` |

**Điểm đáng nhớ:** trong `accept(wrapper)`, Java chọn `Object` dù `int` dường như biểu diễn cùng giá trị số. Quy tắc pha 1 cho phép phép mở rộng tham chiếu trước khi cân nhắc unboxing.

## 4. "Cụ thể nhất" chỉ được so sánh trong pha đã chọn

Giả sử ta có hai overload cùng áp dụng được bằng chuyển đổi tham chiếu:

```java
static String describe(Number value) {
    return "Number";
}

static String describe(Integer value) {
    return "Integer";
}

// ...
Integer count = Integer.valueOf(5);
System.out.println(describe(count));  // Integer
```

Cả hai phương thức hợp lệ ở pha 1. Trong nhóm đó, `Integer` cụ thể hơn `Number`, nên `describe(Integer)` được chọn.

Tương tự, nếu có `read(int)` và `read(long)`, lời gọi `read(5)` chọn `read(int)`: cả hai hợp lệ ở pha 1, nhưng `int` cụ thể hơn `long` theo quy tắc so sánh các phương thức.

Không thể suy từ đó rằng overload có tham số là wrapper luôn thắng, hoặc phương thức dùng ít chuyển đổi ở bất kỳ pha nào cũng thắng. **Phải tìm pha đầu tiên có ứng viên rồi mới xét độ cụ thể.**

## 5. Kiểu khai báo quan trọng hơn kiểu đối tượng lúc chạy

Xét hai overload:

```java
static String route(Object value) {
    return "Object";
}

static String route(Integer value) {
    return "Integer";
}

// ...
Object a = Integer.valueOf(10);
Integer b = Integer.valueOf(10);

System.out.println(route(a));          // Object
System.out.println(route(b));          // Integer
System.out.println(route((Integer) a)); // Integer
```

Dù `a` đang tham chiếu đến một đối tượng `Integer`, kiểu **tĩnh** của `a` là `Object`. Trình biên dịch vì thế chọn `route(Object)`. Việc ép kiểu thành `Integer` làm thay đổi kiểu tĩnh của biểu thức tại nơi gọi, nên chọn overload khác; phép ép kiểu vẫn có thể gây `ClassCastException` nếu đối tượng thực tế không tương thích.

Đừng nhầm **overloading** với **overriding**: chọn chữ ký overload là công việc lúc biên dịch; khi một phương thức đối tượng đã được chọn và có override phù hợp, cơ chế điều phối động có thể chọn phần cài đặt theo đối tượng nhận lúc chạy.

## 6. Những bẫy cần nhận biết

### 6.1. `null` có thể gây mơ hồ hoặc dẫn đến unboxing thất bại

`null` có thể truyền cho tham số tham chiếu, nhưng không thể tự unbox thành `int`:

```java
static String identify(Integer value) {
    return "Integer";
}

static String identify(Long value) {
    return "Long";
}

// identify(null);           // Lỗi biên dịch: ambiguous
identify((Integer) null);    // Chọn identify(Integer)
identify((Long) null);       // Chọn identify(Long)
```

Nếu chọn một overload yêu cầu unboxing một biến wrapper đang bằng `null`, lỗi xảy ra **khi chạy**, trước khi vào thân phương thức:

```java
static void calculate(int value) {
    System.out.println("int");
}

static void calculate(long value) {
    System.out.println("long");
}

// ...
Integer missing = null;
calculate(missing); // Chọn calculate(int), nhưng ném NullPointerException
```

Vì không có overload nhận tham chiếu, cả hai ứng viên cần pha 2; `calculate(int)` cụ thể hơn. Việc unbox `missing` từ `null` gây `NullPointerException`. Nếu thêm một overload `calculate(Object)`, phương thức đó lại có thể được chọn ở pha 1 và tránh bước unboxing trong lời gọi này.

### 6.2. Không tự kết hợp mọi phép chuyển đổi

Không có quy tắc tự động `int` → `long` → `Long` để khớp tham số `Long` trong lời gọi phương thức. Tương tự, không tự unbox `Integer` thành `int` rồi widening thành `long` và boxing lại thành `Long`:

```java
static void onlyLong(Long value) {
    System.out.println(value);
}

// onlyLong(1);                   // Lỗi biên dịch: int không tự thành Long
// onlyLong(Integer.valueOf(1));  // Lỗi biên dịch: Integer không tự thành Long

onlyLong(1L);                     // Hợp lệ: long -> Long
onlyLong(Long.valueOf(1L));       // Hợp lệ: Long -> Long
```

Chuỗi hợp lệ thường gặp là **boxing rồi widening reference** (`int` → `Integer` → `Number`) hoặc **unboxing rồi widening primitive** (`Integer` → `int` → `long`).

Cũng không nên áp dụng nhầm quy tắc của *assignment context* cho lời gọi phương thức. Ví dụ, `Byte b = 1;` có thể hợp lệ nhờ quy tắc hằng số trong phép gán, nhưng lời gọi `onlyByte(1)` với phương thức chỉ nhận `Byte` không tự thực hiện `int` → `byte` → `Byte`.

### 6.3. `varargs` và `null` tạo trường hợp khó đọc

Với hai overload `log(Integer)` và `log(int...)` ở ví dụ đầu:

```java
log(1);                // Chọn log(Integer) (pha 2)
log();                 // Chọn log(int...) (pha 3)
// log(null);          // Lỗi biên dịch: Integer và int[] đều nhận null
log((Integer) null);   // Chọn log(Integer)
log((int[]) null);     // Chọn log(int...) theo dạng mảng (pha 1)
```

Ở `log(null)`, phương thức `log(int...)` được xem như `log(int[])` trong phép xét fixed arity. `Integer` và `int[]` là hai kiểu tham chiếu không có quan hệ cụ thể hơn nhau, nên lời gọi mơ hồ. Việc ép kiểu giúp trình biên dịch chọn chữ ký, nhưng truyền mảng `null` vào thân `log(int...)` vẫn đòi hỏi xử lý null nếu code định truy cập mảng.

### 6.4. Thêm một overload có thể làm đổi hành vi của lời gọi có sẵn

Giả sử ban đầu API chỉ cung cấp `format(Object)` và gọi `format(Integer.valueOf(9))` trả về cách định dạng chung. Nếu thư viện bổ sung `format(Integer)`, cùng lời gọi đó khi được **biên dịch lại** có thể chọn phương thức mới vì `Integer` cụ thể hơn `Object` ở pha 1. Vì vậy, việc thêm overload là thay đổi API cần xem xét ở các nơi gọi, kể cả khi không sửa tên hoặc tham số của những phương thức cũ.

## 7. Cách áp dụng khi thiết kế API Java hiện đại

1. **Ưu tiên chữ ký rõ nghĩa.** Tránh tạo những overload chỉ khác nhau ở `int`/`Integer` hay `Object`/`int` nếu người gọi khó dự đoán phương thức nào chạy. Có thể dùng tên riêng để thể hiện ý nghĩa của từng thao tác.
2. **Quy định rõ giá trị `null`.** Wrapper cho phép null, primitive thì không. Kiểm tra null trước khi unbox nếu null là dữ liệu có thể xuất hiện.
3. **Không dựa vào ép kiểu để chữa thiết kế khó hiểu.** Ép kiểu tại nơi gọi hữu ích khi cần chủ động chọn overload, nhưng API dễ sử dụng hơn khi tránh các chữ ký gây mơ hồ.
4. **Cẩn thận khi thêm overload vào thư viện dùng chung.** Kiểm tra lại các lời gọi có đối số là wrapper, primitive, `null`, mảng và `varargs`; kết quả phân giải có thể thay đổi sau khi biên dịch lại.
5. **Đọc kiểu khai báo, không suy từ giá trị lúc chạy.** Khi phân tích bug, xác định kiểu tĩnh của từng đối số và viết ra pha đầu tiên có phương thức áp dụng được.

Một quy trình rà soát nhanh khi gặp lời gọi khó đoán: ghi các chữ ký overload → ghi kiểu tĩnh của từng đối số → xét các ứng viên pha 1 → nếu rỗng thì xét pha 2 → nếu vẫn rỗng mới xét pha 3 → trong pha được chọn, tìm phương thức cụ thể nhất hoặc xác định tính mơ hồ.

## 8. Tự kiểm tra

Cho chương trình:

```java
public class Quiz {
    static String m(long value) { return "long"; }
    static String m(Integer value) { return "Integer"; }
    static String m(Object value) { return "Object"; }

    public static void main(String[] args) {
        Integer a = Integer.valueOf(3);
        Object b = a;

        System.out.println(m(3));
        System.out.println(m(a));
        System.out.println(m(b));
        System.out.println(m(null));
    }
}
```

**Dự đoán bốn dòng kết quả trước khi xem đáp án.**

**Đáp án và giải thích:**

```text
long
Integer
Object
Integer
```

- `m(3)`: `int` → `long` ở pha 1; boxing thành `Integer` nằm ở pha 2.
- `m(a)`: `Integer` khớp trực tiếp và cụ thể hơn `Object` ở pha 1.
- `m(b)`: kiểu tĩnh của `b` là `Object` nên chọn `m(Object)`.
- `m(null)`: `null` không khớp `long`; trong các overload tham chiếu, `Integer` cụ thể hơn `Object`.

## 9. Tài liệu chuẩn để đối chiếu

- [JLS 15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-15.html#jls-15.12.2): ba pha applicability và quy tắc chọn phương thức cụ thể nhất.
- [JLS 5.3 — Invocation Contexts](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.3): các chuyển đổi có thể xảy ra khi truyền đối số.
- [JLS 5.1.7 — Boxing Conversion](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.1.7) và [JLS 5.1.8 — Unboxing Conversion](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-5.html#jls-5.1.8): cơ chế boxing/unboxing.

Các quy tắc trình bày ở đây xuất hiện từ Java 5 và tiếp tục có ý nghĩa khi đọc, bảo trì và thiết kế mã Java ngày nay.
