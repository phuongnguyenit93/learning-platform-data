# Thứ tự duyệt và quy tắc `null` của `EnumMap`

## 1. Vấn đề cần hiểu

`EnumMap<K, V>` là một `Map` chuyên biệt khi **mọi khóa đều thuộc cùng một kiểu `enum`**. Được cung cấp từ Java 5, `EnumMap` vẫn rất hữu ích trong Java hiện đại cho bảng cấu hình theo trạng thái, thông báo theo mức độ, quy tắc xử lý theo vai trò hoặc ánh xạ giữa các giá trị enum với dữ liệu nghiệp vụ.

So với một `Map` tổng quát, `EnumMap` có hai hợp đồng quan trọng cần hiểu trước khi sử dụng:

1. **Thứ tự duyệt được xác định bởi thứ tự khai báo các hằng enum**, không phải thứ tự gọi `put()`, không phải thứ tự chữ cái và cũng không phụ thuộc giá trị `V`.
2. **Khóa `null` không được phép đưa vào map, nhưng giá trị `null` được phép**. Vì vậy `get(key) == null` có thể có hai nghĩa: không có ánh xạ cho khóa hoặc có ánh xạ với giá trị `null`.

Cả hai đặc điểm này là hành vi được tài liệu API Java quy định, chứ không phải sự tình cờ của một bản JDK. Bài học tập trung vào cách đọc, kiểm tra và thiết kế code dựa trên những hợp đồng đó.

**Mục tiêu:** Sau khi học, bạn có thể dự đoán thứ tự của `keySet()`, `values()` và `entrySet()`; phân biệt khóa không tồn tại với khóa ánh xạ đến `null`; sử dụng các API tiện ích mà không che giấu ý nghĩa `null`; và tránh hiểu sai về iteration khi có thay đổi đồng thời.

## 2. Ví dụ chạy độc lập: Thêm sai thứ tự vẫn duyệt theo khai báo

Xét một enum về giai đoạn xử lý công việc:

```java
import java.util.EnumMap;
import java.util.Map;

enum Stage {
    NEW,
    RUNNING,
    DONE,
    FAILED
}

public final class EnumMapOrderDemo {
    public static void main(String[] args) {
        EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);

        // Cố ý thêm không theo thứ tự khai báo.
        labels.put(Stage.FAILED, "Lỗi");
        labels.put(Stage.DONE, null);
        labels.put(Stage.NEW, "Mới");

        for (Map.Entry<Stage, String> e : labels.entrySet()) {
            System.out.println(e.getKey() + " -> " + e.getValue());
        }
    }
}
```

Kết quả:

```text
NEW -> Mới
DONE -> null
FAILED -> Lỗi
```

Ở đây:

- `Stage.RUNNING` không xuất hiện vì **chưa có ánh xạ** trong map.
- `Stage.DONE` **vẫn xuất hiện** dù giá trị của khóa là `null`.
- `Stage.FAILED` được thêm đầu tiên nhưng lại được duyệt cuối cùng vì nằm cuối danh sách enum.
- `EnumMap` chỉ chứa **những khóa đã được ánh xạ**, không tự khởi tạo một entry cho mọi hằng enum.

Bạn có thể lưu ví dụ trong tệp `EnumMapOrderDemo.java`, biên dịch bằng `javac EnumMapOrderDemo.java` và chạy `java EnumMapOrderDemo`.

## 3. Thứ tự duyệt của `EnumMap` hoạt động thế nào?

### 3.1. Thứ tự tự nhiên của khóa enum chính là thứ tự khai báo

Với định nghĩa:

```java
enum Stage {
    NEW,       // ordinal() = 0
    RUNNING,   // ordinal() = 1
    DONE,      // ordinal() = 2
    FAILED     // ordinal() = 3
}
```

Các phép duyệt `EnumMap<Stage, ?>` trả về entry theo thứ tự `NEW`, `RUNNING`, `DONE`, `FAILED` **trong số các khóa hiện có**.

Ví dụ map chỉ chứa `FAILED`, `DONE` và `NEW` thì duyệt theo `NEW`, `DONE`, `FAILED`, không có `RUNNING`.

Thứ tự này không đổi chỉ vì bạn:

- Thêm khóa theo thứ tự bất kỳ.
- Cập nhật giá trị của khóa đã tồn tại.
- Ánh xạ một khóa sang `null`.
- Xóa rồi thêm lại cùng một khóa.

Nhưng nếu **đổi thứ tự khai báo hằng trong enum**, thứ tự duyệt `EnumMap` cũng thay đổi. Vì vậy không nên dùng vị trí duyệt như một mã nghiệp vụ lâu dài hoặc cam kết định dạng dữ liệu bên ngoài khi thứ tự enum chưa được xem là một phần của hợp đồng.

### 3.2. Ba collection view phản ánh cùng thứ tự khóa

Các phương thức `keySet()`, `values()` và `entrySet()` là **view được hậu thuẫn bởi map**; khi duyệt, chúng tuân theo thứ tự khóa enum:

| Phương thức | Kiểu kết quả | Trình tự duyệt |
| --- | --- | --- |
| `keySet()` | `Set<Stage>` | Các khóa đang có, theo thứ tự khai báo của `Stage` |
| `values()` | `Collection<String>` | Các giá trị ứng với từng khóa theo thứ tự khai báo |
| `entrySet()` | `Set<Map.Entry<Stage, String>>` | Các cặp khóa-giá trị theo thứ tự khai báo của khóa |

Ví dụ, với map ở phần 2:

```java
System.out.println(labels.keySet());  // [NEW, DONE, FAILED]
System.out.println(labels.values());  // [Mới, null, Lỗi]
System.out.println(labels);           // {NEW=Mới, DONE=null, FAILED=Lỗi}
```

`values()` ở đây là phương thức của giao diện `Map`: nó trả về **collection các giá trị đã ánh xạ**, không phải `Stage.values()` (phương thức sinh cho enum, trả về **mảng tất cả hằng enum**).

```java
Stage[] allStages = Stage.values();  // NEW, RUNNING, DONE, FAILED
System.out.println(allStages.length);  // 4
System.out.println(labels.size());     // 3
```

Số hằng trong enum và số entry thực tế của `EnumMap` là hai đại lượng khác nhau.

### 3.3. View là dữ liệu đang sống, không phải bản chụp bất biến

`keySet()`, `values()` và `entrySet()` phản ánh thay đổi sau đó của map. Việc xóa phần tử qua view tương ứng có thể xóa luôn ánh xạ trong map.

```java
EnumMap<Stage, Integer> scores = new EnumMap<>(Stage.class);
scores.put(Stage.NEW, 10);

java.util.Set<Stage> keys = scores.keySet();
System.out.println(keys); // [NEW]

scores.put(Stage.DONE, 30);
System.out.println(keys); // [NEW, DONE] - view phản ánh cập nhật

keys.remove(Stage.NEW);
System.out.println(scores.containsKey(Stage.NEW)); // false
```

Nếu cần tập entry **ổn định khi map tiếp tục thay đổi**, hãy tạo bản sao riêng:

```java
EnumMap<Stage, Integer> snapshot = new EnumMap<>(scores);
```

Bản sao tách biệt các ánh xạ khỏi map gốc; tuy nhiên đây là **sao chép nông**: các đối tượng value mutable vẫn có thể được dùng chung giữa hai map. Cần đồng bộ bên ngoài khi sao chép từ map đang có luồng khác ghi.

### 3.4. So với các map khác

| Cấu trúc | Quy tắc thứ tự đáng dựa vào | Khi phù hợp |
| --- | --- | --- |
| `EnumMap<Stage, V>` | Thứ tự **khai báo hằng enum** | Tra cứu theo khóa enum, duyệt trạng thái có thứ tự tự nhiên |
| `HashMap<Stage, V>` | **Không bảo đảm thứ tự duyệt** | Map tổng quát, không cần thứ tự |
| `LinkedHashMap<Stage, V>` | Thứ tự chèn mặc định, hoặc thứ tự truy cập nếu cấu hình | Khi nghiệp vụ yêu cầu thứ tự chèn/truy cập |
| `TreeMap<Stage, V>` | Thứ tự sắp xếp theo comparator hoặc thứ tự tự nhiên | Khi cần sắp xếp bằng quy tắc chung |
| `EnumSet<Stage>` | Thứ tự khai báo enum | Khi chỉ cần một **tập hằng**, không gắn giá trị `V` |

`EnumMap` có cấu trúc lưu trữ chuyên biệt dựa trên mảng và thường gọn, hiệu quả với tập khóa enum cố định; các thao tác cơ bản có thời gian gần `O(1)` theo hợp đồng API. Tuy nhiên việc chọn nó trước hết nên dựa vào **đúng mô hình khóa và đúng ngữ nghĩa thứ tự**.

## 4. Quy tắc `null`: Khóa bị cấm, giá trị được phép

Đây là khác biệt phải ghi nhớ:

- **`null` key:** không được chèn vào `EnumMap`.
- **`null` value:** được chèn và lưu bình thường.

Xét:

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);

labels.put(Stage.NEW, "Mới"); // Hợp lệ
labels.put(Stage.DONE, null); // Hợp lệ

// labels.put(null, "Không rõ"); // Ném NullPointerException
```

Theo tài liệu API `EnumMap`, việc **chèn** khóa `null` ném `NullPointerException`; còn việc **kiểm tra hoặc xóa** khóa `null` được hỗ trợ bình thường, không tự ném ngoại lệ chỉ vì đối số `null`.

| Thao tác | Kết quả điển hình | Ý nghĩa |
| --- | --- | --- |
| `labels.put(null, "X")` | `NullPointerException` | Không cho phép chèn `null` key |
| `labels.put(Stage.DONE, null)` | Hợp lệ | Cho phép `null` value |
| `labels.get(null)` | `null` | Không có ánh xạ cho khóa `null` |
| `labels.containsKey(null)` | `false` | Không có khóa `null` trong map |
| `labels.remove(null)` | `null` | Không có gì để xóa |
| `labels.containsValue(null)` | `true` nếu có ít nhất một value `null` | Tìm theo giá trị |
| `labels.get(Stage.DONE)` | `null` | Có thể là ánh xạ `DONE -> null` |
| `labels.get(Stage.RUNNING)` | `null` | Có thể là chưa có khóa `RUNNING` |

Những thao tác trên là đặc điểm cụ thể của `EnumMap`. Không nên suy rộng kết quả `get(null)` hay `remove(null)` sang mọi implementation của `Map`.

### 4.1. Hai tình huống khác nhau nhưng `get()` cùng trả `null`

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.get(Stage.DONE));          // null
System.out.println(labels.containsKey(Stage.DONE));  // true

System.out.println(labels.get(Stage.RUNNING));       // null
System.out.println(labels.containsKey(Stage.RUNNING)); // false
```

Nhìn một mình `get()`, bạn **không thể phân biệt**:

1. Khóa có trong map nhưng giá trị được gán `null`.
2. Khóa không có trong map.

Hãy dùng `containsKey()` khi sự khác biệt có ý nghĩa nghiệp vụ:

```java
static String describe(
        EnumMap<Stage, String> labels,
        Stage stage) {

    if (!labels.containsKey(stage)) {
        return "Chưa cấu hình";
    }
    String value = labels.get(stage);
    return value == null ? "Được cấu hình để ẩn" : value;
}
```

Ở đây ta đang **quy ước**: không có key = chưa cấu hình, key có value `null` = đã cấu hình để ẩn. Đây là ví dụ thiết kế hợp lệ khi sự phân biệt đó thật sự có ý nghĩa; nếu cả hai trạng thái đều là “không có nhãn”, tốt hơn nên giữ một quy tắc đơn giản và nhất quán.

### 4.2. `getOrDefault()` không thay thế value `null`

Trong `Map`, `getOrDefault(key, fallback)` trả fallback **khi không có ánh xạ**, không phải khi giá trị của ánh xạ là `null`.

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.getOrDefault(Stage.DONE, "Mặc định"));
// null: khóa DONE tồn tại và đang được ánh xạ tới null.

System.out.println(labels.getOrDefault(Stage.RUNNING, "Mặc định"));
// Mặc định: khóa RUNNING không tồn tại.
```

Nếu nghiệp vụ coi cả “chưa có ánh xạ” và “đã ánh xạ `null`” như cần fallback, hãy xử lý giá trị kết quả một cách tường minh:

```java
String label = labels.get(Stage.DONE);
String visible = label != null ? label : "Mặc định";
```

Lưu ý cách này cố ý **gộp** hai trạng thái. Nếu cần phân biệt, dùng `containsKey()` như phần 4.1.

### 4.3. Giá trị `null` vẫn là một entry thật

Một key ánh xạ đến `null`:

- Được tính vào `size()`.
- Xuất hiện trong `keySet()`, `entrySet()` và cả trong trình tự `values()`.
- Được tính là “có key” khi gọi `containsKey(key)`.
- Có thể bị xóa qua `remove(key)` dù kết quả `remove` trả về `null`.

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

System.out.println(labels.size());                   // 1
System.out.println(labels.entrySet());               // [DONE=null]
System.out.println(labels.containsValue(null));      // true

String removed = labels.remove(Stage.DONE);          // null
System.out.println(removed);                         // null
System.out.println(labels.containsKey(Stage.DONE));   // false
System.out.println(labels.size());                    // 0
```

**Hệ quả:** `put()` và `remove()` trả về `null` cũng không đủ để suy ra trước đó key có tồn tại hay không. Nếu cần phân biệt, kiểm tra `containsKey()` **trước khi** sửa map.

## 5. Những API hiện đại thường gây hiểu nhầm với value `null`

Các phương thức của `Map` được bổ sung từ Java 8 vẫn áp dụng cho `EnumMap`. Một số có quy tắc riêng khi giá trị hiện tại là `null`.

| Phương thức | Khi key đang ánh xạ tới `null` | Lưu ý |
| --- | --- | --- |
| `get(key)` | Trả `null` | Không phân biệt được với key vắng mặt |
| `getOrDefault(key, fallback)` | Trả `null` | Không dùng fallback khi key có mặt |
| `containsKey(key)` | Trả `true` | Dùng để nhận diện entry đang tồn tại |
| `putIfAbsent(key, value)` | Có thể thay ánh xạ `null` bằng `value` | “Absent” ở đây bao gồm giá trị `null` |
| `computeIfAbsent(key, function)` | Gọi hàm tạo giá trị vì mapping hiện tại là `null` | Nếu hàm trả non-null, lưu kết quả |
| `merge(key, nonNullValue, function)` | Xem giá trị `null` hiện tại như chưa có; đặt `nonNullValue` | Đối số value truyền vào `merge` phải non-null |

Ví dụ:

```java
EnumMap<Stage, String> labels = new EnumMap<>(Stage.class);
labels.put(Stage.DONE, null);

labels.putIfAbsent(Stage.DONE, "Đã hoàn tất");
System.out.println(labels.get(Stage.DONE)); // Đã hoàn tất

labels.put(Stage.DONE, null);
String value = labels.computeIfAbsent(
        Stage.DONE,
        stage -> "Nhãn tự sinh: " + stage.name()
);
System.out.println(value); // Nhãn tự sinh: DONE
```

Những API này phù hợp khi value `null` có nghĩa là “chưa có giá trị sử dụng được”. Nếu `null` có ý nghĩa nghiệp vụ riêng (ví dụ “đã tắt thông báo”), **không nên gọi `putIfAbsent` hoặc `computeIfAbsent` một cách mặc định**, vì chúng có thể ghi đè ý nghĩa đó.

Lưu ý thêm về việc tạo map bất biến trong Java hiện đại:

```java
EnumMap<Stage, String> source = new EnumMap<>(Stage.class);
source.put(Stage.DONE, null);

// Map.copyOf(source); // Ném NullPointerException vì Map.copyOf cấm null value.

// Cho phép đọc một bản sao chứa null qua Map interface:
Map<Stage, String> readOnly =
        java.util.Collections.unmodifiableMap(new EnumMap<>(source));

System.out.println(readOnly.containsKey(Stage.DONE)); // true
System.out.println(readOnly.get(Stage.DONE));         // null
```

`Map.copyOf` (Java 10+) có **hợp đồng cấm `null` key và `null` value**, khác `EnumMap`. Nếu cần bản sao chỉ đọc mà giữ `null` value, dùng wrapper không cho sửa quanh một bản sao `EnumMap` như ví dụ. Wrapper không làm cho các đối tượng value mutable trở nên bất biến.

## 6. Trường hợp thực tế: Cấu hình thông báo theo trạng thái

Giả sử hệ thống muốn biểu diễn ba tình huống khác nhau khi hiển thị thông báo cho một trạng thái:

- Chưa cấu hình trạng thái đó.
- Đã cấu hình trạng thái đó nhưng **cố ý tắt** thông báo.
- Đã cấu hình trạng thái đó với thông báo cụ thể.

Có thể sử dụng `EnumMap<Stage, String>` với quy tắc:

| Biểu diễn | Ý nghĩa |
| --- | --- |
| Không có key | Chưa cấu hình |
| Key có mặt và value `null` | Đã cấu hình, cố ý ẩn |
| Key có mặt và value không `null` | Hiển thị thông báo cụ thể |

Ví dụ:

```java
import java.util.EnumMap;
import java.util.Objects;

enum Stage {
    NEW, RUNNING, DONE, FAILED
}

final class StageMessages {
    private final EnumMap<Stage, String> messages =
            new EnumMap<>(Stage.class);

    void setMessage(Stage stage, String message) {
        Objects.requireNonNull(stage, "stage");
        messages.put(stage, message); // Cho phép null: tắt thông báo
    }

    void unset(Stage stage) {
        Objects.requireNonNull(stage, "stage");
        messages.remove(stage); // Xóa cấu hình, khác với put(stage, null)
    }

    String describe(Stage stage) {
        Objects.requireNonNull(stage, "stage");

        if (!messages.containsKey(stage)) {
            return "Chưa cấu hình";
        }
        String message = messages.get(stage);
        return message == null ? "Tắt thông báo" : message;
    }
}
```

```java
StageMessages config = new StageMessages();

config.setMessage(Stage.DONE, null);
config.setMessage(Stage.FAILED, "Xảy ra lỗi");

System.out.println(config.describe(Stage.DONE));    // Tắt thông báo
System.out.println(config.describe(Stage.NEW));     // Chưa cấu hình
System.out.println(config.describe(Stage.FAILED));  // Xảy ra lỗi

config.unset(Stage.DONE);
System.out.println(config.describe(Stage.DONE));    // Chưa cấu hình
```

Điểm quan trọng không phải ở số dòng ngắn nhất, mà là **quy ước dữ liệu có thể đọc và kiểm chứng**. Với hệ thống phức tạp, thay vì dùng `null` để biểu diễn một trạng thái nghiệp vụ, bạn cũng có thể định nghĩa một kiểu value tường minh (ví dụ enum `MessagePolicy`, record kết quả hoặc một kiểu kết quả riêng). Cách này đặc biệt hữu ích khi cần thêm nhiều trạng thái hơn “vắng mặt/ẩn/có nhãn”.

## 7. Thứ tự duyệt khi map bị thay đổi trong lúc lặp

Tài liệu `EnumMap` quy định các iterator do `keySet()`, `values()` và `entrySet()` cung cấp là **weakly consistent**:

- Chúng **không ném `ConcurrentModificationException`** chỉ vì map bị sửa trong quá trình duyệt.
- Chúng **có thể phản ánh hoặc không phản ánh** các cập nhật xảy ra khi iterator đang hoạt động.
- Do đó **không nên dựa vào một tập kết quả duyệt cố định nếu map đang bị thay đổi**.

Đây là quy tắc về iterator, **không có nghĩa `EnumMap` là cấu trúc thread-safe**. `EnumMap` không tự đồng bộ. Khi nhiều luồng dùng chung map và có luồng ghi, phải quản lý đồng bộ thích hợp.

### 7.1. Cần duyệt nhất quán thì tạo bản sao trong phạm vi bảo vệ

Nếu map chỉ được dùng trong một luồng hoặc không bị thay đổi, duyệt trực tiếp là hợp lý:

```java
for (Map.Entry<Stage, String> entry : labels.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Nếu muốn duyệt một bản chụp độc lập với các thay đổi tiếp theo:

```java
EnumMap<Stage, String> snapshot = new EnumMap<>(labels);
for (Map.Entry<Stage, String> entry : snapshot.entrySet()) {
    System.out.println(entry);
}
```

Ví dụ này chỉ bảo đảm một bản sao hợp lệ nếu nguồn không bị ghi đồng thời trong lúc sao chép, hoặc việc sao chép diễn ra trong vùng được đồng bộ đúng cách. Sao chép `EnumMap` không tự động làm an toàn việc đọc/ghi đồng thời.

### 7.2. Đồng bộ khi có nhiều luồng truy cập

Đối với map chia sẻ cần cập nhật từ nhiều luồng, có thể sử dụng `Collections.synchronizedMap`, nhưng phải thực hiện **mọi truy cập** thông qua wrapper và **đồng bộ tường minh trong lúc duyệt collection view**:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<Stage, String> shared = Collections.synchronizedMap(
        new EnumMap<Stage, String>(Stage.class)
);

shared.put(Stage.NEW, "Mới");
shared.put(Stage.DONE, null);

synchronized (shared) {
    for (Map.Entry<Stage, String> entry : shared.entrySet()) {
        System.out.println(entry.getKey() + " = " + entry.getValue());
    }
}
```

Không được cho một luồng sửa trực tiếp map gốc trong khi luồng khác chỉ sử dụng wrapper, vì như vậy phá vỡ quy tắc đồng bộ. Với hệ thống có nhiều thao tác phối hợp, cần đồng bộ cả chuỗi thao tác để giữ tính nhất quán, không chỉ đồng bộ từng lệnh `get`/`put`.

`EnumMap` phù hợp khi khóa enum cố định và các thao tác dữ liệu chủ yếu diễn ra trong một phạm vi rõ ràng. Nếu bài toán thực sự cần truy cập đồng thời cao và cập nhật thường xuyên, hãy thiết kế chiến lược đồng bộ hoặc chọn một cấu trúc concurrency phù hợp theo yêu cầu thay vì dựa vào tính “weakly consistent” để bỏ qua đồng bộ.

## 8. Lựa chọn và các lỗi thường gặp

| Tình huống | Khuyến nghị |
| --- | --- |
| Cần `Map<Enum, V>` với thứ tự theo hằng enum | Dùng `EnumMap` |
| Chỉ cần tập con các hằng enum, không có value | Dùng `EnumSet` |
| Cần thứ tự thêm vào để hiển thị | Dùng cấu trúc có thứ tự chèn rõ ràng hoặc sắp xếp theo thuộc tính riêng |
| Value `null` có nghĩa nghiệp vụ riêng | Dùng `containsKey` để phân biệt với key vắng mặt |
| Value `null` chỉ có nghĩa “chưa có dữ liệu” | Có thể cân nhắc tránh lưu `null` và xóa key để đơn giản hóa |
| Thấy `getOrDefault` và mong fallback thay `null` | Sai: phương thức chỉ fallback khi key vắng mặt |
| Dùng `Map.copyOf(enumMap)` khi có null value | Gây `NullPointerException`; chọn bản sao/wrapper phù hợp |
| Duyệt map đang bị sửa bởi luồng khác | Iterator weakly consistent nhưng map không thread-safe; cần đồng bộ |
| Dựa vào thứ tự duyệt làm mã ID lâu dài | Đổi thứ tự enum sẽ đổi thứ tự duyệt; cần ID bền vững riêng |

**Câu hỏi phân tích code:** Nếu một `EnumMap<Stage, Integer>` đã có `put(Stage.DONE, null)`, thì `size()` có tăng không? Có. `get(Stage.DONE)` có khác `get(Stage.RUNNING)` không? Cả hai có thể là `null`. Chỉ `containsKey` làm rõ sự khác biệt.

## 9. Bài tập tự kiểm tra

Với enum và map sau:

```java
enum Priority { LOW, NORMAL, HIGH, CRITICAL }

EnumMap<Priority, Integer> limits = new EnumMap<>(Priority.class);
limits.put(Priority.CRITICAL, 1);
limits.put(Priority.HIGH, null);
limits.put(Priority.LOW, 10);
```

Hãy tự trả lời trước khi xem lời giải.

1. Khi duyệt `limits.keySet()`, ba khóa xuất hiện theo thứ tự nào?
2. `limits.values()` trả ra các giá trị theo thứ tự nào? `null` có được hiển thị không?
3. `limits.size()` là bao nhiêu?
4. `limits.get(Priority.HIGH)` và `limits.get(Priority.NORMAL)` khác nhau thế nào về ý nghĩa?
5. `limits.getOrDefault(Priority.HIGH, 100)` và `limits.getOrDefault(Priority.NORMAL, 100)` cho kết quả gì?
6. `limits.containsKey(null)` và `limits.put(null, 50)` có hành vi giống nhau không?
7. Nếu gọi `limits.putIfAbsent(Priority.HIGH, 7)` thì `get(Priority.HIGH)` sau đó là gì?
8. Nếu đảo thứ tự khai báo thành `CRITICAL, HIGH, NORMAL, LOW`, thứ tự duyệt thay đổi thế nào?

**Đáp án:**

1. `LOW`, `HIGH`, `CRITICAL`.
2. `10`, `null`, `1`; `null` vẫn xuất hiện vì `HIGH` có entry thực sự.
3. `3`, vì có ba key được ánh xạ.
4. Cả hai trả `null`, nhưng `HIGH` tồn tại (`containsKey` là `true`), còn `NORMAL` chưa được ánh xạ (`false`).
5. Với `HIGH` trả `null`; với `NORMAL` trả `100`.
6. `containsKey(null)` trả `false`; `put(null, 50)` ném `NullPointerException`.
7. Trả `7`: `putIfAbsent` thay giá trị `null` thành `7`.
8. Những key hiện có sẽ duyệt theo `CRITICAL`, `HIGH`, `LOW`.

## 10. Tài liệu chuẩn và kết luận học tập

- [Java SE 26 API — `EnumMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumMap.html): hợp đồng chính thức về thứ tự khai báo của key, collection view, `null` và iterator weakly consistent.
- [Java SE 26 API — `Map`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/Map.html): ý nghĩa `get`, `containsKey`, `getOrDefault`, `putIfAbsent`, `computeIfAbsent`, `merge` và `Map.copyOf`.
- [Java SE 26 API — `EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html): khi chỉ cần tập các giá trị enum thay vì bảng ánh xạ.

Kiến thức trọng tâm cần giữ khi làm việc với `EnumMap` là **duyệt theo thứ tự khai báo của enum** và **không bao giờ dùng riêng `get() == null` để kết luận key vắng mặt khi null value được phép**. Cả hai quy tắc đều có ý nghĩa trực tiếp trong thiết kế API, hiển thị dữ liệu và kiểm tra logic ứng dụng Java ngày nay.
