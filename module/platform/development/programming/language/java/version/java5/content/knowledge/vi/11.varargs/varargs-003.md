# Cơ chế đóng gói đối số thành mảng

## 1. Varargs giúp cú pháp linh hoạt, nhưng tham số thực chất vẫn là mảng

Java 5 đưa vào *variable arity parameters*, thường gọi là **varargs**, với cú pháp `T...`. Một phương thức có thể nhận số lượng đối số linh hoạt như `printTags("java")`, `printTags("java", "api")` hay `printTags()`, nhưng bên trong phương thức, tham số `T...` **được sử dụng như một mảng `T[]`**. Khi lời gọi sử dụng dạng varargs, trình biên dịch chuẩn bị một mảng để chứa các đối số rồi truyền mảng đó cho phương thức.

Đây là kiến thức nền tảng của module `JAVA_VERSION_JAVA5` vì varargs vẫn xuất hiện trong API Java hiện đại, từ các phương thức định dạng chuỗi đến các hàm tiện ích nhận nhiều giá trị. Hiểu đúng cơ chế tạo mảng, việc truyền mảng có sẵn và khả năng chia sẻ tham chiếu giúp viết API nhất quán với collections, generics, boxing và các quy tắc an toàn dữ liệu.

Sau bài học, bạn có thể:

- Diễn giải cách `T...` trở thành `T[]` trong phần thân phương thức và ở mức lời gọi.
- Phân biệt **trình biên dịch tạo mảng mới** với **truyền nguyên mảng đã có**.
- Xử lý đúng lời gọi không đối số, đối số `null` và mảng `null`.
- Giải thích vì sao mảng có sẵn có thể bị sửa khi phương thức varargs thay đổi phần tử.
- Nhận diện chi phí mảng tạm, boxing/unboxing và rủi ro của generic varargs.

## 2. Cú pháp `T...` và quy tắc khai báo

~~~java
public final class Tags {
    public static void printTags(String prefix, String... tags) {
        System.out.println(prefix + ": " + tags.length + " tags");
        for (String tag : tags) {
            System.out.println(tag);
        }
    }

    public static void main(String[] args) {
        printTags("none");                   // 0 phần tử
        printTags("one", "api");             // 1 phần tử
        printTags("many", "api", "java");     // 2 phần tử
        printTags("array", new String[]{"a", "b"}); // Truyền mảng có sẵn
    }
}
~~~

`String... tags` được khai báo trong danh sách tham số như một tham số, còn khi sử dụng bên trong phương thức, `tags` là `String[]`. Vì vậy có thể dùng `tags.length`, truy cập `tags[i]` và lặp bằng `for-each`. Không có một kiểu dữ liệu runtime đặc biệt tên là “varargs list”.

Những ràng buộc cú pháp quan trọng:

1. Một phương thức được phép có **tối đa một** tham số varargs.
2. Tham số varargs **phải đứng cuối** danh sách tham số; các tham số bắt buộc đứng trước nó.
3. Số đối số ứng với phần varargs có thể bằng **0 hoặc nhiều hơn**.
4. Kiểu phần tử có thể là primitive (`int...`), kiểu tham chiếu (`String...`), mảng (`String[]...`) hoặc một kiểu generic phù hợp với những quy tắc của Java.
5. `String...` và `String[]` tương ứng cùng dạng tham số mảng ở mức chữ ký phương thức; **không thể** khai báo hai overload chỉ khác `...` và `[]`.

Ví dụ `send(String topic, String... messages)` yêu cầu ít nhất một đối số `topic`, nhưng cho phép không có `messages`. Khác với một số ngôn ngữ khác, varargs Java là cơ chế dựa trên **mảng**, không tự động chuyển thành `List` hoặc collection.

## 3. Trình biên dịch đóng gói đối số như thế nào?

Xét phương thức:

~~~java
static int sum(int... numbers) {
    int total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}
~~~

Ở cấp độ ngữ nghĩa lời gọi, các lời gọi **dạng variable arity** dưới đây tương đương với việc truyền một mảng:

| Cú pháp gọi | Hình dung việc đóng gói tại điểm gọi |
| --- | --- |
| `sum()` | `sum(new int[0])` |
| `sum(4)` | `sum(new int[]{4})` |
| `sum(4, 7, 9)` | `sum(new int[]{4, 7, 9})` |
| `sum(new int[]{4, 7})` | Truyền trực tiếp mảng `int[]` đã tạo, không phải bọc vào mảng khác |
| `int[] input = {4, 7}; sum(input)` | Truyền tham chiếu mảng `input`, không cần đóng gói lại |

Các dòng bên phải dùng để **giải thích quy tắc biến đổi**, không phải yêu cầu mọi phiên bản JVM luôn cấp phát một đối tượng mảng vật lý: trình biên dịch/JIT có thể tối ưu cấp phát khi chứng minh được an toàn. Về mặt lập trình, lời gọi varargs có ngữ nghĩa truyền mảng; mã không nên dựa vào dự đoán tối ưu hóa để xác định tính đúng đắn.

Sơ đồ:

~~~text
sum(4, 7, 9)
    |
    | lời gọi variable arity
    v
new int[]{4, 7, 9}
    |
    | truyền tham chiếu mảng
    v
sum(int[] numbers)
    |
    +--> numbers.length == 3
    +--> numbers[0] == 4
    +--> numbers[1] == 7
    +--> numbers[2] == 9
~~~

Có hai ý quan trọng:

- **Đóng gói diễn ra ở phía gọi**, khi cần chuyển danh sách đối số rời rạc thành mảng; nó không được thực hiện lại mỗi khi phương thức đọc `numbers`.
- Phương thức nhận một `int[]` thực sự. Nếu người gọi đã có đúng mảng phù hợp, Java có thể gọi theo dạng **fixed arity** và chuyển trực tiếp tham chiếu mảng đó.

Varargs chỉ là một dạng cú pháp cho phép gọi linh hoạt hơn; nó không thay đổi cách một phương thức Java sử dụng mảng ở bên trong.

## 4. Hai đường gọi khác nhau: đối số rời và mảng có sẵn

Đây là điểm dễ gây lỗi nhất khi viết phương thức có khả năng sửa nội dung mảng.

~~~java
public final class ArraySharingDemo {
    static void setFirstToZero(int... numbers) {
        if (numbers.length > 0) {
            numbers[0] = 0;
        }
    }

    public static void main(String[] args) {
        setFirstToZero(5, 6);       // Mảng cho lời gọi này do Java đóng gói
        int[] source = {5, 6};
        setFirstToZero(source);     // Nhận trực tiếp chính mảng source
        System.out.println(source[0]); // 0: phương thức đã sửa mảng của caller
    }
}
~~~

Đối với `setFirstToZero(5, 6)`, mảng được chuẩn bị cho lời gọi dạng varargs. Người gọi không giữ một tham chiếu mảng riêng để quan sát thay đổi. Đối với `setFirstToZero(source)`, phương thức nhận chính tham chiếu `source`, nên thao tác `numbers[0] = 0` sửa mảng mà người gọi đang sở hữu.

Sự khác biệt này ảnh hưởng trực tiếp đến hợp đồng API:

| Hành vi | Hệ quả |
| --- | --- |
| Chỉ đọc mảng varargs trong phương thức | Thường dễ dự đoán nhất; không làm thay đổi đối số mảng của caller |
| Ghi phần tử mảng | Có thể làm thay đổi mảng mà caller truyền trực tiếp |
| Lưu giữ tham chiếu varargs để dùng về sau | Có thể quan sát thay đổi sau này của caller và khiến trạng thái bên trong bị sửa ngoài ý muốn |
| Trả nguyên tham chiếu varargs cho bên ngoài | Bên nhận có thể sửa nội dung mảng; bên khác chia sẻ mảng sẽ nhìn thấy thay đổi |
| Sao chép mảng khi cần sở hữu độc lập | Giảm nguy cơ chia sẻ nội dung không chủ ý |

Nếu API cần lưu trữ các phần tử lâu dài hoặc thay đổi chúng mà không ảnh hưởng đến người gọi, cân nhắc **defensive copy**:

~~~java
import java.util.Arrays;
import java.util.Objects;

public final class TagConfig {
    private final String[] tags;

    public TagConfig(String... tags) {
        Objects.requireNonNull(tags, "tags must not be null");
        this.tags = Arrays.copyOf(tags, tags.length);
    }

    public String[] tags() {
        return Arrays.copyOf(tags, tags.length);
    }
}
~~~

Ở đây sao chép bảo vệ cấu trúc mảng, nhưng chỉ là **shallow copy**: phần tử tham chiếu vẫn chỉ tới cùng đối tượng. Với `String` bất biến điều đó thường ổn; nếu phần tử là đối tượng có thể sửa đổi, phải xem xét sâu hơn hợp đồng sở hữu và tính bất biến.

## 5. Không đối số, một `null` và mảng `null` là ba trường hợp khác nhau

Với varargs kiểu tham chiếu như `String...`, các lời gọi dưới đây có thể mang ý nghĩa hoàn toàn khác:

~~~java
public final class NullVarargsDemo {
    static void inspect(String... values) {
        if (values == null) {
            System.out.println("Null array");
        } else {
            System.out.println("Array length: " + values.length);
        }
    }

    public static void main(String[] args) {
        inspect();                  // Array length: 0
        inspect((String) null);     // Array length: 1 (phần tử duy nhất là null)
        inspect((String[]) null);   // Null array
    }
}
~~~

- `inspect()`: lời gọi không truyền phần tử nào, Java đóng gói thành mảng rỗng; tham số `values` **không phải `null`**.
- `inspect((String) null)`: một đối số có kiểu `String`, được đóng gói thành mảng `String[]` chứa **một phần tử `null`**.
- `inspect((String[]) null)`: đối số là chính một tham chiếu mảng `null`, được chuyển thẳng đến phương thức.

Đặc biệt, `inspect(null)` không ép kiểu có thể được trình biên dịch hiểu là lời gọi fixed arity với mảng `String[]` bằng `null`, đồng thời có cảnh báo vì cú pháp dễ gây nhầm. Vì vậy, **ép kiểu rõ ràng** khi cố ý truyền `null` cho một phần tử hoặc cho toàn bộ mảng. Tất nhiên, một API có thể chủ động quy định không nhận mảng `null` và kiểm tra bằng `Objects.requireNonNull`.

Chú ý thêm: `inspect((String) null)` không bảo đảm mọi phần tử trong mảng đều khác `null`. Nếu hợp đồng không cho phép phần tử `null`, phương thức vẫn cần kiểm tra từng phần tử trước khi sử dụng.

## 6. Truyền mảng con của một kiểu tham chiếu và trường hợp primitive

Varargs với kiểu tham chiếu có một chi tiết quan trọng: **mảng là đối tượng và có quy tắc kiểu riêng**. Ví dụ, `String[]` là một dạng `Object[]`, còn `int[]` không phải `Object[]` (dù bản thân `int[]` vẫn là một `Object`).

~~~java
public final class ObjectVarargsDemo {
    static void inspect(Object... items) {
        System.out.println("length = " + items.length);
    }

    public static void main(String[] args) {
        String[] strings = {"a", "b"};
        int[] ints = {1, 2};

        inspect(strings);           // length = 2: String[] dùng trực tiếp như Object[]
        inspect((Object) strings);  // length = 1: một phần tử là String[]
        inspect(ints);              // length = 1: một phần tử là int[]
    }
}
~~~

Với `inspect(strings)`, trình biên dịch có thể cảnh báo lời gọi varargs gây nhầm nếu tham số được khai báo `Object...`; điều này không thay đổi việc `String[]` tương thích `Object[]` và được truyền như mảng varargs. Nếu **muốn xử lý toàn bộ mảng như đúng một phần tử**, dùng `inspect((Object) strings)` hoặc `inspect(new Object[]{strings})`.

Nếu `inspect(Object... items)` thử gán một phần tử `Integer` vào mảng vốn thực sự là `String[]`, JVM có thể ném `ArrayStoreException`. Đó là quy tắc kiểm tra kiểu mảng ở runtime; varargs không loại bỏ nó.

Trường hợp liên quan đến collections:

~~~java
import java.util.Arrays;
import java.util.List;

List<String> words = Arrays.asList("a", "b");
List<int[]> oneArray = Arrays.asList(new int[]{1, 2});
~~~

`Arrays.asList` nhận `T...`. Với hai chuỗi, đối số được đóng gói thành mảng các `String`. Với `int[]`, toàn bộ mảng primitive là một đối tượng phần tử của danh sách, nên kết quả có một phần tử kiểu `int[]`. Đừng nhầm `int[]` tự chuyển thành `Integer[]`: Java **không** tự boxing toàn bộ mảng primitive sang mảng wrapper.

## 7. Varargs, boxing và overload resolution

Các đối số cũng phải tuân thủ quy tắc chuyển đổi kiểu của Java. Với `int...`, những lời gọi như `add(1, 2)` có thể đóng gói các số nguyên vào `int[]`, không đòi hỏi tạo `Integer` cho từng phần tử. Với `Integer...` hoặc `Object...`, truyền primitive có thể dẫn đến **boxing** trước khi đưa phần tử vào mảng tham chiếu.

~~~java
static void addAll(int... values) { /* đọc int[] */ }
static void collect(Integer... values) { /* đọc Integer[] */ }
static void report(Object... values) { /* đọc Object[] */ }

// Bên trong phương thức bất kỳ:
addAll(1, 2, 3);    // Thành int[] cho lời gọi varargs
collect(1, 2, 3);   // Boxing int thành Integer, rồi đưa vào Integer[]
report(1, true);    // Boxing thành Integer và Boolean trong Object[]
~~~

Đừng coi `...` là cơ chế “tự hiểu mọi mảng”: `addAll(ints)` có thể nhận `int[]` trực tiếp, nhưng `collect(ints)` không nhận trực tiếp `int[]` nếu `ints` có kiểu `int[]`, vì `int[]` không chuyển thành `Integer[]`.

**Chọn overload:** Một lời gọi trước hết được xét khả năng áp dụng theo dạng phương thức thông thường (fixed arity); chỉ khi cần mới xét phương thức varargs ở pha variable arity. Vì thế việc thêm overload có thể thay đổi phương thức được gọi:

~~~java
public final class OverloadDemo {
    static void emit(Object item) {
        System.out.println("one object");
    }

    static void emit(Object... items) {
        System.out.println("varargs array");
    }

    public static void main(String[] args) {
        emit("x");                   // one object
        emit("x", "y");              // varargs array
        emit(new Object[]{"x"});    // varargs array (đối số Object[] có sẵn)
    }
}
~~~

`emit("x")` tìm được overload `emit(Object)` trong pha fixed arity, còn `emit("x", "y")` cần phương thức nhận nhiều đối số. Do đó, khi thiết kế API công khai, cân nhắc các overload có thể gây nhầm và tránh phụ thuộc vào một giả định rằng “có `...` thì Java luôn chọn phương thức đó”.

## 8. Varargs với generic: cảnh giác mảng kiểu không thể kiểm tra đầy đủ

Một tham số như `List<String>... groups` có kiểu mảng `List<String>[]` trong phần thân hàm. Nhưng thông tin tham số hóa của generic bị *type erasure*, nên mảng generic này có thể gây **heap pollution** nếu chương trình ghi vào nó các giá trị không đúng kiểu.

Ví dụ minh họa một phương thức **không an toàn**:

~~~java
import java.util.List;

static void unsafe(List<String>... groups) {
    Object[] array = groups;            // Mảng có tính hiệp biến
    array[0] = List.of(123);            // Ghi List<Integer> vào vị trí mảng
    String value = groups[0].get(0);    // Có thể ném ClassCastException
}
~~~

Ví dụ dùng `List.of` của Java 9 trở đi để minh họa tình huống còn thực tế trong Java hiện đại. Mảng chỉ kiểm tra kiểu `List[]` ở runtime, không xác minh được phần tử của `List` là `String`; vì vậy phương thức có thể gây `ClassCastException`. Trình biên dịch thường cảnh báo khi khai báo hoặc gọi generic varargs nếu không chứng minh được an toàn.

Nếu phương thức **chỉ đọc** các danh sách được truyền vào, không ghi giá trị không đúng kiểu và không làm rò rỉ mảng varargs ra nơi có thể sửa, có thể thiết kế theo hướng an toàn:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class Lists {
    @SafeVarargs
    public static <T> List<T> concatenate(List<? extends T>... groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }
}
~~~

`@SafeVarargs` là một **cam kết về sự an toàn của phần thân phương thức**, không phải cơ chế tự làm phương thức an toàn. Có thể dùng trên static, final và constructor thích hợp; Java 9 trở đi cũng cho phép trên private instance method. Không dùng annotation này để che cảnh báo nếu phương thức ghi vào mảng generic, trả lại mảng để bên khác sửa hoặc chuyển tiếp mảng đến nơi có thể gây heap pollution.

Nếu API đã có sẵn một collection, sử dụng `Collection<T>` hoặc `List<T>` trực tiếp có thể rõ hơn so với chuyển qua một mảng varargs generic.

## 9. Chi phí, lựa chọn API và hợp đồng phòng vệ

Chi phí varargs đến từ cả **mảng chứa các phần tử** và có thể từ **boxing/đối tượng thành phần**; sự khác biệt phụ thuộc kiểu phần tử và loại lời gọi.

| Tình huống | Điều cần cân nhắc |
| --- | --- |
| `sum(int... values)` với một số `int` rời rạc | Có mảng `int[]` cho lời gọi variable arity; không cần boxing từng số |
| `log(Object... args)` với số/boolean primitive | Có mảng `Object[]`, mỗi primitive có thể boxing trước khi đưa vào |
| Truyền sẵn `int[]` cho `sum(int...)` | Truyền trực tiếp mảng có sẵn; lưu ý chia sẻ tham chiếu |
| Gọi varargs trong vòng lặp rất nóng | Mảng tạm hoặc boxing có thể tốn chi phí; đo bằng profiler/benchmark trước khi tối ưu |
| Phương thức giữ tham chiếu varargs | Cần kiểm soát quyền sở hữu và sao chép nếu hợp đồng đòi hỏi |
| API có số lượng phần tử lớn hoặc dùng lại nhiều lần | Cân nhắc nhận `List<T>`/`Collection<T>` hoặc mảng tường minh thay cho tiện ích varargs |

JIT có thể loại bỏ một số cấp phát nếu chứng minh không có quan sát ảnh hưởng đến kết quả; vì thế đừng khẳng định mọi lời gọi varargs đều cấp phát mảng mới vật lý. Khi tối ưu một API thường xuyên được gọi, nên **đo chi phí thực** trước khi chuyển thiết kế.

Đối với method varargs công khai, hãy công bố ba điều trong hợp đồng:

1. **Mảng `null` có hợp lệ không?** Ví dụ từ chối bằng `Objects.requireNonNull(values)`.
2. **Phần tử `null` có hợp lệ không?** Nếu không, kiểm tra từng phần tử.
3. **Phương thức có sửa hoặc lưu giữ mảng không?** Nếu không, nên giữ hành vi chỉ đọc và không để tham chiếu thoát ra; nếu có, giải thích hoặc sao chép một cách rõ ràng.

Ví dụ API chỉ đọc, từ chối `null` đúng chỗ:

~~~java
import java.util.Objects;

public final class MessageJoiner {
    public static String join(String separator, String... parts) {
        Objects.requireNonNull(separator, "separator");
        Objects.requireNonNull(parts, "parts");

        StringBuilder builder = new StringBuilder();
        for (int i = 0; i < parts.length; i++) {
            String part = Objects.requireNonNull(parts[i], "part");
            if (i > 0) {
                builder.append(separator);
            }
            builder.append(part);
        }
        return builder.toString();
    }

    public static void main(String[] args) {
        System.out.println(join("/"));               // ""
        System.out.println(join("/", "api", "java")); // "api/java"
    }
}
~~~

Các phương thức Java như `String.format(...)` cũng sử dụng varargs. Sự tiện lợi khi gọi `format("%s=%d", "count", 3)` dựa trên mảng đối số tham chiếu và boxing phù hợp; tính đúng đắn của định dạng còn phụ thuộc quy tắc riêng của phương thức nhận.

## 10. Bài tập quan sát cách đóng gói

Cho đoạn mã độc lập sau:

~~~java
public final class VarargsQuestions {
    static void inspect(Object... args) {
        if (args == null) {
            System.out.println("null-array");
        } else {
            System.out.println(args.length);
        }
    }

    public static void main(String[] args) {
        inspect();
        inspect(1, 2, 3);
        inspect(new String[]{"a", "b"});
        inspect((Object) new String[]{"a", "b"});
        inspect((Object[]) null);
        inspect((Object) null);
    }
}
~~~

Dự đoán kết quả từng dòng, giải thích phần nào là **mảng varargs**, phần nào là **một phần tử có kiểu mảng**, phần nào là **mảng `null`**, rồi xác định nơi boxing `int` diễn ra.

### Gợi ý tự kiểm tra

- `inspect()` in `0`: không đối số → mảng rỗng.
- `inspect(1, 2, 3)` in `3`: ba số được boxing thành `Integer` rồi đưa vào `Object[]`.
- `inspect(new String[]{"a", "b"})` in `2`: `String[]` tương thích `Object[]` nên truyền trực tiếp như mảng varargs.
- `inspect((Object) new String[]{"a", "b"})` in `1`: ép kiểu về `Object` khiến cả mảng trở thành một phần tử của `Object[]`.
- `inspect((Object[]) null)` in `null-array`: toàn bộ mảng là `null`.
- `inspect((Object) null)` in `1`: chỉ có một phần tử `null`.

## 11. Ghi nhớ khi thiết kế chương trình

`T...` giúp người gọi truyền linh hoạt các đối số, nhưng ở phía phương thức vẫn là `T[]`. Với đối số rời rạc, Java thực hiện đóng gói thành mảng ở lời gọi variable arity; với mảng tương thích đã có, mảng thường được truyền nguyên tham chiếu. Chính sự khác biệt này làm xuất hiện các lỗi về `null`, chia sẻ/mutation mảng, overload, boxing và generic varargs. Thiết kế API rõ hợp đồng, đọc mảng một cách an toàn và chỉ tối ưu mảng tạm khi có dữ liệu đo đạc là cách áp dụng cơ chế varargs phù hợp với Java hiện đại.
