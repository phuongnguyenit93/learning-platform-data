# Quy tắc khởi tạo và tham chiếu trường `static` trong `enum`

## 1. Vấn đề cần hiểu

Từ Java 5, `enum` là một kiểu lớp đặc biệt, dùng để biểu diễn một tập giá trị được đặt tên và xác định trước. `enum` hiện vẫn được sử dụng rộng rãi trong Java hiện đại: trạng thái xử lý, loại sự kiện, quyền thao tác, chiến lược đơn giản và các khóa của `EnumMap`/`EnumSet`.

Một `enum` có thể có constructor, trường instance, phương thức, trường `static` và khối khởi tạo `static`. Điểm dễ sai là **các hằng enum cũng là trường `static final` của chính kiểu enum**, và chúng được tạo trước các trường `static` thông thường do người lập trình khai báo. Vì vậy, một constructor gọi từ lúc tạo enum constant không thể giả định mọi dữ liệu `static` của enum đã sẵn sàng.

Sau bài này, người học có thể:

- Mô tả chính xác thứ tự tạo enum constant, chạy constructor và khởi tạo các trường `static`.
- Giải thích vì sao constructor và instance initializer bị hạn chế tham chiếu trường `static` của chính enum.
- Phân biệt `static final` với **constant variable** (biến hằng tại thời điểm biên dịch).
- Nhận diện vòng phụ thuộc khởi tạo, kể cả trường hợp gọi gián tiếp qua phương thức `static`.
- Xây dựng bảng tra cứu `static` an toàn, chỉ sau khi các enum constant đã được tạo.

## 2. Enum constant được khởi tạo như thế nào?

Ví dụ:

```java
enum TaskState {
    NEW("N"),
    RUNNING("R"),
    DONE("D");

    private final String code;

    TaskState(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }
}
```

Mỗi hằng `NEW`, `RUNNING`, `DONE` đại diện cho **một đối tượng duy nhất** được tạo khi lớp enum được khởi tạo. Theo JLS §8.9.3, mỗi tên hằng tương ứng với một trường ngầm định `public static final TaskState`. Các trường ngầm định này được khai báo theo thứ tự hằng enum, **trước** những trường `static` được viết tường minh phía sau dấu `;`.

Khi một enum class cần được khởi tạo, luồng thực hiện về cơ bản là:

1. JVM chuẩn bị lớp, trong đó các trường `static` chưa có initializer chạy thường đang mang giá trị mặc định (ví dụ `null` cho tham chiếu, `0` cho `int`). Các **constant variable** có quy tắc khởi tạo đặc biệt và được gán giá trị hằng sớm.
2. Các enum constant được tạo lần lượt theo thứ tự khai báo. Với từng hằng, phần khởi tạo instance và constructor của enum được thực thi để thiết lập trạng thái của đối tượng đó.
3. Sau các hằng enum, initializer của những trường `static` tường minh và các khối `static { ... }` được thực hiện theo thứ tự xuất hiện trong phần thân enum.
4. Khi lớp đã khởi tạo xong, mã bên ngoài có thể sử dụng các hằng và dữ liệu `static` đã hoàn tất.

Sơ đồ thứ tự điển hình:

```text
Bắt đầu khởi tạo TaskState
  |
  +-- Constant variable: giá trị hằng được gán sớm (nếu có)
  |
  +-- Tạo NEW       -> khởi tạo instance -> constructor("N")
  +-- Tạo RUNNING   -> khởi tạo instance -> constructor("R")
  +-- Tạo DONE      -> khởi tạo instance -> constructor("D")
  |
  +-- Chạy initializer của trường static tường minh
  +-- Chạy static block theo thứ tự khai báo
  |
  +-- Hoàn tất khởi tạo TaskState
```

Ở mức ứng dụng, truy cập `TaskState.NEW` hoặc gọi `TaskState.values()` lần đầu thường làm JVM khởi tạo `TaskState` nếu trước đó chưa khởi tạo. Trình tự chi tiết tuân theo quy tắc khởi tạo lớp trong JLS §12.4; Java không dựng lại các enum constant mỗi khi phương thức được gọi.

### 2.1. Kiểm chứng thứ tự bằng ví dụ

```java
enum Stage {
    FIRST("F"),
    SECOND("S");

    private final String code;

    Stage(String code) {
        this.code = code;
        System.out.println("constructor " + name());
    }

    private static final String MESSAGE = initMessage();

    private static String initMessage() {
        System.out.println("static field initializer");
        return "ready";
    }

    static {
        System.out.println("static block: " + MESSAGE);
    }
}

public class EnumInitOrderDemo {
    public static void main(String[] args) {
        System.out.println(Stage.SECOND);
    }
}
```

Kết quả lần đầu khởi tạo `Stage`:

```text
constructor FIRST
constructor SECOND
static field initializer
static block: ready
SECOND
```

Constructor chạy **một lần cho mỗi enum constant**; initializer `static` và khối `static` chạy **một lần cho cả lớp** khi lớp được khởi tạo. Ví dụ chỉ dùng `println` để minh họa; constructor thực tế nên tập trung gán trạng thái instance và kiểm tra tham số.

## 3. Quy tắc hạn chế truy cập trường `static`

JLS §8.9.2 quy định: bên trong **constructor**, **instance initializer block** hoặc **instance field initializer** của một enum, việc tham chiếu trực tiếp đến một trường `static` **khai báo trong chính enum đó** là lỗi biên dịch, **trừ khi trường ấy là constant variable**.

Ba vị trí bị hạn chế:

| Vị trí | Ví dụ | Có thể trực tiếp đọc trường `static` không phải constant variable của chính enum? |
| --- | --- | --- |
| Constructor | `State() { ... }` | Không |
| Instance field initializer | `private final int x = counter;` | Không |
| Instance initializer block | `{ counter++; }` | Không |
| Static field initializer | `static final Map<?, ?> m = ...;` | Có, nhưng phải để ý thứ tự khởi tạo |
| Static initializer block | `static { ... }` | Có, khi các dữ liệu cần thiết đã được khởi tạo |

Ví dụ **không biên dịch**:

```java
import java.util.HashMap;
import java.util.Map;

enum BadState {
    OPEN, CLOSED;

    private static final Map<String, BadState> INDEX =
            new HashMap<String, BadState>();

    BadState() {
        // LỖI BIÊN DỊCH: tham chiếu trực tiếp INDEX từ enum constructor
        INDEX.put(name(), this);
    }
}
```

Dù `INDEX` có từ khóa `static final`, nó **không phải constant variable**. Nếu cho phép đoạn mã này chạy, trong lúc `OPEN` đang được tạo, initializer `new HashMap<...>()` ở phía sau danh sách enum constant vẫn chưa chạy; `INDEX` lúc ấy còn `null`. Quy tắc trên giúp bắt lỗi ngay khi biên dịch.

Hạn chế cũng áp dụng cho chính các enum constant, vì chúng là trường `static` của enum:

```java
enum Mode {
    FAST(true), SAFE(false);

    private final boolean fast;

    Mode(boolean fast) {
        this.fast = fast;
        // if (this == FAST) { ... } // LỖI: tham chiếu trường static FAST
    }
}
```

**Giải pháp:** truyền dữ liệu cần thiết qua tham số constructor như `FAST(true)`, rồi lưu vào trường `final` của instance. Không cần dựa vào việc một hằng enum khác đã được tạo hay chưa.

## 4. Khi nào `static final` được xem là constant variable?

`final` có nghĩa tham chiếu hoặc biến không thể được gán lại sau khi khởi tạo; **nó không tự làm initializer chạy sớm**. Theo JLS §4.12.4, *constant variable* phải là biến `final`, thuộc kiểu primitive hoặc `String`, và được khởi tạo bằng **constant expression** theo JLS §15.29.

Ví dụ:

```java
enum RetryPolicy {
    QUICK(1),
    NORMAL(3);

    private static final int MAX_ATTEMPTS = 5;          // constant variable
    private static final String PREFIX = "retry-";      // constant variable

    // Không phải constant variable, dù khai báo static final:
    private static final Integer BOXED_MAX = 5;
    private static final int PARSED_MAX = Integer.parseInt("5");

    private final String label;

    RetryPolicy(int attempts) {
        if (attempts > MAX_ATTEMPTS) { // HỢP LỆ
            throw new IllegalArgumentException("Too many attempts");
        }
        this.label = PREFIX + attempts; // HỢP LỆ

        // System.out.println(BOXED_MAX); // LỖI BIÊN DỊCH
        // System.out.println(PARSED_MAX); // LỖI BIÊN DỊCH
    }

    public String label() {
        return label;
    }
}
```

| Khai báo trường | Constant variable? | Đọc từ enum constructor? |
| --- | --- | --- |
| `static final int LIMIT = 10;` | Có | Được |
| `static final long TIMEOUT = 5L * 1000;` | Có | Được |
| `static final String PREFIX = "ID-";` | Có | Được |
| `static final Integer LIMIT = 10;` | Không: `Integer` là kiểu tham chiếu, không phải `String` | Không |
| `static final int LIMIT = compute();` | Không: gọi phương thức | Không |
| `static final List<String> NAMES = ...;` | Không: tham chiếu đối tượng | Không |
| `static int count = 0;` | Không: không `final` | Không |

Nếu giá trị cấu hình cần thiết để tạo từng enum constant là một constant variable, truy cập trực tiếp từ constructor là hợp lệ. Nếu đó là đối tượng hoặc kết quả tính toán lúc chạy, hãy truyền vào constructor, hoặc xây dựng cấu trúc phụ trợ sau khi các hằng đã tồn tại.

## 5. Lỗi nguy hiểm: gọi gián tiếp qua phương thức `static`

Quy tắc kiểm tra của trình biên dịch nhắm vào **tham chiếu trường `static` từ các vị trí bị hạn chế**. Gọi một phương thức `static` từ constructor có thể biên dịch được, nhưng phương thức đó vẫn có thể truy cập một trường chưa được khởi tạo.

```java
import java.util.HashMap;
import java.util.Map;

enum UnsafeStatus {
    PENDING, COMPLETE;

    private static final Map<String, UnsafeStatus> INDEX =
            new HashMap<String, UnsafeStatus>();

    UnsafeStatus() {
        register(this); // Lời gọi hợp lệ về cú pháp, nhưng nguy hiểm
    }

    private static void register(UnsafeStatus item) {
        INDEX.put(item.name(), item); // INDEX vẫn null lúc tạo PENDING
    }
}
```

Khi enum khởi tạo, constructor của `PENDING` gọi `register(this)` trước khi `INDEX = new HashMap<...>()` thực thi. Do đó mã gặp `NullPointerException` trong quá trình khởi tạo lớp; khi truy cập lần đầu, lỗi có thể được báo dưới dạng `ExceptionInInitializerError` với nguyên nhân gốc là `NullPointerException`. Sau một lần khởi tạo thất bại, các lần sử dụng tiếp theo còn có thể gặp `NoClassDefFoundError` vì lớp ở trạng thái khởi tạo lỗi.

Một phương thức `static` không khiến trường `static` được khởi tạo sớm hơn. Nếu constructor gọi tới phương thức này, hãy kiểm tra **toàn bộ chuỗi lời gọi**, kể cả helper gián tiếp ở nơi khác, để tránh vòng phụ thuộc khởi tạo.

## 6. Mẫu đúng: tạo bảng tra cứu sau các enum constant

Một nhu cầu phổ biến là tra cứu enum theo mã lưu trong database hoặc trao đổi qua API. Thiết kế an toàn là mỗi constant nhận mã qua constructor và chỉ **sau đó** điền bảng tra cứu trong khối `static`.

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

enum JobStatus {
    NEW("N"),
    RUNNING("R"),
    DONE("D");

    private static final int MAX_CODE_LENGTH = 4; // constant variable
    private final String code;
    private static final Map<String, JobStatus> BY_CODE;

    JobStatus(String code) {
        if (code == null || code.length() > MAX_CODE_LENGTH) {
            throw new IllegalArgumentException("Invalid status code");
        }
        this.code = code;
    }

    public String code() {
        return code;
    }

    static {
        Map<String, JobStatus> temp = new HashMap<String, JobStatus>();
        for (JobStatus status : values()) {
            if (temp.put(status.code, status) != null) {
                throw new IllegalStateException("Duplicate status code: " + status.code);
            }
        }
        BY_CODE = Collections.unmodifiableMap(temp);
    }

    public static JobStatus fromCode(String code) {
        JobStatus status = BY_CODE.get(code);
        if (status == null) {
            throw new IllegalArgumentException("Unknown status code: " + code);
        }
        return status;
    }
}

public class JobStatusDemo {
    public static void main(String[] args) {
        System.out.println(JobStatus.fromCode("R")); // RUNNING
        System.out.println(JobStatus.DONE.code());    // D
        System.out.println(JobStatus.fromCode("R") == JobStatus.RUNNING); // true
    }
}
```

Giải thích tại sao an toàn:

1. `NEW("N")`, `RUNNING("R")`, `DONE("D")` thiết lập từng `code` vào trường instance `final`; constructor chỉ tham chiếu `MAX_CODE_LENGTH`, là constant variable.
2. Khi thực thi khối `static`, **tất cả enum constant đã được tạo**. Lời gọi `values()` có thể liệt kê đầy đủ hằng.
3. Bảng `temp` được xây dựng cục bộ, phát hiện mã trùng và sau đó được bao bọc bằng `Collections.unmodifiableMap`.
4. Trường `BY_CODE` được gán một lần sau khi dữ liệu hợp lệ; từ lúc khởi tạo lớp thành công, phương thức `fromCode` chỉ đọc bảng đã hoàn tất.

Lưu ý: `Collections.unmodifiableMap` tạo một *view* không cho phép sửa qua view ấy; việc giữ `temp` chỉ ở phạm vi khối `static` giúp ứng dụng không còn đường sửa bảng gốc. Vì khóa `String` và giá trị `enum` ở đây đều bất biến, kết quả là một bảng tra cứu ổn định.

Nếu khóa là **chính kiểu enum**, `EnumMap<JobStatus, Value>` hoặc `EnumSet<JobStatus>` thường phù hợp hơn `HashMap`/`HashSet`. Nhưng khi cần tra cứu từ chuỗi mã như `"R"`, `Map<String, JobStatus>` là mô hình hợp lý.

## 7. Phân biệt thứ tự khởi tạo trường `static` và khối `static`

Trong phần thân enum, các trường `static` thông thường và các khối `static` chạy theo **thứ tự văn bản sau danh sách constant**. Chỉ có constant variable là ngoại lệ quan trọng vì được gán sớm.

```java
enum Settings {
    DEFAULT;

    private static final String FIRST = build("first");

    static {
        System.out.println("block sees: " + FIRST); // first
    }

    private static final String SECOND = build("second");

    private static String build(String input) {
        System.out.println("init " + input);
        return input;
    }

    public static String second() {
        return SECOND;
    }
}
```

Thứ tự thực hiện lúc khởi tạo là: tạo `DEFAULT`, gán `FIRST` bằng `build("first")`, chạy khối `static`, rồi gán `SECOND`. Do `build(...)` là lời gọi phương thức, `FIRST` và `SECOND` **không phải** constant variable dù đều là `static final String`.

Không gọi một phương thức khởi tạo dữ liệu phụ trợ mà bên trong dựa vào trường `static` sẽ chỉ được gán ở bước sau. Ví dụ, `static final Map ... = createMap()` an toàn khi `createMap()` chỉ dùng các constant đã tạo và không phụ thuộc những trường khác chưa sẵn sàng; việc helper có nằm trước hay sau trong tệp mã nguồn không thay đổi thứ tự thực thi initializer.

## 8. Một số câu hỏi thực hành

**Trường hợp A: Tham số constructor thay vì đọc bảng toàn cục**

```java
enum AccessLevel {
    GUEST(0), MEMBER(10), ADMIN(100);

    private final int weight;

    AccessLevel(int weight) {
        this.weight = weight;
    }

    public int weight() {
        return weight;
    }
}
```

Đây là cách phù hợp khi dữ liệu gắn chặt với mỗi enum constant. `weight` là trường instance `final`, được khởi tạo trong constructor, không có phụ thuộc `static` nào.

**Trường hợp B: Khởi tạo tập hằng sau khi tạo enum constant**

```java
import java.util.EnumSet;
import java.util.Set;

enum Operation {
    READ, WRITE, DELETE;

    private static final Set<Operation> MUTATING =
            EnumSet.of(WRITE, DELETE);

    public boolean mutatesData() {
        return MUTATING.contains(this);
    }
}
```

Khởi tạo `MUTATING` ở trường `static` sau danh sách hằng là an toàn; biểu thức được thực hiện sau khi các hằng đã được tạo. Nếu cần ngăn sửa tập hợp từ các đường khác trong chương trình, hãy giữ tập ở phạm vi `private`, không trả trực tiếp tham chiếu có thể sửa ra ngoài; với dữ liệu cấu hình nhạy cảm hơn có thể bao bọc bằng `Collections.unmodifiableSet`.

Ví dụ trên nhắc thêm một quy tắc thiết kế: dùng `EnumSet` cho tập các giá trị enum có kích thước hữu hạn. Cấu trúc này vẫn có chỗ đứng trong Java hiện đại.

**Trường hợp C: Gọi `values()` từ constructor**

Không xây dựng bảng tra cứu bằng `values()` trong constructor của enum. Khi đó lớp vẫn đang trong quá trình khởi tạo; không có bảo đảm rằng toàn bộ hằng đã sẵn sàng. Hãy để việc duyệt `values()` trong initializer `static` hoặc trong phương thức được gọi **sau khi** lớp khởi tạo thành công.

## 9. Tổng hợp các quy tắc cần nhớ

| Tình huống | Kết luận | Hướng thực hiện |
| --- | --- | --- |
| Enum constructor gán trường instance `final` từ tham số | Hợp lệ | Giữ trạng thái riêng ở instance |
| Constructor đọc `static final int LIMIT = 5` | Hợp lệ | Đây là constant variable |
| Constructor đọc `static final Map` của chính enum | Lỗi biên dịch | Chuyển xử lý sang static initializer sau danh sách constant |
| Instance field initializer đọc trường `static` không phải constant variable của chính enum | Lỗi biên dịch | Khởi tạo từ tham số hoặc tính sau |
| Constructor gọi static helper, helper đọc bản đồ chưa khởi tạo | Có thể biên dịch nhưng lỗi lúc chạy | Loại bỏ vòng phụ thuộc, xây bảng sau khi constants sẵn sàng |
| Static block duyệt `values()` để tạo index | Hợp lệ khi khối chạy sau các hằng | Xây index một lần, kiểm tra tính duy nhất |
| Dùng `static final` cho object để mong nó khởi tạo sớm | Không được bảo đảm | Phân biệt `final` với constant variable |

Khi review enum có dữ liệu `static`, hãy lần theo thời điểm tạo enum constants và thứ tự thực thi các initializer. Mọi dữ liệu được constructor dùng phải sẵn sàng tại thời điểm constructor chạy. Nếu cần tạo một cấu trúc dựa trên toàn bộ enum constants, phần khởi tạo `static` sau danh sách constant là vị trí phù hợp.

## Tài liệu tham khảo

- [Java Language Specification, Java SE 26 – §8.9 Enum Classes, §8.9.2 Enum Body Declarations và §8.9.3 Enum Members](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.9.2) — hạn chế tham chiếu trường `static`, thứ tự các hằng ngầm định và ví dụ sửa lỗi vòng khởi tạo.
- [Java Language Specification, Java SE 26 – §4.12.4 `final` Variables](https://docs.oracle.com/javase/specs/jls/se26/html/jls-4.html#jls-4.12.4) — định nghĩa constant variable.
- [Java Language Specification, Java SE 26 – §12.4 Initialization of Classes and Interfaces](https://docs.oracle.com/javase/specs/jls/se26/html/jls-12.html#jls-12.4) — thời điểm và cơ chế khởi tạo lớp.
- [Java SE 26 API – `EnumMap`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumMap.html) và [`EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html) — cấu trúc dữ liệu phù hợp cho khóa hoặc tập giá trị enum.
