# Kiểm thử service có repository và bộ ánh xạ dữ liệu

## 1. Bài toán: service vừa tra cứu dữ liệu vừa chuyển đổi mô hình

Trong ứng dụng Java, một service nghiệp vụ thường phải phối hợp ít nhất hai loại phụ thuộc:

- **Repository** đọc hoặc ghi đối tượng lưu trữ, chẳng hạn `OrderEntity`.
- **Mapper** chuyển đổi giữa đối tượng đầu vào, entity và dữ liệu trả ra, chẳng hạn `CreateOrderCommand` → `OrderEntity` → `OrderView`.

Ví dụ, khi tạo đơn hàng, service kiểm tra đầu vào, nhờ mapper tạo entity chưa có ID, yêu cầu repository lưu entity, rồi dùng **entity sau khi lưu** để tạo dữ liệu trả về. Đối với luồng đọc, service tìm entity theo ID, xử lý trường hợp không tồn tại và ánh xạ entity tìm được thành DTO.

~~~text
                       OrderService (đối tượng thật)
                                |
             +------------------+--------------------+
             |                                       |
             v                                       v
   OrderRepository (mock/fake)              OrderMapper (mock/real)
       tìm / lưu entity                    đổi command/entity/DTO
             |                                       |
             +------------------+--------------------+
                                |
                       Kết quả nghiệp vụ
~~~

Vấn đề là **một test chỉ thấy Mockito verification pass chưa chắc chứng minh service đúng**. Nếu mọi phụ thuộc đều được mock và câu trả lời được dựng sẵn quá rộng, test có thể bỏ sót việc truyền nhầm entity, ánh xạ đối tượng **trước thay vì sau khi lưu**, hoặc thiếu nhánh xử lý khi repository trả rỗng.

Trong chương **Kiểm thử nghiệp vụ**, bài này hướng dẫn thiết kế các unit test có ý nghĩa cho service phụ thuộc repository và mapper bằng **JUnit Jupiter** và **Mockito**: stub vừa đủ, assert dữ liệu đầu ra, chỉ verify tương tác nghiệp vụ quan trọng, dùng `ArgumentCaptor` khi cần xem entity thật được truyền cho repository, và phân biệt kiểm thử service với kiểm thử bản thân mapper.

## 2. Xác định hợp đồng trước khi tạo mock

Giả sử service cung cấp hai chức năng:

**Tra cứu đơn hàng (`getById`):**

1. ID không dương → ném `IllegalArgumentException`; không truy vấn repository.
2. Repository trả `Optional.empty()` → ném `OrderNotFoundException`; không gọi mapper.
3. Repository tìm thấy entity → mapper chuyển **đúng entity đó** thành `OrderView`; trả view cho người gọi.

**Tạo đơn hàng (`create`):**

1. Command thiếu mã khách hàng, mã rỗng hoặc tổng tiền không dương → ném `IllegalArgumentException`; không gọi mapper/repository.
2. Dữ liệu hợp lệ → mapper tạo entity mới với trạng thái ban đầu.
3. Repository lưu entity và trả về **entity đã lưu**, có ID do hệ thống lưu trữ cấp.
4. Mapper ánh xạ **entity sau lưu**, không phải entity ban đầu, thành `OrderView`.
5. Trả view phản ánh đúng kết quả đã lưu.

Đây là một hợp đồng cụ thể để viết test, không phải quy tắc áp đặt cho mọi ứng dụng. Ở hệ thống thực, repository có thể gán ID bằng cách thay đổi object cũ, trả object khác, hoặc có transaction phức tạp; hãy điều chỉnh test theo hợp đồng của dự án.

| Điều cần chứng minh | Loại assertion ưu tiên | Phụ thuộc nên điều khiển |
| --- | --- | --- |
| ID sai bị từ chối trước I/O | `assertThrows` và `verifyNoInteractions` | Không cần stub. |
| Không tìm thấy đơn → đúng lỗi | `assertThrows(OrderNotFoundException.class, ...)` | Repository trả `Optional.empty()`. |
| Lấy đơn thành công → view đúng | `assertEquals(expectedView, actualView)` | Repository trả entity, mapper trả view tương ứng. |
| Tạo đơn → repository nhận entity mới đúng | `ArgumentCaptor<OrderEntity>` khi cần | Stub mapper tạo entity và repository trả entity sau lưu. |
| View trả ra chứa ID đã lưu | `assertEquals(expectedView, actualView)` | Mapper phải nhận **saved entity**. |
| Lỗi mapping trước khi lưu → không gọi repository | `assertThrows` + `verifyNoInteractions(repository)` | Mapper giả lập ngoại lệ. |
| Thuật toán ánh xạ field thật sự đúng | Assertion trên **mapper thật**, không phải mock | Dùng implementation mapper thật trong test riêng. |

**Nguyên tắc:** kiểm thử service nên xác nhận **quy tắc điều phối và kết quả quan sát được**. Kiểm thử mapper nên xác nhận **quy tắc chuyển đổi dữ liệu**. Có thể kết hợp hai tầng ở một test phù hợp, nhưng không nên để mock của mapper tự chứng minh chính nó.

## 3. Phân công vai trò cho các test double

Với đơn vị đang kiểm thử là `OrderService`:

- `OrderRepository` thường là **mock**: unit test không kiểm tra SQL, JPA hay database thực. Ta cấu hình `findById` và `save` trả những dữ liệu cần thiết.
- `OrderMapper` có thể là **mock** khi muốn cô lập riêng thuật toán điều phối của service, hoặc là **implementation thật** khi mapping thuần và ta muốn kiểm tra dữ liệu đi xuyên qua cả hai lớp.
- `OrderService` phải là **đối tượng thật**: test không mock chính `getById` hay `create`.

Một lựa chọn phù hợp tùy mục tiêu:

| Test double | Khi dùng | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Repository mock | Giả lập tồn tại/không tồn tại, thành công/lỗi lưu dữ liệu. | Không chứng minh SQL/JPA, transaction hay generated ID của DB thật. |
| Mapper mock | Chỉ cần kiểm tra service gọi mapper với đúng dữ liệu. | Nếu stub trả view sai nhưng assertion lấy chính view dựng sẵn, lỗi ánh xạ thật có thể lọt qua. |
| Mapper thật | Mapping thuần, dễ khởi tạo, muốn kiểm tra giá trị field end-to-end trong bộ nhớ. | Test service phụ thuộc cả logic mapping; lỗi mapper có thể làm fail nhiều test. |
| Repository fake in-memory | Cần nhiều thao tác có trạng thái và dữ liệu nhất quán qua nhiều lần đọc/ghi. | Fake phải bám hợp đồng lưu trữ thật, không tự chứng minh hành vi DB. |
| Spy một implementation | Chỉ thật sự cần giữ một phần logic thật và thay phần khác. | Phương thức chưa stub có thể chạy I/O hoặc thay state. |

**Không mặc định chọn mock cho mọi dependency.** Nếu mapper chỉ là chuyển đổi field thuần, việc dùng mapper thật trong một số test giúp phát hiện lỗi mà mapper mock không thể phát hiện.

## 4. Ví dụ JUnit 5 và Mockito hoàn chỉnh

Ví dụ dùng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Với Maven có test runner hỗ trợ JUnit Platform, các dependency kiểm thử minh họa:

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

Đây là bộ phiên bản minh họa được ghim, **không khẳng định là phiên bản mới nhất**. Dự án cần cấu hình Maven Surefire hoặc Gradle tương thích JUnit Jupiter. Mã bên dưới không phụ thuộc Spring, JPA hay thư viện ánh xạ bên ngoài.

Tạo `src/test/java/demo/OrderServiceRepositoryMapperTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class OrderServiceRepositoryMapperTest {

    enum Status {
        NEW, PAID
    }

    record CreateOrderCommand(String customerId, long totalCents) {}

    record OrderEntity(
        long id, String customerId, long totalCents, Status status) {}

    record OrderView(
        long id, String customerId, long totalCents, String status) {}

    interface OrderRepository {
        Optional<OrderEntity> findById(long id);
        OrderEntity save(OrderEntity entity);
    }

    interface OrderMapper {
        OrderEntity toNewEntity(CreateOrderCommand command);
        OrderView toView(OrderEntity entity);
    }

    static final class DefaultOrderMapper implements OrderMapper {
        @Override
        public OrderEntity toNewEntity(CreateOrderCommand command) {
            return new OrderEntity(
                0L, command.customerId(), command.totalCents(),
                Status.NEW);
        }

        @Override
        public OrderView toView(OrderEntity entity) {
            return new OrderView(
                entity.id(), entity.customerId(),
                entity.totalCents(), entity.status().name());
        }
    }

    static final class OrderNotFoundException
            extends RuntimeException {
        OrderNotFoundException(long id) {
            super("Không tìm thấy đơn: " + id);
        }
    }

    // Đây là đối tượng thật được kiểm thử.
    static final class OrderService {
        private final OrderRepository repository;
        private final OrderMapper mapper;

        OrderService(OrderRepository repository, OrderMapper mapper) {
            this.repository = repository;
            this.mapper = mapper;
        }

        OrderView getById(long id) {
            if (id <= 0) {
                throw new IllegalArgumentException(
                    "Mã đơn phải dương");
            }

            OrderEntity entity = repository.findById(id)
                .orElseThrow(() -> new OrderNotFoundException(id));

            return mapper.toView(entity);
        }

        OrderView create(CreateOrderCommand command) {
            if (command == null
                    || command.customerId() == null
                    || command.customerId().isBlank()
                    || command.totalCents() <= 0) {
                throw new IllegalArgumentException(
                    "Dữ liệu tạo đơn không hợp lệ");
            }

            OrderEntity newEntity = mapper.toNewEntity(command);
            OrderEntity savedEntity = repository.save(newEntity);

            // Dùng entity SAU lưu, không dùng newEntity.
            return mapper.toView(savedEntity);
        }
    }

    @Mock
    OrderRepository repository;

    @Mock
    OrderMapper mapper;

    OrderService service;

    @BeforeEach
    void setUp() {
        // Chỉ tạo service; không stub dùng chung cho mọi nhánh.
        service = new OrderService(repository, mapper);
    }

    @Test
    void findsExistingOrderAndMapsTheLoadedEntity() {
        OrderEntity found =
            new OrderEntity(31L, "CUSTOMER-1", 125_000L, Status.PAID);
        OrderView expected =
            new OrderView(31L, "CUSTOMER-1", 125_000L, "PAID");

        when(repository.findById(31L))
            .thenReturn(Optional.of(found));
        when(mapper.toView(found)).thenReturn(expected);

        OrderView actual = service.getById(31L);

        assertEquals(expected, actual);
        verify(repository).findById(31L);
        verify(mapper).toView(found);
    }

    @Test
    void missingOrderDoesNotReachMapper() {
        when(repository.findById(404L))
            .thenReturn(Optional.empty());

        OrderNotFoundException error = assertThrows(
            OrderNotFoundException.class,
            () -> service.getById(404L));

        assertEquals("Không tìm thấy đơn: 404",
                     error.getMessage());
        verify(repository).findById(404L);
        verifyNoInteractions(mapper);
    }

    @Test
    void invalidIdDoesNotCallAnyDependency() {
        assertThrows(IllegalArgumentException.class,
            () -> service.getById(0L));

        verifyNoInteractions(repository, mapper);
    }

    @Test
    void createPersistsMappedEntityAndMapsSavedEntity() {
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-2", 240_000L);
        OrderEntity transientEntity =
            new OrderEntity(0L, "CUSTOMER-2", 240_000L, Status.NEW);
        OrderEntity savedEntity =
            new OrderEntity(52L, "CUSTOMER-2", 240_000L, Status.NEW);
        OrderView expected =
            new OrderView(52L, "CUSTOMER-2", 240_000L, "NEW");

        when(mapper.toNewEntity(command))
            .thenReturn(transientEntity);
        when(repository.save(transientEntity))
            .thenReturn(savedEntity);
        when(mapper.toView(savedEntity))
            .thenReturn(expected);

        OrderView actual = service.create(command);

        assertEquals(expected, actual);
        assertEquals(52L, actual.id()); // ID do repository cấp.

        ArgumentCaptor<OrderEntity> captured =
            ArgumentCaptor.forClass(OrderEntity.class);

        verify(repository).save(captured.capture());
        assertEquals(transientEntity, captured.getValue());

        verify(mapper).toNewEntity(command);
        verify(mapper).toView(savedEntity);
    }

    @Test
    void blankCustomerIsRejectedBeforeMappingAndSaving() {
        assertThrows(IllegalArgumentException.class,
            () -> service.create(
                new CreateOrderCommand("  ", 50_000L)));

        verifyNoInteractions(mapper, repository);
    }

    @Test
    void nonPositiveTotalIsRejectedBeforeMappingAndSaving() {
        assertThrows(IllegalArgumentException.class,
            () -> service.create(
                new CreateOrderCommand("CUSTOMER-3", 0L)));

        verifyNoInteractions(mapper, repository);
    }

    @Test
    void mapperFailureDoesNotSaveOrder() {
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-4", 75_000L);

        when(mapper.toNewEntity(command))
            .thenThrow(new IllegalStateException("Mapping failed"));

        IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.create(command));

        assertEquals("Mapping failed", error.getMessage());
        verifyNoInteractions(repository);
    }

    @Test
    void realMapperConvertsFieldsByItsOwnRules() {
        // KHÔNG dùng @Mock mapper: kiểm tra implementation thật.
        OrderMapper realMapper = new DefaultOrderMapper();
        CreateOrderCommand command =
            new CreateOrderCommand("CUSTOMER-5", 88_000L);

        OrderEntity mapped = realMapper.toNewEntity(command);

        assertEquals(
            new OrderEntity(0L, "CUSTOMER-5", 88_000L, Status.NEW),
            mapped);

        OrderView view = realMapper.toView(
            new OrderEntity(
                99L, "CUSTOMER-5", 88_000L, Status.PAID));

        assertEquals(
            new OrderView(99L, "CUSTOMER-5", 88_000L, "PAID"),
            view);
    }

    @Test
    void serviceCanUseRealMapperAndMockedRepository() {
        // Test phối hợp nhỏ trong bộ nhớ: mapper thật,
        // nhưng vẫn không chạm database.
        OrderService withRealMapper =
            new OrderService(repository, new DefaultOrderMapper());

        when(repository.save(any(OrderEntity.class)))
            .thenAnswer(invocation -> {
                OrderEntity unsaved = invocation.getArgument(
                    0, OrderEntity.class);
                return new OrderEntity(
                    77L, unsaved.customerId(),
                    unsaved.totalCents(), unsaved.status());
            });

        OrderView result = withRealMapper.create(
            new CreateOrderCommand("CUSTOMER-6", 60_000L));

        assertEquals(
            new OrderView(77L, "CUSTOMER-6", 60_000L, "NEW"),
            result);

        ArgumentCaptor<OrderEntity> captured =
            ArgumentCaptor.forClass(OrderEntity.class);
        verify(repository).save(captured.capture());

        assertEquals(
            new OrderEntity(0L, "CUSTOMER-6", 60_000L, Status.NEW),
            captured.getValue());
    }
}
~~~

Ví dụ gồm **chín test độc lập**: tra cứu thành công/không tìm thấy/ID sai; tạo thành công/khách hàng sai/tổng tiền sai/lỗi mapper; mapper thật; và service với mapper thật, repository mock. `MockitoExtension` khởi tạo mock cho từng test; `@BeforeEach` chỉ tạo service, tránh tạo stubbing không cần thiết.

Trong dự án Maven đã có Surefire hỗ trợ JUnit Jupiter, có thể chạy:

~~~powershell
mvn -Dtest=OrderServiceRepositoryMapperTest test
~~~

Kết quả **dự kiến** với mã mẫu là `9 tests, 0 failures, 0 errors`. Đây không phải xác nhận đã chạy build thực tế trong quá trình viết bài.

## 5. Đọc luồng tra cứu: repository trước, mapper sau

Test `findsExistingOrderAndMapsTheLoadedEntity` thể hiện mô hình *Arrange – Act – Assert*:

~~~java
OrderEntity found =
    new OrderEntity(31L, "CUSTOMER-1", 125_000L, Status.PAID);
OrderView expected =
    new OrderView(31L, "CUSTOMER-1", 125_000L, "PAID");

when(repository.findById(31L)).thenReturn(Optional.of(found));
when(mapper.toView(found)).thenReturn(expected);

OrderView actual = service.getById(31L);

assertEquals(expected, actual);
verify(mapper).toView(found);
~~~

Hai stubbing được sử dụng thật sự:

1. Service gọi `repository.findById(31L)` và nhận entity được dàn dựng.
2. Service gọi `mapper.toView(found)` và nhận view được dàn dựng.

`assertEquals(expected, actual)` kiểm tra kết quả mà người gọi quan sát được. `verify(mapper).toView(found)` có ích ở ví dụ này vì hợp đồng yêu cầu mapper nhận **entity tìm thấy**. Nhưng không nên tự động verify mọi getter hoặc mọi helper bên trong mapper.

### Khi repository trả rỗng

Ở nhánh không tìm thấy:

~~~java
when(repository.findById(404L))
    .thenReturn(Optional.empty());

assertThrows(OrderNotFoundException.class,
    () -> service.getById(404L));

verifyNoInteractions(mapper);
~~~

Service phải dừng trước bước ánh xạ. **Không stub mapper “cho chắc”** vì nhánh này không dùng đến nó. Nếu `MockitoExtension` áp dụng strict stubbing, một stub không dùng có thể gây `UnnecessaryStubbingException` ngay cả khi `assertThrows` đã đúng.

### Khi ID đầu vào không hợp lệ

Không có lý do để gọi repository rồi mới phát hiện ID `0` không hợp lệ. Vì vậy:

~~~java
assertThrows(IllegalArgumentException.class,
    () -> service.getById(0L));
verifyNoInteractions(repository, mapper);
~~~

Đây là tương tác **không được phép xảy ra** và việc xác minh không tương tác thực sự bảo vệ hợp đồng validation. Không phải mọi test đều cần `verifyNoInteractions`; chỉ dùng khi **thứ tự validation trước I/O** là yêu cầu cần bảo vệ.

## 6. Luồng tạo mới: vì sao phải ánh xạ entity sau khi lưu?

Phần quan trọng nhất của luồng `create`:

~~~java
OrderEntity newEntity = mapper.toNewEntity(command);
OrderEntity savedEntity = repository.save(newEntity);
return mapper.toView(savedEntity);
~~~

Ta cố ý dùng **hai entity khác nhau** trong test:

| Đối tượng | ID | Ý nghĩa |
| --- | ---: | --- |
| `transientEntity` | `0` | Được mapper tạo từ command, chưa có ID lưu trữ. |
| `savedEntity` | `52` | Được repository trả sau khi lưu, đã có ID thực tế. |
| `expected OrderView` | `52` | Dữ liệu client phải nhận, phản ánh kết quả đã lưu. |

Nếu service lỡ viết:

~~~java
// LỖI trong hợp đồng ví dụ:
OrderEntity newEntity = mapper.toNewEntity(command);
repository.save(newEntity);
return mapper.toView(newEntity);
~~~

thì test `createPersistsMappedEntityAndMapsSavedEntity` sẽ **không sử dụng stub `mapper.toView(savedEntity)`** và kết quả từ mapper có thể là `null`. `assertEquals(expected, actual)` thất bại, và strict stubbing còn có thể phát hiện cấu hình chưa dùng. Quan trọng là test đã mô phỏng được sự khác biệt về ID giữa trước và sau khi lưu.

**Không nên chỉ stub** `mapper.toView(any(OrderEntity.class))` trả một DTO cố định trong mọi trường hợp. Cách đó có thể khiến test vẫn xanh dù service truyền **entity chưa lưu** hoặc một entity khác vào mapper. Hãy khớp `savedEntity` cụ thể trong những kịch bản mà việc dùng đúng object là điều quan trọng.

### `record` và so sánh theo giá trị

Ví dụ dùng Java `record` cho command, entity và view. `record` sinh `equals(...)` theo các trường thành phần, giúp Mockito stubbing:

~~~java
when(repository.save(transientEntity)).thenReturn(savedEntity);
~~~

khớp một instance có **các giá trị bằng nhau**, không cần bắt buộc cùng reference. Trong dự án sử dụng JPA entity thông thường, `equals/hashCode` có thể khác hoặc gắn với identity; khi đó stubbing nên phản ánh hợp đồng mà dự án sử dụng, chẳng hạn matcher có điều kiện rõ ràng hoặc Answer lấy đúng đối số.

## 7. Dùng `ArgumentCaptor` khi cần xem entity được lưu

Trong test tạo đơn, `ArgumentCaptor<OrderEntity>` giúp lấy **đối số thực tế service truyền cho repository**:

~~~java
ArgumentCaptor<OrderEntity> captured =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(captured.capture());

OrderEntity actualSavedArgument = captured.getValue();
assertEquals("CUSTOMER-2", actualSavedArgument.customerId());
assertEquals(240_000L, actualSavedArgument.totalCents());
assertEquals(Status.NEW, actualSavedArgument.status());
~~~

`capture()` không tạo entity và không gọi `save(...)`. Nó chỉ thu lại đối số từ **lời gọi đã xảy ra** trong bước Act. Chỉ đọc `getValue()` sau khi verification thành công.

**Khi nào captor có giá trị?**

- Cần kiểm tra nhiều trường của entity được lưu thay vì so sánh một giá trị đơn giản.
- Service xây dựng hoặc biến đổi object phức tạp trước khi lưu.
- Các field quan trọng không có `equals(...)` phù hợp để so sánh trực tiếp.

**Khi nào không cần?** Nếu chỉ muốn biết `save(expectedEntity)` đã được gọi đúng một lần và entity có `equals(...)` rõ ràng, câu sau ngắn hơn:

~~~java
verify(repository).save(transientEntity);
~~~

Không sử dụng captor chỉ để đếm getter hoặc soi từng bước implementation. Mục tiêu là xác nhận **dữ liệu đi ra ranh giới lưu trữ**.

### Một dạng stub linh hoạt bằng `thenAnswer`

Nếu repository được mô phỏng theo quy tắc “nhận entity mới, gán ID và trả bản đã lưu”, thay vì chỉ trả entity cố định, có thể viết:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(invocation -> {
        OrderEntity input = invocation.getArgument(
            0, OrderEntity.class);
        return new OrderEntity(
            77L, input.customerId(),
            input.totalCents(), input.status());
    });
~~~

Answer này mô phỏng **một phần hợp đồng trả về sau lưu** và hỗ trợ việc kiểm tra mapper thật. Nhưng đừng nhồi toàn bộ logic database, constraint và transaction vào `thenAnswer`; khi trạng thái giả lập trở nên phức tạp, fake repository có thiết kế rõ ràng có thể tốt hơn.

## 8. Vì sao mock mapper không chứng minh được logic ánh xạ?

Xét đoạn:

~~~java
when(mapper.toView(found)).thenReturn(expected);
assertEquals(expected, service.getById(31L));
~~~

Test trên chứng minh **service truyền dữ liệu tới mapper và sử dụng kết quả mapper trả về**. Nó **không** chạy implementation chuyển `Status.PAID` thành `"PAID"`, không phát hiện mapper bỏ sót field `totalCents`, và không chứng minh mapping annotation của một thư viện thật được cấu hình đúng.

Vì vậy, nên phân biệt ít nhất hai lớp kiểm tra:

| Mục tiêu | Cách kiểm thử |
| --- | --- |
| Service có tìm đúng entity rồi gọi mapper không? | Unit test service với repository mock, mapper mock. |
| Mapper có chuyển đúng từng trường và giá trị mặc định không? | Unit test **implementation mapper thật** bằng dữ liệu thuần. |
| Service có hoạt động với mapper thật và repository giả không? | Test phối hợp nhỏ với mapper thật + repository mock/fake. |
| Mapping JPA, SQL, lazy loading hoặc transaction có đúng không? | Integration test với persistence thực và môi trường kiểm thử. |

### Kiểm thử mapper thật

Trong mã ví dụ:

~~~java
OrderMapper realMapper = new DefaultOrderMapper();

OrderEntity entity = realMapper.toNewEntity(
    new CreateOrderCommand("CUSTOMER-5", 88_000L));

assertEquals(0L, entity.id());
assertEquals(Status.NEW, entity.status());
assertEquals("CUSTOMER-5", entity.customerId());
~~~

Ở đây không có mock mapper; các assertion mới thật sự kiểm tra quy tắc ánh xạ của `DefaultOrderMapper`.

Nếu ứng dụng dùng **MapStruct**, mapper có thể là mã được sinh tại build time. Hãy kiểm thử **implementation được sinh hoặc bean mapper thật** theo cách dự án cấu hình, không chỉ stub interface `OrderMapper` rồi kết luận annotation mapping đúng. Với mapper cần collaborator hoặc injection, phải tạo/khởi tạo mapper phù hợp thay vì giả định mọi mapper đều có constructor không đối số.

### Kết hợp mapper thật và repository mock

Test `serviceCanUseRealMapperAndMockedRepository` đưa `new DefaultOrderMapper()` vào service, trong khi `repository.save(...)` vẫn được stub bằng `thenAnswer`. Kết quả:

- Không chạm database.
- Chạy logic mapping từ command → entity và saved entity → view.
- Có thể assert ID đã lưu, tổng tiền, khách hàng và trạng thái trên dữ liệu đầu ra.

Đây là **test phối hợp trong bộ nhớ** có phạm vi rộng hơn test service cô lập mapper, nhưng vẫn không phải integration test persistence thật. Chọn loại test theo mục tiêu thay vì cố gọi mọi test có mock là unit test “hoàn hảo”.

## 9. Sai lầm dễ khiến test pass giả hoặc dễ vỡ

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Mock cả `OrderService` rồi stub `getById` | Không kiểm thử logic service; chỉ kiểm tra Mockito trả lại dữ liệu tự dựng. | Tạo service thật với repository/mapper mock hoặc real mapper. |
| Chỉ assert view do mapper mock trả ra | Không kiểm tra mapping thật, có thể bỏ sót lỗi field. | Thêm test mapper thật và/hoặc test phối hợp nhỏ. |
| Dùng `any()` cho mọi mapper/repository argument | Có thể che việc truyền sai entity, sai ID. | Dùng object cụ thể, `eq(...)`, `argThat(...)` hoặc captor khi cần. |
| Trả cùng object ở `save(...)` và map view không có ID | Không phát hiện lỗi service map entity trước khi lưu. | Cho repository trả saved entity có ID khác; assert ID đầu ra. |
| Stub repository và mapper trong `@BeforeEach` cho mọi test | Nhánh validation không dùng stub; strict stubbing có thể báo lỗi. | Đặt stub gần test cần nó. |
| Repository trả `Optional.empty()` nhưng vẫn stub mapper | Stub thừa, test khó hiểu. | Chỉ stub find; assert không gọi mapper. |
| Verify `toString`, getter, thứ tự helper nội bộ | Test vỡ khi refactor mà hợp đồng không đổi. | Assert kết quả và tương tác ở ranh giới cần thiết. |
| Spy mapper có thể gây tác động phụ mà không kiểm soát | Mã thật có thể chạy ngay trong setup hoặc ở nhánh chưa stub. | Ưu tiên mapper thật thuần hoặc mock rõ ràng; chỉ spy khi có lý do. |
| Giả định `save(...)` luôn trả cùng reference | Test khác với hợp đồng repository thực, nhất là khi ID sinh sau lưu. | Mô phỏng đúng ngữ nghĩa save của dự án. |
| Test service bằng mock repository rồi khẳng định JPA hoạt động | SQL, mapping và transaction không chạy thật. | Tách kiểm thử persistence ở integration test. |

### Strict stubbing và lỗi đối số không khớp

Khi dùng `MockitoExtension`, một stubbing được khai báo mà service không sử dụng có thể gây `UnnecessaryStubbingException`; một lời gọi khác đối số trong một số trường hợp có thể gây `PotentialStubbingProblem`. Đừng vội chuyển tất cả sang `lenient()` hoặc `any()`.

Ví dụ, nếu test stub:

~~~java
when(repository.findById(31L)).thenReturn(Optional.of(found));
~~~

nhưng service thực sự gọi `findById(32L)`, nên kiểm tra xem **test truyền sai ID**, **service có bug**, hay **stubbing dùng nhầm giá trị**. Matcher rộng chỉ nên dùng khi ID thật sự không thuộc hợp đồng của kịch bản.

Không cần thêm `verifyNoMoreInteractions(repository, mapper)` cho tất cả test. Một thay đổi hợp lệ về implementation có thể tạo thêm lời gọi không quan trọng và làm test giòn. Verify có chọn lọc sẽ giữ ý nghĩa nghiệp vụ rõ ràng hơn.

## 10. Tổ chức bài test theo kịch bản thay vì theo method của mock

Một bộ kiểm thử tốt thường đọc như đặc tả:

| Ngữ cảnh | Hành vi cần bảo vệ | Stub tối thiểu |
| --- | --- | --- |
| ID tra cứu không hợp lệ | Dừng trước khi gọi dữ liệu. | Không có. |
| Đơn không tồn tại | Báo `OrderNotFoundException`, không map. | `repository.findById(id) = Optional.empty()`. |
| Đơn tồn tại | Trả đúng view. | Repository trả entity; mapper trả view nếu đang cô lập mapper. |
| Tạo đơn sai dữ liệu | Không tạo entity, không lưu. | Không có. |
| Tạo đơn hợp lệ | Lưu entity đúng, trả view từ entity sau lưu. | Mapper tạo entity; repository trả saved entity; mapper chuyển saved entity. |
| Mapper lỗi trước lưu | Không gửi entity không hợp lệ tới repository. | Mapper ném exception. |

Có thể dùng `@Nested` để nhóm kịch bản **“Khi tra cứu đơn”** và **“Khi tạo đơn”**, nhưng không cần lồng nhiều cấp nếu test đã ngắn gọn. Một `@BeforeEach` chỉ tạo service thường ổn định hơn việc setup nhiều stub dùng chung.

Đặt tên test theo kết quả người dùng hay nghiệp vụ quan sát được, chẳng hạn `missingOrderDoesNotReachMapper` hoặc `createPersistsMappedEntityAndMapsSavedEntity`. Tránh tên chỉ mô tả công cụ như `testMockitoCaptorWorks` vì nó làm mờ hợp đồng thật.

## 11. Checklist khi viết test service có repository và mapper

1. **Service có chạy thật không?** Chỉ mock repository/mapper hoặc collaborator có lý do rõ ràng.
2. **Từng dependency có đúng vai trò không?** Repository giả lập persistence, mapper giả lập hoặc chạy quy tắc chuyển đổi.
3. **Đã mô phỏng trường hợp `Optional.empty()` chưa?** Service phải không map dữ liệu không tồn tại.
4. **Đã kiểm tra validation trước truy cập phụ thuộc chưa?** Không nên gọi repository trên dữ liệu sai nếu đó là hợp đồng.
5. **Với `save`, test có phân biệt entity trước và sau lưu không?** Đặc biệt ID do DB cấp hoặc trạng thái thay đổi.
6. **Assertion có nhìn vào dữ liệu trả ra không?** Không chỉ verify số lần gọi.
7. **Captor có thật sự giúp đọc dữ liệu gửi tới repository không?** Nếu không, kiểm tra object cụ thể có thể gọn hơn.
8. **Ai kiểm tra mapper thật?** Đừng dùng một mapper mock để chứng minh mapping annotations hoặc thuật toán chuyển đổi.
9. **Stubbing có bị thừa không?** Không tạo stub trong setup nếu nhánh test không dùng.
10. **Có test persistence riêng không?** Mock repository không xác nhận database/transaction.

## 12. Bài luyện tập

Thực hiện từng thử nghiệm độc lập trên `OrderServiceRepositoryMapperTest`:

1. **Phát hiện lỗi map trước save:** sửa tạm `OrderService.create` để trả `mapper.toView(newEntity)` thay vì `mapper.toView(savedEntity)`. Chạy kịch bản tạo thành công, giải thích vì sao kết quả không khớp hoặc stub không được dùng. Khôi phục sau khi quan sát.
2. **Kiểm tra đầu vào bất hợp lệ:** thêm test `create(null)` và test customer ID là `null`. Xác nhận cả mapper và repository không được gọi; không cần stub.
3. **Thay đổi repository result:** sửa `repository.findById(31L)` trả `Optional.empty()` ở test tra cứu. Chỉnh kỳ vọng sang `OrderNotFoundException` và giải thích vì sao `toView` không được gọi.
4. **Thử captor:** trong test tạo đơn, dùng `ArgumentCaptor` để kiểm tra ID ban đầu bằng `0`, customer ID, tổng tiền và trạng thái `NEW`; sau đó so sánh với `verify(repository).save(transientEntity)`.
5. **Đánh giá mapper mock:** đổi `when(mapper.toView(savedEntity))` thành stubbing quá rộng `when(mapper.toView(any(OrderEntity.class)))`. Suy luận lỗi nào có thể bị che; khôi phục lời gọi khớp saved entity cụ thể.
6. **Tách mapper test:** thay logic `DefaultOrderMapper.toView` để bỏ trường tổng tiền trong một nhánh thử nghiệm và quan sát test mapper thật thất bại. Vì sao test service với mapper mock không phát hiện lỗi này?
7. **Thử repository fake:** viết một implementation in-memory lưu entity và gán ID theo quy tắc đơn giản. Chạy service với fake repository + mapper thật, rồi so sánh với test dùng `thenAnswer` của Mockito. Giải thích giới hạn của fake so với JPA thật.
8. **Lỗi lưu dữ liệu:** cho `repository.save(transientEntity)` ném exception; kiểm tra service không tạo view từ một entity chưa lưu. Chỉ verify những tương tác phục vụ hợp đồng lỗi.

**Tiêu chí hoàn thành:** người học có thể tự viết test cho service dùng cả repository và mapper, stub đường đọc/lưu phù hợp, assert lỗi không tìm thấy và validation, kiểm tra entity được lưu bằng captor khi cần, và chứng minh view cuối được tạo từ **entity trả về sau khi lưu**.

**Ghi nhớ:** khi test service, repository mock giúp cô lập persistence, còn mapper mock chỉ giúp cô lập *quy tắc ánh xạ*, không chứng minh mapping đúng. Hãy chạy service thật, dùng dữ liệu rõ ràng trước/sau `save`, assert kết quả quan sát được và chỉ verify những tương tác thuộc hợp đồng. Kết hợp test mapper thật và integration test persistence khi cần để tránh những bài test xanh nhưng nghiệp vụ vẫn sai.
