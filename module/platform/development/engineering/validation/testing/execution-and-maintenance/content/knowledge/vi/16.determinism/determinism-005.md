# Thay thế UUID hoặc nguồn sinh mã khi cần tái hiện

Mã định danh thường được tạo tự động trong lúc test chạy. Ứng dụng có thể dùng UUID ngẫu nhiên, bộ đếm tăng dần, timestamp, ID từ database, Snowflake hoặc một dịch vụ cấp mã bên ngoài. Những nguồn này hữu ích trong vận hành thật, nhưng khiến test khó tái hiện nếu giá trị thay đổi ở mỗi lần chạy hoặc phụ thuộc vào thời điểm, thứ tự thread và trạng thái môi trường.

Khi một test thất bại vì ID được tạo khác với dự kiến, cách xử lý bền vững là đưa nguồn sinh mã thành một dependency có thể thay thế. Production tiếp tục dùng nguồn ngẫu nhiên hoặc nguồn ID chính thức; test có thể cấp một giá trị cố định, một bộ sinh xác định theo seed hoặc một hàm tạo ID từ khóa ổn định. Nhờ vậy, test có thể lặp lại cùng đầu vào và tạo cùng ID mà không phải sửa logic nghiệp vụ.

Trong dịch vụ **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, khả năng thay thế nguồn sinh mã giúp tái hiện test failure, kiểm soát dữ liệu theo run, giảm collision khi chạy song song và làm rõ bằng chứng. Việc thay thế phải có phạm vi rõ ràng: ID kiểm thử có thể dự đoán được trong môi trường test, nhưng các ID dùng làm bí mật hoặc cơ chế bảo vệ vẫn cần nguồn ngẫu nhiên an toàn trong production.

## 1. Vì sao UUID và nguồn sinh mã làm test khó tái hiện?

UUID ngẫu nhiên thường tạo ra giá trị mới mỗi lần gọi. Điều đó phù hợp để tránh trùng ID, nhưng có thể gây khó khăn khi test phụ thuộc vào một giá trị cụ thể, khi cần so sánh log giữa hai lần chạy hoặc khi một failure cần được replay.

Các nguồn không xác định thường gặp:

- UUID ngẫu nhiên từ UUID.randomUUID().
- Random hoặc ThreadLocalRandom.
- SecureRandom dùng để tạo nonce hoặc token.
- Timestamp từ hệ thống.
- Bộ đếm hoặc sequence trong database.
- Snowflake/ULID có thành phần thời gian và node identity.
- ID do API hoặc dịch vụ bên ngoài cấp.
- Kafka offset hoặc sequence do broker quản lý.
- Giá trị sinh ra từ thứ tự thread hoặc thứ tự xử lý bất đồng bộ.

Ví dụ, test tạo order rồi kiểm tra message chứa order ID. Nếu mỗi lần chạy tạo một UUID mới, việc tìm message trong log cần thêm correlation ID hoặc execution metadata. Nếu ID mới còn được dùng trong tên queue, object key và record database, việc replay đòi hỏi phải biết toàn bộ các giá trị đã sinh ra.

Không phải mọi giá trị thay đổi đều là lỗi. Mục tiêu là làm cho các yếu tố cần kiểm soát trở nên có thể tái lập, đồng thời vẫn kiểm tra đúng hành vi ngẫu nhiên mà hệ thống cần bảo đảm.

## 2. Phân biệt tính duy nhất và tính xác định

Hai thuộc tính này giải quyết hai vấn đề khác nhau:

- **Tính duy nhất (uniqueness):** nhiều thực thể không nhận cùng ID trong phạm vi cần phân biệt.
- **Tính xác định (determinism):** cùng đầu vào và cùng cấu hình tạo ra cùng kết quả.

UUID ngẫu nhiên ưu tiên tính duy nhất với xác suất collision rất thấp, nhưng không tạo cùng giá trị khi chạy lại. Hàm ID xác định theo khóa tạo cùng ID cho cùng namespace và key, nhưng có thể tạo collision nếu thiết kế namespace không đủ tốt hoặc nếu key bị tái sử dụng sai mục đích.

| Nhu cầu | Cách tiếp cận |
|---|---|
| ID production khó đoán và có xác suất collision thấp | Nguồn ngẫu nhiên phù hợp, ví dụ UUID.randomUUID() |
| Test cần một ID đã biết | Stub hoặc fixed ID source |
| Replay cùng một test execution | Seed/key và metadata đã lưu |
| Nhiều worker cần ID không va chạm | Namespace gồm run, worker, test và attempt |
| Kiểm tra bộ đếm hoặc thứ tự cấp mã | Sequence generator có trạng thái được kiểm soát |
| ID bảo mật như reset token hoặc session secret | Nguồn entropy an toàn; không dùng ID xác định |

Không dùng một chiến lược duy nhất cho mọi loại ID. Hãy xác định ID phục vụ nhận diện, thứ tự, idempotency hay bảo mật trước khi chọn nguồn sinh.

## 3. Tìm đúng nguồn không xác định

Trước khi thay thế, xác định chính xác nơi giá trị được tạo và nơi nó đi vào hành vi cần test.

Một quy trình tìm nguồn:

1. Xác định ID trong assertion, log, request, message hoặc database record.
2. Tìm nơi ID được tạo trong code.
3. Kiểm tra ID có được tạo ở application, database, broker hay dịch vụ ngoài không.
4. Xác định thời điểm tạo: khi khởi tạo object, khi gửi request hay trong worker bất đồng bộ.
5. Xác định các thành phần downstream đang sử dụng ID.
6. Kiểm tra test có phụ thuộc vào format hoặc giá trị cụ thể không.
7. Chọn seam thay thế ở đúng ranh giới.

Nếu ID do database sequence cấp, thay UUID generator trong Java sẽ không tác động tới ID đó. Nếu ID do API đối tác trả về, cần dùng sandbox fixture hoặc adapter giả lập. Thay thế nhầm nguồn có thể làm test xanh nhưng không tái hiện được failure thực tế.

Ghi lại cả nguồn sinh mã và phạm vi ảnh hưởng của nó trong test design hoặc execution metadata.

## 4. Đưa nguồn sinh mã thành dependency có thể thay thế

Không nên gọi UUID.randomUUID() trực tiếp ở nhiều lớp nghiệp vụ. Tạo một abstraction nhỏ để application nhận nguồn ID từ bên ngoài.

Ví dụ Java:

~~~java
import java.util.UUID;

@FunctionalInterface
public interface IdSource {
    UUID nextId();
}

public final class RandomUuidSource implements IdSource {
    @Override
    public UUID nextId() {
        return UUID.randomUUID();
    }
}
~~~

Service nhận dependency qua constructor:

~~~java
public final class OrderService {
    private final IdSource idSource;
    private final OrderRepository repository;

    public OrderService(IdSource idSource, OrderRepository repository) {
        this.idSource = idSource;
        this.repository = repository;
    }

    public Order createOrder(String customerId) {
        UUID orderId = idSource.nextId();
        Order order = new Order(orderId, customerId);
        repository.save(order);
        return order;
    }
}
~~~

Wiring production:

~~~java
OrderService orderService =
    new OrderService(new RandomUuidSource(), orderRepository);
~~~

Test có thể thay IdSource mà không thay đổi logic tạo order, lưu repository hoặc phát event. Đây là một seam rõ ràng: business logic chỉ yêu cầu một ID, còn nơi cung cấp ID được quyết định ở composition root hoặc test fixture.

## 5. Dùng fixed ID khi test cần một giá trị đã biết

Nếu test chỉ cần kiểm tra một luồng cụ thể, fixed ID source là cách đơn giản nhất.

~~~java
UUID expectedOrderId =
    UUID.fromString("7d6f6c4a-4d9a-4c32-8c2f-1a2b3c4d5e6f");

IdSource fixedIds = () -> expectedOrderId;

OrderService service = new OrderService(fixedIds, repository);

Order order = service.createOrder("customer-test-01");

assertEquals(expectedOrderId, order.id());
~~~

Fixed ID giúp test dễ đọc và assertion không phụ thuộc giá trị ngẫu nhiên. Nó đặc biệt hữu ích khi cần kiểm tra:

- ID được lưu đúng vào repository.
- ID xuất hiện trong event hoặc response.
- ID được truyền qua nhiều service.
- Log có thể liên kết bằng ID đã biết.
- Một lỗi đã biết có thể replay với cùng ID.

Không dùng cùng một fixed ID cho nhiều test chạy song song trên cùng database hoặc broker dùng chung. Mỗi test cần namespace riêng hoặc dữ liệu fixture được reset an toàn. Nếu test chỉ kiểm tra mapping, repository giả lập có thể phù hợp hơn việc ghi cùng ID vào database tích hợp.

## 6. Tạo ID xác định từ namespace và logical key

Khi test cần tạo nhiều ID ổn định mà không phải liệt kê từng UUID, có thể sinh ID từ một namespace và logical key.

Với Java, UUID.nameUUIDFromBytes tạo name-based UUID phiên bản 3 từ bytes đầu vào. Cùng một chuỗi bytes sẽ tạo cùng UUID:

~~~java
import java.nio.charset.StandardCharsets;
import java.util.Objects;
import java.util.UUID;

public final class StableTestIds {
    private StableTestIds() {}

    public static UUID forKey(
            String runId,
            String workerId,
            String testId,
            String logicalKey) {
        String name = "qa-id-v1|"
            + part(runId)
            + part(workerId)
            + part(testId)
            + part(logicalKey);

        return UUID.nameUUIDFromBytes(
            name.getBytes(StandardCharsets.UTF_8)
        );
    }

    private static String part(String value) {
        Objects.requireNonNull(value, "namespace component");
        return value.length() + ":" + value;
    }
}
~~~

Sử dụng:

~~~java
UUID orderId = StableTestIds.forKey(
    "RUN-241",
    "worker-02",
    "TC-ORDER-014",
    "primary-order"
);
~~~

Nếu dùng lại cùng các tham số, test nhận cùng UUID. Thay worker ID hoặc logical key sẽ tạo một ID khác trong thực tế với xác suất collision rất thấp.

UUID.nameUUIDFromBytes sử dụng MD5 và tạo UUID version 3; đây là cơ chế name-based tiện dụng, không phải hàm băm mật mã hiện đại cho mục đích bảo mật. Không dùng giá trị này làm password, access token, reset token hoặc secret. Nếu hệ thống yêu cầu UUID version 5, dùng implementation chuẩn SHA-1 UUIDv5 đã được kiểm chứng; đừng đổi thuật toán âm thầm vì điều đó sẽ đổi mọi ID đã sinh.

## 7. Chọn namespace để replay và tránh collision

Namespace quyết định phạm vi mà một logical key được xem là duy nhất. Một ID ổn định chỉ hữu ích khi key phản ánh đúng thực thể.

Có thể kết hợp:

- Run ID: phân biệt lần thực thi.
- Worker ID: phân biệt worker song song.
- Test ID: phân biệt test case.
- Attempt: phân biệt lần thử lại nếu cần dữ liệu mới.
- Logical key: tên vai trò của thực thể trong test, ví dụ primary-order hoặc billing-customer.

Ví dụ:

~~~text
namespace = qa-id-v1:RUN-241:worker-02:TC-ORDER-014
logical_key = primary-order
~~~

Nếu muốn replay đúng failure, phải dùng lại run ID, worker/test identity, attempt và logical key đã ghi trong execution metadata. Nếu tạo run ID mới, ID sinh ra cũng sẽ khác. Đây là hành vi mong muốn khi tạo dữ liệu độc lập cho một lần chạy mới.

Không đưa giá trị ngẫu nhiên mới vào namespace của một lần replay nếu mục tiêu là tái hiện đúng ID cũ. Ngược lại, khi chạy một test độc lập mới, không tái sử dụng namespace của run trước nếu dữ liệu cũ còn tồn tại.

## 8. Bộ sinh tuần tự có trạng thái

Một số test cần kiểm tra sequence hoặc cần ID dễ đọc. Có thể dùng bộ đếm trong phạm vi test:

~~~java
import java.util.concurrent.atomic.AtomicLong;
import java.util.Locale;

public final class SequenceIdSource {
    private final String prefix;
    private final AtomicLong counter;

    public SequenceIdSource(String prefix, long firstValue) {
        this.prefix = prefix;
        this.counter = new AtomicLong(firstValue);
    }

    public String nextId() {
        return prefix + "-" + String.format(
            Locale.ROOT, "%06d", counter.getAndIncrement()
        );
    }
}
~~~

Kết quả có dạng:

~~~text
qa-order-0001
qa-order-0002
qa-order-0003
~~~

Trong ví dụ đầy đủ, cần định dạng số với độ rộng cố định nếu hệ thống yêu cầu. AtomicLong bảo đảm thao tác tăng an toàn giữa các thread, nhưng không bảo đảm test nào nhận số nào nếu thứ tự thread thay đổi.

Sequence generator phù hợp khi test đang kiểm tra hành vi cấp số, thứ tự hoặc quy tắc tăng dần. Không dùng sequence toàn cục cho test song song nếu assertion phụ thuộc mapping giữa test và số thứ tự. Khi cần ID ổn định cho từng test, generator theo logical key thường tốt hơn.

## 9. Seeded random generator và giới hạn của nó

Một PRNG có seed cố định tạo cùng chuỗi giá trị khi thuật toán và thứ tự gọi không đổi. Ví dụ Java:

~~~java
import java.util.Random;

Random random = new Random(241L);

long first = random.nextLong();
long second = random.nextLong();
~~~

Mỗi lần khởi tạo Random với seed 241L sẽ tạo cùng chuỗi số. Tuy nhiên, nếu thêm một lần gọi nextLong ở đầu, mọi giá trị sau đó sẽ dịch vị trí. Điều này khiến test phụ thuộc vào số lần gọi và thứ tự thực thi.

Khi dùng seeded generator:

- Dùng seed riêng theo test hoặc worker.
- Ghi seed và thuật toán vào execution metadata.
- Không chia sẻ một Random mutable giữa test chạy song song.
- Không thêm/bớt lời gọi ngẫu nhiên mà không xem xét ảnh hưởng tới replay.
- Khi failure xảy ra, lưu cả seed và input đã dùng.
- Cân nhắc generator theo key thay cho một chuỗi random tuần tự nếu test cần ổn định từng thực thể.

Seeded PRNG hữu ích cho dữ liệu giả lập hoặc property-based testing. Nó không thay thế SecureRandom trong các trường hợp cần entropy bảo mật.

## 10. Thay thế các nguồn sinh mã khác UUID

Nguồn không xác định không chỉ là UUID. Hãy đưa từng nguồn vào abstraction tương ứng.

| Nguồn | Cách kiểm soát trong test |
|---|---|
| Timestamp | Inject java.time.Clock và dùng fixed Clock |
| Random number | Inject RandomGenerator hoặc interface riêng |
| Database sequence | Dùng database riêng/reset fixture hoặc cấp ID rõ ràng nếu schema hỗ trợ |
| Snowflake | Inject clock, node identity và sequence provider |
| ULID | Inject clock và entropy source |
| ID từ API ngoài | Dùng adapter/sandbox response xác định |
| Kafka offset | Tạo topic/partition riêng hoặc ghi nhận offset thực tế |
| File name | Inject naming strategy hoặc dùng namespace ổn định |

Ví dụ với Clock:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-01T10:00:00Z"),
    ZoneOffset.UTC
);
~~~

Service dùng Clock được inject sẽ nhận cùng thời điểm khi test chạy lại. Điều này hữu ích nếu ID hoặc business key có thành phần ngày giờ.

Không cố ép mọi nguồn sinh mã vào một IdSource duy nhất nếu semantics khác nhau. Thời gian, randomness và database sequence có vòng đời và hợp đồng riêng; tạo abstraction đúng với trách nhiệm của từng nguồn.

## 11. Tách ID nhận diện khỏi secret và token bảo mật

Không phải mọi UUID đều chỉ để nhận diện. Một số hệ thống dùng UUID hoặc chuỗi ngẫu nhiên làm bearer token, session identifier, password reset token, invite code hoặc URL capability. Nếu biết ID là có thể truy cập tài nguyên, giá trị đó mang tính bảo mật.

Các quy tắc:

- Không thay SecureRandom hoặc nguồn entropy bảo mật bằng generator xác định.
- Không dùng fixed ID trong production wiring.
- Không dùng name-based UUID làm bearer token hoặc secret.
- Không lưu token thật trong test report, log hoặc screenshot.
- Dùng test identity và credential riêng cho môi trường test.
- Giữ production source trong composition root; test chỉ thay source qua dependency injection.
- Có guard để cấu hình deterministic generator chỉ được dùng trong profile test.

Một ID có thể dự đoán được chỉ an toàn khi nó không phải bằng chứng xác thực và server vẫn kiểm tra quyền truy cập độc lập. Không dựa vào việc UUID khó đoán như một cơ chế authorization duy nhất.

## 12. Không để test thay đổi wiring production ngoài ý muốn

Một lỗi thiết kế là thêm biến môi trường hoặc cấu hình toàn cục để tắt randomness cho mọi lần chạy. Điều này có thể khiến production vô tình dùng ID xác định.

Ưu tiên dependency injection:

- Production composition root khởi tạo RandomUuidSource hoặc provider chính thức.
- Unit test truyền fixed/deterministic source qua constructor.
- Integration test dùng test fixture cấu hình riêng.
- CI test profile chỉ được bật deterministic source ở phạm vi đã định.
- Application startup fail nếu production profile nhận deterministic provider.

Nếu framework dùng dependency injection container, khai báo provider theo profile hoặc module test. Tránh static mutable singleton có thể bị một test thay đổi và làm ảnh hưởng test tiếp theo.

## 13. Kiểm tra đúng hợp đồng thay vì phụ thuộc chi tiết generator

Test nghiệp vụ thường không cần biết UUID cụ thể. Nếu mục tiêu là xác minh tạo order thành công, chỉ cần kiểm tra ID tồn tại, đúng format hoặc được trả lại nhất quán giữa response và event theo hợp đồng.

Dùng fixed ID khi test cần kiểm tra việc truyền ID qua các thành phần. Dùng property-based hoặc nhiều lần chạy khi kiểm tra tính duy nhất với xác suất phù hợp. Dùng deterministic source khi cần replay một failure phụ thuộc giá trị cụ thể.

Phân biệt:

| Mục tiêu test | Assertion phù hợp |
|---|---|
| ID được lưu | Record có ID và truy vấn lại được |
| ID được truyền qua event | Event chứa cùng ID với response |
| ID có format đúng | Regex/parser hoặc validator của hợp đồng |
| ID không trùng trong batch | Kiểm tra uniqueness trong batch |
| Logic phụ thuộc một ID cụ thể | Fixed ID source |
| Replay failure | Cùng seed/key và metadata |
| Độ khó đoán của token | Kiểm tra cơ chế bảo mật chuyên biệt, không dùng deterministic source |

Đừng kiểm tra implementation detail như UUID.randomUUID được gọi đúng một lần nếu hợp đồng của service chỉ yêu cầu một ID duy nhất. Test quá chặt vào implementation khiến refactor vô hại trở thành breaking change.

## 14. Tạo dữ liệu xác định nhưng vẫn an toàn khi chạy song song

Test song song cần cả tính tái lập và tính độc lập. Nếu mọi worker dùng cùng seed và cùng logical key, chúng có thể tạo cùng ID và ghi đè dữ liệu của nhau.

Một quy tắc namespace:

~~~text
stable_id = f(namespace_version, run_id, worker_id, test_id, attempt, logical_key)
~~~

Để replay, giữ nguyên các thành phần của execution đã thất bại. Để chạy độc lập, cấp run ID mới. Để test retry cùng một thao tác, giữ nguyên idempotency key; để tạo thao tác nghiệp vụ mới, tạo key mới.

Có thể tách namespace theo hai tầng:

- **Replay namespace:** cố định theo execution cần tái hiện.
- **Isolation namespace:** bổ sung worker/test để không va chạm với execution khác.

Không dựa vào thứ tự test trong suite làm namespace. Thứ tự có thể thay đổi khi bật parallel execution hoặc khi framework phân phối test sang worker khác.

## 15. Ghi metadata đủ để tái hiện ID

Khi một test thất bại, chỉ lưu ID cuối cùng đôi khi chưa đủ. Cần lưu cách ID được tạo để lần sau có thể tái hiện.

Metadata có thể gồm:

~~~yaml
id_generation:
  provider: deterministic-name-uuid
  algorithm: java-uuid-v3
  namespace_version: qa-id-v1
  run_id: RUN-241
  worker_id: worker-02
  test_id: TC-ORDER-014
  attempt: 02
  logical_key: primary-order
  generated_value: 7d6f6c4a-4d9a-4c32-8c2f-1a2b3c4d5e6f
~~~

Đây là metadata minh họa cho ID không nhạy cảm. Không lưu seed hoặc generated value nếu chúng có thể tái tạo credential hoặc secret. Với token bảo mật, chỉ ghi principal alias, issuer, expiry và fingerprint được phê duyệt.

Giá trị generated_value trong ví dụ là giá trị minh họa; execution record thực tế phải lưu đúng output do provider đã tạo trong lần chạy đó.

Ghi phiên bản thuật toán hoặc namespace version. Nếu sau này thay cách normalize key hoặc thuật toán hash, cùng input có thể tạo ID khác. Version giúp biết replay đang dùng quy tắc nào.

## 16. Replay test failure với cùng ID

Một quy trình replay có thể thực hiện:

1. Mở execution record và lấy run ID, test ID, worker ID, attempt.
2. Xác định nguồn ID ban đầu và algorithm version.
3. Lấy seed hoặc logical key đã lưu.
4. Khởi tạo deterministic source trong test profile.
5. Tạo lại các dependency và dữ liệu fixture cần thiết.
6. Chạy đúng test case với cùng cấu hình có liên quan.
7. So sánh ID, request, event và trạng thái với artifact cũ.
8. Ghi nhận khác biệt do dependency version hoặc môi trường thay đổi.

Replay cùng ID không có nghĩa toàn bộ hệ thống sẽ cho cùng kết quả. Database state, clock, external service, broker ordering và dữ liệu môi trường cũng cần được kiểm soát hoặc lưu lại. Nếu chỉ thay UUID mà các yếu tố khác vẫn ngẫu nhiên, failure có thể không tái hiện.

Không replay trên môi trường production hoặc môi trường dùng chung nếu test có side effect. Dùng namespace riêng và đánh giá idempotency trước khi gửi lại request.

## 17. Kiểm tra ID generator bằng test riêng

Nguồn sinh mã cũng cần được kiểm thử theo hợp đồng.

Với fixed source:

- Trả đúng giá trị được cấu hình.
- Không tự thay đổi giữa các lần gọi nếu contract yêu cầu fixed.
- Không bị test khác thay đổi state.

Với deterministic source theo key:

- Cùng namespace và key cho cùng ID.
- Khác logical key cho ID khác trong tập test.
- Khác namespace cho ID khác trong tập test.
- Kết quả ổn định qua process restart với cùng thuật toán.
- Input được normalize nhất quán.

Với production random source:

- Trả về giá trị đúng kiểu/format.
- Không có giá trị null.
- Có thể tạo batch lớn mà không gặp collision trong phạm vi test.
- Không khẳng định một sample nhỏ chứng minh xác suất collision bằng 0.

Không kiểm tra randomness bằng cách yêu cầu hai lần gọi chắc chắn khác nhau trong mọi hoàn cảnh nếu hợp đồng xác suất cho phép collision. Với UUID v4, collision cực kỳ hiếm nhưng về mặt toán học không phải không thể. Kiểm tra trên batch có thể phát hiện lỗi implementation rõ ràng, không chứng minh tuyệt đối uniqueness.

## 18. Xử lý database sequence và ID do dịch vụ ngoài cấp

Một số ID được tạo ở tầng mà application không trực tiếp kiểm soát. Ví dụ database tự sinh primary key, API đối tác trả external ID hoặc broker cấp offset.

Với database sequence:

- Dùng database test riêng hoặc schema riêng.
- Reset fixture theo cơ chế có kiểm soát nếu cần giá trị ổn định.
- Tránh giả định sequence luôn bắt đầu từ 1 trong môi trường dùng chung.
- Nếu cần test logic phụ thuộc ID, stub repository ở unit test và giữ integration test kiểm tra hành vi database thật.

Với dịch vụ ngoài:

- Dùng sandbox có dữ liệu/response được kiểm soát.
- Đặt adapter quanh client để test có thể stub kết quả.
- Lưu request ID và external reference.
- Không tự giả lập ID của đối tác trong integration test nếu mục tiêu là xác minh hợp đồng thật.

Với Kafka offset, không cố đặt offset tùy ý trên topic dùng chung. Dùng topic riêng, consumer group riêng và ghi partition/offset thực tế trong diagnostics.

## 19. Những lỗi thường gặp khi thay nguồn sinh mã

**Thay UUID.randomUUID bằng một fixed UUID toàn cục:** nhiều test ghi cùng ID và collision. Giới hạn fixed source trong test riêng hoặc namespace theo test.

**Dùng seeded Random chung cho mọi worker:** thứ tự thread làm thay đổi mapping ID. Dùng seed riêng hoặc generator theo logical key.

**Dùng timestamp làm ID duy nhất:** clock resolution và clock skew có thể tạo trùng. Thêm sequence/entropy hoặc dùng nguồn ID phù hợp.

**Dùng deterministic UUID làm token:** giá trị có thể dự đoán và làm suy yếu xác thực. Giữ nguồn entropy bảo mật cho secret.

**Replay nhưng tạo run ID mới:** namespace thay đổi nên ID cũng thay đổi. Reuse execution identity khi cần tái hiện chính xác.

**Thay generator ở sai tầng:** ID do database hoặc API ngoài cấp vẫn thay đổi. Tìm đúng source và inject ở ranh giới thực sự.

**Dùng bộ đếm trong test song song:** mapping test-to-ID phụ thuộc scheduling. Dùng key-based ID hoặc cô lập worker.

**Không ghi algorithm version:** thay đổi thuật toán làm replay sinh giá trị khác. Ghi namespace/algorithm version trong metadata.

**Assert chính xác UUID ở mọi test nghiệp vụ:** test bị khóa vào implementation. Chỉ assert giá trị cụ thể khi đó là mục tiêu của test.

**Để deterministic provider lọt vào production:** ID không còn tính ngẫu nhiên cần thiết. Guard theo profile và composition root.

## 20. Quy trình điều tra khi ID thay đổi giữa các lần chạy

Khi failure không tái hiện do ID khác nhau, kiểm tra theo thứ tự:

1. Xác định ID được tạo ở application, database, broker hay service ngoài.
2. Kiểm tra provider thực tế được inject trong run.
3. Đối chiếu seed, namespace, logical key và algorithm version.
4. Kiểm tra run/worker/test/attempt có giữ nguyên không.
5. Xem ID có phụ thuộc timestamp, thread order hoặc database sequence không.
6. Kiểm tra có test nào thay đổi global generator hoặc static state không.
7. Xác minh downstream request/event sử dụng cùng ID hay tự tạo ID mới.
8. Kiểm tra artifact và logs có ghi lại giá trị ID đã làm sạch không.
9. Replay trong namespace cô lập.
10. Ghi rõ phần nào đã tái hiện và phần nào còn khác môi trường.

Nếu ID đã giống nhưng failure không lặp lại, điều tra các nguồn không xác định khác như thời gian, event ordering, data state và network. Không kết luận ID generator là nguyên nhân duy nhất chỉ vì nó xuất hiện trong log failure.

## 21. Checklist thay thế nguồn sinh mã

**Trước khi thay thế**

- [ ] Xác định ID đang phục vụ nhận diện, thứ tự, idempotency hay bảo mật.
- [ ] Tìm đúng nơi sinh ID và các thành phần sử dụng ID.
- [ ] Xác định phạm vi cần tái hiện: test, worker hay toàn run.
- [ ] Chọn fixed, key-based hoặc seeded generator phù hợp.
- [ ] Giữ production provider riêng và có guard theo profile.

**Trong khi chạy**

- [ ] Inject nguồn sinh mã qua constructor/factory/adapter.
- [ ] Dùng namespace có run ID, worker ID, test ID và attempt khi cần.
- [ ] Không chia sẻ mutable generator ngoài phạm vi an toàn.
- [ ] Giữ cùng key/idempotency key cho retry của cùng một ý định.
- [ ] Ghi algorithm version, seed hoặc logical key nếu không nhạy cảm.
- [ ] Không dùng deterministic source cho token hoặc secret.

**Sau khi chạy**

- [ ] Lưu generated ID và metadata cần thiết vào execution record.
- [ ] Xác minh ID được truyền nhất quán qua response, database và event.
- [ ] Kiểm tra cleanup chỉ xóa dữ liệu thuộc namespace của run.
- [ ] Có thể replay với cùng input và generator configuration.
- [ ] Kiểm tra production wiring vẫn dùng provider an toàn.
- [ ] Ghi rõ giới hạn nếu ID từ database hoặc dịch vụ ngoài không thể kiểm soát.

## 22. Nguyên tắc vận hành

Thay thế UUID hoặc nguồn sinh mã khi cần tái hiện cần tuân thủ các nguyên tắc sau:

1. **Tìm đúng nguồn:** xác định nơi ID được tạo trước khi thay thế.
2. **Tách abstraction:** đưa ID source thành dependency có thể inject.
3. **Chọn đúng chế độ:** fixed ID cho một test, key-based ID cho replay ổn định, seeded generator cho chuỗi dữ liệu giả lập.
4. **Namespace theo phạm vi:** run, worker, test và attempt giúp tránh collision.
5. **Ghi metadata replay:** seed, key và thuật toán phải có version và được lưu nếu không nhạy cảm.
6. **Giữ production randomness:** không đưa deterministic provider vào production.
7. **Bảo vệ secret:** ID có chức năng xác thực phải dùng nguồn entropy an toàn.
8. **Kiểm tra đúng hợp đồng:** chỉ assert giá trị cụ thể khi giá trị đó là mục tiêu test.
9. **Kiểm soát nguồn ngoài:** database, broker và API đối tác cần fixture hoặc adapter phù hợp.
10. **Xác minh replay:** cùng input và cùng cấu hình ID chỉ là một phần của môi trường tái lập.

Khi nguồn sinh mã có thể thay thế và metadata được lưu đầy đủ, nhóm có thể tái hiện một failure với cùng ID, lần theo request và event qua nhiều thành phần, đồng thời giữ test chạy song song độc lập. Production vẫn dùng nguồn ID phù hợp với yêu cầu vận hành và bảo mật của hệ thống.
