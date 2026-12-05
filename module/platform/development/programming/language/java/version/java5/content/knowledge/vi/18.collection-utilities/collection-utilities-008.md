# Collections.disjoint để kiểm tra hai tập dữ liệu

## 1. Bài toán: hai tập dữ liệu có phần tử chung không?

Trong ứng dụng Java, nhiều luồng xử lý cần kiểm tra xem hai nhóm dữ liệu có giao nhau hay không:

- Danh sách người dùng đã đăng ký có chứa người dùng bị chặn không?
- Các quyền của một vai trò có trùng với nhóm quyền bị cấm không?
- Hai nhóm nhãn có chia sẻ ít nhất một nhãn không?
- Một tập mã sản phẩm có giao với danh sách mã đang ngừng bán không?

Có thể tự viết vòng lặp lồng nhau, nhưng Java Collections Framework đã có phương thức **`Collections.disjoint(c1, c2)`** từ Java 5. Phương thức trả về `true` khi hai collection **không có phần tử chung**, và `false` ngay khi tồn tại ít nhất một phần tử chung theo quy tắc nhận diện phần tử của các collection.

Ví dụ:

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<String> registered = Arrays.asList("an", "binh", "chi");
List<String> blocked = Arrays.asList("dung", "chi");

boolean noConflict = Collections.disjoint(registered, blocked);
System.out.println(noConflict); // false: "chi" xuất hiện ở cả hai
```

`Collections.disjoint` không thay đổi hai collection. Nó là phép **kiểm tra giao rỗng**, thích hợp khi chỉ cần kết luận có hay không có phần tử chung.

Trong module Java 5, đây là tiện ích Collections vẫn được duy trì và dùng trong Java hiện đại. Bài học đi từ ngữ nghĩa, ví dụ, hiệu năng và quy tắc equality đến những giới hạn với collection có comparator đặc biệt, null và truy cập đồng thời.

Một số đoạn minh họa dùng `List.of`/`Set.of` (Java 9+) và `record` (Java 16+) để mã gọn hơn; chúng không phải điều kiện để sử dụng `Collections.disjoint`. Nếu cần biên dịch source theo Java 5, thay factory collection bằng `Arrays.asList` hoặc implementation mutable phù hợp, và thay record bằng class thông thường có `equals/hashCode`.

## 2. Định nghĩa và chữ ký API

Chữ ký phương thức:

```java
public static boolean disjoint(
        Collection<?> c1,
        Collection<?> c2)
```

Ý nghĩa:

- `c1` và `c2` là hai đối tượng triển khai `Collection<?>`; có thể là `List`, `Set`, `Queue` hoặc collection khác.
- Kiểu wildcard `?` cho phép truyền hai collection có kiểu phần tử khác nhau. Phương thức chỉ cần kiểm tra phần tử có được xem là chung theo quy tắc membership của chúng hay không.
- Kết quả `true` nghĩa là **không có phần tử chung**.
- Kết quả `false` nghĩa là **có ít nhất một phần tử chung**.
- Phương thức không thêm, xóa hay sắp xếp phần tử của đầu vào.

Mô hình toán học:

```text
disjoint(A, B) = true   khi A ∩ B = ∅
disjoint(A, B) = false  khi A ∩ B ≠ ∅
```

Với hai collection:

```text
A = {red, green, blue}
B = {black, white}

A ∩ B = ∅
Collections.disjoint(A, B) = true

A = {red, green, blue}
C = {yellow, blue}

A ∩ C = {blue}
Collections.disjoint(A, C) = false
```

**Lưu ý về từ “tập”:** `Collections.disjoint` nhận `Collection`, không bắt buộc là `Set`. Vì thế đầu vào có thể chứa phần tử trùng lặp như `List`. Kết quả boolean chỉ trả lời có giao hay không, không cho biết số lượng phần tử giao và không loại bỏ duplicate.

## 3. Ví dụ với Set và List

Dùng `Set` khi bản thân bài toán mô hình hóa các phần tử duy nhất; dùng `List` khi cần giữ thứ tự hoặc phần tử trùng lặp.

```java
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

Set<String> allowedRegions = new HashSet<>(
        Arrays.asList("north", "south", "west"));

List<String> requestedRegions = Arrays.asList(
        "east", "central", "north");

boolean disjoint =
        Collections.disjoint(allowedRegions, requestedRegions);

System.out.println(disjoint); // false: có "north"
```

Nếu không có vùng chung:

```java
List<String> requested = Arrays.asList("east", "central");
boolean noOverlap = Collections.disjoint(allowedRegions, requested);

System.out.println(noOverlap); // true
```

Cùng một phương thức có thể làm việc với các loại collection khác nhau. Tuy nhiên, **hiệu năng và cách xác định bằng nhau** phụ thuộc vào implementation thực tế của mỗi collection; phần sau sẽ phân tích chi tiết.

## 4. Phân biệt kết quả true và false

Tên `disjoint` có thể khó nhớ vì phương thức trả `true` khi **không** có giao nhau:

| Quan hệ giữa hai collection | Kết quả | Diễn giải |
|---|---:|---|
| Không có phần tử chung | `true` | Hai collection rời nhau |
| Có ít nhất một phần tử chung | `false` | Hai collection giao nhau |
| Cả hai đều rỗng | `true` | Giao của hai tập rỗng là rỗng |
| Một collection rỗng | `true` | Không thể có phần tử chung |
| Truyền cùng một collection vào cả hai tham số | `true` khi collection rỗng; ngược lại `false` | Một collection không rỗng giao với chính nó |

Ví dụ cùng một collection:

```java
import java.util.Collections;
import java.util.List;

List<Integer> empty = List.of();
List<Integer> numbers = List.of(1, 2, 3);

System.out.println(Collections.disjoint(empty, empty)); // true
System.out.println(Collections.disjoint(numbers, numbers)); // false
```

`List.of` có từ Java 9. Nếu cần chạy với Java 5, có thể thay bằng `Collections.emptyList()` và `Arrays.asList(...)`; ngữ nghĩa của `disjoint` không đổi.

Một mẹo nhớ: `disjoint` có nghĩa là **không giao nhau**. Nếu muốn kiểm tra có giao nhau, phủ định kết quả:

```java
boolean hasCommonElement =
        !Collections.disjoint(first, second);
```

Tên biến nên diễn đạt đúng chiều logic để tránh viết nhầm điều kiện.

## 5. Phần tử trùng lặp không làm thay đổi kết luận

`Collections.disjoint` không đếm số lần xuất hiện. Chỉ cần tìm thấy **một phần tử chung** là kết quả `false`.

```java
List<String> first = List.of("A", "A", "B", "C");
List<String> second = List.of("D", "B", "B");

System.out.println(Collections.disjoint(first, second)); // false
```

Ở ví dụ trên:

- `A` xuất hiện nhiều lần trong `first` nhưng không có ở `second`.
- `B` có ở cả hai collection.
- Phương thức không trả số lần `B` xuất hiện và cũng không tạo collection giao.

Nếu cần số lần xuất hiện, dùng `Collections.frequency` cho từng giá trị hoặc thiết kế cấu trúc đếm phù hợp. Nếu cần lấy toàn bộ phần tử giao, hãy tạo collection kết quả; `disjoint` chỉ trả về boolean.

## 6. Cơ sở equality: thế nào được coi là cùng phần tử?

Với các collection tuân theo hợp đồng thông thường của Java Collections Framework, việc kiểm tra membership dựa trên ý nghĩa `equals` của phần tử. Vì vậy, hai đối tượng khác instance vẫn có thể được xem là cùng phần tử nếu `equals` xác định chúng bằng nhau.

```java
record UserId(String value) {}

Set<UserId> activeUsers = Set.of(new UserId("u-100"));
List<UserId> requestedUsers = List.of(new UserId("u-100"));

System.out.println(
        Collections.disjoint(activeUsers, requestedUsers)); // false
```

Hai lần tạo `new UserId("u-100")` tạo hai object khác nhau, nhưng `record` sinh `equals` theo thành phần `value`. Do đó chúng bằng nhau theo giá trị.

Với class tự định nghĩa, hãy đảm bảo `equals` và `hashCode` tuân theo hợp đồng khi dùng trong `HashSet` hoặc `HashMap`. Nếu `hashCode` thay đổi trong lúc phần tử đang nằm trong hash collection, thao tác membership có thể không tìm được phần tử như mong đợi.

```java
import java.util.Objects;

final class ProductCode {
    private final String value;

    ProductCode(String value) {
        this.value = Objects.requireNonNull(value);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof ProductCode code)) return false;
        return value.equals(code.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }
}
```

Đây là ví dụ Java hiện đại dùng pattern matching trong `instanceof`; trên Java 5 có thể viết kiểm tra kiểu và ép kiểu truyền thống. Nguyên tắc equality vẫn giống nhau.

Ví dụ `record UserId` ở trên dùng record, được chuẩn hóa từ Java 16. Nếu cần giữ source tương thích với Java 5, thay record bằng một class thông thường triển khai `equals` và `hashCode`; API `Collections.disjoint` không phụ thuộc vào record.

## 7. Phân tích độ phức tạp: phụ thuộc vào contains của collection

`Collections.disjoint` là một thuật toán tổng quát nhận hai `Collection<?>`. **API không cam kết một độ phức tạp Big-O cố định hay bắt buộc một chiến lược duyệt cụ thể.** Tài liệu Java cho phép implementation duyệt một trong hai collection và kiểm tra membership ở collection kia, hoặc dùng phép tính tương đương.

Để ước lượng chi phí, hãy xét:

- Số phần tử cần duyệt.
- Độ phức tạp của `contains(Object)` trên collection được kiểm tra.
- Comparator/equality có tốn kém không.
- Có thể dừng sớm khi tìm thấy phần tử chung hay phải duyệt hết.

Một mô hình đơn giản là:

```text
Chi phí ≈ số phần tử được duyệt
         × chi phí contains trên collection còn lại
         + chi phí iterator / comparator / equality
```

Bảng ước lượng điển hình khi dùng chiến lược duyệt một collection và gọi `contains` trên collection kia:

| Hai đầu vào | Chi phí contains điển hình | Ước lượng khi không có phần tử chung |
|---|---|---|
| `HashSet` và `HashSet` | `O(1)` trung bình | `O(n + m)` kỳ vọng |
| `List` và `List` | `O(m)` cho mỗi contains | `O(n × m)` |
| `List` và `HashSet` | `O(1)` trung bình trên hash set | `O(n + m)` kỳ vọng nếu duyệt list và tra hash set |
| `List` và `TreeSet` | `O(log m)` | `O(n log m)` nếu duyệt list và tra tree set |
| `TreeSet` và `TreeSet` | `O(log m)` cho mỗi contains | `O(n log m)` với chiến lược tra từng phần tử |

Trong bảng, `n` và `m` là kích thước hai collection. Đây là **mô hình phân tích theo chiến lược và implementation**, không phải lời hứa rằng `Collections.disjoint` luôn thực hiện đúng số vòng lặp hoặc thứ tự đó.

Với `HashSet`, `O(1)` của `contains` là kỳ vọng trung bình theo giả định hash phân bố tốt; nó không phải bảo đảm thời gian tuyệt đối cho mọi dữ liệu. Với `TreeSet`, thao tác membership thường `O(log n)` theo chiều cao cây. Với `ArrayList`, `contains` có thể phải quét tuyến tính.

**Cách đọc thực tế:** nếu hai đầu vào đều là list lớn, kiểm tra giao rỗng có thể rất tốn kém; nếu có thể dùng một hash set với equality đúng, membership thường rẻ hơn. Đừng lấy bảng Big-O này làm cam kết hợp đồng của API.

## 8. Vì sao List/List có thể thành O(n × m)?

Nếu một thuật toán duyệt từng phần tử của `first` và gọi `second.contains(element)`, mỗi lần `contains` trên `ArrayList` có thể quét tới `m` phần tử.

```java
List<Integer> first = new ArrayList<>();
List<Integer> second = new ArrayList<>();

// Giả sử mỗi list chứa nhiều phần tử và không có giá trị chung.
boolean noOverlap = Collections.disjoint(first, second);
```

Trường hợp không có phần tử chung là trường hợp phải kiểm tra hết theo chiến lược đơn giản. Với `n` phần tử ở collection thứ nhất và `m` phần tử ở collection thứ hai, tổng số phép so sánh có thể tỷ lệ `n × m`.

Nếu tìm thấy phần tử chung ở đầu quá trình, thuật toán có thể dừng sớm và nhanh hơn. Tuy nhiên, **không nên dựa vào khả năng dừng sớm để bảo đảm hiệu năng** nếu dữ liệu thường không giao nhau.

### 8.1. Khi nào chuyển một bên thành HashSet?

Nếu kiểm tra lặp đi lặp lại nhiều lần với một tập dữ liệu gần như cố định, tạo `HashSet` một lần có thể tiết kiệm đáng kể:

```java
Set<String> blockedCodes = new HashSet<>(largeBlockedList);

for (List<String> requestedCodes : batches) {
    boolean conflict =
            !Collections.disjoint(blockedCodes, requestedCodes);

    if (conflict) {
        System.out.println("Batch có mã bị chặn");
    }
}
```

Chi phí tạo set ban đầu thường `O(m)` kỳ vọng; sau đó mỗi truy vấn có thể kiểm tra membership với chi phí kỳ vọng thấp hơn so với quét list nhiều lần. Tổng lợi ích phụ thuộc số lần truy vấn và chi phí bộ nhớ bổ sung.

Không nên chuyển sang set một cách máy móc nếu:

- Dữ liệu nhỏ, kiểm tra chỉ diễn ra một lần.
- Cần giữ duplicate hoặc thứ tự cho nghiệp vụ khác.
- Collection có equality đặc biệt không tương thích với `HashSet`.
- Phần tử có `equals`/`hashCode` không ổn định.
- Chi phí tạo và giữ set lớn hơn phần tiết kiệm.

## 9. Collections.disjoint không trả về phần giao

Phương thức chỉ trả boolean. Nếu nghiệp vụ cần **các phần tử chung**, hãy dùng cấu trúc kết quả riêng.

Ví dụ tạo tập giao mà không sửa đầu vào:

```java
import java.util.HashSet;
import java.util.Set;

Set<String> first = Set.of("red", "green", "blue");
Set<String> second = Set.of("blue", "yellow");

Set<String> intersection = new HashSet<>(first);
intersection.retainAll(second);

System.out.println(intersection); // [blue] (thứ tự in không được bảo đảm)
```

`retainAll` giữ lại trong collection đích những phần tử xuất hiện trong collection truyền vào. Vì `intersection` là bản sao mutable, hai set ban đầu không bị thay đổi.

Phân biệt:

| Nhu cầu | API |
|---|---|
| Chỉ hỏi hai collection có rời nhau không | `Collections.disjoint(a, b)` |
| Hỏi có ít nhất một phần tử chung không | `!Collections.disjoint(a, b)` |
| Lấy một tập giao | Sao chép một bên rồi dùng `retainAll` |
| Loại phần tử của bên này khỏi bên kia | `removeAll` trên collection đích mutable |
| Đếm số lần xuất hiện của một phần tử | `Collections.frequency` hoặc cấu trúc đếm |

Nếu đầu vào là collection không hỗ trợ sửa đổi, gọi `retainAll` hoặc `removeAll` trực tiếp có thể ném `UnsupportedOperationException`. Sao chép sang collection mutable trước khi thay đổi là cách rõ ràng hơn.

## 10. So sánh với Stream API

Từ Java 8, có thể diễn đạt kiểm tra giao bằng Stream:

```java
boolean noOverlap =
        first.stream().noneMatch(second::contains);
```

Ý nghĩa: không có phần tử nào của `first` mà `second` chứa. Đây là biểu thức dễ đọc trong pipeline nếu đã dùng Stream.

Một cách tương đương để kiểm tra có giao:

```java
boolean hasOverlap =
        first.stream().anyMatch(second::contains);
```

Nhưng Stream **không tự làm cho contains nhanh hơn**. Nếu `second` là `ArrayList`, mỗi lần `contains` vẫn có thể tuyến tính; toàn bộ pipeline có thể là `O(n × m)` trong trường hợp xấu nhất. Nếu `second` là `HashSet`, membership thường có chi phí kỳ vọng thấp hơn.

Chọn `Collections.disjoint` khi mục tiêu đơn giản là kiểm tra hai collection rời nhau. Chọn Stream khi phép kiểm tra là một phần của pipeline lọc/biến đổi lớn hơn và cách viết giúp biểu đạt nghiệp vụ rõ ràng.

Không cần tạo Stream chỉ để thay thế một lời gọi `Collections.disjoint` ngắn gọn.

## 11. Equality không chuẩn: SortedSet và IdentityHashMap

Tài liệu Java đưa ra một cảnh báo quan trọng: nếu collection sử dụng **quy tắc equality không chuẩn**, ví dụ:

- `SortedSet` dùng comparator không nhất quán với `equals`.
- Key set của `IdentityHashMap` sử dụng so sánh identity (`==`) thay vì equality theo giá trị.

thì **cả hai collection phải sử dụng cùng quy tắc equality không chuẩn**, nếu không kết quả `Collections.disjoint` là **không xác định theo hợp đồng API**.

### 11.1. TreeSet dùng comparator bỏ qua chữ hoa/thường

```java
import java.util.Collections;
import java.util.Set;
import java.util.TreeSet;

Set<String> upper = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);
Set<String> lower = new TreeSet<>(String.CASE_INSENSITIVE_ORDER);

upper.add("JAVA");
lower.add("java");

System.out.println(Collections.disjoint(upper, lower)); // false
```

Hai `TreeSet` sử dụng cùng comparator không phân biệt chữ hoa/thường, nên `"JAVA"` và `"java"` được xem là trùng theo quy tắc membership của chúng, dù `String.equals` trả `false`.

Nếu kết hợp `TreeSet` kiểu này với `HashSet` dùng equality thông thường, **không dựa vào kết quả** của `Collections.disjoint`; Javadoc quy định kết quả undefined khi hai collection dùng các equality test không chuẩn khác nhau.

### 11.2. IdentityHashMap dùng identity thay vì equals

`IdentityHashMap` là map chuyên biệt, so sánh key bằng identity. Key set của nó vì thế có semantics khác `HashSet` thông thường.

```java
import java.util.IdentityHashMap;
import java.util.Set;

IdentityHashMap<String, Integer> identityMap = new IdentityHashMap<>();
String first = new String("java");
String second = new String("java");

identityMap.put(first, 1);

Set<String> identityKeys = identityMap.keySet();

System.out.println(first.equals(second)); // true
System.out.println(first == second);      // false
System.out.println(identityKeys.contains(second)); // false
```

Nếu nghiệp vụ cần so sánh theo identity, phải đảm bảo hai đầu vào của `disjoint` có semantics phù hợp như tài liệu yêu cầu. Đừng trộn key set identity với collection dựa trên `equals` rồi kỳ vọng một phép kiểm tra giao mang ý nghĩa thống nhất.

## 12. Phần tử null và phần tử không hợp lệ

Hai tham số collection không được là `null`:

```java
Collections.disjoint(null, List.of("A")); // NullPointerException
```

Với **phần tử null bên trong collection**, hành vi còn phụ thuộc collection kia có cho phép kiểm tra null hay không. Tài liệu API cho phép `NullPointerException` trong trường hợp một collection chứa null nhưng collection kia không xem null là phần tử hợp lệ.

Tương tự, nếu một collection có hạn chế về kiểu phần tử, kiểm tra phần tử không phù hợp có thể gây `ClassCastException` theo đặc tả của collection đó.

Ví dụ một số factory collection hiện đại không chấp nhận null:

```java
Set<String> strict = Set.of("A", "B");
// strict.contains(null) có thể ném NullPointerException.
```

Do `Collections.disjoint` được phép chọn hướng duyệt và kiểm tra containment, đừng giả định phần tử null sẽ luôn chỉ làm kết quả thành `true` hoặc `false`.

**Cách làm an toàn:** chuẩn hóa đầu vào theo hợp đồng nghiệp vụ trước khi so sánh; quy định rõ null có hợp lệ không và bảo đảm các collection đều chấp nhận các phần tử cần kiểm tra.

## 13. Collections.disjoint không tạo snapshot đồng thời

`Collections.disjoint` là một phép đọc hai collection. Nó không khóa hai đầu vào, không tạo snapshot nhất quán và không làm collection trở nên thread-safe.

Nếu một thread sửa collection trong khi thread khác đang chạy `disjoint`, kết quả có thể không phản ánh một thời điểm logic duy nhất; một số implementation có thể phát hiện sửa đổi và ném `ConcurrentModificationException`, còn các collection concurrent có semantics riêng.

Với các wrapper synchronized, việc duyệt iterator cần tuân thủ hướng dẫn đồng bộ của wrapper. Nếu nghiệp vụ cần kết quả tương ứng với **cùng một trạng thái tại một thời điểm**, hãy bảo vệ cả hai nguồn bằng một cơ chế khóa chung hoặc tạo snapshot nhất quán trước khi kiểm tra.

Không nên hiểu `Collections.disjoint` là thao tác atomic chỉ vì nó trả về một boolean.

## 14. Ứng dụng thực tế: kiểm tra quyền bị xung đột

Một ví dụ trong hệ thống phân quyền: vai trò được cấp một tập quyền, và một tập quyền bị cấm theo chính sách. Nếu có ít nhất một quyền bị cấm, không chấp nhận cấu hình.

```java
import java.util.Set;
import java.util.Collections;

Set<String> grantedPermissions = Set.of(
        "REPORT_READ",
        "USER_VIEW",
        "BILLING_EXPORT");

Set<String> forbiddenPermissions = Set.of(
        "ROOT_ADMIN",
        "BILLING_EXPORT");

boolean valid =
        Collections.disjoint(
                grantedPermissions,
                forbiddenPermissions);

if (!valid) {
    throw new IllegalArgumentException(
            "Role contains a forbidden permission");
}
```

Cách diễn đạt:

- `true`: không có quyền bị cấm trong danh sách cấp.
- `false`: có ít nhất một quyền bị cấm.

Trong hệ thống thật, quyền nên được mô hình hóa bằng enum hoặc kiểu miền nghiệp vụ nếu danh mục được kiểm soát tại compile time. `Set<String>` ở đây giúp ví dụ ngắn gọn; cần chuẩn hóa mã quyền và tránh so sánh chuỗi tự do thiếu kiểm tra.

## 15. Ứng dụng thực tế: phát hiện nhóm tài nguyên trùng nhau

Giả sử hai tác vụ dự kiến chạy song song, mỗi tác vụ sử dụng một tập tài nguyên. Nếu có tài nguyên chung, chúng có thể xung đột.

```java
import java.util.Collections;
import java.util.Set;

Set<String> taskAResources = Set.of("db:orders", "cache:users");
Set<String> taskBResources = Set.of("db:billing", "queue:email");

if (Collections.disjoint(taskAResources, taskBResources)) {
    System.out.println("No shared resource");
} else {
    System.out.println("Potential resource conflict");
}
```

Ví dụ này chỉ kiểm tra **có tài nguyên trùng tên**. Nó không tự bảo đảm hai task an toàn để chạy song song: còn có quyền truy cập, quan hệ phụ thuộc, khóa, transaction và tác động phụ thuộc dữ liệu.

Nếu mỗi tài nguyên có nhiều thuộc tính, hãy định nghĩa equality theo đúng định danh tài nguyên. Nếu chỉ so sánh tên rút gọn nhưng hai tài nguyên ở hai tenant khác nhau, kết quả có thể không phản ánh đúng nghiệp vụ.

## 16. Chọn cấu trúc dữ liệu cho truy vấn lặp lại

Giả sử hệ thống kiểm tra hàng nghìn batch, mỗi batch chứa danh sách mã, và một tập mã bị cấm hầu như không thay đổi.

**Cách trực tiếp:**

```java
for (List<String> batch : batches) {
    if (!Collections.disjoint(batch, blockedCodes)) {
        reject(batch);
    }
}
```

Nếu `blockedCodes` là list lớn, mỗi lần membership có thể tốn nhiều chi phí.

**Cách chuẩn bị chỉ mục:**

```java
Set<String> blockedIndex = new HashSet<>(blockedCodes);

for (List<String> batch : batches) {
    if (!Collections.disjoint(batch, blockedIndex)) {
        reject(batch);
    }
}
```

Việc xây `HashSet` thêm bộ nhớ `O(m)` kỳ vọng, đổi lại nhiều truy vấn có thể giảm chi phí membership. Nếu có `q` batch, chi phí tổng quát có thể chuyển từ mô hình quét lặp lại khoảng `O(q × n × m)` với list/list sang mô hình tạo index `O(m)` rồi truy vấn khoảng `O(q × n)` kỳ vọng với hash set, giả định `contains` của set hoạt động trung bình `O(1)` và không có giới hạn equality đặc biệt.

Đây là mô hình so sánh, không phải cam kết thời gian thực. Hãy đo dữ liệu thực, số lần truy vấn, tỷ lệ phần tử chung và chi phí tạo index trước khi tối ưu.

## 17. Khi nào không nên dùng Collections.disjoint?

Không phải mọi phép so sánh collection đều phù hợp với phương thức này:

| Yêu cầu | Vì sao không chỉ dùng disjoint? | Hướng phù hợp |
|---|---|---|
| Cần biết phần tử chung cụ thể | Kết quả chỉ là boolean | Tạo intersection bằng bản sao + `retainAll` |
| Cần đếm số phần tử chung | Phương thức không trả count | Duyệt/đếm hoặc dùng cấu trúc frequency |
| Cần so sánh theo một khóa khác `equals` | Equality chuẩn có thể không khớp nghiệp vụ | Tạo set các khóa đã chuẩn hóa |
| Cần tra cứu lặp lại với collection lớn | `contains` có thể tốn kém | Dùng index `HashSet`/`Map` phù hợp |
| Cần so sánh tại một snapshot đồng thời | Phương thức không khóa hai collection | Đồng bộ hoặc tạo snapshot nhất quán |
| Hai collection dùng equality đặc biệt khác nhau | Kết quả có thể undefined theo API | Chuẩn hóa semantics hoặc dùng thuật toán nghiệp vụ riêng |

Ví dụ so sánh theo mã chuẩn hóa thay vì toàn bộ object:

```java
Set<String> idsA = usersA.stream()
        .map(User::id)
        .collect(java.util.stream.Collectors.toSet());

Set<String> idsB = usersB.stream()
        .map(User::id)
        .collect(java.util.stream.Collectors.toSet());

boolean noSharedUser =
        Collections.disjoint(idsA, idsB);
```

Ở đây logic giao nhau dựa trên `User.id` chứ không dựa vào `User.equals`. Đây là cách làm rõ hợp đồng equality bằng cách chiếu về khóa ổn định trước khi so sánh.

## 18. Các lỗi thường gặp

1. **Đọc ngược boolean:** `true` là không giao; `false` là có giao. Đặt tên biến `hasCommon` và phủ định đúng cách.
2. **Nghĩ rằng phương thức chỉ nhận Set:** chữ ký nhận `Collection<?>`, nên list, queue và các collection khác cũng được truyền.
3. **Kỳ vọng lấy được phần tử giao:** API chỉ trả boolean, không trả collection kết quả.
4. **Khẳng định luôn O(n) hoặc O(n × m):** độ phức tạp phụ thuộc implementation, iterator và `contains`; API không cam kết một thuật toán cụ thể.
5. **Quên semantics comparator:** `TreeSet` có comparator không nhất quán với `equals` có thể làm equality khác collection thông thường.
6. **Trộn IdentityHashMap key set với HashSet:** hai bên dùng equality khác nhau, kết quả `disjoint` không xác định theo hợp đồng.
7. **Giả định null luôn được hỗ trợ:** một collection có thể không chấp nhận null ngay cả khi chỉ truy vấn membership.
8. **Sửa collection đồng thời:** phương thức không tạo snapshot hoặc tự đồng bộ.
9. **Dùng List khi cần nhiều truy vấn membership:** nếu dữ liệu lớn và ổn định, cân nhắc tạo hash index một lần.
10. **Dùng `removeAll` để thay cho kiểm tra không giao:** `removeAll` có thể sửa collection đích; `disjoint` chỉ đọc và trả boolean.

## 19. Bài tập vận dụng

**Bối cảnh:** Một nền tảng học tập có các nhóm học viên và các nhóm mã khóa học. Hệ thống cần kiểm tra hai danh sách đăng ký có bị trùng khóa học hoặc học viên hay không.

### Bài A — Kiểm tra cơ bản

1. Tạo hai `List<String>`, một danh sách chứa `"JAVA"` và một danh sách không chứa mã đó.
2. Gọi `Collections.disjoint` và giải thích giá trị boolean.
3. Thêm `"JAVA"` vào danh sách thứ hai rồi chạy lại.
4. Thử với hai list rỗng, một list rỗng và truyền cùng một list ở cả hai tham số.

### Bài B — Equality theo giá trị

1. Tạo class `StudentId` có trường `value` và triển khai `equals/hashCode` đúng.
2. Tạo hai object `StudentId` riêng biệt nhưng cùng giá trị.
3. Đưa mỗi object vào một set khác nhau và kiểm tra `disjoint`.
4. Bỏ override `equals/hashCode` và giải thích vì sao kết quả có thể đổi.

### Bài C — Độ phức tạp

1. Tạo hai `ArrayList` lớn không có phần tử chung; ước lượng số phép so sánh theo mô hình `O(n × m)`.
2. Tạo `HashSet` từ một bên và kiểm tra lại.
3. Giải thích chi phí xây set, chi phí bộ nhớ và lợi ích khi truy vấn lặp lại.
4. Nêu vì sao không thể khẳng định API luôn dùng collection nhỏ hơn để duyệt.

### Bài D — Comparator đặc biệt

1. Tạo hai `TreeSet<String>` dùng `String.CASE_INSENSITIVE_ORDER`.
2. Thêm `"JAVA"` vào set thứ nhất và `"java"` vào set thứ hai.
3. Kiểm tra kết quả `disjoint`.
4. Thử kết hợp một `TreeSet` này với `HashSet` thông thường; giải thích cảnh báo về equality semantics không giống nhau trong Javadoc.

### Bài E — Lấy phần giao

Viết phương thức trả về `Set<String>` chứa các mã chung mà không sửa đầu vào. So sánh cách dùng `Collections.disjoint` với cách sao chép rồi `retainAll`.

**Tiêu chí hoàn thành:** hiểu đúng ý nghĩa boolean, equality của collection, tác động của `contains` lên độ phức tạp, phân biệt kiểm tra giao rỗng với lấy phần giao và nhận biết các collection có equality không chuẩn.

## 20. Ghi nhớ trọng tâm

- `Collections.disjoint(c1, c2)` trả `true` khi hai collection **không có phần tử chung**, trả `false` nếu tìm thấy ít nhất một phần tử chung.
- Phương thức nhận `Collection<?>` nên không bắt buộc hai đầu vào là `Set` hoặc cùng kiểu generic.
- Nó không thay đổi collection, không đếm phần tử chung và không trả về intersection.
- Hiệu năng phụ thuộc vào cách implementation duyệt và chi phí `contains`; `HashSet` thường cho membership kỳ vọng `O(1)`, `ArrayList` là `O(n)` và `TreeSet` là `O(log n)`.
- Java API **không cam kết thuật toán hoặc Big-O cố định** cho `disjoint`; hãy xem độ phức tạp là ước lượng theo cấu trúc dữ liệu và implementation.
- Nếu một bên dùng equality không chuẩn (ví dụ `TreeSet` với comparator không tương thích `equals` hoặc key set của `IdentityHashMap`), hai collection phải dùng cùng equality semantics; nếu khác nhau, kết quả undefined.
- Kiểm tra null, phần tử không hợp lệ và việc sửa đổi đồng thời; `disjoint` không tự cung cấp snapshot hay đồng bộ.
- Khi cần phần tử giao, hãy tạo collection kết quả; khi truy vấn lặp lại nhiều lần, cân nhắc xây index phù hợp.

### Tài liệu tham khảo chuẩn

- [Java SE API — Collections.disjoint](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#disjoint(java.util.Collection,java.util.Collection))
- [Java SE API — Collection](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collection.html)
- [Java SE API — Set](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Set.html)
- [Java SE API — HashSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/HashSet.html)
- [Java SE API — TreeSet](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/TreeSet.html)
- [Java SE API — IdentityHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IdentityHashMap.html)
