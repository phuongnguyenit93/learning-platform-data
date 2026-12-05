# Phép hợp, giao và hiệu trên `EnumSet` trong Java

`EnumSet<E>` là một tập hợp chuyên dụng cho các giá trị thuộc **cùng một kiểu `enum`**. Khi cần kết hợp các nhóm trạng thái, quyền thao tác, tính năng hoặc tùy chọn cố định, `EnumSet` cho phép thực hiện các phép toán tập hợp quen thuộc: **hợp** (*union*), **giao** (*intersection*) và **hiệu** (*difference*). Các phép toán này được thực hiện bằng những phương thức chuẩn của `Set`, không cần tự viết vòng lặp kiểm tra từng hằng enum.

Bài học thuộc chương **EnumSet và EnumMap** trong module `JAVA_VERSION_JAVA5`, nơi hệ thống hóa các tính năng từ Java 5 còn được sử dụng trong Java hiện đại. `EnumSet` được giới thiệu từ Java 5 và vẫn phù hợp để biểu diễn một nhóm giá trị enum. Trọng tâm của bài là ý nghĩa toán học, phương thức Java tương ứng, tác động lên dữ liệu gốc và cách áp dụng an toàn trong mã thực tế.

## 1. Nhắc lại cách biểu diễn tập hợp bằng `EnumSet`

Giả sử ứng dụng có các quyền thao tác cố định:

```java
enum Permission {
    READ, WRITE, DELETE, EXPORT, ADMIN
}
```

Ta xây dựng hai tập quyền:

```java
import java.util.EnumSet;

EnumSet<Permission> teamA = EnumSet.of(
    Permission.READ, Permission.WRITE, Permission.EXPORT
);

EnumSet<Permission> teamB = EnumSet.of(
    Permission.READ, Permission.DELETE, Permission.EXPORT
);
```

Khi viết dưới dạng toán học:

- `A = {READ, WRITE, EXPORT}`.
- `B = {READ, DELETE, EXPORT}`.

`EnumSet` lưu **mỗi hằng tối đa một lần**, vì vậy thêm `READ` nhiều lần không tạo ra phần tử trùng lặp. Các phần tử khi duyệt hoặc in ra tuân theo **thứ tự khai báo hằng trong enum**, không phụ thuộc thứ tự thêm vào tập.

Mọi phần tử của một `EnumSet<Permission>` phải thuộc enum `Permission`; chẳng hạn `EnumSet<DayOfWeek>` là một kiểu tập hợp khác. Sự ràng buộc kiểu ngay khi biên dịch giúp tránh trộn các nhóm hằng không liên quan.

## 2. Ba phép toán cốt lõi và phương thức Java tương ứng

| Phép toán | Ký hiệu toán học | Kết quả với A và B | Phương thức `EnumSet` sử dụng |
| --- | --- | --- | --- |
| Hợp | `A ∪ B` | `{READ, WRITE, DELETE, EXPORT}` | `addAll(B)` |
| Giao | `A ∩ B` | `{READ, EXPORT}` | `retainAll(B)` |
| Hiệu | `A \ B` | `{WRITE}` | `removeAll(B)` |

Ba phương thức `addAll`, `retainAll` và `removeAll` được kế thừa từ hợp đồng của Java Collections. **Chúng thay đổi trực tiếp tập nhận lời gọi**, nên cần chú ý giữ dữ liệu gốc khi phải tính nhiều kết quả độc lập.

### 2.1. Phép hợp: `addAll`

**Hợp** chứa tất cả hằng xuất hiện trong `A` hoặc `B` (kể cả khi hằng xuất hiện ở cả hai tập).

```java
EnumSet<Permission> union = EnumSet.copyOf(teamA);
union.addAll(teamB);

System.out.println(union);
// [READ, WRITE, DELETE, EXPORT]
```

`EnumSet.copyOf(teamA)` tạo tập mới ban đầu chứa các phần tử của `teamA`; `union.addAll(teamB)` thêm các phần tử còn thiếu từ `teamB` vào bản sao. `teamA` và `teamB` vẫn giữ nguyên.

### 2.2. Phép giao: `retainAll`

**Giao** chỉ giữ các hằng xuất hiện **đồng thời** trong cả hai tập.

```java
EnumSet<Permission> intersection = EnumSet.copyOf(teamA);
intersection.retainAll(teamB);

System.out.println(intersection);
// [READ, EXPORT]
```

`retainAll(teamB)` loại khỏi `intersection` các hằng không có trong `teamB`. Phép giao thường được dùng để tìm những lựa chọn **đồng thời thỏa hai điều kiện**, chẳng hạn tính năng thiết bị hỗ trợ và tính năng người dùng được phép sử dụng.

### 2.3. Phép hiệu: `removeAll`

**Hiệu** `A \ B` giữ các hằng thuộc `A` nhưng **không thuộc** `B`.

```java
EnumSet<Permission> difference = EnumSet.copyOf(teamA);
difference.removeAll(teamB);

System.out.println(difference);
// [WRITE]
```

Phép hiệu có **thứ tự**: `A \ B` thường khác `B \ A`.

```java
EnumSet<Permission> reverseDifference = EnumSet.copyOf(teamB);
reverseDifference.removeAll(teamA);

System.out.println(reverseDifference);
// [DELETE]
```

Ở đây `WRITE` chỉ nằm trong A; `DELETE` chỉ nằm trong B. Cần xác định rõ tập nào là **tập nguồn** và tập nào là **tập loại trừ** khi viết nghiệp vụ.

## 3. Ví dụ chạy đầy đủ: tính hợp, giao và hiệu mà không sửa đầu vào

Chương trình dưới đây sử dụng một enum và hai nhóm quyền, thực hiện đầy đủ các phép toán rồi xác minh tập ban đầu còn nguyên:

```java
import java.util.EnumSet;

public class EnumSetOperationsDemo {
    enum Permission {
        READ, WRITE, DELETE, EXPORT, ADMIN
    }

    public static void main(String[] args) {
        EnumSet<Permission> teamA = EnumSet.of(
            Permission.READ, Permission.WRITE, Permission.EXPORT
        );
        EnumSet<Permission> teamB = EnumSet.of(
            Permission.READ, Permission.DELETE, Permission.EXPORT
        );

        EnumSet<Permission> union = EnumSet.copyOf(teamA);
        union.addAll(teamB);

        EnumSet<Permission> intersection = EnumSet.copyOf(teamA);
        intersection.retainAll(teamB);

        EnumSet<Permission> differenceAB = EnumSet.copyOf(teamA);
        differenceAB.removeAll(teamB);

        EnumSet<Permission> differenceBA = EnumSet.copyOf(teamB);
        differenceBA.removeAll(teamA);

        System.out.println("A: " + teamA);
        System.out.println("B: " + teamB);
        System.out.println("A union B: " + union);
        System.out.println("A intersect B: " + intersection);
        System.out.println("A minus B: " + differenceAB);
        System.out.println("B minus A: " + differenceBA);
    }
}
```

Kết quả:

```text
A: [READ, WRITE, EXPORT]
B: [READ, DELETE, EXPORT]
A union B: [READ, WRITE, DELETE, EXPORT]
A intersect B: [READ, EXPORT]
A minus B: [WRITE]
B minus A: [DELETE]
```

Thứ tự in ra phản ánh thứ tự khai báo `READ, WRITE, DELETE, EXPORT, ADMIN`. Hằng `ADMIN` không nằm trong A hoặc B nên không xuất hiện trong các phép hợp, giao hoặc hiệu trên hai tập này.

## 4. Vì sao nên sao chép `EnumSet` trước khi thực hiện phép toán?

Các thao tác có tính **thay đổi trạng thái** (*mutating operations*). Ví dụ:

```java
EnumSet<Permission> result = teamA; // Chỉ sao chép tham chiếu!
result.removeAll(teamB);            // teamA cũng bị thay đổi
```

Sau lệnh gán `result = teamA`, cả hai biến cùng trỏ tới **một đối tượng**. Lệnh `removeAll` sẽ sửa `teamA` thành `[WRITE]`. Nếu hệ thống cần tái sử dụng `teamA` để tính giao hoặc hợp, các phép tính tiếp theo có thể cho kết quả sai vì đầu vào đã bị thay đổi.

Cách viết an toàn để giữ nguyên đầu vào:

```java
EnumSet<Permission> result = EnumSet.copyOf(teamA);
result.removeAll(teamB);
```

`EnumSet.copyOf(teamA)` tạo **một tập độc lập**; việc thêm hoặc xóa phần tử trong `result` không thay đổi `teamA`. Enum constants là các đối tượng có định danh cố định và bản thân `EnumSet` chỉ cần sao chép tập phần tử; không có nhu cầu sao chép sâu từng hằng.

Các phương thức `addAll`, `retainAll` và `removeAll` trả về `boolean`, cho biết **tập nhận lời gọi có thực sự thay đổi hay không**, chứ không trả về tập kết quả:

```java
EnumSet<Permission> copy = EnumSet.copyOf(teamA);
boolean changed = copy.addAll(teamB); // true: có thêm DELETE
boolean changedAgain = copy.addAll(teamB); // false: không có gì mới
```

Do đó, không thể viết `EnumSet<Permission> union = teamA.addAll(teamB)` vì kiểu trả về là `boolean`. Cần tạo bản sao và gọi phép toán trên bản sao như các ví dụ ở trên.

## 5. Viết hàm tái sử dụng cho các phép toán tập hợp

Khi một ứng dụng thường xuyên tính hợp, giao hoặc hiệu, có thể đóng gói logic bằng các hàm generic nhận `EnumSet<E>`. Hàm sẽ trả về một tập mới và không sửa các đầu vào:

```java
import java.util.EnumSet;

public final class EnumSetAlgebra {
    private EnumSetAlgebra() {
    }

    public static <E extends Enum<E>> EnumSet<E> union(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.addAll(right);
        return result;
    }

    public static <E extends Enum<E>> EnumSet<E> intersection(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.retainAll(right);
        return result;
    }

    public static <E extends Enum<E>> EnumSet<E> difference(
            EnumSet<E> left, EnumSet<E> right) {
        EnumSet<E> result = EnumSet.copyOf(left);
        result.removeAll(right);
        return result;
    }
}
```

Sử dụng trong chương trình có enum `Permission`:

```java
EnumSet<Permission> allVisible = EnumSetAlgebra.union(teamA, teamB);
EnumSet<Permission> common = EnumSetAlgebra.intersection(teamA, teamB);
EnumSet<Permission> onlyA = EnumSetAlgebra.difference(teamA, teamB);
```

Giới hạn generic `<E extends Enum<E>>` bảo đảm kiểu phần tử là enum. Vì các hàm nhận `EnumSet<E>` trực tiếp, `EnumSet.copyOf(left)` hoạt động **kể cả khi `left` đang rỗng**, do kiểu enum đã được biết từ tập đầu vào. Cách này thích hợp với những API sử dụng `EnumSet` làm kiểu dữ liệu chính.

## 6. Các trường hợp biên và lỗi dễ gặp

### 6.1. Tập rỗng và tạo `EnumSet` đúng kiểu

Một tập rỗng vẫn cần biết nó chứa các giá trị của enum nào:

```java
EnumSet<Permission> empty = EnumSet.noneOf(Permission.class);
EnumSet<Permission> copy = EnumSet.copyOf(empty);

System.out.println(copy); // []
```

Phân biệt **hai trường hợp của `copyOf`**:

- `EnumSet.copyOf(EnumSet<E>)` sao chép được cả một `EnumSet` rỗng vì tập nguồn biết kiểu enum.
- `EnumSet.copyOf(Collection<E>)` không thể suy ra kiểu enum từ một collection rỗng thông thường và sẽ ném `IllegalArgumentException`.

Ví dụ cần tránh:

```java
// Ném IllegalArgumentException vì collection rỗng không cung cấp kiểu enum:
// EnumSet<Permission> invalid = EnumSet.copyOf(
//     java.util.Collections.<Permission>emptySet()
// );
```

Khi đã biết `Permission.class`, dùng `EnumSet.noneOf(Permission.class)` để khởi tạo tập rỗng rồi `addAll` nếu cần đưa dữ liệu từ một collection khác vào.

Các tính chất cơ bản của tập rỗng:

| Biểu thức | Kết quả |
| --- | --- |
| `A ∪ ∅` | `A` |
| `A ∩ ∅` | `∅` |
| `A \ ∅` | `A` |
| `∅ \ A` | `∅` |
| `A \ A` | `∅` |

### 6.2. Không nhầm phép hiệu với phép bù

Phép hiệu `A \ B` sử dụng **B làm tập loại trừ**. Phép bù của A sử dụng **toàn bộ hằng của enum** làm không gian tham chiếu:

```java
EnumSet<Permission> complement = EnumSet.complementOf(teamA);
System.out.println(complement); // [DELETE, ADMIN]
```

`complementOf(teamA)` bao gồm mọi hằng trong `Permission` chưa có trong `teamA`, nên khác `teamA \ teamB` (kết quả chỉ là `[WRITE]`). Nếu chỉ muốn phép bù trong **một tập giới hạn** `scope`, hãy tính `scope \ A`:

```java
EnumSet<Permission> scope = EnumSet.of(
    Permission.READ, Permission.WRITE, Permission.DELETE
);
EnumSet<Permission> outsideAWithinScope = EnumSet.copyOf(scope);
outsideAWithinScope.removeAll(teamA);

System.out.println(outsideAWithinScope); // [DELETE]
```

Khi biểu diễn quyền truy cập, cần cân nhắc kỹ `EnumSet.allOf(...)` và `EnumSet.complementOf(...)`: nếu sau này bổ sung hằng quyền mới, tập được tính từ **toàn bộ enum** cũng có thể chứa quyền mới đó. Không nên tự động coi mọi quyền mới là quyền được cấp.

### 6.3. `EnumSet` chỉ chứa hằng cùng một kiểu enum, không chứa `null`

```java
EnumSet<Permission> selected = EnumSet.noneOf(Permission.class);
selected.add(Permission.READ); // Hợp lệ
// selected.add(null);         // NullPointerException
```

Tập chuyên dụng này không cho phép thêm phần tử `null`. Nếu biểu diễn trạng thái chưa lựa chọn, hãy dùng một tập rỗng hoặc mô hình dữ liệu riêng, tùy ý nghĩa nghiệp vụ.

### 6.4. Phân biệt thao tác thay đổi tập và kiểm tra tập

Khi chỉ muốn **kiểm tra** quan hệ tập hợp, không cần tạo một bản sao rồi thực hiện phép toán:

```java
boolean hasAll = teamA.containsAll(EnumSet.of(Permission.READ));
boolean hasWrite = teamA.contains(Permission.WRITE);

System.out.println(hasAll);   // true
System.out.println(hasWrite); // true
```

`containsAll` kiểm tra quan hệ tập con; `contains` kiểm tra một phần tử có thuộc tập hay không. Nếu cần xác định hai tập hoàn toàn không có phần tử chung, có thể dùng `java.util.Collections.disjoint(teamA, teamB)` mà không sửa hai tập.

### 6.5. Chia sẻ tập có thể sửa được giữa nhiều nơi

`EnumSet` có thể thay đổi phần tử và **không tự đồng bộ** giữa các luồng. Khi dùng nó làm cấu hình dùng chung hoặc trả về từ API, hãy cân nhắc trả về một bản sao hoặc một giao diện chỉ đọc:

```java
import java.util.Collections;
import java.util.Set;

Set<Permission> exposed = Collections.unmodifiableSet(
    EnumSet.copyOf(teamA)
);

// exposed.add(Permission.ADMIN); // UnsupportedOperationException
```

Trong ví dụ này, bản sao giúp `exposed` không bị thay đổi khi `teamA` được sửa sau đó. Nếu có nhiều luồng cùng sửa một `EnumSet`, cần cơ chế phối hợp phù hợp hoặc tránh dùng chung đối tượng có thể thay đổi.

## 7. Ứng dụng: tính năng thực tế được phép sử dụng

Một hệ thống có thể có **tập tính năng mà thiết bị hỗ trợ** và **tập tính năng mà gói dịch vụ cho phép**. Tập tính năng thực sự khả dụng là giao của hai tập:

```java
import java.util.EnumSet;

public class FeatureDemo {
    enum Feature {
        SEARCH, DOWNLOAD, OFFLINE, SHARE
    }

    public static void main(String[] args) {
        EnumSet<Feature> deviceSupported = EnumSet.of(
            Feature.SEARCH, Feature.DOWNLOAD, Feature.OFFLINE
        );
        EnumSet<Feature> planAllowed = EnumSet.of(
            Feature.SEARCH, Feature.DOWNLOAD, Feature.SHARE
        );

        EnumSet<Feature> available = EnumSet.copyOf(deviceSupported);
        available.retainAll(planAllowed);

        EnumSet<Feature> unsupportedByPlan = EnumSet.copyOf(deviceSupported);
        unsupportedByPlan.removeAll(planAllowed);

        System.out.println("Khả dụng: " + available);
        System.out.println("Thiết bị có nhưng gói không cho phép: "
            + unsupportedByPlan);
    }
}
```

Kết quả:

```text
Khả dụng: [SEARCH, DOWNLOAD]
Thiết bị có nhưng gói không cho phép: [OFFLINE]
```

Phép **giao** phù hợp để tính các tính năng thỏa đồng thời hai điều kiện. Phép **hiệu** chỉ ra tính năng mà thiết bị hỗ trợ nhưng gói dịch vụ chưa cho phép. Phép **hợp** sẽ thu thập mọi tính năng xuất hiện ở một trong hai tập, nhưng không thay thế được giao nếu quy tắc nghiệp vụ yêu cầu phải đáp ứng **cả hai** điều kiện.

## 8. Bài tự luyện và đáp án

Cho enum và hai tập sau:

```java
enum Color {
    RED, GREEN, BLUE, YELLOW
}

EnumSet<Color> x = EnumSet.of(Color.RED, Color.BLUE);
EnumSet<Color> y = EnumSet.of(Color.GREEN, Color.BLUE);
```

Hãy dự đoán kết quả của các phép tính:

1. `x ∪ y`.
2. `x ∩ y`.
3. `x \ y`.
4. `y \ x`.
5. `EnumSet.complementOf(x)`.

**Đáp án:**

| Biểu thức | Kết quả theo thứ tự khai báo enum |
| --- | --- |
| `x ∪ y` | `[RED, GREEN, BLUE]` |
| `x ∩ y` | `[BLUE]` |
| `x \ y` | `[RED]` |
| `y \ x` | `[GREEN]` |
| `complementOf(x)` | `[GREEN, YELLOW]` |

Thử tự viết các lệnh `EnumSet.copyOf(...)`, `addAll(...)`, `retainAll(...)`, `removeAll(...)` để xác minh từng kết quả. Sau mỗi phép tính, hãy in lại `x` và `y` nhằm kiểm tra liệu mình có vô tình thay đổi đầu vào hay không.

## 9. Ghi nhớ khi sử dụng `EnumSet` trong Java hiện đại

- **Hợp:** sao chép A rồi `addAll(B)` — lấy mọi phần tử thuộc A hoặc B.
- **Giao:** sao chép A rồi `retainAll(B)` — chỉ giữ những phần tử chung.
- **Hiệu:** sao chép A rồi `removeAll(B)` — giữ phần tử thuộc A nhưng không thuộc B; thứ tự hai tập có ý nghĩa.
- Ba phương thức **sửa trực tiếp đối tượng nhận lời gọi** và trả về `boolean`, không trả về một `EnumSet` mới.
- Dùng `EnumSet.copyOf(existingEnumSet)` để bảo toàn đầu vào, `EnumSet.noneOf(MyEnum.class)` để tạo tập rỗng và `EnumSet.complementOf(set)` khi thực sự muốn xét toàn bộ các hằng enum.
- Chọn phép toán theo **quy tắc nghiệp vụ**: đặc biệt, giao thường phù hợp khi nhiều điều kiện phải đồng thời thỏa mãn, còn hợp chỉ thể hiện có mặt trong ít nhất một tập.

Nhờ tập phần tử được giới hạn bởi một enum và các thao tác tập hợp chuẩn, `EnumSet` giúp diễn đạt các quy tắc kết hợp tùy chọn một cách ngắn gọn, rõ nghĩa và hiệu quả. Đây vẫn là công cụ thiết thực trong các ứng dụng Java hiện nay, từ xử lý trạng thái đến cấu hình tính năng và chính sách nghiệp vụ.
