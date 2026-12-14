# Hợp đồng bất biến, quyền truy cập và đồng bộ

## Mục tiêu học tập

Một cảnh báo phân tích tĩnh Java không chỉ phụ thuộc vào giá trị của biến tại một dòng lệnh. Công cụ còn cần biết **điều kiện nào luôn đúng về trạng thái đối tượng**, **ai được phép đọc hoặc ghi trạng thái đó**, và **cơ chế nào ngăn các luồng cùng truy cập dữ liệu một cách không an toàn**. Những giả định này thường được diễn đạt qua thiết kế API, hợp đồng (*contract*) và annotation.

Trong chương **Hợp đồng và annotation** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`, bài học kết nối bất biến đối tượng, quyền truy cập, đồng bộ Java và các khả năng/giới hạn của static analyzer khi đọc mã nguồn hoặc bytecode, phát hiện lỗi, đánh giá false positive và tích hợp vào IDE, build, CI.

Sau bài học, bạn có thể:

1. Phân biệt **bất biến trạng thái** (*class/object invariant*) với **đối tượng bất biến** (*immutable object*).
2. Viết hợp đồng **tiền điều kiện – hậu điều kiện – bất biến** cho một lớp Java và xác định thời điểm bất biến phải được bảo đảm.
3. Phân biệt mức truy cập `private`/`public` với **quyền đọc/ghi tài nguyên** và **quyền truy cập theo nghiệp vụ**.
4. Thiết kế một lớp có field được bảo vệ bởi monitor/lock thống nhất, tránh lỗi *check-then-act* và trạng thái đọc không nhất quán.
5. Hiểu ý nghĩa thực tế của các annotation như `@Immutable`, `@ThreadSafe`, `@GuardedBy` và vì sao chúng **không tự thực hiện đồng bộ tại runtime**.
6. Điều tra cảnh báo về race, nullness, rò rỉ trạng thái hoặc vi phạm invariant dựa trên CFG, alias, call graph và giả định của công cụ.

## 1. Bốn khái niệm dễ nhầm

| Khái niệm | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Bất biến trạng thái** (*invariant*) | Tính chất nào phải đúng ở các thời điểm được hợp đồng quy định? | `0 <= used && used <= capacity` |
| **Đối tượng bất biến** (*immutability*) | Trạng thái quan sát được của đối tượng có thay đổi sau khi xây dựng không? | Một đối tượng chứa `final int limit` và danh sách chuỗi bất biến |
| **Quyền truy cập** (*access/permission*) | Ai được đọc, ghi, giữ quyền sở hữu hay gọi thao tác này? | `private` ngăn truy cập trực tiếp từ lớp khác; API quyết định ai được gọi `reserve` |
| **Đồng bộ** (*synchronization*) | Các luồng phối hợp thế nào để tránh data race và duy trì tính nguyên tử/hiển thị bộ nhớ? | `synchronized(lock)` bảo vệ mọi đọc/ghi `used` |

Một đối tượng **có thể thay đổi** nhưng luôn thỏa invariant: một bộ đếm thay đổi từ 3 sang 4 nhưng vẫn trong khoảng hợp lệ. Ngược lại, một field `private final` không chứng minh toàn bộ đối tượng là immutable: tham chiếu đó có thể trỏ tới một collection vẫn bị sửa.

**Bất biến không thay thế khóa.** Hai luồng cùng kiểm tra invariant rồi cùng ghi vẫn có thể vi phạm invariant khi các thao tác xen kẽ. **Khóa không tự tạo invariant.** Mã có thể giữ đúng lock nhưng viết sai công thức cập nhật, làm trạng thái mất hợp lệ.

## 2. Viết hợp đồng dưới dạng tiền điều kiện, hậu điều kiện và bất biến

Giả sử một lớp quản lý dung lượng gồm `capacity` và `used`. Điều kiện mà lớp phải duy trì:

```text
Invariant I:
    capacity >= 0
    0 <= used <= capacity
```

Phương thức `reserve(amount)` có thể được mô tả bằng:

```text
Precondition P:
    amount > 0
    amount <= capacity - used

Operation:
    used := used + amount

Postcondition Q:
    used_after = used_before + amount
    0 <= used_after <= capacity
```

Trong ký hiệu Hoare, một hợp đồng bình thường có thể hình dung:

```text
{ I ∧ P } reserve(amount) { I ∧ Q }
```

Nội dung cần hiểu:

- **Tiền điều kiện** mô tả những giả định cần có trước thao tác. Thiết kế API cần xác định làm gì khi không đáp ứng: ném ngoại lệ, trả kết quả từ chối hay xử lý cách khác.
- **Hậu điều kiện** mô tả điều được bảo đảm sau khi thao tác **kết thúc bình thường**. Hợp đồng ngoại lệ có thể cần mô tả riêng.
- **Bất biến** mô tả một tính chất lâu dài của đối tượng, thường phải được bảo đảm ở các **điểm quan sát hợp lệ**: sau constructor, tại ranh giới các thao tác công khai hoặc lúc bỏ khóa đã dùng để bảo vệ invariant.

Không phải mọi trạng thái trung gian bên trong một thao tác đều cần thỏa một invariant ghép nhiều field, **nếu** trạng thái trung gian không thể bị quan sát bởi một luồng khác qua những đường truy cập được cho phép. Tuy nhiên, nếu có callback, phương thức bị override, `this` thoát khỏi constructor hoặc luồng khác quan sát mà không giữ lock, giả định “trung gian không ai thấy” có thể không còn đúng.

### 2.1. Invariant là thuộc tính trên trạng thái, không phải lời hứa của annotation

Ví dụ một lớp có thể đặt comment:

```java
// Invariant mong muốn: 0 <= used && used <= capacity.
final class QuotaDraft {
    private final int capacity;
    private int used;

    QuotaDraft(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity");
        }
        this.capacity = capacity;
    }

    boolean reserve(int amount) {
        if (amount <= 0 || amount > capacity - used) {
            return false;
        }
        used += amount;
        return true;
    }
}
```

Trong thực thi **tuần tự**, `used` ban đầu bằng 0; nếu mọi cập nhật chỉ qua `reserve` và giữ nguyên các điều kiện trên, invariant được duy trì. Nhưng `QuotaDraft` **không thread-safe**: hai luồng có thể cùng đọc cùng một giá trị `used`, cùng thông qua kiểm tra rồi cùng ghi. Comment về invariant không tạo ra một thao tác nguyên tử.

## 3. Ví dụ check-then-act: giữ invariant khi có nhiều luồng

Giả sử `capacity = 1`, `used = 0` và hai luồng cùng gọi `reserve(1)` trên một instance.

| Thời điểm giả định | Luồng A | Luồng B |
| --- | --- | --- |
| 1 | Đọc `used = 0`, tính còn 1 đơn vị | |
| 2 | | Đọc `used = 0`, tính còn 1 đơn vị |
| 3 | Cả hai điều kiện kiểm tra đều cho phép đặt chỗ | Cả hai điều kiện kiểm tra đều cho phép đặt chỗ |
| 4 | Ghi `used = 1` | |
| 5 | | Ghi `used = 1` từ phép tính trên giá trị cũ |

Kết quả có thể là **cả hai lần gọi đều trả `true`** dù chỉ có một đơn vị dung lượng. Ở lịch xen kẽ này, `used` cuối vẫn bằng 1, nên điều kiện `used <= capacity` **không đủ để phát hiện lỗi**: còn một hợp đồng nghiệp vụ quan trọng là mỗi lần đặt chỗ thành công tiêu thụ một đơn vị **khác nhau**. Đây là lỗi *lost update/check-then-act*, không chỉ là một giá trị field vượt cận.

Mã này cũng tạo truy cập cạnh tranh không được đồng bộ tới `used`, tức một **data race** theo điều kiện của Java Memory Model khi có các truy cập xung đột từ nhiều luồng mà không có quan hệ happens-before phù hợp.

### 3.1. Bảo vệ kiểm tra và cập nhật bằng cùng một lock

Một cách sửa là đặt toàn bộ chuỗi **kiểm tra → ghi** trong cùng vùng đồng bộ:

```java
public final class Quota {
    private final Object lock = new Object();
    private final int capacity;
    private int used; // Mọi đọc/ghi sau constructor đều giữ lock.

    public Quota(int capacity) {
        if (capacity < 0) {
            throw new IllegalArgumentException("capacity");
        }
        this.capacity = capacity;
        this.used = 0;
    }

    public boolean reserve(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        synchronized (lock) {
            if (amount > capacity - used) {
                return false;
            }
            used += amount;
            return true;
        }
    }

    public boolean release(int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount");
        }
        synchronized (lock) {
            if (amount > used) {
                return false;
            }
            used -= amount;
            return true;
        }
    }

    public int used() {
        synchronized (lock) {
            return used;
        }
    }

    public int available() {
        synchronized (lock) {
            return capacity - used;
        }
    }
}
```

Tính đúng đắn phụ thuộc vào các giả định rõ ràng:

1. `capacity >= 0` được kiểm tra khi tạo object, rồi `capacity` không thay đổi.
2. `used` bắt đầu bằng 0. Chỉ các phương thức quản lý hợp lệ mới sửa nó.
3. **Mọi** đọc/ghi `used` sau constructor đều giữ cùng monitor `lock`.
4. `reserve` chỉ cộng khi `amount <= capacity - used`; vì `0 <= used <= capacity`, phép cộng không vượt `capacity` và không tràn `int`. `release` chỉ trừ khi `amount <= used`.
5. Không xuất bản `this` trong constructor và không có đường không đồng bộ khác sửa `used`.

Hệ quả: hai lời gọi `reserve(1)` không thể cùng chấp nhận khi còn đúng một đơn vị. Tất cả thao tác dùng cùng lock nên có thể thiết lập một thứ tự tuyến tính phù hợp giữa các thao tác đặt/trả chỗ trên cùng instance.

**Lưu ý:** `Quota` là **mutable nhưng thread-safe** trong phạm vi hoạt động đã mô tả, **không phải immutable**. Đây là khác biệt cốt lõi giữa bất biến trạng thái và bất biến đối tượng.

### 3.2. Vì sao cần cùng một lock cho cả phép đọc?

Đây là một sửa đổi sai:

```java
// Ví dụ sai nếu used đang được các writer bảo vệ bằng lock.
int used() {
    return used; // Đọc không giữ lock, thiếu bảo đảm hiển thị.
}
```

Dù mọi writer dùng `synchronized(lock)`, một reader đọc không đồng bộ vẫn có thể tạo data race và quan sát trạng thái không nhất quán theo mô hình bộ nhớ Java. Quy ước “field được bảo vệ bởi lock” phải bao phủ **toàn bộ lối truy cập thích hợp**, không chỉ writer.

Ngoại lệ có thể tồn tại nếu thiết kế sử dụng thêm cơ chế đúng như `volatile`, atomic variable hoặc snapshot bất biến, nhưng phải chứng minh được mô hình hỗn hợp đó đúng. Không được tự ý bỏ lock trên getter chỉ vì “đọc không sửa”.

## 4. Annotation mô tả hợp đồng như thế nào?

Java có annotation trong ngôn ngữ, nhưng **không có sẵn trong Java SE một bộ annotation phổ quát** gồm `@Immutable`, `@ThreadSafe`, `@GuardedBy` với kiểm tra đồng bộ mặc định. Những tên này xuất hiện trong các thư viện/hệ phân tích khác nhau; package, retention và khả năng được công cụ hiểu **tùy bộ annotation và phiên bản analyzer**.

Ví dụ **minh họa cần dependency chứa `GuardedBy`**:

```java
// Pseudocode: cần import @GuardedBy từ thư viện phù hợp với analyzer.
final class AccountState {
    private final Object lock = new Object();

    @GuardedBy("lock")
    private int balance;

    int balance() {
        synchronized (lock) {
            return balance;
        }
    }

    void add(int amount) {
        synchronized (lock) {
            balance = Math.addExact(balance, amount);
        }
    }
}
```

Hợp đồng được đọc là: “các lối truy cập tới field `balance` phải được thực hiện khi giữ monitor `lock`”. `Math.addExact` chỉ kiểm soát tràn số, **không** thay lock. Mã minh họa cố ý không ràng buộc miền `amount`; nếu nghiệp vụ không cho phép số âm, cần kiểm tra riêng.

Annotation `@GuardedBy("lock")`:

- **Không tự khóa** monitor khi chương trình chạy.
- **Không ngăn mã bên ngoài gọi sai** nếu không có thiết kế API bảo vệ.
- Chỉ giúp công cụ phân tích **khi nó nhận ra annotation, hiểu biểu thức lock và mô hình hóa những đường truy cập liên quan**.
- Không thay thế kiểm thử, thiết kế trạng thái và chính sách đồng bộ đúng.

### 4.1. Các annotation/khái niệm thường gặp

| Annotation/khái niệm | Hợp đồng được kỳ vọng | Lưu ý khi sử dụng |
| --- | --- | --- |
| `@Immutable` | Trạng thái được công bố ra ngoài không đổi sau xây dựng | Tùy định nghĩa của thư viện; phải xét mutable fields, ownership và cách xuất bản |
| `@ThreadSafe` | API an toàn khi được gọi từ nhiều luồng theo hợp đồng công khai | Chỉ là cam kết; implementation phải thỏa thật |
| `@NotThreadSafe` | Không hứa hẹn an toàn khi truy cập đồng thời nếu caller không đồng bộ ngoài | Không có nghĩa mọi lệnh đều bị data race |
| `@GuardedBy("lock")` | Field/operation chỉ được dùng khi giữ lock đã chỉ ra | Công cụ phải phân giải đúng `lock` và hiểu `synchronized`/`Lock` |
| `@RequiresLock` / `@Holding` (tùy hệ) | Caller phải giữ lock trước khi gọi helper | Tên, cú pháp và khả năng kiểm tra không thống nhất |
| Hợp đồng `@Nullable`/`@NonNull` | Ràng buộc trạng thái null của tham số/return/field | Hỗ trợ và ngữ nghĩa phụ thuộc hệ annotation |

Đừng thêm một import theo suy đoán rồi giả định mọi công cụ sẽ hiểu. Chẳng hạn các gói annotation mang tên tương tự có thể đến từ hệ thống khác nhau; cần kiểm tra **dependency cụ thể, tài liệu rule và cách analyzer xử lý annotation** của dự án.

### 4.2. Comment, annotation, runtime check, static check: bốn tầng khác nhau

| Tầng | Ví dụ | Điều thực sự xảy ra |
| --- | --- | --- |
| **Comment/tài liệu** | `// Guarded by lock` | Người đọc thấy lời hứa, JVM không kiểm tra |
| **Annotation** | `@GuardedBy("lock")` | Metadata cho framework/công cụ đã được cấu hình; chưa tự bảo đảm runtime |
| **Runtime check** | `if (amount <= 0) throw ...` | Chương trình thực sự kiểm tra điều kiện khi chạy |
| **Static analysis** | Rule báo đọc `balance` ngoài `synchronized` | Cố chứng minh/kiểm tra trước khi chạy, theo mô hình và phạm vi rule |

Java `assert` có thể bị tắt khi chạy nếu không bật assertions; không dùng nó làm cơ chế duy nhất bảo vệ hợp đồng đầu vào không tin cậy hoặc điều kiện bắt buộc ở production.

## 5. Bất biến đối tượng (*immutability*) không chỉ là `final`

Một đối tượng immutable hợp lý không cho phép **trạng thái quan sát được thay đổi** sau khi xây dựng. Điều này đơn giản hóa phân tích alias và chia sẻ giữa các luồng: nếu một object thực sự không đổi, các reader có thể đọc nó mà không cần khóa để chống ghi vào **chính trạng thái đó**, với điều kiện object được xây dựng và công bố đúng.

### 5.1. Bẫy: tham chiếu `final` tới collection mutable

```java
import java.util.List;

final class UnsafeTags {
    private final List<String> tags;

    UnsafeTags(List<String> tags) {
        this.tags = tags;
    }

    List<String> tags() {
        return tags;
    }
}
```

Field `tags` là `final`, nhưng:

1. Caller giữ tham chiếu tới list đã truyền vào và có thể sửa list sau constructor.
2. Method `tags()` trả trực tiếp cùng object; caller có thể gọi `add`/`clear` nếu list cho phép.
3. Do đó trạng thái quan sát được của `UnsafeTags` có thể thay đổi. **`final` cố định tham chiếu, không làm object được tham chiếu thành immutable.**

### 5.2. Một cách xây lớp bất biến với dữ liệu phù hợp

```java
import java.util.List;
import java.util.Objects;

public final class ImmutablePolicy {
    private final int limit;
    private final List<String> labels;

    public ImmutablePolicy(int limit, List<String> labels) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit");
        }
        this.limit = limit;
        this.labels = List.copyOf(Objects.requireNonNull(labels));
    }

    public int limit() {
        return limit;
    }

    public List<String> labels() {
        return labels;
    }
}
```

Với Java 10+ và `List<String>`:

- `limit` là primitive `final`.
- `List.copyOf` tạo ra **list không cho phép sửa qua API list** và không phản ánh các thay đổi cấu trúc của list nguồn. Nó từ chối phần tử `null`.
- Các phần tử `String` tự chúng là immutable, nên không có object mutable ẩn bên dưới cần sao chép sâu trong ví dụ này.
- Lớp là `final` để không có subclass ghi đè method theo cách phá hợp đồng; constructor không công bố `this` ra ngoài trước khi hoàn tất.

Không được suy rộng rằng `List.copyOf` **sao chép sâu mọi phần tử**: nếu collection chứa object mutable, việc thay đổi trạng thái của phần tử đó vẫn có thể được quan sát. Với array, `Date`, `ByteBuffer` hoặc các object mutable khác, cần **defensive copy** lúc nhận và lúc trả, hoặc thiết kế ownership/immutable representation phù hợp.

### 5.3. Immutability, confinement và synchronization

| Kiểu đối tượng | Ai có thể ghi? | Cách duy trì an toàn |
| --- | --- | --- |
| Immutable, xây đúng | Không có thao tác ghi trạng thái quan sát được sau dựng | Được chia sẻ đọc rộng rãi, không cần lock để bảo vệ trạng thái không đổi |
| Mutable nhưng **thread-confined** | Chỉ một luồng có quyền truy cập trong suốt vòng đời liên quan | Có thể không cần lock nếu confinement thật sự được duy trì |
| Mutable và chia sẻ | Nhiều luồng có thể truy cập | Dùng đồng bộ, atomic variables, thiết kế lock-free đúng, hoặc ownership transfer phù hợp |
| Mutable chia sẻ không đồng bộ đúng | Nhiều luồng đọc/ghi thiếu happens-before | Có nguy cơ data race và invariant sai |

**Không phải cứ `@Immutable` là JVM biến object thành immutable.** Annotation chỉ hữu ích nếu code giữ đúng thiết kế, công cụ nhận diện nó và hợp đồng được áp dụng nhất quán.

## 6. Quyền truy cập: ba tầng cần phân biệt

Từ “quyền truy cập” trong hợp đồng có thể nói đến **visibility của Java**, **quyền đọc/ghi trạng thái theo mô hình phân tích**, hoặc **quyền truy cập nghiệp vụ của người dùng**. Đây là ba bài toán riêng.

### 6.1. Modifier của Java quyết định nơi nào được gọi/truy cập

| Modifier | Phạm vi truy cập ngôn ngữ Java (mô tả cơ bản) |
| --- | --- |
| `private` | Trong lớp/phạm vi nest được Java cho phép |
| Không ghi modifier (*package-private*) | Các lớp cùng package |
| `protected` | Cùng package và các trường hợp truy cập hợp lệ từ subclass |
| `public` | Các lớp được phép nhìn thấy kiểu/API theo module, package và các giới hạn liên quan |

Modifier giúp **đóng gói** trạng thái: field `private` ngăn caller thường tự ghi `used`, buộc tương tác qua API bảo vệ invariant. Nhưng `private` **không đồng nghĩa chỉ một thread được dùng**. Nhiều thread vẫn có thể gọi method `public` trên cùng instance.

Java module system, reflection, serialization/framework, native code và các quyền module/runtime có thể tác động đến bề mặt truy cập thực tế. Không nên xem một modifier là toàn bộ chính sách bảo mật ứng dụng.

### 6.2. Quyền đọc/ghi trong mô hình ownership

Một số phương pháp phân tích tĩnh hoặc logic chương trình sử dụng ý tưởng **ownership/permission**:

- Một tham chiếu có **quyền đọc** một vùng nhớ nhưng không có quyền ghi thông qua nó.
- Quyền **ghi độc quyền** cho một vùng nhớ cho phép chứng minh không có writer khác đồng thời sửa vùng đó theo mô hình.
- Việc **chuyển quyền sở hữu** (*ownership transfer*) thay đổi thành phần nào được phép đọc/ghi và có thể loại bớt khả năng alias nguy hiểm.
- Một **lock permission** hoặc hợp đồng guard quy định rằng thao tác chỉ hợp lệ khi một lock đã được giữ.

Đây là các khái niệm của mô hình phân tích/hợp đồng, **không phải một cơ chế permission chung được JVM tự áp dụng cho mọi tham chiếu Java**. Java không cung cấp sẵn một hệ kiểu borrow checker như Rust. Một thư viện/analyzer cụ thể có thể hỗ trợ annotation hoặc quy tắc ownership riêng.

**Đọc và ghi không tương đương:** nhiều reader có thể đồng thời quan sát dữ liệu immutable; còn một writer trên trạng thái mutable có thể đòi hỏi độc quyền hoặc đồng bộ đúng với reader.

### 6.3. Quyền gọi API không phải quyền của người dùng cuối

Ví dụ method Java:

```java
public void refund(String orderId) {
    // ...
}
```

Method là `public` chỉ có nghĩa là **mã Java có thể gọi theo luật visibility**, không có nghĩa **người dùng cuối đã được ủy quyền hoàn tiền**. Phân quyền nghiệp vụ (*authorization*, RBAC/ABAC, kiểm tra principal/role/ownership) cần thực hiện riêng trong hệ thống. Một annotation tài liệu về permission cũng không tự là cơ chế bảo mật nếu không có enforcement thật.

Khi phân tích nguy cơ bảo mật, phải xem cả **đường gọi có đạt tới API nhạy cảm không** và **guard ủy quyền đã được thực hiện trên mọi đường phù hợp không**. Không thay thế kiểm tra authorization bằng `synchronized`, `private` hay `@GuardedBy`.

## 7. Đồng bộ trong Java và thông tin mà analyzer cần biết

### 7.1. `synchronized` tạo ranh giới loại trừ và happens-before

`synchronized(lock)` sử dụng **monitor của đúng object `lock`**. Với những thread tuân thủ cùng monitor:

- Tại một thời điểm, chỉ một thread giữ monitor đó.
- **Unlock** một monitor có quan hệ **happens-before** với một lần **lock tiếp theo trên cùng monitor** theo Java Memory Model.
- Đọc/ghi dưới đúng lock có thể được sắp xếp để bảo toàn invariant ghép nhiều field, nếu tất cả lối truy cập liên quan đều tuân thủ giao thức.

`synchronized` trên **hai object lock khác nhau** không tạo cùng một vùng bảo vệ chỉ vì cả hai lệnh đều dùng từ khóa `synchronized`. Analyzer phải xác định đúng **lock identity** và alias của biểu thức lock.

### 7.2. `volatile` bảo đảm điều gì và không bảo đảm điều gì?

`volatile` hỗ trợ tính hiển thị và thứ tự bộ nhớ: một lần ghi vào volatile field có quan hệ happens-before với lần đọc tiếp theo của cùng field theo quy tắc JMM. Nhưng phép tăng dùng đọc–tính–ghi vẫn không phải một thao tác nguyên tử tổng thể:

```java
final class UnsafeVolatileCounter {
    private volatile int count;

    void increment() {
        count++; // Đọc, cộng, ghi: có thể mất cập nhật.
    }

    int get() {
        return count;
    }
}
```

Hai thread có thể cùng đọc `count=0` rồi cùng ghi `count=1`, dù field là volatile. Nếu mục tiêu chỉ là một bộ đếm đơn, `AtomicInteger.incrementAndGet()` cung cấp thao tác tăng nguyên tử phù hợp hơn, nhưng **vẫn có wraparound `int`**; cần thêm chính sách nếu ứng dụng không được phép tràn.

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger count = new AtomicInteger();

    int incrementAndGet() {
        return count.incrementAndGet();
    }
}
```

Một tập nhiều field với invariant liên hệ (ví dụ `used <= capacity`, hoặc `debit + credit` cần nhất quán) có thể đòi hỏi **giao thức phối hợp** chung thay vì chỉ thay từng field bằng một atomic variable.

### 7.3. Dùng `ReentrantLock` phải mở khóa đúng

Nếu chọn API `Lock` thay cho monitor, ví dụ hợp lệ:

```java
import java.util.concurrent.locks.ReentrantLock;

final class LockCounter {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    int incrementAndGet() {
        lock.lock();
        try {
            value = Math.addExact(value, 1);
            return value;
        } finally {
            lock.unlock();
        }
    }

    int get() {
        lock.lock();
        try {
            return value;
        } finally {
            lock.unlock();
        }
    }
}
```

Khối `finally` bảo đảm mở lock sau khi phần thân hoàn tất hoặc ném ngoại lệ, miễn việc khóa đã thành công và luồng không bị hủy theo cơ chế ngoài mô hình. Một rule kiểm tra thiếu `unlock` cần phân biệt đường thành công và đường ném ngoại lệ; một rule kiểm tra `@GuardedBy` cần biết tool có hiểu `ReentrantLock` ngoài `synchronized` hay không.

**Cần phân biệt:** `Math.addExact` có thể ném `ArithmeticException` nếu tràn, nhưng nhờ `finally` lock vẫn được mở. Đây là một ví dụ về hợp đồng ngoại lệ và đồng bộ phải cùng được xét.

## 8. Bất biến nhiều field và snapshot nhất quán

Giả sử có hai field cùng mô tả một trạng thái:

```java
final class Position {
    private final Object lock = new Object();
    private int x;
    private int y;

    void move(int newX, int newY) {
        synchronized (lock) {
            x = newX;
            y = newY;
        }
    }

    int[] snapshot() {
        synchronized (lock) {
            return new int[] {x, y};
        }
    }
}
```

Nếu `move` được thiết kế để cập nhật cặp tọa độ thành một đơn vị trạng thái, `snapshot` phải lấy **cả hai giá trị trong cùng vùng đồng bộ**. Hai getter riêng biệt, dù mỗi getter tự giữ lock, vẫn có thể cho cặp `x` và `y` thuộc **hai thời điểm khác nhau** khi caller gọi lần lượt:

```text
Thread A: readX() -> x ở thời điểm 1
Thread B: move(...) -> cập nhật cả hai
Thread A: readY() -> y ở thời điểm 2
```

Không nhất thiết có data race trong ví dụ getter có khóa, nhưng kết quả ghép từ hai lời gọi **không phải một snapshot nguyên tử**. Static analyzer muốn kiểm tra invariant xuyên nhiều field cần hiểu ranh giới thao tác và hợp đồng quan sát, không chỉ xác định rằng “mọi field đều có lock”.

### 8.1. Khóa nhiều đối tượng và deadlock

Nếu một thao tác chuyển tiền cần giữ lock của hai tài khoản, thứ tự khóa khác nhau ở hai luồng có thể tạo **deadlock**:

```text
Thread A giữ lock(A), chờ lock(B)
Thread B giữ lock(B), chờ lock(A)
```

Một hợp đồng hữu ích có thể quy định **thứ tự khóa toàn cục** (*lock ordering*) và cấm giành khóa theo thứ tự ngược. Các cách khác gồm thiết kế giảm chia sẻ trạng thái, lock duy nhất cho thao tác tổng, hoặc giao thức `tryLock` xử lý thất bại cẩn thận.

Ngay cả khi mọi field có `@GuardedBy` đúng, annotation đó **không tự chứng minh không deadlock**. Mỗi rule phân tích những thuộc tính riêng: data race, lock ordering, deadlock, resource management và khả năng thực thi là các bài toán khác nhau.

## 9. Lúc nào static analyzer có thể kiểm tra hợp đồng?

Một số quy tắc hoạt động chủ yếu từ **cấu trúc mã**: method có đi vào `synchronized`, có đọc field ngoài lock, có gán lại một field đáng lẽ immutable, có trả reference tới collection mutable hay không.

Những quy tắc khác cần **luồng dữ liệu** và **phân tích liên phương thức**:

- **Nullness:** các đường vào method có bảo đảm tham số khác null trước dereference?
- **Object invariant:** các đường update có bảo toàn `0 <= used <= capacity`? Có overflow của số nguyên Java?
- **Ownership/alias:** một tham chiếu có thể thoát khỏi lớp/constructor không? Có writer khác qua alias?
- **Lockset:** mỗi chỗ đọc/ghi một field có đúng lock được giữ không?
- **Taint/authorization:** dữ liệu nhạy cảm có đi qua đường không được phép tới sink không? Authorization guard có thống trị sink không?
- **Call graph:** với lời gọi ảo, có implementation nào không tuân thủ hợp đồng?

Để xác định “mọi đường đều tuân thủ hợp đồng”, một analyzer phải giải bài toán trên **phạm vi và mô hình** mà nó hỗ trợ. Annotation không bảo đảm bộ phân tích đã kiểm tra toàn bộ thread interleavings hoặc tất cả các đích gọi.

### 9.1. Bảng minh họa cảnh báo và bằng chứng

| Cảnh báo giả định | Điểm cần kiểm tra | Khi nào có thể là lỗi thật? | Khi nào có thể là false positive? |
| --- | --- | --- | --- |
| `Access to guarded field outside lock` | Trường nào, lock nào, lối đọc/ghi nào, đường gọi nào | Có đường thật đọc/ghi thiếu lock theo giao thức | Tool không nhận ra lock đã được giữ bởi caller hoặc alias cùng lock |
| `Mutable state exposed` | Getter có trả thẳng collection/array mutable không | Caller sửa được representation phá invariant | Đối tượng trả về thật sự immutable hoặc ownership độc quyền được chứng minh |
| `Unsafe publication` | Object có thoát khi chưa dựng xong hoặc được truyền giữa thread thế nào | Có thể quan sát trạng thái xây dựng chưa hoàn tất | Analyzer giả định escape tại một API thực tế không giữ reference |
| `Race on field` | Các truy cập xung đột, happens-before, đối tượng và thread identity | Hai thread có thể truy cập đồng thời mà thiếu đồng bộ đúng | Field thực tế thread-confined nhưng tool trộn nhiều context |
| `Possible invariant violation` | Các phép ghi, guard, integer overflow, call side effects | Có đầu vào/lịch chạy làm invariant sai | Miền số học, alias hoặc summary quá thô làm xuất hiện trạng thái giả |

Một cảnh báo false positive chỉ có thể được kết luận sau khi **chứng minh đường mà tool nghi ngờ là bất khả thi trong phạm vi liên quan**. Đừng suppress chỉ vì field có annotation “trông đúng”.

### 9.2. Những nguyên nhân gây false negative

Một analyzer có thể bỏ sót vi phạm nếu:

- Tưởng rằng `@ThreadSafe` hoặc `@Immutable` **đã được thực thi**, không kiểm tra implementation.
- Tin vào `@GuardedBy` nhưng bỏ qua một đường truy cập qua reflection, callback, method khác hoặc thư viện.
- Không thấy một implementation của interface trong call graph.
- Dùng summary sai cho callee có side effect hoặc có thể làm rò rỉ `this`.
- Coi `volatile++` là một phép tăng nguyên tử hoặc quên một điều kiện overflow/ngoại lệ của Java.
- Chỉ phân tích một thread, bỏ qua tương tác liên thread khi rule cần xét concurrency.

Một mô hình bảo thủ thường đánh đổi bằng cảnh báo thừa; ngược lại, một giả định quá lạc quan về annotation hoặc thiếu đích gọi có thể làm mất đường lỗi thật.

## 10. Tình huống thực hành: đánh giá một cảnh báo về lock

Giả sử trong pull request có đoạn sau:

```java
final class Metrics {
    private final Object lock = new Object();
    private int hits;

    void record() {
        synchronized (lock) {
            hits++;
        }
    }

    int count() {
        return hits; // Đọc không giữ lock.
    }
}
```

Một công cụ phân tích báo `hits` có thể bị truy cập không đúng giao thức. Quy trình điều tra:

1. **Xác định dữ liệu dùng chung.** `hits` có thể được truy cập từ nhiều luồng trên cùng một instance không?
2. **Tìm các đường ghi.** `record()` ghi trong `synchronized(lock)`.
3. **Tìm các đường đọc.** `count()` đọc `hits` không giữ lock và không có cơ chế `volatile`/atomic bổ sung.
4. **Kiểm tra giả định mô hình.** Nếu `Metrics` có thể chia sẻ giữa thread, có truy cập xung đột không có happens-before phù hợp.
5. **Đánh giá:** trong mô hình dùng chung đối tượng, cảnh báo có căn cứ; sửa `count()` bằng đọc dưới cùng lock hoặc thiết kế atomic phù hợp. Nếu instance thực sự luôn thread-confined, cần bằng chứng confinement chứ không chỉ lời nói.

Phiên bản getter được sửa:

```java
int count() {
    synchronized (lock) {
        return hits;
    }
}
```

Những điều vẫn cần xem xét:

- `hits++` có thể **tràn `int`**, và nếu đó là vấn đề nghiệp vụ thì cần chính sách số học; lock không ngăn overflow.
- Nếu bất kỳ code nào khác ghi `hits` ngoài lock, hợp đồng vẫn bị vi phạm.
- Nếu đổi sang `AtomicInteger`, phải sửa nhất quán mọi lối truy cập, không trộn field thường và atomic object tùy tiện.
- Nếu công cụ không phân tích lệnh `synchronized` bên ngoài callee hoặc không hiểu alias của lock, cần kiểm tra nguồn gốc cảnh báo trước khi kết luận.

## 11. Kiểm thử bổ sung cho hợp đồng trạng thái

Ví dụ JUnit 5 cho `Quota` (một phần kiểm thử tuần tự, một phần kiểm thử concurrency):

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class QuotaTest {
    @Test
    void preservesCapacityInvariant() {
        Quota quota = new Quota(2);
        assertTrue(quota.reserve(1));
        assertTrue(quota.reserve(1));
        assertFalse(quota.reserve(1));
        assertEquals(2, quota.used());
        assertEquals(0, quota.available());
        assertTrue(quota.release(1));
        assertEquals(1, quota.used());
    }

    @Test
    void atMostOneConcurrentReservationSucceeds() throws Exception {
        Quota quota = new Quota(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);
        CountDownLatch start = new CountDownLatch(1);
        try {
            Callable<Boolean> task = () -> {
                start.await();
                return quota.reserve(1);
            };
            Future<Boolean> one = pool.submit(task);
            Future<Boolean> two = pool.submit(task);
            start.countDown();
            int successes = (one.get() ? 1 : 0) + (two.get() ? 1 : 0);
            assertEquals(1, successes);
            assertEquals(1, quota.used());
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Test đa luồng giúp phát hiện một số lỗi nhưng **không liệt kê mọi interleaving của scheduler**. Nó không tự chứng minh lớp thread-safe. Để củng cố kết luận, cần xét invariant, giao thức lock, các trường hợp ngoại lệ và tất cả lối truy cập; có thể bổ sung stress test, công cụ phát hiện race hoặc kiểm chứng mô hình theo tính chất cần kiểm tra.

Trong bản bài học này, các đoạn code là ví dụ để người học tự chạy; **chưa chạy build, test hoặc Content QA** ở bước soạn tài liệu.

## 12. Quy trình đưa hợp đồng vào dự án Java

1. **Viết invariant có thể kiểm tra được.** Ví dụ `0 <= used <= capacity`, không chỉ ghi “dữ liệu luôn hợp lệ”.
2. **Chỉ định ranh giới API.** Method nào thay đổi trạng thái, method nào chỉ đọc, điều kiện đầu vào và ngoại lệ gì được phép?
3. **Xác định ownership và khả năng escape.** Object mutable có thể bị caller giữ alias hoặc chia sẻ sang thread khác không?
4. **Chọn chiến lược trạng thái.** Immutable snapshot, thread confinement, một monitor, `ReentrantLock`, atomic variable hoặc cấu trúc concurrent phù hợp.
5. **Gắn hợp đồng vào code.** Dùng modifier, constructor validation, defensive copy, comment và annotation được analyzer hỗ trợ; không gắn annotation chỉ để tắt warning.
6. **Kiểm tra toàn bộ truy cập.** Đọc, ghi, iterator, callback, getter, các method kế thừa và lối gọi liên phương thức có tuân thủ cùng giao thức không?
7. **Kiểm tra hợp đồng dưới ngoại lệ.** Nếu method ném giữa chừng, invariant có bị bỏ lại trong trạng thái quan sát được không? `Lock` có được mở trong `finally` không?
8. **Đối chiếu trong IDE/build/CI.** Ghi rule ID, phân tích source hay bytecode, classpath, phiên bản annotation và công cụ, phạm vi được quét.
9. **Triage cảnh báo bằng đường đi khả thi.** Xem CFG, side effect, alias, call graph và lock identity; phân biệt nguy cơ thật với xấp xỉ không đủ chính xác.
10. **Duy trì hợp đồng khi refactor.** Khi đổi collection, public API, implementation class, locking hoặc dependency, chạy lại các rule và cập nhật tài liệu/annotation.

### Checklist code review

| Câu hỏi | Tín hiệu tốt |
| --- | --- |
| Invariant có được phát biểu đủ cụ thể không? | Có điều kiện rõ ràng và test biên/kiểm tra phù hợp |
| Có đường thay đổi trạng thái mà bỏ qua guard không? | Không; mọi write được kiểm soát |
| Field mutable có bị lộ qua getter không? | Không, hoặc có ownership/defensive copy rõ |
| Có cùng lock bảo vệ mọi truy cập cần thiết không? | Có, kể cả getter và đường ngoại lệ |
| `volatile` có đang bị dùng thay nguyên tử hóa sai không? | Không; check-then-act được bảo vệ |
| Annotation có được analyzer hiểu và thực thi kiểm tra không? | Có bằng chứng trong cấu hình/tooling, không chỉ tồn tại ở source |
| Có tương tác nhiều lock? | Có quy tắc lock ordering hoặc giao thức tránh deadlock |
| Cảnh báo bị suppress đã có phản chứng? | Có ghi nhận đường đi và phạm vi chứng minh |

## 13. Tự kiểm tra

**Câu 1.** Bất biến `0 <= used <= capacity` có đồng nghĩa `QuotaDraft` thread-safe không?

**Đáp án:** Không. Dù invariant được duy trì khi chạy tuần tự, hai thread có thể cùng thông qua kiểm tra và cùng trả `true` với cùng dung lượng còn lại nếu chuỗi kiểm tra–ghi không nguyên tử.

**Câu 2.** `private final List<String> tags` có luôn bảo đảm immutable không?

**Đáp án:** Không. `final` chỉ ngăn gán lại tham chiếu field. Nếu list mutable và bị lộ hoặc còn alias bên ngoài, nội dung của nó vẫn có thể thay đổi.

**Câu 3.** `@GuardedBy("lock")` có tự thêm `synchronized(lock)` khi JVM thực thi không?

**Đáp án:** Không. Đó là metadata/hợp đồng để con người hoặc công cụ hỗ trợ kiểm tra. Code cần thực sự dùng lock.

**Câu 4.** Vì sao chỉ khóa `reserve` mà bỏ khóa `used()` có thể sai?

**Đáp án:** Đọc ngoài monitor không tuân thủ cùng giao thức với ghi, có thể tạo data race và thiếu bảo đảm hiển thị. Đúng lock phải được dùng trên mọi truy cập liên quan, trừ khi có thiết kế tương đương được chứng minh.

**Câu 5.** Một phương thức `public void refund(...)` có tự bảo đảm người dùng đã được cấp quyền hoàn tiền không?

**Đáp án:** Không. `public` là visibility ở mức Java; authorization nghiệp vụ phải được kiểm tra bằng cơ chế phù hợp ở hệ thống.

**Câu 6.** Vì sao `volatile int count; count++;` có thể mất cập nhật?

**Đáp án:** Phép tăng gồm đọc–cộng–ghi, không phải một thao tác nguyên tử. `volatile` hỗ trợ hiển thị/thứ tự nhưng không làm cả chuỗi thành atomic; có thể dùng khóa hoặc `AtomicInteger` theo yêu cầu.

**Câu 7.** Hai getter đều `synchronized` riêng lẻ có luôn cho snapshot nguyên tử của hai field không?

**Đáp án:** Không. Caller gọi getter thứ nhất rồi getter thứ hai có thể bị một writer xen giữa. Cần chụp cả hai giá trị trong một vùng đồng bộ chung nếu yêu cầu một snapshot nhất quán.

**Câu 8.** Hai method đều `synchronized` nhưng khóa trên **hai object khác nhau** có tạo chung mutual exclusion không?

**Đáp án:** Không. Phải giữ cùng monitor hoặc dùng một giao thức đồng bộ đúng khác. Analyzer cần nhận diện lock identity, không chỉ tìm từ khóa `synchronized`.

**Câu 9.** Static analyzer báo một field được đọc ngoài lock. Điều gì có thể làm cảnh báo đó là false positive?

**Đáp án:** Công cụ có thể không biết caller đã giữ đúng monitor, nhầm alias của lock hoặc bỏ qua bằng chứng thread confinement. Cần chứng minh những điều đó trên mọi đường liên quan; annotation một mình không đủ.

**Câu 10.** Vì sao sửa mọi truy cập một field bằng `AtomicInteger` chưa chắc duy trì bất biến liên quan **hai** field?

**Đáp án:** Atomic operation của từng field không tự tạo một transaction cập nhật **cả cặp**. Invariant liên quan nhiều field cần một giao thức điều phối hoặc snapshot phù hợp.

## Ghi nhớ

- **Invariant** là tính chất phải được duy trì ở những ranh giới đã quy định; **immutable** nghĩa là trạng thái quan sát được không đổi sau xây dựng. Một đối tượng mutable vẫn có thể thread-safe.
- **Đóng gói và quyền truy cập** giới hạn đường sửa dữ liệu nhưng không thay thế authorization hoặc synchronization.
- **`@Immutable`, `@ThreadSafe`, `@GuardedBy` là cam kết cho công cụ/hệ sinh thái**, không tự khóa, tự copy hay tự xác minh code trong Java SE.
- **Đúng lock phải bảo vệ toàn bộ giao thức**, kể cả kiểm tra–ghi, đọc và các đường ngoại lệ. `volatile` không biến `x++` thành atomic.
- Trong phân tích tĩnh Java, luôn liên hệ **invariant → quyền truy cập/ownership → alias và lock identity → đường gọi/CFG → cảnh báo**, rồi xác minh bằng mô hình và bằng chứng thực thi trước khi sửa hoặc suppress.
