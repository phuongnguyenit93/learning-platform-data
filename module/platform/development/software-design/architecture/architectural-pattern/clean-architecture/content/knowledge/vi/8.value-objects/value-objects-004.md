# Thiết kế tính bất biến, equality và hashCode nhất quán

## 1. Value Object giải quyết vấn đề gì trong Clean Architecture?

Trong Clean Architecture, các vòng trong chứa **chính sách nghiệp vụ** và phải độc lập với HTTP framework, ORM, cơ sở dữ liệu hay SDK bên ngoài. **Value Object (đối tượng giá trị)** là một cách diễn đạt khái niệm miền ngay tại vòng trong: một mã khóa học, một khoản tiền, khoảng thời gian hoặc tập hợp lựa chọn được nhận diện bằng **giá trị và ngữ nghĩa** của nó, thay vì một định danh đối tượng riêng biệt.

Ví dụ, hai mã khóa học được tạo từ chuỗi **"clean-101"** và **"CLEAN-101"** có thể được coi là cùng một mã nếu nghiệp vụ quy định mã khóa học không phân biệt chữ hoa/chữ thường. Ngược lại, hai bản ghi đăng ký khóa học có thông tin trùng nhau chưa chắc là cùng một **entity**: chúng có thể mang hai định danh và hai vòng đời khác nhau.

Một Value Object tốt đáp ứng ba yêu cầu liên quan chặt chẽ:

1. **Bất biến (immutability):** sau khi khởi tạo hợp lệ, trạng thái dùng để xác định giá trị không thay đổi.
2. **Equality theo giá trị:** hai đối tượng có cùng ý nghĩa nghiệp vụ được so sánh bằng giá trị, không phụ thuộc việc chúng có cùng địa chỉ bộ nhớ hay không.
3. **Hash nhất quán với equality:** nếu hai đối tượng bằng nhau theo `equals()`, chúng phải có cùng kết quả `hashCode()`, để hoạt động đúng trong `HashMap`, `HashSet` và các cấu trúc dựa trên hash.

Sau bài này, người học có thể thiết kế lớp hoặc `record` Java đại diện cho Value Object; chuẩn hóa và kiểm tra dữ liệu ở thời điểm khởi tạo; viết đúng `equals`/`hashCode`; phòng tránh mutable collection, array và các bẫy kiểu số; viết test về hợp đồng bình đẳng; và giữ Value Object ở phía chính sách khi kết nối controller, database adapter, use case và composition root.

## 2. Phân biệt Value Object và Entity

| Tiêu chí | Value Object | Entity |
| --- | --- | --- |
| Cách nhận diện | Theo giá trị có ý nghĩa nghiệp vụ | Theo identity ổn định xuyên suốt vòng đời |
| Ví dụ | `CourseCode("CLEAN-101")`, `Money(VND, 50000)` | `Course` có `courseId`, `Enrollment` có `enrollmentId` |
| Tính thay đổi | Thường bất biến; thay đổi bằng cách tạo giá trị mới | Trạng thái có thể biến đổi theo hành vi nghiệp vụ |
| So sánh | Hai instance có cùng giá trị thì bằng nhau | Hai entity cùng ID có thể là cùng một entity dù thuộc tính khác |
| Phạm vi quy tắc | Kiểm tra/chuẩn hóa giá trị và hành vi của chính giá trị đó | Bảo vệ quy tắc, trạng thái và vòng đời của đối tượng nghiệp vụ |

Ví dụ:

~~~text
Course A: id = 17, code = CourseCode("CLEAN-101")
Course B: id = 29, code = CourseCode("CLEAN-101")

A và B là hai entity khác nhau nếu id khác.
A.code và B.code là hai Value Object bằng nhau theo chính sách mã khóa học.
~~~

Một **entity ID** cũng có thể được gói thành Value Object, chẳng hạn `CourseId(UUID)`. Khi đó hai `CourseId` có cùng UUID bằng nhau theo giá trị; còn entity `Course` dùng ID đó để giữ identity. Đừng nhầm việc có Value Object biểu diễn ID với việc bản thân entity trở thành Value Object.

### Khi nào nên tạo Value Object?

Một kiểu dữ liệu có thể cần Value Object nếu:

- Nó có **ý nghĩa nghiệp vụ riêng**, ví dụ giá tiền đi kèm đơn vị tiền tệ, mã khóa học với quy tắc định dạng, email liên hệ theo chính sách sản phẩm.
- Nó có **bất biến** cần được bảo vệ ở mọi chỗ sử dụng: không có trạng thái vô nghĩa như mã rỗng hay khoảng ngày kết thúc trước ngày bắt đầu.
- Có **so sánh và phép toán riêng**: cộng tiền cùng loại tiền tệ, xác định hai mã chuẩn hóa bằng nhau, tính giao giữa các khoảng thời gian.
- Dùng `String`, `long` hoặc `double` thuần khiến lập trình viên dễ nhầm thứ tự tham số hay đơn vị.

Không cần tạo một class cho mọi `String` trong hệ thống. Trước khi thêm abstraction, hãy xác định chính sách thực sự mà nó đóng gói.

## 3. Hợp đồng của equality và hashCode

Trong Java, nếu định nghĩa Value Object bằng class thông thường, `Object.equals()` mặc định so sánh identity, còn `Object.hashCode()` mặc định không mang ngữ nghĩa giá trị của domain. Cần định nghĩa lại hai phương thức này dựa trên **cùng những thuộc tính giá trị đã chọn**.

### 3.1. Năm tính chất của equals

Theo hợp đồng của `equals`, với các tham chiếu không null `x`, `y`, `z`:

| Tính chất | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Reflexive** | `x.equals(x)` là true | Một CourseCode bằng chính nó |
| **Symmetric** | `x.equals(y)` và `y.equals(x)` cho cùng kết quả | Cả hai chiều so sánh mã chuẩn hóa |
| **Transitive** | Nếu `x=y` và `y=z` thì `x=z` | Ba cách nhập cùng một mã khóa học |
| **Consistent** | Lặp lại phép so sánh cho cùng trạng thái phải cho cùng kết quả | Không phụ thuộc thời điểm ngẫu nhiên hay mutable global state |
| **Non-null** | `x.equals(null)` là false | Null không phải một mã khóa học hợp lệ |

### 3.2. Quan hệ bắt buộc giữa equals và hashCode

Quy tắc quan trọng nhất:

> Nếu `a.equals(b)` là true, thì `a.hashCode() == b.hashCode()` phải là true.

Chiều ngược lại **không bắt buộc**: hai đối tượng khác nhau có thể trùng hash (*hash collision*). Hash là một giá trị `int` dùng để phân nhóm/phân phối trong cấu trúc dữ liệu, không phải định danh duy nhất hay mã băm mật mã.

Với một đối tượng không thay đổi dữ liệu dùng trong `equals`, `hashCode` cũng cần **ổn định trong thời gian sử dụng**. Đặc biệt, nếu dùng đối tượng làm khóa `HashMap` rồi sửa trường tham gia hash, map có thể không tìm lại được khóa đó.

~~~text
Equality:    same business value  => equals == true
Hash rule:   equals == true        => same hashCode
Không đúng:  same hashCode         => equals == true
~~~

Phải dùng **cùng hệ thuộc tính, cùng cách chuẩn hóa và cùng ngữ nghĩa so sánh** cho cả equality lẫn hash. Không viết `equals` chỉ theo `amount` nhưng `hashCode` lại tính cả `currency`.

### 3.3. Vì sao điều này ảnh hưởng chức năng thật?

~~~java
Set<CourseCode> codes = new HashSet<>();
codes.add(CourseCode.of(" clean-101 "));
codes.add(CourseCode.of("CLEAN-101"));

System.out.println(codes.size()); // 1 khi equals/hashCode đúng
~~~

Nếu equality chỉ dựa vào identity, tập hợp có thể coi hai mã cùng nghĩa là hai phần tử. Nếu `equals` và `hashCode` mâu thuẫn, `HashSet.contains` hoặc `HashMap.get` có thể thất bại dù một đối tượng “bằng nhau” đang tồn tại. Đó là lỗi hành vi thực tế, không chỉ là vấn đề cú pháp.

## 4. Bất biến bao gồm cả dữ liệu lồng bên trong

Một Value Object bất biến phải có trạng thái quan sát được không bị thay đổi sau khi tạo. Chỉ khai báo thuộc tính `private final` hoặc dùng Java `record` **chưa đủ** nếu thuộc tính trỏ tới một đối tượng mutable.

### 4.1. Những kỹ thuật cơ bản

1. Tạo instance qua constructor/factory có validation; không cho phép instance tồn tại ở trạng thái nửa hợp lệ.
2. Không có setter thay đổi các thuộc tính tham gia equality.
3. Sử dụng kiểu bất biến cho các trường bên trong: `String`, `LocalDate`, Value Object khác, primitive.
4. Với `List`, `Set`, `Map`, `Date`, `byte[]` hoặc các đối tượng mutable, thực hiện **defensive copying** khi nhận và khi trả dữ liệu.
5. Hành vi thay đổi giá trị trả về **instance mới**; không sửa instance cũ.
6. Cân nhắc `final class` hoặc `record` để tránh subclass thay đổi ngữ nghĩa equality.

### 4.2. Ví dụ sai: record vẫn chứa một List mutable

~~~java
record UnsafeLearningPath(List<String> courseCodes) {}

List<String> input = new ArrayList<>(List.of("CLEAN-101"));
UnsafeLearningPath path = new UnsafeLearningPath(input);

Set<UnsafeLearningPath> paths = new HashSet<>();
paths.add(path);

input.add("JAVA-102"); // Thay đổi giá trị bên trong path.
// path.hashCode() có thể đã thay đổi sau khi được đưa vào HashSet.
// paths.contains(path) có thể trả false.
~~~

Record tự sinh `equals`/`hashCode`, nhưng nó chỉ giữ **tham chiếu** tới `List`; không tự sao chép danh sách. Nếu danh sách thay đổi, hash dựa trên nội dung cũng thay đổi. Không được dùng loại đối tượng này làm khóa hash có vòng đời ổn định.

`Collections.unmodifiableList(input)` chỉ tạo **view không cho sửa qua view**; nếu mã khác còn giữ `input` và sửa nó, view cũng thấy nội dung mới. `List.copyOf(input)` tạo snapshot bất biến của cấu trúc danh sách (hoặc tái sử dụng nguồn đã được nhận diện bất biến), đồng thời loại bỏ việc thêm/sửa qua API danh sách.

Tuy nhiên, `List.copyOf` chỉ xử lý **cấu trúc**: nếu từng phần tử là đối tượng mutable, nội dung phần tử vẫn có thể đổi. Value Object tổng hợp chỉ an toàn khi **mọi phần tử có ảnh hưởng tới equality cũng bất biến**, hoặc đã được sao chép sâu thích hợp.

## 5. Ví dụ Java 17: CourseCode chuẩn hóa ngay khi khởi tạo

Trong nền tảng học tập, giả sử mã khóa học theo quy ước:

- Gồm 2 đến 8 chữ cái ASCII, dấu gạch ngang và đúng 3 chữ số; ví dụ `CLEAN-101`.
- Khoảng trắng đầu/cuối bị loại bỏ.
- Mã **không phân biệt chữ hoa/chữ thường** theo quyết định nghiệp vụ; dữ liệu lưu dưới dạng chữ hoa.
- Hai mã có cùng dạng chuẩn hóa phải bằng nhau.

Đây là **quy tắc ví dụ của hệ thống học tập**, không phải một quy tắc chung cho mọi loại mã hoặc email. Chuẩn hóa phải được chọn theo ngữ nghĩa miền trước khi viết code.

File minh họa **src/main/java/example/domain/CourseCode.java**:

~~~java
package example.domain;

import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class CourseCode {
    private static final Pattern FORMAT =
        Pattern.compile("[A-Z]{2,8}-[0-9]{3}");

    private final String value;

    private CourseCode(String canonicalValue) {
        this.value = canonicalValue;
    }

    public static CourseCode of(String raw) {
        Objects.requireNonNull(raw, "courseCode");

        String canonical = raw.strip().toUpperCase(Locale.ROOT);
        if (!FORMAT.matcher(canonical).matches()) {
            throw new IllegalArgumentException("INVALID_COURSE_CODE");
        }
        return new CourseCode(canonical);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        return other instanceof CourseCode that &&
            value.equals(that.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
~~~

Vì `CourseCode` là `final` và `value` là `final String` đã chuẩn hóa:

- Instance không có API làm thay đổi trạng thái.
- Việc so sánh dùng đúng một thuộc tính canonical.
- Việc tính hash dùng **cùng thuộc tính canonical**.
- `Locale.ROOT` tránh một số khác biệt chuyển chữ hoa theo locale mặc định của môi trường.
- Factory từ chối đầu vào không hợp lệ; mã lõi không cần lặp lại kiểm tra định dạng ở mọi use case.

Ví dụ:

~~~java
CourseCode a = CourseCode.of(" clean-101 ");
CourseCode b = CourseCode.of("CLEAN-101");
CourseCode c = CourseCode.of("JAVA-102");

assert a.equals(b);
assert a.hashCode() == b.hashCode();
assert !a.equals(c);
~~~

Hạn chế đáng chú ý: `toUpperCase(Locale.ROOT)` là quy tắc case folding **do nghiệp vụ mã khóa học cho phép**, không được áp dụng tùy tiện cho email, mật khẩu hoặc định danh bên thứ ba. Thao tác chuẩn hóa có thể làm hai chuỗi đầu vào trở thành cùng một giá trị; đó phải là quyết định có chủ đích, đồng bộ giữa giao diện, database và các hệ thống tích hợp.

## 6. Dùng record cho giá trị cấu thành từ các thành phần bất biến

Java `record` phù hợp với nhiều Value Object vì tự sinh constructor/các accessor, `equals`, `hashCode` và `toString` dựa trên các component. **Record không tự kiểm tra nghiệp vụ hoặc deep copy**; ta vẫn phải viết validation và chuẩn hóa khi cần.

### 6.1. Money: cả số tiền và đơn vị tiền tệ cùng quyết định equality

Ví dụ lưu tiền bằng **số nguyên đơn vị nhỏ nhất đã được thống nhất** cho từng loại tiền, tránh cộng `double` trực tiếp khi cần tính chính xác:

File minh họa **src/main/java/example/domain/Money.java**:

~~~java
package example.domain;

import java.util.Currency;
import java.util.Locale;
import java.util.Objects;

public record Money(long minorUnits, String currencyCode) {
    public Money {
        Objects.requireNonNull(currencyCode, "currencyCode");
        currencyCode = currencyCode.strip().toUpperCase(Locale.ROOT);
        Currency.getInstance(currencyCode); // Xác nhận mã ISO hợp lệ.
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currencyCode.equals(other.currencyCode)) {
            throw new IllegalArgumentException("CURRENCY_MISMATCH");
        }
        return new Money(
            Math.addExact(minorUnits, other.minorUnits),
            currencyCode
        );
    }
}
~~~

~~~java
Money x = new Money(100_000, "vnd");
Money y = new Money(100_000, "VND");
Money usd = new Money(100_000, "USD");

assert x.equals(y);           // true: cùng số tiền và tiền tệ đã chuẩn hóa
assert x.hashCode() == y.hashCode();
assert !x.equals(usd);        // Không được bỏ qua đơn vị tiền tệ
~~~

Với `Money`, miền phải định nghĩa rõ **đơn vị nhỏ nhất của từng loại tiền** và cách chuyển đổi từ API/UI, chẳng hạn VND không có phần thập phân thông thường, còn USD thường có cent. `Money(100, "USD")` trong cách biểu diễn này có nghĩa 100 cent, không phải 100 đô la. Đây là hợp đồng lưu trữ và chuyển đổi dữ liệu cần được adapter tuân thủ. `Math.addExact` phát hiện tràn `long`; nếu nghiệp vụ có số quá lớn, hãy chọn biểu diễn khác.

Giá trị âm có thể có ý nghĩa đối với hoàn tiền hoặc điều chỉnh số dư. Nếu miền chỉ chấp nhận **giá bán không âm**, có thể tạo một Value Object `NonNegativePrice` riêng hoặc kiểm tra bất biến của giá bán tại vị trí thích hợp, thay vì mặc định mọi `Money` đều phải dương.

### 6.2. Bẫy BigDecimal: compareTo và equals không cùng ngữ nghĩa

~~~java
BigDecimal a = new BigDecimal("10.0");
BigDecimal b = new BigDecimal("10.00");

assert a.compareTo(b) == 0; // Bằng nhau về giá trị số học
assert !a.equals(b);        // Khác scale: equals của BigDecimal là false
~~~

Vì `BigDecimal.equals` có xét **scale**, hai số bằng nhau về số học có thể được xem là khác nhau trong `HashSet`. Nếu Value Object chọn `compareTo() == 0` cho equality nhưng dùng `BigDecimal.hashCode()` nguyên bản, nó có thể **vi phạm hợp đồng equals/hashCode**.

Các hướng giải quyết thường gặp là **chuẩn hóa scale theo quy tắc miền** trước khi lưu (ví dụ `setScale(2, RoundingMode.UNNECESSARY)` nếu nghiệp vụ cố định hai chữ số thập phân), sử dụng `stripTrailingZeros()` khi phù hợp, hoặc biểu diễn tiền bằng số nguyên đơn vị nhỏ nhất như trên. Mỗi lựa chọn cần kiểm tra riêng với loại tiền, cách làm tròn và các giá trị như `0`, `1000`, số âm. Không ép mọi loại tiền về đúng hai chữ số thập phân.

## 7. Value Object tổng hợp: List, Set và ý nghĩa của thứ tự

Giả sử một **lộ trình học** là danh sách mã khóa học theo thứ tự bắt buộc. Khi đó hai lộ trình có cùng các mã nhưng **khác thứ tự** không bằng nhau.

File minh họa **src/main/java/example/domain/LearningPath.java**:

~~~java
package example.domain;

import java.util.HashSet;
import java.util.List;
import java.util.Objects;

public record LearningPath(List<CourseCode> courses) {
    public LearningPath {
        Objects.requireNonNull(courses, "courses");
        courses = List.copyOf(courses); // Snapshot cấu trúc bất biến.
        if (courses.isEmpty()) {
            throw new IllegalArgumentException("EMPTY_LEARNING_PATH");
        }
        if (new HashSet<>(courses).size() != courses.size()) {
            throw new IllegalArgumentException("DUPLICATE_COURSE");
        }
    }
}
~~~

`CourseCode` là Value Object bất biến nên danh sách sau khi được `List.copyOf` sẽ giữ nguyên giá trị. Record sinh equality/hash theo `List.equals`/`List.hashCode`, có xét **vị trí các phần tử**.

~~~java
List<CourseCode> source = new ArrayList<>(
    List.of(CourseCode.of("CLEAN-101"))
);

LearningPath path = new LearningPath(source);
source.add(CourseCode.of("JAVA-102"));

assert path.courses().size() == 1; // Không đổi theo source.
~~~

Nếu miền định nghĩa tập kỹ năng **không quan tâm thứ tự**, có thể chọn `Set<SkillCode>` với snapshot bất biến thay vì `List`. Tuy nhiên, `Set.copyOf` có thể loại bỏ phần tử trùng, nên nếu duplicate là đầu vào sai cần kiểm tra trước. **Thứ tự, trùng lặp và cách chuẩn hóa là quyết định về ngữ nghĩa giá trị**, không phải chỉ là chuyện cấu trúc dữ liệu.

## 8. Mảng và dữ liệu nhị phân: phải sao chép và so sánh theo nội dung

Một `record Digest(byte[] bytes)` không tự trở thành Value Object đúng nghĩa: mảng Java có thể bị sửa; so sánh mảng bằng `equals` mặc định dựa trên identity, không phải nội dung. Cần bảo vệ cả **đầu vào**, **đầu ra** lẫn **equality/hash**.

File minh họa **src/main/java/example/domain/ContentDigest.java**:

~~~java
package example.domain;

import java.util.Arrays;
import java.util.Objects;

public final class ContentDigest {
    private final byte[] bytes;

    public ContentDigest(byte[] bytes) {
        this.bytes = Objects.requireNonNull(bytes, "bytes").clone();
    }

    public byte[] bytes() {
        return bytes.clone(); // Không làm lộ mảng nội bộ.
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        return other instanceof ContentDigest that &&
            Arrays.equals(bytes, that.bytes);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(bytes);
    }
}
~~~

~~~java
byte[] raw = { 1, 2, 3 };
ContentDigest original = new ContentDigest(raw);
raw[0] = 99;

byte[] exposed = original.bytes();
exposed[1] = 88;

ContentDigest same = new ContentDigest(new byte[] { 1, 2, 3 });
assert original.equals(same);
assert original.hashCode() == same.hashCode();
~~~

Với kiểu dữ liệu nhạy cảm như token xác thực hoặc mật khẩu, **không sử dụng ví dụ `equals` này như một thiết kế bảo mật**: có thể cần so sánh theo thời gian hằng, lưu bí mật và quản lý vòng đời bộ nhớ riêng. `hashCode()` của Java cũng **không phải hàm băm mật mã** để kiểm chứng nội dung, chữ ký số hay tính toàn vẹn trước đối thủ.

## 9. Liên hệ Dependency Rule: Value Object ở vòng trong, mapper ở vòng ngoài

Value Object là **ngôn ngữ và quy tắc của miền**. Controller, ORM, serializer hay API client không nên quyết định ngẫu nhiên ý nghĩa equality của nó.

~~~mermaid
flowchart LR
    Request["HTTP JSON / path"] --> Controller["HTTP controller<br/>input adapter"]
    Controller -->|"CourseCode.of(raw)"| UseCase["Use case"]
    UseCase -->|"CourseCode"| RepositoryPort["CourseCatalog port<br/>do core sở hữu"]
    RepositoryAdapter["SQL repository adapter"] -. "implements" .-> RepositoryPort
    RepositoryAdapter --> DB[("Database VARCHAR")]
    UseCase --> Domain["CourseCode / Money<br/>Value Objects ở core"]
~~~

Ví dụ một hợp đồng use case có thể dùng `CourseCode` thay vì một chuỗi tuỳ ý:

~~~java
// Các kiểu ở core/application, không phụ thuộc ORM.
public record FindCourseCommand(CourseCode code) {}

public interface CourseCatalog {
    Optional<CourseSummary> findByCode(CourseCode code);
}

public record CourseSummary(CourseCode code, String title) {}
~~~

**Dòng dữ liệu ở hai phía của ranh giới:**

1. **HTTP adapter:** đọc chuỗi từ URL/body, xử lý lỗi hình dạng request, gọi `CourseCode.of(raw)`; lỗi đầu vào có thể ánh xạ thành HTTP 400 theo hợp đồng API.
2. **Use case:** nhận `CourseCode` đã hợp lệ, dùng equality và các phương thức nghiệp vụ của nó; không biết HTTP hay tên cột database.
3. **Repository adapter:** dùng `code.value()` để gán tham số SQL, ánh xạ giá trị đọc từ cột về `CourseCode.of(row.course_code)`; xử lý dữ liệu không phù hợp schema một cách rõ ràng.
4. **Composition root:** lắp repository adapter vào use case qua interface `CourseCatalog`.

Một nguyên tắc quan trọng: nếu mã khóa học là **duy nhất theo giá trị đã chuẩn hóa**, ngoài equality trong bộ nhớ, database phải có **unique constraint hoặc chỉ mục tương thích cùng chính sách chuẩn hóa**. `HashSet` trong use case không thể ngăn hai transaction đồng thời tạo hai dòng trùng giá trị ở database.

### 9.1. Chọn chỗ kiểm tra invariant

| Kiểm tra | Nơi chịu trách nhiệm chính |
| --- | --- |
| Chuỗi `CourseCode` đúng định dạng và chuẩn hóa | Factory/constructor của Value Object trong domain |
| Cộng `Money` khác currency bị từ chối | Phương thức của Value Object |
| Học viên có được ghi danh khóa học không | Entity/use case theo chính sách ứng dụng |
| Mã khóa học chưa tồn tại khi tạo mới, bảo vệ tranh chấp | Use case + repository/unique constraint và transaction thích hợp |
| JSON thiếu field hoặc không parse được | HTTP adapter; domain vẫn bảo vệ trạng thái khi được gọi từ nguồn khác |
| Cột database đổi tên hoặc mã enum khác | Persistence adapter/mapping, không sửa equality của Value Object tùy tiện |

Một mapper có thể chuyển representation, nhưng **không được tạo Value Object chưa hợp lệ bằng cách bỏ qua factory**. Nếu database chứa giá trị cũ không hợp lệ, cần quy tắc migration/compatibility rõ ràng, tránh âm thầm đưa trạng thái sai vào core.

## 10. Kiểm thử đúng hợp đồng, không chỉ kiểm tra một ví dụ bằng nhau

Những bài test quan trọng cho Value Object gồm: validation, canonicalization, bất biến, các thuộc tính của `equals`, mối liên hệ với `hashCode` và hành vi trong bộ sưu tập hash. Mã dưới đây dùng **JUnit 5 và Java 17**; các class ở các mục trước là file nguồn tương ứng.

File minh họa **src/test/java/example/domain/ValueObjectsTest.java**:

~~~java
package example.domain;

import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ValueObjectsTest {
    @Test
    void courseCodeRespectsEqualityContract() {
        CourseCode a = CourseCode.of(" clean-101 ");
        CourseCode b = CourseCode.of("CLEAN-101");
        CourseCode c = CourseCode.of("Clean-101");
        CourseCode different = CourseCode.of("JAVA-102");

        assertEquals(a, a);             // Reflexive
        assertEquals(a, b);             // Cùng giá trị chuẩn hóa
        assertEquals(b, a);             // Symmetric
        assertEquals(b, c);
        assertEquals(a, c);             // Transitive
        assertNotEquals(a, different);
        assertNotEquals(a, null);
        assertEquals(a.hashCode(), b.hashCode());
        assertEquals(a.hashCode(), c.hashCode());
        assertEquals(a, b);             // Consistent khi state không đổi
    }

    @Test
    void hashCollectionsSeeEquivalentValuesAsSameKey() {
        Set<CourseCode> set = new HashSet<>();
        assertTrue(set.add(CourseCode.of("clean-101")));
        assertFalse(set.add(CourseCode.of(" CLEAN-101 ")));
        assertEquals(1, set.size());

        Map<CourseCode, String> catalog = new HashMap<>();
        catalog.put(CourseCode.of("CLEAN-101"), "Clean Architecture");
        assertEquals("Clean Architecture",
            catalog.get(CourseCode.of(" clean-101 ")));
    }

    @Test
    void rejectsInvalidCourseCodeBeforeItEntersDomain() {
        assertThrows(IllegalArgumentException.class,
            () -> CourseCode.of("not a course code"));
        assertThrows(IllegalArgumentException.class,
            () -> CourseCode.of(""));
        assertThrows(NullPointerException.class,
            () -> CourseCode.of(null));
    }

    @Test
    void moneyIncludesCurrencyInEqualityAndAddition() {
        Money vnd1 = new Money(100_000, "vnd");
        Money vnd2 = new Money(100_000, "VND");
        Money usd = new Money(100_000, "USD");

        assertEquals(vnd1, vnd2);
        assertEquals(vnd1.hashCode(), vnd2.hashCode());
        assertNotEquals(vnd1, usd);
        assertEquals(new Money(150_000, "VND"),
            vnd1.plus(new Money(50_000, "VND")));
        assertThrows(IllegalArgumentException.class,
            () -> vnd1.plus(usd));
        assertThrows(ArithmeticException.class,
            () -> new Money(Long.MAX_VALUE, "VND")
                .plus(new Money(1, "VND")));
    }

    @Test
    void learningPathCopiesCollectionAndIsOrderSensitive() {
        CourseCode first = CourseCode.of("CLEAN-101");
        CourseCode second = CourseCode.of("JAVA-102");
        List<CourseCode> source = new ArrayList<>(List.of(first));
        LearningPath path = new LearningPath(source);

        source.add(second);
        assertEquals(List.of(first), path.courses());
        assertThrows(UnsupportedOperationException.class,
            () -> path.courses().add(second));

        assertNotEquals(
            new LearningPath(List.of(first, second)),
            new LearningPath(List.of(second, first)));
        assertThrows(IllegalArgumentException.class,
            () -> new LearningPath(List.of(first, first)));
    }

    @Test
    void digestProtectsItsByteArrayAndUsesContentEquality() {
        byte[] input = { 1, 2, 3 };
        ContentDigest key = new ContentDigest(input);
        Set<ContentDigest> set = new HashSet<>();
        set.add(key);

        input[0] = 9;
        byte[] read = key.bytes();
        read[1] = 8;

        ContentDigest same = new ContentDigest(new byte[] { 1, 2, 3 });
        assertEquals(key, same);
        assertEquals(key.hashCode(), same.hashCode());
        assertTrue(set.contains(same));
    }

    @Test
    void bigDecimalNumericCompareIsNotBigDecimalEquals() {
        BigDecimal a = new BigDecimal("10.0");
        BigDecimal b = new BigDecimal("10.00");
        assertEquals(0, a.compareTo(b));
        assertNotEquals(a, b);
    }
}
~~~

Bộ test này có thể chạy bằng công cụ build mà dự án Java đã cấu hình cho JUnit 5. Nếu muốn kiểm tra mạnh hơn với nhiều giá trị, có thể dùng property-based testing để sinh các cặp hoặc bộ ba instance và xác minh symmetry, transitivity, hash consistency. Dù vậy, **một test ngẫu nhiên không thay thế được việc định nghĩa đúng ngữ nghĩa equality**.

Đối với database, cần thêm **integration test** kiểm tra mapping representation, unique constraint và cách dữ liệu được đọc lại qua repository adapter. Những kiểm thử ấy thuộc tầng ngoài; không phải lý do để đưa driver hoặc JPA annotation vào Value Object.

## 11. Những lỗi thường gặp khi thiết kế equality và hashCode

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ override `equals`, quên `hashCode` | Khóa bằng nhau có thể vào các bucket khác nhau | Override cả hai dựa trên cùng giá trị |
| `equals` bỏ qua currency nhưng `hashCode` xét currency | Vi phạm quy tắc equal ⇒ same hash | Chọn đầy đủ component xác định giá trị |
| Dùng `==` cho `String` hoặc `BigDecimal` | So sánh tham chiếu thay vì ngữ nghĩa giá trị | Dùng so sánh phù hợp và chính sách canonical |
| Dùng `BigDecimal.compareTo` trong equals nhưng hashCode của BigDecimal gốc | Hai số cùng nghĩa có thể khác hash | Chuẩn hóa representation hoặc chọn biểu diễn khác |
| Record chứa `List`, `Date`, `byte[]` mutable | Thay đổi ngầm giá trị/hash sau khi làm key | Defensive copy, dùng thành phần bất biến |
| Record chứa mảng và dựa vào equals/hashCode tự sinh | Mảng được so sánh theo identity | Lớp riêng với `Arrays.equals`/`Arrays.hashCode` |
| Chuẩn hóa khác nhau giữa create, load DB và API | Hai dữ liệu cùng nghĩa thành hai khóa khác nhau | Một factory canonical của core; adapter dùng thống nhất |
| Dùng `double` cho tiền hoặc so sánh gần đúng bất cẩn | Sai lệch làm tròn; khó đảm bảo equality/hash bền vững | Minor units hoặc decimal cùng quy tắc scale |
| Kế thừa class rồi bổ sung trường vào equals | Dễ phá symmetry/transitivity giữa lớp cha/con | Ưu tiên `final` class hoặc `record` |
| Dùng `hashCode` như mã định danh lưu trữ hay mã băm an toàn | Va chạm; thay đổi cách triển khai/hash giữa phiên bản | Dùng ID nghiệp vụ hoặc hash mật mã được thiết kế riêng |

### 11.1. Không dùng equals để quyết định mọi phép so sánh

Cần phân biệt **bằng nhau hoàn toàn theo miền** với **so sánh thứ tự hoặc tương đương theo một tiêu chí**:

- Hai `Money` có thể so sánh thứ tự chỉ khi cùng currency.
- Hai giá trị tiền tệ khác currency có thể được quy đổi qua tỷ giá, nhưng kết quả quy đổi là **hành vi có đầu vào tỷ giá và thời điểm**, không phải định nghĩa equality toàn cục.
- Hai đối tượng có điểm kiểm tra chênh nhau 0,01 có thể “gần nhau” khi hiển thị, nhưng không vì thế mà `equals` tự dùng một epsilon. Quan hệ “gần bằng” thường **không bắc cầu**, nên không phù hợp làm nền tảng cho `equals/hashCode`.

Ví dụ: với ngưỡng 0,1, `a = 0.00` gần `b = 0.08`, `b` gần `c = 0.16`, nhưng `a` không gần `c`. Nếu dùng “gần” làm `equals`, tính **transitive** bị phá.

### 11.2. Hash code ổn định có nghĩa gì?

Đối với Value Object bất biến, cùng một instance phải trả hash nhất quán **trong thời gian nó được sử dụng**. Không được xem `Object.hashCode()` là serializable key ổn định cho cache phân tán, database, chữ ký hay hợp đồng API. Việc thay cấu trúc Value Object, thuật toán hash hoặc phiên bản phần mềm có thể thay đổi hash.

Nếu cần một mã hash của nội dung để lưu lâu dài, đó là một bài toán riêng: phải định nghĩa **serialization chuẩn, thuật toán băm mật mã, encoding và versioning**. Đừng lấy trực tiếp `hashCode()` của Java cho mục đích này.

## 12. Quy trình thiết kế Value Object trong hệ thống thực tế

Một quy trình có thể áp dụng khi tái cấu trúc code hiện có:

1. **Phỏng vấn miền nghiệp vụ:** hai giá trị được coi là bằng nhau khi nào? Có phân biệt chữ hoa/thường, thứ tự, đơn vị hay scale không? Không suy từ kiểu dữ liệu ban đầu.
2. **Chọn representation nội bộ:** String canonical, số nguyên minor units, LocalDate hay danh sách các Value Object bất biến. Chỉ giữ trường cần cho ngữ nghĩa giá trị.
3. **Bảo vệ bất biến lúc khởi tạo:** validate, canonicalize, defensive copy; không tạo setter cho dữ liệu làm nên giá trị.
4. **Xác định equality trước khi tính hash:** liệt kê chính xác các thành phần được so sánh, rồi dùng cùng thành phần để tính hash.
5. **Làm rõ hành vi nghiệp vụ:** phép cộng, chuyển đổi, tạo biến thể mới nên tạo instance mới và bảo vệ đơn vị/quy tắc.
6. **Kiểm thử hợp đồng:** reflexive, symmetric, transitive, null, consistency, equals ⇒ hash; dùng `HashSet`/`HashMap`, kiểm tra việc sửa nguồn mutable không ảnh hưởng key.
7. **Kiểm thử adapter và lưu trữ:** cách serialize và load có khôi phục cùng giá trị canonical không, schema/unique index có cùng ngữ nghĩa không?
8. **Kiểm tra phụ thuộc:** Value Object trong core không import HTTP framework, ORM hoặc SDK; adapter chuyển đổi chi tiết công nghệ tại boundary.

### Câu hỏi vận dụng

1. Một hệ thống coi `CourseCode("clean-101")` và `CourseCode("CLEAN-101")` là cùng mã. Nên chuẩn hóa ở đâu, `equals/hashCode` dựa trên trường nào?
2. Vì sao `record Tags(List<String> tags)` có thể không an toàn khi dùng làm khóa HashMap?
3. Nếu `equals` của `Money` so sánh chỉ số tiền nhưng `hashCode` gồm cả currency, tính chất nào bị vi phạm?
4. Vì sao không được thay `equals` bằng so sánh hai số thực có sai số dưới 0,1?
5. Hai entity `Enrollment` có cùng học viên, khóa học và trạng thái nhưng khác ID. Có nên dùng Value Object equality để khẳng định chúng là cùng một entity không?
6. Thay `PostgreSQL` bằng một database khác có nên làm thay đổi `CourseCode.equals()` không? Phần nào chịu trách nhiệm mapping representation?

**Gợi ý:** (1) factory trong core, dựa trên canonical value; (2) List bên trong mutable làm thay đổi hash; (3) equal ⇒ same hash; (4) quan hệ gần bằng không bắc cầu; (5) không, entity có identity riêng; (6) không, persistence adapter đổi cách ánh xạ còn chính sách giá trị giữ nguyên.

## 13. Kết luận

Một **Value Object** tốt làm cho ngữ nghĩa miền trở nên tường minh: dữ liệu được kiểm tra và chuẩn hóa khi khởi tạo, trạng thái bất biến trong suốt vòng đời, và hai instance bằng nhau khi **cùng giá trị nghiệp vụ**. Trong Java, `equals` phải tuân thủ các tính chất bình đẳng; `hashCode` phải dùng cùng ngữ nghĩa để các cấu trúc hash hoạt động đúng.

Khi Value Object thuộc vòng trong của Clean Architecture, controller và persistence adapter chỉ chịu trách nhiệm chuyển đổi representation qua boundary. Cách tách này giúp entity và use case nhận những dữ liệu đáng tin cậy hơn, giảm lỗi so sánh và thay đổi ngầm, đồng thời cho phép thay framework, cơ sở dữ liệu hoặc giao thức mà không viết lại quy tắc giá trị cốt lõi.
