# Lỗi biên dịch và kiểm thử trạng thái khi constructor thất bại

Flexible Constructor Bodies cho phép đặt một số câu lệnh trước lời gọi constructor tường minh `super(...)` hoặc `this(...)`. Từ **Java 25**, đây là tính năng ngôn ngữ đã ổn định theo JEP 513; mã Java 25 trở lên sử dụng trực tiếp, không cần bật preview. Bài này tập trung vào hai việc khi áp dụng tính năng: nhận diện lỗi biên dịch trong phần chạy sớm của constructor và kiểm thử những gì đã xảy ra khi quá trình khởi tạo kết thúc bằng exception.

## 1. Phân biệt prologue và epilogue

Khi constructor có lời gọi `super(...)` hoặc `this(...)`, phần câu lệnh đứng trước lời gọi đó được gọi là **prologue**. Phần đứng sau lời gọi là **epilogue**. Các biểu thức dùng làm đối số cho lời gọi constructor cũng thuộc *early construction context* (ngữ cảnh khởi tạo sớm).

~~~java
class AccountBase {
    AccountBase(String id) {
        System.out.println("Base constructor: " + id);
    }
}

class Account extends AccountBase {
    private final String id;

    Account(String rawId) {
        String normalized = rawId.strip();          // Prologue
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("id must not be blank");
        }
        this.id = normalized;                       // Gán field blank
        super(normalized);                           // Constructor invocation
        System.out.println("Account is ready");     // Epilogue
    }
}
~~~

Prologue hữu ích khi cần xác thực tham số, chuẩn hóa dữ liệu, tính đối số cho superclass hoặc gán field của chính lớp trước khi constructor cha chạy. Điều này có thể ngăn constructor cha gọi một method được override và nhìn thấy field của lớp con vẫn mang giá trị mặc định như `0`, `false` hoặc `null`.

Nếu constructor không có lời gọi tường minh `this(...)` hoặc `super(...)`, Java chèn lời gọi `super()` ngầm định. Khi đó prologue rỗng và toàn bộ câu lệnh được viết trong thân constructor thuộc epilogue. Muốn thực hiện kiểm tra trước constructor cha, hãy viết lời gọi constructor tường minh sau các câu lệnh chuẩn bị.

## 2. Những lỗi biên dịch thường gặp

Các câu lệnh trong prologue và đối số của lời gọi constructor nằm trong early construction context. Trình biên dịch giới hạn việc truy cập instance đang được tạo để ngăn code đọc hoặc làm lộ một đối tượng chưa hoàn tất.

| Thao tác trong prologue | Kết quả | Lý do |
|---|---|---|
| Đọc field của instance hiện tại, kể cả viết tên field trực tiếp | Lỗi biên dịch | Instance chưa qua lời gọi constructor cha hoặc constructor được ủy quyền |
| Gọi instance method của chính lớp | Lỗi biên dịch | Method có thể quan sát hoặc làm lộ trạng thái chưa hoàn tất |
| Dùng `this` như một giá trị, truyền `this` vào hàm hoặc in `this` | Lỗi biên dịch | Đây là cách tham chiếu đến instance đang được tạo |
| Đọc field hoặc gọi method qua `super` | Lỗi biên dịch | Phần superclass của instance chưa được khởi tạo |
| Tạo một instance của inner class cần instance hiện tại làm enclosing instance | Lỗi biên dịch | Việc tạo inner class sẽ dùng instance hiện tại quá sớm |
| Gán một field của chính lớp chưa có initializer bằng phép gán đơn `=` | Được phép | Đây là ngoại lệ có chủ đích của Flexible Constructor Bodies |
| Gán field đã có initializer trong khai báo | Lỗi biên dịch | Initializer của field chạy sau constructor cha và sẽ ghi đè giá trị gán sớm |
| Gọi static method hoặc thao tác trên tham số/đối tượng độc lập | Được phép | Không cần truy cập instance đang được tạo |
| Kiểm tra điều kiện rồi ném exception | Được phép | Có thể từ chối dữ liệu trước khi chạy constructor cha |

### Đọc field hoặc gọi instance method quá sớm

Ví dụ sau không hợp lệ:

~~~java
class Parent {
    Parent(int code) {}
}

class InvalidChild extends Parent {
    private int code;

    InvalidChild(int code) {
        int previous = this.code;   // Compile-time error: đọc field của instance
        validate();                 // Compile-time error: gọi instance method
        super(code);
    }

    private void validate() {}
}
~~~

Tên field viết trực tiếp cũng không làm thay đổi quy tắc:

~~~java
class InvalidChild extends Parent {
    private int code;

    InvalidChild(int value) {
        int previous = code;        // Compile-time error: đọc instance field
        super(value);
    }
}
~~~

Cách sửa là thực hiện việc đọc field hoặc gọi instance method sau `super(...)`. Nếu cần tính dữ liệu trước đó, hãy dựa trên tham số, biến local hoặc một static helper.

### Phân biệt gán field với đọc field

Prologue được phép gán field instance do chính lớp khai báo, miễn field đó **không có initializer trong khai báo**. Dùng phép gán đơn; các phép như `++`, `+=` cần đọc giá trị cũ nên không phù hợp.

Phép gán này phải nằm trực tiếp trong prologue hoặc biểu thức constructor invocation; không bọc nó trong lambda hay inner-class declaration nằm trong early construction context.

~~~java
class SafeChild extends Parent {
    private final int storedCode;   // Blank final field, chưa có initializer

    SafeChild(int code) {
        if (code < 0) {
            throw new IllegalArgumentException("code must be non-negative");
        }
        this.storedCode = code;     // Hợp lệ: chỉ gán field
        super(code);
    }
}
~~~

Field có initializer không thể được gán lại trong prologue:

~~~java
class InvalidChild extends Parent {
    private int storedCode = 0;

    InvalidChild(int code) {
        this.storedCode = code;     // Compile-time error
        super(code);
    }
}
~~~

Cũng không thể dùng prologue để gán field kế thừa từ superclass. Ngoại lệ chỉ áp dụng cho field instance được khai báo trong chính lớp đang xây dựng.

Với field `final`, trình biên dịch vẫn áp dụng quy tắc *definite assignment*: field blank final phải được gán đúng một lần trên mọi đường thực thi kết thúc constructor bình thường. Nếu field chỉ được gán trong một nhánh có thể bỏ qua, hoặc đã được gán trước một lời gọi `this(...)` rồi constructor được ủy quyền lại gán lần nữa, chương trình sẽ bị từ chối khi biên dịch.

### Lời gọi constructor, nhánh điều kiện và constructor chaining

Một constructor có tối đa một lời gọi constructor tường minh. Lời gọi đó là `this(...)` để ủy quyền cho constructor khác trong cùng lớp hoặc `super(...)` để gọi constructor của lớp cha trực tiếp. Không đặt lời gọi trong `if`, vòng lặp hoặc gọi cả hai dạng trong cùng một constructor.

~~~java
class InvalidChild extends Parent {
    InvalidChild(int code) {
        if (code < 0) {
            super(-code);           // Không hợp lệ: constructor invocation trong nhánh
        }
        super(code);                // Không hợp lệ: lời gọi thứ hai
    }
}
~~~

Chuỗi `this(...)` gọi vòng lại chính constructor ban đầu, trực tiếp hoặc gián tiếp, cũng là lỗi biên dịch. Nếu dùng `this(...)`, các câu lệnh prologue chạy trước khi constructor được ủy quyền bắt đầu; phần khởi tạo field và instance initializer của lớp chỉ diễn ra một lần khi chuỗi constructor đi tới superclass thành công.

Constructor không được chứa câu lệnh `return`. Ngoài các giới hạn riêng của early construction context, các quy tắc thông thường vẫn áp dụng: lời gọi phải chọn được constructor có thể truy cập, đối số phải tương thích kiểu và checked exception phát sinh phải được bắt hoặc khai báo trong `throws`.

### Trường hợp record và inner class

Record có quy tắc constructor riêng. Constructor không canonical phải có lời gọi ủy quyền `this(...)` tới một constructor khác trong cùng record; chuỗi ủy quyền cuối cùng đi tới canonical constructor. Prologue của constructor không canonical có thể kiểm tra hoặc chuẩn bị dữ liệu trước lời gọi này. Record constructor không gọi `super(...)`, còn canonical constructor không dùng lời gọi constructor tường minh.

Với inner class, không tạo instance của inner class cần instance đang được khởi tạo làm enclosing instance ngay trong prologue. Ngữ cảnh khởi tạo sớm vẫn có thể truy cập instance của lớp bao ngoài nếu đó là một instance khác với instance đang được tạo.

## 3. Thứ tự thực thi khi constructor thất bại

Java cấp phát vùng nhớ và đặt các instance field về giá trị mặc định trước khi chạy constructor. Việc cấp phát không đồng nghĩa đối tượng đã được khởi tạo hoàn tất. Khi có lời gọi constructor tường minh, quá trình khởi tạo đi theo thứ tự sau cho từng lớp:

~~~mermaid
flowchart TD
    A["Cấp phát object; field nhận giá trị mặc định"] --> B["Chạy prologue"]
    B --> C{"Prologue hoàn tất?"}
    C -- "Không" --> X["Ném exception; dừng constructor"]
    C -- "Có" --> D["Đánh giá đối số và gọi super(...) hoặc this(...)"]
    D --> E{"Constructor được gọi hoàn tất?"}
    E -- "Không" --> Y["Ném exception; dừng chuỗi constructor"]
    E -- "Có, gọi super(...)" --> F["Chạy instance field initializers và initializer blocks"]
    E -- "Có, gọi this(...)" --> H["Trở về epilogue của constructor gọi this(...)"]
    F --> G{"Initializers hoàn tất?"}
    G -- "Không" --> Z["Ném exception; bỏ phần còn lại"]
    G -- "Có" --> H
    H --> I{"Epilogue hoàn tất?"}
    I -- "Có" --> J["Constructor hoàn tất; new trả về reference"]
    I -- "Không" --> K["Ném exception; new không trả về reference"]
~~~

Bảng dưới đây mô tả điều còn có thể xảy ra sau mỗi điểm thất bại:

| Điểm phát sinh exception | Phần đã chạy | Phần bị bỏ qua |
|---|---|---|
| Prologue | Các câu lệnh prologue đứng trước câu lệnh ném exception | Lời gọi `super(...)`/`this(...)`, instance initializers và epilogue của constructor hiện tại |
| Đánh giá qualifier hoặc đối số của lời gọi constructor | Prologue và các biểu thức qualifier/đối số đã được đánh giá trước lỗi | Thân constructor đích; các initializer của lớp hiện tại và epilogue |
| Constructor cha thất bại | Prologue của lớp con và những phần của chuỗi constructor cha đã chạy trước lỗi | Instance initializers và epilogue của lớp con |
| Instance field initializer hoặc instance initializer thất bại | Constructor cha đã hoàn tất và các initializer đứng trước lỗi | Các initializer đứng sau lỗi và epilogue |
| Epilogue thất bại | Constructor cha và tất cả instance initializers của lớp hiện tại đã hoàn tất; các câu lệnh epilogue đứng trước lỗi đã chạy | Phần epilogue còn lại và việc trả reference từ biểu thức `new` |

Một exception làm constructor hoàn tất bất thường sẽ truyền ngược theo chuỗi lời gọi. Các side effect đã xảy ra vẫn tồn tại: ghi log, cập nhật bộ đếm, ghi dữ liệu vào collection hoặc thao tác trên tài nguyên bên ngoài không tự được rollback. Nếu constructor cha đã mở tài nguyên rồi ném exception, lớp con không có cơ hội chạy epilogue để đóng tài nguyên đó. Vì vậy, constructor cha cần tự quản lý tài nguyên mà nó mở; các thao tác có vòng đời dài nên được thiết kế với API quản lý tài nguyên rõ ràng.

Khi biểu thức `new Child(...)` ném exception, biểu thức không tạo ra giá trị reference để gán cho biến đích. Tuy nhiên, không nên coi đây là một transaction: một reference vẫn có thể bị rò rỉ nếu constructor cha gọi method được override hoặc chủ động đưa object đang xây dựng ra bên ngoài. Tránh công bố instance đang xây dựng và hạn chế gọi method có thể override trong constructor.

## 4. Kiểm thử constructor thất bại bằng trace

Thông thường, test không thể đọc field của object mà biểu thức `new` đã không trả về. Thay vào đó, hãy kiểm tra ba loại bằng chứng có thể quan sát độc lập:

- Exception đúng loại và đúng thông điệp được ném ra.
- Các sự kiện trước điểm lỗi đã xảy ra theo đúng thứ tự.
- Những giai đoạn sau điểm lỗi không chạy.

Có thể dùng một trace nhỏ trong test để ghi lại từng giai đoạn. Ví dụ sau dùng JUnit Jupiter; các biến điều khiển lỗi chỉ phục vụ minh họa test và nên được cô lập giữa các test.

### Mã được kiểm thử

~~~java
import java.util.ArrayList;
import java.util.List;

final class ConstructorTrace {
    static final List<String> events = new ArrayList<>();
    static boolean failInSuper;
    static boolean failInInitializer;
    static boolean failInEpilogue;

    static void record(String event) {
        events.add(event);
    }

    static void reset() {
        events.clear();
        failInSuper = false;
        failInInitializer = false;
        failInEpilogue = false;
    }
}

class Parent {
    Parent(int value) {
        ConstructorTrace.record("super");
        if (ConstructorTrace.failInSuper) {
            throw new IllegalStateException("super failed");
        }
    }
}

class Child extends Parent {
    private final int value;

    {
        ConstructorTrace.record("initializer");
        if (ConstructorTrace.failInInitializer) {
            throw new IllegalStateException("initializer failed");
        }
    }

    Child(int value) {
        ConstructorTrace.record("prologue");

        if (value < 0) {
            throw new IllegalArgumentException("negative value");
        }

        this.value = value;
        super(value);

        ConstructorTrace.record("epilogue");
        if (ConstructorTrace.failInEpilogue) {
            throw new IllegalStateException("epilogue failed");
        }
    }

    int value() {
        return value;
    }
}
~~~

Trong constructor `Child`, `value` là blank final field nên được gán trong prologue. Các lời gọi `ConstructorTrace.record(...)` là static method; chúng không truy cập instance đang được tạo. Instance initializer của `Child` chỉ chạy sau khi constructor cha hoàn tất bình thường.

### Các test theo từng điểm thất bại

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ChildConstructorTest {

    @BeforeEach
    void resetTrace() {
        ConstructorTrace.reset();
    }

    @Test
    void prologueFailureStopsBeforeSuperclass() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> new Child(-1)
        );

        assertEquals("negative value", error.getMessage());
        assertEquals(List.of("prologue"), ConstructorTrace.events);
    }

    @Test
    void superclassFailureSkipsSubclassInitializersAndEpilogue() {
        ConstructorTrace.failInSuper = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("super failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super"),
                ConstructorTrace.events
        );
    }

    @Test
    void initializerFailureSkipsEpilogue() {
        ConstructorTrace.failInInitializer = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("initializer failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super", "initializer"),
                ConstructorTrace.events
        );
    }

    @Test
    void epilogueFailureOccursAfterInitializers() {
        ConstructorTrace.failInEpilogue = true;

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> new Child(13)
        );

        assertEquals("epilogue failed", error.getMessage());
        assertEquals(
                List.of("prologue", "super", "initializer", "epilogue"),
                ConstructorTrace.events
        );
    }

    @Test
    void successfulConstructionRunsEveryStage() {
        Child child = new Child(7);

        assertEquals(7, child.value());
        assertEquals(
                List.of("prologue", "super", "initializer", "epilogue"),
                ConstructorTrace.events
        );
    }
}
~~~

Các kỳ vọng trong test:

| Kịch bản | Trace mong đợi | Kết luận |
|---|---|---|
| Tham số âm | `prologue` | Validation thất bại trước khi gọi superclass |
| Superclass ném exception | `prologue → super` | Initializer và epilogue của subclass không chạy |
| Instance initializer ném exception | `prologue → super → initializer` | Các initializer tiếp theo và epilogue không chạy |
| Epilogue ném exception | `prologue → super → initializer → epilogue` | Các giai đoạn trước đã hoàn tất |
| Constructor thành công | `prologue → super → initializer → epilogue` | Instance được trả về và field có thể được đọc bình thường |

Trace là trạng thái bên ngoài instance nên vẫn đọc được sau khi constructor thất bại. Nếu cần kiểm tra việc một dependency được gọi hay tài nguyên được đóng, có thể thay trace bằng mock, spy hoặc fake tương ứng. Không nên thêm getter hoặc cơ chế rò rỉ `this` chỉ để đọc field của object đã khởi tạo thất bại.

## 5. Kiểm thử lỗi biên dịch

Lỗi do early construction context phải được phát hiện ở bước compile. Test runtime không thể chứng minh một đoạn code không hợp lệ, vì chương trình đã không tạo được class file.

Với JDK 25 trở lên, có thể biên dịch mã hợp lệ theo source level 25:

~~~shell
javac --release 25 -d out src/Parent.java src/Child.java
~~~

Để kiểm tra một ví dụ cố ý không hợp lệ, đặt riêng ví dụ đó trong một source file và xác nhận trình biên dịch trả mã thoát khác 0. Không gộp mã sai vào source set chạy test thông thường. Nếu dùng build tool, đặt source/release tương ứng ở cấu hình compile của module và giữ các compile-fail sample trong một tác vụ kiểm tra riêng.

Nên chia xác minh thành hai lớp:

1. **Compile-time checks:** field read, instance method, `this` escape, `super` access, gán field đã có initializer, gán blank final sai đường điều khiển và constructor chaining vòng.
2. **Runtime tests:** exception ở prologue, constructor cha, instance initializer và epilogue; thứ tự side effect; trạng thái dependency và tài nguyên.

Không nên kiểm tra nguyên văn thông báo lỗi của `javac` như một hợp đồng ổn định giữa các bản JDK. Hãy kiểm tra việc biên dịch thành công hoặc thất bại; chỉ đối chiếu nội dung diagnostic khi cần hỗ trợ một compiler cụ thể.

## 6. Checklist khi review

- [ ] Mã được biên dịch bằng JDK 25 trở lên và không bật preview cho Flexible Constructor Bodies.
- [ ] Prologue chỉ xác thực/thực hiện tính toán độc lập, gọi static helper hoặc gán blank field của chính lớp.
- [ ] Không đọc field, gọi instance method, dùng `super` để truy cập member hoặc làm lộ `this` trong early construction context.
- [ ] Field blank final được gán đúng một lần trên mọi đường kết thúc constructor bình thường.
- [ ] Mỗi constructor chỉ có tối đa một lời gọi `this(...)` hoặc `super(...)`; chuỗi `this(...)` không đệ quy.
- [ ] Constructor cha và initializer tự xử lý side effect/tài nguyên nếu chúng có thể ném exception.
- [ ] Test xác nhận loại exception, thông điệp cần thiết và trace tại từng điểm thất bại.
- [ ] Compile-fail samples được kiểm tra riêng, không nằm trong source set chạy test bình thường.

## Tài liệu tham khảo

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Flexible Constructor Bodies — Java SE 26 Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html)
- [Java Language Specification, §8.8.7 — Constructor Body và §8.8.7.1 — Constructor Invocations](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-8.html)
- [Java Language Specification, §12.5 — Creation of New Class Instances](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-12.html)
- [Java Language Specification, §16.9 — Definite Assignment, Constructors, and Instance Initializers](https://docs.oracle.com/en/java/javase/26/docs/specs/jls/jls-16.html)

