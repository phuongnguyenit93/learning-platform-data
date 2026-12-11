# Quản lý vòng đời Mockito và đặt lại trạng thái tương tác

Trong unit test, Mockito giúp thay thế các phụ thuộc bên ngoài của đối tượng đang kiểm tra bằng mock hoặc spy. Mock cho phép test định nghĩa phản hồi và xác minh cách đối tượng gọi phụ thuộc. Tuy nhiên, một mock không chỉ chứa các giá trị trả về đã stub. Nó còn lưu lịch sử lời gọi, các quy tắc stubbing và cấu hình hành vi. Nếu những trạng thái này bị chia sẻ hoặc không được quản lý đúng vòng đời, test có thể phụ thuộc vào thứ tự chạy và cho kết quả không ổn định.

JUnit Jupiter và Mockito cung cấp các cơ chế để khởi tạo, sử dụng và giải phóng mock theo từng test. MockitoExtension tích hợp trực tiếp với vòng đời JUnit Jupiter. MockitoAnnotations.openMocks là lựa chọn khi cần khởi tạo annotation theo cách thủ công. Khi cần làm sạch trạng thái tương tác, Mockito có cả clearInvocations và reset; hai API này có tác động khác nhau và không nên được dùng thay thế tùy tiện.

Nguyên tắc vận hành là mỗi test nên sở hữu trạng thái mock riêng, khai báo stubbing phục vụ tình huống của test, thực hiện hành động, xác minh tương tác cần thiết rồi kết thúc vòng đời. Việc reset chỉ nên dùng khi có lý do cụ thể và hiểu rõ nó xóa những gì.

## Kết quả học tập

Sau bài học, người học có thể:

- Giải thích các loại trạng thái mà Mockito lưu trên mock.
- Quản lý vòng đời mock bằng MockitoExtension hoặc openMocks.
- Phân biệt mock, spy, stubbing và verification.
- Phân biệt clearInvocations với reset.
- Chọn cách đặt lại lịch sử tương tác mà vẫn giữ stubbing khi cần.
- Quản lý static mock và tài nguyên có phạm vi bằng try-with-resources.
- Tránh chia sẻ mock giữa các test và xử lý rò rỉ trạng thái trong CI.

## 1. Mock có những trạng thái nào?

Một mock Mockito có thể lưu nhiều loại thông tin:

- **Stubbing:** quy tắc quy định mock trả về gì hoặc ném exception nào khi nhận lời gọi phù hợp.
- **Invocation history:** lịch sử các phương thức đã được gọi, cùng đối số và thứ tự gọi.
- **Mock configuration:** kiểu mock, default answer, extra interfaces, name và các thiết lập liên quan.
- **Verification state:** thông tin phục vụ việc xác minh lời gọi đã xảy ra.

Ví dụ:

~~~java
when(repository.findById("ORD-100"))
    .thenReturn(Optional.of(order));

service.loadOrder("ORD-100");

verify(repository).findById("ORD-100");
~~~

Lệnh when(...).thenReturn(...) tạo stubbing. Khi service gọi repository, Mockito ghi nhận invocation và trả về order đã cấu hình. Lệnh verify(...) kiểm tra invocation tương ứng có xảy ra.

Đặt lại mock có thể tác động đến một hoặc nhiều loại trạng thái trên. Vì vậy, trước khi gọi API reset, cần xác định mục tiêu là xóa lịch sử tương tác, thay đổi stubbing hay kết thúc toàn bộ vòng đời của mock.

## 2. Vòng đời mock trong một test

Một test dùng Mockito thường có các giai đoạn:

1. **Khởi tạo:** tạo mock, spy và captor cho test hiện tại.
2. **Stubbing:** khai báo phản hồi cần thiết cho kịch bản.
3. **Thực thi:** gọi phương thức của đối tượng đang kiểm tra.
4. **Verification:** xác minh lời gọi và kết quả quan trọng.
5. **Kết thúc:** giải phóng tài nguyên có phạm vi và để test tiếp theo bắt đầu với trạng thái riêng.

Ví dụ:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock
    OrderRepository repository;

    @Mock
    PaymentGateway paymentGateway;

    @InjectMocks
    OrderService service;

    @Test
    void chargesPaymentForExistingOrder() {
        Order order = new Order("ORD-100");
        when(repository.findById("ORD-100"))
            .thenReturn(Optional.of(order));
        when(paymentGateway.charge(order))
            .thenReturn(PaymentResult.approved());

        PaymentResult result = service.pay("ORD-100");

        assertTrue(result.isApproved());
        verify(repository).findById("ORD-100");
        verify(paymentGateway).charge(order);
    }
}
~~~

Đây là ví dụ minh họa; các lớp Order, OrderService và PaymentResult đại diện cho kiểu dữ liệu của ứng dụng. Mỗi test nên định nghĩa những stubbing mà chính kịch bản đó cần, thay vì phụ thuộc vào một mock được cấu hình từ test khác.

### 2.1. MockitoExtension tích hợp với JUnit Jupiter

MockitoExtension được đăng ký bằng @ExtendWith(MockitoExtension.class). Extension khởi tạo các field có annotation như @Mock, @Spy, @Captor và hỗ trợ @InjectMocks trong vòng đời test. Nó cũng quản lý phiên Mockito và strict stubbing để phát hiện một số cấu hình thừa hoặc không nhất quán.

~~~java
@ExtendWith(MockitoExtension.class)
class CustomerServiceTest {

    @Mock
    CustomerRepository repository;

    @InjectMocks
    CustomerService service;

    @Test
    void returnsCustomerWhenFound() {
        Customer customer = new Customer("C-20");
        when(repository.find("C-20")).thenReturn(customer);

        Customer actual = service.get("C-20");

        assertEquals(customer, actual);
        verify(repository).find("C-20");
    }
}
~~~

Với cách này, không cần tự gọi MockitoAnnotations.openMocks. Không nên vừa dùng MockitoExtension vừa tự khởi tạo lại cùng các annotation bằng openMocks trong một test class, vì việc khởi tạo trùng làm vòng đời khó hiểu và có thể thay thế các field mock ngoài dự kiến.

### 2.2. @InjectMocks không phải container dependency injection

@InjectMocks yêu cầu Mockito tạo hoặc sử dụng instance của lớp đang kiểm tra rồi thử đưa các mock và spy được khai báo vào các dependency phù hợp. Mockito có thể thử constructor injection, setter/property injection hoặc field injection theo quy tắc của framework.

Annotation này tiện cho lớp có dependency rõ ràng, nhưng không thay thế container DI của ứng dụng. Nếu việc inject không rõ ràng, có dependency không được khai báo hoặc constructor có nhiều lựa chọn, hãy tạo đối tượng trực tiếp trong test:

~~~java
@ExtendWith(MockitoExtension.class)
class OrderServiceTest {

    @Mock
    OrderRepository repository;

    @Mock
    PaymentGateway paymentGateway;

    @Test
    void createsServiceWithExplicitDependencies() {
        OrderService service =
            new OrderService(repository, paymentGateway);

        // Configure stubs, call service and verify behavior.
    }
}
~~~

Tạo đối tượng tường minh làm cho dependency của test dễ đọc và giảm khả năng hiểu nhầm về những gì Mockito đã inject.

### 2.3. Strict stubbing

MockitoExtension mặc định sử dụng strict stubbing. Cơ chế này giúp phát hiện stubbing không được dùng và một số trường hợp cấu hình đối số không khớp. Điều đó hữu ích vì một stub sai có thể khiến test vẫn chạy nhưng không kiểm tra tình huống mà người viết dự định.

Nếu một stub thực sự cần được dùng chung nhưng không phải test nào cũng gọi, có thể đánh dấu riêng stub đó là lenient:

~~~java
lenient()
    .when(repository.findDefaultCustomer())
    .thenReturn(defaultCustomer);
~~~

Chỉ dùng lenient cho stub cụ thể có lý do. Không nên chuyển toàn bộ test class sang chế độ lenient để che các stub thừa; hãy đặt stubbing gần test sử dụng nó nếu có thể.

## 3. Khởi tạo và giải phóng annotation bằng openMocks

Khi không dùng MockitoExtension, có thể khởi tạo annotation bằng MockitoAnnotations.openMocks(this). Phương thức này trả về AutoCloseable; cần đóng đối tượng đó khi test kết thúc để giải phóng các tài nguyên có phạm vi mà Mockito quản lý.

~~~java
class LegacyServiceTest {

    @Mock
    LegacyRepository repository;

    @InjectMocks
    LegacyService service;

    private AutoCloseable mocks;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }

    @Test
    void loadsRecord() {
        // Arrange, act and assert.
    }
}
~~~

Không dùng openMocks mà bỏ qua close. Việc không đóng có thể để lại tài nguyên hoặc mock có phạm vi cần được giải phóng. Trong test mới, MockitoExtension thường đơn giản và ít mã vòng đời thủ công hơn.

Không nên gọi initMocks như một cách viết mới. API đó đã được thay thế bởi openMocks vì openMocks cho phép quản lý quá trình đóng rõ ràng.

### 3.1. Chọn một cơ chế khởi tạo

| Cơ chế | Khi phù hợp | Trách nhiệm vòng đời |
|---|---|---|
| MockitoExtension | Test dùng JUnit Jupiter | Extension khởi tạo và quản lý phiên Mockito |
| openMocks | Không dùng extension hoặc cần tự điều khiển khởi tạo | Người viết phải đóng AutoCloseable |
| MockitoSession | Tích hợp tùy chỉnh với vòng đời test hoặc framework khác | Người viết phải hoàn tất session đúng cách |

Với test JUnit Jupiter thông thường, nên ưu tiên MockitoExtension. Dùng openMocks khi có lý do tương thích hoặc tích hợp cụ thể; không kết hợp nhiều cơ chế khởi tạo cho cùng một test class.

## 4. Phân biệt clearInvocations và reset

Đây là điểm quan trọng khi cần đặt lại trạng thái tương tác.

### 4.1. clearInvocations: xóa lịch sử lời gọi

Mockito.clearInvocations(mock) xóa invocation history của mock được truyền vào nhưng giữ lại stubbing. Sau khi gọi, mock vẫn trả về các giá trị đã được cấu hình trước đó.

~~~java
when(repository.find("C-20")).thenReturn(customer);

service.load("C-20");
verify(repository).find("C-20");

clearInvocations(repository);

service.load("C-20");
verify(repository).find("C-20");
~~~

Trong ví dụ, lần verify sau chỉ quan sát lời gọi phát sinh sau khi lịch sử đã được xóa. Stub find("C-20") vẫn còn hiệu lực.

clearInvocations phù hợp khi một test có nhiều giai đoạn và cần xác minh tương tác của từng giai đoạn riêng biệt. Tuy nhiên, dùng nó thường xuyên có thể làm test khó hiểu vì lịch sử lời gọi trước đó bị loại khỏi các bước xác minh tiếp theo.

### 4.2. reset: xóa stubbing và lịch sử tương tác

Mockito.reset(mock) đưa mock về trạng thái chưa có stubbing và không còn invocation history trước đó. Mock vẫn là cùng instance và giữ cấu hình mock cơ bản, nhưng các quy tắc trả về đã khai báo bị xóa.

~~~java
when(repository.find("C-20")).thenReturn(customer);
service.load("C-20");

reset(repository);

when(repository.find("C-30")).thenReturn(anotherCustomer);
service.load("C-30");

verify(repository).find("C-30");
~~~

Sau reset, stub cho C-20 không còn tồn tại. Test phải khai báo lại stub cần dùng. reset có tác động rộng hơn clearInvocations và thường không cần thiết nếu mỗi test đã có mock riêng.

### 4.3. Bảng so sánh

| API | Xóa lịch sử lời gọi | Xóa stubbing | Khi nên dùng |
|---|---:|---:|---|
| clearInvocations(mock) | Có | Không | Cần xác minh một giai đoạn mới nhưng giữ nguyên phản hồi đã stub |
| reset(mock) | Có | Có | Thực sự cần tái cấu hình mock hiện tại từ đầu |
| Đóng vòng đời và tạo mock mới | Có, do instance mới | Có, do instance mới | Muốn cô lập test hoặc kết thúc một kịch bản |

Đối với phần lớn unit test, lựa chọn tốt nhất là tạo mock mới cho mỗi test. clearInvocations và reset là công cụ xử lý tình huống cụ thể, không phải thao tác bắt buộc sau mỗi test.

## 5. Khi nào nên đặt lại lịch sử tương tác?

Có thể có một test gồm nhiều giai đoạn liên tiếp và cần xác minh từng giai đoạn. Ví dụ, service tải dữ liệu ban đầu rồi làm mới dữ liệu sau một hành động. Test muốn xác nhận số lần gọi ở giai đoạn làm mới mà không tính lời gọi trước đó.

~~~java
when(repository.load()).thenReturn(data);

service.initialize();
verify(repository).load();

clearInvocations(repository);

service.refresh();
verify(repository).load();
~~~

Ở đây, stubbing dùng chung cho cả hai giai đoạn; chỉ lịch sử tương tác được phân đoạn. Tuy vậy, nếu hai giai đoạn có thể được kiểm tra độc lập, tách thành hai test thường dễ hiểu và bảo trì hơn.

### 5.1. Không xóa lịch sử trước khi xác minh

Nếu gọi clearInvocations trước khi ghi nhận hoặc xác minh tương tác cần thiết, test sẽ mất bằng chứng về lời gọi đó. Thứ tự đúng là:

1. Thực hiện giai đoạn.
2. Xác minh các tương tác cần thiết.
3. Xóa invocation history nếu thực sự cần phân đoạn.
4. Thực hiện giai đoạn tiếp theo.
5. Xác minh tương tác của giai đoạn mới.

Không dùng clearInvocations để làm cho verifyNoMoreInteractions vượt qua khi mock đã nhận những lời gọi ngoài dự kiến. Hãy xác minh các tương tác quan trọng trước và điều tra lời gọi dư.

### 5.2. Không dùng reset để che stubbing thừa

Strict stubbing giúp phát hiện stub không được dùng. Nếu test kết thúc bằng reset trước khi framework kiểm tra stubbing, nhóm có thể làm mất tín hiệu về cấu hình thừa. Hãy sửa stub hoặc đặt nó đúng test cần dùng thay vì reset để tránh cảnh báo.

## 6. Mock, spy và ảnh hưởng của stubbing

Mock là đối tượng giả không chạy logic thật của lớp được mô phỏng, trừ khi được cấu hình answer cụ thể. Spy được tạo từ một đối tượng thật và các phương thức chưa stub thực thi hành vi thật trên instance spy. Mockito không bảo đảm spy tiếp tục delegate đến đúng object gốc đã truyền vào; spy có thể giữ một bản sao trạng thái tại thời điểm tạo. Vì vậy, hãy thao tác và assertion trên chính spy instance.

~~~java
List<String> names = new ArrayList<>();
List<String> spyNames = spy(names);

spyNames.add("Lan");

verify(spyNames).add("Lan");
assertEquals(1, spyNames.size());
~~~

Spy giữ trạng thái nội bộ của instance spy. reset(spy) xóa stubbing và lịch sử tương tác, nhưng không khôi phục trạng thái nội bộ của spy về lúc tạo. Nếu test đã thêm phần tử vào spy list, reset mock không đồng nghĩa danh sách được làm rỗng.

### 6.1. Stubbing spy an toàn

Với spy, cú pháp when(spy.method()).thenReturn(...) có thể gọi phương thức thật ngay trong lúc thiết lập stub. Nếu phương thức có side effect hoặc không phù hợp để gọi ở thời điểm đó, dùng doReturn(...).when(spy).method(...):

~~~java
List<String> spyNames = spy(new ArrayList<>());

doReturn(10).when(spyNames).size();

assertEquals(10, spyNames.size());
~~~

Ví dụ minh họa cách tránh gọi phương thức thật trong lúc stubbing. Hãy hạn chế spy khi có thể thay dependency bằng interface hoặc mock riêng; spy gắn test chặt hơn với implementation thật.

## 7. Quản lý static mock và tài nguyên có phạm vi

Static mock có thể hữu ích khi phải kiểm tra mã cũ phụ thuộc vào phương thức static. Tuy nhiên, static mock làm thay đổi cách lời gọi static được xử lý trong phạm vi của nó, vì vậy cần đóng đúng lúc.

~~~java
try (MockedStatic<SystemClock> clock =
         Mockito.mockStatic(SystemClock.class)) {

    clock.when(SystemClock::now)
        .thenReturn(Instant.parse("2026-01-10T10:00:00Z"));

    service.expireOverdueItems();

    clock.verify(SystemClock::now);
}
~~~

MockedStatic được đóng khi thoát khỏi try-with-resources, kể cả khi assertion hoặc hành động trong khối phát sinh exception. Đóng static mock khôi phục hành vi static bình thường bên ngoài phạm vi đó.

Static mocking của Mockito có phạm vi theo thread. Nếu code được kiểm tra chuyển lời gọi sang thread khác, static mock có thể không áp dụng ở thread đó. Với logic thời gian hoặc dịch vụ cần kiểm soát, dependency injection như Clock thường dễ kiểm thử và an toàn hơn static mocking.

Không lưu MockedStatic trong field dùng chung cho nhiều test hoặc để nó mở qua nhiều lần chạy. Nếu test chạy song song, phạm vi static mock và hành vi của code đa luồng cần được xem xét cẩn thận.

## 8. Cô lập trạng thái giữa các test

JUnit Jupiter mặc định tạo một test class instance mới cho mỗi test method. MockitoExtension khởi tạo các mock được chú thích trong vòng đời test tương ứng. Thiết kế này giúp các test không chia sẻ invocation history hoặc stubbing.

Các thói quen giúp giữ cô lập:

- Dùng MockitoExtension cho test JUnit Jupiter.
- Khai báo stubbing trong test sử dụng nó hoặc trong setup chung thực sự cần thiết.
- Tránh mock static, singleton hoặc field toàn cục dùng chung.
- Không giữ mock trong static field.
- Không dùng chung spy có trạng thái thật giữa các test.
- Đóng MockedStatic và tài nguyên có phạm vi bằng try-with-resources hoặc lifecycle callback.
- Chạy test độc lập và chạy lặp để phát hiện phụ thuộc thứ tự.

### 8.1. Cẩn trọng với @BeforeAll và test instance dùng chung

@BeforeAll thường phù hợp với tài nguyên tốn kém và chỉ đọc. Một mock dùng chung qua nhiều test có thể tích lũy stubbing và invocation history, khiến test sau bị ảnh hưởng bởi test trước. Nếu cần chia sẻ một fixture, hãy đánh giá xem nó có thật sự bất biến và an toàn khi dùng chung không.

Với @TestInstance(TestInstance.Lifecycle.PER_CLASS), JUnit tái sử dụng test class instance. Cần đặc biệt chú ý field mutable và resource được khởi tạo thủ công. MockitoExtension có thể quản lý các mock được chú thích theo callback của nó, nhưng mock hoặc spy được tạo thủ công trong @BeforeAll vẫn có thể bị chia sẻ. Nên tạo mock trong phạm vi từng test trừ khi có lý do rõ ràng.

### 8.2. Chạy song song

Khi JUnit chạy test song song, mock riêng cho từng test giúp giảm xung đột. Những tài nguyên dùng chung như static mock, singleton hoặc mock được lưu ở biến toàn cục có thể tạo race condition và làm verification không xác định.

Nếu test cần dùng chung dịch vụ, hãy cô lập dữ liệu và tài nguyên bên ngoài; reset một mock không làm cho database, file, queue hoặc dịch vụ thật trở về trạng thái ban đầu. Những tài nguyên đó cần cơ chế cleanup riêng.

## 9. Những thao tác không nên nhầm lẫn

| Thao tác | Tác động chính | Không làm |
|---|---|---|
| clearInvocations | Xóa lịch sử tương tác của mock | Không xóa stubbing |
| reset | Xóa stubbing và lịch sử tương tác | Không khôi phục database hay trạng thái của đối tượng thật |
| close MockedStatic | Kết thúc static mock trong phạm vi hiện tại | Không reset các mock object khác |
| close AutoCloseable từ openMocks | Kết thúc tài nguyên được quản lý bởi lần khởi tạo annotation | Không thay thế cleanup dữ liệu do test tạo |
| Tạo mock mới | Bắt đầu với instance và trạng thái mới | Không tự dọn tài nguyên bên ngoài mock |

Phân biệt này rất quan trọng khi điều tra lỗi. Nếu test sau nhận dữ liệu cũ từ repository mock, hãy kiểm tra stubbing và vòng đời mock. Nếu database vẫn còn bản ghi, reset mock sẽ không giải quyết được vì database không phải trạng thái của mock.

## 10. Ví dụ: phân đoạn tương tác trong một test

Giả sử service tải hồ sơ rồi làm mới hồ sơ khi người dùng yêu cầu. Test muốn xác minh mỗi giai đoạn gọi repository đúng một lần:

~~~java
@ExtendWith(MockitoExtension.class)
class ProfileServiceTest {

    @Mock
    ProfileRepository repository;

    @InjectMocks
    ProfileService service;

    @Test
    void loadsAndThenRefreshesProfile() {
        Profile profile = new Profile("U-10");
        when(repository.load("U-10")).thenReturn(profile);

        service.initialize("U-10");
        verify(repository).load("U-10");

        clearInvocations(repository);

        service.refresh("U-10");
        verify(repository).load("U-10");
    }
}
~~~

clearInvocations giúp verification thứ hai chỉ xét các lời gọi sau giai đoạn initialize. Stubbing cho load("U-10") vẫn tồn tại để service nhận cùng phản hồi. Nếu hai hành vi không cần nằm trong cùng một kịch bản, có thể tách thành hai test riêng để tránh phải quản lý lịch sử thủ công.

## 11. Ví dụ: dùng reset khi thay đổi hoàn toàn cấu hình mock

Có một số test cũ hoặc test theo nhiều giai đoạn cần tái sử dụng cùng mock instance nhưng thay toàn bộ stubbing. Khi đó reset có thể được dùng có chủ đích:

~~~java
@Test
void replacesRepositoryScenario() {
    when(repository.find("A")).thenReturn(customerA);
    assertEquals(customerA, service.get("A"));
    verify(repository).find("A");

    reset(repository);

    when(repository.find("B")).thenReturn(customerB);
    assertEquals(customerB, service.get("B"));
    verify(repository).find("B");
}
~~~

Sau reset, stubbing cho A và lịch sử gọi trước đó đều bị xóa. Tuy nhiên, cách viết này làm test có nhiều giai đoạn và khó đọc hơn. Nếu có thể, hãy chia thành hai test độc lập hoặc tạo mock riêng cho từng tình huống. reset nên là ngoại lệ được giải thích, không phải bước cleanup mặc định.

## 12. Điều tra lỗi rò rỉ trạng thái Mockito

Khi test thất bại chỉ khi chạy cả suite, hoặc kết quả thay đổi theo thứ tự, hãy kiểm tra:

1. Mock có được tạo lại cho mỗi test không?
2. Có static field, singleton hoặc test instance dùng chung chứa mock không?
3. Có stubbing được khai báo trong setup chung nhưng chỉ một số test sử dụng không?
4. Có lời gọi reset hoặc clearInvocations làm mất bằng chứng trước verification không?
5. Có static mock hoặc scoped mock chưa được đóng không?
6. Có spy đang giữ trạng thái của đối tượng thật qua nhiều test không?
7. Test có chạy song song và chia sẻ mock hoặc tài nguyên không?
8. Lỗi có thực ra nằm ở database, file hoặc service bên ngoài mà mock reset không thể khôi phục không?

Chạy riêng test thất bại, chạy test liên quan theo thứ tự khác và chạy lại nhiều lần có thể giúp xác định phụ thuộc. Ghi nhận test ID, thứ tự, worker và điều kiện thực thi để có thể tái hiện.

## 13. Những sai lầm thường gặp

- **Không khởi tạo annotation:** field @Mock vẫn null vì test không dùng extension, runner hoặc openMocks.
- **Dùng extension và openMocks cùng lúc:** cùng field bị khởi tạo nhiều lần, làm vòng đời khó đoán.
- **Không đóng openMocks:** tài nguyên có phạm vi không được giải phóng đúng lúc.
- **Dùng reset sau mọi test:** thừa vì mock đã có vòng đời riêng và che giấu thiết kế chia sẻ trạng thái.
- **Nhầm clearInvocations với reset:** mong xóa stub nhưng stub vẫn còn, hoặc vô tình xóa stub cần dùng.
- **Reset trước khi verify:** mất lịch sử tương tác cần kiểm tra.
- **Dùng lenient toàn cục:** che stubbing thừa và làm test khó bảo trì.
- **Chia sẻ mock mutable:** invocation và stubbing từ test trước ảnh hưởng test sau.
- **Không đóng static mock:** hành vi static bị thay đổi trong phạm vi test tiếp theo trên cùng thread.
- **Dùng reset để dọn database:** reset chỉ tác động mock, không xóa dữ liệu hoặc side effect bên ngoài.
- **Spy có side effect khi stubbing:** phương thức thật bị gọi ngay trong lúc thiết lập when(...).
- **Verify quá mức:** test bị khóa vào chi tiết triển khai thay vì hành vi quan trọng.

Khi review test, hãy ưu tiên kiểm tra quyền sở hữu và vòng đời của mock trước khi thêm reset. Một test độc lập thường không cần biết test khác đã gọi mock bao nhiêu lần.

## Checklist quản lý vòng đời Mockito

- [ ] Mỗi test có mock và spy thuộc phạm vi rõ ràng.
- [ ] Test JUnit Jupiter dùng MockitoExtension hoặc một cơ chế khởi tạo thủ công, không trộn lẫn.
- [ ] Nếu dùng openMocks, AutoCloseable được đóng trong teardown.
- [ ] Stubbing được đặt gần test sử dụng nó.
- [ ] Strict stubbing được giữ để phát hiện stub thừa.
- [ ] clearInvocations chỉ dùng khi cần xóa lịch sử nhưng giữ stubbing.
- [ ] reset chỉ dùng khi cần xóa cả stubbing và invocation history.
- [ ] Verification quan trọng diễn ra trước khi xóa lịch sử.
- [ ] Mock không bị chia sẻ qua static field hoặc test không liên quan.
- [ ] Spy không mang trạng thái thật ngoài ý muốn giữa các test.
- [ ] Static mock được đóng bằng try-with-resources hoặc cơ chế tương đương.
- [ ] Tài nguyên bên ngoài được cleanup bằng cơ chế riêng.
- [ ] Test được chạy riêng, theo suite và song song để kiểm tra tính độc lập.
- [ ] Các lần reset hoặc clearInvocations có lý do rõ trong mã test.

## Kết luận

Vòng đời Mockito cần gắn với vòng đời test để stubbing và lịch sử tương tác không rò rỉ sang kịch bản khác. MockitoExtension là lựa chọn tự nhiên cho JUnit Jupiter; openMocks phù hợp khi cần khởi tạo thủ công và phải được đóng đúng cách. clearInvocations chỉ xóa lịch sử lời gọi, còn reset xóa cả lịch sử và stubbing. Ưu tiên mock mới cho mỗi test, đóng tài nguyên có phạm vi và chỉ đặt lại trạng thái khi có mục đích rõ ràng sẽ giúp test độc lập, dễ đọc và ổn định trong CI.
