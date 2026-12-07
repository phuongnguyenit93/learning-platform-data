# ifPresent, ifPresentOrElse và ranh giới tác dụng phụ

`Optional<T>` giúp Java biểu diễn một giá trị **có thể hiện diện hoặc vắng mặt**. Nhiều phép xử lý có thể tiếp tục theo phong cách hàm: `map` biến đổi một giá trị, `flatMap` nối phép tính có thể không có kết quả và `orElseGet` tạo giá trị dự phòng khi cần. Nhưng không phải tác vụ nào cũng chỉ là tính toán: đôi khi hệ thống phải **hiển thị thông báo, ghi audit, gửi email hoặc cập nhật một nguồn dữ liệu bên ngoài**.

Hai phương thức `ifPresent` và `ifPresentOrElse` dùng để **thực hiện hành động dựa trên việc Optional có hay không có giá trị**. Chính tại đây cần xác định ranh giới giữa phép biến đổi thuần và tác dụng phụ. Viết một lambda vào `ifPresent` không tự khiến tác dụng phụ an toàn, có giao dịch hoặc có khả năng chạy đúng một lần trên toàn hệ thống.

Bài thuộc chương **Optional** của module **FUNCTIONAL_PROGRAMMING**. Nội dung gắn với tư duy hàm thuần, dữ liệu bất biến, hàm bậc cao, hợp thành và kiểm soát hiệu ứng trong Java. Bài sử dụng ví dụ Java 17+, đồng thời chỉ ra tính năng nào đã có từ Java 8 hoặc Java 9.

**Mục tiêu học tập:** giải thích chữ ký và thứ tự thực thi của hai phương thức; chọn đúng giữa `map`, `flatMap`, `orElseGet`, `orElseThrow`, `ifPresent` và `ifPresentOrElse`; giữ logic tính toán thuần ở phần lõi; xử lý rõ ràng lỗi, concurrency, retry và vòng đời I/O; kiểm thử các nhánh có/không và tránh callback chứa hiệu ứng ngoài ý muốn.

> **Luận điểm chính:** `ifPresent` và `ifPresentOrElse` là những điểm **kết thúc việc tiêu thụ Optional bằng hành động**. Chúng không tạo Optional mới và không thay cho cơ chế quản lý lỗi, giao dịch hay bất đồng bộ.

## 1. Optional diễn đạt sự vắng mặt, không phải mọi lỗi

Một giá trị `Optional<T>` có hai trạng thái ngữ nghĩa:

~~~text
Optional<T>
   |
   +---- Some(T)  : có giá trị T
   |
   '---- Empty    : không có giá trị
~~~

Ví dụ:

~~~java
import java.util.Optional;

Optional<String> found = Optional.of("Lan");
Optional<String> absent = Optional.empty();

System.out.println(found.isPresent());  // true
System.out.println(absent.isPresent()); // false
~~~

`Optional.of(value)` yêu cầu `value` khác `null`; `Optional.ofNullable(value)` tạo Optional rỗng khi giá trị là `null`. `Optional.empty()` không mang nguyên nhân vắng mặt. Nó phù hợp với “tra cứu thành công nhưng không có bản ghi”, chứ **không tự động có nghĩa** “database lỗi”, “không có quyền” hoặc “hết thời gian chờ”.

~~~java
String supplied = null;

Optional<String> a = Optional.ofNullable(supplied);
System.out.println(a.isEmpty()); // true, Java 11+

// Optional.of(supplied); // Ném NullPointerException.
~~~

Với lỗi cần phân biệt rõ nguyên nhân, hãy dùng cơ chế ngoại lệ có hợp đồng hoặc `Result<T,E>`/kiểu tổng thích hợp. Nếu gộp một sự cố mạng thành `Optional.empty()`, nhánh “không tìm thấy” có thể báo sai tình trạng hệ thống.

## 2. Hai chữ ký và quy tắc chọn nhánh

Những chữ ký cốt lõi:

~~~java
// Trên lớp java.util.Optional<T>:
public void ifPresent(
        java.util.function.Consumer<? super T> action
);

public void ifPresentOrElse(
        java.util.function.Consumer<? super T> action,
        java.lang.Runnable emptyAction
);
~~~

`ifPresent` có từ **Java 8**, `ifPresentOrElse` được thêm từ **Java 9**. Cả hai trả `void`.

| Trạng thái | `ifPresent(action)` | `ifPresentOrElse(action, emptyAction)` |
| --- | --- | --- |
| Có giá trị `x` | Gọi `action.accept(x)` | Gọi `action.accept(x)` |
| Rỗng | Không làm gì | Gọi `emptyAction.run()` |
| Giá trị trả về | `void` | `void` |

`Consumer<? super T>` nhận giá trị có mặt; `Runnable` không nhận tham số vì nhánh rỗng không có `T`. Cả hai là functional interface, nên dùng lambda và method reference.

~~~java
import java.util.Optional;

Optional<String> user = Optional.of("Lan");

user.ifPresent(name ->
        System.out.println("Tìm thấy: " + name)
);

user.ifPresentOrElse(
        name -> System.out.println("Xin chào " + name),
        () -> System.out.println("Không có người dùng")
);
~~~

Tại **một lời gọi** `ifPresentOrElse`, đúng nhánh tương ứng với trạng thái Optional được lựa chọn. Điều này **không chứng minh** hành động chỉ xảy ra một lần trên toàn ứng dụng: method có thể được gọi lại hoặc một request được retry.

## 3. ifPresent: hành động khi có giá trị

Giả sử ta chỉ muốn ghi tên khách hàng nếu tìm được:

~~~java
record Customer(String id, String name) {}

Optional<Customer> customer = Optional.of(
        new Customer("C-101", "Lan")
);

customer.ifPresent(c ->
        System.out.println(c.id() + ": " + c.name())
);
~~~

Nếu Optional rỗng, callback không chạy:

~~~java
Optional<Customer> missing = Optional.empty();

missing.ifPresent(c ->
        System.out.println("Không có dòng này")
);
~~~

Mô hình:

~~~text
ifPresent(action):
  nếu có x -> action.accept(x)
  nếu rỗng -> không hành động
~~~

Điều đó phù hợp với **hành động tùy chọn**: hiển thị ghi chú nếu có, xuất đường dẫn tải xuống nếu có, hoặc bổ sung thông tin phụ cho báo cáo.

Nhưng “không làm gì nếu thiếu” phải là **chính sách được chọn**. Nếu không có khách hàng có nghĩa phải trả HTTP 404, tạo một lỗi miền hoặc hiển thị thông báo, `ifPresent` đơn nhánh có thể che mất một nghĩa vụ quan trọng.

## 4. ifPresentOrElse: hai hành động theo sự hiện diện

Khi cả hai trường hợp đều cần phản ứng, dùng `ifPresentOrElse`:

~~~java
Optional<Customer> found = Optional.of(
        new Customer("C-101", "Lan")
);

found.ifPresentOrElse(
        c -> System.out.println("Có khách " + c.name()),
        () -> System.out.println("Không tìm thấy khách")
);

Optional<Customer> absent = Optional.empty();

absent.ifPresentOrElse(
        c -> System.out.println("Có khách " + c.name()),
        () -> System.out.println("Không tìm thấy khách")
);
~~~

Nhánh rỗng là `Runnable` nên không nhận `Customer`. Nhưng callback có thể đóng trên biến bên ngoài là `final` hoặc *effectively final*:

~~~java
String requestedId = "C-999";

absent.ifPresentOrElse(
        c -> System.out.println("Tìm thấy " + c.id()),
        () -> System.out.println("Không thấy ID " + requestedId)
);
~~~

Sơ đồ:

~~~text
           Optional<Customer>
                  |
          Có Customer không?
           /             \
         có              không
          |                 |
  Consumer.accept(c)   Runnable.run()
          |                 |
          +--------+--------+
                   |
                   v
                  void
~~~

`ifPresentOrElse` **không** có nghĩa “thử nhánh đầu, nếu thất bại thì gọi nhánh sau”. Nhánh thứ hai chỉ dành cho **Optional rỗng**, không phải lỗi từ nhánh đầu.

## 5. Java 8, Java 9 và cách xử lý khi chưa có ifPresentOrElse

Các API liên quan và phiên bản giới thiệu:

| API | Phiên bản | Vai trò |
| --- | --- | --- |
| `Optional.ifPresent` | Java 8 | Một nhánh hành động |
| `Optional.ifPresentOrElse` | Java 9 | Hai nhánh hành động |
| `Optional.or` | Java 9 | Tìm Optional thay thế khi rỗng |
| `Optional.stream` | Java 9 | Tạo Stream 0 hoặc 1 phần tử |
| `Optional.isEmpty` | Java 11 | Kiểm tra vắng mặt |
| `Stream.toList` | Java 16 | Thu dữ liệu thành List không sửa được |

Với Java 8, khi cần hai nhánh, dùng `if/else` tường minh:

~~~java
Optional<Customer> customer = lookupInMemory("C-101");

if (customer.isPresent()) {
    Customer value = customer.get();
    System.out.println("Có khách " + value.name());
} else {
    System.out.println("Không tìm thấy");
}
~~~

`lookupInMemory` trong đoạn này là tên hàm minh họa; phải có một implementation tương ứng trong ứng dụng. `get()` chỉ được dùng sau khi kiểm tra chính Optional đó. Nếu `get()` trên Optional rỗng, Java ném `NoSuchElementException`.

**Không cần cưỡng ép mọi nhánh thành lambda**. Một khối `if/else` có thể rõ ràng hơn khi có nhiều bước, checked exception hoặc yêu cầu trả kết quả.

## 6. Consumer và Runnable: chữ ký void nói được gì?

Cả `Consumer<T>` và `Runnable` đều mô tả cách **thực hiện hành động**, không trả kết quả về nơi gọi:

~~~java
@FunctionalInterface
interface ConsumerLike<T> {
    void accept(T value);
}

@FunctionalInterface
interface RunnableLike {
    void run();
}
~~~

Đây là các giao diện minh họa để đọc chữ ký, **không phải khai báo lại giao diện chuẩn** của Java.

Một callback `Consumer` thường chứa tác dụng phụ:

~~~java
Optional<String> text = Optional.of("Đơn đã được tạo");

text.ifPresent(System.out::println);
~~~

In ra đầu ra chuẩn là hành vi bên ngoài có thể quan sát. Gửi email, ghi database, sửa UI hoặc cập nhật trạng thái chia sẻ cũng là các tác dụng phụ.

Tuy nhiên:

- `void` **không tự chứng minh có tác dụng phụ**; một callback có thể đơn giản không làm gì.
- `Function<T,R>` của `map` cũng **không tự chứng minh thuần**; mã Java trong đó vẫn có thể làm I/O.
- Sự phân biệt “`map` dùng để tính, `ifPresent` dùng để hành động” là **quy ước kiến trúc có lợi**, không phải luật kiểm tra purity của trình biên dịch.

## 7. map, flatMap và ifPresent giải quyết các nhu cầu khác nhau

Giả sử có `Optional<Customer>`.

**Biến đổi giá trị:** dùng `map`, nhận một Optional mới.

~~~java
Optional<Customer> customer = Optional.of(
        new Customer("C-101", "Lan")
);

Optional<String> name = customer.map(Customer::name);

System.out.println(name); // Optional[Lan]
~~~

**Ghép một phép tra cứu cũng trả Optional:** dùng `flatMap`, không tạo Optional lồng nhau.

~~~java
import java.util.Map;

Map<String, String> addresses =
        Map.of("C-101", "Hà Nội");

Optional<String> city = customer.flatMap(c ->
        Optional.ofNullable(addresses.get(c.id()))
);
~~~

**Thực hiện hành động:** dùng `ifPresent`, không tạo giá trị mới.

~~~java
customer.ifPresent(c ->
        System.out.println("Đang xem khách " + c.id())
);
~~~

Bảng lựa chọn:

| Cần gì? | Chọn API | Kiểu kết quả |
| --- | --- | --- |
| `T -> R` khi có giá trị | `map` | `Optional<R>` |
| `T -> Optional<R>` khi có giá trị | `flatMap` | `Optional<R>` |
| Thực hiện hành động khi có `T` | `ifPresent` | `void` |
| Thực hiện một trong hai hành động | `ifPresentOrElse` | `void` |
| Lấy một giá trị `T` dự phòng | `orElse` / `orElseGet` | `T` |
| Bắt buộc phải có `T` | `orElseThrow` | `T` hoặc exception |

Không thể nối `map` sau `ifPresent`:

~~~java
// Không biên dịch vì ifPresent trả void:
// var result = customer
//         .ifPresent(c -> System.out.println(c.id()))
//         .map(Customer::name);
~~~

Nếu cần tiếp tục tính toán, hãy giữ `Optional` và sử dụng các phép biến đổi; chỉ kết thúc bằng hành động khi thật sự cần chạm I/O hoặc UI.

## 8. Lõi thuần và vỏ có hiệu ứng

Một cách thiết kế theo phong cách hàm là:

~~~text
Dữ liệu lấy từ nguồn ngoài
            |
            v
     Optional<Customer>
            |
            | map(welcomeText)
            v
      Optional<String>
            |
            | ifPresent(sendMessage)
            v
    email / UI / log / HTTP
~~~

Ta tách **hàm tính nội dung** khỏi **hàm gửi nội dung**:

~~~java
record CustomerInfo(String id, String name, String email) {}

static String welcomeText(CustomerInfo customer) {
    return "Xin chào " + customer.name() + "!";
}

Optional<CustomerInfo> found = Optional.of(
        new CustomerInfo("C-101", "Lan", "lan@example.com")
);

// Phần này chỉ biến đổi dữ liệu.
Optional<String> welcome = found.map(
        MyService::welcomeText
);

// Hành động được thực hiện sau cùng.
welcome.ifPresent(System.out::println);
~~~

Trong đoạn trên, `MyService` chỉ là tên lớp minh họa nơi đặt phương thức `welcomeText`. Có thể dùng lambda `c -> welcomeText(c)` khi các lệnh nằm trong cùng lớp.

Nếu đưa `sendEmail` vào `map`, mã vẫn có thể biên dịch nhưng che giấu tác dụng phụ:

~~~java
// Không khuyến khích:
// Optional<String> name = found.map(c -> {
//     sendEmail(c.email(), welcomeText(c)); // Có I/O.
//     return c.name();
// });
~~~

**Điểm cần phân biệt:** `Optional.map` không lười như `Stream.map`. Khi Optional có giá trị, mapper của `Optional.map` được gọi ngay trong lời gọi `map`. Vấn đề ở đây không phải tối ưu hóa bỏ callback, mà là **đặt đúng trách nhiệm tính toán và hiệu ứng**.

## 9. Ví dụ ứng dụng hoàn chỉnh: gửi lời chào hoặc ghi nhận thiếu

Ví dụ Java 17 sau đây tách một hàm thuần khỏi các port có thể thực hiện I/O. Có thể đặt đoạn mã thành tệp `OptionalBoundaryExample.java` nếu muốn tự chạy:

~~~java
import java.util.Objects;
import java.util.Optional;

public class OptionalBoundaryExample {

    record Customer(String id, String name, String email) {
        Customer {
            Objects.requireNonNull(id);
            Objects.requireNonNull(name);
            Objects.requireNonNull(email);
        }
    }

    interface CustomerRepository {
        Optional<Customer> findById(String id);
    }

    interface MailGateway {
        void send(String email, String content);
    }

    interface Audit {
        void write(String event);
    }

    // Lõi thuần: chỉ nhận dữ liệu và trả dữ liệu.
    static String welcomeText(Customer customer) {
        return "Xin chào " + customer.name() + "!";
    }

    // Vỏ có hiệu ứng: tra cứu, gửi và ghi log.
    static void sendWelcome(
            String requestedId,
            CustomerRepository repository,
            MailGateway mail,
            Audit audit
    ) {
        Optional<Customer> found = repository.findById(requestedId);

        found.ifPresentOrElse(
                customer -> {
                    String text = welcomeText(customer);
                    mail.send(customer.email(), text);
                    audit.write("WELCOME_SENT:" + customer.id());
                },
                () -> audit.write("NOT_FOUND:" + requestedId)
        );
    }

    public static void main(String[] args) {
        CustomerRepository repo = id ->
                "C-101".equals(id)
                        ? Optional.of(new Customer(
                                "C-101", "Lan", "lan@example.com"))
                        : Optional.empty();

        MailGateway mail = (email, text) ->
                System.out.println("EMAIL " + email + ": " + text);

        Audit audit = System.out::println;

        sendWelcome("C-101", repo, mail, audit);
        sendWelcome("C-404", repo, mail, audit);
    }
}
~~~

Điểm thiết kế:

1. `welcomeText` là phép biến đổi thuần trên dữ liệu `Customer` hợp lệ.
2. `CustomerRepository` là port để tra cứu; implementation thật có thể đọc database hoặc mạng.
3. `MailGateway` và `Audit` là port có tác dụng phụ.
4. `sendWelcome` là lớp điều phối (*imperative shell*), chọn hành động theo kết quả tra cứu.
5. Nhánh `NOT_FOUND` là kết quả tra cứu **thành công nhưng rỗng**, không phải handler cho lỗi database.

**Đây chưa phải hệ thống gửi thư tin cậy.** Nếu `mail.send` thành công rồi `audit.write` thất bại, email có thể đã gửi nhưng audit chưa ghi. Nếu gửi thư thất bại, nhánh thiếu không chạy thay. Cần chính sách lỗi, retry/idempotency hoặc outbox phù hợp nếu nghiệp vụ đòi hỏi nhất quán mạnh.

## 10. ifPresentOrElse không phải try/catch

Một lỗi tư duy là tưởng `emptyAction` sẽ chạy nếu `action` thất bại.

~~~java
Optional<String> name = Optional.of("Lan");

name.ifPresentOrElse(
        value -> {
            System.out.println("Xử lý " + value);
            throw new IllegalStateException("Tác vụ thất bại");
        },
        () -> System.out.println("Nhánh này không chạy")
);
~~~

Khi Optional có giá trị, nhánh có giá trị được gọi. Nếu nhánh này ném exception, exception **được lan truyền ra ngoài**; nhánh rỗng không phải fallback cho exception.

~~~text
Optional có giá trị?   -> chạy Consumer
Optional rỗng?         -> chạy Runnable

Không phải:
Consumer lỗi?          -> chạy Runnable
~~~

Nếu cần xử lý thất bại của tác vụ gửi, hãy dùng một cơ chế bắt/biểu diễn lỗi có hợp đồng rõ, ví dụ xử lý ngoại lệ ở tầng điều phối, trả `Result` hoặc phát một sự kiện lỗi. Không nên “nuốt” exception rồi tiếp tục như thể đã gửi thành công.

## 11. Checked exception và giới hạn của Consumer

`Consumer.accept` và `Runnable.run` không khai báo checked exception. Vì vậy lambda trực tiếp gọi API ném `IOException` không thể để nó thoát mà không xử lý:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

Optional<Path> file = Optional.of(Path.of("config.txt"));

// Không biên dịch:
// file.ifPresent(path ->
//         System.out.println(Files.readString(path)));
~~~

Một lựa chọn là bắt và bọc lỗi:

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;

file.ifPresent(path -> {
    try {
        System.out.println(Files.readString(path));
    } catch (IOException ex) {
        throw new UncheckedIOException(ex);
    }
});
~~~

`UncheckedIOException` giữ `IOException` làm nguyên nhân (*cause*), nhưng **chỉ thay đổi cách lan truyền lỗi**, không làm I/O trở nên thuần.

Nếu cần để checked exception thoát qua chữ ký của một phương thức điều phối, `if` thường đơn giản hơn:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

static void printFileIfPresent(Optional<Path> file)
        throws IOException {
    if (file.isPresent()) {
        System.out.println(Files.readString(file.get()));
    }
}
~~~

Không có lý do phải ép mọi xử lý ngoại lệ phức tạp vào callback. Một kiểu `Result` hoặc interface `ThrowingConsumer<T,E>` tùy biến có thể phù hợp khi cần tái sử dụng, nhưng API chuẩn `ifPresent` vẫn nhận `Consumer`, nên cần adapter nếu thay giao diện.

## 12. orElse, orElseGet, orElseThrow và ifPresentOrElse

Các phương thức có chữ “else” phục vụ những mục tiêu khác nhau:

~~~java
import java.util.Optional;

Optional<String> name = Optional.of("Lan");

String a = name.orElse("Khách");
String b = name.orElseGet(() -> "Khách");
String c = name.orElseThrow(
        () -> new IllegalArgumentException("Thiếu tên")
);

name.ifPresentOrElse(
        value -> System.out.println(value),
        () -> System.out.println("Không có tên")
);
~~~

- `orElse(T other)` nhận một giá trị đã được đánh giá như một đối số Java thông thường.
- `orElseGet(Supplier<? extends T>)` **chỉ gọi supplier khi rỗng**, trả `T`.
- `orElseThrow` ném lỗi khi rỗng; khi có giá trị thì trả `T`.
- `ifPresentOrElse` **chạy một trong hai hành động** và trả `void`.

Bẫy đánh giá sớm:

~~~java
static String expensiveFallback() {
    System.out.println("Đang tạo dự phòng...");
    return "Khách";
}

String first = name.orElse(expensiveFallback());
// In thông báo dù name đã có "Lan".

String second = name.orElseGet(() -> expensiveFallback());
// Không tạo fallback khi name có giá trị.
~~~

Với `ifPresentOrElse`, thân lambda của nhánh không được chọn **không chạy**. Nhưng Java vẫn đánh giá các biểu thức dùng để **tạo đối số callback** trước khi gọi phương thức:

~~~java
static Runnable createEmptyAction() {
    System.out.println("Tạo callback");
    return () -> System.out.println("Nhánh rỗng");
}

name.ifPresentOrElse(
        System.out::println,
        createEmptyAction()
);

// In "Tạo callback" trước, nhưng Runnable.run không chạy.
~~~

Nếu chỉ cần một **giá trị thay thế**, không dùng `ifPresentOrElse` rồi cố sửa biến bên ngoài; hãy dùng `orElseGet` hoặc `map(...).orElse(...)`.

## 13. Không dùng AtomicReference để “lấy dữ liệu” từ ifPresent

Một cách viết vòng vèo:

~~~java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

Optional<String> name = Optional.of("Lan");
AtomicReference<String> output =
        new AtomicReference<>("UNKNOWN");

name.ifPresent(n -> output.set(n.toUpperCase()));

String result = output.get();
~~~

Có thể viết rõ và thuần hơn:

~~~java
String result = name
        .map(String::toUpperCase)
        .orElse("UNKNOWN");
~~~

Cách sau không cần mutable state hay đồng bộ. `AtomicReference` không làm một phép tính trở nên “functional”; nó chỉ cung cấp cơ chế cập nhật nguyên tử khi thực sự cần chia sẻ dữ liệu giữa các luồng.

Tương tự, không nên dùng một mảng một phần tử hoặc `StringBuilder` ngoài callback chỉ để tránh quy tắc *effectively final* khi mục tiêu thực sự là tính ra `T`.

## 14. Optional.empty và lỗi hạ tầng là hai kết cục khác nhau

Một repository có thể có ba kết quả:

1. Tìm thấy khách hàng.
2. Tra cứu thành công nhưng không thấy khách hàng.
3. Tra cứu thất bại vì timeout hoặc database không khả dụng.

`Optional<Customer>` mô tả hai trường hợp đầu; nó không tự mang thông tin lỗi.

Với Java 17, có thể dùng kiểu tổng:

~~~java
sealed interface LookupOutcome
        permits Found, NotFound, Unavailable {}

record Found(Customer customer) implements LookupOutcome {}
record NotFound(String requestedId) implements LookupOutcome {}
record Unavailable(String reason) implements LookupOutcome {}
~~~

Hoặc dùng một kiểu kết quả có lỗi:

~~~text
Result<Optional<Customer>, StorageError>
    Ok(Optional.of(customer)) -> tìm thấy
    Ok(Optional.empty())      -> không tìm thấy
    Err(storageError)         -> lỗi hạ tầng
~~~

Nếu một repository bắt lỗi kết nối rồi trả `Optional.empty()`, `ifPresentOrElse` có thể hiển thị sai “không tìm thấy” khi thực tế nguồn dữ liệu bị gián đoạn. Đó là **lỗi hợp đồng dữ liệu**.

Cũng cần lưu ý: nếu `repository.findById(id)` ném exception **trước khi trả Optional**, phương thức `ifPresentOrElse` chưa được gọi, nên không có nhánh `emptyAction` nào xử lý lỗi truy vấn.

## 15. Tách điều kiện thuần khỏi hành động gửi thông báo

Một ví dụ: chỉ nhắc khách hàng nếu đơn chưa thanh toán và đã quá hạn. Có thể đưa đồng hồ và dữ liệu cần kiểm tra thành **đầu vào tường minh**:

~~~java
import java.time.Instant;

record ReminderContext(
        boolean paid,
        Instant deadline,
        Instant now
) {}

static boolean shouldRemind(ReminderContext context) {
    return !context.paid()
            && context.deadline().isBefore(context.now());
}
~~~

Hàm `shouldRemind` không tự gọi `Instant.now()` hoặc database. Với đầu vào hợp lệ và bất biến, nó là phép kiểm tra thuần.

Một lớp điều phối có thể dùng:

~~~java
Optional<ReminderContext> context =
        Optional.of(new ReminderContext(
                false,
                Instant.parse("2025-01-01T00:00:00Z"),
                Instant.parse("2025-01-02T00:00:00Z")
        ));

context.filter(MyService::shouldRemind)
        .ifPresent(MyService::sendReminder);
~~~

Trong ví dụ, `MyService` chỉ là tên lớp minh họa chứa `shouldRemind` và một phương thức `sendReminder` có I/O; phương thức thực thi hiệu ứng cần được định nghĩa khi đưa vào codebase.

**Lưu ý ngữ nghĩa:** sau `filter`, Optional rỗng có thể mang hai nghĩa: ban đầu không có context, hoặc có context nhưng điều kiện không thỏa. Nếu cần phân biệt để audit, hãy lưu nguyên nhân dưới dạng dữ liệu thay vì coi cả hai như một trạng thái “không tìm thấy”.

## 16. Side effect không tự nguyên tử, không tự hoàn nguyên

Giả sử một nhánh có giá trị gọi ba dịch vụ:

~~~java
// Minh họa tác dụng phụ trong một callback:
customer.ifPresent(c -> {
    saveAudit(c);
    sendEmail(c);
    updateStatus(c);
});
~~~

Các tên `saveAudit`, `sendEmail`, `updateStatus` đại diện cho những API ngoài cần được định nghĩa. Java sẽ thực hiện các lời gọi theo thứ tự trong callback thông thường, nhưng **không tạo giao dịch nguyên tử** giữa chúng.

| Lỗi xảy ra ở đâu? | Hệ quả có thể quan sát |
| --- | --- |
| `saveAudit` lỗi | Email và cập nhật trạng thái chưa được gọi |
| `sendEmail` lỗi | Audit có thể đã được ghi, email chưa chắc gửi |
| `updateStatus` lỗi | Audit và email có thể đã hoàn tất |
| Toàn bộ workflow được gọi lại | Các hiệu ứng cũ có thể bị lặp |

Khi yêu cầu nghiệp vụ cần tin cậy, có thể phải dùng transaction database, outbox, idempotency key, cơ chế phục hồi hoặc đối soát. **Chọn đúng nhánh Optional** là vấn đề điều khiển luồng cục bộ; **đúng-một-lần và tính nhất quán** là vấn đề của hệ thống có tác dụng phụ.

## 17. Đồng thời: một Optional không phải khóa hoặc transaction

Một giá trị Optional có thể là **snapshot tại thời điểm tra cứu**. Trong lúc callback chạy, trạng thái bên ngoài có thể thay đổi.

~~~text
Luồng A: tra cứu tồn kho -> Optional.of(stockAvailable)
Luồng B: đặt hàng khác -> kho giảm
Luồng A: ifPresent(stock -> reserve(stock))
~~~

Cùng snapshot cũ không bảo đảm còn đủ kho tại thời điểm đặt hàng. Nếu hai luồng cùng tra cứu và ghi lại không đồng bộ, có thể xảy ra **mất cập nhật**.

Một thiết kế an toàn cần kiểm tra điều kiện cập nhật tại nơi quản lý trạng thái: transaction, ghi có điều kiện theo phiên bản hoặc compare-and-set phù hợp. Hàm chuyển trạng thái thuần giúp kiểm tra nghiệp vụ, còn cơ chế đồng bộ bảo vệ trạng thái thật.

Và ngay cả với cùng một Optional:

~~~java
Optional<String> email =
        Optional.of("lan@example.com");

email.ifPresent(System.out::println);
email.ifPresent(System.out::println);

// Hai lời gọi có thể tạo hai hành động.
~~~

Optional không ghi nhớ callback đã được thực hiện. Việc chọn một nhánh **trong từng lời gọi** không tương đương bảo đảm chỉ có một hành động trong toàn hệ thống.

## 18. Bất đồng bộ: CompletableFuture<Optional<T>>

`Optional` không tự chạy async. Nếu dùng `CompletableFuture<Optional<Customer>>`, hãy phân biệt **future thành công với Optional rỗng** và **future thất bại**:

~~~java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

CompletableFuture<Optional<String>> future =
        CompletableFuture.supplyAsync(() ->
                Optional.of("Lan")
        );

CompletableFuture<Void> handled = future.thenAccept(
        optional -> optional.ifPresentOrElse(
                value -> System.out.println("Có: " + value),
                () -> System.out.println("Không có giá trị")
        )
);

handled.join();
~~~

`CompletableFuture.supplyAsync` lập lịch khi được gọi; `Optional.ifPresentOrElse` chỉ xử lý Optional khi callback nhận được nó. Nếu future **hoàn tất lỗi**, `thenAccept` thông thường không chạy, nên nhánh `emptyAction` **không phải handler cho lỗi future**.

Với lỗi bất đồng bộ, cần cơ chế như `handle`, `exceptionally` hoặc `whenComplete` của `CompletableFuture` theo chính sách cụ thể. Callback `thenAccept` cũng có thể ném unchecked exception và làm future phụ thuộc hoàn tất lỗi.

Không tự suy ra `thenAccept` luôn dùng một luồng riêng hoặc việc hủy future sẽ hủy mọi tác vụ I/O đang chạy.

## 19. Dùng Optional.stream khi mục tiêu là biến đổi một danh sách Optional

Có một danh sách chứa các giá trị tùy chọn:

~~~java
import java.util.List;
import java.util.Optional;

List<Optional<String>> values = List.of(
        Optional.of("A"),
        Optional.empty(),
        Optional.of("B")
);
~~~

Có thể gom vào một danh sách mutable bằng `ifPresent`:

~~~java
import java.util.ArrayList;

List<String> output = new ArrayList<>();

values.forEach(optional -> optional.ifPresent(output::add));
~~~

Nhưng nếu mục tiêu chỉ là **thu dữ liệu**, cách theo phong cách hàm rõ hơn là `Optional.stream()` (Java 9+):

~~~java
List<String> output = values.stream()
        .flatMap(Optional::stream)
        .toList();

System.out.println(output); // [A, B]
~~~

`Optional.stream()` chuyển Optional thành Stream có **0 hoặc 1 phần tử**; `flatMap` ghép lại và `toList` thu kết quả. Không cần mutation trên danh sách do người gọi tạo.

Nếu thực sự cần gọi hành động có I/O cho từng giá trị, đó lại là bài toán điều phối có hiệu ứng; hãy xác định trách nhiệm về thứ tự, ngoại lệ và retry trước khi chọn callback.

## 20. Kiểm thử nhánh bằng callback giả

Một bài thử nghiệm có thể ghi các sự kiện vào List để xác minh nhánh nào chạy:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

List<String> events = new ArrayList<>();

Optional.of("Lan").ifPresentOrElse(
        x -> events.add("FOUND:" + x),
        () -> events.add("MISSING")
);

System.out.println(events); // [FOUND:Lan]

events.clear();

Optional.<String>empty().ifPresentOrElse(
        x -> events.add("FOUND:" + x),
        () -> events.add("MISSING")
);

System.out.println(events); // [MISSING]
~~~

Mutation trong đoạn này là **công cụ ghi quan sát trong test**. Không nên nhầm nó với một lý do để sử dụng mutation ở lõi nghiệp vụ thuần.

Những trường hợp nên kiểm tra:

| Tình huống | Kỳ vọng |
| --- | --- |
| Có giá trị và gọi `ifPresent` | Action nhận đúng giá trị |
| Rỗng và gọi `ifPresent` | Không chạy action |
| Có giá trị và gọi `ifPresentOrElse` | Chỉ chạy nhánh có giá trị |
| Rỗng và gọi `ifPresentOrElse` | Chỉ chạy nhánh rỗng |
| Action ném exception | Exception lan ra ngoài, không chạy emptyAction để thay |
| Repository lỗi trước khi trả Optional | Chính sách xử lý lỗi ở ranh giới riêng |
| Mail gửi rồi audit lỗi | Trạng thái từng hiệu ứng phải được kiểm tra/khôi phục |
| Cùng request được retry | Cần idempotency, không chỉ unit test callback |

Với lớp điều phối, dùng fake `MailGateway` và `Audit` để kiểm tra số lời gọi và tham số; thêm kiểm thử tích hợp để kiểm tra lỗi hạ tầng hoặc đồng thời.

## 21. Những sai lầm thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “`ifPresent` trả một Optional khác để nối `map`.” | Nó trả `void`. |
| “`ifPresentOrElse` là try/catch.” | Nhánh rỗng không xử lý exception nhánh có giá trị. |
| “`Optional.empty` đồng nghĩa DB thất bại.” | Nó chỉ có nghĩa vắng mặt theo hợp đồng. |
| “`ifPresentOrElse` là phiên bản khác của `orElseGet`.” | Một cái chạy hành động trả void, một cái trả giá trị `T`. |
| “`Optional.map` lười như `Stream.map`.” | Mapper của Optional được gọi khi gọi `map` nếu có giá trị. |
| “Đặt I/O vào `map` là cách chuẩn để hợp thành.” | Nên ưu tiên phép biến đổi thuần và đưa hiệu ứng ra ranh giới. |
| “`Consumer.accept` có thể ném checked exception trực tiếp.” | SAM không khai báo checked exception. |
| “`ifPresent` bảo đảm hành động đúng một lần.” | Không bảo đảm giữa nhiều lời gọi/retry/nhiều node. |
| “Optional là một cơ chế khóa trạng thái.” | Không có đồng bộ hoặc transaction. |
| “Future lỗi sẽ gọi emptyAction.” | Future thất bại khác Optional rỗng. |
| “Cần AtomicReference để lấy giá trị từ Optional.” | Thường chỉ cần `map(...).orElse(...)`. |
| “Trong Java 8 đã có `ifPresentOrElse`.” | Java 9 mới bổ sung. |
| “Optional rỗng sau filter luôn có nghĩa không tìm thấy.” | Có thể chỉ là giá trị hiện diện nhưng không đạt điều kiện. |
| “Một lần gửi mail thành công rồi cập nhật status thất bại sẽ tự rollback.” | Không; các hiệu ứng cần chính sách nhất quán riêng. |

## 22. Checklist thiết kế ở ranh giới Optional

Trước khi chọn `ifPresent` hoặc `ifPresentOrElse`, hãy hỏi:

1. **Cần trả dữ liệu hay thực hiện hành động?** Dữ liệu dùng `map`/`flatMap`, hành động dùng `ifPresent` khi thích hợp.
2. **Vắng mặt có phải một trường hợp hợp lệ không?** Nếu cần báo lỗi, không im lặng bỏ qua.
3. **Có phải phân biệt lỗi với không tìm thấy?** Nếu có, dùng Result/kiểu tổng hoặc chính sách exception.
4. **Có cần hai nhánh hành động không?** Java 9+ dùng `ifPresentOrElse`.
5. **Có cần giá trị dự phòng không?** Chọn `orElseGet` hoặc `orElse` thay vì callback void.
6. **Callback có I/O hay mutation không?** Giữ lõi tính toán thuần và đưa hiệu ứng về lớp điều phối.
7. **Callback có thể ném checked exception không?** Chọn chiến lược bắt, bọc hoặc phương thức có `throws`.
8. **Có yêu cầu nguyên tử, retry hay idempotency không?** Xử lý tại cơ chế hạ tầng, không trông chờ Optional.
9. **Có thực thi bất đồng bộ không?** Future/Task chịu trách nhiệm lịch thực thi và lỗi riêng.
10. **Đã kiểm thử đủ nhánh và trạng thái lỗi chưa?** Dùng fake port, unit test và kiểm thử tích hợp tương ứng.

## 23. Bài tập vận dụng

**Bài 1 — ifPresent cơ bản.** Cho `Optional.of("Lan")` và `Optional.empty()`. Viết `ifPresent` in ra một lời chào. Khi rỗng có gì được in?

**Bài 2 — hai nhánh.** Với `Optional<Customer>`, dùng `ifPresentOrElse` để ghi `FOUND:<id>` hoặc `NOT_FOUND:<requestedId>`. Nhánh rỗng lấy ID yêu cầu từ đâu?

**Bài 3 — cần trả một giá trị.** Hàm phải trả tên viết hoa hoặc `"UNKNOWN"`. Nên dùng `ifPresentOrElse` hay `map(String::toUpperCase).orElse("UNKNOWN")`? Vì sao?

**Bài 4 — Java 8.** Nếu dự án chỉ dùng Java 8, hãy thay `ifPresentOrElse` bằng nhánh `if/else` an toàn.

**Bài 5 — exception.** Với Optional có giá trị, action ném `IllegalStateException`; emptyAction có chạy không? Giải thích.

**Bài 6 — IOException.** Vì sao `file.ifPresent(path -> Files.readString(path))` không hợp lệ nếu không xử lý `IOException`? Viết một cách bắt/bọc có giữ cause.

**Bài 7 — kiến trúc thuần.** Phân tách logic tạo câu chào `welcomeText` và thao tác `mail.send`. Nêu hàm nào thuộc lõi và hàm nào thuộc vỏ có hiệu ứng.

**Bài 8 — lỗi database.** Repository có thể tìm thấy, không tìm thấy hoặc timeout. Vì sao `Optional<Customer>` không diễn đạt đủ cả ba? Nêu kiểu kết quả thay thế.

**Bài 9 — giao dịch.** Sau khi gửi email thành công, việc ghi audit lỗi. `ifPresentOrElse` có tự hoàn nguyên email không? Đề xuất giải pháp giảm bất nhất.

**Bài 10 — đồng thời.** Hai người dùng cùng tra cứu `Optional.of(stock)` rồi đặt hàng. Cần cơ chế gì để không mất cập nhật?

**Bài 11 — async.** Một `CompletableFuture<Optional<Customer>>` hoàn tất lỗi; nhánh `emptyAction` trong `thenAccept` có chạy không? Cần xử lý failure ở đâu?

**Bài 12 — Optional và Stream.** Cho `List<Optional<Integer>>` gồm `Optional.of(1)`, `Optional.empty()`, `Optional.of(3)`. Dùng `Optional.stream` để lấy `List<Integer>` mà không cập nhật List dùng chung.

**Bài 13 — lazy fallback.** Phân biệt `orElse(expensiveFallback())`, `orElseGet(() -> expensiveFallback())` và `ifPresentOrElse(action, emptyAction)` về thời điểm thực thi và kiểu trả về.

**Bài 14 — kiểm thử callback.** Viết test dùng List ghi sự kiện cho cả Optional có và không. Tại sao test này chưa chứng minh exactly-once giữa các request bị retry?

**Bài 15 — filter làm mất nguyên nhân.** Optional rỗng sau `filter(shouldRemind)` có thể có những ý nghĩa nào? Đề xuất mô hình rõ hơn khi phải audit riêng từng nguyên nhân.

**Gợi ý đối chiếu:** Bài 1: rỗng không gọi callback. Bài 2: nhánh thiếu đóng trên `requestedId` effectively final. Bài 3: dùng `map(...).orElse(...)`, không tạo mutable state. Bài 4: `isPresent()` rồi `get()` sau guard hoặc một nhánh điều khiển rõ. Bài 5: không, exception thoát khỏi action. Bài 6: `Consumer.accept` không khai báo checked exception, dùng `try/catch(IOException)` và `UncheckedIOException` hoặc phương thức xử lý riêng. Bài 7: tính lời chào ở lõi, gửi mail ở vỏ. Bài 8: `Result<Optional<Customer>, StorageError>`. Bài 9: cần outbox/idempotency/transaction tùy cơ chế. Bài 10: kiểm tra phiên bản hay transaction tại kho lưu trữ. Bài 11: future lỗi không gọi `thenAccept`; xử lý bằng `handle`/`exceptionally`. Bài 12: `values.stream().flatMap(Optional::stream).toList()`. Bài 13: `orElse` đánh giá đối số sớm; `orElseGet` lười khi rỗng; `ifPresentOrElse` trả void. Bài 14: test nhánh cục bộ không kiểm tra retry phân tán. Bài 15: ban đầu thiếu hoặc có nhưng không đạt điều kiện; dùng kiểu kết quả giữ nguyên nhân.

---

**Ghi nhớ:** `Optional.ifPresent` thực hiện hành động khi có giá trị; `Optional.ifPresentOrElse` chọn giữa hành động có giá trị và hành động khi rỗng. Cả hai đều trả `void`, **không thay thế** `map`, `flatMap` hoặc `orElseGet` khi cần tiếp tục tính dữ liệu. Trong thiết kế theo phong cách hàm, hãy **tính toán ở lõi thuần, thực thi I/O ở ranh giới**, biểu diễn rõ lỗi khác với vắng mặt và không kỳ vọng Optional tự xử lý giao dịch, đúng-một-lần, đồng thời hay bất đồng bộ.
