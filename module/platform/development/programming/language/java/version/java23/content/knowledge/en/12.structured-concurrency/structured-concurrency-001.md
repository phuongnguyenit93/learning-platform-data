# Trạng thái phát triển của Structured Concurrency: preview 3 ở Java 23 và preview 7 ở Java 27

> Cập nhật theo trạng thái nền tảng ngày 29-11-2026.

Structured Concurrency (đồng thời có cấu trúc) là API trong `java.util.concurrent` giúp một tác vụ quản lý một nhóm tác vụ con như một đơn vị công việc. Các tác vụ con được tạo trong một phạm vi có chủ sở hữu và vòng đời rõ ràng; chủ sở hữu chờ kết quả tại một điểm `join()`, còn việc đóng phạm vi bảo đảm các luồng con đã kết thúc trước khi luồng cha tiếp tục ra ngoài phạm vi đó.

Mốc “preview lần 3 ở Java 23” trong tiêu đề chương là trạng thái lịch sử của tính năng ở JDK 23. Sau đó API tiếp tục được thử nghiệm qua các bản phát hành kế tiếp. Đến JDK 27, tính năng ở preview lần 7 theo JEP 533. JEP 543 đã được tích hợp vào JDK 28 để hoàn tất API mà không thay đổi API so với preview lần 7. Tuy nhiên, tại ngày cập nhật, JDK 28 vẫn là bản Early Access và chưa phát hành GA; lịch phát hành công bố ngày GA dự kiến là 09-03-2027. Vì vậy cần phân biệt trạng thái hoàn tất của API với trạng thái phát hành của JDK 28.

## Lịch sử và trạng thái hiện tại

| JDK | JEP | Trạng thái của Structured Concurrency |
| --- | --- | --- |
| 19 | [JEP 428](https://openjdk.org/jeps/428) | Incubator lần đầu |
| 20 | [JEP 437](https://openjdk.org/jeps/437) | Incubator lần thứ hai |
| 21 | [JEP 453](https://openjdk.org/jeps/453) | Preview lần 1 |
| 22 | [JEP 462](https://openjdk.org/jeps/462) | Preview lần 2 |
| 23 | [JEP 480](https://openjdk.org/jeps/480) | Preview lần 3 |
| 24 | [JEP 499](https://openjdk.org/jeps/499) | Preview lần 4 |
| 25 | [JEP 505](https://openjdk.org/jeps/505) | Preview lần 5; API được tổ chức lại quanh `Joiner` và các factory method `open(...)` |
| 26 | [JEP 525](https://openjdk.org/jeps/525) | Preview lần 6 |
| 27 | [JEP 533](https://openjdk.org/jeps/533) | Preview lần 7 |
| 28 | [JEP 543](https://openjdk.org/jeps/543) | Đã tích hợp để hoàn tất API, giữ nguyên hình dạng API của preview lần 7 ở JDK 27; JDK 28 vẫn đang Early Access |

Tại ngày 29-11-2026, JDK 27 là bản phát hành GA mới nhất và `StructuredTaskScope` trong JDK 27 vẫn là preview. JDK 28 đang ở giai đoạn Early Access; JEP 543 đã hoàn tất API trong dòng JDK 28, nhưng JDK 28 chưa phải bản phát hành GA. Do đó:

- Khi ứng dụng chạy trên JDK 25, 26 hoặc 27 đã phát hành, `StructuredTaskScope` vẫn là preview của đúng phiên bản JDK đó. Với JDK 27, cần bật preview khi biên dịch và chạy.
- Có thể thử nghiệm API đã hoàn tất bằng JDK 28 Early Access mà không bật cờ preview cho Structured Concurrency. Bản Early Access phù hợp để kiểm tra tương thích và thử nghiệm, chưa phải lựa chọn triển khai production.
- Khi JDK 28 phát hành GA, đây sẽ là bản GA đầu tiên mang API Structured Concurrency ổn định. Lịch phát hành hiện công bố ngày 09-03-2027 là ngày GA dự kiến; hãy kiểm tra lịch mới nhất trước khi lập kế hoạch nâng cấp.

## Vì sao tính năng trải qua nhiều vòng preview?

Đồng thời có cấu trúc thay đổi cách chương trình tổ chức các tác vụ song song. Với mô hình `ExecutorService` và `Future`, một phương thức có thể gửi nhiều tác vụ rồi trả về trong khi một số tác vụ vẫn chạy. Nếu một tác vụ thất bại, mã gọi thường phải tự theo dõi các `Future`, hủy những tác vụ còn lại và bảo đảm chúng đã kết thúc. Nếu luồng cha bị ngắt, việc truyền hủy xuống các tác vụ con cũng cần được phối hợp thủ công.

Structured Concurrency biểu diễn quan hệ cha-con ngay trong cấu trúc mã. Một scope gom các tác vụ con liên quan, quy định chính sách hoàn tất và hủy, đồng thời giới hạn thời gian sống của các tác vụ trong scope. Cách tổ chức này giúp:

- **Quản lý vòng đời:** luồng cha không đi ra khỏi scope trong khi luồng con do scope tạo vẫn còn chạy.
- **Xử lý lỗi và hủy:** một chính sách `Joiner` có thể hủy các tác vụ còn lại khi một điều kiện hoàn tất được đáp ứng, chẳng hạn một tác vụ thất bại hoặc một tác vụ thành công đầu tiên.
- **Quan sát:** quan hệ giữa scope và các luồng con có thể được thể hiện trong thông tin chẩn đoán luồng, giúp lần theo nhóm công việc đang chạy.

Các vòng preview cho phép OpenJDK điều chỉnh mô hình API, chính sách hoàn tất, cách biểu diễn lỗi và cấu hình trước khi cố định hợp đồng công khai. Đặc biệt, từ JDK 25, API chuyển sang mô hình `StructuredTaskScope` kết hợp với `Joiner` và các factory method `open(...)`. Vì vậy, ví dụ Java 23 dùng `StructuredTaskScope.ShutdownOnFailure` hoặc `ShutdownOnSuccess` mô tả một phiên bản preview cũ; không nên lấy các lớp đó làm mẫu cho API hiện hành.

## API hiện hành

API được JEP 543 hoàn tất cho JDK 28 nằm trong package `java.util.concurrent`, với các thành phần chính sau:

| Thành phần | Vai trò |
| --- | --- |
| `StructuredTaskScope<T, R, R_X>` | Scope quản lý các tác vụ con; `T` là kiểu kết quả tác vụ con, `R` là kiểu kết quả của `join()`, `R_X` là kiểu ngoại lệ mà `join()` có thể ném |
| `open(...)` | Mở scope với chính sách hoàn tất và cấu hình được chọn |
| `fork(Callable)` / `fork(Runnable)` | Tạo tác vụ con; mặc định mỗi tác vụ chạy trên một virtual thread |
| `join()` | Chờ kết quả theo chính sách của `Joiner` |
| `Joiner<T, R, R_X>` | Xác định khi nào scope hoàn tất hoặc bị hủy và kết quả mà `join()` trả về |
| `Configuration` | Cấu hình `ThreadFactory`, tên scope và thời hạn chờ |
| `close()` | Đóng scope và chờ các luồng thực thi tác vụ con kết thúc |

`open()` không tham số dùng chính sách mặc định: chờ tất cả tác vụ con thành công; nếu một tác vụ thất bại, scope hủy các tác vụ còn lại và `join()` ném `ExecutionException`. Sau khi `join()` trả về bình thường, mã gọi có thể lấy kết quả từ từng `Subtask`. `try-with-resources` đóng scope tự động khi rời khối lệnh.

Ví dụ sau dùng API đã hoàn tất theo JEP 543, phù hợp với JDK 28:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record User(String id) {}
record Order(String id) {}
record Dashboard(User user, List<Order> orders) {}

class DashboardService {
    private User fetchUser(String id) {
        return new User(id);
    }

    private List<Order> fetchOrders(String id) {
        return List.of(new Order("order-1"));
    }

    Dashboard loadDashboard(String id)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var user = scope.fork(() -> fetchUser(id));
            var orders = scope.fork(() -> fetchOrders(id));

            scope.join();

            return new Dashboard(user.get(), orders.get());
        }
    }
}
```

Hai lời gọi độc lập chạy đồng thời. Nếu cả hai thành công, `join()` hoàn tất và phương thức tổng hợp hai kết quả. Nếu một tác vụ thất bại, chính sách mặc định hủy tác vụ còn lại; lỗi gốc được giữ làm `cause` của `ExecutionException`.

### Chọn chính sách hoàn tất bằng Joiner

Các `Joiner` dựng sẵn phục vụ những kiểu phối hợp thường gặp:

- `Joiner.awaitAllSuccessfulOrThrow()` chờ mọi tác vụ thành công và không trả về danh sách kết quả. Cách này hữu ích khi các tác vụ có kiểu kết quả khác nhau và chương trình cần giữ từng `Subtask` để đọc kết quả sau `join()`.
- `Joiner.allSuccessfulOrThrow()` trả về danh sách kết quả theo thứ tự gọi `fork()` khi tất cả tác vụ cùng kiểu thành công.
- `Joiner.anySuccessfulOrThrow()` trả về kết quả của một tác vụ thành công và hủy các tác vụ còn lại. Nếu tất cả tác vụ đều thất bại, `join()` ném `ExecutionException`.
- `Joiner.allUntil(predicate)` cho phép định nghĩa điều kiện hủy dựa trên trạng thái của một tác vụ đã hoàn tất.

Ví dụ chọn kết quả thành công đầu tiên, phù hợp khi có hai nguồn dữ liệu dự phòng:

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.anySuccessfulOrThrow())) {
    scope.fork(() -> fetchFromPrimary());
    scope.fork(() -> fetchFromReplica());

    String value = scope.join();
    return value;
}
```

`Joiner` cũng có thể được tự triển khai cho chính sách chuyên biệt, chẳng hạn chờ đủ số lượng phản hồi từ nhiều replica. Khi tự triển khai, cần tạo một đối tượng `Joiner` riêng cho mỗi scope và bảo đảm an toàn luồng: `onComplete(...)` có thể được gọi đồng thời từ nhiều luồng. Phần xử lý nghiệp vụ nên nằm ở mã gọi; `Joiner` tập trung vào chính sách thu thập kết quả và hủy tác vụ.

### Cấu hình tên và thời hạn

Có thể truyền một `UnaryOperator<Configuration>` vào `open(...)` để cấu hình scope mà vẫn giữ chính sách mặc định:

```java
import java.time.Duration;

try (var scope = StructuredTaskScope.open(
        config -> config.withName("dashboard")
                        .withTimeout(Duration.ofSeconds(2)))) {
    scope.fork(() -> fetchUser("u-42"));
    scope.fork(() -> fetchOrders("u-42"));
    scope.join();
}
```

Thời hạn bắt đầu tính từ lúc mở scope. Nếu hết thời hạn trước hoặc trong khi `join()` chờ, scope bị hủy. Với các `Joiner` dựng sẵn có chính sách ném lỗi, `join()` ném `ExecutionException` và `CancelledByTimeoutException` là `cause`. Một `Joiner` tự triển khai có thể định nghĩa kết quả riêng cho tình huống timeout thông qua `timeout()`.

## Những thay đổi cần biết ở preview lần 7

JEP 533 giữ nguyên hướng thiết kế của JDK 25 và tinh chỉnh hợp đồng kiểu, lỗi và cấu hình:

1. `StructuredTaskScope` và `Joiner` có thêm tham số kiểu `R_X`, biểu diễn chính xác kiểu ngoại lệ mà `join()` ném. Điều này đặc biệt hữu ích khi viết `Joiner` tùy chỉnh vì ngoại lệ checked được thể hiện ngay trong kiểu.
2. Các `Joiner` dựng sẵn có chính sách ném lỗi sử dụng `ExecutionException` khi tác vụ con thất bại. Ngoại lệ thực tế nằm trong `getCause()`.
3. Có thêm `open(UnaryOperator<Configuration>)`, cho phép cấu hình tên, timeout hoặc `ThreadFactory` cùng chính sách mặc định mà không cần truyền `Joiner` tường minh.
4. Xử lý timeout được biểu diễn qua phương thức `Joiner.timeout()`; ngoại lệ do timeout có `CancelledByTimeoutException` làm nguyên nhân. Khi chuyển mã từ preview cũ, cần đối chiếu lại chữ ký `Joiner` và kiểu ngoại lệ thay vì chỉ đổi cờ biên dịch.

JEP 543 được tích hợp vào JDK 28 để hoàn tất API mà không thay đổi API so với JEP 533. Tại ngày cập nhật, đây là trạng thái của API trong dòng JDK 28 Early Access; bản JDK 28 GA vẫn đang ở phía trước. Mã đã viết đúng theo preview lần 7 của JDK 27 có thể được biên dịch lại trên JDK 28 mà không cần cờ `--enable-preview`. Mã từ JDK 23 hoặc các preview trước JDK 27 cần được rà soát kỹ hơn vì API đã trải qua thay đổi thiết kế và hợp đồng ngoại lệ.

## Giới hạn và lưu ý khi áp dụng

Structured Concurrency quản lý quan hệ giữa tác vụ cha và tác vụ con trong một scope; nó không làm cho mọi thao tác I/O tự động có thể hủy. Khi scope bị hủy, các luồng con nhận tín hiệu ngắt. Tác vụ cần phản hồi interruption và giải phóng tài nguyên đúng cách. Nếu tác vụ bị kẹt trong API không hỗ trợ interruption hoặc bỏ qua tín hiệu ngắt, `close()` vẫn phải chờ luồng đó kết thúc và có thể chờ rất lâu.

Chỉ luồng sở hữu scope mới được gọi `fork()`, `join()` và `close()`. Không được gọi `fork()` sau `join()`, và sau khi đã tạo tác vụ con thì phải gọi `join()` để thu nhận kết quả trước khi đóng scope. Các ràng buộc này giúp giữ cấu trúc vòng đời nhất quán.

Structured Concurrency bổ sung cho virtual threads. Virtual threads làm cho việc tạo một luồng cho mỗi tác vụ I/O trở nên nhẹ hơn; Structured Concurrency quản lý vòng đời, lỗi và hủy của một nhóm tác vụ. Khi scope được mở trong một binding của `ScopedValue`, các tác vụ con kế thừa binding đó. Giá trị được chia sẻ giữa nhiều luồng nên là bất biến hoặc mọi truy cập cần được đồng bộ hóa phù hợp.

API này phù hợp với mô hình fan-out/fan-in: một yêu cầu chia thành nhiều lời gọi độc lập, chờ kết quả rồi tổng hợp trong cùng một phương thức. `ExecutorService` và `Future` vẫn phù hợp với tác vụ được lập lịch độc lập, hàng đợi công việc nền hoặc công việc có vòng đời không gắn với phương thức gọi. Không nên chuyển mọi luồng xử lý sang Structured Concurrency nếu chúng không có quan hệ cha-con và điểm chờ chung.

## Bật preview trên JDK 27

Nếu cần thử API preview lần 7 trên JDK 27, phải dùng đúng JDK 27 cho cả bước biên dịch và chạy:

```bash
javac --release 27 --enable-preview Main.java
java --enable-preview Main
```

Preview được bật tường minh và gắn với phiên bản JDK tương ứng. Không dùng bytecode preview của JDK 27 như một artifact có thể chạy tùy ý trên JDK khác. Trên JDK 28 Early Access, API theo JEP 543 đã được hoàn tất nên không cần cờ preview cho Structured Concurrency; tuy nhiên JDK 28 chưa GA và vẫn là bản Early Access, cần đánh giá rủi ro của toàn bộ JDK trước khi dùng trong môi trường thật.

## Tài liệu tham khảo

- [JEP 480 — Structured Concurrency (Third Preview), JDK 23](https://openjdk.org/jeps/480)
- [JEP 505 — Structured Concurrency (Fifth Preview), JDK 25](https://openjdk.org/jeps/505)
- [JEP 533 — Structured Concurrency (Seventh Preview), JDK 27](https://openjdk.org/jeps/533)
- [JEP 543 — Structured Concurrency, JDK 28](https://openjdk.org/jeps/543)
- [StructuredTaskScope — Java SE 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [JDK Releases — lịch phát hành và ngày GA dự kiến](https://ops.java/releases/?lang=en)
