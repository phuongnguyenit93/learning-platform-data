# Chọn đối tượng thật, fake, stub hoặc mock theo mục tiêu kiểm thử

## 1. Bắt đầu từ điều cần chứng minh

Trong unit test Java, một phụ thuộc có thể là đối tượng thật của ứng dụng, hoặc được thay bằng một **test double** để kiểm soát dữ liệu và tác động bên ngoài. Chọn sai loại thường dẫn đến hai vấn đề: test dựng quá nhiều mock dù đối tượng thật chạy rất tốt, hoặc test chỉ xác nhận lời gọi mà không chứng minh trạng thái nghiệp vụ.

Module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING** thực hành cách cô lập phụ thuộc bằng test double và Mockito, từ stubbing, argument matcher đến verify và ArgumentCaptor. Bài này tập trung vào quyết định đầu tiên: với mỗi cộng tác viên, nên dùng đối tượng thật, fake, stub hay mock để test diễn đạt đúng mục tiêu?

Hãy đặt câu hỏi theo thứ tự:

1. Đối tượng thật có chạy nhanh, ổn định và không gây I/O hoặc tác dụng phụ khó kiểm soát không? Nếu có, ưu tiên dùng đối tượng thật.
2. Cần một phiên bản thay thế có trạng thái và hành vi đơn giản để quan sát kết quả không? Dùng fake.
3. Cần ép phụ thuộc trả về một phản hồi cụ thể để đi vào nhánh đang kiểm thử không? Dùng stub.
4. Cần xác nhận một hành động qua ranh giới phụ thuộc đã xảy ra với tham số hoặc số lần phù hợp không? Dùng mock.
5. Chỉ cân nhắc spy khi cần bọc một đối tượng thật vì một lý do cụ thể; đây không phải lựa chọn mặc định.

Các vai trò có thể kết hợp trong cùng một test. Điều quan trọng là mỗi test double phải có lý do rõ ràng gắn với điều test cần chứng minh.

## 2. Phân biệt các lựa chọn

### Đối tượng thật (real object)

Đây là implementation thực tế của ứng dụng, được khởi tạo và sử dụng trực tiếp trong test. Ví dụ thường gặp là bộ tính tiền thuần túy, bộ chuyển đổi dữ liệu, value object hoặc chính đối tượng domain.

Dùng đối tượng thật khi:

- Logic có tính xác định: cùng đầu vào tạo cùng đầu ra.
- Việc khởi tạo nhẹ, không cần mạng, database, hệ thống tệp hoặc đồng hồ thật.
- Hành vi của lớp là một phần nội dung cần kiểm tra.
- Không cần thay đổi phản hồi của phụ thuộc để đi vào một nhánh đặc biệt.

Ưu điểm lớn là test chạy trên hành vi thật và ít phụ thuộc vào cấu trúc nội bộ. Nếu một bộ tính tổng bị mock, test dịch vụ có thể bỏ qua chính lỗi trong bộ tính tổng. Khi logic đủ nhỏ và ổn định, hãy để nó chạy thật.

Không nên dùng đối tượng thật nếu việc tạo nó mở kết nối tới dịch vụ ngoài, đọc dữ liệu môi trường, phụ thuộc thời gian thực hoặc gây ra tác dụng phụ khó hoàn nguyên. Trong trường hợp đó, hãy giữ đối tượng thật ở lớp đang kiểm thử và thay thế ranh giới I/O.

### Fake

Fake là một implementation thay thế có thể chạy được, có hành vi và thường có trạng thái, nhưng được đơn giản hóa cho mục đích test. Ví dụ điển hình là repository trong bộ nhớ thay cho repository dùng database.

Fake phù hợp khi test cần:

- Ghi nhận thay đổi để đọc trạng thái sau thao tác.
- Mô phỏng một hợp đồng nhỏ của phụ thuộc, chẳng hạn lưu và tìm bản ghi.
- Chạy nhiều bước trên cùng một phụ thuộc mà không phải cấu hình lại từng lời gọi.
- Tái sử dụng một implementation test đơn giản trong nhiều test.

Fake không nhất thiết mô phỏng toàn bộ database hay hệ thống thật. Nó chỉ cần thực hiện đúng phần hợp đồng mà test sử dụng. Tuy vậy, fake phải đủ trung thực ở các quy tắc quan trọng: khóa trùng, giới hạn số lượng, thứ tự hoặc tính nhất quán nếu các quy tắc đó thuộc phạm vi test.

Một fake quá phức tạp có thể trở thành một hệ thống thứ hai cần bảo trì. Khi fake bắt đầu tái tạo transaction, locking, query planner hoặc logic nghiệp vụ lớn, hãy cân nhắc integration test với implementation thật.

### Stub

Stub cung cấp phản hồi đã định trước cho lời gọi của đối tượng đang kiểm thử. Nó giúp kiểm soát đầu vào gián tiếp, ví dụ ép cổng thanh toán trả về thành công hoặc bị từ chối.

Stub phù hợp khi:

- Muốn kiểm tra một nhánh thành công, thất bại hoặc trường hợp biên.
- Phản hồi đến từ phụ thuộc mà test không cần xác minh lời gọi.
- Không cần trạng thái phức tạp; một vài câu trả lời cố định là đủ.

Với Mockito, một mock được cấu hình bằng stubbing có thể đóng vai trò stub:

~~~java
PaymentGateway payments = mock(PaymentGateway.class);

when(payments.charge("ORD-1", 2_500L))
    .thenReturn(PaymentResult.approved("PAY-1"));
~~~

Dòng cấu hình trên chỉ quy định phản hồi của phụ thuộc. Nó chưa chứng minh test đã gọi cổng thanh toán, cũng chưa chứng minh dịch vụ xử lý kết quả đúng. Các điều đó phải được kiểm tra bằng assertion hoặc verify phù hợp.

Stub thường không cần ghi nhớ lịch sử lời gọi. Nếu test bắt đầu phải cấu hình nhiều chuỗi phản hồi, nhiều trạng thái chuyển tiếp và nhiều quy tắc phụ thuộc, một fake có thể dễ đọc và gần với cách sử dụng thật hơn.

### Mock

Mock là đối tượng test double được dùng để quan sát và xác minh tương tác. Test đặt kỳ vọng về một lời gọi có ý nghĩa: gửi thông báo, phát sự kiện, gọi cổng thanh toán hoặc yêu cầu một dịch vụ ngoài thực hiện hành động.

Mock phù hợp khi **việc gửi lệnh là một phần của hợp đồng cần kiểm tra**. Ví dụ, sau khi đơn được thanh toán thành công, hệ thống phải gửi email xác nhận đúng một lần. Ta có thể xác minh lời gọi đó bằng Mockito:

~~~java
OrderNotifier notifier = mock(OrderNotifier.class);

// Gọi service đang kiểm thử ở đây.

verify(notifier).sendConfirmation("ORD-1", "buyer@example.test");
~~~

Mock thường không phải lựa chọn tốt để thay mọi lớp trong hệ thống. Không cần mock value object, DTO, bộ tính toán thuần túy hoặc mọi phương thức nội bộ chỉ để tăng số lượng verify. Khi một test kiểm tra quá nhiều lời gọi không có ý nghĩa với người dùng hay ranh giới tích hợp, nó dễ thất bại khi refactor.

### Spy

Spy bọc một đối tượng thật và cho phép theo dõi hoặc thay thế một số lời gọi. Các phương thức chưa bị stub thường vẫn chạy implementation thật.

Spy có thể hữu ích khi phải làm việc với legacy code khó tách phụ thuộc hoặc khi chỉ một lời gọi cụ thể cần được thay thế. Tuy nhiên, spy thường khiến test phụ thuộc vào chi tiết nội bộ và có thể vô tình thực thi phương thức thật ngay trong lúc cấu hình stubbing.

Với spy, cú pháp sau có thể gọi phương thức thật khi thiết lập:

~~~java
when(spy.someMethod()).thenReturn(value);
~~~

Có thể dùng dạng sau để tránh gọi phương thức thật trong lúc stubbing:

~~~java
doReturn(value).when(spy).someMethod();
~~~

Nếu cần spy thường xuyên, hãy xem lại thiết kế để tách phụ thuộc qua constructor hoặc interface, rồi dùng fake hoặc mock ở ranh giới phù hợp. Spy là công cụ đặc biệt, không phải một cấp độ "mạnh hơn" của mock.

## 3. Bảng chọn nhanh

| Cần gì trong test? | Lựa chọn nên cân nhắc | Ví dụ |
| --- | --- | --- |
| Chạy logic thật, nhanh và xác định | Đối tượng thật | Bộ tính tổng, quy tắc domain |
| Đọc trạng thái sau nhiều thao tác | Fake | Kho hàng trong bộ nhớ, repository giả |
| Điều khiển phản hồi của phụ thuộc | Stub | Cổng thanh toán trả approved/declined |
| Xác minh hành động gửi ra ngoài | Mock | Gửi email, publish event |
| Bọc đối tượng thật để thay một phần hành vi | Spy, dùng hạn chế | Legacy collaborator khó tách |

Có thể nhớ ngắn gọn: **real để chạy logic; fake để có trạng thái; stub để điều khiển phản hồi; mock để kiểm tra tương tác.** Đây là quy tắc định hướng, không phải luật cứng. Một đối tượng Mockito tạo bằng hàm mock có thể được dùng như stub nếu test chỉ cấu hình câu trả lời; nó chỉ đóng vai trò mock xác minh tương tác khi test thực sự dùng verify để kiểm tra hành vi đó.

## 4. Ví dụ xuyên suốt: đặt hàng và giữ tồn kho

Giả sử một dịch vụ đặt hàng cần bốn cộng tác viên:

- Bộ tính tổng tiền là logic thuần túy của ứng dụng.
- Kho hàng cần giữ số lượng sau mỗi lần đặt và hoàn lại nếu thanh toán bị từ chối.
- Cổng thanh toán trả về kết quả chấp nhận hoặc từ chối.
- Bộ gửi thông báo phải gửi xác nhận khi đơn được thanh toán.

Ta chọn các vai trò như sau:

| Phụ thuộc | Lựa chọn | Lý do |
| --- | --- | --- |
| OrderTotalCalculator | Đối tượng thật | Phép tính xác định và là logic cần chạy |
| InventoryPort | Fake | Cần quan sát số lượng còn lại và thao tác hoàn kho |
| PaymentGateway | Stub qua Mockito | Cần ép nhánh thanh toán thành công hoặc bị từ chối |
| OrderNotifier | Mock qua Mockito | Cần xác nhận thông báo được gửi đúng lúc |

Ví dụ sử dụng Java 17+ (record), JUnit Jupiter 5 và Mockito. Các kiểu được đặt cùng một đoạn để dễ theo dõi; dự án thật có thể tách mỗi kiểu thành file riêng.

~~~java
record PurchaseRequest(
    String orderId,
    String sku,
    int quantity,
    long unitPriceCents,
    String email
) {}

record PaymentResult(boolean approved, String reference) {
    static PaymentResult approved(String reference) {
        return new PaymentResult(true, reference);
    }

    static PaymentResult declined(String reason) {
        return new PaymentResult(false, reason);
    }
}

record OrderReceipt(
    String orderId,
    long totalCents,
    String paymentReference
) {}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    PaymentResult charge(String orderId, long amountCents);
}

interface OrderNotifier {
    void sendConfirmation(String orderId, String email);
}

final class OrderTotalCalculator {
    long total(PurchaseRequest request) {
        if (request.quantity() <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        if (request.unitPriceCents() < 0) {
            throw new IllegalArgumentException("Price cannot be negative");
        }
        return Math.multiplyExact(
            request.quantity(), request.unitPriceCents()
        );
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String reason) {
        super("Payment declined: " + reason);
    }
}

final class OrderPlacementService {
    private final OrderTotalCalculator calculator;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderNotifier notifier;

    OrderPlacementService(
        OrderTotalCalculator calculator,
        InventoryPort inventory,
        PaymentGateway payments,
        OrderNotifier notifier
    ) {
        this.calculator = calculator;
        this.inventory = inventory;
        this.payments = payments;
        this.notifier = notifier;
    }

    OrderReceipt place(PurchaseRequest request) {
        long total = calculator.total(request);

        if (!inventory.reserve(request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        PaymentResult result =
            payments.charge(request.orderId(), total);

        if (!result.approved()) {
            inventory.release(request.sku(), request.quantity());
            throw new PaymentDeclinedException(result.reference());
        }

        notifier.sendConfirmation(request.orderId(), request.email());

        return new OrderReceipt(
            request.orderId(), total, result.reference()
        );
    }
}
~~~

Ví dụ này mô hình hóa kết quả thanh toán rõ ràng là approved hoặc declined. Nó chưa mô hình hóa timeout hay trạng thái không xác định của giao dịch ngoài; hệ thống thật cần hợp đồng xử lý các tình huống đó riêng.

## 5. Viết fake có trạng thái

Fake kho hàng giữ số lượng trong một map. Nó thực hiện một phần hợp đồng của kho hàng đủ cho test đặt hàng: giữ số lượng khi còn hàng, từ chối khi không đủ và hoàn lại khi cần.

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInventory implements InventoryPort {
    private final Map<String, Integer> quantities = new HashMap<>();

    InMemoryInventory(Map<String, Integer> initial) {
        quantities.putAll(initial);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int available = quantities.getOrDefault(sku, 0);
        if (quantity <= 0 || available < quantity) {
            return false;
        }
        quantities.put(sku, available - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        quantities.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return quantities.getOrDefault(sku, 0);
    }
}
~~~

Đây là fake vì nó có hành vi chạy được và giữ trạng thái giữa các lời gọi. Nó không chỉ trả về một giá trị cố định. Test có thể gọi dịch vụ đặt hàng rồi đọc số lượng còn lại để xác nhận kết quả.

Fake không chứng minh database thật lưu đúng, cũng không kiểm tra transaction, locking hay cấu hình ORM. Nó giúp unit test kiểm tra logic dịch vụ mà không cần database. Các thuộc tính của hạ tầng lưu trữ vẫn cần integration test.

## 6. Kết hợp real, fake, stub và mock trong một test

Test thành công dưới đây dùng cả bốn vai trò:

- Bộ tính tiền thật thực hiện phép tính.
- Fake inventory ghi nhận số lượng đã giữ.
- Mockito được cấu hình như stub để cổng thanh toán trả kết quả chấp nhận.
- Mock notifier được verify vì gửi xác nhận là hành động phải xảy ra.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderPlacementServiceTest {
    @Test
    void datHangThanhCongKhiThanhToanDuocChapNhan() {
        var calculator = new OrderTotalCalculator();
        var inventory = new InMemoryInventory(Map.of("BOOK-1", 5));
        var payments = mock(PaymentGateway.class);
        var notifier = mock(OrderNotifier.class);

        var request = new PurchaseRequest(
            "ORD-1", "BOOK-1", 2, 1_250L, "buyer@example.test"
        );

        when(payments.charge("ORD-1", 2_500L))
            .thenReturn(PaymentResult.approved("PAY-1"));

        var service = new OrderPlacementService(
            calculator, inventory, payments, notifier
        );

        OrderReceipt receipt = service.place(request);

        assertEquals(
            new OrderReceipt("ORD-1", 2_500L, "PAY-1"),
            receipt
        );
        assertEquals(3, inventory.available("BOOK-1"));
        verify(notifier).sendConfirmation(
            "ORD-1", "buyer@example.test"
        );
    }
}
~~~

Ba assertion/verification trên chứng minh ba điều khác nhau:

1. Biên nhận trả về đúng mã đơn, tổng tiền và mã thanh toán.
2. Số lượng trong fake giảm từ 5 xuống 3.
3. Thông báo xác nhận được gửi với đúng mã đơn và email.

Cấu hình stubbing cho cổng thanh toán chỉ tạo bối cảnh để chạy nhánh thành công. Nếu muốn khẳng định cổng thanh toán được gọi đúng một lần với tổng tiền đúng, đó là một yêu cầu tương tác riêng và có thể thêm verify tương ứng. Không cần thêm verify chỉ vì Mockito cho phép làm vậy.

## 7. Chọn stub để kiểm soát nhánh, fake để kiểm tra trạng thái

Khi thanh toán bị từ chối, test cần ép cổng thanh toán trả kết quả từ chối. Stub là lựa chọn gọn vì phản hồi là dữ liệu đầu vào gián tiếp của dịch vụ.

~~~java
@Test
void hoanKhoVaKhongGuiThongBaoKhiThanhToanBiTuChoi() {
    var calculator = new OrderTotalCalculator();
    var inventory = new InMemoryInventory(Map.of("BOOK-1", 5));
    var payments = mock(PaymentGateway.class);
    var notifier = mock(OrderNotifier.class);

    var request = new PurchaseRequest(
        "ORD-2", "BOOK-1", 2, 1_250L, "buyer@example.test"
    );

    when(payments.charge("ORD-2", 2_500L))
        .thenReturn(PaymentResult.declined("DECLINED"));

    var service = new OrderPlacementService(
        calculator, inventory, payments, notifier
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.place(request)
    );

    assertEquals(5, inventory.available("BOOK-1"));
    verify(notifier, never()).sendConfirmation(
        anyString(), anyString()
    );
}
~~~

Test này cần cả stub, fake và mock vì mỗi loại giải quyết một câu hỏi:

- Stub ép phụ thuộc vào kết quả bị từ chối.
- Fake cho thấy số lượng hàng đã được hoàn lại.
- Mock xác nhận không gửi thông báo xác nhận khi thanh toán thất bại.
- Assertion ngoại lệ xác nhận kết quả công khai của dịch vụ.

Nếu chỉ dùng mock inventory và verify reserve/release, test có thể chứng minh hai lời gọi đã diễn ra nhưng không tự chứng minh số lượng cuối cùng đúng. Fake khiến trạng thái đó có thể quan sát trực tiếp.

Một trường hợp khác là hết hàng. Khi fake từ chối giữ hàng, cổng thanh toán và bộ gửi thông báo không được gọi:

~~~java
@Test
void khongThanhToanKhiKhoHetHang() {
    var calculator = new OrderTotalCalculator();
    var inventory = new InMemoryInventory(Map.of("BOOK-1", 0));
    var payments = mock(PaymentGateway.class);
    var notifier = mock(OrderNotifier.class);

    var request = new PurchaseRequest(
        "ORD-3", "BOOK-1", 1, 1_250L, "buyer@example.test"
    );

    var service = new OrderPlacementService(
        calculator, inventory, payments, notifier
    );

    assertThrows(
        OutOfStockException.class,
        () -> service.place(request)
    );

    verifyNoInteractions(payments, notifier);
}
~~~

Ở đây, không tương tác là một ràng buộc có ý nghĩa: khi không giữ được hàng, hệ thống không được thu tiền hoặc gửi thông báo xác nhận. Phép kiểm tra này không cần áp dụng lên calculator hay inventory vì cả hai phải được gọi để xác định kết quả.

## 8. Khi nào nên dùng đối tượng thật?

Đối tượng thật thường là lựa chọn tốt nhất cho logic domain và các thành phần nhẹ:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class OrderTotalCalculatorTest {
    @Test
    void tinhTongTienTuSoLuongVaDonGia() {
        var calculator = new OrderTotalCalculator();
        var request = new PurchaseRequest(
            "ORD-4", "BOOK-1", 3, 1_250L, "buyer@example.test"
        );

        assertEquals(3_750L, calculator.total(request));
    }

    @Test
    void tuChoiSoLuongKhongHopLe() {
        var calculator = new OrderTotalCalculator();
        var request = new PurchaseRequest(
            "ORD-5", "BOOK-1", 0, 1_250L, "buyer@example.test"
        );

        assertThrows(
            IllegalArgumentException.class,
            () -> calculator.total(request)
        );
    }
}
~~~

Không có lợi ích khi mock bộ tính tiền rồi cấu hình nó trả về 3.750 trong test đang muốn kiểm tra chính phép tính đó. Làm vậy sẽ thay thế logic cần kiểm tra bằng một phản hồi giả lập, khiến lỗi trong implementation thật không được phát hiện.

Đối tượng thật cũng phù hợp với value object, comparator, parser thuần túy, validator xác định và collection trong bộ nhớ. Nếu đối tượng có thể khởi tạo nhanh, không phụ thuộc môi trường và không tạo tác dụng phụ, hãy thử dùng thật trước khi tạo test double.

## 9. Ranh giới cần giữ khi tạo test double

### Fake phải đơn giản và đáng tin

Fake chỉ nên mô phỏng các quy tắc mà test cần. Đừng sao chép nguyên implementation production vào fake; hai phiên bản có thể cùng mắc một lỗi và làm test tạo cảm giác an toàn giả.

Khi fake được tái sử dụng rộng rãi, hãy cân nhắc contract test: chạy cùng một tập kiểm tra hợp đồng trên fake và implementation thật (nếu có thể khởi tạo trong môi trường kiểm thử phù hợp). Điều này giúp phát hiện fake đã lệch khỏi hành vi được cam kết của phụ thuộc.

### Stub phải điều khiển đúng đầu vào gián tiếp

Stub nên cấu hình những phản hồi liên quan đến nhánh đang kiểm tra. Không cần stub mọi lời gọi nếu giá trị mặc định không ảnh hưởng đến hành vi. Ngược lại, không dựa vào giá trị mặc định của Mockito khi nó làm ý nghĩa test khó đọc; hãy cấu hình rõ phản hồi quan trọng.

Một stub đơn giản thường dễ hiểu hơn một chuỗi phản hồi dài. Nếu phụ thuộc cần nhớ nhiều bước và trạng thái để test chạy, hãy xem xét fake.

### Mock chỉ xác minh tương tác có ý nghĩa

Hãy mock các ranh giới mà lời gọi có tác dụng quan sát được: cổng thanh toán, gửi thông báo, phát sự kiện hoặc gọi dịch vụ ngoài. Chỉ xác minh tham số, số lần hoặc thứ tự khi đó là yêu cầu thực tế.

Tránh verify các phương thức getter, helper nội bộ hoặc từng bước tính toán. Việc đổi tên, tách lớp hoặc tối ưu thuật toán không nên làm test thất bại nếu hành vi công khai vẫn đúng.

### Spy cần có lý do cụ thể

Spy có thể hữu ích trong một số tình huống chuyển tiếp, nhưng thường cho thấy đối tượng có trách nhiệm quá rộng hoặc khó thay thế. Nếu một test phải spy vào chính đối tượng đang kiểm thử để điều khiển một phương thức nội bộ, hãy cân nhắc tách phần phụ thuộc đó thành một collaborator có hợp đồng rõ ràng.

## 10. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách chọn tốt hơn |
| --- | --- | --- |
| Mock mọi phụ thuộc | Test bị trói vào chi tiết triển khai | Dùng real cho logic nhẹ; chỉ thay ranh giới cần cô lập |
| Gọi một Mockito mock là stub trong mọi trường hợp | Tên API bị nhầm với vai trò trong test | Xem test đang cấu hình phản hồi hay xác minh tương tác |
| Dùng mock repository rồi verify save để kết luận dữ liệu đã lưu | Chỉ chứng minh lời gọi, không chứng minh trạng thái lưu trữ | Dùng fake để đọc trạng thái; dùng integration test cho database |
| Dùng fake cho mọi dịch vụ ngoài | Fake có thể mô phỏng quá nhiều hành vi và nhanh lệch thực tế | Fake cho hợp đồng nhỏ, integration/contract test cho hạ tầng |
| Dùng spy để gọi phương thức nội bộ | Test phụ thuộc vào cấu trúc lớp | Kiểm thử qua API công khai hoặc tách collaborator |
| Stub mọi lời gọi dù không ảnh hưởng | Test dài và khó đọc | Chỉ stub phản hồi quyết định nhánh đang kiểm tra |
| Verify mọi lời gọi sau mỗi test | Refactor hợp lệ có thể làm test hỏng | Verify tác dụng phụ và tương tác thuộc hợp đồng |

Một dấu hiệu hữu ích: nếu xóa một verify mà test vẫn kiểm tra đầy đủ hành vi được yêu cầu, verify đó có thể không cần thiết. Nếu thay mock bằng đối tượng thật làm test đơn giản hơn và ổn định hơn, hãy ưu tiên đối tượng thật.

## 11. Bài tập tự luyện

**Bài tập A — chọn đối tượng thật:** Viết test cho OrderTotalCalculator với số lượng 4 và đơn giá 2.000 cent. Giải thích vì sao không cần mock calculator.

**Bài tập B — chọn fake:** Mở rộng InMemoryInventory để kiểm tra hai lần giữ hàng liên tiếp. Xác nhận số lượng còn lại sau mỗi lần và khi lần giữ thứ hai vượt số lượng tồn.

**Bài tập C — chọn stub:** Viết test cho nhánh thanh toán thành công và bị từ chối bằng hai phản hồi khác nhau từ PaymentGateway. Phần nào là bối cảnh test, phần nào là assertion?

**Bài tập D — chọn mock:** Giả sử hợp đồng yêu cầu chỉ gửi email xác nhận sau khi thanh toán thành công. Viết verify cho trường hợp thành công và never cho trường hợp bị từ chối. Giải thích vì sao đây là tương tác thuộc hợp đồng.

**Bài tập E — xem xét spy:** Một test phải spy vào OrderPlacementService để stub phương thức calculateTotal nội bộ. Đề xuất cách tái cấu trúc để test có thể dùng đối tượng thật cho calculator và thay thế phụ thuộc qua constructor.

**Gợi ý tự đánh giá:** A chạy logic thật; B cần trạng thái nên fake phù hợp; C cần điều khiển phản hồi nên stub phù hợp; D cần chứng minh hành động gửi email nên mock phù hợp; E xem xét tách trách nhiệm và tiêm phụ thuộc thay vì dựa vào spy.

## 12. Checklist trước khi chốt test

- [ ] Tôi đã xác định hành vi nghiệp vụ cần chứng minh.
- [ ] Logic nhẹ và xác định đang được chạy bằng đối tượng thật.
- [ ] Fake chỉ mô phỏng phần hợp đồng cần thiết và cho phép quan sát trạng thái.
- [ ] Stub chỉ điều khiển các phản hồi cần thiết cho nhánh kiểm thử.
- [ ] Mock chỉ xác minh tương tác có ý nghĩa với hợp đồng.
- [ ] Spy (nếu có) giải quyết một trở ngại cụ thể và chưa có cách tách phụ thuộc đơn giản hơn.
- [ ] Test có assertion về kết quả hoặc trạng thái, không chỉ có phần cấu hình stubbing.
- [ ] Các verify không ràng buộc chi tiết triển khai có thể thay đổi khi refactor.

---

**Nguyên tắc thực hành:** Hãy chọn test double theo câu hỏi mà test cần trả lời. Dùng đối tượng thật để kiểm tra logic thật, fake để kiểm tra trạng thái qua một implementation đơn giản, stub để điều khiển phản hồi, và mock để xác minh tương tác quan trọng. Khi mỗi lựa chọn có một mục đích rõ ràng, test sẽ dễ đọc, có sức phát hiện lỗi và bền vững hơn khi code được refactor.
