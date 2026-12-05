# Phân biệt `List<Object>` và `List<String>`

> **Chương:** Kiểu generic · **Module:** `JAVA_VERSION_JAVA5`  
> **Trọng tâm:** Hiểu chính xác tham số kiểu của `List`, tính **bất biến** (*invariance*) của generic và cách khai báo API nhận danh sách nhiều kiểu mà vẫn an toàn. Đây là nền tảng được đưa vào từ Java 5 và vẫn áp dụng trên JDK hiện đại.

## 1. Kết quả cần đạt

Sau bài này, bạn có thể:

1. Giải thích vì sao `String` là kiểu con của `Object` nhưng `List<String>` **không** phải kiểu con của `List<Object>`.
2. Dự đoán giá trị nào có thể `add`, `get` và kiểu kết quả đọc ra từ `List<Object>`, `List<String>`, `List<?>`.
3. Dùng `? extends T`, `? super T` hoặc tham số kiểu `<T>` khi thiết kế phương thức nhận nhiều kiểu danh sách.
4. Chuyển dữ liệu giữa các danh sách đúng cách, tránh ép kiểu không kiểm tra và lỗi runtime.
5. Biên dịch, chạy ví dụ độc lập trên một JDK còn được hỗ trợ, không cần cài JDK 5.

Bài học chỉ chọn các cơ chế generic tiếp tục được Java duy trì. Các ví dụ tương thích với Java 8 về cú pháp và API, đồng thời có thể biên dịch bằng các JDK hiện đại như JDK 21 hoặc JDK 25 (tùy bản phân phối đang được hỗ trợ).

## 2. Hai khai báo có ý nghĩa khác nhau

`List<E>` là giao diện danh sách có tham số kiểu `E`. Tham số này ràng buộc **kiểu phần tử** của danh sách tại thời điểm biên dịch.

```java
List<String> names = new ArrayList<String>();
names.add("An");
// names.add(2026);              // Lỗi biên dịch: Integer không phải String
String firstName = names.get(0);

List<Object> mixed = new ArrayList<Object>();
mixed.add("Java");               // String là Object
mixed.add(Integer.valueOf(5));   // Integer là Object
mixed.add(Boolean.TRUE);         // Boolean là Object
Object firstItem = mixed.get(0);
```

| Câu hỏi | `List<String>` | `List<Object>` |
| --- | --- | --- |
| Phần tử mà trình biên dịch cho phép thêm | `String` hoặc `null`, nếu triển khai danh sách cho phép | Bất kỳ đối tượng tham chiếu, hoặc `null`, nếu triển khai cho phép |
| Gọi `get(index)` trả về kiểu tĩnh nào? | `String` | `Object` |
| Có thể chứa đối tượng `Integer` làm phần tử trực tiếp? | Không | Có |
| Có cần ép kiểu khi lấy một phần tử dùng như `String`? | Không | Có kiểm tra kiểu và ép kiểu, nếu phần tử thực sự là `String` |
| Có thể là đích của biến `List<Object>`? | Không | Có |
| Có tự động là kiểu con/kiểu cha của loại kia? | Không | Không |

Trong `List<Object>`, các đối tượng `String` vẫn giữ nguyên kiểu thực ở runtime; chúng **không bị biến thành** một kiểu đối tượng khác. Chỉ có *kiểu tĩnh* của kết quả `get` là `Object`, vì trình biên dịch không biết phần tử ở vị trí đó thực sự thuộc lớp nào.

`Integer` và `Boolean` là các lớp wrapper cho kiểu nguyên thủy; `List<Object>` không thể chứa trực tiếp biến nguyên thủy `int` dưới dạng tham số generic. Lệnh `mixed.add(5)` vẫn hợp lệ nhờ **autoboxing** chuyển `int` thành `Integer`. Các tham số generic của Java phải là kiểu tham chiếu.

### Phân biệt thêm với `List<List<String>>`

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<Object> mixed = new ArrayList<Object>();
mixed.add(names);                 // Một phần tử: chính đối tượng List<String>
mixed.addAll(names);              // Thêm từng String có trong names
```

`mixed.add(names)` làm `mixed` chứa một **danh sách con dưới dạng một phần tử `Object`**; `mixed.addAll(names)` thì thêm từng phần tử `String`. Đây là hai thao tác khác nhau. Lệnh `addAll` biên dịch được vì chữ ký của `List`/`Collection` sử dụng wildcard cho nguồn: `addAll(Collection<? extends E>)`.

## 3. Vì sao `List<String>` không gán được cho `List<Object>`?

Trong Java, quan hệ kế thừa `String extends Object` **không được truyền nguyên vẹn** vào kiểu generic. `List<T>` là **bất biến** (*invariant*) theo `T`.

Đoạn sau không biên dịch:

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<Object> objects = names;  // LỖI: List<String> không thể gán cho List<Object>
```

Lý do là tránh phá hỏng hợp đồng kiểu. Nếu phép gán trên được cho phép, code bên dưới có thể đưa `Integer` vào một danh sách mà người dùng tin là chỉ chứa `String`:

```java
// GIẢ SỬ phép gán ở trên hợp lệ (thực tế trình biên dịch chặn)
List<Object> objects = names;
objects.add(Integer.valueOf(42)); // List<Object> cho phép thêm Integer
String text = names.get(1);       // Hợp đồng List<String> bị phá vỡ
```

Chiều ngược lại cũng không hợp lệ:

```java
List<Object> objects = new ArrayList<Object>();
objects.add("An");
List<String> names = objects;    // LỖI: List<Object> không phải List<String>
```

Dù tại một thời điểm `objects` chỉ chứa chuỗi, kiểu khai báo `List<Object>` vẫn cho phép phần tử không phải chuỗi được thêm sau đó. Trình biên dịch không dựa trên nội dung tình cờ của danh sách để thay đổi quy tắc gán kiểu.

**Mô hình đúng:**

```text
String là kiểu con của Object             ✅
List<String> là kiểu con của List<Object>  ❌
List<String> gán được cho List<?>          ✅
List<Object> gán được cho List<?>          ✅
```

Tính bất biến của generics khác với mảng Java: `String[]` có thể gán cho `Object[]`, nhưng chèn giá trị sai kiểu vào mảng thực là `String[]` sẽ gây `ArrayStoreException` khi chạy. Generic chủ động ngăn nhiều tình huống tương tự ở **bước biên dịch**.

## 4. Muốn nhận mọi loại danh sách: dùng `List<?>`

`List<?>` có nghĩa là một danh sách với **kiểu phần tử chưa biết**. Đây không phải `List<Object>`.

```java
List<String> names = new ArrayList<String>();
names.add("An");
List<Integer> scores = new ArrayList<Integer>();
scores.add(10);

List<?> first = names;   // Hợp lệ
List<?> second = scores; // Hợp lệ

Object item = first.get(0); // Đọc được như Object
// first.add("Binh");       // LỖI: chưa biết kiểu phần tử
// first.add(10);           // LỖI
```

Với `List<?>`, trình biên dịch chỉ biết mỗi phần tử là một `Object` (hoặc `null`). Vì kiểu phần tử cụ thể chưa rõ, bạn **không thể thêm một giá trị không phải `null`** thông qua tham chiếu đó. `add(null)` được cho phép về mặt *kiểu*, nhưng vẫn có thể ném `UnsupportedOperationException` hoặc `NullPointerException` tùy cách triển khai/giới hạn của danh sách. Các thao tác như `size()`, `isEmpty()`, `get()` và duyệt phần tử vẫn có thể sử dụng.

`List<?>` và `List<? extends Object>` về cơ bản có cùng ràng buộc kiểu cho trường hợp này vì `Object` là giới hạn trên mặc định của kiểu tham chiếu. Nếu chỉ cần **đọc và hiển thị** phần tử bất kể loại, chọn `List<?>` vì diễn đạt mục đích ngắn gọn hơn.

```java
static void printAnyList(List<?> values) {
    for (Object value : values) {
        System.out.println(value);
    }
}
```

Phương thức trên chấp nhận `List<String>`, `List<Integer>`, `List<Object>` và nhiều kiểu danh sách khác mà không cần ép kiểu mất an toàn.

## 5. Khi nào dùng `? extends T` và `? super T`?

Wildcard cho phép **nới quan hệ tương thích ở vị trí sử dụng**, trong khi bản thân `List<T>` vẫn bất biến.

| Khai báo | Có thể nhận | Đọc phần tử thành | Có thể thêm qua tham chiếu đó |
| --- | --- | --- | --- |
| `List<String>` | `List<String>` | `String` | `String`, `null` |
| `List<Object>` | `List<Object>` | `Object` | Đối tượng thuộc mọi lớp tham chiếu, `null` |
| `List<?>` | Danh sách của bất cứ kiểu phần tử nào | `Object` | Chỉ `null` được trình biên dịch chấp nhận |
| `List<? extends CharSequence>` | `List<String>`, `List<StringBuilder>`, `List<CharSequence>`,… | `CharSequence` | Chỉ `null` |
| `List<? super String>` | `List<String>`, `List<CharSequence>`, `List<Object>` | `Object` | `String` hoặc `null` |

*Lưu ý:* Khả năng thêm ở bảng trên nói về **kiểm tra kiểu khi biên dịch**; danh sách bất biến/không hỗ trợ sửa đổi vẫn có thể từ chối thao tác lúc chạy.

### 5.1. `? extends T`: đọc ra ít nhất như `T`

```java
List<String> names = new ArrayList<String>();
names.add("An");

List<? extends CharSequence> texts = names;
CharSequence first = texts.get(0); // An toàn
// texts.add("Binh");               // LỖI biên dịch
```

Tại sao không được `texts.add("Binh")`? Vì `texts` có thể đang trỏ đến một `List<StringBuilder>`; một `String` không thể được thêm hợp lệ vào danh sách đó. Kiểu `? extends CharSequence` chỉ đảm bảo **mọi phần tử đọc ra** đều là `CharSequence`.

### 5.2. `? super T`: thêm phần tử kiểu `T`

```java
List<Object> mixed = new ArrayList<Object>();
List<? super String> sink = mixed;

sink.add("Java");                  // Hợp lệ
// sink.add(Integer.valueOf(5)); // LỖI: kiểu đích có thể là List<String>
Object item = sink.get(0);        // Chỉ được bảo đảm là Object
```

Kiểu thực của danh sách đích có thể là `List<String>`, `List<CharSequence>` hoặc `List<Object>`. Dù không biết chính xác kiểu nào, trình biên dịch vẫn chắc chắn có thể thêm một `String`, vì cả ba danh sách đều nhận `String`. Khi đọc ra, không thể bảo đảm phần tử là `String`, nên kết quả an toàn nhất là `Object`.

### 5.3. Quy tắc PECS

**PECS = Producer Extends, Consumer Super**:

- Nguồn **cung cấp** các giá trị kiểu `T` để đọc: thường dùng `List<? extends T>`.
- Đích **nhận** các giá trị kiểu `T` để thêm: thường dùng `List<? super T>`.

Một phương thức sao chép minh họa:

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Ví dụ:

```java
List<String> names = new ArrayList<String>();
names.add("An");
List<Object> objects = new ArrayList<Object>();

appendAll(names, objects); // Hợp lệ; T có thể là String
```

Tham số kiểu `<T>` liên kết kiểu phần tử của nguồn và đích. Đây là mẫu API quan trọng hơn việc cố dùng `List<Object>` cho mọi đầu vào. Nếu cả đầu vào và đầu ra đều phải giữ **cùng một loại phần tử**, tham số kiểu cụ thể `<T>` cũng cho phép trình biên dịch kiểm tra mối liên hệ này.

## 6. Ví dụ hoàn chỉnh: quan sát hành vi và kết quả

Tạo tệp **`ListObjectVsString.java`**:

```java
import java.util.ArrayList;
import java.util.List;

public class ListObjectVsString {

    static void printAnyList(List<?> values) {
        for (Object value : values) {
            System.out.println("  item = " + value);
        }
    }

    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {
        for (T value : source) {
            destination.add(value);
        }
    }

    static List<String> selectStrings(List<?> source) {
        List<String> result = new ArrayList<String>();
        for (Object item : source) {
            if (item instanceof String) {
                result.add((String) item);
            }
        }
        return result;
    }

    public static void main(String[] args) {
        List<String> names = new ArrayList<String>();
        names.add("An");
        names.add("Binh");

        List<Object> mixed = new ArrayList<Object>();
        mixed.add("Java");
        mixed.add(Integer.valueOf(5));
        mixed.addAll(names);

        String firstName = names.get(0);
        Object firstMixed = mixed.get(0);

        List<?> unknown = names;
        Object firstUnknown = unknown.get(0);

        List<? extends CharSequence> readable = names;
        CharSequence firstReadable = readable.get(0);

        List<? super String> writable = mixed;
        writable.add("Added");

        List<Object> copied = new ArrayList<Object>();
        appendAll(names, copied);

        List<String> filtered = selectStrings(mixed);

        System.out.println("names = " + names);
        System.out.println("mixed = " + mixed);
        System.out.println("copied = " + copied);
        System.out.println("filtered = " + filtered);
        System.out.println("firstName = " + firstName);
        System.out.println("firstMixed = " + firstMixed);
        System.out.println("firstUnknown = " + firstUnknown);
        System.out.println("firstReadable = " + firstReadable);
        System.out.println("read as Object:");
        printAnyList(names);
    }
}
```

**Ý nghĩa từng thao tác:**

- `mixed.addAll(names)` **sao chép phần tử** từ `List<String>` sang `List<Object>`, không gán tham chiếu của hai danh sách cho nhau.
- `List<?> unknown = names` và `List<? extends CharSequence> readable = names` cho phép **đọc an toàn** ở những mức kiểu khác nhau.
- `List<? super String> writable = mixed` cho phép **thêm String** vào đích có kiểu đủ rộng.
- `appendAll(names, copied)` dùng cả wildcard đầu vào và đầu ra.
- `selectStrings(mixed)` tạo một **danh sách mới** chỉ gồm phần tử thực sự là `String`; `instanceof` kiểm tra từng phần tử ở runtime thay vì ép kiểu cả danh sách.

### Biên dịch và chạy

Dùng một JDK đang được hỗ trợ, chẳng hạn bản phân phối JDK 21/25 còn nhận cập nhật. Tại thư mục chứa tệp nguồn:

```shell
java -version
javac -version
javac -encoding UTF-8 --release 8 -Xlint:all ListObjectVsString.java
java ListObjectVsString
```

`--release 8` chọn mức cú pháp, thư viện chuẩn và bytecode tương thích Java 8 trong khi **trình biên dịch thực tế vẫn là JDK hiện đại**. Chương trình dùng những cơ chế generics có từ Java 5, không cần và không nên dùng JDK 5. Nếu cần triển khai trên một phiên bản runtime khác, chọn mức `--release` được JDK hỗ trợ phù hợp với hệ thống đích và kiểm thử trên chính runtime đó.

Đầu ra dự kiến:

```text
names = [An, Binh]
mixed = [Java, 5, An, Binh, Added]
copied = [An, Binh]
filtered = [Java, An, Binh, Added]
firstName = An
firstMixed = Java
firstUnknown = An
firstReadable = An
read as Object:
  item = An
  item = Binh
```

Các danh sách trong ví dụ đều là `ArrayList` có thể chỉnh sửa. Kiểu generic và khả năng thêm/sửa thực tế là hai vấn đề riêng: một `List<String>` cũng có thể là danh sách không sửa được.

## 7. Chuyển đổi `List<Object>` thành `List<String>` một cách an toàn

Một phương thức đang trả về `List<Object>` không mặc nhiên trả về toàn chuỗi. Nếu cần một `List<String>`, phải xác định quy tắc chuyển dữ liệu.

**Cách 1 — lọc lấy chuỗi:** như `selectStrings` ở ví dụ trên, dùng `instanceof String` rồi chuyển kiểu từng phần tử đã được kiểm tra. Với danh sách `["Java", 5, "An"]`, kết quả là `["Java", "An"]`. Cách này **bỏ qua** các phần tử không phải chuỗi, kể cả `null`.

**Cách 2 — yêu cầu mọi phần tử đều là chuỗi:** kiểm tra từng phần tử và từ chối nếu gặp phần tử không đúng kiểu:

```java
static List<String> requireStrings(List<?> values) {
    List<String> result = new ArrayList<String>();
    for (Object value : values) {
        if (!(value instanceof String)) {
            throw new IllegalArgumentException("Expected a String: " + value);
        }
        result.add((String) value);
    }
    return result;
}
```

Trong lựa chọn này, `null` cũng bị từ chối theo yêu cầu “mọi phần tử là String” của phương thức. Nếu nghiệp vụ cho phép `null`, cần thiết kế quy tắc rõ ràng và xử lý riêng. Cả hai cách đều **tạo danh sách mới** để bảo toàn kiểm tra kiểu; không thay đổi kiểu phần tử đã khai báo của danh sách gốc.

**Không sử dụng ép kiểu cả danh sách để “chuyển” dữ liệu:**

```java
// Ví dụ SAI, chỉ để nhận biết vấn đề:
// List<Object> mixed = ...;
// List<String> texts = (List<String>) (List<?>) mixed;
// Phép ép kiểu không xác minh từng phần tử là String.
```

Với generic bị **type erasure**, JVM không lưu đầy đủ tham số kiểu `String` của mỗi đối tượng `List` để xác minh phép ép kiểu ở runtime. Các đường vòng qua raw type hoặc cast không kiểm tra có thể đưa dữ liệu sai vào một danh sách và dẫn đến `ClassCastException` khi đọc.

## 8. Các tình huống dễ nhầm lẫn

| Tình huống | Kết luận | Lý do |
| --- | --- | --- |
| `List<String>` gán cho `Object` | Hợp lệ | Bản thân danh sách cũng là một đối tượng. |
| `List<String>` gán cho `List<Object>` | Không hợp lệ | Generic bất biến. |
| `List<Object>` gán cho `List<String>` | Không hợp lệ | Danh sách đối tượng có thể chứa phần tử không phải chuỗi. |
| `List<String>` gán cho `List<?>` | Hợp lệ | Wildcard không yêu cầu biết loại phần tử chính xác. |
| `List<String>` gán cho `List<? extends Object>` | Hợp lệ | `String` nằm dưới giới hạn trên `Object`. |
| `List<Object>` gán cho `List<? super String>` | Hợp lệ | `Object` là kiểu cha của `String`. |
| Gọi `add("abc")` trên `List<?>` | Không hợp lệ | Kiểu phần tử thực tế có thể khác `String`. |
| Gọi `add("abc")` trên `List<? super String>` | Hợp lệ về kiểu | Mọi kiểu phần tử đích khả dĩ đều nhận `String`. |
| `List<Object>.addAll(List<String>)` | Hợp lệ | `addAll` dùng `Collection<? extends E>`, nhận nguồn có kiểu con. |
| `list instanceof List<String>` | Không hợp lệ | Tham số kiểu không còn được kiểm tra đầy đủ ở runtime. |
| `list instanceof List<?>` | Hợp lệ | `List<?>` là dạng wildcard có thể kiểm tra ở runtime. |

### Khi viết API, chọn loại nào?

- Dùng **`List<String>`** khi hợp đồng đầu vào/đầu ra thực sự là danh sách chuỗi và cần thêm/đọc chuỗi.
- Dùng **`List<Object>`** khi chính nghiệp vụ yêu cầu danh sách phần tử có kiểu khác nhau, ví dụ một vùng chứa dữ liệu không đồng nhất; thông thường nên ưu tiên mô hình dữ liệu có kiểu rõ ràng thay vì lạm dụng `Object`.
- Dùng **`List<?>`** khi chỉ cần xem danh sách mà không cần biết kiểu cụ thể (in, đếm, duyệt).
- Dùng **`List<? extends T>`** cho nguồn dữ liệu kiểu `T` hoặc kiểu con của `T`; dùng **`List<? super T>`** cho đích nhận dữ liệu kiểu `T`.
- Dùng **`<T>`** trong phương thức khi cần giữ mối quan hệ kiểu giữa nhiều tham số hoặc giữa đầu vào và kết quả.

**Cẩn thận với `List<Object>` ở API đọc-only:** khai báo `void print(List<Object> items)` **không nhận** được `List<String>`. Nếu chỉ đọc và in, khai báo `void print(List<?> items)` phù hợp hơn.

## 9. Bài tập tự luyện

1. Dự đoán dòng nào biên dịch, giải thích trước khi chạy:

   ```java
   List<String> names = new ArrayList<String>();
   List<Object> objects = new ArrayList<Object>();
   List<?> any = names;
   List<? super String> sink = objects;

   // A: objects = names;
   // B: any = objects;
   // C: any.add("Java");
   // D: sink.add("Java");
   // E: objects.addAll(names);
   // F: String text = names.get(0);
   ```

   **Đáp án:** A sai (bất biến); B đúng; C sai (wildcard chưa biết kiểu); D đúng; E đúng; F đúng về kiểu (nhưng `get(0)` sẽ ném `IndexOutOfBoundsException` nếu chạy khi `names` còn rỗng).

2. Viết phương thức `countNonNull(List<?> source)` đếm giá trị khác `null` và thử với `List<String>`, `List<Object>`, `List<Integer>`. Phương thức không được sửa dữ liệu.
3. Viết phương thức `addGreetings(List<? super String> destination)` thêm ba chuỗi; gọi được với `List<Object>` và `List<String>`.
4. Bắt đầu từ `List<Object> mixed` chứa `"one"`, `2`, `"three"`. Viết hai cách tạo `List<String>`: một cách lọc, một cách kiểm tra nghiêm ngặt và phát lỗi. Giải thích kết quả khác nhau.
5. Thử thay tham số của `printAnyList` từ `List<?>` sang `List<Object>`. Vì sao lệnh `printAnyList(names)` không còn biên dịch?

**Tự kiểm tra kiến thức:** Bạn nên trả lời được câu hỏi trọng tâm: *Nếu `String` là `Object`, tại sao `List<String>` không phải `List<Object>`?* Đáp án phải nhắc tới khả năng **thêm phần tử sai kiểu** và cách generic kiểm tra an toàn kiểu **tại thời điểm biên dịch**.

## 10. Tài liệu chuẩn để đối chiếu

- [Java Language Specification — Parameterized Types (mục 4.5)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5): ý nghĩa tham số kiểu, giới hạn và wildcard.
- [Java Language Specification — Subtyping among Class and Interface Types (mục 4.10.2)](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.10.2): các quan hệ kiểu con của kiểu tham số hóa.
- [Java SE 25 — `List<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): chữ ký `add`, `addAll`, `get`, cùng đặc tính của các triển khai danh sách.
- [Java SE 25 — `Collection<E>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html): wildcard trong `addAll(Collection<? extends E>)`.

**Ghi nhớ:** Tham số `E` trong `List<E>` mô tả loại phần tử của **một danh sách cụ thể**, không có nghĩa mọi `List` chứa kiểu con của `Object` đều được gán vào `List<Object>`. Hãy giữ hợp đồng kiểu chặt chẽ và sử dụng wildcard/tham số kiểu khi cần sự linh hoạt.
