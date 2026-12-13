# Thu thập callback để chủ động kích hoạt nhánh xử lý

## 1. Vì sao cần thu thập callback trong unit test?

Trong ứng dụng Java, một số phụ thuộc không trả ngay kết quả từ phương thức gọi. Thay vào đó, lớp đang kiểm thử truyền **callback** cho HTTP client bất đồng bộ, cổng gửi hàng, bộ lập lịch hoặc API của thư viện; phụ thuộc sẽ gọi callback khi công việc thành công hay thất bại.

Ví dụ:

~~~java
carrier.schedule(orderId, new DispatchCallback() {
    @Override
    public void onAccepted(String trackingNumber) {
        status.markScheduled(orderId, trackingNumber);
    }

    @Override
    public void onRejected(String reason) {
        status.markRejected(orderId, reason);
    }
});
~~~

Nếu `carrier` là **mock Mockito**, lời gọi `schedule(...)` mặc định chỉ được ghi nhận, **không tự động gọi callback**. Vì vậy test không thể chỉ stub một giá trị trả về rồi mong nhánh `onAccepted` hoặc `onRejected` chạy. Ta cần lấy đúng callback do **đối tượng thật đang kiểm thử** đã đăng ký, sau đó **chủ động kích hoạt** nhánh cần quan sát.

`ArgumentCaptor<T>` giải quyết việc này: sau khi service truyền callback vào một mock, test dùng `verify(mock).method(captor.capture())` để lấy đối số đã truyền; sau đó gọi `captor.getValue().onAccepted(...)` hoặc `onRejected(...)`.

Trong chương **Thu thập tham số**, bài này tập trung vào việc **thu thập một callback và điều khiển thời điểm gọi callback**. Kỹ thuật này giúp unit test Java kiểm chứng logic thành công, thất bại và quy tắc không cập nhật trạng thái quá sớm mà không cần mạng, thread thật hoặc chờ thời gian thực.

## 2. Mô hình Arrange – Act – Capture – Trigger – Assert

Với callback được truyền cho mock, chuỗi kiểm thử có năm bước:

| Bước | Công việc | Mục đích |
| --- | --- | --- |
| **Arrange** | Tạo service thật với gateway và status port là mock. | Cô lập phụ thuộc bên ngoài. |
| **Act** | Gọi `service.requestDispatch(...)`. | Để service thật tạo và đăng ký callback. |
| **Capture** | `verify(gateway).schedule(eq(id), captor.capture())`. | Xác nhận lời gọi và lấy callback đã đăng ký. |
| **Trigger** | `captor.getValue().onAccepted(...)` hoặc `onRejected(...)`. | Mô phỏng phụ thuộc báo kết quả vào thời điểm test chọn. |
| **Assert/Verify** | Kiểm tra cập nhật trạng thái hoặc ngoại lệ mong đợi. | Xác nhận hành vi của service sau callback. |

~~~text
                  service.requestDispatch("ORD-17")
                               |
                               v
Service thật ----> CarrierGateway mock: schedule(id, callback)
                               |
                  ArgumentCaptor.capture()
                               |
                    Test lấy callback
                         /         \
                        v           v
                 onAccepted()   onRejected()
                        |           |
                        v           v
                  markScheduled  markRejected
                        \           /
                         assert/verify
~~~

**Phân biệt ba việc:** `capture()` không thực thi callback; `verify(...)` cũng không thực thi callback; chỉ lời gọi chủ động `callback.onAccepted(...)` hoặc `callback.onRejected(...)` mới chạy phần logic tương ứng bên trong callback do service tạo ra.

## 3. Ví dụ hoàn chỉnh: tự gọi callback thành công và thất bại

Giả sử có chức năng yêu cầu hãng vận chuyển tiếp nhận đơn hàng:

- `DispatchService` là **đối tượng thật được kiểm thử** (*system under test*).
- `CarrierGateway` là cổng phụ thuộc nhận mã đơn hàng và callback.
- `DispatchStatusPort` ghi trạng thái đã lên lịch hoặc bị từ chối.
- `DispatchCallback` là hợp đồng cho hai kết quả: chấp nhận hoặc từ chối.

Ví dụ sử dụng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Với Maven, dependency kiểm thử minh họa:

~~~xml
<dependencies>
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
</dependencies>
~~~

Các phiên bản trên là ví dụ được ghim, không hàm ý bản mới nhất. Dự án cần có test runner hỗ trợ JUnit Jupiter (ví dụ Maven Surefire phù hợp). Không cần Spring, message broker hay hãng vận chuyển thật.

Tạo file `src/test/java/demo/CallbackCaptorTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CallbackCaptorTest {

    interface DispatchCallback {
        void onAccepted(String trackingNumber);
        void onRejected(String reason);
    }

    interface CarrierGateway {
        void schedule(String orderId, DispatchCallback callback);
    }

    interface DispatchStatusPort {
        void markScheduled(String orderId, String trackingNumber);
        void markRejected(String orderId, String reason);
    }

    // Service thật; hai port bên dưới sẽ được mock trong test.
    static final class DispatchService {
        private final CarrierGateway carrier;
        private final DispatchStatusPort status;

        DispatchService(CarrierGateway carrier,
                        DispatchStatusPort status) {
            this.carrier = carrier;
            this.status = status;
        }

        void requestDispatch(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "Mã đơn hàng không hợp lệ");
            }

            carrier.schedule(orderId, new DispatchCallback() {
                @Override
                public void onAccepted(String trackingNumber) {
                    status.markScheduled(orderId, trackingNumber);
                }

                @Override
                public void onRejected(String reason) {
                    status.markRejected(orderId, reason);
                }
            });
        }
    }

    @Mock
    CarrierGateway carrier;

    @Mock
    DispatchStatusPort status;

    @Captor
    ArgumentCaptor<DispatchCallback> callbackCaptor;

    @Test
    void acceptedCallbackMarksOrderAsScheduled() {
        DispatchService service = new DispatchService(carrier, status);

        // Act: service đăng ký callback với gateway mock.
        service.requestDispatch("ORD-17");

        // Capture: lấy chính callback đã được service tạo.
        verify(carrier).schedule(
            eq("ORD-17"), callbackCaptor.capture());

        // Chưa có phản hồi; không được cập nhật trạng thái sớm.
        verifyNoInteractions(status);

        DispatchCallback callback = callbackCaptor.getValue();
        assertNotNull(callback);

        // Trigger: giả lập gateway chấp nhận yêu cầu.
        callback.onAccepted("TRACK-9");

        // Assert: chỉ nhánh thành công được kích hoạt.
        verify(status).markScheduled("ORD-17", "TRACK-9");
        verify(status, never())
            .markRejected(anyString(), anyString());
    }

    @Test
    void rejectedCallbackMarksOrderAsRejected() {
        DispatchService service = new DispatchService(carrier, status);
        service.requestDispatch("ORD-18");

        verify(carrier).schedule(
            eq("ORD-18"), callbackCaptor.capture());
        verifyNoInteractions(status);

        // Chủ động chọn nhánh thất bại cho cùng hợp đồng callback.
        callbackCaptor.getValue().onRejected("CARRIER_UNAVAILABLE");

        verify(status).markRejected(
            "ORD-18", "CARRIER_UNAVAILABLE");
        verify(status, never())
            .markScheduled(anyString(), anyString());
    }

    @Test
    void invalidOrderDoesNotRegisterCallback() {
        DispatchService service = new DispatchService(carrier, status);

        assertThrows(IllegalArgumentException.class,
            () -> service.requestDispatch(" "));

        verifyNoInteractions(carrier, status);
    }
}
~~~

Đọc ví dụ theo đúng vai trò:

1. `@ExtendWith(MockitoExtension.class)` khởi tạo các trường `@Mock` và `@Captor` trước khi mỗi test chạy.
2. `DispatchService` được tạo bằng constructor thật; không đặt `@Mock` trên chính service.
3. `CarrierGateway.schedule(...)` trả `void`; ta **không cần stubbing** chỉ để giữ callback, vì Mockito đã ghi nhận đối số của lời gọi.
4. `verify(carrier).schedule(eq("ORD-17"), callbackCaptor.capture())` vừa xác nhận service đăng ký đúng mã đơn hàng, vừa thu lại đối tượng callback.
5. `verifyNoInteractions(status)` **trước khi trigger** chứng minh service chưa ghi trạng thái sớm.
6. Lời gọi `callback.onAccepted("TRACK-9")` chạy phương thức thật của callback do service tạo; từ đó service gọi `status.markScheduled(...)` trên mock.
7. Test còn lại tạo tình huống `onRejected(...)` và kiểm tra rằng nhánh thành công không chạy.

Trong mỗi phương thức `@Test`, MockitoExtension tạo phiên kiểm thử riêng. Callback thu được ở test thành công không bị đem dùng lại cho test thất bại; điều này giúp từng kịch bản độc lập và dễ đọc.

Tại thư mục Maven đã cấu hình Surefire hỗ trợ JUnit Jupiter, chạy:

~~~powershell
mvn -Dtest=CallbackCaptorTest test
~~~

Kết quả kỳ vọng của mã mẫu là **3 tests, 0 failures, 0 errors**. Đây là kết quả dự kiến, không phải báo cáo đã chạy build của hệ thống hiện tại.

## 4. Vì sao `ArgumentCaptor` phù hợp hơn việc mock chính callback?

Một lỗi dễ gặp là tạo `@Mock DispatchCallback callback` và gọi:

~~~java
DispatchCallback callback = mock(DispatchCallback.class);
callback.onAccepted("TRACK-9");
~~~

Đoạn này chỉ ghi nhận lời gọi trên **mock của callback**. Nó **không chạy phần thân `onAccepted(...)` do `DispatchService` đã tạo**, nên không kiểm tra được luồng cập nhật `DispatchStatusPort`.

Điều cần làm là **thu callback thật mà service truyền đi**:

~~~java
service.requestDispatch("ORD-17");

verify(carrier).schedule(
    eq("ORD-17"), callbackCaptor.capture());

DispatchCallback realCallback = callbackCaptor.getValue();
realCallback.onAccepted("TRACK-9");
~~~

`realCallback` ở đây là tên biến nhấn mạnh đây **không phải Mockito mock** của callback; nó là đối tượng được đối tượng đang kiểm thử tạo ra. Tuy nhiên, `carrier` vẫn là mock: test không hề gọi hãng vận chuyển thật.

### Nếu không muốn dùng annotation `@Captor`

Có thể tạo captor tại chỗ:

~~~java
ArgumentCaptor<DispatchCallback> captor =
    ArgumentCaptor.forClass(DispatchCallback.class);

verify(carrier).schedule(eq("ORD-17"), captor.capture());
DispatchCallback callback = captor.getValue();
callback.onAccepted("TRACK-9");
~~~

Đây là **cách thay thế** cho trường `@Captor`, không phải một bước bổ sung cần thiết. Dùng captor local khi chỉ một test cần capture; dùng `@Captor` khi nhiều test dùng cùng loại đối số.

## 5. `capture()`, `getValue()` và `getAllValues()` khác nhau thế nào?

| API | Ý nghĩa |
| --- | --- |
| `captor.capture()` | Đăng ký việc lấy đối số của lời gọi mock đang được `verify(...)`. Bản thân nó không gọi callback. |
| `captor.getValue()` | Lấy giá trị được capture cuối cùng; phù hợp khi mong đợi một lần đăng ký callback. |
| `captor.getAllValues()` | Trả danh sách các giá trị đã capture, hữu ích khi cùng phương thức được gọi nhiều lần. |

Khi một service đăng ký callback cho hai yêu cầu liên tiếp, có thể kiểm tra:

~~~java
service.requestDispatch("ORD-21");
service.requestDispatch("ORD-22");

verify(carrier, times(2)).schedule(
    anyString(), callbackCaptor.capture());

java.util.List<DispatchCallback> callbacks =
    callbackCaptor.getAllValues();

assertEquals(2, callbacks.size());
callbacks.get(0).onAccepted("TRACK-21");
callbacks.get(1).onRejected("INVALID_ADDRESS");

verify(status).markScheduled("ORD-21", "TRACK-21");
verify(status).markRejected("ORD-22", "INVALID_ADDRESS");
~~~

Đoạn này là **một test bổ sung** đặt trong `CallbackCaptorTest` và dùng các trường đã khai báo; không phải phần tiếp nối bắt buộc của test trước đó. `getAllValues()` thu các callback theo thứ tự những lời gọi được capture. Ở ví dụ này, hai lời gọi đăng ký được thực hiện tuần tự và biết rõ thứ tự.

Với xử lý nhiều thread hoặc sự kiện đến không theo thứ tự xác định, **không nên mặc định callback đầu danh sách ứng với một công việc cụ thể** nếu không đối chiếu mã yêu cầu. Khi cần, capture cả ID và callback ở các lời gọi tương ứng hoặc thiết kế test dựa trên định danh thay vì vị trí.

**Lưu ý:** gọi `getValue()` khi chưa có capture hợp lệ có thể gây lỗi vì captor không có giá trị. Vì vậy hãy chạy service, `verify(... capture())` thành công, rồi mới đọc callback. Khi lời gọi không xảy ra, nên để `verify(...)` báo thiếu tương tác thay vì cố đọc captor.

## 6. Quy tắc argument matcher vẫn áp dụng khi capture callback

`capture()` tham gia cơ chế matcher của Mockito. Do đó, khi phương thức mock có nhiều tham số, **nếu một tham số dùng matcher, mọi tham số khác trong cùng lời gọi cũng phải dùng matcher**.

Đúng:

~~~java
verify(carrier).schedule(
    eq("ORD-17"), callbackCaptor.capture());
~~~

Sai:

~~~java
// SAI: literal kết hợp với callbackCaptor.capture().
// verify(carrier).schedule(
//     "ORD-17", callbackCaptor.capture());
~~~

Đoạn sai có thể ném `InvalidUseOfMatchersException` khi test chạy. `eq("ORD-17")` giữ điều kiện ID chính xác và cho Mockito đủ matcher đối với lời gọi hai tham số.

Nếu ID không liên quan đến kịch bản, có thể dùng `anyString()`. Nhưng nếu service truyền nhầm mã đơn hàng, matcher quá rộng có thể che lỗi. Với các giá trị quan trọng cho hợp đồng, hãy ưu tiên kiểm tra giá trị chính xác.

Không dùng `capture()` làm dữ liệu đầu vào cho service hoặc gọi trực tiếp ngoài ngữ cảnh stubbing/verification mà Mockito hỗ trợ. Captor thường nên đặt **trong `verify(...)`**, bởi mục tiêu là kiểm tra giá trị thực sự đã được service gửi cho mock.

## 7. So sánh với `doAnswer(...)`: tự kích hoạt callback ngay lúc gọi mock

Một cách khác để giả lập gateway bất đồng bộ là dùng `doAnswer(...)`. Mockito sẽ thực thi Answer khi service gọi phương thức trên mock:

~~~java
doAnswer(invocation -> {
    DispatchCallback callback =
        invocation.getArgument(1, DispatchCallback.class);
    callback.onAccepted("TRACK-44");
    return null; // Gateway.schedule(...) trả void.
}).when(carrier).schedule(
    eq("ORD-44"), any(DispatchCallback.class));

DispatchService service = new DispatchService(carrier, status);
service.requestDispatch("ORD-44");

verify(status).markScheduled("ORD-44", "TRACK-44");
~~~

Đoạn này được đặt trong một test mới của lớp ví dụ; các kiểu `DispatchCallback`, `DispatchService` và mock `carrier`/`status` đã khai báo ở phần 3. `doAnswer(...)` không cần captor để tự kích hoạt callback. Với phương thức `void`, trả `null` từ Answer là phù hợp.

So sánh hai cách:

| Kỹ thuật | Callback được kích hoạt khi nào? | Khi nên dùng |
| --- | --- | --- |
| `ArgumentCaptor` + gọi thủ công | **Sau khi service đã đăng ký**, đúng thời điểm test chọn. | Cần kiểm tra “trước phản hồi chưa thay đổi trạng thái” hoặc thử từng nhánh sau đó. |
| `doAnswer(...)` | **Ngay khi service gọi phương thức mock**. | Muốn mô phỏng phản hồi tức thì, không cần quan sát trạng thái ở giữa. |

Nếu dùng `doAnswer` cho callback, hãy luôn nghĩ đến **tính đồng bộ giả lập**: callback chạy ngay trong lời gọi `schedule(...)`, khác với thực tế có thể gọi sau vài giây hoặc từ thread khác. Cả hai kỹ thuật đều **không tự chứng minh** chương trình xử lý cạnh tranh, timeout hay lập lịch thread đúng.

Không nên vừa cấu hình `doAnswer` tự gọi callback vừa capture rồi tự gọi callback lần nữa **trong cùng một kịch bản**, trừ khi yêu cầu thật sự cần kiểm tra callback bị gọi lặp. Làm vậy có thể tạo thêm cập nhật trạng thái giả và khiến test kiểm tra sai luồng.

## 8. Callback dạng `Consumer<T>` và generic captor

Ngoài interface tự định nghĩa với `onAccepted`/`onRejected`, nhiều thư viện Java nhận callback dạng `Consumer<Result>` hoặc `BiConsumer<Result, Throwable>`. Ý tưởng capture vẫn giữ nguyên.

Ví dụ, giả sử cổng có hợp đồng:

~~~java
record DispatchResult(boolean accepted, String trackingNumber) {}

interface AsyncDispatchPort {
    void schedule(String orderId,
                  java.util.function.Consumer<DispatchResult> callback);
}
~~~

Trong một lớp test JUnit 5 có `MockitoExtension`, ta có thể khai báo:

~~~java
@Mock
AsyncDispatchPort asyncPort;

@Captor
ArgumentCaptor<java.util.function.Consumer<DispatchResult>> resultCaptor;
~~~

Sau khi **đối tượng thật** đã gọi `asyncPort.schedule("ORD-17", callback)`, test capture và kích hoạt:

~~~java
verify(asyncPort).schedule(eq("ORD-17"), resultCaptor.capture());

java.util.function.Consumer<DispatchResult> callback =
    resultCaptor.getValue();
callback.accept(new DispatchResult(true, "TRACK-9"));
~~~

Đây là đoạn **minh họa kỹ thuật**, không phải một test đầy đủ vì chưa kèm service nhận `AsyncDispatchPort` và logic xử lý `DispatchResult`. Khi viết test thật, cần assert kết quả của **service** sau `accept(...)`, không chỉ kiểm tra rằng Consumer có thể được gọi.

`@Captor` cũng tiện khi có generic lồng nhau: nó giữ khai báo `ArgumentCaptor<Consumer<DispatchResult>>` rõ ràng mà không cần cast từ `Consumer.class`. Tuy nhiên, **type erasure** của Java vẫn tồn tại ở runtime; kiểu generic của captor không tự kiểm tra mọi cấu trúc dữ liệu nằm trong callback.

## 9. Những cạm bẫy khi kiểm thử callback bằng captor

| Triệu chứng hoặc cách làm | Vấn đề | Hướng xử lý |
| --- | --- | --- |
| `Wanted but not invoked` ở `verify(...capture())` | Service chưa đăng ký callback, dùng sai mock instance hoặc đối số không khớp. | Kiểm tra bước Act, constructor injection, điều kiện nhánh và ID truyền đi. |
| Gọi `getValue()` trước verification | Captor chưa có dữ liệu. | Capture trong verification thành công trước khi đọc. |
| Capture callback nhưng không gọi nó | Nhánh success/failure của service chưa được thực thi. | Chủ động gọi đúng phương thức callback theo kịch bản. |
| Tạo một mock callback riêng rồi gọi nó | Không chạy mã callback do service thật tạo. | Capture **callback mà service truyền** cho mock gateway. |
| `verifyNoInteractions(status)` sau khi gọi callback | Sau trigger, service **phải** cập nhật trạng thái ở kịch bản thành công/thất bại. | Kiểm tra không tương tác **trước** trigger; sau trigger verify tác động cần thiết. |
| Dùng `any()` hoặc `anyString()` quá rộng cho ID | Test có thể bỏ sót request gắn nhầm đơn. | Dùng `eq(orderId)` với ID thuộc hợp đồng. |
| Kích hoạt cả `onAccepted` lẫn `onRejected` trên một callback trong cùng test | Tự tạo tình huống có thể không hợp lệ theo hợp đồng một lần phản hồi. | Tách thành hai test độc lập, trừ khi cố ý kiểm tra phản hồi lặp. |
| Test chạy xanh dù gateway thật không gọi callback | Mock không kiểm tra được logic, thời điểm hoặc giao thức của adapter bên ngoài. | Bổ sung integration test/contract test cho cổng thật và xử lý bất đồng bộ. |

### Không suy luận quá mức từ unit test đồng bộ

Khi test gọi `callback.onAccepted(...)` trực tiếp, callback chạy **đồng bộ trên thread của test**. Bài test có thể chứng minh rằng service sẽ gọi `markScheduled(...)` **nếu callback được kích hoạt với dữ liệu đó**. Nó **chưa chứng minh** hãng vận chuyển thật có gọi callback, chỉ gọi một lần, gọi đúng thread, xử lý timeout, hay bảo đảm visibility giữa các thread.

Nếu hợp đồng callback cho phép nhiều lần gọi hoặc kết quả đến đồng thời, hãy thiết kế thêm test cho **idempotency**, synchronization hoặc hạ tầng thực tế. Không thêm kỳ vọng “chỉ gọi một lần” khi hợp đồng chưa hề bảo đảm điều ấy.

## 10. Dùng captor vừa đủ, tránh test dễ vỡ khi refactor

Việc thu callback là hợp lý vì **đăng ký và phản ứng với phản hồi** là hành vi bên ngoài của service. Nhưng không nên biến mọi callback nội bộ, mọi helper và thứ tự từng dòng thành assertion.

Nguyên tắc thực hành:

1. **Chạy đúng đối tượng thật:** đưa mock vào constructor của service; đừng mock chính phương thức đang được kiểm thử.
2. **Capture tại ranh giới phụ thuộc:** lấy callback mà service đã đăng ký, không tự chế callback thay cho service.
3. **Chọn một trạng thái cho mỗi test:** một test kích hoạt thành công, một test kích hoạt thất bại; mô tả rõ kết quả mong muốn.
4. **Kiểm tra trước và sau trigger nếu có ý nghĩa:** ví dụ không cập nhật trạng thái trước phản hồi, sau phản hồi cập nhật đúng dữ liệu.
5. **Chỉ verify tác động thuộc hợp đồng:** xác nhận `markScheduled` hoặc `markRejected`, không kiểm tra chi tiết closure/lambda hay lớp ẩn danh mà service tạo.
6. **Tách unit test và integration test:** captor kiểm chứng nhánh logic; adapter thật, timeout, thread và callback delivery cần được xác nhận ở cấp thích hợp.

`ArgumentMatcher` như `argThat(...)` phù hợp nếu chỉ muốn xác nhận một đối số **thỏa điều kiện**. `ArgumentCaptor` tốt hơn khi test cần **lấy chính đối tượng callback và gọi nó**. Đây là khác biệt về mục đích, không phải lựa chọn “mạnh hơn” hay “yếu hơn”.

## 11. Bài luyện tập

Với `CallbackCaptorTest`, thực hiện các thử nghiệm riêng:

1. Trong test thành công, bỏ dòng `callback.onAccepted("TRACK-9")` và quan sát `verify(status).markScheduled(...)` thất bại. Sau đó khôi phục để hiểu rằng capture không tự trigger.
2. Đổi tracking number được kích hoạt thành `"TRACK-10"` nhưng giữ verification cũ. Mockito phải báo không có lời gọi khớp; cập nhật kỳ vọng đúng dữ liệu để test pass.
3. Trong test thất bại, đổi reason thành `"ADDRESS_INVALID"` và kiểm tra chính xác dữ liệu gửi tới `markRejected(...)`.
4. Thêm test đăng ký callback cho hai đơn hàng, dùng `times(2)` cùng `getAllValues()` và lần lượt kích hoạt các callback; xác nhận mỗi đơn được cập nhật tương ứng.
5. Viết test mới dùng `doAnswer(...)` để kích hoạt `onAccepted` ngay khi service gọi `schedule(...)`. So sánh khả năng kiểm tra trạng thái **trước phản hồi** giữa cách này và captor.

**Tiêu chí hoàn thành:** người học có thể giải thích rằng `capture()` chỉ thu đối số, `getValue()` trả callback được service đăng ký, và **gọi callback thủ công** mới kích hoạt nhánh xử lý cần kiểm thử. Người học cũng phải phân biệt được kiểm chứng logic callback ở unit test với kiểm chứng cơ chế bất đồng bộ thật.

**Ghi nhớ:** khi service đăng ký callback lên mock, dùng `ArgumentCaptor<Callback>` để lấy **đúng callback đã truyền**, tự gọi `onAccepted(...)` hoặc `onRejected(...)`, rồi verify các tác động có ý nghĩa. Kỹ thuật này cho test chạy nhanh, xác định và không phụ thuộc mạng; đồng thời cần tránh kiểm chứng quá nhiều chi tiết implementation và bổ sung integration test cho hợp đồng callback của phụ thuộc thật.
