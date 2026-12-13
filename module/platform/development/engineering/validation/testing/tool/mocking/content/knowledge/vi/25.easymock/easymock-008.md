# Tích hợp EasyMock với JUnit và quản lý trạng thái test

## 1. Vì sao tích hợp test runner thôi là chưa đủ?

Trong dự án Java, **JUnit** tổ chức và thực thi bài kiểm thử, còn **EasyMock** tạo test double để cô lập các dependency như repository, API client hoặc cổng gửi thông báo. Khi hai công cụ được sử dụng cùng nhau, người viết test phải quản lý đồng thời **vòng đời JUnit** và **trạng thái của EasyMock mock**.

Khác với cách thường gặp ở Mockito, EasyMock sử dụng mô hình rõ ràng:

1. **Record:** khai báo những lời gọi được mong đợi và giá trị trả về.
2. **Replay:** chuyển mock sang chế độ tiếp nhận lời gọi thực tế từ service.
3. **Verify:** kiểm tra những lời gọi đã được kỳ vọng có thực sự xảy ra đúng số lần hay không.

~~~text
JUnit bắt đầu một bài test
          |
          v
@BeforeEach: tạo mock MỚI và service thật
          |
          v
RECORD: expect(...) / expectLastCall(...)
          |
          v
replay(mock1, mock2, ...)
          |
          v
REPLAY: gọi service thật và assert kết quả
          |
          v
verify(mock1, mock2, ...)
          |
          v
JUnit hoàn thành test và giải phóng fixture
~~~

Nếu quên `replay(...)`, gọi service khi mock còn ở chế độ record có thể bị hiểu là **đang khai báo thêm expectation**, thay vì thực thi hành vi đã dàn dựng. Nếu quên `verify(...)`, một lời gọi **được mong đợi nhưng chưa xảy ra** có thể không được báo cáo đầy đủ. Nếu dùng lại mock từ test trước mà không thiết lập lại, test có thể phụ thuộc vào trạng thái hoặc số lần gọi còn sót.

Trong chương **EasyMock** của module thực hành **test double, Mockito và kiểm thử Java**, bài này tập trung vào cách kết hợp EasyMock với JUnit Jupiter, quản lý fixture theo từng test, xử lý ngoại lệ, chọn giữa mock thường/nice/strict, dùng `EasyMockSupport` và xác minh tương tác **vừa đủ để bảo vệ hợp đồng nghiệp vụ**.

Sau bài học, bạn sẽ tự viết được unit test JUnit 5 dùng EasyMock mà không cần khởi động Spring hoặc hệ thống ngoài, giải thích được khi nào mock ở trạng thái record/replay và biết tránh những bài test dễ vỡ khi refactor.

## 2. Ba trạng thái quan trọng: record, replay, reset

Giả sử một service gửi yêu cầu giữ hàng qua `InventoryGateway`. Ta cần chuẩn bị cho gateway trả số lượng có sẵn:

~~~java
InventoryGateway inventory =
    EasyMock.createMock(InventoryGateway.class);

// RECORD: khai báo phương thức, đối số và kết quả mong đợi.
EasyMock.expect(inventory.available("SKU-1"))
    .andReturn(7);

// Chuyển sang REPLAY để code nghiệp vụ sử dụng mock.
EasyMock.replay(inventory);

// Act: service thật có thể gọi inventory.available("SKU-1").
int available = inventory.available("SKU-1");
assertEquals(7, available);

// Kiểm tra tất cả expectation bắt buộc đã được đáp ứng.
EasyMock.verify(inventory);
~~~

Trong đoạn trên, kiểu `InventoryGateway` được khai báo ở ví dụ hoàn chỉnh phần 4. Một expectation `andReturn(7)` mặc định yêu cầu **một lần gọi** phù hợp nếu không chỉ định số lần khác.

### Record không phải gọi thật đến dependency

~~~java
expect(inventory.available("SKU-1")).andReturn(7);
~~~

Ở chế độ record, EasyMock ghi nhận mẫu lời gọi `available("SKU-1")`. Nó không truy vấn kho thật. Sau `replay(inventory)`, lời gọi từ service mới được so khớp với expectation đã ghi.

### `verify` không biến mock về trạng thái record

`verify(inventory)` kiểm tra kỳ vọng; nó **không phải** lệnh khởi tạo lại mock. Muốn dùng một mock cho kịch bản hoàn toàn mới, EasyMock có `reset(inventory)` để xóa cấu hình và lịch sử cũ rồi đưa mock về trạng thái record. Trong unit test bình thường, **tạo mock mới cho mỗi `@Test`** thường dễ hiểu hơn reset nhiều lần.

### Sơ đồ trạng thái

~~~text
createMock(...)
     |
     v
[ RECORD ] ---- expect(...) / expectLastCall(...)
     |
     | replay(...)
     v
[ REPLAY ] ---- service gọi các method trên mock
     |
     | verify(...)
     v
[ Đã kiểm chứng kỳ vọng ]
     |
     | reset(...) nếu thực sự cần tái sử dụng
     v
[ RECORD với cấu hình/lịch sử mới ]
~~~

Việc gọi `verify` không bảo đảm business operation đã commit vào database hay gửi email thật; nó chỉ xác nhận **tương tác với test double** theo các expectation đã thiết lập.

## 3. EasyMock và Mockito khác nhau ở quy trình test

| Khía cạnh | EasyMock | Mockito |
| --- | --- | --- |
| Tạo mock | `createMock(Port.class)`. | `mock(Port.class)` hoặc `@Mock`. |
| Khai báo giá trị trả về | `expect(port.read(id)).andReturn(value)`. | `when(port.read(id)).thenReturn(value)`. |
| Khai báo lời gọi `void` | Gọi method trong record, tiếp theo `expectLastCall()` nếu cần cấu hình số lần/lỗi. | Thường `verify(...)` ở phần Assert; khi stub dùng `doThrow/doAnswer`. |
| Bước trước khi Act | **Phải gọi `replay(...)`** trên các mock cần dùng. | Không có bước replay tương đương trong luồng sử dụng thông thường. |
| Xác minh expectation | `verify(...)` cuối kịch bản. | `verify(mock).method(...)` theo hành vi cần bảo vệ. |
| Lời gọi không mong đợi trên mock thường | Thường gây lỗi khi xảy ra. | Mặc định nhận lời gọi và trả giá trị mặc định, trừ khi test chủ động verify chặt hơn. |
| Thứ tự | `createStrictMock(...)` khi cần ép thứ tự trên mock đó. | `InOrder` khi yêu cầu nghiệp vụ có ràng buộc thứ tự. |
| Lifecycle mỗi test | Dùng JUnit `@BeforeEach` hoặc tiện ích EasyMock riêng. | Thường dùng `MockitoExtension` và `@Mock`. |

**Không trộn hai mô hình một cách vô thức.** `org.mockito.Mock` được xử lý bởi MockitoExtension, không phải annotation tạo EasyMock mock. Tương tự, `EasyMock.replay(...)` không cần thiết và không phù hợp cho một Mockito mock thông thường.

Nếu dự án đang dùng EasyMock, nên giữ test nhất quán theo mô hình record–replay–verify. Không cần đổi thư viện chỉ để có cú pháp giống Mockito nếu bộ test hiện tại đang rõ ràng và kiểm tra đúng hợp đồng.

## 4. Ví dụ hoàn chỉnh: JUnit Jupiter quản lý EasyMock theo từng test

Ta kiểm thử nghiệp vụ **giữ hàng trong kho**. `ReservationService` là đối tượng thật, còn hai dependency là test double:

- `InventoryGateway`: cung cấp số lượng tồn và ghi nhận việc giảm tồn.
- `ReservationEvents`: phát sự kiện khi giữ hàng thành công.

Hợp đồng:

1. SKU rỗng hoặc số lượng không dương → ném `IllegalArgumentException`, không gọi phụ thuộc.
2. Không đủ tồn → trả `false`, không giảm tồn, không phát sự kiện.
3. Đủ tồn → giảm đúng số lượng, phát sự kiện giữ hàng và trả `true`.
4. Gateway ném lỗi khi đọc tồn → không giảm tồn hoặc phát sự kiện.
5. Gateway ném lỗi lúc giảm tồn → không phát sự kiện thành công.

Đây là một service phối hợp các cổng bên ngoài. **EasyMock chỉ kiểm tra những lời gọi service gửi tới cổng**, không chứng minh database đã commit hay message broker thật đã nhận sự kiện. Những phần đó cần integration/contract test phù hợp.

### 4.1. Dependency Maven

Với Java 17 và JUnit Jupiter, một cấu hình Maven minh họa:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.easymock</groupId>
        <artifactId>easymock</artifactId>
        <version>5.4.0</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các phiên bản được ghim **cho mục đích minh họa**, không phải khẳng định phiên bản mới nhất. Dự án cần cấu hình JUnit Platform/Surefire phù hợp. Ví dụ sau **không yêu cầu extension đặc biệt của EasyMock**: JUnit Jupiter gọi `@BeforeEach`, còn mỗi test tự `replay` và `verify` tường minh.

### 4.2. File test tự chứa

Tạo `src/test/java/demo/EasyMockJUnitLifecycleTest.java`:

~~~java
package demo;

import org.easymock.Capture;
import org.easymock.EasyMockSupport;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.*;
import static org.junit.jupiter.api.Assertions.*;

class EasyMockJUnitLifecycleTest {

    interface InventoryGateway {
        int available(String sku);
        void decrement(String sku, int quantity);
    }

    interface ReservationEvents {
        void reserved(String sku, int quantity);
    }

    static final class ReservationService {
        private final InventoryGateway inventory;
        private final ReservationEvents events;

        ReservationService(
                InventoryGateway inventory,
                ReservationEvents events) {
            this.inventory = inventory;
            this.events = events;
        }

        boolean reserve(String sku, int quantity) {
            if (sku == null || sku.isBlank() || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Yêu cầu giữ hàng không hợp lệ");
            }

            int available = inventory.available(sku);
            if (available < quantity) {
                return false;
            }

            inventory.decrement(sku, quantity);
            events.reserved(sku, quantity);
            return true;
        }
    }

    private InventoryGateway inventory;
    private ReservationEvents events;
    private ReservationService service;

    @BeforeEach
    void createFreshFixture() {
        // Mỗi test nhận hai mock MỚI ở trạng thái RECORD.
        inventory = createMock(InventoryGateway.class);
        events = createMock(ReservationEvents.class);
        service = new ReservationService(inventory, events);
    }

    @Test
    void successfulReservationMeetsAllExpectations() {
        // RECORD
        expect(inventory.available("SKU-1")).andReturn(7);
        inventory.decrement("SKU-1", 2);
        expectLastCall().once();
        events.reserved("SKU-1", 2);
        expectLastCall().once();

        // REPLAY trước khi gọi service.
        replay(inventory, events);

        // ACT + ASSERT
        assertTrue(service.reserve("SKU-1", 2));

        // VERIFY các lời gọi bắt buộc đã xảy ra.
        verify(inventory, events);
    }

    @Test
    void insufficientStockDoesNotUpdateOrPublish() {
        expect(inventory.available("SKU-2")).andReturn(1);

        // Không kỳ vọng decrement hay reserved.
        replay(inventory, events);

        assertFalse(service.reserve("SKU-2", 3));

        // Một lời gọi ngoài expectation trên mock thường
        // sẽ bị phát hiện; verify xác nhận expectation đủ.
        verify(inventory, events);
    }

    @Test
    void invalidRequestTouchesNoDependencies() {
        // Không có expectation nào cho hai mock.
        replay(inventory, events);

        assertThrows(IllegalArgumentException.class,
            () -> service.reserve(" ", 2));
        assertThrows(IllegalArgumentException.class,
            () -> service.reserve("SKU-3", 0));

        verify(inventory, events);
    }

    @Test
    void inventoryReadFailureStopsTheWorkflow() {
        IllegalStateException failure =
            new IllegalStateException("inventory offline");

        expect(inventory.available("SKU-4"))
            .andThrow(failure);
        replay(inventory, events);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-4", 1));

        assertSame(failure, actual);
        verify(inventory, events);
    }

    @Test
    void decrementFailureDoesNotPublishSuccess() {
        IllegalStateException failure =
            new IllegalStateException("decrement failed");

        expect(inventory.available("SKU-5"))
            .andReturn(5);
        inventory.decrement("SKU-5", 2);
        expectLastCall().andThrow(failure);
        // Không khai báo expectation gọi events.

        replay(inventory, events);

        IllegalStateException actual = assertThrows(
            IllegalStateException.class,
            () -> service.reserve("SKU-5", 2));

        assertSame(failure, actual);
        verify(inventory, events);
    }

    @Test
    void captureChecksTheEventPayload() {
        Capture<String> capturedSku = newCapture();

        expect(inventory.available("SKU-6"))
            .andReturn(4);
        inventory.decrement("SKU-6", 1);
        expectLastCall().once();

        // Khi đã dùng matcher capture, tham số còn lại
        // trong cùng lời gọi cũng dùng matcher eq(...).
        events.reserved(capture(capturedSku), eq(1));
        expectLastCall().once();

        replay(inventory, events);

        assertTrue(service.reserve("SKU-6", 1));
        verify(inventory, events);
        assertEquals("SKU-6", capturedSku.getValue());
    }

    @Test
    void resetStartsANewExplicitRecordReplayCycle() {
        // Giai đoạn 1: đủ tồn và giữ hàng.
        expect(inventory.available("SKU-7"))
            .andReturn(3);
        inventory.decrement("SKU-7", 2);
        expectLastCall().once();
        events.reserved("SKU-7", 2);
        expectLastCall().once();

        replay(inventory, events);
        assertTrue(service.reserve("SKU-7", 2));
        verify(inventory, events);

        // RESET xóa kỳ vọng/lịch sử cũ, về RECORD.
        reset(inventory, events);

        // Giai đoạn 2: không đủ tồn.
        expect(inventory.available("SKU-7"))
            .andReturn(0);
        replay(inventory, events);

        assertFalse(service.reserve("SKU-7", 2));
        verify(inventory, events);
    }

    @Test
    void supportGroupsMocksForReplayAndVerify() {
        // Mỗi test tự tạo EasyMockSupport riêng.
        EasyMockSupport support = new EasyMockSupport();
        InventoryGateway localInventory =
            support.createMock(InventoryGateway.class);
        ReservationEvents localEvents =
            support.createMock(ReservationEvents.class);
        ReservationService localService =
            new ReservationService(localInventory, localEvents);

        expect(localInventory.available("SKU-8"))
            .andReturn(2);
        localInventory.decrement("SKU-8", 1);
        expectLastCall().once();
        localEvents.reserved("SKU-8", 1);
        expectLastCall().once();

        support.replayAll();
        assertTrue(localService.reserve("SKU-8", 1));
        support.verifyAll();
    }

    @Test
    void strictMockChecksOrderWithinThatMock() {
        InventoryGateway orderedInventory =
            createStrictMock(InventoryGateway.class);
        ReservationEvents localEvents =
            createMock(ReservationEvents.class);
        ReservationService localService =
            new ReservationService(orderedInventory, localEvents);

        expect(orderedInventory.available("SKU-9"))
            .andReturn(2);
        orderedInventory.decrement("SKU-9", 1);
        expectLastCall().once();
        localEvents.reserved("SKU-9", 1);
        expectLastCall().once();

        replay(orderedInventory, localEvents);

        assertTrue(localService.reserve("SKU-9", 1));
        verify(orderedInventory, localEvents);

        // strictMock áp đặt thứ tự kỳ vọng trên inventory;
        // không tự áp đặt thứ tự xuyên hai mock khác nhau.
    }
}
~~~

Trong file có **chín test độc lập**. Mỗi phương thức test dùng fixture mới từ `@BeforeEach`, còn `reset` xuất hiện trong **một test chuyên minh họa vòng đời**, không phải kỹ thuật được khuyến nghị để chia sẻ mock giữa các test.

Chạy bằng Maven có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=EasyMockJUnitLifecycleTest test
~~~

Kết quả **dự kiến** với ví dụ và môi trường tương thích là **9 tests, 0 failures, 0 errors**. Đây là kết quả suy luận từ mã minh họa, không phải tuyên bố đã thực thi Maven/Gradle trong workspace.

## 5. Hiểu sâu `@BeforeEach` và vòng đời per-test

JUnit Jupiter mặc định dùng lifecycle **`PER_METHOD`**: mỗi phương thức `@Test` có một lượt tạo test instance và được chạy với các bước setup tương ứng. Trong ví dụ:

~~~java
@BeforeEach
void createFreshFixture() {
    inventory = createMock(InventoryGateway.class);
    events = createMock(ReservationEvents.class);
    service = new ReservationService(inventory, events);
}
~~~

`@BeforeEach` chỉ tạo dependency giả và service thật. **Nó không ghi expectation dùng chung**, bởi mỗi nhánh nghiệp vụ có nhu cầu khác nhau:

- Test đủ tồn cần `available`, `decrement` và `reserved`.
- Test thiếu tồn chỉ cần `available`.
- Test input sai không cần tương tác nào.
- Test lỗi đọc tồn cần `available` ném exception.

Nếu đưa mọi expectation vào `@BeforeEach`, các test không đi qua một số nhánh có thể thất bại khi `verify` vì **lời gọi được kỳ vọng nhưng không xảy ra**. Đây là điều hữu ích nếu expectation thuộc hợp đồng, nhưng là setup thừa nếu expectation chỉ dùng cho test khác.

### Không dùng `@BeforeAll` để chia sẻ mock có trạng thái

Mẫu có rủi ro:

~~~java
// KHÔNG NÊN dùng chung một mock có history cho nhiều test:
static final InventoryGateway SHARED_INVENTORY =
    createMock(InventoryGateway.class);
~~~

Nếu test A đã `replay` mock này, test B không thể coi nó đang ở trạng thái record mới. Nếu các test chạy song song, việc ghi expectation, reset và verify trên cùng mock còn dễ gây xung đột.

**Tốt hơn:** tạo mock mới tại `@BeforeEach` hoặc bên trong từng test, rồi để JUnit kết thúc test với fixture tách biệt.

### Với `@Nested` và `@ParameterizedTest`

`@Nested` hữu ích nếu muốn nhóm các trường hợp “dữ liệu hợp lệ”, “thiếu tồn”, “dependency lỗi”; `@BeforeEach` lớp ngoài chạy trước các test con. Hãy giữ phần setup lớp ngoài nhẹ và đặt expectation vào đúng test hoặc ngữ cảnh thực sự dùng.

`@ParameterizedTest` phù hợp với nhiều đầu vào validation. Với mỗi lượt tham số, vẫn cần gọi `replay` và `verify` trên các mock tương ứng nếu sử dụng EasyMock thủ công.

## 6. `@AfterEach` có nên tự động `verify` không?

JUnit Jupiter cho phép đặt kiểm chứng tại `@AfterEach`:

~~~java
class ExampleWithTeardown {
    InventoryGateway inventory;

    @BeforeEach
    void setUp() {
        inventory = createMock(InventoryGateway.class);
    }

    @AfterEach
    void checkExpectations() {
        verify(inventory);
    }

    @Test
    void example() {
        expect(inventory.available("SKU-X"))
            .andReturn(1);
        replay(inventory);
        assertEquals(1, inventory.available("SKU-X"));
    }
}
~~~

Đoạn trên minh họa cấu trúc của một lớp test và cần các import JUnit Jupiter/EasyMock tương ứng. **Nó không phải mẫu bắt buộc.**

Ưu điểm: giảm nguy cơ quên `verify` ở cuối một test có nhiều expectation.

Nhược điểm:

- Nếu test thất bại **trước khi gọi `replay`**, `@AfterEach` vẫn chạy và phép `verify` có thể tạo thêm lỗi hoặc che thông tin gốc.
- Nếu một test kiểm tra việc replay hoặc reset như một phần nội dung, việc verify tự động có thể không phù hợp với trạng thái mock lúc teardown.
- Nếu một test cần nhiều mock hoặc nhiều giai đoạn, phải quản lý tất cả đúng cách.

**Khuyến nghị trong bài nhập môn thực hành:** viết `verify(inventory, events)` tường minh tại cuối từng kịch bản. Nếu nhóm muốn chuẩn hóa auto-verify, cần một cơ chế lifecycle rõ ràng và xử lý tình huống setup/Act thất bại, không chỉ đặt `verify` vào `@AfterEach` một cách máy móc.

**Phân biệt exception:** test mong đợi service ném lỗi bằng `assertThrows(...)` vẫn cần `verify(...)` nếu đã khai báo expectation. Ví dụ, khi `available(...)` ném lỗi, sự kiện không được gửi; việc verify mock thường trống của `events` giúp phát hiện một lời gọi ngoài kỳ vọng.

## 7. `EasyMockSupport`: quản lý nhóm mock thay vì liệt kê thủ công

Khi service có nhiều dependency, gọi:

~~~java
replay(repository, gateway, audit, clock);
// ... Act + Assert ...
verify(repository, gateway, audit, clock);
~~~

có thể dài và dễ bỏ sót một mock.

`org.easymock.EasyMockSupport` giúp quản lý **các mock được tạo thông qua instance support đó**:

~~~java
EasyMockSupport support = new EasyMockSupport();

InventoryGateway inventory =
    support.createMock(InventoryGateway.class);
ReservationEvents events =
    support.createMock(ReservationEvents.class);

// RECORD expectation trên các mock đã tạo.
expect(inventory.available("SKU-1")).andReturn(0);

support.replayAll();

ReservationService service =
    new ReservationService(inventory, events);
assertFalse(service.reserve("SKU-1", 1));

support.verifyAll();
~~~

Trong một test dùng `EasyMockSupport`, hãy:

1. Tạo một support object mới theo **vòng đời test**.
2. Tạo các mock cần quản lý bằng `support.createMock(...)`, hoặc dùng một lớp test kế thừa `EasyMockSupport` nếu thật sự có lý do.
3. Ghi expectation cho từng mock.
4. Gọi `replayAll()` trước Act.
5. Gọi `verifyAll()` sau assertion.

**Không giả định** `support.replayAll()` sẽ quản lý một mock tạo bên ngoài support bằng `EasyMock.createMock(...)`. Nếu có cả hai nguồn tạo mock, phải chú ý gọi replay/verify cho đúng instance.

### `resetAll()` cũng không thay thế fixture độc lập

`EasyMockSupport` có thể giúp reset các mock được quản lý khi muốn tái dùng trong một kịch bản nhiều giai đoạn. Nhưng lạm dụng reset giữa nhiều test sẽ khiến lịch sử tương tác phụ thuộc thứ tự test. **Mặc định: mỗi test dùng mock/support mới**.

## 8. Chọn mock thường, nice mock và strict mock

EasyMock có các chế độ tạo mock với tính chất khác nhau.

| Loại | Tạo bằng | Lời gọi không mong đợi | Thứ tự expectation |
| --- | --- | --- | --- |
| **Default mock** | `createMock(Port.class)` | Thường thất bại khi gặp invocation ngoài expectation. | Không bắt buộc đúng thứ tự ở chế độ mặc định. |
| **Nice mock** | `createNiceMock(Port.class)` | Chấp nhận thêm lời gọi, thường trả giá trị mặc định phù hợp. | Không bắt buộc thứ tự. |
| **Strict mock** | `createStrictMock(Port.class)` | Thất bại với invocation ngoài expectation. | Bắt buộc đúng thứ tự trên chính mock đó. |

### Default mock thường phù hợp cho unit test

Khi service gọi thêm một method ngoài hợp đồng test, default mock có thể phát hiện ngay. Nhưng cũng cần tránh kỳ vọng quá nhiều chi tiết nội bộ: nếu refactor thay một lần đọc bằng hai lời gọi không ảnh hưởng hợp đồng, test mock có thể trở nên giòn.

### Nice mock: dễ che thiếu kiểm chứng

~~~java
ReservationEvents events =
    createNiceMock(ReservationEvents.class);

// Nếu không ghi expectation reserved(...), nice mock
// vẫn có thể chấp nhận lời gọi, khiến test bỏ sót
// phần hợp đồng phải phát sự kiện.
~~~

Nice mock có thể hữu ích với collaborator không thuộc trọng tâm bài test, nhưng cần quyết định rõ **những tác động nào phải/không được xảy ra**. Không dùng nice mock chỉ để làm im các lỗi unexpected call mà chưa hiểu nguyên nhân.

### Strict mock: áp đặt thứ tự có chủ đích

~~~java
InventoryGateway ordered =
    createStrictMock(InventoryGateway.class);

expect(ordered.available("SKU-9")).andReturn(2);
ordered.decrement("SKU-9", 1);
expectLastCall().once();

replay(ordered);
assertEquals(2, ordered.available("SKU-9"));
ordered.decrement("SKU-9", 1);
verify(ordered);
~~~

Ở đây thứ tự là **available trước decrement**. Nhưng strict mock chỉ áp đặt thứ tự trên **mock được tạo strict**; không nên kết luận nó tự kiểm tra thứ tự giữa mọi mock khác nhau hoặc mọi thread.

Trong nghiệp vụ cần xử lý theo thứ tự giữa nhiều collaborator, hãy xác định rõ ràng ranh giới và cơ chế thực thi; không biến mọi test thành strict chỉ vì muốn “chắc hơn”.

## 9. Ghi expectation cho phương thức `void` và lỗi

Với phương thức có giá trị trả về:

~~~java
expect(inventory.available("SKU-1"))
    .andReturn(7);
~~~

Với phương thức `void`, ghi trực tiếp lời gọi khi mock còn ở chế độ record rồi dùng `expectLastCall()` nếu cần:

~~~java
inventory.decrement("SKU-1", 2);
expectLastCall().once();
~~~

Để giả lập lỗi:

~~~java
inventory.decrement("SKU-1", 2);
expectLastCall().andThrow(
    new IllegalStateException("decrement failed"));
~~~

### Số lần gọi mặc định và cấu hình số lần

| Cú pháp | Ý định |
| --- | --- |
| `expect(port.read()).andReturn(value)` | Thông thường một lần gọi khớp. |
| `expect(port.read()).andReturn(value).times(2)` | Kỳ vọng đúng hai lần. |
| `expectLastCall().once()` | Một lần gọi `void` phù hợp. |
| `expectLastCall().times(2)` | Hai lần gọi `void` phù hợp. |
| `expect(port.read()).andReturn(value).anyTimes()` | Cho phép số lần rộng hơn; chỉ dùng khi số lần không thuộc hợp đồng. |

Tránh sử dụng `anyTimes()` để che một lỗi lặp gọi phụ thuộc làm tăng chi phí hoặc gửi thông báo trùng. Khi số lần gọi là yêu cầu nghiệp vụ, hãy để `verify` phát hiện thiếu hoặc thừa.

### Nhận diện lỗi trong ba giai đoạn

| Giai đoạn | Lỗi điển hình | Hướng chẩn đoán |
| --- | --- | --- |
| Record | Quên cấu hình kết quả cần thiết hoặc đặt expectation sai đối số. | Đọc lại dữ liệu Arrange, không đẩy stubbing quá rộng. |
| Replay | Service gọi method không được kỳ vọng hoặc sai đối số. | Kiểm tra nhánh nghiệp vụ và lời gọi thực tế. |
| Verify | Một expectation bắt buộc không được thực thi đủ số lần. | Kiểm tra vì sao service dừng sớm hoặc nhánh test không cần expectation đó. |

Thông báo lỗi chi tiết có thể phụ thuộc phiên bản EasyMock. Hãy đọc **phương thức, đối số, số lần mong đợi và số lần thực tế** thay vì phụ thuộc nguyên văn một chuỗi lỗi.

## 10. Argument matcher và capture theo hợp đồng

EasyMock hỗ trợ matcher như `eq(...)`, `anyObject(...)` và `capture(...)`. Nếu sử dụng matcher cho một đối số trong **cùng lời gọi mock**, các đối số còn lại cũng nên sử dụng matcher tương ứng.

Ví dụ trong test `captureChecksTheEventPayload`:

~~~java
Capture<String> capturedSku = newCapture();

events.reserved(capture(capturedSku), eq(1));
expectLastCall().once();

// Sau replay, service thực sự gọi reserved(...).
verify(events);
assertEquals("SKU-6", capturedSku.getValue());
~~~

Đây là đoạn rút gọn từ file test hoàn chỉnh. `Capture` lấy đối số thật đã đi qua mock, không tự tạo invocation. `getValue()` cần đọc sau khi Act và verification phù hợp, nếu không test có thể cố đọc dữ liệu chưa được capture.

**Khi nào cần capture?** Khi service tạo một event hoặc DTO phức tạp và test cần kiểm tra nhiều field. Nếu `equals(...)` đã rõ và giá trị cố định là hợp đồng, expectation trực tiếp như `events.reserved("SKU-1", 2)` thường đơn giản hơn.

Trong hệ sinh thái Mockito, vai trò tương tự thường được thực hiện bằng `ArgumentCaptor` và `verify(...)`. Không cần biến mọi test EasyMock thành test capture nếu kiểm tra trực tiếp đã đủ.

## 11. JUnit 4, JUnit 5 và việc khởi tạo mock tự động

### JUnit Jupiter (JUnit 5): một cách tích hợp rõ ràng

Toàn bộ ví dụ chính sử dụng:

~~~java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

@BeforeEach
void setUp() {
    inventory = createMock(InventoryGateway.class);
    events = createMock(ReservationEvents.class);
}
~~~

Lựa chọn này không phụ thuộc vào annotation injection của thư viện khác. Test tự kiểm soát chính xác mock nào được tạo, lúc nào `replay` và lúc nào `verify`.

**Không dùng `@ExtendWith(MockitoExtension.class)` để mong JUnit tự quản lý EasyMock mock.** MockitoExtension phục vụ mock do Mockito quản lý. Ngược lại, annotation `@Mock` của EasyMock trong một codebase cũ cần đúng runner/extension hỗ trợ; không phải cứ trùng tên `@Mock` là hai thư viện tương thích.

### JUnit 4: pattern cũ thường gặp

Trong các dự án JUnit 4, EasyMock có cách tích hợp với runner/rule và annotation tương ứng. Ví dụ phác thảo:

~~~java
import org.easymock.EasyMockRunner;
import org.easymock.Mock;
import org.junit.Test;
import org.junit.runner.RunWith;

@RunWith(EasyMockRunner.class)
public class LegacyInventoryTest {

    @Mock
    private InventoryGateway inventory;

    @Test
    public void readsStock() {
        EasyMock.expect(inventory.available("SKU-1"))
            .andReturn(2);
        EasyMock.replay(inventory);
        org.junit.Assert.assertEquals(
            2, inventory.available("SKU-1"));
        EasyMock.verify(inventory);
    }
}
~~~

Đây là **phác thảo mã JUnit 4**: cần định nghĩa/import `InventoryGateway` và `EasyMock` phù hợp. Không đưa nó nguyên trạng vào file JUnit 5 ở phần 4. Runner chịu trách nhiệm hỗ trợ khởi tạo các field mock annotated, nhưng không có nghĩa người viết được bỏ qua record–replay–verify trong mọi cách dùng.

Khi bảo trì codebase cũ, **đọc import** để xác định annotation `@Test` từ `org.junit.Test` hay `org.junit.jupiter.api.Test`, và `@Mock` từ EasyMock hay Mockito. Việc chuyển JUnit 4 → JUnit 5 không chỉ là đổi tên import nếu test đang phụ thuộc runner/rule.

### Có nên dùng `@TestSubject`?

Một số cách tích hợp EasyMock hỗ trợ annotation `@TestSubject` để gắn mock vào đối tượng đang kiểm thử. Đây là tiện ích giảm setup, nhưng khả năng injection và vòng đời phụ thuộc phiên bản/cấu hình của công cụ. Với service có constructor rõ ràng, việc viết:

~~~java
service = new ReservationService(inventory, events);
~~~

thường **dễ đọc và ít mơ hồ hơn**: test thấy ngay service thật nhận dependency nào.

## 12. Ngoại lệ và trạng thái test: không đánh đồng failure

Cần phân biệt ít nhất ba loại lỗi:

1. **Lỗi nghiệp vụ được mong đợi:** service ném `IllegalArgumentException` cho input sai hoặc trả `false` khi thiếu tồn. Test dùng `assertThrows`/`assertFalse` và vẫn `verify` các expectation đã khai báo.
2. **Lỗi từ dependency giả:** `andThrow(...)` làm gateway ném exception để test xem service phản ứng. Đây không phải giao dịch database thật thất bại.
3. **Lỗi từ EasyMock kiểm tra expectation:** một lời gọi ngoài kịch bản hoặc thiếu số lần gọi được kỳ vọng. Đây là tín hiệu test setup không khớp luồng chạy, có thể do test sai hoặc service sai.

Ví dụ:

~~~java
expect(inventory.available("SKU-4"))
    .andThrow(new IllegalStateException("offline"));

replay(inventory, events);
assertThrows(IllegalStateException.class,
    () -> service.reserve("SKU-4", 1));
verify(inventory, events);
~~~

`verify` ở cuối rất quan trọng: expectation đọc tồn ném lỗi đã được sử dụng, còn sự kiện không có expectation vì không được phép gửi.

### Đừng lạm dụng try/catch để “cho qua” lỗi verification

Nếu chỉ bắt `AssertionError` từ EasyMock rồi không kiểm tra gì, test có thể xanh dù service chưa thực hiện hành vi bắt buộc. Khi cần test **chính cơ chế báo lỗi** của EasyMock cho mục đích học, hãy đặt trong một test riêng có `assertThrows(...)` với phạm vi hẹp và không dùng làm khuôn mẫu cho unit test nghiệp vụ.

## 13. Chạy JUnit test song song và nguy cơ chia sẻ mock

Một mock EasyMock có **trạng thái record/replay và lịch sử expectation**. Nếu hai test cùng sử dụng một mock `static` hoặc field chia sẻ, test này có thể đang record trong khi test kia đã replay hoặc reset. Khi bật parallel test execution, rủi ro càng lớn.

~~~text
Test A                           Test B
------                           ------
expect(shared.available("A"))
                                 replay(shared)
serviceA.reserve(...)
                                 reset(shared)
verify(shared)   <-- trạng thái/lịch sử bị thay đổi
~~~

**Không nên chia sẻ một mock có thể bị stubbing/verify/reset đồng thời giữa các test.** Dùng fixture per-test và quản lý executor/callback do mỗi test tạo. Nếu một test có worker dùng mock, phải chờ worker hoàn tất **trước khi verify hoặc reset**.

Thứ tự kiểm thử đa luồng nên là:

~~~text
Tạo mock mới
  -> Record đầy đủ kỳ vọng
  -> replay(...)
  -> Khởi chạy worker
  -> Đợi Future.get(...) / CompletableFuture.allOf(...)
  -> Assert kết quả
  -> verify(...)
  -> Dọn executor
~~~

Lưu ý: mặc dù các dependency có thể được gọi từ worker, một `Answer` tự viết với state chia sẻ vẫn cần đồng bộ phù hợp. Mock không tự biến `ArrayList`, `HashMap` hoặc biến `int++` của test thành thread-safe.

**Không áp đặt thứ tự cho những lời gọi độc lập trong thread pool** trừ khi hợp đồng thực sự bảo đảm thứ tự đó. `createStrictMock(...)` trên một mock không tự tạo quan hệ happens-before giữa các tác vụ đồng thời.

## 14. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Gọi service trước `replay(...)` | Lời gọi diễn ra khi mock đang record, làm sai kịch bản. | Kết thúc Arrange và gọi replay tất cả mock trước Act. |
| Quên `verify(...)` | Có thể bỏ sót expectation bắt buộc chưa xảy ra. | Verify rõ ràng cuối kịch bản hoặc dùng lifecycle được thiết kế đúng. |
| Dùng `reset` để chia sẻ một mock cho mọi test | State và lịch sử dễ rò rỉ, test phụ thuộc thứ tự. | Tạo mock mới ở `@BeforeEach`. |
| Đặt mọi expectation ở `@BeforeEach` | Test validation không dùng expectation, gây lỗi verify. | Chỉ tạo fixture chung; record theo nhánh. |
| Tạo `EasyMockSupport` nhưng mock lại được tạo ở ngoài support | `replayAll/verifyAll` không bao phủ mock ấy. | Tạo mock qua đúng support hoặc quản lý riêng tường minh. |
| Dùng nice mock cho dependency quan trọng | Unexpected interaction có thể bị bỏ qua. | Default mock và expectation có nghĩa. |
| Dùng strict mock cho mọi tương tác | Test giòn theo thứ tự implementation. | Chỉ strict khi thứ tự trên mock là hợp đồng. |
| Gọi `expectLastCall` sai vị trí | Cấu hình không gắn đúng lời gọi `void` vừa record. | Gọi sát sau method cần cấu hình. |
| Nhầm EasyMock `@Mock` với Mockito `@Mock` | Mock không được khởi tạo/được quản lý sai lifecycle. | Đọc import và chọn một cơ chế tích hợp nhất quán. |
| Dùng `anyTimes()` để né lỗi gọi lặp | Có thể che bug gọi dependency quá nhiều lần. | Giữ số lần gọi cụ thể khi thuộc hợp đồng. |
| Dùng capture nhưng không replay/gọi/verify | `getValue()` chưa có dữ liệu hợp lệ để đọc. | Act đúng nhánh rồi verify trước khi đọc capture. |
| Coi `verify(inventory)` là bằng chứng database đã commit | Mock chỉ ghi nhận lời gọi giả lập. | Integration test cho transaction và persistence. |
| Verify trong khi worker đang chạy | Lịch sử invocation có thể chưa hoàn chỉnh. | Chờ future hoặc tín hiệu completion thích hợp. |

### Khi nào nên viết assertion thay vì thêm expectation?

EasyMock khuyến khích khai báo lời gọi được mong đợi trước khi chạy service. Tuy nhiên, không phải mọi method cần được xem là một phần hợp đồng. Nếu logic service có kết quả trả về quan trọng, hãy **assert kết quả**:

~~~java
assertTrue(service.reserve("SKU-1", 2));
~~~

Expectation cho `available`, `decrement`, `reserved` chỉ nên được giữ khi chúng bảo vệ tương tác với dependency có ý nghĩa. Không cần mock chính service hay kiểm tra mọi getter/helper để tăng số dòng verification.

## 15. Bài luyện tập

Sử dụng `EasyMockJUnitLifecycleTest` và thực hiện từng thử nghiệm độc lập:

1. **Quên replay có chủ ý:** bỏ `replay(inventory, events)` trong test thành công. Quan sát sự khác nhau giữa lời gọi trong trạng thái record và lời gọi thực tế ở replay. Khôi phục replay.
2. **Thiếu lời gọi mong đợi:** thêm expectation `events.reserved("SKU-1", 2)` vào một test thiếu tồn. Quan sát vì sao `verify` báo thiếu invocation rồi xóa expectation thừa.
3. **Sai đối số:** record `inventory.available("SKU-X")` nhưng gọi service với `"SKU-Y"`. Đọc lỗi và xác định vấn đề nằm ở dữ liệu test hay logic service.
4. **Thử `expectLastCall`:** cấu hình `inventory.decrement("SKU-1", 2)` với `times(2)` nhưng service chỉ gọi một lần. Giải thích vì sao test fail và điều chỉnh theo hợp đồng.
5. **Dùng `Capture`:** capture SKU truyền vào `events.reserved(...)`, assert đúng mã đơn và số lượng. So sánh với expectation dùng literal.
6. **Kiểm thử ngoại lệ:** cho `available(...)` ném lỗi, assert service dừng trước khi giảm tồn/phát sự kiện. Kết thúc bằng `verify(inventory, events)`.
7. **EasyMockSupport:** tạo cả inventory và events qua một support object, dùng `replayAll/verifyAll`. Thử tạo events bên ngoài support và giải thích vì sao cần quản lý riêng.
8. **Reset trong cùng một test:** sau một vòng record–replay–verify, reset rồi cấu hình vòng khác. So sánh với việc chia hai vòng thành hai test độc lập.
9. **Default/nice/strict:** tạo ba mock và mô tả sự khác biệt với lời gọi không có expectation. Chỉ dùng strict khi thứ tự bắt buộc có ý nghĩa.
10. **Tổ chức JUnit:** chuyển các test thành hai nhóm `@Nested` “dữ liệu hợp lệ” và “dữ liệu sai”; giữ `@BeforeEach` chỉ tạo mock/service.
11. **JUnit 4 → Jupiter:** xem một test dùng `@RunWith(EasyMockRunner.class)`. Lập kế hoạch chuyển sang `@BeforeEach` tạo mock thủ công, kiểm tra lại import `@Test` và vị trí replay/verify.
12. **Chạy song song:** phân tích nguy cơ nếu hai test dùng chung một `static InventoryGateway` mock; sửa lại để mỗi test có instance độc lập.

### Checklist trước khi kết luận một EasyMock + JUnit test đã đúng

- Đối tượng cần kiểm thử có chạy **logic thật** không, hay đang vô tình mock chính service?
- Mỗi `@Test` có mock mới và không bị phụ thuộc lịch sử test khác không?
- Đã record đúng method, đối số, số lần và kết quả/lỗi cần mô phỏng chưa?
- Đã gọi `replay(...)` hoặc `replayAll()` **trước** khi thực thi service chưa?
- Đã assert **kết quả nghiệp vụ** chứ không chỉ trông vào verification chưa?
- Đã `verify(...)` hoặc `verifyAll()` sau Act chưa?
- Có expectation dùng chung nhưng một số nhánh không dùng đến không?
- Nếu dùng `reset`, tại sao không thể tạo fixture mới thay thế?
- Nếu dùng nice/strict mock, lý do có gắn với hợp đồng không?
- Nếu có worker, đã chờ tác vụ kết thúc trước khi verify/reset chưa?
- Test có đang khẳng định quá mức về DB, HTTP hay event broker thật không?

**Tiêu chí hoàn thành:** người học tự tạo được một lớp JUnit Jupiter có `@BeforeEach` khởi tạo mock EasyMock mới, khai báo expectation cho method trả giá trị và `void`, chuyển sang replay, kiểm tra nhánh thành công và lỗi, kết thúc bằng verify; biết khi nào dùng `EasyMockSupport` và hiểu đúng vai trò của reset, strict/nice mock.

**Ghi nhớ:** tích hợp EasyMock với JUnit không chỉ là thêm dependency hoặc annotation. Hãy giữ quy trình **tạo fixture độc lập → record đúng kỳ vọng → replay trước khi Act → assert kết quả → verify sau khi hoàn thành**. Đừng chia sẻ mock có trạng thái giữa các test, đừng ép thứ tự không thuộc hợp đồng và đừng coi lời gọi trên mock là bằng chứng phụ thuộc thật đã thực hiện thành công.
