# Factory, Template Method và các lựa chọn thay thế bằng hàm bậc cao

Lập trình hướng đối tượng và lập trình hàm thường giải quyết **những nhu cầu thiết kế giống nhau** nhưng đặt điểm mở rộng ở những chỗ khác nhau. Một hệ thống cần thay đổi cách tạo đối tượng, chọn quy tắc tính giá, xác thực đơn hàng hoặc thay thế một bước xử lý mà không sao chép cả thuật toán. Lập trình hướng đối tượng có các mẫu **Factory Method**, **Abstract Factory**, **Template Method** và **Strategy**. Lập trình hàm có thể diễn đạt nhiều điểm biến thiên ấy bằng **hàm bậc cao** (*higher-order function*): nhận một hàm khác làm đối số hoặc trả về một hàm.

Ví dụ, thay vì tạo lớp con chỉ để đổi cách sinh thông báo, một phương thức có thể nhận `Supplier<Message>`. Thay vì kế thừa một lớp xử lý rồi override bước tính phí, một pipeline có thể nhận `Function<Order, Quote>`. Hai cách không hoàn toàn thay thế cho nhau: **kế thừa, constructor, vòng đời tài nguyên, thứ tự hiệu ứng, bất biến và hợp đồng API** đều có ý nghĩa.

Bài học thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu của module là hiểu pure function, dữ liệu bất biến, hàm bậc cao, hợp thành và cách kiểm soát tác dụng phụ; vì thế ta sẽ xem Factory và Template Method như **hai lựa chọn tổ chức tính biến thiên** trong phần mềm, chứ không coi “hướng đối tượng” là điều phải loại bỏ.

Các ví dụ nhắm tới **Java 17** và thư viện chuẩn. `record` được dùng để mô hình hóa dữ liệu có tên, `Function`/`Supplier`/`Consumer` là các functional interface có sẵn. Những đoạn mã được đánh dấu *minh họa riêng* không nhất thiết là một chương trình độc lập khi ghép tất cả vào cùng tệp; ví dụ có `main` đầy đủ sẽ được ghi rõ. Không có yêu cầu thêm framework hoặc dependency ngoài JDK cho các ví dụ chính.

## 1. Mục tiêu học tập và câu hỏi thiết kế cốt lõi

Sau khi học, bạn có thể:

- Phân biệt **static factory method**, **Factory Method pattern** và **Abstract Factory** mà không đánh đồng chúng với một lambda.
- Nhận biết khi nào `Supplier<T>`, `Function<A,R>`, `BiFunction<A,B,R>`, method reference hoặc một factory interface có tên phù hợp với công việc tạo đối tượng.
- So sánh **Template Method dùng kế thừa và override** với **pipeline nhận những hàm triển khai từng bước**.
- Giải thích sự khác nhau giữa **thay đổi thuật toán**, **thay đổi đối tượng tạo ra** và **thay đổi vòng đời đối tượng**.
- Giữ các **bất biến**, quy tắc thứ tự và ranh giới I/O khi chuyển từ một mẫu OOP sang composition.
- Phân tích `this`, closure, trạng thái mutable, exception, đa luồng và việc hoãn đánh giá của callback.
- Thiết kế các test double cho factory và pipeline mà không cần tạo nhiều lớp con chỉ phục vụ kiểm thử.
- Chọn kế thừa hay hợp thành dựa trên yêu cầu thực thay vì chỉ dựa vào số dòng mã.

Câu hỏi xuyên suốt là:

> **Phần nào của hành vi phải ổn định, phần nào phải thay đổi, và bằng hợp đồng nào ta cho phép thay đổi phần đó?**

Khi trả lời rõ, ta có thể chọn lớp con, object strategy, functional interface hoặc một cấu trúc kết hợp.

## 2. Factory là một họ ý tưởng, không phải một mẫu duy nhất

Trong mã Java, chữ “factory” có thể chỉ những cơ chế khác nhau:

| Khái niệm | Hình thức điển hình | Điểm thay đổi |
| --- | --- | --- |
| **Static factory method** | `UserId.of(text)` hoặc `Widget.create(...)` | Phương thức có tên chọn cách tạo/kiểm tra/trả đối tượng |
| **Factory Method pattern** | Lớp cơ sở khai báo factory method, lớp con override | Lớp con quyết định loại sản phẩm được tạo |
| **Abstract Factory** | Interface tạo **một họ** đối tượng liên quan | Thay cả bộ sản phẩm nhất quán |
| **Factory function** | `Supplier<T>`, `Function<Config,T>`, constructor reference | Truyền cách tạo đối tượng như một giá trị |

Chúng có thể cho cùng **kết quả quan sát được** trong một ca đơn giản, nhưng không có cùng cấu trúc. Ví dụ, một phương thức `static of(...)` trong record không tự trở thành *Factory Method pattern* của GoF chỉ vì tên có chữ “factory”.

~~~java
import java.util.Objects;

record UserId(String value) {
    UserId {
        Objects.requireNonNull(value, "value");
        if (value.isBlank()) {
            throw new IllegalArgumentException("empty user id");
        }
    }

    static UserId of(String raw) {
        return new UserId(raw.trim());
    }
}

UserId id = UserId.of("  u-42  ");
System.out.println(id.value()); // u-42
~~~

Ở đây `of` là **static factory có tên**: nó có thể chuẩn hóa và kiểm tra đầu vào. Nó không dùng kế thừa hay dynamic dispatch để quyết định sản phẩm. Đây vẫn là một thiết kế tốt khi muốn đặt tên phép tạo đối tượng rõ hơn constructor.

## 3. Factory Method bằng kế thừa: lớp con chọn sản phẩm

Giả sử ứng dụng có hai dạng thông báo. Mọi thông báo đều có `render()`, nhưng logic tạo thông báo có thể khác:

~~~java
interface Notice {
    String render();
}

record EmailNotice(String title) implements Notice {
    @Override
    public String render() {
        return "EMAIL: " + title;
    }
}

record SmsNotice(String text) implements Notice {
    @Override
    public String render() {
        return "SMS: " + text;
    }
}

abstract class NoticeCreator {
    // Factory Method: lớp con quyết định sản phẩm.
    protected abstract Notice createNotice(String message);

    // Thuật toán chung dùng sản phẩm được tạo.
    public final String deliverPreview(String message) {
        Notice notice = createNotice(message);
        return notice.render();
    }
}

final class EmailNoticeCreator extends NoticeCreator {
    @Override
    protected Notice createNotice(String message) {
        return new EmailNotice(message);
    }
}

final class SmsNoticeCreator extends NoticeCreator {
    @Override
    protected Notice createNotice(String message) {
        return new SmsNotice(message);
    }
}
~~~

Người gọi chọn một đối tượng creator:

~~~java
NoticeCreator creator = new EmailNoticeCreator();

System.out.println(
    creator.deliverPreview("Thông báo hệ thống")
); // EMAIL: Thông báo hệ thống
~~~

Mô hình ở đây:

~~~text
NoticeCreator
├── createNotice(message)  ← điểm mở rộng bằng override
└── deliverPreview(message) ← dùng sản phẩm theo hợp đồng Notice
      ▲
      │
EmailNoticeCreator / SmsNoticeCreator
      │
      └── tạo EmailNotice / SmsNotice
~~~

**Giá trị của mẫu:** caller làm việc với `NoticeCreator` và `Notice`, không phải biết mọi kiểu sản phẩm. Lớp con có thể gắn với một cấu hình, resource hoặc quy trình tạo riêng.

**Chi phí:** mỗi biến thể tạo có thể cần thêm lớp con; lựa chọn được gắn với **kiểu đối tượng creator**, không dễ truyền như một tham số tùy ý trong cùng một lời gọi.

Lưu ý: `deliverPreview` ở ví dụ chỉ trả chuỗi, không thực sự gửi email/SMS. Khi thêm I/O thật, cần chính sách lỗi và hiệu ứng riêng.

## 4. Thay điểm mở rộng bằng Supplier<Notice>

Nếu cách tạo sản phẩm **không cần thông tin đầu vào**, một `Supplier<Notice>` có thể thay vai trò factory method trong một trường hợp nhỏ:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

final class NoticePreview {
    private final Supplier<? extends Notice> factory;

    NoticePreview(Supplier<? extends Notice> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render() {
        Notice notice = Objects.requireNonNull(
            factory.get(),
            "factory result"
        );
        return notice.render();
    }
}

NoticePreview email = new NoticePreview(
    () -> new EmailNotice("Bảo trì")
);

NoticePreview sms = new NoticePreview(
    () -> new SmsNotice("Mã xác nhận")
);

System.out.println(email.render()); // EMAIL: Bảo trì
System.out.println(sms.render());   // SMS: Mã xác nhận
~~~

`NoticePreview` không có lớp con nào. Thay vì **override phương thức trong subclass**, ta **truyền cách tạo đối tượng** vào constructor.

Về mặt kiểu:

\[
\operatorname{Supplier<Notice>} : ()\rightarrow Notice
\]

Đây là một ví dụ của **hàm bậc cao**: `NoticePreview` nhận một đối tượng hàm rồi quyết định **khi nào gọi `get()`**.

### Supplier không mặc định tạo đối tượng mới

~~~java
Notice shared = new EmailNotice("Đã lưu");

Supplier<Notice> alwaysSame = () -> shared;
Supplier<Notice> newEachTime =
    () -> new EmailNotice("Đã lưu");
~~~

Hai Supplier có cùng chữ ký nhưng khác **quy tắc vòng đời**. `alwaysSame.get()` trả cùng một instance; `newEachTime.get()` mô tả yêu cầu tạo instance mới mỗi lần được gọi. Với record bất biến đơn giản, khác biệt identity có thể ít quan trọng; với kết nối mạng, buffer hoặc đối tượng có trạng thái, nó rất quan trọng.

Không thể suy “`Supplier<T>` là prototype scope” chỉ từ type. **Vòng đời phải là một phần của hợp đồng API.**

## 5. Khi factory cần dữ liệu: Function, BiFunction và constructor reference

Ví dụ Factory Method ở mục 3 cần tham số `message`. Ta có thể diễn đạt đúng cùng chữ ký bằng `Function<String, Notice>`:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class MessagePreview {
    private final Function<String, ? extends Notice> factory;

    MessagePreview(Function<String, ? extends Notice> factory) {
        this.factory = Objects.requireNonNull(factory, "factory");
    }

    String render(String message) {
        Notice result = Objects.requireNonNull(
            factory.apply(message),
            "created notice"
        );
        return result.render();
    }
}

MessagePreview email = new MessagePreview(EmailNotice::new);
MessagePreview sms = new MessagePreview(SmsNotice::new);

System.out.println(email.render("Xin chào")); // EMAIL: Xin chào
System.out.println(sms.render("Xin chào"));   // SMS: Xin chào
~~~

`EmailNotice::new` là **constructor reference**, tương thích `Function<String, EmailNotice>`, và được chấp nhận làm factory trả một subtype của `Notice`. Constructor chỉ chạy khi `apply(message)` được gọi, không phải lúc tạo method reference.

Với hai tham số, Java có `BiFunction<A,B,R>`:

~~~java
import java.util.function.BiFunction;

record Receipt(String id, long amountCents) {}

BiFunction<String, Long, Receipt> createReceipt = Receipt::new;

Receipt receipt = createReceipt.apply("R-7", 12500L);
System.out.println(receipt.amountCents()); // 12500
~~~

Không có một functional interface chuẩn `TriFunction` trong `java.util.function`. Nếu cần ba hoặc nhiều đối số, các lựa chọn gồm:

- Đóng gói đầu vào thành **record cấu hình có tên**.
- Định nghĩa functional interface riêng có chữ ký đúng nghiệp vụ.
- Dùng một nhà máy object có phương thức đặt tên rõ.

Chọn phương án để **đầu vào có ý nghĩa** và giảm nhầm thứ tự khi nhiều tham số cùng kiểu, thay vì chỉ làm cho lambda ngắn nhất.

## 6. Factory có kiểu cấu hình riêng: tránh tham số theo vị trí

Một API tạo đối tượng có thể có nhiều tham số:

~~~java
record RetryConfig(
    int maxAttempts,
    long delayMillis,
    boolean auditEnabled
) {
    RetryConfig {
        if (maxAttempts <= 0 || delayMillis < 0) {
            throw new IllegalArgumentException("invalid retry config");
        }
    }
}

record WorkerPolicy(
    String name,
    RetryConfig retry
) {}
~~~

Thay vì viết `BiFunction<Integer,Long,WorkerPolicy>` rồi tự tìm chỗ truyền tên và cờ boolean, có thể đặt một config record:

~~~java
import java.util.function.Function;

record WorkerSettings(
    String name,
    int maxAttempts,
    long delayMillis,
    boolean auditEnabled
) {}

Function<WorkerSettings, WorkerPolicy> createPolicy = config ->
    new WorkerPolicy(
        config.name(),
        new RetryConfig(
            config.maxAttempts(),
            config.delayMillis(),
            config.auditEnabled()
        )
    );
~~~

Ở đây:

\[
\operatorname{createPolicy} :
\operatorname{WorkerSettings}\rightarrow\operatorname{WorkerPolicy}
\]

Tạo một record kết quả là **phép biến đổi dữ liệu**: nếu không đọc môi trường, không sửa trạng thái và không có ngoại lệ với đầu vào hợp lệ, chức năng này có thể được suy luận như một hàm thuần.

**Cảnh báo về bất biến:** record không tự kiểm tra mọi thành phần. Ví dụ `WorkerPolicy` chưa cấm `name == null` hoặc `retry == null`; nếu các điều đó là bất biến của miền, hãy thêm kiểm tra ở constructor.

## 7. Factory không đồng nghĩa singleton, cache hay object pooling

Tên “factory” nói cách **cung cấp một sản phẩm**, chưa nói rõ vòng đời:

| Chính sách | Ví dụ thực thi | Ý nghĩa |
| --- | --- | --- |
| Mỗi lần một instance | `() -> new Builder()` | Mỗi `get()` chủ động tạo đối tượng |
| Dùng chung instance | `() -> sharedService` | Trả cùng service |
| Chọn dựa trên input | `cfg -> create(cfg)` | Kết quả phụ thuộc cấu hình |
| Cache theo khóa | `cfg -> cache.computeIfAbsent(cfg, this::create)` | Có trạng thái và chính sách cache |
| Pool resource | `pool::borrow` | Cần quy tắc mượn/trả và đóng tài nguyên |

Một factory có cache:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.function.Function;

class PolicyCache {
    private final ConcurrentMap<WorkerSettings, WorkerPolicy> cache =
        new ConcurrentHashMap<>();

    private final Function<WorkerSettings, WorkerPolicy> factory;

    PolicyCache(Function<WorkerSettings, WorkerPolicy> factory) {
        this.factory = java.util.Objects.requireNonNull(factory);
    }

    WorkerPolicy get(WorkerSettings settings) {
        return cache.computeIfAbsent(settings, factory);
    }
}
~~~

Đây là **một object quản lý trạng thái**, không phải hàm thuần. `ConcurrentHashMap.computeIfAbsent` có hợp đồng đồng thời riêng, không chấp nhận kết quả mapping `null` như một giá trị mới được lưu. Hàm mapping cũng không được tự ý sửa map này theo cách phá hợp đồng. Cache còn cần giới hạn kích thước, invalidation và xử lý lỗi nếu hệ thống sống lâu.

Một `Supplier` có thể nằm trong một thiết kế như vậy, nhưng **Supplier tự nó không memoize** và không quyết định thread safety.

## 8. Abstract Factory tạo một họ sản phẩm nhất quán

**Abstract Factory** không chỉ chọn một loại sản phẩm. Nó mô tả cách tạo **nhiều sản phẩm thuộc cùng một họ**:

~~~java
interface TextButton {
    String label();
}

interface TextDialog {
    String heading();
}

interface UiFamily {
    TextButton button(String label);
    TextDialog dialog(String heading);
}

record ConsoleButton(String label) implements TextButton {}
record ConsoleDialog(String heading) implements TextDialog {}

final class ConsoleUiFamily implements UiFamily {
    @Override
    public TextButton button(String label) {
        return new ConsoleButton(label);
    }

    @Override
    public TextDialog dialog(String heading) {
        return new ConsoleDialog(heading);
    }
}
~~~

Với `UiFamily`, cả button và dialog xuất phát từ cùng **chính sách họ sản phẩm**. Một họ khác có thể tạo các object cho desktop hoặc một bộ test double.

Có thể biểu diễn hai factory function bằng record:

~~~java
import java.util.function.Function;

record UiFactories(
    Function<String, TextButton> makeButton,
    Function<String, TextDialog> makeDialog
) {
    UiFactories {
        java.util.Objects.requireNonNull(makeButton);
        java.util.Objects.requireNonNull(makeDialog);
    }
}

UiFactories consoleFactories = new UiFactories(
    ConsoleButton::new,
    ConsoleDialog::new
);
~~~

Cách này có ích khi chỉ cần **một gói hàm tạo đối tượng** không trạng thái. Nhưng record hai hàm riêng biệt không tự chứng minh hai hàm thuộc cùng một họ hợp lệ; người gọi vẫn có thể kết hợp hai thành phần không tương thích. Nếu **tính nhất quán giữa sản phẩm** là bất biến quan trọng, dùng một abstract factory có tên với constructor/validation/implementation bảo đảm tính tương thích sẽ hợp lý hơn.

Không nên chỉ vì đã biết `Supplier` mà thay mọi Abstract Factory bằng các hàm rời rạc.

## 9. Dependency Injection: thay subclass bằng cộng tác viên có hợp đồng

Một factory function cũng là một **dependency có thể tiêm vào** (*dependency injection*). Đối tượng nhận factory không cần biết implementation cụ thể:

~~~java
import java.util.Objects;
import java.util.function.Function;

final class NoticeApplication {
    private final Function<String, ? extends Notice> createNotice;

    NoticeApplication(Function<String, ? extends Notice> createNotice) {
        this.createNotice = Objects.requireNonNull(createNotice);
    }

    String preview(String message) {
        return Objects.requireNonNull(
            createNotice.apply(message),
            "notice"
        ).render();
    }
}

NoticeApplication production = new NoticeApplication(
    EmailNotice::new
);

NoticeApplication test = new NoticeApplication(
    text -> new SmsNotice("TEST:" + text)
);
~~~

Mô hình:

~~~text
Tầng lắp ghép (composition root)
  ├── chọn factory thật / factory giả
  └── new NoticeApplication(factory)
                      │
                      ▼
              preview(message)
                      │
                      ▼
               factory.apply
                      │
                      ▼
                 Notice.render()
~~~

Đây là **constructor injection** không cần framework. Khi dùng framework DI, cơ chế lắp ghép có thể tự động hơn, nhưng giá trị thiết kế cốt lõi vẫn là **phụ thuộc được khai báo tường minh**.

### Khi nào một interface có tên tốt hơn Function?

Nếu đối tượng tạo có các quy tắc nghiệp vụ phức tạp:

~~~java
@FunctionalInterface
interface NoticeFactory {
    Notice create(String message);
}
~~~

`NoticeFactory` vẫn nhận được lambda và method reference. Nó có **tên miền rõ hơn** `Function<String,Notice>`, đồng thời có thể được mở rộng với tài liệu về xử lý lỗi, vòng đời, chính sách null hoặc thread safety.

Nhiều khi đây là điểm cân bằng: **dùng cơ chế hàm bậc cao nhưng giữ một interface có ý nghĩa trong thiết kế hướng đối tượng**.

## 10. Template Method: cố định thuật toán, mở một số bước bằng override

**Template Method pattern** định nghĩa **khung của một thuật toán** trong lớp cơ sở và cho phép lớp con tùy biến những bước được chọn.

Ví dụ xử lý một dòng mua hàng:

~~~java
record RawLine(String sku, int quantity, long unitPriceCents) {}
record AcceptedLine(String sku, int quantity, long unitPriceCents) {}
record PricedLine(String sku, int quantity, long lineTotalCents) {}
record Receipt(String sku, long totalCents, String status) {}

abstract class CheckoutTemplate {
    public final Receipt execute(RawLine raw) {
        AcceptedLine accepted = validate(raw);
        PricedLine priced = price(accepted);
        persist(priced);
        return finish(priced);
    }

    protected AcceptedLine validate(RawLine raw) {
        if (raw == null ||
            raw.sku() == null ||
            raw.sku().isBlank() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0L) {
            throw new IllegalArgumentException("invalid line");
        }
        return new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        );
    }

    // Điểm biến thiên bắt buộc.
    protected abstract PricedLine price(AcceptedLine accepted);

    // Điểm biến thiên bắt buộc, có tác dụng phụ có chủ đích.
    protected abstract void persist(PricedLine priced);

    protected Receipt finish(PricedLine priced) {
        return new Receipt(
            priced.sku(),
            priced.lineTotalCents(),
            "CREATED"
        );
    }
}
~~~

Một lớp con:

~~~java
import java.util.ArrayList;
import java.util.List;

final class LocalCheckout extends CheckoutTemplate {
    private final List<PricedLine> saved = new ArrayList<>();

    @Override
    protected PricedLine price(AcceptedLine line) {
        long total = Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        );
        return new PricedLine(
            line.sku(),
            line.quantity(),
            total
        );
    }

    @Override
    protected void persist(PricedLine line) {
        saved.add(line);
    }

    List<PricedLine> savedSnapshot() {
        return List.copyOf(saved);
    }
}
~~~

Lời gọi `execute` cố định thứ tự:

~~~text
validate → price → persist → finish
   │         │         │         │
 bước chung  override  override  bước chung
~~~

Ưu điểm:

- Lớp cơ sở **sở hữu thứ tự thuật toán**; `execute` là `final` để lớp con không thay trình tự đó.
- Các override thể hiện rõ điểm cần triển khai.
- Có thể bảo vệ một số bất biến trước khi cho phép xử lý tiếp.

Đánh đổi:

- Phải tạo subclass cho nhiều biến thể.
- Những hook được override có quyền truy cập trạng thái của lớp con, dễ sinh coupling và hiệu ứng ngầm.
- Những thay đổi tổ hợp chéo của nhiều bước có thể tạo nhiều subclass hoặc logic điều kiện.

Ở ví dụ, `saved` là trạng thái mutable để minh họa I/O giả. Class này **chưa thread-safe**; không được chia sẻ giữa các request song song mà không có thiết kế đồng bộ thích hợp.

## 11. Thay hook bằng callback: “khung thuật toán + hàm được tiêm vào”

Một biến thể dựa trên hàm bậc cao giữ **khung xử lý ổn định** nhưng nhận từng bước như dependency:

~~~java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

final class CheckoutPipeline {
    private final Function<RawLine, AcceptedLine> validate;
    private final Function<AcceptedLine, PricedLine> price;
    private final Consumer<PricedLine> persist;
    private final Function<PricedLine, Receipt> finish;

    CheckoutPipeline(
        Function<RawLine, AcceptedLine> validate,
        Function<AcceptedLine, PricedLine> price,
        Consumer<PricedLine> persist,
        Function<PricedLine, Receipt> finish
    ) {
        this.validate = Objects.requireNonNull(validate);
        this.price = Objects.requireNonNull(price);
        this.persist = Objects.requireNonNull(persist);
        this.finish = Objects.requireNonNull(finish);
    }

    Receipt execute(RawLine raw) {
        AcceptedLine accepted = validate.apply(raw);
        PricedLine priced = price.apply(accepted);
        persist.accept(priced);
        return finish.apply(priced);
    }
}
~~~

Từ góc nhìn kiểu:

\[
\begin{aligned}
\operatorname{validate}&: RawLine\rightarrow AcceptedLine\\
\operatorname{price}&: AcceptedLine\rightarrow PricedLine\\
\operatorname{persist}&: PricedLine\rightarrow void\\
\operatorname{finish}&: PricedLine\rightarrow Receipt
\end{aligned}
\]

Nhìn vào `execute`, người đọc thấy ngay **luồng dữ liệu** và **ranh giới hiệu ứng**:

~~~text
RawLine --validate--> AcceptedLine --price--> PricedLine
                                            │
                                            ├──persist (I/O)
                                            │
                                            └──finish--> Receipt
~~~

Thay vì ghi đè phương thức trong lớp con, ta **lắp những callback** tại nơi tạo `CheckoutPipeline`:

~~~java
import java.util.ArrayList;
import java.util.List;

List<PricedLine> saved = new ArrayList<>();

CheckoutPipeline pipeline = new CheckoutPipeline(
    raw -> {
        if (raw == null ||
            raw.sku() == null ||
            raw.sku().isBlank() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0) {
            throw new IllegalArgumentException("invalid input");
        }
        return new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        );
    },
    line -> new PricedLine(
        line.sku(),
        line.quantity(),
        Math.multiplyExact(
            (long) line.quantity(),
            line.unitPriceCents()
        )
    ),
    saved::add,
    priced -> new Receipt(
        priced.sku(),
        priced.lineTotalCents(),
        "CREATED"
    )
);

Receipt result = pipeline.execute(
    new RawLine("SKU-1", 2, 15_000L)
);

System.out.println(result.totalCents()); // 30000
System.out.println(saved.size());        // 1
~~~

`saved::add` là method reference tương thích `Consumer<PricedLine>`: kết quả boolean của `List.add` được **bỏ qua** khi Java chuyển sang một hàm trả `void` theo quy tắc tương thích của statement expression. Để dễ đọc hơn, có thể viết `priced -> saved.add(priced)`.

**Điểm mạnh:** đổi bước tính giá hoặc cách lưu không cần thêm lớp con. **Điểm yếu:** nếu cho người gọi tiêm mọi bước mà không quy định ranh giới, có thể vô tình bỏ validation hoặc thay đổi các bất biến. Vì vậy, khả năng cấu hình bằng hàm nên đi cùng **kiểm soát hợp đồng**.

## 12. Cố định điều bất biến, chỉ tiêm phần thực sự cần thay đổi

Không nên máy móc biến **mọi phương thức protected** thành callback. Nếu validation là bất biến mà tất cả biến thể phải tuân thủ, có thể giữ nó bên trong pipeline:

~~~java
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Function;

final class SafeCheckout {
    private final Function<AcceptedLine, PricedLine> pricing;
    private final Consumer<PricedLine> persistence;

    SafeCheckout(
        Function<AcceptedLine, PricedLine> pricing,
        Consumer<PricedLine> persistence
    ) {
        this.pricing = Objects.requireNonNull(pricing);
        this.persistence = Objects.requireNonNull(persistence);
    }

    Receipt execute(RawLine raw) {
        AcceptedLine accepted = checked(raw);
        PricedLine priced = Objects.requireNonNull(
            pricing.apply(accepted),
            "priced line"
        );

        if (!priced.sku().equals(accepted.sku()) ||
            priced.quantity() != accepted.quantity() ||
            priced.lineTotalCents() < 0L) {
            throw new IllegalStateException(
                "pricing violated checkout contract"
            );
        }

        persistence.accept(priced);
        return new Receipt(
            priced.sku(),
            priced.lineTotalCents(),
            "CREATED"
        );
    }

    private static AcceptedLine checked(RawLine raw) {
        Objects.requireNonNull(raw, "raw");
        String sku = Objects.requireNonNull(raw.sku(), "sku").trim();

        if (sku.isEmpty() ||
            raw.quantity() <= 0 ||
            raw.unitPriceCents() < 0L) {
            throw new IllegalArgumentException("invalid raw line");
        }

        return new AcceptedLine(
            sku, raw.quantity(), raw.unitPriceCents()
        );
    }
}
~~~

Ở đây callback chỉ thay **quy tắc tính giá** và **đích lưu trữ**; pipeline giữ:

1. Kiểm tra dữ liệu đầu vào.
2. Kiểm tra kết quả bước tính giá không mâu thuẫn dữ liệu đầu vào.
3. Thứ tự lưu trước khi trả receipt.

Những quy tắc ấy thuộc **khung thuật toán**, bất kể triển khai bằng Template Method hay hàm bậc cao.

Tuy nhiên, `SafeCheckout` vẫn còn quyết định thiết kế: nếu persistence thành công nhưng tạo receipt thất bại, hành vi rollback là gì? Ví dụ không triển khai transaction; một hệ thống thật phải xác định điều đó ở ranh giới I/O.

## 13. Vì sao Template Method và pipeline callback không tương đương hoàn toàn?

Xét cùng các mục tiêu:

| Tiêu chí | Template Method (kế thừa) | Pipeline với hàm bậc cao |
| --- | --- | --- |
| Điểm mở rộng | `protected abstract`/hook trong subclass | `Function`, `Consumer`, interface có tên được truyền vào |
| Chủ thể giữ thuật toán | Lớp cơ sở (thường qua phương thức `final`) | Object pipeline hoặc hàm bậc cao |
| Thay đổi một bước | Tạo/chọn subclass hoặc override | Truyền callback khác |
| Tổ hợp nhiều chính sách | Có thể cần nhiều lớp con hoặc Strategy bổ sung | Tổ hợp hàm/đối tượng strategy tại composition root |
| Trạng thái triển khai | Dễ nằm trong instance của subclass | Có thể nằm trong closure hoặc object được tiêm |
| Kiểm thử bước độc lập | Có thể cần subclass giả | Dùng lambda/test double trực tiếp |
| Cơ chế đa hình | Dynamic dispatch trên object | Gọi hàm thông qua functional interface |
| Bảo vệ thứ tự | Phương thức template `final` và hook hạn chế | Hàm xử lý cố định; callback chỉ thay những bước được phép |
| Khả năng mang nhiều phương thức/vòng đời | Class/interface nhiều hành vi có lợi thế | Một lambda phù hợp một SAM; tổ hợp lớn nên dùng object có tên |
| Đặc điểm khó thay thế | `super`, protected state, override hierarchy | Quy tắc capture, ownership và effect boundary của closure |

**Chọn cách nào không chỉ dựa trên việc có thể viết ngắn hơn.** Hãy xem số điểm biến thiên, quan hệ giữa chúng, vòng đời, nguy cơ phá bất biến và cách triển khai sẽ tiến hóa khi nhiều người cùng bảo trì.

## 14. Template Method khác Strategy ở điểm nào?

**Template Method** và **Strategy** đều hướng tới khả năng thay đổi hành vi, nhưng đặt điểm mở rộng khác nhau:

- **Template Method:** một lớp sở hữu **khung xử lý gồm nhiều bước**; lớp con thay một hoặc vài bước.
- **Strategy:** một **thuật toán hoặc chính sách** được đóng gói sau một hợp đồng, rồi được đối tượng khác sử dụng như dependency.

Ví dụ một chiến lược tính giá:

~~~java
@FunctionalInterface
interface PricingPolicy {
    long priceCents(AcceptedLine line);
}

PricingPolicy regular = line -> Math.multiplyExact(
    (long) line.quantity(),
    line.unitPriceCents()
);

PricingPolicy halfPrice = line -> {
    long subtotal = Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    );
    return subtotal / 2L;
};
~~~

`PricingPolicy` là **một functional interface có tên**. Nó tương đương một loại `Function<AcceptedLine,Long>` ở mức hình dạng callback, nhưng tên `priceCents` và kiểu trả `long` truyền đạt hợp đồng miền rõ hơn.

Một object điều phối có thể nhận `PricingPolicy` mà không cần kế thừa:

~~~java
final class QuoteCalculator {
    private final PricingPolicy policy;

    QuoteCalculator(PricingPolicy policy) {
        this.policy = java.util.Objects.requireNonNull(policy);
    }

    long quote(AcceptedLine line) {
        return policy.priceCents(line);
    }
}
~~~

**Một chiến lược có thể được cài bằng lambda**, còn Template Method là **cấu trúc xương sống nhiều bước**. Chúng có thể cùng tồn tại: một lớp Template Method có thể giữ validation và persistence nhưng **tiêm một PricingPolicy** vào bước tính giá. Không nhất thiết thay toàn bộ mẫu này bằng mẫu kia.

### Khi Strategy cần trạng thái hoặc nhiều hành vi

Một chính sách có thể cần nhiều phương thức, ví dụ `supports(...)`, `estimate(...)` và `explain(...)`. Khi đó một interface có nhiều abstract method **không còn là functional interface** để biểu diễn bằng một lambda; dùng một class implementation có tên có thể là lựa chọn đúng.

Đừng cố gói toàn bộ hệ hành vi vào một `Function<Object,Object>` chỉ để “trông giống lập trình hàm”.

## 15. Hợp thành chính sách bằng Function.compose và andThen

Một lợi thế của hàm bậc cao là **ghép các phép biến đổi tương thích kiểu** mà không cần lớp con mới.

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

class PricingComposition {
    static void demo() {
        Function<AcceptedLine, Long> subtotal = line ->
            Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceCents()
            );

        UnaryOperator<Long> tenPercentOff = value ->
            value - value / 10L;

        Function<AcceptedLine, Long> discounted =
            subtotal.andThen(tenPercentOff);

        AcceptedLine line =
            new AcceptedLine("SKU-A", 2, 10_000L);

        System.out.println(discounted.apply(line)); // 18000
    }
}
~~~

`andThen` diễn đạt:

\[
(g \circ f)(x) = g(f(x))
\]

Ở ví dụ:

\[
\operatorname{discounted}(line)
= \operatorname{tenPercentOff}(
    \operatorname{subtotal}(line)
)
\]

Ngược lại, `f.compose(g)` gọi `g` **trước**, rồi gọi `f`. Chữ ký phải khớp: không thể gọi `subtotal.compose(tenPercentOff)` vì `tenPercentOff` trả `Long` trong khi `subtotal` cần `AcceptedLine`.

### Kết hợp nhiều bước thuần

~~~java
import java.util.function.Function;
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> uppercase =
    text -> text.toUpperCase(java.util.Locale.ROOT);
UnaryOperator<String> addPrefix = text -> "ID:" + text;

Function<String, String> normalize =
    trim.andThen(uppercase).andThen(addPrefix);

System.out.println(normalize.apply("  abc  ")); // ID:ABC
~~~

Ở đoạn này, `trim.andThen(uppercase).andThen(addPrefix)` có kiểu `Function<String,String>`, nên biến nhận kết quả được khai báo trực tiếp bằng `Function<String,String>`. Nếu API đích cần `UnaryOperator<String>`, có thể dùng một lambda thích ứng như `text -> normalize.apply(text)`.

**Không hoán đổi thứ tự tùy ý.** Nếu viết `addPrefix.andThen(trim)`, dấu cách có thể còn nằm giữa prefix và nội dung. Tính kết hợp của composition (khi các hàm thuần và được định nghĩa tốt) khác với **tính giao hoán**; thường `f.andThen(g)` **không** tương đương `g.andThen(f)`.

### Khi hiệu ứng chen vào pipeline

~~~java
import java.util.function.Function;

Function<String, String> logAndReturn = text -> {
    System.out.println(text);
    return text;
};
~~~

Hàm trên có cùng chữ ký `String → String` nhưng **không thuần**, vì ghi ra ngoài. Ghép hoặc thay đổi thứ tự với những hàm như vậy có thể đổi dấu vết quan sát. Không nên đưa các quy luật toán học của hàm thuần vào mọi callback mà không kiểm tra tác dụng phụ.

## 16. Decorator và hàm bậc cao: bọc hành vi thay vì tạo subclass

**Decorator pattern** bổ sung hành vi bao quanh một đối tượng hoặc lời gọi có cùng hợp đồng. Với một `Function<T,R>`, ta có thể viết hàm nhận một function và trả về function khác:

~~~java
import java.util.Objects;
import java.util.function.Function;
import java.util.function.Consumer;

final class FunctionDecorators {
    private FunctionDecorators() {}

    static <T, R> Function<T, R> afterSuccess(
        Function<T, R> original,
        Consumer<? super R> observer
    ) {
        Objects.requireNonNull(original);
        Objects.requireNonNull(observer);

        return input -> {
            R result = original.apply(input);
            observer.accept(result);
            return result;
        };
    }
}
~~~

Ví dụ dùng test double:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Function;

List<Integer> observed = new ArrayList<>();

Function<Integer, Integer> square = n -> n * n;

Function<Integer, Integer> observedSquare =
    FunctionDecorators.afterSuccess(
        square,
        observed::add
    );

System.out.println(observedSquare.apply(3)); // 9
System.out.println(observed);                 // [9]
~~~

Điểm hay:

- Không phải khai báo subclass `LoggingSquareStrategy`, `AuditingSquareStrategy` cho mỗi phép tính.
- Có thể lắp wrapper tại **composition root**.
- Giữ hợp đồng `T → R`, nên callback vẫn dùng được ở nơi nhận `Function<T,R>`.

Nhưng `afterSuccess` **có tác dụng phụ**. Nếu observer ném exception sau khi phép tính đã hoàn thành, caller có thể thấy lỗi dù `original` đã tạo kết quả. Nếu wrapper gửi sự kiện mạng hoặc ghi database, nó cần hợp đồng về **retry, idempotency và failure policy**.

### Khác biệt giữa wrapper có tên và lambda lồng sâu

~~~java
Function<String, String> messy = text ->
    "[" + text.trim().toUpperCase() + "]";
~~~

Một lambda ngắn như trên có thể hoàn toàn đủ. Không nên tạo ba decorator chỉ để bọc `trim`, `upperCase`, `addBrackets` nếu làm cách đọc chậm hơn. Hợp thành là công cụ, **không phải yêu cầu phải tách mỗi toán tử thành một cấu hình runtime**.

## 17. this, closure và trạng thái: lambda không phải object vô trạng thái

Khi thay subclass bằng callback, trạng thái không tự biến mất. Nó có thể chuyển từ **field của đối tượng** sang **đối tượng được capture** bởi lambda.

~~~java
import java.util.function.IntSupplier;

class MutableSequence {
    private int next = 0;

    IntSupplier supplierFromThis() {
        return () -> ++this.next;
    }
}
~~~

Lambda ở đây **đọc và sửa `this.next`** của `MutableSequence`. Nó không phải hàm thuần, dù dùng functional interface.

Một callback capture trạng thái bên ngoài:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.IntSupplier;

AtomicInteger next = new AtomicInteger();
IntSupplier sharedCounter = next::incrementAndGet;
~~~

`next` là tham chiếu effectively final tới một object mutable; `getAsInt()` thay đổi trạng thái của object đó. Mỗi lần tạo một `AtomicInteger` mới thì có một vùng trạng thái riêng; dùng chung cùng instance thì có trạng thái dùng chung.

### Lambda không tạo một this riêng như lớp ẩn danh

~~~java
class Owner {
    private final String id = "owner";

    Runnable lambda() {
        return () -> System.out.println(this.id);
    }

    Runnable anonymous() {
        return new Runnable() {
            private final String id = "anonymous";

            @Override
            public void run() {
                System.out.println(this.id);
            }
        };
    }
}
~~~

Trong lambda, `this` là đối tượng `Owner` bao quanh. Trong phương thức của lớp ẩn danh, `this` là đối tượng lớp ẩn danh. Nếu một Template Method override dùng `this` làm khóa đồng bộ hoặc truy cập field đặc thù, thay bằng lambda có thể làm đổi **đối tượng nhận lệnh**.

Đổi cú pháp không bảo đảm tương đương về danh tính, khóa hay vòng đời. Khi refactor, hãy kiểm tra **điều gì được capture** và **đối tượng nào sở hữu trạng thái**.

## 18. Hoãn tạo dependency: Supplier là factory, không phải cache

Giả sử service chỉ cần một formatter khi tạo báo cáo:

~~~java
import java.util.Objects;
import java.util.function.Supplier;

interface Formatter {
    String format(String value);
}

final class ReportRenderer {
    private final Supplier<? extends Formatter> formatterFactory;

    ReportRenderer(Supplier<? extends Formatter> formatterFactory) {
        this.formatterFactory =
            Objects.requireNonNull(formatterFactory);
    }

    String render(String text) {
        Formatter formatter = Objects.requireNonNull(
            formatterFactory.get(),
            "formatter"
        );
        return formatter.format(text);
    }
}
~~~

Mỗi lời gọi `render` yêu cầu một formatter qua `get()`. Nếu factory mở một kết nối hoặc tạo object đắt tiền, đây là **quyết định vòng đời** phải được giải thích. Không tự động tốt hơn tạo formatter một lần trong constructor.

### Tránh factory có hiệu ứng không cần thiết

~~~java
Formatter shared = text -> text.strip();

ReportRenderer reused = new ReportRenderer(() -> shared);

ReportRenderer fresh = new ReportRenderer(
    () -> text -> text.strip()
);
~~~

Hai biến thể có cùng kết quả với formatter thuần. Nhưng `reused` dùng instance đã tồn tại, `fresh` tạo biểu thức callback lúc được yêu cầu (JVM có thể tối ưu/cached instance của lambda không capture; không dựa vào danh tính/cấp phát cụ thể).

Nếu factory tạo resource `AutoCloseable`, cần trả lời **ai đóng nó**. `Supplier<T>` không có `close()`, nên không đủ để biểu diễn mọi chính sách tạo và giải phóng. Một abstraction có tên như `ResourceFactory<T extends AutoCloseable>` kết hợp `try-with-resources` có thể phù hợp hơn.

## 19. Exception: Function không khai báo checked exception

`Function<T,R>.apply` không khai báo checked exception:

~~~java
import java.io.IOException;
import java.util.function.Function;

class Reading {
    static String loadFromFile(String path) throws IOException {
        return "content";
    }

    static void demo() {
        // Không biên dịch nếu không xử lý IOException:
        // Function<String, String> reader = Reading::loadFromFile;
    }
}
~~~

Thay một hook `protected abstract Parsed read(...) throws IOException` bằng `Function<Path,Parsed>` sẽ **thay đổi hợp đồng ngoại lệ**. Đây không phải refactor hoàn toàn cơ học.

Một cách xử lý là tạo functional interface miền có khai báo:

~~~java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface IoLoader<T> {
    T load(Path path) throws IOException;
}

final class IoExecutor {
    static <T> T loadOne(
        Path path,
        IoLoader<T> loader
    ) throws IOException {
        return loader.load(path);
    }
}
~~~

Lựa chọn khác là **đổi lỗi dự kiến thành dữ liệu**, ví dụ `Result<T, LoadError>`. Điều quan trọng là **không tùy tiện bắt mọi `Exception` rồi trả null** để làm cho callback tương thích `Function`.

### Không dùng RuntimeException để che mọi khác biệt

~~~java
Function<String, String> adapter = path -> {
    try {
        return Reading.loadFromFile(path);
    } catch (IOException ex) {
        throw new java.io.UncheckedIOException(ex);
    }
};
~~~

Adapter có thể phù hợp ở **một API được quy định dùng unchecked exception**, nhưng nó đã thay hợp đồng xử lý lỗi. Caller cần biết `UncheckedIOException` có thể xuất hiện. Tùy bài toán, một Result có thông tin lỗi có kiểu sẽ thích hợp hơn.

## 20. Mô hình hóa lỗi nghiệp vụ trước khi tạo và lưu đối tượng

Một pipeline có thể thất bại trong **validation** hoặc **pricing**, trước khi nên thực hiện persistence. Nếu coi mọi bước là `Function<A,B>` rồi ném exception cho mọi trường hợp, caller có thể khó phân biệt lỗi đầu vào hợp lệ với lỗi hạ tầng.

Trong Java 17, có thể dùng `sealed interface` và record:

~~~java
sealed interface ParseLine
    permits ParseLine.Valid, ParseLine.Invalid {

    record Valid(AcceptedLine value) implements ParseLine {}
    record Invalid(String code, String message)
        implements ParseLine {}
}
~~~

Hàm kiểm tra:

~~~java
import java.util.Objects;

static ParseLine validateLine(RawLine raw) {
    if (raw == null || raw.sku() == null ||
        raw.sku().isBlank()) {
        return new ParseLine.Invalid(
            "INVALID_SKU", "SKU must not be blank"
        );
    }

    if (raw.quantity() <= 0 || raw.unitPriceCents() < 0L) {
        return new ParseLine.Invalid(
            "INVALID_PRICE_OR_QUANTITY",
            "Quantity must be positive and price non-negative"
        );
    }

    return new ParseLine.Valid(
        new AcceptedLine(
            raw.sku().trim(),
            raw.quantity(),
            raw.unitPriceCents()
        )
    );
}
~~~

Sau đó, ở tầng điều phối:

~~~java
ParseLine parsed = validateLine(raw);

if (parsed instanceof ParseLine.Invalid error) {
    return "Rejected: " + error.code();
}

ParseLine.Valid valid = (ParseLine.Valid) parsed;
AcceptedLine line = valid.value();

// Chỉ sau khi hợp lệ mới tiếp tục pricing và persistence.
~~~

Các câu lệnh `return` ở đây minh họa một nhánh trong **phương thức trả String** của tầng điều phối, không phải các lệnh độc lập ở top level. Với code thực, đặt chúng trong phương thức có chữ ký rõ và tiếp tục nhánh thành công.

Điểm cốt lõi không phải “bắt buộc dùng Result cho mọi phép kiểm tra”. Điểm cốt lõi là **thứ tự tạo dữ liệu – xác thực – hiệu ứng** phải làm lộ đúng trạng thái nghiệp vụ, và một callback bị lỗi không được để hệ thống lặng lẽ chuyển sang bước lưu.

## 21. Functional core, imperative shell: lắp hai phong cách vào đúng chỗ

**Functional core / imperative shell** là một cách tổ chức hệ thống:

- **Lõi tính toán:** các hàm nhận dữ liệu và trả dữ liệu mới, ít hoặc không có tác dụng phụ.
- **Vỏ điều phối:** đọc/ghi database, gọi API, lấy thời gian, ghi log bắt buộc, quản lý transaction và retry.

Đối với ví dụ checkout:

~~~text
                       IMPERATIVE SHELL
                  ┌─────────────────────────┐
                  │ đọc request / dữ liệu    │
                  │ lấy snapshot cấu hình    │
                  └────────────┬────────────┘
                               │ RawLine
                               ▼
                       FUNCTIONAL CORE
                  ┌─────────────────────────┐
                  │ validate                │
                  │ calculate (pricing)     │
                  │ build command/result    │
                  └────────────┬────────────┘
                               │ CheckoutDecision
                               ▼
                       IMPERATIVE SHELL
                  ┌─────────────────────────┐
                  │ persist / transaction   │
                  │ publish / log / retry   │
                  └─────────────────────────┘
~~~

Một lõi thuần có thể trả một **mệnh lệnh dạng dữ liệu** thay vì tự ghi database:

~~~java
record SaveLineCommand(
    String sku,
    long totalCents
) {}

record CheckoutDecision(
    Receipt receipt,
    SaveLineCommand command
) {}

static CheckoutDecision decide(
    AcceptedLine line,
    PricingPolicy policy
) {
    long total = policy.priceCents(line);
    if (total < 0L) {
        throw new IllegalArgumentException("negative total");
    }

    return new CheckoutDecision(
        new Receipt(line.sku(), total, "PENDING"),
        new SaveLineCommand(line.sku(), total)
    );
}
~~~

`decide` không gọi repository, nên dễ kiểm thử từ input/`PricingPolicy`. Nhưng kết quả `"PENDING"` vẫn là **một quyết định/ý định**, không chứng minh đã lưu thành công. Vỏ bên ngoài thực thi `SaveLineCommand` rồi tạo/ghi nhận trạng thái đã lưu khi có bằng chứng.

Đây là cách kết hợp mạnh của OOP và FP: **class/interface giữ cấu trúc hệ thống và vòng đời dependency**, trong khi **hàm thuần giữ logic miền dễ suy luận**. Không cần xóa toàn bộ object để có lập trình hàm.

## 22. Không đánh đồng tính thuần với việc không dùng object

Một hàm dùng record vẫn có thể thuần:

~~~java
record Money(long cents) {}

static Money add(Money left, Money right) {
    return new Money(
        Math.addExact(left.cents(), right.cents())
    );
}
~~~

Nếu hai input không thay đổi và phép cộng nằm trong miền biểu diễn, `add` trả một giá trị mới xác định. Nó không sửa `Money` cũ và không đọc môi trường.

Ngược lại, một lambda vẫn có thể không thuần:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

AtomicInteger sequence = new AtomicInteger();
Supplier<Integer> nextId = sequence::incrementAndGet;
~~~

`nextId.get()` trả kết quả khác nhau giữa các lần gọi và sửa trạng thái dùng chung. **Lambda là cú pháp và cơ chế truyền hành vi**, không phải bằng chứng rằng hành vi không có hiệu ứng.

### Cách nhìn theo trách nhiệm

| Thành phần | Trách nhiệm nên ưu tiên |
| --- | --- |
| Record miền | Mô tả giá trị, tên thành phần và bất biến |
| Hàm thuần | Biến đổi dữ liệu, tính quy tắc, tạo quyết định |
| Interface/factory | Trừu tượng hóa việc cung cấp dependency/sản phẩm |
| Template/pipeline | Giữ thứ tự và ranh giới các bước |
| Repository/client/adapter | Thực thi I/O và quản lý lỗi kỹ thuật |
| Composition root | Chọn implementation, cấu hình vòng đời |

Đây không phải sơ đồ lớp bắt buộc cho mọi ứng dụng nhỏ, mà là công cụ giúp **phân biệt nơi quản lý hành vi với nơi tính toán dữ liệu**.

## 23. Từ Template Method sang callback: trình tự refactor an toàn

Một lần thay thế nên diễn ra theo các bước nhỏ để giữ hành vi:

1. **Liệt kê thuật toán bất biến:** ví dụ `validate → price → persist → finish`.
2. **Tìm tất cả hook đã override:** hook nào chỉ tính toán, hook nào thay đổi state, hook nào có I/O?
3. **Ghi nhận hợp đồng kiểu và lỗi:** input, output, exception, null, visibility, điều kiện trước/sau.
4. **Chọn điểm biến thiên tối thiểu:** có thể chỉ cần tiêm `PricingPolicy` chứ không cần tiêm cả `validate`.
5. **Đưa mỗi hook thuần thành một hàm hoặc interface có tên:** giữ đầu vào/ra tường minh.
6. **Giữ điều phối ổn định:** nếu `persist` phải chạy trước `finish`, không cho callback tự quyết thứ tự đó.
7. **Đặt ranh giới trạng thái và tài nguyên:** field trong subclass cũ thuộc về object nào; closure mới capture ai?
8. **So sánh hành vi quan sát:** kết quả, ngoại lệ, log, số lần I/O, thứ tự callback, lock, vòng đời.
9. **Thay dần nơi lắp ghép dependency:** cấu hình từ subclass sang function/strategy tại composition root.
10. **Chỉ xóa hierarchy cũ khi người dùng API không còn phụ thuộc vào hợp đồng cũ.**

Sơ đồ chuyển đổi:

~~~text
Trước
  AbstractTemplate.execute()
     ├── protected validate()
     ├── subclass.price()
     ├── subclass.persist()
     └── protected finish()

Sau
  CheckoutService.execute()
     ├── validate cố định
     ├── PricingPolicy.priceCents(line)
     ├── Repository.save(result)
     └── tạo Receipt
~~~

Mục tiêu không phải tạo một danh sách lambda dài bằng số lượng phương thức override. Mục tiêu là **giữ những bất biến quan trọng và làm cho các dependency thay đổi được nhìn thấy bằng kiểu**.

## 24. Đồng thời, đồng bộ hóa và tuổi thọ callback

Khi factory hoặc pipeline được dùng từ nhiều luồng, cần xem **state thuộc về ai**, không chỉ xem một interface có thể dùng lambda hay không.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> events = new ArrayList<>();
Consumer<String> collectEvent = events::add;
~~~

Callback này **không thread-safe** nếu nhiều luồng cùng gọi `accept` và cùng sửa `ArrayList`. Đổi từ subclass sang lambda không tự tạo đồng bộ. Nếu chỉ dùng trong một lời gọi tuần tự, nó có thể phù hợp; nếu dùng chung xuyên request, cần giải pháp khác.

### Có ba kiểu phạm vi thường gặp

| Phạm vi | Ví dụ | Rủi ro/chú ý |
| --- | --- | --- |
| Mỗi lời gọi | `new ArrayList<>()` trong một request | Tách trạng thái dễ hơn; tránh để reference thoát khỏi phạm vi |
| Mỗi instance service | Field `private final Repository repo` | Chia sẻ khi nhiều thread gọi cùng service; repository phải có hợp đồng phù hợp |
| Toàn hệ thống | Static cache, singleton mutable policy | Cần thiết kế contention, cache invalidation, shutdown |

Sự lựa chọn giữa **singleton service** và **per-request service** thuộc **vòng đời dependency**, không thuộc ngôn ngữ lambda hay kiểu `Supplier` tự thân.

### Thay this trong lock có thể làm sai hành vi

~~~java
class CounterOwner {
    private int count = 0;

    Runnable asLambda() {
        return () -> {
            synchronized (this) {
                count++;
            }
        };
    }

    Runnable asAnonymous() {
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

Trong lambda, `this` là **`CounterOwner`**. Trong lớp ẩn danh, `this` là **đối tượng Runnable ẩn danh**. Hai monitor khác nhau, nên việc thay thế có thể làm hỏng giả định “mọi cập nhật `count` dùng chung khóa”.

Một phương án rõ hơn là định nghĩa `private final Object lock = new Object()` trong owner, và mọi đường truy cập tới `count` dùng cùng lock. Khi refactor từ Template Method/anonymous class sang callback, cần **kiểm tra lại receiver của `this` và `super`**, không chỉ chữ ký phương thức.

### Ranh giới parallel stream

~~~java
import java.util.List;

List<AcceptedLine> lines = List.of(
    new AcceptedLine("A", 2, 100L),
    new AcceptedLine("B", 3, 200L)
);

List<Long> amounts = lines.parallelStream()
    .map(line -> Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceCents()
    ))
    .toList();
~~~

`map` ở đây chỉ tính giá trị, không sửa object dùng chung; phù hợp hơn một callback ghi thêm vào danh sách mutable bên ngoài. Nhưng không phải mọi factory đều nên được gọi trong `parallelStream()`: nếu nó cấp phát tài nguyên không thread-safe, đọc state không đồng bộ hoặc gọi API có giới hạn tốc độ, **parallelization là một quyết định thiết kế độc lập**.

## 25. Kiểm thử factory và pipeline không cần subclass giả

Một ưu thế thực tiễn của hàm bậc cao là **test double ngắn gọn**. Ta có thể thay factory bằng callback cố định và đo số lần gọi:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

class NoticeApplicationTest {
    static void run() {
        AtomicInteger calls = new AtomicInteger();

        NoticeApplication app = new NoticeApplication(message -> {
            calls.incrementAndGet();
            return new SmsNotice("FAKE:" + message);
        });

        String result = app.preview("hello");

        if (!"SMS: FAKE:hello".equals(result)) {
            throw new AssertionError("unexpected preview");
        }
        if (calls.get() != 1) {
            throw new AssertionError("factory must run once");
        }
    }
}
~~~

Kiểm thử này xác nhận **đầu ra và số lần factory được sử dụng**. Không cần một lớp `FakeNoticeCreator` chỉ cho ca kiểm thử.

### Test thứ tự Template Method bằng event trace

Với pipeline ở mục 11:

~~~java
import java.util.ArrayList;
import java.util.List;

class CheckoutPipelineTest {
    static void run() {
        List<String> trace = new ArrayList<>();

        CheckoutPipeline pipeline = new CheckoutPipeline(
            raw -> {
                trace.add("validate");
                return new AcceptedLine(
                    raw.sku(), raw.quantity(), raw.unitPriceCents()
                );
            },
            line -> {
                trace.add("price");
                return new PricedLine(
                    line.sku(), line.quantity(), 400L
                );
            },
            priced -> trace.add("persist"),
            priced -> {
                trace.add("finish");
                return new Receipt(
                    priced.sku(), priced.lineTotalCents(), "OK"
                );
            }
        );

        Receipt receipt = pipeline.execute(
            new RawLine("A", 2, 200L)
        );

        if (!trace.equals(List.of(
            "validate", "price", "persist", "finish"
        ))) {
            throw new AssertionError("wrong step order: " + trace);
        }

        if (receipt.totalCents() != 400L) {
            throw new AssertionError("wrong amount");
        }
    }
}
~~~

`trace` cố ý là trạng thái mutable **chỉ trong kiểm thử tuần tự** để quan sát thứ tự callback. Trong sản phẩm thực, không nên dựa vào danh sách mutable dùng chung để quyết định giá hoặc đồng bộ giao dịch.

### Kiểm thử lỗi không cho phép gọi bước lưu

~~~java
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean saved = new AtomicBoolean(false);

CheckoutPipeline pipeline = new CheckoutPipeline(
    raw -> {
        throw new IllegalArgumentException("bad input");
    },
    accepted -> {
        throw new AssertionError("price must not run");
    },
    priced -> saved.set(true),
    priced -> {
        throw new AssertionError("finish must not run");
    }
);

try {
    pipeline.execute(new RawLine("", 0, -1));
    throw new AssertionError("validation should fail");
} catch (IllegalArgumentException expected) {
    // Nhánh dự kiến.
}

if (saved.get()) {
    throw new AssertionError("persist must not run");
}
~~~

Đây là một **kiểm thử hành vi quan sát**: khi validation báo lỗi, bước lưu không được gọi. Với giao dịch thật, ta còn cần test xem khi repository thất bại thì phần nào đã được commit và liệu có cần rollback.

### Kiểm thử tính thuần của phép tính giá

Với cùng `AcceptedLine` và `PricingPolicy` thuần:

~~~java
AcceptedLine line = new AcceptedLine("A", 3, 700L);

long first = regular.priceCents(line);
long second = regular.priceCents(line);

if (first != second) {
    throw new AssertionError("pricing is not deterministic");
}
~~~

Test này là điều kiện cần đơn giản, chưa đủ để chứng minh tổng quát tính thuần: một hàm đọc đồng hồ vẫn có thể tình cờ trả cùng kết quả hai lần. Khi thiết kế, phải kiểm tra **nguồn phụ thuộc và tác dụng phụ**, không chỉ hai đầu ra mẫu.

## 26. Đánh đổi hiệu năng: class, lambda, allocation và dynamic dispatch

Một lambda có thể có vẻ ngắn hơn một subclass, nhưng **ít dòng mã không phải bằng chứng hiệu năng tốt hơn**.

Các yếu tố thực tế:

- **Dynamic dispatch:** gọi phương thức trên interface/class hay qua `Function.apply` có thể được JIT inline tùy ngữ cảnh.
- **Đối tượng lambda:** runtime có thể cache một số lambda không capture; không nên dựa vào identity hoặc số cấp phát cụ thể.
- **Closure:** lambda capture object giữ **tham chiếu** tới nó, có thể kéo dài vòng đời của object hoặc các tài nguyên liên quan.
- **Allocation của sản phẩm:** factory tạo nhiều object có thể tốn bộ nhớ, bất kể được gọi qua override hay Supplier.
- **Boxing:** `Function<Integer,Integer>` có ranh giới wrapper, trong khi `IntUnaryOperator` có chữ ký primitive.
- **I/O:** truy vấn DB hoặc gửi mạng thường áp đảo overhead của một lời gọi callback.
- **Tối ưu pipeline:** việc tạo nhiều object trung gian có thể khác dùng primitive stream hoặc một phép gấp trực tiếp.

Ví dụ:

~~~java
import java.util.function.IntUnaryOperator;
import java.util.function.Function;

IntUnaryOperator doublePrimitive = x -> x * 2;
Function<Integer, Integer> doubleBoxed = x -> x * 2;
~~~

Hai callback cùng ý nghĩa toán học, nhưng **chữ ký khác**: `applyAsInt(int)` không yêu cầu wrapper ở biên gọi, còn `apply(Integer)` nhận/trả kiểu tham chiếu. JVM có thể tối ưu nhiều trường hợp; muốn quyết định cho một vòng lặp nóng, nên dùng benchmark như JMH với **warmup, kết quả được tiêu thụ, dữ liệu đại diện và số liệu GC**.

### Không tạo factory mới ở mỗi phần tử khi không cần

~~~java
// Có thể tạo object điều phối mới cho mỗi phần tử:
var results = lines.stream()
    .map(line -> new QuoteCalculator(regular).quote(line))
    .toList();
~~~

Nếu `QuoteCalculator` không giữ state theo phần tử, có thể lắp một instance trước:

~~~java
QuoteCalculator calculator = new QuoteCalculator(regular);

var results = lines.stream()
    .map(calculator::quote)
    .toList();
~~~

Điều này làm **vòng đời dependency rõ hơn**. Nhưng không nên suy chính xác hiệu năng của hai bản nếu chưa đo: JIT có thể loại bỏ một số cấp phát. Quyết định tốt trước hết xuất phát từ **ngữ nghĩa: có cần tạo instance mới mỗi phần tử hay không?**

## 27. Chọn mẫu theo nhu cầu thay vì theo “trường phái”

| Tình huống | Gợi ý ban đầu | Lý do |
| --- | --- | --- |
| Muốn có tên rõ cho phép tạo/kiểm tra object | Static factory method | `of`, `from`, `create` bộc lộ chính sách |
| Framework/hierarchy đã dùng override và có lifecycle riêng | Giữ Template Method hoặc Factory Method | Tránh phá hợp đồng kế thừa đã ổn định |
| Một bước tính toán nhỏ, dễ thay đổi | `Function`/`UnaryOperator` hoặc interface SAM có tên | Giảm subclass không cần thiết |
| Cần cung cấp object theo từng lần yêu cầu | `Supplier<T>` với hợp đồng vòng đời | Caller chủ động khi gọi factory |
| Một chính sách dùng ở nhiều nơi và có tên miền rõ | Strategy interface, có thể nhận lambda | Tách quy tắc khỏi đối tượng điều phối |
| Nhiều sản phẩm phải tạo thành một họ tương thích | Abstract Factory có tên | Giữ invariant giữa sản phẩm |
| Nhiều bước ổn định, chỉ một vài hook thay đổi | Template Method hoặc pipeline cố định + callback | Bảo vệ thứ tự và điều kiện trước/sau |
| Muốn bọc hành vi đo đạc/log/thử lại | Decorator / higher-order wrapper | Tái sử dụng logic bao quanh; quản lý hiệu ứng |
| Có nhiều thao tác và state theo vòng đời object | Class có tên và interface phong phú | Lambda đơn lẻ không truyền đạt đủ hợp đồng |
| Tính toán thuần nhưng I/O phức tạp | Functional core / imperative shell | Tách phần dễ suy luận khỏi phần cần điều phối |

Không cần chọn **chỉ một** trong các giải pháp. Ví dụ, một service hướng đối tượng có thể nhận `PricingPolicy` dạng lambda, dùng record làm dữ liệu, kết hợp các hàm thuần để tính giá, rồi gọi repository interface trong một transaction được quản lý rõ.

## 28. Những sai lầm thường gặp

| Cách hiểu/cách làm | Vấn đề | Phương án đúng hơn |
| --- | --- | --- |
| “Factory Method chính là static method tên create.” | Đánh đồng tên phương thức với mẫu kế thừa | Phân biệt static factory và Factory Method pattern |
| Dùng `Supplier<T>` rồi tin nó luôn tạo object mới | Supplier có thể trả object shared | Ghi rõ vòng đời trong hợp đồng |
| Biến mọi factory thành `Function<Object,Object>` | Mất kiểu và ngữ nghĩa | Dùng generic cụ thể hoặc interface miền |
| Tách một Abstract Factory thành nhiều lambda rời | Có thể trộn sản phẩm không tương thích | Giữ một hợp đồng họ sản phẩm |
| Chuyển Template Method sang callback nhưng bỏ validation | Phá bất biến của thuật toán | Giữ các bước bắt buộc trong core điều phối |
| Cho caller đổi thứ tự persist/finish tùy ý | Có thể sai transaction và log | Cố định thứ tự, chỉ mở bước được phép |
| Tin lambda là thuần vì không có lớp con | Closure có thể sửa state hoặc I/O | Phân loại callback thuần và callback hiệu ứng |
| Thay anonymous class bằng lambda mà không xem `this` | Thay receiver/monitor | Kiểm tra phạm vi `this` và `super` |
| Supplier tạo resource mà không có close policy | Rò connection/file/socket | Định nghĩa ownership và try-with-resources |
| Ép checked exception vào `Function` bằng return null | Mất lỗi và hợp đồng | Dùng SAM có `throws` hoặc Result |
| Bọc mọi hàm bằng logger trong pipeline tính toán | Thứ tự và số lần hiệu ứng trở nên khó hiểu | Điều phối ghi log ở ranh giới rõ |
| Dùng mutable `ArrayList` capture trong parallel stream | Race condition | Tính thuần hoặc collector đúng hợp đồng |
| Lắp một factory mới mỗi lời gọi mà không cần | Vòng đời khó hiểu, có thể thừa công việc | Chọn scope dựa trên yêu cầu |
| Tin interface DI tự bảo đảm thread safety | Shared dependency có thể mutable | Xác định hợp đồng đồng thời |
| Tạo quá nhiều callback cấu hình cho luồng ngắn | Code khó tìm điểm quyết định | Tên phương thức và cấu trúc đơn giản hơn |
| Lạm dụng inheritance cho mọi biến thể nhỏ | Bùng nổ subclass | Dùng composition nơi phù hợp |
| Bỏ mọi inheritance chỉ vì chọn FP | Mất hợp đồng extension/lifecycle đang hữu ích | Đánh giá trade-off, di trú từng bước |
| Chỉ test giá trị trả mà không test I/O | Refactor đổi thứ tự/số lần hiệu ứng | Thêm test double và event trace |

**Điểm chung của những lỗi trên:** chọn công cụ trước khi xác định **hợp đồng cần bảo toàn**. Chữ ký kiểu giúp ngăn nhiều lỗi, nhưng không tự đảm bảo chính sách đồng thời, transaction, idempotency hoặc tính đúng đắn số học.

## 29. Bài tập thực hành

Hãy viết **Java 17**, mô tả kiểu vào/ra, dự đoán hành vi trước khi chạy và phân biệt **kết quả giá trị** với **tác dụng phụ quan sát được**. Không cần thêm framework cho các bài cơ bản.

### Bài 1 — Phân biệt ba loại factory

Cho ba thiết kế:

1. `UserId.of(String)` chuẩn hóa đầu vào.
2. `abstract Creator.create()` được override ở mỗi subclass.
3. `UiFamily` tạo cả button lẫn dialog.

Hãy phân loại **static factory method**, **Factory Method pattern** và **Abstract Factory**. Giải thích vì sao cùng từ “factory” không có nghĩa cùng cơ chế thay thế hành vi.

### Bài 2 — Từ Factory Method sang Function

Viết phiên bản `NoticeCreator` dùng kế thừa để tạo `EmailNotice` và `SmsNotice`. Sau đó thay bằng `Function<String, ? extends Notice>` được tiêm vào constructor. Đối chiếu **giá trị render**, số lớp cần tạo và điểm chọn implementation.

### Bài 3 — Supplier và vòng đời

Viết hai `Supplier<Formatter>`: một cái trả instance đã tạo sẵn, một cái tạo instance mới mỗi lần. Gọi `get()` hai lần, phân biệt **bằng giá trị kết quả** với **cùng danh tính đối tượng**. Nêu tình huống formatter có trạng thái mà hai chính sách không tương đương.

### Bài 4 — Constructor reference

Cho record `Receipt(String id, long cents)`. Viết `BiFunction<String,Long,Receipt>` bằng constructor reference. Sau đó tạo `Function<ReceiptConfig,Receipt>` với record cấu hình có tên. Giải thích ưu điểm của việc tránh nhiều tham số cùng kiểu.

### Bài 5 — Template Method và hook

Viết class cơ sở `DocumentTemplate` có phương thức `final process(RawDocument)` gọi lần lượt `validate`, `render` và `save`. Tạo hai lớp con chỉ đổi cách `render`. Chỉ ra bước nào nên giữ cố định vì bảo vệ bất biến.

### Bài 6 — Thay hook bằng hàm bậc cao

Chuyển `DocumentTemplate` ở Bài 5 thành một object nhận `Function<ValidatedDocument,RenderedDocument>` và `Consumer<RenderedDocument>`. Giữ `validate` bên trong object thay vì cho caller tùy ý bỏ qua. Viết test xác nhận thứ tự ba bước.

### Bài 7 — Hợp thành và thứ tự

Viết hai `UnaryOperator<String>`: `trim` và `addPrefix`. So sánh `trim.andThen(addPrefix)` với `addPrefix.andThen(trim)` trên chuỗi có khoảng trắng. Giải thích **composition associative nhưng không commutative** trong mô hình hàm thuần.

### Bài 8 — Decorator có kiểm soát hiệu ứng

Tạo `Function<T,R>` decorator ghi nhận kết quả thành công vào một danh sách test. Thử khi hàm gốc ném exception: observer có chạy không? Sau đó thử observer ném exception: caller có nhận được kết quả đã tính không? Đề xuất chính sách lỗi cho logging bắt buộc.

### Bài 9 — Checked exception

Viết một factory hoặc loader đọc dữ liệu từ file, có thể ném `IOException`. Giải thích vì sao không thể gán trực tiếp cho `Function<Path,String>` khi không xử lý checked exception. Viết `@FunctionalInterface IoLoader<T>` có `throws IOException` và một bộ điều phối kiểm soát lỗi.

### Bài 10 — State và this

So sánh `Runnable` là anonymous class với lambda, trong đó cả hai dùng `synchronized(this)` để cập nhật trường của object bao ngoài. Xác định monitor nào bị khóa và vì sao refactor cơ học có thể sai. Viết bản sửa dùng một trường `private final Object lock`.

### Bài 11 — Pure core và imperative shell

Từ `RawLine`, `AcceptedLine`, `PricedLine` và `Receipt`, thiết kế:

- Hàm xác thực trả dữ liệu hợp lệ hoặc lỗi có kiểu.
- Hàm tính giá thuần nhận `PricingPolicy`.
- Record `SaveLineCommand` mô tả ý định lưu.
- Service thực hiện command qua repository, xử lý lỗi transaction.

Chỉ ra bước nào có tác dụng phụ và vì sao record biểu diễn “ý định lưu” **không tự khẳng định đã commit**.

### Bài 12 — Test không cần subclass giả

Viết `NoticeApplication` nhận factory callback. Tạo lambda giả tăng bộ đếm và trả `Notice` với tiền tố test. Kiểm tra đầu ra và việc factory được gọi đúng một lần trong một lời gọi `preview`. So sánh với cách phải tạo subclass giả của `NoticeCreator`.

### Bài 13 — Tổ hợp nhiều chính sách

Giả sử hệ thống có ba cách tính giá, hai cách lưu và hai định dạng báo cáo. Hãy so sánh:

- Tạo subclass cho mọi tổ hợp.
- Dùng Template Method với một Strategy nội bộ.
- Dùng object điều phối với `PricingPolicy`, `Repository` và `Formatter` được tiêm vào.

Đánh giá số lượng tổ hợp, trách nhiệm vòng đời và bảo vệ bất biến; **không chọn theo số dòng Java nhỏ nhất**.

### Bài 14 — Nâng cấp sang chạy song song

Cho một pipeline tính giá thuần trên `List<AcceptedLine>`. Dùng `parallelStream().map(...).toList()` và giải thích khi nào kết quả an toàn. Sau đó thay callback tính giá bằng callback ghi vào `ArrayList` dùng chung. Chỉ ra race condition, và đề xuất tách bước lưu dữ liệu khỏi phần map song song.

## 30. Checklist khi thay mẫu OOP bằng hàm bậc cao

Trước khi refactor:

1. **Mẫu gốc chính xác là gì?** Static factory, Factory Method, Abstract Factory, Template Method hay Strategy?
2. **Điểm biến thiên ở đâu?** Tạo object, tính quy tắc, định dạng, lưu dữ liệu hay xử lý lỗi?
3. **Khung thuật toán có bất biến nào?** Những bước nào phải chạy đúng thứ tự, những bước nào không được bỏ?
4. **Có thể diễn đạt điểm biến thiên bằng một SAM không?** Nếu cần nhiều hành vi/state, class hoặc interface có tên có thể rõ hơn.
5. **Input/output có tên và kiểu rõ không?** Tránh `Object`, tuple mơ hồ hoặc cast không cần thiết.
6. **Ai sở hữu vòng đời đối tượng?** Supplier tạo mới, trả shared, quản lý cache hay mở tài nguyên?
7. **Callback có thuần không?** Đọc đồng hồ, state mutable, I/O hoặc exception có thể thay hành vi.
8. **Hợp đồng this/super có đổi không?** Đặc biệt khóa đồng bộ và trạng thái của lớp bao ngoài.
9. **Có checked exception cần giữ không?** Chọn interface/lỗi phù hợp thay vì giấu lỗi.
10. **Có thể chạy song song không?** Tránh chia sẻ accumulator hoặc dependency không thread-safe.
11. **Có thể phân biệt thành công và lỗi dự kiến không?** Cân nhắc Result/Optional/exception đúng trách nhiệm.
12. **Tầng nào thực hiện I/O?** Nên tách quyết định thuần và commit transaction rõ ràng.
13. **Đã có test kiểm tra hành vi không?** Bao gồm kết quả, thứ tự hook, số lần factory, ngoại lệ, log và lưu dữ liệu.
14. **Có cần giữ compatibility API không?** Thay đổi lớp cơ sở hoặc phương thức protected có thể ảnh hưởng người mở rộng thư viện.
15. **Đã đo hiệu năng thực tế chưa?** Không khẳng định lambda/subclass luôn nhanh hơn nhau.

## 31. Ghi nhớ

**Factory Method và Template Method dùng kế thừa để tạo điểm mở rộng; các hàm bậc cao cho phép truyền hành vi như một giá trị và tổ hợp tại nơi lắp ghép dependency.** `Supplier<T>` phù hợp với factory không đối số, `Function<A,R>` và `BiFunction<A,B,R>` phù hợp khi sản phẩm phụ thuộc dữ liệu đầu vào. Một interface SAM có tên giúp truyền hành vi bằng lambda mà vẫn giữ ngữ nghĩa miền.

**Template Method** kiểm soát một thuật toán nhiều bước và giao một số hook cho subclass. **Pipeline nhận callback** có thể giữ cùng thứ tự bằng một object/hàm điều phối, nhưng chỉ an toàn khi những **bất biến, ranh giới lỗi và hiệu ứng** vẫn được bảo vệ. Khi có nhiều sản phẩm cùng một họ, **Abstract Factory có hợp đồng nhất quán** vẫn có lợi thế; khi có object có trạng thái, lifecycle và nhiều hành vi, **class có tên** cũng có lý do tồn tại.

Trong **Functional Programming**, mục tiêu không phải biến mọi class thành lambda. Mục tiêu là **đưa phụ thuộc và chính sách ra ánh sáng**, giữ phép tính thuần ở phần có thể suy luận bằng giá trị, cô lập mutable state và I/O ở những ranh giới rõ, rồi dùng OOP để quản lý abstraction/vòng đời nơi nó thực sự hữu ích. Thiết kế tốt có thể kết hợp cả hai phong cách: **record cho dữ liệu, hàm thuần cho quy tắc, interface cho dependency và service điều phối cho tác dụng phụ** — nhờ đó mã Java dễ kiểm thử, mở rộng và bảo trì.
