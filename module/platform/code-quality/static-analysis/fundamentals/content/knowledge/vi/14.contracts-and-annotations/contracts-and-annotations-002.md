# Biểu diễn khả năng null ở tham số, trường và giá trị trả về

Trong chương **Hợp đồng và annotation** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**, một câu hỏi rất thực tế khi kiểm tra mã Java là: **một tham chiếu có thể nhận giá trị `null` ở vị trí nào, và làm sao diễn đạt thông tin ấy để cả con người lẫn công cụ phân tích tĩnh hiểu thống nhất?**

Không phải mọi phép dereference đều nguy hiểm. Nếu một giá trị chắc chắn khác `null`, gọi `length()`, `toString()` hoặc đọc field có thể an toàn về *nullness*. Ngược lại, một tham số, field hay giá trị trả về có thể `null` cần được xử lý theo hợp đồng. Các **annotation nullability** như `@Nullable` hoặc `@NonNull`/`@NotNull` (tùy hệ sinh thái) biểu diễn một phần hợp đồng ấy; **phân tích luồng dữ liệu** kiểm tra cách chương trình thực sự sử dụng các giá trị.

Bài học đặt chủ đề trong mục tiêu rộng hơn của mô-đun: hiểu phân tích tĩnh mã nguồn và bytecode, luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi/bảo mật, đọc cảnh báo, phân biệt *false positive* và đưa phân tích Java vào IDE, build, CI. Trọng tâm là **khả năng null ở ba vị trí giao diện quan trọng: tham số, field và giá trị trả về**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **“có thể null”**, **“được yêu cầu non-null”**, **“đã được chứng minh non-null tại một điểm”** và **“không biết hợp đồng”**.
2. Đọc annotation nullability trên **tham số**, **field** và **giá trị trả về** của phương thức Java; xác định nghĩa vụ của bên gọi (*caller*) và bên được gọi (*callee*).
3. Biết **Java không áp dụng một chuẩn annotation nullness phổ quát** mà tự động cưỡng chế mọi chương trình; cách xử lý phụ thuộc framework/công cụ.
4. Hiểu **type-use annotations**, phạm vi mặc định kiểu `@NullMarked`, generic và cách diễn giải type argument.
5. Phân biệt **hợp đồng đã khai báo** với **kiến thức suy ra bằng CFG/data flow**.
6. Lý giải những vấn đề về khởi tạo field, aliasing, mutable state, override và kế thừa.
7. Viết ví dụ Java có kiểm tra null đúng nơi, nhận diện cảnh báo sai hoặc tình huống bị bỏ sót, và tổ chức nullness checks trong IDE/build/CI.

## 2. Vì sao `null` cần một hợp đồng?

Java cho phép nhiều biến kiểu tham chiếu nhận `null`. Nhưng nhìn vào kiểu cơ bản `String` không thể kết luận tại runtime giá trị luôn khác `null`:

~~~java
String name = findName();
System.out.println(name.length());
~~~

Nếu `findName()` trả `null`, câu lệnh thứ hai ném `NullPointerException`. Câu hỏi cần trả lời không chỉ là “biến kiểu gì?” mà còn là:

- **Nguồn gốc giá trị:** `findName()` có thể trả `null` không?
- **Hợp đồng API:** tài liệu và annotation của `findName()` cho phép kết quả `null` hay không?
- **Đường điều khiển:** đã có nhánh `if (name != null)` trên mọi đường đến phép dereference chưa?
- **Thay đổi trạng thái:** biến/field có thể bị thay đổi giữa lần kiểm tra và lần dùng không?
- **Độ tin cậy:** hợp đồng từ code bên ngoài có đúng và được công cụ nhận diện không?

Phân tích tĩnh có thể trả lời một phần nhờ **nullness analysis**, thường kết hợp annotation với CFG, phương trình luồng dữ liệu, điều kiện nhánh và summary liên phương thức.

### 2.1. Giá trị `null` khác trạng thái phân tích “không biết”

Trong chương trình chạy thật, một tham chiếu ở một thời điểm cụ thể có thể là `null` hoặc một tham chiếu đến đối tượng. Bộ phân tích tĩnh thường dùng một miền trừu tượng:

| Trạng thái trừu tượng | Ý nghĩa |
|---|---|
| `NULL` | Chắc chắn là `null` trên mọi trạng thái được biểu diễn |
| `NON_NULL` | Chắc chắn là tham chiếu khác `null` |
| `MAYBE_NULL` / `UNKNOWN` | Có thể `null` hoặc không; chưa loại được khả năng nào |
| `BOTTOM` / `UNREACHABLE` | Không có trạng thái thực thi khả thi tại vị trí đó trong mô hình |

**`MAYBE_NULL` không đồng nghĩa một lần chạy sẽ nhận `null`**, và **`BOTTOM` không phải giá trị Java `null`**. Đây là các trạng thái của phân tích.

Một phép join tại nơi hai nhánh CFG gặp nhau có thể cho:

\[
NON\_NULL \sqcup NULL = MAYBE\_NULL
\]

Nếu trên cạnh điều kiện `x != null`, công cụ có thể lọc trạng thái trừu tượng thành `NON_NULL`. Annotation cung cấp **hợp đồng ban đầu**, còn dữ kiện theo nhánh có thể thay đổi kiến thức **tại từng điểm**.

## 3. Phân biệt bốn kiểu phát biểu dễ bị nhầm

| Phát biểu | Ví dụ | Điều nó nói | Điều nó không tự chứng minh |
|---|---|---|---|
| **Giá trị được phép null** | `@Nullable String name` | Hợp đồng cho phép/đòi caller tính đến `null` | Giá trị sẽ luôn là `null` |
| **Giá trị được yêu cầu non-null** | `@NonNull String name` theo framework | Bên cung cấp cam kết non-null; bên gọi phải thỏa precondition tương ứng | Java runtime tự động kiểm tra mọi nơi |
| **Đã chứng minh non-null ở đây** | `if (name != null) use(name);` | Trên đường tới phép dùng, guard loại khả năng null theo giả định | Mọi lần dùng ở vị trí khác đều an toàn |
| **Không ghi annotation** | `String name` | Phụ thuộc mặc định nullness của scope, tool và thư viện | Mặc nhiên là `@Nullable` hoặc mặc nhiên là `@NonNull` trong mọi dự án |

**Không annotation** đặc biệt quan trọng. Trong một package có chính sách non-null mặc định, kiểu tham chiếu không gắn nhãn có thể được hiểu là **non-null**. Trong một API chưa khai báo chính sách, công cụ có thể xem nó là **không xác định** hoặc dùng heuristic. Không được diễn giải nhất quán khi chưa biết bộ annotation và phạm vi áp dụng.

## 4. Ba vị trí hợp đồng: tham số, field và return

Xét mô tả API lý tưởng hóa:

~~~java
@NonNull String greet(@Nullable String nickname);
~~~

Ở đây tên annotation là **minh họa**; để biên dịch thật phải dùng bộ annotation cụ thể có trên classpath. Theo quy ước nullness phổ biến:

- `@Nullable` ở **tham số**: caller **được phép truyền `null`**; callee phải xử lý nếu dereference tham số.
- `@NonNull` ở **giá trị trả về**: callee cam kết **mọi lần trả bình thường** cho kết quả khác `null`; caller có thể dựa vào cam kết nếu công cụ và runtime contract được tin cậy.
- Annotation ở **field**: mô tả những giá trị field được phép chứa trong trạng thái đối tượng liên quan; nếu field có thể null, mọi lần đọc cần xử lý phù hợp.

~~~mermaid
flowchart LR
    A["Caller: cung cấp argument"] --> P["Callee parameter contract"]
    P --> B["Phân tích body/CFG"]
    B --> R["Return contract"]
    R --> C["Caller: nhận result"]
    B --> H["Field/heap writes"]
    H --> O["Các bên quan sát object"]
~~~

Hợp đồng là **hai chiều trách nhiệm**: caller phải thỏa **precondition** của callee; callee phải thỏa **postcondition** đã hứa. Field còn có trách nhiệm duy trì **invariant trạng thái** của đối tượng.

## 5. Annotation nullness trong Java: không phải một tên thống nhất

Java hỗ trợ cơ chế annotation, nhưng **ngôn ngữ và compiler Java chuẩn không tự buộc mọi `@Nullable` hoặc `@NonNull` theo một hệ ngữ nghĩa phổ quát**. Các dự án và công cụ sử dụng những bộ annotation khác nhau.

| Hệ sinh thái / ví dụ tên annotation | Cách dùng liên quan | Điểm cần kiểm tra |
|---|---|---|
| **JSpecify**: `org.jspecify.annotations.Nullable`, `NullMarked` | Đặc tả nullness của *type uses*, bao gồm mặc định trong scope | Tool có hiểu JSpecify và semantic version sử dụng không? |
| **Checker Framework**: `@Nullable`, `@NonNull` theo qualifier riêng | Type checker với quy tắc nullness, data flow, qualifier polymorphism | Annotation và checker tương ứng có được cấu hình không? |
| **JetBrains annotations**: `@Nullable`, `@NotNull` | IDE inspections và hỗ trợ xác định hợp đồng | Version, vị trí áp dụng, phạm vi IDE/build |
| **AndroidX annotations**: `@Nullable`, `@NonNull` | API Android và phân tích lint/IDE | Chính sách dự án và tool có đọc không? |
| **Một số bộ `javax.annotation` / `jakarta.annotation` hoặc annotation cũ** | Thường xuất hiện ở mã nguồn/thư viện legacy | Cần xác minh *chính xác package* và công cụ hiểu ra sao |
| **Bean Validation: `jakarta.validation.constraints.NotNull`** | Ràng buộc kiểm tra dữ liệu khi cơ chế validation chạy | Không phải mặc định là static nullness checker cho mọi dereference |
| **Lombok `@NonNull`** | Có thể sinh kiểm tra đầu vào theo cơ chế Lombok | Không đồng nhất với mọi annotation nullness và cần cấu hình Lombok/annotation processing |

Tên `@Nullable`, `@NotNull`, `@NonNull` **có thể giống nhau nhưng package/retention/target/ngữ nghĩa khác nhau**. Không nên tìm một từ khóa bằng text rồi tự coi chúng là cùng hợp đồng.

### 5.1. Annotation không tự chặn `null` khi chạy

Một mẫu khai báo:

~~~java
@Nullable
String findById(String id);
~~~

không khiến JVM tự kiểm tra kết quả ở mọi chỗ sử dụng, cũng không tự thay đổi bytecode của phương thức trả về theo một cách chung. Phụ thuộc hệ annotation, có thể có:

- Compiler plugin hoặc static checker kiểm tra tại **build time**;
- IDE đánh dấu vấn đề hoặc suy luận khi gõ code;
- Runtime validation được thêm bởi framework, bytecode weaving hoặc code do tool sinh;
- Hoặc **không có cơ chế cưỡng chế** nào, nếu annotation chỉ là metadata.

Điểm quan trọng là **kiểm tra xem ai thực sự thực thi hợp đồng**. Nếu công cụ phân tích không nhận annotation, việc chỉ bổ sung ký hiệu có thể chưa mang lại kiểm tra nào.

### 5.2. Source, class file và retention

Java annotation có các chính sách retention thường gặp:

- `SOURCE`: chỉ có trong source; thường không lưu vào class file.
- `CLASS`: lưu trong class file nhưng không nhất thiết hiển thị qua reflection runtime thông thường.
- `RUNTIME`: lưu và có thể được một số cơ chế reflection đọc.

Các type-use annotations có thể được lưu trong vùng metadata riêng của class file khi retention cho phép. **Có metadata không có nghĩa JVM tự enforce non-null**. Công cụ phân tích bytecode muốn đọc nullness còn phải hiểu đúng định dạng annotation và ý nghĩa package tương ứng.

## 6. Ví dụ với JSpecify: `@NullMarked` và `@Nullable`

Ví dụ dưới đây sử dụng annotation **JSpecify**. Để biên dịch, dự án cần khai báo dependency tương ứng; đoạn mã không giả định một phiên bản cụ thể. Các kiểu `@NullMarked`, `@Nullable` ở đây không phải thư viện sẵn có trong JDK.

~~~java
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
public final class UserProfile {
    private final String userId;
    private @Nullable String nickname;

    public UserProfile(String userId, @Nullable String nickname) {
        this.userId = userId;
        this.nickname = nickname;
    }

    public String userId() {
        return userId;
    }

    public @Nullable String nickname() {
        return nickname;
    }

    public void setNickname(@Nullable String newNickname) {
        this.nickname = newNickname;
    }

    public String displayName() {
        String current = nickname;
        return current == null ? userId : current;
    }
}
~~~

Trong ví dụ:

- `@NullMarked` đặt **mặc định non-null cho những type uses mà phạm vi đánh dấu áp dụng**, theo ngữ nghĩa JSpecify; vẫn có ngoại lệ/chi tiết đặc biệt về generic và kiểu biến cần đọc đúng tài liệu framework.
- `userId` dự kiến không `null` theo hợp đồng vì type use không gắn `@Nullable` trong phạm vi `@NullMarked`.
- `nickname` **có thể null**: cả field, tham số liên quan và giá trị trả về được ghi rõ `@Nullable`.
- `displayName()` trả một `String` non-null theo hợp đồng, giả sử invariant `userId != null` thực sự được giữ.
- `String current = nickname` lấy một snapshot local, rồi guard `current == null` giúp giải thích kết quả. Nếu trực tiếp kiểm tra một field mutable rồi đọc lại field sau, trạng thái có thể thay đổi trong một số tình huống.

**Cảnh báo quan trọng:** annotation `@NullMarked` **không tự chèn** `Objects.requireNonNull(userId)` vào constructor này. Nếu caller vi phạm hợp đồng bằng cách truyền `null` trong một môi trường không enforce, giá trị runtime vẫn có thể là null. Muốn chống đầu vào sai tại ranh giới công khai, dùng kiểm tra runtime khi thích hợp.

### 6.1. Chỗ nào là annotation, chỗ nào là luật của ngôn ngữ?

~~~java
public UserProfile(String userId, @Nullable String nickname) {
    this.userId = userId;
    this.nickname = nickname;
}
~~~

Java compiler có thể chấp nhận phép gán `this.userId = userId` dù runtime `userId == null` nếu không có checker/hậu xử lý kiểm tra. **Hợp đồng được khai báo chưa phải bằng chứng đã được thực thi.** Điều này rất quan trọng với thư viện bị gọi từ code không bật checker nullness.

## 7. Biểu diễn nullness ở tham số: precondition của callee

Xem một API đặt mã vùng:

~~~java
static int postalCodeLength(String postalCode) {
    return postalCode.length();
}
~~~

Nếu dự án có chính sách **non-null** cho tham số `postalCode`, caller có trách nhiệm không truyền `null`. Nhưng contract có thể chỉ nằm trong documentation hoặc annotation, chứ không chắc có runtime guard.

### 7.1. Hợp đồng non-null: caller phải thỏa

~~~java
static int postalCodeLength(@NonNull String postalCode) {
    return postalCode.length();
}
~~~

Với ký hiệu minh họa này:

- Caller truyền giá trị có trạng thái `NON_NULL`: phù hợp.
- Caller truyền literal `null` hoặc biểu thức được chứng minh `NULL`: vi phạm hợp đồng.
- Caller truyền `MAYBE_NULL`: checker có thể cảnh báo hoặc yêu cầu guard.
- Nếu caller bỏ qua cảnh báo, phép dereference trong callee vẫn có thể ném `NullPointerException`.

### 7.2. Hợp đồng nullable: callee phải xử lý

~~~java
static int postalCodeLength(@Nullable String postalCode) {
    if (postalCode == null) {
        return 0;
    }
    return postalCode.length();
}
~~~

Ở ví dụ này, caller có thể truyền `null`. Callee dùng guard để có thể chứng minh `postalCode != null` ngay tại `postalCode.length()`.

**`@Nullable` không có nghĩa “trong mọi lần gọi, đối số chắc chắn null”**. Nó nói rằng null là một trường hợp cần được chấp nhận/xử lý nếu hợp đồng cho phép. Giá trị thực tại call site vẫn có thể non-null.

### 7.3. Guard bằng `Objects.requireNonNull`

Nếu null **không phải đầu vào hợp lệ**, có thể kiểm tra ngay ở ranh giới:

~~~java
import java.util.Objects;

static int postalCodeLength(String postalCode) {
    String checked = Objects.requireNonNull(
        postalCode, "postalCode"
    );
    return checked.length();
}
~~~

Đây là kiểm tra **runtime**; `Objects.requireNonNull` ném `NullPointerException` nếu đối số null và trả lại tham chiếu nếu không null. Bộ phân tích có summary của JDK có thể suy luận `checked` là non-null sau khi lời gọi hoàn tất bình thường.

Đừng nhầm hành vi này với `@NonNull` theo một bộ annotation chỉ cung cấp metadata. **Enforcement cần được chứng minh từ mã hoặc framework đang chạy.**

## 8. Biểu diễn nullness ở giá trị trả về: postcondition của callee

Có hai kiểu hợp đồng thường gặp:

~~~java
@Nullable String findNickname(String userId);

@NonNull String requireNickname(String userId);
~~~

Đây là **chữ ký minh họa**, không phải source hoàn chỉnh với import.

Với phương thức trả **nullable**:

- Callee có thể trả `null` như một trạng thái nghiệp vụ hợp lệ, ví dụ “không tìm thấy”.
- Caller phải xử lý khả năng này trước khi dereference.
- Nếu công cụ báo `MAYBE_NULL`, đó không phải khẳng định callee luôn trả null.

Với phương thức trả **non-null**:

- Callee phải bảo đảm mọi `return` **hoàn tất bình thường** đều trả tham chiếu khác `null`.
- Caller có thể dựa vào contract trong phạm vi hệ thống kiểm tra/giả định.
- Nếu callee có nhánh `return null;`, checker nên đánh dấu **vi phạm hợp đồng ở phía callee**, không chỉ cảnh báo ở caller.

### 8.1. Một hàm trả nullable và caller xử lý

~~~java
static String findNickname(boolean found) {
    return found ? "An" : null;
}

static String greeting(boolean found) {
    String nickname = findNickname(found);
    return nickname == null ? "Xin chào" : "Xin chào " + nickname;
}
~~~

Nếu `findNickname` được khai báo `@Nullable`, caller có mô hình đúng để kiểm tra null. Nếu lỡ khai báo return là non-null, annotation **sai với implementation**.

### 8.2. Bảo đảm ở normal return, không phải tất cả đường đi

~~~java
static String requireNickname(@Nullable String candidate) {
    if (candidate == null) {
        throw new IllegalArgumentException("nickname required");
    }
    return candidate;
}
~~~

Trên đường null, phương thức ném exception; **không có giá trị trả về bình thường**. Trên đường normal return, `candidate != null`. Một checker CFG có xử lý exceptional edge có thể chứng minh hợp đồng return non-null.

Method summary thích hợp:

~~~text
requireNickname(candidate):
    normal return:
        result == candidate
        result != null
    exceptional return:
        may throw IllegalArgumentException if candidate == null
~~~

Đừng yêu cầu một phương thức non-null **phải return trong mọi tình huống**: nó có thể ném ngoại lệ; hợp đồng nullness của kết quả chỉ áp dụng **khi có normal return**.

### 8.3. Trả về `Optional` có phải giải quyết mọi thứ?

~~~java
import java.util.Optional;

static Optional<String> findNickname(String userId) {
    return Optional.empty();
}
~~~

Dùng `Optional<String>` có thể thể hiện trường hợp vắng giá trị rõ hơn so với `@Nullable String`, nhất là cho API *lookup*. Nhưng:

- **Biến chứa `Optional` vẫn có thể là `null`** nếu implementation vi phạm hợp đồng.
- `Optional.of(null)` ném `NullPointerException`; `Optional.ofNullable(null)` tạo empty.
- `Optional.get()` khi empty có thể ném `NoSuchElementException`.
- Không nên thay mọi field hoặc tham số nullable bằng `Optional` mà không xét yêu cầu API, serialization, hiệu năng và quy ước dự án.

`Optional` là thiết kế API, **không thay thế** toàn bộ phân tích nullness.

## 9. Biểu diễn nullness ở field: trạng thái và vòng đời đối tượng

Field khác biến local vì nó tồn tại trong **đối tượng** hoặc trạng thái `static`, có thể bị đọc/ghi bởi nhiều phương thức và nhiều alias.

~~~java
class Session {
    private @Nullable String token;

    void login(String newToken) {
        token = newToken;
    }

    void logout() {
        token = null;
    }

    @Nullable String token() {
        return token;
    }
}
~~~

Đoạn mã dùng annotation `@Nullable` minh họa; import/phạm vi cụ thể phụ thuộc bộ annotation. Với field `token`:

- Khi mới tạo instance, Java mặc định khởi tạo field tham chiếu bằng `null` trước khi constructor/initializer chạy.
- `login` có thể gán giá trị khác null nếu caller thỏa contract `newToken`.
- `logout` đặt lại null.
- Phương thức `token()` trả nullable, vì field có thể null.

Nếu khai báo `token` là non-null mà vẫn cho phép `logout` gán `null`, **hợp đồng sẽ mâu thuẫn**. Một checker có thể phát hiện phép gán không hợp lệ.

### 9.1. Field non-null cần một invariant khởi tạo

~~~java
import java.util.Objects;

final class Order {
    private final String id;

    Order(String id) {
        this.id = Objects.requireNonNull(id, "id");
    }

    String id() {
        return id;
    }
}
~~~

Field `id` có thể được xem là **non-null sau khi constructor hoàn tất bình thường**, vì constructor gán kết quả của `requireNonNull`. Nhưng ở giai đoạn Java vừa cấp phát object, **field tham chiếu có giá trị mặc định null** trước khởi tạo.

Vì vậy, một bộ phân tích field initialization phải hiểu **pha constructor**, cách gọi constructor khác, field initializer, early publication và điểm object được coi là đã thiết lập invariant. Không thể kiểm tra mọi thời điểm giữa allocation và constructor như thể object đã hoàn tất khởi tạo.

### 9.2. Field có thể chỉ được gán sau (*lazy initialization*)

~~~java
class Cache {
    private String data; // ban đầu null theo Java

    String data() {
        if (data == null) {
            data = load();
        }
        return data;
    }

    private String load() {
        return "ready";
    }
}
~~~

Đoạn này thể hiện **lazy initialization**: field `data` bắt đầu null, rồi được gán khi cần. Việc annotation field là non-null ngay từ lúc tạo object có thể **không phù hợp** với checker theo dõi invariant. Có thể cần:

- Field nullable cho đến khi được khởi tạo;
- Trạng thái khởi tạo chuyên biệt (ví dụ qualifier/analysis hỗ trợ khởi tạo chậm);
- Thiết kế constructor khởi tạo eager để invariant đơn giản;
- Hoặc getter dùng local snapshot và kiểm tra rõ ràng.

Đừng mặc định mọi thư viện có cùng annotation cho “nullable trước init, non-null sau init”. Một số framework chuyên dụng phân biệt các giai đoạn/kiểu trạng thái này.

### 9.3. Kiểm tra field rồi đọc lại không luôn đơn giản

~~~java
class SharedHolder {
    private @Nullable String value;

    int length() {
        if (value != null) {
            return value.length();
        }
        return 0;
    }
}
~~~

Nếu field có thể bị thread khác sửa mà không có đồng bộ phù hợp, **hai lần đọc `value` có thể quan sát trạng thái khác nhau**. Một bộ phân tích chỉ áp điều kiện vào mọi lần đọc field có thể bỏ qua vấn đề đồng thời.

Dùng **local snapshot** giúp hai lần sử dụng tham chiếu dựa trên cùng giá trị đã đọc:

~~~java
int length() {
    String current = value;
    return current == null ? 0 : current.length();
}
~~~

Tại đây, dù thread khác đổi field sau lần đọc, local `current` vẫn giữ tham chiếu đã được đọc; tuy nhiên không có nghĩa mọi hiệu ứng đồng thời trên **trạng thái của đối tượng** đã được giải quyết. Nếu cần bảo đảm invariant liên quan nhiều field hoặc mutable state, phải thiết kế synchronization/ownership phù hợp.

## 10. Type-use annotation: nullness của chính kiểu và type argument

Các annotation kiểu truyền thống có thể gắn với declaration (field, method, parameter). **Type-use annotation** có thể gắn với **vị trí sử dụng kiểu**, bao gồm type argument của generic hoặc thành phần của kiểu mảng.

Ví dụ với JSpecify:

~~~java
import java.util.List;
import org.jspecify.annotations.NullMarked;
import org.jspecify.annotations.Nullable;

@NullMarked
final class Team {
    List<String> confirmedNames;
    List<@Nullable String> namesWithMissingValues;

    Team(List<String> confirmedNames,
         List<@Nullable String> namesWithMissingValues) {
        this.confirmedNames = confirmedNames;
        this.namesWithMissingValues = namesWithMissingValues;
    }
}
~~~

Ý nghĩa khái niệm:

- Trong một scope được đánh dấu non-null theo JSpecify, `List<String>` thể hiện **list không null** và các phần tử `String` được mong đợi non-null trong phần type use tương ứng.
- `List<@Nullable String>` thể hiện **phần tử list có thể null**, dù tham chiếu `List` bản thân có thể là non-null.
- **`@Nullable List<String>`** (nếu dùng với framework type-use tương ứng) diễn tả **chính tham chiếu list có thể null**, khác hoàn toàn **phần tử** có thể null.

### 10.1. Hai cấp nullness là hai nghĩa khác nhau

| Biểu diễn khái niệm | List có thể null? | Phần tử có thể null? |
|---|---|---|
| `List<String>` trong scope non-null mặc định phù hợp | Không theo hợp đồng | Không theo hợp đồng |
| `@Nullable List<String>` | Có | Không theo hợp đồng |
| `List<@Nullable String>` | Không theo hợp đồng | Có |
| `@Nullable List<@Nullable String>` | Có | Có |

Bảng là **diễn giải trong một hệ type-use nullness có non-null default tương ứng**. Nếu ngoài scope mặc định hoặc checker khác, `List<String>` có thể là nullness không xác định.

Các trường hợp generic như type variable, wildcard, method reference, generic bounds và array dimensions có quy tắc tinh vi theo đặc tả của bộ annotation. Không nên đoán ý nghĩa của một annotation trên mảng nhiều chiều nếu chưa kiểm tra **vị trí type-use chính xác** mà compiler/framework gắn nó.

### 10.2. Ví dụ đọc phần tử nullable

~~~java
import java.util.List;
import org.jspecify.annotations.Nullable;

static void printNames(List<@Nullable String> names) {
    for (String name : names) {
        if (name == null) {
            System.out.println("<missing>");
        } else {
            System.out.println(name.toUpperCase());
        }
    }
}
~~~

Với checker hiểu annotation type-use, phép `name.toUpperCase()` chỉ hợp lệ trong nhánh đã kiểm tra non-null. Nếu không có checker, Java compiler chuẩn vẫn có thể cho code dereference null rồi ném runtime exception.

**Không nhầm type argument nullable với container nullable**: nếu `names` bản thân có thể null thì vòng lặp enhanced-for cũng cần kiểm tra nó.

## 11. Default nullness và ranh giới package/module

Ở codebase lớn, việc đặt `@NonNull` lên mọi type use rất dài dòng. Một số hệ sinh thái dùng **nullness default** theo package, class hoặc phạm vi được đánh dấu. Ví dụ JSpecify `@NullMarked` cho các type usages áp dụng trong scope đó.

Một API có thể chia vùng:

~~~text
Package mới:
    NullMarked scope -> unannotated applicable reference uses are non-null
    @Nullable dùng khi cho phép null

Package legacy:
    Chưa có chính sách -> nullness của unannotated types chưa rõ
~~~

Khi hai vùng gọi nhau, checker cần quyết định cách suy luận về **unannotated code**. Nếu mặc định coi mọi API legacy là non-null chỉ vì source code gọi từ package đã đánh dấu, có thể đưa ra kết luận không sound.

### 11.1. Không nhầm “không annotation” với “non-null”

~~~java
String value = legacyLibrary.find();
~~~

Ở đây:

- Nếu API thư viện đã khai báo contract non-null theo bộ được công cụ hiểu, caller có thể dựa vào hợp đồng đó.
- Nếu API không có contract và tool chưa phân tích được body, kết quả có thể là `UNKNOWN/MAYBE_NULL` hoặc dạng platform/unspecified nullness theo hệ thống.
- Nếu dự án gắn annotation ngoài (*external annotations*), cần kiểm tra version và độ chính xác của tài liệu đó.

Việc migrate sang non-null default nên có chiến lược kiểm chứng, nhất là tại **boundary tới thư viện cũ, generated code, reflection và native code**.

## 12. Hợp đồng và phân tích luồng dữ liệu bổ sung cho nhau

Annotation chủ yếu mô tả **điều kiện tại ranh giới API** hoặc **type use**. Phân tích luồng dữ liệu theo CFG cho phép suy luận **giá trị tại một vị trí cụ thể**.

~~~java
static int lengthOrZero(@Nullable String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Sơ đồ:

~~~mermaid
flowchart TD
    E["Entry: text MAYBE_NULL"] --> C{"text == null?"}
    C -->|Đúng| N["text NULL -> return 0"]
    C -->|Sai| Y["text NON_NULL -> text.length()"]
    N --> X["Exit"]
    Y --> X
~~~

Tại **entry**, hợp đồng `@Nullable` cho phép null. Tại lệnh `text.length()`, guard trên cạnh sai chứng minh text non-null, miễn không có thao tác có thể làm biến local này đổi giá trị giữa guard và lệnh.

### 12.1. Phép join tại điểm hợp nhất

~~~java
static String choose(boolean useFirst,
                     String first,
                     @Nullable String second) {
    String selected;
    if (useFirst) {
        selected = first;      // NON_NULL theo contract
    } else {
        selected = second;     // MAYBE_NULL
    }
    return selected;
}
~~~

Nếu phương thức được khai báo return non-null trong scope đánh dấu, checker phải cảnh báo: nhánh `else` có thể trả null.

Tại điểm hợp nhất:

\[
OUT_{\mathrm{join}}(selected)
=
NON\_NULL \sqcup MAYBE\_NULL
=
MAYBE\_NULL
\]

Cách sửa có thể là:

- Đổi return contract thành nullable nếu **null là trạng thái hợp lệ**;
- Thay null bằng một giá trị mặc định phù hợp nghiệp vụ;
- Hoặc từ chối null bằng exception có chủ đích.

Không nên **chỉ đổi annotation** để làm mất cảnh báo nếu implementation chưa bảo đảm điều đã ghi.

### 12.2. False positive do mất đường đi

~~~java
static int safeLength(@Nullable String text) {
    if (text == null) {
        return 0;
    }
    return text.length();
}
~~~

Một công cụ *path-insensitive* hoặc có CFG không xét `return` sớm có thể báo “text might be null”. Nếu bản phân tích sound và đủ nhạy với đường đi, nó sẽ thấy nhánh null không thể tới phép gọi. Đây là tình huống cần kiểm tra **CFG và transfer trên cạnh điều kiện**, không phải vội xóa annotation `@Nullable`.

## 13. Liên phương thức: hợp đồng trở thành method summary

Xem:

~~~java
static String requireId(@Nullable String id) {
    if (id == null) {
        throw new IllegalArgumentException("id required");
    }
    return id;
}

static int consume(@Nullable String raw) {
    String id = requireId(raw);
    return id.length();
}
~~~

Nếu phân tích chỉ nhìn thân `consume`, kết quả `requireId(raw)` có thể bị coi là chưa biết. Nhưng phân tích liên phương thức hoặc summary được hỗ trợ có thể ghi:

~~~text
requireId:
    PARAM id: MAYBE_NULL allowed
    NORMAL RETURN: result NON_NULL, result == id
    EXCEPTION: may throw when id == null
~~~

Nhờ đó, khi lời gọi trở về bình thường, `id.length()` an toàn về nullness. **Điều kiện ngoại lệ không làm mất hợp đồng return non-null**.

Các nguồn summary có thể là:

- Thân phương thức thực đã phân tích;
- Annotation được nhận diện;
- File mô hình thư viện;
- Hợp đồng suy ra từ code/bytecode;
- Summary thủ công dùng trong một framework kiểm tra chuyên dụng.

**Mức độ tin cậy tùy nguồn.** Nếu annotation thư viện sai, phân tích có thể coi kết quả non-null trong khi runtime trả null.

### 13.1. Caller và callee có nghĩa vụ khác nhau

| Vị trí | Caller có trách nhiệm | Callee có trách nhiệm |
|---|---|---|
| Tham số non-null | Không truyền null theo hợp đồng | Có thể dựa vào precondition nếu môi trường bảo đảm nó |
| Tham số nullable | Được truyền null | Phải xử lý mọi trường hợp được hợp đồng chấp nhận |
| Giá trị trả non-null | Có thể dùng như non-null nếu contract đáng tin | Không trả null trên bất kỳ normal return nào |
| Giá trị trả nullable | Phải guard/handle trước dereference | Có thể trả null; không được quảng bá non-null sai |
| Field non-null | Các phương thức thay đổi object phải giữ invariant | Khởi tạo, cập nhật và công bố trạng thái phù hợp |
| Field nullable | Code đọc phải xử lý trạng thái thiếu | Code ghi có thể dùng null theo contract |

Đừng biến bảng thành “thủ tục runtime tự động”: đây là **nghĩa vụ hợp đồng**, phụ thuộc cách áp dụng checker và cơ chế validate.

## 14. Override và nguyên tắc thay thế

Annotation nullness còn phải nhất quán khi một lớp con **override** phương thức của lớp cha/interface. Nguyên tắc ở mức khái niệm là **lớp con không được đòi hỏi nhiều hơn từ caller và không được hứa ít hơn về kết quả** so với hợp đồng cơ sở.

### 14.1. Tham số: không được tùy tiện siết chặt

Giả sử interface cho phép caller truyền `null`:

~~~java
import org.jspecify.annotations.Nullable;

interface NameFormatter {
    String format(@Nullable String input);
}
~~~

Implementation **không nên** override thành một phương thức chỉ chấp nhận non-null, vì caller đã được interface cho phép truyền null:

~~~java
// Minh họa vi phạm hợp đồng nullness:
class StrictFormatter implements NameFormatter {
    @Override
    public String format(String input) { // giả sử String là NON_NULL
        return input.toUpperCase();
    }
}
~~~

Nếu code gọi qua kiểu `NameFormatter` với `null`, implementation sẽ vi phạm precondition đã cam kết. Một checker nullness thích hợp nên đánh dấu override không tương thích theo chính sách/default đang dùng.

Ngược lại, nếu hợp đồng cơ sở chỉ yêu cầu input non-null, implementation có thể **chấp nhận thêm null** nếu giữ mọi bảo đảm còn lại.

### 14.2. Return: không được tùy tiện nới lỏng

~~~java
interface TokenProvider {
    String token(); // giả sử NON_NULL theo scope
}
~~~

Lớp con override `token()` nhưng có thể trả `null` sẽ phá hợp đồng, vì caller dựa vào return non-null của interface.

Ngược lại, interface trả nullable thì implementation có thể **bảo đảm non-null mạnh hơn**, vì caller không bị mất quyền lợi.

Bảng:

| Hợp đồng gốc | Override được phép theo nguyên tắc thay thế | Override nguy hiểm |
|---|---|---|
| Param **nullable** | Vẫn chấp nhận nullable | Chỉ nhận non-null |
| Param **non-null** | Chấp nhận non-null, hoặc rộng hơn | Thêm precondition không phù hợp |
| Return **nullable** | Nullable, hoặc bảo đảm non-null | Hứa khác mà không đáp ứng |
| Return **non-null** | Non-null | Có thể trả null |

Đây là nguyên lý **thay thế hành vi** (*behavioral subtyping*). Việc checker cụ thể có hỗ trợ kiểm tra override nullness không, và cách type-use mặc định được áp dụng ra sao, phụ thuộc framework.

## 15. Ví dụ Java độc lập: annotation mô tả và kiểm tra runtime

Để thực hành mà **không cần thư viện ngoài**, ví dụ sau tự định nghĩa hai annotation chỉ dùng làm **metadata minh họa**. Chúng **không phải JSpecify, JetBrains hay Checker Framework**, và không được compiler chuẩn tự diễn giải theo các quy tắc nullness.

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import java.util.Objects;

public class NullabilityContractDemo {
    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    public @interface Nullable {}

    @Target(ElementType.TYPE_USE)
    @Retention(RetentionPolicy.CLASS)
    public @interface NonNull {}

    static final class Account {
        private final @NonNull String id;
        private @Nullable String nickname;

        Account(@NonNull String id) {
            this.id = Objects.requireNonNull(id, "id");
        }

        @NonNull String displayName() {
            String current = nickname;
            return current == null ? id : current;
        }

        @Nullable String nickname() {
            return nickname;
        }

        void rename(@Nullable String newNickname) {
            this.nickname = newNickname;
        }
    }

    static int lengthOrZero(@Nullable String text) {
        if (text == null) {
            return 0;
        }
        return text.length();
    }

    public static void main(String[] args) {
        Account account = new Account("user-1");

        System.out.println(account.displayName());
        System.out.println(lengthOrZero(null));

        account.rename("An");
        System.out.println(account.displayName());

        try {
            new Account(null);
        } catch (NullPointerException ex) {
            System.out.println("Runtime guard rejected null id");
        }
    }
}
~~~

Chạy với JDK 11+:

~~~bash
javac NullabilityContractDemo.java
java NullabilityContractDemo
~~~

Kết quả dự kiến:

~~~text
user-1
0
An
Runtime guard rejected null id
~~~

### 15.1. Bài học từ ví dụ

- Annotation `@Nullable`/`@NonNull` tự định nghĩa **không tự sửa** hành vi runtime.
- `Objects.requireNonNull(id, "id")` mới là lời gọi **thực sự từ chối null** ở constructor.
- Field `nickname` có thể null, nên getter trả nullable và `displayName` dùng guard.
- Phương thức `lengthOrZero` **chấp nhận null** rồi loại nguy cơ trước dereference.
- Nếu một checker **không biết semantic của hai annotation tự định nghĩa**, nó không có cơ sở chung để dựa vào chúng như contract. Trong dự án thực, cần bộ annotation/framework được công cụ hỗ trợ.

**Không xem việc biên dịch/chạy thành công vài đầu vào là chứng minh toàn bộ code an toàn**. Ví dụ này minh họa nghĩa vụ annotation và kiểm tra runtime, không thay thế kiểm chứng mọi đường gọi.

## 16. Không đồng nhất nullness với các thuộc tính khác

Một biến **non-null** có thể vẫn không hợp lệ theo nghiệp vụ hoặc gây lỗi khác.

~~~java
String name = "";        // NON_NULL, nhưng có thể không hợp lệ
int number = Integer.parseInt(name); // NumberFormatException
~~~

Một list **non-null** có thể rỗng, và thao tác `get(0)` có thể ném `IndexOutOfBoundsException`. Một file handle non-null có thể đã đóng. Một SQL string non-null vẫn có thể chứa dữ liệu không tin cậy gây SQL injection.

### 16.1. Nullness không phải sanitizer bảo mật

~~~java
String name = input == null ? "" : input;
String sql =
    "SELECT id FROM users WHERE name = '" + name + "'";
statement.executeQuery(sql);
~~~

Guard null chỉ giúp `name` khác null sau biểu thức điều kiện. Nó **không vô hiệu hóa cú pháp SQL** trong `input`. Một bộ phân tích nullness có thể hoàn toàn hài lòng, trong khi bộ **taint analysis** vẫn cảnh báo nguy cơ SQL injection.

Cách xử lý thích hợp cho giá trị trong SQL thường là `PreparedStatement` với placeholder và binding tham số:

~~~java
String sql = "SELECT id FROM users WHERE name = ?";
try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, name);
    try (var rows = ps.executeQuery()) {
        while (rows.next()) {
            System.out.println(rows.getLong(1));
        }
    }
}
~~~

Nullness, taint, resource analysis và bounds analysis theo dõi **các thuộc tính khác nhau** của chương trình. Một contract non-null **không chứng minh an toàn trước mọi lỗi**.

## 17. Hợp đồng sai hoặc thiếu có thể gây false positive và false negative

Một cảnh báo minh họa:

~~~text
POSSIBLE_NULL_DEREFERENCE
Location: UserController.java:42
Expression: profile.nickname().length()
Reason:
    UserProfile.nickname() returns @Nullable String
    Return value is dereferenced without null guard
~~~

Đọc kết quả theo các câu hỏi:

1. **Đúng symbol không?** `nickname()` được phân giải tới overload/override nào, thuộc class nào?
2. **Đúng contract không?** Annotation được import từ package nào? Có non-null default của scope ảnh hưởng không?
3. **Đúng đường điều khiển không?** Có guard trước đó bảo đảm return khác null? Guard kiểm tra **đúng giá trị lần gọi này** hay một lần gọi khác?
4. **Field có thể thay đổi không?** Hai lời gọi `nickname()` liên tiếp có chắc trả cùng giá trị không, đặc biệt khi field mutable?
5. **Thư viện được mô hình hóa đầy đủ không?** Dependency/classpath và annotation metadata có sẵn không?
6. **Có suppression hoặc external annotation nào làm thay đổi kết quả?**
7. **Hợp đồng đã kiểm chứng ở callee chưa?** `@NonNull` từ thư viện không nhất thiết được runtime enforce.

### 17.1. False positive điển hình

~~~java
static int length(@Nullable String name) {
    if (name == null) {
        return 0;
    }
    return name.length();
}
~~~

Nếu checker vẫn báo `name.length()` có thể null do không hiểu guard/early return, đó có thể là **false positive của phân tích đường đi**, không phải bằng chứng annotation sai.

Một trường hợp khác: thư viện thực sự luôn trả non-null nhưng không có contract trong mô hình. Công cụ có thể gắn `MAYBE_NULL` cho kết quả, dẫn đến cảnh báo thừa. Có thể giải quyết bằng contract/external annotation chính xác, nhưng cần đối chiếu với implementation và version.

### 17.2. False negative điển hình

~~~java
@NonNull String broken(boolean fail) {
    return fail ? null : "ready";
}
~~~

Nếu tool tin tuyệt đối lời hứa `@NonNull` mà không kiểm tra implementation, caller có thể được kết luận an toàn sai. Đây là nguyên nhân **false negative do contract không đúng**. Tương tự, một field mutable annotated non-null nhưng có đường ghi `null` từ một alias khác có thể khiến phân tích bỏ sót lỗi nếu không mô hình heap effects.

**Tính soundness của kết luận chỉ có giá trị trong phạm vi mô hình và giả định được công bố**, bao gồm giả định rằng contract thư viện đúng.

## 18. Những lỗi thiết kế annotation thường gặp

| Tình huống | Sai lầm | Hướng xử lý |
|---|---|---|
| Một method có thể trả `null` khi không tìm thấy | Gắn return non-null để im cảnh báo | Khai báo nullable hoặc đổi API thành kết quả rõ ràng |
| Param nullable nhưng dereference ngay | Nghĩ annotation tự guard | Thêm guard, throw có chủ đích hoặc fallback |
| Field được gán sau constructor | Khai non-null không xét giai đoạn khởi tạo | Dùng initialization checker, nullable/lazy state hoặc eager init |
| List non-null có phần tử nullable | Chỉ ghi nullness của container | Diễn đạt `List<@Nullable T>` nếu checker hỗ trợ |
| Scope non-null mặc định gọi API legacy | Tin mọi unannotated return non-null | Rà ranh giới library; cấu hình external contract |
| Override siết tham số nullable thành non-null | Phá khả năng thay thế | Tuân precondition của interface |
| Override đổi return non-null thành nullable | Phá postcondition | Giữ return non-null hoặc sửa hợp đồng gốc |
| Ghi contract rồi nghĩ runtime tự enforce | Bỏ qua input validation | Bổ sung runtime checks ở ranh giới cần thiết |
| Gọi getter mutable hai lần | Cho rằng guard lần 1 bảo vệ lần 2 | Dùng local snapshot, xem concurrency/state |
| Annotation package sai | Tool không hiểu hoặc hiểu khác | Thống nhất bộ annotation và đúng import |
| Quét bytecode thiếu annotation metadata | Giá trị bị xem unspecified | Kiểm tra retention, dependency và engine |

## 19. Chiến lược triển khai trong một dự án Java

Một dự án nhiều module thường có code mới, thư viện cũ và generated code. Để áp dụng nullness contracts có kiểm soát:

1. **Chọn một hệ nullness chính** mà static checker/IDE hỗ trợ; ghi rõ package import và chính sách mặc định.
2. **Ưu tiên API public và ranh giới hệ thống**: input từ controller, repository/DAO, DTO, service interface và library adapter.
3. **Định nghĩa semantic của null**: null là trạng thái hợp lệ (không tìm thấy/đã logout) hay lỗi lập trình cần từ chối?
4. **Khai đúng cả ba vị trí**: parameter, field, return. Với generic, xét nullness của container và phần tử.
5. **Kiểm tra implementation và override**: return phải thỏa postcondition; field invariant sau constructor phải nhất quán; lớp con không phá contract.
6. **Thêm runtime validation khi cần** ở boundary công khai, nhất là dữ liệu không tin cậy hoặc caller không cùng checker.
7. **Chạy nullness analyzer trong build và IDE**, phân tích với đúng JDK, dependencies, annotation processors và classpath.
8. **Phân loại cảnh báo**: lỗi contract thật, missing annotation, thiếu model, branch mất chính xác, hay code gọi API sai.
9. **Migrate từng phần và đo hồi quy**, không dán `@NonNull` hàng loạt để giảm finding trước khi xem các đường trả null thật.
10. **Ghi giới hạn kiểm chứng** vào báo cáo CI, đặc biệt khi chỉ một số module hoặc package đã áp dụng chính sách.

### 19.1. IDE: phản hồi sớm, nhưng phụ thuộc môi trường

IDE có thể hiển thị:

~~~text
Passing nullable argument to non-null parameter
Possible null dereference
Returning nullable value from non-null method
Assignment of nullable expression to non-null field
~~~

Nhưng trong lúc code đang gõ dở, IDE có thể chưa có đủ thông tin compiler, annotation processor hoặc mô hình framework. Khi kết quả giữa IDE và CI khác nhau, cần so sánh **cùng classpath, JDK, phiên bản plugin và nullness configuration** trước khi kết luận rule sai.

### 19.2. Build/CI: đừng coi “0 findings” là chứng minh tổng quát

Một báo cáo CI tốt nên cho biết:

~~~text
Nullness analysis: COMPLETED
Scope: Java source/classes in analyzed modules
Annotation policy: selected framework and defaults
Findings: 0 new violations
Exclusions/baseline: recorded separately
Unsupported libraries/paths: recorded separately
Proof of overall safety: NOT CLAIMED
~~~

**Không có cảnh báo** chỉ cho thấy không finding theo ruleset/mô hình và các filters đã áp dụng. Một chương trình có thể có lỗi nullness ở code không được phân tích, trong reflection/native call, ở library contract sai, hoặc ở đường đi chưa được mô hình hóa.

### 19.3. Đọc cảnh báo ở mức source và bytecode

Ở source, annotation gắn với AST/type uses, kèm tên biến dễ nhận biết. Trên bytecode, công cụ đọc descriptor, field/method signatures, type-annotation metadata và các chỉ thị điều khiển/lời gọi; có thể cần tái dựng thông tin local, nhận diện null check và liên kết source line.

Nếu annotation không được giữ lại trong class file (ví dụ retention chỉ SOURCE), một tool chỉ phân tích binary có thể không nhìn thấy nó. Ngược lại, nếu có metadata nhưng công cụ không hỗ trợ **semantic** của bộ annotation, cũng không thể tự nhận nullness chính xác.

## 20. Bài tập thực hành

### Bài 1 — Trách nhiệm của tham số nullable

~~~java
static int count(@Nullable String value) {
    return value.length();
}
~~~

**Hỏi:** Hợp đồng cho phép caller làm gì? Điều gì sai trong thân phương thức? Nêu hai cách sửa có ý nghĩa nghiệp vụ khác nhau.

### Bài 2 — Return có vi phạm contract?

~~~java
static String find(boolean exists) {
    return exists ? "item" : null;
}
~~~

**Hỏi:** Nếu return được khai non-null theo chính sách package, điều gì vi phạm? Nếu đổi return thành nullable, bên gọi có nghĩa vụ gì?

### Bài 3 — Field và initialization

~~~java
final class Config {
    private String endpoint;

    String endpoint() {
        return endpoint;
    }
}
~~~

**Hỏi:** Vì sao field tham chiếu ban đầu có thể null? Khai field non-null có đủ để đảm bảo getter non-null không? Đề xuất thiết kế cải thiện.

### Bài 4 — Container hay phần tử?

Trong scope type-use non-null mặc định, phân biệt:

~~~java
List<String> a;
List<@Nullable String> b;
@Nullable List<String> c;
~~~

**Hỏi:** Những biểu thức nào có thể nhận container null? Những list nào cho phép phần tử null? Tại `for (String s : b)`, cần kiểm tra ở đâu?

### Bài 5 — Guard trên đường điều khiển

~~~java
static void print(@Nullable String s) {
    if (s == null) {
        return;
    }
    System.out.println(s.toUpperCase());
}
~~~

**Hỏi:** `s` thuộc trạng thái nullness nào tại entry và ngay trước `toUpperCase()`? Tại sao annotation không mâu thuẫn với việc dereference trong nhánh cuối?

### Bài 6 — Override

~~~java
interface Formatter {
    String apply(@Nullable String text);
}
~~~

**Hỏi:** Một lớp con có thể yêu cầu `text` non-null khi override không? Có thể trả null trên normal return không, nếu hợp đồng return của interface là non-null?

### Bài 7 — Hai lần đọc field

~~~java
private @Nullable String token;

int tokenLength() {
    if (token != null) {
        return token.length();
    }
    return 0;
}
~~~

**Hỏi:** Vì sao đọc field hai lần có thể cần thận trọng? Viết lại bằng local snapshot.

### Bài 8 — Annotation và runtime

Tự tạo annotation:

~~~java
@Target(ElementType.TYPE_USE)
@Retention(RetentionPolicy.CLASS)
@interface NonNull {}
~~~

Rồi gắn `@NonNull` vào tham số của một phương thức.

**Hỏi:** Java compiler chuẩn có tự tạo kiểm tra runtime trước khi gọi phương thức không? Muốn enforce cần thêm gì?

### Bài 9 — Nullness và SQL injection

~~~java
String name = raw == null ? "" : raw;
String sql = "SELECT * FROM users WHERE name = '" + name + "'";
st.executeQuery(sql);
~~~

**Hỏi:** Kiểm tra null đã xử lý vấn đề gì? Vì sao chưa đủ để xử lý nguy cơ SQL injection?

### Bài 10 — Triage một cảnh báo

Một scanner báo **possible null dereference** khi gọi `user.name().length()`. Phương thức `name()` khai non-null trong một library, nhưng có bug khiến nó trả `null` ở một số input.

**Hỏi:** Nếu scanner tin tuyệt đối contract của library, nó có thể mắc lỗi gì? Cần kiểm tra và khắc phục ở đâu?

### Bài 11 — Null-marked scope gặp library cũ

Class `Service` nằm trong scope non-null mặc định, gọi `LegacyApi.fetch()` không có nullness annotation và chưa thể đọc body. Sau đó dereference kết quả ngay.

**Hỏi:** Có thể coi return là non-null chỉ vì caller nằm trong scope non-null không? Nên xử lý boundary thế nào?

### Bài 12 — Phân biệt ba mức kết luận

CI cho thấy:

~~~text
Nullness checker: completed
New findings: 0
Suppressed findings: 7
Legacy module: excluded
~~~

**Hỏi:** Có thể tuyên bố “toàn ứng dụng đã được chứng minh không bao giờ có NullPointerException” không? Hãy viết câu báo cáo chính xác.

### Gợi ý đáp án

1. Caller **được phép truyền null**. Callee đang dereference trực tiếp nên có thể ném `NullPointerException`. Có thể (a) trả giá trị mặc định khi null; (b) chủ động từ chối null bằng exception với hợp đồng/thiết kế tương ứng nếu null không hợp lệ.
2. Nhánh `exists == false` trả `null`, vi phạm return non-null. Nếu return nullable, caller phải guard/handle hoặc có biện pháp phù hợp trước dereference.
3. Field tham chiếu Java mặc định là `null` trước khởi tạo. Chỉ gắn annotation không tự khởi tạo. Có thể truyền `endpoint` vào constructor, dùng `Objects.requireNonNull` và gán cho `final String endpoint`.
4. `a` non-null container, non-null elements; `b` non-null container nhưng phần tử có thể null; `c` container có thể null nhưng phần tử không được null theo hợp đồng. Khi lặp `b`, cần guard **từng `s`** trước dereference.
5. Entry là `MAYBE_NULL` theo hợp đồng; sau nhánh `s == null` đã `return`, tại `toUpperCase()` là `NON_NULL`. Annotation mô tả **khả năng đầu vào**, còn CFG loại trừ nhánh null tại điểm dùng.
6. Không được siết tham số thành chỉ chấp nhận non-null khi interface cho phép null. Nếu return contract non-null thì override cũng không được trả null trên normal return.
7. Field mutable có thể đổi giữa hai lần đọc nếu có concurrency hoặc tác động khác được mô hình. Dùng `String current = token; return current == null ? 0 : current.length();`. Nếu cần nhất quán nhiều field phải có cơ chế đồng bộ/ownership phù hợp.
8. **Không**. Annotation tự tạo không khiến Java compiler hay JVM enforce. Cần checker/plugin hỗ trợ semantic, runtime guard tự viết, code generation hoặc framework có cơ chế thực thi riêng.
9. Guard biến `name` thành non-null, nhưng không khử dữ liệu SQL nguy hiểm trong `raw`. Cần tham số hóa truy vấn với `PreparedStatement`, không nối giá trị untrusted vào SQL.
10. Có thể có **false negative** vì checker tin annotation sai. Cần kiểm tra source/bytecode, phiên bản library, return paths, sửa implementation, cập nhật contract hoặc thêm guard ở boundary khi chưa thể tin library.
11. **Không**. Non-null default của caller không tự gán semantic non-null cho mọi API legacy. Cần xác minh tài liệu/implementation, dùng external annotation phù hợp hoặc kiểm tra null ở ranh giới.
12. **Không**. Câu đúng: “Nullness checker hoàn tất trên các module được phân tích; không có finding mới theo cấu hình; còn 7 finding suppressed và legacy module chưa được quét; không tuyên bố chứng minh an toàn toàn ứng dụng.”

## 21. Checklist trước khi sử dụng một annotation nullness

Khi thấy một annotation `@Nullable` hoặc `@NonNull` trong code review, hãy xác nhận:

1. **Package import nào?** Tên giống nhau chưa chắc cùng semantic.
2. **Annotation đặt ở type use nào?** Tham số, return, field, list, type argument, array component?
3. **Default của scope là gì?** Null-marked, unmarked hay framework khác?
4. **Caller hay callee chịu trách nhiệm gì?** Precondition của argument hay postcondition của return?
5. **Implementation có giữ hợp đồng không?** Mọi return paths, constructor, field writes và override?
6. **Guard đã bảo vệ đúng giá trị chưa?** Biến local, field mutable, hai lần gọi getter, exceptional paths?
7. **Generic có giữ đúng cấp nullability không?** Container khác elements.
8. **Checker có hiểu annotation không?** Phiên bản, classpath, annotation processor, source/bytecode retention?
9. **Runtime có cần kiểm tra riêng không?** Boundary công khai, dữ liệu ngoài, code không cùng nullness checker?
10. **Kết luận có đúng phạm vi không?** Nullness chỉ là một thuộc tính; không thay thế taint, bounds, resource hoặc correctness nghiệp vụ.

## 22. Những điều cần nhớ

- **Tham số nullable** là lời cho phép ở **caller** và nghĩa vụ xử lý ở **callee**; **tham số non-null** yêu cầu caller thỏa precondition.
- **Return non-null** là lời hứa của **callee trên mọi normal return**; **return nullable** buộc caller tính đến khả năng null.
- **Field nullness** liên quan đến **khởi tạo, invariant đối tượng, cập nhật qua alias và mutable/concurrent state**; không chỉ là một chữ ký phương thức.
- Annotation nullability trong Java **không có một tên/semantic cưỡng chế chung**. Cần xác định bộ annotation, phạm vi default và checker thực sự sử dụng.
- **Type-use annotations** cho phép phân biệt nullability của **container và type arguments**; `List<@Nullable String>` khác `@Nullable List<String>`.
- **CFG, branch refinement, join, method summary và alias analysis** quyết định nullness được suy ra tại từng điểm, vượt quá việc chỉ đọc annotation.
- **Override phải tôn trọng hợp đồng cơ sở**; một implementation không được đòi caller chặt hơn hoặc cung cấp return yếu hơn.
- **Không có cảnh báo nullness không chứng minh ứng dụng an toàn tuyệt đối**. Cần kiểm tra phạm vi, giả định, suppression và thư viện chưa được mô hình.

Câu hỏi then chốt khi xem một phép dereference là: **“Giá trị này được *hứa* là non-null bởi hợp đồng nào, hay đã được *chứng minh* non-null trên mọi đường đến vị trí hiện tại — và hợp đồng/bằng chứng ấy có thực sự đáng tin không?”**
