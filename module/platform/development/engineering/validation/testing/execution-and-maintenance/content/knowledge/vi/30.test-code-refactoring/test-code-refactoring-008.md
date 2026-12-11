# Tách hỗ trợ test dùng chung khỏi mã ứng dụng

Khi nhiều test cần cùng builder, factory, fixture loader, fake service hoặc helper khởi tạo môi trường, nhóm thường muốn tái sử dụng chúng. Nếu đặt các tiện ích này trong mã ứng dụng chỉ để test có thể import, ranh giới giữa production và test bị mờ: dependency test có thể đi vào artifact phát hành, helper thử nghiệm trở thành API ngoài ý muốn và mã ứng dụng phải mang những lớp không phục vụ runtime.

**Test support dùng chung nên nằm trong source set hoặc module dành cho test, với dependency scope và quyền sở hữu rõ ràng.** Mã production chỉ chứa domain behavior, interface và abstraction mà ứng dụng thực sự cần khi chạy. Mã test support có thể phụ thuộc vào production model để tạo dữ liệu, nhưng production không được phụ thuộc ngược vào test support.

Bài này hướng dẫn xác định ranh giới đó, chọn source set hay module riêng, cấu hình Gradle và Maven, thiết kế API test support, quản lý fixture và resource lifecycle, kiểm soát dependency, migration từ helper đang nằm trong mã ứng dụng và xác minh artifact trong CI/CD. Nội dung gắn với hoạt động tổ chức và vận hành kiểm thử: dữ liệu, môi trường, cấu hình, bằng chứng và tính tái lập của test run.

## 1. Vì sao phải tách test support khỏi mã ứng dụng?

Test support thường bắt đầu từ một nhu cầu nhỏ: tạo customer mặc định, dựng JWT giả, khởi tạo database fixture hoặc chờ message trong queue. Khi nhiều test cần cùng tiện ích, helper được chia sẻ. Nếu nhóm đặt helper trong `src/main`, nó được biên dịch cùng production code và có thể xuất hiện trong artifact phát hành.

Những hệ quả thường gặp:

- Production artifact chứa builder, fake hoặc fixture loader chỉ dành cho test.
- Dependency như JUnit, Mockito hoặc thư viện tạo dữ liệu có nguy cơ đi vào dependency graph runtime.
- Người dùng ứng dụng nhìn thấy các class test-only như một phần API.
- Thay đổi test helper có thể làm production build thay đổi không cần thiết.
- Package production bị lẫn lộn giữa domain behavior và test setup.
- Mã ứng dụng có thể vô tình gọi test helper vì class đã sẵn trên compile classpath.
- Security review và dependency audit khó phân biệt dependency runtime với dependency test.
- Test support không có owner hoặc phạm vi rõ, rồi phát triển thành thư viện tiện ích toàn cục.

Tách riêng giúp giữ production artifact nhỏ và đúng mục đích, đồng thời cho phép test support phát triển theo nhu cầu kiểm thử mà không làm thay đổi API runtime.

## 2. Phân biệt production code, test code và test support

| Loại mã | Mục đích | Vị trí thường dùng |
|---|---|---|
| Production code | Logic ứng dụng, domain model, API và abstraction cần ở runtime | `src/main/java` hoặc source set production |
| Test code | Test case, assertion, test-specific setup | `src/test/java` |
| Test support | Builder, factory, fixture, fake, extension và helper dùng chung cho test | `src/test/java`, `src/testFixtures/java` hoặc module test-support |
| Test resource | Dataset, schema, stub response, certificate giả và cấu hình test | `src/test/resources` hoặc resource source set tương ứng |
| Production resource | Cấu hình và tài nguyên cần khi ứng dụng chạy | `src/main/resources` |

Một helper chỉ được test gọi không cần nằm trong production code. Một interface như `PaymentGateway` có thể thuộc production nếu ứng dụng cần abstraction đó để thực hiện thanh toán; fake implementation của interface dùng trong test thuộc test support.

Ranh giới dựa trên mục đích và lifecycle, không chỉ dựa trên tên class. Một class có chữ Test trong tên vẫn có thể là production code nếu được ứng dụng sử dụng khi chạy; ngược lại, một factory tạo domain entity vẫn là test support nếu chỉ phục vụ fixture.

## 3. Quy tắc phụ thuộc một chiều

Dependency direction cần rõ:

~~~text
Production application
        ^
        | test code có thể sử dụng
        |
Test code / Test support
~~~

Test support có thể import domain model, production API hoặc repository contract để dựng dữ liệu. Production source set không được import package test support hoặc phụ thuộc vào artifact test-only.

Các quy tắc cần giữ:

- Production code không import class trong `src/test`, `src/testFixtures` hoặc module test-support.
- Production dependency graph không chứa JUnit, Mockito, AssertJ, Testcontainers hay thư viện test-only.
- Test code có thể dùng production API và test support.
- Shared test-support module chỉ được các consumer dùng trong test scope.
- Không tạo vòng phụ thuộc giữa module ứng dụng và module test support.
- Test support không nên kéo theo toàn bộ application runtime nếu chỉ cần một domain module.

Nếu production thật sự cần một abstraction để thay thế dependency trong runtime, abstraction đó thuộc production. Test fake hoặc stub thực thi abstraction mới thuộc test support.

## 4. Chọn source set hay module riêng

| Cách tổ chức | Khi phù hợp | Ưu điểm | Hạn chế |
|---|---|---|---|
| Helper trong `src/test/java` | Chỉ một module hoặc một nhóm test dùng | Đơn giản, không thêm module | Không chia sẻ tự nhiên sang module khác |
| Test fixtures source set | Nhiều module cần dùng fixture của một module | Có variant riêng, tách khỏi main artifact | Phụ thuộc build tool và cấu hình |
| Module test-support riêng | Nhiều module/repository dùng chung helper | Có version, owner và dependency rõ | Cần quản lý release và compatibility |

Bắt đầu bằng phạm vi nhỏ nhất đáp ứng nhu cầu. Không tạo shared library chỉ vì có hai helper giống nhau. Chỉ tách thành module khi có nhiều consumer thực tế và semantics cần được dùng chung.

## 5. Giữ helper cục bộ nếu chỉ có một consumer

Nếu builder chỉ được một test class sử dụng, có thể đặt package-private trong cùng package test hoặc nested helper. Nếu nhiều test trong một module dùng chung, đặt trong test source set của module đó.

Ví dụ:

~~~text
customer-service/
  src/
    main/
      java/
        com/acme/customer/CustomerService.java
    test/
      java/
        com/acme/customer/
          CustomerServiceTest.java
          CustomerFixtures.java
          CustomerBuilder.java
~~~

Cách này giữ helper gần test sử dụng và không làm phát sinh artifact dùng chung. Khi có module thứ hai cần cùng helper, đánh giá xem nên chuyển sang test fixtures source set hay module riêng.

## 6. Tổ chức package cho test support

Package nên thể hiện domain và mục đích:

~~~text
com.acme.customer
com.acme.customer.testsupport
com.acme.checkout.testfixtures
com.acme.testing.http
~~~

Tránh đặt mọi helper vào package chung như `com.acme.util` hoặc `common`. Package quá rộng làm người dùng khó biết helper thuộc domain nào, ai sở hữu và dependency nào cần thiết.

Một package test support có thể chứa:

- Builder và factory.
- Fixture loader và cleanup utility.
- Fake implementation của production port.
- JUnit extension hoặc parameter resolver.
- Test clock, deterministic ID generator.
- Stub server client hoặc test data reader.

Không gom các helper không liên quan chỉ vì chúng đều được gọi từ test.

## 7. Gradle: tách helper trong test source set

Trong một Gradle module, code test thông thường nằm ở `src/test/java`. Gradle biên dịch source set này riêng với `src/main/java`, và dependency trong `testImplementation` không được đưa vào production runtime configuration.

Ví dụ:

~~~text
customer-domain/
  src/main/java/
  src/test/java/
    com/acme/customer/CustomerBuilder.java
    com/acme/customer/CustomerTest.java
~~~

Cấu hình dependency:

~~~kotlin
plugins {
    id("java-library")
}

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.11.0")
    testImplementation("org.assertj:assertj-core:3.26.3")
}
~~~

Phiên bản chỉ là ví dụ; dự án cần dùng version catalog hoặc dependency management đang được quản lý. Chỉ cần helper trong cùng module thì không phải tạo thêm source set.

## 8. Gradle: dùng Java Test Fixtures cho helper được module khác chia sẻ

Gradle có plugin `java-test-fixtures` để tạo source set test fixtures riêng. Đây là lựa chọn phù hợp khi các module khác cần dùng builder, factory hoặc fake do một module sở hữu.

Trong module cung cấp fixture:

~~~kotlin
plugins {
    id("java-library")
    id("java-test-fixtures")
}

dependencies {
    testFixturesApi("org.junit.jupiter:junit-jupiter-api:5.11.0")
    testFixturesImplementation("org.assertj:assertj-core:3.26.3")
}
~~~

Đặt helper trong:

~~~text
customer-domain/
  src/main/java/
  src/test/java/
  src/testFixtures/java/
    com/acme/customer/CustomerBuilder.java
    com/acme/customer/CustomerFixtures.java
~~~

Module tiêu thụ dùng fixture trong test:

~~~kotlin
dependencies {
    testImplementation(testFixtures(project(":customer-domain")))
}
~~~

Fixture source set được biên dịch và đóng gói theo variant test fixtures riêng. Consumer khai báo fixture ở test dependency configuration, nhờ vậy production compile/runtime không cần phụ thuộc vào fixture variant.

`testFixturesApi` dùng cho dependency mà API fixture công khai cần consumer nhìn thấy; `testFixturesImplementation` dùng cho dependency nội bộ của fixture implementation. Chọn cấu hình đúng để tránh lộ dependency không cần thiết.

## 9. Gradle: khi nào không nên dùng Test Fixtures plugin?

Không phải mọi helper đều cần `java-test-fixtures`.

Không cần plugin nếu:

- Chỉ một module sử dụng helper.
- Helper quá nhỏ và chỉ phục vụ một test class.
- Không có nhu cầu chia sẻ source fixture sang consumer module.
- Fixture cần dependency hoặc lifecycle đặc biệt chưa được mô hình hóa tốt trong source set hiện tại.

Cũng cần kiểm tra phiên bản Gradle và plugin đang dùng trước khi áp dụng. Với multi-project build, xác minh consumer nhận đúng fixture variant và dependency không bị thêm vào production configuration.

Nếu helper được chia sẻ qua nhiều repository hoặc cần version độc lập, một module test-support riêng có thể rõ ràng hơn source set gắn với một module.

## 10. Maven: tạo module test-support riêng

Maven không có source set test fixtures tương đương hoàn toàn với Gradle. Với multi-module Maven project, cách rõ ràng là tạo module test-support có artifact riêng, chỉ được consumer khai báo ở scope `test`.

Ví dụ cấu trúc:

~~~text
project/
  pom.xml
  customer-domain/
    pom.xml
    src/main/java/
  customer-test-support/
    pom.xml
    src/main/java/
  checkout-service/
    pom.xml
    src/main/java/
    src/test/java/
~~~

Module `customer-test-support` có thể phụ thuộc vào `customer-domain` để tạo fixture. Consumer test khai báo:

~~~xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>customer-test-support</artifactId>
    <version>1.0.0</version>
    <scope>test</scope>
</dependency>
~~~

Vì dependency ở scope `test`, artifact test-support được dùng khi compile/test của consumer, không nằm trong runtime dependency của ứng dụng consumer. Tuy nhiên, cần kiểm tra effective POM và dependency tree để chắc không có khai báo compile/runtime khác kéo artifact vào production.

## 11. Maven: dùng test-jar khi cần chia sẻ test classes

Một lựa chọn khác là đóng gói test classes thành artifact có classifier `tests` bằng Maven JAR Plugin. Consumer có thể khai báo dependency kiểu test-jar với scope test.

Ví dụ cấu hình tạo test JAR:

~~~xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-jar-plugin</artifactId>
    <version>3.4.2</version>
    <executions>
        <execution>
            <goals>
                <goal>test-jar</goal>
            </goals>
        </execution>
    </executions>
</plugin>
~~~

Consumer khai báo:

~~~xml
<dependency>
    <groupId>com.acme</groupId>
    <artifactId>customer-domain</artifactId>
    <version>1.0.0</version>
    <type>test-jar</type>
    <classifier>tests</classifier>
    <scope>test</scope>
</dependency>
~~~

Test JAR có thể hữu ích khi muốn tái sử dụng test classes từ module hiện có. Tuy nhiên, cần quản lý dependency mà các test classes đó sử dụng: test dependencies của module nguồn không tự động trở thành dependency API phù hợp cho consumer trong mọi cấu hình. Consumer có thể phải khai báo riêng JUnit, assertion library hoặc dependency khác. Kiểm tra dependency graph và classpath thực tế trước khi chuẩn hóa cách này.

Nếu test support cần API và versioning ổn định cho nhiều consumer, module test-support riêng thường dễ quản lý hơn.

## 12. Dependency scope cần được kiểm tra

| Dependency | Nơi khai báo thường dùng | Có được vào production runtime? |
|---|---|---|
| JUnit Jupiter | Gradle `testImplementation`, Maven `test` | Không |
| Mockito | Gradle `testImplementation`, Maven `test` | Không |
| AssertJ | Gradle `testImplementation`, Maven `test` | Không |
| Testcontainers | Test configuration/scope | Không |
| Test fixture library | Test fixtures variant hoặc test scope | Không |
| Logging/API thật của ứng dụng | Production dependency nếu runtime cần | Có |
| Fake service chỉ dùng test | Test support | Không |

Đừng dựa vào tên configuration mà không kiểm tra resolved graph. Một module test-support riêng có thể có compile dependency của chính nó; consumer vẫn phải phụ thuộc vào module đó bằng test scope để tránh đưa nó vào runtime của consumer.

## 13. Không đưa JUnit hoặc Mockito vào production chỉ để helper biên dịch

Một dấu hiệu ranh giới bị sai là production source import:

~~~java
import org.junit.jupiter.api.Assertions;
import org.mockito.Mockito;
~~~

Production code không nên dùng assertion hoặc mocking framework. Nếu một helper trong `src/main` cần JUnit để hoạt động, helper đó có khả năng thuộc test support.

Nếu ứng dụng cần thay thế dependency thật ở runtime, hãy tạo production interface hoặc abstraction phù hợp. Ví dụ, service có thể nhận `Clock` qua constructor; test truyền fixed clock. `Clock` là dependency hợp lệ trong production vì ứng dụng cần thời gian; fixed clock implementation hoặc fixture configuration dành cho test có thể ở test support.

## 14. Phân biệt production abstraction với test fake

Không nên chuyển mọi interface sang test source set. Interface thuộc production nếu nó mô tả một boundary mà ứng dụng cần, chẳng hạn:

- Payment gateway.
- Message publisher.
- Clock/time provider.
- File/object storage.
- External identity provider.

Fake implementation thuộc test support nếu chỉ dùng để kiểm thử:

~~~java
public final class InMemoryPaymentGateway implements PaymentGateway {
    private final List<PaymentRequest> requests = new ArrayList<>();

    @Override
    public PaymentResult charge(PaymentRequest request) {
        requests.add(request);
        return PaymentResult.approved(request.reference());
    }

    public List<PaymentRequest> requests() {
        return List.copyOf(requests);
    }
}
~~~

Production module định nghĩa `PaymentGateway`; test-support cung cấp `InMemoryPaymentGateway`. Production không được import fake hoặc dùng nó làm implementation mặc định ngoài test.

## 15. Builder và factory dùng chung thuộc test support

Nếu nhiều module cần tạo cùng một domain object, có thể cung cấp builder trong test fixtures:

~~~java
public final class CustomerBuilder {
    private String name = "Test Customer";
    private CustomerStatus status = CustomerStatus.ACTIVE;

    public CustomerBuilder withName(String value) {
        this.name = Objects.requireNonNull(value);
        return this;
    }

    public CustomerBuilder withStatus(CustomerStatus value) {
        this.status = Objects.requireNonNull(value);
        return this;
    }

    public Customer build() {
        return new Customer(name, status);
    }
}
~~~

Builder này chỉ tạo object trong memory. Nếu cần lưu database, dùng fixture factory riêng có repository dependency và method name thể hiện side effect. Không đặt repository, HTTP client hoặc Testcontainers lifecycle vào builder chỉ để tiện gọi một method.

## 16. Fixture factory không nên che giấu side effect

Một helper có tên `aCustomer()` nên thường chỉ trả object. Một helper có tên `persistedCustomer()` có thể lưu database. Tên API cần làm rõ điều gì xảy ra.

Ví dụ:

~~~java
Customer customer = aCustomer().withStatus(ACTIVE).build();
Customer saved = customerFixtures.persistedActiveCustomer();
CheckoutEnvironment environment = checkoutFixtures.startIsolatedEnvironment();
~~~

Ba method trên có mức side effect khác nhau. Người đọc cần nhận ra việc nào chỉ tạo object, việc nào ghi dữ liệu, việc nào cấp phát resource. Ghi rõ transaction boundary, cleanup owner và cách lấy evidence cho các fixture có side effect.

## 17. Tách test environment helper khỏi application bootstrap

Một số helper cần khởi động database, message broker, mock server hoặc container. Những helper này thuộc test infrastructure và không nên nằm trong application bootstrap package.

Ví dụ:

~~~text
test-support/
  database/
    DatabaseContainerExtension.java
  messaging/
    EmbeddedBrokerFixture.java
  http/
    StubServerFixture.java
  clock/
    FixedClock.java
~~~

Test environment helper cần có lifecycle rõ: ai start, ai stop, khi nào ready, timeout bao lâu, log/port được lưu ở đâu và cleanup hoạt động khi test fail/cancel ra sao.

Không tạo một helper khởi động mọi dependency cho tất cả test nếu mỗi test chỉ cần một phần. Chọn resource theo scope để giảm thời gian và giảm failure dây chuyền.

## 18. Quản lý resource lifecycle

Với resource có trạng thái bên ngoài JVM, cần xác định:

- Scope: test method, class, suite, worker hay build.
- Startup readiness condition.
- Timeout và retry policy.
- Port/namespace/schema riêng.
- Cleanup owner.
- Hành vi khi startup thất bại.
- Hành vi khi test bị cancel hoặc JVM kết thúc bất thường.
- Log và diagnostic evidence cần giữ.

Ví dụ, container có thể dùng chung trong một test class nếu dữ liệu mỗi method được reset và test không mutate cấu hình container. Database schema hoặc queue cần namespace riêng khi test chạy song song. Không chia sẻ một resource mutable chỉ vì nó khởi động chậm.

## 19. Giữ test support deterministic và có thể tái hiện

Test support cần hỗ trợ reproducibility:

- Fixed clock hoặc clock injection.
- ID generator có thể kiểm soát.
- Random seed được truyền và lưu.
- Fixture defaults không phụ thuộc locale/timezone của máy.
- Dataset có version.
- External dependency được stub hoặc sandbox có contract rõ.
- Resource name có namespace theo run/test.
- Cleanup không phụ thuộc thứ tự test.

Không gọi `Instant.now()` hoặc random generator toàn cục trong builder nếu giá trị đó ảnh hưởng assertion mà không có cách ghi lại. Test support nên nhận dependency qua constructor/context để test điều khiển được.

## 20. Không chia sẻ mutable state giữa các test

Shared support class có thể stateless, nhưng object mà nó tạo ra vẫn có thể mutable. Mỗi test nên nhận object mới và collection riêng.

Tránh:

~~~java
public final class SharedFixtures {
    public static final Customer CUSTOMER = new Customer("Shared");
}
~~~

Ưu tiên:

~~~java
public final class CustomerFixtures {
    public Customer aCustomer() {
        return new Customer("Test Customer");
    }
}
~~~

Nếu dùng chung immutable constant, xác minh toàn bộ object graph bất biến. Với persistent data, dùng transaction rollback, namespace riêng hoặc schema riêng; không để test này mutate record mà test khác đang đọc.

## 21. Tránh module test-support phụ thuộc ngược vào consumer

Một kiến trúc dễ quản lý:

~~~text
customer-domain
      ^
      |
customer-test-support
      ^
      |
checkout-service test
~~~

`customer-test-support` có thể phụ thuộc vào `customer-domain`. `checkout-service` dùng cả hai trong test classpath. Nhưng `customer-test-support` không nên phụ thuộc vào `checkout-service`, vì điều đó tạo vòng phụ thuộc hoặc buộc module dùng chung biết chi tiết consumer.

Nếu một fixture cần behavior riêng của checkout, đặt fixture đó trong checkout module hoặc tạo abstraction test-only phù hợp. Không kéo consumer-specific logic vào shared support chỉ để tránh vài dòng setup.

## 22. Giữ API test support nhỏ và có chủ đích

Shared test support sẽ được nhiều test phụ thuộc. Thay đổi defaults hoặc semantics có thể làm hỏng nhiều consumer cùng lúc. Vì vậy:

- Chỉ expose method có nhu cầu sử dụng thực tế.
- Ưu tiên API nhỏ và dễ hiểu.
- Dùng tên biểu đạt business state.
- Không public mọi class nội bộ.
- Không tạo helper tổng quát hóa quá sớm.
- Ghi rõ side effect và ownership.
- Tránh trả object mutable dùng chung.
- Xóa API lỗi thời khi đã migrate consumer.

Không biến module test-support thành nơi chứa mọi tiện ích chưa biết đặt đâu. Nếu helper không cùng domain hoặc không cùng lifecycle, giữ nó ở module sở hữu.

## 23. Versioning và tương thích của shared test support

Nếu module test-support được nhiều module hoặc repository dùng, thay đổi có thể ảnh hưởng hàng loạt test.

Cần quản lý:

- Version của artifact.
- Tương thích với version production model.
- Dependency constraints.
- Changelog cho thay đổi API/defaults.
- Consumer migration.
- Deprecation nếu đổi method.
- Release cùng build hay độc lập.
- Ownership và reviewer.

Nếu builder đổi default status từ ACTIVE sang PENDING, nhiều test có thể thay đổi behavior mà không có sửa trực tiếp trong test. Thay đổi defaults cần được review như thay đổi contract của test support.

Ưu tiên explicit customization trong test quan trọng nếu default có khả năng thay đổi theo domain. Đừng dựa vào default ngầm cho business condition mà test đang kiểm tra.

## 24. Tránh helper dùng chung làm mất ý nghĩa test

Một helper quá lớn có thể rút gọn test thành:

~~~java
@Test
void completesCheckout() {
    checkoutFixtures.aSuccessfulCheckout();
    // Không còn rõ test thực sự kiểm tra điều gì.
}
~~~

Nếu test đang kiểm tra checkout, hãy giữ hành động và assertion trong test:

~~~java
CheckoutScenario scenario = checkoutFixtures.aPendingOrder();

PaymentResult result = checkoutService.pay(scenario.order());

assertThat(result.status()).isEqualTo(APPROVED);
assertThat(orderRepository.findById(scenario.order().id()).status())
    .isEqualTo(PAID);
~~~

Helper nên giảm setup noise, không che mất hành vi quan trọng. Một người review cần nhìn thấy trigger và oracle mà test đang xác minh.

## 25. Test support cần được kiểm thử như code

Shared builder, factory và extension có thể gây lỗi hàng loạt nếu defaults hoặc lifecycle sai. Kiểm tra các behavior có rủi ro:

- Builder tạo object mới mỗi lần.
- Defaults thỏa invariant.
- Nested collection không bị chia sẻ mutable ngoài ý muốn.
- Factory tạo đúng quan hệ và state.
- Persistent fixture lưu đúng tenant/schema.
- Cleanup chỉ xóa resource do invocation sở hữu.
- Extension giải phóng resource sau failure/cancellation.
- Fixed clock và seed thực sự điều khiển được.
- API công khai không kéo dependency production ngoài ý muốn.

Không cần test từng getter đơn giản. Ưu tiên test semantics dùng chung và các behavior có side effect.

## 26. Kiểm tra dependency graph và production artifact

Sau khi tách, xác minh cả source dependency và artifact thực tế.

Cần kiểm tra:

- Production source không import test support package.
- Production compile/runtime graph không có test libraries.
- Jar production không chứa class trong package test support.
- Test-support artifact chỉ được consumer dùng trong test scope.
- Không có dependency cycle.
- Dependency test fixtures được resolve đúng variant.
- Test resources không bị đóng gói vào production artifact.
- License/security scan không bị thêm dependency ngoài ý muốn.

Không chỉ dựa vào việc build xanh. Build có thể thành công dù test support đã bị kéo nhầm vào runtime dependency.

## 27. Các lệnh kiểm tra Gradle

Một số lệnh hữu ích:

~~~bash
./gradlew :customer-domain:dependencies --configuration runtimeClasspath
./gradlew :checkout-service:dependencies --configuration testRuntimeClasspath
./gradlew :customer-domain:jar
./gradlew :checkout-service:test
~~~

Kiểm tra artifact:

~~~bash
jar tf customer-domain/build/libs/customer-domain.jar
~~~

Xác minh production jar không chứa package test fixtures hoặc class test-only. Với fixture variant, kiểm tra outgoing variants và resolved test dependency để bảo đảm consumer nhận đúng artifact.

Tên task và configuration có thể khác theo plugin, module và build convention của dự án.

## 28. Các lệnh kiểm tra Maven

Một số lệnh hữu ích:

~~~bash
mvn -pl customer-domain -am package
mvn -pl checkout-service -am test
mvn -pl checkout-service dependency:tree -Dscope=runtime
mvn -pl checkout-service dependency:tree -Dscope=test
~~~

Kiểm tra nội dung JAR:

~~~bash
jar tf customer-domain/target/customer-domain-1.0.0.jar
~~~

Đối chiếu runtime tree và test tree. Nếu dùng test-jar, kiểm tra classifier artifact, consumer test classpath và dependencies cần thiết. Nếu dùng module test-support, kiểm tra module đó không được kéo vào runtime scope của ứng dụng.

## 29. Quy trình chuyển helper từ production sang test support

Thực hiện từng bước để tránh thay đổi behavior:

1. Tìm helper test-only đang nằm trong production source.
2. Tìm tất cả caller trong production và test.
3. Xác nhận production không cần helper ở runtime.
4. Chọn source set hoặc module sở hữu helper mới.
5. Di chuyển class và cập nhật package/import.
6. Chuyển dependency test-only sang test scope.
7. Cập nhật test consumer.
8. Xóa import hoặc dependency ngược khỏi production.
9. Chạy test liên quan và build production artifact.
10. Kiểm tra dependency graph và nội dung JAR.
11. Xóa class cũ khi không còn caller.
12. Ghi migration và owner cho shared support.

Không xóa class cũ trước khi xác minh mọi caller đã chuyển. Không giữ adapter production chỉ để duy trì test helper nếu không có caller production hợp lệ.

## 30. Phân biệt refactor test support với thay đổi production API

Trong migration, có thể phát hiện một abstraction cần được đưa vào production. Ví dụ, application hiện gọi system clock trực tiếp nên test khó kiểm soát thời gian. Khi đó, có thể refactor production để inject `Clock`.

Đó là thay đổi thiết kế production có chủ đích. Phần abstraction thuộc production vì runtime cần nó; fixed clock và helper cấu hình clock trong test thuộc test support.

Không chuyển test-only class sang production chỉ vì test không inject được dependency. Hãy xác định nhu cầu runtime thực sự trước khi thay đổi architecture.

## 31. Tổ chức CI/CD cho shared test support

Khi test support thay đổi, CI cần kiểm tra consumer bị ảnh hưởng:

- Build module sở hữu support.
- Chạy unit test cho builder/factory/extension.
- Chạy test của module tiêu thụ trực tiếp.
- Chạy các contract/integration test có fixture liên quan.
- Kiểm tra dependency graph production.
- Kiểm tra artifact production.
- Kiểm tra parallel execution và cleanup nếu có resource.
- Lưu build ID, artifact version và test report.

Với shared library nhiều consumer, có thể dùng impact-based test selection nhưng cần biết chính xác consumer graph. Nếu không đủ metadata, chạy tập regression rộng hơn theo policy.

## 32. Điều tra failure liên quan đến test support

Khi test fail sau khi đổi shared helper, xác định failure thuộc nhóm nào:

- Production behavior thay đổi.
- Builder defaults đổi.
- Factory tạo sai state hoặc relationship.
- Fixture persist vào sai schema/tenant.
- Cleanup xóa nhầm hoặc không xóa.
- Dependency version khác nhau.
- Test resource không được đóng.
- Consumer dùng API cũ hoặc assumptions cũ.

So sánh trước/sau theo build, fixture values, data version, test order và dependency tree. Không kết luận product defect chỉ từ test setup exception; cũng không gán mọi lỗi cho fixture khi assertion cho thấy behavior sản phẩm sai.

Giữ evidence đã sanitize, run ID, test ID, factory version và seed nếu có.

## 33. Anti-pattern khi chia sẻ test support

| Anti-pattern | Hệ quả | Cách cải thiện |
|---|---|---|
| Đặt test helper trong `src/main` | Test-only code đi vào production artifact | Chuyển sang test source set/fixture/module |
| Production import test package | Dependency direction bị đảo | Đưa abstraction runtime cần vào production, fake ở test |
| Một module common cho mọi helper | Scope và ownership mơ hồ | Chia theo domain/lifecycle |
| Factory ẩn persistence side effect | Khó biết dữ liệu được tạo ở đâu | Đặt tên và inject dependency rõ |
| Shared mutable fixture | Test phụ thuộc thứ tự | Tạo object/namespace riêng |
| Test support phụ thuộc consumer | Dependency cycle | Đặt helper gần consumer hoặc đảo dependency qua contract |
| Public API quá rộng | Khó version và bảo trì | Expose API tối thiểu |
| Test-jar thiếu dependency | Consumer compile/test fail | Quản lý dependency tường minh hoặc dùng module riêng |
| Chỉ kiểm tra build xanh | Test support có thể lọt vào runtime | Kiểm tra graph và JAR |

## 34. Checklist review ranh giới test support

~~~markdown
# Test support separation checklist

## Ownership and architecture
- [ ] Helper chỉ phục vụ test được xác định
- [ ] Source set/module sở hữu helper rõ ràng
- [ ] Production không import test support
- [ ] Không có dependency cycle
- [ ] Helper được đặt gần domain và consumer phù hợp

## Build and dependencies
- [ ] Test-only libraries nằm trong test scope
- [ ] Gradle test fixtures variant hoặc Maven test-support artifact được resolve đúng
- [ ] Production runtime dependency graph không chứa test libraries
- [ ] Production JAR không chứa test-only classes/resources
- [ ] Test-jar dependencies được khai báo đầy đủ nếu sử dụng

## API and lifecycle
- [ ] Builder/factory có API nhỏ và tên rõ
- [ ] Pure creation tách khỏi persistence side effect
- [ ] Fixture có transaction/resource owner
- [ ] Cleanup chạy khi test fail/cancel
- [ ] Data/ID/time/random deterministic và cô lập

## Validation and maintenance
- [ ] Test support behavior quan trọng có test
- [ ] Consumer tests đã được cập nhật
- [ ] Parallel execution được kiểm tra nếu áp dụng
- [ ] CI lưu build, dependency và test evidence
- [ ] Owner/versioning/changelog rõ cho shared artifact
~~~

Điều chỉnh checklist theo build tool, số lượng module và loại resource của hệ thống. Mục không áp dụng cần có lý do.

## 35. Nguyên tắc kết luận

Tách hỗ trợ test dùng chung khỏi mã ứng dụng bằng cách đặt đúng source set hoặc module, giữ dependency một chiều và khai báo test scope rõ ràng. Helper chỉ phục vụ một module có thể ở `src/test`; fixture được nhiều module dùng có thể ở Gradle `src/testFixtures` hoặc một module test-support riêng. Maven có thể dùng module test-support với dependency scope `test`, hoặc test-jar khi đã quản lý rõ dependency của test classes.

Production chỉ nên chứa abstraction mà ứng dụng thật sự cần ở runtime. Builder, factory, fake, fixture loader, JUnit extension và helper khởi tạo test environment thuộc test support nếu chúng chỉ phục vụ kiểm thử. Mỗi fixture cần owner, phạm vi, dữ liệu deterministic, resource lifecycle và cleanup rõ ràng.

Chuỗi kiến trúc cần giữ từ **production contract → test source set/module → scoped test support API → isolated fixture/environment → test execution → evidence → cleanup**. Khi dependency graph và ownership minh bạch, test support có thể được tái sử dụng mà không làm phình production artifact, giảm nguy cơ rò dependency và giúp test ổn định hơn trong CI/CD.

