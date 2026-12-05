# Dùng EnumSet để mô hình hóa tập quyền hoặc tập tùy chọn

Trong một ứng dụng Java, ta thường cần biểu diễn **một nhóm quyền được cấp** cho người dùng hoặc **một nhóm tùy chọn được bật** cho một thao tác. Chẳng hạn, người dùng được xem đơn hàng và xuất báo cáo, nhưng không được xóa đơn hàng; một báo cáo được yêu cầu có tiêu đề và biểu đồ, nhưng không có phần chi tiết.

Khi các giá trị hợp lệ là một tập hữu hạn, `enum` và `EnumSet<E>` là lựa chọn phù hợp. `EnumSet` là một triển khai `Set` chỉ dành cho một kiểu enum, xuất hiện từ Java 5 và vẫn hữu ích trong Java hiện đại. Nó thể hiện rõ ý nghĩa **có hoặc không có một giá trị**, hỗ trợ các phép hợp, giao, hiệu và kiểm tra tập con, đồng thời thường sử dụng bộ nhớ hiệu quả nhờ biểu diễn dạng bit nội bộ.

**Mục tiêu bài học:** tạo tập quyền hoặc tập tùy chọn có kiểu rõ ràng; xác định đúng điều kiện “có một quyền”, “có tất cả quyền” và “có ít nhất một quyền”; quản lý các tập kết hợp; tránh để mã bên ngoài sửa trái phép tập quyền; và hiểu giới hạn khi lưu trữ hoặc sử dụng `EnumSet` trong hệ thống bảo mật.

## 1. Vì sao tập quyền phù hợp với `EnumSet`?

Giả sử ứng dụng có bốn quyền:

```java
enum Permission {
    VIEW_ORDER,
    EDIT_ORDER,
    EXPORT_REPORT,
    DELETE_ORDER
}
```

Một người dùng có thể sở hữu đồng thời nhiều quyền. Nếu khai báo nhiều biến boolean như `canViewOrder`, `canEditOrder`, `canExport`..., mỗi lần bổ sung quyền sẽ kéo theo thêm trường dữ liệu, tham số hoặc nhánh điều kiện. Dùng chuỗi như `"EDIT_ORDER"` dễ phát sinh lỗi chính tả và không được trình biên dịch kiểm tra như enum.

Với `EnumSet`, ý nghĩa tập hợp thể hiện trực tiếp:

```java
import java.util.EnumSet;

EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

System.out.println(granted.contains(Permission.VIEW_ORDER)); // true
System.out.println(granted.contains(Permission.DELETE_ORDER)); // false
System.out.println(granted); // [VIEW_ORDER, EXPORT_REPORT]
```

Các lợi ích quan trọng:

- **An toàn kiểu:** một `EnumSet<Permission>` chỉ nhận các hằng `Permission`; không thể thêm nhầm giá trị của một enum khác.
- **Không trùng lặp:** thêm cùng một quyền nhiều lần vẫn chỉ có một phần tử.
- **Phép toán tập hợp:** `containsAll`, `addAll`, `retainAll` và `removeAll` diễn đạt chính xác kiểm tra và kết hợp quyền.
- **Thứ tự duyệt ổn định:** iterator của `EnumSet` duyệt theo **thứ tự khai báo của enum**, không phụ thuộc thứ tự thêm.
- **Hiệu quả lưu trữ:** triển khai JDK thường dùng một hoặc nhiều bit cho từng hằng enum. Đây là chi tiết triển khai giúp xử lý tập enum gọn nhẹ, không phải định dạng dữ liệu để ứng dụng tự lưu trữ.

`EnumSet` có thể dùng qua giao diện `Set<Permission>`, nhưng các phương thức khởi tạo chuyên dụng của nó yêu cầu biết kiểu enum.

## 2. Những cách tạo `EnumSet` thường dùng

```java
import java.util.EnumSet;

// Tập rỗng: không cấp quyền nào.
EnumSet<Permission> none =
        EnumSet.noneOf(Permission.class);

// Một hoặc nhiều quyền cụ thể.
EnumSet<Permission> reader =
        EnumSet.of(Permission.VIEW_ORDER);

EnumSet<Permission> operator = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);

// Tất cả các hằng trong kiểu enum.
EnumSet<Permission> everyPermission =
        EnumSet.allOf(Permission.class);

// Một bản sao độc lập từ tập enum đã có.
EnumSet<Permission> operatorCopy =
        EnumSet.copyOf(operator);
```

| Cách tạo | Ý nghĩa | Trường hợp áp dụng |
| --- | --- | --- |
| `noneOf(Permission.class)` | Tập rỗng, có kiểu enum xác định | Khởi tạo trạng thái mặc định từ chối mọi quyền |
| `of(Permission.VIEW_ORDER)` | Tập chứa hằng được liệt kê | Khai báo nhóm quyền đã biết |
| `copyOf(enumSet)` | Tạo bản sao độc lập | Tránh dùng chung một tập có thể sửa đổi |
| `allOf(Permission.class)` | Toàn bộ hằng đang tồn tại | Công cụ quản trị hoặc thao tác cần toàn bộ giá trị, sau khi đã cân nhắc yêu cầu |
| `range(first, last)` | Các hằng từ `first` đến `last` theo thứ tự khai báo, gồm hai đầu | Chỉ phù hợp khi thứ tự khai báo có ý nghĩa thực sự |
| `complementOf(set)` | Những hằng **không có** trong tập đã cho | Phân tích tập hợp; phải kiểm soát chặt khi liên quan đến phân quyền |

### Cẩn trọng với `allOf` và `complementOf` trong phân quyền

```java
EnumSet<Permission> all = EnumSet.allOf(Permission.class);

EnumSet<Permission> nonDeletion =
        EnumSet.complementOf(EnumSet.of(Permission.DELETE_ORDER));
```

Hai cách trên tự động phụ thuộc vào **mọi hằng hiện có**. Nếu phiên bản sau thêm `MANAGE_USERS` vào `Permission`, `all` và `nonDeletion` cũng có quyền đó mà không cần chỉnh đoạn mã tạo tập. Với quyền truy cập, hành vi tự động mở rộng như vậy có thể vi phạm nguyên tắc **chỉ cấp các quyền được cho phép rõ ràng**.

Vì vậy, nhóm quyền mặc định nên khai báo tường minh bằng `of(...)` hoặc được nạp từ một chính sách đã kiểm tra. Không dùng `allOf` như lối tắt tạo vai trò quản trị trừ khi thật sự muốn vai trò đó tự nhận mọi quyền mới và có cơ chế kiểm soát thay đổi.

### Cẩn trọng khi sao chép collection rỗng

`EnumSet.copyOf(Collection<E>)` phải suy ra kiểu enum từ phần tử của collection. Nếu nguồn là **collection rỗng thông thường**, lời gọi sẽ ném `IllegalArgumentException` vì không suy ra được kiểu:

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;

List<Permission> selected = new ArrayList<>();

// Không dùng khi selected có thể rỗng:
// EnumSet<Permission> failed = EnumSet.copyOf(selected);

// Cách an toàn dù selected rỗng:
EnumSet<Permission> safe = EnumSet.noneOf(Permission.class);
safe.addAll(selected);
```

Ngược lại, `EnumSet.copyOf(otherEnumSet)` vẫn hoạt động khi `otherEnumSet` rỗng, vì một `EnumSet` đã biết kiểu enum của nó.

## 3. Kiểm tra quyền đơn, tất cả quyền và ít nhất một quyền

Đây là phần dễ nhầm lẫn nhất khi dùng tập quyền.

### 3.1. Kiểm tra một quyền

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

boolean canView = granted.contains(Permission.VIEW_ORDER);   // true
boolean canDelete = granted.contains(Permission.DELETE_ORDER); // false
```

`contains` trả về `true` nếu đúng hằng được hỏi có trong tập. Không cần duyệt thủ công hoặc chuyển quyền thành chuỗi.

### 3.2. Kiểm tra có **tất cả** quyền bắt buộc

Ví dụ một thao tác cần cả quyền xem và quyền xuất báo cáo:

```java
EnumSet<Permission> required = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

boolean allowed = granted.containsAll(required); // true
```

`containsAll(required)` diễn đạt quan hệ **tập quyền bắt buộc là tập con của tập quyền được cấp**:

```text
required ⊆ granted  =>  được phép theo quy tắc "cần tất cả"
```

Nếu `required` là tập rỗng, `containsAll(required)` trả về `true` theo định nghĩa toán học. Đối với thao tác nhạy cảm, cần xác minh việc không yêu cầu quyền nào có thật sự là chủ ý; lỗi cấu hình tạo tập rỗng có thể dẫn đến mở quyền ngoài ý muốn.

### 3.3. Kiểm tra có **ít nhất một** quyền

Một thao tác có thể chấp nhận một trong hai quyền, ví dụ `EDIT_ORDER` **hoặc** `DELETE_ORDER`. Không được dùng `containsAll` cho trường hợp này.

```java
import java.util.Collections;

EnumSet<Permission> alternatives = EnumSet.of(
        Permission.EDIT_ORDER,
        Permission.DELETE_ORDER
);

boolean hasAny = !Collections.disjoint(granted, alternatives);
// false: granted không chứa cả hai quyền trên
```

`Collections.disjoint(a, b)` trả về `true` nếu hai collection không có phần tử chung. Phủ định của kết quả chính là “có ít nhất một phần tử chung”.

Có thể viết vòng lặp tường minh khi cần lý do kiểm tra hoặc ghi log:

```java
boolean hasAnyPermission(
        EnumSet<Permission> granted,
        EnumSet<Permission> alternatives) {
    for (Permission permission : alternatives) {
        if (granted.contains(permission)) {
            return true;
        }
    }
    return false;
}
```

Nếu `alternatives` rỗng, kiểm tra “ít nhất một” trả về `false`. Cần xác định rõ chính sách cho đầu vào rỗng thay vì tự động xem đó là một quyền hợp lệ.

| Yêu cầu nghiệp vụ | Biểu thức đề xuất | Với tập yêu cầu rỗng |
| --- | --- | --- |
| Có một quyền `P` | `granted.contains(P)` | Không áp dụng |
| Có tất cả các quyền `required` | `granted.containsAll(required)` | `true` |
| Có ít nhất một quyền trong `alternatives` | `!Collections.disjoint(granted, alternatives)` | `false` |
| Không có quyền bị cấm nào | `Collections.disjoint(granted, forbidden)` | `true` |

## 4. Hợp, giao và hiệu trong chính sách quyền

`EnumSet` là tập hợp **có thể thay đổi**. Các phép toán sau thay đổi tập nhận lời gọi:

| Phép toán | Phương thức | Ý nghĩa điển hình |
| --- | --- | --- |
| Hợp `A ∪ B` | `A.addAll(B)` | Kết hợp quyền từ nhiều vai trò |
| Giao `A ∩ B` | `A.retainAll(B)` | Giữ quyền đồng thời được cấp và được chính sách cho phép |
| Hiệu `A \\ B` | `A.removeAll(B)` | Thu hồi các quyền nằm trong danh sách bị chặn |
| Thêm/xóa một hằng | `add` / `remove` | Cập nhật quyền cụ thể |

Ví dụ người dùng được cấp quyền qua vai trò, nhưng ứng dụng chỉ cho phép một tập quyền tại phạm vi hiện tại:

```java
EnumSet<Permission> rolePermissions = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> scopeAllowed = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> effective = EnumSet.copyOf(rolePermissions);
effective.retainAll(scopeAllowed);

System.out.println(effective);
// [VIEW_ORDER, EXPORT_REPORT]
System.out.println(rolePermissions);
// [VIEW_ORDER, EDIT_ORDER, EXPORT_REPORT]
```

Việc tạo bản sao trước `retainAll` quan trọng vì ta không muốn thao tác tính quyền có hiệu lực sửa trực tiếp tập quyền gốc của vai trò.

Một ví dụ kết hợp từ hai vai trò:

```java
EnumSet<Permission> viewer = EnumSet.of(Permission.VIEW_ORDER);
EnumSet<Permission> exporter = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

EnumSet<Permission> combined = EnumSet.copyOf(viewer);
combined.addAll(exporter);
// [VIEW_ORDER, EXPORT_REPORT]; không có phần tử trùng
```

Trong ứng dụng thực tế, phép hợp giữa các vai trò chỉ là **một thành phần** của quyết định cấp quyền. Có thể vẫn cần kiểm tra chủ sở hữu dữ liệu, tenant, trạng thái tài nguyên, phạm vi thao tác hoặc các quy tắc từ chối ưu tiên cao hơn.

## 5. Thiết kế lớp quản lý tập quyền mà bên ngoài không sửa được

Vì `EnumSet` có thể thay đổi, việc trả trực tiếp trường dữ liệu nội bộ có thể cho phép mã gọi thêm quyền:

```java
// Ví dụ có lỗi thiết kế:
class UnsafePolicy {
    private final EnumSet<Permission> granted =
            EnumSet.of(Permission.VIEW_ORDER);

    public EnumSet<Permission> permissions() {
        return granted; // Lộ đối tượng mutable nội bộ
    }
}

// Mã khác có thể gọi:
// unsafePolicy.permissions().add(Permission.DELETE_ORDER);
```

Từ khóa `final` chỉ ngăn thay tham chiếu của trường; nó **không** ngăn thêm hoặc xóa phần tử trong `EnumSet`.

Một cách đóng gói an toàn hơn là sao chép khi nhận đầu vào và khi trả về:

```java
import java.util.Collections;
import java.util.EnumSet;
import java.util.Objects;
import java.util.Set;

public final class PermissionPolicy {
    private final EnumSet<Permission> granted;

    public PermissionPolicy(Set<Permission> source) {
        Objects.requireNonNull(source, "source");
        this.granted = EnumSet.noneOf(Permission.class);
        this.granted.addAll(source); // copy; không giữ tham chiếu source
    }

    public boolean allows(Permission permission) {
        return permission != null && granted.contains(permission);
    }

    public boolean allowsAll(Set<Permission> required) {
        Objects.requireNonNull(required, "required");
        return granted.containsAll(required);
    }

    public Set<Permission> permissions() {
        // Snapshot độc lập và chỉ đọc; caller không sửa được chính sách.
        return Collections.unmodifiableSet(EnumSet.copyOf(granted));
    }
}
```

Lưu ý: đây là mã minh họa lớp chính sách; `Permission` được khai báo như enum ở phần 1. `Objects.requireNonNull` có từ Java 7, còn `EnumSet` là API từ Java 5.

Sử dụng:

```java
EnumSet<Permission> original =
        EnumSet.of(Permission.VIEW_ORDER);
PermissionPolicy policy = new PermissionPolicy(original);

original.add(Permission.DELETE_ORDER);
System.out.println(policy.allows(Permission.DELETE_ORDER)); // false

Set<Permission> snapshot = policy.permissions();
System.out.println(snapshot); // [VIEW_ORDER]

// snapshot.add(Permission.EDIT_ORDER);
// Dòng trên ném UnsupportedOperationException.
```

Với thiết kế này, lớp không cung cấp phương thức thay đổi `granted` sau khi tạo nên chính sách có thể được dùng như một giá trị không đổi từ phía caller. Nếu cần cập nhật quyền, tạo một chính sách mới từ tập quyền đã được kiểm tra thay vì sửa dữ liệu chia sẻ một cách ngầm định.

**Phân biệt hai dạng bảo vệ:**

- `Collections.unmodifiableSet(granted)` chỉ tạo một **view không sửa qua view**, nhưng vẫn phản ánh thay đổi nếu một nơi khác nắm `granted` và sửa nó.
- `Collections.unmodifiableSet(EnumSet.copyOf(granted))` tạo **bản sao trước khi bọc**, giúp kết quả độc lập với những thay đổi sau này của `granted`.

`EnumSet` không tự bảo đảm an toàn khi nhiều luồng cùng sửa; nếu cần cập nhật đồng thời, hãy sử dụng cơ chế đồng bộ phù hợp hoặc xuất bản một snapshot bất biến và thay nguyên snapshot khi chính sách thay đổi.

## 6. Kết hợp `EnumMap` để ánh xạ vai trò thành tập quyền

`EnumSet` quản lý một tập quyền; `EnumMap` giúp ánh xạ mỗi vai trò enum với tập quyền tương ứng. Hai cấu trúc này cùng xuất hiện từ Java 5 và vẫn là lựa chọn hợp lý cho dữ liệu khóa enum.

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Objects;

enum Role {
    READER,
    OPERATOR,
    REPORTER
}

final class RolePermissions {
    private static final EnumMap<Role, EnumSet<Permission>> DEFAULTS =
            new EnumMap<>(Role.class);

    static {
        DEFAULTS.put(Role.READER, EnumSet.of(
                Permission.VIEW_ORDER
        ));
        DEFAULTS.put(Role.OPERATOR, EnumSet.of(
                Permission.VIEW_ORDER,
                Permission.EDIT_ORDER
        ));
        DEFAULTS.put(Role.REPORTER, EnumSet.of(
                Permission.VIEW_ORDER,
                Permission.EXPORT_REPORT
        ));
    }

    private RolePermissions() {
    }

    static EnumSet<Permission> forRole(Role role) {
        Objects.requireNonNull(role, "role");
        EnumSet<Permission> permissions = DEFAULTS.get(role);
        return permissions == null
                ? EnumSet.noneOf(Permission.class) // mặc định không cấp
                : EnumSet.copyOf(permissions);      // không lộ tập nội bộ
    }
}
```

Gộp quyền của người dùng có nhiều vai trò:

```java
EnumSet<Role> roles = EnumSet.of(
        Role.READER,
        Role.REPORTER
);

EnumSet<Permission> granted = EnumSet.noneOf(Permission.class);
for (Role role : roles) {
    granted.addAll(RolePermissions.forRole(role));
}

System.out.println(granted);
// [VIEW_ORDER, EXPORT_REPORT]
```

Vì `DEFAULTS` là `private` và `forRole` luôn trả về bản sao, mã sử dụng không thể sửa cấu hình mặc định bằng cách thay đổi kết quả trả về. Nếu lưu tập quyền trong một `EnumMap` có thể truy cập từ bên ngoài, cần sao chép cả map lẫn các giá trị `EnumSet` bên trong; chỉ sao chép map là **sao chép nông**, chưa bảo vệ các tập giá trị.

Một quy trình kiểm tra quyền ở backend có thể gồm: lấy vai trò đã xác thực, tính tập quyền được cấp, áp dụng các hạn chế theo tài nguyên và phạm vi, sau đó kiểm tra quyền cụ thể trước khi thực hiện hành động. Chỉ bật hoặc ẩn nút ở giao diện theo `EnumSet` không thay thế việc kiểm soát truy cập tại server.

## 7. Dùng `EnumSet` cho tập tùy chọn

`EnumSet` không chỉ dùng cho bảo mật. Tính năng tạo báo cáo có thể chấp nhận nhiều tùy chọn độc lập:

```java
enum ReportOption {
    INCLUDE_HEADER,
    INCLUDE_SUMMARY,
    INCLUDE_CHARTS,
    SORT_BY_DATE
}

EnumSet<ReportOption> options = EnumSet.of(
        ReportOption.INCLUDE_HEADER,
        ReportOption.INCLUDE_CHARTS
);

if (options.contains(ReportOption.INCLUDE_HEADER)) {
    // Tạo dòng tiêu đề.
}

if (options.contains(ReportOption.INCLUDE_CHARTS)) {
    // Tạo biểu đồ.
}

// Người dùng thay đổi lựa chọn:
options.add(ReportOption.SORT_BY_DATE);
options.remove(ReportOption.INCLUDE_CHARTS);
```

Cách biểu diễn này hữu ích khi:

1. Mỗi tùy chọn là một giá trị có tên, biết trước khi biên dịch.
2. Có thể bật nhiều tùy chọn đồng thời.
3. Không cần duy trì thứ tự người dùng chọn các tùy chọn.
4. Muốn kiểm tra nhanh sự có mặt của một tùy chọn và kết hợp các nhóm tùy chọn.

Nếu dữ liệu có dạng **một lựa chọn duy nhất** (ví dụ `CSV` hoặc `PDF`), chỉ cần một biến enum; không cần `EnumSet`. Nếu cần thông số có giá trị (ví dụ số dòng tối đa hoặc kích thước trang), nên dùng một đối tượng cấu hình có trường dữ liệu thích hợp thay vì tạo nhiều hằng giả lập giá trị.

Nếu các tùy chọn mâu thuẫn nhau, hãy viết quy tắc xác thực rõ ràng trước khi xử lý. Chẳng hạn, tùy chọn `INCLUDE_CHARTS` chỉ áp dụng khi định dạng xuất hỗ trợ biểu đồ. `EnumSet` cho phép mọi tổ hợp hợp lệ về mặt kiểu, nhưng **không tự kiểm tra tổ hợp có hợp lệ về nghiệp vụ**.

## 8. Ranh giới dữ liệu: API, database và thay đổi phiên bản

Một `EnumSet` có thể được chuyển thành danh sách tên enum để giao tiếp với hệ thống khác, nhưng cần quy ước rõ hợp đồng dữ liệu.

```java
import java.util.ArrayList;
import java.util.EnumSet;
import java.util.List;

EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);

List<String> names = new ArrayList<>();
for (Permission permission : granted) {
    names.add(permission.name());
}
// names: [VIEW_ORDER, EXPORT_REPORT]

EnumSet<Permission> decoded =
        EnumSet.noneOf(Permission.class);

for (String name : names) {
    decoded.add(Permission.valueOf(name));
}
```

Đoạn trên phù hợp khi tên hằng được xem là một phần của hợp đồng và các giá trị nhận vào đã được kiểm tra. Với dữ liệu từ bên ngoài, cần xử lý trường hợp tên chưa biết (`valueOf` ném `IllegalArgumentException`), dữ liệu `null` và các thay đổi tương thích giữa các phiên bản. Khi yêu cầu có mã nghiệp vụ ổn định, nên khai báo **mã riêng** cho mỗi quyền và có hàm ánh xạ rõ ràng, thay vì phụ thuộc vào tên hằng.

**Không lưu `ordinal()` hoặc bit mask dựa trên `ordinal()` như một định dạng dữ liệu dài hạn.** Thứ tự khai báo enum có thể thay đổi khi thêm, xóa hoặc sắp xếp lại hằng. Việc lưu số bit hoặc vị trí enum làm hợp đồng có thể gán nhầm quyền sau khi nâng cấp ứng dụng, dù `EnumSet` có thể tự dùng bit bên trong.

Khi danh mục quyền được mở rộng trong phiên bản mới:

- Các tập được tạo bằng `of(...)` chỉ chứa các quyền liệt kê tường minh.
- Các tập được tạo bằng `allOf(...)` hoặc `complementOf(...)` có thể bao gồm quyền mới.
- Dữ liệu đã lưu cần có quy định chuyển đổi, kiểm tra hợp lệ và quyết định xử lý quyền chưa nhận diện. Với yêu cầu bảo mật, không tự động cấp quyền mới khi không có chính sách cho phép.

## 9. Những lỗi thường gặp và cách tránh

| Sai lầm | Rủi ro hoặc hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `allOf` làm nhóm quyền mặc định | Quyền mới có thể được cấp tự động sau khi nâng phiên bản | Liệt kê tường minh các quyền |
| Trả trực tiếp `EnumSet` nội bộ | Caller có thể sửa quyền | Sao chép đầu vào và trả snapshot chỉ đọc |
| Dùng `containsAll` khi chỉ cần một quyền | Từ chối các trường hợp chỉ có một quyền hợp lệ | Dùng `!Collections.disjoint` |
| Dùng `containsAll` với tập yêu cầu rỗng không dự kiến | Kết quả là `true` | Xác thực chính sách đầu vào và quy tắc mặc định |
| Gọi `copyOf(collectionRong)` | Ném `IllegalArgumentException` khi collection không phải `EnumSet` | Dùng `noneOf(Type.class)` rồi `addAll` |
| Dùng `ordinal` hoặc bit vị trí để lưu quyền | Đổi thứ tự enum có thể làm sai dữ liệu | Dùng mã quyền ổn định |
| Dùng `EnumSet` cho các tùy chọn có giá trị số/chuỗi tùy ý | Enum phát triển vô hạn hoặc không mô tả đủ dữ liệu | Dùng lớp cấu hình có trường tương ứng |
| Nhiều luồng cùng sửa một `EnumSet` | Race condition, kết quả không xác định theo mong đợi | Đồng bộ phù hợp hoặc snapshot không đổi |
| Chỉ kiểm tra quyền tại giao diện | Người gọi API trực tiếp có thể vượt qua kiểm tra giao diện | Xác thực và ủy quyền trên backend |

### Ghi chú về `null` và kiểu phần tử

`EnumSet` không cho phép thêm `null`: `add(null)` ném `NullPointerException`. Kiểm tra `contains(null)` trả về `false`. Tập quyền không nên dùng `null` để biểu diễn một hằng “không có quyền”; trạng thái đó chính là tập rỗng. Một `EnumSet<Permission>` cũng không được trộn với các hằng của enum khác.

## 10. Bài tập thực hành

**Bài 1 — Xác định quyền hiệu lực.** Cho:

```java
EnumSet<Permission> granted = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EDIT_ORDER,
        Permission.EXPORT_REPORT
);
EnumSet<Permission> scopeAllowed = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);
EnumSet<Permission> required = EnumSet.of(
        Permission.VIEW_ORDER,
        Permission.EXPORT_REPORT
);
```

Hãy tạo `effective` là giao của `granted` và `scopeAllowed` mà không sửa hai tập gốc; sau đó kiểm tra `effective` có đủ các quyền trong `required` không.

**Lời giải:**

```java
EnumSet<Permission> effective = EnumSet.copyOf(granted);
effective.retainAll(scopeAllowed);

boolean canExport = effective.containsAll(required);
System.out.println(effective); // [VIEW_ORDER, EXPORT_REPORT]
System.out.println(canExport); // true
```

**Bài 2 — Chỉ cần một trong hai quyền.** Người dùng được phép sửa một bản ghi nếu có `EDIT_ORDER` hoặc `DELETE_ORDER`. Viết điều kiện và dự đoán kết quả với tập `effective` của bài 1.

**Lời giải:**

```java
EnumSet<Permission> alternatives = EnumSet.of(
        Permission.EDIT_ORDER,
        Permission.DELETE_ORDER
);

boolean canModify = !Collections.disjoint(effective, alternatives);
System.out.println(canModify); // false
```

**Bài 3 — Phân tích thay đổi phiên bản.** Ban đầu enum `Permission` chỉ có bốn hằng như phần 1. Một nhóm quyền được tạo bằng `EnumSet.complementOf(EnumSet.of(Permission.DELETE_ORDER))`. Sau khi thêm hằng `MANAGE_USERS`, nhóm quyền đó thay đổi như thế nào?

**Đáp án:** nhóm quyền sẽ tự bao gồm `MANAGE_USERS`. Nếu đây là chính sách phân quyền mặc định, kết quả có thể là một lỗi bảo mật. Nên khai báo danh sách quyền được cấp tường minh và rà soát các quyền mới.

## Tổng kết

- `EnumSet` thể hiện một tập các hằng **cùng kiểu enum**, thích hợp cho tập quyền và tập tùy chọn hữu hạn.
- `contains` kiểm tra một quyền; `containsAll` kiểm tra **tất cả**; `!Collections.disjoint` kiểm tra **ít nhất một**.
- Dùng `addAll`, `retainAll`, `removeAll` để kết hợp tập, và **sao chép trước** khi không muốn thay đổi nguồn.
- Đối với phân quyền, mặc định từ chối bằng `noneOf` và chỉ cấp quyền được chỉ định. Cẩn trọng với `allOf` và `complementOf` khi có quyền mới.
- Bao bọc và sao chép `EnumSet` khi cần giao diện chỉ đọc; có thể kết hợp `EnumMap<Role, EnumSet<Permission>>` để ánh xạ vai trò sang quyền.
- Không dùng `ordinal()` làm mã quyền lưu trữ, và luôn kiểm tra ủy quyền ở backend theo ngữ cảnh tài nguyên.
