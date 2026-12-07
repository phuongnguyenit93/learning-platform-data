# Ý nghĩa của this, phạm vi tên và khác biệt với lớp ẩn danh

Trong Java, một **lambda expression** và một **lớp ẩn danh** (*anonymous class*) có thể cùng được dùng để tạo một `Runnable`, `Comparator` hoặc `Predicate`. Nhìn qua, lambda dường như chỉ là cú pháp rút gọn cho một lớp ẩn danh có đúng một phương thức. Tuy nhiên, cách hiểu ấy thiếu một khác biệt rất quan trọng: **lambda giữ ngữ cảnh tên của nơi nó được viết**, còn lớp ẩn danh **tạo một lớp và một đối tượng riêng**, với `this` và phạm vi khai báo của chính nó.

Điểm khác biệt trở nên rõ khi callback đọc trường đối tượng, gọi `super`, sử dụng biến cục bộ, đổi tên tham số hoặc được chạy sau khi phương thức tạo callback đã kết thúc. Một phép thay thế lớp ẩn danh bằng lambda có thể vẫn biên dịch nhưng thay đổi đối tượng mà `this` trỏ tới, từ đó làm khác hành vi ghi log, gọi phương thức hoặc khóa đồng bộ.

Bài học thuộc chương **Lambda trong Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ giải thích ngữ nghĩa `this`/`super`, phạm vi tên (*scope*), quy tắc biến cục bộ *final hoặc effectively final*, sự khác nhau với lớp ẩn danh, và cách những chi tiết ấy ảnh hưởng đến việc viết hàm bậc cao, tính thuần, trạng thái và tác dụng phụ.

Các ví dụ hướng tới Java hiện đại (ví dụ Java 17 trở lên) và sử dụng các functional interface trong `java.util.function`. Những đoạn mã có chú thích **“không biên dịch”** chỉ nhằm minh họa ranh giới của ngôn ngữ; không nên bỏ chú thích rồi mong chạy nguyên vẹn.

## 1. Lambda trong Java trước hết là biểu thức có kiểu đích

Một lambda có dạng tổng quát:

~~~java
(parameters) -> expression

(parameters) -> {
    statements
}
~~~

Nó được dùng trong một **ngữ cảnh có kiểu đích** (*target type*) là một *functional interface*: giao diện có một phương thức trừu tượng cần triển khai, sau khi xét những quy tắc đặc biệt dành cho các phương thức của `Object` và các phương thức mặc định.

~~~java
import java.util.function.Function;
import java.util.function.Predicate;

class LambdaBasics {
    void demo() {
        Function<String, Integer> length = text -> text.length();
        Predicate<Integer> positive = number -> number > 0;

        System.out.println(length.apply("Java"));  // 4
        System.out.println(positive.test(5));       // true
    }
}
~~~

`Function<String, Integer>` có phương thức chức năng `apply(String)` trả về `Integer`; `Predicate<Integer>` có phương thức `test(Integer)` trả về `boolean`. Lambda được kiểm tra dựa trên chữ ký của phương thức tương ứng.

Tương đương về **mục đích gọi**, ta có thể viết một lớp ẩn danh:

~~~java
Function<String, Integer> length = new Function<String, Integer>() {
    @Override
    public Integer apply(String text) {
        return text.length();
    }
};
~~~

Hai cách đều cho phép gọi `length.apply("Java")` và nhận `4`. Nhưng **ngữ nghĩa của `this` và `super`, phạm vi tên, danh tính đối tượng và cấu trúc khai báo** không đồng nhất.

Một lambda cũng **không phải một hàm tự do** theo nghĩa có thể gán vào mọi kiểu tùy ý. Nó phải tương thích với kiểu đích là functional interface, ví dụ `Runnable`, `Supplier<T>` hoặc một interface do chương trình khai báo.

## 2. So sánh trực tiếp: this của lambda và this của lớp ẩn danh

Xét lớp có một trường `label`:

~~~java
public class ThisExample {
    private final String label = "outer";

    public void demonstrate() {
        Runnable asLambda = () -> {
            System.out.println(this.label);
        };

        Runnable asAnonymous = new Runnable() {
            private final String label = "anonymous";

            @Override
            public void run() {
                System.out.println(this.label);
                System.out.println(ThisExample.this.label);
            }
        };

        asLambda.run();
        asAnonymous.run();
    }

    public static void main(String[] args) {
        new ThisExample().demonstrate();
    }
}
~~~

Kết quả:

~~~text
outer
anonymous
outer
~~~

Vì sao?

- Trong **lambda**, `this` mang cùng ý nghĩa như `this` tại vị trí lambda xuất hiện trong phương thức `demonstrate`: đối tượng `ThisExample` đang chạy phương thức.
- Trong **phương thức của lớp ẩn danh**, `this` là **đối tượng của lớp ẩn danh**. Nó có trường `label` riêng và trường này che khuất (*shadow*) trường cùng tên của đối tượng bao ngoài.
- Trong lớp ẩn danh, `ThisExample.this` chỉ rõ **đối tượng bao ngoài**. Ký pháp này dùng được khi `ThisExample` là lớp bao ngoài hợp lệ theo cấu trúc từ vựng.

Hai kiểu viết có cùng interface `Runnable`, cùng phương thức `run()`, nhưng **`this` không trỏ tới cùng đối tượng**.

### Sơ đồ phạm vi this

~~~text
Đối tượng ThisExample
│
├── phương thức demonstrate()
│   │
│   └── lambda () -> { this.label }
│       └── this = đối tượng ThisExample
│
└── đối tượng lớp ẩn danh implements Runnable
    │
    ├── this.label = "anonymous"
    │   └── this = đối tượng lớp ẩn danh
    │
    └── ThisExample.this.label = "outer"
        └── ThisExample.this = đối tượng bao ngoài
~~~

**Quy tắc nhớ:** lambda **không tạo thêm một `this` mới**. Lớp ẩn danh có `this` của một instance riêng. Điều này áp dụng cả khi lambda được đưa vào một functional interface như `Runnable`: `this` trong lambda **không tự động trở thành đối tượng `Runnable` được tạo ra**.

## 3. this trong lambda là phạm vi từ vựng, không phải “luôn là lớp ngoài cùng”

Cụm từ **lexical scoping** hoặc **phạm vi từ vựng** nghĩa là một tên được giải quyết dựa trên **vị trí mã nguồn nơi biểu thức được viết**, chứ không dựa trên đối tượng đã gọi callback vào lúc thực thi.

Hãy xét hai lambda được tạo ở hai vị trí khác nhau:

~~~java
public class LexicalLocation {
    private final String name = "outer";

    Runnable createdInOuterMethod() {
        return () -> System.out.println(this.name);
    }

    Runnable createdInsideAnonymousClass() {
        return new Runnable() {
            private final String name = "anonymous";

            @Override
            public void run() {
                Runnable nested = () -> System.out.println(this.name);
                nested.run();
            }
        };
    }

    public static void main(String[] args) {
        LexicalLocation example = new LexicalLocation();
        example.createdInOuterMethod().run();          // outer
        example.createdInsideAnonymousClass().run();   // anonymous
    }
}
~~~

Lambda đầu được định nghĩa trong **phương thức instance của `LexicalLocation`**, nên `this` là `LexicalLocation`. Lambda `nested` lại được định nghĩa **bên trong phương thức `run()` của lớp ẩn danh**, nên `this` là instance của **lớp ẩn danh**.

Vì vậy, cách nói chính xác không phải “`this` của lambda luôn là outer class”, mà là:

> **`this` trong lambda mang nghĩa của `this` ở ngữ cảnh bao quanh nơi lambda được khai báo.**

Nếu vị trí bao quanh nằm trong một instance của lớp lồng, `this` tương ứng với instance của lớp lồng đó. Nếu vị trí nằm trong phương thức static, không có `this` để tham chiếu.

### Callback được chạy bởi ai không làm đổi this

~~~java
class CallbackOwner {
    private final String owner = "A";

    Runnable makeCallback() {
        return () -> System.out.println(this.owner);
    }
}

class CallbackRunner {
    void run(Runnable callback) {
        callback.run();
    }
}

class Example {
    void demo() {
        Runnable callback = new CallbackOwner().makeCallback();
        new CallbackRunner().run(callback); // A
    }
}
~~~

`CallbackRunner` chỉ **gọi** callback; nó không “truyền” `this` của mình vào lambda. Điều này khác với một số mô hình callback ở ngôn ngữ khác và là một lý do cần đọc ngữ nghĩa Java thay vì suy đoán theo tên “lambda”.

## 4. Trong static context, lambda không có this từ ngữ cảnh ngoài

Phương thức `static` không được gọi trên một instance của lớp. Vì vậy, sử dụng `this` trực tiếp trong phương thức `static` là lỗi; lambda không tạo ra ngoại lệ cho quy tắc đó:

~~~java
public class StaticContext {
    private final String name = "instance";

    static Runnable validLambda() {
        return () -> System.out.println("không cần this");
    }

    static Runnable invalidLambda() {
        // return () -> System.out.println(this.name);
        // Không biên dịch: không dùng this từ static context.
        return () -> System.out.println("static");
    }

    static Runnable anonymousFromStatic() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(this.getClass().getSimpleName());
                // this ở đây là đối tượng lớp ẩn danh.
            }
        };
    }
}
~~~

Lớp ẩn danh tạo instance riêng, nên **bên trong phương thức instance của nó** có thể dùng `this`, dù biểu thức `new Runnable() { ... }` xuất hiện trong một phương thức `static`. Nhưng không có instance `StaticContext` bao ngoài ở vị trí đó, nên không thể dựa vào `StaticContext.this`.

Nếu một lambda cần truy cập đối tượng, hãy truyền đối tượng **tường minh**:

~~~java
static Runnable describe(StaticContext target) {
    return () -> System.out.println(target.name);
}
~~~

Ở đây `target` là tham số được lambda bắt giữ (*capture*), không phải `this` của lambda.

## 5. super trong lambda giữ nghĩa của ngữ cảnh bao quanh

Tương tự `this`, tên `super` trong lambda được hiểu theo **ngữ cảnh bao quanh**. Nếu một phương thức instance đang thuộc lớp con, biểu thức `super.method()` trong lambda gọi phương thức của **lớp cha tương ứng với lớp con đó**.

~~~java
class BaseMessage {
    String message() {
        return "base";
    }
}

class ChildMessage extends BaseMessage {
    @Override
    String message() {
        return "child";
    }

    Runnable lambda() {
        return () -> System.out.println(super.message());
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(ChildMessage.super.message());

                // super.message() không hợp lệ ở đây:
                // super của lớp ẩn danh implements Runnable
                // không có phương thức message() từ BaseMessage.
            }
        };
    }

    public static void main(String[] args) {
        ChildMessage child = new ChildMessage();
        child.lambda().run();     // base
        child.anonymous().run();  // base
    }
}
~~~

Lớp ẩn danh có quan hệ kế thừa riêng (trong ví dụ nó triển khai `Runnable` và có `Object` làm lớp cha). Do đó `super` **không mang cùng nghĩa từ vựng** như ở lambda. Nếu muốn truy cập phương thức lớp cha của đối tượng bao ngoài từ lớp ẩn danh, Java cho phép dạng định danh `ChildMessage.super.message()` trong ngữ cảnh lớp bao ngoài phù hợp.

Không phải mọi biểu thức dùng `super` đều có thể được chuyển cơ học từ lớp ẩn danh sang lambda hoặc ngược lại. Khi refactor, cần xác định rõ **phương thức của lớp nào** đang được gọi.

## 6. Phạm vi tên: lambda không mở một phạm vi tên độc lập kiểu phương thức lớp ẩn danh

Các tên biến cục bộ hoặc tham số của phương thức bao quanh vẫn tồn tại trong ngữ cảnh lambda. Vì vậy, Java **không cho phép khai báo lại một tham số lambda hoặc biến cục bộ cùng tên với biến cục bộ đang ở phạm vi bao quanh**.

~~~java
import java.util.function.Function;

class ScopeRules {
    void demo() {
        int limit = 10;

        Function<Integer, Boolean> allowed =
            value -> value < limit;

        // Không biên dịch: tham số lambda tên limit trùng
        // với biến cục bộ limit của phương thức bao quanh.
        // Function<Integer, Boolean> invalid =
        //     limit -> limit > 0;

        // Không biên dịch: khai báo lại biến cục bộ limit
        // trong thân lambda.
        // Runnable invalidBody = () -> {
        //     int limit = 20;
        // };
    }
}
~~~

Trong ví dụ này, tên `limit` được giải quyết theo phạm vi khai báo của phương thức `demo`. Lambda có thể **đọc** nó nếu tuân theo quy tắc capture, nhưng không thể khai báo lại tên đó như một biến cục bộ mới ở tầng lambda.

### Lớp ẩn danh có phạm vi khai báo riêng

~~~java
class AnonymousScope {
    void demo() {
        final int limit = 10;

        Runnable action = new Runnable() {
            private final int limit = 20;

            @Override
            public void run() {
                System.out.println(this.limit); // 20
            }
        };

        System.out.println(limit); // 10
        action.run();              // 20
    }
}
~~~

Trường `limit` trong lớp ẩn danh là **một trường mới**, có thể trùng tên với biến cục bộ `limit` ở phương thức bao ngoài. Bên trong `run()`, `this.limit` trỏ đến trường của lớp ẩn danh. Đây là một minh họa rằng lớp ẩn danh tạo một **cấu trúc tên riêng**, thay vì chỉ ghép thân callback trực tiếp vào phạm vi của phương thức bên ngoài.

### Field và local variable không có cùng quy tắc shadowing

Một tham số lambda có thể trùng tên với **trường của lớp**, bởi trường và biến/tham số cục bộ có quy tắc tìm tên khác nhau:

~~~java
import java.util.function.Function;

class FieldShadowing {
    private final String prefix = "outer:";

    String build() {
        Function<String, String> format =
            prefix -> this.prefix + prefix;

        return format.apply("value"); // outer:value
    }
}
~~~

Trong lambda, tham số `prefix` che khuất tên trường khi ta viết `prefix` không có định danh. Nhưng `this.prefix` vẫn truy cập **trường của instance bao quanh**. Đừng áp dụng máy móc quy tắc “không đặt tên trùng nhau” cho mọi tên: điều bị cấm trong ví dụ `limit` là **xung đột tên tham số/biến cục bộ ở các phạm vi cục bộ chồng lên nhau**.

## 7. Capture biến cục bộ: final hoặc effectively final

Java cho phép lambda tham chiếu một biến cục bộ bên ngoài nếu biến ấy là **`final` hoặc *effectively final***. *Effectively final* nghĩa là biến không được gán lại sau lần khởi tạo theo các quy tắc phân tích của ngôn ngữ, dù không viết từ khóa `final`.

~~~java
import java.util.function.IntUnaryOperator;

class CaptureLocal {
    void demo() {
        int bonus = 5; // Effectively final.

        IntUnaryOperator addBonus = value -> value + bonus;

        System.out.println(addBonus.applyAsInt(7)); // 12
    }
}
~~~

Không nhất thiết khai báo `final int bonus = 5`; mã vẫn hợp lệ vì `bonus` không được gán lại.

Ngược lại:

~~~java
class InvalidCapture {
    void demo() {
        int bonus = 5;

        // Nếu dùng bonus trong lambda dưới đây:
        // Runnable action = () -> System.out.println(bonus);
        //
        // thì phép gán sau làm bonus không còn effectively final:
        bonus = 6;
    }
}
~~~

Nếu bỏ dấu chú thích của lambda và giữ `bonus = 6`, mã sẽ **không biên dịch** vì biến cục bộ được capture không effectively final.

**Lớp ẩn danh cũng áp dụng quy tắc final/effectively final cho biến cục bộ được capture.** Đây không phải điểm phân biệt giữa hai cơ chế:

~~~java
class AnonymousCapture {
    void demo() {
        String message = "Xin chào";

        Runnable action = new Runnable() {
            @Override
            public void run() {
                System.out.println(message);
            }
        };

        action.run(); // Xin chào
    }
}
~~~

### Tại sao Java đặt quy tắc này?

Biến cục bộ của phương thức có **vòng đời** riêng. Lambda hoặc lớp ẩn danh có thể sống lâu hơn thời điểm phương thức đã trả về. Việc chỉ capture những giá trị cục bộ không bị gán lại giúp mô hình hóa một **giá trị đã được cố định** thay vì một ô biến cục bộ có thể thay đổi trong nhiều thời điểm.

Quy tắc này không có nghĩa **mọi dữ liệu có thể truy cập từ lambda đều bất biến**. Hãy phân biệt **gán lại tham chiếu** với **sửa trạng thái của đối tượng được tham chiếu**.

## 8. Tham chiếu effectively final vẫn có thể trỏ tới đối tượng mutable

~~~java
import java.util.ArrayList;
import java.util.List;

class MutableCapture {
    void demo() {
        List<String> events = new ArrayList<>();

        Runnable record = () -> events.add("called");

        record.run();
        record.run();

        System.out.println(events); // [called, called]

        // Không được gán lại biến local đã capture:
        // events = new ArrayList<>();
    }
}
~~~

Biến `events` vẫn effectively final vì ta không gán **tham chiếu mới** cho nó. Nhưng đối tượng `ArrayList` có trạng thái mutable và `record.run()` có **tác dụng phụ** khi thêm phần tử.

Điều tương tự với trường instance:

~~~java
class CounterCapture {
    private int count = 0;

    Runnable increment() {
        return () -> count++;
    }

    void demo() {
        Runnable action = increment();
        action.run();
        action.run();
        System.out.println(count); // 2
    }
}
~~~

`count` là **trường instance**, không phải biến cục bộ được capture. Lambda có thể đọc và sửa trường đó theo những quy tắc truy cập thông thường. Quy tắc *effectively final* dành cho **biến cục bộ và tham số được capture**, không cấm cập nhật trường của đối tượng.

Như vậy:

| Điều đang xét | Có được Java cho phép? | Có nhất thiết là hàm thuần? |
| --- | --- | --- |
| Đọc biến cục bộ effectively final | Có | Không tự bảo đảm; còn xem callback |
| Gán lại biến cục bộ đã được capture | Không | — |
| Gọi `list.add(...)` trên tham chiếu được capture | Có | Không, vì sửa danh sách |
| Tăng trường `this.count` | Có | Không, vì thay trạng thái instance |
| Tạo một đối tượng mới rồi trả ra | Có | Có thể thuần nếu không có hiệu ứng khác |

Đây là liên hệ trực tiếp với mô hình **pure function** và **dữ liệu bất biến**: cú pháp lambda giúp truyền hành vi như một giá trị, nhưng **không biến callback thành thuần**.

## 9. Capture trong vòng lặp: chỉ số thay đổi và biến riêng mỗi lượt

Một ví dụ dễ gặp là tạo nhiều callback trong vòng lặp:

~~~java
import java.util.ArrayList;
import java.util.List;

class LoopCapture {
    void demo() {
        List<Runnable> actions = new ArrayList<>();

        for (int i = 0; i < 3; i++) {
            final int index = i;
            actions.add(() -> System.out.println(index));
        }

        actions.forEach(Runnable::run);
        // 0
        // 1
        // 2
    }
}
~~~

Biến `i` của vòng lặp `for` được tăng sau mỗi lượt; vì vậy **không phải một biến effectively final**. Ta không được capture trực tiếp `i` theo cách đó. Thay vào đó, `index` là một biến cục bộ **mới cho mỗi lượt lặp**, giữ giá trị tại lượt tương ứng.

Trong vòng lặp **enhanced for**, biến phần tử của từng lượt được xem xét theo quy tắc capture phù hợp nếu không bị gán lại:

~~~java
import java.util.List;

class EnhancedForCapture {
    void demo() {
        List<Runnable> actions = new java.util.ArrayList<>();

        for (String label : List.of("A", "B", "C")) {
            actions.add(() -> System.out.println(label));
        }

        actions.forEach(Runnable::run); // A, B, C
    }
}
~~~

Không nên suy luận rằng callback **luôn chạy ngay tại nơi được tạo**. Trong ví dụ này, chúng chỉ chạy khi `forEach(Runnable::run)` được gọi sau khi vòng lặp tạo callback đã kết thúc. Chính sự khác nhau giữa **thời điểm capture** và **thời điểm thực thi** là lý do phải chú ý tới đối tượng mutable và đồng thời.

## 10. Lambda và lớp ẩn danh: bảng so sánh ngữ nghĩa

| Đặc điểm | Lambda | Lớp ẩn danh |
| --- | --- | --- |
| Mục đích điển hình | Triển khai hành vi của functional interface | Tạo một instance của lớp/giao diện với phần thân lớp riêng |
| `this` | `this` theo ngữ cảnh bao quanh nơi lambda xuất hiện | Instance của lớp ẩn danh |
| `super` | `super` theo ngữ cảnh bao quanh | `super` của lớp ẩn danh; có thể cần định danh bao ngoài |
| Phạm vi tên | Không mở tầng phạm vi cục bộ độc lập như lớp ẩn danh | Có phạm vi lớp mới, có thể khai báo trường riêng |
| Biến cục bộ được capture | `final` hoặc effectively final | `final` hoặc effectively final |
| Khai báo trường/phương thức phụ | Không có thân lớp để khai báo trường hoặc phương thức mới | Có thể khai báo trường, phương thức và initializer |
| Có constructor khai báo trực tiếp? | Không | Lớp ẩn danh cũng không khai báo constructor có tên riêng |
| Kiểu đích | Functional interface tương thích | Interface hoặc lớp có thể khởi tạo theo quy tắc anonymous class |
| `return` trong callback | Trả từ **thân lambda**, không phải phương thức bao ngoài | Trả từ phương thức lớp ẩn danh |
| Danh tính runtime | Không nên dựa vào lớp hay identity cụ thể | Có một đối tượng instance của lớp ẩn danh |
| Tính thuần | Không tự bảo đảm | Không tự bảo đảm |

**Điều quan trọng:** hai cấu trúc có thể thể hiện **cùng mục đích ở API** nhưng không nhất thiết **tương đương về mọi hành vi quan sát được**. Khi thay thế, hãy kiểm tra tên được giải quyết tới đâu, trạng thái nào được đọc/ghi và có sử dụng danh tính instance hay không.

### Khi lớp ẩn danh hợp lý hơn

Lớp ẩn danh có thể có trạng thái và phương thức riêng:

~~~java
import java.util.function.IntSupplier;

class IndependentState {
    IntSupplier counter() {
        return new IntSupplier() {
            private int current = 0;

            @Override
            public int getAsInt() {
                return ++current;
            }
        };
    }
}
~~~

Mỗi lần gọi `counter()` tạo một instance lớp ẩn danh với trường `current` riêng. Ta vẫn có thể tạo hành vi có trạng thái bằng lambda với một đối tượng được capture, nhưng **cách tổ chức trạng thái và chủ sở hữu của nó sẽ khác**:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

class CapturedState {
    IntSupplier counter() {
        AtomicInteger current = new AtomicInteger(0);
        return () -> current.incrementAndGet();
    }
}
~~~

Hai ví dụ đều là **hàm có trạng thái**, không thuần. `AtomicInteger` là lựa chọn rõ về thao tác tăng nguyên tử trong ví dụ, không phải giải pháp mặc định cho mọi bài toán trạng thái. Tùy yêu cầu, một bộ đếm dùng trong một luồng có thể không cần cấu trúc đồng thời.

## 11. Tính danh tính của this không phải chi tiết vô hại

Một khác biệt khó nhận ra khi refactor là việc dùng `this` để:

- Ghi tên lớp bằng `getClass()`.
- Làm khóa trong `synchronized (this)`.
- Truyền instance hiện tại cho một callback khác.
- So sánh `this == other`.
- Đăng ký hoặc hủy đăng ký listener dựa trên danh tính đối tượng.

Trong lambda được tạo từ phương thức instance, `this` thường là **đối tượng chủ sở hữu bao quanh**. Trong phương thức lớp ẩn danh, `this` là **đối tượng callback**. Ví dụ:

~~~java
class IdentityDemo {
    Runnable lambda() {
        return () -> System.out.println(
            this.getClass().equals(IdentityDemo.class)
        );
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(
                    this.getClass().equals(IdentityDemo.class)
                );
            }
        };
    }

    void demo() {
        lambda().run();     // true
        anonymous().run();  // false
    }
}
~~~

Trong ví dụ này, `IdentityDemo` không bị kế thừa thành một lớp con tại thời điểm chạy, nên so sánh `getClass().equals(IdentityDemo.class)` cho kết quả như ghi chú. Nếu `this` là instance của **lớp con**, so sánh lớp chính xác sẽ khác; khi cần hỏi một đối tượng “có thuộc loại này không”, thường `instanceof` phù hợp hơn.

**Không dùng tên lớp runtime của lambda như một hợp đồng**. Java có thể hiện thực lambda bằng cơ chế khác nhau; tên lớp, cách cấp phát, cách cache instance và identity của đối tượng lambda không phải những chi tiết nên dựa vào để mô hình nghiệp vụ.

### Khóa đồng bộ phải là một quyết định có chủ đích

~~~java
class LockOwner {
    private int count = 0;

    Runnable lambdaIncrement() {
        return () -> {
            synchronized (this) {
                count++;
            }
        };
    }

    Runnable anonymousIncrement() {
        return new Runnable() {
            @Override
            public void run() {
                synchronized (this) {
                    count++;
                }
            }
        };
    }
}
~~~

Hai đoạn mã dùng **hai monitor khác nhau**:

- `synchronized(this)` trong lambda khóa **`LockOwner`**.
- `synchronized(this)` trong lớp ẩn danh khóa **đối tượng `Runnable` ẩn danh**.

Vì vậy, việc thay lớp ẩn danh bằng lambda trong trường hợp này **thay đổi cơ chế phối hợp giữa các luồng**. Thậm chí lớp ẩn danh có monitor riêng cũng không nhất thiết bảo vệ `count` nếu các callback khác sửa `count` dưới những monitor khác.

Một thiết kế rõ hơn là đặt khóa tại chủ sở hữu trạng thái:

~~~java
class ExplicitLock {
    private final Object lock = new Object();
    private int count = 0;

    Runnable increment() {
        return () -> {
            synchronized (lock) {
                count++;
            }
        };
    }

    int count() {
        synchronized (lock) {
            return count;
        }
    }
}
~~~

Ở đây **mọi đường đọc/ghi `count` trong ví dụ** dùng cùng `lock`. Nếu hệ thống có những đường truy cập khác, chúng cũng phải tuân theo hợp đồng đồng bộ. Lambda không tự làm mã đa luồng an toàn; tính đúng đắn đến từ việc bảo vệ và điều phối trạng thái được chia sẻ.

## 12. Đổi từ anonymous class sang lambda: phép thay thế không hoàn toàn cơ học

### Trường hợp tương đối an toàn

~~~java
import java.util.List;

class SimpleReplacement {
    void demo() {
        List<String> names = List.of("An", "Bình");

        names.forEach(new java.util.function.Consumer<String>() {
            @Override
            public void accept(String name) {
                System.out.println(name);
            }
        });

        names.forEach(name -> System.out.println(name));
    }
}
~~~

Cả hai callback chỉ nhận `name` và in ra nội dung. Không có việc sử dụng `this` hoặc `super`, không có trường riêng, không dựa trên danh tính callback. **Trong ví dụ cụ thể này**, việc rút gọn thể hiện cùng mục đích. Tuy nhiên, `System.out.println` là tác dụng phụ nên hai lần `forEach` thực sự tạo **hai lượt log**; khi refactor ứng dụng, ta thay một cách viết bằng cách kia, không giữ cả hai lời gọi.

### Trường hợp phải kiểm tra this

~~~java
class RefactorTrap {
    private int total = 0;

    Runnable oldCallback() {
        return new Runnable() {
            private int localCalls = 0;

            @Override
            public void run() {
                localCalls++;
                RefactorTrap.this.total += localCalls;
            }
        };
    }
}
~~~

Lớp ẩn danh có **bộ đếm riêng** `localCalls`. Không thể đơn giản thay `new Runnable() { ... }` bằng `() -> { localCalls++; total += localCalls; }`, bởi lambda không có trường `localCalls` của chính nó. Nếu dùng một biến cục bộ `int localCalls` rồi cố tăng, Java sẽ từ chối capture do biến không effectively final.

Muốn chuyển đổi đúng, cần quyết định **trạng thái bộ đếm thuộc về ai**. Ví dụ có thể dùng một đối tượng trạng thái riêng cho mỗi callback, hoặc tốt hơn là thiết kế một hành động nhận và trả **giá trị trạng thái mới** nếu nghiệp vụ cho phép.

### Trường hợp refactor làm đổi this

~~~java
class RefactorReceiver {
    private final String id = "receiver";

    Runnable oldCallback() {
        return new Runnable() {
            @Override
            public void run() {
                System.out.println(this.getClass().getSimpleName());
            }
        };
    }

    Runnable newCallback() {
        return () -> System.out.println(
            this.getClass().getSimpleName()
        );
    }
}
~~~

`oldCallback` quan sát **lớp ẩn danh**; `newCallback` quan sát **`RefactorReceiver`**. Chúng không tương đương nếu chương trình thực sự cần thông tin hoặc danh tính của callback. Hơn nữa, **tên lớp ẩn danh** không phải một định danh ổn định để thiết kế nghiệp vụ; khi cần metadata, nên truyền metadata thành giá trị rõ ràng.

## 13. this và method reference: cùng đối tượng đích nhưng cách gọi khác

Java cung cấp **method reference** để trỏ tới một phương thức đã biết:

~~~java
class NotificationPanel {
    private int refreshCount = 0;

    private void refresh() {
        refreshCount++;
    }

    Runnable lambda() {
        return () -> this.refresh();
    }

    Runnable methodReference() {
        return this::refresh;
    }

    int refreshCount() {
        return refreshCount;
    }
}
~~~

Trong hai biểu thức được tạo từ **phương thức instance của `NotificationPanel`**, `this` chỉ đối tượng `NotificationPanel` hiện tại; `this::refresh` biểu thị **method reference gắn với receiver đó**.

Tuy nhiên, method reference **không phải dạng viết ngắn tương đương vô điều kiện với mọi lambda**. Ví dụ, **receiver expression** của method reference dạng `expression::method` được đánh giá **khi tạo method reference**; trong lambda `() -> expression.method()`, biểu thức receiver có thể chỉ được đánh giá **khi callback được gọi**:

~~~java
import java.util.function.Supplier;

class ReceiverTiming {
    private static final class Target {
        String name() { return "OK"; }
    }

    private static Target createTarget() {
        System.out.println("create");
        return new Target();
    }

    void demo() {
        Supplier<String> reference = createTarget()::name;
        // In "create" ngay lúc tạo reference.

        Supplier<String> lambda = () -> createTarget().name();
        // Chưa gọi createTarget lần thứ hai.

        reference.get(); // Không tạo thêm Target.
        lambda.get();    // Bây giờ mới in "create" lần nữa.
    }
}
~~~

Điều này liên quan trực tiếp tới **tác dụng phụ và lazy evaluation**. Nếu `createTarget()` chỉ là phép tính thuần, hai cách thường cho cùng chuỗi kết quả; nếu nó ghi log, đọc đồng hồ hoặc tạo kết nối, **thời điểm và số lần thực hiện** khác nhau.

Khi thay `() -> this.refresh()` bằng `this::refresh`, receiver đã là `this` ổn định của vị trí hiện tại nên khác biệt trên ít quan trọng hơn; nhưng vẫn cần kiểm tra ngữ nghĩa của callback, exception và phương thức được tham chiếu.

## 14. Target typing, overload và khả năng dùng lambda

Lambda được kiểm tra dựa trên **kiểu đích**, không chỉ dựa trên hình dạng `() -> ...`. Hai interface có thể cùng số tham số nhưng khác kiểu trả về:

~~~java
import java.util.function.Supplier;

class TargetTypes {
    void demo() {
        Runnable action = () -> System.out.println("run");
        Supplier<Integer> value = () -> 42;

        action.run();
        System.out.println(value.get()); // 42

        // Không biên dịch: Runnable.run() trả void,
        // không chấp nhận một lambda biểu thức trả số.
        // Runnable wrong = () -> 42;
    }
}
~~~

Một số lời gọi overload nhận nhiều functional interface có hình dạng tương tự có thể làm **suy luận kiểu không đủ để lựa chọn overload**. Khi gặp trường hợp mơ hồ, có thể cung cấp kiểu đích rõ hơn bằng biến trung gian hoặc ép kiểu hợp lệ:

~~~java
import java.util.concurrent.Callable;

class OverloadChoice {
    static void choose(Runnable action) {
        action.run();
    }

    static void choose(Callable<String> action) throws Exception {
        System.out.println(action.call());
    }

    static void demo() throws Exception {
        Callable<String> typed = () -> "hello";
        choose(typed); // Chọn overload Callable<String>.

        choose((Runnable) () -> System.out.println("run"));
    }
}
~~~

Không phải mọi overload đều mơ hồ; trình biên dịch Java có các quy tắc chọn phương thức dựa trên kiểu, giá trị trả về, tính tương thích và mức độ cụ thể của các overload. **Điểm cần nhớ** là một biểu thức lambda không có “kiểu lớp độc lập” để ta suy luận như `new SomeClass()`; kiểu đích ảnh hưởng cách tham số và thân lambda được kiểm tra.

### Lambda không bắt buộc có tham số khai báo kiểu tường minh

~~~java
import java.util.function.BiFunction;

class ParameterInference {
    BiFunction<Integer, Integer, Integer> add1 =
        (left, right) -> left + right;

    BiFunction<Integer, Integer, Integer> add2 =
        (Integer left, Integer right) -> left + right;
}
~~~

Cả hai thể hiện cùng phép cộng theo kiểu `BiFunction<Integer, Integer, Integer>`. Java còn hỗ trợ cú pháp `var` cho tham số lambda theo quy tắc của phiên bản ngôn ngữ phù hợp, nhưng việc dùng `var` không thay đổi nguyên tắc `this` được giải quyết theo phạm vi bao quanh.

## 15. return, ngoại lệ và lỗi trình biên dịch thường gặp

Trong lambda có thân khối, `return` trả kết quả **của lambda**, không phải thoát khỏi phương thức bao ngoài:

~~~java
import java.util.function.Function;

class ReturnScope {
    String format(String input) {
        Function<String, String> normalize = value -> {
            if (value.isBlank()) {
                return "(empty)"; // Trả từ normalize.apply(...).
            }
            return value.trim();
        };

        String result = normalize.apply(input);
        return "Value: " + result; // Trả từ format(...).
    }
}
~~~

Một lớp ẩn danh triển khai `Function` cũng có `return` trong thân `apply`, nhưng đó là phương thức riêng của lớp ẩn danh. **Không được hiểu `return` bên trong lambda như `return` của phương thức tạo callback**.

Với **checked exception**, compiler kiểm tra thân lambda theo phương thức trừu tượng của kiểu đích:

~~~java
import java.io.IOException;
import java.util.concurrent.Callable;
import java.util.function.Supplier;

class CheckedExceptions {
    static String readValue() throws IOException {
        return "data";
    }

    void demo() throws Exception {
        Callable<String> allowed = () -> readValue();
        System.out.println(allowed.call());

        // Không biên dịch nếu không xử lý IOException:
        // Supplier<String> invalid = () -> readValue();
        // Supplier.get() không khai báo throws IOException.

        Supplier<String> handled = () -> {
            try {
                return readValue();
            } catch (IOException ex) {
                return "fallback";
            }
        };
    }
}
~~~

Việc dùng lambda không tự biến lỗi checked thành unchecked; nó vẫn tuân theo **hợp đồng kiểu đích**.

### Bảng chẩn đoán lỗi khi làm việc với lambda

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `non-static variable this cannot be referenced from a static context` | Lambda dùng `this` ở static context | Truyền instance tường minh hoặc tạo lambda từ instance method |
| Biến cục bộ phải final/effectively final | Gán lại biến được capture | Đưa giá trị riêng vào `final` local hoặc thiết kế trạng thái tường minh |
| Tên tham số lambda đã được khai báo | Trùng tên với local/parameter trong phạm vi bao quanh | Đổi tên tham số lambda |
| `this.method()` gọi sai đối tượng sau refactor | `this` đã đổi từ anonymous instance sang enclosing instance | Chỉ rõ receiver hoặc giữ cấu trúc phù hợp |
| Không dùng được lambda | Kiểu đích không phải functional interface phù hợp | Chọn interface đúng hoặc dùng class/anonymous class |
| Overload không xác định | Nhiều functional interface cùng tương thích | Khai báo biến kiểu đích hoặc dùng cast hợp lệ |
| Checked exception bị từ chối | SAM không khai báo exception đó | Xử lý ngoại lệ hoặc chọn interface/hợp đồng phù hợp |
| Dữ liệu thay đổi ngoài dự kiến | Lambda sửa trường hoặc đối tượng mutable được capture | Tách hàm thuần, quản lý quyền sở hữu và đồng bộ |

Thông điệp compiler chính xác có thể khác theo phiên bản JDK và công cụ IDE. Nhưng nguyên tắc chung là **đọc kiểu đích, nơi khai báo tên và đối tượng nhận lệnh gọi** trước khi sửa mã.

## 16. Liên hệ với lập trình hàm: lambda là công cụ, không phải bảo chứng tính thuần

Java cho phép truyền **hành vi** như dữ liệu thông qua functional interface. Nhờ lambda, các phép `map`, `filter`, `reduce`, `collect` hoặc các API callback có thể được viết ngắn gọn và có cấu trúc.

~~~java
import java.util.List;

class PurePipeline {
    List<Integer> evenSquares(List<Integer> values) {
        return values.stream()
            .filter(value -> value % 2 == 0)
            .map(value -> value * value)
            .toList();
    }
}
~~~

Trong ví dụ, các callback là hàm biến đổi dữ liệu, không ghi vào trạng thái ngoài. Với một danh sách đầu vào ổn định, kết quả có thể được suy luận từ các phép toán đã nêu. Phương thức tạo **một danh sách kết quả mới**; nó không thực hiện thay đổi tại nguồn.

Ngược lại:

~~~java
import java.util.ArrayList;
import java.util.List;

class SideEffectPipeline {
    List<Integer> transform(List<Integer> values) {
        List<Integer> observed = new ArrayList<>();
        List<Integer> result = values.stream()
            .peek(observed::add)
            .map(value -> value * 2)
            .toList();

        // Đừng dùng observed như một cơ chế nghiệp vụ bắt buộc:
        // stream có thể tối ưu/dừng sớm hoặc thay cách tiêu thụ.
        return result;
    }
}
~~~

`peek` chủ yếu phục vụ quan sát/chẩn đoán trong những trường hợp thích hợp. Không nên dùng một hiệu ứng phụ bên trong pipeline stream làm **bằng chứng rằng một hành động nghiệp vụ chắc chắn sẽ diễn ra đúng số lần và đúng thứ tự**: đặc biệt khi stream có thao tác ngắn mạch, pipeline song song hoặc tối ưu hợp lệ. Hệ thống cần lưu kết quả, ghi sự kiện hay gửi thông báo nên có **ranh giới hiệu ứng được điều phối rõ ràng**.

### Vì sao mutable capture nguy hiểm trong parallel stream?

~~~java
import java.util.ArrayList;
import java.util.List;

class ParallelHazard {
    List<Integer> unsafe(List<Integer> values) {
        List<Integer> result = new ArrayList<>();

        values.parallelStream().forEach(result::add);
        // Không an toàn: nhiều worker sửa ArrayList không đồng bộ.
        return result;
    }
}
~~~

`ArrayList` không được thiết kế cho các lời gọi `add` đồng thời như vậy. Điều này có thể gây dữ liệu thiếu, sai hoặc hành vi không mong muốn. Với mục tiêu tạo danh sách kết quả, hãy dùng phép **thu thập có thiết kế phù hợp**:

~~~java
import java.util.List;

class ParallelSafeShape {
    List<Integer> doubled(List<Integer> values) {
        return values.parallelStream()
            .map(value -> value * 2)
            .toList();
    }
}
~~~

Ở ví dụ sau, việc tích lũy kết quả do triển khai stream thực hiện theo hợp đồng của phép terminal operation; callback `map` không sửa danh sách chia sẻ bên ngoài. Tuy nhiên, **parallel không chắc nhanh hơn sequential**: còn phụ thuộc kích thước dữ liệu, chi phí từng phép và chi phí điều phối.

### Dùng record và hàm thuần để tránh trạng thái ẩn

~~~java
record Account(String id, long balanceCents) {}

class AccountOperations {
    static Account deposit(Account old, long amountCents) {
        if (amountCents <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        return new Account(
            old.id(),
            Math.addExact(old.balanceCents(), amountCents)
        );
    }
}
~~~

`deposit` trả một `Account` mới thay vì sửa đối tượng cũ. Nó dùng phép `Math.addExact` để không âm thầm tràn số `long`; nếu dữ liệu ngoài miền hợp lệ, ví dụ chọn ngoại lệ như một cách báo lỗi **có thể quan sát được**. Trong một lõi hàm mong muốn mô hình hóa đầy đủ lỗi như dữ liệu, có thể thay ngoại lệ dự kiến bằng kiểu `Result`.

Sự lựa chọn giữa ngoại lệ và dữ liệu lỗi là vấn đề **hợp đồng nghiệp vụ**; bản thân record hoặc lambda không giải quyết tất cả.

## 17. Kiểm thử khác biệt this và phạm vi bằng ví dụ nhỏ

Khi thay một anonymous class bằng lambda, nên có kiểm thử xác nhận **đối tượng bị tác động**. Một ví dụ có thể kiểm tra bằng giá trị:

~~~java
class CallbackStateTest {
    private int events = 0;

    Runnable lambda() {
        return () -> events++;
    }

    Runnable anonymous() {
        return new Runnable() {
            @Override
            public void run() {
                CallbackStateTest.this.events++;
            }
        };
    }

    int events() {
        return events;
    }

    public static void main(String[] args) {
        CallbackStateTest owner = new CallbackStateTest();
        owner.lambda().run();
        owner.anonymous().run();

        if (owner.events() != 2) {
            throw new AssertionError("Expected two events");
        }
    }
}
~~~

Ở ví dụ này, hai cách cùng tăng **trường của `CallbackStateTest`** vì lớp ẩn danh dùng `CallbackStateTest.this` một cách tường minh. Đây là một điều kiện hợp lý để refactor, nhưng muốn đánh giá toàn bộ đoạn mã còn phải kiểm tra:

- Có dùng `this` hoặc `super` ở chỗ khác không?
- Có trường/phương thức riêng của lớp ẩn danh không?
- Có dựa vào `getClass()`, identity hoặc monitor của callback không?
- Có capture biến cục bộ được gán lại không?
- Callback được chạy **khi nào**, bao nhiêu lần và ở luồng nào?
- Nó có tạo tác dụng phụ như ghi log, sửa danh sách hoặc gọi I/O không?
- Kiểu đích có đúng là functional interface và tương thích với ngoại lệ không?

### Từ this ngầm sang phụ thuộc tường minh

Nếu cần dễ kiểm thử và tránh logic bám vào trạng thái của `this`, có thể đưa dữ liệu vào một hàm thuần:

~~~java
import java.util.function.IntUnaryOperator;

class TaxCalculation {
    private int extraFee = 5;

    IntUnaryOperator implicit() {
        return value -> value + this.extraFee;
    }

    static int addFee(int value, int fee) {
        return value + fee;
    }

    IntUnaryOperator snapshot() {
        int fee = this.extraFee;
        return value -> addFee(value, fee);
    }
}
~~~

`implicit` đọc trường `extraFee` **mỗi khi callback chạy**; nếu trường này thay đổi giữa các lần gọi, kết quả có thể thay đổi. `snapshot` chụp giá trị `fee` vào một biến cục bộ effectively final **lúc tạo callback**, nên mỗi lần callback chạy dùng cùng con số đó. Sự khác biệt không xuất phát từ việc `IntUnaryOperator` có thuần hay không, mà từ **nguồn dữ liệu được đọc và thời điểm đọc**.

Nếu ngữ nghĩa nghiệp vụ yêu cầu phí thay đổi theo thời gian thực, snapshot có thể không phù hợp. Nếu yêu cầu tính toán nhất quán theo **một phiên bản chính sách đã xác định**, snapshot giúp thiết kế rõ hơn.

## 18. Bài tập thực hành

### Bài 1 — Dự đoán this

Không chạy mã trước khi dự đoán:

~~~java
class Exam {
    private String value = "outer";

    void run() {
        Runnable a = () -> System.out.println(this.value);
        Runnable b = new Runnable() {
            private String value = "inner";
            @Override
            public void run() {
                System.out.println(this.value);
                System.out.println(Exam.this.value);
            }
        };
        a.run();
        b.run();
    }
}
~~~

Hỏi: ba dòng in ra là gì? Giải thích từng `this` thuộc instance nào và tại sao `Exam.this` khác `this` trong lớp ẩn danh.

### Bài 2 — Biên dịch hay không biên dịch?

Phân loại từng dòng sau là hợp lệ hay lỗi khi đặt trong một phương thức instance:

~~~java
int threshold = 10;

java.util.function.IntPredicate p =
    x -> x > threshold;

// java.util.function.IntPredicate q =
//     threshold -> threshold > 0;

// Runnable r = () -> {
//     int threshold = 20;
// };
~~~

Sau đó thử gán lại `threshold = 15` khi `p` vẫn capture biến. Dự đoán thông điệp compiler và giải thích thế nào là effectively final.

### Bài 3 — Dự đoán thời điểm đọc trạng thái

Tạo lớp có trường `rate`. Viết hai callback:

- `() -> value * this.rate`: đọc trường khi callback chạy.
- Capture `final int snapshot = this.rate` rồi trả `() -> value * snapshot`.

Thay đổi `rate` giữa hai lần gọi. So sánh kết quả, và nêu tình huống nghiệp vụ phù hợp với từng cách.

### Bài 4 — Refactor an toàn từ lớp ẩn danh

Chuyển một `Comparator<String>` ở dạng anonymous class sang lambda, nhưng không thay thứ tự so sánh. Bắt đầu từ:

~~~java
java.util.Comparator<String> byLength =
    new java.util.Comparator<String>() {
        @Override
        public int compare(String a, String b) {
            return Integer.compare(a.length(), b.length());
        }
    };
~~~

Viết phiên bản lambda và kiểm tra với các chuỗi độ dài khác nhau. Giải thích vì sao trường hợp này dễ chuyển đổi hơn lớp ẩn danh dùng `this` hoặc trường riêng.

### Bài 5 — Lớp ẩn danh có trạng thái riêng

Từ ví dụ `IndependentState.counter()`, tạo hai instance bộ đếm và gọi xen kẽ. Giải thích vì sao mỗi instance có trạng thái riêng. Sau đó tạo phiên bản lambda bằng một `AtomicInteger` được tạo bên trong factory; kiểm tra các callback không chia sẻ cùng bộ đếm khi mỗi lần factory tạo một đối tượng mới.

### Bài 6 — Lỗi đồng bộ hóa do thay this

Cho `LockOwner` ở mục 11. Hãy xác định `synchronized(this)` khóa gì trong lambda và trong lớp ẩn danh. Viết một phiên bản dùng `private final Object lock` và yêu cầu mọi đường đọc/ghi `count` dùng cùng monitor. Giải thích vì sao ngay cả một lambda “không có lỗi compile” vẫn có thể làm sai an toàn luồng.

### Bài 7 — Nested lambda trong lớp ẩn danh

Từ `LexicalLocation.createdInsideAnonymousClass()`, thêm một trường `name` trong lớp bao ngoài và một trường cùng tên trong lớp ẩn danh. Viết một lambda bên trong `run()` in `this.name` và `LexicalLocation.this.name`. Dự đoán kết quả rồi chạy để kiểm tra.

### Bài 8 — Callback thuần và tác dụng phụ

Viết hai cách tạo danh sách bình phương số chẵn từ `List<Integer>`:

1. Dùng `stream().filter(...).map(...).toList()` với callback thuần.
2. Dùng một mảng ngoài và thêm phần tử bằng callback có `add`.

So sánh khả năng kiểm thử, trạng thái dùng chung và nguy cơ khi thay pipeline thành `parallelStream()`. Đề xuất nơi ghi log hoặc lưu kết quả nếu nghiệp vụ thực sự cần hiệu ứng.

### Bài 9 — Kiểm tra tính đúng đắn khi thay method reference

So sánh:

~~~java
java.util.function.Supplier<String> a =
    createTarget()::name;

java.util.function.Supplier<String> b =
    () -> createTarget().name();
~~~

Giả sử `createTarget()` ghi một dòng log và trả đối tượng có phương thức `name()`. Xác định lúc log xuất hiện, số lần gọi `createTarget()` sau hai lượt `get()` và vì sao phép thay thế hai cách viết không an toàn nếu tạo receiver có hiệu ứng.

## 19. Checklist khi dùng lambda trong thiết kế phần mềm

Trước khi đưa lambda vào một API, hoặc thay anonymous class bằng lambda:

1. **Xác định functional interface**: phương thức trừu tượng nhận/trả kiểu gì và có `throws` checked exception nào?
2. **Đọc vị trí lambda được khai báo**: `this`/`super` ở đây là đối tượng/lớp nào?
3. **Kiểm tra phạm vi tên**: tham số lambda hoặc local mới có trùng với biến cục bộ bao ngoài không?
4. **Kiểm tra capture**: biến cục bộ có final/effectively final không? Tham chiếu được capture có trỏ tới dữ liệu mutable?
5. **Kiểm tra trạng thái instance**: lambda có đọc hoặc sửa trường qua `this` không? Điều đó có phù hợp với mong muốn về tính thuần?
6. **Kiểm tra thời điểm thực thi**: callback chạy ngay, chạy sau, chạy lại nhiều lần, chạy ở luồng khác hay được tiêu thụ một phần?
7. **Kiểm tra identity/đồng bộ hóa**: có đang dùng `this` làm khóa hoặc metadata không? Có thể thay bằng đối tượng khóa/giá trị tường minh không?
8. **Kiểm tra ngữ nghĩa refactor**: lớp ẩn danh có trường/phương thức riêng, `super` hay trạng thái đặc thù không?
9. **Kiểm tra hiệu ứng**: việc đọc đồng hồ, ngẫu nhiên, I/O hoặc sửa dữ liệu có nằm đúng ranh giới cần quản lý không?
10. **Kiểm thử hành vi**: kiểm tra cả kết quả giá trị và những điều quan sát được như thứ tự gọi, trạng thái thay đổi, lỗi và an toàn đồng thời.

Nếu chỉ cần một phép biến đổi thuần trên giá trị, **lambda ngắn có tên tham số rõ nghĩa** thường là lựa chọn dễ đọc nhất. Khi callback mang theo trạng thái đặc thù, cần đối tượng tự quản lý vòng đời hoặc có nhiều trách nhiệm, một **class có tên rõ** đôi khi phù hợp hơn cả lambda lẫn anonymous class.

## Ghi nhớ

**`this` trong Java lambda được giải quyết theo phạm vi từ vựng của nơi lambda xuất hiện; `this` trong phương thức lớp ẩn danh là instance của lớp ẩn danh.** `super` cũng có khác biệt tương ứng. Lambda không mở một tầng phạm vi tên như lớp ẩn danh, nên không thể khai báo lại tham số/biến cục bộ cùng tên với local đang ở phạm vi bao quanh. Cả lambda và lớp ẩn danh đều chỉ capture các biến cục bộ **final hoặc effectively final**, nhưng điều đó **không làm những đối tượng mutable được capture trở nên bất biến**.

Đối với **Functional Programming**, lambda chỉ là công cụ để truyền một phép tính như giá trị; **tính thuần đến từ hành vi**, không đến từ cú pháp `->`. Khi viết hoặc refactor callback, hãy xác định rõ **receiver của `this`**, **nguồn trạng thái được đọc**, **thời điểm thực thi**, **tác dụng phụ**, và **hợp đồng đồng thời**. Giữ những phụ thuộc ấy tường minh sẽ giúp mã Java dễ suy luận và kiểm thử hơn, đồng thời tránh các lỗi tinh vi mà trình biên dịch không nhất thiết phát hiện.
