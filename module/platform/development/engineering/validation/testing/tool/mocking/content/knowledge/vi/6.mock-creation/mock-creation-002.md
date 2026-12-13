# Khởi tạo `@Mock` bằng `MockitoExtension`

## 1. Vì sao nên để JUnit 5 khởi tạo mock?

Trong unit test Java, lớp cần kiểm thử thường phụ thuộc vào repository, HTTP client, cổng gửi thông báo hoặc các dịch vụ khác. Để kiểm tra riêng quyết định của lớp đó, ta có thể thay các cộng tác viên bằng **mock** do Mockito tạo ra. Một mock có thể trả dữ liệu được thiết lập trước (*stubbing*) và ghi nhận lời gọi để test xác minh tương tác (*verification*).

Có hai thành phần dễ bị nhầm khi bắt đầu:

- **`@Mock`** là annotation của Mockito, đánh dấu trường hoặc tham số cần được cung cấp một mock.
- **`@ExtendWith(MockitoExtension.class)`** là annotation của JUnit Jupiter (JUnit 5), đăng ký extension của Mockito để tạo và quản lý các mock được đánh dấu trong vòng đời test.

Chỉ viết `@Mock` trên một trường **không tự làm trường đó có giá trị**. Trong test JUnit 5, `MockitoExtension` là cách thông dụng để khởi tạo trường mock trước mỗi test và tích hợp các kiểm tra của Mockito sau khi chạy test.

Mục tiêu của bài học thuộc chương **Khởi tạo mock** là phân biệt ba vai trò: **đối tượng thật đang được kiểm thử**, **cộng tác viên giả lập** và **extension chịu trách nhiệm khởi tạo mock**. Từ nền tảng này, các bài tiếp theo có thể mở rộng sang argument matcher, `verify` và `ArgumentCaptor` mà không khiến test phụ thuộc quá mức vào chi tiết cài đặt.

## 2. Chuẩn bị JUnit Jupiter và Mockito

Ví dụ sử dụng **Java 17**, **JUnit Jupiter 5** và **Mockito 5**. Trong dự án thực tế, dùng phiên bản đã được quản lý trong build hoặc dependency catalog; các phiên bản sau là **ví dụ được ghim**, không hàm ý bản phát hành mới nhất.

Với Maven, thêm dependency kiểm thử:

~~~xml
<dependencies>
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
</dependencies>

<build>
    <plugins>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-compiler-plugin</artifactId>
            <version>3.13.0</version>
            <configuration>
                <release>17</release>
            </configuration>
        </plugin>
        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <version>3.5.2</version>
        </plugin>
    </plugins>
</build>
~~~

Đây là các phần liên quan cần đặt trong `pom.xml` hợp lệ của dự án Maven; không cần tạo thêm phần `<build>` nếu file đã có. Thư viện `mockito-junit-jupiter` mang theo phần Mockito cần thiết cho cách sử dụng thông thường, nên không cần khai báo `mockito-core` lần thứ hai chỉ để chạy ví dụ. Maven Surefire phiên bản phù hợp thực thi JUnit Jupiter; với công cụ build khác, cần cấu hình test runner tương ứng.

Nếu dự án dùng Gradle Groovy DSL, khai báo tương ứng là:

~~~groovy
dependencies {
    testImplementation 'org.junit.jupiter:junit-jupiter:5.11.4'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher:1.11.4'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đặt lớp test tại `src/test/java`. Import `@Test` từ `org.junit.jupiter.api.Test` và `@ExtendWith` từ `org.junit.jupiter.api.extension.ExtendWith`; không trộn cơ chế runner của JUnit 4 vào ví dụ JUnit 5.

## 3. Ví dụ hoàn chỉnh: MockitoExtension khởi tạo hai mock

Giả sử ta cần kiểm thử quy tắc đăng ký người dùng:

1. Trước khi tạo tài khoản, kiểm tra email đã tồn tại chưa.
2. Nếu chưa tồn tại, lưu người dùng và gửi lời chào.
3. Nếu đã tồn tại, từ chối đăng ký và không lưu/gửi thông báo.

**`RegistrationService` là lớp thật**. `UserRepository` và `WelcomeNotifier` là các cổng được thay bằng mock, vì bài test này quan tâm đến quy tắc của service, không cần database hay hệ thống email.

Tạo file `src/test/java/demo/RegistrationServiceTest.java` với nội dung tự chứa:

~~~java
package demo;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {

    // Các cổng phụ thuộc của lớp sẽ được kiểm thử.
    interface UserRepository {
        boolean existsByEmail(String email);
        User save(User user);
    }

    interface WelcomeNotifier {
        void sendWelcome(String email);
    }

    record User(String email) {}

    // Đối tượng thật chứa quy tắc cần kiểm chứng.
    static class RegistrationService {
        private final UserRepository repository;
        private final WelcomeNotifier notifier;

        RegistrationService(UserRepository repository,
                            WelcomeNotifier notifier) {
            this.repository = repository;
            this.notifier = notifier;
        }

        User register(String email) {
            if (repository.existsByEmail(email)) {
                throw new IllegalArgumentException("Email đã tồn tại");
            }

            User saved = repository.save(new User(email));
            notifier.sendWelcome(saved.email());
            return saved;
        }
    }

    @Mock
    UserRepository repository;

    @Mock
    WelcomeNotifier notifier;

    RegistrationService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension đã khởi tạo hai trường @Mock.
        service = new RegistrationService(repository, notifier);
    }

    @Test
    void register_whenEmailIsNew_savesAndSendsWelcome() {
        // Arrange: hai giả định có kiểm soát về repository.
        when(repository.existsByEmail("lan@example.com"))
            .thenReturn(false);
        when(repository.save(any(User.class)))
            .thenAnswer(invocation -> invocation.getArgument(0));

        // Act: chạy chính logic của service thật.
        User result = service.register("lan@example.com");

        // Assert: xác nhận kết quả và các tác động nghiệp vụ.
        assertEquals("lan@example.com", result.email());
        verify(repository).save(new User("lan@example.com"));
        verify(notifier).sendWelcome("lan@example.com");
    }

    @Test
    void register_whenEmailExists_doesNotSaveOrNotify() {
        when(repository.existsByEmail("lan@example.com"))
            .thenReturn(true);

        assertThrows(IllegalArgumentException.class,
            () -> service.register("lan@example.com"));

        verify(repository, never()).save(any(User.class));
        verifyNoInteractions(notifier);
    }
}
~~~

Ví dụ dùng `record`, cần Java 16 trở lên (dùng Java 17 trong phần cấu hình). `User` là record nên so sánh theo giá trị các thành phần; vì vậy `verify(repository).save(new User("lan@example.com"))` khớp với đối tượng được tạo bên trong service. Với Java cũ hơn, thay record bằng lớp thông thường và viết `equals/hashCode` nếu vẫn muốn so sánh đối tượng theo giá trị.

Test thành công dùng `thenAnswer(...)` để `save` trả lại người dùng nhận vào. Đó là **cách dựng dữ liệu cho unit test**, không chứng minh database thật lưu và trả về bản ghi như vậy. Test thất bại chỉ stub nhánh email trùng; ta không stub `save` hoặc notifier vì đường đi này không gọi các phương thức ấy.

### Cách chạy

Tại thư mục chứa `pom.xml`:

~~~powershell
mvn -Dtest=RegistrationServiceTest test
~~~

Hoặc với Gradle Wrapper trên Windows:

~~~powershell
.\gradlew.bat test --tests demo.RegistrationServiceTest
~~~

Khi cấu hình đúng, công cụ chạy test cần báo **2 test đã thực thi, 0 failure, 0 error**. Đây là kết quả kỳ vọng của mã ví dụ; bài học này không yêu cầu chạy build của repository hiện tại.

## 4. MockitoExtension khởi tạo mock vào thời điểm nào?

JUnit Jupiter mặc định tạo **một instance mới của lớp test cho mỗi phương thức `@Test`**. Với `MockitoExtension`, trình tự khái quát cho từng test là:

~~~text
JUnit 5 tạo instance RegistrationServiceTest
           |
           v
MockitoExtension xử lý @Mock và cung cấp mock
           |
           v
JUnit chạy @BeforeEach -> tạo RegistrationService thật
           |
           v
JUnit chạy @Test -> stub, act, assert, verify
           |
           v
MockitoExtension kiểm tra/hoàn tất phiên Mockito
~~~

Do đó, trong `@BeforeEach`, `repository` và `notifier` đã được khởi tạo; ta có thể truyền chúng qua constructor của service. Mỗi phương thức `@Test` độc lập có mock và dữ liệu stubbing riêng theo vòng đời mặc định, không cần `reset(...)` trước hoặc sau test.

Nếu muốn kiểm tra trực tiếp lúc mới học, có thể thêm:

~~~java
assertNotNull(repository);
assertNotNull(notifier);
~~~

vào `setUp()` (kèm import `org.junit.jupiter.api.Assertions.assertNotNull`). Tuy nhiên, nếu test đã dùng mock thành công thì các assertion trên chỉ lặp lại việc extension đã làm.

## 5. Khởi tạo mock ở trường và ở tham số

`MockitoExtension` còn hỗ trợ cung cấp mock qua **tham số** được đánh dấu `@Mock`, chẳng hạn trong phương thức test:

~~~java
interface ClockPort {
    int currentHour();
}

@Test
void createsMockForParameter(@Mock ClockPort clock) {
    when(clock.currentHour()).thenReturn(9);

    assertEquals(9, clock.currentHour());
    verify(clock).currentHour();
}
~~~

Đoạn code này được đặt **bên trong lớp test đã đăng ký `@ExtendWith(MockitoExtension.class)`**, với `ClockPort` là interface dùng trong test. Injection tham số phù hợp khi mock chỉ cần cho kịch bản cụ thể.

| Kiểu | Phạm vi dễ quan sát | Khi nên dùng |
| --- | --- | --- |
| `@Mock UserRepository repository;` | Trường của instance test; `@BeforeEach` và các phương thức test có thể truy cập. | Nhiều test dùng chung loại phụ thuộc để xây dựng đối tượng thật. |
| `void test(@Mock ClockPort clock)` | Tham số của chính phương thức được JUnit/Mockito cấp mock. | Mock chỉ cần trong một test hoặc callback có khai báo tham số tương ứng. |

Nếu đồng thời khai báo `@Mock` trên **trường** và trên **tham số** có cùng kiểu, đừng mặc định chúng là **một mock duy nhất**. Hãy dùng đúng instance được truyền vào đối tượng cần kiểm thử và dùng instance ấy trong stubbing/verification.

## 6. Có bắt buộc dùng `@InjectMocks` không?

Không. Ví dụ chính **chủ động gọi constructor**:

~~~java
service = new RegistrationService(repository, notifier);
~~~

Cách này làm quan hệ phụ thuộc rõ ràng. Khi muốn Mockito tự tìm cách khởi tạo đối tượng và đưa mock vào, có thể dùng `@InjectMocks`:

~~~java
@Mock UserRepository repository;
@Mock WelcomeNotifier notifier;

@InjectMocks RegistrationService service;
~~~

Trong ví dụ rút gọn này, cần import `org.mockito.InjectMocks` và đặt trường trong lớp test có `MockitoExtension`. `@InjectMocks` thử khởi tạo/tiêm phụ thuộc qua constructor, setter hoặc field tùy thiết kế lớp; đây là **tiện ích khởi tạo trong test**, không phải container dependency injection như Spring.

`@InjectMocks` không đảm bảo mọi phụ thuộc đều được tiêm nếu cấu trúc đối tượng không phù hợp. Khi test bị `NullPointerException` hoặc cần setup đặc biệt, kiểm tra lại constructor và lựa chọn injection; có thể ưu tiên tạo đối tượng thật bằng tay như phần trước. Không đặt `@Mock` trên **chính service đang kiểm thử** vì khi đó các phương thức nghiệp vụ sẽ không chạy thật.

## 7. Khác gì với `Mockito.mock(...)` và `openMocks(...)`?

| Cách khởi tạo | Cơ chế | Ghi chú |
| --- | --- | --- |
| `@ExtendWith(MockitoExtension.class)` + `@Mock` | Extension tạo mock ở vòng đời JUnit Jupiter và quản lý phiên Mockito. | Lựa chọn thông dụng cho unit test JUnit 5. |
| `UserRepository repository = mock(UserRepository.class);` | Tạo mock trực tiếp bằng API Mockito. | Phù hợp khi chỉ cần một mock cục bộ hoặc code không chạy dưới JUnit. |
| `MockitoAnnotations.openMocks(this)` | Khởi tạo các trường annotation theo cách thủ công; trả về `AutoCloseable`. | Nếu tự dùng, phải đóng tài nguyên đúng vòng đời; không cần kết hợp với extension. |

Ví dụ một mock cục bộ không cần annotation:

~~~java
UserRepository repository = mock(UserRepository.class);
when(repository.existsByEmail("lan@example.com")).thenReturn(true);
~~~

Với cách này, phải import `org.mockito.Mockito.mock` (hoặc static import). Khi đã dùng `MockitoExtension` để xử lý `@Mock`, **không đồng thời gọi `openMocks(this)` hoặc khởi tạo lại field bằng `mock(...)`**. Nhiều instance mock dễ gây lỗi: ta stub một object nhưng service lại dùng object khác.

## 8. Strict stubbing và các lỗi hay gặp

Với `MockitoExtension`, Mockito thường chạy ở mức **`STRICT_STUBS`** theo cấu hình mặc định. Chế độ này giúp nhận ra một số stubbing thừa và sai đối số. Ví dụ:

~~~java
// Sai về mục đích nếu test không gọi existsByEmail:
when(repository.existsByEmail("khac@example.com"))
    .thenReturn(true);
~~~

Nếu stub không được sử dụng trong kịch bản, test có thể bị báo `UnnecessaryStubbingException` khi kết thúc. Cách sửa thường đúng là **bỏ stub thừa**, hoặc sửa input test để stub phản ánh tình huống cần kiểm tra. Không nên thêm `lenient()` đại trà để che lỗi.

| Triệu chứng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `@Mock` field là `null` trong `@BeforeEach` | Chưa đăng ký `MockitoExtension`, sai annotation/import hoặc chạy bằng runner khác. | Kiểm tra `@ExtendWith(MockitoExtension.class)`, import JUnit Jupiter và dependency `mockito-junit-jupiter`. |
| `UnnecessaryStubbingException` | Test thiết lập stub nhưng không gọi đến; setup chung quá nhiều. | Chỉ stub dữ liệu thực sự dùng; cân nhắc bỏ stubbing ở `@BeforeEach`. |
| `PotentialStubbingProblem` hoặc stubbing không khớp | Mã thật gọi mock với tham số khác giả định của stub. | Kiểm tra dữ liệu truyền; sửa kỳ vọng hoặc mã nguồn theo hợp đồng. |
| `Wanted but not invoked` | `verify` theo dõi sai instance, sai đối số hoặc nhánh không gọi phụ thuộc. | Kiểm tra mock mà service đang giữ, nhánh điều kiện và đối số. |
| `NullPointerException` sau lời gọi mock | Phương thức chưa stub, kiểu trả về tham chiếu có thể nhận giá trị mặc định `null`. | Stub kết quả thiết yếu; không trông chờ mock tự chạy logic thật. |
| `No tests found` | Tên test, `@Test` hoặc test runner chưa đúng. | Kiểm tra `org.junit.jupiter.api.Test`, cấu hình Surefire/Gradle JUnit Platform và `src/test/java`. |
| Lỗi Mockito/Byte Buddy khi tạo mock | Runtime/JDK không tương thích hoặc cơ chế instrumentation bị chặn. | Đọc stack trace và kiểm tra tương thích JVM–Mockito; cấu hình agent theo hướng dẫn môi trường. |

**Giá trị mặc định của mock** không đại diện cho hợp đồng thật: phương thức trả `boolean` chưa stub thường cho `false`; phương thức trả object chưa stub có thể cho `null`, giá trị rỗng hoặc giá trị mặc định khác tùy kiểu/cấu hình. Khi dữ liệu quyết định nhánh nghiệp vụ, hãy stub rõ ràng và ghi nhận giả định.

## 9. Nguyên tắc sử dụng `@Mock` để test ít phụ thuộc refactor

- **Tiêm phụ thuộc bằng constructor rõ ràng:** truyền mock vào đối tượng thật đang kiểm thử; tránh khởi tạo cùng một phụ thuộc theo nhiều cách.
- **Stub đúng kịch bản:** test email mới chỉ cần dữ liệu đường thành công; test email trùng không cần stub cho lưu người dùng hoặc gửi thông báo.
- **Ưu tiên kiểm tra kết quả quan sát được:** dùng assertion cho dữ liệu trả về, ngoại lệ hoặc trạng thái. Thêm `verify(...)` nếu lời gọi/tác động thực sự là yêu cầu nghiệp vụ.
- **Không xác minh mọi lời gọi nội bộ:** `verifyNoMoreInteractions(...)` và kiểm tra thứ tự chỉ hữu ích khi không được có tương tác thừa hoặc thứ tự gọi là cam kết.
- **Giữ integration test cho các đường nối thật:** mock repository/email sender giúp kiểm tra service, nhưng không chứng minh mapping database, giao thức email, transaction hoặc HTTP hoạt động chính xác.

### Bài luyện tập nhỏ

1. Đổi email trong test thành `"minh@example.com"` và cập nhật stubbing, assertion, verification. Test phải pass khi cùng dùng một giá trị qua các ranh giới.
2. Trong test email trùng, tạm đổi `verifyNoInteractions(notifier)` thành `verify(notifier).sendWelcome("lan@example.com")`. Test phải thất bại vì service đúng là không gửi email ở nhánh lỗi; khôi phục lại kiểm tra ban đầu.
3. Thử bỏ `@ExtendWith(MockitoExtension.class)` và quan sát lỗi khi các trường `@Mock` không được khởi tạo. Sau đó khôi phục annotation và chạy lại.

**Ghi nhớ:** với JUnit Jupiter, cặp `@ExtendWith(MockitoExtension.class)` và `@Mock` giúp khởi tạo mock đúng vòng đời test. Hãy tạo **service thật**, tiêm các **mock phụ thuộc**, stub tối thiểu và xác nhận hành vi có ý nghĩa. Khi cần kiểm tra tương tác hoặc dữ liệu truyền đi sâu hơn, mới lựa chọn argument matcher, `verify` và `ArgumentCaptor` phù hợp.
