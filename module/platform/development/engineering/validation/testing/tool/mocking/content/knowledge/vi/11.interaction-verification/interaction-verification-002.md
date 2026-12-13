# times, never, atLeast và atMost

## 1. Kiểm chứng tương tác là kiểm tra điều gì?

Khi viết unit test Java với Mockito, có hai loại câu hỏi thường gặp:

- **Kết quả có đúng không?** Chẳng hạn phương thức trả `SENT` sau khi gửi thông báo thành công.
- **Lớp đang kiểm thử đã yêu cầu phụ thuộc làm điều gì?** Chẳng hạn cổng gửi thông báo được gọi đúng một lần, hoặc hàng đợi dự phòng không được gọi khi việc gửi đã thành công.

Câu hỏi thứ hai thuộc **kiểm chứng tương tác** (*interaction verification*). Với Mockito, ta dùng `verify(...)` và các chế độ kiểm chứng số lần gọi, điển hình:

~~~java
verify(gateway, times(2)).send(notice);
verify(queue, never()).enqueue(notice);
verify(gateway, atLeast(2)).send(notice);
verify(gateway, atMost(3)).send(notice);
~~~

Những câu lệnh này **không tạo ra lời gọi** tới phụ thuộc. Chúng kiểm tra các lời gọi mà mock đã **nhận được trước đó**, sau khi phương thức thật của lớp đang kiểm thử (*system under test*, **SUT**) chạy.

Bài thuộc chương **Kiểm chứng tương tác** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, nơi thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher tới `verify` và `ArgumentCaptor`. Trọng tâm là dùng số lần gọi **vừa đủ** để bảo vệ hợp đồng nghiệp vụ, đồng thời tránh test dễ vỡ khi refactor.

Sau bài này, bạn có thể:

1. Giải thích chính xác sự khác biệt giữa `times(n)`, `never()`, `atLeast(n)` và `atMost(n)`.
2. Phân biệt `verify(mock).method(...)` với `verify(mock, times(1)).method(...)`.
3. Biết khi nào cần xác minh **không gọi**, khi nào cần giới hạn tối đa, và khi nào cần số lần chính xác.
4. Kết hợp verification với `when`, `doThrow`, matcher và `ArgumentCaptor` trong cùng một kịch bản.
5. Nhận diện assertion về tương tác quá chi tiết và thay bằng kiểm tra kết quả nghiệp vụ phù hợp.

## 2. Cú pháp chung của verify và các chế độ đếm

Một lời kiểm chứng có dạng:

~~~java
verify(mock, verificationMode).method(arguments);
~~~

Trong đó:

- `mock`: test double do Mockito tạo, đã được SUT sử dụng.
- `verificationMode`: quy tắc về số lần, ví dụ `times(2)` hoặc `atMost(3)`.
- `method(arguments)`: **phương thức và đối số cần khớp**, có thể dùng giá trị cụ thể hoặc argument matcher.

Ví dụ với interface:

~~~java
interface NotificationGateway {
    void send(DeliveryNotice notice);
}
~~~

Sau khi SUT chạy, test có thể viết:

~~~java
verify(gateway, times(2)).send(notice);
~~~

Lệnh này nói rằng: “Mock `gateway` phải nhận **đúng hai lời gọi** tới `send` với đối số khớp `notice`.”

### 2.1. Các chế độ cơ bản

| Chế độ | Điều kiện để verification thành công | Ví dụ |
| --- | --- | --- |
| `times(n)` | Có **đúng n** lời gọi khớp | `verify(gateway, times(2)).send(notice)` |
| `never()` | Có **0** lời gọi khớp | `verify(queue, never()).enqueue(notice)` |
| `atLeast(n)` | Có **từ n lần trở lên** | `verify(gateway, atLeast(2)).send(notice)` |
| `atMost(n)` | Có **không quá n lần** | `verify(gateway, atMost(3)).send(notice)` |

Có các cách viết rút gọn:

~~~java
verify(gateway).send(notice);                  // Mặc định times(1)
verify(gateway, times(1)).send(notice);        // Tương đương
verify(gateway, times(0)).send(notice);        // Tương đương never()
verify(gateway, atLeastOnce()).send(notice);   // Tương đương atLeast(1)
verify(gateway, atMostOnce()).send(notice);    // Tương đương atMost(1)
~~~

Những cách viết này có thể khác nhau về sắc thái diễn đạt nhưng quy tắc đếm tương đương. Trong test thực tế, hãy chọn câu thể hiện rõ ý định: `never()` thường dễ đọc hơn `times(0)` khi đang bảo vệ một hành động bị cấm.

### 2.2. So sánh kết quả theo số lần thực tế

Giả sử mock đã nhận `send(notice)` đúng số lần trong cột đầu:

| Số lời gọi khớp | `times(2)` | `never()` | `atLeast(2)` | `atMost(3)` |
| ---: | :---: | :---: | :---: | :---: |
| 0 | Fail | Pass | Fail | Pass |
| 1 | Fail | Fail | Fail | Pass |
| 2 | Pass | Fail | Pass | Pass |
| 3 | Fail | Fail | Pass | Pass |
| 4 | Fail | Fail | Pass | Fail |

**Điểm dễ nhầm:** `atMost(3)` vẫn **pass khi có 0 lần gọi**. Nó chỉ là giới hạn trên; nếu nghiệp vụ đòi hỏi phải thực hiện hành động ít nhất một lần, cần một kiểm tra bổ sung. Ngược lại, `atLeast(2)` vẫn pass nếu mock được gọi 100 lần; nó không bảo vệ giới hạn trên.

## 3. Chọn chế độ theo hợp đồng nghiệp vụ

Chế độ đếm không nên được chọn chỉ vì ta quan sát thấy implementation hiện đang gọi bao nhiêu lần. Hãy xuất phát từ quy tắc cần bảo vệ:

| Yêu cầu nghiệp vụ | Cách kiểm tra phù hợp | Lý do |
| --- | --- | --- |
| Gửi một thông báo đúng một lần khi mọi thứ thành công | `verify(gateway).send(notice)` | Đúng một lần là phần của hợp đồng |
| Khi gửi thành công, không được xếp thông báo vào queue | `verify(queue, never()).enqueue(notice)` | Xếp hàng không cần thiết có thể tạo gửi trùng |
| Sau một lỗi tạm thời, phải có thêm ít nhất một lần thử | `verify(gateway, atLeast(2)).send(notice)` | Cần chứng minh service có retry |
| Không được vượt quá ba lần thử trong một lần gửi | `verify(gateway, atMost(3)).send(notice)` | Giới hạn tải và số lần tác động ra ngoài |
| Phải sử dụng đủ ba lượt trước khi chuyển sang dead-letter | `verify(gateway, times(3)).send(notice)` | Cả giới hạn dưới và trên đều quan trọng |
| Yêu cầu không hợp lệ không được gọi bất kỳ phụ thuộc nào | `verifyNoInteractions(gateway, queue, audit)` | Không có tương tác nào được phép |

Trong trường hợp cần **đúng n lần**, `times(n)` thường rõ hơn viết kết hợp `atLeast(n)` và `atMost(n)`. Hai giới hạn riêng phù hợp khi chỉ một phía có ý nghĩa, hoặc khi test đang dạy cách chúng hoạt động.

## 4. Ví dụ xuyên suốt: dịch vụ gửi thông báo có retry

Giả sử một dịch vụ gửi thông báo đơn hàng qua một cổng bên ngoài. Khi cổng tạm lỗi, dịch vụ thử lại trong giới hạn đã cấu hình. Nếu tất cả lượt thử đều thất bại, dịch vụ chuyển thông báo tới hàng đợi dự phòng.

**Quy tắc nghiệp vụ:**

1. Người nhận và nội dung không được rỗng, `maxAttempts` phải lớn hơn 0.
2. Cổng gửi thông báo thành công thì dừng ngay và trả `SENT`.
3. Mỗi lần cổng ném `TemporaryDeliveryException`, dịch vụ ghi nhận một lỗi với số thứ tự lượt thử.
4. Nếu còn ngân sách thử, dịch vụ gọi lại cổng.
5. Sau khi **dùng hết** `maxAttempts` lần gọi đều lỗi tạm thời, thông báo được đẩy vào dead-letter queue và trả `QUEUED`.
6. Lỗi khác `TemporaryDeliveryException` không được tự động retry; ngoại lệ được truyền ra.

~~~mermaid
flowchart TD
    A["sendWithRetry(request, maxAttempts)"] --> B{"Dữ liệu hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    B -- "Có" --> D["NotificationGateway.send(request)"]
    D --> E{"Lời gọi trả về bình thường?"}
    E -- "Có" --> F["Trả SENT, dừng"]
    E -- "Ném TemporaryDeliveryException" --> G["FailureAudit.recordFailure"]
    G --> H{"Còn lượt thử?"}
    H -- "Có" --> D
    H -- "Không" --> I["DeadLetterQueue.enqueue"]
    I --> J["Trả QUEUED"]
    E -- "Lỗi khác" --> K["Truyền lỗi ra"]
~~~

Bài unit test sẽ dùng **mock** của `NotificationGateway`, `FailureAudit` và `DeadLetterQueue`. Những phụ thuộc này đại diện cho I/O hoặc tác động ngoài phạm vi test. Ta giữ **DeliveryService thật** để kiểm tra logic thử lại.

### 4.1. Cài đặt Java

Tạo tệp `src/main/java/com/example/delivery/DeliveryService.java`:

~~~java
package com.example.delivery;

import java.util.Objects;

public final class DeliveryService {
    private final NotificationGateway gateway;
    private final FailureAudit audit;
    private final DeadLetterQueue deadLetters;

    public DeliveryService(
            NotificationGateway gateway,
            FailureAudit audit,
            DeadLetterQueue deadLetters) {
        this.gateway = Objects.requireNonNull(gateway);
        this.audit = Objects.requireNonNull(audit);
        this.deadLetters = Objects.requireNonNull(deadLetters);
    }

    public DeliveryStatus sendWithRetry(
            DeliveryNotice notice, int maxAttempts) {

        Objects.requireNonNull(notice, "notice");
        if (notice.recipient() == null
                || notice.recipient().isBlank()
                || notice.message() == null
                || notice.message().isBlank()
                || maxAttempts <= 0) {
            throw new IllegalArgumentException("Invalid delivery request");
        }

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                gateway.send(notice);
                return DeliveryStatus.SENT;
            } catch (TemporaryDeliveryException ex) {
                audit.recordFailure(notice, attempt);
            }
        }

        deadLetters.enqueue(notice);
        return DeliveryStatus.QUEUED;
    }
}

record DeliveryNotice(String recipient, String message) {}

enum DeliveryStatus {
    SENT, QUEUED
}

interface NotificationGateway {
    void send(DeliveryNotice notice);
}

interface FailureAudit {
    void recordFailure(DeliveryNotice notice, int attempt);
}

interface DeadLetterQueue {
    void enqueue(DeliveryNotice notice);
}

final class TemporaryDeliveryException extends RuntimeException {
    TemporaryDeliveryException(String message) {
        super(message);
    }
}
~~~

Ở ví dụ này, `maxAttempts = 3` có nghĩa là **tổng cộng tối đa ba lần gọi**, bao gồm lượt đầu. Không có chờ, backoff hay mạng thật, nên unit test có thể chạy nhanh và xác định.

**Giới hạn của ví dụ:** production có thể cần giới hạn thời gian, jitter, idempotency, xử lý lỗi audit và dead-letter queue, cùng cơ chế tránh gửi trùng. Các test bằng mock không thay thế kiểm thử tích hợp với cổng gửi và queue thật.

## 5. Test với JUnit Jupiter và MockitoExtension

Các ví dụ sau dùng Java 17 trở lên, JUnit Jupiter và Mockito. Cấu hình Gradle Groovy DSL tối thiểu:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Các phiên bản là bộ ví dụ cố định cho thực hành, không nhằm khẳng định là bản phát hành mới nhất.

Tạo tệp `src/test/java/com/example/delivery/DeliveryServiceTest.java`:

~~~java
package com.example.delivery;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.atMost;
import static org.mockito.Mockito.doNothing;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class DeliveryServiceTest {
    @Mock NotificationGateway gateway;
    @Mock FailureAudit audit;
    @Mock DeadLetterQueue deadLetters;

    private DeliveryService service;

    private final DeliveryNotice notice =
            new DeliveryNotice("buyer@example.com", "Order confirmed");

    @BeforeEach
    void setUp() {
        service = new DeliveryService(gateway, audit, deadLetters);
    }

    @Test
    void sendsOnceAndDoesNotQueueWhenGatewaySucceeds() {
        // void trên mock mặc định không làm gì: đây là nhánh thành công.
        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.SENT, result);
        verify(gateway).send(notice);             // Chính xác một lần.
        verify(audit, never()).recordFailure(eq(notice), anyInt());
        verify(deadLetters, never()).enqueue(notice);
    }

    @Test
    void retriesOnceAfterTemporaryErrorThenSucceeds() {
        doThrow(new TemporaryDeliveryException("Connection reset"))
                .doNothing()
                .when(gateway)
                .send(notice);

        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.SENT, result);
        verify(gateway, times(2)).send(notice);
        verify(audit).recordFailure(notice, 1);
        verify(deadLetters, never()).enqueue(notice);
    }

    @Test
    void queuesAfterEveryAttemptFails() {
        doThrow(new TemporaryDeliveryException("Gateway busy"))
                .when(gateway)
                .send(notice);

        DeliveryStatus result = service.sendWithRetry(notice, 3);

        assertEquals(DeliveryStatus.QUEUED, result);
        verify(gateway, times(3)).send(notice);
        verify(audit, times(3))
                .recordFailure(eq(notice), anyInt());
        verify(deadLetters).enqueue(notice);
    }

    @Test
    void respectsMaximumAttemptBudget() {
        doThrow(new TemporaryDeliveryException("Gateway busy"))
                .when(gateway)
                .send(notice);

        assertEquals(
                DeliveryStatus.QUEUED,
                service.sendWithRetry(notice, 3));

        // Chỉ bảo vệ giới hạn trên: không quá ba lần.
        verify(gateway, atMost(3)).send(notice);
        verify(deadLetters).enqueue(notice);
    }

    @Test
    void rejectsInvalidInputWithoutAnyInteraction() {
        DeliveryNotice invalid = new DeliveryNotice("", "Order confirmed");

        assertThrows(
                IllegalArgumentException.class,
                () -> service.sendWithRetry(invalid, 3));

        verifyNoInteractions(gateway, audit, deadLetters);
    }

    @Test
    void propagatesUnexpectedFailureWithoutQueueing() {
        doThrow(new IllegalStateException("Invalid credentials"))
                .when(gateway)
                .send(notice);

        IllegalStateException ex = assertThrows(
                IllegalStateException.class,
                () -> service.sendWithRetry(notice, 3));

        assertEquals("Invalid credentials", ex.getMessage());
        verify(gateway).send(notice);
        verifyNoInteractions(audit, deadLetters);
    }
}
~~~

**Cách đọc các test:** mỗi phương thức có một mục tiêu nghiệp vụ riêng. Mock chỉ cung cấp tình huống (ví dụ cổng gửi tạm lỗi), SUT thật quyết định có retry hay xếp hàng; assertion và verification chứng minh kết quả.

Câu `verify(gateway, atMost(3)).send(notice)` trong test giới hạn lượt thử chỉ bảo vệ **không vượt ba lần**. Nó không bảo vệ việc phải thử đủ ba lần. Test `queuesAfterEveryAttemptFails` dùng `times(3)` vì trong tình huống đó phải dùng hết ngân sách trước khi xếp hàng.

## 6. times(n): đúng số lần

`times(n)` yêu cầu **chính xác n lời gọi phù hợp**:

~~~java
verify(gateway, times(2)).send(notice);
~~~

Nếu chỉ có một lần gọi, verification thất bại; nếu có ba lần, cũng thất bại.

Với dịch vụ retry, số lần chính xác có thể là hợp đồng: “Một lỗi tạm thời xảy ra, lần thử thứ hai thành công” thì mock phải được gọi đúng **hai lần**. Trong ví dụ:

~~~java
doThrow(new TemporaryDeliveryException("Connection reset"))
        .doNothing()
        .when(gateway)
        .send(notice);

DeliveryStatus result = service.sendWithRetry(notice, 3);

assertEquals(DeliveryStatus.SENT, result);
verify(gateway, times(2)).send(notice);
~~~

Cả kết quả `SENT` và `times(2)` đều quan trọng. Nếu implementation vẫn gọi thêm sau khi đã thành công, `times(2)` phát hiện lỗi gửi trùng.

### 6.1. times(1) là mặc định

~~~java
verify(gateway).send(notice);
verify(gateway, times(1)).send(notice);
~~~

Hai câu lệnh mang cùng ý nghĩa. Dùng dạng ngắn khi “một lần” là điều tự nhiên; dạng tường minh có thể hữu ích khi so sánh với `times(2)` trong tài liệu.

### 6.2. times(0) và never()

~~~java
verify(deadLetters, times(0)).enqueue(notice);
verify(deadLetters, never()).enqueue(notice);
~~~

Hai câu lệnh đều yêu cầu **không có lời gọi khớp**. Dùng `never()` khi muốn diễn đạt một hành động bị cấm.

## 7. never(): điều không được phép xảy ra

`never()` rất hữu ích để bảo vệ một nhánh lỗi hoặc tránh tác dụng phụ. Ví dụ:

~~~java
verify(deadLetters, never()).enqueue(notice);
~~~

Khi gửi thành công, thông báo không được đưa vào dead-letter queue. Nếu điều này bị vi phạm, có nguy cơ tạo gửi trùng sau đó.

Nhưng `never()` **không có nghĩa** mock chưa được gọi bất kỳ phương thức nào. Nó chỉ kiểm tra lời gọi phù hợp với **phương thức và đối số** được nêu:

~~~java
verify(deadLetters, never()).enqueue(notice);
~~~

Câu trên vẫn có thể pass nếu SUT gọi `deadLetters.enqueue(otherNotice)`. Nếu yêu cầu là **không gọi enqueue với bất kỳ đối số nào**, có thể viết:

~~~java
verify(deadLetters, never()).enqueue(
        org.mockito.ArgumentMatchers.any());
~~~

Với `any()`, Mockito khớp cả null, nên câu này bao quát mọi đối số hợp lệ về mặt Java của phương thức. Nếu yêu cầu là mock **không bị tương tác theo bất kỳ phương thức nào**, dùng `verifyNoInteractions(deadLetters)`.

### 7.1. Không tương tác hoàn toàn và không gọi phương thức cụ thể

| Ý định | Công cụ phù hợp |
| --- | --- |
| Không gọi `enqueue` với đúng `notice` | `verify(queue, never()).enqueue(notice)` |
| Không gọi `enqueue` với bất kỳ đối số nào | `verify(queue, never()).enqueue(any())` |
| Không có lời gọi nào tới mock `queue` | `verifyNoInteractions(queue)` |
| Không còn lời gọi nào chưa được verify | `verifyNoMoreInteractions(queue)` |

`verifyNoMoreInteractions` khác `verifyNoInteractions`: nó kiểm tra phần **chưa được verification xử lý**, và thường không cần cho mọi test. Lạm dụng nó có thể khiến test vỡ khi refactor thêm một lời gọi hợp lệ không ảnh hưởng nghiệp vụ.

### 7.2. Vì sao kiểm tra “không làm gì” có ý nghĩa?

Một unit test chỉ assert `DeliveryStatus.SENT` có thể bỏ qua lỗi service vừa gửi xong lại enqueue thông báo. `never()` bảo vệ một **bất biến nghiệp vụ**: chỉ chuyển vào queue khi các lượt gửi đã thất bại.

Ngược lại, tránh thêm `never()` cho hàng loạt helper nội bộ không liên quan đến trạng thái công khai hoặc tác dụng ngoài. Mọi assertion phải có lý do.

## 8. atLeast(n): giới hạn dưới

`atLeast(n)` thành công nếu số lời gọi phù hợp **bằng hoặc lớn hơn n**:

~~~java
verify(gateway, atLeast(2)).send(notice);
~~~

Câu này thể hiện “phải có ít nhất hai lần thử”, phù hợp khi hợp đồng yêu cầu **có retry sau lỗi tạm thời** nhưng không quy định số lần cụ thể trong kịch bản đang kiểm tra.

Có thể minh họa bằng test bổ sung:

~~~java
@Test
void retriesAtLeastOnceAfterTemporaryFailure() {
    doThrow(new TemporaryDeliveryException("Busy"))
            .doNothing()
            .when(gateway)
            .send(notice);

    DeliveryStatus result = service.sendWithRetry(notice, 3);

    assertEquals(DeliveryStatus.SENT, result);
    verify(gateway, org.mockito.Mockito.atLeast(2)).send(notice);
    verify(deadLetters, never()).enqueue(notice);
}
~~~

Đây là test hợp lệ, nhưng riêng `atLeast(2)` sẽ không phát hiện nếu service gọi đến bốn lần. Nếu yêu cầu thật là thành công ở lần thứ hai phải dừng ngay, `times(2)` chính xác hơn. Do đó **cần dùng chế độ phản ánh hợp đồng**, không chỉ chọn một điều kiện dễ pass.

### 8.1. atLeastOnce() và atLeast(1)

~~~java
verify(gateway, atLeastOnce()).send(notice);
verify(gateway, atLeast(1)).send(notice);
~~~

Hai câu trên tương đương. Chúng có ích khi chỉ cần chứng minh hành động được thực hiện **ít nhất một lần**. Chúng không đảm bảo hành động không bị lặp lại quá nhiều.

## 9. atMost(n): giới hạn trên

`atMost(n)` thành công nếu số lời gọi phù hợp **không vượt quá n**:

~~~java
verify(gateway, atMost(3)).send(notice);
~~~

Ví dụ, giới hạn ba lần thử có thể bảo vệ hệ thống bên ngoài khỏi việc nhận quá nhiều yêu cầu khi bị lỗi liên tục.

Nhưng cần đọc chính xác: `atMost(3)` cho phép **0, 1, 2 hoặc 3 lần**. Nó không chứng minh service đã retry và không chứng minh đã dùng đủ ngân sách trước khi bỏ cuộc.

### 9.1. Khi giới hạn trên là đủ

Nếu hợp đồng là “Không bao giờ gọi một hệ thống quá ba lần trong một lần xử lý” thì:

~~~java
verify(gateway, atMost(3)).send(notice);
~~~

là kiểm tra phù hợp. Có thể dùng thêm assertion kết quả để chắc service thật sự hoàn thành nhánh cần kiểm tra.

### 9.2. Khi cần cả giới hạn dưới và giới hạn trên

Nếu hợp đồng là “Với ba lần liên tiếp thất bại, phải thử **đúng ba lần** rồi mới đẩy vào queue”, hãy dùng:

~~~java
verify(gateway, times(3)).send(notice);
~~~

Về mặt logic đếm, hai verification:

~~~java
verify(gateway, atLeast(3)).send(notice);
verify(gateway, atMost(3)).send(notice);
~~~

cùng buộc số lời gọi bằng ba. Tuy nhiên `times(3)` ngắn hơn và nói rõ ý định hơn trong test production.

### 9.3. atMostOnce()

~~~java
verify(gateway, atMostOnce()).send(notice);
~~~

Tương đương `atMost(1)`: cho phép **0 hoặc 1** lời gọi. Nếu nghiệp vụ đòi hỏi chắc chắn đã gọi đúng một lần thì dùng `verify(gateway).send(notice)` thay vì `atMostOnce()`.

## 10. Matcher quyết định những lời gọi nào được đếm

Mockito đếm các lời gọi **khớp phương thức và đối số verification**. Điều này quan trọng khi cùng một mock nhận nhiều request khác nhau.

Giả sử SUT đã gọi:

~~~java
gateway.send(noticeA);
gateway.send(noticeA);
gateway.send(noticeB);
~~~

Khi đó:

~~~java
verify(gateway, times(2)).send(noticeA);  // Hai lời gọi khớp noticeA.
verify(gateway, times(1)).send(noticeB);  // Một lời gọi khớp noticeB.
verify(gateway, times(3)).send(any());    // Cả ba lời gọi được đếm.
~~~

Các đoạn này chỉ minh họa cách Mockito đếm tương tác sau lời gọi SUT; chúng không phải những lệnh nên chèn vào production code.

**Lưu ý:** dùng `verify(gateway, atMost(3)).send(noticeA)` **không tự giới hạn** số lần gửi `noticeB`. Nếu hợp đồng là giới hạn mọi lần gọi tới gateway, hãy kiểm tra toàn bộ lời gọi với matcher phù hợp:

~~~java
verify(gateway, atMost(3)).send(any());
~~~

Chỉ dùng matcher rộng khi đó là điều test muốn phát biểu. Khi cần bảo đảm đúng người nhận, SKU hoặc nội dung thông báo, verify bằng đối số chính xác thường mạnh hơn.

### 10.1. eq và anyInt trong cùng lời gọi

`FailureAudit` nhận một notice và số thứ tự lần thử:

~~~java
void recordFailure(DeliveryNotice notice, int attempt);
~~~

Muốn kiểm tra đúng ba lần ghi lỗi cho notice nhưng không quan tâm số thứ tự cụ thể:

~~~java
verify(audit, times(3))
        .recordFailure(eq(notice), anyInt());
~~~

Khi một đối số đã dùng matcher (`anyInt()`), các đối số còn lại của **cùng lời gọi** cũng phải dùng matcher, nên viết `eq(notice)`.

Nếu số thứ tự lần thử quan trọng, hãy kiểm tra chính xác:

~~~java
verify(audit).recordFailure(notice, 1);
verify(audit).recordFailure(notice, 2);
verify(audit).recordFailure(notice, 3);
~~~

Đây là kiểm tra hợp lý nếu audit **phải** ghi đúng số thứ tự 1, 2 và 3. Ngược lại, không nên đưa các chi tiết của vòng lặp vào test nếu chúng không phải quy tắc nghiệp vụ.

## 11. Kết hợp ArgumentCaptor để xem nhiều đối số đã nhận

Đôi khi SUT tạo request mới ở mỗi lần gọi và chỉ biết cấu trúc kỳ vọng, không giữ sẵn tham chiếu. Khi đó `ArgumentCaptor` giúp xem lại tất cả đối số đã được mock nhận:

~~~java
org.mockito.ArgumentCaptor<DeliveryNotice> captor =
        org.mockito.ArgumentCaptor.forClass(DeliveryNotice.class);

verify(gateway, times(2)).send(captor.capture());

assertEquals(
        java.util.List.of(notice, notice),
        captor.getAllValues());
~~~

`getAllValues()` trả về danh sách các đối số bắt được qua hai lời gọi `send` phù hợp. Với record `DeliveryNotice`, `equals` dựa trên các thành phần của record, nên so với `List.of(notice, notice)` diễn đạt được nội dung mong đợi.

Trong ví dụ hiện tại, `verify(gateway, times(2)).send(notice)` đã đủ ngắn gọn. Captor có ích hơn khi cần kiểm tra các trường của request do SUT tự dựng, ví dụ timestamp, retry metadata hoặc idempotency key.

**Không cần vừa captor, vừa verify chính xác, vừa verify mọi helper** nếu tất cả chỉ chứng minh cùng một điều. Chọn assertion thể hiện rõ hợp đồng với ít chi tiết triển khai nhất.

## 12. Phân biệt mock, stub, fake và spy khi verify

Các thuật ngữ test double có liên quan nhưng vai trò khác nhau:

| Test double | Vai trò trong ví dụ | Có nhất thiết verify số lần gọi? |
| --- | --- | --- |
| **Stub** | Gateway được cấu hình `doThrow(...).doNothing()` để mô phỏng lỗi rồi phục hồi | Không; stub tạo tình huống, verification là bước riêng |
| **Mock** | Gateway, audit hoặc queue do Mockito tạo và được verify tại ranh giới | Chỉ khi số lần/tương tác có ý nghĩa |
| **Fake** | Một queue in-memory giữ thông báo để test đọc lại trạng thái | Có thể assert dữ liệu trong queue thay vì verify lời gọi |
| **Spy** | Bọc một fake hoặc implementation thật, vẫn có thể chạy phương thức thật | Cẩn trọng vì spy có thể tạo tác dụng phụ thật |

Một fake queue bằng `List<DeliveryNotice>` có thể giúp test khẳng định sau khi gửi thất bại, danh sách chứa đúng một thông báo. Khi đó kiểm tra **trạng thái** thường ít phụ thuộc chi tiết gọi method hơn `verify`.

`verify` đặc biệt có giá trị ở ranh giới cần bảo đảm hành động **được yêu cầu** hoặc **không được yêu cầu**, chẳng hạn tránh gửi thông báo trùng hoặc giới hạn số lượt truy cập gateway.

## 13. verifyNoInteractions và verifyNoMoreInteractions

Hai API này thường bị nhầm với `never()`:

### 13.1. verifyNoInteractions

~~~java
verifyNoInteractions(gateway, audit, deadLetters);
~~~

Khẳng định **không có bất kỳ tương tác nào** với các mock đã nêu. Nó phù hợp với test kiểm tra dữ liệu sai, vì SUT phải từ chối trước khi truy cập phụ thuộc.

### 13.2. verifyNoMoreInteractions

~~~java
verify(gateway).send(notice);
verifyNoMoreInteractions(gateway);
~~~

Dòng thứ hai yêu cầu không còn tương tác nào với gateway **chưa được verification xác minh**. Việc gọi thêm một phương thức hoặc gọi thêm `send` với đối số khác có thể khiến test thất bại.

Dùng API này có chọn lọc khi việc **không có thêm bất kỳ tương tác nào** là yêu cầu thật. Đưa `verifyNoMoreInteractions` vào mọi test có thể làm chúng dễ vỡ khi refactor thêm logging, metric hoặc lời gọi không ảnh hưởng hành vi công khai.

**So sánh nhanh:**

- `never().send(notice)`: chỉ cấm lời gọi `send` với notice khớp.
- `verifyNoInteractions(gateway)`: cấm tất cả lời gọi tới gateway.
- `verifyNoMoreInteractions(gateway)`: sau các `verify` đã thực hiện, không được còn tương tác chưa xác minh.

## 14. Những lỗi thường gặp khi kiểm chứng số lần gọi

| Dấu hiệu | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `Wanted 2 times but was 1 time` | SUT gọi ít hơn yêu cầu hoặc stub khiến dừng sớm | Kiểm tra kịch bản và hợp đồng số lần |
| `Wanted 1 time but was 2 times` | SUT gọi lặp, có thể retry hoặc gửi trùng | Xem hành vi retry và điều kiện dừng |
| `never()` pass dù có lời gọi tới cùng method | Verification chỉ đếm các đối số khớp | Dùng `any()` để bao quát method hoặc `verifyNoInteractions` khi cần |
| `atMost(3)` pass dù không gọi lần nào | Giới hạn trên cho phép số lần bằng 0 | Thêm assertion hoặc `atLeast(1)` nếu phải thực hiện hành động |
| `atLeast(2)` pass dù gọi quá nhiều | Không có giới hạn trên | Thêm `atMost` hoặc dùng `times` nếu số lần phải chính xác |
| `InvalidUseOfMatchersException` | Trộn matcher với đối số thô | Dùng `eq(...)` cho đối số cố định |
| `Wanted but not invoked` | Verify nhầm mock hoặc SUT chưa nhận mock đó | Kiểm tra constructor injection và phạm vi mock |
| `UnnecessaryStubbingException` | Stub không được dùng trong nhánh test | Stub tại đúng phương thức test, bỏ stub dư |
| Test vỡ khi refactor dù chức năng đúng | Verify số lần hoặc thứ tự thuộc triển khai nội bộ | Chuyển sang assert đầu ra và chỉ verify tác dụng ngoài |
| Test chỉ verify mà không assert kết quả | Tương tác đúng nhưng kết quả trả về vẫn có thể sai | Kết hợp assertion với verify ở nơi cần thiết |

### 14.1. atLeast và atMost không phải “khoảng chờ”

`atLeast(2)` không nói rằng Mockito phải chờ tới khi có hai lần gọi. `atMost(3)` cũng không tự ngăn SUT gọi lần thứ tư. Chúng **kiểm tra lịch sử tương tác** tại thời điểm `verify` được gọi.

Với luồng bất đồng bộ, bài test cần cơ chế đồng bộ hóa thích hợp để biết công việc đã hoàn thành trước khi verify; không dùng các chế độ đếm thay cho việc chờ hoặc xác minh trạng thái hoàn thành.

### 14.2. Tương tác không chứng minh tích hợp thật hoạt động

`verify(gateway).send(notice)` chứng minh SUT đã gọi **mock**. Nó không chứng minh client HTTP, SMTP hay message broker thật đã nhận request. Những điều đó cần integration test hoặc contract test riêng.

## 15. Quy trình thiết kế test tương tác vừa đủ

Khi định viết một `verify`, hãy tự hỏi:

1. **Đây có phải tác dụng nghiệp vụ cần bảo vệ?** Ví dụ “không gửi trùng” hoặc “không quá ba lần retry”.
2. **Điều cần khẳng định là có gọi, không gọi, ít nhất, nhiều nhất hay chính xác?** Chọn chế độ tương ứng.
3. **Đối số nào quan trọng?** Dùng giá trị cụ thể hoặc matcher có mục đích; tránh `any()` quá rộng nếu có thể che lỗi.
4. **Có thể kiểm tra bằng trạng thái hoặc kết quả công khai không?** Nếu có, ưu tiên assertion kết quả và chỉ thêm verification khi tương tác mang ý nghĩa riêng.
5. **Nếu refactor thay số lời gọi nội bộ nhưng vẫn giữ hợp đồng, test có nên fail không?** Nếu không, bỏ verification đó.
6. **Test đã chạy SUT thật chưa?** Stubbing chỉ tạo phản hồi; `verify` sau đó mới kiểm tra lời gọi đã xảy ra.

Ví dụ, test `sendsOnceAndDoesNotQueueWhenGatewaySucceeds` chỉ cần xác nhận `SENT`, gateway được gọi một lần và queue không được gọi. Nó không cần verify mọi bước trong implementation.

## 16. Bài tập thực hành

### Bài 1 — Bảng kết quả verify

Giả sử gateway được gọi 0, 1, 2, 3 hoặc 4 lần. Điền kết quả pass/fail của `times(2)`, `never()`, `atLeast(2)`, `atMost(3)` trước khi xem lại bảng ở mục 2.

### Bài 2 — Retry một lần rồi thành công

Cấu hình `doThrow(...).doNothing()` cho gateway. Gọi `sendWithRetry(notice, 3)`; assert `SENT`, verify `times(2)` ở gateway và `never()` ở queue. Thử đổi implementation để gọi gateway lần ba sau khi thành công và quan sát test thất bại.

### Bài 3 — Chỉ cần giới hạn tối đa

Viết một test với `atMost(3)`. Thử sửa SUT để trả `QUEUED` ngay sau một lần lỗi; kiểm tra xem verification có bắt lỗi không. Thêm `times(3)` khi quy tắc yêu cầu dùng đủ ba lần thử rồi mới queue.

### Bài 4 — Không gửi nhầm request

Tạo hai `DeliveryNotice` khác nhau. Cho SUT gửi `noticeB` nhưng test đang kiểm tra `never().send(noticeA)`. Giải thích vì sao verification đó vẫn có thể pass. Đổi sang `never().send(any())` khi hợp đồng là không được gửi bất kỳ notice nào.

### Bài 5 — atLeast và atMost

Viết hai assertion `verify(gateway, atLeast(2)).send(notice)` và `verify(gateway, atMost(3)).send(notice)`. Thử lần lượt với một, hai, ba và bốn lời gọi để thấy hai điều kiện kết hợp tạo khoảng từ 2 đến 3.

### Bài 6 — Kiểm tra dữ liệu audit

Ở kịch bản ba lần thất bại, thay verification tổng quát bằng ba verification cụ thể cho `recordFailure(notice, 1)`, `recordFailure(notice, 2)` và `recordFailure(notice, 3)`. Giải thích khi nào số thứ tự attempt là phần của hợp đồng audit.

### Bài 7 — Dùng ArgumentCaptor

Bắt các đối số `DeliveryNotice` đi qua `gateway.send` trong kịch bản retry một lần, rồi assert `getAllValues()` chứa đúng hai notice. So sánh với cách ngắn hơn `verify(gateway, times(2)).send(notice)`.

### Bài 8 — Phân biệt zero interaction

Viết ba test lần lượt dùng `never()`, `verifyNoInteractions` và `verifyNoMoreInteractions`. Tạo một lời gọi mock có đối số khác để quan sát cách các API đưa ra kết quả khác nhau.

## 17. Checklist hoàn thành

- [ ] Phân biệt `times(n)`, `never()`, `atLeast(n)` và `atMost(n)`.
- [ ] Biết `verify(mock).method(args)` tương đương `times(1)`.
- [ ] Biết `never()` tương đương `times(0)`.
- [ ] Biết `atMost(n)` cho phép **0** lời gọi, và `atLeast(n)` không đặt giới hạn trên.
- [ ] Dùng `times(n)` khi chính xác n lần là yêu cầu nghiệp vụ.
- [ ] Hiểu verification đếm những lời gọi **khớp đối số**, không nhất thiết mọi lời gọi của mock.
- [ ] Chọn `any()`, `eq(...)`, `anyInt()` có chủ đích và đúng quy tắc matcher.
- [ ] Phân biệt `never()`, `verifyNoInteractions` và `verifyNoMoreInteractions`.
- [ ] Có assertion kết quả nghiệp vụ bên cạnh verification khi cần.
- [ ] Không sử dụng verify số lần hoặc thứ tự của helper nội bộ nếu không phải hợp đồng.
- [ ] Hiểu mock cô lập phụ thuộc nhưng không xác minh kết nối với hệ thống thật.

**Ghi nhớ:** `times`, `never`, `atLeast` và `atMost` là công cụ để diễn đạt quy tắc **số lần tương tác với phụ thuộc**. Hãy xác định quy tắc nghiệp vụ trước, sau đó chọn chế độ kiểm chứng hẹp vừa đủ. Việc đó giúp test phát hiện các lỗi như gửi trùng, thiếu retry hoặc vượt ngân sách mà không trở nên mong manh trước refactor hợp lệ.

