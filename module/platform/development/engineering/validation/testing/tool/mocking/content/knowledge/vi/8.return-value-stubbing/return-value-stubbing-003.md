# `thenReturn` nhiều giá trị cho các lần gọi liên tiếp

## 1. Khi nào một lời gọi cần trả về nhiều kết quả?

Trong unit test Java, ta thường dùng **Mockito** để cô lập phụ thuộc của lớp đang kiểm thử (*system under test*). Chẳng hạn, service cần hỏi trạng thái công việc qua API, kiểm tra tồn kho qua repository hoặc kiểm tra một tác vụ đã hoàn thành chưa. Nếu phụ thuộc có thể trả **các trạng thái khác nhau ở những lần gọi liên tiếp**, chỉ stub một giá trị cố định sẽ không tái hiện được tình huống muốn kiểm tra.

Mockito hỗ trợ stubbing theo chuỗi bằng:

~~~java
when(dependency.method()).thenReturn(value1, value2, value3);
~~~

Mỗi lần phương thức **khớp với stub** được gọi, Mockito trả giá trị kế tiếp trong chuỗi. Nhờ đó ta có thể mô phỏng, ví dụ:

- Lần thứ nhất: công việc đang xếp hàng.
- Lần thứ hai: công việc đang chạy.
- Lần thứ ba: công việc hoàn thành.

Mục đích chính là **kiểm tra quyết định của đối tượng thật khi thông tin từ phụ thuộc thay đổi qua từng lần gọi**. Không cần khởi động database hay dịch vụ HTTP thật cho một unit test như vậy.

## 2. Cú pháp và quy tắc quan trọng nhất

Giả sử interface có phương thức `status`:

~~~java
enum JobStatus { QUEUED, RUNNING, READY }

interface JobGateway {
    JobStatus status(String jobId);
}
~~~

Ta tạo mock và stub theo chuỗi:

~~~java
JobGateway gateway = mock(JobGateway.class);

when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.QUEUED,
                JobStatus.RUNNING,
                JobStatus.READY);
~~~

Đối với các lời gọi `gateway.status("JOB-17")`, kết quả là:

| Lần gọi khớp stub | Giá trị trả về | Ý nghĩa |
| --- | --- | --- |
| 1 | `QUEUED` | Sử dụng giá trị thứ nhất. |
| 2 | `RUNNING` | Sử dụng giá trị thứ hai. |
| 3 | `READY` | Sử dụng giá trị thứ ba. |
| 4 | `READY` | **Tiếp tục trả giá trị cuối cùng.** |
| 5, 6, ... | `READY` | Không quay lại đầu chuỗi và không tự báo lỗi khi hết giá trị. |

Đây là ngữ nghĩa quan trọng nhất: **`thenReturn(a, b, c)` không phải một hàng đợi sẽ cạn; sau `c`, các lần gọi khớp tiếp theo vẫn trả `c`**.

Có thể viết tương đương bằng cách nối chuỗi:

~~~java
when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.QUEUED)
    .thenReturn(JobStatus.RUNNING)
    .thenReturn(JobStatus.READY);
~~~

Đây vẫn là **một cấu hình stubbing cho cùng lời gọi**, theo thứ tự các giá trị. Lời gọi đến phương thức khác hoặc cùng phương thức nhưng đối số không khớp sẽ không tiêu thụ giá trị trong chuỗi này.

### Phân biệt với `thenReturn` một giá trị

~~~java
when(gateway.status("JOB-17")).thenReturn(JobStatus.READY);
~~~

Với một giá trị, mọi lần gọi khớp stub đều nhận `READY`. Với nhiều giá trị, Mockito lần lượt trả từng giá trị rồi lặp lại **giá trị cuối**. Việc lặp lại là hành vi của stub, **không phản ánh quy trình thực tế** của API hoặc database nếu hợp đồng không quy định như vậy.

## 3. Ví dụ hoàn chỉnh bằng JUnit 5 và Mockito

Ta muốn kiểm thử `PollingService`: service hỏi một `JobGateway` cho đến khi trạng thái là `READY` hoặc đạt giới hạn số lần kiểm tra. Ở đây, `PollingService` là đối tượng thật; `JobGateway` là mock, không gọi HTTP thật và không chờ thời gian thực.

Ví dụ sử dụng JDK 17, JUnit Jupiter và `mockito-junit-jupiter`. Trong Maven, các dependency kiểm thử có thể khai báo như sau:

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

Đây là các phiên bản minh họa được ghim. Trong dự án thực, dùng phiên bản và test runner do build đang quản lý.

Tạo file `src/test/java/demo/SequentialReturnTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class SequentialReturnTest {

    enum JobStatus { QUEUED, RUNNING, READY }

    interface JobGateway {
        JobStatus status(String jobId);
    }

    static class PollingService {
        private final JobGateway gateway;

        PollingService(JobGateway gateway) {
            this.gateway = gateway;
        }

        boolean readyWithin(String jobId, int maxChecks) {
            if (maxChecks <= 0) {
                throw new IllegalArgumentException(
                    "maxChecks phải lớn hơn 0");
            }

            for (int attempt = 0; attempt < maxChecks; attempt++) {
                if (gateway.status(jobId) == JobStatus.READY) {
                    return true;
                }
            }
            return false;
        }
    }

    @Mock
    JobGateway gateway;

    @Test
    void consecutiveValuesThenRepeatLastValue() {
        // Minh họa quy tắc của Mockito.
        when(gateway.status("JOB-17"))
            .thenReturn(JobStatus.QUEUED,
                        JobStatus.RUNNING,
                        JobStatus.READY);

        assertEquals(JobStatus.QUEUED,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.RUNNING,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.READY,
                     gateway.status("JOB-17"));
        assertEquals(JobStatus.READY,
                     gateway.status("JOB-17"));

        verify(gateway, times(4)).status("JOB-17");
    }

    @Test
    void stopsPollingAsSoonAsJobIsReady() {
        // Giả lập trạng thái thay đổi sau mỗi lần truy vấn.
        when(gateway.status("JOB-18"))
            .thenReturn(JobStatus.RUNNING, JobStatus.READY);

        PollingService service = new PollingService(gateway);
        boolean ready = service.readyWithin("JOB-18", 5);

        assertTrue(ready);
        // Lần 2 đã READY nên service không tiếp tục đến lần 5.
        verify(gateway, times(2)).status("JOB-18");
    }

    @Test
    void stopsAtLimitWhenJobNeverBecomesReady() {
        when(gateway.status("JOB-19"))
            .thenReturn(JobStatus.QUEUED);

        PollingService service = new PollingService(gateway);
        boolean ready = service.readyWithin("JOB-19", 2);

        assertFalse(ready);
        verify(gateway, times(2)).status("JOB-19");
    }
}
~~~

Điều cần quan sát:

1. `@ExtendWith(MockitoExtension.class)` khởi tạo `@Mock JobGateway gateway` cho từng test. Mỗi test có cách stubbing riêng.
2. Test đầu tiên kiểm tra trực tiếp **ngữ nghĩa Mockito**: trả lần lượt `QUEUED`, `RUNNING`, `READY`, rồi lặp `READY`.
3. Test thứ hai kiểm tra **quy tắc nghiệp vụ**: service dừng ngay khi gặp `READY`, dù giới hạn cho phép kiểm tra nhiều lần hơn.
4. Test thứ ba kiểm tra nhánh **hết số lần cho phép**. Với một giá trị `QUEUED`, mọi lần gọi vẫn `QUEUED` và service trả `false`.

Trong ví dụ này, `verify(..., times(n))` hợp lý vì **số lần truy vấn và điều kiện dừng là một phần hành vi đang kiểm thử**. Với quy tắc nghiệp vụ khác, nên ưu tiên kiểm tra kết quả, ngoại lệ hoặc tác động quan sát được; không xác minh số lần gọi chỉ vì có thể làm như vậy.

Tại thư mục chứa `pom.xml` đã cấu hình Maven Surefire cho JUnit Jupiter, có thể chạy:

~~~powershell
mvn -Dtest=SequentialReturnTest test
~~~

Kết quả kỳ vọng: **3 tests, 0 failures, 0 errors**. Mã ví dụ không cần Spring context, database, sleep hoặc server bên ngoài.

## 4. Chuỗi kết quả chỉ áp dụng cho lời gọi khớp

Mockito ghép lời gọi theo **mock, phương thức và các đối số/matcher được stub**. Xét:

~~~java
when(gateway.status("A"))
    .thenReturn(JobStatus.QUEUED, JobStatus.READY);

when(gateway.status("B"))
    .thenReturn(JobStatus.RUNNING, JobStatus.READY);
~~~

Hai lời gọi `status("A")` và `status("B")` có chuỗi độc lập:

| Thứ tự thao tác | Trả về |
| --- | --- |
| `status("A")` lần 1 | `QUEUED` |
| `status("B")` lần 1 | `RUNNING` |
| `status("A")` lần 2 | `READY` |
| `status("B")` lần 2 | `READY` |

Nếu gọi `status("C")` mà chưa có stub phù hợp, Mockito sử dụng **giá trị mặc định của mock** cho kiểu trả về đó; với enum `JobStatus`, giá trị mặc định thường là `null`. Cần tránh để tình huống nghiệp vụ phụ thuộc vô tình vào giá trị mặc định này.

### Cẩn thận khi dùng matcher rộng

~~~java
when(gateway.status(anyString()))
    .thenReturn(JobStatus.QUEUED, JobStatus.READY);
~~~

Stub trên áp dụng cho những lời gọi có đối số `String` không `null`. Nếu test gọi `status("A")` rồi `status("B")`, cả hai sẽ tiêu thụ **cùng một chuỗi**, lần lượt nhận `QUEUED` và `READY`. Mockito không tự tạo một bộ đếm riêng cho mỗi `jobId`.

Khi mã công việc là một phần quan trọng của hợp đồng, dùng đối số cụ thể hoặc `eq("JOB-18")` để tránh stub quá rộng. Nếu một phương thức có nhiều tham số, khi đã dùng matcher cho một tham số thì phải dùng matcher cho **tất cả tham số** của lời gọi đó; không trộn matcher và giá trị thô trong cùng lời gọi.

## 5. Kết hợp giá trị trả về với lỗi

Không phải kịch bản lặp nào cũng kết thúc bằng một kết quả bình thường. Ví dụ, lần gọi đầu thành công nhưng lần thứ hai phụ thuộc ném exception:

~~~java
when(gateway.status("JOB-20"))
    .thenReturn(JobStatus.RUNNING)
    .thenThrow(new IllegalStateException("Gateway unavailable"));
~~~

Ở lần gọi `status("JOB-20")` đầu tiên, kết quả là `RUNNING`; từ lần gọi thứ hai trở đi, cấu hình trên sẽ ném `IllegalStateException`, vì **hành vi cuối chuỗi tiếp tục được dùng**. Nếu muốn “lỗi một lần rồi phục hồi”, có thể thiết lập:

~~~java
when(gateway.status("JOB-21"))
    .thenThrow(new IllegalStateException("Temporary failure"))
    .thenReturn(JobStatus.READY);
~~~

Nếu ứng dụng có chính sách retry, test phải xác định rõ service **có bắt exception và thử lại hay không**, và giới hạn retry là bao nhiêu. `PollingService` ở phần 3 không xử lý exception; trong ví dụ đó, một lỗi từ gateway sẽ được truyền ra ngoài ngay. Không thể kết luận service có chức năng retry chỉ vì mock được cấu hình nhiều phản hồi.

Đối với **phương thức `void`**, không dùng `thenReturn` vì không có giá trị trả về; Mockito cung cấp API `doNothing()`, `doThrow(...)` và `doAnswer(...)` để mô phỏng hành vi phù hợp. Nếu cần kiểm tra thứ tự nhiều lệnh gửi thực tế, hãy xác định hợp đồng rõ ràng thay vì biến mọi bước nội bộ thành assertion.

## 6. `thenReturn` nhiều giá trị và các kiểu trả về

Giá trị trong `thenReturn(...)` phải **phù hợp với kiểu trả về** của phương thức đã stub:

~~~java
interface StockPort {
    int available(String sku);
    String label(String sku);
}

StockPort stock = mock(StockPort.class);

when(stock.available("BOOK-01")).thenReturn(5, 3, 1);
when(stock.label("BOOK-01"))
    .thenReturn("Đang xử lý", "Sẵn sàng");
~~~

`available` lần lượt trả `5`, `3`, `1` rồi lặp `1`; `label` lần lượt trả hai chuỗi rồi lặp `"Sẵn sàng"`. Với phương thức trả **kiểu tham chiếu**, có thể dùng `null` nếu hợp đồng và kịch bản thực sự cần:

~~~java
when(stock.label("BOOK-02"))
    .thenReturn(null, "Đã có nhãn");
~~~

Ngược lại, một phương thức trả kiểu nguyên thủy `int` không thể trả `null` như một giá trị thực tế. Hãy dùng dữ liệu có nghĩa, ví dụ `0` cho tình huống hết hàng. Một `null` trong chuỗi của kiểu tham chiếu không nên thay thế ý nghĩa nghiệp vụ của `Optional.empty()`, kết quả thất bại hoặc exception nếu hợp đồng quy định một trong các cách đó.

## 7. Khi nào nên dùng `doReturn(...).when(...)`?

Với **mock thuần**, cách thông dụng và dễ đọc nhất là:

~~~java
when(gateway.status("JOB-17"))
    .thenReturn(JobStatus.RUNNING, JobStatus.READY);
~~~

Mockito cũng cung cấp dạng:

~~~java
doReturn(JobStatus.RUNNING, JobStatus.READY)
    .when(gateway).status("JOB-17");
~~~

Hai cách cho kết quả tuần tự tương tự với lời gọi khớp. Tuy nhiên, dạng `doReturn` đặc biệt có ích khi dùng **spy**: `when(spy.method())` có thể gọi phương thức thật **ngay trong lúc thiết lập stub**, dẫn đến tác động phụ hoặc lỗi ngoài ý muốn. `doReturn(...).when(spy).method()` tránh gọi phần thân thật ở bước stubbing đó.

Ví dụ minh họa:

~~~java
JobGateway realGateway = new JobGateway() {
    @Override
    public JobStatus status(String jobId) {
        throw new IllegalStateException("Không được gọi gateway thật");
    }
};

JobGateway gatewaySpy = spy(realGateway);

doReturn(JobStatus.RUNNING, JobStatus.READY)
    .when(gatewaySpy).status("JOB-17");

assertEquals(JobStatus.RUNNING, gatewaySpy.status("JOB-17"));
assertEquals(JobStatus.READY, gatewaySpy.status("JOB-17"));
~~~

Đây là ví dụ về cơ chế stubbing spy, không phải lý do để spy những adapter giao tiếp mạng trong test thông thường. Khi có thể, hãy mock **cổng phụ thuộc** và chạy thật **đơn vị cần kiểm thử**; spy cần được dùng có chủ đích vì lời gọi không stub vẫn có thể thực thi mã thật.

## 8. Những lỗi và hiểu nhầm dễ gặp

| Tình huống | Vì sao dễ sai? | Cách xử lý |
| --- | --- | --- |
| Mong `thenReturn(A, B)` chỉ cho phép đúng 2 lần gọi | Mockito trả `B` cho lần 3, 4, ... | Thiết kế và assert giới hạn lời gọi của **service** nếu đó là yêu cầu, thay vì trông chờ mock tự hết giá trị. |
| Test pass vì mock trả mặc định `null`/`0` | Stub không khớp đối số hoặc bị thiếu. | Stub rõ lời gọi cần thiết; xác minh dữ liệu đầu vào có ý nghĩa. |
| `anyString()` làm các job dùng chung chuỗi | Matcher rộng áp dụng chung các lời gọi phù hợp. | Dùng job ID cụ thể; chỉ matcher rộng khi không phân biệt job là chủ đích. |
| Một test có nhiều lần gọi thừa trước khi `Act` | Các lời gọi kiểm tra/debug cũng tiêu thụ giá trị. | Thiết lập stub trong `Arrange`, rồi để service thật sử dụng chuỗi từ lần gọi đầu tiên. |
| Định nghĩa nhiều stub chồng lấp cho cùng lời gọi | Stub sau có thể che stub trước, làm kết quả khó dự đoán. | Viết một chuỗi `thenReturn` rõ ràng cho từng kịch bản; tránh stub rộng trong `@BeforeEach`. |
| Test yêu cầu chính xác quá nhiều lời gọi | Refactor làm test vỡ dù kết quả bên ngoài vẫn đúng. | Chỉ `verify(times(n))` khi số lần là hợp đồng hoặc chứng minh điều kiện dừng. |
| Dùng `when(spy.method())` với phương thức có tác động | Phương thức thật có thể chạy ngay khi stub. | Dùng `doReturn(...).when(spy)` nếu phải spy, hoặc ưu tiên mock interface. |
| Cấu hình 3 kết quả nhưng test chỉ dùng 1 | Kịch bản có thể không đi qua các trạng thái được dự kiến. | Kiểm tra luồng nghiệp vụ và số lần gọi; không tạo chuỗi dài không có mục đích. |

Với `MockitoExtension`, **strict stubbing** giúp phát hiện một số stub không được dùng hoặc không khớp tham số, nhưng **không chứng minh** mọi giá trị trong chuỗi đã được tiêu thụ, cũng không chứng minh mock giống phụ thuộc thật.

## 9. Viết test vừa đủ để tránh dễ vỡ khi refactor

Ví dụ về polling ở phần 3 kiểm tra `times(2)` vì yêu cầu là **dừng sau khi thấy `READY`**; nếu service truy vấn thêm ba lần thì đã vi phạm hợp đồng. Trong các trường hợp khác, chỉ cần kiểm tra `assertTrue`/`assertFalse`, trạng thái đầu ra hoặc tác động mong đợi.

Không nên thiết lập một chuỗi dài chỉ để kiểm tra mọi bước xử lý nội bộ, hoặc mặc định thêm `verifyNoMoreInteractions(...)` cho mọi mock. Điều đó khiến test gắn chặt với cách triển khai hiện tại. `ArgumentCaptor` phù hợp hơn khi mục tiêu là xem đối tượng được chuyển cho phụ thuộc có đúng dữ liệu hay không; nó không thay thế việc xác nhận logic trả kết quả liên tiếp.

Về mặt **độ tin cậy**, một chuỗi `thenReturn` chỉ mô phỏng câu trả lời của phụ thuộc theo giả định của test. Nó không xác minh timeout thực, thread scheduling, transaction, serialization hay hợp đồng API đang chạy. Các tình huống đó cần contract test hoặc integration test với adapter và môi trường phù hợp.

## 10. Bài luyện tập và tiêu chí tự kiểm tra

Thử thay đổi trong `SequentialReturnTest`:

1. Đổi chuỗi `QUEUED, RUNNING, READY` thành `QUEUED, READY` trong test minh họa, cập nhật assertion theo thứ tự mới và xác nhận lần thứ 3 vẫn trả `READY`.
2. Với test `stopsPollingAsSoonAsJobIsReady`, đổi `maxChecks` từ `5` thành `1`: kỳ vọng `false` và chỉ **một** lần gọi, vì service chưa kịp quan sát `READY`. Cập nhật test tương ứng thay vì giữ assertion thành công.
3. Dùng hai job ID `A` và `B` với hai chuỗi riêng, gọi đan xen và xác minh mỗi chuỗi không ảnh hưởng tới chuỗi còn lại.
4. Thay đối số cụ thể bằng `anyString()`, gọi `status("A")` và `status("B")` để quan sát cách **cùng một chuỗi** bị tiêu thụ. Khôi phục matcher hẹp nếu job ID là một phần hợp đồng.

Sau bài này, người học cần giải thích được ba điểm: **(1)** giá trị trả về theo thứ tự các lần gọi khớp stub; **(2)** sau giá trị cuối, Mockito tiếp tục trả giá trị cuối; **(3)** chuỗi chỉ giúp dựng tình huống, còn assertion và verification phải tập trung vào **hành vi có ý nghĩa của đơn vị thật**. Nắm được ba điểm đó sẽ giúp dùng `thenReturn` nhiều giá trị cho polling, retry hoặc đọc trạng thái theo thời gian mà test vẫn rõ ràng và dễ bảo trì.
