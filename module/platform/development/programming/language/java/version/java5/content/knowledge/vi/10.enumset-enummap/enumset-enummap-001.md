# Mục đích và đặc điểm biểu diễn của EnumSet

## 1. Vì sao Java có `EnumSet`?

Trong Java, một **enum** mô tả tập các hằng xác định trước, chẳng hạn quyền thao tác, trạng thái công việc hoặc các tùy chọn bật/tắt. Khi cần lưu **một tập con** của các hằng đó, ta cần một cấu trúc có thể trả lời nhanh câu hỏi “hằng này có nằm trong tập hay không?”, đồng thời hỗ trợ thêm, xóa, hợp và giao các tập.

`EnumSet<E extends Enum<E>>`, được giới thiệu cùng enum ở **Java 5**, là một triển khai `Set` chuyên biệt cho đúng nhu cầu này. Nó vẫn được sử dụng trong Java hiện đại vì thiết kế gọn, biểu đạt rõ kiểu dữ liệu và thao tác hiệu quả trên tập hữu hạn các hằng enum.

Giả sử hệ thống phân quyền có năm quyền:

```java
enum Permission {
    READ,
    WRITE,
    DELETE,
    EXPORT,
    AUDIT
}
```

Thay vì lưu `"READ"`, `"EXPORT"` dưới dạng chuỗi hoặc tự quản lý những cờ số, ta biểu diễn tập quyền:

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.READ,
        Permission.EXPORT
);

System.out.println(granted.contains(Permission.READ));   // true
System.out.println(granted.contains(Permission.DELETE)); // false
```

Ở đây, `EnumSet<Permission>` mang ý nghĩa “một tập các quyền thuộc enum `Permission`”. Trình biên dịch có thể từ chối giá trị sai kiểu; tập cũng không chứa các phần tử trùng lặp như mọi `Set` khác.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao `EnumSet` phù hợp để biểu diễn một tập con của các hằng enum.
- Hình dung cách các vị trí bit đại diện cho từng hằng, kể cả trường hợp enum có hơn 64 hằng.
- Khởi tạo và thao tác với `EnumSet` bằng các API chuẩn đang được dùng.
- Hiểu thứ tự duyệt, giới hạn về `null`, tính thay đổi được và an toàn luồng.
- Chọn `EnumSet` đúng chỗ và tránh phụ thuộc vào chi tiết triển khai hoặc `ordinal()` trong dữ liệu lưu trữ.

## 2. `EnumSet` biểu diễn tập hằng như thế nào?

Điểm đặc biệt của `EnumSet` là **một phần tử có mặt hay vắng mặt** có thể được biểu diễn bằng **một bit**. Mỗi hằng của enum có một vị trí theo thứ tự khai báo, tương ứng với `ordinal()` bắt đầu từ `0`.

Với enum `Permission` ở trên:

| Hằng | `ordinal()` | Vị trí bit tương ứng |
| --- | ---: | --- |
| `READ` | 0 | Bit 0 |
| `WRITE` | 1 | Bit 1 |
| `DELETE` | 2 | Bit 2 |
| `EXPORT` | 3 | Bit 3 |
| `AUDIT` | 4 | Bit 4 |

Nếu tập gồm `READ` và `EXPORT`, ta có thể **hình dung** mẫu bit như sau:

```text
                  AUDIT EXPORT DELETE WRITE READ
Vị trí bit:          4      3      2     1     0
Có trong tập?        0      1      0     0     1

Mẫu bit minh họa:            0b01001
Tập enum:              {READ, EXPORT}
```

Cách diễn giải:

- Bit 0 bằng `1`: hằng `READ` có mặt.
- Bit 3 bằng `1`: hằng `EXPORT` có mặt.
- Các bit 1, 2, 4 bằng `0`: `WRITE`, `DELETE`, `AUDIT` không có trong tập.
- Thêm `AUDIT` tương đương với việc đánh dấu bit 4 thành `1`, tạo mẫu `0b11001` trong mô hình này.

`EnumSet` không yêu cầu người dùng tự tính số nguyên từ các bit. Các thao tác `add`, `remove`, `contains` đã che giấu hoàn toàn cơ chế bên dưới.

**Điểm cần phân biệt:** Mẫu `0b01001` chỉ dùng để giải thích nguyên lý. Đây **không phải định dạng giao tiếp hay lưu trữ được API `EnumSet` cam kết**. Không tự xây dựng mã phân quyền lâu dài bằng `1 << permission.ordinal()`; việc đổi thứ tự hằng có thể làm thay đổi ý nghĩa của các bit đó.

### 2.1. Enum có tối đa 64 hằng

Trong các triển khai OpenJDK thường gặp, `EnumSet` sử dụng một trường kiểu `long` chứa 64 bit để biểu diễn tập hằng khi enum có **không quá 64 hằng**. Kiểu triển khai nội bộ thường được gọi là `RegularEnumSet`.

Với năm hằng `Permission`, chỉ cần năm bit có ý nghĩa; các bit còn lại không tương ứng với hằng nào.

Từ mô hình này có thể hiểu:

- `contains(x)`: kiểm tra bit ở vị trí tương ứng với `x`.
- `add(x)`: bật bit tương ứng.
- `remove(x)`: tắt bit tương ứng.
- `addAll`, `retainAll`, `removeAll` giữa các tập có cùng kiểu enum: có thể tận dụng những phép toán bit để thực hiện hiệu quả.

Không nên đồng nhất việc `EnumSet` dùng bit với việc biến `EnumSet` chính là một số `long`: đối tượng còn có thông tin kiểu enum và các đặc điểm của một collection Java.

### 2.2. Enum có hơn 64 hằng

Một enum có thể có **hơn 64 hằng**. `EnumSet` vẫn hoạt động với cùng API (ví dụ dưới đây giả định `BigEnum` đã được khai báo với hơn 64 hằng):

```java
EnumSet<BigEnum> selected = EnumSet.noneOf(BigEnum.class);
// selected.add(BigEnum.SOME_CONSTANT);
```

Trong OpenJDK, trường hợp này thường được xử lý bằng **mảng `long[]`** có đủ nhóm 64 bit để bao phủ các hằng; lớp triển khai nội bộ thường được gọi là `JumboEnumSet`.

Ví dụ về nhu cầu số nhóm bit:

| Số hằng của enum | Số nhóm 64 bit cần thiết trong mô hình |
| ---: | ---: |
| 5 | 1 |
| 64 | 1 |
| 65 | 2 |
| 130 | 3 |

Đây là **chi tiết triển khai thường gặp**, hữu ích để hiểu vì sao `EnumSet` tiết kiệm bộ nhớ. Hợp đồng sử dụng `EnumSet` là giao diện `Set` chuyên cho enum; không nên viết ứng dụng phụ thuộc vào tên lớp nội bộ, dạng trường `long`/`long[]` hoặc cách cài đặt của một JDK cụ thể.

## 3. Các đặc điểm thuộc hợp đồng API

Các đặc điểm sau mới là những điều nên dựa vào khi thiết kế mã nguồn:

| Đặc điểm | Ý nghĩa khi sử dụng |
| --- | --- |
| **Chỉ dành cho enum** | Kiểu phần tử là một enum cụ thể; không tạo `EnumSet<String>` hoặc trộn hằng của hai enum. |
| **Không trùng lặp** | Thêm lại một hằng đã có không tạo phần tử mới. |
| **Thứ tự tự nhiên của enum** | Khi duyệt, các hằng xuất hiện theo **thứ tự khai báo** trong enum, không theo thứ tự thêm vào tập. |
| **Không cho phần tử `null`** | `add(null)` ném `NullPointerException`; `contains(null)` trả về `false`. |
| **Có thể thay đổi** | Các thao tác `add`, `remove`, `clear` làm thay đổi tập, trừ khi bạn dùng thêm một lớp bọc chỉ đọc. |
| **Không tự đồng bộ** | Các luồng cùng thay đổi một `EnumSet` phải có chiến lược đồng bộ hoặc tránh chia sẻ tập có thể sửa. |
| **Chuyên biệt và gọn** | Mục đích thiết kế là thao tác tập hợp enum hiệu quả, thường tiết kiệm chi phí so với cấu trúc tập tổng quát. |

Một lưu ý nhỏ: `contains(null)` an toàn vì trả về `false`, nhưng điều đó **không** có nghĩa `EnumSet` lưu được `null`. Nếu nghiệp vụ cần thể hiện “chưa xác định”, hãy mô hình hóa trạng thái thiếu thông tin bên ngoài tập hoặc dùng một hằng enum có tên rõ ràng khi thật sự phù hợp.

```java
EnumSet<Permission> allowed = EnumSet.noneOf(Permission.class);

System.out.println(allowed.contains(null)); // false
// allowed.add(null); // Ném NullPointerException
```

## 4. Khởi tạo `EnumSet` theo từng nhu cầu

`EnumSet` là lớp trừu tượng; ta không dùng `new EnumSet<>()`. Thay vào đó, dùng các **phương thức factory tĩnh**:

| Phương thức | Mục đích | Ví dụ |
| --- | --- | --- |
| `EnumSet.noneOf(Permission.class)` | Tạo tập rỗng nhưng biết rõ kiểu enum | Không có quyền |
| `EnumSet.of(Permission.READ)` | Tạo tập gồm một hoặc một số hằng cụ thể | Quyền đọc |
| `EnumSet.allOf(Permission.class)` | Tạo tập chứa toàn bộ hằng của enum | Toàn bộ quyền |
| `EnumSet.range(WRITE, EXPORT)` | Tạo tập chứa các hằng trong khoảng **bao gồm hai đầu**, theo thứ tự khai báo | `WRITE`, `DELETE`, `EXPORT` |
| `EnumSet.complementOf(set)` | Lấy mọi hằng của cùng enum **không có trong** tập truyền vào | Các quyền còn lại |
| `EnumSet.copyOf(set)` | Tạo bản sao độc lập của tập được truyền vào | Sao chép tập quyền |

Ví dụ:

```java
import java.util.EnumSet;

class EnumSetFactories {
    enum Permission {
        READ, WRITE, DELETE, EXPORT, AUDIT
    }

    public static void main(String[] args) {
        EnumSet<Permission> empty =
                EnumSet.noneOf(Permission.class);
        EnumSet<Permission> some =
                EnumSet.of(Permission.READ, Permission.EXPORT);
        EnumSet<Permission> all =
                EnumSet.allOf(Permission.class);
        EnumSet<Permission> interval =
                EnumSet.range(Permission.WRITE, Permission.EXPORT);
        EnumSet<Permission> others =
                EnumSet.complementOf(some);
        EnumSet<Permission> copy =
                EnumSet.copyOf(some);

        System.out.println(empty);    // []
        System.out.println(some);     // [READ, EXPORT]
        System.out.println(all);      // [READ, WRITE, DELETE, EXPORT, AUDIT]
        System.out.println(interval); // [WRITE, DELETE, EXPORT]
        System.out.println(others);   // [WRITE, DELETE, AUDIT]

        copy.add(Permission.AUDIT);
        System.out.println(some); // [READ, EXPORT]: tập gốc không đổi
    }
}
```

`range` phụ thuộc vào **thứ tự khai báo enum**, không phải mức độ quyền hạn. Chỉ dùng cách này khi các hằng liên tiếp thực sự tạo thành một nhóm có nghĩa nghiệp vụ; nếu không, `of(...)` dễ hiểu hơn.

### Tập rỗng và bẫy `copyOf`

Phương thức `EnumSet.copyOf(Collection)` cần biết loại enum của phần tử. Nếu nguồn là một collection **rỗng không phải `EnumSet`**, Java không suy ra được kiểu enum từ nội dung và sẽ ném `IllegalArgumentException`, mặc dù biến generic ở thời điểm biên dịch có kiểu phù hợp.

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

class EmptyCopyExample {
    enum Flag { A, B }

    static EnumSet<Flag> copyFlags(Set<Flag> source) {
        EnumSet<Flag> result = EnumSet.noneOf(Flag.class);
        result.addAll(source);
        return result;
    }

    public static void main(String[] args) {
        Set<Flag> source = Collections.emptySet();

        // EnumSet.copyOf(source); // IllegalArgumentException
        System.out.println(copyFlags(source)); // []
    }
}
```

Nếu đầu vào là một `EnumSet` rỗng, `copyOf` vẫn có thể sao chép vì bản thân `EnumSet` đã lưu kiểu enum cần thiết.

Quy tắc thực hành: khi muốn hỗ trợ đầu vào rỗng của kiểu `Collection` bất kỳ, hãy bắt đầu với `noneOf(EnumType.class)` rồi `addAll`; nhờ đó kiểu enum được cung cấp rõ ràng ngay từ đầu.

## 5. Những phép toán tập hợp tiêu biểu

`EnumSet` thực hiện các thao tác quen thuộc của `Set`. Với tập quyền `Permission`:

```java
EnumSet<Permission> editors =
        EnumSet.of(Permission.READ, Permission.WRITE);
EnumSet<Permission> auditors =
        EnumSet.of(Permission.READ, Permission.AUDIT);

// Hợp tập (union): READ, WRITE, AUDIT
EnumSet<Permission> union = EnumSet.copyOf(editors);
union.addAll(auditors);

// Giao tập (intersection): READ
EnumSet<Permission> intersection = EnumSet.copyOf(editors);
intersection.retainAll(auditors);

// Hiệu tập (difference): WRITE
EnumSet<Permission> difference = EnumSet.copyOf(editors);
difference.removeAll(auditors);

// Phần bù so với toàn bộ hằng Permission
EnumSet<Permission> complement =
        EnumSet.complementOf(editors);

System.out.println(union);        // [READ, WRITE, AUDIT]
System.out.println(intersection); // [READ]
System.out.println(difference);   // [WRITE]
System.out.println(complement);   // [DELETE, EXPORT, AUDIT]
```

Ở đây `Permission` là kiểu enum đã được khai báo ở phần trước. Có thể đọc mỗi thao tác theo góc nhìn bit:

| Toán tập hợp | Ý nghĩa trong mô hình bit |
| --- | --- |
| Hợp `A ∪ B` | Bật một bit nếu bit đó có trong `A` **hoặc** `B`. |
| Giao `A ∩ B` | Giữ bit nếu bit đó có trong **cả hai** tập. |
| Hiệu (A trừ B) | Giữ bit của `A` khi bit tương ứng không có trong `B`. |
| Phần bù của `A` | Lấy các hằng của **cùng kiểu enum** không nằm trong `A`; loại trừ những vị trí không tương ứng với hằng nào. |

Vì mô hình hóa theo bit, các phép toán này có thể thực hiện rất gọn và nhanh trong triển khai chuyên biệt của `EnumSet`. Khi chỉ muốn kiểm tra một phần tử, dùng `contains`; khi muốn kiểm tra một tập con, dùng `containsAll`.

**Chú ý về tính thay đổi:** `addAll`, `retainAll` và `removeAll` sửa chính tập nhận lời gọi. Trong ví dụ, `copyOf` được dùng trước mỗi phép toán để giữ nguyên dữ liệu gốc.

## 6. Vì sao `EnumSet` thường phù hợp hơn `HashSet`?

Cả hai đều thực hiện giao diện `Set`, nhưng cách biểu diễn có mục tiêu khác nhau:

| Tiêu chí | `EnumSet<Permission>` | `HashSet<Permission>` |
| --- | --- | --- |
| Miền phần tử | Hằng của một kiểu enum | Nhiều kiểu đối tượng khác nhau tùy generic |
| Cấu trúc điển hình | Các bit gắn với vị trí hằng | Bảng băm |
| Thứ tự duyệt | Thứ tự khai báo enum | Không cam kết thứ tự |
| `null` | Không chứa được | Cho phép một phần tử `null` |
| Trùng lặp | Không | Không |
| Tập con của enum nhỏ, hữu hạn | Rất phù hợp | Có thể dùng, thường không cần thiết |

**Về hiệu năng:** Do không phải quản lý một cấu trúc băm cho mỗi phần tử, `EnumSet` thường có ưu thế về độ gọn và thao tác trên miền enum nhỏ. Phép kiểm tra/thêm/xóa một hằng thường có chi phí gần như hằng số trong triển khai điển hình. Tuy nhiên, đừng khẳng định thời gian cụ thể hoặc mức tăng tốc cố định khi chưa đo với workload thực tế; hiệu năng phụ thuộc JVM và cách sử dụng.

Không cần chuyển mọi `Set` sang `EnumSet`. Nếu tập chứa giá trị sinh động trong lúc chạy như chuỗi mã người dùng, `EnumSet` không áp dụng được. Nếu bài toán cần ánh xạ **từ hằng enum sang một giá trị khác**, đó là vai trò của `EnumMap`, không phải `EnumSet`.

## 7. Thứ tự duyệt và hệ quả của việc thay đổi enum

`EnumSet` có thứ tự duyệt cố định theo **thứ tự khai báo hằng**, dù bạn thêm vào theo trình tự nào:

```java
EnumSet<Permission> set = EnumSet.noneOf(Permission.class);

set.add(Permission.AUDIT);
set.add(Permission.READ);
set.add(Permission.EXPORT);

for (Permission permission : set) {
    System.out.println(permission);
}
```

Kết quả:

```text
READ
EXPORT
AUDIT
```

Điều này hữu ích để log hoặc hiển thị theo cùng một trật tự trong mã nguồn, nhưng cũng đặt ra một rủi ro: **thay đổi thứ tự các hằng sẽ thay đổi thứ tự duyệt**. Không dùng vị trí trong `EnumSet` hay `ordinal()` làm thứ tự nghiệp vụ ổn định nếu yêu cầu có thể thay đổi.

Nếu cần thứ tự hiển thị độc lập với khai báo enum, hãy quy định thứ tự tường minh ở tầng trình bày. Nếu phải ghi quyền vào cơ sở dữ liệu hoặc giao tiếp với dịch vụ khác, dùng mã ổn định như `permission.name()` theo hợp đồng được kiểm soát, hoặc trường `code` tự định nghĩa khi cần khả năng đổi tên hằng mà không đổi mã giao tiếp.

**Không nên lưu trực tiếp mẫu bit nội bộ của EnumSet** và kỳ vọng có thể diễn giải nó giống nhau qua mọi phiên bản của mô hình enum. Vị trí bit phục vụ biểu diễn nội bộ hiện tại, không phải khóa định danh nghiệp vụ.

## 8. Thiết kế API an toàn với tập quyền

`EnumSet` là một cấu trúc **mutable** (có thể thay đổi). Nếu một đối tượng nhận `EnumSet` từ bên ngoài rồi lưu trực tiếp tham chiếu đó, mã gọi có thể sửa tập quyền sau khi đối tượng đã được tạo. Điều này không phù hợp khi tập quyền phải được kiểm soát bởi chính đối tượng.

Cách đơn giản là **sao chép đầu vào** và **trả về bản sao chỉ đọc** khi công khai tập.

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class Role {
    public enum Permission {
        READ, WRITE, DELETE, EXPORT, AUDIT
    }

    private final EnumSet<Permission> permissions;

    public Role(Set<Permission> requestedPermissions) {
        Objects.requireNonNull(requestedPermissions, "requestedPermissions");

        this.permissions = EnumSet.noneOf(Permission.class);
        this.permissions.addAll(requestedPermissions);
    }

    public boolean can(Permission permission) {
        return permissions.contains(permission);
    }

    public Set<Permission> getPermissions() {
        return Collections.unmodifiableSet(EnumSet.copyOf(permissions));
    }

    public static void main(String[] args) {
        EnumSet<Permission> requested =
                EnumSet.of(Permission.READ, Permission.EXPORT);
        Role role = new Role(requested);

        requested.add(Permission.DELETE);
        System.out.println(role.can(Permission.DELETE)); // false

        Set<Permission> view = role.getPermissions();
        System.out.println(view); // [READ, EXPORT]
        // view.add(Permission.DELETE); // UnsupportedOperationException
    }
}
```

Vì `Role` sao chép tập đầu vào, hành động sửa `requested` về sau không tác động tới `role`. Vì getter trả về một bản sao được bọc chỉ đọc, mã gọi không sửa được quyền thông qua tập trả về.

`private final` **chỉ khóa tham chiếu** của trường `permissions`; bản thân đối tượng `EnumSet` vẫn là mutable. Trong thiết kế này, lớp không cung cấp phương thức thay đổi quyền sau khi khởi tạo, vì vậy sử dụng đối tượng như một cấu hình không đổi.

Cần phân biệt hai hướng triển khai:

- Khi cần **cấu hình tập quyền thay đổi được**, giữ `EnumSet` riêng bên trong lớp và cung cấp phương thức thay đổi có kiểm soát.
- Khi cần **ảnh chụp tập quyền không đổi**, sao chép rồi công khai qua `Set` chỉ đọc; nếu dùng `Set.copyOf` (Java 10+), lưu ý `Set` đó không cam kết thứ tự duyệt giống `EnumSet`.

## 9. `EnumSet` và truy cập đồng thời

`EnumSet` không tự bảo đảm an toàn khi nhiều luồng cùng thay đổi một đối tượng. Không nên giả định cơ chế lưu bằng bit khiến các phép cập nhật tập trở thành nguyên tử hoặc tự động đồng bộ.

Ví dụ, cùng một `EnumSet` được chia sẻ giữa nhiều luồng, phép `add` của luồng này có thể xen kẽ với `remove` của luồng khác. Để giữ đúng trạng thái, cần chọn chiến lược phù hợp:

1. Không chia sẻ tập mutable giữa các luồng nếu mỗi luồng có thể xử lý bản sao độc lập.
2. Nếu chỉ đọc một cấu hình cố định, tạo tập ở giai đoạn khởi tạo và công bố an toàn một bản sao chỉ đọc.
3. Nếu nhiều luồng cùng thay đổi một tập, sử dụng đồng bộ bên ngoài hoặc một cấu trúc đồng thời khác phù hợp với thiết kế.

Ví dụ sử dụng lớp bọc đồng bộ của thư viện chuẩn:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<Permission> shared = Collections.synchronizedSet(
        EnumSet.noneOf(Permission.class)
);

shared.add(Permission.READ); // Thao tác riêng lẻ được wrapper đồng bộ

synchronized (shared) {     // Cần khóa khi duyệt toàn bộ tập
    for (Permission permission : shared) {
        System.out.println(permission);
    }
}
```

Đối với chuỗi hành động như “kiểm tra rồi thêm”, cần đồng bộ trên toàn chuỗi để tránh điều kiện tranh chấp, kể cả khi các thao tác riêng lẻ được bọc bởi `synchronizedSet`.

Iterator của `EnumSet` được mô tả là **weakly consistent**: nó không ném `ConcurrentModificationException` và có thể có hoặc không phản ánh việc thay đổi tập trong lúc duyệt. Tính chất đó **không phải lời bảo đảm an toàn luồng**; nếu kết quả phải nhất quán, hãy sử dụng đồng bộ hoặc duyệt trên một bản sao ổn định.

## 10. Phân biệt nhanh `EnumSet` với `EnumMap`

Hai cấu trúc được giới thiệu từ Java 5, nhưng giải quyết hai câu hỏi khác nhau:

| Nhu cầu | Kiểu phù hợp | Ví dụ |
| --- | --- | --- |
| “Người dùng **có** quyền nào?” | `EnumSet<Permission>` | `READ`, `EXPORT` |
| “Mỗi quyền có **giá trị/thuộc tính** nào?” | `EnumMap<Permission, Integer>` | `READ -> 30`, `EXPORT -> 5` |

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<Permission> granted =
        EnumSet.of(Permission.READ, Permission.EXPORT);

EnumMap<Permission, Integer> accessCounts =
        new EnumMap<>(Permission.class);

accessCounts.put(Permission.READ, 30);
accessCounts.put(Permission.EXPORT, 5);
```

`EnumSet` chỉ ghi nhận **tư cách thành viên** của từng hằng trong tập. `EnumMap` ghi nhận **giá trị gắn với từng khóa enum**. Khi hệ thống chỉ cần một cờ có/không, chọn `EnumSet` giúp mô hình đơn giản hơn.

## 11. Các lỗi thường gặp và cách xử lý

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Dùng `EnumSet` để lưu `String` | Không đúng ràng buộc generic, không biên dịch | Định nghĩa enum cho tập giá trị đóng hoặc chọn loại `Set` khác |
| Gọi `new EnumSet<>()` | Không thể tạo trực tiếp lớp trừu tượng | Dùng `noneOf`, `of`, `allOf`, `copyOf` |
| `add(null)` | `NullPointerException` | Phân biệt dữ liệu thiếu và quyền cụ thể trước khi thêm |
| `EnumSet.copyOf(emptyHashSet)` | `IllegalArgumentException` vì không suy ra kiểu enum | Dùng `noneOf(EnumType.class)` rồi `addAll` |
| Dùng `range` khi các hằng không mang ý nghĩa liên tiếp | Tập có thể chứa quyền không mong muốn | Dùng `of` để liệt kê rõ các hằng |
| Chia sẻ `EnumSet` mutable không kiểm soát | Mã bên ngoài thay đổi quyền ngoài dự kiến | Sao chép đầu vào và trả bản sao chỉ đọc |
| Dựa vào `ordinal()` để lưu bitmask trong DB | Đổi thứ tự enum có thể làm dữ liệu cũ được giải mã sai | Lưu định danh ổn định hoặc định nghĩa một giao thức mã hóa độc lập |
| Dùng chung `EnumSet` mutable trong nhiều luồng | Có thể xảy ra tranh chấp dữ liệu | Dùng bản sao, đồng bộ hoặc thiết kế bất biến |

Đặc biệt với phân quyền, tránh nhầm lẫn giữa `EnumSet.complementOf(granted)` với “quyền mặc định của người dùng”: phần bù trả về **toàn bộ hằng không có trong tập**, không tự hiểu các quy tắc nghiệp vụ. Nếu enum được thêm một quyền mới, tập phần bù có thể thay đổi sau khi ứng dụng được cập nhật.

## 12. Bài tập vận dụng

**Bài tập 1 — Đọc mô hình bit.** Cho enum:

```java
enum Feature {
    SEARCH, EXPORT, PRINT, SHARE, ARCHIVE
}
```

Tập `EnumSet.of(Feature.SEARCH, Feature.SHARE)` sẽ tương ứng với những bit nào trong sơ đồ từ bit 4 đến bit 0? Đáp án gợi ý: `0b01001`; đây chỉ là mô hình bit, không phải cách lưu dữ liệu công khai.

**Bài tập 2 — Tập trạng thái.** Tạo `EnumSet<Feature>` chứa `SEARCH` và `PRINT`. Thêm `SHARE`, bỏ `PRINT`, rồi in tập. Sau đó lấy phần bù bằng `complementOf`. Giải thích vì sao các phần tử được in theo thứ tự enum dù đã được thêm theo thứ tự khác.

**Bài tập 3 — Thiết kế API.** Viết hàm:

```java
static EnumSet<Feature> copyFeatures(Set<Feature> input) {
    EnumSet<Feature> result = EnumSet.noneOf(Feature.class);
    result.addAll(input);
    return result;
}
```

Hãy giải thích vì sao hàm xử lý được tập đầu vào rỗng, và vì sao chỉnh sửa tập trả về không làm thay đổi tập đầu vào.

**Bài tập 4 — Tìm rủi ro.** Một hệ thống lưu giá trị `1 << feature.ordinal()` vào cơ sở dữ liệu. Sau khi nhà phát triển chèn một hằng mới ở đầu enum, những giá trị lưu trước đó sẽ được hiểu ra sao? Hãy đề xuất một định dạng có mã định danh ổn định.

## 13. Ghi nhớ

- **`EnumSet` là `Set` chuyên cho các hằng của một enum**, phù hợp để biểu diễn quyền, cờ tính năng và tập con trạng thái hữu hạn.
- **Mô hình biểu diễn theo bit** giải thích tính gọn và tốc độ thao tác: mỗi vị trí gắn với một hằng; OpenJDK thường dùng `long` cho tối đa 64 hằng và `long[]` cho nhiều hơn. Đây là chi tiết triển khai, không phải hợp đồng dữ liệu.
- `noneOf`, `of`, `allOf`, `range`, `complementOf` và `copyOf` đáp ứng các cách tạo tập phổ biến. Cần cẩn thận với `copyOf` khi đầu vào là collection rỗng không phải `EnumSet`.
- `EnumSet` không chứa `null`, không chứa phần tử trùng, duyệt theo thứ tự khai báo hằng và có thể thay đổi sau khi tạo.
- **Sao chép tập** khi cần kiểm soát quyền sở hữu dữ liệu; đồng bộ hoặc dùng ảnh chụp bất biến khi có truy cập từ nhiều luồng.
- Không dùng `ordinal()` hoặc bitmask nội bộ của `EnumSet` như mã nghiệp vụ lâu dài. Chọn `EnumMap` khi yêu cầu là ánh xạ hằng enum sang một giá trị, không chỉ có/không trong tập.

