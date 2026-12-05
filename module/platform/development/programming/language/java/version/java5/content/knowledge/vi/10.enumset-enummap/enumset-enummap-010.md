# Chi phí và tiêu chí chọn EnumMap so với Map thông thường

Khi khóa của một bảng ánh xạ là các hằng của một kiểu `enum`, Java cung cấp `EnumMap<K, V>` để biểu diễn tập khóa hữu hạn đó. `EnumMap` ra đời từ Java 5 cùng với `enum`, generics và `EnumSet`, nhưng vẫn hữu ích trong Java hiện đại để lưu cấu hình theo trạng thái, ánh xạ mã xử lý, thống kê kết quả, quy tắc phân quyền hoặc thông điệp theo loại sự kiện.

Ví dụ, một hệ thống xử lý tác vụ chỉ có bốn trạng thái `QUEUED`, `RUNNING`, `SUCCEEDED` và `FAILED`. Nếu cần lưu số lượng tác vụ cho mỗi trạng thái, `EnumMap<JobState, Integer>` thường là ứng viên tự nhiên hơn `HashMap<JobState, Integer>`. Tuy vậy, lựa chọn nên dựa trên **miền khóa, thứ tự duyệt, chi phí bộ nhớ, cách cập nhật và yêu cầu đồng thời**, thay vì mặc định `EnumMap` luôn nhanh và nhỏ hơn.

## 1. Khác biệt cốt lõi: miền khóa đã biết trước

`EnumMap<K, V>` chỉ nhận khóa thuộc **một kiểu enum cụ thể**. Trong khi đó, `HashMap<K, V>` nhận nhiều loại khóa tham chiếu phù hợp với tham số generic, chẳng hạn `String`, `UUID`, `Long` hoặc chính một kiểu `enum`.

```java
import java.util.EnumMap;
import java.util.HashMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

Map<JobState, Integer> byState = new EnumMap<>(JobState.class);
Map<JobState, Integer> byStateHash = new HashMap<>();

byState.put(JobState.QUEUED, 12);
byStateHash.put(JobState.QUEUED, 12);
```

Hai biến có cùng hợp đồng `Map<JobState, Integer>` nên đều có `put`, `get`, `containsKey`, `entrySet`, `merge` và các thao tác `Map` khác. Sự khác biệt nằm ở **cách hiện thực** và các bảo đảm cụ thể:

- `EnumMap` biết kiểu enum ngay khi tạo, chỉ chứa khóa của kiểu đó và duyệt khóa theo **thứ tự khai báo trong enum**.
- `HashMap` dùng bảng băm, không bảo đảm thứ tự duyệt và không giới hạn hiện thực vào khóa enum.
- Cả hai đều hỗ trợ kiểm tra kiểu ở thời điểm biên dịch khi dùng generics. Không nên hiểu rằng chỉ `EnumMap` mới có type safety.

Tên lớp là `EnumMap`, nhưng nó **không phải** một `EnumSet`. `EnumSet<E>` biểu diễn một **tập các hằng enum**; `EnumMap<K, V>` biểu diễn quan hệ **hằng enum → giá trị**. Nếu chỉ cần biết trạng thái nào được phép, thường nên dùng `EnumSet`; nếu cần gắn thông tin với từng trạng thái, dùng `EnumMap`.

## 2. Chi phí thực thi và bộ nhớ

Tài liệu Java SE mô tả `EnumMap` dùng **mảng nội bộ** để lưu ánh xạ từ hằng enum tới giá trị. Vì miền khóa enum cố định, cấu trúc có thể tìm vị trí tương ứng rất hiệu quả, không cần cấu trúc nút và bucket băm như `HashMap`.

Đặt:

- **`U`**: tổng số hằng được khai báo trong kiểu enum.
- **`n`**: số khóa thực sự có trong map, với `0 ≤ n ≤ U`.
- **`C`**: số bucket (dung lượng bảng) mà một `HashMap` hiện đang cấp phát.

| Tiêu chí | `EnumMap` | `HashMap` |
| --- | --- | --- |
| `get`, `put`, `remove` | Thời gian **O(1)** cho thao tác cơ bản | **O(1)** kỳ vọng khi phân bố hash hợp lý; không có bảo đảm thời gian hằng số cho mọi tình huống |
| Cấu trúc lưu trữ | Mảng gắn với toàn bộ miền enum, có chi phí cơ bản theo **`U`** | Bảng bucket và các entry, chi phí phụ thuộc **`C`** và **`n`** |
| Thêm khóa mới | Chỉ thêm ánh xạ cho hằng enum đã tồn tại | Có thể cần tăng kích thước và phân bố lại bảng khi ngưỡng tải bị vượt |
| Duyệt toàn map | Duyệt theo thứ tự enum, có thể cần xét những vị trí chưa chứa ánh xạ; phụ thuộc **`U`** | Theo tài liệu `HashMap`, chi phí duyệt tỷ lệ với **`C + n`** |
| Bộ nhớ khi rất nhiều map cùng tồn tại | Thường gọn khi enum vừa và nhỏ | Có overhead của bảng băm và các entry |
| Khi `U` lớn nhưng `n` rất nhỏ | Vẫn phải tính tới mảng biểu diễn toàn bộ miền khóa | Có thể kinh tế hơn trong một số trường hợp thưa; cần đo trên workload thực tế |

**Đọc bảng đúng cách:** `O(1)` mô tả độ phức tạp theo số phần tử, không nói một thao tác luôn mất đúng số nano giây cố định. Chi phí thực tế còn phụ thuộc JDK, JVM, số lần tạo map, kích thước enum, loại giá trị, bộ nhớ đệm CPU, GC và kiểu truy cập. Tài liệu Java cũng chỉ nói `EnumMap` *có khả năng* nhanh hơn `HashMap` ở các thao tác cơ bản; đây không phải cam kết về mọi chương trình.

### Hai trường hợp minh họa chi phí bộ nhớ

**Trường hợp A — enum nhỏ, nhiều bảng ánh xạ:** ứng dụng có 6 trạng thái và tạo hàng nghìn đối tượng cấu hình, mỗi đối tượng có một `Map<Status, Handler>`. Mảng nội bộ của `EnumMap` thường giúp giảm phần overhead so với nhiều bảng băm riêng biệt.

**Trường hợp B — enum rất lớn, mỗi bảng chỉ có 1–2 khóa:** nếu enum có hàng nghìn hằng nhưng mỗi bản ghi chỉ dùng vài trạng thái, chi phí cấu trúc theo toàn bộ miền enum có thể không còn hấp dẫn. `HashMap` có thể sử dụng ít bộ nhớ hơn trong một số cấu hình. Đây là **lý do cần đo**, không phải quy tắc rằng map thưa luôn nên dùng `HashMap`.

Các giá trị `V` như `String`, danh sách hoặc đối tượng nghiệp vụ có chi phí riêng; thay `HashMap` bằng `EnumMap` không làm chúng tự động nhỏ đi. Nếu dùng `Integer` làm value để đếm, còn có khả năng phát sinh boxing khi cập nhật giá trị.

## 3. Thứ tự duyệt: một lợi thế chức năng, không chỉ hiệu năng

Thứ tự các entry trong `EnumMap` tuân theo **thứ tự khai báo các hằng enum**, bất kể thứ tự `put`:

```java
import java.util.EnumMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

Map<JobState, String> labels = new EnumMap<>(JobState.class);
labels.put(JobState.FAILED, "Lỗi");
labels.put(JobState.QUEUED, "Chờ xử lý");
labels.put(JobState.SUCCEEDED, "Hoàn tất");

for (Map.Entry<JobState, String> entry : labels.entrySet()) {
    System.out.println(entry.getKey() + ": " + entry.getValue());
}
```

Kết quả:

```text
QUEUED: Chờ xử lý
SUCCEEDED: Hoàn tất
FAILED: Lỗi
```

`RUNNING` không xuất hiện vì chưa có ánh xạ. Không nên nhầm thứ tự này với **thứ tự chèn**: `FAILED` được thêm trước nhưng vẫn được duyệt sau `QUEUED` và `SUCCEEDED`.

Nếu cần thứ tự chèn, `LinkedHashMap` thường phù hợp hơn. Nếu cần thứ tự sắp xếp tùy biến dựa vào `Comparator`, cân nhắc `TreeMap`. `HashMap` không hứa hẹn một thứ tự duyệt cụ thể, ngay cả khi kết quả ở một lần chạy trông có vẻ ổn định.

Lưu ý: đổi vị trí khai báo hằng trong mã nguồn sẽ đổi thứ tự duyệt `EnumMap`. Nếu thứ tự đó là hợp đồng nghiệp vụ, hãy xem việc sắp xếp lại enum là thay đổi hành vi có thể quan sát được.

## 4. So sánh với các lựa chọn Map khác

| Hiện thực | Miền khóa | Thứ tự duyệt | Tình huống phù hợp |
| --- | --- | --- | --- |
| **`EnumMap`** | Một kiểu enum | Thứ tự khai báo enum | Ánh xạ theo trạng thái, loại sự kiện, quyền hoặc mã phân loại cố định |
| **`HashMap`** | Bất kỳ kiểu khóa phù hợp | Không bảo đảm | Khóa động như ID, chuỗi, đối tượng; hoặc khi không cần thứ tự |
| **`LinkedHashMap`** | Khóa tổng quát | Thường là thứ tự chèn | Bảo toàn thứ tự người dùng nhập hoặc thứ tự cấu hình |
| **`TreeMap`** | Khóa có thứ tự tự nhiên hoặc comparator | Thứ tự sắp xếp | Cần phép truy vấn theo khoảng/khóa liền trước, liền sau, hoặc thứ tự sắp xếp tùy chỉnh |
| **`ConcurrentHashMap`** | Khóa tổng quát | Không bảo đảm | Nhiều luồng cùng truy cập và cập nhật, cần hợp đồng đồng thời của map |

Mỗi lựa chọn có chi phí khác nhau. `LinkedHashMap` phải duy trì cấu trúc liên kết phục vụ thứ tự; `TreeMap` thường có thao tác tìm/thêm/xóa **O(log n)**; `ConcurrentHashMap` có cơ chế hỗ trợ truy cập đồng thời nhưng không tự mang thứ tự enum.

Để chọn nhanh, đặt các câu hỏi theo thứ tự:

1. **Mọi khóa có thuộc cùng một kiểu enum không?** Nếu không, `EnumMap` không đáp ứng mô hình dữ liệu.
2. **Có cần lưu giá trị theo từng hằng không?** Nếu chỉ cần tập các hằng, xem xét `EnumSet`.
3. **Có cần bảo toàn thứ tự chèn hoặc sắp xếp tùy biến không?** Nếu có, chọn hiện thực có hợp đồng thứ tự tương ứng.
4. **Map có bị nhiều luồng sửa cùng lúc không?** Nếu có, chọn chiến lược đồng bộ hoặc cấu trúc đồng thời phù hợp.
5. **Số hằng `U`, số entry `n` và số lượng map được tạo là bao nhiêu?** Nếu khác biệt chi phí quan trọng, kiểm chứng bằng phép đo phù hợp.

Khi các khóa là enum, cần thứ tự khai báo và không có yêu cầu cập nhật đồng thời đặc biệt, **`EnumMap` thường là lựa chọn đầu tiên nên thử**.

## 5. Cách viết mã ứng dụng dễ duy trì

Nên khai báo biến hoặc tham số bằng giao diện `Map` khi phần còn lại của chương trình chỉ cần hợp đồng `Map`. Chọn `EnumMap` tại vị trí tạo đối tượng:

```java
import java.util.EnumMap;
import java.util.Map;

enum JobState {
    QUEUED, RUNNING, SUCCEEDED, FAILED
}

class JobStatistics {
    private final Map<JobState, Integer> counts =
            new EnumMap<>(JobState.class);

    public void record(JobState state) {
        counts.merge(state, 1, Integer::sum);
    }

    public int count(JobState state) {
        return counts.getOrDefault(state, 0);
    }
}
```

`Map.merge` và `Map.getOrDefault` có từ Java 8, vẫn được dùng trong Java hiện đại. Ví dụ trên minh họa API sạch trong **bối cảnh một luồng hoặc đã được đồng bộ từ bên ngoài**; `merge` trên `EnumMap` không tự trở thành phép cập nhật nguyên tử giữa nhiều luồng.

Khi cần tạo map rỗng, nên chỉ rõ lớp enum bằng `new EnumMap<>(JobState.class)`. Có thể sao chép từ một `EnumMap` sẵn có, nhưng **`new EnumMap<>(someMap)` sẽ ném `IllegalArgumentException` nếu `someMap` là một map rỗng không phải `EnumMap`**, vì không suy ra được kiểu khóa.

```java
Map<JobState, Integer> empty = new java.util.HashMap<>();

// new EnumMap<>(empty); // IllegalArgumentException khi chạy
Map<JobState, Integer> safeCopy = new EnumMap<>(JobState.class);
safeCopy.putAll(empty);
```

Đừng tự quản lý mảng với `state.ordinal()` để thay thế `EnumMap`. Số thứ tự có thể đổi khi thêm hoặc sắp xếp lại hằng enum; việc phụ thuộc trực tiếp vào `ordinal()` làm mã dễ gãy, đặc biệt nếu dùng ordinal làm dữ liệu lưu trữ dài hạn. `EnumMap` đã đóng gói chi tiết đó trong API thích hợp.

## 6. Các khác biệt dễ gây lỗi

### 6.1. `null`: khóa và giá trị có quy tắc khác nhau

`EnumMap` **không cho phép khóa `null`**, nhưng **cho phép giá trị `null`**:

```java
Map<JobState, String> errors = new EnumMap<>(JobState.class);

errors.put(JobState.FAILED, null);     // Hợp lệ
System.out.println(errors.get(JobState.FAILED));         // null
System.out.println(errors.containsKey(JobState.FAILED)); // true
System.out.println(errors.containsKey(null));            // false

// errors.put(null, "Không rõ"); // NullPointerException
```

`get` trả về `null` có thể mang nghĩa “không có ánh xạ” hoặc “có ánh xạ tới `null`”. Khi cần phân biệt, dùng `containsKey`. Lưu ý `getOrDefault` cũng trả về `null` khi có entry hiện hữu với value `null`. `HashMap` cho phép cả một khóa `null` lẫn các giá trị `null`, nên thay thế giữa hai hiện thực phải kiểm tra hợp đồng dữ liệu.

### 6.2. Thứ tự khai báo enum khác thứ tự nghiệp vụ tùy biến

`EnumMap` không có tham số `Comparator`. Nếu báo cáo muốn ưu tiên `FAILED` trước `RUNNING` dù enum khai báo ngược lại, hãy sắp xếp đầu ra một cách tường minh hoặc dùng cấu trúc có thứ tự theo comparator. Đừng chỉnh thứ tự enum chỉ để làm đẹp một báo cáo nếu thay đổi đó tác động đến nơi khác.

### 6.3. Iterator nhất quán yếu không đồng nghĩa an toàn đa luồng

Iterator của `EnumMap` là **weakly consistent**: không ném `ConcurrentModificationException` và có thể nhìn thấy hoặc không nhìn thấy thay đổi trong lúc duyệt. Đây là thuộc tính của iterator, **không có nghĩa** map hỗ trợ cập nhật đa luồng an toàn.

Nếu nhiều luồng cùng đọc/ghi một `EnumMap`, cần đồng bộ bên ngoài hoặc thiết kế lại quyền sở hữu dữ liệu. Với `Collections.synchronizedMap`, việc duyệt collection view vẫn cần giữ cùng khóa đồng bộ:

```java
import java.util.Collections;
import java.util.EnumMap;
import java.util.Map;

Map<JobState, Integer> shared =
        Collections.synchronizedMap(new EnumMap<>(JobState.class));

shared.put(JobState.QUEUED, 5);

synchronized (shared) {
    for (Map.Entry<JobState, Integer> entry : shared.entrySet()) {
        System.out.println(entry.getKey() + "=" + entry.getValue());
    }
}
```

Nếu truy cập ghi đồng thời là nhu cầu thường xuyên, có thể cân nhắc `ConcurrentHashMap<JobState, V>`, đồng thời chấp nhận chi phí và sự khác biệt về thứ tự duyệt, `null`. Với thống kê tần suất cập nhật cao, một thiết kế dùng bộ đếm nguyên tử có thể phù hợp hơn; không chọn cấu trúc chỉ vì phép `get` đơn lẻ nhanh.

### 6.4. Map chỉ đọc và thứ tự duyệt

`Collections.unmodifiableMap(enumMap)` tạo một *view* không cho phép sửa thông qua view đó và vẫn dựa vào thứ tự duyệt của `EnumMap` bên dưới. Nếu còn tham chiếu tới map gốc và sửa nó, nội dung view cũng thay đổi. Khi cần snapshot độc lập:

```java
Map<JobState, Integer> mutable = new EnumMap<>(JobState.class);
mutable.put(JobState.QUEUED, 5);

Map<JobState, Integer> snapshot =
        Collections.unmodifiableMap(new EnumMap<>(mutable));
```

Với `Map.copyOf` (Java 10+), không nên suy ra rằng map kết quả giữ thứ tự enum: các map không sửa được tạo bằng factory này **không bảo đảm thứ tự duyệt**. `Map.copyOf` cũng từ chối khóa/giá trị `null`. Nếu giữ thứ tự là yêu cầu nghiệp vụ, cần chọn cách tạo snapshot có hợp đồng rõ ràng.

## 7. Khi nào lợi ích hiệu năng đáng đo?

Với vài chục entry và một số map không nhiều, ưu tiên **đọc hiểu, hợp đồng dữ liệu và tính đúng đắn**. Chỉ nên đầu tư đo chi tiết nếu map xuất hiện trong đường xử lý nóng, được tạo rất nhiều lần hoặc chiếm phần đáng kể của bộ nhớ.

Một phép thử có ý nghĩa nên:

1. Dùng **cùng kiểu enum, cùng tập entry và cùng mô hình truy cập** cho `EnumMap` và phương án thay thế.
2. Phân biệt **chi phí tạo map** với **chi phí `get`/`put`**; một ứng dụng đọc nhiều và ghi ít có yêu cầu khác ứng dụng liên tục tạo map.
3. Thử cả tình huống **đầy** (`n` gần `U`) và **thưa** (`n` rất nhỏ so với `U`), nếu chúng có trong dữ liệu thực.
4. Đo cả **throughput/latency**, số lần cấp phát và bộ nhớ giữ lại. Nếu cần microbenchmark, sử dụng JMH và tránh tự kết luận từ một vòng lặp đo thời gian đơn giản.
5. Lặp lại trên JDK và cấu hình JVM mà hệ thống thực sự sử dụng, rồi đối chiếu với profiler của ứng dụng.

Không đưa ra tỷ lệ kiểu “EnumMap nhanh gấp X lần HashMap” nếu chưa có kết quả đo cho chính workload. Chênh lệch cấu trúc dữ liệu là cơ sở để **đặt giả thuyết**, không phải kết luận định lượng.

## 8. Tình huống lựa chọn thực tế

| Bài toán | Lựa chọn gợi ý | Giải thích |
| --- | --- | --- |
| Cấu hình timeout cho từng `RequestType` (enum) | `EnumMap<RequestType, Duration>` | Miền khóa cố định, tra cứu nhanh, duyệt ổn định theo khai báo |
| Những trạng thái có quyền truy cập | `EnumSet<Permission>` | Chỉ lưu tập enum, không cần value |
| Tra cứu người dùng theo `UUID` | `HashMap<UUID, User>` | Khóa không thuộc enum |
| Xuất cấu hình theo đúng thứ tự người dùng nhập | `LinkedHashMap` | Thứ tự chèn quan trọng hơn thứ tự enum |
| Cần xử lý khóa theo phạm vi có comparator | `TreeMap` | Cung cấp quan hệ sắp xếp và thao tác navigable |
| Các luồng cập nhật chung một bảng ánh xạ | `ConcurrentHashMap` hoặc thiết kế đồng bộ thích hợp | `EnumMap` tự thân không an toàn khi cùng bị ghi |
| Enum cực lớn, mỗi map chỉ lưu 1–2 khóa, tạo hàng triệu map | Đo `EnumMap` và `HashMap` trước khi chốt | Chi phí cấu trúc theo toàn bộ miền enum có thể đáng kể |

**Nguyên tắc áp dụng:** Khi khóa thuộc **một kiểu enum**, muốn lưu **giá trị cho từng hằng**, không cần thứ tự chèn hoặc cập nhật đồng thời đặc biệt, hãy bắt đầu với `EnumMap`. Chỉ đổi sang map khác khi hợp đồng hành vi, khả năng đồng thời hoặc số đo thực tế cho thấy cần thiết.

## Tài liệu tham khảo

- [Java SE 25 — `EnumMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): cấu trúc, độ phức tạp, thứ tự, `null`, iterator và đồng bộ.
- [Java SE 25 — `HashMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashMap.html): cấu trúc bảng băm, chi phí duyệt, capacity và load factor.
- [Java SE 25 — `LinkedHashMap` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/LinkedHashMap.html): thứ tự duyệt dựa trên liên kết.
- [Java SE 25 — `Map` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Map.html): hợp đồng `Map` và các map không sửa được.
