# Sao chép và lấy phần bù của tập enum

## 1. Bối cảnh và mục tiêu

`EnumSet<E>` là cách biểu diễn tập hợp các giá trị của **một kiểu `enum` duy nhất**. API này xuất hiện từ Java 5 và vẫn là lựa chọn phù hợp trong Java hiện đại khi cần tập quyền, tập trạng thái, nhóm thao tác hoặc các tùy chọn được xác định bằng `enum`. Khác với một `Set` tổng quát, `EnumSet` biết **toàn bộ giá trị hợp lệ** của kiểu phần tử, nên hỗ trợ trực tiếp hai phép toán quan trọng:

- **Sao chép** bằng `EnumSet.copyOf(...)`: tạo một tập độc lập có cùng phần tử với tập nguồn.
- **Lấy phần bù** bằng `EnumSet.complementOf(...)`: tạo tập chứa mọi hằng của kiểu `enum` **không có trong tập nguồn**.

Hai phép toán thường đi cùng nhau: chụp một bản sao trước khi chỉnh sửa danh sách lựa chọn, tìm trạng thái còn thiếu hoặc tính phần còn lại của một tập đã chọn.

Sau bài này, người học có thể:

1. Dùng `copyOf` để sao chép `EnumSet` mà không vô tình thay đổi dữ liệu ban đầu.
2. Hiểu sự khác nhau giữa hai overload `copyOf(EnumSet)` và `copyOf(Collection)`, đặc biệt khi nguồn rỗng.
3. Xác định chính xác “tập toàn phần” mà `complementOf` sử dụng.
4. Tính phần bù trong một tập con nghiệp vụ bằng `removeAll` khi `complementOf` không phù hợp.
5. Tránh các sai sót về dữ liệu có thể sửa đổi, quyền truy cập và thay đổi danh sách hằng enum.

## 2. Tập toàn phần của một kiểu enum

Giả sử ứng dụng quản lý những thao tác sau:

```java
enum Action {
    READ,
    CREATE,
    UPDATE,
    DELETE
}
```

**Tập toàn phần** của `Action` là:

```text
U = { READ, CREATE, UPDATE, DELETE }
```

`EnumSet.allOf(Action.class)` tạo tập chứa toàn bộ `U`; `EnumSet.noneOf(Action.class)` tạo tập rỗng nhưng vẫn biết kiểu phần tử là `Action`.

```java
import java.util.EnumSet;

EnumSet<Action> allActions = EnumSet.allOf(Action.class);
EnumSet<Action> noActions = EnumSet.noneOf(Action.class);
EnumSet<Action> selected = EnumSet.of(Action.READ, Action.UPDATE);

System.out.println(allActions); // [READ, CREATE, UPDATE, DELETE]
System.out.println(noActions);   // []
System.out.println(selected);    // [READ, UPDATE]
```

`EnumSet` không chứa giá trị `null`, không có phần tử trùng và duyệt theo thứ tự các hằng được khai báo trong `enum`. Thứ tự hiển thị ở đây không phản ánh thứ tự thêm vào tập; nó phản ánh thứ tự khai báo `READ`, `CREATE`, `UPDATE`, `DELETE`.

Tập toàn phần `U` là điểm xuất phát để hiểu phần bù: **phần bù phụ thuộc vào toàn bộ hằng của kiểu enum**, không chỉ các hằng mà ứng dụng xem là đang được phép sử dụng.

## 3. Sao chép `EnumSet` bằng `copyOf`

### 3.1. Bản sao độc lập với tập gốc

```java
import java.util.EnumSet;

EnumSet<Action> original = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> copy = EnumSet.copyOf(original);

copy.add(Action.CREATE);
copy.remove(Action.READ);

System.out.println(original); // [READ, UPDATE]
System.out.println(copy);     // [CREATE, UPDATE]
```

`copy` và `original` là hai đối tượng tập hợp độc lập:

- Thêm/xóa phần tử khỏi `copy` **không sửa** `original`.
- Bản sao có cùng kiểu phần tử và cùng các phần tử tại thời điểm sao chép.
- Các phần tử là hằng `enum` vốn có định danh duy nhất cho mỗi hằng; không cần sao chép sâu từng hằng.
- Cả hai tập vẫn **có thể sửa đổi**. Sao chép không đồng nghĩa với tạo tập bất biến.

Nếu chỉ gán tham chiếu, sẽ **không** có bản sao:

```java
EnumSet<Action> original = EnumSet.of(Action.READ);
EnumSet<Action> alias = original;

alias.add(Action.DELETE);
System.out.println(original); // [READ, DELETE]
```

Vì `alias` và `original` cùng trỏ đến một tập, thay đổi qua biến nào cũng tác động lên một đối tượng. Hãy chọn `EnumSet.copyOf(original)` nếu muốn giữ nguyên tập nguồn.

### 3.2. Hai dạng `copyOf` và sự khác nhau khi nguồn rỗng

`EnumSet` cung cấp hai overload:

```java
static <E extends Enum<E>> EnumSet<E> copyOf(EnumSet<E> source)
static <E extends Enum<E>> EnumSet<E> copyOf(Collection<E> source)
```

Đây là **chữ ký minh họa** cho hai phương thức `static` của `EnumSet`. Cả hai đều trả về một `EnumSet` mới; điểm khác biệt là khả năng biết được kiểu `enum` của tập nguồn rỗng.

| Nguồn | `EnumSet.copyOf(source)` | Lý do |
| --- | --- | --- |
| `EnumSet` không rỗng | Thành công | Sao chép tập và kiểu phần tử. |
| `EnumSet.noneOf(Action.class)` | Thành công, kết quả rỗng | `EnumSet` vẫn lưu thông tin kiểu enum khi rỗng. |
| `Collection<Action>` không rỗng, không phải `EnumSet` | Thành công | Kiểu enum suy ra từ phần tử trong nguồn. |
| `Collection<Action>` rỗng, không phải `EnumSet` | Ném `IllegalArgumentException` | Không thể suy ra lớp enum từ phần tử vì không có phần tử nào. |

Ví dụ:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

EnumSet<Action> emptyEnumSet = EnumSet.noneOf(Action.class);
EnumSet<Action> emptyCopy = EnumSet.copyOf(emptyEnumSet);
System.out.println(emptyCopy.isEmpty()); // true

Set<Action> ordinaryEmptySet = Collections.emptySet();
// EnumSet.copyOf(ordinaryEmptySet);
// Dòng trên biên dịch được nhưng ném IllegalArgumentException lúc chạy.
```

Một chi tiết hữu ích: overload `copyOf(Collection)` cũng nhận biết **đối tượng nguồn thực sự là `EnumSet`**. Vì vậy nếu biến có kiểu tĩnh `Collection<Action>` nhưng đang giữ một `EnumSet` rỗng, lệnh vẫn sao chép thành công:

```java
import java.util.Collection;
import java.util.EnumSet;

Collection<Action> emptySource = EnumSet.noneOf(Action.class);
EnumSet<Action> result = EnumSet.copyOf(emptySource);
System.out.println(result); // []
```

**Quy tắc:** đừng dùng `EnumSet.copyOf(collection)` một cách mù quáng nếu `collection` có thể là một bộ sưu tập thông thường đang rỗng.

### 3.3. Sao chép an toàn từ `Collection` có thể rỗng

Khi biết trước kiểu `enum`, luôn có thể tạo tập rỗng đúng kiểu rồi thêm các phần tử:

```java
import java.util.Collection;
import java.util.EnumSet;

public final class ActionSets {
    private ActionSets() {
    }

    public static EnumSet<Action> copyFrom(Collection<Action> source) {
        EnumSet<Action> result = EnumSet.noneOf(Action.class);
        result.addAll(source);
        return result;
    }
}
```

Ví dụ `copyFrom(Collections.<Action>emptySet())` trả về `EnumSet<Action>` rỗng, không ném lỗi do không suy ra được kiểu. Phương thức yêu cầu `source` khác `null` và các phần tử đều là `Action` hợp lệ; nếu nguồn chứa `null`, `EnumSet` không chấp nhận phần tử đó.

Với một utility dùng được cho nhiều kiểu enum, có thể truyền lớp enum tường minh:

```java
import java.util.Collection;
import java.util.EnumSet;

public static <E extends Enum<E>> EnumSet<E> copyAs(
        Class<E> enumType, Collection<? extends E> source) {
    EnumSet<E> result = EnumSet.noneOf(enumType);
    result.addAll(source);
    return result;
}
```

Đoạn trên minh họa **phương thức đặt trong một class**. Kiểu `Class<E>` giúp tạo tập đúng kiểu ngay cả khi `source` rỗng. Đây là mẫu hữu ích cho các thư viện xử lý danh sách lựa chọn tổng quát.

## 4. Lấy phần bù với `EnumSet.complementOf`

Cho tập `A` chứa một số hằng của kiểu enum `E`, `EnumSet.complementOf(A)` trả về tập `U \\ A`, trong đó `U` là tập gồm **mọi hằng được khai báo trong `E`**.

```java
import java.util.EnumSet;

EnumSet<Action> selected = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> notSelected = EnumSet.complementOf(selected);

System.out.println(selected);    // [READ, UPDATE]
System.out.println(notSelected); // [CREATE, DELETE]
```

Phần bù có các tính chất sau:

1. `selected` giữ nguyên; `notSelected` là một tập mới, độc lập.
2. Hai tập không có phần tử chung: `A ∩ complement(A) = ∅`.
3. Hợp hai tập bằng toàn bộ hằng enum: `A ∪ complement(A) = U`.
4. Lấy phần bù hai lần cho ra **cùng tập phần tử** ban đầu: `complement(complement(A)) = A`.
5. Phần bù của tập rỗng là toàn bộ `U`; phần bù của toàn bộ `U` là tập rỗng.

Đặc biệt, `complementOf` cần tham số là **`EnumSet`**, không nhận một `Collection` thông thường. Nếu dữ liệu nằm trong `Set<Action>` hoặc `List<Action>`, hãy chuyển sang `EnumSet` đúng kiểu trước.

### 4.1. Hai trường hợp biên

```java
EnumSet<Action> empty = EnumSet.noneOf(Action.class);
EnumSet<Action> all = EnumSet.allOf(Action.class);

System.out.println(EnumSet.complementOf(empty));
// [READ, CREATE, UPDATE, DELETE]

System.out.println(EnumSet.complementOf(all));
// []
```

Trường hợp phần bù của tập rỗng không cần suy đoán kiểu vì `EnumSet.noneOf(Action.class)` đã xác định rõ tập toàn phần.

### 4.2. Sao chép trước khi chuyển trạng thái lựa chọn

```java
EnumSet<Action> original = EnumSet.of(Action.READ, Action.CREATE);

EnumSet<Action> updated = EnumSet.copyOf(original);
updated.remove(Action.CREATE);
updated.add(Action.UPDATE);

EnumSet<Action> remaining = EnumSet.complementOf(updated);

System.out.println(original);  // [READ, CREATE]
System.out.println(updated);   // [READ, UPDATE]
System.out.println(remaining); // [CREATE, DELETE]
```

Mẫu này phù hợp khi cần tính một cấu hình dự kiến, kiểm tra kết quả và chỉ thay đổi cấu hình thật sau khi đã xác nhận. Cả `copyOf` lẫn `complementOf` đều tạo kết quả mới nên không làm thay đổi tập đầu vào.

## 5. Phần bù theo toàn bộ enum khác với phần còn lại trong nghiệp vụ

`complementOf` luôn lấy phần bù trong **toàn bộ kiểu enum**. Điều này đúng theo API nhưng đôi khi không khớp với phạm vi mà nghiệp vụ yêu cầu.

Giả sử chỉ hai thao tác `READ` và `UPDATE` được cấp cho một nhóm người dùng. Câu hỏi “còn thao tác nào trong danh sách được cấp mà người dùng chưa chọn?” khác với câu hỏi “trong mọi hằng `Action`, hằng nào chưa được chọn?”.

```java
EnumSet<Action> eligible = EnumSet.of(Action.READ, Action.UPDATE);
EnumSet<Action> selected = EnumSet.of(Action.READ);

EnumSet<Action> complement = EnumSet.complementOf(selected);
// [CREATE, UPDATE, DELETE] -- phần bù trên toàn bộ Action

EnumSet<Action> remainingEligible = EnumSet.copyOf(eligible);
remainingEligible.removeAll(selected);
// [UPDATE] -- chỉ phần còn lại trong eligible
```

Về mặt tập hợp:

```text
U = { READ, CREATE, UPDATE, DELETE }
eligible = { READ, UPDATE }
selected = { READ }

U \\ selected        = { CREATE, UPDATE, DELETE }
eligible \\ selected = { UPDATE }
```

Đối với logic phân quyền, tính toán dựa trên **tập quyền được cấp thực sự** thường an toàn và rõ nghĩa hơn lấy phần bù trên toàn bộ hằng enum. Nếu sau này thêm hằng `EXPORT` vào `Action`, `complementOf(selected)` sẽ tự bao gồm `EXPORT` khi nó chưa được chọn. Kết quả đó có thể đúng với giao diện “các giá trị chưa chọn”, nhưng **không nên được mặc nhiên hiểu là các quyền được phép cấp**.

### 5.1. Tính phần còn lại bằng một hàm rõ ràng

```java
import java.util.EnumSet;

public static EnumSet<Action> remainingWithin(
        EnumSet<Action> allowed, EnumSet<Action> selected) {
    EnumSet<Action> remaining = EnumSet.copyOf(allowed);
    remaining.removeAll(selected);
    return remaining;
}
```

Ưu điểm:

- Nếu `allowed` rỗng, hàm vẫn trả về tập rỗng hợp lệ.
- Không sửa `allowed` hoặc `selected`.
- Những giá trị không có trong `allowed` sẽ không xuất hiện trong kết quả.

Đây là phép hiệu tập hợp `allowed \\ selected`, khác bản chất với `complementOf(selected)` nếu `allowed` chỉ là tập con của toàn bộ enum.

## 6. Sao chép để kiểm soát khả năng sửa đổi

### 6.1. Bản sao `EnumSet` vẫn là tập có thể sửa

```java
EnumSet<Action> configured = EnumSet.of(Action.READ);
EnumSet<Action> editableCopy = EnumSet.copyOf(configured);
editableCopy.add(Action.CREATE); // Hợp lệ
```

Nếu phải trả kết quả cho một thành phần khác và muốn nó chỉ đọc, có thể trả về một bản sao được bao bọc bởi `Collections.unmodifiableSet`:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

public static Set<Action> readonlySnapshot(EnumSet<Action> source) {
    return Collections.unmodifiableSet(EnumSet.copyOf(source));
}
```

Kết quả không cho phép thêm hoặc xóa phần tử qua API của `Set`. Vì lớp bao được tạo trên **bản sao riêng** không bị lộ ra bên ngoài, những thay đổi tiếp theo đối với `source` cũng không làm đổi kết quả đã trả về.

Cần phân biệt:

| Cách viết | Thay đổi `source` có hiện trên kết quả? | Có thể sửa kết quả? |
| --- | --- | --- |
| `Set<Action> alias = source;` | Có | Có |
| `EnumSet.copyOf(source)` | Không | Có |
| `Collections.unmodifiableSet(source)` | Có, vì là view trên tập gốc | Không qua view |
| `Collections.unmodifiableSet(EnumSet.copyOf(source))` | Không | Không qua view |

`EnumSet` **không tự đồng bộ hóa**. Một bản sao hữu ích để tránh chia sẻ đối tượng có thể sửa; bản thân việc sao chép từ tập bị sửa đồng thời không phải một thao tác snapshot nguyên tử được bảo đảm. Nếu nhiều luồng cần đọc/ghi chung, hãy tổ chức đồng bộ hoặc chuyển giao dữ liệu thích hợp.

### 6.2. Không trộn lẫn `EnumSet` và `EnumMap`

`EnumSet<Action>` biểu diễn **những hành động có mặt** trong tập. `EnumMap<Action, V>` biểu diễn **giá trị liên kết với từng hành động**, ví dụ chuỗi hiển thị hoặc cấu hình cho từng hành động.

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumMap<Action, String> labels = new EnumMap<Action, String>(Action.class);
labels.put(Action.READ, "Xem");
labels.put(Action.CREATE, "Tạo");

EnumSet<Action> labeled = EnumSet.noneOf(Action.class);
labeled.addAll(labels.keySet());

EnumSet<Action> unlabeled = EnumSet.complementOf(labeled);
System.out.println(unlabeled); // [UPDATE, DELETE]
```

Trong ví dụ này, `EnumMap` giữ ánh xạ khóa–giá trị, còn `EnumSet` thực hiện phép bù của tập khóa. Không có API `EnumMap.complementOf`; cần chuyển câu hỏi về **tập các khóa** nếu mục tiêu là tìm những hằng chưa có trong bản đồ.

## 7. Các lỗi thường gặp

| Tình huống | Hệ quả | Cách xử lý |
| --- | --- | --- |
| `EnumSet.copyOf(Collections.emptySet())` | `IllegalArgumentException` vì nguồn rỗng không phải `EnumSet`. | `noneOf(Action.class)` rồi `addAll`, hoặc sao chép một `EnumSet` đúng kiểu. |
| `EnumSet<Action> b = a;` để “sao chép” | Chỉ tạo bí danh; sửa `b` cũng sửa `a`. | Dùng `EnumSet.copyOf(a)`. |
| Cho rằng `copyOf` trả về tập bất biến | Người nhận vẫn có thể `add` hoặc `remove`. | Trả `Collections.unmodifiableSet(EnumSet.copyOf(a))` nếu cần bản sao chỉ đọc. |
| `complementOf` trên tập quyền đã chọn rồi coi kết quả là quyền hợp lệ | Có thể vô tình đưa vào hằng enum không thuộc phạm vi được cấp. | Xác định tập hợp lệ, sau đó lấy hiệu bằng `copyOf(allowed)` và `removeAll(selected)`. |
| Cho rằng phần bù không đổi khi enum được mở rộng | Thêm hằng mới làm thay đổi tập toàn phần `U`. | Xem xét lại logic dựa vào phần bù khi thêm hằng. |
| Dùng `complementOf` trực tiếp trên `List<Action>` hoặc `Set<Action>` | Không đúng kiểu tham số của API. | Chuyển về `EnumSet` bằng cách có xét nguồn rỗng. |
| Chia sẻ một `EnumSet` có thể sửa cho nhiều luồng | Có thể phát sinh lỗi đồng thời hoặc dữ liệu không nhất quán. | Kiểm soát quyền sở hữu dữ liệu và đồng bộ khi cần. |

## 8. Ví dụ tổng hợp: tập tính năng đang bật và chưa bật

Ví dụ dưới đây sử dụng API có từ Java 5 và vẫn còn phù hợp trong mã Java hiện đại:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

public class FeatureSelectionDemo {
    enum Feature {
        SEARCH, FILTER, EXPORT, HISTORY
    }

    public static Set<Feature> selectedSnapshot(EnumSet<Feature> selected) {
        return Collections.unmodifiableSet(EnumSet.copyOf(selected));
    }

    public static EnumSet<Feature> notSelected(EnumSet<Feature> selected) {
        return EnumSet.complementOf(selected);
    }

    public static EnumSet<Feature> remainingAvailable(
            EnumSet<Feature> available, EnumSet<Feature> selected) {
        EnumSet<Feature> result = EnumSet.copyOf(available);
        result.removeAll(selected);
        return result;
    }

    public static void main(String[] args) {
        EnumSet<Feature> selected =
                EnumSet.of(Feature.SEARCH, Feature.FILTER);
        EnumSet<Feature> available =
                EnumSet.of(Feature.SEARCH, Feature.FILTER, Feature.EXPORT);

        Set<Feature> snapshot = selectedSnapshot(selected);
        EnumSet<Feature> unselected = notSelected(selected);
        EnumSet<Feature> remaining =
                remainingAvailable(available, selected);

        selected.add(Feature.HISTORY);

        System.out.println(snapshot);   // [SEARCH, FILTER]
        System.out.println(unselected); // [EXPORT, HISTORY]
        System.out.println(remaining);  // [EXPORT]
        System.out.println(selected);   // [SEARCH, FILTER, HISTORY]
    }
}
```

Phân tích:

- `snapshot` giữ các lựa chọn ở thời điểm sao chép và không đổi khi `selected` thay đổi.
- `unselected` là phần bù tính **tại thời điểm gọi**, gồm hai hằng chưa được chọn ban đầu. Nó cũng không tự cập nhật khi tập gốc thay đổi.
- `remaining` lấy hiệu trong phạm vi `available`, vì vậy không bao gồm `HISTORY` dù giá trị này có trong toàn bộ enum.

Ví dụ cho thấy ba nhu cầu khác nhau: **giữ nguyên một thời điểm**, **tính phần bù toàn bộ**, và **tính phần còn lại trong một phạm vi nghiệp vụ**.

## 9. Ghi nhớ để áp dụng

1. Dùng `EnumSet.copyOf(enumSet)` khi cần bản sao độc lập; nguồn rỗng là `EnumSet` vẫn hợp lệ.
2. Với `Collection` thông thường có thể rỗng, tạo `EnumSet.noneOf(EnumType.class)` rồi `addAll` để tránh lỗi không suy ra được kiểu.
3. Dùng `EnumSet.complementOf(set)` khi câu hỏi thật sự là “những hằng nào trong **toàn bộ enum** chưa nằm trong tập?”.
4. Dùng `EnumSet.copyOf(allowed)` và `removeAll(selected)` khi cần “những phần tử còn lại trong **tập hợp lệ**?”.
5. Bản sao `EnumSet` là bản sao của **tập**, không tạo kiểu enum mới và cũng không tự bất biến; dùng lớp bao chỉ đọc nếu cần.

## Tài liệu tham khảo

- [Java SE API: `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html) — `noneOf`, `allOf`, `copyOf`, `complementOf`, tính chất tập hợp, ngoại lệ khi nguồn rỗng.
- [Java SE API: `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) — cách lưu giá trị theo khóa enum, khác với nhu cầu lưu một tập enum.
- [Java SE API: `Collections.unmodifiableSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Collections.html#unmodifiableSet(java.util.Set)) — tạo view chỉ đọc; kết hợp với bản sao khi cần tách khỏi nguồn.
