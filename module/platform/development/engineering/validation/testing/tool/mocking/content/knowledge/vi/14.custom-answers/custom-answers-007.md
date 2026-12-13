# Kích hoạt callback thành công hoặc thất bại bằng `Answer`

## 1. Bài toán: mock nhận callback nhưng không tự phản hồi

Trong unit test Java, một service có thể truyền **callback** cho HTTP client, cổng thanh toán hoặc dịch vụ xử lý tác vụ để nhận kết quả sau này. Ví dụ:

~~~java
paymentClient.charge(request, new PaymentCallback() {
    @Override
    public void onSuccess(Receipt receipt) {
        orderStatus.markPaid(request.orderId(), receipt.transactionId());
    }

    @Override
    public void onFailure(String reason) {
        orderStatus.markFailed(request.orderId(), reason);
    }
});
~~~

Khi `paymentClient` là **mock Mockito**, phương thức `charge(...)` chưa được cấu hình mặc định **không chạy phần thân của client thật và cũng không tự gọi callback**. Mockito chỉ ghi nhận lời gọi. Vì vậy, nếu test muốn đi vào nhánh `onSuccess` hoặc `onFailure`, cần mô phỏng việc phụ thuộc phản hồi.

Một lựa chọn là **`Answer` tùy biến**: thay vì đơn thuần trả một giá trị cố định bằng `thenReturn(...)`, ta chỉ định một đoạn mã sẽ chạy khi lời gọi khớp stub xảy ra. Đoạn mã đó lấy callback từ danh sách đối số rồi chủ động gọi nhánh mong muốn.

Trong chương **Answer tùy biến**, chúng ta tập trung vào:

- Viết `doAnswer(...)` cho phương thức trả `void` có tham số callback.
- Dùng `InvocationOnMock.getArgument(...)` để lấy đúng callback do **đối tượng đang kiểm thử** truyền vào mock.
- Thiết lập hai kịch bản **thành công** và **thất bại**, giữ chúng độc lập trong các test.
- Phân biệt `Answer` kích hoạt callback ngay lúc gọi mock với `ArgumentCaptor` kích hoạt ở thời điểm test lựa chọn.
- Kiểm chứng tương tác vừa đủ, tránh tạo test phụ thuộc quá chặt vào thứ tự nội bộ khi refactor.

**Mục tiêu của unit test:** kiểm tra service xử lý thế nào *nếu* callback phản hồi thành công hoặc thất bại. Test này không chứng minh cổng thanh toán thật có giao tiếp mạng, thực hiện giao dịch hay giao callback chính xác.

## 2. `Answer` hoạt động ở thời điểm nào?

`org.mockito.stubbing.Answer<T>` là một interface chức năng có phương thức `T answer(InvocationOnMock invocation) throws Throwable`. Mockito gọi Answer **khi một lời gọi khớp stub được thực thi**.

Với một phương thức trả `void`:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);

    callback.onSuccess(new Receipt("TX-17"));
    return null; // charge(...) trả void.
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Đoạn trên giả định các interface/record và biến mock được khai báo như ví dụ đầy đủ ở phần sau. Đây là chuỗi sự kiện:

~~~text
1. Test cấu hình doAnswer(...) cho mock paymentClient
                         |
2. Test gọi CheckoutService.pay("ORD-17", ...)
                         |
3. Service thật gọi paymentClient.charge(request, callback)
                         |
4. Mockito chạy Answer ngay trong lời gọi charge(...)
                         |
5. Answer lấy callback ở tham số thứ hai (chỉ số 1)
                         |
6. Answer gọi callback.onSuccess(new Receipt(...))
                         |
7. Callback thật gọi orderStatus.markPaid(...)
                         |
8. Answer trả null; charge(...) kết thúc; service.pay(...) trả về
~~~

Trong trường hợp này, callback được kích hoạt **đồng bộ, ngay trên luồng chạy test**, dù API thật có thể kích hoạt callback bất đồng bộ. Đây là mô phỏng có chủ đích để kiểm tra **nhánh logic** mà không tạo thread hay chờ thời gian thực.

### Vì sao dùng `doAnswer` thay vì `when(...).thenReturn(...)`?

Đối với một phương thức `void` như `charge(...)`, không thể đưa lời gọi vào `when(...)` để dùng `thenReturn(...)`:

~~~java
// Không biên dịch: charge(...) trả void.
// when(paymentClient.charge(request, callback)).thenReturn(...);
~~~

Mockito hỗ trợ họ API `do...when(...)` cho trường hợp này. `doAnswer(...).when(mock).method(...)` là cách thiết lập **hành vi khi phương thức void được gọi**. Phần `return null` ở cuối Answer đáp ứng kiểu trả về tham chiếu `Void`; nó **không phải** kết quả mà production code nhận được từ `charge(...)`.

## 3. Ví dụ JUnit 5/Mockito hoàn chỉnh

Giả sử quy tắc đơn hàng như sau:

1. Service từ chối mã đơn rỗng hoặc số tiền không dương.
2. Với yêu cầu hợp lệ, service truyền `PaymentRequest` và `PaymentCallback` cho `PaymentClient`.
3. Khi callback báo thành công, service lưu mã giao dịch và trạng thái đã thanh toán.
4. Khi callback báo thất bại, service ghi lý do từ chối, **không** ghi trạng thái đã thanh toán.

**`CheckoutService` là đối tượng thật**. `PaymentClient` và `OrderStatusPort` là các phụ thuộc được mock để test không gọi mạng hoặc database.

### Dependency kiểm thử

Ví dụ dùng **Java 17**, JUnit Jupiter và Mockito. Với Maven, các phần dependency sau có thể đặt trong `<dependencies>` của `pom.xml`:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Các phiên bản trên là **ví dụ được ghim**, không hàm ý phiên bản phát hành mới nhất. Dự án cần test runner hỗ trợ JUnit Jupiter, chẳng hạn phiên bản Maven Surefire phù hợp hoặc Gradle `useJUnitPlatform()`.

### Mã test tự chứa

Tạo file `src/test/java/demo/CallbackAnswerTest.java`:

~~~java
package demo;

import java.util.concurrent.atomic.AtomicReference;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CallbackAnswerTest {

    record PaymentRequest(String orderId, long amountCents) {}
    record Receipt(String transactionId) {}

    interface PaymentCallback {
        void onSuccess(Receipt receipt);
        void onFailure(String reason);
    }

    interface PaymentClient {
        void charge(PaymentRequest request, PaymentCallback callback);
    }

    interface OrderStatusPort {
        void markPaid(String orderId, String transactionId);
        void markFailed(String orderId, String reason);
    }

    static final class CheckoutService {
        private final PaymentClient paymentClient;
        private final OrderStatusPort orderStatus;

        CheckoutService(PaymentClient paymentClient,
                        OrderStatusPort orderStatus) {
            this.paymentClient = paymentClient;
            this.orderStatus = orderStatus;
        }

        void pay(String orderId, long amountCents) {
            if (orderId == null || orderId.isBlank()
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Thông tin thanh toán không hợp lệ");
            }

            PaymentRequest request =
                new PaymentRequest(orderId, amountCents);

            paymentClient.charge(request, new PaymentCallback() {
                @Override
                public void onSuccess(Receipt receipt) {
                    orderStatus.markPaid(
                        request.orderId(), receipt.transactionId());
                }

                @Override
                public void onFailure(String reason) {
                    orderStatus.markFailed(request.orderId(), reason);
                }
            });
        }
    }

    @Mock
    PaymentClient paymentClient;

    @Mock
    OrderStatusPort orderStatus;

    @Test
    void successAnswerTriggersPaidBranch() {
        doAnswer(invocation -> {
            PaymentCallback callback =
                invocation.getArgument(1, PaymentCallback.class);
            callback.onSuccess(new Receipt("TX-101"));
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-101", 125_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-101", 125_000L)),
            any(PaymentCallback.class));
        verify(orderStatus).markPaid("ORD-101", "TX-101");
        verify(orderStatus, never())
            .markFailed(anyString(), anyString());
    }

    @Test
    void failureAnswerTriggersRejectedBranch() {
        doAnswer(invocation -> {
            PaymentCallback callback =
                invocation.getArgument(1, PaymentCallback.class);
            callback.onFailure("INSUFFICIENT_FUNDS");
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-102", 300_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-102", 300_000L)),
            any(PaymentCallback.class));
        verify(orderStatus).markFailed(
            "ORD-102", "INSUFFICIENT_FUNDS");
        verify(orderStatus, never())
            .markPaid(anyString(), anyString());
    }

    @Test
    void unstubbedMockDoesNotTriggerAnyCallback() {
        // Không cấu hình doAnswer: mock void mặc định không phản hồi.
        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-103", 45_000L);

        verify(paymentClient).charge(
            eq(new PaymentRequest("ORD-103", 45_000L)),
            any(PaymentCallback.class));
        verifyNoInteractions(orderStatus);
    }

    @Test
    void invalidRequestDoesNotCallTheClient() {
        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        assertThrows(IllegalArgumentException.class,
            () -> service.pay(" ", 10_000L));

        verifyNoInteractions(paymentClient, orderStatus);
    }

    @Test
    void answerCanStoreCallbackForLaterTrigger() {
        AtomicReference<PaymentCallback> pending =
            new AtomicReference<>();

        doAnswer(invocation -> {
            pending.set(
                invocation.getArgument(1, PaymentCallback.class));
            return null;
        }).when(paymentClient).charge(
            any(PaymentRequest.class),
            any(PaymentCallback.class));

        CheckoutService service =
            new CheckoutService(paymentClient, orderStatus);

        service.pay("ORD-104", 42_000L);

        // Chưa gọi callback: service chưa ghi trạng thái.
        assertNotNull(pending.get());
        verifyNoInteractions(orderStatus);

        // Test chủ động chọn thời điểm nhận kết quả.
        pending.get().onSuccess(new Receipt("TX-104"));

        verify(orderStatus).markPaid("ORD-104", "TX-104");
    }
}
~~~

Các test trong ví dụ là **năm kịch bản độc lập**, không phải một chuỗi thao tác phải chạy theo thứ tự. `MockitoExtension` tạo mock mới cho từng phương thức test theo vòng đời mặc định của JUnit Jupiter.

Chạy trong dự án Maven đã có cấu hình Surefire phù hợp:

~~~powershell
mvn -Dtest=CallbackAnswerTest test
~~~

Kết quả kỳ vọng là **5 test, 0 failures, 0 errors**. Bài học này không yêu cầu chạy build của repository thực tế.

## 4. Phân tích hai `Answer`: thành công và thất bại

### Khi callback báo thành công

Đoạn chính:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

`invocation` là đối tượng `InvocationOnMock` đại diện cho **lời gọi hiện tại của mock**. Chữ ký `charge(PaymentRequest, PaymentCallback)` có hai tham số, được đánh chỉ số **0** và **1**:

| Chỉ số | Kiểu và giá trị lấy từ lời gọi | Dùng để làm gì? |
| --- | --- | --- |
| `0` | `PaymentRequest` | Xem dữ liệu lệnh thanh toán service truyền vào. |
| `1` | `PaymentCallback` | Gọi `onSuccess(...)` hoặc `onFailure(...)` để mô phỏng phản hồi. |

`getArgument(1, PaymentCallback.class)` lấy đúng object callback đã được service tạo; **không phải** một callback mock khác do test tự tạo. Khi gọi `onSuccess(...)`, phần thân callback thuộc service được chạy và gọi `orderStatus.markPaid(...)`.

Trong test thành công, `verify(paymentClient).charge(...)` xác nhận service gửi **đúng yêu cầu thanh toán**; `verify(orderStatus).markPaid(...)` xác nhận **tác động nghiệp vụ**; `never().markFailed(...)` đảm bảo không đi vào nhánh thất bại.

### Khi callback báo thất bại

Điểm khác biệt duy nhất về kích hoạt:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onFailure("INSUFFICIENT_FUNDS");
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Không cần sửa mã production để tạo lỗi. Test chỉ thay **hành vi của phụ thuộc** khi nhận callback. Việc gọi `onFailure(...)` mang ý nghĩa “client đã nhận yêu cầu và báo kết quả từ chối”, **khác với** việc bản thân lời gọi `charge(...)` ném exception. Hai tình huống có thể dẫn đến các nhánh xử lý khác nhau.

Nếu hợp đồng callback bảo đảm chỉ phản hồi một lần, mỗi test nên kích hoạt **một nhánh duy nhất**. Gọi cả `onSuccess` và `onFailure` trong một test không phải cách kiểm chứng hai nhánh độc lập, trừ khi đang cố ý kiểm thử hệ thống ứng phó callback bị gọi trùng.

## 5. Viết `Answer<Void>` thành một biến tái sử dụng

Lambda truyền cho `doAnswer(...)` chính là một implementation của `Answer`. Khi logic cấu hình hơi dài hoặc có ý định tái sử dụng, có thể đặt nó vào biến có kiểu:

~~~java
import org.mockito.stubbing.Answer;

Answer<Void> successAnswer = invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-SAMPLE"));
    return null;
};

doAnswer(successAnswer).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Đoạn này có thể đặt trong một phương thức test sử dụng các kiểu của `CallbackAnswerTest` ở phần 3. `Answer<Void>` mô tả rõ: method mock không có giá trị trả về, nhưng Answer vẫn có thể gây tác động phụ được kiểm soát.

Không cần tạo một lớp `Answer` riêng cho mỗi callback nhỏ. Dùng lambda tại chỗ khi nó chỉ gồm vài dòng và thể hiện rõ một kịch bản. Khi cách tạo dữ liệu chung xuất hiện ở nhiều test, có thể rút thành helper **đặt tên theo hành vi**, ví dụ `answerWithSuccessfulPayment("TX-101")`, nhưng tránh dựng framework mô phỏng riêng chỉ để thay vài lệnh Mockito.

## 6. `doAnswer` gọi ngay hay giữ callback để gọi sau?

Cả hai đều dùng `Answer` nhưng kiểm chứng các tình huống khác nhau:

| Kỹ thuật | Thời điểm callback chạy | Phù hợp khi |
| --- | --- | --- |
| `doAnswer` gọi `onSuccess` ngay trong lambda | Trong lúc service gọi `paymentClient.charge(...)`. | Muốn service nhận phản hồi tức thì để đi qua nhánh thành công/thất bại trong một bước Act. |
| `doAnswer` lưu callback vào `AtomicReference` | Sau khi `service.pay(...)` trả về, khi test tự gọi. | Cần kiểm tra trước phản hồi chưa có tác động hoặc mô phỏng phản hồi bị trì hoãn. |
| `ArgumentCaptor<PaymentCallback>` và `verify(...capture())` | Sau khi capture thành công, khi test tự gọi. | Cần lấy callback từ một lời gọi đã xảy ra mà không cần cấu hình stubbing. |

Với `AtomicReference` trong test thứ năm, Answer **chỉ lưu** callback:

~~~java
AtomicReference<PaymentCallback> pending =
    new AtomicReference<>();

doAnswer(invocation -> {
    pending.set(invocation.getArgument(1, PaymentCallback.class));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Khi service gọi client, Answer không thực thi callback. Sau `service.pay(...)`, test kiểm tra `verifyNoInteractions(orderStatus)` rồi mới gọi `pending.get().onSuccess(...)`. Điều này chứng minh service không cập nhật trạng thái **trước phản hồi**.

Ở test một luồng, `AtomicReference` chủ yếu là một ô lưu callback có thể thay đổi từ lambda; nó **không tự tạo xử lý bất đồng bộ**. Không suy ra thread-safety hay memory visibility của service thật chỉ từ kiểu `AtomicReference` trong test.

### So sánh với `ArgumentCaptor`

Với cùng mock `paymentClient`, thay vì cấu hình Answer, có thể thực hiện:

~~~java
ArgumentCaptor<PaymentCallback> captor =
    ArgumentCaptor.forClass(PaymentCallback.class);

service.pay("ORD-104", 42_000L);

verify(paymentClient).charge(
    eq(new PaymentRequest("ORD-104", 42_000L)),
    captor.capture());

verifyNoInteractions(orderStatus);
captor.getValue().onSuccess(new Receipt("TX-104"));
verify(orderStatus).markPaid("ORD-104", "TX-104");
~~~

Đây là **phương án thay thế trong một test riêng**, với `service` được khởi tạo bằng hai mock như phần 3; cần import `org.mockito.ArgumentCaptor`. `capture()` chỉ lấy đối số **sau lời gọi**, không tự chạy callback. Trong khi đó, `doAnswer` có thể kích hoạt callback ngay lúc mock được gọi. Hãy chọn theo **thời điểm cần mô phỏng**, không kết hợp hai kỹ thuật một cách vô ích.

## 7. Với phương thức có giá trị trả về: dùng `thenAnswer(...)`

Khi API trả giá trị ngay **và** nhận callback để thông báo sau, `when(...).thenAnswer(...)` thường thích hợp:

~~~java
interface AsyncSubmitPort {
    String submit(
        String orderId,
        java.util.function.Consumer<Boolean> callback);
}

AsyncSubmitPort port = mock(AsyncSubmitPort.class);

when(port.submit(eq("ORD-20"), any()))
    .thenAnswer(invocation -> {
        java.util.function.Consumer<Boolean> callback =
            invocation.getArgument(1);
        callback.accept(true);
        return "REQUEST-20";
    });
~~~

Đoạn trên là ví dụ minh họa riêng. Khi gọi `port.submit("ORD-20", callback)`:

- `callback.accept(true)` được thực thi khi mock nhận lời gọi;
- phương thức `submit(...)` sau đó trả chuỗi `"REQUEST-20"` cho người gọi.

Khác với `doAnswer` trên method `void`, ở đây **giá trị cuối cùng của lambda** phải phù hợp với kiểu trả về của phương thức `submit`. Nếu chỉ cần một giá trị trả về cố định và không cần gọi callback, `thenReturn("REQUEST-20")` là lựa chọn đơn giản hơn.

Trong Java, `thenAnswer(...)` còn hữu ích khi kết quả phụ thuộc vào các tham số đầu vào. Tuy nhiên, đừng viết logic nghiệp vụ quá phức tạp vào Answer đến mức mock bắt đầu mô phỏng cả hệ thống. Khi cần trạng thái liên tục và quy tắc đáng kể, một **fake** có chủ đích có thể dễ kiểm tra và bảo trì hơn.

## 8. Các nguyên tắc matcher khi cấu hình `Answer`

Trong ví dụ chính:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

Cả hai tham số đều dùng matcher. Nếu một đối số dùng matcher, **mọi đối số trong cùng lời gọi mock phải là matcher**. Ví dụ sau **sai**:

~~~java
// SAI: literal PaymentRequest kết hợp với any(...).
// doAnswer(answer).when(paymentClient).charge(
//     new PaymentRequest("ORD-101", 125_000L),
//     any(PaymentCallback.class));
~~~

Muốn chỉ phản hồi cho một yêu cầu cụ thể, dùng `eq(...)`:

~~~java
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onSuccess(new Receipt("TX-101"));
    return null;
}).when(paymentClient).charge(
    eq(new PaymentRequest("ORD-101", 125_000L)),
    any(PaymentCallback.class));
~~~

`any(PaymentCallback.class)` thường khớp đối tượng callback **khác `null`**. Nếu API cho phép `null`, cần chọn matcher khác đúng hợp đồng thay vì mặc định chấp nhận null. Một stub quá rộng có thể che giấu request sai; ngược lại, stub quá hẹp có thể không chạy Answer và khiến test thất bại ở một nhánh khác. Giải pháp là **stub vừa đủ để mở đường chạy**, sau đó dùng `verify(...)` hoặc `ArgumentCaptor` xác nhận request đúng với hợp đồng.

Trong test thành công, `verify(paymentClient).charge(eq(expectedRequest), any(PaymentCallback.class))` sử dụng `equals(...)` của Java `record` để so sánh hai `PaymentRequest` theo giá trị. Nếu cần kiểm tra payload phức tạp, có thể capture request và assert từng trường. Không cần verify mọi lời gọi getter hoặc helper nội bộ.

## 9. Phân biệt phản hồi thất bại qua callback với exception trực tiếp

Hai cách mô phỏng sau mang **ngữ nghĩa khác nhau**:

~~~java
// Cách A: client nhận lời gọi rồi thông báo kết quả thất bại.
doAnswer(invocation -> {
    PaymentCallback callback =
        invocation.getArgument(1, PaymentCallback.class);
    callback.onFailure("DECLINED");
    return null;
}).when(paymentClient).charge(
    any(PaymentRequest.class),
    any(PaymentCallback.class));
~~~

~~~java
// Cách B: chính phương thức charge(...) ném lỗi ngay lập tức.
doThrow(new IllegalStateException("Gateway disconnected"))
    .when(paymentClient)
    .charge(any(PaymentRequest.class), any(PaymentCallback.class));
~~~

Ở **cách A**, callback thật chạy và gọi `orderStatus.markFailed(...)`. Ở **cách B**, lời gọi `paymentClient.charge(...)` ném exception **trước khi có callback**, trừ khi service đã có logic bắt lỗi và tự chuyển thành trạng thái thất bại. `CheckoutService` trong ví dụ không bắt exception, nên exception sẽ truyền ra ngoài.

Không dùng `doThrow(...)` để thay thế kiểm tra nhánh `onFailure(...)`. Nếu ứng dụng phân biệt lỗi kết nối với thanh toán bị từ chối, cần có **hai kịch bản độc lập** với kết quả mong đợi khác nhau.

Nếu callback tự ném exception trong khi đang chạy từ `doAnswer`, exception cũng có thể thoát ngược qua lời gọi `charge(...)` và `service.pay(...)` trong test đồng bộ. Điều đó **khác** với lỗi xảy ra trên thread callback của client thật; mô phỏng này không tự kiểm chứng cơ chế xử lý exception bất đồng bộ.

## 10. Các lỗi thường gặp khi kích hoạt callback qua `Answer`

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `verify(orderStatus)` báo chưa được gọi | Stub `doAnswer` không khớp, chưa gọi service, hoặc Answer không kích hoạt callback. | Kiểm tra thứ tự Arrange–Act–Assert, đối số matcher và nhánh `onSuccess/onFailure`. |
| `ClassCastException` khi lấy callback | Sai vị trí hoặc kiểu trong `getArgument(...)`. | Đối chiếu chữ ký `charge(request, callback)`: callback ở chỉ số `1`. |
| `InvalidUseOfMatchersException` | Trộn giá trị thô với matcher trong cùng lời gọi `charge`. | Dùng `eq(...)` cho đối số cụ thể và matcher cho các đối số còn lại. |
| `verifyNoInteractions(orderStatus)` thất bại ngay sau `service.pay(...)` | `doAnswer` đã gọi callback **đồng bộ** trước khi service trả về. | Nếu cần kiểm tra trạng thái trước phản hồi, lưu callback để gọi sau hoặc dùng captor. |
| Test thành công và thất bại đều cập nhật | Test kích hoạt cả hai callback, hoặc service thiếu quy tắc loại trừ. | Tách hai test; bổ sung kiểm tra idempotency nếu hợp đồng cho phép phản hồi lặp. |
| `NullPointerException` trong callback | Test truyền dữ liệu phản hồi `null` hoặc thiếu trường cần thiết. | Tạo `Receipt` có dữ liệu hợp lệ hoặc viết test null chuyên biệt khi hợp đồng yêu cầu. |
| Dùng `when(mock.voidMethod(...))` | Method trả `void` không dùng được với `thenReturn/thenAnswer` theo cú pháp đó. | Dùng `doAnswer(...).when(mock).voidMethod(...)`. |
| Test chỉ pass khi chạy theo thứ tự | Chia sẻ mock, Answer hoặc callback giữa các test; phụ thuộc state cũ. | Dùng mock riêng theo vòng đời JUnit và cấu hình mỗi test độc lập. |
| Unit test xanh nhưng production gặp race/timeout | Callback trong Answer chạy đồng bộ, không có network/thread thật. | Bổ sung integration test hoặc test chuyên biệt cho bất đồng bộ, timeout và cạnh tranh. |

### Một vài thực hành giúp test bền vững

1. **Giữ Answer ngắn và dễ hiểu:** lấy callback, kích hoạt một phản hồi, trả `null` cho method void. Không đặt logic nghiệp vụ phức tạp vào mock.
2. **Chạy đối tượng thật, mock chỉ phụ thuộc:** không `@Mock` chính `CheckoutService` nếu mục tiêu là kiểm thử quy tắc của nó.
3. **Kiểm tra đúng ranh giới:** yêu cầu gửi `PaymentRequest` và trạng thái được cập nhật đúng; tránh verify toàn bộ lời gọi nội bộ.
4. **Không lạm dụng thứ tự:** chỉ dùng `InOrder` khi thứ tự callback/tác động là cam kết thực sự. Đừng ràng buộc test vào trình tự không có ý nghĩa nghiệp vụ.
5. **Không suy ra khả năng tích hợp:** mock trả lời theo dữ liệu giả lập. Contract test/integration test mới kiểm tra client thật có gọi callback, retry đúng, đảm bảo giao thức và thời điểm hay không.

## 11. Bài tập thực hành

Từ `CallbackAnswerTest` ở phần 3:

1. Trong test thành công, đổi `"TX-101"` trong `onSuccess(...)` thành `"TX-NEW"` nhưng giữ verification cũ. Quan sát Mockito báo không có lời gọi `markPaid(...)` với mã giao dịch mong đợi; sửa assertion cho phù hợp.
2. Trong test thất bại, đổi reason thành `"PAYMENT_DECLINED"` và xác minh service ghi nhận đúng reason, không ghi `markPaid`.
3. Bỏ cấu hình `doAnswer` ở test thành công và chạy lại. Giải thích vì sao `paymentClient.charge(...)` đã được gọi mà `orderStatus.markPaid(...)` vẫn chưa xảy ra.
4. Dùng `AtomicReference` trong test thứ năm để kích hoạt `onFailure("TIMEOUT")` **sau** khi đã xác minh chưa cập nhật trạng thái; so sánh với `doAnswer` gọi callback ngay trong phương thức.
5. Thử dùng `eq(new PaymentRequest("ORD-101", 125_000L))` thay cho matcher request rộng trong stubbing. Đổi mã đơn thực tế và quan sát điều gì xảy ra khi lời gọi không khớp. Lưu ý strict stubbing có thể báo stub không được dùng.
6. Viết thêm một test với `doThrow(...)` mô phỏng client ném exception trước phản hồi; xác nhận đây là nhánh khác với `onFailure(...)`.

**Tiêu chí hoàn thành:** người học phân biệt được `Answer` với `thenReturn`, lấy được callback bằng `getArgument(1, PaymentCallback.class)`, tự kích hoạt `onSuccess` hoặc `onFailure`, và biết chọn giữa `doAnswer` gọi ngay, `Answer` giữ callback để gọi sau, hoặc `ArgumentCaptor`.

**Ghi nhớ:** `doAnswer(...).when(mock).method(...)` biến **lời gọi đến mock** thành điểm kích hoạt callback do **service thật** cung cấp. Dùng `onSuccess` và `onFailure` để kiểm thử riêng từng nhánh nghiệp vụ, giữ Answer tối giản và verify tác động có ý nghĩa. Vì callback trong ví dụ chạy đồng bộ, hãy dùng integration test và kiểm thử chuyên biệt khi cần chứng minh hành vi bất đồng bộ của thành phần thật.
