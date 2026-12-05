# Tạo EnumSet bằng noneOf, allOf, of và range

`EnumSet` là một cách biểu diễn **tập hợp các giá trị của cùng một kiểu `enum`** bằng API chuẩn Java. Nó có mặt từ Java 5 và vẫn rất hữu ích trong Java hiện đại, đặc biệt khi ứng dụng làm việc với tập quyền hạn, các tính năng được bật, trạng thái được chọn hoặc nhóm bước trong quy trình.

Bài học nằm trong chương **EnumSet và EnumMap**, thuộc module `JAVA_VERSION_JAVA5` về những nền tảng Java 5 còn áp dụng hiện nay. Trọng tâm là **bốn phương thức tạo `EnumSet`**: `noneOf`, `allOf`, `of` và `range`. Các ví dụ dùng cú pháp Java 5 để kiến thức có thể áp dụng cả trong mã Java hiện đại mà không dựa vào API đã lỗi thời.

## 1. EnumSet là gì và khi nào nên dùng?

Giả sử hệ thống khai báo những thao tác mà người dùng có thể thực hiện:

~~~java
enum Permission {
    READ,
    WRITE,
    EXPORT,
    DELETE
}
~~~

Một người dùng có thể được cấp `READ` và `EXPORT` nhưng không được `WRITE` hay `DELETE`. Đây là một **tập con** của tập giá trị `Permission`. Thay vì ghép chuỗi hoặc tự thiết kế cờ số nguyên, ta dùng:

~~~java
import java.util.EnumSet;

EnumSet<Permission> permissions =
    EnumSet.of(Permission.READ, Permission.EXPORT);

System.out.println(permissions.contains(Permission.READ));  // true
System.out.println(permissions.contains(Permission.DELETE)); // false
~~~

`EnumSet<E>` là một triển khai chuyên dụng của `Set<E>`, trong đó `E` phải là một kiểu enum. Điều đó mang lại những thuộc tính hữu ích:

- **An toàn kiểu:** `EnumSet<Permission>` chỉ chứa các hằng `Permission`, không chứa tùy ý `String`, `Integer` hoặc các kiểu enum khác.
- **Không có phần tử trùng:** thêm `READ` nhiều lần vẫn chỉ có một `READ`.
- **Không chấp nhận `null`:** thêm `null` vào tập sẽ ném `NullPointerException`.
- **Thứ tự duyệt nhất quán:** phần tử được duyệt theo **thứ tự khai báo hằng trong enum**, không phải thứ tự được thêm vào tập.
- **Hiệu quả:** triển khai `EnumSet` sử dụng dạng biểu diễn tập hợp gọn, thích hợp với những tập giá trị enum hữu hạn.
- **Có thể thay đổi:** `EnumSet.of(...)` và những factory khác tạo tập có thể thêm hoặc xóa phần tử; tên phương thức `of` không có nghĩa là tập bất biến.

`EnumSet` vẫn là một `Set`: có thể gọi `add`, `remove`, `contains`, `addAll`, `retainAll`, `removeAll` và các phương thức tập hợp quen thuộc.

> Phân biệt với `EnumMap`: `EnumSet<Permission>` trả lời “những quyền nào được chọn?”, còn `EnumMap<Permission, Boolean>` hoặc `EnumMap<Permission, Integer>` lưu **giá trị liên kết với từng quyền**. Nếu chỉ cần biết một hằng có thuộc tập hay không, `EnumSet` thường diễn đạt ý định trực tiếp hơn.

## 2. So sánh nhanh bốn phương thức tạo

| Phương thức | Chữ ký sử dụng phổ biến | Tập kết quả | Trường hợp phù hợp |
|---|---|---|---|
| `noneOf` | `EnumSet.noneOf(Permission.class)` | Rỗng, nhưng đã biết kiểu enum | Bắt đầu từ tập trống và thêm có điều kiện |
| `allOf` | `EnumSet.allOf(Permission.class)` | Tất cả hằng thuộc `Permission` | Xử lý toàn bộ lựa chọn của một enum |
| `of` | `EnumSet.of(Permission.READ, Permission.WRITE)` | Chính những hằng được liệt kê | Khai báo tập con rõ ràng, cố định |
| `range` | `EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED)` | Các hằng liên tiếp, **bao gồm hai đầu mút** | Chọn một đoạn theo thứ tự khai báo enum |

Điểm chung: các phương thức này là **static factory** của `java.util.EnumSet`, trả về một tập mới, có kiểu rõ ràng và có thể thay đổi sau khi tạo. Điểm khác nhau là cách xác định **những phần tử có mặt ban đầu**.

Dưới đây là từng phương thức và những lỗi thường xảy ra khi áp dụng.

## 3. `noneOf(Class<E>)`: tạo tập rỗng đã biết kiểu

Cú pháp:

~~~java
EnumSet<Permission> permissions = EnumSet.noneOf(Permission.class);
~~~

Kết quả ban đầu là tập rỗng, nhưng `EnumSet` biết các phần tử về sau phải thuộc `Permission`:

~~~java
EnumSet<Permission> permissions = EnumSet.noneOf(Permission.class);

System.out.println(permissions.isEmpty()); // true
System.out.println(permissions.size());    // 0

permissions.add(Permission.READ);
permissions.add(Permission.EXPORT);
permissions.add(Permission.READ); // Không nhân đôi phần tử

System.out.println(permissions);        // [READ, EXPORT]
System.out.println(permissions.size()); // 2
~~~

### Khi nào chọn noneOf?

Chọn `noneOf` khi tập kết quả được **xây dựng dần từ điều kiện**. Ví dụ một API nhận cấu hình bật/tắt từng quyền:

~~~java
static EnumSet<Permission> resolvePermissions(
        boolean canRead,
        boolean canWrite,
        boolean canExport) {

    EnumSet<Permission> result = EnumSet.noneOf(Permission.class);

    if (canRead) {
        result.add(Permission.READ);
    }
    if (canWrite) {
        result.add(Permission.WRITE);
    }
    if (canExport) {
        result.add(Permission.EXPORT);
    }

    return result;
}
~~~

Gọi:

~~~java
EnumSet<Permission> granted =
    resolvePermissions(true, false, true);

System.out.println(granted); // [READ, EXPORT]
~~~

Ở đây không dùng `allOf` vì hệ thống phải bắt đầu bằng **không có quyền nào**, rồi cấp những quyền đã được xác nhận. Cách diễn đạt này còn làm rõ chính sách **mặc định không cấp quyền**.

### Vì sao phải truyền `Permission.class`?

Một tập rỗng không có phần tử nào để suy ra kiểu enum ở thời điểm khởi tạo. `noneOf` nhận đối tượng `Class<Permission>` để biết tập sẽ chứa loại hằng nào. Cú pháp đúng:

~~~java
EnumSet<Permission> empty = EnumSet.noneOf(Permission.class);
~~~

Không truyền `Permission.READ` vào `noneOf` vì phương thức cần **kiểu enum** chứ không cần **một hằng enum**. Nếu chưa biết kiểu ở thời điểm biên dịch, có thể làm việc với `Class<E>` theo generics, nhưng vẫn phải xác định một kiểu enum hợp lệ khi gọi.

## 4. `allOf(Class<E>)`: tạo tập chứa tất cả hằng

Cú pháp:

~~~java
EnumSet<Permission> all = EnumSet.allOf(Permission.class);
~~~

Với `Permission` đã khai báo ở trên:

~~~java
System.out.println(all);
// [READ, WRITE, EXPORT, DELETE]

System.out.println(all.size()); // 4

all.remove(Permission.DELETE);
System.out.println(all);
// [READ, WRITE, EXPORT]
~~~

`allOf` tạo **một tập mới** chứa tất cả hằng ở thời điểm gọi. Việc xóa `DELETE` khỏi biến `all` chỉ thay đổi tập đó, không xóa hằng khỏi định nghĩa enum hay ảnh hưởng đến tập khác.

### Khi nào chọn allOf?

`allOf` hữu ích khi yêu cầu thật sự là “tất cả các lựa chọn hợp lệ”:

- Xây dựng một tập để thử nghiệm toàn bộ hằng của enum.
- Bắt đầu từ toàn bộ tập rồi loại trừ những lựa chọn không áp dụng.
- Tạo danh sách các khả năng do kiểu enum quy định, thay vì sao chép các hằng thành danh sách thủ công.

Ví dụ lọc bớt một quyền trong một trường hợp **chỉ mang tính lựa chọn giao diện**:

~~~java
EnumSet<Permission> visibleOptions =
    EnumSet.allOf(Permission.class);

visibleOptions.remove(Permission.DELETE);

System.out.println(visibleOptions);
// [READ, WRITE, EXPORT]
~~~

**Cẩn trọng khi dùng cho phân quyền:** nếu sau này thêm hằng `MANAGE_USERS` vào `Permission`, một biểu thức `EnumSet.allOf(Permission.class)` sẽ tự động bao gồm hằng mới. Điều này có thể vô tình mở rộng quyền nếu `allOf` được xem là “quyền mặc định”. Với cấp quyền mặc định, nên dùng `noneOf` hoặc `of` để ghi rõ những quyền được cho phép.

### Phân biệt với `values()`

~~~java
Permission[] array = Permission.values();
EnumSet<Permission> set = EnumSet.allOf(Permission.class);
~~~

`values()` trả về một **mảng** các hằng; `allOf` trả về **Set** có thao tác tập hợp, không chứa phần tử trùng và có `contains`. Cả hai đều bắt đầu từ toàn bộ các hằng, nhưng có kiểu dữ liệu và mục đích khác nhau.

## 5. `of(E...)`: tạo tập từ các hằng cụ thể

`EnumSet.of` là cách thường dễ đọc nhất khi biết chính xác những hằng cần có:

~~~java
EnumSet<Permission> reader =
    EnumSet.of(Permission.READ);

EnumSet<Permission> editor =
    EnumSet.of(Permission.READ, Permission.WRITE);

EnumSet<Permission> auditor =
    EnumSet.of(Permission.READ, Permission.EXPORT);

System.out.println(reader);  // [READ]
System.out.println(editor);  // [READ, WRITE]
System.out.println(auditor); // [READ, EXPORT]
~~~

Java có các overload `of(e1)`, `of(e1, e2)`, ... cho một số lượng phần tử nhỏ, cùng dạng `of(first, rest...)` để nhận nhiều phần tử hơn. Những overload này có từ Java 5 và vẫn sử dụng được trong mã mới.

### of không giữ thứ tự truyền vào

~~~java
EnumSet<Permission> selection =
    EnumSet.of(Permission.EXPORT, Permission.READ);

System.out.println(selection); // [READ, EXPORT]
~~~

Dù `EXPORT` đứng trước trong lời gọi, việc duyệt tập vẫn theo thứ tự khai báo `READ, WRITE, EXPORT, DELETE`. Không thể dùng vị trí truyền vào `of` để biểu thị thứ tự ưu tiên.

### of tự loại phần tử trùng

~~~java
EnumSet<Permission> repeated =
    EnumSet.of(Permission.READ, Permission.READ);

System.out.println(repeated.size()); // 1
~~~

`of` trả về tập có thể thay đổi:

~~~java
EnumSet<Permission> selection = EnumSet.of(Permission.READ);
selection.add(Permission.WRITE);
selection.remove(Permission.READ);

System.out.println(selection); // [WRITE]
~~~

Nếu muốn tạo tập rỗng, dùng `noneOf`; không có lệnh `EnumSet.of()` không đối số để tạo tập rỗng.

### Trường hợp sử dụng phù hợp

- Một vai trò nghiệp vụ có tập quyền cố định, được khai báo tường minh.
- Bộ tính năng tối thiểu cần bật mặc định.
- Một tập trạng thái cụ thể không nhất thiết liên tiếp trong enum.

Ví dụ:

~~~java
EnumSet<Permission> reportingRole =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Việc ghi rõ từng quyền giúp người đọc mã biết chính xác chính sách, ngay cả khi enum có thêm hằng mới trong tương lai.

## 6. `range(E from, E to)`: tạo đoạn liên tiếp theo thứ tự khai báo

`range` dùng **thứ tự hằng khai báo trong enum** để chọn mọi giá trị nằm giữa hai đầu mút, kể cả hai đầu mút.

Ví dụ một quy trình gồm các giai đoạn:

~~~java
enum Phase {
    RECEIVED,
    VALIDATING,
    TESTING,
    DEPLOYED,
    ARCHIVED
}
~~~

Tạo một tập các giai đoạn liên tiếp:

~~~java
EnumSet<Phase> activePhases =
    EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED);

System.out.println(activePhases);
// [VALIDATING, TESTING, DEPLOYED]
~~~

`TESTING` được tự động đưa vào dù không xuất hiện trong đối số, vì nó được khai báo giữa `VALIDATING` và `DEPLOYED`.

### Hai đầu mút được bao gồm

~~~java
EnumSet<Phase> onlyTesting =
    EnumSet.range(Phase.TESTING, Phase.TESTING);

System.out.println(onlyTesting); // [TESTING]
~~~

Khi hai đầu mút giống nhau, kết quả là tập có đúng một hằng.

### Đầu mút phải theo đúng thứ tự khai báo

~~~java
// Sai: ARCHIVED được khai báo sau VALIDATING.
// EnumSet.range(Phase.ARCHIVED, Phase.VALIDATING);
// => IllegalArgumentException
~~~

Nếu `from` xuất hiện **sau** `to` trong thứ tự enum, `range` ném `IllegalArgumentException`. Hai đầu mút phải thuộc cùng một loại enum. Truyền `null` làm đầu mút không hợp lệ.

Nếu đầu mút được chọn động, có thể kiểm tra:

~~~java
static EnumSet<Phase> inclusiveRange(Phase from, Phase to) {
    if (from == null || to == null) {
        throw new IllegalArgumentException("Đầu mút không được null");
    }
    if (from.compareTo(to) > 0) {
        throw new IllegalArgumentException(
            "Giai đoạn bắt đầu phải đứng trước hoặc trùng giai đoạn kết thúc"
        );
    }
    return EnumSet.range(from, to);
}
~~~

### Đừng nhầm range với khoảng giá trị nghiệp vụ

`range` chỉ hiểu **thứ tự các hằng trong mã nguồn**. Nó không suy luận ngày tháng, cấp độ ưu tiên, quyền hạn hoặc chuyển trạng thái hợp lệ.

Ví dụ với `Permission`:

~~~java
EnumSet<Permission> interval =
    EnumSet.range(Permission.READ, Permission.EXPORT);

// [READ, WRITE, EXPORT] vì WRITE nằm giữa hai đầu mút.
~~~

Nếu ý định là chỉ cấp `READ` và `EXPORT`, phải dùng:

~~~java
EnumSet<Permission> exact =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Dùng `range` cho permission có thể cấp thêm quyền ngoài ý muốn. Nếu chèn một hằng mới vào giữa hai đầu mút trong mã nguồn, kết quả `range` cũng đổi theo. Vì thế, chỉ chọn `range` khi **thứ tự khai báo thực sự là một phần của quy tắc cần mô tả** và các thay đổi enum được rà soát tương ứng.

## 7. Ví dụ hoàn chỉnh có thể chạy

Đoạn chương trình dưới đây dùng **cả bốn phương thức** và cho thấy những phần tử được tạo ban đầu. Cú pháp tương thích với Java 5 trở lên.

~~~java
import java.util.EnumSet;

public class EnumSetFactoryDemo {

    enum Permission {
        READ,
        WRITE,
        EXPORT,
        DELETE
    }

    enum Phase {
        RECEIVED,
        VALIDATING,
        TESTING,
        DEPLOYED,
        ARCHIVED
    }

    public static void main(String[] args) {
        // 1. Rỗng: thêm từng phần tử sau.
        EnumSet<Permission> granted =
            EnumSet.noneOf(Permission.class);

        granted.add(Permission.READ);
        System.out.println("noneOf: " + granted);

        // 2. Toàn bộ hằng của một enum.
        EnumSet<Permission> everyPermission =
            EnumSet.allOf(Permission.class);
        System.out.println("allOf: " + everyPermission);

        // 3. Một tập con ghi rõ các phần tử.
        EnumSet<Permission> selected =
            EnumSet.of(Permission.EXPORT, Permission.READ);
        System.out.println("of: " + selected);

        // 4. Tập các hằng đứng liên tiếp theo khai báo.
        EnumSet<Phase> middlePhases =
            EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED);
        System.out.println("range: " + middlePhases);

        // Mỗi lần gọi tạo tập mới, có thể thay đổi riêng.
        everyPermission.remove(Permission.DELETE);
        System.out.println("allOf after remove: " + everyPermission);
    }
}
~~~

Kết quả:

~~~text
noneOf: [READ]
allOf: [READ, WRITE, EXPORT, DELETE]
of: [READ, EXPORT]
range: [VALIDATING, TESTING, DEPLOYED]
allOf after remove: [READ, WRITE, EXPORT]
~~~

Lưu đoạn mã ở tệp `EnumSetFactoryDemo.java` để thử trong môi trường Java. Không cần thư viện bên ngoài: `EnumSet` thuộc `java.util`. Mỗi biến có loại hằng riêng, ví dụ `EnumSet<Permission>` và `EnumSet<Phase>`, nên trình biên dịch hỗ trợ phát hiện việc dùng sai loại enum.

## 8. Chọn phương thức đúng theo mục đích

Hãy xác định ý nghĩa của tập trước khi chọn factory:

| Yêu cầu | Chọn | Ví dụ |
|---|---|---|
| Chưa cấp quyền nào, chỉ thêm sau khi điều kiện hợp lệ | `noneOf` | `EnumSet.noneOf(Permission.class)` |
| Kiểm tra tất cả trường hợp của enum | `allOf` | `EnumSet.allOf(Phase.class)` |
| Chỉ cấp quyền `READ` và `EXPORT` | `of` | `EnumSet.of(Permission.READ, Permission.EXPORT)` |
| Chọn các giai đoạn liền nhau từ `VALIDATING` đến `DEPLOYED` | `range` | `EnumSet.range(Phase.VALIDATING, Phase.DEPLOYED)` |
| Xây tập từ nhiều cờ cấu hình có điều kiện | `noneOf`, sau đó `add` | `resolvePermissions(...)` |
| Khai báo tập hằng cho phép rõ ràng, tránh mở rộng khi enum đổi | `of` | `EnumSet.of(Permission.READ)` |

Một cách ghi nhớ theo câu hỏi:

- **Chưa có phần tử nào?** `noneOf`.
- **Mọi hằng đều cần?** `allOf`.
- **Biết chính xác tên các hằng?** `of`.
- **Cần tất cả hằng trên một đoạn liên tiếp có thứ tự?** `range`.

Đây là các lựa chọn về **ngữ nghĩa tập hợp**, không phải chỉ về số lượng phần tử.

## 9. Thao tác tiếp sau khi tạo EnumSet

Bốn factory trên đều trả về tập có thể sửa. Sau khi khởi tạo, `EnumSet` hỗ trợ những phép toán tập hợp thông dụng.

### Hợp, giao và hiệu

~~~java
EnumSet<Permission> roleA =
    EnumSet.of(Permission.READ, Permission.WRITE);

EnumSet<Permission> roleB =
    EnumSet.of(Permission.READ, Permission.EXPORT);

// Hợp: những quyền xuất hiện trong ít nhất một tập.
EnumSet<Permission> union = EnumSet.copyOf(roleA);
union.addAll(roleB);
System.out.println(union); // [READ, WRITE, EXPORT]

// Giao: những quyền có trong cả hai tập.
EnumSet<Permission> intersection = EnumSet.copyOf(roleA);
intersection.retainAll(roleB);
System.out.println(intersection); // [READ]

// Hiệu: quyền của A không xuất hiện trong B.
EnumSet<Permission> difference = EnumSet.copyOf(roleA);
difference.removeAll(roleB);
System.out.println(difference); // [WRITE]
~~~

`copyOf` tạo bản sao trước khi thay đổi, vì `addAll`, `retainAll`, `removeAll` thao tác trực tiếp lên tập nhận lời gọi. Với `EnumSet`, nên copy trước nếu cần giữ nguyên dữ liệu đầu vào.

### Tập bù

~~~java
EnumSet<Permission> limited =
    EnumSet.of(Permission.READ, Permission.EXPORT);

EnumSet<Permission> missing =
    EnumSet.complementOf(limited);

System.out.println(missing); // [WRITE, DELETE]
~~~

`complementOf` trả về những hằng `Permission` không có trong tập `limited`. Đây là API hữu ích khi muốn xử lý tập còn lại, nhưng cũng cần cân nhắc khi dùng cho phân quyền: thêm hằng enum mới có thể làm thay đổi tập bù.

### Lưu ý với tập rỗng và copyOf

~~~java
EnumSet<Permission> empty =
    EnumSet.noneOf(Permission.class);

EnumSet<Permission> copied = EnumSet.copyOf(empty);
// Hợp lệ: nguồn là EnumSet, nên biết kiểu phần tử ngay cả khi rỗng.
~~~

`EnumSet.copyOf(Collection<E>)` không thể xác định kiểu enum nếu đầu vào là một `Collection` rỗng **không phải `EnumSet`**, nên sẽ ném `IllegalArgumentException`. Khi cần tạo tập rỗng, dùng `noneOf(Permission.class)` để biểu đạt rõ kiểu và mục đích.

## 10. Tính bất biến, chia sẻ dữ liệu và đa luồng

Tên gọi `of` dễ khiến người mới học liên tưởng đến các factory collection bất biến trong Java phiên bản mới hơn, nhưng:

~~~java
EnumSet<Permission> set = EnumSet.of(Permission.READ);

set.add(Permission.WRITE); // Hợp lệ
set.remove(Permission.READ); // Hợp lệ
~~~

Nếu một phương thức cung cấp tập nội bộ và không muốn caller sửa nó, có thể tạo một bản sao phòng vệ:

~~~java
import java.util.EnumSet;

class PermissionPolicy {
    private final EnumSet<Permission> defaults =
        EnumSet.of(Permission.READ, Permission.EXPORT);

    public EnumSet<Permission> getDefaults() {
        return EnumSet.copyOf(defaults);
    }
}
~~~

Caller có thể sửa tập bản sao nhận được, nhưng không làm thay đổi tập `defaults` bên trong đối tượng.

Nếu muốn API trả về một `Set` chỉ đọc, có thể kết hợp `Collections.unmodifiableSet` với tập được tạo riêng và giữ trong phạm vi kiểm soát:

~~~java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Set;

Set<Permission> readonly =
    Collections.unmodifiableSet(
        EnumSet.of(Permission.READ, Permission.EXPORT)
    );

// readonly.add(Permission.WRITE); // UnsupportedOperationException
~~~

`unmodifiableSet` tạo một lớp bao không cho sửa **thông qua lớp bao đó**; nếu mã khác còn giữ tham chiếu đến tập gốc và sửa tập gốc, nội dung quan sát qua lớp bao vẫn thay đổi. Vì vậy, khi chia sẻ dữ liệu, kiểm soát tham chiếu đến tập gốc.

`EnumSet` **không tự đồng bộ khi nhiều luồng cùng thay đổi**. Nếu một tập được chia sẻ và có thao tác ghi từ nhiều luồng, cần đồng bộ phù hợp hoặc thiết kế để mỗi luồng sở hữu bản sao riêng. Không dựa vào thứ tự duyệt hay các thao tác `contains` để bảo đảm an toàn luồng.

## 11. Sai lầm thường gặp

### 11.1. Dùng `allOf` làm quyền mặc định cho người dùng

~~~java
// Không phù hợp nếu mặc định chỉ nên cấp một số quyền.
EnumSet<Permission> defaultPermissions =
    EnumSet.allOf(Permission.class);

// Diễn đạt chính xác chính sách:
EnumSet<Permission> defaultPermissionsSafe =
    EnumSet.of(Permission.READ);
~~~

Khi thêm hằng `DELETE` hoặc quyền quản trị mới, biểu thức `allOf` sẽ bao gồm quyền đó. Đừng đặt logic phân quyền vào giả định “hiện tại enum chỉ có các hằng này”.

### 11.2. Dùng `range` để diễn đạt tập hằng không liên tiếp

~~~java
// Kết quả bao gồm WRITE, không chỉ READ và EXPORT:
EnumSet<Permission> accidental =
    EnumSet.range(Permission.READ, Permission.EXPORT);

// Tập quyền mong muốn:
EnumSet<Permission> intended =
    EnumSet.of(Permission.READ, Permission.EXPORT);
~~~

Chọn `of` nếu danh sách hằng chính xác mới là hợp đồng nghiệp vụ.

### 11.3. Cho rằng `of` trả về collection bất biến

~~~java
EnumSet<Permission> selected =
    EnumSet.of(Permission.READ);

selected.add(Permission.WRITE); // Thay đổi tập bình thường.
~~~

Nếu caller không được sửa dữ liệu nguồn, cần trả bản sao hoặc một `Set` chỉ đọc theo thiết kế API.

### 11.4. Thêm `null` hoặc trộn loại enum

~~~java
EnumSet<Permission> selected =
    EnumSet.noneOf(Permission.class);

// selected.add(null); // Ném NullPointerException

// Không thể thêm Phase.TESTING vào EnumSet<Permission>:
// selected.add(Phase.TESTING); // Lỗi biên dịch
~~~

Kiểu generic giúp ngăn trộn enum. Không dùng raw type như `EnumSet` không có tham số kiểu để né kiểm tra biên dịch.

### 11.5. Xem thứ tự duyệt là thứ tự thêm

~~~java
EnumSet<Permission> selected =
    EnumSet.of(Permission.EXPORT, Permission.READ);

// Duyệt theo thứ tự khai báo enum: READ trước EXPORT.
for (Permission permission : selected) {
    System.out.println(permission);
}
~~~

Nếu cần lịch sử thứ tự người dùng đã chọn, dùng cấu trúc lưu thứ tự phù hợp (ví dụ một danh sách), không dùng `EnumSet` để suy ra lịch sử này.

## 12. Bài tập thực hành

### Bài 1: Dự đoán kết quả

Với enum:

~~~java
enum JobState {
    NEW,
    QUEUED,
    RUNNING,
    SUCCESS,
    FAILED
}
~~~

Cho mã:

~~~java
EnumSet<JobState> a = EnumSet.noneOf(JobState.class);
EnumSet<JobState> b = EnumSet.allOf(JobState.class);
EnumSet<JobState> c = EnumSet.of(JobState.FAILED, JobState.NEW);
EnumSet<JobState> d = EnumSet.range(JobState.QUEUED, JobState.SUCCESS);

System.out.println(a);
System.out.println(b);
System.out.println(c);
System.out.println(d);
~~~

**Đáp án:**

~~~text
[]
[NEW, QUEUED, RUNNING, SUCCESS, FAILED]
[NEW, FAILED]
[QUEUED, RUNNING, SUCCESS]
~~~

`c` được duyệt theo thứ tự khai báo enum, dù `FAILED` được truyền trước `NEW`. `d` có cả `RUNNING` do `range` bao gồm tất cả hằng ở giữa.

### Bài 2: Tạo tập trạng thái đang hoạt động

Yêu cầu: chọn các trạng thái `QUEUED` và `RUNNING`, không bao gồm `NEW`, `SUCCESS`, `FAILED`. Viết hai cách và nhận xét khi nào chúng có thể khác nhau.

**Gợi ý lời giải:**

~~~java
EnumSet<JobState> explicit =
    EnumSet.of(JobState.QUEUED, JobState.RUNNING);

EnumSet<JobState> byRange =
    EnumSet.range(JobState.QUEUED, JobState.RUNNING);
~~~

Hiện tại hai tập có cùng phần tử. Nếu thêm một hằng mới giữa `QUEUED` và `RUNNING`, `byRange` sẽ tự chứa hằng mới còn `explicit` vẫn chỉ chứa hai hằng đã liệt kê. Chọn cách nào phụ thuộc vào yêu cầu có muốn nhận các trạng thái trung gian mới hay không.

### Bài 3: Xây quyền có điều kiện

Yêu cầu: tạo phương thức `buildPermissionSet(boolean reader, boolean writer, boolean exporter)`; mặc định tập rỗng, mỗi biến `true` thêm đúng quyền tương ứng. Hãy dùng factory phù hợp.

**Gợi ý lời giải:**

~~~java
static EnumSet<Permission> buildPermissionSet(
        boolean reader, boolean writer, boolean exporter) {

    EnumSet<Permission> result =
        EnumSet.noneOf(Permission.class);

    if (reader) {
        result.add(Permission.READ);
    }
    if (writer) {
        result.add(Permission.WRITE);
    }
    if (exporter) {
        result.add(Permission.EXPORT);
    }

    return result;
}
~~~

Chọn `noneOf` vì các quyền chỉ được thêm sau khi kiểm tra điều kiện. Đây cũng là một ví dụ cho nguyên tắc bắt đầu từ quyền tối thiểu trong cấu hình phân quyền.

### Bài 4: Phát hiện lỗi

Xét:

~~~java
EnumSet<JobState> stages =
    EnumSet.range(JobState.SUCCESS, JobState.QUEUED);
~~~

**Giải thích lỗi:** `SUCCESS` được khai báo sau `QUEUED` nên cận đầu lớn hơn cận cuối theo thứ tự enum; lời gọi ném `IllegalArgumentException`. Hãy đảo lại hai đầu mút nếu chủ ý lấy tất cả hằng từ `QUEUED` đến `SUCCESS`, hoặc dùng `of` nếu chỉ cần hai hằng `SUCCESS` và `QUEUED`.

## 13. Tổng kết cách chọn factory

`noneOf` biểu diễn **khởi đầu rỗng**, `allOf` biểu diễn **toàn bộ hằng của enum**, `of` biểu diễn **tập các hằng được chỉ định rõ**, còn `range` biểu diễn **một đoạn liên tiếp theo thứ tự khai báo, có cả hai đầu mút**. Tất cả đều tạo `EnumSet` mới, có thể thay đổi và chỉ chứa một kiểu enum.

Trong Java hiện đại, ưu tiên `of` khi yêu cầu là danh sách giá trị chính xác, `noneOf` khi muốn xây dần từ điều kiện, `allOf` khi chủ đích thật sự là mọi hằng và `range` khi thứ tự enum chính là một phần quy tắc. Khi làm việc với phân quyền hoặc dữ liệu ổn định lâu dài, hãy đặc biệt thận trọng với thay đổi định nghĩa enum có thể mở rộng kết quả của `allOf` và `range`.
