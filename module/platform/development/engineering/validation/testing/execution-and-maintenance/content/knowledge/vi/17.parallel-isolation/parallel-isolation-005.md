# Resource lock và chạy tuần tự phần không thể chia sẻ an toàn

Chạy test song song giúp giảm thời gian phản hồi, nhưng nhiều test cùng truy cập một tài nguyên có trạng thái dùng chung. Ví dụ, hai test cùng sửa system property, đổi timezone mặc định, ghi vào một thư mục cố định, dùng chung tài khoản kiểm thử hoặc xóa dữ liệu trong cùng bảng. Nếu các thao tác này xen kẽ, test có thể đọc trạng thái do test khác tạo ra, ghi đè dữ liệu hoặc cleanup nhầm tài nguyên. Kết quả thường là flaky test: chạy riêng thì pass nhưng chạy cả suite hoặc chạy trên CI lại thất bại.

Resource lock cho phép khai báo tài nguyên nào cần được bảo vệ và test nào được phép truy cập đồng thời. Với JUnit Jupiter, annotation @ResourceLock phối hợp các test cùng khai báo một tên tài nguyên; READ cho phép nhiều test chỉ đọc chạy đồng thời, còn READ_WRITE yêu cầu quyền độc quyền. Khi một phần test không thể chia sẻ an toàn, có thể chạy tuần tự phần đó hoặc cô lập toàn bộ test class bằng @Isolated.

Khóa chỉ có ích khi tất cả test tranh chấp cùng tuân theo một cơ chế. Resource lock của JUnit không tự khóa database, filesystem hay dịch vụ bên ngoài trước các tiến trình khác. Vì vậy, trước khi thêm lock, hãy xác định phạm vi tài nguyên và chọn cách cô lập phù hợp: tạo tài nguyên riêng cho mỗi test nếu có thể; chỉ tuần tự hóa khi tài nguyên thực sự không thể chia sẻ an toàn.

## Kết quả học tập

Sau bài học, người học có thể:

- Nhận diện tài nguyên dùng chung có thể gây race condition giữa các test.
- Phân biệt cô lập dữ liệu, resource lock và chạy tuần tự.
- Sử dụng @ResourceLock với chế độ READ và READ_WRITE.
- Chọn phạm vi lock ở method hoặc class và bảo vệ cả setup lẫn cleanup.
- Hiểu vai trò và giới hạn của @Isolated và @Execution(SAME_THREAD).
- Cấu hình parallel execution trong JUnit Jupiter và Gradle.
- Nhận diện ranh giới process, JVM, CI worker và tài nguyên bên ngoài.
- Chọn file lock, database lock hoặc cơ chế điều phối CI khi cần đồng bộ xuyên process.
- Tránh deadlock, lock quá rộng và cleanup ngoài phạm vi bảo vệ.
- Thiết kế test tái hiện tranh chấp và chứng minh việc tuần tự hóa có hiệu lực.

## 1. Tài nguyên dùng chung và nguy cơ tranh chấp

Tài nguyên dùng chung là trạng thái mà nhiều test có thể đọc hoặc thay đổi trong cùng khoảng thời gian. Nó có thể nằm trong JVM, trên filesystem, trong database, trong trình duyệt hoặc ở một dịch vụ bên ngoài.

| Tài nguyên | Cách các test có thể xung đột | Cách xử lý nên cân nhắc |
|---|---|---|
| System properties | Test A đổi property, test B đọc giá trị giữa chừng | Resource lock chung cho property |
| Locale/timezone mặc định | Test đổi cấu hình toàn JVM trong khi test khác format ngày | Lock hoặc truyền locale/timezone tường minh |
| System.out/System.err | Test thay stream trong khi test khác ghi hoặc capture | Lock cho stream dùng chung |
| Static cache/singleton | Test xóa cache trong lúc test khác đang dùng | Tạo instance riêng hoặc lock |
| Thư mục cố định | Test ghi đè hoặc xóa file của test khác | Temp directory riêng; nếu buộc dùng chung thì lock |
| Database schema/bảng chung | Test cleanup xóa dữ liệu do test khác tạo | Schema/tenant/ID riêng hoặc DB lock |
| Tài khoản dùng chung | Hai test đổi mật khẩu, trạng thái hoặc session | Tạo account riêng hoặc lock theo account |
| Cổng mạng cố định | Hai server test cùng bind một port | Cấp cổng động hoặc lock port |
| Browser profile | Test ghi đè cookie, local storage hoặc session | Browser context/profile riêng |
| Dịch vụ sandbox bên ngoài | Test thay đổi trạng thái toàn cục của sandbox | Namespace riêng hoặc điều phối truy cập |

Không phải mọi dữ liệu được nhiều test đọc đều cần lock. Nếu dữ liệu bất biến trong suốt lần chạy, nhiều test có thể đọc an toàn. Vấn đề xuất hiện khi có ít nhất một thao tác ghi, reset, cleanup hoặc thay đổi cấu hình có thể xen kẽ với thao tác khác.

### 1.1. Race condition giữa các test

Giả sử hai test cùng dùng system property app.mode:

1. Test A lưu giá trị cũ rồi đặt app.mode=debug.
2. Test B đặt app.mode=production.
3. Test A đọc property và mong đợi debug, nhưng nhận production.
4. Test A khôi phục giá trị cũ trong khi test B vẫn đang chạy.

Mỗi test có thể pass khi chạy riêng. Khi chạy song song, lịch xen kẽ tạo ra kết quả không xác định.

### 1.2. Test độc lập không đồng nghĩa không có tài nguyên chung

Hai test có thể kiểm tra hai chức năng khác nhau nhưng vẫn dùng chung:

- Một JVM và các biến static.
- Một database/schema hoặc tài khoản.
- Một thư mục tạm được hard-code.
- Một cổng hoặc dịch vụ sandbox.
- Một cache, queue hoặc browser profile.

Hãy xem cả tài nguyên gián tiếp mà helper, fixture và teardown sử dụng. Một test có thể không trực tiếp sửa property nhưng helper khởi tạo test lại thay đổi property đó.

## 2. Chọn cô lập trước khi chọn lock

Lock làm giảm khả năng chạy song song và có thể che giấu thiết kế test phụ thuộc trạng thái toàn cục. Nếu có thể tạo tài nguyên riêng, cách đó thường đơn giản và mở rộng tốt hơn.

| Chiến lược | Cách làm | Khi phù hợp |
|---|---|---|
| Cô lập theo test | Mỗi test có schema, account, directory hoặc browser context riêng | Có thể tạo và xóa tài nguyên riêng |
| Cô lập theo worker | Mỗi JVM/CI worker có namespace riêng | Tài nguyên tốn chi phí nhưng có thể phân vùng |
| Read-only sharing | Nhiều test chỉ đọc snapshot bất biến | Không có thao tác thay đổi trong thời gian test |
| Resource lock | Các test tranh chấp dùng cùng lock name | Tài nguyên dùng chung không thể phân vùng |
| Chạy tuần tự | Tắt concurrency cho một phạm vi | Phần kiểm thử không thể an toàn khi chạy song song |
| Distributed coordination | Lock hoặc semaphore dùng chung giữa process/host | Nhiều JVM hoặc CI job cùng dùng một tài nguyên bên ngoài |

Ví dụ, thay vì mọi test ghi vào build/test-data/current, hãy tạo thư mục riêng cho mỗi test bằng @TempDir. Thay vì dùng một tài khoản admin cố định, hãy tạo account riêng cho từng test hoặc worker. Khi đã cô lập được dữ liệu, nhiều test có thể chạy đồng thời mà không cần lock toàn cục.

### 2.1. Khi nào thực sự cần tuần tự hóa?

Tuần tự hóa phù hợp khi:

- Một tài nguyên chỉ có một instance và không hỗ trợ namespace.
- Một test phải thay đổi trạng thái toàn cục của JVM.
- Sandbox hoặc thiết bị kiểm thử chỉ cho phép một phiên thao tác.
- Dữ liệu nền không thể nhân bản và các thao tác ghi/cleanup có thể ảnh hưởng lẫn nhau.
- Một phần kiểm thử xác minh quy trình migration hoặc reset toàn môi trường.

Nếu chỉ một đoạn ngắn cần độc quyền, hãy giới hạn lock vào phạm vi nhỏ nhất có thể. Nếu toàn bộ vòng đời test sử dụng tài nguyên chung, lock ở cấp test method hoặc class có thể dễ kiểm soát hơn.

## 3. Resource lock trong JUnit Jupiter

JUnit Jupiter cung cấp annotation @ResourceLock để khai báo test sử dụng một tài nguyên có tên. Các test cùng khai báo tên tài nguyên sẽ được điều phối theo chế độ truy cập. Tên resource là khóa logic do nhóm đặt; JUnit không tự phát hiện hai test đang sửa cùng một file hoặc cùng một property.

Ví dụ:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.ResourceAccessMode;
import org.junit.jupiter.api.parallel.ResourceLock;

class SystemPropertyTest {

    @Test
    @ResourceLock(
        value = "system-property:app.mode",
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesApplicationMode() {
        // Read, change and restore the shared property.
    }
}
~~~

Nếu một test khác cũng sửa app.mode, test đó phải khai báo cùng resource name. Nếu test đọc giá trị trong lúc test khác có thể thay đổi, nó cũng cần khai báo cùng resource nhưng dùng mode READ.

### 3.1. Tên resource phải thống nhất

Tên resource là hợp đồng giữa các test. Hai tên sau được JUnit xem là hai tài nguyên khác nhau:

~~~text
system-property:app.mode
system-properties:app.mode
~~~

Chỉ một khác biệt nhỏ trong tên cũng làm mất hiệu lực phối hợp. Nên tập trung tên vào một lớp hằng số:

~~~java
public final class TestResources {
    private TestResources() {}

    public static final String APP_MODE =
        "system-property:app.mode";

    public static final String DEFAULT_TIME_ZONE =
        "jvm:default-time-zone";

    public static final String SHARED_SANDBOX =
        "sandbox:shared-environment";
}
~~~

Sau đó các test dùng cùng hằng số:

~~~java
@ResourceLock(
    value = TestResources.APP_MODE,
    mode = ResourceAccessMode.READ_WRITE
)
~~~

Không dùng tên quá chung như global cho mọi tài nguyên nếu không thực sự cần khóa tất cả. Tên nên biểu đạt tài nguyên cụ thể và có cùng quy ước giữa module.

### 3.2. READ và READ_WRITE

JUnit Jupiter hỗ trợ hai chế độ truy cập:

- READ: test chỉ đọc tài nguyên. Nhiều test READ trên cùng resource có thể chạy đồng thời.
- READ_WRITE: test có quyền thay đổi tài nguyên và cần độc quyền đối với các test khác khai báo cùng resource.

Một test ghi phải chặn cả test đọc lẫn test ghi trên cùng resource. Hai test chỉ đọc có thể chạy cùng lúc.

| Test A | Test B | Có thể chạy đồng thời? |
|---|---|---|
| READ | READ | Có |
| READ | READ_WRITE | Không |
| READ_WRITE | READ | Không |
| READ_WRITE | READ_WRITE | Không |

Nếu bỏ mode, chế độ mặc định là READ_WRITE. Hãy khai báo READ tường minh cho test chỉ đọc để tận dụng concurrency mà vẫn bảo vệ tài nguyên.

### 3.3. Ví dụ reader và writer

~~~java
class SharedConfigurationTest {

    private static final String CONFIG_RESOURCE =
        "shared-config:application-settings";

    @Test
    @ResourceLock(
        value = CONFIG_RESOURCE,
        mode = ResourceAccessMode.READ
    )
    void readsConfiguration() {
        String mode = System.getProperty("app.mode");
        assertNotNull(mode);
    }

    @Test
    @ResourceLock(
        value = CONFIG_RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void changesConfiguration() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "test");
            assertEquals("test", System.getProperty("app.mode"));
        } finally {
            if (previous == null) {
                System.clearProperty("app.mode");
            } else {
                System.setProperty("app.mode", previous);
            }
        }
    }
}
~~~

Ví dụ minh họa quan hệ lock. Trong dự án thực tế, test writer cần lưu và khôi phục giá trị cũ thay vì luôn clear property, vì property có thể đã tồn tại trước test. Test reader cũng cần bảo đảm tài nguyên thực sự bất biến trong toàn bộ khoảng đọc.

### 3.4. Phạm vi method và class

@ResourceLock có thể đặt ở test method hoặc test class:

- Đặt ở method khi chỉ một test method dùng tài nguyên chung.
- Đặt ở class khi toàn bộ test class dùng cùng tài nguyên hoặc lifecycle callback của class cũng cần được bảo vệ.

Lock được áp dụng cho vòng đời tương ứng của test node. Với method, phạm vi bao gồm các callback trước và sau test method như @BeforeEach và @AfterEach. Với class, phạm vi gắn với vòng đời class, gồm @BeforeAll và @AfterAll. Điều này quan trọng vì setup và cleanup cũng có thể tranh chấp với test khác.

Ví dụ class-level:

~~~java
@ResourceLock(
    value = "sandbox:shared-environment",
    mode = ResourceAccessMode.READ_WRITE
)
class SharedSandboxIntegrationTest {

    @BeforeAll
    static void prepareSandbox() {
        // Prepare the one shared sandbox.
    }

    @Test
    void createsResource() {
        // Exercise the sandbox.
    }

    @AfterAll
    static void cleanSandbox() {
        // Restore the shared sandbox.
    }
}
~~~

Nếu chỉ một test method cần lock, tránh khóa cả class vì các method không liên quan sẽ mất cơ hội chạy song song.

## 4. Bảo vệ tài nguyên JVM dùng chung

Một số trạng thái có phạm vi toàn JVM, không thuộc riêng một test instance. Chúng đặc biệt dễ gây lỗi khi JUnit chạy song song.

Ví dụ:

- System.getProperties() và System.setProperty().
- Locale.setDefault().
- TimeZone.setDefault().
- System.setOut() hoặc System.setErr().
- Static cache, singleton hoặc registry.
- Default uncaught exception handler.

### 4.1. Lưu và khôi phục trạng thái trong finally

Lock ngăn các test hợp tác cùng lock chạy đồng thời, nhưng không tự khôi phục tài nguyên. Test phải khôi phục trạng thái dù assertion hoặc hành động phát sinh exception:

~~~java
@Test
@ResourceLock(
    value = "jvm:default-locale",
    mode = ResourceAccessMode.READ_WRITE
)
void temporarilyChangesLocale() {
    Locale previous = Locale.getDefault();
    try {
        Locale.setDefault(Locale.forLanguageTag("vi-VN"));

        assertEquals(
            "vi-VN",
            Locale.getDefault().toLanguageTag()
        );
    } finally {
        Locale.setDefault(previous);
    }
}
~~~

Không chỉ lưu giá trị rồi khôi phục ở cuối test theo một đường chạy bình thường. Nếu assertion thất bại trước cleanup, trạng thái toàn JVM có thể rò rỉ sang test khác.

### 4.2. Dùng resource name nhất quán cho cùng trạng thái

Nếu một test thay đổi default locale, test khác thay đổi locale để format ngày, cả hai phải dùng cùng resource name. Đặt một tên lock khác nhau theo từng class sẽ không bảo vệ cùng một tài nguyên.

Nếu JUnit version của dự án cung cấp các hằng số resource chuẩn trong org.junit.jupiter.api.parallel.Resources, có thể dùng chúng cho các tài nguyên hệ thống tương ứng. Với tài nguyên riêng của ứng dụng, dùng hằng số do dự án định nghĩa. Kiểm tra phiên bản JUnit thực tế trước khi sử dụng hằng số có thể chưa tồn tại trong dependency hiện tại.

### 4.3. Không lock chỉ một phía

Một test writer có @ResourceLock nhưng test reader không khai báo lock thì JUnit không biết reader đang truy cập cùng tài nguyên. Reader vẫn có thể chạy đồng thời với writer.

Mọi test trong cùng phạm vi điều phối có thể đọc hoặc ghi tài nguyên phải tham gia cùng giao ước lock. Tài nguyên còn bị truy cập bởi code không phải test hoặc tiến trình bên ngoài thì cần cơ chế đồng bộ tương ứng ở cấp tài nguyên.

## 5. Chạy tuần tự với @Execution và @Isolated

JUnit Jupiter có một số cơ chế điều khiển concurrency ở cấp test tree. Chúng giải quyết các nhu cầu khác nhau.

### 5.1. @Execution(SAME_THREAD)

@Execution(ExecutionMode.SAME_THREAD) yêu cầu node test và các node con liên quan thực thi trên cùng thread với node cha. Cách này hữu ích khi các method trong một class cần chạy tuần tự theo thread, nhưng nó không thay thế resource lock giữa những test class khác cùng truy cập tài nguyên.

~~~java
@Execution(ExecutionMode.SAME_THREAD)
class OrderedLifecycleTest {

    @Test
    void firstScenario() {
        // Runs in this class's same-thread execution mode.
    }

    @Test
    void secondScenario() {
        // Also uses the same-thread execution mode.
    }
}
~~~

Không nên dựa vào thứ tự khai báo method trong source để xác định method nào chạy trước. SAME_THREAD điều khiển thread thực thi, không tự tạo một hợp đồng thứ tự nghiệp vụ cho các test method.

### 5.2. @Isolated

@Isolated đánh dấu một test class cần chạy tách biệt với các test khác trong cùng phạm vi thực thi JUnit Jupiter. Các test khác phải chờ để class isolated chạy trong điều kiện không có test khác chạy đồng thời trong engine tương ứng.

~~~java
import org.junit.jupiter.api.parallel.Isolated;

@Isolated
class GlobalEnvironmentResetTest {

    @Test
    void resetsTheSharedEnvironment() {
        // Exercises a global reset that cannot be partitioned.
    }
}
~~~

Chỉ dùng @Isolated khi toàn bộ class thực sự cần độc quyền rộng. Nếu chỉ một tài nguyên cụ thể bị tranh chấp, @ResourceLock thường giữ được nhiều concurrency hơn.

@Isolated không phải khóa hệ điều hành hay khóa phân tán. Nó không ngăn một Gradle build khác, một JVM khác, một CI job khác hoặc một người dùng bên ngoài thay đổi cùng database hay sandbox.

### 5.3. So sánh cơ chế

| Cơ chế | Phạm vi điều phối | Khi phù hợp |
|---|---|---|
| @ResourceLock | Các test khai báo cùng resource trong JUnit execution | Một hoặc vài tài nguyên cụ thể cần bảo vệ |
| @Execution(SAME_THREAD) | Node và cây test con theo cấu hình execution | Cần chạy tuần tự trong phạm vi class/container |
| @Isolated | Một test class không chạy đồng thời với test khác trong engine | Test cần môi trường test toàn cục độc quyền |
| Tắt parallel execution | Toàn bộ phạm vi cấu hình JUnit tương ứng | Suite nhỏ hoặc môi trường chưa an toàn để song song |
| External/distributed lock | Các process hoặc host tham gia cùng giao thức | Nhiều JVM/CI job dùng chung tài nguyên bên ngoài |

## 6. Cấu hình parallel execution trong JUnit

JUnit Jupiter mặc định không tự bật parallel execution trong mọi cấu hình. Khi dự án bật parallel execution, các test có thể chạy đồng thời tùy execution mode của class và method.

Ví dụ file junit-platform.properties:

~~~properties
junit.jupiter.execution.parallel.enabled=true
junit.jupiter.execution.parallel.mode.default=concurrent
junit.jupiter.execution.parallel.mode.classes.default=concurrent
junit.jupiter.execution.parallel.config.strategy=fixed
junit.jupiter.execution.parallel.config.fixed.parallelism=4
~~~

Ví dụ này bật parallel execution và cấu hình parallelism cố định là 4. Giá trị phù hợp phụ thuộc CPU, bộ nhớ, database connection pool, dịch vụ phụ thuộc và mức độ cô lập của test. Không nên chọn số worker chỉ dựa trên số lõi CPU.

### 6.1. SAME_THREAD và CONCURRENT

ExecutionMode.CONCURRENT cho phép node được thực thi đồng thời với node khác theo scheduler và các ràng buộc lock. ExecutionMode.SAME_THREAD giữ node trong thread của node cha.

Có thể dùng cấu hình mặc định concurrent rồi đánh dấu riêng class hoặc method cần tuần tự. Đây thường là cách tận dụng parallelism cho phần an toàn và giới hạn phần có trạng thái dùng chung.

### 6.2. Không coi thứ tự test là cơ chế đồng bộ

Một suite có thể cấu hình thứ tự method hoặc class, nhưng điều đó không thay thế lock. Khi parallel execution được bật, các node độc lập vẫn có thể chạy đồng thời. Test phụ thuộc trạng thái do test trước tạo ra là thiết kế mong manh; hãy dùng fixture rõ ràng, lock hoặc tách dữ liệu.

### 6.3. Tăng parallelism từng bước

Khi chuyển suite từ tuần tự sang song song:

1. Xác định tài nguyên dùng chung.
2. Cô lập dữ liệu và thư mục theo test/worker.
3. Bổ sung lock cho tài nguyên không thể phân vùng.
4. Bật concurrency ở phạm vi nhỏ.
5. Chạy lặp để phát hiện race condition.
6. Tăng số worker và đo thời gian, lỗi, tải tài nguyên.
7. Theo dõi test bị block chờ lock quá lâu.

Nếu suite chậm hơn sau khi bật parallelism, có thể tài nguyên chung đã trở thành điểm nghẽn hoặc database pool không đủ kết nối. Tăng số worker tiếp tục có thể làm tình hình xấu hơn.

## 7. Gradle forks và ranh giới process

Gradle có thể chạy test trong một hoặc nhiều JVM. Ví dụ:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 2
}
~~~

maxParallelForks cho phép nhiều process test worker thực thi song song. Resource lock của JUnit được điều phối bên trong phạm vi thực thi của engine trong từng process; nó không tự chia sẻ một khóa chung giữa các JVM fork độc lập.

Điều này có nghĩa:

- Hai test trong cùng JUnit execution có thể phối hợp qua @ResourceLock.
- Hai fork Gradle riêng không tự biết resource name của nhau.
- Hai Gradle build độc lập không được điều phối bởi JUnit resource lock.
- Hai CI job trên hai agent không được điều phối bởi lock trong một JVM.

Nếu tài nguyên chung chỉ an toàn khi một process sử dụng, có thể giới hạn maxParallelForks = 1 cho Test task tương ứng. Tuy nhiên, điều này chỉ tuần tự hóa các fork của task đó; nó không ngăn một build hoặc job khác cùng truy cập tài nguyên.

Các Test task riêng trong cùng Gradle build cũng có thể được lập lịch đồng thời nếu task graph cho phép. Vì vậy, giới hạn fork của một task không tự tuần tự hóa task kiểm thử khác; hãy khai báo quan hệ task phù hợp hoặc dùng coordination ở cấp tài nguyên.

### 7.1. Tách task an toàn song song và task độc quyền

Có thể chia test thành các task riêng:

- Unit test dùng fixture riêng và chạy nhiều fork.
- Integration test dùng sandbox chung và chạy một fork.
- Migration hoặc reset test cần độc quyền môi trường và được điều phối riêng.

Ví dụ khái niệm:

~~~kotlin
tasks.test {
    useJUnitPlatform()
    maxParallelForks = 4
}

tasks.register<Test>("sharedEnvironmentTest") {
    useJUnitPlatform()
    maxParallelForks = 1
    // Configure the dedicated test source set and classpath.
}
~~~

Đây chỉ là phác thảo cấu hình. Task riêng cần source set, classpath và test selection đúng với dự án. Nếu CI chạy nhiều job cùng gọi task này, vẫn cần khóa hoặc namespace ở cấp CI/tài nguyên.

### 7.2. forkEvery và process mới

forkEvery có thể khiến Gradle tạo JVM mới sau một số test class. Việc khởi động process mới có thể xóa một phần trạng thái JVM, nhưng không làm sạch database, file, queue hoặc dịch vụ bên ngoài. Nó cũng không tạo phối hợp lock giữa process cũ và mới.

Không dùng forkEvery như cách chữa race condition. Hãy xác định tài nguyên và ranh giới đồng bộ trước.

## 8. Đồng bộ tài nguyên ngoài JVM

Khi nhiều process hoặc host cùng truy cập một tài nguyên, cần cơ chế phối hợp mà tất cả bên tham gia đều nhìn thấy.

### 8.1. File lock

Java NIO có thể dùng FileChannel.lock() để lấy khóa trên file:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    runExclusiveFileOperation();
}
~~~

File lock có semantics phụ thuộc hệ điều hành và filesystem. Cần kiểm tra hành vi trên network filesystem, cách process crash giải phóng lock và việc nhiều JVM mở cùng đường dẫn. Một file lock chỉ phối hợp được các process cùng nhìn thấy đúng file lock trên cùng filesystem với semantics phù hợp.

Trong cùng một JVM, hai thread cố lấy các vùng file lock chồng lấn có thể gặp OverlappingFileLockException thay vì chờ nhau như một mutex thông thường. Nếu cần phối hợp cả thread trong JVM lẫn process khác, hãy kết hợp một lock trong JVM với file lock ngoài process và quy định thứ tự lấy/nhả nhất quán.

Không dùng file lock trong thư mục tạm riêng của từng CI worker nếu mục tiêu là đồng bộ giữa các worker; mỗi worker sẽ khóa một file khác nhau.

### 8.2. Database advisory lock hoặc row lock

Nếu tài nguyên cần bảo vệ nằm trong database, có thể dùng row lock hoặc advisory lock theo cơ chế của hệ quản trị. Ví dụ, một row đại diện cho tài nguyên dùng chung có thể được khóa trong transaction để chỉ một worker thực hiện migration hoặc reset.

Cần xác định:

- Lock gắn với transaction hay session?
- Lock tự giải phóng khi connection đóng không?
- Timeout và deadlock được xử lý thế nào?
- Tất cả worker có dùng cùng database và cùng khóa không?
- Lock có bảo vệ đúng đoạn thao tác cần thiết không?

Advisory lock và cú pháp khóa khác nhau giữa PostgreSQL, MySQL, SQL Server và các engine khác. Không dùng ví dụ của một engine như thể là SQL portable.

### 8.3. Distributed lock

Redis, ZooKeeper, etcd hoặc dịch vụ điều phối có thể cung cấp khóa phân tán. Tuy nhiên, khóa có lease hết hạn có một rủi ro: worker cũ có thể vẫn chạy sau khi lease hết hạn, trong khi worker mới đã nhận khóa.

Với thao tác quan trọng, cân nhắc fencing token hoặc version tăng đơn điệu để tài nguyên đích từ chối thao tác của holder cũ. Không chỉ dựa vào TTL và giả định holder cũ chắc chắn đã dừng.

Distributed lock cần có:

- Định danh tài nguyên và owner.
- Lease/timeout phù hợp.
- Cơ chế gia hạn và giải phóng.
- Xử lý process crash hoặc network partition.
- Fencing hoặc kiểm tra version nếu stale holder có thể ghi dữ liệu.
- Metric và log để phát hiện lock bị giữ lâu.

Không nên thêm distributed lock cho một test có thể dùng thư mục hoặc database schema riêng. Cơ chế phân tán làm tăng độ phức tạp vận hành.

### 8.4. CI concurrency group

CI provider thường có cơ chế giới hạn số job chạy đồng thời theo một nhóm hoặc tài nguyên. Có thể dùng để bảo đảm chỉ một pipeline reset sandbox hoặc deploy môi trường kiểm thử tại một thời điểm.

Hãy cấu hình concurrency group theo đúng tài nguyên, chẳng hạn tên sandbox hoặc database schema. Một group quá chung sẽ tuần tự hóa các pipeline không liên quan; group quá hẹp có thể để hai job tranh chấp cùng tài nguyên.

CI lock không thay thế resource lock bên trong một test plan nếu các test method vẫn chạy song song và cùng sửa trạng thái trong một job.

## 9. Giới hạn vùng critical section

Critical section là đoạn code truy cập tài nguyên cần độc quyền. Phần được bảo vệ nên ngắn, rõ và bao gồm cả thao tác phục hồi trạng thái.

Ví dụ dùng ReentrantLock trong một helper:

~~~java
private static final ReentrantLock SANDBOX_LOCK =
    new ReentrantLock();

void updateSharedSandbox() {
    SANDBOX_LOCK.lock();
    try {
        readSharedState();
        applyChange();
        verifyChange();
    } finally {
        SANDBOX_LOCK.unlock();
    }
}
~~~

Lock này chỉ phối hợp code dùng cùng instance lock trong cùng process/classloader. Nó không bảo vệ process khác hoặc test dùng một lock object khác. Nếu JUnit resource lock đã bảo vệ toàn bộ vòng đời method, không cần thêm một lock Java trùng lặp cho cùng mục đích.

### 9.1. Không giữ lock lâu hơn cần thiết

Trong khi giữ lock, tránh:

- Chờ network hoặc dịch vụ bên ngoài không có timeout.
- Sleep hoặc chờ thủ công.
- Chạy tác vụ không liên quan đến tài nguyên được khóa.
- Chờ một thread khác cần cùng lock.
- Thực hiện cleanup dài trong khi có thể dọn tài nguyên riêng.

Giữ lock lâu làm giảm concurrency và có thể gây nghẽn toàn suite. Nếu thao tác bên ngoài cần thời gian dài, hãy cân nhắc thiết kế trạng thái riêng hoặc một quy trình điều phối khác.

### 9.2. Thứ tự lấy nhiều lock

Nếu một test cần lock A và B, còn test khác lấy B rồi A, có thể xảy ra deadlock:

1. Test 1 giữ A và chờ B.
2. Test 2 giữ B và chờ A.
3. Cả hai không thể tiếp tục.

Để tránh, quy định thứ tự lấy lock nhất quán, chẳng hạn luôn theo tên resource tăng dần. Nếu dùng @ResourceLock với nhiều resource, thiết kế tên và phạm vi lock thống nhất theo quy ước dự án; không tạo các chuỗi lock phụ thuộc lẫn nhau không cần thiết.

### 9.3. Cleanup thuộc cùng phạm vi bảo vệ

Setup, test action và cleanup cùng thao tác trên một tài nguyên thì phải được bảo vệ trong cùng phạm vi. Nếu lock chỉ bao quanh action nhưng cleanup chạy ngoài lock, cleanup vẫn có thể xóa dữ liệu của test khác.

Với JUnit, method-level @ResourceLock bao gồm callback trước/sau test method tương ứng. Với lock thủ công, đặt cleanup trong finally trước khi nhả lock.

## 10. Ví dụ: tuần tự hóa thay đổi system property

Hai test cùng thay đổi một property toàn JVM. Cả hai dùng cùng resource name và lưu giá trị ban đầu:

~~~java
class AppModeTest {

    private static final String RESOURCE =
        "system-property:app.mode";

    @Test
    @ResourceLock(
        value = RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void enablesDebugMode() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "debug");

            assertEquals(
                "debug",
                System.getProperty("app.mode")
            );
        } finally {
            restoreProperty("app.mode", previous);
        }
    }

    @Test
    @ResourceLock(
        value = RESOURCE,
        mode = ResourceAccessMode.READ_WRITE
    )
    void enablesProductionMode() {
        String previous = System.getProperty("app.mode");
        try {
            System.setProperty("app.mode", "production");

            assertEquals(
                "production",
                System.getProperty("app.mode")
            );
        } finally {
            restoreProperty("app.mode", previous);
        }
    }

    private static void restoreProperty(
        String key,
        String previous
    ) {
        if (previous == null) {
            System.clearProperty(key);
        } else {
            System.setProperty(key, previous);
        }
    }
}
~~~

Hai test có thể chạy tuần tự vì cùng khai báo một resource lock ở chế độ READ_WRITE. Giá trị cũ được khôi phục ngay cả khi assertion thất bại. Trong code thực tế, helper restore nên được tái sử dụng theo một quy ước chung để tránh một test quên khôi phục.

## 11. Ví dụ: nhiều reader và một writer

Một cấu hình dùng chung có thể được nhiều test đọc, nhưng chỉ một test được thay đổi:

~~~java
class SharedCatalogTest {

    private static final String CATALOG =
        "catalog:integration-snapshot";

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ
    )
    void readsCatalogVersion() {
        assertNotNull(loadCatalogVersion());
    }

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ
    )
    void readsCatalogEntries() {
        assertFalse(loadCatalogEntries().isEmpty());
    }

    @Test
    @ResourceLock(
        value = CATALOG,
        mode = ResourceAccessMode.READ_WRITE
    )
    void refreshesCatalog() {
        refreshSharedCatalog();
    }
}
~~~

Hai reader có thể chạy đồng thời. Writer cần chờ reader hoàn tất và ngăn reader mới truy cập trong thời gian thay đổi. Nếu catalog có thể tạo snapshot riêng cho từng test, snapshot thường tốt hơn việc khóa một catalog chung.

## 12. Kiểm thử rằng lock thực sự có tác dụng

Không nên chỉ thêm annotation rồi giả định test đã an toàn. Cần xác minh các test tranh chấp dùng cùng tên resource, đúng mode và cùng phạm vi execution.

### 12.1. Kiểm tra tên resource

- Tập trung resource name vào hằng số.
- Tìm toàn bộ test truy cập tài nguyên đó.
- Xác minh reader và writer đều khai báo cùng resource.
- Kiểm tra annotation class-level có khóa rộng hơn cần thiết không.
- Kiểm tra test helper hoặc lifecycle callback có truy cập tài nguyên ngoài dự kiến không.

### 12.2. Chạy lặp và chạy song song

Chạy test liên quan nhiều lần với parallel execution bật. Quan sát:

- Không có trạng thái bị ghi đè.
- Không có cleanup xóa dữ liệu của test khác.
- Reader không nhìn thấy trạng thái đang thay đổi.
- Không có timeout do lock bị giữ quá lâu.
- Không có test treo do deadlock.

Nếu lỗi chỉ xuất hiện khi nhiều Gradle fork hoặc nhiều CI job chạy cùng lúc, JUnit resource lock không đủ phạm vi. Cần kiểm tra process boundary và thêm coordination bên ngoài.

### 12.3. Đo tác động lên thời gian suite

Lock quá rộng có thể biến suite song song thành gần như tuần tự. Theo dõi:

- Thời gian chờ lock.
- Thời gian giữ lock.
- Số test bị block theo resource.
- Thời gian tổng của Test task.
- Tỷ lệ flaky trước và sau khi thay đổi.

Nếu một resource bị khóa thường xuyên, cân nhắc chia tài nguyên theo worker hoặc tạo fixture riêng để tăng concurrency.

## 13. Điều tra lỗi và deadlock

Khi test bị treo hoặc chỉ fail khi chạy song song, hãy kiểm tra:

1. Test nào đang giữ resource lock?
2. Test nào đang chờ cùng resource?
3. Các resource name có khớp chính xác không?
4. Có test writer không khai báo lock không?
5. Cleanup có chạy trước khi lock được nhả không?
6. Có nhiều lock được lấy theo thứ tự khác nhau không?
7. Test có chờ network hoặc thread khác trong lúc giữ lock không?
8. Tài nguyên có bị process/JVM khác thay đổi không?
9. Gradle có đang chạy nhiều fork hoặc nhiều task cùng lúc không?
10. CI có nhiều job dùng chung sandbox hoặc account không?

Thu thập thread dump khi process treo, log bắt đầu/kết thúc test, resource name, worker ID, process ID và thời điểm lấy/nhả lock. Với lock ngoài JVM, lưu owner, lease, timeout và trạng thái tài nguyên.

Không nên xử lý deadlock bằng cách tăng timeout vô hạn. Xác định vòng chờ và chuẩn hóa thứ tự lấy lock hoặc giảm phạm vi khóa.

## 14. Những sai lầm thường gặp

- **Chỉ khóa test writer:** reader không khai báo cùng resource vẫn có thể chạy đồng thời.
- **Dùng resource name khác nhau cho cùng tài nguyên:** JUnit coi đó là hai khóa độc lập.
- **Dùng READ cho test có thay đổi:** test khác có thể đọc dữ liệu đang bị sửa.
- **Khóa cả class khi chỉ một method cần độc quyền:** giảm concurrency không cần thiết.
- **Dùng SAME_THREAD như global lock:** class khác vẫn có thể chạy đồng thời.
- **Dùng @Isolated để khóa database ngoài JVM:** process hoặc CI job khác không bị ngăn.
- **Cho rằng ResourceLock chia sẻ giữa Gradle forks:** mỗi JVM có phạm vi điều phối riêng.
- **Khóa action nhưng không khóa cleanup:** teardown có thể xóa dữ liệu của test khác.
- **Không khôi phục trạng thái trong finally:** lỗi assertion làm rò rỉ trạng thái.
- **Giữ lock khi chờ network:** làm nghẽn suite và tăng nguy cơ deadlock.
- **Lấy nhiều lock không theo thứ tự thống nhất:** có thể tạo deadlock.
- **Dùng lock thay cho fixture riêng:** tạo điểm nghẽn và che giấu phụ thuộc dữ liệu.
- **Chỉ test tuần tự:** không phát hiện race condition xuất hiện khi chạy song song.
- **Giả định CI lock bảo vệ mọi test trong một job:** test methods vẫn có thể chạy song song bên trong job.
- **Dùng distributed lock không có fencing:** holder cũ có thể tiếp tục ghi sau khi lease hết hạn.

## Checklist resource lock và tuần tự hóa

- [ ] Đã liệt kê tài nguyên dùng chung và thao tác đọc/ghi/cleanup.
- [ ] Đã ưu tiên fixture, schema, account, directory hoặc browser context riêng.
- [ ] Mỗi resource lock có tên ổn định và được định nghĩa tập trung.
- [ ] Tất cả test truy cập cùng tài nguyên đều dùng cùng resource name.
- [ ] Test chỉ đọc dùng READ; test thay đổi dùng READ_WRITE.
- [ ] Phạm vi method/class bao gồm setup và cleanup cần bảo vệ.
- [ ] Trạng thái toàn JVM được khôi phục trong finally hoặc lifecycle cleanup.
- [ ] SAME_THREAD không bị nhầm với lock toàn cục.
- [ ] @Isolated chỉ dùng khi thực sự cần cô lập cả test class.
- [ ] Parallel execution được cấu hình theo năng lực môi trường.
- [ ] Gradle fork và process boundary đã được tính đến.
- [ ] Tài nguyên dùng chung giữa JVM/CI job có cơ chế coordination bên ngoài.
- [ ] File/DB/distributed lock có timeout và quy tắc giải phóng rõ.
- [ ] Nhiều lock được lấy theo thứ tự nhất quán.
- [ ] Critical section ngắn và không giữ lock khi chờ vô hạn.
- [ ] Test chạy lặp ở chế độ parallel để kiểm tra race condition.
- [ ] CI lưu log, thread dump và resource name khi có timeout.

## Kết luận

Resource lock giúp các test phối hợp khi cùng truy cập tài nguyên không thể chia sẻ an toàn. Trong JUnit Jupiter, @ResourceLock với READ và READ_WRITE cho phép giữ concurrency giữa các reader và tuần tự hóa writer; @Execution(SAME_THREAD) và @Isolated giải quyết các phạm vi tuần tự rộng hơn. Các khóa này chỉ điều phối test trong phạm vi JUnit execution, không tự bảo vệ tài nguyên trước JVM khác hoặc CI job khác. Hãy ưu tiên tài nguyên riêng, khóa đúng phạm vi, khôi phục trạng thái trong cleanup và dùng cơ chế bên ngoài khi cần đồng bộ xuyên process. Kiểm thử song song có chủ đích cùng bằng chứng lock sẽ giúp suite nhanh hơn mà vẫn giữ kết quả ổn định và truy vết được.
