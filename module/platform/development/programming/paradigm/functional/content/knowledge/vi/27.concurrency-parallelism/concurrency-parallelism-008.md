# CompletableFuture: thenApply, thenCompose và kết hợp kết quả độc lập

Giả sử một màn hình cần hiển thị **thông tin khách hàng**, **thông tin sản phẩm** và **phí giao hàng**. Thông tin khách hàng và sản phẩm có thể được lấy độc lập, nhưng việc tính phí giao hàng lại cần địa chỉ của khách và đặc điểm sản phẩm. Nếu mọi bước được viết thành một chuỗi chặn luồng, ứng dụng vừa khó thể hiện quan hệ phụ thuộc, vừa khó tận dụng những công việc có thể tiến hành đồng thời.

Trong Java, `CompletableFuture<T>` cho phép mô tả một kết quả kiểu `T` **có thể chỉ sẵn sàng trong tương lai**, đồng thời xây dựng các giai đoạn xử lý tiếp theo mà không phải lấy giá trị bằng `get()` hay `join()` sau mỗi bước. Ba phép toán quan trọng là:

- **`thenApply`:** khi có `T`, dùng một hàm `T → R` để tạo `R`; kết quả là `CompletableFuture<R>`.
- **`thenCompose`:** khi có `T`, dùng hàm `T → CompletionStage<R>` để tiếp tục một tác vụ bất đồng bộ có **phụ thuộc dữ liệu**; kết quả vẫn là `CompletableFuture<R>`, không bị lồng hai tầng.
- **`thenCombine`:** khi **hai tác vụ độc lập** đều hoàn tất bình thường, dùng hàm `(A, B) → R` để kết hợp hai giá trị thành một kết quả.

```text
Phụ thuộc theo dữ liệu:
  Future<A> --thenApply(A -> B)--> Future<B>
  Future<A> --thenCompose(A -> Future<B>)--> Future<B>

Hai nguồn độc lập:
  Future<A> -------+
                   +-- thenCombine((A, B) -> R) --> Future<R>
  Future<B> -------+
```

Đây là các phép **hợp thành tiến trình bất đồng bộ**. Chúng diễn đạt **khi nào một giai đoạn được phép sử dụng dữ liệu**, chứ không tự tạo bảo đảm rằng mỗi giai đoạn sẽ chạy ở một thread riêng, rằng mọi I/O đều không chặn, hoặc rằng callback đã thuần khiết.

Trong module **FUNCTIONAL_PROGRAMMING**, bài thuộc chương **Đồng thời và song song**. Ta sẽ kết nối cách viết Java với tư duy **hàm bậc cao, hợp thành, pure function, dữ liệu bất biến, quản lý side effect** và đánh đổi hiệu năng khi nhiều tác vụ chạy cùng lúc. Các ví dụ sử dụng **Java 17**; những đoạn có lớp `main` là ví dụ độc lập, còn các snippet ngắn được giải thích trong ngữ cảnh của những kiểu đã khai báo.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `T`, `Future<T>`, `CompletionStage<T>` và `CompletableFuture<T>`; mô tả trạng thái hoàn tất bình thường hoặc ngoại lệ.
2. Viết và đọc `thenApply` như phép ánh xạ một giá trị thành giá trị khác, biết callback chỉ chạy trên đường thành công.
3. Dùng `thenCompose` khi một thao tác cần kết quả trước để **quyết định hoặc bắt đầu** tác vụ tiếp theo, tránh `CompletableFuture<CompletableFuture<R>>`.
4. Dùng `thenCombine`, `thenAcceptBoth` và `allOf` để phối hợp các tác vụ **độc lập**, đồng thời hiểu `allOf` không tự cung cấp danh sách giá trị.
5. Phân biệt **quan hệ phụ thuộc dữ liệu** với **lịch thực thi và số luồng**, tránh tạo “song song giả” bằng cách chờ chặn.
6. Hiểu khác biệt của `thenApply` và `thenApplyAsync`, lựa chọn `Executor` thích hợp và các hệ quả của callback chặn I/O.
7. Đọc được đường đi của ngoại lệ qua các giai đoạn; sử dụng `exceptionally`, `handle`, `whenComplete` và `orTimeout` theo chính sách rõ.
8. Phân biệt việc một future bị hủy hoặc timeout với việc tác vụ nền **thật sự dừng**.
9. Tạo ranh giới **functional core / imperative shell** trong một luồng xử lý bất đồng bộ, và giữ callback stateless khi có thể.
10. Kiểm thử các nhánh thành công, lỗi, thứ tự phụ thuộc, kết quả kết hợp và side effect bằng future do test kiểm soát.

## 1. Mô hình tư duy: một giá trị sẽ có, hoặc một phép tính sẽ thất bại

Một biến có kiểu `CompletableFuture<T>` **không phải `T`**. Nó là đối tượng đại diện cho kết quả của một phép tính mà sau này có thể:

- **Hoàn tất bình thường** (*normal completion*) với một giá trị `T`. Ở Java, giá trị hoàn tất bình thường có thể là `null`; hãy đặt hợp đồng không-null nếu domain yêu cầu.
- **Hoàn tất ngoại lệ** (*exceptional completion*) do một tác vụ hoặc callback ném lỗi, hoặc do ta chủ động hoàn tất ngoại lệ.
- **Chưa hoàn tất** (*incomplete*), trong khi các giai đoạn phụ thuộc đang chờ điều kiện để chạy.

Hủy future bằng `cancel` cũng là một dạng **hoàn tất ngoại lệ** theo hợp đồng của `CompletableFuture`, không phải một trạng thái kết quả thành công riêng.

```text
             CompletableFuture<T>
                       |
               completed yet?
                 /          \
               no           yes
               |            |
           pending      normal / exceptional
                           |         |
                           T       Throwable
```

`CompletionStage<T>` là **giao diện** mô tả các giai đoạn phụ thuộc, còn `CompletableFuture<T>` là **lớp triển khai** vừa là `Future<T>`, vừa là `CompletionStage<T>` và hỗ trợ các phương thức hoàn tất/quan sát kết quả. Phần lớn ví dụ dùng `CompletableFuture` cho gọn, nhưng các service có thể công bố `CompletionStage<T>` nếu muốn che bớt quyền hoàn tất future từ phía người gọi.

### 1.1. Một future đã hoàn tất sẵn

```java
import java.util.concurrent.CompletableFuture;

class AlreadyCompleted {
    public static void main(String[] args) {
        CompletableFuture<Integer> ready =
            CompletableFuture.completedFuture(21);

        CompletableFuture<Integer> doubled =
            ready.thenApply(value -> value * 2);

        System.out.println(doubled.join()); // 42
    }
}
```

`completedFuture(21)` tạo future đã hoàn tất bình thường. `thenApply` trả một **future mới** cho giai đoạn biến đổi, chứ không sửa số `21` thành `42`. Ví dụ này **không chứng minh có nhiều thread**: callback có thể chạy ngay trên thread gọi khi giai đoạn trước đã hoàn tất.

### 1.2. Hoàn tất từ một thao tác bất đồng bộ

```java
import java.util.concurrent.CompletableFuture;

class DeferredValue {
    public static void main(String[] args) {
        CompletableFuture<String> task =
            CompletableFuture.supplyAsync(() -> "java");

        CompletableFuture<String> upper =
            task.thenApply(String::toUpperCase);

        System.out.println(upper.join()); // JAVA
    }
}
```

`supplyAsync` gửi công việc cho một executor mặc định khi không cung cấp executor riêng. `join()` ở cuối ví dụ là **ranh giới chờ kết quả** để phương thức `main` có thể in; bên trong pipeline không cần chặn để truyền `String` từ giai đoạn trước sang giai đoạn sau.

Một future **không tự chạy việc gì** nếu chưa có tác vụ hoàn tất nó: `new CompletableFuture<>()` chỉ tạo trạng thái đang chờ. Đừng nhầm việc tạo đối tượng tương lai với việc khởi động tác vụ thực tế.

## 2. Bắt đầu tác vụ: `supplyAsync`, `runAsync` và `Executor`

Java cung cấp hai điểm vào thuận tiện:

| Phương thức | Callback | Kết quả | Khi nào dùng? |
| --- | --- | --- | --- |
| `supplyAsync(Supplier<T>)` | Trả một `T` | `CompletableFuture<T>` | Cần giá trị từ một công việc |
| `runAsync(Runnable)` | Không trả giá trị | `CompletableFuture<Void>` | Chỉ cần biết công việc đã xong hoặc thất bại |
| `completedFuture(T)` | Không có tác vụ mới | Future đã hoàn tất | Test, cache hoặc kết quả tính sẵn |
| `failedFuture(Throwable)` | Không có tác vụ mới | Future đã hoàn tất ngoại lệ | Biểu diễn lỗi đã biết, Java 9+ |

Ví dụ dùng executor do ứng dụng quản lý:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ExplicitExecutor {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Integer> value =
                CompletableFuture.supplyAsync(() -> 10, executor);

            CompletableFuture<Integer> result =
                value.thenApply(number -> number + 5);

            System.out.println(result.join()); // 15
        } finally {
            executor.shutdown();
        }
    }
}
```

`Executor` quyết định **nơi gửi công việc**, không phải một bảo đảm tính thuần khiết. Việc tạo thread pool có giới hạn số worker như ví dụ giúp lộ chính sách tài nguyên; ứng dụng production còn cần lựa chọn số worker, hàng đợi, chống quá tải, timeout và quy trình shutdown theo workload.

**Phân biệt hai tình huống:** `supplyAsync(() -> blockingHttpCall(), executor)` cho phép **thread gọi ban đầu** tiếp tục mà không chờ HTTP, nhưng worker trong executor **vẫn có thể bị chặn** trong lúc HTTP chưa trả lời. Muốn I/O thực sự không chặn ở tầng transport, cần thư viện/client có mô hình async phù hợp.

### 2.1. Một số công việc không cần bất đồng bộ

```java
CompletableFuture<Integer> ready =
    CompletableFuture.completedFuture(8);

CompletableFuture<Integer> result =
    ready.thenApply(number -> number * number);
```

Không có lý do tự động đẩy mọi phép nhân hoặc chuyển đổi chuỗi nhỏ lên thread pool. Với callback rẻ, `thenApply` đơn giản có thể đủ; chọn `thenApplyAsync` vì lý do scheduling thực tế chứ không chỉ vì muốn nhìn thấy chữ “Async”.

## 3. `thenApply`: biến đổi kết quả khi giai đoạn trước thành công

Chữ ký rút gọn về mặt ý nghĩa:

```java
// Phương thức instance trên CompletableFuture<T>:
<R> CompletableFuture<R> thenApply(
    java.util.function.Function<? super T, ? extends R> fn
);
```

Nếu stage hiện tại hoàn tất bình thường với `T`, callback `fn` được áp dụng cho giá trị đó để tạo `R`. Nếu stage hiện tại hoàn tất ngoại lệ, callback biến đổi **không** được gọi trên đường thành công; stage kết quả cũng đi vào nhánh ngoại lệ.

\[
\mathrm{thenApply}: \mathrm{Future}(T)\times(T\to R)
\longrightarrow \mathrm{Future}(R).
\]

### 3.1. Dữ liệu vào, dữ liệu ra và kiểu sau từng giai đoạn

```java
import java.util.concurrent.CompletableFuture;

record Customer(String id, String name) {}
record CustomerView(String label) {}

class ApplyExample {
    public static void main(String[] args) {
        CompletableFuture<Customer> customer =
            CompletableFuture.completedFuture(
                new Customer("U-1", "  An  ")
            );

        CompletableFuture<CustomerView> view =
            customer.thenApply(
                value -> new CustomerView(value.name().strip())
            );

        System.out.println(view.join());
        // CustomerView[label=An]
    }
}
```

Chuỗi kiểu:

```text
CompletableFuture<Customer>
       |
       | thenApply(Customer -> CustomerView)
       v
CompletableFuture<CustomerView>
       |
       | join() tại ranh giới main/test
       v
CustomerView
```

Đây là cách áp dụng **hàm bậc cao**: `thenApply` nhận một hàm như giá trị. Nếu mapper chỉ dùng các trường của `Customer` bất biến và tạo `CustomerView` mới, bản thân phép biến đổi có thể thuần khiết; future chỉ tổ chức **khi nào** có dữ liệu để chạy nó.

### 3.2. Hợp thành nhiều phép biến đổi thuần

```java
import java.util.Locale;
import java.util.concurrent.CompletableFuture;
import java.util.function.Function;

class ApplyComposition {
    public static void main(String[] args) {
        Function<String, String> trim = String::strip;
        Function<String, String> upper =
            value -> value.toUpperCase(Locale.ROOT);
        Function<String, Integer> length = String::length;

        CompletableFuture<Integer> result =
            CompletableFuture.completedFuture(" java ")
                .thenApply(trim)
                .thenApply(upper)
                .thenApply(length);

        System.out.println(result.join()); // 4
    }
}
```

Với các hàm không hiệu ứng, có thể suy luận phép hợp thành `length(upper(trim(x)))` tương tự một pipeline `map` trên dữ liệu. Nhưng không nên cho rằng runtime sẽ gọi ba callback trên ba thread khác nhau; đây là **ba phụ thuộc dữ liệu tuần tự**, vì phép thứ hai cần kết quả phép thứ nhất.

### 3.3. Khi callback ném ngoại lệ

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class ApplyFailure {
    public static void main(String[] args) {
        CompletableFuture<Integer> failed =
            CompletableFuture.completedFuture("not-a-number")
                .thenApply(Integer::parseInt);

        try {
            System.out.println(failed.join());
        } catch (CompletionException exception) {
            System.out.println(
                exception.getCause() instanceof NumberFormatException
            ); // true
        }
    }
}
```

`thenApply` không tự bắt rồi đổi mọi lỗi thành `Optional.empty()` hoặc `0`. Khi mapper ném ngoại lệ, future phụ thuộc hoàn tất ngoại lệ; bên gọi quyết định có phục hồi, phân loại hay truyền lỗi lên tầng trên.

## 4. `thenApply` và `thenApplyAsync` không có cùng chính sách thực thi

`thenApply` là **non-async continuation**: callback có thể chạy bởi thread hoàn tất giai đoạn trước, hoặc bởi thread khác gọi thao tác liên quan đến completion, tùy trạng thái và triển khai. Nếu future đã hoàn tất khi gắn callback, callback có thể chạy ngay trên thread đang gọi `thenApply`.

`thenApplyAsync` yêu cầu giai đoạn callback được **gửi để thực thi bất đồng bộ**, theo executor mặc định hoặc executor chỉ định:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class ApplyScheduling {
    public static void main(String[] args) {
        ExecutorService worker = Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<String> ready =
                CompletableFuture.completedFuture("hello");

            CompletableFuture<String> result =
                ready.thenApplyAsync(
                    String::toUpperCase,
                    worker
                );

            System.out.println(result.join()); // HELLO
        } finally {
            worker.shutdown();
        }
    }
}
```

Một số hệ quả:

1. **`thenApply` không tự tạo thread mới.** Với nguồn đã hoàn tất, nó có thể thực hiện callback ngay trong lời gọi gắn stage.
2. **`thenApplyAsync` không nghĩa “mỗi lần một thread mới”.** Nó gửi công việc cho executor, executor có thể tái sử dụng worker.
3. Nếu executor bị từ chối công việc hoặc đã shutdown, stage có thể hoàn tất ngoại lệ theo cơ chế scheduling.
4. `thenApplyAsync` hữu ích khi muốn **tách callback nặng khỏi thread hoàn tất I/O**, nhưng còn phụ thuộc cấu hình executor.
5. Không nên giả định một callback non-async luôn chạy trên “thread của future trước”; quan sát tên thread khi debug không phải hợp đồng cần dựa vào.

### 4.1. Không dùng `thenApplyAsync` để che một phép toán không cần thiết

```java
CompletableFuture<Integer> next = previous
    .thenApplyAsync(x -> x + 1);
```

Đoạn trên làm tăng thao tác scheduling so với `thenApply(x -> x + 1)`. Nếu `x + 1` rất nhẹ và không có yêu cầu cách ly thread, gửi nó sang executor thường **không mang lại lợi ích**. Quyết định scheduling phải dựa vào chi phí thực và giới hạn tài nguyên.

## 5. `thenCompose`: giai đoạn sau cần kết quả trước để bắt đầu tác vụ mới

Giả sử muốn **tìm khách hàng**, sau đó dựa vào `customer.id()` mới biết cần truy vấn **đơn hàng của ai**. Hai phép đọc có **phụ thuộc dữ liệu**:

```text
findCustomer(userId)
          |
          v
      Customer
          |
          v
findOrders(customer.id())
          |
          v
      List<Order>
```

Giả định mỗi phương thức tìm kiếm trả một `CompletableFuture`. Nếu dùng `thenApply`:

```java
CompletableFuture<CompletableFuture<java.util.List<Order>>> nested =
    findCustomer(userId).thenApply(
        customer -> findOrders(customer.id())
    );
```

Đây là **minh họa trong ngữ cảnh**: `findCustomer`, `findOrders` và `Order` là những hàm/kiểu do ứng dụng định nghĩa. Vì mapper trả `CompletableFuture<List<Order>>`, `thenApply` đặt một future **bên trong** future mới. Nếu muốn một future đại diện cho kết quả cuối cùng, dùng `thenCompose`:

```java
CompletableFuture<java.util.List<Order>> flat =
    findCustomer(userId).thenCompose(
        customer -> findOrders(customer.id())
    );
```

Chữ ký ý tưởng:

```java
// Phương thức instance trên CompletableFuture<T>:
<R> CompletableFuture<R> thenCompose(
    java.util.function.Function<
        ? super T,
        ? extends java.util.concurrent.CompletionStage<R>
    > fn
);
```

\[
\mathrm{thenCompose}: \mathrm{Future}(T)
\times (T\to\mathrm{Future}(R))
\longrightarrow\mathrm{Future}(R).
\]

`thenCompose` không trả kết quả `R` ngay khi `findCustomer` hoàn tất. Nó tạo một stage kết quả **chờ cả công việc trả Future ở bên trong** hoàn tất. Đây là cách nối tác vụ phụ thuộc mà không cần gọi `join()` trong callback.

### 5.1. Ví dụ Java hoàn chỉnh, không cần dịch vụ ngoài

```java
import java.util.List;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record User(String id, String name) {}
record Purchase(String userId, String sku) {}

final class UserPurchaseGateway {
    private final ExecutorService executor;

    UserPurchaseGateway(ExecutorService executor) {
        this.executor = executor;
    }

    CompletableFuture<User> findUser(String id) {
        return CompletableFuture.supplyAsync(
            () -> new User(id, "An"),
            executor
        );
    }

    CompletableFuture<List<Purchase>> findPurchases(String userId) {
        return CompletableFuture.supplyAsync(
            () -> List.of(
                new Purchase(userId, "BOOK"),
                new Purchase(userId, "PEN")
            ),
            executor
        );
    }
}

class ComposeExample {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            UserPurchaseGateway gateway = new UserPurchaseGateway(executor);

            CompletableFuture<List<Purchase>> purchases =
                gateway.findUser("U-1").thenCompose(
                    user -> gateway.findPurchases(user.id())
                );

            System.out.println(purchases.join().size()); // 2
        } finally {
            executor.shutdown();
        }
    }
}
```

Hai lời gọi `supplyAsync` ở đây là dữ liệu **mô phỏng trong bộ nhớ** để tập trung vào API. Trong ứng dụng thật, `findUser` có thể hoàn tất ngoại lệ nếu người dùng không tồn tại hoặc backend gặp lỗi; cần chọn đúng hợp đồng, ví dụ `CompletableFuture<Optional<User>>` nếu “không thấy” là kết quả bình thường.

### 5.2. Vì sao không gọi `join()` trong `thenApply`?

Phản mẫu:

```java
// Không nên chặn worker chỉ để bóc một future con:
// CompletableFuture<List<Purchase>> result =
//     gateway.findUser("U-1").thenApply(
//         user -> gateway.findPurchases(user.id()).join()
//     );
```

Phiên bản này có thể **chặn thread đang chạy callback** cho tới khi công việc phụ trả về. Trên executor nhỏ, nếu các công việc phụ cũng cần chính executor đang bị chặn, có nguy cơ thiếu worker, giảm throughput hoặc deadlock do lịch thực thi/tài nguyên. `thenCompose` mô tả quan hệ phụ thuộc để runtime nối các completion mà không phải chặn một worker chờ future khác.

### 5.3. `thenComposeAsync` cũng có lựa chọn executor

`thenComposeAsync(fn, executor)` chỉ định nơi **gửi callback tạo stage tiếp theo**. Nó không tự quyết định executor mà các công việc bên trong `fn` sử dụng; nếu `fn` gọi một API async có executor riêng, tác vụ ấy tuân theo executor/hợp đồng của API đó.

**Mẹo đọc:** nếu callback trả **giá trị bình thường**, hỏi đến `thenApply`; nếu callback trả **một CompletionStage khác cần chờ**, hỏi đến `thenCompose`.

## 6. So sánh `thenApply` và `thenCompose` bằng kiểu

| Tiêu chí | `thenApply` | `thenCompose` |
| --- | --- | --- |
| Hàm đầu vào | `T → R` | `T → CompletionStage<R>` |
| Kết quả | `CompletableFuture<R>` | `CompletableFuture<R>` |
| Nếu callback trả một future | Future lồng tầng | Future được nối/phẳng hóa |
| Quan hệ dữ liệu | Biến đổi kết quả đã có | Bắt đầu/nối tác vụ cần kết quả đã có |
| Ví dụ | `Customer → CustomerView` | `Customer → findOrders(customer.id())` |
| Liên hệ lập trình hàm | `map` | `flatMap`/`bind` |

### 6.1. Không phải mọi phép gọi API thứ hai đều phải `thenCompose`

Nếu kết quả của API thứ hai **không cần** giá trị từ API thứ nhất và có thể khởi động độc lập, thì đặt nó sau `thenCompose` tạo **phụ thuộc nhân tạo**:

```java
// API B không phụ thuộc A nhưng bị trì hoãn vô ích:
// futureA.thenCompose(a -> startIndependentB());
```

Khi A và B thực sự độc lập, hãy **khởi động cả hai** và dùng `thenCombine`. Điều này quan trọng hơn việc chỉ tối ưu vài dòng code.

### 6.2. Phân biệt “Future lồng” với “Optional lồng”

`thenCompose` nối những giai đoạn async, tương tự ý tưởng `Optional.flatMap` hoặc `Stream.flatMap` ở mức **ngữ cảnh**. Nhưng `CompletableFuture` có **thời gian, lỗi, scheduling và tác dụng phụ**, nên không được sao chép mọi luật refactor của một cấu trúc thuần mà bỏ qua thứ tự khởi động task và số lần I/O.

## 7. Hai công việc độc lập: bắt đầu cả hai rồi `thenCombine`

Giả sử một trang sản phẩm cần đồng thời:

- `loadName(sku)`: lấy tên sản phẩm.
- `loadPrice(sku)`: lấy giá sản phẩm.

Cả hai chỉ cần `sku` đã có từ đầu. Không nên yêu cầu tên sản phẩm trả về rồi mới bắt đầu đọc giá.

```text
                  sku
                 /   \
                v     v
         loadName    loadPrice
              |        |
       Future<Name>  Future<Price>
              |        |
              +---+----+
                  |
           thenCombine(name,price)
                  |
                  v
          Future<ProductView>
```

`thenCombine` nhận future khác và một `BiFunction<A,B,R>`. Khi **cả hai hoàn tất bình thường**, callback tạo giá trị kết quả:

```java
// Ý tưởng chữ ký trên CompletableFuture<T>:
<U, V> CompletableFuture<V> thenCombine(
    java.util.concurrent.CompletionStage<? extends U> other,
    java.util.function.BiFunction<? super T, ? super U, ? extends V> fn
);
```

### 7.1. Ví dụ Java 17 độc lập

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

record ProductView(String name, long cents) {}

class CombineIndependent {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<String> name =
                CompletableFuture.supplyAsync(() -> "Notebook", executor);

            CompletableFuture<Long> price =
                CompletableFuture.supplyAsync(() -> 12_500L, executor);

            CompletableFuture<ProductView> result =
                name.thenCombine(
                    price,
                    ProductView::new
                );

            System.out.println(result.join());
            // ProductView[name=Notebook, cents=12500]
        } finally {
            executor.shutdown();
        }
    }
}
```

**Hai task được khởi động trước** khi `thenCombine` được gắn. Chúng **có thể tiến hành đồng thời** nếu executor có khả năng và môi trường cho phép, nhưng ví dụ không hứa rằng hệ điều hành sẽ chạy chúng trên hai lõi CPU cùng một thời điểm.

### 7.2. Nếu hai nguồn không thực sự độc lập?

Nếu đọc giá cần một `productId` chỉ biết sau khi tìm tên hoặc tìm sản phẩm, thì `loadPrice(product.id())` có phụ thuộc dữ liệu vào bước trước và cần `thenCompose`. Đừng dùng `thenCombine` bằng cách truyền ID giả hoặc đọc trạng thái dùng chung để né chữ ký.

### 7.3. Khi chỉ muốn biết cả hai xong mà không cần kết quả ghép

`thenAcceptBoth` nhận hai giá trị và một `BiConsumer<A,B>`, trả `CompletableFuture<Void>`; `runAfterBoth` thực hiện `Runnable` sau khi hai nguồn hoàn tất bình thường mà không nhận giá trị. Chúng hữu ích ở **ranh giới hiệu ứng**, nhưng nếu muốn một đối tượng kết quả để tiếp tục hợp thành thuần khiết thì `thenCombine` thường rõ hơn.

**Không dùng `thenAcceptBoth` để sửa một `ArrayList` dùng chung như cách thu gom giá trị**; hãy tạo giá trị bằng hàm, rồi thực hiện hiệu ứng bên ngoài ở một bước có chính sách rõ.

## 8. `thenCombine` có biến callback thành chạy song song không?

Không. Nó là một **điểm nối (join point)** trong đồ thị phụ thuộc: callback kết hợp **chỉ có thể dùng đủ A và B sau khi hai giai đoạn thành công**. Các tác vụ A và B có thật sự chồng lấp thời gian hay không phụ thuộc **cách chúng được khởi động và nơi thực thi**.

Ví dụ có phụ thuộc nhân tạo:

```java
// A chạy xong bình thường thì B mới bắt đầu:
// CompletableFuture<B> b =
//     a.thenCompose(valueOfA -> startB());
//
// a.thenCombine(b, (valueOfA, valueOfB) -> ...);
```

`thenCombine` trong sơ đồ trên **không khôi phục được thời gian chồng lấp đã mất**. Ngược lại:

```java
// Cả hai đều có đầu vào ngay từ đầu:
// CompletableFuture<A> a = startA();
// CompletableFuture<B> b = startB();
// CompletableFuture<R> r = a.thenCombine(b, this::combine);
```

Đây mới là mô hình **độc lập về dữ liệu**. Nếu nguồn I/O bên ngoài có giới hạn số request đồng thời hoặc tài nguyên executor quá nhỏ, ta vẫn cần rate limit và backpressure ở lớp điều phối.

### 8.1. Độc lập về dữ liệu khác độc lập về tác dụng phụ

Hai task không truyền kết quả cho nhau **chưa chắc an toàn chạy chồng lấp**:

- Cả hai cùng ghi vào một bản ghi database.
- Cả hai cùng sửa một `HashMap` không đồng bộ.
- Task A xóa file mà task B đang đọc.
- Cả hai cùng dùng một client/transaction không cho phép gọi đồng thời.

Muốn chủ động khởi động đồng thời, phải xem xét **cả phụ thuộc dữ liệu lẫn phụ thuộc hiệu ứng**. Tư duy lập trình hàm khuyến khích dùng immutable inputs và các phép biến đổi không hiệu ứng để làm sự độc lập dễ chứng minh hơn, nhưng một pipeline `CompletableFuture` tự nó không chứng minh hai task không tranh chấp tài nguyên.

## 9. Từ hai nguồn sang nhiều nguồn: `CompletableFuture.allOf`

`thenCombine` thuận tiện khi cần kết hợp **hai** giá trị. Nếu ứng dụng cần thu thập kết quả từ một danh sách tác vụ độc lập, Java cung cấp `CompletableFuture.allOf(...)`.

`allOf` nhận nhiều `CompletableFuture<?>` và trả **`CompletableFuture<Void>`**. Stage kết quả hoàn tất khi **tất cả các future được đưa vào đã hoàn tất**; nếu có future hoàn tất ngoại lệ, `allOf` cũng hoàn tất ngoại lệ. Nó là **tín hiệu “tất cả đã xong”**, không tự biến các giá trị thành `List<T>`.

### 9.1. Ví dụ gom nhiều số

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

class AllOfExample {
    public static void main(String[] args) {
        List<CompletableFuture<Integer>> tasks = List.of(
            CompletableFuture.completedFuture(2),
            CompletableFuture.completedFuture(3),
            CompletableFuture.completedFuture(5)
        );

        CompletableFuture<?>[] array =
            tasks.toArray(CompletableFuture[]::new);

        CompletableFuture<List<Integer>> values =
            CompletableFuture.allOf(array)
                .thenApply(ignored -> tasks.stream()
                    .map(CompletableFuture::join)
                    .toList()
                );

        System.out.println(values.join()); // [2, 3, 5]
    }
}
```

Tại sao `join()` xuất hiện bên trong mapper ở đây nhưng ta vẫn khuyên **không chặn trong continuation**?

- `thenApply` chỉ được chạy trên **đường thành công của `allOf`**.
- Khi `allOf` đã hoàn tất bình thường, **mọi future thành phần đã hoàn tất bình thường**; `join()` với từng future ấy trả giá trị ngay, không phải chờ một tác vụ chưa xong.
- Nếu có future thành phần thất bại, `allOf` hoàn tất ngoại lệ và mapper phía sau **không được gọi trên đường thành công**; kết quả `values` cũng hoàn tất ngoại lệ.

Đây là một trường hợp **bóc kết quả đã hoàn tất**, khác với gọi `findOrders(...).join()` trong callback đang chờ tác vụ vừa khởi động.

### 9.2. Không gọi `join` để tạo danh sách *trước* khi `allOf` hoàn tất

Phản mẫu:

```java
// Có thể chặn ngay thread gọi:
// List<Integer> values = tasks.stream()
//     .map(CompletableFuture::join)
//     .toList();
```

Mã trên có thể vẫn cho kết quả, nhưng nó **chuyển việc chờ thành chặn thread** và bỏ khả năng tiếp tục hợp thành graph không chặn. Nếu muốn các bước tiếp theo vẫn bất đồng bộ, dựng `allOf(...).thenApply(...)`.

### 9.3. `allOf` với tập rỗng

```java
CompletableFuture<Void> noTasks =
    CompletableFuture.allOf();

System.out.println(noTasks.isDone()); // true
```

Với **không có future nào**, `allOf()` tạo stage đã hoàn tất bình thường. Điều này hữu ích khi số tác vụ phụ thuộc một danh sách có thể rỗng. Tuy nhiên, đừng nhầm “không có việc” với “nguồn dữ liệu lỗi nên không có task”: lỗi tải danh sách phải được biểu diễn riêng.

### 9.4. Thứ tự kết quả do chính người viết chọn

`allOf` **không cam kết** các tác vụ hoàn tất theo thứ tự chúng được đưa vào. Ví dụ thu gom ở trên duyệt `tasks` theo thứ tự của `List`, vì vậy đầu ra là `[2,3,5]` theo **thứ tự danh sách task**, không phải thứ tự thời gian hoàn tất.

Nếu nghiệp vụ cần thứ tự ưu tiên hoặc ID, nên **gắn danh tính với từng future** bằng record hoặc map có hợp đồng rõ. Đừng dựa vào thứ tự log của thread để suy ra mapping giữa kết quả và tác vụ.

## 10. Viết helper `sequence` cho danh sách future cùng kiểu

Ý tưởng “đổi `List<CompletableFuture<T>>` thành `CompletableFuture<List<T>>`” thường được gọi là **sequence/traverse** trong lập trình hàm:

\[
\mathrm{sequence}: \mathrm{List}(\mathrm{Future}(T))
\longrightarrow \mathrm{Future}(\mathrm{List}(T)).
\]

Trong Java, có thể viết:

```java
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;

final class Futures {
    private Futures() {}

    static <T> CompletableFuture<List<T>> sequence(
        List<CompletableFuture<T>> futures
    ) {
        Objects.requireNonNull(futures, "futures");
        List<CompletableFuture<T>> tasks = List.copyOf(futures);

        CompletableFuture<?>[] all =
            tasks.toArray(CompletableFuture[]::new);

        return CompletableFuture.allOf(all)
            .thenApply(ignored -> tasks.stream()
                .map(CompletableFuture::join)
                .toList()
            );
    }
}
```

Đây là helper cho **các future cùng kiểu `T` đã có sẵn**. Nó không chịu trách nhiệm khởi động, giới hạn số tác vụ hoặc retry. `List.copyOf` được dùng để cố định danh sách tham chiếu future trong lúc chờ, nhưng không biến future bên trong thành immutable; mỗi future vẫn có thể hoàn tất bình thường hoặc ngoại lệ. Cách khai báo `List<CompletableFuture<T>>` giữ kiểu rõ ràng và không đòi ép kiểu không an toàn.

**Thiết kế API:** helper xử lý **cùng kiểu `T`** dễ đọc và kiểm thử hơn. Nếu nguồn A, B, C có các kiểu khác nhau, `thenCombine` lồng theo nhóm, một record tổng hợp hoặc các combinator đặt tên thường biểu diễn rõ hơn so với ép mọi giá trị về `Object`.

### 10.1. Nếu một trong các future thất bại thì sao?

`sequence` như trên có chính sách **chỉ trả danh sách khi tất cả thành công**. Nếu một future thất bại, stage tổng hợp thất bại; nó **không** lặng lẽ bỏ phần tử lỗi. Nếu ứng dụng cần thu thập cả thành công và thất bại từng mục, cần biểu diễn từng kết quả dưới dạng dữ liệu (ví dụ một sealed `Result`), rồi hợp thành những future **luôn hoàn tất bình thường với `Result`**.

**Đừng bắt `RuntimeException` rồi trả `List.of()`** để “giữ đúng kiểu”: danh sách rỗng mang nghĩa không có phần tử, không phải hệ thống đã thất bại.

## 11. `allOf`, `anyOf` và `applyToEither` không cùng ý nghĩa

Ba API dễ bị nhầm:

| API | Chờ điều gì? | Kết quả | Dùng cho |
| --- | --- | --- | --- |
| `allOf(a,b,...)` | **Tất cả** future hoàn tất | `CompletableFuture<Void>` | Đồng bộ nhiều kết quả |
| `anyOf(a,b,...)` | **Một** future bất kỳ hoàn tất, kể cả ngoại lệ | `CompletableFuture<Object>` | Cuộc đua hoàn tất, cần xử lý kiểu và lỗi |
| `a.applyToEither(b, fn)` | Một trong hai future **hoàn tất bình thường** để chạy hàm | `CompletableFuture<R>` | Biến đổi giá trị của nguồn thành công phù hợp |

### 11.1. `anyOf` có thể thất bại sớm

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class AnyOfExample {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
            CompletableFuture.failedFuture(
                new IllegalStateException("source unavailable")
            );
        CompletableFuture<String> slower =
            new CompletableFuture<>();

        CompletableFuture<Object> first =
            CompletableFuture.anyOf(failed, slower);

        try {
            first.join();
        } catch (CompletionException exception) {
            System.out.println(
                exception.getCause() instanceof IllegalStateException
            ); // true
        }

        slower.complete("later");
        // Hoàn tất sau không thay đổi kết quả future anyOf đã hoàn tất.
    }
}
```

`anyOf` có thể hoàn tất ngoại lệ khi **tác vụ đầu tiên hoàn tất** là lỗi; nó không có chính sách “bỏ mọi kết quả lỗi và lấy nguồn thành công trước”. Nếu nghiệp vụ muốn “nguồn đầu tiên trả thành công”, cần thiết kế riêng chính sách đó, bao gồm việc **cả hai đều lỗi** và **các tác vụ thua cuộc còn chạy**.

### 11.2. `applyToEither` không phải fallback khi nguồn chính empty

```java
import java.util.concurrent.CompletableFuture;

class EitherExample {
    public static void main(String[] args) {
        CompletableFuture<String> a =
            CompletableFuture.completedFuture("A");
        CompletableFuture<String> b =
            new CompletableFuture<>();

        CompletableFuture<Integer> length =
            a.applyToEither(b, String::length);

        System.out.println(length.join()); // 1
    }
}
```

`applyToEither` có dạng **hai nguồn cạnh tranh đưa ra một giá trị hợp lệ theo kiểu**. Nếu giá trị là `Optional.empty()`, đó vẫn có thể là một **hoàn tất bình thường**; API không tự hiểu empty là không tìm thấy rồi chờ future kia.

Nếu cần chính sách ưu tiên “thử nguồn B chỉ khi A trả Optional.empty”, hãy dùng `thenCompose` trên `CompletableFuture<Optional<T>>` và phân biệt nhánh theo kết quả, không dùng `anyOf`/`applyToEither` như cách thay thế tùy tiện.

### 11.3. Những tác vụ còn lại không tự dừng

Khi `anyOf` hoặc một nhánh `applyToEither` đã cho kết quả, các tác vụ nguồn khác có thể **vẫn đang hoạt động**. Không mặc nhiên suy rằng runtime sẽ hủy HTTP request, rollback database hoặc giải phóng mọi tài nguyên còn lại. Cần thiết kế hủy và dọn dẹp dựa trên khả năng của thư viện I/O/adapter.

## 12. Lỗi lan truyền qua `thenApply`, `thenCompose` và `thenCombine`

Các phương thức chính đang học là **continuations cho đường thành công**:

- `thenApply(fn)` chỉ biến đổi nếu stage nguồn hoàn tất bình thường.
- `thenCompose(fn)` chỉ gọi `fn` để tạo stage con nếu stage nguồn thành công.
- `thenCombine(other, fn)` chỉ gọi `fn` nếu **cả hai stage** hoàn tất bình thường.

Nếu nguồn thất bại, stage phụ thuộc hoàn tất ngoại lệ; không có giá trị `T` để đưa vào callback thành công. Nếu chính callback ném exception, stage do nó tạo cũng hoàn tất ngoại lệ.

```java
import java.util.concurrent.CompletableFuture;

class FailurePropagation {
    public static void main(String[] args) {
        CompletableFuture<Integer> source =
            CompletableFuture.failedFuture(
                new IllegalArgumentException("bad source")
            );

        CompletableFuture<Integer> mapped =
            source.thenApply(value -> value * 2);

        CompletableFuture<Integer> chained =
            mapped.thenCompose(value ->
                CompletableFuture.completedFuture(value + 1)
            );

        System.out.println(mapped.isCompletedExceptionally());  // true
        System.out.println(chained.isCompletedExceptionally()); // true
    }
}
```

Đường thành công `value -> value * 2` không chạy vì `source` đã thất bại. `thenCompose` phía sau cũng không có giá trị để xử lý.

### 12.1. `join()` và `get()` khác nhau ở kiểu ngoại lệ

| Phương thức | Khi chưa hoàn tất | Khi hoàn tất ngoại lệ | Cách dùng |
| --- | --- | --- | --- |
| `join()` | **Chặn** thread gọi | Thường ném `CompletionException` chứa nguyên nhân; hủy có thể ném `CancellationException` | Ranh giới main/test hoặc nơi cho phép chặn |
| `get()` | **Chặn** thread gọi | `ExecutionException` chứa nguyên nhân; hủy ném `CancellationException` | API `Future`, có checked `InterruptedException`/`ExecutionException` |
| `get(timeout, unit)` | Chặn tối đa thời hạn yêu cầu | Có thể ném `TimeoutException` nếu chưa hoàn tất, cùng checked exceptions | Ranh giới đồng bộ có deadline |

`join` không có checked `InterruptedException` trong chữ ký; điều đó **không biến một lời gọi đang chờ thành không chặn**. Ở ứng dụng web/server, tránh gọi `join` giữa những stage bất đồng bộ nếu có thể dùng `thenCompose` hoặc `thenCombine`.

### 12.2. `CompletionException` không phải nguyên nhân gốc

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class InspectCause {
    public static void main(String[] args) {
        CompletableFuture<Integer> failed =
            CompletableFuture.completedFuture("x")
                .thenApply(Integer::parseInt);

        try {
            failed.join();
        } catch (CompletionException wrapper) {
            Throwable cause = wrapper.getCause();
            System.out.println(cause.getClass().getSimpleName());
            // NumberFormatException
        }
    }
}
```

Đừng dựa vào thông điệp `CompletionException.toString()` để phân loại lỗi nghiệp vụ. Nên dùng **loại exception gốc hoặc kiểu lỗi có cấu trúc**, giữ stack trace và nguyên nhân khi chuyển lỗi ở ranh giới.

## 13. `exceptionally`, `handle` và `whenComplete`: ba ý nghĩa phục hồi khác nhau

### 13.1. `exceptionally`: phục hồi lỗi thành một `T`

```java
import java.util.concurrent.CompletableFuture;

class ExceptionallyExample {
    public static void main(String[] args) {
        CompletableFuture<String> failed =
            CompletableFuture.failedFuture(
                new IllegalStateException("temporary outage")
            );

        CompletableFuture<String> recovered =
            failed.exceptionally(error -> "cached-value");

        System.out.println(recovered.join()); // cached-value
    }
}
```

`exceptionally` chỉ gọi callback khi stage nguồn hoàn tất ngoại lệ và tạo **giá trị dự phòng cùng kiểu `T`**. Đây là chính sách nghiệp vụ, không phải việc cần áp dụng cho mọi lỗi. Không nên biến lỗi thanh toán thành “đã thanh toán”, hay lỗi xác thực thành quyền truy cập mặc định.

### 13.2. `handle`: xử lý cả thành công lẫn lỗi

```java
import java.util.concurrent.CompletableFuture;

record ReadOutcome<T>(T value, String errorCode) {}

class HandleExample {
    static CompletableFuture<ReadOutcome<Integer>> classify(
        CompletableFuture<Integer> source
    ) {
        return source.handle((value, error) ->
            error == null
                ? new ReadOutcome<>(value, null)
                : new ReadOutcome<>(null, "READ_FAILED")
        );
    }

    public static void main(String[] args) {
        var valid = classify(
            CompletableFuture.completedFuture(42)
        );
        var invalid = classify(
            CompletableFuture.failedFuture(
                new IllegalStateException("offline")
            )
        );

        System.out.println(valid.join().value());       // 42
        System.out.println(invalid.join().errorCode()); // READ_FAILED
    }
}
```

`handle` nhận **giá trị hoặc exception** (thường chỉ một trong hai tương ứng với trạng thái hoàn tất) và trả **một giá trị mới `R`**. Trong ví dụ `ReadOutcome` chỉ mang cấu trúc tối giản; một domain thật nên có kiểu lỗi rõ, tránh dùng `null` tùy tiện khi tính đúng bắt buộc. Có thể dùng sealed interface `Success/Failure` để không biểu diễn những trạng thái mâu thuẫn như “vừa value vừa error”.

### 13.3. `whenComplete`: quan sát kết quả, không đổi kết quả bình thường

```java
import java.util.concurrent.CompletableFuture;

class WhenCompleteExample {
    public static void main(String[] args) {
        CompletableFuture<Integer> task =
            CompletableFuture.completedFuture(10);

        CompletableFuture<Integer> observed =
            task.whenComplete((value, error) -> {
                System.out.println(
                    error == null ? "ok: " + value : "failed"
                );
            });

        System.out.println(observed.join()); // 10
    }
}
```

`whenComplete` phù hợp quan sát log/metrics ở ranh giới, vì nó nhận cả giá trị và lỗi mà **không chủ ý thay thế kết quả**. Nhưng chính action trong `whenComplete` có thể ném lỗi; khi đó stage phụ thuộc có thể hoàn tất ngoại lệ. Với nguồn đã thất bại, ưu tiên lỗi nguồn theo hợp đồng; **không dùng `whenComplete` như một phép phục hồi lỗi**.

| Phương thức | Chạy khi nào? | Có tạo giá trị kết quả thay thế? |
| --- | --- | --- |
| `exceptionally(fn)` | Nguồn thất bại | Có, trả `T` dự phòng |
| `handle(fn)` | Thành công **hoặc** thất bại | Có, có thể đổi thành `R` |
| `whenComplete(action)` | Thành công **hoặc** thất bại | Chủ yếu quan sát; không được dùng thay `handle` cho biến đổi |

### 13.4. `exceptionallyCompose`: phục hồi bằng một tác vụ bất đồng bộ khác

Java 12+ có `exceptionallyCompose` để **nối một phép phục hồi trả CompletionStage**, tương tự ý tưởng `thenCompose` nhưng cho **đường ngoại lệ**:

```java
import java.util.concurrent.CompletableFuture;

class RecoverAsync {
    static CompletableFuture<String> readPrimary() {
        return CompletableFuture.failedFuture(
            new IllegalStateException("primary unavailable")
        );
    }

    static CompletableFuture<String> readBackup() {
        return CompletableFuture.completedFuture("backup");
    }

    public static void main(String[] args) {
        CompletableFuture<String> resolved =
            readPrimary().exceptionallyCompose(
                error -> readBackup()
            );

        System.out.println(resolved.join()); // backup
    }
}
```

Nhưng đây là quyết định **phục hồi từ lỗi**, khác với thử nguồn B khi nguồn A **thành công nhưng không tìm thấy**. Không nên dùng chung một logic fallback cho `Optional.empty()`, timeout, lỗi phân quyền và dữ liệu sai nếu chính sách của chúng khác nhau.

## 14. Timeout và hủy: ngừng chờ khác ngừng công việc

Java 9+ có:

- `orTimeout(duration, unit)`: nếu future chưa hoàn tất khi hết thời hạn, hoàn tất nó **ngoại lệ với `TimeoutException`**.
- `completeOnTimeout(value, duration, unit)`: nếu chưa hoàn tất khi hết thời hạn, **hoàn tất bình thường** với giá trị dự phòng `value`.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

class TimeoutExample {
    static CompletableFuture<String> makePending() {
        return new CompletableFuture<>();
    }

    public static void main(String[] args) {
        CompletableFuture<String> required =
            makePending().orTimeout(100, TimeUnit.MILLISECONDS);

        CompletableFuture<String> optional =
            makePending().completeOnTimeout(
                "cached", 100, TimeUnit.MILLISECONDS
            );

        // Tại một ranh giới khác, required.join() sẽ thất bại nếu timeout.
        // optional.join() sẽ nhận "cached" nếu không có giá trị trước hạn.
    }
}
```

Đoạn code chỉ minh họa API, **không dùng `Thread.sleep` để “đảm bảo” thứ tự**. Trong test cần điều khiển completion hoặc thời gian để tránh flaky test.

**Đặc biệt:** `orTimeout` và `completeOnTimeout` **thay đổi trạng thái hoàn tất của chính `CompletableFuture` được gọi**, rồi trả lại đối tượng ấy. Nếu future đang được chia sẻ cho nhiều bên nhận, quyết định timeout/fallback của một bên có thể ảnh hưởng các bên khác. Muốn áp dụng deadline độc lập theo mỗi request, cần thiết kế wrapper stage/hủy phù hợp thay vì đặt timeout trực tiếp lên một future dùng chung mà không suy xét.

### 14.1. Hoàn tất future không buộc I/O nền tự dừng

Một HTTP request hoặc tác vụ chặn đã gửi tới executor có thể **vẫn chạy** ngay cả khi future đại diện bị timeout. `CompletableFuture.cancel(true)` chỉ chuyển future sang trạng thái hủy; tham số `mayInterruptIfRunning` không có tác dụng điều khiển interrupt đối với implementation `CompletableFuture` theo hợp đồng JDK.

Vì vậy cần phân biệt:

```text
Future đã timeout/cancel?   Có thể là có.
Tác vụ I/O thực sự dừng?    Chưa chắc.
Kết nối/file/transaction giải phóng? Cần chính sách riêng.
Tác vụ có side effect đã chạy?        Có thể vẫn xảy ra.
```

Ở ứng dụng production, cấu hình **timeout ngay trên HTTP/database client**, cơ chế hủy của client, giới hạn số tác vụ và cleanup tài nguyên mới giúp kiểm soát vòng đời thực. Timeout ở tầng future chủ yếu bảo vệ **thời gian chờ kết quả của pipeline**.

### 14.2. Khi nào dùng `completeOnTimeout` là nguy hiểm?

Nếu đang tra cứu **khóa ký, quyền truy cập, giá thanh toán hoặc tồn kho**, tự trả một giá trị mặc định khi nguồn chưa đáp ứng có thể sai nghiêm trọng. Một kết quả chậm không đồng nghĩa dữ liệu không tồn tại. Chỉ dùng fallback khi **nghiệp vụ cho phép** và có cách phân biệt/ghi nhận chế độ suy giảm dịch vụ.

## 15. Đồng thời, song song và bất đồng bộ: ba từ không đồng nghĩa

| Khái niệm | Trọng tâm | Ví dụ với `CompletableFuture` |
| --- | --- | --- |
| **Asynchrony** — bất đồng bộ | Người gọi không cần đứng chờ kết quả ngay tại thời điểm khởi động | `supplyAsync` trả một future để xử lý về sau |
| **Concurrency** — đồng thời | Nhiều công việc đang được tổ chức/tiến triển trong cùng khoảng thời gian | Hai tác vụ độc lập có thể xen kẽ khi chờ I/O |
| **Parallelism** — song song | Nhiều phép tính thực sự được thực thi cùng lúc trên tài nguyên tính toán khác nhau | Hai worker chạy CPU-bound trên các lõi khi môi trường cho phép |

Ví dụ:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> loadA());

CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> loadB());

CompletableFuture<String> combined =
    a.thenCombine(b, (x, y) -> x + "-" + y);
```

Đây là **sơ đồ trong ngữ cảnh**; `loadA` và `loadB` là hàm do ứng dụng định nghĩa. Hai future được khởi động độc lập, nên chúng **có khả năng chồng lấp**, nhưng việc chúng thực sự chạy song song còn phụ thuộc executor, số core và blocking behavior.

### 15.1. Không suy đoán thời gian chỉ từ sơ đồ

Về mặt ý tưởng, với hai công việc độc lập có thời gian \(t_A\) và \(t_B\):

\[
\text{thời gian tuần tự gần đúng} \approx t_A+t_B,
\]

\[
\text{thời gian có thể chồng lấp} \gtrsim \max(t_A,t_B)
\]

khi bỏ qua hoặc tính riêng overhead, contention và độ trễ scheduler. Công thức **không phải một cam kết về số mili-giây**, vì các công việc chia sẻ CPU, mạng, database, thread pool và các giới hạn khác. Với workload nhỏ, orchestration song song có thể **chậm hơn** trình tự đơn giản.

### 15.2. Future là mô hình điều phối, không phải bằng chứng không chặn

`CompletableFuture.supplyAsync(() -> blockingJdbcQuery())` vẫn dùng một thread để chờ I/O trong khi query đang chặn. Nếu có hàng nghìn request đồng thời mà chỉ dùng một pool nhỏ, hệ thống có thể bị **saturation hoặc queueing**. Cần:

- Bounded concurrency phù hợp với database connection pool.
- Timeout ở I/O client, backpressure và giới hạn hàng đợi.
- Phân tách CPU-bound với blocking I/O nếu workload và vận hành yêu cầu.
- Quan sát số task đang chạy, độ dài queue, lỗi và tail latency.

Không tự gán một giá trị “tối ưu” như `Runtime.getRuntime().availableProcessors()` cho mọi tình huống I/O; cấu hình tốt phải dựa vào hệ thống cụ thể và benchmark.

## 16. Mutable state và callback: lỗi có thể xuất hiện dù code rất ngắn

`thenApply`, `thenCompose` và `thenCombine` nhận các callback giống những giao diện hàm quen thuộc. Nhưng kiểu `Function`/`BiFunction` **không ép callback thuần khiết**.

### 16.1. Phản mẫu: hai callback cùng sửa `ArrayList` dùng chung

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;

List<String> shared = new ArrayList<>();

CompletableFuture<Void> a =
    CompletableFuture.runAsync(() -> shared.add("A"));
CompletableFuture<Void> b =
    CompletableFuture.runAsync(() -> shared.add("B"));

CompletableFuture<Void> both =
    CompletableFuture.allOf(a, b);
```

Đây là **sơ đồ phản mẫu** trong ngữ cảnh. `ArrayList` không thread-safe khi các task cùng gọi `add`; kết quả có thể mất phần tử hoặc có lỗi. Chỉ gọi `allOf` sau đó **không retroactively làm các cập nhật vào list an toàn**.

### 16.2. Tạo giá trị riêng, kết hợp khi cả hai xong

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;

CompletableFuture<List<String>> a =
    CompletableFuture.supplyAsync(() -> List.of("A"));

CompletableFuture<List<String>> b =
    CompletableFuture.supplyAsync(() -> List.of("B"));

CompletableFuture<List<String>> joined =
    a.thenCombine(b, (left, right) -> {
        java.util.ArrayList<String> result =
            new java.util.ArrayList<>(left);
        result.addAll(right);
        return List.copyOf(result);
    });
```

Mỗi tác vụ trả một **giá trị riêng**, không cập nhật chung một accumulator. Callback kết hợp tạo một danh sách mới. Kết quả `List.copyOf` không cho sửa qua API danh sách và các phần tử `String` bất biến.

**Nhưng cần hiểu đúng:** tạo mutable `ArrayList` **cục bộ trong callback** không vi phạm mục tiêu tránh mutable shared state. Mutation có thể là chi tiết triển khai nội bộ của một hàm, miễn là không làm lộ alias mutable và vẫn cho hành vi thuần theo đầu vào.

### 16.3. Snapshot và thứ tự quan sát

Nếu một callback đọc dữ liệu mutable đang thay đổi ngoài pipeline, cùng một giá trị đầu vào có thể tạo các kết quả khác nhau theo lịch thread. Để dễ suy luận và kiểm thử:

1. Lấy snapshot dữ liệu trước khi khởi động các giai đoạn nếu thích hợp.
2. Dùng các record/value object có invariant và thành phần bất biến.
3. Chỉ chia sẻ đối tượng mutable khi có contract đồng bộ, quyền sở hữu và thứ tự rõ.
4. Không tự giả định một field `final` làm các đối tượng phía sau tham chiếu trở thành thread-safe.
5. Đặt side effect ghi I/O ở lớp điều phối, không giấu trong mapper có tên “normalize”.

## 17. Ví dụ tổng hợp Java 17: tác vụ độc lập và tác vụ phụ thuộc trong một graph

Một chức năng báo giá cần:

1. Đọc khách hàng theo `customerId`.
2. Đọc sản phẩm theo `sku`.
3. Khi có **cả khách hàng và sản phẩm**, tính phí vận chuyển từ **vùng giao hàng và SKU**.
4. Tạo một biên nhận/bảng báo giá thuần từ dữ liệu đã có.

Đồ thị:

```text
    customerId                       sku
        |                             |
        v                             v
   loadCustomer()               loadProduct()
        |                             |
   Future<Customer>             Future<Product>
        |                             |
        +------------+----------------+
                     |
                thenCombine
                     |
               CheckoutInput
                     |
                     v
          shippingFee(customer, product)
                     |
             CompletableFuture<Long>
                     |
                 thenCompose
                     |
                thenApply
                     |
                     v
             CompletableFuture<Receipt>
```

**Quan hệ cần nhấn mạnh:** việc đọc khách hàng và sản phẩm độc lập nên được **khởi động cùng lúc**; phí vận chuyển phụ thuộc vào cả hai giá trị nên **không được khởi động bằng tham số giả** trước khi biết chúng.

### 17.1. Mã nguồn hoàn chỉnh

Tạo file `FutureCheckoutDemo.java` trên Java 17:

```java
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FutureCheckoutDemo {

    record Customer(String id, String region) {
        Customer {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(region, "region");
        }
    }

    record Product(String sku, long cents) {
        Product {
            Objects.requireNonNull(sku, "sku");
            if (cents < 0) {
                throw new IllegalArgumentException("Negative price");
            }
        }
    }

    record CheckoutInput(Customer customer, Product product) {
        CheckoutInput {
            Objects.requireNonNull(customer, "customer");
            Objects.requireNonNull(product, "product");
        }
    }

    record Receipt(
        String customerId,
        String sku,
        long productCents,
        long shippingCents,
        long totalCents
    ) {}

    interface Gateway {
        CompletableFuture<Customer> loadCustomer(String id);
        CompletableFuture<Product> loadProduct(String sku);
        CompletableFuture<Long> shippingFee(CheckoutInput input);
    }

    static final class InMemoryGateway implements Gateway {
        private final ExecutorService executor;

        InMemoryGateway(ExecutorService executor) {
            this.executor = Objects.requireNonNull(executor);
        }

        @Override
        public CompletableFuture<Customer> loadCustomer(String id) {
            return CompletableFuture.supplyAsync(
                () -> new Customer(id, "VN-HCM"),
                executor
            );
        }

        @Override
        public CompletableFuture<Product> loadProduct(String sku) {
            return CompletableFuture.supplyAsync(
                () -> new Product(sku, 4_000L),
                executor
            );
        }

        @Override
        public CompletableFuture<Long> shippingFee(CheckoutInput input) {
            return CompletableFuture.supplyAsync(
                () -> input.customer().region().equals("VN-HCM")
                    ? 1_500L : 2_500L,
                executor
            );
        }
    }

    static final class CheckoutFlow {
        private final Gateway gateway;

        CheckoutFlow(Gateway gateway) {
            this.gateway = Objects.requireNonNull(gateway);
        }

        // Pure core: dữ liệu đã có, không gọi Gateway hay đọc Clock.
        static Receipt makeReceipt(CheckoutInput input, long shipping) {
            if (shipping < 0) {
                throw new IllegalArgumentException(
                    "Negative shipping fee"
                );
            }

            long price = input.product().cents();
            return new Receipt(
                input.customer().id(),
                input.product().sku(),
                price,
                shipping,
                Math.addExact(price, shipping)
            );
        }

        // Imperative shell: lắp graph tác vụ, không join từng bước.
        CompletableFuture<Receipt> quote(
            String customerId,
            String sku
        ) {
            CompletableFuture<Customer> customer =
                gateway.loadCustomer(customerId);

            CompletableFuture<Product> product =
                gateway.loadProduct(sku);

            return customer
                .thenCombine(product, CheckoutInput::new)
                .thenCompose(input ->
                    gateway.shippingFee(input)
                        .thenApply(fee -> makeReceipt(input, fee))
                );
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        try {
            Gateway gateway = new InMemoryGateway(executor);
            CheckoutFlow flow = new CheckoutFlow(gateway);

            CompletableFuture<Receipt> result =
                flow.quote("U-1", "BOOK");

            // main được phép chờ ở ranh giới demo/test.
            Receipt receipt = result.join();

            System.out.println(receipt);
            // Receipt[customerId=U-1, sku=BOOK,
            // productCents=4000, shippingCents=1500, totalCents=5500]
        } catch (CompletionException exception) {
            System.err.println(
                "Async operation failed: " + exception.getCause()
            );
        } finally {
            executor.shutdown();
        }
    }
}
```

Ví dụ **không truy cập database/network thật**: `InMemoryGateway` tạo giá trị xác định để tập trung vào cách hợp thành. Một gateway production có thể gọi dịch vụ bên ngoài nhưng phải công bố đúng hợp đồng lỗi, timeout và quản lý executor/client.

### 17.2. Đọc các kiểu ở từng điểm

| Biểu thức | Kiểu | Vì sao? |
| --- | --- | --- |
| `gateway.loadCustomer(...)` | `CompletableFuture<Customer>` | Chưa cần chờ dữ liệu khách |
| `gateway.loadProduct(...)` | `CompletableFuture<Product>` | Độc lập với khách |
| `customer.thenCombine(product, CheckoutInput::new)` | `CompletableFuture<CheckoutInput>` | Có đủ hai giá trị trước khi dựng input |
| `gateway.shippingFee(input)` | `CompletableFuture<Long>` | Phí cần input đã kết hợp |
| `feeFuture.thenApply(fee -> makeReceipt(input,fee))` | `CompletableFuture<Receipt>` | Tạo giá trị kết quả mới |
| `combined.thenCompose(...)` | `CompletableFuture<Receipt>` | Nối future phí, không lồng future |

Nếu thay `thenCompose` bằng `thenApply` tại bước tính phí, kiểu kết quả trở thành **`CompletableFuture<CompletableFuture<Receipt>>`**. Compiler có thể nhận kiểu lồng ấy, nhưng API bên ngoài sẽ khó sử dụng và không đại diện trực tiếp cho việc **phí và biên nhận đã hoàn tất**.

### 17.3. Vì sao `CheckoutFlow` là shell còn `makeReceipt` là core?

`CheckoutFlow.quote` **khởi động và phối hợp** tác vụ qua `Gateway`; số lời gọi và thời điểm hoàn tất phụ thuộc nguồn bên ngoài. `makeReceipt` chỉ nhận `CheckoutInput` và `shipping` đã biết, kiểm tra miền và tạo `Receipt` bằng `Math.addExact`. Với dữ liệu đầu vào bất biến, đây là một phép biến đổi xác định, dễ unit test không cần thread hoặc future.

**Điều kiện để ghi nhận thành công:** ví dụ này chỉ **tạo báo giá**, không đặt hàng hay thực hiện giao dịch thanh toán. Nếu bước cuối phải lưu đơn hoặc gửi email, hãy đưa hiệu ứng ấy vào cổng riêng ở shell, xử lý lỗi/idempotency; không đổi nhãn của `Receipt` thành “đã thanh toán” chỉ vì pipeline tính xong.

### 17.4. Nếu một nguồn thất bại?

Nếu `loadProduct` hoàn tất ngoại lệ, stage `thenCombine` không gọi `CheckoutInput::new`, nên nhánh `shippingFee` không được tạo theo đường thành công. **Nhưng `loadCustomer` đã khởi động có thể vẫn tiếp tục chạy**: `thenCombine` không tự hủy các future còn lại khi một nguồn thất bại. Nếu nguồn có I/O đắt, chính sách hủy/timeout cần được thiết kế ở gateway hoặc lớp điều phối.

## 18. Thiết kế lỗi trong thực tế: thiếu dữ liệu và thất bại hệ thống

`CompletableFuture<T>` diễn đạt **thời điểm và kết quả/lỗi của một phép tính**, không tự diễn đạt “truy vấn thành công nhưng không tìm thấy”. Với lookup có thể không có kết quả, kiểu trả về đôi khi nên là:

```java
java.util.concurrent.CompletableFuture<
    java.util.Optional<Customer>
> lookupCustomer(String customerId);
```

Giả sử contract:

- Future hoàn tất bình thường với `Optional.of(customer)`: truy vấn thành công, **có dữ liệu**.
- Future hoàn tất bình thường với `Optional.empty()`: truy vấn thành công, **không tìm thấy**.
- Future hoàn tất ngoại lệ: **truy vấn thất bại** (timeout, lỗi kết nối, lỗi dữ liệu...), không thể kết luận có hay không có khách hàng.

### 18.1. Nhánh fallback chỉ khi Optional rỗng

```java
import java.util.Optional;
import java.util.concurrent.CompletableFuture;

class AsyncFallback {
    static CompletableFuture<Optional<String>> primary() {
        return CompletableFuture.completedFuture(Optional.empty());
    }

    static CompletableFuture<Optional<String>> backup() {
        return CompletableFuture.completedFuture(
            Optional.of("fallback")
        );
    }

    static CompletableFuture<Optional<String>> resolve() {
        return primary().thenCompose(found ->
            found.isPresent()
                ? CompletableFuture.completedFuture(found)
                : backup()
        );
    }
}
```

Lưu ý: đây là một **phép phụ thuộc**. `backup()` chỉ được gọi khi `primary()` hoàn tất **bình thường với empty**. Nếu primary hoàn tất ngoại lệ, callback không chạy và lỗi được truyền tiếp, trừ khi ứng dụng có chính sách phục hồi lỗi được định nghĩa riêng.

### 18.2. Đừng dùng `exceptionally(error -> Optional.empty())` một cách mặc định

```java
// Phản mẫu nếu lỗi hạ tầng không đồng nghĩa dữ liệu không tồn tại:
// CompletableFuture<Optional<Customer>> hiddenError =
//     gateway.lookupCustomer(id)
//         .exceptionally(error -> Optional.empty());
```

Đây là cách biến “không biết do nguồn lỗi” thành “đã kiểm tra và không thấy”, có thể khiến hệ thống cấp quyền sai, lấy giá cũ hoặc ghi dữ liệu thay thế. Nếu chính sách *degraded mode* thực sự cho phép fallback sau một nhóm lỗi tạm thời, hãy **phân loại rõ lỗi** và báo rằng dữ liệu có thể cũ.

### 18.3. Kết hợp nhiều lỗi: `allOf` không tự tích lũy mọi nguyên nhân

Nếu A và B cùng thất bại, `allOf(A,B)` sẽ hoàn tất ngoại lệ, nhưng API này **không tự tạo một cấu trúc kết quả chứa mọi lỗi của mọi future** để hiển thị biểu mẫu. Muốn thu thập từng lỗi:

1. Định nghĩa một kiểu giá trị `Result<T>` với `Success`/`Failure`.
2. Dùng `handle` trên **từng future** để chuyển hoàn tất thành công/lỗi sang một **Result hoàn tất bình thường**.
3. Dùng `allOf` hoặc `sequence` để thu gom `List<Result<T>>`.
4. Phân loại lỗi theo từng task, không nuốt stack trace của lỗi nghiêm trọng.

Ví dụ tối giản:

```java
import java.util.concurrent.CompletableFuture;

sealed interface Outcome<T>
    permits Outcome.Success, Outcome.Failure {
    record Success<T>(T value) implements Outcome<T> {}
    record Failure<T>(Throwable cause) implements Outcome<T> {}
}

class ObserveOutcomes {
    static <T> CompletableFuture<Outcome<T>> asOutcome(
        CompletableFuture<T> source
    ) {
        return source.handle((value, error) ->
            error == null
                ? new Outcome.Success<T>(value)
                : new Outcome.Failure<T>(error)
        );
    }
}
```

Trong domain thực tế, có thể tách **lỗi dữ liệu dự kiến** khỏi **bug/thiếu tài nguyên** và chỉ biến những lỗi đã được phép xử lý thành giá trị, tránh biến mọi Throwable thành lỗi nghiệp vụ bình thường. Mẫu trên dùng `Throwable` để diễn đạt nguyên lý thu thập thông tin, không phải một chính sách bắt mọi lỗi rồi bỏ qua.

## 19. Kiểm thử bất đồng bộ không dựa vào `Thread.sleep`

Kiểm thử chỉ ngủ `100ms` rồi hy vọng một future hoàn tất sẽ **flaky**: máy chạy chậm, scheduler bị tải hoặc CI dùng môi trường khác khiến kết quả thay đổi. Với logic hợp thành, ta có thể tự tạo `CompletableFuture` **chưa hoàn tất** và điều khiển thứ tự bằng `complete`, `completeExceptionally`.

### 19.1. Test `thenApply` chỉ chạy khi có dữ liệu

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class ApplyGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        AtomicInteger calls = new AtomicInteger();

        CompletableFuture<Integer> doubled =
            source.thenApply(value -> {
                calls.incrementAndGet();
                return value * 2;
            });

        if (calls.get() != 0 || doubled.isDone()) {
            throw new AssertionError("Callback ran too early");
        }

        source.complete(21);

        if (doubled.join() != 42 || calls.get() != 1) {
            throw new AssertionError("Wrong mapped result");
        }
    }
}
```

Callback sử dụng counter chỉ để **quan sát trong test**; code nghiệp vụ nên dùng phép tính thuần khiết nếu có thể.

### 19.2. Test `thenCompose` nối đúng hai giai đoạn

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

class ComposeGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> userId = new CompletableFuture<>();
        CompletableFuture<String> details = new CompletableFuture<>();
        AtomicInteger started = new AtomicInteger();

        CompletableFuture<String> result =
            userId.thenCompose(id -> {
                started.incrementAndGet();
                return details;
            });

        if (started.get() != 0) {
            throw new AssertionError("Dependent lookup started too early");
        }

        userId.complete(7);
        if (started.get() != 1 || result.isDone()) {
            throw new AssertionError("Should wait for dependent future");
        }

        details.complete("details-7");
        if (!"details-7".equals(result.join())) {
            throw new AssertionError("Wrong composition result");
        }
    }
}
```

Test này chứng minh hai điều: callback tạo future con **chỉ được gọi sau giá trị nguồn**, và future cuối **chờ future con**. Không cần thread pool hay sleep để kiểm tra luật đó.

### 19.3. Test `thenCombine` đợi đủ hai nguồn

```java
import java.util.concurrent.CompletableFuture;

class CombineGateTest {
    public static void main(String[] args) {
        CompletableFuture<String> name = new CompletableFuture<>();
        CompletableFuture<Integer> count = new CompletableFuture<>();

        CompletableFuture<String> result =
            name.thenCombine(
                count,
                (n, c) -> n + ":" + c
            );

        name.complete("A");
        if (result.isDone()) {
            throw new AssertionError("Must wait for count");
        }

        count.complete(3);
        if (!"A:3".equals(result.join())) {
            throw new AssertionError("Wrong combined value");
        }
    }
}
```

**Chú ý:** việc test lần lượt `complete` không chứng minh hai task thực sự chạy song song. Nó chứng minh **quan hệ phụ thuộc trong graph**. Hiệu năng và khả năng chạy chồng lấp cần benchmark/telemetry trong môi trường phù hợp.

### 19.4. Test nhánh lỗi và callback không chạy

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicBoolean;

class FailureGateTest {
    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        AtomicBoolean called = new AtomicBoolean(false);

        CompletableFuture<Integer> mapped =
            source.thenApply(value -> {
                called.set(true);
                return value + 1;
            });

        source.completeExceptionally(
            new IllegalStateException("service offline")
        );

        if (called.get()) {
            throw new AssertionError("Mapper must not run on failure");
        }

        try {
            mapped.join();
            throw new AssertionError("Expected failure");
        } catch (CompletionException expected) {
            if (!(expected.getCause() instanceof IllegalStateException)) {
                throw new AssertionError("Unexpected failure", expected);
            }
        }
    }
}
```

### 19.5. Ma trận test nên có

| Tình huống | Điều cần khẳng định |
| --- | --- |
| Stage nguồn đã thành công | `thenApply` biến đúng giá trị |
| Stage nguồn chưa hoàn tất | Callback thành công chưa được gọi |
| Stage nguồn thất bại | `thenApply`/`thenCompose` không chạy đường thành công |
| Tác vụ con trong `thenCompose` còn chờ | Future kết quả chưa hoàn tất |
| Một nguồn của `thenCombine` chưa xong | Callback kết hợp chưa chạy |
| Cả hai nguồn của `thenCombine` thành công | Kết quả kết hợp đúng |
| Một nguồn của `thenCombine` thất bại | Không tạo kết quả thành công giả |
| `allOf` với danh sách rỗng | Hoàn tất bình thường |
| `allOf` với nhiều task | Thu đúng thứ tự theo danh sách task nếu helper chọn như vậy |
| Callback tự ném ngoại lệ | Future phụ thuộc hoàn tất ngoại lệ với nguyên nhân đúng |
| Timeout | Báo timeout theo hợp đồng; không suy ra underlying task đã dừng |
| Hủy tác vụ | Future chuyển trạng thái phù hợp; chính sách tài nguyên riêng |
| Nguồn đã hoàn tất trước khi gắn callback | Giá trị đúng, không giả định callback chạy thread nào |
| Executor bị shutdown/quá tải | Lỗi scheduling được phân loại; không mất kết quả im lặng |
| Thực thi với mutable shared state | Có bảo vệ đồng thời hoặc thiết kế không chia sẻ mutation |

Với kiểm thử chính sách timeout, nên tiêm clock/scheduler hoặc dùng công cụ test hỗ trợ thời gian ảo khi có thể. Không dùng `Thread.sleep` như một phép chứng minh tính đúng về thời gian của hệ thống phân tán.

## 20. Liên hệ Functor, Monad và Applicative: tương đồng có giới hạn

Trong lập trình hàm, một số hình dạng quen thuộc xuất hiện:

| Mô hình | Phép toán Java | Diễn giải |
| --- | --- | --- |
| **Map/Functor** | `future.thenApply(f)` | Biến đổi giá trị được bọc trong ngữ cảnh async |
| **Bind/flatMap/Monad-like** | `future.thenCompose(f)` | Nối bước có thể tạo ngữ cảnh async mới từ giá trị cũ |
| **Kết hợp độc lập/Applicative-like** | `futureA.thenCombine(futureB, combine)` | Dùng hai kết quả không đòi một nguồn quyết định khởi động nguồn kia |
| **Sequence/traverse** | `allOf(...).thenApply(...)` | Thu gom nhiều kết quả khi mọi tác vụ thành công |

Nếu bỏ qua timing/side effect, cách đọc gần với:

\[
\mathrm{map}\;f : F(A)\to F(B),
\]

\[
\mathrm{bind}\;f : F(A)\to (A\to F(B))\to F(B).
\]

Nhưng Java `CompletableFuture` chứa những chi tiết **không thuần toán học**: task có thể được khởi động háo hức khi gọi API, callback chạy ở những thread khác nhau, ngoại lệ có nguyên nhân, và cancellation/timeout có side effect. Vì vậy:

- Không suy rằng mọi luật thay thế biểu thức của pure functions vẫn giữ nguyên **thời điểm I/O**, thread hoặc số lần request.
- Không suy rằng **hình dạng Applicative-like** tự làm nhiều tác vụ chạy song song; việc khởi động và executor mới quyết định khả năng chồng lấp.
- Không suy rằng `thenCompose` luôn là “chạy tuần tự mọi thứ”: chỉ **phần phụ thuộc dữ liệu** bị buộc chạy sau, còn các task độc lập khác vẫn có thể tiến triển đồng thời.
- Giữ hàm biến đổi **thuần khiết** và input **bất biến** khi có thể để các phép suy luận và tái cấu trúc có ý nghĩa hơn.

### 20.1. Luật hợp thành dưới góc nhìn kết quả

Với các hàm thuần khiết `f: A→B` và `g: B→C`, ta mong:

```java
future.thenApply(f).thenApply(g);
future.thenApply(f.andThen(g));
```

cho **cùng kết quả giá trị** trên đường thành công. Tuy nhiên, chúng vẫn có thể khác nhau ở số stage, lịch callback, nơi ném ngoại lệ và thời điểm quan sát side effect nếu `f`/`g` không thuần. Do đó so sánh **giá trị cuối** và so sánh **toàn bộ dấu vết thực thi** là hai yêu cầu khác nhau.

### 20.2. Độc lập ở mức kiểu chưa đủ để chạy song song

`thenCombine` nhận hai future không có tham số phụ thuộc vào nhau ở **callback kết hợp**, nhưng nếu code tạo `futureB` bên trong callback của `futureA`, thì graph đã có dependency. Quy tắc thiết kế nên xuất phát từ **dữ liệu cần thiết để bắt đầu mỗi công việc**, không từ tên phương thức.

## 21. Các ngộ nhận và phản mẫu thường gặp

| Ngộ nhận hoặc phản mẫu | Cách hiểu đúng |
| --- | --- |
| “`CompletableFuture<T>` chính là `T`.” | Future là ngữ cảnh cho một kết quả hoặc lỗi sẽ được hoàn tất, không phải giá trị đã có. |
| “`thenApply` tự khởi động thread mới.” | Non-async continuation có thể chạy trên thread hoàn tất hoặc thread đang gắn callback; không cam kết thread riêng. |
| “`thenApplyAsync` chắc chắn tạo một thread riêng cho từng callback.” | Nó gửi công việc cho executor, có thể tái sử dụng worker và giới hạn concurrency. |
| “`thenCompose` chỉ là cú pháp khác của `thenApply`.” | `thenCompose` nối hàm trả CompletionStage, tránh future lồng nhau. |
| “`thenCompose` làm tất cả tác vụ trong ứng dụng tuần tự.” | Nó chỉ áp đặt quan hệ phụ thuộc cho stage con; task độc lập khác vẫn có thể chạy chồng lấp. |
| “Dùng `join` trong `thenApply` tương đương `thenCompose`.” | `join` có thể chặn worker, tạo contention hoặc deadlock; `thenCompose` nối completion không cần chặn. |
| “`thenCombine` làm hai nguồn tự động chạy song song.” | Chỉ kết hợp kết quả của hai future; nguồn phải được khởi động và tài nguyên phải cho phép tiến triển đồng thời. |
| “Hai future không truyền dữ liệu cho nhau thì an toàn chạy đồng thời.” | Chúng vẫn có thể cùng sửa database, file hoặc collection mutable, gây xung đột hiệu ứng. |
| “`thenCombine` chạy callback khi một nguồn đã xong.” | Cần **cả hai** hoàn tất bình thường. |
| “`allOf` trả `List<T>`.” | Nó trả `CompletableFuture<Void>`; cần thu gom các future thành phần sau khi tất cả thành công. |
| “Sau `allOf` phải `join` từng future để chờ.” | Khi `allOf` thành công, các future thành phần đã hoàn tất; `join` chỉ lấy kết quả đã sẵn sàng. |
| “`anyOf` luôn lấy nguồn thành công nhanh nhất.” | Nguồn hoàn tất đầu tiên có thể là lỗi; `anyOf` có thể hoàn tất ngoại lệ. |
| “`applyToEither` tự coi `Optional.empty()` là lỗi.” | Empty vẫn là một giá trị hoàn tất bình thường của future chứa Optional. |
| “Stage nguồn thất bại thì `thenApply` vẫn gọi mapper với `null`.” | Mapper đường thành công không được chạy; lỗi được chuyển đến stage phụ thuộc. |
| “`exceptionally` phù hợp để thay mọi lỗi bằng giá trị mặc định.” | Chỉ phục hồi khi nghiệp vụ cho phép; không che lỗi quyền, tiền hoặc dữ liệu sai. |
| “`whenComplete` là phép biến đổi kết quả giống `handle`.” | Chủ yếu quan sát, không phải kênh phục hồi hoặc mapping kết quả. |
| “`orTimeout` đóng HTTP connection ngay khi hết hạn.” | Nó hoàn tất future với lỗi timeout, không tự dừng I/O bên dưới. |
| “`cancel(true)` bảo đảm interrupt task do `supplyAsync` khởi động.” | Theo `CompletableFuture`, `mayInterruptIfRunning` không có hiệu lực điều khiển interrupt. |
| “`supplyAsync(blockingIo)` là non-blocking I/O.” | Thread gọi có thể không chờ, nhưng worker trong pool vẫn bị chặn bởi I/O blocking. |
| “Bất đồng bộ luôn nhanh hơn code tuần tự.” | Scheduling, contention, queueing và chi phí thực thi có thể làm chậm; cần đo trên workload thật. |
| “Thread-safe accumulator là đủ để task có pure function.” | Cập nhật atomically vẫn là hiệu ứng và có thể phụ thuộc lịch thực thi. |
| “Một record với field `final` làm mọi dữ liệu lồng nhau bất biến sâu.” | Nếu component chứa List/đối tượng mutable, cần defensive copy và hợp đồng quyền sở hữu. |
| “Test bằng `Thread.sleep` ổn định trên CI.” | Chênh lệch scheduling khiến test flaky; dùng future do test điều khiển. |
| “Future hoàn tất ngoại lệ có nghĩa task chưa từng tạo side effect.” | Hiệu ứng trước khi lỗi có thể đã xảy ra; cần idempotency/transaction ở hạ tầng. |

## 22. Bài tập thực hành có lời giải

### Bài 1 — nhận diện kiểu sau `thenApply`

Cho:

```java
CompletableFuture<String> source =
    CompletableFuture.completedFuture("functional");

var result = source.thenApply(String::length);
```

**Câu hỏi:** `result` có kiểu gì? `join()` trả gì?

**Đáp án:** `CompletableFuture<Integer>` và `result.join() == 10`. `thenApply` áp dụng hàm `String → Integer` khi nguồn hoàn tất bình thường.

### Bài 2 — future lồng nhau

```java
CompletableFuture<Integer> first =
    CompletableFuture.completedFuture(7);

CompletableFuture<CompletableFuture<String>> nested =
    first.thenApply(n ->
        CompletableFuture.completedFuture("id-" + n)
    );
```

**Yêu cầu:** viết lại để kết quả là `CompletableFuture<String>`, không gọi `join` trong callback.

**Đáp án:**

```java
CompletableFuture<String> flat =
    first.thenCompose(n ->
        CompletableFuture.completedFuture("id-" + n)
    );
```

Khi callback trả một Future mới, `thenCompose` nối stage và tránh một tầng lồng không cần thiết.

### Bài 3 — công việc nào có thể bắt đầu độc lập?

Một báo cáo cần:

1. Đọc danh sách sản phẩm từ hệ thống A theo `categoryId`.
2. Đọc tỷ giá từ hệ thống B theo `currencyCode`.
3. Chuyển giá sản phẩm bằng tỷ giá.

**Đáp án:** (1) và (2) độc lập nếu `categoryId` và `currencyCode` đã biết từ đầu; khởi động cả hai và dùng `thenCombine` với phép tính chuyển giá. Bước (3) phụ thuộc vào cả sản phẩm và tỷ giá, nên thực hiện **sau điểm kết hợp**. Điều này giả định kết quả tỷ giá có cùng thời điểm/phiên bản phù hợp theo chính sách tài chính; chạy đồng thời không tự bảo đảm snapshot nhất quán.

### Bài 4 — sửa cách tạo phụ thuộc nhân tạo

```java
// Không cần chờ A mới có thể bắt đầu B:
// CompletableFuture<B> b =
//     loadA().thenCompose(a -> loadB());
```

**Yêu cầu:** mô tả cách viết để A và B có thể tiến triển đồng thời.

**Đáp án gợi ý:**

```java
// Các hàm và kiểu được định nghĩa trong ứng dụng:
CompletableFuture<A> a = loadA();
CompletableFuture<B> b = loadB();
CompletableFuture<R> combined =
    a.thenCombine(b, this::makeResult);
```

Ở đây `loadA` và `loadB` phải thật sự không có phụ thuộc dữ liệu/hiệu ứng xung đột với nhau. `thenCombine` chỉ phối hợp, không khởi động task thay các hàm load.

### Bài 5 — thứ tự hoàn tất không phải thứ tự thu gom

Cho `List<CompletableFuture<Integer>>` gồm ba future theo vị trí A, B, C. B hoàn tất trước, rồi C, cuối cùng A. Nếu dùng `allOf` và sau đó duyệt danh sách task theo A, B, C để `join()`, kết quả có thứ tự nào?

**Đáp án:** thứ tự **A, B, C theo danh sách task**, không theo thời điểm hoàn tất. `allOf` không tự thu kết quả và không sắp xếp chúng.

### Bài 6 — vì sao `join` không nên nằm trong callback phụ thuộc?

```java
// Phản mẫu:
// var result = findUser(id)
//     .thenApply(user -> findOrders(user.id()).join());
```

**Đáp án:** callback có thể chặn worker trong lúc `findOrders` chờ hoàn tất, tạo contention hoặc deadlock nếu cùng executor bị bão hòa. Dùng `thenCompose(user -> findOrders(user.id()))` để nối completion mà không chặn thread cho một stage con.

### Bài 7 — `thenCombine` với hai giá trị có kiểu

```java
CompletableFuture<String> name =
    CompletableFuture.completedFuture("An");

CompletableFuture<Integer> age =
    CompletableFuture.completedFuture(20);
```

Hãy tạo `CompletableFuture<String>` chứa `"An (20)"`.

**Đáp án:**

```java
CompletableFuture<String> label =
    name.thenCombine(
        age,
        (n, a) -> n + " (" + a + ")"
    );

System.out.println(label.join()); // An (20)
```

### Bài 8 — lỗi ở nguồn làm gì với mapper?

```java
CompletableFuture<Integer> failed =
    CompletableFuture.failedFuture(
        new IllegalStateException("offline")
    );

var next = failed.thenApply(n -> n * 2);
```

**Đáp án:** mapper `n -> n * 2` không được gọi trên đường thành công, `next` hoàn tất ngoại lệ. Bên gọi `next.join()` thường nhận `CompletionException` chứa nguyên nhân `IllegalStateException`, không nhận `0`.

### Bài 9 — chọn API xử lý lỗi

Bạn muốn:

1. Trả `"cached"` nếu nguồn thất bại và cache được phép dùng.
2. Chuyển cả kết quả thành công lẫn lỗi sang một record trạng thái.
3. Ghi log kết quả nhưng không chủ đích thay đổi kết quả.

**Đáp án:** (1) `exceptionally`; (2) `handle`; (3) `whenComplete`. Nếu fallback (1) cần chạy **một tác vụ async khác**, cân nhắc `exceptionallyCompose`. Mọi lựa chọn phải giữ đúng chính sách lỗi miền.

### Bài 10 — `anyOf` khi một nguồn lỗi

Nguồn A thất bại rất nhanh, nguồn B thành công chậm hơn. `CompletableFuture.anyOf(A,B)` có phải luôn trả giá trị B không?

**Đáp án:** không. `anyOf` hoàn tất theo **future đầu tiên hoàn tất**, kể cả khi đó là ngoại lệ. Nó không tự bỏ lỗi để đợi một kết quả thành công khác; muốn chính sách “thành công đầu tiên” phải thiết kế riêng.

### Bài 11 — sự khác nhau giữa timeout và cancellation

Gọi `future.orTimeout(100, TimeUnit.MILLISECONDS)` trên future đang đại diện một HTTP request chậm. Sau 100ms, có chắc HTTP request bị ngắt không?

**Đáp án:** không. `orTimeout` thay đổi trạng thái hoàn tất của future nếu chưa xong; nó không tự yêu cầu client đóng request hoặc hủy I/O bên dưới. Cần timeout/hủy ở HTTP client và cleanup tài nguyên đúng hợp đồng.

### Bài 12 — sửa race condition

```java
List<String> shared = new ArrayList<>();

CompletableFuture<Void> a =
    CompletableFuture.runAsync(() -> shared.add("A"));

CompletableFuture<Void> b =
    CompletableFuture.runAsync(() -> shared.add("B"));
```

**Câu hỏi:** có thể đổi sang mô hình nào để không cần chia sẻ danh sách mutable?

**Đáp án:** mỗi future tạo danh sách riêng hoặc một giá trị `String`, sau đó `thenCombine` tạo danh sách mới:

```java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> "A");
CompletableFuture<String> b =
    CompletableFuture.supplyAsync(() -> "B");

CompletableFuture<List<String>> result =
    a.thenCombine(b, List::of);
```

Lưu ý các khai báo `a` và `b` ở lời giải là **phiên bản thay thế** cho đoạn đầu, không đặt cùng các biến trùng tên trong cùng scope. `List.of` tạo danh sách không cho sửa chứa hai `String` bất biến.

### Bài 13 — viết test không ngủ

Hãy kiểm tra rằng callback của `thenCombine` không chạy khi chỉ một future hoàn tất.

**Đáp án gợi ý:**

```java
CompletableFuture<Integer> a = new CompletableFuture<>();
CompletableFuture<Integer> b = new CompletableFuture<>();

CompletableFuture<Integer> sum =
    a.thenCombine(b, Integer::sum);

a.complete(2);
if (sum.isDone()) {
    throw new AssertionError("Combined too early");
}

b.complete(3);
if (sum.join() != 5) {
    throw new AssertionError("Unexpected sum");
}
```

Không cần `Thread.sleep`. Ta kiểm soát trực tiếp **thứ tự completion** của hai nguồn.

### Bài 14 — chuyển nhiều future về danh sách

Cho `List<CompletableFuture<String>> tasks`. Hãy mô tả cách tạo `CompletableFuture<List<String>>` sao cho chỉ thành công khi tất cả task thành công.

**Đáp án:** dùng `CompletableFuture.allOf(tasks.toArray(CompletableFuture[]::new))`, sau đó `thenApply(ignored -> tasks.stream().map(CompletableFuture::join).toList())`. Việc `join` chỉ xảy ra **sau `allOf` đã thành công**, nên mọi task đã có kết quả bình thường. Nên snapshot danh sách task nếu nơi khác có thể thêm/xóa trong lúc chờ.

### Bài 15 — optional lookup và lỗi hệ thống

Một phương thức trả `CompletableFuture<Optional<User>>`. Nguồn A hoàn tất bình thường với `Optional.empty()`, còn nguồn B có thể trả `User`. Lúc khác A timeout. Bạn sẽ dùng cùng một nhánh fallback cho hai tình huống không?

**Đáp án:** không mặc định. Với empty do truy vấn thành công, `thenCompose` có thể kiểm tra `isPresent` rồi gọi B. Với timeout, future A đã **hoàn tất ngoại lệ**, cần chính sách retry, báo lỗi hoặc degraded mode rõ; không tự đổi timeout thành empty vì điều đó che giấu lỗi hạ tầng.

### Bài 16 — đọc đồ thị tác vụ và chọn toán tử

Một màn hình báo cáo cần:

- A: lấy danh sách đơn hàng theo ngày.
- B: lấy tỷ lệ thuế áp dụng trong ngày.
- C: dựa vào danh sách đơn hàng để lấy thông tin chi tiết từng khách.
- D: tính số tiền sau thuế từ đơn hàng, chi tiết khách và tỷ lệ thuế.

**Đáp án gợi ý:** A và B có thể khởi động độc lập nếu cùng ngày đã được biết. C có **phụ thuộc dữ liệu** vào A, có thể dùng `thenCompose` để tạo các future chi tiết, có thể `sequence` chúng nếu nhiều khách. D phải chờ kết quả nhánh A→C và B, dùng `thenCombine` với hàm tính thuần khiết. Cần quyết định ranh giới snapshot và đồng nhất thời điểm tính thuế; async không tự tạo consistency.

### Bài 17 — hai tác vụ độc lập nhưng có cùng side effect

Hai task có sẵn input riêng, nhưng đều cập nhật cùng một bản ghi database. Có nên chạy song song chỉ vì `thenCombine` cho phép?

**Đáp án:** chưa đủ căn cứ. Hai task không có phụ thuộc dữ liệu **nhưng có phụ thuộc hiệu ứng**. Cần xem transaction, lock, isolation, optimistic version, khả năng cập nhật giao hoán và semantics của dữ liệu. Nếu không bảo đảm an toàn, phải phối hợp cập nhật hoặc thiết kế phép ghi nguyên tử, thay vì chỉ thêm `thenCombine`.

## 23. Checklist thiết kế pipeline `CompletableFuture`

1. **Vẽ đồ thị phụ thuộc trước khi chọn API.** Đầu vào nào cần thiết để bắt đầu từng task?
2. **Giữ kiểu dữ liệu rõ:** `CompletableFuture<T>` biểu diễn kết quả/lỗi trong tương lai, không phải chính `T`.
3. **Dùng `thenApply` cho `T → R`.** Ưu tiên callback thuần và tạo giá trị mới.
4. **Dùng `thenCompose` cho `T → CompletionStage<R>`.** Không tạo future lồng không cần thiết và không chặn `join` trong continuation.
5. **Khởi động hai công việc độc lập trước khi `thenCombine`.** Tránh dependency nhân tạo gây chờ tuần tự.
6. **Chọn `thenCombine` khi cần cả hai kết quả.** Nếu chỉ cần hành động, cân nhắc `thenAcceptBoth` hoặc `runAfterBoth` với hợp đồng hiệu ứng rõ.
7. **Chọn `allOf` cho nhiều task.** Nhớ nó trả `Future<Void>`; chỉ thu kết quả sau khi tất cả thành công.
8. **Không nhầm `anyOf` với “giá trị thành công đầu tiên”.** Nó có thể hoàn tất ngoại lệ.
9. **Chọn executor theo workload.** Không giả định callback có hậu tố Async là I/O không chặn hoặc tự động nhanh.
10. **Tách công việc I/O và CPU khi cần.** Đo thread pool saturation, độ dài queue, latency và contention.
11. **Không chặn bên trong graph nếu có toán tử hợp thành.** Dùng `join/get` ở ranh giới được phép chờ, không giữa worker nhỏ.
12. **Giữ dữ liệu và callback ít trạng thái chia sẻ.** Immutable snapshots và pure transformations giúp giảm race.
13. **Phân biệt hoàn tất bình thường, thiếu dữ liệu và lỗi hạ tầng.** Có thể dùng `CompletableFuture<Optional<T>>` với hợp đồng ba nhánh rõ.
14. **Không nuốt lỗi bằng mặc định tùy tiện.** `exceptionally`/`handle` chỉ phục hồi khi nghiệp vụ cho phép.
15. **Dùng `whenComplete` cho quan sát, không làm kênh biến đổi.** Nếu callback quan sát ném lỗi, phải nhận thức hệ quả.
16. **Thiết kế thời hạn và hủy trên cả future và client I/O.** Timeout future không tự dừng tác vụ nền.
17. **Xác định nghĩa của side effect đã diễn ra trước lỗi.** Transaction, idempotency và retry thuộc tầng điều phối/hạ tầng.
18. **Giữ tài nguyên có quyền sở hữu rõ ràng.** Executor, kết nối và stream cần chính sách mở, đóng, giới hạn tải.
19. **Kiểm thử bằng future điều khiển được.** Test đúng nhánh, thứ tự phụ thuộc, việc callback không chạy khi lỗi và cancellation.
20. **Không dựa vào tên thread hay `Thread.sleep` cho tính đúng.** Scheduler có thể thay đổi giữa môi trường chạy.
21. **Không suy từ kiểu rằng tác vụ đã chạy song song.** Chỉ được suy khả năng chồng lấp từ graph, executor và đặc tính workload.
22. **Ưu tiên độ rõ ràng trước khi tạo combinator tổng quát.** Helper `sequence`, wrapper lỗi và abstraction chỉ nên thêm khi giảm trùng lặp hoặc thể hiện domain.
23. **Benchmark khi quyết định tối ưu.** Tính đến overhead, hạn mức downstream, concurrency, contention và lỗi p95/p99.
24. **Giữ ranh giới functional core / imperative shell.** Khởi động I/O trong shell; biến đổi dữ liệu đã có bằng hàm thuần khiết khi có thể.

**Kết luận:** `thenApply` biểu diễn **biến đổi kết quả đã có**, `thenCompose` nối **tác vụ phụ thuộc vào giá trị trước**, còn `thenCombine` và `allOf` phối hợp **những kết quả độc lập**. Chúng cho phép xây dựng đồ thị xử lý bất đồng bộ có kiểu rõ ràng, nhưng không tự quyết định số thread, không biến callback có side effect thành pure function và không tự giải quyết timeout, hủy, giao dịch hay consistency. Khi phân biệt đúng **phụ thuộc dữ liệu**, **phụ thuộc hiệu ứng** và **cách thực thi**, bạn có thể tận dụng lập trình hàm trong Java để thiết kế pipeline dễ hợp thành, kiểm thử và mở rộng mà vẫn kiểm soát rủi ro đồng thời.
