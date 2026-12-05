# Truyền một mảng có sẵn vào phương thức varargs

**Varargs** (*variable arguments*) cho phép phương thức Java nhận số lượng đối số thay đổi thông qua cú pháp `Type... name`. Tính năng này được giới thiệu từ Java 5 và vẫn được sử dụng trong Java hiện đại, chẳng hạn ở các API định dạng chuỗi, ghi log, xử lý tập hợp và những phương thức tiện ích. Một điểm đặc biệt quan trọng là: **có thể truyền trực tiếp một mảng đã tồn tại vào tham số varargs cùng kiểu**. Khi đó phương thức nhận chính mảng ấy, nên cần hiểu rõ cách truyền tham chiếu, dữ liệu có thể bị sửa, việc xử lý `null` và khác biệt giữa mảng nguyên thủy với mảng đối tượng.

Bài thuộc chương **Varargs** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào kiến thức nền tảng vẫn đúng trong Java hiện đại, với ví dụ có thể viết bằng Java 5. Mục tiêu là biết khi nào truyền mảng trực tiếp, khi nào phải sao chép mảng và cách tránh lỗi khi một phương thức varargs được gọi từ mã có sẵn mảng.

## 1. Cú pháp varargs và dạng mảng thực tế

Định nghĩa phương thức:

~~~java
static void printNames(String... names) {
    for (String name : names) {
        System.out.println(name);
    }
}
~~~

Có thể gọi theo ba cách:

~~~java
printNames("An", "Bình", "Chi"); // Truyền ba đối số riêng lẻ
printNames();                    // Không truyền phần tử nào

String[] existing = {"Dung", "Hà"};
printNames(existing);            // Truyền một mảng đã tồn tại
~~~

Trong thân phương thức, `names` **là một biến kiểu `String[]`**, không phải một kiểu collection mới. Có thể dùng `names.length`, `names[i]`, vòng lặp `for-each` và các thao tác mảng thông thường.

Về chữ ký ở mức tham số, khai báo `String... names` tương ứng với `String[] names`. Cú pháp dấu ba chấm chủ yếu làm cho **nơi gọi** có thể liệt kê nhiều đối số riêng lẻ; nó không thay đổi bản chất của dữ liệu trong phương thức.

~~~java
static int count(String... values) {
    return values.length;
}
~~~

Kết quả:

| Lời gọi | Đối tượng mà `values` biểu diễn | `count` trả về |
|---|---|---:|
| `count()` | Một mảng `String[]` rỗng do lời gọi varargs tạo | `0` |
| `count("A")` | Mảng một phần tử | `1` |
| `count("A", "B")` | Mảng hai phần tử | `2` |
| `count(new String[]{"A", "B"})` | Mảng được truyền trực tiếp | `2` |
| `count(existing)` với `existing` là `String[]` hai phần tử | Chính mảng `existing` | `2` |

**Quy tắc khai báo:** mỗi phương thức chỉ có tối đa một tham số varargs và tham số này phải đứng cuối danh sách tham số.

~~~java
static void write(String prefix, String... messages) {
    for (String message : messages) {
        System.out.println(prefix + ": " + message);
    }
}

String[] batch = {"Bắt đầu", "Hoàn tất"};
write("INFO", batch); // Hợp lệ: mảng được truyền vào tham số cuối
~~~

Không thể khai báo `void write(String... messages, int level)` hoặc hai tham số varargs cùng lúc.

## 2. Mảng có sẵn được truyền trực tiếp, không tự tạo bản sao

Giả sử ta đã có mảng từ một bộ phận khác của ứng dụng:

~~~java
static void inspect(String... values) {
    System.out.println(values.length);
    System.out.println(values[0]);
}

String[] names = {"Minh", "Lan", "Tuấn"};
inspect(names);
~~~

Khi dùng `inspect(names)`, Java xem đây là lời gọi hợp lệ với **tham số mảng**: đối số `names` đã có đúng kiểu `String[]` mà tham số varargs cần. Java **không tự sao chép** mảng `names`.

Có thể chứng minh bằng so sánh danh tính tham chiếu:

~~~java
static boolean isSameArray(String[] original, String... received) {
    return original == received;
}

String[] names = {"Minh", "Lan"};

System.out.println(isSameArray(names, names)); // true
~~~

Hai tham số của `isSameArray` ở ví dụ này cùng tham chiếu đến một mảng. Biểu thức `original == received` kiểm tra danh tính mảng, phù hợp với mục đích minh họa.

Ngược lại, khi truyền các đối số riêng lẻ như `inspect("Minh", "Lan")`, trình biên dịch xử lý lời gọi varargs bằng cách đóng gói các phần tử vào một mảng thích hợp để đưa cho phương thức.

~~~mermaid
flowchart TD
    A["Có sẵn String[] names"] --> B["inspect(names)"]
    B --> C["Tham số values nhận cùng tham chiếu mảng"]
    D["Các đối số: A, B"] --> E["inspect(\"A\", \"B\")"]
    E --> F["Đóng gói đối số thành String[]"]
    F --> G["Tham số values nhận mảng mới"]
~~~

Sự khác nhau này quan trọng nếu thân phương thức sửa nội dung mảng, lưu tham chiếu để dùng về sau hoặc truyền tiếp mảng cho API khác.

## 3. Sửa phần tử trong phương thức có thể làm thay đổi mảng của bên gọi

Vì hai phía chia sẻ cùng mảng, sửa một **phần tử** trong phương thức có thể được quan sát từ bên gọi:

~~~java
public class VarargsArrayIdentityDemo {
    static void replaceFirst(String... values) {
        if (values.length > 0) {
            values[0] = "Đã thay";
        }
    }

    public static void main(String[] args) {
        String[] original = {"Ban đầu", "Giữ nguyên"};

        replaceFirst(original);

        System.out.println(original[0]); // Đã thay
        System.out.println(original[1]); // Giữ nguyên
    }
}
~~~

Đây là tác động trên **mảng của bên gọi**, không phải đặc tính đặc biệt của varargs. Bất kỳ phương thức nào nhận `String[]` rồi thay đổi phần tử đều có thể gây hiện tượng tương tự.

Tuy nhiên, **gán lại biến tham số** không thay thế mảng mà caller đang giữ:

~~~java
static void reassign(String... values) {
    values = new String[] {"Mảng mới"};
    values[0] = "Nội dung khác";
}

String[] original = {"Mảng ban đầu"};
reassign(original);

System.out.println(original[0]); // Mảng ban đầu
~~~

Java truyền **giá trị tham chiếu** vào tham số phương thức: caller và callee ban đầu cùng trỏ tới đối tượng mảng, nhưng việc callee gán `values = ...` chỉ đổi biến cục bộ của callee.

| Thao tác bên trong phương thức | Ảnh hưởng đến mảng ban đầu? |
|---|---|
| `values[0] = "X"` | Có, nếu `values` vẫn trỏ đến mảng của caller |
| `values = new String[]{"X"}` | Không đổi biến hoặc mảng mà caller giữ |
| `values[0].length()` | Chỉ đọc; không sửa phần tử |
| `Arrays.sort(values)` | Có, nếu sắp xếp trực tiếp mảng được truyền vào |
| `String[] copy = values.clone()` rồi sửa `copy[0]` | Không sửa phần tử trong mảng gốc |

Khi thiết kế API, nên giữ nguyên dữ liệu đầu vào trừ khi hợp đồng phương thức nói rõ sẽ sửa mảng.

## 4. Chủ động sao chép mảng khi cần độc lập dữ liệu

Nếu phương thức được phép thay đổi mảng nhưng bên gọi cần giữ dữ liệu gốc, có thể sao chép trước khi truyền:

~~~java
static void upperCaseFirst(String... values) {
    if (values.length > 0 && values[0] != null) {
        values[0] = values[0].toUpperCase();
    }
}

String[] input = {"java", "varargs"};

upperCaseFirst(input.clone());

System.out.println(input[0]); // java
~~~

`clone()` trên mảng tạo một mảng mới **cùng kiểu và cùng số phần tử**. Đây là phép sao chép nông (*shallow copy*): các phần tử kiểu tham chiếu vẫn trỏ tới những đối tượng ban đầu. Trong ví dụ dùng `String`, mỗi chuỗi bất biến nên cách sao chép này đủ để ngăn việc thay thế phần tử ở mảng gốc.

Cũng có thể để **phương thức nhận mảng** tự bảo vệ dữ liệu:

~~~java
static void normalize(String... input) {
    if (input == null) {
        throw new IllegalArgumentException("Mảng không được null");
    }

    String[] workingCopy = input.clone();

    for (int i = 0; i < workingCopy.length; i++) {
        if (workingCopy[i] != null) {
            workingCopy[i] = workingCopy[i].trim();
        }
    }

    // Xử lý tiếp trên workingCopy, không sửa input.
}
~~~

Khi phương thức giữ mảng làm trạng thái lâu dài, ví dụ trong constructor của một lớp, nên cân nhắc sao chép ngay lúc nhận và sao chép khi trả dữ liệu ra ngoài để tránh người gọi thay đổi dữ liệu sau khi cấu hình đã được lưu.

> **Phạm vi của sao chép nông:** nếu mảng chứa các đối tượng có thể thay đổi, sao chép mảng không sao chép sâu từng đối tượng. Hai mảng vẫn có thể trỏ tới cùng một đối tượng bên trong. Chỉ dùng `clone()` như một biện pháp cách ly đầy đủ khi phần tử bất biến hoặc hợp đồng cho phép chia sẻ phần tử.

## 5. Mảng rỗng khác mảng `null`

Varargs cho phép gọi không có đối số:

~~~java
static int size(String... values) {
    return values.length;
}

System.out.println(size());               // 0
System.out.println(size(new String[0]));  // 0
~~~

Cả hai lời gọi đều đưa đến **một mảng rỗng hợp lệ** trong phương thức. Khác với chúng, một tham chiếu mảng `null` không có `length`:

~~~java
String[] missing = null;

// size(missing); // NullPointerException trong size() khi đọc values.length
~~~

Đối với lời gọi literal `null`, Java phân biệt hai cách diễn giải:

~~~java
static void describe(String... values) {
    if (values == null) {
        System.out.println("Tham chiếu mảng null");
        return;
    }
    System.out.println("Số phần tử: " + values.length);
}

describe((String[]) null); // Tham chiếu mảng null
describe((String) null);   // Số phần tử: 1
describe(new String[0]);   // Số phần tử: 0
~~~

Lý do:

- `(String[]) null` mang kiểu **mảng `String[]`** nên truyền cả tham chiếu mảng `null`.
- `(String) null` mang kiểu **một phần tử `String`**; lời gọi varargs tạo mảng gồm một phần tử có giá trị `null`.
- `new String[0]` là **mảng có thực, độ dài bằng 0**.

`describe(null)` không có ép kiểu thường được Java xem là truyền một mảng `null`; trình biên dịch có thể cảnh báo về lời gọi varargs không rõ ý định. Để mã dễ hiểu, **ép kiểu tường minh** hoặc truyền mảng rõ ràng, và đừng coi `null` như cách biểu diễn danh sách trống.

Khi viết API mới, thường hợp lý hơn nếu đầu vào danh sách trống được biểu diễn bằng mảng rỗng. Nếu muốn hỗ trợ `null`, hãy công bố và xử lý trường hợp đó trong hợp đồng phương thức.

## 6. Kiểu phần tử phải tương thích với tham số varargs

Một phương thức nhận `int...` thực chất nhận `int[]`:

~~~java
static int sum(int... values) {
    int result = 0;
    for (int value : values) {
        result += value;
    }
    return result;
}

int[] numbers = {2, 3, 5};
System.out.println(sum(numbers)); // 10
System.out.println(sum(2, 3, 5)); // 10
~~~

Nhưng `Integer[]` và `int[]` **không phải hai kiểu mảng có thể thay thế lẫn nhau**, dù boxing/unboxing có thể diễn ra ở cấp giá trị đơn:

~~~java
Integer[] boxed = {2, 3, 5};

// sum(boxed); // Không biên dịch: Integer[] không chuyển thành int[]
// sum((int[]) boxed); // Không thể ép kiểu giữa hai loại mảng này

int[] converted = new int[boxed.length];
for (int i = 0; i < boxed.length; i++) {
    converted[i] = boxed[i]; // Unboxing từng Integer; null sẽ gây NPE
}
System.out.println(sum(converted)); // 10
~~~

Tương tự, `String[]` không thể truyền cho `int...` vì loại phần tử khác nhau. **Autoboxing áp dụng cho giá trị**, không tự động chuyển toàn bộ một mảng primitive thành mảng wrapper hoặc ngược lại.

## 7. Điểm dễ nhầm với `Object...` và mảng primitive

Đặc biệt cẩn thận khi phương thức khai báo `Object...`. Vì `Object...` tương đương `Object[]`, cách Java hiểu mảng truyền vào phụ thuộc **kiểu mảng** đó.

~~~java
static void report(Object... items) {
    System.out.println("Số phần tử: " + items.length);
}

String[] words = {"Java", "Varargs"};
Integer[] boxedNumbers = {1, 2, 3};
int[] primitiveNumbers = {1, 2, 3};

report(words);            // 2: String[] tương thích với Object[]
report(boxedNumbers);     // 3: Integer[] tương thích với Object[]
report(primitiveNumbers); // 1: một phần tử kiểu int[]
~~~

**Giải thích:**

- `String[]` và `Integer[]` là các mảng kiểu tham chiếu. Chúng tương thích với `Object[]` nên được truyền trực tiếp ở dạng mảng.
- `int[]` là một đối tượng Java, nhưng **không** phải là `Object[]`. Vì vậy Java đóng gói **toàn bộ `int[]` thành một phần tử** trong mảng `Object[]` mới.

Nếu muốn truyền một mảng đối tượng thành **một phần tử duy nhất** của `Object...`, ép kiểu mảng thành `Object`:

~~~java
String[] words = {"Java", "Varargs"};

report(words);            // 2 phần tử
report((Object) words);   // 1 phần tử: chính mảng String[]

// Tương đương mục đích:
report(new Object[] {words}); // 1 phần tử: mảng String[] nằm bên trong
~~~

Ép kiểu `(Object)` có ý nghĩa ở đây vì nó buộc lời gọi được xử lý như truyền **một giá trị `Object`**, thay vì truyền một mảng `Object[]` trực tiếp.

### Cẩn thận với mảng hiệp biến khi bị sửa

Mảng tham chiếu trong Java có tính *hiệp biến* (*covariant*): `String[]` có thể được sử dụng ở vị trí `Object[]`. Tuy vậy, một mảng có kiểu thực `String[]` không thể chứa `Integer`:

~~~java
static void replaceWithNumber(Object... values) {
    values[0] = Integer.valueOf(99);
}

String[] words = {"A"};

// replaceWithNumber(words); // ArrayStoreException lúc chạy
~~~

Khi truyền `words`, tham số `values` trỏ đến mảng có kiểu thực là `String[]`, vì vậy phép gán `Integer` sẽ thất bại ở thời điểm chạy. Đây là thêm một lý do để **không thay đổi kiểu hoặc nội dung phần tử** của mảng do người khác cung cấp. Giữ API theo kiểu phần tử cụ thể sẽ dễ kiểm soát hơn.

## 8. Các API chuẩn nhận varargs và hành vi với mảng

### `Arrays.asList(T... a)`

`Arrays.asList` là ví dụ thực tế vì phương thức nhận tham số kiểu `T...`, tương ứng với mảng `T[]`:

~~~java
import java.util.Arrays;
import java.util.List;

String[] names = {"An", "Bình"};

List<String> list = Arrays.asList(names);
System.out.println(list.size()); // 2
System.out.println(list.get(1)); // Bình
~~~

Danh sách trả về từ `Arrays.asList` có **kích thước cố định** và được **backed by** mảng đầu vào, tức là thay đổi phần tử qua `set` sẽ phản ánh lên mảng gốc:

~~~java
list.set(0, "Chi");

System.out.println(names[0]); // Chi
// list.add("Dung"); // UnsupportedOperationException
~~~

Nếu cần danh sách độc lập và có thể thay đổi kích thước, tạo danh sách mới từ kết quả:

~~~java
List<String> independent =
    new java.util.ArrayList<String>(Arrays.asList(names));
~~~

Một cạm bẫy khác là mảng primitive:

~~~java
int[] numbers = {10, 20};

List<int[]> oneElement = Arrays.asList(numbers);
System.out.println(oneElement.size()); // 1
~~~

`int[]` không phải `Integer[]`, vì vậy cả mảng primitive được xem như **một phần tử** trong lời gọi varargs generic này. Muốn danh sách các `Integer`, hãy chuyển từng phần tử hoặc dùng một mảng `Integer[]`.

### `String.format(String, Object...)`

Một lời gọi định dạng cũng có thể nhận trực tiếp mảng các đối số:

~~~java
Object[] fields = {"HD-001", Integer.valueOf(3)};
String message = String.format("Mã: %s, số lượng: %d", fields);

System.out.println(message); // Mã: HD-001, số lượng: 3
~~~

`fields` có đúng kiểu `Object[]` nên được truyền trực tiếp vào tham số `Object...` của `String.format`. Dùng mảng có sẵn đặc biệt hữu ích khi danh sách đối số được chuẩn bị trước bởi một bước xử lý khác.

Trong hệ thống thực tế, hãy giữ chuỗi định dạng và số lượng/kiểu đối số tương thích để tránh lỗi định dạng khi chạy.

## 9. Một lời gọi varargs có thể đi qua nhiều phương thức

Ta có thể viết một phương thức nhận varargs rồi chuyển mảng nhận được cho phương thức varargs khác:

~~~java
static void printItems(String... values) {
    for (String value : values) {
        System.out.println(value);
    }
}

static void printWithHeader(String header, String... values) {
    System.out.println(header);
    printItems(values); // Chuyển trực tiếp mảng hiện có
}
~~~

Ví dụ:

~~~java
String[] items = {"Mục A", "Mục B"};
printWithHeader("Danh sách:", items);
~~~

Mảng `items` có thể được chuyển qua nhiều tầng lời gọi mà không cần đóng gói lại thành một mảng mới. Lợi ích là mã gọn và tránh việc sao chép không cần thiết. Mặt khác, nếu một tầng lưu tham chiếu hoặc thay đổi phần tử, các tầng khác vẫn có thể quan sát tác động đó.

Nếu một phương thức cần gửi lại mảng dưới dạng **một phần tử của `Object...`**, hãy tạo một đối số kiểu `Object` hoặc viết lời gọi mảng lồng rõ ràng như ở phần 7, thay vì dựa vào suy đoán.

## 10. Giới hạn khi overload và truyền mảng

Varargs không tạo ra một kiểu tham số riêng khác với array. Vì vậy hai khai báo dưới đây **không thể cùng tồn tại** trong một lớp:

~~~java
// Hai khai báo minh họa xung đột chữ ký, không đặt cùng lớp:
// static void process(String[] args) { }
// static void process(String... args) { }
~~~

Cả hai có dạng tham số `String[]` ở mức chữ ký phương thức; trình biên dịch báo trùng định nghĩa phương thức.

Việc có nhiều overload mang tham số varargs cũng có thể làm lời gọi khó hiểu hoặc mơ hồ. Ví dụ:

~~~java
// Hai overload minh họa:
static void display(String... values) { }
static void display(Integer... values) { }

// display(); // Mơ hồ: không biết chọn String... hay Integer...
~~~

Đây là mã mô tả hai overload; riêng lời gọi `display()` được chú thích vì không biên dịch. Cách thiết kế dễ dùng hơn là đặt tên phương thức rõ mục đích hoặc tránh các overload varargs cùng số lượng đối số khiến việc chọn kiểu khó đoán.

Khi gọi phương thức varargs với **một biến mảng có sẵn**, hãy kiểm tra kiểu mảng thực tế, nhất là khi API có overload và kiểu khai báo ở nơi gọi rộng hơn kiểu phần tử thực.

## 11. Thiết kế phương thức nhận cả đối số rời và mảng sẵn có

Một tiện ích nối chuỗi có thể hỗ trợ cả hai cách gọi một cách tự nhiên:

~~~java
public class JoinValuesDemo {

    public static String join(String separator, String... values) {
        if (separator == null) {
            throw new IllegalArgumentException("Dấu phân cách không được null");
        }
        if (values == null) {
            throw new IllegalArgumentException("Mảng giá trị không được null");
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (i > 0) {
                result.append(separator);
            }
            if (values[i] != null) {
                result.append(values[i]);
            }
        }
        return result.toString();
    }

    public static void main(String[] args) {
        String[] parts = {"Java", "5", "varargs"};

        System.out.println(join("-", parts));          // Java-5-varargs
        System.out.println(join("/", "A", "B", "C"));    // A/B/C
        System.out.println(join(",", new String[0]));   // Chuỗi rỗng
        System.out.println(join(",", (String) null));   // Chuỗi rỗng
    }
}
~~~

Thiết kế này có một số quyết định rõ ràng:

1. `separator` là tham số bắt buộc, đặt trước `String... values`.
2. `values == null` bị từ chối để tránh dereference mảng `null`.
3. Mảng rỗng được coi là đầu vào hợp lệ và cho kết quả chuỗi rỗng.
4. Phần tử `null` được biểu diễn bằng chuỗi rỗng. Đây là **quy ước riêng của ví dụ**, không phải hành vi mặc định của mọi API varargs.
5. Phương thức chỉ đọc `values` nên người gọi có thể truyền trực tiếp mảng mà không sợ bị chỉnh sửa phần tử.
6. `StringBuilder` giúp nối nhiều giá trị mà không tạo chuỗi trung gian cho từng lần cộng chuỗi.

Nếu muốn phân biệt phần tử `null` với chuỗi rỗng, hãy thay quy tắc tại bước xử lý `values[i]` và ghi rõ trong API.

## 12. Các lỗi thường gặp và cách sửa

| Tình huống | Nguyên nhân | Cách xử lý |
|---|---|---|
| Truyền `String[]` rồi mảng bên gọi bị thay đổi | Phương thức varargs chỉnh sửa cùng mảng | Tránh sửa đầu vào; dùng `clone()` khi cần cách ly |
| Gọi với `null` rồi `values.length` gây NPE | Đã truyền tham chiếu **mảng** `null` | Quy định rõ đầu vào; kiểm tra `values == null` |
| Nghĩ `(String) null` là mảng rỗng | Đây là **một phần tử** có giá trị `null` | Dùng `new String[0]` hoặc lời gọi không đối số |
| Truyền `int[]` vào `Object...` nhưng tưởng có nhiều phần tử | Mảng primitive được đóng gói như một đối tượng | Chuyển thành `Integer[]` hoặc xử lý `int[]` riêng |
| Dùng `Arrays.asList(int[])` rồi thấy danh sách có một phần tử | Không có chuyển đổi mảng primitive thành wrapper array | Chuyển từng giá trị hoặc dùng `Integer[]` |
| Khai báo cả `f(String[])` và `f(String...)` | Hai chữ ký trùng nhau | Chỉ giữ một khai báo `f(String...)` nếu muốn cho phép đối số rời |
| Truyền `String[]` vào `Object...` rồi gán `Integer` vào phần tử | Mảng thực tế vẫn là `String[]` | Không thay đổi kiểu phần tử; dùng bản sao kiểu phù hợp |
| Dựa vào varargs để tự bảo vệ dữ liệu | Truyền mảng sẵn có **không tự copy** | Sao chép phòng vệ tại ranh giới sở hữu |

## 13. Bài tập tự kiểm tra

### Bài tập 1 — Dự đoán số phần tử

~~~java
static void printLength(String... values) {
    System.out.println(values == null ? "null-array" : values.length);
}

String[] values = {"X", "Y", "Z"};

printLength(values);
printLength("X", "Y");
printLength();
printLength(new String[0]);
printLength((String[]) null);
printLength((String) null);
~~~

**Đáp án theo thứ tự:** `3`, `2`, `0`, `0`, `null-array`, `1`. Trường hợp cuối tạo một mảng gồm một phần tử `null`; trường hợp trước đó truyền tham chiếu mảng `null`.

### Bài tập 2 — Theo dõi mảng dùng chung

~~~java
static void change(String... values) {
    values[0] = "B";
}

String[] original = {"A"};
change(original);
System.out.println(original[0]);

original[0] = "A";
change(original.clone());
System.out.println(original[0]);
~~~

**Đáp án:** lần lượt in `B` và `A`. Lần gọi đầu thay đổi chính mảng `original`; lần gọi thứ hai thay đổi bản sao nên mảng gốc giữ nguyên `A`.

### Bài tập 3 — Phân biệt một mảng và nhiều phần tử

~~~java
static int numberOfArguments(Object... values) {
    return values.length;
}

String[] words = {"A", "B"};
int[] numbers = {1, 2};

System.out.println(numberOfArguments(words));
System.out.println(numberOfArguments((Object) words));
System.out.println(numberOfArguments(numbers));
~~~

**Đáp án:** `2`, `1`, `1`. `String[]` tương thích `Object[]` nên truyền trực tiếp; phép ép kiểu `(Object)` biến cả mảng thành một đối số; còn `int[]` là đối tượng đơn nhưng không phải `Object[]`.

### Bài tập 4 — Viết hàm an toàn với đầu vào mảng có sẵn

Yêu cầu: viết `normalize(String... values)` trả về một mảng mới, loại khoảng trắng ở hai đầu từng phần tử, giữ `null` nguyên trạng, không sửa mảng của người gọi và từ chối tham chiếu mảng `null`. Có thể gọi bằng các chuỗi rời hoặc một mảng có sẵn.

**Gợi ý lời giải:**

~~~java
static String[] normalize(String... values) {
    if (values == null) {
        throw new IllegalArgumentException("values không được null");
    }

    String[] result = values.clone();

    for (int i = 0; i < result.length; i++) {
        if (result[i] != null) {
            result[i] = result[i].trim();
        }
    }
    return result;
}
~~~

Kiểm tra:

~~~java
String[] source = {" Java ", null, " 5 "};
String[] normalized = normalize(source);

System.out.println(source[0]);     // " Java "
System.out.println(normalized[0]); // "Java"
System.out.println(normalized[1]); // null
~~~

### Bài tập 5 — Giải thích lỗi kiểu mảng

Cho `static void total(int... values)` và hai biến `int[] raw`, `Integer[] boxed`. Vì sao `total(raw)` hợp lệ nhưng `total(boxed)` không biên dịch? Hãy nêu một cách chuyển đổi dữ liệu đúng và xử lý trường hợp phần tử `null`.

**Định hướng:** varargs `int...` yêu cầu mảng `int[]` khi truyền trực tiếp; Java không chuyển `Integer[]` thành `int[]` hàng loạt. Có thể tạo mảng `int[]` mới và lặp để unbox từng `Integer`. Cần xác định chính sách với `null` (báo lỗi, bỏ qua hay thay giá trị mặc định) trước khi unboxing.

## 14. Ghi nhớ khi áp dụng trong Java hiện đại

**Phương thức `T...` nhận mảng `T[]`.** Nếu caller đã có mảng phù hợp, gọi `method(existingArray)` sẽ chuyển thẳng tham chiếu ấy; việc tạo mảng mới chỉ cần thiết khi muốn liệt kê các đối số rời hoặc cố ý sao chép để cách ly dữ liệu. Hãy phân biệt **mảng rỗng**, **mảng `null`** và **mảng chứa phần tử `null`**; không dựa vào cú pháp varargs để tự động bảo vệ mảng của người gọi.

Với `Object...`, mảng đối tượng như `String[]` có thể được truyền trực tiếp, còn mảng primitive như `int[]` thường trở thành **một đối số**. Khi thiết kế API, ưu tiên hợp đồng rõ ràng về kiểu phần tử, quy tắc xử lý `null` và quyền thay đổi dữ liệu; nếu muốn giữ đầu vào bất biến ở góc nhìn của người gọi, hãy **đọc mà không sửa** hoặc tạo **bản sao phòng vệ**.
