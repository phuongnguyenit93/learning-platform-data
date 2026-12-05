# Thứ tự duyệt và quy tắc `null` của `EnumSet`

## 1. Mục tiêu và bối cảnh

`EnumSet<E extends Enum<E>>` là một tập hợp chuyên dùng cho **các hằng của cùng một kiểu `enum`**. `enum` và `EnumSet` xuất hiện từ Java 5, tiếp tục hữu ích trong Java hiện đại khi biểu diễn quyền hạn, trạng thái, cờ cấu hình hoặc các tập giá trị hữu hạn. Khác với `HashSet`, `EnumSet` có **thứ tự duyệt được xác định rõ**; đồng thời, nó có quy tắc riêng khi nhận `null`.

Sau bài này, bạn có thể:

- Dự đoán thứ tự duyệt của `EnumSet`, dù thêm phần tử theo thứ tự bất kỳ.
- Giải thích tác động của việc thay đổi **thứ tự khai báo hằng** trong `enum`.
- Phân biệt kết quả của `add(null)`, `contains(null)` và `remove(null)`.
- Chọn cách xử lý dữ liệu thiếu, sắp xếp theo yêu cầu nghiệp vụ và duyệt an toàn khi có nhiều luồng.

## 2. `EnumSet` luôn duyệt theo thứ tự khai báo hằng

**Thứ tự tự nhiên của các phần tử `EnumSet` là thứ tự các hằng xuất hiện trong định nghĩa `enum`, không phải thứ tự gọi `add()`**. Trong một `EnumSet`, mỗi hằng có thể xuất hiện tối đa một lần như mọi `Set` khác.

Ví dụ hoàn chỉnh:

```java
import java.util.EnumSet;

public class EnumSetOrderDemo {
    enum OrderStep {
        CREATED,
        PAID,
        PACKED,
        SHIPPED,
        DELIVERED
    }

    public static void main(String[] args) {
        EnumSet<OrderStep> steps = EnumSet.noneOf(OrderStep.class);

        steps.add(OrderStep.SHIPPED);
        steps.add(OrderStep.CREATED);
        steps.add(OrderStep.PACKED);
        steps.add(OrderStep.CREATED); // Thêm trùng không tạo phần tử thứ hai

        System.out.println(steps);
        // [CREATED, PACKED, SHIPPED]

        for (OrderStep step : steps) {
            System.out.println(step);
        }
        // CREATED
        // PACKED
        // SHIPPED
    }
}
```

Mặc dù `SHIPPED` được thêm trước, vòng `for-each` bắt đầu từ `CREATED`. Phần tử `PAID` và `DELIVERED` không xuất hiện vì chưa được thêm. Khi phần tử đã có trong tập, gọi `add()` lần nữa không làm thay đổi thứ tự duyệt.

Điều này cũng đúng với các cách tạo tập phổ biến:

```java
EnumSet<OrderStep> a = EnumSet.of(
        OrderStep.SHIPPED, OrderStep.CREATED, OrderStep.PAID);
// Duyệt: CREATED, PAID, SHIPPED

EnumSet<OrderStep> b = EnumSet.range(
        OrderStep.PAID, OrderStep.SHIPPED);
// Duyệt: PAID, PACKED, SHIPPED

EnumSet<OrderStep> c = EnumSet.allOf(OrderStep.class);
// Duyệt: CREATED, PAID, PACKED, SHIPPED, DELIVERED

EnumSet<OrderStep> d = EnumSet.complementOf(a);
// Duyệt: PACKED, DELIVERED
```

`EnumSet.range(from, to)` chọn **mọi hằng nằm giữa hai đầu mút, bao gồm cả hai đầu** theo thứ tự khai báo, kể cả khi một hằng nằm giữa không được viết trực tiếp trong lệnh tạo tập. Nếu `from` nằm sau `to`, `range` ném `IllegalArgumentException`.

### So với một số loại `Set` khác

| Cấu trúc | Thứ tự duyệt | Khi nào phù hợp |
| --- | --- | --- |
| `EnumSet<OrderStep>` | **Thứ tự khai báo `OrderStep`** | Tập các cờ hoặc trạng thái thuộc một enum. |
| `HashSet<OrderStep>` | Không có bảo đảm về thứ tự duyệt | Tập thông thường khi không cần thứ tự. |
| `LinkedHashSet<OrderStep>` | Thứ tự chèn phần tử | Khi nghiệp vụ cần giữ thứ tự thêm vào. |
| `TreeSet<OrderStep>` | Theo thứ tự tự nhiên hoặc `Comparator` được cung cấp | Khi cần tập được sắp xếp theo quy tắc cụ thể. |

Đối với tập chỉ chứa các hằng enum, ưu tiên `EnumSet` nếu thứ tự khai báo chính là thứ tự mong muốn: API này có kiểu rõ ràng và thường có chi phí lưu trữ, thao tác rất tốt vì được triển khai dựa trên các bit.

## 3. Đừng nhầm thứ tự enum với thứ tự nghiệp vụ ổn định

Thứ tự khai báo hằng là yếu tố của **mã nguồn hiện tại**. Nếu một phiên bản mới thêm hằng ở giữa, tất cả phần tử đứng sau sẽ dịch vị trí tương ứng. `EnumSet` sẽ duyệt theo định nghĩa mới.

Ví dụ: ban đầu `OrderStep` khai báo `CREATED, PAID, PACKED, SHIPPED`. Nếu sửa thành `CREATED, PAID, QUALITY_CHECK, PACKED, SHIPPED`, thì một `EnumSet` chứa `PACKED` và `QUALITY_CHECK` sẽ duyệt `QUALITY_CHECK` trước `PACKED`.

Vì vậy:

- Không dùng vị trí duyệt hoặc `ordinal()` làm mã trạng thái lưu vào cơ sở dữ liệu, sự kiện hay API. Chèn một hằng mới sẽ làm thay đổi số thứ tự.
- Không giả định phần tử được duyệt đầu tiên là phần tử vừa được thêm đầu tiên.
- Nếu màn hình cần thứ tự khác thứ tự khai báo, hãy tạo một `List` và sắp xếp bằng `Comparator` riêng; việc này **không thay đổi** quy tắc duyệt nội tại của `EnumSet`.

Ví dụ hiển thị theo mức ưu tiên nghiệp vụ:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumSet;
import java.util.List;

enum Severity {
    LOW(10), CRITICAL(100), HIGH(50);

    private final int priority;

    Severity(int priority) {
        this.priority = priority;
    }

    public int priority() {
        return priority;
    }
}

// Đặt trong một phương thức:
EnumSet<Severity> selected = EnumSet.allOf(Severity.class);
List<Severity> displayOrder = new ArrayList<>(selected);
displayOrder.sort(Comparator.comparingInt(Severity::priority).reversed());
System.out.println(displayOrder); // [CRITICAL, HIGH, LOW]
System.out.println(selected);     // [LOW, CRITICAL, HIGH]
```

`List.sort` và phương thức tham chiếu xuất hiện trong các phiên bản Java sau Java 5, nhưng là cách dùng chuẩn, phù hợp với mã Java hiện đại. Điểm chính là **thứ tự trình bày có thể được tách khỏi thứ tự của tập**.

## 4. `EnumSet` không chấp nhận phần tử `null`

Khác biệt quan trọng là **thêm `null` bị từ chối, nhưng hỏi hoặc xóa `null` được xử lý bình thường**.

| Thao tác | Kết quả | Giải thích |
| --- | --- | --- |
| `set.add(null)` | Ném `NullPointerException` | `null` không phải hằng của bất kỳ kiểu enum nào. |
| `EnumSet.of((OrderStep) null)` | Ném `NullPointerException` | Factory không thể tạo tập chứa `null`. |
| `set.contains(null)` | `false` | `null` không bao giờ tồn tại trong tập. |
| `set.remove(null)` | `false` | Không có `null` để xóa, tập không đổi. |
| Duyệt `for (OrderStep s : set)` | Không nhận phần tử `null` | Mọi phần tử hợp lệ đều là một hằng enum. |

Ví dụ có thể chạy độc lập với enum `OrderStep` đã khai báo ở phần 2:

```java
EnumSet<OrderStep> steps = EnumSet.of(OrderStep.PAID);

System.out.println(steps.contains(null)); // false
System.out.println(steps.remove(null));   // false

try {
    steps.add(null);
} catch (NullPointerException ex) {
    System.out.println("Không thể thêm null vào EnumSet");
}

System.out.println(steps); // [PAID]
```

Lưu ý: `contains(null)` không ném lỗi không có nghĩa là `null` được phép lưu trong `EnumSet`. API hỗ trợ kiểm tra/xóa `null` để xử lý an toàn trong mã dùng giao diện `Set`, nhưng vẫn bảo toàn bất biến rằng tập chỉ gồm các hằng của enum tương ứng.

### Khi đầu vào có thể thiếu hoặc là `null`

Giả sử danh sách trạng thái nhận từ bên ngoài có thể chứa `null`:

```java
import java.util.Arrays;
import java.util.EnumSet;
import java.util.List;

List<OrderStep> input = Arrays.asList(
        OrderStep.CREATED, null, OrderStep.SHIPPED);

EnumSet<OrderStep> steps = EnumSet.noneOf(OrderStep.class);
for (OrderStep step : input) {
    if (step != null) {
        steps.add(step);
    }
}
System.out.println(steps); // [CREATED, SHIPPED]
```

Lọc `null` chỉ đúng nếu yêu cầu nghiệp vụ coi giá trị thiếu là **bỏ qua**. Nếu phần tử thiếu là lỗi dữ liệu, phải **từ chối** bằng kiểm tra đầu vào, thay vì lặng lẽ loại bỏ:

```java
import java.util.Objects;

for (OrderStep step : input) {
    steps.add(Objects.requireNonNull(step, "order step must not be null"));
}
```

Không dùng `null` như một trạng thái giả bên trong `EnumSet`. Nếu nghiệp vụ thực sự có trạng thái `UNKNOWN` hoặc `NOT_APPLICABLE`, có thể mô hình hóa nó bằng **một hằng enum có nghĩa rõ ràng**; còn trạng thái “chưa có dữ liệu” có thể được biểu diễn riêng ngoài tập, tùy yêu cầu.

### Phân biệt với `EnumMap`

Cả `EnumSet` và `EnumMap` đều thuộc nhóm API tối ưu cho enum nhưng quy tắc `null` không hoàn toàn giống nhau:

| Cấu trúc | `null` làm phần tử/khóa | `null` làm giá trị |
| --- | --- | --- |
| `EnumSet<E>` | **Không cho phép** phần tử `null`. | Không áp dụng: đây là tập hợp. |
| `EnumMap<K, V>` | **Không cho phép** khóa `null`. | **Cho phép** giá trị `null`. |

```java
import java.util.EnumMap;

EnumMap<OrderStep, String> descriptions =
        new EnumMap<>(OrderStep.class);
descriptions.put(OrderStep.PAID, null); // Hợp lệ: giá trị là null

System.out.println(descriptions.containsKey(OrderStep.PAID)); // true
System.out.println(descriptions.get(OrderStep.PAID));         // null

// descriptions.put(null, "Không rõ"); // NullPointerException
```

Vì `EnumMap.get(key)` trả `null` cả khi khóa không tồn tại lẫn khi giá trị tương ứng là `null`, hãy dùng `containsKey(key)` khi cần phân biệt hai trường hợp. `EnumMap` cũng duyệt **các khóa theo thứ tự khai báo enum**, dù việc đưa cặp khóa/giá trị vào map xảy ra theo thứ tự khác.

## 5. Thứ tự duyệt khi tập thay đổi

Theo hợp đồng API, iterator của `EnumSet` duyệt phần tử theo thứ tự tự nhiên của các hằng enum và là **weakly consistent**. Điều này có nghĩa:

- Iterator không ném `ConcurrentModificationException` chỉ vì tập bị thay đổi trong lúc duyệt.
- Iterator có thể thấy hoặc không thấy các thay đổi xảy ra sau khi được tạo.
- Nếu tập tiếp tục thay đổi, không được coi mỗi lần duyệt là ảnh chụp bất biến tại một thời điểm.

Ví dụ không nên dùng làm logic xác định chính xác các phần tử được duyệt:

```java
EnumSet<OrderStep> steps = EnumSet.of(OrderStep.CREATED, OrderStep.PAID);

for (OrderStep step : steps) {
    if (step == OrderStep.CREATED) {
        steps.add(OrderStep.SHIPPED); // Iterator có thể thấy hoặc không thấy
    }
}
```

Đừng dựa vào việc `SHIPPED` có xuất hiện trong vòng lặp này hay không. Nếu cần duyệt **một tập cố định**, hãy chốt dữ liệu trước khi duyệt hoặc tạo bản sao tại thời điểm đã xác định:

```java
EnumSet<OrderStep> snapshot = EnumSet.copyOf(steps);
for (OrderStep step : snapshot) {
    // Duyệt snapshot theo thứ tự enum, không bị thay đổi do sửa steps sau đó
}
```

`EnumSet.copyOf(EnumSet)` tạo một bản sao độc lập. Tuy nhiên, **bản sao chỉ đáng tin khi thao tác sao chép không chạy đồng thời với việc sửa tập nguồn mà thiếu phối hợp đồng bộ**.

### Khi nhiều luồng cùng truy cập

`EnumSet` **không phải collection thread-safe**. Nếu một hoặc nhiều luồng sửa tập trong khi các luồng khác đọc, cần cơ chế đồng bộ hoặc thiết kế chuyển dữ liệu phù hợp. Ví dụ đơn giản dùng wrapper đồng bộ:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<OrderStep> sharedSteps =
        Collections.synchronizedSet(EnumSet.noneOf(OrderStep.class));

sharedSteps.add(OrderStep.PAID);

// Phải đồng bộ thủ công quanh vòng duyệt theo tài liệu Collections.synchronizedSet.
synchronized (sharedSteps) {
    for (OrderStep step : sharedSteps) {
        System.out.println(step);
    }
}
```

`weakly consistent` **không đồng nghĩa với an toàn luồng**. Chỉ dựa vào việc iterator không ném `ConcurrentModificationException` sẽ bỏ sót nguy cơ cập nhật không nhất quán hoặc đọc dữ liệu không được đồng bộ.

## 6. Kiểm tra hiểu biết

**Câu 1.** Với `enum Flag { A, B, C }`, kết quả duyệt `EnumSet.of(Flag.C, Flag.A)` là gì?

**Đáp án:** `A, C`; thứ tự đối số không quyết định thứ tự duyệt.

**Câu 2.** `set.contains(null)` và `set.remove(null)` trên một `EnumSet` có ném `NullPointerException` không?

**Đáp án:** Không; cả hai trả `false`. Nhưng `set.add(null)` ném `NullPointerException`.

**Câu 3.** Nếu cần màn hình hiển thị `CRITICAL, HIGH, LOW`, trong khi enum khai báo `LOW, CRITICAL, HIGH`, có thể gọi `add()` theo thứ tự mong muốn không?

**Đáp án:** Không. `EnumSet` vẫn duyệt theo thứ tự khai báo. Hãy sao chép sang `List` rồi sắp xếp bằng `Comparator` nghiệp vụ.

**Câu 4.** Trong khi một luồng duyệt `EnumSet`, luồng khác thêm phần tử; việc iterator không ném `ConcurrentModificationException` có chứng minh chương trình an toàn không?

**Đáp án:** Không. `EnumSet` không tự cung cấp đồng bộ cho truy cập đồng thời. Cần chọn cơ chế thread-safe hoặc tạo snapshot được bảo vệ thích hợp.

**Câu 5.** Vì sao `EnumMap` có thể trả `null` từ `get()` mà vẫn đang chứa khóa tương ứng?

**Đáp án:** `EnumMap` cho phép **giá trị** `null`. Dùng `containsKey()` để phân biệt khóa vắng mặt với khóa có giá trị `null`.

## Ghi nhớ

`EnumSet` tập hợp các hằng enum **không trùng lặp** và luôn duyệt theo **thứ tự khai báo** của enum. Dùng `EnumSet` khi thứ tự ấy phù hợp với bài toán; dùng `List` được sắp xếp riêng khi muốn thứ tự nghiệp vụ khác. Tập **cấm thêm `null`** nhưng `contains(null)` và `remove(null)` trả `false`. Nếu đầu vào có thể thiếu, hãy chọn rõ chính sách loại bỏ hoặc báo lỗi. Với truy cập đa luồng, phải đồng bộ đúng cách dù iterator có tính weakly consistent.

### Tài liệu tham khảo

- [Java SE API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): thứ tự duyệt, quy tắc `null`, đặc tính iterator và đồng bộ.
- [Java SE API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html): thứ tự khóa và quy tắc `null` của khóa, giá trị.
- [Java SE API — `Collections.synchronizedSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#synchronizedSet(java.util.Set)): quy tắc đồng bộ khi duyệt collection dạng synchronized wrapper.
