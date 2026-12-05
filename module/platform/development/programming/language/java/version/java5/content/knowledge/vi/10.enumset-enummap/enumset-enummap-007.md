# Mục đích và kiểu khóa của EnumMap trong Java

## 1. Khi nào cần EnumMap?

Giả sử hệ thống xử lý yêu cầu có bốn trạng thái: `DRAFT`, `REVIEW`, `APPROVED` và `REJECTED`. Mỗi trạng thái cần một cấu hình riêng, chẳng hạn thời hạn xử lý tối đa (SLA) tính bằng giờ. Ta có thể dùng `if/else` hoặc `switch`, nhưng khi nhiệm vụ chính là **lưu và tra cứu dữ liệu theo trạng thái**, một bảng ánh xạ thường dễ cập nhật và sử dụng hơn:

```text
DRAFT     -> 24 giờ
REVIEW    ->  8 giờ
APPROVED  ->  0 giờ
REJECTED  ->  4 giờ
```

Trong Java, `EnumMap` được thiết kế riêng cho tình huống đó: **khóa là các hằng của cùng một kiểu `enum`, còn giá trị có thể là bất kỳ kiểu tham chiếu thích hợp nào**.

`EnumMap` ra đời cùng Java 5 và vẫn là một lựa chọn hữu ích trong Java hiện đại. Nó kết hợp sự an toàn kiểu của `enum` với giao diện `Map` quen thuộc, thuận tiện cho ánh xạ trạng thái sang chính sách, cấu hình, thông điệp, hành động hoặc dữ liệu thống kê.

Đây là một phần của chương **EnumSet và EnumMap** trong module `JAVA_VERSION_JAVA5`. Trọng tâm của bài là mục đích sử dụng, ràng buộc **kiểu khóa** và những cách sử dụng còn phù hợp trong ứng dụng Java hiện nay.

## 2. EnumMap là gì?

`java.util.EnumMap` là một triển khai của giao diện `Map`, có khai báo kiểu tổng quát:

```java
public class EnumMap<K extends Enum<K>, V> extends AbstractMap<K, V>
```

Có hai tham số kiểu:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `K` | Kiểu khóa; bắt buộc là một kiểu `enum` cụ thể | `OrderStatus`, `Priority`, `DayOfWeek` |
| `V` | Kiểu giá trị; có thể là một kiểu tham chiếu phù hợp | `String`, `Integer`, `Duration`, `Policy` |
| `K extends Enum<K>` | Ràng buộc tại lúc biên dịch: khóa thuộc một kiểu liệt kê | Chấp nhận `EnumMap<OrderStatus, String>`; không chấp nhận `EnumMap<String, String>` |

Ví dụ:

```java
enum OrderStatus {
    NEW, PAID, SHIPPED, COMPLETED, CANCELLED
}

EnumMap<OrderStatus, String> labels = new EnumMap<>(OrderStatus.class);
labels.put(OrderStatus.NEW, "Mới tạo");
labels.put(OrderStatus.PAID, "Đã thanh toán");

System.out.println(labels.get(OrderStatus.PAID)); // Đã thanh toán
```

Điểm khác biệt đáng chú ý:

- `HashMap<K, V>` có thể dùng nhiều loại khóa, miễn tuân thủ các yêu cầu về `equals()` và `hashCode()`.
- `EnumMap<K, V>` dành riêng cho **một tập khóa hữu hạn đã biết trước**: các hằng của một kiểu `enum`.
- `EnumMap` vẫn là một `Map` thông thường đối với mã sử dụng: hỗ trợ `put`, `get`, `remove`, `containsKey`, `entrySet`, `computeIfAbsent` và các thao tác khác theo hợp đồng `Map`.

Trong triển khai JDK, `EnumMap` có thể dùng vị trí hằng enum để lưu dữ liệu rất gọn. Lập trình viên **không cần và không nên** tự dùng `ordinal()` làm khóa số thay cho hằng enum. Việc truyền trực tiếp khóa kiểu enum dễ đọc hơn và tránh lỗi do thay đổi thứ tự khai báo.

## 3. Quy tắc cốt lõi: mọi khóa phải thuộc cùng một kiểu enum

Đây là đặc tính quan trọng nhất khi chọn `EnumMap`.

```java
enum Priority {
    LOW, MEDIUM, HIGH
}

enum Status {
    OPEN, CLOSED
}

EnumMap<Priority, String> messages = new EnumMap<>(Priority.class);
messages.put(Priority.HIGH, "Xử lý ngay");

// Không biên dịch được: Status.CLOSED không phải Priority.
// messages.put(Status.CLOSED, "Đã đóng");

// Không biên dịch được: String không thỏa K extends Enum<K>.
// EnumMap<String, String> invalid = new EnumMap<>(String.class);
```

### 3.1. Vì sao kiểu khóa phải thống nhất?

Các hằng `LOW`, `MEDIUM` và `HIGH` thuộc **cùng kiểu** `Priority`. Do tập giá trị và thứ tự khai báo đã xác định, `EnumMap` có thể tổ chức dữ liệu hiệu quả theo loại enum đó.

Một `EnumMap<Priority, String>` không thể vừa chứa `Priority.HIGH` vừa chứa `Status.CLOSED`. Kiểu khóa của map không phải “hằng enum bất kỳ”, mà là **một kiểu enum cụ thể**. Ràng buộc `K extends Enum<K>` giúp trình biên dịch phát hiện phần lớn trường hợp truyền nhầm khóa trước khi chạy ứng dụng.

### 3.2. Ràng buộc tại lúc biên dịch và kiểm tra lúc chạy

Kiểm tra generic giúp ngăn lời gọi `put` sai kiểu khi sử dụng `EnumMap<Priority, String>` đúng cách. Tuy nhiên, Java có *type erasure* và có thể gặp mã dùng kiểu thô (*raw type*) hoặc ép kiểu không an toàn. Khi đó, bản thân `EnumMap` vẫn kiểm tra khóa của thao tác thêm dữ liệu.

Ví dụ mang tính cảnh báo:

```java
EnumMap<Priority, String> safe = new EnumMap<>(Priority.class);

// Không nên dùng raw type: bỏ qua bảo vệ của generic.
// EnumMap raw = safe;
// raw.put(Status.OPEN, "Sai kiểu"); // ClassCastException khi chạy
```

Trong mã ứng dụng hiện đại, hãy khai báo đầy đủ tham số kiểu và tránh raw type. `EnumMap` không phải một map có thể chứa hỗn hợp mọi `enum`.

### 3.3. Kiểu giá trị không bị giới hạn là enum

Chỉ `K` chịu ràng buộc enum; `V` có thể là bất kỳ kiểu tham chiếu thích hợp nào:

```java
EnumMap<Priority, Integer> retryLimit = new EnumMap<>(Priority.class);
EnumMap<Priority, String> displayName = new EnumMap<>(Priority.class);
EnumMap<Priority, Boolean> requiresApproval = new EnumMap<>(Priority.class);
```

Với giá trị số hoặc boolean, Java thực hiện boxing để lưu `Integer`, `Boolean` vào map. Có thể dùng kiểu giá trị là một record, lớp cấu hình hoặc đối tượng nghiệp vụ khi dữ liệu phức tạp hơn.

## 4. Cách khởi tạo và vì sao phải biết lớp enum

Cách phổ biến, rõ ràng nhất là truyền đối tượng `Class` của kiểu khóa vào constructor:

```java
EnumMap<Priority, Integer> map = new EnumMap<>(Priority.class);
```

Tại thời điểm mới tạo, `map` có thể **rỗng**, nhưng đã biết bộ khóa hợp lệ chính là các hằng `Priority`. Đây là lợi thế quan trọng của constructor nhận `Class<K>`.

| Cách khởi tạo | Khi nào dùng | Lưu ý |
| --- | --- | --- |
| `new EnumMap<>(Priority.class)` | Tạo map mới từ đầu | Dùng được kể cả khi map ban đầu rỗng |
| `new EnumMap<>(existingEnumMap)` | Sao chép một `EnumMap` | Giữ được kiểu khóa của enum kể cả khi nguồn rỗng |
| `new EnumMap<>(existingMap)` | Chuyển từ một `Map` khác có khóa enum | Nếu nguồn không phải `EnumMap`, cần ít nhất một entry để xác định kiểu enum |

Ví dụ sao chép:

```java
EnumMap<Priority, Integer> original = new EnumMap<>(Priority.class);
original.put(Priority.LOW, 3);
original.put(Priority.HIGH, 1);

EnumMap<Priority, Integer> copy = new EnumMap<>(original);
copy.put(Priority.MEDIUM, 2);

// original vẫn không có khóa MEDIUM.
System.out.println(original.containsKey(Priority.MEDIUM)); // false
System.out.println(copy.containsKey(Priority.MEDIUM));     // true
```

Đây là **bản sao nông** (*shallow copy*): cấu trúc ánh xạ được sao chép, nhưng nếu giá trị là đối tượng có thể thay đổi thì các map vẫn có thể tham chiếu đến cùng những đối tượng giá trị.

Cẩn thận khi sao chép từ một `Map` thông thường đang rỗng:

```java
Map<Priority, Integer> empty = new HashMap<>();

// Hợp lệ về cú pháp, nhưng ném IllegalArgumentException lúc chạy:
// new EnumMap<>(empty);

// Cách rõ ràng để tạo EnumMap rỗng:
EnumMap<Priority, Integer> configured = new EnumMap<>(Priority.class);
```

Constructor nhận `Map` phải suy ra kiểu enum từ dữ liệu nếu nguồn không phải `EnumMap`. Với một map rỗng thông thường, nó không có khóa nào để suy ra kiểu. Truyền `Priority.class` giải quyết trực tiếp vấn đề.

## 5. Những đặc điểm quan trọng của khóa và giá trị

### 5.1. Không chấp nhận khóa null, nhưng chấp nhận giá trị null

`EnumMap` **không cho phép thêm ánh xạ có khóa `null`**:

```java
EnumMap<Priority, String> notes = new EnumMap<>(Priority.class);

// notes.put(null, "Không xác định"); // Ném NullPointerException
```

Các thao tác tra cứu như `get(null)` hoặc `containsKey(null)` không thêm phần tử mới và trả về lần lượt `null` hoặc `false`. Dù vậy, nếu dữ liệu đầu vào không được phép là null, nên kiểm tra từ ranh giới API để thông báo lỗi rõ ràng.

Ngược lại, **giá trị null được phép**:

```java
notes.put(Priority.HIGH, null);

System.out.println(notes.containsKey(Priority.HIGH)); // true
System.out.println(notes.get(Priority.HIGH));         // null
System.out.println(notes.containsKey(Priority.LOW));  // false
System.out.println(notes.get(Priority.LOW));          // null
```

Vì `get(...)` đều có thể trả về `null` cho **khóa vắng mặt** và **khóa có ánh xạ tới giá trị null**, hãy dùng `containsKey(...)` khi cần phân biệt hai trạng thái.

Phân biệt này cũng quan trọng với các API như `computeIfAbsent`: một khóa đang ánh xạ tới `null` vẫn có thể kích hoạt hàm tạo giá trị mới.

### 5.2. Thứ tự duyệt theo thứ tự khai báo enum

`EnumMap` duyệt khóa theo **thứ tự tự nhiên của enum**, tức thứ tự các hằng được khai báo. Thứ tự này **không phụ thuộc** vào thứ tự gọi `put`.

```java
enum Stage {
    DRAFT, REVIEW, APPROVED, REJECTED
}

EnumMap<Stage, Integer> limits = new EnumMap<>(Stage.class);
limits.put(Stage.REJECTED, 4);
limits.put(Stage.REVIEW, 8);
limits.put(Stage.DRAFT, 24);
limits.put(Stage.APPROVED, 0);

for (Stage stage : limits.keySet()) {
    System.out.println(stage);
}
```

Kết quả:

```text
DRAFT
REVIEW
APPROVED
REJECTED
```

`keySet()`, `values()` và `entrySet()` của `EnumMap` duyệt theo thứ tự khóa như trên. Điều này hữu ích khi in bảng cấu hình hoặc báo cáo theo trình tự nghiệp vụ được xác định trong enum.

Nếu muốn thứ tự nghiệp vụ khác thứ tự khai báo, nên thiết kế một tiêu chí sắp xếp riêng khi xuất dữ liệu; không giả định `EnumMap` giữ thứ tự chèn như `LinkedHashMap`.

### 5.3. Map không tự có đủ mọi khóa

Khi khởi tạo `new EnumMap<>(Stage.class)`, map **chưa chứa** entry nào. Biết tập khóa hợp lệ không đồng nghĩa với việc tự tạo giá trị cho tất cả khóa:

```java
EnumMap<Stage, Integer> limits = new EnumMap<>(Stage.class);

System.out.println(limits.size());                     // 0
System.out.println(limits.containsKey(Stage.DRAFT));   // false
System.out.println(limits.get(Stage.DRAFT));           // null
```

Nếu nghiệp vụ yêu cầu mọi trạng thái có cấu hình, hãy điền dữ liệu đầy đủ và xác thực trước khi đưa map vào sử dụng. Ví dụ:

```java
for (Stage stage : Stage.values()) {
    if (!limits.containsKey(stage)) {
        throw new IllegalStateException("Thiếu cấu hình cho " + stage);
    }
}
```

Trong nhiều hệ thống, việc bỏ sót một trạng thái khi thêm hằng enum là rủi ro quan trọng. `EnumMap` **không cung cấp kiểm tra đầy đủ ở thời điểm biên dịch** như một `switch expression` liệt kê hết các hằng; vì vậy cần kiểm tra riêng khi nghiệp vụ yêu cầu.

## 6. Ví dụ hoàn chỉnh: cấu hình SLA theo trạng thái

Tệp `EnumMapDemo.java` dưới đây minh họa constructor nhận lớp enum, thêm dữ liệu theo thứ tự bất kỳ, duyệt theo thứ tự khai báo và phân biệt khóa vắng mặt với giá trị null.

```java
import java.util.EnumMap;
import java.util.Map;

public class EnumMapDemo {

    enum Stage {
        DRAFT, REVIEW, APPROVED, REJECTED
    }

    public static void main(String[] args) {
        // Kiểu khóa Stage được ấn định ngay cả khi map còn rỗng.
        EnumMap<Stage, Integer> slaHours = new EnumMap<>(Stage.class);

        // Cố ý thêm khác thứ tự khai báo enum.
        slaHours.put(Stage.REJECTED, 4);
        slaHours.put(Stage.REVIEW, 8);
        slaHours.put(Stage.DRAFT, 24);
        slaHours.put(Stage.APPROVED, 0);

        for (Map.Entry<Stage, Integer> entry : slaHours.entrySet()) {
            System.out.println(entry.getKey() + "=" + entry.getValue());
        }

        System.out.println("SLA REVIEW: " + slaHours.get(Stage.REVIEW));

        EnumMap<Stage, String> owners = new EnumMap<>(Stage.class);
        owners.put(Stage.REVIEW, null);

        System.out.println("Có REVIEW: " + owners.containsKey(Stage.REVIEW));
        System.out.println("Có DRAFT: " + owners.containsKey(Stage.DRAFT));
        System.out.println("Owner REVIEW: " + owners.get(Stage.REVIEW));
    }
}
```

Biên dịch và chạy với JDK hiện đại:

```bash
javac EnumMapDemo.java
java EnumMapDemo
```

Kết quả:

```text
DRAFT=24
REVIEW=8
APPROVED=0
REJECTED=4
SLA REVIEW: 8
Có REVIEW: true
Có DRAFT: false
Owner REVIEW: null
```

Giải thích:

1. `new EnumMap<>(Stage.class)` tạo một map rỗng và xác định chính xác kiểu khóa.
2. Các lệnh `put` chỉ chấp nhận khóa kiểu `Stage`; `Integer` là kiểu giá trị của `slaHours`.
3. Dù thêm `REJECTED` trước, vòng lặp `entrySet()` vẫn bắt đầu bằng `DRAFT` theo thứ tự định nghĩa enum.
4. `owners.put(Stage.REVIEW, null)` tạo một ánh xạ có thật. Vì vậy `containsKey(Stage.REVIEW)` trả `true`, còn `get(Stage.REVIEW)` trả `null`.
5. `owners.get(Stage.DRAFT)` cũng sẽ trả `null`, nhưng `containsKey(Stage.DRAFT)` trả `false` do không có entry.

## 7. EnumMap khác EnumSet và các Map thông dụng thế nào?

`EnumMap` và `EnumSet` được giới thiệu trong Java 5, đều hướng tới việc khai thác kiểu enum. Chúng giải quyết **hai bài toán khác nhau**.

| Cấu trúc | Đại diện cho | Ví dụ | Chọn khi |
| --- | --- | --- | --- |
| `EnumMap<Stage, Integer>` | Ánh xạ **hằng enum → giá trị** | `REVIEW → 8` giờ | Mỗi trạng thái có một dữ liệu đi kèm |
| `EnumSet<Stage>` | Một **tập các hằng enum** | `{REVIEW, APPROVED}` | Cần kiểm tra trạng thái có thuộc một nhóm hay không |
| `HashMap<Stage, Integer>` | Map khóa tổng quát, ở đây chọn khóa enum | `REVIEW → 8` giờ | Cần hành vi của map tổng quát hoặc không thể ràng buộc toàn bộ khóa về một enum |
| `Map<String, Integer>` | Ánh xạ khóa chuỗi | `"REVIEW" → 8` giờ | Dữ liệu từ bên ngoài còn ở dạng chuỗi, chưa hoặc không thể chuyển thành enum |

Ví dụ nếu chỉ cần biết những trạng thái được phép chỉnh sửa:

```java
EnumSet<Stage> editable = EnumSet.of(Stage.DRAFT, Stage.REVIEW);

System.out.println(editable.contains(Stage.DRAFT));    // true
System.out.println(editable.contains(Stage.APPROVED)); // false
```

Không cần tạo `EnumMap<Stage, Boolean>` chỉ để biểu diễn một **tập trạng thái được bật** khi `EnumSet` đã truyền tải đúng ý nghĩa. Ngược lại, nếu từng trạng thái có mức giới hạn, thông báo hoặc policy khác nhau thì `EnumMap` là lựa chọn phù hợp hơn.

### Vì sao thường ưu tiên EnumMap hơn HashMap với khóa enum?

Với tập khóa là các hằng enum, `EnumMap` thường có bộ nhớ gọn và thao tác tra cứu hiệu quả; cấu trúc được tối ưu cho tập khóa nhỏ, cố định về số loại hằng. Nó còn đảm bảo thứ tự duyệt theo thứ tự khai báo enum, trong khi `HashMap` không đảm bảo thứ tự duyệt.

Tuy nhiên, đừng chọn cấu trúc chỉ dựa vào khẳng định hiệu năng tuyệt đối. Cần xét ý nghĩa nghiệp vụ, yêu cầu thứ tự, đặc tính đồng thời và đo đạc nếu ứng dụng nhạy cảm về hiệu năng.

## 8. Các quy tắc thiết kế khi dùng EnumMap hiện nay

### 8.1. Giữ kiểu enum tại ranh giới xử lý

Nếu đầu vào đến từ JSON, cấu hình, API hoặc database ở dạng chuỗi, hãy chuyển đổi và kiểm tra hợp lệ tại ranh giới hệ thống, sau đó dùng enum trong logic nội bộ.

```java
String input = "REVIEW";
Stage stage = Stage.valueOf(input); // Hợp lệ nếu tên đúng chính xác.
Integer hours = slaHours.get(stage);
```

`Stage.valueOf(...)` phân biệt chữ hoa và chữ thường, đồng thời ném `IllegalArgumentException` nếu tên không tồn tại. Với dữ liệu bên ngoài không tin cậy, cần xử lý lỗi chuyển đổi; không tự coi mọi chuỗi là khóa hợp lệ. Nếu cần mã định danh ổn định bên ngoài, nên định nghĩa mã nghiệp vụ tường minh thay vì dựa vào `ordinal()`.

### 8.2. Định nghĩa rõ chính sách khi thiếu entry

Với yêu cầu “mỗi trạng thái phải có SLA”, không nên im lặng coi `null` là số không:

```java
static int requiredSla(EnumMap<Stage, Integer> map, Stage stage) {
    Integer hours = map.get(stage);
    if (hours == null) {
        throw new IllegalStateException("Thiếu SLA cho trạng thái " + stage);
    }
    return hours;
}
```

Đoạn trên áp dụng khi **giá trị null cũng không hợp lệ** theo quy định nghiệp vụ. Nếu null là một giá trị hợp lệ và có ý nghĩa riêng, hãy dùng `containsKey` để phân biệt thiếu entry.

### 8.3. Cẩn thận khi công khai map có thể thay đổi

`EnumMap` là một collection **có thể thay đổi**; nơi nhận được tham chiếu có thể gọi `put`, `remove` hoặc `clear`. Nếu muốn cung cấp cấu hình chỉ đọc, có thể sao chép rồi bọc map:

```java
import java.util.Collections;
import java.util.Map;

Map<Stage, Integer> published =
    Collections.unmodifiableMap(new EnumMap<>(slaHours));
```

Đoạn này ngăn người dùng sửa cấu trúc của `published` và giữ một bản sao tách biệt với `slaHours` tại thời điểm tạo. Đây vẫn là **sao chép nông**: nếu giá trị là đối tượng mutable, các đối tượng đó có thể bị thay đổi từ tham chiếu khác.

### 8.4. Không giả định EnumMap tự an toàn cho nhiều luồng

`EnumMap` không tự đồng bộ. Nếu nhiều luồng cùng truy cập và có luồng thay đổi cấu trúc map, cần đồng bộ bên ngoài hoặc tổ chức cơ chế công bố dữ liệu phù hợp. Một cách phổ biến với cấu hình tra cứu là **xây dựng đầy đủ trước khi sử dụng**, sau đó chỉ đọc thông qua một bản sao chỉ đọc được công bố an toàn.

Các iterator của `EnumMap` có đặc tính *weakly consistent*: chúng không ném `ConcurrentModificationException` khi map thay đổi trong lúc duyệt, nhưng điều đó **không có nghĩa map thread-safe** và không bảo đảm mỗi thay đổi đều xuất hiện trong kết quả duyệt.

### 8.5. Không coi thứ tự enum là mã dữ liệu bền vững

`EnumMap` dùng thứ tự khai báo hằng để duyệt; việc sắp xếp lại hằng có thể thay đổi thứ tự kết quả. Đừng lưu `ordinal()` của enum trong cơ sở dữ liệu hoặc gửi qua API như mã định danh ổn định, vì mã số đó phụ thuộc thứ tự khai báo.

Tùy hệ thống, tên hằng cũng có thể đổi khi refactor. Nếu cần hợp đồng trao đổi dữ liệu dài hạn, định nghĩa mã chuỗi hoặc mã số riêng cho từng hằng và quản lý tương thích rõ ràng.

## 9. Những lỗi thường gặp và cách tránh

| Sai lầm | Hệ quả | Cách làm đúng |
| --- | --- | --- |
| Cố dùng `EnumMap<String, V>` | Lỗi biên dịch do kiểu khóa không phải enum | Khai báo `EnumMap<MyEnum, V>` |
| Truyền hằng của enum khác cho `put` | Lỗi kiểu tại biên dịch, hoặc `ClassCastException` nếu phá vỡ generic bằng raw type | Dùng một kiểu enum thống nhất |
| Gọi `put(null, value)` | `NullPointerException` | Kiểm tra khóa đầu vào, loại bỏ null hoặc xử lý trước khi đưa vào map |
| Dùng `get(key) == null` để kết luận khóa không tồn tại | Sai khi map chứa ánh xạ có giá trị null | Dùng `containsKey(key)` |
| Tin rằng constructor tạo sẵn mọi entry | Thiếu cấu hình mà không phát hiện | Thêm dữ liệu và kiểm tra đủ mọi hằng khi cần |
| Khởi tạo `new EnumMap<>(emptyOrdinaryMap)` | `IllegalArgumentException` lúc chạy | Truyền `MyEnum.class` khi tạo map rỗng |
| Dùng `ordinal()` làm khóa số thay vì enum | Dễ hỏng khi thêm hoặc đổi thứ tự hằng | Dùng trực tiếp hằng enum |
| Dùng chung một map mutable cho nhiều luồng mà không phối hợp | Có thể xuất hiện race condition | Đồng bộ hoặc công bố cấu hình bất biến, an toàn |

## 10. Bài tập tự kiểm tra

Cho đoạn chương trình:

```java
enum Channel {
    EMAIL, SMS, PUSH
}

EnumMap<Channel, String> template = new EnumMap<>(Channel.class);
template.put(Channel.PUSH, "Push template");
template.put(Channel.EMAIL, null);
```

Hãy trả lời:

1. `template.size()` bằng bao nhiêu? `template.containsKey(Channel.SMS)` trả về gì?
2. `template.get(Channel.EMAIL)` và `template.get(Channel.SMS)` đều cho kết quả nào? Làm thế nào phân biệt hai trường hợp?
3. Khi duyệt `template.keySet()`, `EMAIL` hay `PUSH` xuất hiện trước? Vì sao?
4. Nếu thay `Channel.class` bằng `String.class` trong constructor thì có biên dịch được không?
5. Nếu muốn lưu nhóm các kênh đang bật mà **không có giá trị đi kèm**, nên chọn `EnumMap<Channel, Boolean>` hay `EnumSet<Channel>`?

**Gợi ý đáp án:**

1. `size() == 2`; `containsKey(Channel.SMS) == false`.
2. Cả hai lời gọi `get` trả `null`. `containsKey(Channel.EMAIL)` là `true`, còn `containsKey(Channel.SMS)` là `false`.
3. `EMAIL` xuất hiện trước `PUSH`, theo thứ tự khai báo enum, dù `PUSH` được thêm vào map trước.
4. Không. `EnumMap<Channel, String>` yêu cầu kiểu khóa `Channel` và constructor cần `Class<Channel>`.
5. `EnumSet<Channel>` thể hiện đúng tập kênh bật và rõ nghĩa hơn.

## 11. Tài liệu tham khảo

- [Java SE API — EnumMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): ràng buộc khóa enum, constructor, thứ tự duyệt, hỗ trợ null và tính đồng thời.
- [Java SE API — EnumSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): tập hằng enum dùng cho bài toán kiểm tra thành viên.
- [Java SE API — Map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): hợp đồng và các thao tác map thông dụng.
- [Java Language Specification — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): đặc điểm kiểu enum và các hằng enum.

**Điểm cần nhớ:** `EnumMap<K, V>` phục vụ ánh xạ **các hằng của cùng một kiểu enum** sang giá trị. Luôn khai báo đúng kiểu khóa, ưu tiên constructor `new EnumMap<>(MyEnum.class)` khi tạo mới, lưu ý khóa không được null nhưng giá trị có thể null, và hiểu rằng kết quả duyệt theo thứ tự khai báo enum. Khi chỉ cần một tập hằng không kèm giá trị, `EnumSet` thường phù hợp hơn.
