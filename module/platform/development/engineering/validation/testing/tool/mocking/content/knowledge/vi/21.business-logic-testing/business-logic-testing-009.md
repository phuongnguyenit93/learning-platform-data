# Giới hạn của unit test khi đánh giá tính nhất quán dữ liệu

## 1. Vấn đề: mock trả đúng chưa có nghĩa dữ liệu được lưu đúng

Trong unit test Java, Mockito giúp cô lập repository, database client, message broker hoặc HTTP gateway để kiểm tra logic của **service thật**. Test có thể cấu hình `when(repository.findById(...)).thenReturn(...)`, xác minh `save(...)` và kiểm tra dữ liệu trả về. Những phép kiểm tra này rất có giá trị, nhưng **không tự chứng minh tính nhất quán của dữ liệu trong hệ thống thực**.

Ví dụ, một nghiệp vụ chuyển tiền giữa hai tài khoản thực hiện:

~~~text
Đọc số dư A và B
       |
       v
Kiểm tra A đủ tiền
       |
       v
Lưu A đã trừ tiền ------> Lưu B đã cộng tiền
                                   |
                                   v
                              Ghi sự kiện
~~~

Giả sử unit test xác nhận cả hai lời gọi `repository.save(...)` đã xảy ra. Điều đó **không chứng minh** hai bản ghi đã được commit trong **cùng một transaction**, không chứng minh có rollback nếu lần lưu thứ hai thất bại, và không chứng minh hai request đồng thời sẽ không cùng tiêu số dư cũ.

Trong chương **Kiểm thử nghiệp vụ**, bài này chỉ ra rõ **unit test với test double có thể khẳng định điều gì và không thể khẳng định điều gì** khi đánh giá dữ liệu nhất quán. Từ đó, người học biết chọn giữa mock, stub, fake, spy, unit test, integration test và kiểm thử cạnh tranh, thay vì đặt quá nhiều niềm tin vào một bộ test xanh.

**Tóm lược ranh giới:** unit test kiểm tra quy tắc **nếu phụ thuộc trả kết quả X thì service phản ứng Y**; kiểm thử với hệ lưu trữ thật mới xác nhận giao dịch, ràng buộc, cơ chế khóa và khả năng tồn tại bền vững trong điều kiện thực.

## 2. Cần định nghĩa “nhất quán dữ liệu” trước khi viết test

Từ “nhất quán” có thể mô tả nhiều yêu cầu rất khác nhau. Không nên gộp tất cả thành một assertion về số dư.

| Yêu cầu | Ví dụ trong chuyển tiền | Unit test với mock chứng minh được gì? | Cần kiểm chứng thêm ở đâu? |
| --- | --- | --- | --- |
| **Bất biến nghiệp vụ** (*business invariant*) | Không cho chuyển số tiền không dương hoặc vượt số dư nhìn thấy. | Kiểm tra nhánh validation với đầu vào dàn dựng. | Test cạnh tranh nếu nhiều request cùng sử dụng một số dư. |
| **Tính nguyên tử** (*atomicity*) | Hoặc cả ghi nợ và ghi có thành công, hoặc không ghi nào được commit. | Kiểm tra service gọi API theo điều kiện đã cho, **không** chứng minh rollback. | Integration test với transaction manager và database thật. |
| **Nhất quán ràng buộc** (*consistency*) | Tổng tiền không tự tăng/giảm; khóa ngoại, unique constraint được giữ. | Kiểm tra phép tính/giá trị dự định gửi đi. | DB constraints, integration test, kiểm thử migration/schema. |
| **Tính cô lập** (*isolation*) | Hai giao dịch đồng thời không cập nhật dựa trên snapshot cũ sai cách. | Không mô phỏng được isolation level thực bằng mock đơn giản. | Concurrent integration test với DB, phiên giao dịch và lịch thực thi có kiểm soát. |
| **Tính bền vững** (*durability*) | Dữ liệu đã commit vẫn có sau khi kết nối hoặc tiến trình khởi động lại. | Không, mock không lưu dữ liệu bền vững. | Test persistence/khôi phục theo yêu cầu hệ thống. |
| **Nhất quán xuyên dịch vụ** | Sau commit dữ liệu, sự kiện được gửi và xử lý đúng. | Kiểm tra lời gọi đến publisher và logic retry giả lập. | Integration/contract test cho outbox, broker, consumer và cơ chế phục hồi. |

Trong mô hình ACID, *consistency* theo nghĩa database gắn với các **ràng buộc luôn đúng trước/sau giao dịch**; nó không thay thế việc định nghĩa bất biến nghiệp vụ. Một test chỉ đọc một số dư trên mock chưa chứng minh ràng buộc của các hàng liên quan.

### Đặt câu hỏi đúng

Trước khi chọn công cụ, hãy viết bất biến theo ngôn ngữ nghiệp vụ:

- Với một chuyển tiền thành công, tổng số dư của hai tài khoản phải được bảo toàn, nếu không có phí hoặc nghiệp vụ khác.
- Với chuyển tiền thất bại trước commit, không tài khoản nào có thay đổi bền vững do chuyển tiền đó.
- Không tài khoản nào được ghi số dư âm nếu hợp đồng cấm thấu chi.
- Hai lệnh chuyển tiền đồng thời không được vượt qua kiểm tra số dư bằng cách dùng cùng một phiên bản dữ liệu cũ.
- Một yêu cầu gửi lại không được tạo **hai** giao dịch nếu API cam kết idempotency.

Mỗi yêu cầu trên cần chiến lược kiểm chứng khác nhau. **Đừng dùng số lần gọi mock làm đại diện cho kết quả đã commit.**

## 3. Vì sao mock, stub và fake có giới hạn khác nhau?

| Test double | Cách hoạt động thường gặp | Điều dễ bị bỏ sót |
| --- | --- | --- |
| **Mock** | Mockito trả giá trị đã stub, ghi nhận lời gọi cho `verify`. | Không có transaction, constraint hay khóa database. |
| **Stub** | Cung cấp câu trả lời định trước cho dependency. | Câu trả lời không nhất thiết thay đổi sau một lời gọi `save`. |
| **Fake** | Một implementation đơn giản, thường lưu state trong bộ nhớ. | Dù state thay đổi thật trong fake, cơ chế isolation/rollback có thể **khác** DB production. |
| **Spy** | Chạy nhiều phương thức thật, chỉ thay một số hành vi. | Phương thức chưa stub có thể truy cập I/O thật; cũng không tự tạo transaction đúng. |

Ví dụ `when(repository.findById("A")).thenReturn(Optional.of(accountA))` được gọi hai lần sẽ có thể **trả cùng snapshot A ban đầu** cho cả hai lần. Mockito không tự trừ số dư chỉ vì trước đó service đã gọi `repository.save(updatedA)`.

Một fake in-memory có thể cải thiện tính nhất quán **trong mô hình đơn giản của chính fake**, nhưng nếu implementation fake sử dụng `HashMap` và không có lock, unique constraint, transaction hoặc rollback, việc test fake chạy xanh vẫn **không chứng minh** database thật an toàn.

**Thước đo lựa chọn:** dùng mock/stub để cô lập nhánh logic, fake khi cần trạng thái giả lập có ý nghĩa, và database/integration test khi câu hỏi liên quan đến **cơ chế lưu trữ thật**.

## 4. Ví dụ tự chứa: unit test service chuyển tiền

Ta có ba thành phần:

- `TransferService`: **đối tượng thật** thực thi validation, kiểm tra đủ tiền, tính số dư mới và yêu cầu ghi lại.
- `AccountRepository`: cổng đọc/lưu tài khoản, sẽ được mock trong unit test.
- `TransferEvents`: cổng ghi nhận sự kiện chuyển tiền, cũng được mock.

Để minh họa ranh giới, `TransferService` **không khai báo transaction manager** và không chứa code điều phối commit/rollback. Điều này giúp người học thấy chính xác việc `verify(save)` chứng minh được đến đâu; không được ngầm giả định hai lệnh `save` nằm trong một giao dịch.

### 4.1. Dependency kiểm thử

Ví dụ dùng **Java 17**, **JUnit Jupiter 5**, **Mockito 5**; dự án Maven có JUnit Platform/Surefire phù hợp có thể dùng:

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

Các phiên bản được ghim để minh họa, không hàm ý bản mới nhất. Code không cần Spring, JPA, broker hoặc database thực.

### 4.2. File test hoàn chỉnh

Tạo `src/test/java/demo/TransferConsistencyBoundaryTest.java`:

~~~java
package demo;

import java.util.List;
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
class TransferConsistencyBoundaryTest {

    record Account(String id, long balanceCents, long version) {}

    record TransferEvent(String from, String to, long amountCents) {}

    record TransferReceipt(String from, String to, long amountCents) {}

    interface AccountRepository {
        Optional<Account> findById(String id);
        Account save(Account account);
    }

    interface TransferEvents {
        void append(TransferEvent event);
    }

    static final class TransferService {
        private final AccountRepository accounts;
        private final TransferEvents events;

        TransferService(AccountRepository accounts, TransferEvents events) {
            this.accounts = accounts;
            this.events = events;
        }

        TransferReceipt transfer(
                String fromId, String toId, long amountCents) {

            if (fromId == null || fromId.isBlank()
                    || toId == null || toId.isBlank()
                    || fromId.equals(toId)
                    || amountCents <= 0L) {
                throw new IllegalArgumentException(
                    "Yêu cầu chuyển tiền không hợp lệ");
            }

            Account from = accounts.findById(fromId)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Không tìm thấy tài khoản nguồn"));
            Account to = accounts.findById(toId)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Không tìm thấy tài khoản đích"));

            if (from.balanceCents() < amountCents) {
                throw new IllegalStateException("Không đủ số dư");
            }

            Account debit = new Account(
                from.id(),
                Math.subtractExact(from.balanceCents(), amountCents),
                from.version());
            Account credit = new Account(
                to.id(),
                Math.addExact(to.balanceCents(), amountCents),
                to.version());

            // CHƯA CÓ ranh giới transaction trong ví dụ này.
            accounts.save(debit);
            accounts.save(credit);
            events.append(
                new TransferEvent(fromId, toId, amountCents));

            return new TransferReceipt(fromId, toId, amountCents);
        }
    }

    @Mock
    AccountRepository accounts;

    @Mock
    TransferEvents events;

    TransferService service;

    @BeforeEach
    void setUp() {
        // Không khai báo stub chung: từng kịch bản tự chuẩn bị.
        service = new TransferService(accounts, events);
    }

    @Test
    void validTransferRequestsTwoCorrectAccountUpdates() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));
        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, Account.class));

        TransferReceipt result =
            service.transfer("A", "B", 20_000L);

        assertEquals(
            new TransferReceipt("A", "B", 20_000L), result);

        Account expectedDebit = new Account("A", 80_000L, 1L);
        Account expectedCredit = new Account("B", 70_000L, 4L);

        ArgumentCaptor<Account> saved =
            ArgumentCaptor.forClass(Account.class);
        verify(accounts, times(2)).save(saved.capture());

        List<Account> requestedWrites = saved.getAllValues();
        assertEquals(2, requestedWrites.size());
        assertTrue(requestedWrites.contains(expectedDebit));
        assertTrue(requestedWrites.contains(expectedCredit));
        verify(events).append(
            new TransferEvent("A", "B", 20_000L));

        // Chỉ chứng minh service YÊU CẦU hai cập nhật đúng.
        // Không chứng minh database đã commit cả hai.
    }

    @Test
    void invalidAmountDoesNotAccessDependencies() {
        assertThrows(IllegalArgumentException.class,
            () -> service.transfer("A", "B", 0L));

        verifyNoInteractions(accounts, events);
    }

    @Test
    void insufficientBalanceDoesNotRequestWrites() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 10_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));

        assertThrows(IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));

        verify(accounts, never()).save(any(Account.class));
        verifyNoInteractions(events);
    }

    @Test
    void missingSourceDoesNotRequestWrites() {
        when(accounts.findById("UNKNOWN"))
            .thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
            () -> service.transfer("UNKNOWN", "B", 1_000L));

        verify(accounts, never()).save(any(Account.class));
        verifyNoInteractions(events);
    }

    @Test
    void secondSaveFailureShowsCallsNotDatabaseRollback() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));

        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation -> {
                Account input =
                    invocation.getArgument(0, Account.class);
                if ("B".equals(input.id())) {
                    throw new IllegalStateException("save B failed");
                }
                return input;
            });

        IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));
        assertEquals("save B failed", failure.getMessage());

        ArgumentCaptor<Account> requested =
            ArgumentCaptor.forClass(Account.class);
        verify(accounts, times(2)).save(requested.capture());
        assertEquals(
            List.of(new Account("A", 80_000L, 1L),
                    new Account("B", 70_000L, 4L)),
            requested.getAllValues());
        verifyNoInteractions(events);

        // Hai lời gọi có tồn tại; không có bằng chứng rằng
        // lần lưu A đã commit, rollback hay vẫn đang pending.
    }

    @Test
    void repeatedCallsWithStaleStubDoNotProveNoDoubleSpend() {
        // Repository mock luôn trả lại snapshot cũ cho mỗi lần đọc.
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 0L, 1L)));
        when(accounts.save(any(Account.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, Account.class));

        TransferReceipt first =
            service.transfer("A", "B", 80L);
        TransferReceipt second =
            service.transfer("A", "B", 80L);

        assertEquals(first, second);
        verify(accounts, times(4)).save(any(Account.class));
        verify(events, times(2)).append(
            new TransferEvent("A", "B", 80L));

        // Tổng đã "chuyển" theo hai kết quả là 160 > số dư 100,
        // vì stub không cập nhật dữ liệu sau lần chuyển thứ nhất.
        // Đây KHÔNG phải concurrency test.
    }

    @Test
    void eventFailureAfterRequestedWritesIsNotRollbackEvidence() {
        when(accounts.findById("A")).thenReturn(
            Optional.of(new Account("A", 100_000L, 1L)));
        when(accounts.findById("B")).thenReturn(
            Optional.of(new Account("B", 50_000L, 4L)));
        doThrow(new IllegalStateException("event store offline"))
            .when(events)
            .append(new TransferEvent("A", "B", 20_000L));

        assertThrows(IllegalStateException.class,
            () -> service.transfer("A", "B", 20_000L));

        verify(accounts, times(2)).save(any(Account.class));
        verify(events).append(
            new TransferEvent("A", "B", 20_000L));

        // Test không biết dữ liệu lưu đã commit hay rollback.
    }
}
~~~

Ví dụ gồm **bảy test độc lập**: thành công, input sai, thiếu tiền, không tìm thấy nguồn, lỗi ở lệnh lưu thứ hai, gọi lặp với dữ liệu cũ và lỗi sau các yêu cầu lưu khi ghi sự kiện. `@BeforeEach` chỉ tạo service; mỗi test cấu hình đúng các mock mà nhánh cần dùng, tránh stubbing thừa.

Chạy trong dự án Maven đã có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=TransferConsistencyBoundaryTest test
~~~

Kết quả **dự kiến** là `7 tests, 0 failures, 0 errors`, nếu ví dụ được đặt trong môi trường tương thích. Đây không phải tuyên bố đã chạy test thực tế.

## 5. Diễn giải đúng từng assertion trong ví dụ

### Test thành công chứng minh điều gì?

Ở `validTransferRequestsTwoCorrectAccountUpdates`, test tạo snapshot:

| Tài khoản | Trước lệnh | Yêu cầu ghi sau lệnh |
| --- | ---: | ---: |
| A | 100.000 xu | 80.000 xu |
| B | 50.000 xu | 70.000 xu |
| **Tổng** | **150.000 xu** | **150.000 xu** |

`ArgumentCaptor<Account>` lấy được chính dữ liệu service truyền vào `save(...)`. Các assertion bảo vệ **phép tính nghiệp vụ** và nội dung của yêu cầu ghi. Test cũng xác nhận sự kiện đúng đã được gửi đến cổng `TransferEvents`.

Nhưng `verify(accounts, times(2)).save(...)` chỉ chứng minh **mock nhận hai lời gọi**. Mockito không có ổ đĩa hay transaction log để chứng minh cả hai hàng đã commit, không có isolation level để phát hiện *lost update*, và không có cơ chế rollback.

### Test lưu thứ hai lỗi chứng minh điều gì?

Ở `secondSaveFailureShowsCallsNotDatabaseRollback`, lời gọi ghi nợ A nhận kết quả giả lập thành công, còn ghi có B ném exception. Test xác nhận service truyền exception ra ngoài và **chưa phát sự kiện**. Nó không thể assert “A đã rollback” hay “A đã commit” từ các lời gọi mock.

Điều đó phụ thuộc vào implementation thật:

- Nếu hai câu lệnh chạy trong **cùng database transaction** với chính sách rollback phù hợp, việc fail có thể dẫn tới rollback cả hai.
- Nếu mỗi `save` tự commit độc lập, A có thể đã giảm số dư trong khi B chưa được cộng.
- Nếu giao dịch được quản lý bởi một lớp/proxy khác, unit test khởi tạo service bằng `new` không kích hoạt được các cơ chế container đó.

Vì vậy, **không nên thêm một assertion giả tạo rằng “số dư DB vẫn nguyên” khi DB không hề được sử dụng**.

### Vì sao test gọi lặp với snapshot cũ vẫn xanh?

`repeatedCallsWithStaleStubDoNotProveNoDoubleSpend` cho repository trả **cùng số dư 100** ở hai lần gọi. Cả hai lệnh chuyển `80` đều vượt qua kiểm tra độc lập, vì sau `save`, mock không cập nhật câu trả lời `findById`.

Hai lời gọi trong test này được thực thi **tuần tự**, không có thread đồng thời. Nó không tái hiện một lỗi race của database; nó chỉ cho thấy **stub không mô hình hóa thay đổi state**. Một test xanh kiểu này không thể xác nhận hệ thống thực xử lý double spending, retry hoặc đọc sau ghi đúng.

## 6. Atomicity: kiểm thử gọi `save` khác với kiểm thử transaction

Giả sử production sử dụng Spring:

~~~java
@Transactional
public TransferReceipt transfer(
        String fromId, String toId, long amountCents) {
    // ... đọc A/B, tính số dư, lưu A/B, ghi nhận dữ liệu giao dịch ...
}
~~~

`@Transactional` là ví dụ **phụ thuộc cơ chế Spring transaction**, không phải phần của file Java thuần ở mục 4. Nếu unit test dùng `new TransferService(mockRepository, mockEvents)`, một annotation trên phương thức **không tự mở transaction**: không có Spring proxy/transaction interceptor và không có resource manager thật.

Ngay cả khi `TransferService` là Spring bean trong một context test và transaction được kích hoạt, các repository **đã bị thay bằng Mockito mock** cũng không tự tham gia persistence transaction. Vì thế, chỉ nhìn số lần gọi repository mock **không thể chứng minh rollback trong database**.

### Điều kiện cần kiểm chứng với database thật

Một integration test về nguyên tử nên có:

1. **Hai hàng có số dư được biết trước** trong database kiểm thử.
2. Một transaction boundary thực sự được kích hoạt đúng trong production code.
3. Cách tạo lỗi đáng tin cậy **sau lần ghi thứ nhất nhưng trước commit**, chẳng hạn một constraint hoặc một collaborator có kiểm soát trong ngữ cảnh test.
4. Sau khi transaction bị kết thúc theo chính sách rollback, mở **ngữ cảnh đọc phù hợp** để xác nhận cả hai số dư vẫn đúng như trước.
5. Khẳng định không có bản ghi transfer/outbox nào bị commit một phần nếu yêu cầu nghiệp vụ quy định như vậy.

**Bẫy thường gặp:** đặt `@Transactional` trên **chính phương thức test** có thể khiến mọi thay đổi bị rollback lúc test kết thúc, che mất lỗi transaction của service. Với bài kiểm thử rollback, nên thiết kế ranh giới giao dịch và thời điểm đọc trạng thái **sau transaction của service** một cách rõ ràng; không coi rollback mặc định của test framework là bằng chứng service đã rollback đúng.

Ngoài ra, quy tắc rollback khi exception là **checked/unchecked**, ngoại lệ bị bắt/nuốt, cách gọi qua Spring proxy và transaction propagation đều có thể ảnh hưởng kết quả. Những thứ này cần test ở môi trường có transaction manager thật, thay vì giả lập bằng `thenThrow(...)` rồi kết luận chung.

## 7. Isolation và concurrency: unit test tuần tự không phát hiện lost update

Tưởng tượng số dư A lúc đầu là 100. Hai request đồng thời, mỗi request muốn trừ 80:

~~~text
Giao dịch T1                     Giao dịch T2
--------------                  --------------
Đọc A = 100                     Đọc A = 100
Kiểm tra 100 >= 80              Kiểm tra 100 >= 80
Lập bản ghi A = 20              Lập bản ghi A = 20
Ghi A = 20                      Ghi A = 20
Commit                          Commit
~~~

Nếu thiết kế không có ràng buộc đồng thời phù hợp, cả hai request có thể cùng báo thành công mặc dù số dư thực tế chỉ bị trừ một lần hoặc một bất biến khác bị phá vỡ. Dạng vấn đề này liên quan đến **lost update**, stale read hoặc *write skew* tùy cấu trúc dữ liệu và lịch giao dịch.

**Mockito mock không mô phỏng transaction isolation level** như `READ_COMMITTED`, `REPEATABLE_READ` hay `SERIALIZABLE`. Việc viết hai thread gọi service nhưng cả hai chỉ tương tác với cùng một mock repository không tạo ra semantics của database.

### Cần kiểm chứng điều gì?

| Cơ chế production | Test thích hợp | Kết quả phải xác nhận |
| --- | --- | --- |
| Optimistic locking bằng cột version/`@Version` | Integration test với DB và hai giao dịch đọc cùng phiên bản. | Một ghi thành công, ghi xung đột nhận lỗi/được retry theo quy tắc. |
| Pessimistic locking (`SELECT ... FOR UPDATE` hoặc API tương đương) | Concurrent integration test trên DB hỗ trợ. | Giao dịch cạnh tranh bị chặn/điều phối, không vi phạm bất biến. |
| Update có điều kiện (`UPDATE ... WHERE balance >= amount`) | Integration test kiểm tra số dòng cập nhật và kết quả đồng thời. | Không cho hai yêu cầu cùng tiêu quá số dư. |
| Unique constraint hoặc khóa idempotency | Integration test với các request trùng khóa. | Chỉ một kết quả được commit theo hợp đồng. |
| Retry khi xung đột | Unit test cho logic phân loại lỗi và số lần retry **có giới hạn**, cộng integration test. | Retry không tạo side effect trùng và tôn trọng chính sách. |

Một `Account.version()` được đưa vào record ở ví dụ chỉ là **giá trị dữ liệu**. Nếu repository mock chấp nhận mọi `save`, không có optimistic lock nào được thực thi. Muốn chứng minh `@Version` hoạt động phải dùng persistence provider và database ở cấp test thích hợp.

**Không viết concurrency test bằng `Thread.sleep(...)` để mong tạo race.** Nên dùng các công cụ đồng bộ như `CountDownLatch` hoặc `CyclicBarrier` để điều khiển lịch tương tác, sau đó xác nhận bất biến từ dữ liệu thật đã commit. Test cạnh tranh vẫn cần được thiết kế tránh deadlock và có timeout hợp lý.

## 8. Consistency còn nằm ở schema và dữ liệu bên ngoài service

Một service có thể kiểm tra `amountCents > 0` bằng Java, nhưng database còn có các ràng buộc mà mock repository không biết:

- **`UNIQUE`**: không tồn tại hai bản ghi cùng khóa nghiệp vụ, chẳng hạn `transfer_id`.
- **`FOREIGN KEY`**: chuyển tiền phải gắn với tài khoản hợp lệ.
- **`CHECK`**: số dư không âm nếu mô hình dữ liệu và DB hỗ trợ ràng buộc này.
- **`NOT NULL`** và giới hạn kiểu dữ liệu: một giá trị không hợp lệ không được ghi.
- **Transaction isolation và lock**: nhiều request đồng thời không được làm mất cập nhật.
- **Migration/schema**: ứng dụng và database thực sự dùng cùng tên trường, kiểu và constraint.

Ví dụ minh họa ý tưởng SQL:

~~~sql
-- Chỉ mang tính minh họa: cú pháp thực tế tùy DBMS.
CREATE TABLE account (
    id VARCHAR(64) PRIMARY KEY,
    balance_cents BIGINT NOT NULL,
    version BIGINT NOT NULL,
    CONSTRAINT non_negative_balance CHECK (balance_cents >= 0)
);

CREATE TABLE transfer_request (
    transfer_id VARCHAR(64) PRIMARY KEY,
    from_account VARCHAR(64) NOT NULL,
    to_account VARCHAR(64) NOT NULL,
    amount_cents BIGINT NOT NULL
);
~~~

Không có Mockito stub nào tự xác nhận hai bảng thực đã có constraint như vậy. **Integration test với schema/migration và DB tương thích production** mới phát hiện được sự khác nhau giữa cấu hình mong muốn và cấu hình đang chạy.

### Đừng nhầm kiểm tra tính toán với kiểm tra commit

Một unit test có thể assert:

~~~java
assertEquals(150_000L, 80_000L + 70_000L);
~~~

Phép toán đúng nhưng **không nói gì** về trạng thái database. Để kiểm tra tổng tiền bảo toàn ở cấp lưu trữ, cần đọc **số dư đã commit** của các tài khoản liên quan, trong điều kiện các giao dịch khác không làm thay đổi tập đang quan sát, hoặc dùng cách so sánh dựa trên ledger/invariant phù hợp thiết kế.

## 9. Sự kiện sau khi ghi DB: nhất quán giữa repository và message broker

Trong ví dụ, service gọi `accounts.save(...)` hai lần rồi `events.append(...)`. Khi events là mock, `verify(events).append(...)` chỉ chứng minh lời gọi xảy ra, **không chứng minh** message broker nhận, lưu bền vững hay consumer xử lý đúng.

Ba dạng lỗi có thể xảy ra trong hệ thống thật:

1. **DB commit thành công nhưng publish event thất bại:** dữ liệu đã thay đổi nhưng các hệ thống khác chưa biết.
2. **Event được publish nhưng DB rollback:** consumer nhận thông báo về một giao dịch không tồn tại.
3. **Event được phát lại hoặc consumer xử lý lại:** cùng tác động có thể xảy ra nhiều lần nếu thiếu idempotency.

Một cách thiết kế thường gặp là **transactional outbox**: thay vì publish trực tiếp đến broker trong cùng luồng giao dịch, service ghi bản ghi outbox **vào cùng transaction database** với thay đổi nghiệp vụ; một publisher riêng đọc và gửi sau. Tuy nhiên, outbox cũng cần test vì có thể gửi lặp, lỗi retry hoặc sai thứ tự xử lý.

| Mục tiêu | Unit test với mock | Test khác cần thiết |
| --- | --- | --- |
| Service tạo nội dung event đúng | Assert `TransferEvent` hoặc dùng captor. | Không cần broker cho phép kiểm tra này. |
| Service ghi outbox đúng điều kiện | Verify cổng outbox, unit test builder. | DB integration test chứng minh outbox và dữ liệu nghiệp vụ cùng commit/rollback. |
| Publisher gửi và retry | Test logic retry với stub/Answer có kiểm soát. | Broker integration/contract test xác nhận serialization, ack và delivery. |
| Consumer không xử lý trùng | Unit test xử lý theo idempotency key. | Integration test với inbox/idempotency store và message delivery lặp. |

Không nên dùng cụm “exactly once” chỉ vì `verify(mock, times(1))` pass. Verification đếm lời gọi **trong một lần chạy test đã dàn dựng**; nó không chứng minh tính chất exactly-once của hệ phân tán.

## 10. Một chiến lược kiểm thử theo lớp

Thay vì bắt một bộ unit test Mockito trả lời mọi câu hỏi, xây dựng **nhiều lớp kiểm chứng cùng một bất biến**:

| Tầng kiểm thử | Đơn vị chạy thật | Điều kiểm tra | Điều không khẳng định |
| --- | --- | --- | --- |
| **Unit test logic** | `TransferService` với repository/event mock | Validation, tính debit/credit, dữ liệu gửi đến dependency, xử lý exception. | Commit, rollback, isolation hoặc delivery thật. |
| **Unit test thuần toán học** | Hàm tính số dư/invariant thật | Phép cộng/trừ, giới hạn số tiền, overflow. | Persistence. |
| **Fake/in-memory test** | Service và repository fake có state | Một mô hình đọc–ghi nhất quán trong RAM, luồng nghiệp vụ nhiều bước. | Hành vi transaction/locking thật của DB. |
| **Repository integration test** | Repository/JPA + DB test | Mapping, unique/foreign key/check, generated ID, version. | Toàn bộ điều phối nghiệp vụ nếu service không tham gia. |
| **Transaction integration test** | Service qua container/proxy + DB | Cùng commit/rollback, propagation, dữ liệu sau lỗi. | Toàn bộ hệ thống phân tán. |
| **Concurrency integration test** | Nhiều giao dịch thực với DB | Race, lost update, lock, xung đột, idempotency. | Mọi tình huống production có thể có. |
| **Messaging/contract test** | Outbox/publisher/consumer thật ở môi trường kiểm thử | Serialization, delivery, retry và hiệu ứng sau xử lý. | Không tự thay thế kiểm thử vận hành production. |

### Kịch bản kiểm thử rollback thực tế nên được thiết kế thế nào?

Một kịch bản cấp tích hợp đáng tin cậy:

~~~text
Arrange
  - Chuẩn bị A = 100, B = 50 trong DB kiểm thử.
  - Đảm bảo service được gọi qua transaction boundary thật.
  - Thiết lập một lỗi kiểm soát sau thao tác ghi A.

Act
  - Gọi transfer(A, B, 20); kỳ vọng transaction thất bại.

Assert (sau khi transaction kết thúc)
  - Đọc lại DB bằng một context/transaction độc lập thích hợp.
  - A vẫn 100, B vẫn 50.
  - Không có bản ghi chuyển tiền/outbox bị commit một phần.
~~~

Đoạn trên là **kế hoạch test**, không phải lời khẳng định mọi `@Transactional` tự giải quyết bài toán. Cần xét hệ DB, transaction propagation, chính sách rollback, cách ném lỗi, cache/persistence context và ranh giới quan sát sau commit.

### Rủi ro khi dùng DB giả khác production

Một database nhúng/in-memory có thể phù hợp để test nhanh, nhưng cú pháp SQL, constraint, transaction isolation và cơ chế khóa có thể khác production. Nếu tính nhất quán phụ thuộc tính năng DBMS, nên dùng database thử nghiệm **cùng loại và phiên bản tương thích** với production, chẳng hạn thông qua môi trường container do test quản lý.

## 11. Làm unit test tốt hơn mà không hứa quá mức

Mockito vẫn rất hữu ích khi test nghiệp vụ. Điều cần điều chỉnh là **phát biểu điều mà test chứng minh**.

1. **Chạy service thật:** chỉ mock repository, gateway hoặc publisher cần cô lập. Không mock chính phương thức `transfer(...)` rồi coi kết quả stub là bằng chứng nghiệp vụ.
2. **Stub đúng nhánh:** invalid input không cần stub repository; thiếu tiền không cần stub `save` hoặc sự kiện.
3. **Assert đầu ra và dữ liệu chuyển cho phụ thuộc:** dùng `ArgumentCaptor` để kiểm tra số dư dự định ghi, không chỉ `verify(save)`.
4. **Không gọi `verifyNoMoreInteractions(...)` một cách máy móc:** chỉ ràng buộc thứ tự/số lượng khi nó thuộc hợp đồng. Thứ tự lưu hai tài khoản không thay cho transaction.
5. **Tách ngoại lệ từ dependency và trạng thái đã commit:** `thenThrow(...)` chỉ tạo lỗi để service phản ứng; đừng dùng nó để giả lập rollback nếu transaction manager không tồn tại.
6. **Giữ stubbing nhất quán:** tránh matcher quá rộng khiến repository trả cùng object cho mọi ID; với dữ liệu quan trọng, dùng `eq(...)` hoặc ID cụ thể.
7. **Không che xung đột đồng thời:** khi dữ liệu phiên bản cũ được dùng hai lần, test phải nhận ra mock không giữ state; bổ sung integration test có lock/version thật.
8. **Viết tên test đúng mức chứng minh:** `requestsTwoCorrectAccountUpdates` tốt hơn `commitsAtomicallyAcrossAccounts` nếu chỉ chạy Mockito.

Nếu logic validation/tính toán ngày càng phức tạp, hãy tách phần **thuần Java** thành hàm hoặc domain service không phụ thuộc DB; unit test phần đó bằng nhiều bộ dữ liệu, kể cả edge cases và property-based test. Sau đó kiểm thử persistence/transaction riêng, mỗi tầng có mục tiêu rõ ràng.

### Khi nào dùng fake thay mock?

Nếu cần chạy một chuỗi nhiều hành động trong bộ nhớ — tạo, cập nhật, tra cứu rồi tính tổng — fake repository có state có thể cho test diễn đạt đúng hơn một tập stubbing tĩnh. Tuy nhiên, fake cần khai báo rõ nó **mô hình hóa những quy tắc gì**. Một fake `Map<String, Account>` thông thường không tự có optimistic locking, rollback hoặc isolation; đừng gọi nó là “database transactional” khi chưa có các cơ chế đó.

## 12. Bài luyện tập

Với `TransferConsistencyBoundaryTest`, thực hiện mỗi thử nghiệm riêng:

1. **Bảo vệ bất biến số học:** sửa phép tính `debit` tạm thời thành cộng tiền thay vì trừ và quan sát test thành công thất bại ở dữ liệu capture. Khôi phục công thức đúng.
2. **Hiểu ranh giới của verification:** trong test thành công, giải thích vì sao `times(2)` trên `save` không chứng minh hai hàng đã commit trong cùng transaction.
3. **Kiểm tra input:** thêm test tài khoản nguồn và đích trùng nhau, số tiền âm và mã đích rỗng. Assert không có tương tác với repository hoặc publisher.
4. **Thử lỗi sau ghi nợ:** dùng `thenAnswer` để ném exception khi mock nhận entity B; kiểm tra service không phát sự kiện, nhưng **không** assert đã rollback vì không có DB.
5. **Quan sát snapshot cũ:** xem test thực hiện hai lệnh chuyển `80` từ số dư `100`; giải thích tại sao cả hai thành công trên stub và vì sao đó chưa phải concurrency test.
6. **Thử fake có state:** tự tạo một fake repository in-memory cập nhật `Map` sau `save`; chạy hai lần chuyển và quan sát sự khác nhau với stub tĩnh. Liệt kê ít nhất ba cơ chế DB thật mà fake chưa có.
7. **Thiết kế test tích hợp rollback:** liệt kê dữ liệu ban đầu, điểm gây lỗi, ranh giới giao dịch, cách đọc dữ liệu sau rollback và những bản ghi cần assert.
8. **Thiết kế test cạnh tranh:** cho hai giao dịch đọc cùng snapshot, dùng barrier để điều phối, rồi xác nhận hai kết quả và bất biến ở DB thật. Chọn cơ chế `@Version`/conditional update/lock theo thiết kế.
9. **Sự kiện và idempotency:** bổ sung `transferId` vào hợp đồng (ở một phiên bản thí nghiệm), xác định unique key hoặc outbox/inbox cần có để xử lý request/event lặp.

### Checklist trước khi tuyên bố “dữ liệu nhất quán”

- Test đang chạy **mock**, **fake** hay database thật?
- Bất biến cần bảo vệ là phép tính, ràng buộc DB, rollback, isolation hay nhất quán xuyên dịch vụ?
- Có transaction manager/proxy thực sự hoạt động trong test không?
- Trạng thái được assert là **đối số gửi vào `save`** hay **dữ liệu đã commit được đọc lại**?
- Có kịch bản lỗi giữa các bước ghi và có kiểm tra rollback độc lập không?
- Có tình huống hai request đồng thời hoặc retry từ snapshot cũ không?
- Có kiểm tra unique constraint, optimistic locking, idempotency và event/outbox theo hợp đồng chưa?
- Tên test và kết luận có giới hạn đúng với bằng chứng mà test thu được không?

**Tiêu chí hoàn thành:** người học có thể viết unit test Mockito kiểm tra điều phối dữ liệu của service, giải thích rõ vì sao `verify(repository.save(...))` **không chứng minh commit hay rollback**, chỉ ra lỗ hổng khi stub luôn trả snapshot cũ, và thiết kế được danh sách integration/concurrency tests để kiểm tra bất biến dữ liệu thực.

**Ghi nhớ:** một unit test xanh chứng minh logic của **service trong các điều kiện mock đã dựng**, không phải tính nhất quán của database hoặc hệ phân tán. Hãy dùng Mockito để kiểm tra validation, phép tính và các yêu cầu ghi có ý nghĩa; dùng test persistence, transaction, concurrency và messaging phù hợp để xác nhận atomicity, isolation, constraints, idempotency và tính nhất quán khi có lỗi thực tế.
