# Vì sao mock không chứng minh transaction, security hay cấu hình thực

## Mục tiêu học tập

Mockito giúp cô lập phụ thuộc trong unit test Java: ta quyết định mock phản hồi gì qua `when(...).thenReturn(...)`, kiểm tra lời gọi bằng `verify(...)`, và dùng `ArgumentCaptor` để xem dữ liệu SUT đã gửi. Những công cụ này rất hữu ích, nhưng **một mock không phải database, Spring Security filter chain, transaction manager hay Spring ApplicationContext**.

Trong chương **Kết hợp Spring** của module thực hành test double và Mockito, bài học này giúp bạn:

- Nêu chính xác một unit test với mock **chứng minh được** điều gì và **không chứng minh được** điều gì.
- Giải thích vì sao gọi trực tiếp một `@Service` bằng `new` không kiểm tra được hiệu lực của `@Transactional`, `@PreAuthorize` hoặc cấu hình bean.
- Phân biệt **logic nghiệp vụ**, **Spring proxy/interceptor**, **database transaction**, **security filter** và **binding cấu hình**.
- Viết test JUnit 5 + Mockito kiểm tra đúng kết quả và tương tác ở ranh giới, không ngộ nhận `verify(repository).save(...)` là bằng chứng dữ liệu đã được commit.
- Chọn Spring context test, MVC/security test hoặc database integration test đúng với yêu cầu cần kiểm chứng.
- Nhận diện tình huống thay một bean thật bằng `@MockitoBean`/`@MockBean` làm mất bằng chứng về cơ sở hạ tầng.
- Tổ chức chiến lược kiểm thử **nhiều tầng, vừa đủ**, để vừa nhanh, vừa không dễ vỡ khi refactor.

## 1. Hai kiểu bằng chứng khác nhau

Xét một test:

```java
when(repository.save(any(Order.class))).thenReturn(savedOrder);

Order result = service.createOrder(command);

verify(repository).save(any(Order.class));
assertEquals(savedOrder, result);
```

Nếu `repository` là Mockito mock và `service` là đối tượng thật, test này có thể cho biết:

1. Phương thức `service.createOrder(...)` đã thực thi đến lời gọi `repository.save(...)` với một đối số khớp matcher.
2. Service trả về `savedOrder` do test **chủ động stub**.

Nó **không** chứng minh:

- Một bản ghi đã được insert/update trong database.
- Transaction đã commit hoặc rollback đúng khi lỗi.
- Spring inject đúng repository hoặc khởi tạo transaction proxy.
- Người gọi đã được xác thực và cấp quyền.
- Profile, environment variables hoặc YAML properties thật được nạp đúng.

Đây không phải khuyết điểm của Mockito. Đó là **ranh giới của unit test dùng test double**: mock thực hiện hợp đồng do test khai báo, không vận hành hệ thống mà nó thay thế.

| Quan sát của test | Có thể kết luận | Không thể suy ra |
|---|---|---|
| `verify(repository).save(draft)` PASS | SUT gọi mock với dữ liệu đó | Row đã tồn tại sau commit |
| `when(...).thenThrow(ex)` khiến SUT ném lỗi | Nhánh xử lý lỗi của SUT chạy | Database thật đã rollback |
| `verify(gateway).charge(...)` PASS | SUT yêu cầu mock thực hiện charge | Hệ thống thanh toán thật đã thu tiền |
| Gọi được method có `@PreAuthorize` qua `new` | Logic Java chạy không qua Spring interceptor | Hệ thống security trong production cho phép truy cập |
| Truyền `new TransferLimits(500_000)` vào constructor | Logic dùng giá trị này đúng | Spring đã bind `transfer.max-cents` từ cấu hình thật |

## 2. Ba ranh giới phải phân biệt

```mermaid
flowchart TD
    U["Unit test JUnit 5 + Mockito"] --> S["SUT Java thật: new TransferService(...)"]
    S --> M["Repository mock / Audit mock"]
    M --> Q["Lời gọi ghi nhận; câu trả lời được stub"]
    C["Spring Context Test"] --> P["Spring bean / proxy / interceptor"]
    P --> I["Security & Transaction infrastructure"]
    I --> D["Repository thật / DB hoặc hệ thống tích hợp"]
```

**Ranh giới 1 — logic Java.** Validation, phép tính, nhánh điều kiện, chuyển đổi dữ liệu và quyết định gọi dependency có thể kiểm tra bằng SUT thật + Mockito.

**Ranh giới 2 — cơ chế của Spring.** Dependency injection, bean selection, proxy, transaction advice, method security và property binding chỉ được kiểm tra khi những cơ chế Spring tương ứng thật sự tham gia đường thực thi.

**Ranh giới 3 — hạ tầng ngoài tiến trình.** Truy vấn SQL, transaction commit, HTTP, message broker hay email thực cần một phép kiểm thử tích hợp phù hợp; chỉ tạo Spring context không tự khiến một mock trở thành hệ thống thật.

Một bài test có Spring context nhưng thay toàn bộ repository bằng mock vẫn có thể **không kiểm tra được transaction trên dữ liệu thật**. Ngược lại, một unit test không context vẫn có thể chứng minh rất tốt các quy tắc chuyển tiền của service.

## 3. Ví dụ xuyên suốt: service chuyển tiền

Giả sử ứng dụng có một service cần:

- Chỉ cho người có quyền `TRANSFER_WRITE` chuyển tiền.
- Chuyển tiền trong transaction: nếu lỗi ở bước ghi có, các thay đổi ghi nợ không được commit.
- Đọc giới hạn chuyển tiền từ cấu hình ứng dụng.
- Phát một sự kiện audit sau khi xử lý.

Đây là ví dụ để minh họa các **loại bằng chứng khác nhau**; chưa phải thiết kế chuyển tiền production hoàn chỉnh (vẫn cần xét đồng thời, idempotency, khóa dữ liệu và việc phát event sau commit).

### 3.1. Các phụ thuộc và cấu hình

```java
record TransferCommand(String from, String to, long cents) {}
record TransferReceipt(String from, String to, long cents) {}

interface AccountLedger {
    long balanceCents(String accountId);
    void debit(String accountId, long cents);
    void credit(String accountId, long cents);
}

interface TransferAudit {
    void record(TransferReceipt receipt);
}
```

Giới hạn chuyển tiền được mô tả bằng một object cấu hình bất biến:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "transfer")
public record TransferLimits(long maxCents) {}
```

Ví dụ cấu hình ứng dụng:

```yaml
transfer:
  max-cents: 500000
```

Muốn Spring thật tạo `TransferLimits` từ property, ứng dụng còn cần **đăng ký bean `@ConfigurationProperties`**, chẳng hạn qua `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(TransferLimits.class)`. Annotation trên record **một mình** không chứng minh object đã được bind trong bất cứ test nào.

### 3.2. Service có transaction và method security

```java
import java.util.Objects;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TransferService {
    private final AccountLedger ledger;
    private final TransferAudit audit;
    private final TransferLimits limits;

    public TransferService(
            AccountLedger ledger,
            TransferAudit audit,
            TransferLimits limits) {
        this.ledger = Objects.requireNonNull(ledger);
        this.audit = Objects.requireNonNull(audit);
        this.limits = Objects.requireNonNull(limits);
    }

    @Transactional
    @PreAuthorize("hasAuthority('TRANSFER_WRITE')")
    public TransferReceipt transfer(TransferCommand command) {
        if (command == null || command.from() == null
                || command.to() == null
                || command.from().isBlank() || command.to().isBlank()
                || command.from().equals(command.to())
                || command.cents() <= 0
                || command.cents() > limits.maxCents()) {
            throw new IllegalArgumentException("Invalid transfer");
        }

        long available = ledger.balanceCents(command.from());
        if (available < command.cents()) {
            throw new IllegalStateException("Insufficient balance");
        }

        ledger.debit(command.from(), command.cents());
        ledger.credit(command.to(), command.cents());

        TransferReceipt receipt = new TransferReceipt(
            command.from(), command.to(), command.cents()
        );
        audit.record(receipt);
        return receipt;
    }
}
```

Trong code Java, cả `@Transactional` và `@PreAuthorize` là **metadata** cho Spring. Hiệu lực phụ thuộc vào việc bean được quản lý qua infrastructure/proxy phù hợp; việc viết annotation không tự làm Java mở transaction hoặc kiểm tra role khi gọi một object bằng `new`.

**Ghi chú nghiệp vụ:** nếu `TransferAudit` gửi email hoặc thông điệp ra hệ thống ngoài **trước khi commit**, rollback database không tự thu hồi thông điệp ấy. Cần chiến lược như transactional outbox/after-commit hook khi yêu cầu “không phát sự kiện cho giao dịch bị rollback”.

## 4. Unit test thuần: điều gì được bảo vệ?

Dùng `MockitoExtension` để tạo mock và constructor injection để tạo SUT thật:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class TransferServiceUnitTest {
    @Mock AccountLedger ledger;
    @Mock TransferAudit audit;
    private TransferService service;

    @BeforeEach
    void setUp() {
        // Đây là object do test tạo, không phải bean do Spring bind.
        TransferLimits limits = new TransferLimits(500_000L);
        service = new TransferService(ledger, audit, limits);
    }

    @Test
    void debitsAndCreditsTheExpectedAccounts() {
        when(ledger.balanceCents("A")).thenReturn(200_000L);

        TransferReceipt result =
            service.transfer(new TransferCommand("A", "B", 30_000L));

        assertEquals(new TransferReceipt("A", "B", 30_000L), result);
        verify(ledger).debit("A", 30_000L);
        verify(ledger).credit("B", 30_000L);
        verify(audit).record(result);
    }

    @Test
    void rejectsTransferOverConfiguredLimitBeforeDependencies() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.transfer(
                new TransferCommand("A", "B", 600_000L)
            )
        );
        verifyNoInteractions(ledger, audit);
    }
}
```

Hai test này bảo vệ những hợp đồng **ở mức logic**:

1. Nếu số dư đủ, SUT yêu cầu ghi nợ/ghi có với đúng tài khoản và số tiền, rồi tạo receipt tương ứng.
2. Nếu số tiền vượt giới hạn **do test truyền vào**, SUT không được đụng đến ledger/audit.

Nhưng chúng **không tạo transaction** và **không kiểm tra quyền `TRANSFER_WRITE`**: `service` được tạo bằng `new TransferService(...)`; lời gọi đến thẳng phương thức Java, không đi qua proxy Spring.

Test không sử dụng `@SpringBootTest` hoặc `@Autowired`, nên giá trị `500_000L` chỉ là constructor argument. Dù file cấu hình thật ghi `transfer.max-cents: 100000` hay ứng dụng quên đăng ký `TransferLimits`, hai test vẫn có thể PASS.

### Khi nào `ArgumentCaptor` hữu ích?

Nếu `TransferAudit.record(...)` nhận một object phức tạp được SUT tạo, dùng captor để xem dữ liệu:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi service.transfer(...) chạy thành công:
ArgumentCaptor<TransferReceipt> captor =
    ArgumentCaptor.forClass(TransferReceipt.class);
verify(audit).record(captor.capture());
assertEquals("A", captor.getValue().from());
assertEquals("B", captor.getValue().to());
```

Với `TransferReceipt` là record có `equals` theo giá trị, `verify(audit).record(expectedReceipt)` cũng hợp lý và ngắn hơn. Captor không làm một mock trở thành **hệ thống audit thật**.

## 5. Vì sao `verify` không chứng minh rollback?

Thử tạo lỗi ở bước ghi có:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

// Phần thân một test dùng @Mock ledger, @Mock audit và SUT của mục 4.
@Test
void stopsAfterCreditFailure() {
    when(ledger.balanceCents("A")).thenReturn(200_000L);
    doThrow(new IllegalStateException("credit failed"))
        .when(ledger).credit("B", 30_000L);

    assertThrows(
        IllegalStateException.class,
        () -> service.transfer(
            new TransferCommand("A", "B", 30_000L)
        )
    );

    verify(ledger).debit("A", 30_000L);
    verify(ledger).credit("B", 30_000L);
    verifyNoInteractions(audit);
}
```

Đoạn trên là **phần thân test minh họa** trong `TransferServiceUnitTest`, không phải một file class độc lập. Nó chứng minh rằng service gọi `debit` rồi thử `credit`, và không gọi audit khi `credit` ném lỗi.

**Nó không chứng minh tiền ghi nợ đã được hoàn lại.** `ledger` là mock: `debit` không thay đổi hàng dữ liệu nào, `credit` không thực hiện lệnh SQL nào và không có transaction manager tham gia. `@Transactional` trên service cũng không có tác dụng trong đường gọi trực tiếp này.

### Test rollback thực sự cần gì?

Để chứng minh rollback, một bài **integration test** phải tạo ra tình huống database thay đổi **trong một transaction thật**, làm transaction thất bại rồi kiểm tra trạng thái lưu trữ **sau khi transaction kết thúc**:

1. Khởi tạo số dư A/B thật trong database thử nghiệm.
2. Gọi **Spring-managed service qua proxy** với transaction manager phù hợp.
3. Gây lỗi tại bước sau khi đã thực hiện thao tác ghi nợ trong cùng transaction.
4. Để exception phù hợp đi ra ngoài ranh giới transaction; Spring quyết định rollback.
5. Đọc lại số dư từ database ở thời điểm quan sát phù hợp, không chỉ từ persistence context đã cache.
6. Xác nhận A/B giữ nguyên và transaction không commit các thay đổi dở dang.

Nên dùng repository/DB thật (ví dụ database test container hoặc môi trường tương đương), không thay chúng bằng `@Mock` nếu mục tiêu là chứng minh rollback của persistence.

**Cẩn thận với transaction của chính test:** một số Spring test (như `@DataJpaTest`) mặc định bao test trong transaction và rollback sau mỗi lượt. Điều đó **không tự chứng minh service tự rollback đúng lúc lỗi**. Khi cần quan sát commit/rollback thật sự, thiết kế ranh giới transaction và bước đọc lại sao cho không bị che bởi transaction bao ngoài của test.

### Quy tắc rollback cũng có điều kiện

Trong cấu hình Spring transaction phổ biến, rollback mặc định xảy ra khi một **`RuntimeException` hoặc `Error`** thoát qua interceptor; checked exception thường **không** tự làm rollback nếu không cấu hình thêm, chẳng hạn `rollbackFor`. Nếu service bắt rồi nuốt exception, hoặc gọi phương thức `@Transactional` khác qua `this.someMethod()` trong chế độ proxy thông thường, cách áp dụng interceptor cũng có thể không như mong đợi.

Vì vậy, “method có `@Transactional`” chưa đủ; cần kiểm tra **proxy có được gọi, transaction manager nào được dùng, exception thoát theo cách nào và trạng thái DB sau đó ra sao**.

## 6. Vì sao mock không chứng minh Spring Security?

Hai thành phần bảo mật dễ bị trộn lẫn:

- **HTTP/filter security:** SecurityFilterChain xử lý request, authentication, authorization ở tầng web.
- **Method security:** các annotation như `@PreAuthorize` có thể được thực thi bởi interceptor/proxy khi dự án bật cơ chế này, ví dụ `@EnableMethodSecurity`.

Khi test gọi `new TransferService(...).transfer(...)`, không có Spring method-security interceptor. Dù method gắn `@PreAuthorize("hasAuthority('TRANSFER_WRITE')")`, unit test trực tiếp vẫn có thể chạy mà không đăng nhập. **Đây không phải bằng chứng production cho phép người không có quyền chuyển tiền**; đó chỉ là giới hạn của đường gọi test.

### `@WithMockUser` không tự biến object thành Spring proxy

`@WithMockUser` của `spring-security-test` giúp đặt security context giả định trong các test có tích hợp Spring Security Test. Nhưng nếu test vẫn gọi object `new TransferService(...)` thay vì **bean được Spring quản lý**, annotation `@PreAuthorize` vẫn không tự được intercept.

Một kiểm thử **method security** đúng hướng:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
class TransferMethodSecurityIT {
    @Autowired TransferService service; // Bean/proxy của Spring.

    @Test
    @WithMockUser(authorities = "TRANSFER_READ")
    void blocksCallerWithoutWriteAuthority() {
        assertThrows(
            AccessDeniedException.class,
            () -> service.transfer(
                new TransferCommand("A", "B", 30_000L)
            )
        );
    }
}
```

Đây là **khung integration test**: để chạy được, ứng dụng thử nghiệm phải đăng ký đầy đủ các bean `AccountLedger`, `TransferAudit`, `TransferLimits`, bật **method security** và có cấu hình Spring phù hợp. Trong Spring Security hiện đại, ngoại lệ từ quyết định từ chối quyền cho một user đã xác thực thuộc nhóm `AccessDeniedException`.

Nếu quên bật `@EnableMethodSecurity`, bean không được proxy hoặc test tự `new` service, test trên sẽ không chứng minh cơ chế phân quyền mong muốn. Hãy kiểm tra đúng bean và ranh giới bị intercept.

### Kiểm thử HTTP security là một bài khác

Để kiểm tra request chưa xác thực có bị chặn ở endpoint, dùng Spring MVC test hoặc integration test có **SecurityFilterChain** hoạt động (ví dụ `MockMvc` tích hợp Spring Security), rồi assert mã HTTP `401`/`403` phù hợp với cấu hình ứng dụng.

Gọi trực tiếp method controller hoặc service **không chứng minh** filter chain, CSRF, token authentication, request mapping hay exception translation đã vận hành. Mã `401` và `403` cụ thể phụ thuộc cơ chế authentication/entry point, không nên áp một giá trị mặc định cho mọi ứng dụng.

## 7. Vì sao mock không chứng minh cấu hình Spring?

Nhìn lại `TransferLimits`:

```java
TransferLimits limits = new TransferLimits(500_000L);
TransferService service = new TransferService(ledger, audit, limits);
```

Unit test chứng minh service dùng một giá trị **được truyền tường minh**. Nó không kiểm tra:

- Key YAML/property thực có viết đúng `transfer.max-cents` hay không.
- `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties` đã đăng ký bean chưa.
- Chế độ profile đang dùng có nạp đúng file `application-*.yml` không.
- Các giá trị override từ environment, CLI hoặc secret provider có hiệu lực đúng không.
- `@ConditionalOnProperty`, `@Profile`, `@Primary`, `@Qualifier` có chọn đúng bean không.

Một Spring test kiểm tra riêng binding:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.TestPropertySource;

@SpringBootTest
@TestPropertySource(properties = "transfer.max-cents=500000")
class TransferLimitsBindingIT {
    @Autowired TransferLimits limits;

    @Test
    void bindsTransferLimitFromSpringEnvironment() {
        assertEquals(500_000L, limits.maxCents());
    }
}
```

Test này cần **cấu hình ứng dụng thử nghiệm đăng ký `TransferLimits`**. Nó chứng minh Spring bind từ property của test context, **không tự chứng minh file cấu hình production** hoặc profile triển khai thực tế. Nếu cần xác minh profile `staging` hay `prod`, hãy tạo context test với nguồn property/profile tương ứng và kiểm tra bean thực sự nhận giá trị mong đợi.

### `@Value` cũng chỉ được xử lý bởi Spring

Ví dụ:

```java
@Value("${transfer.max-cents}")
private long maxCents;
```

Nếu class được tạo bằng `new`, Spring không inject `maxCents`, và giá trị primitive `long` có thể vẫn là `0`. Test trực tiếp trên object đó không nói gì về `@Value` hoạt động trong ApplicationContext. Với cấu hình tác động logic nghiệp vụ, constructor injection hoặc một object `@ConfigurationProperties` bất biến thường giúp cả code và test rõ ràng hơn.

## 8. Có Spring Context vẫn chưa chắc đã kiểm thử hạ tầng thật

Trong các test Spring Boot/Spring Framework, có thể thay một bean trong context bằng Mockito mock. Ở phiên bản hỗ trợ, `@MockitoBean` thuộc Spring Framework Test; trong các phiên bản Spring Boot cũ, `@MockBean` là cơ chế thay thế bean tương tự.

```java
// Ví dụ cấu hình khi có Spring Test Context:
@MockitoBean
AccountLedger ledger;
```

Điều này hữu ích nếu mục tiêu là kiểm thử tầng web hay wiring service mà không kết nối tới ledger thật. Nhưng nếu **ledger là mock**, một test dù có `@SpringBootTest`, `@Transactional` hoặc `@Autowired TransferService` vẫn **không chứng minh tiền trong database đã rollback**, vì lời gọi debit/credit không thực hiện SQL.

| Tổ hợp test | Có thể bảo vệ | Chưa đủ bằng chứng cho |
|---|---|---|
| Mockito + `new TransferService(...)` | Logic và lời gọi dependency | Security/transaction/config framework |
| Spring context + mock `AccountLedger` | Bean wiring/proxy ở mức kiểm tra được, logic service | Commit/rollback database |
| Spring context + bean service + method security bật | Quyết định phân quyền ở method interceptor | HTTP filter chain nếu không chạy request |
| Spring context + real repository/DB + transaction manager | Transaction/persistence trong điều kiện test | Hệ thống bên ngoài khác nếu vẫn mock |
| MVC test + active Spring Security filters | Routing/status/filter ở tầng HTTP | Logic DB thật nếu repository vẫn mock |
| Property binding test với `@TestPropertySource` | Binding của context thử nghiệm | Mọi property/profile ở production |

Không nên đánh đồng **“test có annotation Spring”** với **“test đã thực sự thực thi mọi cơ chế Spring và hạ tầng production”**. Hãy nhìn đường đi thực tế của lời gọi và các thành phần nào còn là mock.

## 9. `@Mock`, `@InjectMocks`, `@MockitoBean`: chọn đúng mục tiêu

| Công cụ | Tầng hoạt động | Nhận xét |
|---|---|---|
| `@Mock` | Mockito test instance | Mock thuần, không đăng ký bean vào Spring context |
| `Mockito.mock(...)` | Java thuần | Cũng không tạo Spring bean |
| `@InjectMocks` | Mockito | Thử tạo/inject SUT; **không** tạo proxy `@Transactional` hay method security |
| `@MockitoBean` | Spring Framework Test có context | Thay/đăng ký mock bean ở context khi phiên bản hỗ trợ |
| `@MockBean` | Spring Boot Test các phiên bản tương ứng | Cơ chế mock bean cũ; deprecated từ Spring Boot 3.4 |
| `@SpringBootTest` | Spring Boot Test | Dựng context; **không** thay hẳn integration test với DB thật nếu dependency vẫn mock |

Không dùng `@Mock` trong JUnit test rồi mặc định tin nó thay thế repository Spring thật đang được inject vào bean khác. Ngược lại, không bắt buộc dùng `@SpringBootTest` chỉ để kiểm tra một phép tính Java thuần trong `@Service`.

## 10. Chiến lược kiểm thử nhiều tầng

Một service chuyển tiền cần **nhiều loại bằng chứng bổ sung**:

| Rủi ro | Test phù hợp | Assertion quan trọng |
|---|---|---|
| Sai phép tính, sai validation | Unit test SUT thật + mock ledger | Kết quả, ngoại lệ, đúng đối số debit/credit |
| Gọi audit dù bước ghi có thất bại | Unit test | `verifyNoInteractions(audit)` cho nhánh lỗi |
| Rollback không hoàn lại ghi nợ | DB integration test với Spring transaction | Số dư lưu trữ sau transaction thất bại giữ nguyên |
| Method `@PreAuthorize` không chặn người thiếu quyền | Spring method-security test | Caller thiếu quyền bị từ chối qua bean/proxy |
| Endpoint thiếu authentication/authorization filter | Web/security test | HTTP status và response phù hợp |
| Giới hạn tiền bind sai từ YAML/profile | Spring property-binding/context test | Bean thực có giá trị đúng ở profile được kiểm tra |
| Message được gửi dù transaction rollback | Integration/contract test cho outbox/after-commit | Không có message phát ra khi DB rollback |

Một cách sắp xếp hợp lý là **nhiều unit test nhanh** cho các nhánh logic, **một số Spring slice/context test** cho bean/security/config, và **các integration test tập trung** vào transaction, persistence hoặc tích hợp bên ngoài. Không nhất thiết biến mọi test thành `@SpringBootTest`; cũng không được xem mock là vật thay thế mọi kiểm thử tích hợp.

### Thiết kế tốt giúp giảm nhu cầu mock framework

- Dùng **constructor injection** thay vì field injection cho các phụ thuộc có ý nghĩa.
- Tách logic thuần khỏi I/O, để kiểm thử bằng input/output đơn giản.
- Dùng `Clock`, factory, repository port hoặc event publisher port để cô lập những nguồn không xác định.
- Kiểm tra `@Transactional`, `@PreAuthorize`, `@Cacheable` tại ranh giới Spring thật nếu cơ chế đó thuộc yêu cầu.
- Không dùng `verifyNoMoreInteractions(...)` bừa bãi; thêm một lời gọi nội bộ hợp lệ sau refactor không nhất thiết là bug.

## 11. Những ngộ nhận thường gặp

**“`verify(repository).save(...)` PASS nghĩa là database commit thành công.”** Không. Nó chỉ chứng minh mock nhận lời gọi. Repository thật có thể vi phạm constraint, mất kết nối hoặc transaction bị rollback.

**“`@Transactional` đã đặt trên method nên unit test bằng `new` kiểm tra rollback.”** Không. Không có Spring proxy/transaction manager tham gia đường gọi trực tiếp đó.

**“Test đã `@WithMockUser` nên `new Service()` sẽ tự chặn quyền bằng `@PreAuthorize`.”** Không. Mock user/security context không thay thế method-security interceptor.

**“`@SpringBootTest` đủ để chứng minh rollback dù repository là mock.”** Không. Một transaction manager có mặt không biến thao tác `Mockito.mock` thành thay đổi dữ liệu thật.

**“Đã truyền `new TransferLimits(500000)` thì chắc YAML production bind đúng.”** Không. Giá trị được test tạo, không phải property binder.

**“Tất cả logic có `@Service` cần khởi động Spring để kiểm thử.”** Không. Một unit test gọi SUT thật bằng `new` là lựa chọn rất tốt cho logic không phụ thuộc infrastructure Spring.

**“Bổ sung integration test nghĩa là phải bỏ unit test.”** Không. Mỗi tầng phát hiện loại lỗi khác nhau; kết hợp giúp phản hồi nhanh và độ tin cậy cao hơn.

## 12. Quy trình kiểm tra một claim trong code review

Khi ai đó viết “Test này chứng minh transaction, security hoặc cấu hình đúng”, hãy xác minh từng bước:

1. **Xác định claim chính xác:** rollback sau exception, role bị chặn, bean profile hay property value?
2. **Xem SUT được tạo ra thế nào:** `new`, `@InjectMocks` hay `@Autowired` bean Spring?
3. **Xem lời gọi có đi qua đúng Spring proxy/filter không:** method security và transaction thường cần interceptor/proxy; HTTP security cần filter chain.
4. **Xác định dependency nào đang là mock:** mock repository không thể chứng minh commit, mock HTTP client không thể chứng minh request tới service thật.
5. **Xem nguồn dữ liệu/assertion:** verify lời gọi, đọc row DB sau transaction, assert HTTP response hay kiểm tra bean/config trong context?
6. **Kiểm tra đường đi lỗi:** checked/unchecked exception, rollback rule, lỗi có bị catch rồi bỏ qua không?
7. **Kiểm tra môi trường test:** profile, transaction bao ngoài test, embedded DB/test container, security configuration và trạng thái dùng chung.
8. **Giữ test đúng mức:** nếu yêu cầu chỉ là nhánh tính tiền, đừng dựng context; nếu yêu cầu là rollback/security, đừng chỉ dùng mock.

### Thử một phép biến đổi nhỏ

Trong `TransferService.transfer(...)`, hãy tưởng tượng xóa `@Transactional` nhưng giữ nguyên toàn bộ Java method body. Các test Mockito ở mục 4 có thể **vẫn PASS hoàn toàn**, vì chúng chưa bao giờ chạy transaction proxy hay database. Một integration test kiểm tra trạng thái DB **sau lỗi** mới có cơ hội phát hiện hợp đồng rollback đã mất.

Tương tự, nếu bỏ `@PreAuthorize`, unit test thuần không biết annotation ấy đã mất; method-security test gọi bean qua interceptor mới là loại kiểm thử phù hợp. Đây là ví dụ rõ ràng về **giới hạn bằng chứng của mock**, không phải một lý do để bỏ unit test.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** `verify(accountLedger).debit("A", 30000L)` chứng minh điều gì nếu `accountLedger` là Mockito mock?

**Đáp án:** Chỉ chứng minh SUT đã gọi mock với đối số khớp. Không chứng minh database thực sự trừ tiền, commit hay rollback.

**Câu 2.** Vì sao `new TransferService(...).transfer(...)` không kiểm tra `@PreAuthorize` dù annotation tồn tại?

**Đáp án:** Lời gọi trực tiếp không đi qua Spring method-security interceptor/proxy. Muốn kiểm tra quyền, cần bean Spring được quản lý và method security thực sự được bật.

**Câu 3.** Test `@SpringBootTest` nhưng `@MockitoBean AccountLedger` có chứng minh rollback DB của ledger không?

**Đáp án:** Không, vì ledger là mock và không ghi DB thật. Cần repository/ledger thật, transaction manager phù hợp và kiểm tra trạng thái dữ liệu sau transaction lỗi.

**Câu 4.** Unit test truyền `new TransferLimits(500_000L)` bảo vệ điều gì?

**Đáp án:** Bảo vệ logic service với giới hạn đã truyền. Không kiểm tra `@ConfigurationProperties` bind từ YAML hay profile đúng.

**Câu 5.** `@Transactional` mặc định rollback cho mọi checked exception không?

**Đáp án:** Không. Trong quy tắc Spring transaction thông thường, `RuntimeException` và `Error` kích hoạt rollback mặc định; checked exception thường cần cấu hình rollback phù hợp nếu nghiệp vụ yêu cầu.

**Câu 6.** Muốn kiểm tra user chưa có quyền `TRANSFER_WRITE` bị chặn ở method, test cần điều kiện nào?

**Đáp án:** Spring context bật method security, lời gọi qua bean/proxy thật, security context giả định thiếu quyền, và assertion về exception từ chối quyền. Một SUT tạo bằng `new` không đủ.

**Câu 7.** Vì sao đóng transaction thành công không bảo đảm email gửi trước commit sẽ được “rollback”?

**Đáp án:** Email/message broker là side effect ngoài database transaction thông thường. Rollback DB không tự thu hồi thông điệp; cần thiết kế phát sau commit hoặc transactional outbox khi yêu cầu tính nhất quán.

### Ghi nhớ

- **Mock kiểm chứng logic và tương tác với test double**, không chứng minh hạ tầng thật đã thực hiện thao tác.
- `@Transactional` muốn kiểm thử rollback phải có **proxy/transaction manager và dữ liệu thực** để quan sát trước/sau transaction.
- `@PreAuthorize` cần **method-security interceptor**; HTTP authorization cần **filter chain**. Gọi `new Service()` không kiểm tra các cơ chế đó.
- Property truyền thủ công vào constructor **không chứng minh Spring bind đúng cấu hình**; cần context test với nguồn property/profile tương ứng.
- `@SpringBootTest` chỉ có giá trị tương ứng với thành phần thật được chạy: nếu vẫn mock repository, test chưa chứng minh commit/rollback của DB.
- Kết hợp **unit test nhanh** với các **Spring context/security/DB integration test có mục tiêu**, giữ SUT thật và kiểm chứng tương tác vừa đủ để không làm test dễ vỡ khi refactor.
