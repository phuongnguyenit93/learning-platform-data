# Giới hạn của việc mô hình hóa tác dụng phụ bằng kiểu trong Java

Trong lập trình hàm, ta muốn biết một lời gọi **chỉ tính giá trị** hay còn có thể đọc tệp, gửi yêu cầu mạng, sửa trạng thái chia sẻ, ghi cơ sở dữ liệu hoặc tạo ra hành vi phụ thuộc thời gian. Nhiều ngôn ngữ có cơ chế kiểu để mô tả một phần hoặc toàn bộ hiệu ứng. Với **Java**, có thể sử dụng `Optional`, `Result` tự định nghĩa, `Supplier`, `Function`, `CompletableFuture` và các lớp bao như `IO<A>` để **biểu diễn** nhiều tình huống ấy. Tuy nhiên, hệ thống kiểu Java thông thường **không chứng minh một hàm là thuần** và cũng **không theo dõi đầy đủ mọi tác dụng phụ**.

Bài học thuộc chương **Trạng thái và tác dụng phụ** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối *pure function*, bất biến, hàm bậc cao, hợp thành, lazy evaluation và ý tưởng Functor/Monad với thực tế Java. Trọng tâm là phân biệt giữa **mô tả hiệu ứng ở API**, **thực thi hiệu ứng ở runtime** và **bảo đảm mà trình biên dịch thực sự cung cấp**.

Sau bài học, bạn có thể nhận diện giới hạn của `throws`, `Optional`, `Supplier`, `CompletableFuture`, một wrapper `IO` do thư viện xây dựng và kiểu bất biến; thiết kế lõi nghiệp vụ thuần với ranh giới I/O rõ ràng; và tránh những kết luận kiểu “đã dùng Monad nên không thể có tác dụng phụ không kiểm soát”.

> **Luận điểm chính:** Một **kiểu mô tả hiệu ứng** giúp người đọc và công cụ hiểu ý định của API, nhưng không nhất thiết là một **hệ thống kiểm tra hiệu ứng** (*effect system*) bảo đảm tất cả hiệu ứng của chương trình. Java có một số kiểm tra tĩnh hữu ích, song không có cơ chế tổng quát trong ngôn ngữ để phân biệt kiểu của mọi hàm thuần và mọi hàm có I/O.

## 1. Thế nào là tác dụng phụ, và vì sao Java khó nhận biết bằng kiểu?

Trong cách suy luận hàm thuần, một hàm lý tưởng chỉ phụ thuộc vào các đối số tường minh, cho kết quả tương ứng và không thay đổi trạng thái bên ngoài có thể quan sát được.

Ví dụ:

~~~java
static long addCents(long priceCents, long feeCents) {
    return Math.addExact(priceCents, feeCents);
}
~~~

Với các đầu vào không gây tràn số, lời gọi trên chỉ tính toán và trả kết quả. `Math.addExact` có thể ném `ArithmeticException` khi tràn; nếu cần mô hình hóa mọi khả năng thất bại thành dữ liệu, ta phải xử lý trường hợp này. Tính “thuần” trong thực tế luôn cần nêu **miền đầu vào và cách tính cả lỗi vào quan sát**.

So sánh một hàm có cùng kiểu chữ ký:

~~~java
static long addCentsAndAudit(long priceCents, long feeCents) {
    long total = Math.addExact(priceCents, feeCents);
    System.out.println("Total cents: " + total);
    return total;
}
~~~

Hai hàm đều có kiểu Java cơ bản:

~~~text
(long, long) -> long
~~~

Nhưng hàm thứ hai ghi vào đầu ra chuẩn. Một hệ thống có thể quan sát tác dụng phụ này. **Chữ ký trả `long` không nói có hay không có I/O**.

Ví dụ khác: một hàm đọc biến chia sẻ, truy cập đồng hồ hoặc gọi HTTP có thể trả cùng kiểu `long`. Java không buộc nó dùng một kiểu kết quả `IO<Long>` để trình biên dịch chặn việc gọi từ một hàm thuần.

### Phân biệt thay đổi bên trong với tác dụng phụ quan sát được

~~~java
static long sum(long[] values) {
    long total = 0L;             // Biến cục bộ thay đổi.
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
~~~

Hàm này thay đổi biến cục bộ `total`, nhưng không sửa mảng đầu vào và không xuất trạng thái ấy ra ngoài. Khi xem kết quả trên miền không tràn số, ta vẫn có thể suy luận về nó như một phép tính thuần theo giá trị. Vì thế, **việc dùng biến `var` hoặc vòng lặp không tự biến một hàm thành hàm có tác dụng phụ**; quan trọng là hành vi nào nhìn thấy được qua ranh giới hàm.

Ngược lại, một closure có thể sửa biến bên ngoài qua `AtomicInteger`, `AtomicReference` hoặc một mảng được chia sẻ, dù chữ ký chỉ là `Function<A,B>`.

## 2. Ba lớp cần tách bạch: kiểu dữ liệu, mô tả hiệu ứng và bảo đảm tĩnh

Nhìn một phương thức như sau:

~~~java
CompletableFuture<Optional<Customer>> findCustomer(String id);
~~~

Ta có thể suy ra: kết quả sẽ được cung cấp qua `CompletableFuture`, và khi hoàn tất thành công, có thể tìm thấy hoặc không tìm thấy `Customer`. Nhưng **không thể suy ra** phương thức ấy không ghi log, không sửa cache, không đọc tệp hoặc không tự mở nhiều kết nối.

| Lớp | Ví dụ | Điều nó nói được | Điều nó không tự bảo đảm |
| --- | --- | --- | --- |
| **Kiểu kết quả** | `Optional<Customer>` | Có hoặc không có khách hàng | Vì sao không có; có I/O hay không |
| **Kiểu/bao mô tả công việc** | `Supplier<Customer>`, `IO<Customer>` | Có thể biểu diễn việc lấy kết quả về sau | Công việc có thuần, chạy một lần hay hủy được không |
| **Kiểu bất đồng bộ** | `CompletableFuture<Customer>` | Có kết quả hoặc hoàn tất lỗi trong tương lai | Công việc được trì hoãn, không có tác dụng phụ, hoặc tự chạy song song |
| **Kiểm tra tĩnh giới hạn** | `throws IOException` | Một số checked exception phải được khai báo/xử lý | Mọi runtime exception, mutation, I/O và lịch thực thi |
| **Kiến trúc và kiểm thử** | Ranh giới repository, port, adapter | Phân tách trách nhiệm và kiểm tra hợp đồng | Chứng minh tuyệt đối mọi cài đặt tương lai đều hợp lệ |

Hướng tiếp cận hiệu quả là **kết hợp** các lớp: kiểu biểu đạt rõ kết quả, API đặt tên đúng hiệu ứng, lõi nghiệp vụ không I/O, và cơ chế thực thi/kiểm thử chịu trách nhiệm với phần bên ngoài.

## 3. Java có kiểm tra ngoại lệ, nhưng không có hệ thống hiệu ứng tổng quát

Java có phân biệt **checked exception** và **unchecked exception**.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String readConfig(Path path) throws IOException {
    return Files.readString(path);
}
~~~

Vì `IOException` là checked exception, mã gọi thường phải **bắt hoặc khai báo** nó. Đây là một thông tin tĩnh hữu ích về khả năng thất bại.

Tuy nhiên, giới hạn rất rõ:

- `throws IOException` **không có nghĩa** phương thức chỉ đọc tệp hoặc chỉ gây đúng một loại hiệu ứng. Nó vẫn có thể cập nhật trạng thái chia sẻ, ghi log hoặc gọi các phương thức khác.
- Java không bắt buộc khai báo `RuntimeException` hay `Error`. Ví dụ `NullPointerException`, `IllegalStateException` hoặc một unchecked exception do thư viện tạo có thể thoát ra mà không xuất hiện trong `throws`.
- Một phương thức có `throws IOException` cũng có thể **không thực sự ném** ngoại lệ ở một nhánh cụ thể. Khai báo `throws` là khả năng pháp lý theo kiểu, không phải lịch sử thực thi.
- Checked exception không thể biểu diễn trực tiếp tất cả chính sách **hủy, retry, timeout, thứ tự sự kiện, mutation hay quyền truy cập**.

### 3.1. `Function` và `Supplier` thường không cho ném checked exception trực tiếp

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

// Supplier<String> config = () -> Files.readString(Path.of("a.txt"));
// Không biên dịch: get() của Supplier không khai báo IOException.
~~~

Một cách phổ biến là chuyển checked exception sang unchecked:

~~~java
import java.io.UncheckedIOException;

static Supplier<String> configSupplier(Path path) {
    return () -> {
        try {
            return Files.readString(path);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    };
}
~~~

Điều này làm API dễ ghép với `Supplier`, nhưng **không làm việc đọc tệp trở nên thuần**. Nó chỉ đổi **cách lỗi được biểu diễn và lan truyền**. Người dùng API cần biết khả năng xảy ra `UncheckedIOException` dù chữ ký `Supplier<String>` không chứa thông tin ấy.

Một thiết kế khác là khai báo một functional interface tùy biến có `get() throws E`. Cách đó làm một loại lỗi hiển thị rõ hơn, nhưng vẫn chưa theo dõi đầy đủ mọi tác dụng phụ.

## 4. Kiểu `Optional<T>` mô tả vắng mặt, không phải I/O hay lỗi

`Optional<T>` có ích khi một phép tính có thể **không tìm thấy** giá trị. Ví dụ:

~~~java
import java.util.List;
import java.util.Optional;

record Customer(String id, String name) {}

static Optional<Customer> findInSnapshot(
        List<Customer> snapshot,
        String id
) {
    return snapshot.stream()
            .filter(customer -> customer.id().equals(id))
            .findFirst();
}
~~~

Nếu `snapshot` là danh sách bất biến, các phần tử không bị sửa và callback thuần, hàm tra cứu trên dữ liệu đó có thể được xem là thuần theo giá trị.

Nhưng cùng kiểu `Optional<Customer>` có thể là kết quả của một truy vấn database. Khi ấy, việc gọi vẫn có I/O, timeout, quyền truy cập và những lỗi không nằm trong `Optional`. **`Optional.empty()` không nên dùng để biểu diễn mất kết nối** nếu ứng dụng cần phân biệt “truy vấn thành công nhưng không thấy” với “truy vấn thất bại”.

Đối với Java, `Optional` cũng có một số đặc điểm phải nhớ: `Optional.of(null)` ném lỗi; `Optional.ofNullable(null)` trả rỗng; và `Optional` chủ yếu là kiểu trả về tiện dụng, không mặc định phù hợp làm mọi trường dữ liệu hoặc mô hình serialize. Không phải mọi API nên bọc `Optional` chỉ để tránh `null`.

## 5. Dùng `Result` để đưa thất bại thành dữ liệu

Khi cần phân biệt thành công và lỗi nghiệp vụ, ta có thể định nghĩa một kiểu tổng (*sum type*). Với Java 17 trở lên, có thể dùng `sealed interface` và `record`:

~~~java
sealed interface Result<T> permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(String code, String message)
        implements Result<T> {}
~~~

Một phép tính thuần có thể trả `Result`:

~~~java
record Account(long balanceCents) {}

static Result<Account> debit(Account old, long amountCents) {
    if (amountCents < 0) {
        return new Err<Account>(
                "INVALID_AMOUNT", "Số tiền không được âm");
    }

    if (amountCents > old.balanceCents()) {
        return new Err<Account>(
                "INSUFFICIENT_FUNDS", "Số dư không đủ");
    }

    return new Ok<Account>(
            new Account(old.balanceCents() - amountCents));
}
~~~

Hàm không sửa `Account` cũ. Với tiền đề `old.balanceCents() >= 0`, số tiền trừ không âm và không vượt số dư, phép trừ trong ví dụ không làm tràn số `long`. Nếu đối tượng `Account` có thể được tạo từ giá trị âm hoặc miền dữ liệu cho phép trường hợp khác, phải kiểm tra bất biến ở ranh giới hoặc trong constructor.

**`Result` không đồng nghĩa với “chắc chắn không có lỗi runtime”.** Mã bên trong vẫn có thể ném unchecked exception, gặp lỗi hệ thống hoặc gọi I/O. Khả năng kiểm soát tốt hơn đến từ hợp đồng có chủ đích: lỗi nào được chuyển thành `Err`, lỗi nào được bắt ở ranh giới và những lỗi nào phải được xử lý ở cấp cao hơn.

### Khi cả lỗi và sự vắng mặt đều có nghĩa

Một truy vấn có thể có ba kết quả khác nhau:

~~~text
Result<Optional<Customer>>
    Ok(Optional.of(customer))  -> truy vấn thành công, tìm thấy
    Ok(Optional.empty())       -> truy vấn thành công, không thấy
    Err("DB_TIMEOUT", "...")   -> truy vấn thất bại
~~~

Không nên gộp cả ba trường hợp thành `Optional<Customer>` nếu điều đó khiến hệ thống báo “không có khách hàng” khi cơ sở dữ liệu thực sự đang lỗi.

## 6. Kiểu bất biến trong Java chưa tự bảo đảm toàn bộ tính thuần

Java có `final`, `record` và các bộ sưu tập không sửa được. Chúng giúp biểu diễn dữ liệu rõ hơn, nhưng có phạm vi bảo đảm khác nhau.

~~~java
import java.util.List;

record OrderLine(String sku, int quantity) {}

record Cart(List<OrderLine> lines) {
    Cart {
        lines = List.copyOf(lines);
    }
}
~~~

Ở đây:

- `record` cho các trường cuối cùng ở cấp tham chiếu và các phương thức truy cập theo giá trị.
- `List.copyOf` tạo một danh sách **không cho sửa cấu trúc qua giao diện của nó** và tránh giữ trực tiếp một `ArrayList` thay đổi được do bên gọi cung cấp.
- `OrderLine` chỉ chứa `String` và `int`, nên phù hợp với một snapshot bất biến theo giá trị.

Tuy nhiên, một `record` chứa `List<MutableItem>` sẽ **không tự bất biến sâu**: các đối tượng `MutableItem` bên trong vẫn có thể bị sửa nếu có tham chiếu khác. `final` cũng chỉ ngăn gán lại tham chiếu, không đóng băng đối tượng được trỏ tới.

Ví dụ biến đổi trạng thái thuần:

~~~java
static Cart append(Cart old, OrderLine line) {
    var next = new java.util.ArrayList<>(old.lines());
    next.add(line);
    return new Cart(next);
}
~~~

Biến `next` có thể được sửa **cục bộ**, nhưng hàm không thay đổi danh sách của `old`; constructor `Cart` tạo snapshot không sửa được. Đây là một chiến lược hữu dụng: dùng mutation có phạm vi hẹp để hiện thực kết quả bất biến.

Tính bất biến của dữ liệu làm **dễ** suy luận về các hàm thuần; nó không cấm một phương thức nhận `Cart` rồi tự ghi log, gọi mạng hoặc sửa biến toàn cục. Hai tính chất phải được đánh giá riêng.

## 7. `Supplier<T>` mô tả trì hoãn lời gọi, không mô tả tính thuần

Một `Supplier<T>` có dạng `() -> T`. Nó có thể chứa một phép tính chỉ được chạy **khi người gọi gọi `get()`**:

~~~java
import java.util.function.Supplier;

Supplier<Long> deferredTotal = () -> 10L + 20L;

// Tạo Supplier chưa chạy thân lambda.
long result = deferredTotal.get(); // 30
~~~

Nhưng `Supplier` cũng có thể chứa tác dụng phụ:

~~~java
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger counter = new AtomicInteger();
Supplier<Integer> nextNumber = counter::incrementAndGet;

System.out.println(nextNumber.get()); // 1
System.out.println(nextNumber.get()); // 2
~~~

Cùng một `Supplier<Integer>` trả **hai kết quả khác nhau** qua hai lần gọi, vì nó làm thay đổi trạng thái chia sẻ. `Supplier` không tự nhớ kết quả, không có luật “chỉ chạy một lần”, không quản lý hủy tác vụ và không giới hạn số lần gọi.

Điều cần phân biệt:

| Khái niệm | Có được từ `Supplier<T>`? |
| --- | --- |
| Mô tả một cách lấy `T` khi gọi `get()` | Có |
| Không đánh giá thân lambda lúc chỉ tạo `Supplier` | Có, theo ví dụ lambda |
| Chắc chắn không có I/O hoặc mutation | Không |
| Chắc chắn chỉ thực thi một lần | Không |
| Chắc chắn ghi nhớ giá trị sau lần đầu | Không |
| Tự đóng kết nối/file khi hoàn tất | Không |
| Tự quản lý timeout/hủy/retry | Không |

Vì vậy, **lazy evaluation khác với purity**. Trì hoãn một hành động có tác dụng phụ không biến nó thành hành động thuần; nó chỉ chuyển thời điểm có thể xảy ra tác dụng phụ.

## 8. Tự xây `IO<A>`: lợi ích của mô hình, giới hạn của trình biên dịch

Một số thư viện lập trình hàm xây lớp bao để biểu diễn công việc có hiệu ứng như một giá trị. Ta có thể minh họa bằng `IO<A>` sử dụng `Supplier<A>`.

~~~java
import java.util.function.Function;
import java.util.function.Supplier;

record IO<A>(Supplier<A> thunk) {

    public A run() {
        return thunk.get();
    }

    public static <A> IO<A> pure(A value) {
        return new IO<>(() -> value);
    }

    public <B> IO<B> map(
            Function<? super A, ? extends B> f
    ) {
        return new IO<>(() -> f.apply(run()));
    }

    public <B> IO<B> flatMap(
            Function<? super A, IO<B>> next
    ) {
        return new IO<>(() -> next.apply(run()).run());
    }
}
~~~

Cách dùng:

~~~java
IO<String> askName = new IO<>(() -> {
    System.out.println("Đang lấy tên...");
    return "Lan";
});

IO<String> greeting = askName.map(name -> "Xin chào " + name);

// Dựng greeting chưa gọi println bên trong askName.
String first = greeting.run();  // Ghi log, rồi trả "Xin chào Lan"
String second = greeting.run(); // Ghi log thêm lần nữa.
~~~

Lợi ích kiến trúc:

1. **Trì hoãn thực thi:** ta có thể tạo và hợp thành một mô tả công việc trước khi gọi `run()`.
2. **Tập trung vị trí thực thi:** bên gọi dễ nhận ra ranh giới nơi hệ thống thật sự chạy công việc.
3. **Hợp thành:** `map` biến đổi kết quả; `flatMap` dùng giá trị trước để chọn công việc tiếp theo.
4. **Dễ truyền phụ thuộc:** `IO<A>` có thể được truyền như dữ liệu vào một lớp điều phối.

Nhưng không nên hứa quá mức về những bảo đảm:

- **Java không ngăn mã bên ngoài `IO` tự gọi `System.out.println` hoặc JDBC.** Chỉ khai báo `IO` không biến Java thành ngôn ngữ có effect system kiểm tra bởi compiler.
- **Bất kỳ ai có tham chiếu đến `IO` có thể gọi `run()` nhiều lần** trong ví dụ này. Không có cơ chế chỉ-execute-một-lần hay tính *exactly once*.
- **`flatMap` và `map` không tự làm callback thuần.** Callback có thể ném ngoại lệ, sửa trạng thái hoặc chạy I/O.
- **`Supplier` không biểu diễn checked exception trực tiếp**, nên wrapper này chưa có kênh lỗi có kiểu riêng.
- **Không có quản lý tài nguyên, timeout, hủy hoặc bảo đảm chống tràn stack** trong mẫu nhỏ. Một chuỗi `flatMap` rất sâu có thể làm phát sinh các lời gọi lồng nhau và tràn stack khi `run()`.
- Một `IO` dạng này là **mô hình API do người lập trình tự chọn**; không được hiểu nó là kiểu hiệu ứng có sẵn, được Java compiler giám sát như một cơ chế đặc biệt của ngôn ngữ.

Trong thư viện sản phẩm, cần quyết định rõ chính sách điều phối, khả năng hủy, trạng thái lỗi, xử lý tài nguyên và ngữ nghĩa chạy lại. `IO` ở đây chỉ minh họa ranh giới giữa **mô tả** và **thực hiện** công việc.

### Không đồng nhất kiểu IO với mọi bảo đảm của Monad

Các hàm `pure`, `map` và `flatMap` có hình dạng gần các toán tử của Monad. Nhưng **chữ ký hàm chưa đủ chứng minh các định luật Monad**. Với hiệu ứng quan sát được, luật phải được phát biểu theo một quan hệ tương đương phù hợp; một cách cài đặt khiến các bước chạy thêm hoặc chạy khác thứ tự có thể làm mất những kỳ vọng ấy. Trường hợp callback tạo tài nguyên hoặc có trạng thái chia sẻ càng phải xem xét theo chính sách của runtime.

## 9. `CompletableFuture` biểu diễn kết quả bất đồng bộ, không phải tính lười mặc định

Java cung cấp `CompletableFuture<T>` cho các tính toán bất đồng bộ. Với một công việc phụ thuộc kết quả trước, `thenCompose` có vai trò tương tự `flatMap`:

~~~java
import java.util.concurrent.CompletableFuture;

record RemoteCustomer(String id, String regionCode) {}
record RemoteFee(String regionCode, long amountCents) {}

interface CustomerApi {
    CompletableFuture<RemoteCustomer> findCustomer(String id);
}

interface FeeApi {
    CompletableFuture<RemoteFee> feeFor(String regionCode);
}

static CompletableFuture<RemoteFee> loadFee(
        String id,
        CustomerApi customers,
        FeeApi fees
) {
    return customers.findCustomer(id)
            .thenCompose(customer ->
                    fees.feeFor(customer.regionCode()));
}
~~~

Không thể biết cần gọi `fees.feeFor(...)` với khu vực nào trước khi hoàn thành bước tìm khách hàng. `thenCompose` giúp tránh kiểu lồng `CompletableFuture<CompletableFuture<RemoteFee>>`.

Nhưng `CompletableFuture` không đảm bảo rằng tác vụ vẫn “chưa chạy” cho tới lúc gọi `join()` hoặc `get()`. Ví dụ, **`CompletableFuture.supplyAsync(...)` lập lịch tác vụ khi được gọi**:

~~~java
var future = CompletableFuture.supplyAsync(() -> {
    // Công việc có thể được thực thi trước khi gọi join().
    return 42;
});

int value = future.join();
~~~

Một vài giới hạn cần nhận diện:

- `thenApply` có thể chạy trên luồng hoàn tất giai đoạn trước hoặc luồng gắn callback, tùy trạng thái và cách gọi; **không nên tự suy ra một executor riêng**.
- `thenApplyAsync` và `thenComposeAsync` đưa thêm quy tắc lập lịch; executor mặc định hoặc được cung cấp có ảnh hưởng hiệu năng và hành vi.
- Khi một giai đoạn hoàn tất lỗi, giai đoạn phụ thuộc thường hoàn tất lỗi tương ứng; **không tự động hoàn nguyên hiệu ứng** mà các giai đoạn đã gây ra.
- `cancel` không phải lời hứa hủy được mọi I/O nền; phải xem cách API gốc hỗ trợ ngắt/hủy.
- `CompletableFuture` không cấm callback sửa trạng thái chia sẻ hoặc tạo cạnh tranh luồng.

### Kết hợp các công việc độc lập

Nếu có hai yêu cầu không phụ thuộc giá trị của nhau, có thể tạo cả hai rồi ghép:

~~~java
CompletableFuture<String> nameFuture =
        CompletableFuture.completedFuture("Lan");

CompletableFuture<Integer> ageFuture =
        CompletableFuture.completedFuture(27);

CompletableFuture<String> summary = nameFuture.thenCombine(
        ageFuture,
        (name, age) -> name + " (" + age + ")"
);
~~~

`thenCombine` phối hợp hai kết quả độc lập theo mô hình gần Applicative. Nhưng việc những tác vụ độc lập **thực sự chạy đồng thời** phụ thuộc vào khi chúng được khởi tạo và executor/hạ tầng, không được suy ra chỉ từ kiểu `CompletableFuture`.

## 10. Stream và lambda cũng không được Java kiểm tra là thuần

Java Streams tạo điều kiện mô tả biến đổi dữ liệu bằng các phép `map`, `filter`, `reduce`. Nhưng kiểu `Function<T,R>` và `Predicate<T>` không tự cấm tác dụng phụ.

~~~java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

var counter = new AtomicInteger();

var output = List.of(1, 2, 3, 4).stream()
        .map(n -> {
            counter.incrementAndGet(); // Mutation nhìn thấy được.
            return n * 2;
        })
        .toList();
~~~

Đoạn mã biên dịch dù callback của `map` sửa trạng thái ngoài. Điều này có thể gây khó suy luận, đặc biệt khi pipeline bị tái tổ chức hoặc chuyển sang `parallelStream()`.

Với Stream, nên ưu tiên **hàm không can thiệp nguồn và không tạo tác dụng phụ quan sát được** trong các phép biến đổi trung gian; dùng các *terminal operation* phù hợp để thu thập kết quả.

~~~java
record Sale(long cents, boolean paid) {}

long paidTotal = List.of(
        new Sale(100L, true),
        new Sale(200L, false),
        new Sale(50L, true)
).stream()
 .filter(Sale::paid)
 .mapToLong(Sale::cents)
 .sum();

System.out.println(paidTotal); // 150
~~~

`sum()` trên `long` có thể tràn số nếu tổng vượt miền biểu diễn; nếu nghiệp vụ yêu cầu tổng tiền chính xác với miền lớn hơn, hãy chọn kiểu và phép cộng phù hợp, ví dụ `BigInteger` hoặc quy tắc kiểm soát tràn.

### Vì sao `parallelStream()` khiến tác dụng phụ càng nguy hiểm?

~~~java
// KHÔNG an toàn: ArrayList không được đồng bộ cho cập nhật đồng thời.
// var results = new ArrayList<Integer>();
// List.of(1, 2, 3).parallelStream()
//        .forEach(results::add);
~~~

Nhiều luồng cùng `add` vào danh sách thay đổi được có thể gây race condition. Để lấy danh sách kết quả, nên dùng phép thu thập (*collect*) được thiết kế cho Stream:

~~~java
var results = List.of(1, 2, 3).parallelStream()
        .map(n -> n * 2)
        .toList();
~~~

Cần chú ý `forEach` trên stream song song không bảo đảm thứ tự xử lý như danh sách đầu vào; `forEachOrdered` có thể bảo toàn thứ tự quan sát trong những trường hợp phù hợp nhưng không làm mọi callback có mutation trở nên an toàn. **Tên `map` không phải là chứng chỉ purity**.

## 11. Atomic và đồng thời: kiểu thread-safe không có nghĩa không có tác dụng phụ

`AtomicInteger` và `AtomicReference<T>` cung cấp một số thao tác cập nhật nguyên tử. Chúng giúp kiểm soát cạnh tranh dữ liệu, nhưng bản thân cập nhật nguyên tử **vẫn là tác dụng phụ**.

~~~java
import java.util.concurrent.atomic.AtomicReference;

record Counter(int value) {}

AtomicReference<Counter> state =
        new AtomicReference<>(new Counter(0));

state.updateAndGet(old -> new Counter(old.value() + 1));
~~~

Trong `AtomicReference.updateAndGet`, hàm cập nhật có thể được **gọi nhiều lần khi có cạnh tranh** vì runtime cần thử lại thao tác compare-and-set. Vì vậy, callback nên **không có tác dụng phụ** và được phép tính lại.

Đây là thiết kế không an toàn:

~~~java
// Không nên gửi email hay ghi database trong hàm cập nhật:
// state.updateAndGet(old -> {
//     sendEmail("counter changed"); // Có nguy cơ bị gọi nhiều lần.
//     return new Counter(old.value() + 1);
// });
~~~

Nếu hành động phụ phải xảy ra **đúng một lần ở mức nghiệp vụ**, cần một cơ chế giao dịch, outbox, idempotency key hoặc quy trình điều phối phù hợp với hệ thống cụ thể. **Một kiểu `AtomicReference<Counter>` không thể tự bảo đảm đúng-một-lần cho email hoặc giao dịch bên ngoài**.

Tương tự, nếu hai yêu cầu đọc cùng phiên bản dữ liệu rồi ghi lại, mỗi hàm chuyển trạng thái có thể thuần nhưng vẫn xảy ra **mất cập nhật**. Cần đồng bộ ở kho lưu trữ (ví dụ kiểm tra phiên bản nguyên tử) chứ không chỉ dùng hàm thuần.

## 12. Vòng đời tài nguyên không nằm trong `Function<A,B>`

Đọc tệp, kết nối JDBC hoặc socket cần quản lý vòng đời tài nguyên. Trong Java, một công cụ quan trọng là **try-with-resources**, dùng cho các tài nguyên `AutoCloseable`.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static long countLines(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(path)) {
        long count = 0L;
        while (reader.readLine() != null) {
            count++;
        }
        return count;
    }
}
~~~

Khi ra khỏi khối `try`, Java gọi `close()` trên tài nguyên theo quy tắc của try-with-resources, kể cả khi có ngoại lệ. Nhưng vẫn có các chi tiết phải cân nhắc:

- `close()` có thể tự thất bại; Java có cơ chế lưu các *suppressed exceptions* khi thích hợp.
- Không phải tác vụ I/O nào cũng hủy nhanh hoặc hủy an toàn khi luồng bị ngắt.
- Trả một `Stream` lười phụ thuộc vào nguồn đã đóng quá sớm có thể khiến nơi tiêu thụ gặp lỗi; **vòng đời nguồn phải bao trùm vòng đời sử dụng**.
- Bọc thao tác mở/đóng trong `Supplier` hoặc `IO` tùy biến không tự tạo một giao thức quản lý tài nguyên đáng tin cậy. Phải thiết kế rõ `acquire/use/release`, kể cả trường hợp lỗi và hủy.

Đây là lý do một wrapper `IO<A>` đơn giản không thể thay thế nguyên vẹn `try-with-resources` hoặc những primitive quản lý tài nguyên đầy đủ của thư viện hiệu ứng.

## 13. Mẫu kiến trúc: lõi thuần, vỏ có hiệu ứng

Một cách áp dụng thực tế là tách **quy tắc nghiệp vụ** ra khỏi **thao tác lấy/lưu dữ liệu**.

~~~text
        HTTP / GUI / Scheduler
                |
                v
       Adapter / Application Service
       (I/O, đồng hồ, database)
                |
                | Dữ liệu đầu vào rõ ràng
                v
         PURE DOMAIN CORE
     transition(state, action)
        -> Result<newState>
                |
                | Kết quả được kiểm tra
                v
       Adapter / Repository
     (lưu trạng thái, gửi event)
~~~

Phần lõi có thể là hàm `debit(Account,long)` ở mục 5, trả `Ok<Account>` hoặc `Err<Account>` mà không sửa tài khoản cũ. Phần vỏ nhận yêu cầu, tải snapshot tài khoản, gọi `debit`, rồi quyết định lưu trạng thái mới.

Ví dụ phác thảo ranh giới:

~~~java
interface AccountRepository {
    Account load(String accountId) throws Exception;
    void save(String accountId, Account next) throws Exception;
}

static Result<Account> handleDebit(
        AccountRepository repo,
        String accountId,
        long amountCents
) throws Exception {
    Account previous = repo.load(accountId);
    Result<Account> outcome = debit(previous, amountCents);

    if (outcome instanceof Ok<?> ok) {
        // Minh họa kiểu: giá trị ở đây có kiểu Account vì
        // phương thức debit trả Result<Account>.
        Account next = (Account) ok.value();
        repo.save(accountId, next);
    }

    return outcome;
}
~~~

Đoạn mã trên thể hiện ranh giới, **không phải một transaction hoàn chỉnh**. Hai yêu cầu đồng thời có thể cùng tải một bản cũ và ghi đè nhau. Kho dữ liệu cần bảo đảm ghi có điều kiện theo phiên bản hoặc transaction phù hợp. Mã minh họa cũng dùng `throws Exception` để tránh làm ví dụ hạ tầng quá dài; API sản phẩm nên có chính sách lỗi chi tiết hơn và không lạm dụng `Exception` tổng quát.

Nếu muốn tránh ép kiểu ở nhánh `Ok<?>`, ta có thể đặt các phương thức tiện ích trên `Result<T>` như `fold` hoặc `map` và đưa thông tin kiểu qua interface, hoặc dùng cấu trúc trả về khác phù hợp Java phiên bản đang sử dụng. Mục tiêu ở đây là **đặt rõ ranh giới I/O**, không phụ thuộc một cú pháp giải cấu trúc duy nhất.

### “Functional core, imperative shell” không cấm mọi mutation

Trong adapter, việc dùng biến cục bộ, transaction JDBC, khóa hoặc gọi API là thực tế cần thiết. Phong cách hàm khuyến khích đẩy **quyết định nghiệp vụ** vào hàm thuần, còn vỏ chịu trách nhiệm **khi nào và làm thế nào hiệu ứng được thực hiện**. Tách được hai việc sẽ giúp kiểm thử và theo dõi hệ thống, ngay cả khi Java không có bộ kiểm tra purity tích hợp.

## 14. Giới hạn của các cách mô hình hóa phổ biến

| Cơ chế Java | Điều mô tả tốt | Điều **không** tự giải quyết |
| --- | --- | --- |
| `final`, `record`, `List.copyOf` | Ràng buộc tham chiếu và snapshot không sửa được | Bất biến sâu của mọi đối tượng, I/O hay trạng thái ẩn |
| `Function<T,R>` | Hình dạng ánh xạ từ `T` sang `R` | Callback thuần, tổng quát về hiệu ứng |
| `Supplier<T>` | Trì hoãn việc gọi hàm tới `get()` | Memoization, không I/O, chỉ chạy một lần |
| `Optional<T>` | Có hoặc không có `T` | Nguyên nhân lỗi, thời điểm chạy, tác dụng phụ |
| `Result<T,E>` tùy biến | Thành công/lỗi dưới dạng dữ liệu | Ngăn mọi unchecked exception hoặc I/O ẩn |
| `throws E` | Một số checked exception phải được khai báo/xử lý | Tất cả ngoại lệ và mọi loại hiệu ứng khác |
| `CompletableFuture<T>` | Kết quả tương lai, ghép bất đồng bộ | Tính lười, khả năng hủy toàn bộ, purity |
| `Stream<T>` | Pipeline biến đổi/tiêu thụ dữ liệu | Callback không mutation, chạy an toàn với shared state |
| `AtomicReference<T>` | Một số cập nhật nguyên tử trong bộ nhớ | Không có tác dụng phụ, tính đúng-một-lần trên dịch vụ khác |
| `IO<T>` do thư viện cung cấp | Mô hình công việc có thể hợp thành | Trình biên dịch Java chặn mọi hiệu ứng ngoài `IO` |
| Kiến trúc port/adapter | Phân tách lõi nghiệp vụ và hạ tầng | Tự động chống race, timeout, bug triển khai |

Từ đây có thể rút ra nguyên tắc: **kiểu giúp nêu ý định, còn độ tin cậy đến từ sự kết hợp của kiểu, luật, cấu trúc mã, kiểm thử và cơ chế runtime**.

## 15. Ranh giới giữa các bảo đảm: diễn giải một chữ ký cho đúng

Xét ba phương thức:

~~~java
long computeTotal(List<Long> values);

Optional<Customer> findCustomer(String id);

CompletableFuture<Result<Account>> updateAccount(
        String id,
        long amountCents
);
~~~

Đừng vội kết luận:

- `computeTotal` là thuần chỉ vì trả `long`. Nó có thể sửa danh sách đầu vào, đọc biến toàn cục hoặc in log.
- `findCustomer` chỉ có hai khả năng hợp lệ là có/không có. Nó vẫn có thể ném unchecked exception hoặc thực hiện I/O nếu thư viện cho phép.
- `updateAccount` “chỉ có lỗi trong `Result`”. Future vẫn có thể hoàn tất lỗi ngoài kênh `Result`, và việc cập nhật có thể đã xảy ra trước khi người gọi nhận kết quả.

Thay vào đó, cần đọc thêm **hợp đồng hành vi**: dữ liệu có bất biến không? Lỗi nghiệp vụ nằm ở đâu? Hạ tầng có thể ném ngoại lệ nào? Tác vụ bắt đầu khi nào? Có thể chạy lại không? Dữ liệu chia sẻ được bảo vệ ra sao? Việc “đưa tất cả vào một kiểu” không thay thế được những câu hỏi này.

### Khi nào dùng wrapper hiệu ứng đáng giá?

Một wrapper như `IO<T>` hoặc `Task<T>` có ích khi dự án cần phối hợp nhiều tác vụ, trì hoãn khởi chạy, kiểm soát trình lập lịch và quản lý tài nguyên theo một mô hình nhất quán. Với một đoạn Java nhỏ chỉ tính tổng giá trị, tạo cả tầng `IO` có thể làm API phức tạp mà không đem lại lợi ích tương ứng. Thiết kế đúng là **chọn mức trừu tượng tương xứng với nhu cầu**, không chạy theo số lượng khái niệm hàm được đưa vào code.

## 16. Kiểm thử tác dụng phụ theo đúng ranh giới

Một chiến lược kiểm thử thực tế có ba tầng:

1. **Kiểm thử lõi thuần.** Với cùng `Account` và số tiền, `debit` trả đúng `Ok` hoặc `Err`, không sửa đối tượng cũ; kiểm tra số `0`, số âm, quá số dư, biên số nguyên.
2. **Kiểm thử adapter có hiệu ứng.** Dùng repository giả để kiểm tra `load` được gọi đúng, `save` chỉ chạy sau kết quả hợp lệ, lỗi I/O được xử lý theo chính sách đã thiết kế.
3. **Kiểm thử tích hợp và đồng thời.** Kiểm tra timeout, retry, transaction, xung đột phiên bản và khả năng chạy lại tác vụ; đây là những thuộc tính không thể suy ra chỉ từ `Result`, `IO` hay `CompletableFuture`.

Ví dụ một thử nghiệm thuần:

~~~java
Account original = new Account(5_000L);
Result<Account> result = debit(original, 1_500L);

assert original.balanceCents() == 5_000L;

assert result instanceof Ok<?>;
if (result instanceof Ok<?> ok) {
    Account next = (Account) ok.value();
    assert next.balanceCents() == 3_500L;
}
~~~

Đây là ví dụ minh họa; Java assertions chỉ được kích hoạt khi chạy với cờ phù hợp như `-ea`, nên hệ thống kiểm thử thực tế thường dùng thư viện assertion trong framework kiểm thử. Một vài ví dụ đúng không chứng minh không có tác dụng phụ trên toàn bộ chương trình: cần kết hợp code review, phân tích tĩnh, kiểm tra hợp đồng và thử nghiệm thực tế.

## 17. Những nhầm lẫn thường gặp

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Cứ dùng `Function` thì callback là pure function.” | `Function` chỉ mô tả kiểu đầu vào/đầu ra; callback vẫn có thể ghi log hoặc sửa trạng thái. |
| “Có `throws IOException` thì Java đã theo dõi toàn bộ effect.” | Checked exception chỉ theo dõi một nhóm ngoại lệ, không phải mọi hiệu ứng. |
| “`Supplier` là một IO Monad an toàn.” | `Supplier` chỉ là một hàm không đối số; không có luật quản lý hiệu ứng hoặc hủy mặc định. |
| “Bọc mã vào `IO` làm compiler ngăn gọi I/O ngoài wrapper.” | Không có cơ chế tổng quát như vậy trong hệ thống kiểu Java thông thường. |
| “`CompletableFuture` chạy sau khi gọi `join`.” | Công việc có thể đã chạy trước; `join` chủ yếu chờ và lấy kết quả. |
| “`Optional.empty` là cách diễn đạt mọi lỗi.” | Vắng mặt khác lỗi hạ tầng, lỗi dữ liệu và trạng thái chưa tải. |
| “`record` đảm bảo bất biến sâu.” | `record` không tự đóng băng các đối tượng có thể thay đổi được mà nó giữ. |
| “`parallelStream` tự làm an toàn các callback có mutation.” | Thao tác trên trạng thái chia sẻ có thể có race và vi phạm hợp đồng Stream. |
| “Hàm chuyển trạng thái thuần giải quyết mất cập nhật.” | Cần cơ chế đồng bộ/phiên bản ở nơi lưu trữ. |
| “Hiệu ứng trong kiểu nghĩa là không phải quản lý tài nguyên.” | Mở/đóng, lỗi, hủy và retry vẫn cần giao thức rõ ràng. |

## 18. Bài tập thực hành

**Bài 1 — đọc chữ ký.** Hai phương thức `long f(long x)` và `long g(long x)` có cùng kiểu. Một hàm trả `x * 2`, một hàm ghi `x` vào tệp rồi trả `x * 2`. Tại sao chữ ký Java không thể phân biệt chúng? Đề xuất cách tổ chức mã để người đọc nhận ra ranh giới I/O.

**Bài 2 — checked exception.** Viết một `Supplier<String>` đọc tệp. Nếu thao tác đọc ném `IOException`, Java cho phép bỏ qua ngoại lệ đó bên trong `Supplier.get()` không? Nếu chuyển thành `UncheckedIOException`, điều gì đã thay đổi và điều gì **chưa** thay đổi?

**Bài 3 — `Optional` hay `Result`?** Một dịch vụ có thể tìm thấy khách hàng, không tìm thấy khách hàng, hoặc gặp lỗi kết nối. Hãy chọn kiểu kết quả thể hiện cả ba trường hợp. Tại sao `Optional<Customer>` không đủ nếu cần giám sát lỗi?

**Bài 4 — tính bất biến.** Một `record Container(List<MutableItem> items)` dùng `List.copyOf(items)`. Nếu một `MutableItem` bên trong bị sửa qua tham chiếu khác, snapshot có thay đổi theo quan sát không? Nêu cách khắc phục.

**Bài 5 — `Supplier` không memoize.** `Supplier<Integer>` dùng `AtomicInteger.incrementAndGet`. Gọi `get()` ba lần có thể trả gì? Vì sao việc dựng một `IO<Integer>` từ supplier đó không làm nó tự chạy đúng một lần?

**Bài 6 — ứng dụng `flatMap`.** Với `CustomerApi.findCustomer(id)` trả `CompletableFuture<RemoteCustomer>` và `FeeApi.feeFor(region)` trả `CompletableFuture<RemoteFee>`, hãy viết chuỗi `thenCompose` theo khu vực của khách hàng. Vì sao không thể biết `region` trước khi có khách hàng?

**Bài 7 — callback có tác dụng phụ.** Một `parallelStream()` dùng `forEach(sharedList::add)`, với `sharedList` là `ArrayList`. Giải thích lỗi tiềm ẩn, rồi viết lại theo hướng `map(...).toList()` hoặc bộ thu thập phù hợp.

**Bài 8 — CAS và retry.** Vì sao callback đưa vào `AtomicReference.updateAndGet` nên không có tác dụng phụ? Điều gì có thể xảy ra nếu callback gửi email và runtime gọi lại callback khi xung đột cập nhật?

**Bài 9 — tài nguyên.** Một hàm tạo `Stream<String>` từ tệp rồi trả stream ra ngoài sau khi `BufferedReader` đã đóng. Tại sao việc tiêu thụ stream về sau có thể thất bại? Hãy đề xuất ranh giới quản lý nguồn thích hợp.

**Bài 10 — kiểm thử ranh giới.** Tách quy trình ghi nợ thành `debit(Account,long) -> Result<Account>` và lớp điều phối sử dụng repository. Kiểm thử phần nào bằng dữ liệu thuần, phần nào phải kiểm tra I/O và xung đột phiên bản?

**Gợi ý đối chiếu:** Bài 1: kiểu thường không theo dõi hiệu ứng; đưa I/O vào adapter. Bài 2: `Supplier.get` không khai báo checked exception nên phải xử lý/bao lại; I/O vẫn là I/O. Bài 3: `Result<Optional<Customer>>` hoặc kiểu tổng tương đương. Bài 4: `List.copyOf` không sao chép sâu phần tử; cần giá trị thành phần bất biến hoặc bản sao phòng vệ. Bài 5: thường lần lượt `1,2,3`; wrapper không áp dụng chính sách memoization. Bài 6: `thenCompose(customer -> feeFor(customer.regionCode()))`. Bài 7: danh sách chia sẻ có race; thu thập không can thiệp nguồn. Bài 8: callback có thể chạy lại, email trùng. Bài 9: tài nguyên phải sống trong toàn bộ quá trình tiêu thụ hoặc dữ liệu phải được vật chất hóa trước khi đóng. Bài 10: lõi thuần kiểm tra bất biến, adapter kiểm tra I/O và cơ chế đồng thời.

---

**Ghi nhớ:** Trong Java, **kiểu `Optional`, `Result`, `Supplier`, `CompletableFuture` hoặc một lớp `IO` tùy biến chỉ diễn đạt một phần hợp đồng**, không tự tạo ra hệ thống kiểm tra tác dụng phụ đầy đủ. `throws` theo dõi một số checked exception, `record` hỗ trợ tổ chức trạng thái bất biến và các hàm bậc cao giúp hợp thành; nhưng I/O, mutation chia sẻ, hủy, retry, vòng đời tài nguyên và đồng thời vẫn cần quản lý rõ ràng. Thiết kế bền vững là **lõi nghiệp vụ thuần, kiểu trả về phản ánh các trường hợp hợp lệ, và ranh giới thực thi hiệu ứng minh bạch**, thay vì kỳ vọng một tên kiểu tự bảo đảm mọi thuộc tính của chương trình.
