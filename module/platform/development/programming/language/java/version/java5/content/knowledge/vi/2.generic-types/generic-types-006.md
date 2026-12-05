# Kiểu generic lồng nhau trong List và Map

> **Chương:** Kiểu generic  
> **Phạm vi:** Generic types được bổ sung từ Java 5 và tiếp tục là nền tảng của Java hiện đại. Bài này tập trung vào cách đọc, khai báo, sử dụng và thiết kế các cấu trúc `List`, `Map` có kiểu generic lồng nhau; những API xuất hiện ở các phiên bản Java sau sẽ được ghi rõ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân tích được kiểu ở **từng tầng** của `List<List<T>>`, `Map<K, List<V>>`, `Map<K1, Map<K2, V>>` và `List<Map<K, V>>`.
2. Khởi tạo, thêm dữ liệu, truy xuất và duyệt các collection lồng nhau một cách an toàn kiểu.
3. Hiểu tại sao generic types mặc định **bất biến theo kiểu** (*invariant*) và khi nào cần wildcard `? extends` hoặc `? super`.
4. Xử lý đúng trường hợp không có khóa, danh sách rỗng, `null` và các collection có thể sửa đổi.
5. Phân biệt việc tạo view không cho sửa, bản sao nông và bản sao độc lập ở các tầng collection.
6. Tránh sử dụng raw types, cast thiếu kiểm soát và các mô hình lồng nhau quá sâu gây khó bảo trì.

Kiến thức trong bài chuẩn bị trực tiếp cho generic collections, các phương thức generic, wildcard và những API chuẩn như `List`, `Map`; cách tư duy này cũng áp dụng khi xử lý kết quả bất đồng bộ hoặc dữ liệu được nhóm trong ứng dụng Java hiện đại.

## 2. Đọc đúng cú pháp generic lồng nhau

Generic type cho phép đặt **một kiểu dữ liệu làm đối số kiểu** của lớp hoặc interface generic khác:

```java
List<String> names;                           // Danh sách String
List<List<String>> groups;                    // Danh sách các danh sách String
Map<String, List<Integer>> scoresByStudent;   // Mã học viên -> danh sách điểm
Map<String, Map<String, Integer>> inventory;  // Kho -> (mã hàng -> số lượng)
List<Map<String, String>> rows;               // Danh sách bản ghi dạng ánh xạ
```

Các khai báo trên minh họa **kiểu**; chúng chưa tạo đối tượng. Trong đó:

- `List<E>` có một tham số kiểu `E` biểu thị kiểu **phần tử**.
- `Map<K, V>` có hai tham số kiểu: `K` cho **khóa**, `V` cho **giá trị**.
- Kiểu `E` hoặc `V` hoàn toàn có thể là một generic type khác. Mỗi cặp `<...>` tạo thêm một tầng khai báo kiểu.
- `>>` đóng hai cấp generic liên tiếp; không phải phép toán dịch bit trong ngữ cảnh khai báo này.

Ví dụ, `Map<String, List<Integer>>` nên được đọc **từ ngoài vào trong**:

```text
Map<
    String,           // Kiểu của khóa
    List<Integer>     // Kiểu của giá trị
         └── Integer  // Kiểu của từng phần tử trong giá trị List
>
```

Một bản đồ dữ liệu tương ứng có thể trông như sau:

```text
scoresByStudent
├── "SV001" → [8, 9, 10]
└── "SV002" → [7, 8]
```

Ở đây, `scoresByStudent.get("SV001")` có kiểu tĩnh là `List<Integer>`; còn `scoresByStudent.get("SV001").get(0)` có kiểu tĩnh là `Integer`. Lưu ý phép gọi `Map.get(...)` **có thể trả về `null`**, nên chuỗi gọi thứ hai chỉ an toàn nếu khóa tồn tại và giá trị không null.

### Kiểu tham chiếu và diamond operator

Đối số kiểu của generic phải là **kiểu tham chiếu**; do đó dùng `Integer` thay vì `int`, `Long` thay vì `long`. Autoboxing/unboxing được Java 5 hỗ trợ nhưng không làm `List<int>` trở thành hợp lệ.

```java
List<List<Integer>> numbers = new ArrayList<>();
Map<String, List<Integer>> points = new HashMap<>();
```

Cú pháp `<>` bên phải là **diamond operator** có từ Java 7, giúp trình biên dịch suy luận các đối số kiểu từ ngữ cảnh bên trái. Bản thân generic types lồng nhau đã có từ Java 5. Trong Java hiện đại, nên dùng diamond khi kiểu đã rõ để mã dễ đọc.

## 3. `List<List<T>>`: danh sách các nhóm

Kiểu `List<List<String>>` phù hợp khi cần giữ nhiều nhóm theo thứ tự, và trong mỗi nhóm có một danh sách phần tử cũng theo thứ tự. Ví dụ: danh sách các chủ đề học, mỗi chủ đề gồm nhiều bài.

Ví dụ hoàn chỉnh trong tệp `NestedListExample.java`, chạy với Java 9 trở lên:

```java
import java.util.ArrayList;
import java.util.List;

public class NestedListExample {
    public static void main(String[] args) {
        List<List<String>> lessonsByTrack = new ArrayList<>();

        lessonsByTrack.add(new ArrayList<>(List.of("Generics", "Enum")));
        lessonsByTrack.add(new ArrayList<>(List.of("Executor", "Future")));

        // Lấy một nhóm; kiểu trả về là List<String>.
        List<String> firstTrack = lessonsByTrack.get(0);
        firstTrack.add("Annotation");

        // Duyệt từng nhóm, sau đó duyệt từng bài trong nhóm.
        for (int groupIndex = 0; groupIndex < lessonsByTrack.size(); groupIndex++) {
            List<String> track = lessonsByTrack.get(groupIndex);
            System.out.println("Nhóm " + (groupIndex + 1) + ":");
            for (String lesson : track) {
                System.out.println("- " + lesson);
            }
        }

        int totalLessons = 0;
        for (List<String> track : lessonsByTrack) {
            totalLessons += track.size();
        }
        System.out.println("Tổng số bài: " + totalLessons); // 5
    }
}
```

Ví dụ dùng `List.of(...)` (Java 9) để tạo dữ liệu ban đầu. Vì `List.of(...)` trả về một danh sách không thể sửa đổi cấu trúc, mỗi nhóm được bọc bởi `new ArrayList<>(...)` trước khi cần gọi `add(...)`. Vòng lặp `for-each` được giới thiệu trong Java 5 và vẫn rất thích hợp cho việc duyệt collection.

### Phân biệt chính xác hai tầng

| Biểu thức | Kiểu kết quả | Ý nghĩa |
| --- | --- | --- |
| `lessonsByTrack` | `List<List<String>>` | Toàn bộ các nhóm |
| `lessonsByTrack.get(0)` | `List<String>` | Một nhóm |
| `lessonsByTrack.get(0).get(0)` | `String` | Một bài |
| `lessonsByTrack.size()` | `int` | Số nhóm |
| `lessonsByTrack.get(0).size()` | `int` | Số bài trong nhóm đầu |

Lỗi phổ biến là nhầm kích thước của danh sách ngoài với tổng số phần tử ở tất cả danh sách trong. Ngoài ra, `get(index)` có thể ném `IndexOutOfBoundsException` nếu chỉ số không hợp lệ; một phần tử trong danh sách ngoài cũng **có thể là null** nếu bạn chủ động cho phép thêm null.

**Khi nào không nên dùng?** Nếu mỗi nhóm có tên, ID, ngày tạo hoặc nhiều thuộc tính nghiệp vụ, một lớp hoặc `record` có tên trường rõ ràng thường dễ hiểu hơn việc ngầm quy ước rằng “phần tử ở vị trí 0 là tên, vị trí 1 là điểm”. `record` là tính năng Java mới hơn, không phải tính năng Java 5.

## 4. `Map<K, List<V>>`: một khóa, nhiều giá trị

Đây là dạng phổ biến cho quan hệ **một - nhiều**: một phòng ban có nhiều nhân viên, một chủ đề có nhiều bài học, một học viên có nhiều điểm.

Ví dụ hoàn chỉnh trong `MapOfListsExample.java`:

```java
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class MapOfListsExample {
    private static void addLesson(
            Map<String, List<String>> lessonsByTopic,
            String topic,
            String lesson) {
        lessonsByTopic
                .computeIfAbsent(topic, ignored -> new ArrayList<>())
                .add(lesson);
    }

    public static void main(String[] args) {
        Map<String, List<String>> lessonsByTopic = new LinkedHashMap<>();

        addLesson(lessonsByTopic, "Generic", "List<T>");
        addLesson(lessonsByTopic, "Generic", "Map<K, V>");
        addLesson(lessonsByTopic, "Concurrency", "Future");

        // entrySet() trả về các cặp khóa/giá trị có kiểu rõ ràng.
        for (Map.Entry<String, List<String>> entry
                : lessonsByTopic.entrySet()) {
            System.out.println(entry.getKey() + ": " + entry.getValue());
        }

        // Đọc an toàn khi khóa chưa tồn tại.
        List<String> missing = lessonsByTopic.getOrDefault(
                "Networking", List.of());
        System.out.println(missing.size()); // 0
    }
}
```

Kết quả:

```text
Generic: [List<T>, Map<K, V>]
Concurrency: [Future]
0
```

Trong ví dụ:

- `LinkedHashMap` giữ thứ tự chèn của các mục, giúp kết quả duyệt ổn định. `HashMap` không cam kết thứ tự duyệt.
- `computeIfAbsent` (Java 8) chỉ tạo một `ArrayList` mới khi chưa có giá trị phù hợp cho khóa đó; sau đó `add` phần tử.
- `getOrDefault` (Java 8) trả về giá trị mặc định khi khóa **không có trong map**; phương thức **không tự thêm** khóa hoặc giá trị mặc định vào map.
- `List.of()` (Java 9) tạo danh sách rỗng không thể sửa đổi; phù hợp để làm kết quả đọc mặc định.
- `Map.Entry<String, List<String>>` mô tả đúng kiểu của một cặp khóa/giá trị khi duyệt `entrySet()`. Bản thân `Map` không triển khai `Iterable` nên không dùng trực tiếp `for (Entry e : map)`.

### Vì sao `computeIfAbsent` hữu ích?

Nếu không dùng `computeIfAbsent`, có thể viết cách dài hơn:

```java
List<String> group = lessonsByTopic.get(topic);
if (group == null) {
    group = new ArrayList<>();
    lessonsByTopic.put(topic, group);
}
group.add(lesson);
```

Đoạn này là **mảnh mã minh họa** khi `lessonsByTopic`, `topic` và `lesson` đã được khai báo. Với `Map` cho phép giá trị null, cả hai kiểu viết cần có quy ước dữ liệu rõ ràng: một khóa đang ánh xạ tới `null` sẽ được `computeIfAbsent` xem là ứng viên để tính lại giá trị. Nếu hàm ánh xạ trả về `null`, phương thức không tạo giá trị mới, và thao tác `.add(...)` tiếp theo có thể gây lỗi. Trong thiết kế dữ liệu kiểu `Map<K, List<V>>`, thường nên quy ước **giá trị của từng khóa là danh sách khác null**; dùng danh sách rỗng khi thực sự muốn lưu một nhóm chưa có phần tử.

### Tránh sửa nhầm giá trị mặc định

```java
// Không có khóa "Unknown":
lessonsByTopic.getOrDefault("Unknown", new ArrayList<>())
              .add("Generics");
// Chỉ sửa danh sách tạm; map vẫn không có khóa "Unknown".
```

Để thêm vào map, hãy dùng `computeIfAbsent` hoặc chủ động `put`. Nếu chỉ đọc, `getOrDefault(key, List.of())` thường đủ.

## 5. `Map<K1, Map<K2, V>>`: tra cứu qua hai khóa

Sử dụng khi một khóa cấp một dẫn tới một map cấp hai. Ví dụ `Map<String, Map<String, Integer>>` mô tả **mã kho → (mã sản phẩm → số lượng tồn)**:

```text
stockByWarehouse
├── "KHO-HCM"
│   ├── "SKU-01" → 12
│   └── "SKU-02" → 5
└── "KHO-HN"
    └── "SKU-01" → 8
```

Ví dụ hoàn chỉnh trong `NestedMapExample.java`, dùng các API hiện đại nhưng khai báo kiểu vẫn là generic types Java 5:

```java
import java.util.HashMap;
import java.util.Map;

public class NestedMapExample {
    private static void receive(
            Map<String, Map<String, Integer>> stockByWarehouse,
            String warehouse,
            String sku,
            int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        stockByWarehouse
                .computeIfAbsent(warehouse, ignored -> new HashMap<>())
                .merge(sku, quantity, Integer::sum);
    }

    private static int quantityOf(
            Map<String, Map<String, Integer>> stockByWarehouse,
            String warehouse,
            String sku) {
        Map<String, Integer> stockBySku =
                stockByWarehouse.getOrDefault(warehouse, Map.of());
        return stockBySku.getOrDefault(sku, 0);
    }

    public static void main(String[] args) {
        Map<String, Map<String, Integer>> stock = new HashMap<>();

        receive(stock, "KHO-HCM", "SKU-01", 10);
        receive(stock, "KHO-HCM", "SKU-01", 2);
        receive(stock, "KHO-HN", "SKU-01", 8);

        System.out.println(quantityOf(stock, "KHO-HCM", "SKU-01")); // 12
        System.out.println(quantityOf(stock, "KHO-HCM", "SKU-99")); // 0
        System.out.println(quantityOf(stock, "KHO-DN", "SKU-01"));  // 0
    }
}
```

`Map.merge` và `computeIfAbsent` được giới thiệu ở Java 8; `Map.of()` được giới thiệu ở Java 9. `Integer::sum` là method reference (Java 8), biểu thị hàm cộng hai giá trị `Integer`.

**Phân biệt truy xuất và cập nhật:** `getOrDefault(warehouse, Map.of())` phù hợp để **đọc** khi kho không tồn tại; kết quả mặc định `Map.of()` không thể thêm phần tử. Để **cập nhật**, dùng `computeIfAbsent` trên map ngoài để có một map trong có thể sửa đổi.

Ở đây, giá trị `0` được dùng theo quy ước nghiệp vụ “không có bản ghi tồn kho nghĩa là số lượng bằng không”. Không phải mọi miền dữ liệu đều có quy ước như vậy: nếu cần phân biệt *không có dữ liệu* và *số lượng bằng không*, phải dùng biểu diễn khác hoặc kiểm tra `containsKey`.

## 6. `List<Map<K, V>>`: danh sách các bản ghi dạng ánh xạ

Đảo thứ tự lồng nhau sẽ thay đổi mô hình dữ liệu:

- `Map<String, List<String>>`: một khóa ánh xạ tới **nhiều phần tử**.
- `List<Map<String, String>>`: có **nhiều bản ghi**; mỗi bản ghi là một map các trường.

```java
import java.util.List;
import java.util.Map;

public class RowListExample {
    public static void main(String[] args) {
        List<Map<String, String>> auditRows = List.of(
                Map.of("action", "LOGIN", "user", "An"),
                Map.of("action", "LOGOUT", "user", "Binh")
        );

        for (Map<String, String> row : auditRows) {
            System.out.println(row.get("user") + " -> " + row.get("action"));
        }
    }
}
```

Kết quả:

```text
An -> LOGIN
Binh -> LOGOUT
```

Kiểu `List<Map<String, String>>` hữu ích cho dữ liệu có tập trường linh hoạt, ví dụ kết quả truy vấn được đưa về dạng key-value hoặc dữ liệu cần biến đổi tạm. Tuy nhiên, sai tên khóa như `row.get("usr")` vẫn biên dịch và trả về `null`. Nếu các trường đã cố định, nên dùng một lớp hoặc `record` có trường định kiểu rõ ràng thay cho “stringly typed” maps.

## 7. Tại sao các kiểu lồng nhau không tự động thay thế cho nhau?

Generic types trong Java về cơ bản là **invariant**: mặc dù `Integer` là subtype của `Number`, `List<Integer>` **không** là subtype của `List<Number>`.

```java
List<Integer> integers = new ArrayList<>();
// List<Number> numbers = integers;  // LỖI BIÊN DỊCH
```

Nếu phép gán này được cho phép, người dùng `numbers` có thể thêm một `Double` vào danh sách vốn chỉ cho phép `Integer`; an toàn kiểu sẽ bị phá vỡ.

**Quy tắc này áp dụng ở mọi tầng lồng nhau**:

```java
List<List<Integer>> integerGroups = new ArrayList<>();

// Sai: List<List<Integer>> không phải List<List<Number>>.
// List<List<Number>> numberGroups = integerGroups;

// Cũng sai: outer List vẫn invariant dù inner List dùng wildcard.
// List<List<? extends Number>> groups = integerGroups;
```

Điều thứ hai thường gây ngạc nhiên. `List<Integer>` có thể dùng ở vị trí `List<? extends Number>`, nhưng **không vì thế** mà `List<List<Integer>>` tự động trở thành `List<List<? extends Number>>`: bạn còn một lớp `List` bên ngoài cần xét.

### 7.1. Đọc dữ liệu lồng nhau bằng `? extends`

Nếu chỉ cần **đọc** các nhóm số thuộc nhiều subtype khác nhau, hãy mô tả chính xác wildcard ở cả những tầng cần sự linh hoạt:

```java
List<List<Integer>> integerGroups = List.of(
        List.of(1, 2),
        List.of(3)
);

List<? extends List<? extends Number>> groups = integerGroups;

Number first = groups.get(0).get(0);
System.out.println(first); // 1

// groups.add(List.of(4)); // Không được: kiểu phần tử thực tế ở tầng ngoài chưa biết
// groups.get(0).add(4);   // Không được: kiểu phần tử thực tế ở tầng trong chưa biết
```

Một `List<? extends Number>` cho phép đọc phần tử dưới kiểu `Number`; không cho thêm một giá trị số cụ thể khác `null`, vì kiểu phần tử chính xác có thể là `Integer`, `Double`, v.v.

Tương tự, bạn có thể dùng view chỉ đọc theo kiểu giá trị của một map:

```java
Map<String, List<Integer>> counts = Map.of(
        "Monday", List.of(1, 2)
);

Map<String, ? extends List<? extends Number>> view = counts;
Number firstCount = view.get("Monday").get(0);
```

`Map<String, List<? extends Number>>` **không** nhận trực tiếp `Map<String, List<Integer>>`, vì tham số kiểu **giá trị** của `Map` vẫn invariant. Cần `? extends` ở vị trí giá trị của map nếu muốn view linh hoạt như trên.

### 7.2. `? super` dùng để nhận dữ liệu

Ngược lại, khi một collection cần **nhận thêm** các giá trị kiểu `Integer`, có thể dùng:

```java
List<Number> destination = new ArrayList<>();
List<? super Integer> receiver = destination;
receiver.add(10);

Object item = receiver.get(0); // Chỉ chắc chắn đọc được kiểu Object
```

Ghi nhớ quy tắc **PECS — Producer Extends, Consumer Super**:

| Công việc | Kiểu tham số thường phù hợp | Hệ quả |
| --- | --- | --- |
| Chỉ đọc giá trị kiểu `T` từ nguồn | `? extends T` | Đọc dưới kiểu `T`; không thêm giá trị `T` bất kỳ |
| Thêm giá trị kiểu `T` vào đích | `? super T` | Có thể thêm `T`; đọc ra dưới kiểu an toàn chung là `Object` |

Đây là **quy tắc thiết kế API**, không phải yêu cầu phải đặt wildcard vào mọi biến. Với biến nội bộ có kiểu chính xác, `List<Integer>` thường đơn giản hơn.

### 7.3. Hàm generic xử lý nhiều tầng linh hoạt

Ví dụ `flatten` biến các danh sách con thành một danh sách phẳng, nhưng không ép buộc mọi caller dùng đúng `List<List<T>>`:

```java
import java.util.ArrayList;
import java.util.List;

public class FlattenExample {
    public static <T> List<T> flatten(
            List<? extends List<? extends T>> groups) {
        List<T> result = new ArrayList<>();
        for (List<? extends T> group : groups) {
            result.addAll(group);
        }
        return result;
    }

    public static void main(String[] args) {
        List<List<Integer>> source = List.of(
                List.of(10, 20),
                List.of(30)
        );

        List<Number> flattened = flatten(source);
        System.out.println(flattened); // [10, 20, 30]
    }
}
```

`T` là tham số kiểu của **phương thức**. Wildcard ngoài cho phép nhận các kiểu danh sách con phù hợp; wildcard trong cho phép đọc các phần tử là subtype của `T`. Phương thức không sửa các nhóm đầu vào mà xây dựng một danh sách kết quả mới.

## 8. Xử lý `null`, dữ liệu rỗng và thao tác với cấu trúc lồng nhau

Có ít nhất ba tình huống khác nhau:

| Tình huống | Ví dụ | Cách hiểu |
| --- | --- | --- |
| Không có khóa | `map.get("A") == null` | Có thể không tồn tại khóa; cũng có thể có khóa ánh xạ tới null với map cho phép null |
| Có khóa và danh sách rỗng | `map.get("A").isEmpty()` | Nhóm tồn tại nhưng hiện chưa có phần tử; chỉ gọi được nếu giá trị khác null |
| Có phần tử null trong danh sách | `list.get(0) == null` | Một số implementation cho phép; việc truy xuất tiếp vào phần tử cần kiểm tra |

Không phải implementation nào cũng cho phép null: `List.of(...)`, `Map.of(...)` và `List.copyOf(...)` / `Map.copyOf(...)` **không chấp nhận null** ở các vị trí tương ứng. `HashMap` cho phép khóa null và giá trị null, nhưng `ConcurrentHashMap` thì không. Nên chọn một quy ước rõ ràng ngay tại ranh giới dữ liệu.

Ví dụ đọc an toàn khi quy ước **mọi giá trị trong map đều là List khác null**:

```java
List<String> lessons = lessonsByTopic.getOrDefault(
        "Nonexistent", List.of()
);
for (String lesson : lessons) {
    System.out.println(lesson);
}
```

Nếu hệ thống cho phép ánh xạ khóa tới `null`, `getOrDefault` không đủ để thay thế mọi null: phương thức trả về giá trị null thực tế khi khóa có mặt và ánh xạ tới null. Khi đó hãy chuẩn hóa dữ liệu đầu vào hoặc kiểm tra tường minh trước khi sử dụng.

Nếu dùng `Integer`, `Long` v.v. trong collection, giá trị null khi **unboxing** về `int` hay `long` có thể gây `NullPointerException`. Đây là một lý do để tránh lưu null tùy tiện trong cấu trúc generic lồng nhau.

## 9. Tham chiếu chia sẻ, bản sao nông và tính bất biến

Các `List` và `Map` thường lưu **tham chiếu tới đối tượng**. Vì vậy, collection lồng nhau có thể bị thay đổi gián tiếp qua một tham chiếu khác.

```java
List<String> inner = new ArrayList<>(List.of("A"));
List<List<String>> outer = new ArrayList<>();
outer.add(inner);

inner.add("B");
System.out.println(outer.get(0)); // [A, B]
```

### 9.1. Không thể sửa tầng ngoài chưa chắc đã an toàn ở tầng trong

```java
Map<String, List<String>> mutable = new HashMap<>();
mutable.put("Java", new ArrayList<>(List.of("Generics")));

Map<String, List<String>> shallowCopy = Map.copyOf(mutable);
mutable.get("Java").add("Enum");

System.out.println(shallowCopy.get("Java")); // [Generics, Enum]
// shallowCopy.put("Other", List.of("X"));    // UnsupportedOperationException
```

`Map.copyOf(...)` (Java 10) tạo một map không thể sửa đổi, với các ánh xạ khóa–giá trị được sao chép ở mức cấu trúc map. Tuy nhiên, **đối tượng danh sách dùng làm giá trị vẫn là cùng đối tượng**; sửa danh sách đó từ tham chiếu khác vẫn hiển thị qua bản sao map. Việc một tầng không thể sửa không khiến tất cả các tầng hay các phần tử bên trong trở thành bất biến.

`Collections.unmodifiableMap(original)` tạo **view không cho sửa** trên map gốc: các thay đổi thực hiện qua tham chiếu tới map gốc có thể vẫn xuất hiện trong view. Khác với trường hợp đó, `Map.copyOf(original)` tạo bản sao cấu trúc map. Cả hai cách đều chưa tự sao chép những đối tượng có thể sửa đổi được lưu làm giá trị.

### 9.2. Tạo snapshot không thể sửa ở hai tầng map/list

Khi giá trị chỉ là các `String` bất biến, có thể sao chép danh sách ở tầng trong trước, rồi khóa cấu trúc map ngoài:

```java
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public class SnapshotExample {
    static Map<String, List<String>> snapshot(
            Map<String, List<String>> source) {
        Map<String, List<String>> copied = new LinkedHashMap<>();

        for (Map.Entry<String, List<String>> entry : source.entrySet()) {
            copied.put(entry.getKey(), List.copyOf(entry.getValue()));
        }

        return Map.copyOf(copied);
    }

    public static void main(String[] args) {
        Map<String, List<String>> source = new LinkedHashMap<>();
        source.put("Java", new java.util.ArrayList<>(List.of("Generic")));

        Map<String, List<String>> frozen = snapshot(source);
        source.get("Java").add("Enum");

        System.out.println(frozen.get("Java")); // [Generic]
    }
}
```

Lưu ý:

- `List.copyOf` và `Map.copyOf` yêu cầu dữ liệu không có `null` ở các vị trí tương ứng. Các lệnh thay đổi cấu trúc snapshot sẽ gây `UnsupportedOperationException`.
- `Map.copyOf` **không cam kết duy trì thứ tự duyệt của `LinkedHashMap`**. Nếu thứ tự chèn là yêu cầu của API, có thể trả về `Collections.unmodifiableMap(new LinkedHashMap<>(copied))` từ một map riêng không để lộ tham chiếu thay cho `Map.copyOf(copied)`.
- Đoạn mã sao chép các **collection**, không tự sao chép sâu trạng thái của phần tử. Với đối tượng phần tử có thể thay đổi, cần chiến lược copy/immutability riêng.
- Đây là ví dụ về snapshot trong bối cảnh không có luồng khác đồng thời sửa dữ liệu nguồn. Không suy ra rằng `copyOf` tự xử lý mọi vấn đề đồng thời.

Nguyên tắc thiết kế: làm rõ collection thuộc quyền sở hữu của thành phần nào, có cho caller sửa không, và có cần snapshot độc lập hay chỉ cần view.

## 10. Type erasure và an toàn kiểu khi dữ liệu đến từ bên ngoài

Generics trong Java chủ yếu được trình biên dịch dùng để kiểm tra kiểu. Với **type erasure**, nhiều thông tin về đối số kiểu không thể được kiểm tra trực tiếp bằng `instanceof` lúc chạy.

```java
Object unknown = List.of(List.of("Java"));

if (unknown instanceof List<?>) {
    System.out.println("Đây là một List");
}

// Không hợp lệ: runtime không kiểm tra được toàn bộ generic arguments.
// if (unknown instanceof List<List<String>>) { ... }
```

Việc đối tượng là một `List<?>` **không chứng minh** phần tử của nó cũng là `List<String>`. Nếu dữ liệu có nguồn từ JSON, reflection, một API không định kiểu hoặc raw collection, cần xác minh từng tầng thay vì cast tùy tiện.

Ví dụ kiểm tra hai tầng bằng pattern matching cho `instanceof` (Java 16):

```java
static boolean isListOfStringLists(Object value) {
    if (!(value instanceof List<?> outer)) {
        return false;
    }

    for (Object row : outer) {
        if (!(row instanceof List<?> inner)) {
            return false;
        }
        for (Object cell : inner) {
            if (!(cell instanceof String)) {
                return false;
            }
        }
    }
    return true;
}
```

Đây là **kiểm tra cấu trúc tại thời điểm gọi**, chưa tạo ra bảo đảm rằng đối tượng đầu vào sẽ không bị thay đổi sau khi kiểm tra. Nếu cần giữ dữ liệu đã xác thực, nên chuyển từng phần tử sang cấu trúc dữ liệu mới với kiểu rõ ràng và quyền sửa đổi được kiểm soát.

Tránh dùng raw types như `List` hoặc `Map` không có tham số kiểu trong mã mới; chúng đánh mất nhiều kiểm tra lúc biên dịch và có thể gây lỗi `ClassCastException` ở vị trí rất xa nơi dữ liệu sai được đưa vào. Không nên chữa lỗi generic bằng `(List<List<String>>) (Object) value`: cách này chỉ che giấu rủi ro.

## 11. Chọn cấu trúc lồng nhau hợp lý

| Bài toán | Kiểu nên cân nhắc | Vì sao |
| --- | --- | --- |
| Nhiều nhóm độc lập, thứ tự các nhóm quan trọng | `List<List<T>>` | Truy cập theo nhóm/vị trí; nhóm và phần tử đều có thứ tự |
| Một khóa có nhiều giá trị | `Map<K, List<V>>` | Tra một khóa, lấy danh sách các giá trị liên quan |
| Tra cứu theo hai chiều khóa | `Map<K1, Map<K2, V>>` | Tra khóa cấp một, sau đó khóa cấp hai |
| Danh sách bản ghi với các trường linh hoạt | `List<Map<K, V>>` | Mỗi bản ghi có nhiều cặp khóa/giá trị |
| Bản ghi có các thuộc tính được định nghĩa cố định | `List<DomainType>` | Tên trường, kiểu và bất biến nghiệp vụ rõ ràng hơn |

Không phải cứ lồng sâu hơn là tốt hơn. Chẳng hạn `Map<String, List<Map<String, List<Integer>>>>` vẫn có thể hợp lệ nhưng khó giải thích, khó kiểm tra `null` và khó diễn đạt quy tắc nghiệp vụ. Khi cấu trúc bắt đầu cần nhiều ghi chú để hiểu “phần tử trong cùng đại diện cho gì”, hãy cân nhắc tạo class/record cho một thực thể có tên.

### Những nguyên tắc thực hành

1. **Đọc kiểu từ ngoài vào trong.** Xác định rõ kiểu khóa, kiểu giá trị, kiểu phần tử của từng tầng trước khi viết mã.
2. **Khai báo qua interface.** Dùng `List` và `Map` ở kiểu biến/tham số; chọn `ArrayList`, `HashMap` hoặc `LinkedHashMap` theo yêu cầu thực tế.
3. **Phân biệt thao tác đọc và cập nhật.** `getOrDefault` trả dữ liệu dự phòng; `computeIfAbsent` có thể tạo cấu trúc con khi cần.
4. **Giữ hợp đồng null rõ ràng.** Không giả định `Map.get` luôn trả danh sách; không tự động unbox wrapper có thể null.
5. **Dùng wildcard có mục đích.** Với API đọc dữ liệu từ nhiều subtype, xét `? extends`; với API nhận dữ liệu, xét `? super`. Mỗi tầng generic có quy tắc variance riêng.
6. **Chỉ trả collection có thể sửa khi chủ ý cho phép sửa.** Nếu trả snapshot, cần kiểm soát các tầng lồng nhau và các đối tượng phần tử còn có thể thay đổi.
7. **Không tự coi collections thông thường là thread-safe.** `ArrayList` và `HashMap` không tự bảo vệ việc đọc/ghi đồng thời; dùng cấu trúc và chiến lược đồng bộ phù hợp khi có nhiều luồng cùng truy cập, đặc biệt ở nhiều tầng.

## 12. Bài tập tự thực hành

**Bài 1 — Danh sách nhóm:** Tạo `List<List<Integer>>` gồm ba nhóm điểm. Viết phương thức tính tổng số phần tử và phương thức trả về giá trị lớn nhất trong toàn bộ các nhóm. Quy định cách trả kết quả nếu tất cả nhóm đều rỗng.

**Bài 2 — Nhóm theo khóa:** Tạo `Map<String, List<String>>` biểu diễn danh sách bài học theo chủ đề. Viết `addLesson` bằng `computeIfAbsent`, in kết quả qua `entrySet()`, rồi thử truy xuất một khóa chưa tồn tại.

**Bài 3 — Hai cấp khóa:** Với `Map<String, Map<String, Integer>>`, viết các thao tác tăng số lượng sản phẩm, lấy số lượng theo hai khóa và phân biệt “không có bản ghi” với “có bản ghi số lượng 0”.

**Bài 4 — Wildcard:** Giải thích tại sao `List<List<Integer>>` không thể gán cho `List<List<Number>>`; sau đó viết một phương thức chỉ đọc nhận được các nhóm `Integer` hoặc `Double` mà không dùng raw type.

**Bài 5 — Snapshot:** Chứng minh bằng một ví dụ rằng `Map.copyOf(map)` chưa đủ nếu value là `ArrayList` có thể sửa. Viết hàm tạo snapshot độc lập ở tầng map và list, rồi thử sửa nguồn để kiểm tra.

### Tự kiểm tra nhanh

- [ ] Giải thích chính xác kiểu của `map.get(key)` khi `map` có kiểu `Map<String, List<Integer>>`.
- [ ] Phân biệt `List<List<T>>` với `Map<K, List<T>>` theo hình dạng dữ liệu.
- [ ] Dùng `computeIfAbsent` để thêm một phần tử vào danh sách được lưu trong map.
- [ ] Biết vì sao `List<List<Integer>>` không tự trở thành `List<List<Number>>`.
- [ ] Đọc được `List<? extends List<? extends Number>>` và hiểu giới hạn khi thêm phần tử.
- [ ] Nêu được khác biệt giữa bản sao map, collection view không cho sửa và sao chép các tầng collection con.
- [ ] Không dùng `instanceof List<List<String>>` hoặc cast không kiểm soát để “xác nhận” kiểu generic lúc chạy.

## Tài liệu tham khảo

- [Java Language Specification — Types, Values, and Variables](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html): tham số kiểu, parameterized types, subtype và wildcard.
- [Java Language Specification — Type Erasure](https://docs.oracle.com/javase/specs/jls/se25/html/jls-4.html#jls-4.6): nguyên lý type erasure.
- [Java SE API — `List`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/List.html): hợp đồng danh sách, `of` và `copyOf`.
- [Java SE API — `Map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): `getOrDefault`, `computeIfAbsent`, `merge`, `of` và `copyOf`.
- [Dev.java — Generics](https://dev.java/learn/generics/): kiến thức generics áp dụng với Java hiện đại.

> **Ghi nhớ:** Generic lồng nhau không tạo ra một loại collection đặc biệt; đó là cách kết hợp các hợp đồng kiểu đã có. Thiết kế tốt bắt đầu từ mô hình dữ liệu, giới hạn quyền sửa và tính an toàn kiểu ở **tất cả các tầng**.
