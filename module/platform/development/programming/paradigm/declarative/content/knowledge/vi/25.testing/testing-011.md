# Kiểm thử thay đổi môi trường, thời gian và nguồn dữ liệu

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích vì sao cùng một mô tả khai báo có thể cho kết quả khác khi môi trường hoặc dữ liệu nguồn thay đổi.
- Phân biệt nondeterminism do ứng dụng, runtime, clock, timezone, database và dịch vụ bên ngoài.
- Thiết kế test kiểm soát thời gian bằng clock abstraction và virtual clock.
- Kiểm tra timezone, daylight saving time, lịch, timestamp biên và clock skew.
- Cô lập cấu hình, biến môi trường, locale, filesystem và network trong test.
- Tạo dữ liệu kiểm thử có version, snapshot và contract rõ ràng.
- Mô phỏng nguồn dữ liệu thay đổi, mất kết nối, duplicate, out-of-order và schema evolution.
- Chọn fake, stub, mock, test double, contract test hoặc integration test theo đúng ranh giới.
- Phân biệt lỗi của logic với lỗi do môi trường test không ổn định.
- Xây dựng test lặp lại được trên máy cá nhân và CI mà không phụ thuộc dữ liệu production.

## 1. Vì sao phải kiểm thử môi trường, thời gian và nguồn dữ liệu?

Một chương trình khai báo mô tả kết quả, điều kiện hoặc trạng thái mong muốn. Engine thực thi mô tả đó trên môi trường và dữ liệu cụ thể. Cùng một query, rule hoặc desired state có thể cho kết quả khác khi một trong các đầu vào bên ngoài thay đổi.

Ví dụ một query:

~~~sql
SELECT customer_id, SUM(amount)
FROM payments
WHERE captured_at >= CURRENT_DATE
GROUP BY customer_id;
~~~

Kết quả phụ thuộc vào:

- Ngày hiện tại và timezone của database session.
- Dữ liệu payment đã được commit tại thời điểm query chạy.
- Isolation level hoặc snapshot được sử dụng.
- Cách database diễn giải timestamp.
- Schema và kiểu dữ liệu của cột.
- Các row có bị cập nhật hoặc xóa đồng thời không.

Nếu test chỉ chạy trên một máy với timezone cố định và database chứa vài dòng fixture, nó có thể không phát hiện lỗi khi deploy sang môi trường khác.

Một test tốt cần kiểm soát hoặc ghi nhận các yếu tố có ảnh hưởng đến kết quả. Mục tiêu là làm rõ input thực sự của phép tính, tái hiện được lỗi và phân biệt thay đổi mong muốn với thay đổi ngoài ý muốn.

### 1.1. Môi trường cũng là một phần của input

Có thể mô hình hóa kết quả:

~~~text
Result = Execute(
    Declarative specification,
    Data snapshot,
    Clock,
    Time zone,
    Configuration,
    Runtime,
    External dependencies
)
~~~

Khi một yếu tố thay đổi, kết quả có thể thay đổi hợp lệ. Test cần xác định yếu tố nào được phép thay đổi và yếu tố nào phải được cố định.

### 1.2. Deterministic test

Một test deterministic cho cùng input và cùng điều kiện kiểm soát sẽ cho cùng kết quả quan sát được.

Tính deterministic không có nghĩa hệ thống production không được dùng thời gian thực, network hoặc dữ liệu thay đổi. Nó có nghĩa test có cách kiểm soát, mô phỏng hoặc xác định các yếu tố đó để kết quả test có thể tái lập.

## 2. Phân loại nguồn gây thay đổi

Các nguồn thay đổi thường gặp:

| Nguồn | Ví dụ | Rủi ro trong test |
|---|---|---|
| Clock | Ngày hiện tại, timeout | Test phụ thuộc thời điểm chạy |
| Time zone | UTC, Asia/Ho_Chi_Minh | Ngày hoặc giờ bị lệch |
| Locale | Định dạng số, ngày, chữ | Parse/format khác nhau |
| Environment config | ENV, feature flag | Máy local và CI chạy khác |
| Database | Row thay đổi, sequence | Test phụ thuộc thứ tự hoặc dữ liệu cũ |
| External API | Giá, tỷ giá, trạng thái | Network chập chờn, response thay đổi |
| File system | Path, permission, encoding | Khác biệt hệ điều hành |
| Runtime | Java version, library version | Semantics hoặc default khác |
| Concurrency | Thread scheduling | Race condition và flaky test |
| Randomness | UUID, seed, sampling | Output khó tái hiện |

Không phải mọi nguồn đều cần fake. Một số cần cố định trong unit test, một số cần kiểm tra thật ở integration test, còn một số cần chạy thành matrix trong CI.

## 3. Tách logic khai báo khỏi nguồn thời gian thực

Một lỗi thiết kế phổ biến là gọi trực tiếp clock hệ thống từ logic nghiệp vụ:

~~~java
boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Hàm này phụ thuộc thời điểm thực tế tại lúc gọi. Test phải chờ thời gian hoặc hy vọng chạy đúng trước/sau một mốc.

Có thể đưa Clock thành dependency:

~~~java
final class ExpirationPolicy {
    private final Clock clock;

    ExpirationPolicy(Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(Instant expiresAt) {
        return !clock.instant().isBefore(expiresAt);
    }
}
~~~

Trong production:

~~~java
ExpirationPolicy policy =
    new ExpirationPolicy(Clock.systemUTC());
~~~

Trong test:

~~~java
Clock fixedClock = Clock.fixed(
    Instant.parse("2026-12-09T10:00:00Z"),
    ZoneOffset.UTC
);

ExpirationPolicy policy = new ExpirationPolicy(fixedClock);

assertTrue(policy.isExpired(
    Instant.parse("2026-12-09T09:59:59Z")
));

assertTrue(policy.isExpired(
    Instant.parse("2026-12-09T10:00:00Z")
));

assertFalse(policy.isExpired(
    Instant.parse("2026-12-09T10:00:01Z")
));
~~~

Test xác định chính xác thời điểm đánh giá và có thể kiểm tra cả hai phía của boundary.

### 3.1. Clock là abstraction, không phải timestamp giả

Java Clock cung cấp nguồn thời gian có thể thay thế. Các kiểu hữu ích:

- Clock.systemUTC(): clock hệ thống theo UTC.
- Clock.fixed(): trả về một instant cố định.
- Clock.offset(): dịch clock một khoảng.
- Clock.tick(): làm tròn thời gian theo đơn vị tick.

Clock.fixed phù hợp cho unit test. Clock.offset có thể kiểm tra logic trước/sau một khoảng. Clock.tick hữu ích khi ứng dụng chủ ý làm tròn thời gian, nhưng không nên dùng để che sai số trong test.

### 3.2. Phân biệt Instant và LocalDateTime

Instant biểu diễn một thời điểm tuyệt đối trên timeline. LocalDateTime chỉ là ngày và giờ lịch, không có timezone hoặc offset để xác định một instant duy nhất.

Ví dụ:

~~~java
Instant occurredAt =
    Instant.parse("2026-12-09T10:00:00Z");

ZonedDateTime localTime =
    occurredAt.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Khi xử lý event, audit hoặc thời điểm commit, Instant thường phù hợp. Khi xử lý lịch làm việc, ngày sinh hoặc ngày kế toán, LocalDate hoặc ZonedDateTime có thể phù hợp hơn tùy contract.

Không nên chuyển LocalDateTime thành Instant nếu chưa biết ZoneId hoặc offset cần áp dụng.

## 4. Kiểm thử boundary thời gian

Các lỗi thời gian thường xuất hiện tại ranh giới:

- Ngay trước hoặc đúng thời điểm hết hạn.
- Đầu ngày và cuối ngày.
- Đầu tháng, cuối tháng và cuối năm.
- Ngày nhuận.
- Chuyển timezone.
- Thời điểm chuyển daylight saving time.
- Timestamp có precision khác nhau.

Giả sử một token hợp lệ trong khoảng nửa mở [issuedAt, expiresAt):

~~~java
boolean isValid(Instant now, Instant issuedAt, Instant expiresAt) {
    return !now.isBefore(issuedAt) && now.isBefore(expiresAt);
}
~~~

Cần test:

| now | Kết quả |
|---|---|
| issuedAt - 1 ns | Không hợp lệ |
| issuedAt | Hợp lệ |
| expiresAt - 1 ns | Hợp lệ |
| expiresAt | Không hợp lệ |
| expiresAt + 1 ns | Không hợp lệ |

Quy tắc biên phải được định nghĩa trong contract. Nếu nghiệp vụ dùng khoảng đóng ở cả hai đầu, test phải phản ánh đúng quy tắc đó.

### 4.1. Tránh sleep trong unit test

Test như sau dễ flaky:

~~~java
Thread.sleep(1000);
assertTrue(policy.isExpired(expiresAt));
~~~

Thời gian test phụ thuộc scheduler, tải máy và độ chính xác clock. Thay vào đó, dùng Clock.fixed hoặc clock có thể tiến theo yêu cầu.

### 4.2. Clock có thể lùi hoặc nhảy

System clock có thể được điều chỉnh bởi đồng bộ thời gian hoặc quản trị hệ thống. Nếu đo duration/timeout, nên cân nhắc monotonic clock như System.nanoTime thay vì trừ hai wall-clock timestamps.

- Wall clock trả lời "bây giờ là mấy giờ?".
- Monotonic clock phù hợp để đo khoảng thời gian đã trôi qua.

Không dùng Instant.now() để đo elapsed time nếu hệ thống có thể chỉnh đồng hồ trong lúc đo.

## 5. Time zone và daylight saving time

Timezone không chỉ là một offset cố định. Một ZoneId có thể áp dụng quy tắc lịch sử và daylight saving time (DST).

Ví dụ cùng một Instant có thể hiển thị thành các local time khác nhau:

~~~java
Instant instant =
    Instant.parse("2026-12-09T10:00:00Z");

ZonedDateTime utc =
    instant.atZone(ZoneId.of("UTC"));

ZonedDateTime vietnam =
    instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh"));
~~~

Test nên chỉ rõ ZoneId thay vì phụ thuộc timezone mặc định của máy.

### 5.1. DST tạo ra giờ không tồn tại hoặc bị lặp

Tại khu vực có DST:

- Khi đồng hồ tiến lên, một số local time không tồn tại.
- Khi đồng hồ lùi lại, một số local time xuất hiện hai lần.

Nếu ứng dụng lên lịch chạy lúc 02:30 theo giờ địa phương, cần xác định cách xử lý ngày mà 02:30 không tồn tại hoặc bị lặp.

Chính sách có thể là:

- Dời sang thời điểm hợp lệ tiếp theo.
- Chạy ở lần xuất hiện đầu tiên.
- Chạy ở lần xuất hiện thứ hai.
- Từ chối cấu hình mơ hồ và yêu cầu người dùng chọn.

Không có một chính sách đúng cho mọi nghiệp vụ.

### 5.2. Test theo ZoneRules

Java cung cấp ZoneRules qua ZoneId. Có thể kiểm tra gap và overlap của một timezone cụ thể:

~~~java
ZoneId zone = ZoneId.of("Europe/Paris");
LocalDateTime local = LocalDateTime.of(2026, 3, 29, 2, 30);

List<ZoneOffset> offsets =
    zone.getRules().getValidOffsets(local);
~~~

Nếu offsets rỗng, local time nằm trong gap. Nếu có nhiều offset, local time bị overlap. Ngày ví dụ cần được chọn theo timezone và dữ liệu tzdb của runtime đang dùng; test nên lấy transition từ ZoneRules hoặc pin môi trường để tránh giả định sai về lịch.

### 5.3. Ngày lịch không luôn dài 24 giờ

Nếu nghiệp vụ yêu cầu tổng hợp theo ngày địa phương, hãy tạo ranh giới ngày bằng ZoneId:

~~~java
LocalDate date = LocalDate.of(2026, 12, 9);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = date.atStartOfDay(zone).toInstant();
Instant end = date.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Cách này tạo khoảng ngày theo lịch của timezone. Cộng cứng 24 giờ có thể sai ở nơi có DST.

## 6. Kiểm thử timeout, retry và scheduler

Timeout và retry thường liên quan đến thời gian nhưng không nên phụ thuộc sleep thực tế trong unit test.

### 6.1. Timeout

Tách logic tính deadline khỏi việc chờ:

~~~java
Instant deadline = clock.instant().plus(timeout);
~~~

Trong unit test, dùng fixed hoặc controllable clock để xác minh deadline. Với code chờ bất đồng bộ, dùng scheduler hoặc timer abstraction có thể điều khiển.

### 6.2. Retry policy

Một retry policy có thể xác định:

- Số lần thử tối đa.
- Khoảng delay.
- Exponential backoff.
- Jitter.
- Những loại lỗi được retry.
- Deadline tổng.

Test nên kiểm tra chuỗi thời điểm thử thay vì thực sự chờ nhiều giây. Với jitter, truyền random source có seed hoặc một strategy giả định để kết quả có thể tái lập.

### 6.3. Virtual scheduler

Trong reactive stream hoặc scheduler-based system, virtual time cho phép test tiến đồng hồ giả lập mà không phải chờ wall-clock.

Có thể xác minh:

- Timer chỉ phát sau đúng duration.
- Retry xảy ra đúng số lần.
- Cancellation ngăn timer tiếp tục.
- Timeout không phát sớm hoặc muộn.
- Hai timer cùng deadline được xử lý theo semantics đã định nghĩa.

Virtual scheduler cần điều khiển cả clock và scheduler; chỉ mock Clock có thể chưa đủ nếu code vẫn dùng scheduler hệ thống.

## 7. Kiểm thử cấu hình và environment

Environment variables, feature flags, locale, encoding và runtime options đều có thể ảnh hưởng execution.

Ví dụ một ứng dụng khai báo desired state:

~~~yaml
service:
  replicas: 3
  timeoutSeconds: 5
  region: ap-southeast-1
  featureFlags:
    newPricing: false
~~~

Cấu hình có thể hợp lệ về cú pháp nhưng sai về miền:

- replicas âm.
- timeout bằng 0 trong khi contract yêu cầu dương.
- region không được hỗ trợ.
- feature flag có dependency nhưng thiếu cấu hình liên quan.

### 7.1. Tách cấu hình khỏi static global state

Tránh đọc biến môi trường ở nhiều nơi trong business logic. Nên parse cấu hình ở boundary, validate rồi inject một object immutable:

~~~java
record ServiceConfig(
    int replicas,
    Duration timeout,
    String region
) {}
~~~

Test có thể tạo ServiceConfig trực tiếp cho từng scenario. Integration test kiểm tra parser và mapping từ environment variables vào object.

### 7.2. Test cấu hình hợp lệ và không hợp lệ

Cần kiểm tra:

- Thiếu biến bắt buộc.
- Giá trị sai kiểu.
- Giá trị ngoài range.
- Biến có giá trị rỗng.
- Default value.
- Xung đột giữa hai option.
- Feature flag bật nhưng dependency chưa cấu hình.
- Khác biệt giữa local, test, staging và production.

Nếu config được merge từ nhiều nguồn, cần test precedence rõ ràng: command line, environment, file, secret store hoặc default. Thứ tự phụ thuộc framework và phải được công bố.

### 7.3. Không để test phụ thuộc environment cá nhân

Một test không nên pass chỉ vì máy developer có biến môi trường hoặc file cấu hình riêng. Tạo environment test tường minh và fail sớm khi thiếu dependency bắt buộc.

Không đọc secret production trong test. Dùng secret giả hoặc credential dành riêng cho test.

## 8. Locale, encoding và filesystem

Locale mặc định có thể ảnh hưởng parse/format số, ngày và chữ. Ví dụ dấu phẩy có thể là dấu thập phân ở locale này nhưng là dấu phân tách hàng nghìn ở locale khác.

Nếu contract yêu cầu format độc lập locale, chỉ định Locale rõ:

~~~java
NumberFormat format =
    NumberFormat.getNumberInstance(Locale.ROOT);
~~~

Với dữ liệu giao tiếp, ưu tiên format chuẩn như ISO-8601 cho thời gian và định dạng số được quy định rõ.

Filesystem cũng khác nhau giữa Windows, Linux và macOS:

- Path separator.
- Case sensitivity.
- Permission.
- File locking.
- Line ending.
- Encoding.
- Symbolic link behavior.

Test path nên dùng Path và Files API thay vì nối chuỗi separator thủ công. Test encoding nên chỉ rõ UTF-8 nếu đó là contract.

### 8.1. Temporary directory

Dùng thư mục tạm riêng cho từng test và dọn dẹp sau khi chạy. Không ghi đè file người dùng hoặc dùng chung một thư mục có tên cố định giữa các test song song.

Test cần kiểm tra hành vi khi file không tồn tại, không đọc được, đầy disk hoặc bị thay đổi đồng thời nếu đó là tình huống thuộc contract.

## 9. Kiểm thử nguồn dữ liệu có thể thay đổi

Một query hoặc pipeline không chỉ phụ thuộc câu lệnh mà còn phụ thuộc trạng thái nguồn tại thời điểm đọc.

Ví dụ:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

Hai lần chạy có thể cho kết quả khác nếu giữa hai lần có đơn hàng được thanh toán, cập nhật hoặc xóa.

Đây không nhất thiết là lỗi của query. Test cần xác định đang kiểm tra semantics trên một snapshot cố định hay hành vi khi dữ liệu thay đổi.

### 9.1. Fixture và snapshot

Fixture là dữ liệu được chuẩn bị trước test. Fixture tốt nên:

- Nhỏ nhưng bao phủ trường hợp quan trọng.
- Có ID xác định.
- Không phụ thuộc thứ tự tự sinh.
- Được tạo và xóa trong phạm vi test.
- Có quan hệ khóa ngoại hợp lệ.
- Có timestamp và timezone tường minh.
- Không chứa dữ liệu nhạy cảm production.

Snapshot test dùng một trạng thái dữ liệu cố định để so kết quả. Snapshot cần version hoặc hash để biết chính xác dữ liệu nào đã tạo kết quả mong đợi.

### 9.2. Test không nên dựa vào database dùng chung

Database dùng chung có thể chứa row do test khác hoặc developer tạo. Test sẽ phụ thuộc thứ tự chạy và có thể xóa nhầm dữ liệu.

Các lựa chọn:

- Transaction rollback sau mỗi test.
- Schema riêng theo test suite.
- Database/container riêng.
- Namespace hoặc tenant riêng.
- Dataset seed có version và cleanup rõ.

Transaction rollback chỉ cô lập được những thay đổi nằm trong transaction đó; side effect ngoài database hoặc commit ở connection khác vẫn có thể tồn tại.

### 9.3. Snapshot consistency

Nếu query gồm nhiều lần đọc, dữ liệu có thể thay đổi giữa các lần đọc. Với yêu cầu cần một trạng thái nhất quán, test phải chạy transaction/isolation phù hợp hoặc sử dụng snapshot fixture cố định.

Không so sánh hai query chạy ở hai snapshot khác nhau rồi kết luận optimizer sai nếu nguồn dữ liệu đã thay đổi.

## 10. Kiểm thử database và query engine

Database là một execution engine có optimizer, isolation, type system và quy tắc riêng. Unit test trên in-memory fake không thay thế hoàn toàn integration test với database thật.

### 10.1. In-memory database và database production

In-memory database có thể chạy nhanh, nhưng khác database production về:

- SQL dialect.
- Kiểu dữ liệu.
- Collation.
- Null ordering.
- Transaction isolation.
- Locking.
- Index behavior.
- JSON, array hoặc date functions.
- Query planner.

Dùng in-memory database cho test logic đơn giản nếu semantics tương thích. Với query hoặc migration phụ thuộc engine cụ thể, nên chạy integration test trên cùng loại database và phiên bản tương thích.

### 10.2. Containerized database

Testcontainers hoặc công cụ tương đương có thể khởi chạy database thật cho test:

- Khởi tạo schema/migration.
- Seed fixture.
- Chạy query.
- Kiểm tra constraint.
- Xác minh transaction và locking.
- Dọn tài nguyên sau test.

Container làm môi trường gần production hơn nhưng vẫn cần pin image version, cấu hình locale/timezone và không giả định dữ liệu hoặc port cố định.

### 10.3. Test query plan và correctness riêng biệt

Execution plan có thể thay đổi theo statistics, index và version database. Không nên snapshot toàn bộ plan như một contract bất biến nếu optimizer được phép thay đổi.

Nên tách:

- Correctness test: output đúng semantics.
- Performance regression test: latency/rows scanned trong ngưỡng phù hợp.
- Plan inspection: xác minh một số đặc tính quan trọng khi thật sự cần.

## 11. Kiểm thử external data source và API

Nguồn dữ liệu bên ngoài có thể thay đổi schema, dữ liệu, availability và rate limit.

Ví dụ một pipeline đọc tỷ giá:

- API có thể trả rate mới.
- Response có thể thiếu currency.
- Request có thể timeout.
- Provider có thể giới hạn tốc độ.
- Timestamp của rate có thể cũ.
- API có thể thay đổi field hoặc kiểu dữ liệu.

### 11.1. Fake, stub và mock

Các test double có mục đích khác nhau:

- Stub trả response định trước.
- Fake cung cấp implementation đơn giản nhưng có hành vi thật ở mức cần thiết.
- Mock xác minh tương tác hoặc lời gọi.
- Spy ghi nhận lời gọi trong khi vẫn chạy implementation.
- Contract test xác minh hai bên tuân theo giao diện dữ liệu đã thống nhất.

Không nên mock mọi thứ. Mock quá sâu có thể khiến test chỉ xác minh implementation hiện tại thay vì hành vi mong muốn.

### 11.2. Contract test

Contract test kiểm tra provider và consumer thống nhất về:

- Endpoint hoặc operation.
- Request/response schema.
- Field bắt buộc và tùy chọn.
- Enum và version.
- Error code.
- Authentication behavior.
- Pagination và rate limit semantics.

Contract test giúp phát hiện breaking change trước khi deploy consumer hoặc provider.

### 11.3. Test failure mode

Không chỉ test response thành công. Cần kiểm tra:

- Timeout.
- Connection refused.
- HTTP 429.
- HTTP 5xx.
- Payload sai schema.
- Response thiếu field.
- Response duplicate.
- Data stale.
- Pagination bị thiếu trang.
- Retry và circuit breaker.

Với mỗi lỗi, xác định có retry hay không. Sai schema thường không tự hết khi retry; timeout hoặc lỗi tạm thời có thể retry theo policy.

## 12. Nguồn stream và event có thể thay đổi

Event source có thể phát duplicate, out-of-order, late event hoặc event theo schema version khác.

Một test stream nên mô phỏng:

~~~text
Event 1: id=A, eventTime=10:00:10
Event 2: id=B, eventTime=10:00:30
Event 3: id=A, eventTime=10:00:10  (duplicate)
Event 4: id=C, eventTime=09:59:50  (late/out-of-order)
~~~

Cần xác định:

- Có deduplicate theo event ID không?
- Event đến muộn có được window chấp nhận không?
- Event cũ hơn retention được xử lý thế nào?
- Schema version cũ có được đọc không?
- Replay có tạo side effect lặp lại không?
- Partition key có bảo đảm thứ tự trong phạm vi cần thiết không?

### 12.1. Replay test

Lưu một tập event có thứ tự và timestamp xác định, sau đó phát lại qua pipeline.

Nếu pipeline cam kết deterministic trên cùng input, cùng watermark schedule và cùng configuration, output phải tương đương theo semantics đã công bố.

Nếu pipeline dùng processing time, random hoặc external lookup thay đổi, cần cố định hoặc mô phỏng các dependency đó trước khi kỳ vọng kết quả replay giống nhau.

### 12.2. Schema evolution

Test consumer với:

- Event version hiện tại.
- Event version cũ còn được hỗ trợ.
- Field mới optional.
- Field bị deprecated.
- Enum value chưa biết.
- Field bắt buộc bị thiếu.
- Payload sai kiểu.

Không giả định mọi consumer đều phải từ chối field mới. Chính sách forward/backward compatibility phải được định nghĩa theo contract.

## 13. Kiểm thử dữ liệu thiếu, sai và chất lượng thấp

Nguồn dữ liệu thực tế có thể chứa:

- Null.
- Field thiếu.
- Duplicate.
- Timestamp sai.
- Giá trị ngoài range.
- Encoding lỗi.
- Quan hệ tham chiếu không tồn tại.
- Record không đầy đủ.
- Dữ liệu cũ hoặc không nhất quán.

Một pipeline khai báo nên có bước validate và policy xử lý:

~~~text
Raw source
    |
    v
Parse / decode
    |
    v
Schema validation
    |
    v
Domain validation
    |
    +---- valid ------> Transform / query
    |
    +---- invalid ----> Reject / quarantine / repair
~~~

Test cần xác minh record lỗi không âm thầm biến thành dữ liệu hợp lệ giả tạo. Nếu pipeline có quarantine, kiểm tra cả nội dung lỗi, source ID và khả năng replay sau khi sửa.

### 13.1. Null và missing không phải lúc nào cũng giống nhau

Một JSON field không xuất hiện có thể mang nghĩa "không được cung cấp". Field có giá trị null có thể mang nghĩa "đã biết là không có giá trị". Database NULL có semantics riêng trong SQL.

Test phải giữ đúng sự khác biệt này nếu contract cần phân biệt.

### 13.2. Dữ liệu nhạy cảm

Không dùng dữ liệu production chứa PII hoặc secret trong test nếu không có cơ chế được phê duyệt. Ưu tiên synthetic data hoặc dữ liệu đã được khử nhận dạng có kiểm soát.

Log và assertion không nên in toàn bộ token, email, số tài khoản hoặc payload nhạy cảm khi test thất bại.

## 14. Kiểm thử concurrency và race condition

Dữ liệu nguồn có thể thay đổi trong lúc query hoặc command đang chạy.

Ví dụ:

1. Transaction A đọc tồn kho còn 1.
2. Transaction B cũng đọc tồn kho còn 1.
3. Cả hai cùng đặt hàng.
4. Cả hai cùng ghi giảm tồn kho.

Test đơn luồng không phát hiện được race này.

### 14.1. Điều phối concurrency có kiểm soát

Dùng barrier, latch hoặc hook test để buộc hai transaction đi qua một điểm đồng bộ:

~~~text
Transaction A ---- read quantity=1 ----+
                                        |
                                     Barrier
                                        |
Transaction B ---- read quantity=1 ----+
                                        |
                                        v
                               Both attempt update
~~~

Xác minh invariant cuối cùng, ví dụ quantity không âm và chỉ một reservation thành công nếu contract yêu cầu.

Không dùng sleep để hy vọng hai thread chạy đúng thứ tự.

### 14.2. Isolation level và optimistic locking

Test cần bao phủ cơ chế thật được dùng:

- Atomic conditional update.
- Row lock.
- Optimistic version check.
- Transaction isolation.
- Unique/check constraint.

Một fake repository không thể chứng minh database thật áp dụng locking đúng. Với race condition quan trọng, cần integration test trên database mục tiêu.

## 15. Kiểm thử environment matrix

Một số lỗi chỉ xuất hiện ở một tổ hợp môi trường. Có thể chạy test theo matrix có chủ đích:

| Trục | Giá trị đại diện |
|---|---|
| Java runtime | Các phiên bản được hỗ trợ |
| Database | Engine và version được hỗ trợ |
| Time zone | UTC và timezone nghiệp vụ |
| Locale | Locale chuẩn và locale có quy tắc định dạng khác |
| OS | Windows/Linux nếu filesystem phụ thuộc |
| Configuration | Feature flag bật/tắt |
| Data source | Fixture rỗng, bình thường, lớn, lỗi |
| Schema | Version hiện tại và version tương thích cũ |

Không cần chạy mọi tổ hợp Cartesian nếu chi phí quá lớn. Chọn pairwise hoặc risk-based matrix để bao phủ các tương tác có rủi ro cao.

### 15.1. Pin version và ghi nhận environment

Để tái lập, ghi lại:

- Runtime version.
- Dependency lock/version.
- Database image/version.
- Schema migration version.
- Time zone.
- Locale.
- Config profile.
- Seed dữ liệu.
- Test seed.
- Feature flags.

Tránh dùng tag image floating như latest cho integration test quan trọng. Pin version giúp kết quả ổn định và dễ điều tra khi môi trường thay đổi.

## 16. Phân biệt unit, integration và environment test

| Loại test | Phần được kiểm tra | Cách kiểm soát dependency |
|---|---|---|
| Unit | Logic thuần, rule, transform | Inject Clock, config, fake |
| Component | Một module với dependency gần thật | Test database hoặc broker riêng |
| Integration | Tương tác giữa nhiều thành phần | Container, sandbox, contract |
| Environment | Khác biệt OS, locale, timezone, runtime | Matrix CI |
| End-to-end | Hành vi qua hệ thống triển khai | Test environment cô lập |
| Resilience | Timeout, retry, outage, recovery | Fault injection có kiểm soát |

Không nên cố làm mọi test thành end-to-end. Unit test nhanh giúp xác định lỗi logic; integration test xác minh semantics của dependency thật; environment test tìm khác biệt cấu hình và runtime.

## 17. Tránh flaky test

Flaky test là test có lúc pass, lúc fail khi code và điều kiện đầu vào được cho là không đổi.

Nguyên nhân phổ biến:

- Dùng thời gian thực.
- Dựa vào thứ tự test.
- Chia sẻ database hoặc file.
- Network không ổn định.
- Race condition trong test.
- Random seed không lưu.
- Thread scheduling.
- Cleanup không hoàn tất.
- Resource port hoặc tên file bị trùng.
- Dựa vào timezone/locale mặc định.

Cách giảm:

- Inject clock và random source.
- Dùng fixture riêng cho từng test.
- Tạo resource có namespace duy nhất.
- Chờ bằng condition/event thay vì sleep.
- Pin dependency và runtime.
- Lưu seed khi thất bại.
- Cleanup bằng finally hoặc lifecycle hook.
- Tránh test phụ thuộc thứ tự.
- Chạy lặp lại test nghi ngờ để xác định độ ổn định.

Không nên chỉ retry flaky test trong CI để che vấn đề. Retry có thể giúp thu thập bằng chứng, nhưng nguyên nhân cần được xử lý.

## 18. Quan sát và chẩn đoán test thất bại

Một test thất bại hữu ích cần để lại đủ thông tin tái hiện mà không làm lộ dữ liệu nhạy cảm.

Ghi nhận:

- Test name và scenario.
- Clock instant và ZoneId.
- Runtime/database version.
- Config profile và feature flags không nhạy cảm.
- Fixture version hoặc seed.
- Event ID và source offset.
- Correlation ID.
- Error code và stage thất bại.

Với stream test, lưu event sequence và watermark schedule. Với database test, lưu migration version và query parameters đã được khử nhạy cảm.

Không ghi secret, token hoặc toàn bộ payload production vào log CI.

## 19. Kiểm thử migration và thay đổi nguồn dữ liệu

Khi schema nguồn thay đổi, pipeline có thể vẫn chạy nhưng diễn giải dữ liệu sai.

Test migration cần kiểm tra:

- Schema cũ được chuyển sang schema mới.
- Dữ liệu hiện có không bị mất ngoài chủ đích.
- Default value có đúng semantics.
- Nullability và constraint được áp dụng đúng.
- Consumer cũ có tiếp tục đọc được trong giai đoạn tương thích.
- Rollback hoặc forward-fix có chiến lược rõ.
- Query plan và index không bị suy giảm nghiêm trọng ngoài ngưỡng chấp nhận.

### 19.1. Migration trên dữ liệu đại diện

Fixture nhỏ giúp test correctness nhanh nhưng không phản ánh thời gian migration hoặc lock trên bảng lớn. Với thay đổi rủi ro, cần thêm performance/migration test trên dataset tổng hợp có kích thước và phân phối gần production.

### 19.2. CDC và source snapshot

Nếu pipeline đọc Change Data Capture (CDC), test cần xác minh:

- Snapshot ban đầu và stream thay đổi không tạo gap.
- Resume từ offset không bỏ sót hoặc nhân đôi ngoài semantics.
- Schema change được xử lý.
- Delete và tombstone có nghĩa rõ.
- Restart consumer giữ checkpoint phù hợp.

Các bảo đảm phụ thuộc connector và database cụ thể; cần integration test trên đúng loại nguồn.

## 20. Quy trình thiết kế test cho môi trường thay đổi

Khi một query, rule hoặc reconciler phụ thuộc môi trường, hãy thực hiện:

1. **Liệt kê dependency**: clock, timezone, config, database, API, filesystem, broker.
2. **Xác định semantics**: yếu tố nào là input nghiệp vụ và yếu tố nào chỉ là môi trường.
3. **Tạo abstraction**: inject Clock, configuration, repository, scheduler hoặc source adapter.
4. **Cố định test context**: instant, ZoneId, locale, seed, runtime và schema version.
5. **Chuẩn bị fixture**: dữ liệu có ID, quan hệ và timestamp xác định.
6. **Mô phỏng biến động**: duplicate, late event, timeout, schema change và concurrent write.
7. **Chọn test level**: unit, component, integration, environment hoặc end-to-end.
8. **Xác minh consistency**: snapshot, isolation, offset và cache freshness.
9. **Kiểm tra side effect**: retry, cancellation, transaction và idempotency.
10. **Chạy environment matrix**: chỉ chọn tổ hợp có rủi ro đáng kể.
11. **Thu thập diagnostics**: version, clock, seed, source offset và correlation ID.
12. **Tái hiện lỗi**: lưu fixture, seed và điều kiện môi trường thành regression scenario.

## 21. Những hiểu lầm thường gặp

**"Test chạy pass trên máy tôi thì sẽ pass trên CI."** Không bảo đảm. Runtime, timezone, locale, filesystem, config và dependency có thể khác.

**"Chỉ cần mock Instant.now()."** Không đủ nếu code còn dùng scheduler, timeout hoặc API thời gian khác. Cần inject clock và cơ chế chờ phù hợp.

**"Timezone chỉ là cộng hoặc trừ một offset."** Không đúng. ZoneId có quy tắc lịch sử và DST.

**"Một ngày luôn bằng 24 giờ."** Không đúng với ngày lịch tại timezone có DST.

**"Dùng in-memory database là đủ."** Không đủ khi semantics phụ thuộc SQL dialect, locking, isolation hoặc query planner của database production.

**"Fixture có vài row là đại diện cho mọi nguồn dữ liệu."** Không đúng. Cần test null, duplicate, skew, dữ liệu lớn, schema cũ và out-of-order nếu thuộc contract.

**"Mock API thành công là đã kiểm tra integration."** Không đúng. Mock kiểm tra logic với response giả; contract/integration test mới kiểm tra tương tác thực tế.

**"Retry làm flaky test biến mất."** Không đúng. Retry có thể che race hoặc phụ thuộc thời gian.

**"Snapshot test luôn phát hiện thay đổi sai."** Không đúng. Snapshot có thể được cập nhật để chấp nhận output sai; cần review nguyên nhân thay đổi.

**"Replay cùng event luôn tạo cùng kết quả."** Không đúng nếu pipeline phụ thuộc processing time, random, external lookup hoặc side effect không idempotent.

**"Test có thể dùng dữ liệu production để giống thực tế."** Không nên mặc định như vậy. Dữ liệu production có thể chứa PII, secret và thông tin không được phép đưa vào CI.

**"Mọi tổ hợp environment đều phải chạy."** Không cần thiết. Chọn matrix theo risk, pairwise coverage và compatibility contract.

## 22. Kết luận

Kiểm thử hệ thống khai báo cần kiểm soát cả mô tả lẫn môi trường mà engine thực thi. Clock, timezone, locale, configuration, database snapshot, external API và event source đều có thể làm thay đổi kết quả. Nếu các dependency này bị ẩn trong global state hoặc runtime mặc định, test dễ phụ thuộc máy chạy và trở nên khó tái lập.

Hãy inject clock, cấu hình và source adapter; dùng fixture có version; kiểm tra timezone và boundary; chạy integration test trên database hoặc broker phù hợp; mô phỏng timeout, duplicate, late event và schema evolution. Với hệ thống concurrent, dùng synchronization primitive và database thật để xác minh invariant thay vì dựa vào sleep hoặc fake quá đơn giản.

Một test đáng tin cậy phải ghi rõ instant, timezone, config, schema version và snapshot liên quan. Kết hợp unit, property, contract, integration và environment matrix giúp phân biệt lỗi logic với khác biệt hạ tầng, đồng thời giữ cho kết quả có thể giải thích và tái hiện.
