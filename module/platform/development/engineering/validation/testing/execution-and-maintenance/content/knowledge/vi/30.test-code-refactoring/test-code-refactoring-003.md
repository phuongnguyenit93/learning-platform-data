# Áp dụng test data builder và factory có phạm vi rõ ràng

Test cần dữ liệu đầu vào đủ rõ để người đọc hiểu kịch bản, đủ linh hoạt để tạo các biến thể và đủ độc lập để lần chạy này không làm thay đổi lần chạy khác. Khi dữ liệu test được dựng bằng nhiều constructor, setter, câu lệnh SQL hoặc đoạn setup lặp lại, test thường dài, khó đọc và dễ phụ thuộc vào chi tiết không liên quan. Test Data Builder và Factory giúp gom cách tạo dữ liệu vào một nơi có tên gọi và quy tắc rõ ràng.

Hai kỹ thuật này có liên quan nhưng không hoàn toàn giống nhau. **Test Data Builder** cung cấp cách dựng một object hoặc một nhóm object bằng các giá trị mặc định hợp lệ và các tùy chỉnh có chủ đích. **Test Data Factory** cung cấp các hàm tạo dữ liệu theo một phạm vi và mục tiêu cụ thể, có thể phối hợp builder, fixture, repository hoặc service để tạo scenario hoàn chỉnh. Một factory tốt không trở thành nơi chứa mọi dữ liệu dùng chung của toàn bộ test suite.

Bài này hướng dẫn chọn builder hay factory, thiết kế API dễ đọc, tạo defaults an toàn, kiểm soát object graph và dữ liệu có persistence, giới hạn phạm vi sử dụng, giữ isolation, viết test cho chính builder/factory và tích hợp vào JUnit/CI. Ví dụ dùng Java, nhưng nguyên tắc áp dụng được cho các ngôn ngữ và framework khác.

## 1. Vì sao cần tổ chức test data?

Dữ liệu test là một phần của kịch bản kiểm thử. Nếu dữ liệu được tạo rải rác trong từng test, nhóm thường gặp các vấn đề:

- Setup dài che khuất hành vi đang được kiểm tra.
- Nhiều test sao chép cùng một cấu hình dữ liệu.
- Khi domain model đổi, phải sửa nhiều nơi.
- Test vô tình phụ thuộc vào field không liên quan.
- Dữ liệu dùng chung bị mutate và làm test khác thất bại.
- Giá trị mặc định không hợp lệ hoặc thiếu quan hệ.
- Khó tạo biến thể boundary/negative một cách nhất quán.
- Test khó hiểu vì dữ liệu được tạo ở fixture, helper và database seed khác nhau.

Ví dụ setup rải rác:

~~~java
@Test
void premiumCustomerCanPlaceOrder() {
    Customer customer = new Customer();
    customer.setId(101L);
    customer.setName("Test Customer");
    customer.setEmail("customer@example.test");
    customer.setStatus(CustomerStatus.ACTIVE);
    customer.setTier(CustomerTier.PREMIUM);
    customer.setCreditLimit(new BigDecimal("5000.00"));

    Address address = new Address();
    address.setCountry("VN");
    address.setCity("Ho Chi Minh City");
    customer.setAddress(address);

    // Hành động và assertion...
}
~~~

Nếu nhiều test lặp setup này, test đang kiểm tra cùng một loại customer nhưng mỗi nơi có thể vô tình dùng giá trị khác nhau. Builder có thể gom defaults và cho phép test chỉ nêu phần quan trọng:

~~~java
Customer customer = aCustomer()
    .withTier(CustomerTier.PREMIUM)
    .withCreditLimit(new BigDecimal("5000.00"))
    .build();
~~~

Đoạn test ngắn hơn và ý định nổi bật hơn. Tuy nhiên, builder chỉ có ích khi defaults, mutability và phạm vi được thiết kế tốt.

## 2. Phân biệt fixture, builder, factory và Object Mother

| Khái niệm | Vai trò | Ví dụ |
|---|---|---|
| Fixture | Tập dữ liệu/trạng thái cần để chạy test | Account, order, database row, mock server |
| Test Data Builder | Dựng object bằng defaults và các tùy chỉnh fluent | Dựng customer premium bằng một builder |
| Test Data Factory | Tạo object/scenario theo một policy hoặc phạm vi | CheckoutScenarioFactory tạo order đã thanh toán |
| Object Mother | Cung cấp các scenario được đặt tên sẵn | CustomerMother tạo premium customer |
| Repository/Fixture loader | Tạo hoặc nạp dữ liệu vào persistence store | customerRepository.save(customer) |

Builder thường phù hợp khi mỗi test cần tùy chỉnh một vài thuộc tính trên object có cấu trúc tương đối ổn định. Factory phù hợp khi việc tạo dữ liệu cần phối hợp nhiều object, quan hệ, persistence hoặc service. Object Mother phù hợp với một số scenario phổ biến có tên rõ, nhưng dễ phát triển thành thư viện các object cố định khó tùy chỉnh.

Các kỹ thuật có thể kết hợp. Factory có thể dùng builder để tạo từng object rồi lưu chúng qua repository.

## 3. Chọn builder hay factory

Dùng builder khi:

- Test cần tạo một object với nhiều thuộc tính.
- Phần lớn test dùng cùng một bộ defaults hợp lệ.
- Mỗi test chỉ thay đổi vài thuộc tính quan trọng.
- Cần tạo nhiều biến thể mà không lặp constructor dài.
- Object có cấu trúc tương đối độc lập.

Dùng factory khi:

- Scenario gồm nhiều object có quan hệ.
- Cần tạo dữ liệu persistent trong database.
- Cần phối hợp repository, clock, ID generator hoặc domain service.
- Có quy tắc tạo dữ liệu theo một context cụ thể.
- Cần ẩn các bước setup lặp lại của một luồng nghiệp vụ.

Không cần tạo cả builder và factory cho mọi class. Nếu object chỉ có hai field và constructor rõ ràng, constructor hoặc static factory method đơn giản có thể là lựa chọn tốt hơn.

## 4. Thiết kế Test Data Builder với defaults hợp lệ

Một builder nên có defaults đủ để object hợp lệ theo invariant domain, nhưng không nên giả định mọi test đều cần một object phức tạp.

Ví dụ:

~~~java
public final class CustomerBuilder {
    private String name = "Test Customer";
    private String email = "customer@example.test";
    private CustomerStatus status = CustomerStatus.ACTIVE;
    private CustomerTier tier = CustomerTier.STANDARD;

    public static CustomerBuilder aCustomer() {
        return new CustomerBuilder();
    }

    public CustomerBuilder withName(String name) {
        this.name = Objects.requireNonNull(name);
        return this;
    }

    public CustomerBuilder withEmail(String email) {
        this.email = Objects.requireNonNull(email);
        return this;
    }

    public CustomerBuilder withStatus(CustomerStatus status) {
        this.status = Objects.requireNonNull(status);
        return this;
    }

    public CustomerBuilder withTier(CustomerTier tier) {
        this.tier = Objects.requireNonNull(tier);
        return this;
    }

    public Customer build() {
        return new Customer(name, email, status, tier);
    }
}
~~~

Defaults cần được xem là hợp lệ theo domain, không chỉ là giá trị tiện tay. Nếu constructor hoặc domain factory có invariant, builder nên gọi qua đường tạo object hợp lệ thay vì bypass invariant bằng reflection hoặc setter không kiểm soát.

## 5. Defaults phải làm rõ trạng thái nghiệp vụ

Tên builder thường thể hiện trạng thái mặc định:

- aCustomer() có thể là customer hợp lệ, đang hoạt động.
- anInactiveCustomer() có thể là một scenario được đặt tên riêng.
- anExpiredSubscription() tạo subscription đã hết hạn.
- anOrderAwaitingPayment() tạo order đang chờ thanh toán.

Tránh defaults mơ hồ như status = null, createdAt = now() hoặc amount = 1 nếu các giá trị đó có ý nghĩa nghiệp vụ không rõ ràng. Khi một test dựa vào trạng thái mặc định, người đọc cần biết trạng thái đó là gì.

Nếu domain có nhiều trạng thái quan trọng, hãy dùng named factory method hoặc builder method để thể hiện rõ. Không tạo builder mặc định với trạng thái ngẫu nhiên theo từng lần chạy.

## 6. API builder cần thể hiện ý định test

Ưu tiên method name nói lên ý nghĩa:

~~~java
Order order = anOrder()
    .withStatus(OrderStatus.PENDING_PAYMENT)
    .withCurrency(Currency.getInstance("VND"))
    .withLineItem(aLineItem().withQuantity(2).build())
    .build();
~~~

Tên withStatus, withQuantity rõ hơn set1, value, option. Với field có nhiều kiểu hoặc nhiều ý nghĩa, dùng tên phân biệt: withBillingAddress, withShippingAddress, withRequestedAt.

Method builder nên trả về builder để hỗ trợ chaining. build() cần có semantics rõ: tạo object mới hay trả object đã lưu? Với builder thuần, build() nên tạo một object mới và không thực hiện I/O.

## 7. Builder phải tạo object mới mỗi lần build

Một lỗi thường gặp là builder lưu sẵn object mẫu rồi trả lại cùng instance:

~~~java
public Customer build() {
    return template;
}
~~~

Nếu test mutate customer, các test sau có thể nhận trạng thái đã thay đổi. Cách đúng là tạo object mới mỗi lần:

~~~java
public Customer build() {
    return new Customer(name, email, status, tier);
}
~~~

Với nested object hoặc collection, cần copy đúng mức. Tạo object ngoài mới nhưng giữ nguyên mutable list dùng chung vẫn có thể gây rò trạng thái. Xem xét deep copy hoặc tạo lại nested values theo ownership model.

## 8. Tránh mutable static fixture

Không dùng một object mutable static cho nhiều test:

~~~java
static final Customer CUSTOMER = aCustomer().build();
~~~

final chỉ ngăn gán lại reference, không ngăn sửa object. Một test gọi CUSTOMER.setStatus(...) có thể làm test khác thay đổi kết quả.

Ưu tiên factory method trả object mới:

~~~java
static Customer aDefaultCustomer() {
    return aCustomer().build();
}
~~~

Nếu object immutable, shared constant có thể an toàn. Nhưng phải chắc rằng toàn bộ object graph cũng immutable và không chứa mutable collection/reference có thể thay đổi.

## 9. Tách builder state khỏi object được build

Sau khi gọi build(), thay đổi builder không nên làm object đã tạo thay đổi.

~~~java
CustomerBuilder builder = aCustomer().withName("First");

Customer first = builder.build();
Customer second = builder.withName("Second").build();
~~~

first phải giữ tên First và second giữ tên Second. Điều này yêu cầu build() sao chép các giá trị cần thiết vào object mới, không giữ reference tới builder.

Nếu builder giữ list hoặc map, cần copy khi build để tránh thay đổi collection sau đó tác động lên object đã tạo. Cũng nên quyết định builder có cho phép gọi build() nhiều lần hay không và ghi rõ trong API.

## 10. Kiểm soát collection và nested object

Với collection, builder có thể cung cấp các method rõ:

~~~java
public OrderBuilder withItem(OrderItem item) {
    this.items.add(Objects.requireNonNull(item));
    return this;
}

public OrderBuilder withItems(Collection<OrderItem> items) {
    this.items.clear();
    this.items.addAll(items);
    return this;
}
~~~

Trong build(), tạo collection mới hoặc immutable copy theo model:

~~~java
public Order build() {
    return new Order(customer, List.copyOf(items), status);
}
~~~

Cần hiểu constructor Order có copy collection hay không. List.copyOf tạo collection không sửa được, nhưng các phần tử bên trong vẫn có thể mutable. Nếu test có thể sửa phần tử, cần cân nhắc copy phần tử hoặc dùng immutable value object.

## 11. Tạo invalid data có chủ đích

Defaults của builder nên tạo dữ liệu hợp lệ. Test negative cần tạo invalid value một cách tường minh:

~~~java
Customer invalidCustomer = aCustomer()
    .withEmail("not-an-email")
    .build();
~~~

Không nên làm builder mặc định có email sai hoặc thiếu field bắt buộc để test validation. Nếu defaults không hợp lệ, mọi test phải hiểu và sửa dữ liệu trước khi dùng, làm mất lợi ích của builder.

Với domain object không cho phép tạo invalid state, có thể dùng request DTO builder để kiểm tra validation boundary, hoặc một factory chuyên tạo input không hợp lệ cho adapter layer. Không phá invariant domain chỉ để tiện viết test.

## 12. Đặt tên cho builder theo trạng thái và ngữ cảnh

Một số convention thường dùng:

- aCustomer() / anOrder() cho object mặc định hợp lệ.
- anExpiredSubscription() cho scenario đã hết hạn.
- aPendingPaymentOrder() cho trạng thái cụ thể.
- aCustomerRequest() cho request DTO.
- aPersistedCustomer() nếu factory thật sự lưu vào database.

Không dùng tên khiến người đọc tưởng object đã persistent khi nó chỉ là in-memory. Nếu tên builder mang business state, giữ state đó nhất quán với defaults.

Tên validCustomer() có thể hữu ích nhưng “valid” cần có nghĩa rõ trong domain. Một customer hợp lệ cho registration có thể không hợp lệ cho checkout hoặc billing.

## 13. Test Data Factory có phạm vi rõ ràng

Factory nên được đặt gần module hoặc test domain sử dụng nó. Ví dụ:

~~~text
src/test/java/
  com/example/customer/
    CustomerBuilder.java
    CustomerTestDataFactory.java
  com/example/checkout/
    CheckoutScenarioFactory.java
  com/example/payment/
    PaymentTestDataFactory.java
~~~

Factory của checkout không nên trở thành factory toàn cục tạo user, invoice, shipment, notification và mọi object trong hệ thống. Nếu một factory có quá nhiều trách nhiệm, chia theo bounded context hoặc test module.

Phạm vi rõ ràng giúp người đọc biết nơi nào sở hữu defaults, quan hệ và persistence behavior. Nó cũng giảm coupling giữa các test package.

## 14. Factory thuần và factory có persistence

Phân biệt hai loại:

- **Pure factory:** chỉ tạo object trong memory, không truy cập database/network/file.
- **Persistent fixture factory:** tạo và lưu dữ liệu qua repository hoặc test client trong một test environment cụ thể.

Không nên trộn hai semantics dưới một method tên chung chung như createCustomer(). Dùng tên rõ:

~~~java
Customer customer = customerBuilder.aCustomer().build();
Customer saved = customerFixtures.persistedCustomer();
~~~

Factory persistent cần công khai dependency, transaction boundary và cleanup strategy. Không ẩn network hoặc database side effect trong một builder thuần.

## 15. Factory theo test class, module và suite

Chọn scope theo vòng đời dữ liệu:

| Scope | Khi phù hợp | Lưu ý |
|---|---|---|
| Method/test invocation | Dữ liệu riêng cho một test | Cô lập tốt nhất, tạo mới mỗi lần |
| Test class | Dữ liệu immutable có thể dùng chung trong class | Tránh shared mutable state |
| Test module/package | Defaults và helper chỉ thuộc domain đó | Không biến thành API toàn hệ thống |
| Test suite/session | Resource đắt tiền có thể dùng chung | Cần owner, lifecycle và isolation rõ |
| Global/static | Chỉ cho constant immutable | Không dùng cho mutable fixture hoặc persisted state |

Không chọn scope rộng chỉ vì tạo dữ liệu tốn vài dòng. Dữ liệu persistent dùng chung có thể gây order dependency, race condition và khó cleanup.

## 16. Tạo scenario factory cho nhiều object liên quan

Một scenario factory có thể dựng graph có ý nghĩa nghiệp vụ:

~~~java
public final class CheckoutScenarioFactory {
    private final CustomerRepository customers;
    private final OrderRepository orders;

    public CheckoutScenarioFactory(
            CustomerRepository customers,
            OrderRepository orders) {
        this.customers = customers;
        this.orders = orders;
    }

    public CheckoutScenario aPendingOrderForActiveCustomer() {
        Customer customer = customers.save(aCustomer().build());
        Order order = orders.save(
            anOrder().forCustomer(customer).withStatus(OrderStatus.PENDING_PAYMENT).build()
        );
        return new CheckoutScenario(customer, order);
    }
}
~~~

Factory này có scope checkout và tạo scenario cụ thể. Nó không nên âm thầm tạo thêm payment, shipment hoặc notification nếu test không cần. Scenario trả về nên chứa các reference cần thiết để test tiếp tục hành động và assertion.

## 17. Không để factory ẩn quá nhiều nghiệp vụ

Factory không nên trở thành một workflow không thể nhìn thấy. Nếu test cần biết order đã tạo, payment đã authorize và shipment đã gửi, một method aCompletedCheckout() có thể quá ẩn nếu không có mô tả.

Cân nhắc hai cách:

~~~java
CheckoutScenario scenario = checkoutFixtures.aPendingOrder();
paymentFixtures.authorize(scenario.order());
shipmentFixtures.createFor(scenario.order());
~~~

hoặc:

~~~java
CheckoutScenario scenario = checkoutFixtures.aCompletedCheckout();
~~~

Cách thứ hai chỉ phù hợp nếu scenario là một fixture phổ biến, ổn định và tên gọi nói rõ state. Với test kiểm tra từng bước workflow, giữ hành động trong test để người đọc thấy điều đang được kiểm tra.

## 18. Không dùng factory để bypass domain rule

Factory test không nên tạo object bằng reflection hoặc ghi trực tiếp các field private để bỏ qua invariant, trừ khi đang kiểm tra serialization/legacy state và có lý do rõ.

Ưu tiên:

- Domain constructor hoặc named constructor.
- Domain factory method trong production model.
- Test builder gọi các API hợp lệ.
- Persistence fixture tạo state theo schema/migration được hỗ trợ.

Nếu cần tạo dữ liệu không thể tạo qua API bình thường, ghi rõ đó là corrupted/legacy state và chỉ dùng cho test tương ứng. Đừng để các fixture bất thường trở thành defaults chung.

## 19. Quản lý ID và tính duy nhất

Test data thường cần ID duy nhất để tránh collision. Có thể dùng:

- ID generator riêng cho test invocation.
- UUID.
- Sequence trong database test schema.
- Prefix theo Run ID hoặc test namespace.
- Deterministic ID dựa trên test ID nếu isolation đảm bảo.

Nếu test cần reproducibility, không dùng random không ghi seed. Nếu ID random, lưu seed/ID trong report để tái hiện. Không dựa vào một ID hard-code dùng chung khi test chạy song song hoặc nhiều worker cùng database.

Factory nên nhận ID generator qua constructor hoặc context để test có thể kiểm soát. Tránh dùng static counter toàn JVM nếu test chạy forked process hoặc thứ tự không cố định.

## 20. Quản lý thời gian và random

Tránh gọi Instant.now() trực tiếp trong builder nếu thời gian là một phần của expected behavior. Thay vào đó:

~~~java
public final class SubscriptionBuilder {
    private Instant startedAt = Instant.parse("2026-01-01T00:00:00Z");
    private Instant expiresAt = Instant.parse("2027-01-01T00:00:00Z");

    public SubscriptionBuilder startingAt(Instant value) {
        this.startedAt = value;
        return this;
    }
}
~~~

Hoặc truyền Clock vào factory nếu cần tạo timestamp tương đối:

~~~java
public final class SubscriptionFixtures {
    private final Clock clock;

    public SubscriptionFixtures(Clock clock) {
        this.clock = clock;
    }

    public Subscription anActiveSubscription() {
        Instant now = clock.instant();
        return new Subscription(now.minus(Duration.ofDays(1)), now.plus(Duration.ofDays(30)));
    }
}
~~~

Dùng fixed clock trong test giúp kết quả ổn định. Với random data, truyền seed hoặc generator. Không tạo dữ liệu ngẫu nhiên không thể tái hiện mà không ghi lại seed và input.

## 21. Phân biệt builder cho domain object và request DTO

Domain object và request DTO có mục tiêu khác:

- Domain object thường phải giữ invariant.
- Request DTO có thể chứa dữ liệu chưa hợp lệ để test validation.
- Persistence entity có thể chứa ID/version do database quản lý.
- API response DTO phản ánh contract hiển thị.

Có thể dùng builder riêng:

~~~java
RegistrationRequest request = aRegistrationRequest()
    .withEmail("bad-address")
    .build();
~~~

~~~java
Customer customer = aCustomer()
    .withEmail("valid@example.test")
    .build();
~~~

Không dùng cùng một builder cho mọi representation chỉ vì field names giống nhau. Khi domain model và API contract thay đổi khác nhau, builder riêng giúp test phản ánh đúng boundary.

## 22. Factory cho database fixture

Factory lưu dữ liệu cần quy định:

- Repository hoặc test client được inject.
- Transaction boundary.
- Schema/tenant/namespace.
- Cleanup owner.
- Xử lý unique constraint.
- Quan hệ foreign key.
- Cách lấy ID sau persist.
- Hành vi khi lưu một phần thất bại.

Ví dụ:

~~~java
public final class CustomerFixtures {
    private final CustomerRepository repository;

    public CustomerFixtures(CustomerRepository repository) {
        this.repository = repository;
    }

    public Customer persistedActiveCustomer() {
        return repository.save(aCustomer().build());
    }
}
~~~

Tên persistedActiveCustomer() thể hiện có side effect. Nếu repository trả entity managed, test cần hiểu transaction/session lifecycle. Không lưu dữ liệu vào database trong method builder build().

## 23. Cleanup và transaction ownership

Factory persistent phải làm rõ ai cleanup:

- Transaction rollback sau mỗi test.
- Xóa record theo namespace/Run ID.
- Dùng schema/database riêng cho worker.
- Container hoặc database ephemeral.
- Fixture lifecycle được quản lý bởi extension/rule.

Không để factory tự xóa dữ liệu dùng chung mà không biết owner. Cũng không giả định rollback luôn xóa side effect ở external service, message broker hoặc file system.

Nếu test tạo message/event, cần cleanup queue/topic hoặc dùng namespace riêng. Cleanup nên idempotent và được gọi kể cả khi assertion fail.

## 24. Cô lập dữ liệu khi chạy song song

Khi nhiều test chạy đồng thời, factory nên tạo dữ liệu riêng:

- Namespace theo test invocation hoặc Run ID.
- Unique key cho record.
- Queue/topic riêng hoặc correlation key.
- Temporary directory riêng.
- Account/tenant riêng nếu cần.
- Cleanup chỉ xóa resource thuộc invocation đó.

Không dùng chung một customer mutable hoặc một order record cho nhiều test cùng sửa. Nếu có thể dùng chung read-only reference, bảo đảm nó immutable và không bị cleanup trước khi test khác hoàn tất.

Parallel safety cần được xác minh trong test suite thực tế, không chỉ suy ra từ việc factory là stateless.

## 25. Thiết kế factory không phụ thuộc thứ tự test

Một factory tốt không giả định test A chạy trước test B để tạo dữ liệu cho test B. Mỗi test phải khai báo và sở hữu precondition của mình.

Tránh:

~~~text
Test A creates customer 101
Test B expects customer 101
Test C updates customer 101
~~~

Ưu tiên:

~~~java
@Test
void customerCanUpdateOwnProfile() {
    Customer customer = customerFixtures.persistedActiveCustomer();
    // Hành động và assertion của test này.
}
~~~

Nếu cần dữ liệu seed chung bất biến, quản lý như test environment fixture có version và lifecycle riêng, không dựa vào side effect của test khác.

## 26. Kết hợp builder với JUnit 5

Có thể tạo helper trong test source và gọi trực tiếp trong test:

~~~java
class CustomerServiceTest {
    @Test
    void rejectsInactiveCustomer() {
        Customer customer = aCustomer()
            .withStatus(CustomerStatus.INACTIVE)
            .build();

        assertThrows(
            CustomerNotEligibleException.class,
            () -> service.placeOrder(customer)
        );
    }
}
~~~

Với dữ liệu dùng chung trong một class, @BeforeEach có thể tạo mới cho từng test:

~~~java
@BeforeEach
void setUp() {
    customer = aCustomer().build();
}
~~~

Dùng @BeforeAll chỉ khi resource thực sự immutable hoặc được cô lập và quản lý lifecycle rõ. Không dùng nó để tạo một entity mutable rồi chia sẻ giữa test methods.

## 27. Dùng ParameterizedTest với builder

Builder hữu ích khi cùng một test cần chạy nhiều biến thể:

~~~java
static Stream<Arguments> invalidEmails() {
    return Stream.of(
        Arguments.of("missing-at"),
        Arguments.of("missing-domain@"),
        Arguments.of("@missing-local.test")
    );
}

@ParameterizedTest
@MethodSource("invalidEmails")
void rejectsInvalidEmail(String email) {
    RegistrationRequest request = aRegistrationRequest()
        .withEmail(email)
        .build();

    assertThrows(
        ValidationException.class,
        () -> registrationService.register(request)
    );
}
~~~

Chỉ parameterize khi các trường hợp cùng kiểm tra một rule và có assertion tương tự. Nếu mỗi case có precondition hoặc expected behavior khác nhau đáng kể, tách test riêng để report dễ hiểu.

## 28. Named factory methods cho scenario phổ biến

Factory method nên đặt tên theo state hoặc business scenario:

~~~java
public final class OrderFixtures {
    public Order aPendingPaymentOrder(Customer customer) {
        return anOrder()
            .forCustomer(customer)
            .withStatus(OrderStatus.PENDING_PAYMENT)
            .build();
    }

    public Order aPaidOrder(Customer customer) {
        return anOrder()
            .forCustomer(customer)
            .withStatus(OrderStatus.PAID)
            .withPaidAt(FIXED_PAID_AT)
            .build();
    }
}
~~~

Không tạo quá nhiều method chỉ khác một giá trị nhỏ. Nếu số biến thể tăng nhanh, builder phù hợp hơn. Named factory method nên đại diện cho một scenario có ý nghĩa và được nhiều test sử dụng.

## 29. Tránh Object Mother phát triển thành thư viện khổng lồ

Object Mother thường bắt đầu với các method như aPremiumCustomer() hoặc anExpiredSubscription(). Khi mỗi test cần một biến thể mới, class có thể phình to với hàng trăm method gần giống nhau.

Dấu hiệu nên chuyển sang builder:

- Nhiều method chỉ khác một field.
- Test cần kết hợp tùy chỉnh tùy ý.
- Thay đổi defaults ảnh hưởng quá nhiều scenario.
- Tên method không thể diễn đạt hết tổ hợp trạng thái.
- Có nhiều object graph lồng nhau.

Có thể giữ một số named scenario ổn định ở factory, rồi dùng builder cho tùy chỉnh nhỏ. Không cần loại bỏ hoàn toàn Object Mother nếu nó làm test đọc dễ hơn.

## 30. Tránh builder quá linh hoạt và khó kiểm soát

Builder không nên cung cấp setter cho mọi field private/internal chỉ để test có thể tùy ý tạo bất kỳ state nào.

Quá linh hoạt có thể:

- Cho phép object vi phạm invariant.
- Tạo combination không hợp lệ.
- Che giấu dependency giữa field.
- Khiến defaults không còn đáng tin.
- Tăng chi phí bảo trì mỗi khi domain model đổi.

Chỉ expose những customization cần cho test. Với state đặc biệt, tạo named method có ngữ nghĩa rõ hoặc một builder chuyên biệt cho scenario đó.

## 31. Test chính builder và factory

Helper test cũng là code và có thể có bug. Nên có unit test cho các behavior quan trọng:

- Defaults tạo object hợp lệ.
- withX thực sự cập nhật field mong muốn.
- build() tạo instance mới.
- Nested collections không bị chia sẻ mutable ngoài ý muốn.
- Builder có thể build nhiều lần với kết quả độc lập.
- Factory tạo đúng quan hệ và trạng thái.
- Persistent factory lưu đúng schema/tenant và cleanup đúng scope.
- ID/time/random có thể điều khiển trong test.

Không cần viết test cho mọi getter/setter đơn giản nếu constructor/model đã được kiểm tra. Tập trung vào behavior có nguy cơ tạo fixture sai hoặc gây cross-test contamination.

## 32. Ví dụ kiểm tra builder không chia sẻ state

~~~java
@Test
void buildReturnsIndependentCustomers() {
    CustomerBuilder builder = aCustomer();

    Customer first = builder.build();
    Customer second = builder.build();

    assertNotSame(first, second);

    first.setName("Changed");
    assertEquals("Test Customer", second.getName());
}
~~~

Nếu Customer immutable, có thể không cần kiểm tra mutation; thay vào đó kiểm tra collection hoặc nested object được tạo độc lập. Test phải phản ánh đúng mutability của model, không ép model immutable chỉ để test builder dễ viết.

## 33. Đặt package và visibility phù hợp

Helper chỉ phục vụ một test class có thể đặt nested hoặc package-private. Helper dùng chung trong một module test có thể nằm trong src/test/java của module đó. Chỉ đưa helper vào shared test library khi nhiều module thực sự cần cùng semantics.

Nguyên tắc:

- Giữ helper gần test sử dụng nó.
- Không đưa test-only class vào production artifact.
- Không expose public API rộng nếu chỉ có một package dùng.
- Tránh dependency vòng giữa test modules.
- Version hóa shared test library nếu được nhiều repo/module sử dụng.
- Ghi owner cho helper có logic persistence hoặc external dependency.

Phạm vi code và phạm vi dữ liệu nên tương ứng. Một factory toàn module không nên âm thầm tạo dữ liệu cho module khác nếu không có hợp đồng rõ.

## 34. Migration từ setup rải rác sang builder/factory

Không cần thay toàn bộ test suite cùng lúc. Có thể chuyển theo từng vùng:

1. Tìm đoạn setup lặp lại.
2. Xác định defaults thực sự hợp lệ.
3. Chọn object phù hợp để có builder.
4. Chuyển một vài test đại diện.
5. So sánh behavior và assertion trước/sau refactor.
6. Tạo factory riêng nếu có graph/persistence setup lặp.
7. Xóa helper cũ khi không còn caller.
8. Chạy test liên quan và kiểm tra isolation.
9. Review tên method và phạm vi package.
10. Mở rộng dần theo nhu cầu.

Refactor test data không nên thay đổi behavior được kiểm tra. Giữ assertion và expected result ổn định để có thể phát hiện việc chuyển đổi vô tình làm thay đổi fixture.

## 35. Anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Static mutable object | Test phụ thuộc thứ tự | Tạo object mới mỗi invocation |
| Builder build() trả template | State bị chia sẻ | Tạo instance mới và copy collection |
| Defaults không hợp lệ | Test phải sửa quá nhiều field | Defaults theo invariant domain |
| Factory toàn cục | Coupling và scope mơ hồ | Factory theo module/scenario |
| Builder lưu persistence side effect | Khó biết dữ liệu được lưu lúc nào | Tách pure builder và persistent factory |
| Random không có seed | Khó tái hiện | Inject generator và ghi seed |
| Dùng now() trực tiếp | Time-dependent/flaky | Inject Clock hoặc fixed instant |
| Test phụ thuộc test khác | Order dependency | Mỗi test tự tạo precondition |
| Factory tạo graph quá lớn | Setup ẩn và chậm | Tạo đúng object test cần |
| Object Mother quá nhiều method | API phình to | Chuyển biến thể sang builder |
| Bypass invariant bằng reflection | Fixture không đại diện domain | Dùng domain API hoặc ghi rõ corrupted-state test |

## 36. Tích hợp builder/factory vào CI

Để test data ổn định trong CI:

- Dữ liệu mặc định phải deterministic.
- Random seed và generated ID phải được lưu khi cần tái hiện.
- Factory persistent phải cô lập theo worker/run.
- Cleanup phải chạy khi test fail hoặc bị cancel.
- Không chia sẻ mutable fixture giữa parallel test.
- Test data version/schema phải tương thích với build.
- Không dùng dữ liệu production có thông tin nhạy cảm.
- Báo cáo nên ghi fixture ID, seed, namespace và factory version nếu hữu ích.
- Thay đổi shared builder/factory cần chạy test của các module phụ thuộc.

CI nên phân biệt lỗi fixture setup với product assertion failure. Nếu factory không tạo được dữ liệu, test cần được báo setup/blocked phù hợp thay vì tạo ra một failure nghiệp vụ gây hiểu nhầm.

## 37. Checklist review Test Data Builder và Factory

~~~markdown
# Test data builder and factory checklist

## Builder design
- [ ] Defaults hợp lệ theo invariant domain
- [ ] Method name thể hiện ý định
- [ ] build() tạo object mới
- [ ] Nested collection/reference không bị chia sẻ mutable ngoài ý muốn
- [ ] Có thể build nhiều lần với kết quả độc lập
- [ ] Invalid data được tạo có chủ đích

## Factory scope
- [ ] Factory thuộc đúng test module/domain
- [ ] Pure creation tách khỏi persistence side effect
- [ ] Named scenario phản ánh business state rõ
- [ ] Không tạo object graph lớn hơn nhu cầu test
- [ ] Có owner và dependency rõ ràng

## Isolation and lifecycle
- [ ] Không có mutable static fixture dùng chung
- [ ] ID, time và random có thể kiểm soát
- [ ] Mỗi test sở hữu precondition của nó
- [ ] Parallel run có namespace/resource riêng
- [ ] Cleanup và transaction ownership rõ

## Maintainability and CI
- [ ] Helper nằm trong test source phù hợp
- [ ] Shared helper có caller thực tế và owner
- [ ] Builder/factory behavior quan trọng có test
- [ ] Fixture không chứa production secret/PII
- [ ] CI report đủ metadata để tái hiện
~~~

Checklist nên được điều chỉnh theo domain model, persistence technology và framework. Những mục không áp dụng cần ghi rõ lý do.

## 38. Nguyên tắc kết luận

Test Data Builder giúp tạo một object rõ ràng bằng defaults hợp lệ và các tùy chỉnh có chủ đích. Test Data Factory tổ chức việc tạo scenario hoặc dữ liệu theo một phạm vi cụ thể, có thể phối hợp nhiều builder và persistence dependency. Hai kỹ thuật nên bổ sung cho nhau: builder xử lý cấu trúc object; factory xử lý context, quan hệ và lifecycle của fixture.

Thiết kế tốt cần bảo đảm mỗi test có dữ liệu độc lập, defaults deterministic, ID/time/random có thể kiểm soát, collection không rò mutable state, persistence side effect được thể hiện rõ và cleanup có owner. Giữ builder gần model/test domain, factory gần module sử dụng; chỉ tạo shared test library khi có nhu cầu thật.

Chuỗi thiết kế nên duy trì từ **test intent → required state → valid defaults → builder customization → scoped factory/scenario → isolated fixture lifecycle → assertion/evidence → cleanup**. Khi phạm vi và ownership rõ ràng, test ngắn hơn nhưng vẫn minh bạch, ổn định khi chạy song song và dễ refactor cùng domain model.

