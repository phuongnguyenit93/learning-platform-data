# Sealed class hoặc sealed interface để biểu diễn lựa chọn hữu hạn

Khi thiết kế dữ liệu trong Java, có những giá trị **thuộc một trong số ít trường hợp được định nghĩa trước**: đơn hàng được giao tại quầy hoặc giao tận nơi; một phép thanh toán thành công hoặc thất bại với các nguyên nhân khác nhau; một yêu cầu xử lý có thể đang chờ, đang chạy hoặc đã hoàn tất. Nếu chỉ dùng nhiều cờ Boolean và trường tùy chọn, chương trình dễ tạo ra những tổ hợp vô nghĩa, chẳng hạn “nhận tại cửa hàng” nhưng lại bắt buộc có địa chỉ giao hàng.

Từ Java 17, `sealed class` và `sealed interface` là công cụ ngôn ngữ chính thức để **giới hạn những kiểu nào được phép kế thừa trực tiếp một kiểu cơ sở**. Kết hợp `sealed interface` với `record`, ta có thể biểu diễn kiểu tổng (*sum type*, hay *tagged union*) rõ ràng, thuận lợi cho việc suy luận theo trường hợp và viết các hàm biến đổi dữ liệu ít tác dụng phụ.

Bài thuộc chương **Mô hình dữ liệu Java** của module **FUNCTIONAL_PROGRAMMING**. Ta sẽ học cú pháp `sealed`/`permits`, sự khác biệt giữa `final`, `sealed` và `non-sealed`, cách dựng mô hình bằng record, xử lý đủ các trường hợp trong Java 17 và Java 21, kiểm soát tính bất biến, ứng dụng với `Result`, trạng thái và hàm thuần, cùng các đánh đổi khi tiến hóa API.

**Kết luận cần nắm từ đầu:** `sealed` **khống chế hệ phân cấp kiểu trực tiếp**, không có nghĩa mọi giá trị của kiểu đó chỉ có hữu hạn phần tử, tự hợp lệ, bất biến sâu hoặc không có tác dụng phụ.

## 1. Vì sao cần biểu diễn một lựa chọn hữu hạn?

Xét hai phương thức nhận hàng của hệ thống đặt hàng:

1. **Nhận tại quầy**: cần mã cửa hàng.
2. **Giao tận nơi**: cần địa chỉ giao hàng và tên người nhận.

Một mô hình có nhiều trường tùy chọn dễ viết nhưng có quá nhiều tổ hợp không hợp lệ:

~~~java
record FulfillmentBad(
        boolean pickup,
        String storeId,
        String address,
        String recipient
) {}
~~~

Kiểu này cho phép tạo ra những giá trị như:

~~~java
var a = new FulfillmentBad(true, null, null, null);
var b = new FulfillmentBad(false, "S-1", null, null);
var c = new FulfillmentBad(true, "S-1", "Hà Nội", "Lan");
~~~

Với `a`, hệ thống ghi nhận nhận tại quầy nhưng không biết cửa hàng. Với `b`, hệ thống ghi nhận giao tận nơi nhưng không có địa chỉ. Với `c`, mô hình chứa cả thông tin giao hàng dù yêu cầu nhận tại quầy. Tất cả vẫn **hợp kiểu**.

Người lập trình phải nhớ kiểm tra một tập điều kiện kết hợp ở rất nhiều chỗ:

~~~text
pickup == true  -> storeId phải có; address/recipient không cần
pickup == false -> address và recipient phải có
~~~

Một mô hình tốt hơn làm cho **mỗi trường hợp hợp lệ có kiểu dữ liệu riêng**, rồi gom chúng thành một kiểu chung đại diện cho sự lựa chọn.

## 2. Kiểu tích và kiểu tổng: nền tảng để hiểu sealed

Trong mô hình dữ liệu, hai cách kết hợp kiểu xuất hiện thường xuyên.

**Kiểu tích (*product type*)** biểu diễn “có **đồng thời** những dữ liệu này”. Ví dụ một địa chỉ gồm đường và thành phố:

~~~java
record Address(String street, String city) {}
~~~

Một giá trị `Address` có cả `street` **và** `city`.

**Kiểu tổng (*sum type*)** biểu diễn “là **một trong** những trường hợp này”:

~~~text
Fulfillment
   = Pickup(storeId)
   | Courier(address, recipient)
   | Digital(email)
~~~

Có thể hình dung theo ký hiệu:

\[
\text{Fulfillment}
=
\text{Pickup}
+
\text{Courier}
+
\text{Digital}.
\]

Dấu cộng ở đây **không phải phép cộng số học**; nó nói rằng một giá trị là một trong các biến thể, mỗi biến thể có cấu trúc riêng.

Trong Java, `sealed interface` là một cách tạo **hệ phân cấp biến thể được kiểm soát**. Các `record` hiện thực giao diện sẽ mang dữ liệu cần thiết cho từng biến thể.

## 3. Mô hình cơ bản với sealed interface và record

Ví dụ dưới đây sử dụng Java 17 trở lên. Các kiểu được đặt cùng một package; `record` là những lớp không thể được kế thừa thêm vì bản thân record là `final`.

~~~java
import java.util.Objects;

sealed interface Fulfillment
        permits Pickup, Courier, Digital {
}

record Pickup(String storeId) implements Fulfillment {
    Pickup {
        Objects.requireNonNull(storeId, "storeId");
        storeId = storeId.trim();
        if (storeId.isEmpty()) {
            throw new IllegalArgumentException("Thiếu mã cửa hàng");
        }
    }
}

record Courier(Address address, String recipient)
        implements Fulfillment {
    Courier {
        Objects.requireNonNull(address, "address");
        Objects.requireNonNull(recipient, "recipient");
        recipient = recipient.trim();
        if (recipient.isEmpty()) {
            throw new IllegalArgumentException("Thiếu người nhận");
        }
    }
}

record Digital(String email) implements Fulfillment {
    Digital {
        Objects.requireNonNull(email, "email");
        email = email.trim();
        if (email.isEmpty()) {
            throw new IllegalArgumentException("Thiếu email");
        }
    }
}

record Address(String street, String city) {
    Address {
        Objects.requireNonNull(street, "street");
        Objects.requireNonNull(city, "city");
        street = street.trim();
        city = city.trim();
        if (street.isEmpty() || city.isEmpty()) {
            throw new IllegalArgumentException("Địa chỉ không hợp lệ");
        }
    }
}
~~~

Những gì cấu trúc này thể hiện:

- `Fulfillment` là **kiểu cơ sở** đại diện cho lựa chọn.
- `permits Pickup, Courier, Digital` liệt kê các **kiểu được phép hiện thực trực tiếp** `Fulfillment`.
- Mỗi `record` chứa đúng những trường cần cho biến thể tương ứng.
- Constructor của record kiểm tra một số **bất biến dữ liệu** ngay khi tạo đối tượng.
- Không còn trạng thái “pickup nhưng thiếu trường” khi các đối tượng được tạo qua constructor hợp lệ.
- Kiểu `Address` là kiểu tích chứa hai trường bắt buộc, được tái sử dụng bởi biến thể `Courier`.

Tạo các giá trị:

~~~java
Fulfillment a = new Pickup(" HN-01 ");
Fulfillment b = new Courier(
        new Address("12 Trần Phú", "Hà Nội"),
        "Lan"
);
Fulfillment c = new Digital("user@example.com");

System.out.println(((Pickup) a).storeId()); // "HN-01"
~~~

Phép ép kiểu cuối chỉ để minh họa cách truy cập trường của biến thể. Trong ứng dụng thật, ta thường **phân nhánh theo biến thể** bằng `instanceof` hoặc pattern matching thay vì ép kiểu không kiểm tra.

### Cái gì là “hữu hạn”?

Số **loại biến thể trực tiếp** được liệt kê là hữu hạn tại thời điểm khai báo: `Pickup`, `Courier`, `Digital`. Nhưng số **giá trị** là rất lớn: có thể tạo nhiều `Pickup` với mã cửa hàng khác nhau hoặc nhiều `Courier` với địa chỉ khác nhau.

Vì vậy, `sealed` không nói tập đối tượng chỉ có ba giá trị; nó nói **tập trường hợp của một hệ phân cấp được giới hạn**.

## 4. Cơ chế `sealed`, `permits` và giới hạn kế thừa trực tiếp

Cú pháp đơn giản:

~~~java
sealed interface Message permits TextMessage, ImageMessage {}

record TextMessage(String text) implements Message {}

record ImageMessage(String url) implements Message {}
~~~

Một kiểu không nằm trong danh sách `permits` không được tự ý hiện thực trực tiếp:

~~~java
// KHÔNG BIÊN DỊCH: NotPermitted không nằm trong permits.
// record NotPermitted(String value) implements Message {}
~~~

Những quy tắc quan trọng:

1. Một `sealed class` hoặc `sealed interface` xác định những **subtype trực tiếp** nào được phép khai báo.
2. Mỗi subtype trực tiếp được phép phải khai báo rõ trạng thái tiếp tục kế thừa bằng `final`, `sealed` hoặc `non-sealed`, trừ các trường hợp ngôn ngữ đã ngầm xác định (ví dụ `record` ngầm `final`).
3. Trong **named module**, các subtype được phép phải nằm trong **cùng module** với kiểu sealed; trong **unnamed module**, chúng phải nằm trong **cùng package**.
4. Một subtype có tên trong `permits` phải **kế thừa hoặc hiện thực trực tiếp** kiểu sealed, không chỉ là hậu duệ gián tiếp.
5. Không bắt buộc luôn viết `permits`: Java có thể suy ra danh sách từ những khai báo subtype trực tiếp ở **cùng compilation unit** trong trường hợp ngôn ngữ cho phép. Với bài học và API có nhiều tệp, viết `permits` tường minh thường dễ đọc hơn.

Các quy tắc này do trình biên dịch và JVM hỗ trợ; chúng mạnh hơn một comment như “xin đừng tạo thêm subtype”. Dù vậy, tính đúng của **dữ liệu bên trong subtype** vẫn là trách nhiệm của constructor hoặc logic kiểm tra.

## 5. `final`, `sealed` và `non-sealed`: ba cách tiếp tục hệ phân cấp

Một subtype trực tiếp của kiểu sealed cần cho biết những lớp phía dưới được mở rộng đến đâu.

| Từ khóa | Ý nghĩa kế thừa |
| --- | --- |
| `final` | Không cho kế thừa tiếp từ lớp này |
| `sealed` | Tiếp tục giới hạn các subtype trực tiếp của chính nó |
| `non-sealed` | Mở lại khả năng kế thừa/hiện thực tự do từ nhánh này |

Ví dụ:

~~~java
sealed interface Event permits Login, SystemEvent, ExtensionEvent {}

record Login(String userId) implements Event {}

// Nhánh này vẫn đóng, nhưng cho phép hai biến thể con.
sealed interface SystemEvent extends Event
        permits Started, Stopped {
}

record Started(long timestamp) implements SystemEvent {}
record Stopped(String reason) implements SystemEvent {}

// Nhánh này chủ động mở cho subtype mới.
non-sealed interface ExtensionEvent extends Event {}

record VendorEvent(String vendor, String description)
        implements ExtensionEvent {}
~~~

Nhận xét:

- `Login` là record, nên không có subtype con.
- `SystemEvent` là sealed, chỉ cho phép `Started` và `Stopped` trực tiếp.
- `ExtensionEvent` là `non-sealed`, nên kiểu khác như `VendorEvent` có thể hiện thực nó mà không cần sửa `permits` trên `Event`.

**Một sealed interface có nhánh `non-sealed` không tạo tập biến thể cuối cùng đóng kín theo nghĩa mọi subtype cụ thể đều được liệt kê.** Nó chỉ đóng danh sách subtype trực tiếp ở cấp được khai báo.

Điều này có ảnh hưởng thực tế đến cách xử lý đầy đủ các trường hợp. Nếu muốn một mô hình lựa chọn **thật sự đóng** để phân tích từng trường hợp cụ thể, nên hạn chế hoặc tránh `non-sealed` trừ khi có nhu cầu mở rộng có chủ đích.

## 6. Khi nào dùng sealed class, khi nào dùng sealed interface?

Cả hai đều giới hạn hệ phân cấp kế thừa, nhưng phù hợp với những mô hình khác nhau.

### 6.1. Sealed interface: linh hoạt với record và nhiều kiểu dữ liệu

~~~java
sealed interface Outcome permits Approved, Declined {}

record Approved(String confirmation) implements Outcome {}

record Declined(String reason) implements Outcome {}
~~~

Ưu điểm:

- Các biến thể có thể là `record` ngắn gọn.
- Một record vẫn có thể hiện thực thêm các interface khác.
- Kiểu cơ sở mô tả **vai trò hoặc tập trường hợp** hơn là chia sẻ trạng thái cụ thể.
- Thích hợp với `Result`, trạng thái nghiệp vụ, sự kiện và các phép phân loại.

Đặc biệt, một `record` **không thể extends một lớp cơ sở tự định nghĩa**: record đã kế thừa `java.lang.Record` và là lớp `final`. Nếu muốn các biến thể là record, giao diện sealed thường là thiết kế tự nhiên.

### 6.2. Sealed class: dùng khi có hành vi/trạng thái chung cần bảo vệ

~~~java
import java.util.Objects;

abstract sealed class TaskState
        permits Queued, Running, Finished {

    private final String taskId;

    protected TaskState(String taskId) {
        this.taskId = Objects.requireNonNull(taskId);
    }

    public final String taskId() {
        return taskId;
    }
}

final class Queued extends TaskState {
    Queued(String taskId) {
        super(taskId);
    }
}

final class Running extends TaskState {
    Running(String taskId) {
        super(taskId);
    }
}

final class Finished extends TaskState {
    private final boolean success;

    Finished(String taskId, boolean success) {
        super(taskId);
        this.success = success;
    }

    boolean success() {
        return success;
    }
}
~~~

Ở đây `TaskState` giữ chung `taskId` và thực hiện kiểm tra trong constructor cơ sở. Các lớp con có thể thêm dữ liệu phù hợp cho từng trạng thái.

Ưu điểm là có thể chia sẻ **mã thực thi, constructor và trạng thái**. Đổi lại, hệ phân cấp gắn với **kế thừa lớp**, không tiện bằng record và có thể tạo nhiều ràng buộc về cách xây dựng đối tượng.

**Quy tắc chọn:** nếu chủ yếu cần “một trong nhiều loại dữ liệu”, ưu tiên `sealed interface` + `record`; nếu có một biểu diễn trạng thái/hành vi chung thực sự cần chia sẻ trong lớp, cân nhắc `abstract sealed class`.

## 7. Java 17: xử lý biến thể bằng pattern matching với `instanceof`

Trong Java 17, **pattern matching cho `instanceof`** là tính năng chính thức. Ta có thể kiểm tra kiểu và đặt tên biến trong cùng một biểu thức:

~~~java
static String fulfillmentLabel(Fulfillment fulfillment) {
    Objects.requireNonNull(fulfillment, "fulfillment");

    if (fulfillment instanceof Pickup pickup) {
        return "Nhận tại quầy: " + pickup.storeId();
    }

    if (fulfillment instanceof Courier courier) {
        return "Giao tới: "
                + courier.address().street()
                + ", " + courier.address().city()
                + " — người nhận: " + courier.recipient();
    }

    if (fulfillment instanceof Digital digital) {
        return "Gửi điện tử tới: " + digital.email();
    }

    throw new IllegalStateException("Biến thể chưa được xử lý");
}
~~~

Khác với:

~~~java
if (fulfillment instanceof Pickup) {
    Pickup pickup = (Pickup) fulfillment;
    // ...
}
~~~

mẫu `instanceof Pickup pickup` làm bước kiểm tra và thu hẹp kiểu trở nên rõ hơn, tránh nhiều phép cast.

**Giới hạn trong Java 17:** chuỗi `if` phía trên **không được trình biên dịch kiểm tra tính bao phủ tất cả biến thể** chỉ vì kiểu cơ sở là sealed. Nếu sau này thêm biến thể mới được phép, hàm có thể vẫn biên dịch mà bỏ sót nhánh; nhánh `throw` sẽ phát hiện thiếu trường hợp khi chạy.

Vì vậy, với Java 17, cần kiểm thử đủ các biến thể hoặc dùng một thiết kế phân phối khác như visitor nếu muốn có thêm hỗ trợ kiểm tra tại biên dịch.

## 8. Java 21: pattern matching cho switch và kiểm tra đầy đủ trường hợp

Từ **Java 21**, pattern matching trong `switch` là tính năng chính thức (không còn cần preview flag cho cú pháp này). Khi selector có kiểu sealed với tập subtype phù hợp, trình biên dịch có thể kiểm tra `switch expression` đã bao phủ các trường hợp hay chưa.

**Ví dụ Java 21**, dùng cùng `Fulfillment` ở mục 3:

~~~java
static String label21(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup p ->
                "Quầy: " + p.storeId();

        case Courier c ->
                "Giao: " + c.address().street()
                        + ", " + c.address().city();

        case Digital d ->
                "Email: " + d.email();
    };
}
~~~

Vì `Pickup`, `Courier` và `Digital` là toàn bộ nhánh trực tiếp được phép và đều là `record` cuối cùng, các case trên bao phủ mọi **giá trị không null hợp lệ** của mô hình `Fulfillment`.

Nếu bổ sung `ScheduledDelivery` vào danh sách `permits` và khai báo một biến thể mới, nơi dùng `switch` không bao phủ đủ có thể bị **báo lỗi khi biên dịch lại**. Đây là lợi ích lớn khi phát triển một hệ phân cấp đóng.

### Java 17 và Java 21 không dùng cùng cú pháp switch

| Tính năng | Java 17 | Java 21 |
| --- | --- | --- |
| `sealed class/interface` | Chính thức | Chính thức |
| `record` | Chính thức | Chính thức |
| Pattern matching cho `instanceof` | Chính thức | Chính thức |
| Type patterns trong `switch` | Chỉ ở dạng preview, không nên giả định dùng mặc định | Chính thức |
| Record patterns trong `switch` | Chưa chính thức | Chính thức |

Ví dụ `label21` **không được trình bày như đoạn Java 17 có thể chạy không cần tính năng preview**. Khi dạy hoặc dùng trong codebase, luôn ghi rõ mức phiên bản JDK và cờ biên dịch tương ứng.

### `null` vẫn phải được quan tâm

Một giá trị `null` không trở thành biến thể của sealed type. Nếu `fulfillment` là `null`, một `switch` không xử lý `null` vẫn có thể ném `NullPointerException` theo ngữ nghĩa Java.

Nếu `null` là đầu vào được phép, Java 21 có thể xử lý tường minh:

~~~java
static String nullableLabel21(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case null -> "Chưa chọn cách nhận hàng";
        case Pickup p -> "Quầy " + p.storeId();
        case Courier c -> "Giao tới " + c.address().city();
        case Digital d -> "Email " + d.email();
    };
}
~~~

Nếu không cho phép `null`, hãy kiểm tra tại ranh giới hoặc dùng `Objects.requireNonNull` để hợp đồng rõ ràng. **Sealed không tự tạo bảo đảm non-null.**

## 9. Tránh `default` khi muốn trình biên dịch nhắc bổ sung biến thể

Một `switch` có `default` có thể xử lý mọi kiểu còn lại:

~~~java
// Java 21:
static String coarseLabel(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup p -> "Nhận tại quầy";
        default -> "Cách khác";
    };
}
~~~

Cách này có thể hợp lý nếu tất cả trường hợp còn lại thật sự **dùng chung một chính sách**. Nhưng nếu mục tiêu là buộc mã xử lý tường minh mọi biến thể, `default` sẽ **che mất một phần lợi ích** của sealed hierarchy: khi thêm biến thể, compiler không nhất thiết báo thiếu nhánh vì `default` đã xử lý mọi thứ.

Nguyên tắc:

- Với phép **hiển thị tổng quát**, `default` có thể được chấp nhận có chủ đích.
- Với phép **thực hiện nghĩa vụ nghiệp vụ riêng cho từng biến thể**, ưu tiên các case tường minh để việc thêm biến thể buộc người bảo trì xem lại toàn bộ xử lý.
- Đừng dùng `default` chỉ để “cho biên dịch qua” nếu còn yêu cầu an toàn theo trường hợp.

Đối với sealed hierarchy có nhánh `non-sealed`, một case bao phủ kiểu `non-sealed` ấy có thể cần thiết; không phải mọi subtype cụ thể bên dưới đều có thể được liệt kê hữu hạn.

## 10. Kiểu tổng giúp tách dữ liệu và hành vi một cách thuần

Một sealed interface có thể được dùng như **mô hình dữ liệu đầu vào**, còn phép tính nghiệp vụ đặt trong các hàm thuần riêng.

Ví dụ Java 21:

~~~java
static long shippingFeeCents(Fulfillment fulfillment) {
    return switch (fulfillment) {
        case Pickup ignored -> 0L;
        case Courier c ->
                c.address().city().equals("Hà Nội") ? 25_000L : 35_000L;
        case Digital ignored -> 0L;
    };
}
~~~

Đây là **chính sách phí minh họa**, không phải thuật toán tính phí thực tế. Hàm không gọi mạng, không ghi log và chỉ đọc dữ liệu từ `Fulfillment`; khi các giá trị đầu vào được giữ bất biến, nó có thể được xem là một phép tính thuần theo giá trị.

Nhiều phép tính có thể làm việc với **cùng hệ biến thể**:

~~~text
Fulfillment
  |-- label(fulfillment)           -> String
  |-- shippingFeeCents(...)        -> long
  |-- needsAddress(...)            -> boolean
  '-- buildReceiptLine(...)        -> String
~~~

Đây là lợi thế của cách tổ chức thiên về **dữ liệu + hàm biến đổi**: khi thêm một phép xử lý mới, ta có thể viết một hàm mới mà không cần sửa các record đang mô tả dữ liệu.

### Cần kiểm soát tác dụng phụ riêng

Cùng một `switch` vẫn có thể gọi HTTP, ghi cơ sở dữ liệu hoặc gửi email trong từng case. Sealed không tự làm đoạn mã thuần.

Một thiết kế tốt thường phân tách:

~~~text
Dữ liệu được kiểm tra
         |
         v
   Fulfillment (sealed)
         |
         v
  Pure business functions
         |
         v
  Kế hoạch / kết quả thuần
         |
         v
 Adapter thực hiện I/O
 (database, email, HTTP)
~~~

Việc **mô tả dữ liệu và quyết định** tách khỏi **thực thi hiệu ứng** giúp kiểm thử dễ hơn và hạn chế phụ thuộc ẩn.

## 11. Mô hình hóa kết quả có lỗi bằng sealed interface

`sealed` không chỉ dành cho trạng thái UI. Nó phù hợp với kết quả có nhiều **trường hợp loại trừ nhau**.

Ví dụ một thao tác giữ hàng:

~~~java
record Stock(long available) {
    Stock {
        if (available < 0) {
            throw new IllegalArgumentException("Tồn kho âm");
        }
    }
}

sealed interface ReserveOutcome
        permits Reserved, OutOfStock, InvalidQuantity {
}

record Reserved(Stock next, long reserved)
        implements ReserveOutcome {
}

record OutOfStock(long requested, long available)
        implements ReserveOutcome {
}

record InvalidQuantity(long requested)
        implements ReserveOutcome {
}

static ReserveOutcome reserve(Stock current, long requested) {
    Objects.requireNonNull(current, "current");

    if (requested <= 0) {
        return new InvalidQuantity(requested);
    }
    if (requested > current.available()) {
        return new OutOfStock(requested, current.available());
    }

    return new Reserved(
            new Stock(current.available() - requested),
            requested
    );
}
~~~

Hàm `reserve` **không sửa `current`**. Nó tính kết quả bằng dữ liệu cũ và yêu cầu mới, rồi trả một trong ba biến thể.

~~~java
ReserveOutcome a = reserve(new Stock(8), 3);
// Reserved(next = Stock(5), reserved = 3)

ReserveOutcome b = reserve(new Stock(8), 12);
// OutOfStock(requested = 12, available = 8)

ReserveOutcome c = reserve(new Stock(8), 0);
// InvalidQuantity(requested = 0)
~~~

Mỗi nhánh có **dữ liệu riêng**:

- `Reserved` mang snapshot kho mới.
- `OutOfStock` mang số lượng yêu cầu và số lượng có sẵn.
- `InvalidQuantity` mang số lượng đầu vào sai.

Không cần cờ `success` cùng với nhiều trường `null` hoặc giá trị giả.

### Tính thuần không đồng nghĩa với cập nhật kho an toàn khi đồng thời

Phép `reserve` chỉ tính trên **một snapshot** `Stock`. Hai yêu cầu có thể cùng đọc tồn kho `8`, đều tính `Reserved` và cùng ghi kết quả. Muốn trừ kho thật, hệ thống cần **giao dịch hoặc ghi có điều kiện theo phiên bản** tại kho lưu trữ. Sealed giúp mô tả các kết quả nghiệp vụ; nó không thay thế kiểm soát đồng thời hoặc quyền truy cập dữ liệu.

## 12. Sealed + generics: mô hình `Result<T>` đơn giản

Ta cũng có thể định nghĩa một kiểu kết quả có giá trị thành công thuộc kiểu tổng quát `T`:

~~~java
sealed interface Result<T> permits Ok, Err {}

record Ok<T>(T value) implements Result<T> {}

record Err<T>(String code, String message)
        implements Result<T> {}
~~~

Với cách mô hình này:

~~~java
Result<Long> success = new Ok<>(25_000L);

Result<Long> failure =
        new Err<>("INVALID_PRICE", "Giá không hợp lệ");
~~~

`Result<Long>` có hai trường hợp: một giá trị `Long` hoặc thông tin lỗi. Tên kiểu có thể khác `Outcome`, `Either`, `Validated` tùy thư viện. Điều quan trọng là **ngữ nghĩa của các biến thể và hợp đồng xử lý**, không chỉ tên `Result`.

Có thể dùng một hàm bậc cao để **gấp** (*fold*) hai trường hợp trong Java 17:

~~~java
import java.util.function.BiFunction;
import java.util.function.Function;

static <T, R> R foldResult(
        Result<T> result,
        Function<? super T, ? extends R> onOk,
        BiFunction<String, String, ? extends R> onErr
) {
    if (result instanceof Ok<?> ok) {
        @SuppressWarnings("unchecked")
        T value = (T) ok.value();
        return onOk.apply(value);
    }

    if (result instanceof Err<?> err) {
        return onErr.apply(err.code(), err.message());
    }

    throw new IllegalStateException("Thiếu biến thể Result");
}
~~~

**Lưu ý về generic type erasure:** ở runtime, Java không giữ đầy đủ kiểu tham số `T` của `Result<T>`; đoạn minh họa ở trên cần cast trong nhánh `Ok<?>`. Với một API sản phẩm, có thể chuyển `fold` thành **phương thức trừu tượng của chính `Result<T>`** rồi hiện thực ở `Ok<T>`/`Err<T>` để tránh cast tại nhiều điểm gọi, hoặc dùng pattern switch của Java 21 tùy thiết kế.

### Functor và Monad liên quan thế nào?

Với kết quả thành công, ta có thể viết `map` để áp dụng một hàm thuần lên `T`, còn `Err` giữ nguyên lỗi. Với `flatMap`, callback có dạng `T -> Result<U>`; nó được gọi **chỉ khi đầu vào thành công** và dùng kết quả đó làm bước tiếp theo.

Cấu trúc dữ liệu sealed giúp phân biệt `Ok` và `Err`, nhưng các **định luật Functor/Monad** còn phụ thuộc cách cài đặt `map`, `flatMap`, `pure` và quan hệ tương đương của kết quả. **Có `sealed` không tự động có một Monad hợp luật.**

## 13. So sánh sealed hierarchy với enum

Java đã có `enum` từ trước. Khi nào cần `sealed` thay vì enum?

~~~java
enum OrderPhase {
    CREATED,
    PAID,
    CANCELLED
}
~~~

`enum` phù hợp khi các lựa chọn là **những hằng định danh** và hầu như không cần dữ liệu riêng theo từng trường hợp.

Nhưng nếu mỗi trường hợp phải mang thông tin khác nhau:

~~~text
OrderStatus
  CREATED(createdAt)
  PAID(receiptId, paidAt)
  CANCELLED(reason, cancelledAt)
~~~

thì sealed + record có thể biểu diễn rõ hơn:

~~~java
sealed interface OrderStatus
        permits Created, Paid, Cancelled {}

record Created(long createdAt) implements OrderStatus {}

record Paid(String receiptId, long paidAt)
        implements OrderStatus {}

record Cancelled(String reason, long cancelledAt)
        implements OrderStatus {}
~~~

| Tiêu chí | `enum` | `sealed interface` + record |
| --- | --- | --- |
| Số loại trường hợp | Hữu hạn | Có thể giới hạn hữu hạn các nhánh |
| Số giá trị ứng với một trường hợp | Thường một hằng enum cho mỗi tên | Có thể tạo nhiều bản ghi cùng biến thể |
| Dữ liệu riêng theo biến thể | Có thể có trường/constructor/phương thức, nhưng thường kém linh hoạt cho payload khác dạng | Tự nhiên: mỗi record có các trường riêng |
| Mở rộng tập trường hợp | Thêm enum constant | Thêm subtype và cập nhật `permits` |
| Kiểm tra `switch` exhaustive | Có với `switch expression` phù hợp | Có với pattern `switch` Java 21 phù hợp |
| Hợp với trạng thái đơn giản | Rất tốt | Có thể quá phức tạp |
| Hợp với lựa chọn kèm payload đa dạng | Dùng được nhưng có thể rườm rà | Thường rõ ràng hơn |

**Đừng dùng sealed chỉ để thay một enum ba hằng không có dữ liệu riêng.** Mức trừu tượng nên tương xứng với yêu cầu.

## 14. Sealed khác gì lớp cơ sở mở thông thường?

Với một interface không sealed:

~~~java
interface Notification {}
~~~

bất kỳ lớp phù hợp nào có thể `implements Notification` theo quy tắc truy cập thông thường. Đó là **hợp đồng mở**: thư viện và người dùng có thể bổ sung các kiểu thông báo mới.

Với `sealed interface Notification permits EmailNotification, SmsNotification`, tác giả thư viện nắm quyền kiểm soát những kiểu nào được hiện thực trực tiếp. Đây là **hợp đồng đóng có chủ đích**.

Sự khác biệt là một lựa chọn kiến trúc:

- **Mô hình đóng** phù hợp khi số biến thể thuộc một miền rõ ràng, muốn phân tích đầy đủ và muốn kiểm soát tính nhất quán.
- **Mô hình mở** phù hợp với extension point, plugin, nhà cung cấp tích hợp hoặc cơ chế mà người dùng thư viện cần tự bổ sung implementation.

Nếu một giao diện được thiết kế để bên thứ ba viết plugin, biến nó thành sealed có thể **phá vỡ khả năng mở rộng**. Có thể dùng một nhánh `non-sealed` cho phần mở rộng, nhưng lúc đó phải chấp nhận tính đóng bị giới hạn.

## 15. Tiến hóa API: thêm một biến thể có thể làm lộ chỗ xử lý thiếu

Giả sử phiên bản đầu chỉ có:

~~~text
Fulfillment = Pickup | Courier | Digital
~~~

Phiên bản sau thêm:

~~~text
ScheduledCourier(address, timeWindow)
~~~

Những thay đổi cần xem xét:

1. Cập nhật `permits` của kiểu cơ sở và khai báo record tương ứng.
2. Bổ sung quy tắc xác thực dữ liệu của biến thể mới.
3. Xem lại các hàm phân loại, tính phí, tạo nhãn, lưu dữ liệu và chuyển đổi từ DTO.
4. Với Java 21, kiểm tra lại các `switch expression` exhaustive **không dùng default che trường hợp**, vì trình biên dịch có thể báo nhánh còn thiếu khi biên dịch lại.
5. Với Java 17, rà soát các chuỗi `instanceof` và kiểm thử, vì compiler chưa kiểm tra exhaustive cho chuỗi điều kiện đó.
6. Xem xét tương thích với mã đã biên dịch, thư viện bên ngoài và dữ liệu serialize; không mặc định rằng thêm biến thể luôn là thay đổi tương thích.

**Có chủ đích từ đầu:** bạn muốn thêm trường hợp mới thường xuyên, hay muốn thêm phép xử lý mới thường xuyên? Với mô hình đóng bằng sealed, **thêm hàm xử lý mới** thường thuận tiện; **thêm biến thể mới** đòi rà soát các phép xử lý exhaustive. Đây là một trong những đánh đổi cơ bản của thiết kế dữ liệu đại số.

### Không được xem lỗi biên dịch là bất lợi hoàn toàn

Khi thêm một biến thể làm các `switch` chưa đủ case bị báo lỗi, điều đó là một **tín hiệu bảo trì hữu ích**: có những chỗ cần quyết định ý nghĩa của biến thể mới. Bỏ `default` không chỉ là vấn đề cú pháp, mà là cách dùng hệ thống kiểu như một danh sách kiểm tra nghĩa vụ nghiệp vụ.

## 16. Bất biến, null và giới hạn của record

`record` rất hợp để chứa dữ liệu của mỗi biến thể, nhưng **record không đồng nghĩa với bất biến sâu**.

~~~java
import java.util.List;

record Batch(List<String> ids) {
    Batch {
        ids = List.copyOf(ids);
    }
}
~~~

`List.copyOf` giúp đối tượng `Batch` không giữ trực tiếp một danh sách thay đổi được do người gọi đưa vào. Tuy nhiên, nếu phần tử của danh sách là **đối tượng mutable**, chúng vẫn có thể thay đổi qua tham chiếu khác. Ví dụ trên dùng `String` nên an toàn hơn về mặt bất biến phần tử.

Cần phân biệt:

- **Sealed**: giới hạn các lớp/interface được kế thừa trực tiếp.
- **Record**: biểu diễn lớp dữ liệu với các thành phần rõ ràng; trường instance là `final`, nhưng giá trị tham chiếu có thể trỏ tới đối tượng mutable.
- **Constructor/validator**: kiểm tra bất biến như trường không null, chuỗi không rỗng, số tiền không âm.
- **Đóng gói và bản sao phòng vệ**: bảo vệ snapshot khỏi mutation qua tham chiếu dùng chung.

Ví dụ `Pickup(null)` có thể bị constructor kiểm tra rồi ném lỗi, nhưng nếu constructor không kiểm tra, sealed **không tự loại bỏ null bên trong record**. Tương tự, Java cho phép biến tham chiếu thuộc `Fulfillment` mang `null`, bất kể hệ phân cấp có sealed hay không.

Khi dữ liệu đến từ HTTP, JSON hoặc database, cần xác thực/chuẩn hóa nó **trước hoặc trong quá trình tạo record**, không chỉ tin vào kiểu mà khung deserialization trả về.

## 17. Ranh giới dữ liệu ngoài: parse rồi mới tạo biến thể

Trong ứng dụng thật, dữ liệu giao hàng có thể đến dưới dạng DTO gồm trường `kind` và những trường tùy chọn. Không nên để DTO thô trở thành miền nghiệp vụ vĩnh viễn.

~~~text
JSON / HTTP request
     |
     v
DTO (kind + các trường có thể thiếu)
     |
     | parse, validate, normalize
     v
Fulfillment (sealed + record)
     |
     | hàm nghiệp vụ thuần
     v
Nhãn giao hàng / phí / kết quả
     |
     v
Adapter: database, email, API
~~~

Ví dụ ranh giới cơ bản:

~~~java
record FulfillmentRequest(
        String kind,
        String storeId,
        String address,
        String city,
        String recipient,
        String email
) {}

static Fulfillment parseFulfillment(
        FulfillmentRequest request
) {
    Objects.requireNonNull(request, "request");

    if ("pickup".equals(request.kind())) {
        return new Pickup(request.storeId());
    }

    if ("courier".equals(request.kind())) {
        return new Courier(
                new Address(request.address(), request.city()),
                request.recipient()
        );
    }

    if ("digital".equals(request.kind())) {
        return new Digital(request.email());
    }

    throw new IllegalArgumentException(
            "Loại hình nhận hàng không được hỗ trợ");
}
~~~

Đoạn mã dùng exception cho đầu vào không hợp lệ để tập trung vào mô hình sealed. Một API cần hiển thị lỗi cho người dùng có thể chọn **`Result<Fulfillment, ValidationError>`** và tích lũy lỗi từng trường thay vì ném exception khi kiểm tra.

Sau khi tạo thành công `Fulfillment`, các hàm nghiệp vụ có thể dựa trên những điều kiện mà constructor đã thực sự kiểm tra. Tuy nhiên, hãy cẩn thận với các phương thức đọc dữ liệu ngoài hoặc kiểm tra phụ thuộc thời gian: việc loại hàng còn tồn, phân quyền, giao dịch và trạng thái mạng không thể chỉ được chứng minh bởi một giá trị sealed đã tạo trước đó.

## 18. Không đồng nhất sealed với một kiểu lỗi hoàn chỉnh

Một sealed `Result<T>` có thể mô tả `Ok` và `Err`, nhưng **không tự bắt ngoại lệ, không tự quản lý I/O hoặc timeout**. Ví dụ:

~~~java
static Result<Long> parsePositive(String raw) {
    try {
        long value = Long.parseLong(raw);
        if (value <= 0) {
            return new Err<>("NOT_POSITIVE", "Phải lớn hơn 0");
        }
        return new Ok<>(value);
    } catch (NumberFormatException ex) {
        return new Err<>("INVALID_NUMBER", "Không phải số nguyên long");
    }
}
~~~

Ở đây, lỗi cú pháp số được chuyển thành một biến thể `Err`, còn thành công thành `Ok`. Với `null`, `Long.parseLong` ném `NumberFormatException`, nên nhánh `catch` ở ví dụ cũng chuyển trường hợp này thành `Err`. Nếu nghiệp vụ cần phân biệt **không cung cấp đầu vào** với **chuỗi đã cung cấp nhưng sai cú pháp**, hãy kiểm tra `null` riêng trước khi gọi, rồi trả những mã lỗi khác nhau.

Cũng vậy, khi hàm vừa gọi mạng vừa trả `Result<T>`, nó vẫn có tác dụng phụ mạng. **Biểu diễn các trường hợp kết quả bằng kiểu tổng** và **quản lý hiệu ứng thực thi** là hai trách nhiệm khác nhau.

## 19. Kiểm thử thiết kế theo các trường hợp

Các mô hình sealed thuận lợi cho kiểu kiểm thử **mỗi biến thể một tập hành vi**. Với `Fulfillment`, nên kiểm tra:

| Dữ liệu/biến thể | Điều cần xác minh |
| --- | --- |
| `Pickup("HN-01")` | Có storeId, nhãn nhận tại quầy và phí phù hợp |
| `Courier(Address(...), "Lan")` | Có địa chỉ và người nhận; phí theo đúng quy tắc |
| `Digital("user@example.com")` | Không yêu cầu địa chỉ giao hàng |
| StoreId chỉ gồm dấu cách | Constructor từ chối theo hợp đồng |
| Địa chỉ thiếu thành phố | Constructor từ chối theo hợp đồng |
| `null` làm selector | Chính sách null được xử lý rõ |
| Thêm biến thể mới | Những nơi dùng `switch` và hàm kiểm tra được rà soát |

Với `ReserveOutcome`, có ba hướng kiểm thử tương ứng:

~~~java
ReserveOutcome ok = reserve(new Stock(10), 3);
ReserveOutcome shortage = reserve(new Stock(2), 3);
ReserveOutcome bad = reserve(new Stock(10), -1);

System.out.println(ok instanceof Reserved);           // true
System.out.println(shortage instanceof OutOfStock);    // true
System.out.println(bad instanceof InvalidQuantity);    // true
~~~

Để kiểm thử **tính thuần**, còn phải xác minh các snapshot cũ không bị sửa và cùng đầu vào có cùng kết quả theo nội dung. Để kiểm thử **trình biên dịch** khi thêm biến thể, cần xây dựng với JDK tương ứng; không nên chỉ dựa vào một bộ kiểm thử runtime khi thiết kế API thay đổi.

## 20. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Sealed có nghĩa chỉ có vài đối tượng được tạo.” | Sealed giới hạn **những kiểu con được phép**, không giới hạn số instance. |
| “Một record tự động là lớp con được phép của mọi sealed interface.” | Phải hiện thực trực tiếp một interface cho phép kiểu đó; record không được tự ý vượt `permits`. |
| “Sealed tự đảm bảo mọi dữ liệu đều hợp lệ.” | Các constructor, validator và quy tắc miền vẫn cần được thiết kế. |
| “Sealed làm object bất biến sâu.” | Không; dữ liệu mutable bên trong vẫn có thể thay đổi. |
| “Java 17 có switch pattern matching chính thức như Java 21.” | Không; Java 17 dùng `instanceof` chính thức, còn pattern switch ở dạng preview. |
| “`non-sealed` vẫn đóng mọi nhánh phía dưới.” | `non-sealed` mở tiếp khả năng kế thừa/hiện thực từ nhánh đó. |
| “Mọi sealed type nên có `default` trong switch.” | Nếu cần exhaustive, `default` có thể che nhánh mới bị bỏ sót. |
| “Thêm biến thể mới không ảnh hưởng API.” | Các phép phân nhánh, serialize, kiểm thử và đối tác dùng API có thể phải thay đổi. |
| “Sealed thay thế được enum trong mọi tình huống.” | Enum thường đơn giản hơn với tập hằng không có payload riêng. |
| “Sealed tự làm phép tính thuần.” | Tác dụng phụ phụ thuộc hành vi hàm, không phụ thuộc modifier sealed. |
| “Dùng Result sealed là không cần kiểm soát ngoại lệ.” | Vẫn cần chính sách lỗi runtime, I/O, hủy, retry và đồng thời. |

## 21. Bài tập vận dụng

**Bài 1 — chuyển mô hình cờ thành kiểu tổng.** Một DTO thanh toán có `boolean byCard`, `String cardToken`, `String bankAccount` và nhiều giá trị `null`. Hãy thiết kế một `sealed interface PaymentMethod` với hai record `CardPayment` và `BankTransfer`. Giải thích những tổ hợp không hợp lệ đã được loại bỏ.

**Bài 2 — hiểu `permits`.** Viết `sealed interface Command permits Create, Delete` và hai record tương ứng. Thử thêm `record Update(...) implements Command` mà không đổi `permits`. Vì sao trình biên dịch từ chối?

**Bài 3 — lựa chọn `final`, `sealed`, `non-sealed`.** Một hệ Event có `Login` đóng, `SystemEvent` cần hai subtype con, và `PluginEvent` cho bên ngoài hiện thực thêm. Chọn modifier phù hợp cho từng nhánh và lý giải đánh đổi tính exhaustive.

**Bài 4 — sealed class hay interface?** Với các trạng thái tác vụ có chung `taskId` và constructor kiểm tra `taskId`, khi nào dùng `abstract sealed class` hợp lý? Khi nào `sealed interface` + record giúp mô hình đơn giản hơn?

**Bài 5 — phân nhánh trong Java 17.** Viết hàm `describe(ReserveOutcome)` bằng `instanceof` pattern matching. Tại sao cần một nhánh kết thúc bảo vệ hoặc kiểm thử khi thêm subtype mới?

**Bài 6 — switch Java 21.** Viết `switch expression` trả về nhãn cho `Pickup`, `Courier` và `Digital`, không dùng `default`. Khi bổ sung một subtype `ScheduledCourier`, compiler giúp phát hiện vấn đề nào khi biên dịch lại?

**Bài 7 — null và bất biến.** Vì sao `sealed interface Fulfillment` không ngăn biến `Fulfillment f = null`? Tại sao một record chứa `List<MutableItem>` không được xem là bất biến sâu? Nêu cách kiểm tra và sao chép dữ liệu tại ranh giới.

**Bài 8 — mô hình kết quả nghiệp vụ.** Dùng `ReserveOutcome` để biểu diễn: thành công và số lượng còn lại; thiếu hàng và số lượng có sẵn; số lượng yêu cầu sai. So sánh với thiết kế chỉ trả `boolean success` và có nhiều trường tùy chọn.

**Bài 9 — sealed và Monad.** Định nghĩa kiểu `Result<T>` có `Ok<T>` và `Err<T>`. Phác thảo `map` và `flatMap`; vì sao định nghĩa sealed chưa đủ để khẳng định các phép này tuân thủ luật Monad?

**Bài 10 — thiết kế API mở.** Một thư viện muốn người dùng tự cài `NotificationChannel` mới. Có nên sealed trực tiếp interface này không? Nếu chỉ muốn giữ một số biến thể nội bộ đóng nhưng vẫn hỗ trợ plugin, hãy đề xuất cấu trúc có nhánh mở.

**Bài 11 — điều kiện động.** Hai yêu cầu cùng gọi hàm `reserve(Stock(10), 7)` và đều nhận `Reserved`. Vì sao sealed và hàm thuần không bảo đảm tồn kho thật được trừ đúng? Nêu một chiến lược dùng transaction hoặc kiểm tra phiên bản.

**Gợi ý đối chiếu:** Bài 1 dùng `PaymentMethod = CardPayment(token) | BankTransfer(account)`; mỗi biến thể chứa trường bắt buộc riêng, vẫn cần kiểm tra chuỗi. Bài 2 subtype mới chưa có trong `permits` nên không được implement trực tiếp. Bài 3 `Login` final/record, `SystemEvent` sealed, `PluginEvent` non-sealed; nhánh mở không đóng kín subtype cụ thể. Bài 4 sealed class khi chia sẻ trạng thái/constructor; interface thuận tiện cho record. Bài 5 Java 17 không tự kiểm tra exhaustive cho chuỗi `if instanceof`. Bài 6 switch không default giúp cảnh báo trường hợp mới còn thiếu. Bài 7 dùng kiểm tra null, constructor hợp lệ và bản sao phòng vệ/bất biến phần tử. Bài 8 ba biến thể có payload phù hợp, không cần cờ `success` kèm trường mơ hồ. Bài 9 cần định nghĩa phép toán và luật hành vi, không chỉ cấu trúc dữ liệu. Bài 10 ưu tiên interface mở hoặc nhánh `non-sealed` có chủ đích. Bài 11 cần đồng bộ ở nguồn dữ liệu, không chỉ kiểm tra trên snapshot.

---

**Ghi nhớ:** `sealed class` và `sealed interface` giúp Java mô hình hóa **một tập lựa chọn có kiểm soát** bằng cách giới hạn các subtype trực tiếp. `sealed interface` kết hợp `record` là cách tự nhiên để biểu diễn kiểu tổng: mỗi biến thể có dữ liệu và bất biến riêng, còn các hàm thuần có thể xử lý chúng theo từng trường hợp. Java 17 hỗ trợ pattern matching với `instanceof`; Java 21 cho phép pattern `switch` kiểm tra đầy đủ những trường hợp phù hợp của một sealed hierarchy. Tuy nhiên, **sealing không thay thế validation, bất biến sâu, quản lý I/O, đồng thời hay thiết kế khả năng mở rộng API**.
