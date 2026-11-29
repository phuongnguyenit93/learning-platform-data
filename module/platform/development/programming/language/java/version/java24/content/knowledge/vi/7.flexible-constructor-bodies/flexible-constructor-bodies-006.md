# Tránh trạng thái chưa khởi tạo khi superclass gọi phương thức override

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Thân constructor linh hoạt.
>
> **Mục tiêu:** giải thích vì sao constructor của lớp cha có thể gọi nhầm vào phương thức override khi lớp con chưa khởi tạo xong; sử dụng *flexible constructor bodies* để gán một số field an toàn trước `super(...)`; biết giới hạn của giải pháp và cách thiết kế lớp tránh lỗi ngay từ đầu.

**Trạng thái tính năng tính đến tháng 11/2026:** Java 24 đưa *Flexible Constructor Bodies* vào **preview lần ba**, theo **JEP 492**. Java 25 chuẩn hóa tính năng thành **JEP 513**, và cú pháp này tiếp tục phù hợp với những JDK mới hơn. Vì vậy, ví dụ dùng `this.field = ...;` trước `super();` là kiến thức **có thể áp dụng hiện nay**. Cờ `--enable-preview` chỉ cần khi thực hành mã tương ứng trên JDK 24; **không cần** chỉ để dùng Flexible Constructor Bodies trên JDK 25 trở lên.

Vấn đề trung tâm của bài là một hành vi Java đã tồn tại lâu: **dynamic dispatch vẫn hoạt động trong constructor**. Nếu constructor của superclass gọi một instance method có thể được override, lời gọi có thể đi vào phương thức ở subclass **trước khi field initializer và các câu lệnh sau `super(...)` của subclass thực thi**.

## 1. Vấn đề: đối tượng đã được tạo bộ nhớ nhưng chưa hoàn tất khởi tạo

Xét hai lớp sau. Đoạn mã có thể biên dịch từ Java 8 trở lên; nó **minh họa lỗi thiết kế**, không dùng tính năng mới:

```java
public class BeforeFix {
    static class BaseView {
        BaseView() {
            render(); // Gọi method có thể override ngay trong constructor
        }

        void render() {
            System.out.println("BaseView.render");
        }
    }

    static class DetailView extends BaseView {
        private final String title;
        private final int count;

        DetailView(String title, int count) {
            // super() được chèn ngầm vào đây
            this.title = title;
            this.count = count;
        }

        @Override
        void render() {
            System.out.println("title=" + title + ", count=" + count);
        }
    }

    public static void main(String[] args) {
        new DetailView("Báo cáo", 5);
    }
}
```

Kết quả khi constructor `BaseView` gọi `render()`:

```text
title=null, count=0
```

**Vì sao?** Khi đối tượng `DetailView` được cấp phát, các field bắt đầu với giá trị mặc định của Java: reference là `null`, số nguyên là `0`, `boolean` là `false`. Constructor `DetailView` phải chạy `super()` trước khi đến các câu gán `this.title = ...` và `this.count = ...`. Trong constructor cha, `render()` là một lời gọi virtual nên JVM chọn **`DetailView.render()`** theo lớp thực tế của đối tượng. Lúc đó các field còn mang giá trị mặc định.

Hậu quả có thể nghiêm trọng hơn việc in sai dữ liệu. Nếu override gọi `title.length()`, nó có thể ném `NullPointerException`. Nếu sử dụng dữ liệu để đăng ký sự kiện, ghi cache, tính quyền truy cập hoặc dựng cấu hình, hệ thống có thể nhận một trạng thái chưa hợp lệ.

## 2. Thứ tự khởi tạo đối tượng và cơ chế dynamic dispatch

Một lược đồ đơn giản hóa cho trường hợp `new DetailView(...)`:

```text
new DetailView(...)
      │
      ├─ Cấp phát object; tất cả instance fields nhận giá trị mặc định
      │
      ├─ Vào constructor DetailView
      │       └─ gọi super() (ngầm định trong ví dụ ban đầu)
      │            │
      │            ├─ Constructor BaseView đang chạy
      │            │       └─ gọi render()
      │            │            └─ dispatch đến DetailView.render()
      │            │                 └─ thấy title=null, count=0
      │            │
      │            └─ BaseView constructor hoàn tất
      │
      ├─ Chạy instance field initializers/instance initializer blocks
      │  của DetailView (nếu có)
      │
      ├─ Chạy phần thân còn lại của DetailView constructor
      │       └─ gán title, count
      │
      └─ Kết thúc tạo đối tượng
```

Đây là **nguyên tắc khởi tạo Java**, không phải lỗi riêng của JVM hay bản Java 24. Trong Java, gọi method override từ constructor superclass **vẫn dispatch đến subclass** theo runtime type; JVM không chuyển về bản cài đặt method của superclass chỉ vì đối tượng đang được xây dựng.

| Thời điểm | Field subclass `title` | Field subclass `count` | Có thể quan sát qua override? |
| --- | --- | --- | --- |
| Sau cấp phát | `null` | `0` | Chưa gọi, nhưng giá trị mặc định đã tồn tại |
| Trong `BaseView()` khi gọi `render()` | `null` | `0` | **Có**, dẫn đến lỗi quan sát trạng thái |
| Sau khi constructor subclass gán field | `"Báo cáo"` | `5` | Có, với giá trị mong muốn |

**`final` không tự sửa lỗi thời điểm khởi tạo.** Field `final` vẫn có giá trị mặc định trước khi được gán trong constructor. Tính bất biến sau khi tạo đối tượng hoàn chỉnh không có nghĩa subclass field đã sẵn sàng trong constructor cha.

## 3. Flexible Constructor Bodies sửa được trường hợp nào?

Từ Java 24 preview (và chuẩn từ Java 25), constructor có thể chứa một phần **prologue** trước lời gọi `super(...)` hoặc `this(...)` tường minh. Phần sau lời gọi đó là **epilogue**.

```java
Child(String text) {
    // PROLOGUE: chạy trước constructor invocation
    String checked = validate(text);
    this.label = checked; // Gán trực tiếp field của Child
    super();              // Constructor của lớp cha mới chạy tại đây
    // EPILOGUE: phần sau super()
}
```

Cơ chế này hữu ích khi superclass không thể tránh gọi một phương thức override mà phương thức đó cần dữ liệu subclass. Bằng việc **gán trực tiếp field của subclass** ở prologue, ta bảo đảm những field được gán đã có giá trị mong muốn **trước** khi constructor cha có cơ hội dispatch.

Giới hạn quan trọng: ở prologue, **không được đọc hoặc sử dụng đối tượng `this` đang xây dựng** như một đối tượng hoàn chỉnh. Ngoại lệ có kiểm soát là việc **gán đơn giản vào field instance được khai báo trong chính class**. Hành vi này giúp gán dữ liệu mà không cho phép gọi method hay rò rỉ đối tượng khi chưa khởi tạo xong.

### 3.1. Sửa ví dụ: khởi tạo các field cần thiết trước `super()`

Dưới đây là ví dụ **hợp lệ với JDK 24 khi bật preview**, đồng thời dùng trực tiếp trên JDK 25+:

```java
import java.util.Objects;

public class SafeDuringBaseConstruction {
    static class BaseView {
        BaseView() {
            render(); // Vẫn gọi virtual method; thiết kế chưa phải lý tưởng
        }

        void render() {
            System.out.println("BaseView.render");
        }
    }

    static final class DetailView extends BaseView {
        private final String title;
        private final int count;

        DetailView(String title, int count) {
            String checkedTitle = Objects.requireNonNull(title, "title").strip();
            if (checkedTitle.isEmpty()) {
                throw new IllegalArgumentException("title must not be blank");
            }
            if (count < 0) {
                throw new IllegalArgumentException("count must be non-negative");
            }

            // Hai phép gán đơn giản ở prologue.
            this.title = checkedTitle;
            this.count = count;
            super(); // BaseView() gọi render() sau khi title/count đã được gán
        }

        @Override
        void render() {
            System.out.println("title=" + title + ", count=" + count);
        }
    }

    public static void main(String[] args) {
        new DetailView(" Báo cáo ", 5);
    }
}
```

Kết quả:

```text
title=Báo cáo, count=5
```

Phân tích:

1. `checkedTitle` chỉ đọc tham số và gọi static method `Objects.requireNonNull` cũng như instance method của **đối tượng String truyền vào**; nó không truy cập đối tượng `DetailView` đang được dựng.
2. Câu `this.title = checkedTitle;` và `this.count = count;` là **simple assignment** vào field được khai báo trong chính subclass; đây là ngoại lệ hợp lệ trong early construction context.
3. Lời gọi `super();` bắt đầu khởi tạo phần superclass. Nếu `BaseView()` gọi `render()`, `DetailView.render()` đọc được `title` và `count` đã gán.
4. `DetailView` được khai báo `final` để không có một subclass khác tiếp tục override `render()`; điều này giúp giới hạn thêm rủi ro trong ví dụ. Tuy nhiên superclass vẫn có thiết kế chứa virtual call từ constructor.

**Giải pháp này xử lý các field đã được gán tại prologue, không bảo đảm mọi thành phần của object hoàn chỉnh.** Nếu override đọc field khác chỉ được khởi tạo sau `super()`, làm việc với resource chưa đăng ký hoặc gọi virtual method khác, vẫn có nguy cơ trạng thái thiếu.

### 3.2. Vì sao không chỉ dùng field initializer?

Cách sau nhìn có vẻ đã gán giá trị mặc định cho subclass:

```java
class Base {
    Base() {
        inspect();
    }

    void inspect() {}
}

class Child extends Base {
    private String label = "ready";

    @Override
    void inspect() {
        System.out.println(label);
    }
}
```

Nhưng khi `Base()` gọi `inspect()`, field initializer `label = "ready"` của subclass **chưa được chạy**. Kết quả vẫn là `null`. Quy tắc initializer của subclass chạy **sau khi** superclass constructor hoàn thành, dù cú pháp gán field xuất hiện ở phần khai báo field.

Khi sử dụng prologue để đảm bảo field đã có giá trị trước `super()`, nên ưu tiên **blank final fields** (field `final` không có initializer ở chỗ khai báo) và gán đúng một lần trước lời gọi cha:

```java
final String label;

Child(String label) {
    this.label = Objects.requireNonNull(label);
    super();
}
```

Ví dụ rút gọn này chỉ minh họa các dòng trong một subclass có superclass phù hợp. Tránh vừa gán trước `super()` vừa dùng field initializer/instance initializer gán lại cùng field: với field không `final`, giá trị có thể **bị ghi đè sau lời gọi superclass**; với field `final`, compiler còn phải áp dụng quy tắc definite assignment.

## 4. Những câu lệnh được phép và không được phép ở prologue

**Early construction context** bao gồm các statement trước constructor invocation và chính các expression trong đối số gọi `super(...)` hoặc `this(...)`. Quy tắc giới hạn việc dùng instance đang xây dựng.

| Cú pháp trong prologue | Hợp lệ? | Giải thích |
| --- | --- | --- |
| `int normalized = Math.max(0, raw);` | Có | Tính từ tham số và static method |
| `if (name == null) throw new IllegalArgumentException();` | Có | Kiểm tra đầu vào trước khi khởi tạo superclass |
| `this.name = Objects.requireNonNull(name);` | Có | Gán đơn giản trực tiếp field cùng class |
| `nameField = value;` (field cùng class, không che khuất) | Có | Gán trực tiếp; nên viết `this.nameField` cho rõ |
| `this.name.length();` | **Không** | Đọc field của instance trước khi gọi superclass |
| `this.name++;` hoặc `this.name += "x";` | **Không** | Đọc giá trị cũ (không phải simple assignment) |
| `init();` hoặc `this.init();` | **Không** | Gọi instance method trên object đang xây dựng |
| `System.out.println(this);` | **Không** | Làm lộ `this` khi object chưa khởi tạo hoàn chỉnh |
| `super.validate();` hoặc `super.state = 1;` | **Không** | Sử dụng superclass instance trước constructor invocation |
| `this.parentField = x;` khi `parentField` khai báo ở superclass | **Không** | Ngoại lệ gán trước `super()` chỉ áp dụng cho field được khai báo ở class hiện tại |

Ví dụ cần tránh, **cố ý không biên dịch**:

```java
class BrokenChild extends Parent {
    String name;

    BrokenChild(String raw) {
        this.name = raw;             // Hợp lệ
        System.out.println(this);    // Lỗi: không được dùng this ở đây
        this.name = this.name.strip(); // Lỗi: đọc field trước super()
        super();
    }
}
```

Lớp `Parent` ở ví dụ giả định là superclass có constructor không tham số. Nếu cần chuẩn hóa chuỗi, hãy làm trên **tham số hoặc biến local** trước khi gán field: `String checked = raw.strip(); this.name = checked; super();`.

## 5. Nếu kiểm soát được superclass: loại bỏ virtual call trong constructor

Khởi tạo field ở prologue là một công cụ phù hợp khi cần tương thích với superclass đã tồn tại (ví dụ thư viện/framework). Nhưng **thiết kế bền vững nhất thường là không gọi method có thể override trong constructor của superclass**.

Các phương án:

- Dùng `private`, `final` hoặc `static` method thích hợp để thực hiện logic nội bộ của constructor, tránh dynamic dispatch vào subclass.
- Truyền tham số/bất biến cần thiết cho superclass constructor để superclass tự xử lý, thay vì yêu cầu override cung cấp dữ liệu.
- Khi cần logic tùy biến, kích hoạt nó từ một phương thức hoặc factory **sau khi đối tượng đã khởi tạo xong**; bảo đảm vòng đời rõ ràng và không làm lộ đối tượng trong lúc dựng.
- Với phần phụ thuộc cần nhiều trạng thái, cân nhắc **composition** thay vì inheritance để hạn chế coupling vòng đời.

Ví dụ thiết kế lại để không có callback override trong constructor:

```java
import java.util.Objects;

public class PreferNonVirtualConstruction {
    static class BaseView {
        private final String viewId;

        BaseView(String viewId) {
            this.viewId = Objects.requireNonNull(viewId);
            // Tự xử lý logic của BaseView; không gọi virtual render()
            validateInternalState();
        }

        private void validateInternalState() {
            if (viewId.isBlank()) {
                throw new IllegalArgumentException("viewId must not be blank");
            }
        }

        String viewId() {
            return viewId;
        }
    }

    static final class DetailView extends BaseView {
        private final String title;

        DetailView(String id, String title) {
            super(id);
            this.title = Objects.requireNonNull(title);
        }

        String render() {
            return viewId() + ": " + title;
        }
    }

    public static void main(String[] args) {
        DetailView view = new DetailView("report-1", "Báo cáo");
        System.out.println(view.render()); // Gọi sau khi constructor hoàn tất
    }
}
```

Ví dụ này chạy được trên **Java 21/24/25+** mà không cần Flexible Constructor Bodies. Nó là điểm đối chiếu quan trọng: không nhất thiết phải dùng một tính năng ngôn ngữ mới để khắc phục thiết kế vòng đời. Khi sửa superclass được, không gọi overridable method trong constructor sẽ giảm phụ thuộc vào chi tiết khởi tạo của mọi subclass.

### Giới hạn bổ sung khi vẫn phải dựa vào prologue

1. **Subclass có thể thêm subclass khác:** constructor của một class không thể giả định mọi field của tất cả lớp kế thừa sâu hơn đã sẵn sàng khi superclass gọi virtual method.
2. **Initializer có thứ tự riêng:** instance field initializers hoặc instance initializer blocks của subclass vẫn chạy sau constructor superclass. Dùng chúng cho field mà callback sớm cần sẽ không giải quyết vấn đề.
3. **Ngăn rò rỉ `this`:** đăng ký `this` vào registry, khởi động thread hoặc publish reference trong constructor có thể để code khác nhìn thấy object chưa hoàn chỉnh. Prologue không biến thao tác công bố đối tượng thành an toàn.
4. **Tính bất biến và validation:** field gán sớm vẫn cần kiểm tra đầu vào. `Objects.requireNonNull` không đủ nếu chuỗi rỗng, số âm hoặc tập hợp đầu vào mutable vi phạm điều kiện bất biến.
5. **Không suy luận thread safety:** cơ chế này thay đổi thứ tự gán trước virtual call trong cùng quá trình xây dựng, **không bảo đảm an toàn đồng thời hoặc safe publication** cho các luồng khác.

## 6. Liên hệ `this(...)` và chuỗi constructor

Flexible constructor bodies còn cho phép chuẩn bị dữ liệu hoặc validation trước lời gọi **`this(...)`** đến constructor khác trong cùng class. Ví dụ sau hợp lệ từ Java 25, hoặc với preview trên Java 24:

```java
import java.util.Objects;

public class ConnectionConfig {
    private final String host;
    private final int port;

    ConnectionConfig(String host) {
        String validated = Objects.requireNonNull(host, "host").strip();
        if (validated.isEmpty()) {
            throw new IllegalArgumentException("host is blank");
        }
        this(validated, 443); // Gọi constructor khác sau khi validate
    }

    ConnectionConfig(String host, int port) {
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }
        this.host = Objects.requireNonNull(host);
        this.port = port;
        // Có thể để super() ngầm định nếu không có explicit invocation.
    }
}
```

Một constructor đang **ủy quyền qua `this(...)`** không nên tự gán các blank `final` fields mà constructor đích sẽ gán lại. Compiler kiểm tra quy tắc *definite assignment* và *definite unassignment*. Hãy thống nhất **một constructor thực sự phụ trách gán các blank final fields** và để các constructor khác chuẩn hóa/kiểm tra tham số trước khi chuyển tiếp.

Đối với bài toán superclass gọi override, thao tác cốt lõi vẫn là đảm bảo field mà override dùng được gán **trước khi luồng khởi tạo đi đến superclass constructor**.

## 7. Chạy ví dụ bằng đúng phiên bản JDK

| Phiên bản | Trạng thái Flexible Constructor Bodies | Cách biên dịch/chạy |
| --- | --- | --- |
| Java 21 | Chưa có tính năng | Ví dụ đặt statement trước `super()` không biên dịch; chỉ ví dụ kiểu cũ chạy được |
| Java 22 | Preview lần đầu — JEP 447 | Phải bật preview bằng JDK 22 |
| Java 23 | Preview lần hai — JEP 482 | Phải bật preview bằng JDK 23 |
| **Java 24** | **Preview lần ba — JEP 492** | `--enable-preview --release 24` khi biên dịch với JDK 24; `--enable-preview` khi chạy |
| **Java 25+** | **Chuẩn — JEP 513** | Biên dịch/chạy trực tiếp khi cấu hình source level là 25 hoặc mới hơn |

Nếu đang dùng **đúng JDK 24**, lưu mã ở ví dụ mục 3.1 vào `SafeDuringBaseConstruction.java` rồi chạy:

```bash
java --version
javac --enable-preview --release 24 SafeDuringBaseConstruction.java
java --enable-preview SafeDuringBaseConstruction
```

Với JDK 25, chính file đó có thể chạy mà không cần preview:

```bash
javac --release 25 SafeDuringBaseConstruction.java
java SafeDuringBaseConstruction
```

Với JDK 26/27 hoặc mới hơn, chọn `--release` theo phiên bản API/source mục tiêu đã được compiler hỗ trợ; riêng mã dùng tính năng này phải có source level **ít nhất 25** nếu không bật preview của JDK 24 đúng nghĩa. Không dùng JDK 26 để cố “bật preview Java 24” bằng `--release 24 --enable-preview`: preview chỉ được hỗ trợ cho release hiện hành của compiler.

**Trong build thực tế:** cấu hình toolchain Maven/Gradle, JDK của IDE, JDK chạy tests, CI và runtime triển khai phải thống nhất. Nếu nâng cấp từ JDK 24 sang 25+, gỡ flag preview **chỉ sau khi** đã xác minh mã không còn phụ thuộc vào một preview feature khác. Thử nghiệm tương thích không thể chỉ dựa vào một lần chạy `javac`.

## 8. Kiểm thử để không tái xuất hiện trạng thái chưa khởi tạo

Một bộ kiểm thử nhỏ nên trả lời các câu hỏi sau:

| Kiểm thử | Đầu vào/tình huống | Hành vi mong đợi |
| --- | --- | --- |
| Callback sớm quan sát field | `new DetailView("Báo cáo", 5)` | Lần `render()` chạy từ BaseView constructor thấy `title="Báo cáo"`, `count=5` |
| Validation chuỗi | `null`, `"   "` | Ném ngoại lệ trước khi gọi constructor superclass |
| Validation số | `count = -1` | Ném `IllegalArgumentException` |
| Class initializer | Subclass có `field = ...` ở khai báo | Xác nhận initializer không được tính là đã chạy khi superclass gọi override |
| Phương thức override nhiều bước | Override gọi tiếp method khác hoặc dùng field bổ sung | Đánh giá toàn bộ cây phụ thuộc về field, không chỉ field dễ thấy |
| Nâng cấp JDK | Xây dựng với JDK 24 preview và JDK 25/26/27 chuẩn | Cùng kết quả nghiệp vụ, cờ build phù hợp từng phiên bản |

Nếu test kiểm tra thứ tự bằng log, có thể ghi nhận hai thời điểm: trong callback sớm của superclass và sau khi `new` trả về. **Không dùng mỗi giá trị sau constructor** để kết luận không còn lỗi; lúc đó các field đã được gán và tình huống nguy hiểm có thể đã qua.

### Bài tập tự thực hiện

1. **Chẩn đoán:** tại sao `final String name;` vẫn có thể bị method override nhìn thấy `null` trong constructor superclass?
2. **Sửa lỗi:** thay một subclass đang gán `name` sau `super()` bằng phiên bản gán `this.name` trước `super()`, dùng `Objects.requireNonNull`.
3. **Tìm lỗi biên dịch:** thử gọi `this.getName()`, `super.toString()` hoặc `this.name += "!"` ở prologue. Giải thích từng trường hợp vi phạm quy tắc nào.
4. **Tìm lỗi logic:** khai báo `int x = 10;` đồng thời gán `this.x = input;` ở prologue, rồi dự đoán giá trị sau khi constructor hoàn tất. Từ đó giải thích lý do ưu tiên blank `final` fields.
5. **Thiết kế lại:** nếu quản lý được superclass, hãy đề xuất phương án không gọi method override trong constructor và mô tả lúc nào gọi method đó là hợp lý.
6. **Nâng cấp:** một dự án JDK 24 biên dịch với `--enable-preview` đã dùng Flexible Constructor Bodies. Khi chuyển sang JDK 25, phải thay đổi những gì ở source level, build và test?

## 9. Các hiểu nhầm cần loại bỏ

- **“`super()` luôn bắt buộc là câu lệnh đầu tiên.”** Không còn đúng ở Java 24 preview và Java 25+; có thể có prologue hợp lệ trước explicit invocation.
- **“Có thể sử dụng `this` như đối tượng hoàn chỉnh trước `super()`.”** Sai. Việc **gán đơn giản** field của chính class là một ngoại lệ có giới hạn; không được đọc/call method tùy ý.
- **“Field `final` sẽ tự có giá trị mong muốn trong superclass constructor.”** Sai. `final` vẫn có thể chưa được gán và sẽ quan sát được giá trị mặc định khi superclass gọi override quá sớm.
- **“Gán field ở chỗ khai báo giúp superclass nhìn thấy giá trị.”** Sai. Instance field initializer của subclass diễn ra sau superclass constructor.
- **“Flexible Constructor Bodies làm việc gọi override từ constructor cha trở nên luôn an toàn.”** Sai. Nó chỉ giúp chuẩn bị **một tập field cụ thể**; thiết kế gọi overridable method trong superclass constructor vẫn cần cân nhắc.
- **“Phải bật preview trên mọi JDK mới.”** Sai. Tính năng đã trở thành **chuẩn ở Java 25**.
- **“Có thể bỏ hết kiểm thử nếu ví dụ in đúng giá trị.”** Sai. Cần test null, điều kiện biên, chuỗi kế thừa và behavior của callback thực tế.

## 10. Tài liệu chính thức, phân loại theo phiên bản

- [OpenJDK JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): phạm vi của thay đổi trên JDK 24, đặc biệt khả năng gán field trước `super()`.
- [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): ví dụ superclass gọi override, early construction context và cú pháp preview.
- [Oracle JDK 24 — JLS Preview Specification](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): chi tiết constructor prologue/epilogue, assignment và quy tắc definite assignment.
- [OpenJDK JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513): chuẩn hóa từ JDK 25.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): xác nhận trạng thái **permanent** của tính năng từ JDK 25.
- [Oracle JDK 26 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): cách dùng hiện hành không cần preview.
- [Java Language Specification §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5): nguyên tắc thứ tự khởi tạo và dynamic dispatch trong thời gian xây dựng object.

**Kết luận cho bài học:** khi constructor superclass buộc phải gọi method override, **gán trước những field thật sự được method đó sử dụng** bằng prologue hợp lệ trước `super()` có thể ngăn nó nhìn thấy `null` hoặc `0` do chưa khởi tạo. Nhưng nếu có quyền thiết kế superclass, giải pháp đáng ưu tiên là **không gọi method có thể override trong constructor**. Đây là cách đảm bảo an toàn vòng đời object trên cả JDK 24 và những JDK mới hơn.
