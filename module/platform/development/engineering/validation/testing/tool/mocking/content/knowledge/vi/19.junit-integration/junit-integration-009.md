# Phân biệt khả năng của JUnit với trách nhiệm của Mockito

> **Chương:** Kết hợp JUnit. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giúp xác định rõ **JUnit Jupiter làm gì, Mockito làm gì và MockitoExtension nối hai công cụ ra sao** trong unit test Java. Mục tiêu là sử dụng test double (mock, stub, fake, spy) đúng vị trí, tổ chức test có thể đọc được, stubbing và argument matcher đúng hợp đồng, chỉ xác minh tương tác cần thiết bằng `verify` hoặc `ArgumentCaptor` và tránh test dễ vỡ khi thay đổi triển khai.

## 1. Bức tranh tổng thể: hai công cụ phục vụ hai trách nhiệm

**JUnit** là framework tổ chức, thực thi và đánh giá kết quả test. Với Java hiện đại, ta thường dùng **JUnit Jupiter**: các annotation như `@Test`, `@BeforeEach`, `@ParameterizedTest`, các assertion và cơ chế extension.

**Mockito** là thư viện tạo và điều khiển **test double**: `mock`, `spy`, stubbing lời gọi như `when(...).thenReturn(...)`, argument matcher, verification và `ArgumentCaptor`.

Hai công cụ phối hợp, nhưng **không thay thế nhau**. Mockito không tự cung cấp `@Test` hay vòng đời test JUnit; JUnit cũng không tự tạo Mockito mock hay tự ghi nhận interaction để gọi `verify`.

| Câu hỏi / nhu cầu | Công cụ chịu trách nhiệm chính | API ví dụ |
| --- | --- | --- |
| Đánh dấu một phương thức là test | **JUnit Jupiter** | `@Test` |
| Khởi tạo fixture trước mỗi test | **JUnit Jupiter** | `@BeforeEach` |
| Chạy một test với nhiều bộ dữ liệu | **JUnit Jupiter** | `@ParameterizedTest` + `@CsvSource` |
| Khẳng định giá trị trả về hoặc exception | **JUnit Jupiter** | `assertEquals`, `assertThrows`, `assertAll` |
| Tạo một collaborator giả không gọi HTTP/database | **Mockito** | `mock(...)`, `@Mock` |
| Quy định mock trả về gì | **Mockito** | `when(...).thenReturn(...)`, `given(...).willReturn(...)` |
| So khớp các đối số khi stub/verify | **Mockito** | `eq(...)`, `anyString()`, `argThat(...)` |
| Kiểm tra mock đã nhận lời gọi cần thiết | **Mockito** | `verify(...)`, `then(...).should()` |
| Thu lại đối số do SUT tạo | **Mockito** | `ArgumentCaptor`, `@Captor` |
| Kết nối vòng đời test JUnit với annotation Mockito | **Mockito JUnit Jupiter integration** | `@ExtendWith(MockitoExtension.class)` |
| Kiểm tra stub thừa hoặc sai đối số trong một số trường hợp | **Mockito strictness** | `STRICT_STUBS`, `UnnecessaryStubbingException` |

### Mô hình dễ nhớ

```text
JUnit Jupiter
    |
    +-- khám phá @Test, chạy test, quản lý @BeforeEach/@AfterEach
    +-- đưa ra assertion về kết quả thật của SUT
    |
    +-- @ExtendWith(MockitoExtension.class)
               |
               +-- khởi tạo @Mock, @Spy, @Captor, hỗ trợ @InjectMocks
               +-- xử lý vòng đời và kiểm tra strict stubbing
               |
               +-- Mockito mock / stubbing / matcher / verify
                              |
                              v
                       Collaborator giả
                              ^
                              |
                  SUT THẬT chạy mã Java
```

**Điểm cốt lõi:** đối tượng đang được kiểm thử (**SUT — System Under Test**) thường phải là **đối tượng thật**. Ta dùng Mockito để kiểm soát **phụ thuộc** mà SUT gọi đến. Sau đó JUnit assertion và Mockito verification giúp chứng minh SUT làm đúng điều cần làm.

## 2. Không phải mọi unit test đều cần cả hai

### 2.1. Chỉ JUnit đã đủ cho logic thuần

Giả sử có một lớp tính phí đóng gói không truy cập network, database hay đồng hồ hệ thống:

```java
package training.junitmockito;

final class PackagingFee {
    int feeCents(int itemCount) {
        if (itemCount < 0) {
            throw new IllegalArgumentException("negative count");
        }
        return itemCount == 0 ? 0 : 2_000 + 500 * itemCount;
    }
}
```

Test có thể chỉ dùng JUnit Jupiter:

```java
package training.junitmockito;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PackagingFeeTest {

    private final PackagingFee sut = new PackagingFee();

    @Test
    void tinhPhiTheoSoLuong() {
        assertEquals(0, sut.feeCents(0));
        assertEquals(2_500, sut.feeCents(1));
        assertEquals(4_000, sut.feeCents(4));
    }

    @Test
    void soLuongAmBiTuChoi() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.feeCents(-1));
    }
}
```

Ở đây **không có mock vẫn là unit test**. Tạo `mock(PackagingFee.class)` rồi `thenReturn(2_500)` sẽ chỉ kiểm tra giá trị do chính test cung cấp, không kiểm tra thuật toán tính phí.

### 2.2. Mockito có thể dùng mà không cần JUnit

Mockito cung cấp API Java bình thường:

```java
InventoryGateway gateway = org.mockito.Mockito.mock(
        InventoryGateway.class
);
org.mockito.Mockito.when(gateway.reserve("PEN", 2))
        .thenReturn(true);
```

Việc tạo mock hoặc cấu hình stub **không yêu cầu `@Test`**. JUnit chỉ cần thiết khi ta muốn framework khám phá, thực thi và báo cáo test. Dùng Mockito độc lập trong một chương trình Java không tự biến chương trình đó thành một bài kiểm thử có assertion.

### 2.3. Dùng cùng nhau khi SUT có collaborator cần cô lập

Một service cần gọi gateway hoặc publisher là ứng viên tốt cho sự kết hợp:

- **JUnit Jupiter:** chạy test, cung cấp vòng đời và các assertion kết quả.
- **Mockito:** thay gateway/publisher để không thực sự truy cập bên ngoài, đồng thời quan sát side effect.
- **MockitoExtension:** chuẩn bị annotation Mockito cho mỗi lượt test và quản lý strictness.

## 3. Thiết lập thư viện: JUnit Platform, Jupiter và MockitoExtension

Một dự án cần phân biệt **JUnit Jupiter**, **JUnit Platform** và **Mockito**:

- **JUnit Platform** cung cấp hạ tầng chạy/khám phá test. Test runner IDE hoặc Gradle/Maven phải dùng engine phù hợp.
- **JUnit Jupiter** cung cấp `@Test`, `@BeforeEach`, `@ParameterizedTest`, assertions, extension API và test engine Jupiter.
- **Mockito Core** cung cấp mock, stubbing, matcher, verification.
- **`mockito-junit-jupiter`** cung cấp `MockitoExtension` để tích hợp annotation/vòng đời Mockito với Jupiter.

Ví dụ ý tưởng cấu hình Gradle (Groovy DSL):

```groovy
dependencies {
    testImplementation platform("org.junit:junit-bom:<junit-version>")
    testImplementation "org.junit.jupiter:junit-jupiter"
    testImplementation "org.mockito:mockito-core:<mockito-version>"
    testImplementation "org.mockito:mockito-junit-jupiter:<mockito-version>"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

`<junit-version>` và `<mockito-version>` trong ví dụ là **ký hiệu cần thay bằng phiên bản tương thích đã được dự án chọn**, không phải giá trị chạy được nguyên xi. Các cấu hình Maven/Gradle thật nên dùng BOM hoặc quản lý version nhất quán theo dự án. Nếu test đã có đúng transitive dependency, tránh khai báo dư không cần thiết.

**Import phải đúng thế hệ framework:**

```java
// JUnit Jupiter:
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import static org.junit.jupiter.api.Assertions.assertEquals;

// Mockito:
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

// Kết nối:
import org.junit.jupiter.api.extension.ExtendWith;
```

Đừng trộn `org.junit.Test` của JUnit 4 với `org.junit.jupiter.api.Test` của Jupiter rồi kỳ vọng tất cả annotation và extension chạy như nhau. `@RunWith(MockitoJUnitRunner.class)` là cách tích hợp JUnit 4; `@ExtendWith(MockitoExtension.class)` là cách tích hợp chuẩn cho Jupiter.

## 4. Ví dụ production: ReservationService chạy thật

Ta xét một service giữ hàng. Nó nhận đơn, gọi cổng tồn kho và — **chỉ khi giữ hàng thành công** — gửi một sự kiện xác nhận.

Đặt vào `src/main/java/training/junitmockito/ReservationService.java`, dùng Java 17+. Các `record` và interface package-private được đặt trong cùng file để ví dụ tự chứa:

```java
package training.junitmockito;

import java.util.Objects;
import java.util.Optional;

record ReservationOrder(String orderId, String sku, int quantity) {}

record ReservationReceipt(String orderId, String sku, int quantity) {}

interface InventoryGateway {
    boolean reserve(String sku, int quantity);
}

interface ReservationPublisher {
    void publish(ReservationReceipt receipt);
}

public final class ReservationService {
    private final InventoryGateway inventory;
    private final ReservationPublisher publisher;

    public ReservationService(
            InventoryGateway inventory,
            ReservationPublisher publisher
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public Optional<ReservationReceipt> reserve(ReservationOrder order) {
        if (order == null
                || order.orderId() == null || order.orderId().isBlank()
                || order.sku() == null || order.sku().isBlank()
                || order.quantity() <= 0) {
            throw new IllegalArgumentException("Invalid reservation");
        }

        boolean reserved = inventory.reserve(order.sku(), order.quantity());
        if (!reserved) {
            return Optional.empty();
        }

        ReservationReceipt receipt = new ReservationReceipt(
                order.orderId(), order.sku(), order.quantity()
        );
        publisher.publish(receipt);
        return Optional.of(receipt);
    }
}
```

**Contract mà test phải bảo vệ:**

1. Đơn hợp lệ và inventory trả `true`: service trả biên nhận đúng và yêu cầu publish biên nhận đó.
2. Inventory trả `false`: service trả `Optional.empty()` và **không publish**.
3. Đơn không hợp lệ: service ném `IllegalArgumentException` **trước khi** gọi bất kỳ collaborator nào.
4. Lỗi từ publisher: tùy contract ví dụ này, ngoại lệ lan truyền; không giả định publish thành công.

`ReservationService` là **SUT thật**. `InventoryGateway` và `ReservationPublisher` là hai interface phụ thuộc, được thay bằng mock. `ReservationOrder` và `ReservationReceipt` là record dữ liệu thuần nên tạo thật và so sánh trực tiếp.

## 5. Unit test hoàn chỉnh: annotation nào thuộc về ai?

Đặt `src/test/java/training/junitmockito/ReservationServiceTest.java`:

```java
package training.junitmockito;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ReservationServiceTest {

    @Mock
    InventoryGateway inventory;

    @Mock
    ReservationPublisher publisher;

    private ReservationService sut;

    @BeforeEach
    void setUp() {
        // @BeforeEach do JUnit gọi; @Mock do MockitoExtension chuẩn bị.
        sut = new ReservationService(inventory, publisher);
    }

    @Test
    void giuHangThanhCongThiTraVaPhatBienNhanDung() {
        // Given / Arrange: chỉ stub phản hồi dependency.
        ReservationOrder order =
                new ReservationOrder("ORD-7", "PEN", 2);
        when(inventory.reserve("PEN", 2)).thenReturn(true);

        // When / Act: chạy SUT thật.
        Optional<ReservationReceipt> actual = sut.reserve(order);

        // Then / Assert: JUnit kiểm tra output.
        ReservationReceipt expected =
                new ReservationReceipt("ORD-7", "PEN", 2);
        assertEquals(Optional.of(expected), actual);

        // Mockito kiểm tra side effect quan trọng.
        verify(publisher).publish(expected);
    }

    @Test
    void tonKhoTuChoiThiKhongPhatSuKien() {
        ReservationOrder order =
                new ReservationOrder("ORD-8", "PEN", 2);
        when(inventory.reserve("PEN", 2)).thenReturn(false);

        Optional<ReservationReceipt> actual = sut.reserve(order);

        assertTrue(actual.isEmpty());
        verifyNoInteractions(publisher);
    }

    @Test
    void skuTrangThiTuChoiTruocKhiDungDependency() {
        ReservationOrder order =
                new ReservationOrder("ORD-9", " ", 2);

        assertThrows(IllegalArgumentException.class,
                () -> sut.reserve(order));

        verifyNoInteractions(inventory, publisher);
    }
}
```

### Tách trách nhiệm từng dòng

| Thành phần trong test | Ai xử lý? | Điều thực sự được chứng minh |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` | **JUnit gọi extension**, implementation do Mockito cung cấp | Annotation Mockito được chuẩn bị theo vòng đời Jupiter. |
| `@Mock InventoryGateway inventory` | **MockitoExtension/Mockito** | Tạo một collaborator giả, không kết nối kho thật. |
| `@BeforeEach void setUp()` | **JUnit Jupiter** | Gọi code fixture trước mỗi test; không tự tạo mock nếu thiếu extension. |
| `when(inventory.reserve(...)).thenReturn(...)` | **Mockito** | Dựng điều kiện đầu vào gián tiếp, chưa kiểm tra SUT. |
| `sut.reserve(order)` | **Mã Java thật** | Chạy hành vi cần kiểm tra. |
| `assertEquals(...)`, `assertThrows(...)` | **JUnit Jupiter** | Kết quả, ngoại lệ đúng kỳ vọng hay không. |
| `verify(publisher).publish(expected)` | **Mockito** | Có đúng một lời gọi khớp trên mock publisher (mặc định `times(1)`). |
| `verifyNoInteractions(...)` | **Mockito** | Mock đã không nhận lời gọi nào ở nhánh tương ứng. |

**Mockito `verify` không cần được bọc bằng `assertTrue`.** Khi kỳ vọng verify sai, Mockito ném lỗi xác minh và JUnit runner sẽ ghi test thất bại. Cũng không cần `assertEquals(true, mock.reserve(...))` chỉ để kiểm tra mock trả `true` mà test đã tự stub.

## 6. @ExtendWith(MockitoExtension.class) thực sự làm gì?

`MockitoExtension` là **extension cho JUnit Jupiter**, không phải là JUnit bản thân nó. Nó cho phép annotation của Mockito hoạt động trong vòng đời test Jupiter, gồm:

- Khởi tạo field `@Mock` và `@Spy` theo cấu hình hỗ trợ.
- Khởi tạo `@Captor` và hỗ trợ lắp ghép `@InjectMocks`.
- Hỗ trợ truyền Mockito mock vào một số tham số method/lifecycle có `@Mock`.
- Quản lý các kiểm tra strictness liên quan đến stubbing khi test kết thúc.

**JUnit vẫn chịu trách nhiệm chạy `@BeforeEach` và `@Test`.** MockitoExtension phối hợp vào vòng đời đó theo cơ chế extension. Không nên hiểu rằng annotation `@Mock` do JUnit gốc xử lý.

### 6.1. Nếu không dùng MockitoExtension thì sao?

`@Mock` chỉ là annotation khai báo; không có cơ chế khởi tạo thì field có thể vẫn là `null`.

```java
class BrokenTest {
    @Mock
    InventoryGateway inventory;

    @Test
    void minhHoa() {
        // Nếu không có extension/khởi tạo Mockito:
        // inventory có thể là null, không phải mock hợp lệ.
        inventory.reserve("PEN", 2);
    }
}
```

Muốn dùng annotation mà không bật extension, có thể chủ động dùng `MockitoAnnotations.openMocks(this)` với vòng đời đóng tài nguyên tương ứng. Nhưng **không cần làm cả hai** cùng lúc.

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class ManualMockitoLifecycleTest {
    @Mock
    InventoryGateway inventory;

    private AutoCloseable mocks;

    @BeforeEach
    void open() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void close() throws Exception {
        mocks.close();
    }

    // ... @Test gọi logic cần kiểm tra ...
}
```

Đây là ví dụ khung lớp; các import `@Mock` và `@Test` cần bổ sung trong file thật. Với JUnit Jupiter, **ưu tiên MockitoExtension** khi không có yêu cầu vòng đời đặc biệt; cách này giảm boilerplate và tích hợp strictness theo runner.

### 6.2. @Mock tham số không mặc nhiên là cùng instance với @Mock field

MockitoExtension còn cho phép một số phương thức Jupiter nhận tham số `@Mock`:

```java
@Test
void suDungMockThamSo(@Mock InventoryGateway anotherInventory) {
    ReservationPublisher publisher =
            org.mockito.Mockito.mock(ReservationPublisher.class);
    ReservationService sut =
            new ReservationService(anotherInventory, publisher);

    when(anotherInventory.reserve("PEN", 1)).thenReturn(false);
    assertTrue(sut.reserve(
            new ReservationOrder("ORD-10", "PEN", 1)
    ).isEmpty());
}
```

Đoạn trên giả định đặt trong class đã có `@ExtendWith(MockitoExtension.class)` và các import JUnit/Mockito cần thiết như mục 5. `anotherInventory` là mock **được cung cấp cho tham số**, không nên giả định nó bằng field `inventory` trong class. Nếu SUT dùng một instance mà test stub instance khác, test có thể thất bại vì lời gọi không khớp mock đang theo dõi.

## 7. JUnit quản lý vòng đời test; Mockito quản lý double và strictness

Mặc định với JUnit Jupiter, mỗi phương thức test thường có một **instance test class riêng** (test instance lifecycle `PER_METHOD`). `@BeforeEach` chạy trước mỗi phương thức test; `@AfterEach` chạy sau mỗi phương thức test. Cơ chế extension áp dụng theo vòng đời ấy.

```text
Đối với một test case:
JUnit tạo test instance
  -> JUnit/MockitoExtension chuẩn bị tham số và @Mock tương ứng
  -> JUnit gọi @BeforeEach (tạo SUT thật, fixture)
  -> JUnit gọi @Test (Given -> When -> Then)
  -> JUnit gọi @AfterEach, callbacks của extension
  -> Mockito có thể báo stubbing thừa/mismatch theo strictness
  -> JUnit báo test PASS / FAIL
```

Phần thứ tự chính xác giữa các callbacks của nhiều extension khác nhau phụ thuộc vào quy tắc extension của Jupiter, không nên tự suy ra chỉ từ sơ đồ khái niệm này.

### 7.1. Tại sao không đặt mọi stubbing trong @BeforeEach?

Ví dụ:

```java
@BeforeEach
void setUp() {
    when(inventory.reserve("PEN", 2)).thenReturn(true);
    sut = new ReservationService(inventory, publisher);
}
```

Test kiểm tra SKU trống sẽ **không bao giờ gọi** `inventory.reserve`. Với `STRICT_STUBS`, stub trong `@BeforeEach` có thể bị báo là không cần thiết (`UnnecessaryStubbingException`), ngay cả khi test đã assert đúng ngoại lệ.

Giải pháp thường tốt nhất:

- Chỉ dựng SUT trong `@BeforeEach`.
- Đặt `when(...).thenReturn(...)` trong đúng test cần kết quả đó.
- Không thêm `lenient()` ngay lập tức; ưu tiên bỏ stub thừa.
- Nếu fixture legacy bắt buộc dùng chung stub tùy nhánh, `lenient()` trên **một stubbing** cùng comment nêu lý do là ngoại lệ nhỏ, không phải mặc định.

### 7.2. @BeforeAll không thay thế @BeforeEach

`@BeforeAll` chạy một lần cho nhóm test, thường dùng khởi tạo tài nguyên chia sẻ an toàn; không nên dùng nó để tạo một mock mutable rồi dùng chung giữa các test độc lập. Lịch sử stubbing và invocation có thể rò rỉ, làm test phụ thuộc thứ tự chạy.

`@TestInstance(PER_CLASS)` thay cách JUnit tạo test instance; nó **không tự biến mock chia sẻ thành an toàn**. Nếu thật sự cần cấu hình đặc biệt, phải xem lại vòng đời các collaborator thay vì bật lenient/reset để che rò rỉ.

## 8. JUnit assertion khác Mockito stubbing và verification

Ba câu sau **không tương đương nhau**:

```java
// Mockito: giả lập phản hồi từ collaborator.
when(inventory.reserve("PEN", 2)).thenReturn(true);

// JUnit: kiểm tra kết quả của hành vi thật.
assertEquals(Optional.of(expected), sut.reserve(order));

// Mockito: kiểm tra tương tác thực tế trên mock.
verify(publisher).publish(expected);
```

Trong snippet này, `expected` và `order` là dữ liệu test đã chuẩn bị; không chép nguyên ba dòng vào một test nếu việc gọi SUT hai lần gây side effect. Trong test hoàn chỉnh mục 5, bước Act chỉ gọi `sut.reserve(order)` một lần và lưu kết quả vào biến `actual`.

### 8.1. Khi nào dùng assertion là đủ?

Với logic thuần như `PackagingFee`, chỉ `assertEquals` và `assertThrows` thường là đủ. Việc tạo mock collaborator hoặc `verify` số lần gọi helper nội bộ không mang lại giá trị.

### 8.2. Khi nào verify có ý nghĩa?

Trong `ReservationService`, lệnh `publisher.publish(receipt)` là **side effect nghiệp vụ**. Nếu service quên publish dù trả biên nhận đúng, chỉ assertion trên `Optional` không bắt được lỗi. Lúc đó `verify(publisher).publish(expected)` là hợp lý.

Đừng dùng `verifyNoMoreInteractions(inventory, publisher)` ở cuối mọi test để “tăng độ nghiêm ngặt”. Nếu sau này service gọi thêm một phương thức đọc kho hợp lệ, test có thể gãy vì chi tiết triển khai chứ không phải contract. Hãy chỉ verify điều mà người dùng hoặc hệ thống phối hợp thực sự yêu cầu.

### 8.3. Có cần kiểm tra mock đã được gọi để JUnit công nhận test không?

**Không.** JUnit đánh giá test qua các lỗi/ngoại lệ được ném ra và các cơ chế assertion. Test có thể chỉ có JUnit assertions, chỉ có Mockito verification, hoặc kết hợp cả hai. Nhưng test không có bước kiểm chứng đủ ý nghĩa vẫn có thể **xanh giả**.

Ví dụ yếu:

```java
when(inventory.reserve("PEN", 2)).thenReturn(true);
// Không gọi SUT, không assert, không verify:
```

Trong strict stubs, có thể bị cảnh báo stub không dùng; nhưng điều đó không thay thế việc viết một test hành vi đúng.

## 9. JUnit @ParameterizedTest kiểm tra nhiều dữ liệu; Mockito không tạo data set

JUnit Jupiter có `@ParameterizedTest`, `@ValueSource`, `@CsvSource`, `@MethodSource`. Chúng quyết định test được gọi bao nhiêu lần với những đầu vào nào. Mockito không tự lặp test hoặc suy ra bảng input cần kiểm tra.

Ví dụ kiểm tra nhiều kiểu SKU không hợp lệ:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@ParameterizedTest
@ValueSource(strings = {"", " ", "   "})
void skuTrongHoacToanKhoangTrangBiTuChoi(String sku) {
    ReservationOrder order =
            new ReservationOrder("ORD-20", sku, 2);

    assertThrows(IllegalArgumentException.class,
            () -> sut.reserve(order));
    verifyNoInteractions(inventory, publisher);
}
```

Snippet này đặt trong class `ReservationServiceTest` ở mục 5, nên có sẵn `sut`, `inventory`, `publisher` và `MockitoExtension`. Mỗi bộ giá trị là một **invocation của parameterized test**; fixture và mock cần được quản lý để không rò rỉ dữ liệu giữa các trường hợp.

Ví dụ kết hợp `@CsvSource` với một stub **riêng trong mỗi invocation**:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
        "PEN, 1",
        "PENCIL, 3",
        "BOOK, 2"
})
void giuHangThanhCongVoiNhieuSku(String sku, int quantity) {
    ReservationOrder order =
            new ReservationOrder("ORD-21", sku, quantity);
    when(inventory.reserve(sku, quantity)).thenReturn(true);

    Optional<ReservationReceipt> actual = sut.reserve(order);

    ReservationReceipt expected =
            new ReservationReceipt("ORD-21", sku, quantity);
    assertEquals(Optional.of(expected), actual);
    verify(publisher).publish(expected);
}
```

**Hai vai trò tách bạch:** JUnit cung cấp `sku` và `quantity` cho từng lượt test; Mockito stub phản hồi tồn kho đúng với dữ liệu lượt đó. Không đặt stub cho mọi SKU vào `@BeforeEach`, vì phần lớn sẽ không được dùng trong một invocation.

## 10. @Captor: Mockito thu đối số, JUnit kiểm tra nội dung

Mockito cung cấp `ArgumentCaptor` để lấy đối số mà SUT truyền cho mock. JUnit cung cấp assertion để kiểm tra dữ liệu đã bắt được.

Ví dụ bổ sung vào class `ReservationServiceTest`:

```java
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;

@Captor
ArgumentCaptor<ReservationReceipt> receiptCaptor;

@Test
void publishSuKienChuaDuThongTinNghiepVu() {
    ReservationOrder order =
            new ReservationOrder("ORD-30", "PEN", 4);
    when(inventory.reserve("PEN", 4)).thenReturn(true);

    sut.reserve(order);

    // Mockito thu lại đối số được SUT tạo.
    verify(publisher).publish(receiptCaptor.capture());

    ReservationReceipt sent = receiptCaptor.getValue();

    // JUnit kiểm tra các trường dữ liệu.
    assertEquals("ORD-30", sent.orderId());
    assertEquals("PEN", sent.sku());
    assertEquals(4, sent.quantity());
}
```

Đây là phần bổ sung trong class đã có `@ExtendWith(MockitoExtension.class)`, các import ở mục 5 và `@Captor` được extension khởi tạo. Có thể dùng `ArgumentCaptor.forClass(ReservationReceipt.class)` để tự tạo captor trong test nếu không cần annotation.

**Không lạm dụng captor:** vì `ReservationReceipt` là record có `equals` theo giá trị, `verify(publisher).publish(new ReservationReceipt(...))` thường gọn và đủ chính xác. Captor thích hợp khi đối số phức tạp hoặc test cần kiểm tra một vài trường không thể so sánh dễ dàng.

**Mockito chỉ thu dữ liệu**; `assertEquals` do JUnit thực hiện. Đây là một ví dụ trực quan về việc hai thư viện hỗ trợ nhau mà không trùng trách nhiệm.

## 11. assertThrows khác thenThrow, doThrow và verify

Tên các API liên quan lỗi có thể khiến người học nhầm:

- **JUnit `assertThrows`:** chạy một đoạn code và kiểm tra xem nó **thực sự ném ngoại lệ kỳ vọng** hay không.
- **Mockito `when(...).thenThrow(...)`:** cấu hình cho mock **ném ngoại lệ khi method có return được gọi**.
- **Mockito `doThrow(...).when(mock).voidMethod(...)`:** cấu hình ngoại lệ cho method `void` (hoặc dùng trong một số trường hợp đặc biệt).
- **Mockito `verify`:** kiểm tra interaction; không tự chứng minh một exception đã được ném.

Ví dụ service gọi tồn kho xong, publisher thất bại:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;

@Test
void publisherNemLoiThiServiceKhongGiaThanhCong() {
    ReservationOrder order =
            new ReservationOrder("ORD-40", "PEN", 1);

    when(inventory.reserve("PEN", 1)).thenReturn(true);
    doThrow(new IllegalStateException("Queue unavailable"))
            .when(publisher)
            .publish(any(ReservationReceipt.class));

    IllegalStateException error =
            assertThrows(IllegalStateException.class,
                    () -> sut.reserve(order));
    assertEquals("Queue unavailable", error.getMessage());
}
```

Ở đây:

1. **Mockito** chuẩn bị điều kiện “inventory giữ được hàng”, “publisher ném lỗi”.
2. **SUT thật** thực hiện chuỗi hành vi.
3. **JUnit** xác minh ngoại lệ đã xảy ra và có thông điệp mong đợi.

Đối với nhánh service có kiểm soát, việc thêm `verify(publisher).publish(...)` chỉ đáng làm nếu tương tác đó thuộc contract và chưa được assertion khác bảo vệ. Đừng verify thêm mỗi lời gọi nội bộ chỉ vì đã dùng Mockito.

## 12. Strictness của Mockito không phải assertion của JUnit

MockitoExtension có thể áp dụng `Strictness.STRICT_STUBS`, phát hiện một số loại lỗi thiết lập test. Có thể khai báo rõ khi cần:

```java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictTest {
    // ...
}
```

Hai trường hợp phổ biến:

| Mockito báo | Điều cần nghĩ tới | Cách xử lý đầu tiên |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Có stub không được sử dụng trong test, thường do setup chung hoặc nhánh không chạy | Xóa stub thừa hoặc chuyển vào test cần dùng; không bật `lenient` đại trà. |
| `PotentialStubbingProblem` | Lời gọi thực tế có thể khác đối số so với stub ở một số tình huống strictness phát hiện | Kiểm tra đầu vào, matcher, mock instance và logic SUT; không tăng độ rộng matcher chỉ để test xanh. |

JUnit nhận lỗi từ extension và báo test thất bại. Tuy nhiên, test **không được xem là đúng nghiệp vụ** chỉ vì strictness không báo lỗi. Mockito chỉ biết được những interaction/stub nó quan sát, không thể tự suy ra giá tiền, mã đơn hoặc side effect nào là hợp đồng sản phẩm.

**Lenient** khi cần cho một stub có thể viết:

```java
lenient().when(settings.endpointFor("EMAIL"))
         .thenReturn("https://example.test");
```

Đoạn trên chỉ là ví dụ cấu hình với mock `settings` của một test khác. Nếu dùng, ghi rõ vì sao một nhánh hợp lệ không sử dụng stub và khi nào có thể bỏ ngoại lệ. Không dùng `lenient` để che lỗi do SUT gọi nhầm dependency hoặc do test thiếu assertion.

## 13. Vòng đời nâng cao: timeout, test bất đồng bộ và scoped mock

JUnit và Mockito đều có API liên quan thời gian, nhưng **chúng không cùng một mục đích**.

| Khả năng | Ai cung cấp? | Nó đo/kiểm tra điều gì? |
| --- | --- | --- |
| `@Timeout` | **JUnit Jupiter** | Giới hạn thời gian thực thi của test hoặc lifecycle method theo cấu hình. |
| `assertTimeout(Duration, executable)` | **JUnit Jupiter** | Khẳng định đoạn code hoàn tất trong một khoảng thời gian; bản thường chạy trong cùng thread. |
| `assertTimeoutPreemptively(...)` | **JUnit Jupiter** | Thực thi code trên thread khác để có thể ngắt theo timeout, cần thận trọng với transaction/thread-local. |
| `verify(mock, timeout(ms)).method(...)` | **Mockito** | Chờ một interaction khớp trên mock xuất hiện trong khoảng thời gian được chỉ định. |

Không nên thay `assertTimeout` bằng `verify(timeout(...))`: phương thức thứ nhất quan sát **thời gian đoạn code**, phương thức thứ hai quan sát **lời gọi trên một mock**.

Đối với test có `MockedStatic` hoặc `MockedConstruction`, nhớ rằng các scope này chịu giới hạn theo thread trong Mockito. Nếu JUnit dùng `assertTimeoutPreemptively`, code được thực thi có thể chạy trên thread khác và **không nằm trong scope mock đã mở trên thread ban đầu**.

Với unit test đồng bộ nhanh, không thêm timeout hoặc `Thread.sleep` theo thói quen. Với xử lý bất đồng bộ, nên có cách chờ/kích hoạt deterministic và chỉ verify thứ tự/số lần khi contract thật sự bảo đảm.

### Test động và @Nested

JUnit Jupiter còn có `@Nested` và `@TestFactory` (dynamic tests). Đó là **cách JUnit tổ chức và sinh test**, không phải cách tạo mock. Nếu dùng dynamic tests, vòng đời callbacks có khác biệt so với những kỳ vọng về từng dynamic child; cần hiểu rõ vòng đời mock trước khi chia sẻ mutable fixture. Các test thông thường và parameterized tests thường dễ bảo trì hơn cho đa số kịch bản Mockito cơ bản.

## 14. Những nhầm lẫn hay gặp khi kết hợp JUnit và Mockito

| Triệu chứng | Nhầm lẫn / nguyên nhân | Cách sửa |
| --- | --- | --- |
| Field `@Mock` là `null` | Tưởng JUnit tự xử lý annotation Mockito; thiếu `MockitoExtension` hoặc `openMocks` | Dùng `@ExtendWith(MockitoExtension.class)` với JUnit Jupiter. |
| `@Test` không chạy hoặc extension không có tác dụng | Trộn import JUnit 4 với Jupiter, runner/engine chưa cấu hình | Dùng `org.junit.jupiter.api.Test` và JUnit Platform/Jupiter engine tương thích. |
| Test chỉ gọi `when(...).thenReturn(...)` nhưng được coi là đủ | Stubbing bị hiểu nhầm là assertion | Gọi SUT thật rồi assert/verify hành vi. |
| Test tạo `mock(ReservationService.class)` | Đã thay chính SUT bằng mock | Tạo SUT thật, chỉ mock collaborator bên ngoài. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal trong cùng một lời gọi Mockito | Dùng `eq(...)` cho các đối số còn lại hoặc dùng toàn bộ literal. |
| `NotAMockException` | Gọi `verify` trên object thật thay vì mock/spy | Assert output của object thật; verify dependency mock. |
| `Wanted but not invoked` | Mock được verify không nhận lời gọi mong đợi hoặc SUT dùng instance khác | Kiểm tra wiring, đối số và đường chạy của SUT. |
| `UnnecessaryStubbingException` sau một test validation | Stub đặt ở `@BeforeEach` nhưng nhánh validation không dùng | Đưa stub về đúng test; giữ strict stubs. |
| `PotentialStubbingProblem` | Lời gọi thực tế khác đối số stub trong một số cấu hình STRICT_STUBS | Xem lại contract và dữ liệu, không vội bật lenient. |
| `assertThrows` fail dù đã `thenThrow` | SUT không đi tới mock/stub tương ứng, sai đối số hoặc exception bị xử lý | Kiểm tra nhánh SUT, stubbing và ngoại lệ mong đợi. |
| `verifyNoMoreInteractions` làm test gãy sau refactor | Test khóa những tương tác nội bộ không thuộc contract | Chỉ verify side effect quan trọng; dùng assertion kết quả. |
| JUnit test chạy song song gây flakiness với mock chia sẻ | Chia sẻ mock mutable/test state giữa các lượt test | Dùng mock riêng cho mỗi test, không dùng static mutable mocks. |
| Test cố `verify` private helper | Mockito không phải công cụ kiểm chứng chi tiết private của SUT | Gọi public API và quan sát kết quả/collaborator bên ngoài. |
| `@InjectMocks` được coi là tự kiểm thử SUT | Annotation chỉ cố lắp ghép dependency, không tự chạy test hay assertion | Gọi method thật trong bước Act, kiểm tra behavior qua Then. |

### Lỗi tên gọi: test “Mockito” hay test “JUnit”?

Một test có `@Test` và `verify(...)` không cần chọn tên nào duy nhất: **JUnit** điều phối test, **Mockito** hỗ trợ double và interaction. Hãy mô tả test theo **nghiệp vụ** như `giuHangThanhCongThiTraVaPhatBienNhanDung`, thay vì đặt tên `testMockitoMock1` hoặc `testJUnitMethod`.

## 15. Thực hành củng cố

### Bài A — Phân loại API

Gán mỗi API vào một trong ba nhóm **JUnit Jupiter**, **Mockito Core**, **MockitoExtension tích hợp**:

```text
@Test
@BeforeEach
@ParameterizedTest
assertThrows(...)
assertAll(...)
@Mock
@Captor
when(...).thenReturn(...)
verify(...)
ArgumentCaptor.forClass(...)
@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
```

**Gợi ý:** `@ExtendWith` do JUnit cung cấp, còn đối tượng `MockitoExtension` và `@MockitoSettings` do gói tích hợp Mockito cung cấp.

### Bài B — Sửa test chưa có giá trị

Cho:

```java
@Test
void brokenTest() {
    InventoryGateway gateway = mock(InventoryGateway.class);
    when(gateway.reserve("PEN", 2)).thenReturn(true);
    assertTrue(gateway.reserve("PEN", 2));
}
```

Giải thích vì sao test này không bảo vệ logic của `ReservationService`. Sửa bằng cách tạo `ReservationService` thật, mock `InventoryGateway`/`ReservationPublisher`, gọi `reserve(order)`, assert `Optional.of(expected)` và verify publisher nhận đúng biên nhận.

### Bài C — Tách stubbing khỏi fixture chung

Chuyển một dòng `when(inventory.reserve("PEN", 2)).thenReturn(true)` từ `@BeforeEach` xuống chỉ test thành công. Kiểm tra tư duy: vì sao test đầu vào sai có thể bị `UnnecessaryStubbingException` nếu stub vẫn ở setup chung?

### Bài D — Viết parameterized test

Dùng `@ParameterizedTest` + `@ValueSource(strings = {"", " ", "   "})` để kiểm tra SKU rỗng hoặc toàn khoảng trắng. Mỗi invocation phải có `assertThrows(IllegalArgumentException.class, ...)` và `verifyNoInteractions(inventory, publisher)`. Giải thích vì sao JUnit phụ trách data source và Mockito phụ trách quan sát collaborator.

### Bài E — Phân biệt exception stub và assertion

Cấu hình publisher mock ném `IllegalStateException` khi `publish(...)`. Dùng `doThrow` vì `publish` trả `void`. Sau đó gọi SUT và dùng JUnit `assertThrows`. Giải thích vì sao `doThrow` **không tự chứng minh** SUT đã gọi publisher.

### Bài F — Captor hay so sánh trực tiếp?

Với `ReservationReceipt` là `record`, viết hai phiên bản kiểm tra việc publish:

1. `verify(publisher).publish(expected)`.
2. `verify(publisher).publish(captor.capture())` rồi dùng các `assertEquals` trên field.

Chọn phiên bản đơn giản hơn cho trường hợp record có `equals` đầy đủ; nêu một trường hợp object phức tạp khiến captor phù hợp hơn.

### Bài G — Chẩn đoán extension sai

Một test class có `@Mock` nhưng không có `@ExtendWith(MockitoExtension.class)` và không gọi `openMocks`. Dự đoán trạng thái field, mô tả nguyên nhân và sửa bằng annotation phù hợp. So sánh với cách sử dụng `mock(...)` trực tiếp trong từng test.

### Bài H — Chọn ranh giới verify vừa đủ

Một service gửi biên nhận thành công, nhưng sau refactor có thêm một lời gọi đọc số lượng tồn để ghi metric. Test cũ có `verifyNoMoreInteractions(inventory, publisher)` và fail. Đề xuất sửa test để vẫn chặn lỗi **phát sai biên nhận/không phát**, nhưng không khóa tương tác đọc metric nếu không thuộc contract.

## 16. Checklist trước khi kết thúc một test JUnit + Mockito

- [ ] Tôi hiểu **JUnit Jupiter chạy test và cung cấp assertions**, không tự tạo Mockito mock.
- [ ] Tôi hiểu **Mockito tạo double, stubbing, matcher, verify và captor**, không tự xác minh mọi kết quả nghiệp vụ.
- [ ] Tôi dùng đúng `org.junit.jupiter.api.Test` và `MockitoExtension` cho JUnit Jupiter khi dùng annotation Mockito.
- [ ] SUT là object thật; mock/fake/spy chỉ thay dependency phù hợp.
- [ ] Tôi chỉ stub những lời gọi cần cho kịch bản, tránh stubbing thừa ở `@BeforeEach`.
- [ ] Tôi gọi SUT trong bước Act và dùng JUnit assertion cho output, ngoại lệ hoặc trạng thái.
- [ ] Tôi dùng Mockito `verify` cho side effect mà contract thực sự yêu cầu.
- [ ] Tôi chọn matcher đủ chặt, không dùng `any()` để che lỗi truyền sai dữ liệu.
- [ ] Tôi dùng `ArgumentCaptor` khi thực sự cần quan sát object được SUT tạo.
- [ ] Tôi không nhầm `assertThrows` với `thenThrow`/`doThrow`.
- [ ] Tôi không xem strict stubs pass là bằng chứng test bảo vệ đủ nghiệp vụ.
- [ ] Tôi không chia sẻ mutable mock xuyên nhiều test khi không có lý do và quản lý vòng đời rõ.
- [ ] Tôi không trộn annotation JUnit 4 và Jupiter tùy tiện.
- [ ] Tôi không thêm verification của getter/helper nội bộ chỉ để tăng số lượng assertion.
- [ ] Nếu bỏ Mockito, logic thuần vẫn được test bằng JUnit; nếu thay implementation hợp lệ, test không gãy vì các lời gọi nội bộ đổi.

**Kết luận:** **JUnit Jupiter là bộ điều phối và bộ khẳng định kết quả test; Mockito là công cụ xây dựng và quan sát test double.** `MockitoExtension` kết nối chúng qua vòng đời và annotation của Jupiter. Trong một test hiệu quả, hãy dùng Mockito để kiểm soát phản hồi từ dependency, cho **SUT thật** chạy, dùng JUnit để kiểm tra kết quả và chỉ dùng Mockito verification cho tương tác có ý nghĩa. Cách phân chia trách nhiệm này giúp test diễn đạt đúng contract, dễ chẩn đoán và bền khi refactor.

