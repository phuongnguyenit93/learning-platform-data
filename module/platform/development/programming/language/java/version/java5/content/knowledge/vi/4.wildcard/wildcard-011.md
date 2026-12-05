# Kết hợp wildcard với nhiều tham số kiểu

> **Chương:** Wildcard  
> **Trọng tâm:** Đọc, ghi và thiết kế API khi các kiểu generic có **nhiều tham số kiểu**, ví dụ `Map<K, V>`, `Map.Entry<K, V>`, hoặc generic lồng nhau như `List<Map<K, V>>`. Nội dung dựa trên generics/wildcard được giới thiệu từ Java 5 và vẫn sử dụng trong Java hiện đại.

## 1. Bài toán: vì sao có nhiều tham số kiểu lại cần wildcard?

Một kiểu `List<E>` có một tham số kiểu `E`, còn `Map<K, V>` có **hai tham số kiểu độc lập**:

- `K` mô tả kiểu khóa.
- `V` mô tả kiểu giá trị.

Ví dụ:

```java
Map<Integer, String> productNames;
Map<Long, Double> measurements;
Map<String, List<Integer>> scoresByGroup;
```

Trong phương thức xử lý dữ liệu, đôi khi ta cần nhận **một họ các map**: khóa có thể là `Integer` hoặc `Long`, giá trị có thể là `String` hoặc `StringBuilder`. Việc viết `Map<Number, CharSequence>` chưa giải quyết được yêu cầu này vì generic của Java **bất biến (invariant)**:

```java
Map<Integer, String> actual = new HashMap<Integer, String>();

// Sai: Map<Integer, String> không phải subtype của Map<Number, CharSequence>.
// Map<Number, CharSequence> wrong = actual;
```

Mặc dù `Integer extends Number` và `String implements CharSequence`, quan hệ subtype đó **không tự động lan** sang `Map<Integer, String>` và `Map<Number, CharSequence>`.

Để phương thức chỉ **đọc** các khóa và giá trị theo giới hạn tổng quát, khai báo:

```java
static void printEntries(
        Map<? extends Number, ? extends CharSequence> source) {

    for (Map.Entry<? extends Number, ? extends CharSequence> entry
            : source.entrySet()) {
        Number key = entry.getKey();
        CharSequence value = entry.getValue();
        System.out.println(key + " -> " + value);
    }
}
```

Đây là một chữ ký với **hai wildcard**: wildcard của khóa và wildcard của giá trị. Mỗi wildcard có giới hạn riêng; có thể dùng `extends`, `super`, hoặc `?` tùy mục đích.

## 2. Ôn lại wildcard và nguyên tắc PECS

| Cách viết | Ý nghĩa | Đọc an toàn | Ghi an toàn |
| --- | --- | --- | --- |
| `?` | Một kiểu tham số chưa biết. | Có thể xem là `Object`. | Không thể chèn giá trị có kiểu cụ thể ngoài `null`. |
| `? extends T` | Kiểu chưa biết nhưng là subtype của `T`. | Đọc theo `T`. | Không thể chèn `T` hoặc subtype tùy ý (ngoài `null`). |
| `? super T` | Kiểu chưa biết nhưng là supertype của `T`. | Chỉ chắc chắn lấy được `Object`. | Có thể chèn `T` hoặc subtype của `T`. |
| `T` (tham số kiểu có tên) | Kiểu cụ thể được ràng buộc giữa các vị trí xuất hiện của cùng `T`. | Đọc theo `T`. | Ghi theo `T`. |

Quy tắc nhớ **PECS**: *Producer Extends, Consumer Super*.

- **Producer** là nguồn cung cấp giá trị cho ta đọc: `List<? extends Number>`.
- **Consumer** là nơi ta ghi giá trị vào: `List<? super Integer>`.
- `Map` chứa cả khóa và giá trị, nên cần áp dụng cách phân tích **cho từng tham số kiểu và cho từng thao tác**, không gán nhãn toàn bộ `Map` là producer hay consumer.

Ví dụ:

```java
Map<? extends Number, ? extends CharSequence> reader = /* ... */;
// Number k = reader.keySet().iterator().next(); // Đọc khóa hợp lệ.
// CharSequence v = reader.values().iterator().next(); // Đọc giá trị hợp lệ.
// reader.put(1, "A"); // Lỗi: không biết chính xác kiểu K và V.

Map<? super Integer, ? super String> writer = /* ... */;
writer.put(1, "A");       // Được: ghi Integer và String.
Object value = writer.get(1); // Chỉ bảo đảm Object cho giá trị.
```

Trong `Map<? extends Number, ? extends CharSequence>`, tuy `Integer` và `String` là subtype của hai giới hạn, **map thực tế có thể là `Map<Long, StringBuilder>`**; cho phép `put(1, "A")` sẽ làm hỏng tính an toàn kiểu. Đó là lý do compiler ngăn thao tác.

Với `Map<? super Integer, ? super String>`, map thực tế có thể là `Map<Integer, String>`, `Map<Number, CharSequence>` hoặc `Map<Object, Object>`; chèn `Integer`/`String` đều an toàn. Khi đọc, kiểu cụ thể không được đảm bảo, nên kết quả được xem là `Object`.

## 3. Hai wildcard trong một Map là hai kiểu chưa biết độc lập

Hãy đọc sát chữ ký:

```java
Map<? extends Number, ? extends CharSequence> data
```

Nó mô tả: tồn tại **một kiểu khóa cụ thể** là subtype của `Number` và **một kiểu giá trị cụ thể** là subtype của `CharSequence`. Hai kiểu này độc lập.

Các đối tượng sau đều có thể được truyền vào một hàm nhận chữ ký đó:

```java
Map<Integer, String> a = new HashMap<Integer, String>();
Map<Long, StringBuilder> b = new HashMap<Long, StringBuilder>();
Map<Number, CharSequence> c = new HashMap<Number, CharSequence>();

printEntries(a);
printEntries(b);
printEntries(c);
```

Wildcard không nói rằng mọi phần tử trong map đều mang cùng một lớp runtime chính xác; nó đảm bảo mọi khóa tương thích với **kiểu khóa được khai báo của map**, mọi giá trị tương thích với **kiểu giá trị được khai báo của map**, và cả hai bị giới hạn như yêu cầu.

### Các tổ hợp wildcard hợp lệ

| Chữ ký | Đọc khóa | Đọc giá trị | `put(k, v)` |
| --- | --- | --- | --- |
| `Map<? extends Number, ? extends CharSequence>` | `Number` | `CharSequence` | Không ghi được khóa/giá trị cụ thể bất kỳ. |
| `Map<? super Integer, ? super String>` | `Object` | `Object` | Ghi được cặp `Integer`/`String`. |
| `Map<Number, ? extends CharSequence>` | `Number` | `CharSequence` | Không ghi được giá trị `CharSequence` cụ thể tùy ý. |
| `Map<? extends Number, String>` | `Number` | `String` | Không ghi được khóa `Number` cụ thể tùy ý. |
| `Map<?, ?>` | `Object` | `Object` | Không ghi được cặp có giá trị cụ thể tùy ý. |

Ở các dòng có một tham số khóa hoặc giá trị chính xác, Java vẫn giữ giới hạn chặt tại **tham số có wildcard**. Ví dụ `Map<Number, ? extends CharSequence>` cho phép đọc giá trị `CharSequence`, nhưng `put(1, "A")` vẫn không hợp lệ vì không biết kiểu giá trị chính xác.

**Ngoại lệ kỹ thuật:** `null` có thể được truyền qua nhiều vị trí wildcard (tùy API hoặc cấu trúc dữ liệu có chấp nhận `null` hay không). Khi nói “không ghi được” ở bài này, ta nói đến **giá trị có kiểu thực sự hữu ích**. Không dựa vào `null` để lách giới hạn type safety.

## 4. Khi cần liên hệ kiểu nguồn và đích: dùng tham số kiểu có tên

Wildcard rất hữu dụng để cho phép nhiều kiểu dữ liệu đầu vào. Tuy nhiên, đôi khi phương thức cần **liên hệ cùng một kiểu** xuất hiện ở nhiều vị trí: khóa nguồn phải ghi được vào đích, đồng thời giá trị nguồn phải ghi được vào đích.

Khi đó, kết hợp **tham số kiểu có tên** `<K, V>` với wildcard:

```java
static <K, V> void copyEntries(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {

    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

Phân tích:

- `<K, V>`: khai báo hai tham số kiểu được sử dụng **xuyên suốt chữ ký**.
- `Map<? extends K, ? extends V> source`: khóa và giá trị đọc từ nguồn có thể dùng như `K` và `V`.
- `Map<? super K, ? super V> destination`: đích có thể nhận giá trị kiểu `K` và `V`.
- Khi gọi hàm, trình biên dịch suy luận các kiểu sao cho cả **bốn** quan hệ trên cùng đúng.

Ví dụ hợp lệ:

```java
Map<Integer, String> source = new HashMap<Integer, String>();
Map<Number, CharSequence> destination =
        new HashMap<Number, CharSequence>();

copyEntries(source, destination); // Hợp lệ.
```

Nguồn cung cấp `Integer` và `String`; đích có thể chứa `Number` và `CharSequence`. Không cần dùng kiểu thô (*raw type*) hay ép kiểu không kiểm soát.

Ví dụ không hợp lệ:

```java
Map<String, Integer> source = new HashMap<String, Integer>();
Map<Number, CharSequence> destination =
        new HashMap<Number, CharSequence>();

// copyEntries(source, destination); // Không tồn tại quan hệ kiểu phù hợp.
```

Phương thức chỉ sao chép các entry bằng `put`, vì vậy nếu đích đã có khóa bằng nhau theo `equals` và `hashCode`, giá trị cũ có thể bị thay thế. Giới hạn generic bảo đảm an toàn kiểu, không thay thế quy tắc xử lý trùng khóa của `Map`.

### Vì sao không viết cùng một kiểu chính xác ở cả hai map?

```java
static <K, V> void copyExact(
        Map<K, V> source,
        Map<K, V> destination) {
    destination.putAll(source);
}
```

`copyExact` gắn chặt hai map ở **cùng kiểu khóa `K` và cùng kiểu giá trị `V`**. Do generic invariance, nó không chấp nhận cặp `Map<Integer, String>` và `Map<Number, CharSequence>`. Việc dùng producer/consumer wildcard trong `copyEntries` giúp chữ ký linh hoạt hơn mà vẫn an toàn.

## 5. Ví dụ hoàn chỉnh: nhiều wildcard, Map.Entry và generic lồng nhau

Lưu đoạn sau vào tệp **`WildcardMultiTypeDemo.java`**. Chương trình sử dụng các API từ Java 5 còn thiết thực trong Java hiện đại.

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class WildcardMultiTypeDemo {

    private WildcardMultiTypeDemo() {
    }

    // Mỗi tham số kiểu có vai trò producer/consumer riêng.
    static <K, V> void copyEntries(
            Map<? extends K, ? extends V> source,
            Map<? super K, ? super V> destination) {

        for (Map.Entry<? extends K, ? extends V> entry
                : source.entrySet()) {
            destination.put(entry.getKey(), entry.getValue());
        }
    }

    // Wildcard ngoài nhận các danh sách con có kiểu map cụ thể.
    // Wildcard trong ràng buộc kiểu khóa và kiểu giá trị của map.
    static long totalKeyAndTextLength(
            List<? extends Map<? extends Number, ? extends CharSequence>> maps) {

        long total = 0L;

        for (Map<? extends Number, ? extends CharSequence> map : maps) {
            for (Map.Entry<? extends Number, ? extends CharSequence> entry
                    : map.entrySet()) {

                Number key = entry.getKey();
                CharSequence text = entry.getValue();

                if (key == null || text == null) {
                    throw new IllegalArgumentException("Null entry not allowed");
                }

                total += key.longValue() + text.length();
            }
        }

        return total;
    }

    // Cùng một T liên hệ hai collection; wildcard điều khiển hướng dữ liệu.
    static <T> void appendAll(
            List<? extends T> source,
            List<? super T> destination) {

        for (T value : source) {
            destination.add(value);
        }
    }

    static void demonstrateSuperMap(
            Map<? super Integer, ? super String> destination) {

        destination.put(2, "B");

        // get chỉ được xem là Object do kiểu giá trị có thể là Object.
        Object savedValue = destination.get(2);
        System.out.println("Read as Object: " + savedValue);
    }

    public static void main(String[] args) {
        Map<Integer, String> codes = new LinkedHashMap<Integer, String>();
        codes.put(1, "A");
        codes.put(3, "CCC");

        Map<Number, CharSequence> display =
                new LinkedHashMap<Number, CharSequence>();
        copyEntries(codes, display);
        System.out.println("Copied: " + display);

        List<Map<Integer, String>> batch =
                new ArrayList<Map<Integer, String>>();
        batch.add(codes);
        System.out.println("Batch total: " + totalKeyAndTextLength(batch));

        List<Integer> ints = new ArrayList<Integer>();
        ints.add(4);
        ints.add(5);

        List<Number> numbers = new ArrayList<Number>();
        appendAll(ints, numbers);
        System.out.println("Numbers: " + numbers);

        Map<Object, Object> flexible = new LinkedHashMap<Object, Object>();
        demonstrateSuperMap(flexible);
    }
}
```

Biên dịch và chạy bằng **JDK đang được duy trì**, chẳng hạn JDK 21 hoặc JDK 25 (không cần sử dụng JDK 5):

```sh
javac -version
javac -encoding UTF-8 --release 8 -Xlint:all WildcardMultiTypeDemo.java
java WildcardMultiTypeDemo
```

`--release 8` là mức tương thích tiện dụng để học các cú pháp ra đời từ Java 5 trên công cụ hiện đại. Hãy kiểm tra `javac --help` để biết các mức `--release` mà JDK được cài hỗ trợ. Việc biên dịch với mức Java 8 không thay thế kiểm thử thực tế trên runtime mục tiêu của ứng dụng.

**Kết quả dự kiến:**

```text
Copied: {1=A, 3=CCC}
Batch total: 8
Numbers: [4, 5]
Read as Object: B
```

Giải thích:

1. `copyEntries` đọc hai cặp (1, "A") và (3, "CCC") từ `Map<Integer, String>` rồi ghi sang `Map<Number, CharSequence>`. `LinkedHashMap` giữ thứ tự lặp của các entry như ví dụ.
2. `totalKeyAndTextLength` tính `1 + 1` cho "A", và `3 + 3` cho "CCC", được tổng `8`. Phương thức duyệt qua cả wildcard của **list bên ngoài**, **map bên trong** và **Map.Entry**.
3. `appendAll` cho phép chuyển các `Integer` sang danh sách `Number`; đây là dạng PECS chuẩn với **cùng tham số `T`**.
4. `demonstrateSuperMap` nhận `Map<Object, Object>` vì `Object` là supertype của cả `Integer` và `String`. Phương thức có thể chèn cặp `(2, "B")`, còn khi đọc giá trị nhận kiểu `Object`.

**Điều kiện dữ liệu:** Phương thức tính tổng từ chối entry có khóa hoặc giá trị `null`. Generic bounds không bảo đảm giá trị không null và cũng không bảo đảm dữ liệu số luôn phù hợp quy tắc miền nghiệp vụ.

## 6. Wildcard lồng nhau: phân biệt các vị trí

Một vấn đề rất thường gặp là đọc nhầm mức mà wildcard áp dụng.

Xét ba chữ ký:

```java
List<Map<Integer, String>> exact;

List<Map<? extends Number, ? extends CharSequence>> innerWildcard;

List<? extends Map<? extends Number, ? extends CharSequence>> outerAndInner;
```

| Chữ ký | Có thể xem phần tử là kiểu nào? | Ý nghĩa |
| --- | --- | --- |
| `List<Map<Integer, String>>` | `Map<Integer, String>` | Kiểu phần tử của list chính xác. |
| `List<Map<? extends Number, ? extends CharSequence>>` | `Map<? extends Number, ? extends CharSequence>` | Phần tử là map có hai wildcard; **list bên ngoài vẫn invariant**. |
| `List<? extends Map<? extends Number, ? extends CharSequence>>` | `Map<? extends Number, ? extends CharSequence>` | Chấp nhận list của các kiểu map cụ thể phù hợp; **list bên ngoài có wildcard**. |

Ví dụ:

```java
List<Map<Integer, String>> listOfIntStringMaps =
        new ArrayList<Map<Integer, String>>();

// Không hợp lệ do list vẫn bất biến:
// List<Map<? extends Number, ? extends CharSequence>> x
//         = listOfIntStringMaps;

// Hợp lệ vì wildcard bên ngoài cho phép subtype của kiểu map:
List<? extends Map<? extends Number, ? extends CharSequence>> y
        = listOfIntStringMaps;
```

Trong trường hợp `y`, có thể **đọc** từng map và các entry theo giới hạn. Không được tự ý `y.add(new HashMap<Integer, String>())`, vì kiểu phần tử thực của danh sách có thể là một subtype khác. Khả năng thay đổi cấu trúc `List` và khả năng thay đổi nội dung từng `Map` cũng là hai việc khác nhau: phải xem cả hai tầng wildcard trước khi ghi.

### Đọc một Map không cần biết kiểu khóa/giá trị

Nếu chỉ muốn log hoặc đếm entry, dùng `Map<?, ?>`. Không cần buộc khóa/giá trị có giới hạn không được sử dụng:

```java
static void printUnknownMap(Map<?, ?> map) {
    for (Map.Entry<?, ?> entry : map.entrySet()) {
        Object key = entry.getKey();
        Object value = entry.getValue();
        System.out.println(key + " -> " + value);
    }
}
```

Trong các API chỉ **quan sát** mọi loại map, cách viết này biểu đạt ý định tốt hơn `Map<Object, Object>` vì `Map<Object, Object>` không chấp nhận trực tiếp `Map<Integer, String>`.

## 7. Khi nào dùng wildcard, khi nào khai báo nhiều type parameter?

Cả `?` và `T` đều cho phép trừu tượng hóa kiểu; nhưng chúng dùng cho những trường hợp khác nhau.

| Nhu cầu | Chữ ký nên cân nhắc | Lý do |
| --- | --- | --- |
| Chỉ đọc khóa `Number` và giá trị `CharSequence` từ map | `Map<? extends Number, ? extends CharSequence>` | Không cần đặt tên hai kiểu chính xác. |
| Chỉ log mọi loại map | `Map<?, ?>` | Không cần biết quan hệ hay giới hạn. |
| Ghi `Integer`/`String` vào map đích | `Map<? super Integer, ? super String>` | Hai vị trí là consumer. |
| Sao chép map nguồn sang map đích có subtype/supertype tương ứng | `<K, V> ... Map<? extends K, ? extends V>, Map<? super K, ? super V>` | `K` và `V` kết nối các vị trí thuộc hai map. |
| Trả về kiểu giá trị được caller yêu cầu giữ nguyên | `<T> T identity(T value)` | Tham số kiểu có tên xuất hiện ở đầu vào và kết quả. |
| Truyền list các map có kiểu phần tử cụ thể vào hàm chỉ đọc | `List<? extends Map<? extends K, ? extends V>>` | Hai tầng generic cần độ linh hoạt khác nhau. |

Quy tắc thực tế: **nếu một kiểu cần được liên kết giữa nhiều vị trí trong chữ ký, hãy đặt tên bằng `T`, `K`, `V`**; nếu chỉ cần nới lỏng một vị trí đầu vào hoặc đầu ra theo giới hạn, wildcard thường rõ ràng hơn.

Ví dụ sự khác biệt giữa một biến kiểu và hai wildcard:

```java
// Quan hệ kiểu giữa nguồn, đích được thể hiện qua cùng một T:
static <T> void transfer(
        List<? extends T> source,
        List<? super T> destination) {
    for (T item : source) {
        destination.add(item);
    }
}

// Hai tham số wildcard riêng trên hai list không tạo tên chung cho
// kiểu phần tử của chúng:
static void inspect(
        List<? extends Number> first,
        List<? extends Number> second) {
    System.out.println(first.size() + second.size());
}
```

`inspect` không cần biết hai danh sách cùng là `List<Integer>`, `List<Double>` hay hai kiểu khác nhau, vì thân phương thức chỉ đọc kích thước. Ngược lại, `transfer` phải bảo đảm giá trị đọc từ nguồn có thể ghi vào đích.

**Đừng lạm dụng wildcard trong kiểu trả về.** Ví dụ `List<? extends Number> readNumbers()` có thể phù hợp nếu API cố ý ẩn kiểu phần tử cụ thể, nhưng làm caller khó thêm phần tử. Trong nhiều trường hợp, kiểu trả về rõ ràng như `List<Number>`, hoặc `<T> List<T>` khi cần bảo toàn kiểu, dễ sử dụng hơn. Quyết định phụ thuộc vào hợp đồng API thực tế.

## 8. Các lỗi phổ biến và cách sửa

### Lỗi 1 — Coi generic là hiệp biến theo mọi tham số

```java
Map<Integer, String> source = new HashMap<Integer, String>();

// Sai:
// Map<Number, CharSequence> target = source;

// Đúng khi chỉ cần đọc:
Map<? extends Number, ? extends CharSequence> reader = source;
```

**Vì sao:** `Map<K, V>` invariant theo cả `K` và `V`. Wildcard thay đổi khả năng chấp nhận subtype ở từng vị trí.

### Lỗi 2 — Ghi vào nơi chưa biết chính xác kiểu

```java
Map<? extends Number, ? extends CharSequence> map =
        new HashMap<Integer, String>();

// map.put(10, "x"); // Không biên dịch.
```

**Cách sửa:** Nếu mục tiêu là ghi, giữ kiểu chính xác (`Map<Integer, String>`) hoặc dùng consumer bound thích hợp (`Map<? super Integer, ? super String>`). Nếu chỉ cần đọc, giữ wildcard `extends`.

### Lỗi 3 — Dùng raw type để tránh lỗi generic

```java
// Không nên: mất kiểm tra an toàn kiểu và dễ phát sinh unchecked warning.
// Map raw = new HashMap();
// raw.put(1, "A");
```

**Cách sửa:** Dùng `Map<?, ?>` cho trường hợp chỉ đọc, hoặc khai báo các tham số kiểu rõ ràng. Đừng chữa cảnh báo bằng ép kiểu không kiểm tra hay `@SuppressWarnings("unchecked")` khi thiết kế API có thể an toàn ngay từ đầu.

### Lỗi 4 — Quên wildcard của tầng collection bên ngoài

```java
List<Map<Integer, String>> actual =
        new ArrayList<Map<Integer, String>>();

// Sai do invariant của List:
// List<Map<? extends Number, ? extends CharSequence>> x = actual;

// Đúng khi đọc:
List<? extends Map<? extends Number, ? extends CharSequence>> x = actual;
```

**Vì sao:** Wildcard bên trong chỉ áp dụng cho `Map`, không tự biến `List` thành subtype mong muốn.

### Lỗi 5 — Thêm wildcard không cần thiết vào mọi chỗ

```java
// Khó sử dụng nếu phương thức thực sự cần thêm cặp int/string:
// void addDefault(Map<? extends Integer, ? extends String> target);

// Phù hợp khi thao tác ghi là chủ đạo:
static void addDefault(Map<? super Integer, ? super String> target) {
    target.put(0, "unknown");
}
```

Gợi ý chọn bound dựa trên **thao tác thực tế trong thân hàm**, không chỉ dựa vào quan hệ kế thừa giữa các lớp.

### Lỗi 6 — Nhầm wildcard nhiều tham số với intersection bound

```java
// Map có hai tham số kiểu độc lập:
Map<? extends Number, ? extends CharSequence> data;

// Dạng này không hợp lệ:
// List<? extends Number & Comparable<?>> values;
```

Nếu **một tham số kiểu duy nhất** phải đồng thời đáp ứng nhiều giao diện/lớp, dùng tên kiểu với multiple bounds:

```java
static <T extends Number & Comparable<? super T>>
T max(T first, T second) {
    return first.compareTo(second) >= 0 ? first : second;
}
```

Trong `Map<? extends K, ? extends V>`, dấu phẩy phân tách **hai đối số kiểu khác nhau**. Trong `<T extends A & B>`, dấu `&` ràng buộc **cùng một biến kiểu** với hai giới hạn. Đây là hai cơ chế khác nhau.

## 9. Tình huống thiết kế API thực tế

Giả sử có dịch vụ chuyển dữ liệu định danh người dùng từ kho nguồn sang kho báo cáo. Bên nguồn, khóa thường là số nguyên và giá trị là chuỗi; bên đích, khóa có thể được lưu dưới `Number` và giá trị theo `CharSequence`.

Một API thiết kế quá chặt:

```java
static void migrate(
        Map<Integer, String> source,
        Map<Integer, String> destination) {
    destination.putAll(source);
}
```

API này chỉ chấp nhận một kiểu map chính xác, mặc dù thao tác cốt lõi chỉ là **đọc rồi ghi**. Nếu yêu cầu nghiệp vụ cho phép kiểu đích bao quát hơn, có thể thiết kế:

```java
static <K, V> void migrate(
        Map<? extends K, ? extends V> source,
        Map<? super K, ? super V> destination) {

    for (Map.Entry<? extends K, ? extends V> entry
            : source.entrySet()) {
        destination.put(entry.getKey(), entry.getValue());
    }
}
```

Có thể dùng ngay `migrate(source, destination)` với `Map<Integer, String>` ở nguồn và `Map<Number, CharSequence>` ở đích.

Nếu nghiệp vụ yêu cầu **bảo toàn đúng cùng kiểu khóa và giá trị** ở hai đầu, chữ ký chính xác `Map<K, V>` cho cả hai tham số là lựa chọn thích hợp hơn. Wildcard chỉ nới lỏng hợp đồng kiểu khi yêu cầu bài toán thực sự cho phép.

Ở cấp độ hệ thống, cần thiết kế thêm những khía cạnh ngoài generics như chính sách khóa trùng, thay thế giá trị, dữ liệu null, đồng bộ khi map được chia sẻ đa luồng và giới hạn tài nguyên. Wildcard **không** tự làm `HashMap` hoặc `LinkedHashMap` an toàn đa luồng; nếu truy cập đồng thời, xem xét cấu trúc như `ConcurrentHashMap` hoặc cơ chế đồng bộ thích hợp.

## 10. Bài tập tự luyện

### Bài 1 — Đoán khả năng đọc và ghi

Cho:

```java
Map<? extends Number, ? super String> mixed = /* map phù hợp */;
```

Hãy trả lời:

1. Kiểu an toàn nhất của khóa đọc từ `mixed.keySet()` là gì?
2. Kiểu an toàn nhất của giá trị đọc từ `mixed.values()` là gì?
3. `mixed.put(1, "A")` có biên dịch được không? Vì sao?

**Gợi ý:** Khóa có kiểu đọc an toàn là `Number`; giá trị đọc an toàn là `Object`. `put(1, "A")` bị chặn vì **kiểu khóa** chưa biết chính xác, dù phía giá trị cho phép `String`.

### Bài 2 — Chọn chữ ký thích hợp

Bạn cần phương thức nhận các map có khóa là subtype của `Number` và giá trị là subtype của `CharSequence`, chỉ đọc rồi in mọi entry. Hãy chọn giữa:

```java
// A
static void show(Map<Number, CharSequence> data) { }

// B
static void show(Map<? extends Number, ? extends CharSequence> data) { }

// C
static void show(Map<? super Number, ? super CharSequence> data) { }
```

**Gợi ý:** B phù hợp với cách dùng chỉ đọc và nhận `Map<Integer, String>`. A yêu cầu kiểu chính xác; C mô tả nơi ghi các giá trị `Number`/`CharSequence`.

### Bài 3 — Mở rộng ví dụ nhiều tầng

Tạo thêm:

```java
Map<Long, StringBuilder> another =
        new LinkedHashMap<Long, StringBuilder>();
another.put(5L, new StringBuilder("Hi"));
```

Viết một hàm nhận **một danh sách gồm các map có thể khác nhau về kiểu khóa và giá trị**, và tính tổng `longValue()` của khóa cộng độ dài `CharSequence` của giá trị. Cân nhắc khác biệt giữa:

- `List<? extends Map<? extends Number, ? extends CharSequence>>`: giúp nhận một danh sách vốn có kiểu phần tử cụ thể, như `List<Map<Integer, String>>`.
- `List<Map<? extends Number, ? extends CharSequence>>`: cho phép thêm các map kiểu khóa/giá trị khác nhau vào **chính danh sách này**, trong phạm vi giới hạn.

**Bài làm gợi ý:** Dùng `List<Map<? extends Number, ? extends CharSequence>>` khi bạn tự dựng một list chứa cả `Map<Integer, String>` và `Map<Long, StringBuilder>`; dùng tham số dạng wildcard ngoài khi muốn nhận các list được khai báo với những kiểu phần tử cụ thể khác nhau.

### Bài 4 — Giải thích yêu cầu quan hệ kiểu

Tại sao hàm sau có thể sao chép dữ liệu giữa `List<Integer>` và `List<Number>`?

```java
static <T> void appendAll(
        List<? extends T> source,
        List<? super T> destination) {
    for (T value : source) {
        destination.add(value);
    }
}
```

Hãy thử thay `List<? super T> destination` thành `List<? extends T> destination` và đọc lỗi biên dịch tại `destination.add(value)`. Giải thích bằng PECS.

### Bài 5 — Đọc cú pháp nhiều tham số

Giải thích ý nghĩa của chữ ký sau:

```java
static <K extends Number, V extends CharSequence>
void inspect(List<? extends Map<? extends K, ? extends V>> data) {
    for (Map<? extends K, ? extends V> map : data) {
        System.out.println(map.size());
    }
}
```

Hãy phân biệt:

- `<K extends Number, V extends CharSequence>`: **hai biến kiểu có tên**, mỗi biến có một bound.
- `Map<? extends K, ? extends V>`: **hai wildcard** để chấp nhận subtype của hai biến kiểu.
- `List<? extends Map<...>>`: wildcard ở **tầng List**, cho phép đọc phần tử với kiểu phù hợp.

## 11. Checklist kiến thức

Sau bài này, bạn cần tự giải thích được:

1. Vì sao `Map<Integer, String>` không phải subtype của `Map<Number, CharSequence>`.
2. Vì sao phải dùng **hai wildcard** khi muốn nới lỏng độc lập kiểu khóa và kiểu giá trị.
3. Vì sao `Map<? extends K, ? extends V>` phù hợp để **đọc**, còn `Map<? super K, ? super V>` phù hợp để **ghi**.
4. Khi nào cần `<K, V>` để liên kết cùng các kiểu giữa hai tham số của phương thức.
5. Khác nhau giữa wildcard **bên trong Map** và wildcard **bên ngoài List**.
6. Vì sao không được dùng raw type hoặc ép kiểu unchecked để né những lỗi invariance thông thường.
7. Vì sao an toàn kiểu của generic không có nghĩa dữ liệu hợp lệ, không null hay thread-safe.

### Tài liệu chính thức tham khảo

- [Java Language Specification, `4.5 Parameterized Types](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5) — kiểu có tham số, tính tương thích và cách kiểm tra kiểu.
- [Java Language Specification, `4.5.1 Type Arguments](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.5.1) — wildcard và quan hệ containment.
- [Java Language Specification, `5.1.10 Capture Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.10) — cách compiler xử lý các kiểu chưa biết do wildcard.
- [Java Language Specification, `8.4.4 Generic Methods](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.4) — khai báo các tham số kiểu của phương thức.
- [API `Map<K, V>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html) — hợp đồng `Map` và `Map.Entry`.
- [API `List<E>` — JDK 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html) — các thao tác đọc, ghi và phần tử generic.

**Điểm cốt lõi:** Một kiểu generic có nhiều tham số như `Map<K, V>` cho phép bạn chọn wildcard **riêng cho từng vị trí**. Khi các vị trí phải phối hợp giữa nhiều đối số phương thức, đặt tên tham số kiểu `<K, V>` rồi kết hợp `? extends` và `? super` theo hướng dữ liệu. Cách thiết kế này tiếp tục có giá trị trong Java hiện đại.
