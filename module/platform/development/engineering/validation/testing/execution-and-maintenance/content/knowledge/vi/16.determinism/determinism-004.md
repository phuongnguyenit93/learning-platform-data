# Kiểm soát dữ liệu ngẫu nhiên bằng seed được ghi nhận

Kiểm thử đôi khi cần dữ liệu ngẫu nhiên để khám phá nhiều tổ hợp đầu vào, tạo hồ sơ người dùng, sinh đơn hàng hoặc kiểm tra thuộc tính của thuật toán. Ngẫu nhiên giúp mở rộng phạm vi kiểm thử, nhưng nếu không kiểm soát thì một lỗi có thể chỉ xuất hiện trong một lần chạy rồi biến mất khi chạy lại. Nhóm sẽ khó tái hiện lỗi, khó so sánh kết quả giữa local và CI, và khó xác định thay đổi nào đã gây ra sai lệch.

Một **seed được ghi nhận** giúp tái tạo chuỗi dữ liệu do bộ sinh số giả ngẫu nhiên tạo ra. Mỗi test run có thể dùng một seed gốc; mỗi test case hoặc worker có thể nhận seed riêng được suy ra ổn định từ seed gốc và định danh của nó. Khi test thất bại, lưu seed cùng phiên bản bộ sinh, cấu hình và dữ liệu liên quan để chạy lại đúng trường hợp.

Seed là một phần của khả năng tái lập, không phải lời bảo đảm rằng toàn bộ môi trường sẽ giống hệt. Nó kiểm soát một nguồn ngẫu nhiên cụ thể. Thời gian, lịch chạy song song, network, database, dữ liệu bên ngoài và thứ tự thực thi vẫn cần được quản lý riêng.

## 1. Seed là gì và vì sao cần ghi nhận?

Seed là giá trị khởi tạo cho một bộ sinh số giả ngẫu nhiên (pseudo-random number generator, PRNG). PRNG dùng trạng thái nội bộ và thuật toán xác định để sinh ra một chuỗi giá trị có vẻ ngẫu nhiên. Với cùng thuật toán, cùng seed và cùng thứ tự lời gọi, chuỗi kết quả sẽ lặp lại.

Ví dụ, một test tạo 100 số nguyên ngẫu nhiên để kiểm tra hàm tính phí. Nếu seed không được lưu, lần chạy sau có thể sinh ra 100 giá trị khác. Nếu một giá trị ở biên làm lộ lỗi, nhóm có thể không tìm lại được lỗi đó. Khi seed được ghi nhận, test có thể tái tạo cùng chuỗi đầu vào trong điều kiện tương đương.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Seed | Giá trị khởi tạo PRNG | 20261211 |
| PRNG | Thuật toán sinh chuỗi giả ngẫu nhiên | java.util.Random |
| Run seed | Seed gốc của một test run | 20261211 |
| Case seed | Seed riêng cho một test case | Suy ra từ run seed và test ID |
| Randomized test data | Dữ liệu được sinh từ PRNG | Danh sách số, tên giả, trạng thái đơn hàng |
| Replay | Chạy lại test với seed và cấu hình đã ghi | -Dtest.seed=20261211 |

Seed thường không phải bí mật. Tuy nhiên, dữ liệu được sinh ra vẫn có thể chứa thông tin nhạy cảm nếu test vô tình lấy dữ liệu thật hoặc kết hợp seed với nguồn dữ liệu riêng tư. Không ghi dữ liệu cá nhân, token hoặc secret vào log chỉ vì test đang dùng seed.

## 2. Ngẫu nhiên giả và ngẫu nhiên không kiểm soát

PRNG không tạo ra ngẫu nhiên vật lý. Nó tạo chuỗi xác định từ seed. Đây là đặc tính có ích cho kiểm thử vì có thể lặp lại kết quả.

Ngược lại, một số nguồn ngẫu nhiên hoặc không xác định không được điều khiển bằng cách đặt seed thông thường:

- Math.random() dùng nguồn ngẫu nhiên nội bộ của runtime và không cung cấp API seed chuẩn cho từng test.
- ThreadLocalRandom được thiết kế cho truy cập đồng thời, không phải để tái tạo chuỗi bằng seed do test cung cấp.
- SecureRandom phục vụ mục tiêu bảo mật và không nên bị thay bằng PRNG yếu chỉ để test có kết quả cố định.
- UUID ngẫu nhiên, dữ liệu Faker, property-based generator hoặc thư viện tạo fixture có thể có seed riêng và thuật toán riêng.
- Thứ tự thread, thời điểm hệ thống, response mạng và trạng thái dịch vụ ngoài không được kiểm soát chỉ bằng seed của PRNG.

Nếu test cần dữ liệu có thể tái lập, hãy đưa nguồn ngẫu nhiên vào dependency của đối tượng được kiểm thử. Điều này giúp test truyền một PRNG có seed rõ ràng thay vì phụ thuộc vào trạng thái toàn cục của runtime.

## 3. Khi nào nên dùng dữ liệu ngẫu nhiên?

Không phải test nào cũng cần random. Nếu một yêu cầu có các trường hợp biên đã biết, dữ liệu tường minh thường dễ đọc và dễ chẩn đoán hơn.

| Mục tiêu | Cách tạo dữ liệu phù hợp |
|---|---|
| Kiểm tra một quy tắc nghiệp vụ cụ thể | Dữ liệu cố định, đặt tên rõ |
| Kiểm tra giá trị biên | Danh sách giá trị biên tường minh |
| Khám phá nhiều tổ hợp đầu vào | PRNG có seed và giới hạn phạm vi |
| Property-based testing | Generator có seed, shrinking và báo cáo replay |
| Tạo fixture lớn | Factory có seed, dữ liệu tổng hợp và revision |
| Kiểm tra tính bảo mật của entropy | Dùng cơ chế bảo mật thật và test vector phù hợp; không thay bằng PRNG xác định |

Ví dụ, để kiểm tra phí giao hàng bằng 0, dùng trực tiếp giá trị 0. Để khám phá nhiều khối lượng hàng, khu vực và loại khách hàng, có thể sinh dữ liệu ngẫu nhiên trong miền hợp lệ rồi ghi seed. Hai cách bổ sung cho nhau: ví dụ tường minh xác minh yêu cầu cụ thể, random giúp tìm tổ hợp chưa được nghĩ đến.

## 4. Nguyên tắc thiết kế seed có thể tái lập

Một chính sách seed tốt cần trả lời được seed được tạo ở đâu, được truyền đến thành phần nào, được ghi ở đâu và dùng lại ra sao.

### 4.1. Chọn một seed gốc cho mỗi test run

Có thể truyền seed từ dòng lệnh hoặc tạo một seed mới khi bắt đầu run. Nếu seed được tạo tự động, phải ghi nó trước khi thực thi test để khi failure xảy ra vẫn có giá trị replay.

Ví dụ:

- CI tạo một seed gốc cho mỗi job và lưu vào log/artifact.
- Local developer truyền seed cụ thể để tái hiện lỗi.
- Một test suite có thể dùng seed gốc chung nhưng suy ra case seed riêng cho từng test.

Không tạo seed mới bên trong mỗi lần gọi hàm sinh dữ liệu nếu mục tiêu là tái lập cả test. Nếu mỗi lần gọi lại tự lấy seed mới, cùng một run có thể chứa nhiều chuỗi không được ghi nhận.

### 4.2. Ghi seed thực tế, không chỉ ghi cấu hình dự kiến

Nếu cấu hình cho phép seed mặc định, seed được chọn ngẫu nhiên hoặc seed bị framework thay đổi, hãy ghi giá trị thực tế đã dùng. Log nên xuất hiện trong report của test run và có thể tìm kiếm theo TEST_SEED.

Khi có nhiều tầng sinh dữ liệu, ghi riêng seed của từng tầng hoặc ghi quan hệ dẫn xuất:

- Run seed.
- Case seed.
- Seed của Faker/property generator nếu khác PRNG chính.
- Seed dùng để xáo trộn thứ tự test nếu runner có random ordering.

Không dùng một trường seed mơ hồ cho nhiều bộ sinh độc lập.

### 4.3. Dùng seed riêng theo test case

Nếu toàn bộ suite chia sẻ một PRNG global, kết quả của test B có thể phụ thuộc test A đã tiêu thụ bao nhiêu giá trị ngẫu nhiên. Khi thêm một lời gọi random vào test A, dữ liệu của test B thay đổi dù test B không đổi.

Tốt hơn là tạo PRNG riêng cho mỗi test case từ run seed và một định danh ổn định:

    caseSeed = derive(runSeed, stableTestId)

stableTestId nên là ID test hoặc tên test ổn định, không phụ thuộc thứ tự test được chạy. Với parameterized test, thêm một khóa trường hợp rõ ràng để mỗi invocation có seed riêng.

### 4.4. Giữ thuật toán và phiên bản

Cùng seed không bảo đảm cùng dữ liệu nếu thuật toán PRNG, thư viện Faker hoặc cấu hình generator thay đổi. Lưu:

- Tên PRNG và phiên bản runtime.
- Phiên bản thư viện sinh dữ liệu.
- Phiên bản test code và generator configuration.
- Số lượng lần gọi hoặc giới hạn sinh dữ liệu nếu ảnh hưởng kết quả.

Khi nâng phiên bản dependency, chạy regression với seed cũ để phát hiện thay đổi trong chuỗi dữ liệu.

## 5. Dùng seed trong Java và JUnit

Java cung cấp java.util.Random, có thể khởi tạo bằng seed tường minh. Cùng seed và cùng chuỗi lời gọi trên cùng implementation sẽ tạo cùng chuỗi giá trị.

### 5.1. Truyền seed trực tiếp vào test

```java
import java.util.Random;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ShippingCalculatorTest {

    @Test
    void calculatesNonNegativeFee() {
        long seed = 20261211L;
        Random random = new Random(seed);

        System.out.println("TEST_SEED=" + seed);

        for (int i = 0; i < 100; i++) {
            int weightGrams = random.nextInt(50_000);
            int fee = ShippingCalculator.calculate(weightGrams);
            assertTrue(fee >= 0, "weightGrams=" + weightGrams);
        }
    }
}
```

Ví dụ này luôn chạy cùng 100 giá trị khi seed và thứ tự lời gọi không đổi. Nếu assertion fail, log seed và giá trị đầu vào giúp tái hiện. Trong test thực tế, cần xác định miền dữ liệu hợp lệ và kiểm tra thêm các bất biến nghiệp vụ phù hợp.

### 5.2. Lấy seed từ system property

Để replay mà không sửa mã nguồn, đọc seed từ system property. Khi không truyền seed, có thể tạo một seed mới cho run bằng SecureRandom, sau đó dùng Random với seed đó để sinh dữ liệu kiểm thử.

```java
import java.security.SecureRandom;

final class TestSeeds {
    private TestSeeds() {}

    static long runSeed() {
        String configured = System.getProperty("test.seed");
        long seed;

        if (configured == null || configured.isBlank()) {
            seed = new SecureRandom().nextLong();
        } else {
            seed = Long.parseLong(configured.trim());
        }

        System.out.println("TEST_SEED=" + seed);
        return seed;
    }
}
```

SecureRandom ở đây chỉ tạo một seed gốc khi người chạy không cung cấp seed. Dữ liệu kiểm thử sau đó được tạo bằng PRNG xác định. Không dùng SecureRandom để sinh lại dữ liệu theo cách này nếu mục tiêu là tái tạo cùng chuỗi.

Có thể lưu run seed một lần ở cấp test class hoặc test run rồi truyền vào từng test. Tránh gọi runSeed() nhiều lần trong cùng test run vì mỗi lần có thể tạo seed mới và log khó đối chiếu.

### 5.3. Suy ra case seed ổn định

Ví dụ đơn giản dùng hash ổn định của test ID để tạo seed riêng:

```java
final class CaseSeedDerivation {
    private CaseSeedDerivation() {}

    static long forCase(long runSeed, String stableTestId) {
        long hash = 0xcbf29ce484222325L;
        for (byte value : stableTestId.getBytes(java.nio.charset.StandardCharsets.UTF_8)) {
            hash ^= Byte.toUnsignedLong(value);
            hash *= 0x100000001b3L;
        }
        return runSeed ^ hash;
    }
}
```

Đây là phép dẫn xuất ổn định cho mục đích tách luồng test, không phải hàm băm bảo mật. Dùng test ID duy nhất, không dùng vị trí test trong danh sách vì thứ tự có thể thay đổi. Nếu hệ thống có chuẩn seed derivation riêng, hãy dùng chuẩn đó và ghi rõ thuật toán.

Ví dụ sử dụng:

```java
@Test
void generatesValidOrderInput() {
    long runSeed = TestRunContext.seed();
    long caseSeed = CaseSeedDerivation.forCase(
        runSeed,
        "OrderInputTest#generatesValidOrderInput"
    );

    System.out.println("CASE_SEED=" + caseSeed);
    Random random = new Random(caseSeed);

    OrderInput input = OrderInputFactory.valid(random);
    assertTrue(OrderValidator.isValid(input));
}
```

TestRunContext.seed() đại diện cho fixture cấp run đọc và lưu run seed một lần. OrderInputFactory nhận PRNG qua tham số, không tự tạo random global. Nhờ đó test có thể tái lập dữ liệu riêng mà không phụ thuộc vào các test khác.

### 5.4. Truyền seed từ Maven

Với Maven Surefire, truyền system property đến forked test JVM. Ví dụ:

```bash
./mvnw -Dtest.seed=20261211 -Dtest=ShippingCalculatorTest test
```

Nếu dự án fork test JVM, kiểm tra cấu hình Surefire để bảo đảm Maven user property được chuyển thành system property trong tiến trình test; có thể ánh xạ bằng systemPropertyVariables. Nếu có nhiều execution, profile hoặc fork riêng, xác nhận seed được truyền đến đúng execution. Khi không truyền seed, helper có thể tạo seed mới và in giá trị thực tế ra log.

### 5.5. Truyền seed từ Gradle

Với Gradle Groovy DSL, có thể ánh xạ project property vào system property của Test task:

```groovy
tasks.withType(Test).configureEach {
    def configuredSeed = providers.gradleProperty('testSeed')
    if (configuredSeed.isPresent()) {
        systemProperty 'test.seed', configuredSeed.get()
    }
}
```

Chạy với seed cụ thể:

```bash
./gradlew test -PtestSeed=20261211
```

Nếu không truyền testSeed, helper trong test có thể tạo seed mới. Với Kotlin DSL, dùng providers.gradleProperty("testSeed") trong cấu hình Test task và gọi systemProperty("test.seed", value) tương ứng. Không giả định project property tự động xuất hiện trong JVM chạy test nếu build chưa ánh xạ nó.

## 6. Kiểm soát seed trong parameterized và property-based test

Parameterized test thường dùng danh sách đầu vào tường minh. Khi dữ liệu được sinh ngẫu nhiên, cần đưa seed hoặc case ID vào report để biết invocation nào đã chạy.

### 6.1. Parameterized test với seed làm tham số

```java
@ParameterizedTest(name = "seed={0}")
@ValueSource(longs = {17L, 20261211L, 987654321L})
void parserHandlesGeneratedWhitespace(long seed) {
    Random random = new Random(seed);
    String input = InputFactory.stringWithWhitespace(random);

    assertTrue(Parser.canParse(input));
}
```

Cách này tạo một seed regression cố định cho từng trường hợp. Khi tìm được seed gây lỗi, thêm nó vào tập dữ liệu hồi quy để lỗi tiếp tục được kiểm tra trong các lần chạy sau.

### 6.2. Property-based testing

Property-based testing sinh nhiều đầu vào để kiểm tra một thuộc tính tổng quát thay vì chỉ xác minh một ví dụ cụ thể. Framework có thể sinh hàng trăm hoặc hàng nghìn trường hợp, sau đó thu nhỏ (shrink) đầu vào để tìm phản ví dụ đơn giản hơn.

Ví dụ với jqwik:

```java
import net.jqwik.api.ForAll;
import net.jqwik.api.Property;

import static org.junit.jupiter.api.Assertions.assertEquals;

class MoneyPropertyTest {

    @Property(seed = "20261211")
    void addingZeroDoesNotChangeAmount(@ForAll long amount) {
        assertEquals(amount, Money.add(amount, 0));
    }
}
```

Trong jqwik, seed của property có thể được cố định để replay chuỗi sinh dữ liệu. Khi framework báo lỗi, lưu seed, property name, số lần thử, phiên bản jqwik và phản ví dụ đã shrink. Nếu framework thay đổi thuật toán sinh hoặc cấu hình, chỉ seed có thể không đủ để tạo đúng phản ví dụ cũ; lưu cả input đã shrink giúp điều tra bền vững hơn.

Khi chạy property test khám phá, có thể để framework chọn seed mới cho mỗi run nhưng phải giữ seed trong report. Khi phát hiện defect, replay seed đó và thêm phản ví dụ tối giản vào regression suite.

### 6.3. Seed cố định và seed thay đổi theo run

Hai chiến lược có mục tiêu khác nhau:

| Chiến lược | Lợi ích | Giới hạn |
|---|---|---|
| Seed cố định trong test | Kết quả ổn định, phù hợp regression | Chỉ khám phá một chuỗi dữ liệu |
| Seed mới mỗi test run và ghi lại | Mở rộng khám phá giữa các run | Cần lưu seed để replay lỗi |
| Tập seed đã biết | Bao phủ các trường hợp từng gây lỗi | Tập seed có thể lớn và tốn thời gian |
| Seed theo build hoặc lịch chạy | Có thể phân tán dữ liệu giữa các lần CI | Cần lưu build ID và seed thực tế |

Không nên chỉ dùng một seed cố định cho mọi lần CI nếu mục tiêu là khám phá dữ liệu mới. Ngược lại, không nên để seed thay đổi mà không ghi nhận vì lỗi sẽ khó tái hiện. Một cách cân bằng là giữ seed regression cố định, đồng thời chạy thêm một tập exploratory seed có ghi nhận.

## 7. Seed cho Faker và factory dữ liệu

Thư viện Faker hoặc factory có thể tạo tên, địa chỉ, email, số điện thoại và dữ liệu nghiệp vụ giả. Nhiều thư viện hỗ trợ seed cho generator hoặc instance. Cần kiểm tra API và version cụ thể của thư viện đang dùng.

Các nguyên tắc:

- Tạo instance generator riêng cho test hoặc worker.
- Đặt seed trước khi tạo bất kỳ dữ liệu nào.
- Truyền generator vào factory thay vì dùng singleton global.
- Ghi phiên bản Faker và locale.
- Ghi seed của Faker nếu khác seed PRNG chính.
- Tránh dữ liệu có định dạng giống dữ liệu cá nhân thật nếu có nguy cơ bị hiểu nhầm hoặc gửi ra ngoài hệ thống.

Locale có thể làm thay đổi chuỗi được sinh ngay cả khi seed giống nhau. Một thư viện Faker được nâng phiên bản cũng có thể thay đổi danh sách từ hoặc thuật toán chọn giá trị. Vì vậy, replay cần cùng seed, locale và version.

Không dùng Faker để tạo dữ liệu có ý nghĩa bảo mật như mật khẩu production, API key hoặc token. Dùng secret test chuyên biệt được quản lý theo cơ chế an toàn.

## 8. Randomized test order là một seed khác

Một suite có thể xáo trộn thứ tự test để phát hiện phụ thuộc thứ tự. Seed dùng để sinh dữ liệu và seed dùng để xáo trộn test order là hai cấu hình riêng.

Ví dụ:

- Data seed tạo một đơn hàng có số lượng ngẫu nhiên.
- Order seed quyết định OrderRepositoryTest chạy trước hay sau OrderServiceTest.

Nếu chỉ ghi data seed, nhóm có thể tái tạo dữ liệu nhưng không tái tạo được thứ tự đã làm lộ lỗi. Nếu runner hỗ trợ randomized order, ghi cả order seed hoặc danh sách thứ tự thực tế. Khi điều tra lỗi phụ thuộc thứ tự, lưu test class/method đứng trước test fail và trạng thái fixture giữa chúng.

Không dựa vào thứ tự mặc định của filesystem, reflection hoặc discovery. Test nên độc lập và có setup/cleanup riêng; random order là công cụ phát hiện phụ thuộc, không phải cơ chế làm cho phụ thuộc trở nên hợp lệ.

## 9. Chạy song song mà vẫn giữ tính tái lập

Một PRNG dùng chung giữa nhiều thread có thể sinh chuỗi phụ thuộc vào thứ tự thread lấy giá trị. Ngay cả khi lớp random thread-safe, thứ tự interleaving vẫn có thể khác giữa các lần chạy.

Để giảm phụ thuộc:

- Tạo generator riêng cho mỗi test case hoặc worker.
- Suy ra case seed từ run seed và stable test ID.
- Không dùng chỉ số worker nếu worker assignment có thể thay đổi giữa các lần chạy, trừ khi assignment cũng được ghi lại.
- Tránh generator global hoặc static mutable.
- Ghi test ID, worker ID, case seed và dữ liệu được sinh khi cần.
- Với test cần thứ tự xác định, điều phối bằng barrier hoặc scheduler test thay vì dựa vào timing.

Ví dụ, test A và test B cùng nhận run seed nhưng có stable ID khác nhau. Mỗi test tạo PRNG riêng từ case seed, nên việc test A tiêu thụ thêm một giá trị random không làm thay đổi chuỗi của test B.

Seed không tái tạo được mọi race condition. Nếu lỗi phụ thuộc lịch chạy thread, cần thêm event trace, thứ tự thao tác, barrier, scheduler hoặc công cụ kiểm thử concurrency. Seed chỉ có thể tái tạo phần lựa chọn ngẫu nhiên nếu lịch chạy đó được điều khiển bởi PRNG đã seed.

## 10. Những nguồn không xác định mà seed không kiểm soát

Một test có seed cố định vẫn có thể flaky nếu phụ thuộc các nguồn khác:

| Nguồn | Vì sao seed không đủ | Cách kiểm soát |
|---|---|---|
| System clock | Thời gian tiếp tục thay đổi | Inject Clock, dùng fixed clock trong test |
| Timezone/locale | Format và parsing phụ thuộc cấu hình | Cố định timezone, locale và encoding |
| UUID | API tạo UUID có nguồn ngẫu nhiên riêng | Inject UUID supplier hoặc ID generator test |
| Thread scheduling | OS quyết định lịch chạy | Dùng synchronization, barrier và event trace |
| Network | Latency, packet loss và service state thay đổi | Stub/service sandbox, fault injection và timeout rõ |
| Database | Dữ liệu tồn dư, lock và transaction cạnh tranh | Database cô lập, reset fixture và transaction rõ |
| Filesystem | Thứ tự liệt kê và nội dung file có thể thay đổi | Tạo fixture file cố định và sort kết quả khi hợp đồng cho phép |
| Environment variables | Khác nhau giữa local và CI | Khai báo cấu hình test rõ ràng |
| Random port | Cổng được cấp có thể khác | Ghi port hoặc dùng endpoint động từ fixture |
| External API | Response và dữ liệu thay đổi | Contract stub, sandbox hoặc snapshot có revision |
| Test order | Discovery và scheduling có thể khác | Ghi order seed và loại bỏ phụ thuộc thứ tự |

Không cố dùng một seed để giải quyết tất cả các nguồn này. Hãy xác định từng nguồn không xác định, inject dependency hoặc tạo fixture phù hợp và ghi metadata tương ứng.

### 10.1. Kiểm soát thời gian bằng Clock

Với Java, truyền Clock vào thành phần cần đọc thời gian:

```java
import java.time.Clock;
import java.time.Instant;

public final class ExpiryService {
    private final Clock clock;

    public ExpiryService(Clock clock) {
        this.clock = clock;
    }

    public boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
```

Trong test, dùng Clock.fixed(...) để mọi lần đọc thời gian trả về cùng một instant. Điều này kiểm soát thời gian độc lập với random seed và giúp kiểm tra chính xác ranh giới hết hạn.

### 10.2. Kiểm soát ID

Nếu test không cần kiểm tra chất lượng UUID ngẫu nhiên, inject Supplier<UUID> hoặc một ID generator có thể cấu hình. Dùng ID cố định giúp report dễ đọc và so sánh. Nếu mục tiêu là kiểm tra uniqueness hoặc entropy, phải kiểm tra cơ chế thực tế theo yêu cầu bảo mật và thống kê phù hợp, không thay bằng ID cố định.

## 11. Không làm suy yếu randomness bảo mật

Seed cố định phù hợp với dữ liệu test và thuật toán cần tái lập. Nó không phù hợp để thay thế nguồn ngẫu nhiên bảo mật trong ứng dụng production.

Không:

- Seed SecureRandom bằng giá trị công khai trong production để tạo token hoặc key.
- Dùng java.util.Random thay cho CSPRNG trong mã bảo mật.
- Ghi secret, token hoặc giá trị entropy thật vào test log.
- Giả định test pass với PRNG chứng minh cơ chế tạo khóa an toàn.

Nếu cần kiểm tra code bảo mật, dùng test vector chuẩn, dependency injection cho ranh giới sinh entropy và kiểm tra hợp đồng của CSPRNG. Có thể dùng fake generator trong test đơn vị để xác minh nhánh xử lý, nhưng phải có test riêng xác minh wiring production vẫn dùng nguồn ngẫu nhiên bảo mật.

## 12. Ghi nhận seed trong test report

Seed cần được lưu cùng ngữ cảnh thực thi. Một bản ghi tối thiểu nên có:

| Trường | Nội dung |
|---|---|
| test_run_id | Định danh test run |
| test_execution_id | Định danh test case/invocation |
| run_seed | Seed gốc |
| case_seed | Seed thực tế của test case |
| prng | Tên thuật toán/implementation |
| runtime_version | Phiên bản JDK/runtime |
| generator_version | Phiên bản Faker/property generator nếu dùng |
| generator_config | Locale, miền giá trị, số lượng dữ liệu và cấu hình |
| test_order_seed | Seed xáo trộn thứ tự test nếu có |
| test_data_revision | Phiên bản fixture hoặc dataset |
| failure_input | Input gây lỗi hoặc phản ví dụ đã shrink nếu có |

Ví dụ log:

```text
TEST_RUN_ID=TR-QA-2026-1211-04
TEST_EXECUTION_ID=EX-00042
TEST_ID=OrderInputTest#generatesValidOrderInput
RUN_SEED=20261211
CASE_SEED=-782340912345
PRNG=java.util.Random
JDK=21
DATA_REVISION=order-fixtures-v7
```

Không chỉ ghi seed ở cuối log sau khi test fail; process có thể bị kill trước khi ghi. Ghi metadata khi test bắt đầu hoặc đính kèm vào test report/CI artifact. Nếu log có nhiều test song song, dùng structured fields để tránh nhầm seed giữa các test.

## 13. Tái hiện lỗi bằng seed đã ghi

Quy trình replay cần tái tạo cả nguồn dữ liệu và điều kiện có ảnh hưởng:

1. Lấy run seed và case seed từ report của lần chạy fail.
2. Xác định test ID, invocation hoặc property name gây lỗi.
3. Dùng cùng source revision, PRNG và phiên bản generator.
4. Dùng cùng test data revision, locale và cấu hình sinh dữ liệu.
5. Truyền seed vào đúng test JVM hoặc framework property.
6. Chạy riêng test fail để giảm nhiễu, sau đó chạy lại trong cùng suite nếu lỗi có thể phụ thuộc thứ tự.
7. So sánh input được sinh và trạng thái ban đầu với report cũ.
8. Nếu vẫn không tái hiện, kiểm tra các nguồn khác như clock, concurrency, network, database và test order.

Ví dụ replay Maven:

```bash
./mvnw -Dtest.seed=20261211 -Dtest=ShippingCalculatorTest test
```

Ví dụ replay Gradle:

```bash
./gradlew test -PtestSeed=20261211 --tests '*ShippingCalculatorTest'
```

Các lệnh giả định build đã ánh xạ property như phần cấu hình ở trên. Nếu report ghi case_seed riêng, test cần nhận đúng case seed hoặc helper phải suy ra lại bằng cùng thuật toán. Truyền run seed vào nơi đang mong đợi case seed sẽ tạo chuỗi khác.

### 13.1. Khi seed không tái hiện được lỗi

Đó là tín hiệu rằng lỗi còn phụ thuộc yếu tố khác hoặc metadata chưa đầy đủ. Kiểm tra:

- PRNG hoặc thư viện generator đã thay version chưa?
- Số lần gọi random có thay đổi do nhánh code khác không?
- Test có chia sẻ generator global với test khác không?
- Invocation có cùng thứ tự hoặc cùng worker assignment không?
- Input thực tế có bị thay đổi bởi factory, normalization hoặc serialization không?
- Lỗi có phụ thuộc thời gian, race, network hoặc dữ liệu bên ngoài không?

Nếu đã có input gây lỗi, lưu input đó như regression fixture riêng. Seed giúp tái tạo cách sinh dữ liệu; input đã lưu giúp giữ lại phản ví dụ ngay cả khi generator thay đổi.

## 14. Seed và shrinking trong property-based testing

Property-based framework có thể giảm một input lớn thành phản ví dụ nhỏ hơn. Ví dụ, một danh sách 80 phần tử làm lộ lỗi; shrinking có thể tìm được danh sách 3 phần tử vẫn làm property fail.

Khi có failure, nên giữ cả:

- Seed của lần sinh.
- Property/method name.
- Số lần thử và cấu hình generator.
- Phản ví dụ cuối cùng sau shrinking.
- Phiên bản framework và runtime.

Seed thường giúp tái tạo quá trình sinh, còn phản ví dụ đã shrink là bằng chứng trực tiếp về input gây lỗi. Thêm phản ví dụ tối giản vào regression test để bảo vệ fix; tiếp tục giữ property test với seed mới để khám phá các trường hợp khác.

Không biến một seed fail thành seed cố định duy nhất của property test rồi bỏ khám phá. Duy trì cả regression example và exploratory generation.

## 15. Chiến lược seed cho CI/CD

CI nên cân bằng giữa khả năng tái lập và khả năng khám phá:

| Pipeline | Chiến lược seed | Mục tiêu |
|---|---|---|
| Pull request | Tập seed regression cố định | Kết quả ổn định và phản hồi nhanh |
| Nightly | Seed mới theo run, luôn ghi nhận | Khám phá đầu vào mới |
| Release candidate | Tập seed cố định + một số exploratory seed | Bảo đảm regression và kiểm tra thêm |
| Failure replay | Dùng đúng run/case seed từ report | Tái hiện lỗi |
| Stress/property test | Nhiều seed, số lần thử và giới hạn thời gian rõ | Tìm lỗi hiếm trong miền rộng |

Nếu CI tạo seed từ build number hoặc timestamp, lưu cả giá trị cuối cùng. Không suy seed lại từ thời điểm sau khi job đã chạy vì timezone hoặc format có thể khác. Có thể dùng một seed mới mỗi nightly run nhưng phải lưu trong artifact để khi có lỗi, developer chạy lại được.

Với pipeline song song, mỗi shard/worker cần seed được suy ra từ run seed và định danh shard ổn định. Nếu worker assignment thay đổi, không dùng số worker vật lý làm định danh duy nhất nếu mục tiêu là tái lập độc lập với scheduling.

## 16. Sai sót thường gặp và cách phòng tránh

| Sai sót | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng random global không seed | Không thể tái tạo chuỗi dữ liệu | Inject PRNG có seed |
| Sinh seed mới ở mỗi helper call | Một test có nhiều seed không được ghi nhận | Tạo seed một lần ở cấp run/case |
| Ghi seed nhưng không ghi PRNG/version | Cùng seed có thể sinh chuỗi khác sau nâng cấp | Ghi thuật toán và phiên bản generator |
| Chia sẻ một Random giữa nhiều test | Dữ liệu phụ thuộc thứ tự và interleaving | Generator riêng theo test |
| Dùng test index làm case seed | Thêm/bớt test làm seed thay đổi | Dùng stable test ID |
| Chỉ giữ run seed khi có case seed riêng | Replay tạo dữ liệu khác | Lưu cả run seed và case seed |
| Không ghi seed của Faker/property framework | Không tái tạo được dữ liệu ở tầng đó | Ghi seed và version từng generator |
| Nhầm seed dữ liệu với seed test order | Replay đúng dữ liệu nhưng sai thứ tự gây lỗi | Lưu order seed riêng |
| Nghĩ seed kiểm soát race condition | Lỗi concurrency vẫn không tái hiện | Ghi event trace và điều phối scheduling |
| Chỉ dùng seed cố định trong mọi run | Phạm vi khám phá không mở rộng | Kết hợp regression seed và exploratory seed |
| Chỉ lưu seed, bỏ input fail đã shrink | Mất phản ví dụ khi generator thay đổi | Lưu cả minimal failing input |
| Seed PRNG yếu cho token/key production | Làm suy yếu bảo mật | Giữ CSPRNG trong production và test đúng ranh giới |

## 17. Quy trình triển khai kiểm soát seed

1. **Xác định nguồn random.** Liệt kê PRNG, Faker, property generator, UUID hoặc dữ liệu ngẫu nhiên khác mà test sử dụng.
2. **Chọn seed owner.** Quy định run seed được tạo ở CI, build tool hay test fixture.
3. **Tạo seed một lần.** Đọc seed được truyền vào hoặc sinh seed mới cho run.
4. **Suy ra case seed ổn định.** Dùng test ID/invocation key thay vì thứ tự thực thi.
5. **Inject generator.** Truyền PRNG vào factory/service thay vì dùng global random.
6. **Ghi metadata.** Lưu run seed, case seed, PRNG/version, generator config và dataset revision.
7. **Chạy test.** Giữ giới hạn dữ liệu, số lần thử và timeout.
8. **Replay khi fail.** Dùng đúng seed và cấu hình; lưu cả input gây lỗi.
9. **Tách nguồn không xác định khác.** Kiểm soát clock, order, concurrency, network và database.
10. **Bổ sung regression.** Đưa seed hoặc phản ví dụ đã gây lỗi vào tập hồi quy.

## 18. Checklist kiểm soát dữ liệu ngẫu nhiên

**Thiết kế và sinh dữ liệu**

- [ ] Đã xác định test nào thực sự cần random.
- [ ] Dữ liệu biên và trường hợp nghiệp vụ quan trọng vẫn có test tường minh.
- [ ] PRNG được inject thay vì dùng nguồn global không kiểm soát.
- [ ] Run seed được tạo một lần và case seed được suy ra từ stable test ID.
- [ ] Generator có giới hạn miền giá trị, số lượng và thời gian.
- [ ] Seed riêng của Faker/property generator được quản lý nếu có.

**Ghi nhận và replay**

- [ ] Log/report có run seed và case seed thực tế.
- [ ] Ghi PRNG, runtime, generator version và cấu hình liên quan.
- [ ] Ghi test ID, invocation, dataset revision và test order seed nếu có.
- [ ] Có lệnh hoặc hướng dẫn truyền seed để replay.
- [ ] Lưu input gây lỗi hoặc phản ví dụ đã shrink.
- [ ] Mỗi attempt có metadata riêng và liên kết với Test Run ID.

**Tính xác định và an toàn**

- [ ] Test song song không chia sẻ PRNG mutable ngoài ý muốn.
- [ ] Không dùng seed để giả định đã kiểm soát clock, network hoặc thread scheduling.
- [ ] Các nguồn không xác định khác đã được inject hoặc ghi nhận.
- [ ] Không dùng PRNG xác định thay CSPRNG trong production.
- [ ] Log không chứa secret hoặc dữ liệu cá nhân.
- [ ] CI kết hợp seed regression cố định với seed exploratory có ghi nhận.

Kiểm soát dữ liệu ngẫu nhiên bằng seed giúp nhóm giữ được lợi ích khám phá của random testing mà vẫn tái hiện được lỗi. Khi seed được tạo có chủ đích, tách theo test case, ghi cùng thuật toán và cấu hình, rồi lưu thêm input gây lỗi, kết quả kiểm thử trở nên dễ điều tra và truy vết hơn. Seed cần đi cùng việc cô lập fixture và kiểm soát các nguồn không xác định khác để tạo ra một test run thực sự có thể tái lập.
