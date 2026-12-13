# Kiểm tra quy tắc nghiệp vụ trước khi gọi phụ thuộc

Một unit test không chỉ cần chứng minh hàm trả về đúng kết quả. Với những thao tác có tác dụng phụ như chuyển tiền, tạo đơn hàng hoặc gửi email, test còn phải bảo vệ một nguyên tắc quan trọng: **khi đầu vào vi phạm quy tắc nghiệp vụ có thể kiểm tra ngay, hệ thống phải từ chối trước khi gọi các phụ thuộc không cần thiết**.

Ví dụ, yêu cầu chuyển khoản số tiền âm phải bị từ chối ngay, không cần hỏi số dư và càng không được gửi lệnh chuyển tiền. Ngược lại, để kết luận một yêu cầu hợp lệ về hình thức **không đủ số dư**, ứng dụng buộc phải hỏi nguồn dữ liệu số dư trước rồi mới biết cần từ chối. Hai tình huống này khác nhau về những tương tác được phép xảy ra.

Bài học thuộc chương **Kiểm thử nghiệp vụ** trong module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ dùng Java 17, JUnit 5 và Mockito để mô hình hóa quy tắc, cô lập dependency bằng mock/stub, kiểm tra `verifyNoInteractions` và `never()` đúng phạm vi, dùng `ArgumentCaptor` cho nhánh thành công, và tránh tạo test dễ vỡ bằng cách xác minh mọi bước nội bộ không cần thiết.

## 1. Xác định rõ hợp đồng “trước khi gọi phụ thuộc”

Trước khi test, cần phân biệt **quy tắc thuần túy trên đầu vào** với **quy tắc cần thông tin từ bên ngoài**.

| Nhóm quy tắc | Ví dụ | Dependency có cần được gọi để quyết định? | Tương tác mong đợi khi không đạt |
| --- | --- | --- | --- |
| **Kiểm tra cấu trúc** | Request `null`, tài khoản nguồn rỗng | Không | Không gọi repository, gateway, publisher |
| **Kiểm tra giá trị** | Số tiền không dương, vượt hạn mức cố định | Không | Không gọi dependency |
| **Kiểm tra quan hệ giữa các trường** | Tài khoản nguồn trùng tài khoản đích | Không | Không gọi dependency |
| **Quy tắc dựa trên dữ liệu bên ngoài** | Số dư hiện tại không đủ | Có, cần đọc số dư | Cho phép đọc số dư, **không** thực hiện chuyển tiền |
| **Quy tắc dựa trên quyền truy cập** | Người dùng không được phép thao tác trên tài khoản | Có thể cần cổng xác thực/ủy quyền | Có thể gọi cổng xác thực, **không** gọi cổng thực thi |
| **Thao tác được chấp nhận** | Input hợp lệ, đủ số dư và được phép | Có | Gọi đúng dependency thực thi với thông tin nghiệp vụ cần thiết |

“Không gọi phụ thuộc” phải luôn được hiểu **có phạm vi**. Khi input sai mà ta có đủ dữ liệu để từ chối, thường không cần gọi bất cứ cổng ngoài nào. Nhưng khi thiếu số dư hay quyền truy cập là kết quả của một câu trả lời từ dependency, việc cấm cả lời gọi tra cứu đó sẽ khiến test mâu thuẫn với logic nghiệp vụ.

**Quy tắc thiết kế:** kiểm tra những điều kiện có thể quyết định từ dữ liệu đã có **trước khi** mở rộng tương tác ra ngoài; sau đó chỉ gọi đúng cổng cần thiết để đánh giá điều kiện tiếp theo.

## 2. Vì sao điều kiện này quan trọng?

Từ chối sớm (*fail fast*) có nhiều lợi ích hơn việc ném đúng một exception:

1. **Ngăn tác dụng phụ không hợp lệ.** Không tạo giao dịch, gửi thông báo hay xuất hóa đơn từ một yêu cầu sai.
2. **Giảm I/O vô ích.** Không cần truy cập database hoặc network khi số tiền đã bằng 0.
3. **Giảm phụ thuộc vào trạng thái môi trường.** Validation thuần túy không nên thất bại vì gateway chậm hoặc mất kết nối.
4. **Làm rõ thứ tự ưu tiên của workflow.** Quy tắc đơn giản được kiểm tra trước; quy tắc cần dữ liệu ngoài chỉ được đánh giá khi input đã hợp lệ.
5. **Cải thiện an toàn và bảo mật.** Không đưa lệnh không hợp lệ đến cổng có tác dụng phụ; với thông tin nhạy cảm, tránh ghi thêm dữ liệu ngoài phạm vi cần thiết.
6. **Giúp test cho tín hiệu rõ.** Khi một mock không được phép nhận lời gọi, `verifyNoInteractions(mock)` thể hiện được yêu cầu này.

Tuy nhiên, mục tiêu không phải “càng ít lời gọi càng tốt” một cách tuyệt đối. Ví dụ kiểm tra hạn mức **động** dựa vào chính sách người dùng bắt buộc có thể phải gọi `PolicyPort`; chỉ cổng thực thi lệnh tiền mới phải giữ nguyên trạng thái không được gọi khi kết quả chính sách là từ chối.

## 3. Ví dụ nghiệp vụ: chuyển khoản VND có ba lớp bảo vệ

Ta xây một `TransferService` với hợp đồng:

1. Request không được `null`.
2. Tài khoản nguồn và đích phải có mã không rỗng, không trùng nhau.
3. Số tiền VND phải dương và **không vượt quá 50.000.000 VND** mỗi yêu cầu.
4. Loại tiền phải là `"VND"`.
5. Chỉ khi các điều kiện trên đúng, gọi cổng số dư để xem tài khoản nguồn có đủ tiền không.
6. Chỉ khi số dư đủ, gọi cổng thực thi chuyển khoản.

Hạn mức 50.000.000 VND là **quy tắc minh họa của bài**, không phải khẳng định về giới hạn giao dịch của ngân hàng ngoài đời. Ta dùng `long amountVnd` để biểu diễn số VND nguyên, tránh `double` và các sai lệch số thực.

### 3.1. DTO, cổng phụ thuộc và exception

```java
record TransferRequest(
    String fromAccount,
    String toAccount,
    long amountVnd,
    String currency
) {}

record TransferInstruction(
    String fromAccount,
    String toAccount,
    long amountVnd,
    String currency
) {}

interface BalancePort {
    long availableVnd(String accountId);
}

interface TransferPort {
    String execute(TransferInstruction instruction);
}

final class InsufficientFundsException extends RuntimeException {
    InsufficientFundsException() {
        super("Insufficient balance");
    }
}
```

`BalancePort` chỉ đọc số dư, còn `TransferPort` đại diện một thao tác có tác dụng phụ. Trong unit test, chúng được thay bằng Mockito mock; không cần có database hoặc ngân hàng thật.

`TransferRequest` và `TransferInstruction` là Java `record` bất biến theo các field đã khai báo. `equals()` của chúng so sánh giá trị từng thành phần; điều này thuận tiện cho việc kiểm tra dữ liệu nhưng không bắt buộc phải assert toàn bộ object trong mọi test.

### 3.2. Service thật: validation trước, dependency sau

```java
import java.util.Objects;

final class TransferService {
    static final long MAX_TRANSFER_VND = 50_000_000L;

    private final BalancePort balances;
    private final TransferPort transfers;

    TransferService(BalancePort balances, TransferPort transfers) {
        this.balances = Objects.requireNonNull(balances);
        this.transfers = Objects.requireNonNull(transfers);
    }

    String transfer(TransferRequest request) {
        validateRequest(request);

        long available = balances.availableVnd(request.fromAccount());
        if (available < request.amountVnd()) {
            throw new InsufficientFundsException();
        }

        TransferInstruction instruction = new TransferInstruction(
            request.fromAccount(),
            request.toAccount(),
            request.amountVnd(),
            request.currency()
        );
        return transfers.execute(instruction);
    }

    private void validateRequest(TransferRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("request is required");
        }
        if (request.fromAccount() == null
                || request.fromAccount().isBlank()) {
            throw new IllegalArgumentException("source is required");
        }
        if (request.toAccount() == null
                || request.toAccount().isBlank()) {
            throw new IllegalArgumentException("destination is required");
        }
        if (request.fromAccount().equals(request.toAccount())) {
            throw new IllegalArgumentException("accounts must differ");
        }
        if (request.amountVnd() <= 0
                || request.amountVnd() > MAX_TRANSFER_VND) {
            throw new IllegalArgumentException("invalid amount");
        }
        if (!"VND".equals(request.currency())) {
            throw new IllegalArgumentException("unsupported currency");
        }
    }
}
```

Đây là một service thuần Java, được tiêm dependency qua constructor. `validateRequest` không gọi bất cứ cổng ngoài nào; nó chỉ kiểm tra dữ liệu đã có. Sau khi validation hoàn tất, service hỏi `BalancePort`; chỉ khi đủ số dư mới gọi `TransferPort`.

**Không cần spy để verify trực tiếp method private `validateRequest`.** Quy tắc đáng bảo vệ là **input sai → lỗi nghiệp vụ → không có tương tác ngoài**. Test dựa vào hành vi này ổn định hơn khi chuyển validation từ helper riêng sang validator class hoặc thay đổi cấu trúc nội bộ.

### 3.3. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Nhận TransferRequest"] --> B{"Request và các field hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    C --> D["Không gọi BalancePort và TransferPort"]
    B -- "Có" --> E["BalancePort.availableVnd"]
    E --> F{"Đủ số dư?"}
    F -- "Không" --> G["InsufficientFundsException"]
    G --> H["Không gọi TransferPort"]
    F -- "Có" --> I["TransferPort.execute"]
    I --> J["Trả mã giao dịch"]
```

Biểu đồ cho thấy hai mức phủ định:

- Input sai **trước truy vấn**: không gọi bất kỳ cổng nào.
- Số dư không đủ **sau truy vấn**: cổng đọc số dư đã được gọi nhưng cổng chuyển khoản chưa được gọi.

## 4. Test input sai bằng `verifyNoInteractions`

Đây là test trọng tâm nhất của bài: mỗi input sai phải bị từ chối **mà không cần phụ thuộc nào**. Ta dùng JUnit 5 Parameterized Tests để bao phủ nhiều giá trị.

```java
import java.util.stream.Stream;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class TransferValidationTest {
    @Mock
    BalancePort balances;

    @Mock
    TransferPort transfers;

    private TransferService service;

    @BeforeEach
    void setUp() {
        service = new TransferService(balances, transfers);
    }

    static Stream<Arguments> invalidRequests() {
        return Stream.of(
            Arguments.of("null request", (TransferRequest) null),
            Arguments.of("null source",
                new TransferRequest(null, "B-2", 1_000L, "VND")),
            Arguments.of("blank source",
                new TransferRequest(" ", "B-2", 1_000L, "VND")),
            Arguments.of("null destination",
                new TransferRequest("A-1", null, 1_000L, "VND")),
            Arguments.of("blank destination",
                new TransferRequest("A-1", "", 1_000L, "VND")),
            Arguments.of("same accounts",
                new TransferRequest("A-1", "A-1", 1_000L, "VND")),
            Arguments.of("zero amount",
                new TransferRequest("A-1", "B-2", 0L, "VND")),
            Arguments.of("negative amount",
                new TransferRequest("A-1", "B-2", -1L, "VND")),
            Arguments.of("amount exceeds limit",
                new TransferRequest("A-1", "B-2", 50_000_001L, "VND")),
            Arguments.of("null currency",
                new TransferRequest("A-1", "B-2", 1_000L, null)),
            Arguments.of("unsupported currency",
                new TransferRequest("A-1", "B-2", 1_000L, "USD"))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidRequests")
    void rejectsInvalidRequestBeforeTouchingPorts(
        String scenario, TransferRequest request
    ) {
        assertThrows(IllegalArgumentException.class,
            () -> service.transfer(request));

        verifyNoInteractions(balances, transfers);
    }
}
```

Giải thích:

1. `MockitoExtension` khởi tạo mock mới cho mỗi lần thực thi test theo vòng đời mặc định của JUnit 5.
2. `@BeforeEach` chỉ tạo **SUT thật**, không stub hoặc gọi các cổng.
3. Mỗi phần tử của `@MethodSource` là một kịch bản đầu vào sai.
4. `assertThrows` kiểm tra yêu cầu bị từ chối; test không phụ thuộc thông báo exception cụ thể nếu thông báo không thuộc hợp đồng.
5. `verifyNoInteractions(balances, transfers)` chứng minh **không có lời gọi nào** tới cả hai mock.

Để dùng `@ParameterizedTest`, dự án cần dependency `junit-jupiter-params` tương thích với JUnit Jupiter. Các kiểu nghiệp vụ `TransferService`, `TransferRequest` và hai port đã được khai báo ở mục 3.

**Tại sao không stub trước?** Những nhánh này không được gọi dependency. Nếu đưa `when(balances.availableVnd("A-1")).thenReturn(...)` vào `@BeforeEach`, stub đó sẽ không được dùng ở các test input sai và có thể gây `UnnecessaryStubbingException` khi dùng `STRICT_STUBS`. Việc bỏ stub còn làm test ngắn và làm rõ rằng validation thuần túy không cần I/O.

## 5. `verifyNoInteractions` khác `never()` như thế nào?

Với một mock có nhiều method, hai loại verification phủ định có phạm vi khác nhau.

```java
verifyNoInteractions(transfers);
```

Yêu cầu **toàn bộ mock `transfers` chưa nhận lời gọi nào**. Nó phù hợp khi nhánh nghiệp vụ phải dừng trước khi đụng tới dependency.

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(transfers, never()).execute(any());
```

Chỉ yêu cầu **method `execute(...)` không được gọi với đối số khớp matcher**. Nếu `TransferPort` còn có method `isHealthy()` hoặc `traceStatus()` và các method đó đã được gọi, `never().execute(any())` vẫn có thể đạt, trong khi `verifyNoInteractions(transfers)` thất bại.

| API | Phạm vi cấm | Phù hợp khi |
| --- | --- | --- |
| `verifyNoInteractions(balances, transfers)` | Mọi lời gọi trên **cả hai mock** | Input sai phải từ chối trước toàn bộ dependency |
| `verifyNoInteractions(transfers)` | Mọi lời gọi trên cổng thực thi | Đã tra số dư nhưng không được chạm tới cổng chuyển tiền |
| `verify(transfers, never()).execute(any())` | Các lời gọi `execute` khớp matcher | Chỉ cấm hành vi thực thi, còn method phụ khác có thể hợp lệ |
| `verify(transfers, times(0)).execute(any())` | Tương đương `never()` về số lần bằng 0 | Có thể dùng nhưng `never()` biểu đạt chủ đích dễ đọc hơn |
| `verifyNoMoreInteractions(transfers)` | Không có lời gọi **chưa được verify** khác | Không có nghĩa mock chưa từng được gọi |

**Matcher cũng xác định độ rộng của phủ định.** `never().execute(eq(instruction))` chỉ cấm một giá trị `instruction`; một lệnh khác vẫn có thể lọt qua. Với `any(TransferInstruction.class)`, các phiên bản Mockito hiện đại thường không khớp `null`; `any()` tổng quát có thể khớp `null`. Nếu muốn khẳng định *hoàn toàn không có tương tác với cổng thực thi*, `verifyNoInteractions(transfers)` vừa rõ vừa tránh bẫy matcher.

Không mặc định thêm `verifyNoMoreInteractions(...)` vào cuối mọi test. Nó có thể khiến test thất bại khi service thêm một tương tác phụ hợp lệ, dù quy tắc cấm chuyển tiền trên input sai vẫn được bảo vệ.

## 6. Quy tắc số dư: được phép đọc, không được chuyển

Sau khi input đã hợp lệ, service **phải gọi** `BalancePort` mới biết số dư. Đây là tình huống không thể dùng `verifyNoInteractions(balances, transfers)`.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class TransferInsufficientFundsTest {
    @Mock
    BalancePort balances;

    @Mock
    TransferPort transfers;

    @Test
    void refusesTransferAfterReadingInsufficientBalance() {
        when(balances.availableVnd("A-1")).thenReturn(500L);
        TransferService service = new TransferService(balances, transfers);

        TransferRequest request =
            new TransferRequest("A-1", "B-2", 1_000L, "VND");

        assertThrows(InsufficientFundsException.class,
            () -> service.transfer(request));

        verify(balances).availableVnd("A-1");
        verifyNoInteractions(transfers);
    }
}
```

Test kiểm tra hai điều khác nhau:

- `BalancePort` được hỏi số dư tài khoản nguồn vì đây là thông tin cần thiết để quyết định.
- `TransferPort` **không được sử dụng** vì không đủ số dư, kể cả khi đầu vào request hợp lệ.

Việc `verify(balances).availableVnd("A-1")` là hữu ích khi chính việc kiểm tra số dư tài khoản nguồn là yêu cầu quan trọng. Trong những test khác, nếu chỉ muốn bảo vệ kết quả và chặn tác dụng phụ, assertion exception cùng `verifyNoInteractions(transfers)` có thể đã đủ. Tránh verify từng lời gọi nội bộ chỉ để “cho chắc”.

**Phân biệt hai loại từ chối:**

- `IllegalArgumentException` vì input sai: từ chối **trước mọi port**.
- `InsufficientFundsException` vì số dư thiếu: từ chối **sau khi đọc số dư**, trước khi chuyển tiền.

Không ép cả hai nhánh phải có cùng số lượng tương tác.

## 7. Nếu dependency đọc dữ liệu thất bại thì sao?

Khi cổng số dư gặp lỗi kỹ thuật, service không được thực hiện chuyển khoản chỉ vì không xác minh được số dư. Trong thiết kế minh họa, service để lỗi từ `BalancePort` lan lên và không chạm tới `TransferPort`.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class BalancePortFailureTest {
    @Test
    void doesNotExecuteIfBalanceLookupFails() {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenThrow(new IllegalStateException("Balance service unavailable"));

        TransferRequest request =
            new TransferRequest("A-1", "B-2", 1_000L, "VND");

        assertThrows(IllegalStateException.class,
            () -> service.transfer(request));

        verifyNoInteractions(transfers);
    }
}
```

Ở đây test không giả định có thông tin đủ số dư khi truy vấn thất bại. Việc fail-closed — không thực thi chuyển tiền — là một thuộc tính an toàn của workflow.

Trong ứng dụng sản xuất, lỗi bên ngoài có thể được ánh xạ sang exception domain, HTTP response hoặc cơ chế retry. Nếu retry được cho phép, **chỉ retry thao tác đọc phù hợp**; không mặc định retry một lệnh thực thi tiền khi chưa kiểm soát idempotency. Các chính sách đó cần test riêng.

## 8. Nhánh thành công: assert kết quả và capture lệnh thực thi

Một bài test chỉ kiểm tra các nhánh bị từ chối sẽ không chứng minh luồng hợp lệ hoạt động. Cần thêm trường hợp:

- Input hợp lệ.
- Số dư đủ.
- Lệnh gửi đến cổng thực thi chứa thông tin nghiệp vụ đúng.
- Service trả kết quả phù hợp.

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class TransferSuccessTest {
    @Test
    void sendsCorrectInstructionWhenAllRulesPass() {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenReturn(10_000L);
        when(transfers.execute(any(TransferInstruction.class)))
            .thenReturn("TX-900");

        String confirmation = service.transfer(
            new TransferRequest("A-1", "B-2", 4_000L, "VND")
        );

        assertEquals("TX-900", confirmation);

        ArgumentCaptor<TransferInstruction> captor =
            ArgumentCaptor.forClass(TransferInstruction.class);
        verify(transfers).execute(captor.capture());

        TransferInstruction sent = captor.getValue();
        assertEquals("A-1", sent.fromAccount());
        assertEquals("B-2", sent.toAccount());
        assertEquals(4_000L, sent.amountVnd());
        assertEquals("VND", sent.currency());
    }
}
```

`ArgumentCaptor` cho phép xem dữ liệu SUT gửi qua ranh giới phụ thuộc. Ở ví dụ này, cả bốn trường đều là thông tin nghiệp vụ cần đúng. Nếu về sau `TransferInstruction` có thêm `traceId`, timestamp hoặc routing metadata, không nhất thiết assert từng trường đó trong chính test này **trừ khi** chúng thuộc hợp đồng cần bảo vệ.

Chỉ `verify(transfers).execute(...)` vì đây là ranh giới quan trọng. Việc thêm `verify(balances).availableVnd("A-1")` vào test thành công có thể hữu ích cho một ràng buộc riêng, nhưng không phải luôn bắt buộc: test thiếu số dư ở mục 6 đã bảo vệ quyết định ngăn lệnh khi số dư không đủ.

**Không hiểu nhầm:** `verify(transfers).execute(...)` chứng minh SUT gửi yêu cầu đến *mock*. Nó **không chứng minh ngân hàng thật đã chuyển tiền**, giao dịch đã commit hay có xác nhận từ hệ thống ngoài. Đó là trách nhiệm của integration/contract tests.

## 9. Kiểm tra ranh giới số tiền: ngay tại limit và vượt limit

Quy tắc với hạn mức dễ mắc lỗi `<`/`<=` hoặc `>`/`>=`. Ta nên kiểm tra các giá trị sát biên:

| Giá trị `amountVnd` | Dự kiến | Có gọi `BalancePort`? | Có gọi `TransferPort`? |
| --- | --- | --- | --- |
| `-1` | Từ chối input | Không | Không |
| `0` | Từ chối input | Không | Không |
| `1` | Có thể tiếp tục nếu đủ số dư | Có | Có nếu đủ số dư |
| `50_000_000` | **Được phép** ở đúng hạn mức | Có | Có nếu đủ số dư |
| `50_000_001` | Từ chối input | Không | Không |

Input sai ở `0` và `50_000_001` đã được kiểm tra trong `TransferValidationTest`. Để bảo vệ cả phía hợp lệ của ranh giới:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class TransferBoundaryTest {
    @ParameterizedTest
    @ValueSource(longs = {1L, 50_000_000L})
    void allowsPositiveAmountsUpToInclusiveLimit(long amount) {
        BalancePort balances = mock(BalancePort.class);
        TransferPort transfers = mock(TransferPort.class);
        TransferService service = new TransferService(balances, transfers);

        when(balances.availableVnd("A-1"))
            .thenReturn(50_000_000L);
        when(transfers.execute(any(TransferInstruction.class)))
            .thenReturn("TX-OK");

        String id = service.transfer(
            new TransferRequest("A-1", "B-2", amount, "VND")
        );

        assertEquals("TX-OK", id);

        ArgumentCaptor<TransferInstruction> captor =
            ArgumentCaptor.forClass(TransferInstruction.class);
        verify(transfers).execute(captor.capture());
        assertEquals(amount, captor.getValue().amountVnd());
    }
}
```

Kết quả test phát hiện việc service vô tình từ chối amount bằng đúng limit, hoặc gửi sai amount đến cổng thực thi. Không cần test mọi số tiền từ 1 đến 50 triệu; các lớp tương đương và điểm biên thường cho tín hiệu tốt hơn.

## 10. Cách viết test sai: stub cả nhánh từ chối

Một anti-pattern phổ biến là khai báo toàn bộ stubbing trong `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    balances = mock(BalancePort.class);
    transfers = mock(TransferPort.class);

    when(balances.availableVnd("A-1"))
        .thenReturn(10_000L); // Không dùng trong mọi test.
    when(transfers.execute(any(TransferInstruction.class)))
        .thenReturn("TX-DEFAULT"); // Cũng không dùng khi input sai.

    service = new TransferService(balances, transfers);
}
```

Khi test đầu vào sai, cả hai stub không được dùng. Nếu test sử dụng `MockitoExtension` hoặc `MockitoSession` với `Strictness.STRICT_STUBS`, Mockito có thể báo `UnnecessaryStubbingException` khi kết thúc test.

Lỗi không có nghĩa service sai khi dừng sớm. Nó cho biết **fixture đang mô tả nhiều hành vi hơn kịch bản cần**. Cách sửa nên ưu tiên:

1. Giữ `@BeforeEach` cho việc tạo SUT và mock.
2. Chuyển `when(balances...)` vào các test cần dữ liệu số dư.
3. Chuyển `when(transfers...)` vào các test thực sự thực thi chuyển khoản.
4. Không dùng `lenient()` hàng loạt chỉ để che stub thừa.

Một phiên bản setup tối giản:

```java
@Mock
BalancePort balances;

@Mock
TransferPort transfers;

TransferService service;

@BeforeEach
void setUp() {
    service = new TransferService(balances, transfers);
}
```

Trong test dùng `MockitoExtension`, mock được extension khởi tạo; không cần đồng thời gọi `MockitoAnnotations.openMocks(this)`. Để học cách viết test bền vững, **trạng thái stub nên ở gần assertion mà nó hỗ trợ**.

## 11. `verify` ở đâu là vừa đủ?

Một cách tự đánh giá là lập bảng “hành vi → bằng chứng”:

| Hợp đồng cần bảo vệ | Bằng chứng phù hợp | Thường không cần |
| --- | --- | --- |
| Input sai không chạm phụ thuộc | `assertThrows` + `verifyNoInteractions(...)` | `InOrder`, captor, verify mọi method |
| Thiếu tiền không thực hiện chuyển | `assertThrows(InsufficientFundsException...)` + `verifyNoInteractions(transfers)` | `verifyNoInteractions(balances)` vì cần tra số dư |
| Đủ tiền thì gửi lệnh đúng | Assertion kết quả + `ArgumentCaptor` ở cổng thực thi | Verify lại mọi helper nội bộ |
| Cấm **một method** nhưng cho phép method khác | `verify(mock, never()).method(...)` | `verifyNoInteractions(mock)` quá chặt |
| Không được gọi dependency ở một nhánh validation | `verifyNoInteractions` trực tiếp | `verifyNoMoreInteractions` khi mock còn lời gọi khác |
| Quy tắc yêu cầu thứ tự gọi hai cổng | `InOrder` chỉ nếu thứ tự là hợp đồng | Dùng `InOrder` cho mọi test mặc định |

Các câu hỏi nên hỏi trước mỗi dòng `verify`:

- Nếu bỏ verification này đi, **bug nghiệp vụ cụ thể nào** có thể lọt qua?
- Nếu service đổi cách triển khai nhưng giữ kết quả và các tác dụng phụ hợp lệ, verification này có khiến test hỏng không?
- Quy tắc chỉ cấm một lời gọi cụ thể hay **mọi tương tác** tới dependency?

Đặc biệt, không nên verify `validateRequest(...)` hoặc các helper private của SUT. Unit test nên kiểm tra kết quả và các cổng quan sát được, không kiểm tra service thực hiện bao nhiêu thao tác nội bộ.

## 12. Trường hợp cần một dependency để kiểm tra quyền

Một số quy tắc nghiệp vụ được xác định nhờ **cổng ủy quyền**. Ví dụ trước khi gửi lệnh chuyển khoản, ứng dụng hỏi người dùng có quyền thao tác trên tài khoản nguồn không.

```java
interface AuthorizationPort {
    boolean mayTransfer(String userId, String sourceAccount);
}

final class AuthorizedTransferService {
    private final AuthorizationPort authorization;
    private final TransferPort transfers;

    AuthorizedTransferService(
        AuthorizationPort authorization,
        TransferPort transfers
    ) {
        this.authorization = authorization;
        this.transfers = transfers;
    }

    String submit(String userId, TransferInstruction instruction) {
        if (userId == null || userId.isBlank()
                || instruction == null
                || instruction.amountVnd() <= 0) {
            throw new IllegalArgumentException("invalid transfer request");
        }
        if (!authorization.mayTransfer(
                userId, instruction.fromAccount())) {
            throw new SecurityException("not authorized");
        }
        return transfers.execute(instruction);
    }
}
```

Đây là ví dụ **độc lập và rút gọn** để minh họa ranh giới authorization; nó không thay thế tất cả quy tắc validation của `TransferService` ở mục 3.

Test hai lớp điều kiện:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class AuthorizedTransferServiceTest {
    @Test
    void invalidUserIsRejectedBeforeAuthorizationLookup() {
        AuthorizationPort authorization = mock(AuthorizationPort.class);
        TransferPort transfers = mock(TransferPort.class);
        AuthorizedTransferService service =
            new AuthorizedTransferService(authorization, transfers);
        TransferInstruction instruction =
            new TransferInstruction("A-1", "B-2", 1_000L, "VND");

        assertThrows(IllegalArgumentException.class,
            () -> service.submit(" ", instruction));

        verifyNoInteractions(authorization, transfers);
    }

    @Test
    void deniedPermissionNeverReachesTransferPort() {
        AuthorizationPort authorization = mock(AuthorizationPort.class);
        TransferPort transfers = mock(TransferPort.class);
        AuthorizedTransferService service =
            new AuthorizedTransferService(authorization, transfers);
        TransferInstruction instruction =
            new TransferInstruction("A-1", "B-2", 1_000L, "VND");

        when(authorization.mayTransfer("U-1", "A-1"))
            .thenReturn(false);

        assertThrows(SecurityException.class,
            () -> service.submit("U-1", instruction));

        verify(authorization).mayTransfer("U-1", "A-1");
        verifyNoInteractions(transfers);
    }
}
```

Test đầu bảo vệ **input sai → không hỏi quyền, không chuyển**. Test thứ hai bảo vệ **đã hỏi quyền → bị từ chối → không chuyển**. Đó là lý do không thể đặt cùng một `verifyNoInteractions(authorization, transfers)` cho cả hai kịch bản.

Nếu quyền đã có sẵn trong token hoặc request đã được kiểm chứng, có thể chuyển quyết định sang một hàm thuần túy; nếu phải truy xuất từ service bên ngoài, cần mock `AuthorizationPort`. Tính chất “trước dependency” phụ thuộc vào **dữ liệu nào thực sự có sẵn ở thời điểm quyết định**.

## 13. Không nhầm thứ tự lời gọi với tính an toàn cuối cùng

`InOrder` có thể kiểm tra rằng `balances.availableVnd(...)` được gọi trước `transfers.execute(...)`:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

InOrder order = inOrder(balances, transfers);
order.verify(balances).availableVnd("A-1");
order.verify(transfers).execute(any(TransferInstruction.class));
```

Đây là đoạn **minh họa trong test nhánh thành công đã chạy SUT**. Tuy nhiên, nó chỉ nói các phương thức trên mock được gọi theo thứ tự. Nó không tự chứng minh:

- Việc đọc số dư phản ánh số dư mới nhất.
- Khoản tiền vẫn tồn tại khi lệnh thực thi tới ngân hàng.
- Lệnh chuyển khoản đã commit thành công.
- Không có hai yêu cầu chạy đồng thời cùng dùng một số dư.

Đặc biệt, `availableVnd(...)` rồi `execute(...)` là **hai thao tác tách rời**. Nếu hệ thống cần tính nguyên tử, khóa giao dịch, hạn mức đồng thời hoặc idempotency, đó là yêu cầu thiết kế và integration test bổ sung. Unit test Mockito có thể chứng minh service **không cố ý chuyển trước khi kiểm tra**, nhưng không thay thế cơ chế nhất quán dữ liệu ở hệ thống thật.

Nếu dependency trả `CompletableFuture`, gọi method tra cứu trước không đồng nghĩa tác vụ tra cứu đã hoàn tất; lúc đó cần ghép future bằng `thenCompose`/cơ chế phù hợp để bảo đảm chỉ tiếp tục sau khi có kết quả thành công. Một `InOrder` thuần túy không thay thế việc kiểm tra completion.

## 14. Phân biệt mock, stub, fake, spy trong bài toán này

| Test double | Vai trò có thể có | Mức phù hợp |
| --- | --- | --- |
| **Mock** `BalancePort` | Ghi nhận lời gọi và cho phép `verifyNoInteractions` | Rất phù hợp để chứng minh validation không I/O |
| **Stub** số dư | `when(balances.availableVnd(...)).thenReturn(...)` | Phù hợp cho nhánh đủ/thiếu tiền |
| **Mock** `TransferPort` | Cô lập thao tác chuyển tiền thật và capture lệnh gửi | Rất phù hợp để kiểm tra tác dụng phụ chỉ xảy ra khi hợp lệ |
| **Fake** in-memory repository | Mô phỏng trạng thái tài khoản qua nhiều thao tác | Có ích khi kiểm tra workflow dài hoặc cần lưu trạng thái; phải cẩn thận không tự xây hệ thống tài chính thứ hai |
| **Spy** trên đối tượng thật | Giữ một phần logic thật, thay một vài lời gọi | Ít phù hợp nếu object thật mở kết nối hoặc có tác dụng phụ nguy hiểm |
| **Dummy** | Giá trị chỉ được truyền qua nhưng không sử dụng trong nhánh test | Có thể đủ cho tham số không liên quan; không cần Mockito cho mọi object |

Một mock có thể đồng thời đóng vai trò **stub** và **mock kiểm chứng tương tác**: thuật ngữ chỉ mục đích sử dụng, không chỉ cách tạo object.

Trong bài này, ta cố ý không spy `TransferService` để stub `validateRequest`. Nếu stub chính quy tắc đang cần kiểm tra, test sẽ chỉ chứng minh **stub của mình** hoạt động, không chứng minh nghiệp vụ.

## 15. Một số anti-pattern cần tránh

### 15.1. Verify tương tác nhưng không gọi SUT

```java
TransferPort port = mock(TransferPort.class);
port.execute(new TransferInstruction("A-1", "B-2", 1_000L, "VND"));
verify(port).execute(any(TransferInstruction.class));
```

Test kiểu này chỉ chứng minh Mockito ghi nhận lời gọi do **chính test** tạo. Nó không kiểm tra quy tắc validation của `TransferService`. Hãy luôn gọi method thật của SUT để sinh hành vi cần quan sát.

### 15.2. Chỉ assert exception, không kiểm tra tác dụng phụ

```java
assertThrows(IllegalArgumentException.class,
    () -> service.transfer(invalidRequest));
```

Nếu một triển khai sai gọi `transfers.execute(...)` **trước** khi ném exception, assertion này vẫn có thể đạt. Bổ sung `verifyNoInteractions(transfers)` hoặc cả hai cổng khi hợp đồng yêu cầu không có tương tác, sẽ bắt được tác dụng phụ không đúng.

### 15.3. Chỉ kiểm tra không chuyển, bỏ qua việc đọc dữ liệu vô ích

Nếu input sai ngay từ đầu mà test chỉ ghi:

```java
verifyNoInteractions(transfers);
```

thì service có thể vẫn truy vấn `BalancePort` vô ích. Nếu hợp đồng là **validation trước tất cả I/O**, hãy verify cả `balances` và `transfers`. Ngược lại, với nhánh thiếu số dư, verify cả hai là **quá chặt và sai yêu cầu**.

### 15.4. Matcher quá rộng che nhầm tham số

```java
when(balances.availableVnd(anyString()))
    .thenReturn(10_000L);
```

Stub này trả số dư cho **bất kỳ chuỗi không null**, có thể che việc SUT đọc nhầm tài khoản nguồn. Nếu test cần đúng `"A-1"`, ưu tiên:

```java
when(balances.availableVnd("A-1"))
    .thenReturn(10_000L);
```

Để kiểm tra dữ liệu chuyển đi, dùng `ArgumentCaptor` hoặc `argThat` theo điều kiện nghiệp vụ; không dùng `any()` chỉ để tránh sửa một lỗi đối số.

### 15.5. Cấm mọi tương tác sau khi đã đọc số dư

```java
// Sai cho nhánh thiếu tiền: BalancePort phải được gọi để biết số dư.
// verifyNoInteractions(balances, transfers);
```

Đúng là `verifyNoInteractions(transfers)`, còn `balances` có thể đã được sử dụng. Phân biệt **đọc dữ liệu** và **tác dụng phụ** để chọn phạm vi phủ định.

### 15.6. Khóa chặt mọi bước nội bộ bằng `InOrder`

Nếu service được refactor sang một validator thuần túy hoặc tách helper, kết quả nghiệp vụ có thể không đổi. Test có `InOrder` verify mọi helper hoặc assert số lần gọi các thành phần phụ sẽ dễ hỏng. Chỉ bảo vệ thứ tự khi nó thực sự là một yêu cầu ở ranh giới quan sát được.

## 16. Bảng kịch bản kiểm thử nên có

| Kịch bản | Input/điều kiện giả lập | Assertion trên kết quả | Tương tác quan trọng |
| --- | --- | --- | --- |
| Null request | `request == null` | `IllegalArgumentException` | Không gọi cả hai port |
| Mã tài khoản rỗng | Nguồn/đích rỗng | `IllegalArgumentException` | Không gọi cả hai port |
| Trùng nguồn và đích | `"A-1" → "A-1"` | `IllegalArgumentException` | Không gọi cả hai port |
| Số tiền 0 hoặc âm | `amountVnd <= 0` | `IllegalArgumentException` | Không gọi cả hai port |
| Vượt hạn mức | `50_000_001` | `IllegalArgumentException` | Không gọi cả hai port |
| Sai loại tiền | `"USD"` | `IllegalArgumentException` | Không gọi cả hai port |
| Không đủ tiền | Số dư 500, yêu cầu 1.000 | `InsufficientFundsException` | Balance được đọc; Transfer không gọi |
| Lỗi nguồn số dư | Balance ném exception | Lỗi được xử lý theo hợp đồng | Transfer không gọi |
| Đúng mức tối thiểu | Amount = 1, đủ số dư | Mã giao dịch đúng | Lệnh chứa amount = 1 |
| Đúng mức tối đa | Amount = 50 triệu, đủ số dư | Mã giao dịch đúng | Lệnh chứa 50 triệu |
| Giao dịch hợp lệ | Nguồn khác đích, đủ tiền | Trả confirmation | Capture đúng instruction |

Đây là bảng xuất phát; dự án thật có thể còn phí chuyển tiền, hạn mức theo ngày, quy tắc khóa tài khoản, tài khoản thụ hưởng, tỷ giá, AML hoặc ủy quyền. Không nên gộp tất cả thành một test khổng lồ. Với mỗi quy tắc, chọn một số trường hợp tiêu biểu, điểm biên và trạng thái dependency cần thiết.

## 17. Quy trình thiết kế test cho quy tắc trước dependency

```mermaid
flowchart TD
    A["Chọn một quy tắc nghiệp vụ"] --> B{"Có đủ dữ liệu để quyết định?"}
    B -- "Có" --> C["Tạo input sai đại diện"]
    C --> D["Gọi SUT thật"]
    D --> E["Assert bị từ chối"]
    E --> F["verifyNoInteractions các cổng không được phép gọi"]
    B -- "Không" --> G["Stub dependency cung cấp dữ liệu cần thiết"]
    G --> H["Gọi SUT và quan sát quyết định"]
    H --> I["Assert kết quả và không gọi cổng có tác dụng phụ"]
    F --> J["Chỉ verify hợp đồng; bỏ stub thừa"]
    I --> J
```

Checklist thực hành:

1. **Viết yêu cầu theo dạng Given–When–Then.** “Với amount bằng 0, khi gọi transfer, thì ném lỗi và không chạm cổng số dư/chuyển tiền”.
2. **Phân loại điều kiện.** Thuần túy trên request hay cần kết quả ngoài?
3. **Đặt ranh giới dependency rõ ràng.** Dùng constructor injection để mock port ở unit test.
4. **Chọn ít mock cần thiết.** Không mock giá trị thuần túy như `TransferRequest` hoặc công thức domain không có I/O.
5. **Không stub nhánh sai input.** Mocks mới được tạo không có tương tác; assert exception và `verifyNoInteractions`.
6. **Stub chính xác cho nhánh cần dữ liệu.** Dùng `when(...).thenReturn(...)` hoặc `thenThrow(...)`, không nới matcher quá rộng.
7. **Kiểm tra cả phía thành công.** Assertion kết quả và lệnh gửi ra bằng captor khi dữ liệu có ý nghĩa.
8. **Bao phủ giá trị biên.** 0, 1, đúng limit và trên limit; tránh chỉ test các giá trị “đẹp”.
9. **Đọc lỗi STRICT_STUBS như tín hiệu thiết kế.** Stub thừa thường phản ánh setup chưa tập trung.
10. **Tránh khẳng định vượt phạm vi unit test.** Mockito không chứng minh transaction commit, tính nguyên tử hay kết quả của dịch vụ ngoài.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Với yêu cầu chuyển tiền số tiền âm, có nên stub `balances.availableVnd(...)` trong test không?

**Trả lời:** Không. SUT phải từ chối trước khi truy vấn số dư. Test nên assert exception và `verifyNoInteractions(balances, transfers)`.

**Câu 2.** Với request hợp lệ nhưng không đủ số dư, `verifyNoInteractions(balances, transfers)` có đúng không?

**Trả lời:** Không. Service phải gọi `balances` mới biết thiếu tiền. Chỉ yêu cầu không gọi cổng thực thi; có thể verify đã đọc đúng tài khoản nếu đó là một phần hợp đồng.

**Câu 3.** `assertThrows(IllegalArgumentException.class, ...)` có tự chứng minh không có tác dụng phụ không?

**Trả lời:** Không. SUT có thể gọi dependency rồi mới ném lỗi. Muốn bảo vệ “từ chối trước dependency”, cần verification phủ định ở ranh giới đúng.

**Câu 4.** Sự khác biệt giữa `verify(transfers, never()).execute(any())` và `verifyNoInteractions(transfers)` là gì?

**Trả lời:** Dạng đầu cấm các lời gọi `execute` khớp matcher; dạng sau cấm **mọi tương tác** trên mock `transfers`. Chọn theo hợp đồng thực sự cần bảo vệ.

**Câu 5.** Vì sao không nên viết stubbing cho số dư và chuyển tiền trong `@BeforeEach` của tất cả test?

**Trả lời:** Các nhánh invalid không sử dụng stub đó, khiến fixture thừa và có thể gây `UnnecessaryStubbingException` dưới `STRICT_STUBS`. Nên khai báo stub gần kịch bản cần dùng.

**Câu 6.** Test thành công có `ArgumentCaptor` chứng minh hệ thống ngân hàng đã hoàn tất chuyển khoản chưa?

**Trả lời:** Chưa. Nó chỉ chứng minh SUT đã gọi mock `TransferPort` với instruction đúng. Việc thực thi thật cần kiểm tra ở tầng integration/contract với hệ thống phù hợp.

**Câu 7.** Nếu số dư đủ lúc đọc nhưng hai giao dịch đồng thời khiến tài khoản bị âm, unit test Mockito của `TransferService` có thể bảo đảm điều đó không xảy ra không?

**Trả lời:** Không. Việc đọc số dư và thực thi lệnh tách rời không mặc nhiên bảo đảm tính nguyên tử. Cần thiết kế đồng bộ/transaction/idempotency và kiểm thử ở tầng phù hợp.

**Câu 8.** Khi đổi cách triển khai validator nội bộ nhưng giữ quy tắc nghiệp vụ, test nào bền vững hơn: verify phương thức helper hay kiểm tra exception + không tương tác ngoài?

**Trả lời:** Kiểm tra exception và tương tác ở ranh giới dependency bền vững hơn. Helper là chi tiết nội bộ có thể refactor mà không thay đổi hợp đồng quan sát được.

**Ghi nhớ:** Muốn chứng minh **quy tắc nghiệp vụ được kiểm tra trước khi gọi phụ thuộc**, phải kết hợp **assertion trên quyết định** với **verification phủ định đúng phạm vi**. Với điều kiện thuần túy trên input, `verifyNoInteractions` bảo vệ việc từ chối trước mọi I/O; với điều kiện dựa trên dữ liệu bên ngoài, cho phép đúng cổng tra cứu nhưng cấm cổng có tác dụng phụ khi chưa được phép. Mockito giúp cô lập ranh giới, JUnit kiểm tra kết quả, còn các bài test tích hợp chứng minh hành vi của tài nguyên thật. Kiểm tra đủ hợp đồng — không kiểm tra mọi bước triển khai — sẽ giúp unit test Java phát hiện bug nghiệp vụ mà vẫn bền vững khi refactor.
